"""Pruefungen fuer Stufe 5b der Gliederung (12.12.2026; docs/gliederung_plan_2026-12-08.md, Abschnitt 5, Punkt 2): die Teileliste der
Karte, die Websocket-Frage foxhome/teile (teileliste.py). FOXhome merkt sich beim Anlegen je Entitaet die feste entity_id zur unique_id
(teile.hinzufuegen) und nennt der Karte je fester ID die aktuelle aus der Registry, dazu Katalog, Prognosetage, Dienste und Bedienung wie
am Sensor des Lesesystems, FOXhomes eigene Entitaeten darin aufgeloest. Was nur HA zeigen kann (eine echte Verbindung, eine echte
Umbenennung), prueft werkzeuge/teileliste_ha.py.

  TL01  angemeldet: die Einrichtung meldet foxhome/teile einmal je Lauf von HA an (ohne Schema, nur "type"); eine zweite Einrichtung
        meldet nichts doppelt
  TL02  gemerkt: jede Entitaet, die FOXhome anlegt, mit ihrer festen entity_id zur unique_id, keine doppelt; darunter alle festen IDs,
        die die Karte kennt (Lesesystem, Prognosetage, FOXcar, Box)
  TL03  ohne Umbenennung: ids nennt jede feste ID unveraendert, Katalog, Prognosetage, Dienste und Bedienung gleich den Attributen am
        Sensor des Lesesystems; format 1
  TL04  umbenannt: die neue entity_id in ids, im Katalog (Ladestand des Autos, Hausverbrauch, Prognose heute), in den Prognosetagen und
        in der Bedienung; Vorgaenger und fremde Entitaeten bleiben
  TL05  ohne Eintrag in der Registry: die Entitaet fehlt in ids, ihre feste ID bleibt im Katalog
  TL06  nicht geladen: ohne Eintrag, mit einem ohne runtime_data oder einem nicht geladenen antwortet FOXhome mit dem Fehler not_loaded
  TL07  ohne Websocket: eine Warnung, die Einrichtung gelingt, Pfad, Lader und Zusatzmodul der Karte sind trotzdem angemeldet
  TL08  entladen: die gemerkten IDs sind weg (die naechste Einrichtung merkt sie neu)
  TL09  Teile (seit Stufe 5d): je Art eines Teils die Zahl im Haushalt des Ausfuehrers (der Bestand: Auto und Wallbox, die Geraete
        aus FOXdevs Liste), ohne Ausfuehrer der Bestand; ein Haushalt mit zwei Speichern, einem Geraet und einem Auto, einer ohne Teile
  TL10  Auto (seit Stufe 5e): Name, Modell und die gelesenen Quellen aus dem Teil Auto (Rollen aus AUTO_GELESEN und der Kalender, nur
        Texte, ohne Rand), im Bestand App, Tracker und Kalender, nie Name, Modell oder die Meldung unter den Quellen; ohne Teil Auto leer
  TL11  seit (seit Stufe 5e): wann der Eintrag angelegt wurde (created_at als ISO), ohne Angabe null
  TL12  Geraete (seit Stufe 4e, drittem Teil): je Geraet sein Schluessel (aus der Kennung des Teils) und die Dose von heute, ein
        umgezogenes mit der neuen Dose, eins mit "geraet_" und Zahl mit seiner; ohne Dose kein Eintrag; die Geraete aus FOXdevs Liste
        (bisherige: Schluessel gleich Dose); der Bestand allein hat keine Geraete

    /opt/homebrew/bin/python3.14 -I -B tests/test_teileliste.py
"""

from __future__ import annotations

import asyncio
import importlib
import logging
import os
import shutil
import sys
import tempfile
import types

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

TL = importlib.import_module("custom_components.foxhome.teileliste")
TE = importlib.import_module("custom_components.foxhome.teile")

ZAHL = 0
FEHLER = []
ORDNER = []
EINTRAEGE = []

# die festen IDs, die die Karte kennt (foxhome-karten.js: STATUS_ENTITY, PROGNOSE_TAGE, WALLBOX_FOX und die Tabellen AUTO_* des Autos;
# seit Stufe 5c3 ohne UEBERNAHME, dafuer die Einstellungen von 5c1 und der km-Stand von 5c2a, die die Karte ueber die Teileliste fragt)
KARTE_KENNT = ["sensor.foxhome_lesesystem", "sensor.foxsun_prognose_heute", "sensor.foxsun_prognose_morgen",
               "sensor.foxsun_prognose_uebermorgen", "sensor.foxsun_prognose_in_3_tagen", "sensor.foxcar_ladestand", "sensor.foxcar_ladeart",
               "sensor.foxcar_strom_klimatisierung", "sensor.foxcar_strom_nebenverbrauch", "sensor.foxcar_restladezeit",
               "sensor.foxcar_ladeziel_erreicht", "sensor.foxcar_reicht_noch", "sensor.foxcar_fahrt", "sensor.foxsun_pv_rechnung",
               "sensor.foxsun_pv_rechnung_speicher", "sensor.foxsun_pv_ausblick", "sensor.foxcar_ladeziel", "sensor.foxcar_ladeplan_start",
               "sensor.foxcar_vorklima", "sensor.foxcar_nachladen", "switch.foxcar_laden", "number.foxcar_ladeleistung",
               "switch.foxcar_not_aus", "button.foxcar_ladung_beenden", "select.foxcar_lademodus", "switch.foxcar_waechter",
               "number.foxcar_reserve", "number.foxcar_vorlauf", "button.foxcar_nachladen", "switch.foxcar_vorklima_1",
               "switch.foxcar_vorklima_2", "time.foxcar_vorklima_1_zeit", "time.foxcar_vorklima_2_zeit", "text.foxcar_vorklima_1_tage",
               "text.foxcar_vorklima_2_tage", "sensor.foxcar_km_stand"]
if not _pfad.MIT_PV:  # ohne die PV-Rechnung des Betreibers (oeffentliches Repo, Stufe 6c) gibt es ihre drei Sensoren nicht
    KARTE_KENNT = [k for k in KARTE_KENNT if not k.startswith("sensor.foxsun_pv_")]


def check(name: str, bedingung: bool, detail: str = "") -> None:
    """Wie in den anderen Suiten: still, wenn es stimmt; sonst eine Zeile FEHLER (die zaehlen die Mutationsproben)."""
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:1500])


def ordner():
    o = tempfile.mkdtemp(prefix="foxhome_teileliste_")
    ORDNER.append(o)
    return o


class Fang(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.zeilen = []

    def emit(self, record):
        self.zeilen.append((record.levelname, record.getMessage()))


FANG = Fang()
logging.getLogger("custom_components.foxhome").addHandler(FANG)
logging.getLogger("custom_components.foxhome").setLevel(logging.DEBUG)


def einrichten(hass):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.SPEICHER, A.AUSSTEHEND):
        liste.clear()
    # mit Ladestation (kein register_fehlt): sonst legte FOXhome die Box nicht an, und deren feste IDs kennt die Karte auch
    e = A.Eintrag(entry_id=f"TL_{len(EINTRAEGE)}", options={})
    EINTRAEGE.append(e.entry_id)
    FANG.zeilen.clear()
    try:
        ok = asyncio.run(paket.async_setup_entry(hass, e))
    except Exception as err:  # noqa: BLE001 - das Ergebnis der Pruefung
        ok = f"{type(err).__name__}: {err}"
    return ok, e


class Verbindung:
    """Die Verbindung, ueber die HA die Antwort schickt (send_result, send_error)."""

    def __init__(self):
        self.ergebnisse, self.fehler = [], []

    def send_result(self, mid, daten):
        self.ergebnisse.append((mid, daten))

    def send_error(self, mid, code, text):
        self.fehler.append((mid, code, text))


def fragen(hass, mid=7):
    """Die Frage wie HA (ohne angemeldeten Befehl keine Antwort: dann fallen die Pruefungen, statt dass die Suite abbricht)."""
    v = Verbindung()
    handler = hass.ws_befehle.get(TL.BEFEHL)
    if handler is not None:
        handler(hass, v, {"id": mid, "type": TL.BEFEHL})
    return v


def registrieren(hass, entry, umbenannt=None, ohne=()):
    """HAs Registry wie nach dem Anlegen: jede Entitaet unter ihrer unique_id; umbenannt {feste ID: neue}, ohne: feste IDs ohne Eintrag."""
    umbenannt = umbenannt or {}
    hass.register = {}
    for ent in hass.entitaeten:
        uid, fest = getattr(ent, "_attr_unique_id", None), getattr(ent, "entity_id", None)
        if isinstance(uid, str) and isinstance(fest, str) and fest not in ohne:
            hass.register[(fest.split(".", 1)[0], "foxhome", uid)] = umbenannt.get(fest, fest)
    hass.fremde_eintraege = {"foxhome": [entry]}


def lesesystem(hass):
    return next((e for e in hass.entitaeten if getattr(e, "entity_id", None) == "sensor.foxhome_lesesystem"), None)


# ---------------------------------------------------------------------------------------------------------------------
# TL01-TL03: anmelden, merken, ohne Umbenennung
# ---------------------------------------------------------------------------------------------------------------------
h1 = A.Hass(ordner())
ok1, e1 = einrichten(h1)
befehl1 = dict(h1.ws_befehle)
ok1b, _e1b = einrichten(h1)
handler = befehl1.get("foxhome/teile")
check("TL01 angemeldet: die Einrichtung meldet foxhome/teile einmal je Lauf von HA an (ohne Schema, nur \"type\"); eine zweite Einrichtung "
      "meldet nichts doppelt",
      ok1 is True and ok1b is True and list(befehl1) == ["foxhome/teile"] and handler is not None
      and getattr(handler, "_ws_command", None) == "foxhome/teile" and getattr(handler, "_ws_schema", None) is False
      and h1.ws_befehle.get("foxhome/teile") is handler, f"{ok1} {ok1b} {list(befehl1)} {list(h1.ws_befehle)}")

h2 = A.Hass(ordner())
ok2, e2 = einrichten(h2)
fest2 = TE.feste_ids(e2.entry_id)
angelegt = [(getattr(x, "_attr_unique_id", None), getattr(x, "entity_id", None)) for x in h2.entitaeten]
mit_uid = [(u, f) for u, f in angelegt if isinstance(u, str)]
check("TL02 gemerkt: jede Entitaet, die FOXhome anlegt, mit ihrer festen entity_id zur unique_id, keine doppelt; darunter alle festen IDs, "
      "die die Karte kennt (Lesesystem, Prognosetage, FOXcar, Box)",
      ok2 is True and len(mit_uid) == len(angelegt) and fest2 == dict(mit_uid) and len(set(fest2.values())) == len(fest2)
      and all(k in set(fest2.values()) for k in KARTE_KENNT),
      f"{ok2} {len(mit_uid)}/{len(angelegt)} {len(fest2)} fehlt {[k for k in KARTE_KENNT if k not in set(fest2.values())]}")

registrieren(h2, e2)
v3 = fragen(h2)
a3 = v3.ergebnisse[0][1] if v3.ergebnisse else {}
ls = lesesystem(h2)
attr = ls.extra_state_attributes if ls is not None else {}
check("TL03 ohne Umbenennung: ids nennt jede feste ID unveraendert, Katalog, Prognosetage, Dienste und Bedienung gleich den Attributen am "
      "Sensor des Lesesystems; format 1",
      v3.fehler == [] and len(v3.ergebnisse) == 1 and v3.ergebnisse[0][0] == 7 and a3.get("format") == 1
      and a3.get("ids") == {f: f for f in fest2.values()} and all(a3.get(k) == attr.get(k) for k in ("katalog", "prognose_tage", "dienste",
                                                                                                    "bedienung"))
      and len(a3.get("katalog") or []) >= 20,
      f"{v3.fehler} {sorted(a3)} {[k for k in ('katalog', 'prognose_tage', 'dienste', 'bedienung') if a3.get(k) != attr.get(k)]}")

# ---------------------------------------------------------------------------------------------------------------------
# TL04-TL05: umbenannt, ohne Eintrag
# ---------------------------------------------------------------------------------------------------------------------
NEU = {"sensor.foxcar_ladestand": "sensor.mein_auto_ladestand", "sensor.foxsun_hausverbrauch": "sensor.haus_jetzt",
       "sensor.foxsun_prognose_heute": "sensor.sonne_heute", "switch.foxcar_laden": "switch.box_laden"}
registrieren(h2, e2, umbenannt=NEU)
a4 = (fragen(h2).ergebnisse or [(0, {})])[0][1]
kat4 = {g["name"]: g for g in a4.get("katalog") or []}
kat3 = {g["name"]: g for g in a3.get("katalog") or []}
# je Eintrag: FOXhomes eigene umbenannt (auch die Prognose von heute im Katalog), alle anderen wie vorher
erwartet4 = {n: NEU.get(g["entity_id"], g["entity_id"]) for n, g in kat3.items()}
anders4 = sorted(n for n in kat3 if kat4.get(n, {}).get("entity_id") != kat3[n]["entity_id"])
fremd4 = [n for n, g in kat3.items() if g["entity_id"] not in set(fest2.values())]
fremd_gleich = ({n: g["entity_id"] for n, g in kat4.items()} == erwartet4 and anders4 == ["auto_soc", "haus_w", "prognose_heute_kwh"]
                and len(fremd4) >= 3)
check("TL04 umbenannt: die neue entity_id in ids, im Katalog (Ladestand des Autos, Hausverbrauch, Prognose heute), in den Prognosetagen "
      "und in der "
      "Bedienung; Vorgaenger und fremde Entitaeten bleiben",
      all(a4.get("ids", {}).get(k) == v for k, v in NEU.items()) and kat4.get("auto_soc", {}).get("entity_id") == "sensor.mein_auto_ladestand"
      and kat4.get("haus_w", {}).get("entity_id") == "sensor.haus_jetzt"
      and kat4.get("auto_soc", {}).get("vorgaenger") == kat3.get("auto_soc", {}).get("vorgaenger") not in (None, "")
      and fremd_gleich and (a4.get("prognose_tage") or [None])[0] == "sensor.sonne_heute"
      and a4.get("prognose_tage", [])[1:] == a3.get("prognose_tage", [])[1:]
      and a4.get("bedienung", {}).get("laden", {}).get("entity_id") == "switch.box_laden"
      and a4.get("bedienung", {}).get("laden", {}).get("vorgaenger") == a3.get("bedienung", {}).get("laden", {}).get("vorgaenger"),
      f"{ {k: a4.get('ids', {}).get(k) for k in NEU} } {kat4.get('auto_soc')} {kat4.get('haus_w')} {a4.get('prognose_tage')} "
      f"{a4.get('bedienung', {}).get('laden')} {fremd_gleich} {anders4} {len(fremd4)}")

registrieren(h2, e2, ohne=("sensor.foxcar_ladestand",))
a5 = (fragen(h2).ergebnisse or [(0, {})])[0][1]
kat5 = {g["name"]: g for g in a5.get("katalog") or []}
check("TL05 ohne Eintrag in der Registry: die Entitaet fehlt in ids, ihre feste ID bleibt im Katalog",
      "sensor.foxcar_ladestand" not in a5.get("ids", {}) and len(a5.get("ids", {})) == len(fest2) - 1
      and kat5.get("auto_soc", {}).get("entity_id") == "sensor.foxcar_ladestand",
      f"{len(a5.get('ids', {}))} {len(fest2)} {kat5.get('auto_soc')}")

# ---------------------------------------------------------------------------------------------------------------------
# TL09: die Teile (seit Stufe 5d)
# ---------------------------------------------------------------------------------------------------------------------
EI = importlib.import_module("custom_components.foxhome.kern.einrichtung")
BE = importlib.import_module("custom_components.foxhome.bestand")


def mit_haushalt(haushalt):
    """Ein geladener Eintrag, dessen Ausfuehrer mit diesem Haushalt arbeitet (None: ohne Ausfuehrer)."""
    aus = types.SimpleNamespace(haushalt=haushalt) if haushalt is not None else None
    return types.SimpleNamespace(entry_id="TL_teile", runtime_data=types.SimpleNamespace(ausfuehrer=aus))


ARTEN9 = ("sonne", "speicher", "auto", "wallbox", "geraet")
h9 = e2.runtime_data.ausfuehrer.haushalt
soll9 = {art: len(h9.von(art)) for art in ARTEN9}
gross9 = EI.Haushalt(teile=[EI.Teil(EI.SPEICHER, "s1", "Speicher 1"), EI.Teil(EI.SPEICHER, "s2", "Speicher 2"),
                            EI.Teil(EI.GERAET, "g1", "Geraet 1", {EI.GERAET_DOSE: "switch.dose_1"}), EI.Teil(EI.AUTO, "a", "Auto")])
z9 = {name: TL.teile_zahlen(mit_haushalt(x)) for name, x in (("gross", gross9), ("leer", EI.Haushalt()), ("ohne", None))}
check("TL09 Teile (seit Stufe 5d): je Art eines Teils die Zahl im Haushalt des Ausfuehrers (der Bestand: Auto und Wallbox, die Geraete "
      "aus FOXdevs Liste), ohne Ausfuehrer der Bestand; ein Haushalt mit zwei Speichern, einem Geraet und einem Auto, einer ohne Teile",
      tuple(EI.ARTEN) == ARTEN9 and a3.get("teile") == soll9 and soll9["auto"] == 1 and soll9["wallbox"] == 1 and soll9["sonne"] == 0
      and soll9["geraet"] == len(h9.von("geraet")) and a4.get("teile") == soll9
      and z9["gross"] == {"sonne": 0, "speicher": 2, "auto": 1, "wallbox": 0, "geraet": 1}
      and z9["leer"] == {a: 0 for a in ARTEN9}
      and z9["ohne"] == {a: len(BE.haushalt().von(a)) for a in ARTEN9} and z9["ohne"]["auto"] == 1,
      f"{a3.get('teile')} {soll9} {z9}")

# TL10, TL11: Auto und seit (seit Stufe 5e)
# ---------------------------------------------------------------------------------------------------------------------
import datetime as _dt  # noqa: E402

be10 = TL.auto_angaben(mit_haushalt(None))
auto10 = EI.Haushalt(teile=[EI.Teil(EI.AUTO, "a", "Auto", {EI.AUTO_NAME: " Testauto ", EI.AUTO_MODELL: "Modell X", "app": "sensor.x_akku",
                                                         "tracker": " device_tracker.x ", EI.AUTO_KALENDER: "calendar.x",
                                                         EI.AUTO_MELDUNG: "x_meldung", "tempo": 5, "bewegung": ""})])
z10 = {name: TL.auto_angaben(mit_haushalt(x)) for name, x in (("auto", auto10), ("leer", EI.Haushalt()), ("gross", gross9))}
check("TL10 Auto (seit Stufe 5e): Name, Modell und die gelesenen Quellen aus dem Teil Auto (Rollen aus AUTO_GELESEN und der Kalender, "
      "nur Texte, ohne Rand), im Bestand App, Tracker und Kalender, nie Name, Modell oder die Meldung unter den Quellen; ohne Teil Auto leer",
      a3.get("auto") == TL.auto_angaben(e2) and a3.get("auto") == be10 and a4.get("auto") == be10
      and isinstance(be10.get("name"), str) and be10["name"] and isinstance(be10.get("modell"), str) and be10["modell"]
      and all(isinstance(be10["quellen"].get(r), str) and be10["quellen"][r] for r in ("app", "app_reichweite", "tracker", "bewegung", "kalender"))
      and not {"name", "modell", "meldung"} & set(be10["quellen"]) and set(be10["quellen"]) <= set(EI.AUTO_GELESEN) | {"kalender"}
      and z10["auto"] == {"name": "Testauto", "modell": "Modell X",
                          "quellen": {"app": "sensor.x_akku", "tracker": "device_tracker.x", "kalender": "calendar.x"}}
      and z10["leer"] == {} and z10["gross"] == {"name": "", "modell": "", "quellen": {}},
      f"{sorted(be10.get('quellen', {}))} {z10}")

wann11 = _dt.datetime(2026, 10, 25, 9, 30, tzinfo=_dt.timezone.utc)
s11 = (TL.seit(types.SimpleNamespace(created_at=wann11)), TL.seit(types.SimpleNamespace()), TL.seit(types.SimpleNamespace(created_at=None)))
check("TL11 seit (seit Stufe 5e): wann der Eintrag angelegt wurde (created_at als ISO), ohne Angabe null",
      s11 == ("2026-10-25T09:30:00+00:00", None, None) and "seit" in a3 and a3.get("seit") == TL.seit(e2), f"{s11} {a3.get('seit')}")

# TL12: Geraete und ihre Dosen (seit Stufe 4e, drittem Teil, 16.12.2026)
# ---------------------------------------------------------------------------------------------------------------------
geraete12 = EI.Haushalt(teile=[
    EI.Teil(EI.GERAET, EI.geraet_kennung("switch.dose_1"), "Bisher", {EI.GERAET_DOSE: "switch.dose_1"}),
    EI.Teil(EI.GERAET, EI.geraet_kennung("switch.dose_2"), "Umgezogen", {EI.GERAET_DOSE: " switch.dose_3 "}),
    EI.Teil(EI.GERAET, EI.geraet_kennung("geraet_1"), "Neu an der alten Dose", {EI.GERAET_DOSE: "switch.dose_2"}),
    EI.Teil(EI.GERAET, "g9", "Ohne Dose", {}), EI.Teil(EI.GERAET, EI.geraet_kennung("switch.dose_4"), "Dose leer", {EI.GERAET_DOSE: " "}),
    EI.Teil(EI.SPEICHER, "s1", "Speicher 1")])
z12 = {name: TL.geraete_dosen(mit_haushalt(x)) for name, x in (("geraete", geraete12), ("leer", EI.Haushalt()))}
be12 = TL.geraete_dosen(mit_haushalt(None))
check("TL12 Geraete (seit Stufe 4e, drittem Teil): je Geraet sein Schluessel (aus der Kennung des Teils) und die Dose von heute, ein "
      "umgezogenes mit der neuen Dose, eins mit \"geraet_\" und Zahl mit seiner; ohne Dose kein Eintrag; die Geraete aus FOXdevs Liste "
      "(bisherige: Schluessel gleich Dose); der Bestand allein hat keine Geraete",
      z12["geraete"] == {"switch.dose_1": "switch.dose_1", "switch.dose_2": "switch.dose_3", "geraet_1": "switch.dose_2"}
      and z12["leer"] == {} and a3.get("geraete") == TL.geraete_dosen(e2) and a4.get("geraete") == a3.get("geraete")
      and len(a3.get("geraete") or {}) == soll9["geraet"] and all(k == v for k, v in (a3.get("geraete") or {}).items())
      and be12 == {} and BE.haushalt().von(EI.GERAET) == (),
      f"{z12} {len(a3.get('geraete') or {})} {soll9['geraet']} {len(be12)}")

# ---------------------------------------------------------------------------------------------------------------------
# TL06-TL08: nicht geladen, ohne Websocket, entladen
# ---------------------------------------------------------------------------------------------------------------------
h2.fremde_eintraege = {"foxhome": []}
v6a = fragen(h2, 11)
ohne_daten = types.SimpleNamespace(entry_id="TL_ohne", runtime_data=None, state=types.SimpleNamespace(value="loaded"))
h2.fremde_eintraege = {"foxhome": [ohne_daten]}
v6b = fragen(h2, 12)
nicht_geladen = types.SimpleNamespace(entry_id=e2.entry_id, runtime_data=e2.runtime_data, state=types.SimpleNamespace(value="not_loaded"))
h2.fremde_eintraege = {"foxhome": [nicht_geladen]}
v6c = fragen(h2, 13)
check("TL06 nicht geladen: ohne Eintrag, mit einem ohne runtime_data oder einem nicht geladenen antwortet FOXhome mit dem Fehler not_loaded",
      [x.ergebnisse for x in (v6a, v6b, v6c)] == [[], [], []]
      and [[(m, c) for m, c, _t in x.fehler] for x in (v6a, v6b, v6c)] == [[(11, "not_loaded")], [(12, "not_loaded")], [(13, "not_loaded")]],
      f"{[(x.ergebnisse, x.fehler) for x in (v6a, v6b, v6c)]}")

h7 = A.Hass(ordner())
h7.ohne_websocket = True
ok7, _e7 = einrichten(h7)
warn7 = [z for s, z in FANG.zeilen if s == "WARNING"]
check("TL07 ohne Websocket: eine Warnung, die Einrichtung gelingt, Pfad, Lader und Zusatzmodul der Karte sind trotzdem angemeldet",
      ok7 is True and h7.ws_befehle == {} and len(warn7) == 1 and "foxhome/teile" in warn7[0] and len(h7.http.pfade) == 1
      and len(h7.http.ansichten) == 1 and len(h7.zusatzmodule) == 1, f"{ok7} {h7.ws_befehle} {warn7}")

vor8 = len(TE.feste_ids(e2.entry_id))
try:
    entladen = asyncio.run(paket.async_unload_entry(h2, e2))
except Exception as err:  # noqa: BLE001
    entladen = f"{type(err).__name__}: {err}"
check("TL08 entladen: die gemerkten IDs sind weg (die naechste Einrichtung merkt sie neu)",
      entladen is True and vor8 > 0 and TE.feste_ids(e2.entry_id) == {}, f"{entladen} {vor8} {len(TE.feste_ids(e2.entry_id))}")

for eid in EINTRAEGE:
    TE.zentrale_vergessen(eid)
for o in ORDNER:
    shutil.rmtree(o, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
