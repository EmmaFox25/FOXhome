"""Die Auswahlen von FOXhome: nur die Phasenwahl der Box (Teil 5 der Uebernahme von FOXcar, 3b Box stellen, 04.12.2026).

Regel V13 gilt weiter: nur mit dem Schalter "Box stellen uebernehmen", nur diese Entitaet. select.foxcar_phasenwahl wie FOXcores
select.foxwallbox_phasenwahl (Automatik, 1-phasig, 3-phasig); sie zeigt die angeforderte Phase vom letzten Takt (seit S3 von FOXhome
selbst an der Box gelesen; ohne eingetragenen Box-Zugang wie vorher an FOXcores Phasenwahl) und stellt ueber die lokale Schnittstelle
der Box (elli.py). Nicht verfuegbar, solange die Verriegelung von FOXhomes Box zu ist oder keine Phase bekannt ist (wie bei FOXcore).

Seit Stufe 5c1 der Gliederung (12.12.2026): mit dem Auto der Lademodus am Geraet FOXcar (offen, sofort, abfahrt, nicht;
foxcar_einstellungen.py). Eine Wahl hier ist eine Wahl wie vorher am Helfer (3a, laden_eigen.py).

Seit 0.21.0 (17.12.2026): je Ueberschussgeraet (Waermepumpe, Heizung) die Wahl aus, an oder Ueberschuss (ueberschuss_eigen.py).
"""

from __future__ import annotations

from homeassistant.components.select import SelectEntity

from . import teile
from .box_eigen import BoxEntitaet
from .foxcar_einstellungen import LADEMODI, SELECT, EinstellungEntitaet, einstellungen_von, schluessel
from .schatten_box import PHASEN


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    entitaeten = []
    box = getattr(entry.runtime_data, "box_eigen", None)
    if box is not None:
        entitaeten.append(FoxcarPhasenwahl(box, entry.entry_id))
    e = einstellungen_von(entry)
    if e is not None:  # Stufe 5c1: der Lademodus
        entitaeten += [EinstellungLademodus(e, entry.entry_id, k) for k in schluessel(SELECT)]
    from .ueberschuss_eigen import auswahlen

    entitaeten += auswahlen(getattr(entry.runtime_data, "ueberschuss", None), entry.entry_id)  # seit 0.21.0
    if entitaeten:
        teile.hinzufuegen(entry, async_add_entities, entitaeten)  # Stufe 4c: je Teil


class FoxcarPhasenwahl(BoxEntitaet, SelectEntity):
    SCHLUESSEL = "phase"
    _plattform = "select"
    _attr_options = list(PHASEN)

    def __init__(self, box, entry_id: str) -> None:
        self._einrichten(box, entry_id, "phasenwahl", "Phasenwahl", "mdi:sine-wave")

    @property
    def current_option(self):
        return self._box.anzeige.get("phase")

    async def async_select_option(self, option: str) -> None:
        wert = PHASEN.get(option)
        if wert is not None:
            await self._box.bedienen_warten("phase", wert, mensch=self._von_mensch())


class EinstellungLademodus(EinstellungEntitaet, SelectEntity):
    """Stufe 5c1: der Lademodus des Autos."""

    _attr_options = list(LADEMODI)

    def __init__(self, einstellungen, entry_id: str, schluessel: str) -> None:
        self._einrichten(einstellungen, entry_id, schluessel)

    @property
    def current_option(self):
        return self._wert

    async def async_select_option(self, option: str) -> None:
        self._setzen(option)
