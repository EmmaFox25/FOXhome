"""Stufe 4d, fuenfter Teil, dritter Abschnitt (5c, 11.12.2026): Netzzaehler und Ladeziel der Speicher im Haupteintrag (Eintrag 1.6).

Bis 1.5 stand der Netzzaehler zweimal im Eintrag: im Haupteintrag (die Rolle netz_w, fuer Karte und Verlauf) und in den Optionen (die
Speicher-Einstellung, dort mit dem Ladeziel). Ab 1.6 steht er nur im Haupteintrag, das Ladeziel daneben (einrichtung.HAUPT_LADEZIEL);
beides aendert "Neu konfigurieren". Die Migration 1.5 -> 1.6 (migration.nach_1_6) nimmt beides aus den Optionen; nennen Optionen und
Haupteintrag verschiedene Netzzaehler, wartet sie (der Eintrag bleibt 1.5).

NH01 bis NH03: das Modell (Konstanten, das Ladeziel, Pruefung und Daten des Dialogs, Maengel)
NH04 bis NH07: die Migration 1.5 -> 1.6, was die Einstellung danach liest, async_migrate_entry
NH08 bis NH10: die Dialoge ab 1.6 und bis 1.5 (Neu konfigurieren, Optionen, Speicher)
NH11: die Texte

Die Entitaeten sind Namen der Pruefung; der Haupteintrag ist der des Bestands mit dem Netzzaehler der Pruefung (gedruckt wird von ihm
nur, was die Pruefung selbst hineinlegt).

Aufruf: python3 -I tests/test_netz_haupt.py (von run_all.py gesammelt). Eine Zeile FEHLER je verfehlter Zusicherung.
"""

from __future__ import annotations

import asyncio
import copy
import importlib
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import types

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

E = importlib.import_module("custom_components.foxhome.kern.einrichtung")
SE = importlib.import_module("custom_components.foxhome.kern.speicher_eigenschaften")
MIG = importlib.import_module("custom_components.foxhome.migration")
CF = importlib.import_module("custom_components.foxhome.config_flow")
C = importlib.import_module("custom_components.foxhome.const")
VQ = importlib.import_module("custom_components.foxhome.verlauf_quellen")
bestand = importlib.import_module("custom_components.foxhome.bestand")

ZAHL = 0
FEHLER = []
ORDNER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    """Wie in den anderen Suiten: still, wenn es stimmt; sonst eine Zeile FEHLER (die zaehlen die Mutationsproben)."""
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:1500])


def versuche(f, *args, **kw):
    """(Ergebnis, None) oder (None, Ausnahme): eine Mutation, die abstuerzen laesst, soll als FEHLER zaehlen, nicht als Absturz."""
    try:
        return f(*args, **kw), None
    except Exception as fehler:  # noqa: BLE001
        return None, fehler


PREISE = dict(VQ.PREIS_ROLLEN)
NETZ = "sensor.probe_netz"
NETZ_ANDERS = "sensor.probe_netz_anders"
SP_A = {"ladestand": "sensor.probe_a_ladestand", "kapazitaet": 2.88, "boden": 10.0}
SP_B = {"ladestand": "sensor.probe_b_ladestand", "kapazitaet": "sensor.probe_b_kapazitaet", "module": True}
H0 = E.mit_geraeten(bestand.haushalt(), ())
# der Haupteintrag des Bestands mit dem Netzzaehler der Pruefung
DATEN_P = {**{k: v for k, v in E.eintrag_daten(H0).items() if k != E.NETZ}, E.NETZ: NETZ}
OPT = {C.RUECKFALL_ZIEL: 75, SE.OPT_NETZ: NETZ, SE.OPT_LADEZIEL: 90.0, SE.OPT_QUELLE: "einstellung"}
# seit 0.22.1 gleich unter der Netzleistung der Schalter fuer ihr Vorzeichen (E.NETZ_UMGEDREHT)
FELDER = [E.HANDYS, E.HAUPT_DASHBOARD] + [f for r in E.HAUPT_GELESEN for f in ((r, E.NETZ_UMGEDREHT) if r == E.NETZ else (r,))]
FELDER += list(PREISE)


def speicher_teil(daten, titel):
    return E.Teil(E.SPEICHER, E.speicher_kennung(SE.entitaet(daten.get("ladestand"))), titel, dict(daten))


TEILE = (speicher_teil(SP_A, "Keller"), speicher_teil(SP_B, "Garage"))


def eintrag(minor, daten=None, optionen=None, speicher=TEILE, version=1):
    """Ein Eintrag mit Auto und Wallbox des Bestands als Untereintraegen, dazu diese Speicher, Daten (ohne Angabe DATEN_P) und Optionen
    (ohne Angabe OPT)."""
    e = A.Eintrag(entry_id=f"NH_{version}_{minor}", options=copy.deepcopy(OPT if optionen is None else optionen))
    e.version, e.minor_version = version, minor
    e.data = copy.deepcopy(DATEN_P if daten is None else daten)
    e.subentries = {u.subentry_id: u for u in (A.Untereintrag(data=dict(t.daten), subentry_type=t.art, title=t.titel, unique_id=t.kennung)
                                               for t in E.untereintraege(H0) + tuple(speicher))}
    return e


def teile_von(e):
    return sorted((u.subentry_type, u.unique_id, u.title, json.dumps(u.data, sort_keys=True)) for u in e.subentries.values())


def neuer_hass():
    ordner = tempfile.mkdtemp(prefix="foxhome_netz_haupt_")
    ORDNER.append(ordner)
    hass = A.Hass(ordner)
    hass.services.handys = []
    return hass


def ohne_netz(daten):
    """Die Daten ohne den Netzzaehler (zum Vergleich, ohne ihn zu drucken)."""
    return {k: v for k, v in daten.items() if k != E.NETZ}


# ---------------------------------------------------------------------------------------------------------------------
# NH01 bis NH03: das Modell
# ---------------------------------------------------------------------------------------------------------------------
versionen1 = {(v, m): MIG.traegt_netz(types.SimpleNamespace(version=v, minor_version=m)) for v, m in ((1, 5), (1, 6), (1, 7), (2, 6), (1, None))}
# Seit Stufe 5c2b (12.12.2026) schreibt die Fassung 1.7 (die Saat-Rollen des Autos sind weg, migration.nach_1_7; geprueft in
# tests/test_einrichtung.py); was 1.6 hier bringt, gilt ab 1.6 weiter (traegt_netz).
check("NH01 die Fassung schreibt 1.7 (seit Stufe 5c2b, bis dahin 1.6); traegt_netz erst ab 1.6 (nur Hauptversion 1); das Ladeziel heisst "
      "im Haupteintrag wie in den Optionen, der Netzzaehler ist die gelesene Rolle netz_w (ein Sensor); das Ladeziel von 0 bis 100",
      MIG.NEBENVERSION == MIG.NEBENVERSION_SAAT == 7 and MIG.NEBENVERSION_NETZ == 6 and MIG.NEBENVERSION_SPEICHER == 5
      and CF.FoxhomeConfigFlow.MINOR_VERSION == 7
      and versionen1 == {(1, 5): False, (1, 6): True, (1, 7): True, (2, 6): False, (1, None): False}
      and not MIG.traegt_netz(None) and not MIG.traegt_netz(types.SimpleNamespace())
      and E.HAUPT_LADEZIEL == SE.OPT_LADEZIEL == "speicher_ladeziel" and E.NETZ == "netz_w" and E.HAUPT_GELESEN.get(E.NETZ) == "sensor"
      and E.LADEZIEL_GRENZEN == (0.0, 100.0) and E.HAUPT_LADEZIEL not in E.HAUPT_FELDER,
      f"{versionen1} {MIG.NEBENVERSION} {E.LADEZIEL_GRENZEN}")

FAELLE2 = [(90, 90.0), (90.0, 90.0), (0, 0.0), (100, 100.0), ("80", 80.0), (" 85,5 ", 85.5), (100.5, None), (-1, None),
           ("abc", None), (True, None), (False, None), (None, None), ("", None), (float("nan"), None), ("inf", None), ([90], None)]
ist2 = [(w, versuche(E.ladeziel, w)) for w, _ in FAELLE2]
check("NH02 ladeziel: eine Zahl von 0 bis 100 als float (auch als Text, mit Komma), sonst None: leer, bool, keine Zahl, NaN, ausserhalb",
      [r for _w, (r, f) in ist2] == [s for _w, s in FAELLE2] and all(f is None for _w, (_r, f) in ist2)
      and all(isinstance(r, float) for _w, (r, _f) in ist2 if r is not None),
      str([(w, r, s) for (w, (r, _f)), (_w2, s) in zip(ist2, FAELLE2) if r != s]))

pruef3 = {
    "Ladeziel 120": ({E.HAUPT_LADEZIEL: 120}, 0, {E.HAUPT_LADEZIEL: "kein_ladeziel"}),
    "Ladeziel Text": ({E.HAUPT_LADEZIEL: "viel"}, 0, {E.HAUPT_LADEZIEL: "kein_ladeziel"}),
    "Ladeziel bool": ({E.HAUPT_LADEZIEL: True}, 0, {E.HAUPT_LADEZIEL: "kein_ladeziel"}),
    "Ladeziel 80": ({E.HAUPT_LADEZIEL: 80}, 0, {}),
    "Ladeziel leer": ({E.HAUPT_LADEZIEL: ""}, 0, {}),
    "Speicher ohne Netz": ({}, 2, {E.NETZ: "netz_fehlt"}),
    "Speicher, Netz nur Rand": ({E.NETZ: "  "}, 1, {E.NETZ: "keine_sensor"}),  # wie in 5b: nur Rand ist keine Entitaet
    "Speicher mit Netz": ({E.NETZ: NETZ}, 2, {}),
    "Speicher, Netz falsche Domaene": ({E.NETZ: "switch.probe_netz"}, 2, {E.NETZ: "keine_sensor"}),
    "ohne Speicher ohne Netz": ({}, 0, {}),
    "Ladeziel und Netz falsch": ({E.HAUPT_LADEZIEL: 101, E.NETZ: ""}, 1, {E.HAUPT_LADEZIEL: "kein_ladeziel", E.NETZ: "netz_fehlt"}),
}
ist3 = {name: versuche(E.haupt_pruefen, ein, PREISE, n) for name, (ein, n, _s) in pruef3.items()}
falsch3 = {name: ist3[name] for name, (_e, _n, soll) in pruef3.items() if ist3[name] != (soll, None)}
daten3 = {
    "Ladeziel als float": versuche(E.haupt_daten, {E.HAUPT_LADEZIEL: 85}, {}) == ({E.HAUPT_LADEZIEL: 85.0}, None),
    "Ladeziel aus Text": versuche(E.haupt_daten, {E.HAUPT_LADEZIEL: "85"}, {}) == ({E.HAUPT_LADEZIEL: 85.0}, None),
    "geleert faellt weg": versuche(E.haupt_daten, {E.HAUPT_LADEZIEL: ""}, {E.HAUPT_LADEZIEL: 90.0, "zukunft": 1}) == ({"zukunft": 1}, None),
    "ohne Feld faellt weg": versuche(E.haupt_daten, {}, {E.HAUPT_LADEZIEL: 90.0}) == ({}, None),
    "Rundweg": versuche(E.haupt_daten, {**DATEN_P, E.HAUPT_LADEZIEL: 90.0}, {**DATEN_P, E.HAUPT_LADEZIEL: 90.0}, tuple(PREISE))
    == ({**DATEN_P, E.HAUPT_LADEZIEL: 90.0}, None),
}
maengel3 = {
    "120": [m for m in E.maengel(E.Haushalt(haupt={E.HAUPT_LADEZIEL: 120}, teile=())) if E.HAUPT_LADEZIEL in m],
    "90": [m for m in E.maengel(E.Haushalt(haupt={E.HAUPT_LADEZIEL: 90.0}, teile=())) if E.HAUPT_LADEZIEL in m],
    "ohne": [m for m in E.maengel(E.Haushalt(haupt={}, teile=())) if E.HAUPT_LADEZIEL in m],
}
check("NH03 haupt_pruefen: das Ladeziel eine Zahl von 0 bis 100 (kein_ladeziel), mit Speichern der Netzzaehler Pflicht (netz_fehlt; eine "
      "falsche Domaene meldet keine_sensor); haupt_daten: das Ladeziel als float, leer oder ohne Feld faellt es weg, der Rundweg haelt; "
      "maengel nennt ein Ladeziel ausserhalb",
      not falsch3 and all(daten3.values()) and len(maengel3["120"]) == 1 and "120" in maengel3["120"][0]
      and maengel3["90"] == [] and maengel3["ohne"] == [],
      f"{falsch3} {daten3} {maengel3}")

# ---------------------------------------------------------------------------------------------------------------------
# NH04 bis NH07: die Migration und was die Einstellung danach liest
# ---------------------------------------------------------------------------------------------------------------------


def migriere(e):
    hass = neuer_hass()
    reihe = []
    echt = hass.config_entries.async_update_entry

    def huelle(entry, **aenderung):
        reihe.append(sorted(aenderung))
        return echt(entry, **aenderung)

    hass.config_entries.async_update_entry = huelle
    befund, fehler = versuche(MIG.nach_1_6, hass, e)
    return befund, fehler, reihe


e4 = eintrag(5, daten={**DATEN_P, "zukunft": 1}, optionen={**OPT, "anderes": 1, SE.OPT_SPEICHER: [SP_A]})
teile4 = teile_von(e4)
b4, f4, r4 = migriere(e4)
b4b, f4b, r4b = migriere(e4)
check("NH04 nach_1_6, beide nennen denselben Netzzaehler: er bleibt im Haupteintrag, das Ladeziel zieht als Zahl dorthin, alle Schluessel "
      "der Speicher-Einstellung (auch eine liegengebliebene Liste) gehen aus den Optionen, Daten und Optionen in einem Schritt; was sonst "
      "in Daten und Optionen steht, bleibt, die Teile auch; ein zweiter Lauf aendert nichts",
      f4 is None and b4 == {"netz": 0, "netz_gleich": 1, "ladeziel": 1, "weg": 4} and r4 == [["data", "options"]]
      and e4.data == {**DATEN_P, "zukunft": 1, E.HAUPT_LADEZIEL: 90.0} and e4.options == {C.RUECKFALL_ZIEL: 75, "anderes": 1}
      and teile_von(e4) == teile4 and e4.minor_version == 5
      and f4b is None and b4b == {"netz": 0, "netz_gleich": 0, "ladeziel": 0, "weg": 0}
      and e4.data == {**DATEN_P, "zukunft": 1, E.HAUPT_LADEZIEL: 90.0} and e4.options == {C.RUECKFALL_ZIEL: 75, "anderes": 1},
      f"{b4} {f4!r} {r4} {ohne_netz(e4.data) == ohne_netz({**DATEN_P, 'zukunft': 1, E.HAUPT_LADEZIEL: 90.0})} {e4.options} {b4b}")

e4u = eintrag(5, daten=ohne_netz(DATEN_P), optionen={**OPT, SE.OPT_NETZ: f" {NETZ} ", SE.OPT_LADEZIEL: "85"})
b4u, f4u, _ = migriere(e4u)
e4r = eintrag(5, optionen={**OPT, SE.OPT_NETZ: f" {NETZ} "})
b4r, f4r, _ = migriere(e4r)
e4o = eintrag(5, optionen={C.RUECKFALL_ZIEL: 75})
b4o, f4o, _ = migriere(e4o)
e4z = eintrag(5, optionen={**OPT, SE.OPT_LADEZIEL: "viel"})
b4z, f4z, _ = migriere(e4z)
e4f = eintrag(5, optionen={**OPT, SE.OPT_NETZ: "kein netz"})
b4f, f4f, _ = migriere(e4f)
check("NH05 nach_1_6: ohne Netzzaehler im Haupteintrag zieht der der Optionen (ohne Rand), das Ladeziel als die Zahl, die die Einstellung "
      "las (auch aus Text); derselbe mit Rand gilt als gleich; ohne Speicher-Einstellung bleiben die Daten; ein Ladeziel, das keine Zahl "
      "ist, und ein Netzzaehler, der keine Entitaet ist, fallen weg (die Einstellung liess sie schon weg), der Haupteintrag behaelt seinen",
      f4u is None and b4u == {"netz": 1, "netz_gleich": 0, "ladeziel": 1, "weg": 3} and e4u.data.get(E.NETZ) == NETZ
      and e4u.data.get(E.HAUPT_LADEZIEL) == 85.0 and e4u.options == {C.RUECKFALL_ZIEL: 75}
      and f4r is None and b4r["netz_gleich"] == 1 and e4r.data.get(E.NETZ) == NETZ
      and f4o is None and b4o == {"netz": 0, "netz_gleich": 0, "ladeziel": 0, "weg": 0} and e4o.data == DATEN_P
      and e4o.options == {C.RUECKFALL_ZIEL: 75}
      and f4z is None and b4z["ladeziel"] == 0 and E.HAUPT_LADEZIEL not in e4z.data and e4z.options == {C.RUECKFALL_ZIEL: 75}
      and f4f is None and b4f["netz"] == 0 and b4f["netz_gleich"] == 0 and e4f.data.get(E.NETZ) == NETZ,
      f"{b4u} {f4u!r} {b4r} {b4o} {b4z} {b4f}")

e5 = eintrag(5, daten={**DATEN_P, E.NETZ: NETZ_ANDERS})
vor5 = (copy.deepcopy(e5.data), copy.deepcopy(e5.options), teile_von(e5))
b5, f5, r5 = migriere(e5)
check("NH06 nach_1_6: nennen Optionen und Haupteintrag verschiedene Netzzaehler, wirft sie NetzzaehlerUneins (ohne einen Wert) und "
      "aendert nichts",
      b5 is None and isinstance(f5, MIG.NetzzaehlerUneins) and f5.args == () and r5 == []
      and (e5.data, e5.options, teile_von(e5)) == vor5,
      f"{b5} {type(f5).__name__} {getattr(f5, 'args', None)} {r5}")

e7a = eintrag(5)
vorher7 = SE.einstellung(MIG.speicher_optionen(e7a))
migriere(e7a)
e7a.minor_version = 6
nachher7 = SE.einstellung(MIG.speicher_optionen(e7a))
e7b = eintrag(5, optionen={C.RUECKFALL_ZIEL: 75, SE.OPT_NETZ: NETZ})
vorher7b = SE.einstellung(MIG.speicher_optionen(e7b))
migriere(e7b)
e7b.minor_version = 6
nachher7b = SE.einstellung(MIG.speicher_optionen(e7b))
e7c = eintrag(6, daten={**DATEN_P, E.HAUPT_LADEZIEL: 85.0}, optionen={C.RUECKFALL_ZIEL: 75, SE.OPT_NETZ: NETZ_ANDERS, SE.OPT_LADEZIEL: 50.0})
o7c = MIG.speicher_optionen(e7c)
o7d = MIG.speicher_optionen(eintrag(6, optionen={C.RUECKFALL_ZIEL: 75}, speicher=()))
e7d = SE.einstellung(o7d)
o7e = MIG.speicher_optionen(eintrag(5))
o7f = MIG.speicher_optionen(eintrag(6, optionen={C.RUECKFALL_ZIEL: 75, SE.OPT_NETZ: NETZ_ANDERS, SE.OPT_LADEZIEL: 50.0}))
o7g = MIG.speicher_optionen(eintrag(6, optionen={C.RUECKFALL_ZIEL: 75, SE.OPT_NETZ: NETZ_ANDERS}, speicher=()))
check("NH07 die Einstellung bleibt: nach der Migration rechnet FOXhome mit demselben Netzzaehler, Ladeziel und denselben Speichern (auch "
      "ohne Ladeziel: die Vorgabe); ab 1.6 kommen beide aus dem Haupteintrag, Reste in den Optionen zaehlen nicht; ohne Speicher gibt es "
      "keinen Netzzaehler an die Einstellung (sie bleibt leer, ohne Fehler, statt halb); bis 1.5 die Optionen wie bisher",
      vorher7 == nachher7 and nachher7.aktiv and nachher7.netz == NETZ and nachher7.ladeziel == 90.0 and len(nachher7.speicher) == 2
      and vorher7b == nachher7b and nachher7b.ladeziel == SE.VORGABE_LADEZIEL and nachher7b.aktiv
      and o7c == {C.RUECKFALL_ZIEL: 75, SE.OPT_NETZ: NETZ, SE.OPT_LADEZIEL: 85.0, SE.OPT_SPEICHER: [SP_A, SP_B]}
      and o7d == {C.RUECKFALL_ZIEL: 75, SE.OPT_SPEICHER: []} and not e7d.aktiv and e7d.fehler == ()
      and o7e == {**OPT, SE.OPT_SPEICHER: [SP_A, SP_B]}
      and o7f == {C.RUECKFALL_ZIEL: 75, SE.OPT_NETZ: NETZ, SE.OPT_SPEICHER: [SP_A, SP_B]} and o7g == {C.RUECKFALL_ZIEL: 75, SE.OPT_SPEICHER: []},
      f"{vorher7 == nachher7} {nachher7.aktiv} {nachher7.ladeziel} {vorher7b == nachher7b} {o7d} {e7d.fehler} "
      f"{sorted(o7f)} {o7f.get(SE.OPT_NETZ) == NETZ} {o7g}")


class Protokoll(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.saetze = []

    def emit(self, satz):
        self.saetze.append(satz)


def migrieren(e):
    """async_migrate_entry mit einem frischen HA (ohne FOXdevs Speicher), dazu, was FOXhome dabei protokolliert."""
    A.SPEICHER.clear()
    protokoll, logger = Protokoll(), logging.getLogger("custom_components.foxhome")
    stufe, logger.level = logger.level, logging.DEBUG
    logger.addHandler(protokoll)
    try:
        ok, fehler = versuche(asyncio.run, paket.async_migrate_entry(neuer_hass(), e))
    finally:
        logger.removeHandler(protokoll)
        logger.setLevel(stufe)
    return ok, fehler, protokoll.saetze


def ohne_werte(saetze):
    """Kein Satz nennt einen Netzzaehler oder die Probe, keiner traegt eine Ausnahme."""
    return not any(NETZ in s.getMessage() or "Probe" in s.getMessage() or s.exc_info for s in saetze)


e8 = eintrag(5)
ok8, f8, p8 = migrieren(e8)
e8u = eintrag(5, daten={**DATEN_P, E.NETZ: NETZ_ANDERS})
vor8u = (copy.deepcopy(e8u.data), copy.deepcopy(e8u.options))
ok8u, f8u, p8u = migrieren(e8u)
warn8u = [s for s in p8u if s.levelno >= logging.WARNING]
e8v = eintrag(4, optionen={**OPT, SE.OPT_SPEICHER: [SP_A, SP_B]}, speicher=())
ok8v, f8v, p8v = migrieren(e8v)
# Seit Stufe 5c2b (12.12.2026) geht die Migration weiter bis 1.7 (nach_1_7: hier ein Auto ohne Saat-Rollen, also nichts weg; was dabei
# wegfaellt, prueft tests/test_einrichtung.py); bis dahin endete sie bei
# 1.6, und ein Eintrag 1.6 blieb, wie er war (jetzt geht er nach 1.7 und bleibt sonst gleich, wie einer, der schon 1.7 ist).
e8w = eintrag(6, daten={**DATEN_P, E.HAUPT_LADEZIEL: 85.0}, optionen={C.RUECKFALL_ZIEL: 75})
vor8w = (copy.deepcopy(e8w.data), copy.deepcopy(e8w.options), teile_von(e8w))
ok8w, f8w, p8w = migrieren(e8w)
e8z = eintrag(7, daten={**DATEN_P, E.HAUPT_LADEZIEL: 85.0}, optionen={C.RUECKFALL_ZIEL: 75})
vor8z = (copy.deepcopy(e8z.data), copy.deepcopy(e8z.options), teile_von(e8z))
ok8z, f8z, p8z = migrieren(e8z)
# seit Stufe 5c2b: scheitert der Schritt nach 1.7, bleibt ein Eintrag 1.5 bei 1.6 (der Schritt nach 1.6 ist fest und laeuft beim
# naechsten Start nicht noch einmal)
echt_1_7 = MIG.nach_1_7


def nach_1_7_wirft(hass, entry):
    raise RuntimeError("Probe")


MIG.nach_1_7 = nach_1_7_wirft
try:
    e8x = eintrag(5)
    ok8x, f8x, p8x = migrieren(e8x)
finally:
    MIG.nach_1_7 = echt_1_7


def bis_1_7(saetze):
    """Genau eine Zeile zum Schritt nach 1.7, hier mit einem Auto ohne Saat-Rollen: nichts weg."""
    return len([s for s in saetze if "1.7" in s.getMessage()]) == 1 and any(
        "1.7" in s.getMessage() and "{'autos': 1, 'weg': 0}" in s.getMessage() for s in saetze)


check("NH08 async_migrate_entry 1.5 -> 1.6 (das Protokoll sagt es mit dem Befund), seit Stufe 5c2b weiter bis 1.7; nennen Optionen und "
      "Haupteintrag verschiedene Netzzaehler, bleibt der Eintrag 1.5, unveraendert, und eine Warnung sagt, was zu tun ist (ohne einen "
      "Netzzaehler zu nennen); ein Eintrag 1.4 geht gleich bis 1.7 (die Liste in Teile, Netzzaehler und Ladeziel in den Haupteintrag); "
      "1.6 geht nach 1.7 und bleibt sonst, wie er ist (bis 5c2b blieb er 1.6); 1.7 bleibt, wie er ist, ohne Zeile im Protokoll; "
      "scheitert der Schritt nach 1.7, bleibt ein Eintrag 1.5 bei 1.6 (seit 5c2b)",
      ok8 is True and f8 is None and e8.minor_version == 7 and e8.options == {C.RUECKFALL_ZIEL: 75}
      and e8.data.get(E.HAUPT_LADEZIEL) == 90.0 and any("1.6" in s.getMessage() and "'netz_gleich': 1" in s.getMessage() for s in p8)
      and bis_1_7(p8)
      and not [s for s in p8 if s.levelno >= logging.WARNING] and ohne_werte(p8)
      and ok8u is True and f8u is None and e8u.minor_version == 5 and (e8u.data, e8u.options) == vor8u
      and len(warn8u) == 1 and warn8u[0].levelno == logging.WARNING and "1.6" in warn8u[0].getMessage()
      and "wartet" in warn8u[0].getMessage() and "Neu konfigurieren" in warn8u[0].getMessage() and ohne_werte(p8u)
      and NETZ_ANDERS not in warn8u[0].getMessage()
      and ok8v is True and f8v is None and e8v.minor_version == 7 and e8v.options == {C.RUECKFALL_ZIEL: 75}
      and e8v.data.get(E.NETZ) == NETZ and e8v.data.get(E.HAUPT_LADEZIEL) == 90.0
      and [dict(u.data) for u in e8v.subentries.values() if u.subentry_type == E.SPEICHER] == [SP_A, SP_B] and bis_1_7(p8v)
      and ok8w is True and f8w is None and e8w.minor_version == 7 and (e8w.data, e8w.options, teile_von(e8w)) == vor8w
      and bis_1_7(p8w) and not [s for s in p8w if s.levelno >= logging.WARNING] and len(p8w) == 1
      and ok8z is True and f8z is None and e8z.minor_version == 7 and (e8z.data, e8z.options, teile_von(e8z)) == vor8z and p8z == []
      and ok8x is True and f8x is None and e8x.minor_version == 6
      and any(s.levelno >= logging.ERROR and "bleibt 1.6" in s.getMessage() for s in p8x),
      f"{ok8} {f8!r} {e8.minor_version} {[s.getMessage()[:120] for s in p8]} {e8u.minor_version} "
      f"{[(s.levelname, s.getMessage()[:160]) for s in p8u]} {e8v.minor_version} {e8v.options} {e8w.minor_version} "
      f"{[s.getMessage()[:120] for s in p8w]} {e8z.minor_version} {len(p8z)} {e8x.minor_version}")

echt_1_6 = MIG.nach_1_6


def nach_1_6_wirft(hass, entry):
    raise RuntimeError(f"Probe: {dict(entry.options)}")


MIG.nach_1_6 = nach_1_6_wirft
try:
    e8x = eintrag(5)
    vor8x = (copy.deepcopy(e8x.data), copy.deepcopy(e8x.options))
    ok8x, f8x, p8x = migrieren(e8x)
finally:
    MIG.nach_1_6 = echt_1_6
fehler8x = [s for s in p8x if s.levelno >= logging.ERROR]
check("NH08 scheitert die Migration auf 1.6 anders, bleibt der Eintrag 1.5 und laedt; das Protokoll nennt die Art der Ausnahme, nicht sie "
      "selbst",
      ok8x is True and f8x is None and e8x.minor_version == 5 and (e8x.data, e8x.options) == vor8x and len(fehler8x) == 1
      and "1.6" in fehler8x[0].getMessage() and "RuntimeError" in fehler8x[0].getMessage() and ohne_werte(p8x),
      f"{ok8x} {f8x!r} {[(s.levelname, s.getMessage()[:120], bool(s.exc_info)) for s in p8x]}")

# ---------------------------------------------------------------------------------------------------------------------
# NH09 und NH10: die Dialoge
# ---------------------------------------------------------------------------------------------------------------------


def dialog(e):
    f = CF.FoxhomeConfigFlow()
    f.eintrag, f.source, f.hass = e, "reconfigure", neuer_hass()
    return f


def schema(form):
    return (form.get("data_schema") or {}).get("schema") or {}


def vorschlag(form):
    return (form.get("data_schema") or {}).get("vorschlag") or {}


def konfig(s, feld, wert):
    return getattr(getattr(s.get(feld), "konfig", None), wert, None)


def neu_konfigurieren(e, eingabe=None):
    return versuche(asyncio.run, dialog(e).async_step_reconfigure(None if eingabe is None else dict(eingabe)))[0] or {}


e9 = eintrag(6, daten={**DATEN_P, E.HAUPT_LADEZIEL: 85.0}, optionen={C.RUECKFALL_ZIEL: 75})
form9 = neu_konfigurieren(e9)
s9 = schema(form9)
EIN9 = {**DATEN_P, E.HAUPT_LADEZIEL: 70}
gut9 = neu_konfigurieren(e9, EIN9)
daten9 = copy.deepcopy(e9.data)
e9n = eintrag(6, daten={**DATEN_P, E.HAUPT_LADEZIEL: 85.0}, optionen={C.RUECKFALL_ZIEL: 75})
vor9n = copy.deepcopy(e9n.data)
netz9 = neu_konfigurieren(e9n, {**DATEN_P, E.NETZ: ""})
ziel9 = neu_konfigurieren(e9n, {**DATEN_P, E.HAUPT_LADEZIEL: 150})
e9o = eintrag(6, optionen={C.RUECKFALL_ZIEL: 75}, speicher=())
ohne9 = neu_konfigurieren(e9o, {**ohne_netz(DATEN_P), E.HAUPT_LADEZIEL: ""})
check("NH09 Neu konfigurieren ab 1.6: zuletzt das Ladeziel (Zahl 0 bis 100 %, Schritt 1, als Feld), vorgeschlagen das gespeicherte; "
      "gespeichert als float in den Daten; mit Speichern ohne Netzzaehler netz_fehlt, ein Ladeziel ausserhalb kein_ladeziel (der Eintrag "
      "bleibt); ohne Speicher darf der Netzzaehler fehlen, ein leeres Ladeziel faellt weg",
      form9.get("step_id") == "reconfigure" and list(s9) == FELDER + [E.HAUPT_LADEZIEL]
      and type(s9.get(E.HAUPT_LADEZIEL)).__name__ == "NumberSelector"
      and (konfig(s9, E.HAUPT_LADEZIEL, "min"), konfig(s9, E.HAUPT_LADEZIEL, "max"), konfig(s9, E.HAUPT_LADEZIEL, "step"),
           konfig(s9, E.HAUPT_LADEZIEL, "unit_of_measurement"), konfig(s9, E.HAUPT_LADEZIEL, "mode")) == (0.0, 100.0, 1, "%", "box")
      and vorschlag(form9).get(E.HAUPT_LADEZIEL) == 85.0
      and gut9.get("reason") == "reconfigure_successful" and daten9.get(E.HAUPT_LADEZIEL) == 70.0
      and isinstance(daten9.get(E.HAUPT_LADEZIEL), float) and daten9.get(E.NETZ) == NETZ
      and netz9.get("errors") == {E.NETZ: "netz_fehlt"} and ziel9.get("errors") == {E.HAUPT_LADEZIEL: "kein_ladeziel"}
      and e9n.data == vor9n
      and ohne9.get("reason") == "reconfigure_successful" and E.NETZ not in e9o.data and E.HAUPT_LADEZIEL not in e9o.data,
      f"{list(s9)[-3:]} {gut9} {netz9.get('errors')} {ziel9.get('errors')} {ohne9.get('reason')} {ohne9.get('errors')}")

e9a = eintrag(5)
form9a = neu_konfigurieren(e9a)
alt9a = neu_konfigurieren(e9a, {**DATEN_P, E.NETZ: ""})
check("NH09 Neu konfigurieren bis 1.5 (etwa wenn die Migration wartet): ohne Ladeziel, und der Netzzaehler bleibt frei (der der Speicher "
      "steht dann in den Optionen)",
      list(schema(form9a)) == FELDER and alt9a.get("reason") == "reconfigure_successful" and E.NETZ not in e9a.data
      and e9a.options == OPT,
      f"{list(schema(form9a))[-2:]} {alt9a.get('reason')} {alt9a.get('errors')}")


def optionen_flow(entry):
    flow = CF.FoxhomeOptionsFlow()
    flow.config_entry = entry
    return flow


def schritt(flow, name, eingabe=None):
    return versuche(asyncio.run, getattr(flow, f"async_step_{name}")(eingabe))[0] or {}


e10 = eintrag(6, optionen={C.RUECKFALL_ZIEL: 75})
form10 = schritt(optionen_flow(e10), "init")
gut10 = schritt(optionen_flow(e10), "init", {C.RUECKFALL_ZIEL: 70})
haken10 = schritt(optionen_flow(e10), "init", {C.RUECKFALL_ZIEL: 70, CF.SPEICHER_EINSTELLEN: True})
form10a = schritt(optionen_flow(eintrag(5)), "init")
haken10a = schritt(optionen_flow(eintrag(5)), "init", {C.RUECKFALL_ZIEL: 70, CF.SPEICHER_EINSTELLEN: True})
teil10 = CF.SpeicherDialog()
teil10.eintrag, teil10.source, teil10.subentry_id = eintrag(6, optionen={C.RUECKFALL_ZIEL: 75}, speicher=TEILE[:1]), "user", None
neu10 = versuche(asyncio.run, teil10.async_step_user())[0] or {}
check("NH10 der Optionsdialog ab 1.6: nur das Rueckfall-Ziel, kein Haken Speicher einstellen (auch eingereicht fuehrt er nirgends hin), "
      "gespeichert wird nur das Rueckfall-Ziel; bis 1.5 der Haken mit dem Schritt speicher_netz; der Dialog Speicher geht ab 1.6",
      form10.get("step_id") == "init" and list(form10.get("data_schema") or {}) == [C.RUECKFALL_ZIEL]
      and gut10.get("type") == "create_entry" and gut10.get("data") == {C.RUECKFALL_ZIEL: 70}
      and haken10.get("type") == "create_entry" and haken10.get("data") == {C.RUECKFALL_ZIEL: 70}
      and CF.SPEICHER_EINSTELLEN in list(form10a.get("data_schema") or {}) and haken10a.get("step_id") == "speicher_netz"
      and neu10.get("type") == "form" and neu10.get("step_id") == "user",
      f"{list(form10.get('data_schema') or {})} {gut10} {haken10.get('type')} {haken10.get('step_id')} {haken10a.get('step_id')} "
      f"{neu10.get('type')} {neu10.get('reason')}")

# ---------------------------------------------------------------------------------------------------------------------
# NH11: die Texte
# ---------------------------------------------------------------------------------------------------------------------
UEBERSETZUNGEN = os.path.join(os.path.dirname(CF.__file__), "translations")
texte11 = {}


def ohne_version11(text: str) -> bool:
    """Seit Stufe 6d nennen die Texte keine Eintragsversion mehr (ein neuer Haushalt beginnt bei der letzten; bis 6d '1.6', '1.5')."""
    return re.search(r"\b1\.\d\b", text) is None


for sprache, knopf, netz in (("de", "Neu konfigurieren", "Netzzähler"), ("en", "Reconfigure", "grid meter")):
    with open(os.path.join(UEBERSETZUNGEN, f"{sprache}.json"), encoding="utf-8") as datei:
        d11 = json.load(datei)
    r11 = d11["config"]["step"]["reconfigure"]
    optionen11 = d11["options"]["step"]["init"]["description"]
    speicher11 = d11["config_subentries"]["speicher"]["step"]["user"]["description"]
    texte11[sprache] = {
        "Feld": bool(str(r11["data"].get(E.HAUPT_LADEZIEL) or "").strip())
        and bool(str(r11["data_description"].get(E.HAUPT_LADEZIEL) or "").strip()),
        "Fehler": all(str(d11["config"]["error"].get(k) or "").strip() for k in ("netz_fehlt", "kein_ladeziel")),
        "Beschreibung": netz in r11["description"] and ohne_version11(r11["description"])
        and ohne_version11(r11["data_description"].get(E.NETZ, "")),
        "Optionen": knopf in optionen11 and ohne_version11(optionen11),
        "Speicher": knopf in speicher11 and ohne_version11(speicher11),
    }
check("NH11 die Texte (de und en): das Feld Ladeziel mit Name und Erklaerung, die Fehler netz_fehlt und kein_ladeziel; die Beschreibung "
      "nennt den Netzzaehler; der Optionsdialog und der Dialog Speicher sagen, wo Netzzaehler und Ladeziel stehen; seit Stufe 6d ohne "
      "Eintragsversion in Beschreibung, Netzzaehler, Optionen und Speicher",
      all(all(t.values()) for t in texte11.values()) and set(texte11) == {"de", "en"}, str(texte11))

for ordner in ORDNER:
    shutil.rmtree(ordner, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
