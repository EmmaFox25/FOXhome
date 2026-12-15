"""FOXhome, Baustein 6b Stufe 1 (02.12.2026): was FOXsun zeigt - die Sensoren der Prognose und des Solar-Plans und der Lernfaktor.

Plan Baustein 6 (docs/baustein6_foxcore_quellen_plan_2026-12-02.md, angenommen am 02.12.2026): FOXsun zieht eins zu eins
aus FOXcore nach FOXhome (6b). Die Rechnung steht in kern/prognose.py (erzeugt aus FOXcores ha_forecast.py). Hier steht, was FOXcore
an anderer Stelle daraus macht, von Hand und Wort fuer Wort uebernommen; jede Funktion nennt ihr Vorbild (Commit 6fb9aec):
  - sensor.py: die zehn Sensoren von FOXsun, Wert (value_fn) und Attribute (attrs_fn), mit den Hilfen _dig, _number, _round,
    _forecast_day, _attrs_from_path, _plan_summary, _plan_tag und den Attributen, die der Recorder nicht sieht
    (FoxcoreSensor._unrecorded_attributes und FoxcorePrognoseOrtSensor, N3);
  - ha_foxdure.py, Zeilen 10285 bis 10303: der Aufruf des Lernfaktors (lerne_leistungskorrektur ueber die Prognose je Tag der
    letzten 15 Tage, Stichtag aus prognose_stichtag) - in FOXcore rechnet ihn FOXdure in jedem Takt, nur zur Anzeige (H13).
Gleiches Verhalten belegte werkzeuge/prognose_gegenprobe.py (FOXcores sensor.py und history_store.py daneben); das Werkzeug ist
seit Stufe 2a der Gliederung in Rente (zuletzt im Commit 1267de7), die Faelle pruefen tests/test_prognose.py weiter.

Regel H13 (10.09.2026, erst anzeigen): Der Lernfaktor ist Anzeige. Nichts hier rechnet ihn in eine Prognose ein; der Plan
zeigt ihn als eigenen Posten (kern/prognose.plan_zusammenfassung).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, Optional, Tuple

from .prognose import LERN_FENSTER_TAGE, lerne_leistungskorrektur, prognose_stichtag

_LOGGER = logging.getLogger(__name__)

# const.py: die beiden Koordinatoren und ihr Takt (DEFAULT_FORECAST_INTERVAL, DEFAULT_FORECAST_PLAN_INTERVAL)
PROGNOSE = "forecast"            # COORD_FORECAST, Daten {"solar_forecast": ...} aus takt (FOXcore: async_forecast)
PLAN = "forecast_plan"           # COORD_FORECAST_PLAN, Daten {"solar_forecast_plan": ...} aus plan_takt (FOXcore: async_plan_forecast)
PROGNOSE_TAKT_S = 900            # DEFAULT_FORECAST_INTERVAL; dazu ein zweiter Lauf 30 s nach dem Start (__init__._refresh_forecast_later)
PLAN_TAKT_S = 3600               # DEFAULT_FORECAST_PLAN_INTERVAL; die Plan-Instanz bekommt ihn als takt_s


# ----------------------------------------------------------------------------------------------------------------------
# sensor.py: die Hilfen (Wortlaut dort; _number liest bool anders als ha_forecast._number - als Zahl)
# ----------------------------------------------------------------------------------------------------------------------
def _dig(data: dict[str, Any] | None, *path: str) -> Any:
    """sensor._dig, wortgleich."""
    current: Any = data or {}
    for key in path:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _number(value: Any) -> float | None:
    """sensor._number, wortgleich (bool wird hier zur Zahl, anders als in ha_forecast._number)."""
    if value is None:
        return None
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    try:
        text = str(value).strip().replace(",", ".")
        if text.lower() in {"", "unknown", "unavailable", "none", "null"}:
            return None
        return float(text)
    except (TypeError, ValueError):
        return None


def _round(value: Any, digits: int = 2) -> float | None:
    """sensor._round, wortgleich."""
    number = _number(value)
    return None if number is None else round(number, digits)


def _forecast_day(data: dict[str, Any], day: str, key: str) -> Any:
    """sensor._forecast_day, wortgleich: fest unter "solar_forecast" (der Plan ist von hier aus nicht erreichbar, Riegel R3)."""
    return _dig(data, "solar_forecast", "forecast", day, key)


def _attrs_from_path(*path: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    """sensor._attrs_from_path, wortgleich."""
    def _attrs(data: dict[str, Any]) -> dict[str, Any]:
        value = _dig(data, *path)
        return value if isinstance(value, dict) else {}

    return _attrs


def _plan_summary(data: dict[str, Any]) -> dict[str, Any]:
    """sensor._plan_summary, wortgleich."""
    wert = _dig(data, "solar_forecast_plan", "summary")
    return wert if isinstance(wert, dict) else {}


def _plan_tag(data: dict[str, Any], index: int) -> dict[str, Any]:
    """sensor._plan_tag, wortgleich: der Plan-Tag Nr. index (0 ist heute, 1 morgen)."""
    tage = _plan_summary(data).get("tage")
    if not isinstance(tage, list) or index >= len(tage):
        return {}
    eintrag = tage[index]
    return eintrag if isinstance(eintrag, dict) else {}


# ----------------------------------------------------------------------------------------------------------------------
# sensor.py: die zehn Sensoren (SENSOR_DESCRIPTIONS mit coordinator_key COORD_FORECAST bzw. COORD_FORECAST_PLAN)
# ----------------------------------------------------------------------------------------------------------------------
# FoxcoreSensor._unrecorded_attributes, wortgleich (die Basismenge; fuer FOXsun traegt nur "plan_stunden" etwas)
UNAUFGEZEICHNET_BASIS = frozenset({
    "points", "solar_fed_available_forecast_kwh", "ac_coverage_forecast_kwh", "devices", "foxdure_devices", "foxplugs_devices",
    "source_entities", "id_tag", "plan_stunden",
})
# _PROGNOSE_ORT_UNAUFGEZEICHNET (N3): Ortsdaten an plan_status und peak_heute bleiben aus dem Recorder
UNAUFGEZEICHNET_ORT = frozenset({"latitude", "longitude", "location_name", "location_query", "timezone"})


@dataclass(frozen=True)
class Sensor:
    """Eine Beschreibung aus FOXcores SENSOR_DESCRIPTIONS, ohne HA. foxcore_entitaet ist FOXcores entity_id auf der Anlage
    (fuer Schatten und Nachrechnen; FOXhome bekommt eigene Entitaeten erst mit der Uebernahme)."""

    key: str
    name: str
    koordinator: str
    wert: Callable[[dict[str, Any]], Any]
    attribute: Callable[[dict[str, Any]], dict[str, Any]]
    einheit: Optional[str] = None
    geraeteklasse: Optional[str] = None
    zustandsklasse: Optional[str] = None
    unaufgezeichnet: frozenset = UNAUFGEZEICHNET_BASIS


SENSOREN: Tuple[Sensor, ...] = (
    Sensor("solar_forecast_today", "Solar Forecast heute", PROGNOSE,
           lambda data: _round(_forecast_day(data, "today", "energy_kwh"), 2),
           _attrs_from_path("solar_forecast", "forecast", "today"), "kWh", None, "measurement"),
    Sensor("solar_forecast_tomorrow", "Solar Forecast morgen", PROGNOSE,
           lambda data: _round(_forecast_day(data, "tomorrow", "energy_kwh"), 2),
           _attrs_from_path("solar_forecast", "forecast", "tomorrow"), "kWh", None, "measurement"),
    Sensor("solar_forecast_day_after_tomorrow", "Solar Forecast übermorgen", PROGNOSE,
           lambda data: _round(_forecast_day(data, "day_after_tomorrow", "energy_kwh"), 2),
           _attrs_from_path("solar_forecast", "forecast", "day_after_tomorrow"), "kWh", None, "measurement"),
    Sensor("solar_forecast_in_three_days", "Solar Forecast in 3 Tagen", PROGNOSE,
           lambda data: _round(_forecast_day(data, "in_three_days", "energy_kwh"), 2),
           _attrs_from_path("solar_forecast", "forecast", "in_three_days"), "kWh", None, "measurement"),
    # Aufgabe #241: das Maximum der Stundenmittel, keine Momentanspitze; die Attribute sind die oeffentliche Einstellung (#237)
    Sensor("solar_forecast_peak_today", "Solar Forecast höchste Stunde heute", PROGNOSE,
           lambda data: _round(_forecast_day(data, "today", "peak_power_w"), 1),
           _attrs_from_path("solar_forecast", "config"), "W", "power", "measurement",
           UNAUFGEZEICHNET_BASIS | UNAUFGEZEICHNET_ORT),
    # #296: der Plan. Status zuerst (Aktiv/Aus/None), die Zusammenfassung pauschal, config zuletzt (gewinnt jede Namenskollision)
    Sensor("solar_forecast_plan_status", "Solar-Plan Status", PLAN,
           lambda data: ("Aktiv" if _plan_summary(data).get("plan_aktiv") else ("Aus" if _plan_summary(data) else None)),
           lambda data: {**_attrs_from_path("solar_forecast_plan", "summary")(data),
                         **_attrs_from_path("solar_forecast_plan", "config")(data)},
           None, None, None, UNAUFGEZEICHNET_BASIS | UNAUFGEZEICHNET_ORT),
    # R4: kein Plan-Sensor traegt device_class energy mit state_class total - so kann die Planzahl nie in die Energie-Seite
    Sensor("solar_forecast_plan_today", "Solar-Plan heute", PLAN,
           lambda data: _round(_plan_tag(data, 0).get("plan_kwh"), 2), lambda data: dict(_plan_tag(data, 0)), "kWh", None, "measurement"),
    Sensor("solar_forecast_plan_tomorrow", "Solar-Plan morgen", PLAN,
           lambda data: _round(_plan_tag(data, 1).get("plan_kwh"), 2), lambda data: dict(_plan_tag(data, 1)), "kWh", None, "measurement"),
    Sensor("solar_forecast_plan_delta_today", "Solar-Plan Mehrertrag heute", PLAN,
           lambda data: _round(_plan_tag(data, 0).get("differenz_kwh"), 2), lambda data: dict(_plan_tag(data, 0)), "kWh", None,
           "measurement"),
    Sensor("solar_forecast_plan_peak_today", "Solar-Plan beste Stunde heute", PLAN,
           lambda data: _round(_plan_tag(data, 0).get("plan_peak_w"), 1), lambda data: dict(_plan_tag(data, 0)), "W", "power",
           "measurement"),
)
NACH_KEY: Dict[str, Sensor] = {s.key: s for s in SENSOREN}


def wert(key: str, data: dict[str, Any] | None) -> Any:
    """FoxcoreSensor.native_value: value_fn auf den Daten des Koordinators (FOXcore: dict(coordinator.data or {}))."""
    return NACH_KEY[key].wert(dict(data or {}))


def attribute(key: str, data: dict[str, Any] | None) -> dict[str, Any] | None:
    """FoxcoreSensor.extra_state_attributes: attrs_fn auf den Daten; ein leeres Ergebnis heisst keine Attribute (None)."""
    attrs = NACH_KEY[key].attribute(dict(data or {}))
    return attrs or None


def aufgezeichnet(key: str, attrs: dict[str, Any] | None) -> dict[str, Any]:
    """Was der Recorder von den Attributen dieses Sensors sieht (ohne _unrecorded_attributes)."""
    weg = NACH_KEY[key].unaufgezeichnet
    return {k: v for k, v in (attrs or {}).items() if k not in weg}


# ----------------------------------------------------------------------------------------------------------------------
# ha_foxdure.py, Zeilen 10285-10303: der Lernfaktor der Solarprognose (FOXdure rechnet ihn in jedem Takt, NUR ANZEIGE)
# ----------------------------------------------------------------------------------------------------------------------
def solar_lernfaktor(history_store: Any, entry: Any, now: datetime) -> dict[str, Any]:
    """Der Aufruf aus FOXdures Takt, wortgleich (ohne den Ortsimport): die Prognose je Tag von 15 Tagen vor bis einem Tag nach
    `now` (Datum in der Zone von `now`; FOXdure: datetime.now(timezone.utc)), der Stichtag aus den Optionen des Eintrags mit
    entry.modified_at als Ersatz, und bei jedem Fehler die leere Antwort ("eine Anzeige darf den Tick nie killen").

    history_store ist die Ablage des Verlaufs (FOXcores FoxcoreHistoryStore bzw. FOXhomes verlauf_ablage, query_forecast_days),
    entry ein Objekt mit options und modified_at (FOXcores ConfigEntry). Heraus kommt solar_lernfaktor aus FOXdures Zusammenfassung,
    den der Plan als lernfaktor zeigt.
    """
    try:
        _lern_tage = history_store.query_forecast_days(
            (now - timedelta(days=LERN_FENSTER_TAGE + 1)).date().isoformat(),
            (now + timedelta(days=1)).date().isoformat(),
        )
        lernfaktor = lerne_leistungskorrektur(
            _lern_tage, prognose_stichtag(getattr(entry, "options", None), getattr(entry, "modified_at", None)), now
        )
    except Exception:  # noqa: BLE001 - eine Anzeige darf den Tick nie killen
        _LOGGER.exception("FOXdure: Lernfaktor der Solarprognose nicht berechenbar")
        lernfaktor = {"korrektur": None, "tage": 0, "wirkt": False}
    return lernfaktor
