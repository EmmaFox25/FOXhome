"""Gemeinsames fuer Gegenprobe und Pruefungen von Baustein 6d (Zutritte): der Recorder mit HAs Schema, das Geraeteregister als
Attrappe nach HAs Antworten, FOXhomes Seite eines Aufrufs und die exakte Vergleichsform.

Ein Fall ist ein Recorder (Zeilen fuer events, event_data und event_types), ein Geraeteregister (was HAs DeviceRegistry.async_get je
Kennung lieferte) und Aufrufe mit Stunden, Grenze und Uhr, dazu Funktionsaufrufe von lies_scans und entdoppeln. Zu jedem steht
FOXcores Antwort als Pruefsumme. So laufen die Faelle auch ohne FOXcore und ohne HA (tests/test_zutritte.py, Teil B).

Eine Zeile des Recorders ist [ts, typ, daten]:
  ts     time_fired_ts (Zahl; ein Text steht als Text in der Spalte, wie ihn SQLite dann ablegt)
  typ    event_type (Text) oder None (event_type_id NULL)
  daten  None (data_id NULL), ein Text (shared_data; gleicher Text = gleiche Zeile in event_data, wie HAs Recorder),
         {"_bytes": hex} (shared_data als BLOB) oder {"_fehlt": n} (data_id zeigt auf keine Zeile)
Statt der Zeilen kann ein Recorder auch {"_art": "fehlt"} (keine Datei), {"_art": "ohne_tabellen"} oder {"_art": "kaputt"} sein.

Alle Namen, Kennungen und Zeiten sind erfunden ("Testperson A - HomeKey (Person)", "Leser Probe 1").
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import sys
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pfad  # noqa: E402

K = _pfad.kern_modul("zutritte")

ERZEUGER = 1  # Fassung der Faelle; aendert sie sich, gehoeren die Faelle neu geschrieben
HA_VERSION = "2026.10.4"
HA_SCHEMA = 53

# HAs Recorder-Schema fuer die drei Tabellen, die lies_scans liest - wortgleich, wie HA 2026.10.4 (Schema 53) sie mit
# db_schema.Base.metadata.create_all in SQLite anlegt (die Gegenprobe vergleicht es mit HA selbst).
SCHEMA_SQL = (
    "CREATE TABLE event_data (\n\tdata_id INTEGER NOT NULL, \n\thash BIGINT, \n\tshared_data TEXT, \n\tPRIMARY KEY (data_id)\n)",
    "CREATE INDEX ix_event_data_hash ON event_data (hash)",
    "CREATE TABLE event_types (\n\tevent_type_id INTEGER NOT NULL, \n\tevent_type VARCHAR(64), \n\tPRIMARY KEY (event_type_id)\n)",
    "CREATE UNIQUE INDEX ix_event_types_event_type ON event_types (event_type)",
    "CREATE TABLE events (\n\tevent_id INTEGER NOT NULL, \n\tevent_type CHAR(0), \n\tevent_data CHAR(0), \n\torigin CHAR(0), \n"
    "\torigin_idx SMALLINT, \n\ttime_fired CHAR(0), \n\ttime_fired_ts FLOAT, \n\tcontext_id CHAR(0), \n\tcontext_user_id CHAR(0), \n"
    "\tcontext_parent_id CHAR(0), \n\tdata_id INTEGER, \n\tcontext_id_bin BLOB, \n\tcontext_user_id_bin BLOB, \n"
    "\tcontext_parent_id_bin BLOB, \n\tevent_type_id INTEGER, \n\tPRIMARY KEY (event_id), \n"
    "\tFOREIGN KEY(data_id) REFERENCES event_data (data_id), \n\tFOREIGN KEY(event_type_id) REFERENCES event_types (event_type_id)\n)",
    "CREATE INDEX ix_events_context_id_bin ON events (context_id_bin)",
    "CREATE INDEX ix_events_data_id ON events (data_id)",
    "CREATE INDEX ix_events_event_type_id_time_fired_ts ON events (event_type_id, time_fired_ts)",
    "CREATE INDEX ix_events_time_fired_ts ON events (time_fired_ts)",
)
TABELLEN = ("event_data", "event_types", "events")


# ----------------------------------------------------------------------------------------------------------------------
# Der Recorder
# ----------------------------------------------------------------------------------------------------------------------
def fnv1a_32(daten: bytes) -> int:
    """HAs Pruefsumme fuer event_data.hash (EventData.hash_shared_data_bytes); die Gegenprobe vergleicht sie mit HA."""
    h = 0x811C9DC5
    for b in daten:
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def recorder_bauen(pfad: str, recorder: Any, schema_da: bool = False) -> None:
    """Legt den Recorder eines Falls an. schema_da: die Datei hat HAs Schema schon (die Gegenprobe legt es mit HA selbst an)."""
    if isinstance(recorder, dict):
        art = recorder["_art"]
        if art == "fehlt":
            return
        if art == "kaputt":
            with open(pfad, "wb") as datei:
                datei.write(bytes.fromhex(recorder["bytes"]))
            return
        if art == "ohne_tabellen":
            con = sqlite3.connect(pfad)
            con.execute("CREATE TABLE recorder_runs (run_id INTEGER NOT NULL, PRIMARY KEY (run_id))")
            con.commit()
            con.close()
            return
        raise ValueError(art)
    con = sqlite3.connect(pfad)
    try:
        if not schema_da:
            for befehl in SCHEMA_SQL:
                con.execute(befehl)
        typen: dict[str, int] = {}
        daten_ids: dict[Any, int] = {}
        for ts, typ, daten in recorder:
            typ_id = None
            if typ is not None:
                if typ not in typen:
                    typen[typ] = con.execute("INSERT INTO event_types (event_type) VALUES (?)", (typ,)).lastrowid
                typ_id = typen[typ]
            data_id = None
            if isinstance(daten, dict) and "_fehlt" in daten:
                data_id = 1000000 + int(daten["_fehlt"])
            elif daten is not None:
                wert = bytes.fromhex(daten["_bytes"]) if isinstance(daten, dict) else daten
                schluessel = ("b", wert) if isinstance(wert, bytes) else ("t", wert)
                if schluessel not in daten_ids:
                    roh = wert if isinstance(wert, bytes) else wert.encode("utf-8")
                    daten_ids[schluessel] = con.execute("INSERT INTO event_data (hash, shared_data) VALUES (?, ?)",
                                                        (fnv1a_32(roh), wert)).lastrowid
                data_id = daten_ids[schluessel]
            con.execute("INSERT INTO events (origin_idx, time_fired_ts, data_id, event_type_id) VALUES (0, ?, ?, ?)", (ts, data_id, typ_id))
        con.commit()
    finally:
        con.close()


# ----------------------------------------------------------------------------------------------------------------------
# Das Geraeteregister als Attrappe: was HAs DeviceRegistry.async_get je Kennung lieferte
# ----------------------------------------------------------------------------------------------------------------------
class Eintrag:
    __slots__ = ("name_by_user", "name")

    def __init__(self, name_by_user: Any, name: Any) -> None:
        self.name_by_user = name_by_user
        self.name = name


class Register:
    """async_get wie HAs DeviceRegistry: ein Woerterbuch je Kennung (eine Liste als Kennung wirft TypeError wie dort), sonst None.
    `antworten` ist [[kennung, name_by_user, name], ...] fuer gefundene und [kennung, None] fuer nicht gefundene Kennungen. Jede
    Abfrage steht in `abfragen` (FOXcore fragt ohne device_id nicht)."""

    def __init__(self, antworten: list) -> None:
        self._d: dict[str, Eintrag | None] = {}
        for zeile in antworten:
            self._d[zeile[0]] = None if len(zeile) == 2 else Eintrag(zeile[1], zeile[2])
        self.abfragen: list = []

    def async_get(self, device_id: Any) -> Eintrag | None:
        self.abfragen.append(device_id)
        return self._d.get(device_id)


# ----------------------------------------------------------------------------------------------------------------------
# FOXhomes Seite: der Dienst, wie er die drei Teile des Kerns zusammensetzt (kern/zutritte.py bei fenster_beginn), ohne Event-Loop
# ----------------------------------------------------------------------------------------------------------------------
def dienst(kern: Any, db_pfad: str, register: Any, stunden: Any, grenze: Any, jetzt_ts: float) -> dict:
    seit = kern.fenster_beginn(stunden, jetzt_ts)
    try:
        roh = kern.lies_scans(db_pfad, seit)
    except Exception as fehler:  # noqa: BLE001 - die Ausnahme geht als Wert in antwort (sqlite3.Error -> Fehlerantwort, sonst weiter)
        roh = fehler
    return kern.antwort(roh, register, grenze)


# ----------------------------------------------------------------------------------------------------------------------
# Vergleichsform
# ----------------------------------------------------------------------------------------------------------------------
def kanon(x: Any) -> Any:
    """Exakt: Zahlen per repr (int, float und bool getrennt), Reihenfolge der Schluessel und der Listen zaehlt mit."""
    if x is None or isinstance(x, (bool, str)):
        return x
    if isinstance(x, int):
        return {"i": x}
    if isinstance(x, float):
        return {"f": repr(x)}
    if isinstance(x, bytes):
        return {"b": x.hex()}
    if isinstance(x, dict):
        return {"d": [[kanon(k), kanon(v)] for k, v in x.items()]}
    if isinstance(x, list):
        return {"l": [kanon(v) for v in x]}
    if isinstance(x, tuple):
        return {"t": [kanon(v) for v in x]}
    return {"o": type(x).__name__, "r": repr(x)}


def summe(x: Any) -> str:
    return hashlib.sha256(json.dumps(kanon(x), separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()[:24]


def ergebnis(fn, *args) -> list:
    """["ok", Wert] oder ["ausnahme", Art, Text]."""
    try:
        return ["ok", fn(*args)]
    except Exception as e:  # noqa: BLE001
        return ["ausnahme", type(e).__name__, str(e)]


def kurz(erg: list) -> dict:
    """Kurzform zum Lesen: Art, Zahl der Eintraege, Fehler."""
    if erg[0] != "ok":
        return {"ausnahme": erg[1]}
    wert = erg[1]
    if isinstance(wert, dict):
        return {"events": len(wert.get("events") or []), "error": "error" in wert}
    if isinstance(wert, list):
        return {"liste": len(wert)}
    return {"wert": type(wert).__name__}


class Mitschrift(logging.Handler):
    """Schreibt die Log-Zeilen eines Moduls mit: Stufe, Format und Argumente als Text."""

    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.zeilen: list = []

    def emit(self, record: logging.LogRecord) -> None:
        self.zeilen.append([record.levelname, record.msg, [str(a) for a in (record.args or ())]])


def mitschreiben(logger: logging.Logger) -> Mitschrift:
    m = Mitschrift()
    logger.handlers = [m]
    logger.propagate = False
    logger.setLevel(logging.DEBUG)
    return m


def entdoppeln_mit_kopien(kern_entdoppeln, roh: list) -> list:
    """entdoppeln und dazu, ob ein Ergebnis-Eintrag dasselbe Objekt wie ein Eingang ist (FOXcore kopiert jeden)."""
    aus = kern_entdoppeln(roh)
    return [aus, [any(e is r for r in roh) for e in aus]]
