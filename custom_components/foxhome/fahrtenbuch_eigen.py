"""FOXhome, Baustein 4a uebernommen: FOXhome fuehrt das Fahrtenbuch selbst (Teil 2 der Uebernahme von FOXcar, 03.12.2026).

Plan docs/uebernahme_foxcar_3_4_vorbereitung_2026-12-03.md (Teil 2), Bericht docs/baustein4a_fahrtenbuch_2026-12-01.md (Abschnitt
"Uebernahme (Teil 2)"). Bis Stufe 2d, Schritt 8 eingeschaltet mit dem Schalter "FOXcar uebernehmen" (Zug A, Standard aus; seit Stufe
2d galt er ohne Angabe als an); ausgeschaltet entstand von hier nichts (bis Stufe 2d, Schritt 5 ausser der einen Rueckgabe an HAs
Helfer). Seit Schritt 8 (10.12.2026) legt die Einrichtung EigenesFahrtenbuch direkt an, seit Teil 8d-C immer, gleich, was unter dem
Schalter gespeichert ist; bis dahin entstand es im Schatten von 4a (schatten_fahrtenbuch.py), der nur weitergab.

FOXhome tut, was heute die 6 laufenden Automationen des Fahrtenbuchs mit ihren drei Skripten tun (schatten_fahrtenbuch.AUTOMATIONEN ohne
die 5 abgeschalteten, AUS; am 03.12.2026 entschieden: sie ziehen nicht um), mit dem Kern (kern/fahrtenbuch.py), mit dem bis
Stufe 2d, Schritt 8 auch der Schatten rechnete:
  - die Termine im Kalender (calendar.create_event an den Kalender des Autos: Fahrten und Standzeiten, mit der Datenzeile fmt=1), die
    Meldung "Fahrtenbuch" in HA (persistent_notification.create, Kennung fahrtenbuch_ohne_ende) und den Parkplatz in den zwei
    Helfern input_number.auto_parkplatz_breite und _laenge (Entscheidung 8: ja);
  - die 5 Merkzettel (laufende Fahrt, zwei Wartezettel, Parkplatz, Standzeit) im eigenen Speicher .storage/foxhome.fahrtenbuch statt in
    HAs input_text; den sechsten (App wach) schreibt nur eine der 5 abgeschalteten Automationen, er bleibt leer;
  - die drei Skripte im Prozess statt als shell_command: OpenStreetMap (osm_adresse.py), Teilen (fahrt_teilen.py) und Standzeit
    (standzeit.py). Die Ereignisse foxcar_fahrtenbuch_eintrag und foxcar_fahrtenbuch_start_ladestand_nachtragen, mit denen die
    Automationen einander rufen, rechnet der Kern im Prozess (er stellt sie hinten an wie HAs Bus); FOXhome feuert keins.
Von aussen gefeuert (Kurzbefehl, von Hand) nimmt FOXhome diese beiden Ereignisse wie die Automationen (EXTERN). Die Ereignisse der
CarPlay-Wege und die Nachtraege, auf die nur die 5 abgeschalteten hoeren, hoert es nicht.

OpenStreetMap wie osm_adresse.py: eine Anfrage je Abstellen (und je Grenze einer geteilten Fahrt, wie fahrt_teilen.py), die Position
auf 4 Stellen gerundet (das rundet der Kern: osm_position), dieselben Parameter, Frist 15 s, ein eigener, allgemeiner User-Agent ohne
Kontaktdaten (OSM_KOPF). Nichts Persoenliches geht mit; Position und Ort stehen in keinem Protokoll und nicht im Recorder.

Woher die Rollen kommen (Quellenweiche, Leser "4a"): Ladestand, Anker, Anker-Zeit und Versatz im Prozess bei Baustein 1 (er ist mit
uebernommen, seine Helfer und Vorlagen pflegt HA dann nicht mehr), alles andere bei HA. Die Spur fuer Teilen und Standzeit aus dem
Recorder, die Rollen der Schaetzung "Sensor und Vorgaenger" (quellenweiche.recorder_quellen: die FOXcar-Entitaet ab ihrem Beginn, davor
die alte Entitaet; von der FOXcar-Entitaet nur die Zeilen, die die alte auch haette). Umgekehrt liest Baustein 1 die laufende Fahrt
hier (Erzeuger "4a", Wert "laufend").

Ohne Riegel seit Stufe 2d der Gliederung (09.12.2026, Schritt 3): FOXhome schreibt (Kalender, Meldung, Parkplatz) und fragt
OpenStreetMap, gleich in welchem Zustand die 6 Automationen sind. Bis dahin nur, solange alle 6 den Zustand "off" hatten (sonst gezaehlt
als blockiert, nie zwei Schreiber); die Rueckgabe an HAs Helfer pruefte sie noch bis Schritt 5.

Uebernahme und Rueckweg: Beim ersten Start mit dem Schalter an nahm FOXhome einmal den Stand der 5 Helfer (Plan: "3a und 4a beginnen
einmal mit HAs Helferstaenden, danach mit ihren Speichern"), danach nur den eigenen Speicher; seit Stufe 5c2b (12.12.2026) beginnt es ohne
Speicher mit leeren Merkzetteln, Parkplatz und Versatz 0 (wie neue Helfer). Schalter aus: FOXhome schreibt nichts an HAs
Helfer zurueck (bis Stufe 2d, Schritt 5 gab es ihnen die 5 Merkzettel beim naechsten Start einmal zurueck) und fuehrt kein
Fahrtenbuch (bis Schritt 8 verglich dann der Schatten mit HA); der eigene Speicher bleibt, wie er ist, und eingeschaltet macht FOXhome
mit ihm weiter. Laedt FOXhome neu, waehrend HA laeuft, haengt der Kern seine Ausloeser an, ohne die Start-Ausloeser. Haelt HA an,
enden die Laeufe wie die der Automationen (der Kern bekommt stopp); die Merkzettel stehen da schon im Speicher (jede Aenderung sofort).

Seit 11.12.2026 dazu, ohne Automation in HA (Plan docs/gliederung_plan_2026-12-08.md, "Danach"): Ein neuer EU-Wert, im Stand
aufgenommen, stellt den Versatz des Trackers nach (bis Stufe 5c2a im Helfer input_number.auto_tracker_km_versatz, seitdem in FOXhomes
Speicher), sobald der km-Stand um mindestens 0,5 km von ihm abweicht (F.km_abgleich, _km_abgleichen); dazwischen zaehlt der Tracker. Nie
waehrend einer Fahrt oder mit Zuendung an.

Seit Stufe 5c2a der Gliederung (12.12.2026, Plan docs/gliederung_plan_2026-12-08.md, Abschnitt 5c2): Parkplatz (Breite, Laenge) und
Versatz des Trackers haelt FOXhome im eigenen Speicher (Schluessel zahlen und km_versatz), bis Stufe 5c2b beim ersten Start damit
einmal aus HAs Helfern, seitdem ohne Speicher die Vorgabe 0 (wie ein neuer Helfer). FOXhome schreibt die drei Helfer nicht mehr; der
Versatz ist fuer den Kern eine Quelle im Prozess (EIGENE_QUELLEN), ein neuer Versatz ein Wechsel wie bisher der des Helfers. Aenderte
jemand einen der alten Helfer (von Hand,
eine Automation), nahm FOXhome das bis Stufe 5c2b wie bisher (_helfer_geaendert); seitdem sind die Helfer aus dem Untereintrag des Autos
(Migration 1.7), und FOXhome liest sie nicht mehr: den Parkplatz setzt das Ende jeder Fahrt, den Versatz der EU-Wert. Den km-Stand (wie die
alte Vorlage: Zaehler des Trackers / 1000 plus Versatz) zeigt sensor.foxcar_km_stand und liefert die Quellenweiche an Baustein 2 (Wert
"km_stand"), den Parkplatz zeigt device_tracker.foxcar_parkplatz. Die zwei Vorlagen-Helfer des Wallbox-Chats bleiben stehen; den
Parkplatz und einen neuen Versatz bekommen sie nicht mehr.

Regel V13: Dienste nur ueber uebernahme.Ausfuehrer (ERLAUBT); kein Ereignis, kein fremder Zustand.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_point_in_utc_time, async_track_state_change_event
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store

from . import bestand
from . import quellenweiche as QW
from . import schatten_fahrtenbuch as SF
from .kern import einrichtung as E
from .kern import fahrtenbuch as F
from .kern.ladestand import Wert
from .kern.zeit import ZONE
from .quellenweiche import TAFEL, Abschnitt, recorder_quellen
from .schatten import iso
from .schatten_fahrtenbuch import AUTOMATIONEN, EREIGNISSE, SPUR_LATENZ_S, SPUR_S, _klar, _ts, stand_aus

_LOGGER = logging.getLogger(__name__)

LESER = "4a"  # Name dieses Bausteins in der Tafel der Quellenweiche
SPEICHER_SCHLUESSEL = "foxhome.fahrtenbuch"
SPEICHER_VERSION = 1
WEICHE_WARTEN_S = 60.0  # so lange wartet der Start auf Baustein 1 (Ladestand, Anker, Anker-Zeit, Versatz); danach beginnt er ohne
# Die 5 Automationen, die auf der Anlage seit 09.11. aus sind (Umstellung auf den Tracker); am 03.12.2026 entschieden: sie ziehen nicht um.
AUS: Tuple[str, ...] = (F.BEGINNT_CARPLAY, F.ENDET_CARPLAY, F.KM_ZUORDNEN, F.OHNE_SIGNAL, F.OHNE_BT)
# Die 6, die FOXhome ersetzt (bis Stufe 2d schrieb es nur, solange alle 6 aus waren; bis Schritt 5 gab es nur dann zurueck)
SECHS: Tuple[str, ...] = tuple(eid for eid, aut in AUTOMATIONEN.items() if aut not in AUS)
# Die 5 Merkzettel im eigenen Speicher (Rollen im Kern); App wach schreibt nur eine der 5 abgeschalteten. Bis Stufe 5c2b (12.12.2026)
# standen hier auch ihre Helfer in HA (MERKZETTEL, merkzettel), die Helfer von Parkplatz (PARKPLATZ, parkplatz) und Versatz des Trackers
# (VERSATZ_HELFER): aus ihnen nahm der erste Start ohne Speicher seinen Stand, bis 5c2b folgte FOXhome Aenderungen an den letzten drei.
MERKZETTEL_ROLLEN: Tuple[str, ...] = (F.LAUFEND, F.WARTET, F.WARTET2, F.PARKPLATZ, F.STANDZEIT_MERK)
# Von aussen (Kurzbefehl, von Hand): nur die zwei Ereignisse, auf die eine der 6 hoert (Eintrag schreiben, Ladestand nachschaerfen)
EXTERN: Dict[str, str] = {typ: rolle for typ, rolle in EREIGNISSE.items() if rolle in (F.EINTRAG_EREIGNIS, F.START_LADESTAND)}
KALENDER_FELDER = ("summary", "description", "location", "start_date_time", "end_date_time")
# OpenStreetMap wie osm_adresse.py (Parameter, Frist); der User-Agent ist FOXhomes eigener, allgemein, ohne Kontaktdaten
OSM_URL = "https://nominatim.openstreetmap.org/reverse"
OSM_KOPF = {"User-Agent": "FOXhome-Fahrtenbuch"}
OSM_FRIST_S = 15.0
FOXCAR_IDS = frozenset(r.foxhome[0] for r in TAFEL.values() if r.foxhome is not None)
LETZTE_MAX = 10
# Stufe 5c2a (12.12.2026): Quellen des Kerns, die FOXhome selbst haelt (nicht bei HA gelesen), und was die Quellenweiche von 4a liefert
EIGENE_QUELLEN = ("km_versatz",)
LIEFERT = ("laufend", "km_stand")
HA_HAELT_AN = "homeassistant_stop"  # homeassistant.const.EVENT_HOMEASSISTANT_STOP (die HA-Probe prueft den Namen gegen HA)


def osm_holen(lat: float, lon: float, frist: float = OSM_FRIST_S) -> Dict[str, Any]:
    """Eine Anfrage an Nominatim wie osm_adresse.py (im Executor): die Antwort (JSON) oder {"fehler": Typ} (Netz, Zeitueberschreitung,
    HTTP-Fehler). Die Position kommt schon gerundet vom Kern; mit geht nur sie, dazu feste Parameter und der eigene User-Agent."""
    q = urllib.parse.urlencode({"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 18, "addressdetails": 1, "accept-language": "de"})
    anfrage = urllib.request.Request(OSM_URL + "?" + q, headers=dict(OSM_KOPF))
    try:
        with urllib.request.urlopen(anfrage, timeout=frist) as r:
            return json.load(r)
    except Exception as err:  # noqa: BLE001 - wie das Skript: der Kern nimmt dann den Rueckfall
        return {"fehler": type(err).__name__}


def spur_abschnitte(h: E.Haushalt) -> Dict[str, List[Abschnitt]]:
    """Je Rolle der Spur die Abschnitte im Recorder (Entitaet, Attribut, ab, bis): Tracker, Zuendung, Bewegung und Box bei HA wie
    bisher, Schaetzung, Ladeart und Anker-Zeit (bis Stufe 5c2b "Sensor und Vorgaenger", seitdem nur der FOXcar-Sensor ab seinem
    Beginn). Seit Stufe 4c, drittem Teil, im Haushalt h."""
    st, tafel = SF.stellen(h), QW.tafel(h)
    # seit Stufe 6f ohne Abschnitt, wo die Einrichtung keine Entitaet nennt (ein neues Auto ohne Tracker, Zuendung oder Bewegung)
    aus: Dict[str, List[Abschnitt]] = {rolle: [(eid, None, None, None)] if eid else []
                                       for rolle, eid in {**st.spur_teilen, **st.spur_standzeit}.items()}
    aus["schaetzung"] = recorder_quellen("ladestand", LESER, True, tafel)
    aus["ladeart"] = recorder_quellen("ladeart", LESER, True, tafel)
    aus["anker_zeit"] = recorder_quellen("anker_zeit", LESER, True, tafel)
    return aus


def _zeitstempel(wert: Any) -> Optional[float]:
    """Die Anker-Zeit der FOXcar-Entitaet (ISO-Text) als Sekunden; sonst None."""
    if not isinstance(wert, str) or not wert:
        return None
    try:
        d = datetime.fromisoformat(wert)
    except ValueError:
        return None
    return (d if d.tzinfo is not None else d.replace(tzinfo=timezone.utc)).timestamp()


def _zahl(text: Any) -> Optional[float]:
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def zahl_text(wert: Any, grenzen: Tuple[float, float]) -> Optional[str]:
    """Stufe 5c2a: eine Zahl in den Grenzen als Text wie HAs input_number (str(float)); sonst None (auch unknown, unavailable)."""
    z = _zahl(wert)
    if z is None or not grenzen[0] <= z <= grenzen[1]:
        return None
    return str(float(z))


def _lokal(ts: float) -> str:
    """Der Zustand einer input_datetime mit Datum und Uhrzeit (Ortszeit, Sekunden)."""
    return datetime.fromtimestamp(ts, ZONE).strftime("%Y-%m-%d %H:%M:%S")


def stand_aus_wert(rolle: str, w: Optional[Wert]) -> Optional[F.Stand]:
    """Ein Wert der Quellenweiche als Stand des Kerns (wie HAs alte Entitaet); die Anker-Zeit wie die input_datetime: Zustand in
    Ortszeit, Attribut timestamp."""
    if w is None:
        return None
    gemeldet = max(w.gemeldet, w.geaendert)
    if rolle == "anker_zeit":
        ts = _zahl(w.zustand)
        if ts is not None:
            return F.Stand(_lokal(ts), {"timestamp": ts}, w.geaendert, w.geaendert, gemeldet)
    return F.Stand(w.zustand, {}, w.geaendert, w.geaendert, gemeldet)


class Spur:
    """Die Zeilen der Spur je Rolle, wie die Skripte sie im Recorder lesen ([Zeit, Zustand, Attribute], aufsteigend), je Abschnitt
    der Rolle (spur_abschnitte). Zeit ist last_updated wie im Recorder. Von einer FOXcar-Entitaet nur, was die alte Entitaet als Zeile
    haette: vom Zustand keine Zeile, in der sich nur Attribute aenderten (die alte Vorlage hat keine wechselnden Attribute), von der
    Anker-Zeit (ein Attribut) eine Zeile, wenn sie sich aendert, als Zeile der alten input_datetime."""

    def __init__(self, abschnitte: Optional[Dict[str, List[Abschnitt]]] = None, haushalt: Optional[E.Haushalt] = None) -> None:
        h = bestand.oder(haushalt)  # Stufe 4c, dritter Teil: der Haushalt des Fahrtenbuchs
        self.stellen = SF.stellen(h)
        self.abschnitte = abschnitte or spur_abschnitte(h)
        self.zeilen: Dict[str, List[List[list]]] = {rolle: [[] for _ in liste] for rolle, liste in self.abschnitte.items()}
        self.geladen: Optional[bool] = False

    def ids(self) -> List[str]:
        return sorted({a[0] for liste in self.abschnitte.values() for a in liste})

    def _zeile(self, abschnitt: Abschnitt, zustand, vorige: Optional[list]) -> Optional[list]:
        # seit Stufe 4c, drittem Teil, eine Methode: die Attribute je Entitaet stehen in den Stellen des Haushalts (spur_attribute)
        eid, attr, ab, bis = abschnitt
        st = stand_aus(zustand)
        if st is None:
            return None
        t = st.aktualisiert
        if (ab is not None and t < ab) or (bis is not None and t >= bis):
            return None
        if attr is None:
            if eid in FOXCAR_IDS and st.geaendert < t - 1e-6:
                return None  # nur Attribute (Anker, Versatz, vom_auto): die alte Entitaet haette keine Zeile
            return [t, st.zustand, {k: st.attr[k] for k in self.stellen.spur_attribute.get(eid, ()) if k in st.attr}]
        stempel = _zeitstempel(st.attr.get(attr))
        if vorige is not None and (vorige[2] or {}).get("timestamp") == stempel:
            return None  # die Anker-Zeit ist dieselbe: die alte input_datetime haette keine Zeile
        return [t, _lokal(stempel), {"timestamp": stempel}] if stempel is not None else [t, st.zustand, {}]

    def neu(self, eid: str, zustand) -> None:
        for rolle, liste in self.abschnitte.items():
            for i, abschnitt in enumerate(liste):
                if abschnitt[0] != eid:
                    continue
                z = self.zeilen[rolle][i]
                zeile = self._zeile(abschnitt, zustand, z[-1] if z else None)
                if zeile is None or (z and abs(z[-1][0] - zeile[0]) < 1e-6 and z[-1][1:] == zeile[1:]):
                    continue  # schon da (der Start liest, was der Lauscher schon hat)
                z.append(zeile)

    def aus_verlauf(self, rolle: str, i: int, zustaende) -> None:
        """Aeltere Zeilen eines Abschnitts aus dem Recorder davorsetzen (nur die vor der ersten eigenen Zeile)."""
        abschnitt = self.abschnitte[rolle][i]
        eigene = self.zeilen[rolle][i]
        erste = eigene[0][0] if eigene else float("inf")
        alt: List[list] = []
        for zustand in sorted(zustaende or [], key=lambda z: _ts(getattr(z, "last_updated", None) or z.last_changed)):
            zeile = self._zeile(abschnitt, zustand, alt[-1] if alt else None)
            if zeile is not None and zeile[0] < erste - 1e-6:
                alt.append(zeile)
        self.zeilen[rolle][i] = alt + eigene

    def antwort(self, rolle: str, ab: float, bis: float) -> List[list]:
        """Alle Zeilen der Rolle ab `ab` bis `bis` und die letzte davor, ueber alle Abschnitte (wie der Ablauf der Gegenprobe)."""
        z = sorted((x for liste in self.zeilen.get(rolle, []) for x in liste if x[0] <= bis), key=lambda x: x[0])
        vor = [x for x in z if x[0] < ab][-1:]
        return [list(x) for x in vor + [x for x in z if x[0] >= ab]]

    def kuerzen(self, jetzt: float) -> None:
        """Was aelter ist, als die Skripte lesen, faellt weg; die letzte Zeile davor bleibt (sie gilt am Anfang des Fensters)."""
        for rolle, liste in self.abschnitte.items():
            for i, abschnitt in enumerate(liste):
                z = self.zeilen[rolle][i]
                alt = [x for x in z if x[0] < jetzt - self.stellen.spur_dauer.get(abschnitt[0], SPUR_S)]
                if len(alt) > 1:
                    self.zeilen[rolle][i] = z[len(alt) - 1:]

    def zahl(self) -> int:
        return sum(len(z) for liste in self.zeilen.values() for z in liste)


class EigenesFahrtenbuch:
    """Uebernommen: fuehrt das Fahrtenbuch mit dem Kern wie die 6 Automationen (Kopf der Datei); Erzeuger der Quellenweiche fuer
    Baustein 1 (die laufende Fahrt)."""

    def __init__(self, hass: HomeAssistant, ausfuehrer, weiche=None) -> None:
        self.hass = hass
        self.ausfuehrer = ausfuehrer
        # Stufe 4c, dritter Teil: was es liest, aus dem Haushalt der Einrichtung (bestand.von: der seines Ausfuehrers)
        self.haushalt = bestand.von(ausfuehrer)
        self.stellen = SF.stellen(self.haushalt)
        self.weiche = weiche
        self.uebernommen = True  # fuer die Quellenweiche (Erzeuger "4a")
        self.uhr: Callable[[], float] = lambda: time.time()  # Pruefungen und die HA-Probe stellen sie
        self.osm_holen: Optional[Callable[[float, float], Any]] = None  # Pruefungen: gestellt; sonst osm_holen (urllib)
        self._speicher = Store(hass, SPEICHER_VERSION, SPEICHER_SCHLUESSEL)
        self._gespeichert: Any = None
        self.speicher_fehler: Optional[str] = None
        self.z: Optional[F.Zustand] = None
        self.bereit = False
        self.seit: Optional[str] = None
        self.merkzettel_von: Optional[str] = None  # "vorgabe" (erster Start ohne Speicher; bis Stufe 5c2b "helfer") oder "speicher"
        self.anfang: Optional[str] = None  # "start" (HA startete) oder "angehaengt" (FOXhome kam dazu)
        self.gestartet_ts: Optional[float] = None
        self.gebunden: Dict[str, Tuple[str, str]] = {}  # Rolle -> (Erzeuger, Wert), gelesen im Prozess; gesetzt beim Anmelden
        self.weiche_fehler: Optional[str] = None
        self.spur = Spur(haushalt=self.haushalt)
        # ausgefuehrt: Kalender und Meldung ueber den Ausfuehrer, der Parkplatz seit Stufe 5c2a im eigenen Speicher
        self.aufrufe: Dict[str, int] = {"kalender": 0, "meldung": 0, "zahl": 0}
        # Stufe 5c2a: der Versatz des Trackers (km) als Text wie HAs input_number und sein letzter Wechsel; None vor dem Start
        self.versatz: Optional[str] = None
        self.versatz_ts: Optional[float] = None
        self.zahlen_von: Dict[str, str] = {}  # Breite, Laenge, km_versatz -> "speicher" oder "vorgabe" (bis 5c2b auch "helfer")
        self.osm = {"anfragen": 0, "fehler": 0}
        self.spur_fragen = 0
        self.nicht_gerufen = 0  # der Ausfuehrer liess aus (Ziel fehlt oder nicht verfuegbar) oder verweigerte
        self.ohne_kalender = 0  # seit Stufe 6f: Fahrten, die ohne Kalender in der Einrichtung nicht eingetragen wurden (kein Fehler)
        self.ausserhalb = 0  # Parkplatz ausserhalb der Grenzen des Helfers: HA wirft, der Helfer bleibt (wie in HA)
        self.ausnahmen = 0
        self.fehler: Optional[str] = None
        self.km_abgleich_an = True  # seit 11.12.2026; der Pruefstand der Gegenprobe schaltet ab (Referenz: die 6 Automationen)
        self.abgleich: Dict[str, Any] = {"nachgestellt": 0, "nicht_gerufen": 0, "ausnahmen": 0, "letzter": None}
        # seit 16.12.2026: die Punkte (Zeit, EU-km, Tracker-km) der EU-Werte im Stand, aus ihnen der Faktor der Strecke (F.km_faktor)
        self.km_punkte: List[List[float]] = []
        self.letzte: List[dict] = []
        self.werte_zuhoerer: List[Callable[[], None]] = []  # sensor.foxcar_fahrt
        self._abonnenten: List[Callable[[str, Optional[Wert], Wert, float], None]] = []
        self._wenn_bereit: List[Callable[[], None]] = []
        self._geliefert: Dict[str, Wert] = {}
        self._rolle = {eid: rolle for rolle, eid in self.stellen.quellen.items()}
        self._mitten = False
        self._wartet = False
        self._warten_ab: Optional[Callable[[], None]] = None
        self._wecker_ab: Optional[Callable[[], None]] = None
        self._wecker_ts: Optional[float] = None
        self._spur_offen: List[tuple] = []  # (Zeit, Frage, Antwort): gelesen zur Zeit der Frage, gegeben SPUR_LATENZ_S spaeter
        self._in_schritt = False
        self._nachher: List[F.Ereignis] = []
        self._entladen = False
        self._werte: tuple = ()

    # ------------------------------------------------------------------------------------------------------------------
    # Speicher, Anmelden, Start
    async def vorbereiten(self) -> None:
        """Beim Laden: den eigenen Speicher lesen (die Merkzettel stellt erst der Start: aus dem Speicher, ohne ihn leer)."""
        try:
            self._gespeichert = await self._speicher.async_load()
        except Exception as err:  # noqa: BLE001 - ohne Speicher kennt FOXhome die Merkzettel nicht: dann beginnt es nicht
            self.speicher_fehler = "%s: %s" % (type(err).__name__, err)
            _LOGGER.warning("FOXhome Fahrtenbuch: Speicher nicht gelesen (%s); FOXhome fuehrt das Fahrtenbuch nicht", self.speicher_fehler)

    def _daten(self) -> dict:
        return {"uebernommen": True, "seit": self.seit,
                "merkzettel": {rolle: getattr(self.z, rolle) for rolle in MERKZETTEL_ROLLEN} if self.z is not None else {},
                # Stufe 5c2a: Parkplatz und Versatz (bis dahin in HAs Helfern)
                "zahlen": {F.BREITE: self.z.breite, F.LAENGE: self.z.laenge} if self.z is not None else {},
                "km_versatz": {"wert": self.versatz, "geaendert": self.versatz_ts},
                "km_punkte": [list(p) for p in self.km_punkte],  # seit 16.12.2026 (Faktor der Strecke)
                "gespeichert": iso(self.uhr())}

    def _speichern(self) -> None:
        if self.z is not None and not self._entladen:
            self._speicher.async_delay_save(self._daten, 0)

    async def abschluss(self) -> None:
        """Beim Entladen: der letzte Stand in den Speicher; danach rechnet und schreibt diese Instanz nichts mehr (eine spaete Antwort
        von OpenStreetMap trifft niemanden)."""
        if self._entladen:
            return
        if self.z is not None:
            await self._speicher.async_save(self._daten())
        self._entladen = True

    def anmelden(self) -> List[Callable[[], None]]:
        """Hoert auf die Quellen bei HA und die Spur, die zwei Ereignisse von aussen, die gebundenen Rollen bei Baustein 1, den Start."""
        zustand = getattr(self.hass, "state", None)
        self._mitten = str(getattr(zustand, "value", zustand) or "").lower() == "running"
        self.gebunden = self.weiche.gebunden(LESER) if self.weiche is not None else {}
        ids = sorted({eid for rolle, eid in self.stellen.quellen.items() if rolle not in self.gebunden and rolle not in EIGENE_QUELLEN
                      and eid} | set(self.spur.ids()))
        ab = [async_track_state_change_event(self.hass, ids, self._quelle)]
        for typ, rolle in EXTERN.items():
            ab.append(self.hass.bus.async_listen(typ, self._hoerer(rolle)))
        if self.gebunden:
            ab.append(self.weiche.abonnieren(LESER, self._erzeugt))
        ab.append(self.hass.bus.async_listen(HA_HAELT_AN, self._stopp))
        ab.append(async_at_started(self.hass, self._start))
        ab += [self._wecker_aus, self._warten_aus]
        return ab

    @callback
    def _stopp(self, event=None) -> None:
        """HA haelt an: die Laeufe enden wie die der Automationen (der Kern bekommt stopp, HA beendet laufende Skripte); die Merkzettel
        stehen schon im Speicher. Danach rechnet und schreibt diese Instanz nichts mehr (eine spaete Antwort trifft niemanden)."""
        if self._entladen:
            return
        if self.z is not None:
            jetzt = self._zeit(event) if event is not None else self.uhr()
            self.z = F.schritt(self.z, self.quellen(jetzt), F.Ereignis("stopp")).zustand
        self._entladen = True
        self._spur_offen = []
        self._wecker_aus()
        self._warten_aus()

    def _wecker_aus(self) -> None:
        if self._wecker_ab is not None:
            self._wecker_ab()
        self._wecker_ab = None
        self._wecker_ts = None

    def _warten_aus(self) -> None:
        self._wartet = False
        if self._warten_ab is not None:
            self._warten_ab()
        self._warten_ab = None

    @callback
    def _start(self, _hass=None) -> None:
        """HA ist gestartet (oder lief schon): die Merkzettel aus dem Speicher, ohne ihn leer (bis Stufe 5c2b einmal aus HAs Helfern);
        seit Stufe 5c2a ebenso Parkplatz und Versatz (bis dahin las FOXhome sie bei jedem Start aus HAs Helfern, die es selbst schrieb).
        Dann wartet er auf Baustein 1 (Quellenweiche)."""
        if self.speicher_fehler is not None or self._entladen:
            return
        g = self._gespeichert
        if isinstance(g, dict) and g.get("uebernommen") and isinstance(g.get("merkzettel"), dict):
            merk = {rolle: str(g["merkzettel"].get(rolle) or "") for rolle in MERKZETTEL_ROLLEN}
            self.seit = g.get("seit")
            self.merkzettel_von = "speicher"
        else:
            merk = {rolle: "" for rolle in MERKZETTEL_ROLLEN}
            self.seit = iso(self.uhr())
            self.merkzettel_von = "vorgabe"
        zahlen = self._zahlen_laden(g)
        self.z = F.Zustand(aus=AUS, bereit=False, **merk, **zahlen)
        self._speichern()
        self._liefern(self.uhr())
        if self.gebunden and not self.weiche.bereit(LESER):
            # Quellenweiche: erst wenn Baustein 1 seine Werte hat (in HA stehen Helfer und Vorlagen vor dem Start der Automationen)
            self._wartet = True
            self._warten_ab = async_call_later(self.hass, WEICHE_WARTEN_S, self._nicht_mehr_warten)
            self.weiche.wenn_bereit(LESER, self._erzeuger_bereit)
            return
        self._bereit_machen()

    def _zahlen_laden(self, g: Any) -> Dict[str, str]:
        """Stufe 5c2a: Parkplatz und Versatz aus dem Speicher; kennt er sie nicht, die Vorgabe 0 (wie ein neuer Helfer; bis Stufe 5c2b
        vorher einmal aus HAs Helfern, der letzte Wechsel des Versatzes war dann der des Helfers)."""
        gesp = g.get("zahlen") if isinstance(g, dict) else None
        kv = g.get("km_versatz") if isinstance(g, dict) else None
        # seit 16.12.2026 die Punkte des Faktors; ein Speicher von davor kennt sie nicht, dann lernt FOXhome sie neu
        self.km_punkte = F.km_punkte_lesen(g.get("km_punkte") if isinstance(g, dict) else None)
        if isinstance(gesp, dict) and isinstance(kv, dict):
            zahlen = {r: zahl_text(gesp.get(r), F.ZAHL_GRENZEN[r]) for r in (F.BREITE, F.LAENGE)}
            versatz = zahl_text(kv.get("wert"), F.VERSATZ_GRENZEN)
            seit = _zahl(kv.get("geaendert"))
            if None not in zahlen.values() and versatz is not None and seit is not None:
                self.versatz, self.versatz_ts = versatz, seit
                self.zahlen_von = {F.BREITE: "speicher", F.LAENGE: "speicher", "km_versatz": "speicher"}
                return zahlen
        self.versatz, self.versatz_ts = "0.0", self.uhr()
        self.zahlen_von = {F.BREITE: "vorgabe", F.LAENGE: "vorgabe", "km_versatz": "vorgabe"}
        return {F.BREITE: "0.0", F.LAENGE: "0.0"}

    def _erzeuger_bereit(self) -> None:
        if not self._wartet:
            return  # schon ohne Baustein 1 begonnen (WEICHE_WARTEN_S) oder entladen
        self._warten_aus()
        self._bereit_machen()

    @callback
    def _nicht_mehr_warten(self, _jetzt=None) -> None:
        self._warten_ab = None
        if not self._wartet:
            return
        self._wartet = False
        self.weiche_fehler = f"Baustein 1 nach {WEICHE_WARTEN_S:.0f} s nicht bereit, Start ohne seine Werte"
        _LOGGER.warning("FOXhome Fahrtenbuch: Quellenweiche, %s", self.weiche_fehler)
        self._bereit_machen()

    def _bereit_machen(self) -> None:
        if self._entladen:
            return
        jetzt = self.uhr()
        for eid in self.spur.ids():
            self.spur.neu(eid, self.hass.states.get(eid))
        self.bereit = True
        self.gestartet_ts = jetzt
        self.anfang = "angehaengt" if self._mitten else "start"
        self._schritt(F.Ereignis("anhaengen" if self._mitten else "start"), jetzt)
        wartend, self._wenn_bereit = self._wenn_bereit, []
        for fortsetzen in wartend:
            fortsetzen()
        self._werte_melden()
        self.hass.async_create_task(self._verlauf_laden(jetzt), name="foxhome_fahrtenbuch_spur")

    async def _verlauf_laden(self, jetzt: float) -> None:
        """Die aelteren Zeilen der Spur aus dem Recorder, je Abschnitt (einmal je Start), wie bis Stufe 2d, Schritt 8 der Schatten:
        get_significant_states mit jeder Zeile und dem Stand am Anfang des Fensters."""
        try:
            from homeassistant.components.recorder import get_instance
            from homeassistant.components.recorder.history import get_significant_states
        except ImportError:
            self.spur.geladen = None
            return
        if "recorder" not in getattr(self.hass.config, "components", ()):
            self.spur.geladen = None
            return
        try:
            for rolle, liste in self.spur.abschnitte.items():
                for i, (eid, _attr, ab, bis) in enumerate(liste):
                    von = jetzt - self.stellen.spur_dauer.get(eid, SPUR_S)
                    von = von if ab is None else max(von, ab)
                    oben = jetzt if bis is None else min(jetzt, bis)
                    if oben <= von:
                        continue  # der Abschnitt liegt vor dem Fenster der Skripte
                    zustaende = await get_instance(self.hass).async_add_executor_job(
                        get_significant_states, self.hass, datetime.fromtimestamp(von, tz=timezone.utc),
                        datetime.fromtimestamp(oben, tz=timezone.utc), [eid], None, True, False, False, False)
                    if self._entladen:
                        return
                    self.spur.aus_verlauf(rolle, i, (zustaende or {}).get(eid, []))
            self.spur.geladen = True
        except Exception as err:  # noqa: BLE001 - ohne Verlauf rechnet FOXhome mit den Zeilen seit dem Start weiter
            self.spur.geladen = False
            _LOGGER.warning("FOXhome Fahrtenbuch: Verlauf nicht gelesen (%s)", type(err).__name__)

    # ------------------------------------------------------------------------------------------------------------------
    # Quellen und Ereignisse
    def quellen(self, jetzt: float) -> F.Quellen:
        werte = {}
        for rolle, eid in self.stellen.quellen.items():
            if rolle in self.gebunden:
                werte[rolle] = stand_aus_wert(rolle, self.weiche.wert(*self.gebunden[rolle]))
            elif rolle in EIGENE_QUELLEN:
                werte[rolle] = self._versatz_stand()
            else:
                werte[rolle] = stand_aus(self.hass.states.get(eid)) if eid else None  # ohne Entitaet (nur im Prozess, kein Erzeuger)
        # seit 16.12.2026 der Faktor der Strecke; aus mit dem km-Abgleich (der Pruefstand der Gegenprobe rechnet wie HAs Automationen)
        faktor = F.km_faktor(self.km_punkte) if self.km_abgleich_an else None
        return F.Quellen(jetzt=jetzt, namen=self.stellen.namen, km_faktor=faktor, **werte)

    def _versatz_stand(self) -> Optional[F.Stand]:
        """Stufe 5c2a: der eigene Versatz als Stand wie bis dahin der Helfer (Text, letzter Wechsel); None vor dem Start."""
        if self.versatz is None:
            return None
        t = self.versatz_ts or 0.0
        return F.Stand(self.versatz, {}, t, t, t)

    def _versatz_setzen(self, text: str, jetzt: float) -> None:
        """Stufe 5c2a: ein neuer Versatz in den Speicher und als Wechsel der Quelle in den Kern, wie bis dahin der Wechsel des Helfers
        (ein Lauf wartet vielleicht auf den km-Stand). Mitten in einem Schritt kommt der Wechsel gleich danach (_nachher)."""
        alt = self._versatz_stand()
        self.versatz, self.versatz_ts = text, jetzt
        self._speichern()
        self._schritt(F.Ereignis("wechsel", quelle="km_versatz", alt=alt, neu=self._versatz_stand()), jetzt)

    # Bis Stufe 5c2b (12.12.2026) stand hier _helfer_geaendert: Aenderungen an den drei alten Helfern (Breite, Laenge, Versatz des
    # Trackers) von Hand oder von einer Automation nahm FOXhome wie bis 5c2a (Zaehler helfer_uebernommen in der Anzeige).

    @callback
    def _quelle(self, event) -> None:
        d = event.data
        eid, alt, neu = d.get("entity_id"), d.get("old_state"), d.get("new_state")
        self.spur.neu(eid, neu)
        rolle = self._rolle.get(eid)
        if not self.bereit or rolle is None or rolle in self.gebunden or neu is None:
            return
        self._schritt(F.Ereignis("wechsel", quelle=rolle, alt=stand_aus(alt), neu=stand_aus(neu)), self._zeit(event))

    @callback
    def _erzeugt(self, rolle: str, alt: Optional[Wert], neu: Wert, jetzt: float) -> None:
        """Quellenweiche: ein Wechsel bei Baustein 1 im Prozess, wie heute der Wechsel der alten Entitaet in HA."""
        if not self.bereit:
            return
        self._schritt(F.Ereignis("wechsel", quelle=rolle, alt=stand_aus_wert(rolle, alt), neu=stand_aus_wert(rolle, neu)), jetzt)

    def _hoerer(self, rolle: str) -> Callable[[Any], None]:
        @callback
        def hoeren(event) -> None:
            """Ein Ereignis von aussen (Kurzbefehl, von Hand): wie die Automationen es nehmen."""
            if not self.bereit:
                return
            jetzt = self._zeit(event)
            self._schritt(F.Ereignis("ereignis", quelle=rolle, daten=_klar(dict(getattr(event, "data", None) or {})), gefeuert=jetzt),
                          jetzt)
        return hoeren

    @callback
    def _termin(self, jetzt) -> None:
        self._wecker_ab = None
        self._wecker_ts = None
        if not self.bereit or self.z is None:
            return
        t = _ts(jetzt)
        termin = F.naechster_termin(self.z, self.quellen(t))
        spur = min(self._spur_offen, key=lambda x: (x[0], x[1])) if self._spur_offen else None
        if spur is not None and spur[0] <= t + 1e-6 and (termin is None or spur[0] <= termin):
            self._spur_offen.remove(spur)  # wie in der Gegenprobe: bei gleicher Zeit zuerst die Antwort, dann der Termin
            self._schritt(F.Ereignis("antwort", frage=spur[1], daten=spur[2]), max(t, spur[0]))
        elif termin is not None and termin <= t + 1e-6:
            self._schritt(F.Ereignis("zeit"), max(t, termin))
        self.spur.kuerzen(t)
        self._wecker()

    def _zeit(self, event) -> float:
        zeit = getattr(event, "time_fired", None)
        return _ts(zeit) if zeit is not None else self.uhr()

    def _wecker(self) -> None:
        kandidaten = [x[0] for x in self._spur_offen]
        if self.z is not None and self.bereit and not self._entladen:
            t = F.naechster_termin(self.z, self.quellen(self.uhr()))
            if t is not None:
                kandidaten.append(t)
        termin = min(kandidaten) if kandidaten and not self._entladen else None
        if termin == self._wecker_ts:
            return
        self._wecker_aus()
        if termin is not None:
            self._wecker_ab = async_track_point_in_utc_time(self.hass, self._termin, datetime.fromtimestamp(termin, tz=timezone.utc))
            self._wecker_ts = termin

    # ------------------------------------------------------------------------------------------------------------------
    # Rechnen und Ausfuehren
    def _schritt(self, ereignis: F.Ereignis, jetzt: float) -> None:
        """Ein Ereignis in den Kern; seine Aufrufe fuehrt FOXhome aus (Kalender, Meldung, Parkplatz ueber den Ausfuehrer, Fragen selbst),
        die Merkzettel stehen danach im eigenen Speicher. Was waehrend des Schritts kommt, ist der naechste Schritt."""
        if self.z is None or self._entladen:
            return
        if self._in_schritt:
            self._nachher.append(ereignis)
            return
        self._in_schritt = True
        try:
            warteschlange = [ereignis]
            while warteschlange:
                e = warteschlange.pop(0)
                vorher = self.z
                try:
                    ergebnis = F.schritt(self.z, self.quellen(jetzt), e)
                except Exception as err:  # noqa: BLE001 - ein Rechenfehler darf Home Assistant nicht stoeren
                    self.ausnahmen += 1
                    self.fehler = f"{type(err).__name__}: {err}"
                    _LOGGER.warning("FOXhome Fahrtenbuch: %s bei %s", self.fehler, e.art)
                    self._eintragen(e.art, "Ausnahme")
                    break
                self.z = ergebnis.zustand
                for a in ergebnis.aufrufe:
                    self._ausfuehren(a)
                if e.art == "wechsel" and e.quelle == "eu_km":
                    self._km_abgleichen(e, jetzt)
                if any(getattr(vorher, rolle) != getattr(self.z, rolle) for rolle in (*MERKZETTEL_ROLLEN, F.BREITE, F.LAENGE)):
                    self._speichern()  # seit Stufe 5c2a auch der Parkplatz
                self._liefern(jetzt)
                warteschlange.extend(self._nachher)
                self._nachher = []
        finally:
            self._in_schritt = False
        self._wecker()
        self._werte_melden()

    def _ausfuehren(self, a: F.Aufruf) -> None:
        """Ein Aufruf des Kerns: Kalender und Meldung ueber den Ausfuehrer, Fragen selbst. Merkzettel und seit Stufe 5c2a der Parkplatz
        stehen schon im Zustand des Kerns (und nach dem Schritt im Speicher); Ereignisse und Skripte rechnet der Kern im Prozess."""
        if a.art == "frage":
            self._frage(a, a.inhalt)
            return
        if a.art not in ("kalender", "meldung", "zahl"):
            return
        d = a.inhalt
        if a.art == "zahl":
            lo, hi = F.ZAHL_GRENZEN[a.ziel]
            wert = _zahl(d.get("value"))
            if wert is None or not lo <= wert <= hi:
                self.ausserhalb += 1  # wie bis 5c2a in HA (der Helfer warf): der Parkplatz bleibt, der Kern beendet den Lauf selbst
                return
            self.aufrufe["zahl"] += 1  # Stufe 5c2a: kein Helfer mehr, der Kern hat ihn schon gesetzt
            self._eintragen("zahl", "gespeichert")
            return
        if a.art == "kalender" and not self.stellen.kalender:
            # seit Stufe 6f: ohne Kalender in der Einrichtung traegt das Fahrtenbuch keine Fahrt ein; kein Fehler, nur gezaehlt
            self.ohne_kalender += 1
            self._eintragen("kalender", "ohne Kalender")
            return
        if a.art == "kalender":
            gerufen = self.ausfuehrer.rufen("calendar", "create_event", {"entity_id": self.stellen.kalender,
                                                                         **{k: d[k] for k in KALENDER_FELDER if k in d}})
        else:
            gerufen = self.ausfuehrer.meldung_zeigen(d.get("title"), d.get("message"), d.get("notification_id"))
        if gerufen:
            self.aufrufe[a.art] += 1
        else:
            self.nicht_gerufen += 1
        self._eintragen(a.art, "gerufen" if gerufen else "nicht gerufen")

    def _km_abgleichen(self, e: F.Ereignis, jetzt: float) -> None:
        """Seit 11.12.2026 (Plan docs/gliederung_plan_2026-12-08.md, "Danach", nach Stufe 3): Ein neuer EU-Wert,
        im Stand aufgenommen, stellt den Versatz des Trackers nach (F.km_abgleich), damit der km-Stand dem Tacho folgt; dazwischen zaehlt
        der Tracker. Gerechnet nach dem Schritt, der den Wert gesehen hat; bis Stufe 5c2a geschrieben ueber den Ausfuehrer an den Helfer,
        seitdem in den eigenen Speicher (_versatz_setzen). Bis Stufe 5c2b galt ein von Hand (am alten Helfer) gesetzter Versatz sofort und
        blieb, bis ein EU-Wert im Stand um mindestens F.KM_ABGLEICH_AB abwich; seitdem stellt ihn nur der EU-Wert."""
        if not self.km_abgleich_an:
            return
        try:
            q = self.quellen(jetzt)
            punkt, _ = F.km_eu_punkt(self.z, q, e.alt, e.neu)
            versatz, grund = F.km_abgleich(self.z, q, e.alt, e.neu)
            if punkt is not None:  # seit 16.12.2026: jeder EU-Wert im Stand ist ein Punkt des Faktors der Strecke
                self.km_punkte = F.km_punkte_merken(self.km_punkte, jetzt, *punkt)
        except Exception as err:  # noqa: BLE001 - ein Rechenfehler darf Home Assistant nicht stoeren
            self.abgleich["ausnahmen"] += 1
            _LOGGER.warning("FOXhome Fahrtenbuch: km-Abgleich: %s", type(err).__name__)
            return
        self.abgleich["letzter"] = {"zeit": iso(jetzt), "grund": grund}
        if versatz is None:
            if punkt is not None:
                self._speichern()
            return
        self.abgleich["nachgestellt"] += 1
        _LOGGER.info("FOXhome Fahrtenbuch: km-Stand am EU-Wert ausgerichtet, Versatz %s -> %.3f km", self.versatz, versatz)
        self._eintragen("km_abgleich", "gespeichert")
        self._versatz_setzen(str(float(versatz)), jetzt)

    def _frage(self, a: F.Aufruf, d: Dict[str, Any]) -> None:
        """Die Spur aus dem Recorder, gelesen jetzt, gegeben SPUR_LATENZ_S spaeter; OpenStreetMap im Executor."""
        if a.ziel in ("spur_teilen", "spur_standzeit"):
            self.spur_fragen += 1
            if a.ziel == "spur_teilen":
                antwort = {"tracker": self.spur.antwort("tracker", d["ab_tracker"], a.zeit),
                           "schaetzung": self.spur.antwort("schaetzung", d["ab_schaetzung"], a.zeit)}
            else:
                antwort = {k: self.spur.antwort(k, d["ab"], a.zeit) for k in self.stellen.spur_standzeit}
            self._spur_offen.append((a.zeit + SPUR_LATENZ_S + F.SPAET, d["nr"], antwort))
            return
        if a.ziel != "osm":
            return
        self.osm["anfragen"] += 1
        self.hass.async_create_task(self._osm(d["nr"], d["lat"], d["lon"]), name="foxhome_fahrtenbuch_osm")

    async def _osm(self, nr: int, lat: float, lon: float) -> None:
        try:
            antwort = await self._osm_anfrage(lat, lon)
        except Exception as err:  # noqa: BLE001 - wie das Skript: der Kern nimmt dann den Rueckfall
            antwort = {"fehler": type(err).__name__}
        if not isinstance(antwort, dict):
            antwort = {"fehler": "keine Adresse"}  # Nominatim antwortet mit einem Objekt; alles andere: ohne Ort
        if "fehler" in antwort:
            self.osm["fehler"] += 1
        self._schritt(F.Ereignis("antwort", frage=nr, daten=antwort), self.uhr())

    async def _osm_anfrage(self, lat: float, lon: float) -> Any:
        """Die Anfrage im Executor (urllib, wie das Skript); die HA-Probe ersetzt sie (Antwort mit der Laufzeit des Pruefstands)."""
        return await self.hass.async_add_executor_job(self.osm_holen or osm_holen, lat, lon)

    # ------------------------------------------------------------------------------------------------------------------
    # Erzeuger der Quellenweiche (Baustein 1 liest die laufende Fahrt, seit Stufe 5c2a Baustein 2 den km-Stand)
    def geliefert(self, wert: str) -> Optional[Wert]:
        """Die laufende Fahrt wie in HAs Merkzettel, der km-Stand wie in der alten Vorlage: Text, letzter Wechsel; None vor dem Start."""
        return self._geliefert.get(wert)

    def abonnieren(self, rueckruf: Callable[[str, Optional[Wert], Wert, float], None]) -> Callable[[], None]:
        self._abonnenten.append(rueckruf)
        return lambda: self._abonnenten.remove(rueckruf) if rueckruf in self._abonnenten else None

    def wenn_bereit(self, fortsetzen: Callable[[], None]) -> None:
        if self.bereit:
            fortsetzen()
        else:
            self._wenn_bereit.append(fortsetzen)

    def _liefern(self, jetzt: float) -> None:
        """Je Wert (LIEFERT) ein geaenderter Text als Wechsel an die Leser, wie HA je Entitaet; der erste ist keiner (alt None)."""
        if self.z is None:
            return
        for wert, text in (("laufend", self.z.laufend), ("km_stand", self.km_stand_text())):
            alt = self._geliefert.get(wert)
            if alt is not None and alt.zustand == text:
                continue
            neu = Wert(text, jetzt, jetzt)
            self._geliefert[wert] = neu
            for rueckruf in list(self._abonnenten):
                try:
                    rueckruf(wert, alt, neu, jetzt)
                except Exception as err:  # noqa: BLE001 - ein Fehler beim Leser darf das Fahrtenbuch nicht stoeren
                    _LOGGER.warning("FOXhome Fahrtenbuch: Quellenweiche, Leser warf %s: %s", type(err).__name__, err)

    # ------------------------------------------------------------------------------------------------------------------
    # Anzeige
    def merkzettel(self) -> Dict[str, Any]:
        """Die 5 Merkzettel als Woerterbuecher (leer: None), fuer sensor.foxcar_fahrt (nicht im Recorder)."""
        aus: Dict[str, Any] = {}
        for rolle in MERKZETTEL_ROLLEN:
            text = getattr(self.z, rolle) if self.z is not None else ""
            try:
                wert = json.loads(text) if text else None
            except ValueError:
                wert = text
            aus[rolle] = wert
        return aus

    def fahrt(self) -> Optional[str]:
        """steht, faehrt (eine laufende Fahrt), wartet auf km (ein Wartezettel); None vor dem Start."""
        if self.z is None or not self.bereit:
            return None
        laufend = self.merkzettel()[F.LAUFEND]
        if isinstance(laufend, dict) and "b" in laufend:
            return "fährt"
        if self.z.wartet.startswith("{") or self.z.wartet2.startswith("{"):
            return "wartet auf km"
        return "steht"

    def km_stand_text(self) -> str:
        """Stufe 5c2a: der km-Stand wie die alte Vorlage (Zaehler des Trackers / 1000 plus Versatz, eine Stelle; ohne Zaehler oder vor
        dem Start unavailable)."""
        eid = self.stellen.quellen.get("tracker")
        if self.versatz is None or not eid:
            return "unavailable"
        return F.vorlage_km_stand(stand_aus(self.hass.states.get(eid)), self._versatz_stand())

    def km_faktor(self) -> Optional[float]:
        """Seit 16.12.2026: der Faktor der Strecke (EU-km je km des Trackers) aus den Punkten, None ohne (F.km_faktor); fuer die Anzeige
        und als Attribut von sensor.foxcar_fahrt (die Karte rechnet damit die Strecke einer wartenden Fahrt)."""
        return F.km_faktor(self.km_punkte)

    def km_stand(self) -> Optional[float]:
        """Fuer sensor.foxcar_km_stand: die Zahl, sonst None (vor dem Start, Tracker ohne Zaehler)."""
        return _zahl(self.km_stand_text()) if self.z is not None and self.bereit else None

    def parkplatz_lage(self) -> Optional[Tuple[float, float]]:
        """Fuer device_tracker.foxcar_parkplatz: die Lage vom Ende der letzten Fahrt (Breite, Laenge) wie die alte Vorlage; None vor dem
        Start oder ohne Lage (eine der beiden 0)."""
        return F.vorlage_parkplatz(self.z.breite, self.z.laenge) if self.z is not None and self.bereit else None

    def _werte_melden(self) -> None:
        jetzt = (self.bereit,) + ((*(getattr(self.z, r) for r in MERKZETTEL_ROLLEN), self.z.breite, self.z.laenge,
                                   self.km_stand_text(), self.km_faktor()) if self.z is not None else ())
        if jetzt == self._werte:
            return
        self._werte = jetzt
        for melden in list(self.werte_zuhoerer):
            melden()

    def _eintragen(self, art: str, ergebnis: str) -> None:
        self.letzte = (self.letzte + [{"zeit": iso(self.uhr()), "art": art, "ergebnis": ergebnis}])[-LETZTE_MAX:]

    def probleme(self) -> int:
        """Probleme seit dem Start: nicht gerufen, Ausnahmen des Kerns, Speicher nicht gelesen (seit Stufe 2d ohne blockiert); seit
        11.12.2026 auch ein km-Abgleich, der nicht geschrieben wurde oder nicht rechnete."""
        return (self.nicht_gerufen + self.ausnahmen + (1 if self.speicher_fehler else 0) + self.abgleich["nicht_gerufen"]
                + self.abgleich["ausnahmen"])

    def anzeige(self) -> dict:
        """Zaehler, Zeiten und Namen, keine Werte (keine Orte, keine Position), fuer Pruefungen und Proben (bis Stufe 2c am Sensor des
        Schattens)."""
        return {"bereit": self.bereit, "seit": self.seit, "merkzettel_von": self.merkzettel_von, "anfang": self.anfang,
                "gestartet": iso(self.gestartet_ts), "aufrufe": dict(self.aufrufe), "nicht_gerufen": self.nicht_gerufen,
                "ohne_kalender": self.ohne_kalender,
                "ausserhalb": self.ausserhalb, "ausnahmen": self.ausnahmen, "osm": dict(self.osm), "spur_fragen": self.spur_fragen,
                "spur_aus_dem_recorder": self.spur.geladen, "gebunden": sorted(self.gebunden), "weiche_fehler": self.weiche_fehler,
                "speicher_fehler": self.speicher_fehler, "fehler": self.fehler,
                "laeufe": None if self.z is None else sorted(f"{x.aut}:{x.stelle}" for x in self.z.laeufe),
                "letzte": list(self.letzte), "km_abgleich": dict(self.abgleich),
                # seit 16.12.2026: der Faktor der Strecke (None: die Strecke bleibt beim Tracker) und wie viele Punkte ihn tragen
                "km_faktor": self.km_faktor(), "km_punkte": len(self.km_punkte),
                # seit Stufe 5c2a: woher Parkplatz und Versatz beim Start kamen ("speicher" oder "vorgabe"; ohne Werte, keine Lage)
                "zahlen_von": dict(self.zahlen_von)}
