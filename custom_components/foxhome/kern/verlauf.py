"""FOXhome, Baustein 6a: FOXcores Energieverlauf als Kern (Viertelstunden aus den Zaehlern, dazu die Prognose je Tag).

Plan Baustein 6 (docs/baustein6_foxcore_quellen_plan_2026-12-02.md, angenommen am 02.12.2026): der Energieverlauf zieht
eins zu eins aus FOXcore nach FOXhome (6a). Vorbild ist FOXcores history_collector.py, Commit 6fb9aec (612 Zeilen).
Die Rechnung ist Wort fuer Wort uebernommen, in derselben Reihenfolge
der Rechenschritte (auch die Reihenfolge der Summanden, damit jede Zahl bitgleich herauskommt); jede Funktion nennt ihr Vorbild.
Gleiches Verhalten belegt werkzeuge/verlauf_gegenprobe.py (FOXcores Code daneben).

Was FOXcore aus Home Assistant liest, bekommt der Kern als Eingang (`Eingang`): die Zustaende der Zaehler, die Gruppen aus
.storage/energy, FOXevvcs Zusammenfassung, FOXsuns Prognose, die Zone von HA und die Zeit. Was FOXcore in seine Datei schreibt und
daraus liest (Zeiger der Zaehler, Viertelstunden, Prognose je Tag), geht ueber die Ablage (`Ablage`, im Betrieb verlauf_ablage.py mit
derselben Datei-Form wie FOXcore). Der Kern selbst oeffnet nichts, wartet nicht und kennt keine Entitaet.

Regel H03 (05.09./10.09.2026: geregelt wird nach Sonne und Speicher, nicht nach dem Preis): Hier steht kein Preis.
FOXcore schreibt je Viertelstunde drei Preise mit (Boersenpreis, Arbeitspreis, Grundpreis). Der Kern reicht weitere Spalten der Zeile
unveraendert durch (`Eingang.beiwerte`) und rechnet nicht mit ihnen; welche Spalten das sind und woher ihre Werte kommen, steht in
verlauf_ablage.py (preisspalten).

Regel H16 (18.09.2026: nichts geraetespezifisch bauen): Zaehler und Entitaeten kommen von aussen, als Gruppen aus
.storage/energy (gruppen_aus_energie) oder eigene. Die Deckel, die FOXcore fuer diesen Haushalt bemessen hat (2,0 kWh je
Viertelstunde, 11 kW der Box), sind Voreinstellungen von `Grenzen`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any, Dict, List, Mapping, Optional, Protocol, Sequence, Tuple
from zoneinfo import ZoneInfo

# history_collector.py, Konstanten oben im Modul (Wortlaut und Datum der Begruendung dort)
ZEIGER_HOECHSTALTER_MIN = 20.0  # METER_CURSOR_MAX_AGE_MIN (H6, 13.08.2026): aelter heisst mindestens ein Takt fehlt
AUTO_ZUSCHLAG = 1.2              # EV_METER_DELTA_HEADROOM (#269): die Zusammenfassung ist bis zu einen FOXevvc-Takt alt
SLOT_STUNDEN = 0.25              # SLOT_HOURS
MORGEN_STUNDE = 6                # FORECAST_MORNING_HOUR (#241): ab dieser Ortsstunde wird die Morgenprognose festgehalten
AUFBEWAHRUNG_TAGE = 730          # _collect_sync: prune_older_than(now - timedelta(days=730))
IST_TAGE = 14                    # _collect_forecast_accuracy: forecast_dates_missing_actual(today, limit=14)
NUR_ANZEIGE = "nur_anzeige"      # solar_window.NUR_ANZEIGE_ATTR (#296)

# _collect_sync: groups, in FOXcores Reihenfolge (sie bestimmt die Reihenfolge der Meldungen)
GRUPPEN = ("grid_import_kwh", "grid_export_kwh", "solar_kwh", "battery_charge_kwh", "battery_discharge_kwh")
# _read_energy_source_entities: Topf in .storage/energy -> Gruppe
TOEPFE = (("imports", "grid_import_kwh"), ("exports", "grid_export_kwh"), ("solar", "solar_kwh"),
          ("battery_charge", "battery_charge_kwh"), ("battery_discharge", "battery_discharge_kwh"))
# _collect_sync: die vier Zaehler aus FOXevvcs Zusammenfassung (Spalte, Feld), in FOXcores Reihenfolge
AUTO_ZAEHLER = (("ev_charged_kwh", "total_charged_kwh"), ("ev_delivered_kwh", "total_delivered_kwh"),
                ("ev_grid_kwh", "total_grid_charged_kwh"), ("ev_storage_kwh", "total_storage_charged_kwh"))
# Was der Kern selbst in eine Zeile schreibt; alles andere kommt als Beiwert von aussen
SPALTEN = GRUPPEN + tuple(spalte for spalte, _ in AUTO_ZAEHLER) + ("ev_simulated",)


@dataclass(frozen=True)
class Grenzen:
    """Die beiden Deckel, die FOXcore fuer diesen Haushalt bemessen hat (H16: Voreinstellung statt fester Zahl).

    haus_deckel_kwh: METER_DELTA_PLAUSIBLE_MAX_KWH, "sized for THIS household" (Speicher hoechstens ~2,8 kW, kleiner Hausanschluss).
    auto_rueckfall_w: EV_METER_FALLBACK_MAX_W, die Decke der Box (#269); groesser eingestellt gewinnt die Einstellung, kleiner nicht.
    """

    haus_deckel_kwh: float = 2.0
    auto_rueckfall_w: float = 11000.0


GRENZEN = Grenzen()


class Ablage(Protocol):
    """Was der Kern von der Datei braucht: die Methoden von FOXcores FoxcoreHistoryStore, die history_collector ruft (gleiche Namen,
    gleiche Bedeutung; im Betrieb verlauf_ablage.VerlaufAblage)."""

    def get_meter_cursor(self, entity_id: str) -> Optional[Tuple[float, Optional[datetime]]]: ...

    def set_meter_cursor(self, entity_id: str, value_kwh: float, now: datetime) -> None: ...

    def record_slot(self, slot_start: datetime, **spalten: Any) -> None: ...

    def record_forecast_morning(self, date: str, forecast_kwh: float, recorded_at: datetime) -> bool: ...

    def forecast_dates_missing_actual(self, before_date: str, limit: int = 14) -> List[str]: ...

    def sum_solar_kwh(self, start: datetime, end: datetime) -> Optional[float]: ...

    def record_forecast_actual(self, date: str, actual_kwh: float, recorded_at: datetime) -> None: ...

    def prune_older_than(self, cutoff: datetime) -> int: ...


@dataclass(frozen=True)
class Eingang:
    """Ein Takt: was FOXcores _collect_sync in diesem Augenblick aus HA liest.

    slot_start: Beginn der abgelaufenen Viertelstunde, UTC (slot_anfang aus der Zeit des Ausloesers).
    jetzt: die Zeit der Lesung, UTC (FOXcore: datetime.now(timezone.utc) im Executor); stempelt die Zeiger und die Prognose je Tag.
    gruppen: Gruppe -> Entitaeten in ihrer Reihenfolge (gruppen_aus_energie oder eigene); fehlende Gruppen sind leer.
    zustaende: Entitaet -> Zustand, wie hass.states.get(e).state ihn hat; fehlt eine Entitaet (oder steht None), gibt es sie nicht.
    auto: FOXevvcs last_summary (vehicle_mode, max_charging_power_w und die vier total_*_kwh); None wie FOXcore ohne FOXevvc.
    beiwerte: weitere Spalten der Zeile, unveraendert in die Ablage (im Betrieb die drei Preise, verlauf_ablage.preisspalten).
    prognose: FOXsuns last_forecast der echten Instanz ({"ok", "today": {"date", "energy_kwh"}, ...}); None ohne Prognose.
    prognose_nur_anzeige: die Quelle ist als Anzeige markiert (Instanz mit nur_anzeige, die Plan-Prognose; #296).
    zone: HAs Zeitzone (Name wie hass.config.time_zone oder tzinfo); ungueltig oder leer heisst UTC wie in FOXcore.
    """

    slot_start: datetime
    jetzt: datetime
    gruppen: Mapping[str, Sequence[str]] = field(default_factory=dict)
    zustaende: Mapping[str, Any] = field(default_factory=dict)
    auto: Optional[Mapping[str, Any]] = None
    beiwerte: Mapping[str, Any] = field(default_factory=dict)
    prognose: Any = None
    prognose_nur_anzeige: bool = False
    zone: Any = "UTC"


@dataclass
class Ergebnis:
    """Was ein Takt getan hat. meldungen sind FOXcores Log-Zeilen als Tupel (Stufe, Art, Werte...), in derselben Reihenfolge."""

    zeile: Dict[str, Any] = field(default_factory=dict)  # wie an record_slot gegeben, ohne slot_start
    meldungen: List[Tuple[Any, ...]] = field(default_factory=list)
    morgen: Optional[Tuple[str, float]] = None  # (Tag, kWh), wenn dieser Takt die Morgenprognose geschrieben hat
    ist: List[Tuple[str, float]] = field(default_factory=list)  # (Tag, kWh) je nachgetragenem Istwert
    geraeumt: Optional[int] = None  # Zahl der geleerten Zeilen, wenn dieser Takt aufgeraeumt hat


# ----------------------------------------------------------------------------------------------------------------------
# Kleine Rechnungen (history_collector.py, Funktionen oben im Modul)
# ----------------------------------------------------------------------------------------------------------------------
def zahl(value: Any) -> Optional[float]:
    """history_collector._number, wortgleich."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        text = str(value).strip().replace(",", ".")
        if text.lower() in {"", "unknown", "unavailable", "none", "null"}:
            return None
        number = float(text)
    except (TypeError, ValueError):
        return None
    return number if number == number else None


def zone_von(name: Any) -> tzinfo:
    """history_collector._local_timezone: ZoneInfo(str(time_zone or "UTC")), UTC als Notnagel. Ein tzinfo gilt, wie es ist."""
    if isinstance(name, tzinfo):
        return name
    try:
        return ZoneInfo(str(name or "UTC"))
    except Exception:  # noqa: BLE001 - wie FOXcore: eine ungueltige Zone darf den Takt nicht reissen
        return ZoneInfo("UTC")


def auto_deckel_kwh(max_charging_power_w: Any, grenzen: Grenzen = GRENZEN) -> float:
    """history_collector._ev_ceiling_kwh: was die Box in einer Viertelstunde hoechstens durchlassen kann (#269)."""
    configured = zahl(max_charging_power_w) or 0.0
    power_w = max(configured, grenzen.auto_rueckfall_w)
    return power_w / 1000.0 * SLOT_STUNDEN * AUTO_ZUSCHLAG


def deckel_kwh(gruppe: str, auto_deckel: float, auto_echt: bool, grenzen: Grenzen = GRENZEN) -> float:
    """history_collector._plausible_max_kwh: der Deckel dieser Zaehlergruppe (#269)."""
    if gruppe.startswith("ev_"):
        return auto_deckel
    if gruppe == "grid_import_kwh" and auto_echt:
        return grenzen.haus_deckel_kwh + auto_deckel
    return grenzen.haus_deckel_kwh


def zeiger_veraltet(zuletzt: Optional[datetime], jetzt: datetime) -> bool:
    """history_collector._cursor_is_stale: ohne Zeit oder aelter als 20 min (H6)."""
    if zuletzt is None:
        return True
    return (jetzt - zuletzt) > timedelta(minutes=ZEIGER_HOECHSTALTER_MIN)


def gruppen_aus_energie(roh: Any) -> Dict[str, List[str]]:
    """history_collector._read_energy_source_entities, ohne das Lesen der Datei.

    roh ist der Inhalt von .storage/energy (json.load). Fehlt die Datei oder ist sie kein JSON, gibt der Aufrufer {} (FOXcore faengt
    OSError und JSONDecodeError und liefert leere Gruppen); alles andere wirft wie in FOXcore (etwa eine Datei mit null).
    Heraus kommen die Gruppen des Takts (grid_import_kwh, ...) in der Reihenfolge der Quellen, ohne Doppelte.
    """
    result: Dict[str, List[str]] = {"imports": [], "exports": [], "solar": [], "battery_charge": [], "battery_discharge": []}
    sources = roh.get("data", {}).get("energy_sources")
    if isinstance(sources, list):

        def add(bucket: List[str], value: Any) -> None:
            text = str(value or "").strip()
            if text and text not in bucket:
                bucket.append(text)

        for source in sources:
            if not isinstance(source, dict):
                continue
            source_type = source.get("type")
            if source_type == "grid":
                add(result["imports"], source.get("stat_energy_from"))
                add(result["exports"], source.get("stat_energy_to"))
                for flow in source.get("flow_from") or []:
                    add(result["imports"], flow.get("stat_energy_from"))
                for flow in source.get("flow_to") or []:
                    add(result["exports"], flow.get("stat_energy_to"))
            elif source_type == "solar":
                add(result["solar"], source.get("stat_energy_from"))
            elif source_type == "battery":
                add(result["battery_discharge"], source.get("stat_energy_from"))
                add(result["battery_charge"], source.get("stat_energy_to"))
    return {gruppe: result[topf] for topf, gruppe in TOEPFE}


def slot_anfang(ausloeser: datetime) -> datetime:
    """history_collector._async_collect: die abgelaufene Viertelstunde zur Zeit des Ausloesers (FOXcore: hh:00/15/30/45:10 Ortszeit)."""
    now_utc = ausloeser.astimezone(timezone.utc)
    slot_start = now_utc.replace(second=0, microsecond=0) - timedelta(minutes=15)
    return slot_start.replace(minute=(slot_start.minute // 15) * 15)


def gruppe_delta_kwh(ablage: Ablage, gruppe: str, entitaeten: Sequence[str], zustaende: Mapping[str, Any], jetzt: datetime,
                     deckel: float, meldungen: List[Tuple[Any, ...]]) -> Optional[float]:
    """history_collector._group_delta_kwh: die Viertelstunde einer Gruppe, mit einem Zeiger je Entitaet ("{gruppe}:{entitaet}")."""
    total = 0.0
    any_known = False
    for entity_id in entitaeten:
        current = zahl(zustaende.get(entity_id))
        cursor_key = f"{gruppe}:{entity_id}"
        cursor = ablage.get_meter_cursor(cursor_key)
        if current is not None:
            ablage.set_meter_cursor(cursor_key, current, jetzt)
        if current is None or cursor is None:
            continue
        previous, last_seen = cursor
        if zeiger_veraltet(last_seen, jetzt):
            # H6: der Zeiger ist aelter als ein Takt - der Sprung wuerde die ganze Luecke in diese Viertelstunde legen
            continue
        delta = current - previous
        if delta < 0:
            # Zaehler zurueckgesetzt oder getauscht: nur dieser Beitrag faellt weg
            continue
        if delta > deckel:
            meldungen.append(("warning", "unplausibel", delta, cursor_key, previous, current, deckel))
            continue
        total += delta
        any_known = True
    return total if any_known else None


def nur_anzeige(prognose: Any, instanz_nur_anzeige: bool) -> Optional[str]:
    """solar_window.pruefe_entscheidungsquelle als Frage: "instanz" bzw. "kurve", wenn die Quelle eine Anzeige ist, sonst None."""
    if instanz_nur_anzeige:
        return "instanz"
    if isinstance(prognose, dict) and (prognose.get(NUR_ANZEIGE) or prognose.get("plan")):
        return "kurve"
    return None


# ----------------------------------------------------------------------------------------------------------------------
# Der Takt (history_collector.FoxcoreHistoryCollector._collect_sync und _collect_forecast_accuracy)
# ----------------------------------------------------------------------------------------------------------------------
def takt(ablage: Ablage, eingang: Eingang, grenzen: Grenzen = GRENZEN, erg: Optional[Ergebnis] = None) -> Ergebnis:
    """_collect_sync: eine Viertelstunde in die Ablage, danach die Prognose je Tag und einmal am Tag das Aufraeumen.

    Wirft dort, wo FOXcore wirft (etwa bei einer kaputten Prognose); was bis dahin geschrieben ist, bleibt geschrieben - wie in FOXcore,
    dessen _async_collect den Fehler nur meldet. Wer ein `erg` mitgibt, sieht darin auch nach einer Ausnahme, was bis dahin geschah.
    """
    for name in eingang.beiwerte:
        if name in SPALTEN:
            raise ValueError(f"Beiwert {name!r} ist eine Spalte des Kerns")
    erg = Ergebnis() if erg is None else erg
    slot_start, now = eingang.slot_start, eingang.jetzt
    zustaende = eingang.zustaende
    # #269: die Zusammenfassung VOR den Hausgruppen, der Deckel des Netzbezugs haengt am Modus
    evvc_summary = eingang.auto or {}
    ev_mode_raw = str(evvc_summary.get("vehicle_mode") or "").strip().lower()
    ev_is_real = ev_mode_raw == "real"
    ev_ceiling_kwh = auto_deckel_kwh(evvc_summary.get("max_charging_power_w"), grenzen)
    deltas: Dict[str, Optional[float]] = {
        gruppe: gruppe_delta_kwh(ablage, gruppe, list(eingang.gruppen.get(gruppe) or ()), zustaende, now,
                                 deckel_kwh(gruppe, ev_ceiling_kwh, ev_is_real, grenzen), erg.meldungen)
        for gruppe in GRUPPEN
    }

    # Die vier Zaehler aus FOXevvc (#199, #223, #269, #286): je ein Zeiger, der Schluessel traegt den Modus
    ev_mode = "real" if ev_is_real else "sim"
    for key, current in [(spalte, zahl(evvc_summary.get(feld))) for spalte, feld in AUTO_ZAEHLER]:
        cursor_key = f"group:{key}" if ev_mode == "sim" else f"group:{key}:real"
        if current is None:
            deltas[key] = None
            continue
        cursor = ablage.get_meter_cursor(cursor_key)
        ablage.set_meter_cursor(cursor_key, current, now)
        if cursor is None:
            deltas[key] = None
            continue
        previous, last_seen = cursor
        if zeiger_veraltet(last_seen, now):
            deltas[key] = None
            continue
        delta = current - previous
        if delta > ev_ceiling_kwh:
            erg.meldungen.append(("warning", "unplausibel", delta, cursor_key, previous, current, ev_ceiling_kwh))
            deltas[key] = None
            continue
        deltas[key] = delta if delta >= 0 else None

    # #250: das Flag gehoert an die Viertelstunde; nur ein gelesenes "real" ergibt 0, ohne Modus None
    vehicle_mode = str(evvc_summary.get("vehicle_mode") or "").strip().lower()
    ev_simulated = None if not vehicle_mode else (0 if vehicle_mode == "real" else 1)

    # #223: der Netzanteil im echten Betrieb ist hoechstens der Netzbezug derselben Viertelstunde
    if ev_simulated == 0 and deltas.get("ev_grid_kwh") is None:
        ev_charged_delta = deltas.get("ev_charged_kwh")
        grid_delta = deltas.get("grid_import_kwh")
        if ev_charged_delta is not None and grid_delta is not None:
            deltas["ev_grid_kwh"] = min(max(0.0, ev_charged_delta), max(0.0, grid_delta))

    erg.zeile = {
        "grid_import_kwh": deltas["grid_import_kwh"],
        "grid_export_kwh": deltas["grid_export_kwh"],
        "solar_kwh": deltas["solar_kwh"],
        "battery_charge_kwh": deltas["battery_charge_kwh"],
        "battery_discharge_kwh": deltas["battery_discharge_kwh"],
        "ev_charged_kwh": deltas["ev_charged_kwh"],
        "ev_delivered_kwh": deltas["ev_delivered_kwh"],
        "ev_grid_kwh": deltas["ev_grid_kwh"],
        "ev_storage_kwh": deltas["ev_storage_kwh"],
        "ev_simulated": ev_simulated,
        **dict(eingang.beiwerte),
    }
    ablage.record_slot(slot_start, **erg.zeile)

    prognose_je_tag(ablage, eingang, erg)

    # Einmal am Tag (03:00 UTC) die Energiespalten alter Zeilen leeren; die Beiwerte bleiben (#206)
    if slot_start.hour == 3 and slot_start.minute == 0:
        removed = ablage.prune_older_than(now - timedelta(days=AUFBEWAHRUNG_TAGE))
        erg.geraeumt = removed
        if removed:
            erg.meldungen.append(("debug", "geraeumt", removed))
    return erg


def prognose_je_tag(ablage: Ablage, eingang: Eingang, erg: Ergebnis) -> None:
    """_collect_forecast_accuracy (#241): je Tag die Morgenprognose (erster Takt ab 06:00 Ortszeit) und der Istwert der Tage davor."""
    slot_start, now = eingang.slot_start, eingang.jetzt
    local = slot_start.astimezone(zone_von(eingang.zone))  # dt_util.as_local
    today = local.date().isoformat()

    if local.hour >= MORGEN_STUNDE:
        art = nur_anzeige(eingang.prognose, eingang.prognose_nur_anzeige)
        if art is not None:
            # #296: eine Planzahl darf nicht in die Buchfuehrung (der Lernfaktor rechnet daraus); verworfen und gemeldet
            erg.meldungen.append(("error", "nur_anzeige", art))
            return
        forecast = eingang.prognose or {}
        day = forecast.get("today") if isinstance(forecast.get("today"), dict) else None
        forecast_kwh = zahl(day.get("energy_kwh")) if isinstance(day, dict) else None
        # das Datum mitpruefen: last_forecast ist ein Zwischenspeicher, nach einem Ausfall ueber Mitternacht stuende dort gestern
        forecast_date = str(day.get("date") or "") if isinstance(day, dict) else ""
        if forecast_kwh is not None and forecast_date == today and forecast.get("ok"):
            if ablage.record_forecast_morning(today, forecast_kwh, now):
                erg.morgen = (today, forecast_kwh)
                erg.meldungen.append(("debug", "morgen", today, forecast_kwh))

    # Istwerte einmal je Stunde nachtragen, nur fuer Tage vor heute, aus den Viertelstunden derselben Datei
    if slot_start.minute != 0:
        return
    for date_str in ablage.forecast_dates_missing_actual(today, limit=IST_TAGE):
        try:
            day_date = datetime.fromisoformat(date_str).date()
        except ValueError:
            continue
        tz = zone_von(eingang.zone)
        start_local = datetime(day_date.year, day_date.month, day_date.day, tzinfo=tz)
        next_date = day_date + timedelta(days=1)
        end_local = datetime(next_date.year, next_date.month, next_date.day, tzinfo=tz)
        total = ablage.sum_solar_kwh(start_local.astimezone(timezone.utc), end_local.astimezone(timezone.utc))
        if total is None:
            # keine einzige Zeile: offen lassen statt 0 kWh zu behaupten (#206)
            continue
        ablage.record_forecast_actual(date_str, total, now)
        erg.ist.append((date_str, total))
