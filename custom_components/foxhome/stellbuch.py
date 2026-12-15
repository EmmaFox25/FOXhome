"""FOXhome, Baustein 3b uebernommen: das Stellbuch der Box (Teil 5 der Uebernahme von FOXcar, 04.12.2026).

Plan docs/uebernahme_foxcar_3_4_vorbereitung_2026-12-03.md, Abschnitt "Stellbuch und Belege" und Entscheidung 11: eine eigene Datei mit
2.000 Zeilen, wie FOXcores Stellbuch (custom_components/foxcore/wallbox_stellbuch.py, Vorbild): dieselbe Tabelle mit denselben Spalten,
SQLite in .storage (/config/.storage/foxhome_wallbox_stellbuch.db), synchron und nur ueber hass.async_add_executor_job, je Zeile ein
Beleg (Feld fuer Feld wie das Ereignis foxhome_wallbox_stellbefehl). Die Ueberzahl wird bei jedem Schreiben gekappt.

Die Ablage bezeugt, dass FOXhome einen Befehl abgesetzt (oder nicht abgesetzt) hat und was die Box dabei zeigte, nicht, dass die Box
gehorcht hat. Sie wirft nie: ein Protokoll darf den Stellweg nicht reissen. Es schreibt nur uebernahme.Ausfuehrer.beleg.
"""

from __future__ import annotations

import logging
import os
import sqlite3
import threading
from typing import Any, Dict, List

_LOGGER = logging.getLogger(__name__)

DATEI = "foxhome_wallbox_stellbuch.db"  # in /config/.storage
MAX_ZEILEN = 2000
SPALTEN = ("at_utc", "wunsch_laden", "wunsch_watt", "wunsch_phase", "weg", "ergebnis", "quelle", "grund", "box_status",
           "box_transaktion", "vorgang")
_TABELLE = """
CREATE TABLE IF NOT EXISTS wallbox_stellbefehle (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at_utc TEXT NOT NULL,
    wunsch_laden TEXT,
    wunsch_watt REAL,
    wunsch_phase TEXT,
    weg TEXT NOT NULL,
    ergebnis TEXT NOT NULL,
    quelle TEXT NOT NULL,
    grund TEXT,
    box_status TEXT,
    box_transaktion INTEGER,
    vorgang TEXT
)
"""
_SPERRE = threading.RLock()


class Stellbuch:
    """Duenne synchrone SQLite-Huelle (immer ueber async_add_executor_job)."""

    def __init__(self, pfad: str) -> None:
        self.pfad = pfad

    def _verbinden(self) -> sqlite3.Connection:
        os.makedirs(os.path.dirname(self.pfad) or ".", exist_ok=True)
        verbindung = sqlite3.connect(self.pfad)
        verbindung.execute(_TABELLE)
        return verbindung

    def schreiben(self, beleg: Dict[str, Any]) -> int:
        """Eine Zeile anfuegen und auf MAX_ZEILEN kappen; gibt die id zurueck (0: nicht geschrieben, die Warnung steht im Protokoll)."""
        with _SPERRE:
            try:
                verbindung = self._verbinden()
                try:
                    zeiger = verbindung.execute(
                        "INSERT INTO wallbox_stellbefehle (at_utc, wunsch_laden, wunsch_watt, wunsch_phase, weg, ergebnis, quelle, grund, "
                        "box_status, box_transaktion, vorgang) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (str(beleg.get("at_utc") or ""), None if beleg.get("wunsch_laden") is None else str(beleg.get("wunsch_laden")),
                         beleg.get("wunsch_watt"), beleg.get("wunsch_phase"), str(beleg.get("weg") or "?"),
                         str(beleg.get("ergebnis") or "?"), str(beleg.get("quelle") or "?"), beleg.get("grund"),
                         beleg.get("box_status"), beleg.get("box_transaktion"), beleg.get("vorgang")))
                    neu = int(zeiger.lastrowid or 0)
                    verbindung.execute("DELETE FROM wallbox_stellbefehle WHERE id <= (SELECT MAX(id) FROM wallbox_stellbefehle) - ?",
                                       (MAX_ZEILEN,))
                    verbindung.commit()
                    return neu
                finally:
                    verbindung.close()
            except (sqlite3.Error, OSError) as err:
                _LOGGER.warning("FOXhome Stellbuch nicht schreibbar: %s", err)
                return 0

    def letzte(self, grenze: int = 5) -> List[Dict[str, Any]]:
        """Die juengsten Zeilen, neueste zuerst (leer: keine Zeile oder nicht lesbar)."""
        with _SPERRE:
            try:
                verbindung = self._verbinden()
                try:
                    zeilen = verbindung.execute("SELECT %s FROM wallbox_stellbefehle ORDER BY id DESC LIMIT ?" % ", ".join(SPALTEN),
                                                (int(grenze),)).fetchall()
                finally:
                    verbindung.close()
            except (sqlite3.Error, OSError) as err:
                _LOGGER.warning("FOXhome Stellbuch nicht lesbar: %s", err)
                return []
        return [dict(zip(SPALTEN, z)) for z in zeilen]

    def zahl(self) -> int:
        with _SPERRE:
            try:
                verbindung = self._verbinden()
                try:
                    return int(verbindung.execute("SELECT COUNT(*) FROM wallbox_stellbefehle").fetchone()[0])
                finally:
                    verbindung.close()
            except (sqlite3.Error, OSError):
                return 0
