"""Pruefungen fuer Stufe 5c1 der Gliederung (12.12.2026; docs/gliederung_plan_2026-12-08.md, Abschnitt 5, Punkt 3, F6): die
Einstellungen des Autos als FOXhomes eigene Entitaeten am Geraet FOXcar (foxcar_einstellungen.py, auf den Plattformen number, switch,
time, text, select und button), mit eigenem Speicher (ohne ihn die Vorgaben; bis Stufe 5c2b einmal aus den Helfern uebernommen) und
als Erzeuger 5c der Quellenweiche. Wie 2, 3a und 4a sie lesen, pruefen auch deren Suiten (test_quellenweiche.py, test_uebernahme*.py).

  FE01  die zwoelf Felder: je Schluessel eine Rolle der Saat (migration.SAAT_ROLLEN; bis Stufe 5c2b im Untereintrag des Autos, seitdem
        nicht mehr im Bestand), feste Kennung <Plattform>.foxcar_<Objekt>,
        die Bereiche der Zahlen wie die Helfer beim Betreiber, gueltige Vorgaben, eindeutige Kennungen
  FE02  pruefen: Zahlen im Bereich, auf den Schritt gerundet; an/aus; Zeit HH:MM[:SS]; Tage 1-7 (hoechstens sieben, leer erlaubt);
        Lademodus; Knopf als ISO-Zeit; alles andere ungueltig; als_text wie HA
  FE03  erster Start ohne Speicher (ein neuer Haushalt): vor dem Start von HA nicht bereit, die Entitaeten nicht verfuegbar; beim Start
        seit Stufe 5c2b die Vorgaben (bis dahin einmal die Werte der Helfer), als letzter Wechsel der Start, Herkunft vorgabe, eine Zeile
        im Log, gespeichert; die alten Helfer in HA zaehlen nicht, niemand hoert auf sie; die Leser lesen die Werte als Text wie HA
  FE04  mit Speicher (so beginnt die Anlage mit 5c2b: mit dem Speicher, den 5c1 bei der Uebernahme schrieb): bereit schon beim Laden,
        die Werte und Zeiten aus dem Speicher; die Helfer zaehlen nicht (auch beim Start nicht)
  FE05  Speicher nicht lesbar: eine Warnung, beim Start die Vorgaben (bis Stufe 5c2b die Werte der Helfer), nie gespeichert (auch nicht
        beim Entladen)
  FE06  setzen: ungueltig oder gleich aendert nichts; sonst Wert, Zeit, von Hand, Herkunft, gespeichert, und die Abonnenten hoeren den
        Wechsel als Text wie HA (alt, neu); ein Abonnent mit Fehler haelt die anderen nicht auf
  FE07  die Entitaeten: zwoelf am Geraet FOXcar, im Teil FOXcar, feste Kennungen, eindeutige unique_id, Namen, Kategorie Konfiguration
        fuer Zahlen, Zeiten und Tage, keine Abfrage; sie schreiben ihren Zustand nur bei einer Aenderung
  FE08  die Bedienung je Plattform (Zahl, Schalter, Zeit, Tage, Auswahl, Knopf); ein ungueltiger Wert wirft ValueError und aendert
        nichts; ein Mensch (user_id im Kontext) zaehlt als von Hand; zwei Drucke in derselben Zeit sind zwei Wechsel
  FE09  seit Stufe 5c2b kein Rueckkanal von den alten Helfern mehr (bis dahin wurde eine Aenderung von aussen Einstellung, mit von Hand,
        der Knopf ein Druck): eine Aenderung an ihnen, auch von Hand, aendert nichts; niemand hoert auf sie; kein Dienst
  FE10  3a setzt Lademodus und einmalige Abfahrt im Prozess (eigen, kein Dienst an einen Helfer, gezaehlt wie vorher der Dienst) und
        nimmt seinen eigenen Lademodus nicht als Wahl; eine Wahl an select.foxcar_lademodus ist eine (von Hand)
  FE11  Entladen speichert den letzten Stand; danach aendert die Instanz nichts mehr
  FE12  die Plattformdateien: ohne Einstellungen keine Entitaet, mit ihnen genau die der Plattform; V13: das Modul ruft keinen Dienst
        und liest keine fremden Zustaende (bis Stufe 5c2b nur bei der Uebernahme)

    /opt/homebrew/bin/python3.14 -I -B tests/test_foxcar_einstellungen.py
"""

from __future__ import annotations

import asyncio
import copy
import importlib
import logging
import os
import shutil
import sys
import tempfile
import types
from datetime import datetime, time as dtime, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

FE = importlib.import_module("custom_components.foxhome.foxcar_einstellungen")
BESTAND = importlib.import_module("custom_components.foxhome.bestand")
MIG = importlib.import_module("custom_components.foxhome.migration")
TE = importlib.import_module("custom_components.foxhome.teile")
QW = importlib.import_module("custom_components.foxhome.quellenweiche")
L = importlib.import_module("custom_components.foxhome.kern.laden")

ZAHL = 0
FEHLER = []
ORDNER = []
NUTZER = "nutzer-probe"


def check(name: str, bedingung: bool, detail: str = "") -> None:
    """Wie in den anderen Suiten: still, wenn es stimmt; sonst eine Zeile FEHLER (die zaehlen die Mutationsproben)."""
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:1500])


class Fang(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.zeilen = []

    def emit(self, record):
        self.zeilen.append((record.levelname, record.getMessage()))


FANG = Fang()
logging.getLogger("custom_components.foxhome").addHandler(FANG)
logging.getLogger("custom_components.foxhome").setLevel(logging.DEBUG)

T0 = datetime(2026, 12, 12, 3, 0, tzinfo=timezone.utc).timestamp()
# Seit Stufe 5c2b nennt der Bestand die alten Helfer der zwoelf nicht mehr (die Migration 1.7 nimmt ihre Rollen aus dem Untereintrag);
# in HA bleiben sie, bis der Betreiber sie freigibt, und FOXhome liest sie nicht. Die Pruefung legt sie unter erfundenen Namen an (bis
# dahin HELFER = BESTAND.AUTO[k]).
HA_DOMAENE = {"number": "input_number", "switch": "input_boolean", "time": "input_datetime", "text": "input_text",
              "select": "input_select", "button": "input_button"}
ALT = {k: f"{HA_DOMAENE[f.plattform]}.alter_helfer_{k}" for k, f in FE.FELDER.items()}
# die Helfer in HA (bis Stufe 5c2b vor der Uebernahme): Wert und Zeit des letzten Wechsels; reserve ausserhalb des Bereichs, vk2_zeit fehlt
SAAT = {"vorlauf": ("45.0", T0 - 86400), "reserve": ("99.0", T0 - 3600), "akku_netto": ("77.0", T0 - 5 * 86400),
        "vk1_an": ("on", T0 - 7200), "vk1_zeit": ("06:45:00", T0 - 7300), "vk1_tage": ("12345", T0 - 7400), "vk2_an": ("off", T0 - 600),
        "vk2_tage": ("67", T0 - 700), "waechter": ("on", T0 - 1800), "lademodus": ("abfahrt", T0 - 900),
        "nachladen_knopf": ("2026-12-05T10:00:00+00:00", T0 - 6 * 86400)}
ERWARTET = {"vorlauf": 45.0, "reserve": 20.0, "akku_netto": 77.0, "vk1_an": True, "vk1_zeit": "06:45:00", "vk1_tage": "12345",
            "vk2_an": False, "vk2_zeit": "07:00:00", "vk2_tage": "67", "waechter": True, "lademodus": "abfahrt",
            "nachladen_knopf": "2026-12-05T10:00:00+00:00"}
VORGABE = {"reserve", "vk2_zeit"}
VORGABEN = {k: f.vorgabe for k, f in FE.FELDER.items()}
# Seit Stufe 5c2b: der Speicher, wie ihn 5c1 bei der Uebernahme aus den Helfern (SAAT) schrieb; mit ihm beginnt die Anlage mit 5c2b
SPEICHER_5C1 = {"werte": dict(ERWARTET), "geaendert": {k: (T0 if k in VORGABE else SAAT[k][1]) for k in FE.FELDER},
                "uebernahme": None, "herkunft": {k: ("vorgabe" if k in VORGABE else "helfer") for k in FE.FELDER},
                "gespeichert": None}


def ordner():
    o = tempfile.mkdtemp(prefix="foxhome_einstellungen_")
    ORDNER.append(o)
    return o


def leeren(speicher=True):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.AUSSTEHEND):
        liste.clear()
    if speicher:
        A.SPEICHER.clear()


def einrichten(saat=SAAT, speicher=True, entry_id="eintrag1", vorher=None):
    """Ein HA mit den alten Helfern (saat) und FOXhome eingerichtet; speicher=False laesst A.SPEICHER stehen (zweiter Lauf), vorher legt
    den Speicher der Einstellungen vor dem Laden an."""
    leeren(speicher)
    if vorher is not None:
        A.SPEICHER[FE.SPEICHER_SCHLUESSEL] = copy.deepcopy(vorher)
    hass = A.Hass(ordner())
    for k, (wert, t) in saat.items():
        hass.states.werte[ALT[k]] = A.Zustand(wert, {}, geaendert=t)
    e = A.Eintrag(entry_id=entry_id, options={})
    FANG.zeilen.clear()
    ok = asyncio.run(paket.async_setup_entry(hass, e))
    return hass, e, ok


def start_von(objekt):
    return [f for f in A.STARTS if getattr(f, "__self__", None) is objekt]


def alle_starten(hass):
    for f in list(A.STARTS):
        f(hass)
    for _ in range(50):  # Erzeuger2 sieht alle 0,1 s nach, ob 2 seinen Stand hat
        offen = [s for s in A.SPAETER if s[2] and s[0] < 1]
        if not offen:
            break
        for s in offen:
            s[2] = False
            s[1](None)


def einstellungen_in(hass):
    return {x.SCHLUESSEL: x for x in hass.entitaeten if isinstance(x, FE.EinstellungEntitaet)}


def dienste(hass):
    """(Domain, Dienst, Daten) je echtem Aufruf. Die Attrappe legt je Aufruf (Argumente, Schluesselwoerter) ab (tests/_ha_attrappe.py)."""
    aus = []
    for argumente, schluessel in hass.services.echte_aufrufe():
        a = tuple(argumente) + (None, None, None)
        aus.append((a[0], a[1], a[2] if a[2] is not None else (schluessel or {}).get("service_data")))
    return aus


def mensch(z):
    z.context = A.Context(user_id=NUTZER)
    return z


# ---------------------------------------------------------------------------------------------------------------------
# FE01-FE02: Felder und Pruefen
# ---------------------------------------------------------------------------------------------------------------------
BEREICHE = {"vorlauf": (15.0, 120.0, 1.0, "min"), "reserve": (5.0, 50.0, 1.0, "%"), "akku_netto": (50.0, 100.0, 0.1, "kWh")}
check("FE01 die zwoelf Felder: je Schluessel eine Rolle der Saat (bis Stufe 5c2b im Untereintrag des Autos, seitdem nicht mehr im "
      "Bestand), feste Kennung <Plattform>.foxcar_<Objekt>, die Bereiche der Zahlen wie die Helfer beim Betreiber, gueltige Vorgaben, "
      "eindeutige Kennungen",
      len(FE.FELDER) == 12 and all(k in MIG.SAAT_ROLLEN and k not in BESTAND.AUTO for k in FE.FELDER)
      and {k: f.bereich for k, f in FE.FELDER.items() if f.plattform == FE.NUMBER} == BEREICHE
      and [f.plattform for f in FE.FELDER.values()].count(FE.SWITCH) == 3 and [f.plattform for f in FE.FELDER.values()].count(FE.TIME) == 2
      and [f.plattform for f in FE.FELDER.values()].count(FE.TEXT) == 2
      and all(f.entity_id == f"{f.plattform}.foxcar_{f.objekt}" for f in FE.FELDER.values())
      and len({f.entity_id for f in FE.FELDER.values()}) == 12
      and all(FE.pruefen(k, f.vorgabe) == (True, f.vorgabe) for k, f in FE.FELDER.items())
      and FE.FELDER["lademodus"].vorgabe == "offen" and FE.LADEMODI == ("offen", "sofort", "abfahrt", "nicht")
      and FE.FoxcarEinstellungen.LIEFERT == tuple(FE.FELDER),
      str({k: (f.entity_id, f.bereich) for k, f in FE.FELDER.items()}))

pr = FE.pruefen
check("FE02 pruefen: Zahlen im Bereich, auf den Schritt gerundet; an/aus; Zeit HH:MM[:SS]; Tage 1-7 (hoechstens sieben, leer erlaubt); "
      "Lademodus; Knopf als ISO-Zeit; alles andere ungueltig; als_text wie HA",
      pr("vorlauf", "45.4") == (True, 45.0) and pr("vorlauf", 120) == (True, 120.0) and pr("vorlauf", 14.9)[0] is False
      and pr("vorlauf", 121)[0] is False and pr("vorlauf", "abc")[0] is False and pr("vorlauf", float("nan"))[0] is False
      and pr("vorlauf", None)[0] is False and pr("akku_netto", "77.04") == (True, 77.0) and pr("akku_netto", 77.06) == (True, 77.1)
      and pr("vk1_an", True) == (True, True) and pr("vk1_an", "off") == (True, False) and pr("vk1_an", "ja")[0] is False
      and pr("vk1_zeit", "6:45")[0] is False and pr("vk1_zeit", "06:45") == (True, "06:45:00")
      and pr("vk1_zeit", "23:59:59") == (True, "23:59:59") and pr("vk1_zeit", "24:00")[0] is False
      and pr("vk1_zeit", dtime(5, 30)) == (True, "05:30:00") and pr("vk1_zeit", None)[0] is False
      and pr("vk1_tage", "") == (True, "") and pr("vk1_tage", "1234567") == (True, "1234567") and pr("vk1_tage", "12345678")[0] is False
      and pr("vk1_tage", "08")[0] is False and pr("vk1_tage", None) == (True, "")
      and pr("lademodus", "sofort") == (True, "sofort") and pr("lademodus", "Sofort")[0] is False
      and pr("nachladen_knopf", None) == (True, None) and pr("nachladen_knopf", "2026-12-12T03:00:00+00:00")[0] is True
      and pr("nachladen_knopf", "gestern")[0] is False
      and FE.als_text("vorlauf", 45.0) == "45.0" and FE.als_text("vk1_an", True) == "on" and FE.als_text("vk2_an", False) == "off"
      and FE.als_text("nachladen_knopf", None) == "unknown" and FE.als_text("lademodus", "nicht") == "nicht")

# ---------------------------------------------------------------------------------------------------------------------
# FE03: erster Start ohne Speicher
# ---------------------------------------------------------------------------------------------------------------------
# die alten Helfer stehen in HA (SAAT); seit Stufe 5c2b liest FOXhome sie nicht (bis dahin uebernahm dieser Start sie einmal)
hass0, e0, ok0 = einrichten()
s0 = e0.runtime_data
ein0 = s0.einstellungen
ein0.uhr = lambda: T0
ents0 = einstellungen_in(hass0)
for x in ents0.values():
    asyncio.run(x.async_added_to_hass())
vorher = (ein0.bereit, [x.available for x in ents0.values()], s0.laden.weiche.wert("5c", "lademodus"))
geweckt = []  # ein Leser, der vor dem Start wartet (wenn_bereit), wird beim Start geweckt, einmal
ein0.wenn_bereit(lambda: geweckt.append(("vorher", ein0.bereit)))
starts = start_von(ein0)
for f in starts:
    f(hass0)
ein0.wenn_bereit(lambda: geweckt.append(("danach", ein0.bereit)))
gebunden_3a = s0.laden.gebunden
w_lm = s0.laden.weiche.wert("5c", "lademodus")
w_vl = s0.laden.weiche.wert("5c", "vorlauf")
gespeichert = A.SPEICHER.get(FE.SPEICHER_SCHLUESSEL) or {}
info = [z for z in FANG.zeilen if z[0] == "INFO" and "mit den Vorgaben begonnen" in z[1]]
hoeren_alt = [ids for ids, f in A.ZUSTANDSHOERER if set(ids) & set(ALT.values())]
check("FE03 erster Start ohne Speicher (ein neuer Haushalt): vor dem Start von HA nicht bereit, die Entitaeten nicht verfuegbar, kein "
      "Wert fuer die Leser; beim Start seit Stufe 5c2b die Vorgaben (bis dahin einmal die Werte der Helfer), als letzter Wechsel der "
      "Start, Herkunft vorgabe, eine Zeile im Log, gespeichert; die alten Helfer in HA zaehlen nicht, niemand hoert auf sie; die Leser "
      "lesen den Text wie HA",
      ok0 is True and vorher == (False, [False] * 12, None) and len(starts) == 1 and ein0.bereit
      and ein0.werte == VORGABEN and ein0.werte != ERWARTET and all(x.available for x in ents0.values())
      and all(ein0.geaendert[k] == T0 for k in FE.FELDER) and all(h == "vorgabe" for h in ein0.herkunft.values())
      and not any(ein0.hand.values()) and ein0.uebernahme is None and len(info) == 1
      and geweckt == [("vorher", True), ("danach", True)]
      and gespeichert.get("werte") == VORGABEN and gespeichert.get("uebernahme") is None and not hoeren_alt
      and w_lm is not None and (w_lm.zustand, w_lm.geaendert) == ("offen", T0) and w_vl.zustand == "30.0"
      and gebunden_3a.get("lademodus") == ("5c", "lademodus") and gebunden_3a.get("knopf") == ("5c", "nachladen_knopf"),
      (vorher, ein0.werte, ein0.herkunft, info, w_lm, hoeren_alt))
asyncio.run(paket.async_unload_entry(hass0, e0))

# Seit Stufe 5c2b beginnen die weiteren Pruefungen mit dem Speicher, den 5c1 bei der Uebernahme schrieb (so beginnt die Anlage mit 5c2b;
# bis dahin uebernahm dieser Lauf die Helfer selbst). Die alten Helfer in HA stehen anders: Sie zaehlen nicht.
hass, e1, ok = einrichten(dict(SAAT, lademodus=("nicht", T0 - 60), vorlauf=("90.0", T0 - 60)), vorher=SPEICHER_5C1)
s = e1.runtime_data
ein = s.einstellungen
ein.uhr = lambda: T0
bereit_geladen = ein.bereit
ents = einstellungen_in(hass)
for x in ents.values():
    asyncio.run(x.async_added_to_hass())
for f in start_von(ein):
    f(hass)
w_lm = s.laden.weiche.wert("5c", "lademodus")
check("FE04 mit dem Speicher von 5c1 (so beginnt die Anlage mit 5c2b): bereit schon beim Laden, die Werte und Zeiten aus dem Speicher, "
      "Herkunft speicher; die alten Helfer in HA zaehlen nicht (auch beim Start nicht); die Leser lesen den Lademodus mit dem letzten "
      "Wechsel aus dem Speicher",
      ok is True and bereit_geladen is True and ein.werte == ERWARTET and ein.geaendert == SPEICHER_5C1["geaendert"]
      and all(h == "speicher" for h in ein.herkunft.values()) and ein.uebernahme is None
      and w_lm is not None and (w_lm.zustand, w_lm.geaendert) == ("abfahrt", T0 - 900),
      (ein.werte, ein.herkunft, w_lm))

# ---------------------------------------------------------------------------------------------------------------------
# FE06: setzen (an der Instanz), FE07: die Entitaeten
# ---------------------------------------------------------------------------------------------------------------------
gehoert = []


def kaputt(*_a):
    raise RuntimeError("Probe")


ab_kaputt = ein.abonnieren(kaputt)
ab_hoeren = ein.abonnieren(lambda k, alt, neu, t: gehoert.append((k, alt.zustand if alt else None, neu.zustand, t)))
geschrieben = {k: getattr(x, "geschrieben", 0) for k, x in ents.items()}
ein.uhr = lambda: T0 + 60
r_ungueltig = ein.setzen("vorlauf", 200)
r_gleich = ein.setzen("vorlauf", "45")
r_fremd = ein.setzen("gibt_es_nicht", 1)
try:
    r_ok = ein.setzen("vorlauf", 50, hand=True)
except RuntimeError:
    r_ok = "Abbruch"
geschrieben_nach = {k: getattr(x, "geschrieben", 0) for k, x in ents.items()}
warnung = [z for z in FANG.zeilen if z[0] == "WARNING" and "beim Melden der Einstellung vorlauf" in z[1]]
check("FE06 setzen: ungueltig, gleich oder unbekannt aendert nichts; sonst Wert, Zeit, von Hand, Herkunft, gespeichert, die Abonnenten "
      "hoeren den Wechsel als Text wie HA (alt, neu); ein Abonnent mit Fehler haelt die anderen nicht auf (eine Warnung)",
      (r_ungueltig, r_gleich, r_fremd, r_ok) == (False, False, False, True) and ein.werte["vorlauf"] == 50.0
      and ein.geaendert["vorlauf"] == T0 + 60 and ein.hand["vorlauf"] is True and ein.herkunft["vorlauf"] == "gesetzt"
      and A.SPEICHER[FE.SPEICHER_SCHLUESSEL]["werte"]["vorlauf"] == 50.0 and gehoert == [("vorlauf", "45.0", "50.0", T0 + 60)]
      and len(warnung) == 1 and ein.von_hand("vorlauf") is True
      and {k: geschrieben_nach[k] - geschrieben[k] for k in ents} == {k: (1 if k == "vorlauf" else 0) for k in ents},
      (r_ungueltig, r_gleich, r_fremd, r_ok, gehoert, warnung))
ab_kaputt()
ab_hoeren()

KONFIG = {"vorlauf", "reserve", "akku_netto", "vk1_zeit", "vk1_tage", "vk2_zeit", "vk2_tage"}
ladestand = next((x for x in hass.entitaeten if getattr(x, "entity_id", None) == "sensor.foxcar_ladestand"), None)
check("FE07 die Entitaeten: zwoelf am Geraet FOXcar, im Teil FOXcar (Untereintrag wie der Ladestand), feste Kennungen, eindeutige "
      "unique_id, Namen, Kategorie Konfiguration fuer Zahlen, Zeiten und Tage, keine Abfrage",
      sorted(ents) == sorted(FE.FELDER) and all(x.entity_id == FE.FELDER[k].entity_id for k, x in ents.items())
      and {x._attr_unique_id for x in ents.values()} == {f"eintrag1_foxcar_einstellung_{k}" for k in FE.FELDER}
      and all(x._attr_device_info["name"] == "FOXcar" for x in ents.values())
      and all(getattr(x, TE.TEIL_ATTRIBUT, None) == TE.FOXCAR for x in ents.values())
      and ladestand is not None and all(hass.config_entries.untereintrag_von[id(x)] == hass.config_entries.untereintrag_von[id(ladestand)]
                                        for x in ents.values())
      and all(A.name_in_ha(x) == f"FOXcar {FE.FELDER[k].name}" for k, x in ents.items())
      and {k for k, x in ents.items() if getattr(x, "_attr_entity_category", None) == FE.EntityCategory.CONFIG} == KONFIG
      and all(x.should_poll is False for x in ents.values()) and TE.feste_ids("eintrag1").get("eintrag1_foxcar_einstellung_lademodus")
      == "select.foxcar_lademodus",
      str([(k, x.entity_id, A.name_in_ha(x), getattr(x, "_attr_entity_category", None)) for k, x in ents.items()]))

# ---------------------------------------------------------------------------------------------------------------------
# FE08: die Bedienung je Plattform
# ---------------------------------------------------------------------------------------------------------------------
ein.uhr = lambda: T0 + 120
zahl, schalter, zeit, tage, wahl, knopf = (ents["vorlauf"], ents["vk1_an"], ents["vk1_zeit"], ents["vk1_tage"], ents["lademodus"],
                                           ents["nachladen_knopf"])
werfen = []
for aufruf in (lambda: zahl.async_set_native_value(500), lambda: zeit.async_set_value("25:00"), lambda: tage.async_set_value("8"),
               lambda: wahl.async_select_option("bald")):
    try:
        asyncio.run(aufruf())
        werfen.append(False)
    except ValueError:
        werfen.append(True)
unveraendert = (ein.werte["vorlauf"], ein.werte["vk1_zeit"], ein.werte["vk1_tage"], ein.werte["lademodus"])
zahl._context = A.Context(user_id=NUTZER)
asyncio.run(zahl.async_set_native_value(60))
asyncio.run(schalter.async_turn_off())
asyncio.run(zeit.async_set_value(dtime(5, 30)))
asyncio.run(tage.async_set_value("135"))
wahl._context = A.Context(user_id=NUTZER)
asyncio.run(wahl.async_select_option("nicht"))
d0 = ein.werte["nachladen_knopf"]
asyncio.run(knopf.async_press())
d1 = ein.werte["nachladen_knopf"]
asyncio.run(knopf.async_press())
d2 = ein.werte["nachladen_knopf"]
check("FE08 die Bedienung je Plattform; ein ungueltiger Wert wirft ValueError und aendert nichts; ein Mensch zaehlt als von Hand, eine "
      "Automation nicht; zwei Drucke in derselben Zeit sind zwei Wechsel",
      werfen == [True] * 4 and unveraendert == (50.0, "06:45:00", "12345", "abfahrt")
      and (zahl.native_value, ein.hand["vorlauf"]) == (60.0, True)
      and (schalter.is_on, ein.werte["vk1_an"], ein.hand["vk1_an"]) == (False, False, False)
      and (zeit.native_value, ein.werte["vk1_zeit"]) == (dtime(5, 30), "05:30:00") and (tage.native_value, ein.werte["vk1_tage"]) == ("135", "135")
      and (wahl.current_option, ein.hand["lademodus"]) == ("nicht", True) and wahl._attr_options == list(FE.LADEMODI)
      and d0 == "2026-12-05T10:00:00+00:00" and d1 == FE.iso(T0 + 120) and d2 != d1 and d2.startswith(FE.iso(T0 + 120)[:19])
      # die Attrappe kennt HAs Eigenschaften nicht, nur die Felder dahinter (_attr_...), wie HA sie liest
      and (zahl._attr_native_min_value, zahl._attr_native_max_value, zahl._attr_native_step) == (15.0, 120.0, 1.0)
      and zahl._attr_native_unit_of_measurement == "min" and zahl._attr_mode == "box" and tage._attr_pattern == FE.TAGE_MUSTER
      and (tage._attr_native_min, tage._attr_native_max) == (0, 7),
      (werfen, unveraendert, zahl.native_value, schalter.is_on, zeit.native_value, tage.native_value, wahl.current_option, d0, d1, d2))

# ---------------------------------------------------------------------------------------------------------------------
# FE09: seit Stufe 5c2b kein Rueckkanal von den alten Helfern mehr (bis dahin _helfer_geaendert: eine Aenderung von aussen wurde
# Einstellung, mit von Hand, der Knopf ein Druck; nicht der erste Zustand und nichts von oder nach unknown oder unavailable)
# ---------------------------------------------------------------------------------------------------------------------
n_dienste = len(dienste(hass))
vorher9 = (dict(ein.werte), dict(ein.hand), dict(ein.geaendert), dict(ein.herkunft))
ein.uhr = lambda: T0 + 180
A.wechsel(hass, ALT["reserve"], mensch(A.Zustand("30.0", {}, geaendert=T0 + 180)), T0 + 180)
A.wechsel(hass, ALT["vk2_tage"], A.Zustand("56", {}, geaendert=T0 + 183), T0 + 183)
A.wechsel(hass, ALT["waechter"], mensch(A.Zustand("off", {}, geaendert=T0 + 184)), T0 + 184)
A.wechsel(hass, ALT["lademodus"], mensch(A.Zustand("sofort", {}, geaendert=T0 + 184)), T0 + 184)
A.wechsel(hass, ALT["nachladen_knopf"], mensch(A.Zustand("2026-12-12T03:03:05+00:00", {}, geaendert=T0 + 185)), T0 + 185)
check("FE09 seit Stufe 5c2b kein Rueckkanal von den alten Helfern mehr (bis dahin wurde eine Aenderung von aussen Einstellung, der Knopf "
      "ein Druck): Aenderungen an ihnen, auch von Hand, aendern nichts; niemand hoert auf sie; dabei kein Dienst",
      (dict(ein.werte), dict(ein.hand), dict(ein.geaendert), dict(ein.herkunft)) == vorher9 and len(dienste(hass)) == n_dienste
      and not [ids for ids, f in A.ZUSTANDSHOERER if getattr(f, "__self__", None) is ein]
      and not [ids for ids, f in A.ZUSTANDSHOERER if set(ids) & set(ALT.values())],
      (ein.werte, ein.hand))

# ---------------------------------------------------------------------------------------------------------------------
# FE10: 3a setzt im Prozess
# ---------------------------------------------------------------------------------------------------------------------
alle_starten(hass)
la = s.laden
ein.uhr = lambda: T0 + 240
n0 = len(dienste(hass))
gewaehlt0 = la.gewaehlt
z_start = (la.z.lademodus, la.z.lademodus_seit, la.z.lademodus_hand) if la.z is not None else None
# der Wettlauf: der Kern ist schon bei "nicht", der Aufruf fuer "sofort" kommt erst jetzt an (vorher erkannte 3a ihn am eigenen Kontext)
la.z = la.z.__class__(**{**la.z.__dict__, "lademodus": "nicht"}) if la.z is not None else None
asyncio.run(la._rufen(L.Aufruf(T0 + 240, "ladeplan", "setzen", "lademodus", '{"option": "sofort"}')))
eigen_lm = (ein.werte["lademodus"], ein.herkunft["lademodus"], ein.hand["lademodus"], la.gewaehlt is gewaehlt0)
hoert_helfer = any(ALT["lademodus"] in ids for ids, f in A.ZUSTANDSHOERER if getattr(f, "__self__", None) is la)
asyncio.run(la._rufen(L.Aufruf(T0 + 241, "vorklima", "aus", "vk2_an", "{}")))
ein.setzen("vk2_an", True)
asyncio.run(la._rufen(L.Aufruf(T0 + 242, "vorklima", "aus", "vk2_an", "{}")))
eigen_vk = (ein.werte["vk2_an"], ein.herkunft["vk2_an"])
# die Wahl von aussen: FOXcar an select.foxcar_lademodus (ein Mensch)
wahl._context = A.Context(user_id=NUTZER)
asyncio.run(wahl.async_select_option("abfahrt"))
check("FE10 3a setzt Lademodus und einmalige Abfahrt im Prozess (eigen, kein Dienst an einen Helfer, gezaehlt) und nimmt seinen eigenen "
      "Lademodus nicht als Wahl; eine Wahl an select.foxcar_lademodus ist eine (von Hand)",
      la.bereit and z_start == ("nicht", T0 + 120, True) and not hoert_helfer
      and eigen_lm == ("sofort", "eigen", False, True) and eigen_vk == (False, "eigen")
      and not [d for d in dienste(hass)[n0:] if str(d[0]).startswith("input_")]
      and la.aufrufe.get("lademodus", 0) >= 1 and la.aufrufe.get("abfahrt_aus", 0) >= 2
      and isinstance(la.gewaehlt, dict) and la.gewaehlt.get("wert") == "abfahrt" and la.gewaehlt.get("von_hand") is True,
      (z_start, hoert_helfer, eigen_lm, eigen_vk, dienste(hass)[n0:], dict(la.aufrufe), la.gewaehlt))

# ---------------------------------------------------------------------------------------------------------------------
# FE11: Entladen, FE04: mit Speicher
# ---------------------------------------------------------------------------------------------------------------------
stand = dict(ein.werte)
A.SPEICHER.pop(FE.SPEICHER_SCHLUESSEL, None)  # so sieht man, dass das Entladen selbst speichert
asyncio.run(paket.async_unload_entry(hass, e1))
nach_entladen = ein.setzen("vorlauf", 90)
check("FE11 Entladen speichert den letzten Stand; danach aendert die Instanz nichts mehr",
      (A.SPEICHER.get(FE.SPEICHER_SCHLUESSEL) or {}).get("werte") == stand and nach_entladen is False
      and ein.werte["vorlauf"] == stand["vorlauf"],
      ((A.SPEICHER.get(FE.SPEICHER_SCHLUESSEL) or {}).get("werte"), stand))

gespeichert = copy.deepcopy(A.SPEICHER)
anders = dict(SAAT, lademodus=("nicht", T0 + 300), vorlauf=("30.0", T0 + 300))  # die Helfer stehen inzwischen anders
leeren()
A.SPEICHER.update(copy.deepcopy(gespeichert))
hass2, e2, ok2 = einrichten(anders, speicher=False)
ein2 = e2.runtime_data.einstellungen
bereit_beim_laden = ein2.bereit
for f in start_von(ein2):
    f(hass2)
check("FE04 mit Speicher: bereit schon beim Laden, die Werte und Zeiten aus dem Speicher; die Helfer zaehlen nicht mehr (auch beim Start "
      "nicht)",
      ok2 is True and bereit_beim_laden is True and ein2.werte == stand
      and ein2.geaendert == gespeichert[FE.SPEICHER_SCHLUESSEL]["geaendert"]
      and all(h == "speicher" for h in ein2.herkunft.values()) and ein2.uebernahme is None,
      (ein2.werte, stand))
asyncio.run(paket.async_unload_entry(hass2, e2))

# ---------------------------------------------------------------------------------------------------------------------
# FE05: Speicher nicht lesbar
# ---------------------------------------------------------------------------------------------------------------------
GUT = FE.Store


class KaputterSpeicher(GUT):
    async def async_load(self):
        raise OSError("Probe")


FE.Store = KaputterSpeicher
try:
    hass3, e3, ok3 = einrichten()
finally:
    FE.Store = GUT
ein3 = e3.runtime_data.einstellungen
ein3.uhr = lambda: T0
warn3 = [z for z in FANG.zeilen if z[0] == "WARNING" and "Speicher der Einstellungen nicht gelesen" in z[1]]
vor3 = ein3.bereit
for f in start_von(ein3):
    f(hass3)
ein3.setzen("vorlauf", 33)
asyncio.run(paket.async_unload_entry(hass3, e3))
check("FE05 Speicher nicht lesbar: eine Warnung, beim Start die Vorgaben (bis Stufe 5c2b die Werte der Helfer), nie gespeichert (auch "
      "nicht beim Entladen)",
      ok3 is True and len(warn3) == 1 and "OSError" in warn3[0][1] and vor3 is False
      and {k: v for k, v in ein3.werte.items() if k != "vorlauf"} == {k: v for k, v in VORGABEN.items() if k != "vorlauf"}
      and ein3.werte["vorlauf"] == 33.0 and FE.SPEICHER_SCHLUESSEL not in A.SPEICHER and FE.SPEICHER_SCHLUESSEL not in A.AUSSTEHEND
      and ein3.anzeige()["speicher_fehler"].startswith("OSError"),
      (warn3, ein3.werte, sorted(A.SPEICHER)))

# ---------------------------------------------------------------------------------------------------------------------
# FE12: die Plattformdateien und V13
# ---------------------------------------------------------------------------------------------------------------------
probe = FE.FoxcarEinstellungen(A.Hass(ordner()))  # bis Stufe 5c2b mit den Helfern aus dem Untereintrag (hier keine)
je_plattform = {}
for name in ("number", "switch", "time", "text", "select", "button"):
    modul = importlib.import_module(f"custom_components.foxhome.{name}")
    ohne, mit = [], []
    leer = A.Eintrag(entry_id="ohne")
    leer.runtime_data = types.SimpleNamespace(box_eigen=None, geraete_eigen=None, einstellungen=None)
    asyncio.run(modul.async_setup_entry(A.Hass(ordner()), leer, lambda neu, *_a, **_k: ohne.extend(neu)))
    voll = A.Eintrag(entry_id="mit")
    voll.runtime_data = types.SimpleNamespace(box_eigen=None, geraete_eigen=None, einstellungen=probe)
    asyncio.run(modul.async_setup_entry(A.Hass(ordner()), voll, lambda neu, *_a, **_k: mit.extend(neu)))
    je_plattform[name] = (len(ohne), sorted(x.SCHLUESSEL for x in mit if isinstance(x, FE.EinstellungEntitaet)))
quelle = open(FE.__file__, encoding="utf-8").read()
check("FE12 die Plattformdateien: ohne Einstellungen keine Entitaet, mit ihnen genau die der Plattform; V13: das Modul ruft keinen Dienst "
      "und liest keine fremden Zustaende (seit Stufe 5c2b; bis dahin nur bei der Uebernahme), es hoert auf keine Entitaet",
      all(n == 0 for n, _ in je_plattform.values())
      and {p: k for p, (_n, k) in je_plattform.items()} == {p: sorted(FE.schluessel(p)) for p in je_plattform}
      and "services" not in quelle and "states.get(" not in quelle and "async_call" not in quelle
      and "async_track_state_change_event" not in quelle,
      str(je_plattform))

# ---------------------------------------------------------------------------------------------------------------------
# FE13: die Pruefwerkzeuge der Anlage (werkzeuge/teile_anlage_pruefen.py, eintrag_anlage_pruefen.py) lesen die zwoelf ohne HA-Importe
# aus der Datei (tests/_teile_welt.py einstellungen); dieselbe Liste wie FELDER, und eine veraenderte Datei ergibt eine andere
import _teile_welt  # noqa: E402

wurzel = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(FE.__file__))))
soll = {f.entity_id: {"schluessel": k, "name": f"FOXcar {f.name}", "konfig": f.einstellung} for k, f in FE.FELDER.items()}
gelesen = _teile_welt.einstellungen(wurzel)
kopie = ordner()
os.makedirs(os.path.join(kopie, "custom_components", "foxhome"))
with open(FE.__file__, encoding="utf-8") as datei:
    text = datei.read()
with open(os.path.join(kopie, "custom_components", "foxhome", "foxcar_einstellungen.py"), "w", encoding="utf-8") as datei:
    datei.write(text.replace('"Reserve", "mdi:battery-alert-variant-outline", 20.0, (5.0, 50.0, 1.0, "%"),\n                    einstellung=True',
                             '"Reserve", "mdi:battery-alert-variant-outline", 20.0, (5.0, 50.0, 1.0, "%")', 1)
                 .replace('TIME, TEXT, SELECT, BUTTON = "number", "switch", "time"', 'TIME, TEXT, SELECT, BUTTON = "number", "switch", "zeit"', 1))
veraendert = _teile_welt.einstellungen(kopie)
check("FE13 die Werkzeuge der Anlage lesen die zwoelf aus der Datei (ohne HA): dieselben entity_ids, Schluessel, Namen in HA und "
      "Kategorien wie FELDER (sieben in der Konfiguration); eine veraenderte Datei ergibt eine andere Liste, ohne Datei keine",
      gelesen == soll and len(gelesen) == 12 and sum(v["konfig"] for v in gelesen.values()) == 7
      and veraendert != soll and veraendert.get("number.foxcar_reserve", {}).get("konfig") is False
      and "zeit.foxcar_vorklima_1_zeit" in veraendert and _teile_welt.einstellungen(ordner()) == {},
      str([k for k in set(gelesen) | set(soll) if gelesen.get(k) != soll.get(k)]))

for o in ORDNER:
    shutil.rmtree(o, ignore_errors=True)
print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
