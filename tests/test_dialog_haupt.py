"""Stufe 4d, fuenfter Teil, zweiter Abschnitt (11.12.2026): der Haupteintrag als Dialog (HAs "Neu konfigurieren" am Eintrag FOXhome).

Was es im Haus genau einmal gibt, steht seit 4c in den Daten des Eintrags (der Haupteintrag): die Handys, der Pfad des Dashboards, was
FOXhome nur liest (Netzzaehler, Wetter, Aussentemperatur, Anwesenheit) und die Preise des Verlaufs. Bis hier aenderte ihn nur die
Migration; jetzt aendert ihn der Betreiber mit "Neu konfigurieren" (config_flow.FoxhomeConfigFlow.async_step_reconfigure), geprueft im
Kern (einrichtung.haupt_pruefen, haupt_daten). Das Format der Daten bleibt (Eintrag 1.5), also keine Migration.

DH01 bis DH04: das Modell (Felder, Pruefung, Daten, der Rundweg mit dem Bestand)
DH05 bis DH08: der Dialog (Formular, Speichern, Fehler, Abbruch unter 1.2)
DH09 und DH10: die Texte und das Neuladen (nur der Zuhoerer der Einstellungen laedt neu; HAs async_update_reload_and_abort meldet ab
HA 2026.12 einen Fehler, wenn der Eintrag einen Zuhoerer hat)

Aufruf: python3 -I tests/test_dialog_haupt.py (von run_all.py gesammelt). Eine Zeile FEHLER je verfehlter Zusicherung.
"""

from __future__ import annotations

import ast
import asyncio
import copy
import importlib
import json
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
H0 = E.mit_geraeten(bestand.haushalt(), ())
DATEN0 = E.eintrag_daten(H0)
# seit 0.22.1 gleich unter der Netzleistung der Schalter fuer ihr Vorzeichen (E.NETZ_UMGEDREHT)
FELDER = [E.HANDYS, E.HAUPT_DASHBOARD] + [f for r in E.HAUPT_GELESEN for f in ((r, E.NETZ_UMGEDREHT) if r == E.NETZ else (r,))]
FELDER += list(PREISE)
# Eine Eingabe, die stimmt: je Rolle eine Entitaet ihrer Domaene (Namen der Pruefung), zwei Handys, ein Pfad
GUT = {E.HANDYS: ["mobile_app_probe_eins", "mobile_app_probe_zwei"], E.HAUPT_DASHBOARD: "/probe-dashboard",
       **{rolle: f"{dom}.probe_{rolle}" for rolle, dom in {**E.HAUPT_GELESEN, **PREISE}.items()}}


def neuer_hass(handys=()):
    ordner = tempfile.mkdtemp(prefix="foxhome_dialog_haupt_")
    ORDNER.append(ordner)
    hass = A.Hass(ordner)
    hass.services.handys = list(handys)
    return hass


def eintrag(minor=5, daten=None, version=1):
    """Ein Eintrag mit dem Haushalt des Bestands (Auto und Wallbox als Untereintraege, ohne Geraete) und diesen Daten (ohne Angabe die
    des Bestands), dazu eine Option, die der Dialog nicht anfassen darf."""
    e = A.Eintrag(entry_id=f"DH_{version}_{minor}", options={"rueckfall_ziel": 70})
    e.version, e.minor_version = version, minor
    e.data = copy.deepcopy(DATEN0 if daten is None else daten)
    e.subentries = {u.subentry_id: u for u in (A.Untereintrag(data=dict(t.daten), subentry_type=t.art, title=t.titel, unique_id=t.kennung)
                                               for t in E.untereintraege(H0))}
    return e


def stand(e):
    """Alles am Eintrag ausser den Daten: Version, Optionen, Untereintraege (zum Vergleich vor und nach dem Dialog)."""
    return (e.version, e.minor_version, copy.deepcopy(e.options),
            sorted((u.subentry_type, u.unique_id, u.title, json.dumps(u.data, sort_keys=True)) for u in e.subentries.values()))


def dialog(e, hass=None):
    f = CF.FoxhomeConfigFlow()
    f.eintrag, f.source, f.hass = e, "reconfigure", hass if hass is not None else neuer_hass()
    return f


def schema(form):
    return (form.get("data_schema") or {}).get("schema") or {}


def vorschlag(form):
    return (form.get("data_schema") or {}).get("vorschlag")


def konfig(s, feld, wert):
    """Ein Wert der Konfiguration einer Auswahl im Schema (None, wenn es ihn nicht gibt: eine Mutation soll fallen, nicht abstuerzen)."""
    return getattr(getattr(s.get(feld), "konfig", None), wert, None)


# ---------------------------------------------------------------------------------------------------------------------
# DH01 bis DH04: das Modell
# ---------------------------------------------------------------------------------------------------------------------
check("DH01 die Felder des Haupteintrags: die Handys, der Pfad, dann was FOXhome nur liest (HAUPT_GELESEN, neun Rollen), seit 0.22.1 "
      "der Schalter fuer das Vorzeichen des Netzzaehlers; die Preise bleiben ausserhalb des Kerns (verlauf_quellen.PREIS_ROLLEN)",
      E.HAUPT_FELDER == (E.HANDYS, E.HAUPT_DASHBOARD) + tuple(E.HAUPT_GELESEN) + (E.NETZ_UMGEDREHT,) and len(E.HAUPT_GELESEN) == 9
      and not set(PREISE) & set(E.HAUPT_FELDER) and PREISE == {"arbeitspreis": "sensor", "grundpreis": "input_number"},
      f"{E.HAUPT_FELDER} {PREISE}")

leer1, f_leer1 = versuche(E.haupt_pruefen, {})
gut1, f_gut1 = versuche(E.haupt_pruefen, GUT, PREISE)
leerfelder1, _ = versuche(E.haupt_pruefen, {**{k: "" for k in FELDER}, E.HANDYS: []}, PREISE)
check("DH01 leer ist jedes Feld erlaubt (auch als leerer Text oder leere Liste); eine Eingabe mit je Rolle einer Entitaet ihrer Domaene, "
      "zwei Handys und einem Pfad ist gut",
      leer1 == {} and f_leer1 is None and gut1 == {} and f_gut1 is None and leerfelder1 == {}, f"{leer1} {f_leer1!r} {gut1} {f_gut1!r} {leerfelder1}")

FALSCH2 = [
    ({E.HANDYS: ["mobile app"]}, {E.HANDYS: "kein_dienst"}),
    ({E.HANDYS: ["mobile_app_a", "ha.mobile_app_b"]}, {E.HANDYS: "kein_dienst"}),
    ({E.HANDYS: ["notify.notify.x"]}, {E.HANDYS: "kein_dienst"}),
    ({E.HANDYS: "a,b"}, {E.HANDYS: "kein_dienst"}),
    ({E.HANDYS: ["mobile_app_a", 3]}, {E.HANDYS: "kein_dienst"}),
    ({E.HANDYS: 5}, {E.HANDYS: "kein_dienst"}),
    ({E.HAUPT_DASHBOARD: "foxhome-dashboard"}, {E.HAUPT_DASHBOARD: "kein_pfad"}),
    ({E.HAUPT_DASHBOARD: "/"}, {E.HAUPT_DASHBOARD: "kein_pfad"}),
    ({E.HAUPT_DASHBOARD: "/foxhome dashboard"}, {E.HAUPT_DASHBOARD: "kein_pfad"}),
    ({"netz_w": "switch.probe"}, {"netz_w": "keine_sensor"}),
    ({"netz_bezug_kwh": "sensor.probe kwh"}, {"netz_bezug_kwh": "keine_sensor"}),
    ({"wetter": "sensor.probe"}, {"wetter": "keine_weather"}),
    ({"anwesenheit": "device_tracker.probe"}, {"anwesenheit": "keine_person"}),
    ({"aussen_c": "probe"}, {"aussen_c": "keine_sensor"}),
    ({"grundpreis": "sensor.probe"}, {"grundpreis": "keine_input_number"}),
    ({"arbeitspreis": "input_number.probe"}, {"arbeitspreis": "keine_sensor"}),
    ({E.HANDYS: ["x y"], E.HAUPT_DASHBOARD: "x", "netz_l3_w": "number.x"},
     {E.HANDYS: "kein_dienst", E.HAUPT_DASHBOARD: "kein_pfad", "netz_l3_w": "keine_sensor"}),
]
ist2 = [versuche(E.haupt_pruefen, {**GUT, **ein}, PREISE)[0] for ein, _ in FALSCH2]
check("DH02 die Pruefung nennt je Feld den Fehler (und nur dort): ein Handy kein notify-Dienst (Punkt ausser dem Vorsatz notify., "
      "Leerzeichen, Komma, keine Liste von Texten), der Pfad kein Pfad, eine Rolle in der falschen Domaene; die Preise mit zusatz",
      ist2 == [soll for _, soll in FALSCH2], str([(e, i) for (e, s), i in zip(FALSCH2, ist2) if i != s]))
ohne_zusatz2, _ = versuche(E.haupt_pruefen, {"grundpreis": "sensor.probe", "arbeitspreis": "input_number.probe"})
vorsatz2, _ = versuche(E.haupt_pruefen, {E.HANDYS: ["notify.mobile_app_a", " mobile_app_b ", "notify."], E.HAUPT_DASHBOARD: " /p "})
check("DH02 ohne zusatz prueft der Kern keinen Preis (er kennt keinen, H03); der Vorsatz notify., Rand und ein leerer Name sind erlaubt, "
      "ein Pfad mit Rand auch",
      ohne_zusatz2 == {} and vorsatz2 == {}, f"{ohne_zusatz2} {vorsatz2}")

ALT3 = {E.HANDYS: ["mobile_app_alt"], E.HAUPT_DASHBOARD: "/alt", "netz_w": "sensor.alt_netz", "wetter": "weather.alt",
        "arbeitspreis": "sensor.alt_preis", "grundpreis": "input_number.alt_grund", "zukunft": {"a": 1}}
EIN3 = {E.HANDYS: [" notify.mobile_app_a ", "mobile_app_b", "mobile_app_a", "", "notify."], E.HAUPT_DASHBOARD: "  /neu/  ",
        "netz_w": "sensor.neu_netz", "wetter": "", "aussen_c": "sensor.neu_aussen", "arbeitspreis": "sensor.neu_preis"}
d3, f3 = versuche(E.haupt_daten, EIN3, ALT3, tuple(PREISE))
d3_ohne, _ = versuche(E.haupt_daten, EIN3, ALT3)
d3_text, _ = versuche(E.haupt_daten, {E.HANDYS: "notify.mobile_app_c"})
d3_leer, _ = versuche(E.haupt_daten, {E.HANDYS: [], E.HAUPT_DASHBOARD: ""}, {E.HANDYS: ["x"], E.HAUPT_DASHBOARD: "/x"})
check("DH03 die Daten: die Handys als Liste ohne Rand und Vorsatz, jedes einmal, leere fallen weg; der Pfad ohne Rand; je Rolle die "
      "Entitaet, ein leeres Feld faellt weg (auch das gespeicherte); was der Dialog nicht kennt, bleibt (zukunft; ohne zusatz die Preise)",
      f3 is None and d3 == {E.HANDYS: ["mobile_app_a", "mobile_app_b"], E.HAUPT_DASHBOARD: "/neu/", "netz_w": "sensor.neu_netz",
                            "aussen_c": "sensor.neu_aussen", "arbeitspreis": "sensor.neu_preis", "zukunft": {"a": 1}}
      and d3_ohne == {E.HANDYS: ["mobile_app_a", "mobile_app_b"], E.HAUPT_DASHBOARD: "/neu/", "netz_w": "sensor.neu_netz",
                      "aussen_c": "sensor.neu_aussen", "arbeitspreis": "sensor.alt_preis", "grundpreis": "input_number.alt_grund",
                      "zukunft": {"a": 1}}
      and d3_text == {E.HANDYS: ["mobile_app_c"]} and d3_leer == {},
      f"{f3!r} {d3} {d3_ohne} {d3_text} {d3_leer}")
check("DH03 die Daten aendern die gespeicherten nicht (eine Kopie)",
      ALT3 == {E.HANDYS: ["mobile_app_alt"], E.HAUPT_DASHBOARD: "/alt", "netz_w": "sensor.alt_netz", "wetter": "weather.alt",
               "arbeitspreis": "sensor.alt_preis", "grundpreis": "input_number.alt_grund", "zukunft": {"a": 1}}, str(ALT3))

rund4, f4 = versuche(E.haupt_daten, copy.deepcopy(DATEN0), DATEN0, tuple(PREISE))
check("DH04 der Rundweg mit dem Bestand: jeder Schluessel seines Haupteintrags ist ein Feld des Dialogs (die Handys als Liste), er ist "
      "gut, und unveraendert gespeichert ergibt er denselben Haupteintrag",
      set(DATEN0) <= set(FELDER) and E.HANDYS in DATEN0 and E.HAUPT_DASHBOARD in DATEN0 and isinstance(DATEN0.get(E.HANDYS), list)
      and E.haupt_pruefen(DATEN0, PREISE) == {} and f4 is None and rund4 == DATEN0,
      f"{sorted(set(DATEN0) - set(FELDER))} {f4!r} {rund4 == DATEN0}")

# ---------------------------------------------------------------------------------------------------------------------
# DH05 bis DH08: der Dialog
# ---------------------------------------------------------------------------------------------------------------------
GESPEICHERT = list(DATEN0[E.HANDYS])
HASS_HANDYS = ["mobile_app_probe_tablet", "notify", "send_message", "persistent_notification", GESPEICHERT[0], "mobile_app_probe_alt"]
e5 = eintrag()
form5, f5 = versuche(asyncio.run, dialog(e5, neuer_hass(HASS_HANDYS)).async_step_reconfigure())
s5 = schema(form5 or {})
check("DH05 das Formular: Schritt reconfigure mit den Feldern in ihrer Reihenfolge (Handys, Pfad, die gelesenen Rollen, unter der "
      "Netzleistung seit 0.22.1 der Schalter fuer ihr Vorzeichen, die Preise); die "
      "Handys eine Mehrfachauswahl mit eigenem Wert, zuerst die gespeicherten, dann HAs notify-Dienste ohne die allgemeinen (sortiert); "
      "der Pfad Text; jede Rolle eine Entitaet ihrer Domaene; vorgeschlagen der gespeicherte Haupteintrag, ohne Fehler",
      f5 is None and (form5 or {}).get("type") == "form" and form5.get("step_id") == "reconfigure" and list(s5) == FELDER
      and type(s5.get(E.HANDYS)).__name__ == "SelectSelector" and konfig(s5, E.HANDYS, "multiple") is True
      and konfig(s5, E.HANDYS, "custom_value") is True
      and konfig(s5, E.HANDYS, "options") == GESPEICHERT + ["mobile_app_probe_alt", "mobile_app_probe_tablet"]
      and type(s5.get(E.HAUPT_DASHBOARD)).__name__ == "TextSelector" and type(s5.get(E.NETZ_UMGEDREHT)).__name__ == "BooleanSelector"
      and all(type(s5.get(r)).__name__ == "EntitySelector" and konfig(s5, r, "domain") == dom
              for r, dom in {**E.HAUPT_GELESEN, **PREISE}.items())
      and vorschlag(form5) == DATEN0 and not form5.get("errors"),
      f"{f5!r} {str(form5)[:600]} {konfig(s5, E.HANDYS, 'options')}")
weg5 = neuer_hass(["mobile_app_probe_tablet"])
weg5.services.abgemeldet.add(("notify", "mobile_app_probe_tablet"))
form5b, _ = versuche(asyncio.run, dialog(eintrag(), weg5).async_step_reconfigure())
check("DH05 kennt HA keinen Dienst (oder ist er abgemeldet), bietet die Auswahl die gespeicherten Handys an",
      konfig(schema(form5b or {}), E.HANDYS, "options") == GESPEICHERT, str(form5b)[:400])

e6 = eintrag(daten={**DATEN0, "zukunft": [1, 2]})
vor6 = stand(e6)
EIN6 = {**copy.deepcopy(DATEN0), E.HANDYS: ["notify.mobile_app_probe_neu", GESPEICHERT[0]], E.HAUPT_DASHBOARD: " /probe-neu ",
        "netz_w": "sensor.probe_netz_neu", "arbeitspreis": "sensor.probe_preis_neu"}
EIN6.pop("wetter", None)
f6 = dialog(e6)
erg6, fe6 = versuche(asyncio.run, f6.async_step_reconfigure(dict(EIN6)))
soll6 = {**{k: v for k, v in DATEN0.items() if k != "wetter"}, "zukunft": [1, 2]}
soll6.update({E.HANDYS: ["mobile_app_probe_neu", GESPEICHERT[0]], E.HAUPT_DASHBOARD: "/probe-neu", "netz_w": "sensor.probe_netz_neu",
              "arbeitspreis": "sensor.probe_preis_neu"})
h6 = versuche(MIG.haushalt, e6)[0]
check("DH06 speichern: Abbruch reconfigure_successful, die Daten des Eintrags sind der geaenderte Haupteintrag (ein geleertes Feld "
      "faellt weg, ein Schluessel, den der Dialog nicht kennt, bleibt); Version, Optionen und Untereintraege bleiben, wie sie waren",
      fe6 is None and erg6 == {"type": "abort", "reason": "reconfigure_successful"} and dict(e6.data) == soll6 and stand(e6) == vor6,
      f"{fe6!r} {erg6} {sorted(k for k in set(dict(e6.data)) | set(soll6) if dict(e6.data).get(k) != soll6.get(k))}")
check("DH06 der Haushalt aus dem geaenderten Eintrag: das erste Handy meldet, die Links nehmen den neuen Pfad, die Rollen gelten, ohne "
      "Maengel",
      h6 is not None and E.handy(h6) == "mobile_app_probe_neu" and E.ansicht(h6, "foxcar") == "/probe-neu/foxcar"
      and h6.haupt.get("netz_w") == "sensor.probe_netz_neu" and "wetter" not in h6.haupt and E.maengel(h6) == []
      and VQ.preise(h6) == ("sensor.probe_preis_neu", DATEN0.get("grundpreis")),
      f"{h6!r}"[:600])

e7 = eintrag()
vor7 = (copy.deepcopy(dict(e7.data)), stand(e7))
EIN7 = {E.HANDYS: ["mobile app"], E.HAUPT_DASHBOARD: "kein pfad", "netz_w": "switch.probe", "aussen_c": "sensor.probe_aussen"}
form7, fe7 = versuche(asyncio.run, dialog(e7).async_step_reconfigure(dict(EIN7)))
check("DH07 eine falsche Eingabe: wieder das Formular (Schritt reconfigure) mit den Fehlern je Feld und der Eingabe als Vorschlag; der "
      "Eintrag bleibt, wie er war",
      fe7 is None and (form7 or {}).get("type") == "form" and form7.get("step_id") == "reconfigure"
      and form7.get("errors") == {E.HANDYS: "kein_dienst", E.HAUPT_DASHBOARD: "kein_pfad", "netz_w": "keine_sensor"}
      and vorschlag(form7) == EIN7 and (copy.deepcopy(dict(e7.data)), stand(e7)) == vor7,
      f"{fe7!r} {str(form7)[:500]}")
e7b = eintrag()
vor7b = copy.deepcopy(dict(e7b.data))
form7b, _ = versuche(asyncio.run, dialog(e7b).async_step_reconfigure({**copy.deepcopy(DATEN0), "grundpreis": "sensor.probe_grund"}))
check("DH07 der Dialog prueft auch die Preise (der Grundpreis ein Zahl-Helfer)",
      (form7b or {}).get("errors") == {"grundpreis": "keine_input_number"} and dict(e7b.data) == vor7b, str(form7b)[:400])

e8 = eintrag(minor=1, daten={})
vor8 = (copy.deepcopy(dict(e8.data)), stand(e8))
leer8, _ = versuche(asyncio.run, dialog(e8).async_step_reconfigure())
mit8, _ = versuche(asyncio.run, dialog(e8).async_step_reconfigure(dict(GUT)))
ab8 = [(leer8, mit8, (copy.deepcopy(dict(e8.data)), stand(e8)) == vor8)]
e8b = eintrag(minor=2)
gut8b, _ = versuche(asyncio.run, dialog(e8b).async_step_reconfigure(dict(GUT)))
check("DH08 unter 1.2 steht der Haupteintrag nicht im Eintrag: Abbruch nicht_bereit (mit und ohne Eingabe), der Eintrag bleibt; ab 1.2 "
      "geht der Dialog",
      ab8 == [({"type": "abort", "reason": "nicht_bereit"}, {"type": "abort", "reason": "nicht_bereit"}, True)]
      and (gut8b or {}).get("reason") == "reconfigure_successful"
      and dict(e8b.data) == E.haupt_daten(GUT, DATEN0, tuple(PREISE)),
      f"{ab8} {gut8b}")

# ---------------------------------------------------------------------------------------------------------------------
# DH09 und DH10: die Texte und das Neuladen
# ---------------------------------------------------------------------------------------------------------------------
UEBERSETZUNGEN = os.path.join(os.path.dirname(CF.__file__), "translations")
FEHLERTEXTE = {"kein_dienst", "kein_pfad"} | {f"keine_{dom}" for dom in {**E.HAUPT_GELESEN, **PREISE}.values()}
texte9 = {}
for sprache in ("de", "en"):
    with open(os.path.join(UEBERSETZUNGEN, f"{sprache}.json"), encoding="utf-8") as datei:
        c9 = json.load(datei).get("config") or {}
    schritt9 = (c9.get("step") or {}).get("reconfigure") or {}
    texte9[sprache] = (
        set(schritt9.get("data") or {}) == set(FELDER) | {E.HAUPT_LADEZIEL}
        and set(schritt9.get("data_description") or {}) == set(FELDER) | {E.HAUPT_LADEZIEL}
        and all(str(v).strip() for v in list((schritt9.get("data") or {}).values()) + list((schritt9.get("data_description") or {}).values()))
        and bool(str(schritt9.get("title") or "").strip()) and bool(str(schritt9.get("description") or "").strip())
        and FEHLERTEXTE <= set(c9.get("error") or {}) and all(str(v).strip() for v in (c9.get("error") or {}).values())
        and {"nicht_bereit", "reconfigure_successful", "already_configured"} <= set(c9.get("abort") or {}))
check("DH09 die Texte (de und en): der Schritt reconfigure mit Titel, Beschreibung und je Feld Name und Erklaerung; jeder Fehler, den die "
      "Pruefung nennen kann; die Abbrueche nicht_bereit und reconfigure_successful (already_configured bleibt); seit 5c dazu das Feld "
      "Ladeziel (ab Eintrag 1.6, tests/test_netz_haupt.py)",
      texte9 == {"de": True, "en": True}, str(texte9))

with open(CF.__file__, encoding="utf-8") as datei:
    baum10 = ast.parse(datei.read())
aufrufe10 = sorted({k.func.attr for k in ast.walk(baum10) if isinstance(k, ast.Call) and isinstance(k.func, ast.Attribute)
                    and k.func.attr in ("async_update_reload_and_abort", "async_schedule_reload", "async_reload", "async_update_entry")})
check("DH10 HA bietet Neu konfigurieren an (die Klasse hat async_step_reconfigure); der Dialog aendert den Eintrag nur mit "
      "async_update_entry und laedt nicht selbst neu (das tut der Zuhoerer der Einstellungen, einmal; HAs async_update_reload_and_abort "
      "meldet ab HA 2026.12 einen Fehler, wenn der Eintrag einen Zuhoerer hat)",
      hasattr(CF.FoxhomeConfigFlow, "async_step_reconfigure") and aufrufe10 == ["async_update_entry"], str(aufrufe10))

for ordner in ORDNER:
    shutil.rmtree(ordner, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
