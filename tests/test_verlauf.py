"""Pruefungen fuer den Energieverlauf (Baustein 6a, FOXcores history_collector/history_store nach FOXhome: kern/verlauf.py,
verlauf_ablage.py, verlauf_quellen.py). Ohne HA, ohne FOXcore.

Teil A: Regeln und Bauform einzeln, von Hand gerechnet, mit FOXcores Aufgabennummern (H6 Zeigeralter, #269 Deckel, #223/#250/#286
Auto, #241 Prognose je Tag, #296 Riegel, #206 Aufraeumen) und Muster26s Regeln (H03 kein Preis entscheidet, H16 nicht geraetespezifisch).

Teil B: die Faelle der Gegenprobe (werkzeuge/verlauf_gegenprobe.py, 02.12.2026). Dort lief FOXcores eigener Code (history_collector.py,
history_store.py, solar_window.py, foxdynergie._round, Commit 6fb9aec) mit HAs echtem dt_util neben FOXhome an derselben Welt.
Gespeichert sind FOXcores Antworten je Takt (Zeile, Log, Ausnahme, Pruefsumme aller drei Tabellen); FOXhome muss Takt fuer Takt
dasselbe liefern. So bleibt die Pruefung gueltig, wenn FOXcore einmal abgeschaltet ist. Die Faelle laufen parallel.

Teil C: das Nachrechnen gegen FOXcores Datei auf der Anlage (werkzeuge/verlauf_nachrechnen.py; Lesung 22.11. bis 02.12.2026 aus HAs
Recorder, neutrale Namen): jede Zeile Spalte fuer Spalte, die Prognose je Tag, und jede Abweichung mit ihrer Ursache.
Die Lesung bleibt; das Werkzeug ist seit Stufe 2e der Gliederung in Rente (zuletzt im Commit 3e04fe3), ebenso verlauf_recorder.py.

Namen beginnen mit "VL" (Verlauf) oder mit der Kennung einer Regel aus docs/regelwerk.md.
Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_verlauf.py
Umgebung FOXHOME_VERLAUF_SCHNELL=1: ohne Teil C und ohne Parallelbetrieb (fuer werkzeuge/verlauf_mutationen.py).
"""

from __future__ import annotations

import gzip
import json
import os
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402
import _verlauf_lauf as L  # noqa: E402

V, A, Q = L.V, L.A, L.Q
UTC = timezone.utc
BERLIN = ZoneInfo("Europe/Berlin")
SCHNELL = os.environ.get("FOXHOME_VERLAUF_SCHNELL") == "1"
FAELLE = os.path.join(HIER, "verlauf_faelle", "gegenprobe_2026-12-02.json.gz")
LESUNG = os.path.join(HIER, "verlauf_faelle", "recorder_2026-12-02.json.gz")
ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


ORDNER = ""  # main() legt ihn an (nicht beim Import: die Kindprozesse laden diese Datei mit)


def versuch(fn, *args):
    """Ruft fn; eine Ausnahme ist dann die Antwort (eine Pruefung soll fallen, nicht die Suite abstuerzen)."""
    try:
        return fn(*args)
    except Exception as fehler:  # noqa: BLE001
        return fehler


def neue_ablage(name: str):
    pfad = os.path.join(ORDNER, name + ".db")
    if os.path.exists(pfad):
        os.remove(pfad)
    ablage = A.FoxcoreHistoryStore(pfad)
    ablage._connect().close()  # Tabellen anlegen, damit Startzeilen hineinpassen
    return ablage, pfad


def zeilen(pfad: str):
    return {z["slot_start_utc"]: z for z in L.dump(pfad, boerse_weg=False)["energy_price_history"]}


def tag_zeilen(pfad: str):
    return {z["date"]: z for z in L.dump(pfad)["solar_forecast_daily"]}


G1 = {"grid_import_kwh": ["sensor.bezug"], "grid_export_kwh": ["sensor.einspeisung"], "solar_kwh": ["sensor.sonne"],
      "battery_charge_kwh": ["sensor.geladen_a", "sensor.geladen_b"], "battery_discharge_kwh": []}


def eingang(slot: datetime, jetzt=None, **mehr):
    werte = dict(slot_start=slot, jetzt=jetzt or slot + timedelta(minutes=15, seconds=10.3), gruppen=G1, zone="Europe/Berlin")
    werte.update(mehr)
    return V.Eingang(**werte)


T0 = datetime(2026, 11, 30, 9, 0, tzinfo=UTC)

def _fall(fall):
    ordner = tempfile.mkdtemp(prefix="verlauf_fall_")
    try:
        n, fehler = L.fall_fahren(fall, ordner)
        return fall["name"], len(fall["takte"]), n, fehler
    finally:
        shutil.rmtree(ordner, ignore_errors=True)



def teil_a():
    # ----------------------------------------------------------------------------------------------------------------------
    # Teil A: Regeln einzeln
    # ----------------------------------------------------------------------------------------------------------------------
    check("H16 Grenzen: Voreinstellung = FOXcores Konstanten (2,0 kWh Hausdeckel, 11 kW der Box); Zeigeralter 20 min, Zuschlag 1,2, "
          "Morgenprognose ab 6 Uhr, Aufbewahrung 730 Tage, 14 Istwerte je Lauf",
          V.GRENZEN == V.Grenzen(2.0, 11000.0) and V.ZEIGER_HOECHSTALTER_MIN == 20.0 and V.AUTO_ZUSCHLAG == 1.2 and V.SLOT_STUNDEN == 0.25
          and V.MORGEN_STUNDE == 6 and V.AUFBEWAHRUNG_TAGE == 730 and V.IST_TAGE == 14)
    proben = [(None, None), (True, None), (False, None), (3, 3.0), (2.5, 2.5), ("12,5", 12.5), (" 7 ", 7.0), ("unknown", None),
              ("unavailable", None), ("", None), ("None", None), ("NULL", None), ("abc", None), ("nan", None), ("1_000", 1000.0), ("-0", -0.0)]
    check("VL zahl (history_collector._number): Texte, Komma, unknown/unavailable/leer/none/null, bool und NaN wie FOXcore",
          all(L.wert(V.zahl(a)) == L.wert(b) for a, b in proben) and V.zahl("inf") == float("inf"),
          str([(a, V.zahl(a)) for a, b in proben if L.wert(V.zahl(a)) != L.wert(b)]))
    jetzt = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
    check("VL H6 Zeigeralter: ohne Zeit veraltet; genau 20 min gilt noch, 20 min + 1 us nicht mehr; eine Zeit nach jetzt (Uhr zurueck) gilt",
          V.zeiger_veraltet(None, jetzt) and not V.zeiger_veraltet(jetzt - timedelta(minutes=20), jetzt)
          and V.zeiger_veraltet(jetzt - timedelta(minutes=20, microseconds=1), jetzt) and not V.zeiger_veraltet(jetzt + timedelta(minutes=5), jetzt))
    check("VL #269 Deckel der Box: 11 kW x 0,25 h x 1,2 = 3,3 kWh; kleiner eingestellt (3,6 kW, 0, -5, Text, nichts) senkt ihn nicht, 22 kW hebt ihn",
          all(abs(V.auto_deckel_kwh(x) - 3.3) < 1e-12 for x in (11000.0, 3600.0, 0, -5, "abc", None)) and abs(V.auto_deckel_kwh(22000) - 6.6) < 1e-12)
    check("VL #269 Deckel je Gruppe: Auto = Deckel der Box; Netzbezug im echten Betrieb 2,0 + Box, in der Simulation 2,0; Sonne/Speicher/"
          "Einspeisung 2,0", V.deckel_kwh("ev_charged_kwh", 3.3, False) == 3.3 and V.deckel_kwh("grid_import_kwh", 3.3, True) == 2.0 + 3.3
          and V.deckel_kwh("grid_import_kwh", 3.3, False) == 2.0
          and all(V.deckel_kwh(g, 3.3, True) == 2.0 for g in ("grid_export_kwh", "solar_kwh", "battery_charge_kwh", "battery_discharge_kwh")))
    check("H16 die Deckel sind Einstellung: ein anderer Haushalt (3 kWh, 22-kW-Box) bekommt seine",
          V.deckel_kwh("solar_kwh", 3.3, False, V.Grenzen(3.0, 11000.0)) == 3.0
          and abs(V.auto_deckel_kwh(11000.0, V.Grenzen(2.0, 22000.0)) - 6.6) < 1e-12)

    energie = {"data": {"energy_sources": [
        {"type": "solar", "stat_energy_from": "sensor.sonne_a"},
        {"type": "battery", "stat_energy_from": "sensor.a_ent", "stat_energy_to": "sensor.a_gel"},
        {"type": "grid", "stat_energy_from": " sensor.bezug ", "stat_energy_to": "sensor.ein",
         "flow_from": [{"stat_energy_from": "sensor.bezug"}, {"stat_energy_from": "sensor.bezug_2"}], "flow_to": [{"stat_energy_to": "sensor.ein_2"}]},
        {"type": "solar", "stat_energy_from": "foxcore:archiv"}, "kein dict", {"type": "gas", "stat_energy_from": "sensor.gas"},
        {"type": "solar", "stat_energy_from": "sensor.sonne_a"}]}}
    g = V.gruppen_aus_energie(energie)
    check("VL Gruppen aus .storage/energy wie FOXcore: Reihenfolge der Quellen, flach und flow_from/flow_to, ohne Doppelte, Leerzeichen weg, "
          "Archiv-Statistik bleibt drin, Fremdes faellt weg",
          g == {"grid_import_kwh": ["sensor.bezug", "sensor.bezug_2"], "grid_export_kwh": ["sensor.ein", "sensor.ein_2"],
                "solar_kwh": ["sensor.sonne_a", "foxcore:archiv"], "battery_charge_kwh": ["sensor.a_gel"], "battery_discharge_kwh": ["sensor.a_ent"]}, str(g))
    try:
        V.gruppen_aus_energie(None)
        check("VL eine Datei mit null wirft wie in FOXcore (dann schreibt der Takt nichts)", False)
    except AttributeError:
        check("VL eine Datei mit null wirft wie in FOXcore (dann schreibt der Takt nichts)", True)
    pfad_e = os.path.join(ORDNER, "energy")
    fehlt = versuch(Q.energie_lesen, pfad_e)
    open(pfad_e, "w").write("{kaputt")
    kaputt = versuch(Q.energie_lesen, pfad_e)
    check("VL energie_lesen: fehlt die Datei oder ist sie kein JSON, gibt es {} (FOXcore: leere Gruppen)",
          fehlt == {} and kaputt == {} and all(v == [] for v in V.gruppen_aus_energie({}).values()), f"{fehlt!r} {kaputt!r}")

    b = datetime(2026, 10, 25, 1, 15, 10, tzinfo=UTC)  # 02:15:10 Sommerzeit
    check("ZEIT Viertelstunde des Ausloesers: 00:15:10 -> 00:00 (UTC), 00:00:10 -> 23:45 am Vortag, spaet um 00:29:59 -> 00:00; in der "
          "Rueckstellnacht die beiden 02:15:10 Ortszeit -> zwei verschiedene Viertelstunden",
          V.slot_anfang(datetime(2026, 11, 30, 0, 15, 10, tzinfo=UTC)) == datetime(2026, 11, 30, 0, 0, tzinfo=UTC)
          and V.slot_anfang(datetime(2026, 11, 30, 0, 0, 10, tzinfo=UTC)) == datetime(2026, 11, 29, 23, 45, tzinfo=UTC)
          and V.slot_anfang(datetime(2026, 11, 30, 0, 29, 59, tzinfo=UTC)) == datetime(2026, 11, 30, 0, 0, tzinfo=UTC)
          and V.slot_anfang(b.astimezone(BERLIN)) == datetime(2026, 10, 25, 1, 0, tzinfo=UTC)
          and V.slot_anfang((b + timedelta(hours=1)).astimezone(BERLIN)) == datetime(2026, 10, 25, 2, 0, tzinfo=UTC))
    check("ZEIT Zone wie FOXcore: ein Name wird zur Zone, ungueltig oder leer heisst UTC",
          V.zone_von("Europe/Berlin") == BERLIN and str(V.zone_von("Mond/Krater")) == "UTC" and str(V.zone_von(None)) == "UTC")

    # Ein Ablauf von Hand: zwei Takte im Abstand von 15 min, dann eine Luecke (30 min), dann wieder einer
    ab, pfad = neue_ablage("hand")
    z1 = {"sensor.bezug": "1000.000", "sensor.einspeisung": "50.000", "sensor.sonne": "unavailable", "sensor.geladen_a": "10.0", "sensor.geladen_b": "20.0"}
    z2 = {"sensor.bezug": "1000.250", "sensor.einspeisung": "50.000", "sensor.sonne": "300.5", "sensor.geladen_a": "10.5", "sensor.geladen_b": "19.0"}
    z3 = {"sensor.bezug": "1000.500", "sensor.einspeisung": "50.100", "sensor.sonne": "300.9", "sensor.geladen_a": "10.9", "sensor.geladen_b": "19.2"}
    e1 = V.takt(ab, eingang(T0, zustaende=z1))
    e2 = V.takt(ab, eingang(T0 + timedelta(minutes=15), zustaende=z2))
    r = zeilen(pfad)
    check("VL H6 der erste Takt legt die Zeiger an und bucht ehrlich nichts (alle Energiespalten leer)",
          all(r[T0.isoformat()][s] is None for s in V.SPALTEN), str(r[T0.isoformat()]))
    z = r[(T0 + timedelta(minutes=15)).isoformat()]
    check("VL H6 zweiter Takt: Netzbezug 0,25 kWh, Einspeisung 0; Sonne leer (vorher unavailable, kein Zeiger); Speicher laden 0,5 kWh, "
          "denn der zweite Zaehler lief zurueck (19 < 20: nur sein Beitrag faellt weg)",
          z["grid_import_kwh"] == L.wert(1000.25 - 1000.0) and z["grid_export_kwh"] == "f0.0" and z["solar_kwh"] is None
          and z["battery_charge_kwh"] == L.wert(0.5) and z["battery_discharge_kwh"] is None, str(z))
    e3 = V.takt(ab, eingang(T0 + timedelta(minutes=45), zustaende=z3))
    e4 = V.takt(ab, eingang(T0 + timedelta(minutes=60), zustaende=dict(z3, **{"sensor.bezug": "1000.600"})))
    r = zeilen(pfad)
    check("VL H6 nach einer Luecke (Zeiger 30 min alt) bleibt die Viertelstunde leer, statt die ganze Luecke zu buchen; der Takt danach "
          "rechnet wieder (0,1 kWh)", r[(T0 + timedelta(minutes=45)).isoformat()]["grid_import_kwh"] is None
          and r[(T0 + timedelta(minutes=60)).isoformat()]["grid_import_kwh"] == L.wert(1000.6 - 1000.5))
    check("VL der Kern gibt die Zeile zurueck, wie er sie schreibt (ohne Viertelstunde), und fuehrt ev_simulated ohne Auto als leer",
          e2.zeile["grid_import_kwh"] == 1000.25 - 1000.0 and e2.zeile["ev_simulated"] is None and set(V.SPALTEN) <= set(e2.zeile))

    ab, pfad = neue_ablage("sprung")
    V.takt(ab, eingang(T0, zustaende={"sensor.bezug": "10.0", "sensor.einspeisung": "5.0"}, auto={"vehicle_mode": "simulation"}))
    e = V.takt(ab, eingang(T0 + timedelta(minutes=15), zustaende={"sensor.bezug": "12.5", "sensor.einspeisung": "7.5"},
                          auto={"vehicle_mode": "simulation"}))
    z = zeilen(pfad)[(T0 + timedelta(minutes=15)).isoformat()]
    check("VL #269 Simulation: 2,5 kWh Netzbezug und 2,5 kWh Einspeisung in 15 min sind unplausibel (Deckel 2,0): beide leer, je eine "
          "Warnung mit Wert, Zeiger, alt, neu und Deckel", z["grid_import_kwh"] is None and z["grid_export_kwh"] is None
          and [m[:2] for m in e.meldungen] == [("warning", "unplausibel")] * 2 and e.meldungen[0][3] == "grid_import_kwh:sensor.bezug"
          and e.meldungen[0][6] == 2.0, str(e.meldungen))
    ab, pfad = neue_ablage("sprung_echt")
    V.takt(ab, eingang(T0, zustaende={"sensor.bezug": "10.0"}, auto={"vehicle_mode": "real", "total_charged_kwh": 100.0}))
    e = V.takt(ab, eingang(T0 + timedelta(minutes=15), zustaende={"sensor.bezug": "14.0"},
                          auto={"vehicle_mode": " REAL ", "total_charged_kwh": 102.75}))
    z = zeilen(pfad)[(T0 + timedelta(minutes=15)).isoformat()]
    check("VL #269/#223 echter Betrieb: 4,0 kWh Netzbezug gelten (Deckel 2,0 + 3,3), die Box 2,75 kWh (11 kW), Netzanteil des Autos = "
          "min(Box, Netzbezug) = 2,75; ev_simulated 0 (auch bei \" REAL \")",
          z["grid_import_kwh"] == "f4.0" and z["ev_charged_kwh"] == "f2.75" and z["ev_grid_kwh"] == "f2.75" and z["ev_simulated"] == 0
          and not e.meldungen, str(z))
    V.takt(ab, eingang(T0 + timedelta(minutes=30), zustaende={"sensor.bezug": "unavailable"},
                       auto={"vehicle_mode": "real", "total_charged_kwh": 103.0}))
    z = zeilen(pfad)[(T0 + timedelta(minutes=30)).isoformat()]
    check("VL #223 ohne gemessenen Netzbezug bleibt der Netzanteil des Autos leer (geraten wird nicht)",
          z["ev_charged_kwh"] == L.wert(103.0 - 102.75) and z["ev_grid_kwh"] is None, str(z))
    V.takt(ab, eingang(T0 + timedelta(minutes=45), auto={"vehicle_mode": "simulation", "total_charged_kwh": 5.0, "total_grid_charged_kwh": 1.0}))
    V.takt(ab, eingang(T0 + timedelta(minutes=60), auto={"vehicle_mode": "simulation", "total_charged_kwh": 5.5, "total_grid_charged_kwh": 1.2}))
    V.takt(ab, eingang(T0 + timedelta(minutes=75), auto={"vehicle_mode": "", "total_charged_kwh": 6.0}))
    r = zeilen(pfad)
    c = {k: (v["ev_charged_kwh"], v["ev_grid_kwh"], v["ev_simulated"]) for k, v in r.items()}
    check("VL #223/#250 Moduswechsel: die Simulation hat ihren eigenen Zeiger (erster Takt leer), dann 0,5 und 0,2 kWh mit ev_simulated 1; "
          "ohne Modus ev_simulated leer und der Zeiger der Simulation laeuft weiter (0,5 kWh)",
          c[(T0 + timedelta(minutes=45)).isoformat()] == (None, None, 1)
          and c[(T0 + timedelta(minutes=60)).isoformat()] == (L.wert(0.5), L.wert(1.2 - 1.0), 1)
          and c[(T0 + timedelta(minutes=75)).isoformat()] == (L.wert(0.5), None, None), str(c))

    ab, pfad = neue_ablage("doppelt")
    V.takt(ab, eingang(T0, auto={"vehicle_mode": "simulation", "total_charged_kwh": 1.0}))
    V.takt(ab, eingang(T0, jetzt=T0 + timedelta(minutes=16), auto={"vehicle_mode": "real", "total_charged_kwh": 2.0}))
    z = zeilen(pfad)[T0.isoformat()]
    check("VL zwei Ausloeser in derselben Viertelstunde: der zweite ueberschreibt die ganze Zeile, auch ev_simulated (1 -> 0)",
          z["ev_simulated"] == 0 and len(zeilen(pfad)) == 1, str(z))

    # Prognose je Tag (#241) und Riegel (#296)
    ab, pfad = neue_ablage("prognose")
    heute = "2026-11-30"
    p_ok = {"ok": True, "today": {"date": heute, "energy_kwh": 4.567}}
    s0545 = datetime(2026, 11, 30, 4, 45, tzinfo=UTC)  # 05:45 Ortszeit
    V.takt(ab, eingang(s0545, prognose=p_ok))
    check("VL #241 vor 06:00 Ortszeit wird keine Morgenprognose festgehalten", heute not in tag_zeilen(pfad))
    V.takt(ab, eingang(s0545 + timedelta(minutes=15), prognose={"ok": True, "today": {"date": "2026-11-29", "energy_kwh": 9.0}}))
    V.takt(ab, eingang(s0545 + timedelta(minutes=30), prognose=dict(p_ok, ok=False)))
    check("VL #241 ab 06:00 nicht mit dem Datum von gestern (Zwischenspeicher nach Mitternacht) und nicht, wenn ok fehlt", heute not in tag_zeilen(pfad))
    e = V.takt(ab, eingang(s0545 + timedelta(minutes=45), prognose=p_ok, jetzt=s0545 + timedelta(hours=1, seconds=10.5)))
    V.takt(ab, eingang(s0545 + timedelta(minutes=60), prognose={"ok": True, "today": {"date": heute, "energy_kwh": 7.0}}))
    t = tag_zeilen(pfad).get(heute, {})
    check("VL #241 die erste gueltige ab 06:00 gilt (4,567 kWh, Zeit der Lesung), spaetere ueberschreiben sie nicht",
          t.get("forecast_kwh") == "f4.567" and t.get("forecast_at_utc") == "2026-11-30T05:45:10.500000+00:00" and e.morgen == (heute, 4.567), str(t))
    ab, pfad = neue_ablage("riegel")
    e = V.takt(ab, eingang(s0545 + timedelta(minutes=45), prognose=p_ok, prognose_nur_anzeige=True))
    e2 = V.takt(ab, eingang(s0545 + timedelta(minutes=60), prognose=dict(p_ok, plan=True)))
    check("VL #296 eine Anzeige-Quelle (Plan-Instanz oder Plan-Merker in der Kurve) bucht keine Morgenprognose und meldet einen Fehler",
          heute not in tag_zeilen(pfad) and e.meldungen == [("error", "nur_anzeige", "instanz")] and e2.meldungen == [("error", "nur_anzeige", "kurve")])

    ab, pfad = neue_ablage("ist")
    L.saat_schreiben(pfad, {"solar_forecast_daily": [["date", "forecast_kwh"], ["2026-10-25", 5.0], ["2026-10-26", 6.0], ["2026-10-20", 1.0]],
                            "energy_price_history": [["slot_start_utc", "solar_kwh"], ["2026-10-24T21:45:00+00:00", 9.0],
                                                     ["2026-10-24T22:00:00+00:00", 0.5], ["2026-10-25T22:45:00+00:00", 0.25],
                                                     ["2026-10-26T23:00:00+00:00", 7.0], ["2026-10-26T10:00:00+00:00", None]]})
    V.takt(ab, eingang(datetime(2026, 10, 27, 9, 30, tzinfo=UTC)))
    check("VL #241 Istwerte nur zur vollen Stunde", all(v["actual_kwh"] is None for v in tag_zeilen(pfad).values()))
    e = V.takt(ab, eingang(datetime(2026, 10, 27, 10, 0, tzinfo=UTC)))
    t = tag_zeilen(pfad)
    check("VL #241/ZEIT der 25.10. hat 25 Stunden (22:00 bis 23:00 UTC): 0,5 + 0,25 = 0,75 kWh; der 26.10. hat nur leere Zeilen (die "
          "Zeile 23:00 UTC am 26.10. ist schon der 27.) und der 20.10. keine: beide bleiben offen statt 0 kWh",
          t["2026-10-25"]["actual_kwh"] == L.wert(0.75) and t["2026-10-26"]["actual_kwh"] is None and t["2026-10-20"]["actual_kwh"] is None
          and e.ist == [("2026-10-25", 0.75)], str(t))

    ab, pfad = neue_ablage("raeumen")
    L.saat_schreiben(pfad, {"energy_price_history": [["slot_start_utc", "grid_import_kwh", "fixed_price_ct_kwh", "dynamic_price_ct_kwh", "ev_simulated"],
                                                     ["2024-11-01T10:00:00+00:00", 0.3, 30.89, 25.0, 1], ["2024-11-01T10:15:00+00:00", None, 30.89, None, None],
                                                     ["2025-06-01T10:00:00+00:00", 0.4, 30.89, 20.0, None]]})
    e = V.takt(ab, eingang(datetime(2026, 12, 2, 3, 0, tzinfo=UTC)))
    r = zeilen(pfad)
    check("VL #206 um 03:00 UTC: Zeilen aelter als 730 Tage verlieren die Energie (eine Zeile, die leere zaehlt nicht), Preise bleiben, Meldung",
          r["2024-11-01T10:00:00+00:00"]["grid_import_kwh"] is None and r["2024-11-01T10:00:00+00:00"]["fixed_price_ct_kwh"] == "f30.89"
          and r["2024-11-01T10:00:00+00:00"]["dynamic_price_ct_kwh"] == "f25.0" and r["2024-11-01T10:00:00+00:00"]["ev_simulated"] is None
          and r["2025-06-01T10:00:00+00:00"]["grid_import_kwh"] == "f0.4" and e.geraeumt == 1 and e.meldungen == [("debug", "geraeumt", 1)])

    # H03: kein Preis im Kern, die Preise als Beiwerte
    ab, pfad = neue_ablage("preise")
    bw = Q.preisspalten("29,46", "11.4376")
    e = V.takt(ab, eingang(T0, beiwerte=bw))
    z = zeilen(pfad)[T0.isoformat()]
    check("H03 Preise: Arbeitspreis und Grundpreis gerundet wie FOXdynergie (29,46; 11,4376 -> 11,44), der Boersenpreis bleibt leer",
          bw == {"dynamic_price_ct_kwh": None, "fixed_price_ct_kwh": 29.46, "fixed_base_price_eur_month": 11.44}
          and z["fixed_price_ct_kwh"] == "f29.46" and z["fixed_base_price_eur_month"] == "f11.44" and z["dynamic_price_ct_kwh"] is None, str(z))
    check("H03 Preise: 29,4649 -> 29,465; unavailable, leer und nichts bleiben leer", Q.preisspalten(29.4649, None)["fixed_price_ct_kwh"] == 29.465
          and Q.preisspalten("unavailable", "")["fixed_price_ct_kwh"] is None and Q.preisspalten(None, None)["fixed_base_price_eur_month"] is None)
    try:
        V.takt(ab, eingang(T0, beiwerte={"solar_kwh": 1.0}))
        check("H03 ein Beiwert darf keine Spalte des Kerns ueberschreiben", False)
    except ValueError:
        check("H03 ein Beiwert darf keine Spalte des Kerns ueberschreiben", True)
    check("H03 die Quellen der Preise sind HAs Entitaeten, nicht FOXdynergie (sensor.probe_strom_arbeitspreis, input_number.probe_strom_grundpreis_fix)",
          Q.ARBEITSPREIS == "sensor.probe_strom_arbeitspreis" and Q.GRUNDPREIS == "input_number.probe_strom_grundpreis_fix")
    quelle_ablage = open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "verlauf_ablage.py"), encoding="utf-8").read()
    check("VL die Ablage ist eigene Quelle seit Stufe 2 und nennt ihre Herkunft (FOXcores history_store.py, Commit 6fb9aec)",
          "Eigene Quelle seit Stufe 2" in quelle_ablage[:900] and "foxcore/history_store.py" in quelle_ablage[:900]
          and "6fb9aec" in quelle_ablage[:900] and "nicht von Hand" not in quelle_ablage[:900] and "FoxdureTaktStore" not in quelle_ablage)
    check("VL die Ablage schreibt eine eigene Datei (foxhome_verlauf.db), nie FOXcores foxcore_history.db",
          A.DB_FILENAME == "foxhome_verlauf.db" and "foxcore_history.db" not in A.DB_FILENAME)




def teil_b():
    # ----------------------------------------------------------------------------------------------------------------------
    # Teil B: die Faelle der Gegenprobe
    # ----------------------------------------------------------------------------------------------------------------------
    with gzip.open(FAELLE, "rt", encoding="utf-8") as datei:
        daten = json.load(datei)
    faelle = daten["faelle"]
    check("VL Gegenprobe: die Faelle nennen FOXcores Commit und die Quelle", daten.get("foxcore") == "6fb9aec" and "verlauf_gegenprobe" in daten.get("quelle", ""))
    if SCHNELL:  # Mutationsprobe: der Reihe nach, Schluss beim ersten abweichenden Fall
        ergebnisse = []
        for f in faelle:
            ergebnisse.append(_fall(f))
            if ergebnisse[-1][3] is not None:
                break
    else:
        with ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
            ergebnisse = list(pool.map(_fall, faelle, chunksize=2))
    szenen = [e for e in ergebnisse if not e[0].startswith("zufall_")]
    zufall = [e for e in ergebnisse if e[0].startswith("zufall_")]
    for name, soll, ist, fehler in szenen:
        check(f"VL Gegenprobe {name}: {soll} Takte wie FOXcore (Zeile, Log, Ausnahme, alle drei Tabellen)", fehler is None and ist == soll > 0,
              fehler or "")
    falsch = [(n, f) for n, s, i, f in zufall if f is not None or i != s]
    check(f"VL Gegenprobe Zufall: {len(zufall)} Laeufe, {sum(s for _, s, _, _ in zufall)} Takte, jeder wie FOXcore", not falsch and len(zufall) >= 30,
          str(falsch[:2]))
    alle_m = [m for f in faelle for t in f["takte"] for m in t["erwartet"]["meldungen"]]
    arten = {m[1] for m in alle_m}
    check("VL Gegenprobe trifft jede Meldung von FOXcore (unplausibel, nur_anzeige, morgen, geraeumt) und Ausnahmen",
          {"unplausibel", "nur_anzeige", "morgen", "geraeumt"} <= arten and any(t["erwartet"]["fehler"] for f in faelle for t in f["takte"]), str(arten))



def teil_c():
    # ----------------------------------------------------------------------------------------------------------------------
    # Teil C: Nachrechnen gegen FOXcores Datei (Lesung aus HAs Recorder)
    # ----------------------------------------------------------------------------------------------------------------------
    if True:
        with gzip.open(LESUNG, "rt", encoding="utf-8") as datei:
            lesung = json.load(datei)
        roh = L.nachrechnen(lesung, ORDNER)
        mod = L.nachrechnen(lesung, ORDNER, modell=True)
        energie_sp = [s for s in L.VERGLEICH if not s.startswith("fixed_")]
        preis_abw = [a for a in mod["abweichungen"] if a["spalte"].startswith("fixed_")]
        check(f"VL Nachrechnen {mod['zeilen']} Zeilen (22.11. bis 02.12.2026): mit FOXevvcs Zusammenfassung (bis 30 s alt) und den drei "
              "abgebrochenen Takten FOXcores ist jede Energie- und Autospalte gleich", mod["zeilen"] >= 1000
              and not [a for a in mod["abweichungen"] if a["spalte"] in energie_sp] and len(mod["abbrueche"]) == 3,
              str([a for a in mod["abweichungen"] if a["spalte"] in energie_sp][:3]))
        takt_nach = {t["slot"]: t for t in mod["takte"]}
        check("VL Nachrechnen Preise: gleich, wo der Recorder die Quelle kennt; abweichend nur, wo sensor.probe_strom_arbeitspreis (seit 29.11.) bzw. "
              "der Grundpreis-Helfer (im Recorder ab 24.11.) noch keinen Zustand hatte",
              all(a["foxhome"] is None and not takt_nach[a["slot"]]["arbeit_da" if a["spalte"] == "fixed_price_ct_kwh" else "grund_da"]
                  for a in preis_abw) and any(t["arbeit_da"] for t in mod["takte"]), str(preis_abw[:2]))
        box = {(b["slot"]) for b in mod["box_alter"]}
        abbr = {(datetime.fromisoformat(a["slot_fehlt"]) + timedelta(minutes=15)).isoformat() for a in mod["abbrueche"]}
        ohne = [a for a in roh["abweichungen"] if not a["spalte"].startswith("fixed_")]

        def erklaert(a):
            if a["spalte"] in ("ev_charged_kwh", "ev_grid_kwh"):
                return any(roh["takte"][k]["spalt"]["box"] for k in (a["k"], a["k"] - 1))
            return a["slot"] in abbr
        check(f"VL Nachrechnen ohne Modell: {len(ohne)} Zellen weichen ab, jede an einem Takt mit Bewegung der Box in den 31 s davor oder "
              "direkt nach einem abgebrochenen Takt FOXcores", ohne and all(erklaert(a) for a in ohne) and len(box) >= 20,
              str([a for a in ohne if not erklaert(a)][:3]))
        fc_prog = {p[0]: p for p in lesung["foxcore"]["prognose"]}
        tage = [d for d in mod["prognose"] if d in fc_prog]
        ist_gleich = [d for d in tage if fc_prog[d][3] is not None and mod["prognose"][d]["actual_kwh"] == L.wert(fc_prog[d][3])]
        ist_soll = [d for d in tage if fc_prog[d][3] is not None and d > mod["takte"][mod["erster"]]["slot"][:10]]
        check(f"VL Nachrechnen Prognose je Tag: der Istwert ist an {len(ist_gleich)} von {len(ist_soll)} vollen Tagen bitgleich (Summe der "
              "nachgerechneten Viertelstunden)", ist_soll and set(ist_soll) <= set(ist_gleich), str(sorted(set(ist_soll) - set(ist_gleich))))
        morgen = [(d, fc_prog[d][1], mod["prognose"][d]["forecast_kwh"]) for d in tage if fc_prog[d][1] is not None]
        nah = [m for m in morgen if m[2] is not None and abs(float(m[2][1:]) - m[1]) < 0.5]
        check(f"VL Nachrechnen Morgenprognose: {len(morgen)} Tage, je um 06:15 festgehalten; der Recorder kennt nur die Anzeige mit Totband "
              "(#276, 0,5 kWh), und jede liegt darin", morgen and len(nah) == len(morgen)
              and all(mod["prognose"][d]["forecast_at_utc"] == fc_prog[d][2] for d, _, _ in morgen), str([m for m in morgen if m not in nah][:3]))



def main() -> int:
    global ORDNER
    ORDNER = tempfile.mkdtemp(prefix="test_verlauf_")
    try:
        teil_a()
        if not _pfad.OEFFENTLICH:  # Gegenprobe und Nachrechnen mit echten Zustaenden bleiben privat (Stufe 6c)
            teil_b()
            if not SCHNELL:
                teil_c()
    finally:
        shutil.rmtree(ORDNER, ignore_errors=True)
    print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
