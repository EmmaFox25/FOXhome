"""FOXhome, Quellenweiche (Teil 0 der Uebernahme von FOXcar): ein uebernommener Kern liest jede Rolle dort, wo sie lebt.

Der Betreiber am 03.12.2026 zu Teil 0 ("Grundlage") des Plans docs/uebernahme_foxcar_3_4_vorbereitung_2026-12-03.md: eine Tafel
Rolle -> Entitaet in HA, Erzeuger (Baustein), Wert in FOXhome; der Kern kennt weiter nur Rollen (Regel H16). Befund A dort: Nach der
Uebernahme von Baustein 1 pflegt HA `sensor.auto_ladestand_geschatzt`, die Ladeart, die Punkte je kWh und den Versatz nicht mehr
(seine Automationen sind aus, die Werte haelt FOXhome). Baustein 2 las sie uebernommen trotzdem bei HA, also veraltet oder gar nicht.

Die Regel: Ist der Erzeuger einer Rolle uebernommen, liest der uebernommene Leser sie im Prozess bei ihm, spaet gebunden wie
`prognose_quelle` bei Baustein 6 (die Weiche holt den Erzeuger erst beim Lesen); sonst bei HA. Der Erzeuger meldet jede Aenderung
als Wechsel, auch die eines Attributs der FOXcar-Entitaeten (Punkte je kWh, Versatz): in HA waren das eigene Helfer mit eigenem
Wechsel. Der Wert ist der, den HA heute in der alten Entitaet zeigt: derselbe Text (`ha_text`, wie HAs Zustand) und als Zeit der
letzte Wechsel. Schatten lesen immer HA. Bis Stufe 2d, Schritt 8 (10.12.2026) gab es ausgeschaltet ("FOXcar uebernehmen" aus) keine
Weiche; seitdem gibt es sie immer, und die Bausteine 1 und 2 sind immer uebernommen.

Teil 0 bindet Erzeuger 1 (Ladestand) an Leser 2 (Anzeige und Meldungen): Ladestand, Ladeart, Punkte je kWh und Versatz. Weitere
Rollen von 1 oder 2 aus den Erzeugern 1 oder 2 gibt es nicht. Die Rollen von 3a, 4a, 4b und 3b bleiben bei HA, bis ihr Teil sie
bindet; die Tafel nennt sie schon. Rollen, die im Recorder zurueckgelesen werden (Spur von 4a, Ladestand von 4b), lesen "Sensor und
Vorgaenger" wie die Karte (Spalte `recorder`).

Seit Teil 1 (4b PV-Rechnung, 03.12.2026): `recorder_quellen` sagt, woher ein uebernommener Leser eine Rolle im Recorder zurueck liest:
die FOXcar-Entitaet ab ihrem Beginn (`FOXCAR_BEGINN`), davor die alte Entitaet. 4b liest so den Ladestand, 4a spaeter die Spur.

Seit Teil 2 (4a Fahrtenbuch, 03.12.2026): Erzeuger 1 liefert Leser 4a dazu Anker und Anker-Zeit (Ladestand und Versatz las 4a schon aus
der Tafel), und 4a ist Erzeuger fuer Leser 1: die laufende Fahrt (Wert "laufend", der Merkzettel, den HA nach der Uebernahme nicht mehr
fuehrt). 4a liest die Spur im Recorder ueber `recorder_quellen` (Schaetzung, Ladeart, Anker-Zeit).

Seit Teil 3 (3a Laden steuern, 04.12.2026): 3a ist Erzeuger fuer die Leser 1 und 2 (Ladeziel, Merker und Fenster der Vorklimatisierung:
die Vorlagen und der Helfer, die HA nach der Uebernahme nicht mehr pflegt), und 3a liest Ladestand und Punkte je kWh bei 1 und den
Merkzettel seit der letzten Ladung bei 2. Fuer Baustein 2 als Erzeuger gibt es eine Huelle (`Erzeuger2`): Der Schatten von 2 bietet die
Schnittstelle nicht selbst. Status, Wunsch und Sollwert der Box liest 3a weiter bei FOXcores FOXwallbox, bis Zug B (3b) sie bindet.

Seit Teil 5 (3b Box stellen, 04.12.2026): mit "Box stellen uebernehmen" (und Zug A) ist 3b Erzeuger fuer Status, Wunsch und Sollwert der
Box (Leser 1, 2 und 3a; `box_eigen.Erzeuger3b`): FOXhomes Werte, sobald die Box angemeldet ist (bis Stufe 2d, Schritt 4 sonst FOXcores,
solange FOXcore stellte). Ob ein Wechsel von einem Menschen kam (in HA context.user_id am Zustand), sagt `von_hand`; 3a zieht damit den
Lademodus nach wie heute.

Regel V13: Die Weiche liest nur. Kein Dienstaufruf, kein Zustand, kein Ereignis.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later

from .anlage_werte import wert
from . import bestand
from .kern import einrichtung as E
from .kern.ladestand import Wert

_FOXCORE = wert("FOXCORE", {})  # FOXcores Box als Vorgaenger (anlage.py; ohne sie keiner)

_LOGGER = logging.getLogger(__name__)

FLOAT_STELLEN = 15  # wie HA (helpers/entity.py, FLOAT_PRECISION): eine Kommazahl im Zustand mit 15 gueltigen Stellen
# Beginn der FOXcar-Entitaeten im Recorder: e70f97a (die 8 FOXcar-Entitaeten) kam am 30.11.2026 um 16:09 auf die Anlage, Neustart
# 16:09:39 bis 16:10:26 (docs/uebernahme_baustein1_2_vorbereitung_2026-11-30.md, Kopf); die erste Zeile von sensor.foxcar_ladestand
# im Recorder liegt in diesem Fenster (am 03.12.2026 auf der Anlage nachgesehen, nur lesend). Vorher zeigt nur die alte Entitaet den Wert.
FOXCAR_BEGINN = datetime(2026, 11, 30, 16, 9, 39, tzinfo=timezone(timedelta(hours=1))).timestamp()


def ha_text(wert: Any) -> str:
    """Ein Wert als Zustandstext, wie HA ihn schreibt (Entity._stringify_state): None -> unknown, Text bleibt, Kommazahl mit 15
    gueltigen Stellen, sonst str."""
    if wert is None:
        return "unknown"
    if type(wert) is str:
        return wert
    if isinstance(wert, float):
        return f"{wert:.{FLOAT_STELLEN}}"
    return str(wert)


@dataclass(frozen=True)
class Rolle:
    """Eine Zeile der Tafel."""

    entitaet: Optional[str]  # wo HA den Wert zeigte (die alte Entitaet; ohne das Teil Auto keine, seit Stufe 5c2b auch bei den Helfern)
    erzeuger: str  # der Baustein, dessen Automationen oder Vorlagen ihn heute erzeugen ("1", "2", "3a", "3b", "4a")
    leser: Tuple[Tuple[str, str], ...]  # (Baustein, Rolle in seinem Kern), die ihn live lesen
    wert: Optional[str] = None  # Wert in FOXhome: was der uebernommene Erzeuger im Prozess liefert (None: liefert er noch nicht)
    foxhome: Optional[Tuple[str, Optional[str]]] = None  # wo FOXhome ihn zeigt: FOXcar-Entitaet und Attribut (None: der Zustand)
    recorder: Tuple[str, ...] = ()  # Bausteine, die ihn im Recorder zurueck lesen (Sensor und Vorgaenger, kommt mit ihrem Teil)


def tafel(h: E.Haushalt) -> Dict[str, Rolle]:
    """Stufe 4c, dritter Teil (11.12.2026): die Tafel im Haushalt h; die alten Entitaeten sind die Vorlagen des Autos (seine Quellen bis
    Stufe 5, F6), die anderen Spalten haengen nicht am Haushalt. Ohne das Teil Auto stehen sie leer (None). Bis Stufe 5c2b (12.12.2026)
    auch die Helfer des Autos; seitdem nennt der Untereintrag sie nicht mehr (Migration 1.7), ihre Rollen stehen hier mit None: Die
    Leser bekommen sie nur im Prozess (gebunden haengt nicht an der alten Entitaet), der Recorder kennt nur FOXhomes Entitaet
    (recorder_quellen)."""
    auto = E.daten(h, E.AUTO)
    return {
        # Erzeuger 1, Ladestand-Schaetzung: Teil 0 bindet Ladestand, Ladeart, Punkte je kWh und Versatz fuer Leser 2
        "ladestand": Rolle(auto.get("ladestand"), "1", (("2", "soc"), ("3a", "soc"), ("4a", "schaetzung")), "geschaetzt",
                           ("sensor.foxcar_ladestand", None), recorder=("4a", "4b")),
        "ladeart": Rolle(auto.get("ladeart"), "1", (("2", "ladeart"),), "ladeart", ("sensor.foxcar_ladeart", None), recorder=("4a",)),
        "punkte_je_kwh": Rolle(auto.get("punkte_je_kwh"), "1", (("2", "punkte"), ("3a", "punkte")), "punkte_je_kwh",
                               ("sensor.foxcar_ladestand", "punkte_je_kwh")),
        "versatz": Rolle(auto.get("versatz"), "1", (("2", "versatz"), ("4a", "anzeige_versatz")), "versatz",
                         ("sensor.foxcar_ladestand", "versatz")),
        # Teil 2 (4a): auch Anker und Anker-Zeit fuer Leser 4a
        "anker": Rolle(auto.get("anker"), "1", (("4a", "anker"),), "anker", ("sensor.foxcar_ladestand", "anker")),
        "anker_zeit": Rolle(auto.get("anker_zeit"), "1", (("4a", "anker_zeit"),), "anker_zeit",
                            ("sensor.foxcar_ladestand", "anker_zeit"), recorder=("4a",)),
        # Erzeuger 2, Anzeige und Meldungen: Teil 3 bindet den Merkzettel seit der letzten Ladung fuer Leser 3a (ueber die Huelle Erzeuger2)
        "seit_ladung": Rolle(auto.get("seit_ladung"), "2", (("3a", "seit_ladung"),), "seit_ladung",
                             ("sensor.foxcar_reicht_noch", "seit_ladung")),
        # Erzeuger 3a, Laden steuern: Teil 3 bindet Ladeziel, Merker und Fenster der Vorklimatisierung fuer die Leser 1 und 2
        "ladeziel": Rolle(auto.get("ladeziel"), "3a", (("2", "ziel"),), "ladeziel", ("sensor.foxcar_ladeziel", None)),
        "vorklima_merker": Rolle(auto.get("vorklima_merker"), "3a", (("1", "vorklima_merker"), ("2", "vorklima_merker")),
                                 "vk_merker"),
        "vorklima_fenster": Rolle(auto.get("vorklima_fenster"), "3a", (("1", "vorklima_fenster"),), "vk_fenster",
                                  ("sensor.foxcar_vorklima", "fenster")),
        # Erzeuger 3b, Box stellen (bis dahin FOXcores FOXwallbox)
        # Teil 5 (04.12.2026): mit "Box stellen uebernehmen" liefert 3b sie im Prozess (FOXhomes Box oder, solange FOXcore stellt, FOXcores)
        "box_status": Rolle(_FOXCORE.get("box_status"), "3b", (("1", "box"), ("2", "box"), ("3a", "status")), "wort",
                            ("sensor.foxcar_box", None)),
        "box_wunsch": Rolle(_FOXCORE.get("box_laden"), "3b", (("1", "freigabe"), ("3a", "schalter")), "wunsch",
                            ("switch.foxcar_laden", None)),
        "box_sollwert": Rolle(_FOXCORE.get("box_leistung"), "3b", (("3a", "leistung"),), "sollwert",
                              ("number.foxcar_ladeleistung", None)),
        # Erzeuger 4a, Fahrtenbuch: Teil 2 bindet die laufende Fahrt fuer Leser 1; seit Stufe 5c2a (12.12.2026) den km-Stand fuer Leser 2
        # (den Versatz haelt seitdem FOXhome, die alte Vorlage bekommt einen neuen nicht mehr)
        "fahrt": Rolle(auto.get("fahrt"), "4a", (("1", "fahrt"),), "laufend"),
        "km_stand": Rolle(auto.get("km_stand"), "4a", (("2", "km_stand"),), "km_stand", ("sensor.foxcar_km_stand", None)),
        # Erzeuger 5c, die Einstellungen des Autos (Stufe 5c1, 12.12.2026): FOXhomes eigene Entitaeten am Geraet FOXcar
        # (foxcar_einstellungen.py); die alte Entitaet war bis Stufe 5c2b der Helfer, aus dem FOXhome sie einmal uebernahm (seitdem None)
        **{rolle: Rolle(auto.get(rolle), "5c", leser, rolle, (eid, None)) for rolle, leser, eid in EINSTELLUNGEN},
    }


# Stufe 5c1: die Rollen der Einstellungen des Autos (Rolle im Untereintrag = Wert beim Erzeuger 5c), ihre Leser und FOXhomes Entitaet
EINSTELLUNGEN: Tuple[Tuple[str, Tuple[Tuple[str, str], ...], str], ...] = (
    ("vorlauf", (("3a", "vorlauf"),), "number.foxcar_vorlauf"),
    ("reserve", (("2", "reserve"),), "number.foxcar_reserve"),
    ("akku_netto", (("2", "akku_netto"), ("3a", "akku_netto"), ("4a", "akku")), "number.foxcar_akku_netto"),
    ("vk1_an", (("3a", "vk1_an"),), "switch.foxcar_vorklima_1"),
    ("vk1_zeit", (("3a", "vk1_zeit"),), "time.foxcar_vorklima_1_zeit"),
    ("vk1_tage", (("3a", "vk1_tage"),), "text.foxcar_vorklima_1_tage"),
    ("vk2_an", (("3a", "vk2_an"),), "switch.foxcar_vorklima_2"),
    ("vk2_zeit", (("3a", "vk2_zeit"),), "time.foxcar_vorklima_2_zeit"),
    ("vk2_tage", (("3a", "vk2_tage"),), "text.foxcar_vorklima_2_tage"),
    ("waechter", (("2", "waechter"),), "switch.foxcar_waechter"),
    ("lademodus", (("3a", "lademodus"),), "select.foxcar_lademodus"),
    ("nachladen_knopf", (("3a", "knopf"),), "button.foxcar_nachladen"),
)

# Die Tafel des Bestands der Anlage, fuer Tests und Werkzeuge; die Leser lesen die ihres Haushalts (recorder_quellen mit tafel). Die
# Quellenweiche liest von ihr nur die Spalten, die nicht am Haushalt haengen (tests/test_einrichtung.py E07 nennt sie als Ausnahme).
TAFEL: Dict[str, Rolle] = tafel(bestand.haushalt())

Rueckruf = Callable[[str, Optional[Wert], Wert, float], None]  # (Rolle im Kern des Lesers, alt, neu, Zeit des Wechsels)
Abschnitt = Tuple[str, Optional[str], Optional[float], Optional[float]]  # (Entitaet, Attribut oder None fuer den Zustand, ab, bis)


def recorder_quellen(rolle: str, leser: str, uebernommen: bool, tafel: Dict[str, Rolle]) -> List[Abschnitt]:
    """Woher Baustein `leser` die Rolle im Recorder zurueck liest, als Abschnitte (Entitaet, Attribut, ab, bis) mit
    ab <= last_updated_ts < bis (None: offen). Uebernommen (der Erzeuger ist dann mit uebernommen, Zug A) "Sensor und Vorgaenger" wie
    die Karte: die FOXcar-Entitaet ab FOXCAR_BEGINN, davor die alte Entitaet; sonst nur die alte, wie Automationen und Skripte. Nur fuer
    Leser, die die Spalte `recorder` der Rolle nennt. Seit Stufe 4c, drittem Teil, aus der Tafel des Haushalts des Lesers (tafel); ohne
    alte Entitaet (Haushalt ohne Auto) nur FOXhomes eigene, ohne beide keine Abschnitte."""
    r = tafel[rolle]
    if leser not in r.recorder:
        raise ValueError(f"{leser} liest {rolle} nicht im Recorder (Spalte recorder)")
    if not uebernommen or r.foxhome is None:
        return [(r.entitaet, None, None, None)] if r.entitaet else []
    alt = [(r.entitaet, None, None, FOXCAR_BEGINN)] if r.entitaet else []
    return alt + [(r.foxhome[0], r.foxhome[1], FOXCAR_BEGINN, None)]


class Quellenweiche:
    """Bindet die Rollen eines uebernommenen Lesers an uebernommene Erzeuger, im Prozess und spaet gebunden.

    `erzeuger`: Baustein -> Funktion, die den Erzeuger beim Lesen holt (None: es gibt ihn noch nicht). Die Einrichtung nennt seit
    Stufe 2d, Schritt 8 (10.12.2026) die Erzeuger 1, 2, 3a und 4a immer (bis dahin nur mit eingeschalteter Uebernahme), 3b mit der
    Box. Gebunden wird, was der Erzeuger liefert (`wert` in der Tafel), solange er uebernommen ist. Ein Erzeuger bietet `uebernommen`,
    `bereit`, `geliefert(wert)`, `abonnieren(rueckruf)` und `wenn_bereit(f)`.
    """

    def __init__(self, erzeuger: Dict[str, Callable[[], Any]]) -> None:
        self._erzeuger = dict(erzeuger)

    def dazu(self, baustein: str, holen: Callable[[], Any]) -> None:
        """Teil 5: einen Erzeuger dazunehmen (3b, nur mit "Box stellen uebernehmen"), bevor ein Leser bindet."""
        self._erzeuger[baustein] = holen

    def _holen(self, baustein: str) -> Any:
        holen = self._erzeuger.get(baustein)
        e = holen() if holen is not None else None
        return e if e is not None and getattr(e, "uebernommen", False) else None

    def gebunden(self, leser: str) -> Dict[str, Tuple[str, str]]:
        """Rolle im Kern des Lesers -> (Erzeuger, Wert): was er im Prozess liest. Alles andere liest er bei HA."""
        aus: Dict[str, Tuple[str, str]] = {}
        for r in TAFEL.values():
            if r.wert is None or self._holen(r.erzeuger) is None:
                continue
            for baustein, rolle in r.leser:
                if baustein == leser:
                    aus[rolle] = (r.erzeuger, r.wert)
        return aus

    def wert(self, erzeuger: str, wert: str) -> Optional[Wert]:
        """Der Wert beim Erzeuger, wie ihn HA heute in der alten Entitaet zeigt; None, solange er ihn nicht hat."""
        e = self._holen(erzeuger)
        return None if e is None else e.geliefert(wert)

    def von_hand(self, erzeuger: str, wert: str) -> bool:
        """Teil 5: kam der zuletzt gemeldete Wechsel dieses Werts von einem Menschen? Ein Erzeuger ohne diese Angabe: nein."""
        e = self._holen(erzeuger)
        frage = getattr(e, "von_hand", None) if e is not None else None
        return bool(frage(wert)) if callable(frage) else False

    def abonnieren(self, leser: str, rueckruf: Rueckruf) -> Callable[[], None]:
        """Hoert fuer den Leser auf die Wechsel seiner gebundenen Rollen (rueckruf mit seiner Rolle); gibt das Abmelden zurueck."""
        je_erzeuger: Dict[str, Dict[str, List[str]]] = {}
        for rolle, (erzeuger, wert) in self.gebunden(leser).items():
            je_erzeuger.setdefault(erzeuger, {}).setdefault(wert, []).append(rolle)
        ab: List[Callable[[], None]] = []
        for erzeuger, rollen in je_erzeuger.items():
            def weiter(wert: str, alt: Optional[Wert], neu: Wert, jetzt: float, rollen=rollen) -> None:
                for rolle in rollen.get(wert, ()):
                    rueckruf(rolle, alt, neu, jetzt)
            ab.append(self._holen(erzeuger).abonnieren(weiter))

        def abmelden() -> None:
            for f in ab:
                f()

        return abmelden

    def bereit(self, leser: str) -> bool:
        """Haben alle Erzeuger des Lesers ihre Werte (nach ihrem Start)?"""
        return all(getattr(self._holen(e), "bereit", False) for e in {e for e, _ in self.gebunden(leser).values()})

    def wenn_bereit(self, leser: str, fortsetzen: Callable[[], None]) -> None:
        """Ruft `fortsetzen` einmal, sobald alle Erzeuger des Lesers bereit sind (sofort, wenn sie es schon sind)."""
        offen = [self._holen(e) for e in sorted({e for e, _ in self.gebunden(leser).values()})]
        offen = [e for e in offen if e is not None and not e.bereit]
        if not offen:
            fortsetzen()
            return
        rest = [len(offen)]

        def eins() -> None:
            rest[0] -= 1
            if rest[0] == 0:
                fortsetzen()

        for e in offen:
            e.wenn_bereit(eins)


class Erzeuger2:
    """Teil 3 (3a): Baustein 2 (Anzeige und Meldungen, schatten_meldungen.py) als Erzeuger fuer Leser 3a: der Merkzettel seit der letzten
    Ladung (Wert "seit_ladung"), den HA nach der Uebernahme nicht mehr fuehrt (FOXhome haelt ihn im Speicher von 2).

    Der Schatten von 2 bietet die Schnittstelle eines Erzeugers nicht selbst; diese Huelle liest seinen Kern (z.seit_ladung, als Text wie
    HAs input_text) und hoert auf seine Werte (werte_zuhoerer: nach jedem Schritt, in dem sich einer aendert). Bereit ist 2 als Erzeuger,
    sobald sein Stand geladen ist (z gesetzt). Das geschieht vor seinem eigenen Warten auf 1 und 3a; "bereit erst nach seinem Start" waere
    ein Kreis (2 wartet auf 3a, 3a auf 2). Seit Teil 4 (04.12.2026) meldet 2 das Laden seines Stands (stand_zuhoerer), und die Huelle setzt
    die Wartenden sofort fort; vorher sah sie alle ABFRAGE_S nach (3a begann bis zu 0,1 s spaeter als in HA, der Lade-Timer ebenso). Nur
    ohne diese Meldung (ein Schatten ohne stand_zuhoerer) sieht sie weiter nach, solange jemand wartet (hoechstens ABFRAGE_MAX_S). Der erste
    Wert ist kein Wechsel (alt None), wie ein Helfer, der beim Start schon dasteht."""

    LIEFERT = ("seit_ladung",)
    ABFRAGE_S = 0.1
    ABFRAGE_MAX_S = 300.0

    def __init__(self, hass, holen: Callable[[], Any], uhr: Optional[Callable[[], float]] = None) -> None:
        self.hass = hass
        self._holen = holen
        self.uhr: Callable[[], float] = uhr if uhr is not None else time.time
        self._gemeldet: Dict[str, Wert] = {}
        self._abonnenten: List[Callable[[str, Optional[Wert], Wert, float], None]] = []
        self._wartend: List[Callable[[], None]] = []
        self._abfrage_ab: Optional[Callable[[], None]] = None
        self._abfrage_bis: Optional[float] = None
        self._haengt_an: Any = None  # der Schatten von 2, an dessen werte_zuhoerer die Huelle haengt

    def _schatten(self) -> Any:
        return self._holen() if self._holen is not None else None

    @property
    def uebernommen(self) -> bool:
        m = self._schatten()
        return bool(m is not None and getattr(m, "uebernommen", False))

    @property
    def bereit(self) -> bool:
        m = self._schatten()
        return m is not None and getattr(m, "z", None) is not None

    def _text(self, wert: str) -> Optional[str]:
        m = self._schatten()
        z = getattr(m, "z", None) if m is not None else None
        return None if z is None else ha_text(getattr(z, wert))

    def geliefert(self, wert: str) -> Optional[Wert]:
        """Der Wert wie in HAs input_text: Text, Zeit des letzten gemeldeten Wechsels; None, solange 2 seinen Stand nicht hat."""
        text = self._text(wert)
        if text is None:
            return None
        alt = self._gemeldet.get(wert)
        if alt is None:  # der erste Stand: kein Wechsel
            t = self.uhr()
            alt = self._gemeldet[wert] = Wert(text, t, t)
            return alt
        if alt.zustand == text:
            return alt
        t = self.uhr()
        return Wert(text, t, t)  # eben geaendert; der Wechsel kommt gleich ueber werte_zuhoerer

    def abonnieren(self, rueckruf: Callable[[str, Optional[Wert], Wert, float], None]) -> Callable[[], None]:
        self._abonnenten.append(rueckruf)
        m = self._schatten()
        if self._haengt_an is None and m is not None and hasattr(m, "werte_zuhoerer"):
            m.werte_zuhoerer.append(self._geaendert)
            self._haengt_an = m

        def abmelden() -> None:
            if rueckruf in self._abonnenten:
                self._abonnenten.remove(rueckruf)
            if not self._abonnenten:
                self.abmelden()

        return abmelden

    def abmelden(self) -> None:
        """Beim Entladen: nicht mehr an 2 haengen, nicht mehr nachsehen."""
        if self._haengt_an is not None and self._geaendert in self._haengt_an.werte_zuhoerer:
            self._haengt_an.werte_zuhoerer.remove(self._geaendert)
        self._haengt_an = None
        self._stand_ab()
        self._wartend = []
        if self._abfrage_ab is not None:
            self._abfrage_ab()
        self._abfrage_ab = None

    def wenn_bereit(self, fortsetzen: Callable[[], None]) -> None:
        if self.bereit:
            fortsetzen()
            return
        self._wartend.append(fortsetzen)
        m = self._schatten()
        if m is not None and isinstance(getattr(m, "stand_zuhoerer", None), list):  # Teil 4: 2 meldet, wenn sein Stand geladen ist
            if self._stand_geladen not in m.stand_zuhoerer:
                m.stand_zuhoerer.append(self._stand_geladen)
            return
        if self._abfrage_ab is None:
            self._abfrage_bis = self.uhr() + self.ABFRAGE_MAX_S
            self._abfrage_ab = async_call_later(self.hass, self.ABFRAGE_S, self._nachsehen)

    # Teil 4 (04.12.2026): ohne callback ruft HA den Zeitgeber im Executor; fortsetzen schriebe dann Zustaende aus einem Faden (HA
    # wirft, der Start von 3a bliebe stehen), und async_call_later liefe ausserhalb der Ereignisschleife
    @callback
    def _nachsehen(self, _jetzt=None) -> None:
        self._abfrage_ab = None
        if not self._wartend:
            return
        if not self.bereit:
            if self._abfrage_bis is None or self.uhr() < self._abfrage_bis:
                self._abfrage_ab = async_call_later(self.hass, self.ABFRAGE_S, self._nachsehen)
            return
        wartend, self._wartend = self._wartend, []
        for fortsetzen in wartend:
            fortsetzen()

    @callback
    def _stand_geladen(self) -> None:
        """Teil 4: 2 hat seinen Stand geladen (stand_zuhoerer): die Wartenden sofort fortsetzen, wie nach dem Nachsehen."""
        self._stand_ab()
        self._nachsehen()

    def _stand_ab(self) -> None:
        m = self._schatten()
        zuhoerer = getattr(m, "stand_zuhoerer", None) if m is not None else None
        if isinstance(zuhoerer, list) and self._stand_geladen in zuhoerer:
            zuhoerer.remove(self._stand_geladen)

    def _geaendert(self) -> None:
        """Baustein 2 hat einen Schritt gerechnet: was sich an LIEFERT geaendert hat, als Wechsel an die Abonnenten."""
        for wert in self.LIEFERT:
            text = self._text(wert)
            alt = self._gemeldet.get(wert)
            if text is None or (alt is not None and alt.zustand == text):
                continue
            t = self.uhr()
            neu = Wert(text, t, t)
            self._gemeldet[wert] = neu
            for rueckruf in list(self._abonnenten):
                try:
                    rueckruf(wert, alt, neu, t)
                except Exception as err:  # noqa: BLE001 - ein Fehler beim Leser darf Baustein 2 nicht stoeren
                    _LOGGER.warning("FOXhome Quellenweiche: Leser von Baustein 2 warf %s: %s", type(err).__name__, err)
