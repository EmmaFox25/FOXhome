"""Die Ueberschussgeraete von FOXdev in HA (seit 0.21.0, 17.12.2026): eine Waermepumpe oder Heizung an einem Schalter, Klasse
"Wärmepumpe / Heizung" im Dialog "Gerät" (kern/ueberschuss.KLASSE). Die Regel steht in kern/ueberschuss.py; hier der Takt, die
Auswahl je Geraet (aus, an, Überschuss) und seine fuenf Werte.

Der Takt (TAKT_S, und gleich nach einem Wechsel am Schalter oder einer neuen Wahl) liest die Netzleistung und die der Speicher aus dem
Katalog (netz_w, speicher_w), je Geraet den Schalter und den eigenen Leistungsmesser (frei), und schaltet ueber die Dienststelle wie
FOXdev (Teil 5a; die Dosen der Ueberschussgeraete meldet FOXdev ihr mit, geraete_eigen._geraete_melden). Hauptschalter aus
(Handbetrieb) und Probelauf von FOXdev gelten auch hier: dann schaltet der Ueberschuss nichts; die Wahl an oder aus gilt trotzdem
sofort (ein Eingriff von Hand). Ein neues Geraet uebernimmt seine erste Wahl vom Schalter (das Anlegen schaltet nichts). Gespeichert
(foxhome.ueberschuss) sind je Geraet die Wahl, die Werte, der letzte Start und das letzte Aus und der gelernte Bedarf.

Die Karte findet die Geraete am Status von FOXdev (sensor.foxdev_status, Attribut ueberschuss: Name, Auswahl, Dose) und liest Wahl und
Lage an der Auswahl (select.foxdev_<Dose>_betrieb: Zustand die Wahl, Attribute ist_an, grund, text, bis, bedarf_w).
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store

from . import katalog as KAT
from . import teile
from .kern import geraete as K
from .kern import lesen as L
from .kern import ueberschuss as U
from .uebernahme import TEIL_5A

_LOGGER = logging.getLogger(__name__)

SPEICHER = "foxhome.ueberschuss"
SPEICHER_VERSION = 1
TAKT_S = 30
LETZTE_MAX = 10
EIGEN_W = L.Groesse("eigen_w", "", L.ZAHL, KAT.DEV, "Leistung eines Ueberschussgeraets", "W")
# Die fuenf Werte je Geraet als Zahl in HA: (Wert in kern/ueberschuss, Objekt der entity_id, Einheit, Schritt, Symbol)
ZAHLEN = (("bedarf_w", "bedarf", "W", 50, "mdi:flash"), ("an_nach_min", "an_nach", "min", 1, "mdi:timer-play-outline"),
          ("aus_nach_min", "aus_nach", "min", 1, "mdi:timer-stop-outline"), ("mindestlauf_min", "mindestlauf", "min", 5, "mdi:timer-lock"),
          ("mindestpause_min", "mindestpause", "min", 5, "mdi:timer-pause-outline"))


def _iso(ts: Optional[float]) -> Optional[str]:
    return None if ts is None else datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")


def _slug(text: Any) -> str:
    from .geraete_eigen import _slug as slug  # eine Stelle (wie FOXcores entity_helpers.slug)

    return slug(text)


class Ueberschuss:
    """Die Ueberschussgeraete eines Eintrags (Kopf der Datei). geraete: FOXdev (EigeneGeraete) fuer Liste und Einstellungen."""

    def __init__(self, hass: HomeAssistant, ausfuehrer: Any, geraete: Any, katalog: Optional[Callable[[], Any]] = None) -> None:
        self.hass = hass
        self.ausfuehrer = ausfuehrer
        self.geraete = geraete
        self._katalog = katalog  # der Katalog des Lesesystems (netz_w, speicher_w); ohne ihn der des Haushalts der Dienststelle
        self._speicher = Store(hass, SPEICHER_VERSION, SPEICHER)
        self.zustaende: Dict[str, U.Zustand] = {}
        self.lagen: Dict[str, Dict[str, Any]] = {}  # je device_key, was Auswahl und Karte zeigen (nach jedem Takt)
        self.proben: List[U.Probe] = []
        self.zuhoerer: List[Callable[[], None]] = []  # die Entitaeten (melden sich nur bei einer Aenderung)
        self.auswahl_ids: Dict[str, str] = {}  # device_key -> entity_id der Auswahl (fuer die Karte)
        self.zaehler: Dict[str, int] = {"takte": 0, "geschaltet": 0, "nicht_geschaltet": 0, "hand": 0}
        self.letzte: List[Dict[str, Any]] = []  # die juengsten Befehle mit Ausgang
        self._gewarnt: Dict[str, str] = {}  # je Geraet der Ausgang der letzten Warnung (gewarnt wird nur bei einem anderen)
        self._ab: List[Callable[[], None]] = []
        self._laeuft = False
        self._nochmal = False
        self._aktiv = True
        self._jetzt: Callable[[], float] = time.time  # Pruefstaende stellen die Uhr

    # ------------------------------------------------------------------------------------------------------------------
    # Liste, Speicher, Anmelden
    # ------------------------------------------------------------------------------------------------------------------
    def liste(self) -> List[Dict[str, Any]]:
        """Die Ueberschussgeraete aus FOXdevs Geraeteliste (sie folgt den Geraeten der Einrichtung)."""
        return U.geraete_aus_liste(K._foxplugs_config(self.geraete.eintrag).get("foxplugs_devices"))

    async def vorbereiten(self) -> None:
        roh = await self._speicher.async_load()
        geraete = roh.get("geraete") if isinstance(roh, dict) else None
        for schluessel, d in (geraete.items() if isinstance(geraete, dict) else ()):
            self.zustaende[str(schluessel)] = U.Zustand.aus_dict(d)

    def _daten(self) -> Dict[str, Any]:
        return {"geraete": {k: z.als_dict() for k, z in self.zustaende.items()}}

    def _speichern(self) -> None:
        self._speicher.async_delay_save(self._daten, 5)

    async def abschluss(self) -> None:
        self._abmelden()
        await self._speicher.async_save(self._daten())

    def anmelden(self) -> List[Callable[[], None]]:
        """Der Takt alle TAKT_S und je Schalter ein Lauscher; der erste Takt, wenn HA gestartet ist. Ohne Geraete nichts."""
        liste = self.liste()
        if not liste:
            return []
        self._ab.append(async_track_time_interval(self.hass, self._zeit, timedelta(seconds=TAKT_S)))
        self._ab.append(async_track_state_change_event(self.hass, [g["switch_entity_id"] for g in liste], self._wechsel))
        return [async_at_started(self.hass, self._wechsel), self._abmelden]

    def _abmelden(self) -> None:
        self._aktiv = False
        for ab in self._ab:
            ab()
        self._ab.clear()

    @callback
    def _zeit(self, _jetzt: Any = None) -> None:
        self._anstossen()

    @callback
    def _wechsel(self, _event: Any = None) -> None:
        self._anstossen()

    @callback
    def _anstossen(self) -> None:
        if not self._aktiv:
            return
        if self._laeuft:
            self._nochmal = True
            return
        self.hass.async_create_task(self.takt(), name="foxhome_ueberschuss")

    # ------------------------------------------------------------------------------------------------------------------
    # Takt
    # ------------------------------------------------------------------------------------------------------------------
    def _lesen(self, groesse: Optional[L.Groesse], entity_id: Optional[str] = None) -> Optional[float]:
        eid = entity_id if entity_id is not None else (groesse.entity_id if groesse is not None else "")
        zustand = self.hass.states.get(eid) if eid else None
        if zustand is None or groesse is None:
            return None
        return L.zahl(zustand.state, zustand.attributes, groesse)

    def _schalter(self, entity_id: str) -> Optional[bool]:
        zustand = self.hass.states.get(entity_id)
        if zustand is None or zustand.state not in ("on", "off"):
            return None
        return zustand.state == "on"

    async def takt(self) -> None:
        """Ein Takt: eine Probe, je Geraet beobachten, entscheiden, schalten; dann speichern (geaendert) und die Entitaeten."""
        if self._laeuft:
            self._nochmal = True
            return
        self._laeuft = True
        try:
            while True:
                self._nochmal = False
                await self._takt_einmal()
                if not (self._nochmal and self._aktiv):
                    break
        finally:
            self._laeuft = False

    async def _takt_einmal(self) -> None:
        jetzt = self._jetzt()
        katalog = self._katalog() if self._katalog is not None else KAT.katalog(getattr(self.ausfuehrer, "haushalt", None))
        kat = {g.name: g for g in katalog}
        self.proben = U.proben_kuerzen(self.proben + [(jetzt, self._lesen(kat.get("netz_w")), self._lesen(kat.get("speicher_w")))],
                                       jetzt)
        einstellung = K._foxplugs_config(self.geraete.eintrag)
        aktiv = K._bool_setting(einstellung, "foxplugs_active")
        probelauf = K._bool_setting(einstellung, "foxplugs_dry_run")
        geaendert = False
        lagen: Dict[str, Dict[str, Any]] = {}
        for g in self.liste():
            schluessel, dose = g["device_key"], g["switch_entity_id"]
            z = self.zustaende.setdefault(schluessel, U.Zustand())
            vorher = z.als_dict()
            eigen = self._lesen(EIGEN_W, g["power_entity_id"]) if g["power_entity_id"] else None
            hand = U.beobachten(z, self._schalter(dose), jetzt, eigen)
            if hand is not None:
                self.zaehler["hand"] += 1
                _LOGGER.info("FOXdev: %s von Hand %s - die Wahl folgt (%s)", g["name"], "an" if hand == "hand_an" else "aus", z.wahl)
            e = U.entscheiden(z, self.proben, jetzt, aktiv=aktiv, probelauf=probelauf)
            if e.soll is not None:
                U.befohlen(z, e.soll, jetzt)
                ausgang = await self.ausfuehrer.ausfuehren("switch", "turn_on" if e.soll else "turn_off", {"entity_id": dose},
                                                           teil=TEIL_5A)
                art = str(ausgang).split(":", 1)[0]
                self.zaehler["geschaltet" if art == "ok" else "nicht_geschaltet"] += 1
                self.letzte = (self.letzte + [{"zeit": _iso(jetzt), "geraet": g["name"], "soll": "an" if e.soll else "aus",
                                               "grund": e.grund, "ausgang": art}])[-LETZTE_MAX:]
                if art != "ok" and self._gewarnt.get(schluessel) != art:
                    _LOGGER.warning("FOXdev: %s %s ging nicht (%s)", g["name"], "einschalten" if e.soll else "ausschalten", ausgang)
                self._gewarnt[schluessel] = art
            bedarf, quelle = U.bedarf(z)
            lagen[schluessel] = {"wahl": z.wahl, "ist_an": z.ist_an, "grund": e.grund, "text": e.text, "bis": _iso(e.bis),
                                 "bedarf_w": round(bedarf), "bedarf_quelle": quelle, "an_seit": _iso(z.an_seit) if z.ist_an else None,
                                 "werte": U.werte(z)}
            geaendert = geaendert or z.als_dict() != vorher
        self.lagen = lagen
        self.zaehler["takte"] += 1
        if geaendert:
            self._speichern()
        self._melden()

    def _melden(self) -> None:
        for melden in list(self.zuhoerer):
            melden()

    # ------------------------------------------------------------------------------------------------------------------
    # Bedienung (Auswahl, Zahlen) und Anzeige
    # ------------------------------------------------------------------------------------------------------------------
    async def wahl_setzen(self, schluessel: str, wahl: str) -> None:
        z = self.zustaende.setdefault(schluessel, U.Zustand())
        if not U.wahl_setzen(z, wahl):
            return
        self._speichern()
        await self.takt()

    async def wert_setzen(self, schluessel: str, name: str, wert: Any) -> None:
        z = self.zustaende.setdefault(schluessel, U.Zustand())
        if not U.wert_setzen(z, name, wert):
            return
        self._speichern()
        await self.takt()

    def karte(self) -> List[Dict[str, Any]]:
        """Fuer die Karte am Status von FOXdev: je Geraet Name, Schluessel, Auswahl und Dose (die Lage steht an der Auswahl)."""
        return [{"device_key": g["device_key"], "name": g["name"], "auswahl": self.auswahl_ids.get(g["device_key"], ""),
                 "dose": g["switch_entity_id"]} for g in self.liste()]

    def anzeige(self) -> Dict[str, Any]:
        """Fuer die Diagnose: Zaehler, die juengsten Befehle, je Geraet die Lage und die juengste Probe."""
        return {"zaehler": dict(self.zaehler), "letzte": list(self.letzte), "lagen": dict(self.lagen),
                "probe": list(self.proben[-1]) if self.proben else None}


# ----------------------------------------------------------------------------------------------------------------------
# Die Entitaeten je Ueberschussgeraet (am Geraet "FOXdev <Name>"): die Auswahl und die fuenf Werte
# ----------------------------------------------------------------------------------------------------------------------
class UeberschussEntitaet:
    _attr_has_entity_name = True
    _attr_should_poll = False
    _plattform = ""

    def _einrichten(self, u: Ueberschuss, entry_id: str, g: Dict[str, Any], objekt: str, schluessel: str, icon: str) -> None:
        self._u = u
        self.device_key = g["device_key"]
        # wie die Zyklusdauer: entity_id nach der Dose des Schluessels, unique_id nach dem Schluessel (bleibt beim Umzug)
        self.entity_id = f"{self._plattform}.foxdev_{_slug(self.device_key.split('.', 1)[-1])}_{objekt}"
        self._attr_unique_id = f"{entry_id}_foxdev_{objekt}_{_slug(self.device_key)}"
        self._attr_translation_key = schluessel
        self._attr_icon = icon
        self._zuletzt: Any = None
        teile.haushaltsgeraet_einordnen(self, entry_id, self.device_key, g["name"])

    def _lage(self) -> Dict[str, Any]:
        return self._u.lagen.get(self.device_key) or {}

    @property
    def available(self) -> bool:
        return self.device_key in self._u.lagen

    def _stand(self) -> Any:
        return (self.available,)

    def _pruefen(self) -> None:
        jetzt = self._stand()
        if jetzt == self._zuletzt:
            return
        self._zuletzt = jetzt
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self._zuletzt = self._stand()
        self._u.zuhoerer.append(self._pruefen)
        self.async_on_remove(lambda: self._u.zuhoerer.remove(self._pruefen) if self._pruefen in self._u.zuhoerer else None)


class UeberschussAuswahl(UeberschussEntitaet, SelectEntity):
    """select.foxdev_<Dose>_betrieb: aus, an, Überschuss (Bezeichnungen in translations/); die Lage als Attribute."""

    _plattform = "select"
    _attr_options = list(U.WAHLEN)
    ATTRIBUTE = ("ist_an", "grund", "text", "bis", "bedarf_w", "bedarf_quelle", "an_seit")

    def __init__(self, u: Ueberschuss, entry_id: str, g: Dict[str, Any]) -> None:
        self._einrichten(u, entry_id, g, "betrieb", "betrieb", "mdi:heat-pump-outline")
        u.auswahl_ids[self.device_key] = self.entity_id  # die vorgeschlagene; nach dem Anlegen die, die HA vergeben hat

    @property
    def current_option(self) -> Optional[str]:
        return self._lage().get("wahl")

    @property
    def extra_state_attributes(self) -> Dict[str, Any]:
        lage = self._lage()
        return {k: lage.get(k) for k in self.ATTRIBUTE}

    def _stand(self) -> Any:
        return (self.available, self.current_option, tuple(sorted(self.extra_state_attributes.items())))

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._u.auswahl_ids[self.device_key] = self.entity_id

    async def async_select_option(self, option: str) -> None:
        await self._u.wahl_setzen(self.device_key, option)


class UeberschussZahl(UeberschussEntitaet, NumberEntity):
    """number.foxdev_<Dose>_<Wert>: einer der fuenf Werte (kern/ueberschuss.GRENZEN); Bedarf 0 heisst gelernt oder Vorgabe."""

    _plattform = "number"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, u: Ueberschuss, entry_id: str, g: Dict[str, Any], name: str, objekt: str, einheit: str, schritt: float,
                 icon: str) -> None:
        self._name = name
        self._attr_native_min_value, self._attr_native_max_value = U.GRENZEN[name]
        self._attr_native_step = schritt
        self._attr_native_unit_of_measurement = einheit
        self._einrichten(u, entry_id, g, objekt, objekt, icon)

    @property
    def native_value(self) -> Optional[float]:
        werte = self._lage().get("werte") or {}
        return werte.get(self._name)

    def _stand(self) -> Any:
        return (self.available, self.native_value)

    async def async_set_native_value(self, value: float) -> None:
        await self._u.wert_setzen(self.device_key, self._name, value)


def auswahlen(u: Optional[Ueberschuss], entry_id: str) -> list:
    """Die Auswahlen (Plattform select), eine je Ueberschussgeraet."""
    return [] if u is None else [UeberschussAuswahl(u, entry_id, g) for g in u.liste()]


def zahlen(u: Optional[Ueberschuss], entry_id: str) -> list:
    """Die Werte (Plattform number), fuenf je Ueberschussgeraet."""
    if u is None:
        return []
    return [UeberschussZahl(u, entry_id, g, *z) for g in u.liste() for z in ZAHLEN]
