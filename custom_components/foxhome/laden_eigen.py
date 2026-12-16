"""FOXhome, Baustein 3a uebernommen: FOXhome steuert das Laden selbst (Teil 3 der Uebernahme von FOXcar, 04.12.2026).

Plan docs/uebernahme_foxcar_3_4_vorbereitung_2026-12-03.md (Teil 3), Bericht docs/baustein3_laden_steuern_2026-11-30.md (Abschnitt
"Uebernahme (Teil 3)"). Bis Stufe 2d, Schritt 8 eingeschaltet mit dem Schalter "FOXcar uebernehmen" (Zug A, Standard aus; seit Stufe
2d galt er ohne Angabe als an); ausgeschaltet entstand von hier nichts (bis Stufe 2d, Schritt 5 ausser der einen Rueckgabe an HAs
Helfer). Seit Schritt 8 (10.12.2026) legt die Einrichtung EigenesLaden direkt an, seit Teil 8d-C immer, gleich, was unter dem Schalter
gespeichert ist; bis dahin entstand es im Schatten von 3a (schatten_laden.py), der nur weitergab.

FOXhome tut, was heute die 3 Automationen des Ladens (schatten_laden.AUTOMATIONEN: Ladeplan mit der Frage beim Anstecken,
Vorklimatisierung mit Hausstrom, Nachladen auf den Stand nach der letzten Ladung) mit ihren 7 Vorlagen tun, mit dem Kern
(kern/laden.py), mit dem bis Stufe 2d, Schritt 8 auch der Schatten rechnete:
  - die Frage ans Handy beim Anstecken (Knoepfe Sofort, Zur Abfahrt, Gar nicht), die stille Bestaetigung und das Wegnehmen der Frage
    beim Abstecken (notify, dieselbe Zeile in ERLAUBT wie fuer 1 und 2);
  - den Lademodus (bis Stufe 5c1 HAs Helfer input_select.auto_lademodus, FOXcar waehlte dort, FOXhome schrieb ihn mit; seitdem
    FOXhomes eigene Einstellung select.foxcar_lademodus, foxcar_einstellungen.py);
  - die zwei einmaligen Abfahrten nach ihrem Fenster aus (bis 5c1 HAs Helfer input_boolean.auto_vorklima_1 und _2, seitdem FOXhomes
    switch.foxcar_vorklima_1 und _2; seit Stufe 5c2b nur noch dort, ohne Rueckfall auf HAs Helfer);
  - die Box (Start, Pause, Sollwert) ueber FOXhomes Box (box_eigen.py, unten); bis Zug B ueber FOXcores FOXwallbox
    (switch.foxwallbox_laden, number.foxwallbox_ladeleistung);
  - die 3 Merker (Frage gestellt, Merker der Vorklimatisierung, Leistung vorher) im eigenen Speicher .storage/foxhome.laden statt in
    HAs Helfern, dazu den letzten Wert des Ladeziels (die Vorlage nimmt ihn als this.state, und HA stellt ihn beim Start wieder her);
  - die 7 Vorlagen rechnet der Kern; vier FOXcar-Entitaeten zeigen sie (sensor.py): Ladeziel (mit Quelle), Ladeplan Start,
    Vorklimatisierung (Status, Abfahrt, Fenster) und Nachladen (kWh, Ziel).
"Laden am Ladeziel pausieren" (aus seit 25.11.) baut FOXhome nicht nach, wie der Kern.

Ereignisse (wie bis Stufe 2d, Schritt 8 im Schatten): Wechsel der Quellen (mit "von Hand": context.user_id), die Knoepfe im Push,
eine Wahl des Lademodus von aussen (FOXcar), die volle Minute (mit der echten Zeit, wie HA die Vorlagen mit now() rechnet), faellige
Zeiten (die geplante Zeit, wie HAs Zeit- und for-Ausloeser). Der Lademodus, den FOXhome selbst setzt, ist keine Wahl (der Kern hat den
Ladeplan dafuer schon ausgeloest, wie in HA die Automation sich selbst); seit Stufe 5c1 erkennt 3a das am Riegel _setzt_selbst, bis dahin
am eigenen Kontext. Jeder Dienstaufruf ueber den Ausfuehrer traegt weiter einen eigenen Kontext, ohne user_id, also nie "von Hand". Bis
16.12.2026 merkte sich 3a diese Kontexte und die der Ausloesungen der 3 Automationen (ein Hoerer auf automation_triggered); seit 5c2b las
sie niemand mehr, sie sind weg. Die Box folgt einem Befehl nach 0,2 bis 0,3 s; das rechnet der Kern schon (Aufruf.ruf).

Ein Teil (Ladeplan, Vorklimatisierung, Nachladen) ruft wie seine Automation einen Dienst nach dem anderen und wartet je auf HA
(Ausfuehrer.rufen_warten); was ein spaeterer Schritt fuer denselben Teil ruft, wartet dahinter (wie queued). Die drei Teile laufen
nebeneinander wie die drei Automationen.

Woher die Rollen kommen (Quellenweiche, Leser "3a"): Ladestand und Punkte je kWh im Prozess bei Baustein 1, der Merkzettel seit der
letzten Ladung bei Baustein 2, das Rueckfall-Ziel aus FOXhomes Einstellung (statt FOXevvcs Ziel), alles andere bei HA (Status, Wunsch und
Sollwert der Box bei FOXcores FOXwallbox bis Zug B). Umgekehrt lesen 1 und 2 Ladeziel, Merker und Fenster der Vorklimatisierung hier
(Erzeuger "3a"); der Start wartet auf 1 und 2 (hoechstens WEICHE_WARTEN_S).

Ohne Riegel seit Stufe 2d der Gliederung (09.12.2026, Schritt 3): FOXhome schaltet, setzt und meldet, gleich in welchem Zustand die 3
Automationen sind. Bis dahin nur, solange alle 3 den Zustand "off" hatten (sonst gezaehlt als blockiert, nie zwei Schreiber); die
Rueckgabe an HAs Helfer pruefte sie noch bis Schritt 5.

Uebernahme und Rueckweg: Beim ersten Start mit dem Schalter an nahm FOXhome einmal den Stand der 3 Merker aus HAs Helfern (und das
Ladeziel aus HAs Vorlage), danach nur den eigenen Speicher; seit Stufe 5c2b (12.12.2026) beginnt es ohne Speicher mit den Vorgaben (Frage
nicht gestellt, kein Merker, keine Leistung vorher) und dem Ladeziel aus HAs Vorlage. Schalter aus: FOXhome schreibt nichts an HAs
Helfer zurueck (bis Stufe 2d, Schritt 5 gab es ihnen die 3 Merker beim naechsten Start einmal zurueck) und steuert nicht (bis Schritt 8
verglich dann der Schatten mit HA); der eigene Speicher bleibt, wie er ist, und eingeschaltet macht FOXhome mit ihm weiter. Startet HA,
wartet die Vorklimatisierung wie in HA 2 min (Lauf "neustart"); laedt FOXhome neu, waehrend HA laeuft, haengt sich der Kern ohne die
Start-Ausloeser an. Haelt HA an, enden die Laeufe wie die der Automationen (der Kern bekommt stopp); die Merker stehen schon im Speicher.

Seit Teil 5 (3b Box stellen, 04.12.2026): Mit "Box stellen uebernehmen" liest 3a Status, Wunsch und Sollwert der Box im Prozess bei 3b
(Quellenweiche; ein Wechsel von Hand an switch.foxcar_laden zieht den Lademodus nach wie heute einer an FOXcores Schalter), und solange
FOXhome die Box stellt (Verriegelung offen), gehen die Befehle an die Box (Start, Pause, Sollwert) im Prozess an FOXhomes Box, als
Bedienung "hand" wie heute. Seit Stufe 2d der Gliederung (Schritt 4, 09.12.2026) nur dorthin: Gibt es keine Box, ist sie zu oder nimmt
sie den Befehl nicht an, lehnt 3a ihn sichtbar ab: gezaehlt als nicht gerufen und als box_abgelehnt, mit Warnung im Log, in den letzten
Aufrufen und mit einer Meldung ans Handy (die erste sofort, dann hoechstens einmal je ABGELEHNT_MELDEN_S; die Probleme von 3a zeigt seit
Stufe 2c kein Sensor mehr). Bis dahin ging er dann an FOXcores FOXwallbox.

Regel V13: Dienste nur ueber uebernahme.Ausfuehrer (ERLAUBT); kein Ereignis, kein fremder Zustand.
"""

from __future__ import annotations

import logging
import time
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_utc_time,
    async_track_state_change_event,
    async_track_utc_time_change,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store

from .kern import laden as L
from .kern.ladestand import Wert
from .quellenweiche import ha_text
from .schatten import iso, wert_aus
from . import bestand
from . import schatten_laden as SL
from .foxcar_einstellungen import als_text as einstellung_text, pruefen as einstellung_pruefen
from .schatten_laden import AKTION, NICHT_DA, TEILE, _mensch, _ts

_LOGGER = logging.getLogger(__name__)

LESER = "3a"  # Name dieses Bausteins in der Tafel der Quellenweiche
EINSTELLUNGEN_ERZEUGER = "5c"  # Stufe 5c1: der Erzeuger der Einstellungen des Autos (foxcar_einstellungen.ERZEUGER)
SPEICHER_SCHLUESSEL = "foxhome.laden"
SPEICHER_VERSION = 1
WEICHE_WARTEN_S = 60.0  # so lange wartet der Start auf Baustein 1 und 2 (Ladestand, Punkte je kWh, seit der letzten Ladung)
# Die 3 Merker im eigenen Speicher (Felder im Kern). Bis Stufe 5c2b (12.12.2026) standen hier auch ihre Helfer in HA (MERKER, merker:
# Feld im Kern -> Helfer), aus denen der erste Start ohne Speicher sie nahm.
MERKER_FELDER = ("ladefrage", "vk_merker", "leistung_vorher")
MERKER_VORGABE: Dict[str, Any] = {"ladefrage": "off", "vk_merker": "", "leistung_vorher": None}
# Was 3a im Prozess liefert (Felder des Kerns), in der Reihenfolge der Meldung: erst die Vorlagen, dann der Helfer (in HA schreibt eine
# Automation den Merker erst nach dem Wechsel des Fensters)
LIEFERT: Tuple[str, ...] = ("ladeziel", "vk_fenster", "vk_merker")
# Die Merker stehen im eigenen Speicher, die Frage geht an das Handy (HANDY), die Befehle an die Box an FOXhomes Box (BOX_BEFEHLE; bis
# Stufe 2d, Schritt 4 sonst an FOXcores switch.foxwallbox_laden und number.foxwallbox_ladeleistung)
BOX_BEFEHLE: Tuple[Tuple[str, str], ...] = (("ein", "schalter"), ("aus", "schalter"), ("setzen", "leistung"))
# Stufe 5c1 (12.12.2026): Lademodus und die einmaligen Abfahrten sind FOXhomes eigene Einstellungen des Autos (foxcar_einstellungen.py).
# Ziel im Kern -> (Schluessel der Einstellung, Wert; None: die Option aus dem Aufruf); der Aufruf setzt sie im Prozess statt ueber einen
# Dienst an HAs Helfer. Bis Stufe 5c2b (12.12.2026) ging er ohne die Einstellungen an HAs Helfer (ZIELE, ziele: Ziel im Kern -> Domain,
# Dienst und Helfer); seitdem bleibt er dann aus.
EINSTELLUNG_BEFEHLE: Dict[Tuple[str, str], Tuple[str, Any]] = {
    ("setzen", "lademodus"): ("lademodus", None),
    ("aus", "vk1_an"): ("vk1_an", False),
    ("aus", "vk2_an"): ("vk2_an", False),
}
AUFRUF_ARTEN = ("melden", "lademodus", "box", "abfahrt_aus")  # Zaehler der gerufenen Dienste je Art (anzeige)
ABGELEHNT_MELDEN_S = 3600.0  # seit Stufe 2d, Schritt 4: ein abgelehnter Befehl an die Box geht ans Handy, dann hoechstens einmal je Stunde
LETZTE_MAX = 10
HA_HAELT_AN = "homeassistant_stop"  # homeassistant.const.EVENT_HOMEASSISTANT_STOP (die HA-Probe prueft den Namen gegen HA)
# Woher das Ladeziel kommt (Attribut quelle an sensor.foxcar_ladeziel)
QUELLE_AUTO, QUELLE_LETZTER, QUELLE_RUECKFALL = "Auto", "letzter Wert", "Rückfall"


def _text(hass: HomeAssistant, eid: Optional[str], ersatz: str) -> str:
    z = hass.states.get(eid) if eid else None  # seit Stufe 6f: ohne Rolle (ein neues Auto hat keine Vorlagen) der Ersatz
    return ersatz if z is None or z.state in NICHT_DA else str(z.state)


def _art(a: L.Aufruf) -> str:
    if a.ziel == "handy":
        return "melden"
    if a.ziel == "lademodus":
        return "lademodus"
    if a.ziel in ("vk1_an", "vk2_an"):
        return "abfahrt_aus"
    return "box"


def _steht_schon(e: Any, schluessel: str, wert: Any) -> bool:
    """16.12.2026: Steht die Einstellung des Autos schon auf diesem Wert? Dann gibt setzen False (es aendert sich nichts), und der
    Aufruf gilt wie in HA ein gleicher Wert am Helfer als gesetzt. Ohne geladene Einstellungen (nichts geliefert) oder mit einem
    ungueltigen Wert nie."""
    jetzt = e.geliefert(schluessel)
    if jetzt is None:
        return False
    gueltig, soll = einstellung_pruefen(schluessel, wert)
    return gueltig and jetzt.zustand == einstellung_text(schluessel, soll)


def _auto_ziel(q: L.Quellen) -> Optional[float]:
    """Das Ziel im Auto, wenn die Vorlage es nimmt (50 bis 100 %), sonst None."""
    a = L.zahl(None if q.auto_ziel is None else q.auto_ziel.zustand)
    return a if a is not None and 50 <= a <= 100 else None


class EigenesLaden:
    """Uebernommen: steuert das Laden mit dem Kern wie die 3 Automationen (Kopf der Datei); Erzeuger der Quellenweiche fuer 1 und 2."""

    def __init__(self, hass: HomeAssistant, ausfuehrer, weiche=None, rueckfall_ziel: int = 80) -> None:
        self.hass = hass
        self.ausfuehrer = ausfuehrer
        # Stufe 4c, dritter Teil: was es liest, aus dem Haushalt der Einrichtung (bestand.von: der seines Ausfuehrers)
        self.stellen = SL.stellen(bestand.von(ausfuehrer))
        self.weiche = weiche
        self.rueckfall_ziel = rueckfall_ziel
        self.uebernommen = True  # fuer die Quellenweiche (Erzeuger "3a")
        self.box: Optional[Callable[[], Any]] = None  # Teil 5: holt FOXhomes Box (box_eigen.EigeneBox), spaet gebunden; None ohne 3b
        self.einstellungen: Optional[Callable[[], Any]] = None  # Stufe 5c1: holt FOXhomes Einstellungen des Autos, spaet gebunden
        self._setzt_selbst = False  # Stufe 5c1: waehrend 3a eine Einstellung selbst setzt (wie vorher der eigene Kontext am Helfer)
        self.an_die_box = 0  # Teil 5: Befehle, die im Prozess an FOXhomes Box gingen
        self.box_abgelehnt = 0  # seit Stufe 2d, Schritt 4: Befehle an die Box ohne offene Box (vorher an FOXcores FOXwallbox)
        self._abgelehnt_gemeldet: Optional[float] = None  # wann die letzte Meldung eines abgelehnten Befehls ans Handy ging
        self.uhr: Callable[[], float] = lambda: time.time()  # Pruefungen und die HA-Probe stellen sie
        self._speicher = Store(hass, SPEICHER_VERSION, SPEICHER_SCHLUESSEL)
        self._gespeichert: Any = None
        self._stand_gespeichert: tuple = ()
        self.speicher_fehler: Optional[str] = None
        self.z: Optional[L.Zustand] = None
        self.bereit = False
        self.seit: Optional[str] = None
        self.merker_von: Optional[str] = None  # "vorgabe" (erster Start ohne Speicher; bis Stufe 5c2b "helfer") oder "speicher"
        self.anfang: Optional[str] = None  # "start" (HA startete) oder "angehaengt" (FOXhome kam dazu)
        self.gestartet_ts: Optional[float] = None
        self.ladeziel_quelle: Optional[str] = None  # Auto, letzter Wert, Rueckfall
        self.gebunden: Dict[str, Tuple[str, str]] = {}  # Rolle -> (Erzeuger, Wert), gelesen im Prozess; gesetzt beim Anmelden
        self.weiche_fehler: Optional[str] = None
        self.aufrufe: Dict[str, int] = {art: 0 for art in AUFRUF_ARTEN}  # gerufen
        self.nicht_gerufen = 0  # der Ausfuehrer liess aus (Ziel fehlt oder nicht verfuegbar), verweigerte oder HA warf
        self.ausnahmen = 0
        self.fehler: Optional[str] = None
        self.gewaehlt: Optional[dict] = None
        self.letzte: List[dict] = []
        self.werte_zuhoerer: List[Callable[[], None]] = []  # die vier FOXcar-Entitaeten von 3a
        self._abonnenten: List[Callable[[str, Optional[Wert], Wert, float], None]] = []
        self._wenn_bereit: List[Callable[[], None]] = []
        self._geliefert: Dict[str, Wert] = {}
        self._rolle = {eid: rolle for rolle, eid in self.stellen.quellen.items()}
        self._rueckfall = Wert(str(rueckfall_ziel), 0.0, 0.0)
        self._schlangen: Dict[str, List[L.Aufruf]] = {teil: [] for teil in TEILE}
        self._laeuft: Dict[str, bool] = {teil: False for teil in TEILE}
        self._mitten = False
        self._wartet = False
        self._warten_ab: Optional[Callable[[], None]] = None
        self._wecker_ab: Optional[Callable[[], None]] = None
        self._wecker_ts: Optional[float] = None
        self._in_schritt = False
        self._nachher: List[Tuple[L.Ereignis, float]] = []
        self._entladen = False
        self._werte: tuple = ()

    # ------------------------------------------------------------------------------------------------------------------
    # Speicher, Anmelden, Start
    async def vorbereiten(self) -> None:
        """Beim Laden: den eigenen Speicher lesen (die Merker stellt erst der Start: aus dem Speicher, ohne ihn die Vorgaben)."""
        try:
            self._gespeichert = await self._speicher.async_load()
        except Exception as err:  # noqa: BLE001 - ohne Speicher kennt FOXhome die Merker nicht: dann beginnt es nicht
            self.speicher_fehler = "%s: %s" % (type(err).__name__, err)
            _LOGGER.warning("FOXhome Laden: Speicher nicht gelesen (%s); FOXhome steuert das Laden nicht", self.speicher_fehler)

    def _stand(self) -> tuple:
        if self.z is None:
            return ()
        return tuple(getattr(self.z, feld) for feld in MERKER_FELDER) + (self.z.ladeziel, self.ladeziel_quelle)

    def _daten(self) -> dict:
        return {"uebernommen": True, "seit": self.seit,
                "merker": {feld: getattr(self.z, feld) for feld in MERKER_FELDER} if self.z is not None else {},
                "ladeziel": self.z.ladeziel if self.z is not None else "unknown", "ladeziel_quelle": self.ladeziel_quelle,
                "gespeichert": iso(self.uhr())}

    def _speichern(self) -> None:
        if self.z is None or self._entladen:
            return
        stand = self._stand()
        if stand == self._stand_gespeichert:
            return
        self._stand_gespeichert = stand
        self._speicher.async_delay_save(self._daten, 0)

    async def abschluss(self) -> None:
        """Beim Entladen: der letzte Stand in den Speicher; danach rechnet und ruft diese Instanz nichts mehr."""
        if self._entladen:
            return
        if self.z is not None:
            await self._speicher.async_save(self._daten())
        self._entladen = True
        self._schlangen = {teil: [] for teil in TEILE}

    def anmelden(self) -> List[Callable[[], None]]:
        """Hoert auf die Quellen bei HA (ohne die gebundenen und ohne das Rueckfall-Ziel), die Knoepfe im Push, die volle Minute, die
        gebundenen Rollen bei 1, 2 und 5c (darunter seit Stufe 5c1 der Lademodus), das Anhalten und den Start von HA. Bis Stufe 5c2b
        hoerte er ohne die Einstellungen auf HAs Helfer des Lademodus, bis 16.12.2026 auf die Ausloesungen der 3 Automationen (seit 5c2b
        ohne Wirkung)."""
        zustand = getattr(self.hass, "state", None)
        self._mitten = str(getattr(zustand, "value", zustand) or "").lower() == "running"
        self.gebunden = self.weiche.gebunden(LESER) if self.weiche is not None else {}
        ids = [eid for rolle, eid in self.stellen.quellen.items() if rolle not in self.gebunden and rolle != "rueckfall_ziel" and eid]
        ab = [async_track_state_change_event(self.hass, ids, self._quelle)]
        ab += [
            self.hass.bus.async_listen("mobile_app_notification_action", self._aktion),
            async_track_utc_time_change(self.hass, self._minute, second=0),
        ]
        if self.gebunden:
            ab.append(self.weiche.abonnieren(LESER, self._erzeugt))
        ab.append(self.hass.bus.async_listen(HA_HAELT_AN, self._stopp))
        ab.append(async_at_started(self.hass, self._start))
        ab += [self._wecker_aus, self._warten_aus]
        return ab

    @callback
    def _stopp(self, event=None) -> None:
        """HA haelt an: die Laeufe enden wie die der Automationen (der Kern bekommt stopp); die Merker stehen schon im Speicher. Danach
        rechnet und ruft diese Instanz nichts mehr; was noch in den Schlangen der Teile stand, entfaellt (HA beendet laufende Ablaeufe)."""
        if self._entladen:
            return
        if self.z is not None:
            jetzt = self._zeit(event) if event is not None else self.uhr()
            self.z = L.schritt(self.z, self.quellen(jetzt), L.Ereignis("stopp")).zustand
        self._entladen = True
        self._schlangen = {teil: [] for teil in TEILE}
        self._wecker_aus()
        self._warten_aus()

    def _wecker_aus(self) -> None:
        if self._wecker_ab is not None:
            self._wecker_ab()
        self._wecker_ab = None
        self._wecker_ts = None

    def _warten_aus(self) -> None:
        self._wartet = False
        if self._warten_ab is not None:
            self._warten_ab()
        self._warten_ab = None

    @callback
    def _start(self, _hass=None) -> None:
        """HA ist gestartet (oder lief schon): die Merker und das letzte Ladeziel aus dem Speicher, ohne ihn die Vorgaben und das
        Ladeziel aus HAs Vorlage (bis Stufe 5c2b die Merker aus HAs Helfern); der Lademodus aus FOXhomes Einstellung (Quellenweiche, seit
        5c1; ohne sie "offen", bis 5c2b aus HAs Helfer). Fenster und Abfahrt rechnet er gleich (sie gehen als erster Wert an 1 und 2, wie
        in HA die Vorlagen vor den Automationen stehen). Dann wartet er auf Baustein 1 und 2 (Quellenweiche)."""
        if self.speicher_fehler is not None or self._entladen:
            return
        jetzt = self.uhr()
        g = self._gespeichert
        if isinstance(g, dict) and g.get("uebernommen") and isinstance(g.get("merker"), dict):
            m = g["merker"]
            merker = {"ladefrage": "on" if str(m.get("ladefrage")) == "on" else "off", "vk_merker": str(m.get("vk_merker") or ""),
                      "leistung_vorher": L.zahl(m.get("leistung_vorher"))}
            ladeziel = str(g.get("ladeziel") or "unknown")
            self.ladeziel_quelle = g.get("ladeziel_quelle")
            self.seit = g.get("seit")
            self.merker_von = "speicher"
        else:
            merker = dict(MERKER_VORGABE)
            ladeziel = _text(self.hass, self.stellen.vorlagen["ladeziel"], "unknown")  # HAs Vorlage: ihr letzter Wert (this.state)
            self.ladeziel_quelle = None
            self.seit = iso(jetzt)
            self.merker_von = "vorgabe"
        if "lademodus" in self.gebunden:  # Stufe 5c1: FOXhomes eigener Lademodus (Quellenweiche, Erzeuger 5c)
            w = self.weiche.wert(*self.gebunden["lademodus"])
            da = w is not None and w.zustand not in NICHT_DA
            z = L.Zustand(lademodus=w.zustand if da else "offen", lademodus_seit=w.geaendert if da else 0.0,
                          lademodus_hand=self.weiche.von_hand(*self.gebunden["lademodus"]) if da else False,
                          ladeziel=ladeziel, **merker)
        else:
            z = L.Zustand(lademodus="offen", ladeziel=ladeziel, **merker)  # ohne Einstellungen (bis 5c2b: HAs Helfer)
        q = self.quellen(jetzt)
        abfahrt = L._utc_iso(L.vk_abfahrt(q))  # dieselbe Form wie der Kern (Zeitsensor in UTC auf die Sekunde)
        fenster = L.vk_fenster(q, abfahrt)
        self.z = replace(z, vk_abfahrt=abfahrt, vk_fenster=fenster, vk_fenster_seit=jetzt if fenster == "on" else 0.0)
        self.ladeziel_quelle = self._quelle_des_ziels(q, None)
        self._speichern()
        self._liefern(jetzt)
        if self.gebunden and not self.weiche.bereit(LESER):
            # Quellenweiche: erst wenn 1 und 2 ihre Werte haben (in HA stehen Helfer und Vorlagen vor dem Start der Automationen)
            self._wartet = True
            self._warten_ab = async_call_later(self.hass, WEICHE_WARTEN_S, self._nicht_mehr_warten)
            self.weiche.wenn_bereit(LESER, self._erzeuger_bereit)
            return
        self._bereit_machen()

    def _erzeuger_bereit(self) -> None:
        if not self._wartet:
            return  # schon ohne die Erzeuger begonnen (WEICHE_WARTEN_S) oder entladen
        self._warten_aus()
        self._bereit_machen()

    @callback
    def _nicht_mehr_warten(self, _jetzt=None) -> None:
        self._warten_ab = None
        if not self._wartet:
            return
        self._wartet = False
        self.weiche_fehler = f"Baustein 1 oder 2 nach {WEICHE_WARTEN_S:.0f} s nicht bereit, Start ohne ihre Werte"
        _LOGGER.warning("FOXhome Laden: Quellenweiche, %s", self.weiche_fehler)
        self._bereit_machen()

    def _bereit_machen(self) -> None:
        if self._entladen:
            return
        jetzt = self.uhr()
        self.bereit = True
        self.gestartet_ts = jetzt
        self.anfang = "angehaengt" if self._mitten else "start"
        self._schritt(L.Ereignis("start"), jetzt, anhaengen=self._mitten)
        wartend, self._wenn_bereit = self._wenn_bereit, []
        for fortsetzen in wartend:
            fortsetzen()
        self._werte_melden()

    # ------------------------------------------------------------------------------------------------------------------
    # Quellen und Ereignisse
    def quellen(self, jetzt: float) -> L.Quellen:
        werte: Dict[str, Optional[Wert]] = {}
        for rolle, eid in self.stellen.quellen.items():
            if rolle == "rueckfall_ziel":
                werte[rolle] = self._rueckfall  # Teil 3: FOXhomes Einstellung statt FOXevvcs Ziel
            elif rolle in self.gebunden:
                werte[rolle] = self.weiche.wert(*self.gebunden[rolle])
            else:
                werte[rolle] = wert_aus(self.hass.states.get(eid)) if eid else None  # ohne Entitaet (nur im Prozess, kein Erzeuger)
        return L.Quellen(jetzt=jetzt, namen=self.stellen.namen, **werte)

    @callback
    def _quelle(self, event) -> None:
        if not self.bereit:
            return
        d = event.data
        alt, neu = d.get("old_state"), d.get("new_state")
        if alt is not None and neu is not None and alt.state == neu.state and alt.last_changed == neu.last_changed:
            return  # nur Attribute: Vorlagen und Ausloeser lesen keine
        rolle = self._rolle.get(d.get("entity_id"))
        if rolle is None or rolle in self.gebunden:
            return
        self._schritt(L.Ereignis("wechsel", rolle, wert_aus(alt), wert_aus(neu), hand=_mensch(neu)), self._zeit(event))

    # Bis Stufe 5c2b (12.12.2026) stand hier _lademodus: der Lademodus in HAs Helfer (selbst gesetzt keine Wahl, von einer der 3
    # Automationen "helfer", sonst eine Wahl). Seit 5c1 kommt die Wahl ueber die Quellenweiche (_erzeugt, Rolle lademodus).

    def _gewaehlt(self, wert: str, jetzt: float, hand: bool) -> None:
        """Eine Wahl des Lademodus von aussen (FOXcar am Handy oder an der Wand; hand: von einem Menschen)."""
        if self.z is None or wert == self.z.lademodus:
            return
        self.gewaehlt = {"zeit": iso(jetzt), "wert": wert, "von_hand": hand}
        self._schritt(L.Ereignis("wahl", wert=wert, hand=hand), jetzt)

    # Bis 16.12.2026 stand hier _ausloesung: die Kontexte der Ausloesungen der 3 Automationen (automation_triggered), mit denen _lademodus
    # bis Stufe 5c2b das Folgen erkannte; seitdem las sie niemand mehr.

    @callback
    def _aktion(self, event) -> None:
        """Ein Knopf im Push (Sofort, Zur Abfahrt, Gar nicht)."""
        if not self.bereit:
            return
        aktion = str((event.data or {}).get("action") or "")
        if aktion.startswith(AKTION):
            self._schritt(L.Ereignis("aktion", wert=aktion[len(AKTION):]), self._zeit(event))

    @callback
    def _erzeugt(self, rolle: str, alt: Optional[Wert], neu: Wert, jetzt: float) -> None:
        """Quellenweiche: ein Wechsel bei 1 oder 2 im Prozess, wie heute der Wechsel der alten Entitaet in HA. Der erste Wert (alt None)
        ist kein Wechsel: der Kern rechnet damit still (nur die Vorlagen)."""
        if not self.bereit:
            return
        if rolle == "lademodus":
            # Stufe 5c1: der Lademodus bei FOXhome (select.foxcar_lademodus): ein Wechsel ist eine Wahl wie vorher am Helfer, ausser 3a
            # setzt ihn gerade selbst (vorher: der eigene Kontext) oder er ist schon der Zustand des Kerns; der erste Wert ist keiner
            if self._setzt_selbst:
                return
            if alt is not None and neu is not None and neu.zustand not in NICHT_DA:
                self._gewaehlt(neu.zustand, jetzt, self.weiche.von_hand(*self.gebunden[rolle]) if self.weiche is not None else False)
            return
        if rolle in self.gebunden and self.weiche is not None and self.weiche.von_hand(*self.gebunden[rolle]):
            # Teil 5 (3b): ein Wechsel von Hand an FOXhomes Box (switch.foxcar_laden) wie heute einer an FOXcores Schalter
            self._schritt(L.Ereignis("wechsel", rolle, alt, neu, hand=True, still=alt is None), jetzt)
            return
        self._schritt(L.Ereignis("wechsel", rolle, alt, neu, still=alt is None), jetzt)

    @callback
    def _minute(self, jetzt) -> None:
        """Die volle Minute mit der echten Zeit: so rechnet HA die Vorlagen mit now() (async_track_utc_time_change, 50 bis 500 ms nach
        der Sekunde, bei einer haengenden Schleife spaeter); die Zeit-Ausloeser bekommen ihre geplante Zeit ueber den Wecker."""
        if self.bereit:
            self._schritt(L.Ereignis("minute"), _ts(jetzt))

    @callback
    def _termin(self, jetzt) -> None:
        self._wecker_ab = None
        self._wecker_ts = None
        if self.bereit and self.z is not None:
            termin = L.naechster_termin(self.z)
            self._schritt(L.Ereignis("zeit"), max(_ts(jetzt), termin if termin is not None else 0.0))

    def _zeit(self, event) -> float:
        zeit = getattr(event, "time_fired", None)
        return _ts(zeit) if zeit is not None else self.uhr()

    def _wecker(self) -> None:
        termin = L.naechster_termin(self.z) if self.z is not None and self.bereit and not self._entladen else None
        if termin == self._wecker_ts:
            return
        self._wecker_aus()
        if termin is not None:
            self._wecker_ab = async_track_point_in_utc_time(self.hass, self._termin, datetime.fromtimestamp(termin, tz=timezone.utc))
            self._wecker_ts = termin

    # ------------------------------------------------------------------------------------------------------------------
    # Rechnen und Ausfuehren
    def _schritt(self, ereignis: L.Ereignis, jetzt: float, anhaengen: bool = False) -> None:
        """Ein Ereignis in den Kern; seine Aufrufe gehen ueber den Ausfuehrer an HA (nur mit allen 3 Automationen aus), die Merker stehen
        danach im eigenen Speicher, geaenderte Werte gehen an 1 und 2. Was waehrend des Schritts kommt (auch die eigenen Wechsel, die HA
        gleich im Aufruf meldet), ist der naechste Schritt. `anhaengen`: der Start, waehrend HA laeuft, ohne den Lauf "neustart"."""
        if self.z is None or self._entladen:
            return
        if self._in_schritt:
            self._nachher.append((ereignis, jetzt))
            return
        self._in_schritt = True
        try:
            schlange: List[Tuple[L.Ereignis, float, bool]] = [(ereignis, jetzt, anhaengen)]
            while schlange and not self._entladen:
                e, t, ohne_neustart = schlange.pop(0)
                vorher = self.z
                q = self.quellen(t)
                try:
                    ergebnis = L.schritt(self.z, q, e)
                except Exception as err:  # noqa: BLE001 - ein Rechenfehler darf Home Assistant nicht stoeren
                    self.ausnahmen += 1
                    self.fehler = f"{type(err).__name__}: {err}"
                    _LOGGER.warning("FOXhome Laden: %s bei %s", self.fehler, e.art)
                    self._eintragen(e.art, "Ausnahme")
                    ergebnis = None
                if ergebnis is not None:
                    z = ergebnis.zustand
                    if ohne_neustart and z.vk_lauf is not None and z.vk_lauf.ausloeser.id == "neustart":
                        # FOXhome kam dazu, waehrend HA lief: wie eine neu geladene Automation ohne ihren Start-Ausloeser
                        z = replace(z, vk_lauf=None, termine=tuple(x for x in z.termine if x.art != "vk_weiter"))
                    self.z = z
                    self.ladeziel_quelle = self._quelle_des_ziels(q, vorher.ladeziel)
                    self._liefern(t)
                    self._ausfuehren(ergebnis.aufrufe)
                    self._speichern()
                schlange.extend((e2, t2, False) for e2, t2 in self._nachher)
                self._nachher = []
        finally:
            self._in_schritt = False
        self._wecker()
        self._werte_melden()

    def _quelle_des_ziels(self, q: L.Quellen, letzter: Optional[str]) -> Optional[str]:
        """Woher das Ladeziel kommt, wie die drei Zweige der Vorlage: aus dem Auto (es meldet 50 bis 100 %), sonst der letzte Wert
        (gehalten), sonst das Rueckfall-Ziel (es gab keinen letzten Wert). Ein gehaltener Rueckfall heisst so, solange er der Einstellung
        gleicht; `letzter` ist der Wert vor diesem Schritt (None: beim Start, der Wert stand schon da)."""
        ziel = self.z.ladeziel if self.z is not None else "unknown"
        wert = L.zahl(ziel)
        if wert is None:
            return None
        if _auto_ziel(q) is not None:
            return QUELLE_AUTO
        if letzter is not None and ziel != letzter:  # eben gewechselt, ohne Ziel im Auto
            l = L.zahl(letzter)
            return QUELLE_LETZTER if l is not None and 50 <= l <= 100 else QUELLE_RUECKFALL
        if self.ladeziel_quelle == QUELLE_RUECKFALL and wert == float(self.rueckfall_ziel):
            return QUELLE_RUECKFALL
        return QUELLE_LETZTER

    def _ausfuehren(self, aufrufe) -> None:
        """Die Aufrufe des Kerns: die Merker stehen schon in seinem Zustand (eigener Speicher); alles andere geht in die Schlange seines
        Teils, in der Reihenfolge des Kerns (ein Teil, der gerade nicht ruft, beginnt sofort mit seinem ersten Aufruf)."""
        for a in aufrufe:
            if a.ziel in MERKER_FELDER:
                continue
            self._schlangen[a.quelle].append(a)
            if not self._laeuft[a.quelle]:
                self._laeuft[a.quelle] = True
                self.hass.async_create_task(self._abarbeiten(a.quelle), name=f"foxhome_laden_{a.quelle}")

    async def _abarbeiten(self, teil: str) -> None:
        """Die Schlange eines Teils, ein Aufruf nach dem anderen, je mit Warten auf HA (wie die Schritte seiner Automation)."""
        try:
            while self._schlangen[teil] and not self._entladen:
                a = self._schlangen[teil].pop(0)
                try:
                    await self._rufen(a)
                except Exception as err:  # noqa: BLE001 - ein Fehler beim Rufen darf die Schlange nicht anhalten
                    self.ausnahmen += 1
                    self.fehler = f"{type(err).__name__}: {err}"
                    _LOGGER.warning("FOXhome Laden: %s beim Aufruf %s %s", self.fehler, a.art, a.ziel)
        finally:
            self._laeuft[teil] = False

    async def _rufen(self, a: L.Aufruf) -> None:
        if self._an_die_einstellungen(a):
            return
        if await self._an_die_box(a):
            return
        d = a.inhalt
        if a.ziel == "handy":
            domain, dienst, daten = self.stellen.handy[0], self.stellen.handy[1], dict(d)
        else:
            self.nicht_gerufen += 1
            self.fehler = f"unbekannter Aufruf: {a.art} {a.ziel}"
            self._eintragen(a.art, "unbekannt")
            return
        kontext = Context()  # ein eigener Kontext ohne user_id (bis 16.12.2026 auch gemerkt, seit Stufe 5c2b las ihn niemand mehr)
        gerufen = await self.ausfuehrer.rufen_warten(domain, dienst, daten, kontext) if self.ausfuehrer is not None else False
        if gerufen:
            self.aufrufe[_art(a)] += 1
        else:
            self.nicht_gerufen += 1
        self._eintragen(_art(a), "gerufen" if gerufen else "nicht gerufen")

    def _an_die_einstellungen(self, a: L.Aufruf) -> bool:
        """Stufe 5c1: Lademodus und einmalige Abfahrten (EINSTELLUNG_BEFEHLE) setzt der Aufruf im Prozess in FOXhomes Einstellungen des
        Autos, als eigenen Schritt (kein Mensch), gezaehlt wie vorher der Dienst. Ohne die Einstellung in der Quellenweiche bleibt er seit
        Stufe 5c2b aus, gezaehlt als nicht gerufen (bis dahin ging er dann ueber den Ausfuehrer an HAs Helfer). Seit 16.12.2026 zaehlt,
        was setzen zurueckgibt: Nimmt die Einstellung den Wert nicht (nicht bereit, entladen, ungueltig) und steht sie auch nicht schon
        darauf, ist der Aufruf nicht gerufen, mit Fehler (bis dahin galt jeder als gesetzt); ein gleicher Wert gilt wie in HA am Helfer
        als gesetzt (setzen gibt dann False, es aendert sich nichts). False nur fuer einen anderen Aufruf."""
        befehl = EINSTELLUNG_BEFEHLE.get((a.art, a.ziel))
        if befehl is None:
            return False
        holen = self.einstellungen
        e = holen() if holen is not None else None
        if e is None or (EINSTELLUNGEN_ERZEUGER, befehl[0]) not in set(self.gebunden.values()):
            self.nicht_gerufen += 1
            self.fehler = f"ohne Einstellungen des Autos: {a.art} {a.ziel}"
            self._eintragen(_art(a), "ohne Einstellungen")
            return True
        schluessel, wert = befehl
        ziel = a.inhalt.get("option") if wert is None else wert
        self._setzt_selbst = True
        try:
            gesetzt = e.setzen(schluessel, ziel, eigen=True)
        finally:
            self._setzt_selbst = False
        if not gesetzt and not _steht_schon(e, schluessel, ziel):
            self.nicht_gerufen += 1
            self.fehler = f"Einstellung des Autos nicht gesetzt: {a.art} {a.ziel}"
            self._eintragen(_art(a), "nicht gesetzt")
            return True
        self.aufrufe[_art(a)] += 1
        self._eintragen(_art(a), "gesetzt")
        return True

    async def _an_die_box(self, a: L.Aufruf) -> bool:
        """Teil 5 (3b): Ein Befehl an die Box (BOX_BEFEHLE) geht im Prozess an FOXhomes Box, als Bedienung "hand" wie heute an FOXcores
        Schalter und Schieber (eins zu eins: Automationen zaehlen als von Hand), und wartet wie dort, bis sie gestellt hat. Gibt es keine
        Box, ist sie zu oder nimmt sie ihn nicht an (ohne eigenen Stand), wird er abgelehnt: gezaehlt (nicht gerufen, box_abgelehnt),
        gewarnt, in den letzten Aufrufen und ans Handy gemeldet (seit Stufe 2d, Schritt 4; vorher ging er dann an FOXcores FOXwallbox).
        False nur fuer einen anderen Aufruf."""
        if (a.art, a.ziel) not in BOX_BEFEHLE:
            return False
        holen = self.box
        box = holen() if holen is not None else None
        art = _art(a)
        if box is None:
            grund = "keine Box"
        else:
            grund = box.verriegelung() or (None if box.offen else box.grund or "Box zu")
        if grund is None:
            if a.ziel == "schalter":
                angenommen = await box.bedienen_warten("laden", a.art == "ein")
            else:
                angenommen = await box.bedienen_warten("leistung", a.inhalt.get("value"))
            if angenommen:
                self.an_die_box += 1
                self.aufrufe[art] += 1
                self._eintragen(art, "an FOXhomes Box")
                return True
            grund = "Box ohne Stand"
        self.nicht_gerufen += 1
        self.box_abgelehnt += 1
        self.fehler = f"Befehl an die Box abgelehnt: {grund}"
        self._eintragen(art, f"abgelehnt: {grund}")
        _LOGGER.warning("FOXhome Laden: %s %s an die Box abgelehnt (%s)", a.art, a.ziel, grund)
        jetzt = self.uhr()
        if self.ausfuehrer is not None and (self._abgelehnt_gemeldet is None or jetzt - self._abgelehnt_gemeldet >= ABGELEHNT_MELDEN_S):
            self._abgelehnt_gemeldet = jetzt
            was = ("Start" if a.art == "ein" else "Pause") if a.ziel == "schalter" else f"Sollwert {a.inhalt.get('value')} W"
            self.ausfuehrer.melden({"title": "FOXhome: Ladebefehl abgelehnt",
                                    "message": f"{was} ging nicht an die Box: {grund} ({self.box_abgelehnt}x seit dem Start). Bitte die "
                                               "Box in FOXhome und die Ladestation in HA prüfen."})
        return True

    # ------------------------------------------------------------------------------------------------------------------
    # Erzeuger der Quellenweiche (1 und 2 lesen Ladeziel, Merker und Fenster der Vorklimatisierung)
    def geliefert(self, wert: str) -> Optional[Wert]:
        """Ein Wert aus LIEFERT wie in HAs alter Entitaet: Text, letzter Wechsel; None vor dem Start."""
        return self._geliefert.get(wert)

    def abonnieren(self, rueckruf: Callable[[str, Optional[Wert], Wert, float], None]) -> Callable[[], None]:
        self._abonnenten.append(rueckruf)
        return lambda: self._abonnenten.remove(rueckruf) if rueckruf in self._abonnenten else None

    def wenn_bereit(self, fortsetzen: Callable[[], None]) -> None:
        if self.bereit:
            fortsetzen()
        else:
            self._wenn_bereit.append(fortsetzen)

    def _liefern(self, jetzt: float) -> None:
        """Was sich an LIEFERT geaendert hat, als Wechsel an die Abonnenten: erst alle Werte neu, dann die Meldungen."""
        if self.z is None:
            return
        wechsel = []
        for wert in LIEFERT:
            text = ha_text(getattr(self.z, wert))
            alt = self._geliefert.get(wert)
            if alt is not None and alt.zustand == text:
                continue
            neu = Wert(text, jetzt, jetzt)
            self._geliefert[wert] = neu
            wechsel.append((wert, alt, neu))
        for wert, alt, neu in wechsel:
            for rueckruf in list(self._abonnenten):
                try:
                    rueckruf(wert, alt, neu, jetzt)
                except Exception as err:  # noqa: BLE001 - ein Fehler beim Leser darf das Laden nicht stoeren
                    _LOGGER.warning("FOXhome Laden: Quellenweiche, Leser warf %s: %s", type(err).__name__, err)

    # ------------------------------------------------------------------------------------------------------------------
    # Anzeige
    def werte(self) -> tuple:
        """Was die vier FOXcar-Entitaeten zeigen; aendert sich etwas davon, melden sie sich."""
        z = self.z
        if z is None or not self.bereit:
            return (False,)
        return (True, z.ladeziel, self.ladeziel_quelle, z.lp_start, z.vk_status, z.vk_abfahrt, z.vk_fenster, z.nachladen_kwh,
                z.nachladen_ziel)

    def _werte_melden(self) -> None:
        jetzt = self.werte()
        if jetzt == self._werte:
            return
        self._werte = jetzt
        for melden in list(self.werte_zuhoerer):
            melden()

    def _eintragen(self, art: str, ergebnis: str) -> None:
        self.letzte = (self.letzte + [{"zeit": iso(self.uhr()), "art": art, "ergebnis": ergebnis}])[-LETZTE_MAX:]

    def probleme(self) -> int:
        """Probleme seit dem Start: nicht gerufen, Ausnahmen des Kerns, Speicher nicht gelesen (seit Stufe 2d ohne blockiert)."""
        return self.nicht_gerufen + self.ausnahmen + (1 if self.speicher_fehler else 0)

    def anzeige(self) -> dict:
        """Zaehler, Zeiten, Herkunft und die Werte des Kerns, fuer Pruefungen und Proben (bis Stufe 2c am Sensor des Schattens, nicht im
        Recorder)."""
        z = self.z
        return {"bereit": self.bereit, "seit": self.seit, "merker_von": self.merker_von, "anfang": self.anfang,
                "gestartet": iso(self.gestartet_ts), "aufrufe": dict(self.aufrufe), "nicht_gerufen": self.nicht_gerufen,
                "box_abgelehnt": self.box_abgelehnt,
                "ausnahmen": self.ausnahmen, "gebunden": sorted(self.gebunden), "weiche_fehler": self.weiche_fehler,
                "speicher_fehler": self.speicher_fehler,
                "fehler": self.fehler, "gewaehlt": self.gewaehlt, "rueckfall_ziel": self.rueckfall_ziel,
                "offen": {teil: len(s) for teil, s in self._schlangen.items()},
                "werte": None if z is None else {
                    "lademodus": z.lademodus, "ladefrage": z.ladefrage, "vk_merker": z.vk_merker, "leistung_vorher": z.leistung_vorher,
                    "takt": z.takt, "vorklima_wartet": z.vk_lauf is not None, "vorklima_schlange": len(z.vk_schlange),
                    "termine": len(z.termine)},
                "letzte": list(self.letzte)}
