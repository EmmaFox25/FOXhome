"""FOXcar Ladestand-Schaetzung: schritt(zustand, quellen, ereignis) -> ergebnis. Eine reine Rechnung ohne Home Assistant.

Baustein 1 des Umzugs der Auto-Logik nach FOXhome. Am 25.11.2026 entschieden: die Automationen
ziehen in eine Integration (nicht in zwei oder drei); begonnen am 29.11., der Plan angenommen.
Nachgebildet ist, was heute 8 Automationen und 6 Vorlagen in HA rechnen. Die Vorlage dafuer ist die
Uebergabe des Wallbox-Chats (uebergabe_foxcar_2026-11-25/, Stand 29.11.2026, Abschnitt "Ladestand-Schaetzung"). Dort
stehen die Regeln im Wortlaut; hier steht bei jeder Regel ihr Datum. Die Zahlen in Klammern sind die
Stellen in automations.yaml, in dieser Reihenfolge stoesst HA die Automationen an:

  52 Anker fuer Ladestand-Schaetzung      (neuer App-Wert)
  54 Kein App-Wert nach Pause melden      (Freigabe an -> aus, 5 min ohne App)
  57 Tibber-Ladestand als Rueckfall-Anker (neuer Tibber-Wert; 4 und 10 min nach dem Abstellen)
  58 Punkte je kWh nach Ladeleistung      (neue Leistung der Box)
  76 Voll-Anker bei Tibber 100 %          (Box "Fahrzeug pausiert" oder Tibber 100)
  81 Versatz zur Anzeige                  (neuer Tibber- oder App-Wert)
  82 Boxstrom nach Ladeart aufteilen      (Zaehlerschritt, Ladeart, Vorklima-Fenster, Start)
  85 Eichpunkt beim Selbststopp           (Auto meldet laden an -> aus)

Dazu die Vorlagen: Ladestand geschaetzt, Ladeart, Ladeart vom Auto und die drei Toepfe.

Bauform wie der Planer: gleiche Eingaben, gleiches Ergebnis. Ein Ereignis ist ein Zustandswechsel einer Quelle
("wechsel"), eine faellige Zeit ("zeit": Wartezeiten und "fuer x min" der Automationen), die volle Minute
("minute": die Ladeart rechnet mit der Uhr wie HA, das Vorlagen mit now() zu jeder vollen Minute neu rechnet) oder
der Start ("start"). Die Integration ruft `schritt` bei jedem Ereignis und weckt sich zu `naechster_termin`. Was HA
in Helfern haelt (Anker, Toepfe, Versatz, Punkte je kWh), steht im `Zustand`, ebenso die laufenden Ablaeufe
(Warteschlange der Automation 82, Wartezeit des Eichpunkts, die 5 min nach einer Pause).

Ablauf eines Wechsels wie in HA: erst rechnen die Vorlagen (die Ladeart vor allem; wechselt sie, stoesst das die
Automation 82 an), dann laufen die Automationen der Quelle in der Reihenfolge oben. Nach jedem geschriebenen
Helfer rechnet die Schaetzung neu, so wie die Vorlage in HA auf jeden Helfer hoert.

Im Schatten (Stufe 3 des Plans) schreibt, schaltet und meldet FOXhome nichts. Meldungen kommen im Ergebnis
zurueck, die Integration zeigt sie nur an. Auch der Anker, den heute die Vorklimatisierung setzt (sie zieht erst mit
Baustein "Laden steuern" um), kommt als Ereignis "anker_halten" herein: Der Schatten haelt seine Schaetzung dann
dort fest, wo HA es tut. Seit 30.11.2026 (Weg 1 der Uebernahme) haelt der Kern den Anker am Ende
eines Vorklima-Fensters auch selbst (`vorklima_haelt`): wechselt der Merker der Vorklimatisierung von "Zeit;Ziel" auf leer oder
"hand" und hat der Deckel gekappt, wie heute der erste Block der Vorklimatisierung. Im Schatten schreibt HA diesen Anker kurz vor
dem Wechsel selbst, dann ist nichts mehr zu halten.

Nicht geraetespezifisch (Regel 18.09.): Der Kern kennt keine Entitaeten, nur Rollen. Welche Entitaet die Rolle
"tibber" (Ladestand vom Auto in ganzen Prozent, Display-Skala) oder "app" (feiner Ladestand der App, faellt bei
Kaelte) spielt, sagt die Integration.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, replace
from datetime import datetime
from typing import List, Optional, Tuple

from .zeit import ZONE, ortszeit

K_STANDARD = 1.165  # Punkte je kWh, wenn der Helfer nichts hat (geeicht 31.10.2026 bei 11 kW: 1,170 und 1,162)
LADEARTEN = ("laedt", "heizt", "nebenverbrauch", "startet", "aus")
AKTIV = ("laedt", "heizt", "nebenverbrauch", "startet")
TOPF_DER_LADEART = {"laedt": "laden", "heizt": "heizen", "nebenverbrauch": "neben", "startet": "offen"}
TOEPFE = ("laden", "heizen", "neben", "offen", "fenster")
BOX_LAEDT = "Laedt"
BOX_PAUSIERT = "Fahrzeug pausiert"
BOX_OHNE_AUTO = ("Frei", "Nicht verfuegbar", "Unbekannt", "unavailable", "unknown")
STECKER_LAEDT = "Charging"  # OCPP-Status des Anschlusses
NICHT_DA = ("unavailable", "unknown")
WARTESCHLANGE_MAX = 50  # Automation 82: mode queued, max 50
VERSATZ_MAX = 12.0  # ein Paar zaehlt nur bis +-12 Punkte
LADEART_EINGAENGE = ("leistung", "auto_laedt", "stecker", "vorklima_fenster", "vorklima_merker")
MELDUNG_KEIN_APP_WERT = "kein_app_wert"


# --------------------------------------------------------------------------------------------------------------
# Werte wie in HA
# --------------------------------------------------------------------------------------------------------------
def zahl(text) -> Optional[float]:
    """HAs Test `is_number` mit dem Filter `float`: eine endliche Zahl oder None."""
    if text is None or isinstance(text, bool):
        return None
    try:
        wert = float(text)
    except (TypeError, ValueError):
        return None
    return wert if math.isfinite(wert) else None


def _f(wert: Optional[float], ersatz: float) -> float:
    """Der Filter `float(ersatz)` fuer eine schon gelesene Zahl."""
    return ersatz if wert is None else wert


def _passt(muster: str, text: str) -> bool:
    return re.match(muster, text) is not None


@dataclass(frozen=True)
class Wert:
    """Ein Zustand wie in HA: Text, letzter Wechsel (last_changed), letzte Meldung (last_reported), in Sekunden."""

    zustand: str
    geaendert: float
    gemeldet: float

    @property
    def zahl(self) -> Optional[float]:
        return zahl(self.zustand)


def _text(w: Optional[Wert]) -> str:
    """`states('...')`: fehlt die Entitaet, ist es 'unknown'."""
    return "unknown" if w is None else w.zustand


def _wz(w: Optional[Wert]) -> Optional[float]:
    return None if w is None else w.zahl


def _von_nach(alt: Optional[Wert], neu: Optional[Wert], von: str, nach: str) -> bool:
    return alt is not None and neu is not None and alt.zustand == von and neu.zustand == nach


def _nach(alt: Optional[Wert], neu: Optional[Wert], nach: str) -> bool:
    """Ausloeser `to: x`: Wechsel nach x von etwas anderem."""
    return neu is not None and neu.zustand == nach and (alt is None or alt.zustand != nach)


def _zeitstempel(text, ersatz: float) -> float:
    """`as_timestamp(text, ersatz)`: ISO-Zeit; ohne Zone gilt die Ortszeit."""
    if not isinstance(text, str):
        return ersatz
    try:
        t = datetime.fromisoformat(text.strip())
    except ValueError:
        return ersatz
    if t.tzinfo is None:
        t = t.replace(tzinfo=ZONE)
    return t.timestamp()


# --------------------------------------------------------------------------------------------------------------
# Eingaben, Zustand, Ergebnis
# --------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Quellen:
    """Was die Rechnung liest, jeweils mit Wechsel- und Meldezeit. Fehlt eine Entitaet, steht None."""

    jetzt: float
    app: Optional[Wert] = None  # Ladestand aus der HA-App im Auto (%, zwei Stellen, App-Skala)
    app_ladestatus: Optional[Wert] = None  # nur fuer die Meldung nach einer Pause
    app_reichweite: Optional[Wert] = None  # dto.
    tibber: Optional[Wert] = None  # Ladestand vom Auto (ganze %, abgeschnitten wie das Display)
    ziel: Optional[Wert] = None  # Ziel im Auto (%)
    auto_laedt: Optional[Wert] = None  # das Auto meldet: laedt (on) oder nicht (off)
    bewegung: Optional[Wert] = None  # Tracker: Bewegung on/off
    zuendung: Optional[Wert] = None  # Tracker: Zuendung on/off
    tempo: Optional[Wert] = None  # Tracker: km/h
    zaehler: Optional[Wert] = None  # Zaehler der Box (kWh)
    leistung: Optional[Wert] = None  # Leistung der Box (kW)
    stecker: Optional[Wert] = None  # Status des Anschlusses der Box (OCPP)
    box: Optional[Wert] = None  # Status der Box aus FOXwallbox (Laedt, Fahrzeug pausiert, Frei, ...)
    freigabe: Optional[Wert] = None  # Freigabe der Box on/off
    fahrt: Optional[Wert] = None  # Merkzettel der laufenden Fahrt (JSON, aus dem Fahrtenbuch)
    vorklima_merker: Optional[Wert] = None  # "Startzeit;Ziel" waehrend einer Vorklimatisierung, sonst leer oder "hand"
    vorklima_fenster: Optional[Wert] = None  # Fenster der Vorklimatisierung on/off


@dataclass(frozen=True)
class Termin:
    zeit: float
    nr: int
    art: str  # abgestellt_4, abgestellt_10, ladeart_3min, boxstrom, eichpunkt, meldung
    marke: float = 0.0  # Wechselzeit beim Ausloesen: wechselt die Quelle davor wieder, verfaellt der Termin


@dataclass(frozen=True)
class Auftrag:
    """Ein Ausloeser der Automation 82 mit trigger.to_state und trigger.from_state."""

    ausloeser: str  # zaehler, klasse, fenster_teilen, fenster_pruefen, fenster_neustart
    zeit: float
    neu: Optional[Wert] = None
    alt: Optional[Wert] = None


@dataclass(frozen=True)
class Lauf:
    """Der laufende Lauf der Automation 82, der auf seine Wartezeit wartet."""

    auftrag: Auftrag
    schritt: str  # zaehler, klasse, fenster
    offen: float = 0.0  # beim Umbuchen ins Fenster: was vor der Wartezeit offen war
    ziel: str = ""


@dataclass(frozen=True)
class Zustand:
    # Was heute in den Helfern steht (None = kein Zahlwert)
    anker: Optional[float] = None  # Ladestand-Anker (%, Display-Skala)
    zaehler_anker: Optional[float] = None  # Zaehler der Box beim Anker (kWh)
    topf_anker: Optional[float] = None  # Laden + offen beim Anker (kWh)
    anker_zeit: float = 0.0  # Zeit des Messwerts hinter dem Anker
    quelle: str = ""  # app, tibber, eichpunkt, voll, vorklima, hand (seit Stufe 5c2b: Dienst foxhome.ladestand_setzen)
    versatz: Optional[float] = None  # Display minus App (Punkte)
    versatz_zeit: float = 0.0
    punkte_je_kwh: Optional[float] = None
    laden: Optional[float] = None  # Toepfe (kWh), total_increasing
    heizen: Optional[float] = None
    neben: Optional[float] = None
    offen: Optional[float] = None  # Ladeart startet: noch nicht entschieden
    fenster: Optional[float] = None  # im Vorklima-Fenster bei "laedt" zurueckgehalten
    zaehlerstand: Optional[float] = None  # zuletzt verbuchter Zaehler der Box
    klasse: str = ""  # letzte Ladeart der Toepfe (fuer Nachzuegler)
    fenster_start: str = ""  # "Tibber;Zeit" beim Beginn des Zurueckhaltens
    # Was die Vorlagen als eigenen Zustand haben (this.state)
    ladeart: Optional[str] = None
    ladeart_seit: float = 0.0
    geschaetzt: Optional[float] = None
    vom_auto: bool = False  # Vorlage "Ladeart vom Auto" (Teil 4, Fund 2: rechnet nur zu ihren Zeiten neu, nicht bei jedem Schritt)
    # Laufende Ablaeufe
    termine: Tuple[Termin, ...] = ()
    nr: int = 0
    boxstrom: Optional[Lauf] = None
    warteschlange: Tuple[Auftrag, ...] = ()
    eichpunkt_laeuft: bool = False
    pause_seit: Optional[float] = None
    pause_um: str = ""


@dataclass(frozen=True)
class Ereignis:
    art: str  # wechsel, attribute (nur Attribute einer Quelle neu), zeit, minute, start, neu_geladen, anker_halten, von_hand (Wert in neu)
    quelle: str = ""  # bei "wechsel": das Feld in Quellen
    alt: Optional[Wert] = None  # trigger.from_state
    neu: Optional[Wert] = None  # trigger.to_state
    still: bool = False  # Wechsel waehrend des Starts: nur die Vorlagen rechnen (Automationen hoeren noch nicht)


@dataclass(frozen=True)
class Meldung:
    art: str
    text: str
    still: bool  # zwischen 23 und 7 Uhr ohne Ton


@dataclass(frozen=True)
class Ergebnis:
    zustand: Zustand
    meldungen: Tuple[Meldung, ...] = ()
    spur: Tuple[str, ...] = ()  # welche Regel gegriffen hat, fuer das Nachrechnen
    # Teil 4 (Saat 3): Zwischenstaende der Schaetzung im selben Schritt, in ihrer Folge (ohne den Endstand). Schreibt ein Lauf nach einer
    # Wartezeit zwei Helfer nacheinander (82: erst Laden, dann Topf-Anker oder offen), rechnet HAs Vorlage nach jedem und schreibt ihren
    # Zustand; ihre Leser sehen beide im selben Augenblick (siehe _Arbeit.frei)
    zwischen: Tuple[Zustand, ...] = ()


# --------------------------------------------------------------------------------------------------------------
# Die Vorlagen
# --------------------------------------------------------------------------------------------------------------
def im_fenster(q: Quellen) -> bool:
    """Vorklima-Fenster offen oder ein Vorklima-Merker mit Startzeit."""
    return _text(q.vorklima_fenster) == "on" or _passt(r"^[0-9]", _text(q.vorklima_merker))


def schaetzung(z: Zustand, q: Quellen) -> Optional[float]:
    """Vorlage "Ladestand geschaetzt": Anker plus Lade-kWh seit dem Topf-Anker mal Punkte je kWh.

    31.10.2026: App-Wert + kWh der Box mal Punkte je kWh. 06.11.: fehlt der Zaehler, gilt der letzte Wert.
    23.11.: waehrend einer Vorklimatisierung hoechstens bis zum Ziel vom Start (oder am Anker, wenn der hoeher liegt).
    24.11.: nur Strom, der ins Laden geht (Toepfe Laden + offen); fehlt ein Topf, wie vorher ueber den Zaehler.
    """
    k = _f(z.punkte_je_kwh, K_STANDARD)
    a = _f(z.anker, 0.0)
    z0 = _f(z.zaehler_anker, 0.0)
    zr = _wz(q.zaehler)
    m = _text(q.vorklima_merker)
    dach = 100.0
    if _passt(r"^[0-9]", m):
        dach = min(max(a, _f(zahl(m.split(";")[1] if ";" in m else 100), 100.0)), 100.0)
    if z.laden is not None and z.offen is not None and z.topf_anker is not None:
        return round(min(a + max(z.laden + z.offen - z.topf_anker, 0.0) * k, dach), 1)
    if zr is not None:
        return round(min(a + max(zr - z0, 0.0) * k, dach), 1)
    if z.geschaetzt is not None:
        return round(z.geschaetzt, 1)
    return round(min(a, 100.0), 1)


def ladeart(z: Zustand, q: Quellen) -> str:
    """Vorlage "Ladeart" (23.11.2026; geringe Last an der Box ist kein Laden).

    Ob das Auto laedt, meldet das Auto selbst; die Leistung an der Box benennt nur, wofuer der Strom sonst geht.
    laedt: Strom fliesst und das Auto laedt. heizt: ab 1 kW, das Auto laedt nicht. nebenverbrauch: unter 1 kW.
    startet: Strom seit weniger als 2 min, das Auto hat seitdem nichts gemeldet. aus: kein Strom. Ohne frische
    Meldung (ueber 5 min): erst startet, nach 2 min im Vorklima-Fenster heizt, sonst laedt. 24.11.: Leistung kurz
    weg (Box verbindet neu): letzten Wert halten.
    """
    p = _wz(q.leistung)
    alt = z.ladeart if z.ladeart in LADEARTEN else "aus"
    t = q.auto_laedt
    frisch = t is not None and t.zustand in ("on", "off") and (q.jetzt - t.gemeldet) < 300
    con = q.stecker
    seit = con.geaendert if (con is not None and con.zustand == STECKER_LAEDT) else q.jetzt - 300
    if p is None:
        return alt
    if p <= 0.05:
        return "aus"
    if p < 1.0:
        return "laedt" if (alt == "laedt" and frisch and t.zustand == "on") else "nebenverbrauch"
    if frisch:
        entschieden = t.geaendert > seit or (q.jetzt - seit) >= 120
        if t.zustand == "on":
            return "laedt" if (alt == "laedt" or entschieden) else "startet"
        return "heizt" if (alt == "heizt" or entschieden) else "startet"
    if alt in ("laedt", "heizt") or (q.jetzt - seit) >= 120:
        return "heizt" if im_fenster(q) else "laedt"
    return "startet"


def ladeart_vom_auto(q: Quellen) -> bool:
    """Vorlage "Ladeart vom Auto": an, solange das Auto seinen Ladestatus frisch meldet (unter 5 min)."""
    t = q.auto_laedt
    return t is not None and t.zustand in ("on", "off") and (q.jetzt - t.gemeldet) < 300


def paar(z: Zustand, q: Quellen) -> Optional[float]:
    """Versatz aus einem Paar Tibber/App (Automationen 52 und 81, dieselbe Vorlage), sonst None.

    23.11.2026: Versatz = Tibber + 0,5 - App; beide Meldungen hoechstens 60 s auseinander, im Stand bis 300 s.
    24.11.: nur mit frischem Tibber-WERT (Wechsel hoechstens 60 s um den App-Wert) oder wenn das Auto seit diesem
    Wechsel steht. 25.11.: beim Laden nur der neue Tibber-Wert; Eichpunkt: steht Tibber auf dem Ziel, zaehlt T.
    """
    t, a, b = q.tibber, q.app, q.bewegung
    if t is None or a is None or t.zahl is None or a.zahl is None:
        return None
    gross_t, gross_a = t.zahl, a.zahl
    d = abs(t.gemeldet - a.gemeldet)
    tempo = _f(_wz(q.tempo), 0.0)
    steht = (b is None or (b.zustand == "off" and (q.jetzt - b.geaendert) >= d + 30)) and tempo < 3
    wert_neu = abs(t.geaendert - a.gemeldet) <= 60
    ruht_seit_wert = b is not None and b.zustand == "off" and b.geaendert <= t.geaendert + 60 and tempo < 3
    la = z.ladeart if z.ladeart is not None else "unknown"
    laedt = la in ("laedt", "startet") or (la not in ("heizt", "nebenverbrauch", "aus") and _text(q.box) == BOX_LAEDT)
    soll = _f(_wz(q.ziel), -1.0)
    if 0 < gross_t <= 100 and (d <= 60 or (steht and d <= 300)) and (wert_neu or (ruht_seit_wert and not laedt)):
        return round(gross_t + (0 if gross_t == soll else 0.5) - gross_a, 2)
    return None


def _gueltig(p: Optional[float]) -> bool:
    return p is not None and abs(p) <= VERSATZ_MAX


def punkte_je_kwh(leistung_kw: float) -> float:
    """Automation 58 (03.11.2026): 1,18 x (1 - 0,25 / kW), das Auto braucht beim Laden etwa 0,25 kW selbst."""
    if leistung_kw <= 1:
        return 0.0
    return round(min(max(1.18 * (1 - 0.25 / leistung_kw), 0.9), 1.2), 3)


# --------------------------------------------------------------------------------------------------------------
# Arbeitsstand eines Schritts
# --------------------------------------------------------------------------------------------------------------
class _Arbeit:
    def __init__(self, z: Zustand, q: Quellen):
        self.z = z
        self.q = q
        self.meldungen: List[Meldung] = []
        self.spur: List[str] = []
        self.stufen: List[Zustand] = []  # Teil 4 (Saat 3): der Stand nach jeder Aenderung der Schaetzung, die HAs Vorlage zeigt
        # Teil 4 (Saat 3): laeuft gerade ein Termin (ein Lauf nach delay oder for, auch der naechste aus der Warteschlange)? Dann schreibt
        # HA ausserhalb des Verteilens eines Ereignisses: jeder Helfer wird sofort verteilt, die Vorlage rechnet nach jedem neu. Laeuft ein
        # Lauf dagegen gleich im Ausloeser (Wechsel, volle Minute, Start), stellt HA 2026.10 die Wechsel hinten an (core.EventBus,
        # _event_queue): die Vorlage rechnet erst danach, mit dem Endstand. Gesehen in der Probe von Zug A (Saat 3, zufall_16): 82 nach
        # der Wartezeit 03.12. 22:30:02,050 77,0 und 70,5; 82 gleich beim Wechsel der Ladeart 19:17:03,875 ohne Zwischenstand
        self.frei = False

    def setze(self, **werte) -> None:
        """Helfer schreiben; die Schaetzung rechnet danach neu wie die Vorlage in HA. Aendert sie sich in einem Termin (frei), ist das ein
        Zustand der Vorlage, den ihre Leser sehen, auch wenn ein spaeterer Helfer im selben Schritt sie wieder aendert (Teil 4)."""
        z = replace(self.z, **werte)
        neu = replace(z, geschaetzt=schaetzung(z, self.q))
        if self.frei and neu.geschaetzt != self.z.geschaetzt:
            self.stufen.append(neu)
        self.z = neu

    def termin(self, zeit: float, art: str, marke: float = 0.0) -> None:
        self.z = replace(self.z, termine=self.z.termine + (Termin(zeit, self.z.nr, art, marke),), nr=self.z.nr + 1)

    def notiere(self, text: str) -> None:
        self.spur.append(f"{ortszeit(self.q.jetzt).strftime('%d.%m. %H:%M:%S')} {text}")


def _topf_anker(w: _Arbeit) -> None:
    """Vor jedem Anker: Topf-Anker = Laden + offen (24.11.2026), nur wenn beide Toepfe Zahlen ueber -1 sind."""
    l, o = w.z.laden, w.z.offen
    if l is not None and o is not None and l > -1 and o > -1:
        w.setze(topf_anker=round(l + o, 3))


def _zaehler_da(q: Quellen) -> Optional[float]:
    zr = _wz(q.zaehler)
    return zr if (zr is not None and zr > 0) else None


# --------------------------------------------------------------------------------------------------------------
# 52 Anker fuer Ladestand-Schaetzung
# --------------------------------------------------------------------------------------------------------------
def start_neu(z: Zustand, q: Quellen, alt: Optional[Wert], neu: Wert) -> bool:
    """Erster App-Wert der Fahrt (28.11.2026) oder nach Zuendung an (29.11.): Schaetzung und Tibber auf dem Ziel.

    29.11. abends (Wallbox-Chat, eingespielt 22:44): beim Zweig Zuendung muss der vorige
    App-Zustand keine Zahl mehr sein. Nach dem Stehen steht die App meist auf unavailable (so am 29.11. um 11:40:46, dem
    Anlassfall); gegen einen Neustart schuetzt weiter die Stille von mindestens 600 s (HA stempelt App und Zuendung neu).
    """
    text = _text(q.fahrt)
    merk = {}
    if text.startswith("{"):
        try:
            gelesen = json.loads(text)
        except ValueError:
            gelesen = {}
        merk = gelesen if isinstance(gelesen, dict) else {}
    b = _zeitstempel(merk.get("b"), 0.0) if "b" in merk else 0.0
    zs = q.zuendung
    zt = zs.geaendert if (zs is not None and zs.zustand == "on") else 0.0
    soll = _f(_wz(q.ziel), -1.0)
    g = _f(z.geschaetzt, -1.0)
    tw = _f(_wz(q.tibber), -2.0)
    vor = alt.geaendert if alt is not None else 0.0
    jetzt = q.jetzt
    aw = _f(zahl(neu.zustand), -100.0)
    fahrt = str(merk.get("q", "")) == "t" and b > 0 and 0 <= jetzt - b <= 120 and vor < b
    zuendung = zt > 0 and 0 <= jetzt - zt <= 120 and alt is not None and jetzt - vor >= 600
    return (fahrt or zuendung) and soll >= 50 and abs(g - soll) < 0.05 and tw == soll and abs(g - aw) <= 12


def _anker_app(w: _Arbeit, alt: Optional[Wert], neu: Wert) -> None:
    """Jeder neue App-Wert wird Anker: App + Versatz (Display-Skala, 23.11.2026), hoechstens 100.

    Bildet er mit einem frischen Tibber-Wert ein Paar, gilt dessen Versatz sofort.
    """
    q, z = w.q, w.z
    app = _wz(q.app)
    if app is None or not (0 < app < 100.5):
        return
    zr = _zaehler_da(q)
    if zr is None:
        return
    p = paar(z, q)
    v = p if _gueltig(p) else _f(z.versatz, 0.0)
    if not _gueltig(p) and start_neu(z, q, alt, neu):
        g = z.geschaetzt
        w.setze(versatz=round(g - zahl(neu.zustand), 2), versatz_zeit=q.jetzt)
        w.notiere(f"52 Start: nur Versatz {w.z.versatz:+.2f}, Schaetzung bleibt {g}")
        return
    _topf_anker(w)
    wert = zahl(neu.zustand)
    w.setze(anker=round(min(max(wert + v, 0.0), 100.0), 2), zaehler_anker=zr, anker_zeit=neu.geaendert, quelle="app")
    w.notiere(f"52 App {wert} {v:+.2f} -> Anker {w.z.anker}" + (" (Paar)" if _gueltig(p) else ""))


# --------------------------------------------------------------------------------------------------------------
# 54 Kein App-Wert nach Pause melden
# --------------------------------------------------------------------------------------------------------------
def _pause_beginnt(w: _Arbeit) -> None:
    """Freigabe an -> aus: 5 min auf einen App-Wert warten (mode restart, Messreihe ab 01.11.2026)."""
    w.setze(pause_seit=w.q.jetzt, pause_um=ortszeit(w.q.jetzt).strftime("%H:%M"))
    w.termin(w.q.jetzt + 300, "meldung", marke=w.q.jetzt)


def meldung_erlaubt(q: Quellen) -> bool:
    """23.11.2026: keine Meldung, wenn die Pause vom Ende einer Vorklimatisierung kam (Merker vor < 7 min geleert)."""
    m = q.vorklima_merker
    return m is None or not (m.zustand == "" and (q.jetzt - m.geaendert) < 420)


def _pause_meldung(w: _Arbeit) -> None:
    q = w.q
    um = w.z.pause_um
    w.setze(pause_seit=None, pause_um="")
    if _text(q.freigabe) != "off" or not meldung_erlaubt(q):
        return
    g = "unknown" if w.z.geschaetzt is None else str(w.z.geschaetzt)
    text = (f"Ladung um {um} pausiert, seit 5 min kein Wert aus der HA-App im Auto. Bitte im Auto nachsehen oder "
            f"kurz einschalten. Schätzung: {g.replace('.', ',')} %")
    stunde = ortszeit(q.jetzt).hour
    w.meldungen.append(Meldung(MELDUNG_KEIN_APP_WERT, text, still=stunde >= 23 or stunde < 7))
    w.notiere("54 Meldung: kein App-Wert nach der Pause")


# --------------------------------------------------------------------------------------------------------------
# 57 Tibber-Ladestand als Rueckfall-Anker
# --------------------------------------------------------------------------------------------------------------
def _faehrt(q: Quellen) -> bool:
    zd = q.zuendung
    return zd is not None and (zd.zustand == "on" or (zd.zustand == "off" and (q.jetzt - zd.geaendert) < 600))


def _schwelle(z: Zustand, q: Quellen, t: float) -> float:
    """Mehr als 1 Punkt ueber Tibber, beim Laden plus 2 min Ladung (08.11.2026; ohne Leistung 11 kW)."""
    p = _f(_wz(q.leistung), 11.0)
    k = _f(z.punkte_je_kwh, K_STANDARD)
    return t + 1.0 + max(p, 0.0) * k * 2 / 60


def rueckfall_richtung(z: Zustand, q: Quellen, t: float) -> bool:
    """Runter ueber der Schwelle; rauf, wenn die Schaetzung unter Tibber liegt und die Zuendung seit 10 min aus ist."""
    g = _f(z.geschaetzt, -1.0)
    return g >= 0 and (g > _schwelle(z, q, t) or (g < t and not _faehrt(q)))


def rueckfall_app_still(z: Zustand, q: Quellen, t: float) -> bool:
    """Die App schweigt lange genug: 10 min, bei Zuendung an oder bis 10 min nach dem Abstellen 3 min (21.11.2026);
    beim Laden darf Tibber sofort runter (25.11.)."""
    g = _f(z.geschaetzt, -1.0)
    a = q.app
    ref = None if a is None else (a.gemeldet if a.zahl is not None else a.geaendert)
    runter_beim_laden = _text(q.box) == BOX_LAEDT and g >= 0 and g > _schwelle(z, q, t)
    return runter_beim_laden or ref is None or (q.jetzt - ref) >= (180 if _faehrt(q) else 600)


def rueckfall_abgestellt(z: Zustand, q: Quellen, ausloeser: str, ab: float) -> bool:
    """4 und 10 min nach dem Abstellen (28.11.2026): Tibber juenger als der Anker, seitdem nichts geladen; runter bei
    mehr als 1 Punkt darueber, nach 10 min auch rauf mit einem Wert von nach dem Abstellen."""
    ts = q.tibber
    t = _f(_wz(ts), -1.0)
    tl = ts.geaendert if ts is not None else 0.0
    g = _f(z.geschaetzt, -1.0)
    geladen = _f(z.laden, 0.0) + _f(z.offen, 0.0) - _f(z.topf_anker, 0.0)
    return (0 < t <= 100 and g >= 0 and tl > z.anker_zeit + 1 and geladen <= 0.05
            and (g > t + 1 or (ausloeser == "abgestellt_10" and g < t and tl >= ab)))


def _rueckfall(w: _Arbeit, ausloeser: str, neu: Wert) -> None:
    """Tibber als Ersatz, wenn die App schweigt (02.11.2026: "besser diesen wert als gar kein wert").

    Runter, wenn die Schaetzung mehr als 1 Punkt ueber Tibber liegt (beim Laden plus 2 min Ladung, 08.11.); rauf nur,
    wenn die Zuendung seit 10 min aus ist (23.11.). Die App muss 10 min schweigen, bei Zuendung an oder bis 10 min nach
    dem Abstellen 3 min (21.11.); beim Laden darf Tibber sofort runter (25.11.). Tibber auf dem Ziel zaehlt T,
    sonst T + 0,5 (Eichpunkt 25.11.). 28.11.: 4 und 10 min nach dem Abstellen zaehlt der Tibber-Wert, der gerade steht.
    """
    q, z = w.q, w.z
    gross_t = _wz(q.tibber)
    if gross_t is None or not (0 < gross_t < 100.5):
        return
    zr = _zaehler_da(q)
    if zr is None:
        return
    if ausloeser == "tibber":
        t = _f(zahl(neu.zustand), 100.0)
        if not (rueckfall_richtung(z, q, t) and rueckfall_app_still(z, q, t)):
            return
        zeit = neu.geaendert
    else:
        if _text(q.box) == BOX_LAEDT or z.ladeart in ("laedt", "startet"):
            return
        if not rueckfall_abgestellt(z, q, ausloeser, neu.geaendert):
            return
        t = gross_t
        zeit = q.tibber.geaendert
    _topf_anker(w)
    soll = _f(_wz(q.ziel), -1.0)
    w.setze(anker=min(t + (0 if t == soll else 0.5), 100.0), zaehler_anker=zr, anker_zeit=zeit, quelle="tibber")
    w.notiere(f"57 Tibber {t:g} ({ausloeser}) -> Anker {w.z.anker}")


# --------------------------------------------------------------------------------------------------------------
# 58 Punkte je kWh nach Ladeleistung
# --------------------------------------------------------------------------------------------------------------
def _punkte(w: _Arbeit, neu: Wert) -> None:
    """Nur bei Ladeart laedt (24.11.2026); neuer Faktor erst ab 0,002 Abstand."""
    k_neu = punkte_je_kwh(_f(zahl(neu.zustand), 0.0))
    p = _wz(w.q.leistung)
    if p is None or not p > 1:
        return
    if abs(k_neu - _f(w.z.punkte_je_kwh, 0.0)) < 0.002:
        return
    if w.z.ladeart != "laedt":
        return
    w.setze(punkte_je_kwh=k_neu)
    w.notiere(f"58 Punkte je kWh {k_neu}")


# --------------------------------------------------------------------------------------------------------------
# 76 Voll-Anker bei Tibber 100 %
# --------------------------------------------------------------------------------------------------------------
def _voll(w: _Arbeit) -> None:
    """Box "Fahrzeug pausiert" und Tibber 100, juenger als 60 min: Anker 100 (14.11.2026: "okay einbauen")."""
    q = w.q
    tb = q.tibber
    if _text(q.box) != BOX_PAUSIERT or tb is None or tb.zustand != "100" or q.jetzt - tb.geaendert >= 3600:
        return
    g = w.z.geschaetzt
    zr = _zaehler_da(q)
    if g is None or not g < 100 or zr is None:
        return
    _topf_anker(w)
    w.setze(anker=100.0, zaehler_anker=zr, anker_zeit=q.jetzt, quelle="voll")
    w.notiere("76 voll -> Anker 100")


# --------------------------------------------------------------------------------------------------------------
# 81 Versatz zur Anzeige (Tibber gegen App)
# --------------------------------------------------------------------------------------------------------------
def _versatz(w: _Arbeit, ausloeser: str) -> None:
    """Das letzte gueltige Paar gilt (23.11.2026). Kommt es durch einen neuen Tibber-Wert und stammt der Anker vom
    jetzigen App-Wert, zieht der Anker auf App + neuen Versatz nach."""
    q = w.q
    p = paar(w.z, q)
    if not _gueltig(p):
        return
    w.setze(versatz=p, versatz_zeit=q.jetzt)
    w.notiere(f"81 Versatz {p:+.2f} ({ausloeser})")
    a = q.app
    if (ausloeser == "tibber" and w.z.quelle == "app" and a is not None and a.zahl is not None
            and abs(a.geaendert - w.z.anker_zeit) < 1.5):
        w.setze(anker=round(min(max(a.zahl + p, 0.0), 100.0), 2))
        w.notiere(f"81 Anker nachgezogen -> {w.z.anker}")


# --------------------------------------------------------------------------------------------------------------
# 82 Boxstrom nach Ladeart aufteilen (mode queued)
# --------------------------------------------------------------------------------------------------------------
def _boxstrom(w: _Arbeit, auftrag: Auftrag) -> None:
    if w.z.boxstrom is not None:
        if len(w.z.warteschlange) < WARTESCHLANGE_MAX:
            w.setze(warteschlange=w.z.warteschlange + (auftrag,))
        return
    _boxstrom_beginnt(w, auftrag)


def _boxstrom_beginnt(w: _Arbeit, auftrag: Optional[Auftrag]) -> None:
    """Startet Laeufe, bis einer auf eine Wartezeit trifft oder die Warteschlange leer ist."""
    while auftrag is not None:
        if _boxstrom_lauf(w, auftrag):
            return
        auftrag = None
        if w.z.warteschlange:
            auftrag = w.z.warteschlange[0]
            w.setze(warteschlange=w.z.warteschlange[1:])


def _boxstrom_lauf(w: _Arbeit, auftrag: Auftrag) -> bool:
    """Ein Lauf bis zur ersten Wartezeit. True, wenn er wartet."""
    q = w.q
    a = auftrag.ausloeser
    if a == "zaehler":
        # 24.11.2026: 1 s warten, der Zaehler kommt Millisekunden vor der neuen Ladeart
        w.setze(boxstrom=Lauf(auftrag, "zaehler"))
        w.termin(q.jetzt + 1, "boxstrom")
        return True
    if a == "klasse":
        neu = auftrag.neu.zustand if auftrag.neu is not None else "unknown"
        offen = _f(w.z.offen, 0.0)
        if neu in AKTIV:
            w.setze(klasse=neu)
        if offen > 0 and neu in ("laedt", "heizt", "nebenverbrauch", "aus"):
            if neu == "laedt":
                ziel = "fenster" if im_fenster(q) else "laden"
            else:
                ziel = "heizen" if neu == "heizt" else "neben"
            if ziel == "fenster" and _f(w.z.fenster, 0.0) <= 0:
                w.setze(boxstrom=Lauf(auftrag, "klasse", offen=offen, ziel=ziel))
                w.termin(q.jetzt + 2, "boxstrom")
                return True
            _umbuchen(w, ziel, offen)
        return False
    if w.z.fenster is None or not w.z.fenster > 0:
        return False
    w.setze(boxstrom=Lauf(auftrag, "fenster"))
    w.termin(q.jetzt + (62 if a == "fenster_neustart" else 2), "boxstrom")
    return True


def _boxstrom_weiter(w: _Arbeit) -> None:
    lauf = w.z.boxstrom
    if lauf is None:
        return
    if lauf.schritt == "zaehler":
        _zaehler_buchen(w, lauf.auftrag)
    elif lauf.schritt == "klasse":
        _fenster_merken(w)
        _umbuchen(w, lauf.ziel, lauf.offen)
    else:
        _fenster_teilen(w, lauf.auftrag)
    w.setze(boxstrom=None)
    naechster = None
    if w.z.warteschlange:
        naechster = w.z.warteschlange[0]
        w.setze(warteschlange=w.z.warteschlange[1:])
    _boxstrom_beginnt(w, naechster)


def _umbuchen(w: _Arbeit, ziel: str, offen: float) -> None:
    w.setze(**{ziel: round(_f(getattr(w.z, ziel), 0.0) + offen, 3)})
    w.setze(offen=0.0)
    w.notiere(f"82 offen {offen:.3f} -> {ziel}")


def _fenster_merken(w: _Arbeit) -> None:
    """Beginn des Zurueckhaltens im Vorklima-Fenster: Tibber-Ladestand und Zeit (25.11.2026)."""
    w.setze(fenster_start=f"{_f(_wz(w.q.tibber), -1.0)!r};{int(round(w.q.jetzt))}")


def topf_fuer_schritt(z: Zustand, q: Quellen) -> str:
    """In welchen Topf ein Zaehlerschritt geht (laden, heizen, neben, offen, fenster)."""
    la = z.ladeart if z.ladeart is not None else "unknown"
    aktiv = la in AKTIV
    nachzuegler = not aktiv and z.ladeart is not None and (q.jetzt - z.ladeart_seit) <= 300
    c = la if aktiv else (z.klasse if nachzuegler else "nebenverbrauch")
    topf = "neben" if (not aktiv and c == "startet") else TOPF_DER_LADEART.get(c, "neben")
    if topf == "laden" and la == "laedt" and im_fenster(q):
        topf = "fenster"
    return topf


def _zaehler_buchen(w: _Arbeit, auftrag: Auftrag) -> None:
    """Zaehlerschritt in den Topf der Ladeart (23.11.2026). Nur Schritte ueber 0 und bis 5 kWh zaehlen.

    Nach dem Ende (aus) in den Topf der letzten Ladeart, aber nur bis 5 min nach ihrem Wechsel, sonst Nebenverbrauch
    (24.11.); was nie als Laden bestaetigt war (startet), geht in den Nebenverbrauch. Im Vorklima-Fenster geht
    "laedt" in das Fenster (25.11.).
    """
    q, z = w.q, w.z
    neu = _f(zahl(auftrag.neu.zustand) if auftrag.neu is not None else None, -1.0)
    vorher = _f(z.zaehlerstand, -1.0)
    d = round(neu - vorher, 3) if (neu >= 0 and vorher >= 0) else 0.0
    topf = topf_fuer_schritt(z, q)
    if topf == "fenster" and 0 < d <= 5 and _f(z.fenster, 0.0) <= 0:
        _fenster_merken(w)
    if 0 < d <= 5:
        w.setze(**{topf: round(_f(getattr(w.z, topf), 0.0) + d, 3)})
    if neu >= 0:
        w.setze(zaehlerstand=neu)


def fenster_bereit(z: Zustand, q: Quellen, ausloeser: str) -> bool:
    """Erst teilen, wenn Laden und Klimatisierung nicht mehr gemischt laufen."""
    la_jetzt = z.ladeart if z.ladeart is not None else "unknown"
    la_seit = (q.jetzt - z.ladeart_seit) if z.ladeart is not None else 9999.0
    return ausloeser == "fenster_teilen" or not im_fenster(q) or (la_jetzt != "laedt" and la_seit >= 180)


def fenster_teilung(z: Zustand, q: Quellen) -> Tuple[float, float, bool]:
    """(Laden, Klimatisierung, Anker danach) fuer das Zurueckgehaltene."""
    p = _f(z.fenster, 0.0)
    s = z.fenster_start
    s0 = _f(zahl(s.split(";")[0]), -1.0)
    t0 = _f(zahl(s.split(";")[1] if ";" in s else 0), 0.0)
    s1 = _f(_wz(q.tibber), -1.0)
    k = _f(z.punkte_je_kwh, K_STANDARD)
    c = round(min(max((s1 - s0) / k, 0.0), p), 3) if (0 < s0 <= 100 and 0 < s1 <= 100 and k > 0) else 0.0
    h = round(max(p - c, 0.0), 3)
    return c, h, c > 0 and t0 > 0 and z.anker_zeit >= t0


def _fenster_teilen(w: _Arbeit, auftrag: Auftrag) -> None:
    """Zurueckgehaltenes nach dem Tibber-Ladestand teilen (25.11.2026).

    Laden = Anstieg laut Tibber / Punkte je kWh, hoechstens das Zurueckgehaltene, der Rest Klimatisierung. Erst,
    wenn Laden und Klimatisierung nicht mehr gemischt laufen. Setzte nach dem Beginn ein Anker aus einem Messwert,
    rueckt der Topf-Anker um den Ladeanteil mit.
    """
    q, z = w.q, w.z
    if not fenster_bereit(z, q, auftrag.ausloeser):
        return
    p = _f(z.fenster, 0.0)
    c, h, anker_danach = fenster_teilung(z, q)
    if c > 0:
        w.setze(laden=round(_f(w.z.laden, 0.0) + c, 3))
    if anker_danach:
        w.setze(topf_anker=round(_f(w.z.topf_anker, 0.0) + c, 3))
    if h > 0:
        w.setze(heizen=round(_f(w.z.heizen, 0.0) + h, 3))
    w.setze(fenster=round(max(_f(w.z.fenster, 0.0) - p, 0.0), 3), fenster_start="")
    w.notiere(f"82 Fenster {p:.3f} kWh: Laden {c:.3f}, Klimatisierung {h:.3f}")


# --------------------------------------------------------------------------------------------------------------
# 85 Eichpunkt beim Selbststopp (mode single, 5 s Wartezeit)
# --------------------------------------------------------------------------------------------------------------
def _eichpunkt(w: _Arbeit) -> None:
    """Hoert das Auto selbst auf zu laden, steht es auf seinem Ziel (25.11.2026: "wie ein Eichpunkt")."""
    q = w.q
    if w.z.eichpunkt_laeuft or _text(q.freigabe) != "on":
        return
    soll = _wz(q.ziel)
    if soll is None or not (49 < soll < 100.5) or _zaehler_da(q) is None:
        return
    w.setze(eichpunkt_laeuft=True)
    w.termin(q.jetzt + 5, "eichpunkt")


def app_frisch(q: Quellen) -> bool:
    """Ein App-Wert, hoechstens 2 min alt (Eichpunkt: dann auch der Versatz neu)."""
    a = q.app
    return a is not None and a.zahl is not None and (q.jetzt - a.gemeldet) <= 120


def eichpunkt_gilt(q: Quellen) -> bool:
    """5 s nach dem Stopp: Box gibt noch frei, Auto steckt, Tibber meldet das Ziel (hoechstens 1 Punkt darunter)."""
    soll = _f(_wz(q.ziel), 0.0)
    tibber = _f(_wz(q.tibber), -1.0)
    return _text(q.freigabe) == "on" and _text(q.box) not in BOX_OHNE_AUTO and soll - 1 <= tibber <= 100


def _eichpunkt_weiter(w: _Arbeit) -> None:
    q = w.q
    w.setze(eichpunkt_laeuft=False)
    soll = _f(_wz(q.ziel), 0.0)
    frisch = app_frisch(q)
    if not eichpunkt_gilt(q):
        return
    _topf_anker(w)
    w.setze(anker=soll)
    zr = _wz(q.zaehler)
    if zr is None:
        w.notiere("85 Eichpunkt abgebrochen: Zaehler der Box fehlt")
        return
    w.setze(zaehler_anker=zr, anker_zeit=q.jetzt, quelle="eichpunkt")
    w.notiere(f"85 Eichpunkt -> Anker {soll:g}")
    app = _f(_wz(q.app), 0.0)
    if frisch and abs(soll - app) <= 12:
        w.setze(versatz=round(soll - app, 2), versatz_zeit=q.jetzt)
        w.notiere(f"85 Versatz {w.z.versatz:+.2f}")


# --------------------------------------------------------------------------------------------------------------
# Vorklimatisierung (zieht spaeter um): Anker festhalten
# --------------------------------------------------------------------------------------------------------------
def roh_schaetzung(z: Zustand, q: Quellen) -> float:
    """Wie die Vorklimatisierung `roh` rechnet: die Schaetzung ohne Deckel, auf 3 Stellen; -1 ohne Toepfe und ohne Zaehler."""
    k = _f(z.punkte_je_kwh, K_STANDARD)
    a = _f(z.anker, 0.0)
    z0 = _f(z.zaehler_anker, 0.0)
    zr = _wz(q.zaehler)
    if z.laden is not None and z.offen is not None and z.topf_anker is not None:
        return round(a + max(z.laden + z.offen - z.topf_anker, 0.0) * k, 3)
    if zr is not None:
        return round(a + max(zr - z0, 0.0) * k, 3)
    return -1.0


def vorklima_haelt(alt: Optional[Wert], neu: Optional[Wert], gesch: Optional[float], roh: float, zr: Optional[float]) -> bool:
    """Weg 1 der Uebernahme (30.11.2026; der Wallbox-Chat hat die Bedingung am 30.11. aus actions[2] der
    Vorklimatisierung nachgelesen): `unser and (beenden or von_hand) and zr | is_number and gesch >= 0 and roh > gesch + 0.05`.
    unser: der Merker vor dem Wechsel beginnt mit einer Ziffer ("Zeit;Ziel"; der Deckel steht darin, also der Wert vor dem
    Wechsel). Beenden oder von Hand: er wechselt auf leer oder "hand" (Starten und Uebernehmen setzen eine Ziffer)."""
    return (_passt(r"^[0-9]", _text(alt)) and not _passt(r"^[0-9]", _text(neu)) and zr is not None
            and gesch is not None and gesch >= 0 and roh > gesch + 0.05)


def _vorklima_ende(w: _Arbeit, alt: Optional[Wert], neu: Optional[Wert]) -> None:
    """Am Ende eines eigenen Vorklima-Fensters den Anker auf die gekappte Schaetzung: Topf-Anker, Anker, Zaehler-Anker, Quelle
    vorklima, in dieser Reihenfolge; die Anker-Zeit bleibt (sonst schaerfte das Fahrtenbuch anders nach, Wallbox-Chat 30.11.)."""
    gesch = w.z.geschaetzt  # noch mit dem Deckel des alten Merkers gerechnet
    zr = _wz(w.q.zaehler)
    roh = roh_schaetzung(w.z, w.q)
    if not vorklima_haelt(alt, neu, gesch, roh, zr):
        return
    _topf_anker(w)
    w.setze(anker=gesch, zaehler_anker=zr, quelle="vorklima")
    w.notiere(f"Vorklima-Ende: Anker festgehalten bei {gesch} (ohne Deckel {roh})")


def _anker_halten(w: _Arbeit) -> None:
    """Heute setzt die Vorklimatisierung am Ende den Anker auf die gekappte Schaetzung (Quelle vorklima)."""
    g = w.z.geschaetzt
    zr = _wz(w.q.zaehler)
    if g is None or zr is None:
        return
    _topf_anker(w)
    w.setze(anker=g, zaehler_anker=zr, quelle="vorklima")
    w.notiere(f"Vorklima: Anker festgehalten bei {g}")


# --------------------------------------------------------------------------------------------------------------
# Ablauf
# --------------------------------------------------------------------------------------------------------------
def _ladeart_neu(w: _Arbeit, ausloesen: bool = True) -> None:
    """Die Vorlage Ladeart rechnet neu; ein Wechsel stoesst die Automation 82 an (klasse, nach 3 min fenster_pruefen)."""
    neu = ladeart(w.z, w.q)
    alt = w.z.ladeart
    if neu == alt:
        return
    w.setze(ladeart=neu, ladeart_seit=w.q.jetzt)
    w.notiere(f"Ladeart {alt} -> {neu}")
    if not ausloesen:
        return
    jetzt = w.q.jetzt
    _boxstrom(w, Auftrag("klasse", jetzt, Wert(neu, jetzt, jetzt), None if alt is None else Wert(alt, jetzt, jetzt)))
    if neu != "laedt":
        w.termin(jetzt + 180, "ladeart_3min", marke=jetzt)


def _wechsel(w: _Arbeit, e: Ereignis) -> None:
    q = w.q
    name, alt, neu = e.quelle, e.alt, e.neu
    if name == "vorklima_merker" and not e.still and neu is not None:
        _vorklima_ende(w, alt, neu)  # zuerst, mit dem Stand vor dem Wechsel: in HA laeuft der Block vor dem neuen Merker
    if name in LADEART_EINGAENGE:
        _ladeart_neu(w, ausloesen=not e.still)
    w.setze()
    if e.still or neu is None:
        return
    jetzt = q.jetzt
    if name == "app":
        _anker_app(w, alt, neu)  # 52
    if name == "freigabe" and _von_nach(alt, neu, "on", "off"):
        _pause_beginnt(w)  # 54
    if (name in ("app", "app_ladestatus", "app_reichweite") and w.z.pause_seit is not None
            and neu.zustand not in NICHT_DA):
        w.setze(pause_seit=None, pause_um="")  # 54: wait_for_trigger erfuellt, keine Meldung
    if name == "tibber":
        _rueckfall(w, "tibber", neu)  # 57
    if name == "zuendung" and _von_nach(alt, neu, "on", "off"):
        w.termin(neu.geaendert + 240, "abgestellt_4", marke=neu.geaendert)  # 57
        w.termin(neu.geaendert + 600, "abgestellt_10", marke=neu.geaendert)
    if name == "leistung":
        _punkte(w, neu)  # 58
    if (name == "box" and _nach(alt, neu, BOX_PAUSIERT)) or (name == "tibber" and _nach(alt, neu, "100")):
        _voll(w)  # 76
    if name in ("app", "tibber"):
        _versatz(w, name)  # 81
    if name == "zaehler":
        _boxstrom(w, Auftrag("zaehler", jetzt, neu, alt))  # 82
    if name == "auto_laedt" and _von_nach(alt, neu, "on", "off"):
        _boxstrom(w, Auftrag("fenster_teilen", jetzt, neu, alt))
    if name == "vorklima_fenster" and _nach(alt, neu, "off"):
        _boxstrom(w, Auftrag("fenster_pruefen", jetzt, neu, alt))
    if name == "vorklima_merker":
        _boxstrom(w, Auftrag("fenster_pruefen", jetzt, neu, alt))
    if name == "auto_laedt" and _von_nach(alt, neu, "on", "off"):
        _eichpunkt(w)  # 85


def _termin(w: _Arbeit, t: Termin) -> None:
    q, z = w.q, w.z
    if t.art in ("abgestellt_4", "abgestellt_10"):
        zd = q.zuendung
        if zd is not None and zd.zustand == "off" and zd.geaendert == t.marke:
            _rueckfall(w, t.art, zd)
    elif t.art == "ladeart_3min":
        if z.ladeart is not None and z.ladeart != "laedt" and z.ladeart_seit == t.marke:
            _boxstrom(w, Auftrag("fenster_pruefen", t.zeit))
    elif t.art == "boxstrom":
        _boxstrom_weiter(w)
    elif t.art == "eichpunkt":
        _eichpunkt_weiter(w)
    elif t.art == "meldung":
        if z.pause_seit is not None and z.pause_seit == t.marke:
            _pause_meldung(w)


def _termine_abarbeiten(w: _Arbeit) -> None:
    """Termine, deren Zeit gekommen ist, in ihrer Reihenfolge; jeder rechnet mit seiner eigenen Zeit."""
    jetzt = w.q.jetzt
    while True:
        dran = [t for t in w.z.termine if t.zeit <= jetzt]
        if not dran:
            break
        t = min(dran, key=lambda x: (x.zeit, x.nr))
        w.z = replace(w.z, termine=tuple(x for x in w.z.termine if x.nr != t.nr))
        q = w.q
        w.q = replace(q, jetzt=t.zeit)
        frei, w.frei = w.frei, True  # Teil 4 (Saat 3): in HA aus einem Zeitgeber, nicht im Verteilen eines Ereignisses
        _termin(w, t)
        w.frei = frei
        w.q = q


def _start(w: _Arbeit) -> None:
    """HA (und damit FOXhome) startet: laufende Ablaeufe und Termine sind weg. Die Vorlagen Ladeart und Ladestand geschaetzt behalten
    ihren Zustand: HA stellt sie als RestoreSensor wieder her und rechnet sie beim Start mit this.state neu (Teil 4, Fund 3; bis dahin
    rechnete der Kern hier ohne this.state). Ihr letzter Wechsel (last_changed) ist danach der Start, denn HA schreibt sie neu.
    Die Automation 82 prueft nach 1 min das Zurueckgehaltene (fenster_neustart)."""
    w.z = replace(w.z, ladeart_seit=w.q.jetzt, termine=(), boxstrom=None, warteschlange=(),
                  eichpunkt_laeuft=False, pause_seit=None, pause_um="")
    _ladeart_neu(w, ausloesen=False)
    w.setze()
    _boxstrom(w, Auftrag("fenster_neustart", w.q.jetzt))


def _neu_geladen(w: _Arbeit) -> None:
    """FOXhome wurde bei laufendem HA neu geladen (Umschalten der Uebernahme, Teil 4): fuer HAs Vorlagen ist nichts geschehen. Sie behalten
    Zustand und letzten Wechsel und rechnen erst beim naechsten Wechsel einer ihrer Entitaeten oder zur vollen Minute neu. Laufende
    Ablaeufe und Termine sind weg wie beim Start; die Automation 82 prueft wie bisher nach 1 min das Zurueckgehaltene."""
    w.z = replace(w.z, termine=(), boxstrom=None, warteschlange=(), eichpunkt_laeuft=False, pause_seit=None, pause_um="")
    _boxstrom(w, Auftrag("fenster_neustart", w.q.jetzt))


def schritt(z: Zustand, q: Quellen, e: Ereignis) -> Ergebnis:
    """Ein Ereignis verarbeiten. `q` ist der Stand nach dem Ereignis (bei "wechsel" also mit dem neuen Wert)."""
    w = _Arbeit(z, q)
    _termine_abarbeiten(w)
    if e.art == "start":
        _start(w)
    elif e.art == "neu_geladen":
        _neu_geladen(w)
    elif e.art == "wechsel":
        _wechsel(w, e)
    elif e.art in ("minute", "attribute"):
        # Die Vorlage Ladeart rechnet neu zur vollen Minute (now()) und, wie bei jedem state_changed in HA, wenn sich nur Attribute
        # einer ihrer Entitaeten aendern (Teil 4); die Ausloeser der Automationen hoeren auf Attribute nicht
        if e.art == "minute" or e.quelle in LADEART_EINGAENGE:
            _ladeart_neu(w)
        w.setze()
    elif e.art == "anker_halten":
        _anker_halten(w)
    elif e.art == "von_hand":
        _von_hand(w, e.neu)
    if e.art in ("start", "minute") or (e.art in ("wechsel", "attribute") and e.quelle == "auto_laedt"):
        # Vorlage "Ladeart vom Auto" (Teil 4, Fund 2): HA rechnet sie beim Start, zur vollen Minute (now()) und bei jedem Wechsel ihrer
        # einzigen Entitaet neu, auch nur der Attribute (last_reported allein ist kein Wechsel); nicht bei Wechseln anderer Quellen
        w.z = replace(w.z, vom_auto=ladeart_vom_auto(w.q))
    _termine_abarbeiten(w)
    # Teil 4 (Saat 3): was HAs Vorlage im Schritt zeigte; der letzte Stand faellt weg, wenn der Endstand dieselbe Schaetzung traegt
    zwischen = w.stufen[:-1] if w.stufen and w.stufen[-1].geschaetzt == w.z.geschaetzt else w.stufen
    return Ergebnis(w.z, tuple(w.meldungen), tuple(w.spur), tuple(zwischen))


def _von_hand(w: _Arbeit, neu: Optional[Wert]) -> None:
    """Stufe 5c2b (12.12.2026): Berichtigung von Hand (Dienst foxhome.ladestand_setzen, Prozent in der Display-Skala). Bis dahin schrieb
    man den Helfer des Ankers; seitdem steht der Ladestand sofort auf dem Wert: Topf-Anker und Zaehler-Anker auf den Stand von jetzt (wie
    bei jedem Anker), Anker-Zeit jetzt, Quelle "hand". Ohne Zaehler (oder bei 0) bleibt der alte Zaehler-Anker; die Schaetzung rechnet
    dann ohne den alten Stand (wie die Vorlage ohne Zaehler) und zeigt den Anker. Ein laufender Ablauf (Eichpunkt, Boxstrom) laeuft
    weiter."""
    p = None if neu is None else neu.zahl
    if p is None or p != p:
        return
    _topf_anker(w)
    zr = _zaehler_da(w.q)
    w.setze(anker=round(min(max(p, 0.0), 100.0), 2), anker_zeit=w.q.jetzt, quelle="hand", geschaetzt=None,
            **({"zaehler_anker": zr} if zr is not None else {}))
    w.notiere(f"von Hand -> Anker {w.z.anker:g}")


def naechster_termin(z: Zustand) -> Optional[float]:
    return min((t.zeit for t in z.termine), default=None)
