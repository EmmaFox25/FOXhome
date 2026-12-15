"""FOXhome, Baustein 6b uebernommen (vorbereitet 03.12.2026, uebernommen 06.12.2026): FOXsuns eigene Solarprognose.

Plan Baustein 6 (angenommen am 02.12.2026) und docs/uebernahme_baustein6_vorbereitung_2026-12-03.md, Punkt 3: Mit der Einstellung
uebernahme_quellen rechnet FOXhome die Prognose selbst, eins zu eins wie FOXcore. Seit Stufe 2d der Gliederung, Schritt 8 (10.12.2026)
immer, und ohne den Schatten: die Einrichtung legt die eigene Prognose selbst an (Feld prognose des Lesesystems). Bis dahin entstand sie
im Schatten der Prognose (schatten_prognose.PrognoseSchatten), der ohne die Einstellung FOXcore mitlas und nachrechnete; von ihm bleiben
in schatten_prognose.py nur die Hilfen, die diese Datei liest (OPTIONEN, _ort, lernfaktor_rechnen).

Was FOXcore tat und hier steht (Commit 6fb9aec; die Rechnung selbst ist der Kern kern/prognose.py, erzeugt aus ha_forecast.py):
  Abruf        _async_get_json, _async_cached_json und die erste Haelfte von _async_open_meteo_snapshot: HAs gemeinsame aiohttp-Sitzung
               (async_get_clientsession), 15 s Zeitgrenze, "Accept: application/json", FOXcores Wortlaut der Fehler. Ein Cache je Instanz
               mit der monotonen Uhr des Abrufs und dem Ortsdatum (eine Antwort von 23:45 gilt um 00:05 nicht mehr), Mindestalter 30 min.
               Je Takt jede verschiedene Adresse einmal (#241), in der Reihenfolge der Flaechen; nach dem ersten Fehler holt der Takt
               nichts mehr. Ein Fehler wird nicht gespeichert.
  Plan-Runde   _async_plan_runde: leerer Cache, erst die Plan-Flaechen, dann die heutigen auf derselben Instanz (eine Adresse, die beide
               brauchen, einmal); faellt der Plan aus, holt die Runde die heutigen nicht. Dauer und Alter misst die monotone Uhr.
  Zeitplan     __init__.py: drei Koordinatoren von HA (DataUpdateCoordinator, derselbe Zeitplan wie FOXcores FoxcoreCoordinator):
               die Prognose alle 900 s, der Lernfaktor alle 30 s wie FOXdures Koordinator, der Plan alle 3600 s. Beim Start laufen alle drei
               einmal in FOXcores Reihenfolge (forecast, foxdure, forecast_plan), dann haengen die Lauscher an (damit plant HA den Takt,
               wie bei FOXcore mit den Sensoren), und 30 s spaeter laeuft die Prognose noch einmal (_refresh_forecast_later).
  Lernfaktor   FOXdures Regel (ha_foxdure.py 10289-10303, kern/prognose_anzeige.solar_lernfaktor) mit FOXdures Zeit (UTC, frueh im
               Takt), aber aus FOXhomes Verlauf (6a, .storage/foxhome_verlauf.db, nur lesend), erst wenn der Merker der Uebergabe steht.
               Vorher kein Lernfaktor (der Plan zeigt dann keinen, wie FOXcore vor FOXdures erstem Takt).
  Einstellung  Die vier Schluessel der Prognose (Flaechen und PR, Plan, beide Stichtage) einmal und nur lesend aus FOXcores Eintrag in
               FOXhomes eigene Ablage (.storage/foxhome.prognose), danach nur die Kopie. Ohne Standort: latitude, longitude,
               location_name und location_query bleiben draussen. Der Standort kommt beim Start aus HAs Heimatort, auf 0,01 Grad (wie der
               Kern ihn ohnehin weitergibt), und nur, wenn FOXcores Einstellung einen hatte. Fehlt FOXcores Eintrag beim ersten Mal, bleibt
               die Prognose aus (Sensoren nicht verfuegbar) bis zum naechsten Start.
               Seit Stufe 6g (15.12.2026) gehen die Flaechen der Einrichtung vor (Teile "Sonne", kern/einrichtung.flaechen): Gibt es
               welche, rechnet die Prognose mit ihnen am Standort aus HAs Heimatort (einstellung_aus_flaechen, "quelle" einrichtung).
               Guete, Zeitzone und der Plan bleiben aus der gespeicherten Einstellung; der Stichtag rueckt nur vor, wenn sich die
               Flaechen aendern. Die vorige Einstellung (bei der Anlage FOXcores Kopie) bleibt unter "vorher" und gilt wieder, wenn kein
               Teil "Sonne" mehr da ist; ohne sie sucht die Prognose wie vorher FOXcores Eintrag.

Wo es von FOXcore abweicht (bewusst):
  - Der erste Lauf blockiert die Einrichtung nicht (eine Aufgabe im Hintergrund; FOXcore wartete im Setup).
  - Der Lernfaktor laeuft nur im Takt von 30 s; FOXdure rechnet dazu bei jedem Wert des Netzzaehlers (rund alle 3 s). Die Zahl aendert
    sich nur, wenn sich Zeilen oder das UTC-Datum aendern; der Plan liest sie stuendlich.
  - Das Ende der Plan-Runde misst FOXhome vor der Rechnung (FOXcore danach; der Unterschied ist die Rechenzeit, unter 0,1 s).
  - Kommt eine Plan-Antwort an, bricht aber erst die Rechnung, holt die Runde die heutigen Flaechen noch (FOXcore rechnet den Plan vor
    dem zweiten Abruf). Die Runde faellt in beiden mit demselben Fehler aus; FOXhome hat nur mehr geholt.
  - Fehlertexte ohne Adresse: aiohttp nennt in manchen Texten die Adresse mit dem Standort. Sie wird zu "<adresse>", eine Zahl nahe am
    Standort zu "<zahl>"; sonst bleibt FOXcores Wortlaut (auch in api_error und in den Warnungen des Kerns).
  - Eine Ausnahme im Takt (ein Fehler im Code, nicht ein Abruffehler: den faengt der Kern) meldet HA ohne ihren Text (UpdateFailed mit Art
    und Stelle), FOXcore mit Text und Rueckverfolgung.
  - location_name und location_query sind leer (FOXcore: die Adresse aus seiner Einstellung).

Datenschutz: Die Adressen der Abrufe tragen den Standort; sie stehen nur im Speicher (Cache) und in den Daten, die FOXcores Sensoren
genauso zeigen (url je Flaeche, latitude und longitude, auf 0,01 Grad). Geloggt wird keine Adresse und kein Standort. In HA wird nichts
gesetzt, gerufen oder gefeuert (V13).
"""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import os
import re
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from functools import partial
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from aiohttp import ClientError

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .kern import prognose as K
from .kern import prognose_anzeige as KA
from .schatten_prognose import OPTIONEN, _ort, lernfaktor_rechnen
from .schatten_verlauf import EIGENE_DATEI as VERLAUF_DATEI, MERKER, MODUS_UEBERNOMMEN

_LOGGER = logging.getLogger(__name__)

FOXCORE = "foxcore"
ECHT = KA.PROGNOSE                     # COORD_FORECAST
PLAN = KA.PLAN                         # COORD_FORECAST_PLAN
LERNFAKTOR = "lernfaktor"              # an der Stelle von COORD_FOXDURE (nur der Lernfaktor)
REIHENFOLGE = (ECHT, LERNFAKTOR, PLAN)  # FOXcores erste Auffrischungen: forecast vor foxdure, forecast_plan am Ende
LERNFAKTOR_TAKT_S = 30                 # DEFAULT_FOXDURE_INTERVAL
ZWEITER_LAUF_S = 30                    # __init__._refresh_forecast_later
ABRUF_GRENZE_S = 15                    # _async_get_json: asyncio.timeout(15)
EINSTELLUNG_SCHLUESSEL = "foxhome.prognose"
EINSTELLUNG_VERSION = 1
STANDORT_SCHLUESSEL = frozenset({"latitude", "longitude", "location_name", "location_query"})
_ADRESSE = re.compile(r"[A-Za-z][A-Za-z0-9+.\-]*://[^\s'\"<>]+")
_KOMMAZAHL = re.compile(r"-?\d+\.\d+")
STANDORT_NAEHE = 0.06                  # so nah am Standort (Grad) wird eine Kommazahl in einem Fehlertext zu "<zahl>"


def _iso(ts: Optional[float]) -> Optional[str]:
    return None if ts is None else datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")


def maskieren(text: Any, standort: Sequence[Any] = ()) -> str:
    """Ein Fehlertext ohne Adresse und ohne Kommazahl nahe am Standort. Alles andere bleibt Wort fuer Wort."""
    aus = _ADRESSE.sub("<adresse>", str(text))
    orte = [float(w) for w in standort if isinstance(w, (int, float)) and not isinstance(w, bool)]
    if not orte:
        return aus

    def zahl(treffer: "re.Match[str]") -> str:
        wert = float(treffer.group(0))
        return "<zahl>" if any(abs(wert - ort) < STANDORT_NAEHE for ort in orte) else treffer.group(0)

    return _KOMMAZAHL.sub(zahl, aus)


# Die Kopfzeilen jedes Abrufs bei Open-Meteo: JSON und FOXhomes eigene, allgemeine Kennung ohne Kontaktdaten (Stufe 6b der Gliederung)
KOPF = {"Accept": "application/json", "User-Agent": "FOXhome-Prognose"}


async def json_holen(sitzung: Any, url: str) -> Dict[str, Any]:
    """FOXcores _async_get_json, Wort fuer Wort (15 s, Accept, die drei Fehler), seit Stufe 6b mit FOXhomes Kennung (KOPF). Die Adresse
    traegt den Standort: nie ausgeben."""
    try:
        async with asyncio.timeout(ABRUF_GRENZE_S):
            response = await sitzung.get(url, headers=KOPF)
            async with response:
                if response.status >= 400:
                    text = await response.text()
                    raise RuntimeError(f"Open-Meteo HTTP {response.status}: {text[:160]}")
                data = await response.json(content_type=None)
    except (ClientError, TimeoutError, asyncio.TimeoutError) as err:
        raise RuntimeError(f"Open-Meteo nicht erreichbar: {err}") from err
    if not isinstance(data, dict):
        raise RuntimeError("Open-Meteo lieferte keine JSON-Struktur")
    return data


class Abruf:
    """Der Abruf einer Instanz mit ihrem Cache (FOXcore: _response_cache je HomeAssistantSolarForecast): je Adresse die monotone Uhr nach
    dem Abruf, das Ortsdatum und die Antwort. Die Adressen bleiben im Speicher."""

    def __init__(self, sitzung: Callable[[], Any], mono: Callable[[], float], standort: Callable[[], Sequence[Any]]) -> None:
        self._sitzung = sitzung
        self._mono = mono
        self._standort = standort
        self.cache: Dict[str, Tuple[float, str, Dict[str, Any]]] = {}
        self.abrufe = 0
        self.aus_cache = 0
        self.fehler = 0

    def leeren(self) -> None:
        self.cache.clear()

    async def json(self, url: str, ortsdatum: str) -> Dict[str, Any]:
        """FOXcores _async_cached_json: aus dem Cache nur mit gleichem Ortsdatum und juenger als 30 min, sonst neu (die Uhr nach dem
        Abruf). Ein Fehler kommt mit FOXcores Wortlaut, ohne Adresse und Standort (maskieren)."""
        eintrag = self.cache.get(url)
        if eintrag is not None:
            abgerufen, datum, daten = eintrag
            if datum == ortsdatum and self._mono() - abgerufen < K.OPEN_METEO_MIN_FETCH_INTERVAL:
                self.aus_cache += 1
                return daten
        self.abrufe += 1
        try:
            daten = await json_holen(self._sitzung(), url)
        except Exception as err:  # noqa: BLE001 - jeder Fehler des Abrufs geht als Antwort der Flaeche an den Kern
            self.fehler += 1
            raise RuntimeError(maskieren(err, self._standort())) from None
        self.cache[url] = (self._mono(), ortsdatum, daten)
        return daten

    async def antworten(self, paare: Sequence[Tuple[Any, str]], ortsdatum: str) -> Tuple[List[Any], Optional[float]]:
        """Je Flaeche die Antwort oder die Ausnahme ihres Abrufs, in der Reihenfolge der Flaechen (kern/prognose.abrufe). Jede verschiedene
        Adresse einmal; nach dem ersten Fehler holt FOXcore nichts mehr, die restlichen Adressen tragen dieselbe Ausnahme (der Kern wirft
        die erste). Dazu die Uhr der aeltesten benutzten Antwort (FOXcore: _letzte_antwort_mono), nur ohne Fehler."""
        je_adresse: Dict[str, Any] = {}
        fehler: Optional[BaseException] = None
        for _, url in paare:
            if url in je_adresse:
                continue
            if fehler is not None:
                je_adresse[url] = fehler
                continue
            try:
                je_adresse[url] = await self.json(url, ortsdatum)
            except Exception as err:  # noqa: BLE001
                fehler = err
                je_adresse[url] = err
        aelteste = None
        if fehler is None:
            uhren = [self.cache[url][0] for url in je_adresse if url in self.cache]
            aelteste = min(uhren) if uhren else None
        return [je_adresse[url] for _, url in paare], aelteste


def merker_gesetzt(pfad: str) -> bool:
    """Steht in FOXhomes Verlauf der Merker der Uebernahme (Modus uebernommen und eine Uebergabe; schatten_verlauf), nur lesend?"""
    if not os.path.exists(pfad):
        return False
    con = sqlite3.connect(f"file:{pfad}?mode=ro", uri=True, timeout=1.0)
    try:
        if con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (MERKER,)).fetchone() is None:
            return False
        merker = {str(r[0]): json.loads(r[1]) for r in con.execute(f"SELECT schluessel, wert FROM {MERKER}")}
    finally:
        con.close()
    return merker.get("modus") == MODUS_UEBERNOMMEN and bool(merker.get("uebergabe"))


def lernfaktor_eigen(pfad: str, optionen: Sequence[Any], ersatz: Any, ts: float, uhr: Callable[[], float]) -> Dict[str, Any]:
    """Im Executor: FOXdures Lernfaktor aus FOXhomes Verlauf zur Zeit ts (UTC), erst ab dem Merker; vorher None."""
    if not merker_gesetzt(pfad):
        return {"ergebnis": None, "merker": False}
    erg = lernfaktor_rechnen(pfad, optionen, ersatz, ts, uhr)
    return {"ergebnis": erg["ergebnis"], "merker": True, "lesefehler": erg["fehler"]}


def einstellung_kopieren(options: Any, modified_at: Any, ts: float) -> Dict[str, Any]:
    """Die vier Schluessel der Prognose aus FOXcores Optionen, tief kopiert und ohne Standort, dazu ob FOXcore einen Standort hatte und
    modified_at (FOXdures Ersatz des Stichtags). FOXcores Optionen werden nur gelesen."""
    optionen: Dict[str, Any] = {}
    mit_standort = False
    for schluessel in OPTIONEN:
        wert = options.get(schluessel) if hasattr(options, "get") else None
        if wert is None:
            continue
        wert = copy.deepcopy(wert)
        if isinstance(wert, dict):
            if schluessel == K.CONF_SOLAR_FORECAST:
                mit_standort = K._number(wert.get("latitude")) is not None and K._number(wert.get("longitude")) is not None
            wert = {k: v for k, v in wert.items() if k not in STANDORT_SCHLUESSEL}
        optionen[schluessel] = wert
    return {"optionen": optionen, "mit_standort": mit_standort,
            "stichtag_ersatz": modified_at.isoformat() if isinstance(modified_at, datetime) else None,
            "uebernommen_um": _iso(ts)}


def _gueltig(gespeichert: Any) -> bool:
    return isinstance(gespeichert, dict) and isinstance(gespeichert.get("optionen"), dict)


QUELLE_EINRICHTUNG = "einrichtung"  # Stufe 6g: die Einstellung kommt aus den Flaechen der Einrichtung
UEBERNOMMEN_AUS_ALT = ("timezone", "performance_preset", "performance_factor")  # was eine Einstellung aus Flaechen von der alten nimmt


def einstellung_aus_flaechen(flaechen: Sequence[Dict[str, Any]], gespeichert: Any, jetzt: datetime) -> Dict[str, Any]:
    """Stufe 6g: die Einstellung aus den Flaechen der Einrichtung (kern/einrichtung.flaechen), im Format der Kopie aus FOXcore: die
    Prognose mit allen Flaechen (Open-Meteo, eingeschaltet), am Standort aus HAs Heimatort (mit_standort). Zeitzone und Guete
    (UEBERNOMMEN_AUS_ALT), der Plan und beide Stichtage bleiben aus der gespeicherten Einstellung, wenn es eine gibt. Der Stichtag der
    Prognose rueckt wie bei FOXcore nur vor, wenn sich ihre Einstellung aendert (kern/prognose.prognose_stichtag_fortschreiben): dieselben
    Flaechen noch einmal kosten den Lernfaktor keinen Tag. Kam die gespeicherte nicht aus der Einrichtung (bei der Anlage FOXcores
    Kopie), bleibt sie unter "vorher"; kam sie aus der Einrichtung, bleibt deren "vorher"."""
    alt = gespeichert if _gueltig(gespeichert) else None
    alt_optionen = dict(alt["optionen"]) if alt is not None else {}
    alt_prognose = alt_optionen.get(K.CONF_SOLAR_FORECAST)
    alt_prognose = alt_prognose if isinstance(alt_prognose, dict) else {}
    prognose: Dict[str, Any] = {"source": "open_meteo", "enabled": True}
    for schluessel in UEBERNOMMEN_AUS_ALT:
        if alt_prognose.get(schluessel) is not None:
            prognose[schluessel] = copy.deepcopy(alt_prognose[schluessel])
    prognose["surfaces"] = [copy.deepcopy(dict(f)) for f in flaechen]
    optionen: Dict[str, Any] = {K.CONF_SOLAR_FORECAST: prognose}
    for schluessel in OPTIONEN[1:]:
        if alt_optionen.get(schluessel) is not None:
            optionen[schluessel] = copy.deepcopy(alt_optionen[schluessel])
    optionen = K.prognose_stichtag_fortschreiben(alt_optionen, optionen, jetzt)
    einstellung: Dict[str, Any] = {"optionen": optionen, "mit_standort": True, "stichtag_ersatz": None, "quelle": QUELLE_EINRICHTUNG}
    if alt is not None and alt.get("quelle") == QUELLE_EINRICHTUNG:
        vorher = alt.get("vorher")
    else:
        vorher = copy.deepcopy(alt)
    if _gueltig(vorher):
        einstellung["vorher"] = vorher
    return einstellung


class _EigenerEintrag:
    """FOXhomes Einstellung, wie der Kern einen Eintrag liest: options (die Kopie, mit HAs Standort) und modified_at (Ersatz des Stichtags)."""

    def __init__(self, options: Dict[str, Any], modified_at: Optional[datetime]) -> None:
        self.options = options
        self.modified_at = modified_at


class EigenePrognose:
    """FOXsun in FOXhome: die echte Instanz (last_forecast, die vier Prognosetage) und die Plan-Instanz des Kerns, mit eigenem Abruf und
    FOXcores Zeitplan. Die Sensoren lesen daten() und verfuegbar() und hoeren daten_zuhoerer; 6a und 6c lesen quelle()."""

    def __init__(self, hass: HomeAssistant, uhr: Callable[[], float] = time.time, mono: Callable[[], float] = time.monotonic,
                 sitzung: Optional[Callable[[], Any]] = None, flaechen: Optional[Sequence[Dict[str, Any]]] = None) -> None:
        self.hass = hass
        self._flaechen = [dict(f) for f in flaechen or ()]  # Stufe 6g: die Flaechen der Einrichtung (leer: keine Teile "Sonne")
        self._uhr = uhr
        self._mono = mono
        self._sitzung_von = sitzung
        self._sitzung: Any = None
        self.verlauf_pfad = hass.config.path(*VERLAUF_DATEI)
        self._ablage = Store(hass, EINSTELLUNG_VERSION, EINSTELLUNG_SCHLUESSEL)
        self.bereit = False
        self.einstellung = "offen"         # offen / kopiert / geladen / einrichtung (Stufe 6g) / fehlt
        self.merker = False
        self.fehler: Optional[str] = None
        self.zaehler = {"takte": 0, "runden": 0, "lernfaktor": 0, "ausnahmen": 0}
        self.takt_ts: Optional[float] = None
        self.runde_ts: Optional[float] = None
        self.daten_zuhoerer: List[Callable[[], None]] = []
        self.echt: Optional[K.HomeAssistantSolarForecast] = None
        self.plan: Optional[K.HomeAssistantSolarForecast] = None
        self.koordinatoren: Dict[str, DataUpdateCoordinator] = {}
        self._eintrag: Optional[_EigenerEintrag] = None
        self._optionen: Tuple[Any, ...] = ()
        self._ersatz: Optional[datetime] = None
        self._abruf = {art: Abruf(lambda: self._sitzung, self._mono, self._standort) for art in (ECHT, PLAN)}
        self._aktiv = True
        self._ab: List[Callable[[], None]] = []
        self._aufgabe: Any = None

    # ------------------------------------------------------------------------------------------------------------------
    def anmelden(self) -> List[Callable[[], None]]:
        self._aufgabe = self.hass.async_create_task(self._starten(), name="foxhome_prognose_start")
        return [self._abmelden]

    def _abmelden(self) -> None:
        self._aktiv = False
        aufgabe, self._aufgabe = self._aufgabe, None
        if aufgabe is not None and hasattr(aufgabe, "cancel") and not aufgabe.done():
            aufgabe.cancel()
        for ab in self._ab:
            ab()
        self._ab.clear()
        for koordinator in self.koordinatoren.values():
            self.hass.async_create_task(koordinator.async_shutdown(), name="foxhome_prognose_ende")

    def quelle(self) -> Optional[K.HomeAssistantSolarForecast]:
        """Die echte Instanz (last_forecast, nur_anzeige False), wie FOXcores solar_forecast; None, solange die Einstellung fehlt."""
        return self.echt

    def daten(self, art: str) -> Any:
        koordinator = self.koordinatoren.get(art)
        return None if koordinator is None else koordinator.data

    def verfuegbar(self, art: str) -> bool:
        koordinator = self.koordinatoren.get(art)
        return bool(self.bereit and koordinator is not None and koordinator.last_update_success and koordinator.data is not None)

    def anzeige(self) -> Dict[str, Any]:
        """Was die eigene Prognose tat: nur Zaehler, Zustaende und Zeiten (keine Werte, keine Adresse, kein Standort). Bis Stufe 2d,
        Schritt 8 (10.12.2026) zeigte es der Sensor des Schattens (Attribut eigene); seitdem lesen es nur die Pruefungen."""
        abrufe = {"abrufe": 0, "aus_cache": 0, "abruffehler": 0}
        for abruf in self._abruf.values():
            abrufe["abrufe"] += abruf.abrufe
            abrufe["aus_cache"] += abruf.aus_cache
            abrufe["abruffehler"] += abruf.fehler
        return {"einstellung": self.einstellung, "bereit": self.bereit, "merker": self.merker, **self.zaehler, **abrufe,
                "takt_um": _iso(self.takt_ts), "runde_um": _iso(self.runde_ts), "fehler": self.fehler}

    # ------------------------------------------------------------------------------------------------------------------
    def _standort(self) -> Tuple[Optional[float], Optional[float]]:
        """HAs Heimatort auf 0,01 Grad (nur im Speicher)."""
        werte = []
        for name in ("latitude", "longitude"):
            wert = K._number(getattr(self.hass.config, name, None))
            werte.append(None if wert is None else round(wert, 2))
        return werte[0], werte[1]

    def _jetzt(self) -> datetime:
        return datetime.fromtimestamp(self._uhr(), timezone.utc)

    def _kopieren(self) -> Optional[Dict[str, Any]]:
        eintraege = self.hass.config_entries.async_entries(FOXCORE)
        if not eintraege:
            return None
        fc = eintraege[0]
        return einstellung_kopieren(getattr(fc, "options", None) or {}, getattr(fc, "modified_at", None), self._uhr())

    def _einrichten(self, einstellung: Dict[str, Any]) -> None:
        optionen = dict(einstellung["optionen"])
        roh = optionen.get(K.CONF_SOLAR_FORECAST)
        if isinstance(roh, dict) and einstellung.get("mit_standort"):
            lat, lon = self._standort()
            optionen[K.CONF_SOLAR_FORECAST] = dict(roh, latitude=lat, longitude=lon)
        ersatz = einstellung.get("stichtag_ersatz")
        try:
            self._ersatz = datetime.fromisoformat(ersatz) if isinstance(ersatz, str) else None
        except ValueError:
            self._ersatz = None
        self._eintrag = _EigenerEintrag(optionen, self._ersatz)
        self._optionen = tuple(optionen.get(k) for k in OPTIONEN)
        self._sitzung = self._sitzung_von() if self._sitzung_von is not None else async_get_clientsession(self.hass)
        self.echt = K.HomeAssistantSolarForecast(self.hass, self._eintrag)
        self.plan = K.HomeAssistantSolarForecast(self.hass, self._eintrag, plan=True, lernfaktor_lesen=self._lernfaktor_lesen,
                                                 takt_s=KA.PLAN_TAKT_S)
        self.koordinatoren = {
            ECHT: DataUpdateCoordinator(self.hass, _LOGGER, config_entry=None, name="foxhome_forecast",
                                        update_interval=timedelta(seconds=KA.PROGNOSE_TAKT_S), update_method=self._takt_holen),
            LERNFAKTOR: DataUpdateCoordinator(self.hass, _LOGGER, config_entry=None, name="foxhome_lernfaktor",
                                              update_interval=timedelta(seconds=LERNFAKTOR_TAKT_S), update_method=self._lernfaktor_holen),
            PLAN: DataUpdateCoordinator(self.hass, _LOGGER, config_entry=None, name="foxhome_forecast_plan",
                                        update_interval=timedelta(seconds=KA.PLAN_TAKT_S), update_method=self._plan_holen),
        }

    async def _starten(self) -> None:
        try:
            await self._starten_innen()
        except Exception as err:  # noqa: BLE001 - die eigene Prognose darf HA nicht stoeren; nur Art und Stelle, kein Text
            self.zaehler["ausnahmen"] += 1
            self.fehler = f"{type(err).__name__} bei {_ort(err)}"
            _LOGGER.warning("FOXhome: die eigene Prognose startet nicht (%s)", self.fehler)
            self._gemeldet()

    async def _starten_innen(self) -> None:
        """Einstellung laden (sonst einmal kopieren), dann FOXcores Start: die drei ersten Laeufe nacheinander, die Lauscher, nach 30 s
        die Prognose noch einmal."""
        gespeichert = await self._ablage.async_load()
        if not self._aktiv:
            return
        if self._flaechen:
            # Stufe 6g: die Flaechen der Einrichtung gehen vor; gespeichert wird nur, was sich aendert
            einstellung = einstellung_aus_flaechen(self._flaechen, gespeichert, self._jetzt())
            if einstellung != gespeichert:
                await self._ablage.async_save(einstellung)
                if not self._aktiv:
                    return
            gespeichert = einstellung
        elif _gueltig(gespeichert) and gespeichert.get("quelle") == QUELLE_EINRICHTUNG:
            # Stufe 6g: kein Teil "Sonne" mehr; es gilt wieder die Einstellung von vorher, sonst die Suche wie beim ersten Start
            vorher = gespeichert.get("vorher")
            gespeichert = vorher if _gueltig(vorher) else {"quelle": QUELLE_EINRICHTUNG, "geleert_um": _iso(self._uhr())}
            await self._ablage.async_save(gespeichert)
            if not self._aktiv:
                return
        if self._flaechen:
            einstellung = gespeichert
            self.einstellung = QUELLE_EINRICHTUNG
        elif _gueltig(gespeichert):
            einstellung = gespeichert
            self.einstellung = "geladen"
        else:
            einstellung = self._kopieren()
            if einstellung is None:
                # FOXcores Eintrag fehlt: keine Prognose (Sensoren nicht verfuegbar), der naechste Start versucht es wieder
                self.einstellung = "fehlt"
                self._gemeldet()
                return
            await self._ablage.async_save(einstellung)
            if not self._aktiv:
                return
            self.einstellung = "kopiert"
        self._einrichten(einstellung)
        for art in REIHENFOLGE:
            await self.koordinatoren[art].async_refresh()
            if not self._aktiv:
                return
        self.bereit = True
        for art in REIHENFOLGE:
            self._ab.append(self.koordinatoren[art].async_add_listener(partial(self._aktualisiert, art)))
        self._ab.append(async_call_later(self.hass, ZWEITER_LAUF_S, self._zweiter_lauf))
        self._gemeldet()

    async def _zweiter_lauf(self, _jetzt: Any) -> None:
        await self.koordinatoren[ECHT].async_request_refresh()

    @callback
    def _aktualisiert(self, art: str) -> None:
        if art == LERNFAKTOR:
            # Kein Sensor liest den Lernfaktor (der Plan liest ihn in seiner Runde); der Lauscher bleibt, damit HA den Takt plant. Bis
            # Stufe 2d, Schritt 8 (10.12.2026) meldete eine Aenderung hier dem Sensor des Schattens.
            return
        self._gemeldet()

    def _gemeldet(self) -> None:
        for melden in list(self.daten_zuhoerer):
            melden()

    def _ausnahme(self, err: BaseException, was: str) -> UpdateFailed:
        self.zaehler["ausnahmen"] += 1
        self.fehler = f"{type(err).__name__} bei {_ort(err)}"
        return UpdateFailed(f"FOXhome: {was} warf {self.fehler}")

    # ------------------------------------------------------------------------------------------------------------------
    # Die drei Laeufe (update_method der Koordinatoren)
    # ------------------------------------------------------------------------------------------------------------------
    async def _takt_holen(self) -> Dict[str, Any]:
        try:
            daten = await self._takt()
        except Exception as err:  # noqa: BLE001 - der Text koennte eine Adresse tragen: HA bekommt nur Art und Stelle
            raise self._ausnahme(err, "der Takt der Prognose") from None
        self.zaehler["takte"] += 1
        self.takt_ts = self._uhr()
        return daten

    async def _takt(self) -> Dict[str, Any]:
        """FOXcores async_forecast: die Zeit des Takts vor dem ersten Abruf, je Flaeche die Antwort, dann der Kern."""
        config = K._forecast_config(self._eintrag)
        jetzt = self._jetzt()
        antworten: List[Any] = []
        if config.get("configured") and config.get("source") == "open_meteo":
            ortsdatum = jetzt.astimezone(K._timezone(self.hass)).date().isoformat()
            antworten, _ = await self._abruf[ECHT].antworten(K.abrufe(config), ortsdatum)
        return self.echt.takt(antworten, jetzt)

    async def _lernfaktor_holen(self) -> Any:
        ts = self._uhr()
        try:
            erg = await self.hass.async_add_executor_job(lernfaktor_eigen, self.verlauf_pfad, self._optionen, self._ersatz, ts, self._uhr)
        except Exception as err:  # noqa: BLE001
            raise self._ausnahme(err, "der Lernfaktor") from None
        self.zaehler["lernfaktor"] += 1
        self.merker = bool(erg["merker"])
        return erg["ergebnis"]

    def _lernfaktor_lesen(self) -> Any:
        """Was die Plan-Instanz liest (FOXcore: FOXdures summary.solar_lernfaktor): der letzte Lernfaktor."""
        return self.daten(LERNFAKTOR)

    async def _plan_holen(self) -> Dict[str, Any]:
        try:
            daten = await self._plan_runde()
        except Exception as err:  # noqa: BLE001
            raise self._ausnahme(err, "die Runde des Plans") from None
        self.zaehler["runden"] += 1
        self.runde_ts = self._uhr()
        return daten

    async def _plan_runde(self) -> Dict[str, Any]:
        """FOXcores async_plan_forecast mit _async_plan_runde: ohne brauchbaren Plan keine Runde; sonst leerer Cache, die Plan-Flaechen,
        dann die heutigen (nur, wenn der Plan geholt ist und die heutigen eingerichtet sind und Open-Meteo nutzen)."""
        config = K.plan_forecast_config(self._eintrag)
        if not config.get("configured") or config.get("source") != "open_meteo":
            return self.plan.plan_takt(K.PlanRunde())
        abruf = self._abruf[PLAN]
        zone = K._timezone(self.hass)
        start = self._mono()
        abruf.leeren()
        plan_jetzt = self._jetzt()
        plan_antworten, plan_mono = await abruf.antworten(K.abrufe(config), plan_jetzt.astimezone(zone).date().isoformat())
        heute_config = K._forecast_config(self._eintrag)
        heute_antworten: List[Any] = []
        heute_jetzt: Optional[datetime] = None
        heute_mono: Optional[float] = None
        if plan_mono is not None and heute_config.get("configured") and heute_config.get("source") == "open_meteo":
            heute_jetzt = self._jetzt()
            heute_antworten, heute_mono = await abruf.antworten(K.abrufe(heute_config), heute_jetzt.astimezone(zone).date().isoformat())
        ende = self._mono()
        runde = K.PlanRunde(plan_antworten=plan_antworten, plan_jetzt=plan_jetzt, heute_antworten=heute_antworten, heute_jetzt=heute_jetzt,
                            plan_alter_s=None if plan_mono is None else ende - plan_mono,
                            heute_alter_s=None if heute_mono is None else ende - heute_mono,
                            abrufe=len(abruf.cache), dauer_s=ende - start)
        return self.plan.plan_takt(runde)
