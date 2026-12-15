"""FOXcar Anzeige und Meldungen: schritt(zustand, quellen, ereignis) -> ergebnis. Eine reine Rechnung ohne Home Assistant.

Baustein 2 des Umzugs der Auto-Logik nach FOXhome (Plan docs/baustein2_anzeige_meldungen_plan_2026-11-30.md, angenommen am
30.11.2026). Nachgebildet ist, was heute 5 Automationen und 2 Vorlagen in HA tun. Vorlage ist die
Uebergabe des Wallbox-Chats (uebergabe_foxcar_2026-11-25/, Stand 29.11.2026 23:10, Abschnitte "Anzeige und Meldungen" und
"Auto-Waechter"); dort stehen die Regeln im Wortlaut, hier bei jeder Regel ihr Datum:

  Lade-Timer aufs iPhone             queued, max 10   Live-Karte beim Laden, am Ziel eine Meldung (06.11., 14.11., 23.11., 25.11., 28.11.)
  Reicht noch bis zur Reserve        single           alle 10 min und beim Start: Tage bis zur Reserve, Verbrauch je Tag,
                                                      "seit letzter Ladung" aus dem Fahrtenbuch (04.11., 05.11., 21.11., 23.11., 25.11.)
  12-V-Batterie schwach / fast leer  single           70 min unter 12,2 / 11,9 V (10.11.)
  Auto-Waechter                      queued, max 10   Einschalten, Fahren, Ausschalten; aus, wenn das Auto heimkommt (29.11.);
                                                      Einschalten erst nach 60 s, kuerzeres An und Aus als eine Meldung (30.11.)
  Vorlagen Restladezeit und "Ladeziel erreicht um"    (25.11.)

Bauform wie kern/ladestand.py: gleiche Eingaben, gleiches Ergebnis. Ein Ereignis ist ein Zustandswechsel einer Quelle
("wechsel", auch ein Wechsel nur der Attribute: die Vorlagen rechnen dann neu wie in HA), die volle Minute ("minute": die
Vorlage "erreicht um" rechnet mit now(), die Reserve laeuft zu jeder zehnten Minute), eine faellige Zeit ("zeit": Wartezeiten
und "fuer x min"), der Start von HA ("start"), sein Stopp ("stopp", nur beim Nachrechnen: was lief, endet) und ein Helfer, den
jemand anders schreibt ("helfer"). Die Integration ruft `schritt` bei jedem Ereignis und weckt sich zu `naechster_termin`.

Was die Automationen in Helfern halten (Merker des Lade-Timers, "seit Ladung", Merker des Waechters, Tage und Verbrauch),
steht im `Zustand`, dazu die Werte der beiden Vorlagen und die laufenden Ablaeufe (Warteschlange und Wartezeit des
Lade-Timers, die 70-min-Uhren der 12-V-Meldungen). Heraus kommen die Dienstaufrufe, die HA heute macht, als Daten
(`Aufruf`): Meldungen ans Handy, Helfer schreiben, den Waechter ausschalten. Im Schatten fuehrt FOXhome keinen davon aus.

Nicht geraetespezifisch (Regel 18.09.): Der Kern kennt keine Entitaeten, nur Rollen ("box", "soc", "handy" ...). Welche
Entitaet welche Rolle spielt, sagt die Integration.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from .ladestand import Wert, zahl
from .zeit import ZONE, ortszeit

URL_FOXCAR = "/foxhome-dashboard/foxcar"
BOX_LAEDT = "Laedt"
BOX_PAUSIERT = "Fahrzeug pausiert"
ENDE_STATUS = ("Pausiert", "Beendet", "Frei", "Not-Aus", "Stoerung", "Fahrzeug pausiert")  # Ausloeser "ende"
ENDE_SOFORT = ("Pausiert", "Beendet", "Frei", "Not-Aus", "Stoerung")
AM_ZIEL_STATUS = ("Pausiert", "Fahrzeug pausiert", "Beendet")
LT_MAX = 10  # Lade-Timer: mode queued, max 10
LT_KARTE_MAX_S = 27900  # 7 h 45 min: dann eine neue Karte, iOS beendet jede nach 8 h
LT_SCHONFRIST_S = 60
LT_ICON = "mdi:ev-plug-type2"
LT_FARBE = "#A855F7"
V_SCHWELLEN = {"v122": 12.2, "v119": 11.9}  # 12-V-Meldungen: unter dieser Spannung ...
V_DAUER_S = 4200  # ... 70 min lang
V_MINDESTENS = 5.0  # 0 V (Tracker ohne Strom) zaehlt nicht: Bedingung "ueber 5"
W_MAX = 10  # Auto-Waechter: mode queued, max 10
W_WARTEN_S = 60  # 30.11.2026 (zusammengefasst): der Lauf "an" wartet hoechstens 60 s auf das Ausschalten
NICHT_DA = ("unavailable", "unknown")
K_STANDARD = 1.165  # Punkte je kWh in den Vorlagen, wenn der Helfer nichts hat
# Die Reserve-Vorlage ruft now() fuer start14 und dann noch einmal fuer tage14 auf; der zweite Aufruf kommt spaeter (echtes HA
# 2026.10.4 am 03.12.2026: 4 bis 255 Mikrosekunden in 2000 Laeufen, nie gleich). Bei vollem Fenster ist tage14 damit etwas
# groesser als 14, und ein genauer Gleichstand wie 125,3 kWh / 14 = 8,95 rundet ab (26.11. 8,5, 02.12. 9,4, 03.12. 8,9)
ZWEITES_NOW_S = 1e-5


# --------------------------------------------------------------------------------------------------------------
# Werte und Filter wie in HA (Jinja)
# --------------------------------------------------------------------------------------------------------------
def _text(w: Optional[Wert]) -> str:
    """`states('...')`: fehlt die Entitaet, ist es 'unknown'."""
    return "unknown" if w is None else w.zustand


def _f(w: Optional[Wert], ersatz):
    """`states('...') | float(ersatz)`."""
    z = None if w is None else w.zahl
    return ersatz if z is None else z


def _jint(text: Any, ersatz: int) -> int:
    """Jinjas Filter `int(ersatz)`: erst als ganze Zahl, sonst ueber float ("42.23" -> 42), sonst der Ersatz."""
    try:
        return int(text, 10) if isinstance(text, str) else int(text)
    except (TypeError, ValueError):
        try:
            return int(float(text))
        except (TypeError, ValueError, OverflowError):
            return ersatz


def _zeitstempel(text: Any, ersatz: float) -> float:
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


def _hhmm(ts: float) -> str:
    """`timestamp_custom('%H:%M')` und `now().strftime('%H:%M')`: Ortszeit."""
    return ortszeit(ts).strftime("%H:%M")


def _ortszeit_iso(ts: float) -> str:
    """`timestamp_local`: Ortszeit mit Versatz, Mikrosekunden nur, wenn es welche gibt (wie isoformat)."""
    return ortszeit(ts).isoformat()


def _json(wert: Any) -> str:
    """`to_json` in HA (orjson): ohne Leerzeichen, Umlaute bleiben."""
    return json.dumps(wert, separators=(",", ":"), ensure_ascii=False)


def _von_json(text: str) -> Dict[str, Any]:
    """Ein Merker als JSON-Objekt; was nicht mit '{' beginnt oder nicht lesbar ist, gilt als leer."""
    if not isinstance(text, str) or not text.startswith("{"):
        return {}
    try:
        d = json.loads(text)
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def _rund(x: Any, stellen: int = 0):
    """HAs Filter `round` (forgiving_round): round(float(x), stellen); bei 0 Stellen eine ganze Zahl, sonst immer float."""
    r = round(float(x), stellen)
    return int(r) if stellen == 0 else r


def _jsum(werte) -> Any:
    """Jinjas Filter `sum` in HA: HA rendert synchron, also `sum(werte, 0)` von Python, seit 3.12 mit Ausgleich (echtes HA
    2026.10.4 am 03.12.2026: 125,3 und 119,7, km [0.1, 0.2, 0.2] gibt 0.5 und gerundet 0). Bis 03.12. rechnete der Kern hier
    von links ohne Ausgleich: den Gleichstand vom 26.11. (8,5 statt 8,6) erklaert nicht die Summe, sondern der zweite Aufruf
    von now() (ZWEITES_NOW_S); am 03.12. 18:40 gab die Summe von links 125,30000000000003 und 9,0, HA 8,9."""
    return sum(werte, 0)


def _ist_zahl(x: Any) -> bool:
    """Jinjas Test `is number`."""
    return isinstance(x, (int, float))


def _helfer_zahl(text: Optional[str]) -> Optional[float]:
    return zahl(text)


# --------------------------------------------------------------------------------------------------------------
# Eingaben, Zustand, Ergebnis
# --------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Fahrt:
    """Ein Eintrag im Fahrtenbuch, wie `calendar.get_events` ihn liefert (Zeiten als ISO mit Versatz)."""

    start: str
    ende: str
    beschreibung: str = ""


@dataclass(frozen=True)
class Namen:
    """Was die Meldungen beim Namen nennen und woran die Karten ihre Kennung haben. Die Integration setzt es; im Kern steht
    kein Auto (Regel 18.09.: nicht geraetespezifisch)."""

    auto: str = "Auto"  # Titel "<auto> lädt", "<auto>: 80 % erreicht"
    modell: str = "Auto"  # Titel der 12-V-Meldungen "<modell>: 12-V-Batterie schwach"
    karte: str = "auto_laden_"  # Kennung je Ladung: <karte><Unix-Sekunden>
    ziel_tag: str = "auto_ladeziel_erreicht"  # tag der Meldung am Ziel
    url: str = URL_FOXCAR  # Ziel beim Tippen auf eine Meldung (data.url); seit 4b, fuenftem Teil setzt die Integration den Link
    # aus dem Haupteintrag (bestand.LINK_FOXCAR), hier bleibt der bisherige als Vorgabe


@dataclass(frozen=True)
class Quellen:
    """Was die Rechnung liest, jeweils mit Wechsel- und Meldezeit. Fehlt eine Entitaet, steht None."""

    jetzt: float
    soc: Optional[Wert] = None  # Ladestand geschaetzt (%, Display-Skala; Baustein 1)
    ziel: Optional[Wert] = None  # Ladeziel (Ziel im Auto, %)
    punkte: Optional[Wert] = None  # Punkte je kWh (Helfer)
    leistung: Optional[Wert] = None  # Leistung der Box (kW)
    ladeart: Optional[Wert] = None  # Ladeart (laedt, heizt, nebenverbrauch, startet, aus)
    box: Optional[Wert] = None  # Status der Box aus FOXwallbox (nur der Zustand)
    vorklima_merker: Optional[Wert] = None  # "Startzeit;Ziel" waehrend einer Vorklimatisierung mit Hausstrom
    versatz: Optional[Wert] = None  # Display minus App (Punkte)
    akku_netto: Optional[Wert] = None  # kWh
    reserve: Optional[Wert] = None  # Reserve in %
    bordspannung: Optional[Wert] = None  # 12 V laut Tracker
    zuendung: Optional[Wert] = None  # Tracker: Zuendung on/off
    bewegung: Optional[Wert] = None  # Tracker: Bewegung on/off
    ort: Optional[Wert] = None  # Tracker: home / not_home / Zone
    tempo: Optional[Wert] = None  # Tracker: km/h
    km_stand: Optional[Wert] = None  # Tracker: km
    waechter: Optional[Wert] = None  # Schalter Auto-Waechter on/off
    fahrten: Tuple[Fahrt, ...] = ()  # das Fahrtenbuch (alle bekannten Eintraege; die Reserve waehlt ihr Fenster selbst)
    namen: Namen = Namen()


QUELLEN_DER_VORLAGEN = ("soc", "ziel", "punkte", "leistung")


@dataclass(frozen=True)
class Termin:
    zeit: float
    nr: int
    art: str  # lt_start, lt_ende_lang, lt_weiter, v122, v119, w_weiter
    marke: float = 0.0  # Wechselzeit beim Ausloesen: wechselt die Quelle davor wieder, verfaellt der Termin


@dataclass(frozen=True)
class Ausloesung:
    """Ein Ausloeser des Lade-Timers, der wartet oder laeuft."""

    art: str  # start, ende, ende_lang, takt, neustart
    zeit: float


@dataclass(frozen=True)
class LaufLT:
    """Der laufende Lauf des Lade-Timers, der in einer Wartezeit steht."""

    ausloesung: Ausloesung
    phase: str  # "warten" (2 min nach dem Start, 2 s beim Takt) oder "schonfrist" (vor dem Abraeumen einer jungen Karte)
    bis: float
    alt: str = ""  # bei der Schonfrist: was vor der Wartezeit galt
    status: str = ""
    soc: float = -1.0
    ziel: int = 0


@dataclass(frozen=True)
class AusloesungW:
    """Ein Ausloeser des Auto-Waechters, der hinter einem laufenden Lauf wartet (mode queued)."""

    art: str  # an, aus, faehrt, zuhause, schalter_an, schalter_aus
    zeit: float
    alt: Optional[Wert] = None  # trigger.from_state
    an_seit: float = 0.0  # trigger.to_state.last_changed


@dataclass(frozen=True)
class LaufW:
    """Der Lauf "an" des Auto-Waechters, der auf das Ausschalten wartet (wait_for_trigger, hoechstens 60 s). Seine Variablen
    stehen ab dem Start des Laufs fest: Uhrzeit und km-Stand."""

    ausloesung: AusloesungW
    zeit: str  # now().strftime('%H:%M') beim Start
    km: Optional[float]  # km-Stand beim Start
    bis: float


@dataclass(frozen=True)
class Zustand:
    # Die beiden Vorlagen (this.state; None = noch nie gerechnet)
    restladezeit: Optional[str] = None
    erreicht_um: Optional[str] = None
    erreicht_mit_zeit: bool = False  # die letzte Rechnung brauchte now(): dann rechnet HA jede Minute neu
    # Was heute in den Helfern steht
    merker: str = ""  # Lade-Timer: "Kennung;Fertig;Prozent;Ziel"
    reicht_tage: Optional[float] = None
    pro_tag: Optional[float] = None
    seit_ladung: str = ""  # JSON {ab, s, km, kwh, n}
    waechter_merker: str = ""  # JSON {t, km, f, g}
    # Laufende Ablaeufe
    termine: Tuple[Termin, ...] = ()
    nr: int = 0
    lt_lauf: Optional[LaufLT] = None
    lt_schlange: Tuple[Ausloesung, ...] = ()
    v_scharf: Tuple[str, ...] = ()  # 12-V-Ausloeser, die scharf sind (der Wert lag zuletzt nicht darunter)
    w_lauf: Optional[LaufW] = None
    w_schlange: Tuple[AusloesungW, ...] = ()
    bereit: bool = True  # HA laeuft (zwischen Stopp und Start hoeren die Automationen nicht)


@dataclass(frozen=True)
class Ereignis:
    art: str  # wechsel, minute, zeit, start, neu_geladen, stopp, helfer
    quelle: str = ""  # bei "wechsel": das Feld in Quellen; bei "helfer": der Helfer im Zustand
    alt: Optional[Wert] = None  # trigger.from_state
    neu: Optional[Wert] = None  # trigger.to_state
    still: bool = False  # Wechsel waehrend des Starts: nur die Vorlagen rechnen (Automationen hoeren noch nicht)
    wert: str = ""  # bei "helfer": der neue Wert
    vorlagen_um: Optional[float] = None  # bei "start": wann HA die beiden Vorlagen zuletzt rechnete (Teil 4); None: jetzt


@dataclass(frozen=True)
class Aufruf:
    """Ein Dienstaufruf, wie HA ihn macht. `ziel` ist eine Rolle: handy, merker, reicht_tage, pro_tag, seit_ladung,
    waechter_merker (Helfer schreiben) oder waechter (ausschalten). `daten` ist JSON in der Reihenfolge von HA."""

    zeit: float
    quelle: str  # ladetimer, reserve, v122, v119, waechter
    art: str  # melden, setzen, ausschalten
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


# --------------------------------------------------------------------------------------------------------------
# Die beiden Vorlagen (25.11.2026: Ladeziel = Ziel im Auto)
# --------------------------------------------------------------------------------------------------------------
def _vorlage_eingaben(q: Quellen) -> Tuple[float, Optional[float], float, float]:
    ziel = _f(q.ziel, 0.0)
    soc = _f(q.soc, None)
    k = _f(q.punkte, K_STANDARD)
    kw = _f(q.leistung, 0.0)
    return ziel, soc, k, kw


class _Vorlagenfehler(Exception):
    """Die Vorlage wirft in HA (Division durch 0): der Sensor steht dann auf unavailable."""


def restladezeit(q: Quellen) -> Optional[int]:
    """Minuten bis zum Ladeziel bei der jetzigen Leistung; None, wenn nicht geladen wird oder das Ziel erreicht ist."""
    ziel, soc, k, kw = _vorlage_eingaben(q)
    if soc is not None and kw >= 1 and soc < ziel:
        if k == 0:
            raise _Vorlagenfehler()
        return _rund((ziel - soc) / k / kw * 60)
    return None


def erreicht_um(q: Quellen) -> Optional[str]:
    """Uhrzeit, zu der das Ladeziel bei der jetzigen Leistung erreicht ist, als Zustand eines Zeitsensors (UTC, Sekunden);
    None wie oben. Rechnet mit now(): HA rechnet die Vorlage dann jede volle Minute neu."""
    ziel, soc, k, kw = _vorlage_eingaben(q)
    if soc is not None and kw >= 1 and soc < ziel:
        if k == 0:
            raise _Vorlagenfehler()
        t = q.jetzt + (ziel - soc) / k / kw * 3600
        return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds")
    return None


def _vorlagen(w: "_Arbeit") -> None:
    try:
        r = restladezeit(w.q)
        rt = "unknown" if r is None else str(r)
    except _Vorlagenfehler:
        rt = "unavailable"
    try:
        e = erreicht_um(w.q)
        et, mit_zeit = ("unknown" if e is None else e), e is not None
    except _Vorlagenfehler:
        et, mit_zeit = "unavailable", True
    w.z = replace(w.z, restladezeit=rt, erreicht_um=et, erreicht_mit_zeit=mit_zeit)


# --------------------------------------------------------------------------------------------------------------
# Arbeitsstand eines Schritts
# --------------------------------------------------------------------------------------------------------------
class _Arbeit:
    def __init__(self, z: Zustand, q: Quellen):
        self.z = z
        self.q = q
        self.aufrufe: List[Aufruf] = []
        self.spur: List[str] = []

    def termin(self, zeit: float, art: str, marke: float = 0.0) -> None:
        self.z = replace(self.z, termine=self.z.termine + (Termin(zeit, self.z.nr, art, marke),), nr=self.z.nr + 1)

    def ohne_termine(self, *arten: str) -> None:
        self.z = replace(self.z, termine=tuple(t for t in self.z.termine if t.art not in arten))

    def ruf(self, quelle: str, art: str, ziel: str, daten: Dict[str, Any]) -> None:
        self.aufrufe.append(Aufruf(self.q.jetzt, quelle, art, ziel, _json(daten)))

    def melde(self, quelle: str, daten: Dict[str, Any]) -> None:
        self.ruf(quelle, "melden", "handy", daten)

    def setze(self, quelle: str, ziel: str, wert: Any) -> None:
        """input_text/input_number.set_value: der Helfer haelt den Wert danach (Zustand), der Aufruf geht ins Ergebnis."""
        self.ruf(quelle, "setzen", ziel, {"value": wert})
        if ziel in ("merker", "seit_ladung", "waechter_merker"):
            self.z = replace(self.z, **{ziel: str(wert)})
        else:
            self.z = replace(self.z, **{ziel: float(wert)})

    def notiere(self, text: str) -> None:
        self.spur.append(f"{ortszeit(self.q.jetzt).strftime('%d.%m. %H:%M:%S')} {text}")


# --------------------------------------------------------------------------------------------------------------
# Lade-Timer aufs iPhone
# --------------------------------------------------------------------------------------------------------------
def ladetimer_werte(z: Zustand, q: Quellen) -> Dict[str, Any]:
    """Die Variablen eines Laufs, gerechnet zu q.jetzt (nach der Wartezeit des Laufs)."""
    t = q.jetzt
    jetzt = int(t)
    status = _text(q.box)
    # HA laeuft ein paar ms nach der 10-min-Marke (Ausloeser ende_lang); ohne die Zugabe gaebe der Termin genau dort 599
    status_seit = int(t - q.box.geaendert + 1e-6) if q.box is not None else 0
    laedt = status == BOX_LAEDT
    soc = float(_f(q.soc, -1.0))
    soc_ganz = int(math.floor(soc))
    ziel = _rund(_f(q.ziel, 0.0))
    eta = int(_zeitstempel(z.erreicht_um, 0))
    eta_ok = eta > jetzt + 30
    teile = z.merker.split(";")
    karte = q.namen.karte
    alt = teile[0] if re.match(rf"^{re.escape(karte)}[0-9]{{9,11}}$", teile[0]) else ""
    alt_zeit = _jint(alt[len(karte):], 0)
    alter = jetzt - alt_zeit
    g_eta = _jint(teile[1], 0) if len(teile) > 1 else 0
    g_soc = _jint(teile[2], -1) if len(teile) > 2 else -1
    g_ziel = _jint(teile[3], -1) if len(teile) > 3 else -1
    alt_gilt = alt != "" and alt_zeit <= jetzt and alter < LT_KARTE_MAX_S
    eff_eta = eta if eta_ok else (g_eta if g_eta > jetzt + 30 else 0)
    krit = f"{soc_ganz} % → {ziel} %" if soc >= 0 else f"bis {ziel} %"
    if eff_eta > 0:
        zeile = f"fertig um {_hhmm(eff_eta)}"
    else:
        zeile = "über dem Ladeziel" if soc >= 0 and soc >= ziel else "Restzeit folgt"
    ende = alt != "" and not laedt and (status in ENDE_SOFORT or (status == BOX_PAUSIERT and soc >= 0 and soc >= ziel - 1)
                                        or status_seit >= 600)
    # 23.11.2026: Start erst, wenn das Auto selbst meldet, dass es laedt ("wir dürfen bei so einer geringen last nicht
    # anzeigen das es lädt"); die Ladeart steht mindestens 25 s auf "laedt" (der Ausloeser wartet 30 s).
    echt = q.ladeart is not None and q.ladeart.zustand == "laedt" and (t - q.ladeart.geaendert) >= 25
    # 23.11.2026: keine Karte, solange die Vorklimatisierung mit Hausstrom die Box freigegeben hat (Merker beginnt mit Ziffer)
    start = laedt and echt and not alt_gilt and re.match(r"^[0-9]", _text(q.vorklima_merker)) is None
    aktualisieren = laedt and alt_gilt and alter >= 60 and (
        soc_ganz != g_soc or ziel != g_ziel or (eta_ok and (g_eta == 0 or abs(eta - g_eta) >= 180)))
    return {"jetzt": jetzt, "status": status, "status_seit": status_seit, "laedt": laedt, "soc": soc, "soc_ganz": soc_ganz,
            "ziel": ziel, "eta": eta, "eta_ok": eta_ok, "alt": alt, "alt_zeit": alt_zeit, "alter": alter, "g_eta": g_eta,
            "g_soc": g_soc, "g_ziel": g_ziel, "alt_gilt": alt_gilt, "eff_eta": eff_eta, "krit": krit, "zeile": zeile,
            "ende": ende, "echt": echt, "start": start, "aktualisieren": aktualisieren, "neu": f"{karte}{jetzt}"}


def _karte(tag: str, v: Dict[str, Any], leise: bool, namen: Namen) -> Dict[str, Any]:
    """Die Live-Karte (06.11.2026): Titel "{Name} lädt", oben rechts "64 % → 70 %", die Uhr bis "erreicht um" (zaehlt auf dem
    iPhone selbst), Text "fertig um HH:MM" fuer die Watch; kein Balken, sonst zeigt die Watch die Uhr nicht."""
    d: Dict[str, Any] = {"tag": tag, "live_update": True}
    if v["eff_eta"] > 0:
        d["chronometer"] = True
        d["when"] = v["eff_eta"]
    d.update({"critical_text": v["krit"], "notification_icon": LT_ICON, "notification_icon_color": LT_FARBE,
              "progress_bar_color": LT_FARBE, "url": namen.url})
    if leise:
        d["silent"] = True
    return {"title": f"{namen.auto} lädt", "message": v["zeile"], "data": d}


def _lt_ausloesen(w: _Arbeit, art: str) -> None:
    """Ein Ausloeser: laeuft nichts, beginnt der Lauf; sonst wartet er (queued, hoechstens 10 Laeufe zusammen)."""
    z = w.z
    belegt = (1 if z.lt_lauf is not None else 0) + len(z.lt_schlange)
    if belegt >= LT_MAX:
        w.notiere(f"Lade-Timer: {art} verworfen, schon {LT_MAX} Laeufe")
        return
    a = Ausloesung(art, w.q.jetzt)
    if z.lt_lauf is not None:
        w.z = replace(z, lt_schlange=z.lt_schlange + (a,))
        return
    _lt_beginnen(w, a)


def _lt_beginnen(w: _Arbeit, a: Ausloesung) -> None:
    if a.art == "neustart":  # 2 min warten, bis FOXcore die Box wieder liest
        _lt_warten(w, LaufLT(a, "warten", w.q.jetzt + 120))
        return
    if a.art == "takt":  # 28.11.2026: 2 s warten, bis die Schaetzung steht
        _lt_warten(w, LaufLT(a, "warten", w.q.jetzt + 2))
        return
    _lt_entscheiden(w, a)


def _lt_warten(w: _Arbeit, lauf: LaufLT) -> None:
    w.z = replace(w.z, lt_lauf=lauf)
    w.termin(lauf.bis, "lt_weiter")


def _lt_entscheiden(w: _Arbeit, a: Ausloesung) -> None:
    v = ladetimer_werte(w.z, w.q)
    if v["ende"]:
        warte = max(LT_SCHONFRIST_S - v["alter"], 0) if v["alter"] >= 0 else 0
        lauf = LaufLT(a, "schonfrist", w.q.jetzt + warte, v["alt"], v["status"], v["soc"], v["ziel"])
        if warte > 0:
            _lt_warten(w, lauf)
        else:
            _lt_abraeumen(w, lauf)
        return
    if v["start"]:
        if v["alt"] != "":
            w.melde("ladetimer", {"message": "clear_notification", "data": {"tag": v["alt"]}})
        wert = f"{v['neu']};{v['eff_eta']};{v['soc_ganz']};{v['ziel']}"
        if len(wert) > 100:  # der Merker haelt hoechstens 100 Zeichen: HA wirft, ohne Merker keine Karte
            w.notiere("Lade-Timer: Merker zu lang, keine Karte")
            _lt_fertig(w)
            return
        w.setze("ladetimer", "merker", wert)
        w.notiere(f"Lade-Timer: neue Karte {v['neu']} ({v['krit']}, {v['zeile']})")
        w.melde("ladetimer", _karte(v["neu"], v, leise=False, namen=w.q.namen))
    elif v["aktualisieren"]:
        w.melde("ladetimer", _karte(v["alt"], v, leise=True, namen=w.q.namen))
        w.setze("ladetimer", "merker", f"{v['alt']};{v['eff_eta']};{v['soc_ganz']};{v['ziel']}")
        w.notiere(f"Lade-Timer: Update {v['alt']} ({v['krit']}, {v['zeile']})")
    _lt_fertig(w)


def _lt_abraeumen(w: _Arbeit, lauf: LaufLT) -> None:
    """Karte weg, Merker leer; am Ziel zusaetzlich eine Meldung, 23-7 Uhr still (06.11.2026: "Karte weg + Meldung")."""
    w.melde("ladetimer", {"message": "clear_notification", "data": {"tag": lauf.alt}})
    w.setze("ladetimer", "merker", "")
    if lauf.status in AM_ZIEL_STATUS and lauf.soc >= 0 and lauf.soc >= lauf.ziel - 1:
        um = _hhmm(w.q.box.geaendert) if w.q.box is not None else _hhmm(0)
        if lauf.status == "Pausiert":
            rest = ", Laden pausiert. Zum Abstecken in FOXcar „Beenden“ halten."
        elif lauf.status == BOX_PAUSIERT:
            rest = ". Das Auto hat das Laden beendet."
        else:
            rest = ". Die Ladung ist beendet, das Kabel kann ab."
        stunde = ortszeit(w.q.jetzt).hour
        w.melde("ladetimer", {"title": f"{w.q.namen.auto}: {lauf.ziel} % erreicht", "message": f"Ladeziel erreicht um {um}{rest}",
                              "data": {"tag": w.q.namen.ziel_tag, "url": w.q.namen.url,
                                       "push": {"interruption-level": "passive" if stunde >= 23 or stunde < 7 else "active"}}})
        w.notiere(f"Lade-Timer: Karte weg, Ziel {lauf.ziel} % erreicht um {um}")
    else:
        w.notiere(f"Lade-Timer: Karte weg ({lauf.status})")
    _lt_fertig(w)


def _lt_fertig(w: _Arbeit) -> None:
    """Der Lauf ist zu Ende; der naechste aus der Warteschlange beginnt sofort."""
    w.z = replace(w.z, lt_lauf=None)
    w.ohne_termine("lt_weiter")
    if w.z.lt_schlange:
        a, rest = w.z.lt_schlange[0], w.z.lt_schlange[1:]
        w.z = replace(w.z, lt_schlange=rest)
        _lt_beginnen(w, a)


def _lt_weiter(w: _Arbeit) -> None:
    lauf = w.z.lt_lauf
    if lauf is None:
        return
    if lauf.phase == "warten":
        _lt_entscheiden(w, lauf.ausloesung)
    else:
        _lt_abraeumen(w, lauf)


def _lt_wechsel(w: _Arbeit, name: str, alt: Optional[Wert], neu: Optional[Wert]) -> None:
    gewechselt = neu is not None and (alt is None or alt.zustand != neu.zustand)
    if not gewechselt:
        return  # Ausloeser mit to/not_to hoeren nicht auf Attribute
    if name == "ladeart":
        w.ohne_termine("lt_start")
        if neu.zustand == "laedt":
            w.termin(neu.geaendert + 30, "lt_start", marke=neu.geaendert)
    if name == "box":
        w.ohne_termine("lt_ende_lang")
        if neu.zustand != BOX_LAEDT:
            w.termin(neu.geaendert + 600, "lt_ende_lang", marke=neu.geaendert)
        if neu.zustand in ENDE_STATUS:
            _lt_ausloesen(w, "ende")
    if name in ("soc", "ziel"):
        _lt_ausloesen(w, "takt")


# --------------------------------------------------------------------------------------------------------------
# Reicht noch bis zur Reserve (alle 10 min und beim Start)
# --------------------------------------------------------------------------------------------------------------
def _fahrten_im_fenster(q: Quellen) -> List[Fahrt]:
    """calendar.get_events von jetzt - 14 Tagen bis jetzt + 1 min (je ohne Mikrosekunden): was sich damit ueberlappt."""
    jetzt = ortszeit(q.jetzt)
    von = (jetzt - timedelta(days=14)).replace(microsecond=0).timestamp()
    bis = (jetzt + timedelta(minutes=1)).replace(microsecond=0).timestamp()
    aus = []
    for f in q.fahrten:
        b, e = _zeitstempel(f.start, 0.0), _zeitstempel(f.ende, 0.0)
        if b < bis and e > von:
            aus.append(f)
    return sorted(aus, key=lambda f: _zeitstempel(f.start, 0.0))


def _feld(text: str, name: str) -> float:
    """`d | regex_findall(';name=(-?[0-9.]+)') | first | default('-1') | float(-1)`."""
    m = re.findall(f";{name}=(-?[0-9.]+)" if name != "kwh" else ";kwh=([0-9.]+)", text)
    if not m:
        return -1.0
    try:
        return float(m[0])
    except ValueError:
        return -1.0


def reicht_noch(q: Quellen, seit_ladung: str) -> Dict[str, Any]:
    """Das Ergebnis der Vorlage `erg`: Tage bis zur Reserve, Verbrauch je Tag, "seit letzter Ladung".

    04.11.2026 Reserve 20 % (zuerst nur "reicht noch x Tage"); 21.11. eine Ladung setzt "seit letzter Ladung"
    erst zurueck, wenn sie den alten Stand oder das Ziel bis auf 1 Punkt erreicht; 23.11. die
    Reserve rechnet mit der Zahl der App (Ladestand minus Versatz); 25.11. das Ziel ist das Ziel im Auto.
    """
    jetzt = q.jetzt
    soc = float(_f(q.soc, -1.0))
    akku = float(_f(q.akku_netto, 77.0))
    reserve = float(_f(q.reserve, 20.0))
    liste = []
    for ev in _fahrten_im_fenster(q):
        d = ev.beschreibung or ""
        if "fmt=1" not in d:
            continue
        liste.append({"b": _zeitstempel(ev.start, 0.0), "e": _zeitstempel(ev.ende, 0.0), "bs": ev.start,
                      "km": _feld(d, "km"), "kwh": _feld(d, "kwh"), "s0": _feld(d, "s0"), "s1": _feld(d, "s1")})
    F = sorted(liste, key=lambda x: x["b"])
    A = _von_json(seit_ladung)
    a_ab = _zeitstempel(A.get("ab"), 0.0) if (A.get("ab") or "") != "" else 0.0
    a_s = float(_f(Wert(str(A["s"]), 0, 0), -1.0)) if "s" in A else -1.0
    ziel = float(_f(q.ziel, 100.0))
    voll_ab = (min(ziel, a_s) - 1) if a_s >= 0 else -1
    idx, prev, prev_e = 0, -1.0, 0.0
    for i, f in enumerate(F):
        if f["s0"] >= 0 and prev >= 0 and (f["s0"] - prev) >= 1.5 and (a_ab == 0 or prev_e <= a_ab or f["s0"] >= voll_ab):
            idx = i
        if f["s1"] >= 0:
            prev, prev_e = f["s1"], f["e"]
    n_def = "n" in A
    gespeichert_danach = n_def and A["n"] == 0 and a_ab > 0 and a_ab >= prev_e
    geladen_danach = soc >= 0 and prev >= 0 and (soc - prev) >= 1.5 and (a_ab == 0 or gespeichert_danach or soc >= voll_ab)
    seit = [] if geladen_danach else F[idx:]
    km_seit = _jsum(x["km"] for x in seit if x["km"] >= 0)
    kwh_seit = _jsum(x["kwh"] for x in seit if x["kwh"] >= 0)
    if geladen_danach:
        if n_def and A["n"] == 0 and "s" in A and _ist_zahl(A["s"]) and soc <= A["s"] + 0.05 and (A.get("ab") or "") != "":
            ab, s_ab = _zeitstempel(A.get("ab"), 0.0), A["s"]
        else:
            ab, s_ab = jetzt, soc
    else:
        ab = seit[0]["b"] if seit else 0
        s_ab = seit[0]["s0"] if seit else -1
    kwh14 = _jsum(x["kwh"] for x in F if x["kwh"] >= 0)
    if F:
        tag0 = ortszeit(_zeitstempel(F[0]["bs"], 0.0)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    else:
        tag0 = jetzt
    start14 = max(jetzt - 14 * 86400, tag0)
    tage14 = max((jetzt + ZWEITES_NOW_S - start14) / 86400, 1)  # das zweite now() der Vorlage kommt spaeter
    pro_tag = (kwh14 / tage14) if kwh14 > 0 else -1
    versatz = float(_f(q.versatz, 0.0))
    reicht = (max(soc - versatz - reserve, 0) * akku / 100 / pro_tag) if (pro_tag > 0.3 and soc >= 0) else -1
    return {"km": _rund(km_seit), "kwh": _rund(kwh_seit, 1), "n": len(seit),
            "ab": _ortszeit_iso(ab) if ab > 0 else "", "s": _rund(s_ab, 1), "pro_tag": _rund(pro_tag, 1),
            "reicht": min(_rund(reicht, 1), 999)}


def _reserve(w: _Arbeit) -> None:
    erg = reicht_noch(w.q, w.z.seit_ladung)
    # input_number.set_value: ausserhalb von min/max wirft HA, und der Lauf bricht ab (reicht -1..999, Verbrauch -1..200)
    for ziel, wert, unten, oben in (("reicht_tage", erg["reicht"], -1, 999), ("pro_tag", erg["pro_tag"], -1, 200)):
        if not unten <= wert <= oben:
            w.notiere(f"Reserve: {ziel} {wert} ausserhalb von {unten}..{oben}, Lauf bricht ab")
            return
        w.setze("reserve", ziel, wert)
    w.setze("reserve", "seit_ladung", _json({"ab": erg["ab"], "s": erg["s"], "km": erg["km"], "kwh": erg["kwh"], "n": erg["n"]}))


# --------------------------------------------------------------------------------------------------------------
# 12-V-Batterie (10.11.2026): 70 min unter 12,2 V eine Warnung, unter 11,9 V dringend; 0 V zaehlt nicht
# --------------------------------------------------------------------------------------------------------------
def _v_wert(w: Optional[Wert]) -> Optional[float]:
    return None if w is None else w.zahl


def _v_trifft(art: str, wert: Optional[Wert]) -> bool:
    z = _v_wert(wert)
    return z is not None and z < V_SCHWELLEN[art]


def _v_scharf_machen(w: _Arbeit) -> None:
    """Beim Start (numeric_state): scharf ist, was gerade nicht darunter liegt; was schon darunter liegt, wartet."""
    w.z = replace(w.z, v_scharf=tuple(a for a in V_SCHWELLEN if not _v_trifft(a, w.q.bordspannung)))


def _v_wechsel(w: _Arbeit, neu: Optional[Wert]) -> None:
    for art in V_SCHWELLEN:
        if not _v_trifft(art, neu):
            w.ohne_termine(art)
            if art not in w.z.v_scharf:
                w.z = replace(w.z, v_scharf=w.z.v_scharf + (art,))
        elif art in w.z.v_scharf:
            w.z = replace(w.z, v_scharf=tuple(a for a in w.z.v_scharf if a != art))
            w.termin(w.q.jetzt + V_DAUER_S, art)


def _v_melden(w: _Arbeit, art: str) -> None:
    v = _v_wert(w.q.bordspannung)
    if v is None or v <= V_MINDESTENS:
        w.notiere(f"12 V: {art} ist dran, aber {v} V (Tracker ohne Strom?), keine Meldung")
        return
    zahltext = str(_rund(_f(w.q.bordspannung, 0.0), 2))
    if art == "v122":
        w.melde(art, {"title": f"{w.q.namen.modell}: 12-V-Batterie schwach",
                      "message": f"Bordspannung {zahltext} V seit über einer Stunde, die 12-V-Batterie ist etwa halb voll. "
                                 "Zum Nachladen das Auto 15–30 Minuten einschalten."})
    else:
        w.melde(art, {"title": f"{w.q.namen.modell}: 12-V-Batterie fast leer",
                      "message": f"Bordspannung {zahltext} V – das Auto startet womöglich nicht mehr zuverlässig. Bitte bald "
                                 "einschalten und etwa 30 Minuten eingeschaltet lassen, dann lädt es die 12-V-Batterie aus dem "
                                 "großen Akku nach.",
                      "data": {"push": {"interruption-level": "time-sensitive"}}})
    w.notiere(f"12 V: {art} gemeldet ({zahltext} V)")


# --------------------------------------------------------------------------------------------------------------
# Auto-Waechter (seit 29.11.2026)
# --------------------------------------------------------------------------------------------------------------
def _w_an(w: _Arbeit) -> bool:
    return w.q.waechter is not None and w.q.waechter.zustand == "on"


def _jetzt_iso(t: float) -> str:
    """`now().replace(microsecond=0).isoformat()`."""
    return ortszeit(t).replace(microsecond=0).isoformat()


def _waechter(w: _Arbeit, art: str, alt: Optional[Wert]) -> None:
    t = w.q.jetzt
    merker = _von_json(w.z.waechter_merker)
    zeit = _hhmm(t)
    km_jetzt = _v_wert(w.q.km_stand)
    zeitkritisch = {"url": w.q.namen.url, "push": {"interruption-level": "time-sensitive"}}
    if art == "schalter_an":
        w.setze("waechter", "waechter_merker", "")
        w.melde("waechter", {"title": "Auto-Wächter an",
                             "message": "Ich melde dir, wenn das Auto eingeschaltet wird, wenn es fährt und wenn es wieder aus "
                                        "ist. Kommt es nach Hause, schaltet sich der Wächter aus.", "data": {"url": w.q.namen.url}})
    elif art == "schalter_aus":
        w.setze("waechter", "waechter_merker", "")
        vorn = "Das Auto ist wieder zu Hause. " if merker.get("g") == "zuhause" else ""
        w.melde("waechter", {"title": "Auto-Wächter aus",
                             "message": f"{vorn}Es kommen keine Meldungen mehr, wenn das Auto eingeschaltet oder bewegt wird.",
                             "data": {"url": w.q.namen.url}})
    elif art == "faehrt" and _w_an(w):
        f = merker.get("f")
        if f is not None and t - _zeitstempel(f, 0.0) < 600:
            w.notiere("Waechter: faehrt, aber die letzte Fahr-Meldung ist keine 10 min her")
            return
        w.setze("waechter", "waechter_merker", _json({"t": merker.get("t"), "km": merker.get("km"), "f": _jetzt_iso(t)}))
        v = float(_f(w.q.tempo, 0.0))
        tempo = f" ({_rund(v)} km/h)" if v >= 1 else ""
        ab = (" Die Zündung ist aus – wird es abgeschleppt oder verladen?"
              if w.q.zuendung is not None and w.q.zuendung.zustand == "off" else "")
        w.melde("waechter", {"title": "Auto fährt", "message": f"Das Auto fährt seit {zeit}{tempo}.{ab}", "data": zeitkritisch})
    elif art == "aus" and _w_an(w) and "k" in merker:
        # 30.11.2026: nach "Auto kurz eingeschaltet" nur den Merker leeren, ohne Meldung
        w.setze("waechter", "waechter_merker", "")
    elif art == "aus" and _w_an(w):
        mt = merker.get("t")
        t0 = _zeitstempel(mt, 0.0) if mt else (alt.geaendert if alt is not None else t)
        dauer_min = _rund((t - t0) / 60)
        k0 = merker.get("km") if _ist_zahl(merker.get("km")) else None
        if k0 is not None and km_jetzt is not None:
            d = max(km_jetzt - k0, 0)
            km_text = ("%.1f" % d).replace(".", ",") + " km" + (" (ein paar Meter im Schritttempo zählt der Tracker nicht)"
                                                               if d < 0.1 else "")
        else:
            km_text = "unbekannt"
        w.setze("waechter", "waechter_merker", "")
        w.melde("waechter", {"title": "Auto wieder aus",
                             "message": f"Das Auto wurde um {zeit} ausgeschaltet, nach {dauer_min} min. Laut Tracker gefahren: "
                                        f"{km_text}.", "data": zeitkritisch})
    elif art == "zuhause" and _w_an(w):
        w.setze("waechter", "waechter_merker", _json({"g": "zuhause"}))
        w.ruf("waechter", "ausschalten", "waechter", {})
    else:
        return
    w.notiere(f"Waechter: {art}")


def _w_ausloesen(w: _Arbeit, art: str, alt: Optional[Wert], neu: Optional[Wert]) -> None:
    """Ein Ausloeser: laeuft nichts, beginnt der Lauf; sonst wartet er (queued, hoechstens 10 Laeufe zusammen). Laeuft nichts,
    ist auch die Warteschlange leer."""
    z = w.z
    if (1 if z.w_lauf is not None else 0) + len(z.w_schlange) >= W_MAX:
        w.notiere(f"Waechter: {art} verworfen, schon {W_MAX} Laeufe")
        return
    a = AusloesungW(art, w.q.jetzt, alt, neu.geaendert if neu is not None else w.q.jetzt)
    if z.w_lauf is not None:
        w.z = replace(z, w_schlange=z.w_schlange + (a,))
        return
    _w_beginnen(w, a)


def _w_beginnen(w: _Arbeit, a: AusloesungW) -> None:
    """Ein Lauf beginnt (seine Bedingungen gelten ab jetzt). "an" bei eingeschaltetem Waechter wartet auf das Ausschalten,
    hoechstens 60 s (30.11.2026); alles andere laeuft sofort durch."""
    if a.art == "an":
        if _w_an(w):
            lauf = LaufW(a, _hhmm(w.q.jetzt), _v_wert(w.q.km_stand), w.q.jetzt + W_WARTEN_S)
            w.z = replace(w.z, w_lauf=lauf)
            w.termin(lauf.bis, "w_weiter")
            w.notiere("Waechter: an, wartet bis 60 s auf das Ausschalten")
        return
    _waechter(w, a.art, a.alt)


def _w_weiter(w: _Arbeit) -> None:
    """Das Warten des Laufs "an" endet: ausgeschaltet (wait_for_trigger) oder nach 60 s (continue_on_timeout). Ist die Zuendung
    dann aus, kommt eine einzige Meldung "Auto kurz eingeschaltet" mit Sekunden, sonst "Auto eingeschaltet" (30.11.2026)."""
    lauf = w.z.w_lauf
    if lauf is None:
        return
    q, t = w.q, w.q.jetzt
    zeitkritisch = {"url": w.q.namen.url, "push": {"interruption-level": "time-sensitive"}}
    if q.zuendung is not None and q.zuendung.zustand == "off":
        # (z.last_changed - trigger.to_state.last_changed).total_seconds() | round(0) | int, mindestens 1; in Mikrosekunden
        # gerechnet wie HA mit datetime (sonst kippt eine halbe Sekunde)
        us = round(q.zuendung.geaendert * 1e6) - round(lauf.ausloesung.an_seit * 1e6)
        sek = max(_rund(us / 1e6), 1)
        w.setze("waechter", "waechter_merker", _json({"k": _jetzt_iso(t)}))
        w.melde("waechter", {"title": "Auto kurz eingeschaltet", "message": f"Das Auto war um {lauf.zeit} für {sek} s eingeschaltet.",
                             "data": zeitkritisch})
        w.notiere(f"Waechter: an, kurz ({sek} s)")
    else:
        w.setze("waechter", "waechter_merker", _json({"t": _jetzt_iso(lauf.ausloesung.an_seit), "km": lauf.km}))
        w.melde("waechter", {"title": "Auto eingeschaltet", "message": f"Das Auto ist seit {lauf.zeit} eingeschaltet.",
                             "data": zeitkritisch})
        w.notiere("Waechter: an")
    w.z = replace(w.z, w_lauf=None)
    w.ohne_termine("w_weiter")
    while w.z.w_lauf is None and w.z.w_schlange:  # die wartenden Laeufe der Reihe nach, mit dem Stand von jetzt
        a, rest = w.z.w_schlange[0], w.z.w_schlange[1:]
        w.z = replace(w.z, w_schlange=rest)
        _w_beginnen(w, a)


def _w_wechsel(w: _Arbeit, name: str, alt: Optional[Wert], neu: Optional[Wert]) -> None:
    def von_nach(von: str, nach: str) -> bool:
        return alt is not None and neu is not None and alt.zustand == von and neu.zustand == nach

    if name == "zuendung":
        if von_nach("off", "on"):
            _w_ausloesen(w, "an", alt, neu)
        elif von_nach("on", "off"):
            _w_ausloesen(w, "aus", alt, neu)  # wartet hinter einem Lauf "an" ...
            if w.z.w_lauf is not None:
                _w_weiter(w)  # ... dessen wait_for_trigger auf genau diesen Wechsel hoert
    elif name == "bewegung" and von_nach("off", "on"):
        _w_ausloesen(w, "faehrt", alt, neu)
    elif name == "ort" and von_nach("not_home", "home"):
        _w_ausloesen(w, "zuhause", alt, neu)
    elif name == "waechter":
        if von_nach("off", "on"):
            _w_ausloesen(w, "schalter_an", alt, neu)
        elif von_nach("on", "off"):
            _w_ausloesen(w, "schalter_aus", alt, neu)


# --------------------------------------------------------------------------------------------------------------
# Ablauf
# --------------------------------------------------------------------------------------------------------------
def _wechsel(w: _Arbeit, e: Ereignis) -> None:
    name, alt, neu = e.quelle, e.alt, e.neu
    if name in QUELLEN_DER_VORLAGEN:
        _vorlagen(w)  # erst die Vorlagen, dann die Automationen (wie in HA)
    if e.still or not w.z.bereit:
        return
    if name == "bordspannung":
        _v_wechsel(w, neu)
    if name in ("ladeart", "box", "soc", "ziel"):
        _lt_wechsel(w, name, alt, neu)
    if name in ("zuendung", "bewegung", "ort", "waechter"):
        _w_wechsel(w, name, alt, neu)


def _gleiche_marke(geaendert: float, marke: float) -> bool:
    """Derselbe Wechsel: auf 1 ms gleich (der Recorder legt dieselbe Zeit mal mit 7, mal mit 6 Nachkommastellen ab)."""
    return abs(geaendert - marke) < 1e-3


def _termin(w: _Arbeit, t: Termin) -> None:
    q = w.q
    if t.art == "lt_start":
        la = q.ladeart
        if la is not None and la.zustand == "laedt" and _gleiche_marke(la.geaendert, t.marke):
            _lt_ausloesen(w, "start")
    elif t.art == "lt_ende_lang":
        bx = q.box
        if bx is not None and bx.zustand != BOX_LAEDT and _gleiche_marke(bx.geaendert, t.marke):
            _lt_ausloesen(w, "ende_lang")
    elif t.art == "lt_weiter":
        _lt_weiter(w)
    elif t.art in V_SCHWELLEN:
        _v_melden(w, t.art)
    elif t.art == "w_weiter":
        _w_weiter(w)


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
        _termin(w, t)
        w.q = q


def _stopp(w: _Arbeit) -> None:
    """HA haelt an: laufende Ablaeufe und Uhren enden."""
    w.z = replace(w.z, termine=(), lt_lauf=None, lt_schlange=(), v_scharf=(), w_lauf=None, w_schlange=(), bereit=False)


def _vorlagen_beim_start(w: _Arbeit, um: Optional[float]) -> None:
    """Teil 4 (Fund 4): HA rechnet die beiden Vorlagen beim Start neu (EVENT_HOMEASSISTANT_START; ohne Leistung unknown), danach bei jedem
    Wechsel ihrer Quellen und, solange "erreicht um" now() braucht, zur vollen Minute. FOXhome beginnt erst, wenn HA gestartet ist:
    `um` ist die Zeit, zu der HA sie zuletzt mit den Quellen von jetzt rechnete (None: jetzt); lag danach eine volle Minute, gilt die."""
    q = w.q
    t = q.jetzt if um is None else min(um, q.jetzt)
    w.q = replace(q, jetzt=t)
    _vorlagen(w)
    minute = q.jetzt - q.jetzt % 60  # die letzte volle Minute; genau auf ihr hat HAs Takt noch nicht gerechnet (er kommt Millisekunden danach)
    if w.z.erreicht_mit_zeit and t < minute < q.jetzt:
        w.q = replace(q, jetzt=minute)
        _vorlagen(w)
    w.q = q


def _start(w: _Arbeit, e: Ereignis) -> None:
    """HA ist gestartet (Automationen hoeren ab jetzt): die beiden Vorlagen rechnen neu wie in HA beim Start (Teil 4, Fund 4), Lade-Timer
    (wartet 2 min) und Reserve laufen an, die 12-V-Ausloeser werden scharf, wo der Wert gerade nicht darunter liegt.

    "neu_geladen" (Teil 4): FOXhome wurde bei laufendem HA neu geladen (Umschalten der Uebernahme). Fuer HA ist das kein Start: die
    Vorlagen rechnen nicht neu, die Reserve rechnet erst im naechsten 10-Minuten-Takt (wie die Automation, die beim Umschalten weiterlief);
    Lade-Timer und 12-V-Ausloeser wie beim Start."""
    _stopp(w)
    w.z = replace(w.z, bereit=True)
    if e.art == "start":
        _vorlagen_beim_start(w, e.vorlagen_um)
    _v_scharf_machen(w)
    _lt_ausloesen(w, "neustart")
    if e.art == "start":
        _reserve(w)


def _minute(w: _Arbeit) -> None:
    if w.z.erreicht_mit_zeit:
        _vorlagen(w)
    if w.z.bereit and ortszeit(w.q.jetzt).minute % 10 == 0:  # time_pattern minutes: /10
        _reserve(w)


def _helfer(w: _Arbeit, name: str, wert: str) -> None:
    """Ein Helfer, den jemand anders geschrieben hat (von Hand oder, im Schatten, HA): der Kern rechnet damit weiter."""
    if name in ("merker", "seit_ladung", "waechter_merker"):
        w.z = replace(w.z, **{name: wert})
    elif name in ("reicht_tage", "pro_tag"):
        w.z = replace(w.z, **{name: _helfer_zahl(wert)})


def schritt(z: Zustand, q: Quellen, e: Ereignis) -> Ergebnis:
    """Ein Ereignis verarbeiten. `q` ist der Stand nach dem Ereignis (bei "wechsel" also mit dem neuen Wert)."""
    w = _Arbeit(z, q)
    if e.art == "stopp":
        _stopp(w)
        return Ergebnis(w.z, (), ())
    _termine_abarbeiten(w)
    if e.art in ("start", "neu_geladen"):
        _start(w, e)
    elif e.art == "wechsel":
        _wechsel(w, e)
    elif e.art == "minute":
        _minute(w)
    elif e.art == "helfer":
        _helfer(w, e.quelle, e.wert)
    _termine_abarbeiten(w)
    return Ergebnis(w.z, tuple(w.aufrufe), tuple(w.spur))


def naechster_termin(z: Zustand) -> Optional[float]:
    return min((t.zeit for t in z.termine), default=None)


# --------------------------------------------------------------------------------------------------------------
# Vergleich mit HA (Nachrechnen und Schatten)
# --------------------------------------------------------------------------------------------------------------
def _json_objekt(text: str) -> Optional[Dict[str, Any]]:
    try:
        d = json.loads(text)
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def gleich_wie_ha(a: Any, b: Any, karte: str, pfad: str = "") -> bool:
    """Ist der Inhalt eines Aufrufs des Kerns (a) derselbe wie der von HA (b)?

    HA legt einen Helferwert, der wie JSON aussieht, im Aufruf als Objekt ab (die Vorlage wird gelesen), der Kern als Text.
    Kennungen der Karten (<karte><Sekunden>) und "when" duerfen um bis zu 2 s abweichen, ebenso die Zeiten "ab", "t", "f" und
    "k" in den Merkern: HA rechnet einige Millisekunden spaeter und schreibt Zeiten aus now() mit Millisekunden."""
    if isinstance(a, str) and isinstance(b, dict) and a.startswith("{"):
        return gleich_wie_ha(a, json.dumps(b), karte, pfad)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(gleich_wie_ha(a[x], b[x], karte, x) for x in a)
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 2 if pfad == "when" else float(a) == float(b)
    if isinstance(a, str) and isinstance(b, str):
        if a == b:
            return True
        if a.startswith("{") and b.startswith("{"):
            ja, jb = _json_objekt(a), _json_objekt(b)
            if ja is None or jb is None or ja.keys() != jb.keys():
                return False
            for x in ja:
                if x in ("ab", "t", "f", "k") and isinstance(ja[x], str) and isinstance(jb[x], str) and ja[x] and jb[x]:
                    if abs(_zeitstempel(ja[x], -1e12) - _zeitstempel(jb[x], 1e12)) > 2:
                        return False
                elif not gleich_wie_ha(ja[x], jb[x], karte, x):
                    return False
            return True
        muster = re.compile(rf"{re.escape(karte)}(\d{{9,11}})")
        ka, kb = muster.findall(a), muster.findall(b)
        if ka and len(ka) == len(kb) and all(abs(int(x) - int(y)) <= 2 for x, y in zip(ka, kb)):
            ra, rb = muster.sub("K", a), muster.sub("K", b)
            if ra == rb:
                return True
            ta, tb = ra.split(";"), rb.split(";")  # Merker "K;Fertig;Prozent;Ziel": Fertig darf ebenso abweichen
            return (len(ta) == len(tb) == 4 and ta[0] == tb[0] == "K" and ta[2:] == tb[2:]
                    and re.fullmatch(r"-?\d+", ta[1]) is not None and re.fullmatch(r"-?\d+", tb[1]) is not None
                    and abs(int(ta[1]) - int(tb[1])) <= 2)
        return False
    return a == b
