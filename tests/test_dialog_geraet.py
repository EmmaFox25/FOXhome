"""Pruefungen fuer Stufe 4d der Gliederung, zweiten Teil (11.12.2026): die Geraete stehen in der Einrichtung (Dialog "Geraet", 1.3).

Bis dahin fuehrte FOXdev seine Geraeteliste selbst (Dienst set_foxplugs), und die Untereintraege der Geraete folgten ihr (4c). Seit 4d,
zweitem Teil, ist es umgekehrt: der Betreiber legt ein Geraet in HA bei FOXhome an ("Geraet hinzufuegen"), aendert es dort (Name,
Klasse, Leistungsmesser; die Dose bleibt) oder entfernt es (HAs eigenes Loeschen eines Untereintrags). FOXdevs Liste folgt der
Einrichtung, set_foxplugs nimmt keine Liste mehr an. Die Migration 1.2 -> 1.3 gleicht die Untereintraege ein letztes Mal mit FOXdevs
gespeicherter Liste ab, auch im Weglassen. Was nur HA selbst zeigen kann (der Untereintrags-Dialog mit HAs Flow-Manager, das Neuladen,
das Entfernen samt Geraet und Entitaeten, die Migration mit HAs Speicher), prueft werkzeuge/geraete_dialog_ha.py in HA.

  DG01  geraet_pruefen: jede Fehlerart je Feld; der Name gilt ohne Rand und ohne Gross-/Kleinschreibung; nur Geraete zaehlen; eine
        gute Eingabe gibt keinen Fehler
  DG02  geraet_teil: Kennung aus der Dose, Titel ohne Rand, genau die drei Daten
  DG03  liste_aus_geraeten: Reihenfolge der Einrichtung, was FOXdev je Dose sonst fuehrt, bleibt; ohne Geraet faellt ein Eintrag weg;
        doppelte oder fehlende Dose, andere Teile und eine unlesbare Liste
  DG04  Versionen: traegt_geraete erst ab 1.3 (Hauptversion 1), ist_1_2 auch bei 1.3; geraete_der_einrichtung nur die Geraete
  DG05  nach_1_3: dazu, aendern, entfernen (nur Geraete, die die Liste nicht nennt); ohne gespeicherte Liste bleibt alles
  DG06  der Dialog anlegen: das Formular (Felder in dieser Reihenfolge, die Klassen als Auswahl mit Uebersetzung, die Domaenen), Fehler
        mit der Eingabe als Vorschlag, das Anlegen mit Titel, Daten und Kennung; ein Eintrag 1.2 bricht mit nicht_bereit ab
  DG07  der Dialog aendern: das Formular ohne Dose, vorgeschlagen das Gespeicherte, die Dose als Platzhalter; der Name eines anderen
        Geraets ist ein Fehler, der eigene nicht; das Aendern behaelt die Dose und fremde Daten; 1.2 bricht ab
  DG08  der Einrichtungsdialog: Version 1.3, die Art "geraet" mit dem Dialog (unabhaengig vom Eintrag)
  DG09  Texte deutsch und englisch: die Schritte mit genau den Feldern und Hilfen, jeder Fehler, der Abbruch, der Platzhalter, die
        Klassen der Auswahl
  DG10  die Einrichtung mit einem Eintrag 1.3: FOXdevs Liste folgt den Untereintraegen (Reihenfolge, was je Dose sonst gespeichert ist,
        bleibt, ein Geraet ohne Untereintrag faellt weg), die Freigaben gelten genau diesen Dosen; ein FOXdev, der nicht bereit ist,
        laesst seine Liste; set_foxplugs weist eine Liste ab und nimmt andere Optionen an. Mit einem Eintrag 1.2 bleibt es wie bisher.
  DG11  die Migration in async_migrate_entry: 1.2 -> 1.3 mit FOXdevs gespeicherter Liste; unlesbarer Speicher: bleibt 1.2; 1.3 bleibt;
        Hauptversion 2 nicht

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


KLASSEN = list(KG.KLASSEN)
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
ERWARTET = [
    {"name": "Trockner", "switch_entity_id": B_, "power_entity_id": "sensor.dose_b_leistung", "profile": "dryer"},
    {"name": "Waschmaschine", "switch_entity_id": A_, "power_entity_id": "sensor.dose_a_leistung", "profile": "washer",
     "manual_duration_slots_override": 8, "nur_jetzt": True, "voreinstellungen": {"anlauf_minuten": 20.0}},
    {"name": "Neu", "switch_entity_id": C_, "power_entity_id": "sensor.dose_c_leistung", "profile": "dishwasher"},
]
vorher = json.dumps(LISTE)
neu = E.liste_aus_geraeten(GERAETE, LISTE)
check("DG03 liste_aus_geraeten: die Geraete in der Reihenfolge der Einrichtung mit Name, Dose, Leistungsmesser und Klasse aus dem Teil, "
      "was FOXdev je Dose sonst fuehrt, bleibt; ohne Geraet faellt ein Eintrag weg; eine Dose zweimal, ein Geraet ohne Dose und andere "
      "Teile zaehlen nicht; die bisherige Liste bleibt unberuehrt; ohne lesbare Liste nur die Teile",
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
check("DG07 aendern, Formular: Schritt reconfigure mit Name, Klasse und Leistungsmesser (ohne Dose), vorgeschlagen das Gespeicherte, die "
      "Dose als Platzhalter der Beschreibung",
      (leer7 or {}).get("type") == "form" and leer7.get("step_id") == "reconfigure" and list(s7) == ["name", "klasse", "leistung"]
      and leer7["data_schema"]["vorschlag"] == {"name": "Trockner", "klasse": "dryer", "leistung": "sensor.dose_b_leistung"}
      and leer7.get("description_placeholders") == {"dose": B_} and not leer7.get("errors"), str(leer7))
falsch7, _ = versuche(asyncio.run, f7.async_step_reconfigure({"name": "WASCHMASCHINE", "klasse": "dryer", "leistung": "switch.x"}))
gut7, _ = versuche(asyncio.run, f7.async_step_reconfigure({"name": " trockner ", "klasse": "washer", "leistung": "sensor.neu"}))
geaendert7 = getattr(f7, "geaendert", {})
check("DG07 aendern: der Name eines anderen Geraets und ein Leistungsmesser, der kein Sensor ist, sind Fehler (die Dose bleibt dabei); "
      "der eigene Name in anderer Schreibung nicht; gespeichert werden Titel und Daten mit derselben Dose und den fremden Daten",
      (falsch7 or {}).get("errors") == {"name": "name_vergeben", "leistung": "keine_leistung"}
      and falsch7.get("description_placeholders") == {"dose": B_}
      and falsch7["data_schema"]["vorschlag"] == {"name": "WASCHMASCHINE", "klasse": "dryer", "leistung": "switch.x"}
      and gut7 == {"type": "abort", "reason": "reconfigure_successful"} and geaendert7.get("eintrag") is e6
      and geaendert7.get("untereintrag") is e6.subentries[sid_b] and geaendert7.get("title") == "trockner"
      and geaendert7.get("data") == {E.GERAET_DOSE: B_, E.GERAET_LEISTUNG: "sensor.neu", E.GERAET_KLASSE: "washer", "fremd": 7},
      f"{falsch7} {gut7} {geaendert7}")
e7b = eintrag(2, [teil(B_, "Trockner", "dryer")])
ab7, _ = versuche(asyncio.run, dialog(e7b, "reconfigure", next(iter(e7b.subentries))).async_step_reconfigure())
e7c = eintrag(3, [E.Teil(E.GERAET, "geraet_", "Ohne Dose", {})])
ohne7, _ = versuche(asyncio.run, dialog(e7c, "reconfigure", next(iter(e7c.subentries))).async_step_reconfigure(
    {"name": "Ohne Dose", "klasse": "washer", "leistung": "sensor.y"}))
check("DG07 aendern mit einem Eintrag 1.2: Abbruch nicht_bereit; ein Untereintrag ohne Dose: der Fehler der Dose gilt dem ganzen "
      "Formular (base), gespeichert wird nichts",
      ab7 == {"type": "abort", "reason": "nicht_bereit"} and (ohne7 or {}).get("errors") == {"base": "keine_dose"}, f"{ab7} {ohne7}")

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
          and "{dose}" in st["reconfigure"]["description"] and "{" not in st["user"]["description"]
          and set(g.get("error") or {}) == FEHLERARTEN and all((g.get("error") or {}).values())
          and set(g.get("abort") or {}) == {"nicht_bereit", "reconfigure_successful", "already_configured"}
          and all((g.get("abort") or {}).values())
          and set(((d.get("selector") or {}).get("klasse") or {}).get("options") or {}) == set(KLASSEN)
          and all(d["selector"]["klasse"]["options"].values()))
    texte9.append(ok)
check("DG09 Texte deutsch und englisch: Art, Knopf zum Anlegen und Aendern, die zwei Schritte mit Titel, Beschreibung (aendern mit der "
      "Dose als Platzhalter) und genau den Feldern samt Hilfen, jeder Fehler, den geraet_pruefen geben kann, die drei Abbrueche (auch "
      "HAs already_configured, wenn eine Kennung schon da ist), die Klassen FOXdevs als Auswahl",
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
check("DG10 Eintrag 1.3 mit gespeicherter Liste: FOXdevs Liste folgt den Untereintraegen (ihre Reihenfolge, was je Dose sonst gespeichert "
      "ist, bleibt, das Geraet ohne Untereintrag faellt weg); die Freigaben fuer 5a gelten genau diesen Dosen; vermerkt fuer die Dienste",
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

for eid in ("DG10_13", "DG10_13_neu", "DG10_12"):
    TE.zentrale_vergessen(eid)
for ordner in ORDNER:
    shutil.rmtree(ordner, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
