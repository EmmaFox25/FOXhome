"""FOXdev Meldungen: schritt(zustand, quellen, ereignis) -> ergebnis. Eine reine Rechnung ohne Home Assistant.

Baustein 5b des Umzugs von FOXplugs nach FOXhome (Plan docs/baustein5_foxplugs_plan_2026-12-02.md, Abschnitt "5b Meldungen";
angenommen am 02.12.2026). Nachgebildet ist, was heute 10 Automationen in
HA tun, Wort fuer Wort aus dem Wortlaut in HA (Blueprints in blueprints/automation/foxcore/, am 02.12. per sha256 gleich der Anlage;
die beiden Automationen "Sonne morgen" wie ha_config_get_automation sie am 02.12. zeigte). Die Regeln im Wortlaut stehen
in den Beschreibungen der Blueprints und Automationen; hier steht bei jeder Regel ihr Datum.

  Fertigmeldung (Blueprint, je Geraet)     queued, max 10  Ende erkannt (27.09.), Fertig, Ruecknahme, Kette Waschen -> Trocknen und
                                                           ihre Knoepfe (28.09.), Ansage 07-22 Uhr, Programm und Dauer anhaengen
  Fortschritt auf dem Sperrbildschirm      restart         Live-Aktivitaet je Lauf mit eigener Kennung im Merker (19.09.), 3 s
  (Blueprint, je Geraet)                                   entprellen, Schonfrist bis 60 s, Uhr nur bei belegter Dauer, zwei Enden
  Sonne morgen - anbieten                  single          20:00 oder Sonnenuntergang + 15 min, Fenster morgen, ab 2 kWh, eine
                                                           Maschine frei, hoechstens einmal je Abend (17./18.09.)
  Sonne morgen - Knopf                     queued, max 3   foxcore.foxplugs_befehl sonne_morgen (26.09.), 6 s warten, Bestaetigung
                                                           ans drueckende Handy, Info ans andere (18.09.)

Bauform wie kern/meldungen.py (Baustein 2): gleiche Eingaben, gleiches Ergebnis. Ein Ereignis ist ein Wechsel von FOXplugs' Status
("wechsel": die Vorlagen-Ausloeser rechnen neu), ein Ereignis auf dem Bus ("ereignis": FOXplugs' foxcore_foxplugs_* und die Knoepfe
mobile_app_notification_action), eine faellige Zeit ("zeit": Wartezeiten, 20:00, Sonnenuntergang), der Start von HA ("start": die
Ausloeser haengen sich an, dann feuert "homeassistant start"), das Anhaengen ohne Start ("anhaengen": wie beim Neuladen der
Automationen; damit beginnt ein Schatten bei laufendem HA), sein Stopp ("stopp": was laeuft, endet) und ein Merker oder die letzte
Ausloesung, die jemand anders setzt ("helfer", "zuletzt"; der Schatten gleicht so an HA an). Die Integration ruft `schritt` bei jedem
Ereignis und weckt sich zu `naechster_termin`.

Was HA heute in Helfern haelt (die vier Merker input_text.foxplugs_sperrbildschirm_*, bei der Uebernahme in FOXhomes eigener Ablage)
und `last_triggered` von "anbieten" stehen im `Zustand`, dazu die laufenden Ablaeufe: je Sperrbildschirm der scharfe Stand der vier
Vorlagen-Ausloeser und der Lauf in seiner Wartezeit, beim Knopf Lauf und Warteschlange, die naechsten Zeiten von 20:00 und
Sonnenuntergang. Heraus kommen die Dienstaufrufe, die HA heute macht, als Daten in HAs Reihenfolge (`Aufruf`, je mit der Automation,
aus der er kommt), und die Laeufe, fuer die HA `automation_triggered` feuert (`Lauf`). Im Schatten fuehrt FOXhome keinen davon aus.

Werte wie in HA 2026.10 (nachgelesen im Quelltext): Eine Vorlage gibt Text, HA streift ihn und liest ihn als Zahl, Liste oder
Woerterbuch zurueck (`wie_ha`); ein Text ohne Vorlage bleibt roh. Eine Bedingung gilt nur, wenn ihr Text "true" ist. Jinjas
Undefiniert ist kein None (`is not none` ist wahr), ein Attribut davon ist ein Fehler; `round` gibt bei 0 Stellen eine ganze Zahl,
`int` ohne Ersatz wirft, `timestamp_custom` rechnet in Ortszeit. Ein Fehler in einer Variablen beendet den Lauf; ein Fehler in den
Daten eines Aufrufs mit continue_on_error ueberspringt nur diesen Aufruf (HA macht daraus einen HomeAssistantError), ein fehlender
Dienst beendet den Lauf auch dann. input_text.set_value ueber der Laenge des Merkers warnt nur, der Merker bleibt; darum prueft der
Sperrbildschirm danach und haelt an. Ein Lauf ohne Wartezeit laeuft in einem Zug (die Dienste gelten als sofort fertig): queued und
single stauen dann nie, nur der Knopf mit seinen 6 s und restart mit 3 s und der Schonfrist.

Nicht geraetespezifisch (Regel 18.09.): Der Kern kennt keine Entitaeten und keine Personen. Geraete, Texte der Blueprints, Merker,
Handys, Maschinen und die Zuordnung Benutzer -> Handy kommen als `Konfiguration` von aussen. Seit Stufe 2d der Gliederung (Schritt 7,
09.12.2026) haelt FOXhome sie uebernommen im eigenen Speicher; dafuer gibt es sie als Daten (`konfiguration_als_daten`, zurueck streng
nach den Typen der Felder: `konfiguration_aus_daten`).
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import MISSING, asdict, dataclass, field, fields, is_dataclass, replace
from datetime import date, datetime, time as dtime, timedelta, timezone
from numbers import Number
from typing import Any, Callable, Dict, List, Mapping, Optional, Tuple, get_args, get_origin, get_type_hints

from . import geraete_uhr as U
from .zeit import ZONE

SPAET = 1e-6  # ein Termin laeuft in HA kurz nach seiner Marke (im Pruefstand 1 us)
UHR_VERSATZ = 0.05  # Ausloeser zur Uhrzeit laufen in HA 50-500 ms nach der vollen Sekunde (zufaellig je Lauscher)
URL = "/foxcore"  # Wortlaut der Blueprints (den Pfad gibt es nicht; Plan zum Abschalten von FOXcore, Frage 11): der Schatten
URL_FOXHOME = "/foxhome-dashboard/foxdev"  # S5 (06.12.2026, Frage 11): uebernommen fuehrt ein Tipp auf die Meldung zu FOXhomes Geraeten
GRUPPE = "foxplugs"
# Sperrbildschirm (19.09.2026)
ENTPRELLEN_S = 3  # mode restart: ein Schwall von Attributwechseln faellt zu einem Lauf mit dem letzten Stand zusammen
SCHONFRIST_S = 60  # eine Kennung, juenger als 60 s, wartet, bis sie 60 s alt ist (Token des iPhones)
KARTE_MAX_S = 28800  # iOS beendet eine Live-Aktivitaet nach 8 h
BEGINN_SPIEL_S = 60  # Abschneiden auf ganze Sekunden
VORLAGEN = ("start", "beginn", "nachlauf", "ende_still")  # die vier Vorlagen-Ausloeser in ihrer Reihenfolge
# Fertigmeldung
FERTIG_MAX = 10
# Sonne morgen (17./18.09.2026, Knopf 26.09.2026)
KNOPF_MAX = 3
KNOPF_WARTEN_S = 6
KNOPF_EREIGNIS = "mobile_app_notification_action"
EREIGNIS_FRUEH = "foxcore_foxplugs_ende_erkannt"
EREIGNIS_FERTIG = "foxcore_foxplugs_fertig"
EREIGNIS_KETTE = "foxcore_foxplugs_trocknen"


# --------------------------------------------------------------------------------------------------------------
# Konfiguration (von aussen)
# --------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Fertigmeldung:
    """Eine Instanz des Blueprints "FOXplugs - Fertigmeldung" mit ihren Eingaben."""

    automation: str
    geraet: str  # die Dose, wie FOXplugs sie als device_key fuehrt
    handys: Tuple[str, ...]  # Benachrichtigungsdienste "notify.<name>"
    tablets: Tuple[str, ...] = ()  # leer: keine Ansage
    sprachdienst: str = ""
    ansage: str = "Das Gerät ist fertig"
    handy_text: str = "Das Gerät ist fertig!"
    ansage_ab: str = "07:00:00"
    ansage_bis: str = "22:00:00"
    programm_anhaengen: bool = True
    ruecknahme_text: str = ""


@dataclass(frozen=True)
class Sperrbildschirm:
    """Eine Instanz des Blueprints "FOXplugs - Fortschritt auf dem Sperrbildschirm" mit ihren Eingaben."""

    automation: str
    geraet: str
    basis: str  # Basis der Kennung (tag): je Lauf <basis>_<Unix-Sekunden>
    merker: str  # Name des Merkers der laufenden Kennung (heute ein input_text)
    handys: Tuple[str, ...]
    symbol: str = ""
    titel: str = ""
    farbe: str = "#26C6DA"
    merker_min: int = 0
    merker_max: int = 100  # input_text haelt hoechstens so viele Zeichen; set_value darueber warnt nur


@dataclass(frozen=True)
class Maschine:
    """Eine Maschine fuer "Sonne morgen": Dose, Knopf, Titel des Knopfs, Name in der Antwort und das meistgenutzte Programm."""

    schluessel: str
    knopf: str
    titel: str
    programm: str
    name: str = ""


@dataclass(frozen=True)
class Person:
    """Wer einen Knopf druecken kann: Benutzer der App-Anmeldung (ohne '-'), Name und Handy."""

    benutzer: str
    name: str
    handy: str


@dataclass(frozen=True)
class SonneMorgen:
    """Die beiden Automationen "Sonne morgen" (anbieten und Knopf) mit dem, was in ihrem Wortlaut fest steht."""

    anbieten: str  # Automation "anbieten"
    knopf: str  # Automation "Knopf"
    handys: Tuple[str, ...]  # an wen "anbieten" fragt; beim Knopf die Liste "alle"
    maschinen: Tuple[Maschine, ...]
    personen: Tuple[Person, ...] = ()
    geraete: Tuple[Tuple[str, str], ...] = ()  # sourceDeviceID -> Benutzer (Ersatz, wenn das Ereignis keinen Benutzer traegt)
    um: str = "20:00:00"
    nach_sonnenuntergang_s: float = 900.0
    fenster_ab: str = "19:55:00"
    fenster_bis: str = "23:30:00"
    schwelle_kwh: float = 2.0
    tag: str = "foxplugs_sonne_morgen"


@dataclass(frozen=True)
class Konfiguration:
    """Alle Instanzen in der Reihenfolge, in der HA sie anhaengt (so laufen gleichzeitige Ausloeser)."""

    fertig: Tuple[Fertigmeldung, ...] = ()
    sperr: Tuple[Sperrbildschirm, ...] = ()
    sonne: Optional[SonneMorgen] = None


_VORLAGE_IN_TEXT = re.compile(r"\{%|\{\{|\{#")


def pruefe_konfiguration(k: Konfiguration) -> List[str]:
    """Was der Kern so nicht nachbilden kann: ein Text der Eingaben mit Vorlage (HA wuerde ihn rechnen, der Kern nimmt ihn roh)."""
    fehler = []

    def texte(name, werte):
        for w in werte:
            if isinstance(w, str) and _VORLAGE_IN_TEXT.search(w):
                fehler.append(f"{name}: Vorlage im Text {w!r}")

    for f in k.fertig:
        texte(f.automation, (f.geraet, f.sprachdienst, f.ansage, f.handy_text, f.ansage_ab, f.ansage_bis, f.ruecknahme_text)
              + tuple(f.handys) + tuple(f.tablets))
    for s in k.sperr:
        texte(s.automation, (s.geraet, s.basis, s.merker, s.symbol, s.titel, s.farbe) + tuple(s.handys))
    if k.sonne is not None:
        so = k.sonne
        texte(so.anbieten, tuple(so.handys) + tuple(x for m in so.maschinen for x in (m.schluessel, m.knopf, m.titel, m.programm, m.name))
              + tuple(x for p in so.personen for x in (p.benutzer, p.name, p.handy)) + tuple(x for g in so.geraete for x in g))
    return fehler


# FOXhomes eigene Einrichtung der Meldungen (0.22.2, 18.12.2026): ein Haushalt ohne die Automationen der Blueprints (jeder ausser dem
# des Betreibers; dort steht die einmal aus ihnen gelesene Einrichtung im eigenen Speicher) bekam keine Fertigmeldung, und jeder Start
# schrieb eine Warnung. Nun richtet FOXhome sie selbst ein: je Geraet von FOXdev eine Fertigmeldung an alle Handys des Haupteintrags
# (ohne Handy keine), mit dem Namen des Geraets im Text und ohne Ansage; Programm und Dauer haengen an, die Kette Waschen -> Trocknen
# meldet wie sonst. Sperrbildschirm und "Sonne morgen" brauchen Merker und Knoepfe, die es nur mit den Automationen gab: die richtet
# FOXhome so nicht ein.
EIGEN_VORSATZ = "foxhome_fertig_"  # der Name einer solchen Fertigmeldung (an der Stelle der Automation): der Vorsatz und der Schluessel


def konfiguration_aus_einrichtung(geraete: Any, handys: Any) -> Konfiguration:
    """Die Einrichtung aus FOXdevs Geraeten ((Schluessel, Name) je Geraet) und den Handys des Haupteintrags (notify-Dienste mit oder ohne
    "notify."): je Geraet eine Fertigmeldung an alle Handys, in der Reihenfolge der Geraete. Ein Geraet ohne Schluessel oder zum zweiten
    Mal faellt weg, ein Handy zum zweiten Mal auch; ohne Handy gibt es keine."""
    ziele: List[str] = []
    for h in handys if isinstance(handys, (list, tuple)) else ():
        name = str(h or "").strip()
        ziel = name if name.startswith("notify.") else f"notify.{name}"
        if name and ziel != "notify." and ziel not in ziele:
            ziele.append(ziel)
    if not ziele:
        return Konfiguration()
    fertig: List[Fertigmeldung] = []
    for eintrag in geraete if isinstance(geraete, (list, tuple)) else ():
        if not isinstance(eintrag, (list, tuple)) or len(eintrag) != 2:
            continue
        schluessel, name = str(eintrag[0] or "").strip(), str(eintrag[1] or "").strip()
        if not schluessel or any(f.geraet == schluessel for f in fertig):
            continue
        fertig.append(Fertigmeldung(automation=EIGEN_VORSATZ + schluessel, geraet=schluessel, handys=tuple(ziele),
                                    handy_text=f"{name or 'Das Gerät'} ist fertig!"))
    return Konfiguration(fertig=tuple(fertig))


# Die Konfiguration als Daten (Stufe 2d der Gliederung, Schritt 7, 09.12.2026): FOXhome haelt die Einrichtung der Meldungen im eigenen
# Speicher (geraete_eigen.EigeneMeldungen, einmal aus HAs Automationen uebernommen). Hin wie dataclasses.asdict, Tupel als Listen (so
# fuehrt sie JSON); zurueck streng nach den Typen der Felder: ein falscher Typ, ein fehlendes Pflichtfeld oder kein Woerterbuch ist ein
# ValueError (dann gilt der Speicher als leer). Ein Feld mit Vorgabe darf fehlen, ein unbekannter Schluessel bleibt unbeachtet (Rueckweg
# von einer neueren Fassung). Die Meldung des Fehlers nennt nur die Stelle, keinen Wert.
def konfiguration_als_daten(k: Konfiguration) -> Dict[str, Any]:
    """Die Konfiguration als Woerterbuch aus Texten, Zahlen, Wahrheitswerten und Listen (fuer HAs Store)."""
    return json.loads(json.dumps(asdict(k)))


def _aus_daten(art: Any, wert: Any, wo: str) -> Any:
    if art in (str, bool, int):
        if type(wert) is not art:  # ein Wahrheitswert ist hier keine Zahl und umgekehrt
            raise ValueError(f"{wo}: {art.__name__} erwartet")
        return wert
    if art is float:
        if type(wert) not in (int, float):
            raise ValueError(f"{wo}: Zahl erwartet")
        return float(wert)
    if is_dataclass(art):
        if not isinstance(wert, dict):
            raise ValueError(f"{wo}: Woerterbuch erwartet")
        typen = get_type_hints(art)
        werte = {}
        for f in fields(art):
            if f.name in wert:
                werte[f.name] = _aus_daten(typen[f.name], wert[f.name], f"{wo}.{f.name}")
            elif f.default is MISSING and f.default_factory is MISSING:
                raise ValueError(f"{wo}.{f.name} fehlt")
        return art(**werte)
    teile = get_args(art)
    if type(None) in teile:  # Optional[...]
        if wert is None:
            return None
        (innen,) = [t for t in teile if t is not type(None)]
        return _aus_daten(innen, wert, wo)
    if get_origin(art) is tuple:
        if not isinstance(wert, (list, tuple)):
            raise ValueError(f"{wo}: Liste erwartet")
        if len(teile) == 2 and teile[1] is ...:  # Tuple[X, ...]
            return tuple(_aus_daten(teile[0], x, f"{wo}[{i}]") for i, x in enumerate(wert))
        if len(wert) != len(teile):
            raise ValueError(f"{wo}: {len(teile)} Werte erwartet")
        return tuple(_aus_daten(t, x, f"{wo}[{i}]") for i, (t, x) in enumerate(zip(teile, wert)))
    raise ValueError(f"{wo}: Typ nicht vorgesehen")


def konfiguration_aus_daten(daten: Any) -> Konfiguration:
    """Zurueck aus konfiguration_als_daten; ValueError, wenn die Daten nicht dazu passen."""
    return _aus_daten(Konfiguration, daten, "konfiguration")


# --------------------------------------------------------------------------------------------------------------
# Eingaben, Zustand, Ergebnis
# --------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Quellen:
    """Was die Automationen lesen, zum Zeitpunkt `jetzt`."""

    jetzt: float
    konfig: Konfiguration = Konfiguration()
    geraete: Any = None  # Attribut "devices" von FOXplugs' Status (die Liste der Geraete); None: Entitaet oder Attribut fehlt
    dosen: Mapping[str, str] = field(default_factory=dict)  # Zustand der Dosen (on/off/unavailable); fehlt eine: "unknown"
    speicherladen: Optional[Mapping[str, Any]] = None  # Attribute der Projektion "Speicherladen" (ueberschuss_ab/_bis/_kwh)
    sonnenuntergaenge: Tuple[float, ...] = ()  # Sonnenuntergaenge (Unix-Sekunden) um jetzt herum, wie HA sie rechnet
    dienste: Optional[frozenset] = None  # vorhandene Dienste "domain.dienst"; None: alle
    url: str = URL  # Ziel beim Tippen auf eine Meldung (data.url): wie die Blueprints; uebernommen setzt 5b URL_FOXHOME (S5)


@dataclass(frozen=True)
class LaufSperr:
    """Der Lauf eines Sperrbildschirms in seiner Wartezeit (entprellen: 3 s, schonfrist: bis die Kennung 60 s alt ist)."""

    ausloeser: str  # start, beginn, nachlauf, ende_fertig, ende_still, neustart
    ausloesung: int  # now().timestamp() | int zur Ausloesung
    phase: str
    bis: float
    alt: str = ""
    alt_zeit: int = 0


@dataclass(frozen=True)
class StandSperr:
    automation: str
    scharf: Tuple[bool, ...] = (False, False, False, False)  # je Vorlagen-Ausloeser: feuert beim naechsten wahr
    lauf: Optional[LaufSperr] = None


@dataclass(frozen=True)
class KnopfAusloesung:
    maschine: str  # Ausloeser-Kennung = die Dose
    zeit: float
    daten: Any  # trigger.event.data
    benutzer: Optional[str]  # trigger.event.context.user_id


@dataclass(frozen=True)
class LaufKnopf:
    ausloesung: KnopfAusloesung
    bis: float
    werte: Tuple[Tuple[str, Any], ...]  # die Variablen aus dem ersten Schritt


@dataclass(frozen=True)
class Zustand:
    merker: Tuple[Tuple[str, str], ...] = ()  # Merker -> Kennung (Merker, die hier fehlen, sind leer)
    zuletzt: Optional[float] = None  # last_triggered von "anbieten" (HA stellt es nach dem Start wieder her)
    sperr: Tuple[StandSperr, ...] = ()
    knopf_lauf: Optional[LaufKnopf] = None
    knopf_schlange: Tuple[KnopfAusloesung, ...] = ()
    abend: Optional[float] = None  # naechste Ausloesung 20:00 (mit Versatz)
    sonne: Optional[float] = None  # naechster Sonnenuntergang + 15 min
    bereit: bool = True  # HA laeuft und die Ausloeser haengen (zwischen Stopp und Start hoeren die Automationen nicht)


@dataclass(frozen=True)
class Ereignis:
    art: str  # wechsel, ereignis, zeit, start, anhaengen, stopp, helfer, zuletzt
    typ: str = ""  # bei "ereignis": der Ereignistyp
    daten: Any = None  # bei "ereignis": event.data
    benutzer: Optional[str] = None  # bei "ereignis": context.user_id
    quelle: str = ""  # bei "helfer": der Merker; bei "zuletzt": egal
    wert: Any = None  # bei "helfer": der neue Wert; bei "zuletzt": Unix-Sekunden oder None


@dataclass(frozen=True)
class Aufruf:
    """Ein Dienstaufruf wie HA ihn macht. `daten` ist service_data als JSON in HAs Reihenfolge (das Ziel wie in HA als
    "entity_id"-Liste am Ende), so wie call_service es zeigt."""

    zeit: float
    automation: str
    domain: str
    dienst: str
    daten: str
    weiter_bei_fehler: bool = True

    @property
    def inhalt(self) -> Dict[str, Any]:
        return json.loads(self.daten)


@dataclass(frozen=True)
class Lauf:
    """Ein Lauf, fuer den HA automation_triggered feuert."""

    zeit: float
    automation: str
    ausloeser: str


@dataclass(frozen=True)
class Ergebnis:
    zustand: Zustand
    aufrufe: Tuple[Aufruf, ...] = ()
    laeufe: Tuple[Lauf, ...] = ()
    spur: Tuple[str, ...] = ()


# --------------------------------------------------------------------------------------------------------------
# Jinja und HA: Werte, Tests, Filter
# --------------------------------------------------------------------------------------------------------------
class _Undef:
    """Jinjas Undefined: falsch, leer, gleich nur sich selbst; ein Attribut davon ist ein Fehler."""

    __slots__ = ()

    def __bool__(self):
        return False

    def __str__(self):
        return ""

    def __repr__(self):
        return "Undefined"

    def __iter__(self):
        return iter(())

    def __len__(self):
        return 0

    def __eq__(self, anderes):
        return isinstance(anderes, _Undef)

    def __ne__(self, anderes):
        return not isinstance(anderes, _Undef)

    def __hash__(self):
        return 0


UNDEF = _Undef()


class Vorlagenfehler(Exception):
    """Eine Vorlage wirft in HA (TemplateError)."""


class _Halt(Exception):
    """Der Lauf endet (stop, Fehler in einer Variablen, fehlender Dienst)."""


_IST_ZAHLTEXT = re.compile(r"^[+-]?(?!0\d)\d*(?:\.\d*)?$")


def wie_ha(text: str) -> Any:
    """Wie HA einen gerechneten Text zurueckliest (homeassistant.helpers.template._parse_result, HA 2026.10)."""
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


def _txt(x: Any) -> str:
    """Wie Jinja einen Wert in Text setzt ({{ x }}): Undefiniert gibt nichts."""
    return "" if isinstance(x, _Undef) else str(x)


def _v(x: Any) -> Any:
    """Eine Vorlage aus einem Ausdruck ({{ x }}): HA rechnet Text, streift ihn und liest ihn zurueck."""
    return wie_ha(_txt(x).strip())


def _vt(text: str) -> Any:
    """Eine Vorlage, deren Text schon zusammengesetzt ist."""
    return wie_ha(text.strip())


def _bed(x: Any) -> bool:
    """Eine Bedingung aus einer Vorlage: wahr nur, wenn ihr Text "true" ist (condition.async_template)."""
    return _txt(x).strip().lower() == "true"


def _als_bool(x: Any) -> bool:
    """result_as_boolean (Vorlagen-Ausloeser): wahr/1/yes/on/enable, Zahlen ungleich 0; alles andere falsch."""
    if x is None:
        return False
    if isinstance(x, bool):
        return x
    if isinstance(x, str):
        t = x.lower().strip()
        return t in ("1", "true", "yes", "on", "enable")
    if isinstance(x, Number):
        return x != 0
    return False


def _ga(obj: Any, name: str) -> Any:
    """`obj.name` in Jinja (Sandbox): bei einem Woerterbuch der Eintrag, sonst Undefiniert; ein Attribut von Undefiniert wirft."""
    if isinstance(obj, _Undef):
        raise Vorlagenfehler(f"'{name}' von undefiniert")
    if isinstance(obj, dict):
        return obj[name] if name in obj else UNDEF
    return UNDEF


def _gi(obj: Any, schluessel: Any) -> Any:
    """`obj[schluessel]` in Jinja."""
    if isinstance(obj, _Undef):
        raise Vorlagenfehler("Eintrag von undefiniert")
    try:
        return obj[schluessel]
    except (TypeError, LookupError):
        return UNDEF


def _default(x: Any, ersatz: Any, leer: bool = False) -> Any:
    if isinstance(x, _Undef) or (leer and not x):
        return ersatz
    return x


def _ist_zahl(x: Any) -> bool:
    """Jinjas `is number` (auch True/False)."""
    return isinstance(x, Number)


def _ist_abbildung(x: Any) -> bool:
    return isinstance(x, Mapping)


def _iter(x: Any):
    if isinstance(x, _Undef):
        return iter(())
    if isinstance(x, (list, tuple, str, dict, set, frozenset)):
        return iter(x)
    raise Vorlagenfehler(f"nicht durchlaufbar: {type(x).__name__}")


def _in(x: Any, folge: Any) -> bool:
    """Jinjas `x in folge`."""
    try:
        return x in folge
    except TypeError as fehler:
        raise Vorlagenfehler(str(fehler)) from fehler


def _erstes(folge: Any, feld: str, wert: Any) -> Any:
    """`folge | selectattr(feld, 'eq', wert) | list | first`."""
    if not folge:
        return UNDEF
    for x in _iter(folge):
        if isinstance(x, _Undef):
            raise Vorlagenfehler("Eintrag von undefiniert")
        y = _gi(x, feld)
        if y == wert:
            return x
    return UNDEF


_FEHLT = object()


def _jint(x: Any, ersatz: Any = _FEHLT) -> Any:
    """HAs Filter `int` (jinja do_int): Text als ganze Zahl, sonst ueber float; ohne Ersatz wirft er."""
    if isinstance(x, _Undef):
        raise Vorlagenfehler("int von undefiniert")
    try:
        return int(x, 10) if isinstance(x, str) else int(x)
    except (TypeError, ValueError):
        try:
            return int(float(x))
        except (TypeError, ValueError, OverflowError):
            if ersatz is _FEHLT:
                raise Vorlagenfehler(f"int ohne Ersatz: {x!r}")
            return ersatz


def _jfloat(x: Any, ersatz: Any = _FEHLT) -> Any:
    if isinstance(x, _Undef):
        raise Vorlagenfehler("float von undefiniert")
    try:
        return float(x)
    except (TypeError, ValueError):
        if ersatz is _FEHLT:
            raise Vorlagenfehler(f"float ohne Ersatz: {x!r}")
        return ersatz


def _jround(x: Any, stellen: int = 0) -> Any:
    """HAs `round` (forgiving_round): bei 0 Stellen eine ganze Zahl, sonst immer float; wirft ohne Ersatz."""
    if isinstance(x, _Undef):
        raise Vorlagenfehler("round von undefiniert")
    try:
        r = round(float(x), stellen)
    except (TypeError, ValueError):
        raise Vorlagenfehler(f"round ohne Ersatz: {x!r}")
    return int(r) if stellen == 0 else r


def _as_ts(x: Any, ersatz: Any = _FEHLT) -> Any:
    """HAs `as_timestamp(x, ersatz)`."""
    try:
        if isinstance(x, datetime):
            return x.timestamp()
        return U.as_timestamp(_txt(x))
    except (ValueError, TypeError):
        if ersatz is _FEHLT:
            raise Vorlagenfehler(f"as_timestamp ohne Ersatz: {x!r}")
        return ersatz


def _ts_text(x: Any, fmt: str) -> str:
    """HAs `timestamp_custom(fmt)` in Ortszeit; wirft ohne Ersatz."""
    try:
        return datetime.fromtimestamp(x, timezone.utc).astimezone(ZONE).strftime(fmt)
    except (ValueError, TypeError, OverflowError, OSError):
        raise Vorlagenfehler(f"timestamp_custom ohne Ersatz: {x!r}")


def _jetzt(t: float) -> datetime:
    """`now()`: Ortszeit mit Mikrosekunden (HA rechnet as_timestamp(now()) aus diesem Wert)."""
    return datetime.fromtimestamp(t, ZONE)


def _uhrzeit(text: str) -> dtime:
    """dt_util.parse_time wie today_at und die Zeitbedingung sie lesen."""
    teile = str(text).split(":")
    if len(teile) < 2:
        raise Vorlagenfehler(f"keine Uhrzeit: {text!r}")
    try:
        return dtime(int(teile[0]), int(teile[1]), int(teile[2]) if len(teile) > 2 else 0)
    except ValueError as fehler:
        raise Vorlagenfehler(f"keine Uhrzeit: {text!r}") from fehler


def _heute_um(jetzt: datetime, text: str) -> datetime:
    """`today_at(text)`."""
    return datetime.combine(jetzt.date(), _uhrzeit(text), ZONE)


def _zeitbedingung(jetzt: datetime, ab: str, bis: str) -> bool:
    """`condition: time` mit after/before (ueber Mitternacht umgekehrt)."""
    a, b, n = _uhrzeit(ab), _uhrzeit(bis), jetzt.time()
    if a < b:
        return a <= n < b
    return not (b <= n < a)


def _json(wert: Any) -> str:
    return json.dumps(wert, ensure_ascii=False, separators=(",", ":"))


def _treffer(muster: str, wert: Any) -> bool:
    """HAs Test `is match`: re.match ab dem Anfang, der Wert als Text."""
    try:
        return re.match(muster, wert if isinstance(wert, str) else str(wert)) is not None
    except re.error as fehler:
        raise Vorlagenfehler(str(fehler)) from fehler


def _dienstname(x: Any) -> Tuple[str, str]:
    """`action: "{{ repeat.item }}"`: gerechnet, klein geschrieben, "domain.dienst" (sonst ein HomeAssistantError)."""
    t = _txt(x).lower()
    if re.fullmatch(r"(?!.+__)(?!_)[\da-z_]+(?<!_)\.(?!_)[\da-z_]+(?<!_)", t) is None:
        raise Vorlagenfehler(f"kein Dienst: {x!r}")
    d, _, s = t.partition(".")
    return d, s


# --------------------------------------------------------------------------------------------------------------
# Arbeitsstand eines Schritts
# --------------------------------------------------------------------------------------------------------------
class _Arbeit:
    def __init__(self, z: Zustand, q: Quellen):
        self.z = z
        self.q = q
        self.aufrufe: List[Aufruf] = []
        self.laeufe: List[Lauf] = []
        self.spur: List[str] = []

    @property
    def jetzt(self) -> float:
        return self.q.jetzt

    def notiere(self, text: str) -> None:
        self.spur.append(f"{_jetzt(self.jetzt).strftime('%d.%m. %H:%M:%S')} {text}")

    def lauf(self, automation: str, ausloeser: str) -> None:
        self.laeufe.append(Lauf(self.jetzt, automation, ausloeser))

    def ruf(self, automation: str, domain: str, dienst: str, daten: Callable[[], Dict[str, Any]], weiter: bool = True,
            ziel: Optional[List[str]] = None) -> bool:
        """Ein Dienstschritt: die Daten rechnen (ein Fehler darin ueberspringt mit continue_on_error nur diesen Aufruf und beendet
        sonst den Lauf), fehlt der Dienst, endet der Lauf auch mit continue_on_error. Gibt zurueck, ob HA ihn aufgerufen hat."""
        try:
            d = daten()
        except Vorlagenfehler as fehler:
            if weiter:
                self.notiere(f"{automation}: Aufruf {domain}.{dienst} uebersprungen ({fehler})")
                return False
            raise _Halt(str(fehler)) from fehler
        if self.q.dienste is not None and f"{domain}.{dienst}" not in self.q.dienste:
            raise _Halt(f"Dienst {domain}.{dienst} fehlt")
        if domain == "notify" and (d.get("message") is None or ("title" in d and d["title"] is None)):
            raise _Halt("Meldung ohne Text (das Schema von notify weist sie ab, der Lauf endet)")
        if ziel is not None:
            d = dict(d)
            d["entity_id"] = list(ziel)
        self.aufrufe.append(Aufruf(self.jetzt, automation, domain, dienst, _json(d), weiter))
        return True

    def melde(self, automation: str, handy: Any, daten: Callable[[], Dict[str, Any]]) -> None:
        """`action: "{{ repeat.item }}"` mit continue_on_error: ein ungueltiger Dienstname ueberspringt den Aufruf."""
        try:
            domain, dienst = _dienstname(_v(handy))
        except Vorlagenfehler as fehler:
            self.notiere(f"{automation}: Meldung an {handy!r} uebersprungen ({fehler})")
            return
        self.ruf(automation, domain, dienst, daten)

    def merker(self, name: str) -> str:
        for n, w in self.z.merker:
            if n == name:
                return w
        return ""

    def merker_setzen(self, name: str, wert: str) -> None:
        rest = tuple((n, w) for n, w in self.z.merker if n != name)
        self.z = replace(self.z, merker=rest + ((name, wert),))


def _stand(z: Zustand, automation: str) -> StandSperr:
    for s in z.sperr:
        if s.automation == automation:
            return s
    return StandSperr(automation)


def _mit_stand(w: _Arbeit, s: StandSperr) -> None:
    """Den Stand einer Instanz ersetzen, an seiner Stelle (die Reihenfolge ordnet gleichzeitige Termine)."""
    if any(x.automation == s.automation for x in w.z.sperr):
        w.z = replace(w.z, sperr=tuple(s if x.automation == s.automation else x for x in w.z.sperr))
    else:
        w.z = replace(w.z, sperr=w.z.sperr + (s,))


# --------------------------------------------------------------------------------------------------------------
# FOXplugs' Status lesen
# --------------------------------------------------------------------------------------------------------------
def _geraet(q: Quellen, schluessel: str) -> Any:
    """`(state_attr('sensor.foxplugs_status','devices') or []) | selectattr('device_key','eq', schluessel) | list | first`."""
    return _erstes(q.geraete or [], "device_key", schluessel)


def _dose(q: Quellen, schluessel: str) -> str:
    """`states(schluessel)`: fehlt die Entitaet, ist es 'unknown'."""
    return q.dosen.get(schluessel, "unknown") if isinstance(q.dosen, Mapping) else "unknown"


def _frei(g: Any) -> bool:
    """`g is mapping and g.state == 'idle' and g.lage.laeuft_seit is none and g.lage.start_geplant is none` (Sonne morgen)."""
    if not _ist_abbildung(g):
        return False
    if not (_ga(g, "state") == "idle"):
        return False
    lage = _ga(g, "lage")
    if not (_ga(lage, "laeuft_seit") is None):
        return False
    return _ga(lage, "start_geplant") is None


# --------------------------------------------------------------------------------------------------------------
# Fertigmeldung (Blueprint FOXplugs - Fertigmeldung, Stand 28.09.2026)
# --------------------------------------------------------------------------------------------------------------
def _fertig_lauf(w: _Arbeit, f: Fertigmeldung, ausloeser: str, daten: Any) -> None:
    """Ein Lauf in einem Zug (keine Wartezeit). queued, max 10: die Laeufe kommen in der Reihenfolge ihrer Ereignisse."""
    aut = f.automation
    w.lauf(aut, ausloeser)
    try:
        _fertig_aktionen(w, f, ausloeser, daten)
    except (_Halt, Vorlagenfehler) as fehler:
        w.notiere(f"{aut}: Lauf beendet ({fehler})")


def _fertig_aktionen(w: _Arbeit, f: Fertigmeldung, ausloeser: str, daten: Any) -> None:
    aut, jetzt = f.automation, _jetzt(w.jetzt)
    geraet = f.geraet
    handys = list(f.handys)
    objekt_text = _txt(geraet).split(".")[-1]
    tag = _vt("foxplugs_fertig_" + objekt_text)
    objekt = _vt(objekt_text)
    kette_tag = _vt("foxplugs_trocknen_" + objekt_text)
    d = _v(daten)
    ruecknahme = _v(ausloeser == "frueh" and not _default(_ga(d, "erkannt"), True))
    schon_gemeldet = _v(ausloeser == "fertig" and _default(_ga(d, "frueh_gemeldet"), False))
    if ausloeser in ("frueh", "fertig") and f.programm_anhaengen and _ga(d, "programm_name"):
        zusatz = _vt(f" ({_txt(_ga(d, 'programm_name'))}, {_txt(_jint(_jround(_ga(d, 'dauer_min'), 0)))} min)")
    else:
        zusatz = _vt("")
    kette_folgt = _v(ausloeser in ("frueh", "fertig") and (_default(_ga(d, "trocknen"), None) is not None
                                                          or _default(_ga(d, "naechste_ladung"), None) is not None))
    leise = _v(not (_heute_um(jetzt, f.ansage_ab) <= jetzt < _heute_um(jetzt, f.ansage_bis)))

    if _bed(ausloeser == "kette"):
        _fertig_kette(w, f, daten, objekt, kette_tag, leise, handys)
    elif _bed(ausloeser == "knopf"):
        aktion = _default(_ga(d, "action"), "")
        if _bed(_in(aktion, ["FOXPLUGS_NICHT_TROCKNEN_" + _txt(objekt), "FOXPLUGS_DANACH_TROCKNEN_" + _txt(objekt)])):
            w.notiere(f"{aut}: Knopf {aktion} an FOXplugs")
            w.ruf(aut, "foxcore", "foxplugs_befehl", lambda: {
                "device_key": _v(geraet),
                "befehl": _v("nicht_trocknen" if _txt(aktion).startswith("FOXPLUGS_NICHT_TROCKNEN_") else "trocknen")})
    elif _bed(ruecknahme):
        w.notiere(f"{aut}: Ruecknahme")
        for h in handys:
            w.melde(aut, h, lambda: {"message": _v(f.ruecknahme_text if f.ruecknahme_text else "clear_notification"),
                                     "data": {"tag": _v(tag)}})
    elif _bed(not schon_gemeldet):
        # parallel: zuerst die Ansage (ihr Aufruf kommt vor den Meldungen), dann die Handys
        if _zeitbedingung(jetzt, f.ansage_ab, f.ansage_bis) and _bed(len(f.tablets) > 0):
            w.ruf(aut, "tts", "speak", lambda: {"cache": True, "media_player_entity_id": list(f.tablets), "message": f.ansage},
                  ziel=[f.sprachdienst])
        if _bed(not kette_folgt):
            w.notiere(f"{aut}: {ausloeser} gemeldet")
            for h in handys:
                w.melde(aut, h, lambda: {"message": _vt(_txt(f.handy_text) + (f" {_txt(zusatz)}" if zusatz else "")),
                                         "data": {"tag": _v(tag)}})
        else:
            w.notiere(f"{aut}: {ausloeser} nur angesagt (die Kette meldet)")


def _fertig_kette(w: _Arbeit, f: Fertigmeldung, daten: Any, objekt: Any, kette_tag: Any, leise: Any, handys: List[str]) -> None:
    """Stufe 2 (28.09.2026): die Kette "danach trocknen", ein tag je Waschmaschine, beide Handys, nachts leise."""
    aut = f.automation
    k = _v(daten)
    art = _ga(k, "art")
    prog = _v(_ga(k, "programm_name") or _ga(k, "programm_id") or "Trockner")

    def uhr(feld):
        x = _ga(k, feld)
        return _vt(_ts_text(_as_ts(x), "%H:%M") if x else "")

    bis, nass, start, ende = uhr("strom_bis"), uhr("nass_seit"), uhr("trockner_start"), uhr("trockner_ende")
    raeumen = _v(_in(art, ["beendet", "zurueck"]) or (art == "verbraucht" and _ga(k, "war_dran")))
    name = _txt(_ga(k, "name"))
    if art == "umladen" and _ga(k, "anlass") == "trocknerende":
        titel = "Trockner fertig"
    elif _in(art, ["umladen", "wartet"]):
        titel = f"{name} fertig"
    elif art == "verfallen":
        titel = f"{name}-Wäsche nass"
    else:
        titel = f"{name}-Wäsche"
    titel = _vt(titel)
    if art == "umladen" and _ga(k, "anlass") == "trocknerende":
        text = f"{name}-Wäsche rein ({_txt(prog)})" + (f" – Strom bis {_txt(bis)}" if bis else "") + "."
    elif art == "umladen":
        text = f"Ab in den Trockner ({_txt(prog)})" + (f" – er hat Strom bis {_txt(bis)}" if bis else "") + "."
    elif art == "wartet":
        text = ("Der Trockner ist noch belegt" + (f" (fertig ca. {_txt(ende)})" if ende else "")
                + f" – die Wäsche ist danach dran ({_txt(prog)}).")
    elif art == "verbraucht":
        mit = _ga(k, "mit")
        mit_text = (", zusammen mit " + ", ".join(_txt(x) for x in _iter(mit))) if mit else ""
        text = f"FOXplugs zählt sie als mit im Trockner (Start {_txt(start)}{mit_text}). Falls nicht: Danach trocknen."
    elif art == "verfallen":
        text = f"Nass seit {_txt(nass)} – der Trockner hatte {_txt(_jint(_ga(k, 'frist_min')))} min Strom und ist wieder aus."
    else:
        text = ""
    text = _vt(text)
    if _in(art, ["umladen", "wartet"]):
        knopf = _vt('[{"action": "FOXPLUGS_NICHT_TROCKNEN_' + _txt(objekt) + '", "title": "Nicht trocknen"}]')
    elif art == "verbraucht":
        knopf = _vt('[{"action": "FOXPLUGS_DANACH_TROCKNEN_' + _txt(objekt) + '", "title": "Danach trocknen"}]')
    else:
        knopf = _vt("[]")
    w.notiere(f"{aut}: Kette {art}" + (" raeumen" if _bed(raeumen) else ""))
    for h in handys:
        if _bed(raeumen):
            w.melde(aut, h, lambda: {"message": "clear_notification", "data": {"tag": _v(kette_tag)}})
        else:
            w.melde(aut, h, lambda: {"title": _v(titel), "message": _v(text), "data": {
                "tag": _v(kette_tag), "group": GRUPPE, "url": w.q.url, "actions": _v(knopf),
                "push": {"interruption-level": _v("passive" if (leise or art == "verbraucht") else "active")}}})


def _fertig_ereignis(w: _Arbeit, typ: str, daten: Any) -> None:
    ausloeser = {EREIGNIS_FRUEH: "frueh", EREIGNIS_FERTIG: "fertig", EREIGNIS_KETTE: "kette", KNOPF_EREIGNIS: "knopf"}.get(typ)
    if ausloeser is None:
        return
    for f in w.q.konfig.fertig:
        if ausloeser != "knopf" and not (_ist_abbildung(daten) and "device_key" in daten and daten["device_key"] == f.geraet):
            continue
        _fertig_lauf(w, f, ausloeser, daten)


# --------------------------------------------------------------------------------------------------------------
# Fortschritt auf dem Sperrbildschirm (Blueprint, Stand 19.09.2026, Instanzen seit 23.09.2026)
# --------------------------------------------------------------------------------------------------------------
def _vorlage_wert(q: Quellen, s: Sperrbildschirm, art: str) -> bool:
    """Ein Vorlagen-Ausloeser: der gerechnete Wert als Wahrheitswert (wirft wie HA)."""
    g = _geraet(q, s.geraet)
    if not _ist_abbildung(g):
        return False
    lage = _ga(g, "lage")
    if not _ist_abbildung(lage):
        return False
    seit = _ga(lage, "laeuft_seit")
    if art == "start":
        x = seit is not None or _ga(lage, "zustand") == "laeuft"
    elif art == "beginn":
        x = seit is not None
    elif art == "nachlauf":
        x = seit is not None and _ga(lage, "nachlauf")
    else:
        x = seit is None and _ga(lage, "zustand") != "laeuft"
    return _als_bool(_v(x))


def _sperr_scharf_machen(w: _Arbeit, s: Sperrbildschirm) -> None:
    """Beim Anhaengen: scharf ist, was gerade falsch ist (ein Fehler laesst ihn unscharf)."""
    scharf = []
    for art in VORLAGEN:
        try:
            scharf.append(not _vorlage_wert(w.q, s, art))
        except Vorlagenfehler:
            scharf.append(False)
    _mit_stand(w, replace(_stand(w.z, s.automation), scharf=tuple(scharf)))


def _sperr_wechsel(w: _Arbeit, s: Sperrbildschirm) -> None:
    """FOXplugs' Status hat sich geaendert: die vier Vorlagen in ihrer Reihenfolge, je Flanke falsch -> wahr ein Ausloeser."""
    for i, art in enumerate(VORLAGEN):
        try:
            wert = _vorlage_wert(w.q, s, art)
        except Vorlagenfehler as fehler:
            w.notiere(f"{s.automation}: Vorlage {art} wirft ({fehler})")
            continue
        st = _stand(w.z, s.automation)
        scharf = list(st.scharf)
        if not wert:
            scharf[i] = True
            _mit_stand(w, replace(st, scharf=tuple(scharf)))
            continue
        if not scharf[i]:
            continue
        scharf[i] = False
        _mit_stand(w, replace(st, scharf=tuple(scharf)))
        _sperr_ausloesen(w, s, art)


def _sperr_ausloesen(w: _Arbeit, s: Sperrbildschirm, ausloeser: str) -> None:
    """mode restart: ein neuer Ausloeser beendet den laufenden Lauf; `ausloesung` rechnet HA zur Ausloesung (vor dem Entprellen)."""
    st = _stand(w.z, s.automation)
    ausloesung = int(_jetzt(w.jetzt).timestamp())
    if st.lauf is not None:
        w.notiere(f"{s.automation}: {ausloeser} beendet den Lauf von {st.lauf.ausloeser}")
    w.lauf(s.automation, ausloeser)
    _mit_stand(w, replace(st, lauf=LaufSperr(ausloeser, ausloesung, "entprellen", w.jetzt + ENTPRELLEN_S + SPAET)))


def _sperr_weiter(w: _Arbeit, s: Sperrbildschirm) -> None:
    """Die Wartezeit des Laufs ist um."""
    st = _stand(w.z, s.automation)
    lauf = st.lauf
    if lauf is None:
        return
    try:
        if lauf.phase == "entprellen":
            merker_wert = _v(w.merker(s.merker))
            alt = _v(merker_wert if _treffer(s.basis + "_[0-9]+$", merker_wert) else "")
            alt_zeit = _v(_jint(_txt(alt)[len(s.basis) + 1:], 0))
            a = int(_jetzt(w.jetzt).timestamp()) - alt_zeit
            warte = _v(SCHONFRIST_S - a if (alt != "" and a >= 0 and a < SCHONFRIST_S) else 0)
            if warte:
                _mit_stand(w, replace(st, lauf=replace(lauf, phase="schonfrist", bis=w.jetzt + warte + SPAET, alt=alt,
                                                       alt_zeit=alt_zeit)))
                w.notiere(f"{s.automation}: Schonfrist {warte} s fuer {alt}")
                return
            lauf = replace(lauf, alt=alt, alt_zeit=alt_zeit)
        _mit_stand(w, replace(st, lauf=None))
        _sperr_aktionen(w, s, lauf)
    except (_Halt, Vorlagenfehler) as fehler:
        _mit_stand(w, replace(_stand(w.z, s.automation), lauf=None))
        w.notiere(f"{s.automation}: Lauf beendet ({fehler})")


def _spanne(prog: Any) -> str:
    vm, bm = _ga(prog, "gelernt_von_min"), _ga(prog, "gelernt_bis_min")
    if _ist_zahl(vm) and _ist_zahl(bm):
        v, b = _jint(_jround(vm, 0)), _jint(_jround(bm, 0))
        z = _jint(_default(_ga(prog, "gelernte_zyklen"), 0))
        return ("ca. " + (_txt(v) if v == b else f"{_txt(v)}–{_txt(b)}") + " min ("
                + ("1 Lauf" if z == 1 else f"{_txt(z)} Läufe") + ")")
    dv, db = _ga(prog, "dauer_min_von"), _ga(prog, "dauer_min_bis")
    if _ist_zahl(dv) and _ist_zahl(db):
        if dv == db:
            return f"ca. {_txt(_jint(dv))} min laut Programm"
        return f"ca. {_txt(_jint(dv))}–{_txt(_jint(db))} min laut Programm"
    return "Dauer unbekannt"


def _sperr_aktionen(w: _Arbeit, s: Sperrbildschirm, lauf: LaufSperr) -> None:
    aut, trig, jetzt = s.automation, lauf.ausloeser, _jetzt(w.jetzt)
    alt, alt_zeit, ausloesung = lauf.alt, lauf.alt_zeit, lauf.ausloesung
    g0 = _geraet(w.q, s.geraet)
    g = _v(g0 if _ist_abbildung(g0) else {})
    lage0 = _ga(g, "lage")
    l = _v(lage0 if (not isinstance(lage0, _Undef) and _ist_abbildung(lage0)) else {})
    seit0 = _ga(l, "laeuft_seit")
    beginn_bekannt = _v(not isinstance(seit0, _Undef) and seit0 is not None)
    laeuft = _v(beginn_bekannt or _default(_ga(l, "zustand"), "") == "laeuft")
    p0 = _erstes(_default(_ga(g, "programme"), []), "id", _default(_ga(l, "programm_id"), ""))
    prog = _v(p0 if _ist_abbildung(p0) else {})
    programmdauer = _v(_in(_default(_ga(l, "dauer_quelle"), ""), ["programm", "hand"]))
    nachlauf = _v(beginn_bekannt and programmdauer and _default(_ga(l, "nachlauf"), False))
    spanne = _vt(_spanne(prog))
    ende0 = _ga(l, "ende_erwartet")
    countdown = _v(laeuft and beginn_bekannt and programmdauer and not nachlauf and ende0 is not None
                   and _as_ts(ende0, 0) > _as_ts(jetzt))
    seit = _v(_ts_text(_as_ts(seit0, 0), "%H:%M") if (beginn_bekannt and _as_ts(seit0, 0) > 0) else "")
    if nachlauf:
        zeile = "Nachlauf – Ende noch nicht erkannt"
    elif _ga(l, "programm_name"):
        zeile = _txt(_ga(l, "programm_name"))
    elif not beginn_bekannt:
        zeile = _txt(_default(_ga(l, "stufe_text"), "läuft", True))
    else:
        zeile = "läuft"
    zeile = _vt(zeile)
    kopf = _v(s.titel if s.titel else _default(_ga(g, "name"), "FOXplugs"))
    beginn_zeit = _v(_jint(_as_ts(seit0, 0)) if beginn_bekannt else 0)
    alt_gilt = _v(alt != "" and trig != "start" and alt_zeit <= ausloesung and alt_zeit > ausloesung - KARTE_MAX_S
                  and (not beginn_bekannt or (beginn_zeit > 0 and alt_zeit >= beginn_zeit - BEGINN_SPIEL_S)))
    neu = _vt(_txt(s.basis) + "_" + _txt(ausloesung))
    kennung = _v(alt if alt_gilt else neu)

    if _bed(laeuft and (_in(trig, ["start", "beginn", "neustart"]) or (trig == "nachlauf" and nachlauf))):
        if _bed(not alt_gilt):
            if _bed(alt != "" and alt != neu):
                for h in s.handys:
                    w.melde(aut, h, lambda: {"message": "clear_notification", "data": {"tag": _v(alt)}})
            _merker_setzen(w, s, _v(neu))
            if _bed(w.merker(s.merker) != neu):
                raise _Halt("Der Merker hält die neue Kennung nicht – ohne Merker keine Karte.")
        w.notiere(f"{aut}: Karte {kennung} ({trig}, {'Uhr' if _bed(countdown) else 'ohne Uhr'}, {zeile})")
        for h in s.handys:
            if _bed(countdown):
                w.melde(aut, h, lambda: {"title": _v(kopf), "message": _v(zeile), "data": {
                    "tag": _v(kennung), "live_update": True, "chronometer": True, "when": _v(_jint(_as_ts(ende0))),
                    "critical_text": _v(spanne), "notification_icon": _v(s.symbol), "notification_icon_color": _v(s.farbe),
                    "url": w.q.url}})
            else:
                w.melde(aut, h, lambda: {"title": _v(kopf), "message": _vt(_txt(zeile) + (f" – seit {_txt(seit)}" if seit else "")),
                                         "data": {"tag": _v(kennung), "live_update": True,
                                                  "critical_text": _vt("Nachlauf" if nachlauf else _txt(spanne)),
                                                  "notification_icon": _v(s.symbol), "notification_icon_color": _v(s.farbe),
                                                  "url": w.q.url}})
    elif _bed((_in(trig, ["ende_fertig", "ende_still"]) or (trig == "neustart" and not laeuft)) and alt != ""):
        w.notiere(f"{aut}: Karte {alt} weg ({trig})")
        for h in s.handys:
            w.melde(aut, h, lambda: {"message": "clear_notification", "data": {"tag": _v(alt)}})
        _merker_setzen(w, s, "")


def _merker_setzen(w: _Arbeit, s: Sperrbildschirm, wert: Any) -> None:
    """input_text.set_value (ohne continue_on_error): ueber der Laenge warnt HA nur, der Merker bleibt."""
    w.ruf(s.automation, "input_text", "set_value", lambda: {"value": wert}, weiter=False, ziel=[s.merker])
    text = wert if isinstance(wert, str) else str(wert)
    if s.merker_min <= len(text) <= s.merker_max:
        w.merker_setzen(s.merker, text)
    else:
        w.notiere(f"{s.automation}: Merker haelt {len(text)} Zeichen nicht (hoechstens {s.merker_max})")


# --------------------------------------------------------------------------------------------------------------
# Sonne morgen: anbieten (20:00 oder Sonnenuntergang + 15 min) und Knopf
# --------------------------------------------------------------------------------------------------------------
def _naechster_abend(ab: float, um: str, jetzt: float) -> float:
    """time-Ausloeser (find_next_time_expression_time): die erste Uhrzeit `um` (Ortszeit) ab `ab` auf die Sekunde, mit dem
    Versatz des Lauschers; liegt sie schon hinter jetzt (Anhaengen in derselben Sekunde), laeuft sie sofort."""
    t = _jetzt(ab).replace(microsecond=0)
    u = _uhrzeit(um)
    for tage in range(0, 3):
        kandidat = datetime.combine((t + timedelta(days=tage)).date(), u, ZONE)
        if kandidat >= t:
            return max(kandidat.timestamp() + UHR_VERSATZ, jetzt) + SPAET
    return datetime.combine((t + timedelta(days=3)).date(), u, ZONE).timestamp() + UHR_VERSATZ + SPAET


def _naechste_sonne(q: Quellen, nach_s: float) -> Optional[float]:
    """sun-Ausloeser: der naechste Sonnenuntergang + Versatz nach jetzt (get_astral_event_next)."""
    kandidaten = [s + nach_s for s in q.sonnenuntergaenge if s + nach_s > q.jetzt]
    return min(kandidaten) + SPAET if kandidaten else None


def _anbieten_ausloesen(w: _Arbeit, so: SonneMorgen, ausloeser: str) -> None:
    aut, jetzt = so.anbieten, _jetzt(w.jetzt)
    try:
        bestanden = _anbieten_bedingungen(w, so, jetzt)
    except Vorlagenfehler as fehler:
        w.notiere(f"{aut}: Bedingung wirft ({fehler})")
        bestanden = False
    if not bestanden:
        return
    w.lauf(aut, ausloeser)
    w.z = replace(w.z, zuletzt=w.jetzt)  # last_triggered, auch wenn der Lauf danach scheitert
    try:
        _anbieten_aktionen(w, so)
    except (_Halt, Vorlagenfehler) as fehler:
        w.notiere(f"{aut}: Lauf beendet ({fehler})")


def _speicher(q: Quellen, name: str) -> Any:
    """`state_attr('sensor.foxcore_foxdure_speicherladen', name)`: None, wenn Entitaet oder Attribut fehlt."""
    s = q.speicherladen
    return s.get(name) if isinstance(s, Mapping) else None


def _anbieten_bedingungen(w: _Arbeit, so: SonneMorgen, jetzt: datetime) -> bool:
    """Alle muessen gelten; wirft eine, gilt der Lauf als nicht bestanden."""
    fehler = None
    pruefungen = (
        lambda: _zeitbedingung(jetzt, so.fenster_ab, so.fenster_bis),
        # hoechstens einmal je Abend, ohne Hilfsentitaet
        lambda: _bed(w.z.zuletzt is None
                     or datetime.fromtimestamp(w.z.zuletzt, timezone.utc).astimezone(ZONE).date() != jetzt.date()),
        # das Fenster muss morgen liegen
        lambda: _bed(_speicher(w.q, "ueberschuss_ab") is not None
                     and _ts_text(_as_ts(_speicher(w.q, "ueberschuss_ab"), 0), "%Y-%m-%d") == (jetzt + timedelta(days=1)).strftime("%Y-%m-%d")),
        # Schwelle 2 kWh (18.09.)
        lambda: _bed(_jfloat(_speicher(w.q, "ueberschuss_kwh"), 0) >= so.schwelle_kwh),
        # mindestens eine Maschine frei
        lambda: _bed(sum(1 for m in so.maschinen if _frei(_geraet(w.q, m.schluessel))) > 0),
    )
    for p in pruefungen:
        try:
            if p() is False:
                return False
        except Vorlagenfehler as f:
            fehler = f
    if fehler is not None:
        raise fehler
    return True


def _anbieten_aktionen(w: _Arbeit, so: SonneMorgen) -> None:
    aut = so.anbieten
    ab = _vt(_ts_text(_as_ts(_speicher(w.q, "ueberschuss_ab")), "%H:%M"))
    bis = _vt(_ts_text(_as_ts(_speicher(w.q, "ueberschuss_bis")), "%H:%M"))
    kwh = _v(_jround(_jfloat(_speicher(w.q, "ueberschuss_kwh"), 0), 1))
    a = [{"action": m.knopf, "title": m.titel, "authenticationRequired": True}
         for m in so.maschinen if _frei(_geraet(w.q, m.schluessel))]
    knoepfe = _v(a + [{"action": "FOXPLUGS_SONNE_NEIN", "title": "Heute nicht", "destructive": True}])
    w.notiere(f"{aut}: Frage {kwh} kWh {ab}-{bis}, {len(a)} Maschinen")
    for h in so.handys:
        w.melde(aut, h, lambda: {
            "title": _vt("Morgen Sonne: " + _txt(kwh).replace(".", ",") + " kWh Ueberschuss"),
            "message": _vt(f"Zwischen {_txt(ab)} und {_txt(bis)} kommt mehr Sonne, als das Haus braucht. Heute Abend einfuellen? "
                           "Druecke den Knopf, wenn du an der Maschine stehst: das Programm wird gewaehlt und die Dose hat 10 "
                           "Minuten Strom. Du startest, FOXplugs haelt den Lauf und legt ihn morgen in die Sonne."),
            "data": {"tag": so.tag, "group": GRUPPE, "url": w.q.url, "actions": _v(knoepfe)}})


def _knopf_ereignis(w: _Arbeit, daten: Any, benutzer: Optional[str]) -> None:
    so = w.q.konfig.sonne
    if so is None or not _ist_abbildung(daten) or "action" not in daten:
        return
    for m in so.maschinen:
        if daten["action"] == m.knopf:
            _knopf_ausloesen(w, so, KnopfAusloesung(m.schluessel, w.jetzt, daten, benutzer))
            return


def _knopf_ausloesen(w: _Arbeit, so: SonneMorgen, a: KnopfAusloesung) -> None:
    """queued, max 3: was waehrend eines Laufs kommt, wartet; der vierte zugleich faellt weg (ohne automation_triggered)."""
    belegt = (1 if w.z.knopf_lauf is not None else 0) + len(w.z.knopf_schlange)
    if belegt >= KNOPF_MAX:
        w.notiere(f"{so.knopf}: Knopf {a.maschine} verworfen, schon {KNOPF_MAX} Laeufe")
        return
    w.lauf(so.knopf, a.maschine)
    if belegt:
        w.z = replace(w.z, knopf_schlange=w.z.knopf_schlange + (a,))
        return
    _knopf_beginnen(w, so, a)


def _knopf_werte(so: SonneMorgen, a: KnopfAusloesung) -> Dict[str, Any]:
    """Der erste Schritt (variables): wer gedrueckt hat, an wen die Antwort geht."""
    m = next(x for x in so.maschinen if x.schluessel == a.maschine)
    wer_map = {p.benutzer: {"name": p.name, "handy": p.handy} for p in so.personen}
    geraet_map = dict(so.geraete)
    alle = list(so.handys)
    schluessel = _vt(a.maschine)
    programm = _v(m.programm)
    name = _v(m.name or m.titel)
    u = _txt(a.benutzer or "").replace("-", "")
    d = _default(_ga(a.daten, "sourceDeviceID"), "")
    if _in(u, wer_map):
        wer_id = _vt(u)
    elif _in(d, geraet_map):
        wer_id = _vt(_txt(geraet_map[d]))
    else:
        wer_id = _vt("")
    bekannt = _in(wer_id, wer_map)
    an_druecker = _v([wer_map[wer_id]["handy"]] if bekannt else alle)
    an_andere = _v([x for x in alle if not _in(x, an_druecker)] if bekannt else [])
    wer_name = _v(wer_map[wer_id]["name"] if bekannt else "Jemand")
    return {"schluessel": schluessel, "programm": programm, "name": name, "wer_id": wer_id, "an_druecker": an_druecker,
            "an_andere": an_andere, "wer_name": wer_name}


def _knopf_beginnen(w: _Arbeit, so: SonneMorgen, a: KnopfAusloesung) -> None:
    aut = so.knopf
    try:
        werte = _knopf_werte(so, a)
        w.notiere(f"{aut}: {a.maschine} sonne_morgen (Antwort an {len(werte['an_druecker'])}, Info an {len(werte['an_andere'])})")
        w.ruf(aut, "foxcore", "foxplugs_befehl", lambda: {"device_key": _v(werte["schluessel"]), "befehl": "sonne_morgen",
                                                          "programm": _v(werte["programm"])})
    except (_Halt, Vorlagenfehler) as fehler:
        w.notiere(f"{aut}: Lauf beendet ({fehler})")
        _knopf_fertig(w, so)
        return
    w.z = replace(w.z, knopf_lauf=LaufKnopf(a, w.jetzt + KNOPF_WARTEN_S + SPAET, tuple(werte.items())))


def _knopf_weiter(w: _Arbeit, so: SonneMorgen) -> None:
    lauf = w.z.knopf_lauf
    if lauf is None:
        return
    try:
        _knopf_antwort(w, so, dict(lauf.werte))
    except (_Halt, Vorlagenfehler) as fehler:
        w.notiere(f"{so.knopf}: Lauf beendet ({fehler})")
    _knopf_fertig(w, so)


def _knopf_fertig(w: _Arbeit, so: SonneMorgen) -> None:
    """Der Lauf ist zu Ende; der naechste aus der Warteschlange beginnt sofort."""
    w.z = replace(w.z, knopf_lauf=None)
    while w.z.knopf_lauf is None and w.z.knopf_schlange:
        a, rest = w.z.knopf_schlange[0], w.z.knopf_schlange[1:]
        w.z = replace(w.z, knopf_schlange=rest)
        _knopf_beginnen(w, so, a)


def _knopf_antwort(w: _Arbeit, so: SonneMorgen, v: Dict[str, Any]) -> None:
    """Nach 6 s: bestaetigt wird am Geraet (Programm gewaehlt, Auftrag sonne_morgen und Dose an, oder schon gestartet)."""
    aut, jetzt = so.knopf, _jetzt(w.jetzt)
    schluessel, programm, name = v["schluessel"], v["programm"], v["name"]
    g0 = _geraet(w.q, schluessel)
    g = _v(g0 if _ist_abbildung(g0) else {})
    p = _erstes(_default(_ga(g, "programme"), []), "id", programm)
    prog_name = _v(_ga(p, "name") if _ist_abbildung(p) else programm)
    l = _default(_ga(g, "lage"), {})
    ok = _v(_ga(l, "programm_id") == programm and _ga(l, "betriebsart") == "sonne_morgen"
            and (_dose(w.q, _txt(schluessel)) == "on" or _in(_ga(l, "stufe"), ["wartet", "geplant"])))
    t = _default(_ga(_default(_ga(g, "lage"), {}), "sonne_morgen_tag"), "", True)
    tag_wort = _v("heute" if t == jetzt.strftime("%Y-%m-%d") else "morgen")
    knoepfe = _v([{"action": m.knopf, "title": m.titel, "authenticationRequired": True}
                  for m in so.maschinen if m.schluessel != schluessel and _frei(_geraet(w.q, m.schluessel))])
    if _bed(ok):
        w.notiere(f"{aut}: {name} bereit ({tag_wort})")
        for h in _iter_liste(v["an_druecker"]):
            w.melde(aut, h, lambda: {
                "title": _vt(f"{_txt(name)}: bereit"),
                "message": _vt((f"Programm {_txt(prog_name)} gewaehlt, die Dose hat 10 Minuten Strom - jetzt an der Maschine starten. "
                                f"FOXplugs haelt den Lauf und legt ihn {_txt(tag_wort)} in die Sonne (ohne Sonne trotzdem tagsueber)."
                                if _dose(w.q, _txt(schluessel)) == "on" else
                                f"Programm {_txt(prog_name)} - der Lauf ist schon gestartet; FOXplugs legt ihn {_txt(tag_wort)} in "
                                f"die Sonne (ohne Sonne trotzdem tagsueber).")
                               + (" Noch eine Maschine?" if len(knoepfe) > 0 else "")),
                "data": {"tag": so.tag, "group": GRUPPE, "url": w.q.url, "actions": _v(knoepfe)}})
        for h in _iter_liste(v["an_andere"]):
            w.melde(aut, h, lambda: {
                "title": _vt(f"{_txt(v['wer_name'])} hat die {_txt(name)} vorbereitet"),
                "message": _vt(f"Programm {_txt(prog_name)}, der Lauf kommt {_txt(tag_wort)} in die Sonne."
                               + (" Noch eine andere Maschine?" if len(knoepfe) > 0 else "")),
                "data": {"tag": so.tag, "group": GRUPPE, "url": w.q.url, "push": {"interruption-level": "passive"},
                         "actions": _v(knoepfe)}})
    else:
        w.notiere(f"{aut}: {name} hat nicht geklappt")
        lage = _default(_ga(g, "lage"), {})
        for h in _iter_liste(v["an_druecker"]):
            w.melde(aut, h, lambda: {
                "title": _vt(f"{_txt(name)}: hat nicht geklappt"),
                "message": _vt(f"Gewaehlt ist {_txt(_default(_ga(lage, 'programm_id'), 'nichts', True))}, Auftrag "
                               f"{_txt(_default(_ga(lage, 'betriebsart'), 'keiner', True))}, die Dose ist {_txt(_dose(w.q, _txt(schluessel)))}. "
                               "Bitte in der FOXcard nachsehen - dort steht auch der Grund."),
                "data": {"tag": so.tag, "group": GRUPPE, "url": w.q.url, "push": {"interruption-level": "time-sensitive"}}})


def _iter_liste(x: Any):
    """repeat for_each: nur eine Liste (sonst bricht HA den Lauf ab)."""
    if not isinstance(x, list):
        raise _Halt("for_each ist keine Liste")
    return list(x)


# --------------------------------------------------------------------------------------------------------------
# Ablauf
# --------------------------------------------------------------------------------------------------------------
def _termine(z: Zustand) -> List[Tuple[float, int, str, str]]:
    aus = []
    for n, st in enumerate(z.sperr):
        if st.lauf is not None:
            aus.append((st.lauf.bis, n, "sperr", st.automation))
    if z.knopf_lauf is not None:
        aus.append((z.knopf_lauf.bis, 100, "knopf", ""))
    if z.abend is not None:
        aus.append((z.abend, 101, "abend", ""))
    if z.sonne is not None:
        aus.append((z.sonne, 102, "sonne", ""))
    return sorted(aus)


def _termin(w: _Arbeit, art: str, schluessel: str) -> None:
    k = w.q.konfig
    if art == "sperr":
        s = next((x for x in k.sperr if x.automation == schluessel), None)
        if s is not None:
            _sperr_weiter(w, s)
        else:  # die Instanz gibt es nicht mehr
            _mit_stand(w, replace(_stand(w.z, schluessel), lauf=None))
    elif art == "knopf" and k.sonne is not None:
        _knopf_weiter(w, k.sonne)
    elif art == "abend" and k.sonne is not None:
        w.z = replace(w.z, abend=_naechster_abend(w.jetzt + 1, k.sonne.um, w.jetzt))
        _anbieten_ausloesen(w, k.sonne, "abend")
    elif art == "sonne" and k.sonne is not None:
        w.z = replace(w.z, sonne=_naechste_sonne(w.q, k.sonne.nach_sonnenuntergang_s))
        _anbieten_ausloesen(w, k.sonne, "sonnenuntergang")


def _termine_abarbeiten(w: _Arbeit) -> None:
    """Termine, deren Zeit gekommen ist, in ihrer Reihenfolge; jeder rechnet mit seiner eigenen Zeit."""
    jetzt = w.q.jetzt
    while True:
        dran = [t for t in _termine(w.z) if t[0] <= jetzt]
        if not dran:
            break
        zeit, _, art, schluessel = dran[0]
        q = w.q
        w.q = replace(q, jetzt=zeit)
        vorher = w.z
        _termin(w, art, schluessel)
        w.q = q
        if w.z == vorher:  # nichts hat sich bewegt: ein Termin ohne Wirkung darf nicht ewig drankommen
            break


def _stopp(w: _Arbeit) -> None:
    """HA haelt an: laufende Ablaeufe und Zeiten enden; die Merker und last_triggered bleiben (restore_state)."""
    w.z = replace(w.z, sperr=tuple(replace(s, lauf=None) for s in w.z.sperr), knopf_lauf=None, knopf_schlange=(), abend=None,
                  sonne=None, bereit=False)


def _anhaengen(w: _Arbeit) -> None:
    """Die Ausloeser haengen sich an (beim Start in HAs Startjobs, sonst beim Neuladen der Automationen; laufende Laeufe enden):
    die Vorlagen werden scharf, wo sie gerade falsch sind, 20:00 und Sonnenuntergang zaehlen ab jetzt."""
    _stopp(w)
    w.z = replace(w.z, bereit=True)
    k = w.q.konfig
    for s in k.sperr:
        _sperr_scharf_machen(w, s)
    if k.sonne is not None:
        w.z = replace(w.z, abend=_naechster_abend(w.jetzt, k.sonne.um, w.jetzt),
                      sonne=_naechste_sonne(w.q, k.sonne.nach_sonnenuntergang_s))


def _start(w: _Arbeit) -> None:
    """HA ist gestartet: anhaengen, dann feuert "homeassistant start" fuer die Sperrbildschirme (EVENT_HOMEASSISTANT_STARTED)."""
    _anhaengen(w)
    for s in w.q.konfig.sperr:
        _sperr_ausloesen(w, s, "neustart")


def _wechsel(w: _Arbeit) -> None:
    for s in w.q.konfig.sperr:
        _sperr_wechsel(w, s)


def _ereignis(w: _Arbeit, e: Ereignis) -> None:
    _fertig_ereignis(w, e.typ, e.daten)
    if e.typ == EREIGNIS_FERTIG and _ist_abbildung(e.daten) and "device_key" in e.daten:
        for s in w.q.konfig.sperr:
            if e.daten["device_key"] == s.geraet:
                _sperr_ausloesen(w, s, "ende_fertig")
    if e.typ == KNOPF_EREIGNIS:
        _knopf_ereignis(w, e.daten, e.benutzer)


def schritt(z: Zustand, q: Quellen, e: Ereignis) -> Ergebnis:
    """Ein Ereignis verarbeiten. `q` ist der Stand nach dem Ereignis (bei "wechsel" also mit dem neuen Status)."""
    w = _Arbeit(z, q)
    if e.art == "stopp":
        _termine_abarbeiten(w)
        _stopp(w)
        return Ergebnis(w.z, tuple(w.aufrufe), tuple(w.laeufe), tuple(w.spur))
    _termine_abarbeiten(w)
    if e.art == "helfer":
        w.merker_setzen(e.quelle, "" if e.wert is None else str(e.wert))
    elif e.art == "zuletzt":
        w.z = replace(w.z, zuletzt=None if e.wert is None else float(e.wert))
    elif e.art == "start":
        _start(w)
    elif e.art == "anhaengen":
        _anhaengen(w)
    elif not w.z.bereit:
        pass  # zwischen Stopp und Start hoeren die Automationen nicht
    elif e.art == "wechsel":
        _wechsel(w)
    elif e.art == "ereignis":
        _ereignis(w, e)
    _termine_abarbeiten(w)
    return Ergebnis(w.z, tuple(w.aufrufe), tuple(w.laeufe), tuple(w.spur))


def naechster_termin(z: Zustand) -> Optional[float]:
    t = _termine(z)
    return t[0][0] if t else None


# --------------------------------------------------------------------------------------------------------------
# Vergleich mit HA (Gegenprobe, Nachrechnen, Schatten)
# --------------------------------------------------------------------------------------------------------------
def gleich_wie_ha(a: Any, b: Any, basen: Tuple[str, ...] = (), spiel_s: int = 0) -> bool:
    """Ist der Inhalt eines Aufrufs des Kerns (a) derselbe wie der von HA (b)? Gleiche Typen und Werte; Kennungen
    <basis>_<Sekunden> der Sperrbildschirme duerfen um bis zu `spiel_s` Sekunden abweichen (beim Nachrechnen rechnet HA einige
    Millisekunden spaeter als der Recorder stempelt)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return list(a.keys()) == list(b.keys()) and all(gleich_wie_ha(a[x], b[x], basen, spiel_s) for x in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(gleich_wie_ha(x, y, basen, spiel_s) for x, y in zip(a, b))
    if type(a) is not type(b):
        return False
    if a == b:
        return True
    if isinstance(a, str) and spiel_s:
        for basis in basen:
            m = re.fullmatch(re.escape(basis) + r"_(\d+)", a)
            n = re.fullmatch(re.escape(basis) + r"_(\d+)", b)
            if m and n and abs(int(m.group(1)) - int(n.group(1))) <= spiel_s:
                return True
    return False
