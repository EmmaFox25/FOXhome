"""FOXhome, Baustein 6 (Vorbereitung der Uebernahme, 03.12.2026): die Rumpfe der zwei lesenden Dienste.

Mit der Uebernahme von 6a-6d (docs/uebernahme_baustein6_vorbereitung_2026-12-03.md) stellt FOXhome FOXcores zwei lesende Dienste
selbst, mit denselben Namen, demselben Schema und derselben Antwort (FOXcore custom_components/foxcore/__init__.py, Commit 6fb9aec):

  get_access_log              Die Zutritte der letzten Stunden (6d). Der Kern kern/zutritte.py, zusammengesetzt wie in seinem
                              Docstring bei fenster_beginn (FOXcores async_get_access_log): Fenster, Lesen im Executor, Antwort.
                              hours 0,1 bis 720 (Standard 24), limit 1 bis 200 (Standard 20).
  get_solar_forecast_history  Morgenprognose und Ertrag je Tag (6a), aus FOXhomes eigener Datei (verlauf_ablage.query_forecast_days,
                              dieselbe Abfrage wie FOXcores history_store). start_date und end_date als YYYY-MM-DD, sonst
                              ServiceValidationError mit FOXcores Wortlaut.

Angemeldet werden sie in uebernahme.py, seit Stufe 2d der Gliederung, Schritt 8 (10.12.2026) immer (bis dahin nur mit der Uebernahme
von Baustein 6); V13: FOXhome ruft keinen Dienst, diese antworten nur.
"""

from __future__ import annotations

import time
from datetime import date
from typing import Any, Callable, Dict, Optional, Tuple

import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from . import verlauf_ablage as VA
from .kern import zutritte

EIGENE_DATEI = (".storage", VA.DB_FILENAME)  # FOXhomes Energieverlauf, wie schatten_verlauf.EIGENE_DATEI

SCHEMA_ZUTRITTE = vol.Schema({
    vol.Optional("hours"): vol.All(vol.Coerce(float), vol.Range(min=0.1, max=720)),
    vol.Optional("limit"): vol.All(vol.Coerce(int), vol.Range(min=1, max=200)),
})
SCHEMA_PROGNOSEVERLAUF = vol.Schema({
    vol.Required("start_date"): cv.string,
    vol.Required("end_date"): cv.string,
})


async def zutritte_abfragen(hass: HomeAssistant, stunden: float, grenze: int, jetzt_ts: Optional[float] = None) -> dict:
    """FOXcores async_get_access_log mit FOXhomes Kern; jetzt_ts nur fuer die Pruefung (sonst die Uhr wie FOXcore: time.time())."""
    seit = zutritte.fenster_beginn(stunden, time.time() if jetzt_ts is None else jetzt_ts)
    try:
        roh = await hass.async_add_executor_job(zutritte.lies_scans, hass.config.path(zutritte.RECORDER_DATEI), seit)
    except Exception as fehler:  # noqa: BLE001 - als Wert in antwort: sqlite3.Error gibt die Fehlerantwort, alles andere geht weiter
        roh = fehler
    return zutritte.antwort(roh, dr.async_get(hass), grenze)


async def prognoseverlauf_abfragen(hass: HomeAssistant, start_date: Any, end_date: Any) -> dict:
    """FOXcores async_get_solar_forecast_history, aus FOXhomes Datei."""
    start = str(start_date).strip()
    end = str(end_date).strip()
    for value in (start, end):
        try:
            date.fromisoformat(value)
        except ValueError:
            raise ServiceValidationError(f"start_date/end_date muessen YYYY-MM-DD sein, bekommen: {value!r}") from None
    ablage = VA.FoxcoreHistoryStore(hass.config.path(*EIGENE_DATEI))
    days = await hass.async_add_executor_job(ablage.query_forecast_days, start, end)
    return {"days": days}


def lesende_dienste(hass: HomeAssistant) -> Dict[str, Tuple[Callable[[Any], Any], Any]]:
    """Name -> (Rumpf, Schema) fuer uebernahme.lesende_dienste_anmelden."""

    async def get_access_log(call):
        return await zutritte_abfragen(hass, float(call.data.get("hours", 24)), int(call.data.get("limit", 20)))

    async def get_solar_forecast_history(call):
        return await prognoseverlauf_abfragen(hass, call.data["start_date"], call.data["end_date"])

    return {
        "get_access_log": (get_access_log, SCHEMA_ZUTRITTE),
        "get_solar_forecast_history": (get_solar_forecast_history, SCHEMA_PROGNOSEVERLAUF),
    }
