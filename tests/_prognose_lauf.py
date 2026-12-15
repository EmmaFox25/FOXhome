"""Gemeinsamer Treiber fuer Baustein 6b (FOXsun, FOXcores Solarprognose): FOXhomes Kern aus denselben Eingaben, die FOXcores
ha_forecast bekommt, und die Form, in der beide verglichen werden.

Genutzt von tests/test_prognose.py (gespeicherte Faelle, ohne FOXcore). Bis Stufe 2 der Gliederung (09.12.2026) auch von
werkzeuge/prognose_gegenprobe.py (FOXcores Code daneben); das Werkzeug ist in Rente (zuletzt im Commit 1267de7).

Die Antworten von Open-Meteo sind erzeugt, nie echt: `antwort(welt_saat, ref)` baut aus einer kurzen Kennung (Flaeche "Neigung/Azimut",
Zone, Tag, Modelllauf, Art) eine Antwort in Open-Meteos Form - vier Tage Stundenwerte (global_tilted_irradiance, diffuse_radiation) in
Ortszeit, mit Zeitumstellung, Wolken und auf Wunsch kaputten Stellen. Kein Standort steht darin; die Faelle tragen nur erfundene
Koordinaten (im Meer, nie die der Anlage).

Ein Fall als dict: name, zone (HA), welt (saat ...), standort (FOXcores Ausgabe wird vor dem Vergleich auf 0,01 Grad gerundet, weil
FOXhome den Standort so weitergibt), schritte. Ein Schritt:
  art "takt"    t, neu (Neustart: neue Instanzen), optionen (wenn geaendert), zustaende (wenn geaendert), antworten je Flaeche
                (ref oder {"fehler": [Klasse, Text]}) oder None (Entitaetenpfad), erwartet (FOXcores Antwort: Pruefsumme, Kurzform)
  art "plan"    t, neu, optionen, plan_antworten, heute_antworten, plan_jetzt, heute_jetzt, plan_alter_s, heute_alter_s, abrufe,
                dauer_s, lernfaktor (Wert oder {"_wirft": Text}), erwartet
  art "lernen"  now, tage (Zeilen der Prognose je Tag), lern_optionen und lern_modified_at (der Eintrag fuer den Stichtag), erwartet
  art "dienst"  fn, args, erwartet
  art "falsch"  wie "takt"/"plan", aber auf der falschen Instanz (Riegel #296), erwartet
"""

from __future__ import annotations

import copy
import hashlib
import importlib
import json
import math
import os
import random
import sqlite3
import sys
import types
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pfad  # noqa: E402
try:  # privat seit Stufe 6d: FOXhomes neue Texte auf FOXcores Wortlaut, nur fuer die Gegenproben (tests/_wortlaut_foxcore.py)
    from _wortlaut_foxcore import wie_foxcore  # noqa: E402
except ImportError:  # oeffentlich: dort laufen keine Gegenproben mit FOXcores Antworten
    def wie_foxcore(x):
        return x

K = _pfad.kern_modul("prognose")
KA = _pfad.kern_modul("prognose_anzeige")
VA = importlib.import_module("custom_components.foxhome.verlauf_ablage")

UTC = timezone.utc
ERZEUGER = 3  # Fassung des Erzeugers der Antworten; aendert sie sich, gehoeren die Faelle neu geschrieben
PROGNOSE_KEYS = [s.key for s in KA.SENSOREN if s.koordinator == KA.PROGNOSE]
PLAN_KEYS = [s.key for s in KA.SENSOREN if s.koordinator == KA.PLAN]


# ----------------------------------------------------------------------------------------------------------------------
# Vergleichsform
# ----------------------------------------------------------------------------------------------------------------------
def kanon(x: Any) -> Any:
    """Vergleichsform: Zahlen exakt (repr, int und float getrennt), Reihenfolge der Schluessel zaehlt mit."""
    if isinstance(x, bool) or x is None or isinstance(x, str):
        return x
    if isinstance(x, int):
        return x
    if isinstance(x, float):
        return {"f": repr(x)}
    if isinstance(x, dict):
        return {"d": [[kanon(k), kanon(v)] for k, v in x.items()]}
    if isinstance(x, list):
        return {"l": [kanon(v) for v in x]}
    if isinstance(x, tuple):
        return {"t": [kanon(v) for v in x]}
    if isinstance(x, frozenset):
        return {"s": sorted(kanon(v) for v in x)}
    if isinstance(x, datetime):
        return {"zeit": x.isoformat()}
    return {"o": type(x).__name__, "r": repr(x)}


def summe(x: Any) -> str:
    return hashlib.sha256(json.dumps(kanon(x), separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()[:20]


def zeit(text: Optional[str]) -> Optional[datetime]:
    return None if text is None else datetime.fromisoformat(text)


# ----------------------------------------------------------------------------------------------------------------------
# HA in klein: Anbindung (hass), Zustand, Eintrag
# ----------------------------------------------------------------------------------------------------------------------
class Zustand:
    __slots__ = ("entity_id", "state", "attributes")

    def __init__(self, entity_id: str, state: Any, attributes: Optional[dict] = None) -> None:
        self.entity_id, self.state, self.attributes = entity_id, state, dict(attributes or {})


class _Zustaende:
    def __init__(self, liste: List[Zustand]) -> None:
        self.liste = liste

    def get(self, entity_id: str) -> Optional[Zustand]:
        for z in self.liste:
            if z.entity_id == entity_id:
                return z
        return None

    def async_all(self, domain: Optional[str] = None) -> List[Zustand]:
        return [z for z in self.liste if domain is None or z.entity_id.split(".", 1)[0] == domain]


class Anbindung:
    """Was ha_forecast an hass liest: config.time_zone, states.get, states.async_all("sensor")."""

    def __init__(self, zone: Any) -> None:
        self.config = types.SimpleNamespace(time_zone=zone)
        self.states = _Zustaende([])

    def zustaende_setzen(self, roh: Optional[list]) -> None:
        self.states = _Zustaende([Zustand(e, s, a) for e, s, a in (roh or [])])


class Eintrag:
    def __init__(self, options: dict, modified_at: Optional[datetime] = None) -> None:
        self.options = options
        self.modified_at = modified_at


# ----------------------------------------------------------------------------------------------------------------------
# Erzeugte Antworten von Open-Meteo
# ----------------------------------------------------------------------------------------------------------------------
def _ortszeiten(tz: ZoneInfo, tag0: date, naiv: bool) -> List[str]:
    """Stundenstempel in Ortszeit fuer vier Tage ab tag0: entlang der UTC-Stunden (Zeitumstellung: 23 bzw. 25 Stunden mit doppelter
    02:00) oder naiv 24 je Tag."""
    if naiv:
        return [f"{(tag0 + timedelta(days=d)).isoformat()}T{h:02d}:00" for d in range(4) for h in range(24)]
    start = datetime(tag0.year, tag0.month, tag0.day, tzinfo=tz).astimezone(UTC)
    ende_tag = tag0 + timedelta(days=4)
    ende = datetime(ende_tag.year, ende_tag.month, ende_tag.day, tzinfo=tz).astimezone(UTC)
    aus, t = [], start
    while t < ende:
        lok = t.astimezone(tz)
        aus.append(lok.strftime("%Y-%m-%dT%H:%M"))
        t += timedelta(hours=1)
    return aus


def antwort(welt_saat: Any, ref: dict) -> dict:
    """Eine Antwort in Open-Meteos Form aus der Kennung ref = {k: "Neigung/Azimut", tz, tag, lauf, art} (oder {fest: ...})."""
    if "fest" in ref:
        f = ref["fest"]
        hourly = {"time": list(f["time"]), "global_tilted_irradiance": list(f["gti"])}
        if f.get("dif") is not None:
            hourly["diffuse_radiation"] = list(f["dif"])
        return {"utc_offset_seconds": f.get("offset", 3600), "timezone": f.get("tz", "Europe/Berlin"),
                "hourly_units": {"time": "iso8601", "global_tilted_irradiance": "W/m²", "diffuse_radiation": "W/m²"}, "hourly": hourly}
    k, tzname, tag, lauf, art = ref["k"], ref["tz"], ref["tag"], ref["lauf"], ref.get("art", "")
    r = random.Random(f"{welt_saat}|{k}|{tzname}|{tag}|{lauf}|{art}")
    try:
        neigung, azimut = (float(x) for x in k.split("/"))
    except ValueError:
        neigung, azimut = 35.0, 0.0
    if not (math.isfinite(neigung) and math.isfinite(azimut)):
        neigung, azimut = 35.0, 0.0
    tz = ZoneInfo(tzname)
    tag0 = date.fromisoformat(tag)
    zeiten = _ortszeiten(tz, tag0, art == "naiv")
    tag_wolke = {}
    gti, dif = [], []
    for z in zeiten:
        d, hh = z.split("T")
        h = int(hh[:2])
        if d not in tag_wolke:
            tag_wolke[d] = r.uniform(0.15, 1.0)
        doy = date.fromisoformat(d).timetuple().tm_yday
        laenge = 12.0 + 4.0 * math.sin(2 * math.pi * (doy - 80) / 365.0)
        auf = 12.5 - laenge / 2 + azimut / 90.0 * 0.8
        ab = 12.5 + laenge / 2 + azimut / 90.0 * 0.8
        hm = h - 0.5
        sonne = math.sin(math.pi * (hm - auf) / (ab - auf)) if auf < hm < ab else 0.0
        hoehe = 0.35 + 0.65 * math.sin(2 * math.pi * (doy - 80) / 365.0 + math.pi / 2) * 0.5 + 0.3
        amp = 820.0 * hoehe * (0.55 + 0.45 * math.cos(math.radians(neigung - 35.0))) * (1.0 - min(abs(azimut), 180.0) / 400.0)
        wolke = max(0.05, min(1.0, tag_wolke[d] + r.uniform(-0.25, 0.25)))
        g = round(max(0.0, amp * sonne * wolke), 1)
        gti.append(g)
        dif.append(round(g * r.uniform(0.25, 0.95) + (r.uniform(0, 8) if g > 0 else 0.0), 1))
    hourly: dict = {"time": zeiten, "global_tilted_irradiance": gti, "diffuse_radiation": dif}
    aus = {"latitude": 0.0, "longitude": 0.0, "generationtime_ms": round(r.uniform(0.05, 1.5), 3),
           "utc_offset_seconds": int(datetime(tag0.year, tag0.month, tag0.day, 12, tzinfo=tz).utcoffset().total_seconds()),
           "timezone": tzname, "timezone_abbreviation": "GMT", "elevation": 0.0,
           "hourly_units": {"time": "iso8601", "global_tilted_irradiance": "W/m²", "diffuse_radiation": "W/m²"}, "hourly": hourly}
    n = len(zeiten)
    if art == "ohne_diffus":
        del hourly["diffuse_radiation"]
    elif art == "diffus_kurz":
        hourly["diffuse_radiation"] = dif[: n // 2]
    elif art == "gti_kurz":
        hourly["global_tilted_irradiance"] = gti[: n - 30]
    elif art == "nullen":
        for i in r.sample(range(n), 12):
            (gti if r.random() < 0.5 else dif)[i] = None
    elif art == "texte":
        for i in r.sample(range(n), 10):
            gti[i] = r.choice(["12,5", "abc", "", " 40 ", "nan", "inf", "-5", "1e2", "unknown"])
    elif art == "negativ":
        for i in r.sample(range(n), 8):
            gti[i] = -abs(gti[i]) - 1.0
            dif[i] = -3.0
    elif art == "ohne_hourly":
        del aus["hourly"]
    elif art == "hourly_liste":
        aus["hourly"] = [1, 2, 3]
    elif art == "zeit_kaputt":
        for i in r.sample(range(1, n), 6):
            zeiten[i] = r.choice(["", "2026-13-01", "T12:00", 1234, None, "2026-12-02 12:00", "xxxxTyy"])
    elif art == "ohne_tz":
        del aus["timezone"]
        aus["hourly_units"] = ["kaputt"]
    elif art == "leer":
        hourly["time"], hourly["global_tilted_irradiance"], hourly["diffuse_radiation"] = [], [], []
    elif art == "zeit_keine_liste":
        hourly["time"] = "2026-12-02T00:00"
    return aus


def fehler_aus(spec: list) -> BaseException:
    """Die Ausnahme eines Abrufs aus [Klasse, Text], wie FOXcores Abruf sie warf."""
    klasse, text = spec
    typ = {"RuntimeError": RuntimeError, "ValueError": ValueError, "OSError": OSError, "TimeoutError": TimeoutError}.get(klasse, RuntimeError)
    return typ(text)


def antworten_aus(welt_saat: Any, refs: Optional[list]) -> list:
    """Je Flaeche die Antwort (dict), die Ausnahme oder einen Platzhalter fuer eine Flaeche hinter dem ersten Fehler.
    Gleiche Kennungen geben dasselbe Objekt (FOXcore: eine Antwort je verschiedener URL)."""
    zwischen: Dict[str, Any] = {}
    aus = []
    for ref in refs or []:
        if ref is None:
            aus.append({})
        elif "fehler" in ref:
            schluessel = "F" + json.dumps(ref["fehler"])
            if schluessel not in zwischen:
                zwischen[schluessel] = fehler_aus(ref["fehler"])
            aus.append(zwischen[schluessel])
        else:
            schluessel = json.dumps(ref, sort_keys=True)
            if schluessel not in zwischen:
                zwischen[schluessel] = antwort(welt_saat, ref)
            aus.append(zwischen[schluessel])
    return aus


# ----------------------------------------------------------------------------------------------------------------------
# FOXhomes Seite eines Falls
# ----------------------------------------------------------------------------------------------------------------------
def ausnahme(e: BaseException) -> list:
    return [type(e).__name__, str(e)]


def sensoren(keys: List[str], daten: Any) -> list:
    return [[k, KA.wert(k, daten), KA.attribute(k, daten)] for k in keys]


def lernfaktor_leser(spec: Any):
    """Der Leser des Lernfaktors fuer die Plan-Instanz (FOXcore: aus FOXdures Zusammenfassung)."""
    if isinstance(spec, dict) and spec.get("_kein_leser"):
        return None
    if isinstance(spec, dict) and "_wirft" in spec:
        def wirft():
            raise RuntimeError(spec["_wirft"])
        return wirft
    return lambda: spec


def tage_ablage(ordner: str, name: str, zeilen: list) -> Any:
    """Die Prognose je Tag in einer eigenen Datei FOXhomes (verlauf_ablage, Baustein 6a), Zeilen roh eingetragen."""
    pfad = os.path.join(ordner, name + ".db")
    if os.path.exists(pfad):
        os.remove(pfad)
    ablage = VA.FoxcoreHistoryStore(pfad)
    ablage._connect().close()
    con = sqlite3.connect(pfad)
    try:
        for z in zeilen:
            con.execute("INSERT OR REPLACE INTO solar_forecast_daily (date, forecast_kwh, forecast_at_utc, actual_kwh, actual_at_utc) "
                        "VALUES (?, ?, ?, ?, ?)", z)
        con.commit()
    finally:
        con.close()
    return ablage


class FoxhomeLauf:
    """FOXhomes Kern durch die Schritte eines Falls; je Schritt dieselbe Vergleichsform wie FOXcores Seite im Werkzeug."""

    def __init__(self, fall: dict, ordner: str) -> None:
        self.fall, self.ordner = fall, ordner
        self.hass = Anbindung(fall["zone"])
        self.eintrag = Eintrag({})
        self.echt = None
        self.plan = None
        self.lern = None
        self.nr = 0

    def _neu(self) -> None:
        self.echt = K.HomeAssistantSolarForecast(self.hass, self.eintrag)
        self.plan = K.HomeAssistantSolarForecast(self.hass, self.eintrag, plan=True, lernfaktor_lesen=lambda: self.lern,
                                                 takt_s=KA.PLAN_TAKT_S)

    def schritt(self, s: dict) -> Any:
        self.nr += 1
        art = s["art"]
        if "optionen" in s:
            self.eintrag.options = s["optionen"]
        if "zustaende" in s:
            self.hass.zustaende_setzen(s["zustaende"])
        if s.get("neu") or self.echt is None:
            self._neu()
        if art == "takt":
            antw = antworten_aus(self.fall["welt"]["saat"], s.get("antworten"))
            try:
                daten, fehler = self.echt.takt(antw, zeit(s["t"])), None
            except Exception as e:  # noqa: BLE001 - die Ausnahme ist Teil der Antwort
                daten, fehler = None, ausnahme(e)
            return {"daten": daten, "fehler": fehler, "last": self.echt.last_forecast, "anzeige": self.echt._display_days,
                    "sensoren": None if fehler else sensoren(PROGNOSE_KEYS, daten)}
        if art == "plan":
            spec = s.get("lernfaktor")
            leser = lernfaktor_leser(spec)
            self.plan._lernfaktor_lesen = leser
            saat = self.fall["welt"]["saat"]
            eingang = K.PlanRunde(plan_antworten=antworten_aus(saat, s.get("plan_antworten")), plan_jetzt=zeit(s.get("plan_jetzt")),
                                  heute_antworten=antworten_aus(saat, s.get("heute_antworten")), heute_jetzt=zeit(s.get("heute_jetzt")),
                                  plan_alter_s=s.get("plan_alter_s"), heute_alter_s=s.get("heute_alter_s"), abrufe=s.get("abrufe"),
                                  dauer_s=s.get("dauer_s"))
            try:
                daten, fehler = self.plan.plan_takt(eingang), None
            except Exception as e:  # noqa: BLE001
                daten, fehler = None, ausnahme(e)
            return {"daten": daten, "fehler": fehler, "last": self.plan.last_forecast,
                    "sensoren": None if fehler else sensoren(PLAN_KEYS, daten)}
        if art == "falsch":
            try:
                if s["wie"] == "takt_auf_plan":
                    self.plan.takt(antworten_aus(self.fall["welt"]["saat"], s.get("antworten")), zeit(s["t"]))
                else:
                    self.echt.plan_takt(K.PlanRunde(plan_jetzt=zeit(s["t"])))
                fehler = None
            except Exception as e:  # noqa: BLE001
                fehler = ausnahme(e)
            return {"fehler": fehler, "last_echt": self.echt.last_forecast, "last_plan": self.plan.last_forecast}
        if art == "lernen":
            ablage = tage_ablage(self.ordner, f"lernen_{self.nr}", s["tage"])
            eintrag = Eintrag(s.get("lern_optionen") or {}, zeit(s.get("lern_modified_at")))
            return {"ergebnis": KA.solar_lernfaktor(ablage, eintrag, zeit(s["now"]))}
        if art == "dienst":
            fn = getattr(K, s["fn"])
            args = [zeit(a["_zeit"]) if isinstance(a, dict) and "_zeit" in a else copy.deepcopy(a) for a in s["args"]]
            try:
                return {"ergebnis": fn(*args, **copy.deepcopy(s.get("kwargs") or {}))}
            except Exception as e:  # noqa: BLE001
                return {"fehler": ausnahme(e)}
        raise ValueError(art)


def fall_fahren(fall: dict, ordner: str) -> tuple:
    """Faehrt FOXhome durch den Fall und vergleicht jede Antwort mit FOXcores gespeicherter (Pruefsumme). (Schritte, Abweichung)."""
    lauf = FoxhomeLauf(fall, ordner)
    for i, s in enumerate(fall["schritte"]):
        try:
            ist = summe(wie_foxcore(lauf.schritt(s)))
        except Exception as e:  # noqa: BLE001 - ein Absturz ist eine Abweichung, kein Abbruch der Suite
            return i, f"Schritt {i} ({s['art']} {s.get('t') or s.get('now') or s.get('fn')}): Absturz {type(e).__name__}: {e}"
        if ist != s["erwartet"]["h"]:
            return i, f"Schritt {i} ({s['art']} {s.get('t') or s.get('now') or s.get('fn')}): FOXhome {ist}, FOXcore {s['erwartet']['h']} " \
                      f"(FOXcore kurz: {json.dumps(s['erwartet'].get('kurz'), ensure_ascii=False)[:300]})"
    return len(fall["schritte"]), None


def kurzform(art: str, aus: dict) -> Any:
    """Was ein Fall zur Lesbarkeit neben der Pruefsumme festhaelt: die Werte der Sensoren bzw. das Ergebnis, ohne Attribute."""
    if art in ("takt", "plan"):
        return {"fehler": aus.get("fehler"), "werte": None if aus.get("sensoren") is None else [[k, kanon(w)] for k, w, _ in aus["sensoren"]]}
    if art == "lernen":
        e = aus["ergebnis"]
        return {k: kanon(e.get(k)) for k in ("korrektur", "tage", "im_rahmen")}
    if art == "falsch":
        return {"fehler": aus.get("fehler")}
    return {"fehler": aus.get("fehler")} if "fehler" in aus else {"ergebnis": kanon(aus.get("ergebnis"))}
