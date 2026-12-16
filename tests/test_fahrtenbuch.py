"""Pruefungen fuer das Fahrtenbuch (kern/fahrtenbuch.py, Baustein 4a des Umzugs der Auto-Logik nach FOXhome). Ohne HA.

Teil A: die Faelle der Gegenprobe (werkzeuge/fahrtenbuch_gegenprobe.py, 01.12.2026). Dort lief HAs eigene Maschine (Home Assistant
2026.10.4 mit den 11 Automationen aus automations_jetzt.yaml, echten Helfern und den drei Skripten von der Anlage, gestellte Uhr)
neben dem Kern durch dieselben Szenarien: feste Szenen fuer seltene Zweige und zufaellige Tage mit Fahrten, Standzeiten, Kurzbefehl,
Ersatzstart, EU-Daten, Nachtraegen, Neustarts und der Nacht. Gespeichert sind HAs Antworten; der Kern muss jeden Dienstaufruf
(Merkzettel, Parkplatz, Kalender, Meldung, Skripte mit ihren Daten), jedes Ereignis und jeden Wechsel der Helfer gleich liefern. So
bleibt die Pruefung gueltig, wenn die Automationen einmal aus sind.

Teil B: die Regeln einzeln, mit Muster26s Worten und Datum, die Erwartungen von Hand gerechnet.

Namen beginnen mit "FB" (Fahrtenbuch). Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_fahrtenbuch.py
"""

from __future__ import annotations

import gzip
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _fahrtenbuch_lauf as FL  # noqa: E402
import _pfad  # noqa: E402

F = FL.F
ZAHL = 0
FEHLER = []
HIER = os.path.dirname(os.path.abspath(__file__))
FAELLE = os.path.join(HIER, "fahrtenbuch_faelle", "gegenprobe_2026-12-01.json.gz")


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{str(detail)[:600]}]" if detail else ""))


# --------------------------------------------------------------------------------------------------------------
# Teil A: die Faelle der Gegenprobe
# --------------------------------------------------------------------------------------------------------------
if not _pfad.OEFFENTLICH:  # die Gegenprobe mit echten Zustaenden bleibt privat (Stufe 6c)
    faelle = json.load(gzip.open(FAELLE, "rt", encoding="utf-8"))
    szenen = [f for f in faelle if f["szenario"]["name"].startswith("szene_")]
    zufall = [f for f in faelle if not f["szenario"]["name"].startswith("szene_")]
    for f in szenen:
        abw = FL.vergleichen(FL.lauf(f["szenario"]), f["ha"])
        check(f"FB00 Szene {f['szenario']['name'][6:]}: der Kern tut, was HA tat", not abw, "; ".join(abw[:3]))
    falsch = []
    aufrufe = 0
    for f in zufall:
        abw = FL.vergleichen(FL.lauf(f["szenario"]), f["ha"])
        aufrufe += len(f["ha"]["aufrufe"])
        if abw:
            falsch.append(f"{f['szenario']['name']}: {abw[0]}")
    check(f"FB00 {len(zufall)} zufaellige Tage ({aufrufe} Aufrufe von HA): der Kern tut in jedem, was HA tat", not falsch,
          f"{len(falsch)} mit Abweichung: " + "; ".join(falsch[:3]))
    arten = {(a[1], a[2]) for f in faelle for a in f["ha"]["aufrufe"]}
    for art in (("kalender", "kalender"), ("meldung", "meldung"), ("setzen", "wartet2"), ("setzen", "app_wach"), ("setzen", "standzeit"),
                ("ereignis", "ende_nachtragen"), ("ereignis", "start_ladestand_nachtragen"), ("skript", "osm"), ("skript", "teilen"),
                ("skript", "standzeit"), ("zahl", "breite")):
        check(f"FB00 die Faelle enthalten {art[0]}/{art[1]}", art in arten)
    geteilt = sum(1 for f in faelle for a in f["ha"]["aufrufe"] if a[1] == "ereignis" and a[3].get("teilen") is False)
    check("FB00 die Faelle enthalten geteilte Fahrten (Teile mit teilen: false)", geteilt >= 20, geteilt)
    klima = sum(1 for f in faelle for a in f["ha"]["aufrufe"] if a[1] == "kalender" and a[3]["summary"].startswith("Standklima"))
    check("FB00 die Faelle enthalten Standklimatisierung", klima >= 5, klima)


# --------------------------------------------------------------------------------------------------------------
# Teil B: Werte wie in HA
# --------------------------------------------------------------------------------------------------------------
check("FB01 HA liest JSON-Text als Woerterbuch zurueck", F.wie_ha('{"b":"x","s0":75.1}') == {"b": "x", "s0": 75.1})
check("FB01 leerer Text bleibt leer, 'None' wird None", F.wie_ha("") == "" and F.wie_ha("None") is None)
check("FB01 '1e-07' bleibt Text (HA nimmt nur Zahlen ohne Exponent), '0123' bleibt Text",
      F.wie_ha("1e-07") == "1e-07" and F.wie_ha("0123") == "0123")
check("FB01 '-1' wird eine ganze Zahl, '75.0' ein float", F.wie_ha("-1") == -1 and isinstance(F.wie_ha("-1"), int)
      and isinstance(F.wie_ha("75.0"), float))
check("FB02 float(-1) gibt bei Fehlern den Ersatz unveraendert (-1 bleibt ganz)", F._f("unknown", -1) == -1 and isinstance(F._f("x", -1), int))
check("FB02 float aus Text und aus True wie Python", F._f("75.10", -1) == 75.1 and F._f(True, -1) == 1.0)
check("FB03 round ohne Stellen gibt eine ganze Zahl (2.5 -> 2), mit Stellen float (2 -> 2.0)",
      F._rund(2.5) == 2 and isinstance(F._rund(2.5), int) and F._rund(2, 1) == 2.0 and isinstance(F._rund(2, 1), float))
check("FB03 round(1) rundet den float wie Python (75.15 -> 75.2)", F._rund(75.15, 1) == 75.2)
check("FB04 Merkzettel als JSON ohne Leerzeichen, Umlaute direkt (orjson in HA)",
      F._json({"o": "Büro", "s": 7.0, "n": None}) == '{"o":"Büro","s":7.0,"n":null}')
check("FB05 Entfernung wie HA 2026.10 (Vincenty, km ueber Meter): 38.954792 (km ueber Meter: 38.954792000000005)", F.distanz_km(53.0, -25.0, 53.123, -24.456) == 38.954792000000005)  # riegel: erlaubt (erfundene Punkte im Atlantik)
check("FB05 gleicher Punkt 0 km", F.distanz_km(53.1, -24.6, 53.1, -24.6) == 0.0)
check("FB06 Vorlage Zuendung: ignition true an, false aus", F.vorlage_zuendung(F.Stand("x", {"ignition": True})) == "on"
      and F.vorlage_zuendung(F.Stand("x", {"ignition": False})) == "off")
check("FB06 Vorlage Zuendung: ohne ignition oder als Text nicht verfuegbar", F.vorlage_zuendung(F.Stand("x", {})) == "unavailable"
      and F.vorlage_zuendung(F.Stand("x", {"ignition": "true"})) == "unavailable" and F.vorlage_zuendung(None) == "unavailable")

# --------------------------------------------------------------------------------------------------------------
# osm_adresse.py (09.11.: "ja, bau das mit openstreetmap ein")
# --------------------------------------------------------------------------------------------------------------
check("FB07 OpenStreetMap: 0/0 fragt nicht (keine Position)", F.osm_position("0", "0") is None and F.osm_position("0.0", "0") is None)
check("FB07 OpenStreetMap: ausserhalb der Erde oder kein Text fragt nicht", F.osm_position("91", "1") is None
      and F.osm_position("x", "1") is None and F.osm_position("47", "181") is None)
check("FB07 OpenStreetMap: Position auf 4 Stellen gerundet", F.osm_position("53.41237", "-24.60004") == (53.4124, -24.6))
check("FB08 Adresse: Strasse Nr, Ort", F.osm_ort({"address": {"road": "Lindenweg", "house_number": "3", "city": "Neustadt"}})
      == {"ort": "Lindenweg 3, Neustadt"})  # riegel: erlaubt (erfundene Adresse)
check("FB08 Adresse: Fussgaengerzone und Stadtteil", F.osm_ort({"address": {"pedestrian": "Markt", "suburb": "Mitte"}})
      == {"ort": "Markt, Mitte"})
check("FB08 Adresse: nur die Anzeige", F.osm_ort({"address": {}, "display_name": "Irgendwo"}) == {"ort": "Irgendwo"})
check("FB08 Adresse: nichts da", F.osm_ort({"address": {}, "display_name": ""}) == {"fehler": "keine Adresse"})
check("FB08 Adresse: auf 60 Zeichen", len(F.osm_ort({"address": {"road": "x" * 80}})["ort"]) == 60)
check("FB08 Netzfehler kommt als Fehler durch", F.osm_ort({"fehler": "TimeoutError"}) == {"fehler": "TimeoutError"})

# --------------------------------------------------------------------------------------------------------------
# fahrt_teilen.py (12.11.: "ja, bau das so und teil die fahrt von heute auf"; Ladestand aus der Schaetzung seit 28.11.)
# --------------------------------------------------------------------------------------------------------------
T = datetime(2026, 11, 27, 7, 0, tzinfo=timezone(timedelta(hours=1))).timestamp()
B, E = datetime.fromtimestamp(T, timezone(timedelta(hours=1))), datetime.fromtimestamp(T + 400, timezone(timedelta(hours=1)))
check("FB09 Teilen: kg0 -1 oder unter 1 km prueft nicht (ohne Datenbank)",
      F.teilen_aufruf([B.isoformat(), E.isoformat(), "-1", "5", "1.8"]) == {"aus": {"grenzen": [], "halte": 0}}
      and F.teilen_aufruf([B.isoformat(), E.isoformat(), "10", "10.9", "1.8"]) == {"aus": {"grenzen": [], "halte": 0}})
check("FB09 Teilen: ohne Zeitzone Fehler, fehlender Wert Fehler 'Aufruf'",
      F.teilen_aufruf(["2026-11-27T07:00:00", "2026-11-27T07:10:00", "1", "5", "0"])["aus"]["fehler"] == "Zeitzone fehlt"
      and F.teilen_aufruf([B.isoformat(), E.isoformat(), "1", "5"])["aus"]["fehler"] == "Aufruf")


def spur(zurueck_peil=180.0, halt_s=80, volt=13900, zurueck_km=1.0, ruecksprung=False):
    """Hin 1 km nach Norden (alle 10 s 100 m), Halt, zurueck; Schaetzung 80.0, ab T+150 79.5."""
    import math
    zeilen = []
    la, lo = 52.6, -25.1
    odo = 0
    for i in range(11):
        zeilen.append([T + 10 * i, "not_home", {"odometer": odo, "latitude": round(la, 7), "longitude": lo, "io800": 13900}])
        if i < 10:
            odo += 100
            la += 0.1 / 111.19
    t = T + 100
    for k in range(1, halt_s // 10):
        zeilen.append([t + 10 * k, "not_home", {"odometer": odo, "latitude": round(la, 7), "longitude": lo, "io800": volt}])
    t += halt_s
    for i in range(int(zurueck_km * 10)):
        odo += 100 if not (ruecksprung and i == 3) else -200
        la += math.cos(math.radians(zurueck_peil)) * 0.1 / 111.19
        lo += math.sin(math.radians(zurueck_peil)) * 0.1 / (111.19 * math.cos(math.radians(52.6)))
        zeilen.append([t + 10 * i, "not_home", {"odometer": odo, "latitude": round(la, 7), "longitude": round(lo, 7), "io800": 13900}])
    return zeilen, [[T - 100, "80.0"], [T + 150, "79.5"]]


def teilen(**kw):
    zeilen, sch = spur(**kw)
    kg1 = 1.8 + (zeilen[-1][2]["odometer"]) / 1000
    return F.grenzen(B, E, 1.8, kg1, 1.8, zeilen, sch)


g = teilen()
check("FB10 Halt mit Wende (180 Grad, 80 s): eine Grenze", len(g["grenzen"]) == 1, g)
if g["grenzen"]:
    x = g["grenzen"][0]
    tz = timezone(timedelta(hours=1))
    check("FB10 Grenze: Ankunft, Losfahren, km-Stand mit Versatz, Wende, Stillstand",
          x["e"] == datetime.fromtimestamp(T + 100, tz).isoformat() and x["b"] == datetime.fromtimestamp(T + 180, tz).isoformat()
          and x["kg"] == 2.8 and x["wende"] == 180 and x["halt_s"] == 80, x)
    check("FB10 Ladestand der Grenzen aus der Schaetzung (28.11.): bei Ankunft 80.0, beim Losfahren 79.5",
          x["s_e"] == 80.0 and x["s_b"] == 79.5, x)
check("FB10 Wende unter 135 Grad teilt nicht", teilen(zurueck_peil=90.0)["grenzen"] == [])
check("FB10 Halt 30 s bei laufendem Auto (13,9 V) teilt nicht", teilen(halt_s=30)["grenzen"] == [])
check("FB10 Halt 30 s mit Auto aus (unter 13,5 V) teilt", len(teilen(halt_s=30, volt=13450)["grenzen"]) == 1)
check("FB10 Teil unter 0,5 km teilt nicht", teilen(zurueck_km=0.4)["grenzen"] == [])
check("FB10 km-Zaehler springt zurueck: nicht geteilt", teilen(ruecksprung=True).get("hinweis", "").startswith("km-Zaehler"))
check("FB10 Wende 120 Grad (unter 135) teilt nicht", teilen(zurueck_peil=120.0)["grenzen"] == [])
zeilen, sch = spur()
sch_zw = [[T - 100, "80.0"], [T + 104.9, "72.8"], [T + 105.5, "80.0"], [T + 150, "79.5"]]
g = F.grenzen(B, E, 1.8, 1.8 + zeilen[-1][2]["odometer"] / 1000, 1.8, zeilen, sch_zw)
check("FB10 ein Wert der Schaetzung, der keine Sekunde stand (Zwischenstand beim Setzen der Anker, 28.11.), zaehlt nicht",
      g["grenzen"] and g["grenzen"][0]["s_e"] == 80.0, g)
zeilen, sch = spur()
kurve = []
la_halt, lo_halt = zeilen[10][2]["latitude"], zeilen[10][2]["longitude"]
for z in zeilen:
    z = [z[0], z[1], dict(z[2])]
    if z[0] == T + 90:  # 50 m vor dem Halt: nach Osten versetzt (Kurve kurz vor dem Halt)
        z[2]["latitude"], z[2]["longitude"], z[2]["odometer"] = la_halt, round(lo_halt - 0.05 / 75.8, 7), 950
    kurve.append(z)
g = F.grenzen(B, E, 1.8, 1.8 + kurve[-1][2]["odometer"] / 1000, 1.8, kurve, sch)
check("FB10 die Richtung zaehlt 80 m vor und nach dem Halt (eine Kurve in den letzten 50 m aendert die Wende nicht)",
      len(g["grenzen"]) == 1, g)

# --------------------------------------------------------------------------------------------------------------
# standzeit.py (24.11.: "Die trennung passt und das mit dem standverbrauch auch.")
# --------------------------------------------------------------------------------------------------------------
TZ1 = timezone(timedelta(hours=1))


def iso1(t):
    return datetime.fromtimestamp(t, TZ1).replace(microsecond=0).isoformat()


reihen = {"zuendung": [(T - 700, "off")], "bewegung": [(T - 700, "off")], "box": [(T - 700, "0.0")], "ladeart": [(T - 700, "aus")],
          "schaetzung": [(T - 700, "80.0"), (T + 3 * 3600 + 2, "79.0")]}
zeit = [(T - 700, "x", 1.0), (T + 3 * 3600, "x", 2.0)]
erg = F.buchen(reihen, zeit, T, 80.0, T + 4 * 3600, None, -1.0, TZ1)
check("FB11 Standverbrauch: Abfall am frischen Wert nach 3 h, ein Eintrag 80,0 -> 79,0",
      erg["eintraege"] == [{"art": "standverbrauch", "b": iso1(T), "e": iso1(T + 3 * 3600), "s0": 80.0, "s1": 79.0, "aktiv_min": 0}], erg)
check("FB11 Standverbrauch: gebucht bis zum frischen Wert, die Fahrt behaelt ihren Startwert",
      erg["gebucht_bis"] == {"t": iso1(T + 3 * 3600), "s": 79.0} and erg["fahrt_s0"] is None, erg)
reihen = {"zuendung": [(T - 700, "off"), (T + 3600, "on"), (T + 4500, "off")], "bewegung": [(T - 700, "off")], "box": [(T - 700, "0.0")],
          "ladeart": [(T - 700, "aus")], "schaetzung": [(T - 700, "80.0"), (T + 3662, "79.8"), (T + 4562, "78.8")]}
zeit = [(T - 700, "x", 1.0), (T + 3660, "x", 2.0), (T + 4560, "x", 3.0)]
erg = F.buchen(reihen, zeit, T, 80.0, T + 6000, None, -1.0, TZ1)
check("FB11 Standklimatisierung: Zuendung 15 min an, Wachwert nach 1 min ist ihr Start (14 min aktiv), Ruhe davor unter 0,5 Punkten",
      erg["eintraege"] == [{"art": "standklima", "b": iso1(T + 3660), "e": iso1(T + 4560), "s0": 79.8, "s1": 78.8, "aktiv_min": 14}], erg)
reihen["box"] = [(T - 700, "0.0"), (T + 3700, "2.0"), (T + 4400, "0.0")]
reihen["ladeart"] = [(T - 700, "aus"), (T + 3700, "laedt"), (T + 4400, "aus")]
erg = F.buchen(reihen, zeit, T, 80.0, T + 6000, None, -1.0, TZ1)
check("FB11 Laden im Abschnitt macht ihn zur Ladung: kein Eintrag", erg["eintraege"] == [], erg)
reihen["ladeart"] = [(T - 700, "unknown")]
reihen["box"] = [(T - 700, "0.0"), (T + 3700, "1.5"), (T + 4400, "0.0")]
erg = F.buchen(reihen, zeit, T, 80.0, T + 6000, None, -1.0, TZ1)
check("FB11 ohne Ladeart zaehlt die Box ab 1 kW als Laden (vor 23.11. 22:40): 1,5 kW macht den Abschnitt zur Ladung",
      erg["eintraege"] == [], erg)
check("FB11 Aufruf: Zeitraum ueber 10 Tage ist ein Fehler",
      F.standzeit_aufruf([iso1(T), "80", iso1(T + 11 * 86400), "keins", "-1"]) == {"aus": {"eintraege": [], "fehler": "Zeitraum"}})


# --------------------------------------------------------------------------------------------------------------
# Ablaeufe: kleine Szenarien durch den Kern, Erwartung von Hand
# --------------------------------------------------------------------------------------------------------------
T0 = datetime(2026, 11, 27, 7, 0, tzinfo=FL.F.ZONE).timestamp()
TRK, BEW, AZ = "device_tracker.muster20_tracker", "binary_sensor.muster20_tracker_bewegung", "input_datetime.muster20_ladestand_zeit"


def basis(az_alt=3600, **merk):
    trk = ["home", {"ignition": False, "odometer": 5070000, "latitude": 53.1, "longitude": -24.6, "io800": 12600}]
    return {"name": "hand", "start": T0, "ende": T0 + 3600, "merk": merk, "zahlen": {}, "schritte": [], "zustaende": {
        TRK: trk, BEW: ["off", {}], "sensor.muster20_tracker_geschwindigkeit": ["0", {}],
        "device_tracker.muster26": ["home", {"latitude": 53.1001, "longitude": -24.6, "gps_accuracy": 10}],  # riegel: erlaubt (erfunden, im Atlantik)
        "sensor.iphone_von_muster26_geocoded_location": ["x", {"Name": "Lindenweg 3", "Locality": "Neustadt"}],  # riegel: erlaubt (erfundene Adresse)
        "sensor.muster20_car_battery": ["74.0", {}], "sensor.muster20_ladestand_geschatzt": ["76.5", {}],
        AZ: ["x", {"timestamp": float(int(T0 - az_alt))}], "input_number.muster20_ladestand_anker": ["76.5", {}],
        "input_number.muster20_anzeige_versatz": ["2.5", {}], "input_number.muster20_akku_netto": ["77.0", {}],
        "input_number.muster20_tracker_km_versatz": ["1.837", {}], "sensor.probe_charger_energy_active_import_register": ["5234.5", {}],
        "sensor.probe_mein_datenpaket_kilometerstand": ["5070", {"data_captured_at": "2026-11-26T18:00:00+00:00"}],
        "sensor.probe_charger_power_active_import": ["0.0", {}], "sensor.muster20_ladeart": ["aus", {}]}}


def trk(t, zone, ign, odo, la=53.1, volt=None):
    return [t, "zustand", TRK, zone, {"ignition": ign, "odometer": odo, "latitude": la, "longitude": -24.6,
                                     "io800": volt if volt is not None else (14100 if ign else 12600)}]


def merk_werte(kern, rolle):
    return [m[2] for m in kern["merk"] if m[1] == rolle]


def aufrufe_von(kern, art, ziel=None):
    return [a for a in kern["aufrufe"] if a[1] == art and (ziel is None or a[2] == ziel)]


s = basis()
s["schritte"] += [trk(T0 + 60, "home", True, 5070000), [T0 + 100, "zustand", BEW, "on", {}]]
k = FL.lauf(s)
lauf = [json.loads(v) for v in merk_werte(k, "laufend") if v]
check("FB12 Fahrt beginnt erst mit der ersten Bewegung (11.11.): Beginn = Bewegung, km-Stand mit Versatz, Ort Zone",
      lauf and lauf[0] == {"b": F._iso_lokal(T0 + 100), "s0": 76.5, "k0": 5071, "kg0": 5071.837, "o0": "Zuhause", "q": "t"}, lauf)
s = basis()
s["schritte"] += [trk(T0 + 60, "home", True, 5070000), trk(T0 + 400, "home", False, 5070000)]
k = FL.lauf(s)
check("FB13 Zuendung aus ohne Bewegung: keine Fahrt", merk_werte(k, "laufend") == [] and aufrufe_von(k, "kalender") == [], k["merk"])
s = basis()
s["schritte"] += [trk(T0 + 60, "home", True, 5070000), [T0 + 100, "zustand", BEW, "on", {}], trk(T0 + 150, "home", True, 5070050),
                  [T0 + 160, "zustand", BEW, "off", {}], trk(T0 + 200, "home", False, 5070050)]
k = FL.lauf(s)
check("FB14 unter 0,1 km (09.11.): kein Eintrag, Parkplatz bleibt, laufend leer",
      merk_werte(k, "laufend")[-1:] == [""] and aufrufe_von(k, "kalender") == [] and aufrufe_von(k, "zahl") == []
      and merk_werte(k, "wartet") == [], k["aufrufe"])


def fahrt_mit_frischem(vor_ende, az_alt=3600, faktor=None):
    s = basis(az_alt)
    s["km_faktor"] = faktor  # seit 16.12.2026 (Teil D)
    s["schritte"] += [trk(T0 + 60, "home", True, 5070000), [T0 + 100, "zustand", BEW, "on", {}]]
    for i in range(10):
        s["schritte"].append(trk(T0 + 120 + 30 * i, "not_home", True, 5070000 + 400 * (i + 1), 53.1 + 0.0036 * (i + 1)))
    ende = T0 + 500
    s["schritte"] += [[ende - vor_ende, "zustand", AZ, "x", {"timestamp": float(int(ende - vor_ende))}],
                      [ende - vor_ende + 0.2, "zustand", "sensor.muster20_ladestand_geschatzt", "75.0", {}],
                      [ende - 20, "zustand", BEW, "off", {}], trk(ende, "Arbeit", False, 5074000, 53.136)]
    return FL.lauf(s), ende


k, ende = fahrt_mit_frischem(110)
ev = aufrufe_von(k, "ereignis", "eintrag")
check("FB15 sofort schreiben (11.11.: 'dann bitte sofort schreiben'): Ladestand 110 s vor dem Ende, Eintrag nach 5 s",
      len(ev) == 1 and abs(ev[0][0] - (ende + 5)) < 0.01, [round(a[0] - ende, 3) for a in ev])
k, ende = fahrt_mit_frischem(130)
ev = aufrufe_von(k, "ereignis", "eintrag")
check("FB15 Ladestand 130 s vor dem Ende: 5 min warten", len(ev) == 1 and abs(ev[0][0] - (ende + 300)) < 0.01,
      [round(a[0] - ende, 3) for a in ev])
lauf = [json.loads(v)["s0"] for v in merk_werte(k, "laufend") if v]
check("FB16 Ladestand am Beginn nachschaerfen (04.11.): der Wert vor dem Beginn war ueber 1 h alt, der erste frische Wert in den "
      "ersten 5 min ersetzt s0 (76,5 -> 75,0)", lauf == [76.5, 75.0], lauf)
k, ende = fahrt_mit_frischem(130, az_alt=1800)
kal = aufrufe_von(k, "kalender")
lauf = [json.loads(v)["s0"] for v in merk_werte(k, "laufend") if v]
check("FB16 Wert vor dem Beginn unter 1 h alt: s0 bleibt", lauf == [76.5], lauf)
check("FB16 Daten-Zeile fmt=1 mit km_genau (09.11.), Titel mit einer Nachkommastelle, kWh = 1,5 Punkte x 77 kWh, Verbrauch je 100 km",
      bool(kal) and kal[0][3]["summary"] == "4,0 km · 76,5 → 75,0 %"
      and kal[0][3]["description"].endswith(";k0=5071;k1=5075;km=4;s0=76.5;s1=75.0;kwh=1.2;verbrauch=30.0;akku=77.0;km_genau=4.0"),
      kal[0][3] if kal else None)
s = basis()
s["schritte"] += [trk(T0 + 60, "home", True, 5070000), [T0 + 100, "zustand", BEW, "on", {}],
                  trk(T0 + 150, "not_home", True, 5070500, 53.105), [T0 + 200, "neustart"]]
k = FL.lauf(s)
check("FB17 Neustart waehrend der Fahrt mit Zuendung an (28.11.: stop): die Fahrt laeuft weiter",
      merk_werte(k, "laufend")[-1:] != [""] and aufrufe_von(k, "setzen", "wartet") == [] and len(k["starts"]) == 2, k["merk"])
s = basis(laufend=F._json({"b": F._iso_lokal(T0 - 600), "s0": 77.0, "k0": 5069, "o0": "Arbeit"}))
s["schritte"] += [[T0 + 100, "ereignis", "muster20_carplay_verbunden", {}]]
k = FL.lauf(s)
check("FB18 laufende Fahrt nie ueberschreiben (03.11.): CarPlay verbunden waehrend einer Fahrt unter 12 h aendert nichts",
      merk_werte(k, "laufend") == [], k["merk"])
s = basis(laufend=F._json({"b": F._iso_lokal(T0 - 900), "s0": 77.0, "k0": 5069, "o0": "Arbeit"}))
s["schritte"] += [[T0 + 100, "ereignis", "muster20_carplay_getrennt", {}], [T0 + 110, "ereignis", "muster20_carplay_verbunden", {}]]
k = FL.lauf(s)
check("FB19 CarPlay-Aussetzer (04.11.): Verbindung binnen 20 s zurueck, die Fahrt laeuft weiter",
      merk_werte(k, "laufend") == [] and merk_werte(k, "wartet") == [], k["merk"])
s = basis(laufend=F._json({"b": F._iso_lokal(T0 + 100), "s0": 77.0, "k0": 5069, "o0": "Arbeit"}))
s["schritte"] += [[T0 + 200, "zustand", "sensor.probe_mein_datenpaket_kilometerstand", "5080", {"data_captured_at": "2026-11-26T10:00:00+00:00"}]]
k = FL.lauf(s)
check("FB20 EU-Daten (03.11.): eine aeltere Aufnahmezeit zaehlt nicht", merk_werte(k, "laufend") == [] and k["aufrufe"] == [], k["aufrufe"])
s = basis(laufend=F._json({"b": F._iso_lokal(T0 - 60000), "s0": 77.0, "k0": 5069, "o0": "Arbeit"}))
s["start"], s["ende"] = T0 - 4 * 3600, T0  # 03:00 bis 07:00; die Fahrt begann um 14:20 am Vortag (ueber 12 h vor 03:30)
k = FL.lauf(s)
meld = aufrufe_von(k, "meldung")
check("FB21 nachts 03:30: Fahrt ohne Ende nach 12 h verworfen, mit Meldung",
      len(meld) == 1 and merk_werte(k, "laufend") == [""] and "hat kein Ende bekommen" in meld[0][3]["message"]
      and meld[0][3]["notification_id"] == "muster20_fahrtenbuch_ohne_ende", meld)
check("FB21 nachts: der Termin laeuft wie in HA kurz nach 03:30 (50 ms)",
      meld and abs(meld[0][0] - (datetime(2026, 11, 27, 3, 30, tzinfo=FL.F.ZONE).timestamp() + F.UHR_VERSATZ)) < 0.001, meld)
s = basis()
s["aus"] = ["beginnt_carplay", "endet_carplay", "km_zuordnen", "ohne_signal", "ohne_bt"]
s["schritte"] += [[T0 + 30, "ereignis", "muster20_carplay_verbunden", {}], trk(T0 + 60, "home", True, 5070000),
                  [T0 + 100, "zustand", BEW, "on", {}]]
k = FL.lauf(s)
lauf = [json.loads(v) for v in merk_werte(k, "laufend") if v]
check("FB23 wie auf der Anlage seit 09.11. (Umstellung auf den Tracker; beide CarPlay-Wege, Ersatzstart, ohne Signal, km aus): der Kurzbefehl startet nichts, "
      "die Fahrt beginnt ueber den Tracker", len(lauf) == 1 and lauf[0].get("q") == "t", lauf)
s = basis()
s["schritte"] += [trk(T0 + 60, "home", True, 5070000), [T0 + 100, "zustand", BEW, "on", {}]]
for i in range(10):
    s["schritte"].append(trk(T0 + 120 + 30 * i, "not_home", True, 5070000 + 400 * (i + 1), 53.1 + 0.0036 * (i + 1)))
s["schritte"] += [[T0 + 480, "zustand", BEW, "off", {}], trk(T0 + 500, "Arbeit", False, 5074000, 53.136),
                  [T0 + 600, "automation", "endet_zuendung", False], [T0 + 700, "automation", "endet_zuendung", True]]
k = FL.lauf(s)
check("FB23 Ausschalten beendet laufende Laeufe wie in HA (stop_actions): die Fahrt wartet, wird aber nicht geschrieben",
      merk_werte(k, "wartet") and aufrufe_von(k, "ereignis", "eintrag") == [] and aufrufe_von(k, "kalender") == [], k["aufrufe"][-3:])
q0 = F.Quellen(jetzt=T0, tracker=F.Stand("home", {"ignition": True}, T0 - 30, T0 - 30, T0 - 30))
e1 = F.schritt(F.Zustand(bereit=False), q0, F.Ereignis("anhaengen"))
e2 = F.schritt(F.Zustand(bereit=False), q0, F.Ereignis("start"))
check("FB24 FOXhome kommt dazu, waehrend HA laeuft (Neuladen): bereit, 03:30 gestellt, die Vorlage ohne Signal haengt an (scharf wie "
      "beim Start), aber keine Start-Ausloeser (HA startet nicht neu)",
      e1.zustand.bereit and e1.zustand.naechste_nacht is not None and e1.zustand.laeufe == ()
      and e1.zustand.ohne_signal_scharf is True and e2.zustand.ohne_signal_scharf is True
      and e1.zustand.ohne_signal_wert is False and e2.zustand.ohne_signal_wert is False
      and {L.aut for L in e2.zustand.laeufe} == {"beginnt_zuendung", "endet_zuendung"}, [L.aut for L in e2.zustand.laeufe])
z = F.Zustand(laufend=F._json({"b": "2026-11-27T07:00:00+01:00", "s0": 77.5, "k0": 1, "o0": "x" * 205}))
w = F._Arbeit(z, F.Quellen(jetzt=T0))
F._setzen(w, "probe", "laufend", F._json({"b": "2026-11-27T07:00:00+01:00", "s0": 77.5, "k0": 123456, "o0": "x" * 205}))
check("FB22 Merkzettel ueber 255 Zeichen: HA schreibt nicht (Warnung), der Aufruf steht trotzdem",
      w.z.laufend == z.laufend and len(w.aufrufe) == 1 and any("zu lang" in x for x in w.spur), w.spur)

# --------------------------------------------------------------------------------------------------------------
# Teil C: km-Stand am EU-Wert ausrichten (seit 11.12.2026, Plan docs/gliederung_plan_2026-12-08.md "Danach"; Betreiber 11.12.: "Erst
# nach Stufe 3"). Keine Automation in HA, nicht Teil von schritt: F.km_abgleich rechnet, fahrtenbuch_eigen schreibt. Erwartungen von Hand.
# --------------------------------------------------------------------------------------------------------------
T_AB = 1765400000.0  # abgestellt (irgendein Zeitpunkt)


def _utc(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def ka(km="5620", auf=T_AB + 600, alt_auf=T_AB - 7200, jetzt=T_AB + 2400, odo=5602463, ign=False, zuendung="off", aus_seit=T_AB - 10,
       versatz="1.837", laufend="", wartet="", wartet2="", parkplatz=None, attr=None, rechnen=None):
    """F.km_abgleich (oder rechnen, seit 16.12.2026 auch F.km_eu_punkt) mit einem Stand im Stand: Zuendung aus seit aus_seit,
    abgestellt um T_AB, ein EU-Wert aufgenommen um auf, angekommen um jetzt."""
    p = json.dumps({"o": "Zuhause", "e": F._iso_lokal(T_AB), "s": 70.0}) if parkplatz is None else parkplatz
    z = F.Zustand(laufend=laufend, wartet=wartet, wartet2=wartet2, parkplatz=p)
    ta = {"ignition": ign} if odo is None else {"ignition": ign, "odometer": odo}
    q = F.Quellen(jetzt=jetzt, tracker=F.Stand("home", ta),
                  zuendung=None if zuendung is None else F.Stand(zuendung, {}, aus_seit, aus_seit, aus_seit),
                  km_versatz=None if versatz is None else F.Stand(versatz))
    neu = F.Stand(km, {"data_captured_at": _utc(auf)} if attr is None else attr)
    alt = None if alt_auf is None else F.Stand("5600", {"data_captured_at": _utc(alt_auf)})
    return (rechnen or F.km_abgleich)(z, q, alt, neu)


v, g = ka()
check("FB30 km-Abgleich (11.12.2026): ein EU-Wert im Stand stellt den Versatz so, dass Tracker plus Versatz ihn ergibt "
      "(5620 - 5602,463 = 17,537; vorher 5604,3)", v == 17.537 and g == "nachgestellt", (v, g))
check("FB30 ohne vorigen EU-Wert (erster nach dem Start) gilt er als neu", ka(alt_auf=None) == (17.537, "nachgestellt"), ka(alt_auf=None))
check("FB31 unter 0,5 km Abweichung bleibt der Versatz (5604 gegen 5604,3); genau 0,5 stellt nach, 0,4 nicht",
      ka(km="5604") == (None, "km-Stand stimmt") and ka(km="5604.5", odo=5602000, versatz="2") == (2.5, "nachgestellt")
      and ka(km="5604.4", odo=5602000, versatz="2") == (None, "km-Stand stimmt")
      and ka(km="5603.5", odo=5602000, versatz="2") == (1.5, "nachgestellt"),
      [ka(km="5604"), ka(km="5604.5", odo=5602000, versatz="2"), ka(km="5604.4", odo=5602000, versatz="2"),
       ka(km="5603.5", odo=5602000, versatz="2")])
check("FB31 der Tracker zaehlt mehr als der Tacho: der Versatz wird kleiner, auch negativ",
      ka(km="5500") == (-102.463, "nachgestellt"), ka(km="5500"))
check("FB32 waehrend einer Fahrt nie (laufend mit Beginn)",
      ka(laufend=json.dumps({"b": F._iso_lokal(T_AB + 1800), "s0": 70.0, "k0": 5604, "kg0": 5604.3, "o0": "Zuhause", "q": "t"}))
      == (None, "eine Fahrt laeuft"))
check("FB33 nur mit Zuendung sicher aus: nicht mit der Vorlage an, nicht verfuegbar oder ohne sie, nicht mit ignition true am Tracker "
      "(der Waechter rechnet seine km von an bis aus)",
      ka(zuendung="on") == (None, "Zuendung nicht aus") and ka(ign=True) == (None, "Zuendung nicht aus")
      and ka(zuendung="unavailable") == (None, "Zuendung nicht aus") and ka(zuendung=None) == (None, "Zuendung nicht aus")
      and ka(ign=None)[0] == 17.537, (ka(zuendung="on"), ka(ign=True), ka(zuendung="unavailable"), ka(ign=None)))
check("FB34 ohne bekanntes Abstellen (Parkplatz leer, ohne Ende, Ende kein Datum) entscheidet die Zuendung allein",
      ka(parkplatz="")[0] == 17.537 and ka(parkplatz=json.dumps({"o": "x"}))[0] == 17.537
      and ka(parkplatz=json.dumps({"o": "x", "e": "kein Datum"}))[0] == 17.537
      and ka(parkplatz="", aus_seit=T_AB + 600) == (None, "nicht im Stand aufgenommen"))
check("FB35 im Stand heisst: mindestens 60 s nach dem Abstellen aufgenommen (59 s nicht, 60 s ja, vor dem Abstellen nie)",
      ka(auf=T_AB + 59) == (None, "nicht im Stand aufgenommen") and ka(auf=T_AB + 60)[0] == 17.537
      and ka(auf=T_AB - 600, alt_auf=T_AB - 7200, aus_seit=T_AB - 7000) == (None, "nicht im Stand aufgenommen"))
check("FB35 und mindestens 60 s, nachdem die Zuendung aus ging (beim Fahren aufgenommen, erst nach dem Abstellen angekommen; oder die "
      "Zuendung wechselte nach der Aufnahme, auch ueber einen Neustart): nicht",
      ka(aus_seit=T_AB + 541) == (None, "nicht im Stand aufgenommen") and ka(aus_seit=T_AB + 540)[0] == 17.537
      and ka(aus_seit=T_AB + 1200) == (None, "nicht im Stand aufgenommen"))
trk_fahrt = json.dumps({"b": F._iso_lokal(T_AB - 900), "e": F._iso_lokal(T_AB), "s0": 72.0, "s1": 70.0, "z": 1.0, "k0": 5599,
                        "kg0": 5599.1, "kg1": 5604.3, "o0": "Arbeit", "o1": "Zuhause", "q": "t"})
cp_fahrt = json.dumps({"b": F._iso_lokal(T_AB - 900), "e": F._iso_lokal(T_AB), "s0": 72.0, "s1": 70.0, "z": 1.0, "k0": 5599,
                       "o0": "Arbeit", "o1": "Zuhause"})
check("FB36 eine Tracker-Fahrt wartet auf ihren Eintrag (ihr Teilen rechnet mit dem Versatz von dann): nicht nachstellen, auch nicht "
      "mit ihr im zweiten Wartezettel; eine Fahrt ohne Tracker (CarPlay) haelt nicht auf",
      ka(wartet=trk_fahrt) == (None, "eine Tracker-Fahrt wartet auf ihren Eintrag")
      and ka(wartet2=trk_fahrt) == (None, "eine Tracker-Fahrt wartet auf ihren Eintrag")
      and ka(wartet=cp_fahrt) == (17.537, "nachgestellt"), (ka(wartet=trk_fahrt), ka(wartet=cp_fahrt)))
check("FB37 nur ein neuer EU-Wert (wie 'km-Stand zuordnen'): dieselbe oder eine aeltere Aufnahmezeit, kein Zahlwert, ohne Zeit: nichts",
      ka(alt_auf=T_AB + 600) == (None, "kein neuer EU-Wert") and ka(alt_auf=T_AB + 700) == (None, "kein neuer EU-Wert")
      and ka(km="unavailable") == (None, "kein neuer EU-Wert") and ka(attr={}) == (None, "kein neuer EU-Wert")
      and ka(attr={"data_captured_at": "kein Datum"}) == (None, "kein neuer EU-Wert"))
check("FB38 ohne Zaehler des Trackers (fehlt, Text, negativ) nichts",
      ka(odo=None) == (None, "Tracker ohne Zaehler") and ka(odo="5602463") == (None, "Tracker ohne Zaehler")
      and ka(odo=-1) == (None, "Tracker ohne Zaehler") and ka(odo=5602463.4)[0] == 17.537)
check("FB39 Versatz nicht lesbar (nicht verfuegbar, fehlt): nichts geschrieben",
      ka(versatz="unavailable") == (None, "Versatz nicht lesbar") and ka(versatz=None) == (None, "Versatz nicht lesbar"))
check("FB40 ausserhalb der Grenzen des Helfers (-1000..1000) nichts; am Rand ja",
      ka(km="6603.463") == (None, "Versatz ausserhalb des Helfers") and ka(km="6602.463") == (1000.0, "nachgestellt")
      and ka(km="4602.463") == (-1000.0, "nachgestellt"), (ka(km="6603.463"), ka(km="6602.463"), ka(km="4602.463")))
check("FB41 eine Aufnahme mehr als 60 s nach jetzt zaehlt nicht (Uhr des Autos voraus); 60 s ja",
      ka(auf=T_AB + 2461) == (None, "aufgenommen in der Zukunft") and ka(auf=T_AB + 2460)[0] == 17.537)
def ka_sicher(**kw):
    try:
        return ka(**kw)
    except Exception as err:  # noqa: BLE001 - eine Mutation darf die Pruefung nicht abbrechen
        return "Ausnahme", type(err).__name__


check("FB42 ein kaputter Merkzettel beendet nichts: kein Abgleich, keine Ausnahme",
      ka_sicher(laufend="{kaputt") == (None, "Merkzettel oder EU-Wert nicht lesbar")
      and ka_sicher(wartet="{kaputt") == (None, "Merkzettel oder EU-Wert nicht lesbar")
      and ka_sicher(parkplatz="{kaputt") == (None, "Merkzettel oder EU-Wert nicht lesbar"),
      (ka_sicher(laufend="{kaputt"), ka_sicher(wartet="{kaputt"), ka_sicher(parkplatz="{kaputt")))
check("FB43 die Grenzen stehen im Kern (0,5 km, 60 s, -1000..1000 wie der Helfer auf der Anlage)",
      F.KM_ABGLEICH_AB == 0.5 and F.KM_ABGLEICH_NACH_ENDE_S == 60 and F.VERSATZ_GRENZEN == (-1000.0, 1000.0))

# --------------------------------------------------------------------------------------------------------------
# Teil D: Strecke am EU-Wert (seit 16.12.2026, Betreiber: "Ja kann auf eu werte gestellt werden"). Jeder EU-Wert im Stand ist ein Punkt
# (EU-km, Tracker-km); der Faktor ist der Zuwachs des EU-Werts durch den des Trackers vom aeltesten bis zum neuesten Punkt. Strecke und
# Verbrauch einer Fahrt rechnen mit Tracker-km mal Faktor. Erwartungen von Hand.
# --------------------------------------------------------------------------------------------------------------
P = F.km_eu_punkt
check("FB44 Punkt des Faktors (16.12.2026): ein EU-Wert im Stand liefert EU-km und Tracker-km (5620 und 5602,463), auch wenn der "
      "km-Stand stimmt (nichts nachzustellen) und ohne lesbaren Versatz (den braucht der Punkt nicht)",
      ka(rechnen=P) == ((5620.0, 5602.463), "im Stand") and ka(km="5604", rechnen=P) == ((5604.0, 5602.463), "im Stand")
      and ka(versatz=None, rechnen=P) == ((5620.0, 5602.463), "im Stand")
      and ka(km="6603.463", rechnen=P) == ((6603.463, 5602.463), "im Stand"),
      (ka(rechnen=P), ka(km="5604", rechnen=P), ka(versatz=None, rechnen=P)))
nicht_im_stand = [dict(laufend=json.dumps({"b": F._iso_lokal(T_AB + 1800), "s0": 70.0, "k0": 5604, "q": "t"})), dict(zuendung="on"),
                  dict(ign=True), dict(zuendung=None), dict(auf=T_AB + 59), dict(aus_seit=T_AB + 541), dict(wartet=trk_fahrt),
                  dict(alt_auf=T_AB + 600), dict(km="unavailable"), dict(odo=None), dict(odo=-1), dict(auf=T_AB + 2461),
                  dict(laufend="{kaputt")]
check("FB44 kein Punkt, wo der km-Abgleich nicht im Stand ist, mit demselben Grund (Fahrt, Zuendung, Abstellen, wartende Tracker-Fahrt, "
      "kein neuer EU-Wert, Tracker ohne Zaehler, Zukunft, kaputter Merkzettel)",
      all(ka(rechnen=P, **kw)[0] is None and ka(rechnen=P, **kw) == ka(**kw) for kw in nicht_im_stand)
      and len({ka(**kw)[1] for kw in nicht_im_stand}) == 8,
      [(kw, ka(rechnen=P, **kw), ka(**kw)) for kw in nicht_im_stand if ka(rechnen=P, **kw) != ka(**kw) or ka(rechnen=P, **kw)[0]])
M_ = F.km_punkte_merken
p1 = M_([], 1, 5700, 5650)
p2 = M_(p1, 2, 5705, 5655)
p3 = M_(p2, 3, 5708, 5658)
p4 = M_(p3, 4, 5720, 5670)
check("FB45 Punkte merken: der erste, der zweite auch naeher als 10 km (der aelteste bleibt immer), ein dritter naeher als 10 km am "
      "letzten ersetzt ihn, ab 10 km kommt einer dazu",
      p1 == [[1.0, 5700.0, 5650.0]] and p2 == [[1.0, 5700.0, 5650.0], [2.0, 5705.0, 5655.0]]
      and p3 == [[1.0, 5700.0, 5650.0], [3.0, 5708.0, 5658.0]] and p4 == [[1.0, 5700.0, 5650.0], [3.0, 5708.0, 5658.0], [4.0, 5720.0, 5670.0]]
      and M_(p3, 4, 5717, 5667.9)[-1] == [4.0, 5717.0, 5667.9] and len(M_(p3, 4, 5717, 5667.9)) == 2 and p1 == [[1.0, 5700.0, 5650.0]],
      (p1, p2, p3, p4))
check("FB45 Ruecksprung: der Tracker mehr als 0,5 km zurueck oder der EU-Wert mehr als 1 km zurueck beginnt neu; genau 0,5 und genau "
      "1 nicht",
      M_(p4, 5, 5720, 5669.4) == [[5.0, 5720.0, 5669.4]] and M_(p4, 5, 5718.9, 5675) == [[5.0, 5718.9, 5675.0]]
      and M_(p4, 5, 5720, 5669.5) == [[1.0, 5700.0, 5650.0], [3.0, 5708.0, 5658.0], [5.0, 5720.0, 5669.5]]
      and M_(p4, 5, 5719, 5675) == [[1.0, 5700.0, 5650.0], [3.0, 5708.0, 5658.0], [5.0, 5719.0, 5675.0]],
      (M_(p4, 5, 5720, 5669.4), M_(p4, 5, 5718.9, 5675), M_(p4, 5, 5720, 5669.5), M_(p4, 5, 5719, 5675)))
check("FB45 Fenster: Punkte mehr als 1500 km Tracker hinter dem neuen fallen weg, genau 1500 bleibt",
      M_([[1, 4100, 4100], [2, 5200, 5150], [3, 5700, 5640]], 4, 5800, 5700) == [[2.0, 5200.0, 5150.0], [3.0, 5700.0, 5640.0],
                                                                             [4.0, 5800.0, 5700.0]]
      and M_([[1, 4100, 4200], [2, 5200, 5150]], 3, 5800, 5700) == [[1.0, 4100.0, 4200.0], [2.0, 5200.0, 5150.0], [3.0, 5800.0, 5700.0]],
      M_([[1, 4100, 4100], [2, 5200, 5150], [3, 5700, 5640]], 4, 5800, 5700))
check("FB45 unlesbare Punkte im Speicher (zu kurz, Text, leer, Wahrheitswert, keine Liste) fallen weg, die lesbaren bleiben",
      M_([[1, 2], "x", [1, "a", 3], None, [1, 5700, 5650], [True, 1, 2]], 2, 5720, 5670) == [[1.0, 5700.0, 5650.0], [2.0, 5720.0, 5670.0]]
      and M_("kaputt", 1, 5700, 5650) == [[1.0, 5700.0, 5650.0]] and M_(None, 1, 5700, 5650) == [[1.0, 5700.0, 5650.0]]
      and F.km_punkte_lesen([[1, "2", 3.5]]) == [[1.0, 2.0, 3.5]] and F.km_punkte_lesen({"a": 1}) == []
      and F.km_punkte_lesen([[True, 1, 2], [1, False, 2], [1, 2, 3]]) == [[1.0, 2.0, 3.0]],
      M_([[1, 2], "x", [1, "a", 3], None, [1, 5700, 5650], [True, 1, 2]], 2, 5720, 5670))
K_ = F.km_faktor
check("FB46 Faktor: EU-Zuwachs durch Tracker-Zuwachs vom aeltesten bis zum neuesten Punkt (103 durch 100 = 1,03; Punkte dazwischen "
      "zaehlen nicht), auf 4 Stellen (135 durch 129,05 = 1,0461)",
      K_([[1, 5700, 5650], [2, 5803, 5750]]) == 1.03 and K_([[1, 5000, 5000], [2, 5050, 5040], [3, 5104, 5100]]) == 1.04
      and K_([[1, 5000, 5000], [2, 5135, 5129.05]]) == 1.0461,
      (K_([[1, 5700, 5650], [2, 5803, 5750]]), K_([[1, 5000, 5000], [2, 5135, 5129.05]])))
check("FB46 kein Faktor unter 100 km Tracker (99,9 nicht, 100 ja), ausserhalb 0,9 bis 1,2 (die Raender gelten), mit einem Punkt, ohne "
      "Punkte oder mit unlesbaren",
      K_([[1, 5700, 5650], [2, 5802, 5749.9]]) is None and K_([[1, 5700, 5650], [2, 5803, 5750]]) == 1.03
      and K_([[1, 5000, 5000], [2, 5125, 5100]]) is None and K_([[1, 5000, 5000], [2, 5085, 5100]]) is None
      and K_([[1, 5000, 5000], [2, 5090, 5100]]) == 0.9 and K_([[1, 5000, 5000], [2, 5120, 5100]]) == 1.2
      and K_([[1, 5000, 5000], [2, 4900, 5100]]) is None
      and K_([[1, 5000, 5000]]) is None and K_([]) is None and K_(None) is None and K_([[1, "a", 3], [2, 4, 5]]) is None
      and K_([[1], [2]]) is None,
      (K_([[1, 5000, 5000], [2, 5090, 5100]]), K_([[1, 5000, 5000], [2, 5120, 5100]])))
k, ende = fahrt_mit_frischem(130, az_alt=1800, faktor=1.03)
kal = aufrufe_von(k, "kalender")
check("FB47 Eintrag mit Faktor 1,03: Strecke 4,0 km Tracker mal 1,03 = 4,12 km (Titel 4,1), Verbrauch mit ihr (1,2 kWh durch 4,12 km = "
      "29,1 statt 30,0), die Klammer nennt Tracker und Faktor, die Daten-Zeile haengt km_tracker und km_faktor hinten an",
      bool(kal) and kal[0][3]["summary"] == "4,1 km · 76,5 → 75,0 %"
      and "Strecke: 4,1 km (Tracker 4,0 km, mal 1,030 auf den EU-Wert; km-Stand 5071,8 → 5075,8)" in kal[0][3]["description"]
      and "Verbrauch: 29,1 kWh/100 km" in kal[0][3]["description"]
      and kal[0][3]["description"].endswith(";k0=5071;k1=5075;km=4;s0=76.5;s1=75.0;kwh=1.2;verbrauch=29.1;akku=77.0;km_genau=4.12"
                                            ";km_tracker=4.0;km_faktor=1.03"),
      kal[0][3] if kal else None)
k, ende = fahrt_mit_frischem(130, az_alt=1800, faktor=None)
kal = aufrufe_von(k, "kalender")
check("FB47 ohne Faktor wie bisher (Tracker, Daten-Zeile ohne die neuen Schluessel)",
      bool(kal) and kal[0][3]["summary"] == "4,0 km · 76,5 → 75,0 %"
      and "Strecke: 4,0 km (Tracker, km-Stand 5071,8 → 5075,8)" in kal[0][3]["description"]
      and kal[0][3]["description"].endswith(";verbrauch=30.0;akku=77.0;km_genau=4.0"), kal[0][3] if kal else None)
k, ende = fahrt_mit_frischem(130, az_alt=1800, faktor=1.0461)
kal = aufrufe_von(k, "kalender")
check("FB47 Faktor 1,0461: 4,0 km mal 1,0461 = 4,1844, auf 2 Stellen 4,18 km (Titel 4,2), Verbrauch 1,2 durch 4,18 = 28,7; die Klammer "
      "nennt den Faktor auf 3 Stellen",
      bool(kal) and kal[0][3]["summary"] == "4,2 km · 76,5 → 75,0 %"
      and "Strecke: 4,2 km (Tracker 4,0 km, mal 1,046 auf den EU-Wert; km-Stand 5071,8 → 5075,8)" in kal[0][3]["description"]
      and kal[0][3]["description"].endswith(";verbrauch=28.7;akku=77.0;km_genau=4.18;km_tracker=4.0;km_faktor=1.0461"),
      kal[0][3] if kal else None)


def kalender_sicher(**kw):
    try:
        return aufrufe_von(fahrt_mit_frischem(130, az_alt=1800, **kw)[0], "kalender")
    except Exception as err:  # noqa: BLE001 - eine Mutation darf die Pruefung nicht abbrechen
        return "Ausnahme", type(err).__name__


ohne_faktor = kalender_sicher()
check("FB47 ein Faktor, der keine Kommazahl ist (Text, Wahrheitswert, ganze Zahl), gilt nicht: der Eintrag wie ohne Faktor",
      bool(ohne_faktor) and all(kalender_sicher(faktor=x) == ohne_faktor for x in ("1.03", True, 1)),
      [kalender_sicher(faktor=x) for x in ("1.03", True, 1)])
check("FB48 die Grenzen stehen im Kern (ab 100 km, Fenster 1500 km, 0,9 bis 1,2, Abstand 10 km, Ruecksprung 0,5 km)",
      F.KM_FAKTOR_AB == 100.0 and F.KM_FAKTOR_FENSTER == 1500.0 and F.KM_FAKTOR_GRENZEN == (0.9, 1.2) and F.KM_PUNKT_ABSTAND == 10.0
      and F.KM_RUECKSPRUNG == 0.5)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
