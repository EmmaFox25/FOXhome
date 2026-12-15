"""Der Parkplatz des Autos (seit Stufe 5c2a der Gliederung, 12.12.2026): device_tracker.foxcar_parkplatz am Geraet FOXcar, die Lage
vom Ende der letzten Fahrt, wie die alte Vorlage des Wallbox-Chats (verfuegbar, wenn Breite und Laenge nicht 0 sind). Die Lage haelt
das Fahrtenbuch (fahrtenbuch_eigen.py) seitdem im eigenen Speicher statt in zwei Helfern. Den Zustand (Zone oder not_home) rechnet HA
aus der Lage wie bei jedem Tracker. Nur mit dem Auto.

Keine Lage in Protokoll, Anzeige oder Meldung; sie steht nur, wie bei der Vorlage, in den Attributen des Trackers."""

from __future__ import annotations

from homeassistant.components.device_tracker import SourceType, TrackerEntity

from . import teile


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    fahrtenbuch = getattr(entry.runtime_data, "fahrtenbuch", None)
    if fahrtenbuch is None:
        return
    teile.hinzufuegen(entry, async_add_entities, [FoxcarParkplatz(fahrtenbuch, entry.entry_id)])


class FoxcarParkplatz(TrackerEntity):
    """Stufe 5c2a: der Parkplatz. Meldet sich nur, wenn sich die Lage aendert (oder sie kommt oder geht)."""

    _attr_has_entity_name = True
    _attr_name = "Parkplatz"
    _attr_icon = "mdi:parking"
    _attr_entity_category = None  # HA fuehrt Tracker ohne Angabe als Diagnose; der Parkplatz ist ein Wert des Autos wie die Vorlage
    _attr_source_type = SourceType.GPS
    _attr_location_accuracy = 0

    def __init__(self, fahrtenbuch, entry_id: str) -> None:
        self._quelle = fahrtenbuch
        self._attr_unique_id = f"{entry_id}_foxcar_parkplatz"
        teile.einordnen(self, entry_id, teile.FOXCAR, "device_tracker.foxcar_parkplatz")
        self._zuletzt = None

    @property
    def available(self) -> bool:
        return self._quelle.parkplatz_lage() is not None

    @property
    def latitude(self):
        lage = self._quelle.parkplatz_lage()
        return None if lage is None else lage[0]

    @property
    def longitude(self):
        lage = self._quelle.parkplatz_lage()
        return None if lage is None else lage[1]

    def _pruefen(self) -> None:
        jetzt = self._quelle.parkplatz_lage()
        if jetzt == self._zuletzt:
            return
        self._zuletzt = jetzt
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self._zuletzt = self._quelle.parkplatz_lage()
        self._quelle.werte_zuhoerer.append(self._pruefen)
        self.async_on_remove(lambda: self._quelle.werte_zuhoerer.remove(self._pruefen))
