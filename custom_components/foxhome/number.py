"""Die Zahlen von FOXhome: nur die Ladeleistung der Box (Teil 5 der Uebernahme von FOXcar, 3b Box stellen, 04.12.2026).

Regel V13 gilt weiter: nur mit dem Schalter "Box stellen uebernehmen", nur diese Entitaet. number.foxcar_ladeleistung wie FOXcores
number.foxwallbox_ladeleistung: 1380 bis 11000 W in Schritten von 1 W (die Box rastet auf ihre Stufen, der Kern rundet aufs 230-V-Raster
ab), Schieber. Nicht verfuegbar, solange die Verriegelung von FOXhomes Box zu ist.

Seit Baustein 5 (Uebernahme von FOXplugs, 05.12.2026): mit dem eigenen Schalter "Geraete uebernehmen" auch die Zahlen von FOXdev
(number.foxdev_suchfenster und je Geraet number.foxdev_<Dose>_zyklusdauer, geraete_eigen.foxdev_zahlen; neue Geraete kommen nach einem
Takt dazu, wie bei FOXcore). Box und Geraete sind unabhaengig.

Seit Stufe 5c1 der Gliederung (12.12.2026): mit dem Auto die drei Zahlen der Einstellungen am Geraet FOXcar (Vorklima Vorlauf, Reserve,
Akku netto; foxcar_einstellungen.py), Eingabefeld wie die Helfer, die sie abloesen.
"""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode

from . import teile
from .box_eigen import BoxEntitaet
from .foxcar_einstellungen import NUMBER, EinstellungEntitaet, FELDER, einstellungen_von, schluessel
from .kern import box as B


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    entitaeten = []
    box = getattr(entry.runtime_data, "box_eigen", None)
    if box is not None:
        entitaeten.append(FoxcarLadeleistung(box, entry.entry_id))
    geraete = getattr(entry.runtime_data, "geraete_eigen", None)
    if geraete is not None:  # Baustein 5 uebernommen
        from .geraete_eigen import foxdev_zahlen

        entitaeten += foxdev_zahlen(geraete, entry.entry_id)
        geraete.neue_entitaeten = async_add_entities
        from .ueberschuss_eigen import zahlen

        entitaeten += zahlen(getattr(entry.runtime_data, "ueberschuss", None), entry.entry_id)  # seit 0.21.0: je Ueberschussgeraet
    e = einstellungen_von(entry)
    if e is not None:  # Stufe 5c1: die Zahlen der Einstellungen des Autos
        entitaeten += [EinstellungZahl(e, entry.entry_id, k) for k in schluessel(NUMBER)]
    if entitaeten:
        teile.hinzufuegen(entry, async_add_entities, entitaeten)  # Stufe 4c: je Teil


class FoxcarLadeleistung(BoxEntitaet, NumberEntity):
    SCHLUESSEL = "sollwert"
    _plattform = "number"
    _attr_native_min_value = B.MIN_STUFE_W
    _attr_native_max_value = B.VOLL_W
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "W"
    _attr_mode = NumberMode.SLIDER

    def __init__(self, box, entry_id: str) -> None:
        self._einrichten(box, entry_id, "ladeleistung", "Ladeleistung", "mdi:speedometer")

    @property
    def native_value(self):
        return self._box.anzeige.get("sollwert")

    async def async_set_native_value(self, value: float) -> None:
        await self._box.bedienen_warten("leistung", float(value), mensch=self._von_mensch())


class EinstellungZahl(EinstellungEntitaet, NumberEntity):
    """Stufe 5c1: eine Zahl der Einstellungen des Autos (Bereich, Schritt und Einheit wie der Helfer, den sie abloest)."""

    _attr_mode = NumberMode.BOX

    def __init__(self, einstellungen, entry_id: str, schluessel: str) -> None:
        self._einrichten(einstellungen, entry_id, schluessel)
        lo, hi, schritt, einheit = FELDER[schluessel].bereich
        self._attr_native_min_value = lo
        self._attr_native_max_value = hi
        self._attr_native_step = schritt
        self._attr_native_unit_of_measurement = einheit

    @property
    def native_value(self):
        return self._wert

    async def async_set_native_value(self, value: float) -> None:
        self._setzen(value)
