"""Pruefungen fuer Stufe 4d der Gliederung, dritten Teil (11.12.2026): die Wallbox ist ein Dialog, ihr Zugang steht im Teil (1.4).

Bis dahin standen Adresse, Benutzer und Passwort der eigenen Schnittstelle der Box in den Optionen von FOXhome, und die Wallbox kam aus dem
Bestand (seit 4c als Untereintrag). Seit 4d, drittem Teil, legt der Betreiber sie in HA bei FOXhome an ("Wallbox hinzufuegen", hoechstens
eine), aendert sie dort (die Rollen und den Zugang; ein leeres Passwort laesst das gespeicherte stehen, eine leere Adresse nimmt den Zugang
weg) oder entfernt sie (HAs eigenes Entfernen eines Untereintrags). Die Migration 1.3 -> 1.4 zieht den Zugang aus den Optionen in den
Untereintrag der Wallbox. Was nur HA selbst zeigen kann (der Dialog mit HAs Flow-Manager und echtem voluptuous, Pflicht und frei, das
Neuladen, die Migration mit HAs Speicher, die Diagnose mit HAs Schwaerzung, der Rueckweg), prueft werkzeuge/wallbox_dialog_ha.py in HA.

  DW01  Schluessel: der Zugang mit denselben Schluesseln wie bisher in den Optionen; Kennung und Titel wie seit 4c; die Rollen des Dialogs
        genau die der Box; Pflicht genau die zehn, die FOXhome ohne Rueckfall liest
  DW02  wallbox_pruefen: jede Fehlerart je Feld; das Geraet ohne Rand; die Adresse nur Host oder IP (mit Port); eine Adresse ohne Passwort
        (auch ohne gespeichertes) ist ein Fehler, ohne Adresse zaehlt das Passwort nicht; eine gute Eingabe gibt keinen Fehler
  DW03  wallbox_teil: Kennung, Titel, Art; leere Rollen fallen weg; Adresse und Benutzer ohne Rand, ein leerer Benutzer faellt weg; das
        Passwort, wie es ist, ein leeres laesst das gespeicherte stehen; eine leere Adresse nimmt den Zugang ganz; was der Dialog nicht
        kennt, bleibt
  DW04  der Zugang nennt sich nie: Teil und Haushalt verdecken ihn in ihrer Darstellung; box_zugang
  DW05  eine Wallbox aus genau den Pflichtfeldern traegt die fuenf Schatten und den Katalog; fehlt eine Pflichtrolle, faellt ein Schatten
  DW06  Versionen: traegt_zugang erst ab 1.4; der Zugang bis 1.3 aus den Optionen, ab 1.4 aus dem Teil
  DW07  nach_1_4: zieht den Zugang in den Untereintrag, dann aus den Optionen; ohne Wallbox oder ohne Zugang bleibt alles; nichts
        ueberschreibt einen Zugang im Untereintrag; leere Werte ziehen nicht mit; bricht es dazwischen ab, steht er zweimal; wiederholbar
  DW08  async_migrate_entry: 1.3 -> 1.4, 1.2 gleich bis 1.4; scheitert 1.4, bleibt der Eintrag 1.3, und das Protokoll nennt keinen Wert
  DW09  der Dialog anlegen: das Formular (Felder in dieser Reihenfolge, Domaenen, das Passwort verdeckt), Fehler mit der Eingabe als
        Vorschlag ohne Passwort, das Anlegen; 1.3 bricht ab (nicht_bereit), eine zweite Wallbox auch (schon_da)
  DW10  der Dialog aendern: vorgeschlagen das Gespeicherte ohne Passwort und Art, der Platzhalter sagt nur, ob eins gespeichert ist; ein
        leeres Passwort laesst es stehen, ein neues ersetzt es, eine leere Adresse nimmt den Zugang; Fehler; 1.3 bricht ab
  DW11  der Einrichtungsdialog: Version 1.4, die Arten geraet und wallbox; der Optionsdialog ab 1.4 ohne Zugang (Formular und Speichern),
        bis 1.3 mit
  DW12  Texte deutsch und englisch: die Schritte mit genau den Feldern und Hilfen, jeder Fehler, jeder Abbruch, der Platzhalter
  DW13  die Diagnose eines Eintrags 1.4 schwaerzt den Zugang im Teil, keiner seiner Werte steht darin
  DW14  die Einrichtung: ab 1.4 die Schnittstelle der Box mit dem Zugang aus dem Teil (die Optionen zaehlen nicht mehr), bis 1.3 aus den
        Optionen; ohne Zugang keine

    /opt/homebrew/bin/python3.14 -I -B tests/test_dialog_wallbox.py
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
C = importlib.import_module("custom_components.foxhome.const")
MIG = importlib.import_module("custom_components.foxhome.migration")
CF = importlib.import_module("custom_components.foxhome.config_flow")
D = importlib.import_module("custom_components.foxhome.diagnostics")
EL = importlib.import_module("custom_components.foxhome.elli")
KAT = importlib.import_module("custom_components.foxhome.katalog")
TE = importlib.import_module("custom_components.foxhome.teile")
bestand = importlib.import_module("custom_components.foxhome.bestand")
SCHATTEN = {m: importlib.import_module(f"custom_components.foxhome.{m}")
            for m in ("schatten", "schatten_box", "schatten_laden", "schatten_fahrtenbuch", "schatten_meldungen")}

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


# die Wallbox der Pruefung: je Rolle eine Entitaet der Probe in ihrer Domaene, das Geraet der Box, der Zugang (Werte, die sonst nirgends
# stehen: keiner davon darf in einer Darstellung, einem Formular, einem Protokoll oder der Diagnose auftauchen)
ROLLEN = {rolle: f"{dom}.probe_box_{rolle}" for rolle, dom in E.BOX_ROLLEN}
GUT = {E.BOX_GERAET: "probebox", **ROLLEN}
PFLICHT_SOLL = {E.BOX_GERAET, E.BOX_STATUS, E.BOX_LADEN, E.BOX_VERFUEGBAR, E.BOX_FREIGABE, E.BOX_TRANSAKTION, E.BOX_MERKMALE,
                E.BOX_EINHEIT, E.BOX_ZAEHLER, E.BOX_LEISTUNG}
MINIMAL = {k: v for k, v in GUT.items() if k in PFLICHT_SOLL}
ZUGANG = {E.BOX_ADRESSE: "box-im-keller.example:8443", E.BOX_BENUTZER: "kellerbenutzer", E.BOX_PASSWORT: " geheim.wort "}
OZ = dict(MIG.ZUGANG_DER_OPTIONEN)  # Schluessel des Zugangs in den Optionen (bis 1.3) -> im Teil Wallbox (ab 1.4)


def in_optionen(z):
    """Ein Zugang mit den Schluesseln des Teils, umgeschrieben auf die der Optionen (bis 1.3)."""
    return {o: z[t] for o, t in MIG.ZUGANG_DER_OPTIONEN if t in z}


ZUGANG_O = in_optionen(ZUGANG)
GEHEIM = ("box-im-keller", "8443", "kellerbenutzer", "geheim.wort")
BOXDATEN = {E.BOX_ART: E.BOX_OCPP, **GUT}  # so steht eine Wallbox ohne Zugang im Untereintrag
H0 = bestand.haushalt()


def mit_box(h, box):
    """Der Haushalt h mit dieser Wallbox (None: ohne), an der Stelle der bisherigen."""
    teile = [t for t in h.teile if t.art != E.WALLBOX]
    if box is not None:
        stelle = next((i for i, t in enumerate(h.teile) if t.art == E.WALLBOX), len(teile))
        teile.insert(stelle, box)
    return E.Haushalt(h.haupt, tuple(teile))


def box_teil(daten):
    return E.Teil(E.WALLBOX, E.BOX_KENNUNG, E.BOX_TITEL, dict(daten))


def eintrag(minor, box_daten=None, optionen=None, ohne_box=False, version=1, entry_id=None):
    """Ein Eintrag mit dem Haushalt des Bestands (ohne Geraete), der Wallbox mit box_daten (ohne Angabe BOXDATEN) und den Optionen."""
    h = mit_box(E.mit_geraeten(H0, ()), None if ohne_box else box_teil(BOXDATEN if box_daten is None else box_daten))
    e = A.Eintrag(entry_id=entry_id or f"DW_{version}_{minor}", options=copy.deepcopy(optionen or {}))
    e.version, e.minor_version = version, minor
    e.data = E.eintrag_daten(h)
    e.subentries = {u.subentry_id: u for u in (A.Untereintrag(data=dict(t.daten), subentry_type=t.art, title=t.titel, unique_id=t.kennung)
                                               for t in E.untereintraege(h))}
    return e


def box_von(e):
    return next((u for u in e.subentries.values() if u.subentry_type == E.WALLBOX), None)


def neuer_hass():
    ordner = tempfile.mkdtemp(prefix="foxhome_dialog_wallbox_")
    ORDNER.append(ordner)
    return A.Hass(ordner)


def geheim_in(*dinge) -> list:
    """Welche Werte des Zugangs in der Darstellung dieser Dinge stehen (leer: keiner)."""
    text = " ".join(repr(d) for d in dinge)
    return [g for g in GEHEIM if g in text]


# ---------------------------------------------------------------------------------------------------------------------
# DW01 bis DW05: das Modell
# ---------------------------------------------------------------------------------------------------------------------
box_bestand = H0.eins(E.WALLBOX)
check("DW01 der Zugang im Teil unter eigenen Schluesseln ohne Marke, in den Optionen (bis 1.3) unter den alten (const.ELLI_*), je Wert "
      "einer; die Schwaerzung der Diagnose kennt beide; Kennung "
      "und Titel wie die Wallbox des Bestands; die Rollen des Dialogs genau die der Box (Ziele und Gelesenes, jede einmal); Pflicht genau "
      "die zehn, die die Schatten mit box[...] lesen",
      E.BOX_ZUGANG == ("zugang_adresse", "zugang_benutzer", "zugang_passwort") and not any("elli" in k for k in E.BOX_ZUGANG)
      and MIG.ZUGANG_DER_OPTIONEN == ((C.ELLI_ADRESSE, E.BOX_ADRESSE), (C.ELLI_BENUTZER, E.BOX_BENUTZER), (C.ELLI_PASSWORT, E.BOX_PASSWORT))
      and set(D.ZUGANG) == set(E.BOX_ZUGANG) | set(OZ)
      and (E.BOX_KENNUNG, E.BOX_TITEL) == (box_bestand.kennung, box_bestand.titel) == ("wallbox", "FOXcar Box")
      and sorted(r for r, _ in E.BOX_ROLLEN) == sorted([r for r, _ in E._BOX_ZIELE] + list(E.BOX_GELESEN))
      and len({r for r, _ in E.BOX_ROLLEN}) == len(E.BOX_ROLLEN) and dict(E.BOX_ROLLEN)[E.BOX_FREIGABE] == "input_boolean"
      and E.BOX_PFLICHT == PFLICHT_SOLL and E.BOX_GERAET not in dict(E.BOX_ROLLEN),
      f"{E.BOX_ZUGANG} {MIG.ZUGANG_DER_OPTIONEN} {sorted(E.BOX_PFLICHT)} {E.BOX_ROLLEN}")

FAELLE = {
    "leer": ({}, {E.BOX_GERAET: "keine_kennung", **{r: "fehlt" for r in PFLICHT_SOLL - {E.BOX_GERAET}}}),
    "Geraet mit Punkt": ({**GUT, E.BOX_GERAET: "probe.box"}, {E.BOX_GERAET: "keine_kennung"}),
    "Geraet mit Leerzeichen": ({**GUT, E.BOX_GERAET: "probe box"}, {E.BOX_GERAET: "keine_kennung"}),
    "Geraet mit Komma": ({**GUT, E.BOX_GERAET: "probe,box"}, {E.BOX_GERAET: "keine_kennung"}),
    "Geraet keine Zeichenkette": ({**GUT, E.BOX_GERAET: 5}, {E.BOX_GERAET: "keine_kennung"}),
    "Geraet mit Rand": ({**GUT, E.BOX_GERAET: " probebox "}, {}),
    "Status ein Schalter": ({**GUT, E.BOX_STATUS: "switch.x"}, {E.BOX_STATUS: "keine_sensor"}),
    "Laden ein Sensor": ({**GUT, E.BOX_LADEN: "sensor.x"}, {E.BOX_LADEN: "keine_switch"}),
    "Freigabe ein Schalter": ({**GUT, E.BOX_FREIGABE: "switch.x"}, {E.BOX_FREIGABE: "keine_input_boolean"}),
    "SoC frei, aber ein Schalter": ({**GUT, E.BOX_SOC: "switch.x"}, {E.BOX_SOC: "keine_sensor"}),
    "Strom keine Zeichenkette": ({**GUT, E.BOX_STROM: 5}, {E.BOX_STROM: "keine_sensor"}),
    "Zaehler leer": ({**GUT, E.BOX_ZAEHLER: ""}, {E.BOX_ZAEHLER: "fehlt"}),
    "nur die Pflicht": (MINIMAL, {}),
    "Adresse mit Schema": ({**GUT, **ZUGANG, E.BOX_ADRESSE: "https://box"}, {E.BOX_ADRESSE: "keine_adresse"}),
    "Adresse mit Pfad": ({**GUT, **ZUGANG, E.BOX_ADRESSE: "box/api"}, {E.BOX_ADRESSE: "keine_adresse"}),
    "Adresse mit Leerzeichen": ({**GUT, **ZUGANG, E.BOX_ADRESSE: "box im keller"}, {E.BOX_ADRESSE: "keine_adresse"}),
    "Adresse mit Anmeldung": ({**GUT, **ZUGANG, E.BOX_ADRESSE: "ich@box"}, {E.BOX_ADRESSE: "keine_adresse"}),
    "Adresse mit Port und Rand": ({**GUT, **ZUGANG, E.BOX_ADRESSE: " 192.0.2.7:8443 "}, {}),  # riegel: erlaubt (Adresse aus dem Dokumentationsnetz)
    "Adresse ohne Passwort": ({**GUT, E.BOX_ADRESSE: "box"}, {E.BOX_PASSWORT: "passwort_fehlt"}),
    "Adresse, Passwort nur Leerzeichen": ({**GUT, E.BOX_ADRESSE: "box", E.BOX_PASSWORT: "   "}, {E.BOX_PASSWORT: "passwort_fehlt"}),
    "Passwort ohne Adresse": ({**GUT, E.BOX_PASSWORT: "pw"}, {}),
    "gut mit Zugang": ({**GUT, **ZUGANG}, {}),
}
falsch = {n: (E.wallbox_pruefen(ein), soll) for n, (ein, soll) in FAELLE.items()}
falsch = {n: v for n, v in falsch.items() if v[0] != v[1]}
alt_mit = box_teil({**BOXDATEN, **ZUGANG})
alt_ohne = box_teil(BOXDATEN)
mit_alt = (E.wallbox_pruefen({**GUT, E.BOX_ADRESSE: "box"}, alt_mit), E.wallbox_pruefen({**GUT, E.BOX_ADRESSE: "box"}, alt_ohne))
check("DW02 wallbox_pruefen: jede Fehlerart je Feld (Kennung des Geraets, Pflicht, Domaene auch der freien Rollen, Adresse nur Host oder "
      "IP mit Port, Passwort zur Adresse); das Geraet und die Adresse gelten ohne Rand; ohne Adresse zaehlt das Passwort nicht; beim Aendern "
      "reicht das gespeicherte Passwort",
      not falsch and mit_alt == ({}, {E.BOX_PASSWORT: "passwort_fehlt"}), f"{falsch} {mit_alt}")

t3 = E.wallbox_teil({**GUT, E.BOX_GERAET: " probebox ", E.BOX_STROM: "", E.BOX_ADRESSE: " box-im-keller.example:8443 ",
                     E.BOX_BENUTZER: " kellerbenutzer ", E.BOX_PASSWORT: " geheim.wort ", "fremd": 1, E.BOX_ART: "andere"})
soll3 = {E.BOX_ART: E.BOX_OCPP, **{k: v for k, v in GUT.items() if k != E.BOX_STROM}, E.BOX_ADRESSE: "box-im-keller.example:8443",
         E.BOX_BENUTZER: "kellerbenutzer", E.BOX_PASSWORT: " geheim.wort "}
alt3 = box_teil({**BOXDATEN, **ZUGANG, "zusatz": 7})
t3b = E.wallbox_teil({**MINIMAL, E.BOX_ADRESSE: "neu.example", E.BOX_BENUTZER: "", E.BOX_PASSWORT: ""}, alt3)
t3c = E.wallbox_teil({**GUT, E.BOX_ADRESSE: " ", E.BOX_BENUTZER: "ich", E.BOX_PASSWORT: "pw"}, alt3)
t3d = E.wallbox_teil({**GUT, **ZUGANG, E.BOX_PASSWORT: "neu.pw"}, alt3)
check("DW03 wallbox_teil: Kennung, Titel und Art fest (die Eingabe aendert die Art nicht), leere Rollen fallen weg, Fremdes aus der "
      "Eingabe nicht hinein; Adresse und Benutzer ohne Rand, das Passwort, wie es ist; beim Aendern bleibt, was der Dialog nicht kennt, "
      "eine Rolle ohne Eingabe faellt weg, ein leerer Benutzer faellt weg, ein leeres Passwort laesst das gespeicherte stehen, ein neues "
      "ersetzt es, eine leere Adresse nimmt den Zugang ganz",
      felder(t3) == (E.WALLBOX, "wallbox", "FOXcar Box", soll3)
      and dict(t3b.daten) == {E.BOX_ART: E.BOX_OCPP, **MINIMAL, "zusatz": 7, E.BOX_ADRESSE: "neu.example", E.BOX_PASSWORT: " geheim.wort "}
      and dict(t3c.daten) == {**BOXDATEN, "zusatz": 7}
      and t3d.daten[E.BOX_PASSWORT] == "neu.pw" and t3d.daten[E.BOX_BENUTZER] == "kellerbenutzer",
      f"{felder(t3)} {dict(t3b.daten)} {dict(t3c.daten)}")

h4 = mit_box(H0, alt3)
darstellungen = (repr(alt3), str(alt3), f"{alt3}", repr(h4), repr(h4.teile))
check("DW04 der Zugang nennt sich nie: die Darstellung eines Teils (repr, str, f-String) und eines Haushalts verdeckt seine Werte, zeigt "
      "aber, dass er eingetragen ist, und die Rollen wie bisher; ein Teil ohne Zugang zeigt nichts Verdecktes; box_zugang gibt genau den "
      "Zugang der Wallbox (ohne Wallbox nichts)",
      not geheim_in(*darstellungen) and all(E.VERDECKT in d and "probe_box_status" in d for d in darstellungen)
      and E.VERDECKT not in repr(alt_ohne) and E.box_zugang(h4) == ZUGANG and E.box_zugang(mit_box(H0, None)) == {}
      and E.box_zugang(mit_box(H0, alt_ohne)) == {} and alt3 == box_teil({**BOXDATEN, **ZUGANG, "zusatz": 7}),
      f"{geheim_in(*darstellungen)} {darstellungen[0][:300]}")

h5 = mit_box(H0, E.wallbox_teil(MINIMAL))
gelaufen5 = {m: versuche(s.stellen, h5)[1] for m, s in SCHATTEN.items()}
kat5, kat5_fehler = versuche(KAT.katalog, h5)
gegen5 = {}
for rolle in sorted(PFLICHT_SOLL):
    ohne = mit_box(H0, box_teil({k: v for k, v in E.wallbox_teil(MINIMAL).daten.items() if k != rolle}))
    gegen5[rolle] = [m for m, s in SCHATTEN.items() if isinstance(versuche(s.stellen, ohne)[1], KeyError)]
check("DW05 eine Wallbox aus genau den Pflichtfeldern traegt die fuenf Schatten und den Katalog (ohne Ausnahme); fehlt eine "
      "Pflichtrolle im Teil, faellt mindestens ein Schatten (KeyError): Pflicht ist, was gelesen wird, nicht mehr",
      all(f is None for f in gelaufen5.values()) and kat5_fehler is None and kat5
      and all(gegen5[r] for r in PFLICHT_SOLL), f"{gelaufen5} {kat5_fehler!r} {gegen5}")

# ---------------------------------------------------------------------------------------------------------------------
# DW06 bis DW08: Versionen und Migration
# ---------------------------------------------------------------------------------------------------------------------
versionen = {}
for v, m in ((1, 1), (1, 2), (1, 3), (1, 4), (1, 5), (2, 4), (1, None)):
    e = types.SimpleNamespace(version=v, minor_version=m)
    versionen[(v, m)] = (MIG.traegt_zugang(e), MIG.traegt_geraete(e))
ALT_ZUGANG = {E.BOX_ADRESSE: "andere.example", E.BOX_BENUTZER: "anderer", E.BOX_PASSWORT: "anderes"}
z13 = MIG.zugang(eintrag(3, box_daten={**BOXDATEN, **ALT_ZUGANG}, optionen={**ZUGANG_O, C.RUECKFALL_ZIEL: 75}))
z14 = MIG.zugang(eintrag(4, box_daten={**BOXDATEN, **ZUGANG}, optionen={**in_optionen(ALT_ZUGANG), C.RUECKFALL_ZIEL: 75}))
z14_ohne = MIG.zugang(eintrag(4, ohne_box=True, optionen=in_optionen(ALT_ZUGANG)))
check("DW06 traegt_zugang erst ab 1.4 (nur Hauptversion 1), traegt_geraete weiter ab 1.3; die Fassung schreibt 1.4; der Zugang bis 1.3 aus "
      "den Optionen (nur seine Schluessel; der Teil zaehlt nicht), ab 1.4 aus dem Teil Wallbox (die Optionen zaehlen nicht mehr), ohne "
      "Wallbox keiner; beide Male mit den Schluesseln der Optionen (die liest die Einrichtung)",
      versionen == {(1, 1): (False, False), (1, 2): (False, False), (1, 3): (False, True), (1, 4): (True, True), (1, 5): (True, True),
                    (2, 4): (False, False), (1, None): (False, False)}
      and MIG.NEBENVERSION_WALLBOX == 4 and MIG.NEBENVERSION >= 4 and MIG.NEBENVERSION_GERAETE == 3
      and not MIG.traegt_zugang(types.SimpleNamespace()) and not MIG.traegt_zugang(None)
      and z13 == ZUGANG_O and z14 == ZUGANG_O and z14_ohne == {}, f"{versionen} {z13} {z14} {z14_ohne}")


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


def ziehen(e, brich_bei=None):
    hass = neuer_hass()
    auf = Aufzeichnung(hass, brich_bei)
    befund, fehler = versuche(MIG.nach_1_4, hass, e)
    return befund, fehler, auf.reihe


OPT = {**ZUGANG_O, C.ELLI_ADRESSE: " box-im-keller.example:8443 ", C.ELLI_BENUTZER: " kellerbenutzer ", C.RUECKFALL_ZIEL: 75,
       "speicher": [{"name": "x"}]}
e7 = eintrag(3, box_daten={**BOXDATEN, "zusatz": 7}, optionen=OPT)
b7, f7, r7 = ziehen(e7)
check("DW07 nach_1_4 zieht den Zugang in den Untereintrag der Wallbox (Adresse und Benutzer ohne Rand, das Passwort, wie es ist), erst "
      "dorthin, dann aus den Optionen; die anderen Optionen und Daten bleiben; der Befund nennt nur Zahlen",
      f7 is None and b7 == {"gezogen": 3, "ohne_wallbox": 0} and r7 == ["untereintrag", "eintrag"]
      and dict(box_von(e7).data) == {**BOXDATEN, "zusatz": 7, **ZUGANG}
      and e7.options == {C.RUECKFALL_ZIEL: 75, "speicher": [{"name": "x"}]} and not geheim_in(b7), f"{b7} {f7!r} {r7} {e7.options}")
e7b = eintrag(3, ohne_box=True, optionen=OPT)
b7b, f7b, r7b = ziehen(e7b)
e7c = eintrag(3, optionen={C.RUECKFALL_ZIEL: 75})
b7c, f7c, r7c = ziehen(e7c)
e7d = eintrag(3, box_daten={**BOXDATEN, **ALT_ZUGANG}, optionen=OPT)
b7d, f7d, r7d = ziehen(e7d)
e7e = eintrag(3, optionen={C.ELLI_ADRESSE: "box", C.ELLI_BENUTZER: "  ", C.ELLI_PASSWORT: "", C.RUECKFALL_ZIEL: 75})
b7e, f7e, r7e = ziehen(e7e)
check("DW07 ohne Wallbox bleiben die Optionen samt Zugang (nichts geschrieben), ohne Zugang in den Optionen auch; ein Zugang im "
      "Untereintrag wird nicht ueberschrieben (die Optionen verlieren ihn trotzdem); leere Werte ziehen nicht mit",
      f7b is None and b7b == {"gezogen": 0, "ohne_wallbox": 1} and r7b == [] and e7b.options == OPT
      and f7c is None and b7c == {"gezogen": 0, "ohne_wallbox": 0} and r7c == [] and e7c.options == {C.RUECKFALL_ZIEL: 75}
      and f7d is None and b7d == {"gezogen": 0, "ohne_wallbox": 0} and r7d == ["eintrag"]
      and dict(box_von(e7d).data) == {**BOXDATEN, **ALT_ZUGANG} and e7d.options == {C.RUECKFALL_ZIEL: 75, "speicher": [{"name": "x"}]}
      and f7e is None and b7e == {"gezogen": 1, "ohne_wallbox": 0} and dict(box_von(e7e).data) == {**BOXDATEN, E.BOX_ADRESSE: "box"}
      and e7e.options == {C.RUECKFALL_ZIEL: 75},
      f"{b7b} {r7b} {b7c} {r7c} {b7d} {r7d} {b7e} {r7e} {e7e.options}")
e7f = eintrag(3, optionen=OPT)
b7f, f7f, r7f = ziehen(e7f, brich_bei="eintrag")
zweimal = (dict(box_von(e7f).data), dict(e7f.options))
b7g, f7g, r7g = ziehen(e7f)
check("DW07 bricht es zwischen Untereintrag und Optionen ab, steht der Zugang zweimal, nie keinmal; der naechste Lauf raeumt die Optionen "
      "und ueberschreibt nichts (wiederholbar)",
      isinstance(f7f, RuntimeError) and r7f == ["untereintrag", "eintrag"] and zweimal == ({**BOXDATEN, **ZUGANG}, OPT)
      and f7g is None and b7g == {"gezogen": 0, "ohne_wallbox": 0} and r7g == ["eintrag"]
      and dict(box_von(e7f).data) == {**BOXDATEN, **ZUGANG} and e7f.options == {C.RUECKFALL_ZIEL: 75, "speicher": [{"name": "x"}]},
      f"{f7f!r} {r7f} {b7g} {r7g}")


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


e8 = eintrag(3, optionen=OPT)
ok8, f8, p8 = migrieren(e8)
e8b = eintrag(2, optionen=OPT)
ok8b, f8b, p8b = migrieren(e8b)
check("DW08 async_migrate_entry 1.3 -> 1.4 (seit dem fuenften Teil weiter bis 1.5): der Zugang steht danach im Teil, nicht mehr in den "
      "Optionen; ein Eintrag 1.2 geht gleich bis zur Version der Fassung (ohne FOXdevs Liste bleiben die Untereintraege); das Protokoll "
      "nennt keinen Wert des Zugangs",
      ok8 is True and f8 is None and e8.minor_version == MIG.NEBENVERSION >= 4 and dict(box_von(e8).data) == {**BOXDATEN, **ZUGANG}
      and set(OZ).isdisjoint(e8.options) and ok8b is True and f8b is None and e8b.minor_version == MIG.NEBENVERSION
      and dict(box_von(e8b).data) == {**BOXDATEN, **ZUGANG} and not geheim_in([s.getMessage() for s in p8 + p8b]),
      f"{ok8} {f8!r} {e8.minor_version} {ok8b} {f8b!r} {e8b.minor_version} {[s.getMessage() for s in p8 + p8b]}")
echt_1_4 = MIG.nach_1_4


def nach_1_4_wirft(hass, entry):
    raise RuntimeError(f"Probe: {entry.options.get(C.ELLI_PASSWORT)} {entry.options.get(C.ELLI_ADRESSE)}")


MIG.nach_1_4 = nach_1_4_wirft
try:
    e8c = eintrag(3, optionen=OPT)
    ok8c, f8c, p8c = migrieren(e8c)
finally:
    MIG.nach_1_4 = echt_1_4
fehler8c = [s for s in p8c if s.levelno >= logging.ERROR]
check("DW08 scheitert die Migration auf 1.4, bleibt der Eintrag 1.3 und laedt (der Zugang in den Optionen wie bisher); das Protokoll "
      "sagt es ohne die Ausnahme (sie koennte den Zugang nennen): kein Wert, keine exc_info",
      ok8c is True and f8c is None and e8c.minor_version == 3 and e8c.options == OPT and len(fehler8c) == 1
      and "1.4" in fehler8c[0].getMessage() and not any(s.exc_info for s in p8c)
      and not geheim_in([s.getMessage() for s in p8c]), f"{ok8c} {f8c!r} {[(s.levelname, s.getMessage(), bool(s.exc_info)) for s in p8c]}")

# ---------------------------------------------------------------------------------------------------------------------
# DW09 bis DW12: die Dialoge und ihre Texte
# ---------------------------------------------------------------------------------------------------------------------


def dialog(entry, source="user", subentry_id=None):
    f = CF.WallboxDialog()
    f.eintrag, f.source, f.subentry_id = entry, source, subentry_id
    return f


def schema(form):
    return (form.get("data_schema") or {}).get("schema") or {}


def vorschlag(form):
    return (form.get("data_schema") or {}).get("vorschlag")


def konfig(s, feld, wert):
    """Ein Wert der Konfiguration einer Auswahl im Schema (None, wenn es ihn nicht gibt: eine Mutation soll fallen, nicht abstuerzen)."""
    return getattr(getattr(s.get(feld), "konfig", None), wert, None)


FELDER = [E.BOX_GERAET] + [r for r, _ in E.BOX_ROLLEN] + list(E.BOX_ZUGANG)
e9 = eintrag(4, ohne_box=True)
leer9, _ = versuche(asyncio.run, dialog(e9).async_step_user())
s9 = schema(leer9 or {})
check("DW09 anlegen, leeres Formular: Schritt user mit dem Geraet, den Rollen in der Reihenfolge von BOX_ROLLEN und dem Zugang; jede Rolle "
      "eine Entitaet ihrer Domaene, das Geraet, die Adresse und der Benutzer Text, das Passwort verdeckt; ohne Fehler und Vorschlag",
      (leer9 or {}).get("type") == "form" and leer9.get("step_id") == "user" and list(s9) == FELDER
      and all(konfig(s9, r, "domain") == dom and type(s9[r]).__name__ == "EntitySelector" for r, dom in E.BOX_ROLLEN)
      and all(type(s9[k]).__name__ == "TextSelector" and konfig(s9, k, "type") is None
              for k in (E.BOX_GERAET, E.BOX_ADRESSE, E.BOX_BENUTZER))
      and konfig(s9, E.BOX_PASSWORT, "type") == "password" and not leer9.get("errors") and vorschlag(leer9) == {},
      str(leer9)[:800])
ein9 = {**GUT, **ZUGANG, E.BOX_STATUS: "switch.x", E.BOX_ADRESSE: "https://box"}
falsch9, _ = versuche(asyncio.run, dialog(e9).async_step_user(dict(ein9)))
gut9, _ = versuche(asyncio.run, dialog(e9).async_step_user({**GUT, **ZUGANG, E.BOX_SOC: ""}))
check("DW09 anlegen: eine falsche Eingabe zeigt das Formular mit den Fehlern je Feld und der Eingabe als Vorschlag, aber nie dem Passwort; "
      "eine gute legt den Untereintrag an: Titel FOXcar Box, Kennung wallbox, die Daten aus wallbox_teil",
      (falsch9 or {}).get("type") == "form" and falsch9.get("errors") == {E.BOX_STATUS: "keine_sensor", E.BOX_ADRESSE: "keine_adresse"}
      and vorschlag(falsch9) == {k: v for k, v in ein9.items() if k != E.BOX_PASSWORT} and "geheim.wort" not in repr(falsch9)
      and gut9 == {"type": "create_entry", "title": "FOXcar Box", "unique_id": "wallbox",
                   "data": dict(E.wallbox_teil({**GUT, **ZUGANG, E.BOX_SOC: ""}).daten)}
      and E.BOX_SOC not in gut9["data"] and gut9["data"][E.BOX_PASSWORT] == " geheim.wort ", f"{falsch9} {gut9}")
ab9, _ = versuche(asyncio.run, dialog(eintrag(3, ohne_box=True)).async_step_user({**GUT, **ZUGANG}))
schon9, _ = versuche(asyncio.run, dialog(eintrag(4)).async_step_user({**GUT, **ZUGANG}))
check("DW09 anlegen mit einem Eintrag 1.3 (die Migration auf 1.4 ging schief): Abbruch nicht_bereit; gibt es schon eine Wallbox: Abbruch "
      "schon_da (es gibt hoechstens eine); nichts angelegt",
      ab9 == {"type": "abort", "reason": "nicht_bereit"} and schon9 == {"type": "abort", "reason": "schon_da"}, f"{ab9} {schon9}")

e10 = eintrag(4, box_daten={**BOXDATEN, **ZUGANG, "zusatz": 7})
sid10 = box_von(e10).subentry_id
f10 = dialog(e10, "reconfigure", sid10)
leer10, _ = versuche(asyncio.run, f10.async_step_reconfigure())
e10b = eintrag(4)
leer10b, _ = versuche(asyncio.run, dialog(e10b, "reconfigure", box_von(e10b).subentry_id).async_step_reconfigure())
check("DW10 aendern, Formular: Schritt reconfigure mit denselben Feldern, vorgeschlagen das Gespeicherte ohne Passwort und Art; der "
      "Platzhalter passwort sagt nur, ob eins gespeichert ist (nie das Passwort)",
      (leer10 or {}).get("type") == "form" and leer10.get("step_id") == "reconfigure" and list(schema(leer10)) == FELDER
      and vorschlag(leer10) == {**GUT, **{k: v for k, v in ZUGANG.items() if k != E.BOX_PASSWORT}, "zusatz": 7}
      and leer10.get("description_placeholders") == {"passwort": CF.GESPEICHERT} and "geheim.wort" not in repr(leer10)
      and (leer10b or {}).get("description_placeholders") == {"passwort": CF.NICHT_GESPEICHERT}
      and CF.GESPEICHERT.strip() and CF.NICHT_GESPEICHERT.strip() and CF.GESPEICHERT != CF.NICHT_GESPEICHERT,
      f"{leer10} {leer10b}")


def aendern(eingabe, daten=None):
    e = eintrag(4, box_daten={**BOXDATEN, **ZUGANG, "zusatz": 7} if daten is None else daten)
    f = dialog(e, "reconfigure", box_von(e).subentry_id)
    erg, fehler = versuche(asyncio.run, f.async_step_reconfigure(dict(eingabe)))
    return erg, fehler, getattr(f, "geaendert", None)


a10, fa10, g10 = aendern({**GUT, E.BOX_ADRESSE: "box-im-keller.example:8443", E.BOX_BENUTZER: "kellerbenutzer", E.BOX_PASSWORT: "",
                          E.BOX_SOC: ""})
b10, fb10, gb10 = aendern({**GUT, **ZUGANG, E.BOX_PASSWORT: "neu.pw"})
c10, fc10, gc10 = aendern({**GUT, E.BOX_ADRESSE: "", E.BOX_BENUTZER: "kellerbenutzer", E.BOX_PASSWORT: ""})
check("DW10 aendern: ein leeres Passwort laesst das gespeicherte stehen, ein neues ersetzt es, eine leere Adresse nimmt den Zugang ganz; "
      "eine Rolle ohne Eingabe faellt weg, was der Dialog nicht kennt, bleibt; Titel FOXcar Box",
      a10 == b10 == c10 == {"type": "abort", "reason": "reconfigure_successful"}
      and (g10 or {}).get("title") == "FOXcar Box" and g10.get("data") == {**{k: v for k, v in BOXDATEN.items() if k != E.BOX_SOC},
                                                                          "zusatz": 7, **ZUGANG}
      and (gb10 or {}).get("data", {}).get(E.BOX_PASSWORT) == "neu.pw"
      and (gc10 or {}).get("data") == {**BOXDATEN, "zusatz": 7}, f"{g10} {gb10} {gc10}")
ein10 = {**GUT, **ZUGANG, E.BOX_PASSWORT: "neu.pw", E.BOX_ADRESSE: "https://box", E.BOX_LADEN: ""}
d10, fd10, gd10 = aendern(ein10)
ohne_pw10, _, _ = aendern({**GUT, E.BOX_ADRESSE: "box"}, daten=dict(BOXDATEN))
e10c = eintrag(3, box_daten={**BOXDATEN, **ZUGANG})
ab10, _ = versuche(asyncio.run, dialog(e10c, "reconfigure", box_von(e10c).subentry_id).async_step_reconfigure())
check("DW10 aendern: eine falsche Eingabe zeigt das Formular mit den Fehlern und der Eingabe als Vorschlag ohne das neue Passwort, "
      "geaendert wird nichts; eine Adresse ohne gespeichertes und ohne neues Passwort ist ein Fehler; ein Eintrag 1.3 bricht ab",
      (d10 or {}).get("type") == "form" and d10.get("errors") == {E.BOX_ADRESSE: "keine_adresse", E.BOX_LADEN: "fehlt"}
      and vorschlag(d10) == {k: v for k, v in ein10.items() if k != E.BOX_PASSWORT} and gd10 is None
      and "neu.pw" not in repr(d10) and "geheim.wort" not in repr(d10)
      and (ohne_pw10 or {}).get("errors") == {E.BOX_PASSWORT: "passwort_fehlt"}
      and ab10 == {"type": "abort", "reason": "nicht_bereit"}, f"{d10} {ohne_pw10} {ab10}")

typen11 = CF.FoxhomeConfigFlow.async_get_supported_subentry_types(eintrag(4))
typen11_13 = CF.FoxhomeConfigFlow.async_get_supported_subentry_types(eintrag(3))


def optionen_form(entry, eingabe=None):
    flow = CF.FoxhomeOptionsFlow()
    flow.config_entry = entry
    return versuche(asyncio.run, flow.async_step_init(eingabe))


o14, _ = optionen_form(eintrag(4, optionen={C.RUECKFALL_ZIEL: 75}))
o13, _ = optionen_form(eintrag(3, optionen={**ZUGANG_O, C.RUECKFALL_ZIEL: 75}))
s14, _ = optionen_form(eintrag(4, optionen={C.RUECKFALL_ZIEL: 75, C.ELLI_ADRESSE: "alt"}),
                       {C.RUECKFALL_ZIEL: 70, **ZUGANG_O})
s13, _ = optionen_form(eintrag(3, optionen={**ZUGANG_O, C.RUECKFALL_ZIEL: 75}), {C.RUECKFALL_ZIEL: 70, C.ELLI_PASSWORT: ""})
felder14, felder13 = list((o14 or {}).get("data_schema") or {}), list((o13 or {}).get("data_schema") or {})
check("DW11 der Einrichtungsdialog schreibt die Version der Migration (ab 1.4) und bietet die Arten geraet und wallbox mit ihren Dialogen, "
      "auch fuer einen Eintrag 1.3 (HA merkt sich die Arten beim Laden); der Optionsdialog ab 1.4 ohne die Felder des Zugangs und speichert "
      "keinen (auch keinen alten), bis 1.3 mit ihnen wie bisher (ein leeres Passwort laesst das gespeicherte)",
      CF.FoxhomeConfigFlow.VERSION == MIG.VERSION == 1 and CF.FoxhomeConfigFlow.MINOR_VERSION == MIG.NEBENVERSION >= 4
      and {k: typen11.get(k) for k in (E.GERAET, E.WALLBOX)} == {E.GERAET: CF.GeraetDialog, E.WALLBOX: CF.WallboxDialog}
      and typen11_13 == typen11
      and set(OZ).isdisjoint(felder14) and set(OZ) <= set(felder13) and C.RUECKFALL_ZIEL in felder14
      and (s14 or {}).get("type") == "create_entry" and set(OZ).isdisjoint(s14.get("data") or {C.ELLI_ADRESSE: 1})
      and (s14.get("data") or {}).get(C.RUECKFALL_ZIEL) == 70
      and (s13 or {}).get("data", {}).get(C.ELLI_PASSWORT) == " geheim.wort "
      and (s13 or {}).get("data", {}).get(C.ELLI_ADRESSE) == ZUGANG[E.BOX_ADRESSE],
      f"{typen11} {felder14} {felder13} {s14} {geheim_in(s13)}")

UEBERSETZUNGEN = os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations")  # FOXHOME_DIR: die Kopie der Mutationsprobe
FEHLERARTEN = {"keine_kennung", "fehlt", "keine_adresse", "passwort_fehlt"} | {f"keine_{dom}" for _, dom in E.BOX_ROLLEN}
texte_falsch = {}
for sprache in ("de", "en"):
    with open(os.path.join(UEBERSETZUNGEN, f"{sprache}.json"), encoding="utf-8") as datei:
        w = json.load(datei).get("config_subentries", {}).get("wallbox", {})
    schritte = w.get("step") or {}
    probleme = []
    for schritt in ("user", "reconfigure"):
        st = schritte.get(schritt) or {}
        if list(st.get("data") or {}) != FELDER or list(st.get("data_description") or {}) != FELDER:
            probleme.append(f"{schritt}: Felder")
        if not all(isinstance(x, str) and x.strip() for x in [st.get("title"), st.get("description")]
                   + list((st.get("data") or {}).values()) + list((st.get("data_description") or {}).values())):
            probleme.append(f"{schritt}: leer")
    if "{passwort}" not in str((schritte.get("reconfigure") or {}).get("description")) \
            or "{" in str((schritte.get("user") or {}).get("description")):
        probleme.append("Platzhalter")
    if set(w.get("error") or {}) != FEHLERARTEN or set(w.get("abort") or {}) != {"nicht_bereit", "schon_da", "reconfigure_successful",
                                                                                   "already_configured"}:
        probleme.append(f"Fehler/Abbruch {sorted(w.get('error') or {})} {sorted(w.get('abort') or {})}")
    if not (isinstance(w.get("entry_type"), str) and w["entry_type"].strip()) or set(w.get("initiate_flow") or {}) != {"user", "reconfigure"}:
        probleme.append("Art/Start")
    if probleme:
        texte_falsch[sprache] = probleme
check("DW12 Texte deutsch und englisch (config_subentries.wallbox): beide Schritte mit genau den Feldern und Hilfen in der Reihenfolge "
      "des Formulars, nichts leer; jede Fehlerart, die wallbox_pruefen geben kann, und jeder Abbruch; der Platzhalter {passwort} nur beim "
      "Aendern; Name der Art und die Knoepfe Hinzufuegen und Aendern",
      not texte_falsch, str(texte_falsch))

# ---------------------------------------------------------------------------------------------------------------------
# DW13, DW14: Diagnose und Einrichtung
# ---------------------------------------------------------------------------------------------------------------------
e13 = eintrag(4, box_daten={**BOXDATEN, **ZUGANG}, optionen={C.RUECKFALL_ZIEL: 75}, entry_id="01KEINEIDINDERDIAGNOSE14")  # riegel: erlaubt (erfundene Kennung)
d13, fehler13 = versuche(D.diagnose, e13)
roh13 = json.dumps(d13, ensure_ascii=False) if d13 is not None else ""
box13 = [t for t in ((d13 or {}).get("eintrag") or {}).get("teile") or [] if t.get("art") == E.WALLBOX]
check("DW13 die Diagnose eines Eintrags 1.4 schwaerzt den Zugang im Teil Wallbox nach dem Schluessel (ganz), keiner seiner Werte und kein "
      "Teil davon steht darin; die Rollen wie bisher bis auf die Domaene",
      fehler13 is None and len(box13) == 1 and all(box13[0]["daten"].get(k) == D.GESCHWAERZT for k in ZUGANG)
      and not any(g in roh13 for g in GEHEIM) and box13[0]["daten"].get(E.BOX_STATUS) == f"sensor.{D.GESCHWAERZT}"
      and (d13 or {}).get("eintrag", {}).get("version") == "1.4", f"{fehler13!r} {roh13[:600]}")


def einrichten(entry):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.SPEICHER, A.AUSSTEHEND):
        liste.clear()
    EINTRAEGE.append(entry.entry_id)
    ok, fehler = versuche(asyncio.run, paket.async_setup_entry(neuer_hass(), entry))
    return ok, fehler, getattr(entry, "runtime_data", None)


def schnittstelle(system):
    el = getattr(getattr(system, "ausfuehrer", None), "elli", None)
    return None if el is None else (type(el).__name__, el._adresse, el._benutzer, el._passwort)


ok14, f14, sys14 = einrichten(eintrag(4, box_daten={**BOXDATEN, **ZUGANG}, entry_id="DW14_14"))
ok14b, f14b, sys14b = einrichten(eintrag(4, optionen=ZUGANG_O, entry_id="DW14_14_ohne"))
ok14c, f14c, sys14c = einrichten(eintrag(3, optionen=ZUGANG_O, entry_id="DW14_13"))
ok14d, f14d, sys14d = einrichten(eintrag(4, box_daten={**BOXDATEN, E.BOX_ADRESSE: "box", E.BOX_PASSWORT: "pw"}, entry_id="DW14_14_std"))
check("DW14 die Einrichtung: ab 1.4 die Schnittstelle der Box mit dem Zugang aus dem Teil Wallbox (Passwort, wie es ist) und die "
      "Zugangsprobe; ein Zugang nur in den Optionen zaehlt ab 1.4 nicht mehr (keine Schnittstelle, keine Probe); bis 1.3 wie bisher aus den "
      "Optionen; ohne Benutzer gilt der der Box",
      ok14 is True and f14 is None and schnittstelle(sys14) == ("ElliSchnittstelle", "box-im-keller.example:8443", "kellerbenutzer",
                                                              " geheim.wort ")
      and getattr(sys14, "zugang_pruefen", None) is not None
      and ok14b is True and f14b is None and schnittstelle(sys14b) is None and getattr(sys14b, "zugang_pruefen", None) is None
      and ok14c is True and f14c is None and schnittstelle(sys14c) == schnittstelle(sys14)
      and ok14d is True and schnittstelle(sys14d) == ("ElliSchnittstelle", "box", C.ELLI_BENUTZER_STANDARD, "pw"),
      f"{ok14} {f14!r} {schnittstelle(sys14) is not None} {ok14b} {f14b!r} {schnittstelle(sys14b) is not None} {ok14c} {f14c!r} "
      f"{schnittstelle(sys14c) is not None} {ok14d} {schnittstelle(sys14d) is not None}")

for eid in EINTRAEGE:
    TE.zentrale_vergessen(eid)
for ordner in ORDNER:
    shutil.rmtree(ordner, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
