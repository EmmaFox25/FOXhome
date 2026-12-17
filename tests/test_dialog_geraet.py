"""Pruefungen fuer Stufe 4d der Gliederung, zweiten Teil (11.12.2026): die Geraete stehen in der Einrichtung (Dialog "Geraet", 1.3).

Bis dahin fuehrte FOXdev seine Geraeteliste selbst (Dienst set_foxplugs), und die Untereintraege der Geraete folgten ihr (4c). Seit 4d,
zweitem Teil, ist es umgekehrt: der Betreiber legt ein Geraet in HA bei FOXhome an ("Geraet hinzufuegen"), aendert es dort (Name,
Klasse, Leistungsmesser, seit Stufe 4e auch die Dose) oder entfernt es (HAs eigenes Loeschen eines Untereintrags). FOXdevs Liste folgt der
Einrichtung, set_foxplugs nimmt keine Liste mehr an. Die Migration 1.2 -> 1.3 gleicht die Untereintraege ein letztes Mal mit FOXdevs
gespeicherter Liste ab, auch im Weglassen. Was nur HA selbst zeigen kann (der Untereintrags-Dialog mit HAs Flow-Manager, das Neuladen,
das Entfernen samt Geraet und Entitaeten, die Migration mit HAs Speicher), prueft werkzeuge/geraete_dialog_ha.py in HA.

  DG01  geraet_pruefen: jede Fehlerart je Feld; der Name gilt ohne Rand und ohne Gross-/Kleinschreibung; nur Geraete zaehlen; eine
        gute Eingabe gibt keinen Fehler
  DG02  geraet_teil: Kennung aus der Dose, Titel ohne Rand, genau die drei Daten
  DG03  liste_aus_geraeten: Reihenfolge der Einrichtung, was FOXdev je Geraet sonst fuehrt, bleibt, dazu der Schluessel (device_key);
        ohne Geraet faellt ein Eintrag weg; doppelte oder fehlende Dose, andere Teile und eine unlesbare Liste
  DG04  Versionen: traegt_geraete erst ab 1.3 (Hauptversion 1), ist_1_2 auch bei 1.3; geraete_der_einrichtung nur die Geraete
  DG05  nach_1_3: dazu, aendern, entfernen (nur Geraete, die die Liste nicht nennt); ohne gespeicherte Liste bleibt alles
  DG06  der Dialog anlegen: das Formular (Felder in dieser Reihenfolge, die Klassen als Auswahl mit Uebersetzung, die Domaenen), Fehler
        mit der Eingabe als Vorschlag, das Anlegen mit Titel, Daten und Kennung; ein Eintrag 1.2 bricht mit nicht_bereit ab
  DG07  der Dialog aendern: das Formular mit Dose (seit Stufe 4e), vorgeschlagen das Gespeicherte, ohne Platzhalter; der Name eines
        anderen Geraets ist ein Fehler, der eigene nicht; das Aendern behaelt fremde Daten; 1.2 bricht ab
  DG08  der Einrichtungsdialog: Version 1.3, die Art "geraet" mit dem Dialog (unabhaengig vom Eintrag)
  DG09  Texte deutsch und englisch: die Schritte mit genau den Feldern und Hilfen, jeder Fehler, der Abbruch, kein Platzhalter, die
        Klassen der Auswahl
  DG10  die Einrichtung mit einem Eintrag 1.3: FOXdevs Liste folgt den Untereintraegen (Reihenfolge, was je Dose sonst gespeichert ist,
        bleibt, ein Geraet ohne Untereintrag faellt weg), die Freigaben gelten genau diesen Dosen; ein FOXdev, der nicht bereit ist,
        laesst seine Liste; set_foxplugs weist eine Liste ab und nimmt andere Optionen an. Mit einem Eintrag 1.2 bleibt es wie bisher.
  DG11  die Migration in async_migrate_entry: 1.2 -> 1.3 mit FOXdevs gespeicherter Liste; unlesbarer Speicher: bleibt 1.2; 1.3 bleibt;
        Hauptversion 2 nicht

Seit Stufe 4e, drittem Teil (16.12.2026, Ablage je Geraet), ordnet FOXdev seine Ablage nach dem festen Schluessel des Geraets (in der
Kennung seines Teils; bei jedem bisherigen Geraet die Dose, an der es angelegt wurde), und die Dose laesst sich im Dialog aendern:

  DG12  geraet_schluessel aus der Kennung (ohne sie die Dose), geraet_schluessel_neu (die Dose, sonst geraet_<n>), listen_schluessel
        liest den Schluessel eines Eintrags der Liste wie der Kern (_parse_foxplugs_devices und device_key_for)
  DG13  der Kern: der Parser traegt device_key (auch im liegengelassenen Geraet), device_key_for nimmt ihn, geschaltet wird die Dose;
        die Zeilen eines umgezogenen Geraets sind keine Waisen
  DG14  liste_aus_geraeten nach einem Umzug: was FOXdev je Geraet fuehrt, bleibt, die Dose ist neu; ein neues Geraet an der frei
        gewordenen Dose faengt leer an; ein zweiter Lauf aendert nichts (genau einmal); ein Schluessel zweimal zaehlt einmal; die Liste
        gibt dieselben Teile zurueck
  DG15  die Freigaben eines umgezogenen Geraets: geschaltet wird die neue Dose, die Meldung und der Befehlsdienst nennen den Schluessel
  DG16  teile und migration nach einem Umzug: der Untereintrag zum Schluessel (nicht zur Dose von heute); das Umhaengen sucht das alte
        Geraet unter dem Schluessel
  DG17  der Dialog: eine andere Dose beim Aendern (vergeben ist ein Fehler am Feld; die Kennung bleibt), ein neues Geraet an einer Dose,
        von der ein anderes wegzog (Kennung geraet_geraet_1, kein already_configured)
  DG18  die Einrichtung mit einem umgezogenen Geraet: FOXdevs Liste (was je Geraet gespeichert ist, bleibt, die Dose ist neu, der
        Schluessel steht dabei), die Freigaben, die Zyklusdauer mit unique_id und entity_id von vorher, die Dose zum Schluessel fuer die
        Meldungen; ein zweiter Abgleich aendert nichts, ein weiterer Umzug ist eine Aenderung (nicht weg und dazu)
  DG19  die Dienste schreiben ins Geraet mit dem Schluessel, nicht in das mit der Dose (Zyklusdauer, Feld, Voreinstellungen)

    /opt/homebrew/bin/python3.14 -I -B tests/test_dialog_geraet.py
"""

from __future__ import annotations

import asyncio
import importlib
import json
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
KG = importlib.import_module("custom_components.foxhome.kern.geraete")
MIG = importlib.import_module("custom_components.foxhome.migration")
CF = importlib.import_module("custom_components.foxhome.config_flow")
GE = importlib.import_module("custom_components.foxhome.geraete_eigen")
GD = importlib.import_module("custom_components.foxhome.geraete_dienste")
TE = importlib.import_module("custom_components.foxhome.teile")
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


def teil(dose, name, klasse="washer"):
    return E.Teil(E.GERAET, E.geraet_kennung(dose), name, {E.GERAET_DOSE: dose, E.GERAET_LEISTUNG: dose.replace("switch.", "sensor.")
                                                         + "_leistung", E.GERAET_KLASSE: klasse})


def felder(t):
    return (t.art, t.kennung, t.titel, dict(t.daten))


def eintrag(minor, teile=(), version=1, entry_id=None):
    e = A.Eintrag(entry_id=entry_id or f"DG_{version}_{minor}")
    e.version, e.minor_version = version, minor
    e.subentries = {u.subentry_id: u for u in (A.Untereintrag(data=dict(t.daten), subentry_type=t.art, title=t.titel,
                                                              unique_id=t.kennung) for t in teile)}
    return e


KLASSEN = [*KG.KLASSEN, "heat_pump"]  # die drei, die FOXdev plant, seit 0.21.0 dazu das Ueberschussgeraet (tests/test_ueberschuss.py)
A_, B_, C_ = "switch.dose_a", "switch.dose_b", "switch.dose_c"
GUT = {E.GERAET_NAME: " Spülmaschine ", E.GERAET_KLASSE: "dishwasher", E.GERAET_DOSE: C_, E.GERAET_LEISTUNG: "sensor.dose_c_leistung"}
ANDERE = [teil(A_, "Waschmaschine"), teil(B_, "Trockner", "dryer"), E.Teil(E.AUTO, "auto", "Spülmaschine", {E.GERAET_DOSE: C_})]

# ---------------------------------------------------------------------------------------------------------------------
# DG01 bis DG03: das Modell
# ---------------------------------------------------------------------------------------------------------------------
FAELLE = {
    "leer": ({}, {"name": "name_fehlt", "dose": "keine_dose", "leistung": "keine_leistung", "klasse": "keine_klasse"}),
    "Name nur Leerzeichen": ({**GUT, "name": "   "}, {"name": "name_fehlt"}),
    "Name keine Zeichenkette": ({**GUT, "name": 5}, {"name": "name_fehlt"}),
    "Name vergeben (Rand, Gross- und Kleinschreibung)": ({**GUT, "name": " waschMASCHINE "}, {"name": "name_vergeben"}),
    "Dose vergeben": ({**GUT, "dose": B_}, {"dose": "dose_vergeben"}),
    "Dose kein Schalter": ({**GUT, "dose": "sensor.dose_c"}, {"dose": "keine_dose"}),
    "Dose ohne Domaene": ({**GUT, "dose": "dose_c"}, {"dose": "keine_dose"}),
    "Leistung kein Sensor": ({**GUT, "leistung": C_}, {"leistung": "keine_leistung"}),
    "Leistung leer": ({**GUT, "leistung": ""}, {"leistung": "keine_leistung"}),
    "Klasse fremd": ({**GUT, "klasse": "charger"}, {"klasse": "keine_klasse"}),
    "Klasse fehlt": ({k: v for k, v in GUT.items() if k != "klasse"}, {"klasse": "keine_klasse"}),
}
falsch = {n: (E.geraet_pruefen(ein, ANDERE, KLASSEN), soll) for n, (ein, soll) in FAELLE.items()}
falsch = {n: v for n, v in falsch.items() if v[0] != v[1]}
check("DG01 geraet_pruefen: je Fall genau die Fehler seiner Felder (leer alle vier; Name, Dose, Leistung und Klasse je Art); eine gute "
      "Eingabe keinen, auch wenn ein anderer Teil (das Auto) den Namen oder die Dose traegt",
      not falsch and E.geraet_pruefen(GUT, ANDERE, KLASSEN) == {} and E.geraet_pruefen(GUT, [], KLASSEN) == {}
      and E.geraet_pruefen({**GUT, "name": "Trockner 2"}, ANDERE, KLASSEN) == {}
      and E.geraet_pruefen(GUT, ANDERE, ["washer"]) == {"klasse": "keine_klasse"}, falsch)

t = E.geraet_teil({**GUT, "fremd": 1})
check("DG02 geraet_teil: Kennung geraet_ und die Dose, Titel ohne Rand, Daten genau Dose, Leistungsmesser und Klasse",
      felder(t) == (E.GERAET, "geraet_" + C_, "Spülmaschine", {E.GERAET_DOSE: C_, E.GERAET_LEISTUNG: "sensor.dose_c_leistung",
                                                                 E.GERAET_KLASSE: "dishwasher"})
      and E.geraet_kennung(C_) == "geraet_" + C_ and E.geraet_teil(GUT).kennung == E.geraete_aus_liste(
          [{"name": "x", "switch_entity_id": C_}])[0].kennung, felder(t))

LISTE = [
    {"name": "Alt A", "switch_entity_id": A_, "power_entity_id": "sensor.alt_a", "profile": "dryer", "manual_duration_slots_override": 8,
     "nur_jetzt": True, "voreinstellungen": {"anlauf_minuten": 20.0}},
    {"name": "Ohne Geraet", "switch_entity_id": "switch.dose_x", "power_entity_id": "sensor.x", "profile": "washer"},
    {"name": "Alt B", "switch_entity_id": B_, "power_entity_id": "sensor.dose_b_leistung", "profile": "dryer"},
    "kein Eintrag", {"name": "ohne Dose"},
]
GERAETE = [teil(B_, "Trockner", "dryer"), teil(A_, "Waschmaschine"), teil(C_, "Neu", "dishwasher"), teil(A_, "Doppelt"),
           E.Teil(E.GERAET, "geraet_", "Ohne Dose", {}), E.Teil(E.AUTO, "auto", "Auto", {E.GERAET_DOSE: "switch.dose_z"})]
ERWARTET = [  # seit Stufe 4e mit dem Schluessel des Geraets (device_key; hier die Dose, an der es angelegt wurde)
    {"name": "Trockner", "switch_entity_id": B_, "power_entity_id": "sensor.dose_b_leistung", "profile": "dryer", "device_key": B_},
    {"name": "Waschmaschine", "switch_entity_id": A_, "power_entity_id": "sensor.dose_a_leistung", "profile": "washer",
     "manual_duration_slots_override": 8, "nur_jetzt": True, "voreinstellungen": {"anlauf_minuten": 20.0}, "device_key": A_},
    {"name": "Neu", "switch_entity_id": C_, "power_entity_id": "sensor.dose_c_leistung", "profile": "dishwasher", "device_key": C_},
]
vorher = json.dumps(LISTE)
neu = E.liste_aus_geraeten(GERAETE, LISTE)
check("DG03 liste_aus_geraeten: die Geraete in der Reihenfolge der Einrichtung mit Name, Dose, Leistungsmesser und Klasse aus dem Teil "
      "und ihrem Schluessel, was FOXdev je Geraet sonst fuehrt, bleibt; ohne Geraet faellt ein Eintrag weg; eine Dose zweimal, ein Geraet "
      "ohne Dose und andere Teile zaehlen nicht; die bisherige Liste bleibt unberuehrt; ohne lesbare Liste nur die Teile",
      neu == ERWARTET and json.dumps(LISTE) == vorher and E.liste_aus_geraeten(GERAETE[:1], None) == ERWARTET[:1]
      and E.liste_aus_geraeten(GERAETE[:1], "[]") == ERWARTET[:1] and E.liste_aus_geraeten(GERAETE[:1], {"a": 1}) == ERWARTET[:1]
      and E.liste_aus_geraeten([], LISTE) == [], json.dumps(neu, ensure_ascii=False))

# ---------------------------------------------------------------------------------------------------------------------
# DG04 und DG05: die Migration
# ---------------------------------------------------------------------------------------------------------------------
versionen = {(v, m): (MIG.ist_1_2(types.SimpleNamespace(version=v, minor_version=m)),
                      MIG.traegt_geraete(types.SimpleNamespace(version=v, minor_version=m)))
             for v, m in ((1, 1), (1, 2), (1, 3), (1, 4), (2, 3), (1, None))}
e13 = eintrag(3, [E.Teil(E.AUTO, "auto", "Auto", {"ladestand": "sensor.a"}), teil(B_, "Trockner", "dryer"), teil(A_, "Waschmaschine")])
der_einrichtung = MIG.geraete_der_einrichtung(e13)
check("DG04 traegt_geraete erst ab 1.3 (nur Hauptversion 1), ist_1_2 auch bei 1.3; die Geraete der Einrichtung in der Reihenfolge der "
      "Untereintraege, ohne andere Teile; MIG.NEBENVERSION_GERAETE 3 nach NEBENVERSION_HAUSHALT 2 (seit 4d, drittem Teil, schreibt die "
      "Fassung 1.4)",
      versionen == {(1, 1): (False, False), (1, 2): (True, False), (1, 3): (True, True), (1, 4): (True, True), (2, 3): (False, False),
                    (1, None): (False, False)}
      and not MIG.traegt_geraete(types.SimpleNamespace()) and MIG.NEBENVERSION_GERAETE == 3 and MIG.NEBENVERSION_HAUSHALT == 2
      and [felder(t) for t in der_einrichtung] == [felder(teil(B_, "Trockner", "dryer")), felder(teil(A_, "Waschmaschine"))]
      and MIG.geraete_der_einrichtung(eintrag(3)) == (), versionen)


class Eintraege:
    """HAs Untereintraege, so weit nach_1_3 sie braucht: anlegen, aendern, entfernen (aufgezeichnet)."""

    def __init__(self):
        self.aufrufe = []

    def async_add_subentry(self, entry, u):
        entry.subentries[u.subentry_id] = u
        self.aufrufe.append(("dazu", u.unique_id))
        return True

    def async_update_subentry(self, entry, u, *, title=None, data=None):
        u.title, u.data = title, data
        self.aufrufe.append(("aendern", u.unique_id))
        return True

    def async_remove_subentry(self, entry, sid):
        self.aufrufe.append(("weg", entry.subentries.pop(sid).unique_id))
        return True


auto = E.Teil(E.AUTO, "auto", "Auto", {"ladestand": "sensor.a"})
e12 = eintrag(2, [auto, teil(A_, "Waschmaschine"), teil(B_, "Trockner", "dryer"), teil("switch.dose_x", "Weg")])
hass5 = types.SimpleNamespace(config_entries=Eintraege())
soll5 = [teil(A_, "Waschmaschine"), teil(B_, "Trockner 2", "dryer"), teil(C_, "Neu", "dishwasher")]
befund5, fehler5 = versuche(MIG.nach_1_3, hass5, e12, soll5)
nachher5 = sorted((u.subentry_type, u.unique_id, u.title) for u in e12.subentries.values())
e12b = eintrag(2, [auto, teil(A_, "Waschmaschine"), teil("switch.dose_x", "Weg")])
hass5b = types.SimpleNamespace(config_entries=Eintraege())
befund5b, fehler5b = versuche(MIG.nach_1_3, hass5b, e12b, None)
check("DG05 nach_1_3: ein Geraet der Liste ohne Untereintrag kommt dazu, ein geaendertes bekommt Titel und Daten, ein Untereintrag, den "
      "die Liste nicht nennt, wird entfernt (nur Geraete, das Auto bleibt); ohne gespeicherte Liste bleibt alles (ohne_liste 1)",
      fehler5 is None and befund5 == {"dazu": 1, "aendern": 1, "entfernt": 1, "umgehaengt": 0, "ohne_liste": 0}
      and sorted(hass5.config_entries.aufrufe) == [("aendern", "geraet_" + B_), ("dazu", "geraet_" + C_), ("weg", "geraet_switch.dose_x")]
      and nachher5 == sorted([(E.AUTO, "auto", "Auto"), (E.GERAET, "geraet_" + A_, "Waschmaschine"),
                              (E.GERAET, "geraet_" + B_, "Trockner 2"), (E.GERAET, "geraet_" + C_, "Neu")])
      and fehler5b is None and befund5b == {"dazu": 0, "aendern": 0, "entfernt": 0, "umgehaengt": 0, "ohne_liste": 1}
      and hass5b.config_entries.aufrufe == [] and len(e12b.subentries) == 3,
      f"{befund5} {fehler5!r} {hass5.config_entries.aufrufe} {nachher5} {befund5b} {fehler5b!r}")

# ---------------------------------------------------------------------------------------------------------------------
# DG06 bis DG08: der Dialog
# ---------------------------------------------------------------------------------------------------------------------


def dialog(entry, source="user", subentry_id=None):
    f = CF.GeraetDialog()
    f.eintrag, f.source, f.subentry_id = entry, source, subentry_id
    return f


def schema(form):
    return (form.get("data_schema") or {}).get("schema") or {}


def konfig(s, feld, wert):
    """Ein Wert der Konfiguration einer Auswahl im Schema (None, wenn es ihn nicht gibt: eine Mutation soll fallen, nicht abstuerzen)."""
    return getattr(getattr(s.get(feld), "konfig", None), wert, None)


e6 = eintrag(3, [auto, teil(A_, "Waschmaschine"), teil(B_, "Trockner", "dryer")])
f6 = dialog(e6)
leer6, _ = versuche(asyncio.run, f6.async_step_user())
s6 = schema(leer6 or {})
check("DG06 anlegen, leeres Formular: Schritt user mit Name, Klasse, Dose und Leistungsmesser in dieser Reihenfolge, die Klassen FOXdevs "
      "als Auswahl (Uebersetzung klasse), die Dose ein Schalter, der Leistungsmesser ein Sensor; ohne Fehler und Vorschlag",
      (leer6 or {}).get("type") == "form" and leer6.get("step_id") == "user" and list(s6) == ["name", "klasse", "dose", "leistung"]
      and type(s6["klasse"]).__name__ == "SelectSelector" and konfig(s6, "klasse", "options") == KLASSEN
      and konfig(s6, "klasse", "translation_key") == "klasse" and konfig(s6, "klasse", "mode") == "dropdown"
      and konfig(s6, "dose", "domain") == "switch" and konfig(s6, "leistung", "domain") == "sensor"
      and type(s6["name"]).__name__ == "TextSelector" and not leer6.get("errors") and leer6["data_schema"]["vorschlag"] == {},
      str(leer6))
falsch6, _ = versuche(asyncio.run, f6.async_step_user({**GUT, "name": "trockner", "dose": A_}))
gut6, _ = versuche(asyncio.run, f6.async_step_user(dict(GUT)))
check("DG06 anlegen: eine falsche Eingabe zeigt das Formular mit den Fehlern je Feld (Name und Dose vergeben) und der Eingabe als "
      "Vorschlag; eine gute legt den Untereintrag an: Titel der Name ohne Rand, Daten Dose, Leistungsmesser und Klasse, Kennung aus der "
      "Dose",
      (falsch6 or {}).get("type") == "form" and falsch6.get("errors") == {"name": "name_vergeben", "dose": "dose_vergeben"}
      and falsch6["data_schema"]["vorschlag"] == {**GUT, "name": "trockner", "dose": A_}
      and gut6 == {"type": "create_entry", "title": "Spülmaschine", "unique_id": "geraet_" + C_,
                   "data": {E.GERAET_DOSE: C_, E.GERAET_LEISTUNG: "sensor.dose_c_leistung", E.GERAET_KLASSE: "dishwasher"}},
      f"{falsch6} {gut6}")
ab6, _ = versuche(asyncio.run, dialog(eintrag(2, [auto])).async_step_user(dict(GUT)))
check("DG06 anlegen mit einem Eintrag 1.2 (die Migration auf 1.3 ging schief): Abbruch nicht_bereit, nichts angelegt",
      ab6 == {"type": "abort", "reason": "nicht_bereit"}, str(ab6))

sid_b = MIG.untereintrag(e6, kennung="geraet_" + B_)
e6.subentries[sid_b].data = {**e6.subentries[sid_b].data, "fremd": 7}
f7 = dialog(e6, "reconfigure", sid_b)
leer7, _ = versuche(asyncio.run, f7.async_step_reconfigure())
s7 = schema(leer7 or {})
check("DG07 aendern, Formular: Schritt reconfigure mit Name, Klasse, Dose und Leistungsmesser (seit Stufe 4e auch die Dose), "
      "vorgeschlagen das Gespeicherte, ohne Platzhalter der Beschreibung",
      (leer7 or {}).get("type") == "form" and leer7.get("step_id") == "reconfigure" and list(s7) == ["name", "klasse", "dose", "leistung"]
      and konfig(s7, "dose", "domain") == "switch" and konfig(s7, "leistung", "domain") == "sensor"
      and leer7["data_schema"]["vorschlag"] == {"name": "Trockner", "klasse": "dryer", "dose": B_, "leistung": "sensor.dose_b_leistung"}
      and not leer7.get("description_placeholders") and not leer7.get("errors"), str(leer7))
falsch7, _ = versuche(asyncio.run, f7.async_step_reconfigure({"name": "WASCHMASCHINE", "klasse": "dryer", "dose": B_,
                                                               "leistung": "switch.x"}))
gut7, _ = versuche(asyncio.run, f7.async_step_reconfigure({"name": " trockner ", "klasse": "washer", "dose": B_, "leistung": "sensor.neu"}))
geaendert7 = getattr(f7, "geaendert", {})
check("DG07 aendern: der Name eines anderen Geraets und ein Leistungsmesser, der kein Sensor ist, sind Fehler; die eigene Dose und der "
      "eigene Name in anderer Schreibung nicht; gespeichert werden Titel und Daten mit den fremden Daten, die Kennung bleibt",
      (falsch7 or {}).get("errors") == {"name": "name_vergeben", "leistung": "keine_leistung"}
      and not falsch7.get("description_placeholders")
      and falsch7["data_schema"]["vorschlag"] == {"name": "WASCHMASCHINE", "klasse": "dryer", "dose": B_, "leistung": "switch.x"}
      and gut7 == {"type": "abort", "reason": "reconfigure_successful"} and geaendert7.get("eintrag") is e6
      and geaendert7.get("untereintrag") is e6.subentries[sid_b] and geaendert7.get("title") == "trockner"
      and geaendert7.get("data") == {E.GERAET_DOSE: B_, E.GERAET_LEISTUNG: "sensor.neu", E.GERAET_KLASSE: "washer", "fremd": 7}
      and "unique_id" not in geaendert7 and e6.subentries[sid_b].unique_id == "geraet_" + B_,
      f"{falsch7} {gut7} {geaendert7}")
e7b = eintrag(2, [teil(B_, "Trockner", "dryer")])
ab7, _ = versuche(asyncio.run, dialog(e7b, "reconfigure", next(iter(e7b.subentries))).async_step_reconfigure())
e7c = eintrag(3, [E.Teil(E.GERAET, "geraet_", "Ohne Dose", {})])
ohne7, _ = versuche(asyncio.run, dialog(e7c, "reconfigure", next(iter(e7c.subentries))).async_step_reconfigure(
    {"name": "Ohne Dose", "klasse": "washer", "leistung": "sensor.y"}))
check("DG07 aendern mit einem Eintrag 1.2: Abbruch nicht_bereit; ohne Dose in der Eingabe: der Fehler steht an der Dose (seit Stufe 4e "
      "ein Feld), gespeichert wird nichts",
      ab7 == {"type": "abort", "reason": "nicht_bereit"} and (ohne7 or {}).get("errors") == {"dose": "keine_dose"}, f"{ab7} {ohne7}")

typen8 = CF.FOXhomeConfigFlow.async_get_supported_subentry_types(e6) if hasattr(CF, "FOXhomeConfigFlow") else None
klasse_flow = next((k for k in vars(CF).values() if isinstance(k, type) and hasattr(k, "async_get_supported_subentry_types")
                    and k is not CF.GeraetDialog), None)
typen8 = klasse_flow.async_get_supported_subentry_types(e6) if klasse_flow is not None else None
typen8_12 = klasse_flow.async_get_supported_subentry_types(eintrag(2)) if klasse_flow is not None else None
check("DG08 der Einrichtungsdialog: Version ab 1.3 (die der Migration; seit 4d, drittem Teil, 1.4), die Art geraet mit dem Dialog, "
      "auch fuer einen Eintrag 1.2 (HA merkt sich die Arten je Eintrag beim Laden)",
      klasse_flow is not None and klasse_flow.VERSION == MIG.VERSION == 1 and klasse_flow.MINOR_VERSION == MIG.NEBENVERSION >= 3
      and (typen8 or {}).get(E.GERAET) is CF.GeraetDialog and typen8_12 == typen8, f"{klasse_flow} {typen8}")

# ---------------------------------------------------------------------------------------------------------------------
# DG09: die Texte
# ---------------------------------------------------------------------------------------------------------------------
FEHLERARTEN = {"name_fehlt", "name_vergeben", "keine_dose", "dose_vergeben", "keine_leistung", "keine_klasse"}
gefunden = set()
for ein, soll in FAELLE.values():
    gefunden |= set(E.geraet_pruefen(ein, ANDERE, KLASSEN).values())
texte9 = []
for sprache in ("de", "en"):
    d = json.load(open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations", sprache + ".json"), encoding="utf-8"))
    g = (d.get("config_subentries") or {}).get(E.GERAET) or {}
    st = g.get("step") or {}
    ok = (bool(g.get("entry_type")) and set(g.get("initiate_flow") or {}) == {"user", "reconfigure"}
          and all((g.get("initiate_flow") or {}).values())
          and set(st) == {"user", "reconfigure"}
          and set(st["user"].get("data") or {}) == set(schema(leer6 or {})) == set(st["user"].get("data_description") or {})
          and set(st["reconfigure"].get("data") or {}) == set(s7) == set(st["reconfigure"].get("data_description") or {})
          and all(st[s].get("title") and st[s].get("description") for s in st)
          and "{" not in st["reconfigure"]["description"] and "{" not in st["user"]["description"]
          and set(g.get("error") or {}) == FEHLERARTEN and all((g.get("error") or {}).values())
          and set(g.get("abort") or {}) == {"nicht_bereit", "reconfigure_successful", "already_configured"}
          and all((g.get("abort") or {}).values())
          and set(((d.get("selector") or {}).get("klasse") or {}).get("options") or {}) == set(KLASSEN)
          and all(d["selector"]["klasse"]["options"].values()))
    texte9.append(ok)
check("DG09 Texte deutsch und englisch: Art, Knopf zum Anlegen und Aendern, die zwei Schritte mit Titel, Beschreibung (seit Stufe 4e "
      "ohne Platzhalter: die Dose ist ein Feld) und genau den Feldern samt Hilfen, jeder Fehler, den geraet_pruefen geben kann, die drei "
      "Abbrueche (auch HAs already_configured, wenn eine Kennung schon da ist), die Klassen FOXdevs als Auswahl",
      texte9 == [True, True] and gefunden == FEHLERARTEN, f"{texte9} {sorted(gefunden)}")

# ---------------------------------------------------------------------------------------------------------------------
# DG10: die Einrichtung mit einem Eintrag 1.3
# ---------------------------------------------------------------------------------------------------------------------


def einrichten(entry, entry_id, speicher=None):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.SPEICHER, A.AUSSTEHEND):
        liste.clear()
    if speicher is not None:
        A.SPEICHER[GE.SPEICHER_5A] = json.loads(json.dumps(speicher))
    ordner = tempfile.mkdtemp(prefix="foxhome_dialog_geraet_")
    ORDNER.append(ordner)
    hass = A.Hass(ordner)
    entry.entry_id = entry_id
    ok, fehler = versuche(asyncio.run, paket.async_setup_entry(hass, entry))
    return ok, fehler, entry.runtime_data


def haushalt_eintrag(minor, geraete, entry_id):
    h = E.mit_geraeten(bestand.haushalt(), geraete)
    e = eintrag(minor, E.untereintraege(h), entry_id=entry_id)
    e.data = E.eintrag_daten(h)
    return e


def liste_von(system):
    eigen = getattr(system, "geraete_eigen", None)
    try:
        return json.loads((eigen.optionen or {}).get("foxplugs_devices") or "null")
    except (AttributeError, TypeError, ValueError):
        return None


def dosen_5a(system):
    f = getattr(getattr(system, "ausfuehrer", None), "freigaben", None)
    return sorted({z[2] for z in getattr(f, "nur_5a", ()) if z[:2] == ("switch", "turn_on")})


SPEICHER = {"optionen": {**GE.VOREINSTELLUNG, "foxplugs_devices": json.dumps(LISTE[:3])}, "optionen_von": "2026-12-01T00:00:00+00:00",
            "ablage_uebernommen": "2026-12-01T00:00:00+00:00", "ablage_zeilen": {}}
ok10, fehler10, sys10 = einrichten(haushalt_eintrag(3, [teil(B_, "Trockner", "dryer"), teil(A_, "Waschmaschine")], "DG10_13"), "DG10_13",
                                   SPEICHER)
eigen10 = getattr(sys10, "geraete_eigen", None)
check("DG10 Eintrag 1.3 mit gespeicherter Liste: FOXdevs Liste folgt den Untereintraegen (ihre Reihenfolge, was je Geraet sonst "
      "gespeichert ist, bleibt, der Schluessel kommt dazu, das Geraet ohne Untereintrag faellt weg); die Freigaben fuer 5a gelten genau "
      "diesen Dosen; vermerkt fuer die Dienste",
      ok10 is True and fehler10 is None and getattr(eigen10, "bereit", False) and liste_von(sys10) == ERWARTET[:2]
      and dosen_5a(sys10) == sorted([A_, B_]) and getattr(eigen10, "liste_aus_einrichtung", False)
      and getattr(getattr(eigen10, "umgebung", None), "liste_aus_einrichtung", False),
      f"{ok10} {fehler10!r} {liste_von(sys10)} {dosen_5a(sys10)}")
nicht_bereit10 = None
if eigen10 is not None:
    eigen10.bereit = False
    nicht_bereit10, _ = versuche(eigen10.geraete_aus_einrichtung, [teil(C_, "Neu", "dishwasher")])
    eigen10.bereit = True
check("DG10 ein FOXdev, der nicht bereit ist (Speicher nicht gelesen), laesst seine Liste, wie sie ist",
      eigen10 is not None and nicht_bereit10 is None and liste_von(sys10) == ERWARTET[:2], f"{nicht_bereit10} {liste_von(sys10)}")
abgelehnt10, fehler10b = versuche(GD.set_foxplugs, eigen10.umgebung, {"foxplugs_devices": "[]"}) if eigen10 else (None, None)
_, fehler10c = versuche(GD.set_foxplugs, eigen10.umgebung, {"foxplugs_active": True}) if eigen10 else (None, None)
check("DG10 set_foxplugs: eine Liste weist der Dienst mit dem Hinweis auf die Einrichtung ab (die Liste bleibt), andere Optionen nimmt "
      "er an",
      isinstance(fehler10b, GD.DienstFehler) and str(fehler10b) == GD.LISTE_IN_DER_EINRICHTUNG and "Gerät hinzufügen" in str(fehler10b)
      and fehler10c is None and liste_von(sys10) == ERWARTET[:2] and (eigen10.optionen or {}).get("foxplugs_active") is True,
      f"{fehler10b!r} {fehler10c!r} {liste_von(sys10)}")
ok10d, fehler10d, sys10d = einrichten(haushalt_eintrag(3, [teil(C_, "Neu", "dishwasher")], "DG10_13_neu"), "DG10_13_neu")
ok10e, fehler10e, sys10e = einrichten(haushalt_eintrag(2, [teil(B_, "Trockner", "dryer")], "DG10_12"), "DG10_12", SPEICHER)
eigen10e = getattr(sys10e, "geraete_eigen", None)
_, fehler10f = versuche(GD.set_foxplugs, eigen10e.umgebung, {"foxplugs_devices": json.dumps(LISTE[:1])}) if eigen10e else (None, None)
check("DG10 ein neuer Haushalt (ohne gespeicherte Liste) mit Eintrag 1.3: die Liste ist das eine Geraet der Einrichtung; ein Eintrag 1.2: "
      "die gespeicherte Liste bleibt, wie sie ist, und set_foxplugs nimmt eine Liste an",
      ok10d is True and fehler10d is None and liste_von(sys10d) == ERWARTET[2:] and dosen_5a(sys10d) == [C_]
      and ok10e is True and fehler10e is None and not getattr(eigen10e, "liste_aus_einrichtung", True)
      and fehler10f is None and liste_von(sys10e) == LISTE[:1],
      f"{ok10d} {fehler10d!r} {liste_von(sys10d)} {ok10e} {fehler10e!r} {fehler10f!r} {liste_von(sys10e)}")

# ---------------------------------------------------------------------------------------------------------------------
# DG11: die Migration 1.2 -> 1.3 in async_migrate_entry (mit HA selbst: werkzeuge/eintrag_ha.py)
# ---------------------------------------------------------------------------------------------------------------------


def migrieren(entry, speicher=None, store=None):
    A.SPEICHER.clear()
    if speicher is not None:
        A.SPEICHER[GE.SPEICHER_5A] = json.loads(json.dumps(speicher))
    ordner = tempfile.mkdtemp(prefix="foxhome_dialog_geraet_")
    ORDNER.append(ordner)
    vorher, GE.Store = GE.Store, (store or GE.Store)
    try:
        return versuche(asyncio.run, paket.async_migrate_entry(A.Hass(ordner), entry))
    finally:
        GE.Store = vorher


class Unlesbar:
    def __init__(self, *args, **kwargs):
        pass

    async def async_load(self):
        raise OSError("nicht lesbar")


e11 = eintrag(2, [auto, teil(B_, "Trockner", "dryer"), teil("switch.dose_w", "Weg")], entry_id="DG11")
ok11, fehler11 = migrieren(e11, SPEICHER)
nachher11 = [(u.subentry_type, u.unique_id, u.title, dict(u.data)) for u in e11.subentries.values()]
soll11 = [(E.AUTO, "auto", "Auto", {"ladestand": "sensor.a"})] + [
    (E.GERAET, "geraet_" + d, n, {E.GERAET_DOSE: d, E.GERAET_LEISTUNG: l, E.GERAET_KLASSE: k})
    for d, n, l, k in ((B_, "Alt B", "sensor.dose_b_leistung", "dryer"), (A_, "Alt A", "sensor.alt_a", "dryer"),
                       ("switch.dose_x", "Ohne Geraet", "sensor.x", "washer"))]
check("DG11 async_migrate_entry 1.2 -> 1.3: die Untereintraege der Geraete folgen FOXdevs gespeicherter Liste (geaendert, dazu, der "
      "nicht genannte entfernt, das Auto bleibt), danach ist der Eintrag 1.3 (seit 4d, drittem Teil, gleich weiter 1.4)",
      ok11 is True and fehler11 is None and e11.minor_version == MIG.NEBENVERSION >= 3 and nachher11 == soll11, f"{ok11} {fehler11!r} {nachher11}")
e11b = eintrag(2, [auto, teil(B_, "Trockner", "dryer")], entry_id="DG11b")
ok11b, fehler11b = migrieren(e11b, SPEICHER, store=Unlesbar)
e11c = eintrag(3, [teil(B_, "Trockner", "dryer")], entry_id="DG11c")
ok11c, fehler11c = migrieren(e11c, SPEICHER)
ok11d, fehler11d = migrieren(eintrag(1, version=2, entry_id="DG11d"), SPEICHER)
check("DG11 ist FOXdevs Speicher nicht lesbar, bleibt der Eintrag 1.2 und laedt (der naechste Start versucht es wieder); an den "
      "Geraeten eines Eintrags 1.3 aendert sie nichts; eine hoehere Hauptversion kennt diese Fassung nicht",
      ok11b is True and fehler11b is None and e11b.minor_version == 2 and len(e11b.subentries) == 2
      and ok11c is True and fehler11c is None and e11c.minor_version == MIG.NEBENVERSION >= 3
      and [u.title for u in e11c.subentries.values()] == ["Trockner"] and ok11d is False and fehler11d is None,
      f"{ok11b} {fehler11b!r} {e11b.minor_version} {ok11c} {fehler11c!r} {ok11d} {fehler11d!r}")

# ---------------------------------------------------------------------------------------------------------------------
# DG12 bis DG19: Stufe 4e, dritter Teil (16.12.2026), Ablage je Geraet: der feste Schluessel, der Umzug auf eine andere Dose
# ---------------------------------------------------------------------------------------------------------------------
D_ = "switch.dose_d"


def umgezogen(schluessel, dose, name, klasse="washer"):
    """Ein Geraet, angelegt an der Dose `schluessel` (sie steckt in seiner Kennung), das jetzt an `dose` haengt."""
    return E.Teil(E.GERAET, E.geraet_kennung(schluessel), name, dict(teil(dose, name, klasse).daten))


schluessel12 = [E.geraet_schluessel("geraet_" + A_), E.geraet_schluessel("geraet_geraet_1", {E.GERAET_DOSE: B_}),
                E.geraet_schluessel("geraet_", {E.GERAET_DOSE: B_}), E.geraet_schluessel(None, {E.GERAET_DOSE: B_}),
                E.geraet_schluessel("auto", {E.GERAET_DOSE: B_}), E.geraet_schluessel("geraet_"),
                E.geraet_schluessel(None, {E.GERAET_DOSE: ""})]
weg_von_c = umgezogen(C_, D_, "Umgezogen")
neu12 = [E.geraet_schluessel_neu(C_, ANDERE), E.geraet_schluessel_neu(C_, ANDERE + [weg_von_c]),
         E.geraet_schluessel_neu(C_, [weg_von_c, E.Teil(E.GERAET, "geraet_geraet_1", "Eins", {E.GERAET_DOSE: A_})]),
         E.geraet_schluessel_neu(C_, [E.Teil(E.AUTO, "geraet_" + C_, "Auto", {E.GERAET_DOSE: C_})]),
         E.geraet_schluessel_neu(D_, [weg_von_c])]
check("DG12 geraet_schluessel: aus der Kennung (geraet_ und der Schluessel), ohne Kennung dieser Form die Dose, ohne beides None; "
      "geraet_schluessel_neu: die Dose, ausser ein anderes Geraet traegt sie als Schluessel (dann geraet_ und die kleinste freie Zahl); "
      "andere Teile zaehlen nicht, die Dose eines anderen Geraets von heute auch nicht (die prueft geraet_pruefen)",
      schluessel12 == [A_, "geraet_1", B_, B_, B_, None, None] and neu12 == [C_, "geraet_1", "geraet_2", C_, D_]
      and E.geraet_kennung("geraet_1") == "geraet_geraet_1", f"{schluessel12} {neu12}")

roh12 = [{"name": "a", "switch_entity_id": " " + A_ + " ", "power_entity_id": "sensor.a", "profile": "washer"},
         {"name": "b", "switch_entity_id": B_, "power_entity_id": "sensor.b", "profile": "dryer", "device_key": " " + C_ + " "},
         {"name": "c", "switch_entity_id": D_, "power_entity_id": "sensor.c", "profile": "washer", "device_key": ""},
         {"name": "d", "switch_entity_id": "switch.dose_e", "power_entity_id": "sensor.d", "profile": "washer", "device_key": 5},
         {"name": "e", "switch_entity_id": "switch.dose_f", "power_entity_id": "sensor.e", "profile": "fremd", "device_key": "geraet_1"}]
liegen12 = []
gelesen12 = KG._parse_foxplugs_devices(json.dumps(roh12), liegen12)
aus_liste12 = [E.listen_schluessel(g) for g in roh12]
aus_kern12 = [KG.device_key_for(g) for g in gelesen12 + liegen12]
check("DG12 listen_schluessel liest den Schluessel eines Eintrags der gespeicherten Liste wie der Kern (_parse_foxplugs_devices und "
      "device_key_for, auch fuer ein liegengelassenes Geraet): device_key ohne Rand, ohne ihn (leer, kein Text) die Dose ohne Rand",
      aus_liste12 == aus_kern12 == [A_, C_, D_, "switch.dose_e", "geraet_1"]
      and E.listen_schluessel("kein Eintrag") is None and E.listen_schluessel({"name": "x"}) is None, f"{aus_liste12} {aus_kern12}")

umzug13 = KG._parse_foxplugs_devices(json.dumps([{"name": "W", "switch_entity_id": D_, "power_entity_id": "sensor.w", "profile": "washer",
                                                   "device_key": A_}]))
check("DG13 der Kern: der Parser traegt device_key (auch im liegengelassenen Geraet, ohne ihn keinen), device_key_for nimmt ihn, die "
      "Dose bleibt, was geschaltet wird; die Zeilen eines umgezogenen Geraets (unter seinem Schluessel) sind keine Waisen, Zeilen unter "
      "der neuen Dose schon",
      len(umzug13) == 1 and umzug13[0].get("device_key") == A_ and umzug13[0]["switch_entity_id"] == D_
      and KG.device_key_for(umzug13[0]) == A_ and KG.device_key_for({"switch_entity_id": D_}) == D_
      and len(liegen12) == 1 and liegen12[0].get("device_key") == "geraet_1" and "device_key" not in gelesen12[0]
      and sorted(KG.orphan_device_keys([A_, D_, "switch.weg"], umzug13)) == [D_, "switch.weg"], f"{umzug13} {liegen12}")

neu_an_a = E.Teil(E.GERAET, E.geraet_kennung("geraet_1"), "Neu an A", dict(teil(A_, "x", "dishwasher").daten))
geraete14 = [umgezogen(A_, D_, "Waschmaschine"), neu_an_a]
ERWARTET14 = [
    {"name": "Waschmaschine", "switch_entity_id": D_, "power_entity_id": "sensor.dose_d_leistung", "profile": "washer",
     "manual_duration_slots_override": 8, "nur_jetzt": True, "voreinstellungen": {"anlauf_minuten": 20.0}, "device_key": A_},
    {"name": "Neu an A", "switch_entity_id": A_, "power_entity_id": "sensor.dose_a_leistung", "profile": "dishwasher",
     "device_key": "geraet_1"},
]
neu14 = E.liste_aus_geraeten(geraete14, [dict(LISTE[0])])
zweimal14 = E.liste_aus_geraeten(geraete14, json.loads(json.dumps(neu14)))
doppelt14 = E.liste_aus_geraeten([umgezogen(A_, D_, "Eins"), umgezogen(A_, C_, "Zwei")], [])
dose14 = E.liste_aus_geraeten([umgezogen(A_, D_, "Eins"), umgezogen(B_, D_, "Zwei")], [])  # zwei Schluessel, eine Dose
zurueck14 = [felder(t) for t in E.geraete_aus_liste(KG._parse_foxplugs_devices(json.dumps(neu14)))]
check("DG14 liste_aus_geraeten nach einem Umzug: was FOXdev je Geraet fuehrt (Zyklusdauer von Hand, nur jetzt, Voreinstellungen), bleibt "
      "beim Geraet an seiner neuen Dose, der Schluessel steht dabei; ein neues Geraet an der frei gewordenen Dose faengt leer an; ein "
      "zweiter Lauf aendert nichts (eine bisherige Liste bekommt den Schluessel genau einmal); ein Schluessel zweimal zaehlt einmal, "
      "eine Dose zweimal auch (mit zwei Schluesseln); "
      "geraete_aus_liste gibt dieselben Teile zurueck (die Kennung aus dem Schluessel)",
      neu14 == ERWARTET14 and zweimal14 == neu14 and [g["name"] for g in doppelt14] == ["Eins"] and [g["name"] for g in dose14] == ["Eins"]
      and zurueck14 == [felder(t) for t in geraete14], f"{neu14} {doppelt14} {dose14} {zurueck14}")

f15 = E.freigaben(E.mit_geraeten(E.Haushalt(), [umgezogen(A_, D_, "Waschmaschine")]))
check("DG15 die Freigaben eines umgezogenen Geraets: geschaltet wird die neue Dose (die alte nicht), die Meldung 'liess sich nicht "
      "starten' und FOXhomes Befehlsdienst nennen den Schluessel (wie der Kern sie mit device_key ruft)",
      set(f15.nur_5a) == {("switch", "turn_on", D_), ("switch", "turn_off", D_),
                          ("persistent_notification", "create", E.MELDUNG_STARTFEHLER + A_)}
      and (*E.BEFEHLSDIENST, A_) in f15.nur_5b and (*E.BEFEHLSDIENST, D_) not in f15.nur_5b,
      f"{sorted(f15.nur_5a)} {sorted(f15.nur_5b)}")


class Register16:
    """HAs Geraeteregister, so weit geraete_umhaengen es braucht (das Umhaengen selbst prueft werkzeuge/eintrag_ha.py in HA)."""

    def __init__(self, geraete):
        self.geraete = {g.id: g for g in geraete}
        self.aenderungen = []

    def async_get_device_by_identifier(self, kennung, config_entry_id):
        return next((g for g in self.geraete.values() if kennung in g.identifiers and g.config_entry_id == config_entry_id), None)

    def async_get(self, geraet_id):
        return self.geraete.get(geraet_id)

    def async_update_device(self, geraet_id, **aenderung):
        self.aenderungen.append((geraet_id, aenderung))


e16 = eintrag(3, [umgezogen(A_, D_, "Waschmaschine"), teil(B_, "Trockner", "dryer")], entry_id="DG16")
sid16 = MIG.untereintrag(e16, kennung="geraet_" + A_)
TE.geraete_merken(e16)
teil16 = (TE.haushaltsgeraet_teil("DG16", A_), TE.haushaltsgeraet_teil("DG16", D_))
reg16 = Register16([types.SimpleNamespace(id=g, config_entry_id="DG16", identifiers={TE.kennung("DG16", TE.haushaltsgeraet(d))})
                    for g, d in (("alt_a", A_), ("alt_d", D_))])
vorher16 = (MIG.er, MIG.dr)
MIG.er = types.SimpleNamespace(async_get=lambda hass: None, async_entries_for_device=lambda *a, **k: [])
MIG.dr = types.SimpleNamespace(async_get=lambda hass: reg16)
try:
    umgehaengt16, fehler16 = versuche(MIG.geraete_umhaengen, types.SimpleNamespace(), e16)
finally:
    MIG.er, MIG.dr = vorher16
check("DG16 nach einem Umzug: teile kennt den Untereintrag zum Schluessel (nicht zur Dose von heute: die gibt den Teil der alten Art); "
      "das Umhaengen sucht das Geraet der alten Kennung unter dem Schluessel und laesst das der neuen Dose",
      sid16 is not None and teil16 == (TE.HAUSHALTSGERAET + sid16, TE.haushaltsgeraet(D_)) and fehler16 is None and umgehaengt16 == 1
      and reg16.aenderungen == [("alt_a", {"new_config_subentry_id": sid16,
                                           "new_identifiers": {TE.kennung("DG16", TE.HAUSHALTSGERAET + sid16)}})],
      f"{teil16} {sid16} {umgehaengt16} {fehler16!r} {reg16.aenderungen}")

e17 = eintrag(3, [umgezogen(A_, D_, "Waschmaschine"), teil(B_, "Trockner", "dryer")])
neu17, _ = versuche(asyncio.run, dialog(e17).async_step_user({**GUT, "dose": A_, "leistung": "sensor.dose_a_leistung"}))
besetzt17, _ = versuche(asyncio.run, dialog(e17).async_step_user({**GUT, "dose": D_}))
sid17 = MIG.untereintrag(e17, kennung="geraet_" + B_)
f17 = dialog(e17, "reconfigure", sid17)
vergeben17, _ = versuche(asyncio.run, f17.async_step_reconfigure({"name": "Trockner", "klasse": "dryer", "dose": D_,
                                                                  "leistung": "sensor.dose_b_leistung"}))
vor17 = getattr(f17, "geaendert", None)
umzug17, _ = versuche(asyncio.run, f17.async_step_reconfigure({"name": "Trockner", "klasse": "dryer", "dose": C_,
                                                               "leistung": "sensor.dose_c_leistung"}))
geaendert17 = getattr(f17, "geaendert", {})
check("DG17 der Dialog: ein neues Geraet an der Dose, von der ein anderes wegzog, bekommt die Kennung geraet_geraet_1 (kein "
      "already_configured); die Dose eines anderen Geraets von heute ist vergeben, beim Anlegen und beim Aendern (dort am Feld Dose, "
      "nichts gespeichert); eine freie Dose beim Aendern speichert Titel und Daten mit der neuen Dose, die Kennung bleibt",
      neu17 == {"type": "create_entry", "title": "Spülmaschine", "unique_id": "geraet_geraet_1",
                "data": {E.GERAET_DOSE: A_, E.GERAET_LEISTUNG: "sensor.dose_a_leistung", E.GERAET_KLASSE: "dishwasher"}}
      and (besetzt17 or {}).get("errors") == {"dose": "dose_vergeben"}
      and (vergeben17 or {}).get("type") == "form" and vergeben17.get("errors") == {"dose": "dose_vergeben"} and vor17 is None
      and umzug17 == {"type": "abort", "reason": "reconfigure_successful"} and geaendert17.get("title") == "Trockner"
      and geaendert17.get("data") == {E.GERAET_DOSE: C_, E.GERAET_LEISTUNG: "sensor.dose_c_leistung", E.GERAET_KLASSE: "dryer"}
      and "unique_id" not in geaendert17 and e17.subentries[sid17].unique_id == "geraet_" + B_,
      f"{neu17} {besetzt17} {vergeben17} {umzug17} {geaendert17}")

e18 = haushalt_eintrag(3, [teil(B_, "Trockner", "dryer"), umgezogen(A_, D_, "Waschmaschine")], "DG18")
ok18, fehler18, sys18 = einrichten(e18, "DG18", SPEICHER)
eigen18 = getattr(sys18, "geraete_eigen", None)
liste18 = liste_von(sys18)
f18 = getattr(getattr(sys18, "ausfuehrer", None), "freigaben", None)
ERWARTET18 = [ERWARTET[0], {**ERWARTET[1], "switch_entity_id": D_, "power_entity_id": "sensor.dose_d_leistung"}]
check("DG18 Einrichtung mit einem umgezogenen Geraet (Eintrag 1.3, gespeicherte bisherige Liste): was FOXdev je Geraet fuehrt, bleibt, "
      "die Dose ist die neue, der Schluessel steht dabei; geschaltet werden die Dosen von heute, Meldung und Befehlsdienst nennen den "
      "Schluessel",
      ok18 is True and fehler18 is None and liste18 == ERWARTET18 and dosen_5a(sys18) == sorted([B_, D_]) and f18 is not None
      and ("persistent_notification", "create", E.MELDUNG_STARTFEHLER + A_) in f18.nur_5a and (*E.BEFEHLSDIENST, A_) in f18.nur_5b,
      f"{ok18} {fehler18!r} {liste18} {dosen_5a(sys18)}")
neue18 = []
if eigen18 is not None:
    eigen18.neue_entitaeten, eigen18.zyklus_bekannt = neue18.extend, set()
    versuche(eigen18._zyklus_nachziehen)
sid18 = MIG.untereintrag(e18, kennung="geraet_" + A_)
zyklus18 = sorted((e.device_key, e._attr_unique_id, e.entity_id, getattr(e, TE.TEIL_ATTRIBUT, None)) for e in neue18)
check("DG18 die Zyklusdauer des umgezogenen Geraets: unique_id und entity_id wie vorher (aus dem Schluessel, nicht aus der neuen Dose), "
      "am Geraet seines Untereintrags",
      sid18 is not None and zyklus18[:1] == [(A_, "DG18_foxdev_zyklusdauer_switch_dose_a", "number.foxdev_dose_a_zyklusdauer",
                                              TE.HAUSHALTSGERAET + sid18)]
      and [z[:3] for z in zyklus18[1:]] == [(B_, "DG18_foxdev_zyklusdauer_switch_dose_b", "number.foxdev_dose_b_zyklusdauer")],
      f"{zyklus18} {sid18}")
dose18 = (eigen18.dose_zu(A_), eigen18.dose_zu(B_), eigen18.dose_zu("switch.fremd")) if eigen18 is not None else None
meldungen18 = getattr(eigen18, "meldungen", None)
check("DG18 die Dose zum Schluessel (fuer die Meldungen, deren Einrichtung das Geraet mit dem Schluessel nennt): die von heute, ohne "
      "Geraet der Schluessel selbst; die eigenen Meldungen fragen FOXdev",
      dose18 == (D_, B_, "switch.fremd") and meldungen18 is not None and meldungen18._dose_zu(A_) == D_, f"{dose18}")
nochmal18, _ = versuche(eigen18.geraete_aus_einrichtung, MIG.geraete_der_einrichtung(e18)) if eigen18 else (None, None)
weiter18, _ = (versuche(eigen18.geraete_aus_einrichtung, [umgezogen(B_, C_, "Trockner", "dryer"), umgezogen(A_, D_, "Waschmaschine")])
               if eigen18 else (None, None))
check("DG18 ein zweiter Abgleich aendert nichts; ein weiterer Umzug ist eine Aenderung (nicht weg und dazu), was das Geraet hatte, bleibt",
      nochmal18 == {"dazu": 0, "weg": 0, "geaendert": 0} and weiter18 == {"dazu": 0, "weg": 0, "geaendert": 1}
      and liste_von(sys18) == [{**ERWARTET18[0], "switch_entity_id": C_, "power_entity_id": "sensor.dose_c_leistung"}, ERWARTET18[1]],
      f"{nochmal18} {weiter18} {liste_von(sys18)}")


def eintrag_von(system, schluessel):
    return next((g for g in (liste_von(system) or []) if isinstance(g, dict) and g.get("device_key") == schluessel), {})


_, fehler19a = versuche(GD.geraetefeld_setzen, eigen18.umgebung, A_, "manual_duration_slots_override", 5) if eigen18 else (None, None)
feld19 = eintrag_von(sys18, A_).get("manual_duration_slots_override")
_, fehler19b = (versuche(GD.set_foxplugs_device_override, eigen18.umgebung, {"device_key": A_, "manual_duration_slots_override": 6})
                if eigen18 else (None, None))
zyklus19 = eintrag_von(sys18, A_).get("manual_duration_slots_override")
antwort19, fehler19c = (versuche(GD.foxdev_voreinstellungen, eigen18.umgebung, {"device_key": A_, "zuruecksetzen": True})
                        if eigen18 else (None, None))
check("DG19 die Dienste schreiben ins Geraet mit dem Schluessel, auch wenn es an einer anderen Dose haengt: ein Feld "
      "(geraetefeld_setzen), die Zyklusdauer von Hand (set_foxplugs_device_override), die Voreinstellungen (zuruecksetzen)",
      fehler19a is None and feld19 == 5 and fehler19b is None and zyklus19 == 6 and fehler19c is None
      and (antwort19 or {}).get("geaendert") is True and "voreinstellungen" not in eintrag_von(sys18, A_)
      and eintrag_von(sys18, A_).get("switch_entity_id") == D_,
      f"{fehler19a!r} {feld19} {fehler19b!r} {zyklus19} {antwort19} {fehler19c!r} {eintrag_von(sys18, A_)}")

for eid in ("DG10_13", "DG10_13_neu", "DG10_12", "DG16", "DG18"):
    TE.zentrale_vergessen(eid)
for ordner in ORDNER:
    shutil.rmtree(ordner, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
