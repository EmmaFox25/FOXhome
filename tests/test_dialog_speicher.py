"""Pruefungen fuer Stufe 4d der Gliederung, fuenften Teil (11.12.2026): die Speicher sind Teile (Eintragsversion 1.5).

Bis dahin standen die Speicher der Haus- und Speicherrechnung als Liste in den Optionen von FOXhome (S5, Optionsdialog mit der Zahl der
Speicher und je Speicher einem Schritt). Seit 4d, fuenftem Teil, legt der Betreiber jeden Speicher in HA bei FOXhome an ("Speicher
hinzufuegen", hoechstens SE.MAX_SPEICHER), aendert ihn dort (der Ladestand steht fest, er ist die Kennung) oder entfernt ihn (HAs eigenes
Entfernen eines Untereintrags); Netzzaehler und Ladeziel bleiben in den Optionen (Schritt speicher_netz). Die Migration 1.4 -> 1.5 macht
aus der Liste Untereintraege. Was nur HA selbst zeigen kann (die Dialoge mit HAs Flow-Manager und echtem voluptuous, das Neuladen, die
Migration mit HAs Speicher, die Rechnung mit HAs Zustaenden), prueft werkzeuge/speicher_dialog_ha.py in HA.

  DS01  Schluessel: die Felder des Dialogs die der Einstellung ohne module, in ihrer Reihenfolge; Domaenen und Bereiche im Kern, der
        Optionsdialog nimmt sie von dort (unveraendert); Kennung speicher_<Ladestand>
  DS02  speicher_pruefen: jede Fehlerart je Feld; nur Speicher zaehlen als andere; eine Entitaet geht der Zahl vor
  DS03  speicher_teil: Kennung, Titel, Entitaet vor Zahl, leere Felder fallen weg, Zahlen als float; beim Aendern bleibt, was der Dialog
        nicht kennt (module), ein Feld ohne Eingabe faellt weg
  DS04  speicher_aus_liste: genau die Eintraege, die die Einstellung liest, mit ihren Daten (module), der Ladestand ohne Rand
  DS05  Versionen: traegt_speicher erst ab 1.5; speicher_optionen bis 1.4 die Optionen, ab 1.5 die Liste aus den Untereintraegen
  DS06  nach_1_5: erst die Untereintraege in der Reihenfolge der Liste, dann die Liste aus den Optionen; gezaehlt, was wegfiel;
        wiederholbar; bricht es dazwischen ab, stehen die Speicher zweimal, nie keinmal
  DS07  die Einstellung bleibt: nach der Migration rechnet FOXhome mit denselben Speichern, Netzzaehler und Ladeziel
  DS08  async_migrate_entry: 1.4 -> 1.5, 1.3 gleich bis 1.5; scheitert 1.5, bleibt der Eintrag 1.4, das Protokoll ohne die Ausnahme
  DS09  der Dialog anlegen: das Formular, Fehler mit der Eingabe als Vorschlag, das Anlegen; 1.4 bricht ab, ein Speicher zu viel auch
  DS10  der Dialog aendern: ohne Ladestand, vorgeschlagen das Gespeicherte (Entitaet und Zahl getrennt), das Aendern, Fehler; 1.4 bricht ab
  DS11  Einrichtungs- und Optionsdialog: Version 1.5, die Art speicher; ab 1.5 Schritt speicher_netz (Netzzaehler und Ladeziel, leer
        oder vollstaendig), bis 1.4 der alte Weg
  DS12  Texte deutsch und englisch: Dialog "Speicher" und Schritt speicher_netz
  DS13  die Einrichtung rechnet ab 1.5 mit den Speichern aus den Teilen, bis 1.4 aus der Liste; Diagnose und Maengel kennen die Speicher

    /opt/homebrew/bin/python3.14 -I -B tests/test_dialog_speicher.py
"""

from __future__ import annotations

import asyncio
import copy
import importlib
import json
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

E = importlib.import_module("custom_components.foxhome.kern.einrichtung")
SE = importlib.import_module("custom_components.foxhome.kern.speicher_eigenschaften")
C = importlib.import_module("custom_components.foxhome.const")
MIG = importlib.import_module("custom_components.foxhome.migration")
CF = importlib.import_module("custom_components.foxhome.config_flow")
D = importlib.import_module("custom_components.foxhome.diagnostics")
TE = importlib.import_module("custom_components.foxhome.teile")
bestand = importlib.import_module("custom_components.foxhome.bestand")

ZAHL = 0
FEHLER = []
ORDNER = []
EINTRAEGE = []  # die IDs der Eintraege, die die Pruefung eingerichtet hat (teile.zentrale_vergessen am Ende)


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


def felder(t):
    return None if t is None else (t.art, t.kennung, t.titel, dict(t.daten))


# Die Speicher der Pruefung (wie die Welt von werkzeuge/speicher_dialog_ha.py): A mit je Feld einer Entitaet und der Nennleistung als
# Zahl, B mit Zahlen und gespeichertem module, C mit Rand am Ladestand und module
SP_A = {"ladestand": "sensor.probe_a_ladestand", "kapazitaet": "sensor.probe_a_kapazitaet", "inhalt": "sensor.probe_a_inhalt",
        "boden": "number.probe_a_boden", "obergrenze": "number.probe_a_obergrenze", "sonne": "sensor.probe_a_sonne",
        "laden": "sensor.probe_a_laden", "entladen": "sensor.probe_a_entladen", "abgabe": 2400.0}
SP_B = {"ladestand": "sensor.probe_b_ladestand", "kapazitaet": 2.88, "boden": 10.0, "obergrenze": 95.0, "laden": "sensor.probe_b_laden",
        "entladen": "sensor.probe_b_entladen", "abgabe": 800.0, "module": False}
SP_C = {"ladestand": " sensor.probe_c_ladestand ", "kapazitaet": "sensor.probe_c_kapazitaet", "module": True}
NETZ = "sensor.probe_netz"
FORMFELDER = ["ladestand", "kapazitaet", "kapazitaet_zahl", "inhalt", "boden", "boden_zahl", "obergrenze", "obergrenze_zahl", "sonne",
              "laden", "entladen", "abgabe", "abgabe_zahl"]
# Speicher A, wie der Betreiber ihn im Dialog eingibt
FORM_A = {"name": "Keller", **{k: v for k, v in SP_A.items() if k != "abgabe"}, "abgabe_zahl": 2400}
H0 = E.mit_geraeten(bestand.haushalt(), ())


def speicher_teil(daten, titel, kennung=None):
    ladestand = SE.entitaet(daten.get("ladestand"))
    return E.Teil(E.SPEICHER, kennung or E.speicher_kennung(ladestand), titel, dict(daten))


def eintrag(minor, optionen=None, speicher=(), version=1, entry_id=None):
    """Ein Eintrag mit dem Haushalt des Bestands (Auto und Wallbox, ohne Geraete), dazu diese Speicher (Teile) und Optionen."""
    e = A.Eintrag(entry_id=entry_id or f"DS_{version}_{minor}", options=copy.deepcopy(optionen or {}))
    e.version, e.minor_version = version, minor
    e.data = E.eintrag_daten(H0)
    e.subentries = {u.subentry_id: u for u in (A.Untereintrag(data=dict(t.daten), subentry_type=t.art, title=t.titel, unique_id=t.kennung)
                                               for t in E.untereintraege(H0) + tuple(speicher))}
    return e


def speicher_von(e):
    return [u for u in e.subentries.values() if u.subentry_type == E.SPEICHER]


def andere_von(e):
    return [(u.subentry_type, u.unique_id, u.title, dict(u.data)) for u in e.subentries.values() if u.subentry_type != E.SPEICHER]


def neuer_hass():
    ordner = tempfile.mkdtemp(prefix="foxhome_dialog_speicher_")
    ORDNER.append(ordner)
    return A.Hass(ordner)


# ---------------------------------------------------------------------------------------------------------------------
# DS01 bis DS04: das Modell
# ---------------------------------------------------------------------------------------------------------------------
check("DS01 die Felder des Dialogs sind die der Einstellung ohne module, in ihrer Reihenfolge; nur Entitaet bzw. Entitaet oder Zahl wie "
      "in der Einstellung; der Optionsdialog nimmt Domaenen, Bereiche und Reihenfolge aus dem Kern, unveraendert (Schritt und Einheit "
      "dazu); Kennung speicher_<Ladestand>; die Art speicher ist bekannt",
      E.SPEICHER_FELDER == ("ladestand", "kapazitaet", "inhalt", "boden", "obergrenze", "sonne", "laden", "entladen", "abgabe")
      and E.SPEICHER_FELDER == tuple(f for f in SE.FELDER if f != "module") and E.SPEICHER_LADESTAND == "ladestand"
      and set(E.SPEICHER_NUR_ENTITAET) == set(SE.NUR_ENTITAET) and set(E.SPEICHER_ENTITAET_ODER_ZAHL) == set(SE.ENTITAET_ODER_ZAHL)
      and CF.NUR_ENTITAET == {"ladestand": ("sensor",), "inhalt": ("sensor",), "sonne": ("sensor",), "laden": ("sensor",),
                              "entladen": ("sensor",)}
      and CF.ENTITAET_ODER_ZAHL == {"kapazitaet": (("sensor", "number", "input_number"), 0, 200, 0.01, "kWh"),
                                    "boden": (("number", "sensor", "input_number"), 0, 100, 1, "%"),
                                    "obergrenze": (("number", "sensor", "input_number"), 0, 100, 1, "%"),
                                    "abgabe": (("number", "sensor", "input_number"), 0, 20000, 1, "W")}
      and list(CF.ENTITAET_ODER_ZAHL) == ["kapazitaet", "boden", "obergrenze", "abgabe"] and CF.REIHENFOLGE == E.SPEICHER_FELDER
      and E.speicher_kennung("sensor.x") == "speicher_sensor.x" and E.SPEICHER in E.ARTEN and E.SPEICHER not in E.HOECHSTENS,
      f"{E.SPEICHER_FELDER} {CF.NUR_ENTITAET} {CF.ENTITAET_ODER_ZAHL}")

ANDERE = [speicher_teil({"ladestand": "sensor.da"}, "Keller"), E.Teil(E.GERAET, "geraet_switch.fremd", "Fremd", {"dose": "switch.fremd"})]
GUT2 = {"name": "Neu", "ladestand": "sensor.neu"}
FAELLE = {
    "leer": ({}, {"name": "name_fehlt", "ladestand": "ladestand_fehlt"}),
    "Name nur Leerzeichen": ({**GUT2, "name": "   "}, {"name": "name_fehlt"}),
    "Name keine Zeichenkette": ({**GUT2, "name": 5}, {"name": "name_fehlt"}),
    "Name vergeben (Rand, gross und klein)": ({**GUT2, "name": " kELLER "}, {"name": "name_vergeben"}),
    "Name eines Geraets": ({**GUT2, "name": "Fremd"}, {}),
    "Ladestand vergeben": ({**GUT2, "ladestand": "sensor.da"}, {"ladestand": "ladestand_vergeben"}),
    "Ladestand ein Schalter": ({**GUT2, "ladestand": "switch.x"}, {"ladestand": "keine_sensor"}),
    "Ladestand mit Rand": ({**GUT2, "ladestand": " sensor.x "}, {"ladestand": "keine_sensor"}),
    "Ladestand eine Zahl": ({**GUT2, "ladestand": 5}, {"ladestand": "keine_sensor"}),
    "Inhalt eine Zahl-Entitaet": ({**GUT2, "inhalt": "number.x"}, {"inhalt": "keine_sensor"}),
    "Sonne ein Schalter": ({**GUT2, "sonne": "switch.x"}, {"sonne": "keine_sensor"}),
    "Laden ein Schalter": ({**GUT2, "laden": "switch.x"}, {"laden": "keine_sensor"}),
    "Entladen ein Schalter": ({**GUT2, "entladen": "switch.x"}, {"entladen": "keine_sensor"}),
    "Kapazitaet ein Schalter": ({**GUT2, "kapazitaet": "switch.x"}, {"kapazitaet": "keine_entitaet"}),
    "Kapazitaet input_number": ({**GUT2, "kapazitaet": "input_number.x"}, {}),
    "Boden ein Sensor": ({**GUT2, "boden": "sensor.x"}, {}),
    "Obergrenze ein Schalter": ({**GUT2, "obergrenze": "switch.x"}, {"obergrenze": "keine_entitaet"}),
    "Abgabe ein Schalter": ({**GUT2, "abgabe": "switch.x"}, {"abgabe": "keine_entitaet"}),
    "Boden-Zahl ueber 100": ({**GUT2, "boden_zahl": 101}, {"boden_zahl": "ausser_bereich"}),
    "Obergrenze-Zahl unter 0": ({**GUT2, "obergrenze_zahl": -1}, {"obergrenze_zahl": "ausser_bereich"}),
    "Abgabe-Zahl 20000": ({**GUT2, "abgabe_zahl": 20000}, {}),
    "Abgabe-Zahl 20001": ({**GUT2, "abgabe_zahl": 20001}, {"abgabe_zahl": "ausser_bereich"}),
    "Kapazitaet-Zahl 0": ({**GUT2, "kapazitaet_zahl": 0}, {}),
    "Kapazitaet-Zahl 200": ({**GUT2, "kapazitaet_zahl": 200}, {}),
    "Kapazitaet-Zahl 200.01": ({**GUT2, "kapazitaet_zahl": 200.01}, {"kapazitaet_zahl": "ausser_bereich"}),
    "Kapazitaet-Zahl kein Wert": ({**GUT2, "kapazitaet_zahl": "viel"}, {"kapazitaet_zahl": "ausser_bereich"}),
    "Kapazitaet-Zahl unendlich": ({**GUT2, "kapazitaet_zahl": float("inf")}, {"kapazitaet_zahl": "ausser_bereich"}),
    "Kapazitaet-Zahl NaN": ({**GUT2, "kapazitaet_zahl": float("nan")}, {"kapazitaet_zahl": "ausser_bereich"}),
    "Kapazitaet-Zahl ein Wahrheitswert": ({**GUT2, "kapazitaet_zahl": True}, {"kapazitaet_zahl": "ausser_bereich"}),
    "Boden-Zahl als Text": ({**GUT2, "boden_zahl": "15"}, {}),
    "Entitaet geht der falschen Zahl vor": ({**GUT2, "kapazitaet": "sensor.k", "kapazitaet_zahl": 999}, {}),
    "Zahlfeld leer": ({**GUT2, "boden_zahl": ""}, {}),
    "Speicher A voll": ({**FORM_A, "name": "Neu"}, {}),
}
falsch2 = {n: (E.speicher_pruefen(ein, ANDERE), soll) for n, (ein, soll) in FAELLE.items()}
falsch2 = {n: v for n, v in falsch2.items() if v[0] != v[1]}
check("DS02 speicher_pruefen: Name und Ladestand Pflicht und je nur einmal (der Name ohne Rand, gross und klein gleich; nur Speicher "
      "zaehlen), der Ladestand ein Sensor ohne Rand, die Messwerte Sensoren, Kapazitaet, Boden, Obergrenze und Nennleistung eine Entitaet "
      "ihrer Domaenen oder eine endliche Zahl in ihrem Bereich (Fehler am Zahlfeld); eine Entitaet geht der Zahl vor",
      not falsch2, str(falsch2))

t3 = E.speicher_teil({"name": " Keller ", "ladestand": "sensor.a", "kapazitaet": "", "kapazitaet_zahl": 5, "inhalt": " sensor.i ",
                      "boden": "", "boden_zahl": "", "obergrenze_zahl": "90", "sonne": "sensor.s", "abgabe": "number.ab",
                      "abgabe_zahl": 100, "module": True, "fremd": 1})
alt3 = speicher_teil({"ladestand": "sensor.a", "kapazitaet": 3.0, "inhalt": "sensor.i", "module": True, "zusatz": 7}, "Alt")
t3b = E.speicher_teil({"name": "Neu", "ladestand": "sensor.a", "kapazitaet": "sensor.k", "boden_zahl": 12}, alt3)
check("DS03 speicher_teil: Kennung aus dem Ladestand, Titel der Name ohne Rand, je Feld die Entitaet ohne Rand, sonst die Zahl als float "
      "(auch aus Text), leere Felder fallen weg, Fremdes und module aus der Eingabe nicht hinein; beim Aendern bleibt, was der Dialog nicht "
      "kennt (module, Zusaetze), ein Feld ohne Eingabe faellt weg",
      felder(t3) == (E.SPEICHER, "speicher_sensor.a", "Keller", {"ladestand": "sensor.a", "kapazitaet": 5.0, "inhalt": "sensor.i",
                                                                 "obergrenze": 90.0, "sonne": "sensor.s", "abgabe": "number.ab"})
      and all(type(t3.daten[k]) is float for k in ("kapazitaet", "obergrenze"))
      and felder(t3b) == (E.SPEICHER, "speicher_sensor.a", "Neu", {"ladestand": "sensor.a", "kapazitaet": "sensor.k", "boden": 12.0,
                                                                   "module": True, "zusatz": 7}),
      f"{felder(t3)} {felder(t3b)}")

FAELLE4 = {
    "A": (SP_A, felder(speicher_teil(SP_A, "Speicher 1"))),
    "C mit Rand und module": (SP_C, (E.SPEICHER, "speicher_sensor.probe_c_ladestand", "Speicher 1",
                                     {**SP_C, "ladestand": "sensor.probe_c_ladestand"})),
    "ohne Ladestand": ({"kapazitaet": 3}, None),
    "Ladestand leer": ({"ladestand": ""}, None),
    "Ladestand eine Zahl": ({"ladestand": 5}, None),
    "Ladestand Text mit Zahl": ({"ladestand": "1.5"}, None),
    "Ladestand ohne Punkt": ({"ladestand": "ohnepunkt"}, None),
    "Ladestand mit Leerzeichen": ({"ladestand": "sensor.a b"}, None),
    "kein Woerterbuch": ("sensor.a", None),
    "nichts": (None, None),
}
falsch4 = {n: (felder(E.speicher_aus_liste(roh, 1)), soll) for n, (roh, soll) in FAELLE4.items()}
falsch4 = {n: v for n, v in falsch4.items() if v[0] != v[1]}
gelesen4 = {n: bool(SE.einstellung({SE.OPT_SPEICHER: [roh]}).speicher) for n, (roh, _s) in FAELLE4.items()}
check("DS04 speicher_aus_liste: genau die Eintraege, die die Einstellung als Speicher liest (Ladestand eine Entitaet), mit Titel "
      "Speicher <Nummer>, ihren Daten (auch module) und dem Ladestand ohne Rand; die anderen None",
      not falsch4 and all(gelesen4[n] == (soll is not None) for n, (_r, soll) in FAELLE4.items())
      and E.speicher_aus_liste(SP_B, 3).titel == "Speicher 3", f"{falsch4} {gelesen4}")

# ---------------------------------------------------------------------------------------------------------------------
# DS05 bis DS08: Versionen und Migration
# ---------------------------------------------------------------------------------------------------------------------
versionen = {}
for v, m in ((1, 1), (1, 4), (1, 5), (1, 6), (2, 5), (1, None)):
    versionen[(v, m)] = MIG.traegt_speicher(types.SimpleNamespace(version=v, minor_version=m))
OPT5 = {SE.OPT_NETZ: NETZ, SE.OPT_LADEZIEL: 90.0, SE.OPT_SPEICHER: [SP_A], C.RUECKFALL_ZIEL: 75}
o14 = MIG.speicher_optionen(eintrag(4, optionen=OPT5, speicher=[speicher_teil(SP_B, "Garage")]))
o15 = MIG.speicher_optionen(eintrag(5, optionen=OPT5, speicher=[speicher_teil(SP_B, "Garage"), speicher_teil(SP_C, "Dach")]))
o15_leer = MIG.speicher_optionen(eintrag(5, optionen={SE.OPT_NETZ: NETZ}))
check("DS05 traegt_speicher erst ab 1.5 (nur Hauptversion 1), die Fassung schreibt mindestens 1.5 (seit 5c 1.6); speicher_optionen bis 1.4 die Optionen, wie sie "
      "sind (die Teile zaehlen nicht), ab 1.5 die Optionen mit der Liste aus den Untereintraegen in ihrer Reihenfolge (ihre Daten, die Liste "
      "der Optionen zaehlt nicht), ohne Speicher eine leere Liste",
      versionen == {(1, 1): False, (1, 4): False, (1, 5): True, (1, 6): True, (2, 5): False, (1, None): False}
      and MIG.NEBENVERSION >= MIG.NEBENVERSION_SPEICHER == 5 and MIG.NEBENVERSION_WALLBOX == 4
      and not MIG.traegt_speicher(types.SimpleNamespace()) and not MIG.traegt_speicher(None)
      and o14 == OPT5 and o15 == {**OPT5, SE.OPT_SPEICHER: [SP_B, SP_C]} and o15_leer == {SE.OPT_NETZ: NETZ, SE.OPT_SPEICHER: []}
      and MIG.speicher_optionen(None) == {}, f"{versionen} {o14} {o15} {o15_leer}")


class Aufzeichnung:
    """Zeichnet die Reihenfolge der Schreibzugriffe auf HAs Eintraege auf; mit brich_bei wirft dieser Zugriff (ein Abbruch mittendrin)."""

    def __init__(self, hass, brich_bei=None):
        self.reihe, ce = [], hass.config_entries
        for name, wort in (("async_update_subentry", "untereintrag"), ("async_update_entry", "eintrag"),
                           ("async_add_subentry", "dazu"), ("async_remove_subentry", "weg")):
            setattr(ce, name, self._huelle(getattr(ce, name), wort, brich_bei == wort))

    def _huelle(self, f, wort, brechen):
        def huelle(*args, **kw):
            self.reihe.append(wort)
            if brechen:
                raise RuntimeError("Abbruch mittendrin (Probe)")
            return f(*args, **kw)
        return huelle


def migriere(e, brich_bei=None):
    hass = neuer_hass()
    auf = Aufzeichnung(hass, brich_bei)
    befund, fehler = versuche(MIG.nach_1_5, hass, e)
    return befund, fehler, auf.reihe


def gespeichert(e):
    return [(u.title, u.unique_id, dict(u.data)) for u in speicher_von(e)]


NULL = {"speicher": 0, "schon_da": 0, "ohne_ladestand": 0, "doppelt": 0, "keine_liste": 0}
OPT6 = {SE.OPT_NETZ: NETZ, SE.OPT_LADEZIEL: 90.0, SE.OPT_SPEICHER: [SP_A, SP_B, SP_C], C.RUECKFALL_ZIEL: 75,
        SE.OPT_QUELLE: "einstellung"}
e6 = eintrag(4, optionen=OPT6)
andere6 = andere_von(e6)
b6, f6, r6 = migriere(e6)
SOLL6 = [("Speicher 1", "speicher_sensor.probe_a_ladestand", SP_A), ("Speicher 2", "speicher_sensor.probe_b_ladestand", SP_B),
         ("Speicher 3", "speicher_sensor.probe_c_ladestand", {**SP_C, "ladestand": "sensor.probe_c_ladestand"})]
check("DS06 nach_1_5: je Eintrag der Liste ein Untereintrag (Titel Speicher 1, 2, 3, Kennung aus dem Ladestand, die Daten, wie sie sind, "
      "der Ladestand ohne Rand), erst sie, dann die Liste aus den Optionen; die anderen Optionen und Untereintraege bleiben; der Befund "
      "zaehlt",
      f6 is None and b6 == {**NULL, "speicher": 3} and r6 == ["dazu", "dazu", "dazu", "eintrag"] and gespeichert(e6) == SOLL6
      and e6.options == {k: v for k, v in OPT6.items() if k != SE.OPT_SPEICHER} and andere_von(e6) == andere6,
      f"{b6} {f6!r} {r6} {gespeichert(e6)} {e6.options}")
DOPPELT = {**SP_B, "ladestand": SP_A["ladestand"] + " "}
e6b = eintrag(4, optionen={SE.OPT_SPEICHER: [SP_A, {"kapazitaet": 3}, "kaputt", DOPPELT, SP_B]})
b6b, f6b, r6b = migriere(e6b)
e6c = eintrag(4, optionen={C.RUECKFALL_ZIEL: 75})
b6c, f6c, r6c = migriere(e6c)
e6d = eintrag(4, optionen={SE.OPT_SPEICHER: "kaputt", C.RUECKFALL_ZIEL: 75})
b6d, f6d, r6d = migriere(e6d)
e6e = eintrag(4, optionen={SE.OPT_SPEICHER: [], C.RUECKFALL_ZIEL: 75})
b6e, f6e, r6e = migriere(e6e)
check("DS06 nach_1_5: ein Eintrag ohne Ladestand und einer, dessen Ladestand schon ein Speicher hat, bleiben weg und werden gezaehlt, "
      "gezaehlt die uebernommenen (Speicher 1, Speicher 2); ohne Liste in den Optionen wird nichts geschrieben; eine Liste, die keine ist, "
      "oder eine leere verschwindet aus den Optionen",
      f6b is None and b6b == {**NULL, "speicher": 2, "ohne_ladestand": 2, "doppelt": 1}
      and gespeichert(e6b) == [SOLL6[0], ("Speicher 2", "speicher_sensor.probe_b_ladestand", SP_B)] and e6b.options == {}
      and f6c is None and b6c == NULL and r6c == [] and e6c.options == {C.RUECKFALL_ZIEL: 75}
      and f6d is None and b6d == {**NULL, "keine_liste": 1} and r6d == ["eintrag"] and e6d.options == {C.RUECKFALL_ZIEL: 75}
      and f6e is None and b6e == NULL and r6e == ["eintrag"] and e6e.options == {C.RUECKFALL_ZIEL: 75} and not speicher_von(e6e),
      f"{b6b} {gespeichert(e6b)} {b6c} {r6c} {b6d} {r6d} {b6e} {r6e}")
e6f = eintrag(4, optionen=OPT6)
b6f, f6f, r6f = migriere(e6f, brich_bei="eintrag")
zweimal = (gespeichert(e6f), dict(e6f.options))
b6g, f6g, r6g = migriere(e6f)
e6h = eintrag(4, optionen=OPT6)
b6h, f6h, r6h = migriere(e6h, brich_bei="dazu")
keinmal = (gespeichert(e6h), dict(e6h.options))
b6i, f6i, r6i = migriere(e6h)
check("DS06 bricht es zwischen den Untereintraegen und den Optionen ab, stehen die Speicher zweimal (nie keinmal); der naechste Lauf legt "
      "keinen doppelt an (schon_da) und raeumt die Optionen; bricht es beim ersten Untereintrag ab, bleibt alles, wie es war, und der "
      "naechste Lauf macht es ganz",
      isinstance(f6f, RuntimeError) and r6f == ["dazu", "dazu", "dazu", "eintrag"] and zweimal == (SOLL6, OPT6)
      and f6g is None and b6g == {**NULL, "schon_da": 3} and r6g == ["eintrag"] and gespeichert(e6f) == SOLL6
      and e6f.options == {k: v for k, v in OPT6.items() if k != SE.OPT_SPEICHER}
      and isinstance(f6h, RuntimeError) and keinmal == ([], OPT6) and f6i is None and b6i == {**NULL, "speicher": 3}
      and gespeichert(e6h) == SOLL6, f"{f6f!r} {r6f} {zweimal} {b6g} {r6g} {f6h!r} {keinmal} {b6i}")

LISTEN7 = {
    "A, B, C": [SP_A, SP_B, SP_C],
    "nur B": [SP_B],
    "leer": [],
    "mit ungueltigem": [SP_A, {"kapazitaet": 3}, SP_B],
    "A mit module": [{**SP_A, "module": True}],
    "fuenf (zu viele)": [SP_A, SP_B, SP_C, {"ladestand": "sensor.probe_d"}, {"ladestand": "sensor.probe_e"}],
}
anders7 = {}
for n, liste in LISTEN7.items():
    for opt in ({SE.OPT_NETZ: NETZ, SE.OPT_LADEZIEL: 85.0, SE.OPT_SPEICHER: copy.deepcopy(liste)}, {SE.OPT_SPEICHER: copy.deepcopy(liste)}):
        vorher = SE.einstellung(opt)
        e7 = eintrag(4, optionen=opt)
        _b, f7, _r = migriere(e7)
        e7.minor_version = 5
        nachher = SE.einstellung(MIG.speicher_optionen(e7))
        soll_fehler = tuple(f for f in vorher.fehler if not (f.startswith("speicher_") and not f.endswith("_zu_viele")))
        if f7 is not None or (nachher.netz, nachher.ladeziel, nachher.speicher) != (vorher.netz, vorher.ladeziel, vorher.speicher) \
                or nachher.fehler != soll_fehler:
            anders7[(n, SE.OPT_NETZ in opt)] = (vorher, nachher, f7)
check("DS07 die Einstellung bleibt: nach der Migration liest die Einstellung aus den Teilen dieselben Speicher (Felder, Reihenfolge, "
      "module), denselben Netzzaehler und dasselbe Ladeziel wie vorher aus der Liste; es fallen nur die Fehler der Eintraege weg, die die "
      "Einstellung schon immer wegliess (zu viele bleiben zu viele)",
      not anders7, str(anders7)[:1500])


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


e8 = eintrag(4, optionen=OPT6)
ok8, f8, p8 = migrieren(e8)
e8b = eintrag(3, optionen={C.ELLI_ADRESSE: "box", C.ELLI_PASSWORT: "pw", SE.OPT_SPEICHER: [SP_B]})
ok8b, f8b, p8b = migrieren(e8b)
box8b = next((dict(u.data) for u in e8b.subentries.values() if u.subentry_type == E.WALLBOX), {})
check("DS08 async_migrate_entry 1.4 -> 1.5: die Speicher stehen danach in Teilen, nicht mehr in den Optionen, das Protokoll sagt es mit "
      "dem Befund (weiter auf 1.6 geht es hier nicht: die Optionen nennen einen anderen Netzzaehler als der Bestand, tests/test_netz_haupt.py); "
      "ein Eintrag 1.3 ohne Netzzaehler geht gleich bis zur Version der Fassung (der Zugang in den Teil Wallbox, die Speicher in Teile)",
      ok8 is True and f8 is None and e8.minor_version == 5 and gespeichert(e8) == SOLL6 and SE.OPT_SPEICHER not in e8.options
      and any("1.5" in s.getMessage() and "'speicher': 3" in s.getMessage() for s in p8)
      and ok8b is True and f8b is None and e8b.minor_version == MIG.NEBENVERSION and gespeichert(e8b) == [("Speicher 1", SOLL6[1][1], SP_B)]
      and e8b.options == {} and box8b.get(E.BOX_ADRESSE) == "box" and box8b.get(E.BOX_PASSWORT) == "pw",
      f"{ok8} {f8!r} {e8.minor_version} {[s.getMessage() for s in p8]} {ok8b} {f8b!r} {e8b.minor_version} {e8b.options}")
echt_1_5 = MIG.nach_1_5


def nach_1_5_wirft(hass, entry):
    raise RuntimeError(f"Probe: {dict(entry.options)}")


MIG.nach_1_5 = nach_1_5_wirft
try:
    e8c = eintrag(4, optionen={**OPT6, C.ELLI_PASSWORT: "geheim.wort"})
    ok8c, f8c, p8c = migrieren(e8c)
finally:
    MIG.nach_1_5 = echt_1_5
fehler8c = [s for s in p8c if s.levelno >= logging.ERROR]
check("DS08 scheitert die Migration auf 1.5, bleibt der Eintrag 1.4 und laedt (die Liste in den Optionen wie bisher); das Protokoll "
      "sagt es mit der Art der Ausnahme, aber ohne sie selbst (ohne Wallbox koennte ein Zugang in den Optionen stehen): kein Wert, keine "
      "exc_info",
      ok8c is True and f8c is None and e8c.minor_version == 4 and e8c.options == {**OPT6, C.ELLI_PASSWORT: "geheim.wort"}
      and len(fehler8c) == 1 and "1.5" in fehler8c[0].getMessage() and "RuntimeError" in fehler8c[0].getMessage()
      and not any(s.exc_info for s in p8c) and not any("geheim" in s.getMessage() or "Probe" in s.getMessage() for s in p8c)
      and not speicher_von(e8c),
      f"{ok8c} {f8c!r} {[(s.levelname, s.getMessage(), bool(s.exc_info)) for s in p8c]}")

# ---------------------------------------------------------------------------------------------------------------------
# DS09 bis DS12: die Dialoge und ihre Texte
# ---------------------------------------------------------------------------------------------------------------------


def dialog(entry, source="user", subentry_id=None):
    f = CF.SpeicherDialog()
    f.eintrag, f.source, f.subentry_id = entry, source, subentry_id
    return f


def schema(form):
    return (form.get("data_schema") or {}).get("schema") or {}


def vorschlag(form):
    return (form.get("data_schema") or {}).get("vorschlag")


def konfig(s, feld, wert):
    """Ein Wert der Konfiguration einer Auswahl im Schema (None, wenn es ihn nicht gibt: eine Mutation soll fallen, nicht abstuerzen)."""
    return getattr(getattr(s.get(feld), "konfig", None), wert, None)


def art(s, feld):
    return type(s.get(feld)).__name__


e9 = eintrag(5)
leer9, _ = versuche(asyncio.run, dialog(e9).async_step_user())
s9 = schema(leer9 or {})
check("DS09 anlegen, leeres Formular: Schritt user mit dem Namen (Text), dann den Feldern des Speichers in der Reihenfolge der Einstellung "
      "(Ladestand und Messwerte als Sensor, Kapazitaet, Boden, Obergrenze und Nennleistung als Entitaet und als Zahl mit Bereich, Schritt "
      "und Einheit), ohne Fehler und Vorschlag; der Platzhalter hoechstens",
      (leer9 or {}).get("type") == "form" and leer9.get("step_id") == "user" and list(s9) == ["name"] + FORMFELDER
      and art(s9, "name") == "TextSelector"
      and all(art(s9, f) == "EntitySelector" and konfig(s9, f, "domain") == ["sensor"] for f in SE.NUR_ENTITAET)
      and all(art(s9, f) == "EntitySelector" and konfig(s9, f, "domain") == list(CF.ENTITAET_ODER_ZAHL[f][0])
              and art(s9, f + "_zahl") == "NumberSelector"
              and (konfig(s9, f + "_zahl", "min"), konfig(s9, f + "_zahl", "max"), konfig(s9, f + "_zahl", "step"),
                   konfig(s9, f + "_zahl", "unit_of_measurement")) == CF.ENTITAET_ODER_ZAHL[f][1:] for f in SE.ENTITAET_ODER_ZAHL)
      and not leer9.get("errors") and vorschlag(leer9) == {}
      and leer9.get("description_placeholders") == {"hoechstens": str(SE.MAX_SPEICHER)}, str(leer9)[:900])
ein9 = {"name": "", "ladestand": "switch.x", "boden_zahl": 150, "kapazitaet": "sensor.k"}
falsch9, _ = versuche(asyncio.run, dialog(e9).async_step_user(dict(ein9)))
gut9, _ = versuche(asyncio.run, dialog(e9).async_step_user(dict(FORM_A)))
check("DS09 anlegen: eine falsche Eingabe zeigt das Formular mit den Fehlern je Feld und der Eingabe als Vorschlag; eine gute legt den "
      "Untereintrag an: Titel der Name, Kennung aus dem Ladestand, die Daten aus speicher_teil",
      (falsch9 or {}).get("type") == "form" and falsch9.get("errors") == {"name": "name_fehlt", "ladestand": "keine_sensor",
                                                                          "boden_zahl": "ausser_bereich"}
      and vorschlag(falsch9) == ein9
      and gut9 == {"type": "create_entry", "title": "Keller", "unique_id": "speicher_sensor.probe_a_ladestand",
                   "data": dict(E.speicher_teil(FORM_A).daten)} and gut9["data"] == SP_A, f"{falsch9} {gut9}")
ab9, _ = versuche(asyncio.run, dialog(eintrag(4)).async_step_user(dict(FORM_A)))
VIER = [speicher_teil({"ladestand": f"sensor.probe_{i}"}, f"Speicher {i}") for i in range(1, SE.MAX_SPEICHER + 1)]
voll9, _ = versuche(asyncio.run, dialog(eintrag(5, speicher=VIER)).async_step_user(dict(FORM_A)))
drei9, _ = versuche(asyncio.run, dialog(eintrag(5, speicher=VIER[:-1])).async_step_user(dict(FORM_A)))
schon9, _ = versuche(asyncio.run, dialog(eintrag(5, speicher=[speicher_teil(SP_A, "Dach")])).async_step_user(dict(FORM_A)))
check("DS09 anlegen mit einem Eintrag 1.4 (die Migration auf 1.5 ging schief): Abbruch nicht_bereit; mit schon so vielen Speichern, wie "
      "die Einstellung rechnet: Abbruch zu_viele mit dem Platzhalter (einer weniger geht); gibt es den Ladestand schon: Fehler am Ladestand",
      ab9 == {"type": "abort", "reason": "nicht_bereit"}
      and voll9 == {"type": "abort", "reason": "zu_viele", "description_placeholders": {"hoechstens": str(SE.MAX_SPEICHER)}}
      and (drei9 or {}).get("type") == "create_entry"
      and (schon9 or {}).get("errors") == {"ladestand": "ladestand_vergeben"}, f"{ab9} {voll9} {drei9} {schon9}")

TEIL_A = speicher_teil({**SP_A, "module": True, "zusatz": 7}, "Keller")
TEIL_B = speicher_teil(SP_B, "Garage")
e10 = eintrag(5, speicher=[TEIL_A, TEIL_B])
sid_a = next(sid for sid, u in e10.subentries.items() if u.unique_id == TEIL_A.kennung)
leer10, _ = versuche(asyncio.run, dialog(e10, "reconfigure", sid_a).async_step_reconfigure())
sid_b = next(sid for sid, u in e10.subentries.items() if u.unique_id == TEIL_B.kennung)
leer10b, _ = versuche(asyncio.run, dialog(e10, "reconfigure", sid_b).async_step_reconfigure())
check("DS10 aendern, Formular: Schritt reconfigure mit denselben Feldern ohne den Ladestand; vorgeschlagen der Titel als Name, je Feld die "
      "Entitaet im Entitaetsfeld, die Zahl im Zahlfeld (nie module); der Platzhalter ladestand",
      (leer10 or {}).get("type") == "form" and leer10.get("step_id") == "reconfigure"
      and list(schema(leer10)) == ["name"] + FORMFELDER[1:]
      and vorschlag(leer10) == {"name": "Keller", **{k: v for k, v in SP_A.items() if k not in ("ladestand", "abgabe")},
                                "abgabe_zahl": 2400.0}
      and leer10.get("description_placeholders") == {"ladestand": SP_A["ladestand"]}
      and vorschlag(leer10b) == {"name": "Garage", "kapazitaet_zahl": 2.88, "boden_zahl": 10.0, "obergrenze_zahl": 95.0,
                                 "laden": SP_B["laden"], "entladen": SP_B["entladen"], "abgabe_zahl": 800.0},
      f"{leer10} {vorschlag(leer10b)}")


def aendern(eingabe, sid=None):
    e = eintrag(5, speicher=[TEIL_A, TEIL_B])
    s = sid or next(k for k, u in e.subentries.items() if u.unique_id == TEIL_A.kennung)
    f = dialog(e, "reconfigure", s)
    erg, fehler = versuche(asyncio.run, f.async_step_reconfigure(dict(eingabe)))
    return erg, fehler, getattr(f, "geaendert", None)


a10, fa10, g10 = aendern({"name": " Keller neu ", "kapazitaet": "", "kapazitaet_zahl": 5, "boden_zahl": 12,
                          "ladestand": "sensor.anders"})
b10, fb10, gb10 = aendern({"name": "garage", "kapazitaet_zahl": 5})
c10, fc10, gc10 = aendern({"name": "Keller", "obergrenze_zahl": 120})
d10, fd10, gd10 = aendern({"name": "Keller"})
e10c = eintrag(4, speicher=[TEIL_A])
ab10, _ = versuche(asyncio.run, dialog(e10c, "reconfigure", next(iter(speicher_von(e10c))).subentry_id).async_step_reconfigure())
e10d = eintrag(5, speicher=[speicher_teil({"ladestand": "number.probe_x"}, "X")])
base10, _ = versuche(asyncio.run, dialog(e10d, "reconfigure", next(iter(speicher_von(e10d))).subentry_id).async_step_reconfigure(
    {"name": "X"}))
check("DS10 aendern: Titel der neue Name, die Daten aus der Eingabe (Zahl als float), der Ladestand bleibt (auch wenn die Eingabe einen "
      "nennt), module und Zusaetze bleiben, ein Feld ohne Eingabe faellt weg; ein Name, den ein anderer Speicher hat, und eine Zahl "
      "ausser Bereich zeigen das Formular mit der Eingabe, geaendert wird nichts; der eigene Name geht; ein Ladestand, den der Dialog "
      "nicht nimmt (die Migration nimmt jeden, den die Einstellung las), gilt dem ganzen Formular (base); ein Eintrag 1.4 bricht ab",
      a10 == d10 == {"type": "abort", "reason": "reconfigure_successful"}
      and (g10 or {}).get("title") == "Keller neu"
      and g10.get("data") == {"ladestand": SP_A["ladestand"], "kapazitaet": 5.0, "boden": 12.0, "module": True, "zusatz": 7}
      and (b10 or {}).get("errors") == {"name": "name_vergeben"} and vorschlag(b10) == {"name": "garage", "kapazitaet_zahl": 5}
      and gb10 is None and (c10 or {}).get("errors") == {"obergrenze_zahl": "ausser_bereich"} and gc10 is None
      and (gd10 or {}).get("data") == {"ladestand": SP_A["ladestand"], "module": True, "zusatz": 7}
      and (base10 or {}).get("errors") == {"base": "keine_sensor"}
      and ab10 == {"type": "abort", "reason": "nicht_bereit"}, f"{g10} {b10} {c10} {gd10} {ab10} {base10}")

typen11 = CF.FoxhomeConfigFlow.async_get_supported_subentry_types(eintrag(5))


def optionen_flow(entry):
    flow = CF.FoxhomeOptionsFlow()
    flow.config_entry = entry
    return flow


def schritt(flow, name, eingabe=None):
    return versuche(asyncio.run, getattr(flow, f"async_step_{name}")(eingabe))[0]


OPT11 = {C.RUECKFALL_ZIEL: 75, SE.OPT_NETZ: NETZ, SE.OPT_LADEZIEL: 90.0, SE.OPT_QUELLE: "einstellung"}
fl = optionen_flow(eintrag(5, optionen={**OPT11, SE.OPT_SPEICHER: [SP_C]}, speicher=[TEIL_A, TEIL_B]))
f11 = schritt(fl, "init", {C.RUECKFALL_ZIEL: 70, CF.SPEICHER_EINSTELLEN: True})
f11_fehler = schritt(fl, "speicher_netz", {SE.OPT_NETZ: "", SE.OPT_LADEZIEL: 80})
f11_gut = schritt(fl, "speicher_netz", {SE.OPT_NETZ: " sensor.anderes_netz ", SE.OPT_LADEZIEL: 80})
fl_leer = optionen_flow(eintrag(5, optionen=dict(OPT11)))
schritt(fl_leer, "init", {C.RUECKFALL_ZIEL: 75, CF.SPEICHER_EINSTELLEN: True})
f11_ohne = schritt(fl_leer, "speicher_netz", {SE.OPT_NETZ: "sensor.anderes_netz", SE.OPT_LADEZIEL: 80})
f11_leer = schritt(fl_leer, "speicher_netz", {SE.OPT_NETZ: "", SE.OPT_LADEZIEL: 80})
fl14 = optionen_flow(eintrag(4, optionen={**OPT11, SE.OPT_SPEICHER: [SP_A]}))
f11_14 = schritt(fl14, "init", {C.RUECKFALL_ZIEL: 75, CF.SPEICHER_EINSTELLEN: True})
check("DS11 der Einrichtungsdialog schreibt mindestens 1.5 (seit 5c 1.6) und bietet die Art speicher mit ihrem Dialog (neben geraet und wallbox, seit 4d, viertem Teil, auch auto); der Optionsdialog "
      "ab 1.5 fuehrt mit dem Haken zum Schritt speicher_netz (Netzzaehler und Ladeziel, Platzhalter: wie viele Speicher angelegt sind) und "
      "speichert Netzzaehler (ohne Rand) und Ladeziel, nie eine Liste; mit Speichern ohne Netzzaehler netz_fehlt, ohne Speicher mit "
      "Netzzaehler speicher_fehlen (das Formular mit der Eingabe), ohne beides leer; bis 1.4 der alte Schritt speicher mit der Zahl",
      CF.FoxhomeConfigFlow.MINOR_VERSION == MIG.NEBENVERSION >= 5
      and {k: typen11.get(k) for k in (E.GERAET, E.WALLBOX, E.SPEICHER)} == {E.GERAET: CF.GeraetDialog, E.WALLBOX: CF.WallboxDialog,
                                                                       E.SPEICHER: CF.SpeicherDialog}
      and (f11 or {}).get("step_id") == "speicher_netz" and list(f11.get("data_schema") or {}) == [SE.OPT_NETZ, SE.OPT_LADEZIEL]
      and f11.get("description_placeholders") == {"speicher": "2"} and not f11.get("errors")
      and (f11_fehler or {}).get("errors") == {SE.OPT_NETZ: "netz_fehlt"} and f11_fehler.get("step_id") == "speicher_netz"
      and (f11_gut or {}).get("type") == "create_entry"
      and f11_gut.get("data") == {C.RUECKFALL_ZIEL: 70, SE.OPT_NETZ: "sensor.anderes_netz", SE.OPT_LADEZIEL: 80.0,
                                  SE.OPT_QUELLE: "einstellung"}
      and (f11_ohne or {}).get("errors") == {SE.OPT_NETZ: "speicher_fehlen"}
      and (f11_ohne.get("description_placeholders") or {}).get("speicher") == "0"
      and (f11_leer or {}).get("type") == "create_entry"
      and f11_leer.get("data") == {C.RUECKFALL_ZIEL: 75, SE.OPT_LADEZIEL: 80.0, SE.OPT_QUELLE: "einstellung"}
      and (f11_14 or {}).get("step_id") == "speicher" and CF.SPEICHER_ANZAHL in list(f11_14.get("data_schema") or {}),
      f"{typen11} {f11} {f11_fehler} {f11_gut} {f11_ohne} {f11_leer} {(f11_14 or {}).get('step_id')}")

UEBERSETZUNGEN = os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations")  # FOXHOME_DIR: die Kopie der Mutationsprobe
FEHLERARTEN = {"name_fehlt", "name_vergeben", "ladestand_fehlt", "ladestand_vergeben", "keine_sensor", "keine_entitaet", "ausser_bereich"}
texte_falsch = {}
for sprache in ("de", "en"):
    with open(os.path.join(UEBERSETZUNGEN, f"{sprache}.json"), encoding="utf-8") as datei:
        ganz = json.load(datei)
    w = ganz.get("config_subentries", {}).get("speicher", {})
    schritte = w.get("step") or {}
    probleme = []
    for name, soll in (("user", ["name"] + FORMFELDER), ("reconfigure", ["name"] + FORMFELDER[1:])):
        st = schritte.get(name) or {}
        if list(st.get("data") or {}) != soll or list(st.get("data_description") or {}) != soll:
            probleme.append(f"{name}: Felder")
        if not all(isinstance(x, str) and x.strip() for x in [st.get("title"), st.get("description")]
                   + list((st.get("data") or {}).values()) + list((st.get("data_description") or {}).values())):
            probleme.append(f"{name}: leer")
    if "{hoechstens}" not in str((schritte.get("user") or {}).get("description")) \
            or "{ladestand}" not in str((schritte.get("reconfigure") or {}).get("description")) \
            or "{ladestand}" in str((schritte.get("user") or {}).get("description")) \
            or "{hoechstens}" in str((schritte.get("reconfigure") or {}).get("description")):
        probleme.append("Platzhalter")
    if set(w.get("error") or {}) != FEHLERARTEN or set(w.get("abort") or {}) != {"nicht_bereit", "zu_viele", "reconfigure_successful",
                                                                                   "already_configured"}:
        probleme.append(f"Fehler/Abbruch {sorted(w.get('error') or {})} {sorted(w.get('abort') or {})}")
    if "{hoechstens}" not in str((w.get("abort") or {}).get("zu_viele")):
        probleme.append("Platzhalter zu_viele")
    if not (isinstance(w.get("entry_type"), str) and w["entry_type"].strip()) or set(w.get("initiate_flow") or {}) != {"user", "reconfigure"}:
        probleme.append("Art/Start")
    o = ganz.get("options") or {}
    sn = (o.get("step") or {}).get("speicher_netz") or {}
    if list(sn.get("data") or {}) != [SE.OPT_NETZ, SE.OPT_LADEZIEL] or "{speicher}" not in str(sn.get("description")) \
            or not all(isinstance(x, str) and x.strip() for x in [sn.get("title")] + list((sn.get("data") or {}).values())):
        probleme.append("speicher_netz")
    if not str((o.get("error") or {}).get("speicher_fehlen") or "").strip():
        probleme.append("speicher_fehlen")
    if probleme:
        texte_falsch[sprache] = probleme
check("DS12 Texte deutsch und englisch: config_subentries.speicher mit beiden Schritten (genau die Felder und Hilfen in der Reihenfolge "
      "des Formulars, nichts leer), jeder Fehlerart, die speicher_pruefen geben kann, jedem Abbruch, den Platzhaltern hoechstens (Anlegen, "
      "zu_viele) und ladestand (Aendern), Name der Art und Knoepfen; im Optionsdialog der Schritt speicher_netz mit Netzzaehler, Ladeziel "
      "und dem Platzhalter speicher und der Fehler speicher_fehlen",
      not texte_falsch, str(texte_falsch))

# ---------------------------------------------------------------------------------------------------------------------
# DS13: Einrichtung, Diagnose, Maengel
# ---------------------------------------------------------------------------------------------------------------------


def einrichten(entry):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.SPEICHER, A.AUSSTEHEND):
        liste.clear()
    EINTRAEGE.append(entry.entry_id)
    ok, fehler = versuche(asyncio.run, paket.async_setup_entry(neuer_hass(), entry))
    return ok, fehler, getattr(entry, "runtime_data", None)


def einstellung_von(system):
    return getattr(getattr(system, "haus_speicher", None), "einstellung", None)


OPT13 = {SE.OPT_NETZ: NETZ, SE.OPT_LADEZIEL: 90.0}
ok13, f13, sys13 = einrichten(eintrag(5, optionen={**OPT13, SE.OPT_SPEICHER: [SP_C]}, speicher=[TEIL_B, TEIL_A], entry_id="DS13_15"))
ok13b, f13b, sys13b = einrichten(eintrag(4, optionen={**OPT13, SE.OPT_SPEICHER: [SP_C]}, speicher=[TEIL_B], entry_id="DS13_14"))
soll13 = SE.einstellung({**OPT13, SE.OPT_SPEICHER: [SP_B, {**SP_A, "module": True, "zusatz": 7}]})
soll13b = SE.einstellung({**OPT13, SE.OPT_SPEICHER: [SP_C]})
check("DS13 die Einrichtung rechnet ab 1.5 mit den Speichern aus den Teilen (in ihrer Reihenfolge; eine Liste in den Optionen zaehlt "
      "nicht), bis 1.4 mit der Liste der Optionen (die Teile zaehlen nicht); Netzzaehler und Ladeziel aus den Optionen",
      ok13 is True and f13 is None and einstellung_von(sys13) == soll13 and soll13.aktiv and len(soll13.speicher) == 2
      and ok13b is True and f13b is None and einstellung_von(sys13b) == soll13b and len(soll13b.speicher) == 1,
      f"{ok13} {f13!r} {einstellung_von(sys13)} {ok13b} {f13b!r} {einstellung_von(sys13b)}")
e13d = eintrag(5, optionen=OPT13, speicher=[TEIL_A, TEIL_B], entry_id="01KEINEIDINDERDIAGNOSE13")  # riegel: erlaubt (erfundene Kennung)
d13, fehler13 = versuche(D.diagnose, e13d)
roh13 = json.dumps(d13, ensure_ascii=False) if d13 is not None else ""
sp13 = [t for t in ((d13 or {}).get("eintrag") or {}).get("teile") or [] if t.get("art") == E.SPEICHER]
mangel13 = E.maengel(E.Haushalt({}, (speicher_teil({"ladestand": "number.probe_x"}, "X"), TEIL_B)))
check("DS13 die Diagnose eines Eintrags 1.5 zeigt die Speicher als Teile (die Entitaeten nur mit Domaene, Zahlen und module, wie sie "
      "sind), keine Entitaet der Probe steht darin; die Maengel nennen einen Speicher, dessen Ladestand kein Sensor ist (nur ihn)",
      fehler13 is None and len(sp13) == 2 and all(t["daten"].get("ladestand") == f"sensor.{D.GESCHWAERZT}" for t in sp13)
      and any(t["daten"].get("abgabe") == 2400.0 and t["daten"].get("module") is True for t in sp13) and "probe_" not in roh13
      and (d13 or {}).get("eintrag", {}).get("version") == "1.5" and (d13 or {}).get("maengel") == []
      and mangel13 == ["Speicher speicher_number.probe_x: Ladestand keine sensor-Entitaet: 'number.probe_x'"],
      f"{fehler13!r} {roh13[:700]} {mangel13}")

for eid in EINTRAEGE:
    TE.zentrale_vergessen(eid)
for ordner in ORDNER:
    shutil.rmtree(ordner, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
