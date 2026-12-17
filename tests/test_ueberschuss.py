"""Pruefungen fuer die Ueberschussgeraete von FOXdev (0.21.0, 17.12.2026): eine Waermepumpe oder Heizung an einem Schalter, die FOXdev
nach der Wahl aus, an oder Ueberschuss schaltet (custom_components/foxhome/kern/ueberschuss.py, ueberschuss_eigen.py).

Die Regel (Betreiber 17.12.2026): an, wenn 5 min mehr ins Netz geht, als das Geraet braucht (der Speicher laedt so zuerst); aus, wenn es
5 min aus Netz oder Speicher zieht; mindestens 30 min Lauf, dann 15 min Pause; die Werte je Geraet aenderbar; Knoepfe Aus, An, Ueberschuss.

  Teil A, der Rechenkern (rein):
  UE01-UE04  einschalten: genug Ueberschuss ueber das ganze Fenster; nicht zu frueh, nicht zu wenig, Abgabe eines Speichers zaehlt ab
  UE05-UE08  ausschalten: Mindestlauf, Bezug aus Netz oder Speicher, die Toleranz, die Pause danach
  UE09-UE10  Hand geht vor; nicht erreichbar bricht die Kette ab (kein Schalten von Hand)
  UE11-UE13  Wahl an und aus gelten sofort, auch im Handbetrieb und im Probelauf (Hand geht vor); dort schaltet nur der Ueberschuss
             nicht; ein Befehl wiederholt sich erst nach der Frist,
             ohne Messung am Netz aus (aber nicht gleich nach dem Start)
  UE14-UE16  die Werte (Grenzen, Vorgabe, gespeichert), der Bedarf (eingestellt, gelernt, Vorgabe), die Geraete aus FOXdevs Liste
  UE17       ein neues Geraet: der erste Blick auf den Schalter macht die Wahl (an oder aus), das Anlegen schaltet nichts
  Teil B, Dialog und Kern:
  UE20-UE24  der Dialog "Gerät" kennt die Klasse, ohne Leistungsmesser; Uebersetzungen; der Kern laesst das Geraet still liegen
  Teil C, ein Haushalt an der HA-Attrappe, ohne anlage.py (wie bei jedem, der FOXhome aus dem oeffentlichen Repo einbaut):
  UE30-UE42  Einrichtung und Start ohne Warnung; Entitaeten, Plattform, Freigabe; ein Tag mit Handbetrieb, Ueberschuss, Mindestlauf,
             Bezug, Pause, Hand, Auswahl, Werten; der Status fuer die Karte; gespeichert und nach dem Neuladen wieder da; im
             Handbetrieb schaltet die Auswahl An oder Aus trotzdem
  UE43-UE44  neu angelegt mit laufender Waermepumpe oder mit einem Schalter, der erst spaeter erreichbar ist: kein Befehl, die Wahl
             folgt dem Schalter

    /opt/homebrew/bin/python3.14 -I -B tests/test_ueberschuss.py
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

# wie tests/test_ohne_anlage.py: der Name der Datei der Anlage ist gesperrt, es gelten die neutralen Vorgaben (anlage_werte.py)
sys.modules["custom_components.foxhome.anlage"] = None

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

U = importlib.import_module("custom_components.foxhome.kern.ueberschuss")
UE = importlib.import_module("custom_components.foxhome.ueberschuss_eigen")
E = importlib.import_module("custom_components.foxhome.kern.einrichtung")
K = importlib.import_module("custom_components.foxhome.kern.geraete")
GE = importlib.import_module("custom_components.foxhome.geraete_eigen")
CF = importlib.import_module("custom_components.foxhome.config_flow")
MIG = importlib.import_module("custom_components.foxhome.migration")
INTEGRATION = os.path.dirname(GE.__file__)

ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:2500])


# ---------------------------------------------------------------------------------------------------------------------
# Teil A: der Rechenkern
# ---------------------------------------------------------------------------------------------------------------------
T0 = 1_800_000_000.0


def reihe(netz, speicher=0.0, minuten=6.0, bis=None, schritt=30.0):
    """Proben alle schritt Sekunden ueber minuten, die letzte bei bis (ohne Angabe T0 + minuten)."""
    ende = T0 + minuten * 60.0 if bis is None else bis
    n = int(minuten * 60.0 // schritt)
    return [(ende - (n - i) * schritt, netz, speicher) for i in range(n + 1)]


def zustand(wahl="ueberschuss", ist_an=False, seit=None):
    """Ein Geraet nach dem ersten Blick: aus (ohne Pause) oder an seit `seit`."""
    z = U.Zustand(wahl=wahl)
    U.beobachten(z, ist_an, T0 - 7200.0 if seit is None else seit)
    return z


z = zustand()
e1 = U.entscheiden(z, reihe(-2000.0), T0 + 360.0)
check("UE01 aus, 6 min 2000 W ins Netz, Bedarf 1500 W (Vorgabe): einschalten", e1.soll is True and e1.grund == "ueberschuss_da", e1)
e2 = U.entscheiden(z, reihe(-2000.0, minuten=3.0), T0 + 180.0)
check("UE02 nur 3 von 5 min gemessen: noch nicht", e2.soll is None and e2.grund == "zu_wenig", e2)
e3 = U.entscheiden(z, reihe(-1400.0), T0 + 360.0)
e3b = U.entscheiden(z, reihe(-1500.0), T0 + 360.0)
check("UE03 1400 W ins Netz reichen nicht fuer 1500 W Bedarf, 1500 W reichen", e3.soll is None and e3b.soll is True, (e3, e3b))
e4 = U.entscheiden(z, reihe(-2000.0, 900.0), T0 + 360.0)
e4b = U.entscheiden(z, reihe(-2000.0, -900.0), T0 + 360.0)
check("UE04 gibt ein Speicher 900 W ab, waehrend 2000 W ins Netz gehen, bleiben 1100 W: zu wenig; laedt er, zaehlt nur das Netz",
      e4.soll is None and e4b.soll is True, (e4, e4b))

z = zustand(ist_an=True, seit=T0)
e5 = U.entscheiden(z, reihe(400.0, bis=T0 + 1500.0, minuten=10.0), T0 + 1500.0)
check("UE05 laeuft seit 25 min, zieht 400 W: Mindestlauf bis 30 min", e5.soll is None and e5.grund == "mindestlauf"
      and e5.bis == T0 + 1800.0, e5)
e6 = U.entscheiden(z, reihe(400.0, bis=T0 + 1800.0, minuten=10.0), T0 + 1800.0)
e6b = U.entscheiden(z, reihe(-20.0, 800.0, bis=T0 + 1800.0, minuten=10.0), T0 + 1800.0)
check("UE06 nach 30 min: 400 W aus dem Netz oder 800 W aus dem Speicher (kaum Einspeisung) ueber 5 min: ausschalten",
      e6.soll is False and e6.grund == "bezug" and e6b.soll is False and e6b.grund == "bezug", (e6, e6b))
e7 = U.entscheiden(z, reihe(30.0, bis=T0 + 1800.0, minuten=10.0), T0 + 1800.0)
e7b = U.entscheiden(z, reihe(-500.0, bis=T0 + 1800.0, minuten=10.0), T0 + 1800.0)
check("UE07 30 W Bezug sind Rauschen, mit Einspeisung laeuft es weiter", e7.soll is None and e7.grund == "ueberschuss"
      and e7b.soll is None, (e7, e7b))
z = zustand(ist_an=True, seit=T0)
U.befohlen(z, False, T0 + 1800.0)
U.beobachten(z, False, T0 + 1805.0)
e8 = U.entscheiden(z, reihe(-3000.0, bis=T0 + 2600.0, minuten=10.0), T0 + 2600.0)
e8b = U.entscheiden(z, reihe(-3000.0, bis=T0 + 2710.0, minuten=10.0), T0 + 2710.0)
check("UE08 nach dem Aus 15 min Pause, auch bei 3000 W Ueberschuss; danach wieder an",
      e8.soll is None and e8.grund == "pause" and e8.bis == T0 + 1805.0 + 900.0 and e8b.soll is True and z.wahl == "ueberschuss",
      (e8, e8b, z.wahl))

z = zustand()
hand = U.beobachten(z, True, T0)
z2 = zustand(ist_an=True, seit=T0 - 3600.0)
hand2 = U.beobachten(z2, False, T0)
z3 = zustand()
U.befohlen(z3, True, T0)
hand3 = U.beobachten(z3, True, T0 + 40.0)
z4 = zustand()
U.befohlen(z4, True, T0)
hand4 = U.beobachten(z4, True, T0 + 90.0)
check("UE09 Hand geht vor: ein Wechsel ohne Befehl setzt die Wahl (an, aus); einer 40 s nach unserem Befehl ist unserer, einer nach 90 s "
      "nicht mehr", (hand, z.wahl, hand2, z2.wahl, hand3, z3.wahl, hand4, z4.wahl)
      == ("hand_an", "an", "hand_aus", "aus", None, "ueberschuss", "hand_an", "an"),
      (hand, z.wahl, hand2, z2.wahl, hand3, z3.wahl, hand4, z4.wahl))
z = zustand(ist_an=True, seit=T0 - 600.0)
U.beobachten(z, None, T0)
weg = U.entscheiden(z, [], T0)
hand = U.beobachten(z, False, T0 + 60.0)
check("UE10 nicht erreichbar: keine Entscheidung; danach aus ist kein Schalten von Hand (Wahl bleibt), die Pause beginnt",
      weg.grund == "nicht_erreichbar" and weg.soll is None and hand is None and z.wahl == "ueberschuss" and z.aus_seit == T0 + 60.0,
      (weg, hand, z.wahl, z.aus_seit))

an, aus = zustand(wahl="an"), zustand(wahl="aus", ist_an=True, seit=T0 - 60.0)
e_an, e_aus = U.entscheiden(an, [], T0), U.entscheiden(aus, [], T0)
an_laeuft = zustand(wahl="an", ist_an=True, seit=T0 - 60.0)
check("UE11 An und Aus gelten sofort (ohne Messung, ohne Mindestlauf); laeuft es schon, nichts",
      e_an.soll is True and e_aus.soll is False and U.entscheiden(an_laeuft, [], T0).soll is None, (e_an, e_aus))
z = zustand()
e_hand = U.entscheiden(z, reihe(-3000.0), T0 + 360.0, aktiv=False)
e_probe = U.entscheiden(z, reihe(-3000.0), T0 + 360.0, probelauf=True)
e_an_hand, e_aus_probe = U.entscheiden(an, [], T0, aktiv=False), U.entscheiden(aus, [], T0, probelauf=True)
check("UE12 im Handbetrieb von FOXdev schaltet der Ueberschuss nicht, im Probelauf sagt er nur, was er taete; die Wahl an oder aus ist "
      "von Hand und gilt in beiden sofort (Regel des Betreibers vom 18.09.2026: ein Eingriff von Hand geht vor)",
      e_hand.soll is None and e_hand.grund == "handbetrieb" and e_probe.soll is None
      and e_probe.grund == "probelauf" and "einschalten" in e_probe.text
      and e_an_hand.soll is True and e_an_hand.grund == "wahl_an" and e_aus_probe.soll is False and e_aus_probe.grund == "wahl_aus",
      (e_hand, e_probe, e_an_hand, e_aus_probe))
z = zustand(wahl="an")
U.befohlen(z, True, T0)
e_frist = U.entscheiden(z, [], T0 + 30.0)
e_wieder = U.entscheiden(z, [], T0 + 61.0)
U.wahl_setzen(z, "aus")
U.wahl_setzen(z, "an")
e_neu = U.entscheiden(z, [], T0 + 31.0)
check("UE13 derselbe Befehl erst nach 60 s wieder (der Schalter braucht Zeit), eine neue Wahl gleich",
      e_frist.soll is None and e_frist.grund == "wartet_auf_schalter" and e_wieder.soll is True and e_neu.soll is True,
      (e_frist, e_wieder, e_neu))
z = zustand(wahl="an", ist_an=True, seit=T0 - 3600.0)
U.wahl_setzen(z, "aus")
e_aus1 = U.entscheiden(z, [], T0)
U.befohlen(z, False, T0)
U.wahl_setzen(z, "an")
e_an1 = U.entscheiden(z, [], T0 + 1.0)
echo = U.beobachten(z, False, T0 + 3.0)
e_an2 = U.entscheiden(z, [], T0 + 3.0)
check("UE13 Aus und gleich wieder An, bevor der Schalter das Aus meldet: sein spaetes Aus ist unseres (kein Eingriff von Hand), die Wahl "
      "bleibt An und schaltet gleich wieder ein",
      e_aus1.soll is False and e_an1.soll is None and echo is None and z.wahl == "an" and e_an2.soll is True,
      (e_aus1, e_an1, echo, z.wahl, e_an2))
z = zustand(ist_an=True, seit=T0 - 7200.0)
leer = [(T0 - 400.0 + i * 30.0, None, None) for i in range(14)]
e_ohne = U.entscheiden(z, leer, T0)
e_start = U.entscheiden(z, leer[-4:], T0)
check("UE13 laeuft mit Ueberschuss und 5 min ohne Messung am Netz: aus; gleich nach dem Start (Proben decken das Fenster nicht): nichts",
      e_ohne.soll is False and e_ohne.grund == "keine_messung" and e_start.soll is None and e_start.grund == "misst", (e_ohne, e_start))

z = U.Zustand()
gesetzt = [U.wert_setzen(z, *x) for x in (("bedarf_w", 2200), ("an_nach_min", 0.5), ("mindestlauf_min", 45), ("mindestpause_min", True),
                                          ("aus_nach_min", "7"), ("fremd", 3), ("mindestlauf_min", 30))]
check("UE14 Werte nur in den Grenzen, als Zahl, bekannt; die Vorgabe nimmt einen Wert wieder heraus",
      gesetzt == [True, False, True, False, False, False, True] and z.werte == {"bedarf_w": 2200.0}
      and U.werte(z)["mindestlauf_min"] == 30.0, (gesetzt, z.werte))
z = U.Zustand.aus_dict({"wahl": "an", "werte": {"bedarf_w": 900, "aus_nach_min": 99}, "an_seit": T0, "aus_seit": "x",
                        "gelernt": [12, 1300, "a", 1400], "ist_an": True})
rund = U.Zustand.aus_dict(json.loads(json.dumps(z.als_dict())))
check("UE14 gespeichert: Wahl, gueltige Werte, Start und gelernte Laufmessungen; der gesehene Zustand nicht (nach dem Neustart zaehlt "
      "der erste Blick)", z.wahl == "an" and z.werte == {"bedarf_w": 900.0} and z.an_seit == T0 and z.aus_seit is None
      and z.gelernt == [1300.0, 1400.0] and z.ist_an is None and rund == z and "ist_an" not in z.als_dict(), z)
z = U.Zustand()
vorgabe = U.bedarf(z)
for i, w in enumerate((1180.0, 1210.0, 30.0)):
    U.beobachten(z, True, T0 + i, w)
zwei = U.bedarf(z)
U.beobachten(z, True, T0 + 5, 1250.0)
gelernt = U.bedarf(z)
U.wert_setzen(z, "bedarf_w", 2000)
check("UE15 Bedarf: ohne Messung die Vorgabe, nach drei Laufmessungen (ab 50 W) ihr Median, eingestellt geht vor",
      vorgabe == (1500.0, "vorgabe") and zwei == (1500.0, "vorgabe") and gelernt == (1210.0, "gelernt")
      and U.bedarf(z) == (2000.0, "eingestellt"), (vorgabe, zwei, gelernt, U.bedarf(z)))
neu_an, neu_aus, neu_weg = U.Zustand(), U.Zustand(), U.Zustand()
jetzt16 = T0 + 360.0
e_vorher = U.entscheiden(neu_an, reihe(-3000.0), jetzt16)
h_an = U.beobachten(neu_an, True, jetzt16)
e_an = U.entscheiden(neu_an, reihe(-3000.0), jetzt16, aktiv=False)
h_aus = U.beobachten(neu_aus, False, jetzt16)
e_aus = U.entscheiden(neu_aus, reihe(-3000.0), jetzt16)
U.beobachten(neu_weg, None, jetzt16)
e_weg, weg_wahl = U.entscheiden(neu_weg, reihe(-3000.0), jetzt16), neu_weg.wahl
h_weg = U.beobachten(neu_weg, True, jetzt16 + 30.0)
check("UE17 ein neues Geraet hat keine Wahl: der erste Blick auf den Schalter macht sie (laeuft es, an, sonst aus), ohne Befehl und "
      "ohne Eingriff von Hand, auch im Handbetrieb und mit Ueberschuss; nicht erreichbar bleibt es ohne Wahl; gespeichert ohne Wahl "
      "wieder ohne",
      U.Zustand().wahl is None and e_vorher.soll is None and e_vorher.grund == "nicht_erreichbar"
      and h_an is None and neu_an.wahl == "an" and e_an.soll is None and e_an.grund == "wahl_an"
      and h_aus is None and neu_aus.wahl == "aus" and e_aus.soll is None and e_aus.grund == "wahl_aus"
      and weg_wahl is None and e_weg.soll is None and e_weg.grund == "nicht_erreichbar" and h_weg is None and neu_weg.wahl == "an"
      and U.Zustand.aus_dict({}).wahl is None and U.Zustand.aus_dict({"wahl": "kaputt"}).wahl is None
      and U.Zustand.aus_dict(json.loads(json.dumps(U.Zustand().als_dict()))).wahl is None
      and U.entscheiden(U.Zustand(ist_an=False), reihe(-3000.0), jetzt16).soll is None,
      (neu_an, neu_aus, neu_weg, e_vorher, e_an, e_aus, e_weg))
liste = U.geraete_aus_liste(json.dumps([
    {"name": "WP", "switch_entity_id": "switch.wp", "profile": "heat_pump", "device_key": "switch.alt"},
    {"name": "WM", "switch_entity_id": "switch.wm", "power_entity_id": "sensor.p", "profile": "washer"},
    {"name": "Lampe", "switch_entity_id": "light.x", "profile": "heat_pump"},
    {"name": "", "switch_entity_id": "switch.ohne_name", "profile": "heat_pump"},
    {"name": "WP2", "switch_entity_id": "switch.wp", "profile": "heat_pump"},
    {"name": "Heizung", "switch_entity_id": "switch.heizung", "power_entity_id": "sensor.heizung", "profile": "heat_pump"}]))
check("UE16 aus FOXdevs Liste nur die Klasse heat_pump mit Name und Schalter, jede Dose einmal, Schluessel wie FOXdev, Leistungsmesser frei",
      liste == [{"name": "WP", "switch_entity_id": "switch.wp", "power_entity_id": "", "device_key": "switch.alt", "profile": "heat_pump"},
                {"name": "Heizung", "switch_entity_id": "switch.heizung", "power_entity_id": "sensor.heizung",
                 "device_key": "switch.heizung", "profile": "heat_pump"}] and U.geraete_aus_liste("kein json") == [], liste)

# ---------------------------------------------------------------------------------------------------------------------
# Teil B: Dialog und Kern
# ---------------------------------------------------------------------------------------------------------------------
WP_EINGABE = {E.GERAET_NAME: "Wärmepumpe", E.GERAET_KLASSE: U.KLASSE, E.GERAET_DOSE: "switch.probe_waermepumpe"}
f_ohne = E.geraet_pruefen(WP_EINGABE, (), CF.GERAETE_KLASSEN)
f_leer = E.geraet_pruefen({**WP_EINGABE, E.GERAET_LEISTUNG: ""}, (), CF.GERAETE_KLASSEN)
f_licht = E.geraet_pruefen({**WP_EINGABE, E.GERAET_LEISTUNG: "light.x"}, (), CF.GERAETE_KLASSEN)
f_wm = E.geraet_pruefen({**WP_EINGABE, E.GERAET_KLASSE: "washer"}, (), CF.GERAETE_KLASSEN)
f_alt = E.geraet_pruefen(WP_EINGABE, (), K.KLASSEN)
check("UE20 Dialog: Waermepumpe ohne (oder mit leerem) Leistungsmesser gut, mit einem Nicht-Sensor nicht; eine Waschmaschine braucht ihn; "
      "die Klasse nur mit der Liste des Dialogs", f_ohne == {} and f_leer == {} and f_licht == {E.GERAET_LEISTUNG: "keine_leistung"}
      and f_wm == {E.GERAET_LEISTUNG: "keine_leistung"} and f_alt == {E.GERAET_KLASSE: "keine_klasse"}, (f_ohne, f_leer, f_licht, f_wm, f_alt))
teil = E.geraet_teil(WP_EINGABE)
teil_mit = E.geraet_teil({**WP_EINGABE, E.GERAET_LEISTUNG: "sensor.probe_wp_leistung"})
check("UE21 das Teil ohne Leistungsmesser traegt keinen; mit einem traegt es ihn",
      teil.daten == {E.GERAET_DOSE: "switch.probe_waermepumpe", E.GERAET_KLASSE: U.KLASSE}
      and teil_mit.daten.get(E.GERAET_LEISTUNG) == "sensor.probe_wp_leistung", (teil.daten, teil_mit.daten))
schema = CF.geraet_schema()
check("UE22 der Dialog bietet die drei Klassen von FOXdev und die Waermepumpe, der Leistungsmesser ist im Formular frei",
      CF.GERAETE_KLASSEN == ["washer", "dryer", "dishwasher", "heat_pump"] and E.GERAET_LEISTUNG in schema
      and E.GERAET_NAME in schema, (CF.GERAETE_KLASSEN, list(schema)))
fehlt = []
for sprache in ("de", "en"):
    d = json.load(open(os.path.join(INTEGRATION, "translations", f"{sprache}.json"), encoding="utf-8"))
    if not d["selector"]["klasse"]["options"].get(U.KLASSE):
        fehlt.append(f"{sprache}: Klasse")
    zustaende = (d["entity"].get("select", {}).get("betrieb") or {}).get("state") or {}
    if sorted(zustaende) != sorted(U.WAHLEN) or not d["entity"]["select"]["betrieb"].get("name"):
        fehlt.append(f"{sprache}: Auswahl {sorted(zustaende)}")
    fehlt += [f"{sprache}: {objekt}" for _n, objekt, *_ in UE.ZAHLEN if not (d["entity"]["number"].get(objekt) or {}).get("name")]
check("UE23 Uebersetzungen (de, en): die Klasse, die Auswahl mit ihren drei Zustaenden, die fuenf Werte", not fehlt, fehlt)


class Protokoll(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.saetze = []

    def emit(self, satz: logging.LogRecord) -> None:
        self.saetze.append(satz)


PROTOKOLL = Protokoll()
logging.getLogger().addHandler(PROTOKOLL)


class _KernEintrag:
    def __init__(self, liste):
        self.options = {K.CONF_FOXPLUGS: {"foxplugs_devices": json.dumps(liste)}}


roh = [{"name": "Wärmepumpe", "switch_entity_id": "switch.wp", "power_entity_id": "sensor.wp", "profile": "heat_pump"},
       {"name": "Fremd", "switch_entity_id": "switch.fremd", "power_entity_id": "sensor.fremd", "profile": "boiler"}]
liegen = []
geraete_kern = K._parse_foxplugs_devices(json.dumps(roh), liegen)
kern = K.HomeAssistantFoxplugsData.__new__(K.HomeAssistantFoxplugsData)
kern._klassen_gemeldet = set()
PROTOKOLL.saetze.clear()
kern._klassen_melden(liegen)
gemeldet = [s.getMessage() for s in PROTOKOLL.saetze]
check("UE24 der Kern laesst die Waermepumpe liegen (er plant sie nicht) und meldet sie nicht als fremde Klasse; eine fremde schon",
      geraete_kern == [] and [g["profile"] for g in liegen] == ["heat_pump", "boiler"] and len(gemeldet) == 1 and "Fremd" in gemeldet[0]
      and "Wärmepumpe" not in gemeldet[0], (geraete_kern, liegen, gemeldet))

# ---------------------------------------------------------------------------------------------------------------------
# Teil C: ein Haushalt an der HA-Attrappe
# ---------------------------------------------------------------------------------------------------------------------
DOSE, NETZ, SPEICHER_W = "switch.probe_waermepumpe", "sensor.probe_netz_w", "sensor.foxsun_speicherleistung"
HAUPT = {E.HANDYS: ["mobile_app_probe_handy"], E.HAUPT_DASHBOARD: "/probe-dashboard",
         **{rolle: f"{dom}.probe_{rolle}" for rolle, dom in E.HAUPT_GELESEN.items()}}
SPUELER = E.geraet_teil({E.GERAET_NAME: "Probespuelmaschine", E.GERAET_KLASSE: "dishwasher", E.GERAET_DOSE: "switch.probe_dose",
                         E.GERAET_LEISTUNG: "sensor.probe_dose_leistung"})
WP = E.geraet_teil(WP_EINGABE, (SPUELER,))
H = E.mit_geraeten(E.Haushalt(haupt=E.haupt_daten(HAUPT), teile=()), (SPUELER, WP))
ORDNER = []


def eintrag_aus(h, entry_id: str):
    e = A.Eintrag(entry_id=entry_id, options={})
    e.version, e.minor_version = 1, MIG.NEBENVERSION
    e.data = E.eintrag_daten(h)
    e.subentries = {u.subentry_id: u for u in (A.Untereintrag(data=dict(t.daten), subentry_type=t.art, title=t.titel, unique_id=t.kennung)
                                               for t in E.untereintraege(h))}
    return e


async def lauf(eintrag, welt=None, nur_start=False) -> dict:
    """Einrichtung und Start von HA wie tests/test_ohne_anlage.py, dann ein Tag der Waermepumpe mit gestellter Uhr. welt: Zustaende
    vor dem Start; nur_start: nur der Start und ein Takt danach (das neue Geraet und sein Schalter)."""
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE):
        liste.clear()
    A.SPEICHER.clear()
    A.AUSSTEHEND.clear()
    PROTOKOLL.saetze.clear()
    ordner = tempfile.mkdtemp(prefix="foxhome_ueberschuss_")
    ORDNER.append(ordner)
    hass = A.Hass(ordner)
    for eid, wert in (welt or {}).items():
        hass.states.werte[eid] = A.Zustand(wert, {})
    aufgaben = []
    roh_task = hass.async_create_task

    def merken(ziel, *args, **kw):
        f = roh_task(ziel, *args, **kw)
        if isinstance(f, asyncio.Future):
            aufgaben.append(f)
        return f

    hass.async_create_task = merken
    ok = await paket.async_setup_entry(hass, eintrag)
    hass.state = A.CoreState.running
    for aktion in list(A.BEGINNT) + list(A.STARTS):
        r = aktion(hass)
        if asyncio.iscoroutine(r):
            await r
    for _ in range(50):
        offen = [f for f in aufgaben if not f.done()]
        if not offen:
            break
        await asyncio.wait(offen, timeout=30)
    aus = {"ok": ok, "hass": hass, "system": eintrag.runtime_data, "start_log": [s.getMessage() for s in PROTOKOLL.saetze],
           "ausnahmen": [f.exception() for f in aufgaben if f.done() and not f.cancelled() and f.exception() is not None]}
    u = eintrag.runtime_data.ueberschuss
    if u is None:
        return aus
    uhr = [T0]
    u._jetzt = lambda: uhr[0]

    def setzen(eid, wert, einheit=None):
        hass.states.werte[eid] = A.Zustand(str(wert), {"unit_of_measurement": einheit} if einheit else {})

    def schaltungen():
        return [(a[0][1], a[0][2].get("entity_id")) for a in hass.services.echte_aufrufe() if a[0][:1] == ("switch",)]

    async def takte(minuten, schritt=30.0):
        for _ in range(int(minuten * 60.0 // schritt)):
            uhr[0] += schritt
            await u.takt()

    schluessel = u.liste()[0]["device_key"] if u.liste() else None
    if nur_start:
        auswahl = next((e for e in hass.entitaeten if isinstance(e, UE.UeberschussAuswahl)), None)
        z = u.zustaende.get(schluessel)
        aus["start"] = (schaltungen(), getattr(z, "wahl", "fehlt"), auswahl.current_option, dict(u.lagen.get(schluessel) or {}))
        await eintrag.runtime_data.geraete_eigen.option_setzen("foxplugs_active", True)
        setzen(NETZ, -3000, "W")
        await takte(6)
        aus["aktiv"] = (schaltungen(), u.zustaende[schluessel].wahl, auswahl.current_option)
        setzen(DOSE, "off" if (welt or {}).get(DOSE) == "on" else "on")
        await takte(0.5)
        aus["danach"] = (schaltungen(), u.zustaende[schluessel].wahl, auswahl.current_option)
        aus["log"] = [s.getMessage() for s in PROTOKOLL.saetze]
        await u.abschluss()
        return aus
    setzen(DOSE, "off")
    setzen(NETZ, -2.5, "kW")  # kW: der Katalog rechnet um
    await u.wahl_setzen(schluessel, "ueberschuss")
    await takte(6)
    aus["handbetrieb"] = (schaltungen(), dict(u.lagen.get(schluessel) or {}))
    await eintrag.runtime_data.geraete_eigen.option_setzen("foxplugs_active", True)
    await takte(0.5)
    aus["an"] = (schaltungen(), dict(u.lagen[schluessel]))
    setzen(DOSE, "on")  # die Welt folgt dem Befehl
    await takte(0.5)
    aus["laeuft"] = (dict(u.lagen[schluessel]), u.zustaende[schluessel].wahl, uhr[0])
    setzen(NETZ, 400, "W")
    an_seit = u.zustaende[schluessel].an_seit
    while uhr[0] < an_seit + 1750.0:
        await takte(0.5)
    aus["vor_ende"] = schaltungen()
    for _ in range(10):
        await takte(0.5)
        if schaltungen()[-1][0] == "turn_off":
            break
    aus["bezug"] = (schaltungen(), uhr[0] - an_seit)
    setzen(DOSE, "off")
    await takte(0.5)
    setzen(NETZ, -2500, "W")
    await takte(10)
    aus["pause"] = (schaltungen(), dict(u.lagen[schluessel]))
    for _ in range(20):
        await takte(0.5)
        if len(schaltungen()) > len(aus["pause"][0]):
            break
    aus["nach_pause"] = schaltungen()
    setzen(DOSE, "on")  # die Welt folgt
    await takte(0.5)
    setzen(DOSE, "off")  # von Hand aus
    await takte(0.5)
    aus["hand"] = (u.zustaende[schluessel].wahl, schaltungen())
    auswahl = next((e for e in hass.entitaeten if isinstance(e, UE.UeberschussAuswahl)), None)
    zahl = next((e for e in hass.entitaeten if isinstance(e, UE.UeberschussZahl) and e._name == "mindestlauf_min"), None)
    await auswahl.async_select_option("an")
    aus["auswahl_an"] = (schaltungen(), auswahl.current_option, dict(auswahl.extra_state_attributes))
    await auswahl.async_select_option("kaputt")
    aus["auswahl_falsch"] = auswahl.current_option
    await zahl.async_set_native_value(10)
    await zahl.async_set_native_value(500)
    aus["zahl"] = zahl.native_value
    setzen(DOSE, "on")  # die Welt folgt der Auswahl An
    await takte(0.5)
    await eintrag.runtime_data.geraete_eigen.option_setzen("foxplugs_active", False)
    vorher = len(schaltungen())
    await auswahl.async_select_option("aus")
    aus["hand_aus"] = (schaltungen()[vorher:], dict(auswahl.extra_state_attributes))
    setzen(DOSE, "off")
    await auswahl.async_select_option("an")
    aus["hand_an"] = schaltungen()[vorher:]
    setzen(DOSE, "on")
    await eintrag.runtime_data.geraete_eigen.option_setzen("foxplugs_active", True)
    setzen(SPEICHER_W, 0.8, "kW")
    await takte(0.5)
    aus["probe"] = u.proben[-1]
    status = next((e for e in hass.entitaeten if isinstance(e, GE.FoxdevStatus)), None)
    aus["status"] = (status.extra_state_attributes or {}).get("ueberschuss") if status is not None else None
    aus["schluessel"] = schluessel
    aus["log"] = [s.getMessage() for s in PROTOKOLL.saetze]
    await u.abschluss()
    aus["gespeichert"] = json.loads(json.dumps(A.SPEICHER.get(UE.SPEICHER)))
    neu = UE.Ueberschuss(hass, eintrag.runtime_data.ausfuehrer, eintrag.runtime_data.geraete_eigen)
    await neu.vorbereiten()
    aus["neu"] = neu.zustaende.get(schluessel)
    return aus


L = asyncio.run(lauf(eintrag_aus(H, "probe_ueberschuss")))
system, hass = L["system"], L["hass"]
check("UE30 Einrichtung und Start mit einer Waermepumpe ohne Leistungsmesser: gelungen, ohne Ausnahme, ohne Warnung",
      L["ok"] is True and not L["ausnahmen"] and not L["start_log"] and system.ueberschuss is not None, (L["ausnahmen"], L["start_log"]))
eids = sorted(getattr(e, "entity_id", "") for e in hass.entitaeten)
erwartet = ["number.foxdev_probe_waermepumpe_" + o for _n, o, *_ in UE.ZAHLEN] + ["select.foxdev_probe_waermepumpe_betrieb"]
check("UE31 Entitaeten: die Auswahl und fuenf Werte an der Waermepumpe, keine Zyklusdauer fuer sie; die Plattform select geladen",
      all(x in eids for x in erwartet) and "number.foxdev_probe_waermepumpe_zyklusdauer" not in eids
      and "number.foxdev_probe_dose_zyklusdauer" in eids and "select" in hass.config_entries.weitergeleitet, eids)
frei = system.ausfuehrer.freigaben
check("UE32 die Dienststelle laesst FOXdev (5a) die Dose der Waermepumpe schalten, nur FOXdev",
      {("switch", "turn_on", DOSE), ("switch", "turn_off", DOSE)} <= set(frei.nur_5a), sorted(frei.nur_5a))
check("UE33 im Handbetrieb von FOXdev (frischer Haushalt) schaltet nichts, auch mit 6 min Ueberschuss",
      L["handbetrieb"][0] == [] and L["handbetrieb"][1].get("grund") == "handbetrieb", L["handbetrieb"])
check("UE34 Hauptschalter an: sofort an (die Proben davor zaehlen), ueber die Dienststelle an HA",
      L["an"][0] == [("turn_on", DOSE)] and L["an"][1].get("grund") == "ueberschuss_da", L["an"])
check("UE35 der Wechsel nach unserem Befehl ist unserer (Wahl bleibt Ueberschuss), dann Mindestlauf",
      L["laeuft"][1] == "ueberschuss" and L["laeuft"][0].get("ist_an") is True and L["laeuft"][0].get("grund") == "mindestlauf"
      and L["laeuft"][0].get("bis") is not None, L["laeuft"])
check("UE36 400 W Bezug: erst nach 30 min Lauf aus (vorher nichts), einmal",
      L["vor_ende"] == [("turn_on", DOSE)] and L["bezug"][0] == [("turn_on", DOSE), ("turn_off", DOSE)] and L["bezug"][1] >= 1800.0,
      (L["vor_ende"], L["bezug"]))
check("UE37 danach 15 min Pause trotz Ueberschuss, dann wieder an",
      L["pause"][0] == L["bezug"][0] and L["pause"][1].get("grund") == "pause"
      and L["nach_pause"] == L["bezug"][0] + [("turn_on", DOSE)], (L["pause"], L["nach_pause"]))
check("UE38 von Hand aus: die Wahl wird aus, FOXdev schaltet nicht dagegen", L["hand"][0] == "aus"
      and L["hand"][1] == L["nach_pause"], L["hand"])
check("UE39 die Auswahl An schaltet sofort ein und zeigt die Lage; eine unbekannte Wahl aendert nichts; die Werte nur in ihren Grenzen",
      L["auswahl_an"][0] == L["nach_pause"] + [("turn_on", DOSE)] and L["auswahl_an"][1] == "an"
      and L["auswahl_an"][2].get("grund") == "wahl_an" and L["auswahl_an"][2].get("bedarf_w") == 1500
      and L["auswahl_falsch"] == "an" and L["zahl"] == 10.0, (L["auswahl_an"], L["auswahl_falsch"], L["zahl"]))
check("UE40 die Probe liest Netz und Speicher aus dem Katalog, in W umgerechnet; die Karte findet die Waermepumpe am Status von FOXdev; "
      "im Log keine Warnung", L["probe"][1:] == (-2500.0, 800.0) and L["status"] == [
          {"device_key": L["schluessel"], "name": "Wärmepumpe", "auswahl": "select.foxdev_probe_waermepumpe_betrieb", "dose": DOSE}]
      and not L["log"], (L["probe"], L["status"], L["log"]))
g = (L["gespeichert"] or {}).get("geraete", {}).get(L["schluessel"], {})
check("UE41 gespeichert (foxhome.ueberschuss) und nach dem Neuladen wieder da: Wahl, Werte, Start; der gesehene Zustand nicht",
      g.get("wahl") == "an" and g.get("werte") == {"mindestlauf_min": 10.0} and L["neu"] is not None and L["neu"].wahl == "an"
      and L["neu"].werte == {"mindestlauf_min": 10.0} and L["neu"].ist_an is None and UE.SPEICHER in __import__(
          "custom_components.foxhome.aufraeumen", fromlist=["SPEICHER"]).SPEICHER, (g, L["neu"]))
check("UE42 im Handbetrieb schaltet die Auswahl Aus sofort aus und An wieder an (ein Eingriff von Hand geht vor); die Lage nennt die Wahl",
      L["hand_aus"][0] == [("turn_off", DOSE)] and L["hand_aus"][1].get("grund") == "wahl_aus"
      and L["hand_an"] == [("turn_off", DOSE), ("turn_on", DOSE)], (L["hand_aus"], L["hand_an"]))
N_AN = asyncio.run(lauf(eintrag_aus(H, "probe_ueberschuss_an"), {DOSE: "on"}, nur_start=True))
N_WEG = asyncio.run(lauf(eintrag_aus(H, "probe_ueberschuss_weg"), {DOSE: "unavailable"}, nur_start=True))
check("UE43 neu angelegt, die Waermepumpe laeuft: die Wahl wird An, kein Befehl, auch mit Hauptschalter an und Ueberschuss; von Hand "
      "aus heisst danach Aus, ohne Befehl",
      N_AN.get("start", [None])[0] == [] and N_AN["start"][1:3] == ("an", "an") and N_AN["start"][3].get("grund") == "wahl_an"
      and N_AN["aktiv"] == ([], "an", "an") and N_AN["danach"] == ([], "aus", "aus") and not N_AN["log"],
      {k: N_AN.get(k) for k in ("start", "aktiv", "danach", "log")})
check("UE44 neu angelegt, der Schalter nicht erreichbar: ohne Wahl (die Auswahl unbekannt), kein Befehl; sobald er an ist, wird die "
      "Wahl An, ohne Befehl",
      N_WEG.get("start", [None])[0] == [] and N_WEG["start"][1:3] == (None, None) and N_WEG["start"][3].get("grund") == "nicht_erreichbar"
      and N_WEG["aktiv"] == ([], None, None) and N_WEG["danach"] == ([], "an", "an") and not N_WEG["log"],
      {k: N_WEG.get(k) for k in ("start", "aktiv", "danach", "log")})

for o in ORDNER:
    shutil.rmtree(o, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
