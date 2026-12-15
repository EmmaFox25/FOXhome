"""Pruefungen fuer Stufe 4d der Gliederung, vierten Teil (11.12.2026): das Auto als Dialog, nur "Neu konfigurieren".

Seit 4c steht das Auto als Untereintrag im Eintrag (aus dem Bestand), aendern liess es sich in HA nicht. Der Betreiber waehlte am 11.12.
Weg 1: nur "Neu konfigurieren". HAs "Neu konfigurieren" am Teil Auto aendert Name und Modell, die Quellen an Auto, Tracker und Handy und
die Ziele, die FOXhome am Auto schaltet oder schreibt; alles Pflicht. Den Rest des Teils (die Kennung der Meldung, die Helfer, Vorlagen und
Merkzettel bis Stufe 5) fragt der Dialog nicht, er bleibt. Anlegen kommt mit Stufe 5: "Auto hinzufuegen" bricht ab. Das Format der Daten
blieb (Eintrag 1.6), also keine Migration. Was nur HA selbst zeigen kann (der Dialog mit HAs Flow-Manager und echtem voluptuous, Pflicht,
das Neuladen, der Rueckweg), prueft werkzeuge/auto_dialog_ha.py in HA.

Seit Stufe 5c2b (12.12.2026) fragt der Dialog als Ziel nur noch den Kalender (bis dahin 8 Ziele: dazu Waechter, Parkplatz, km-Versatz,
Lademodus und die zwei einmaligen Abfahrten, Helfer, die FOXhome schaltete oder schrieb), und die Migration 1.6 -> 1.7
(migration.nach_1_7) nimmt die 45 Saat-Rollen aus dem Untereintrag (DA10, DA11).

Seit Stufe 6f (15.12.2026, Betreiber: "Auto und Flaechen gehoeren dazu") legt "Auto hinzufuegen" ein Auto an (hoechstens eins, nur mit
Wallbox), und Pflicht sind nur Name, Modell und der Ladestand aus der App; jede leere Rolle steht als None im Teil, die Bausteine nehmen
sie als "nicht da" (DA12). Die Attrappe schlaegt seitdem Zustaende wie HA nach: ohne Kennung wirft sie.

  DA01  Schluessel: die Felder des Dialogs (Name, Modell, die 15 Quellen mit ihrer Domaene aus AUTO_GELESEN, das Ziel); das Auto des
        Bestands traegt alle, und was der Dialog nicht kennt, ist genau die Kennung der Meldung und die uebrigen gelesenen Rollen
  DA01  seit 6f: Pflicht sind Name, Modell und App; ein neues Auto heisst wie das der Anlage, seine Meldung wie im Kern
  DA02  auto_pruefen: jede Fehlerart je Feld (fehlt, seit 6f nur fuer die Pflicht; keine_<Domaene>), Name und Modell ohne Rand, nur die
        Felder des Dialogs zaehlen
  DA03  auto_teil: Kennung und Titel bleiben, die Felder aus der Eingabe, alles andere aus dem gespeicherten Teil; keine Maengel; die
        Freigaben folgen den Zielen
  DA04  gelesen wird jede Rolle: ein Auto aus dem Dialog traegt die fuenf Schatten und den Katalog mit den neuen Entitaeten; fehlt
        eine Rolle des Dialogs im Teil, faellt mindestens ein Schatten (darum schreibt das Anlegen jede); seit 6f auch ein Auto nur mit
        der Pflicht
  DA05  der Dialog anlegen (seit 6f): mit Auto schon_da, ohne Wallbox wallbox_fehlt, unter 1.2 nicht_bereit; sonst das Formular,
        Fehler mit der Eingabe als Vorschlag, angelegt mit Kennung auto und Titel FOXcar (bis 6f Abbruch anlegen_spaeter)
  DA06  der Dialog aendern: das Formular (Felder in ihrer Reihenfolge, Text und Entitaeten ihrer Domaene), vorgeschlagen genau das
        Gespeicherte der Felder; Fehler mit der Eingabe als Vorschlag, nichts geaendert; gespeichert nur die Daten (der Titel bleibt);
        unter 1.2 Abbruch nicht_bereit
  DA07  der Einrichtungsdialog bietet die Art auto mit ihrem Dialog (neben den anderen); die Fassung schreibt 1.7 (Stufe 5c2b)
  DA08  Texte deutsch und englisch: Art, Knoepfe, die Schritte user (seit 6f) und reconfigure mit genau den Feldern und Hilfen, jede
        Fehlerart, jeder Abbruch
  DA09  die Einrichtung mit einem Auto aus dem Dialog: FOXcar laeuft, der Ausfuehrer darf die neuen Ziele und nicht mehr die alten
  DA10  nach_1_7 (Stufe 5c2b): genau die Saat-Rollen gehen aus dem Untereintrag des Autos, alles andere bleibt; wiederholbar; ohne Auto nichts
  DA11  async_migrate_entry 1.6 -> 1.7 (das Protokoll sagt es mit dem Befund); 1.7 bleibt; scheitert sie, bleibt 1.6 und laedt
  DA12  ein neues Auto nur mit der Pflicht (seit 6f): das Teil, die Stellen des Fahrtenbuchs (ohne Tracker keine Spur, die Meldung des
        Kerns), die Einrichtung bei laufendem HA (die Starts sofort): jeder Baustein wird bereit, ohne Ausnahme; ohne Kalender keine
        Fahrt im Kalender (kein Fehler) und keine Fahrten fuer die Anzeige

    /opt/homebrew/bin/python3.14 -I -B tests/test_dialog_auto.py
"""

from __future__ import annotations

import asyncio
import importlib
import json
import logging
import os
import shutil
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

E = importlib.import_module("custom_components.foxhome.kern.einrichtung")
MIG = importlib.import_module("custom_components.foxhome.migration")
CF = importlib.import_module("custom_components.foxhome.config_flow")
KAT = importlib.import_module("custom_components.foxhome.katalog")
TE = importlib.import_module("custom_components.foxhome.teile")
U = importlib.import_module("custom_components.foxhome.uebernahme")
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


H0 = E.mit_geraeten(bestand.haushalt(), ())
AUTO0 = H0.eins(E.AUTO)  # das Auto des Bestands (Kennung auto, Titel FOXcar)
QUELLEN_SOLL = ("app", "app_ladestatus", "app_reichweite", "tibber", "auto_ziel", "auto_laedt", "eu_km", "tracker", "bewegung", "zuendung",
                "tempo", "bordspannung", "km_stand", "iphone", "adresse")
# Stufe 5c2b (12.12.2026): nur noch der Kalender; bis dahin dazu Waechter (input_boolean), Parkplatz und km-Versatz (input_number),
# Lademodus (input_select) und die zwei einmaligen Abfahrten (input_boolean)
ZIELE_SOLL = (("kalender", "calendar"),)
ROLLEN = [r for r, _ in E.AUTO_DIALOG]
# die Eingabe der Pruefung: je Rolle eine Entitaet der Probe in ihrer Domaene (kommt im Bestand nicht vor), Name und Modell der Probe
NEU = {"name": "Probeauto", "modell": "Probemodell", **{r: f"{d}.probe_auto_{r}" for r, d in E.AUTO_DIALOG}}
MINIMAL = {"name": "Probeauto", "modell": "Probemodell", "app": "sensor.probe_auto_app"}  # seit Stufe 6f: nur die Pflicht
F_KERN = importlib.import_module("custom_components.foxhome.kern.fahrtenbuch")


def mit_auto(h, auto):
    """Der Haushalt h mit diesem Auto (None: ohne), an der Stelle des bisherigen."""
    teile = [t for t in h.teile if t.art != E.AUTO]
    if auto is not None:
        stelle = next((i for i, t in enumerate(h.teile) if t.art == E.AUTO), 0)
        teile.insert(stelle, auto)
    return E.Haushalt(h.haupt, tuple(teile))


def auto_teil(daten, titel="FOXcar"):
    return E.Teil(E.AUTO, "auto", titel, dict(daten))


def eintrag(minor, auto_daten=None, ohne_auto=False, titel="FOXcar", entry_id=None):
    """Ein Eintrag mit dem Haushalt des Bestands (ohne Geraete) und dem Auto mit auto_daten (ohne Angabe die des Bestands)."""
    auto = None if ohne_auto else auto_teil(AUTO0.daten if auto_daten is None else auto_daten, titel)
    h = mit_auto(H0, auto)
    e = A.Eintrag(entry_id=entry_id or f"DA_{minor}", options={})
    e.version, e.minor_version = 1, minor
    e.data = E.eintrag_daten(h)
    e.subentries = {u.subentry_id: u for u in (A.Untereintrag(data=dict(t.daten), subentry_type=t.art, title=t.titel, unique_id=t.kennung)
                                               for t in E.untereintraege(h))}
    return e


def auto_von(e):
    return next((u for u in e.subentries.values() if u.subentry_type == E.AUTO), None)


def neuer_hass():
    ordner = tempfile.mkdtemp(prefix="foxhome_dialog_auto_")
    ORDNER.append(ordner)
    return A.Hass(ordner)


# ---------------------------------------------------------------------------------------------------------------------
# DA01 bis DA04: das Modell
# ---------------------------------------------------------------------------------------------------------------------
ohne_dialog = set(AUTO0.daten) - set(E.AUTO_FELDER)
check("DA01 die Felder des Dialogs: Name und Modell, die 15 Quellen an Auto, Tracker und Handy (die ersten Rollen von AUTO_GELESEN, mit "
      "ihrer Domaene), seit Stufe 5c2b als Ziel nur der Kalender (wie _AUTO_ZIELE), jede einmal; das Auto des Bestands (Kennung auto, "
      "Titel FOXcar) traegt alle, 31 Rollen; was der Dialog nicht kennt, ist genau die Kennung der Meldung und die uebrigen gelesenen "
      "Rollen (die 12 Vorlagen; bis 5c2b dazu Helfer und Merkzettel)",
      E.AUTO_TEXTE == (E.AUTO_NAME, E.AUTO_MODELL) == ("name", "modell") and E.AUTO_QUELLEN == QUELLEN_SOLL
      and E.AUTO_QUELLEN == tuple(E.AUTO_GELESEN)[:len(QUELLEN_SOLL)]
      and E.AUTO_DIALOG == tuple((r, E.AUTO_GELESEN[r]) for r in QUELLEN_SOLL) + ZIELE_SOLL
      and tuple((r, d) for r, d, _x, _y in E._AUTO_ZIELE) == ZIELE_SOLL
      and E.AUTO_FELDER == ("name", "modell") + QUELLEN_SOLL + tuple(r for r, _ in ZIELE_SOLL) and len(set(E.AUTO_FELDER)) == 18
      and (AUTO0.kennung, AUTO0.titel) == ("auto", "FOXcar") and set(E.AUTO_FELDER) <= set(AUTO0.daten) and len(AUTO0.daten) == 31
      and ohne_dialog == {E.AUTO_MELDUNG} | (set(E.AUTO_GELESEN) - set(QUELLEN_SOLL)) and len(ohne_dialog) == 13,
      f"{E.AUTO_FELDER} {sorted(ohne_dialog)[:8]} {len(ohne_dialog)}")

check("DA01 seit Stufe 6f: Pflicht sind Name, Modell und der Ladestand aus der App (Felder des Dialogs); ein neues Auto heisst wie das "
      "der Anlage (Kennung auto, Titel FOXcar); seine Meldung traegt die Kennung des Kerns",
      E.AUTO_PFLICHT == ("name", "modell", "app") and set(E.AUTO_PFLICHT) <= set(E.AUTO_FELDER)
      and (E.AUTO_KENNUNG, E.AUTO_TITEL) == (AUTO0.kennung, AUTO0.titel) == ("auto", "FOXcar")
      and E.AUTO_MELDUNG_VORGABE == F_KERN.Namen().meldung_id == "fahrtenbuch_ohne_ende",
      f"{E.AUTO_PFLICHT} {E.AUTO_KENNUNG} {E.AUTO_TITEL} {E.AUTO_MELDUNG_VORGABE}")

FAELLE = {
    "leer": ({}, {"name": "fehlt", "modell": "fehlt", "app": "fehlt"}),
    "nur die Pflicht": (MINIMAL, {}),
    "App leer": ({**NEU, "app": ""}, {"app": "fehlt"}),
    "App None": ({**NEU, "app": None}, {"app": "fehlt"}),
    "Name nur Leerzeichen": ({**NEU, "name": "   "}, {"name": "fehlt"}),
    "Modell leer": ({**NEU, "modell": ""}, {"modell": "fehlt"}),
    "Name keine Zeichenkette": ({**NEU, "name": 5}, {"name": "fehlt"}),
    "Name und Modell mit Rand": ({**NEU, "name": " Probeauto ", "modell": " Probemodell "}, {}),
    "App ein Binaersensor": ({**NEU, "app": "binary_sensor.x"}, {"app": "keine_sensor"}),
    "Auto laedt ein Sensor": ({**NEU, "auto_laedt": "sensor.x"}, {"auto_laedt": "keine_binary_sensor"}),
    "Tracker ein Sensor": ({**NEU, "tracker": "sensor.x"}, {"tracker": "keine_device_tracker"}),
    "Handy eine Person": ({**NEU, "iphone": "person.x"}, {"iphone": "keine_device_tracker"}),
    "Kalender ein Schalter-Helfer": ({**NEU, "kalender": "input_boolean.x"}, {"kalender": "keine_calendar"}),
    "Kalender leer": ({**NEU, "kalender": ""}, {}),
    # seit Stufe 5c2b: die frueheren Ziele (Helfer) zaehlen nicht mehr, auch falsch oder leer nicht (ein Teil von 1.6 traegt sie noch)
    "fruehere Ziele zaehlen nicht": ({**NEU, "waechter": "switch.x", "parkplatz_breite": "sensor.x", "lademodus": 5, "vk2_an": ""}, {}),
    "km-Stand None": ({**NEU, "km_stand": None}, {}),
    "Tempo mit Rand": ({**NEU, "tempo": " sensor.x"}, {"tempo": "keine_sensor"}),
    "Tempo ohne Objekt": ({**NEU, "tempo": "sensor."}, {"tempo": "keine_sensor"}),
    "Adresse keine Zeichenkette": ({**NEU, "adresse": 5}, {"adresse": "keine_sensor"}),
    "zwei Fehler zugleich": ({**NEU, "name": "", "eu_km": "switch.x"}, {"name": "fehlt", "eu_km": "keine_sensor"}),
    "Rollen ausserhalb des Dialogs zaehlen nicht": ({**NEU, "ladestand": "switch.x", "meldung": "mit punkt.und leer", "fremd": 1}, {}),
    "gut": (NEU, {}),
}
falsch = {n: (E.auto_pruefen(ein), soll) for n, (ein, soll) in FAELLE.items()}
falsch = {n: v for n, v in falsch.items() if v[0] != v[1]}
check("DA02 auto_pruefen: jede Fehlerart je Feld (fehlt fuer leer, None und nur Leerzeichen, seit Stufe 6f nur bei Name, Modell und "
      "App; keine_<Domaene> fuer jede Domaene des "
      "Dialogs, auch mit Rand, ohne Objekt oder als Zahl); Name und Modell gelten ohne Rand; nur die Felder des Dialogs zaehlen; eine gute "
      "Eingabe gibt keinen Fehler", not falsch, str(falsch)[:1200])

alt3 = auto_teil({**AUTO0.daten, "zusatz": 7}, titel="Umbenannt")
t3, f3 = versuche(E.auto_teil, {**NEU, "name": " Probeauto ", "modell": "Probemodell ", "ladestand": "sensor.neu", "meldung": "neu",
                                "fremd": 1}, alt3)
soll3 = {**AUTO0.daten, "zusatz": 7, **NEU}
h3 = mit_auto(H0, t3) if t3 is not None else H0
f0, fneu = E.freigaben(H0, U.ZUSAETZLICH), E.freigaben(h3, U.ZUSAETZLICH)
ziel_zeilen = [(d, s, AUTO0.daten[r]) for r, _dom, d, s in E._AUTO_ZIELE]
neu_zeilen = [(d, s, NEU[r]) for r, _dom, d, s in E._AUTO_ZIELE]
check("DA03 auto_teil: Art auto, Kennung und Titel des gespeicherten Teils (auch ein umbenannter Titel bleibt); die Felder aus der Eingabe "
      "(Name und Modell ohne Rand), alles andere aus dem gespeicherten Teil (die Kennung der Meldung, die Helfer, ein fremder Schluessel), "
      "nichts Fremdes aus der Eingabe; der Haushalt damit ohne Maengel; die Freigaben nehmen die neuen Ziele statt der alten (gleich viele)",
      f3 is None and t3 is not None and (t3.art, t3.kennung, t3.titel) == (E.AUTO, "auto", "Umbenannt") and dict(t3.daten) == soll3
      and "fremd" not in t3.daten and E.maengel(h3) == [] and E.maengel(H0) == []
      and all(z in f0.erlaubt and z not in fneu.erlaubt for z in ziel_zeilen) and all(z in fneu.erlaubt for z in neu_zeilen)
      and len(fneu.erlaubt) == len(f0.erlaubt) and fneu.handys == f0.handys,
      f"{f3!r} {None if t3 is None else (t3.art, t3.kennung, t3.titel, sorted(set(t3.daten) ^ set(soll3)))} {E.maengel(h3)[:3]} "
      f"{len(fneu.erlaubt)} {len(f0.erlaubt)}")

t3b, f3b = versuche(E.auto_teil, {**NEU, "tracker": "", "kalender": None, "tibber": None}, alt3)
check("DA03 seit Stufe 6f: eine geleerte Rolle steht beim Aendern als None im Teil, alles andere wie oben; der Haushalt damit ohne Maengel",
      f3b is None and t3b is not None and dict(t3b.daten) == {**soll3, "tracker": None, "kalender": None, "tibber": None}
      and E.maengel(mit_auto(H0, t3b)) == [], f"{f3b!r} {None if t3b is None else sorted(k for k in set(t3b.daten) | set(soll3) if t3b.daten.get(k) != soll3.get(k))}")

h4 = mit_auto(H0, E.auto_teil(NEU, AUTO0))
gelaufen4 = {m: versuche(s.stellen, h4) for m, s in SCHATTEN.items()}
kat4, kat4_fehler = versuche(KAT.katalog, h4)
text4 = " ".join(repr(s) for s, _ in gelaufen4.values())
gegen4 = {}
for rolle in E.AUTO_FELDER:
    ohne = mit_auto(H0, auto_teil({k: v for k, v in E.auto_teil(NEU, AUTO0).daten.items() if k != rolle}))
    gegen4[rolle] = [m for m, s in SCHATTEN.items() if isinstance(versuche(s.stellen, ohne)[1], KeyError)]
h4m = mit_auto(H0, E.auto_teil(MINIMAL))
gelaufen4m = {m: versuche(s.stellen, h4m) for m, s in SCHATTEN.items()}
kat4m, kat4m_fehler = versuche(KAT.katalog, h4m)
check("DA04 seit Stufe 6f: ein neues Auto nur mit der Pflicht traegt die fuenf Schatten und den Katalog (ohne Ausnahme)",
      all(f is None for _, f in gelaufen4m.values()) and kat4m_fehler is None and kat4m,
      f"{ {m: repr(f) for m, (_, f) in gelaufen4m.items() if f} } {kat4m_fehler!r}")
check("DA04 gelesen wird jede Rolle: ein Auto aus dem Dialog traegt die fuenf Schatten und den Katalog (ohne Ausnahme), und die "
      "Schatten nehmen jede neue Entitaet und den neuen Namen; fehlt eine Rolle des Dialogs im Teil, faellt mindestens ein Schatten "
      "(KeyError)",
      all(f is None for _, f in gelaufen4.values()) and kat4_fehler is None and kat4
      and all(f"probe_auto_{r}" in text4 for r in ROLLEN) and "Probeauto" in text4 and "Probemodell" in text4
      and all(gegen4[r] for r in E.AUTO_FELDER),
      f"{ {m: repr(f) for m, (_, f) in gelaufen4.items() if f} } {kat4_fehler!r} "
      f"{[r for r in ROLLEN if f'probe_auto_{r}' not in text4]} {[r for r in E.AUTO_FELDER if not gegen4[r]]}")

# ---------------------------------------------------------------------------------------------------------------------
# DA05 bis DA08: die Dialoge und ihre Texte
# ---------------------------------------------------------------------------------------------------------------------


def dialog(entry, source="user", subentry_id=None):
    f = CF.AutoDialog()
    f.eintrag, f.source, f.subentry_id = entry, source, subentry_id
    return f


def schema(form):
    return (form.get("data_schema") or {}).get("schema") or {}


def vorschlag(form):
    return (form.get("data_schema") or {}).get("vorschlag")


def konfig(s, feld, wert):
    """Ein Wert der Konfiguration einer Auswahl im Schema (None, wenn es ihn nicht gibt: eine Mutation soll fallen, nicht abstuerzen)."""
    return getattr(getattr(s.get(feld), "konfig", None), wert, None)


def eintrag_aus(h, minor, entry_id):
    """Ein Eintrag mit dem Haushalt h (seit Stufe 6f, etwa ohne Wallbox)."""
    e = A.Eintrag(entry_id=entry_id, options={})
    e.version, e.minor_version = 1, minor
    e.data = E.eintrag_daten(h)
    e.subentries = {u.subentry_id: u for u in (A.Untereintrag(data=dict(t.daten), subentry_type=t.art, title=t.titel, unique_id=t.kennung)
                                               for t in E.untereintraege(h))}
    return e


e5 = eintrag(MIG.NEBENVERSION)
schon5, fs5 = versuche(asyncio.run, dialog(e5).async_step_user())
schon5b, _ = versuche(asyncio.run, dialog(e5).async_step_user(dict(NEU)))
e5o = eintrag(MIG.NEBENVERSION, ohne_auto=True)
leer5, fl5 = versuche(asyncio.run, dialog(e5o).async_step_user())
s5 = schema(leer5 or {})
ein5 = {**MINIMAL, "app": "", "tracker": "sensor.x"}
falsch5, ff5 = versuche(asyncio.run, dialog(e5o).async_step_user(dict(ein5)))
gut5, fg5 = versuche(asyncio.run, dialog(e5o).async_step_user({**MINIMAL, "name": " Probeauto ", "tracker": "", "kalender": None}))
h5w = E.Haushalt(H0.haupt, tuple(t for t in H0.teile if t.art not in (E.AUTO, E.WALLBOX)))
wb5, fw5 = versuche(asyncio.run, dialog(eintrag_aus(h5w, MIG.NEBENVERSION, "DA05_ohne_box")).async_step_user(dict(MINIMAL)))
alt5, fa5 = versuche(asyncio.run, dialog(eintrag(1, ohne_auto=True)).async_step_user(dict(MINIMAL)))
check("DA05 anlegen (HAs \"Auto hinzufuegen\", seit Stufe 6f): gibt es ein Auto, Abbruch schon_da, auch mit einer Eingabe; ohne Wallbox "
      "wallbox_fehlt; unter 1.2 nicht_bereit; sonst das Formular user mit den Feldern des Dialogs (ohne Vorschlag und Fehler); eine "
      "falsche Eingabe zeigt es mit den Fehlern und der Eingabe als Vorschlag; eine gute legt das Auto an: Titel FOXcar, Kennung auto, "
      "die Daten aus auto_teil ohne gespeichertes Teil",
      schon5 == schon5b == {"type": "abort", "reason": "schon_da"}
      and fl5 is None and (leer5 or {}).get("type") == "form" and leer5.get("step_id") == "user" and list(s5) == list(E.AUTO_FELDER)
      and all(type(s5[r]).__name__ == "EntitySelector" and konfig(s5, r, "domain") == d for r, d in E.AUTO_DIALOG)
      and not leer5.get("errors") and vorschlag(leer5) == {}
      and (falsch5 or {}).get("errors") == {"app": "fehlt", "tracker": "keine_device_tracker"} and vorschlag(falsch5) == ein5
      and gut5 == {"type": "create_entry", "title": "FOXcar", "unique_id": "auto", "data": dict(E.auto_teil(MINIMAL).daten)}
      and wb5 == {"type": "abort", "reason": "wallbox_fehlt"} and alt5 == {"type": "abort", "reason": "nicht_bereit"},
      f"{schon5} {fs5!r} {leer5} {fl5!r} {falsch5} {gut5} {fg5!r} {wb5} {fw5!r} {alt5} {fa5!r}"[:1500])

e6 = eintrag(MIG.NEBENVERSION, auto_daten={**AUTO0.daten, "zusatz": 7})
sid6 = auto_von(e6).subentry_id
leer6, fl6 = versuche(asyncio.run, dialog(e6, "reconfigure", sid6).async_step_reconfigure())
s6 = schema(leer6 or {})
check("DA06 aendern, Formular: Schritt reconfigure mit den Feldern in der Reihenfolge von AUTO_FELDER; Name und Modell Text, jede Rolle eine "
      "Entitaet ihrer Domaene; vorgeschlagen genau das Gespeicherte dieser Felder (nichts von den Helfern, der Meldung oder Fremdem); ohne "
      "Fehler",
      fl6 is None and (leer6 or {}).get("type") == "form" and leer6.get("step_id") == "reconfigure" and list(s6) == list(E.AUTO_FELDER)
      and all(type(s6[k]).__name__ == "TextSelector" and konfig(s6, k, "type") is None for k in E.AUTO_TEXTE)
      and all(type(s6[r]).__name__ == "EntitySelector" and konfig(s6, r, "domain") == d for r, d in E.AUTO_DIALOG)
      and vorschlag(leer6) == {k: AUTO0.daten[k] for k in E.AUTO_FELDER} and not leer6.get("errors"),
      f"{fl6!r} {(leer6 or {}).get('step_id')} {list(s6)[:5]} {sorted(set(vorschlag(leer6 or {}) or {}) ^ set(E.AUTO_FELDER))}")


def aendern(eingabe, minor=None):
    e = eintrag(MIG.NEBENVERSION if minor is None else minor, auto_daten={**AUTO0.daten, "zusatz": 7})
    f = dialog(e, "reconfigure", auto_von(e).subentry_id)
    erg, fehler = versuche(asyncio.run, f.async_step_reconfigure(dict(eingabe)))
    return erg, fehler, getattr(f, "geaendert", None)


ein6 = {**NEU, "name": "  ", "tracker": "sensor.x"}
falsch6, ff6, gf6 = aendern(ein6)
gut6, fg6, gg6 = aendern({**NEU, "name": " Probeauto "})
ab6, fa6, ga6 = aendern(NEU, minor=1)
check("DA06 aendern: eine falsche Eingabe zeigt das Formular mit den Fehlern je Feld und der Eingabe als Vorschlag, geaendert wird nichts; "
      "eine gute speichert die Daten aus auto_teil (die Felder neu, Name ohne Rand, Helfer, Meldung und Fremdes bleiben), den Titel nicht "
      "(er bleibt), und HAs Abbruch reconfigure_successful; ein Eintrag unter 1.2 bricht ab (nicht_bereit)",
      ff6 is None and (falsch6 or {}).get("type") == "form" and falsch6.get("errors") == {"name": "fehlt", "tracker": "keine_device_tracker"}
      and vorschlag(falsch6) == ein6 and gf6 is None
      and fg6 is None and gut6 == {"type": "abort", "reason": "reconfigure_successful"} and (gg6 or {}).get("title") is None
      and (gg6 or {}).get("data") == {**AUTO0.daten, "zusatz": 7, **NEU}
      and fa6 is None and ab6 == {"type": "abort", "reason": "nicht_bereit"} and ga6 is None,
      f"{ff6!r} {falsch6} {fg6!r} {gut6} {None if gg6 is None else (gg6.get('title'), sorted(set(gg6.get('data') or {}) ^ set(AUTO0.daten)))} "
      f"{ab6}")

typen7 = CF.FoxhomeConfigFlow.async_get_supported_subentry_types(e5)
typen7_12 = CF.FoxhomeConfigFlow.async_get_supported_subentry_types(eintrag(2))
check("DA07 der Einrichtungsdialog bietet die Art auto mit AutoDialog neben geraet, wallbox, speicher und (seit 6g) sonne (auch fuer einen "
      "aelteren Eintrag; "
      "HA merkt sich die Arten beim Laden); AutoDialog kann aendern (HAs supports_reconfigure); der Dialog selbst aendert das Format nicht "
      "(4d), seit Stufe 5c2b schreibt die Fassung 1.7 (die Saat-Rollen sind weg, DA10)",
      typen7 == {E.GERAET: CF.GeraetDialog, E.WALLBOX: CF.WallboxDialog, E.SPEICHER: CF.SpeicherDialog, E.AUTO: CF.AutoDialog,
                 E.SONNE: CF.SonneDialog}
      and typen7_12 == typen7 and hasattr(CF.AutoDialog, "async_step_reconfigure") and hasattr(CF.AutoDialog, "async_step_user")
      and CF.FoxhomeConfigFlow.MINOR_VERSION == MIG.NEBENVERSION == MIG.NEBENVERSION_SAAT == 7 and MIG.NEBENVERSION_NETZ == 6,
      f"{typen7} {CF.FoxhomeConfigFlow.MINOR_VERSION} {MIG.NEBENVERSION}")

UEBERSETZUNGEN = os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations")  # FOXHOME_DIR: die Kopie der Mutationsprobe
FEHLERARTEN = {"fehlt"} | {f"keine_{d}" for _, d in E.AUTO_DIALOG}
texte_falsch = {}
for sprache in ("de", "en"):
    with open(os.path.join(UEBERSETZUNGEN, f"{sprache}.json"), encoding="utf-8") as datei:
        w = json.load(datei).get("config_subentries", {}).get("auto", {})
    schritte = w.get("step") or {}
    probleme = []
    if set(schritte) != {"user", "reconfigure"}:
        probleme.append(f"Schritte {sorted(schritte)}")
    alle = [w.get("entry_type")] + list((w.get("error") or {}).values()) + list((w.get("abort") or {}).values()) \
        + list((w.get("initiate_flow") or {}).values())
    for st in (schritte.get("user") or {}, schritte.get("reconfigure") or {}):
        if list(st.get("data") or {}) != list(E.AUTO_FELDER) or list(st.get("data_description") or {}) != list(E.AUTO_FELDER):
            probleme.append("Felder")
        alle += ([st.get("title"), st.get("description")] + list((st.get("data") or {}).values())
                 + list((st.get("data_description") or {}).values()))
    if not all(isinstance(x, str) and x.strip() for x in alle):
        probleme.append("leer")
    if any("{" in x or "}" in x for x in alle if isinstance(x, str)):
        probleme.append("Platzhalter")
    if set(w.get("error") or {}) != FEHLERARTEN:
        probleme.append(f"Fehler {sorted(set(w.get('error') or {}) ^ FEHLERARTEN)}")
    if set(w.get("abort") or {}) != {"nicht_bereit", "schon_da", "wallbox_fehlt", "reconfigure_successful"}:
        probleme.append(f"Abbruch {sorted(w.get('abort') or {})}")
    if set(w.get("initiate_flow") or {}) != {"user", "reconfigure"}:
        probleme.append("Start")
    if probleme:
        texte_falsch[sprache] = probleme
check("DA08 Texte deutsch und englisch (config_subentries.auto): Name der Art, die Knoepfe Hinzufuegen und Aendern, die Schritte user "
      "(seit Stufe 6f) und reconfigure mit Titel, Beschreibung und genau den Feldern und Hilfen in der Reihenfolge des Formulars; jede "
      "Fehlerart, die "
      "auto_pruefen geben kann, und jeder Abbruch des Dialogs; nichts leer, kein Platzhalter",
      not texte_falsch, str(texte_falsch))

# ---------------------------------------------------------------------------------------------------------------------
# DA09: die Einrichtung
# ---------------------------------------------------------------------------------------------------------------------


def einrichten(entry):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.SPEICHER, A.AUSSTEHEND):
        liste.clear()
    EINTRAEGE.append(entry.entry_id)
    ok, fehler = versuche(asyncio.run, paket.async_setup_entry(neuer_hass(), entry))
    return ok, fehler, getattr(entry, "runtime_data", None)


def erlaubt(system):
    return getattr(getattr(getattr(system, "ausfuehrer", None), "freigaben", None), "erlaubt", None) or frozenset()


ok9, f9, sys9 = einrichten(eintrag(MIG.NEBENVERSION, auto_daten=E.auto_teil(NEU, AUTO0).daten, entry_id="DA09_neu"))
ok9b, f9b, sys9b = einrichten(eintrag(MIG.NEBENVERSION, entry_id="DA09_bestand"))
check("DA09 die Einrichtung mit einem Auto aus dem Dialog (Eintrag 1.7): geladen, FOXcar laeuft (Schatten, Laden, Fahrtenbuch, Meldungen), "
      "der Ausfuehrer darf die neuen Ziele und nicht die alten; mit dem Auto des Bestands umgekehrt",
      ok9 is True and f9 is None and all(getattr(sys9, n, None) is not None for n in ("schatten", "laden", "fahrtenbuch", "meldungen"))
      and all(z in erlaubt(sys9) and z not in erlaubt(sys9b) for z in neu_zeilen)
      and all(z in erlaubt(sys9b) and z not in erlaubt(sys9) for z in ziel_zeilen) and ok9b is True and f9b is None,
      f"{ok9} {f9!r} {[n for n in ('schatten', 'laden', 'fahrtenbuch', 'meldungen') if getattr(sys9, n, None) is None]} "
      f"{len(erlaubt(sys9))} {len(erlaubt(sys9b))} {ok9b} {f9b!r}")

# ---------------------------------------------------------------------------------------------------------------------
# DA10 und DA11: die Migration 1.6 -> 1.7 (Stufe 5c2b, 12.12.2026)
# ---------------------------------------------------------------------------------------------------------------------
# ein Auto wie bis 5c2b: der heutige Teil und die 45 Saat-Rollen (je eine Probe-Entitaet), dazu ein fremder Schluessel
SAAT_ALT = {r: f"input_text.probe_saat_{r}" for r in MIG.SAAT_ROLLEN}
EINST = importlib.import_module("custom_components.foxhome.foxcar_einstellungen")
check("DA10 die Saat-Rollen: 45, jede einmal; keine ist ein Feld des Dialogs, eine gelesene Rolle (Quelle oder Vorlage), die Meldung, Name "
      "oder Modell; dabei die 12 Einstellungen von 5c; zusammen mit dem heutigen Auto des Bestands genau die 76 Rollen von 1.6",
      len(MIG.SAAT_ROLLEN) == len(set(MIG.SAAT_ROLLEN)) == 45
      and not set(MIG.SAAT_ROLLEN) & (set(E.AUTO_FELDER) | set(E.AUTO_GELESEN) | {E.AUTO_MELDUNG, E.AUTO_NAME, E.AUTO_MODELL})
      and set(EINST.FELDER) <= set(MIG.SAAT_ROLLEN) and not set(MIG.SAAT_ROLLEN) & set(AUTO0.daten)
      and len(set(AUTO0.daten) | set(MIG.SAAT_ROLLEN)) == 76,
      f"{len(MIG.SAAT_ROLLEN)} {sorted(set(MIG.SAAT_ROLLEN) & (set(E.AUTO_FELDER) | set(E.AUTO_GELESEN)))}")


def migriere_1_7(e):
    hass = neuer_hass()
    reihe = []
    echt = hass.config_entries.async_update_subentry

    def huelle(entry, untereintrag, **aenderung):
        reihe.append((untereintrag.subentry_type, sorted(aenderung)))
        return echt(entry, untereintrag, **aenderung)

    hass.config_entries.async_update_subentry = huelle
    befund, fehler = versuche(MIG.nach_1_7, hass, e)
    return befund, fehler, reihe


def teile_ohne_auto(e):
    return sorted((u.subentry_type, u.unique_id, u.title, repr(sorted(dict(u.data).items()))) for u in e.subentries.values()
                  if u.subentry_type != E.AUTO)


e10 = eintrag(6, auto_daten={**AUTO0.daten, **SAAT_ALT, "zusatz": 7}, titel="Umbenannt")
andere10 = teile_ohne_auto(e10)
b10, f10, r10 = migriere_1_7(e10)
nach10 = auto_von(e10)
b10b, f10b, r10b = migriere_1_7(e10)
e10o = eintrag(6, ohne_auto=True)
b10o, f10o, r10o = migriere_1_7(e10o)
e10h = eintrag(6, auto_daten={**AUTO0.daten, "waechter": SAAT_ALT["waechter"], "km_versatz": SAAT_ALT["km_versatz"]})
b10h, f10h, _ = migriere_1_7(e10h)
check("DA10 nach_1_7: aus dem Untereintrag des Autos gehen genau die Saat-Rollen (45 gezaehlt), in einem Schritt nur an den Daten; der "
      "heutige Teil, ein fremder Schluessel, Titel und Kennung bleiben, die anderen Teile auch; die Nebenversion setzt erst "
      "async_migrate_entry; ein zweiter Lauf aendert nichts; ohne Auto nichts; ein Auto mit nur einigen zaehlt nur sie",
      f10 is None and b10 == {"autos": 1, "weg": 45} and r10 == [(E.AUTO, ["data"])] and nach10 is not None
      and dict(nach10.data) == {**AUTO0.daten, "zusatz": 7} and (nach10.title, nach10.unique_id) == ("Umbenannt", "auto")
      and teile_ohne_auto(e10) == andere10 and e10.minor_version == 6
      and f10b is None and b10b == {"autos": 1, "weg": 0} and r10b == []
      and f10o is None and b10o == {"autos": 0, "weg": 0} and r10o == []
      and f10h is None and b10h == {"autos": 1, "weg": 2} and dict(auto_von(e10h).data) == dict(AUTO0.daten),
      f"{b10} {f10!r} {r10} {None if nach10 is None else sorted(set(nach10.data) ^ set(AUTO0.daten))} {b10b} {r10b} {b10o} {b10h}")


class _Saetze(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.saetze = []

    def emit(self, satz):
        self.saetze.append(satz)


def migrieren(e):
    protokoll = _Saetze()
    logger = logging.getLogger("custom_components.foxhome")
    stufe, logger.level = logger.level, logging.DEBUG
    logger.addHandler(protokoll)
    try:
        ok, fehler = versuche(asyncio.run, paket.async_migrate_entry(neuer_hass(), e))
    finally:
        logger.removeHandler(protokoll)
        logger.setLevel(stufe)
    return ok, fehler, protokoll.saetze


def ohne_saat(saetze):
    # kein Satz nennt eine Probe-Entitaet, keiner traegt eine Ausnahme
    return not any("probe_saat" in s.getMessage() or "Probe" in s.getMessage() or s.exc_info for s in saetze)


e11 = eintrag(6, auto_daten={**AUTO0.daten, **SAAT_ALT})
ok11, f11, p11 = migrieren(e11)
e11b = eintrag(7, auto_daten={**AUTO0.daten, **SAAT_ALT})
vor11b = dict(auto_von(e11b).data)
ok11b, f11b, p11b = migrieren(e11b)
check("DA11 async_migrate_entry 1.6 -> 1.7: die Saat-Rollen sind weg, das Protokoll sagt es mit dem Befund (ohne Entitaet, ohne Warnung); "
      "ein Eintrag 1.7 bleibt, wie er ist (auch mit liegengebliebenen Rollen), ohne Satz im Protokoll",
      ok11 is True and f11 is None and e11.minor_version == 7 and dict(auto_von(e11).data) == dict(AUTO0.daten)
      and any("1.7" in s.getMessage() and "'weg': 45" in s.getMessage() for s in p11)
      and not [s for s in p11 if s.levelno >= logging.WARNING] and ohne_saat(p11)
      and ok11b is True and f11b is None and e11b.minor_version == 7 and dict(auto_von(e11b).data) == vor11b and p11b == [],
      f"{ok11} {f11!r} {e11.minor_version} {[s.getMessage()[:140] for s in p11]} {e11b.minor_version} {len(p11b)}")

echt_1_7 = MIG.nach_1_7


def nach_1_7_wirft(hass, entry):
    raise RuntimeError("Probe: " + ",".join(SAAT_ALT.values()))


MIG.nach_1_7 = nach_1_7_wirft
try:
    e11x = eintrag(6, auto_daten={**AUTO0.daten, **SAAT_ALT})
    vor11x = dict(auto_von(e11x).data)
    ok11x, f11x, p11x = migrieren(e11x)
finally:
    MIG.nach_1_7 = echt_1_7
fehler11x = [s for s in p11x if s.levelno >= logging.ERROR]
check("DA11 scheitert die Migration auf 1.7, bleibt der Eintrag 1.6 mit seinen Rollen und laedt (die Rollen liest keiner mehr); das "
      "Protokoll nennt die Art der Ausnahme, nicht sie selbst",
      ok11x is True and f11x is None and e11x.minor_version == 6 and dict(auto_von(e11x).data) == vor11x and len(fehler11x) == 1
      and "1.7" in fehler11x[0].getMessage() and "RuntimeError" in fehler11x[0].getMessage() and ohne_saat(p11x),
      f"{ok11x} {f11x!r} {[(s.levelname, s.getMessage()[:120], bool(s.exc_info)) for s in p11x]}")

# ---------------------------------------------------------------------------------------------------------------------
# DA12: ein neues Auto nur mit der Pflicht (Stufe 6f, 15.12.2026)
# ---------------------------------------------------------------------------------------------------------------------
SF = SCHATTEN["schatten_fahrtenbuch"]
neu12 = E.auto_teil(MINIMAL)
h12 = mit_auto(H0, neu12)
st12, fst12 = versuche(SF.stellen, h12)
st12b, fst12b = versuche(SF.stellen, mit_auto(H0, auto_teil({**neu12.daten, E.AUTO_MELDUNG: None})))
check("DA12 ein neues Auto nur mit der Pflicht: Kennung auto, Titel FOXcar; jede gelesene Rolle, der Kalender und die Meldung stehen im "
      "Teil, leer als None, die Meldung mit der Kennung des Kerns; keine Maengel. Das Fahrtenbuch liest ohne Tracker keine Spur, nimmt "
      "keine leere Entitaet in die Spur, hat keinen Kalender und meldet mit der Kennung des Kerns, auch wenn das Teil keine traegt",
      (neu12.kennung, neu12.titel) == ("auto", "FOXcar")
      and set(neu12.daten) == set(E.AUTO_GELESEN) | {E.AUTO_KALENDER, E.AUTO_MELDUNG, E.AUTO_NAME, E.AUTO_MODELL}
      and {k for k, v in neu12.daten.items() if v is not None} == {"name", "modell", "app", "meldung"}
      and neu12.daten[E.AUTO_MELDUNG] == E.AUTO_MELDUNG_VORGABE and E.maengel(h12) == []
      and fst12 is None and st12.spur_attribute == {} and st12.spur_dauer == {} and st12.kalender is None and None not in st12.spur_ids
      and st12.namen.meldung_id == E.AUTO_MELDUNG_VORGABE and fst12b is None and st12b.namen.meldung_id == E.AUTO_MELDUNG_VORGABE,
      f"{neu12} {fst12!r} {fst12b!r} {None if st12 is None else (st12.spur_attribute, st12.spur_dauer, st12.kalender, st12.spur_ids)}"[:1500])


def einrichten_laufend(entry):
    """Wie einrichten, aber bei laufendem HA (die Integration kommt dazu oder laedt neu): HA ruft dann jeden Start sofort
    (helpers/start.py); die Attrappe merkt sie nur vor, hier laufen sie gleich danach, dazu die Entitaeten."""
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.SPEICHER, A.AUSSTEHEND):
        liste.clear()
    EINTRAEGE.append(entry.entry_id)
    hass = neuer_hass()
    hass.state = A.CoreState.running
    ok, fehler = versuche(asyncio.run, paket.async_setup_entry(hass, entry))
    for x in list(hass.entitaeten) if fehler is None else ():
        fehler = fehler or versuche(asyncio.run, x.async_added_to_hass())[1]
    for start in list(A.STARTS) if fehler is None else ():
        fehler = fehler or versuche(start, hass)[1]
    return ok, fehler, hass, getattr(entry, "runtime_data", None)


ok12, f12, hass12, sys12 = einrichten_laufend(eintrag(MIG.NEBENVERSION, auto_daten=neu12.daten, entry_id="DA12_neu"))
bereit12 = {n: getattr(getattr(sys12, n, None), "bereit", None) for n in ("schatten", "meldungen", "laden", "fahrtenbuch")}
check("DA12 die Einrichtung mit diesem Auto bei laufendem HA (die Starts gleich nach der Einrichtung): ohne Ausnahme, und jeder Baustein "
      "von FOXcar wird bereit (Ladestand, Anzeige und Meldungen, Laden, Fahrtenbuch)",
      ok12 is True and f12 is None and all(v is True for v in bereit12.values()), f"{ok12} {f12!r} {bereit12}")
fb12, me12 = getattr(sys12, "fahrtenbuch", None), getattr(sys12, "meldungen", None)
aufruf12 = F_KERN.Aufruf(zeit=0.0, quelle="probe", art="kalender", ziel="fahrt", daten=json.dumps({"summary": "Probefahrt"}))
_, fk12 = versuche(fb12._ausfuehren, aufruf12) if fb12 is not None else (None, "kein Fahrtenbuch")
_, fm12 = versuche(asyncio.run, me12._fahrtenbuch_lesen(0.0)) if me12 is not None else (None, "keine Meldungen")
kalender12 = [a for a in hass12.services.echte_aufrufe() if a[0][0] == "calendar"]
check("DA12 ohne Kalender traegt das Fahrtenbuch keine Fahrt ein: gezaehlt als ohne Kalender, nicht als Fehler (kein Problem, kein "
      "Dienst); die Anzeige liest keine Fahrten und meldet keinen Fehler",
      fk12 is None and fm12 is None and fb12.ohne_kalender == 1 and fb12.nicht_gerufen == 0 and fb12.probleme() == 0
      and fb12.anzeige().get("ohne_kalender") == 1 and not kalender12 and me12.fahrten == () and me12.fahrten_fehler is None,
      f"{fk12!r} {fm12!r} {getattr(fb12, 'ohne_kalender', None)} {getattr(fb12, 'nicht_gerufen', None)} {kalender12} "
      f"{getattr(me12, 'fahrten', None)} {getattr(me12, 'fahrten_fehler', None)}")

for eid in EINTRAEGE:
    TE.zentrale_vergessen(eid)
for ordner in ORDNER:
    shutil.rmtree(ordner, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
