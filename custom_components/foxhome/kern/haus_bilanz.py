# FOXhome, Baustein 6c Stufe 1 (03.12.2026): FOXcores Bilanz (Hausverbrauch, Einspeisung) als Kern.
#
# Eigene Quelle seit Stufe 2 der Gliederung (09.12.2026, docs/gliederung_plan_2026-12-08.md, 7). Entstanden Wort fuer Wort aus FOXcore
# custom_components/foxcore/ha_live.py (Commit 6fb9aec) mit werkzeuge/haus_speicher_port.py, ohne die Zendure-Teile (DEVICE_PROFILES,
# _device_snapshots, HomeAssistantDevicesData). Abweichungen von damals sind im Text mit "FOXhome:" markiert. Das Werkzeug und die
# Gegenprobe gegen FOXcores Code (werkzeuge/haus_speicher_gegenprobe.py) sind in Rente, zuletzt im Commit 1267de7. Die Datei wird jetzt
# direkt gepflegt.
"""Native Home Assistant live and Zendure snapshots for FOXcore."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

# FOXhome: FOXcores fleet_math.py steht wortgleich in kern/flotte.py (gleicher Port). Kein homeassistant im Kern (Regel BAU): die
# Typnamen aus HA bleiben als Any stehen, damit jede Zeile darunter bleibt. hass ist die Anbindung (states.get - genau das, was diese
# Datei an HA liest), entry ein Objekt mit options wie der ConfigEntry, State ein Zustand mit entity_id und state.
from . import flotte as fleet_math

ConfigEntry = Any
HomeAssistant = Any
State = Any

# Keep in sync with manifest.json's "version".
VERSION = "0.1.0"

LIVE_SOURCES: dict[str, tuple[str, ...]] = {
    # Seit Stufe 6b der Gliederung ohne die fest verdrahteten Rueckfaelle einer Anlage (Netzzaehler und Hausverbrauchs-Vorlage): der
    # Netzzaehler kommt aus der Einrichtung (_grid_sources), der Hausverbrauch aus der Bilanz. Ein Haushalt kann beide als Rueckfall
    # eintragen (schatten_haus_speicher liest sie aus der privaten Datei anlage.py).
    "grid_power": (),
    "house_power": (),
    # The rest are intentionally EMPTY - they used to list zendure_ha's own
    # aggregate entities (sensor.solarflow_*_solar_input_power,
    # sensor.batterieeingangsleistung_gesamt/batterieausgangsleistung_gesamt,
    # the manager's power/global_soc/available_kwh/total_kwh) plus a
    # couple of other externally-sourced helper sensors (a total-percent sensor aka
    # "Zendure Gesamt Prozent", sensor.leistung, sensor.verfugbare_energie,
    # sensor.gesamtkapazitat_batterie), which made FOXcore's own per-device
    # computation below (_sum_devices/_weighted_soc over DEVICE_PROFILES, real
    # per-device data independent of any other integration) unreachable dead
    # code in practice - since _first_number always prefers whichever tuple
    # entry it finds first, and those external entities were essentially
    # always available. Now that FOXdure can take over control of these
    # devices directly (see ha_foxdure_direct.py) and zendure_ha has been
    # retired entirely, none of those entities exist anymore anyway (confirmed
    # via live lookup - all return 404) - an empty tuple here means
    # _first_number/_sum_numbers always return None and the fallback below
    # always runs, computed purely from the individual Zendure devices' own
    # sensors.
    "solar_power": (),
    "battery_charge": (),
    "battery_discharge": (),
    "battery_power": (),
    "battery_soc": (),
    "battery_available": (),
    "battery_capacity": (),
}

# FOXhome: hier standen DEVICE_PROFILES (die drei Zendure-Speicher mit Seriennummer, Name, Modell und je 15 Entitaeten von
# zendure_ha) und _zendure_source (welche Quelle FOXdures Einstellung waehlt). Beides ist Zendure-Arbeit (H16: Regeln an
# Eigenschaften, nie an einem bestimmten Geraet) und bleibt in FOXcore; die Speicher reicht die Anbindung herein (_snapshots).


class HomeAssistantLiveData:
    """Build FOXcore live payloads from Home Assistant entities."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, native_manager: Any = None) -> None:
        self._hass = hass
        self._entry = entry
        self._native = native_manager

    def _snapshots(self) -> list[dict[str, Any]]:
        # FOXhome: die Speicher kommen von der Anbindung (native_manager.snapshots(): je Speicher ein dict mit seinen Eigenschaften,
        # H16). FOXcore las hier seinen Zendure-Manager (Nativbetrieb, so auf der Anlage) oder sonst die Entitaeten von zendure_ha
        # (DEVICE_PROFILES, _device_snapshots) - beides bleibt draussen. Ohne Anbindung gibt es keine Speicher.
        if self._native is not None:
            return self._native.snapshots()
        return []

    def takt(self, jetzt: datetime) -> dict[str, Any]:
        """Return the FOXcore live data shape without the add-on API.

        FOXhome: an der Stelle von async_update (dort ohne await), `jetzt` ist die Zeit des Takts mit Zone (FOXcore: datetime.now).
        """
        devices = self._snapshots()
        grid_power = _netzleistung(self._hass, self._entry)  # FOXhome (0.22.1): mit Einheit und Vorzeichen; FOXcore: _first_number
        house = _first_number(self._hass, LIVE_SOURCES["house_power"])
        solar = _sum_numbers(self._hass, LIVE_SOURCES["solar_power"])
        charge = _first_number(self._hass, LIVE_SOURCES["battery_charge"])
        discharge = _first_number(self._hass, LIVE_SOURCES["battery_discharge"])
        signed_battery_power = _first_number(self._hass, LIVE_SOURCES["battery_power"])

        if solar is None:
            solar = _sum_devices(devices, "solar_power_w")
        if charge is None:
            charge = _sum_devices(devices, "battery_charge_flow_w")
        if discharge is None:
            discharge = _sum_devices(devices, "battery_discharge_w", "output_w")
        if signed_battery_power is None and (charge is not None or discharge is not None):
            signed_battery_power = float(discharge or 0) - float(charge or 0)

        # Der Netzzaehler kommt aus der Einstellung (_grid_sources: die Einstellung zuerst, seit 09.09.; dahinter die Rueckfaelle aus
        # LIVE_SOURCES, seit Stufe 6b nur noch, wenn ein Haushalt sie eintraegt). House consumption is DERIVED from the energy balance
        # whenever the meter reading is available (seit 07.08.; davor zuerst die Vorlage, die nur alle 5 s rechnete): dieselbe Rechnung
        # wie die Vorlage, mit den schnellsten Quellen (Zaehler und Geraete).
        if grid_power is not None:
            # ohne Zaehler bleibt house der Rueckfall aus LIVE_SOURCES["house_power"] (seit Stufe 6b nur, wenn ein Haushalt ihn eintraegt)
            house = max(float(solar or 0) + float(grid_power) + float(signed_battery_power or 0), 0.0)

        grid_import = max(float(grid_power or 0), 0.0) if grid_power is not None else None
        grid_export = max(-float(grid_power or 0), 0.0) if grid_power is not None else None
        local_supply = None
        if house is not None and grid_import is not None:
            local_supply = max(float(house) - float(grid_import), 0.0)

        battery_soc = _first_number(self._hass, LIVE_SOURCES["battery_soc"])
        if battery_soc is None:
            battery_soc = _weighted_soc(devices)
        available = _first_number(self._hass, LIVE_SOURCES["battery_available"])
        if available is None:
            available = _sum_devices(devices, "battery_available_kwh")
        capacity = _first_number(self._hass, LIVE_SOURCES["battery_capacity"])
        if capacity is None:
            capacity = _sum_devices(devices, "battery_capacity_kwh")

        # Fast, display-only per-device telemetry - same underlying data as
        # ha_foxdure.py's own device_results (native mode: the same
        # ZendureNativeManager.snapshots() this whole method already reads),
        # just carried on COORD_LIVE's much shorter refresh interval instead
        # of COORD_FOXDURE's (60s, since that coordinator's tick also makes
        # real dispatch decisions and writes to hardware - it can't be sped
        # up for display purposes alone without also dispatching more often).
        # Keyed by serial (== FOXdure's device_key in native mode) so the
        # dashboard can overlay these fresher numbers onto the FOXdure
        # Manager tile/Energiefluss without touching anything control-
        # related (Ziel/Leistung/Start-Stop stay tied to the slower,
        # authoritative FOXdure tick).
        device_telemetry = [
            {
                "serial": d.get("serial"),
                "solar_load_w": _round(_number(d.get("solar_power_w")), 1),
                "pack_charge_w": _round(_number(d.get("battery_charge_flow_w")), 1),
                "pack_discharge_w": _round(_number(d.get("battery_discharge_w")), 1),
                "to_home_w": _round(_number(d.get("output_w")), 1),
                "soc_percent": _round(_number(d.get("soc_percent")), 1),
            }
            for d in devices
            if isinstance(d, dict) and d.get("serial")
        ]

        return {
            "health": {
                "status": "ok",
                "version": VERSION,
                "source": "homeassistant",
                "updated_at": _jetzt_utc(jetzt).isoformat(timespec="seconds"),  # FOXhome: die Zeit des Takts von aussen
            },
            "energy_flow": {
                "source": "homeassistant",
                "solar_power_w": _round(solar, 1),
                "grid_power_w": _round(grid_power, 1),
                "grid_import_w": _round(grid_import, 1),
                "grid_export_w": _round(grid_export, 1),
                "house_consumption_w": _round(house, 1),
                "homeassistant_house_power_w": _round(house, 1),
                "battery_charge_w": _round(charge, 1),
                "battery_discharge_w": _round(discharge, 1),
                "battery_power_w": _round(signed_battery_power, 1),
                "battery_soc_percent": _round(battery_soc, 1),
                "battery_available_kwh": _round(available, 2),
                "battery_capacity_kwh": _round(capacity, 2),
                "local_house_supply_w": _round(local_supply, 1),
                "balance_adjusted": False,
                "source_entities": _source_entities(self._hass, LIVE_SOURCES),
                "devices": device_telemetry,
            },
        }


# FOXhome: hier standen HomeAssistantDevicesData (FOXcores Koordinator der Geraeteuebersicht) und _device_snapshots (die
# Schnappschuesse aus den Entitaeten von zendure_ha nach DEVICE_PROFILES). Beides ist Zendure-Arbeit und bleibt in FOXcore.


def _source_entities(hass: HomeAssistant, sources: dict[str, tuple[str, ...]]) -> dict[str, str | None]:
    return {key: _first_entity_id(hass, entity_ids) for key, entity_ids in sources.items()}


def _first_entity_id(hass: HomeAssistant, entity_ids: tuple[str, ...]) -> str | None:
    state = _first_state(hass, entity_ids)
    return state.entity_id if state is not None else None


def _first_state(hass: HomeAssistant, entity_ids: tuple[str, ...]) -> State | None:
    for entity_id in entity_ids:
        state = hass.states.get(entity_id)
        if state is not None and _usable_state(state):
            return state
    return None


def _first_number(hass: HomeAssistant, entity_ids: tuple[str, ...]) -> float | None:
    for entity_id in entity_ids:
        state = hass.states.get(entity_id)
        if state is None:
            continue
        value = _number(state.state)
        if value is not None:
            return value
    return None


def _sum_numbers(hass: HomeAssistant, entity_ids: tuple[str, ...]) -> float | None:
    total = 0.0
    found = False
    for entity_id in entity_ids:
        state = hass.states.get(entity_id)
        if state is None:
            continue
        value = _number(state.state)
        if value is None:
            continue
        total += value
        found = True
    return total if found else None


# Beide Rechnungen stehen seit dem 27.08.2026 in fleet_math.py (Stufe 2d).
# Sie standen vorher hier UND in sensor.py, und die Fassung dort hatte den
# Mischzweig nicht. Die Geraeteauswahl bleibt beim Aufrufer - sensor.py
# filtert bewusst anders als dieser Livekanal.
_sum_devices = fleet_math.sum_devices
_weighted_soc = fleet_math.weighted_soc


def _usable_state(state: State) -> bool:
    return str(state.state).strip().lower() not in {"", "unknown", "unavailable", "none", "null"}


def _number(value: Any) -> float | None:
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


def _round(value: Any, digits: int) -> float | None:
    number = _number(value)
    if number is None:
        return None
    rounded = round(number, digits)
    return int(rounded) if digits == 0 else rounded


def _grid_sources(entry: ConfigEntry) -> tuple[str, ...]:
    """Netzzaehler-Entitaeten in Vorrangfolge: die konfigurierte (foxdure.p1_meter_entity_id) zuerst, dahinter LIVE_SOURCES["grid_power"].

    Die Tabelle ist seit Stufe 6b der Gliederung leer, ausser ein Haushalt traegt einen Rueckfall ein. Ohne Einstellung gilt dann nur
    der Rueckfall; liefert die konfigurierte Entitaet keine Zahl, traegt er weiter (_first_number geht das Tupel der Reihe nach durch).
    Seit 09.09. steht die Einstellung vorn; davor war es umgekehrt, und die Einstellung war wirkungslos, solange die alte Entitaet
    noch existierte.
    """
    konfiguriert = str(
        (entry.options.get("foxdure") or {}).get("p1_meter_entity_id") or ""
    ).strip()
    if not konfiguriert:
        return LIVE_SOURCES["grid_power"]
    return (konfiguriert, *(e for e in LIVE_SOURCES["grid_power"] if e != konfiguriert))


# FOXhome (0.22.1, 18.12.2026): FOXcore las den Netzzaehler als Zahl, wie sie stand (_first_number): immer W und + Bezug. Jetzt mit der
# Einheit wie das Lesen (kern/lesen.py: W oder kW; ohne Angabe W wie bisher; eine andere ist kein Wert, dann gilt die naechste Quelle)
# und dem Vorzeichen der Einrichtung (p1_meter_umgedreht: der Zaehler zaehlt den Bezug negativ; es gilt fuer jede Quelle des Netzes).
_NETZ_EINHEIT = {"W": 1.0, "kW": 1000.0}


def _netzleistung(hass: HomeAssistant, entry: ConfigEntry) -> float | None:
    umgedreht = (entry.options.get("foxdure") or {}).get("p1_meter_umgedreht") is True
    for entity_id in _grid_sources(entry):
        state = hass.states.get(entity_id)
        if state is None:
            continue
        value = _number(state.state)
        if value is None:
            continue
        einheit = (getattr(state, "attributes", None) or {}).get("unit_of_measurement")
        faktor = _NETZ_EINHEIT.get(einheit) if einheit else 1.0
        if faktor is None:
            continue
        value *= faktor
        return -value if umgedreht and value else value
    return None


# ======================================================================
# FOXhome (Baustein 6c): ZEIT, WERTE DER SENSOREN, SPEICHERLISTE
# ======================================================================
def _jetzt_utc(jetzt: datetime) -> datetime:
    """FOXhome: die Zeit des Takts in UTC - an der Stelle von datetime.now(timezone.utc). Ohne Zone waere sie mehrdeutig."""
    if not isinstance(jetzt, datetime) or jetzt.tzinfo is None:
        raise ValueError("FOXhome: die Zeit des Takts braucht Datum, Uhrzeit und Zone")
    return jetzt.astimezone(timezone.utc)


# FOXhome: wortgleich aus FOXcores sensor.py (Zeilen 100-127: _dig, _number, _round), hier mit eigenem Namen, weil diese Datei
# gleichnamige Helfer von ha_live.py traegt, die anders rechnen (_number nimmt dort kein bool, _round(.., 0) gibt dort int).
def _sensor_dig(data: dict[str, Any] | None, *path: str) -> Any:
    current: Any = data or {}
    for key in path:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _sensor_number(value: Any) -> float | None:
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


def _sensor_round(value: Any, digits: int = 2) -> float | None:
    number = _sensor_number(value)
    return None if number is None else round(number, digits)


def hausverbrauch_w(data: dict[str, Any] | None) -> float | None:
    """FOXhome: der Wert von sensor.foxcore_hausverbrauch aus den Daten eines Takts (sensor.py, Beschreibung house_consumption)."""
    return _sensor_round(
        _sensor_dig(data, "energy_flow", "house_consumption_w")
        or _sensor_dig(data, "energy_flow", "homeassistant_house_power_w"),
        1,
    )


def netzeinspeisung_w(data: dict[str, Any] | None) -> float | None:
    """FOXhome: der Wert von sensor.foxcore_netzeinspeisung aus den Daten eines Takts (sensor.py, Beschreibung grid_export)."""
    return _sensor_round(_sensor_dig(data, "energy_flow", "grid_export_w"), 1)


class Speicherliste:
    """FOXhome: die Anbindung der Speicher fuer HomeAssistantLiveData - eine feste Liste von Schnappschuessen (je Speicher ein dict
    mit seinen Eigenschaften: solar_power_w, battery_charge_flow_w, battery_discharge_w, output_w, soc_percent,
    battery_available_kwh, battery_capacity_kwh, serial). Jeder Abruf liefert Kopien, der Kern aendert nichts daran."""

    def __init__(self, schnappschuesse: list[dict[str, Any]] | None = None) -> None:
        self._liste = [dict(s) for s in (schnappschuesse or [])]

    def snapshots(self) -> list[dict[str, Any]]:
        return [dict(s) for s in self._liste]
