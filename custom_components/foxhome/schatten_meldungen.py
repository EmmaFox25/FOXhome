"""FOXhome, Baustein 2: Anzeige und Meldungen, seit der Uebernahme von FOXcar (Zug A) FOXhomes eigene.

Seit Stufe 2d der Gliederung, Schritt 8 (10.12.2026; docs/gliederung_plan_2026-12-08.md) ist Baustein 2 immer uebernommen, gleich, was
unter "FOXcar uebernehmen" gespeichert ist, und der Vergleich mit HA ist weg (unten "Vergleich", bis dahin): die Ausloesungen und
Dienstaufrufe der 5 Automationen, ihre Paare mit den Aufrufen des Kerns, die Werte der beiden Vorlagen von HA gegen die des Kerns, der
Wettlauf beim Start, der Kontextfilter der Helfer und der Sensor `sensor.foxhome_meldungen_schatten` (seit Stufe 2c nicht mehr
angelegt). Die 5 Automationen sind seit S8 am 07.12.2026 geloescht, FOXcore ist aus. Baustein 2 beginnt mit dem eigenen Speicher (ohne
ihn mit den Vorgaben und den Vorlagen von HA; bis Stufe 5c2b am 12.12.2026 auch mit HAs Helfern), schickt die Meldungen (ueber
`uebernahme.Ausfuehrer`) und schaltet den Waechter daheim aus (seit Stufe 5c1 FOXhomes eigene Einstellung), liest ueber die
Quellenweiche und ist ueber die Huelle Erzeuger2 selbst Erzeuger; `uebernommen` bleibt als feste Eigenschaft (Erzeuger2 liest sie, die
Weiche bindet nur Uebernommene). Was der Kern ruft, merkt er sich dazu (aufrufe_kern, fuer die Pruefungen). Bis Stufe 5c2b folgte er
einem Helfer, den jemand schrieb; seitdem liest er keinen Helfer mehr (die Rollen sind aus dem Untereintrag des Autos, Migration 1.7).

Bis dahin, Baustein 2 Stufe 3: Anzeige und Meldungen im Schatten.

Schatten fuer Baustein 2 ab 30.11.2026 (Plan
docs/baustein2_anzeige_meldungen_plan_2026-11-30.md). Der Kern (`kern/meldungen.py`) rechnet live mit, was
heute 5 Automationen und 2 Vorlagen in HA tun: Lade-Timer aufs iPhone, "Reicht noch bis zur Reserve", die beiden
12-V-Meldungen, der Auto-Waechter, Restladezeit und "Ladeziel erreicht um". FOXhome schreibt, schaltet und meldet nichts.

Vergleich: Jeder Dienstaufruf, den eine der 5 Automationen wirklich macht (Ereignis `call_service`, ihr Lauf erkennt sich am
Kontext von `automation_triggered`), sucht sein Gegenstueck unter den Aufrufen des Kerns: gleiche Art, gleiches Ziel, gleicher
Inhalt binnen 5 s (Regel `gleich_wie_ha` im Kern, dieselbe wie beim Nachrechnen). Was nach 15 s kein Gegenstueck hat, zaehlt als
"nur HA" oder "nur FOXhome". Dazu jeder Wert der beiden Vorlagen von HA gegen den des Kerns. Das zeigt der Sensor
`sensor.foxhome_meldungen_schatten` (Zustand: Zahl der Abweichungen seit dem Start); keine Zeile in der Karte.

Das Fahrtenbuch liest der Schatten vor jeder Reserve (zur zehnten Minute und beim Start) direkt beim Kalender
(Kalender des Autos, async_get_events) und nicht ueber den Dienst calendar.get_events: Regel V13 gilt weiter, kein
Dienstaufruf, kein fremder Zustand. Was waehrend des Lesens geschieht, wartet und laeuft danach in seiner Reihenfolge.

Helfer von HA: Beim Start nimmt der Schatten ihren Stand, danach rechnet er selbst. Schreibt jemand ausserhalb der 5
Automationen einen davon (von Hand), folgt er ihm.

Seit der Vorbereitung der Uebernahme (30.11.2026): eigener Speicher (Store
`foxhome.meldungen`); ist die Uebernahme eingeschaltet, beginnt er damit, schickt die Meldungen und schaltet den Waechter
daheim aus (ueber `uebernahme.Ausfuehrer`); die Helferwerte bleiben in FOXhome (FOXcar-Entitaeten). Der Vergleich ruht dann,
denn HAs Automationen sind aus. Wird die Uebernahme ausgeschaltet, beginnt er mit HAs Helfern (bis Stufe 2d, Schritt 5
gab er ihnen die 5 Werte zuerst einmal zurueck).

Seit Teil 0 der Uebernahme von FOXcar (03.12.2026, Quellenweiche `quellenweiche.py`, Befund A des Plans): Uebernommen liest der Kern
die Rollen, deren Erzeuger uebernommen ist, im Prozess bei ihm, nicht mehr bei HAs alten Entitaeten: Ladestand, Ladeart, Punkte je
kWh und Versatz bei Baustein 1. Deren Wechsel kommen vom Erzeuger statt von HA (gleiche Rolle, alter und neuer Wert, Zeit des
Wechsels). Beim Start wartet er auf Baustein 1 (in HA stehen die Vorlagen, bevor die Automationen starten), hoechstens
WEICHE_WARTEN_S. Alle anderen Rollen liest er bei HA. Der Schatten liest wie bisher alles bei HA.

Seit Teil 4 (Probe von Zug A, 04.12.2026): Beim Start von HA rechnet der Kern die beiden Vorlagen neu wie HA, mit der Zeit, zu der HA sie
zuletzt rechnete (EVENT_HOMEASSISTANT_START oder der letzte Wechsel einer ihrer Quellen danach). Wird FOXhome bei laufendem HA neu
geladen (Umschalten der Uebernahme), ist das fuer HA kein Start (Ereignis "neu_geladen": keine Vorlagen, Reserve erst im naechsten
10-Minuten-Takt). Sobald sein Stand geladen ist, meldet er das (stand_zuhoerer, fuer die Huelle Erzeuger2 der Quellenweiche).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone
from typing import Callable, Dict, List, Optional, Tuple

from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_point_in_utc_time,
    async_track_state_change_event,
    async_track_utc_time_change,
)
from homeassistant.helpers.start import async_at_start, async_at_started
from homeassistant.helpers.storage import Store

from .anlage_werte import wert
from . import bestand
from .kern import einrichtung as E
from .kern import meldungen as M
from .kern.zeit import ortszeit
from .schatten import wert_aus

_FOXCORE = wert("FOXCORE", {})  # FOXcores Box (anlage.py; ohne sie keine)
MELDUNG_KARTE = wert("MELDUNG_KARTE", "foxcar_laden_")  # die Kennungen der Meldungen
MELDUNG_ZIEL_TAG = wert("MELDUNG_ZIEL_TAG", "foxcar_ladeziel_erreicht")

_LOGGER = logging.getLogger(__name__)

# Stufe 4c, dritter Teil (11.12.2026): was die Meldungen im Haushalt lesen. Die Klasse nimmt es aus dem Haushalt der Einrichtung
# (bestand.von: der ihres Ausfuehrers); die Namen weiter unten (QUELLEN, VORLAGEN, HANDY, KALENDER, NAMEN) sind der Bestand der Anlage,
# fuer Tests und Werkzeuge. In Funktionen liest sie keiner (tests/test_einrichtung.py E07). Bis Stufe 5c2b (12.12.2026) standen hier auch
# die Helfer (HELFER, Feld im Kern -> Helfer in HA).
@dataclass(frozen=True)
class Stellen:
    quellen: Dict[str, Optional[str]]  # None: nur im Prozess (Quellenweiche), ohne Entitaet in HA
    vorlagen: Dict[str, str]
    handy: Tuple[str, Optional[str]]
    kalender: str
    namen: M.Namen


def stellen(h: E.Haushalt) -> Stellen:
    """Die Stellen der Meldungen im Haushalt h (Auto, Wallbox und das Handy und der Link des Haupteintrags)."""
    auto, box = E.daten(h, E.AUTO), E.daten(h, E.WALLBOX)
    namen = M.Namen(auto=auto[E.AUTO_NAME], modell=auto[E.AUTO_MODELL], karte=MELDUNG_KARTE, ziel_tag=MELDUNG_ZIEL_TAG)
    url = E.ansicht(h, "foxcar")
    return Stellen(
        # Rolle im Kern -> Entitaet (der Kern kennt keine Entitaet, Regel H16)
        quellen={
            "soc": auto["ladestand"],
            "ziel": auto["ladeziel"],
            # Stufe 5c2b: Punkte je kWh und Versatz (Baustein 1), der Merker der Vorklimatisierung (3a), Akku und Reserve (Einstellungen,
            # 5c) nur im Prozess (Quellenweiche); bis dahin stand hier ihr Helfer in HA
            "punkte": None,
            "leistung": box[E.BOX_LEISTUNG],
            "ladeart": auto["ladeart"],
            "box": _FOXCORE.get("box_status"),
            "vorklima_merker": None,
            "versatz": None,
            "akku_netto": None,
            "reserve": None,
            "bordspannung": auto["bordspannung"],
            "zuendung": auto["zuendung"],
            "bewegung": auto["bewegung"],
            "ort": auto["tracker"],
            "tempo": auto["tempo"],
            "km_stand": auto["km_stand"],
            "waechter": None,  # der Auto-Waechter: seit 5c1 FOXhomes Einstellung (switch.foxcar_waechter), bis 5c2b der Helfer
        },
        vorlagen={"restladezeit": auto["restladezeit"], "erreicht_um": auto["erreicht_um"]},
        # wohin die 5 Automationen in HA meldeten; tests/test_lesen.py prueft, dass es dasselbe Handy ist wie das des Ausfuehrers
        handy=("notify", E.handy(h)),
        kalender=auto[E.AUTO_KALENDER],
        namen=namen if url is None else replace(namen, url=url),
    )


# Die inneren Werte des Kerns (bis zur Uebernahme von FOXcar, Zug A, 06.12.2026, schrieben die 5 Automationen sie in HAs Helfer; bis
# Stufe 5c2b nahm der erste Start sie von dort), davon die Texte
FELDER: Tuple[str, ...] = ("merker", "seit_ladung", "waechter_merker", "reicht_tage", "pro_tag")
TEXTHELFER = ("merker", "seit_ladung", "waechter_merker")
# Bis Stufe 2d, Schritt 8 (10.12.2026) standen hier die 5 Automationen, ihre Teile und die Ziele ihrer Aufrufe (fuer den Vergleich).
BESTAND = bestand.aus_bestand(stellen)  # der Bestand der Anlage, fuer Tests und Werkzeuge (ohne anlage.py OHNE_BESTAND)
QUELLEN, VORLAGEN = BESTAND.quellen, BESTAND.vorlagen
HANDY, KALENDER, NAMEN = BESTAND.handy, BESTAND.kalender, BESTAND.namen
SPEICHER_SCHLUESSEL = "foxhome.meldungen"
SPEICHER_VERZOEGERUNG_S = 10
GESPEICHERT = ("merker", "seit_ladung", "waechter_merker", "reicht_tage", "pro_tag", "restladezeit", "erreicht_um")
# Bis Stufe 2d, Schritt 8 (10.12.2026) standen hier die Fenster und Grenzen des Vergleichs (Paare binnen 5 s, Abweichungen nach 15 s,
# Werte der Vorlagen 2 s spaeter, die Kontexte der Ausloesungen, der Wettlauf beim Start, live 03.12.2026).
MERKEN_MAX = 2000  # so viele Aufrufe des Kerns merkt sich Baustein 2 (aufrufe_kern, fuer die Pruefungen)
NICHT_DA = ("unavailable", "unknown")
LESER = "2"  # Name dieses Bausteins in der Tafel der Quellenweiche
WEICHE_WARTEN_S = 60.0  # so lange wartet der Start uebernommen auf die Erzeuger der Quellenweiche; danach beginnt er ohne sie


def _ts(zeit) -> float:
    return zeit.timestamp() if isinstance(zeit, datetime) else float(zeit)


def _iso_kalender(wert) -> str:
    """Wie calendar.get_events Beginn und Ende ausgibt: isoformat der Zeit (oder des Tages)."""
    return wert.isoformat() if isinstance(wert, (datetime, date)) else str(wert)


class MeldungenSchatten:
    """Haelt den Zustand des Kerns, gibt ihm die Ereignisse und weckt sich zum naechsten Termin (bis Stufe 2d, Schritt 8 verglich er
    dazu mit HA)."""

    def __init__(self, hass: HomeAssistant, ausfuehrer=None, weiche=None) -> None:
        self.hass = hass
        # Seit Stufe 2d, Schritt 8 (10.12.2026) immer uebernommen (bis dahin der Schalter "FOXcar uebernehmen"): fest, denn die Huelle
        # Erzeuger2 und die Quellenweiche lesen es, und der Speicher haelt die Kennung
        self.uebernommen = True
        self.ausfuehrer = ausfuehrer
        self.stellen = stellen(bestand.von(ausfuehrer))  # Stufe 4c, dritter Teil: was sie lesen, aus dem Haushalt der Einrichtung
        # Quellenweiche (Teil 0, 03.12.2026; bis Stufe 2d, Schritt 8 nur uebernommen, im Schatten las er, was sein Gegenstueck in HA las)
        self.weiche = weiche
        self.gebunden: Dict[str, Tuple[str, str]] = {}  # Rolle -> (Erzeuger, Wert), gelesen im Prozess; gesetzt beim Anmelden
        self.einstellungen = None  # Stufe 5c1: holt FOXhomes Einstellungen des Autos (foxcar_einstellungen.py), spaet gebunden
        self.weiche_fehler: Optional[str] = None
        self._warten_ab: Optional[Callable[[], None]] = None
        self._wartet = False  # der Start wartet auf die Erzeuger (bis sie bereit sind, WEICHE_WARTEN_S oder zum Entladen)
        self.werte_zuhoerer: List[Callable[[], None]] = []
        self._speicher = Store(hass, 1, SPEICHER_SCHLUESSEL)
        self._gespeichert: Optional[tuple] = None
        self._werte: tuple = ()
        self.z: Optional[M.Zustand] = None
        self.bereit = False
        self.gestartet_ts: Optional[float] = None
        self.fehler: Optional[str] = None
        self.fahrten: Tuple[M.Fahrt, ...] = ()
        self.fahrten_fehler: Optional[str] = None
        self.gefolgt: Optional[dict] = None
        self.aufrufe_kern: List[tuple] = []  # (zeit, teil, art, ziel, inhalt), hoechstens MERKEN_MAX
        self._rolle = {eid: rolle for rolle, eid in self.stellen.quellen.items() if eid}
        self._wecker_ab: Optional[Callable[[], None]] = None
        self._wecker_ts: Optional[float] = None
        self._liest = False
        self._wartend: List[Tuple[M.Ereignis, float]] = []
        # Teil 4 (04.12.2026)
        self.stand_zuhoerer: List[Callable[[], None]] = []  # der Stand ist geladen (z gesetzt): die Huelle Erzeuger2 wartet darauf
        self._neu_geladen = False  # beim Anmelden lief HA schon (Umschalten, Neuladen): fuer HA ist das kein Start
        self._ha_start_ts: Optional[float] = None  # wann HA startete (EVENT_HOMEASSISTANT_START): da rechnete es seine Vorlagen

    # ------------------------------------------------------------------------------------------------------------------
    def anmelden(self) -> List[Callable[[], None]]:
        """Hoert auf Quellen und die volle Minute (bis Stufe 2d, Schritt 8 auch auf die Vorlagen von HA, Ausloesungen und Dienstaufrufe,
        fuer den Vergleich; bis Stufe 5c2b auf die Helfer). Mit der Quellenweiche hoert er auf die gebundenen Rollen beim Erzeuger statt
        bei HA."""
        self.gebunden = self.weiche.gebunden(LESER) if self.weiche is not None else {}
        self._neu_geladen = self.hass.state is CoreState.running
        ab = [
            async_track_state_change_event(self.hass, [eid for rolle, eid in self.stellen.quellen.items()
                                                       if rolle not in self.gebunden and eid], self._quelle),
            async_track_utc_time_change(self.hass, self._minute, second=0),
            async_at_start(self.hass, self._ha_beginnt),
            async_at_started(self.hass, self._start),
        ]
        if self.gebunden:
            ab.append(self.weiche.abonnieren(LESER, self._erzeugt))
        ab.append(self._wecker_aus)
        ab.append(self._warten_aus)
        return ab

    def _wecker_aus(self) -> None:
        if self._wecker_ab is not None:
            self._wecker_ab()
        self._wecker_ab = None
        self._wecker_ts = None

    def _warten_aus(self) -> None:
        """Wenn die Erzeuger bereit sind und beim Entladen: der Wecker fuer das Warten ab, und kein Start mehr aus dem Warten."""
        self._wartet = False
        if self._warten_ab is not None:
            self._warten_ab()
        self._warten_ab = None

    # ------------------------------------------------------------------------------------------------------------------
    def quellen(self, jetzt: float) -> M.Quellen:
        return M.Quellen(jetzt=jetzt, fahrten=self.fahrten, namen=self.stellen.namen,
                         **{rolle: self._lesen(rolle, eid) for rolle, eid in self.stellen.quellen.items()})

    def _lesen(self, rolle: str, eid: Optional[str]):
        """Eine Rolle: gebunden (Quellenweiche) beim Erzeuger im Prozess, sonst bei HA; eine Rolle nur im Prozess ohne Erzeuger: None."""
        if rolle in self.gebunden:
            return self.weiche.wert(*self.gebunden[rolle])
        return wert_aus(self.hass.states.get(eid)) if eid else None

    def zustand_ohne_speicher(self) -> M.Zustand:
        """Ohne eigenen Speicher: die Vorgaben des Kerns (Stufe 5c2b; bis dahin der Stand von HAs Helfern) und der Stand der beiden
        Vorlagen von HA; danach rechnet der Kern selbst."""
        # seit Stufe 6f: ohne Vorlage (ein neues Auto hat keine) wie ohne Zustand
        erreicht, rest = (self.hass.states.get(eid) if eid else None
                          for eid in (self.stellen.vorlagen["erreicht_um"], self.stellen.vorlagen["restladezeit"]))
        e = None if erreicht is None else str(erreicht.state)
        return M.Zustand(restladezeit=None if rest is None else str(rest.state), erreicht_um=e,
                         erreicht_mit_zeit=e is not None and e not in NICHT_DA)

    def zustand_aus_speicher(self, felder: dict) -> M.Zustand:
        # seit Stufe 4c, drittem Teil, eine Methode; seit Stufe 5c2b ueber FELDER (bis dahin die Helfer in den Stellen des Haushalts)
        werte = {feld: ("" if felder.get(feld) is None else str(felder.get(feld))) for feld in TEXTHELFER}
        werte.update({feld: M.zahl(felder.get(feld)) for feld in FELDER if feld not in TEXTHELFER})
        e = felder.get("erreicht_um")
        return M.Zustand(restladezeit=felder.get("restladezeit"), erreicht_um=e,
                         erreicht_mit_zeit=e is not None and e not in NICHT_DA, **werte)

    def _felder(self) -> dict:
        return {feld: getattr(self.z, feld) for feld in GESPEICHERT}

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
        if self.z is not None:
            await self._speicher.async_save(self._daten())

    def werte(self) -> tuple:
        z = self.z
        if z is None or not self.bereit:
            return (False,)
        return (True, z.restladezeit, z.erreicht_um, z.reicht_tage, z.pro_tag, z.seit_ladung)

    def _werte_melden(self) -> None:
        jetzt = self.werte()
        if jetzt == self._werte:
            return
        self._werte = jetzt
        for melden in list(self.werte_zuhoerer):
            melden()

    # ------------------------------------------------------------------------------------------------------------------
    @callback
    def _ha_beginnt(self, _hass=None) -> None:
        self._ha_start_ts = datetime.now(timezone.utc).timestamp()

    @callback
    def _start(self, _hass=None) -> None:
        self.hass.async_create_task(self._starten())

    async def _starten(self) -> None:
        gespeichert = await self._speicher.async_load()
        felder = gespeichert.get("felder") if isinstance(gespeichert, dict) else None
        # Mit dem eigenen Speicher; ohne ihn (erster Start) mit den Vorgaben und HAs Vorlagen (bis Stufe 5c2b mit HAs Helfern). Bis
        # Stufe 2d, Schritt 8 nur uebernommen, ausgeschaltet mit HAs Helfern, auch nach einer Uebernahme (seit Stufe 2d, Schritt 5)
        if felder:
            self.z = self.zustand_aus_speicher(felder)
        else:
            self.z = self.zustand_ohne_speicher()
        for melden in list(self.stand_zuhoerer):  # Teil 4: die Huelle Erzeuger2 (3a wartet auf den Merkzettel seit der letzten Ladung)
            try:
                melden()
            except Exception as err:  # noqa: BLE001 - ein Fehler beim Wartenden darf den Start von 2 nicht aufhalten
                _LOGGER.warning("FOXhome Meldungen: Stand geladen, ein Wartender warf %s: %s", type(err).__name__, err)
        if self.gebunden and not self.weiche.bereit(LESER):
            # Quellenweiche: erst wenn die Erzeuger ihre Werte haben (in HA stehen die Vorlagen vor dem Start der Automationen)
            self._wartet = True
            self._warten_ab = async_call_later(self.hass, WEICHE_WARTEN_S, self._nicht_mehr_warten)
            self.weiche.wenn_bereit(LESER, self._erzeuger_bereit)
            return
        self._bereit_machen()

    def _bereit_machen(self) -> None:
        jetzt = datetime.now(timezone.utc).timestamp()
        self.bereit = True
        self.gestartet_ts = jetzt
        ereignis = M.Ereignis("neu_geladen") if self._neu_geladen else M.Ereignis("start", vorlagen_um=self._vorlagen_um())
        self._mit_fahrtenbuch(ereignis, jetzt)
        self._speichern_wenn_anders(sofort=True)

    def _vorlagen_um(self) -> Optional[float]:
        """Teil 4 (Fund 4): wann HA die beiden Vorlagen zuletzt rechnete, beim Start (EVENT_HOMEASSISTANT_START) oder beim letzten Wechsel
        einer ihrer Quellen danach (last_updated, auch nur Attribute). Gebundene Rollen (Quellenweiche) zaehlen nicht: was der Erzeuger
        beim eigenen Start liefert, stand in HA schon beim Start da."""
        if self._ha_start_ts is None:
            return None
        t = self._ha_start_ts
        for rolle in M.QUELLEN_DER_VORLAGEN:
            # seit Stufe 6f: eine Rolle ohne Entitaet (nur im Prozess, ohne Quellenweiche) schlaegt es nicht nach, wie _lesen
            eid = self.stellen.quellen[rolle]
            z = None if rolle in self.gebunden or not eid else self.hass.states.get(eid)
            if z is not None and getattr(z, "last_updated", None) is not None:
                t = max(t, _ts(z.last_updated))
        return t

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
        self.weiche_fehler = f"Erzeuger nach {WEICHE_WARTEN_S:.0f} s nicht bereit, Start ohne ihre Werte"
        _LOGGER.warning("FOXhome Meldungen: Quellenweiche, %s", self.weiche_fehler)
        self._bereit_machen()

    @callback
    def _erzeugt(self, rolle: str, alt, neu, jetzt: float) -> None:
        """Quellenweiche: ein Wechsel beim Erzeuger im Prozess, wie heute der Wechsel der alten Entitaet in HA (Rolle, alter und neuer
        Wert, Zeit des Wechsels). Der Erzeuger meldet je Wert nur einen geaenderten Text, wie HA je Entitaet; die beiden alten Vorlagen
        tragen nur feste Attribute (Einheit, Klasse, Name; auf der Anlage am 03.12.2026 nachgesehen), einen Wechsel nur der Attribute
        gab es bei ihnen also nicht."""
        if not self.bereit:
            return
        self._ereignis(M.Ereignis("wechsel", rolle, alt, neu), jetzt)

    @callback
    def _quelle(self, event) -> None:
        if not self.bereit:
            return
        d = event.data
        alt, neu = d.get("old_state"), d.get("new_state")
        rolle = self._rolle[d["entity_id"]]
        nur_attribute = alt is not None and neu is not None and alt.state == neu.state and alt.last_changed == neu.last_changed
        if nur_attribute and rolle not in M.QUELLEN_DER_VORLAGEN:
            return  # nur die Vorlagen rechnen bei neuen Attributen neu; die Ausloeser der Automationen nicht
        self._ereignis(M.Ereignis("wechsel", rolle, wert_aus(alt), wert_aus(neu)), self._zeit(event))

    # Bis Stufe 5c2b (12.12.2026) stand hier _helfer: ein Helfer von HA, den jemand von Hand schrieb, kam als "helfer" in den Kern (bis
    # Stufe 2d, Schritt 8 nur ausserhalb der 5 Automationen, Kontextfilter). Der Kern kennt das Ereignis weiter (tests/test_meldungen.py).

    @callback
    def _minute(self, jetzt) -> None:
        if not self.bereit:
            return
        t = _ts(jetzt)
        if ortszeit(t).minute % 10 == 0:
            self._mit_fahrtenbuch(M.Ereignis("minute"), t)
        else:
            self._ereignis(M.Ereignis("minute"), t)

    @callback
    def _termin(self, jetzt) -> None:
        self._wecker_ab = None
        self._wecker_ts = None
        if self.bereit:
            termin = M.naechster_termin(self.z) if self.z is not None else None
            self._ereignis(M.Ereignis("zeit"), max(_ts(jetzt), termin if termin is not None else 0.0))

    @staticmethod
    def _zeit(event) -> float:
        zeit = getattr(event, "time_fired", None)
        return _ts(zeit) if zeit is not None else datetime.now(timezone.utc).timestamp()

    # ------------------------------------------------------------------------------------------------------------------
    def _mit_fahrtenbuch(self, ereignis: M.Ereignis, jetzt: float) -> None:
        """Vor der Reserve das Fahrtenbuch lesen; was inzwischen kommt, wartet und laeuft danach in seiner Reihenfolge."""
        self._wartend.append((ereignis, jetzt))
        if self._liest:
            return
        self._liest = True
        self.hass.async_create_task(self._lesen_und_weiter(jetzt))

    async def _lesen_und_weiter(self, jetzt: float) -> None:
        try:
            await self._fahrtenbuch_lesen(jetzt)
        finally:
            self._liest = False
            wartend, self._wartend = self._wartend, []
            for ereignis, t in wartend:
                self._schritt(ereignis, t)

    async def _fahrtenbuch_lesen(self, jetzt: float) -> None:
        if not self.stellen.kalender:
            # seit Stufe 6f: ohne Kalender in der Einrichtung keine Fahrten, und das ist kein Fehler ("reicht noch" und "pro Tag" leer)
            self.fahrten, self.fahrten_fehler = (), None
            return
        komponente = self.hass.data.get("calendar")
        entitaet = komponente.get_entity(self.stellen.kalender) if komponente is not None and hasattr(komponente, "get_entity") else None
        if entitaet is None:
            self.fahrten_fehler = f"{self.stellen.kalender} nicht gefunden"
            return
        von = datetime.fromtimestamp(jetzt - 15 * 86400, tz=timezone.utc).astimezone(ortszeit(jetzt).tzinfo)
        bis = datetime.fromtimestamp(jetzt + 120, tz=timezone.utc).astimezone(ortszeit(jetzt).tzinfo)
        try:
            eintraege = await entitaet.async_get_events(self.hass, von, bis)
        except Exception as err:  # noqa: BLE001 - ein Lesefehler darf Home Assistant nicht stoeren
            self.fahrten_fehler = f"{type(err).__name__}: {err}"
            return
        self.fahrten = tuple(M.Fahrt(_iso_kalender(e.start), _iso_kalender(e.end), getattr(e, "description", None) or "")
                             for e in eintraege)
        self.fahrten_fehler = None

    def _ereignis(self, ereignis: M.Ereignis, jetzt: float) -> None:
        if self._liest:
            self._wartend.append((ereignis, jetzt))
            return
        self._schritt(ereignis, jetzt)

    def _schritt(self, ereignis: M.Ereignis, jetzt: float) -> None:
        if self.z is None:
            return
        try:
            ergebnis = M.schritt(self.z, self.quellen(jetzt), ereignis)
        except Exception as err:  # noqa: BLE001 - ein Rechenfehler darf Home Assistant nicht stoeren
            self.fehler = f"{type(err).__name__}: {err}"
            _LOGGER.warning("FOXhome Meldungen-Schatten: %s bei %s", self.fehler, ereignis.art)
            return
        self.z = ergebnis.zustand
        self.fehler = None
        for a in ergebnis.aufrufe:
            self.aufrufe_kern.append((a.zeit, a.quelle, a.art, a.ziel, a.inhalt))
        del self.aufrufe_kern[:-MERKEN_MAX]
        self._ausfuehren(ergebnis.aufrufe)
        self._wecker()
        self._werte_melden()
        self._speichern_wenn_anders()

    def _ausfuehren(self, aufrufe) -> None:
        """Meldungen schicken, den Waechter daheim ausschalten (bis Stufe 2d, Schritt 8 nur uebernommen; im Schatten verglich er die
        Aufrufe mit denen der 5 Automationen). Helferwerte bleiben in FOXhome."""
        if self.ausfuehrer is None:
            return
        for a in aufrufe:
            if a.art == "melden":
                self.ausfuehrer.melden(a.inhalt)
            elif a.art == "ausschalten" and a.ziel == "waechter":
                # Stufe 5c1: der Waechter ist FOXhomes eigene Einstellung (switch.foxcar_waechter): im Prozess aus, als eigener Schritt.
                # Bis 5c2b schaltete ohne Einstellungen der Ausfuehrer HAs Helfer aus; seitdem ist der Helfer kein Ziel mehr (es gibt die
                # Einstellungen, sobald es ein Auto gibt, und ohne Auto keinen Baustein 2)
                e = self.einstellungen() if self.einstellungen is not None else None
                if e is not None:
                    e.setzen("waechter", False, eigen=True)
                else:
                    _LOGGER.warning("FOXhome Meldungen: der Waechter soll aus, aber es gibt keine Einstellungen des Autos")

    def _wecker(self) -> None:
        termin = M.naechster_termin(self.z)
        if termin == self._wecker_ts:
            return
        self._wecker_aus()
        if termin is not None:
            self._wecker_ab = async_track_point_in_utc_time(self.hass, self._termin, datetime.fromtimestamp(termin, tz=timezone.utc))
            self._wecker_ts = termin
