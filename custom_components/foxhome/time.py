"""Die Zeiten von FOXhome (seit Stufe 5c1 der Gliederung, 12.12.2026): die Abfahrten des Autos am Geraet FOXcar (Vorklima 1 Zeit,
Vorklima 2 Zeit; foxcar_einstellungen.py), Uhrzeit ohne Datum wie die Helfer, die sie abloesen. Nur mit dem Auto."""

from __future__ import annotations

from datetime import time as dtime

from homeassistant.components.time import TimeEntity

from . import teile
from .foxcar_einstellungen import TIME, EinstellungEntitaet, einstellungen_von, schluessel


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    e = einstellungen_von(entry)
    if e is None:
        return
    teile.hinzufuegen(entry, async_add_entities, [EinstellungZeit(e, entry.entry_id, k) for k in schluessel(TIME)])


class EinstellungZeit(EinstellungEntitaet, TimeEntity):
    """Stufe 5c1: die Zeit einer Abfahrt (HH:MM:SS)."""

    def __init__(self, einstellungen, entry_id: str, schluessel: str) -> None:
        self._einrichten(einstellungen, entry_id, schluessel)

    @property
    def native_value(self):
        w = self._wert
        if not isinstance(w, str):
            return None
        h, m, s = (int(x) for x in w.split(":"))
        return dtime(h, m, s)

    async def async_set_value(self, value: dtime) -> None:
        self._setzen(value)
