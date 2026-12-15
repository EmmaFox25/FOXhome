"""FOXcar Box stellen: schritt(zustand, quellen, ereignis) -> ergebnis. Eine reine Rechnung ohne Home Assistant.

Baustein 3b des Umzugs der Auto-Logik nach FOXhome (Plan docs/baustein3b_foxwallbox_plan_2026-11-30.md, angenommen am 30.11.2026).
Nachgebaut ist FOXcores Stellweg zur Box (FOXwallbox, custom_components/foxcore/ha_foxwallbox.py), eins zu eins, auch dort,
wo heute etwas offen ist (Plan, Abschnitt "Bekannt, aber nicht Teil des Umzugs"; auch Automationen zaehlen
als von Hand). Vorlage ist die Uebergabe des Wallbox-Chats; dort
stehen die Regeln im Wortlaut, hier bei jeder Regel ihr Datum. Die Funktionen tragen den Namen ihres Vorbilds in FOXcore.

Ereignisse, wie FOXcore sie hat:
  start      die Modulinstanz entsteht (Start von HA): nur lesen, bis ein Mensch stellt (24.09.: "nur abfragen nichts schalten")
  takt       der 30-s-Takt (async_update) und jede Auffrischung nach einer Bedienung: erste Lesung, Nachzug, Statuswort
  wechsel    der Lauscher an Steckerstatus und Transaktion (29.10.): Einstecken, Abstecken, Ladebeginn, Pausewache planen
  zeit       die Pausewache ist faellig (10 s)
  laden, leistung, beenden, notaus, phase   die Bedienung (Schalter, Schieber, Knopf, Phasenwahl, Dienst) mit ihrer Quelle

Heraus kommen die Aufrufe an HA und an die Box als Daten (`Aufruf`), die Belege (`Beleg`, wie das Ereignis foxcore_wallbox_stellbefehl)
und das Statuswort im Zustand. Der Ausgang eines Aufrufs (angenommen, Zeitablauf, Fehler) aendert nur die Belege und zwei Merker der
Anzeige, nie die folgenden Aufrufe. Er kommt als `Ereignis.ausgaenge` herein: wer ausfuehrt, rechnet den Schritt nach jedem Aufruf mit
dem bekannten Ausgang neu (`durchrechnen`), so stehen in den Belegen die wahren Ergebnisse.

Nicht nachgebaut, so entschieden oder ohne Wirkung im echten Betrieb:
  - der Simulationszweig: er gehoert zu FOXevvc, das nicht umzieht (Plan: "FOXevvc steuert nichts"); FOXcore laeuft im echten Betrieb
  - die Kartenleser-Bruecke (Plan Punkt 4) und der Freigabe-Schalter (im echten Betrieb nur eine Fehlermeldung, die Freigabe folgt
    dem Stecker, 29.10.)
  - die einmalige Umstellung alter Sollwerte aufs 230-V-Raster (29.10.) und die Felder, die nur die Karte zeigt
Ereignisse kommen nacheinander: was in FOXcore zwischen zwei await geschieht (ein Lauscher waehrend eines Aufrufs), rechnet der Kern
danach. Ein Aufruf an die Freigabe-Anzeige (input_boolean) gilt als ausgefuehrt; er steht danach auf dem neuen Wert, wie in HA.

Anders als FOXcore (09.12.2026, Fehler beim Neustart behoben; FOXcore ist seit S8 aus): Steht die Box bei der ersten Lesung
nach dem Start auf SuspendedEV, zeigt sie nicht, ob die 0-W-Grenze einer Pause gilt oder das Auto selbst pausiert. FOXcore nahm dann
immer Start. Nach einer Pause stand der Schalter so auf an, und der Ladeplan schaltete in dieser Ladung nicht mehr ein (Neustart am
08.12.2026 um 12:57). Jetzt gilt dort der letzte Befehl Start/Pause derselben Ladung aus dem Stellbuch (`letzter_wunsch`; die
Integration liest ihn beim Start in `Zustand.vorher`), solange seit dem Start niemand gestellt hat; sonst FOXcores Regel.

Nicht geraetespezifisch (Regel 18.09.): Die Namen der Entitaeten setzt die Integration (`Namen`).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Tuple

from .wallbox import lieferbar_w

# Steckerstatus, wie FOXcore ihn vergleicht: kleingeschrieben, ohne Leerzeichen
ANGESTECKT = ("preparing", "charging", "suspendedevse", "suspendedev", "finishing")
WOERTER = {
    "available": "Frei",
    "preparing": "Angesteckt",
    "charging": "Laedt",
    "suspendedevse": "Bereit",
    "suspendedev": "Fahrzeug pausiert",
    "finishing": "Beendet",
    "faulted": "Stoerung",
    "unavailable": "Nicht verfuegbar",
}
NICHT_DA = ("unavailable", "unknown")

# Belege (Stellbuch): Weg, Ergebnis, Quelle. "abgesetzt" ist nicht "angenommen" (08.11.).
OCPP, REST, KEINER = "ocpp", "rest", "keiner"
ABGESETZT = "abgesetzt"
KEINE_TX = "keine_transaktion"
VERWEIGERT = "verweigert"
FEHLGESCHLAGEN = "fehlgeschlagen"
OHNE_GEGENSTAND = "ohne_gegenstand"
HAND, KARTE, DIENST, TAKT, NACHZUG, EINSTECKEN = "hand", "karte", "dienst", "tick", "nachzug", "einstecken"
MENSCH = (HAND, DIENST, KARTE, EINSTECKEN)  # heben die Lesesperre nach dem Start auf; Automationen kommen als "hand" (eins zu eins)

# Ausgang eines Aufrufs (Ereignis.ausgaenge); fehlt einer, gilt OK
OK, NEIN, ZEITABLAUF = "ok", "nein", "zeitablauf"
FEHLER = "fehler:"  # "fehler:<Typ>: <Meldung>", wie Python die Ausnahme nennt
AUFRUF_FRIST_S = 15.0

PAUSEWACHE_S = 10.0  # Nachschau 10 s nach Ladebeginn bei Pause (29.10.)
PAUSEWACHE_VERSUCHE = 3
PROFIL_KENNUNG = 3001  # TxProfile in die offene Ladung, nie dauerhaft (EEPROM nicht belasten)
PROFIL_STAPEL = 1
VOLL_W = 11000.0  # ohne Vorgabe volle Leistung
MIN_STUFE_W = 1380.0  # kleinste lieferbare Stufe; ein kleinerer Sollwert wird im Takt angehoben
EINPHASIG_BIS_W = 3680.0  # Handwert: bis 3680 W einphasig, ab 4140 W dreiphasig (29.10.)
PHASE_PUFFER_W = 500.0  # automatische Quellen: Phasenwechsel erst 500 W hinter der Grenze
PHASE_EIN, PHASE_DREI = "onePhase", "threePhase"
WATT_WOERTER = frozenset({"power", "w", "watt", "watts"})
AMPERE_WOERTER = frozenset({"current", "a", "amp", "amps", "ampere", "amperes"})

# Nachzug (genau einmal je Ladung)
JA = "nachziehen"
GESCHLOSSEN = "keine_transaktion"


# --------------------------------------------------------------------------------------------------------------
# Eingaben, Zustand, Ergebnis
# --------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Namen:
    """Was in Aufrufen und Belegen beim Namen steht; die Integration setzt es (im Kern steht keine Entitaet, Regel 18.09.)."""

    laden_schalter: str = ""  # ocpp-Ladeschalter: an = RemoteStart, aus = RemoteStop
    verfuegbar_schalter: str = ""  # ocpp-Verfuegbarkeit: aus = ChangeAvailability Inoperative
    freigabe: str = ""  # Anzeige der Freigabe (input_boolean), folgt dem Stecker
    geraet: str = ""  # ocpp-Geraet (devid) fuer das Leistungsprofil
    praefix: str = ""  # Praefix der ocpp-Sensoren (steht im Hinweis zu den Merkmalen)
    wunsch_schalter: str = ""  # der eigene Schalter Start/Pause (steht in den Hinweisen der Belege)
    wer: str = "FOXhome"  # wer stellt (steht in den Hinweisen der Belege)
    einheit_vorgabe: str = "Power"  # gilt, solange die Box ihre Einheit nicht gemeldet hat


@dataclass(frozen=True)
class Quellen:
    """Was die Rechnung liest, als roher Zustand wie in HA. Fehlt eine Entitaet, steht None."""

    jetzt: float
    status: Optional[str] = None  # Steckerstatus der Box (ocpp status_connector)
    transaktion: Optional[str] = None  # Nummer der offenen Ladung (ocpp transaction_id), "0" = keine
    freigabe: Optional[str] = None  # Anzeige der Freigabe
    laden_schalter: Optional[str] = None  # Zustand des ocpp-Ladeschalters (nur: da, verbunden?)
    verfuegbar_schalter: Optional[str] = None  # Zustand der ocpp-Verfuegbarkeit
    einheit: Optional[str] = None  # Einheit der Grenzen, wie die Box sie gemeldet hat (Attribut der Konfig-Antwort)
    einheit_stempel: Optional[str] = None  # Zeit dieser Antwort (Zustand des Sensors)
    merkmale: Optional[str] = None  # Merkmale der Box (ocpp features): ohne SMART lehnt sie Profile vermutlich ab
    dienst_da: bool = True  # gibt es den Dienst fuer das Leistungsprofil (ocpp geladen)
    phase_soll: Optional[str] = None  # beim Takt: angeforderte Phase laut lokaler Schnittstelle der Box (None: nicht erreicht)
    namen: Namen = Namen()


@dataclass(frozen=True)
class Zustand:
    # Einstellungen (heute in FOXcores Optionen): ueberstehen den Start von HA
    sollwert_w: float = 4200.0
    notaus: bool = False
    notaus_seit: float = 0.0
    # Die Modulinstanz: entsteht mit jedem Start neu
    anlauf: bool = True  # nach dem Start nur lesen, bis ein Mensch stellt (startup_read_only)
    anlauf_seit: float = 0.0
    laden: bool = False  # der Wunsch Start/Pause
    hergeleitet: bool = False  # erste Lesung nach dem Start erledigt
    vorher: Optional[Tuple[int, bool]] = None  # letzter Befehl vor dem Start laut Stellbuch: (Transaktion, Start); fuer die erste Lesung
    erste_lesung: str = ""  # woher die erste Lesung Start/Pause nahm: "Box", "Stellbuch" oder "ohne Ladung" (Anzeige)
    geladen_tx: Optional[int] = None  # in dieser Ladung schon geladen: "Pausiert" statt "Bereit"
    nachzug_tx: Optional[int] = None
    tx_gelesen: bool = False
    nachzug_gemeldet: str = ""
    grenze_tx: Optional[int] = None  # Anzeige: fuer diese Ladung ging eine Grenze hinaus
    pausewache_bis: Optional[float] = None
    pausewache_tx: Optional[int] = None
    pausewache_zahl: int = 0
    phase_angefordert: Optional[str] = None  # vom letzten Takt; gegen sie rechnet der naechste Stellbefehl die Phase
    phase_wunsch: Optional[str] = None  # Anzeige: zuletzt angenommene Umschaltung
    wort: Optional[str] = None  # Statuswort, im Takt gerechnet
    kennung: str = ""  # Vorgaenge heissen <kennung>-v<n>; die Integration waehlt die Kennung je Start
    vorgang_nr: int = 0


@dataclass(frozen=True)
class Ereignis:
    art: str  # start, takt, wechsel, zeit, laden, leistung, beenden, notaus, phase
    rolle: str = ""  # bei "wechsel": status oder transaktion
    alt: Optional[str] = None  # bei "wechsel": voriger Zustand (None: es gab keinen)
    neu: Optional[str] = None
    wert: Any = None  # laden, notaus: an/aus; leistung: Watt; phase: Wert der Schnittstelle; start: Kennung der Vorgaenge
    von: str = HAND  # wer bedient (Quelle im Beleg): hand, karte, dienst
    ausgaenge: Tuple[str, ...] = ()  # Ausgang der Aufrufe dieses Schritts, der Reihe nach


@dataclass(frozen=True)
class Aufruf:
    """Ein Aufruf, wie FOXcore ihn macht: ein Dienst in HA, oder an die lokale Schnittstelle der Box (domain "rest")."""

    zeit: float
    ziel: str  # profil, laden_schalter, verfuegbar_schalter, freigabe, phase
    domain: str
    dienst: str
    daten: str  # JSON

    @property
    def inhalt(self) -> Dict[str, Any]:
        return json.loads(self.daten)


@dataclass(frozen=True)
class Beleg:
    """Eine Zeile im Stellbuch, Feld fuer Feld wie FOXcores Ereignis foxcore_wallbox_stellbefehl."""

    zeit: float
    wunsch_laden: Optional[str]
    wunsch_watt: Optional[float]
    wunsch_phase: Optional[str]
    weg: str
    ergebnis: str
    quelle: str
    grund: Optional[str]
    vorgang: str
    box_status: Optional[str]
    box_transaktion: int

    def als_ereignis(self) -> Dict[str, Any]:
        return {
            "at_utc": datetime.fromtimestamp(self.zeit, timezone.utc).isoformat(),
            "wunsch_laden": self.wunsch_laden,
            "wunsch_watt": self.wunsch_watt,
            "wunsch_phase": self.wunsch_phase,
            "weg": self.weg,
            "ergebnis": self.ergebnis,
            "quelle": self.quelle,
            "grund": self.grund,
            "vorgang": self.vorgang,
            "box_status": self.box_status,
            "box_transaktion": self.box_transaktion,
        }


@dataclass(frozen=True)
class Ergebnis:
    zustand: Zustand
    aufrufe: Tuple[Aufruf, ...] = ()
    belege: Tuple[Beleg, ...] = ()
    spur: Tuple[str, ...] = ()


# --------------------------------------------------------------------------------------------------------------
# Werte lesen wie FOXcore
# --------------------------------------------------------------------------------------------------------------
def _zahl(wert: Any) -> Optional[float]:
    """FOXcores _number: eine Zahl oder None (leer, unknown, unavailable, kein Zahlwert)."""
    try:
        if wert is None or wert in ("", "unknown", "unavailable"):
            return None
        return float(wert)
    except (TypeError, ValueError):
        return None


def transaktion_lesen(roh: Any) -> Optional[int]:
    """Die Transaktionsnummer, oder None: "0" heisst keine Ladung, None heisst "wir wissen es nicht" (25.09.)."""
    if roh in (None, "", "unknown", "unavailable"):
        return None
    try:
        return int(float(roh))
    except (TypeError, ValueError):
        return None


def _tx(q: Quellen) -> int:
    """Die Transaktionsnummer als Zahl; unlesbar zaehlt wie keine (FOXcores _transaction_id)."""
    return transaktion_lesen(q.transaktion) or 0


def box_zustand(q: Quellen) -> Tuple[Optional[str], int]:
    """Was jeder Beleg ueber die Box mitschreibt: Steckerstatus roh und Transaktion."""
    return (None if q.status is None else str(q.status), _tx(q))


def _norm(text: Any) -> str:
    return str(text or "").lower().replace(" ", "")


def _freigabe_lesbar(roh: Optional[str]) -> Optional[bool]:
    text = "" if roh is None else str(roh or "")
    return None if text in ("", "unavailable", "unknown") else text == "on"


def _woerter(einheit: Any) -> set:
    return {w.strip().lower() for w in str(einheit or "").replace(";", ",").split(",") if w.strip()}


def einheit_klartext(einheit: Any) -> str:
    woerter = _woerter(einheit)
    watt = bool(woerter & WATT_WOERTER)
    ampere = bool(woerter & AMPERE_WOERTER)
    if watt and ampere:
        return "Watt und Ampere"
    if watt:
        return "Watt"
    if ampere:
        return "Ampere"
    if not woerter:
        return "keine Angabe (ocpp deutet das als Ampere)"
    return "'%s' - kein bekanntes Einheitenwort (ocpp deutet das als Ampere)" % ", ".join(sorted(woerter))


def nimmt_watt(einheit: Any) -> bool:
    """Meldet die Box als Einheit nicht Power, geht kein Profil hinaus (ocpp rechnete still in Ampere um, 25.09.)."""
    return bool(_woerter(einheit) & WATT_WOERTER)


def einheit_beleg_text(einheit: Any, herkunft: str, stempel: Optional[str] = None) -> str:
    wort = einheit_klartext(einheit)
    if herkunft == "box":
        return "Einheit: %s laut box (Antwort von %s)" % (wort, stempel or "unbekanntem Zeitpunkt")
    return "Einheit: %s laut %s - die Box wurde in diesem Moment nicht gefragt" % (wort, herkunft)


def _einheit(q: Quellen) -> Tuple[str, str, Optional[str]]:
    """FOXcores box_rate_unit: was die Box gemeldet hat, sonst die Vorgabe."""
    if q.einheit not in (None, ""):
        roh = str(q.einheit_stempel or "").strip()
        return str(q.einheit), "box", (roh if roh and roh not in NICHT_DA else None)
    return (str(q.namen.einheit_vorgabe or "") or "Power"), "voreinstellung", None


def _smart_fehlt(q: Quellen) -> Optional[str]:
    roh = "" if q.merkmale is None else str(q.merkmale or "").strip()
    if not roh or roh in NICHT_DA or "smart" in roh.lower():
        return None
    return "sensor.%s_features meldet '%s', kein SMART" % (q.namen.praefix.split(".")[-1], roh)


def tx_profil(transaktion: int, watt: int) -> Dict[str, Any]:
    return {
        "chargingProfileId": PROFIL_KENNUNG,
        "stackLevel": PROFIL_STAPEL,
        "chargingProfilePurpose": "TxProfile",
        "chargingProfileKind": "Relative",
        "transactionId": int(transaktion),
        "chargingSchedule": {"chargingRateUnit": "W", "chargingSchedulePeriod": [{"startPeriod": 0, "limit": int(watt)}]},
    }


def status_wort(norm: str, roh: str, *, tx_offen: bool, laden: bool, schon_geladen: bool, notaus: bool) -> str:
    """Das Statuswort (sensor.foxwallbox_status); der Ladeplan fragt beim ersten "Bereit" nach "Frei" (3a, seit 08.12.2026 auch mit
    einem Wort dazwischen)."""
    if notaus:
        return "Not-Aus"
    if norm in ("preparing", "suspendedevse", "suspendedev") and tx_offen:
        if laden:
            return "Fahrzeug pausiert" if norm == "suspendedev" else "Startet"
        return "Pausiert" if schon_geladen else "Bereit"
    if norm in ("suspendedevse", "suspendedev") and not tx_offen:
        return "Angesteckt"
    return WOERTER.get(norm, roh or "Unbekannt")


def phase_fuer_handwert(watt: Any, aktuell: Optional[str]) -> Optional[str]:
    """Ein Handwert legt die Phase fest: bis 3680 W einphasig, ab 4140 W dreiphasig (29.10.). None: nichts umschalten."""
    ziel = lieferbar_w(_zahl(watt) or 0.0)
    if ziel <= 0:
        return None
    wunsch = PHASE_EIN if ziel <= EINPHASIG_BIS_W else PHASE_DREI
    return None if wunsch == aktuell else wunsch


def phase_fuer_leistung(watt: Any, aktuell: Optional[str]) -> Optional[str]:
    """Automatische Quellen: mit 500 W Puffer um die Grenze (FOXcores phase_for_power_w)."""
    zahl = _zahl(watt)
    if zahl is None:
        return None
    if aktuell == PHASE_EIN:
        return PHASE_DREI if zahl > EINPHASIG_BIS_W + PHASE_PUFFER_W else None
    if zahl < EINPHASIG_BIS_W - PHASE_PUFFER_W:
        return PHASE_EIN
    return None


def nachzug_pruefung(*, tx_jetzt: Optional[int], schon_gelesen: bool, nachgezogen_tx: Optional[int], freigabe: Optional[bool],
                     lieferbar: float, anlauf: bool, notaus: bool, laden: bool) -> str:
    """Geht die Grenze in diese Ladung? Genau einmal je Ladung, nie in eine Ladung, in die HA hineingestartet ist (24.09.)."""
    if tx_jetzt is None:
        return "unlesbar"
    if tx_jetzt <= 0:
        return GESCHLOSSEN
    if not schon_gelesen:
        return "erste_lesung"
    if nachgezogen_tx == tx_jetzt:
        return "schon_nachgezogen"
    if notaus:
        return "notaus"
    if anlauf:
        return "anlaufsperre"
    if not laden:
        return JA
    if freigabe is None:
        return "freigabe_unlesbar"
    if not freigabe:
        return "keine_freigabe"
    if float(lieferbar) <= 0:
        return "kein_sollwert"
    return JA


def abhilfe(verdikt: str, n: Namen) -> str:
    """Was im Beleg eines verweigerten Nachzugs als Abhilfe steht (FOXcores _NACHZUG_ABHILFE, mit den Namen dieser Anlage)."""
    texte = {
        "notaus": (
            "Der Not-Aus steht - %s stellt nichts (auch keine Leistungsgrenze). Wird er aufgehoben, waehrend die Ladung noch laeuft, "
            "kommt der Nachzug nach." % n.wer
        ),
        "anlaufsperre": (
            "Nach einem Neustart stellt %s von selbst nichts. Ein Handeingriff hebt die Sperre auf, danach "
            "kommt der Nachzug. Der billigste ist der SOLLWERT (Schieber 'Ladeleistung', auch derselbe Wert) - er fasst die laufende "
            "Ladung nicht an. Pause und Start (%s) heben die Sperre ebenfalls auf; die Ladung bleibt dabei offen (seit 29.10.2026 ist "
            "Pause eine 0-W-Grenze, kein Stopp)." % (n.wer, n.wunsch_schalter)
        ),
        "keine_freigabe": (
            "Die Ladefreigabe steht auf aus, obwohl eine Ladung offen ist - das kann ein Kartenstart an der Box sein, der vor der "
            "Freigabe beim Einstecken kam, und da greift %s nicht ein." % n.wer
        ),
        "freigabe_unlesbar": (
            "Der Freigabe-Helfer ist nicht lesbar (fehlt oder ist unavailable) - das ist KEIN 'nicht freigegeben'. "
            "Ohne gelesene Freigabe wird nichts gestellt."
        ),
        "kein_sollwert": (
            "Der gemerkte Sollwert liegt unter der kleinsten lieferbaren Stufe (1380 W seit 29.10.2026). Bei Start ginge damit keine "
            "Leistung raus - deshalb geht nichts raus."
        ),
        "erste_lesung": (
            "%s ist in eine LAUFENDE Ladung hineingestartet und stellt nach einem Neustart nichts nach - beim ersten "
            "Abfragezyklus gibt es keinen Uebergang, den jemand gesehen haette. Wer die Grenze fuer DIESE Ladung will, tippt den "
            "Sollwert einmal an (Schieber 'Ladeleistung', auch derselbe Wert): das ist ein Handeingriff, die Ladung laeuft dabei weiter, "
            "und die Grenze geht in die offene Transaktion. Pause und Start (%s) tun es AUCH, und die Ladung bleibt dabei offen. Eine "
            "Grenze, die %s VOR dem Neustart in diese Ladung gestellt hat, gilt ohnehin weiter: das TxProfile ueberlebt einen "
            "HA-Neustart (gemessen 29.10.2026)." % (n.wer, n.wunsch_schalter, n.wer)
        ),
    }
    return texte.get(verdikt, "")


ABHILFE_FAELLE = ("notaus", "anlaufsperre", "keine_freigabe", "freigabe_unlesbar", "kein_sollwert", "erste_lesung")
KERN_ERGEBNISSE = (ABGESETZT, KEINE_TX, VERWEIGERT, FEHLGESCHLAGEN, OHNE_GEGENSTAND)  # was der Kern als Ergebnis in einen Beleg schreibt


def letzter_wunsch(zeilen: Iterable[Mapping[str, Any]]) -> Optional[Tuple[int, bool]]:
    """Der letzte Befehl Start/Pause vor dem Start (Kopf der Datei, 09.12.2026), aus den Zeilen des Stellbuchs, neueste zuerst (wie
    Stellbuch.letzte): die juengste Zeile mit Wunsch "ein" oder "aus" in einer offenen Ladung, als (Transaktion, Start). Der Wunsch gilt
    auch, wenn die Box ihn nicht annahm, wie Start/Pause im Zustand. Es zaehlen nur Ergebnisse des Kerns: bei "verriegelt" (setzt die
    Integration) rechnete der Kern nicht, oder nichts ging hinaus. None: kein solcher Befehl."""
    for zeile in zeilen:
        wunsch = zeile.get("wunsch_laden")
        tx = transaktion_lesen(zeile.get("box_transaktion"))
        if wunsch in ("ein", "aus") and zeile.get("ergebnis") in KERN_ERGEBNISSE and tx is not None and tx > 0:
            return tx, wunsch == "ein"
    return None


# --------------------------------------------------------------------------------------------------------------
# Arbeitsstand eines Schritts
# --------------------------------------------------------------------------------------------------------------
class _Arbeit:
    def __init__(self, z: Zustand, q: Quellen, ausgaenge: Tuple[str, ...]):
        self.z = z
        self.q = q
        self.ausgaenge = ausgaenge
        self.aufrufe: List[Aufruf] = []
        self.belege: List[Beleg] = []
        self.spur: List[str] = []

    def ruf(self, ziel: str, domain: str, dienst: str, daten: Dict[str, Any]) -> str:
        """Ein Aufruf; zurueck kommt sein Ausgang. Die Freigabe-Anzeige steht danach auf dem neuen Wert (HA meldet ihn, bevor der
        blockierende Aufruf zurueckkehrt)."""
        nr = len(self.aufrufe)
        self.aufrufe.append(Aufruf(self.q.jetzt, ziel, domain, dienst, json.dumps(daten, separators=(",", ":"), ensure_ascii=False)))
        if ziel == "freigabe":
            self.q = replace(self.q, freigabe="on" if dienst == "turn_on" else "off")
        return self.ausgaenge[nr] if nr < len(self.ausgaenge) else OK

    def vorgang(self) -> str:
        nr = self.z.vorgang_nr + 1
        self.z = replace(self.z, vorgang_nr=nr)
        return "%s-v%d" % (self.z.kennung, nr)

    def beleg(self, *, weg: str, ergebnis: str, quelle: str, wunsch_laden: Optional[bool] = None, wunsch_watt: Optional[float] = None,
              wunsch_phase: Optional[str] = None, grund: Optional[str] = None, zustand: Optional[Tuple[Optional[str], int]] = None,
              vorgang: Optional[str] = None) -> None:
        status, tx = zustand if zustand is not None else box_zustand(self.q)
        self.belege.append(Beleg(
            self.q.jetzt,
            None if wunsch_laden is None else ("ein" if wunsch_laden else "aus"),
            None if wunsch_watt is None else round(float(wunsch_watt), 1),
            wunsch_phase or None, weg, ergebnis, quelle, grund, vorgang or "", status, tx))

    def mensch(self) -> None:
        """Ein Mensch hat gestellt: die Lesesperre nach dem Start ist erfuellt (note_human_command, 18.09./24.09.)."""
        if self.z.anlauf:
            self.notiere("Lesesperre nach dem Start aufgehoben")
        self.z = replace(self.z, anlauf=False)

    def notiere(self, text: str) -> None:
        self.spur.append("%s %s" % (datetime.fromtimestamp(self.q.jetzt, timezone.utc).strftime("%d.%m. %H:%M:%S"), text))


# --------------------------------------------------------------------------------------------------------------
# Stellen (async_drive) und die Wege zur Box
# --------------------------------------------------------------------------------------------------------------
def _schalten(w: _Arbeit, rolle: str, an: bool) -> Tuple[str, Optional[str]]:
    """Einen ocpp-Schalter stellen, blockierend (FOXcores _async_switch). Ein Aufruf an ein nicht verbundenes Ziel sendet keinen
    Frame und meldet keinen Fehler; deshalb steht dann "ohne_gegenstand" und der Zweifel im Beleg."""
    name = getattr(w.q.namen, rolle)
    if not name:
        return FEHLGESCHLAGEN, "kein Stellziel konfiguriert"
    zustand = getattr(w.q, rolle)
    if zustand is None:
        return FEHLGESCHLAGEN, "%s gibt es nicht" % name
    zweifel = None
    if str(zustand) in ("unavailable", "unknown", ""):
        zweifel = "%s ist %s - die ocpp-Integration sendet dann keinen Frame" % (name, zustand or "leer")
    ausgang = w.ruf(rolle, "switch", "turn_on" if an else "turn_off", {"entity_id": name})
    if ausgang == ZEITABLAUF:
        return FEHLGESCHLAGEN, ("Zeitablauf nach %g s - der Aufruf auf %s wurde abgebrochen. Ob die Box vorher noch einen Frame bekam, "
                                "bezeugt niemand." % (AUFRUF_FRIST_S, name))
    if ausgang.startswith(FEHLER):
        return FEHLGESCHLAGEN, ausgang[len(FEHLER):]
    return (OHNE_GEGENSTAND, zweifel) if zweifel else (ABGESETZT, None)


def _grenze(w: _Arbeit, transaktion: int, watt: float) -> Tuple[str, str, str]:
    """Das Leistungsprofil in die offene Ladung (FOXcores _async_tx_grenze): Weg, Ergebnis, Grund."""
    q, n = w.q, w.q.namen
    gesendet = int(watt)
    einheit, herkunft, stempel = _einheit(q)
    text = einheit_beleg_text(einheit, herkunft, stempel)
    if not nimmt_watt(einheit):
        return KEINER, VERWEIGERT, ("NICHT abgesetzt: das TxProfile ist in Watt, die Box nimmt Watt aber nicht an (%s). Sie wuerde das "
                                    "Profil ablehnen; %d W waeren bei 230 V und einer Phase %.1f A." % (text, gesendet, gesendet / 230.0))
    if not q.dienst_da:
        return KEINER, VERWEIGERT, ("NICHT abgesetzt: den Dienst ocpp.set_charge_rate gibt es nicht - die ocpp-Integration ist nicht "
                                    "geladen (%s)" % text)
    name = n.laden_schalter
    zustand = q.laden_schalter if name else None
    getrennt = zustand is None or str(zustand or "") in NICHT_DA
    smart = _smart_fehlt(q)
    ausgang = w.ruf("profil", "ocpp", "set_charge_rate",
                    {"devid": str(n.geraet), "conn_id": 1, "custom_profile": tx_profil(transaktion, gesendet)})
    if ausgang == ZEITABLAUF:
        return OCPP, FEHLGESCHLAGEN, ("Zeitablauf nach %g s: ocpp.set_charge_rate (TxProfile %d W, Transaktion %d) wurde abgebrochen "
                                      "(%s). Ob die Box das Profil noch bekam, bezeugt niemand." % (AUFRUF_FRIST_S, gesendet, transaktion,
                                                                                                     text))
    if ausgang.startswith(FEHLER):
        return OCPP, FEHLGESCHLAGEN, "NICHT abgesetzt: ocpp.set_charge_rate wirft %s (%s)" % (ausgang[len(FEHLER):], text)
    if getrennt:
        return OCPP, OHNE_GEGENSTAND, ("ohne Gegenstand: TxProfile %d W in Transaktion %d, aber %s ist %s - die Box ist nicht verbunden, "
                                       "und die ocpp-Integration sendet dann keinen Frame (%s)."
                                       % (gesendet, transaktion, name, "nicht vorhanden" if zustand is None else str(zustand), text))
    return OCPP, ABGESETZT, (
        "abgesetzt, Ergebnis unbekannt: TxProfile %d W in Transaktion %d (%s). Das Profil gilt nur fuer diese Ladung und verfaellt mit "
        "ihr - in der Box bleibt nichts Dauerhaftes. Ob die Box angenommen hat, bezeugt niemand (der Diensthandler gibt keinen "
        "Rueckgabewert heraus, ohne supports_response; eine Ablehnung steht als Warnung 'Custom SetChargingProfile rejected' im Log der "
        "ocpp-Integration).%s" % (gesendet, transaktion, text,
                                  " ACHTUNG: %s - die Box wird das Profil vermutlich ablehnen." % smart if smart else ""))


def _grenze_gesendet(w: _Arbeit, transaktion: Any) -> None:
    """Fuer diese Ladung ging eine Grenze hinaus (note_limit_sent); eine 0 oder eine unlesbare Nummer merkt sie nicht."""
    nummer = transaktion if isinstance(transaktion, int) else _zahl(transaktion)
    if nummer and int(nummer) > 0:
        w.z = replace(w.z, grenze_tx=int(nummer))


def _stellen(w: _Arbeit, laden: Optional[bool], watt: Optional[float], quelle: str, anlass: Optional[str] = None,
             phase_nachfuehren: bool = True) -> Optional[str]:
    """Der eine Stellweg zur Box (FOXcores async_drive). laden: True Start, False Pause (0 W in die offene Ladung, nie RemoteStop,
    29.10.), None nur die Leistung. Jede Vorgabe wird aufs Raster abgerundet; unter der kleinsten Stufe Pause statt Drosseln.
    Zurueck kommt der Grund, wenn nichts gestellt wurde."""
    n = w.q.namen
    gewuenscht = VOLL_W if watt is None else float(_zahl(watt) or 0.0)
    ziel_w = lieferbar_w(gewuenscht)

    def grund(text: Optional[str]) -> Optional[str]:
        if not anlass:
            return text
        return anlass if not text else "%s - %s" % (anlass, text)

    vorgang = w.vorgang()
    # Not-Aus sperrt jeden Start und jede Leistung; eine Pause geht durch
    if w.z.notaus and laden is not False:
        w.beleg(weg=KEINER, ergebnis=VERWEIGERT, quelle=quelle, wunsch_laden=laden, wunsch_watt=ziel_w, grund=grund("Not-Aus steht"),
                vorgang=vorgang)
        return "Not-Aus steht - nichts gestellt"
    # Erst hier hebt ein Handgriff die Lesesperre auf: ein Druck, den der Not-Aus verweigert, hebt sie nicht auf (24.09.)
    if quelle in MENSCH:
        w.mensch()
    if w.z.anlauf and quelle not in MENSCH:
        w.beleg(weg=KEINER, ergebnis=VERWEIGERT, quelle=quelle, wunsch_laden=laden, wunsch_watt=ziel_w,
                grund=grund("Anlauf: nach dem Start wird nur gelesen, nicht gestellt"), vorgang=vorgang)
        return "Anlauf - nach einem Neustart wird nur gelesen, nicht gestellt"
    if laden is None and not w.z.laden:
        w.beleg(weg=KEINER, ergebnis=OHNE_GEGENSTAND, quelle=quelle, wunsch_laden=None, wunsch_watt=ziel_w,
                grund=grund("gemerkt - Start/Pause steht auf Pause, die Leistung geht erst mit dem Start an die Box"), vorgang=vorgang)
        return "Pause - Leistung gemerkt"
    if laden is False or ziel_w <= 0:
        vor = box_zustand(w.q)
        tx = int(vor[1] or 0)
        if tx <= 0:
            weg, ergebnis, text = KEINER, OHNE_GEGENSTAND, "keine Ladung offen - nichts zu pausieren"
        else:
            weg, ergebnis, text = _grenze(w, tx, 0)
            if ergebnis == ABGESETZT:
                _grenze_gesendet(w, tx)
        w.beleg(weg=weg, ergebnis=ergebnis, quelle=quelle, wunsch_laden=False if laden is False else None, wunsch_watt=0.0,
                grund=grund(text), zustand=vor, vorgang=vorgang)
        if ergebnis == ABGESETZT:
            return None
        return "keine Ladung offen" if ergebnis == OHNE_GEGENSTAND else "Pause %s" % text
    if laden is True and _tx(w.q) == 0:
        vor = box_zustand(w.q)
        if _norm(vor[0]) not in ANGESTECKT:  # ohne Auto kein Start (29.10.)
            w.beleg(weg=KEINER, ergebnis=VERWEIGERT, quelle=quelle, wunsch_laden=True, wunsch_watt=ziel_w,
                    grund=grund("kein Auto angesteckt - Start erst nach dem Einstecken"), zustand=vor, vorgang=vorgang)
            return "kein Auto angesteckt"
    # Phase gegen die zuletzt angeforderte Lage (vom letzten Takt); der Nachzug bewegt sie nie (25.09.)
    aktuell = w.z.phase_angefordert
    if not phase_nachfuehren:
        phase = None
    elif quelle in MENSCH:
        phase = phase_fuer_handwert(ziel_w, aktuell)
    else:
        phase = phase_fuer_leistung(ziel_w, aktuell)
    gescheitert = None
    if phase:
        if w.ruf("phase", "rest", "phase", {"wert": phase}) == OK:
            w.z = replace(w.z, phase_wunsch=phase)
        else:
            gescheitert, phase = phase, None
    if gescheitert:
        w.beleg(weg=REST, ergebnis=FEHLGESCHLAGEN, quelle=quelle, wunsch_phase=gescheitert,
                grund=grund("Umschaltung auf %s nicht angenommen - auch der Wiederholversuch nicht" % gescheitert), vorgang=vorgang)
    elif phase:
        w.beleg(weg=REST, ergebnis=ABGESETZT, quelle=quelle, wunsch_phase=phase,
                grund=grund("Phasenumschaltung ueber die lokale Schnittstelle"), vorgang=vorgang)
    # Erst starten, dann die Grenze: ohne Ladung schriebe ocpp ein dauerhaftes Profil (16.08.)
    if laden is True and _tx(w.q) == 0:
        vor = box_zustand(w.q)
        ergebnis, zweifel = _schalten(w, "laden_schalter", True)
        text = ("RemoteStart auf %s: %s" % (n.laden_schalter, zweifel)) if zweifel else ("RemoteStart auf %s" % n.laden_schalter)
        w.beleg(weg=OCPP, ergebnis=ergebnis, quelle=quelle, wunsch_laden=True, wunsch_watt=ziel_w, grund=grund(text), zustand=vor,
                vorgang=vorgang)
    if _tx(w.q) == 0:
        w.beleg(weg=KEINER, ergebnis=KEINE_TX, quelle=quelle, wunsch_laden=laden, wunsch_watt=ziel_w,
                grund=grund("gemerkt, nicht gesendet - ohne offene Ladung gibt es keine Transaktion fuer ein TxProfile. Sobald die Box die "
                            "Ladung eroeffnet, geht die Grenze als TxProfile in genau diese Ladung (Nachzug)."), vorgang=vorgang)
        return "Keine Transaktion aktiv"
    vor = box_zustand(w.q)
    weg, ergebnis, text = _grenze(w, int(vor[1] or 0), int(ziel_w))
    if ergebnis == ABGESETZT:
        _grenze_gesendet(w, vor[1])
    w.beleg(weg=weg, ergebnis=ergebnis, quelle=quelle, wunsch_laden=laden, wunsch_watt=ziel_w, grund=grund(text), zustand=vor,
            vorgang=vorgang)
    return None if ergebnis == ABGESETZT else "Leistungsgrenze %s" % text


# --------------------------------------------------------------------------------------------------------------
# Stecker, Nachzug, Pausewache
# --------------------------------------------------------------------------------------------------------------
def _freigabe_anzeigen(w: _Arbeit, an: bool) -> None:
    """Die Freigabe folgt dem Stecker (29.10.: "beim Abstecken auf aus und beim einstecken auf ein"), ohne Befehl an die Box."""
    name = w.q.namen.freigabe
    zustand = w.q.freigabe if name else None
    if zustand is None or str(zustand or "") == ("on" if an else "off"):
        return
    w.ruf("freigabe", "input_boolean", "turn_on" if an else "turn_off", {"entity_id": name})


def _eingesteckt(w: _Arbeit) -> None:
    """Einstecken: sofort RemoteStart, die 0-W-Grenze kommt mit dem Ladebeginn (29.10.: jedes Auto mit 0 W freigeben).
    Einstecken allein laedt nie (28.09.); es ist ein Handgriff und hebt die Lesesperre auf."""
    w.z = replace(w.z, laden=False, geladen_tx=None)
    vorgang = w.vorgang()
    if w.z.notaus:
        w.beleg(weg=KEINER, ergebnis=VERWEIGERT, quelle=EINSTECKEN, wunsch_laden=False, wunsch_watt=0.0,
                grund="Not-Aus steht - keine Freigabe beim Einstecken", vorgang=vorgang)
        return
    w.mensch()
    _freigabe_anzeigen(w, True)
    vor = box_zustand(w.q)
    if int(vor[1] or 0) > 0:
        _ladung_eroeffnet(w)
        return
    ergebnis, zweifel = _schalten(w, "laden_schalter", True)
    w.beleg(weg=OCPP, ergebnis=ergebnis, quelle=EINSTECKEN, wunsch_laden=False, wunsch_watt=0.0,
            grund="Freigabe beim Einstecken: RemoteStart auf %s, die 0-W-Grenze folgt mit dem Ladebeginn%s"
            % (w.q.namen.laden_schalter, ": %s" % zweifel if zweifel else ""), zustand=vor, vorgang=vorgang)


def _abgesteckt(w: _Arbeit) -> None:
    w.z = replace(w.z, laden=False, geladen_tx=None, pausewache_bis=None)
    _freigabe_anzeigen(w, False)


def _ladung_eroeffnet(w: _Arbeit) -> None:
    _nachzug(w, transaktion_lesen(w.q.transaktion), _freigabe_lesbar(w.q.freigabe), _zahl(w.z.sollwert_w) or 0.0)


def _nachzug(w: _Arbeit, tx: Optional[int], freigabe: Optional[bool], sollwert_w: float) -> str:
    """Die Grenze in eine neu eroeffnete Ladung, genau einmal je Ladung; bei Pause 0 W bis zum Start."""
    lieferbar = lieferbar_w(sollwert_w)
    z = w.z
    verdikt = nachzug_pruefung(tx_jetzt=tx, schon_gelesen=z.tx_gelesen, nachgezogen_tx=z.nachzug_tx, freigabe=freigabe,
                               lieferbar=lieferbar, anlauf=z.anlauf, notaus=z.notaus, laden=z.laden)
    if verdikt == GESCHLOSSEN:
        w.z = replace(w.z, nachzug_tx=None, grenze_tx=None, nachzug_gemeldet="")
    if tx is not None:
        w.z = replace(w.z, tx_gelesen=True)
    if verdikt == "erste_lesung":
        w.z = replace(w.z, nachzug_tx=tx)
    if verdikt == JA:
        w.z = replace(w.z, nachzug_tx=tx)
        if w.z.laden:
            anlass = "Nachzug zur Transaktion %s (beim Start war noch keine offen)" % tx
        else:
            anlass = "Nachzug zur Transaktion %s: 0 W bis zum Start" % tx
        _stellen(w, w.z.laden, sollwert_w, NACHZUG, anlass, phase_nachfuehren=False)
        return verdikt
    if verdikt in ABHILFE_FAELLE:
        marke = "%s:%s" % (verdikt, tx)
        if marke != w.z.nachzug_gemeldet:
            w.z = replace(w.z, nachzug_gemeldet=marke)
            w.beleg(weg=KEINER, ergebnis=VERWEIGERT, quelle=NACHZUG, wunsch_laden=None, wunsch_watt=lieferbar,
                    grund="Nachzug zur Transaktion %s NICHT abgesetzt (%s) - die Box laedt mit ihrer EIGENEN Grenze, nicht mit dem "
                          "gemerkten Sollwert %.0f W. %s" % (tx, verdikt, sollwert_w, abhilfe(verdikt, w.q.namen)), vorgang=w.vorgang())
    return verdikt


def _pausewache_planen(w: _Arbeit) -> None:
    if w.z.laden or w.z.pausewache_bis is not None:
        return
    w.z = replace(w.z, pausewache_bis=w.q.jetzt + PAUSEWACHE_S)


def _pausewache(w: _Arbeit) -> str:
    """Laedt die Box trotz Pause, geht 0 W erneut hinaus, hoechstens dreimal je Ladung (29.10.)."""
    if w.z.laden:
        return "gestartet"
    if w.z.anlauf:
        return "anlaufsperre"
    tx = transaktion_lesen(w.q.transaktion)
    if tx is None or tx <= 0:
        return "keine_ladung"
    if _norm(w.q.status) != "charging":
        return "pausiert"
    if w.z.pausewache_tx != tx:
        w.z = replace(w.z, pausewache_tx=tx, pausewache_zahl=0)
    if w.z.pausewache_zahl >= PAUSEWACHE_VERSUCHE:
        return "aufgegeben"
    zahl = w.z.pausewache_zahl + 1
    w.z = replace(w.z, pausewache_zahl=zahl)
    _stellen(w, False, _zahl(w.z.sollwert_w) or 0.0, NACHZUG,
             "Pausewache: die Box laedt trotz Pause, 0 W erneut (Versuch %d von %d)" % (zahl, PAUSEWACHE_VERSUCHE), phase_nachfuehren=False)
    _pausewache_planen(w)
    return "nachgeschickt"


def _pausewache_dran(w: _Arbeit) -> None:
    if w.z.pausewache_bis is None or w.q.jetzt + 1e-6 < w.z.pausewache_bis:
        return
    w.z = replace(w.z, pausewache_bis=None)
    w.notiere("Pausewache: %s" % _pausewache(w))


# --------------------------------------------------------------------------------------------------------------
# Die Ereignisse
# --------------------------------------------------------------------------------------------------------------
def _start(w: _Arbeit, e: Ereignis) -> None:
    """Eine neue Modulinstanz; die Einstellungen bleiben, alles andere beginnt von vorn, und es wird nur gelesen (24.09.). Den letzten
    Befehl aus dem Stellbuch (`vorher`) setzt die Integration vor dem Start; er wartet auf die erste Lesung."""
    z = w.z
    w.z = Zustand(sollwert_w=z.sollwert_w, notaus=z.notaus, notaus_seit=z.notaus_seit, anlauf=True, anlauf_seit=w.q.jetzt,
                  kennung=str(e.wert or ""), vorher=z.vorher)


def _takt(w: _Arbeit) -> None:
    """Der 30-s-Takt (async_update): erste Lesung nach dem Start, Nachzug, Statuswort."""
    if 0.0 < w.z.sollwert_w < MIN_STUFE_W:
        w.z = replace(w.z, sollwert_w=MIN_STUFE_W)
        w.notiere("Sollwert unter der kleinsten Stufe, auf %.0f W angehoben" % MIN_STUFE_W)
    q = w.q
    roh = str(q.status or "").strip()
    norm = _norm(roh)
    tx_lesbar = transaktion_lesen(q.transaktion)
    tx = tx_lesbar or 0
    freigabe = _freigabe_lesbar(q.freigabe)
    if not w.z.hergeleitet and tx_lesbar is not None and roh:
        # Erste Lesung: steckt das Auto mit offener Ladung, gilt der Wunsch, den die Box zeigt; die Anzeige der Freigabe folgt
        vorher = w.z.vorher
        w.z = replace(w.z, hergeleitet=True, vorher=None, erste_lesung="ohne Ladung" if tx <= 0 else "Box")
        if tx > 0:
            laden = norm in ("charging", "suspendedev")
            if norm == "suspendedev" and w.z.anlauf and vorher is not None and vorher[0] == tx:
                # Bei SuspendedEV zeigt die Box den Wunsch nicht (Kopf der Datei, 09.12.2026): der letzte Befehl dieser Ladung. Hat seit dem
                # Start jemand gestellt (Lesesperre aufgehoben), ist das Stellbuch vom Start ueberholt, dann FOXcores Regel.
                laden = bool(vorher[1])
                w.z = replace(w.z, erste_lesung="Stellbuch")
                w.notiere("Erste Lesung: SuspendedEV, Start/Pause aus dem Stellbuch: %s" % ("Start" if laden else "Pause"))
            w.z = replace(w.z, laden=laden)
            if norm == "charging":
                w.z = replace(w.z, geladen_tx=tx)
        if tx > 0 and norm not in ("unavailable", ""):
            _freigabe_anzeigen(w, True)
            freigabe = True
    if norm == "charging" and tx > 0:
        w.z = replace(w.z, geladen_tx=tx)
    _nachzug(w, tx_lesbar, freigabe, _zahl(w.z.sollwert_w) or 0.0)
    w.z = replace(w.z, phase_angefordert=q.phase_soll, wort=_wort(w))


def _wort(w: _Arbeit) -> str:
    """Das Statuswort aus dem Stand beim Ereignis: im Takt und, seit 08.12.2026, sofort beim Ein- und Abstecken."""
    roh = str(w.q.status or "").strip()
    tx = transaktion_lesen(w.q.transaktion) or 0
    z = w.z
    return status_wort(_norm(roh), roh, tx_offen=tx > 0, laden=z.laden, schon_geladen=z.geladen_tx is not None and z.geladen_tx == tx,
                       notaus=z.notaus)


def _wechsel(w: _Arbeit, e: Ereignis) -> None:
    """Der Lauscher (29.10.): Einstecken heisst Available -> angesteckt; ein Wiederverbinden oder der erste Zustand nach dem Start
    ist kein Einstecken. Abstecken heisst angesteckt oder Stoerung -> Available.

    Beim Ein- und Abstecken folgt das Wort sofort, nicht erst im naechsten Takt (08.12.2026): Am 08.12. um 10:22 war das Auto 4 s
    abgesteckt, zwischen zwei Takten. Das Wort zeigte nie "Frei", der Ladeplan vergass die alte Frage nicht und stellte keine neue."""
    if e.alt is None or e.neu is None:
        return
    a, n = _norm(e.alt), _norm(e.neu)
    if e.rolle == "status":
        if a == "available" and n in ANGESTECKT:
            _eingesteckt(w)
            if n == "charging":
                _pausewache_planen(w)
            w.z = replace(w.z, wort=_wort(w))
        elif n == "available" and (a in ANGESTECKT or a == "faulted"):
            _abgesteckt(w)
            w.z = replace(w.z, wort=_wort(w))
        elif n == "charging" and a != "charging":
            _pausewache_planen(w)
    elif e.rolle == "transaktion":
        neu, alt = transaktion_lesen(e.neu), transaktion_lesen(e.alt)
        if neu is not None and neu > 0 and neu != alt:
            _ladung_eroeffnet(w)


def _laden(w: _Arbeit, e: Ereignis) -> None:
    """Start/Pause (switch.foxwallbox_laden, "Jetzt laden"): Start laedt mit dem Sollwert, Pause ist 0 W in der offenen Ladung.
    Ohne Auto ist Start gesperrt, der Wunsch faellt auf Pause zurueck (29.10.)."""
    an = bool(e.wert)
    w.z = replace(w.z, laden=an)
    grund = _stellen(w, an, _zahl(w.z.sollwert_w), e.von)
    if an and grund == "kein Auto angesteckt":
        w.z = replace(w.z, laden=False)


def _leistung(w: _Arbeit, e: Ereignis) -> None:
    """Der Sollwert wird gemerkt und gestellt; steht Pause, geht er erst mit dem Start an die Box."""
    soll = round(float(_zahl(e.wert) or 0.0), 1)
    w.z = replace(w.z, sollwert_w=soll)
    _stellen(w, None, soll, e.von)


def _beenden(w: _Arbeit, e: Ereignis) -> None:
    """Ladung beenden (30.10.): RemoteStop, danach startet die Box erst nach dem naechsten Einstecken. Auch bei Not-Aus."""
    w.mensch()
    w.z = replace(w.z, laden=False)
    vorgang = w.vorgang()
    vor = box_zustand(w.q)
    if int(vor[1] or 0) <= 0:
        w.beleg(weg=KEINER, ergebnis=OHNE_GEGENSTAND, quelle=e.von, wunsch_laden=False, wunsch_watt=0.0,
                grund="Ladung beenden: keine Ladung offen - nichts zu beenden", zustand=vor, vorgang=vorgang)
        return
    ergebnis, zweifel = _schalten(w, "laden_schalter", False)
    w.beleg(weg=OCPP, ergebnis=ergebnis, quelle=e.von, wunsch_laden=False, wunsch_watt=0.0,
            grund="Ladung beenden: RemoteStop auf %s - die Box startet erst nach dem naechsten Einstecken wieder%s"
            % (w.q.namen.laden_schalter, ": %s" % zweifel if zweifel else ""), zustand=vor, vorgang=vorgang)


def _notaus(w: _Arbeit, e: Ereignis) -> None:
    """Not-Aus: erst der Riegel (uebersteht den Start), dann RemoteStop, dann ChangeAvailability Inoperative. Aufheben gibt nur die
    Verfuegbarkeit zurueck: eine Erlaubnis, kein Befehl."""
    an = bool(e.wert)
    w.z = replace(w.z, notaus=an, notaus_seit=w.q.jetzt if an else 0.0)
    name = w.q.namen.laden_schalter
    vorgang = w.vorgang()
    if an:
        vor = box_zustand(w.q)
        offen = vor[1] != 0
        ergebnis, zweifel = _schalten(w, "laden_schalter", False)
        if ergebnis == FEHLGESCHLAGEN:
            grund = "Not-Aus: RemoteStop auf %s NICHT abgesetzt: %s" % (name, zweifel)
        elif ergebnis == OHNE_GEGENSTAND:
            grund = "Not-Aus: RemoteStop auf %s, aber %s" % (name, zweifel)
        elif offen:
            grund = "Not-Aus: RemoteStop auf %s" % name
        else:
            ergebnis, grund = OHNE_GEGENSTAND, "Not-Aus: RemoteStop auf %s, aber keine Transaktion offen" % name
        w.beleg(weg=OCPP, ergebnis=ergebnis, quelle=e.von, wunsch_laden=False, wunsch_watt=0.0, grund=grund, zustand=vor, vorgang=vorgang)
    vor = box_zustand(w.q)
    ergebnis, zweifel = _schalten(w, "verfuegbar_schalter", not an)
    art = "Inoperative" if an else "Operative"
    ziel = w.q.namen.verfuegbar_schalter
    grund = ("Not-Aus: ChangeAvailability %s auf %s: %s" % (art, ziel, zweifel)) if zweifel else (
        "Not-Aus: ChangeAvailability %s auf %s" % (art, ziel))
    w.beleg(weg=OCPP, ergebnis=ergebnis, quelle=e.von, grund=grund, zustand=vor, vorgang=vorgang)


def _phase(w: _Arbeit, e: Ereignis) -> None:
    """Phasenwahl von Hand: dieselben Riegel wie der Stellweg (24.09.). Ein Wechsel kostet etwa eine Minute (06.11.)."""
    wert = str(e.wert)
    vorgang = w.vorgang()
    for gesperrt, grund in ((w.z.notaus, "Not-Aus steht"),
                            (w.z.anlauf and e.von not in MENSCH, "Anlauf: nach dem Start wird nur gelesen, nicht gestellt")):
        if gesperrt:
            w.beleg(weg=KEINER, ergebnis=VERWEIGERT, quelle=e.von, wunsch_phase=wert, grund=grund, vorgang=vorgang)
            return
    if e.von in MENSCH:
        w.mensch()
    ok = w.ruf("phase", "rest", "phase", {"wert": wert}) == OK
    if ok:
        w.z = replace(w.z, phase_wunsch=wert)
    w.beleg(weg=REST, ergebnis=ABGESETZT if ok else FEHLGESCHLAGEN, quelle=e.von, wunsch_phase=wert,
            grund=None if ok else "Box hat die Umschaltung nicht angenommen - auch der Wiederholversuch nicht", vorgang=vorgang)


def schritt(z: Zustand, q: Quellen, e: Ereignis) -> Ergebnis:
    """Ein Ereignis verarbeiten. `q` ist der Stand beim Ereignis (bei "wechsel" also mit dem neuen Wert). Eine faellige Pausewache
    laeuft vorher."""
    w = _Arbeit(z, q, e.ausgaenge)
    if e.art == "start":
        _start(w, e)
        return Ergebnis(w.z, (), (), tuple(w.spur))
    _pausewache_dran(w)
    if e.art == "takt":
        _takt(w)
    elif e.art == "wechsel":
        _wechsel(w, e)
    elif e.art == "laden":
        _laden(w, e)
    elif e.art == "leistung":
        _leistung(w, e)
    elif e.art == "beenden":
        _beenden(w, e)
    elif e.art == "notaus":
        _notaus(w, e)
    elif e.art == "phase":
        _phase(w, e)
    return Ergebnis(w.z, tuple(w.aufrufe), tuple(w.belege), tuple(w.spur))


def naechster_termin(z: Zustand) -> Optional[float]:
    return z.pausewache_bis


def durchrechnen(z: Zustand, q: Quellen, e: Ereignis, ausfuehren: Callable[[Aufruf], str]) -> Ergebnis:
    """Einen Schritt mit den wahren Ausgaengen: jeder Aufruf wird ausgefuehrt (`ausfuehren` gibt seinen Ausgang), dann rechnet der
    Kern mit allen bekannten Ausgaengen neu. Die Aufrufe haengen nie vom Ausgang eines frueheren ab; das wird hier geprueft."""
    ausgaenge: List[str] = []
    gemacht: List[Aufruf] = []
    while True:
        erg = schritt(z, q, replace(e, ausgaenge=tuple(ausgaenge)))
        if erg.aufrufe[:len(gemacht)] != tuple(gemacht):
            raise RuntimeError("Aufrufe haengen vom Ausgang ab: %s" % [a.daten for a in erg.aufrufe])
        if len(erg.aufrufe) == len(gemacht):
            return erg
        aufruf = erg.aufrufe[len(gemacht)]
        gemacht.append(aufruf)
        ausgaenge.append(ausfuehren(aufruf))
