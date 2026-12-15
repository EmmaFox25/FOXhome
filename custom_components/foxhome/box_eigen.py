"""FOXhome, Baustein 3b uebernommen: FOXhome stellt die Box selbst (Teil 5 der Uebernahme von FOXcar, 04.12.2026).

Plan docs/uebernahme_foxcar_3_4_vorbereitung_2026-12-03.md, Teil 5 (Zug B), entschieden am 04.12. (Punkt 4: ocpp direkt ab Zug B, nur
mit "stellt nicht" an; Punkt 6: der Waechter ist eine HA-Automation, nur Push, ohne Rueckgabe von selbst; FOXhome liefert den
Herzschlag). Der Kern ist derselbe wie im Schatten (`kern/box.py`, unveraendert); hier ruft er wirklich, ueber die Dienststelle
(`uebernahme.Ausfuehrer`, Teil "3b").

Die Verriegelung: offen, sobald die Box angemeldet ist (mit dem Schalter "Box stellen uebernehmen"; sonst gibt es dieses Modul nicht),
zu nur nach dem Entladen. Seit Stufe 2d der Gliederung (09.12.2026, Schritt 3) ohne Zug A und ohne FOXcores Schalter
switch.foxwallbox_stellt_nicht; bis dahin war sie nur mit beiden offen (seit S2 vom 06.12. auch, wenn FOXcores Eintrag geloescht oder
deaktiviert war), ein Lauscher auf "stellt nicht" und der Takt schlossen sie im Lauf, und beim Oeffnen nahm FOXhome FOXcores Stand aus
dem Schatten. Der Riegel steht in der Dienststelle, unmittelbar vor jedem Aufruf; nach dem Entladen laeuft kein Schritt mehr. Bis
Schritt 5 stand davor ein erster Riegel vor jedem Schritt des Kerns (zu: kein Schritt, eine Bedienung wurde als "verriegelt" belegt
und nichts ging hinaus). FOXhome bedient FOXcores Schalter nie.

Der Anfang: Beim Anmelden (HA-Start, Neuladen) beginnt der Kern neu wie FOXcores Modulinstanz (nur lesen, bis ein Mensch stellt; erste
Lesung sofort) mit Sollwert und Not-Aus-Riegel aus dem eigenen Speicher (.storage/foxhome.box) und, seit 09.12.2026, dem letzten Befehl
Start/Pause aus dem Stellbuch (fuer die erste Lesung bei SuspendedEV, `kern/box.py`). Bis Stufe 2d rechnete der Box-Schatten FOXcores
Stand mit, bis die Verriegelung aufging; dann nahm FOXhome diesen Stand ("uebernommen", die Pausewache, die FOXcore beim Umschalten
absagte, lief weiter) oder, ging sie ohne FOXcores Stellen wieder auf, den eigenen mit Lesesperre ("wieder").

Die Ereignisse wie bei FOXcore: der 30-s-Takt (dazu je eine Auffrischung nach einer Bedienung), der Lauscher an Steckerstatus und
Transaktion, die Pausewache, die Bedienung an den sechs Entitaeten (Start/Pause, Ladeleistung, Beenden, Not-Aus, Phasenwahl; alle als
"hand", auch Automationen und FOXcar, eins zu eins) und im Prozess von 3a. Nach jeder Auffrischung liest FOXhome die Phase selbst an
der Box (S3, unten). Sie laufen nacheinander durch eine Schlange; jeder Aufruf
wird ausgefuehrt und der Schritt mit dem wahren Ausgang neu gerechnet (wie `kern.box.durchrechnen`), so stehen in den Belegen die
wahren Ergebnisse. Nach dem Entladen laeuft kein Schritt mehr (bis Stufe 2d, Schritt 5 rechnete der eigene Stand bei zu wie FOXcore
bei "stellt nicht", im Box-Schatten, den es seit Schritt 8 nicht mehr gibt).

Die Phase (S3 des Plans zum Abschalten von FOXcore, 06.12.2026): Gegen die zuletzt angeforderte Lage rechnet der Kern, ob ein
Stellbefehl die Phase mitschickt (`kern/box.py`, phase_angefordert); FOXcore las sie bei jeder Auffrischung an der Box (GET auf das
Phasenrelais, der Wert "value"). Ohne sie schickte jeder Handwert eine Phase mit, und die Automatik schaltete nie auf dreiphasig. FOXhome
liest sie nach jeder Auffrischung selbst (`elli.phase_lesen`), ohne die Schlange aufzuhalten: eine Lesung zur Zeit; kommt waehrenddessen
eine Auffrischung, liest es danach noch einmal (die laufende Lesung koennte vor einem Wechsel gefragt haben). Das Ergebnis kommt durch
die Schlange in den eigenen Stand (kein Schritt ueberschreibt es) und gilt ab dann auch im Takt. Vor der ersten Lesung ist sie leer (der
Stand beginnt ohne Phase); eine gescheiterte Lesung heisst leer, wie bei FOXcore. Gelesen wird auch bei zu, nicht ohne eigenen Stand.
Ohne eingetragenen Box-Zugang (keine Schnittstelle, FOXhome kann die Phase dann auch nicht stellen) bleibt sie leer. Bis Stufe 2d der
Gliederung (Schritt 4, 09.12.2026) las FOXhome sie dann an FOXcores Phasenwahl und verglich jede eigene Lesung mit ihr (Abweichungen im
Attribut phase_box).

Der Spiegel (Entscheidung 5) ist seit Stufe 2d, Schritt 4 weg: bis dahin schrieb FOXhome seinen Sollwert in FOXcores
number.foxwallbox_ladeleistung und seinen Not-Aus-Riegel ueber foxcore.wallbox_notaus. Die Rueckgabe ist seit Schritt 5 weg: bis dahin
glich FOXhome beim Ausschalten von "Box stellen uebernehmen" oder Zug A zuerst den Not-Aus der Box ab (Riegel gesetzt: gestoppt und
nicht verfuegbar; aufgehoben: verfuegbar). Jetzt bleibt die Box beim Entladen, wie sie ist; der Not-Aus-Riegel bleibt im eigenen
Speicher und gilt beim naechsten Anmelden wieder.

Die Wache: Ruft ein anderer Absender als FOXhome ohne Mensch und ohne Automation dahinter (bis S8: FOXcore, heute etwa eine andere
Integration; eine Automation auf eine Uhrzeit zaehlt mit, HA gibt ihr keinen parent_id) bei offener Verriegelung die Box oder die
Anzeige der Freigabe (_dienst_gesehen; bis Stufe 2d, Schritt 8 erkannte der Box-Schatten solche Aufrufe), meldet FOXhome das dem
Betreiber ans Handy, die erste sofort, dann hoechstens einmal je Stunde. Bis Stufe 3f stand hier "ein Mensch oder eine Automation";
gefiltert wurde immer wie heute.

Der Herzschlag: sensor.foxcar_box schreibt seinen Zustand jede volle Minute neu, auch unveraendert und auch nicht verfuegbar. HA setzt
dabei last_reported (in Vorlagen lesbar: states.sensor.foxcar_box.last_reported), ohne Zeile im Recorder (Regel H18); ein
Zeitstempel als Attribut waere je Minute eine Zeile.

Fuer die Quellenweiche ist 3b Erzeuger (`Erzeuger3b`): Status, Wunsch und Sollwert der Box fuer die Leser 1, 2 und 3a, als Text wie
HA sie an einer Entitaet zeigt: die eigenen Werte, sobald die Box angemeldet ist; vorher haelt sie den letzten Wert (ohne: keinen). Bis
Stufe 2d, Schritt 4 lieferte sie FOXcores Werte, solange FOXcore stellte.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_state_change_event,
    async_track_time_interval,
    async_track_utc_time_change,
)
from homeassistant.helpers.storage import Store

from . import bestand, teile
from .kern import box as B
from .kern import einrichtung as E
from .kern.ladestand import Wert
from .quellenweiche import ha_text
from .schatten import iso
from . import schatten_box as SB
from .schatten_box import PHASEN
from .schatten_box import quellen as box_quellen
from .stellbuch import MAX_ZEILEN as STELLBUCH_ZEILEN
from .uebernahme import TEIL_BOX

_LOGGER = logging.getLogger(__name__)

SPEICHER = "foxhome.box"
SPEICHER_VERSION = 1
TAKT_S = 30.0  # wie FOXcores Takt (async_update)
WACHE_S = 3600.0  # die Wache meldet hoechstens einmal je Stunde
WARTEN_S = 4 * B.AUFRUF_FRIST_S + 10.0  # so lange wartet eine Bedienung hoechstens auf ihren Schritt
# Die sechs Entitaeten (feste Namen, daraus die Kennungen)
BOX = "sensor.foxcar_box"
LADEN = "switch.foxcar_laden"
LEISTUNG = "number.foxcar_ladeleistung"
BEENDEN = "button.foxcar_ladung_beenden"
NOT_AUS = "switch.foxcar_not_aus"
PHASENWAHL = "select.foxcar_phasenwahl"


def namen(st: SB.Stellen) -> B.Namen:
    """Die Namen des Kerns der Box an den Stellen st (Stufe 4c, dritter Teil: aus dem Haushalt der Einrichtung)."""
    return B.Namen(laden_schalter=st.quellen["laden_schalter"], verfuegbar_schalter=st.quellen["verfuegbar_schalter"],
                   freigabe=st.quellen["freigabe"], geraet=st.geraet, praefix="sensor." + st.geraet, wunsch_schalter=LADEN, wer="FOXhome",
                   einheit_vorgabe="Power")


NAMEN = namen(SB.BESTAND) if SB.BESTAND else None  # der Bestand der Anlage, fuer Tests und Werkzeuge (ohne anlage.py None)
PHASE_TEXT = {wert: text for text, wert in PHASEN.items()}
ANZEIGE = ("wort", "laden", "sollwert", "notaus", "phase", "beenden")
VERRIEGELT = "verriegelt"  # Ergebnis eines Belegs, wenn die Verriegelung zu war: nichts ging hinaus
# bis Stufe 2d, Schritt 5 auch RUECKGABE ("rueckgabe", die Quelle der Belege beim Abgleich des Not-Aus vor dem Ausschalten) und
# RUECKGABE_FRIST_S (so lange wartete die Rueckgabe hoechstens, wie WARTEN_S)
PHASE_GELESEN = "phase_gelesen"  # S3: die Phase, die FOXhome an der Box gelesen hat (kein Ereignis des Kerns, nur der eigene Stand)
# bis Stufe 2d auch "schliessungen" und "uebernommen" (die Verriegelung ging im Lauf zu und auf), bis Schritt 4 "spiegel_sollwert" und
# "spiegel_notaus"
ZAEHLER = ("verriegelt", "oeffnungen", "wache", "fehler")


def ladestation_da(hass: HomeAssistant, haushalt: Optional[E.Haushalt] = None) -> bool:
    """Stufe 2d der Gliederung (09.12.2026): Die Box gibt es nur, wenn es die Ladestation in HA gibt, also den Ladeschalter der
    ocpp-Integration (QUELLEN["laden_schalter"]) in HAs Entitaetsregister, nicht deaktiviert. Das Register ist beim Laden der Integrationen
    schon geladen, auch wenn ocpp selbst noch nicht laeuft. Ist es nicht lesbar, gilt die Ladestation als da (wie vor 2d: lieber eine Box,
    deren Entitaeten nicht verfuegbar sind, als eine fehlende Bedienung beim Betreiber)."""
    h = bestand.oder(haushalt)  # Stufe 4c, dritter Teil: ohne das Teil Wallbox keine Box
    if h.eins(E.WALLBOX) is None:
        return False
    try:
        eintrag = er.async_get(hass).async_get(SB.stellen(h).quellen["laden_schalter"])
    except Exception:  # noqa: BLE001 - im Zweifel da
        _LOGGER.warning("FOXhome Box: HAs Entitaetsregister nicht lesbar, die Ladestation gilt als da")
        return True
    return eintrag is not None and getattr(eintrag, "disabled_by", None) is None


def _zahl(wert: Any) -> Optional[float]:
    if isinstance(wert, bool):
        return None
    try:
        return float(wert)
    except (TypeError, ValueError):
        return None


class EigeneBox:
    """Stellt die Box mit dem Kern, nur bei offener Verriegelung; haelt die Anzeige der sechs Entitaeten."""

    def __init__(self, hass: HomeAssistant, ausfuehrer, uhr: Optional[Callable[[], float]] = None) -> None:
        self.hass = hass
        self.ausfuehrer = ausfuehrer
        # Stufe 4c, dritter Teil: was sie liest, aus dem Haushalt der Einrichtung (bestand.von: der ihres Ausfuehrers)
        self.stellen = SB.stellen(bestand.von(ausfuehrer))
        self.namen = namen(self.stellen)
        self.uhr: Callable[[], float] = uhr if uhr is not None else time.time
        self.z: Optional[B.Zustand] = None
        self.offen = False
        self.grund: Optional[str] = "nicht angemeldet"
        self.bereit = False
        self.entladen = False
        self.anfang: Optional[str] = None  # neu, uebernommen, wieder (wie der Kern beim letzten Oeffnen begann)
        self.offen_seit: Optional[float] = None
        self.kennung = "fh" + secrets.token_hex(3)  # Vorgaenge heissen <kennung>-v<n>, je Start neu wie bei FOXcore
        self.anzeige: Dict[str, Any] = dict.fromkeys(ANZEIGE)
        self.zuhoerer: List[Callable[[], None]] = []  # die sechs Entitaeten (nach jedem Schritt und bei jedem Wechsel der Verriegelung)
        self.herz: List[Callable[[], None]] = []  # der Herzschlag (jede volle Minute)
        self.herz_ts: Optional[float] = None
        self.zaehler: Dict[str, int] = {k: 0 for k in ZAEHLER}
        self.wache_letzte: Optional[float] = None
        self.wache_zuletzt: Optional[dict] = None
        self.fehler: Optional[str] = None
        self.letzter_riegel: Optional[dict] = None
        self.gespeichert: Dict[str, Any] = {}
        self.speicher_fehler: Optional[str] = None
        self.vorher: Optional[Tuple[int, bool]] = None  # letzter Befehl Start/Pause laut Stellbuch beim Laden (kern/box.py, letzter_wunsch)
        self.erzeuger = Erzeuger3b(self)
        self._speicher = Store(hass, SPEICHER_VERSION, SPEICHER)
        self._gespeichert_stand: Optional[tuple] = None
        self._schlange: List[tuple] = []
        self._laeuft = False
        self._wecker_ab: Optional[Callable[[], None]] = None
        self._wecker_ts: Optional[float] = None
        self._hand = False  # der laufende Schritt ist die Bedienung eines Menschen (context.user_id)
        self._verriegelt_im_schritt: Optional[str] = None
        self._phase_verriegelt = False
        # S3 (Kopf der Datei): die Phase liest FOXhome selbst an der Box
        self.phase_box: Optional[str] = None  # zuletzt gelesen (value); None: die Lesung scheiterte
        self.phase_liest = False  # eine Lesung laeuft
        self.phase_lesung: Dict[str, Any] = {"wert": None, "relais": None, "modus": None, "fehler": None, "fehler_seit": None,
                                             "ausfaelle": 0}
        self._phase_nochmal = False

    # ------------------------------------------------------------------------------------------------------------------
    # Speicher, Anmelden, Abschluss
    async def vorbereiten(self) -> None:
        """Laedt den eigenen Speicher und liest im Stellbuch den letzten Befehl Start/Pause (vor dem Anmelden; die Dienststelle traegt das
        Stellbuch vorher ein)."""
        try:
            daten = await self._speicher.async_load()
        except Exception as err:  # noqa: BLE001 - ohne Speicher gelten die Vorgaben (seit Stufe 2d, Schritt 4; bis dahin FOXcores)
            self.speicher_fehler = f"{type(err).__name__}: {err}"
            daten = None
        self.gespeichert = dict(daten) if isinstance(daten, dict) else {}
        stellbuch = getattr(self.ausfuehrer, "stellbuch", None)
        if stellbuch is not None:
            try:
                zeilen = await self.hass.async_add_executor_job(stellbuch.letzte, STELLBUCH_ZEILEN)
            except Exception as err:  # noqa: BLE001 - ohne Stellbuch gilt bei der ersten Lesung FOXcores Regel
                _LOGGER.warning("FOXhome Box: Stellbuch beim Start nicht lesbar: %s", type(err).__name__)
                zeilen = []
            self.vorher = B.letzter_wunsch(zeilen)

    def _stand(self) -> Optional[tuple]:
        z = self.z
        if z is None:
            return None
        return (z.laden, z.sollwert_w, z.notaus, z.notaus_seit, z.nachzug_tx, z.tx_gelesen, z.nachzug_gemeldet, z.phase_wunsch,
                z.phase_angefordert)

    def _speichern(self) -> None:
        """Wunsch, Sollwert, Not-Aus-Riegel, Nachzug und Phase, nur bei einer Aenderung (verzoegert; das Entladen speichert sofort)."""
        stand = self._stand()
        if stand is None or stand == self._gespeichert_stand:
            return
        self._gespeichert_stand = stand
        z = self.z
        self.gespeichert = {"laden": z.laden, "sollwert_w": z.sollwert_w, "notaus": z.notaus, "notaus_seit": z.notaus_seit,
                            "nachzug_tx": z.nachzug_tx, "tx_gelesen": z.tx_gelesen, "nachzug_gemeldet": z.nachzug_gemeldet,
                            "phase_wunsch": z.phase_wunsch, "phase_angefordert": z.phase_angefordert, "gespeichert": iso(self.uhr())}
        daten = dict(self.gespeichert)
        self._speicher.async_delay_save(lambda: daten, 5)

    async def abschluss(self) -> None:
        """Beim Entladen: nichts mehr stellen, den Speicher sofort schreiben, Wartende freigeben."""
        self.entladen = True
        self._wecker_aus()
        for eintrag in self._schlange:
            fertig = eintrag[-1]
            if fertig is not None and not fertig.done():
                fertig.set_result(None)
        self._schlange = []
        if self.gespeichert:
            try:
                await self._speicher.async_save(dict(self.gespeichert))
            except Exception as err:  # noqa: BLE001
                self.speicher_fehler = f"{type(err).__name__}: {err}"

    def anmelden(self) -> List[Callable[[], None]]:
        """Hoert auf Steckerstatus und Transaktion, den Takt, die volle Minute und (die Wache) die Dienstaufrufe; oeffnet die Verriegelung
        sofort (seit Stufe 2d ohne Lauscher auf "stellt nicht", seit Schritt 4 ohne FOXcores Phasenwahl und ohne den Box-Schatten fuer
        Erzeuger3b, seit Schritt 8 hoert die Wache selbst, bis dahin gab der Box-Schatten ihr die Aufrufe)."""
        ab = [
            async_track_state_change_event(self.hass, [self.stellen.quellen["status"], self.stellen.quellen["transaktion"]], self._quelle),
            async_track_time_interval(self.hass, self._takt, timedelta(seconds=TAKT_S)),
            async_track_utc_time_change(self.hass, self._minute, second=0),
            self.hass.bus.async_listen("call_service", self._dienst_gesehen),
            self._wecker_aus,
        ]
        self.bereit = True
        self._riegel()
        return ab

    # ------------------------------------------------------------------------------------------------------------------
    # Die Verriegelung
    def _zustand(self, eid: str) -> Optional[str]:
        z = self.hass.states.get(eid)
        return None if z is None else str(z.state)

    def verriegelung(self) -> Optional[str]:
        """None, wenn die Box offen ist; sonst der Grund. Die Dienststelle fragt sie unmittelbar vor jedem Aufruf (der zweite Riegel, seit
        Stufe 2d, Schritt 5 der einzige). Seit Stufe 2d der Gliederung (09.12.2026, Schritt 3) zu nur nach dem Entladen (Kopf der Datei)."""
        if self.entladen:
            return "FOXhome entladen"
        return None

    def _riegel(self) -> None:
        """Beim Anmelden: offen, solange FOXhome nicht entladen ist, mit einem neuen eigenen Stand."""
        grund = self.verriegelung()
        jetzt = self.uhr()
        self.offen, self.grund = grund is None, grund
        self.letzter_riegel = {"zeit": iso(jetzt), "offen": self.offen, "grund": grund}
        if self.offen:
            self._oeffnen(jetzt)
        self._anzeigen()

    def _oeffnen(self, jetzt: float) -> None:
        """Eine neue Modulinstanz wie bei FOXcore: Einstellungen aus dem eigenen Speicher, nur lesen, bis ein Mensch stellt."""
        self.zaehler["oeffnungen"] += 1
        self.offen_seit = jetzt
        self.z = self._neu(jetzt)
        self.anfang = "neu"
        self._einreihen(B.Ereignis("takt"), mit_phase=True)  # FOXcores erste Auffrischung beim Einrichten
        self._wecker()
        self._speichern()

    def _neu(self, jetzt: float) -> B.Zustand:
        """Ohne eigenen Speicher FOXcores Vorgaben (4200 W, kein Not-Aus-Riegel); bis Stufe 2d, Schritt 4 zuerst FOXcores Schieber und
        Not-Aus-Schalter."""
        g = self.gespeichert
        soll = _zahl(g.get("sollwert_w"))
        if soll is None:
            soll = B.Zustand.sollwert_w  # die Vorgabe des Kerns
        notaus = g.get("notaus") if isinstance(g.get("notaus"), bool) else False
        seit = float(_zahl(g.get("notaus_seit")) or 0.0) if notaus else 0.0
        z0 = B.Zustand(sollwert_w=soll, notaus=notaus, notaus_seit=seit, vorher=self.vorher)
        return B.schritt(z0, self._quellen(jetzt), B.Ereignis("start", wert=self.kennung)).zustand

    # ------------------------------------------------------------------------------------------------------------------
    # Ereignisse
    @callback
    def _quelle(self, event) -> None:
        if self.z is None or self.entladen:
            return
        d = event.data or {}
        alt, neu = d.get("old_state"), d.get("new_state")
        if alt is not None and neu is not None and alt.state == neu.state:
            return  # nur Attribute
        rolle = "status" if d.get("entity_id") == self.stellen.quellen["status"] else "transaktion"
        self._einreihen(B.Ereignis("wechsel", rolle=rolle, alt=None if alt is None else str(alt.state),
                                   neu=None if neu is None else str(neu.state)))

    @callback
    def _takt(self, _jetzt=None) -> None:
        if self.z is not None and not self.entladen:
            self._einreihen(B.Ereignis("takt"), mit_phase=True)

    @callback
    def _termin(self, _jetzt=None) -> None:
        self._wecker_ab = None
        self._wecker_ts = None
        if self.z is not None and not self.entladen:
            self._einreihen(B.Ereignis("zeit"))

    @callback
    def _minute(self, jetzt=None) -> None:
        self.herz_ts = self.uhr()
        for schlagen in list(self.herz):
            schlagen()

    def bedienen(self, art: str, wert: Any = None, von: str = B.HAND, mensch: bool = False, fertig: Any = None) -> bool:
        """Eine Bedienung (laden, leistung, beenden, notaus, phase) mit Auffrischung danach, wie FOXcore. Gibt zurueck, ob sie in die
        Schlange kam (ohne eigenen Stand nicht)."""
        if self.z is None or self.entladen:
            if fertig is not None and not fertig.done():
                fertig.set_result(None)
            return False
        self._einreihen(B.Ereignis(art, wert=wert, von=von), hand=mensch)
        self._einreihen(B.Ereignis("takt"), mit_phase=True, fertig=fertig)
        return True

    async def bedienen_warten(self, art: str, wert: Any = None, von: str = B.HAND, mensch: bool = False) -> bool:
        """Wie `bedienen`, wartet aber, bis Schritt und Auffrischung durch sind (wie FOXcores Bedienung; hoechstens WARTEN_S). Gibt zurueck,
        ob sie in die Schlange kam (seit Stufe 2d, Schritt 4: 3a lehnt sonst sichtbar ab)."""
        fertig = asyncio.get_running_loop().create_future()
        if not self.bedienen(art, wert, von, mensch, fertig):
            return False
        try:
            await asyncio.wait_for(asyncio.shield(fertig), WARTEN_S)
        except asyncio.TimeoutError:
            _LOGGER.warning("FOXhome Box: Bedienung %s nach %.0f s noch nicht durch", art, WARTEN_S)
        return True

    @callback
    def _dienst_gesehen(self, event) -> None:
        """Ein Dienstaufruf an die Box (ocpp) oder die Anzeige ohne Mensch, ohne Automation dahinter und nicht von FOXhome selbst (der
        Kontext eines eigenen Aufrufs, Dienststelle): fuer die Wache. Bis Stufe 2d, Schritt 8 sah der Box-Schatten diese Aufrufe und gab
        sie weiter, genauso gefiltert."""
        d = event.data or {}
        dom, dienst = str(d.get("domain") or ""), str(d.get("service") or "")
        daten = d.get("service_data") or {}
        eid = daten.get("entity_id") if isinstance(daten, dict) else None
        if isinstance(eid, (list, tuple)):
            eid = eid[0] if eid else None
        if dom != "ocpp" and eid not in self.stellen.box_ziele:
            return
        kontext = getattr(event, "context", None)
        if getattr(kontext, "user_id", None) is not None or getattr(kontext, "parent_id", None) is not None:
            return
        ist_eigen = getattr(self.ausfuehrer, "ist_eigen", None)
        if ist_eigen is not None and ist_eigen(getattr(kontext, "id", None)):
            return
        zeit = getattr(event, "time_fired", None)
        self.fremder_aufruf(dom, dienst, eid, zeit.timestamp() if isinstance(zeit, datetime) else self.uhr())

    def fremder_aufruf(self, domain: str, dienst: str, ziel: Optional[str], jetzt: float) -> None:
        """Die Wache: ein anderer Absender (bis S8: FOXcore) hat die Box oder die Anzeige gerufen. Bei offener Verriegelung eine Meldung
        ans Handy (die erste sofort, dann hoechstens einmal je Stunde)."""
        if not self.offen:
            return
        self.zaehler["wache"] += 1
        self.wache_zuletzt = {"zeit": iso(jetzt), "dienst": f"{domain}.{dienst}", "ziel": ziel}
        self._anzeigen()  # sensor.foxcar_box zeigt die Zahl der Wache
        if self.wache_letzte is not None and jetzt - self.wache_letzte < WACHE_S:
            return
        self.wache_letzte = jetzt
        self.ausfuehrer.melden({"title": "FOXhome: Box doppelt gesteuert",
                                "message": f"Ein anderer Absender hat {domain}.{dienst} an die Box geschickt, obwohl FOXhome stellt "
                                           f"({self.zaehler['wache']}x seit dem Start). Bitte pruefen, ob noch ein anderes System die Box stellt."},
                               TEIL_BOX)

    # ------------------------------------------------------------------------------------------------------------------
    # S3: die Phase an der Box lesen (Kopf der Datei)
    def liest_selbst(self) -> bool:
        """Liest FOXhome die Phase selbst an der Box (Box-Zugang eingetragen)? Sonst gibt es keine (bis Stufe 2d, Schritt 4: FOXcores
        Phasenwahl)."""
        return getattr(self.ausfuehrer, "elli", None) is not None

    def _phase_anstossen(self) -> None:
        """Nach einer Auffrischung: die Phase lesen, ohne die Schlange aufzuhalten. Laeuft schon eine Lesung, liest FOXhome danach noch
        einmal (sie koennte vor einem Phasenwechsel gefragt haben)."""
        if self.entladen or self.z is None or not self.liest_selbst():
            return
        if self.phase_liest:
            self._phase_nochmal = True
            return
        self.phase_liest = True
        try:
            self.hass.async_create_background_task(self._phase_lesen(), "foxhome_box_phase")
        except Exception as err:  # noqa: BLE001 - die Lesung darf die Schlange nicht reissen
            self.phase_liest = False
            _LOGGER.warning("FOXhome Box: Phase nicht gelesen (%s)", type(err).__name__)

    async def _phase_lesen(self) -> None:
        """Eine Lesung (elli.phase_lesen wirft nie), das Ergebnis durch die Schlange; kam waehrenddessen eine Auffrischung, noch eine."""
        try:
            while not self.entladen:
                self._phase_nochmal = False
                elli = getattr(self.ausfuehrer, "elli", None)
                if elli is None:
                    return
                stand, fehler = None, None
                try:
                    stand = await elli.phase_lesen()
                except Exception as err:  # noqa: BLE001 - die Schnittstelle der Box darf Home Assistant nicht stoeren
                    fehler = type(err).__name__
                else:
                    if stand is None:
                        fehler = str(getattr(elli, "letzter_fehler", None) or "unbekannt")
                if self.entladen:
                    return
                self._phase_ergebnis(stand, fehler)
                if not self._phase_nochmal:
                    return
        finally:
            self.phase_liest = False

    def _phase_ergebnis(self, stand: Optional[dict], fehler: Optional[str]) -> None:
        """Eine Lesung merken (nur der Wert "value" zaehlt, wie bei FOXcore; ein unbekannter Wert gilt als nicht gelesen) und durch die
        Schlange in den eigenen Stand geben (bis Stufe 2d, Schritt 4 auch mit FOXcores Phasenwahl verglichen)."""
        jetzt = self.uhr()
        wert = None
        if stand is not None:
            wert = stand.get("value")
            if wert not in PHASE_TEXT:
                fehler, wert = "unbekannter Phasenwert", None
        lesung = self.phase_lesung
        if fehler is not None and lesung["fehler"] is None:
            lesung.update(ausfaelle=lesung["ausfaelle"] + 1, fehler_seit=jetzt)
            _LOGGER.warning("FOXhome Box: Phase der Box nicht gelesen (%s); bis zur naechsten Lesung ohne Phase", fehler)
        elif fehler is None and lesung["fehler"] is not None:
            lesung["fehler_seit"] = None
            _LOGGER.info("FOXhome Box: Phase der Box wieder gelesen (%s)", wert)
        lesung.update(wert=wert, fehler=fehler, relais=None if stand is None else stand.get("currentState"),
                      modus=None if stand is None else stand.get("mode"))
        self.phase_box = wert
        if self.z is not None:
            self._einreihen(B.Ereignis(PHASE_GELESEN, wert=wert))

    def _phase_anzeige(self) -> Dict[str, Any]:
        """Das Attribut phase_box (sensor.foxcar_box, nicht im Recorder): nur Werte, die sich bei einer neuen Lage oder einem Ausfall
        aendern, keine Zeit je Lesung (sonst je Herzschlag eine Zeile, Regel H18). Nie Adresse, Anmeldung oder Token. Ohne Box-Zugang ist
        die Quelle leer (bis Stufe 2d, Schritt 4: "foxcore", dazu der Vergleich mit FOXcores Phasenwahl)."""
        lesung = self.phase_lesung
        return {"quelle": "box" if self.liest_selbst() else None, "wert": lesung["wert"], "relais": lesung["relais"],
                "modus": lesung["modus"], "fehler": lesung["fehler"],
                "fehler_seit": iso(lesung["fehler_seit"]), "ausfaelle": lesung["ausfaelle"],
                "abgelaufen": getattr(getattr(self.ausfuehrer, "elli", None), "abgelaufen", None)}

    # ------------------------------------------------------------------------------------------------------------------
    # Die Schlange und der Schritt
    def _einreihen(self, e: B.Ereignis, mit_phase: bool = False, hand: bool = False, fertig: Any = None) -> None:
        self._schlange.append((e, mit_phase, hand, fertig))  # bis Stufe 2d, Schritt 5 auch "Bedienung" (fuer den ersten Riegel)
        if not self._laeuft:
            self._laeuft = True
            self.hass.async_create_task(self._arbeiten(), "foxhome_box_stellen")

    async def _arbeiten(self) -> None:
        try:
            while self._schlange:
                e, mit_phase, hand, fertig = self._schlange.pop(0)
                try:
                    if not self.entladen:
                        await self._schritt(e, mit_phase, hand)
                except Exception as err:  # noqa: BLE001 - ein Fehler im Schritt darf Home Assistant nicht stoeren
                    self.fehler = f"{type(err).__name__}: {err}"
                    self.zaehler["fehler"] += 1
                    _LOGGER.warning("FOXhome Box: %s bei %s", self.fehler, e.art)
                    self._anzeigen()
                finally:
                    if fertig is not None and not fertig.done():
                        fertig.set_result(None)
                    if mit_phase:
                        self._phase_anstossen()  # S3: nach der Auffrischung die Phase an der Box lesen
        finally:
            self._laeuft = False

    def _quellen(self, jetzt: float, mit_phase: bool = False, e: Optional[B.Ereignis] = None) -> B.Quellen:
        q = box_quellen(self.hass, jetzt, self.namen, self.stellen)
        if mit_phase:
            # S3: die Phase, die FOXhome zuletzt selbst an der Box las; vorher und ohne Box-Zugang keine (bis Stufe 2d, Schritt 4 ohne
            # Zugang FOXcores Phasenwahl, vor der ersten Lesung die Phase des Stands)
            q = replace(q, phase_soll=self.phase_box)
        if e is not None and e.art == "wechsel" and e.rolle in ("status", "transaktion"):
            q = replace(q, **{e.rolle: e.neu})  # der Stand beim Ereignis, auch wenn der Schritt warten musste
        return q

    async def _schritt(self, e: B.Ereignis, mit_phase: bool, hand: bool) -> None:
        if self.z is None:
            return
        if e.art == PHASE_GELESEN:
            if e.wert != self.z.phase_angefordert:
                self.z = replace(self.z, phase_angefordert=e.wert)
                self._nachher()
            else:
                self._anzeigen()  # gleiche Phase, aber vielleicht ein Ausfall oder sein Ende: phase_box am Sensor
            return
        q = self._quellen(self.uhr(), mit_phase, e)
        # seit Stufe 2d, Schritt 5 ohne ersten Riegel: zu ist die Box nur nach dem Entladen, und dann laeuft kein Schritt mehr (_arbeiten);
        # bis dahin belegte er eine Bedienung bei zu als "verriegelt" und rechnete sonst wie FOXcore bei "stellt nicht"
        self._verriegelt_im_schritt = None
        self._phase_verriegelt = False
        erg = await self._durchrechnen(q, e)
        self.z = erg.zustand
        self.fehler = None
        self._hand = hand
        try:
            belege = [self._beleg(b) for b in erg.belege]
            if belege:
                await self.ausfuehrer.beleg(belege)
        finally:
            self._nachher()
            self._hand = False

    async def _durchrechnen(self, q: B.Quellen, e: B.Ereignis) -> B.Ergebnis:
        """Wie kern.box.durchrechnen, mit wartenden Aufrufen: jeder Aufruf wird ausgefuehrt, dann rechnet der Kern mit allen bekannten
        Ausgaengen neu; die Aufrufe haengen nie vom Ausgang eines frueheren ab (geprueft)."""
        z0 = self.z
        ausgaenge: List[str] = []
        gemacht: List[B.Aufruf] = []
        while True:
            erg = B.schritt(z0, q, replace(e, ausgaenge=tuple(ausgaenge)))
            if erg.aufrufe[:len(gemacht)] != tuple(gemacht):
                raise RuntimeError("Aufrufe haengen vom Ausgang ab: %s" % [a.daten for a in erg.aufrufe])
            if len(erg.aufrufe) == len(gemacht):
                return erg
            aufruf = erg.aufrufe[len(gemacht)]
            gemacht.append(aufruf)
            ausgaenge.append(await self._ausfuehren(aufruf, q))

    async def _ausfuehren(self, aufruf: B.Aufruf, q: B.Quellen) -> str:
        """Ein Aufruf ueber die Dienststelle; zurueck der Ausgang fuer den Kern (ok, nein, zeitablauf, fehler:...)."""
        if aufruf.domain == "rest":
            ausgang = await self.ausfuehrer.phase_setzen(str(aufruf.inhalt.get("wert")), TEIL_BOX)
            if ausgang in (B.OK, B.NEIN) or ausgang.startswith(B.FEHLER):
                return ausgang
            if ausgang.startswith(VERRIEGELT):
                self._phase_verriegelt = True
                self._verriegelt_im_schritt = ausgang
            return B.FEHLER + ausgang
        ausgang = await self.ausfuehrer.ausfuehren(aufruf.domain, aufruf.dienst, aufruf.inhalt, TEIL_BOX)
        if ausgang in (B.OK, B.ZEITABLAUF) or ausgang.startswith(B.FEHLER):
            return ausgang
        if ausgang.startswith("ausgelassen") and aufruf.ziel in ("laden_schalter", "verfuegbar_schalter", "freigabe"):
            gesehen = getattr(q, aufruf.ziel)
            if gesehen is None or str(gesehen) == "unavailable":
                return B.OK  # wie HA: ein nicht verfuegbares Ziel laesst HA still aus, ohne Fehler (der Kern belegt den Zweifel)
        if ausgang.startswith(VERRIEGELT):
            self._verriegelt_im_schritt = ausgang
        return B.FEHLER + ausgang

    def _beleg(self, b: B.Beleg) -> Dict[str, Any]:
        """Ein Beleg des Kerns als Ereignis; was an der Verriegelung haengen blieb, heisst "verriegelt"."""
        d = b.als_ereignis()
        zu = self._verriegelt_im_schritt
        if zu and d.get("ergebnis") == B.FEHLGESCHLAGEN and (zu in str(d.get("grund") or "") or (d.get("weg") == B.REST
                                                                                                  and self._phase_verriegelt)):
            d["ergebnis"] = VERRIEGELT
            d["grund"] = f"{zu} - nichts gesendet"
            self.zaehler["verriegelt"] += 1
        return d

    def _nachher(self) -> None:
        if not self.offen and self.z is not None and self.z.pausewache_bis is not None:
            self.z = replace(self.z, pausewache_bis=None)
        self._wecker()
        self._anzeigen()
        self._speichern()

    def _wecker_aus(self) -> None:
        if self._wecker_ab is not None:
            self._wecker_ab()
        self._wecker_ab = None
        self._wecker_ts = None

    def _wecker(self) -> None:
        termin = B.naechster_termin(self.z) if self.z is not None and self.offen and not self.entladen else None
        if termin == self._wecker_ts:
            return
        self._wecker_aus()
        if termin is not None:
            self._wecker_ab = async_track_point_in_utc_time(self.hass, self._termin, datetime.fromtimestamp(termin, tz=timezone.utc))
            self._wecker_ts = termin

    # ------------------------------------------------------------------------------------------------------------------
    # Anzeige
    def _anzeigen(self) -> None:
        z = self.z
        if not self.offen or z is None:
            neu = dict.fromkeys(ANZEIGE)
        else:
            roh = str(self._zustand(self.stellen.quellen["status"]) or "").strip()
            norm = roh.lower().replace(" ", "")
            tx = B.transaktion_lesen(self._zustand(self.stellen.quellen["transaktion"])) or 0
            moeglich = tx > 0 and not z.notaus and norm not in ("unavailable", "")  # wie FOXcores laden_moeglich
            # "beenden" wie FOXcores Knopf (button.py, _ladung_offen): nur mit offener Ladung, auch bei Not-Aus. Ohne sie ist der Knopf
            # nicht verfuegbar, und HA laesst einen Druck still aus (sonst setzte er den Wunsch auf aus; 05.12. beim Bau der Karte gefunden)
            neu = {"wort": z.wort, "laden": bool(z.laden) if moeglich else None, "sollwert": float(z.sollwert_w),
                   "notaus": bool(z.notaus), "phase": PHASE_TEXT.get(z.phase_angefordert or ""), "beenden": True if tx > 0 else None}
        self.anzeige = neu
        for melden in list(self.zuhoerer):
            melden()  # jede Entitaet schreibt nur, wenn sich ihr eigener Stand geaendert hat (Regel H18)
        self.erzeuger.melden(self._hand)

    def zustand_fuer_anzeige(self) -> dict:
        """Was sensor.foxcar_box zeigt (ohne die Anmeldung der Box, Regel)."""
        z = self.z
        dienststelle = dict(self.ausfuehrer.je_teil.get(TEIL_BOX, {})) if self.ausfuehrer is not None else {}
        return {
            "verriegelung": "offen" if self.offen else "zu",
            "grund": self.grund,
            "anfang": self.anfang,
            "offen_seit": iso(self.offen_seit),
            "lesesperre": None if z is None else z.anlauf,
            "erste_lesung": None if z is None else (z.erste_lesung or None),  # Start/Pause nach dem Start aus der Box oder dem Stellbuch
            "stellbuch_beim_start": None if self.vorher is None else ("Start" if self.vorher[1] else "Pause"),  # ohne die Nummer der Ladung
            "wache": self.zaehler["wache"],
            "fehler": self.fehler,
            "speicher_fehler": self.speicher_fehler,
            "dienststelle": dienststelle,
            "zaehler": dict(self.zaehler),
            "zuletzt_wache": self.wache_zuletzt,
            "letzter_riegel": self.letzter_riegel,
            "belege": list(self.ausfuehrer.belege) if self.ausfuehrer is not None else [],
            "phase_box": self._phase_anzeige(),  # S3: die an der Box gelesene Phase
        }


class Erzeuger3b:
    """Teil 5 (3b) als Erzeuger der Quellenweiche: Status ("wort"), Wunsch Start/Pause ("wunsch") und Sollwert ("sollwert") der Box, als
    Text wie HA sie an einer Entitaet zeigt. Woher, steht im Kopf der Datei (angemeldet: FOXhomes Box; vorher der letzte Wert). `von_hand`
    sagt, ob der zuletzt gemeldete Wechsel von einem Menschen kam (wie context.user_id am Zustand); 3a zieht damit den Lademodus nach wie
    heute. Bis Stufe 2d, Schritt 4 lieferte er FOXcores Entitaeten, solange FOXcore stellte (mit einem Lauscher an ihnen)."""

    LIEFERT = ("wort", "wunsch", "sollwert")

    def __init__(self, box: EigeneBox) -> None:
        self.box = box
        self.uebernommen = True
        self._gemeldet: Dict[str, Wert] = {}
        self._hand: Dict[str, bool] = {}
        self._abonnenten: List[Callable[[str, Optional[Wert], Wert, float], None]] = []

    @property
    def bereit(self) -> bool:
        return True

    def quelle(self) -> str:
        """foxhome, sobald die Box angemeldet ist; vorher halten."""
        return "foxhome" if self.box.offen else "halten"

    def _an_der_quelle(self, wert: str) -> Wert:
        a = self.box.anzeige
        if wert == "wort":
            text = ha_text(a.get("wort"))
        elif wert == "wunsch":
            text = "unavailable" if a.get("laden") is None else ("on" if a["laden"] else "off")
        else:
            text = "unavailable" if a.get("sollwert") is None else ha_text(float(a["sollwert"]))
        alt = self._gemeldet.get(wert)
        if alt is not None and alt.zustand == text:
            return alt
        t = self.box.uhr()
        return Wert(text, t, t)

    def geliefert(self, wert: str) -> Optional[Wert]:
        if self.quelle() == "halten":
            return self._gemeldet.get(wert)  # vor dem Anmelden: der letzte Wert, sonst keiner (bis Schritt 4: FOXcores)
        neu = self._an_der_quelle(wert)
        if wert not in self._gemeldet:
            self._gemeldet[wert] = neu  # der erste Stand: kein Wechsel
        return neu

    def von_hand(self, wert: str) -> bool:
        return bool(self._hand.get(wert, False))

    def melden(self, hand: bool = False) -> None:
        """Was sich an der Quelle geaendert hat, als Wechsel an die Abonnenten (nur der Zustand, wie die Leser ihn lesen)."""
        if self.quelle() == "halten":
            return
        for wert in self.LIEFERT:
            neu = self._an_der_quelle(wert)
            alt = self._gemeldet.get(wert)
            if alt is not None and alt.zustand == neu.zustand:
                continue
            self._gemeldet[wert] = neu
            self._hand[wert] = hand
            for rueckruf in list(self._abonnenten):
                try:
                    rueckruf(wert, alt, neu, neu.geaendert)
                except Exception as err:  # noqa: BLE001 - ein Fehler beim Leser darf 3b nicht stoeren
                    _LOGGER.warning("FOXhome Quellenweiche: Leser von 3b warf %s: %s", type(err).__name__, err)

    def abonnieren(self, rueckruf: Callable[[str, Optional[Wert], Wert, float], None]) -> Callable[[], None]:
        self._abonnenten.append(rueckruf)

        def abmelden() -> None:
            if rueckruf in self._abonnenten:
                self._abonnenten.remove(rueckruf)

        return abmelden

    def wenn_bereit(self, fortsetzen: Callable[[], None]) -> None:
        fortsetzen()


class BoxEntitaet:
    """Gemeinsam fuer die Entitaeten der Box (switch.py, number.py, button.py, select.py; der Sensor steht in sensor.py): am Geraet
    FOXcar Box mit Namen ohne Geraet und fester Kennung <Plattform>.foxcar_<Schluessel> (teile.py, seit 09.12.2026), HA fragt sie nicht ab, sie melden sich nur bei einer Aenderung (Regel H18); nicht verfuegbar, solange die
    Verriegelung zu ist. Eine Bedienung wartet, bis FOXhomes Box sie gestellt und danach aufgefrischt hat (wie FOXcores Entitaeten).
    Ob ein Mensch bedient, steht im Kontext des Aufrufs (context.user_id; HA setzt ihn vor dem Aufruf an der Entitaet)."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    SCHLUESSEL = ""  # Feld in EigeneBox.anzeige
    _plattform = ""  # switch, number, button oder select: der Anfang der entity_id

    def _einrichten(self, box: EigeneBox, entry_id: str, schluessel: str, name: str, icon: str) -> None:
        self._box = box
        self._attr_unique_id = f"{entry_id}_foxcar_{schluessel}"
        self._attr_name = name
        self._attr_icon = icon
        teile.einordnen(self, entry_id, teile.FOXCAR_BOX, f"{self._plattform}.foxcar_{schluessel}")
        self._zuletzt: Optional[tuple] = None

    @property
    def available(self) -> bool:
        return self._box.offen and self._box.anzeige.get(self.SCHLUESSEL) is not None

    def _stand(self) -> tuple:
        return (self.available, self._box.anzeige.get(self.SCHLUESSEL))

    def _pruefen(self) -> None:
        jetzt = self._stand()
        if jetzt == self._zuletzt:
            return
        self._zuletzt = jetzt
        self.async_write_ha_state()

    def _von_mensch(self) -> bool:
        return getattr(getattr(self, "_context", None), "user_id", None) is not None  # HA: Entity._context des Aufrufs

    async def async_added_to_hass(self) -> None:
        self._zuletzt = self._stand()  # den ersten Zustand schreibt HA selbst
        self._box.zuhoerer.append(self._pruefen)
        self.async_on_remove(lambda: self._box.zuhoerer.remove(self._pruefen) if self._pruefen in self._box.zuhoerer else None)
