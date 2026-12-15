"""Die Texte von FOXhome (seit Stufe 5c1 der Gliederung, 12.12.2026): die Wochentage der Abfahrten des Autos am Geraet FOXcar (Vorklima 1
Tage, Vorklima 2 Tage; foxcar_einstellungen.py): Ziffern 1-7 (Montag = 1), hoechstens sieben, leer = einmal, wie die Helfer, die sie
abloesen. Nur mit dem Auto."""

from __future__ import annotations

from homeassistant.components.text import TextEntity, TextMode

from . import teile
from .foxcar_einstellungen import TAGE_MUSTER, TEXT, EinstellungEntitaet, einstellungen_von, schluessel


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    e = einstellungen_von(entry)
    if e is None:
        return
    teile.hinzufuegen(entry, async_add_entities, [EinstellungTage(e, entry.entry_id, k) for k in schluessel(TEXT)])


class EinstellungTage(EinstellungEntitaet, TextEntity):
    """Stufe 5c1: die Wochentage einer Abfahrt."""

    _attr_mode = TextMode.TEXT
    _attr_native_min = 0
    _attr_native_max = 7
    _attr_pattern = TAGE_MUSTER

    def __init__(self, einstellungen, entry_id: str, schluessel: str) -> None:
        self._einrichten(einstellungen, entry_id, schluessel)

    @property
    def native_value(self):
        return self._wert

    async def async_set_value(self, value: str) -> None:
        self._setzen(value)
