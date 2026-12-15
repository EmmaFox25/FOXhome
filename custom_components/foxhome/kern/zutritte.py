# FOXhome, Baustein 6d Stufe 1 (03.12.2026): FOXcores Zutrittsprotokoll als Kern (ohne HA, ohne Uhr, ohne Warten).
#
# Eigene Quelle seit Stufe 2 der Gliederung (09.12.2026, docs/gliederung_plan_2026-12-08.md, 7). Entstanden Wort fuer Wort aus FOXcore
# custom_components/foxcore/access_log.py (Commit 6fb9aec) mit werkzeuge/zutritte_port.py. Abweichungen von damals sind im Text mit
# "FOXhome:" markiert. Das Werkzeug und die Gegenprobe gegen FOXcores Code (werkzeuge/zutritte_gegenprobe.py) sind in Rente, zuletzt im
# Commit 1267de7. Die Datei wird jetzt direkt gepflegt.
"""Zutrittsprotokoll: wer hat wann an welchem Leser seinen Ausweis aufgelegt.

Home Assistant feuert bei jedem NFC-Tap ein `tag_scanned`-Ereignis, und das
traegt bereits alles, was man braucht: die Chipkennung, den im Chip-Register
hinterlegten NAMEN und die Geraete-ID des Lesers. Der Recorder schreibt diese
Ereignisse mit - am 30.08.2026 lagen 210 davon in der Datenbank.

Die Karte kommt an diese Daten nicht selbst heran: die History-Websocket-
Schnittstelle liefert nur Zustaende, keine Ereignisse. Dieser Dienst ist die
Bruecke. Er liest den Recorder NUR LESEND (Hausregel), entdoppelt und
uebersetzt die Leser-ID in einen Geraetenamen.

Zwei Eigenheiten der Anlage stecken hier drin, beide gemessen:

1. Ein einziger Tap erzeugt ZWEI Ereignisse. Die HomeKey-Leser melden erst
   die 8-Byte-issuerId (die traegt das Personen-Label) und Sekundenbruchteile
   spaeter die 6-Byte-endpointId (die traegt es nicht). Ungefiltert stuende
   jede Zeile doppelt da - einmal als "Name - HomeKey (Person)", einmal
   als "Name - iPhone (Geraet)". Wir behalten den Eintrag, der eine
   Person benennt.

2. Ein Scan ist NICHT dasselbe wie eine geoeffnete Tuer. Die
   Zutritts-Automationen pruefen danach noch die Rechte und koennen ablehnen.
   Dieser Dienst meldet deshalb ausdruecklich "Ausweis aufgelegt" und nicht
   "Tuer geoeffnet" - was daraus wurde, steht in den Schlosszustaenden, die
   die Karte ohnehin schon liest.
"""

from __future__ import annotations

import json
import logging
import sqlite3
# FOXhome: kein time im Kern - die Uhr kommt von aussen (fenster_beginn am Dateiende, FOXcore: time.time()). Protocol beschreibt
# das Geraeteregister, das antwort bekommt (Dateiende).
from typing import Any, Protocol

_LOGGER = logging.getLogger(__name__)

# FOXhome: FOXcores Dienstname (SERVICE_GET_ACCESS_LOG = "get_access_log") faellt weg; einen Dienst stellt FOXhome erst mit
# der Uebernahme, mit FOXcores Schema (Plan Baustein 6, Ersatz je Quelle; V13).

# Beide Ereignisse eines Taps liegen in der Praxis unter 5 Millisekunden
# auseinander (gemessen: 0,3 ms). Zwei Sekunden sind grosszuegig und liegen
# immer noch weit unter dem, was ein Mensch als zweiten Tap schafft.
DOPPEL_FENSTER_S = 2.0

# Woran man erkennt, dass ein Eintrag die PERSON benennt und nicht das Geraet.
# Der Betreiber benennt seine Chips selbst; diese Kennzeichnung stammt aus
# seinen eigenen Namen (etwa "Name - HomeKey (Person)").
_PERSONEN_MARKE = "(person)"


def lies_scans(db_pfad: str, seit_ts: float) -> list[dict[str, Any]]:
    """Holt die rohen tag_scanned-Ereignisse. Laeuft im Executor.

    Nur-lesend geoeffnet - der Recorder gehoert Home Assistant, und ein
    zweiter Schreiber auf derselben SQLite-Datei waere ein Risiko ohne
    jeden Gewinn.
    """
    con = sqlite3.connect(f"file:{db_pfad}?mode=ro", uri=True)
    try:
        zeilen = con.execute(
            "SELECT e.time_fired_ts, ed.shared_data "
            "FROM events e "
            "JOIN event_types et ON et.event_type_id = e.event_type_id "
            "LEFT JOIN event_data ed ON ed.data_id = e.data_id "
            "WHERE et.event_type = 'tag_scanned' AND e.time_fired_ts > ? "
            "ORDER BY e.time_fired_ts",
            (float(seit_ts),),
        ).fetchall()
    finally:
        con.close()

    roh: list[dict[str, Any]] = []
    for ts, daten in zeilen:
        try:
            d = json.loads(daten or "{}")
        except (TypeError, ValueError):
            continue
        if not isinstance(d, dict):
            continue
        roh.append(
            {
                "ts": float(ts),
                "tag_id": d.get("tag_id") or "",
                "name": d.get("name") or "",
                "device_id": d.get("device_id") or "",
            }
        )
    return roh


def entdoppeln(roh: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Fasst die zwei Ereignisse eines Taps zu einem zusammen.

    Massgeblich ist das Paar (Leser, Sekunde): derselbe Leser, praktisch
    derselbe Augenblick. Von zwei Kandidaten gewinnt der, der eine Person
    benennt - der andere nennt nur das Geraet, mit dem sie aufgelegt hat.
    """
    ergebnis: list[dict[str, Any]] = []
    for eintrag in roh:
        letzter = ergebnis[-1] if ergebnis else None
        gleicher_tap = (
            letzter is not None
            and letzter["device_id"] == eintrag["device_id"]
            and abs(eintrag["ts"] - letzter["ts"]) <= DOPPEL_FENSTER_S
        )
        if not gleicher_tap:
            ergebnis.append(dict(eintrag))
            continue
        # Derselbe Tap: nur ersetzen, wenn der neue Eintrag die Person nennt
        # und der bisherige nicht.
        neu_ist_person = _PERSONEN_MARKE in eintrag["name"].lower()
        alt_ist_person = _PERSONEN_MARKE in letzter["name"].lower()
        if neu_ist_person and not alt_ist_person:
            ergebnis[-1] = dict(eintrag)
    return ergebnis


def antwort(roh: list[dict[str, Any]] | BaseException, geraete: "Geraeteregister", grenze: int) -> dict[str, Any]:  # FOXhome: statt async_get_access_log
    """Baut die Antwort des Dienstes.

    Die Datenbankabfrage laeuft im Executor (SQLite blockiert), die
    Aufloesung der Leser-Namen im Event-Loop - das Geraeteregister darf nur
    von dort gelesen werden.

    FOXhome: an der Stelle von async_get_access_log(hass, stunden, grenze), der Teil nach dem await. Was dort davor geschah,
    tut der Aufrufer: den Pfad nennen (hass.config.path(RECORDER_DATEI)), den Beginn des Fensters rechnen (fenster_beginn, die
    Uhr von aussen) und lies_scans im Executor fahren. `roh` ist, was lies_scans lieferte, oder die Ausnahme, mit der es
    abbrach; `geraete` ist das Geraeteregister (FOXcore: dr.async_get(hass)), gelesen im Event-Loop wie dort. Wie ein Dienst
    die drei Teile zusammensetzt, steht bei fenster_beginn.
    """
    # FOXhome: hier standen der Import des Geraeteregisters (from homeassistant.helpers import device_registry as dr), der Pfad
    # (db_pfad = hass.config.path("home-assistant_v2.db")), der Beginn des Fensters (seit = time.time() - max(0.1,
    # float(stunden)) * 3600.0) und das Lesen (roh = await hass.async_add_executor_job(lies_scans, db_pfad, seit)). Eine
    # Ausnahme des Lesens wirkt hier, wo FOXcore sie am await bekam: sqlite3.Error gibt die Fehlerantwort, jede andere geht weiter.
    try:
        if isinstance(roh, BaseException):
            raise roh
    except sqlite3.Error as fehler:
        # Kein leeres Ergebnis vortaeuschen: "nichts passiert" und "ich konnte
        # nicht nachsehen" sind zwei verschiedene Auskuenfte.
        _LOGGER.warning("Zutrittsprotokoll nicht lesbar: %s", fehler)
        return {"events": [], "error": str(fehler)}

    # FOXhome: geraete = dr.async_get(hass) - das Register kommt herein (Parameter geraete).
    ereignisse: list[dict[str, Any]] = []
    for eintrag in entdoppeln(roh):
        geraet = geraete.async_get(eintrag["device_id"]) if eintrag["device_id"] else None
        leser = ""
        if geraet is not None:
            leser = geraet.name_by_user or geraet.name or ""
        ereignisse.append(
            {
                "ts": eintrag["ts"],
                "name": eintrag["name"],
                "reader": leser,
                "tag_id": eintrag["tag_id"],
            }
        )

    # Neueste zuerst, dann abschneiden - sonst haette man die aeltesten.
    ereignisse.sort(key=lambda x: x["ts"], reverse=True)
    if grenze > 0:
        ereignisse = ereignisse[:grenze]
    return {"events": ereignisse}


# ======================================================================
# FOXhome (Baustein 6d): DER AUFRUF
#
# In FOXcore nannte async_get_access_log den Pfad selbst (hass.config.path), las die Uhr (time.time()) und wartete im
# Event-Loop auf das Lesen im Executor (await hass.async_add_executor_job). Ein Kern wartet nicht und liest keine Uhr: das Lesen
# faehrt der Aufrufer, Uhr und Register kommen herein. Rechnung und Reihenfolge darueber sind FOXcores.
# ======================================================================
RECORDER_DATEI = "home-assistant_v2.db"  # FOXhome: FOXcores Datei im Konfigurationsordner (hass.config.path("home-assistant_v2.db"))


def fenster_beginn(stunden: float, jetzt_ts: float) -> float:
    """FOXhome: der Beginn des Fensters - FOXcores Zeile `seit = time.time() - max(0.1, float(stunden)) * 3600.0`, mit der Uhr
    von aussen (jetzt_ts: Sekunden seit 1970 wie time.time()). lies_scans liest danach, was spaeter liegt (`>`), ohne Ende.

    So setzt ein Dienst die drei Teile zusammen, in FOXcores Reihenfolge (async_get_access_log; die Grenzen des Dienstes,
    hours 0,1 bis 720 und limit 1 bis 200, prueft sein Schema in FOXcores __init__.py):

        seit = zutritte.fenster_beginn(stunden, time.time())
        try:
            roh = await hass.async_add_executor_job(zutritte.lies_scans, hass.config.path(zutritte.RECORDER_DATEI), seit)
        except Exception as fehler:  # die Ausnahme geht als Wert in antwort: sqlite3.Error -> Fehlerantwort, sonst weiter
            roh = fehler
        return zutritte.antwort(roh, dr.async_get(hass), grenze)
    """
    return jetzt_ts - max(0.1, float(stunden)) * 3600.0


class Geraeteregister(Protocol):
    """FOXhome: was antwort am Geraeteregister benutzt (FOXcore: dr.async_get(hass)). HAs DeviceRegistry erfuellt es."""

    def async_get(self, device_id: Any) -> Any: ...  # der Eintrag mit name_by_user und name, oder None
