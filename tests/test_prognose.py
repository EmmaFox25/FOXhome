"""Pruefungen fuer FOXsun (Baustein 6b, FOXcores Solarprognose nach FOXhome: kern/prognose.py aus ha_forecast.py erzeugt,
kern/prognose_anzeige.py mit den Sensoren und dem Lernfaktor). Ohne HA, ohne FOXcore, ohne Netz.

Teil A: Regeln und Bauform einzeln, von Hand gerechnet, mit FOXcores Aufgabennummern (#241 Abruf und Stundenstempel, #276 Totband,
#296 Plan nur Anzeige, #237 Einstellung an der Spitze) und Muster26s Regeln (H13 der Lernfaktor nur angezeigt; der Standort auf 0,01 Grad,
entschieden 02.12.2026). Die Antworten von Open-Meteo sind von Hand gebaut, mit erfundenem Standort.

Teil B: die Faelle der Gegenprobe (werkzeuge/prognose_gegenprobe.py, 02.12.2026). Dort lief FOXcores eigener Code (ha_forecast.py,
sensor.py, history_store.py und FOXdures Aufruf des Lernfaktors, Commit 6fb9aec) neben FOXhome an derselben Welt. Gespeichert sind je
Schritt die Eingaben (Antworten je Flaeche, Messungen der Plan-Runde) und FOXcores Antwort als Pruefsumme; FOXhome muss Schritt fuer
Schritt dasselbe liefern. So bleibt die Pruefung gueltig, wenn FOXcore abgeschaltet ist. Die Faelle laufen parallel.

Teil C: das Nachrechnen gegen die Anlage (werkzeuge/prognose_nachrechnen.py; Lesung 22.11. bis 02.12.2026 aus HAs Recorder, FOXcores
Prognose je Tag seit 21.08., FOXcores Einstellungen ohne Standort): Einstellung, Tagessensoren mit Totband, Plan, Lernfaktor, Morgenprognose.
Die Lesung bleibt; das Werkzeug ist seit Stufe 2e der Gliederung in Rente (zuletzt im Commit 3e04fe3), ebenso prognose_recorder.py.

Namen beginnen mit "PG" (Prognose) oder mit der Kennung einer Regel aus docs/regelwerk.md.
Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_prognose.py
Umgebung FOXHOME_PROGNOSE_SCHNELL=1: ohne Teil C und ohne Parallelbetrieb (fuer werkzeuge/prognose_mutationen.py).
"""

from __future__ import annotations

import ast
import gzip
import json
import logging
import os
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402
import _prognose_lauf as L  # noqa: E402

K, KA = L.K, L.KA
logging.disable(logging.CRITICAL)  # FOXcores Meldungen (Abruffehler, Lernfaktor) sind hier gewollt; sie gehoeren nicht in die Ausgabe
UTC = timezone.utc
BERLIN = ZoneInfo("Europe/Berlin")
SCHNELL = os.environ.get("FOXHOME_PROGNOSE_SCHNELL") == "1"
FAELLE = os.path.join(HIER, "prognose_faelle", "gegenprobe_2026-12-02.json.gz")
LESUNG = os.path.join(HIER, "prognose_faelle", "recorder_2026-12-02.json.gz")
STICHPROBE = os.path.join(HIER, "prognose_faelle", "stichprobe_2026-12-02.json")
ZAHL = 0
FEHLER = []
ORDNER = ""


def check(name: str, bedingung, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


def versuch(fn, *args, **kw):
    """Ruft fn; eine Ausnahme ist dann die Antwort (eine Pruefung soll fallen, nicht die Suite abstuerzen)."""
    try:
        return fn(*args, **kw)
    except Exception as fehler:  # noqa: BLE001
        return fehler


def nimm(x, *pfad):
    """Sicherer Zugriff: x[a][b]... oder None (auch auf einer Ausnahme)."""
    for p in pfad:
        try:
            x = x[p]
        except Exception:  # noqa: BLE001
            return None
    return x


LAT, LON = 12.345678, 56.789012  # erfundener Standort (Arabisches Meer); riegel: erlaubt (erfundener Standort im Arabischen Meer)


def eintrag(flaechen=None, **so):
    sf = {"latitude": LAT, "longitude": LON, "timezone": "Europe/Berlin", "performance_factor": 1.0, "source": "open_meteo",
          "surfaces": flaechen if flaechen is not None else [{"id": "e", "name": "Eine", "installed_kwp": 1.0, "tilt": 35.0, "azimuth": 0.0}]}
    sf.update(so)
    return L.Eintrag({"solar_forecast": sf})


def antwort_tage(kwh, tag0="2026-12-02", stunde="13:00", tz="Europe/Berlin", diffus=None):
    """Vier Tage Stundenwerte in Ortszeit, null bis auf eine Stunde je Tag mit kwh x 1000 W/m2 (1 kWp, Faktor 1,0 -> genau kwh)."""
    zeiten = L._ortszeiten(ZoneInfo(tz), date.fromisoformat(tag0), False)
    gti = []
    for z in zeiten:
        d, hh = z.split("T")
        off = (date.fromisoformat(d) - date.fromisoformat(tag0)).days
        gti.append(round(kwh[off] * 1000.0, 1) if hh == stunde and off < len(kwh) else 0.0)
    a = {"timezone": tz, "utc_offset_seconds": 3600, "hourly_units": {"time": "iso8601"}, "hourly": {"time": zeiten, "global_tilted_irradiance": gti}}
    if diffus is not None:
        a["hourly"]["diffuse_radiation"] = [diffus] * len(zeiten)
    return a


def tag_am(daten, i):
    return nimm(daten, "solar_forecast", "forecast", "days", i) or {}


T1 = datetime(2026, 12, 2, 8, 0, 5, tzinfo=BERLIN)


def teil_a():
    # ----------------------------------------------------------------------------------------------------------------------
    # Bauform: seit Stufe 2 der Gliederung (09.12.2026) eigene Quelle (werkzeuge/prognose_port.py ist in Rente)
    # ----------------------------------------------------------------------------------------------------------------------
    quelle = open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "kern", "prognose.py"), encoding="utf-8").read()
    check("PG der Kern ist eigene Quelle seit Stufe 2 und nennt seine Herkunft (FOXcores ha_forecast.py, Commit 6fb9aec)",
          "Eigene Quelle seit Stufe 2" in quelle[:900] and "foxcore/ha_forecast.py" in quelle[:900] and "6fb9aec" in quelle[:900]
          and "nicht von Hand" not in quelle[:900])
    baum = ast.parse(quelle)
    uhr = [n.lineno for n in ast.walk(baum) if isinstance(n, ast.Attribute) and n.attr in ("now", "monotonic", "utcnow", "_response_cache")]
    asyn = [n.lineno for n in ast.walk(baum) if isinstance(n, (ast.AsyncFunctionDef, ast.Await, ast.AsyncWith, ast.AsyncFor))]
    check("PG im Kern kein Abruf: kein async, kein await, kein Cache, keine eigene Uhr (Abruf, Entdopplung, Mindestalter, Cache stehen draussen; "
          "die Zeit kommt herein)", not uhr and not asyn, str((uhr, asyn)))
    check("PG die Konstanten wie FOXcore: Totband 0,5 kWh, Mindestalter 1800 s, Lernfenster 14 Tage mit mindestens 7, Rahmen 0,70-1,30, "
          "Plan-Schwelle 300 s, Takte 900/3600 s",
          K.FORECAST_DISPLAY_DEADBAND_KWH == 0.5 and K.OPEN_METEO_MIN_FETCH_INTERVAL == 1800.0 and K.LERN_FENSTER_TAGE == 14
          and K.LERN_MINDESTTAGE == 7 and (K.LERN_UNTERGRENZE, K.LERN_OBERGRENZE) == (0.70, 1.30) and K.PLAN_VERGLEICH_MAX_VERSATZ_S == 300.0
          and (KA.PROGNOSE_TAKT_S, KA.PLAN_TAKT_S) == (900, 3600))

    # ----------------------------------------------------------------------------------------------------------------------
    # Einstellung (_forecast_config) und Standort auf 0,01 Grad
    # ----------------------------------------------------------------------------------------------------------------------
    opt = {"solar_forecast": {"latitude": "12,345678", "longitude": LON, "performance_preset": "good", "surfaces": [
        {"installed_wp": 1500, "tilt": 90, "azimuth": 0}, {"id": "x", "installed_kwp": "0,7", "tilt": None, "azimuth": None},
        {"installed_wp": 0}, {"installed_kwp": -1}, "kein dict", {"installed_wp": "abc"}]}}
    cfg = versuch(K._forecast_config, L.Eintrag(opt))
    fl = nimm(cfg, "surfaces") or []
    check("PG Einstellung: Wp wird kWp, Flaechen ohne Leistung fallen weg, Kennung und Name nach Position, Neigung 35 und Azimut 0 vorbelegt",
          len(fl) == 2 and fl[0]["id"] == "surface_1" and fl[0]["name"] == "PV 1" and fl[0]["installed_kwp"] == 1.5 and fl[0]["installed_wp"] == 1500
          and fl[1]["id"] == "x" and fl[1]["installed_kwp"] == 0.7 and fl[1]["installed_wp"] == 700 and fl[1]["tilt"] == 35.0 and fl[1]["azimuth"] == 0.0,
          str(fl))
    check("PG Einstellung: Preset good = 0,88, Quelle open_meteo, an, Zone Europe/Berlin, eingerichtet",
          nimm(cfg, "performance_factor") == 0.88 and nimm(cfg, "source") == "open_meteo" and nimm(cfg, "enabled") is True
          and nimm(cfg, "timezone") == "Europe/Berlin" and nimm(cfg, "configured") is True)
    check("PG Standort auf 0,01 Grad (Muster26 02.12.2026, Plan Baustein 6 Frage 2): 12,345678 -> 12,35 und 56,789012 -> 56,79",
          nimm(cfg, "latitude") == 12.35 and nimm(cfg, "longitude") == 56.79, str((nimm(cfg, "latitude"), nimm(cfg, "longitude"))))
    url = versuch(K._open_meteo_url, cfg, fl[0]) if fl else None
    check("PG die Adresse traegt nur den gerundeten Standort, die zwei Groessen, vier Tage, Neigung und Azimut (#241)",
          url == K.OPEN_METEO_URL + "?latitude=12.35&longitude=56.79&hourly=global_tilted_irradiance%2Cdiffuse_radiation&timezone=Europe%2FBerlin"
          "&forecast_days=4&tilt=90.0&azimuth=0.0", str(url)[:40])
    flach = versuch(K._open_meteo_url, cfg, {"tilt": 0.0, "azimuth": 0})
    check("PG Neigung 0 bleibt 0 (nicht 35)", isinstance(flach, str) and "tilt=0.0" in flach)
    faktoren = [nimm(versuch(K._forecast_config, L.Eintrag({"solar_forecast": {"performance_preset": p, **f}})), "performance_factor")
                for p, f in (("conservative", {}), ("standard", {}), ("unbekannt", {}), ("good", {"performance_factor": 0.0}),
                             ("good", {"performance_factor": "0,9"}))]
    check("PG Faktor: conservative 0,75, standard 0,82, unbekannt 0,82, ein gesetztes 0,0 bleibt 0,0, Text 0,9", faktoren == [0.75, 0.82, 0.82, 0.0, 0.9],
          str(faktoren))
    nicht = [nimm(versuch(K._forecast_config, e), "configured") for e in (eintrag(latitude=None), eintrag([]), eintrag(enabled=False))]
    check("PG nicht eingerichtet ohne Standort, ohne Flaechen und abgeschaltet", nicht == [False, False, False], str(nicht))

    # ----------------------------------------------------------------------------------------------------------------------
    # Schattenfenster und Einstrahlung (#241)
    # ----------------------------------------------------------------------------------------------------------------------
    sf = [K._shade_factor(h, 8.0, 16.0) for h in (7, 8, 9, 14, 15, 16)]
    check("PG Schattenfenster 8-16: vorher 0, erste Stunde 0,5, drin 1, letzte Stunde 0,5, ab 16 Uhr 0", sf == [0.0, 0.5, 1.0, 1.0, 0.5, 0.0], str(sf))
    check("PG Schattenfenster: ohne Fenster 1; halbe Stunde 8,5: 8 Uhr 0, 9 Uhr 0,5, 10 Uhr 1",
          K._shade_factor(3, None, None) == 1.0 and [K._shade_factor(h, 8.5, None) for h in (8, 9, 10)] == [0.0, 0.5, 1.0])
    check("PG Einstrahlung im Schatten: nur der direkte Teil wird gedaempft (400 W/m2, diffus 100, Wand 0,5 -> 50 + 0,5 x 350 = 225)",
          K._window_irradiance(400.0, 100.0, 0.5, 0.5) == 225.0 and K._window_irradiance(400.0, None, 0.5, 0.5) == 400.0
          and K._window_irradiance(400.0, None, 0.5, 0.0) == 0.0 and K._window_irradiance(400.0, 100.0, 0.5, 1.0) == 400.0)

    # ----------------------------------------------------------------------------------------------------------------------
    # Stundenstempel (#241, 10.09.2026): der Wert gehoert zur Stunde VOR seinem Stempel; der erste Eintrag faellt weg
    # ----------------------------------------------------------------------------------------------------------------------
    roh = {"hourly": {"time": ["2026-12-02T00:00", "2026-12-02T01:00", "2026-12-02T02:00"], "global_tilted_irradiance": [999, 200, 400]}}
    s1 = versuch(K._summarize_open_meteo, roh, "u", {"performance_factor": 1.0}, {"installed_kwp": 1.0, "tilt": 35.0})
    check("PG Stundenstempel: 999 W/m2 um 00:00 gehoert zum Vortag und faellt weg, 00-Uhr-Stunde 0,2 kWh, 01-Uhr-Stunde 0,4 kWh, Tag 0,6",
          [h["hour"] for h in nimm(s1, "hours") or []] == [0, 1] and [h["energy_kwh"] for h in s1["hours"]] == [0.2, 0.4]
          and nimm(s1, "days", 0, "energy_kwh") == 0.6 and nimm(s1, "days", 0, "peak_power_w") == 400, str(s1)[:200])
    a = {"surface": {"id": "a"}, "hours": [{"time": "2026-12-02T00:00", "date": "2026-12-02", "hour": 0, "energy_kwh": 0.3, "power_w": 300},
                                           {"time": "2026-12-02T01:00", "date": "2026-12-02", "hour": 1, "energy_kwh": 0.1, "power_w": 100}],
         "days": [{"date": "2026-12-02", "energy_kwh": 0.4}]}
    b = {"surface": {"id": "b"}, "hours": [{"time": "2026-12-02T00:00", "date": "2026-12-02", "hour": 0, "energy_kwh": 0.1, "power_w": 100},
                                           {"time": "2026-12-02T01:00", "date": "2026-12-02", "hour": 1, "energy_kwh": 0.3, "power_w": 300}],
         "days": [{"date": "2026-12-02", "energy_kwh": 0.4}]}
    m = versuch(K._merge_surface_forecasts, [a, b], {"timezone": "Europe/Berlin"}, "jetzt")
    check("PG Zusammenfuehren: die Spitze kommt aus der gemeinsamen Stundenkurve (400 W), nicht aus der Summe der Einzelspitzen (600 W)",
          nimm(m, "days", 0, "peak_power_w") == 400 and nimm(m, "days", 0, "energy_kwh") == 0.8 and nimm(m, "today", "date") == "2026-12-02"
          and nimm(m, "tomorrow") is None and nimm(m, "surface_count") == 2 and nimm(m, "total_kwh") == 0.8, str(m)[:200])
    check("PG Zusammenfuehren: je Tag die Flaechen mit Stunde und kWh (Karte), in der Reihenfolge der Einstellung",
          [s["id"] for s in nimm(m, "days", 0, "surfaces") or []] == ["a", "b"]
          and nimm(m, "days", 0, "surfaces", 0, "hours") == [{"hour": 0, "energy_kwh": 0.3}, {"hour": 1, "energy_kwh": 0.1}])

    # ----------------------------------------------------------------------------------------------------------------------
    # Totband #276 (nur die Anzeige; last_forecast bleibt frisch)
    # ----------------------------------------------------------------------------------------------------------------------
    adopt = K.should_adopt_forecast_day
    check("PG Totband-Regel: nichts gehalten -> uebernehmen; gleicher Tag 0,4 -> halten; genau 0,5 -> uebernehmen; anderer Tag -> uebernehmen; "
          "unbrauchbare Zahl -> uebernehmen; 0,2 -> 0,7 haelt (0,49999999999999994 in Gleitkomma)",
          adopt(None, {"date": "d", "energy_kwh": 1}) and not adopt({"date": "d", "energy_kwh": 1.0}, {"date": "d", "energy_kwh": 1.4})
          and adopt({"date": "d", "energy_kwh": 1.0}, {"date": "d", "energy_kwh": 1.5}) and adopt({"date": "d", "energy_kwh": 1.0}, {"date": "e", "energy_kwh": 1.0})
          and adopt({"date": "d", "energy_kwh": None}, {"date": "d", "energy_kwh": 1.0}) and not adopt({"date": "d", "energy_kwh": 0.2}, {"date": "d", "energy_kwh": 0.7})
          and not adopt({"date": "d"}, None))
    inst = K.HomeAssistantSolarForecast(L.Anbindung("Europe/Berlin"), eintrag())
    d1 = versuch(inst.takt, [antwort_tage([2.5, 1.0, 4.0, 0.0])], T1)
    d2 = versuch(inst.takt, [antwort_tage([2.8, 1.6, 4.0, 0.3])], T1 + timedelta(minutes=30))
    check("PG Totband: 2,5 -> 2,8 bleibt 2,5 (gehalten, Stand der Uebernahme 08:00), morgen 1,0 -> 1,6 wird 1,6 (Stand 08:30)",
          tag_am(d2, 0).get("energy_kwh") == 2.5 and tag_am(d2, 0).get("display_adopted_at") == T1.isoformat()
          and tag_am(d2, 1).get("energy_kwh") == 1.6 and tag_am(d2, 1).get("display_adopted_at") == (T1 + timedelta(minutes=30)).isoformat(),
          str((tag_am(d2, 0).get("energy_kwh"), tag_am(d2, 1).get("energy_kwh"))))
    check("PG Totband: last_forecast (Geraete, Verlauf, Meldungen) traegt die frische Kurve 2,8 ohne Uebernahme-Stempel; die Summe der Anzeige "
          "ist die der gezeigten Tage",
          nimm(inst.last_forecast, "today", "energy_kwh") == 2.8 and "display_adopted_at" not in (inst.last_forecast.get("today") or {})
          and nimm(d2, "solar_forecast", "forecast", "total_kwh") == round(2.5 + 1.6 + 4.0 + 0.0, 3), str(nimm(d2, "solar_forecast", "forecast", "total_kwh")))
    check("PG Totband: der ganze Tag wird gehalten, auch seine Stunden (keine Summe, die nicht zu ihren Balken passt)",
          [h["energy_kwh"] for h in tag_am(d2, 0).get("hours") or [] if h["energy_kwh"]] == [2.5])
    # Tageswechsel: der gehaltene Tag ruckt von morgen nach heute
    d3 = versuch(inst.takt, [antwort_tage([1.7, 4.2, 0.1, 9.0], tag0="2026-12-03")], datetime(2026, 12, 3, 0, 5, tzinfo=BERLIN))
    check("PG Tageswechsel: heute (03.12.) zeigt den gehaltenen Tag von gestern Abend (1,6 Stand 08:30), weil 1,7 im Totband liegt",
          tag_am(d3, 0).get("date") == "2026-12-03" and tag_am(d3, 0).get("energy_kwh") == 1.6
          and tag_am(d3, 0).get("display_adopted_at") == (T1 + timedelta(minutes=30)).isoformat(), str(tag_am(d3, 0).get("energy_kwh")))
    check("PG Tageswechsel: der vergangene Tag (02.12.) faellt aus dem Halte-Speicher", "2026-12-02" not in inst._display_days)

    # ----------------------------------------------------------------------------------------------------------------------
    # Fehler von Open-Meteo: die letzten echten Zahlen bleiben, ok geht auf False
    # ----------------------------------------------------------------------------------------------------------------------
    neu = K.HomeAssistantSolarForecast(L.Anbindung("Europe/Berlin"), eintrag())
    f1 = versuch(neu.takt, [RuntimeError("Open-Meteo HTTP 503: ueberlastet")], T1)
    fc = nimm(f1, "solar_forecast", "forecast") or {}
    check("PG Fehler im ersten Takt: ok False, stale False, api_error mit FOXcores Wortlaut, Quelle open-meteo, Zone, sonst leer; "
          "last_forecast bleibt leer",
          fc.get("ok") is False and fc.get("stale") is False and fc.get("api_error") == "Open-Meteo HTTP 503: ueberlastet"
          and fc.get("source") == "open-meteo" and fc.get("timezone") == "Europe/Berlin" and neu.last_forecast == {}
          and nimm(f1, "solar_forecast", "config", "api_error") == "Open-Meteo HTTP 503: ueberlastet", str(fc)[:200])
    versuch(neu.takt, [antwort_tage([3.0, 1.0, 1.0, 1.0])], T1 + timedelta(minutes=15))
    versuch(neu.takt, [antwort_tage([3.3, 1.0, 1.0, 1.0])], T1 + timedelta(minutes=45))
    f2 = versuch(neu.takt, [RuntimeError("Open-Meteo nicht erreichbar: ")], T1 + timedelta(minutes=75))
    fc2 = nimm(f2, "solar_forecast", "forecast") or {}
    check("PG Fehler spaeter: die Sensoren zeigen die letzte FRISCHE Kurve (3,3, nicht die gehaltene 3,0) ohne Totband und ohne "
          "Uebernahme-Stempel, stale True; last_forecast bleibt die letzte echte",
          fc2.get("ok") is False and fc2.get("stale") is True and nimm(fc2, "today", "energy_kwh") == 3.3
          and "display_adopted_at" not in (fc2.get("today") or {}) and nimm(neu.last_forecast, "today", "energy_kwh") == 3.3
          and KA.wert("solar_forecast_today", f2) == 3.3, str(nimm(fc2, "today", "energy_kwh")))
    f3 = versuch(neu.takt, [antwort_tage([3.4, 1.0, 1.0, 1.0])], T1 + timedelta(minutes=105))
    check("PG nach dem Fehler wieder das Totband: 3,4 gegen gehaltene 3,0 -> 3,4 (0,4 waere gehalten worden, 0,4 + Fehler nicht)",
          tag_am(f3, 0).get("energy_kwh") == 3.0 and nimm(f3, "solar_forecast", "forecast", "ok") is True, str(tag_am(f3, 0).get("energy_kwh")))
    leer = versuch(neu.takt, [{"hourly": {"time": [], "global_tilted_irradiance": []}}], T1 + timedelta(minutes=135))
    check("PG leere Antwort (ok False, aber kein Fehler): last_forecast und Halte-Speicher bleiben, die Anzeige ist leer",
          nimm(leer, "solar_forecast", "forecast", "ok") is False and nimm(neu.last_forecast, "today", "energy_kwh") == 3.4
          and KA.wert("solar_forecast_today", leer) is None and "2026-12-02" in neu._display_days)

    # Antworten je Flaeche
    zwei = eintrag([{"id": "a", "installed_kwp": 1.0, "tilt": 90.0, "azimuth": 0.0}, {"id": "b", "installed_kwp": 1.0, "tilt": 35.0, "azimuth": 0.0},
                    {"id": "c", "installed_kwp": 1.0, "tilt": 90.0, "azimuth": 0.0}])
    i2 = K.HomeAssistantSolarForecast(L.Anbindung("Europe/Berlin"), zwei)
    e1, e2 = RuntimeError("erster"), RuntimeError("zweiter")
    g = versuch(i2.takt, [antwort_tage([1, 1, 1, 1]), e1, e2], T1)
    g2 = versuch(i2.takt, [antwort_tage([1, 1, 1, 1]), [1, 2], antwort_tage([1, 1, 1, 1])], T1)
    g3 = versuch(i2.takt, [antwort_tage([1, 1, 1, 1])], T1)
    check("PG Antworten je Flaeche: der erste Fehler in der Reihenfolge der Flaechen zaehlt; keine Struktur -> FOXcores Wortlaut; falsche Zahl -> Fehler",
          nimm(g, "solar_forecast", "forecast", "api_error") == "erster"
          and nimm(g2, "solar_forecast", "forecast", "api_error") == "Open-Meteo lieferte keine JSON-Struktur"
          and "3 Flaechen" in str(nimm(g3, "solar_forecast", "forecast", "api_error")))
    ab = versuch(K.abrufe, K._forecast_config(zwei))
    ok3 = versuch(i2.takt, [antwort_tage([1, 1, 1, 1])] * 3, T1)
    check("PG abrufe(): je Flaeche die Adresse, in der Reihenfolge, in der takt sie stempelt; gleiche Neigung und Azimut -> gleiche Adresse",
          isinstance(ab, list) and [u for _, u in ab] == [r["url"] for r in nimm(ok3, "solar_forecast", "forecast", "surfaces") or []]
          and ab[0][1] == ab[2][1] != ab[1][1])
    check("PG die Zeit des Takts braucht eine Zone", isinstance(versuch(K._jetzt_in, datetime(2026, 12, 2, 8, 0), BERLIN), ValueError))

    # ----------------------------------------------------------------------------------------------------------------------
    # Plan #296: reine Anzeige
    # ----------------------------------------------------------------------------------------------------------------------
    popt = eintrag()
    popt.options["solar_forecast_plan"] = {"enabled": True, "surfaces": [{"id": "p", "installed_kwp": 2.0, "tilt": 35.0, "azimuth": 0.0}]}
    plan = K.HomeAssistantSolarForecast(L.Anbindung("Europe/Berlin"), popt, plan=True, lernfaktor_lesen=lambda: {"korrektur": 0.5, "tage": 9,
                                                                                                                  "im_rahmen": False, "wirkt": False},
                                        takt_s=3600)
    echt = K.HomeAssistantSolarForecast(L.Anbindung("Europe/Berlin"), popt)
    runde = K.PlanRunde(plan_antworten=[antwort_tage([2.0, 1.0, 0.5, 0.0])], plan_jetzt=T1, heute_antworten=[antwort_tage([1.0, 0.5, 0.0, 0.0])],
                        heute_jetzt=T1 + timedelta(seconds=0.04), plan_alter_s=0.3, heute_alter_s=300.3, abrufe=2, dauer_s=0.04)
    pd = versuch(plan.plan_takt, runde)
    sm = nimm(pd, "solar_forecast_plan", "summary") or {}
    check("H13/#296 Plan: 2 kWp gegen 1 kWp -> heute Plan 4,0, Heute-Spalte 1,0, Differenz 3,0 (300 %), Summen ohne den Tag mit 0 kWh Ist "
          "(kein Prozentwert)",
          nimm(sm, "tage", 0, "plan_kwh") == 4.0 and nimm(sm, "tage", 0, "ist_kwh") == 1.0 and nimm(sm, "tage", 0, "differenz_kwh") == 3.0
          and nimm(sm, "tage", 0, "differenz_prozent") == 300.0 and nimm(sm, "tage", 2, "differenz_prozent") is None
          and sm.get("plan_kwh_summe") == 7.0 and sm.get("ist_kwh_summe") == 1.5, str({k: sm.get(k) for k in ("plan_kwh_summe", "ist_kwh_summe")}))
    check("PG Plan: Antwortabstand 300,0 s ist noch vergleichbar (<=), der Tick-Versatz -0,0 wird 0,0",
          sm.get("antwort_versatz_s") == 300.0 and sm.get("vergleichbar") is True and sm.get("versatz_s") == 0.0
          and repr(sm.get("versatz_s")) == "0.0", str((sm.get("antwort_versatz_s"), sm.get("versatz_s"))))
    pd2 = versuch(plan.plan_takt, K.PlanRunde(plan_antworten=[antwort_tage([2.0, 1.0, 0.5, 0.0])], plan_jetzt=T1,
                                              heute_antworten=[antwort_tage([1.0, 0.5, 0.0, 0.0])], heute_jetzt=T1, plan_alter_s=0.0,
                                              heute_alter_s=300.1, abrufe=2, dauer_s=0.0))
    check("PG Plan: 300,1 s ist nicht mehr vergleichbar", nimm(pd2, "solar_forecast_plan", "summary", "vergleichbar") is False)
    rr = versuch(K._plan_runde, plan, K.plan_forecast_config(popt), K._forecast_config(popt),
                 K.PlanRunde(plan_antworten=[antwort_tage([2.0, 1.0, 0.5, 0.0])], plan_jetzt=T1, heute_antworten=[antwort_tage([1.0, 0.5, 0.0, 0.0])],
                             heute_jetzt=T1, plan_alter_s=0.34, heute_alter_s=1.26, abrufe=2, dauer_s=0.0437))
    check("PG Plan-Runde wie FOXcores _async_plan_runde: Alter und Dauer auf 0,1 s gerundet (0,34 -> 0,3; 1,26 -> 1,3; 0,0437 -> 0,0), "
          "Abrufe durchgereicht, ohne Grund fuer die Heute-Spalte",
          nimm(rr, "plan_alter_s") == 0.3 and nimm(rr, "heute_alter_s") == 1.3 and repr(nimm(rr, "dauer_s")) == "0.0" and nimm(rr, "abrufe") == 2
          and nimm(rr, "heute_grund") == "" and nimm(rr, "plan", "days", 0, "energy_kwh") == 4.0, str({k: nimm(rr, k) for k in ("plan_alter_s", "dauer_s")}))
    lfb = sm.get("lernfaktor") or {}
    check("H13 der Lernfaktor steht getrennt: plan_kwh bleibt 4,0, der Posten mit Lernfaktor 2,0, in_planzahl_gerechnet False, wirkt False",
          nimm(sm, "tage", 0, "plan_kwh") == 4.0 and nimm(lfb, "plan_kwh_mit_lernfaktor", "2026-12-02") == 2.0
          and lfb.get("in_planzahl_gerechnet") is False and lfb.get("wirkt") is False and sm.get("totband_kwh") == 0.0)
    check("R1 #296 die Plan-Instanz schreibt last_forecast nie", plan.last_forecast == {})
    bloecke = K.plan_bloecke_mit_kurve(pd)
    check("R2 #296 jeder Block mit Stundenkurve im Plan traegt nur_anzeige und plan (auch Tage, Flaechen, plan_stunden und die Heute-Spalte)",
          len(bloecke) >= 10 and all(b.get("nur_anzeige") is True and b.get("plan") is True for _, b in bloecke), str(len(bloecke)))
    check("R1 #296 takt auf der Plan-Instanz und plan_takt auf der echten werfen (FOXcores Wortlaut)",
          "PLAN-Instanz" in str(versuch(plan.takt, [], T1)) and "ECHTEN Prognose-Instanz" in str(versuch(echt.plan_takt, runde)))
    check("R3 #296 der Plan liegt unter solar_forecast_plan; die Prognose-Sensoren graben fest unter solar_forecast",
          isinstance(pd, dict) and list(pd) == ["solar_forecast_plan"] and KA.wert("solar_forecast_today", pd) is None)
    r4 = [s.key for s in KA.SENSOREN if s.koordinator == KA.PLAN and s.geraeteklasse == "energy"]
    check("R4 #296 kein Plan-Sensor ist als Energie waehlbar (keine Geraeteklasse energy)", r4 == [], str(r4))
    aus = versuch(plan.plan_takt, K.PlanRunde(plan_antworten=[RuntimeError("Open-Meteo HTTP 500: x")], plan_jetzt=T1))
    sa = nimm(aus, "solar_forecast_plan", "summary") or {}
    check("PG Plan aus bei einem Fehler der Plan-Flaechen: Grund mit FOXcores doppeltem Vorspann, api_error, None statt 0",
          sa.get("plan_aktiv") is False and sa.get("grund") == "Open-Meteo nicht erreichbar: Open-Meteo HTTP 500: x"
          and nimm(aus, "solar_forecast_plan", "config", "api_error") == "Open-Meteo HTTP 500: x" and sa.get("plan_kwh_summe") is None
          and sa.get("antwort_versatz_s") is None and KA.wert("solar_forecast_plan_status", aus) == "Aus", str(sa.get("grund")))
    ohne_heute = versuch(plan.plan_takt, K.PlanRunde(plan_antworten=[antwort_tage([2.0, 1.0, 0.5, 0.0])], plan_jetzt=T1,
                                                     heute_antworten=[RuntimeError("weg")], heute_jetzt=T1, plan_alter_s=1.0, heute_alter_s=1.0))
    so = nimm(ohne_heute, "solar_forecast_plan", "summary") or {}
    check("PG Plan ohne Heute-Spalte: Grund genannt, keine Differenz, kein Antwortabstand, nicht vergleichbar",
          so.get("ist_grund", "").endswith("nichts: weg") and so.get("differenz_kwh_summe") is None and so.get("antwort_versatz_s") is None
          and so.get("ist_antwort_alter_s") is None and so.get("vergleichbar") is False and nimm(so, "tage", 0, "ist_kwh") is None)

    # ----------------------------------------------------------------------------------------------------------------------
    # Lernfaktor (nur Anzeige, H13)
    # ----------------------------------------------------------------------------------------------------------------------
    now = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
    zeilen = [{"date": (now.date() - timedelta(days=i)).isoformat(), "forecast_kwh": 5.0, "actual_kwh": 5.5} for i in range(1, 8)]
    lk = K.lerne_leistungskorrektur(zeilen, None, now)
    check("H13 Lernfaktor: 7 Tage mit 5,0 Prognose und 5,5 Ertrag -> 1,1 (im Rahmen), Summen 35,0 und 38,5, wirkt nie",
          lk["korrektur"] == 1.1 and lk["tage"] == 7 and lk["prognose_kwh"] == 35.0 and lk["wirklich_kwh"] == 38.5 and lk["im_rahmen"] is True
          and lk["wirkt"] is False and lk["vorschlag_faktor"] is None, str(lk))
    check("H13 Lernfaktor: mit 6 Tagen keine Korrektur", K.lerne_leistungskorrektur(zeilen[:6], None, now)["korrektur"] is None)
    stich = datetime(2026, 11, 28, 23, 30, tzinfo=UTC)  # in Berlin schon der 29.11.: der 29.11. zaehlt nicht mehr
    check("H13 Stichtag zaehlt tageweise in Ortszeit: 28.11. 23:30 UTC ist der 29.11. in Berlin, gezaehlt werden nur 30.11. und 01.12. "
          "(in UTC waeren es 3)", K.lerne_leistungskorrektur(zeilen, stich, now)["tage"] == 2, str(K.lerne_leistungskorrektur(zeilen, stich, now)["tage"]))
    weit = [{"date": z["date"], "forecast_kwh": 5.0, "actual_kwh": 2.0} for z in zeilen]
    check("H13 Lernfaktor 0,4 liegt ausserhalb des Rahmens 0,70-1,30 (gemeldet, nicht angewandt)", K.lerne_leistungskorrektur(weit, None, now)["im_rahmen"] is False)
    check("H13 Stichtag: der eigene Stempel; unlesbar -> Ersatz; ohne Versatz -> UTC",
          K.prognose_stichtag({"solar_forecast_geaendert_at": "kaputt"}, now) == now
          and K.prognose_stichtag({"solar_forecast_geaendert_at": "2026-11-01T10:00:00"}, None) == datetime(2026, 11, 1, 10, tzinfo=UTC))

    class Kaputt:
        def query_forecast_days(self, *a):
            raise OSError("Datei weg")
    check("H13 der Aufruf aus FOXdure: ein Fehler gibt die leere Antwort (die Anzeige reisst den Takt nicht)",
          KA.solar_lernfaktor(Kaputt(), L.Eintrag({}), now) == {"korrektur": None, "tage": 0, "wirkt": False})
    ab_l = L.tage_ablage(ORDNER, "teil_a", [[z["date"], 5.0, "x", 5.5, "y"] for z in zeilen])
    check("H13 der Aufruf aus FOXdure liest die Prognose je Tag aus FOXhomes Ablage des Verlaufs (Baustein 6a) wie FOXdure aus FOXcores",
          nimm(versuch(KA.solar_lernfaktor, ab_l, L.Eintrag({}), now), "korrektur") == 1.1)

    # ----------------------------------------------------------------------------------------------------------------------
    # Sensoren (sensor.py)
    # ----------------------------------------------------------------------------------------------------------------------
    daten = {"solar_forecast": {"config": {"surfaces": []}, "forecast": {"today": {"date": "2026-12-02", "energy_kwh": 7.2349, "peak_power_w": 1672}}}}
    check("PG Sensoren: heute auf 2 Stellen, hoechste Stunde auf 1 Stelle, Attribute = der Tag bzw. die Einstellung, morgen ohne Tag None/None",
          KA.wert("solar_forecast_today", daten) == 7.23 and KA.wert("solar_forecast_peak_today", daten) == 1672.0
          and KA.attribute("solar_forecast_today", daten) == daten["solar_forecast"]["forecast"]["today"]
          and KA.attribute("solar_forecast_peak_today", daten) == {"surfaces": []} and KA.wert("solar_forecast_tomorrow", daten) is None
          and KA.attribute("solar_forecast_tomorrow", daten) is None)
    check("PG Sensoren: Plan-Status Aktiv, Aus oder ohne Daten None; Plan heute aus tage[0]",
          KA.wert("solar_forecast_plan_status", pd) == "Aktiv" and KA.wert("solar_forecast_plan_status", {}) is None
          and KA.wert("solar_forecast_plan_today", pd) == 4.0 and KA.wert("solar_forecast_plan_delta_today", pd) == 3.0
          and KA.wert("solar_forecast_plan_peak_today", pd) == 4000.0)
    st = KA.attribute("solar_forecast_plan_status", pd) or {}
    check("PG Sensoren: der Status traegt Zusammenfassung und Einstellung pauschal, die Einstellung zuletzt (gewinnt), plan_stunden nicht im Recorder",
          "tage" in st and "basis_stempel" in st and list(st)[-1] in K._plan_snapshot(K.plan_forecast_config(popt), {})["config"]
          and "plan_stunden" not in KA.aufgezeichnet("solar_forecast_plan_status", st) and "tage" in KA.aufgezeichnet("solar_forecast_plan_status", st))
    check("PG Sensoren: Standort und Ort an Status und hoechster Stunde nie im Recorder (N3), an den anderen gibt es sie nicht",
          all(o in KA.NACH_KEY[k].unaufgezeichnet for k in ("solar_forecast_plan_status", "solar_forecast_peak_today") for o in KA.UNAUFGEZEICHNET_ORT)
          and "latitude" not in KA.NACH_KEY["solar_forecast_today"].unaufgezeichnet)
    import importlib
    A = importlib.import_module("custom_components.foxhome.anlage")  # privat (Stufe 6b): FOXcores Entitaeten je Sensor
    check("PG Sensoren: zehn wie in FOXcore; FOXcores Entitaeten (fuer Schatten und Nachrechnen) seit Stufe 6b nicht mehr im Kern, "
          "sondern in anlage.py (PROGNOSE_FOXCORE, je Sensor eine)",
          len(KA.SENSOREN) == 10 and not hasattr(KA.SENSOREN[0], "foxcore_entitaet") and set(A.PROGNOSE_FOXCORE) == set(KA.NACH_KEY)
          and A.PROGNOSE_FOXCORE["solar_forecast_today"] == "sensor.foxcore_solar_forecast_heute"
          and A.PROGNOSE_FOXCORE["solar_forecast_plan_peak_today"] == "sensor.foxcore_solar_plan_beste_stunde_heute")

    # Entitaetenpfad (ohne Standort)
    an = L.Anbindung("Europe/Berlin")
    an.zustaende_setzen([["sensor.solcast_pv_forecast_prognose_heute", "6,5", {"detailedHourly": [
        {"period_start": "2026-12-02T10:00:00+01:00", "pv_estimate": 0.5}, {"period_start": "2026-12-02T10:30:00+01:00", "pv_estimate": 0.25}]}]])
    ent = versuch(K.HomeAssistantSolarForecast(an, eintrag(latitude=None)).takt, [], T1)
    check("PG Entitaetenpfad ohne Standort: Solcast heute 6,5 kWh, Stunden aufaddiert (10 Uhr 0,75), Quelle homeassistant_solcast",
          nimm(ent, "solar_forecast", "forecast", "today", "energy_kwh") == 6.5 and nimm(ent, "solar_forecast", "forecast", "source") == "homeassistant_solcast"
          and nimm(ent, "solar_forecast", "forecast", "today", "hours", 0, "energy_kwh") == 0.75)


def _fall(fall):
    ordner = tempfile.mkdtemp(prefix="prognose_fall_")
    try:
        n, fehler = L.fall_fahren(fall, ordner)
        return fall["name"], len(fall["schritte"]), n, fehler
    finally:
        shutil.rmtree(ordner, ignore_errors=True)


def teil_b():
    with gzip.open(FAELLE, "rt", encoding="utf-8") as datei:
        daten = json.load(datei)
    faelle = daten["faelle"]
    check("PG Gegenprobe: die Faelle nennen FOXcores Commit, die Quelle und die Fassung des Erzeugers",
          daten.get("foxcore") == "6fb9aec" and "prognose_gegenprobe" in daten.get("quelle", "") and daten.get("erzeuger") == L.ERZEUGER)
    if SCHNELL:
        ergebnisse = []
        for f in faelle:
            ergebnisse.append(_fall(f))
            if ergebnisse[-1][3] is not None:
                break
    else:
        with ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
            ergebnisse = list(pool.map(_fall, faelle, chunksize=1))
    szenen = [e for e in ergebnisse if not e[0].startswith("zufall_")]
    zufall = [e for e in ergebnisse if e[0].startswith("zufall_")]
    for name, soll, ist, fehler in szenen:
        check(f"PG Gegenprobe {name}: {soll} Schritte wie FOXcore", fehler is None and ist == soll > 0, fehler or "")
    falsch = [(n, f) for n, s, i, f in zufall if f is not None or i != s]
    check(f"PG Gegenprobe Zufall: {len(zufall)} Laeufe, {sum(s for _, s, _, _ in zufall)} Schritte, jeder wie FOXcore", not falsch and len(zufall) >= 30,
          str(falsch[:2]))
    arten = {s["art"] for f in faelle for s in f["schritte"]}
    fehler_t = [s for f in faelle for s in f["schritte"] if s["art"] == "takt" and any(isinstance(a, dict) and "fehler" in a for a in s.get("antworten") or [])]
    check("PG Gegenprobe trifft Takt, Plan, Lernfaktor, Dienste und Riegel, Abruffehler und Ausnahmen",
          arten == {"takt", "plan", "lernen", "dienst", "falsch"} and len(fehler_t) >= 20
          and any(s["erwartet"]["kurz"].get("fehler") for f in faelle for s in f["schritte"] if s["art"] == "takt"), str(arten))
    text = json.dumps(daten)
    check("PG die Faelle tragen nur erfundene Standorte (keine Adresse von Open-Meteo, keine Breite und Laenge ausser den erfundenen)",
          "open-meteo.com/v1" not in text and "latitude=" not in text and all(f["welt"].get("saat") for f in faelle))


def teil_c():
    import _prognose_nachrechnen as N
    with gzip.open(LESUNG, "rt", encoding="utf-8") as datei:
        lesung = json.load(datei)
    e = N.nachrechnen(lesung)
    ei, t, p, lf, m = e["einstellung"], e["tage"], e["plan"], e["lernfaktor"], e["morgen"]
    check(f"PG Nachrechnen Einstellung: FOXcores veroeffentlichte Einstellung ({ei['peak_zeilen']} Zeilen) und die des Plans ({ei['plan_zeilen']}) "
          "aus den Optionen gleich", ei["peak_zeilen"] >= 50 and not ei["peak_abweichungen"] and ei["plan_zeilen"] >= 200 and not ei["plan_abweichungen"],
          str((ei["peak_abweichungen"][:1], ei["plan_abweichungen"][:1])))
    check(f"#276 Nachrechnen Totband: {t['uebernahmen']} Uebernahmen, jede ab 0,5 kWh ({t['totband_ok']}), die erste des Tages ({t['erste_des_tages']}) "
          f"oder die erste nach einem Neustart ({t['erste_nach_neustart']}); {t['gehalten_gleich']} gehaltene Zeilen mit dem ganzen Tag gleich",
          t["uebernahmen"] >= 150 and not t["verletzungen"] and not t["gehalten_anders"] and t["totband_ok"] >= 50
          and t["uebernahmen"] == t["totband_ok"] + t["erste_des_tages"] + t["erste_nach_neustart"], str(t["verletzungen"][:2]))
    check(f"#276 Nachrechnen: Uebernahme zur Taktzeit ({t['taktzeit_ok']}), Fehlerzeilen zeigen die frische Kurve ohne Totband ({t['frisch']}), "
          "jede Zeile passt zum Fehlerstand", not t["taktzeit_falsch"] and not t["art_falsch"] and t["frisch"] >= 20 and t["art_passt"] >= 300)
    check("#241 Nachrechnen Form: 24 Stunden je Tag, in 3 Tagen 23 (der letzte Stempel ist nur ein Ende); Spitze = groesste Stunde; Summen; "
          "Wert = round(kWh, 2); hoechste Stunde = Spitze heute",
          t["stunden"]["heute"] == {"24": t["zeilen"]["heute"]} and t["stunden"]["in_3_tagen"] == {"23": t["zeilen"]["in_3_tagen"]}
          and not t["spitze_falsch"] and not t["summe_falsch"] and not t["wert_falsch"] and not t["peak_falsch"] and t["peak_ok"] >= 50)
    check("#276 Nachrechnen: nach Mitternacht traegt uebermorgen den gehaltenen Tag von gestern (aus in 3 Tagen, 23 Stunden), bis er neu uebernommen "
          "wird - FOXcores Totband haelt den ganzen Tag", set(t["stunden"]["uebermorgen"]) <= {"23", "24"} and t["tageswechsel"] >= 20)
    check(f"H13 Nachrechnen Lernfaktor: {lf['wechsel']} Wechsel in FOXdures solar_lernfaktor, jeder gleich ({lf['gleich']}) bis auf "
          f"{lf['start_ohne']} Starts ohne Wert", lf["gleich"] >= 20 and not lf["abweichungen"] and lf["gleich"] + lf["start_ohne"] == lf["wechsel"],
          str(lf["abweichungen"][:1]))
    check(f"#296 Nachrechnen Plan: {p['zeilen']} Zusammenfassungen aus ihren Tageswerten gleich, Lernfaktor = FOXdures, "
          f"{p['sensoren_gleich']} Zeilen der Plan-Sensoren gleich, Takt 3600 s",
          p["zeilen"] >= 200 and p["gleich"] == p["zeilen"] and p["lern_gleich"] == p["aktiv"] and not p["sensoren_abweichungen"]
          and p["sensoren_gleich"] >= 500 and p["takt_s"] == [3600], str(p["abweichungen"][:1]))
    check(f"#241 Nachrechnen Morgenprognose: {m['recorder_tage']} Tage im Recorder im Totband oder gleich (Fehlerzeile), "
          f"{m['statistik_ok']} weitere aus der Statistik im Totband, keiner daneben",
          m["recorder_tage"] >= 10 and m["recorder_tage"] == m["frisch_gleich"] + m["im_totband"] and not m["verletzungen"]
          and m["statistik_ok"] >= 40 and not m["statistik_verletzungen"], str(m["verletzungen"][:1]))
    # Die Stichprobe vom 02.12. 22:05 (werkzeuge/prognose_stichprobe.py): dieselben Adressen wie FOXcore kurz nach seiner Runde, auf der
    # Anlage mit FOXhomes Kern gerechnet; abgelegt sind nur Tageswerte. Ein Beleg mit Datum, keine Rechnung dieser Suite.
    # Das Werkzeug ist seit Stufe 2e der Gliederung in Rente (zuletzt im Commit 3e04fe3).
    with open(STICHPROBE, encoding="utf-8") as datei:
        sp = json.load(datei)
    pl = sp["plan"]
    check("PG Stichprobe 02.12. 22:05 mit echten Antworten: der Plan von FOXcores Runde 22:05:13 in allen vier Tagen und Feldern gleich "
          "(Plan, Heute-Spalte, Differenz, Spitzen, Flaechen), die Summen gleich",
          len(pl["foxcore"]) == 4 and pl["foxcore"] == pl["foxhome"] and pl["foxcore_summen"] == pl["foxhome_summen"] and not sp["fehler"])
    ech = sp["echt"]
    check("PG Stichprobe: die frische Prognose trifft FOXcores Anzeige, wo sie seit der Uebernahme gleich blieb (3 von 4 Tagen, auch die Flaechen); "
          "morgen haelt das Totband 0,619 gegen frisch 0,659",
          [e["foxcore_datum"] for e in ech] == [e["foxhome_datum"] for e in ech]
          and sum(1 for e in ech if e["foxcore_kwh"] == e["foxhome_kwh"] and e["foxcore_flaechen"] == e["foxhome_flaechen"]) == 3
          and all(abs(e["foxcore_kwh"] - e["foxhome_kwh"]) < K.FORECAST_DISPLAY_DEADBAND_KWH for e in ech))
    check("PG Stichprobe: mit dem auf 0,01 Grad gerundeten Standort liefert Open-Meteo hier dieselben Tageswerte und Spitzen (8 Abrufe)",
          all(e["gerundet_kwh"] == e["foxhome_kwh"] and e["gerundet_spitze"] == e["foxhome_spitze"] for e in ech)
          and (sp["abrufe_genau"], sp["abrufe_rund"]) == (5, 3))
    text = json.dumps(lesung) + json.dumps(sp)
    check("PG die Lesung traegt keinen Standort, keine Adresse und keine Stundenkurve",
          all(v not in text for v in ('"latitude"', '"longitude"', '"location_name"', "open-meteo.com/v1", 'hours":[{')))


def main() -> int:
    global ORDNER
    ORDNER = tempfile.mkdtemp(prefix="test_prognose_")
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
