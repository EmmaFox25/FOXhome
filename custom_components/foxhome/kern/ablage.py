"""Die Ablage: Viertelstunden und Ereignisse in einer eigenen SQLite-Datei (im Betrieb `/config/.storage/foxhome.db`, bis Stufe 4e der
Gliederung `/config/foxhome.db`; `umziehen` bringt sie beim ersten Laden dorthin).

Bewusst klein (Regel H18, 30.09.2026: in die Datenbank nur, was gebraucht wird):
rund 60 Groessen (25.10.2026: 61, davon 32 Geraetefelder) mal 96 Viertelstunden am
Tag und eine Handvoll Ereignisse, ein
Schreibvorgang je Viertelstunde. Der Recorder von Home Assistant wird nicht beruehrt.

Jeder Aufruf oeffnet und schliesst die Verbindung selbst. Home Assistant ruft die Ablage aus wechselnden Threads seines
Executors auf; eine gemeinsame Verbindung muesste dafuer gesperrt werden.

Stufe 4e (11.12.2026): FOXhomes ganze Ablage liegt in HAs .storage. Die Datei zieht vor dem ersten Oeffnen um, samt dem, was SQLite
neben sie legt (BEGLEITER: das Journal einer unterbrochenen Schreibung gehoert zur Datei, sonst kann SQLite sie nicht zuruecksetzen).
Liegt am neuen Ort schon eine Datei, gilt sie; die alte bleibt dann unberuehrt liegen (etwa nach einem Rueckweg mit der Fassung davor,
die am alten Ort neu anfaengt).
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import suppress
from typing import Iterable, Tuple

from .erfassung import Ereignis, Zeile

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS viertelstunden (
        anfang_ts INTEGER NOT NULL, name TEXT NOT NULL, n INTEGER NOT NULL,
        mittel REAL, kleinster REAL, groesster REAL, letzter REAL, text TEXT,
        PRIMARY KEY (anfang_ts, name))""",
    """CREATE TABLE IF NOT EXISTS ereignisse (
        ts REAL NOT NULL, name TEXT NOT NULL, alt TEXT, neu TEXT, art TEXT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS ereignisse_name_ts ON ereignisse (name, ts)",
    """CREATE TABLE IF NOT EXISTS stand (schluessel TEXT PRIMARY KEY, wert TEXT)""",
)
SCHEMA_STAND = "1"
BEGLEITER = ("-journal", "-wal", "-shm")  # was SQLite neben die Datei legt (Journal einer offenen Schreibung, WAL); zieht mit um


def umziehen(alt: str, neu: str) -> str:
    """Bringt die Ablage von `alt` nach `neu` (umbenennen, im selben Dateisystem auf einen Schlag), bevor jemand sie oeffnet. Gibt
    zurueck, was vorlag: "frisch" (keine Datei, die Ablage beginnt am neuen Ort), "da" (schon am neuen Ort), "beide" (die neue gilt,
    die alte bleibt unberuehrt) oder "umgezogen". Erst die Begleiter, zuletzt die Datei selbst: Bricht es dazwischen ab, liegen die
    schon verschobenen Begleiter wieder neben der alten Datei, und der Fehler geht an den Aufrufer (die Ablage bleibt diesmal am alten
    Ort, der naechste Start versucht es wieder)."""
    if os.path.lexists(neu):
        return "beide" if os.path.lexists(alt) else "da"
    if not os.path.lexists(alt):
        return "frisch"
    os.makedirs(os.path.dirname(neu) or ".", exist_ok=True)
    verschoben = []
    try:
        for endung in BEGLEITER:
            if os.path.lexists(alt + endung):
                os.replace(alt + endung, neu + endung)
                verschoben.append(endung)
        os.replace(alt, neu)
    except OSError:
        for endung in verschoben:
            with suppress(OSError):
                os.replace(neu + endung, alt + endung)
        raise
    return "umgezogen"


class Ablage:
    def __init__(self, pfad: str) -> None:
        self.pfad = pfad

    def _verbinden(self) -> sqlite3.Connection:
        return sqlite3.connect(self.pfad, timeout=10)

    def anlegen(self) -> None:
        os.makedirs(os.path.dirname(self.pfad) or ".", exist_ok=True)  # .storage legt HA an; ein frischer Ordner hat es noch nicht
        con = self._verbinden()
        try:
            with con:
                for befehl in SCHEMA:
                    con.execute(befehl)
                con.execute("INSERT OR IGNORE INTO stand (schluessel, wert) VALUES ('schema', ?)", (SCHEMA_STAND,))
        finally:
            con.close()

    def schreibe(self, zeilen: Iterable[Zeile], ereignisse: Iterable[Ereignis]) -> None:
        con = self._verbinden()
        try:
            with con:
                con.executemany(
                    "INSERT OR REPLACE INTO viertelstunden (anfang_ts, name, n, mittel, kleinster, groesster, letzter, text) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    [(z.anfang_ts, z.name, z.n, z.mittel, z.kleinster, z.groesster, z.letzter, z.text) for z in zeilen],
                )
                con.executemany(
                    "INSERT INTO ereignisse (ts, name, alt, neu, art) VALUES (?, ?, ?, ?, ?)",
                    [(e.ts, e.name, e.alt, e.neu, e.art) for e in ereignisse],
                )
        finally:
            con.close()

    def zaehle(self) -> Tuple[int, int]:
        con = self._verbinden()
        try:
            n_v = con.execute("SELECT COUNT(DISTINCT anfang_ts) FROM viertelstunden").fetchone()[0]
            n_e = con.execute("SELECT COUNT(*) FROM ereignisse").fetchone()[0]
            return int(n_v), int(n_e)
        finally:
            con.close()
