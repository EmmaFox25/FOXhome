"""Nachrechnen Baustein 6b (Stufe 2): FOXhomes FOXsun gegen das, was FOXcore auf der Anlage festhielt (Lesung aus
werkzeuge/prognose_recorder.py: HAs Recorder 10 Tage, FOXcores Prognose je Tag seit 21.08., FOXcores Einstellungen ohne Standort).
Das Werkzeug der Lesung ist seit Stufe 2e der Gliederung in Rente (zuletzt im Commit 3e04fe3); die Lesung bleibt.

Open-Meteos Antworten haelt niemand fest (FOXcore nur 30 min im Speicher), die Stundenkurven verlassen die Anlage nicht. Nachgerechnet
wird deshalb alles, was sich aus dem Festgehaltenen rechnen laesst, mit FOXhomes Kern:
  E  die Einstellung: FOXcores veroeffentlichte Einstellung (hoechste Stunde heute, Solar-Plan) aus den Optionen mit _forecast_config
     und plan_forecast_config;
  T  die vier Tagessensoren: das Totband (#276) an jedem Wechsel (gleicher Tag: gleiches Dict oder mindestens 0,5 kWh), die
     Uebernahme zur Taktzeit, der Halte-Speicher je Datum ueber den Tageswechsel und Neustarts, die Fehlerzeilen (dann zeigt FOXcore die
     frische Kurve ohne Totband), die Form jedes Tages (Stunden, Spitze aus der Stundenkurve, Summen), der Wert des Sensors;
  P  der Solar-Plan: jede Zusammenfassung mit plan_zusammenfassung aus ihren eigenen Tageswerten, die vier Plan-Sensoren, der
     Lernfaktor darin gegen FOXdures;
  L  der Lernfaktor: jeder Wechsel in FOXdures solar_lernfaktor mit solar_lernfaktor ueber die Prognose je Tag, so wie sie zu dem
     Zeitpunkt in FOXcores Datei stand;
  M  die Morgenprognose (#241) gegen die Anzeige: im Recorder je Tag, aus der Langzeitstatistik seit dem 21.08.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

import _prognose_lauf as L

K, KA = L.K, L.KA
UTC = timezone.utc
TAGE_SENSOREN = ("heute", "morgen", "uebermorgen", "in_3_tagen")
PLATZHALTER = (12.34, 56.78)  # erfundener Standort fuer "gesetzt" (die Lesung kennt den echten nicht)
PLAN_SENSOREN = {"plan_heute": (0, "plan_kwh", 2), "plan_morgen": (1, "plan_kwh", 2), "plan_mehrertrag": (0, "differenz_kwh", 2),
                 "plan_beste_stunde": (0, "plan_peak_w", 1)}
TAG_FELDER = ("date", "plan_kwh", "ist_kwh", "differenz_kwh", "differenz_prozent", "plan_peak_w", "ist_peak_w", "flaechen_kwh")
ORT = {"latitude", "longitude", "location_name", "location_query", "timezone"}


def ts_zeit(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, UTC)


def utc(text: str) -> datetime:
    """Eine Zeit aus recorder_runs (UTC, ohne Versatz) oder mit Versatz."""
    d = datetime.fromisoformat(text)
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def optionen_aus(einst: dict) -> dict:
    """FOXcores Optionen aus der Lesung; ein gesetzter Standort wird ein erfundener (die Rechnung braucht nur, dass es ihn gibt)."""
    sf = dict(einst["solar_forecast"])
    ort = sf.pop("ort", {})
    if ort.get("breite") == "gesetzt":
        sf["latitude"] = PLATZHALTER[0]
    if ort.get("laenge") == "gesetzt":
        sf["longitude"] = PLATZHALTER[1]
    o = {"solar_forecast": sf, "solar_forecast_plan": dict(einst["solar_forecast_plan"])}
    for k in ("solar_forecast_geaendert_at", "solar_forecast_plan_geaendert_at"):
        if einst.get(k) is not None:
            o[k] = einst[k]
    return o


def _gleich(a: Any, b: Any) -> bool:
    return L.kanon(a) == L.kanon(b)


def _gueltig(zeilen: list, ts: float, spiel: float = 1.0):
    """Die zuletzt geschriebene Zeile bis ts (+ Spiel): der Zustand zu diesem Zeitpunkt."""
    aus = None
    for z in zeilen:
        if z[0] <= ts + spiel:
            aus = z
        else:
            break
    return aus


def nachrechnen(lesung: dict) -> Dict[str, Any]:
    zone = ZoneInfo(lesung["zone"])
    zst = lesung["zustaende"]
    von, bis = datetime.fromisoformat(lesung["von"]).timestamp(), datetime.fromisoformat(lesung["bis"]).timestamp()
    # Neustarts: HAs Laeufe (recorder_runs, UTC ohne Versatz) und ein Neuladen FOXcores ohne HA-Neustart. Beim Herunterfahren schreibt
    # FOXdures Sensor eine Zeile ohne Attribute (auf der Anlage 15 bis 35 s vor dem neuen Lauf); eine solche Zeile fern jedem Neustart
    # von HA hiesse: FOXcore wurde neu geladen (auf der Anlage keine). Danach sind FOXsuns Instanzen neu: Halte-Speicher leer.
    ha_starts = sorted(utc(l[0]).timestamp() for l in lesung["laeufe"] if l[0])
    neu_geladen = [ts for ts, w in lesung["lernfaktor"] if w is None and not any(abs(ts - s) < 300 for s in ha_starts)]
    starts = sorted(ha_starts + neu_geladen)
    erg: Dict[str, Any] = {"neustarts": {"ha": [s for s in ha_starts if von <= s <= bis], "foxcore": neu_geladen}}

    # ------------------------------------------------------------------------------------------------------------------
    # E: die Einstellung
    # ------------------------------------------------------------------------------------------------------------------
    opt = optionen_aus(lesung["einstellungen"])
    eintrag = L.Eintrag(opt)
    cfg = K._forecast_config(eintrag)
    pub = {k: v for k, v in K._public_forecast_config(cfg).items() if k not in ORT}
    e_abw = []
    for z in zst["peak"]:
        x = z[3] or {}
        anders = [k for k in pub if k not in x or not _gleich(x.get(k), pub[k])]
        if anders:
            e_abw.append({"ts": z[0], "anders": anders})
    pcfg = K.plan_forecast_config(eintrag)
    ppub = {k: v for k, v in K._plan_snapshot(pcfg, {})["config"].items() if k not in ORT}
    p_abw = []
    for z in zst["plan_status"]:
        x = z[3] or {}
        anders = [k for k in ppub if k not in x or not _gleich(x.get(k), ppub[k])]
        if anders:
            p_abw.append({"ts": z[0], "anders": anders})
    erg["einstellung"] = {"peak_zeilen": len(zst["peak"]), "peak_abweichungen": e_abw, "plan_zeilen": len(zst["plan_status"]),
                          "plan_abweichungen": p_abw, "konfiguriert": cfg.get("configured"), "flaechen": len(cfg.get("surfaces") or []),
                          "plan_flaechen": len(pcfg.get("surfaces") or [])}

    # ------------------------------------------------------------------------------------------------------------------
    # T: die vier Tagessensoren
    # ------------------------------------------------------------------------------------------------------------------
    peak = zst["peak"]

    def fehler_zu(ts: float) -> bool:
        z = _gueltig(peak, ts)
        return bool(z and (z[3] or {}).get("api_error"))

    alle = sorted(((z[0], name, z) for name in TAGE_SENSOREN for z in zst[name]), key=lambda x: (x[0], TAGE_SENSOREN.index(x[1])))
    t: Dict[str, Any] = {"zeilen": {n: len(zst[n]) for n in TAGE_SENSOREN}, "anzeige": 0, "frisch": 0, "leer": 0, "art_passt": 0,
                         "art_falsch": [], "uebernahmen": 0, "totband_ok": 0, "erste_nach_neustart": 0, "erste_des_tages": 0,
                         "gehalten_gleich": 0, "gehalten_anders": [], "taktzeit_ok": 0, "taktzeit_falsch": [], "verletzungen": [],
                         "stunden": {n: {} for n in TAGE_SENSOREN}, "spitze_ok": 0, "spitze_falsch": [], "summe_ok": 0, "summe_falsch": [],
                         "wert_ok": 0, "wert_falsch": [], "tageswechsel": 0}
    gehalten: Dict[str, tuple] = {}
    letztes_datum: Dict[str, Any] = {}
    for ts, name, z in alle:
        x = z[3] or {}
        datum = x.get("date")
        if datum is None:
            t["leer"] += 1
            continue
        art = "anzeige" if x.get("display_adopted_at") else "frisch"
        t[art] += 1
        if (art == "frisch") == fehler_zu(ts):
            t["art_passt"] += 1
        else:
            t["art_falsch"].append({"ts": ts, "sensor": name, "art": art})
        # Form des Tages (Merge: Spitze aus der Stundenkurve, Summen aus gerundeten Flaechenstunden)
        n = x.get("n_stunden")
        t["stunden"][name][str(n)] = t["stunden"][name].get(str(n), 0) + 1
        if x.get("peak_power_w") == x.get("max_stunde_w"):
            t["spitze_ok"] += 1
        else:
            t["spitze_falsch"].append({"ts": ts, "sensor": name, "peak": x.get("peak_power_w"), "max": x.get("max_stunde_w")})
        nfl = max(1, len(x.get("flaechen") or []))
        grenze = 0.0005 * (n or 0) * nfl + 0.0005
        fl_summe = sum(f[1] for f in x.get("flaechen") or [])
        if abs(float(x.get("energy_kwh") or 0) - x.get("summe_stunden_kwh", 0)) <= grenze and abs(float(x.get("energy_kwh") or 0) - fl_summe) <= grenze:
            t["summe_ok"] += 1
        else:
            t["summe_falsch"].append({"ts": ts, "sensor": name, "tag": x.get("energy_kwh"), "stunden": x.get("summe_stunden_kwh"), "flaechen": fl_summe})
        # Wert des Sensors: round(energy_kwh, 2)
        try:
            wert_ok = float(z[2]) == round(float(x.get("energy_kwh")), 2)
        except (TypeError, ValueError):
            wert_ok = False
        if wert_ok:
            t["wert_ok"] += 1
        else:
            t["wert_falsch"].append({"ts": ts, "sensor": name, "zustand": z[2], "energy_kwh": x.get("energy_kwh")})
        if letztes_datum.get(name) not in (None, datum):
            t["tageswechsel"] += 1
        letztes_datum[name] = datum
        if art != "anzeige":
            continue
        vor = gehalten.get(datum)
        neustart = vor is not None and any(vor[0] < s <= ts for s in starts)
        uebernommen = vor is None or vor[1].get("display_adopted_at") != x.get("display_adopted_at")
        if uebernommen:
            t["uebernahmen"] += 1
            wann = datetime.fromisoformat(x["display_adopted_at"]).timestamp()
            # Die Zeile folgt dem Takt; nach einem Start schreibt der Sensor seine erste Zeile erst, wenn er angelegt ist (der erste Lauf
            # des Koordinators kommt davor, Memory nachrechnen-wie-ha Punkt 6) - dann bis 60 s spaeter.
            erster = vor is None or neustart
            start_davor = any(0 <= wann - s_ <= 120 for s_ in starts)
            if -0.5 <= ts - wann <= 2.0 or (erster and start_davor and 0 <= ts - wann <= 60.0):
                t["taktzeit_ok"] += 1
            else:
                t["taktzeit_falsch"].append({"ts": ts, "sensor": name, "uebernommen": x["display_adopted_at"]})
            if vor is None:
                t["erste_des_tages"] += 1
            elif neustart:
                t["erste_nach_neustart"] += 1
            elif abs(float(x["energy_kwh"]) - float(vor[1]["energy_kwh"])) >= K.FORECAST_DISPLAY_DEADBAND_KWH:
                t["totband_ok"] += 1
            else:
                t["verletzungen"].append({"ts": ts, "sensor": name, "datum": datum, "vorher": vor[1]["energy_kwh"], "jetzt": x["energy_kwh"]})
        else:
            felder = ("energy_kwh", "peak_power_w", "summe_stunden_kwh", "summe_stunden_w", "flaechen", "n_stunden")
            if all(_gleich(x.get(f), vor[1].get(f)) for f in felder):
                t["gehalten_gleich"] += 1
            else:
                t["gehalten_anders"].append({"ts": ts, "sensor": name, "datum": datum})
        gehalten[datum] = (ts, x)
    # die hoechste Stunde heute: Wert = round(peak_power_w der Prognose heute, 1)
    heute = zst["heute"]
    pk_ok, pk_falsch = 0, []
    for z in peak:
        h = _gueltig(heute, z[0])
        soll = None if h is None else K._round((h[3] or {}).get("peak_power_w"), 1)
        try:
            ist = float(z[2])
        except (TypeError, ValueError):
            ist = None
        if soll is not None and ist == soll:
            pk_ok += 1
        else:
            pk_falsch.append({"ts": z[0], "zustand": z[2], "soll": soll})
    t["peak_ok"], t["peak_falsch"] = pk_ok, pk_falsch
    erg["tage"] = t

    # ------------------------------------------------------------------------------------------------------------------
    # L: der Lernfaktor
    # ------------------------------------------------------------------------------------------------------------------
    ordner = tempfile.mkdtemp(prefix="prognose_nachrechnen_")
    try:
        lf: Dict[str, Any] = {"wechsel": len(lesung["lernfaktor"]), "gleich": 0, "start_ohne": 0, "abweichungen": []}
        lern_eintrag = L.Eintrag({"solar_forecast_geaendert_at": lesung["einstellungen"].get("solar_forecast_geaendert_at")},
                                 L.zeit(lesung["einstellungen"].get("modified_at")))
        for i, (ts, wert) in enumerate(lesung["lernfaktor"]):
            if wert is None:
                lf["start_ohne"] += 1
                continue
            jetzt = ts_zeit(ts)
            zeilen = []
            for d, f, fa, a, aa in lesung["tage"]:
                sichtbar_f = fa is not None and datetime.fromisoformat(fa).timestamp() <= ts
                sichtbar_a = aa is not None and datetime.fromisoformat(aa).timestamp() <= ts
                if sichtbar_f or sichtbar_a:
                    zeilen.append([d, f if sichtbar_f else None, fa if sichtbar_f else None, a if sichtbar_a else None, aa if sichtbar_a else None])
            ablage = L.tage_ablage(ordner, f"lf_{i}", zeilen)
            ist = KA.solar_lernfaktor(ablage, lern_eintrag, jetzt)
            if _gleich(ist, wert):
                lf["gleich"] += 1
            else:
                lf["abweichungen"].append({"ts": ts, "foxcore": wert, "foxhome": ist})
        # Verlauf seit dem 21.08. (nur zur Einordnung: je Tag um 12:00 UTC, mit dem heutigen Stichtag)
        verlauf = {}
        if lesung["tage"]:
            d0 = datetime.fromisoformat(lesung["tage"][0][0] + "T12:00:00+00:00")
            ende = datetime.fromisoformat(lesung["bis"])
            k = 0
            while d0 <= ende:
                ts = d0.timestamp()
                zeilen = [[d, f if fa and datetime.fromisoformat(fa).timestamp() <= ts else None, fa, a if aa and datetime.fromisoformat(aa).timestamp() <= ts else None, aa]
                          for d, f, fa, a, aa in lesung["tage"]]
                r = KA.solar_lernfaktor(L.tage_ablage(ordner, f"v_{k}", zeilen), lern_eintrag, d0)
                verlauf[d0.date().isoformat()] = [r.get("korrektur"), r.get("tage"), r.get("im_rahmen")]
                d0 += timedelta(days=1)
                k += 1
        lf["verlauf"] = verlauf
        erg["lernfaktor"] = lf
    finally:
        shutil.rmtree(ordner, ignore_errors=True)

    # ------------------------------------------------------------------------------------------------------------------
    # P: der Solar-Plan
    # ------------------------------------------------------------------------------------------------------------------
    p: Dict[str, Any] = {"zeilen": len(zst["plan_status"]), "aktiv": 0, "aus": 0, "gleich": 0, "abweichungen": [], "lern_gleich": 0,
                         "lern_abweichungen": [], "sensoren_gleich": 0, "sensoren_abweichungen": [], "takt_s": set()}
    lern_wechsel = lesung["lernfaktor"]
    for z in zst["plan_status"]:
        x = z[3] or {}
        p["takt_s"].add(x.get("takt_s"))
        if x.get("plan_aktiv"):
            p["aktiv"] += 1
            tage = x.get("tage") or []
            plan_fc = {"days": [{"date": d["date"], "energy_kwh": d["plan_kwh"], "peak_power_w": d["plan_peak_w"],
                                 "surfaces": [{"id": f["id"], "name": f["name"], "color": f["color"], "hours": [{"hour": 0, "energy_kwh": f["kwh"]}]}
                                              for f in d.get("flaechen_kwh") or []]} for d in tage],
                       "fetched_at": x.get("plan_abgerufen_at")}
            ist_fc = {} if x.get("ist_abgerufen_at") is None else {
                "days": [{"date": d["date"], "energy_kwh": d["ist_kwh"], "peak_power_w": d["ist_peak_w"]} for d in tage if d.get("ist_kwh") is not None],
                "fetched_at": x.get("ist_abgerufen_at")}
            lfx = x.get("lernfaktor") or {}
            soll = K.plan_zusammenfassung(plan_fc, ist_fc, {"installiert_wp": x.get("installiert_wp"), "ist_installiert_wp": x.get("ist_installiert_wp")},
                                          {k: lfx.get(k) for k in ("korrektur", "tage", "im_rahmen", "wirkt")}, takt_s=x.get("takt_s"),
                                          plan_antwort_alter_s=x.get("plan_antwort_alter_s"), ist_antwort_alter_s=x.get("ist_antwort_alter_s"),
                                          ist_grund=x.get("ist_grund") or "", runde_abrufe=x.get("runde_abrufe"), runde_dauer_s=x.get("runde_dauer_s"))
        else:
            p["aus"] += 1
            soll = K.plan_aus_zusammenfassung(pcfg, grund=x.get("grund") or "", takt_s=x.get("takt_s"))
        anders = []
        for k, v in soll.items():
            if k == "plan_stunden":
                continue
            if k == "tage":
                ist_tage = [{f: d.get(f) for f in TAG_FELDER if f in d} for d in x.get("tage") or []]
                if not _gleich(ist_tage, [{f: d.get(f) for f in TAG_FELDER} for d in v]):
                    anders.append(k)
            # 0.22.3: die Lesung ist von davor; die Quelle des Lernfaktors (und jeder neue Text) in FOXcores Wortlaut
            elif not _gleich(x.get(k), L.wie_foxcore(v)):
                anders.append(k)
        if anders:
            p["abweichungen"].append({"ts": z[0], "felder": anders})
        else:
            p["gleich"] += 1
        # Lernfaktor im Plan = FOXdures zur Zeit der Plan-Runde
        if x.get("plan_aktiv"):
            fd = _gueltig(lern_wechsel, z[0], spiel=0.0)
            fdw = (fd[1] if fd else None) or {}
            lfx = x.get("lernfaktor") or {}
            if all(_gleich(lfx.get(k), fdw.get(k, False if k == "wirkt" else None)) for k in ("korrektur", "tage", "im_rahmen", "wirkt")):
                p["lern_gleich"] += 1
            else:
                p["lern_abweichungen"].append({"ts": z[0], "plan": {k: lfx.get(k) for k in ("korrektur", "tage")},
                                               "foxdure": {k: fdw.get(k) for k in ("korrektur", "tage")}})
    status = zst["plan_status"]
    for name, (i, feld, stellen) in PLAN_SENSOREN.items():
        for z in zst[name]:
            st = _gueltig(status, z[0])
            tage = ((st[3] or {}).get("tage") or []) if st else []
            tag = tage[i] if i < len(tage) else {}
            soll_wert = K._round(tag.get(feld), stellen) if tag else None
            try:
                ist_wert = float(z[2])
            except (TypeError, ValueError):
                ist_wert = None
            x = z[3] or {}
            attrs_ok = _gleich({f: x.get(f) for f in TAG_FELDER if f in x}, {f: tag.get(f) for f in TAG_FELDER if f in tag})
            if ist_wert == soll_wert and attrs_ok:
                p["sensoren_gleich"] += 1
            else:
                p["sensoren_abweichungen"].append({"ts": z[0], "sensor": name, "zustand": z[2], "soll": soll_wert, "attribute": attrs_ok})
    p["takt_s"] = sorted(v for v in p["takt_s"] if v is not None)
    erg["plan"] = p

    # ------------------------------------------------------------------------------------------------------------------
    # M: Morgenprognose (FOXcores frische Kurve um 06:15) gegen die Anzeige
    # ------------------------------------------------------------------------------------------------------------------
    m: Dict[str, Any] = {"recorder_tage": 0, "frisch_gleich": 0, "im_totband": 0, "verletzungen": [], "statistik_tage": 0, "statistik_ok": 0,
                         "statistik_unklar": 0, "statistik_verletzungen": [], "ohne_morgen": 0}
    stat = {int(r[0]): r for r in lesung["statistik_heute"]}
    for d, f, fa, a, aa in lesung["tage"]:
        if f is None or fa is None:
            m["ohne_morgen"] += 1
            continue
        tf = datetime.fromisoformat(fa).timestamp()
        h = _gueltig(heute, tf, spiel=0.0)
        if von <= tf <= bis and h is not None and heute and heute[0][0] <= tf:
            m["recorder_tage"] += 1
            x = h[3] or {}
            if x.get("date") != d:
                m["verletzungen"].append({"tag": d, "grund": "anderes Datum", "anzeige": x.get("date")})
            elif not x.get("display_adopted_at"):
                if float(x.get("energy_kwh")) == float(f):
                    m["frisch_gleich"] += 1
                else:
                    m["verletzungen"].append({"tag": d, "grund": "Fehlerzeile ungleich", "anzeige": x.get("energy_kwh"), "morgen": f})
            elif abs(float(x.get("energy_kwh")) - float(f)) < K.FORECAST_DISPLAY_DEADBAND_KWH:
                m["im_totband"] += 1
            else:
                m["verletzungen"].append({"tag": d, "grund": "ausserhalb des Totbands", "anzeige": x.get("energy_kwh"), "morgen": f})
            continue
        lok = datetime.fromisoformat(fa).astimezone(zone)
        stunde = lok.replace(minute=0, second=0, microsecond=0)
        r = stat.get(int(stunde.timestamp()))
        if r is None:
            continue
        m["statistik_tage"] += 1
        _, mittel, mn, mx = r
        if mn is None or mx is None or mn != mx:
            m["statistik_unklar"] += 1
        elif abs(float(mn) - float(f)) < K.FORECAST_DISPLAY_DEADBAND_KWH + 0.005:
            m["statistik_ok"] += 1
        else:
            m["statistik_verletzungen"].append({"tag": d, "anzeige": mn, "morgen": f})
    erg["morgen"] = m
    return erg
