"""FOXcar Fahrtenbuch: schritt(zustand, quellen, ereignis) -> ergebnis. Eine reine Rechnung ohne Home Assistant.

Baustein 4a des Umzugs der Auto-Logik nach FOXhome (Plan docs/baustein4_fahrtenbuch_pv_plan_2026-12-01.md, angenommen am 01.12.2026).
Nachgebildet sind die 11 Automationen des Fahrtenbuchs und die drei Skripte, die sie aufrufen, eins zu eins (Plan,
Entscheidung 2: mit allen Regeln, den drei Wegen zum Fahrtbeginn und dem Kurzbefehl als Quelle). Vorlage ist der Wortlaut in HA
(uebergabe_foxcar_2026-11-25/automations_jetzt.yaml, am 01.12. gleich der Datei auf der Anlage) und die drei Skripte auf der Anlage
(osm_adresse.py, fahrt_teilen.py, standzeit.py). Die Regeln im Wortlaut stehen in den Beschreibungen der
Automationen und in der Uebergabe (Abschnitt "Fahrtenbuch"); hier steht bei jeder Regel ihr Datum.

  Fahrt beginnt (CarPlay)                  queued 5    Kurzbefehl "verbunden": 20 s warten, Beginn, Ort, km der EU-Daten (03.11.)
  Fahrt endet (CarPlay)                    parallel 5  Kurzbefehl "getrennt" (20 s auf "verbunden" warten) oder Nachtrag des Endes
  km-Stand zuordnen                        queued 5    km der EU-Daten oder von Hand der Fahrt in ihrer Luecke zuordnen (03.11.)
  Liegengebliebenes nachts abschliessen    single      03:30: nach 12 h ohne km schreiben, Fahrt ohne Ende verwerfen
  Eintrag schreiben                        queued 10   Termin im Kalender; eine Tracker-Fahrt vorher an Halten mit Wende teilen
  Fahrt endet ohne CarPlay-Signal          single      App 15 min still, iPhone 10 min ohne Standort: Ende nachtragen
  Fahrt beginnt ohne Bluetooth-Signal      queued 10   App wach, iPhone frisch und ueber 500 m vom Parkplatz: Ersatzstart
  Ladestand am Beginn nachschaerfen        queued 10   erster frischer Wert in den ersten 5 min, wenn der alte ueber 1 h alt war
  Fahrt beginnt (Zuendung)                 queued 5    Zuendung an, dann die erste Bewegung (09.11., 11.11.; wartet bis 12 h)
  Fahrt endet (Zuendung)                   parallel 5  Zuendung aus oder Start von HA (28.11.: stop), Ort ueber OpenStreetMap
  Standzeit buchen                         parallel 5  Standverbrauch und Standklimatisierung zwischen zwei Fahrten (24.11.)

Die Skripte sind Teil des Kerns: `osm_position` und `osm_ort` (osm_adresse.py), `grenzen` (fahrt_teilen.py) und `buchen`
(standzeit.py), jeweils so nah am Wortlaut wie moeglich. Teilen und Standzeit rechnen ueber eine Spur, die der Kern erfragt (Aufruf
"frage", Art "spur_teilen" oder "spur_standzeit"); die Spur liefert, wer ausfuehrt, aus dem Verlauf von HA: je Rolle alle Zeilen ab
`ab` und die letzte davor, Zeilen wie im Recorder ([Zeit, Zustand, Attribute]). OpenStreetMap fragt, wer ausfuehrt (Art "osm", die
Position schon gerundet); die Antwort von Nominatim liest der Kern. Eine Frage ohne Antwort endet nach ihrer Frist wie im Skript.

Ereignisse wie in HA: der Wechsel einer Quelle ("wechsel", alt und neu mit Attributen; ein Melden ohne Wechsel ist keiner), ein
Ereignis auf dem Bus ("ereignis": Kurzbefehl, Nachtraege von Hand), die Antwort auf eine Frage ("antwort"), Start und Stopp von HA.
Die Zeit (Warten, Fristen, 03:30, die volle Minute der Vorlage "ohne CarPlay-Signal") rechnet der Kern selbst; wer ausfuehrt, ruft
`schritt` spaetestens zu `naechster_termin`. Ein Termin laeuft wie in HA eine Spur spaeter als seine Marke (SPAET). Heraus kommen
die Dienstaufrufe, die HA heute macht, als Daten (`Aufruf`): Merkzettel und Parkplatz setzen, die Ereignisse der Automationen
untereinander, Termine im Kalender, eine Meldung, Fragen.

Reihenfolge: Ein Ausloeser startet die Automationen in ihrer Reihenfolge in automations.yaml, jeder Lauf rechnet bis zu seinem
ersten Warten. Was ein Lauf ausloest (Ereignis, Wechsel eines Merkzettels), kommt danach an die Reihe, wie der Bus von HA es
hinten anstellt; ein Warten, das sich erfuellt, geht danach weiter. queued: ein Lauf nach dem anderen, hoechstens max zusammen;
parallel: hoechstens max zugleich; single: waehrend eines Laufs faellt der Ausloeser weg. Ein Stopp von HA beendet alle Laeufe; die
Merkzettel bleiben (die Helfer stellen sich nach dem Start wieder her).

Werte wie in HA: Vorlagen geben Text, HA liest ihn als Zahl, Liste oder Woerterbuch zurueck (`wie_ha`), Merkzettel schreibt es als
JSON ohne Leerzeichen (orjson), `float(x)` gibt bei Fehlern den Ersatz unveraendert zurueck (-1 bleibt eine ganze Zahl), `round` gibt
bei 0 Stellen eine ganze Zahl. Ein Fehler in einer Vorlage beendet den Lauf, in einer if-Bedingung gilt sie als falsch.

Nicht geraetespezifisch (Regel 18.09.): Der Kern kennt Rollen, keine Entitaeten; die Namen setzt die Integration.
"""

from __future__ import annotations

import ast
import json
import math
import re
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from .zeit import ZONE

# --------------------------------------------------------------------------------------------------------------
# Automationen: Reihenfolge in automations.yaml, Modus, max
# --------------------------------------------------------------------------------------------------------------
BEGINNT_CARPLAY = "beginnt_carplay"
ENDET_CARPLAY = "endet_carplay"
KM_ZUORDNEN = "km_zuordnen"
NACHTS = "nachts"
EINTRAG = "eintrag"
OHNE_SIGNAL = "ohne_signal"
OHNE_BT = "ohne_bt"
NACHSCHAERFEN = "nachschaerfen"
BEGINNT_ZUENDUNG = "beginnt_zuendung"
ENDET_ZUENDUNG = "endet_zuendung"
STANDZEIT = "standzeit"
MODUS = {
    BEGINNT_CARPLAY: ("queued", 5),
    ENDET_CARPLAY: ("parallel", 5),
    KM_ZUORDNEN: ("queued", 5),
    NACHTS: ("single", 1),
    EINTRAG: ("queued", 10),
    OHNE_SIGNAL: ("single", 1),
    OHNE_BT: ("queued", 10),
    NACHSCHAERFEN: ("queued", 10),
    BEGINNT_ZUENDUNG: ("queued", 5),
    ENDET_ZUENDUNG: ("parallel", 5),
    STANDZEIT: ("parallel", 5),
}
REIHE = tuple(MODUS)

# Merkzettel (input_text) und ihre Laenge in HA (max); ein laengerer Wert wird nicht geschrieben (HA warnt nur)
LAUFEND, WARTET, WARTET2, PARKPLATZ, APP_WACH, STANDZEIT_MERK = "laufend", "wartet", "wartet2", "parkplatz", "app_wach", "standzeit"
MERK_MAX = {LAUFEND: 255, WARTET: 255, WARTET2: 255, PARKPLATZ: 150, APP_WACH: 100, STANDZEIT_MERK: 255}
# Parkplatz (input_number): Grenzen wie in HA; ausserhalb wirft set_value, der Lauf endet
BREITE, LAENGE = "breite", "laenge"
ZAHL_GRENZEN = {BREITE: (-90.0, 90.0), LAENGE: (-180.0, 180.0)}

# Ereignisse auf dem Bus (Rollen; die Namen in HA setzt die Integration)
VERBUNDEN = "carplay_verbunden"
GETRENNT = "carplay_getrennt"
ENDE_NACHTRAGEN = "ende_nachtragen"
KM_NACHTRAGEN = "km_nachtragen"
START_LADESTAND = "start_ladestand_nachtragen"
EINTRAG_EREIGNIS = "eintrag"

NICHT_IN_ZONE = ("not_home", "unknown", "unavailable", "")
UNBEKANNTER_ORT = "unbekannter Ort"
ZUHAUSE = "Zuhause"
ZWOELF_H = 43200
WEIT_WEG = 9999999999  # anker_bis ohne Grenze
SPAET = 1e-6  # ein Termin laeuft in HA ein paar ms nach seiner Marke; 1 us genuegt fuer die Vergleiche
UHR_VERSATZ = 0.05  # Ausloeser zur Uhrzeit (03:30, die volle Minute der Vorlage mit now()) laufen in HA 50-500 ms spaeter (zufaellig je Lauscher)
NACHTS_UM = (3, 30)
OHNE_SIGNAL_APP_S = 900  # "Fahrt endet ohne CarPlay-Signal": die App im Auto so lange still,
OHNE_SIGNAL_IPHONE_S = 600  # das iPhone so lange ohne neuen Standort,
OHNE_SIGNAL_NACH_BEGINN_S = 120  # und die App hat mehr als 2 min nach dem Beginn noch gemeldet
FRAGE_FRIST = {"osm": 15.0, "spur_teilen": 60.0, "spur_standzeit": 60.0}  # urlopen 15 s, shell_command 60 s


# --------------------------------------------------------------------------------------------------------------
# Eingaben, Zustand, Ergebnis
# --------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Stand:
    """Ein Zustand wie in HA: Text, Attribute, last_changed, last_updated, last_reported (Sekunden)."""

    zustand: str
    attr: Dict[str, Any] = field(default_factory=dict)
    geaendert: float = 0.0
    aktualisiert: float = 0.0
    gemeldet: float = 0.0


@dataclass(frozen=True)
class Namen:
    """Was in Meldungen steht; die Integration setzt es (im Kern steht kein Auto, Regel 18.09.)."""

    meldung_titel: str = "Fahrtenbuch"
    meldung_id: str = "fahrtenbuch_ohne_ende"


@dataclass(frozen=True)
class Quellen:
    """Was die Automationen lesen, als Zustand wie in HA (mit Attributen). Fehlt eine Entitaet, steht None."""

    jetzt: float
    tracker: Optional[Stand] = None  # Tracker im Auto: Zone; ignition, odometer (m), latitude, longitude
    bewegung: Optional[Stand] = None  # Tracker: Bewegung an/aus
    tempo: Optional[Stand] = None  # Tracker: km/h
    zuendung: Optional[Stand] = None  # Vorlage Zuendung (ignition == true), an/aus
    iphone: Optional[Stand] = None  # iPhone: Zone; latitude, longitude, gps_accuracy
    adresse: Optional[Stand] = None  # iPhone: Geocoded Location; Name, Locality
    app: Optional[Stand] = None  # App im Auto: Ladestand roh
    schaetzung: Optional[Stand] = None  # Ladestand geschaetzt (Display-Skala)
    anker_zeit: Optional[Stand] = None  # Zeit des letzten frischen Ladestands (input_datetime; Attribut timestamp)
    anker: Optional[Stand] = None  # letzter frischer Ladestand (input_number)
    anzeige_versatz: Optional[Stand] = None
    akku: Optional[Stand] = None  # Akku netto kWh
    km_versatz: Optional[Stand] = None  # Tacho-Abgleich des Trackers (km)
    zaehler: Optional[Stand] = None  # Zaehlerstand der Box (kWh)
    eu_km: Optional[Stand] = None  # km-Stand aus den EU-Daten; Attribut data_captured_at
    namen: Namen = Namen()
    km_faktor: Optional[float] = None  # seit 16.12.2026: EU-km je km des Trackers (km_faktor), None: die Strecke bleibt beim Tracker


@dataclass(frozen=True)
class Ausloeser:
    """Was HA einem Lauf als trigger mitgibt."""

    id: str
    zeit: float
    alt: Optional[Stand] = None  # trigger.from_state
    neu: Optional[Stand] = None  # trigger.to_state
    daten: Dict[str, Any] = field(default_factory=dict)  # trigger.event.data
    gefeuert: float = 0.0  # trigger.event.time_fired


@dataclass(frozen=True)
class Lauf:
    """Ein Lauf einer Automation an seiner Stelle. warten: schlange (queued, noch nicht begonnen), delay, vorlage (wait_template),
    verbunden (wait_for_trigger), antwort (eine Frage)."""

    aut: str
    nr: int
    a: Ausloeser
    stelle: str = "anfang"
    v: Dict[str, Any] = field(default_factory=dict)
    warten: str = "schlange"
    bis: Optional[float] = None
    frage: int = 0
    seit: float = 0.0


@dataclass(frozen=True)
class Zustand:
    # Die Merkzettel (Text wie im Helfer) und der Parkplatz (Zahl als Text wie im Helfer)
    laufend: str = ""
    wartet: str = ""
    wartet2: str = ""
    parkplatz: str = ""
    app_wach: str = ""
    standzeit: str = ""
    breite: str = "0.0"
    laenge: str = "0.0"
    # Vorlage "ohne CarPlay-Signal": letzter Wert und scharf (feuert nur nach einem falschen Wert)
    ohne_signal_wert: Optional[bool] = None
    ohne_signal_scharf: bool = False
    ohne_signal_bis: float = 0.0  # zuletzt gerechnete volle Minute
    # Laufende Ablaeufe
    laeufe: Tuple[Lauf, ...] = ()
    nr: int = 0
    fragen: int = 0
    naechste_nacht: Optional[float] = None
    bereit: bool = True  # HA laeuft
    aus: Tuple[str, ...] = ()  # ausgeschaltete Automationen (in HA seit 09.11. aus, Umstellung auf den Tracker: beide CarPlay-Wege,
    # Ersatzstart, ohne Signal, km; bewusst als Rueckfall, nicht geloescht)


@dataclass(frozen=True)
class Ereignis:
    art: str  # wechsel, ereignis, antwort, start, stopp, zeit, schalten (eine Automation an oder aus: quelle, daten {"an": bool}),
    # anhaengen (FOXhome kommt dazu, waehrend HA schon laeuft: Ausloeser haengen, ohne die Start-Ausloeser)
    quelle: str = ""  # wechsel: Rolle in Quellen; ereignis: Rolle des Ereignisses
    alt: Optional[Stand] = None
    neu: Optional[Stand] = None
    daten: Dict[str, Any] = field(default_factory=dict)
    frage: int = 0  # antwort: Nummer der Frage
    gefeuert: Optional[float] = None  # ereignis: time_fired (sonst jetzt)


@dataclass(frozen=True)
class Aufruf:
    """Ein Dienstaufruf wie in HA. art: setzen (Merkzettel), zahl (Parkplatz), ereignis, kalender, meldung, skript (hier ruft HA ein
    Skript mit diesen Daten auf; der Kern rechnet es selbst), frage (an den, der ausfuehrt). `ziel` ist eine
    Rolle (Merkzettel, Ereignis, Art der Frage). `daten` ist JSON; bei setzen {"value": Text}, bei ereignis die Daten wie HA sie
    weitergibt (ein Merkzettel-Text, den HA als Woerterbuch liest, steht als Woerterbuch)."""

    zeit: float
    quelle: str
    art: str
    ziel: str
    daten: str

    @property
    def inhalt(self) -> Dict[str, Any]:
        return json.loads(self.daten)


@dataclass(frozen=True)
class Ergebnis:
    zustand: Zustand
    aufrufe: Tuple[Aufruf, ...] = ()
    spur: Tuple[str, ...] = ()


class _Abbruch(Exception):
    """Ein Fehler in einer Vorlage oder einem Dienst: der Lauf endet wie in HA."""


# Was in einer Vorlage von HA als Fehler endet (Jinja rechnet mit Python: "1e-05" > 0.5 wirft TypeError)
VORLAGENFEHLER = (_Abbruch, TypeError, ValueError, KeyError, AttributeError, ZeroDivisionError, OverflowError, IndexError)


class _Fehlt:
    """Jinja Undefined: ein fehlender Schluessel."""

    def __repr__(self) -> str:
        return "Undefined"


FEHLT = _Fehlt()


# --------------------------------------------------------------------------------------------------------------
# Werte wie in HA (Jinja und HAs Filter)
# --------------------------------------------------------------------------------------------------------------
_IST_ZAHLTEXT = re.compile(r"^[+-]?(?!0\d)\d*(?:\.\d*)?$")


def wie_ha(text: str) -> Any:
    """Wie HA einen gerechneten Text zurueckliest (homeassistant.helpers.template._parse_result)."""
    if _IST_ZAHLTEXT.match(text):
        if "." in text:
            try:
                return float(text)
            except ValueError:
                pass
        else:
            try:
                return int(text)
            except ValueError:
                pass
    try:
        r = ast.literal_eval(text)
    except (ValueError, TypeError, SyntaxError, MemoryError):
        return text
    if not isinstance(r, (str, complex)) and (not isinstance(r, (int, float)) or isinstance(r, bool)
                                               or _IST_ZAHLTEXT.match(text) is not None):
        return r
    return text


def _wert(x: Any) -> Any:
    """Eine Variable: HA rechnet sie als Text und liest sie zurueck."""
    return wie_ha(_jtext(x).strip())


def _jtext(x: Any) -> str:
    """Wie Jinja einen Wert in Text setzt."""
    if isinstance(x, _Fehlt):
        return ""
    return str(x)


def _states(s: Optional[Stand]) -> str:
    return "unknown" if s is None else s.zustand


def _attr(s: Optional[Stand], k: str) -> Any:
    """`state_attr(...)`: fehlt die Entitaet oder das Attribut, ist es None."""
    if s is None:
        return None
    return s.attr.get(k)


def _attr_fehlt(s: Optional[Stand], k: str) -> Any:
    """`zustand.attributes.k` an einem Zustandsobjekt: fehlt das Attribut, ist es Undefined."""
    if s is None or k not in s.attr:
        return FEHLT
    return s.attr[k]


def _f(x: Any, ersatz: Any) -> Any:
    """HAs Filter `float(ersatz)`: der Ersatz kommt unveraendert zurueck."""
    if isinstance(x, _Fehlt):
        return ersatz
    try:
        return float(x)
    except (TypeError, ValueError):
        return ersatz


def _f_ohne(x: Any) -> float:
    """`| float` ohne Ersatz: ein Fehler beendet den Lauf."""
    r = _f(x, FEHLT)
    if r is FEHLT:
        raise _Abbruch(f"float: {x!r}")
    return r


def _i(x: Any, ersatz: Any = FEHLT) -> Any:
    """HAs Filter `int` (jinja2 do_int, mit Ersatz)."""
    if isinstance(x, _Fehlt):
        if ersatz is FEHLT:
            raise _Abbruch("int: Undefined")
        return ersatz
    try:
        if isinstance(x, str):
            return int(x, 10)
        return int(x)
    except (TypeError, ValueError):
        try:
            return int(float(x))
        except (TypeError, ValueError):
            if ersatz is FEHLT:
                raise _Abbruch(f"int: {x!r}")
            return ersatz


def _rund(x: Any, stellen: int = 0) -> Any:
    """HAs Filter `round` (forgiving_round): bei 0 Stellen eine ganze Zahl, sonst float."""
    try:
        r = round(float(x), stellen)
    except (TypeError, ValueError):
        raise _Abbruch(f"round: {x!r}")
    return int(r) if stellen == 0 else r


def _ist_zahl(x: Any) -> bool:
    """HAs Funktion `is_number`: float() geht und ist endlich (auch True)."""
    if isinstance(x, _Fehlt):
        return False
    try:
        v = float(x)
    except (TypeError, ValueError):
        return False
    return math.isfinite(v)


def _zahltyp(x: Any) -> bool:
    """Jinjas Test `is number`."""
    return isinstance(x, (int, float)) and not isinstance(x, _Fehlt)


def _dt(text: Any) -> Optional[datetime]:
    """HAs parse_datetime fuer einen Text; ohne Zone gilt die Ortszeit."""
    if isinstance(text, datetime):
        t = text
    elif isinstance(text, str):
        try:
            t = datetime.fromisoformat(text.strip())
        except ValueError:
            return None
    else:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=ZONE)
    return t


def _ts(text: Any, ersatz: Any = FEHLT) -> Any:
    """`as_timestamp(text)`; ohne Ersatz beendet ein Fehler den Lauf."""
    t = _dt(text)
    if t is None:
        if ersatz is FEHLT:
            raise _Abbruch(f"as_timestamp: {text!r}")
        return ersatz
    return t.timestamp()


def _iso_lokal(ts: float, ohne_mikro: bool = True) -> str:
    """`(zeit | as_local).replace(microsecond=0).isoformat()` fuer einen Zeitstempel."""
    d = datetime.fromtimestamp(ts, timezone.utc).astimezone(ZONE)
    if ohne_mikro:
        d = d.replace(microsecond=0)
    return d.isoformat()


def _hhmm(ts: float) -> str:
    """`timestamp_custom('%H:%M')`: Ortszeit."""
    return datetime.fromtimestamp(ts, timezone.utc).astimezone(ZONE).strftime("%H:%M")


def _tag(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).astimezone(ZONE).strftime("%Y-%m-%d")


def _json(wert: Any) -> str:
    """HAs `to_json` (orjson): ohne Leerzeichen, Umlaute direkt."""
    return json.dumps(wert, separators=(",", ":"), ensure_ascii=False)


def _merk(text: str) -> Dict[str, Any]:
    """`t | from_json if t.startswith('{') else {}`: kaputtes JSON beendet den Lauf."""
    if not isinstance(text, str) or not text.startswith("{"):
        return {}
    try:
        d = json.loads(text)
    except ValueError:
        raise _Abbruch("from_json")
    if not isinstance(d, dict):
        raise _Abbruch("from_json: kein Objekt")
    return d


def _bool(text_oder_wert: Any) -> bool:
    """Eine Vorlagenbedingung: nur True (oder der Text "true") gilt."""
    if isinstance(text_oder_wert, bool):
        return text_oder_wert
    if isinstance(text_oder_wert, str):
        return text_oder_wert.lower() == "true"
    return False


def _punkt1(x: float) -> str:
    """`('%.1f' | format(x)) | replace('.', ',')`."""
    return ("%.1f" % x).replace(".", ",")


def _wenn(fn: Callable[[], bool]) -> bool:
    """Eine if-Bedingung: ein Fehler in der Vorlage gilt als falsch (HA warnt und nimmt den else-Zweig)."""
    try:
        return bool(fn())
    except VORLAGENFEHLER:
        return False


# Entfernung wie HA: Vincenty (homeassistant.util.location), Ergebnis in km ueber die Einheitenumrechnung
_ACHSE_A = 6378137
_ABPLATTUNG = 1 / 298.257223563
_ACHSE_B = 6356752.314245


def _vincenty(p1: Tuple[float, float], p2: Tuple[float, float]) -> Optional[float]:
    if p1[0] == p2[0] and p1[1] == p2[1]:
        return 0.0
    U1 = math.atan((1 - _ABPLATTUNG) * math.tan(math.radians(p1[0])))
    U2 = math.atan((1 - _ABPLATTUNG) * math.tan(math.radians(p2[0])))
    L = math.radians(p2[1] - p1[1])
    lam = L
    sinU1, cosU1, sinU2, cosU2 = math.sin(U1), math.cos(U1), math.sin(U2), math.cos(U2)
    for _ in range(200):
        sinLam, cosLam = math.sin(lam), math.cos(lam)
        sinSigma = math.sqrt((cosU2 * sinLam) ** 2 + (cosU1 * sinU2 - sinU1 * cosU2 * cosLam) ** 2)
        if sinSigma == 0.0:
            return 0.0
        cosSigma = sinU1 * sinU2 + cosU1 * cosU2 * cosLam
        sigma = math.atan2(sinSigma, cosSigma)
        sinAlpha = cosU1 * cosU2 * sinLam / sinSigma
        cosSqAlpha = 1 - sinAlpha ** 2
        try:
            cos2SigmaM = cosSigma - 2 * sinU1 * sinU2 / cosSqAlpha
        except ZeroDivisionError:
            cos2SigmaM = 0
        C = _ABPLATTUNG / 16 * cosSqAlpha * (4 + _ABPLATTUNG * (4 - 3 * cosSqAlpha))
        vorher = lam
        lam = L + (1 - C) * _ABPLATTUNG * sinAlpha * (
            sigma + C * sinSigma * (cos2SigmaM + C * cosSigma * (-1 + 2 * cos2SigmaM ** 2)))
        if abs(lam - vorher) < 1e-12:
            break
    else:
        return None
    uSq = cosSqAlpha * (_ACHSE_A ** 2 - _ACHSE_B ** 2) / (_ACHSE_B ** 2)
    A = 1 + uSq / 16384 * (4096 + uSq * (-768 + uSq * (320 - 175 * uSq)))
    B = uSq / 1024 * (256 + uSq * (-128 + uSq * (74 - 47 * uSq)))
    deltaSigma = (B * sinSigma * (cos2SigmaM + B / 4 * (cosSigma * (-1 + 2 * cos2SigmaM ** 2)
                                                         - B / 6 * cos2SigmaM * (-3 + 4 * sinSigma ** 2)
                                                         * (-3 + 4 * cos2SigmaM ** 2))))
    s = _ACHSE_B * A * (sigma - deltaSigma)
    s /= 1000
    return round(s, 6)


def distanz_km(la1: Any, lo1: Any, la2: Any, lo2: Any) -> float:
    """`distance(la1, lo1, la2, lo2)` in einer Vorlage: km wie HA (Meter, dann in die Laenge des Einheitensystems)."""
    try:
        p1, p2 = (float(la1), float(lo1)), (float(la2), float(lo2))
    except (TypeError, ValueError):
        raise _Abbruch("distance")
    km = _vincenty(p1, p2)
    if km is None:
        raise _Abbruch("distance: keine Konvergenz")
    meter = km * 1000
    return (meter / 1) * (1 / 1000)


def _teile_adresse(name: Any, ort: Any) -> str:
    """`[Name, Locality] | select('string') | reject('eq', '') | unique | list`, verbunden und auf 40 Zeichen."""
    teile: List[str] = []
    gesehen = set()
    for x in (name, ort):
        if isinstance(x, str) and x != "":
            k = x.lower()
            if k not in gesehen:
                gesehen.add(k)
                teile.append(x)
    return ", ".join(teile)[:40] if teile else UNBEKANNTER_ORT


# --------------------------------------------------------------------------------------------------------------
# Die vier Vorlagen (Template-Helfer)
# --------------------------------------------------------------------------------------------------------------
def vorlage_zuendung(tracker: Optional[Stand]) -> str:
    """binary_sensor ...zundung: `ignition == true`, verfuegbar nur mit ignition true oder false."""
    ign = _attr(tracker, "ignition")
    if ign not in (True, False):  # wie Jinja: `ign in [true, false]` (1 und 0 zaehlen mit)
        return "unavailable"
    return "on" if ign == True else "off"  # noqa: E712 (wie Jinja ==)


def vorlage_km_stand(tracker: Optional[Stand], km_versatz: Optional[Stand]) -> str:
    """sensor ...km_stand: (odometer / 1000 + Versatz) | round(1), verfuegbar nur mit Zahl."""
    odo = _attr(tracker, "odometer")
    if not _zahltyp(odo):
        return "unavailable"
    return _jtext(_rund(float(odo) / 1000 + _f(_states(km_versatz), 0), 1))


# --------------------------------------------------------------------------------------------------------------
# km-Stand am EU-Wert ausrichten (FOXhome, seit 11.12.2026; keine Automation in HA, nicht Teil von `schritt`)
# --------------------------------------------------------------------------------------------------------------
KM_ABGLEICH_AB = 0.5  # km: weicht der km-Stand (Tracker plus Versatz) um so viel vom EU-Wert ab, stellt FOXhome den Versatz nach
KM_ABGLEICH_NACH_ENDE_S = 60  # s: so lange nach dem Ausschalten (und dem letzten Abstellen) muss der EU-Wert aufgenommen sein
VERSATZ_GRENZEN = (-1000.0, 1000.0)  # wie der Helfer des Versatzes (min/max auf der Anlage)


def km_eu_punkt(z: Zustand, q: Quellen, alt: Optional[Stand],
                neu: Optional[Stand]) -> Tuple[Optional[Tuple[float, float]], str]:
    """Der neue EU-Wert und der Zaehler des Trackers von jetzt (beide km), wenn das Auto den Wert im Stand aufnahm, sonst None; dazu
    der Grund (ohne Zahlen). Die Bedingungen des km-Abgleichs (km_abgleich) bis zum Zaehler des Trackers, in derselben Reihenfolge;
    seit 16.12.2026 lernt daraus auch der Faktor der Strecke (km_faktor).

    Plan docs/gliederung_plan_2026-12-08.md, "Danach" (11.12.2026, nach Stufe 3): Der Tracker zaehlt rund 3,7 % zu
    wenig; der EU-Wert kommt vom Auto (Betreiber 11.12.: er stimmt mit dem im Auto ueberein). Ein neuer EU-Wert (Bedingung wie "km-Stand
    zuordnen": Zahl, neueres data_captured_at), im Stand aufgenommen, stellt den Versatz so, dass Tracker plus Versatz den EU-Wert
    ergibt; dazwischen zaehlt der Tracker. Im Stand heisst: keine Fahrt laeuft, die Zuendung ist aus und war es schon, als das Auto den
    Wert aufnahm (aufgenommen mindestens KM_ABGLEICH_NACH_ENDE_S nach ihrem letzten Wechsel und nach dem letzten Abstellen, wenn der
    Parkplatz eines kennt); dann stand das Auto seit der Aufnahme still, der Zaehler des Trackers von jetzt gilt fuer sie. Ein Wert,
    den das Auto beim Fahren aufnahm und der erst nach dem Abstellen ankommt (in HA 8 bis 25 min spaeter), zaehlt so nicht. Kein
    Nachstellen, solange eine Tracker-Fahrt auf ihren Eintrag wartet: ihr Teilen rechnet mit dem Versatz von dann (grenzen), ihre km mit
    dem vom Beginn und Ende. Mit Zuendung an nie, damit der Waechter seine km von an bis aus ohne Sprung rechnet. Unter KM_ABGLEICH_AB
    Abweichung bleibt der Versatz (der EU-Wert hat ganze km)."""
    try:
        if not _km_bedingung(Ausloeser("eu", q.jetzt, alt, neu)):
            return None, "kein neuer EU-Wert"
        km = float(neu.zustand)
        t = _ts(neu.attr.get("data_captured_at"))
        if t > q.jetzt + 60:
            return None, "aufgenommen in der Zukunft"
        if "b" in _merk(z.laufend):
            return None, "eine Fahrt laeuft"
        if q.zuendung is None or q.zuendung.zustand != "off" or _attr(q.tracker, "ignition") is True:
            return None, "Zuendung nicht aus"
        pm = _merk(z.parkplatz)
        te = _ts(pm.get("e"), 0) if "e" in pm else 0  # ohne Abstellen (oder ohne lesbares Ende) entscheidet die Zuendung allein
        if t < q.zuendung.geaendert + KM_ABGLEICH_NACH_ENDE_S or t < te + KM_ABGLEICH_NACH_ENDE_S:
            return None, "nicht im Stand aufgenommen"
        if any(_merk(m).get("q") == "t" for m in (z.wartet, z.wartet2)):
            return None, "eine Tracker-Fahrt wartet auf ihren Eintrag"
    except VORLAGENFEHLER:
        return None, "Merkzettel oder EU-Wert nicht lesbar"
    odo = _attr(q.tracker, "odometer")
    if not (_zahltyp(odo) and odo >= 0):
        return None, "Tracker ohne Zaehler"
    return (km, float(odo) / 1000), "im Stand"


def km_abgleich(z: Zustand, q: Quellen, alt: Optional[Stand], neu: Optional[Stand]) -> Tuple[Optional[float], str]:
    """Der Versatz, mit dem der km-Stand dem neuen EU-Wert gleicht, oder None; dazu der Grund (ohne Zahlen). Im Stand wie in
    km_eu_punkt; unter KM_ABGLEICH_AB Abweichung bleibt der Versatz (der EU-Wert hat ganze km)."""
    punkt, grund = km_eu_punkt(z, q, alt, neu)
    if punkt is None:
        return None, grund
    km, tracker_km = punkt
    if not _ist_zahl(_states(q.km_versatz)):
        return None, "Versatz nicht lesbar"
    stand = tracker_km + float(_states(q.km_versatz))
    if abs(km - stand) < KM_ABGLEICH_AB:
        return None, "km-Stand stimmt"
    versatz = round(km - tracker_km, 3)
    if not VERSATZ_GRENZEN[0] <= versatz <= VERSATZ_GRENZEN[1]:
        return None, "Versatz ausserhalb des Helfers"
    return versatz, "nachgestellt"


# --------------------------------------------------------------------------------------------------------------
# Strecke am EU-Wert (FOXhome, seit 16.12.2026; Betreiber: "Ja kann auf eu werte gestellt werden")
# --------------------------------------------------------------------------------------------------------------
# Der Tracker zaehlt zu wenig (11.12.: 3,7 %, kurze Fahrten mehr). Jeder EU-Wert, den das Auto im Stand aufnahm, ist ein Punkt
# (EU-km, Tracker-km); der Faktor ist der Zuwachs des EU-Werts durch den des Trackers vom aeltesten bis zum neuesten Punkt. Strecke und
# Verbrauch einer Fahrt rechnen mit Tracker-km mal Faktor; ohne Faktor wie bisher mit dem Tracker.
KM_FAKTOR_AB = 100.0  # km Tracker: ueber eine kuerzere Spanne gilt kein Faktor (der EU-Wert hat ganze km, 1 km sind dort 1 %)
KM_FAKTOR_FENSTER = 1500.0  # km Tracker: aeltere Punkte fallen weg, der Faktor folgt Fahrweise und Tracker
KM_FAKTOR_GRENZEN = (0.9, 1.2)  # ausserhalb gilt kein Faktor (Tracker getauscht, Zaehler gesprungen, EU-Wert falsch)
KM_PUNKT_ABSTAND = 10.0  # km Tracker: ein neuer Punkt naeher am letzten ersetzt diesen (nie den aeltesten)
KM_RUECKSPRUNG = 0.5  # km: geht der Tracker um mehr zurueck (oder der EU-Wert um mehr als 1 km), beginnen die Punkte neu


def km_punkte_lesen(punkte: Any) -> List[List[float]]:
    """Die lesbaren Punkte [Zeit, EU-km, Tracker-km] aus dem Speicher (eine Liste von Listen mit drei Zahlen), sonst keine."""
    aus: List[List[float]] = []
    for p in punkte if isinstance(punkte, (list, tuple)) else ():
        try:
            if isinstance(p, (list, tuple)) and len(p) == 3 and not any(isinstance(x, bool) for x in p):
                aus.append([float(p[0]), float(p[1]), float(p[2])])
        except (TypeError, ValueError):
            continue
    return aus


def km_punkte_merken(punkte: Any, zeit: float, eu_km: float, tracker_km: float) -> List[List[float]]:
    """Die Punkte [Zeit, EU-km, Tracker-km] mit dem neuen, aufsteigend. Unlesbare alte Punkte fallen weg. Springt der Tracker um mehr
    als KM_RUECKSPRUNG zurueck oder der EU-Wert um mehr als 1 km, beginnen die Punkte neu. Liegt der neue weniger als
    KM_PUNKT_ABSTAND hinter dem letzten, ersetzt er ihn, solange dieser nicht der aelteste ist; Punkte mehr als KM_FAKTOR_FENSTER
    hinter dem neuen fallen weg."""
    neu = [float(zeit), float(eu_km), float(tracker_km)]
    alt = km_punkte_lesen(punkte)
    if alt and (neu[2] < alt[-1][2] - KM_RUECKSPRUNG or neu[1] < alt[-1][1] - 1):
        alt = []
    if len(alt) >= 2 and neu[2] - alt[-1][2] < KM_PUNKT_ABSTAND:
        alt[-1] = neu
    else:
        alt.append(neu)
    return [p for p in alt if neu[2] - p[2] <= KM_FAKTOR_FENSTER]


def km_faktor(punkte: Any) -> Optional[float]:
    """Wie viele EU-km ein km des Trackers ist: der Zuwachs des EU-Werts durch den des Trackers vom aeltesten bis zum neuesten Punkt,
    auf 4 Stellen; None unter KM_FAKTOR_AB km Tracker, ausserhalb KM_FAKTOR_GRENZEN oder bei unlesbaren Punkten."""
    try:
        if not isinstance(punkte, (list, tuple)) or len(punkte) < 2:
            return None
        a, b = punkte[0], punkte[-1]
        d_tracker, d_eu = float(b[2]) - float(a[2]), float(b[1]) - float(a[1])
    except (TypeError, ValueError, IndexError):
        return None
    if not d_tracker >= KM_FAKTOR_AB:
        return None
    f = d_eu / d_tracker
    if not KM_FAKTOR_GRENZEN[0] <= f <= KM_FAKTOR_GRENZEN[1]:
        return None
    return round(f, 4)


def vorlage_bordspannung(tracker: Optional[Stand]) -> str:
    """sensor ...bordspannung: io800 / 1000 | round(2)."""
    v = _attr(tracker, "io800")
    if not _zahltyp(v):
        return "unavailable"
    return _jtext(_rund(float(v) / 1000, 2))


def vorlage_parkplatz(breite: str, laenge: str) -> Optional[Tuple[float, float]]:
    """device_tracker ...parkplatz: verfuegbar, wenn beide Helfer nicht 0 sind."""
    b, l = _f(breite, 0), _f(laenge, 0)
    if b == 0 or l == 0:
        return None
    return (b, l)


# --------------------------------------------------------------------------------------------------------------
# osm_adresse.py (09.11.): Position auf 4 Stellen, Text aus der Antwort von Nominatim
# --------------------------------------------------------------------------------------------------------------
def osm_position(lat_text: str, lon_text: str) -> Optional[Tuple[float, float]]:
    """Die Position, nach der das Skript fragt (auf 4 Stellen), oder None ("keine Position", ohne Netzanfrage)."""
    try:
        lat = round(float(lat_text), 4)
        lon = round(float(lon_text), 4)
    except (TypeError, ValueError):
        return None
    if (lat == 0 and lon == 0) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return (lat, lon)


def osm_ort(antwort: Dict[str, Any]) -> Dict[str, Any]:
    """Die Ausgabe des Skripts aus der Antwort: {"ort": "Strasse Nr, Ort"} oder {"fehler": ...}. `antwort` ist das JSON von
    Nominatim oder {"fehler": Typ} (Netz, Zeitueberschreitung, HTTP-Fehler)."""
    if "fehler" in antwort and "address" not in antwort and "display_name" not in antwort:
        return {"fehler": antwort["fehler"]}
    a = antwort.get("address") or {}
    strasse = next((a[k] for k in ("road", "pedestrian", "footway", "path", "square", "parking", "industrial", "commercial")
                    if a.get(k)), "")
    nr = a.get("house_number") or ""
    ort = next((a[k] for k in ("city", "town", "village", "municipality", "suburb") if a.get(k)), "")
    teil = (strasse + " " + nr).strip()
    text = ", ".join(t for t in (teil, ort) if t) or (antwort.get("display_name") or "")
    return {"ort": text[:60]} if text else {"fehler": "keine Adresse"}


# --------------------------------------------------------------------------------------------------------------
# fahrt_teilen.py (12.11., Ladestand aus der Schaetzung seit 28.11.): Grenzen an Halten mit Wende
# --------------------------------------------------------------------------------------------------------------
TEILEN = {"wende": 135.0, "halt": 45.0, "volt": 13.5, "teil": 0.5}
MIN_HALT = 15.0  # s: kuerzerer Stillstand ist kein Halt
NAH = 15  # m: so weit darf das Auto im Halt rollen
RICHTUNG = 80  # m vor und nach dem Halt fuer die Fahrtrichtung
ZWISCHEN = 1.0  # s: ein Wert der Schaetzung, der kuerzer stand, ist ein Zwischenstand
VORLAUF_S = 6 * 3600  # s: ab so lange vor dem Beginn wird die Schaetzung gelesen, dazu ihr Wert davor
RUECKSPRUNG = 50  # m: springt der Zaehler weiter zurueck, wird nicht geteilt
OSM_BIS = 30  # s Laufzeit: danach keine Netzanfrage mehr
OSM_ABSTAND = 1.1  # s zwischen zwei Anfragen (Nominatim: hoechstens eine je Sekunde)


def _peilung(p, q) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (p[2], p[3], q[2], q[3]))
    y = math.sin(lo2 - lo1) * math.cos(la2)
    x = math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(lo2 - lo1)
    return math.degrees(math.atan2(y, x)) % 360


def _in_zone(st: Any) -> bool:
    return bool(st) and st not in ("not_home", "unknown", "unavailable")


def teilen_aufruf(argv: List[str]) -> Dict[str, Any]:
    """Was das Skript vor dem Lesen der Datenbank entscheidet: {"weiter": (b, e, kg0, kg1, versatz)} oder die fertige Ausgabe."""
    try:
        b, e = datetime.fromisoformat(argv[0]), datetime.fromisoformat(argv[1])
        kg0, kg1, versatz = float(argv[2]), float(argv[3]), float(argv[4])
    except (IndexError, ValueError):
        return {"aus": {"grenzen": [], "fehler": "Aufruf"}}
    if kg0 < 0 or kg1 - kg0 < 2 * TEILEN["teil"]:
        return {"aus": {"grenzen": [], "halte": 0}}
    if b.tzinfo is None or e.tzinfo is None:
        return {"aus": {"grenzen": [], "fehler": "Zeitzone fehlt"}}
    return {"weiter": (b, e, kg0, kg1, versatz)}


def grenzen(b: datetime, e: datetime, kg0: float, kg1: float, versatz: float, tracker: List[list],
            schaetzung: List[list]) -> Dict[str, Any]:
    """Die Rechnung des Skripts ueber die Spur, ohne die Orte. tracker: [[Zeit, Zustand, Attribute]] des Trackers; schaetzung:
    [[Zeit, Zustand]] der Schaetzung, beide je mit allen Zeilen ab dem Lesefenster und der letzten davor. Ergebnis wie das Skript,
    die Grenzen tragen noch "_st", "_la", "_lo" (Zone und Position fuer den Ort)."""
    tz = b.tzinfo
    tb, te = b.timestamp(), e.timestamp()
    o_ende = (kg1 - versatz) * 1000
    o_start = (kg0 - versatz) * 1000
    recs = []
    for ts, st, a in tracker:
        if not (tb - 5 <= ts <= te + 5):
            continue
        try:
            a = a or {}
            v = a.get("io800")
            recs.append((ts, int(round(float(a["odometer"]))), float(a["latitude"]), float(a["longitude"]),
                         float(v) / 1000 if v is not None else None, st))
        except (KeyError, TypeError, ValueError):
            continue
    hoch = None
    for r in recs:
        if hoch is not None and r[1] < hoch - RUECKSPRUNG:
            return {"grenzen": [], "halte": 0, "hinweis": "km-Zaehler sprang zurueck, nicht geteilt"}
        hoch = r[1] if hoch is None else max(hoch, r[1])

    n = len(recs)
    halte = []
    i = 0
    while i < n:
        j = i
        while j + 1 < n and recs[j + 1][1] - recs[i][1] <= NAH:
            j += 1
        if j + 1 < n:
            mv = [i] + [k for k in range(i + 1, j + 2) if recs[k][1] - recs[k - 1][1] >= 1]
            paare = list(zip(mv, mv[1:]))
            if paare:
                p, q = max(paare, key=lambda pq: recs[pq[1]][0] - recs[pq[0]][0])
                still = recs[q][0] - recs[p][0]
                if still >= MIN_HALT:
                    halte.append((p, q, still))
        i = j + 1

    grenze_vor = tb - VORLAUF_S
    davor = [z for z in schaetzung if z[0] < grenze_vor][-1:]
    roh = davor + [z for z in schaetzung if grenze_vor <= z[0] <= te + 60]
    est = []
    for k, z in enumerate(roh):
        ts, st = z[0], z[1]
        if k + 1 < len(roh) and roh[k + 1][0] - ts < ZWISCHEN:
            continue
        try:
            est.append((ts, float(st)))
        except (TypeError, ValueError):
            est.append((ts, None))

    def soc(t):
        w = [v for ts, v in est if ts <= t + 5]
        return round(w[-1], 1) if w and w[-1] is not None else -1

    def iso(t):
        return datetime.fromtimestamp(t, tz).replace(microsecond=0).isoformat()

    out = []
    letzte = o_start
    for p, q, still in halte:
        hp = recs[p]
        vor = next((recs[k] for k in range(p - 1, -1, -1) if recs[k][1] <= hp[1] - RICHTUNG), None)
        nach = next((recs[k] for k in range(q + 1, n) if recs[k][1] >= hp[1] + RICHTUNG), None)
        wende = None
        if vor and nach:
            d = _peilung(hp, nach) - _peilung(vor, hp)
            wende = abs((d + 180) % 360 - 180)
        vs = [r[4] for r in recs[p:q + 1] if r[4] is not None]
        vmin = min(vs) if vs else None
        km_vor, km_nach = (hp[1] - letzte) / 1000, (o_ende - hp[1]) / 1000
        if wende is None or wende < TEILEN["wende"]:
            continue
        if still < TEILEN["halt"] and not (vmin is not None and vmin < TEILEN["volt"]):
            continue
        if km_vor < TEILEN["teil"] or km_nach < TEILEN["teil"]:
            continue
        out.append({"e": iso(hp[0]), "b": iso(recs[q][0]), "kg": round(hp[1] / 1000 + versatz, 3), "s_e": soc(hp[0]),
                    "s_b": soc(recs[q][0]), "wende": int(round(wende)), "halt_s": int(still), "v_min": vmin,
                    "_st": hp[5], "_la": hp[2], "_lo": hp[3]})
        letzte = hp[1]
    return {"grenzen": out, "halte": len(halte)}


# --------------------------------------------------------------------------------------------------------------
# standzeit.py (24.11.): Standverbrauch und Standklimatisierung
# --------------------------------------------------------------------------------------------------------------
SZ_ZUENDUNG, SZ_BEWEGUNG, SZ_BOX, SZ_LADEART, SZ_SCHAETZUNG = "zuendung", "bewegung", "box", "ladeart", "schaetzung"
MIN_AKTIV = 300.0
LUECKE = 60.0
WACH = 600.0
BOX_AN = 0.1
LADEN_KW = 1.0
LADE_START = 600.0
LADE_REST = 600.0
LANG = 1800.0
LADE_NACH = 600.0
MAX_ENDE = 180.0
MIN_STAND = 1800.0
MIN_ABFALL = 0.5
ZUSAMMEN = 10.0
VOR = 3.0
NACH = 5.0
UNBEKANNT = (None, "unknown", "unavailable", "")


def _sz_zahl(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def _sz_zahl_bei(reihe, t):
    w = None
    for ts, st in reihe:
        if ts > t:
            break
        v = _sz_zahl(st)
        if v is not None:
            w = v
    return w


def _sz_stuecke(reihen, t0, t1):
    grenzen_ = {t0, t1}
    for r in reihen.values():
        for ts, _ in r:
            if t0 < ts < t1:
                grenzen_.add(ts)
    g = sorted(grenzen_)
    zeiger = {k: 0 for k in reihen}
    stand = {k: None for k in reihen}
    out = []
    for a, b in zip(g, g[1:]):
        for k, r in reihen.items():
            i = zeiger[k]
            while i < len(r) and r[i][0] <= a:
                stand[k] = r[i][1]
                i += 1
            zeiger[k] = i
        out.append((a, b, dict(stand)))
    return out


def _sz_laedt(z):
    la = z.get(SZ_LADEART)
    if la not in UNBEKANNT:
        return la == "laedt"
    return (_sz_zahl(z.get(SZ_BOX)) or 0.0) >= LADEN_KW


def _sz_an(z):
    return z.get(SZ_ZUENDUNG) == "on" and z.get(SZ_BEWEGUNG) != "on" and (_sz_zahl(z.get(SZ_BOX)) or 0.0) < BOX_AN


def _sz_frische_punkte(zeit, t0, t1):
    roh, vorher = [], None
    for ts, st, stempel in zeit:
        if stempel is not None and stempel != vorher and t0 < ts <= t1:
            roh.append(ts)
        if stempel is not None:
            vorher = stempel
    punkte = []
    for ts in roh:
        if punkte and ts - punkte[-1][1] <= ZUSAMMEN:
            punkte[-1] = (punkte[-1][0], ts)
        else:
            punkte.append((ts, ts))
    return punkte


def buchen(reihen, zeit, von, s_von, bis, ende, s_ende, tz=None):
    """Kern von standzeit.py, Wort fuer Wort: reihen {Rolle: [(t, zustand)]} fuer zuendung, bewegung, box, ladeart, schaetzung;
    zeit: [(t, zustand, zeitstempel)] der Ankerzeit. Zeiten als Unix-Sekunden."""
    est = reihen[SZ_SCHAETZUNG]

    def iso(t):
        return datetime.fromtimestamp(t, tz).replace(microsecond=0).isoformat()

    def vorher(t):
        return _sz_zahl_bei(est, t - VOR)

    def nachher(t):
        return _sz_zahl_bei(est, t + NACH)

    hat_ende = (ende is not None and s_ende is not None and s_ende >= 0 and bis < ende <= bis + MAX_ENDE)
    fr = _sz_frische_punkte(zeit, von + 1.0, bis)
    punkte = []
    if s_von is not None and s_von >= 0:
        e_von = _sz_zahl_bei(est, von + 1.0)
        punkte.append({"t": von, "w": s_von, "art": "start", "korr": (s_von - e_von) if e_von is not None else 0.0})
    for a, b in fr:
        v0, v1 = vorher(a), nachher(b)
        if v1 is None:
            continue
        if not punkte:
            punkte.append({"t": a, "w": v1, "art": "start", "korr": 0.0})
            continue
        punkte.append({"t": a, "w": v1, "abfall": (v0 - v1) if v0 is not None else 0.0, "art": "frisch"})
    if hat_ende and punkte:
        v0 = vorher(ende)
        punkte.append({"t": ende, "w": s_ende, "abfall": (v0 - s_ende) if v0 is not None else 0.0, "art": "ende"})
    if len(punkte) < 2:
        letzte = punkte[-1] if punkte else None
        return {"eintraege": [], "segmente": [], "fahrt_s0": None,
                "gebucht_bis": ({"t": iso(letzte["t"]), "s": round(letzte["w"], 1)} if letzte else None)}

    t_ende = punkte[-1]["t"]
    teil = {k: reihen.get(k, []) for k in (SZ_ZUENDUNG, SZ_BEWEGUNG, SZ_BOX, SZ_LADEART)}
    st = _sz_stuecke(teil, von, t_ende)
    st_a = [x for x, _, _ in st]
    lade_enden = [y for x, y, z in st if _sz_laedt(z)]

    phasen = []
    for a, b, z in st:
        if _sz_an(z):
            if phasen and a - phasen[-1][1] <= LUECKE:
                phasen[-1][1] = b
            else:
                phasen.append([a, b])
    frisch_t = [p["t"] for p in punkte if p["art"] != "start"]
    aktiv = []
    for a, b in phasen:
        if b - a < MIN_AKTIV:
            continue
        frueh = [t for t in frisch_t if a <= t <= a + WACH and t < b]
        aktiv.append((frueh[0] if frueh else a, b, a))

    segmente = []
    for i in range(1, len(punkte)):
        p0, p1 = punkte[i - 1], punkte[i]
        a, b = p0["t"], p1["t"]
        dauer = max(b - a, 1e-6)
        bereich = st[max(0, bisect_right(st_a, a) - 1):bisect_left(st_a, b)]
        lade_st = [(max(x, a), min(y, b)) for x, y, z in bereich if _sz_laedt(z) and min(y, b) > max(x, a)]
        akt = sum(max(0.0, min(y, b) - max(x, a)) for x, y, _ in aktiv) / 60.0
        abfall = p1.get("abfall", 0.0) + (p0.get("korr", 0.0) if i == 1 else 0.0)
        b_ueber = e_ueber = None
        art = None
        if lade_st:
            t_ls, t_le = lade_st[0][0], lade_st[-1][1]
            if t_ls > a + 1.0 and b - t_ls <= LADE_START:
                e_ueber = t_ls
            elif t_ls <= a + 1.0 and t_le - a <= LADE_REST and b - t_le >= LANG:
                b_ueber = t_le
            else:
                art = "ladung"
        if art is None and not lade_st:
            vorher_ende = max((y for y in lade_enden if y <= a + 1.0), default=None)
            if vorher_ende is not None and b - vorher_ende <= LADE_NACH:
                art = "ladung"
        if art is None:
            art = "aktiv" if (akt >= 1.0 or akt * 60.0 >= 0.5 * dauer) else "passiv"
        erste_aktiv = min((max(x, a) for x, y, _ in aktiv if min(y, b) > max(x, a)), default=None)
        segmente.append({"a": a, "b": b, "abfall": abfall, "art": art, "aktiv_min": akt, "e_ueber": e_ueber,
                         "b_ueber": b_ueber, "erste_aktiv": erste_aktiv, "w0": p0["w"],
                         "ende_ist_losfahren": p1["art"] == "ende" and e_ueber is None})

    gruppen = []
    for s in segmente:
        if s["art"] == "ladung":
            gruppen.append(None)
            continue
        if gruppen and gruppen[-1] is not None and gruppen[-1]["art"] == s["art"]:
            gruppen[-1]["seg"].append(s)
        else:
            gruppen.append({"art": s["art"], "seg": [s]})

    roh = []
    for gi, g in enumerate(gruppen):
        if g is None:
            continue
        s_first, s_last = g["seg"][0], g["seg"][-1]
        w0 = s_first["w0"]
        abfall = sum(s["abfall"] for s in g["seg"])
        if g["art"] == "aktiv" and s_first["erste_aktiv"] is not None:
            b = max(s_first["erste_aktiv"], s_first["b_ueber"] or s_first["a"])
        else:
            b = s_first["b_ueber"] or s_first["a"]
        nach = gruppen[gi + 1] if gi + 1 < len(gruppen) else None
        if s_last["e_ueber"] is not None:
            e = s_last["e_ueber"]
        elif s_last["ende_ist_losfahren"]:
            e = bis
        elif nach is not None and nach["art"] == "aktiv":
            e = None
        else:
            e = s_last["b"]
        roh.append({"art": g["art"], "b": b, "e": e, "w0": w0, "abfall": abfall,
                    "aktiv_min": int(round(sum(s["aktiv_min"] for s in g["seg"]))) if g["art"] == "aktiv" else 0,
                    "ende_ist_losfahren": s_last["ende_ist_losfahren"]})
    for i, r in enumerate(roh):
        if r["e"] is None:
            r["e"] = roh[i + 1]["b"] if i + 1 < len(roh) else bis

    eintraege = []
    for r in roh:
        s0 = round(r["w0"], 1)
        s1 = round(r["w0"] - r["abfall"], 1)
        if round(s0 - s1, 1) + 1e-9 < MIN_ABFALL:
            continue
        if r["art"] == "passiv" and r["e"] - r["b"] < MIN_STAND:
            continue
        eintraege.append({"art": "standklima" if r["art"] == "aktiv" else "standverbrauch",
                          "b": iso(r["b"]), "e": iso(max(r["e"], r["b"] + 60)), "s0": s0, "s1": s1,
                          "aktiv_min": r["aktiv_min"], "_losfahren": r["ende_ist_losfahren"]})
    fahrt_s0 = None
    if eintraege and eintraege[-1]["_losfahren"]:
        fahrt_s0 = eintraege[-1]["s1"]
    for x in eintraege:
        x.pop("_losfahren")
    letzte = punkte[-1]
    return {"eintraege": eintraege, "fahrt_s0": fahrt_s0,
            "gebucht_bis": {"t": iso(letzte["t"]), "s": round(letzte["w"], 1)},
            "segmente": [{"a": iso(s["a"]), "b": iso(s["b"]), "art": s["art"], "abfall": round(s["abfall"], 2),
                          "aktiv_min": round(s["aktiv_min"], 1)} for s in segmente]}


def standzeit_aufruf(argv: List[str]) -> Dict[str, Any]:
    """Was standzeit.py vor dem Lesen der Datenbank entscheidet: {"weiter": (t0, s_von, t1, ende, s_ende, tz, ab, oben)} oder
    {"aus": Ausgabe}."""
    try:
        von = datetime.fromisoformat(argv[0])
        s_von = float(argv[1])
        bis = datetime.fromisoformat(argv[2])
        ende_txt = argv[3]
        s_ende = float(argv[4])
    except (IndexError, ValueError):
        return {"aus": {"eintraege": [], "fehler": "Aufruf"}}
    if von.tzinfo is None or bis.tzinfo is None:
        return {"aus": {"eintraege": [], "fehler": "Zeitzone fehlt"}}
    try:
        ende = datetime.fromisoformat(ende_txt).timestamp()
    except ValueError:
        ende = None
    tz = bis.tzinfo
    t0, t1 = von.timestamp(), bis.timestamp()
    if t1 <= t0 or t1 - t0 > 10 * 86400:
        return {"aus": {"eintraege": [], "fehler": "Zeitraum"}}
    oben = max(t1, ende or t1) + 30
    return {"weiter": (t0, s_von, t1, ende, s_ende, tz, t0 - 600, oben)}


def standzeit_spur(spur: Dict[str, List[list]], ab: float, oben: float):
    """Die Zeilen, die standzeit.py liest: je Rolle die letzte bis `ab` und alle danach bis `oben`."""
    reihen = {}
    for k in (SZ_ZUENDUNG, SZ_BEWEGUNG, SZ_BOX, SZ_LADEART, SZ_SCHAETZUNG):
        zeilen = spur.get(k, [])
        alt = [z for z in zeilen if z[0] <= ab][-1:]
        neu = [z for z in zeilen if ab < z[0] <= oben]
        reihen[k] = [(z[0], z[1]) for z in alt + neu]
    zeilen = spur.get("anker_zeit", [])
    alt = [z for z in zeilen if z[0] <= ab][-1:]
    neu = [z for z in zeilen if ab < z[0] <= oben]
    zeit = []
    for z in alt + neu:
        a = z[2] if len(z) > 2 else None
        stempel = a.get("timestamp") if isinstance(a, dict) else None
        zeit.append((z[0], z[1], stempel))
    return reihen, zeit


# --------------------------------------------------------------------------------------------------------------
# Arbeitsstand eines Schritts
# --------------------------------------------------------------------------------------------------------------
class _Arbeit:
    def __init__(self, z: Zustand, q: Quellen):
        self.z = z
        self.q = q
        self.jetzt = q.jetzt
        self.aufrufe: List[Aufruf] = []
        self.spur: List[str] = []
        self.reihe: List[Tuple] = []  # was der Bus hinten anstellt: ("ereignis", rolle, daten, gefeuert) / ("merk", rolle, alt, neu)

    def notiere(self, text: str) -> None:
        d = datetime.fromtimestamp(self.jetzt, timezone.utc).astimezone(ZONE)
        self.spur.append(f"{d.strftime('%d.%m. %H:%M:%S')} {text}")

    def ruf(self, quelle: str, art: str, ziel: str, daten: Dict[str, Any]) -> None:
        self.aufrufe.append(Aufruf(self.jetzt, quelle, art, ziel, _json(daten)))

    def merk(self, rolle: str) -> str:
        return getattr(self.z, rolle)


def _setzen(w: _Arbeit, quelle: str, rolle: str, text: str) -> None:
    """input_text.set_value: zu lang -> HA warnt und schreibt nicht; gleicher Text -> kein Wechsel."""
    w.ruf(quelle, "setzen", rolle, {"value": text})
    if len(text) > MERK_MAX[rolle]:
        w.notiere(f"{quelle}: {rolle} zu lang ({len(text)} > {MERK_MAX[rolle]}), nicht geschrieben")
        return
    alt = w.merk(rolle)
    if alt == text:
        return
    w.z = replace(w.z, **{rolle: text})
    w.reihe.append(("merk", rolle, alt, text))


def _zahl_setzen(w: _Arbeit, quelle: str, rolle: str, wert: Any) -> None:
    """input_number.set_value: ausserhalb der Grenzen wirft HA, der Lauf endet."""
    w.ruf(quelle, "zahl", rolle, {"value": wert})
    v = float(wert)
    lo, hi = ZAHL_GRENZEN[rolle]
    if v < lo or v > hi:
        raise _Abbruch(f"{rolle}: {v} ausserhalb {lo}..{hi}")
    w.z = replace(w.z, **{rolle: str(v)})


def _feuern(w: _Arbeit, quelle: str, rolle: str, daten: Dict[str, Any]) -> None:
    w.ruf(quelle, "ereignis", rolle, daten)
    w.reihe.append(("ereignis", rolle, daten, w.jetzt))


def _frage(w: _Arbeit, L: Lauf, art: str, daten: Dict[str, Any], stelle: str, **v) -> Lauf:
    nr = w.z.fragen + 1
    w.z = replace(w.z, fragen=nr)
    w.ruf(L.aut, "frage", art, dict(daten, nr=nr))
    return replace(L, stelle=stelle, warten="antwort", frage=nr, bis=w.jetzt + FRAGE_FRIST[art], v={**L.v, **v})


def _warte(w: _Arbeit, L: Lauf, sekunden: float, stelle: str, **v) -> Lauf:
    return replace(L, stelle=stelle, warten="delay", bis=w.jetzt + sekunden, v={**L.v, **v})


def _warte_bis(w: _Arbeit, L: Lauf, frist: float, stelle: str, art: str = "vorlage", **v) -> Lauf:
    return replace(L, stelle=stelle, warten=art, bis=w.jetzt + frist, seit=w.jetzt, v={**L.v, **v})


def _ort_iphone(q: Quellen) -> Any:
    """Ort aus der Zone des iPhones, sonst Strasse und Ort der Geocoded Location (Fahrt beginnt/endet ueber CarPlay)."""
    z = _states(q.iphone)
    if z == "home":
        return ZUHAUSE
    if z not in NICHT_IN_ZONE:
        return z[:40]
    return _teile_adresse(_attr(q.adresse, "Name"), _attr(q.adresse, "Locality"))


def _adresse_nah(q: Quellen, jetzt: float) -> Optional[str]:
    """Strasse und Ort des iPhones, wenn Tracker und iPhone eine Position haben, keine 500 m auseinander, und die Adresse frisch ist
    (unter 900 s); sonst None."""
    la, lo = _attr(q.tracker, "latitude"), _attr(q.tracker, "longitude")
    ila, ilo = _attr(q.iphone, "latitude"), _attr(q.iphone, "longitude")
    g = q.adresse
    if (_zahltyp(la) and _zahltyp(lo) and _zahltyp(ila) and _zahltyp(ilo) and g is not None
            and distanz_km(la, lo, ila, ilo) < 0.5 and (jetzt - g.aktualisiert) < 900):
        return _teile_adresse(_attr_fehlt(g, "Name"), _attr_fehlt(g, "Locality"))
    return None


# --------------------------------------------------------------------------------------------------------------
# Fahrt beginnt (CarPlay), 03.11.
# --------------------------------------------------------------------------------------------------------------
def _a_beginnt_carplay(w: _Arbeit, L: Lauf) -> Optional[Lauf]:
    q = w.q
    if L.stelle == "anfang":
        return _warte(w, L, 20, "nach_20s")  # Standortmeldung vom iPhone abwarten
    beginn = _wert(_iso_lokal(L.a.gefeuert))
    ort = _wert(_ort_iphone(q))
    wz = _merk(w.z.wartet)
    weiter = ("e" in wz) and (_ts(beginn) - _ts(wz["e"])) < 180
    l = _merk(w.z.laufend)
    if _wenn(lambda: "b" in l and (_ts(beginn) - _ts(l["b"])) < ZWOELF_H):
        w.notiere("Fahrt beginnt (CarPlay): Fahrt laeuft schon, Beginn bleibt")
        return None
    if weiter:  # CarPlay-Aussetzer oder kurzer Halt: dieselbe Fahrt geht weiter
        for k in ("b", "s0", "k0", "o0"):
            if k not in wz:
                raise _Abbruch(f"wartet ohne {k}")
        _setzen(w, L.aut, LAUFEND, _json({"b": wz["b"], "s0": wz["s0"], "k0": wz["k0"], "o0": wz["o0"]}))
        _setzen(w, L.aut, WARTET, "")
        return None
    km = _states(q.eu_km)
    _setzen(w, L.aut, LAUFEND, _json({"b": beginn, "s0": _rund(_f(_states(q.schaetzung), -1), 1),
                                      "k0": _i(km) if _ist_zahl(km) else -1, "o0": ort}))
    return None


# --------------------------------------------------------------------------------------------------------------
# Fahrt endet (CarPlay), 03.11.: Kurzbefehl "getrennt" oder Nachtrag des Endes
# --------------------------------------------------------------------------------------------------------------
def _a_endet_carplay(w: _Arbeit, L: Lauf) -> Optional[Lauf]:
    q = w.q
    if L.stelle == "anfang":
        if L.a.id == "carplay":
            return _warte_bis(w, L, 20, "nach_warten", art="verbunden")
        L = replace(L, stelle="nach_warten")
    if L.stelle == "nach_warten":
        if L.v.get("verbunden"):
            w.notiere("Fahrt endet (CarPlay): Verbindung kam binnen 20 s zurueck, die Fahrt laeuft weiter")
            return None
        nachgetragen = L.a.id == "nachtrag"
        l = _merk(w.z.laufend)
        if _wenn(lambda: "b" not in l):
            return None
        x = L.a.daten.get("ende", "")
        if nachgetragen and _ts(x, 0) > 0:
            ende = _wert(_dt(x).astimezone(ZONE).replace(microsecond=0).isoformat())
        else:
            ende = _wert(_iso_lokal(L.a.gefeuert))
        z = _wert(_f(_states(q.zaehler), -1))
        app_seit_beginn = _f(_attr(q.anker_zeit, "timestamp"), 0) >= _ts(l["b"]) - 60
        quelle_s = q.anker if nachgetragen else q.schaetzung
        s1 = _wert(_rund(_f(_states(quelle_s), -1), 1) if app_seit_beginn else -1)
        ort = _wert(_ort_iphone(q))
        breite = _wert(_rund(_f(_attr(q.iphone, "latitude"), 0), 5))
        laenge = _wert(_rund(_f(_attr(q.iphone, "longitude"), 0), 5))
        if _wenn(lambda: breite != 0 and laenge != 0):
            _zahl_setzen(w, L.aut, BREITE, breite)
            _zahl_setzen(w, L.aut, LAENGE, laenge)
        if _wenn(lambda: w.z.wartet.startswith("{")):
            if _wenn(lambda: w.z.wartet2.startswith("{")):
                _feuern(w, L.aut, EINTRAG_EREIGNIS, {
                    "fahrt": wie_ha(w.z.wartet2), "km_ende": -1, "grund": "kein km-Stand bis zum Ende der übernächsten Fahrt",
                    "anker_bis": _ts(_merk(w.z.wartet).get("b", FEHLT))})
            _setzen(w, L.aut, WARTET2, _json(_merk(w.z.wartet)))
        for k in ("s0", "k0", "o0"):
            if k not in l:
                raise _Abbruch(f"laufend ohne {k}")
        _setzen(w, L.aut, WARTET, _json({"b": l["b"], "e": ende, "s0": l["s0"], "s1": s1, "z": z, "k0": l["k0"],
                                         "o0": l["o0"], "o1": ort}))
        _setzen(w, L.aut, PARKPLATZ, _json({"o": ort, "e": ende, "s": s1}))
        _setzen(w, L.aut, LAUFEND, "")
        if nachgetragen:
            return None  # Ende nachgetragen: Ladestand ist der letzte App-Wert, kein Nachlesen
        return _warte(w, L, 300, "nach_5min", ende=ende, z=z, l=l)
    if L.stelle == "nach_5min":
        ende, z, l = L.v["ende"], L.v["z"], L.v["l"]
        wz = _merk(w.z.wartet)
        if _wenn(lambda: "e" in wz and wz["e"] == ende and not w.z.laufend.startswith("{")
                 and _f(_states(q.zaehler), -1) <= z + 0.05
                 and _f(_attr(q.anker_zeit, "timestamp"), 0) >= _ts(l["b"]) - 60
                 and _ist_zahl(_states(q.schaetzung))):
            _setzen(w, L.aut, WARTET, _json(dict(wz, s1=_rund(_f_ohne(_states(q.schaetzung)), 1))))
        return None
    raise _Abbruch(f"Stelle {L.stelle}")


# --------------------------------------------------------------------------------------------------------------
# km-Stand zuordnen, 03.11.: EU-Daten oder Nachtrag von Hand
# --------------------------------------------------------------------------------------------------------------
def _km_bedingung(a: Ausloeser) -> bool:
    """Bedingung der Automation, beim Ausloesen gerechnet."""
    try:
        if a.id == "nachtrag":
            return _ist_zahl(a.daten.get("km", "")) and _ts(a.daten.get("zeit"), 0) > 0
        neu, alt = a.neu, a.alt
        if neu is None or not _ist_zahl(neu.zustand):
            return False
        t_neu = _ts(neu.attr.get("data_captured_at"), 0)
        if not t_neu > 0:
            return False
        if alt is None:
            return True
        return _ts(neu.attr.get("data_captured_at")) > _ts(alt.attr.get("data_captured_at"), 0)
    except VORLAGENFEHLER:
        return False


def _a_km_zuordnen(w: _Arbeit, L: Lauf) -> Optional[Lauf]:
    a = L.a
    von_hand = a.id == "nachtrag"
    km = _wert(_i(a.daten.get("km", FEHLT) if von_hand else a.neu.zustand))
    t = _wert(_ts(a.daten.get("zeit", FEHLT) if von_hand else _attr_fehlt(a.neu, "data_captured_at")))
    grund = _wert(a.daten.get("grund", "km-Stand von Hand nachgetragen") if von_hand else "km-Stand aus den EU-Daten")
    hinweis = _wert(a.daten.get("hinweis", "") if von_hand else "")
    l, wz, w2 = _merk(w.z.laufend), _merk(w.z.wartet), _merk(w.z.wartet2)
    nach_w2 = _wert(_ts(wz["b"]) if "b" in wz else (_ts(l["b"]) if "b" in l else WEIT_WEG))
    vor_laufender = "b" not in l or t <= _ts(l["b"]) + 60
    letztes_ende = _wert(_ts(wz["e"]) if "e" in wz else (_ts(w2["e"]) if "e" in w2 else 0))
    if _wenn(lambda: "e" in w2 and t >= _ts(w2["e"]) - 120 and t <= nach_w2 + 60):
        _feuern(w, L.aut, EINTRAG_EREIGNIS, {"fahrt": wie_ha(w.z.wartet2), "km_ende": km, "grund": grund, "hinweis": hinweis,
                                             "anker_bis": nach_w2})
        if _wenn(lambda: "b" in wz):
            _setzen(w, L.aut, WARTET, _json(dict(wz, k0=km)))
        elif _wenn(lambda: "b" in l):
            _setzen(w, L.aut, LAUFEND, _json(dict(l, k0=km)))
        return None
    if _wenn(lambda: "e" in wz and t >= _ts(wz["e"]) - 120 and vor_laufender):
        _feuern(w, L.aut, EINTRAG_EREIGNIS, {"fahrt": wie_ha(w.z.wartet), "km_ende": km, "grund": grund, "hinweis": hinweis,
                                             "anker_bis": _wert(_ts(l["b"]) if "b" in l else WEIT_WEG)})
    if _wenn(lambda: "b" in l and t <= _ts(l["b"]) + 60 and t >= letztes_ende - 120):
        _setzen(w, L.aut, LAUFEND, _json(dict(l, k0=km)))
    return None


# --------------------------------------------------------------------------------------------------------------
# Liegengebliebenes nachts abschliessen (03:30), 03.11.
# --------------------------------------------------------------------------------------------------------------
def _a_nachts(w: _Arbeit, L: Lauf) -> Optional[Lauf]:
    wz, l, w2 = _merk(w.z.wartet), _merk(w.z.laufend), _merk(w.z.wartet2)
    jetzt = w.jetzt
    if _wenn(lambda: "e" in w2 and jetzt - _ts(w2["e"]) > ZWOELF_H):
        _feuern(w, L.aut, EINTRAG_EREIGNIS, {"fahrt": wie_ha(w.z.wartet2), "km_ende": -1, "grund": "nach 12 Stunden noch kein km-Stand",
                                             "anker_bis": _wert(_ts(wz["b"]) if "b" in wz else WEIT_WEG)})
    if _wenn(lambda: "e" in wz and jetzt - _ts(wz["e"]) > ZWOELF_H):
        _feuern(w, L.aut, EINTRAG_EREIGNIS, {"fahrt": wie_ha(w.z.wartet), "km_ende": -1, "grund": "nach 12 Stunden noch kein km-Stand"})
    if _wenn(lambda: "b" in l and jetzt - _ts(l["b"]) > ZWOELF_H):
        tb = _ts(l["b"])
        seit = datetime.fromtimestamp(tb, timezone.utc).astimezone(ZONE).strftime("%d.%m. um %H:%M")
        w.ruf(L.aut, "meldung", "meldung", {
            "title": w.q.namen.meldung_titel, "notification_id": w.q.namen.meldung_id,
            "message": f"Die Fahrt seit {seit} Uhr hat kein Ende bekommen, das Signal beim Aussteigen fehlte und der Rückfall "
                       "griff nicht. Sie wurde verworfen."})
        _setzen(w, L.aut, LAUFEND, "")
    return None


# --------------------------------------------------------------------------------------------------------------
# Eintrag schreiben, 03.11. (Tracker 09.11., Teilen 12.11.)
# --------------------------------------------------------------------------------------------------------------
def _eintrag_bedingung(a: Ausloeser) -> bool:
    f = a.daten.get("fahrt", FEHLT)
    return isinstance(f, dict) or (isinstance(f, str) and f.startswith("{"))


def _eintrag_rechnen(w: _Arbeit, a: Ausloeser) -> Dict[str, Any]:
    """Die Variablen von "Eintrag schreiben" vor dem Teilen."""
    q = w.q
    d = a.daten
    f = d["fahrt"]
    if isinstance(f, dict):
        wf = f
    else:
        try:
            wf = json.loads(f)
        except ValueError:
            raise _Abbruch("from_json fahrt")
    wv = _wert(wf)
    if not isinstance(wv, dict):
        raise _Abbruch("fahrt ist kein Objekt")
    grund = _wert(d.get("grund", "kein km-Stand"))
    nur_vorschau = _wert(d.get("nur_vorschau", False))
    akku = _wert(_f(_states(q.akku), 77))
    t_b = _wert(_ts(wv.get("b", FEHLT)))
    t_e = _wert(_ts(wv.get("e", FEHLT)))
    kg0 = _wert(_f(wv["kg0"], -1) if "kg0" in wv else -1)
    kg1 = _wert(_f(wv["kg1"], -1) if "kg1" in wv else -1)
    k0 = _wert(_i(wv["k0"], -1) if ("k0" in wv and _i(wv["k0"], -1) >= 0) else (_i(kg0) if kg0 >= 0 else -1))
    x = _i(d.get("km_ende", -1), -1)
    k1 = _wert(x if x >= 0 else (_i(kg1) if kg1 >= 0 else -1))
    km = _wert((k1 - k0) if (k0 >= 0 and k1 >= k0) else -1)
    km_tracker = _wert(_rund(kg1 - kg0, 2) if (kg0 >= 0 and kg1 >= kg0) else None)
    # seit 16.12.2026 die Strecke am EU-Wert: Tracker-km mal Faktor (km_faktor), ohne Faktor wie bisher der Tracker
    faktor = q.km_faktor if (km_tracker is not None and isinstance(q.km_faktor, float)) else None
    km_genau = _wert(_rund((kg1 - kg0) * faktor, 2)) if faktor is not None else km_tracker
    s0 = _wert(_f(wv.get("s0", FEHLT), -1))
    s = _f(wv.get("s1", FEHLT), -1)
    az = _f(_attr(q.anker_zeit, "timestamp"), 0)
    z0 = _f(wv.get("z", FEHLT), -1)
    zj = _f(_states(q.zaehler), -1)
    bis = _f(d.get("anker_bis", WEIT_WEG), WEIT_WEG)
    if s < 0 and az > t_e and az <= bis and z0 >= 0 and zj >= 0 and zj <= z0 + 0.05:
        s1 = _wert(_rund(_f(_states(q.anker), -1), 1))
    else:
        s1 = _wert(s)
    ds = _wert(_rund(s0 - s1, 1) if (s0 >= 0 and s1 >= 0) else None)
    kwh = _wert(_rund(ds * akku / 100, 1) if ds is not None else None)
    dd = km_genau if km_genau is not None else km
    verbrauch = _wert(_rund(kwh / dd * 100, 1) if (kwh is not None and dd >= 1 and kwh > 0) else None)
    if km_genau is not None:
        km_text = _punkt1(km_genau) + " km"
    elif km >= 0:
        km_text = f"{km} km"
    else:
        km_text = "Fahrt"
    km_text = _wert(km_text)
    s0_t = _punkt1(s0) if s0 >= 0 else "?"
    s1_t = _punkt1(s1) if s1 >= 0 else "?"
    titel = _wert(f"{_jtext(km_text)} · {s0_t} → {s1_t} %")
    hinweis = _wert(d.get("hinweis", ""))
    if km_genau is not None:
        if hinweis:
            klammer = hinweis
        elif faktor is not None:
            klammer = ("Tracker " + _punkt1(km_tracker) + " km, mal " + ("%.3f" % faktor).replace(".", ",") + " auf den EU-Wert; km-Stand "
                       + _punkt1(kg0) + " → " + _punkt1(kg1))
        else:
            klammer = "Tracker, km-Stand " + _punkt1(kg0) + " → " + _punkt1(kg1)
        strecke = f"{_jtext(km_text)} ({_jtext(klammer)})"
    elif km >= 0:
        klammer = hinweis if hinweis else ("km-Stand " + _jtext(k0) + " → " + _jtext(k1))
        strecke = f"{km} km ({_jtext(klammer)})"
    else:
        strecke = f"unbekannt ({_jtext(grund)})"
    strecke = _wert(strecke)
    zeilen = [
        f"Start: {_jtext(wv.get('o0', FEHLT))}, {_hhmm(t_b)} Uhr",
        f"Ziel: {_jtext(wv.get('o1', FEHLT))}, {_hhmm(t_e)} Uhr",
        f"Strecke: {_jtext(strecke)}",
        f"Ladestand: {s0_t} → {s1_t} %" + (f" ({('%+.1f' % -ds).replace('.', ',')} Punkte)" if ds is not None else ""),
        "Energie: " + ((_punkt1(kwh) + " kWh") if kwh is not None else "unbekannt") + f" (Akku {'%.0f' % akku} kWh netto)",
        "Verbrauch: " + ((_punkt1(verbrauch) + " kWh/100 km") if verbrauch is not None else "unbekannt"),
        "Daten: fmt=1;b=" + _jtext(wv.get("b", FEHLT)) + ";e=" + _jtext(wv.get("e", FEHLT)) + f";k0={k0};k1={k1};km={km};s0={s0};s1={s1}"
        + ";kwh=" + (_jtext(kwh) if kwh is not None else "") + ";verbrauch=" + (_jtext(verbrauch) if verbrauch is not None else "")
        + f";akku={akku};km_genau=" + (_jtext(km_genau) if km_genau is not None else "")
        # seit 16.12.2026, nur mit Faktor (ohne bleibt die Zeile wie bisher): die Strecke des Trackers und der Faktor
        + ((";km_tracker=" + _jtext(km_tracker) + ";km_faktor=" + _jtext(faktor)) if faktor is not None else ""),
    ]
    text = _wert("\n".join(zeilen))
    schreiben = _wert((km_genau >= 0.1) if km_genau is not None else (km != 0))
    ende_iso = _wert(_iso_lokal(max(t_e, t_b + 60), ohne_mikro=False))
    teilen_ok = _jtext(d.get("teilen", True)).lower() not in ("false", "0")
    kg0_teilen = _wert(kg0 if (teilen_ok and wv.get("q", "") == "t" and kg1 >= kg0) else -1)
    return dict(fahrt=wv, grund=grund, nur_vorschau=nur_vorschau, akku=akku, t_b=t_b, t_e=t_e, kg0=kg0, kg1=kg1, k0=k0, k1=k1,
                km=km, km_genau=km_genau, s0=s0, s1=s1, titel=titel, text=text, schreiben=schreiben, ende_iso=ende_iso,
                kg0_teilen=kg0_teilen, versatz=_wert(_f(_states(q.km_versatz), 0)))


def _a_eintrag(w: _Arbeit, L: Lauf) -> Optional[Lauf]:
    if L.stelle == "anfang":
        v = _eintrag_rechnen(w, L.a)
        w.ruf(L.aut, "skript", "teilen", {"b": _wert(v["fahrt"].get("b", FEHLT)), "e": _wert(v["fahrt"].get("e", FEHLT)),
                                          "kg0": v["kg0_teilen"], "kg1": v["kg1"], "versatz": v["versatz"]})
        argv = [_jtext(x) for x in (v["fahrt"].get("b", FEHLT), v["fahrt"].get("e", FEHLT), v["kg0_teilen"], v["kg1"], v["versatz"])]
        argv = [x for x in argv if x != ""]  # shlex.split laesst leere Werte weg
        auf = teilen_aufruf(argv)
        if "aus" in auf:
            return _eintrag_weiter(w, replace(L, v=v), auf["aus"])
        b, e, kg0, kg1, versatz = auf["weiter"]
        return _frage(w, L, "spur_teilen", {"ab_tracker": b.timestamp() - 5, "ab_schaetzung": b.timestamp() - VORLAUF_S},
                      "spur_da", **v, _teilen=[argv], _start=w.jetzt)
    if L.stelle == "spur_da":
        antwort = L.v.get("_antwort")
        if antwort is None or "fehler" in antwort:
            return _eintrag_weiter(w, L, None)  # die Pruefung fiel aus: ungeteilt
        argv = L.v["_teilen"][0]
        b, e, kg0, kg1, versatz = teilen_aufruf(argv)["weiter"]
        erg = grenzen(b, e, kg0, kg1, versatz, antwort.get("tracker", []), antwort.get("schaetzung", []))
        return _eintrag_orte(w, replace(L, v={**L.v, "_erg": erg, "_i": 0, "_gefragt": False}))
    if L.stelle == "osm_da":
        erg = L.v["_erg"]
        g = erg["grenzen"][L.v["_i"]]
        antwort = L.v.get("_antwort")
        j = osm_ort(antwort) if isinstance(antwort, dict) else {"fehler": "Zeitablauf"}
        g["ort"] = j["ort"][:40] if j.get("ort") else UNBEKANNTER_ORT
        return _eintrag_orte(w, replace(L, v={**L.v, "_i": L.v["_i"] + 1}))
    if L.stelle == "osm_pause":
        return _eintrag_osm_fragen(w, L)
    raise _Abbruch(f"Stelle {L.stelle}")


def _eintrag_orte(w: _Arbeit, L: Lauf) -> Optional[Lauf]:
    """Der Ort je Grenze wie im Skript: Zone, sonst OpenStreetMap (eine Anfrage je Grenze, 1,1 s Abstand, bis 30 s Laufzeit)."""
    erg = L.v["_erg"]
    while L.v["_i"] < len(erg["grenzen"]):
        g = erg["grenzen"][L.v["_i"]]
        st = g["_st"]
        frei = (w.jetzt - L.v["_start"]) < OSM_BIS
        if st == "home":
            g["ort"] = ZUHAUSE
        elif _in_zone(st):
            g["ort"] = st[:40]
        elif not frei:
            g["ort"] = UNBEKANNTER_ORT
        else:
            if L.v["_gefragt"]:
                return _warte(w, L, OSM_ABSTAND, "osm_pause")
            return _eintrag_osm_fragen(w, L)
        L = replace(L, v={**L.v, "_i": L.v["_i"] + 1})
    for g in erg["grenzen"]:
        for k in ("_st", "_la", "_lo"):
            g.pop(k, None)
    return _eintrag_weiter(w, L, {"grenzen": erg["grenzen"], "halte": erg["halte"]})


def _eintrag_osm_fragen(w: _Arbeit, L: Lauf) -> Lauf:
    g = L.v["_erg"]["grenzen"][L.v["_i"]]
    pos = osm_position(str(g["_la"]), str(g["_lo"]))
    L = replace(L, v={**L.v, "_gefragt": True})
    if pos is None:  # das Skript fragt dann nicht und gibt "keine Position"
        g["ort"] = UNBEKANNTER_ORT
        return _eintrag_orte(w, replace(L, v={**L.v, "_i": L.v["_i"] + 1}))
    return _frage(w, L, "osm", {"lat": pos[0], "lon": pos[1], "grenze": g["e"]}, "osm_da")


def _eintrag_weiter(w: _Arbeit, L: Lauf, teilung: Optional[Dict[str, Any]]) -> Optional[Lauf]:
    """Nach dem Teilen: Teile als eigene Ereignisse, sonst der Termin; dann die Wartezettel leeren."""
    v = L.v
    wv = v["fahrt"]
    gr = teilung.get("grenzen", []) if isinstance(teilung, dict) else []
    teile: List[Dict[str, Any]] = []
    if gr:
        nb, ns, nkg, nk, no = wv.get("b", FEHLT), v["s0"], v["kg0"], v["k0"], wv.get("o0", FEHLT)
        for g in gr:
            teile.append({"b": nb, "e": g.get("e", FEHLT), "s0": ns, "s1": g.get("s_e", FEHLT), "z": -1, "k0": nk, "kg0": nkg,
                          "kg1": g.get("kg", FEHLT), "o0": no, "o1": g.get("ort", FEHLT), "q": "t"})
            nb, ns, nkg, nk, no = g.get("b", FEHLT), g.get("s_b", FEHLT), g.get("kg", FEHLT), _i(g.get("kg", FEHLT)), g.get("ort", FEHLT)
        teile.append(dict(wv, b=nb, s0=ns, kg0=nkg, k0=nk, o0=no))
        teile = _wert(teile)
    if len(teile) > 1:
        for i, t in enumerate(teile):
            letzter = i == len(teile) - 1
            kgx = _f(t.get("kg1", FEHLT), -1)
            _feuern(w, L.aut, EINTRAG_EREIGNIS, {
                "fahrt": wie_ha(_json(t)), "km_ende": _i(kgx) if kgx >= 0 else -1, "grund": v["grund"], "teilen": False,
                "anker_bis": _wert(_ts(teile[i + 1]["b"]) if not letzter else L.a.daten.get("anker_bis", WEIT_WEG)),
                "nur_vorschau": v["nur_vorschau"]})
    if _bool(v["nur_vorschau"]):
        return None
    if _bool(v["schreiben"]) and len(teile) < 2:
        w.ruf(L.aut, "kalender", "kalender", {"summary": _jtext(v["titel"]), "description": _jtext(v["text"]),
                                              "location": _jtext(wv.get("o1", FEHLT)), "start_date_time": _jtext(wv.get("b", FEHLT)),
                                              "end_date_time": _jtext(v["ende_iso"])})
    if _wenn(lambda: w.z.wartet.startswith("{") and json.loads(w.z.wartet) == wv):
        _setzen(w, L.aut, WARTET, "")
    if _wenn(lambda: w.z.wartet2.startswith("{") and json.loads(w.z.wartet2) == wv):
        _setzen(w, L.aut, WARTET2, "")
    return None


# --------------------------------------------------------------------------------------------------------------
# Fahrt endet ohne CarPlay-Signal (Vorlage), 03.11.
# --------------------------------------------------------------------------------------------------------------
def _ohne_signal_wert(z: Zustand, q: Quellen, jetzt: float) -> Optional[bool]:
    """Die Vorlage des Ausloesers; None bei einem Fehler (HA laesst den Ausloeser dann, wie er ist)."""
    try:
        l = _merk(z.laufend)
        az = _f(_attr(q.anker_zeit, "timestamp"), 0)
        tr = q.iphone
        return ("b" in l and az > _ts(l["b"]) + OHNE_SIGNAL_NACH_BEGINN_S and (jetzt - az) > OHNE_SIGNAL_APP_S and tr is not None
                and (jetzt - tr.aktualisiert) > OHNE_SIGNAL_IPHONE_S)
    except VORLAGENFEHLER:
        return None


def _ohne_signal_kippt(z: Zustand, q: Quellen) -> Optional[float]:
    """Wann die Vorlage ohne einen Wechsel wahr wird: zur ersten vollen Minute (plus Versatz) nach beiden Fristen."""
    try:
        l = _merk(z.laufend)
        az = _f(_attr(q.anker_zeit, "timestamp"), 0)
        tr = q.iphone
        if not ("b" in l and az > _ts(l["b"]) + OHNE_SIGNAL_NACH_BEGINN_S and tr is not None):
            return None
    except VORLAGENFEHLER:
        return None
    ab = max(az + OHNE_SIGNAL_APP_S, tr.aktualisiert + OHNE_SIGNAL_IPHONE_S, z.ohne_signal_bis)
    m = math.floor(ab / 60) * 60 + UHR_VERSATZ
    while m <= ab + 1e-6:
        m += 60
    return m


def _a_ohne_signal(w: _Arbeit, L: Lauf) -> Optional[Lauf]:
    ts = _attr(w.q.anker_zeit, "timestamp")
    try:
        ende = _iso_lokal(float(ts), ohne_mikro=False)
    except (TypeError, ValueError):
        raise _Abbruch("timestamp_local")
    _feuern(w, L.aut, ENDE_NACHTRAGEN, {"ende": _wert(ende), "quelle": "App im Auto 15 min still, iPhone 10 min ohne neuen Standort"})
    return None


# --------------------------------------------------------------------------------------------------------------
# Fahrt beginnt ohne Bluetooth-Signal, 03.11. (Display-Skala 23.11.)
# --------------------------------------------------------------------------------------------------------------
def _a_ohne_bt(w: _Arbeit, L: Lauf) -> Optional[Lauf]:
    q, a, jetzt = w.q, L.a, w.jetzt
    if (a.id == "app" and a.alt is not None and a.neu is not None and _ist_zahl(a.neu.zustand)
            and (a.neu.geaendert - a.alt.geaendert) > 600):
        _setzen(w, L.aut, APP_WACH, _json({"t": _iso_lokal(a.neu.geaendert),
                                           "s": _rund(_f_ohne(a.neu.zustand) + _f(_states(q.anzeige_versatz), 0), 1)}))
    l, p, wach = _merk(w.z.laufend), _merk(w.z.parkplatz), _merk(w.z.app_wach)
    ap = q.app
    app_aktiv = ap is not None and _ist_zahl(ap.zustand) and (jetzt - ap.gemeldet) < 120
    d = q.iphone
    iphone_frisch = (d is not None and (jetzt - d.aktualisiert) < 600 and _f(_attr_fehlt(d, "gps_accuracy"), 9999) < 200)
    la, lo = _attr(q.iphone, "latitude"), _attr(q.iphone, "longitude")
    pb, pl = _f(w.z.breite, 0), _f(w.z.laenge, 0)
    abstand = _wert(_f(distanz_km(la, lo, pb, pl), 0) if (_zahltyp(la) and _zahltyp(lo) and pb != 0 and pl != 0) else 0)
    if not _wenn(lambda: "b" not in l and app_aktiv and iphone_frisch and abstand > 0.5 and "t" in wach and "e" in p):
        return None
    nach_halt = _ts(wach["t"]) >= _ts(p["e"])
    kurz_danach = jetzt - _ts(p["e"]) < 1800
    if nach_halt:
        beginn = _wert(wach["t"])
        s0 = _wert(wach.get("s", FEHLT))
    elif kurz_danach:
        beginn = _wert(p["e"])
        s0 = _wert(p.get("s", FEHLT))
    else:
        beginn = _wert(_iso_lokal(jetzt))
        s0 = _wert(_rund(_f_ohne(_states(q.app)) + _f(_states(q.anzeige_versatz), 0), 1) if _ist_zahl(_states(q.app)) else -1)
    km = _states(q.eu_km)
    for x in (beginn, s0):
        if x is FEHLT or isinstance(x, _Fehlt):
            raise _Abbruch("Merkzettel unvollstaendig")
    _setzen(w, L.aut, LAUFEND, _json({"b": beginn, "s0": s0, "k0": _i(km) if _ist_zahl(km) else -1,
                                      "o0": p.get("o", UNBEKANNTER_ORT), "q": "app"}))
    return None


# --------------------------------------------------------------------------------------------------------------
# Ladestand am Beginn nachschaerfen, 04.11.
# --------------------------------------------------------------------------------------------------------------
def _a_nachschaerfen(w: _Arbeit, L: Lauf) -> Optional[Lauf]:
    q, a = w.q, L.a
    if a.id == "frisch":
        if L.stelle == "anfang":
            l = _merk(w.z.laufend)
            b = _ts(l["b"], 0) if "b" in l else 0
            alt = _f(_attr_fehlt(a.alt, "timestamp"), 0) if a.alt is not None else 0
            neu = _f(_attr_fehlt(a.neu, "timestamp"), 0) if a.neu is not None else 0
            if not _wenn(lambda: b > 0 and alt > 0 and alt < b - 3600 and neu >= b and neu <= b + 300):
                return None
            return _warte(w, L, 3, "nach_3s", l=l)  # Schaetzung nachziehen lassen
        l = L.v["l"]
        l2 = _merk(w.z.laufend)
        s0_neu = _wert(_rund(_f(_states(q.schaetzung), -1), 1))
        if not _wenn(lambda: "b" in l2 and l2["b"] == l["b"] and s0_neu > 0):
            return None
        _setzen(w, L.aut, LAUFEND, _json(dict(l2, s0=s0_neu)))
        return None
    b = _wert(_jtext(a.daten.get("b", "")))
    s0_neu = _wert(_rund(_f(a.daten.get("s0", FEHLT), -1), 1))
    ziel = ""
    for rolle in (LAUFEND, WARTET, WARTET2):
        t = w.merk(rolle)
        if ziel == "" and t.startswith("{") and _merk(t).get("b", "") == b:
            ziel = rolle
    if not _wenn(lambda: ziel != "" and s0_neu > 0):
        return None
    _setzen(w, L.aut, ziel, _json(dict(_merk(w.merk(ziel)), s0=s0_neu)))
    return None


# --------------------------------------------------------------------------------------------------------------
# Fahrt beginnt (Zuendung), 09.11., Beginn mit der ersten Bewegung 11.11.
# --------------------------------------------------------------------------------------------------------------
def _beginnt_wartet(w: _Arbeit, L: Lauf) -> bool:
    q = w.q
    return (_states(q.bewegung) == "on" or _f(_states(q.tempo), 0) > 5 or _attr(q.tracker, "ignition") == False)  # noqa: E712


def _a_beginnt_zuendung(w: _Arbeit, L: Lauf) -> Optional[Lauf]:
    q = w.q
    if L.stelle == "anfang":
        if L.a.id == "start":
            return _warte(w, L, 60, "nach_start")  # nach dem Start erst die Tracker-Werte ankommen lassen
        L = replace(L, stelle="nach_start")
    if L.stelle == "nach_start":
        odo = _wert(_attr(q.tracker, "odometer"))
        l = _merk(w.z.laufend)
        if _wenn(lambda: "b" in l and (w.jetzt - _ts(l["b"])) < ZWOELF_H):
            return None  # Fahrt laeuft schon, Beginn bleibt
        if _wenn(lambda: _attr(q.tracker, "ignition") != True):  # noqa: E712
            return None  # Zuendung nicht an
        v = _f(_states(q.km_versatz), 0)
        kg0 = _wert(_rund(_f_ohne(odo) / 1000 + v, 3) if (_zahltyp(odo) and odo >= 0) else -1)
        z = _states(q.tracker)
        pm = _merk(w.z.parkplatz)
        if z == "home":
            ort = ZUHAUSE
        elif z not in NICHT_IN_ZONE:
            ort = z[:40]
        elif "o" in pm and pm["o"] not in ("", UNBEKANNTER_ORT):
            if not isinstance(pm["o"], str):
                raise _Abbruch("Parkplatz o ist kein Text")
            ort = pm["o"][:40]
        else:
            ort = _adresse_nah(q, w.jetzt) or UNBEKANNTER_ORT
        ort = _wert(ort)
        L = replace(L, v={**L.v, "kg0": kg0, "ort": ort})
        if _beginnt_wartet(w, L):
            L = replace(L, stelle="nach_bewegung")
        else:
            return _warte_bis(w, L, ZWOELF_H, "nach_bewegung")
    if L.stelle == "nach_bewegung":
        if L.v.get("_zeitablauf"):
            return None  # 12 h ohne Bewegung: continue_on_timeout false
        if _wenn(lambda: _attr(q.tracker, "ignition") == False and _states(q.bewegung) != "on"):  # noqa: E712
            return None  # Zuendung aus ohne Bewegung, keine Fahrt
        beginn = _wert(_iso_lokal(w.jetzt))
        l2 = _merk(w.z.laufend)
        if _wenn(lambda: "b" in l2 and (_ts(beginn) - _ts(l2["b"])) < ZWOELF_H):
            return None  # Fahrt wurde inzwischen schon begonnen
        kg0, ort = L.v["kg0"], L.v["ort"]
        _setzen(w, L.aut, LAUFEND, _json({"b": beginn, "s0": _rund(_f(_states(q.schaetzung), -1), 1),
                                          "k0": _i(kg0) if kg0 >= 0 else -1, "kg0": kg0, "o0": ort, "q": "t"}))
        return None
    raise _Abbruch(f"Stelle {L.stelle}")


# --------------------------------------------------------------------------------------------------------------
# Fahrt endet (Zuendung), 09.11.; sofort schreiben 11.11.; Neustart mit stop 28.11.
# --------------------------------------------------------------------------------------------------------------
def _a_endet_zuendung(w: _Arbeit, L: Lauf) -> Optional[Lauf]:
    q = w.q
    if L.stelle == "anfang":
        if L.a.id == "neustart":
            return _warte(w, L, 120, "nach_neustart")
        L = replace(L, stelle="haupt")
    if L.stelle == "nach_neustart":
        if not (q.tracker is not None and _attr(q.tracker, "ignition") == False):  # noqa: E712
            w.notiere("Fahrt endet (Zuendung): Zuendung nach dem Neustart nicht aus, die Fahrt laeuft weiter")
            return None
        L = replace(L, stelle="haupt")
    if L.stelle == "haupt":
        ende = _wert(_iso_lokal(w.jetzt))
        l = _merk(w.z.laufend)
        if _wenn(lambda: "b" not in l or l.get("q", "") != "t"):
            return None  # keine laufende Fahrt vom Tracker
        if L.a.id == "neustart":
            odo = _wert(_attr(q.tracker, "odometer"))
        else:  # trigger.to_state.attributes.odometer | default(-1): nur ein fehlendes Attribut wird -1
            odo = _wert(L.a.neu.attr["odometer"] if "odometer" in L.a.neu.attr else -1)
        kg0 = _wert(_f(l.get("kg0", FEHLT), -1))
        v = _f(_states(q.km_versatz), 0)
        kg1 = _wert(_rund(_f_ohne(odo) / 1000 + v, 3) if (_zahltyp(odo) and odo >= 0) else -1)
        km_genau = _wert(_rund(kg1 - kg0, 2) if (kg0 >= 0 and kg1 >= kg0) else None)
        z = _wert(_f(_states(q.zaehler), -1))
        app_seit_beginn = _f(_attr(q.anker_zeit, "timestamp"), 0) >= _ts(l["b"]) - 60
        s1 = _wert(_rund(_f(_states(q.schaetzung), -1), 1) if app_seit_beginn else -1)
        breite = _wert(_rund(_f(_attr(q.tracker, "latitude"), 0), 5))
        laenge = _wert(_rund(_f(_attr(q.tracker, "longitude"), 0), 5))
        zz = _states(q.tracker)
        zone_ort = _wert(ZUHAUSE if zz == "home" else (zz[:40] if zz not in NICHT_IN_ZONE else ""))
        _setzen(w, L.aut, LAUFEND, "")
        if _wenn(lambda: km_genau is not None and km_genau < 0.1):
            return None  # Zuendung an ohne Fahrt (unter 0,1 km), kein Eintrag, Parkplatz bleibt
        if _wenn(lambda: breite != 0 and laenge != 0):
            _zahl_setzen(w, L.aut, BREITE, breite)
            _zahl_setzen(w, L.aut, LAENGE, laenge)
        fragen = zone_ort == "" and breite != 0 and laenge != 0
        lat, lon = (breite, laenge) if fragen else (0, 0)
        w.ruf(L.aut, "skript", "osm", {"lat": lat, "lon": lon})  # shell_command.auto_osm_adresse
        L = replace(L, v={**L.v, "ende": ende, "l": l, "kg0": kg0, "kg1": kg1, "z": z, "s1": s1, "zone_ort": zone_ort})
        pos = osm_position(_jtext(lat), _jtext(lon))
        if pos is None:
            L = replace(L, v={**L.v, "_antwort": {"fehler": "keine Position"}, "_ohne_frage": True})
            L = replace(L, stelle="osm_da")
        else:
            return _frage(w, L, "osm", {"lat": pos[0], "lon": pos[1], "ende": ende}, "osm_da")
    if L.stelle == "osm_da":
        antwort = L.v.get("_antwort")
        if L.v.get("_ohne_frage"):
            j = antwort
        else:
            j = osm_ort(antwort) if isinstance(antwort, dict) else {}
        osm_text = j.get("ort", "")
        osm_text = _wert(osm_text[:40] if isinstance(osm_text, str) else _jtext(osm_text)[:40])
        zone_ort = L.v["zone_ort"]
        if zone_ort != "":
            ort = zone_ort
        elif osm_text != "":
            ort = osm_text
        else:
            ort = _adresse_nah(q, w.jetzt) or UNBEKANNTER_ORT
        ort = _wert(ort)
        ende, l, s1 = L.v["ende"], L.v["l"], L.v["s1"]
        _setzen(w, L.aut, PARKPLATZ, _json({"o": ort, "e": ende, "s": s1}))
        L = replace(L, v={**L.v, "ort": ort})
        if _wenn(lambda: w.z.wartet.startswith("{")):
            _feuern(w, L.aut, EINTRAG_EREIGNIS, {"fahrt": wie_ha(w.z.wartet), "km_ende": -1,
                                                 "grund": "Fahrt danach endete vor dem Schreiben", "anker_bis": _wert(_ts(l["b"]))})
            return _warte(w, L, 2, "nach_2s")
        L = replace(L, stelle="nach_2s")
    if L.stelle == "nach_2s":
        v = L.v
        l = v["l"]
        for k in ("b", "s0", "o0"):
            if k not in l:
                raise _Abbruch(f"laufend ohne {k}")
        _setzen(w, L.aut, WARTET, _json({"b": l["b"], "e": v["ende"], "s0": l["s0"], "s1": v["s1"], "z": v["z"],
                                         "k0": l.get("k0", -1), "kg0": v["kg0"], "kg1": v["kg1"], "o0": l["o0"], "o1": v["ort"],
                                         "q": "t"}))
        if _wenn(lambda: v["s1"] >= 0 and _f(_attr(q.anker_zeit, "timestamp"), 0) >= _ts(v["ende"]) - 120):
            return _warte(w, L, 5, "schreiben")  # Ladestand frisch: sofort schreiben (11.11.)
        return _warte(w, L, 300, "schreiben")
    if L.stelle == "schreiben":
        v = L.v
        ende, l, z = v["ende"], v["l"], v["z"]
        wz = _merk(w.z.wartet)
        if _wenn(lambda: "e" not in wz or wz["e"] != ende):
            return None  # diese Fahrt wurde schon geschrieben
        if _wenn(lambda: not w.z.laufend.startswith("{")):
            if (_f(_states(q.zaehler), -1) <= z + 0.05 and _f(_attr(q.anker_zeit, "timestamp"), 0) >= _ts(l["b"]) - 60
                    and _ist_zahl(_states(q.schaetzung))):
                s1_neu = _wert(_rund(_f_ohne(_states(q.schaetzung)), 1))
            else:
                s1_neu = _wert(wz.get("s1", FEHLT))
            o1 = wz.get("o1", "")
            if o1 not in ("", UNBEKANNTER_ORT):
                ort_neu = o1
            else:
                ort_neu = _adresse_nah(q, w.jetzt) or wz.get("o1", UNBEKANNTER_ORT)
            ort_neu = _wert(ort_neu)
            _setzen(w, L.aut, WARTET, _json(dict(wz, s1=s1_neu, o1=ort_neu)))
            _setzen(w, L.aut, PARKPLATZ, _json({"o": ort_neu, "e": ende, "s": s1_neu}))
        kg1 = v["kg1"]
        _feuern(w, L.aut, EINTRAG_EREIGNIS, {"fahrt": wie_ha(w.z.wartet), "km_ende": _i(kg1) if kg1 >= 0 else -1,
                                             "grund": "km-Stand vom Tracker"})
        return None
    raise _Abbruch(f"Stelle {L.stelle}")


# --------------------------------------------------------------------------------------------------------------
# Standzeit buchen, 24.11.
# --------------------------------------------------------------------------------------------------------------
def _standzeit_wartet(w: _Arbeit, L: Lauf) -> bool:
    return _f(_attr(w.q.anker_zeit, "timestamp"), 0) >= L.v["schwelle"]


_WOCHENTAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def _a_standzeit(w: _Arbeit, L: Lauf) -> Optional[Lauf]:
    q, a = w.q, L.a
    if L.stelle == "anfang":
        l_neu = _merk(a.neu.zustand if (a.id == "fahrt" and a.neu is not None) else "")
        l_alt = _merk(a.alt.zustand if (a.id == "fahrt" and a.alt is not None) else "")
        p_start = "x" + w.z.parkplatz
        m_start = "x" + w.z.standzeit
        if _wenn(lambda: a.id == "fahrt" and not ("b" in l_neu and l_neu.get("q", "") == "t" and l_neu["b"] != l_alt.get("b", ""))):
            return None  # keine neue Tracker-Fahrt
        if _wenn(lambda: a.id == "aus" and not (
                (w.jetzt - a.alt.geaendert) >= 300 and not w.z.laufend.startswith("{")
                and _states(q.bewegung) == "off" and q.bewegung.geaendert <= a.alt.geaendert)):
            return None  # keine Standphase von mindestens 5 min ohne Fahrt und ohne Bewegung
        schwelle = _wert(_ts(l_neu.get("b", FEHLT)) if a.id == "fahrt" else w.jetzt)
        L = replace(L, v={"l_neu": l_neu, "p_start": p_start, "m_start": m_start, "schwelle": schwelle})
        if _standzeit_wartet(w, L):
            L = replace(L, stelle="nach_warten")
        else:
            return _warte_bis(w, L, 200 if a.id == "fahrt" else 900, "nach_warten")
    if L.stelle == "nach_warten":
        return _warte(w, L, 10, "rechnen")  # Recorder und Schaetzung nachziehen lassen
    if L.stelle == "rechnen":
        v = L.v
        l_neu, schwelle = v["l_neu"], v["schwelle"]
        z = _wert(_f(_attr(q.anker_zeit, "timestamp"), 0))
        frisch = _f(_attr(q.anker_zeit, "timestamp"), 0) >= schwelle
        if _wenn(lambda: a.id == "aus" and (not frisch or w.z.laufend.startswith("{") or ("x" + w.z.parkplatz) != v["p_start"])):
            return None  # kein frischer Wert nach dem Ausschalten oder inzwischen eine Fahrt
        mit_ende = a.id == "fahrt" and frisch and z <= schwelle + 180
        bis = _wert(l_neu.get("b", FEHLT) if a.id == "fahrt" else _iso_lokal(z))
        ende = _wert(_iso_lokal(z) if mit_ende else "keins")
        s_ende = _wert(_rund(_f(_states(q.schaetzung), -1), 1) if mit_ende else -1)
        p = _merk(w.z.parkplatz)
        m = _merk(v["m_start"][1:])
        mit_marke = "t" in m and "e" in p and _ts(m["t"], 0) > _ts(p["e"], 0)
        von = _wert(m["t"] if mit_marke else p.get("e", ""))
        s_von = _wert(_f(m.get("s", FEHLT) if mit_marke else p.get("s", -1), -1))
        o = p.get("o", UNBEKANNTER_ORT)
        if not isinstance(o, str):
            raise _Abbruch(f"Ort ist kein Text: {o!r}")
        ort = _wert(o[:40])
        if a.id == "fahrt" and _i(l_neu.get("k0", -1), -1) >= 0:
            k = _wert(_i(l_neu["k0"]))
        else:
            odo = _attr(q.tracker, "odometer")
            vv = _f(_states(q.km_versatz), 0)
            k = _wert(_i(float(odo) / 1000 + vv) if _zahltyp(odo) else -1)
        if _wenn(lambda: von == "" or _ts(von, 0) <= 0 or _ts(von, 0) >= _ts(bis, 0)):
            return None  # kein Beginn der Standzeit
        w.ruf(L.aut, "skript", "standzeit", {"von": von, "s_von": s_von, "bis": bis, "ende": ende, "s_ende": s_ende})
        argv = [x for x in (_jtext(von), _jtext(s_von), _jtext(bis), _jtext(ende), _jtext(s_ende)) if x != ""]
        L = replace(L, v={**v, "ort": ort, "k": k, "_argv": argv})
        auf = standzeit_aufruf(argv)
        if "aus" in auf:
            L = replace(L, v={**L.v, "_erg": auf["aus"]}, stelle="gebucht")
        else:
            t0, s_v, t1, en, s_e, tz, ab, oben = auf["weiter"]
            return _frage(w, L, "spur_standzeit", {"ab": ab, "oben": oben}, "spur_da")
    if L.stelle == "spur_da":
        antwort = L.v.get("_antwort")
        if antwort is None or "fehler" in antwort:
            erg = {}  # das Skript fiel aus: nichts buchen
        else:
            t0, s_v, t1, en, s_e, tz, ab, oben = standzeit_aufruf(L.v["_argv"])["weiter"]
            reihen, zeit = standzeit_spur(antwort, ab, oben)
            erg = buchen(reihen, zeit, t0, s_v, t1, en, s_e, tz)
        L = replace(L, v={**L.v, "_erg": erg}, stelle="gebucht")
    if L.stelle == "gebucht":
        v = L.v
        erg = _wert(v["_erg"]) if isinstance(v["_erg"], dict) else {}
        akku = _wert(_f(_states(q.akku), 77))
        if _wenn(lambda: ("x" + w.z.standzeit) != v["m_start"]):
            w.notiere("Standzeit buchen: ein anderer Lauf hat inzwischen gebucht")
            return None
        for it in (erg.get("eintraege") or []):
            _standzeit_termin(w, L, it, akku, v["ort"], v["k"])
        if _wenn(lambda: a.id == "fahrt" and _zahltyp(erg.get("fahrt_s0"))):
            _feuern(w, L.aut, START_LADESTAND, {"b": _wert(v["l_neu"].get("b", FEHLT)), "s0": _wert(erg["fahrt_s0"])})
        gb = erg.get("gebucht_bis")
        if _wenn(lambda: isinstance(gb, dict) and "t" in gb):
            _setzen(w, L.aut, STANDZEIT_MERK, _json({"t": gb["t"], "s": gb.get("s", FEHLT)}))
        return None
    raise _Abbruch(f"Stelle {L.stelle}")


def _standzeit_termin(w: _Arbeit, L: Lauf, it: Dict[str, Any], akku: Any, ort: Any, k: Any) -> None:
    s0, s1 = it["s0"], it["s1"]
    ds = _wert(_rund(s0 - s1, 1))
    kwh = _wert(_rund(_rund(s0 - s1, 1) * akku / 100, 1))
    tb, te = _ts(it["b"]), _ts(it["e"])
    if _tag(tb) == _tag(te):
        zeiten = f"{_hhmm(tb)}–{_hhmm(te)} Uhr"
    else:
        wt_b = _WOCHENTAGE[datetime.fromtimestamp(tb, timezone.utc).astimezone(ZONE).weekday()]
        wt_e = _WOCHENTAGE[datetime.fromtimestamp(te, timezone.utc).astimezone(ZONE).weekday()]
        zeiten = f"{wt_b} {_hhmm(tb)} – {wt_e} {_hhmm(te)} Uhr"
    zeiten = _wert(zeiten)
    m = int((te // 60) - (tb // 60))
    dauer = _wert(f"{m} min" if m < 60 else f"{m // 60} h {m % 60} min")
    art = it["art"]
    zeilen = [f"Ort: {_jtext(ort)}, {_jtext(zeiten)}", f"Dauer: {_jtext(dauer)}"]
    if art == "standklima":
        zeilen.append(f"Aktiv: {it['aktiv_min']} min")
    zeilen += [
        f"Ladestand: {_punkt1(s0)} → {_punkt1(s1)} % ({('%+.1f' % -ds).replace('.', ',')} Punkte)",
        f"Energie: {_punkt1(kwh)} kWh (Akku {'%.0f' % akku} kWh netto)",
        f"Daten: fmt=1;b={it['b']};e={it['e']};k0={k};k1={k};km=0;s0={s0};s1={s1};kwh={kwh};verbrauch=;akku={akku};km_genau=0;"
        f"art={art};aktiv_min={it['aktiv_min']}",
    ]
    titel = ("Standklimatisierung" if art == "standklima" else "Standverbrauch") + f" · {_punkt1(s0)} → {_punkt1(s1)} %"
    w.ruf(L.aut, "kalender", "kalender", {"summary": titel, "description": "\n".join(zeilen), "location": _jtext(ort),
                                          "start_date_time": it["b"], "end_date_time": it["e"]})


_AUTOMATIONEN: Dict[str, Callable[[_Arbeit, Lauf], Optional[Lauf]]] = {
    BEGINNT_CARPLAY: _a_beginnt_carplay,
    ENDET_CARPLAY: _a_endet_carplay,
    KM_ZUORDNEN: _a_km_zuordnen,
    NACHTS: _a_nachts,
    EINTRAG: _a_eintrag,
    OHNE_SIGNAL: _a_ohne_signal,
    OHNE_BT: _a_ohne_bt,
    NACHSCHAERFEN: _a_nachschaerfen,
    BEGINNT_ZUENDUNG: _a_beginnt_zuendung,
    ENDET_ZUENDUNG: _a_endet_zuendung,
    STANDZEIT: _a_standzeit,
}
_WARTE_BEDINGUNG: Dict[str, Callable[[_Arbeit, Lauf], bool]] = {
    BEGINNT_ZUENDUNG: _beginnt_wartet,
    STANDZEIT: _standzeit_wartet,
}


# --------------------------------------------------------------------------------------------------------------
# Laeufe: starten, weiterrechnen, beenden
# --------------------------------------------------------------------------------------------------------------
def _ausloesen(w: _Arbeit, aut: str, a: Ausloeser) -> None:
    """Ein Ausloeser einer Automation, nach ihrem Modus."""
    if aut in w.z.aus:
        return  # ausgeschaltet: der Ausloeser haengt nicht
    modus, hoechstens = MODUS[aut]
    eigene = [L for L in w.z.laeufe if L.aut == aut]
    if modus == "single" and eigene:
        w.notiere(f"{aut}: laeuft schon, Ausloeser faellt weg")
        return
    if len(eigene) >= hoechstens:
        w.notiere(f"{aut}: hoechstens {hoechstens} Laeufe, Ausloeser faellt weg")
        return
    nr = w.z.nr + 1
    L = Lauf(aut, nr, a, seit=w.jetzt)
    w.z = replace(w.z, nr=nr)
    if modus == "queued" and any(x.warten != "schlange" for x in eigene):
        w.z = replace(w.z, laeufe=w.z.laeufe + (L,))
        return
    _rechnen(w, replace(L, warten=""))


def _rechnen(w: _Arbeit, L: Lauf) -> None:
    """Rechnet einen Lauf ab seiner Stelle, bis er wartet oder endet."""
    try:
        neu = _AUTOMATIONEN[L.aut](w, L)
    except VORLAGENFEHLER as ex:
        w.notiere(f"{L.aut}: Fehler, der Lauf endet ({type(ex).__name__}: {ex})")
        neu = None
    andere = tuple(x for x in w.z.laeufe if x.nr != L.nr)
    if neu is not None:
        w.z = replace(w.z, laeufe=andere + (neu,))
        return
    w.z = replace(w.z, laeufe=andere)
    if MODUS[L.aut][0] == "queued":
        naechster = next((x for x in andere if x.aut == L.aut and x.warten == "schlange"), None)
        if naechster is not None:
            _rechnen(w, replace(naechster, warten=""))


def _weiter(w: _Arbeit, L: Lauf, **v) -> None:
    _rechnen(w, replace(L, warten="", bis=None, v={**L.v, **v}))


def _wartende_pruefen(w: _Arbeit) -> None:
    """Laeufe in wait_template oder wait_for_trigger, deren Bedingung jetzt gilt, gehen weiter (in der Reihenfolge ihres Wartens)."""
    while True:
        dran = [L for L in w.z.laeufe if L.warten == "vorlage" and _WARTE_BEDINGUNG[L.aut](w, L)]
        if not dran:
            return
        L = min(dran, key=lambda x: (x.seit, x.nr))
        _weiter(w, L)


def _abarbeiten(w: _Arbeit) -> None:
    """Was der Bus hinten angestellt hat, der Reihe nach; danach die erfuellten Warten."""
    while True:
        while w.reihe:
            art, *rest = w.reihe.pop(0)
            if art == "ereignis":
                _ereignis(w, rest[0], rest[1], rest[2])
            else:
                _merk_wechsel(w, rest[0], rest[1], rest[2])
        _wartende_pruefen(w)
        if not w.reihe:
            return


def _merk_wechsel(w: _Arbeit, rolle: str, alt: str, neu: str) -> None:
    """Ein Lauf hat einen Merkzettel geaendert: Standzeit buchen hoert auf die laufende Fahrt, die Vorlage "ohne Signal" rechnet."""
    if rolle == LAUFEND:
        _vorlage_ohne_signal(w)
        _ausloesen(w, STANDZEIT, Ausloeser("fahrt", w.jetzt, Stand(alt, {}, 0, 0, 0), Stand(neu, {}, w.jetzt, w.jetzt, w.jetzt)))


def _ereignis(w: _Arbeit, rolle: str, daten: Dict[str, Any], gefeuert: float) -> None:
    """Ein Ereignis auf dem Bus: Automationen in ihrer Reihenfolge, dann ein wartendes "verbunden"."""
    a = lambda i: Ausloeser(i, w.jetzt, daten=daten, gefeuert=gefeuert)  # noqa: E731
    if rolle == VERBUNDEN:
        _ausloesen(w, BEGINNT_CARPLAY, a("verbunden"))
        for L in sorted((x for x in w.z.laeufe if x.warten == "verbunden"), key=lambda x: (x.seit, x.nr)):
            if L.nr in {x.nr for x in w.z.laeufe}:
                _weiter(w, L, verbunden=True)
    elif rolle == GETRENNT:
        _ausloesen(w, ENDET_CARPLAY, a("carplay"))
    elif rolle == ENDE_NACHTRAGEN:
        _ausloesen(w, ENDET_CARPLAY, a("nachtrag"))
    elif rolle == KM_NACHTRAGEN:
        aa = a("nachtrag")
        if _km_bedingung(aa):
            _ausloesen(w, KM_ZUORDNEN, aa)
    elif rolle == START_LADESTAND:
        _ausloesen(w, NACHSCHAERFEN, a("nachtrag"))
    elif rolle == EINTRAG_EREIGNIS:
        aa = a("eintrag")
        if _eintrag_bedingung(aa):
            _ausloesen(w, EINTRAG, aa)


def _vorlage_ohne_signal(w: _Arbeit) -> None:
    """HA rechnet die Vorlage bei jedem Wechsel ihrer Quellen und zur vollen Minute; sie feuert nur, wenn sie scharf war."""
    if OHNE_SIGNAL in w.z.aus:
        return
    wert = _ohne_signal_wert(w.z, w.q, w.jetzt)
    if wert is None or wert == w.z.ohne_signal_wert:
        return
    w.z = replace(w.z, ohne_signal_wert=wert)
    if not wert:
        w.z = replace(w.z, ohne_signal_scharf=True)
        return
    if w.z.ohne_signal_scharf:
        w.z = replace(w.z, ohne_signal_scharf=False)
        _ausloesen(w, OHNE_SIGNAL, Ausloeser("vorlage", w.jetzt))


def _attr_wechsel(alt: Optional[Stand], neu: Optional[Stand], k: str, nach: Any) -> bool:
    """state-Ausloeser mit attribute und to: das Attribut hat sich geaendert und ist jetzt `nach`."""
    if neu is None:
        return False
    a = alt.attr.get(k) if alt is not None else None
    b = neu.attr.get(k)
    return a != b and b == nach


def _zustand_wechsel(alt: Optional[Stand], neu: Optional[Stand], von: Optional[str], nach: Optional[str]) -> bool:
    if neu is None:
        return False
    a = alt.zustand if alt is not None else None
    if a == neu.zustand:
        return False
    return (von is None or a == von) and (nach is None or neu.zustand == nach)


def _wechsel(w: _Arbeit, e: Ereignis) -> None:
    """Eine Quelle hat sich geaendert (state_changed): Ausloeser in der Reihenfolge der Automationen, dann die Vorlage."""
    rolle, alt, neu = e.quelle, e.alt, e.neu
    t = w.jetzt
    if rolle == "eu_km":
        if neu is not None and (alt.attr.get("data_captured_at") if alt else None) != neu.attr.get("data_captured_at"):
            aa = Ausloeser("eu", t, alt, neu)
            if _km_bedingung(aa):
                _ausloesen(w, KM_ZUORDNEN, aa)
    if rolle in ("iphone", "anker_zeit"):
        _vorlage_ohne_signal(w)
    if rolle == "app" and neu is not None:
        _ausloesen(w, OHNE_BT, Ausloeser("app", t, alt, neu))
    if rolle == "iphone" and neu is not None:
        _ausloesen(w, OHNE_BT, Ausloeser("iphone", t, alt, neu))
    if rolle == "anker_zeit" and neu is not None:
        _ausloesen(w, NACHSCHAERFEN, Ausloeser("frisch", t, alt, neu))
    if rolle == "tracker" and _attr_wechsel(alt, neu, "ignition", True):
        _ausloesen(w, BEGINNT_ZUENDUNG, Ausloeser("zuendung", t, alt, neu))
    if rolle == "bewegung" and _zustand_wechsel(alt, neu, None, "on"):
        _ausloesen(w, BEGINNT_ZUENDUNG, Ausloeser("bewegung", t, alt, neu))
    if rolle == "tracker" and _attr_wechsel(alt, neu, "ignition", False):
        _ausloesen(w, ENDET_ZUENDUNG, Ausloeser("zuendung", t, alt, neu))
    if rolle == "zuendung" and _zustand_wechsel(alt, neu, "on", "off"):
        _ausloesen(w, STANDZEIT, Ausloeser("aus", t, alt, neu))


# --------------------------------------------------------------------------------------------------------------
# Termine: Warten, Fristen, 03:30, die volle Minute der Vorlage
# --------------------------------------------------------------------------------------------------------------
def _naechste_nacht(nach: float) -> float:
    """Naechstes 03:30 Ortszeit nach `nach` (Ausloeser time at 03:30:00)."""
    tag = datetime.fromtimestamp(nach, timezone.utc).astimezone(ZONE).date()
    for i in range(3):
        d = tag + timedelta(days=i)
        k = datetime(d.year, d.month, d.day, NACHTS_UM[0], NACHTS_UM[1], tzinfo=ZONE).timestamp()
        if k > nach:
            return k
    raise AssertionError("03:30 nicht gefunden")


def _termine(z: Zustand, q: Quellen) -> List[Tuple[float, int, str, int]]:
    """(Zeit, Rang, Art, Lauf-Nr): faellige Dinge in der Reihenfolge, in der HA sie abarbeitet. Fallen die volle Minute der Vorlage und
    03:30 auf dieselbe Zeit, rechnet zuerst die Vorlage ("minute" vor "nacht"); in HA entscheidet dann der Zufall der Versaetze."""
    t: List[Tuple[float, int, str, int]] = []
    for L in z.laeufe:
        if L.bis is not None and L.warten in ("delay", "vorlage", "verbunden", "antwort"):
            t.append((L.bis, 1, L.warten, L.nr))
    if z.bereit and z.naechste_nacht is not None and NACHTS not in z.aus:
        t.append((z.naechste_nacht + UHR_VERSATZ, 0, "nacht", 0))
    if z.bereit and z.ohne_signal_scharf and not z.ohne_signal_wert and OHNE_SIGNAL not in z.aus:
        k = _ohne_signal_kippt(z, q)
        if k is not None:
            t.append((k, 0, "minute", 0))
    return sorted(t)


def _termin(w: _Arbeit, art: str, nr: int) -> None:
    if art == "nacht":
        w.z = replace(w.z, naechste_nacht=_naechste_nacht(w.jetzt))
        _ausloesen(w, NACHTS, Ausloeser("nacht", w.jetzt))
    elif art == "minute":
        w.z = replace(w.z, ohne_signal_bis=w.jetzt)
        _vorlage_ohne_signal(w)
    else:
        L = next((x for x in w.z.laeufe if x.nr == nr), None)
        if L is None:
            return
        if art == "delay":
            _weiter(w, L)
        elif art == "vorlage":
            _weiter(w, L, _zeitablauf=True) if L.aut == BEGINNT_ZUENDUNG else _weiter(w, L)
        elif art == "verbunden":
            _weiter(w, L, verbunden=False)
        elif art == "antwort":
            _weiter(w, L, _antwort=None)
    _abarbeiten(w)


def _termine_abarbeiten(w: _Arbeit, bis: float) -> None:
    """Termine bis `bis` der Reihe nach, jeder mit seiner Zeit (eine Spur spaeter, wie in HA)."""
    while True:
        anstehend = [x for x in _termine(w.z, w.q) if x[0] <= bis]
        if not anstehend:
            return
        zeit, _, art, nr = anstehend[0]
        w.jetzt = max(w.jetzt, zeit + SPAET)
        _termin(w, art, nr)


# --------------------------------------------------------------------------------------------------------------
# Schritt
# --------------------------------------------------------------------------------------------------------------
def _stopp(w: _Arbeit) -> None:
    w.z = replace(w.z, laeufe=(), bereit=False, ohne_signal_wert=None, ohne_signal_scharf=False, naechste_nacht=None)


def _ohne_signal_anhaengen(w: _Arbeit) -> None:
    """Der Vorlagen-Ausloeser haengt sich an: einmal rechnen, scharf nur, wenn falsch."""
    if OHNE_SIGNAL in w.z.aus:
        w.z = replace(w.z, ohne_signal_wert=None, ohne_signal_scharf=False)
        return
    wert = _ohne_signal_wert(w.z, w.q, w.jetzt)
    w.z = replace(w.z, ohne_signal_wert=wert, ohne_signal_scharf=(wert is False))


def _schalten(w: _Arbeit, aut: str, an: bool) -> None:
    """automation.turn_on/turn_off: aus beendet die Laeufe (stop_actions wie in HA), an haengt die Ausloeser wieder an."""
    if aut not in MODUS:
        return
    if not an:
        if aut not in w.z.aus:
            w.z = replace(w.z, aus=w.z.aus + (aut,), laeufe=tuple(L for L in w.z.laeufe if L.aut != aut))
        if aut == OHNE_SIGNAL:
            w.z = replace(w.z, ohne_signal_wert=None, ohne_signal_scharf=False)
        return
    if aut in w.z.aus:
        w.z = replace(w.z, aus=tuple(x for x in w.z.aus if x != aut))
        if aut == OHNE_SIGNAL and w.z.bereit:
            _ohne_signal_anhaengen(w)
        if aut == NACHTS and w.z.bereit:
            w.z = replace(w.z, naechste_nacht=_naechste_nacht(w.jetzt))


def _start(w: _Arbeit) -> None:
    """HA ist gestartet: die Vorlage rechnet einmal (scharf, wenn falsch), die Nacht wird gestellt, die zwei Start-Ausloeser."""
    w.z = replace(w.z, laeufe=(), bereit=True, naechste_nacht=_naechste_nacht(w.jetzt))
    _ohne_signal_anhaengen(w)
    _ausloesen(w, BEGINNT_ZUENDUNG, Ausloeser("start", w.jetzt))
    _ausloesen(w, ENDET_ZUENDUNG, Ausloeser("neustart", w.jetzt))


def _anhaengen(w: _Arbeit) -> None:
    """FOXhome kommt dazu, waehrend HA laeuft (Neuladen der Integration): die Ausloeser haengen wie in HA, aber die Start-Ausloeser
    feuern nicht (HA ist nicht neu gestartet; laufende Laeufe von HA kennt der Kern nicht)."""
    w.z = replace(w.z, laeufe=(), bereit=True, naechste_nacht=_naechste_nacht(w.jetzt))
    _ohne_signal_anhaengen(w)


def schritt(z: Zustand, q: Quellen, e: Ereignis) -> Ergebnis:
    """Ein Ereignis verarbeiten. `q` ist der Stand nach dem Ereignis (bei "wechsel" also mit dem neuen Wert)."""
    w = _Arbeit(z, q)
    if e.art == "stopp":
        _stopp(w)
        return Ergebnis(w.z, (), ())
    if z.bereit:
        _termine_abarbeiten(w, q.jetzt)
    w.jetzt = q.jetzt if e.art != "zeit" else max(w.jetzt, q.jetzt)
    if e.art == "start":
        _start(w)
    elif e.art == "anhaengen":
        _anhaengen(w)
    elif not w.z.bereit:
        return Ergebnis(w.z, tuple(w.aufrufe), tuple(w.spur))
    elif e.art == "wechsel":
        _wechsel(w, e)
    elif e.art == "ereignis":
        _ereignis(w, e.quelle, dict(e.daten), e.gefeuert if e.gefeuert is not None else q.jetzt)
    elif e.art == "schalten":
        _schalten(w, e.quelle, bool(e.daten.get("an")))
    elif e.art == "antwort":
        L = next((x for x in w.z.laeufe if x.warten == "antwort" and x.frage == e.frage), None)
        if L is not None:
            _weiter(w, L, _antwort=dict(e.daten))
    _abarbeiten(w)
    if w.z.bereit:
        _termine_abarbeiten(w, w.jetzt)
    return Ergebnis(w.z, tuple(w.aufrufe), tuple(w.spur))


def naechster_termin(z: Zustand, q: Quellen) -> Optional[float]:
    t = _termine(z, q)
    return t[0][0] if t else None
