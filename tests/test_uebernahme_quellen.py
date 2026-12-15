"""Pruefungen fuer die vorbereitete Uebernahme von Baustein 6a-6d (docs/uebernahme_baustein6_vorbereitung_2026-12-03.md), Teil 1:
der Schalter, der Katalog, die Angaben fuer die Karte und die zwei lesenden Dienste, im Betrieb gegen die Attrappe.

Geprueft wird:
- Katalog: seit Stufe 2d, Schritt 9 (10.12.2026) fest auf FOXhome: genau die 11 Nachfolger (Haus, Prognose heute und morgen, Box,
  Geraete, Sonne, Speicher, Auto) zeigen auf FOXhomes Entitaeten, je mit der aus KATALOG als Vorgaenger; sonst bleibt alles gleich,
  keine Entitaet von FOXcore mehr. Die vier Prognosetage und die Domain der Dienste fuer die Karte (bis dahin je aus und ein).
- Einrichtung: die zwei lesenden Dienste (nur mit Antwort, FOXcores Schema), das Lesesystem liest FOXhomes Sensoren, nie den Vorgaenger;
  beim Entladen beide Dienste wieder ab. Der Sensor des Lesesystems zeigt der Karte Katalog, Prognosetage und Dienste.
- Dienst Zutritte: FOXcores Antwort fuer jeden Aufruf der Gegenprobe von 6d (tests/zutritte_faelle, Pruefsummen von FOXcore), dazu die
  Vorgaben 24 h und 20 Eintraege und die Uhr.
- Dienst Prognose-Rueckblick: FOXhomes eigene Datei, dieselbe Abfrage wie FOXcore; ein falsches Datum mit FOXcores Wortlaut.
- Anmelden: nur die zwei lesenden Namen; ein fremder Name meldet nichts an.

Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_uebernahme_quellen.py
"""

from __future__ import annotations

import asyncio
import gzip
import importlib
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import time
import types
from datetime import datetime, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402
import _zutritte_lauf as L  # noqa: E402

KAT = importlib.import_module("custom_components.foxhome.katalog")
Q = importlib.import_module("custom_components.foxhome.quellen_dienste")
U = importlib.import_module("custom_components.foxhome.uebernahme")
VA = importlib.import_module("custom_components.foxhome.verlauf_ablage")
SV = importlib.import_module("custom_components.foxhome.schatten_verlauf")
SENSOR = importlib.import_module("custom_components.foxhome.sensor")
FAELLE = os.path.join(HIER, "zutritte_faelle", "gegenprobe_2026-12-03.json.gz")
KARTE = os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "frontend", "foxhome-karten.js")  # seit Stufe 5a in der Integration
ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


# ---------------------------------------------------------------------------------------------------------------------
# Katalog, Prognosetage, Dienste
# ---------------------------------------------------------------------------------------------------------------------
# Seit Stufe 2d, Schritt 9 (10.12.2026) zeigt der Katalog fest auf FOXhome (katalog.NACHFOLGER); geprueft gegen KATALOG, den Stand vom
# 25.10. Bis dahin pruefte dieser Abschnitt den Schalter von Baustein 6 (aus genau KATALOG, ein Haus und Prognose bei FOXsun, Sonne,
# Speicher, Auto und Geraete bei ihren Quellen); die 11 Paare stehen hier ausgeschrieben, nicht aus den Tabellen von katalog.py.
NACHFOLGER_11 = {
    "haus_w": ("sensor.foxsun_hausverbrauch", "sensor.foxcore_hausverbrauch"),
    "sonne_w": ("sensor.foxsun_sonnenleistung", "sensor.foxcore_solarleistung"),
    "speicher_w": ("sensor.foxsun_speicherleistung", "sensor.foxcore_akku_leistung"),
    "speicher_soc": ("sensor.foxsun_speicher_ladestand", "sensor.foxcore_speicher_soc"),
    "speicher_inhalt_kwh": ("sensor.foxsun_speicher_inhalt", "sensor.foxcore_speicher_verfugbar"),
    "speicher_kapazitaet_kwh": ("sensor.foxsun_speicher_kapazitaet", "sensor.foxcore_speicher_kapazitat"),
    "prognose_heute_kwh": ("sensor.foxsun_prognose_heute", "sensor.foxcore_solar_forecast_heute"),
    "prognose_morgen_kwh": ("sensor.foxsun_prognose_morgen", "sensor.foxcore_solar_forecast_morgen"),
    "foxwallbox_status": ("sensor.foxcar_box", "sensor.foxwallbox_status"),
    "auto_soc": ("sensor.foxcar_ladestand", "sensor.foxcore_fahrzeug_soc"),
    "geraete": ("sensor.foxdev_status", "sensor.foxplugs_status"),
}
kat = KAT.katalog()
check("6U KATALOG bleibt die Tabelle der Vorgaenger: dort jeder Vorgaenger leer; der Katalog, auf seine Vorgaenger zurueckgebildet, ist "
      "genau KATALOG",
      all(g.vorgaenger == "" for g in KAT.KATALOG) and len(kat) == len(KAT.KATALOG)
      and [type(g)(**{**vars(g), "entity_id": g.vorgaenger, "vorgaenger": ""}) if g.vorgaenger else g for g in kat] == list(KAT.KATALOG))
geaendert = {g.name: (g.entity_id, g.vorgaenger) for g, a in zip(kat, KAT.KATALOG) if g != a}
check("6U Katalog: genau die 11 Nachfolger (Haus, Prognose heute und morgen, Box, Geraete, Sonne, vier des Speichers, Auto) zeigen auf "
      "FOXhomes Entitaeten, je mit der bisherigen als Vorgaenger (seit Stufe 2d, Schritt 9 fest)",
      geaendert == NACHFOLGER_11, str(geaendert))
check("6U Katalog: dieselben Namen in derselben Reihenfolge, sonst Feld fuer Feld gleich (Art, Teil, Text, Einheit)",
      [g.name for g in kat] == [g.name for g in KAT.KATALOG]
      and all((g.art, g.teil, g.text, g.einheit, g.einheit_ohne_angabe, g.attribut, g.schluessel, g.felder)
              == (a.art, a.teil, a.text, a.einheit, a.einheit_ohne_angabe, a.attribut, a.schluessel, a.felder)
              for g, a in zip(kat, KAT.KATALOG)))
bleiben = {g.name: g.entity_id for g in kat if g.name not in NACHFOLGER_11}
check("6U Katalog: Netz, Wetter, Ladestation (ocpp) und Anwesenheit bleiben bei ihren Quellen; keine Entitaet mehr von FOXcore, FOXwallbox "
      "oder FOXplugs (bis Stufe 2d, Schritt 9 blieben mit dem Schalter von 6 Sonne, Speicher, Auto und Geraete bei FOXcore)",
      bleiben == {a.name: a.entity_id for a in KAT.KATALOG if a.name not in NACHFOLGER_11} and len(bleiben) == 18
      and not [g.entity_id for g in kat if g.entity_id.startswith(("sensor.foxcore_", "sensor.foxwallbox_", "sensor.foxplugs_"))],
      str(bleiben))
liste = KAT.als_liste()
check("6U Katalog fuer die Karte: er traegt die 11 Vorgaenger in der Reihenfolge von KATALOG, sonst leere (bis Stufe 2d, Schritt 9 "
      "ohne Schalter die alte Liste mit leerem Vorgaenger)",
      [x["vorgaenger"] for x in liste if x["vorgaenger"]] == [a.entity_id for a in KAT.KATALOG if a.name in NACHFOLGER_11]
      and sorted(x["vorgaenger"] for x in liste if x["vorgaenger"]) == sorted(v for _, v in NACHFOLGER_11.values())
      and [x["entity_id"] for x in liste] == [g.entity_id for g in kat], str([x["vorgaenger"] for x in liste]))
karte = open(KARTE, encoding="utf-8").read()
m = re.search(r"export const PROGNOSE_TAGE = \[([^\]]*)\]", karte)
karte_tage = re.findall(r'"([^"]+)"', m.group(1)) if m else []
# 09.12.2026, Stufe 2d der Gliederung: der Rueckfall der Karte (PROGNOSE_TAGE, ohne Angabe am Sensor des Lesesystems) sind seit 0.18.78
# FOXhomes vier Sensoren, nicht mehr FOXcores. Seit Schritt 9 (10.12.2026) gibt es die Liste nur noch so (bis dahin aus FOXcores vier).
check("6U Prognosetage: FOXhomes vier Sensoren, gleich dem Rueckfall der Karte (PROGNOSE_TAGE, seit 0.18.78)",
      KAT.prognose_tage() == ["sensor.foxsun_prognose_heute", "sensor.foxsun_prognose_morgen", "sensor.foxsun_prognose_uebermorgen",
                              "sensor.foxsun_prognose_in_3_tagen"]
      and karte_tage == KAT.prognose_tage(), str(karte_tage))
check("6U Prognosetage: heute und morgen sind die des Katalogs (eine Zahl, H12)",
      KAT.prognose_tage()[:2] == [next(g.entity_id for g in kat if g.name == n) for n in ("prognose_heute_kwh", "prognose_morgen_kwh")])
check("6U Dienste der Karte: FOXhomes, je mit dem Namen aus LESENDE_DIENSTE (bis Stufe 2d, Schritt 9 aus FOXcores)",
      KAT.dienste() == {"prognoseverlauf": {"domain": "foxhome", "dienst": "get_solar_forecast_history"},
                        "zutritte": {"domain": "foxhome", "dienst": "get_access_log"}}
      and {d["dienst"] for d in KAT.dienste().values()} == U.LESENDE_DIENSTE)


# ---------------------------------------------------------------------------------------------------------------------
# Einrichtung aus und ein
# ---------------------------------------------------------------------------------------------------------------------
def aufbauen(optionen):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.TAKTE):
        liste.clear()
    A.SPEICHER.clear()
    A.AUSSTEHEND.clear()
    hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_quellen_"))
    hass.register_fehlt = set(A.OHNE_LADESTATION)  # seit Stufe 2d, Schritt 8 ohne Ladestation keine Box (bis dahin mit den alten Schaltern)
    eintrag = A.Eintrag(options={**A.ALTE_SCHALTER, **(optionen or {})})  # ohne Angabe die vier alten Schalter aus (A.ALTE_SCHALTER)
    asyncio.run(paket.async_setup_entry(hass, eintrag))
    return hass, eintrag


def lesesystem_sensor(hass):
    return next(e for e in hass.entitaeten if isinstance(e, SENSOR.FoxhomeLesesystem))


# Seit Stufe 2d, Schritt 8 der Gliederung (10.12.2026) sind die Geraete immer FOXhomes: die Einrichtung meldet ihre sieben Dienste immer
# an (hier ausgeschrieben, nicht aus uebernahme.GERAETE_DIENSTE), Befehl und Programm der Seite FOXdev zeigen immer auf foxhome.
# Seit Stufe 3e (11.12.2026) acht: dazu foxdev_voreinstellungen.
GERAETE_8 = ["foxdev_voreinstellungen", "foxplugs_befehl", "foxplugs_programm", "reset_foxplugs_learning", "set_foxplugs",
             "set_foxplugs_device_override", "set_foxplugs_program", "set_foxplugs_sperre"]
# Seit Stufe 5c2b (12.12.2026) meldet die Einrichtung mit dem Auto dazu ladestand_setzen an (hier ausgeschrieben, nicht aus
# uebernahme.AUTO_DIENSTE); aufbauen hat ein Auto.
AUTO_1 = ["ladestand_setzen"]
# Seit Stufe 2d, Schritt 8 (10.12.2026) gibt es Baustein 6 nur uebernommen: ein gespeichertes false unter "Quellen uebernehmen" schaltet
# nichts aus. aufbauen({}) speichert es (A.ALTE_SCHALTER); die Einrichtung ist trotzdem die eingeschaltete. Bis dahin pruefte hier ein
# Abschnitt "Einrichtung aus" (6 Pruefungen) den Weg ohne Uebernahme: FOXcores Katalog, die Schatten von 6a-6c, keine lesenden Dienste.
hass, eintrag = aufbauen({})
angemeldet = [a for a in hass.services.aufrufe if a[0][0] == "register"]
LESENDE_2 = ["get_access_log", "get_solar_forecast_history"]
check("6U Einrichtung ein (seit Stufe 2d, Schritt 8 auch mit gespeichertem false): genau die zwei lesenden Dienste unter foxhome, nur "
      "mit Antwort (dazu die acht der Geraete, seit Stufe 5c2b mit dem Auto ladestand_setzen)",
      eintrag.options.get("uebernahme_quellen") is False
      and sorted(a[0][2] for a in angemeldet) == sorted(LESENDE_2 + GERAETE_8 + AUTO_1) and all(a[0][1] == "foxhome" for a in angemeldet)
      and all(a[1].get("supports_response") == "only" for a in angemeldet if a[0][2] in LESENDE_2), str(angemeldet))
schema = {a[0][2]: a[1].get("schema") for a in angemeldet}
check("6U FOXcores Schema: Zutritte hours 0,1 bis 720 und limit 1 bis 200 (beide frei), Rueckblick start_date und end_date (beide Pflicht)",
      schema.get("get_access_log") == {"hours": ("All", ("Coerce", float), ("Range", 0.1, 720)),
                                        "limit": ("All", ("Coerce", int), ("Range", 1, 200))}
      and schema.get("get_solar_forecast_history") == {"start_date": str, "end_date": str}, str(schema))
attr = lesesystem_sensor(hass).extra_state_attributes
# Seit Stufe 2d, Schritt 9 (10.12.2026) am Wert: FOXhomes Haus gestellt, FOXcores Vorgaenger mit anderem Wert daneben; die Prognose von
# heute nur bei FOXcore (FOXhomes fehlt). Gelesen wird nur die Entitaet aus dem Katalog (bis dahin mit uebernommen_6 und nur die Namen).
GESTELLT = {"sensor.foxsun_hausverbrauch": "444", "sensor.foxcore_hausverbrauch": "555", "sensor.foxcore_solar_forecast_heute": "9.9"}
for eid, wert in GESTELLT.items():
    hass.states.werte[eid] = A.Zustand(wert)
z = eintrag.runtime_data.zustaende()
for eid in GESTELLT:
    hass.states.werte.pop(eid, None)
check("6U Einrichtung ein: das Lesesystem liest FOXhomes Haus und Prognose statt FOXcores, nie den Vorgaenger (fehlt FOXhomes Sensor, "
      "kein Wert)",
      z.get("sensor.foxsun_hausverbrauch") == ("444", {}) and "sensor.foxsun_prognose_heute" in z
      and z["sensor.foxsun_prognose_heute"] is None and "sensor.foxsun_prognose_morgen" in z
      and not {"sensor.foxcore_hausverbrauch", "sensor.foxcore_solar_forecast_heute"} & set(z),
      str({e: z.get(e) for e in ("sensor.foxsun_hausverbrauch", "sensor.foxsun_prognose_heute")}))
# 05.12.2026, Baustein 5: Befehl und Programm der Geraete bleiben mit dem Schalter von 6 bei foxcore (eigener Schalter); seit Stufe 2d,
# Schritt 8 immer bei foxhome; seit Schritt 9 der Katalog mit allen Nachfolgern, auch ohne Ladestation (der Status der Box)
check("6U Einrichtung ein: der Sensor des Lesesystems zeigt der Karte FOXhomes Katalog, Prognosetage und Dienste",
      attr["katalog"] == KAT.als_liste() and attr["prognose_tage"] == KAT.prognose_tage()
      and attr["dienste"] == {**KAT.dienste(), **KAT.dienste_geraete()})
check("6U Einrichtung ein: FOXhome fuehrt den Verlauf (6a) selbst, angemeldet zu :03 und :10 (bis Stufe 2d, Schritt 8: uebernommen)",
      eintrag.runtime_data.verlauf is not None
      and [s for f, s in A.MINUTEN if getattr(f, "__self__", None) is eintrag.runtime_data.verlauf] == [(SV.VOR_S, SV.LESEN_S)])
# 06.12.2026, S5: dazu die fuenf Werte der Speicher aus derselben Bilanz (Nachfolger fuer S7)
check("6U Einrichtung ein: FOXhome rechnet Haus- und Speicherzahlen (6c) selbst, mit den zwei Sensoren FOXsun Hausverbrauch und "
      "FOXsun Netzeinspeisung und seit S5 den fuenf der Speicher", eintrag.runtime_data.haus_speicher is not None
      # seit Stufe 2d, Schritt 8 ohne das Attribut uebernommen: es gibt nur noch die eigene Rechnung
      # seit Stufe 1 der Gliederung (09.12.2026): Name ohne Geraet am Geraet FOXsun, HA zeigt "FOXsun Hausverbrauch" usw.
      and sorted(f'{e._attr_device_info["name"]} {e._attr_name}' for e in hass.entitaeten if isinstance(e, SENSOR._FoxsunLeistung))
      == ["FOXsun Hausverbrauch", "FOXsun Netzeinspeisung", "FOXsun Sonnenleistung", "FOXsun Speicher Inhalt", "FOXsun Speicher Kapazität",
          "FOXsun Speicher Ladestand", "FOXsun Speicherleistung"])
rd = eintrag.runtime_data


def _quelle(schatten):
    """Was der Schatten als Prognose-Quelle liest; "keine", wenn er keine Quelle hat."""
    q = getattr(schatten, "_prognose_quelle", None)
    return "keine" if q is None else q()


quelle_vorher = _quelle(rd.verlauf)
if rd.prognose is not None:  # seit Stufe 2d, Schritt 8 die eigene Prognose selbst (bis dahin rd.prognose.eigen am Schatten)
    rd.prognose.echt = probe_instanz = object()
else:
    probe_instanz = None
check("6U Einrichtung ein: FOXhome holt die Prognose (6b) selbst, mit den sieben Sensoren (feste entity_ids); Verlauf und Haus- und "
      "Speicherzahlen lesen FOXhomes eigene Instanz (ohne FOXcores Eintrag noch keine)",
      type(rd.prognose).__name__ == "EigenePrognose" and quelle_vorher is None
      and sorted(e.entity_id for e in hass.entitaeten if isinstance(e, SENSOR._FoxsunPrognose))
      == sorted(["sensor.foxsun_prognose_heute", "sensor.foxsun_prognose_morgen", "sensor.foxsun_prognose_uebermorgen",
                 "sensor.foxsun_prognose_in_3_tagen", "sensor.foxsun_plan_heute", "sensor.foxsun_plan_morgen", "sensor.foxsun_plan_status"])
      and probe_instanz is not None and _quelle(rd.verlauf) is probe_instanz and _quelle(rd.haus_speicher) is probe_instanz)
if probe_instanz is not None:
    rd.prognose.echt = None
check("6U V13 auch eingeschaltet: Einrichtung ohne einen einzigen Dienstaufruf (nur Anmeldungen)",
      hass.services.echte_aufrufe() == [], str(hass.services.aufrufe))
rumpf = {a[0][2]: a[0][3] for a in angemeldet}
asyncio.run(paket.async_unload_entry(hass, eintrag))
for abmelden in eintrag.beim_entladen:
    abmelden()
check("6U Entladen ein: beide Dienste wieder abgemeldet (und seit Stufe 2d, Schritt 8 die acht der Geraete, seit 5c2b ladestand_setzen)",
      sorted(a[0][2] for a in hass.services.aufrufe if a[0][0] == "remove") == sorted(LESENDE_2 + GERAETE_8 + AUTO_1)
      and all(a[0][1] == "foxhome" for a in hass.services.aufrufe if a[0][0] == "remove"))

# ---------------------------------------------------------------------------------------------------------------------
# Dienst Zutritte: FOXcores Antwort fuer jeden Aufruf der Gegenprobe von 6d
# ---------------------------------------------------------------------------------------------------------------------
if not _pfad.OEFFENTLICH:  # der Dienst Zutritte gegen die Gegenprobe mit echten Zustaenden bleibt privat (Stufe 6c)
    LOG = L.mitschreiben(logging.getLogger(Q.zutritte.__name__))
    check("6U der Dienst benutzt denselben Kern wie die Gegenprobe von 6d", L.K is Q.zutritte)
    ordner = tempfile.mkdtemp(prefix="foxhome_quellen_zutritte_")
    try:
        with gzip.open(FAELLE, "rt", encoding="utf-8") as datei:
            faelle = json.load(datei)["faelle"]
        aufrufe, falsch = 0, []
        for nr, fall in enumerate(faelle):
            sub = os.path.join(ordner, f"f{nr:03d}")
            os.makedirs(sub)
            L.recorder_bauen(os.path.join(sub, "home-assistant_v2.db"), fall["recorder"])
            h = A.Hass(sub)
            for a in fall["aufrufe"]:
                h.geraeteregister = L.Register(fall["register"])
                LOG.zeilen = []
                erg = L.ergebnis(lambda *x: asyncio.run(Q.zutritte_abfragen(*x)), h, a["stunden"], a["grenze"], a["jetzt"])
                aufrufe += 1
                if L.summe(erg) != a["erwartet"] or L.summe(LOG.zeilen) != a["log"]:
                    falsch.append(f"{fall['name']} {a['stunden']!r}/{a['grenze']!r}: FOXcore {a['kurz']}, FOXhome {L.kurz(erg)}")
        check(f"6U Dienst Zutritte: {aufrufe} Aufrufe aus {len(faelle)} Faellen, Antwort und Protokoll je wie FOXcores Dienst",
              not falsch and aufrufe >= 250, "; ".join(falsch[:3]))

        # Ueber den angemeldeten Rumpf: die Vorgaben 24 h und 20 Eintraege und die Uhr (time.time()).
        sub = os.path.join(ordner, "rumpf")
        os.makedirs(sub)
        jetzt = time.time()
        zeilen = [[jetzt - 3600.0 * (i + 0.5), "tag_scanned", json.dumps({"tag_id": f"t{i}", "name": "Probe-Chip", "device_id": "g1"})]
                  for i in range(30)]
        L.recorder_bauen(os.path.join(sub, "home-assistant_v2.db"), zeilen)
        h = A.Hass(sub)
        h.geraeteregister = L.Register([["g1", "Leser Probe 1", "Leser Probe"]])
        rueck = Q.lesende_dienste(h)
        antwort = asyncio.run(rueck["get_access_log"][0](types.SimpleNamespace(data={})))
        erwartet = L.dienst(L.K, os.path.join(sub, "home-assistant_v2.db"), L.Register([["g1", "Leser Probe 1", "Leser Probe"]]), 24.0, 20,
                            time.time())
        check("6U Dienst Zutritte ohne Angaben: 24 h und hoechstens 20 Eintraege, neueste zuerst, mit der Uhr von jetzt",
              len(antwort.get("events", [])) == 20 and antwort == erwartet
              and all(jetzt - 24 * 3600 < e["ts"] for e in antwort["events"]), str(L.kurz(["ok", antwort])))
        antwort = asyncio.run(rueck["get_access_log"][0](types.SimpleNamespace(data={"hours": 2.0, "limit": 1})))
        check("6U Dienst Zutritte mit Angaben: 2 h, 1 Eintrag", [e["tag_id"] for e in antwort.get("events", [])] == ["t0"], str(antwort))

        # -----------------------------------------------------------------------------------------------------------------
        # Dienst Prognose-Rueckblick: FOXhomes eigene Datei
        # -----------------------------------------------------------------------------------------------------------------
        check("6U Rueckblick liest FOXhomes eigene Datei, dieselbe wie der Schatten des Verlaufs schreibt",
              Q.EIGENE_DATEI == SV.EIGENE_DATEI == (".storage", "foxhome_verlauf.db"))
        sub = os.path.join(ordner, "verlauf")
        os.makedirs(os.path.join(sub, ".storage"))
        ablage = VA.FoxcoreHistoryStore(os.path.join(sub, *Q.EIGENE_DATEI))
        um = datetime(2026, 12, 1, 5, 15, 10, tzinfo=timezone.utc)
        for tag, kwh in (("2026-11-29", 1.25), ("2026-11-30", 0.5), ("2026-12-01", 2.75)):
            ablage.record_forecast_morning(tag, kwh, um)
        ablage.record_forecast_actual("2026-11-30", 0.875, um)
        h = A.Hass(sub)
        rueck = Q.lesende_dienste(h)
        try:
            antwort = asyncio.run(rueck["get_solar_forecast_history"][0](types.SimpleNamespace(data={"start_date": " 2026-11-30",
                                                                                                     "end_date": "2026-12-01 "})))
        except Exception as f:  # noqa: BLE001 - ein Fehler ist hier ein Befund, kein Absturz
            antwort = {"ausnahme": f"{type(f).__name__}: {f}"}
        check("6U Rueckblick: Tage von start_date bis vor end_date aus FOXhomes Datei, Form wie FOXcore ({days: [...]})",
              antwort == {"days": ablage.query_forecast_days("2026-11-30", "2026-12-01")}
              and [d["date"] for d in antwort["days"]] == ["2026-11-30"] and antwort["days"][0]["actual_kwh"] == 0.875, str(antwort))
        meldung = None
        try:
            asyncio.run(rueck["get_solar_forecast_history"][0](types.SimpleNamespace(data={"start_date": "30.11.2026", "end_date": "2026-12-01"})))
        except Exception as fehler:  # noqa: BLE001
            meldung = (type(fehler).__name__, str(fehler))
        check("6U Rueckblick: ein falsches Datum gibt ServiceValidationError mit FOXcores Wortlaut",
              meldung == ("ServiceValidationError", "start_date/end_date muessen YYYY-MM-DD sein, bekommen: '30.11.2026'"), str(meldung))
    finally:
        shutil.rmtree(ordner, ignore_errors=True)

# ---------------------------------------------------------------------------------------------------------------------
# Anmelden: nur die lesenden Namen
# ---------------------------------------------------------------------------------------------------------------------
h = A.Hass(tempfile.mkdtemp(prefix="foxhome_quellen_anmelden_"))
fehler = None
try:
    U.lesende_dienste_anmelden(h, {"get_access_log": (None, None), "set_value": (None, None)})
except ValueError as f:
    fehler = str(f)
check("6U Anmelden: ein fremder Name wirft, und nichts wird angemeldet (auch der erlaubte nicht)",
      fehler is not None and "set_value" in fehler and h.services.aufrufe == [], str((fehler, h.services.aufrufe)))
CF = importlib.import_module("custom_components.foxhome.config_flow")
flow = CF.FoxhomeOptionsFlow()
flow.config_entry = A.Eintrag(options={"uebernahme_quellen": False})
form = asyncio.run(flow.async_step_init())
fertig = asyncio.run(flow.async_step_init({"uebernahme_quellen": True}))
C = importlib.import_module("custom_components.foxhome.const")
# Seit 03.12.2026 (Teil 0 der Uebernahme von FOXcar) steht statt der beiden Schalter von Baustein 1 und 2 einer: uebernahme_foxcar.
# 04.12.2026, Teil 3 (3a): gespeichert wird seitdem auch das Rueckfall-Ziel (ohne Eingabe der Standard 80 %)
# 04.12.2026, Teil 5 (3b): dazu der Schalter "Box stellen uebernehmen" (aus) und Adresse und Anmeldung der Box (leer)
# 05.12.2026, Baustein 5: dazu der Schalter "Geraete uebernehmen" (aus)
# 09.12.2026, Stufe 2d der Gliederung: die vier Schalter gelten als an, der Dialog bietet sie nicht mehr an; bis Stufe 3f blieb ein
# gespeicherter Stand, wie er war; seit 3f faellt er beim Speichern weg (eine Eingabe dafuer zaehlt weiter nicht)
check("6U Einstellungen (seit Stufe 3f): der Dialog bietet den Schalter fuer Baustein 6 nicht an, const kennt die Schalter nicht mehr; "
      "ein gespeicherter Stand faellt beim Speichern weg, die anderen Schalter legt er nicht an",
      "uebernahme_quellen" not in form["data_schema"] and not hasattr(C, "uebernommen") and not hasattr(C, "UEBERNAHME_QUELLEN")
      and fertig == {"type": "create_entry", "data": {"rueckfall_ziel": 80, "elli_adresse": "",
                                                      "elli_benutzer": "", "elli_passwort": ""}},
      str((form, fertig)))
check("6U Anmelden: die Rumpfe der Einrichtung sind die aus quellen_dienste (gleiche Namen der Funktionen; ohne die acht der Geraete "
      "und ladestand_setzen)",
      sorted(f.__name__ for name, f in rumpf.items() if name not in GERAETE_8 + AUTO_1) == ["get_access_log", "get_solar_forecast_history"])

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
