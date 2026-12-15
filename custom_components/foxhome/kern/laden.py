"""FOXcar Laden steuern: schritt(zustand, quellen, ereignis) -> ergebnis. Eine reine Rechnung ohne Home Assistant.

Baustein 3a des Umzugs der Auto-Logik nach FOXhome (Plan docs/baustein3_laden_steuern_plan_2026-11-30.md, angenommen am 30.11.2026).
Nachgebildet ist, was heute 3 Automationen und 7 Vorlagen in HA tun. Vorlage ist die Uebergabe des
Wallbox-Chats (uebergabe_foxcar_2026-11-25/, Stand 30.11.2026 18:52, Abschnitt "Laden steuern"); dort stehen die Regeln
im Wortlaut, hier bei jeder Regel ihr Datum:

  Nachladen auf den Stand nach der letzten Ladung   single           Knopf: gibt die Box frei, das Auto laedt bis zu seinem Ziel
                                                                     (05.11., seit 25.11. nur noch Freigabe)
  Vorklimatisierung mit Hausstrom                   queued, max 10   Box im Fenster vor der Abfahrt frei, 6,2 kW nur ohne Ladewunsch,
                                                                     am Ende pausieren, Eingriff von Hand uebernimmt (23.11., 24.11., 25.11.)
  Ladeplan (Frage beim Anstecken)                   queued, max 10   Frage Sofort / Zur Abfahrt / Gar nicht, die Box nach der Antwort,
                                                                     zur Startzeit, nach einem Aussetzer der Box (24.11., 25.11.);
                                                                     gefragt beim ersten "Bereit" nach "Frei", auch mit einem
                                                                     Wort dazwischen (08.12.)
  Vorlagen: Ladeziel, Ladeplan Start, Vorklima Abfahrt, Vorklima Fenster, Vorklima Status, Nachladen Ziel, Nachladen kWh

Nicht nachgebildet, so entschieden: "Laden am Ladeziel pausieren" (seit 25.11. aus; das Auto beendet das Laden immer
selbst, FOXhome pausiert nicht) und der Block "Anker auf den gekappten Ladestand" der Vorklimatisierung: den haelt seit Weg 1 (1ff76af)
die Ladestand-Schaetzung selbst (kern/ladestand.py).

Ereignisse: der Wechsel einer Quelle ("wechsel", mit `hand`, wenn ein Mensch ihn ausgeloest hat: context.user_id), eine neue Wahl des
Lademodus von aussen ("wahl": FOXcar am Handy oder an der Wand), ein Knopf im Push ("aktion"), die volle Minute ("minute": Vorlagen mit
now() und der Takt), eine faellige Zeit ("zeit"), Start und Stopp von HA, ein Helfer, den HA geschrieben hat ("helfer": im Schatten
schreibt HA, der Kern folgt ohne Ausloeser). Heraus kommen die Dienstaufrufe, die HA heute macht, als Daten (`Aufruf`). Die Box selbst
(Schalter, Sollwert) gehoert FOXwallbox: ihre Wechsel kommen als Ereignisse zurueck, wie in HA.

Reihenfolge wie in HA: erst die Vorlagen, dann die Automationen in ihrer Reihenfolge in automations.yaml (Nachladen, Vorklimatisierung,
Ladeplan); was ein Lauf an einem Helfer aendert, loest danach aus (queued).

Nicht geraetespezifisch (Regel 18.09.): Der Kern kennt Rollen ("status", "schalter", "soc" ...), keine Entitaeten.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from .ladestand import Wert, zahl
from .zeit import ZONE, ortszeit

URL_FOXCAR = "/foxhome-dashboard/foxcar"
NICHT_DA = ("unavailable", "unknown")
AUSSETZER = ("Nicht verfuegbar", "Unbekannt", "unavailable", "unknown")  # Ladeplan: angesteckt nach einem Aussetzer der Box
STATUS_VOLL = "Fahrzeug pausiert"
LP_MAX = VK_MAX = 10  # beide queued, max 10
VK_NEUSTART_S = 120  # Vorklimatisierung: nach dem Start von HA 2 min warten
VK_AUF_S = 30  # Fenster 30 s offen
VK_VOLL_S = 120  # "Fahrzeug pausiert" 2 min
VK_KLIMA_W = 6210  # 3 x 9 A zum Klimatisieren ohne Ladewunsch (24.11., seit 25.11. nur ohne Ladewunsch)
RASTER_BODEN_W = 1380
WOCHENTAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


# --------------------------------------------------------------------------------------------------------------
# Werte wie in HA (Jinja)
# --------------------------------------------------------------------------------------------------------------
def _text(w: Optional[Wert]) -> str:
    """`states('...')`: fehlt die Entitaet, ist es 'unknown'."""
    return "unknown" if w is None else w.zustand


def _f(text: Any, ersatz):
    """Der Filter `float(ersatz)`."""
    z = zahl(text)
    return ersatz if z is None else z


def _fw(w: Optional[Wert], ersatz):
    return _f(None if w is None else w.zustand, ersatz)


def _rund(x: Any, stellen: int = 0):
    """HAs Filter `round` (forgiving_round): round(float(x), stellen); bei 0 Stellen eine ganze Zahl, sonst immer float."""
    r = round(float(x), stellen)
    return int(r) if stellen == 0 else r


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
    """`timestamp_custom('%H:%M')`: Ortszeit."""
    return ortszeit(ts).strftime("%H:%M")


def _utc_iso(ts: Optional[float]) -> str:
    """Zustand eines Zeitsensors (device_class timestamp): UTC auf die Sekunde; ohne Wert 'unknown'."""
    if ts is None:
        return "unknown"
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")


def _json(wert: Any) -> str:
    return json.dumps(wert, separators=(",", ":"), ensure_ascii=False)


def _von_json(text: str) -> Dict[str, Any]:
    if not isinstance(text, str) or not text.startswith("{"):
        return {}
    try:
        d = json.loads(text)
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def _jinja_text(x: Any) -> str:
    """Wie Jinja einen Wert in Text setzt (float mit Punkt, 80.0 bleibt 80.0)."""
    return str(x)


def _heute_um(text: str, jetzt: float) -> Optional[datetime]:
    """`today_at(text)`: heute um HH:MM[:SS] in Ortszeit; None, wenn der Text keine Zeit ist (HA wirft dann)."""
    m = re.match(r"^\s*(\d{1,2}):(\d{2})(?::(\d{2}))?", text or "")
    if not m:
        return None
    h, mi, s = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
    if h > 23 or mi > 59 or s > 59:
        return None
    return ortszeit(jetzt).replace(hour=h, minute=mi, second=s, microsecond=0)


# --------------------------------------------------------------------------------------------------------------
# Eingaben, Zustand, Ergebnis
# --------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Namen:
    """Was die Meldungen beim Namen nennen; die Integration setzt es (im Kern steht kein Auto, Regel 18.09.)."""

    auto: str = "Auto"  # "<auto> angesteckt", "<auto> lädt jetzt ..."
    aktion: str = "AUTO_LADEN"  # Knoepfe im Push: <aktion>_SOFORT, <aktion>_ABFAHRT, <aktion>_NICHT
    tag: str = "auto_ladeplan"  # tag und group der Frage und der Bestaetigungen
    url: str = URL_FOXCAR  # Ziel beim Tippen auf eine Meldung (data.url); seit 4b, fuenftem Teil setzt die Integration den Link
    # aus dem Haupteintrag (bestand.LINK_FOXCAR), hier bleibt der bisherige als Vorgabe


@dataclass(frozen=True)
class Quellen:
    """Was die Rechnung liest, jeweils mit Wechsel- und Meldezeit. Fehlt eine Entitaet, steht None."""

    jetzt: float
    status: Optional[Wert] = None  # Status der Box (FOXwallbox), nur der Zustand
    schalter: Optional[Wert] = None  # Laden an/aus (FOXwallbox); ohne offene Ladung nicht verfuegbar
    leistung: Optional[Wert] = None  # Sollwert der Box in W (FOXwallbox)
    transaktion: Optional[Wert] = None  # offene Ladung der Box (ocpp)
    soc: Optional[Wert] = None  # Ladestand geschaetzt (%, Baustein 1)
    auto_ziel: Optional[Wert] = None  # Ziel im Auto (%)
    rueckfall_ziel: Optional[Wert] = None  # Ziel als letzter Rueckfall (heute FOXevvcs 80 %)
    punkte: Optional[Wert] = None  # Punkte je kWh (Baustein 1)
    akku_netto: Optional[Wert] = None  # kWh
    seit_ladung: Optional[Wert] = None  # JSON {ab, s, km, kwh, n} (Baustein 2)
    vorlauf: Optional[Wert] = None  # Vorlauf der Vorklimatisierung in min
    vk1_an: Optional[Wert] = None  # Abfahrt 1 an/aus
    vk1_zeit: Optional[Wert] = None  # Abfahrt 1 HH:MM:SS
    vk1_tage: Optional[Wert] = None  # Abfahrt 1 Wochentage als Ziffern 1-7, leer = einmal
    vk2_an: Optional[Wert] = None
    vk2_zeit: Optional[Wert] = None
    vk2_tage: Optional[Wert] = None
    knopf: Optional[Wert] = None  # Nachladen-Knopf (Zeitstempel des letzten Drucks)
    namen: Namen = Namen()


QUELLEN_DER_VORLAGEN = {
    "auto_ziel", "rueckfall_ziel", "soc", "punkte", "leistung", "vorlauf", "seit_ladung", "akku_netto", "status",  # status: Zustandswort
    "vk1_an", "vk1_zeit", "vk1_tage", "vk2_an", "vk2_zeit", "vk2_tage",
}


@dataclass(frozen=True)
class Termin:
    zeit: float
    nr: int
    art: str  # lp_start, vk_auf, vk_voll, vk_weiter
    marke: float = 0.0  # Wechselzeit beim Ausloesen: wechselt die Quelle davor wieder, verfaellt der Termin


@dataclass(frozen=True)
class Ausloeser:
    """Ein Ausloeser einer Automation, wie HA ihn dem Lauf mitgibt (trigger.id, from_state, to_state, entity_id)."""

    id: str
    zeit: float
    alt: Optional[Wert] = None
    neu: Optional[Wert] = None
    hand: bool = False  # trigger.to_state.context.user_id ist gesetzt
    quelle: str = ""  # die Rolle hinter trigger.entity_id


@dataclass(frozen=True)
class LaufVK:
    """Der Lauf "neustart" der Vorklimatisierung, der nach dem Start von HA 2 min wartet (delay)."""

    ausloeser: Ausloeser
    bis: float


@dataclass(frozen=True)
class Zustand:
    # Was heute in den Helfern steht
    lademodus: str = "offen"
    lademodus_seit: float = 0.0  # last_changed
    lademodus_hand: bool = False  # zuletzt von einem Menschen gesetzt (context.user_id)
    ladefrage: str = "off"
    vk_merker: str = ""  # "" | "hand" | "<Unix-Sekunden>;<Ziel>"
    leistung_vorher: Optional[float] = None
    # Die sieben Vorlagen (Zustand wie in HA; Zeitsensoren in UTC)
    ladeziel: str = "unknown"
    vk_abfahrt: str = "unknown"
    vk_fenster: str = "off"
    vk_fenster_seit: float = 0.0
    lp_start: str = "unknown"
    vk_status: str = "aus"
    nachladen_ziel: str = "0"
    nachladen_kwh: str = "0"
    takt: bool = False  # zuletzt gerechneter Wert der Vorlage des Takt-Ausloesers
    # Laufende Ablaeufe
    termine: Tuple[Termin, ...] = ()
    nr: int = 0
    vk_lauf: Optional[LaufVK] = None
    vk_schlange: Tuple[Ausloeser, ...] = ()
    bereit: bool = True  # HA laeuft (zwischen Stopp und Start hoeren die Automationen nicht)
    eingesteckt: bool = False  # die Box verliess "Frei", das erste "Bereit" danach steht noch aus (Frage beim Anstecken, 08.12.2026)


@dataclass(frozen=True)
class Ereignis:
    art: str  # wechsel, wahl, aktion, minute, zeit, start, stopp, helfer
    quelle: str = ""  # bei "wechsel": das Feld in Quellen; bei "helfer": der Helfer im Zustand
    alt: Optional[Wert] = None  # trigger.from_state
    neu: Optional[Wert] = None  # trigger.to_state
    hand: bool = False  # ein Mensch hat es ausgeloest (context.user_id)
    still: bool = False  # Wechsel waehrend des Starts: nur die Vorlagen rechnen (Automationen hoeren noch nicht)
    wert: str = ""  # bei "wahl" und "helfer": der neue Wert; bei "aktion": SOFORT, ABFAHRT oder NICHT


@dataclass(frozen=True)
class Aufruf:
    """Ein Dienstaufruf, wie HA ihn macht. `ziel` ist eine Rolle: handy, lademodus, ladefrage, vk_merker, leistung_vorher (Helfer),
    schalter, leistung (die Box ueber FOXwallbox), vk1_an, vk2_an (einmalige Abfahrten aus). `daten` ist JSON."""

    zeit: float
    quelle: str  # nachladen, vorklima, ladeplan
    art: str  # melden, setzen, ein, aus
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
# Die sieben Vorlagen
# --------------------------------------------------------------------------------------------------------------
def ladeziel(q: Quellen, letzter: str) -> str:
    """Das Ziel im Auto (50-100 %), sonst der letzte Wert dieses Sensors (this), sonst der Rueckfall (25.11.2026)."""
    a = _fw(q.auto_ziel, -1.0)
    l = _f(letzter, -1.0)
    f = _fw(q.rueckfall_ziel, -1.0)
    if 50 <= a <= 100:
        return str(_rund(a))
    if 50 <= l <= 100:
        return str(_rund(l))
    if 0 < f <= 100:
        return str(_rund(f))
    return "unknown"


def vk_abfahrt(q: Quellen) -> Optional[float]:
    """Naechste Abfahrt: frueheste der eingeschalteten Zeiten, bis 15 min danach (23.11.2026). Rechnet mit now()."""
    jetzt = q.jetzt
    beste: Optional[datetime] = None
    for an, zeit, tage in ((q.vk1_an, q.vk1_zeit, q.vk1_tage), (q.vk2_an, q.vk2_zeit, q.vk2_tage)):
        if _text(an) != "on":
            continue
        t = _text(zeit)
        tg = _text(tage)
        tg = tg if re.match(r"^[1-7]*$", tg) else ""
        if not re.match(r"^[0-2]?[0-9]:[0-5][0-9]", t):
            continue
        heute = _heute_um(t, jetzt)
        if heute is None:
            continue
        for d in range(-1, 8):
            ab = heute + timedelta(days=d)
            if ab + timedelta(minutes=15) > ortszeit(jetzt) and (tg == "" or str(ab.isoweekday()) in tg) and (beste is None or ab < beste):
                beste = ab
    return None if beste is None else beste.timestamp()


def vk_fenster(q: Quellen, abfahrt: str) -> str:
    """An ab Abfahrt minus Vorlauf bis 15 min nach der Abfahrt (23.11.2026). Rechnet mit now(); Vorlauf ersatzweise 90."""
    t = _zeitstempel(abfahrt, 0)
    v = _fw(q.vorlauf, 90.0)
    j = q.jetzt
    return "on" if (t > 0 and j >= t - v * 60 and j < t + 900) else "off"


def lp_start(q: Quellen, abfahrt: str, ziel: str) -> Optional[float]:
    """Beginn fuer "Zur Abfahrt" = Abfahrt - Vorlauf - 30 min Puffer - Ladedauer (24.11.2026, Puffer seit 25.11.). Ladedauer = fehlende
    Punkte / Punkte je kWh / (Leistung x 0,955). Ohne Bedarf der Beginn des Puffers (25.11.: die Box gibt frei, das Auto entscheidet)."""
    ab = _zeitstempel(abfahrt, 0)
    soc = _fw(q.soc, -1.0)
    zl = _f(ziel, -1.0)
    k = _fw(q.punkte, 0.0)
    p = min(_fw(q.leistung, 11000.0), 11000) / 1000 * 0.955
    v = _fw(q.vorlauf, 17.0)
    if ab > 0 and soc >= 0 and zl > 0 and k > 0 and p > 0:
        return float(_rund(ab - v * 60 - 1800 - (max(zl - soc, 0) / k / p) * 3600))
    return None


def vk_status(q: Quellen, merker: str, fenster: str, abfahrt: str) -> str:
    """Zustandswort fuer FOXcar: laeuft, von_hand, nicht_angesteckt, wartet, geplant, aus."""
    if re.match(r"^[0-9]", merker or ""):
        return "laeuft"
    if merker == "hand":
        return "von_hand"
    if fenster == "on":
        return "nicht_angesteckt" if _text(q.status) == "Frei" else "wartet"
    if abfahrt not in ("unknown", "unavailable", "none", "None", ""):
        return "geplant"
    return "aus"


def _nachladen_s(q: Quellen) -> Tuple[float, float]:
    a = _von_json(_text(q.seit_ladung))
    s = _f(a["s"] if "s" in a else -1, -1.0)
    return s, _fw(q.soc, -1.0)


def nachladen_ziel(q: Quellen) -> str:
    """Ladestand nach der letzten Ladung (gerundet), wenn mindestens 0,5 Punkte fehlen, sonst 0 (05.11.2026)."""
    s, soc = _nachladen_s(q)
    return str(_rund(s)) if (s > 0 and soc >= 0 and s - soc >= 0.5) else "0"


def nachladen_kwh(q: Quellen) -> str:
    """Was nachzuladen ist, in kWh aus der Wallbox (13.11.2026); ohne Punkte je kWh 88 % Wirkungsgrad."""
    s, soc = _nachladen_s(q)
    pkt = _fw(q.punkte, 0.0)
    akku = _fw(q.akku_netto, 77.0)
    je_kwh = pkt if pkt > 0.5 else (88 / akku)
    return _jinja_text(_rund((s - soc) / je_kwh, 1)) if (s > 0 and soc >= 0 and s - soc >= 0.5) else "0"


def takt_wahr(z: Zustand, jetzt: float) -> bool:
    """Vorlage des Takt-Ausloesers: Zur Abfahrt und die Startzeit ist (bis auf 5 s) erreicht."""
    s = _zeitstempel(z.lp_start, 0)
    return z.lademodus == "abfahrt" and s > 0 and s <= jetzt + 5


# --------------------------------------------------------------------------------------------------------------
# Arbeitsstand eines Schritts
# --------------------------------------------------------------------------------------------------------------
class _Arbeit:
    def __init__(self, z: Zustand, q: Quellen):
        self.z = z
        self.q = q
        self.aufrufe: List[Aufruf] = []
        self.spur: List[str] = []
        self.lp_schlange: List[Ausloeser] = []  # Laeufe des Ladeplans, die im selben Schritt hinter dem laufenden warten

    def termin(self, zeit: float, art: str, marke: float = 0.0) -> None:
        self.z = replace(self.z, termine=self.z.termine + (Termin(zeit, self.z.nr, art, marke),), nr=self.z.nr + 1)

    def ohne_termine(self, *arten: str) -> None:
        self.z = replace(self.z, termine=tuple(t for t in self.z.termine if t.art not in arten))

    def ruf(self, quelle: str, art: str, ziel: str, daten: Dict[str, Any]) -> None:
        """Ein Dienstaufruf. Schalter und Sollwert der Box stehen danach fuer die folgenden Laeufe desselben Augenblicks auf dem
        neuen Wert: FOXwallbox meldet ihn, bevor der Aufruf zurueckkehrt (Recorder 20.-28.11.: der Schalter folgt nach 0,2-0,3 s,
        der naechste Lauf wartet so lange). Der Wechsel selbst kommt danach als Ereignis und loest aus wie in HA."""
        t = self.q.jetzt
        self.aufrufe.append(Aufruf(t, quelle, art, ziel, _json(daten)))
        if ziel == "schalter" and _text(self.q.schalter) in ("on", "off") and art in ("ein", "aus"):
            neu = "on" if art == "ein" else "off"
            if neu != self.q.schalter.zustand:
                self.q = replace(self.q, schalter=Wert(neu, t, t))
        elif ziel == "leistung" and "value" in daten and _text(self.q.leistung) not in NICHT_DA:
            wert = _jinja_text(float(daten["value"]))
            if wert != self.q.leistung.zustand:
                self.q = replace(self.q, leistung=Wert(wert, t, t))

    def notiere(self, text: str) -> None:
        self.spur.append(f"{ortszeit(self.q.jetzt).strftime('%d.%m. %H:%M:%S')} {text}")


# --------------------------------------------------------------------------------------------------------------
# Vorlagen neu rechnen (erst die Vorlagen, dann die Automationen, wie in HA)
# --------------------------------------------------------------------------------------------------------------
def _vorlagen(w: _Arbeit, mit_zeit: bool, still: bool = False, fenster: bool = False) -> None:
    """Rechnet die Vorlagen wie HA: jede, wenn sich eine ihrer Quellen aendert; die mit now() (Abfahrt, Fenster) zur vollen Minute
    (`mit_zeit`) oder wenn sich ihre Quellen aendern (`fenster`: der Vorlauf). Wechsel von Fenster und Startzeit loesen aus, ausser
    `still` (beim Start)."""
    z, q = w.z, w.q
    zl = ladeziel(q, z.ladeziel)
    ab = _utc_iso(vk_abfahrt(q)) if mit_zeit else z.vk_abfahrt
    fe = vk_fenster(q, ab) if (mit_zeit or fenster or ab != z.vk_abfahrt) else z.vk_fenster
    st = _utc_iso(lp_start(q, ab, zl))
    w.z = replace(z, ladeziel=zl, vk_abfahrt=ab, nachladen_ziel=nachladen_ziel(q), nachladen_kwh=nachladen_kwh(q))
    neue_startzeit = st != z.lp_start
    if neue_startzeit:
        w.z = replace(w.z, lp_start=st)
        w.ohne_termine("lp_start")
        s = _zeitstempel(st, 0)
        if s > 0 and s >= q.jetzt:
            w.termin(s, "lp_start", s)
    if fe != z.vk_fenster:
        w.z = replace(w.z, vk_fenster=fe, vk_fenster_seit=q.jetzt)
        if fe == "on":
            if not still:
                w.termin(q.jetzt + VK_AUF_S, "vk_auf", q.jetzt)
        elif not still and w.z.bereit:
            _vk_ausloesen(w, Ausloeser("fenster_zu", q.jetzt, Wert("on", z.vk_fenster_seit, z.vk_fenster_seit),
                                       Wert("off", q.jetzt, q.jetzt), quelle="vk_fenster"))
    _status_wort(w)
    if not still and w.z.bereit and (mit_zeit or neue_startzeit):  # der Takt rechnet zur Minute und bei neuer Startzeit
        _takt(w)


def _status_wort(w: _Arbeit) -> None:
    w.z = replace(w.z, vk_status=vk_status(w.q, w.z.vk_merker, w.z.vk_fenster, w.z.vk_abfahrt))


def _takt(w: _Arbeit, ohne_ausloesen: bool = False) -> None:
    """Der Takt-Ausloeser des Ladeplans feuert, wenn seine Vorlage von falsch auf wahr springt."""
    neu = takt_wahr(w.z, w.q.jetzt)
    alt = w.z.takt
    w.z = replace(w.z, takt=neu)
    if neu and not alt and not ohne_ausloesen:
        _lp_ausloesen(w, Ausloeser("takt", w.q.jetzt))


# --------------------------------------------------------------------------------------------------------------
# Helfer schreiben
# --------------------------------------------------------------------------------------------------------------
def _waehle(w: _Arbeit, quelle: str, modus: str) -> None:
    """input_select.select_option: der Aufruf geht ins Ergebnis; aendert sich der Wert, loest das den Ladeplan aus (modus) und die
    Vorlage des Takts rechnet neu."""
    w.ruf(quelle, "setzen", "lademodus", {"option": modus})
    alt = w.z.lademodus
    if modus == alt:
        return
    t = w.q.jetzt
    a = Ausloeser("modus", t, Wert(alt, w.z.lademodus_seit, w.z.lademodus_seit), Wert(modus, t, t), hand=False, quelle="lademodus")
    w.z = replace(w.z, lademodus=modus, lademodus_seit=t, lademodus_hand=False)
    _lp_ausloesen(w, a)
    _takt(w)


def _ladefrage(w: _Arbeit, quelle: str, an: bool) -> None:
    w.ruf(quelle, "ein" if an else "aus", "ladefrage", {})
    w.z = replace(w.z, ladefrage="on" if an else "off")


def _merker(w: _Arbeit, wert: str) -> None:
    w.ruf("vorklima", "setzen", "vk_merker", {"value": wert})
    w.z = replace(w.z, vk_merker=wert)
    _status_wort(w)


# --------------------------------------------------------------------------------------------------------------
# Nachladen (05.11.2026; seit 25.11.2026 nur noch Freigabe)
# --------------------------------------------------------------------------------------------------------------
def _nachladen(w: _Arbeit) -> None:
    q = w.q
    ziel = zahl(w.z.nachladen_ziel)
    if ziel is None or not ziel > 0:  # Bedingung numeric_state above 0 (keine Zahl: falsch)
        w.notiere("Nachladen: nichts nachzuladen")
        return
    if (_fw(q.transaktion, None) or 0) > 0 and _text(q.schalter) == "off":
        w.ruf("nachladen", "ein", "schalter", {})
        w.notiere("Nachladen: Box frei")


# --------------------------------------------------------------------------------------------------------------
# Vorklimatisierung mit Hausstrom (seit 23.11.2026)
# --------------------------------------------------------------------------------------------------------------
def _vk_ausloesen(w: _Arbeit, a: Ausloeser) -> None:
    """Ein Ausloeser: laeuft nichts, beginnt der Lauf; sonst wartet er (queued, hoechstens 10 Laeufe zusammen)."""
    z = w.z
    if (1 if z.vk_lauf is not None else 0) + len(z.vk_schlange) >= VK_MAX:
        w.notiere(f"Vorklimatisierung: {a.id} verworfen, schon {VK_MAX} Laeufe")
        return
    if z.vk_lauf is not None:
        w.z = replace(z, vk_schlange=z.vk_schlange + (a,))
        return
    _vk_beginnen(w, a)


def _vk_beginnen(w: _Arbeit, a: Ausloeser) -> None:
    if a.id == "neustart":  # delay 2 min: der Lauf haelt die Warteschlange an
        lauf = LaufVK(a, w.q.jetzt + VK_NEUSTART_S)
        w.z = replace(w.z, vk_lauf=lauf)
        w.termin(lauf.bis, "vk_weiter")
        return
    _vk_lauf(w, a)


def _vk_weiter(w: _Arbeit) -> None:
    lauf = w.z.vk_lauf
    if lauf is None:
        return
    _vk_lauf(w, lauf.ausloeser)
    w.z = replace(w.z, vk_lauf=None)
    w.ohne_termine("vk_weiter")
    while w.z.vk_lauf is None and w.z.vk_schlange:
        a, rest = w.z.vk_schlange[0], w.z.vk_schlange[1:]
        w.z = replace(w.z, vk_schlange=rest)
        _vk_beginnen(w, a)


def _vk_lauf(w: _Arbeit, a: Ausloeser) -> None:
    """Der Lauf nach dem Warten (beim Start) bzw. sofort: Variablen, dann der erste passende Zweig."""
    q, z, t = w.q, w.z, w.q.jetzt
    merker = z.vk_merker
    unser = re.match(r"^[0-9]", merker) is not None
    fenster = z.vk_fenster == "on"
    von_hand = a.id == "eingriff" and a.neu is not None and a.hand
    leer = merker in ("", "unknown")
    aus = _text(q.schalter) == "off"
    starten = fenster and aus and ((a.id in ("fenster_auf", "box_bereit", "neustart") and (leer or (unser and a.id == "box_bereit")))
                                   or (a.id == "eingriff" and not von_hand and a.quelle == "schalter" and leer))
    beenden = not leer and (a.id == "abgesteckt" or (a.id in ("fenster_zu", "neustart") and not fenster))
    gesch = _fw(q.soc, -1.0)
    st = q.status
    uebernehmen = (a.id in ("fenster_auf", "neustart", "voll") and fenster and leer and _text(q.schalter) == "on"
                   and _text(st) == STATUS_VOLL and st is not None and t - st.geaendert >= 110)
    # (Der Block "Anker auf den gekappten Ladestand" haelt seit Weg 1 die Ladestand-Schaetzung, kern/ladestand.py.)
    if unser and von_hand:
        _merker(w, "hand")
        _vk_leistung_zurueck(w)
        w.notiere(f"Vorklimatisierung: Eingriff von Hand ({a.id}), FOXcar uebernimmt")
    elif starten:
        _merker(w, f"{int(t)};{_rund(_f(z.ladeziel, 100.0))}")
        lw = zahl(_text(q.leistung))
        if w.z.lademodus not in ("sofort", "abfahrt") and lw is not None and lw != VK_KLIMA_W:
            w.ruf("vorklima", "setzen", "leistung_vorher", {"value": float(lw)})
            w.z = replace(w.z, leistung_vorher=float(lw))
            w.ruf("vorklima", "setzen", "leistung", {"value": VK_KLIMA_W})
        w.ruf("vorklima", "ein", "schalter", {})
        w.notiere(f"Vorklimatisierung: Start ({a.id}), Box frei")
    elif uebernehmen:
        _merker(w, f"{int(t)};{_jinja_text(_rund(gesch, 1)) if gesch >= 0 else _rund(_f(z.ladeziel, 100.0))}")
        w.notiere(f"Vorklimatisierung: uebernommen ({a.id}), das Auto ist voll")
    elif beenden:
        if unser and a.id != "abgesteckt" and _text(q.schalter) == "on":
            w.ruf("vorklima", "aus", "schalter", {})
        _vk_leistung_zurueck(w)
        _merker(w, "")
        w.notiere(f"Vorklimatisierung: Ende ({a.id})")
    if a.id == "fenster_zu":
        _vk_einmalige_aus(w)


def _vk_leistung_zurueck(w: _Arbeit) -> None:
    """Ladeplan 24.11.2026: die vorherige Ladeleistung zurueck, wenn noch 6210 W eingestellt sind."""
    if _fw(w.q.leistung, 0.0) == VK_KLIMA_W and (w.z.leistung_vorher if w.z.leistung_vorher is not None else 0.0) >= RASTER_BODEN_W:
        w.ruf("vorklima", "setzen", "leistung", {"value": float(w.z.leistung_vorher)})


def _vk_einmalige_aus(w: _Arbeit) -> None:
    """Einmalige Zeiten (ohne Wochentage) nach ihrem Fenster ausschalten: Abfahrt heute oder gestern, vorbei und keine 45 min her."""
    q = w.q
    jetzt = ortszeit(q.jetzt)
    for i, (an, zeit, tage) in ((1, (q.vk1_an, q.vk1_zeit, q.vk1_tage)), (2, (q.vk2_an, q.vk2_zeit, q.vk2_tage))):
        t = _text(zeit)
        if not (_text(an) == "on" and not re.match(r"^[1-7]+$", _text(tage)) and re.match(r"^[0-2]?[0-9]:[0-5][0-9]", t)):
            continue
        heute = _heute_um(t, q.jetzt)
        if heute is None:
            continue
        if any(heute + timedelta(days=d) <= jetzt and heute + timedelta(days=d) > jetzt - timedelta(minutes=45) for d in (0, -1)):
            w.ruf("vorklima", "aus", f"vk{i}_an", {})
            w.notiere(f"Vorklimatisierung: einmalige Abfahrt {i} aus")


# --------------------------------------------------------------------------------------------------------------
# Ladeplan (24.11.2026: die App fragt, wann geladen werden soll: sofort, zur Abfahrtszeit oder gar nicht)
# --------------------------------------------------------------------------------------------------------------
def _lp_ausloesen(w: _Arbeit, a: Ausloeser) -> None:
    """Der Ladeplan hat keine Wartezeiten: ein Lauf geht sofort durch; was er ausloest, wartet bis zu seinem Ende (queued)."""
    if len(w.lp_schlange) + 1 >= LP_MAX:
        w.notiere(f"Ladeplan: {a.id} verworfen, schon {LP_MAX} Laeufe")
        return
    w.lp_schlange.append(a)


def _lp_abarbeiten(w: _Arbeit) -> None:
    while w.lp_schlange:
        a = w.lp_schlange.pop(0)
        _lp_lauf(w, a)


def _ab_text(ab_ts: float, jetzt: float) -> str:
    if not ab_ts > jetzt:
        return ""
    d = ortszeit(ab_ts).strftime("%Y-%m-%d")
    j = ortszeit(jetzt)
    if d == j.strftime("%Y-%m-%d"):
        tag = "heute"
    elif d == (j + timedelta(days=1)).strftime("%Y-%m-%d"):
        tag = "morgen"
    else:
        tag = WOCHENTAGE[ortszeit(ab_ts).weekday()]
    return f"{tag} {_hhmm(ab_ts)}"


def _bestaetigung(n: Namen, m: str, s: float, v: Dict[str, Any]) -> str:
    auto = n.auto
    if m == "sofort":
        return (f"{auto} lädt jetzt bis {_rund(v['ziel'])} %." if v["unter_ziel"] else
                f"{auto} steht schon bei {_rund(v['soc'])} %. Die Box ist trotzdem frei, das Auto hört bei seinem Ziel selbst auf.")
    if m == "abfahrt":
        if not v["ab_ok"]:
            return f"Keine Abfahrt geplant, {auto} lädt nicht."
        if s > 0 and v["unter_ziel"]:
            return f"{auto} lädt zur Abfahrt {v['ab_text']}: Start {_hhmm(s)}."
        if s > 0:
            return (f"{auto} steht schon bei {_rund(v['soc'])} %. Die Box gibt um {_hhmm(s)} trotzdem frei, das Auto hört bei seinem "
                    "Ziel selbst auf.")
        return f"{auto} ist schon bei {_rund(v['soc'])} %. Klimatisieren ab {_hhmm(v['klima_ab'])} aus dem Haus."
    return f"{auto} lädt nicht." + (f" Klimatisieren ab {_hhmm(v['klima_ab'])} aus dem Haus." if v["ab_ok"] else "")


def _lp_variablen(w: _Arbeit, a: Ausloeser) -> Dict[str, Any]:
    q, z, t = w.q, w.z, w.q.jetzt
    soc = _fw(q.soc, -1.0)
    ziel = _f(z.ladeziel, -1.0)
    ab_ts = _zeitstempel(z.vk_abfahrt, 0)
    v = {
        "modus": z.lademodus,
        "angesteckt": _text(q.schalter) in ("on", "off"),
        "box_an": _text(q.schalter) == "on",
        "fenster": z.vk_fenster == "on",
        "soc": soc,
        "ziel": ziel,
        "unter_ziel": soc >= 0 and ziel > 0 and soc < ziel - 0.5,
        "ab_ok": ab_ts > t,
        "ab_text": _ab_text(ab_ts, t),
        "klima_ab": ab_ts - _fw(q.vorlauf, 17.0) * 60,
        "start": _zeitstempel(z.lp_start, 0),
        "jetzt": t,
        "von_hand": a.id == "schalter" and a.neu is not None and a.hand,
    }
    aus_seit = a.alt.geaendert if (a.id == "box_zurueck" and a.alt is not None) else 0
    kurz = a.id == "box_zurueck" and a.alt is not None and a.neu is not None and a.neu.geaendert - a.alt.geaendert <= 1800
    v["kurz"] = kurz
    v["wahl_im_aussetzer"] = kurz and z.lademodus_seit >= aus_seit - 10
    v["start_im_aussetzer"] = kurz and v["start"] > 0 and v["start"] >= aus_seit - 10
    return v


def _lp_lauf(w: _Arbeit, a: Ausloeser) -> None:
    q, n = w.q, w.q.namen
    v = _lp_variablen(w, a)
    tag = {"tag": n.tag, "group": n.tag, "url": n.url}
    still = {**tag, "push": {"interruption-level": "passive"}}
    modi = ("sofort", "abfahrt", "nicht")
    if a.id in ("angesteckt", "angesteckt_nach_aussetzer") and (
            a.id == "angesteckt" or (w.z.lademodus == "offen" and w.z.ladefrage == "off")):
        _waehle(w, "ladeplan", "offen")
        text = ((f"{_rund(v['soc'])} % (Ziel {_rund(v['ziel'])} %)" if v["soc"] >= 0 else "Ladestand unbekannt")
                + ". Wann laden? Ohne Antwort nur Klimatisieren."
                + (f" Zur Abfahrt startet um {_hhmm(v['start'])}." if (v["ab_ok"] and v["start"] > 0) else ""))
        knoepfe = ([{"action": f"{n.aktion}_SOFORT", "title": "Sofort"}]
                   + ([{"action": f"{n.aktion}_ABFAHRT", "title": "Zur Abfahrt " + v["ab_text"]}] if v["ab_ok"] else [])
                   + [{"action": f"{n.aktion}_NICHT", "title": "Gar nicht"}])
        w.ruf("ladeplan", "melden", "handy", {"title": f"{n.auto} angesteckt", "message": text, "data": {**tag, "actions": knoepfe}})
        _ladefrage(w, "ladeplan", True)
        w.notiere(f"Ladeplan: Frage gestellt ({a.id}, vorher {a.alt.zustand if a.alt is not None else '-'})")
    elif a.id in ("knopf_sofort", "knopf_abfahrt", "knopf_nicht"):
        neu = {"knopf_sofort": "sofort", "knopf_abfahrt": "abfahrt", "knopf_nicht": "nicht"}[a.id]
        _waehle(w, "ladeplan", neu)
        s = _zeitstempel(w.z.lp_start, 0)
        w.ruf("ladeplan", "melden", "handy", {"title": n.auto, "message": _bestaetigung(n, neu, s, v), "data": still})
        w.notiere(f"Ladeplan: Knopf {neu}")
    elif a.id in ("modus", "box_zurueck") and (
            (a.neu is not None and a.neu.zustand in modi) if a.id == "modus" else (v["wahl_im_aussetzer"] and v["modus"] in modi)):
        neu = a.neu.zustand if a.id == "modus" else v["modus"]
        if neu == "sofort" and v["angesteckt"] and not v["box_an"]:
            w.ruf("ladeplan", "ein", "schalter", {})
            w.notiere("Ladeplan: Sofort, Box frei")
        elif (neu == "abfahrt" and v["angesteckt"] and not v["box_an"] and v["start"] > 0 and v["start"] <= v["jetzt"] + 5
              and v["jetzt"] < v["klima_ab"]):
            w.ruf("ladeplan", "ein", "schalter", {})
            w.notiere("Ladeplan: Zur Abfahrt, Start liegt zurueck, Box frei")
        elif v["box_an"] and not v["fenster"] and (neu == "nicht" or (neu == "abfahrt" and (v["start"] <= 0 or v["start"] > v["jetzt"] + 5))):
            w.ruf("ladeplan", "aus", "schalter", {})
            w.notiere(f"Ladeplan: {neu}, laufende Ladung pausiert")
        mensch = a.hand if a.id == "modus" else w.z.lademodus_hand
        if mensch and v["angesteckt"]:
            s = _zeitstempel(w.z.lp_start, 0)
            w.ruf("ladeplan", "melden", "handy", {"title": n.auto, "message": _bestaetigung(n, neu, s, v), "data": still})
    elif a.id in ("startzeit", "takt", "box_zurueck") and (
            v["modus"] == "abfahrt" and v["angesteckt"] and not v["box_an"] and v["start"] > 0 and v["start"] <= v["jetzt"] + 5
            and v["jetzt"] < v["klima_ab"] and (a.id != "box_zurueck" or v["start_im_aussetzer"])):
        w.ruf("ladeplan", "ein", "schalter", {})
        w.notiere(f"Ladeplan: Startzeit ({a.id}), Box frei")
    elif v["von_hand"] and v["modus"] != ("sofort" if a.neu.zustand == "on" else "nicht"):
        _waehle(w, "ladeplan", "sofort" if a.neu.zustand == "on" else "nicht")
        w.notiere("Ladeplan: Start oder Pause von Hand, Modus nachgezogen")
    elif a.id == "nachladen" and v["angesteckt"] and v["modus"] != "sofort":
        _waehle(w, "ladeplan", "sofort")
        w.notiere("Ladeplan: Nachladen, Modus sofort")
    elif a.id == "abgesteckt":
        _waehle(w, "ladeplan", "offen")
        _ladefrage(w, "ladeplan", False)
        w.ruf("ladeplan", "melden", "handy", {"message": "clear_notification", "data": {"tag": n.tag}})
        w.notiere("Ladeplan: abgesteckt, Frage zurueckgesetzt")


# --------------------------------------------------------------------------------------------------------------
# Ablauf
# --------------------------------------------------------------------------------------------------------------
def _gleiche_marke(geaendert: float, marke: float) -> bool:
    return abs(geaendert - marke) < 1e-3


def _von_nach(alt: Optional[Wert], neu: Optional[Wert], von, nach) -> bool:
    """Ausloeser mit from/to (Listen erlaubt): nur echte Wechsel des Zustands, nicht der Attribute."""
    if alt is None or neu is None or alt.zustand == neu.zustand:
        return False
    von = (von,) if isinstance(von, str) else von
    nach = (nach,) if isinstance(nach, str) else nach
    return (von is None or alt.zustand in von) and (nach is None or neu.zustand in nach)


def _nach(alt: Optional[Wert], neu: Optional[Wert], nach: str) -> bool:
    return neu is not None and neu.zustand == nach and (alt is None or alt.zustand != nach)


def _knopf_gedrueckt(alt: Optional[Wert], neu: Optional[Wert]) -> bool:
    """Ausloeser not_from [unavailable], not_to [unavailable, unknown]: ein Druck aendert den Zeitstempel."""
    return (alt is not None and neu is not None and alt.zustand != neu.zustand and alt.zustand != "unavailable"
            and neu.zustand not in NICHT_DA)


def _wechsel(w: _Arbeit, e: Ereignis) -> None:
    name, alt, neu = e.quelle, e.alt, e.neu
    if name in QUELLEN_DER_VORLAGEN:
        _vorlagen(w, mit_zeit=name.startswith("vk"), still=e.still, fenster=name == "vorlauf")
    if e.still or not w.z.bereit:
        return
    t = w.q.jetzt
    # Reihenfolge in automations.yaml: Nachladen, Vorklimatisierung, Ladeplan
    if name == "knopf" and _knopf_gedrueckt(alt, neu):
        _nachladen(w)
        _vk_ausloesen(w, Ausloeser("eingriff", t, alt, neu, e.hand, "knopf"))
        _lp_ausloesen(w, Ausloeser("nachladen", t, alt, neu, e.hand, "knopf"))
    elif name == "schalter":
        if _von_nach(alt, neu, "unavailable", "off"):
            _vk_ausloesen(w, Ausloeser("box_bereit", t, alt, neu, e.hand, "schalter"))
        if _von_nach(alt, neu, ("on", "off"), ("on", "off")):
            _vk_ausloesen(w, Ausloeser("eingriff", t, alt, neu, e.hand, "schalter"))
            _lp_ausloesen(w, Ausloeser("schalter", t, alt, neu, e.hand, "schalter"))
        if _von_nach(alt, neu, ("unavailable", "unknown"), ("on", "off")):
            _lp_ausloesen(w, Ausloeser("box_zurueck", t, alt, neu, e.hand, "schalter"))
    elif name == "status":
        if _nach(alt, neu, "Frei"):
            _vk_ausloesen(w, Ausloeser("abgesteckt", t, alt, neu, e.hand, "status"))
        if _nach(alt, neu, STATUS_VOLL):
            w.termin(t + VK_VOLL_S, "vk_voll", neu.geaendert)
        # Angesteckt heisst: Die Box verliess "Frei", und zwar nicht in einen Aussetzer. Gefragt wird beim ersten "Bereit" danach, auch
        # mit einem Wort dazwischen. Bis 08.12.2026 nur beim direkten Wechsel Frei -> Bereit (30.11. aus HA); am 08.12. um 10:22 stand
        # 13 s "Angesteckt" dazwischen, und die Frage blieb aus.
        wechsel = alt is not None and neu is not None and alt.zustand != neu.zustand
        frisch = wechsel and (w.z.eingesteckt or (alt.zustand == "Frei" and neu.zustand not in AUSSETZER))
        if frisch and neu.zustand == "Bereit":
            _lp_ausloesen(w, Ausloeser("angesteckt", t, alt, neu, e.hand, "status"))
        elif _von_nach(alt, neu, AUSSETZER, "Bereit"):
            _lp_ausloesen(w, Ausloeser("angesteckt_nach_aussetzer", t, alt, neu, e.hand, "status"))
        if _nach(alt, neu, "Frei"):
            _lp_ausloesen(w, Ausloeser("abgesteckt", t, alt, neu, e.hand, "status"))
        if wechsel:
            w.z = replace(w.z, eingesteckt=frisch and neu.zustand not in ("Frei", "Bereit"))


def _wahl(w: _Arbeit, e: Ereignis) -> None:
    """Jemand anders (ein Mensch in FOXcar) hat den Lademodus gewaehlt: der Ladeplan handelt (Ausloeser modus)."""
    alt, t = w.z.lademodus, w.q.jetzt
    if e.wert == alt:
        return
    a = Ausloeser("modus", t, Wert(alt, w.z.lademodus_seit, w.z.lademodus_seit), Wert(e.wert, t, t), hand=e.hand, quelle="lademodus")
    w.z = replace(w.z, lademodus=e.wert, lademodus_seit=t, lademodus_hand=e.hand)
    if not w.z.bereit:
        return
    _lp_ausloesen(w, a)
    _takt(w)


def _aktion(w: _Arbeit, e: Ereignis) -> None:
    if not w.z.bereit:
        return
    if e.wert in ("SOFORT", "ABFAHRT", "NICHT"):
        _lp_ausloesen(w, Ausloeser(f"knopf_{e.wert.lower()}", w.q.jetzt))


def _helfer(w: _Arbeit, name: str, wert: str) -> None:
    """Ein Helfer, den HA geschrieben hat (im Schatten): der Kern rechnet damit weiter, ohne Ausloeser."""
    if name == "lademodus":
        if wert != w.z.lademodus:
            w.z = replace(w.z, lademodus=wert, lademodus_seit=w.q.jetzt, lademodus_hand=False)
    elif name in ("ladefrage", "vk_merker"):
        w.z = replace(w.z, **{name: wert})
        _status_wort(w)
    elif name == "leistung_vorher":
        w.z = replace(w.z, leistung_vorher=zahl(wert))


def _termin(w: _Arbeit, t: Termin) -> None:
    q = w.q
    if t.art == "lp_start":
        if _gleiche_marke(_zeitstempel(w.z.lp_start, 0), t.marke):
            _lp_ausloesen(w, Ausloeser("startzeit", q.jetzt))
    elif t.art == "vk_auf":
        if w.z.vk_fenster == "on" and _gleiche_marke(w.z.vk_fenster_seit, t.marke):
            _vk_ausloesen(w, Ausloeser("fenster_auf", q.jetzt, None, Wert("on", t.marke, t.marke), quelle="vk_fenster"))
    elif t.art == "vk_voll":
        st = q.status
        if st is not None and st.zustand == STATUS_VOLL and _gleiche_marke(st.geaendert, t.marke):
            _vk_ausloesen(w, Ausloeser("voll", q.jetzt, None, st, quelle="status"))
    elif t.art == "vk_weiter":
        _vk_weiter(w)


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
        if w.z.bereit:
            _termin(w, t)
            _lp_abarbeiten(w)
        w.q = q


def _stopp(w: _Arbeit) -> None:
    """HA haelt an: laufende Ablaeufe, Uhren und Termine enden."""
    w.z = replace(w.z, termine=(), vk_lauf=None, vk_schlange=(), bereit=False)


def _start(w: _Arbeit) -> None:
    """HA ist gestartet: die Vorlagen rechnen (ohne auszuloesen), der Takt merkt sich seinen Wert, die Startzeit wird gestellt, die
    Vorklimatisierung beginnt ihren Lauf "neustart" (wartet 2 min)."""
    _stopp(w)
    w.z = replace(w.z, bereit=True, lp_start="unknown")
    _vorlagen(w, mit_zeit=True, still=True)
    _takt(w, ohne_ausloesen=True)
    _vk_ausloesen(w, Ausloeser("neustart", w.q.jetzt))


def _minute(w: _Arbeit) -> None:
    _vorlagen(w, mit_zeit=True)


def schritt(z: Zustand, q: Quellen, e: Ereignis) -> Ergebnis:
    """Ein Ereignis verarbeiten. `q` ist der Stand nach dem Ereignis (bei "wechsel" also mit dem neuen Wert)."""
    w = _Arbeit(z, q)
    if e.art == "stopp":
        _stopp(w)
        return Ergebnis(w.z, (), ())
    _termine_abarbeiten(w)
    if e.art == "start":
        _start(w)
    elif e.art == "wechsel":
        _wechsel(w, e)
    elif e.art == "wahl":
        _wahl(w, e)
    elif e.art == "aktion":
        _aktion(w, e)
    elif e.art == "minute":
        _minute(w)
    elif e.art == "helfer":
        _helfer(w, e.quelle, e.wert)
    _lp_abarbeiten(w)
    _termine_abarbeiten(w)
    return Ergebnis(w.z, tuple(w.aufrufe), tuple(w.spur))


def naechster_termin(z: Zustand) -> Optional[float]:
    return min((t.zeit for t in z.termine), default=None)


# --------------------------------------------------------------------------------------------------------------
# Vergleich mit HA (Nachrechnen und Schatten)
# --------------------------------------------------------------------------------------------------------------
def gleich_wie_ha(a: Any, b: Any) -> bool:
    """Ist der Inhalt eines Aufrufs des Kerns (a) derselbe wie der von HA (b)? Zahlen als Zahl (11000 und 11000.0), Wahrheitswerte
    genau; im Merker der Vorklimatisierung ("<Sekunden>;<Ziel>") duerfen die Sekunden um bis zu 2 abweichen (HA rechnet einige ms
    spaeter, now() kann eine Sekunde weiter sein)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(gleich_wie_ha(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(gleich_wie_ha(x, y) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    if isinstance(a, str) and isinstance(b, str):
        ma, mb = re.fullmatch(r"(\d{9,11});(.*)", a), re.fullmatch(r"(\d{9,11});(.*)", b)
        if ma and mb:
            return abs(int(ma.group(1)) - int(mb.group(1))) <= 2 and ma.group(2) == mb.group(2)
    return a == b
