"""Pruefungen fuer Stufe 4 der Gliederung, Schritt 4b (11.12.2026): das Modell der Teile (custom_components/foxhome/kern/einrichtung.py)
und der Bestand der Anlage als Haushalt (bestand.py), aus dem seit 4b die Freigabeliste der Uebernahme kommt.

  A  das Modell an einem erfundenen Haushalt: welche Zeilen jede Art freigibt, nur gueltige Ziele, Auto und Wallbox hoechstens einmal,
     eine Dose nur einmal, die Platzhalter der Geraete nur mit Geraeten; was nicht stimmt, nennt `maengel`, ohne zu werfen;
  B  Teile und Freigaben sind unveraenderlich (ein spaeter geaenderter Quell-dict aendert nichts);
  C  der Bestand der Anlage: ohne Maengel, die Freigabeliste aus Bestand und den Zeilen der PV-Rechnung ist genau uebernahme.ERLAUBT;
     seit 4b, drittem Teil, ohne Geraete (14 Zeilen, bis Stufe 5c2b 21): mit der Geraeteliste der Anlage, wie FOXdev sie dem Ausfuehrer
     meldet, sind es die 32 Zeilen (bis 5c2b 39; Zeile fuer Zeile prueft tests/test_lesen.py V13), je Teil die Zeilen von 5a und 5b, die
     Ziele der Box und von 3b, und ihre Zusammenfassung fuers Lesesystem (die das Einspielen auf der Anlage vergleicht); seit Stufe 5c2b
     (12.12.2026) gibt das Auto nur noch Kalender und Meldung frei, die Helfer sind aus seinem Untereintrag (Migration 1.7);
  D  der Bestand meint dieselben Entitaeten wie die Module, die sie bis zu ihrer Umstellung noch selbst nennen;
  E  seit 4b, zweiter Teil (11.12.2026): die Entitaeten der Box stehen nur im Bestand, die Leser nehmen sie dort (Katalog, die Box,
     Ladestand, Anzeige, Laden, Fahrtenbuch, Verlauf; die PV-Rechnung des Betreibers liest weiter ihre eigene Zeile); seit dem dritten
     Teil nennt keine Zeichenkette der Integration eine Dose der Anlage (die Geraete stehen nur in FOXdevs Geraeteliste); seit dem
     vierten Teil stehen auch die Entitaeten des Autos nur im Bestand, und die Leser lesen dieselben wie vorher (Pruefsumme); seit
     dem fuenften Teil ebenso der Haupteintrag (Netzzaehler, Wetter, Aussentemperatur, Anwesenheit, Strompreis und der Pfad des
     Dashboards fuer die Links der Meldungen; A24, C07, E06, E07). Seit Stufe 4c, drittem Teil, bauen die Leser ihre Stellen aus dem
     Haushalt ihrer Einrichtung (je Modul `stellen`); hier gilt weiter der Bestand: die Modulnamen sind seine Stellen (D02, E07). Den
     fremden Haushalt prueft tests/test_haushalt.py.

    /opt/homebrew/bin/python3.14 -I -B tests/test_einrichtung.py
"""
from __future__ import annotations

import dataclasses
import importlib
import os
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.paket()  # seit Stufe 4c, drittem Teil, ohne __init__.py: die Pruefung des Bestands kommt vor jedem Leser
import _teile_welt  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402

E = importlib.import_module("custom_components.foxhome.kern.einrichtung")
bestand = importlib.import_module("custom_components.foxhome.bestand")
MIG = importlib.import_module("custom_components.foxhome.migration")
uebernahme = importlib.import_module("custom_components.foxhome.uebernahme")
KG = importlib.import_module("custom_components.foxhome.kern.geraete")

ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:1500])


def wirft(f, *args, **kw):
    try:
        f(*args, **kw)
    except Exception as fehler:  # noqa: BLE001
        return type(fehler).__name__
    return None


# --- A: das Modell an einem erfundenen Haushalt ------------------------------------------------------------------------------------
AUTO_X = {"kalender": "calendar.k", "meldung": "fahrt_offen"}
# Bis Stufe 5c2b (12.12.2026) auch Ziele des Autos: Waechter, Parkplatz, km-Versatz, Lademodus und die zwei einmaligen Abfahrten (Helfer,
# die FOXhome schaltete oder schrieb). Ein Teil von 1.6 traegt sie noch: Sie geben nichts frei und sind kein Mangel (A05).
AUTO_ALT = {"waechter": "input_boolean.w", "parkplatz_breite": "input_number.b", "parkplatz_laenge": "input_number.l",
            "km_versatz": "input_number.v", "lademodus": "input_select.m", "vk1_an": "input_boolean.a1", "vk2_an": "input_boolean.a2"}
BOX_X = {"art": "ocpp", "geraet": "box1", "laden_schalter": "switch.box_laden", "verfuegbar_schalter": "switch.box_da",
         "freigabe": "input_boolean.box_frei"}
ZUSATZ = {("persistent_notification", "create", "eigene_meldung")}
# Die Pruefsumme der 32 Zeilen der Anlage (Bestand, Geraeteliste der Anlage, PV-Rechnung; kern/einrichtung.zusammenfassung). Das
# Einspielen vergleicht sie mit dem Attribut "freigaben" von sensor.foxhome_lesesystem. Aendert sich eine Zeile, aendert sie sich. Bis
# Stufe 5c2b (12.12.2026) 39 Zeilen, "1503be22a0c6181a"; seitdem fehlen genau die 7 Zeilen der Helfer des Autos (am Stand 7f7e827
# gerechnet und verglichen).
PRUEFSUMME_ANLAGE = "6dd44631cb5ebca0"
# Seit 4b, viertem Teil: die Pruefsumme des Autos im Bestand (alle Rollen mit ihren Werten) und die der Leser des Autos (was die
# Bausteine 1, 2, 3a, 4a und die Quellenweiche lesen; gerechnet am Stand e2e156c vor dem Umbau, nachher gleich). Seit Stufe 5c2b
# (12.12.2026) 31 statt 76 Rollen (bis dahin "047733a96d404ceb") und die Leser ohne Helfer, Merkzettel und Zahlen (bis dahin
# "e384ebfcfb776487"): am Stand 7f7e827 verglichen, es fehlen genau die 45 Saat-Rollen (migration.SAAT_ROLLEN) mit ihren Werten, und wo
# ein Leser eine davon las, steht seitdem None; alles andere ist gleich.
PRUEFSUMME_AUTO = "8dc9c5aa55134593"
PRUEFSUMME_LESER = "d1fc50ef73075b8b"
# Seit 4b, fuenftem Teil: die Pruefsumme des Haupteintrags im Bestand (alle 12 Rollen mit ihren Werten) und die seiner Leser (die
# neun Groessen des Katalogs, die Preise des Verlaufs, die Links der Meldungen; gerechnet am Stand c4a1580 vor dem Umbau, nachher
# gleich).
PRUEFSUMME_HAUPT = "cd4467bb80bd68f6"
PRUEFSUMME_HAUPT_LESER = "a1c7b0ba80ea51f6"


def summe_gleich(summe, fest) -> bool:
    """Die Pruefsummen halten den Bestand dieser Anlage fest. Im oeffentlichen Repo (Stufe 6c) traegt die Probe erfundene Kennungen,
    dort vergleicht diese Stelle nichts; Zahlen, Rollen und Zeilen prueft jede Stelle trotzdem."""
    return _pfad.OEFFENTLICH or summe == fest


def wie_anlage(zusammenfassung) -> bool:
    """Die Zusammenfassung der Freigaben der Anlage: 32 Zeilen (5a 12, 5b 6, Box 4) und ihre Pruefsumme (summe_gleich)."""
    ohne = {k: v for k, v in zusammenfassung.items() if k != "pruefsumme"}
    return ohne == {"zeilen": 32, "5a": 12, "5b": 6, "box": 4} and summe_gleich(zusammenfassung.get("pruefsumme"), PRUEFSUMME_ANLAGE)

leer = E.freigaben(E.Haushalt())
check("A01 ein leerer Haushalt gibt nichts frei: keine Zeile, keine Ziele der Box, nichts fuer 3b, keine Handys",
      leer.erlaubt == frozenset() and leer.nur_5a == frozenset() and leer.nur_5b == frozenset() and leer.box_ziele == frozenset()
      and leer.ziele_3b == frozenset() and leer.handys == () and E.maengel(E.Haushalt()) == [], leer)
nur_zusatz = E.freigaben(E.Haushalt(), ZUSATZ)
check("A02 die Zeilen, die zu keinem Teil gehoeren, kommen unveraendert dazu und gehoeren keinem Teil der Geraete",
      nur_zusatz.erlaubt == frozenset(ZUSATZ) and not nur_zusatz.nur_5a and not nur_zusatz.nur_5b, nur_zusatz)
h_handy = E.Haushalt(haupt={E.HANDYS: ("handy_a", "handy_b", "handy_a")})
f_handy = E.freigaben(h_handy)
check("A03 je Handy des Haupteintrags eine Zeile notify (Ziel ist der Dienst), doppelt nur einmal; 3b darf die Handys",
      f_handy.erlaubt == {("notify", "handy_a", "handy_a"), ("notify", "handy_b", "handy_b")}
      and f_handy.handys == ("handy_a", "handy_b") and f_handy.ziele_3b == {"handy_a", "handy_b"} and not f_handy.box_ziele,
      f_handy)
h_handy_falsch = E.Haushalt(haupt={E.HANDYS: ("notify.handy_a", "handy b", "", 7, "handy_c")})
check("A04 ein Handy, das kein Name eines notify-Dienstes ist (mit Punkt, Leerzeichen, leer, keine Zeichenkette), gibt nichts frei und "
      "steht in den Maengeln",
      E.freigaben(h_handy_falsch).erlaubt == {("notify", "handy_c", "handy_c")} and len(E.maengel(h_handy_falsch)) == 4,
      (E.freigaben(h_handy_falsch).erlaubt, E.maengel(h_handy_falsch)))
auto = E.Teil(E.AUTO, "a1", "Auto", AUTO_X)
f_auto = E.freigaben(E.Haushalt(teile=[auto]))
h_auto_alt = E.Haushalt(teile=[E.Teil(E.AUTO, "a1", "Auto", {**AUTO_X, **AUTO_ALT})])
h_auto_alt_falsch = E.Haushalt(teile=[E.Teil(E.AUTO, "a1", "Auto", {**AUTO_X, **AUTO_ALT, "waechter": "switch.w", "lademodus": " x"})])
check("A05 das Auto gibt genau seine zwei Rollen frei: den Kalender mit dem Dienst seiner Domaene und die Meldung als Kennung; seit Stufe "
      "5c2b (12.12.2026) geben die frueheren Ziele (Waechter, Parkplatz, km-Versatz, Lademodus, die zwei Abfahrten) nichts mehr frei, "
      "auch wenn ein Teil von 1.6 sie traegt, und sind kein Mangel, auch falsch nicht",
      f_auto.erlaubt == {("calendar", "create_event", "calendar.k"), ("persistent_notification", "create", "fahrt_offen")}
      and not f_auto.box_ziele and not f_auto.nur_5a and E.freigaben(h_auto_alt) == f_auto == E.freigaben(h_auto_alt_falsch)
      and E.maengel(h_auto_alt) == [] == E.maengel(h_auto_alt_falsch),
      (sorted(f_auto.erlaubt), E.maengel(h_auto_alt), E.maengel(h_auto_alt_falsch)))
falsch = dict(AUTO_X, kalender="calendar.k,calendar.x", meldung="fahrt.offen")
h_falsch = E.Haushalt(teile=[E.Teil(E.AUTO, "a1", "Auto", falsch)])
h_kalender = [E.Haushalt(teile=[E.Teil(E.AUTO, "a1", "Auto", dict(AUTO_X, kalender=k))]) for k in ("input_boolean.k", " calendar.k")]
check("A06 ein Ziel in der falschen Domaene, mit Komma, Leerzeichen oder (Meldung) Punkt gibt nichts frei, jedes steht in den Maengeln",
      E.freigaben(h_falsch).erlaubt == frozenset() and len(E.maengel(h_falsch)) == 2 and wirft(E.maengel, h_falsch) is None
      and all(E.freigaben(hk).erlaubt == {("persistent_notification", "create", "fahrt_offen")} and len(E.maengel(hk)) == 1
              for hk in h_kalender),
      (E.maengel(h_falsch), [E.maengel(hk) for hk in h_kalender]))
h_teil = E.Haushalt(teile=[E.Teil(E.AUTO, "a1", "Auto", {"kalender": "calendar.k"})])
check("A07 ein Auto mit nur einer Rolle gibt nur sie frei; fehlende Rollen sind kein Mangel",
      E.freigaben(h_teil).erlaubt == {("calendar", "create_event", "calendar.k")} and E.maengel(h_teil) == [])
zwei = E.Haushalt(teile=[auto, E.Teil(E.AUTO, "a2", "Auto 2", {"kalender": "calendar.zwei"})])
check("A08 ein zweites Auto bleibt unbeachtet (es gilt das erste) und steht in den Maengeln",
      E.freigaben(zwei).erlaubt == f_auto.erlaubt and any("mehr als 1 auto" in m for m in E.maengel(zwei)), E.maengel(zwei))
box = E.Teil(E.WALLBOX, "w1", "Box", BOX_X)
f_box = E.freigaben(E.Haushalt(haupt={E.HANDYS: ("handy_a",)}, teile=[box]))
check("A09 die Wallbox ueber ocpp: das Leistungsprofil an ihr Geraet, Laden und Verfuegbarkeit an und aus, die Anzeige der Freigabe an "
      "und aus; ihre vier Ziele ruft nur 3b, der dazu die Handys darf",
      f_box.erlaubt == {("notify", "handy_a", "handy_a"), ("ocpp", "set_charge_rate", "box1"), ("switch", "turn_on", "switch.box_laden"),
                        ("switch", "turn_off", "switch.box_laden"), ("switch", "turn_on", "switch.box_da"),
                        ("switch", "turn_off", "switch.box_da"), ("input_boolean", "turn_on", "input_boolean.box_frei"),
                        ("input_boolean", "turn_off", "input_boolean.box_frei")}
      and f_box.box_ziele == {"box1", "switch.box_laden", "switch.box_da", "input_boolean.box_frei"}
      and f_box.ziele_3b == f_box.box_ziele | {"handy_a"}, sorted(f_box.erlaubt))
box_ohne_art = E.Teil(E.WALLBOX, "w1", "Box", {k: v for k, v in BOX_X.items() if k != "art"})
box_fremd = E.Teil(E.WALLBOX, "w1", "Box", dict(BOX_X, art="modbus"))
check("A10 ohne Angabe der Art gilt ocpp; eine andere Art gibt nichts frei und steht in den Maengeln",
      E.freigaben(E.Haushalt(teile=[box_ohne_art])).erlaubt == f_box.erlaubt - {("notify", "handy_a", "handy_a")}
      and E.freigaben(E.Haushalt(teile=[box_fremd])).erlaubt == frozenset()
      and E.freigaben(E.Haushalt(teile=[box_fremd])).box_ziele == frozenset()
      and len(E.maengel(E.Haushalt(teile=[box_fremd]))) == 1 and E.maengel(E.Haushalt(teile=[box_ohne_art])) == [])
box_falsch = E.Teil(E.WALLBOX, "w1", "Box", dict(BOX_X, geraet="box 1", laden_schalter="input_boolean.box_laden"))
f_box_falsch = E.freigaben(E.Haushalt(teile=[box_falsch]))
check("A11 die Wallbox: ein Geraet mit Leerzeichen und ein Schalter in der falschen Domaene geben nichts frei und sind keine Ziele der Box",
      not [z for z in f_box_falsch.erlaubt if z[0] == "ocpp" or z[2] == "input_boolean.box_laden"]
      and f_box_falsch.box_ziele == {"switch.box_da", "input_boolean.box_frei"} and len(E.maengel(E.Haushalt(teile=[box_falsch]))) == 2,
      (sorted(f_box_falsch.erlaubt), E.maengel(E.Haushalt(teile=[box_falsch]))))
g1, g2 = (E.Teil(E.GERAET, f"g{i}", f"Geraet {i}", {"dose": f"switch.dose_{i}"}) for i in (1, 2))
f_g = E.freigaben(E.Haushalt(teile=[g1, g2]))
check("A12 je Geraet die Dose an und aus und die Meldung 'liess sich nicht starten' (nur 5a), FOXhomes Befehlsdienst an die Dose (nur 5b), "
      "dazu einmal die zwei Platzhalter der Meldungen (5b); 5a und 5b getrennt",
      f_g.nur_5a == {("switch", "turn_on", "switch.dose_1"), ("switch", "turn_off", "switch.dose_1"),
                     ("persistent_notification", "create", "foxplugs_start_failed_switch.dose_1"), ("switch", "turn_on", "switch.dose_2"),
                     ("switch", "turn_off", "switch.dose_2"), ("persistent_notification", "create", "foxplugs_start_failed_switch.dose_2")}
      and f_g.nur_5b == {("foxhome", "foxplugs_befehl", "switch.dose_1"), ("foxhome", "foxplugs_befehl", "switch.dose_2"),
                         ("notify", E.PLATZHALTER_HANDY, E.PLATZHALTER_HANDY), ("tts", "speak", E.PLATZHALTER_SPRACHDIENST)}
      and f_g.erlaubt == f_g.nur_5a | f_g.nur_5b and not f_g.nur_5a & f_g.nur_5b and not f_g.box_ziele,
      (sorted(f_g.nur_5a), sorted(f_g.nur_5b)))
g_doppelt = E.Teil(E.GERAET, "g3", "Geraet 3", {"dose": "switch.dose_1"})
g_falsch = E.Teil(E.GERAET, "g4", "Geraet 4", {"dose": "light.dose_4"})
h_g = E.Haushalt(teile=[g1, g_doppelt, g_falsch])
check("A13 eine Dose zweimal gibt nur einmal frei, eine Dose ausserhalb von switch gar nicht; beides steht in den Maengeln; ohne "
      "gueltiges Geraet keine Platzhalter",
      E.freigaben(h_g).nur_5a == {z for z in f_g.nur_5a if z[2].endswith("dose_1")}
      and len(E.maengel(h_g)) == 2 and E.freigaben(E.Haushalt(teile=[g_falsch])).erlaubt == frozenset(), E.maengel(h_g))
h_kennung = E.Haushalt(teile=[g1, E.Teil(E.GERAET, "g1", "noch eins", {"dose": "switch.dose_9"}), E.Teil("ufo", "u1", "?", {})])
check("A14 eine doppelte Kennung und eine unbekannte Art stehen in den Maengeln; die unbekannte Art gibt nichts frei",
      any("Kennung doppelt: g1" == m for m in E.maengel(h_kennung)) and any("unbekannte Art" in m for m in E.maengel(h_kennung))
      and not [z for z in E.freigaben(h_kennung).erlaubt if "ufo" in z[2]], E.maengel(h_kennung))
alles = E.Haushalt(haupt={E.HANDYS: ("handy_a",)}, teile=[auto, box, g1, g2])
f_alles = E.freigaben(alles, ZUSATZ)
check("A15 ein ganzer Haushalt: die Liste ist die Vereinigung der Teile und der Zeilen ohne Teil (1 + 2 + 7 + 6 + 4 + 1 = 21; bis Stufe "
      "5c2b gab das Auto 9 frei)",
      f_alles.erlaubt == f_handy.erlaubt - {("notify", "handy_b", "handy_b")} | f_auto.erlaubt | f_box.erlaubt | f_g.erlaubt | ZUSATZ
      and len(f_alles.erlaubt) == 21 and E.maengel(alles) == [], len(f_alles.erlaubt))
check("A16 domaene: nur genau 'domaene.objekt' ohne Leerzeichen und Komma",
      [E.domaene(x) for x in ("switch.a", " switch.a", "switch.a ", "switch.a,switch.b", "a.b.c", ".a", "a.", "switch", None, 5,
                              "switch.a b")] == ["switch"] + [None] * 10)
check("A17 die Arten und ihre Grenzen: fuenf Arten, Auto und Wallbox hoechstens einmal",
      E.ARTEN == ("sonne", "speicher", "auto", "wallbox", "geraet") and E.HOECHSTENS == {"auto": 1, "wallbox": 1})

# --- B: unveraenderlich ---------------------------------------------------------------------------------------------------------------
quelle = {"kalender": "calendar.k"}
teil_b = E.Teil(E.AUTO, "a1", "Auto", quelle)
quelle["kalender"] = "calendar.anders"
haupt_b = {E.HANDYS: ("handy_a",)}
h_b = E.Haushalt(haupt=haupt_b, teile=[teil_b])
haupt_b[E.HANDYS] = ("handy_z",)
check("B01 ein Teil und der Haupteintrag halten ihre Daten als Kopie: der Quell-dict danach geaendert aendert nichts",
      teil_b.daten["kalender"] == "calendar.k" and h_b.haupt[E.HANDYS] == ("handy_a",))
def setze(d):
    d["x"] = 1


check("B02 Daten, Teil, Haushalt und Freigaben lassen sich nicht aendern",
      wirft(setze, teil_b.daten) == "TypeError" and wirft(setze, h_b.haupt) == "TypeError"
      and wirft(setattr, teil_b, "art", E.GERAET) == "FrozenInstanceError"
      and wirft(setattr, h_b, "teile", ()) == "FrozenInstanceError" and isinstance(h_b.teile, tuple)
      and isinstance(f_alles.erlaubt, frozenset) and isinstance(f_alles.nur_5a, frozenset) and isinstance(f_alles.nur_5b, frozenset)
      and wirft(setattr, f_alles, "erlaubt", frozenset()) == "FrozenInstanceError")
check("B03 von und eins: in der Reihenfolge der Teile; eins ohne Teil dieser Art ist None",
      h_g.von(E.GERAET) == (g1, g_doppelt, g_falsch) and h_g.eins(E.GERAET) is g1 and h_g.eins(E.AUTO) is None
      and alles.eins(E.WALLBOX) is box)

# --- C: der Bestand der Anlage ----------------------------------------------------------------------------------------------------------
h = bestand.haushalt()
f_anlage = E.freigaben(h, uebernahme.ZUSAETZLICH)
check("C01 der Bestand der Anlage hat keine Maengel: ein Handy, ein Auto, eine Wallbox ueber ocpp, feste Kennungen; seit 4b, drittem "
      "Teil, keine Geraete (die fuehrt FOXdevs Geraeteliste)",
      E.maengel(h) == [] and h.haupt[E.HANDYS] == (bestand.HANDY,) and [t.art for t in h.teile] == ["auto", "wallbox"]
      and [t.kennung for t in h.teile] == ["auto", "wallbox"] and h.eins(E.WALLBOX).daten[E.BOX_ART] == E.BOX_OCPP
      and not hasattr(bestand, "DOSEN"), E.maengel(h))
check("C02 die Freigabeliste der Uebernahme ist die des Modells aus Bestand und den vier Zeilen der PV-Rechnung: ohne Geraete 14 Zeilen "
      "(bis Stufe 5c2b 21), keine von 5a oder 5b, davon 4 ohne Teil",
      uebernahme.FREIGABEN == f_anlage and uebernahme.ERLAUBT == f_anlage.erlaubt and len(f_anlage.erlaubt) == 14
      and not f_anlage.nur_5a and not f_anlage.nur_5b and not [z for z in f_anlage.erlaubt if z[0] in ("switch", "foxhome", "tts")
                                                                  and z[2] not in f_anlage.box_ziele]
      and len(uebernahme.ZUSAETZLICH) == 4 and uebernahme.ZUSAETZLICH <= f_anlage.erlaubt
      and len(E.freigaben(h).erlaubt) == 10 and E.freigaben(h).erlaubt | uebernahme.ZUSAETZLICH == f_anlage.erlaubt
      and not [z for z in uebernahme.ZUSAETZLICH if z[0] != "persistent_notification"]
      and not hasattr(uebernahme, "ERLAUBT_5A") and not hasattr(uebernahme, "ERLAUBT_5B"), sorted(f_anlage.erlaubt))
aus_anlage = uebernahme.Ausfuehrer(None)  # der Ausfuehrer merkt sich hass nur
aus_anlage.geraete_setzen(E.geraete_aus_liste(KG._parse_foxplugs_devices(json.dumps(_teile_welt.GERAETELISTE_ANLAGE))))
fa = aus_anlage.freigaben
dosen_anlage = [g["switch_entity_id"] for g in _teile_welt.GERAETELISTE_ANLAGE]
check("C03 mit der Geraeteliste der Anlage, wie FOXdev sie meldet: 32 Zeilen (bis Stufe 5c2b 39; Zeile fuer Zeile: tests/test_lesen.py "
      "V13), je Teil der "
      "Geraete genau seine (5a: 12, 5b: 6), die Ziele der Box ihre vier, 3b dazu das Handy; die Geraete in der Reihenfolge der Liste "
      "ohne Maengel; die Zusammenfassung fuers Lesesystem (Pruefsumme fest: das Einspielen vergleicht sie auf der Anlage)",
      len(fa.erlaubt) == 32 and fa.erlaubt - f_anlage.erlaubt == fa.nur_5a | fa.nur_5b and f_anlage.erlaubt <= fa.erlaubt
      and len(fa.nur_5a) == 12 and len(fa.nur_5b) == 6 and fa.box_ziele == f_anlage.box_ziele
      and fa.box_ziele == {bestand.WALLBOX[k] for k in (E.BOX_GERAET, E.BOX_LADEN, E.BOX_VERFUEGBAR, E.BOX_FREIGABE)}
      and fa.ziele_3b == fa.box_ziele | {bestand.HANDY} == uebernahme.ZIELE_3B and fa.handys == (bestand.HANDY,)
      and [t.daten["dose"] for t in aus_anlage.haushalt.von(E.GERAET)] == dosen_anlage and E.maengel(aus_anlage.haushalt) == []
      and wie_anlage(E.zusammenfassung(fa)),
      (len(fa.erlaubt), E.zusammenfassung(fa)))
check("C04 die Namen in uebernahme.py meinen den Bestand: Handy, Kalender und Meldung des Fahrtenbuchs, die Box, die Meldung 'liess "
      "sich nicht starten' und die Platzhalter; die Dosen nennt uebernahme.py seit 4b, drittem Teil, nicht mehr",
      uebernahme.HANDY_DIENST == bestand.HANDY and uebernahme.FAHRTENBUCH_KALENDER == bestand.AUTO["kalender"]
      and uebernahme.FAHRTENBUCH_MELDUNG == bestand.AUTO["meldung"] and uebernahme.BOX_GERAET == bestand.WALLBOX["geraet"]
      and uebernahme.BOX_LADEN == bestand.WALLBOX["laden_schalter"] and uebernahme.BOX_VERFUEGBAR == bestand.WALLBOX["verfuegbar_schalter"]
      and uebernahme.BOX_FREIGABE == bestand.WALLBOX["freigabe"] and not hasattr(uebernahme, "GERAETE_DOSEN")
      and uebernahme.GERAETE_MELDUNG == E.MELDUNG_STARTFEHLER and uebernahme.GERAETE_HANDY == E.PLATZHALTER_HANDY
      and uebernahme.GERAETE_SPRACHDIENST == E.PLATZHALTER_SPRACHDIENST)
h_box_a = E.Haushalt(haupt={E.HANDYS: ("handy_a",)}, teile=[box])
aus_eigen = uebernahme.Ausfuehrer(None, haushalt=h_box_a)
aus_wechsel = uebernahme.Ausfuehrer(None)
aus_wechsel.geraete_setzen(E.geraete_aus_liste(_teile_welt.GERAETELISTE_ANLAGE))
mit_vier = aus_wechsel.freigaben
aus_wechsel.geraete_setzen(E.geraete_aus_liste(_teile_welt.GERAETELISTE_ANLAGE[1:]))
ohne_erste = aus_wechsel.freigaben
aus_wechsel.geraete_setzen(())
check("C05 ein Ausfuehrer rechnet seine Freigaben aus dem Haushalt, den man ihm gibt (ohne Angabe der Bestand); geraete_setzen ersetzt "
      "die Geraete: eine Dose weniger, ihre Zeilen gehen, ohne Geraete wieder die 14",
      aus_eigen.haushalt is h_box_a and aus_eigen.freigaben == E.freigaben(h_box_a, uebernahme.ZUSAETZLICH)
      and uebernahme.Ausfuehrer(None).freigaben == uebernahme.FREIGABEN and mit_vier == fa
      and len(ohne_erste.erlaubt) == 32 - 4 and not [z for z in ohne_erste.erlaubt if z[2].endswith(dosen_anlage[0])]
      and aus_wechsel.freigaben == uebernahme.FREIGABEN and aus_wechsel.haushalt == bestand.haushalt(),
      (len(ohne_erste.erlaubt), len(aus_wechsel.freigaben.erlaubt)))

ROLLEN_AUTO = set(E.AUTO_GELESEN) | {r for r, *_ in E._AUTO_ZIELE} | {E.AUTO_MELDUNG, E.AUTO_NAME, E.AUTO_MODELL}
check("C06 seit 4b, viertem Teil: das Auto des Bestands traegt genau die bekannten Rollen (27 gelesene, das Ziel Kalender, Meldung, Name, "
      "Modell; bis Stufe 5c2b 65 gelesene und 8 Ziele, 76 Rollen), keine Saat-Rolle, jede Entitaet in ihrer Domaene, keine zweimal; die "
      "Pruefsumme haelt den Bestand des Autos fest (eine andere Entitaet aendert sie)",
      set(bestand.AUTO) == ROLLEN_AUTO and len(E.AUTO_GELESEN) == 27 and len(bestand.AUTO) == 31 and len(set(bestand.AUTO.values())) == 31
      and not set(MIG.SAAT_ROLLEN) & set(bestand.AUTO) and E.maengel(h) == []
      and summe_gleich(hashlib.sha256(json.dumps(sorted(bestand.AUTO.items())).encode("utf-8")).hexdigest()[:16], PRUEFSUMME_AUTO),
      (sorted(set(bestand.AUTO) ^ ROLLEN_AUTO), hashlib.sha256(json.dumps(sorted(bestand.AUTO.items())).encode("utf-8")).hexdigest()[:16]))

# --- D: der Bestand meint dieselben Entitaeten wie die Module, die sie noch selbst nennen -------------------------------------------------
SM = importlib.import_module("custom_components.foxhome.schatten_meldungen")
SL = importlib.import_module("custom_components.foxhome.schatten_laden")
SF = importlib.import_module("custom_components.foxhome.schatten_fahrtenbuch")
SB = importlib.import_module("custom_components.foxhome.schatten_box")
FE = importlib.import_module("custom_components.foxhome.fahrtenbuch_eigen")
LE = importlib.import_module("custom_components.foxhome.laden_eigen")
BE = importlib.import_module("custom_components.foxhome.box_eigen")
HELFER_NAMEN = ((SM, "HELFER"), (SL, "HELFER"), (SF, "MERK"), (SF, "ZAHLEN"), (FE, "PARKPLATZ"), (FE, "VERSATZ_HELFER"),
                (FE, "MERKZETTEL"), (LE, "ZIELE"), (LE, "MERKER"))
check("D01 das Auto: Kalender und Handy wie Baustein 2, Kalender und Meldung wie das Fahrtenbuch; seit Stufe 5c2b (12.12.2026) nennt "
      "das Auto keinen Helfer mehr (Waechter, Parkplatz, Versatz, Lademodus und Abfahrten fuehrt FOXhome selbst), kein Modul nennt noch "
      "einen, und die Rollen der Helfer stehen in den Quellen mit None",
      bestand.AUTO["kalender"] == SM.KALENDER == SF.KALENDER
      and SM.HANDY == ("notify", bestand.HANDY) and SL.HANDY == ("notify", bestand.HANDY)
      and bestand.AUTO["meldung"] == SF.NAMEN.meldung_id and not set(MIG.SAAT_ROLLEN) & set(bestand.AUTO)
      and SM.QUELLEN["waechter"] is None and SF.QUELLEN["km_versatz"] is None and SL.QUELLEN["vk1_an"] is None
      and SL.QUELLEN["vk2_an"] is None and not [f"{m.__name__}.{n}" for m, n in HELFER_NAMEN if hasattr(m, n)],
      [f"{m.__name__}.{n}" for m, n in HELFER_NAMEN if hasattr(m, n)])
check("D02 die Wallbox: die drei Schalter wie die Rollen der Box (schatten_box.QUELLEN) und die Ziele ihrer Wache, das Geraet wie "
      "FOXhomes Box",
      all(bestand.WALLBOX[k] == SB.QUELLEN[k] for k in (E.BOX_LADEN, E.BOX_VERFUEGBAR, E.BOX_FREIGABE))
      and set(SB.BOX_ZIELE) == f_anlage.box_ziele - {bestand.WALLBOX["geraet"]}
      # seit 4c, drittem Teil, liest FOXhomes Box die Ziele ihrer Wache aus den Stellen ihres Haushalts (im Bestand dieselben)
      and SB.BESTAND.box_ziele == SB.BOX_ZIELE == SB.stellen(bestand.haushalt()).box_ziele
      and BE.NAMEN.geraet == bestand.WALLBOX["geraet"] == "charger" and BE.NAMEN.praefix == "sensor.charger")
GE = importlib.import_module("custom_components.foxhome.geraete_eigen")
check("D03 die Geraete: FOXdev meldet seine Liste beim Vorbereiten und bei jeder neuen Einstellung (geraete_eigen._geraete_melden), mit "
      "dem Parser des Kerns (nur gueltige Eintraege); die Geraeteliste der Anlage hat vier Dosen, alle switch, ohne Wiederholung",
      "self._geraete_melden()" in open(GE.__file__, encoding="utf-8").read().split("def vorbereiten", 1)[1].split("def _optionen_von", 1)[0]
      and "self._geraete_melden()" in open(GE.__file__, encoding="utf-8").read().split("def _optionen_schreiben", 1)[1].split("def ", 1)[0]
      and len(dosen_anlage) == 4 and len(set(dosen_anlage)) == 4 and all(E.domaene(d) == "switch" for d in dosen_anlage))
box_lesen = dict(BOX_X, status="switch.box_status", zaehler="sensor.box_zaehler", einheit="sensor.box einheit")
h_lesen = E.Haushalt(teile=[E.Teil(E.WALLBOX, "w1", "Box", box_lesen)])
check("A18 die Rollen, die FOXhome an der Box nur liest, sind sensor-Entitaeten; eine andere steht in den Maengeln und gibt nichts frei",
      len(E.maengel(h_lesen)) == 2 and E.freigaben(h_lesen).erlaubt == f_box.erlaubt - {("notify", "handy_a", "handy_a")}
      and set(E.BOX_GELESEN) == {"status", "leistung", "strom", "zaehler", "sitzung", "transaktion", "stoppgrund", "soc", "merkmale",
                                 "einheit"}, E.maengel(h_lesen))
LISTE_X = [{"name": "Spuelen", "switch_entity_id": "switch.d1", "power_entity_id": "sensor.d1_w", "profile": "dishwasher"}, "kein Eintrag",
           {"name": "ohne Dose", "power_entity_id": "sensor.x"}, {"switch_entity_id": "switch.d2"}, {"switch_entity_id": ""},
           {"name": " Waschen ", "switch_entity_id": "switch.d3", "power_entity_id": "sensor.d3_w", "profile": "washer"}]
gx = E.geraete_aus_liste(LISTE_X)
check("A19 geraete_aus_liste: je Eintrag mit Dose ein Geraet in der Reihenfolge der Liste, Kennung 'geraet_' und die Dose, Titel der "
      "Name (ohne Namen die Dose), Dose, Leistung und Klasse als Rollen; ohne Dose und was kein Woerterbuch ist, bleibt liegen",
      [t.kennung for t in gx] == ["geraet_switch.d1", "geraet_switch.d2", "geraet_switch.d3"]
      and [t.titel for t in gx] == ["Spuelen", "switch.d2", "Waschen"] and all(t.art == E.GERAET for t in gx)
      and dict(gx[0].daten) == {"dose": "switch.d1", "leistung": "sensor.d1_w", "klasse": "dishwasher"}
      and dict(gx[1].daten) == {"dose": "switch.d2"} and E.geraete_aus_liste([]) == () and E.maengel(E.Haushalt(teile=gx)) == [],
      [(t.kennung, t.titel, dict(t.daten)) for t in gx])
h_vorher = E.Haushalt(haupt={E.HANDYS: ("handy_a",)}, teile=[auto, g1, box, g2])
h_nachher = E.mit_geraeten(h_vorher, list(gx[:2]) + [auto])
check("A20 mit_geraeten: dieselben anderen Teile vorn in ihrer Reihenfolge, dahinter genau die neuen Geraete (die alten sind weg, ein "
      "Teil anderer Art bleibt liegen), der Haupteintrag bleibt; ohne Geraete keine Zeile der Geraete",
      [t.kennung for t in h_nachher.teile] == ["a1", "w1", "geraet_switch.d1", "geraet_switch.d2"] and h_nachher.haupt == h_vorher.haupt
      and E.freigaben(E.mit_geraeten(h_vorher, ())).erlaubt == E.freigaben(E.Haushalt(h_vorher.haupt, [auto, box])).erlaubt
      and {z[2] for z in E.freigaben(h_nachher).nur_5a if z[0] == "switch"} == {"switch.d1", "switch.d2"},
      [t.kennung for t in h_nachher.teile])
h_leistung = E.Haushalt(teile=[E.Teil(E.GERAET, "g1", "G", {"dose": "switch.d1", "leistung": "switch.d1_w"}),
                               E.Teil(E.GERAET, "g2", "G", {"dose": "switch.d2"})])
check("A21 der Leistungsmesser eines Geraets ist ein sensor, sonst ein Mangel; ohne Leistungsmesser keiner (die Freigaben haengen nur an "
      "der Dose)",
      E.maengel(h_leistung) == ["Geraet g1: Leistung keine sensor-Entitaet: 'switch.d1_w'"]
      and len(E.freigaben(h_leistung).nur_5a) == 6, E.maengel(h_leistung))
z_alles = E.zusammenfassung(f_alles)
z_umgekehrt = E.zusammenfassung(E.freigaben(E.Haushalt(haupt={E.HANDYS: ("handy_a",)}, teile=[g2, g1, box, auto]), ZUSATZ))
z_anders = E.zusammenfassung(E.freigaben(E.Haushalt(haupt={E.HANDYS: ("handy_a",)}, teile=[auto, box, g1]), ZUSATZ))
check("A22 die Zusammenfassung: Zahl der Zeilen, von 5a und 5b und der Ziele der Box, dazu eine Pruefsumme, die an jeder Zeile haengt "
      "und nicht an der Reihenfolge der Teile",
      {k: v for k, v in z_alles.items() if k != "pruefsumme"} == {"zeilen": 21, "5a": 6, "5b": 4, "box": 4}
      and len(z_alles["pruefsumme"]) == 16 and z_umgekehrt == z_alles and z_anders["pruefsumme"] != z_alles["pruefsumme"]
      and z_anders["zeilen"] == 17, (z_alles, z_anders))
auto_lesen = dict(AUTO_X, tracker="sensor.t", zuendung="binary_sensor.z", ladestand="sensor.l", app="sensor.app x", name=7, modell=" ")
h_auto_lesen = E.Haushalt(teile=[E.Teil(E.AUTO, "a1", "Auto", auto_lesen)])
check("A23 seit 4b, viertem Teil: was FOXhome am Auto nur liest, steht mit seiner Domaene im Modell (27 Rollen, bis Stufe 5c2b 65, keine "
      "ist ein Ziel); "
      "eine Entitaet einer anderen Domaene oder mit Leerzeichen und ein Name oder Modell, das kein Text ist, stehen in den Maengeln; "
      "frei gibt das nichts",
      sorted(E.maengel(h_auto_lesen)) == sorted(["Auto tracker: keine device_tracker-Entitaet: 'sensor.t'",
                                                 "Auto app: keine sensor-Entitaet: 'sensor.app x'", "Auto name: kein Text: 7",
                                                 "Auto modell: kein Text: ' '"])
      and E.freigaben(h_auto_lesen).erlaubt == f_auto.erlaubt and len(E.AUTO_GELESEN) == 27
      and not set(E.AUTO_GELESEN) & {r for r, *_ in E._AUTO_ZIELE} and not {E.AUTO_NAME, E.AUTO_MODELL, E.AUTO_MELDUNG} & set(E.AUTO_GELESEN),
      E.maengel(h_auto_lesen))
check("D04 die Felder der Freigaben in dieser Reihenfolge (die Integration liest sie mit Namen)",
      [f.name for f in dataclasses.fields(E.Freigaben)] == ["erlaubt", "nur_5a", "nur_5b", "box_ziele", "ziele_3b", "handys"])

# --- E: die Box steht nur im Bestand --------------------------------------------------------------------------------------------------
import ast  # noqa: E402

KA = importlib.import_module("custom_components.foxhome.katalog")
SA = importlib.import_module("custom_components.foxhome.schatten")
SV = importlib.import_module("custom_components.foxhome.schatten_verlauf")
PQ = importlib.import_module("custom_components.foxhome.pv_quellen") if _pfad.MIT_PV else None  # privat (Stufe 6c)
W = bestand.WALLBOX
ORDNER = os.path.join(_pfad.WURZEL, "custom_components", "foxhome")


def texte(pfad):
    """Die Zeichenketten einer Datei ohne Docstrings (Kommentare stehen nicht im Baum)."""
    baum = ast.parse(open(pfad, encoding="utf-8").read())
    doc = set()
    for k in ast.walk(baum):
        if isinstance(k, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and k.body:
            erster = k.body[0]
            if isinstance(erster, ast.Expr) and isinstance(erster.value, ast.Constant) and isinstance(erster.value.value, str):
                doc.add(id(erster.value))
    return [k.value for k in ast.walk(baum) if isinstance(k, ast.Constant) and isinstance(k.value, str) and id(k) not in doc]


box_ids = {v for k, v in W.items() if k != E.BOX_ART}
funde = {}
for wurzel, _ordner, dateien in os.walk(ORDNER):
    for name in dateien:
        rel = os.path.relpath(os.path.join(wurzel, name), ORDNER)
        if not name.endswith(".py") or rel in ("anlage.py", "pv_quellen.py"):
            continue
        treffer = sorted({s for s in texte(os.path.join(wurzel, name))
                          if s in box_ids or s.startswith(("sensor.charger_", "switch.charger_", "number.charger_", "button.charger_"))})
        if treffer:
            funde[rel] = treffer
check("E01 die Entitaeten der Box und ihr ocpp-Geraet stehen nur im Bestand: keine Zeichenkette der Integration ausser anlage.py "
      "(seit Stufe 6b; davor bestand.py) nennt "
      "sie (ohne Docstrings), auch keine andere Entitaet der ocpp-Box; ausgenommen die PV-Rechnung des Betreibers (pv_quellen.py)",
      funde == {} and len(box_ids) == 14, funde)
katalog_box = {g.name: g.entity_id for g in KA.katalog() if g.name.startswith("wallbox_")}
check("E02 die Leser nehmen die Box aus dem Bestand: der Katalog (9 Groessen), die Rollen und die Einheit der Box, ihr Geraet, Ladestand "
      "(Zaehler, Leistung, Stecker), Anzeige (Leistung), Laden (Transaktion), Fahrtenbuch (Zaehler, Leistung der Spur), Verlauf (Zaehler)",
      katalog_box == {"wallbox_status": W["status"], "wallbox_w": W["leistung"], "wallbox_strom_a": W["strom"],
                      "wallbox_zaehler_kwh": W["zaehler"], "wallbox_sitzung_kwh": W["sitzung"], "wallbox_transaktion": W["transaktion"],
                      "wallbox_stoppgrund": W["stoppgrund"], "wallbox_freigabe": W["laden_schalter"], "wallbox_soc": W["soc"]}
      and SB.QUELLEN == {k: W[k] for k in ("status", "transaktion", "freigabe", "laden_schalter", "verfuegbar_schalter", "merkmale")}
      and SB.EINHEIT == W["einheit"] and (SA.QUELLEN["zaehler"], SA.QUELLEN["leistung"], SA.QUELLEN["stecker"]) == (W["zaehler"],
                                                                                                                W["leistung"], W["status"])
      and SM.QUELLEN["leistung"] == W["leistung"] and SL.QUELLEN["transaktion"] == W["transaktion"]
      and SF.QUELLEN["zaehler"] == W["zaehler"] and SF.SPUR_STANDZEIT["box"] == W["leistung"] and SV.AUTO_ZAEHLER_BOX == W["zaehler"]
      and (PQ is None or PQ.PvLeser.wallbox_statistik == W["zaehler"]), katalog_box)

dosen_funde, schreibhilfen = {}, {}
for wurzel, _ordner, dateien in os.walk(ORDNER):
    for name in dateien:
        if name.endswith(".py"):
            rel = os.path.relpath(os.path.join(wurzel, name), ORDNER)
            treffer = sorted({s for s in texte(os.path.join(wurzel, name)) if any(d in s for d in dosen_anlage)
                              and "Schreibweise pruefen" not in s})
            hilfe = [s for s in texte(os.path.join(wurzel, name)) if any(d in s for d in dosen_anlage) and "Schreibweise pruefen" in s]
            if hilfe:
                schreibhilfen[rel] = len(hilfe)
            if treffer:
                dosen_funde[rel] = treffer
check("E03 keine Zeichenkette der Integration (ohne Docstrings, auch nicht der Bestand) nennt eine Dose der Anlage: die Geraete stehen nur "
      "in FOXdevs Geraeteliste; seit Stufe 6b auch nicht mehr die Schreibhilfe in FOXplugs' Fehlermeldungen ('Schreibweise "
      "pruefen', vier in geraete_dienste.py, eine im Kern: jetzt ohne Dose der Anlage)",
      dosen_funde == {} and len(dosen_anlage) == 4 and schreibhilfen == {},
      (dosen_funde, schreibhilfen))

# --- seit 4b, viertem Teil: das Auto steht nur im Bestand ----------------------------------------------------------------------------
SPV = importlib.import_module("custom_components.foxhome.schatten_pv") if _pfad.MIT_PV else None  # privat (Stufe 6c)
QW = importlib.import_module("custom_components.foxhome.quellenweiche")
auto_ids = {v for v in bestand.AUTO.values() if "." in v}
auto_texte = auto_ids | {bestand.AUTO[E.AUTO_MELDUNG], bestand.HANDY}
ALTES_AUTO = re.compile(r"(sensor|binary_sensor|input_[a-z]+|device_tracker|calendar)\.(muster20|muster04)_")
auto_funde, pv_funde = {}, {}
for wurzel, _ordner, dateien in os.walk(ORDNER):
    for name in dateien:
        rel = os.path.relpath(os.path.join(wurzel, name), ORDNER)
        if not name.endswith(".py") or rel == "anlage.py":
            continue
        treffer = sorted({s for s in texte(os.path.join(wurzel, name))
                          if s in auto_texte or ALTES_AUTO.match(s) or "muster04" in s.lower()})
        if treffer:
            (pv_funde if rel in ("pv_quellen.py", "schatten_pv.py") else auto_funde)[rel] = treffer
check("E04 seit 4b, viertem Teil: die Entitaeten des Autos, die Kennung seiner Meldung, sein Modell und das Handy stehen nur im Bestand "
      "(keine Zeichenkette der Integration ausser anlage.py, seit Stufe 6b; davor bestand.py; ohne Docstrings; auch keine andere muster20-Entitaet); ausgenommen die "
      "PV-Rechnung des Betreibers (pv_quellen.py liest den Ladestand, schatten_pv.py ihre drei Sensoren). Fest bleiben die alten "
      "Automationen (Riegel der Uebernahme), die Ereignisse der Kurzbefehle und die Kennungen der Meldungen und Knoepfe (seit Stufe 6b "
      "ebenfalls in anlage.py; ohne sie neutrale Vorgaben)",
      auto_funde == {} and pv_funde == ({"pv_quellen.py": [bestand.AUTO["ladestand"]],
                                         "schatten_pv.py": sorted([SPV.SENSOR_AUSBLICK, SPV.SENSOR_RECHNUNG, SPV.SENSOR_SPEICHER])}
                                        if _pfad.MIT_PV else {})
      and len(auto_ids) == 28, (auto_funde, pv_funde))  # bis Stufe 5c2b 73 (dazu die 45 Saat-Rollen)


def _ohne_url(namen) -> dict:
    """Die Namen ohne den Link der Meldungen (seit 4b, fuenftem Teil aus dem Haupteintrag; den prueft E07)."""
    return {k: v for k, v in dataclasses.asdict(namen).items() if k != "url"}


# Seit Stufe 5c2a (12.12.2026) die Zeile des km-Stands (Erzeuger 4a fuer Leser 2): sie nennt die Vorlage, die 2 bis dahin selbst las (E05c)
ZEILEN_5C2A = {"km_stand"}


def leser_pruefsumme() -> str:
    """Was die Leser des Autos lesen (Quellen, Vorlagen, Kalender, Automationen, Ereignisse, Namen und Handy von 1, 2, 3a und 4a, die
    Tafel der Quellenweiche; bis Stufe 5c2b auch Helfer, Merkzettel und Zahlen), als Pruefsumme: jede andere Entitaet, Rolle oder
    Reihenfolge der Schluessel aendert sie nicht, jeder andere Wert schon. Die Tafel ohne die Zeilen der Einstellungen des Autos (Erzeuger
    5c, seit Stufe 5c1): die nannten bis 5c2b dieselben Helfer, die die Leser bis dahin selbst lasen (E05b); ebenso ohne die Zeile des
    km-Stands (seit 5c2a, E05c)."""
    teile = {
        "1": {"QUELLEN": SA.QUELLEN, "HA": [SA.HA_SCHAETZUNG, SA.HA_LADEART, SA.HA_VOM_AUTO], "NAME": SA.AUTO_NAME},
        "2": {"QUELLEN": SM.QUELLEN, "VORLAGEN": SM.VORLAGEN, "HANDY": list(SM.HANDY), "KALENDER": SM.KALENDER,
              "NAMEN": _ohne_url(SM.NAMEN)},
        "3a": {"QUELLEN": SL.QUELLEN, "VORLAGEN": SL.VORLAGEN, "AUTOMATIONEN": SL.AUTOMATIONEN, "HANDY": list(SL.HANDY),
               "NAMEN": _ohne_url(SL.NAMEN)},
        "4a": {"QUELLEN": SF.QUELLEN, "SPUR_STANDZEIT": SF.SPUR_STANDZEIT, "KALENDER": SF.KALENDER, "AUTOMATIONEN": SF.AUTOMATIONEN,
               "EREIGNISSE": SF.EREIGNISSE, "NAMEN": dataclasses.asdict(SF.NAMEN)},
        "weiche": {k: r.entitaet for k, r in QW.TAFEL.items() if r.erzeuger != "5c" and k not in ZEILEN_5C2A},
    }
    return hashlib.sha256(json.dumps(teile, sort_keys=True).encode("utf-8")).hexdigest()[:16]


check("E05 seit 4b, viertem Teil: die Leser nehmen das Auto aus dem Bestand und lesen dieselben Entitaeten wie vor dem Umbau "
      "(Pruefsumme, gerechnet am Stand e2e156c); die Rollen, die ein Modul anders nennt: Ziel des Autos (1) und Ladeziel (2), Ladestand "
      "(2, 3a, 4a und die Vorlage von 1), Tracker (2), Name und Modell; die Quellenweiche nimmt ihre Rollen aus dem Bestand. Seit Stufe "
      "5c2b (12.12.2026) liest keiner mehr einen Helfer: in den Quellen None (auch der Akku von 4a), in der Tafel der Quellenweiche "
      "ebenso (die 7 Helfer und die 12 Einstellungen, genau die Saat-Rollen der Tafel); aus dem Bestand nimmt sie seitdem 4 statt 11",
      summe_gleich(leser_pruefsumme(), PRUEFSUMME_LESER) and SA.QUELLEN["ziel"] == bestand.AUTO["auto_ziel"]
      and SM.QUELLEN["ziel"] == bestand.AUTO["ladeziel"] and SA.HA_SCHAETZUNG == bestand.AUTO["ladestand"]
      and SM.QUELLEN["soc"] == SL.QUELLEN["soc"] == SF.QUELLEN["schaetzung"] == bestand.AUTO["ladestand"]
      and SF.QUELLEN["akku"] is None and SM.QUELLEN["ort"] == SF.QUELLEN["tracker"] == bestand.AUTO["tracker"]
      and sum(k in bestand.AUTO for k, r in QW.TAFEL.items() if r.erzeuger != "5c" and k not in ZEILEN_5C2A) == 4
      and {k for k, r in QW.TAFEL.items() if r.entitaet is None} == set(QW.TAFEL) & set(MIG.SAAT_ROLLEN)
      and len(set(QW.TAFEL) & set(MIG.SAAT_ROLLEN)) == 19
      and all(QW.TAFEL[k].entitaet == bestand.AUTO[k] for k in QW.TAFEL if k in bestand.AUTO)
      and SA.AUTO_NAME == bestand.AUTO[E.AUTO_NAME] and SM.NAMEN.modell == bestand.AUTO[E.AUTO_MODELL], leser_pruefsumme())

# seit Stufe 5c1 (12.12.2026): die Einstellungen des Autos als zwoelf Zeilen der Tafel mit dem Erzeuger 5c; ihre Entitaet war bis 5c2b der
# Helfer aus dem Untereintrag (die Saat der Uebernahme), und jeder ihrer Leser las bis dahin genau diesen Helfer selbst (am Stand 7f7e827
# geprueft). Seit Stufe 5c2b nennt der Untereintrag die Helfer nicht mehr: die Zeilen stehen ohne alte Entitaet, und kein Leser liest eine
# Einstellung aus HA
FE = importlib.import_module("custom_components.foxhome.foxcar_einstellungen")
zeilen_5c = {k: r for k, r in QW.TAFEL.items() if r.erzeuger == "5c"}
gelesen_5c = {"2": dict(SM.QUELLEN), "3a": dict(SL.QUELLEN), "4a": dict(SF.QUELLEN)}
check("E05b seit Stufe 5c1: die zwoelf Einstellungen des Autos stehen mit dem Erzeuger 5c in der Tafel, je mit FOXhomes Entitaet (Zustand); "
      "seit Stufe 5c2b ohne alte Entitaet, und kein Leser einer Einstellung nennt eine in seinen Quellen (None oder gar nicht; Akku netto "
      "bei 4a als Akku)",
      sorted(zeilen_5c) == sorted(FE.FELDER)
      and all(r.entitaet is None and r.foxhome is not None and r.foxhome[1] is None for r in zeilen_5c.values())
      and all(gelesen_5c[b].get(rolle) is None for r in zeilen_5c.values() for b, rolle in r.leser),
      [(k, b, rolle) for k, r in zeilen_5c.items() for b, rolle in r.leser if gelesen_5c[b].get(rolle) is not None])

# seit Stufe 5c2a (12.12.2026): der km-Stand als Zeile der Tafel mit dem Erzeuger 4a; ihre Entitaet ist die alte Vorlage aus dem
# Untereintrag, und Baustein 2 las bis dahin genau diese
k5 = QW.TAFEL.get("km_stand")
check("E05c seit Stufe 5c2a: der km-Stand steht mit dem Erzeuger 4a fuer Leser 2 in der Tafel, mit der Vorlage aus dem Bestand, die "
      "Baustein 2 bis dahin selbst las; sonst ist keine Zeile dazugekommen",
      k5 is not None and (k5.erzeuger, k5.leser, k5.wert) == ("4a", (("2", "km_stand"),), "km_stand")
      and k5.entitaet == bestand.AUTO.get("km_stand") == SM.QUELLEN["km_stand"] not in (None, "")
      and {k for k, r in QW.TAFEL.items() if r.erzeuger != "5c"} >= ZEILEN_5C2A, (k5, SM.QUELLEN.get("km_stand")))

# --- seit 4b, fuenftem Teil: der Haupteintrag ------------------------------------------------------------------------------------------
KMELD = importlib.import_module("custom_components.foxhome.kern.meldungen")
KLADEN = importlib.import_module("custom_components.foxhome.kern.laden")
KGMELD = importlib.import_module("custom_components.foxhome.kern.geraete_meldungen")
VQ = importlib.import_module("custom_components.foxhome.verlauf_quellen")
h_haupt = E.Haushalt(haupt={E.HANDYS: ("handy_a",), "netz_w": "sensor.n", "netz_l1_w": "weather.l1", "wetter": "sensor.w",
                            "anwesenheit": "person.p", "aussen_c": "weather.a", "arbeitspreis": "weather.x",
                            E.HAUPT_DASHBOARD: "dash"})
m_haupt = E.maengel(h_haupt)
PFADE = ("/x", "/x/", "/x-y/z", "/", "//", "x", "/a b", "/a\tb", "", 7)
pfad_gut = [E.maengel(E.Haushalt(haupt={E.HAUPT_DASHBOARD: p})) == [] for p in PFADE]
check("A24 seit 4b, fuenftem Teil: was FOXhome im Haupteintrag nur liest, steht mit seiner Domaene im Modell (9 Rollen: Netzzaehler, "
      "Wetter, Aussentemperatur, Anwesenheit; den Strompreis kennt der Kern nicht, H03); eine Entitaet der falschen Domaene und ein Pfad des Dashboards, der keiner ist "
      "(ohne Schraegstrich vorn, nur Schraegstriche, mit Leerzeichen, leer, keine Zeichenkette), sind Maengel; nichts davon gibt etwas "
      "frei; der Link einer Ansicht haengt sie an den Pfad",
      len(E.HAUPT_GELESEN) == 9 and not any("preis" in r for r in E.HAUPT_GELESEN) and E.HANDYS not in E.HAUPT_GELESEN and E.HAUPT_DASHBOARD not in E.HAUPT_GELESEN
      and sorted(m_haupt) == sorted(["Haupteintrag netz_l1_w: keine sensor-Entitaet: 'weather.l1'",
                                     "Haupteintrag wetter: keine weather-Entitaet: 'sensor.w'",
                                     "Haupteintrag aussen_c: keine sensor-Entitaet: 'weather.a'",
                                     "Haupteintrag dashboard: kein Pfad: 'dash'"])
      and pfad_gut == [True, True, True, False, False, False, False, False, False, False]
      and E.freigaben(h_haupt) == E.freigaben(E.Haushalt(haupt={E.HANDYS: ("handy_a",)}))
      and E.link("/d", "foxcar") == "/d/foxcar" and E.link("/d/", "foxdev") == "/d/foxdev",
      (m_haupt, pfad_gut))

haupt_b = bestand.haushalt().haupt
summe_haupt = hashlib.sha256(json.dumps(sorted(bestand.HAUPT.items())).encode("utf-8")).hexdigest()[:16]
check("C07 seit 4b, fuenftem Teil: der Haupteintrag des Bestands traegt genau die bekannten Rollen (9 gelesene, die zwei des "
      "Strompreises mit ihrer Domaene beim Verlauf und den Pfad des "
      "Dashboards), alle verschieden und ohne Maengel; der Haushalt der Anlage fuehrt sie neben dem Handy (die Freigaben bleiben); die "
      "Links der Meldungen sind die bisherigen (FOXcar fuer Laden und Auto, FOXdev fuer die Geraete)",
      set(bestand.HAUPT) == set(E.HAUPT_GELESEN) | set(VQ.PREIS_ROLLEN) | {E.HAUPT_DASHBOARD} and len(set(bestand.HAUPT.values())) == 12
      and all(E.domaene(bestand.HAUPT[r]) == d for r, d in VQ.PREIS_ROLLEN.items())
      and dict(haupt_b) == {E.HANDYS: (bestand.HANDY,), **bestand.HAUPT} and E.maengel(bestand.haushalt()) == []
      and summe_gleich(summe_haupt, PRUEFSUMME_HAUPT) and bestand.LINK_FOXCAR == KMELD.URL_FOXCAR == KLADEN.URL_FOXCAR
      and bestand.LINK_FOXDEV == KGMELD.URL_FOXHOME and E.zusammenfassung(uebernahme.FREIGABEN)["pruefsumme"] == E.zusammenfassung(
          E.freigaben(E.Haushalt(haupt={E.HANDYS: (bestand.HANDY,)}, teile=bestand.haushalt().teile),
                      uebernahme.ZUSAETZLICH))["pruefsumme"],
      summe_haupt)

haupt_ids = {v for k, v in bestand.HAUPT.items() if k != E.HAUPT_DASHBOARD}
netz_praefix = os.path.commonprefix([bestand.HAUPT[r] for r in E.HAUPT_GELESEN if r.startswith("netz_")])
pfad_anlage = bestand.HAUPT[E.HAUPT_DASHBOARD]
haupt_funde = {}
for wurzel, _ordner, dateien in os.walk(ORDNER):
    for name in dateien:
        rel = os.path.relpath(os.path.join(wurzel, name), ORDNER)
        if not name.endswith(".py") or rel == "anlage.py":
            continue
        treffer = sorted({s for s in texte(os.path.join(wurzel, name))
                          if s in haupt_ids or (len(netz_praefix) > 8 and s.startswith(netz_praefix)) or pfad_anlage in s})
        if treffer:
            haupt_funde[rel] = treffer
check("E06 seit 4b, fuenftem Teil: die Entitaeten des Haupteintrags (Netzzaehler, Wetter, Aussentemperatur, Anwesenheit, Strompreis) "
      "und der Pfad des Dashboards stehen nur im Bestand (keine Zeichenkette ausser anlage.py, seit Stufe 6b; davor bestand.py; ohne "
      "Docstrings; auch keine andere Entitaet des Netzzaehlers); ausgenommen der Preis der PV-Rechnung des Betreibers und die Vorgaben "
      "der Links im Kern (die Integration setzt sie aus dem Bestand, E07). Der Rueckfall des Netzzaehlers in FOXcores Bilanz "
      "(kern/haus_bilanz.py) ist seit Stufe 6b weg; dazu die Vorgabe ohne Bestand (bestand.DASHBOARD, der Pfad der Vorlage, hier "
      "gleich dem der Anlage)",
      haupt_funde == {**({"pv_quellen.py": [bestand.HAUPT["arbeitspreis"]]} if _pfad.MIT_PV else {}), "bestand.py": [bestand.DASHBOARD],
                      os.path.join("kern", "meldungen.py"): [bestand.LINK_FOXCAR], os.path.join("kern", "laden.py"): [bestand.LINK_FOXCAR],
                      os.path.join("kern", "geraete_meldungen.py"): [bestand.LINK_FOXDEV]}
      and len(haupt_ids) == 11 and len(netz_praefix) > 8, haupt_funde)


def haupt_leser_pruefsumme() -> str:
    """Was die Leser des Haupteintrags lesen (die neun Groessen des Katalogs, die Preise des Verlaufs, die Links der Meldungen von
    FOXcar und FOXdev), als Pruefsumme wie leser_pruefsumme."""
    teile = {"katalog": {g.name: g.entity_id for g in KA.katalog() if g.name in E.HAUPT_GELESEN},
             "verlauf": [VQ.ARBEITSPREIS, VQ.GRUNDPREIS], "links": [SM.NAMEN.url, SL.NAMEN.url, bestand.LINK_FOXDEV]}
    return hashlib.sha256(json.dumps(teile, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def im_baum(rel: str, name: str, attribut: str = "") -> int:
    """Wie oft eine Datei der Integration den Namen liest (mit attribut: name.attribut)."""
    baum = ast.parse(open(os.path.join(ORDNER, rel), encoding="utf-8").read())
    if attribut:
        return sum(isinstance(k, ast.Attribute) and k.attr == attribut and isinstance(k.value, ast.Name) and k.value.id == name
                   for k in ast.walk(baum))
    return sum(isinstance(k, ast.Name) and k.id == name and isinstance(k.ctx, ast.Load) for k in ast.walk(baum))


katalog_haupt = {g.name: g.entity_id for g in KA.katalog() if g.name in E.HAUPT_GELESEN}
check("E07 seit 4b, fuenftem Teil: die Leser nehmen den Haupteintrag aus dem Bestand und lesen dasselbe wie vor dem Umbau (Pruefsumme, "
      "gerechnet am Stand c4a1580): die neun Groessen des Katalogs, die Preise des Verlaufs und die Links der Meldungen (Meldungen und "
      "Laden ueber ihre Namen, im Kern steht der Link nur noch als Vorgabe; FOXdev ueber den Bestand); seit 4c, drittem Teil, alle drei "
      "aus dem Pfad im Haupteintrag ihres Haushalts (einrichtung.ansicht), keiner mehr aus bestand.LINK_*",
      summe_gleich(haupt_leser_pruefsumme(), PRUEFSUMME_HAUPT_LESER) and len(katalog_haupt) == 9
      and katalog_haupt == {r: bestand.HAUPT[r] for r in katalog_haupt}
      and (VQ.ARBEITSPREIS, VQ.GRUNDPREIS) == (bestand.HAUPT["arbeitspreis"], bestand.HAUPT["grundpreis"])
      and SM.NAMEN.url == SL.NAMEN.url == bestand.LINK_FOXCAR
      and im_baum(os.path.join("kern", "meldungen.py"), "URL_FOXCAR") == 1 and im_baum(os.path.join("kern", "laden.py"), "URL_FOXCAR") == 1
      and im_baum("schatten_meldungen.py", "bestand", "LINK_FOXCAR") == 0 and im_baum("schatten_laden.py", "bestand", "LINK_FOXCAR") == 0
      and im_baum("schatten_meldungen.py", "E", "ansicht") == 1 and im_baum("schatten_laden.py", "E", "ansicht") == 1
      and im_baum("geraete_eigen.py", "bestand", "LINK_FOXDEV") == 0 and im_baum("geraete_eigen.py", "einrichtung", "ansicht") == 1
      and E.ansicht(bestand.haushalt(), "foxdev") == bestand.LINK_FOXDEV and im_baum("geraete_eigen.py", "M", "URL_FOXHOME") == 0,
      (haupt_leser_pruefsumme(), katalog_haupt))


# Stufe 4c, erster Teil (11.12.2026): der Haushalt in HAs Eintrag
import types  # noqa: E402


def json_runde(x):
    return json.loads(json.dumps(x))


def als_untereintraege(teile):
    """Wie HA sie nach dem Speichern zurueckgibt: Objekte mit subentry_type, unique_id, title, data (JSON-Runde)."""
    return [types.SimpleNamespace(subentry_type=t.art, unique_id=t.kennung, title=t.titel, data=json_runde(dict(t.daten))) for t in teile]


h_anlage = E.mit_geraeten(bestand.haushalt(), E.geraete_aus_liste(_teile_welt.GERAETELISTE_ANLAGE))
u_anlage = E.untereintraege(h_anlage)
h_zurueck = E.haushalt_aus_eintrag(json_runde(E.eintrag_daten(h_anlage)), als_untereintraege(u_anlage))
check("F01 der Haushalt der Anlage geht ohne Verlust durch HAs Eintrag und zurueck (Daten des Eintrags und sechs Untereintraege: Auto, "
      "Wallbox, vier Geraete; die Daten schon so, wie HA sie nach dem Laden zurueckgibt): derselbe Haushalt, dieselben Freigaben (32 Zeilen, Pruefsumme wie C03), keine Maengel",
      h_zurueck == h_anlage and [t.art for t in u_anlage] == [E.AUTO, E.WALLBOX] + [E.GERAET] * 4 and u_anlage == h_anlage.teile
      and wie_anlage(E.zusammenfassung(E.freigaben(h_zurueck, uebernahme.ZUSAETZLICH)))
      and E.maengel(h_zurueck) == [] and h_zurueck.haupt[E.HANDYS] == (bestand.HANDY,)
      and E.eintrag_daten(h_anlage) == json_runde(E.eintrag_daten(h_anlage)) and E.eintrag_daten(h_anlage)[E.HANDYS] == [bestand.HANDY],
      (h_zurueck.haupt, [t.kennung for t in h_zurueck.teile]))

zweites_auto = E.Teil(E.AUTO, "auto2", "B", {"kalender": "calendar.b"})
zweite_box = E.Teil(E.WALLBOX, "wallbox2", "Box 2", BOX_X)
h_viel = E.Haushalt(teile=(E.Teil("rakete", "r", "R"), E.Teil(E.AUTO, "", "leer"), E.Teil(E.AUTO, "auto", "A", AUTO_X),
                           zweites_auto, E.Teil(E.WALLBOX, "wallbox", "Box", BOX_X), zweite_box,
                           E.Teil(E.GERAET, "geraet_switch.d1", "D1", {"dose": "switch.d1"}),
                           E.Teil(E.GERAET, "geraet_switch.d1", "D1 doppelt", {"dose": "switch.d1"}),
                           E.Teil(E.SPEICHER, "speicher_1", "S", {}), E.Teil(E.AUTO, "  ", "nur Leerzeichen")))
check("F02 untereintraege: nur bekannte Arten mit Kennung, Auto und Wallbox je nur das erste, jede Kennung einmal (die erste), sonst in "
      "der Reihenfolge der Teile",
      [(t.art, t.kennung, t.titel) for t in E.untereintraege(h_viel)]
      == [(E.AUTO, "auto", "A"), (E.WALLBOX, "wallbox", "Box"), (E.GERAET, "geraet_switch.d1", "D1"), (E.SPEICHER, "speicher_1", "S")]
      and E.untereintraege(E.Haushalt()) == (),
      [(t.art, t.kennung) for t in E.untereintraege(h_viel)])

roh = [types.SimpleNamespace(subentry_type="rakete", unique_id="r", title="R", data={}),
       types.SimpleNamespace(subentry_type=E.AUTO, unique_id=None, title="ohne", data={}),
       types.SimpleNamespace(subentry_type=E.GERAET, unique_id="geraet_switch.d2", title=None, data={"dose": "switch.d2"}),
       types.SimpleNamespace(subentry_type=E.AUTO, unique_id="auto", title="A", data=None),
       types.SimpleNamespace(subentry_type=E.WALLBOX, unique_id=" ", title="leer", data={})]
h_roh = E.haushalt_aus_eintrag({E.HANDYS: ["h1", "h2"], "liste": ["a"], "netz_w": "sensor.n"}, roh)
check("F03 haushalt_aus_eintrag: Teile aus den Untereintraegen in ihrer Reihenfolge, unbekannte Arten und solche ohne Kennung bleiben "
      "liegen, ohne Titel ein leerer, ohne Daten keine; die Handys werden ein Tupel (andere Listen bleiben); ohne Daten ein leerer Haupteintrag",
      [(t.art, t.kennung, t.titel, dict(t.daten)) for t in h_roh.teile]
      == [(E.GERAET, "geraet_switch.d2", "", {"dose": "switch.d2"}), (E.AUTO, "auto", "A", {})]
      and h_roh.haupt == {E.HANDYS: ("h1", "h2"), "liste": ["a"], "netz_w": "sensor.n"}
      and E.haushalt_aus_eintrag(None, []) == E.Haushalt(),
      (h_roh.haupt, h_roh.teile))

g1 = E.Teil(E.GERAET, "geraet_switch.d1", "D1", {"dose": "switch.d1", "leistung": "sensor.d1_w", "klasse": "dishwasher"})
g2 = E.Teil(E.GERAET, "geraet_switch.d2", "D2", {"dose": "switch.d2"})
g3 = E.Teil(E.GERAET, "geraet_switch.d3", "D3", {"dose": "switch.d3"})
g1_name = E.Teil(E.GERAET, g1.kennung, "Spuelen", g1.daten)
g2_klasse = E.Teil(E.GERAET, g2.kennung, "D2", {"dose": "switch.d2", "klasse": "dryer"})
auto_t = E.Teil(E.AUTO, "auto", "A", AUTO_X)
check("F04 geraete_abgleich: neu in der Liste -> dazu, anderer Titel oder andere Daten -> aendern (mit dem Stand der Liste), nicht mehr "
      "in der Liste -> weg; gleiche bleiben, andere Arten zaehlen nicht, je Kennung die erste",
      E.geraete_abgleich([g1, g2, auto_t], [g1, g2, g3, auto_t]) == ((g3,), (), ())
      and E.geraete_abgleich([g1, g2], [g1_name, g2_klasse]) == ((), (g1_name, g2_klasse), ())
      and E.geraete_abgleich([g1, g2, g3], [g2]) == ((), (), (g1.kennung, g3.kennung))
      and E.geraete_abgleich([g1, g1_name], [g1, g1_name]) == ((), (), ())
      and E.geraete_abgleich([auto_t], []) == ((), (), ()) and E.geraete_abgleich([], [auto_t]) == ((), (), ())
      and E.geraete_abgleich([], []) == ((), (), ()),
      E.geraete_abgleich([g1, g2], [g1_name, g2_klasse]))

liste_anlage = E.geraete_aus_liste(_teile_welt.GERAETELISTE_ANLAGE)
u_geraete = [t for t in E.haushalt_aus_eintrag({}, als_untereintraege(u_anlage)).teile if t.art == E.GERAET]
check("F05 die Untereintraege der Geraete nach der JSON-Runde gleichen der Geraeteliste der Anlage (kein Abgleich noetig); ohne die erste "
      "der Liste waere sie weg, mit umbenannter erster zu aendern",
      E.geraete_abgleich(u_geraete, liste_anlage) == ((), (), ())
      and E.geraete_abgleich(u_geraete, liste_anlage[1:]) == ((), (), (liste_anlage[0].kennung,))
      and E.geraete_abgleich(u_geraete, (E.Teil(E.GERAET, liste_anlage[0].kennung, "anders", liste_anlage[0].daten),) + liste_anlage[1:])[1]
      == (E.Teil(E.GERAET, liste_anlage[0].kennung, "anders", liste_anlage[0].daten),),
      [t.kennung for t in u_geraete])

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
