"""Die Knoepfe von FOXhome: nur "Ladung beenden" der Box (Teil 5 der Uebernahme von FOXcar, 3b Box stellen, 04.12.2026).

Regel V13 gilt weiter: nur mit dem Schalter "Box stellen uebernehmen", nur diese Entitaet. button.foxcar_ladung_beenden wie FOXcores
button.foxwallbox_ladung_beenden (RemoteStop; die Box startet erst nach dem naechsten Einstecken wieder). Nicht verfuegbar, solange die
Verriegelung von FOXhomes Box zu ist.

Seit Stufe 5c1 der Gliederung (12.12.2026): mit dem Auto der Knopf Nachladen am Geraet FOXcar (foxcar_einstellungen.py; der Zustand
ist die Zeit des letzten Drucks wie am input_button, den er abloest).
"""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity

from . import teile
from .box_eigen import BoxEntitaet
from .foxcar_einstellungen import BUTTON, EinstellungEntitaet, einstellungen_von, schluessel


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    entitaeten = []
    box = getattr(entry.runtime_data, "box_eigen", None)
    if box is not None:
        entitaeten.append(FoxcarLadungBeenden(box, entry.entry_id))
    e = einstellungen_von(entry)
    if e is not None:  # Stufe 5c1: der Knopf Nachladen
        entitaeten += [EinstellungKnopf(e, entry.entry_id, k) for k in schluessel(BUTTON)]
    if entitaeten:
        teile.hinzufuegen(entry, async_add_entities, entitaeten)  # Stufe 4c: je Teil


class FoxcarLadungBeenden(BoxEntitaet, ButtonEntity):
    SCHLUESSEL = "beenden"
    _plattform = "button"

    def __init__(self, box, entry_id: str) -> None:
        self._einrichten(box, entry_id, "ladung_beenden", "Ladung beenden", "mdi:stop-circle-outline")

    async def async_press(self) -> None:
        await self._box.bedienen_warten("beenden", mensch=self._von_mensch())


class EinstellungKnopf(EinstellungEntitaet, ButtonEntity):
    """Stufe 5c1: der Knopf Nachladen; ein Druck ist ein neuer Wert (die Zeit), wie am input_button."""

    def __init__(self, einstellungen, entry_id: str, schluessel: str) -> None:
        self._einrichten(einstellungen, entry_id, schluessel)

    async def async_press(self) -> None:
        self._e.druecken(hand=self._von_mensch())
