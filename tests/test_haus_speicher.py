"""Pruefungen fuer die Haus- und Speicherzahlen (Baustein 6c, FOXdures Hausprofil, Hausmittel, Tagesbilanz und Projektion und FOXcores
Bilanz nach FOXhome: kern/haus_speicher.py aus ha_foxdure.py, kern/haus_bilanz.py aus ha_live.py, kern/flotte.py aus fleet_math.py,
alle drei erzeugt). Ohne HA, ohne FOXcore, ohne Anlage.

Teil A: Regeln und Bauform einzeln, von Hand gerechnet, mit FOXcores Aufgabennummern (#199/A4 Tagesbilanz, #257 Klemmdecke und
"voll um", #270 Autoladung abgezogen) und Muster26s Regeln (H16: die Speicher kommen an ihren Eigenschaften herein; H03 kein Preis).
Alle Werte sind erfunden; die Speicher heissen A bis E bzw. PRUEF01 bis PRUEF04.

Teil B: die Faelle der Gegenprobe (werkzeuge/haus_speicher_gegenprobe.py, 03.12.2026). Dort lief FOXcores eigener Code (FOXdures echter
_tick im Nativbetrieb, ha_live, fleet_math, sensor.py; Commit 6fb9aec) neben FOXhome an derselben Welt. Gespeichert sind je Schritt
FOXhomes Eingaben und FOXcores Antwort als Pruefsumme; FOXhome muss Schritt fuer Schritt dasselbe liefern. So bleibt die Pruefung
gueltig, wenn FOXcore abgeschaltet ist. Die Faelle laufen parallel.

Teil C: das Nachrechnen gegen die Anlage (werkzeuge/haus_speicher_nachrechnen.py; Lesung 22.11. bis 02.12.2026): Hausmittel und
Hausprofil an jedem Wechsel und die Stichprobe der Bilanz rechnet FOXhomes Kern hier noch einmal; die Projektion rechnete er auf der
Anlage (die Prognose-Stunden verlassen sie nicht), ihr Ergebnis steht als Beleg mit Datum in der Lesung.
Die Lesung bleibt; das Werkzeug ist seit Stufe 2e der Gliederung in Rente (zuletzt im Commit 3e04fe3), ebenso haus_speicher_recorder.py.

Namen beginnen mit "6C" (Haus und Speicher) oder mit der Kennung einer Regel aus docs/regelwerk.md bzw. einer Aufgabe FOXcores.
Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_haus_speicher.py
Umgebung FOXHOME_HAUS_SPEICHER_SCHNELL=1: ohne Teil C und ohne Parallelbetrieb (fuer werkzeuge/haus_speicher_mutationen.py).
"""

from __future__ import annotations

import dataclasses
import gzip
import json
import logging
import os
import re
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402
import _haus_speicher_lauf as L  # noqa: E402

HS, HB, FL = L.HS, L.HB, L.FL
logging.disable(logging.CRITICAL)
UTC = timezone.utc
BERLIN = ZoneInfo("Europe/Berlin")
SCHNELL = os.environ.get("FOXHOME_HAUS_SPEICHER_SCHNELL") == "1"
FAELLE = os.path.join(HIER, "haus_speicher_faelle", "gegenprobe_2026-12-03.json.gz")
LESUNG = os.path.join(HIER, "haus_speicher_faelle", "recorder_2026-12-03.json.gz")
# Seit Stufe 2 der Gliederung (09.12.2026) eigene Quelle; bis dahin erzeugt von werkzeuge/haus_speicher_port.py (in Rente)
KERNDATEIEN = {"haus_speicher.py": "foxcore/ha_foxdure.py", "haus_bilanz.py": "foxcore/ha_live.py", "flotte.py": "foxcore/fleet_math.py"}
ZAHL = 0
FEHLER = []


def check(name: str, bedingung, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


def nah(a, b, eps=1e-9) -> bool:
    return a is not None and b is not None and abs(a - b) <= eps


def versuch(fn, *a):
    try:
        return fn(*a), None
    except Exception as e:  # noqa: BLE001
        return None, e


T = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)  # 11:00 Ortszeit
STUNDE = timedelta(hours=1)
VIERTEL = timedelta(minutes=15)


def zeilen_rueckwaerts(n: int, kwh: float = 0.1, ende: datetime = T, **x) -> list:
    return [{"slot_start_utc": (ende - VIERTEL * (i + 1)).isoformat(), "grid_import_kwh": kwh, **x} for i in range(n)]


def teil_a() -> None:
    L.zone_setzen("Europe/Berlin")
    # ---------------------------------------------------------------------------------------------------------------
    # Bauform: erzeugt, Wort fuer Wort, ohne HA, ohne Seriennummer
    # ---------------------------------------------------------------------------------------------------------------
    ordner = os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "kern")
    texte = {n: open(os.path.join(ordner, n), encoding="utf-8").read() for n in KERNDATEIEN}
    check("6C die drei Kerndateien sind eigene Quelle seit Stufe 2 und nennen ihre Herkunft (FOXcore, Commit 6fb9aec)",
          all("Eigene Quelle seit Stufe 2" in t[:900] and herkunft in t[:900] and "6fb9aec" in t[:900] and "nicht von Hand" not in t[:900]
              for herkunft, t in ((KERNDATEIEN[n], texte[n]) for n in KERNDATEIEN)),
          str({n: texte[n][:900].count("Eigene Quelle") for n in KERNDATEIEN}))
    serie = re.compile(r"\b(?=(?:[A-Z]*\d){3})(?=(?:\d*[A-Z]){3})[A-Z0-9]{12,}\b")
    check("H16 keine Seriennummer und keine Zendure-Liste im Kern: DEVICE_PROFILES, _device_snapshots und HomeAssistantDevicesData sind weg",
          not any(serie.search(t) for t in texte.values()) and not any(w in texte["haus_bilanz.py"] for w in
                                                                           ("DEVICE_PROFILES:", "def _device_snapshots", "class HomeAssistantDevicesData")))
    check("H16 ein Speicher ist nur Eigenschaften: Schluessel, Kapazitaet, Ladestand, Boden, Obergrenze, eigene Module",
          tuple(f.name for f in dataclasses.fields(HS.Speicher)) == ("schluessel", "kapazitaet_kwh", "ladestand_prozent", "boden_prozent",
                                                                     "max_prozent", "mit_modulen")
          and (HS.Speicher("x", 1.0, 1.0).boden_prozent, HS.Speicher("x", 1.0, 1.0).max_prozent, HS.Speicher("x", 1.0, 1.0).mit_modulen) == (10.0, 100.0, True))
    check("6C die Konstanten wie FOXcore: 12 h Mindestverlauf, 14 Tage Profil, 5 Tage je Eimer, 48 h Projektion, 0,02 / 0,01 kWh, 24 h",
          (HS.MIN_CONSUMPTION_HISTORY_HOURS, HS.DEFAULT_CONSUMPTION_PROFILE_LOOKBACK_DAYS, HS.MIN_CONSUMPTION_PROFILE_BUCKET_DAYS,
           HS.AVAILABLE_ENERGY_PROJECTION_HORIZON_HOURS, HS._VOLL_TOLERANZ_KWH, HS._UEBERSCHUSS_SCHWELLE_KWH, HS._UEBERSCHUSS_HORIZONT_H)
          == (12.0, 14.0, 5, 48.0, 0.02, 0.01, 24))

    # ---------------------------------------------------------------------------------------------------------------
    # #270: eine Viertelstunde aus der Bilanz, echte Autoladung abgezogen
    # ---------------------------------------------------------------------------------------------------------------
    z = {"solar_kwh": 0.1, "grid_import_kwh": 1.0, "grid_export_kwh": 0.0, "battery_discharge_kwh": 0.05, "battery_charge_kwh": 0.02,
         "ev_charged_kwh": 0.8}
    werte = [HS._row_house_consumption_kwh(dict(z, ev_simulated=s)) for s in (0, 1, None, False)]
    check("#270 Haus = Sonne + Bezug - Einspeisung + Entladen - Laden = 1,13 kWh; echte Ladung (ev_simulated 0, auch False) abgezogen = 0,33, "
          "simuliert oder NULL nicht", nah(werte[0], 0.33) and nah(werte[1], 1.13) and nah(werte[2], 1.13) and nah(werte[3], 0.33), str(werte))
    check("#270 fehlende Felder zaehlen 0", HS._row_house_consumption_kwh({"grid_import_kwh": 0.25}) == 0.25)

    # ---------------------------------------------------------------------------------------------------------------
    # Hausmittel (48 h, mindestens 12 h gueltig) und Hausprofil (14 Tage, 5 Tage je Eimer)
    # ---------------------------------------------------------------------------------------------------------------
    ab = L.ListenAblage
    ce = HS._average_house_consumption_kw(ab(zeilen_rueckwaerts(48)), T)
    check("6C Hausmittel: 48 gueltige Viertelstunden zu 0,1 kWh = 12 h, 0,4 kW, ok", nah(ce.avg_kw, 0.4) and ce.valid_hours == 12.0 and ce.status == "ok",
          str(ce))
    ce47 = HS._average_house_consumption_kw(ab(zeilen_rueckwaerts(47)), T)
    ce0 = HS._average_house_consumption_kw(ab(zeilen_rueckwaerts(48, kwh=None)), T)
    check("6C Hausmittel: 47 Viertelstunden (11,75 h) sind zu wenig; ohne gueltigen Bezug nicht eingerichtet",
          tuple(ce47) == (None, 11.75, "insufficient_history") and tuple(ce0) == (None, 0.0, "not_configured"), str((ce47, ce0)))
    rand = zeilen_rueckwaerts(48) + [{"slot_start_utc": (T - timedelta(hours=48)).isoformat(), "grid_import_kwh": 1.0}]
    aussen = zeilen_rueckwaerts(48) + [{"slot_start_utc": (T - timedelta(hours=48) - VIERTEL).isoformat(), "grid_import_kwh": 1.0}]
    c_rand, c_aussen = HS._average_house_consumption_kw(ab(rand), T), HS._average_house_consumption_kw(ab(aussen), T)
    check("6C Hausmittel: die Viertelstunde genau 48 h zurueck zaehlt (12,25 h, 5,8 kWh), die davor nicht",
          nah(c_rand.avg_kw, 5.8 / 12.25) and c_rand.valid_hours == 12.25 and nah(c_aussen.avg_kw, 0.4), str((c_rand, c_aussen)))
    neg = HS._average_house_consumption_kw(ab(zeilen_rueckwaerts(48, grid_export_kwh=0.5)), T)
    check("6C Hausmittel: eine Bilanz unter null wird 0,0 (nicht negativ)", neg.avg_kw == 0.0 and neg.status == "ok", str(neg))
    tage5 = [{"slot_start_utc": (T - timedelta(days=d) - STUNDE).isoformat(), "grid_import_kwh": 0.2} for d in range(1, 6)]
    fallback = HS.ConsumptionEstimate(0.33, 48.0, "ok")
    p5 = HS._hourly_consumption_profile_kw(ab(tage5), T, fallback)
    p4 = HS._hourly_consumption_profile_kw(ab(tage5[:4]), T, fallback)
    check("6C Hausprofil: Ortsstunde 10 an 5 verschiedenen Tagen gelernt (1,0 kWh in 1,25 h = 0,8 kW), die anderen Stunden das flache Mittel",
          nah(p5.profile_kw[10], 0.8) and all(p5.profile_kw[h] == 0.33 for h in range(24) if h != 10) and p5.status == "ok", str(p5.profile_kw[9:12]))
    check("6C Hausprofil: an 4 Tagen faellt auch Stunde 10 auf das Mittel; ohne gueltige Zeile 24-mal None, nicht eingerichtet",
          p4.profile_kw == [0.33] * 24 and tuple(HS._hourly_consumption_profile_kw(ab([]), T, fallback)) == ([None] * 24, "not_configured"))
    p_alt = HS._hourly_consumption_profile_kw(ab(tage5[:4] + [{"slot_start_utc": (T - timedelta(days=15) - STUNDE).isoformat(),
                                                                "grid_import_kwh": 0.2}]), T, fallback)
    check("6C Hausprofil: ein Tag vor 15 Tagen liegt ausserhalb der 14 Tage", p_alt.profile_kw[10] == 0.33)

    # ---------------------------------------------------------------------------------------------------------------
    # Profil abschreiten: echte Stunden, Umstellungsnaechte, Loecher
    # ---------------------------------------------------------------------------------------------------------------
    flach = [0.3] * 24
    stufen = [float(h) for h in range(24)]
    check("6C Abschreiten: 10 h zu 0,3 kW = 3,0 kWh; 1 h ab 11:30 Ortszeit = je eine halbe Stunde 11 und 12 = 11,5",
          nah(HS._integrate_hourly_profile_kwh(flach, T, 10.0), 3.0) and nah(HS._integrate_hourly_profile_kwh(stufen, T + timedelta(minutes=30), 1.0), 11.5))
    fr, he = datetime(2026, 3, 29, 0, 0, tzinfo=BERLIN), datetime(2026, 10, 25, 0, 0, tzinfo=BERLIN)
    check("ZEIT Abschreiten in echten Stunden: Fruehling 29.03. ab 00:00 zehn Stunden = Ortsstunden 0,1,3..10 (53), Herbst 25.10. = 0,1,2,2,3..8 (38)",
          nah(HS._integrate_hourly_profile_kwh(stufen, fr, 10.0), 53.0) and nah(HS._integrate_hourly_profile_kwh(stufen, he, 10.0), 38.0))
    loch = stufen[:2] + [None] + stufen[3:]
    check("ZEIT ein Loch in Stunde 02: im Fruehling unberuehrt (die Stunde gibt es nicht, 53), im Herbst None (sie kommt zweimal)",
          nah(HS._integrate_hourly_profile_kwh(loch, fr, 10.0), 53.0) and HS._integrate_hourly_profile_kwh(loch, he, 10.0) is None)
    check("6C Abschreiten: 0 h und weniger = 0,0; eine kurze Liste ohne die Stunde = None",
          HS._integrate_hourly_profile_kwh(flach, T, 0.0) == 0.0 and HS._integrate_hourly_profile_kwh(flach, T, -2.0) == 0.0
          and HS._integrate_hourly_profile_kwh([0.5] * 10, T, 3.0) is None)

    # ---------------------------------------------------------------------------------------------------------------
    # #199/A4 Tagesbilanz
    # ---------------------------------------------------------------------------------------------------------------
    sonne3 = {T + STUNDE * h: 0.5 for h in range(3)}
    db = HS._compute_day_balance(flach, 0.3, sonne3, 5.0, 2.0, T)
    check("#199 Tagesbilanz 11:00: heute 13 h Haus 3,9 kWh, Sonne 1,5, Fehlbetrag 2,4, Reserve 5,0 deckt 2,1-fach; morgen 24 h 7,2 kWh, "
          "Sonne 0,0, 0,7-fach; fuers Auto 0,0",
          db == {"computed_at": "2026-12-03T10:00:00+00:00", "reserve_kwh": 5.0, "storage_charge_headroom_kwh": 2.0,
                 "today": {"house_kwh": 3.9, "solar_kwh": 1.5, "deficit_kwh": 2.4, "surplus_kwh": 0.0, "reserve_coverage_factor": 2.1},
                 "tomorrow": {"house_kwh": 7.2, "solar_kwh": 0.0, "deficit_kwh": 7.2, "surplus_kwh": 0.0, "reserve_coverage_factor": 0.7},
                 "car_surplus_today_kwh": 0.0}, json.dumps(db))
    viel = HS._compute_day_balance(flach, 0.3, {T + STUNDE * h: 1.0 for h in range(13)}, 5.0, 2.0, T)
    check("#199 viel Sonne: Ueberschuss 9,1 kWh, kein Deckungsgrad, fuers Auto 9,1 - 2,0 freier Platz = 7,1",
          viel["today"]["surplus_kwh"] == 9.1 and viel["today"]["reserve_coverage_factor"] is None and viel["car_surplus_today_kwh"] == 7.1, json.dumps(viel))
    leer = HS._compute_day_balance(flach, 0.3, {}, 5.0, -1.0, T)
    check("#199 ohne Prognose: Sonne None (nicht 0), damit Fehlbetrag, Deckung und Auto None; negativer freier Platz bleibt sichtbar",
          leer["today"]["solar_kwh"] is None and leer["today"]["deficit_kwh"] is None and leer["car_surplus_today_kwh"] is None
          and leer["storage_charge_headroom_kwh"] == -1.0)
    ohne = HS._compute_day_balance([None] * 24, None, sonne3, 5.0, 2.0, T)
    mittel = HS._compute_day_balance(flach[:12] + [None] + flach[13:], 0.4, sonne3, 5.0, 2.0, T)
    check("#199 ohne Profil und Mittel: Haus None; ein Loch im Profil nimmt fuer den ganzen Zeitraum das Mittel (13 h x 0,4 = 5,2)",
          ohne["today"]["house_kwh"] is None and mittel["today"]["house_kwh"] == 5.2, str((ohne["today"], mittel["today"])))
    halb = [0.5] * 24
    fr_db = HS._compute_day_balance(halb, None, {}, 1.0, 0.0, datetime(2026, 3, 28, 12, 0, tzinfo=UTC))
    he_db = HS._compute_day_balance(halb, None, {}, 1.0, 0.0, datetime(2026, 10, 24, 12, 0, tzinfo=UTC))
    check("ZEIT Tagesbilanz am Umstellungstag: der 29.03. hat 23 h (11,5 kWh), der 25.10. 25 h (12,5 kWh); der Rest von heute 11 bzw. 10 h",
          (fr_db["today"]["house_kwh"], fr_db["tomorrow"]["house_kwh"], he_db["today"]["house_kwh"], he_db["tomorrow"]["house_kwh"]) == (5.5, 11.5, 5.0, 12.5),
          str((fr_db["today"], fr_db["tomorrow"], he_db["today"], he_db["tomorrow"])))

    # ---------------------------------------------------------------------------------------------------------------
    # #257 Projektion: Solar-Pool mit Klemmdecke, AC-Pool nur bei Fehlbetrag
    # ---------------------------------------------------------------------------------------------------------------
    geraete = [("A", True, 5.0, 2.0, 10.0), ("B", False, 2.0, 1.5, 15.0)]
    sonne48 = {T + STUNDE * h: 0.4 for h in range(48)}
    sf, ac, decke = HS._project_solar_fed_ac_coverage_kwh(geraete, T + timedelta(minutes=7, seconds=30), 48.0, sonne48, [0.2] * 24, 0.2)
    check("#257 Projektion: 192 Viertelstunden ab der vollen Viertelstunde, Pool 2,0 - 0,5 Boden = 1,5 + 0,05 je Viertelstunde, Decke 4,5",
          len(sf) == len(ac) == 192 and sf[0][0] == T and nah(sf[0][1], 1.55) and decke == 4.5 and sf[-1][1] == 4.5, str((sf[0], decke, sf[-1])))
    check("#257 der AC-Pool (1,5 - 0,3 Boden = 1,2) bleibt, solange die Sonne reicht", all(nah(k, 1.2) for _, k in ac))
    sf2, ac2, _ = HS._project_solar_fed_ac_coverage_kwh(geraete, T, 48.0, {}, [0.2] * 24, 0.2)
    check("#257 ohne Sonne leert sich der Solar-Pool in 30 Viertelstunden, danach traegt der AC-Pool den Fehlbetrag bis 0",
          nah(sf2[29][1], 0.0) and nah(ac2[29][1], 1.2) and nah(ac2[30][1], 1.15) and ac2[-1][1] == 0.0, str((sf2[29], ac2[29], ac2[30])))

    T0 = T
    reihe = [(T0 + VIERTEL * i, k) for i, k in enumerate([1.0, 2.0, 3.0, 4.0, 4.0, 4.0, 4.0, 3.5, 3.0, 2.5])]
    d = HS.deute_solarprojektion(reihe, 4.0, T0 - timedelta(minutes=2), {}, [0.4] * 24, 0.4)
    check("#257 voll um: der erste von drei Punkten auf der Spitze (4,0 um 10:45 UTC), noch nicht voll, Spitze 4,0",
          d["voll_um"] == (T0 + VIERTEL * 3).isoformat() and d["voll_kwh"] == 4.0 and d["schon_voll"] is False and d["spitze_kwh"] == 4.0, str(d))
    d41 = HS.deute_solarprojektion(reihe, 4.1, T0, {}, [0.4] * 24, 0.4)
    d404 = HS.deute_solarprojektion(reihe, 4.04, T0, {}, [0.4] * 24, 0.4)
    check("#257 eine Waagerechte unter der Decke (4,0 < 4,1 - 0,05) ist kein voll; 4,0 gegen 4,04 schon (Toleranz 0,05)",
          d41["voll_um"] is None and d41["voll_kwh"] is None and d41["spitze_kwh"] == 4.0 and d404["voll_um"] is not None)
    schon = HS.deute_solarprojektion(reihe, 4.0, T0 + VIERTEL * 3 - timedelta(seconds=60), {}, [0.4] * 24, 0.4)
    knapp = HS.deute_solarprojektion(reihe, 4.0, T0 + VIERTEL * 3 - timedelta(seconds=61), {}, [0.4] * 24, 0.4)
    check("#257 schon voll: der Punkt liegt hoechstens 60 s nach jetzt", schon["schon_voll"] is True and knapp["schon_voll"] is False)
    null = HS.deute_solarprojektion([(x, 0.0) for x, _ in reihe], 4.0, T0, {}, [0.4] * 24, 0.4)
    zwei = HS.deute_solarprojektion(reihe[:2], 4.0, T0, {}, [0.4] * 24, 0.4)
    check("#257 eine Spitze von 0 ist keine volle Batterie (voll None, Spitze 0,0); unter drei Punkten keine Spitze",
          null["voll_um"] is None and null["spitze_kwh"] == 0.0 and zwei["spitze_kwh"] is None and zwei["voll_um"] is None)
    sonne_u = {T0: 0.8, T0 + STUNDE: 0.0, T0 + 2 * STUNDE: 0.8}
    lang = [(T0 + VIERTEL * i, 1.0) for i in range(16)]
    u = HS.deute_solarprojektion(lang, None, T0, sonne_u, [0.4] * 24, 0.4)
    check("6C Ueberschuss ab: der erste Abschnitt (10:00-11:00 UTC, je 0,2 - 0,1 kWh), 0,4 kWh; der zweite um 12:00 zaehlt nicht",
          (u["ueberschuss_ab"], u["ueberschuss_bis"], u["ueberschuss_kwh"]) == (T0.isoformat(), (T0 + STUNDE).isoformat(), 0.4), str(u))
    spaet = HS.deute_solarprojektion([(T0 + VIERTEL * i, 1.0) for i in range(120)], None, T0, {T0 + 25 * STUNDE: 2.0}, [0.4] * 24, 0.4)
    wenig = HS.deute_solarprojektion(lang, None, T0, {T0: 0.42}, [0.4] * 24, 0.4)
    check("6C Ueberschuss: hinter 24 h zaehlt keiner; 0,005 kWh je Viertelstunde liegen unter der Schwelle 0,01",
          spaet["ueberschuss_ab"] is None and spaet["ueberschuss_kwh"] is None and wenig["ueberschuss_ab"] is None)

    # ---------------------------------------------------------------------------------------------------------------
    # Der Takt: zahlen()
    # ---------------------------------------------------------------------------------------------------------------
    speicher = [HS.Speicher("A", 5.0, 50.0, 10.0, 100.0, True), HS.Speicher("B", 2.0, 80.0, 15.0, 90.0, False),
                HS.Speicher("C", None, 50.0), HS.Speicher("D", 0, 50.0), HS.Speicher("E", 3.0, None), HS.Speicher("F", -2.0, 5.0, 10.0)]
    prognose = L.Prognose({"hours": [{"time": (T + STUNDE * h).isoformat(), "energy_kwh": 0.0} for h in range(48)]})
    z = HS.zahlen(ab(zeilen_rueckwaerts(48)), T, prognose, speicher, 100.0, 1600.0)
    check("6C zahlen: die Felder in FOXcores Reihenfolge", list(z) == list(L.KERN_FELDER), str(list(z)))
    check("H16 zahlen: Speicher ohne Kapazitaet, mit 0 oder weniger oder ohne Ladestand zaehlen nicht; Reserve 5x40% + 2x65% = 3,3 kWh, freier Platz "
          "5x50% + 2x(90-80)% = 2,7 kWh (Obergrenze vor Ziel), Decke des Solar-Pools nur A: 4,5",
          z["total_reserve_configured_kwh"] == 3.3 and z["day_balance"]["reserve_kwh"] == 3.3
          and z["day_balance"]["storage_charge_headroom_kwh"] == 2.7 and z["solar_fed_cap_kwh"] == 4.5, json.dumps(z)[:400])
    check("H16 die Abgabedecke ist ein Eingang und geht unveraendert durch (1600.0, None, 0.0)",
          z["fleet_discharge_ceiling_w"] == 1600.0
          and HS.zahlen(ab(zeilen_rueckwaerts(48)), T, prognose, speicher, 100.0, None)["fleet_discharge_ceiling_w"] is None
          and HS.zahlen(ab(zeilen_rueckwaerts(48)), T, prognose, speicher, 100.0, 0.0)["fleet_discharge_ceiling_w"] == 0.0)
    check("6C zahlen: Mittel 0,4, Profil flach 0,4 (kein Eimer mit 5 Tagen), ohne Sonne faellt der Pool ab 2,0 - 0,1: Spitze 1,9, nichts voll, "
          "kein Ueberschuss", z["avg_house_consumption_kw"] == 0.4 and z["hourly_consumption_profile_kw"] == [0.4] * 24
          and z["spitze_kwh"] == 1.9 and z["voll_um"] is None and z["ueberschuss_ab"] is None, json.dumps(z)[:300])
    z80 = HS.zahlen(ab(zeilen_rueckwaerts(48)), T, prognose, speicher, 80.0, None)
    check("6C zahlen: Ziel 80 unter dem Ladestand von B gibt dort 0 Platz (5x30% = 1,5)", z80["day_balance"]["storage_charge_headroom_kwh"] == 1.5)
    zl = HS.zahlen(ab([]), T, prognose, speicher, 100.0, 800.0)
    check("6C zahlen ohne Verbrauch: Mittel und Profil None, die Projektion leer (wie FOXcore), Klemmdecke None, die Reserve bleibt",
          zl["avg_house_consumption_kw"] is None and zl["hourly_consumption_profile_kw"] == [None] * 24 and zl["spitze_kwh"] is None
          and zl["schon_voll"] is False and zl["solar_fed_cap_kwh"] is None and zl["total_reserve_configured_kwh"] == 3.3)
    _, e1 = versuch(HS.zahlen, ab([]), datetime(2026, 12, 3, 10, 0), prognose, [], 100.0, None)
    _, e2 = versuch(HS.zahlen, ab([]), T, L.Prognose({"hours": [], "plan": True}), [], 100.0, None)
    check("6C zahlen: eine Zeit ohne Zone wirft; eine Plan-Prognose wirft wie FOXcore (Riegel #296 in geraete_sonne)",
          isinstance(e1, ValueError) and type(e2).__name__ == "NurAnzeigeQuelle")
    ortszeit = HS.zahlen(ab(zeilen_rueckwaerts(48)), T.astimezone(BERLIN), prognose, speicher, 100.0, 1600.0)
    check("6C zahlen: dieselbe Zeit in Ortszeit gibt dieselben Zahlen (gerechnet wird in UTC, computed_at mit +00:00)", ortszeit == z)
    check("6C die Felder fuer die Geraete und die Meldung 'Sonne morgen' stehen alle in zahlen()",
          set(HS.GERAETE_FELDER) <= set(z) and set(HS.PROJEKTION_FELDER) <= set(z)
          and HS.GERAETE_FELDER == ("hourly_consumption_profile_kw", "avg_house_consumption_kw", "day_balance", "fleet_discharge_ceiling_w"))

    # ---------------------------------------------------------------------------------------------------------------
    # Bilanz (ha_live.py) und Flottensummen (fleet_math.py)
    # ---------------------------------------------------------------------------------------------------------------
    def bilanz(zust, speicher_liste, opt=None, jetzt=T):
        return HB.HomeAssistantLiveData(L.Anbindung(zust), L.Eintrag(opt if opt is not None else {"foxdure": {"p1_meter_entity_id": "sensor.p1"}}),
                                        HB.Speicherliste(speicher_liste)).takt(jetzt)
    kontroll = bilanz({"sensor.p1": "1.2"}, [{"serial": "PRUEF01", "solar_power_w": 527.0, "battery_charge_flow_w": 379.0, "battery_discharge_w": 0.0}])  # riegel: erlaubt (erfundene Seriennummer)
    fl = kontroll["energy_flow"]
    check("6C Bilanz an FOXcores Kontrollzeile (Solar 527,0, Netz 1,2, Akku -379,0): Haus 149,2, lokale Versorgung 148,0",
          fl["house_consumption_w"] == 149.2 and fl["local_house_supply_w"] == 148.0 and fl["battery_power_w"] == -379.0
          and HB.hausverbrauch_w(kontroll) == 149.2 and HB.netzeinspeisung_w(kontroll) == 0.0, json.dumps(fl)[:300])
    einsp = bilanz({"sensor.p1": "-450.5"}, [{"serial": "PRUEF01", "solar_power_w": 600}])  # riegel: erlaubt (erfundene Seriennummer)
    check("6C Einspeisung = -Netz: 450,5 W, Bezug 0,0, Haus 600 - 450,5 = 149,5",
          HB.netzeinspeisung_w(einsp) == 450.5 and einsp["energy_flow"]["grid_import_w"] == 0.0 and HB.hausverbrauch_w(einsp) == 149.5)
    vorlage = bilanz({"sensor.p1": "unavailable", "sensor.probe_ebz_hausverbrauch": "380"}, [])
    check("6C ohne Zaehler: Haus aus der Vorlage (380,0), Einspeisung None",
          HB.hausverbrauch_w(vorlage) == 380.0 and HB.netzeinspeisung_w(vorlage) is None and vorlage["energy_flow"]["grid_power_w"] is None)
    erst = bilanz({"sensor.p1": "100", "sensor.probe_tasmota_ebz_power": "999"}, [])
    rueck = bilanz({"sensor.p1": "unavailable", "sensor.probe_tasmota_ebz_power": "999"}, [])
    ohne_opt = bilanz({"sensor.p1": "100", "sensor.probe_tasmota_ebz_power": "999"}, [], opt={})
    check("6C der eingestellte Zaehler zuerst, der feste nur als Rueckfall; ohne Einstellung der feste",
          (erst["energy_flow"]["grid_power_w"], rueck["energy_flow"]["grid_power_w"], ohne_opt["energy_flow"]["grid_power_w"]) == (100.0, 999.0, 999.0))
    nullhaus = bilanz({"sensor.p1": "-50"}, [{"serial": "PRUEF01", "solar_power_w": 0}])  # riegel: erlaubt (erfundene Seriennummer)
    check("6C Haus nie unter 0 (Netz -50, keine Sonne): 0,0", HB.hausverbrauch_w(nullhaus) == 0.0 and HB.netzeinspeisung_w(nullhaus) == 50.0)
    liste = HB.Speicherliste([{"serial": "PRUEF01", "soc_percent": 50}])  # riegel: erlaubt (erfundene Seriennummer)
    liste.snapshots()[0]["soc_percent"] = 99
    check("6C die Speicherliste gibt Kopien (der Kern aendert die Eingaenge nicht); ohne Anbindung keine Speicher",
          liste.snapshots()[0]["soc_percent"] == 50
          and HB.HomeAssistantLiveData(L.Anbindung({}), L.Eintrag({}), None).takt(T)["energy_flow"]["devices"] == [])
    check("6C _number wie FOXcore: Komma als Punkt, bool keine Zahl, Texte wie unknown und nan None (ha_foxdure und ha_live)",
          (HS._number("1,5"), HS._number(True), HS._number("unknown"), HS._number("nan"), HB._number(" 2,25 "), HB._number(False))
          == (1.5, None, None, None, 2.25, None))
    check("6C ha_live rundet auf 0 Stellen zu int, die Zeit des Takts steht in updated_at",
          HB._round(1499.6, 0) == 1500 and isinstance(HB._round(1499.6, 0), int) and kontroll["health"]["updated_at"] == "2026-12-03T10:00:00+00:00"
          and bilanz({"sensor.p1": "1.2"}, [], jetzt=T.astimezone(BERLIN))["health"]["updated_at"] == "2026-12-03T10:00:00+00:00")
    check("6C Flottensummen: je Geraet der erste Schluessel mit Zahl (5 + 3 = 8,0), ohne Wert None; ein bool ist keine Zahl",
          FL.sum_devices([{"output_w": 5}, {"battery_discharge_w": 3, "output_w": 7}, {}], "battery_discharge_w", "output_w") == 8.0
          and FL.sum_devices([], "output_w") is None and FL.number(True) is None and FL.number(float("nan")) is None)
    check("6C gewichteter Ladestand: (50x2 + 100x6)/8 = 87,5; mit einem Geraet ohne Kapazitaet gemischt (87,5 + 20)/2 = 53,75",
          FL.weighted_soc([{"soc_percent": 50, "battery_capacity_kwh": 2}, {"soc_percent": 100, "battery_capacity_kwh": 6}]) == 87.5
          and FL.weighted_soc([{"soc_percent": 50, "battery_capacity_kwh": 2}, {"soc_percent": 100, "battery_capacity_kwh": 6}, {"soc_percent": 20}]) == 53.75)


def _fall(fall):
    ordner = tempfile.mkdtemp(prefix="haus_speicher_fall_")
    try:
        n, fehler = L.fall_fahren(fall, ordner)
        return fall["name"], len(fall["schritte"]), n, fehler
    finally:
        shutil.rmtree(ordner, ignore_errors=True)


def teil_b() -> None:
    with gzip.open(FAELLE, "rt", encoding="utf-8") as datei:
        daten = json.load(datei)
    meta, faelle = daten["meta"], daten["faelle"]
    check("6C Gegenprobe: die Faelle nennen FOXcores Commit, die Fassung des Erzeugers, 0 Abweichungen beim Schreiben und FOXcores Reihenfolge "
          "der Felder gleich der des Kerns",
          meta.get("commit") == "6fb9aec" and meta.get("erzeuger") == L.ERZEUGER and meta.get("abweichungen") == 0
          and meta.get("reihenfolge_foxcore") == list(L.KERN_FELDER) and "ha_foxdure" in meta.get("foxcore_dateien", []), str(meta)[:300])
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
        check(f"6C Gegenprobe {name}: {soll} Schritte wie FOXcore", fehler is None and ist == soll > 0, fehler or "")
    falsch = [(n, f) for n, s, i, f in zufall if f is not None or i != s]
    check(f"6C Gegenprobe Zufall: {len(zufall)} Laeufe, {sum(s for _, s, _, _ in zufall)} Schritte, jeder wie FOXcore", not falsch and len(zufall) >= 30,
          str(falsch[:2]))
    schritte = [s for f in faelle for s in f["schritte"]]
    takte = [s for s in schritte if s["art"] == "takt"]
    kurz = [s["erwartet"]["kurz"] for s in takte]
    check("6C Gegenprobe trifft Takt, Bilanz und Funktionen, Takte mit Ausnahme (#296), mit und ohne Mittel, mit Ueberschuss und voll",
          {s["art"] for s in schritte} == {"takt", "bilanz", "funktion"} and len(takte) >= 1000
          and sum(1 for k in kurz if k.get("fehler")) >= 2 and sum(1 for k in kurz if k.get("avg_house_consumption_kw") is None and not k.get("fehler")) >= 50
          and sum(1 for k in kurz if k.get("ueberschuss_kwh") not in (None,)) >= 100 and sum(1 for k in kurz if k.get("voll_kwh") not in (None,)) >= 50,
          str(len(takte)))
    fns = {s["fn"] for s in schritte if s["art"] == "funktion"}
    check("6C Gegenprobe trifft jedes Stueck einzeln (Tagesbilanz, Abschreiten, Projektion, Deutung, Zeile, Mittel, Profil, Helfer, Flotte)",
          {"_compute_day_balance", "_integrate_hourly_profile_kwh", "_project_solar_fed_ac_coverage_kwh", "deute_solarprojektion",
           "_row_house_consumption_kwh", "_average_house_consumption_kw", "_hourly_consumption_profile_kw", "_number", "_round",
           "sum_devices", "weighted_soc", "number", "_grid_sources", "_usable_state"} <= fns, str(sorted(fns)))
    text = json.dumps(daten)
    check("6C die Faelle tragen nur erfundene Speicher (PRUEF01-04) und keine Seriennummer",
          not re.search(r"\b(?=(?:[A-Z]*\d){3})(?=(?:\d*[A-Z]){3})[A-Z0-9]{12,}\b", text) and "PRUEF01" in text)


def teil_c() -> None:
    import _haus_speicher_nachrechnen as N
    with gzip.open(LESUNG, "rt", encoding="utf-8") as datei:
        lesung = json.load(datei)
    e = N.nachrechnen(lesung)
    h, b, a = e["H"], e["B"], e["anlage"]
    check(f"6C Nachrechnen Hausprofil: {h['wechsel']} Wechsel von Hausmittel und -profil in FOXdures Zusammenfassung (22.11.-03.12.), "
          f"{h['gleich']} gleich, {h['spaeter_geschrieben']} mit spaeter geschriebener Viertelstunde, {h['wettlauf']} im Wettlauf zweier Lesungen "
          f"(FOXdure liest Mittel und Profil getrennt), keiner unerklaert",
          h["wechsel"] >= 1500 and h["gleich"] >= h["wechsel"] - 10 and not h["abweichungen"]
          and h["gleich"] + h["spaeter_geschrieben"] + h["wettlauf"] == h["wechsel"], str(h["abweichungen"][:2]))
    check(f"6C Nachrechnen Hausprofil: in der Mitte zwischen zwei Wechseln steht FOXcores Wert noch ({h['mitte_gleich']} von {h['mitte']}; "
          f"{h['mitte_spaeter']} in der Schreibzeit der neuesten Viertelstunde), auf der Anlage dasselbe",
          h["mitte"] >= 1500 and h["mitte_gleich"] + h["mitte_spaeter"] == h["mitte"] and h["mitte_spaeter"] <= 20
          and not a["H"]["abweichungen"] and a["H"]["gleich"] + a["H"]["mit_spaeterer_zeile"] + a["H"]["wettlauf"] == a["H"]["wechsel"]
          and a["H"]["mitte_gleich"] + a["H"].get("mitte_spaeter", 0) == a["H"]["mitte"] and a["H"]["wechsel"] == h["wechsel"],
          str((h["mitte"], h["mitte_gleich"], h["mitte_spaeter"])))
    check(f"6C Nachrechnen Bilanz (Stichprobe {b['zeilen']} Takte, {b['einspeisung']} mit Einspeisung): Hausverbrauch und Einspeisung gleich",
          b["zeilen"] >= 3000 and b["gleich"] == b["zeilen"] and b["einspeisung"] >= 300, str(b["abweichungen"][:2]))
    ab_ = a["B"]
    check(f"6C Nachrechnen Bilanz auf der Anlage: {ab_['zeilen']} Takte mit FOXcores eigenen Eingaengen, jeder gleich (Haus, Einspeisung, "
          f"Netzleistung), {ab_['mit_vorlage']} davon aus der Vorlage",
          ab_["zeilen"] >= 300000 and ab_["gleich"] == ab_["zeilen"] and ab_["haus_anders_n"] == 0 and ab_["einsp_anders_n"] == 0
          and ab_["netz_anders"] == 0 and ab_["mit_vorlage"] >= 1 and ab_["einsp_wert"] >= 10000, str(ab_["haus_anders"][:2]))
    p = a["P"]
    check(f"#257 Nachrechnen Projektion: {p['geprueft']} Wechsel mit sicheren Eingaengen ganz gleich (voll um, Ueberschuss, Spitze, Klemmdecke, "
          f"Reserve), {p['ueberschuss_geprueft']} mit frischer Prognose im Ueberschuss gleich",
          p["geprueft"] >= 20 and p["gleich"] == p["geprueft"] and not p["anders"] and p["ueberschuss_geprueft"] >= 50
          and p["ueberschuss_gleich"] == p["ueberschuss_geprueft"], str(p["anders"][:2]))
    check(f"H16 Nachrechnen Speicher: Reserve und Klemmdecke aus Ladestand, Kapazitaet und Boden gleich ({p['reserve_gleich']} von {p['reserve_geprueft']}), "
          "die Abgabedecke unveraendert durch", p["reserve_geprueft"] >= 500 and p["reserve_gleich"] == p["reserve_geprueft"]
          and p["decke_gleich"] == p["decke_geprueft"] >= 500, str(p["reserve_anders"][:2]))
    text = json.dumps(lesung)
    check("6C die Lesung traegt keine Stundenkurve, keinen Standort, keine Seriennummer (Speicher nur als Rolle)",
          all(v not in text for v in ('"hours"', '"latitude"', '"longitude"', "open-meteo", "zendure_api_token"))
          and not re.search(r"\b(?=(?:[A-Za-z]*\d){3})(?=(?:\d*[A-Za-z]){3})[A-Z0-9]{12,}\b", text) and "speicher_1" in text)


def main() -> int:
    teil_a()
    if not _pfad.OEFFENTLICH:  # Gegenprobe und Nachrechnen mit echten Zustaenden bleiben privat (Stufe 6c)
        teil_b()
        if not SCHNELL:
            teil_c()
    print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
