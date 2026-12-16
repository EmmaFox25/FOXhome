"""Die Sensoren von FOXhome: der Status des Lesesystems (Stufe 1), seit Baustein 1 Stufe 3 der Schatten der
Ladestand-Schaetzung (`FoxhomeLadestandSchatten`) und seit Baustein 2 Stufe 3 der Schatten von Anzeige und Meldungen
(`FoxhomeMeldungenSchatten`).

Er zeigt, ob gelesen wird, welche Viertelstunde zuletzt geschrieben ist, wie viele Viertelstunden und Ereignisse in der Datei
stehen und welche Groessen gerade keinen Wert liefern. Er meldet sich nur je Viertelstunde (siehe Lesesystem.takt). Die
wechselnden Angaben stehen nicht im Recorder (Regel H18: nichts aufzeichnen, was niemand braucht).

Das feste Attribut `katalog` ist die Zuordnung Groesse -> Entitaet. Die Dashboard-Karte liest damit die Quellen selbst, live.

Keinen dieser Sensoren fragt HA ab (`_attr_should_poll = False`, 01.12.2026; beim Box-Schatten seit 5e172e5). Ohne die Zeile ruft HA
jeden Sensor alle 30 s ab und schreibt ihn neu; hat sich seit seiner letzten Meldung still eine Angabe geaendert, auch eine, die nicht
im Recorder steht, wird daraus eine Zeile im Recorder. Kein Leser braucht das: Die Karte liest am Lesesystem Katalog, Zustand und
Fehler, am Ladestand-Schatten Wert, Fehler und `uebernommen`, am Meldungen-Schatten `uebernommen`; das meldet jeder Sensor selbst. Die
FOXcar-Entitaeten melden jede Aenderung ihres Werts selbst, `vom_auto` und "erreicht um" zur vollen Minute wie HAs Vorlagen. Was ein
Sensor sonst zeigt (etwa die Werte des Kerns), ist der Stand seiner letzten Meldung.

Seit Stufe 1 der Gliederung (09.12.2026, teile.py) haengt jeder Sensor an seinem Geraet (FOXhome, FOXsun, FOXcar, FOXcar Box) und traegt
einen Namen ohne Geraet; HA zeigt "Geraet Name", also dieselben Namen wie vorher, an der Box "FOXcar Box ...". Lesesystem und Schatten
stehen als Diagnose da. Die entity_id setzt jeder Sensor selbst (teile.einordnen), sie ist dieselbe wie vorher.

Seit Stufe 2c (09.12.2026) legt die Einrichtung die 11 Schatten-Sensoren nicht mehr an (async_setup_entry); die Karte liest seit 0.18.77
statt `uebernommen` FOXhomes eigene Entitaeten. Was oben ueber die Schatten steht, gilt bis dahin.
Seit Stufe 2d, Schritt 8 (10.12.2026) gehen die Klassen selbst, je mit dem Vergleich ihres Schattens: Box, Geraete (5a und 5b), Verlauf
(6a), Prognose (6b), Haus und Speicher (6c), Ladestand (1), Meldungen (2), Laden (3a), Fahrtenbuch (4a) und zuletzt (Teil 8d-C) die der
PV-Rechnung (4b, `FoxhomePvSchatten`).
"""

from __future__ import annotations

from datetime import datetime, timezone

import json

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory

from . import teile
from .katalog import als_liste, bedienung, dienste, dienste_geraete, prognose_tage
from .kern import einrichtung
from .kern import prognose_anzeige as KA
from .schatten import iso


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    # Stufe 2c der Gliederung (09.12.2026): Die 11 Schatten-Sensoren aus der Uebernahmezeit legt FOXhome nicht mehr an. FOXcore ist seit
    # S8 aus, es gibt nichts mehr zu vergleichen. Ihre Eintraege nimmt teile.schatten_vergessen aus der Registry. Die Klassen blieben bis
    # Stufe 2d als Fenster der Pruefungen auf die Schatten; seit Schritt 8 (10.12.2026) gehen sie je mit dem Vergleich ihres Schattens (als
    # letzte die der PV-Rechnung, Teil 8d-C). Den Befund der Zugangsprobe der Box zeigt seitdem das Lesesystem (box_zugang).
    teile.schatten_vergessen(hass, entry.entry_id)
    entitaeten = [FoxhomeLesesystem(entry.runtime_data, entry.entry_id)]
    if getattr(entry.runtime_data, "laden", None) is not None:
        # Teil 3, 3a: Ladeziel, Startzeit, Vorklimatisierung, Nachladen (der Kern statt 7 Vorlagen); seit Stufe 2d, Schritt 8 immer
        entitaeten.extend(laden_entitaeten(entry.runtime_data.laden, entry.entry_id))
    if getattr(entry.runtime_data, "schatten", None) is not None and getattr(entry.runtime_data, "meldungen", None) is not None:
        entitaeten.extend(foxcar_entitaeten(entry.runtime_data.schatten, entry.runtime_data.meldungen, entry.entry_id))
    if getattr(entry.runtime_data, "fahrtenbuch", None) is not None:
        # Teil 2, 4a: die Merkzettel des Fahrtenbuchs (FOXhomes Speicher); seit Stufe 2d, Schritt 8 immer (bis dahin nur mit FOXcar)
        entitaeten.append(FoxcarFahrt(entry.runtime_data.fahrtenbuch, entry.entry_id, "fahrt", "Fahrt", "mdi:car"))
        # Stufe 5c2a (12.12.2026): der km-Stand; den Versatz haelt FOXhome seitdem selbst (der Parkplatz: device_tracker.py)
        entitaeten.append(FoxcarKmStand(entry.runtime_data.fahrtenbuch, entry.entry_id, "km_stand", "km-Stand", "mdi:counter"))
    if getattr(entry.runtime_data, "pv", None) is not None:
        # Teil 1, 4b: FOXhomes eigene PV-Rechnung, Nachfolger der drei MQTT-Sensoren; seit Stufe 2d, Schritt 8 immer (bis dahin nur mit
        # FOXcar, ueber den Schatten der PV-Rechnung: pv.eigen)
        entitaeten.extend(klasse(entry.runtime_data.pv, entry.entry_id) for klasse in FOXSUN_PV)
    if getattr(entry.runtime_data, "prognose", None) is not None:
        # Baustein 6 uebernommen: FOXhomes eigene Solarprognose, Nachfolger von FOXcores sieben Sensoren; ohne die eigene Prognose (ihre
        # Einrichtung warf) gibt es sie nicht. Bis Stufe 2d, Schritt 8 hing das am Schatten der Prognose: nur mit der Uebernahme.
        entitaeten.extend(klasse(entry.runtime_data.prognose, entry.entry_id) for klasse in FOXSUN_PROGNOSE)
    if getattr(entry.runtime_data, "haus_speicher", None) is not None:
        # Baustein 6: FOXhomes eigene Bilanz, Nachfolger von FOXcores zwei Sensoren; bis Stufe 2d, Schritt 8 nur mit der Uebernahme,
        # seitdem immer, wenn die Haus- und Speicherzahlen starten. Seit S5 (06.12.2026) dazu die fuenf Werte der Speicher aus derselben
        # Bilanz (Nachfolger fuer S7)
        entitaeten.extend([FoxsunHausverbrauch(entry.runtime_data.haus_speicher, entry.entry_id),
                           FoxsunNetzeinspeisung(entry.runtime_data.haus_speicher, entry.entry_id)])
        entitaeten.extend(klasse(entry.runtime_data.haus_speicher, entry.entry_id) for klasse in FOXSUN_SPEICHER)
    if getattr(entry.runtime_data, "box_eigen", None) is not None:
        # Teil 5, 3b uebernommen: der Status der Box mit dem Herzschlag; sonst gibt es ihn nicht
        entitaeten.append(FoxcarBox(entry.runtime_data.box_eigen, entry.entry_id))
    if getattr(entry.runtime_data, "geraete_eigen", None) is not None:
        # Baustein 5 uebernommen: FOXhomes Status der Geraete (sensor.foxdev_status, Attribute wie sensor.foxplugs_status); sonst gibt
        # es ihn nicht
        from .geraete_eigen import FoxdevStatus

        entitaeten.append(FoxdevStatus(entry.runtime_data.geraete_eigen, entry.entry_id))
    teile.hinzufuegen(entry, async_add_entities, entitaeten)  # Stufe 4c: je Teil


class FoxhomeLesesystem(SensorEntity):
    # Am Geraet FOXhome als Diagnose; die feste entity_id sensor.foxhome_lesesystem setzt teile.einordnen, die Karte sucht sie darunter.
    _attr_has_entity_name = True
    _attr_name = "Lesesystem"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:book-open-variant"
    _attr_should_poll = False  # meldet sich selbst (Kopf der Datei)
    _unrecorded_attributes = frozenset({"letzte_viertelstunde", "groessen", "ohne_wert", "viertelstunden", "ereignisse", "fehler"})

    def __init__(self, system, entry_id: str) -> None:
        self._system = system
        self._attr_unique_id = f"{entry_id}_lesesystem"
        teile.einordnen(self, entry_id, teile.ZENTRALE, "sensor.foxhome_lesesystem")

    @property
    def native_value(self) -> str:
        if self._system.fehler:
            return "Fehler"
        return "liest" if self._system.letzte_probe_ts else "startet"

    @property
    def extra_state_attributes(self) -> dict:
        s = self._system
        ts = s.letzte_viertelstunde_ts
        return {
            # Seit Stufe 2d, Schritt 9 (10.12.2026) der Katalog des Lesesystems selbst, H12 per Bau (bis dahin aus seinen vier Schaltern
            # nachgebaut, je mit getattr und der Vorgabe False: fehlte einer, bekam die Karte still FOXcores Eintrag)
            "katalog": als_liste(s.katalog),
            # Seit der Vorbereitung der Uebernahme von Baustein 6 (03.12.2026): die vier Prognosetage und die zwei lesenden Dienste
            # der Karte, seit Baustein 5 (05.12.2026) dazu die zwei Dienste der Seite FOXdev (Befehl, Programm); seit Stufe 2d, Schritt 9
            # immer FOXhomes (katalog.py; bis dahin je bis zur Uebernahme FOXcores).
            "prognose_tage": prognose_tage(),
            "dienste": {**dienste(), **dienste_geraete()},
            # Seit Teil 5 (3b, 04.12.2026): womit die Karte die Box bedient, seit Stufe 2d, Schritt 9 immer FOXhomes Entitaeten mit
            # FOXcores als Vorgaenger (bis dahin ohne FOXhomes Box FOXcores)
            "bedienung": bedienung(),
            "letzte_viertelstunde": datetime.fromtimestamp(ts, tz=timezone.utc).isoformat() if ts else None,
            "groessen": len(s.letzte_werte),
            "ohne_wert": sorted(name for name, wert in s.letzte_werte.items() if wert is None),
            "viertelstunden": s.viertelstunden,
            "ereignisse": s.ereignisse,
            "fehler": s.fehler,
            # Seit Stufe 4b, drittem Teil (11.12.2026): was der Ausfuehrer gerade rufen darf, als Zahlen und Pruefsumme (die Zeilen
            # selbst nennen Entitaeten des Haushalts); auf der Anlage 32 Zeilen (bis Stufe 5c2b 39), 12 fuer 5a, 6 fuer 5b, 4 Ziele der Box
            **({"freigaben": einrichtung.zusammenfassung(aus.freigaben)} if (aus := getattr(s, "ausfuehrer", None)) is not None else {}),
            # Seit Stufe 4c (11.12.2026): die Version des Eintrags und wie viele Untereintraege je Art (auf der Anlage 1.2: Auto, Wallbox,
            # vier Geraete); ohne Einrichtung fehlt das Attribut
            **({"eintrag": eintrag} if (eintrag := getattr(s, "eintrag", None)) is not None else {}),
            # Seit Stufe 2c (09.12.2026) hier statt am Box-Schatten: der Befund der Zugangsprobe der Box (box_zugang.py), ohne Adresse,
            # Anmeldung oder Token; ganz ohne eingetragenen Zugang fehlt das Attribut
            **({"box_zugang": zugang} if (zugang := getattr(s, "box_zugang", None)) is not None else {}),
        }

    async def async_added_to_hass(self) -> None:
        self._system.zuhoerer.append(self.async_write_ha_state)
        self.async_on_remove(lambda: self._system.zuhoerer.remove(self.async_write_ha_state))


class _FoxsunLeistung(SensorEntity):
    """Baustein 6 uebernommen (bis Stufe 3f stand dafuer die Einstellung uebernahme_quellen): FOXhomes eigene Bilanz alle 2 s
    (schatten_haus_speicher.py, Kopf), wie FOXcores gleichnamiger Sensor aus dem Livekanal eine Leistung in W, Messwert. Angelegt, wenn die
    Haus- und Speicherzahlen starten (bis Stufe 2d, Schritt 8 nur mit der Uebernahme); nicht verfuegbar, solange die Bilanz keinen Eingang
    hat. Er schreibt sich nur, wenn sich Wert oder Verfuegbarkeit aendern (die Zeilen im Recorder sind dieselben
    wie bei FOXcore, der jeden Takt schreibt)."""

    _attr_has_entity_name = True  # am Geraet FOXsun (teile.py)
    _attr_should_poll = False  # meldet sich selbst (Kopf der Datei)
    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "W"
    _schluessel = ""
    _wert = ""

    def __init__(self, quelle, entry_id: str) -> None:
        self._quelle = quelle
        self._attr_unique_id = f"{entry_id}_foxsun_{self._schluessel}"
        teile.einordnen(self, entry_id, teile.FOXSUN, f"sensor.foxsun_{self._schluessel}")
        self._zuletzt = None

    @property
    def available(self) -> bool:
        return bool(self._quelle.bilanz_ok)

    @property
    def native_value(self):
        return getattr(self._quelle, self._wert) if self._quelle.bilanz_ok else None

    def _pruefen(self) -> None:
        jetzt = (self.available, repr(self.native_value))
        if jetzt == self._zuletzt:
            return
        self._zuletzt = jetzt
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self._quelle.werte_zuhoerer.append(self._pruefen)
        self.async_on_remove(lambda: self._quelle.werte_zuhoerer.remove(self._pruefen))


class FoxsunHausverbrauch(_FoxsunLeistung):
    """Der Hausverbrauch aus der Bilanz von Netz, Sonne und Speicher: Nachfolger von sensor.foxcore_hausverbrauch (Katalog: haus_w)."""

    _attr_name = "Hausverbrauch"
    _schluessel = "hausverbrauch"
    _wert = "haus_w"


class FoxsunNetzeinspeisung(_FoxsunLeistung):
    """Die Einspeisung aus dem Netzzaehler: Nachfolger von sensor.foxcore_netzeinspeisung."""

    _attr_name = "Netzeinspeisung"
    _schluessel = "netzeinspeisung"
    _wert = "einspeisung_w"


class _FoxsunSpeicherwert(_FoxsunLeistung):
    """S5 des Plans zum Abschalten von FOXcore (06.12.2026): ein Wert der Speicher aus FOXhomes eigener Bilanz (schatten_haus_speicher.py,
    _speicherwerte), Nachfolger von FOXcores gleichnamigem Sensor mit dessen Klasse, Einheit und Rundung, aus den Entitaeten der
    Einstellung (bis Stufe 2d, Schritt 6 mit der Speicher-Quelle FOXcore, der Vorgabe, FOXcores Werte). Wie die zwei Leistungen nur mit Baustein 6 angelegt,
    nicht verfuegbar ohne Bilanz und nur geschrieben, wenn sich Wert oder Verfuegbarkeit aendern; dazu eine feste entity_id."""

    _objekt = ""  # die feste entity_id ohne "sensor."

    def __init__(self, quelle, entry_id: str) -> None:
        super().__init__(quelle, entry_id)
        teile.einordnen(self, entry_id, teile.FOXSUN, f"sensor.{self._objekt}")
        self._attr_unique_id = f"{entry_id}_{self._objekt}"


class FoxsunSonnenleistung(_FoxsunSpeicherwert):
    """Die Leistung der Module an den Speichern: Nachfolger von sensor.foxcore_solarleistung (Katalog: sonne_w)."""

    _attr_name = "Sonnenleistung"
    _attr_icon = "mdi:solar-power"
    _objekt = "foxsun_sonnenleistung"
    _wert = "sonne_w"


class FoxsunSpeicherleistung(_FoxsunSpeicherwert):
    """Die Leistung der Speicher, + Abgabe, - Laden: Nachfolger von sensor.foxcore_akku_leistung (Katalog: speicher_w)."""

    _attr_name = "Speicherleistung"
    _attr_icon = "mdi:home-battery"
    _objekt = "foxsun_speicherleistung"
    _wert = "speicher_w"


class FoxsunSpeicherLadestand(_FoxsunSpeicherwert):
    """Der Ladestand der Speicher (nach Kapazitaet gewichtet): Nachfolger von sensor.foxcore_speicher_soc (Katalog: speicher_soc)."""

    _attr_name = "Speicher Ladestand"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_native_unit_of_measurement = "%"
    _objekt = "foxsun_speicher_ladestand"
    _wert = "speicher_soc"


class FoxsunSpeicherInhalt(_FoxsunSpeicherwert):
    """Der nutzbare Inhalt der Speicher: Nachfolger von sensor.foxcore_speicher_verfugbar (Katalog: speicher_inhalt_kwh). Ohne
    Geraeteklasse wie FOXcores."""

    _attr_name = "Speicher Inhalt"
    _attr_icon = "mdi:battery-charging-high"
    _attr_device_class = None
    _attr_native_unit_of_measurement = "kWh"
    _objekt = "foxsun_speicher_inhalt"
    _wert = "speicher_inhalt_kwh"


class FoxsunSpeicherKapazitaet(_FoxsunSpeicherwert):
    """Die Kapazitaet der Speicher: Nachfolger von sensor.foxcore_speicher_kapazitat (Katalog: speicher_kapazitaet_kwh). Ohne
    Geraeteklasse wie FOXcores."""

    _attr_name = "Speicher Kapazität"
    _attr_icon = "mdi:battery-high"
    _attr_device_class = None
    _attr_native_unit_of_measurement = "kWh"
    _objekt = "foxsun_speicher_kapazitaet"
    _wert = "speicher_kapazitaet_kwh"


FOXSUN_SPEICHER = (FoxsunSonnenleistung, FoxsunSpeicherleistung, FoxsunSpeicherLadestand, FoxsunSpeicherInhalt, FoxsunSpeicherKapazitaet)


class _FoxsunPrognose(SensorEntity):
    """Baustein 6 uebernommen (bis Stufe 3f stand dafuer die Einstellung uebernahme_quellen): FOXhomes eigene Solarprognose
    (prognose_eigen.py, Kopf). Wert und Attribute wie FOXcores Gegenstueck (kern/prognose_anzeige: value_fn und attrs_fn aus FOXcores
    sensor.py, Einheit, Zustandsklasse und die Attribute, die der Recorder nicht sieht). Angelegt, wenn es die eigene Prognose gibt (seit
    Stufe 2d, Schritt 8 immer; bis dahin nur mit der Uebernahme, und der Sensor las sie am Schatten der Prognose), mit fester entity_id;
    nicht verfuegbar, solange die eigene Prognose keine Daten hat (Einstellung fehlt, Lauf warf). Er schreibt sich nur, wenn sich Wert,
    Attribute oder Verfuegbarkeit aendern (FOXcore schreibt jeden Takt)."""

    _attr_has_entity_name = True  # am Geraet FOXsun (teile.py)
    _attr_should_poll = False  # meldet sich selbst (Kopf der Datei)
    _schluessel = ""           # FOXcores key (kern/prognose_anzeige.SENSOREN)
    _objekt = ""               # die feste entity_id ohne "sensor."

    def __init__(self, prognose, entry_id: str) -> None:
        self._prognose = prognose
        beschreibung = KA.NACH_KEY[self._schluessel]
        self._art = beschreibung.koordinator
        teile.einordnen(self, entry_id, teile.FOXSUN, f"sensor.{self._objekt}")
        self._attr_unique_id = f"{entry_id}_{self._objekt}"
        self._attr_native_unit_of_measurement = beschreibung.einheit
        self._attr_device_class = beschreibung.geraeteklasse
        self._attr_state_class = SensorStateClass.MEASUREMENT if beschreibung.zustandsklasse == "measurement" else None
        self._zuletzt = None

    def _eigen(self):
        return self._prognose

    @property
    def available(self) -> bool:
        eigen = self._eigen()
        return bool(eigen is not None and eigen.verfuegbar(self._art))

    @property
    def native_value(self):
        return KA.wert(self._schluessel, self._eigen().daten(self._art)) if self.available else None

    @property
    def extra_state_attributes(self):
        return KA.attribute(self._schluessel, self._eigen().daten(self._art)) if self.available else None

    def _stand(self) -> tuple:
        return (self.available, repr(self.native_value), repr(self.extra_state_attributes))

    def _pruefen(self) -> None:
        jetzt = self._stand()
        if jetzt == self._zuletzt:
            return
        self._zuletzt = jetzt
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        eigen = self._eigen()
        if eigen is None:
            return
        self._zuletzt = self._stand()  # gleich nach dieser Methode schreibt HA den Zustand selbst
        eigen.daten_zuhoerer.append(self._pruefen)
        self.async_on_remove(lambda: eigen.daten_zuhoerer.remove(self._pruefen))


class FoxsunPrognoseHeute(_FoxsunPrognose):
    """Nachfolger von sensor.foxcore_solar_forecast_heute (Katalog: prognose_heute_kwh)."""

    _attr_name = "Prognose heute"
    _schluessel = "solar_forecast_today"
    _objekt = "foxsun_prognose_heute"
    _unrecorded_attributes = KA.NACH_KEY["solar_forecast_today"].unaufgezeichnet


class FoxsunPrognoseMorgen(_FoxsunPrognose):
    """Nachfolger von sensor.foxcore_solar_forecast_morgen (Katalog: prognose_morgen_kwh)."""

    _attr_name = "Prognose morgen"
    _schluessel = "solar_forecast_tomorrow"
    _objekt = "foxsun_prognose_morgen"
    _unrecorded_attributes = KA.NACH_KEY["solar_forecast_tomorrow"].unaufgezeichnet


class FoxsunPrognoseUebermorgen(_FoxsunPrognose):
    """Nachfolger von sensor.foxcore_solar_forecast_ubermorgen (die entity_id steht fest: der Name ergaebe "ubermorgen")."""

    _attr_name = "Prognose übermorgen"
    _schluessel = "solar_forecast_day_after_tomorrow"
    _objekt = "foxsun_prognose_uebermorgen"
    _unrecorded_attributes = KA.NACH_KEY["solar_forecast_day_after_tomorrow"].unaufgezeichnet


class FoxsunPrognoseIn3Tagen(_FoxsunPrognose):
    """Nachfolger von sensor.foxcore_solar_forecast_in_3_tagen."""

    _attr_name = "Prognose in 3 Tagen"
    _schluessel = "solar_forecast_in_three_days"
    _objekt = "foxsun_prognose_in_3_tagen"
    _unrecorded_attributes = KA.NACH_KEY["solar_forecast_in_three_days"].unaufgezeichnet


class FoxsunPlanHeute(_FoxsunPrognose):
    """Nachfolger von sensor.foxcore_solar_plan_heute."""

    _attr_name = "Plan heute"
    _schluessel = "solar_forecast_plan_today"
    _objekt = "foxsun_plan_heute"
    _unrecorded_attributes = KA.NACH_KEY["solar_forecast_plan_today"].unaufgezeichnet


class FoxsunPlanMorgen(_FoxsunPrognose):
    """Nachfolger von sensor.foxcore_solar_plan_morgen."""

    _attr_name = "Plan morgen"
    _schluessel = "solar_forecast_plan_tomorrow"
    _objekt = "foxsun_plan_morgen"
    _unrecorded_attributes = KA.NACH_KEY["solar_forecast_plan_tomorrow"].unaufgezeichnet


class FoxsunPlanStatus(_FoxsunPrognose):
    """Nachfolger von sensor.foxcore_solar_plan_status (die Ortsdaten bleiben aus dem Recorder, N3)."""

    _attr_name = "Plan Status"
    _schluessel = "solar_forecast_plan_status"
    _objekt = "foxsun_plan_status"
    _unrecorded_attributes = KA.NACH_KEY["solar_forecast_plan_status"].unaufgezeichnet


FOXSUN_PROGNOSE = (FoxsunPrognoseHeute, FoxsunPrognoseMorgen, FoxsunPrognoseUebermorgen, FoxsunPrognoseIn3Tagen, FoxsunPlanHeute,
                   FoxsunPlanMorgen, FoxsunPlanStatus)


class _FoxsunPv(SensorEntity):
    """Teil 1 der Uebernahme von FOXcar, 4b uebernommen: FOXhomes eigene PV-Rechnung (pv_eigen.py, Kopf), Nachfolger eines der drei
    MQTT-Sensoren der Automationen (Entscheidung 10): derselbe Zustand, dieselben Attribute (ohne die, die HA dazusetzt). Seit Stufe 2d,
    Schritt 8 immer angelegt (bis dahin nur mit dem Schalter "FOXcar uebernehmen"), mit fester entity_id; nach einem Neustart sofort mit
    dem letzten Stand (eigener Speicher von pv_eigen). Er schreibt sich nur, wenn sich Zustand oder Attribute aendern; die grossen
    Attribute stehen nicht im Recorder (Regel H18: die Karte liest sie live, niemand braucht ihren Verlauf)."""

    _attr_has_entity_name = True  # am Geraet FOXsun (teile.py)
    _attr_should_poll = False  # meldet sich selbst (Kopf der Datei)
    _art = ""     # rechnung, speicher, ausblick (pv_eigen.SENSOREN)
    _objekt = ""  # die feste entity_id ohne "sensor."

    def __init__(self, eigen, entry_id: str) -> None:
        self._eigen = eigen
        teile.einordnen(self, entry_id, teile.FOXSUN, f"sensor.{self._objekt}")
        self._attr_unique_id = f"{entry_id}_{self._objekt}"

    @property
    def native_value(self):
        return self._eigen.zustand(self._art)

    @property
    def extra_state_attributes(self):
        return self._eigen.attribute(self._art)

    def _geaendert(self, art: str) -> None:
        if art == self._art:
            self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self._eigen.sensor_zuhoerer.append(self._geaendert)
        self.async_on_remove(lambda: self._eigen.sensor_zuhoerer.remove(self._geaendert))


class FoxsunPvRechnung(_FoxsunPv):
    """Nachfolger von sensor.auto_pv_rechnung: Zustand der zuletzt gerechnete Monat; zuletzt, teilmonat, stand, monate (die letzten 10)."""

    _attr_name = "PV-Rechnung"
    _attr_icon = "mdi:solar-power-variant"
    _art = "rechnung"
    _objekt = "foxsun_pv_rechnung"
    _unrecorded_attributes = frozenset({"monate"})


class FoxsunPvRechnungSpeicher(_FoxsunPv):
    """Nachfolger von sensor.auto_pv_rechnung_speicher: Zustand der Monat; der virtuelle Speicher je Tag und je Stunde."""

    _attr_name = "PV-Rechnung Speicher"
    _attr_icon = "mdi:home-battery"
    _art = "speicher"
    _objekt = "foxsun_pv_rechnung_speicher"
    _unrecorded_attributes = frozenset({"tage", "stunden_real", "stunden_best", "stunden_gross"})


class FoxsunPvAusblick(_FoxsunPv):
    """Nachfolger von sensor.auto_pv_ausblick: Zustand der erste Tag; die Attribute wie ausblick.json (Tage, Summe, Speicher je Stunde)."""

    _attr_name = "PV-Ausblick"
    _attr_icon = "mdi:solar-power-variant-outline"
    _art = "ausblick"
    _objekt = "foxsun_pv_ausblick"
    _unrecorded_attributes = frozenset({"tage", "stunden_real", "stunden_best"})


FOXSUN_PV = (FoxsunPvRechnung, FoxsunPvRechnungSpeicher, FoxsunPvAusblick)


# ----------------------------------------------------------------------------------------------------------------------
# Die FOXcar-Entitaeten (seit 30.11.2026: 8 Entitaeten statt 21 Helfern und 8
# Vorlagen). Sie zeigen, was FOXhome rechnet; im Schatten liest sie noch niemand, mit der Uebernahme
# lesen die FOXcar-Karte und die restlichen Automationen sie statt der alten Helfer und Vorlagen.
# ----------------------------------------------------------------------------------------------------------------------
def _zahl_oder_nichts(wert, unbekannt=None):
    """Zahl oder None; -1 heisst in den alten Helfern "unbekannt" und wird hier None."""
    if wert is None or (unbekannt is not None and wert == unbekannt):
        return None
    try:
        return float(wert)
    except (TypeError, ValueError):
        return None


class _FoxcarSensor(SensorEntity):
    """Gemeinsamer Teil: Name ohne Geraet, feste Kennung sensor.foxcar_<Schluessel> (teile.einordnen), meldet sich nur, wenn sich sein Wert
    aendert. Das Geraet ist FOXcar; Ladeart, Ladeplan und Restladezeit stehen an der FOXcar Box (_teil, Plan der Gliederung, Abschnitt 3)."""

    _attr_has_entity_name = True
    _attr_should_poll = False  # meldet sich selbst (Kopf der Datei); gilt fuer alle 8
    _teil = teile.FOXCAR

    def __init__(self, quelle, entry_id: str, schluessel: str, name: str, icon: str) -> None:
        self._quelle = quelle
        self._attr_unique_id = f"{entry_id}_foxcar_{schluessel}"
        self._attr_name = name
        self._attr_icon = icon
        teile.einordnen(self, entry_id, self._teil, f"sensor.foxcar_{schluessel}")
        self._zuletzt = None

    def _bereit(self) -> bool:
        return self._quelle.z is not None and self._quelle.bereit

    def _pruefen(self) -> None:
        jetzt = (self.native_value, json.dumps(self.extra_state_attributes, sort_keys=True, default=str))
        if jetzt == self._zuletzt:
            return
        self._zuletzt = jetzt
        self.async_write_ha_state()

    @property
    def extra_state_attributes(self) -> dict:
        return {}

    async def async_added_to_hass(self) -> None:
        self._quelle.werte_zuhoerer.append(self._pruefen)
        self.async_on_remove(lambda: self._quelle.werte_zuhoerer.remove(self._pruefen))


class FoxcarLadestand(_FoxcarSensor):
    """Der Ladestand auf der Skala des Displays (wie sensor.auto_ladestand_geschatzt); Anker, Quelle, Versatz und Punkte je kWh
    als Attribute (ersetzt 8 Helfer)."""

    _attr_native_unit_of_measurement = "%"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self):
        return self._quelle.z.geschaetzt if self._bereit() else None

    @property
    def extra_state_attributes(self) -> dict:
        if not self._bereit():
            return {}
        z = self._quelle.z
        return {"anker": z.anker, "quelle": z.quelle or None, "anker_zeit": iso(z.anker_zeit) if z.anker_zeit else None,
                "versatz": z.versatz, "versatz_zeit": iso(z.versatz_zeit) if z.versatz_zeit else None,
                "punkte_je_kwh": z.punkte_je_kwh}


class FoxcarLadeart(_FoxcarSensor):
    """Was gerade aus der Box fliesst: laedt, heizt (beim Auto: Klimatisierung), nebenverbrauch, startet oder aus. Attribut vom_auto:
    meldet das Auto seinen Ladestatus frisch (unter 5 min, wie binary_sensor.auto_ladeart_vom_auto); dafuer braucht es last_reported,
    das die Karte im Browser nicht verlaesslich sieht."""

    _teil = teile.FOXCAR_BOX  # was aus der Box fliesst, steht an der Box

    @property
    def native_value(self):
        return self._quelle.z.ladeart if self._bereit() else None

    @property
    def extra_state_attributes(self) -> dict:
        return {"vom_auto": self._quelle.vom_auto()} if self._bereit() else {}


class FoxcarStrom(_FoxcarSensor):
    """kWh aus der Box je Art (Laden, Klimatisierung, Nebenverbrauch), stetig steigend fuer Kosten und Statistik."""

    _attr_native_unit_of_measurement = "kWh"
    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(self, quelle, entry_id: str, schluessel: str, name: str, feld: str) -> None:
        super().__init__(quelle, entry_id, schluessel, name, "mdi:ev-station")
        self._feld = feld

    @property
    def native_value(self):
        if not self._bereit():
            return None
        wert = getattr(self._quelle.z, self._feld)
        return None if wert is None else round(float(wert), 3)


class FoxcarRestladezeit(_FoxcarSensor):
    _teil = teile.FOXCAR_BOX
    _attr_native_unit_of_measurement = "min"
    _attr_device_class = SensorDeviceClass.DURATION

    @property
    def native_value(self):
        if not self._bereit():
            return None
        w = self._quelle.z.restladezeit
        try:
            return int(w)
        except (TypeError, ValueError):
            return None


class FoxcarLadezielErreicht(_FoxcarSensor):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self):
        if not self._bereit():
            return None
        from datetime import datetime

        try:
            return datetime.fromisoformat(self._quelle.z.erreicht_um)
        except (TypeError, ValueError):
            return None


class FoxcarReichtNoch(_FoxcarSensor):
    """Tage bis zur Reserve; Verbrauch je Tag und "seit letzter Ladung" als Attribute (ersetzt 3 Helfer). Unbekannt statt -1."""

    _attr_native_unit_of_measurement = "Tage"

    @property
    def native_value(self):
        return _zahl_oder_nichts(self._quelle.z.reicht_tage, -1) if self._bereit() else None

    @property
    def extra_state_attributes(self) -> dict:
        if not self._bereit():
            return {}
        z = self._quelle.z
        try:
            seit = json.loads(z.seit_ladung) if z.seit_ladung else None
        except ValueError:
            seit = None
        return {"verbrauch_pro_tag": _zahl_oder_nichts(z.pro_tag, -1), "seit_ladung": seit}


class FoxcarFahrt(_FoxcarSensor):
    """Teil 2, 4a uebernommen: was das Fahrtenbuch gerade weiss: steht, fährt (eine laufende Fahrt) oder wartet auf km (ein
    Wartezettel). Die 5 Merkzettel (laufende Fahrt, zwei Wartezettel, Parkplatz, Standzeit) stehen als Attribute daneben, nicht im
    Recorder (Orte und Zeiten der Fahrten; Regel H18). Meldet sich nur, wenn sich ein Merkzettel aendert. Seit 16.12.2026 dazu
    km_faktor, der Faktor der Strecke (EU-km je km des Trackers, ohne None; im Recorder, er aendert sich selten)."""

    _unrecorded_attributes = frozenset({"laufend", "wartet", "wartet2", "parkplatz", "standzeit"})

    @property
    def native_value(self):
        return self._quelle.fahrt() if self._bereit() else None

    @property
    def extra_state_attributes(self) -> dict:
        return {**self._quelle.merkzettel(), "km_faktor": self._quelle.km_faktor()} if self._bereit() else {}


class FoxcarKmStand(_FoxcarSensor):
    """Stufe 5c2a (12.12.2026): der km-Stand des Autos wie die alte Vorlage des Wallbox-Chats (Zaehler des Trackers / 1000 plus Versatz,
    eine Stelle); den Versatz haelt FOXhome seitdem selbst (fahrtenbuch_eigen.py, am EU-Wert nachgestellt). Ohne Zaehler unbekannt.
    Zustandsklasse total, nicht total_increasing wie die Vorlage: Stellt der EU-Wert den Versatz zurueck, faellt der Stand um ein paar km,
    und total_increasing naehme das als neuen Zaehler (unter 10 % mit einer Warnung im Protokoll)."""

    _attr_native_unit_of_measurement = "km"
    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 1

    @property
    def native_value(self):
        return self._quelle.km_stand()


class _FoxcarLaden(_FoxcarSensor):
    """Teil 3, 3a uebernommen (laden_eigen.py): was der Kern statt der 7 Vorlagen von HA rechnet. Nur uebernommen angelegt; sie melden
    sich, wenn sich ihr Wert oder ein Attribut aendert (Regel H18: die Attribute sind klein, keins aendert sich je Minute)."""

    def _z(self):
        return self._quelle.z if self._bereit() else None


class FoxcarLadeziel(_FoxcarLaden):
    """Das Ladeziel in % (wie sensor.auto_ladeziel): das Ziel im Auto (50 bis 100 %), sonst der letzte Wert, sonst das Rueckfall-Ziel
    aus FOXhomes Einstellung. Attribut quelle: Auto, letzter Wert oder Rückfall."""

    _attr_native_unit_of_measurement = "%"

    @property
    def native_value(self):
        z = self._z()
        wert = None if z is None else _zahl_oder_nichts(z.ladeziel)
        return None if wert is None else int(round(wert))

    @property
    def extra_state_attributes(self) -> dict:
        return {"quelle": self._quelle.ladeziel_quelle} if self._bereit() else {}


class FoxcarLadeplanStart(_FoxcarLaden):
    """Wann "Zur Abfahrt" die Box freigibt (wie sensor.auto_ladeplan_start); unbekannt ohne Abfahrt, Ladestand oder Ziel."""

    _teil = teile.FOXCAR_BOX
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self):
        z = self._z()
        try:
            return None if z is None else datetime.fromisoformat(z.lp_start)
        except (TypeError, ValueError):
            return None


class FoxcarVorklima(_FoxcarLaden):
    """Die Vorklimatisierung (wie sensor.auto_vorklima_status): laeuft, von_hand, nicht_angesteckt, wartet, geplant oder aus. Attribute:
    die naechste Abfahrt (wie sensor.auto_vorklima_abfahrt, ISO in UTC oder None) und ob ihr Fenster offen ist (wie
    binary_sensor.auto_vorklima_fenster)."""

    @property
    def native_value(self):
        z = self._z()
        return None if z is None else z.vk_status

    @property
    def extra_state_attributes(self) -> dict:
        z = self._z()
        if z is None:
            return {}
        return {"abfahrt": None if z.vk_abfahrt in ("unknown", "unavailable", "") else z.vk_abfahrt, "fenster": z.vk_fenster == "on"}


class FoxcarNachladen(_FoxcarLaden):
    """Was nachzuladen ist, in kWh aus der Box (wie sensor.auto_nachladen_kwh), bis zum Ladestand nach der letzten Ladung; Attribut ziel:
    dieser Ladestand in % (wie sensor.auto_nachladen_ziel, 0: nichts nachzuladen)."""

    _attr_native_unit_of_measurement = "kWh"
    _attr_device_class = SensorDeviceClass.ENERGY

    @property
    def native_value(self):
        z = self._z()
        return None if z is None else _zahl_oder_nichts(z.nachladen_kwh)

    @property
    def extra_state_attributes(self) -> dict:
        z = self._z()
        if z is None:
            return {}
        ziel = _zahl_oder_nichts(z.nachladen_ziel)
        return {"ziel": None if ziel is None else int(round(ziel))}


def laden_entitaeten(eigen, entry_id: str) -> list:
    """Teil 3: die 4 Entitaeten von Laden steuern (Baustein 3a uebernommen)."""
    return [
        FoxcarLadeziel(eigen, entry_id, "ladeziel", "Ladeziel", "mdi:battery-charging-high"),
        FoxcarLadeplanStart(eigen, entry_id, "ladeplan_start", "Ladeplan Start", "mdi:clock-start"),
        FoxcarVorklima(eigen, entry_id, "vorklima", "Vorklima", "mdi:car-defrost-front"),
        FoxcarNachladen(eigen, entry_id, "nachladen", "Nachladen", "mdi:battery-plus-outline"),
    ]


def foxcar_entitaeten(schatten, meldungen, entry_id: str) -> list:
    """Die 8 Entitaeten: 5 aus der Ladestand-Schaetzung (Baustein 1), 3 aus Anzeige und Meldungen (Baustein 2)."""
    return [
        FoxcarLadestand(schatten, entry_id, "ladestand", "Ladestand", "mdi:car-battery"),
        FoxcarLadeart(schatten, entry_id, "ladeart", "Ladeart", "mdi:ev-plug-type2"),
        FoxcarStrom(schatten, entry_id, "strom_laden", "Strom Laden", "laden"),
        FoxcarStrom(schatten, entry_id, "strom_klimatisierung", "Strom Klimatisierung", "heizen"),
        FoxcarStrom(schatten, entry_id, "strom_nebenverbrauch", "Strom Nebenverbrauch", "neben"),
        FoxcarRestladezeit(meldungen, entry_id, "restladezeit", "Restladezeit", "mdi:timer-sand"),
        FoxcarLadezielErreicht(meldungen, entry_id, "ladeziel_erreicht", "Ladeziel erreicht", "mdi:clock-check-outline"),
        FoxcarReichtNoch(meldungen, entry_id, "reicht_noch", "reicht noch", "mdi:calendar-clock"),
    ]


class FoxcarBox(SensorEntity):
    """Teil 5 (3b uebernommen, 04.12.2026): der Status der Box, wie FOXcores sensor.foxwallbox_status (das Statuswort, im 30-s-Takt
    gerechnet), nur bei offener Verriegelung verfuegbar. Attribute: Verriegelung und Grund, wie der Kern begann, Lesesperre, woher die
    erste Lesung Start/Pause nahm (erste_lesung: Box, Stellbuch oder ohne Ladung; seit 09.12.2026) und was das Stellbuch beim Start
    als letzten Befehl hatte (stellbuch_beim_start: Start, Pause oder leer, ohne die Nummer der Ladung), Wache, Fehler;
    nicht im Recorder (Regel H18) die Zaehler der Dienststelle fuer 3b, die eigenen Zaehler, die juengsten Belege und (seit S3 des Plans
    zum Abschalten von FOXcore, 06.12.2026) die an der Box gelesene Phase mit dem Vergleich gegen FOXcores Phasenwahl (phase_box). Die
    Anmeldung der Box steht nirgends.

    Er meldet sich bei einer Aenderung von Wort, Verriegelung, Lesesperre, Wache, Fehler oder phase_box (die aendert sich nur mit einer
    neuen Lage, einem Ausfall oder einer Abweichung, nie je Lesung) und dazu jede volle Minute unveraendert: der
    Herzschlag fuer den Waechter (HA setzt last_reported, ohne Zeile im Recorder; in Vorlagen states.sensor.foxcar_box.last_reported).
    """

    _attr_has_entity_name = True
    _attr_name = None  # der Zustand der Box ist das Geraet selbst: HA zeigt "FOXcar Box"
    _attr_icon = "mdi:ev-station"
    _attr_should_poll = False  # meldet sich selbst (Kopf der Datei)
    _unrecorded_attributes = frozenset({"dienststelle", "zaehler", "zuletzt_wache", "letzter_riegel", "belege", "phase_box"})

    def __init__(self, box, entry_id: str) -> None:
        self._box = box
        self._attr_unique_id = f"{entry_id}_foxcar_box"
        teile.einordnen(self, entry_id, teile.FOXCAR_BOX, "sensor.foxcar_box")
        self._zuletzt = None

    @property
    def available(self) -> bool:
        return bool(self._box.offen)

    @property
    def native_value(self):
        return self._box.anzeige.get("wort") if self._box.offen else None

    @property
    def extra_state_attributes(self) -> dict:
        return self._box.zustand_fuer_anzeige()

    def _stand(self) -> tuple:
        a = self._box.zustand_fuer_anzeige()
        return (self.available, self.native_value, a["verriegelung"], a["grund"], a["anfang"], a["lesesperre"], a["wache"], a["fehler"],
                a["speicher_fehler"], a["phase_box"])

    def _pruefen(self) -> None:
        stand = self._stand()
        if stand != self._zuletzt:
            self._zuletzt = stand
            self.async_write_ha_state()

    def _schlagen(self) -> None:
        """Der Herzschlag: derselbe Zustand noch einmal (HA: state_reported, last_reported neu)."""
        self._zuletzt = self._stand()
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self._zuletzt = self._stand()
        self._box.zuhoerer.append(self._pruefen)
        self._box.herz.append(self._schlagen)

        def ab() -> None:
            if self._pruefen in self._box.zuhoerer:
                self._box.zuhoerer.remove(self._pruefen)
            if self._schlagen in self._box.herz:
                self._box.herz.remove(self._schlagen)

        self.async_on_remove(ab)
