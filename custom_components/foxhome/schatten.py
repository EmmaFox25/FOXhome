"""FOXhome, Baustein 1: die Ladestand-Schaetzung, seit der Uebernahme von FOXcar (Zug A) FOXhomes eigene.

Seit Stufe 2d der Gliederung, Schritt 8 (10.12.2026; docs/gliederung_plan_2026-12-08.md) ist Baustein 1 immer uebernommen, gleich, was
unter "FOXcar uebernehmen" gespeichert ist (bis dahin rechnete er mit einem gespeicherten false im Schatten mit, siehe unten): Er beginnt
mit dem eigenen Speicher (ohne ihn mit den Vorgaben und dem letzten Stand der Vorlagen; bis Stufe 5c2b am 12.12.2026 auch mit HAs
Helfern), schickt die eine Meldung der 8 Automationen selbst
(ueber `uebernahme.Ausfuehrer`) und ist Erzeuger der Quellenweiche; `uebernommen` bleibt als feste Eigenschaft (die Weiche bindet nur
Uebernommene, der Speicher haelt die Kennung). Weg sind der Kontextfilter (die 8 Automationen sind seit S8 am 07.12.2026 geloescht,
FOXcore ist aus; einem Helfer, den jemand schrieb, folgte er seitdem immer), der Sensor `sensor.foxhome_ladestand_schatten` (seit Stufe
2c nicht mehr angelegt) und was nur er las (die zuletzt greifende Regel). Was der Kern zuletzt meldete (`meldung`) und die letzte
Berichtigung von Hand (`gefolgt`), steht weiter da, fuer die Pruefungen.

Seit Stufe 5c2b (12.12.2026) liest Baustein 1 keinen Helfer mehr: Die Helfer-Rollen sind aus dem Untereintrag des Autos (Migration 1.7),
seine inneren Werte (`FELDER`) stehen nur im eigenen Speicher. Berichtigt wird von Hand ueber den Dienst `foxhome.ladestand_setzen`
(`von_hand`: der Ladestand steht jetzt auf dem Wert, Quelle "hand"); bis dahin schrieb man den Helfer des Ankers, und er folgte ihm.

Bis dahin, Baustein 1 Stufe 3: die Ladestand-Schaetzung im Schatten.

Der Schatten entstand ab 29.11.2026.
Plan dazu: FOXhome legt eigene Sensoren daneben und schreibt, schaltet und meldet nichts. Im
Fenster Ladestand steht eine Zeile mit dem Wert von FOXhome und dem Abstand zu HA. Nach ein paar Tagen der Vergleich, die
Uebernahme nur auf sein Ja.

Was hier geschieht: Der Kern (`kern/ladestand.py`) rechnet live mit, aus denselben Quellen wie die 8 Automationen und 6
Vorlagen in HA. Die Integration liefert ihm die Ereignisse: jeden Zustandswechsel einer Quelle, die volle Minute (wie HA fuer
Vorlagen mit now()), den Termin, den der Kern als naechsten nennt, und den Start von HA. Das Ergebnis zeigt der Sensor
`sensor.foxhome_ladestand_schatten`. Was HA melden wuerde, steht nur in dessen Attribut `meldung`.

Helfer von HA: Beim Start nimmt der Schatten ihren Stand (Anker, Toepfe, Versatz ...), danach rechnet er selbst. Schreibt
jemand ausserhalb der 8 Automationen einen dieser Helfer, folgt er ihm. Heute ist das die Vorklimatisierung (sie setzt am
Ende den Anker, zieht erst mit "Laden steuern" um) oder ein Eingriff von Hand. Woher ein Wert kommt, zeigt der Kontext: Jede
Ausloesung einer Automation meldet `automation_triggered` mit dem Kontext, unter dem ihr Lauf schreibt.

Regel V13 gilt hier weiter: kein Dienstaufruf, kein fremder Zustand. `tests/test_lesen.py` prueft das am Quelltext,
`tests/test_schatten.py` im Betrieb gegen die Attrappe.

Seit der Vorbereitung der Uebernahme (30.11.2026):
- Der Schatten speichert seine Zwischenwerte selbst (Store `foxhome.ladestand`, verzoegert um 10 s und beim Entladen). Ist die
  Uebernahme eingeschaltet (Einstellungen von FOXhome, Standard aus), beginnt er damit statt mit den Helfern von HA und schickt
  die eine Meldung der 8 Automationen selbst, ueber `uebernahme.Ausfuehrer` (die einzige Stelle mit Dienstaufrufen).
- Wird die Uebernahme wieder ausgeschaltet, beginnt er mit den Helfern von HA. Bis Stufe 2d der Gliederung (Schritt 5,
  09.12.2026) gab er ihnen dann seinen letzten Stand einmal zurueck; der Rueckweg geht seitdem ueber die Sicherung.
- Die FOXcar-Entitaeten (sensor.py) hoeren ueber `werte_zuhoerer` auf seine Werte.

Seit Teil 0 der Uebernahme von FOXcar (03.12.2026, Quellenweiche `quellenweiche.py`): Uebernommen ist der Schatten Erzeuger fuer
Baustein 2. Er liefert Ladestand, Ladeart, Punkte je kWh und Versatz (`LIEFERT`) im Prozess, als Text wie HA ihn heute in der alten
Entitaet zeigt, mit der Zeit des letzten Wechsels, und meldet jede Aenderung seinen Abonnenten als Wechsel (auch Punkte und Versatz,
an den FOXcar-Entitaeten nur Attribute). Wer beim Start auf ihn wartet, hoert ueber `wenn_bereit`, wann seine Werte stehen. Im
Schatten liefert er nichts.

Seit Teil 2 (4a Fahrtenbuch uebernommen, 03.12.2026): Er liefert dem Fahrtenbuch dazu Anker und Anker-Zeit, und er liest die laufende
Fahrt (Rolle "fahrt") im Prozess beim Fahrtenbuch statt in HAs Merkzettel, den uebernommen niemand mehr schreibt (Leser "1" der
Quellenweiche). Auf das Fahrtenbuch wartet er beim Start nicht (das Fahrtenbuch wartet auf ihn); bis es seine Merkzettel hat, gibt es
keine laufende Fahrt.

Seit Teil 3 (3a Laden steuern uebernommen, 04.12.2026): Er liefert 3a dazu nichts Neues (3a liest Ladestand und Punkte je kWh aus LIEFERT),
liest aber Merker und Fenster der Vorklimatisierung im Prozess bei 3a statt bei HA (die Vorlage und den Helfer pflegt HA dann nicht mehr).
Auch auf 3a wartet er beim Start nicht (3a wartet auf ihn). Der erste Wert eines Erzeugers ist fuer den Kern kein Wechsel (still).

Seit Teil 4 (Probe von Zug A, 04.12.2026): Die Vorlagen Ladeart, Ladestand geschaetzt und Ladeart vom Auto behalten ihren Zustand ueber
den Start (HA stellt Vorlagen als RestoreSensor wieder her): im Schatten nimmt er ihn von HAs Vorlagen, uebernommen aus dem eigenen
Speicher (VORLAGEN_FELDER). Wird FOXhome bei laufendem HA neu geladen (Umschalten), ist das fuer HA kein Start (Ereignis
"neu_geladen"). Ein Wechsel nur der Attribute einer Quelle laesst die Vorlagen neu rechnen (Ereignis "attribute"), die Ausloeser nicht.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, Tuple

import voluptuous as vol
from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_state_change_event,
    async_track_utc_time_change,
)
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store

from .anlage_werte import wert
from . import bestand
from .kern import einrichtung as E
from .kern import ladestand as L
from .quellenweiche import ha_text

_FOXCORE = wert("FOXCORE", {})  # FOXcores Box (anlage.py; ohne sie keine)

_LOGGER = logging.getLogger(__name__)

# Stufe 4c, dritter Teil (11.12.2026): was der Schatten im Haushalt liest. Die Klasse nimmt es aus dem Haushalt der Einrichtung
# (bestand.von: der ihres Ausfuehrers); die Namen darunter (QUELLEN, HA_SCHAETZUNG, HA_LADEART, HA_VOM_AUTO, AUTO_NAME) sind der Bestand
# der Anlage, fuer Tests und Werkzeuge. In Funktionen liest sie keiner (tests/test_einrichtung.py E07). Bis Stufe 5c2b (12.12.2026)
# standen hier auch die Helfer (HELFER, Feld im Kern -> Helfer in HA).
@dataclass(frozen=True)
class Stellen:
    quellen: Dict[str, Optional[str]]  # None: nur im Prozess (Quellenweiche), ohne Entitaet in HA
    ha_schaetzung: str
    ha_ladeart: str
    ha_vom_auto: str
    auto_name: str


def stellen(h: E.Haushalt) -> Stellen:
    """Die Stellen des Schattens im Haushalt h (Auto und Wallbox)."""
    auto, box = E.daten(h, E.AUTO), E.daten(h, E.WALLBOX)
    return Stellen(
        # Rolle im Kern -> Entitaet (Konfiguration wie katalog.py; der Kern kennt keine Entitaet, Regel H16)
        quellen={
            "app": auto["app"],
            "app_ladestatus": auto["app_ladestatus"],
            "app_reichweite": auto["app_reichweite"],
            "tibber": auto["tibber"],
            "ziel": auto["auto_ziel"],
            "auto_laedt": auto["auto_laedt"],
            "bewegung": auto["bewegung"],
            "zuendung": auto["zuendung"],
            "tempo": auto["tempo"],
            "zaehler": box[E.BOX_ZAEHLER],
            "leistung": box[E.BOX_LEISTUNG],
            "stecker": box[E.BOX_STATUS],
            "box": _FOXCORE.get("box_status"),
            "freigabe": _FOXCORE.get("box_laden"),
            # Stufe 5c2b: die laufende Fahrt (4a) und der Merker der Vorklimatisierung (3a) nur im Prozess (bis dahin ihre Merkzettel)
            "fahrt": None,
            "vorklima_merker": None,
            "vorklima_fenster": auto["vorklima_fenster"],
        },
        # Teil 4: die Vorlagen der Schaetzung (der Ladestand auch zum Vergleich in der Karte)
        ha_schaetzung=auto["ladestand"],
        ha_ladeart=auto["ladeart"],
        ha_vom_auto=auto["vom_auto"],
        # so heissen die Meldungen ("<Name>: kein Wert vom Auto"); der Kern kennt keinen Namen (H16)
        auto_name=auto[E.AUTO_NAME],
    )


BESTAND = bestand.aus_bestand(stellen)  # der Bestand der Anlage, fuer Tests und Werkzeuge (ohne anlage.py OHNE_BESTAND)
QUELLEN: Dict[str, Optional[str]] = BESTAND.quellen
# Die inneren Werte des Kerns, die der Speicher haelt (bis zur Uebernahme von FOXcar, Zug A, 06.12.2026, schrieben die 8 Automationen sie
# in HAs Helfer; bis Stufe 5c2b nahm der erste Start sie von dort), in der Folge des Speichers
FELDER: Tuple[str, ...] = ("anker", "zaehler_anker", "topf_anker", "anker_zeit", "quelle", "versatz", "versatz_zeit", "punkte_je_kwh",
                           "laden", "heizen", "neben", "offen", "fenster", "zaehlerstand", "klasse", "fenster_start")
TEXTFELDER = ("quelle", "klasse", "fenster_start")
ZEITFELDER = ("anker_zeit", "versatz_zeit")
# Bis Stufe 2d, Schritt 8 (10.12.2026) standen hier die 8 Automationen der Schaetzung: was sie in die Helfer schrieben, rechnete der
# Schatten selbst (Kontextfilter in _helfer). Seit S8 am 07.12.2026 gibt es sie nicht mehr.
# Teil 4: ohne eigenen Speicher (erster Start) nimmt er this.state und den letzten Wechsel von HAs Vorlagen (bis Stufe 2d, Schritt 8 im
# Schatten bei jedem Start)
HA_SCHAETZUNG = BESTAND.ha_schaetzung  # auch zum Vergleich in der Karte
HA_LADEART = BESTAND.ha_ladeart
HA_VOM_AUTO = BESTAND.ha_vom_auto
# Teil 4 (Fund 3): was der Speicher ausser den Helfern haelt, der Zustand der Vorlagen (HA haelt ihn als RestoreSensor ueber den Start)
VORLAGEN_FELDER = ("ladeart", "ladeart_seit", "geschaetzt", "vom_auto")
AUTO_NAME = BESTAND.auto_name  # so heissen die Meldungen heute ("{Name}: kein Wert vom Auto"); der Kern kennt keinen Namen (H16)
SPEICHER_SCHLUESSEL = "foxhome.ladestand"
SPEICHER_VERZOEGERUNG_S = 10
# Quellenweiche (Teil 0, 03.12.2026): was der Schatten uebernommen im Prozess liefert (Felder seines Kerns), in der Reihenfolge der
# Meldung: erst die Helfer Punkte und Versatz, dann die Vorlagen Ladeart und Ladestand (in HA rechnet die Vorlage nach dem Helfer).
# Teil 2 (4a, 03.12.2026): dazu die Helfer Anker und Anker-Zeit, hinten angestellt (Leser 2 bindet sie nicht, 4a liest sie nur).
LIEFERT = ("punkte_je_kwh", "versatz", "ladeart", "geschaetzt", "anker", "anker_zeit")
LESER = "1"  # Name dieses Bausteins in der Tafel der Quellenweiche (Teil 2: die laufende Fahrt beim Fahrtenbuch)


def _ts(zeit) -> float:
    return zeit.timestamp() if isinstance(zeit, datetime) else float(zeit)


def iso(ts: Optional[float]) -> Optional[str]:
    return None if ts is None else datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def wert_aus(zustand) -> Optional[L.Wert]:
    """Ein Zustand von HA als Wert des Kerns: Text, letzter Wechsel, letzte Meldung (Sekunden)."""
    if zustand is None:
        return None
    geaendert = _ts(zustand.last_changed)
    gemeldet = getattr(zustand, "last_reported", None) or getattr(zustand, "last_updated", None) or zustand.last_changed
    return L.Wert(str(zustand.state), geaendert, max(_ts(gemeldet), geaendert))


class Schatten:
    """Haelt den Zustand des Kerns, gibt ihm die Ereignisse und weckt sich zum naechsten Termin."""

    def __init__(self, hass: HomeAssistant, ausfuehrer=None, weiche=None) -> None:
        self.hass = hass
        # Seit Stufe 2d, Schritt 8 (10.12.2026) immer uebernommen (bis dahin der Schalter "FOXcar uebernehmen"): fest, denn die
        # Quellenweiche bindet nur Uebernommene, und der Speicher haelt die Kennung
        self.uebernommen = True
        self.ausfuehrer = ausfuehrer
        self.stellen = stellen(bestand.von(ausfuehrer))  # Stufe 4c, dritter Teil: was er liest, aus dem Haushalt der Einrichtung
        # Quellenweiche (Teil 2, 03.12.2026; bis Stufe 2d, Schritt 8 nur uebernommen, im Schatten las er alles bei HA)
        self.weiche = weiche
        self.gebunden: Dict[str, Tuple[str, str]] = {}  # Rolle -> (Erzeuger, Wert), gelesen im Prozess; gesetzt beim Anmelden
        self.werte_zuhoerer: List[Callable[[], None]] = []
        self._speicher = Store(hass, 1, SPEICHER_SCHLUESSEL)
        self._gespeichert: Optional[tuple] = None
        self._werte: tuple = ()
        self.z: Optional[L.Zustand] = None
        self.bereit = False
        self.gestartet_ts: Optional[float] = None
        # was der Kern zuletzt meldete und welchem Helfer er zuletzt folgte (fuer die Pruefungen; bis Stufe 2d, Schritt 8 zeigte es
        # der Sensor des Schattens, mit der zuletzt greifenden Regel)
        self.meldung: Optional[dict] = None
        self.gefolgt: Optional[dict] = None
        self.fehler: Optional[str] = None
        self._rolle = {eid: rolle for rolle, eid in self.stellen.quellen.items() if eid}
        self._wecker_ab: Optional[Callable[[], None]] = None
        self._wecker_ts: Optional[float] = None
        self._geliefert: Dict[str, L.Wert] = {}  # Quellenweiche: je Wert aus LIEFERT der Stand, wie HA ihn zeigen wuerde
        self._abonnenten: List[Callable[[str, Optional[L.Wert], L.Wert, float], None]] = []
        self._wenn_bereit: List[Callable[[], None]] = []
        self._neu_geladen = False  # Teil 4: beim Anmelden lief HA schon (Umschalten, Neuladen): fuer HA ist das kein Start

    # ------------------------------------------------------------------------------------------------------------------
    def anmelden(self) -> List[Callable[[], None]]:
        """Hoert auf Quellen und die volle Minute (bis Stufe 2d, Schritt 8 auch auf Ausloesungen, fuer den Kontextfilter; bis Stufe 5c2b
        auf die Helfer). Gibt die Abmelder zurueck. Mit der Quellenweiche hoert er auf die gebundenen Rollen (die laufende Fahrt, Merker
        und Fenster der Vorklimatisierung) beim Erzeuger statt bei HA."""
        self.gebunden = self.weiche.gebunden(LESER) if self.weiche is not None else {}
        self._neu_geladen = self.hass.state is CoreState.running
        ab = [
            async_track_state_change_event(self.hass, [eid for rolle, eid in self.stellen.quellen.items()
                                                       if rolle not in self.gebunden and eid], self._quelle),
            async_track_utc_time_change(self.hass, self._minute, second=0),
            async_at_started(self.hass, self._start),
        ]
        if self.gebunden:
            ab.append(self.weiche.abonnieren(LESER, self._erzeugt))
        ab.append(self._wecker_aus)
        return ab

    def _wecker_aus(self) -> None:
        if self._wecker_ab is not None:
            self._wecker_ab()
        self._wecker_ab = None
        self._wecker_ts = None

    # ------------------------------------------------------------------------------------------------------------------
    def quellen(self, jetzt: float) -> L.Quellen:
        return L.Quellen(jetzt=jetzt, **{rolle: self._lesen(rolle, eid) for rolle, eid in self.stellen.quellen.items()})

    def _lesen(self, rolle: str, eid: Optional[str]) -> Optional[L.Wert]:
        """Eine Rolle: gebunden (Quellenweiche) beim Erzeuger im Prozess, sonst bei HA; eine Rolle nur im Prozess ohne Erzeuger: None."""
        if rolle in self.gebunden:
            return self.weiche.wert(*self.gebunden[rolle])
        return wert_aus(self.hass.states.get(eid)) if eid else None

    def zustand_ohne_speicher(self) -> L.Zustand:
        """Ohne eigenen Speicher: die Vorgaben des Kerns (Stufe 5c2b; bis dahin der Stand von HAs Helfern) und der Zustand der Vorlagen
        (Teil 4: this.state, letzter Wechsel der Ladeart, vom Auto); der Kern rechnet die Vorlagen beim Start damit neu wie HA."""
        werte: dict = {}
        # seit Stufe 6f: ohne Vorlage (ein neues Auto hat keine) wie ohne Zustand
        la, gs, va = (self.hass.states.get(eid) if eid else None
                      for eid in (self.stellen.ha_ladeart, self.stellen.ha_schaetzung, self.stellen.ha_vom_auto))
        if la is not None and la.state in L.LADEARTEN:
            werte.update(ladeart=str(la.state), ladeart_seit=_ts(la.last_changed))
        werte.update(geschaetzt=L.zahl(gs.state) if gs is not None else None, vom_auto=va is not None and va.state == "on")
        return L.Zustand(**werte)

    def zustand_aus_speicher(self, felder: dict) -> L.Zustand:
        # seit Stufe 4c, drittem Teil, eine Methode: die Helfer stehen in den Stellen des Haushalts
        werte = {"ladeart": felder.get("ladeart") if felder.get("ladeart") in L.LADEARTEN else None,
                 "ladeart_seit": L.zahl(felder.get("ladeart_seit")) or 0.0, "geschaetzt": L.zahl(felder.get("geschaetzt")),
                 "vom_auto": felder.get("vom_auto") is True}
        for feld in FELDER:
            wert = felder.get(feld)
            if feld in TEXTFELDER:
                werte[feld] = "" if wert is None else str(wert)
            elif feld in ZEITFELDER:
                werte[feld] = L.zahl(wert) or 0.0
            else:
                werte[feld] = L.zahl(wert)
        return L.Zustand(**werte)

    def _felder(self) -> dict:
        return {feld: getattr(self.z, feld) for feld in FELDER + VORLAGEN_FELDER}

    def _daten(self) -> dict:
        return {"felder": self._felder(), "uebernommen": self.uebernommen, "gespeichert": datetime.now(timezone.utc).isoformat()}

    def _speichern_wenn_anders(self, sofort: bool = False) -> None:
        if self.z is None:
            return
        jetzt = tuple(self._felder().values()) + (self.uebernommen,)
        if jetzt == self._gespeichert and not sofort:
            return
        self._gespeichert = jetzt
        self._speicher.async_delay_save(self._daten, 0 if sofort else SPEICHER_VERZOEGERUNG_S)

    async def abschluss(self) -> None:
        """Beim Entladen: der letzte Stand in den Speicher (bis Stufe 2d, Schritt 8 auch vor dem Wechsel der Uebernahme)."""
        if self.z is not None:
            await self._speicher.async_save(self._daten())

    def vom_auto(self) -> bool:
        """Vorlage "Ladeart vom Auto": meldet das Auto seinen Ladestatus frisch (unter 5 min, mit last_reported)? Teil 4 (Fund 2): der
        Stand des Kerns, gerechnet zu den Zeiten der Vorlage in HA (Start, volle Minute, Wechsel ihrer Entitaet), nicht bei jedem Lesen."""
        return bool(self.z is not None and self.z.vom_auto)

    def werte(self) -> tuple:
        """Was die FOXcar-Entitaeten zeigen; aendert sich etwas davon, melden sie sich."""
        z = self.z
        if z is None or not self.bereit:
            return (False,)
        return (True, z.geschaetzt, z.ladeart, z.laden, z.heizen, z.neben, z.anker, z.quelle, z.anker_zeit, z.versatz,
                z.versatz_zeit, z.punkte_je_kwh, z.vom_auto)

    def _werte_melden(self) -> None:
        jetzt = self.werte()
        if jetzt == self._werte:
            return
        self._werte = jetzt
        for melden in list(self.werte_zuhoerer):
            melden()

    # ------------------------------------------------------------------------------------------------------------------
    # Quellenweiche (Teil 0, 03.12.2026): Erzeuger fuer Baustein 2 (bis Stufe 2d, Schritt 8 nur uebernommen)
    def geliefert(self, wert: str) -> Optional[L.Wert]:
        """Ein Wert aus LIEFERT wie in HAs alter Entitaet: Text, letzter Wechsel (als Meldung dieselbe Zeit); None vor dem Start."""
        return self._geliefert.get(wert)

    def abonnieren(self, rueckruf: Callable[[str, Optional[L.Wert], L.Wert, float], None]) -> Callable[[], None]:
        """rueckruf(wert, alt, neu, jetzt) bei jeder Aenderung eines Werts aus LIEFERT; gibt das Abmelden zurueck."""
        self._abonnenten.append(rueckruf)
        return lambda: self._abonnenten.remove(rueckruf) if rueckruf in self._abonnenten else None

    def wenn_bereit(self, fortsetzen: Callable[[], None]) -> None:
        """fortsetzen, sobald die Werte nach dem Start stehen (sofort, wenn schon)."""
        if self.bereit:
            fortsetzen()
        else:
            self._wenn_bereit.append(fortsetzen)

    def _liefern(self, jetzt: float) -> None:
        """Was sich an LIEFERT geaendert hat, als Wechsel an die Abonnenten: erst alle Werte neu, dann die Meldungen."""
        if self.z is None or not self.bereit:
            return
        wechsel = []
        for wert in LIEFERT:
            text = ha_text(getattr(self.z, wert))
            alt = self._geliefert.get(wert)
            if alt is not None and alt.zustand == text:
                continue
            neu = L.Wert(text, jetzt, jetzt)
            self._geliefert[wert] = neu
            wechsel.append((wert, alt, neu))
        for wert, alt, neu in wechsel:
            for rueckruf in list(self._abonnenten):
                try:
                    rueckruf(wert, alt, neu, jetzt)
                except Exception as err:  # noqa: BLE001 - ein Fehler beim Leser darf den Erzeuger nicht stoeren
                    _LOGGER.warning("FOXhome Schatten: Quellenweiche, Leser warf %s: %s", type(err).__name__, err)

    # ------------------------------------------------------------------------------------------------------------------
    @callback
    def _start(self, _hass=None) -> None:
        self.hass.async_create_task(self._starten())

    async def _starten(self) -> None:
        """Mit dem eigenen Speicher beginnen; ohne ihn (erster Start) mit den Vorgaben und den Vorlagen von HA (bis Stufe 5c2b mit den
        Helfern). Bis Stufe 2d, Schritt 8 nur uebernommen; im Schatten begann er mit den Helfern von HA, auch nach einer Uebernahme (bis
        Schritt 5 gab er ihnen dann zuerst seinen Stand zurueck)."""
        gespeichert = await self._speicher.async_load()
        felder = gespeichert.get("felder") if isinstance(gespeichert, dict) else None
        if felder:
            self.z = self.zustand_aus_speicher(felder)
        else:
            self.z = self.zustand_ohne_speicher()
        jetzt = datetime.now(timezone.utc).timestamp()
        self.bereit = True
        self.gestartet_ts = jetzt
        self._schritt(L.Ereignis("neu_geladen" if self._neu_geladen else "start"), jetzt)
        self._liefern(jetzt)  # auch wenn der Start nicht rechnete: dann der geladene Stand
        wartend, self._wenn_bereit = self._wenn_bereit, []
        for fortsetzen in wartend:  # Quellenweiche: Baustein 2 wartet uebernommen beim Start auf diese Werte
            fortsetzen()
        self._speichern_wenn_anders(sofort=True)

    @callback
    def _erzeugt(self, rolle: str, alt, neu, jetzt: float) -> None:
        """Quellenweiche: ein Wechsel beim Erzeuger im Prozess (die laufende Fahrt), wie heute der Wechsel des Merkzettels in HA. Seit
        Teil 3 (04.12.2026) auch Merker und Fenster der Vorklimatisierung bei 3a. Der erste Wert eines Erzeugers (alt None) ist kein
        Wechsel: In HA stand der Helfer beim Start schon da. Der Kern rechnet damit still (nur die Vorlagen, kein Ausloeser), sonst
        loeste etwa der erste Merker von 3a das Ende der Vorklimatisierung und die Pruefung des Fensters aus."""
        if not self.bereit:
            return
        if alt is None:
            self._schritt(L.Ereignis("wechsel", rolle, alt, neu, still=True), jetzt)
            return
        self._schritt(L.Ereignis("wechsel", rolle, alt, neu), jetzt)

    @callback
    def _quelle(self, event) -> None:
        if not self.bereit:
            return
        daten = event.data
        alt, neu = daten.get("old_state"), daten.get("new_state")
        rolle = self._rolle[daten["entity_id"]]
        if alt is not None and neu is not None and alt.state == neu.state and alt.last_changed == neu.last_changed:
            # nur Attribute: kein Wechsel fuer die Ausloeser der Automationen, aber die Vorlagen rechnen neu (Teil 4)
            self._schritt(L.Ereignis("attribute", rolle), self._zeit(event))
            return
        self._schritt(L.Ereignis("wechsel", rolle, wert_aus(alt), wert_aus(neu)), self._zeit(event))

    def ladestand_setzen(self, prozent: float, jetzt: Optional[float] = None) -> bool:
        """Stufe 5c2b (12.12.2026): die Berichtigung von Hand (Dienst foxhome.ladestand_setzen): der Ladestand steht jetzt auf `prozent`
        (Display-Skala; Anker mit Quelle "hand", kern/ladestand._von_hand). Bis dahin schrieb man einen Helfer (meist den Anker), und
        Baustein 1 folgte ihm. False vor dem Start (dann gibt es keinen Stand, an den der Anker kaeme) und wenn der Kern warf.
        Nie `von_hand` nennen: So fragt die Quellenweiche einen Erzeuger, ob ein Wert von Hand kam (quellenweiche.von_hand(wert)). Unter
        dem Namen warf jede Frage von 3a nach einem Wechsel von 1 (ValueError), und 3a verlor den Wechsel (beim Bau von 5c2b vom
        Quellenweichen-Test gefunden)."""
        if not self.bereit or self.z is None:
            return False
        jetzt = datetime.now(timezone.utc).timestamp() if jetzt is None else jetzt
        self._schritt(L.Ereignis("von_hand", neu=L.Wert(ha_text(float(prozent)), jetzt, jetzt)), jetzt)
        if self.fehler is not None:
            return False
        self.gefolgt = {"zeit": iso(jetzt), "feld": "anker", "wert": self.z.anker}
        return True

    @callback
    def _minute(self, jetzt) -> None:
        if self.bereit:
            self._schritt(L.Ereignis("minute"), _ts(jetzt))

    @callback
    def _termin(self, jetzt) -> None:
        self._wecker_ab = None
        self._wecker_ts = None
        if self.bereit:
            self._schritt(L.Ereignis("zeit"), max(_ts(jetzt), self._faellig_ab()))

    def _faellig_ab(self) -> float:
        termin = L.naechster_termin(self.z) if self.z is not None else None
        return termin if termin is not None else 0.0

    @staticmethod
    def _zeit(event) -> float:
        zeit = getattr(event, "time_fired", None)
        return _ts(zeit) if zeit is not None else datetime.now(timezone.utc).timestamp()

    # ------------------------------------------------------------------------------------------------------------------
    def _schritt(self, ereignis: L.Ereignis, jetzt: float) -> None:
        try:
            ergebnis = L.schritt(self.z, self.quellen(jetzt), ereignis)
        except Exception as err:  # noqa: BLE001 - ein Rechenfehler darf Home Assistant nicht stoeren
            self.fehler = f"{type(err).__name__}: {err}"
            _LOGGER.warning("FOXhome Schatten: %s bei %s", self.fehler, ereignis.art)
            return
        for stand in ergebnis.zwischen:
            # Teil 4 (Saat 3): ein Zwischenstand der Schaetzung im selben Augenblick (82 nach einer Wartezeit: Laden, dann Topf-Anker oder
            # offen); HAs Vorlage schreibt ihn, ihre Leser rechnen damit (2: Restladezeit, Ladeziel erreicht, Lade-Timer; 3a): hier ebenso
            self.z = stand
            self._werte_melden()
            self._liefern(jetzt)
        self.z = ergebnis.zustand
        self.fehler = None
        for meldung in ergebnis.meldungen:
            self.meldung = {"zeit": iso(jetzt), "art": meldung.art, "text": meldung.text, "still": meldung.still}
            if self.ausfuehrer is not None:  # bis Stufe 2d, Schritt 8 nur uebernommen; im Schatten stand sie nur in meldung
                self.ausfuehrer.melden(self.meldung_daten(meldung))
        self._wecker()
        self._werte_melden()
        self._liefern(jetzt)
        self._speichern_wenn_anders()

    def meldung_daten(self, meldung: L.Meldung) -> dict:
        # seit Stufe 4c, drittem Teil, eine Methode: der Name des Autos steht in den Stellen des Haushalts
        """Die Meldung, wie Automation 54 sie heute schickt (Titel, Text, nachts still)."""
        return {"title": f"{self.stellen.auto_name}: kein Wert vom Auto", "message": meldung.text,
                "data": {"push": {"interruption-level": "passive" if meldung.still else "active"}}}

    def _wecker(self) -> None:
        termin = L.naechster_termin(self.z)
        if termin == self._wecker_ts:
            return
        self._wecker_aus()
        if termin is not None:
            self._wecker_ab = async_track_point_in_utc_time(self.hass, self._termin, datetime.fromtimestamp(termin, tz=timezone.utc))
            self._wecker_ts = termin


# Stufe 5c2b (12.12.2026; Plan docs/gliederung_plan_2026-12-08.md, Abschnitt 5c2): die Berichtigung von Hand als Dienst
# foxhome.ladestand_setzen, nur mit dem Auto angemeldet (uebernahme.auto_dienste_anmelden). Er setzt den Anker von Baustein 1 mit Quelle
# "hand" auf jetzt (Schatten.ladestand_setzen); bis dahin schrieb man dafuer einen Helfer in HA. Prozent 0 bis 100 (Display-Skala).
SCHEMA_LADESTAND_SETZEN = vol.Schema({vol.Required("prozent"): vol.All(vol.Coerce(float), vol.Range(min=0, max=100))})


def auto_dienste(holen: Callable[[], Optional[Schatten]]) -> Dict[str, Tuple[Callable, object]]:
    """Name -> (Rumpf, Schema) fuer uebernahme.auto_dienste_anmelden; holen gibt Baustein 1 (None ohne Auto)."""

    async def ladestand_setzen(call) -> None:
        schatten = holen()
        if schatten is None:
            raise ServiceValidationError("FOXhome: kein Auto eingerichtet")
        if not schatten.ladestand_setzen(float(call.data["prozent"])):
            raise ServiceValidationError("FOXhome: der Ladestand ist noch nicht bereit (FOXhome startet oder hat einen Fehler); "
                                         "bitte gleich noch einmal")

    return {"ladestand_setzen": (ladestand_setzen, SCHEMA_LADESTAND_SETZEN)}
