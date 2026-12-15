"""FOXhome, Stufe 5c1 der Gliederung (12.12.2026; docs/gliederung_plan_2026-12-08.md, Abschnitt 5, Punkt 3, F6): die Einstellungen des
Autos als Entitaeten am Geraet FOXcar.

Bis 5c1 waren sie Helfer in HA (input_number, input_datetime, input_text, input_boolean, input_select, input_button), und der Helfer war
die Wahrheit: FOXhome las ihn live, die Karte schrieb ihn. Seit 5c1 haelt FOXhome sie selbst, im eigenen Speicher
`.storage/foxhome.foxcar_einstellungen`:
  vorlauf      number  Vorklima Vorlauf, 15 bis 120 min
  reserve      number  Reserve, 5 bis 50 %
  akku_netto   number  Akku netto, 50 bis 100 kWh
  vk1_an       switch  Vorklima 1 (die erste Abfahrt an)
  vk1_zeit     time    Vorklima 1 Zeit (die Abfahrt, HH:MM:SS)
  vk1_tage     text    Vorklima 1 Tage (Wochentage als Ziffern 1-7, leer = einmal)
  vk2_an, vk2_zeit, vk2_tage  dasselbe fuer die zweite Abfahrt
  waechter     switch  Auto-Waechter
  lademodus    select  Lademodus (offen, sofort, abfahrt, nicht)
  nachladen    button  Nachladen (der Zustand ist die Zeit des letzten Drucks, wie am input_button)
Die Bereiche sind die der Helfer beim Betreiber (am 12.12.2026 auf der Anlage gelesen, nur die Eigenschaften).

Erster Start: Ohne eigenen Speicher beginnt FOXhome mit den Vorgaben (FELDER), sobald HA gestartet ist, und schreibt sie in den
Speicher. Ist der Speicher nicht lesbar, beginnt es ebenso, schreibt den Speicher aber nicht (Warnung im Log): Der alte Stand bleibt fuer
den naechsten Start liegen.

Bis Stufe 5c2b (12.12.2026; Plan Abschnitt 5c2) nahm der erste Start ohne Speicher einmal die Werte der Helfer, die der Untereintrag des
Autos nannte (der letzte Wechsel des Helfers blieb der letzte Wechsel), und bis zur Freigabe der Helfer galt eine Aenderung an einem
von ihnen als Einstellung (Rueckkanal _helfer_geaendert, "von Hand" wie am Helfer). Seit 5c2b nennt der Untereintrag die Helfer nicht
mehr (Migration 1.7), FOXhome liest keinen von ihnen; sie bleiben in HA, bis der Betreiber sie freigibt.

Erzeuger "5c" der Quellenweiche (quellenweiche.TAFEL): Die Leser 2, 3a und 4a lesen die Einstellungen im Prozess, als Text wie HA ihn an
der Entitaet zeigt, mit der Zeit des letzten Wechsels. `von_hand` sagt, ob der letzte Wechsel von einem Menschen kam (context.user_id).
FOXhomes eigene Schritte (Lademodus mitschreiben, einmalige Abfahrt aus, Waechter aus) setzen den Wert hier im Prozess (`setzen` mit
eigen=True) statt ueber einen Dienst; die Leser sehen den Wechsel wie vorher den des Helfers in HA.

Regel V13: kein Dienstaufruf, kein fremder Zustand. Die Entitaeten melden sich selbst (kein Abfragen).
"""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime, time as dtime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store

from . import teile
from .kern.ladestand import Wert
from .quellenweiche import ha_text

_LOGGER = logging.getLogger(__name__)

ERZEUGER = "5c"  # Name in der Tafel der Quellenweiche
SPEICHER_SCHLUESSEL = "foxhome.foxcar_einstellungen"
SPEICHER_VERSION = 1

NUMBER, SWITCH, TIME, TEXT, SELECT, BUTTON = "number", "switch", "time", "text", "select", "button"
LADEMODI: Tuple[str, ...] = ("offen", "sofort", "abfahrt", "nicht")
TAGE_MUSTER = r"^[1-7]{0,7}$"
ZEIT_MUSTER = r"^([01][0-9]|2[0-3]):[0-5][0-9](:[0-5][0-9])?$"


class Feld:
    """Eine Einstellung: Plattform, Schluessel der entity_id (<plattform>.foxcar_<objekt>), Name, Icon, Vorgabe und fuer Zahlen der
    Bereich (kleinster, groesster Wert, Schritt, Einheit)."""

    def __init__(self, plattform: str, objekt: str, name: str, icon: str, vorgabe: Any,
                 bereich: Optional[Tuple[float, float, float, str]] = None, einstellung: bool = False) -> None:
        self.plattform = plattform
        self.objekt = objekt
        self.name = name
        self.icon = icon
        self.vorgabe = vorgabe
        self.bereich = bereich
        self.einstellung = einstellung  # HA-Kategorie "Konfiguration" (Zahlen, Zeiten, Tage); Schalter, Auswahl und Knopf ohne

    @property
    def entity_id(self) -> str:
        return f"{self.plattform}.foxcar_{self.objekt}"


# Schluessel (bis Stufe 5c2b die Rolle im Untereintrag des Autos) -> Feld. Die Vorgaben gelten ohne Speicher (ein neuer Haushalt): Vorlauf
# 30 min, Reserve 20 % und Akku netto 77 kWh wie die Ersatzwerte der Kerne (kern/meldungen.py), Abfahrten aus, Waechter aus, Lademodus offen.
FELDER: Dict[str, Feld] = {
    "vorlauf": Feld(NUMBER, "vorlauf", "Vorklima Vorlauf", "mdi:timer-sand", 30.0, (15.0, 120.0, 1.0, "min"), einstellung=True),
    "reserve": Feld(NUMBER, "reserve", "Reserve", "mdi:battery-alert-variant-outline", 20.0, (5.0, 50.0, 1.0, "%"),
                    einstellung=True),
    "akku_netto": Feld(NUMBER, "akku_netto", "Akku netto", "mdi:car-battery", 77.0, (50.0, 100.0, 0.1, "kWh"), einstellung=True),
    "vk1_an": Feld(SWITCH, "vorklima_1", "Vorklima 1", "mdi:car-clock", False),
    "vk1_zeit": Feld(TIME, "vorklima_1_zeit", "Vorklima 1 Zeit", "mdi:clock-outline", "07:00:00", einstellung=True),
    "vk1_tage": Feld(TEXT, "vorklima_1_tage", "Vorklima 1 Tage", "mdi:calendar-week", "", einstellung=True),
    "vk2_an": Feld(SWITCH, "vorklima_2", "Vorklima 2", "mdi:car-clock", False),
    "vk2_zeit": Feld(TIME, "vorklima_2_zeit", "Vorklima 2 Zeit", "mdi:clock-outline", "07:00:00", einstellung=True),
    "vk2_tage": Feld(TEXT, "vorklima_2_tage", "Vorklima 2 Tage", "mdi:calendar-week", "", einstellung=True),
    "waechter": Feld(SWITCH, "waechter", "Auto-Wächter", "mdi:shield-car", False),
    "lademodus": Feld(SELECT, "lademodus", "Lademodus", "mdi:ev-station", "offen"),
    "nachladen_knopf": Feld(BUTTON, "nachladen", "Nachladen", "mdi:battery-charging-high", None),
}


def pruefen(schluessel: str, wert: Any) -> Tuple[bool, Any]:
    """(gueltig, Wert in FOXhomes Form): Zahl im Bereich (auf den Schritt gerundet), an/aus als bool, Zeit als HH:MM:SS, Tage als
    Ziffern 1-7 (hoechstens 7, leer erlaubt), Lademodus aus LADEMODI, Knopf als Zeit des Drucks (ISO) oder None."""
    f = FELDER[schluessel]
    if f.plattform == NUMBER:
        try:
            z = float(wert)
        except (TypeError, ValueError):
            return False, None
        lo, hi, schritt, _einheit = f.bereich
        if z != z or z < lo or z > hi:
            return False, None
        return True, round(round(z / schritt) * schritt, 6)
    if f.plattform == SWITCH:
        if isinstance(wert, bool):
            return True, wert
        if str(wert) in ("on", "off"):
            return True, str(wert) == "on"
        return False, None
    if f.plattform == TIME:
        if isinstance(wert, dtime):
            return True, wert.strftime("%H:%M:%S")
        t = str(wert or "")
        if not re.match(ZEIT_MUSTER, t):
            return False, None
        return True, t if len(t) == 8 else t + ":00"
    if f.plattform == TEXT:
        t = "" if wert is None else str(wert)
        return (True, t) if re.match(TAGE_MUSTER, t) else (False, None)
    if f.plattform == SELECT:
        return (True, str(wert)) if str(wert) in LADEMODI else (False, None)
    if f.plattform == BUTTON:
        if wert is None:
            return True, None
        try:
            datetime.fromisoformat(str(wert))
        except ValueError:
            return False, None
        return True, str(wert)
    return False, None


def als_text(schluessel: str, wert: Any) -> str:
    """Der Wert als Zustandstext, wie HA ihn an der Entitaet zeigt (und vorher am Helfer zeigte)."""
    f = FELDER[schluessel]
    if f.plattform == SWITCH:
        return "on" if wert else "off"
    if f.plattform == NUMBER:
        return ha_text(float(wert)) if wert is not None else "unknown"
    return ha_text(wert)


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


class FoxcarEinstellungen:
    """Die Einstellungen des Autos: Speicher (ohne ihn die Vorgaben), Erzeuger "5c" der Quellenweiche und Quelle der zwoelf Entitaeten
    am Geraet FOXcar (Kopf der Datei)."""

    LIEFERT = tuple(FELDER)

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.uebernommen = True  # fuer die Quellenweiche
        self.bereit = False
        self.uhr: Callable[[], float] = lambda: time.time()  # Pruefungen und die HA-Probe stellen sie
        self.werte: Dict[str, Any] = {}
        self.geaendert: Dict[str, float] = {}
        self.hand: Dict[str, bool] = {}
        self.herkunft: Dict[str, str] = {}  # je Schluessel "vorgabe" (Start ohne Speicher; bis 5c2b auch "helfer"), "speicher" danach
        self.uebernahme: Optional[str] = None  # Zeit der Uebernahme aus den Helfern (ISO, bis 5c2b), aus dem Speicher; sonst None
        self.speicher_fehler: Optional[str] = None
        self.zuhoerer: List[Callable[[], None]] = []  # die Entitaeten
        self._abonnenten: List[Callable[[str, Optional[Wert], Wert, float], None]] = []
        self._wenn_bereit: List[Callable[[], None]] = []
        self._speicher = Store(hass, SPEICHER_VERSION, SPEICHER_SCHLUESSEL)
        self._entladen = False

    # ------------------------------------------------------------------------------------------------------------------
    # Speicher und Uebernahme
    async def vorbereiten(self) -> None:
        """Beim Laden: der eigene Speicher. Steht er, ist FOXhome sofort bereit; sonst beginnt der Start mit den Vorgaben."""
        try:
            g = await self._speicher.async_load()
        except Exception as err:  # noqa: BLE001 - dann wie beim ersten Start, ohne zu schreiben (Kopf der Datei)
            self.speicher_fehler = "%s: %s" % (type(err).__name__, err)
            _LOGGER.warning("FOXhome FOXcar: Speicher der Einstellungen nicht gelesen (%s); die Werte kommen aus den Vorgaben und werden "
                            "nicht gespeichert", self.speicher_fehler)
            return
        if isinstance(g, dict) and isinstance(g.get("werte"), dict):
            self._laden(g)
            self.bereit = True

    def _laden(self, g: dict) -> None:
        jetzt = self.uhr()
        zeiten = g.get("geaendert") if isinstance(g.get("geaendert"), dict) else {}
        for k, f in FELDER.items():
            gueltig, w = pruefen(k, g["werte"].get(k)) if k in g["werte"] else (False, None)
            self.werte[k] = w if gueltig else f.vorgabe
            t = zeiten.get(k)
            self.geaendert[k] = float(t) if isinstance(t, (int, float)) else jetzt
            self.hand[k] = False
            self.herkunft[k] = "speicher" if gueltig else "vorgabe"
        self.uebernahme = g.get("uebernahme") if isinstance(g.get("uebernahme"), str) else None

    def anmelden(self) -> List[Callable[[], None]]:
        """Der Start mit den Vorgaben, sobald HA gestartet ist (vor den Lesern angemeldet: ihr Start liest dann schon hier). Bis Stufe
        5c2b dazu der Rueckkanal von den alten Helfern (Kopf der Datei)."""
        return [async_at_started(self.hass, self._start)]

    @callback
    def _start(self, _hass=None) -> None:
        """Ohne Speicher (ein neuer Haushalt, oder er war nicht lesbar): die Vorgaben, als letzter Wechsel jetzt. Bis Stufe 5c2b einmal
        aus den Helfern (Kopf der Datei)."""
        if self.bereit or self._entladen:
            return
        jetzt = self.uhr()
        for k, f in FELDER.items():
            self.werte[k] = f.vorgabe
            self.geaendert[k] = jetzt
            self.hand[k] = False
            self.herkunft[k] = "vorgabe"
        self.uebernahme = None
        _LOGGER.info("FOXhome FOXcar: Einstellungen ohne Speicher mit den Vorgaben begonnen")
        self.bereit = True
        self._speichern()
        wartend, self._wenn_bereit = self._wenn_bereit, []
        for fortsetzen in wartend:
            fortsetzen()
        self._entitaeten_melden()

    def _daten(self) -> dict:
        return {"werte": dict(self.werte), "geaendert": dict(self.geaendert), "uebernahme": self.uebernahme,
                "herkunft": dict(self.herkunft), "gespeichert": iso(self.uhr())}

    def _speichern(self) -> None:
        if self.speicher_fehler is not None or self._entladen or not self.bereit:
            return
        self._speicher.async_delay_save(self._daten, 0)

    async def abschluss(self) -> None:
        """Beim Entladen: der letzte Stand in den Speicher; danach aendert diese Instanz nichts mehr."""
        if self._entladen:
            return
        if self.bereit and self.speicher_fehler is None:
            await self._speicher.async_save(self._daten())
        self._entladen = True

    # ------------------------------------------------------------------------------------------------------------------
    # Setzen
    def setzen(self, schluessel: str, wert: Any, hand: bool = False, eigen: bool = False) -> bool:
        """Setzt eine Einstellung (von einer Entitaet, hand: ein Mensch; eigen: FOXhomes eigener Schritt). False, wenn der Wert
        ungueltig ist, FOXhome nicht bereit oder entladen ist oder sich nichts aendert."""
        if schluessel not in FELDER or not self.bereit or self._entladen:
            return False
        gueltig, w = pruefen(schluessel, wert)
        if not gueltig or w == self.werte.get(schluessel):
            return False
        jetzt = self.uhr()
        alt = self.geliefert(schluessel)
        self.werte[schluessel] = w
        self.geaendert[schluessel] = jetzt
        self.hand[schluessel] = bool(hand) and not eigen
        self.herkunft[schluessel] = "eigen" if eigen else "gesetzt"
        self._speichern()
        neu = self.geliefert(schluessel)
        for rueckruf in list(self._abonnenten):
            try:
                rueckruf(schluessel, alt, neu, jetzt)
            except Exception as err:  # noqa: BLE001 - ein Leser darf die anderen nicht aufhalten
                _LOGGER.warning("FOXhome FOXcar: %s beim Melden der Einstellung %s", type(err).__name__, schluessel)
        self._entitaeten_melden()
        return True

    def druecken(self, hand: bool = False) -> bool:
        """Der Knopf Nachladen: die Zeit des Drucks als neuer Wert (wie der Zustand am input_button)."""
        if not self.bereit or self._entladen:
            return False
        t = self.uhr()
        alt = self.werte.get("nachladen_knopf")
        neu = iso(t)
        if neu == alt:  # zweimal in derselben Mikrosekunde: eine Mikrosekunde spaeter, damit es ein Wechsel bleibt
            neu = iso(t + 1e-6)
        return self.setzen("nachladen_knopf", neu, hand=hand)

    def _entitaeten_melden(self) -> None:
        for melden in list(self.zuhoerer):
            melden()

    # ------------------------------------------------------------------------------------------------------------------
    # Erzeuger der Quellenweiche
    def geliefert(self, wert: str) -> Optional[Wert]:
        if not self.bereit or wert not in FELDER:
            return None
        t = self.geaendert.get(wert, 0.0)
        return Wert(als_text(wert, self.werte.get(wert)), t, t)

    def von_hand(self, wert: str) -> bool:
        return bool(self.hand.get(wert, False))

    def abonnieren(self, rueckruf: Callable[[str, Optional[Wert], Wert, float], None]) -> Callable[[], None]:
        self._abonnenten.append(rueckruf)

        def ab() -> None:
            if rueckruf in self._abonnenten:
                self._abonnenten.remove(rueckruf)

        return ab

    def wenn_bereit(self, fortsetzen: Callable[[], None]) -> None:
        if self.bereit:
            fortsetzen()
        else:
            self._wenn_bereit.append(fortsetzen)

    def anzeige(self) -> dict:
        """Fuer das Lesesystem und die Diagnose: woher die Werte kamen (ohne die Werte selbst)."""
        return {"bereit": self.bereit, "uebernahme": self.uebernahme, "herkunft": dict(sorted(self.herkunft.items())),
                "speicher_fehler": self.speicher_fehler}


class EinstellungEntitaet:
    """Gemeinsam fuer die zwoelf Entitaeten der Einstellungen (number.py, switch.py, time.py, text.py, select.py, button.py): am Geraet
    FOXcar mit Namen ohne Geraet und fester Kennung <Plattform>.foxcar_<Objekt> (teile.einordnen), nicht verfuegbar, bis FOXhome die
    Werte hat; sie melden sich nur bei einer Aenderung. Ob ein Mensch bedient, steht im Kontext des Aufrufs (context.user_id)."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    SCHLUESSEL = ""

    def _einrichten(self, einstellungen: FoxcarEinstellungen, entry_id: str, schluessel: str) -> None:
        f = FELDER[schluessel]
        self.SCHLUESSEL = schluessel
        self._e = einstellungen
        self._feld = f
        self._attr_unique_id = f"{entry_id}_foxcar_einstellung_{schluessel}"
        self._attr_name = f.name
        self._attr_icon = f.icon
        if f.einstellung:
            self._attr_entity_category = EntityCategory.CONFIG
        teile.einordnen(self, entry_id, teile.FOXCAR, f.entity_id)
        self._zuletzt: Optional[tuple] = None

    @property
    def available(self) -> bool:
        return self._e.bereit

    @property
    def _wert(self) -> Any:
        return self._e.werte.get(self.SCHLUESSEL)

    def _stand(self) -> tuple:
        return (self.available, self._wert)

    def _pruefen(self) -> None:
        jetzt = self._stand()
        if jetzt == self._zuletzt:
            return
        self._zuletzt = jetzt
        self.async_write_ha_state()

    def _von_mensch(self) -> bool:
        return getattr(getattr(self, "_context", None), "user_id", None) is not None  # HA: Entity._context des Aufrufs

    def _setzen(self, wert: Any) -> None:
        if not self._e.setzen(self.SCHLUESSEL, wert, hand=self._von_mensch()):
            gueltig, w = pruefen(self.SCHLUESSEL, wert)
            if not gueltig:
                raise ValueError(f"ungueltiger Wert fuer {self._feld.name}")

    async def async_added_to_hass(self) -> None:
        self._zuletzt = self._stand()  # den ersten Zustand schreibt HA selbst
        self._e.zuhoerer.append(self._pruefen)
        self.async_on_remove(lambda: self._e.zuhoerer.remove(self._pruefen) if self._pruefen in self._e.zuhoerer else None)


def schluessel(plattform: str) -> List[str]:
    """Die Schluessel der Einstellungen einer Plattform, in der Reihenfolge von FELDER."""
    return [k for k, f in FELDER.items() if f.plattform == plattform]


def einstellungen_von(entry: Any) -> Optional[FoxcarEinstellungen]:
    """Die Einstellungen des Eintrags (None ohne Auto)."""
    return getattr(getattr(entry, "runtime_data", None), "einstellungen", None)
