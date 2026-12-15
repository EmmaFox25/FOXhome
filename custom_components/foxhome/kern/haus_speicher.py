# FOXhome, Baustein 6c Stufe 1 (03.12.2026): FOXdures Haus- und Speicherzahlen als Kern (Hausprofil, Hausmittel, Tagesbilanz, Projektion).
#
# Eigene Quelle seit Stufe 2 der Gliederung (09.12.2026, docs/gliederung_plan_2026-12-08.md, 7). Entstanden Wort fuer Wort aus FOXcore
# custom_components/foxcore/ha_foxdure.py (Commit 6fb9aec) mit werkzeuge/haus_speicher_port.py, nur die Stuecke, die der Plan nennt (die
# Zeilen stehen je Stueck unten). Abweichungen von damals sind im Text mit "FOXhome:" markiert. Das Werkzeug und die Gegenprobe gegen
# FOXcores Code (werkzeuge/haus_speicher_gegenprobe.py) sind in Rente, zuletzt im Commit 1267de7. Die Datei wird jetzt direkt gepflegt.
"""FOXdures Haus- und Speicherzahlen ohne FOXdure: Hausprofil je Stunde, Hausmittel, Tagesbilanz, Projektion.

FOXhome, Baustein 6c. Diese Zahlen rechnete bisher FOXcores FOXdure in jedem Takt nebenbei (ha_foxdure.py), und FOXplugs (die
Geraete), die Meldung "Sonne morgen" und die Karte lasen sie aus seiner Zusammenfassung. Hier stehen nur die Stuecke, die sie
rechnen, Wort fuer Wort; Regelung, Kalibrierung, Eichbuch und Treiber bleiben in FOXcore (H11: bis zur ESA regelt FOXdure weiter).

  Hausprofil und Hausmittel   _average_house_consumption_kw (48 h, flach) und _hourly_consumption_profile_kw (14 Tage je Ortsstunde,
                              ein Eimer braucht 5 verschiedene Tage, sonst das flache Mittel) aus den Viertelstunden des
                              Energieverlaufs (FOXcores foxcore_history.db, kuenftig FOXhomes verlauf_ablage aus 6a)
  Tagesbilanz                 _compute_day_balance: Haus gegen Sonne fuer den Rest von heute und fuer morgen, dazu Reserve und
                              freier Platz im Speicher, "bleibt fuers Auto"
  Projektion                  _project_solar_fed_ac_coverage_kwh (der Solar-Pool 48 h voraus) und deute_solarprojektion
                              ("voll um", "Ueberschuss ab/bis/kWh", Tagesspitze)

Nicht zu verwechseln mit kern/hausprofil.py: Jenes lernt fuer FOXcar aus HAs Langzeitstatistik von sensor.foxcore_hausverbrauch
(Stundenmittel in W, 28 Tage, Mittel oder Median, Werktag/Wochenende, ohne Rueckfall). Dieses ist FOXdures Profil: aus den
Viertelstunden der Energiebilanz ohne die Autoladung (#270), 14 Tage, in kW, mit dem flachen 48-h-Mittel als Rueckfall je Stunde.

Die Speicher sind ein Eingang an ihren Eigenschaften (H16: Kapazitaet, Ladestand, Boden, Obergrenze, eigene Module), die Abgabedecke
ebenso (sie bleibt bis zur ESA FOXcores Flottenzahl). Der Takt, der alles zusammensetzt wie FOXcores _tick, steht am Dateiende
(zahlen); er schreibt nichts und liest keine Uhr.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import logging
import math
from typing import Any, NamedTuple, Sequence

# FOXhome: kein homeassistant im Kern (Regel BAU). dt_util ist HAs Verhalten ohne HA (kern/geraete_uhr.py aus Baustein 5a, Standardzone
# Europe/Berlin wie auf der Anlage). Die Stundenkurve der Prognose liest parse_solar_forecast aus kern/geraete_sonne.py (FOXcores
# solar_window.py, Port 5a) - dieselbe Tuer, durch die FOXdure liest (ha_foxdure.py importiert sie aus solar_window), mit dem Riegel
# gegen die Plan-Prognose (#296). FoxcoreHistoryStore steht nur als Typname: die Ablage reicht der Aufrufer herein (FOXcores Datei
# oder FOXhomes verlauf_ablage aus 6a; gelesen wird nur query_range).
from . import geraete_uhr as dt_util
from .geraete_sonne import parse_solar_forecast

FoxcoreHistoryStore = Any

_LOGGER = logging.getLogger(__name__)


# ---- FOXcore ha_foxdure.py Zeilen 1127-1151: die Konstanten des Hausprofils und der Horizont der Projektion ----
# _average_house_consumption_kw refuses to estimate from less than this much
# history - a fresh install's first hours of data are too noisy/incomplete to
# trust for a decision that keeps the house from running its batteries dry.
MIN_CONSUMPTION_HISTORY_HOURS = 12.0

# _hourly_consumption_profile_kw's lookback window - long enough to smooth
# over single-day anomalies (a guest, a day working from home) and cover
# every weekday at least twice, short enough to reflect a real seasonal
# behaviour shift within about two weeks.
DEFAULT_CONSUMPTION_PROFILE_LOOKBACK_DAYS = 14.0

# An hour-of-day bucket only replaces the flat fallback once at least this
# many *distinct calendar days* contributed a valid slot to it - guards
# against one atypical day's four quarter-hour slots masquerading as a
# learned pattern. Stricter than MIN_CONSUMPTION_HISTORY_HOURS's ~25%
# threshold (12/48h) since a per-hour bucket is a much smaller, noisier
# sample than the flat 48h sum.
MIN_CONSUMPTION_PROFILE_BUCKET_DAYS = 5

# How far forward _project_solar_fed_ac_coverage_kwh projects the
# illustrative battery-stock chart lines - matches the ~48h day-ahead price
# horizon used elsewhere (sensor.py's price_now windowing), so the projection
# never outruns the forecast data it depends on.
AVAILABLE_ENERGY_PROJECTION_HORIZON_HOURS = 48.0


# ---- FOXcore ha_foxdure.py Zeilen 2074-2191: die Tagesbilanz (#199/A4) ----
def _compute_day_balance(
    profile_kw: list[float | None],
    fallback_avg_kw: float | None,
    solar_kwh_by_hour_utc: dict[datetime, float],
    reserve_kwh: float,
    storage_charge_headroom_kwh: float,
    now: datetime,
) -> dict[str, Any]:
    """#199/A4: Tagesbilanz fuer Haus und Speicher - reicht die Prognose
    fuers Haus, was bleibt fuer die Speicher, was bleibt fuers Auto.

    Die Betreiber-Arithmetik vom 16.08.2026, als benannte Zahlen statt nur
    als Gate-Verdict: erwartete Hauslast (gelerntes Stundenprofil, Fallback
    flacher 48-h-Schnitt) minus Solarprognose ergibt je Horizont (Rest des
    lokalen Tages / morgen) den Fehlbetrag, der aus den Speichern kommen
    muss - dem steht die aktuelle Fleet-Reserve gegenueber
    (total_available_kwh, dieselbe 12,44-kWh-Groesse aus dem Beispiel:
    Haus 7,83 - Solar 3,84 = 3,99 -> Reserve 12,44 -> dreifach gedeckt).
    Der Ueberschuss oberhalb der Hauslast abzueglich des noch offenen
    Speicher-Ladebedarfs ist, was heute fuers Auto uebrig bleibt.

    RECHNET NUR und wird publiziert - geschaltet wird hier nichts; der
    Vorrang-Schiedsrichter, der daraus Entscheidungen macht, ist #199/A5+A6.

    None heisst ehrlich "nicht berechenbar" (kein Profil UND kein
    Durchschnitt, oder keine Prognosedaten) - nie stillschweigend 0. Die
    bewusst simple Arithmetik hier ersetzt NICHT die Autarkie-Projektion
    (_project_solar_fed_ac_coverage_kwh): die simuliert Pool-Fluesse fuers
    Gate, diese Bilanz zeigt die drei Zahlen des Betreibers.

    Bis zum 27.08.2026 stand hier "An DST-Wechseltagen ist der Resttag um
    eine Stunde daneben - toleriert". Das gilt nicht mehr: Haus- und
    Solaranteil werden jetzt beide ueber dieselben UTC-Tagesgrenzen
    gefenstert, ein Umstellungstag hat 23 bzw. 25 echte Stunden, und beide
    Seiten sehen dieselben.
    """
    now_local = dt_util.as_local(now)
    next_midnight_local = (now_local + timedelta(days=1)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    # Die Tagesgrenzen zuerst nach UTC aufloesen, DANN die Laengen daraus
    # bilden. Eine Differenz zweier Zeitpunkte derselben Zone rechnet Python
    # naiv (gleiches tzinfo-Objekt -> "no time zone adjustment"), sie liefert
    # also WANDUHR-Stunden. Der Solar-Anteil unten fenstert dagegen ueber
    # next_midnight_utc/day_after_utc, also in echter Zeit. Solange beide
    # Seiten dasselbe Fenster meinen muessen, muss auch die Hausseite in
    # echter Zeit rechnen - sonst deckt sie an den zwei Umstellungstagen des
    # Jahres einen anderen Zeitraum ab als die Sonne, mit der sie verrechnet
    # wird (27.08.2026, Sanierungsplan Stufe 2b).
    next_midnight_utc = dt_util.as_utc(next_midnight_local)
    day_after_utc = dt_util.as_utc(next_midnight_local + timedelta(days=1))
    rest_hours = max(0.0, (next_midnight_utc - dt_util.as_utc(now)).total_seconds() / 3600.0)
    tomorrow_hours = max(0.0, (day_after_utc - next_midnight_utc).total_seconds() / 3600.0)

    def _house_kwh(start_local: datetime, hours: float) -> float | None:
        integrated = _integrate_hourly_profile_kwh(profile_kw, start_local, hours)
        if integrated is not None:
            return integrated
        if fallback_avg_kw is not None:
            return fallback_avg_kw * hours
        return None

    def _solar_kwh(window_start_utc: datetime, window_end_utc: datetime) -> float | None:
        # Leere Karte = "keine Prognosedaten", nicht "keine Sonne" - siehe
        # _solar_forecast_hourly_kwh_by_start. Randstunden zaehlen anteilig.
        if not solar_kwh_by_hour_utc:
            return None
        total = 0.0
        for hour_start, kwh in solar_kwh_by_hour_utc.items():
            hour_end = hour_start + timedelta(hours=1)
            overlap_start = max(hour_start, window_start_utc)
            overlap_end = min(hour_end, window_end_utc)
            if overlap_end <= overlap_start:
                continue
            total += float(kwh) * ((overlap_end - overlap_start).total_seconds() / 3600.0)
        return total

    def _horizon(house: float | None, solar: float | None) -> dict[str, Any]:
        deficit = surplus = coverage = None
        if house is not None and solar is not None:
            deficit = max(0.0, house - solar)
            surplus = max(0.0, solar - house)
            # Deckungsgrad nur bei echtem Fehlbetrag - deficit ~0 heisst
            # "Haus komplett solar gedeckt", da gibt es nichts zu decken.
            if deficit > 0.05:
                coverage = reserve_kwh / deficit
        return {
            "house_kwh": _round(house, 2),
            "solar_kwh": _round(solar, 2),
            "deficit_kwh": _round(deficit, 2),
            "surplus_kwh": _round(surplus, 2),
            "reserve_coverage_factor": _round(coverage, 1),
        }

    today = _horizon(
        _house_kwh(now_local, rest_hours), _solar_kwh(dt_util.as_utc(now), next_midnight_utc)
    )
    # tomorrow_hours statt fester 24.0: der morgige Tag hat an einem
    # Umstellungstag 23 oder 25 echte Stunden.
    tomorrow = _horizon(
        _house_kwh(next_midnight_local, tomorrow_hours), _solar_kwh(next_midnight_utc, day_after_utc)
    )
    # "Bleibt fuers Auto" nur fuer HEUTE: der Speicher-Ladebedarf von morgen
    # haengt davon ab, wie tief die Nacht die Reserve zieht - das waere
    # geraten, nicht gerechnet.
    car_surplus_today = None
    if today["surplus_kwh"] is not None:
        car_surplus_today = max(0.0, float(today["surplus_kwh"]) - max(0.0, storage_charge_headroom_kwh))
    return {
        "computed_at": now.isoformat(),
        "reserve_kwh": _round(reserve_kwh, 2),
        "storage_charge_headroom_kwh": _round(storage_charge_headroom_kwh, 2),
        "today": today,
        "tomorrow": tomorrow,
        "car_surplus_today_kwh": _round(car_surplus_today, 2),
    }


# ---- FOXcore ha_foxdure.py Zeilen 2622-2961: die Projektion des Solar-Pools, Hausmittel, Hausprofil und das Abschreiten des Profils ----
def _project_solar_fed_ac_coverage_kwh(
    devices: list[tuple[str, bool, float, float, float]],
    now: datetime,
    horizon_hours: float,
    solar_hourly_kwh_by_start: dict[datetime, float],
    consumption_profile_kw: list[float | None],
    avg_consumption_kw: float | None,
) -> tuple[list[tuple[datetime, float]], list[tuple[datetime, float]], float]:
    """Illustrative-only forward projection for the "Akku, Solar & Verbrauch"
    dashboard chart's two battery-stock lines - deliberately a simple
    question: "how far does PURE SOLAR SURPLUS alone get us", with no
    price-driven grid-charge modeling at all (the price-rank simulation
    _project_available_energy_kwh that used to live next to this was dead
    behind PRICE_CONTROL_ACTIVE and was removed with #240), so the solar-fed
    line honestly shows the battery draining/flat whenever solar is weak
    instead of a grid-charge assumption making it climb regardless. Ports
    foxcore-dashboard-card.js's own former
    _forecastSurplusAvailableSeries/_forecastAcCoverageSeries algorithm
    verbatim (now removed from the frontend in favor of this).

    devices: (device_key, solar_fed, capacity_kwh, stored_kwh,
    discharge_reserve_soc_percent) - one entry per device with known
    capacity+SOC. device_key itself is unused inside this
    function, kept only so callers can build this tuple directly off
    pending_devices without a separate throwaway list comprehension.

    Own 15-minute slot grid anchored to the current UTC epoch (floor to the
    nearest 900-second boundary) rather than price_points - this chart is
    deliberately price-independent (unlike the Preisprognose tab), so it
    must never wait on tomorrow's day-ahead prices to publish. The frontend
    joins the returned (start_utc, kwh) pairs back onto its OWN independently
    generated slot grid BY TIMESTAMP (_solarFedAvailableForecastSeries /
    _acCoverageForecastSeries in foxcore-dashboard-card.js) - the two grids
    only line up because both
    sides floor to the same epoch-aligned 15-minute boundary, so this must
    never change without updating that JS function's own grid generation too.

    Returns (solar_fed_available_kwh, ac_coverage_kwh), both
    [(slot_start_utc, kwh), ...], same length, same timestamps. The second
    series only ever drains during a slot where the first's raw (unclamped)
    running total would have gone negative (a genuine solar-shortfall) -
    mirrors the JS "shortfall" mechanism exactly, just without exposing that
    intermediate series itself since nothing else needs it.

    The running totals are still walked at true 15-minute resolution
    internally (accuracy), but only every 4th step is actually appended to
    the returned series (hourly-spaced output) - confirmed live 2026-07-21:
    emitting all 192 points per series for a 48h horizon (x2 series) pushed
    sensor.foxcore_foxdure_speicherladen's attributes past the HA recorder's
    16KB-per-entity limit ("Attributes will not be stored" warning spam).
    Loses no real information - solar_hourly_kwh_by_start/
    consumption_profile_kw were only ever hourly-accurate to begin with, the
    15-minute subdivision was purely a smoothing display choice - so hourly
    output points are exactly as informative as quarter-hourly ones here.
    The frontend joins these BY TIMESTAMP (see this function's own docstring
    above) so it naturally only lights up the hours that have a match,
    without needing any change on its side."""
    floor_kwh_by_key = {key: capacity * reserve / 100 for key, _, capacity, _, reserve in devices}
    solar_fed_running = sum(
        max(0.0, stored - floor_kwh_by_key[key]) for key, solar_fed, _, stored, _ in devices if solar_fed
    )
    ac_running = sum(
        max(0.0, stored - floor_kwh_by_key[key]) for key, solar_fed, _, stored, _ in devices if not solar_fed
    )
    # Physical ceiling for the solar-fed pool: batteries can't store more
    # than their capacity above the floor. Without this clamp the running
    # total grew unboundedly through every sunny hour, overestimating the
    # reserve exactly when the autarky gate (which consumes this projection
    # since 2026-08-09) would be armed - the original chart-only version
    # shipped without it and only ever looked too optimistic on screen.
    # Known simplification: full capacity, not the per-device Geräte-Max
    # ceiling (the tuple doesn't carry it) - at this household's 99%
    # ceilings that's a ~1% optimism, absorbed by the gate's margin band.
    solar_fed_cap_kwh = sum(
        max(0.0, capacity - floor_kwh_by_key[key]) for key, solar_fed, capacity, _, _ in devices if solar_fed
    )

    slot_seconds = 900
    epoch_seconds = now.timestamp()
    start_ts = math.floor(epoch_seconds / slot_seconds) * slot_seconds
    slot_count = math.ceil(max(0.0, horizon_hours) * 3600 / slot_seconds)

    solar_fed_series: list[tuple[datetime, float]] = []
    ac_series: list[tuple[datetime, float]] = []
    for i in range(slot_count):
        slot_start = datetime.fromtimestamp(start_ts + i * slot_seconds, tz=timezone.utc)
        hour_start = slot_start.replace(minute=0, second=0, microsecond=0)
        local_hour = dt_util.as_local(slot_start).hour
        solar_kwh_slot = solar_hourly_kwh_by_start.get(hour_start, 0.0) / 4
        consumption_rate_kw = consumption_profile_kw[local_hour] if local_hour < len(consumption_profile_kw) else None
        if consumption_rate_kw is None:
            consumption_rate_kw = avg_consumption_kw
        consumption_kwh_slot = (consumption_rate_kw or 0.0) / 4

        raw_solar_fed = solar_fed_running + solar_kwh_slot - consumption_kwh_slot
        solar_fed_running = min(max(0.0, raw_solar_fed), solar_fed_cap_kwh)
        shortfall_kwh = -raw_solar_fed if raw_solar_fed < 0 else 0.0
        ac_running = max(0.0, ac_running - shortfall_kwh)

        # JEDER Slot (15 min). Ausgeduennt wird beim VERBRAUCHER, siehe [::4]
        solar_fed_series.append((slot_start, solar_fed_running))
        ac_series.append((slot_start, ac_running))

    # Die Klemm-Decke wird MITGEGEBEN, nicht andernorts nachgebaut (#257).
    # Die Karte braucht sie, um eine Waagerechte der Projektion von einer
    # wirklich vollen Batterie zu unterscheiden - vorher galt jede
    # Waagerechte als "voll", was an einem Tag mit Bilanz-Plateau
    # "Voll um 13:00" bei 51 % Fuellstand meldete. Sie hier zurueckzugeben
    # statt sie aus devices[]/net_capacity_kwh zu summieren ist Absicht:
    # net_capacity_kwh rechnet gegen device_min_soc, diese Klemme gegen
    # discharge_reserve. Heute sind beide gleich - genau deshalb waere ein
    # Nachbau die Art stiller Producer/Consumer-Drift, die dieses Projekt
    # schon mehrfach Stunden gekostet hat.
    return solar_fed_series, ac_series, solar_fed_cap_kwh


class ConsumptionEstimate(NamedTuple):
    """Result of _average_house_consumption_kw - carries *why* avg_kw is
    None (or isn't) instead of forcing the caller to guess from a bare
    float, which is what let a silent data-quality bug through undetected
    for a long time (see status="not_configured" below)."""

    avg_kw: float | None
    valid_hours: float
    status: str  # "ok" | "not_configured" | "insufficient_history"


def _row_house_consumption_kwh(row: dict[str, Any]) -> float:
    """Haushaltsverbrauch EINER Viertelstunde aus der Energiebilanz.

    Eine Rechenstelle fuer beide Verbrauchsschaetzer
    (_average_house_consumption_kw und _hourly_consumption_profile_kw) -
    vorher stand dieselbe Identitaet zweimal woertlich da, und genau solche
    Zwillinge driften in diesem Projekt auseinander.

    #270: Die Autoladung wird ABGEZOGEN. Die Wallbox haengt am Hauskreis,
    ihre kWh stehen also im grid_import (und, sobald der Speicher sie
    traegt, im battery_discharge) - ohne den Abzug lernt das Haus die
    Ladung als eigenen Verbrauch, reserve_required_kwh waechst mit jeder
    Ladung, und das abkoemmliche Budget aus #270 frisst sein eigenes
    Fundament auf. Teil A der Aufgabe nennt das "die gefaehrlichste Stelle
    dieser Aufgabe" und vermutet sie durch den Wallbox-Abzug im
    Bedarfssignal bereits entschaerft - das ist sie NICHT: der Lernschnitt
    haengt an einer frueheren Groesse, naemlich an diesen Historienzeilen,
    die den Zaehler roh mitschreiben.

    Nur ECHTE Ladung wird abgezogen (ev_simulated == 0). Eine simulierte
    kWh hat nie jemand bezogen; sie vom echten historischen Netzbezug
    abzuziehen rechnete das Haus kuenstlich sparsam - dieselbe Fail-safe-
    Regel wie in der Kostenkachel (#250): NULL zaehlt als simuliert.
    """
    kwh = (
        float(row.get("solar_kwh") or 0)
        + float(row.get("grid_import_kwh") or 0)
        - float(row.get("grid_export_kwh") or 0)
        + float(row.get("battery_discharge_kwh") or 0)
        - float(row.get("battery_charge_kwh") or 0)
    )
    if row.get("ev_simulated") == 0:
        kwh -= float(row.get("ev_charged_kwh") or 0)
    return kwh


def _average_house_consumption_kw(
    history_store: FoxcoreHistoryStore, now: datetime, lookback_hours: float = 48.0
) -> ConsumptionEstimate:
    """Estimate the household's average consumption rate from recent history.

    Feeds the "is it safe to wait for a cheaper price slot" check - deferring
    grid-charging only makes sense if the reserve can plausibly survive the
    wait.

    A history row is only trusted if its grid_import_kwh is a real reading
    (not None) - grid import is the one figure present in essentially every
    real Home Assistant Energy Dashboard config, so a None there means this
    15-minute slot genuinely captured nothing (first sample after a restart,
    a detected counter reset, or no matching source entities at all), not
    "this household doesn't track that category". Gating validity on row
    COUNT alone (the previous behaviour) let all-None rows silently coerce
    to 0 and dilute the average toward zero instead of being excluded -
    confirmed live: this returned exactly 0.0 all day on a household with a
    fully-configured Energy Dashboard, which made the reserve-safety check
    below structurally unable to ever fire (its own threshold degenerated to
    0). status="not_configured"/"insufficient_history" let the caller show
    *why* no number is available instead of a bare, indistinguishable None.
    """
    rows = history_store.query_range(now - timedelta(hours=lookback_hours), now)
    valid_rows = [row for row in rows if row.get("grid_import_kwh") is not None]
    valid_hours = len(valid_rows) / 4.0  # each row is one 15-minute slot
    if not valid_rows:
        return ConsumptionEstimate(None, 0.0, "not_configured")
    if valid_hours < MIN_CONSUMPTION_HISTORY_HOURS:
        return ConsumptionEstimate(None, valid_hours, "insufficient_history")
    total_kwh = sum(_row_house_consumption_kwh(row) for row in valid_rows)
    return ConsumptionEstimate(max(0.0, total_kwh) / valid_hours, valid_hours, "ok")


class HourlyConsumptionEstimate(NamedTuple):
    """profile_kw[h] is the learned (or flat-fallback) consumption rate for
    LOCAL hour-of-day h (0-23). status mirrors ConsumptionEstimate.status
    verbatim - every bucket that can't stand on its own falls back to the
    same flat estimate, so once that estimate is "ok" every bucket has at
    least a value; when it isn't, every bucket is None too."""

    profile_kw: list[float | None]
    status: str


def _hourly_consumption_profile_kw(
    history_store: FoxcoreHistoryStore,
    now: datetime,
    fallback: ConsumptionEstimate,
    lookback_days: float = DEFAULT_CONSUMPTION_PROFILE_LOOKBACK_DAYS,
) -> HourlyConsumptionEstimate:
    """Same energy-balance identity and same grid_import_kwh-is-not-None
    validity gate as _average_house_consumption_kw, bucketed by LOCAL
    hour-of-day instead of summed flat across the whole window.

    `fallback` is _average_house_consumption_kw's own result for `now` -
    pass it in rather than recomputing a flat average a second time. Any
    hour bucket with fewer than MIN_CONSUMPTION_PROFILE_BUCKET_DAYS distinct
    calendar days behind it falls back to fallback.avg_kw for that hour
    specifically, not the whole profile.
    """
    rows = history_store.query_range(now - timedelta(days=lookback_days), now)
    valid_rows = [row for row in rows if row.get("grid_import_kwh") is not None]
    if not valid_rows:
        return HourlyConsumptionEstimate([None] * 24, "not_configured")

    buckets: dict[int, list[tuple[Any, dict[str, Any]]]] = {hour: [] for hour in range(24)}
    for row in valid_rows:
        start_utc = dt_util.parse_datetime(str(row.get("slot_start_utc") or ""))
        if start_utc is None:
            continue
        local = dt_util.as_local(start_utc)
        buckets[local.hour].append((local.date(), row))

    profile: list[float | None] = []
    for hour in range(24):
        entries = buckets[hour]
        distinct_days = {day for day, _ in entries}
        if len(distinct_days) < MIN_CONSUMPTION_PROFILE_BUCKET_DAYS:
            profile.append(fallback.avg_kw)
            continue
        bucket_hours = len(entries) / 4.0
        total_kwh = sum(_row_house_consumption_kwh(row) for _, row in entries)
        profile.append(max(0.0, total_kwh) / bucket_hours)

    return HourlyConsumptionEstimate(profile, fallback.status)


def _integrate_hourly_profile_kwh(
    profile_kw: list[float | None], start: datetime, hours: float
) -> float | None:
    """Sum profile_kw across `hours` REAL hours starting at `start`,
    walking local-hour boundaries so a partial first/last hour only
    contributes its actual overlap fraction. Returns None the moment any
    touched hour has no value at all, rather than silently treating a hole
    as 0 consumption - the caller then falls back to the flat rate for the
    whole window instead of mixing learned and zero-assumed hours.

    Der Cursor laeuft in UTC, der Stundeneimer kommt ueber
    dt_util.as_local(cursor).hour - genau wie in _reserve_depletion_at und
    _project_solar_fed_ac_coverage_kwh, den beiden anderen Stellen, die
    dieselbe Frage beantworten.

    WARUM (27.08.2026, Sanierungsplan Stufe 2b): vorher lief der Cursor
    LOKAL, und `hours` wurde damit als Wanduhrzeit abgeschritten. Der
    Aufrufer uebergibt aber eine ECHTE Zeitspanne (hours_until_solar_relief
    ist die Differenz zweier Zeitpunkte). In einer Umstellungsnacht gehen
    Wanduhr und echte Zeit um eine Stunde auseinander, und die Funktion
    griff dann in die falschen Stundeneimer. Die Summe war also
    vollstaendig, aber ueber die falschen Stunden - der Fehler ist die
    Differenz ZWEIER Stundenwerte, kein Bruchteil der Summe:

        29.03. (Nacht 1 h kuerzer): die nicht existierende Stunde 02 wird
        mitgezaehlt, die letzte echte Stunde faellt hinten runter.
        25.10. (Nacht 1 h laenger): die doppelt durchlebte Stunde 02 wird
        nur einmal gezaehlt, dafuer haengt hinten eine Stunde zu viel dran.

    Am gemessenen Hausprofil (HOUSE_PROFILE in tests/test_foxdure_control.py,
    am 21.08.2026 real von der Anlage gelesen), Nachtfenster 22-08 Uhr:
        29.03.: 2,58 statt 2,82 kWh Reservebedarf  ->  -8,3 %
        25.10.: 3,39 statt 3,25 kWh                ->  +4,3 %

    Klein - aber keine Anzeige. reserve_required_kwh geht ueber sensor.py in
    FOXevvcs _storage_surplus_budget, und dessen Hysterese ist 0,25/0,75 kWh
    breit: die 0,235 kWh vom Fruehjahr sind fast die halbe Bandbreite, und
    sitzt das Budget am Rand, kippt diese eine Zahl das Tor. Dazu fuenf
    weitere Abnehmer, darunter reserve_insufficient (die Notladung feuert
    dann nicht) und der Reserve-Skip (eine Ladegelegenheit faellt aus).

    Die naechste Umstellung (25.10.2026) liegt auf der SICHEREN Seite - zu
    viel Reserve schadet nicht. Scharf wird die andere Richtung: 29.03.2027.

    Nebenwirkung, die niemand einzeln "entdecken" soll: vorher konnte am
    29.03. ein Loch in Stunde 02 die ganze Bemessung auf die Flatrate
    werfen - fuer eine Stunde, die es an dem Tag gar nicht gibt. Am 25.10.
    muss ein Loch in Stunde 02 dagegen weiterhin None liefern, sie findet
    zweimal statt.

    `start` darf in jeder Zone stehen - die as_utc-Zeile unten normalisiert.
    Der Parameter hiess bis zum 27.08.2026 `start_local` und meinte es auch
    so; der Name faellt weg, weil ein vergessener UTC-Aufrufer sonst still
    falsch rechnete.

    Die Nullschritt-Klemme unten ist mit UTC-Cursor UNERREICHBAR: step_hours
    liegt dann beweisbar in (0, 1]. Sie steht als Riegel gegen einen
    Rueckbau auf einen lokalen Cursor da, nicht als aktive Absicherung -
    _reserve_depletion_at fuehrt dieselbe Zeile aus demselben Grund.
    """
    if hours <= 0:
        return 0.0
    remaining = hours
    cursor = dt_util.as_utc(start)
    total_kwh = 0.0
    # Deckel gegen eine Endlosschleife, NICHT gegen zu wenige Schritte: bei
    # Schritten <= 1 h reichen ceil(hours)+2 Durchgaenge, int(hours)+3 passte
    # also exakt - mit null Reserve. Wer die Schrittweite je aendert (etwa
    # auf Viertelstunden), bekaeme mit dem knappen Deckel eine stille
    # TEILSUMME statt eines Fehlers. Deshalb grosszuegig; die Schleife endet
    # ohnehin ueber `remaining`.
    for _ in range(int(hours) + 8):
        if remaining <= 1e-9:
            break
        local_hour = dt_util.as_local(cursor).hour
        rate = profile_kw[local_hour] if local_hour < len(profile_kw) else None
        if rate is None:
            return None
        next_boundary = (cursor + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        step_hours = (next_boundary - cursor).total_seconds() / 3600
        if step_hours <= 0:
            step_hours = 1.0
        slice_hours = min(remaining, step_hours)
        total_kwh += rate * slice_hours
        cursor += timedelta(hours=slice_hours)
        remaining -= slice_hours
    return total_kwh


# ---- FOXcore ha_foxdure.py Zeilen 11329-11352: die Helfer _number und _round ----
def _normalize_text(value: Any) -> str:
    return str(value or "").strip().lower()


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        text = str(value).strip().replace(",", ".")
        if _normalize_text(text) in {"", "unknown", "unavailable", "none", "null"}:
            return None
        number = float(text)
    except (TypeError, ValueError):
        return None
    return number if number == number else None


def _round(value: Any, digits: int) -> float | None:
    number = _number(value)
    return None if number is None else round(number, digits)


# ---- FOXcore ha_foxdure.py Zeilen 11423-11544: die Deutung der Projektion ("voll um", "Ueberschuss ab") ----
# Toleranz der Klemm-Waagerechte. Die Karte rechnete mit 0,02 kWh, weil das
# Backend die Reihe auf zwei Stellen rundete BEVOR sie ankam. Hier liegt die
# Reihe ungerundet vor, die Waagerechte ist also exakt - die Toleranz bleibt
# trotzdem stehen, damit ein spaeterer Rundungsschritt die Aussage nicht
# stillschweigend kippt.
_VOLL_TOLERANZ_KWH = 0.02
# 0,01 kWh je Viertelstunde = 40 W Dauerleistung. Darunter ist es Rauschen
# der stuendlich aufgeloesten Prognose, kein Ueberschuss (Hausregel: eine
# Erkennungsschwelle ohne Abstand flattert).
_UEBERSCHUSS_SCHWELLE_KWH = 0.01
_UEBERSCHUSS_HORIZONT_H = 24


def deute_solarprojektion(
    solar_fed_series: list[tuple[datetime, float]],
    solar_fed_cap_kwh: float | None,
    now: datetime,
    solar_hourly_kwh_by_start: dict[datetime, float],
    consumption_profile_kw: list[float | None],
    avg_consumption_kw: float | None,
) -> dict[str, Any]:
    """"Voll um" und "Ueberschuss ab" - EINE Rechnung fuer Anzeige UND Entscheider.

    REGEL 10.09.2026: eine Zahl fuer Entscheider und Anzeige
    (docs/betreiberregel_eine_zahl_2026-09-10.md).

    Diese beiden Aussagen wurden bis zum 10.09.2026 in der Dashboard-Karte
    gerechnet (_solarUtilisationView, JavaScript). Damit gab es DREI
    Vorausschauen auf dieselbe Zukunft in zwei Sprachen, und die Zahl, die der
    Betreiber als Entscheidungstraeger wollte, war fuer FOXplugs - das die
    Maschine tatsaechlich plant - unerreichbar. Der Drift war belegt und nicht
    befuerchtet: Aufgabe #257, die Karte meldete "Voll um 13:00" bei 5,05 von
    9,93 kWh.

    GENAUER ALS VORHER, nicht nur verschoben: die Karte deutete die
    VEROEFFENTLICHTE Reihe, und die ist gegen das 16-KB-Attributlimit auf
    Stundenschritte ausgeduennt ([::4] beim Verbraucher). Hier liegt die volle
    15-Minuten-Aufloesung an, in der die Projektion ohnehin rechnet.

    Die Ableitung je Slot ist WORTGLEICH die der Projektion (Stundenwert
    geviertelt, Verbrauchsprofil nach lokaler Stunde, sonst der Schnitt) -
    absichtlich nicht "aehnlich": zwei Ableitungen desselben Slots waeren
    wieder genau der Drift, den diese Funktion abschafft.

    Rueckgabe - alle Zeiten als ISO-Zeichenkette in UTC, oder None:
      voll_um / voll_kwh / schon_voll
      ueberschuss_ab / ueberschuss_bis / ueberschuss_kwh
    """
    leer: dict[str, Any] = {
        "voll_um": None, "voll_kwh": None, "schon_voll": False,
        "ueberschuss_ab": None, "ueberschuss_bis": None, "ueberschuss_kwh": None,
        # Die Tagesspitze traegt die ERSATZZEILE der Kachel ("Tageshoch 7,2 von
        # 9,9"), wenn es kein "voll um" gibt. Sie gehoert deshalb hierher und
        # nicht in die Karte: sonst rechnete die Karte doch wieder selbst,
        # bloss an einer kleineren Stelle.
        "spitze_kwh": None,
    }
    punkte = [(t, k) for t, k in (solar_fed_series or []) if isinstance(k, (int, float))]
    if not punkte:
        return leer
    raus = dict(leer)

    # ---- "Voll um": die erste echte Klemm-Waagerechte -------------------
    # Drei aufeinanderfolgende Punkte auf demselben Wert, nicht ein einzelner
    # Gipfel. Und der Wert muss die Klemme ERREICHEN: eine Waagerechte
    # entsteht auch, wenn die Sonne ab Mittag genau den Verbrauch deckt -
    # das ist ein Bilanz-Plateau und keine volle Batterie (#257).
    if len(punkte) >= 3:
        spitze = max(k for _t, k in punkte)
        raus["spitze_kwh"] = _round(spitze, 2)
        auf_spitze = lambda k: abs(k - spitze) <= _VOLL_TOLERANZ_KWH  # noqa: E731
        for i in range(len(punkte) - 2):
            if auf_spitze(punkte[i][1]) and auf_spitze(punkte[i + 1][1]) and auf_spitze(punkte[i + 2][1]):
                raus["voll_um"] = punkte[i][0].isoformat()
                raus["voll_kwh"] = _round(spitze, 2)
                raus["schon_voll"] = punkte[i][0] <= now + timedelta(seconds=60)
                break
        # Eine Spitze von 0 ist keine volle Batterie, sondern eine leere Reihe.
        if raus["voll_kwh"] is not None and raus["voll_kwh"] <= 0.05:
            raus["voll_um"] = raus["voll_kwh"] = None
            raus["schon_voll"] = False
        decke = _number(solar_fed_cap_kwh)
        if (
            raus["voll_um"] is not None
            and decke is not None
            and decke > 0
            and raus["voll_kwh"] < decke - 0.05
        ):
            raus["voll_um"] = raus["voll_kwh"] = None
            raus["schon_voll"] = False

    # ---- "Ueberschuss ab": der ERSTE zusammenhaengende Abschnitt --------
    # Bewusst nur der erste: "heute ab 10:15" ist eine Handlungsanweisung,
    # eine Liste aller Fenster der naechsten zwei Tage waere eine Tabelle.
    horizont = now + timedelta(hours=_UEBERSCHUSS_HORIZONT_H)
    summe = 0.0
    for slot_start, _k in punkte:
        if slot_start > horizont:
            break
        stunde = slot_start.replace(minute=0, second=0, microsecond=0)
        sonne = solar_hourly_kwh_by_start.get(stunde, 0.0) / 4
        lokale_stunde = dt_util.as_local(slot_start).hour
        rate = (
            consumption_profile_kw[lokale_stunde]
            if lokale_stunde < len(consumption_profile_kw)
            else None
        )
        if rate is None:
            rate = avg_consumption_kw
        ueberschuss = sonne - (rate or 0.0) / 4
        if ueberschuss > _UEBERSCHUSS_SCHWELLE_KWH:
            if raus["ueberschuss_ab"] is None:
                raus["ueberschuss_ab"] = slot_start.isoformat()
            raus["ueberschuss_bis"] = (slot_start + timedelta(minutes=15)).isoformat()
            summe += ueberschuss
        elif raus["ueberschuss_ab"] is not None:
            break
    raus["ueberschuss_kwh"] = _round(summe, 2) if raus["ueberschuss_ab"] else None
    return raus


# ======================================================================
# FOXhome (Baustein 6c): DER TAKT DER HAUS- UND SPEICHERZAHLEN
#
# In FOXcore setzt FOXdures _tick die Stuecke darueber zusammen, mitten in seiner Regelung (alle 3,3 s). Hier steht nur, was die
# Zahlen braucht, in FOXcores Reihenfolge und mit FOXcores Zeilennummern (ha_foxdure.py, Commit 6fb9aec). Die Speicher kommen als
# Eingang an ihren Eigenschaften (H16) statt aus FOXcores Geraeteliste und Zendure-Schnappschuessen; die Abgabedecke ebenso.
# ======================================================================
@dataclass(frozen=True)
class Speicher:
    """FOXhome: ein Speicher an seinen Eigenschaften (H16), so wie FOXdures Schleife ihn liest (ha_foxdure.py 6401-6449).

    schluessel        FOXcores device_key (die Seriennummer) - nur zur Zuordnung, gerechnet wird damit nicht
    kapazitaet_kwh    die Kapazitaet (FOXcore: battery_capacity_kwh des Schnappschusses, sonst capacity_kwh der Einstellung);
                      None oder <= 0 heisst unbekannt, dann zaehlt der Speicher nirgends mit
    ladestand_prozent der Ladestand (soc_percent); None heisst unbekannt, ebenso
    boden_prozent     der Entladeboden (discharge_reserve_soc_percent, FOXcores Vorgabe 10)
    max_prozent       die Obergrenze (max_soc_percent, FOXcores Vorgabe 100)
    mit_modulen       ob der Speicher eigene Module hat (solar_fed, FOXcores Vorgabe True, sonst die Erkennung): er zaehlt dann
                      zum Solar-Pool der Projektion, sonst zum AC-Pool
    Die Reihenfolge der Liste zaehlt (Summen in Gleitkomma): FOXcores Reihenfolge der Geraete.
    """

    schluessel: str
    kapazitaet_kwh: float | None
    ladestand_prozent: float | None
    boden_prozent: float = 10.0
    max_prozent: float = 100.0
    mit_modulen: bool = True


def _jetzt_utc(jetzt: datetime) -> datetime:
    """FOXhome: die Zeit des Takts in UTC - an der Stelle von datetime.now(timezone.utc) (ha_foxdure.py 5970). Ohne Zone waere sie
    mehrdeutig."""
    if not isinstance(jetzt, datetime) or jetzt.tzinfo is None:
        raise ValueError("FOXhome: die Zeit des Takts braucht Datum, Uhrzeit und Zone")
    return jetzt.astimezone(timezone.utc)


def zahlen(
    history_store: FoxcoreHistoryStore,
    jetzt: datetime,
    forecast_data: Any,
    speicher: Sequence[Speicher],
    global_target_soc_percent: float = 100.0,
    fleet_discharge_ceiling_w: float | None = None,
) -> dict[str, Any]:
    """FOXhome: die Haus- und Speicherzahlen eines Takts, wie FOXdures _tick sie in seine Zusammenfassung legt.

    history_store              die Ablage des Energieverlaufs (query_range), FOXcores Datei oder FOXhomes verlauf_ablage
    jetzt                      die Zeit des Takts mit Zone (FOXcore: datetime.now(timezone.utc) am Anfang des Takts)
    forecast_data              die Prognose als Objekt mit last_forecast (FOXsun, echte Instanz; die Plan-Instanz wirft, #296)
    speicher                   die Speicher an ihren Eigenschaften, in FOXcores Reihenfolge
    global_target_soc_percent  FOXdures Ladeziel (target_soc_percent, Vorgabe 100); je Speicher gilt min(Ziel, Obergrenze)
    fleet_discharge_ceiling_w  die Abgabedecke der Flotte - ein Eingang (H16), sie wird nur durchgereicht

    Zurueck kommen die Felder der Zusammenfassung, in FOXcores Reihenfolge: avg_house_consumption_kw,
    hourly_consumption_profile_kw, total_reserve_configured_kwh, fleet_discharge_ceiling_w, day_balance, voll_um, voll_kwh,
    schon_voll, ueberschuss_ab, ueberschuss_bis, ueberschuss_kwh, spitze_kwh, solar_fed_cap_kwh.
    """
    now = _jetzt_utc(jetzt)
    # 6362-6378: die Startwerte der Schleife (total_available_kwh, storage_headroom_total_kwh, autarky_projection_devices)
    total_available_kwh = 0.0
    storage_headroom_total_kwh = 0.0
    autarky_projection_devices: list[tuple[str, bool, float, float, float]] = []
    # 6401-6449: die Schleife ueber die Geraete, nur ihre Rechnung. Den Ladestand und die Kapazitaet holte FOXcore aus dem
    # Schnappschuss (6416-6419), solar_fed aus der Erkennung (6412-6414) - das bringt der Speicher als Eigenschaft mit.
    for s in speicher:
        key = s.schluessel
        dev_soc = s.ladestand_prozent
        dev_capacity_kwh = s.kapazitaet_kwh
        if dev_capacity_kwh is None or dev_capacity_kwh <= 0 or dev_soc is None:
            continue
        dev_reserve = s.boden_prozent
        total_available_kwh += max(0.0, dev_capacity_kwh * (dev_soc - dev_reserve) / 100)
        autarky_projection_devices.append(
            (key, bool(s.mit_modulen), dev_capacity_kwh, dev_capacity_kwh * dev_soc / 100, dev_reserve)
        )
        dev_effective_target = min(global_target_soc_percent, s.max_prozent)
        dev_gap = max(0.0, dev_capacity_kwh * (dev_effective_target - dev_soc) / 100)
        storage_headroom_total_kwh += dev_gap
    # 6454-6463: Hausmittel, Hausprofil, die Stundenkurve der Prognose. FOXcore baut die Ablage hier selbst (FoxcoreHistoryStore(hass),
    # Zeile 6454); hier kommt sie herein.
    consumption_estimate = _average_house_consumption_kw(history_store, now)
    avg_consumption_kw = consumption_estimate.avg_kw
    hourly_consumption_profile = _hourly_consumption_profile_kw(history_store, now, consumption_estimate)
    solar_hourly_by_start, solar_forecast_days = parse_solar_forecast(forecast_data)
    # 6469-6476: die Tagesbilanz
    day_balance = _compute_day_balance(
        hourly_consumption_profile.profile_kw,
        avg_consumption_kw,
        solar_hourly_by_start,
        total_available_kwh,
        storage_headroom_total_kwh,
        now,
    )
    # 10215-10217: ist ein Verbrauch bekannt?
    consumption_known = avg_consumption_kw is not None or any(
        v is not None for v in hourly_consumption_profile.profile_kw
    )
    # 10226-10280: die Projektion. FOXcore nahm die Reihe des Autarkie-Tors (6876-6904), wenn es gelaufen war (Speicher bekannt,
    # Hausmittel > 0), sonst rechnete es sie hier mit den Geraeten aus Pass 1 neu (10241-10259). Beide Listen tragen im Nativbetrieb
    # dieselben Tupel in derselben Reihenfolge (Kapazitaet, Ladestand und Boden aus demselben Schnappschuss, solar_fed aus derselben
    # Erkennung), und beide Wege rufen dieselbe Funktion mit denselben Argumenten: hier steht der Weg einmal. Ein Fehler darin
    # laesst die Projektion leer (FOXcore: _LOGGER.exception, der Takt laeuft weiter).
    solar_fed_cap_kwh: float | None = None
    solarprojektion: dict[str, Any] = deute_solarprojektion([], None, now, {}, [], None)
    if consumption_known:
        try:
            solar_fed_projected, ac_coverage_projected, solar_fed_cap_kwh = _project_solar_fed_ac_coverage_kwh(
                autarky_projection_devices,
                now,
                AVAILABLE_ENERGY_PROJECTION_HORIZON_HOURS,
                solar_hourly_by_start,
                hourly_consumption_profile.profile_kw,
                avg_consumption_kw,
            )
            solarprojektion = deute_solarprojektion(
                solar_fed_projected,
                solar_fed_cap_kwh,
                now,
                solar_hourly_by_start,
                hourly_consumption_profile.profile_kw,
                avg_consumption_kw,
            )
        except Exception:  # noqa: BLE001
            _LOGGER.exception("FOXdure solar-fed/AC-coverage projection failed")
    # 10423-10474: die Felder der Zusammenfassung, in FOXcores Reihenfolge (dazwischen stehen dort Felder der Regelung)
    return {
        "avg_house_consumption_kw": _round(avg_consumption_kw, 3),
        "hourly_consumption_profile_kw": [_round(v, 3) for v in hourly_consumption_profile.profile_kw],
        "total_reserve_configured_kwh": _round(total_available_kwh, 2),
        # 10327/10463: FOXcore rechnet die Decke in _fleet_rollup aus seinen Geraetezeilen (Nennleistung ueber dem wirksamen Boden,
        # nur erreichbare Geraete, 0 bei Not-Aus). Hier ist sie ein Eingang (H16) und geht unveraendert durch.
        "fleet_discharge_ceiling_w": fleet_discharge_ceiling_w,
        "day_balance": day_balance,
        **solarprojektion,
        "solar_fed_cap_kwh": _round(solar_fed_cap_kwh, 2),
    }


# Die vier Felder, die die Geraete (5a) aus FOXhomes eigenen Haus- und Speicherzahlen bekommen (geraete_eigen._eingaben; FOXplugs las
# sie aus FOXdures Zusammenfassung, kern/geraete.py _tick_locked), und die Felder der Projektion fuer die Meldungen (5b,
# geraete_eigen.projektion_aus). Bis Stufe 2d, Schritt 8 (Teil 8c1, 10.12.2026) stand die Liste der vier Felder auch als FOXDURE_FELDER
# in schatten_geraete.py (der Auszug aus FOXdures Zusammenfassung), und die Meldung "Sonne morgen" konnte die Projektion aus den
# Attributen von sensor.foxcore_foxdure_speicherladen lesen.
GERAETE_FELDER = ("hourly_consumption_profile_kw", "avg_house_consumption_kw", "day_balance", "fleet_discharge_ceiling_w")
PROJEKTION_FELDER = ("voll_um", "voll_kwh", "schon_voll", "ueberschuss_ab", "ueberschuss_bis", "ueberschuss_kwh", "spitze_kwh")
