"""FOXhome, Baustein 5 uebernommen: FOXdev schaltet die vier Dosen (5a) und schickt die Meldungen der Geraete (5b) selbst.

Plan docs/uebernahme_foxplugs_vorbereitung_2026-12-04.md; seit 04.12.2026 darf FOXhome schalten (V13 nachgetragen). Seit
Stufe 2d der Gliederung, Schritt 8 (10.12.2026) immer, gleich, was unter "Geraete uebernehmen" (bis Stufe 3f const.UEBERNAHME_GERAETE) gespeichert
ist; bis dahin nur mit diesem Schalter (seit Stufe 2d ohne Angabe an), ausgeschaltet entstand hiervon nichts (bis Stufe 2d, Schritt 5
ausser der Rueckgabe der Merker), und die Schatten von 5a und 5b rechneten wie bisher.

5a (EigeneGeraete): der Kern der Geraete (kern/geraete.py, FOXplugs Wort fuer Wort) mit FOXhomes eigener Ablage
(/config/.storage/foxhome_geraete.db, geraete_ablage.DB_FILENAME; FOXcores Datei liest FOXhome nur einmal, unten). Der Takt wie FOXplugs
(FOXcore __init__.py und ha_foxplugs.py): ein Koordinator von HA alle TAKT_S, dazu bei jedem Wechsel an Dose oder Leistung der
Geraeteliste async_request_refresh, entprellt mit ENTPRELLEN_S (Debouncer, immediate=False; _sync_device_listeners eins zu eins). Der
erste Takt laeuft, wenn HA gestartet ist (FOXplugs: schon in der Einrichtung). Die Anbindung des Kerns (kern/geraete.py, Dateiende):
  - services.call geht an die Dienststelle (uebernahme.Ausfuehrer.ausfuehren, Teil 5a: nur switch.turn_on/turn_off an die vier Dosen
    und die Startfehler-Meldung foxplugs_start_failed_<Dose>), aus dem Arbeitsfaden des Takts ueber den Ereignisfaden (_bruecke), mit
    der Frist der Dienststelle. Seit Stufe 2d der Gliederung (09.12.2026, Schritt 3) ohne den Schalt-Riegel (bis dahin schaltete
    FOXhome nur, solange FOXcores sensor.foxplugs_status foxplugs_dry_run genau true meldete). Die Dienststelle laesst den Teil nur mit
    Eintrag durch (uebernommen); laesst sie ihn nicht durch, geht nichts hinaus, der Kern rechnet weiter wie ein Schatten (der Aufruf
    kommt ohne Fehler zurueck), und der unterdrueckte Aufruf wird gezaehlt und belegt. Wie in HA kommt ein angenommener Aufruf ohne
    Wert zurueck, und was die Dienststelle
    auslaesst (Ziel fehlt oder ist nicht verfuegbar) oder verweigert, kommt still zurueck; ein Fehler oder Zeitablauf wirft (der Kern
    faengt ihn wie bei FOXplugs).
  - bus.fire feuert nichts in HA: FOXplugs' Ereignisse (fertig, ende erkannt, trocknen) gehen im Prozess an 5b.
  - die Optionen sind FOXhomes eigene (Speicher foxhome.geraete): beim ersten Oeffnen einmal aus FOXcores Eintrag, dort nur die
    Schluessel von FOXplugs (OPTIONEN), dazu foxplugs_dry_run false. Seit Stufe 4d, zweitem Teil (Eintrag 1.3), folgt die Geraeteliste
    darin den Geraeten der Einrichtung (geraete_aus_einrichtung), und set_foxplugs nimmt keine Liste mehr an. Prognose und FOXdures Zahlen liest FOXhome selbst, wenn Baustein 6
    uebernommen ist (prognose_eigen, schatten_haus_speicher.stand_zahlen), sonst aus FOXcores FOXplugs (Kopie, nur gelesen).
Die sieben Dienste von FOXplugs meldet __init__.py unter foxhome an (uebernahme.geraete_dienste_anmelden, Rumpfe hier: rumpfe, mit
FOXcores Schema; die Arbeit tun die Dienste ohne HA, geraete_dienste.py). Seit Stufe 3d der Gliederung (11.12.2026) nehmen die sechs
Dienste eines Geraets das Geraet "FOXdev <Name>" als Ziel (target mit device_id; EigeneGeraete._ziel macht daraus seinen Schluessel,
mit dem die Dienste rechnen; bei bisherigen Geraeten ist das die Dose). device_key allein gilt weiter, solange etwas ihn schickt (die Karte
bis Stufe 5). Die Entitaeten von FOXdev (Status mit denselben Attributen wie sensor.foxplugs_status, Hauptschalter, Suchfenster, je
Geraet eine Zyklusdauer) melden sich nur bei einer Aenderung (H18).

5b (EigeneMeldungen): der Kern der Meldungen (kern/geraete_meldungen.py) wie im Schatten, aber er fuehrt aus: notify an die Handys,
tts.speak und FOXplugs' Befehle (foxcore.foxplugs_befehl geht an FOXhomes eigenen Dienst foxhome.foxplugs_befehl), ueber die
Dienststelle (Teil 5b). Seine Einrichtung (Geraete, Handys, Tablets, Texte, Merker, die beiden Automationen "Sonne morgen") haelt er
seit Stufe 2d der Gliederung (Schritt 7, 09.12.2026) im eigenen Speicher (foxhome.geraete_meldungen, Schluessel konfiguration): einmal
aus HAs 10 Automationen gelesen, auch ausgeschaltet und nur, wenn alles lesbar war; danach nur noch von dort. Das Neuladen der
Automationen, ihre Eingaben und die Blueprints aendern sie nicht mehr, die Blueprint-Dateien liest er gar nicht (bis dahin las er die
Einrichtung bei jedem Start und jedem Neuladen aus HA). Den Status und die Ereignisse bekommt er im Prozess von 5a, nicht von FOXcore
(auf foxcore_foxplugs_* hoert er nicht); die Knoepfe kommen ueber mobile_app_notification_action.
Die 4 Merker der Sperrbildschirme haelt FOXhome im eigenen Speicher (foxhome.geraete_meldungen; einmal aus HAs Helfern uebernommen);
ausgeschaltet bleibt er, wie er ist, und wieder eingeschaltet geht es mit ihm weiter (bis Stufe 2d, Schritt 5 gab der Schatten die
Merker dann einmal an HAs Helfer zurueck, nur mit allen 10 Automationen aus, und der Speicher vergass die Uebernahme). Seit Stufe 2d
ohne Melde-Riegel: FOXhome schickt, gleich in welchem Zustand die 10 Automationen sind (bis dahin nur, solange alle off waren; sonst
gezaehlt als blockiert, einmal gewarnt).

Uebernahme der Ablage (ablage_uebernehmen): FOXcores .storage/foxcore_foxplugs_state.db einmal, nur lesend (sqlite mode=ro), Zeile fuer
Zeile in FOXhomes Ablage eingefuegt (INSERT OR IGNORE: was dort schon steht, bleibt), danach nie wieder (Merker im Speicher).

Ein neuer Haushalt (Stufe 2d der Gliederung, 09.12.2026): Ohne FOXcores Einstellung von FOXplugs startet FOXdev mit VOREINSTELLUNG, also
im Handbetrieb (Hauptschalter aus) und ohne Geraete, und ohne FOXcores Ablage mit einer leeren eigenen (ablage_anlegen). Liegt FOXcores
Datei noch da, wird sie wie bisher einmal uebernommen. Mit FOXcores Einstellung gehoert seine Ablage dazu: fehlt sie oder geht die
Uebernahme nicht, ist FOXhome nicht bereit, und der naechste Start versucht es neu (wie vor 2d).
"""

from __future__ import annotations

import asyncio
import copy
import dataclasses
import json
import logging
import os
import re
import sqlite3
import threading
import time
import types
from datetime import timedelta
from typing import Any, Callable, Dict, List, Optional, Tuple

import voluptuous as vol

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.sensor import SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .anlage_werte import wert
from . import bestand
from . import geraete_ablage as A
from . import geraete_dienste as D
from . import schatten_geraete as SG
from . import teile
from .kern import einrichtung
from .kern import geraete as K
from .kern import geraete_meldungen as M
from .kern import ueberschuss as U
from .kern.geraete_sonne import NUR_ANZEIGE_ATTR
from .kern.haus_speicher import GERAETE_FELDER, PROJEKTION_FELDER
from .schatten import iso
from .schatten_geraete_meldungen import GeraeteMeldungenSchatten, _laeuft, _zeit, konfiguration_aus_ha
from .uebernahme import AUFRUF_FRIST_S, GERAETE_DIENSTE, GERAETE_MIT_ANTWORT, TEIL_5A, TEIL_5B

_LOGGER = logging.getLogger(__name__)

# Die 10 Automationen von FOXplugs (Berichte von 5b, Plan): 4 Fertigmeldungen, 4 Sperrbildschirme, 2 "Sonne morgen". Namen und IDs,
# keine Inhalte. Bis Stufe 2d der Gliederung (Schritt 5) las sie der Melde-Riegel der Rueckgabe; seitdem liest FOXhome sie nicht mehr
# eigens (die Einrichtung kommt aus HAs Automationen, auch ausgeschaltet), die Liste nennt sie nur noch.
AUTOMATIONEN = wert("GERAETE_AUTOMATIONEN", ())
STATUS_FOXPLUGS = wert("FOXCORE", {}).get("foxplugs_status")  # FOXcores Status von FOXplugs (bis Stufe 2d las der Schalt-Riegel foxplugs_dry_run)
STATUS_EIGEN = "sensor.foxdev_status"  # FOXhomes Status (gleiche Attribute), Nachfolger im Katalog
SPEICHER_VERSION = 1
SPEICHER_5A = "foxhome.geraete"  # Optionen, wann und wie viel von FOXcores Ablage uebernommen ist
SPEICHER_5B = "foxhome.geraete_meldungen"  # die 4 Merker, last_triggered von "anbieten" und (seit Stufe 2d, Schritt 7) die Einrichtung
KONFIG_AUS_HA = "automationen"  # woher die Einrichtung im Speicher einmal kam: aus HAs 10 Automationen (konfiguration_von)
KONFIG_AUS_SPEICHER = "speicher"  # gelesen aus dem eigenen Speicher (konfig_info["von"])
KONFIG_AUS_EINRICHTUNG = "einrichtung"  # 0.22.2: aus FOXhomes eigener Einrichtung (konfig_info["von"]; nie im Speicher)
TAKT_S = 20  # FOXcore const.DEFAULT_FOXPLUGS_INTERVAL
ENTPRELLEN_S = 2.0  # FOXcore __init__.py: request_refresh_cooldown=2.0 am Koordinator von FOXplugs
OPTIONEN = ("foxplugs_active", "foxplugs_devices", "search_window_hours")  # aus FOXcores Eintrag, einmal; sonst nichts von dort
# Stufe 2d: ohne FOXcores Einstellung im Handbetrieb (Hauptschalter aus), ohne Geraete, Suchfenster wie FOXplugs' Vorgabe, kein Trockenlauf
VOREINSTELLUNG = {"foxplugs_active": False, "foxplugs_devices": "[]", "search_window_hours": K.DEFAULT_SETTINGS["search_window_hours"],
                  "foxplugs_dry_run": False}
BRUECKE_S = AUFRUF_FRIST_S + 5.0  # so lange wartet der Takt auf die Dienststelle (sie selbst bricht nach AUFRUF_FRIST_S ab)
TAKT_SOFORT_S = 90.0  # so lange wartet ein Dienst auf den sofortigen Takt (FOXcore: await coordinator.async_refresh())
BELEGE_MAX = 20
LETZTE_MAX = 10
ZAEHLER_5A = ("takte", "takt_fehler", "geschaltet", "gemeldet", "unterdrueckt", "verweigert", "ausgelassen", "fehler", "ereignisse",
              "dienste", "dienste_abgelehnt")
ZAEHLER_5B = ("gesendet", "befehle", "merker_gesetzt", "verweigert", "verriegelt", "ausgelassen", "fehler", "ereignisse", "knoepfe",
              "rest_verworfen")


class SchaltFehler(Exception):
    """Ein Aufruf des Kerns ging schief (Fehler oder Zeitablauf der Dienststelle): wie HAs Ausnahme an services.call."""


# ----------------------------------------------------------------------------------------------------------------------
# Uebernahme von FOXcores Ablage (einmal, nur lesend, einfuegen statt ueberschreiben) - im Executor
# ----------------------------------------------------------------------------------------------------------------------
def ablage_anlegen(ziel: str) -> Dict[str, int]:
    """Stufe 2d: FOXhomes Ablage ohne FOXcores (ein neuer Haushalt): alle Tabellen anlegen, nichts einfuegen. Zurueck: je Tabelle 0."""
    with A.RIEGEL:
        verbindung = A.FoxcoreFoxplugsStore(ziel)._connect()
        try:
            verbindung.commit()
        finally:
            verbindung.close()
    return {tabelle: 0 for tabelle in SG.TABELLEN}


def ablage_uebernehmen(quelle: str, ziel: str) -> Dict[str, int]:
    """FOXcores Ablage (nur lesend, mode=ro) Zeile fuer Zeile in FOXhomes: je Tabelle INSERT OR IGNORE ueber die Spalten, die beide
    haben (was in FOXhomes Ablage schon steht, bleibt). Zurueck: je Tabelle die Zahl der eingefuegten Zeilen. Fehlt FOXcores Datei,
    FileNotFoundError (dann wird nichts uebernommen und der Merker nicht gesetzt)."""
    if not os.path.exists(quelle):
        raise FileNotFoundError(quelle)
    von = sqlite3.connect(SG._uri(quelle), uri=True, timeout=5)
    try:
        namen = {r[0] for r in von.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        with A.RIEGEL:
            nach = A.FoxcoreFoxplugsStore(ziel)._connect()  # legt FOXhomes Ablage samt allen Spalten an
            try:
                aus: Dict[str, int] = {}
                for tabelle in SG.TABELLEN:
                    if tabelle not in namen:
                        aus[tabelle] = 0
                        continue
                    spalten_von = [r[1] for r in von.execute(f"PRAGMA table_info({tabelle})")]
                    spalten_nach = {r[1] for r in nach.execute(f"PRAGMA table_info({tabelle})")}
                    spalten = [s for s in spalten_von if s in spalten_nach]
                    liste = ", ".join(f'"{s}"' for s in spalten)
                    fragen = ", ".join("?" for _ in spalten)
                    vorher = nach.total_changes
                    for zeile in von.execute(f"SELECT {liste} FROM {tabelle}"):
                        nach.execute(f"INSERT OR IGNORE INTO {tabelle} ({liste}) VALUES ({fragen})", tuple(zeile))
                    aus[tabelle] = nach.total_changes - vorher
                nach.commit()
                return aus
            finally:
                nach.close()
    finally:
        von.close()


# ----------------------------------------------------------------------------------------------------------------------
# Kleine Helfer
# ----------------------------------------------------------------------------------------------------------------------
class _Eintrag:
    """Der Eintrag des Kerns und der Dienste: options wie FOXcores ConfigEntry, aber nur {"foxplugs": FOXhomes eigene Optionen}; der
    Kern liest sie in jedem Takt und vor jedem Einschalten neu (hauptschalter_frisch), wie FOXplugs FOXcores Eintrag."""

    entry_id = "foxhome_geraete"

    def __init__(self, eigen: "EigeneGeraete") -> None:
        self._eigen = eigen
        self.data: Dict[str, Any] = {}

    @property
    def options(self) -> Dict[str, Any]:
        return {K.CONF_FOXPLUGS: dict(self._eigen.optionen)}


def _prognose_kopie(quelle: Any) -> Any:
    """Was parse_solar_forecast liest (last_forecast und der Merker der Anzeige), als Kopie: der Takt liest im Executor."""
    if quelle is None:
        return None
    kopie = types.SimpleNamespace(last_forecast=copy.deepcopy(getattr(quelle, "last_forecast", None)))
    if getattr(quelle, NUR_ANZEIGE_ATTR, False):
        setattr(kopie, NUR_ANZEIGE_ATTR, True)
    return kopie


def projektion_aus(haus_speicher: Any) -> Optional[Dict[str, Any]]:
    """Baustein 6 uebernommen: die Projektion Speicherladen (ueberschuss_ab/_bis/_kwh und Co.) aus FOXhomes eigenen Zahlen."""
    zahlen = getattr(haus_speicher, "stand_zahlen", None)
    if not isinstance(zahlen, dict):
        return None
    return {k: copy.deepcopy(zahlen[k]) for k in PROJEKTION_FELDER if k in zahlen}


def _slug(text: Any) -> str:
    """Wie FOXcores entity_helpers.slug."""
    aus = re.sub(r"[^a-z0-9]+", "_", str(text or "").strip().lower())
    return aus.strip("_") or "unknown"


def _zahl(wert: Any) -> Optional[float]:
    if wert is None or isinstance(wert, bool):
        return None
    try:
        return float(wert)
    except (TypeError, ValueError):
        return None


async def liste_laden(hass: HomeAssistant) -> Optional[Tuple[Any, ...]]:
    """Stufe 4d, zweiter Teil (fuer die Migration 1.2 -> 1.3): die Geraete aus FOXdevs gespeicherter Liste, wie FOXdev sie dem
    Ausfuehrer meldet (einrichtung.geraete_aus_liste der gueltigen Eintraege); None ohne gespeicherte Optionen (FOXdev war nie bereit).
    Wirft, wenn der Speicher nicht lesbar ist (die Migration bleibt dann bei 1.2)."""
    g = await Store(hass, SPEICHER_VERSION, SPEICHER_5A).async_load()
    optionen = g.get("optionen") if isinstance(g, dict) else None
    if not isinstance(optionen, dict):
        return None
    return einrichtung.geraete_aus_liste(K._parse_foxplugs_devices(optionen.get("foxplugs_devices")))


# ----------------------------------------------------------------------------------------------------------------------
# 5a: die Geraete
# ----------------------------------------------------------------------------------------------------------------------
class EigeneGeraete:
    """Uebernommen: rechnet und schaltet FOXplugs mit dem Kern (Kopf der Datei)."""

    def __init__(self, hass: HomeAssistant, ausfuehrer: Any, prognose_quelle: Optional[Callable[[], Any]] = None,
                 haus_speicher: Optional[Callable[[], Any]] = None, meldungen: Any = None) -> None:
        self.hass = hass
        self.ausfuehrer = ausfuehrer
        self._prognose_quelle = prognose_quelle
        self._haus_speicher = haus_speicher
        self.meldungen = meldungen
        self.pfad = hass.config.path(".storage", A.DB_FILENAME)
        self.fc_pfad = hass.config.path(".storage", SG.FOXCORE_DATEI)
        self._speicher = Store(hass, SPEICHER_VERSION, SPEICHER_5A)
        self.optionen: Dict[str, Any] = {}
        self.optionen_von: Optional[str] = None
        self.ablage_uebernommen: Optional[str] = None
        self.ablage_zeilen: Optional[Dict[str, int]] = None
        self.bereit = False
        self.fehler: Optional[str] = None
        self.liste_aus_einrichtung = False  # Stufe 4d, zweiter Teil: die Liste folgt der Einrichtung (geraete_aus_einrichtung)
        self.eintrag = _Eintrag(self)
        self.koordinator: Optional[DataUpdateCoordinator] = None
        self.zuhoerer: List[Callable[[], None]] = []  # der Sensor des Schattens (meldet sich, wenn sichtbar() sich aendert)
        # die Entitaeten von FOXdev (nach jedem Takt; sie schreiben nur bei Aenderung)
        self.entitaeten_zuhoerer: List[Callable[[], None]] = []
        self.neue_entitaeten: Optional[Callable[[list], Any]] = None  # die Plattform number: Zyklusdauer neuer Geraete
        self.ueberschuss: Any = None  # seit 0.21.0 die Ueberschussgeraete (ueberschuss_eigen.Ueberschuss), setzt die Integration
        self.zyklus_bekannt: set = set()
        self.entry_id: str = ""
        self.zaehler: Dict[str, int] = {k: 0 for k in ZAEHLER_5A}
        self.belege: List[Dict[str, Any]] = []  # die juengsten unterdrueckten oder verweigerten Aufrufe (BELEGE_MAX)
        self.letzte: List[Dict[str, Any]] = []  # die juengsten Aufrufe mit Ausgang (LETZTE_MAX)
        self.gestartet_ts: Optional[float] = None
        self.takt_ts: Optional[float] = None
        self.umgebung = types.SimpleNamespace(eintrag=self.eintrag, states=hass.states, riegel=A.RIEGEL, ablage=self._ablage,
                                              optionen_schreiben=self._optionen_schreiben, takt_sofort=self._takt_sofort,
                                              takt_anfordern=self._takt_anfordern, liste_aus_einrichtung=False)
        self._kern = K.HomeAssistantFoxplugsData(self._anbindung(), self.eintrag)  # eine Instanz: sie haelt die Drossel der Fehler
        self._bruecke: Callable[[Any, float], Any] = self._bruecke_ha  # Pruefstaende setzen eigene (ohne Ereignisschleife)
        self._spaeter: Callable[..., None] = self._spaeter_ha
        self._nach_start: List[Callable[[], None]] = []  # nach dem ersten Takt (5b beginnt hier)
        self._status_zuletzt: Any = None
        self._ab: List[Callable[[], None]] = []
        self._lauscher_ids: Tuple[str, ...] = ()
        self._lauscher_ab: Optional[Callable[[], None]] = None
        self._sichtbar: tuple = ()
        self._aktiv = True

    # ------------------------------------------------------------------------------------------------------------------
    # Speicher und erstes Oeffnen
    # ------------------------------------------------------------------------------------------------------------------
    async def vorbereiten(self) -> None:
        """Den Speicher laden; beim ersten Oeffnen einmal FOXcores Optionen (nur FOXplugs) und Ablage uebernehmen. Geht eins davon nicht,
        ist FOXhome nicht bereit (kein Takt, keine Dienste, keine Entitaeten) und speichert nichts: der naechste Start versucht es neu."""
        try:
            gespeichert = await self._speicher.async_load()
        except Exception as err:  # noqa: BLE001 - ein unlesbarer Speicher darf HA nicht stoeren
            self.fehler = f"Speicher nicht lesbar ({type(err).__name__})"
            _LOGGER.warning("FOXhome Geraete: %s", self.fehler)
            return
        g = gespeichert if isinstance(gespeichert, dict) else {}
        optionen = g.get("optionen") if isinstance(g.get("optionen"), dict) else None
        optionen_von = g.get("optionen_von")
        neuer_haushalt = False
        if optionen is None:
            optionen = self._optionen_von_foxcore()
            if optionen is None:
                # Stufe 2d: ein neuer Haushalt (ohne FOXcores Einstellung von FOXplugs) startet im Handbetrieb ohne Geraete
                optionen, neuer_haushalt = dict(VOREINSTELLUNG), True
                _LOGGER.info("FOXhome Geraete: neuer Haushalt, FOXdev startet im Handbetrieb ohne Geraete")
            optionen_von = iso(time.time())
        uebernommen, zeilen = g.get("ablage_uebernommen"), g.get("ablage_zeilen")
        if not uebernommen:
            vorhanden = await self.hass.async_add_executor_job(os.path.exists, self.fc_pfad)
            try:
                if vorhanden or not neuer_haushalt:  # mit FOXcores Einstellung wie vor 2d: fehlt seine Datei, wirft die Uebernahme
                    zeilen = await self.hass.async_add_executor_job(ablage_uebernehmen, self.fc_pfad, self.pfad)
                else:  # Stufe 2d: ein neuer Haushalt ohne FOXcores Ablage beginnt mit einer leeren eigenen (alle Tabellen)
                    zeilen = await self.hass.async_add_executor_job(ablage_anlegen, self.pfad)
            except Exception as err:  # noqa: BLE001 - FOXcores Ablage nicht lesbar: FOXhome beginnt nicht (das Gelernte zieht mit)
                self.fehler = f"FOXcores Ablage nicht uebernommen ({type(err).__name__})"
                _LOGGER.warning("FOXhome Geraete: %s", self.fehler)
                return
            uebernommen = iso(time.time())
            if vorhanden:
                _LOGGER.info("FOXhome Geraete: FOXcores Ablage uebernommen (eingefuegt je Tabelle: %s)", zeilen)
        self.optionen, self.optionen_von = dict(optionen), optionen_von
        self._geraete_melden()
        self.ablage_uebernommen, self.ablage_zeilen = uebernommen, zeilen
        await self._speicher.async_save(self._daten())
        self.bereit = True
        self.fehler = None

    def _optionen_von_foxcore(self) -> Optional[Dict[str, Any]]:
        """Aus FOXcores Eintrag nur die Schluessel von FOXplugs (OPTIONEN; dort stehen auch Zugangsdaten), dazu der eigene Trockenlauf
        aus."""
        try:
            eintraege = self.hass.config_entries.async_entries(SG.FOXCORE)
        except Exception:  # noqa: BLE001 - ohne FOXcore nichts zu uebernehmen
            return None
        if not eintraege:
            return None
        roh = (getattr(eintraege[0], "options", None) or {}).get(K.CONF_FOXPLUGS)
        if not isinstance(roh, dict):
            return None
        aus = {k: copy.deepcopy(roh[k]) for k in OPTIONEN if k in roh}
        aus["foxplugs_dry_run"] = False
        return aus

    def _daten(self) -> Dict[str, Any]:
        return {"optionen": dict(self.optionen), "optionen_von": self.optionen_von, "ablage_uebernommen": self.ablage_uebernommen,
                "ablage_zeilen": self.ablage_zeilen, "gespeichert": iso(time.time())}

    def _speichern(self) -> None:
        self._speicher.async_delay_save(self._daten, 0)

    async def abschluss(self) -> None:
        """Beim Entladen: nicht mehr takten, den Stand speichern."""
        self._abmelden()
        if self.bereit:
            await self._speicher.async_save(self._daten())

    def _ablage(self) -> Any:
        return A.FoxcoreFoxplugsStore(self.pfad)

    # ------------------------------------------------------------------------------------------------------------------
    # Die Anbindung des Kerns
    # ------------------------------------------------------------------------------------------------------------------
    def _anbindung(self) -> Any:
        """Die Oberflaeche, die der Kern an HA benutzt (kern/geraete.py, Anbindung): Schluesselwoerter, kein Attribut an hass."""
        return types.SimpleNamespace(states=self.hass.states, services=types.SimpleNamespace(call=self._rufen),
                                     bus=types.SimpleNamespace(fire=self._feuern), riegel=A.RIEGEL, ablage=self._ablage)

    def _bruecke_ha(self, koroutine: Any, frist: float) -> Any:
        """Aus dem Arbeitsfaden: die Koroutine im Ereignisfaden von HA ausfuehren und auf ihr Ergebnis warten (hoechstens frist).
        Ohne Ereignisschleife (Pruefstand) in einem eigenen Faden."""
        loop = getattr(self.hass, "loop", None)
        if loop is not None:
            try:
                laufend = asyncio.get_running_loop()
            except RuntimeError:
                laufend = None
            if laufend is loop:
                koroutine.close()
                raise RuntimeError("die Bruecke wartet nie im Ereignisfaden")
            return asyncio.run_coroutine_threadsafe(koroutine, loop).result(frist)
        ergebnis: List[Any] = []
        fehler: List[BaseException] = []

        def laufen() -> None:
            try:
                ergebnis.append(asyncio.run(koroutine))
            except BaseException as err:  # noqa: BLE001 - wird im aufrufenden Faden geworfen
                fehler.append(err)

        faden = threading.Thread(target=laufen, name="foxhome_geraete_bruecke", daemon=True)
        faden.start()
        faden.join(frist)
        if faden.is_alive():
            raise TimeoutError(f"nach {frist:g} s ohne Ergebnis")
        if fehler:
            raise fehler[0]
        return ergebnis[0] if ergebnis else None

    def _spaeter_ha(self, funktion: Callable[..., Any], *argumente: Any) -> None:
        """Etwas im Ereignisfaden erledigen (aus dem Arbeitsfaden thread-sicher); ohne Ereignisschleife (Pruefstand) sofort."""
        loop = getattr(self.hass, "loop", None)
        if loop is None:
            funktion(*argumente)
            return
        loop.call_soon_threadsafe(funktion, *argumente)

    def _rufen(self, domain: str, dienst: str, daten: Optional[Dict[str, Any]] = None, blocking: bool = False) -> None:
        """services.call des Kerns (im Arbeitsfaden des Takts, unter dem Riegel der Ablage) an die Dienststelle (Teil 5a; seit Stufe 2d
        ohne Schalt-Riegel davor). Zurueck wie HAs services.call: nichts; ein Fehler oder Zeitablauf wirft."""
        daten = dict(daten or {})
        ziel = daten.get("notification_id") if domain == "persistent_notification" else daten.get("entity_id")
        try:
            ausgang = self._bruecke(self.ausfuehrer.ausfuehren(domain, dienst, daten, teil=TEIL_5A), BRUECKE_S)
        except Exception as err:  # noqa: BLE001 - wie HA: der Kern bekommt eine Ausnahme
            self.zaehler["fehler"] += 1
            self._letzter(domain, dienst, ziel, f"fehler:{type(err).__name__}")
            raise SchaltFehler(f"{domain}.{dienst} fuer {ziel}: {type(err).__name__}") from err
        art = str(ausgang).split(":", 1)[0]
        self._letzter(domain, dienst, ziel, art)
        if art == "ok":
            self.zaehler["geschaltet" if domain == "switch" else "gemeldet"] += 1
            return None
        if art == "verriegelt":  # die Dienststelle liess den Teil nicht durch (ohne Eintrag)
            self._unterdruecken(domain, dienst, ziel, str(ausgang).split(": ", 1)[-1], gezaehlt_als="unterdrueckt")
            return None
        if art in ("verweigert", "ausgelassen"):
            self.zaehler[art] += 1
            if art == "verweigert":
                self._belegen(domain, dienst, ziel, str(ausgang))
            return None
        self.zaehler["fehler"] += 1
        raise SchaltFehler(f"{domain}.{dienst} fuer {ziel}: {ausgang}")

    def _unterdruecken(self, domain: str, dienst: str, ziel: Any, grund: str, gezaehlt_als: str = "unterdrueckt") -> None:
        self.zaehler[gezaehlt_als] += 1
        self._belegen(domain, dienst, ziel, f"unterdrueckt: {grund}")
        _LOGGER.info("FOXhome Geraete: %s.%s fuer %s unterdrueckt (%s)", domain, dienst, ziel, grund)

    def _belegen(self, domain: str, dienst: str, ziel: Any, grund: str) -> None:
        beleg = {"zeit": iso(time.time()), "dienst": f"{domain}.{dienst}", "ziel": ziel, "grund": grund}
        self.belege = (self.belege + [beleg])[-BELEGE_MAX:]

    def _letzter(self, domain: str, dienst: str, ziel: Any, ausgang: str) -> None:
        eintrag = {"zeit": iso(time.time()), "dienst": f"{domain}.{dienst}", "ziel": ziel, "ausgang": ausgang}
        self.letzte = (self.letzte + [eintrag])[-LETZTE_MAX:]

    def _feuern(self, typ: str, daten: Optional[Dict[str, Any]] = None) -> None:
        """bus.fire des Kerns: kein Ereignis in HA; FOXplugs' Ereignis geht im Prozess an 5b (im Ereignisfaden)."""
        self.zaehler["ereignisse"] += 1
        if self.meldungen is not None:
            self._spaeter(self.meldungen.ereignis, typ, copy.deepcopy(dict(daten or {})), time.time())

    # ------------------------------------------------------------------------------------------------------------------
    # Takt
    # ------------------------------------------------------------------------------------------------------------------
    def anmelden(self) -> List[Callable[[], None]]:
        """Der Koordinator wie FOXplugs' (TAKT_S, entprellt ENTPRELLEN_S); der erste Takt, wenn HA gestartet ist."""
        if not self.bereit:
            return []
        self.koordinator = DataUpdateCoordinator(
            self.hass, _LOGGER, config_entry=None, name="foxhome_geraete", update_interval=timedelta(seconds=TAKT_S),
            update_method=self._aktualisieren,
            request_refresh_debouncer=Debouncer(self.hass, _LOGGER, cooldown=ENTPRELLEN_S, immediate=False))
        self.gestartet_ts = time.time()
        return [async_at_started(self.hass, self._bei_start), self._abmelden]

    @callback
    def _bei_start(self, _hass: Any = None) -> None:
        self.hass.async_create_task(self._erster_takt(), name="foxhome_geraete_start")

    async def _erster_takt(self) -> None:
        """Der erste Takt, dann der Takt alle TAKT_S (ab dem ersten Lauscher), dann 5b."""
        if not self._aktiv or self.koordinator is None:
            return
        await self.koordinator.async_refresh()
        if not self._aktiv:
            return
        self._ab.append(self.koordinator.async_add_listener(self._nach_takt))
        self._nach_takt(erster=True)
        for haken in list(self._nach_start):
            try:
                haken()
            except Exception:  # noqa: BLE001 - 5b darf 5a nicht mitnehmen
                _LOGGER.exception("FOXhome Geraete: der Start nach dem ersten Takt ging schief")

    def _abmelden(self) -> None:
        if not self._aktiv:
            return
        self._aktiv = False
        for ab in self._ab:
            ab()
        self._ab.clear()
        if self._lauscher_ab is not None:
            self._lauscher_ab()
            self._lauscher_ab = None
        if self.koordinator is not None:
            self.hass.async_create_task(self.koordinator.async_shutdown(), name="foxhome_geraete_ende")

    async def _aktualisieren(self) -> Dict[str, Any]:
        """Ein Takt (im Ereignisfaden: Lauscher, Eingaenge; gerechnet im Executor), wie FOXplugs' async_update. Bis Stufe 3f
        loeste er davor FOXcores intern gelesene Entitaeten aus der Registry auf (_ids_aufloesen, fuer den Kern interne_ids)."""
        geraete = K._parse_foxplugs_devices(K._foxplugs_config(self.eintrag).get("foxplugs_devices"))
        self._lauscher_folgen(geraete)
        prognose, foxdure = self._eingaben()
        try:
            daten = await self.hass.async_add_executor_job(self._takt, prognose, foxdure)
        except Exception as err:  # noqa: BLE001 - wie FOXcores Koordinator: der Lauf ist ungueltig, die Entitaeten nicht verfuegbar
            self.zaehler["takt_fehler"] += 1
            self.fehler = f"Takt: {type(err).__name__}: {err}"
            _LOGGER.warning("FOXhome Geraete: %s", self.fehler)
            raise UpdateFailed(self.fehler) from err
        self.zaehler["takte"] += 1
        self.takt_ts = time.time()
        self.fehler = None
        return daten

    def _takt(self, prognose: Any, foxdure: Any) -> Dict[str, Any]:
        with A.RIEGEL:
            self._kern._forecast_data = prognose
            self._kern._foxdure_data = foxdure
            return self._kern.takt()

    def _eingaben(self) -> Tuple[Any, Any]:
        """Prognose und FOXdures Zusammenfassung fuer den Takt (Kopien), FOXhomes eigene (Baustein 6). Bis Stufe 2d, Schritt 8 ohne
        Baustein 6 die von FOXplugs' Instanz in FOXcore (fc_foxplugs, dazu der Auszug schatten_geraete.foxdure_auszug)."""
        prognose = _prognose_kopie(self._prognose_quelle() if self._prognose_quelle is not None else None)
        zahlen = getattr(self._haus_speicher() if self._haus_speicher is not None else None, "stand_zahlen", None)
        foxdure = None
        if isinstance(zahlen, dict):
            foxdure = types.SimpleNamespace(last_summary={k: copy.deepcopy(zahlen[k]) for k in GERAETE_FELDER if k in zahlen})
        return prognose, foxdure

    def _lauscher_folgen(self, geraete: List[Dict[str, Any]]) -> None:
        """FOXplugs' _sync_device_listeners eins zu eins: auf Dose und Leistung jedes Geraets; neu nur, wenn sich die Liste aendert."""
        ids = tuple(sorted({eid for g in geraete for eid in (g.get("switch_entity_id"), g.get("power_entity_id")) if eid}))
        if ids == self._lauscher_ids:
            return
        if self._lauscher_ab is not None:
            self._lauscher_ab()
            self._lauscher_ab = None
        self._lauscher_ids = ids
        if not ids or self.koordinator is None or not self._aktiv:
            return
        self._lauscher_ab = async_track_state_change_event(self.hass, list(ids), self._wechsel)

    @callback
    def _wechsel(self, _event: Any) -> None:
        if self.koordinator is not None and self._aktiv:
            self.hass.async_create_task(self.koordinator.async_request_refresh())

    @callback
    def _nach_takt(self, erster: bool = False) -> None:
        """Nach jedem Takt: neue Geraete, der Status an 5b (nur gewechselt, wie HAs state_changed), die Entitaeten und der Sensor
        des Schattens (beide nur bei einer Aenderung)."""
        self._zyklus_nachziehen()
        status = self.status_lesen()
        stand = (status.state, status.attributes)
        if stand != self._status_zuletzt:
            self._status_zuletzt = copy.deepcopy(stand)
            if not erster and self.meldungen is not None:
                self._spaeter(self.meldungen.status_gewechselt, status, time.time())
        for melden in list(self.entitaeten_zuhoerer):
            melden()
        self._melden()

    def daten(self) -> Optional[Dict[str, Any]]:
        """Das Ergebnis des letzten gueltigen Takts ({"foxplugs": ...}), None vor dem ersten oder nach einem Fehler."""
        k = self.koordinator
        if k is None or not k.last_update_success or not isinstance(k.data, dict):
            return None
        return k.data

    def status_lesen(self) -> Any:
        """Der Status wie FOXcores sensor.foxplugs_status: Aktiv/Inaktiv nach foxplugs_active, die Einstellungen als Attribute und
        die Geraete unter devices; ohne gueltigen Takt unavailable."""
        fp = (self.daten() or {}).get("foxplugs")
        if not isinstance(fp, dict):
            return types.SimpleNamespace(entity_id=STATUS_EIGEN, state="unavailable", attributes={})
        einstellungen = fp.get("settings") if isinstance(fp.get("settings"), dict) else {}
        attribute = {**copy.deepcopy(einstellungen), "devices": copy.deepcopy((fp.get("summary") or {}).get("devices"))}
        return types.SimpleNamespace(entity_id=STATUS_EIGEN, state="Aktiv" if einstellungen.get("foxplugs_active") else "Inaktiv",
                                     attributes=attribute)

    def geraet(self, device_key: str) -> Optional[Dict[str, Any]]:
        for eintrag in (((self.daten() or {}).get("foxplugs") or {}).get("summary") or {}).get("devices") or []:
            if isinstance(eintrag, dict) and eintrag.get("device_key") == device_key:
                return eintrag
        return None

    def geraete_schluessel(self) -> List[Tuple[str, str]]:
        """(device_key, Name) je Geraet: aus dem letzten Takt, sonst aus der Geraeteliste der Optionen."""
        aus: Dict[str, str] = {}
        for g in K._parse_foxplugs_devices(K._foxplugs_config(self.eintrag).get("foxplugs_devices")):
            schluessel = K.device_key_for(g)
            if schluessel:
                aus[str(schluessel)] = str(g.get("name") or "").strip() or str(schluessel)
        for eintrag in (((self.daten() or {}).get("foxplugs") or {}).get("summary") or {}).get("devices") or []:
            if isinstance(eintrag, dict) and eintrag.get("device_key") and eintrag["device_key"] not in aus:
                aus[str(eintrag["device_key"])] = str(eintrag.get("name") or "").strip() or str(eintrag["device_key"])
        return sorted(aus.items())

    def dose_zu(self, schluessel: str) -> str:
        """Stufe 4e: die Dose, die FOXdev heute fuer das Geraet mit diesem Schluessel schaltet (aus der Geraeteliste der Optionen);
        ohne ein solches Geraet der Schluessel selbst (wie bisher, da war er die Dose)."""
        for g in K._parse_foxplugs_devices(K._foxplugs_config(self.eintrag).get("foxplugs_devices")):
            if K.device_key_for(g) == schluessel:
                return str(g["switch_entity_id"])
        return schluessel

    def _zyklus_nachziehen(self) -> None:
        if self.neue_entitaeten is None:
            return
        neu = [FoxdevZyklusdauer(self, self.entry_id, k, n) for k, n in self.geraete_schluessel() if k not in self.zyklus_bekannt]
        if neu:
            self.zyklus_bekannt |= {e.device_key for e in neu}
            self.neue_entitaeten(neu)

    # ------------------------------------------------------------------------------------------------------------------
    # Die Umgebung der Dienste (geraete_dienste.Umgebung) und die Bedienung der Entitaeten
    # ------------------------------------------------------------------------------------------------------------------
    def _optionen_schreiben(self, options: Dict[str, Any]) -> None:
        """hass.config_entries.async_update_entry bei FOXplugs: hier FOXhomes eigene Optionen (gespeichert im Ereignisfaden)."""
        self.optionen = dict((options or {}).get(K.CONF_FOXPLUGS) or {})
        self._geraete_melden()
        self._spaeter(self._speichern)

    def geraete_aus_einrichtung(self, geraete: Any) -> Optional[Dict[str, int]]:
        """Stufe 4d, zweiter Teil: FOXdevs Liste folgt den Geraeten der Einrichtung (einrichtung.liste_aus_geraeten: Name, Dose,
        Leistungsmesser und Klasse aus dem Untereintrag, was FOXdev je Geraet sonst fuehrt, bleibt), gespeichert und dem Ausfuehrer
        gemeldet wie nach set_foxplugs. Von da an nimmt set_foxplugs keine Liste mehr an. Ohne geladene Liste (nicht bereit) nichts und
        None; sonst, wie viele Geraete dazukamen, wegfielen und sich aenderten, gezaehlt nach ihrem Schluessel (Stufe 4e: ein Umzug auf
        eine andere Dose ist eine Aenderung; die bisherige Liste aendert sich beim ersten Mal je Geraet, sie bekommt den Schluessel)."""
        if not self.bereit:
            return None
        self.liste_aus_einrichtung = True
        self.umgebung.liste_aus_einrichtung = True
        try:
            alt = json.loads(self.optionen.get("foxplugs_devices") or "[]")
        except (TypeError, ValueError):
            alt = []
        if not isinstance(alt, list):
            alt = []
        neu = einrichtung.liste_aus_geraeten(geraete, alt)
        if neu == alt:
            return {"dazu": 0, "weg": 0, "geaendert": 0}
        vorher = {einrichtung.listen_schluessel(g): g for g in alt if isinstance(g, dict)}
        nachher = {g[einrichtung.GERAET_SCHLUESSEL]: g for g in neu}
        befund = {"dazu": len(set(nachher) - set(vorher)), "weg": len(set(vorher) - set(nachher)),
                  "geaendert": sum(1 for d in set(nachher) & set(vorher) if nachher[d] != vorher[d])}
        self._optionen_schreiben({K.CONF_FOXPLUGS: {**self.optionen, "foxplugs_devices": json.dumps(neu)}})
        return befund

    def _geraete_melden(self) -> None:
        """Seit Stufe 4b, drittem Teil: die Geraete der eigenen Geraeteliste an den Ausfuehrer, seine Freigaben fuer 5a und 5b folgen
        ihr (bis dahin standen die vier Dosen der Anlage fest im Bestand). Nur die Eintraege, die der Kern fuehrt (gueltig, mit Klasse),
        und seit 0.21.0 die Ueberschussgeraete (Waermepumpe, Heizung; der Kern laesst sie liegen, ueberschuss_eigen.py schaltet sie)."""
        roh = K._foxplugs_config(self.eintrag).get("foxplugs_devices")
        self.ausfuehrer.geraete_setzen(einrichtung.geraete_aus_liste(K._parse_foxplugs_devices(roh) + U.geraete_aus_liste(roh)))

    def _takt_sofort(self) -> Optional[Dict[str, Any]]:
        """coordinator.async_refresh() und seine Daten (aus dem Arbeitsfaden eines Dienstes); None ohne Koordinator."""
        k = self.koordinator
        if k is None:
            return None
        self._bruecke(k.async_refresh(), TAKT_SOFORT_S)
        return k.data

    def _takt_anfordern(self) -> None:
        """coordinator.async_request_refresh() (entprellt), aus dem Arbeitsfaden eines Dienstes."""
        k = self.koordinator
        if k is None:
            return
        self._spaeter(lambda: self.hass.async_create_task(k.async_request_refresh()))

    async def option_setzen(self, schluessel: str, wert: Any) -> None:
        """Hauptschalter und Suchfenster wie FOXcores Entitaeten: die Option, dann ein entprellter Takt."""
        D.option_setzen(self.umgebung, schluessel, wert)
        if self.koordinator is not None:
            await self.koordinator.async_request_refresh()

    async def geraetefeld_setzen(self, device_key: str, feld: str, wert: Any) -> None:
        """Die Zyklusdauer wie FOXcores Entitaet: das Feld in der Geraeteliste, dann ein entprellter Takt."""
        D.geraetefeld_setzen(self.umgebung, device_key, feld, wert)
        if self.koordinator is not None:
            await self.koordinator.async_request_refresh()

    def _rumpf(self, name: str) -> Callable[[Any], Any]:
        async def rumpf(call: Any) -> Any:
            self.zaehler["dienste"] += 1
            try:
                daten = D.daten_pruefen(name, SG.umwandeln(name, self._ziel(name, dict(call.data))))
            except (D.DienstFehler, TypeError, ValueError) as err:
                self.zaehler["dienste_abgelehnt"] += 1
                self._melden()
                raise ServiceValidationError(str(err)) from err
            try:
                antwort = await self.hass.async_add_executor_job(D.DIENSTE[name], self.umgebung, daten)
            except D.DienstFehler as err:
                self.zaehler["dienste_abgelehnt"] += 1
                self._melden()
                raise ServiceValidationError(str(err)) from err
            self._melden()
            return antwort if name in GERAETE_MIT_ANTWORT else None

        rumpf.__name__ = f"foxhome_{name}"
        return rumpf

    def geraet_zum_ziel(self, device_id: Any) -> Optional[str]:
        """Stufe 3d: der Schluessel (device_key; bei bisherigen Geraeten die Dose) zum Geraet "FOXdev <Name>" mit dieser ID
        in HAs Geraeteregister; None, wenn es das Geraet nicht gibt oder es kein Haushaltsgeraet der Geraeteliste ist."""
        geraet = dr.async_get(self.hass).async_get(str(device_id))
        if geraet is None or not self.entry_id:
            return None
        return teile.haushaltsgeraet_schluessel(self.entry_id, geraet.identifiers, [k for k, _ in self.geraete_schluessel()])

    def _ziel(self, name: str, daten: Dict[str, Any]) -> Dict[str, Any]:
        """Stufe 3d: das Ziel eines Dienstes. HA legt target in die Daten (device_id, entity_id, area_id, floor_id, label_id); es gilt
        genau ein Geraet "FOXdev <Name>", daraus wird device_key. device_key allein gilt weiter (die Karte schickt ihn bis Stufe 5),
        beide zusammen nur, wenn sie dasselbe Geraet nennen. set_foxplugs gilt fuer alle Geraete und bleibt, wie es ist (ein Ziel
        lehnt sein Schema ab). Was nicht passt, lehnt der Dienst mit einem Satz ab (D.DienstFehler)."""
        if name not in MIT_GERAET:
            return daten
        ziel = {feld: _liste(daten.pop(feld)) for feld in ZIEL_FELDER if feld in daten}
        fremd = [feld for feld, werte in ziel.items() if feld != "device_id" and werte]
        if fremd:
            raise D.DienstFehler(ZIEL_NUR_GERAET % ", ".join(fremd))
        ids = ziel.get("device_id") or []
        if not ids:
            if "device_key" not in daten:
                raise D.DienstFehler(ZIEL_FEHLT)
            return daten
        if len(ids) > 1:
            raise D.DienstFehler(ZIEL_EIN_GERAET % len(ids))
        schluessel = self.geraet_zum_ziel(ids[0])
        if schluessel is None:
            raise D.DienstFehler(ZIEL_FREMD)
        if "device_key" in daten and str(daten["device_key"]).strip() != schluessel:
            raise D.DienstFehler(ZIEL_WIDERSPRUCH % (str(daten["device_key"]).strip(), schluessel))
        daten["device_key"] = schluessel
        return daten

    # ------------------------------------------------------------------------------------------------------------------
    # Anzeige
    # ------------------------------------------------------------------------------------------------------------------
    def grund(self) -> Optional[str]:
        """Warum FOXhome gerade nicht schaltet (None: es schaltet). Seit Stufe 2d nur noch, wenn es nicht bereit ist."""
        if not self.bereit:
            return self.fehler or "nicht bereit"
        return None

    def probleme(self) -> int:
        z = self.zaehler
        return z["takt_fehler"] + z["fehler"] + z["verweigert"] + z["unterdrueckt"] + z["dienste_abgelehnt"] + (0 if self.bereit else 1)

    def anzeige(self) -> Dict[str, Any]:
        teil = getattr(self.ausfuehrer, "je_teil", {}).get(TEIL_5A) if self.ausfuehrer is not None else None
        return {"bereit": self.bereit, "fehler": self.fehler, "optionen_von": self.optionen_von,
                "ablage_uebernommen": self.ablage_uebernommen, "ablage_zeilen": self.ablage_zeilen,
                "zaehler": dict(self.zaehler), "dienststelle": dict(teil) if teil else None, "takt": iso(self.takt_ts),
                "gestartet": iso(self.gestartet_ts), "belege": list(self.belege), "letzte": list(self.letzte)}

    def sichtbar(self) -> tuple:
        z = self.zaehler
        return (self.bereit, self.fehler, z["takt_fehler"], z["fehler"], z["verweigert"], z["unterdrueckt"],
                z["ausgelassen"], z["geschaltet"], z["gemeldet"], z["dienste"], z["dienste_abgelehnt"], self.ablage_uebernommen)

    def _melden(self) -> None:
        jetzt = self.sichtbar()
        if jetzt == self._sichtbar:
            return
        self._sichtbar = jetzt
        for melden in list(self.zuhoerer):
            melden()


# ----------------------------------------------------------------------------------------------------------------------
# Die sieben Dienste: Rumpf und FOXcores Schema (FOXcore __init__.py, Stand 6fb9aec)
# ----------------------------------------------------------------------------------------------------------------------
# Stufe 3d: das Ziel der Dienste eines Geraets (alle ausser set_foxplugs, seit 3e sieben). HA legt target in die Daten; gilt nur device_id.
ZIEL_FELDER = ("device_id", "entity_id", "area_id", "floor_id", "label_id")
MIT_GERAET = frozenset(GERAETE_DIENSTE - {K.SERVICE_SET_FOXPLUGS})
ZIEL_FEHLT = "Welches Gerät? Als Ziel ein Gerät „FOXdev <Name>“ wählen (oder device_key angeben)."
ZIEL_NUR_GERAET = "Als Ziel gilt nur ein Gerät „FOXdev <Name>“, nicht %s."
ZIEL_EIN_GERAET = "Genau ein Gerät „FOXdev <Name>“ je Aufruf, nicht %d."
ZIEL_FREMD = "Das Ziel ist kein Gerät von FOXdev; ein Gerät „FOXdev <Name>“ wählen."
ZIEL_WIDERSPRUCH = "device_key %s und das Ziel (%s) nennen verschiedene Geräte."


def _liste(wert: Any) -> List[str]:
    """Ein Ziel wie cv.ensure_list: nichts gibt [], ein Wert [Wert]; leere Eintraege fallen weg."""
    if wert is None:
        return []
    werte = wert if isinstance(wert, (list, tuple, set)) else [wert]
    return [str(w).strip() for w in werte if str(w).strip()]


def _uebersteuerung(wert: Any) -> str:
    """FOXcores _validate_override_value(("start", "pause", "arm", "run_now"))."""
    normalisiert = str(wert or "").strip().lower()
    if normalisiert and normalisiert not in D.OVERRIDE_WERTE:
        raise vol.Invalid(f"override must be empty or one of {D.OVERRIDE_WERTE}, got {wert!r}")
    return normalisiert


# Seit Stufe 3d: device_key frei, dazu das Ziel (ein Text oder eine Liste, wie HA es aus target legt)
_ZIEL_SCHEMA = {vol.Optional(feld): vol.Any(cv.string, [cv.string]) for feld in ZIEL_FELDER}

SCHEMATA: Dict[str, Any] = {
    K.SERVICE_SET_FOXPLUGS: vol.Schema({
        vol.Optional("foxplugs_active"): cv.boolean,
        vol.Optional("foxplugs_devices"): cv.string,
        vol.Optional("search_window_hours"): vol.Coerce(float),
        vol.Optional("foxplugs_dry_run"): cv.boolean,
    }),
    K.SERVICE_SET_FOXPLUGS_DEVICE_OVERRIDE: vol.Schema({
        vol.Optional("device_key"): cv.string,
        vol.Optional("override"): _uebersteuerung,
        vol.Optional("manual_duration_slots_override"): vol.Coerce(int),
        vol.Optional("enabled"): cv.boolean,
        vol.Optional("allow_battery_supply"): cv.boolean,
        **_ZIEL_SCHEMA,
    }),
    K.SERVICE_RESET_FOXPLUGS_LEARNING: vol.Schema({
        vol.Optional("device_key"): cv.string,
        vol.Required("programm"): cv.string,
        **_ZIEL_SCHEMA,
    }),
    K.SERVICE_SET_FOXPLUGS_PROGRAM: vol.Schema({
        vol.Optional("device_key"): cv.string,
        vol.Optional("programm"): cv.string,
        **_ZIEL_SCHEMA,
    }),
    K.SERVICE_FOXPLUGS_BEFEHL: vol.Schema({
        vol.Optional("device_key"): cv.string,
        vol.Required("befehl"): vol.In(K.DIENST_BEFEHLE),
        vol.Optional("fertig_um"): cv.string,
        vol.Optional("programm"): cv.string,
        **_ZIEL_SCHEMA,
    }),
    K.SERVICE_SET_FOXPLUGS_SPERRE: vol.Schema({
        vol.Optional("device_key"): cv.string,
        vol.Required("aktiv"): cv.boolean,
        **_ZIEL_SCHEMA,
    }),
    K.SERVICE_FOXPLUGS_PROGRAMM: vol.Schema({
        vol.Optional("device_key"): cv.string,
        vol.Required("aktion"): vol.In(K.PROGRAMM_AKTIONEN),
        vol.Optional("programm_id"): cv.string,
        vol.Optional("name"): cv.string,
        vol.Optional("stellung"): vol.Any(None, cv.string),
        vol.Optional("dauer_min_von"): vol.Any(None, vol.Coerce(float), cv.string),
        vol.Optional("dauer_min_bis"): vol.Any(None, vol.Coerce(float), cv.string),
        **_ZIEL_SCHEMA,
    }),
    K.SERVICE_FOXDEV_VOREINSTELLUNGEN: vol.Schema({  # Stufe 3e
        vol.Optional("device_key"): cv.string,
        **{vol.Optional(feld): vol.Any(None, vol.Coerce(float)) for feld in K.VOREINSTELLUNG_FELDER},
        vol.Optional("zuruecksetzen"): cv.boolean,
        **_ZIEL_SCHEMA,
    }),
}


def rumpfe(eigen: EigeneGeraete) -> Dict[str, Tuple[Any, Any]]:
    """Name -> (Rumpf, Schema) der Dienste der Geraete (seit Stufe 3e acht), fuer uebernahme.geraete_dienste_anmelden."""
    return {name: (eigen._rumpf(name), SCHEMATA[name]) for name in sorted(GERAETE_DIENSTE)}


# ----------------------------------------------------------------------------------------------------------------------
# Die Entitaeten von FOXdev (nur mit dem Schalter; Namen nach V12, Bezeichnungen in translations/ de und en)
# ----------------------------------------------------------------------------------------------------------------------
class FoxdevEntitaet:
    """Gemeinsam: feste Kennung (entity_id und unique_id), Name aus der Uebersetzung, HA fragt sie nicht ab, sie melden sich nur bei
    einer Aenderung (H18); nicht verfuegbar ohne gueltigen Takt (wie FOXcores Entitaeten am Koordinator). Seit Stufe 1 der Gliederung
    (09.12.2026, teile.py) am Geraet FOXdev, die Zyklusdauer am Geraet ihres Haushaltsgeraets ("FOXdev <Name>"); der Name ohne Geraet
    (Uebersetzung), HA zeigt dieselben Namen wie vorher. Suchfenster und Zyklusdauer stehen als Konfiguration da."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _plattform = ""

    def _einrichten(self, eigen: EigeneGeraete, entry_id: str, objekt: str, schluessel: str, icon: str) -> None:
        self._eigen = eigen
        teile.einordnen(self, entry_id, teile.FOXDEV, f"{self._plattform}.foxdev_{objekt}")
        self._attr_unique_id = f"{entry_id}_foxdev_{objekt}"
        self._attr_translation_key = schluessel
        self._attr_icon = icon
        self._zuletzt: Any = None

    def _einstellungen(self) -> Dict[str, Any]:
        return (((self._eigen.daten() or {}).get("foxplugs") or {}).get("settings")) or {}

    @property
    def available(self) -> bool:
        return self._eigen.daten() is not None

    def _stand(self) -> Any:
        return (self.available,)

    def _pruefen(self) -> None:
        jetzt = self._stand()
        if jetzt == self._zuletzt:
            return
        self._zuletzt = copy.deepcopy(jetzt)
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        self._zuletzt = copy.deepcopy(self._stand())  # den ersten Zustand schreibt HA selbst
        self._eigen.entitaeten_zuhoerer.append(self._pruefen)
        self.async_on_remove(lambda: self._eigen.entitaeten_zuhoerer.remove(self._pruefen)
                             if self._pruefen in self._eigen.entitaeten_zuhoerer else None)


class FoxdevStatus(FoxdevEntitaet, SensorEntity):
    """sensor.foxdev_status wie FOXcores sensor.foxplugs_status: Aktiv/Inaktiv, die Einstellungen und die Geraete (devices) als
    Attribute, dieselben Namen; die Geraeteliste und die Einstellung der Geraete nicht im Recorder (wie bei FOXcore)."""

    _plattform = "sensor"
    _unrecorded_attributes = frozenset({"devices", "foxplugs_devices", "ueberschuss"})

    def __init__(self, eigen: EigeneGeraete, entry_id: str) -> None:
        self._einrichten(eigen, entry_id, "status", "status", "mdi:washing-machine")

    @property
    def native_value(self) -> Optional[str]:
        s = self._eigen.status_lesen()
        return None if s.state == "unavailable" else s.state

    @property
    def extra_state_attributes(self) -> Optional[Dict[str, Any]]:
        attribute = dict(self._eigen.status_lesen().attributes or {})
        ueberschuss = self._ueberschuss()
        if ueberschuss:  # seit 0.21.0: die Ueberschussgeraete fuer die Karte (Name, Auswahl, Dose; die Lage steht an der Auswahl)
            attribute["ueberschuss"] = ueberschuss
        return attribute or None

    def _ueberschuss(self) -> list:
        u = getattr(self._eigen, "ueberschuss", None)
        return u.karte() if u is not None else []

    def _stand(self) -> Any:
        s = self._eigen.status_lesen()
        return (self.available, s.state, s.attributes, self._ueberschuss())


class FoxdevHauptschalter(FoxdevEntitaet, SwitchEntity):
    """switch.foxdev_hauptschalter wie FOXcores Hauptschalter von FOXplugs: aus ist Handbetrieb (der Kern schaltet jede Dose einmal
    ein und dann nichts mehr), ein laesst FOXdev wieder rechnen."""

    _plattform = "switch"

    def __init__(self, eigen: EigeneGeraete, entry_id: str) -> None:
        self._einrichten(eigen, entry_id, "hauptschalter", "hauptschalter", "mdi:power")

    @property
    def is_on(self) -> Optional[bool]:
        wert = self._einstellungen().get("foxplugs_active")
        return None if wert is None else bool(wert)

    def _stand(self) -> Any:
        return (self.available, self.is_on)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._eigen.option_setzen("foxplugs_active", True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._eigen.option_setzen("foxplugs_active", False)


class FoxdevSuchfenster(FoxdevEntitaet, NumberEntity):
    """number.foxdev_suchfenster wie FOXcores Wartefrist von FOXplugs (search_window_hours): 6 bis 48 h, Feld."""

    _plattform = "number"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 6
    _attr_native_max_value = 48
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "h"
    _attr_mode = NumberMode.BOX

    def __init__(self, eigen: EigeneGeraete, entry_id: str) -> None:
        self._einrichten(eigen, entry_id, "suchfenster", "suchfenster", "mdi:timer-sand")

    @property
    def native_value(self) -> Optional[float]:
        return _zahl(self._einstellungen().get("search_window_hours"))

    def _stand(self) -> Any:
        return (self.available, self.native_value)

    async def async_set_native_value(self, value: float) -> None:
        await self._eigen.option_setzen("search_window_hours", value)


class FoxdevZyklusdauer(FoxdevEntitaet, NumberEntity):
    """number.foxdev_<Dose>_zyklusdauer wie FOXcores Zyklusdauer je Geraet: die eingestellte Dauer, sonst die gelernte, in
    Viertelstunden (1 bis 20); ein Wert setzt die eingestellte (manual_duration_slots_override)."""

    _plattform = "number"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 1
    _attr_native_max_value = 20
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "Slots"
    _attr_mode = NumberMode.BOX

    def __init__(self, eigen: EigeneGeraete, entry_id: str, device_key: str, name: str) -> None:
        self.device_key = device_key
        objekt = _slug(device_key.split(".", 1)[-1])
        self._einrichten(eigen, entry_id, f"{objekt}_zyklusdauer", "zyklusdauer", "mdi:timer-cog-outline")
        # Stufe 4e: device_key ist der feste Schluessel des Geraets (bisher die Dose, an der es angelegt wurde), nicht die Dose von heute;
        # so bleiben unique_id und entity_id, wenn das Geraet umzieht
        self._attr_unique_id = f"{entry_id}_foxdev_zyklusdauer_{_slug(device_key)}"
        teile.haushaltsgeraet_einordnen(self, entry_id, device_key, name)  # Stufe 4c: Geraet und Teil (Untereintrag)

    @property
    def native_value(self) -> Optional[float]:
        g = self._eigen.geraet(self.device_key)
        if g is None:
            return None
        return _zahl(g.get("manual_duration_slots_override") or g.get("learned_slots"))

    @property
    def available(self) -> bool:
        return self._eigen.daten() is not None and self.native_value is not None

    def _stand(self) -> Any:
        return (self.available, self.native_value)

    async def async_set_native_value(self, value: float) -> None:
        await self._eigen.geraetefeld_setzen(self.device_key, "manual_duration_slots_override", int(value))


def foxdev_zahlen(eigen: EigeneGeraete, entry_id: str) -> list:
    """Die Zahlen von FOXdev (Plattform number): Suchfenster und je Geraet die Zyklusdauer; spaeter neue Geraete nach dem Takt."""
    eigen.entry_id = entry_id
    aus: list = [FoxdevSuchfenster(eigen, entry_id)]
    for schluessel, name in eigen.geraete_schluessel():
        aus.append(FoxdevZyklusdauer(eigen, entry_id, schluessel, name))
        eigen.zyklus_bekannt.add(schluessel)
    return aus


# ----------------------------------------------------------------------------------------------------------------------
# 5b: die Meldungen
# ----------------------------------------------------------------------------------------------------------------------
async def _konfig_mit_aus(hass: HomeAssistant) -> Any:
    """Die Einrichtung der 10 Automationen, auch ausgeschaltet (uebernommen sind sie aus); seit Stufe 2d, Schritt 7 nur, bis sie im
    eigenen Speicher steht."""
    return await konfiguration_aus_ha(hass, mit_aus=True)


def _handy(name: Any) -> str:
    text = str(name or "").strip().lower()
    return text[len("notify."):] if text.startswith("notify.") else text


class EigeneMeldungen(GeraeteMeldungenSchatten):
    """Uebernommen: der Kern der Meldungen fuehrt aus (Kopf der Datei). Von der Grundlage (bis Stufe 2d, Schritt 8 der Schatten) kommen
    der Zustand des Kerns, der Wecker und die Eingaenge; die Einrichtung kommt seit Stufe 2d, Schritt 7 aus dem eigenen Speicher (einmal
    aus HA). Den Vergleich mit HA gibt es seit Schritt 8 nicht mehr (bis dahin ruhte er hier)."""

    def __init__(self, hass: HomeAssistant, ausfuehrer: Any, eigen: Optional[EigeneGeraete] = None,
                 konfig_leser: Optional[Callable] = None, sonnenuntergang: Optional[Callable] = None,
                 blueprint_pruefer: Optional[Callable] = None, speicherladen_quelle: Optional[Callable[[], Any]] = None) -> None:
        # Stufe 2d, Schritt 7: die Einrichtung aus dem eigenen Speicher (_konfig_eigen); aus HA (konfig_leser) nur, bis sie dort steht.
        # Die Blueprint-Dateien liest 5b nicht mehr (bis dahin ihre sha256 fuer die Anzeige).
        super().__init__(hass, konfig_leser=self._konfig_eigen, sonnenuntergang=sonnenuntergang,
                         blueprint_pruefer=blueprint_pruefer if blueprint_pruefer is not None else False, ausfuehrer=ausfuehrer)
        self._aus_ha = konfig_leser or _konfig_mit_aus
        self.uebernommen = True
        self.status = STATUS_EIGEN
        self.eigen = eigen
        self._speicherladen_quelle = speicherladen_quelle
        self._speicher = Store(hass, SPEICHER_VERSION, SPEICHER_5B)
        self._gespeichert: Optional[Dict[str, Any]] = None
        self._gespeichert_stand: Any = None
        self._konfig_gespeichert: Optional[M.Konfiguration] = None  # die Einrichtung im eigenen Speicher
        self.konfig_von: Optional[str] = None  # woher sie einmal kam (KONFIG_AUS_HA)
        self.konfig_seit: Optional[str] = None
        self.konfig_speicher_fehler: Optional[str] = None  # die Einrichtung im Speicher war nicht lesbar (dann neu aus HA)
        self.merker_von: Optional[str] = None
        self.seit: Optional[str] = None
        self.zaehler_eigen: Dict[str, int] = {k: 0 for k in ZAEHLER_5B}
        self.letzte_eigen: List[Dict[str, Any]] = []
        self._schlange: List[M.Aufruf] = []
        self._aufgabe: Any = None
        self._aktiv = True

    # ------------------------------------------------------------------------------------------------------------------
    async def vorbereiten(self) -> None:
        """Den eigenen Speicher laden: steht dort eine laufende Uebernahme, beginnt der Kern mit ihren Merkern, sonst mit HAs Helfern.
        Steht dort die Einrichtung (seit Stufe 2d, Schritt 7), gilt sie; ist sie nicht lesbar, wird sie neu aus HA gelesen."""
        try:
            g = await self._speicher.async_load()
        except Exception as err:  # noqa: BLE001 - dann wie beim ersten Oeffnen
            g = None
            _LOGGER.warning("FOXhome Meldungen der Geraete: Speicher nicht lesbar (%s)", type(err).__name__)
        if isinstance(g, dict) and g.get("uebernommen") and isinstance(g.get("merker"), dict):
            self._gespeichert = g
            self.seit = g.get("seit")
        else:
            self.seit = iso(time.time())
        if isinstance(g, dict) and g.get("konfiguration") is not None:
            try:
                self._konfig_gespeichert = M.konfiguration_aus_daten(g["konfiguration"])
            except ValueError as err:
                self.konfig_speicher_fehler = str(err)
                _LOGGER.warning("FOXhome Meldungen der Geraete: Einrichtung im Speicher nicht lesbar (%s), sie kommt neu aus HA", err)
            else:
                self.konfig_von = g.get("konfiguration_von") if isinstance(g.get("konfiguration_von"), str) else None
                self.konfig_seit = g.get("konfiguration_seit") if isinstance(g.get("konfiguration_seit"), str) else None

    async def _konfig_eigen(self, hass: HomeAssistant) -> Tuple[Optional[M.Konfiguration], dict]:
        """Stufe 2d, Schritt 7: die Einrichtung aus dem eigenen Speicher. Steht dort keine, einmal aus HA (die 10 Automationen, auch
        ausgeschaltet): ganz gelesen und nicht leer, kommt sie in den Speicher und gilt von da an allein; sonst gilt sie fuer diesen Lauf,
        und der naechste Start liest wieder. Kommt aus HA nichts (keine dieser Automationen, so in jedem Haushalt ausser dem des
        Betreibers, oder HA hat keine Automationen geladen), gilt seit 0.22.2 FOXhomes eigene Einrichtung (_konfig_einrichtung): nie im
        Speicher, sie folgt bei jedem Start und jedem Neuladen der Automationen den Geraeten und Handys; was HA sagte, steht unter "ha"."""
        k = self._konfig_gespeichert
        if k is not None:
            return k, {"fertig": len(k.fertig), "sperr": len(k.sperr), "sonne": k.sonne is not None, "aus": [],
                       "warnungen": M.pruefe_konfiguration(k), "wortlaut": {}, "von": KONFIG_AUS_SPEICHER, "seit": self.konfig_seit}
        konfig, info = await self._aus_ha(hass)
        info = dict(info or {})
        aus_ha = konfig is not None and (konfig.fertig or konfig.sperr or konfig.sonne is not None)
        if aus_ha and not info.get("unvollstaendig"):
            self._konfig_gespeichert = konfig
            self.konfig_von, self.konfig_seit = KONFIG_AUS_HA, iso(time.time())
            self._speicher.async_delay_save(self._daten, 0)
            info.update(von=KONFIG_AUS_HA, seit=self.konfig_seit)
        if aus_ha:
            return konfig, info
        eigen = self._konfig_einrichtung()
        return eigen, {"fertig": len(eigen.fertig), "sperr": 0, "sonne": False, "aus": list(info.get("aus") or []),
                       "warnungen": M.pruefe_konfiguration(eigen), "wortlaut": {}, "unvollstaendig": list(info.get("unvollstaendig") or []),
                       "von": KONFIG_AUS_EINRICHTUNG, "ha": list(info.get("warnungen") or [])}

    def _konfig_einrichtung(self) -> M.Konfiguration:
        """0.22.2: FOXhomes eigene Einrichtung der Meldungen: je Geraet von FOXdev (Schluessel und Name, wie die Zyklusdauer sie fuehrt)
        eine Fertigmeldung an die Handys des Haupteintrags (kern.geraete_meldungen.konfiguration_aus_einrichtung)."""
        geraete = self.eigen.geraete_schluessel() if self.eigen is not None else []
        handys = bestand.von(getattr(self, "ausfuehrer", None)).haupt.get(einrichtung.HANDYS) or ()
        return M.konfiguration_aus_einrichtung(list(geraete), list(handys))

    @callback
    def _neu_geladen(self, event: Any) -> None:
        """Steht die Einrichtung im eigenen Speicher (seit Stufe 2d, Schritt 7), aendert das Neuladen der Automationen nichts (bis dahin
        las 5b sie dann neu und haengte den Kern neu an); vorher wie im Schatten."""
        if self._konfig_gespeichert is None:
            super()._neu_geladen(event)

    def anmelden(self) -> List[Callable[[], None]]:
        """Hoert auf das Neuladen der Automationen und die Knoepfe; seit Stufe 2d nicht mehr auf die 10 Automationen (bis dahin fuer
        die Anzeige des Melde-Riegels) und seit Schritt 8 nicht mehr auf FOXcores Projektion (die Projektion kommt von FOXhome selbst,
        quellen). Nicht auf FOXcores Ereignisse, Ausloesungen und Dienstaufrufe; Status und Ereignisse kommen von 5a, der Start nach
        dessen erstem Takt."""
        self._start_art = "anhaengen" if _laeuft(self.hass) else "start"
        ab = [
            self.hass.bus.async_listen("automation_reloaded", self._neu_geladen),
            self.hass.bus.async_listen(M.KNOPF_EREIGNIS, self._knopf),
        ]
        ab.append(self._aufraeumen)
        return ab

    def _aufraeumen(self) -> None:
        """Beim Entladen: dazu nichts mehr ausfuehren (was noch wartet, verwirft die Schlange gezaehlt)."""
        super()._aufraeumen()
        self._aktiv = False

    async def abschluss(self) -> None:
        if self.z is not None or self._gespeichert is not None:
            await self._speicher.async_save(self._daten())

    # ------------------------------------------------------------------------------------------------------------------
    # Eingaenge
    # ------------------------------------------------------------------------------------------------------------------
    def _zustand_lesen(self, eid: str) -> Any:
        if eid == self.status:
            return None if self.eigen is None else self.eigen.status_lesen()
        return super()._zustand_lesen(eid)

    def _dose_zu(self, schluessel: str) -> str:
        """Stufe 4e: die Dose eines Geraets der Meldungen (ihre Einrichtung nennt den Schluessel, bisher die Dose) aus FOXdevs Liste;
        ohne FOXdev der Schluessel selbst."""
        return self.eigen.dose_zu(schluessel) if self.eigen is not None else schluessel

    def status_gewechselt(self, status: Any, t: float) -> None:
        """5a: FOXhomes Status hat sich geaendert (wie HAs state_changed an sensor.foxplugs_status)."""
        if not self.gestartet:
            self._spiegel[self.status] = status
            return
        self._eingang(("quelle", self.status, status, t))

    def ereignis(self, typ: str, daten: Any, t: float) -> None:
        """5a: eines von FOXplugs' Ereignissen (fertig, ende erkannt, trocknen), im Prozess statt auf HAs Bus."""
        self.zaehler_eigen["ereignisse"] += 1
        if not self.gestartet:
            return
        self._eingang(("bus", typ, daten, None, t))

    @callback
    def _knopf(self, event: Any) -> None:
        self.zaehler_eigen["knoepfe"] += 1
        self._bus(event)

    @callback
    def _zustand_dyn(self, event: Any) -> None:
        """Wie im Schatten, aber: an oder aus einer der Automationen aendert die Einrichtung nicht (sie wird auch ausgeschaltet gelesen);
        einen Merker in HA nimmt der Kern nicht (seine stehen im eigenen Speicher; bis Stufe 2d nahm er ihn, solange der Melde-Riegel
        zu war)."""
        if not self.gestartet:
            return
        eid = event.data.get("entity_id")
        neu = event.data.get("new_state")
        if eid in self._automationen or eid in (self.konfig_info.get("aus") or ()):
            return
        if eid in self._merker:
            return
        if eid in self._dosen:
            self._eingang(("quelle", eid, neu, _zeit(event)))

    def quellen(self, t: float) -> M.Quellen:
        q = super().quellen(t)
        # S5 (Plan FOXcore abschalten, Frage 11): ein Tipp fuehrt zu FOXhomes Geraeten; seit Stufe 4c, drittem Teil, der Link aus dem
        # Haupteintrag (ohne Pfad die Vorgabe)
        url = einrichtung.ansicht(bestand.von(getattr(self, "ausfuehrer", None)), "foxdev")
        if url is not None:
            q = dataclasses.replace(q, url=url)
        try:  # Baustein 6: die Projektion von FOXhome selbst (bis Stufe 2d, Schritt 8 ohne Baustein 6 FOXcores Sensor)
            projektion = self._speicherladen_quelle() if self._speicherladen_quelle is not None else None
        except Exception:  # noqa: BLE001 - ohne Projektion keine Frage "Sonne morgen"
            projektion = None
        return dataclasses.replace(q, speicherladen=projektion)

    def _merker_aus_ha(self) -> Tuple[Tuple[str, str], ...]:
        if self._gespeichert is not None:
            self.merker_von = "speicher"
            m = self._gespeichert.get("merker") or {}
            return tuple(sorted((str(n), "" if w is None else str(w)) for n, w in m.items() if n in self._merker))
        self.merker_von = "helfer"
        return super()._merker_aus_ha()

    def _zuletzt_aus_ha(self) -> Optional[float]:
        if self._gespeichert is not None:
            wert = self._gespeichert.get("zuletzt")
            return float(wert) if isinstance(wert, (int, float)) and not isinstance(wert, bool) else None
        return super()._zuletzt_aus_ha()

    # ------------------------------------------------------------------------------------------------------------------
    # Ausfuehren
    # ------------------------------------------------------------------------------------------------------------------
    def _schritt(self, ereignis: M.Ereignis, t: float) -> None:
        if self.z is None or self.konfig is None:
            return
        try:
            r = M.schritt(self.z, self.quellen(t), ereignis)
        except Exception as err:  # noqa: BLE001 - ein Rechenfehler darf Home Assistant nicht stoeren
            self.fehler = f"{type(err).__name__}: {err}"
            self.fehler_zahl += 1
            _LOGGER.warning("FOXhome Meldungen der Geraete: %s bei %s", self.fehler, ereignis.art)
            return
        self.z = r.zustand
        if r.aufrufe:
            self._schlange.extend(r.aufrufe)
            self._anstossen()
        self._speichern_wenn_anders()

    def _anstossen(self) -> None:
        if self._schlange and (self._aufgabe is None or (hasattr(self._aufgabe, "done") and self._aufgabe.done())):
            self._aufgabe = self.hass.async_create_task(self._abarbeiten(), name="foxhome_geraete_meldungen")

    async def _abarbeiten(self) -> None:
        """Die Aufrufe nacheinander, je mit Warten auf HA (wie die Schritte der Automationen)."""
        while self._schlange:
            if not self._aktiv:
                self.zaehler_eigen["rest_verworfen"] += len(self._schlange)
                self._schlange = []
                return
            a = self._schlange.pop(0)
            try:
                await self._ausfuehren(a)
            except Exception as err:  # noqa: BLE001 - ein Fehler darf die Schlange nicht anhalten
                self.zaehler_eigen["fehler"] += 1
                self.fehler = f"{type(err).__name__}: {err}"
                _LOGGER.warning("FOXhome Meldungen der Geraete: %s", self.fehler)

    async def _ausfuehren(self, a: M.Aufruf) -> None:
        if (a.domain, a.dienst) == ("input_text", "set_value"):
            self.zaehler_eigen["merker_gesetzt"] += 1  # der Merker steht im Zustand des Kerns und im eigenen Speicher
            return
        befehl = (a.domain, a.dienst) == ("foxcore", "foxplugs_befehl")
        domain = "foxhome" if befehl else a.domain  # uebernommen nie FOXcores Befehl, sondern FOXhomes eigener Dienst
        try:
            ausgang = await self.ausfuehrer.ausfuehren(domain, a.dienst, a.inhalt, teil=TEIL_5B)
        except Exception as err:  # noqa: BLE001 - wie ein Fehler der Dienststelle
            ausgang = f"fehler:{type(err).__name__}: {err}"
        art = str(ausgang).split(":", 1)[0]
        if art == "ok":
            self.zaehler_eigen["befehle" if befehl else "gesendet"] += 1
        elif art in ("verweigert", "verriegelt", "ausgelassen"):
            self.zaehler_eigen[art] += 1
        else:
            self.zaehler_eigen["fehler"] += 1
        self._eintragen(a, art)
        # Wie HA: ein fehlender Dienst beendet den Lauf (auch mit continue_on_error), ein Fehler ohne continue_on_error auch
        if (art == "ausgelassen" and "Dienst nicht angemeldet" in str(ausgang)) or (art in ("fehler", "zeitablauf")
                                                                                   and not a.weiter_bei_fehler):
            rest = [x for x in self._schlange if (x.zeit, x.automation) == (a.zeit, a.automation)]
            if rest:
                self._schlange = [x for x in self._schlange if (x.zeit, x.automation) != (a.zeit, a.automation)]
                self.zaehler_eigen["rest_verworfen"] += len(rest)
        self._melden()

    def _eintragen(self, a: M.Aufruf, ausgang: str) -> None:
        eintrag = {"zeit": iso(a.zeit), "automation": a.automation, "dienst": self._label(a.domain, a.dienst), "ausgang": ausgang}
        self.letzte_eigen = (self.letzte_eigen + [eintrag])[-LETZTE_MAX:]

    # ------------------------------------------------------------------------------------------------------------------
    # Speicher
    # ------------------------------------------------------------------------------------------------------------------
    def _daten(self) -> Dict[str, Any]:
        """Die Merker (erst, wenn der Kern laeuft oder sie schon im Speicher stehen) und die Einrichtung (seit Stufe 2d, Schritt 7)."""
        daten: Dict[str, Any] = {}
        if self.z is not None or self._gespeichert is not None:
            if self.z is not None:
                merker = {n: w for n, w in self.z.merker}
                zuletzt = self.z.zuletzt
            else:
                merker = dict((self._gespeichert or {}).get("merker") or {})
                zuletzt = (self._gespeichert or {}).get("zuletzt")
            daten.update(uebernommen=True, seit=self.seit, merker=merker, zuletzt=zuletzt)
        if self._konfig_gespeichert is not None:
            daten.update(konfiguration=M.konfiguration_als_daten(self._konfig_gespeichert), konfiguration_von=self.konfig_von,
                         konfiguration_seit=self.konfig_seit)
        daten["gespeichert"] = iso(time.time())
        return daten

    def _speichern_wenn_anders(self) -> None:
        if self.z is None:
            return
        stand = (self.z.merker, self.z.zuletzt)
        if stand == self._gespeichert_stand:
            return
        self._gespeichert_stand = stand
        self._speicher.async_delay_save(self._daten, 0)

    # ------------------------------------------------------------------------------------------------------------------
    # Fuer die Dienststelle und die Anzeige
    # ------------------------------------------------------------------------------------------------------------------
    def meldeziele(self) -> Dict[str, List[str]]:
        """Was die Einrichtung der 10 Automationen an Handys (notify-Dienste ohne "notify."), Sprachdiensten und Tablets nennt."""
        k = self.konfig
        if k is None:
            return {}
        handys = {_handy(h) for f in k.fertig for h in f.handys} | {_handy(h) for s in k.sperr for h in s.handys}
        if k.sonne is not None:
            handys |= {_handy(h) for h in k.sonne.handys} | {_handy(p.handy) for p in k.sonne.personen}
        sprachdienste = {str(f.sprachdienst).strip() for f in k.fertig if f.sprachdienst}
        tablets = {str(t).strip() for f in k.fertig for t in f.tablets}
        return {"handys": sorted(h for h in handys if h), "sprachdienste": sorted(sprachdienste), "tablets": sorted(tablets)}

    def grund(self) -> Optional[str]:
        """Warum FOXhome gerade nicht schickt (None: es schickt). Seit Stufe 2d nur noch, wenn es nicht bereit ist."""
        if not self.bereit:
            return self.fehler or "nicht bereit"
        return None

    def probleme(self) -> int:
        z = self.zaehler_eigen
        return z["verweigert"] + z["verriegelt"] + z["fehler"] + self.fehler_zahl

    def anzeige(self) -> Dict[str, Any]:
        k = self.z
        return {"seit": self.seit, "merker_von": self.merker_von, "zaehler": dict(self.zaehler_eigen), "wartend": len(self._schlange),
                "letzte": list(self.letzte_eigen),
                "kern": None if k is None else {"merker": len(k.merker), "zuletzt": iso(k.zuletzt), "abend": iso(k.abend),
                                                "in_wartezeit": [st.automation for st in k.sperr if st.lauf is not None]}}

    def sichtbar(self) -> tuple:
        return (super().sichtbar(), tuple(sorted(self.zaehler_eigen.items())), self.merker_von)
