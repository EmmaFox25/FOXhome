"""Pruefungen fuer Stufe 6g der Gliederung (15.12.2026): die Flaechen der Solarprognose sind Teile "Sonne".

Bis dahin kamen die Flaechen der Prognose nur aus FOXcores Einrichtung (einmal kopiert, prognose_eigen.einstellung_kopieren); ein neuer
Haushalt ohne FOXcore bekam keine Prognose. Seit 6g legt jeder Haushalt seine Flaechen in HA bei FOXhome an ("Solarflaeche
hinzufuegen", beliebig viele), aendert sie dort ("Neu konfigurieren") oder entfernt sie (HAs eigenes Entfernen eines Untereintrags).
Die Prognose rechnet mit ihnen (prognose_eigen.einstellung_aus_flaechen, geprueft in tests/test_prognose_uebernahme.py, Teil I).

  SO01  Schluessel: Felder, Pflicht, Bereiche, Kennung flaeche_<n>; die Art sonne ist bekannt; die Schluessel der Prognose sind die,
        die ihr Kern liest
  SO02  sonne_pruefen: jede Fehlerart je Feld; nur Flaechen zaehlen als andere; der Name ohne Rand und ohne Gross- und Kleinschreibung;
        die Grenzen der Bereiche gelten noch
  SO03  sonne_teil und sonne_kennung: die kleinste freie Kennung, beim Aendern bleibt sie; Zahlen als float, ein leeres freies Feld faellt
        weg, Zusaetze bleiben; die Maengel nennen genau die Pflichtfelder ausser Bereich
  SO04  flaechen: das Format der Prognose in der Reihenfolge der Teile, ohne Leistung keine Flaeche; der Kern der Prognose liest sie so,
        wie sie eingetragen sind (auch Neigung 0)
  SO05  der Dialog anlegen: das Formular, Fehler mit der Eingabe als Vorschlag, das Anlegen mit der naechsten Kennung; unter 1.2 Abbruch
  SO06  der Dialog aendern: vorgeschlagen das Gespeicherte, die Kennung bleibt, ein leeres Feld faellt weg, Fehler aendern nichts; unter
        1.2 Abbruch
  SO07  der Einrichtungsdialog bietet die Art sonne mit ihrem Dialog, die anderen Arten bleiben
  SO08  Texte deutsch und englisch: Art, Knoepfe, beide Schritte mit genau den Feldern und Hilfen, jede Fehlerart, jeder Abbruch, die
        Ausrichtung erklaert
  SO09  die Einrichtung mit Flaechen: die Prognose bekommt genau die Flaechen der Teile; Diagnose und Maengel kennen die Flaechen

    /opt/homebrew/bin/python3.14 -I -B tests/test_dialog_sonne.py
"""

from __future__ import annotations

import asyncio
import copy
import importlib
import json
import os
import re
import shutil
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

E = importlib.import_module("custom_components.foxhome.kern.einrichtung")
K = importlib.import_module("custom_components.foxhome.kern.prognose")
CF = importlib.import_module("custom_components.foxhome.config_flow")
D = importlib.import_module("custom_components.foxhome.diagnostics")
TE = importlib.import_module("custom_components.foxhome.teile")

ZAHL = 0
FEHLER = []
ORDNER = []
EINTRAEGE = []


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


# Die Flaechen der Pruefung (erfunden): ein Dach nach Suedwesten, eine Huette flach mit Fenster, eine Wand nach Osten
FORM_DACH = {"name": " Dach ", "kwp": 5.2, "neigung": 30, "ausrichtung": 45}
FORM_HUETTE = {"name": "Huette", "kwp": "1.5", "neigung": 0, "ausrichtung": 0, "sonne_ab": 8, "sonne_bis": 15.5}
FORM_WAND = {"name": "Wand", "kwp": 0.8, "neigung": 90, "ausrichtung": -90, "sonne_ab": "", "sonne_bis": 12}
SPEICHER_DACH = E.Teil(E.SPEICHER, "speicher_sensor.probe_dach", "Dach", {"ladestand": "sensor.probe_dach"})

# ---------------------------------------------------------------------------------------------------------------------
# SO01 bis SO04: das Modell
# ---------------------------------------------------------------------------------------------------------------------
check("SO01 die Felder des Dialogs (Leistung, Neigung, Ausrichtung, Fenster) mit Pflicht und Bereichen; Kennung flaeche_<n>; die Art sonne "
      "ist bekannt; je Feld der Schluessel, den der Kern der Prognose liest",
      E.SONNE == "sonne" and E.SONNE in E.ARTEN and E.SONNE_NAME == "name"
      and E.SONNE_FELDER == ("kwp", "neigung", "ausrichtung", "sonne_ab", "sonne_bis")
      and E.SONNE_PFLICHT == ("kwp", "neigung", "ausrichtung")
      and dict(E.SONNE_GRENZEN) == {"kwp": (0.01, 1000.0), "neigung": (0.0, 90.0), "ausrichtung": (-180.0, 180.0),
                                    "sonne_ab": (0.0, 24.0), "sonne_bis": (0.0, 24.0)}
      and E.SONNE_KENNUNG == "flaeche_" and E.SONNE not in E.HOECHSTENS
      and dict(E.SONNE_PROGNOSE) == {"kwp": "installed_kwp", "neigung": "tilt", "ausrichtung": "azimuth", "sonne_ab": "sun_start_hour",
                                     "sonne_bis": "sun_end_hour"},
      f"{E.SONNE_FELDER} {dict(E.SONNE_GRENZEN)} {E.SONNE_PROGNOSE}")
quelle_kern = open(K.__file__, encoding="utf-8").read()
check("SO01 die Schluessel der Prognose stehen so in ihrem Kern (_forecast_config liest sie je Flaeche)",
      all(f'item.get("{s}")' in quelle_kern for _f, s in E.SONNE_PROGNOSE), str(E.SONNE_PROGNOSE))

leer2 = E.sonne_pruefen({}, ())
alle2 = E.sonne_pruefen({"name": "  ", "kwp": 0, "neigung": 90.5, "ausrichtung": "Sued", "sonne_ab": -1, "sonne_bis": 25}, ())
fenster2 = E.sonne_pruefen({**FORM_DACH, "sonne_ab": 14, "sonne_bis": 14}, ())
fenster2b = E.sonne_pruefen({**FORM_DACH, "sonne_ab": 15, "sonne_bis": 9}, ())
fenster2c = E.sonne_pruefen({**FORM_DACH, "sonne_ab": 25, "sonne_bis": 9}, ())
nur_ab2 = E.sonne_pruefen({**FORM_DACH, "sonne_ab": 10}, ())
nur_bis2 = E.sonne_pruefen({**FORM_DACH, "sonne_bis": 10}, ())
teil_dach = E.sonne_teil(FORM_DACH, ())
name2 = E.sonne_pruefen({**FORM_HUETTE, "name": " dACH "}, (teil_dach,))
speicher2 = E.sonne_pruefen({**FORM_HUETTE, "name": "Dach"}, (SPEICHER_DACH,))
grenzen2 = E.sonne_pruefen({"name": "G", "kwp": 0.01, "neigung": 0, "ausrichtung": -180, "sonne_ab": 0, "sonne_bis": 24}, ())
grenzen2b = E.sonne_pruefen({"name": "G", "kwp": 1000, "neigung": 90, "ausrichtung": 180}, ())
wahr2 = E.sonne_pruefen({"name": "W", "kwp": True, "neigung": 30, "ausrichtung": 0}, ())
check("SO02 sonne_pruefen: ohne Eingabe fehlen Name und die drei Pflichtfelder (das Fenster ist frei); jedes Feld ausser Bereich oder ohne "
      "Zahl; ein Fenster mit Anfang nicht vor dem Ende am Ende (nicht, wenn ein Teil schon falsch ist); ein Ende oder ein Anfang allein "
      "geht; ein Name, den eine andere Flaeche hat (ohne Rand und Gross- und Kleinschreibung), nicht, der eines Speichers schon; die "
      "Grenzen selbst gelten; ein Wahrheitswert ist keine Zahl",
      leer2 == {"name": "name_fehlt", "kwp": "fehlt", "neigung": "fehlt", "ausrichtung": "fehlt"}
      and alle2 == {"name": "name_fehlt", "kwp": "ausser_bereich", "neigung": "ausser_bereich", "ausrichtung": "ausser_bereich",
                    "sonne_ab": "ausser_bereich", "sonne_bis": "ausser_bereich"}
      and fenster2 == fenster2b == {"sonne_bis": "bis_vor_ab"} and fenster2c == {"sonne_ab": "ausser_bereich"}
      and nur_ab2 == nur_bis2 == {} and name2 == {"name": "name_vergeben"} and speicher2 == {}
      and grenzen2 == grenzen2b == {} and wahr2 == {"kwp": "ausser_bereich"},
      f"{leer2} {alle2} {fenster2} {fenster2b} {fenster2c} {nur_ab2} {nur_bis2} {name2} {speicher2} {grenzen2} {grenzen2b} {wahr2}")

teil_huette = E.sonne_teil(FORM_HUETTE, (teil_dach, SPEICHER_DACH))
teil_wand = E.sonne_teil(FORM_WAND, (teil_dach, teil_huette))
luecke3 = E.sonne_kennung((teil_huette, teil_wand, SPEICHER_DACH))
alt3 = E.Teil(E.SONNE, "flaeche_7", "Alt", {"kwp": 2.0, "neigung": 10.0, "ausrichtung": 0.0, "sonne_ab": 9.0, "zusatz": "bleibt"})
neu3 = E.sonne_teil({"name": " Alt neu ", "kwp": 3, "neigung": 12, "ausrichtung": 5, "sonne_ab": None}, (teil_dach,), alt=alt3)
check("SO03 sonne_teil: Kennung die kleinste freie Zahl der Flaechen (Speicher zaehlen nicht; eine Luecke wird gefuellt), Titel der Name "
      "ohne Rand, Zahlen als float, ein leeres freies Feld faellt weg; beim Aendern bleiben Kennung und Zusaetze, ein geleertes Feld faellt "
      "weg",
      felder(teil_dach) == ("sonne", "flaeche_1", "Dach", {"kwp": 5.2, "neigung": 30.0, "ausrichtung": 45.0})
      and felder(teil_huette) == ("sonne", "flaeche_2", "Huette", {"kwp": 1.5, "neigung": 0.0, "ausrichtung": 0.0, "sonne_ab": 8.0,
                                                                   "sonne_bis": 15.5})
      and felder(teil_wand) == ("sonne", "flaeche_3", "Wand", {"kwp": 0.8, "neigung": 90.0, "ausrichtung": -90.0, "sonne_bis": 12.0})
      and luecke3 == "flaeche_1" and E.sonne_kennung(()) == "flaeche_1"
      and all(type(v) is float for t in (teil_dach, teil_huette, teil_wand) for v in t.daten.values())
      and felder(neu3) == ("sonne", "flaeche_7", "Alt neu", {"zusatz": "bleibt", "kwp": 3.0, "neigung": 12.0, "ausrichtung": 5.0}),
      f"{teil_dach} {teil_huette} {teil_wand} {luecke3} {neu3}")
H3 = E.Haushalt({}, (teil_dach, SPEICHER_DACH, teil_huette, teil_wand))
schlecht3 = E.Teil(E.SONNE, "flaeche_9", "Schief", {"kwp": 0, "neigung": 30.0, "ausrichtung": 200})
maengel3 = E.maengel(E.Haushalt({}, (teil_dach, schlecht3)))
check("SO03 die Maengel: keine bei guten Flaechen; bei einer schlechten genau die Pflichtfelder ausser Bereich, mit Kennung und Bereich",
      E.maengel(H3) == []
      and maengel3 == ["Sonne flaeche_9: kwp keine Zahl von 0.01 bis 1000: 0", "Sonne flaeche_9: ausrichtung keine Zahl von -180 bis 180: 200"],
      str(maengel3))

fl4 = E.flaechen(H3)
ohne4 = E.flaechen(E.Haushalt({}, (SPEICHER_DACH,)))
null4 = E.flaechen(E.Haushalt({}, (schlecht3, E.Teil(E.SONNE, "flaeche_4", "", {"kwp": 1.0}))))


class _Eintrag:
    def __init__(self, options):
        self.options = options


kern4 = K._forecast_config(_Eintrag({"solar_forecast": {"latitude": 1.0, "longitude": 2.0, "surfaces": fl4}}))
check("SO04 flaechen: je Flaeche mit Leistung id, name und die eingetragenen Felder unter den Schluesseln der Prognose, in der Reihenfolge "
      "der Teile (Speicher zaehlen nicht); ohne Flaeche leer; ohne Leistung ueber 0 keine Flaeche, ohne Titel die Kennung als Name",
      fl4 == [{"id": "flaeche_1", "name": "Dach", "installed_kwp": 5.2, "tilt": 30.0, "azimuth": 45.0},
              {"id": "flaeche_2", "name": "Huette", "installed_kwp": 1.5, "tilt": 0.0, "azimuth": 0.0, "sun_start_hour": 8.0,
               "sun_end_hour": 15.5},
              {"id": "flaeche_3", "name": "Wand", "installed_kwp": 0.8, "tilt": 90.0, "azimuth": -90.0, "sun_end_hour": 12.0}]
      and ohne4 == [] and null4 == [{"id": "flaeche_4", "name": "flaeche_4", "installed_kwp": 1.0}], f"{fl4} {ohne4} {null4}")
check("SO04 der Kern der Prognose liest die Flaechen so, wie sie eingetragen sind: Leistung, Neigung (auch 0), Ausrichtung, das Fenster "
      "(ohne Eintrag offen); die Prognose ist eingerichtet",
      kern4["configured"] is True
      and [(f["id"], f["installed_kwp"], f["tilt"], f["azimuth"], f["sun_start_hour"], f["sun_end_hour"]) for f in kern4["surfaces"]]
      == [("flaeche_1", 5.2, 30.0, 45.0, None, None), ("flaeche_2", 1.5, 0.0, 0.0, 8.0, 15.5), ("flaeche_3", 0.8, 90.0, -90.0, None, 12.0)],
      str(kern4["surfaces"]))

# ---------------------------------------------------------------------------------------------------------------------
# SO05 bis SO07: die Dialoge
# ---------------------------------------------------------------------------------------------------------------------


def eintrag(minor, teile=(), entry_id=None):
    """Ein Eintrag mit leerem Haupteintrag und diesen Teilen (Untereintraege)."""
    e = A.Eintrag(entry_id=entry_id or f"SO_{minor}", options={})
    e.version, e.minor_version = 1, minor
    e.data = E.eintrag_daten(E.Haushalt({}, ()))
    e.subentries = {u.subentry_id: u for u in (A.Untereintrag(data=dict(t.daten), subentry_type=t.art, title=t.titel, unique_id=t.kennung)
                                               for t in teile)}
    return e


def dialog(entry, source="user", subentry_id=None):
    f = CF.SonneDialog()
    f.eintrag, f.source, f.subentry_id = entry, source, subentry_id
    return f


def schema(form):
    return (form.get("data_schema") or {}).get("schema") or {}


def vorschlag(form):
    return (form.get("data_schema") or {}).get("vorschlag")


def konfig(s, feld, wert):
    return getattr(getattr(s.get(feld), "konfig", None), wert, None)


def art(s, feld):
    return type(s.get(feld)).__name__


FORMFELDER = ["name", "kwp", "neigung", "ausrichtung", "sonne_ab", "sonne_bis"]
e5 = eintrag(7, teile=(teil_dach, SPEICHER_DACH))
leer5, _ = versuche(asyncio.run, dialog(e5).async_step_user())
s5 = schema(leer5 or {})
check("SO05 anlegen, leeres Formular: Schritt user mit dem Namen (Text), dann Leistung, Neigung, Ausrichtung und dem Fenster als Zahlfelder "
      "mit Bereich, Schritt und Einheit, ohne Fehler und Vorschlag",
      (leer5 or {}).get("type") == "form" and leer5.get("step_id") == "user" and list(s5) == FORMFELDER and art(s5, "name") == "TextSelector"
      and all(art(s5, f) == "NumberSelector"
              and (konfig(s5, f, "min"), konfig(s5, f, "max"), konfig(s5, f, "step"), konfig(s5, f, "unit_of_measurement"))
              == (*E.SONNE_GRENZEN[f], *CF.SONNE_ZAHLFELD[f]) for f in E.SONNE_FELDER)
      and CF.SONNE_ZAHLFELD == {"kwp": (0.01, "kWp"), "neigung": (1, "°"), "ausrichtung": (1, "°"), "sonne_ab": (0.5, "h"),
                                "sonne_bis": (0.5, "h")}
      and not leer5.get("errors") and vorschlag(leer5) == {}, str(leer5)[:900])
ein5 = {"name": "dach", "kwp": 0, "neigung": 30, "ausrichtung": 0, "sonne_ab": 12, "sonne_bis": 11}
falsch5, _ = versuche(asyncio.run, dialog(e5).async_step_user(dict(ein5)))
gut5, _ = versuche(asyncio.run, dialog(e5).async_step_user(dict(FORM_HUETTE)))
ab5, _ = versuche(asyncio.run, dialog(eintrag(1)).async_step_user(dict(FORM_HUETTE)))
check("SO05 anlegen: eine falsche Eingabe zeigt das Formular mit den Fehlern je Feld und der Eingabe als Vorschlag; eine gute legt den "
      "Untereintrag an: Titel der Name, die naechste freie Kennung, die Daten aus sonne_teil; ein Eintrag unter 1.2 bricht ab",
      (falsch5 or {}).get("type") == "form" and falsch5.get("errors") == {"name": "name_vergeben", "kwp": "ausser_bereich",
                                                                          "sonne_bis": "bis_vor_ab"}
      and vorschlag(falsch5) == ein5
      and gut5 == {"type": "create_entry", "title": "Huette", "unique_id": "flaeche_2",
                   "data": {"kwp": 1.5, "neigung": 0.0, "ausrichtung": 0.0, "sonne_ab": 8.0, "sonne_bis": 15.5}}
      and ab5 == {"type": "abort", "reason": "nicht_bereit"}, f"{falsch5} {gut5} {ab5}")

e6 = eintrag(7, teile=(teil_dach, teil_huette, SPEICHER_DACH))
sid_h = next(sid for sid, u in e6.subentries.items() if u.unique_id == teil_huette.kennung)
sid_d = next(sid for sid, u in e6.subentries.items() if u.unique_id == teil_dach.kennung)
leer6, _ = versuche(asyncio.run, dialog(e6, "reconfigure", sid_h).async_step_reconfigure())
leer6d, _ = versuche(asyncio.run, dialog(e6, "reconfigure", sid_d).async_step_reconfigure())
check("SO06 aendern, Formular: Schritt reconfigure mit denselben Feldern; vorgeschlagen der Titel als Name und jedes gespeicherte Feld "
      "(nichts, was nicht gespeichert ist)",
      (leer6 or {}).get("type") == "form" and leer6.get("step_id") == "reconfigure" and list(schema(leer6)) == FORMFELDER
      and vorschlag(leer6) == {"name": "Huette", "kwp": 1.5, "neigung": 0.0, "ausrichtung": 0.0, "sonne_ab": 8.0, "sonne_bis": 15.5}
      and vorschlag(leer6d) == {"name": "Dach", "kwp": 5.2, "neigung": 30.0, "ausrichtung": 45.0}, f"{leer6} {vorschlag(leer6d)}")


def aendern(eingabe, sid=None, minor=7):
    e = eintrag(minor, teile=(teil_dach, teil_huette, SPEICHER_DACH))
    s = sid or next(k for k, u in e.subentries.items() if u.unique_id == teil_huette.kennung)
    f = dialog(e, "reconfigure", s)
    erg, fehler = versuche(asyncio.run, f.async_step_reconfigure(dict(eingabe)))
    g = getattr(f, "geaendert", None)
    return erg, fehler, None if g is None else {k: g.get(k) for k in ("title", "data")}


a6, fa6, g6 = aendern({"name": " Huette neu ", "kwp": 2, "neigung": 5, "ausrichtung": 10, "sonne_ab": 9})
b6, fb6, gb6 = aendern({"name": "DACH", "kwp": 2, "neigung": 5, "ausrichtung": 10})
c6, fc6, gc6 = aendern({"name": "Huette", "kwp": 2, "neigung": 5, "ausrichtung": 10, "sonne_ab": 16, "sonne_bis": 9})
d6, fd6, gd6 = aendern({"name": "Huette", "kwp": 1.5, "neigung": 0, "ausrichtung": 0})
ab6, _, _ = aendern({"name": "Huette", "kwp": 1, "neigung": 0, "ausrichtung": 0}, minor=1)
check("SO06 aendern: Titel der neue Name, die Daten aus der Eingabe (Zahl als float), ein geleertes Feld faellt weg, die Kennung bleibt "
      "(HA aendert nur Titel und Daten); der Name einer anderen Flaeche und ein Fenster rueckwaerts zeigen das Formular mit der Eingabe, "
      "geaendert wird nichts; der eigene Name geht; unter 1.2 Abbruch",
      a6 == d6 == {"type": "abort", "reason": "reconfigure_successful"}
      and g6 == {"title": "Huette neu", "data": {"kwp": 2.0, "neigung": 5.0, "ausrichtung": 10.0, "sonne_ab": 9.0}}
      and gd6 == {"title": "Huette", "data": {"kwp": 1.5, "neigung": 0.0, "ausrichtung": 0.0}}
      and (b6 or {}).get("errors") == {"name": "name_vergeben"} and vorschlag(b6) == {"name": "DACH", "kwp": 2, "neigung": 5,
                                                                                      "ausrichtung": 10}
      and gb6 is None and (c6 or {}).get("errors") == {"sonne_bis": "bis_vor_ab"} and gc6 is None
      and ab6 == {"type": "abort", "reason": "nicht_bereit"}, f"{g6} {gd6} {b6} {c6} {ab6}")

zusatz6 = E.Teil(E.SONNE, "flaeche_5", "Probe", {"kwp": 1.0, "neigung": 90.0, "ausrichtung": 0.0, "zusatz": "bleibt"})
e6z = eintrag(7, teile=(zusatz6,))
f6z = dialog(e6z, "reconfigure", next(iter(e6z.subentries)))
z6, fz6 = versuche(asyncio.run, f6z.async_step_reconfigure({"name": "Probe", "kwp": 1.2, "neigung": 90, "ausrichtung": 0}))
gz6 = getattr(f6z, "geaendert", None) or {}
check("SO06 aendern: was der Dialog nicht kennt, bleibt im Untereintrag",
      z6 == {"type": "abort", "reason": "reconfigure_successful"} and fz6 is None
      and gz6.get("data") == {"zusatz": "bleibt", "kwp": 1.2, "neigung": 90.0, "ausrichtung": 0.0}, f"{z6} {fz6!r} {gz6.get('data')}")

typen7 = CF.FoxhomeConfigFlow.async_get_supported_subentry_types(eintrag(7))
check("SO07 der Einrichtungsdialog bietet die Art sonne mit ihrem Dialog; Geraet, Wallbox, Speicher und Auto bleiben mit ihren",
      typen7 == {E.GERAET: CF.GeraetDialog, E.WALLBOX: CF.WallboxDialog, E.SPEICHER: CF.SpeicherDialog, E.AUTO: CF.AutoDialog,
                 E.SONNE: CF.SonneDialog}, str(typen7))

# ---------------------------------------------------------------------------------------------------------------------
# SO08: Texte
# ---------------------------------------------------------------------------------------------------------------------
UEBERSETZUNGEN = os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations")
FEHLERARTEN = {"name_fehlt", "name_vergeben", "fehlt", "ausser_bereich", "bis_vor_ab"}
ERKLAERT = {"de": ("Süden", "Osten", "Westen", "Norden"), "en": ("south", "east", "west", "north")}
texte_falsch = {}
for sprache in ("de", "en"):
    with open(os.path.join(UEBERSETZUNGEN, f"{sprache}.json"), encoding="utf-8") as datei:
        ganz = json.load(datei)
    w = ganz.get("config_subentries", {}).get("sonne", {})
    schritte = w.get("step") or {}
    probleme = []
    for name in ("user", "reconfigure"):
        st = schritte.get(name) or {}
        if list(st.get("data") or {}) != FORMFELDER or list(st.get("data_description") or {}) != FORMFELDER:
            probleme.append(f"{name}: Felder")
        if not all(isinstance(x, str) and x.strip() for x in [st.get("title"), st.get("description")]
                   + list((st.get("data") or {}).values()) + list((st.get("data_description") or {}).values())):
            probleme.append(f"{name}: leer")
        if not all(wort in str(st.get("description")) for wort in ERKLAERT[sprache]) \
                or not all(wort in str((st.get("data_description") or {}).get("ausrichtung")) for wort in ERKLAERT[sprache]):
            probleme.append(f"{name}: Ausrichtung")
        if any(re.search(r"\{[a-z_]+\}", str(x)) for x in [st.get("title"), st.get("description")]
               + list((st.get("data") or {}).values()) + list((st.get("data_description") or {}).values())):
            probleme.append(f"{name}: Platzhalter")
    if set(w.get("error") or {}) != FEHLERARTEN or set(w.get("abort") or {}) != {"nicht_bereit", "reconfigure_successful",
                                                                                   "already_configured"}:
        probleme.append(f"Fehler/Abbruch {sorted(w.get('error') or {})} {sorted(w.get('abort') or {})}")
    if not all(isinstance(x, str) and x.strip() for x in list((w.get("error") or {}).values()) + list((w.get("abort") or {}).values())):
        probleme.append("Fehler/Abbruch leer")
    if not (isinstance(w.get("entry_type"), str) and w["entry_type"].strip()) or set(w.get("initiate_flow") or {}) != {"user", "reconfigure"}:
        probleme.append("Art/Start")
    if probleme:
        texte_falsch[sprache] = probleme
check("SO08 Texte deutsch und englisch: config_subentries.sonne mit beiden Schritten (genau die Felder und Hilfen in der Reihenfolge des "
      "Formulars, nichts leer, ohne Platzhalter, die Ausrichtung mit allen vier Himmelsrichtungen erklaert), jeder Fehlerart, die "
      "sonne_pruefen geben kann, jedem Abbruch, Name der Art und Knoepfen",
      not texte_falsch, str(texte_falsch))
fehlerarten_kern = set()
for eingabe in ({}, {"name": "x", "kwp": 0, "neigung": 0, "ausrichtung": 0}, {**FORM_DACH, "sonne_ab": 9, "sonne_bis": 8},
                {**FORM_DACH, "name": "Dach"}):
    fehlerarten_kern |= set(E.sonne_pruefen(eingabe, (teil_dach,)).values())
check("SO08 jede Fehlerart, die die Texte kennen, gibt sonne_pruefen auch", fehlerarten_kern == FEHLERARTEN, str(fehlerarten_kern))

# ---------------------------------------------------------------------------------------------------------------------
# SO09: Einrichtung, Diagnose, Maengel
# ---------------------------------------------------------------------------------------------------------------------


def neuer_hass():
    ordner = tempfile.mkdtemp(prefix="foxhome_dialog_sonne_")
    ORDNER.append(ordner)
    return A.Hass(ordner)


def einrichten(entry):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.SPEICHER, A.AUSSTEHEND):
        liste.clear()
    EINTRAEGE.append(entry.entry_id)
    ok, fehler = versuche(asyncio.run, paket.async_setup_entry(neuer_hass(), entry))
    return ok, fehler, getattr(entry, "runtime_data", None)


ok9, f9, sys9 = einrichten(eintrag(7, teile=(teil_wand, SPEICHER_DACH, teil_dach), entry_id="SO09_mit"))
ok9b, f9b, sys9b = einrichten(eintrag(7, teile=(SPEICHER_DACH,), entry_id="SO09_ohne"))
prognose9 = getattr(sys9, "prognose", None)
check("SO09 die Einrichtung gibt der Prognose genau die Flaechen der Teile in ihrer Reihenfolge; ohne Teil Sonne keine",
      ok9 is True and f9 is None and getattr(prognose9, "_flaechen", None) == E.flaechen(E.Haushalt({}, (teil_wand, teil_dach)))
      and [f["id"] for f in prognose9._flaechen] == ["flaeche_3", "flaeche_1"] and ok9b is True and f9b is None
      and getattr(getattr(sys9b, "prognose", None), "_flaechen", None) == [],
      f"{ok9} {f9!r} {getattr(prognose9, '_flaechen', None)} {ok9b} {f9b!r}")
e9d = eintrag(7, teile=(teil_dach, teil_huette), entry_id="01KEINEIDINDERDIAGNOSE69")  # riegel: erlaubt (erfundene Kennung)
d9, fehler9 = versuche(D.diagnose, e9d)
so9 = [t for t in ((d9 or {}).get("eintrag") or {}).get("teile") or [] if t.get("art") == E.SONNE]
check("SO09 die Diagnose zeigt die Flaechen als Teile mit ihren Zahlen; Maengel keine",
      fehler9 is None and len(so9) == 2 and any(t.get("daten") == dict(teil_huette.daten) for t in so9)
      and (d9 or {}).get("maengel") == [], f"{fehler9!r} {json.dumps(d9, ensure_ascii=False, default=str)[:700]}")

for eid in EINTRAEGE:
    TE.zentrale_vergessen(eid)
for ordner in ORDNER:
    shutil.rmtree(ordner, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
