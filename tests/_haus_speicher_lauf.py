"""Gemeinsames fuer Gegenprobe und Pruefungen von Baustein 6c (Haus- und Speicherzahlen): die erzeugte Welt, die exakte
Vergleichsform und FOXhomes Seite eines Falls.

Ein Fall ist eine Folge von Schritten. Jeder Schritt traegt FOXhomes Eingaben und FOXcores Antwort als Pruefsumme (dazu eine
Kurzform zum Lesen). So laufen die Faelle auch ohne FOXcore (tests/test_haus_speicher.py, Teil B).

  takt      kern/haus_speicher.zahlen: die Zeilen des Energieverlaufs (aus einer Saat erzeugt, je Schritt die bis dahin
            geschriebenen), die Prognose (aus einer Saat erzeugt), die Speicher an ihren Eigenschaften, Ziel und Abgabedecke.
            FOXcores Seite ist sein echter _tick (Nativbetrieb), gefahren wie in FOXcores tests/test_tick_harness.py.
  bilanz    kern/haus_bilanz.HomeAssistantLiveData.takt und die Werte der zwei Sensoren: Zustaende, Optionen, Speicher.
  funktion  ein Stueck des Kerns mit denselben Argumenten wie FOXcores gleichnamige Funktion.

Alle Zeiten, Werte und Kennungen sind erfunden; die Speicher heissen PRUEF01 bis PRUEF04.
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

HS = _pfad.kern_modul("haus_speicher")
HB = _pfad.kern_modul("haus_bilanz")
# die Rueckfaelle der Anlage in der Bilanz, wie auf ihr (seit Stufe 6b in der privaten Datei; dort traegt schatten_haus_speicher sie ein)
HB.LIVE_SOURCES.update(importlib.import_module("custom_components.foxhome.anlage").LIVE_SOURCES)
FL = _pfad.kern_modul("flotte")
U = _pfad.kern_modul("geraete_uhr")
VA = importlib.import_module("custom_components.foxhome.verlauf_ablage")

UTC = timezone.utc
BERLIN = ZoneInfo("Europe/Berlin")
ERZEUGER = 1  # Fassung der Welt; aendert sie sich, gehoeren die Faelle neu geschrieben
KERN_FELDER = ("avg_house_consumption_kw", "hourly_consumption_profile_kw", "total_reserve_configured_kwh", "fleet_discharge_ceiling_w",
               "day_balance", "voll_um", "voll_kwh", "schon_voll", "ueberschuss_ab", "ueberschuss_bis", "ueberschuss_kwh", "spitze_kwh",
               "solar_fed_cap_kwh")
SPALTEN = ("slot_start_utc", "grid_import_kwh", "grid_export_kwh", "solar_kwh", "battery_charge_kwh", "battery_discharge_kwh",
           "dynamic_price_ct_kwh", "fixed_price_ct_kwh", "ev_charged_kwh", "ev_delivered_kwh", "fixed_base_price_eur_month",
           "ev_grid_kwh", "ev_storage_kwh", "ev_simulated")
SCHREIBVERZUG_S = 10.0  # FOXcores Verlauf schreibt eine Viertelstunde zur Sekunde 10 nach ihrem Ende


# ----------------------------------------------------------------------------------------------------------------------
# Vergleichsform und Kodierung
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
    if isinstance(x, tuple) and hasattr(x, "_asdict"):  # NamedTuple: Name und Felder
        return {"nt": type(x).__name__, "w": [kanon(v) for v in x]}
    if isinstance(x, tuple):
        return {"t": [kanon(v) for v in x]}
    if isinstance(x, datetime):
        return {"zeit": x.isoformat()}
    return {"o": type(x).__name__, "r": repr(x)}


def summe(x: Any) -> str:
    return hashlib.sha256(json.dumps(kanon(x), separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()[:20]


def ein(x: Any) -> Any:
    """Argumente in JSON: datetime, tuple, dict mit datetime-Schluesseln, NaN und Unendlich behalten ihre Art."""
    if isinstance(x, datetime):
        return {"_zeit": x.isoformat()}
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        return {"_float": repr(x)}
    if isinstance(x, tuple) and type(x).__name__ == "ConsumptionEstimate":
        return {"_ce": [ein(v) for v in x]}
    if isinstance(x, tuple):
        return {"_tupel": [ein(v) for v in x]}
    if isinstance(x, list):
        return [ein(v) for v in x]
    if isinstance(x, dict):
        if len(x) == 1 and next(iter(x)) in ("_zustand", "_eintrag"):  # schon in der Form der Faelle: Zustand, Eintrag
            return {k: ein(v) for k, v in x.items()}
        if x and all(isinstance(k, datetime) for k in x):
            return {"_zeitkarte": [[k.isoformat(), ein(v)] for k, v in x.items()]}
        return {"_dict": [[k, ein(v)] for k, v in x.items()]}
    return x


def aus(x: Any) -> Any:
    if isinstance(x, list):
        return [aus(v) for v in x]
    if isinstance(x, dict):
        if "_zeit" in x:
            return datetime.fromisoformat(x["_zeit"])
        if "_float" in x:
            return float(x["_float"])
        if "_tupel" in x:
            return tuple(aus(v) for v in x["_tupel"])
        if "_zeitkarte" in x:
            return {datetime.fromisoformat(k): aus(v) for k, v in x["_zeitkarte"]}
        if "_ce" in x:
            return HS.ConsumptionEstimate(*aus(x["_ce"]))
        if "_zustand" in x:
            return Zustand(*aus(x["_zustand"]))
        if "_eintrag" in x:
            return Eintrag(aus(x["_eintrag"]))
        if "_dict" in x:
            return {k: aus(v) for k, v in x["_dict"]}
    return x


def ausnahme(e: BaseException) -> list:
    return [type(e).__name__, str(e)]


def zone_setzen(name: str) -> ZoneInfo:
    """FOXhomes dt_util (kern/geraete_uhr.py) auf eine Zone stellen; FOXcores Seite stellt HAs dt.py selbst."""
    z = ZoneInfo(name)
    U.DEFAULT_TIME_ZONE = z
    return z


# ----------------------------------------------------------------------------------------------------------------------
# Die Welt: Viertelstunden des Energieverlaufs, Prognose, Speicher
# ----------------------------------------------------------------------------------------------------------------------
def _zt(text: str) -> datetime:
    d = datetime.fromisoformat(text)
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def _in(t: datetime, fenster: list) -> bool:
    return any(_zt(a) <= t < _zt(b) for a, b in fenster or [])


def _slot_text(t: datetime, form: str, r: random.Random) -> Any:
    if form == "plus":
        return t.isoformat()
    wahl = r.random()
    if form == "gemischt":
        if wahl < 0.04:
            return t.strftime("%Y-%m-%dT%H:%M:%SZ")
        if wahl < 0.07:
            return t.isoformat(timespec="microseconds")
        if wahl < 0.09:
            return t.replace(tzinfo=None).isoformat()  # ohne Zone: HAs as_local nimmt sie als Ortszeit
        if wahl < 0.10:
            return t.astimezone(timezone(timedelta(hours=1))).isoformat()
        if wahl < 0.11:
            return "kaputt-" + t.strftime("%H%M")
    return t.isoformat()


def zeilen_aus(spec: dict) -> List[tuple]:
    """Alle Viertelstunden der Welt (Tupel in der Reihenfolge von SPALTEN), aus einer Saat. Die Zone der Welt formt den Tag."""
    r = random.Random(spec["saat"])
    zone = ZoneInfo(spec.get("zone", "Europe/Berlin"))
    t = _zt(spec["von"]).replace(minute=0, second=0, microsecond=0)
    ende = _zt(spec["bis"])
    haus = spec.get("haus_kw", 0.32)
    abend = spec.get("abend_kw", 0.35)
    sonne = spec.get("sonne_kwh", 0.15)
    null = spec.get("null", 0.0)
    form = spec.get("form", "plus")
    aus_: List[tuple] = []
    while t < ende:
        if _in(t, spec.get("luecken")):
            t += timedelta(minutes=15)
            continue
        lokal = t.astimezone(zone)
        h = lokal.hour + lokal.minute / 60.0
        last = haus * (0.7 + 0.6 * r.random()) + (abend if 17 <= lokal.hour < 22 else 0.0) * r.random()
        if r.random() < spec.get("spitzen", 0.03):
            last += r.choice([1.5, 2.2, 0.9])  # ein Geraet laeuft
        last_kwh = last / 4.0
        tag = max(0.0, math.sin(math.pi * (h - 8.0) / 8.5)) if 8.0 <= h <= 16.5 else 0.0
        sonne_kwh = round(sonne * tag * (0.2 + 0.8 * r.random()), 6) if r.random() > 0.05 else 0.0
        if spec.get("int"):  # ganze Zahlen (eine Zeile mit int statt float)
            sonne_kwh = int(sonne_kwh * 10)
        rest = sonne_kwh - last_kwh
        laden = round(min(rest, 0.6) * r.random(), 6) if rest > 0 else 0.0
        entladen = round(min(-rest, 0.2) * (0.5 + 0.5 * r.random()), 6) if rest < 0 else 0.0
        netz = last_kwh - sonne_kwh + laden - entladen
        bezug = round(max(0.0, netz), 6)
        einsp = round(max(0.0, -netz), 6)
        ev_kwh, ev_sim = None, None
        for a, b, kwh, sim in spec.get("ev") or []:
            if _zt(a) <= t < _zt(b):
                ev_kwh, ev_sim = kwh, sim
                bezug = round(bezug + kwh, 6)
        if r.random() < spec.get("negativ", 0.0):
            einsp = round(bezug + 0.3 + r.random(), 6)  # Bilanz unter null (Zaehlerfehler)
        zeile = [_slot_text(t, form, r), bezug, einsp, sonne_kwh, laden, entladen, None, 29.46, ev_kwh, None, None, None, None, ev_sim]
        if r.random() < null:
            zeile[1] = None  # grid_import fehlt: die Viertelstunde ist ungueltig
        if r.random() < spec.get("teilnull", 0.0):
            zeile[r.choice((2, 3, 4, 5))] = None
        aus_.append(tuple(zeile))
        t += timedelta(minutes=15)
    return aus_


def geschrieben_bis(zeilen: List[tuple], jetzt: datetime) -> List[tuple]:
    """Die Zeilen, die FOXcores Verlauf zur Zeit `jetzt` geschrieben hat (eine Viertelstunde 10 s nach ihrem Ende)."""
    aus_ = []
    for z in zeilen:
        try:
            start = _zt(str(z[0])[:19]) if not str(z[0]).startswith("kaputt") else None
        except ValueError:
            start = None
        if start is None:
            aus_.append(z)  # kaputte Zeiten sind von Anfang an da (eine Zeile, die niemand datieren kann)
            continue
        if (start + timedelta(minutes=15, seconds=SCHREIBVERZUG_S)) <= jetzt:
            aus_.append(z)
    return aus_


def ablage_fuellen(pfad: str, zeilen: List[tuple]) -> None:
    """Schreibt Zeilen in eine Datei mit FOXcores Schema (energy_price_history); vorhandene bleiben, gleiche Zeit wird ersetzt."""
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    con = sqlite3.connect(pfad)
    try:
        con.execute("CREATE TABLE IF NOT EXISTS energy_price_history (slot_start_utc TEXT PRIMARY KEY, grid_import_kwh REAL, "
                    "grid_export_kwh REAL, solar_kwh REAL, battery_charge_kwh REAL, battery_discharge_kwh REAL, dynamic_price_ct_kwh "
                    "REAL, fixed_price_ct_kwh REAL, ev_charged_kwh REAL, ev_delivered_kwh REAL, fixed_base_price_eur_month REAL, "
                    "ev_grid_kwh REAL, ev_simulated INTEGER, ev_storage_kwh REAL)")
        con.executemany(f"INSERT OR REPLACE INTO energy_price_history ({', '.join(SPALTEN)}) VALUES ({', '.join('?' * len(SPALTEN))})",
                        zeilen)
        con.commit()
    finally:
        con.close()


class Prognose:
    """FOXsuns Objekt, wie FOXdure es liest: last_forecast (und die Markierung der Plan-Instanz)."""

    def __init__(self, last_forecast: Any, nur_anzeige: bool = False) -> None:
        self.last_forecast = last_forecast
        if nur_anzeige:
            self.nur_anzeige = True


def prognose_aus(spec: Optional[dict]) -> Optional[Prognose]:
    """Eine Stundenkurve wie FOXsuns last_forecast (hours: time in Ortszeit, date, energy_kwh), aus einer Saat."""
    if spec is None:
        return None
    if spec.get("leer"):
        return Prognose({} if spec["leer"] == "dict" else None)
    r = random.Random(spec["saat"])
    zone = ZoneInfo(spec.get("zone", "Europe/Berlin"))
    tag0 = date.fromisoformat(spec["tag"])
    stunden = []
    for d in range(spec.get("tage", 4)):
        tag = tag0 + timedelta(days=d)
        wolken = r.random() * spec.get("wolken", 0.6)
        t = datetime(tag.year, tag.month, tag.day, tzinfo=zone)
        while t.astimezone(zone).date() == tag:
            lokal = t.astimezone(zone)
            h = lokal.hour + 0.5
            kurve = max(0.0, math.sin(math.pi * (h - spec.get("auf", 8.0)) / spec.get("lang", 8.5)))
            kwh = round(spec.get("spitze_kwh", 0.6) * kurve * (1.0 - wolken * r.random()), 3)
            eintrag = {"time": lokal.isoformat(), "date": tag.isoformat(), "energy_kwh": kwh, "power_w": round(kwh * 1000.0, 1)}
            w = r.random()
            if w < spec.get("kaputt", 0.0):
                eintrag[r.choice(("energy_kwh", "time", "date"))] = r.choice([None, "", "unknown", "abc", "0,25"])
            elif w < spec.get("kaputt", 0.0) + spec.get("fehlend", 0.0):
                eintrag = None
            if eintrag is not None:
                stunden.append(eintrag)
            t = (t.astimezone(UTC) + timedelta(hours=1)).astimezone(zone)
    lf = {"hours": stunden, "fetched_at": spec["tag"]}
    if spec.get("plan_merker"):
        lf["plan"] = True
    return Prognose(lf, nur_anzeige=bool(spec.get("nur_anzeige")))


def speicher_aus(liste: list) -> List[Any]:
    """FOXhomes Eingang der Speicher aus der gespeicherten Form."""
    return [HS.Speicher(schluessel=s[0], kapazitaet_kwh=aus(s[1]), ladestand_prozent=aus(s[2]), boden_prozent=aus(s[3]),
                        max_prozent=aus(s[4]), mit_modulen=s[5]) for s in liste]


def speicher_ein(liste: List[Any]) -> list:
    return [[s.schluessel, ein(s.kapazitaet_kwh), ein(s.ladestand_prozent), ein(s.boden_prozent), ein(s.max_prozent), s.mit_modulen]
            for s in liste]


# ----------------------------------------------------------------------------------------------------------------------
# Bilanz: HA in klein
# ----------------------------------------------------------------------------------------------------------------------
class Zustand:
    def __init__(self, entity_id: str, state: Any) -> None:
        self.entity_id = entity_id
        self.state = state
        self.attributes: dict = {}


class Anbindung:
    """Was die Bilanz an HA liest: states.get."""

    def __init__(self, zustaende: dict) -> None:
        z = {k: Zustand(k, v) for k, v in zustaende.items()}

        class _S:
            @staticmethod
            def get(entity_id):
                return z.get(entity_id)

        self.states = _S()


class Eintrag:
    def __init__(self, options: dict) -> None:
        self.options = options


# ----------------------------------------------------------------------------------------------------------------------
# FOXhomes Seite eines Falls
# ----------------------------------------------------------------------------------------------------------------------
class FoxhomeLauf:
    """FOXhomes Kern durch die Schritte eines Falls; je Schritt dieselbe Vergleichsform wie FOXcores Seite im Werkzeug."""

    def __init__(self, fall: dict, ordner: str) -> None:
        self.fall, self.ordner = fall, ordner
        self.zone = fall.get("zone", "Europe/Berlin")
        self.zeilen = zeilen_aus(fall["welt"]) if fall.get("welt") else []
        self.pfad = os.path.join(ordner, "foxhome_verlauf.db")
        self.ablage = None
        self.prognose = None
        self.nr = 0

    def schritt(self, s: dict) -> Any:
        self.nr += 1
        zone_setzen(self.zone)
        art = s["art"]
        if art == "takt":
            jetzt = datetime.fromisoformat(s["t"])
            if self.ablage is None:
                self.ablage = VA.FoxcoreHistoryStore(self.pfad)
            ablage_fuellen(self.pfad, geschrieben_bis(self.zeilen, jetzt))
            if "prognose" in s:
                self.prognose = prognose_aus(s["prognose"])
            try:
                ergebnis, fehler = HS.zahlen(self.ablage, jetzt, copy.deepcopy(self.prognose), speicher_aus(s["speicher"]),
                                             aus(s["ziel"]), aus(s["decke"])), None
            except Exception as e:  # noqa: BLE001 - die Ausnahme ist Teil der Antwort
                ergebnis, fehler = None, ausnahme(e)
            return {"zahlen": ergebnis, "fehler": fehler}
        if art == "bilanz":
            hass = Anbindung(aus(s["zustaende"]))
            daten = HB.HomeAssistantLiveData(hass, Eintrag(aus(s["optionen"])), None if s["speicher"] is None
                                             else HB.Speicherliste(aus(s["speicher"]))).takt(datetime.fromisoformat(s["t"]))
            return {"daten": daten, "haus": HB.hausverbrauch_w(daten), "einspeisung": HB.netzeinspeisung_w(daten)}
        if art == "funktion":
            modul = {"hs": HS, "hb": HB, "fl": FL}[s["modul"]]
            args = aus(s["args"])
            if s.get("ablage") is not None:
                args = [ListenAblage(aus(s["ablage"]))] + list(args)
            elif s.get("ablage_welt") is not None:
                args = [ListenAblage([dict(zip(SPALTEN, z)) for z in zeilen_aus(s["ablage_welt"])])] + list(args)
            try:
                return {"ergebnis": getattr(modul, s["fn"])(*args)}
            except Exception as e:  # noqa: BLE001
                return {"fehler": ausnahme(e)}
        raise ValueError(art)


class ListenAblage:
    """Eine Ablage aus einer Liste von Zeilen-dicts: query_range wie FOXcores (slot_start_utc als Text in [start, end), Kopien)."""

    def __init__(self, zeilen: list) -> None:
        self.zeilen = sorted(zeilen, key=lambda z: str(z.get("slot_start_utc")))

    def query_range(self, start: datetime, end: datetime) -> list:
        a, b = start.astimezone(UTC).isoformat(), end.astimezone(UTC).isoformat()
        return [dict(z) for z in self.zeilen if a <= str(z.get("slot_start_utc")) < b]


def fall_fahren(fall: dict, ordner: str) -> tuple:
    """Faehrt FOXhome durch den Fall und vergleicht jede Antwort mit FOXcores gespeicherter (Pruefsumme). (Schritte, Abweichung)."""
    lauf = FoxhomeLauf(fall, ordner)
    try:
        for i, s in enumerate(fall["schritte"]):
            try:
                ist = summe(wie_foxcore(lauf.schritt(s)))
            except Exception as e:  # noqa: BLE001 - ein Absturz ist eine Abweichung, kein Abbruch der Suite
                return i, f"Schritt {i} ({s['art']} {s.get('t') or s.get('fn')}): Absturz {type(e).__name__}: {e}"
            if ist != s["erwartet"]["h"]:
                return i, f"Schritt {i} ({s['art']} {s.get('t') or s.get('fn')}): FOXhome {ist}, FOXcore {s['erwartet']['h']} " \
                          f"(FOXcore kurz: {json.dumps(s['erwartet'].get('kurz'), ensure_ascii=False)[:300]})"
        return len(fall["schritte"]), None
    finally:
        zone_setzen("Europe/Berlin")


def kurzform(art: str, antwort: dict) -> Any:
    """Was ein Fall zur Lesbarkeit neben der Pruefsumme festhaelt."""
    if art == "takt":
        z = antwort.get("zahlen")
        if z is None:
            return {"fehler": antwort.get("fehler")}
        return {k: kanon(z.get(k)) for k in ("avg_house_consumption_kw", "total_reserve_configured_kwh", "ueberschuss_kwh", "voll_kwh",
                                              "spitze_kwh", "solar_fed_cap_kwh")}
    if art == "bilanz":
        return {"haus": kanon(antwort.get("haus")), "einspeisung": kanon(antwort.get("einspeisung"))}
    return {"fehler": antwort["fehler"]} if "fehler" in antwort else {"ergebnis": summe(antwort.get("ergebnis"))}
