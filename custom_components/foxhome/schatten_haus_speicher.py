"""FOXhome, Baustein 6c: FOXhomes eigene Bilanz und Haus- und Speicherzahlen (seit der Uebernahme von Baustein 6).

Bis Stufe 2d der Gliederung, Schritt 8 (10.12.2026; docs/gliederung_plan_2026-12-08.md) stand hier dazu der Schatten von FOXdures Haus-
und Speicherzahlen und FOXcores Bilanz (Baustein 6c Stufe 3 vom 03.12.2026; Plan Baustein 6 in docs/baustein6_foxcore_quellen_plan_2026-12-02.md,
angenommen am 02.12.2026; Stufe 1
und 2 in docs/baustein6c_haus_speicher_2026-12-03.md): Ohne die Uebernahme rechnete er Stichproben von FOXdures Takten und des
Livekanals mit FOXhomes Kern nach - zahlen() mit den Zeilen von FOXcores foxcore_history.db, wie sie zur Zeit des Takts in der Datei
standen (auch mit beiden Lesungen um ihn und ihrer Mischung, Befund 1), die Bilanz mit den Summen aus FOXcores energy_flow - und verglich
exakt mit FOXdures Zusammenfassung, FOXplugs' Sicht, der Projektion an sensor.foxcore_foxdure_speicherladen und den zwei Sensoren des
Livekanals (Sensor sensor.foxhome_haus_speicher_schatten, seit Stufe 2c nicht mehr angelegt); waehrend er rechnete, waren die Warnungen
des Kerns in seinem Faden stumm. FOXcore ist seit S8 (07.12.2026) aus, Baustein 6 gibt es seit Schritt 8 immer (8c1): Es gab nichts
mehr zu vergleichen. Geblieben ist die eigene Rechnung mit eigenem Takt:
  Bilanz      alle 2 s (gerade Sekunden) wie FOXcores Livekanal: HomeAssistantLiveData mit dem Netzzaehler der Einstellung und je Speicher
              einem Schnappschuss aus seinen Entitaeten (unten). Die Werte zeigen sensor.foxsun_hausverbrauch und
              sensor.foxsun_netzeinspeisung (sensor.py).
  zahlen()    alle 3 s wie FOXdure: FOXhomes Verlauf (foxhome_verlauf.db aus 6a, nur lesend, 12 s nach jeder Viertelstunde und erst, wenn 6a
              die Uebergabe gemacht hat - der Merker steht in derselben Datei), die Prognose aus prognose_quelle (6b), die Speicher, das
              Ladeziel und die Abgabedecke aus der Einstellung. Das Ergebnis, die 13 Felder, liegt in stand_zahlen fuer die Geraete (5a,
              geraete_eigen._eingaben) und die Meldungen (5b, geraete_eigen.projektion_aus).
  Verlauf     Die Zeilen fuer die Fenster von zahlen() (14 Tage mit 1 h Rand zurueck und 2 Tagen voraus) haelt FOXhome im Speicher und
              filtert je Aufruf wie FOXcores query_range (dieselbe Abfrage, Textvergleich der Zeiten, Reihenfolge, Typen); unveraenderte
              Zeilen der vorigen Lesung bleiben dasselbe Objekt. Fehlt nach der Lesung die neue Viertelstunde, liest FOXhome noch
              NACHLESEN_MAX-mal (Sekunde 27 und 57); bis 6a die Uebergabe gemacht hat, alle 30 s nur den Merker.
FOXhome schreibt nur seine eigenen Sensoren; in HA wird nichts gesetzt, gerufen oder gefeuert (V13), die Datei nur gelesen. Datenschutz:
Die Speicher heissen im Kern speicher_1..n, Fehler stehen nur mit Art und Stelle im Log. Die Zaehler (eigene, gruende, lesungen, kosten,
rechenfehler, fehler, bereit) zeigte bis Schritt 8 der Sensor des Schattens, seitdem lesen sie nur die Pruefungen.

Seit S5 des Plans zum Abschalten von FOXcore (06.12.2026, docs/foxcore_abschalten_plan_2026-12-06.md 1.4, "Speicher aus Eigenschaften")
liest die eigene Rechnung Netzzaehler, Sonne, Akku und je Speicher Ladestand, Inhalt, Kapazitaet, Boden, Obergrenze und Nennleistung aus
den Entitaeten der Einstellung (kern/speicher_eigenschaften.py), ohne FOXcore. Die Bilanz bekommt je Speicher einen Schnappschuss (die
Summen und den gewichteten Ladestand rechnet sie wie FOXcore aus seinen Geraeten), zahlen() die Speicher, das Ladeziel der Einstellung
und die Abgabedecke wie FOXcores _fleet_rollup. Fehlt ein Messwert, rechnet die Bilanz mit den anderen; fehlen Boden oder Obergrenze,
rechnet zahlen() in diesem Takt nicht (Grund speicher_<n>_boden oder _obergrenze). Aus jeder Bilanz kommen dazu Sonne, Speicherleistung
(+ Abgabe), Ladestand, Inhalt und Kapazitaet fuer die fuenf Sensoren sensor.foxsun_sonnenleistung, _speicherleistung,
_speicher_ladestand, _speicher_inhalt und _speicher_kapazitaet (Nachfolger von FOXcores Sensoren, gerundet wie dort).
Bis Stufe 2d, Schritt 6 der Gliederung (09.12.2026, docs/gliederung_plan_2026-12-08.md) war das eine von zwei Quellen: Die Vorgabe
"foxcore" nahm den Zaehler aus FOXcores Einstellung, Sonne und Akku aus FOXcores Livekanal (nicht aelter als 30 s), die Speicher aus
FOXdures Geraetezeilen (nicht aelter als 300 s) und FOXcores Einstellung, ohne prognose_quelle FOXsuns Instanz. Seitdem gilt nur die
Einstellung: Ohne eine gueltige (Netzzaehler und mindestens ein Speicher) gibt es weder Bilanz noch zahlen() (Grund einstellung), und die
sieben Sensoren sind nicht verfuegbar.
"""

from __future__ import annotations

import bisect
import copy
import json
import logging
import math
import os
import sqlite3
import time
import traceback
import types
import weakref
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_utc_time_change

from .anlage_werte import wert
from .kern import geraete_uhr as U
from .kern import haus_bilanz as HB
from .kern import haus_speicher as HS
from .kern import speicher_eigenschaften as SE
from .schatten_verlauf import EIGENE_DATEI as VERLAUF_DATEI, MERKER, MODUS_UEBERNOMMEN
from .zeitgeber import geplant

_LOGGER = logging.getLogger(__name__)

# Rueckfaelle der Bilanz (seit Stufe 6b nicht mehr im Kern): Netzzaehler und Hausverbrauchs-Vorlage einer Anlage, aus der privaten
# Datei. Ohne sie bleibt die Tabelle leer: der Zaehler kommt nur aus der Einstellung, der Hausverbrauch nur aus der Bilanz.
HB.LIVE_SOURCES.update(wert("LIVE_SOURCES", {}))

# Die 13 Felder, die zahlen() liefert (kern/haus_speicher.zahlen), wie FOXdure sie in seine Zusammenfassung legte: der Inhalt von
# stand_zahlen
FELDER = ("avg_house_consumption_kw", "hourly_consumption_profile_kw", "total_reserve_configured_kwh", "fleet_discharge_ceiling_w",
          "day_balance", "voll_um", "voll_kwh", "schon_voll", "ueberschuss_ab", "ueberschuss_bis", "ueberschuss_kwh", "spitze_kwh",
          "solar_fed_cap_kwh")
LESE_SEKUNDEN = (27, 57)                      # nachgelesen wird nur zu diesen Takten: fern vom Schreiben des Verlaufs (Sekunde 10)
VIERTELSTUNDE_S = 900
FC_SCHREIBT_S = 10                            # 6a schreibt zur Sekunde 10 (schatten_verlauf.LESEN_S), wie FOXcores history_collector
ZEILEN_S = HS.DEFAULT_CONSUMPTION_PROFILE_LOOKBACK_DAYS * 86400.0   # das laengste Fenster von zahlen(): 14 Tage
ZEILEN_RAND_S = 3600.0                        # die Lesung reicht 1 h weiter zurueck
ZEILEN_VORAUS_S = 2 * 86400.0                 # und 2 Tage voraus (die Fenster von zahlen() enden zur Zeit des Takts)
NUR_ANZEIGE = "nur_anzeige"                   # kern/geraete_sonne.NUR_ANZEIGE_ATTR: der Merker der Plan-Prognose (#296)
SQL_ZEILEN = ("SELECT slot_start_utc, grid_import_kwh, grid_export_kwh, solar_kwh, battery_charge_kwh, battery_discharge_kwh, "
              "dynamic_price_ct_kwh, fixed_price_ct_kwh, ev_charged_kwh, ev_delivered_kwh, fixed_base_price_eur_month, ev_grid_kwh, "
              "ev_storage_kwh, ev_simulated FROM energy_price_history WHERE slot_start_utc >= ? AND slot_start_utc < ? "
              "ORDER BY slot_start_utc ASC")
SPALTEN = ("slot_start_utc", "grid_import_kwh", "grid_export_kwh", "solar_kwh", "battery_charge_kwh", "battery_discharge_kwh",
           "dynamic_price_ct_kwh", "fixed_price_ct_kwh", "ev_charged_kwh", "ev_delivered_kwh", "fixed_base_price_eur_month", "ev_grid_kwh",
           "ev_storage_kwh", "ev_simulated")
# FOXhomes eigener Takt (Kopf der Datei; bis Stufe 2d, Schritt 8 nur nach der Uebernahme)
EIGEN_BILANZ_SEKUNDEN = tuple(range(0, 60, 2))   # die Bilanz alle 2 s, wie FOXcores Livekanal
EIGEN_ZAHLEN_SEKUNDEN = tuple(range(0, 60, 3))   # zahlen() alle 3 s, wie FOXdure; darunter 27 und 57, die Lesungen von FOXhomes Verlauf
EIGEN_LESE_S = 12       # FOXhomes Verlauf lesen: 12 s nach jeder Viertelstunde (6a schreibt sie zur Sekunde 10)
NACHLESEN_MAX = 4       # fehlt dann ihre Zeile, so oft noch einmal lesen (Sekunde 27 und 57)


# ----------------------------------------------------------------------------------------------------------------------
# Kleine Rechnungen
# ----------------------------------------------------------------------------------------------------------------------
def iso(ts: Optional[float]) -> Optional[str]:
    return None if ts is None else datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def zeit_text(t: datetime) -> str:
    """Eine Zeit, wie FOXcores history_store sie in die Abfrage legt (_iso: UTC, isoformat)."""
    return t.astimezone(timezone.utc).isoformat()


def erwartete_viertelstunde(t: float) -> str:
    """Die juengste Viertelstunde, die 6a zur Zeit t (Sekunden) in FOXhomes Verlauf geschrieben haben sollte (bis Stufe 2d, Schritt 8 auch
    FOXcore in seine Datei): die, deren Ausloeser (Ende + 10 s) nicht nach t liegt. Als Text wie in der Datei (record_slot:
    _iso(slot_start))."""
    start = math.floor((t - VIERTELSTUNDE_S - FC_SCHREIBT_S) / VIERTELSTUNDE_S) * VIERTELSTUNDE_S
    return zeit_text(datetime.fromtimestamp(start, tz=timezone.utc))


def _verweis(objekt: Any) -> Callable[[], Any]:
    """Ein Verweis auf das Objekt der Prognose-Quelle (bis Stufe 2d, Schritt 8 auch auf FOXcores Objekte), der es nicht am Leben haelt
    (schwach); geht das nicht, ein starker."""
    try:
        return weakref.ref(objekt)
    except TypeError:
        return lambda: objekt


_PAKET = os.path.dirname(os.path.abspath(__file__))


def _ort(err: BaseException) -> str:
    """Wo in FOXhome eine Ausnahme entstand (Datei:Zeile), ohne ihren Text - der koennte Werte oder Kennungen tragen."""
    for rahmen in reversed(traceback.extract_tb(err.__traceback__)):
        if os.path.abspath(rahmen.filename).startswith(_PAKET + os.sep):
            return f"{os.path.basename(rahmen.filename)}:{rahmen.lineno}"
    return "?"


class _EingangFehlt(Exception):
    pass


class Kosten:
    """Zahl, Summe und Groesstes je Messung in Millisekunden (perf_counter: die echte Uhr, auch wenn eine Probe time.time stellt)."""

    def __init__(self) -> None:
        self.werte: Dict[str, List[float]] = {}

    def buchen(self, name: str, sekunden: float) -> None:
        w = self.werte.setdefault(name, [0, 0.0, 0.0])
        ms = sekunden * 1000.0
        w[0] += 1
        w[1] += ms
        w[2] = max(w[2], ms)


# ----------------------------------------------------------------------------------------------------------------------
# FOXhomes Verlauf: die Zeilen im Speicher, gefiltert wie FOXcores query_range (bis Stufe 2d, Schritt 8 auch FOXcores Datei)
# ----------------------------------------------------------------------------------------------------------------------
class Stand:
    """Die Zeilen von energy_price_history einer Lesung in [von, bis), so wie FOXcores query_range sie liefert (dieselbe Auswahl, dieselben
    Schluessel, sortiert nach slot_start_utc). start/ende: wann gelesen wurde (vor und nach der Abfrage)."""

    def __init__(self, von: str, bis: str, zeilen: List[Dict[str, Any]]) -> None:
        self.von, self.bis, self.zeilen = von, bis, zeilen
        self.slots = [z["slot_start_utc"] for z in zeilen]
        # ORDER BY slot_start_utc mit SQLites BINARY-Vergleich: bei Text dieselbe Ordnung wie Pythons str-Vergleich (UTF-8-Bytes und
        # Codepunkte ordnen gleich). Nur dann darf bisect suchen; sonst wird jede Zeile verglichen.
        self.sortiert = all(isinstance(s, str) for s in self.slots) and all(a <= b for a, b in zip(self.slots, self.slots[1:]))
        self.start: float = 0.0
        self.ende: float = 0.0

    def hat(self, slot: str) -> bool:
        if self.sortiert:
            i = bisect.bisect_left(self.slots, slot)
            return i < len(self.slots) and self.slots[i] == slot
        return slot in self.slots

    def _bereich(self, von: str, bis: str) -> List[Dict[str, Any]]:
        if self.sortiert:
            lo = bisect.bisect_left(self.slots, von)
            hi = bisect.bisect_left(self.slots, bis, lo)
            return self.zeilen[lo:max(lo, hi)]
        return [z for z in self.zeilen if von <= z["slot_start_utc"] < bis]

    def abfrage(self, start: str, ende: str) -> List[Dict[str, Any]]:
        """query_range(start, end) mit den Texten der Grenzen: die Zeilen mit start <= slot_start_utc < end, aelteste zuerst, als Kopien."""
        if start < self.von or ende > self.bis:
            raise _EingangFehlt("zeilen_fenster")
        return [dict(z) for z in self._bereich(start, ende)]


def _zeile_gleich(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """Exakt gleich: dieselben Schluessel, je Wert derselbe Typ und dieselbe Schreibweise (repr)."""
    return list(a) == list(b) and all(type(x) is type(y) and repr(x) == repr(y) for x, y in zip(a.values(), b.values()))


def zeilen_lesen(pfad: str, von: str, bis: str, vorher: Optional[Stand] = None) -> Tuple[Stand, float]:
    """Die Datei des Verlaufs (FOXhomes foxhome_verlauf.db, das Schema von FOXcores foxcore_history.db; bis Stufe 2d, Schritt 8 las der
    Schatten so auch FOXcores Datei), nur lesend und kurz (mode=ro, eine Abfrage, keine offene Verbindung): die Zeilen in [von, bis) mit
    FOXcores Abfrage (history_store.query_range: dieselben Spalten, dieselbe Bedingung, dieselbe Ordnung, dieselben dicts). Unveraenderte
    Zeilen der vorigen Lesung werden weiterverwendet (dasselbe Objekt): so kostet ein Stand nur seine Liste. (Stand, Dauer in s)"""
    p0 = time.perf_counter()
    if not os.path.exists(pfad):
        raise FileNotFoundError("Datei des Verlaufs fehlt")
    con = sqlite3.connect(f"file:{pfad}?mode=ro", uri=True, timeout=1.0)
    try:
        con.row_factory = sqlite3.Row
        roh = con.execute(SQL_ZEILEN, (von, bis)).fetchall()
    finally:
        con.close()
    alt = {z["slot_start_utc"]: z for z in vorher.zeilen} if vorher is not None else {}
    zeilen = []
    for r in roh:
        z = {k: r[k] for k in SPALTEN}
        a = alt.get(z["slot_start_utc"])
        zeilen.append(a if a is not None and _zeile_gleich(a, z) else z)
    return Stand(von, bis, zeilen), time.perf_counter() - p0


class StandAblage:
    """Die Ablage, die zahlen() bekommt: query_range aus dem Speicher, je Aufruf Kopien der Zeilen desselben Stands (FOXhome liest seinen
    Verlauf einmal, nicht je Fenster). Bis Stufe 2d, Schritt 8 nahm sie zwei Staende - der erste Aufruf (FOXdures Hausmittel, 48 h) las
    Stand a, jeder weitere (das Hausprofil, 14 Tage) Stand b -, so liess sich im Vergleich der Wettlauf aus Befund 1 nachstellen."""

    def __init__(self, stand: Stand) -> None:
        self._stand = stand

    def query_range(self, start: datetime, end: datetime) -> List[Dict[str, Any]]:
        return self._stand.abfrage(zeit_text(start), zeit_text(end))


def prognose_kopie(inst: Any) -> types.SimpleNamespace:
    """Das Objekt der Prognose (wie FOXsuns Instanz: last_forecast), so weit zahlen() es liest (parse_solar_forecast,
    kern/geraete_sonne.py): aus last_forecast je Stunde time, energy_kwh und date, dazu die Plan-Merker in der Nutzlast und an der Instanz
    (#296). Eine Kopie, kein Verweis; ein Standort in den Daten (bis Stufe 2d, Schritt 8 auch FOXsuns) kommt nicht mit."""
    lf = getattr(inst, "last_forecast", None)
    kopie: Any
    if isinstance(lf, dict):
        stunden = lf.get("hours")
        if isinstance(stunden, list):
            stunden = [{k: copy.deepcopy(e.get(k)) for k in ("time", "energy_kwh", "date")} if isinstance(e, dict) else copy.deepcopy(e)
                       for e in stunden]
        else:
            stunden = copy.deepcopy(stunden)
        kopie = {"hours": stunden}
        for k in (NUR_ANZEIGE, "plan"):
            if k in lf:
                kopie[k] = copy.deepcopy(lf[k])
    else:
        kopie = copy.deepcopy(lf)
    ns = types.SimpleNamespace(last_forecast=kopie)
    if getattr(inst, NUR_ANZEIGE, False):
        setattr(ns, NUR_ANZEIGE, True)
    return ns


# ----------------------------------------------------------------------------------------------------------------------
# FOXhomes eigene Rechnung: die Bilanz in der Ereignisschleife, Lesen und zahlen() im Executor (nur Kopien, kein hass)
# ----------------------------------------------------------------------------------------------------------------------
def bilanz_einstellung(zustaende: Any, e: SE.Einstellung, lesen: SE.Lesen, jetzt: datetime) -> Dict[str, Any]:
    """S5: die Bilanz eines Takts mit dem Netzzaehler der Einstellung und je Speicher einem Schnappschuss aus seinen
    Entitaeten (kern/speicher_eigenschaften.schnappschuesse); Summen und gewichteten Ladestand rechnet HomeAssistantLiveData wie FOXcore
    aus seinen Geraeten. Rueckfall sind Zaehler und Vorlage der privaten Datei (LIVE_SOURCES, seit Stufe 6b), sonst keiner."""
    # seit 0.22.1 mit dem Vorzeichen der Einrichtung (kern/haus_bilanz._netzleistung)
    eintrag = types.SimpleNamespace(options={"foxdure": {"p1_meter_entity_id": e.netz, "p1_meter_umgedreht": e.netz_umgedreht}})
    return HB.HomeAssistantLiveData(zustaende, eintrag, HB.Speicherliste(SE.schnappschuesse(e, lesen))).takt(jetzt)


def verlauf_lesen(pfad: str, von: str, bis: str, vorher: Optional[Stand]) -> Tuple[bool, Optional[Stand], float]:
    """FOXhomes Verlauf (6a), nur lesend: erst der Merker der Uebernahme - steht er auf uebernommen und nennt eine Uebergabe, sind FOXcores
    Bestand und FOXhomes eigene Viertelstunden in der Datei -, dann die Zeilen wie zeilen_lesen. (bereit, Stand oder None, Dauer in s)"""
    p0 = time.perf_counter()
    if not os.path.exists(pfad):
        return False, None, time.perf_counter() - p0
    con = sqlite3.connect(f"file:{pfad}?mode=ro", uri=True, timeout=1.0)
    try:
        if con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (MERKER,)).fetchone() is None:
            merker: Dict[str, Any] = {}
        else:
            merker = {str(r[0]): json.loads(r[1]) for r in con.execute(f"SELECT schluessel, wert FROM {MERKER}")}
    finally:
        con.close()
    if merker.get("modus") != MODUS_UEBERNOMMEN or not merker.get("uebergabe"):
        return False, None, time.perf_counter() - p0
    stand, _ = zeilen_lesen(pfad, von, bis, vorher)
    return True, stand, time.perf_counter() - p0


def eigene_zahlen(snap: Dict[str, Any]) -> Dict[str, Any]:
    """zahlen(): ein Stand von FOXhomes Verlauf fuer beide Fenster (FOXhome liest seine Datei einmal, nicht je Fenster), die Prognose als
    Kopie, Speicher, Ladeziel und Abgabedecke aus dem Schnappschuss der Einstellung (kern/speicher_eigenschaften). Die Warnungen des Kerns
    bleiben hoerbar (bis Stufe 2d, Schritt 8 waren sie nur im Vergleich des Schattens stumm, FOXcore meldete seine eigenen). Bis Stufe 2d,
    Schritt 6 ging es mit der Quelle FOXcore auch aus FOXdures Geraetezeilen und FOXcores Einstellung (speicher_bauen, die Warnungen dann
    stumm)."""
    return HS.zahlen(StandAblage(snap["stand"]), snap["jetzt"], copy.deepcopy(snap["prognose"]), list(snap["speicher"]), snap["ziel"],
                     snap["decke"])


# ----------------------------------------------------------------------------------------------------------------------
# In HA
# ----------------------------------------------------------------------------------------------------------------------
class HausSpeicherSchatten:
    """FOXhomes eigene Bilanz (alle 2 s) und zahlen() (alle 3 s) mit eigenem Takt (Kopf der Datei). Schreibt nichts selbst: Die sieben
    Sensoren hoeren auf werte_zuhoerer, die Geraete lesen stand_zahlen. prognose_quelle liefert die Prognose als Objekt mit last_forecast
    wie FOXsuns Instanz (6b), ohne sie rechnet zahlen() nicht (bis Stufe 2d, Schritt 6 galt dann FOXsuns Instanz). Bis Stufe 2d, Schritt 8
    (10.12.2026) rechnete er so nur uebernommen (uebernommen=True), sonst verglich er als Schatten Stichproben von FOXcores Takten mit
    FOXhomes Kern; der Name blieb."""

    def __init__(self, hass: HomeAssistant, uhr: Callable[[], float] = time.time, prognose_quelle: Optional[Callable[[], Any]] = None,
                 speicher_einstellung: Any = None) -> None:
        self.hass = hass
        self._uhr = uhr
        self._prognose_quelle = prognose_quelle
        # S5 (Plan zum Abschalten von FOXcore, 1.4): die eigene Rechnung nimmt die Speicher aus der Einstellung (Entitaeten), seit Stufe 2d,
        # Schritt 6 nur noch aus ihr (bis dahin war FOXcore die Vorgabe, self.quelle); sie gilt nur, wenn sie reicht (Netzzaehler und
        # mindestens ein Speicher; bis Stufe 2d, Schritt 8 dazu nur uebernommen, der Vergleich brauchte FOXcore)
        self.einstellung = speicher_einstellung if isinstance(speicher_einstellung, SE.Einstellung) else SE.Einstellung()
        self.verlauf_pfad = hass.config.path(*VERLAUF_DATEI)
        # Zaehler und Zeiten fuer die Pruefungen (bis Stufe 2d, Schritt 8 zeigte sie der Sensor des Schattens): bereit ab dem ersten
        # Ergebnis von zahlen(), die Takte, die Gruende fehlender Eingaenge, die Lesungen des Verlaufs, die Kosten, Rechenfehler und der
        # letzte Fehler (nur Art und Stelle)
        self.bereit = False
        self.eigene = {"bilanz": 0, "zahlen": 0, "eingang_fehlt": 0, "ausnahmen": 0, "ausgelassen": 0}
        self.gruende: Dict[str, int] = {}
        self.lesungen = {"gelesen": 0, "fehler": 0, "zuletzt": None, "zeilen": None}
        self.kosten = Kosten()
        self.rechenfehler = 0
        self.fehler: Optional[str] = None
        self._aktiv = True
        # die Werte fuer die zwei Sensoren und fuer 5a/5b
        self.verlauf_bereit = False
        self.haus_w: Optional[float] = None
        self.einspeisung_w: Optional[float] = None
        # S5: die fuenf Werte der Speicher aus derselben Bilanz (Nachfolger von FOXcores Sensoren, gerundet wie dort)
        self.sonne_w: Optional[float] = None
        self.speicher_w: Optional[float] = None
        self.speicher_soc: Optional[float] = None
        self.speicher_inhalt_kwh: Optional[float] = None
        self.speicher_kapazitaet_kwh: Optional[float] = None
        self.bilanz_ok = False
        self.bilanz_um: Optional[float] = None
        self.stand_zahlen: Optional[Dict[str, Any]] = None
        self.zahlen_um: Optional[float] = None
        self.werte_zuhoerer: List[Callable[[], None]] = []
        self._eigen_stand: Optional[Stand] = None
        self._eigen_liest = False
        self._eigen_gelesen = False
        self._eigen_rechnet = False
        self._nachlesen = 0
        self._eigen_lf_ref: Any = None
        self._eigen_lf_obj: Any = None
        self._eigen_lf_kopie: Optional[types.SimpleNamespace] = None

    # ------------------------------------------------------------------------------------------------------------------
    def anmelden(self) -> List[Callable[[], None]]:
        """Der eigene Takt: die Bilanz zu jeder geraden Sekunde, zahlen() zu jeder dritten (bis Stufe 2d, Schritt 8 nur uebernommen; sonst
        sah der Schatten alle 5 s nach FOXcores Takten und hoerte auf zwei seiner Sensoren)."""
        return [async_track_utc_time_change(self.hass, self._eigen_bilanz_zeit, second=EIGEN_BILANZ_SEKUNDEN),
                async_track_utc_time_change(self.hass, self._eigen_zahlen_zeit, second=EIGEN_ZAHLEN_SEKUNDEN),
                self._abmelden]

    def _abmelden(self) -> None:
        self._aktiv = False

    def _fehler_buchen(self, err: BaseException) -> None:
        self.rechenfehler += 1
        self.fehler = f"{type(err).__name__} ({_ort(err)})"
        _LOGGER.warning("FOXhome: Schatten der Haus- und Speicherzahlen: %s", self.fehler)

    @staticmethod
    def _zaehlen(ziel: Dict[str, int], schluessel: Any) -> None:
        ziel[schluessel] = ziel.get(schluessel, 0) + 1

    # ------------------------------------------------------------------------------------------------------------------
    # Der eigene Takt (Kopf der Datei)
    # ------------------------------------------------------------------------------------------------------------------
    def _werte_melden(self) -> None:
        for melden in list(self.werte_zuhoerer):
            melden()

    def _eigen_fehlt(self, grund: Optional[str]) -> None:
        """Ein Eingang fehlt: gezaehlt, je Grund (bis Stufe 2d, Schritt 8 meldete sich dazu der Sensor des Schattens, wenn der Grund neu
        war)."""
        self.eigene["eingang_fehlt"] += 1
        self._zaehlen(self.gruende, grund)

    @callback
    def _eigen_bilanz_zeit(self, jetzt: datetime) -> None:
        if not self._aktiv:
            return
        try:
            self._eigene_bilanz(jetzt)
        except Exception as err:  # noqa: BLE001 - FOXhomes Takt darf HA nicht stoeren
            self.haus_w = self.einspeisung_w = None
            self.sonne_w = self.speicher_w = self.speicher_soc = self.speicher_inhalt_kwh = self.speicher_kapazitaet_kwh = None
            self.bilanz_ok = False
            self._fehler_buchen(err)
            self._werte_melden()

    def _eigene_bilanz(self, jetzt: datetime) -> None:
        """Alle 2 s: die Bilanz mit dem Netzzaehler und den Speichern der Einstellung, aus HAs Zustaenden von jetzt (S5). Ohne gueltige
        Einstellung keine Bilanz (Grund einstellung) - die sieben Sensoren sind dann nicht verfuegbar, statt das Haus ohne Sonne und Akku zu
        zeigen; ihre Werte bleiben leer, wie beim Start (die Einstellung gilt fuer die Lebenszeit des Objekts; bis Stufe 2d, Schritt 8
        setzte dieser Zweig sie noch zurueck). Bis Stufe 2d, Schritt 6 ging es mit der Quelle FOXcore aus FOXcores Livekanal (Gruende
        foxcore, speicher, speicher_alt)."""
        daten = bilanz_einstellung(self.hass, self.einstellung, self._zustand_lesen, jetzt) if self.einstellung.aktiv else None
        if daten is None:
            self._eigen_fehlt("einstellung")
        else:
            self.haus_w, self.einspeisung_w = HB.hausverbrauch_w(daten), HB.netzeinspeisung_w(daten)
            self._speicherwerte(daten)
            self.bilanz_ok = True
            self.bilanz_um = jetzt.timestamp()
            self.eigene["bilanz"] += 1
        self._werte_melden()

    def _speicherwerte(self, daten: Dict[str, Any]) -> None:
        """S5: Sonne, Speicherleistung (+ Abgabe), Ladestand, Inhalt und Kapazitaet aus der Bilanz, gerundet wie FOXcores Sensoren
        (sensor.py: solar_power, battery_power, storage_soc, storage_available_energy, storage_capacity). Bis Stufe 2d, Schritt 6 kamen mit
        der Quelle FOXcore Ladestand, Inhalt und Kapazitaet aus FOXcores energy_flow, denn die Bilanz bekam dort nur Sonne und Akku."""
        fl = daten.get("energy_flow") if isinstance(daten.get("energy_flow"), dict) else {}
        self.sonne_w = HB._sensor_round(fl.get("solar_power_w"), 1)
        self.speicher_w = HB._sensor_round(fl.get("battery_power_w"), 1)
        self.speicher_soc = HB._sensor_round(fl.get("battery_soc_percent"), 1)
        self.speicher_inhalt_kwh = HB._sensor_round(fl.get("battery_available_kwh"), 2)
        self.speicher_kapazitaet_kwh = HB._sensor_round(fl.get("battery_capacity_kwh"), 2)

    def _zustand_lesen(self, entity_id: str) -> Optional[Tuple[Any, Any]]:
        """S5: der Zustand einer Entitaet der Einstellung fuer kern/speicher_eigenschaften (Zustand und Attribute), sonst None."""
        zustand = self.hass.states.get(entity_id)
        return None if zustand is None else (zustand.state, zustand.attributes)

    @callback
    def _eigen_zahlen_zeit(self, jetzt: datetime) -> None:
        if not self._aktiv:
            return
        try:
            # die geplante Sekunde fuer die Wahl der Lesung: HA ruft mit der echten Zeit (zeitgeber.py, 04.12.2026)
            self._verlauf_pruefen(jetzt, geplant(jetzt, EIGEN_ZAHLEN_SEKUNDEN))
            self._eigene_zahlen_starten(jetzt)
        except Exception as err:  # noqa: BLE001 - FOXhomes Takt darf HA nicht stoeren
            self._fehler_buchen(err)

    def _verlauf_pruefen(self, jetzt: datetime, plan: Optional[datetime] = None) -> None:
        """FOXhomes Verlauf lesen: beim ersten Takt; 12 s nach jeder Viertelstunde (6a schreibt sie zur Sekunde 10); bis 6a die Uebergabe
        gemacht hat alle 30 s (Sekunde 27 und 57, dann nur der Merker); fehlt die neue Viertelstunde, noch NACHLESEN_MAX-mal."""
        if self._eigen_liest:
            return
        plan = jetzt if plan is None else plan
        if plan.minute % 15 == 0 and plan.second == EIGEN_LESE_S:
            self._nachlesen = 0
        elif not self._eigen_gelesen:
            pass
        elif plan.second not in LESE_SEKUNDEN:
            return
        elif self.verlauf_bereit and self._eigen_stand is not None:
            if self._eigen_stand.hat(erwartete_viertelstunde(jetzt.timestamp())) or self._nachlesen >= NACHLESEN_MAX:
                return
            self._nachlesen += 1
        self._eigen_liest = self._eigen_gelesen = True
        self.hass.async_create_task(self._verlauf_lesen(), name="foxhome_haus_speicher_verlauf")

    async def _verlauf_lesen(self) -> None:
        start = self._uhr()
        von = zeit_text(datetime.fromtimestamp(start - ZEILEN_S - ZEILEN_RAND_S, tz=timezone.utc))
        bis = zeit_text(datetime.fromtimestamp(start + ZEILEN_VORAUS_S, tz=timezone.utc))
        try:
            bereit, stand, dauer = await self.hass.async_add_executor_job(verlauf_lesen, self.verlauf_pfad, von, bis, self._eigen_stand)
        except Exception as err:  # noqa: BLE001 - eine Lesung, die scheitert, wird zum naechsten Blick wiederholt
            self.lesungen["fehler"] += 1
            self._zaehlen(self.gruende, f"lesen_{type(err).__name__}")
            return
        finally:
            self._eigen_liest = False
        self.kosten.buchen("lesen", dauer)
        if not bereit or stand is None or not self._aktiv:
            return
        stand.start, stand.ende = start, self._uhr()
        self._eigen_stand, self.verlauf_bereit = stand, True
        self.lesungen.update(gelesen=self.lesungen["gelesen"] + 1, zuletzt=iso(stand.ende), zeilen=len(stand.zeilen))

    def _eigene_zahlen_starten(self, jetzt: datetime) -> None:
        if self._eigen_rechnet:
            self.eigene["ausgelassen"] += 1
            return
        snap, grund = self._eigen_schnappschuss(jetzt)
        if snap is None:
            self._eigen_fehlt(grund)
            return
        self._eigen_rechnet = True
        self.hass.async_create_task(self._eigene_zahlen(snap), name="foxhome_haus_speicher")

    def _eigen_schnappschuss(self, jetzt: datetime) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        """In der Ereignisschleife, ohne await, sofort gelesen: die Speicher, das Ladeziel und die Abgabedecke aus den Entitaeten der
        Einstellung (S5, kern/speicher_eigenschaften.speicher_fuer_zahlen), die Prognose (je neuem Objekt eine Kopie) und der Stand von
        FOXhomes Verlauf. Fehlt etwas: (None, Grund) - verlauf, zone, einstellung (keine gueltige), speicher_<n>_boden oder _obergrenze,
        prognose. Bis Stufe 2d, Schritt 6 ging es mit der Quelle FOXcore aus FOXdures Zusammenfassung und FOXcores Einstellung."""
        if not self.verlauf_bereit or self._eigen_stand is None:
            return None, "verlauf"
        if str(getattr(self.hass.config, "time_zone", None) or "UTC") != str(U.DEFAULT_TIME_ZONE):
            return None, "zone"  # der Kern rechnet in der Zone von kern/geraete_uhr
        if not self.einstellung.aktiv:
            return None, "einstellung"
        try:
            speicher, ziel, decke = SE.speicher_fuer_zahlen(self.einstellung, self._zustand_lesen)
        except SE.SpeicherFehlt as err:
            return None, str(err)
        prognose = self._eigen_prognose()
        if prognose is None:
            return None, "prognose"
        return {"jetzt": jetzt, "speicher": tuple(speicher), "ziel": ziel, "decke": decke, "prognose": prognose,
                "stand": self._eigen_stand}, None

    def _eigen_prognose(self) -> Optional[types.SimpleNamespace]:
        """Die Prognose fuer zahlen(): aus prognose_quelle (6b), je Objekt einmal kopiert (prognose_kopie); ohne sie keine (bis Stufe 2d,
        Schritt 6 galt mit der Quelle FOXcore dann FOXsuns Instanz)."""
        if self._prognose_quelle is None:
            return None
        try:
            inst = self._prognose_quelle()
        except Exception:  # noqa: BLE001 - ohne Prognose rechnet zahlen() nicht (eingang_fehlt: prognose)
            _LOGGER.debug("FOXhome: Haus- und Speicherzahlen: die Prognose-Quelle antwortet nicht", exc_info=True)
            inst = None
        if inst is None:
            return None
        lf = getattr(inst, "last_forecast", None)
        if self._eigen_lf_kopie is None or self._eigen_lf_ref is None or self._eigen_lf_ref() is not inst or lf is not self._eigen_lf_obj:
            p0 = time.perf_counter()
            self._eigen_lf_kopie = prognose_kopie(inst)
            self._eigen_lf_ref, self._eigen_lf_obj = _verweis(inst), lf
            self.kosten.buchen("prognose_kopie", time.perf_counter() - p0)
        return self._eigen_lf_kopie

    async def _eigene_zahlen(self, snap: Dict[str, Any]) -> None:
        try:
            erg = await self.hass.async_add_executor_job(eigene_zahlen, snap)
        except Exception as err:  # noqa: BLE001 - FOXhomes Takt darf HA nicht stoeren
            self.eigene["ausnahmen"] += 1
            self._fehler_buchen(err)
            return
        finally:
            self._eigen_rechnet = False
        if not self._aktiv:
            return
        self.stand_zahlen, self.zahlen_um = erg, snap["jetzt"].timestamp()
        self.eigene["zahlen"] += 1
        self.fehler = None
        self.bereit = True
