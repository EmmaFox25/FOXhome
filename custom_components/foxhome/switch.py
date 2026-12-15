"""Die Schalter von FOXhome: nur die zwei der Box (Teil 5 der Uebernahme von FOXcar, 3b Box stellen, 04.12.2026).

Regel V13 gilt weiter: FOXhome laedt diese Plattform nur mit dem Schalter "Box stellen uebernehmen" (sonst gibt es sie nicht), und sie
legt nur die Entitaeten der Box an. Start/Pause (switch.foxcar_laden) und Not-Aus (switch.foxcar_not_aus) wie FOXcores
switch.foxwallbox_laden und switch.foxwallbox_not_aus_stoppen_und_sperren; sie stellen ueber FOXhomes Box (box_eigen.py) und sind nicht
verfuegbar, solange deren Verriegelung zu ist. Start/Pause ist wie bei FOXcore nur verfuegbar, wenn eine Ladung offen ist und kein
Not-Aus steht.

Seit Baustein 5 (Uebernahme von FOXplugs, 05.12.2026): mit dem eigenen Schalter "Geraete uebernehmen" auch der Hauptschalter von FOXdev
(switch.foxdev_hauptschalter, geraete_eigen.FoxdevHauptschalter: aus = Handbetrieb wie FOXplugs). Box und Geraete sind unabhaengig: die
Entitaeten der Box nur mit 3b, die der Geraete nur mit 5.

Seit Stufe 5c1 der Gliederung (12.12.2026): mit dem Auto die drei Schalter der Einstellungen am Geraet FOXcar (Vorklima 1 und 2, die
Abfahrten an; Auto-Waechter; foxcar_einstellungen.py).
"""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity

from . import teile
from .box_eigen import BoxEntitaet
from .foxcar_einstellungen import SWITCH, EinstellungEntitaet, einstellungen_von, schluessel


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    entitaeten = []
    box = getattr(entry.runtime_data, "box_eigen", None)
    if box is not None:
        entitaeten += [FoxcarLaden(box, entry.entry_id), FoxcarNotAus(box, entry.entry_id)]
    geraete = getattr(entry.runtime_data, "geraete_eigen", None)
    if geraete is not None:  # Baustein 5 uebernommen
        from .geraete_eigen import FoxdevHauptschalter

        entitaeten.append(FoxdevHauptschalter(geraete, entry.entry_id))
    e = einstellungen_von(entry)
    if e is not None:  # Stufe 5c1: die Schalter der Einstellungen des Autos
        entitaeten += [EinstellungSchalter(e, entry.entry_id, k) for k in schluessel(SWITCH)]
    if entitaeten:
        teile.hinzufuegen(entry, async_add_entities, entitaeten)  # Stufe 4c: je Teil


class FoxcarLaden(BoxEntitaet, SwitchEntity):
    SCHLUESSEL = "laden"
    _plattform = "switch"

    def __init__(self, box, entry_id: str) -> None:
        self._einrichten(box, entry_id, "laden", "Laden", "mdi:ev-station")

    @property
    def is_on(self):
        wert = self._box.anzeige.get("laden")
        return None if wert is None else bool(wert)

    async def async_turn_on(self, **kwargs) -> None:
        await self._box.bedienen_warten("laden", True, mensch=self._von_mensch())

    async def async_turn_off(self, **kwargs) -> None:
        await self._box.bedienen_warten("laden", False, mensch=self._von_mensch())


class FoxcarNotAus(BoxEntitaet, SwitchEntity):
    SCHLUESSEL = "notaus"
    _plattform = "switch"

    def __init__(self, box, entry_id: str) -> None:
        self._einrichten(box, entry_id, "not_aus", "Not-Aus", "mdi:alert-octagon")

    @property
    def is_on(self):
        wert = self._box.anzeige.get("notaus")
        return None if wert is None else bool(wert)

    async def async_turn_on(self, **kwargs) -> None:
        await self._box.bedienen_warten("notaus", True, mensch=self._von_mensch())

    async def async_turn_off(self, **kwargs) -> None:
        await self._box.bedienen_warten("notaus", False, mensch=self._von_mensch())


class EinstellungSchalter(EinstellungEntitaet, SwitchEntity):
    """Stufe 5c1: ein Schalter der Einstellungen des Autos (Vorklima 1 und 2, Auto-Waechter)."""

    def __init__(self, einstellungen, entry_id: str, schluessel: str) -> None:
        self._einrichten(einstellungen, entry_id, schluessel)

    @property
    def is_on(self):
        return self._wert

    async def async_turn_on(self, **kwargs) -> None:
        self._setzen(True)

    async def async_turn_off(self, **kwargs) -> None:
        self._setzen(False)
