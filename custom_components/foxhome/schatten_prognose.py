"""FOXhome, Baustein 6b: was vom Schatten der Prognose (FOXsun) bleibt.

Bis Stufe 2d der Gliederung, Schritt 8 (10.12.2026; docs/gliederung_plan_2026-12-08.md) stand hier der Schatten der Prognose
(PrognoseSchatten, Baustein 6b Stufe 3 vom 02.12.2026, docs/baustein6b_prognose_2026-12-02.md): Er fragte Open-Meteo nicht, las mit,
was FOXcore geholt hatte, rechnete jeden Takt FOXcores und jede Runde des Plans mit FOXhomes Kern (kern/prognose.py) nach und verglich
Daten, last_forecast, Halte-Speicher, die zehn Sensoren und FOXdures Lernfaktor exakt (Sensor sensor.foxhome_prognose_schatten, seit
Stufe 2c nicht mehr angelegt). Seit der Uebernahme von Baustein 6 (06.12.2026, Einstellung uebernahme_quellen) holt und rechnet
FOXhome die Prognose selbst (prognose_eigen.EigenePrognose), der Schatten gab nur noch dorthin weiter; FOXcore ist seit S8 am 07.12.2026
aus, es gab nichts mehr zu vergleichen. Seitdem ist die eigene Prognose selbst das Feld prognose des Lesesystems. Geblieben ist, was
prognose_eigen von hier nimmt:
  - OPTIONEN, die vier Schluessel der Einstellung, die der Kern liest (Flaechen und PR, Plan, beide Stichtage); mehr wird nicht kopiert;
  - _ort, wo in FOXhome eine Ausnahme entstand (Datei:Zeile), ohne ihren Text;
  - lernfaktor_rechnen, FOXdures Aufruf des Lernfaktors (kern/prognose_anzeige.solar_lernfaktor) auf FOXhomes Verlauf, nur lesend
    (_VerlaufLeser, mode=ro; bis Stufe 3f hiess er _FcLeser), mit dem Eintrag, wie der Kern ihn liest (_Eintrag), und mit den
    Warnungen des Kerns stumm (_stumm).
"""

from __future__ import annotations

import copy
import logging
import os
import sqlite3
import threading
import traceback
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from .kern import prognose as K
from .kern import prognose_anzeige as KA

# Was der Kern aus FOXcores Einstellung liest (_forecast_config, plan_forecast_config, prognose_stichtag) - mehr wird nicht kopiert
OPTIONEN = (K.CONF_SOLAR_FORECAST, K.CONF_SOLAR_FORECAST_PLAN, K.PROGNOSE_STICHTAG_OPTION, K.PLAN_STICHTAG_OPTION)

_PAKET =os.path.dirname(os.path.abspath(__file__))


def _ort(err: BaseException) -> str:
    """Wo in FOXhome eine Ausnahme entstand (Datei:Zeile, die innerste Stelle in der Integration), ohne ihren Text - der koennte
    eine Adresse mit dem Standort tragen (bis Stufe 2d, Schritt 8 auch FOXcores Daten)."""
    for rahmen in reversed(traceback.extract_tb(err.__traceback__)):
        if os.path.abspath(rahmen.filename).startswith(_PAKET + os.sep):
            return f"{os.path.basename(rahmen.filename)}:{rahmen.lineno}"
    return "?"


# Bis Stufe 2d, Schritt 8 (10.12.2026) waren die Warnungen des Kerns stumm, waehrend der Schatten rechnete: sie trugen FOXcores
# Fehlertext (er kann eine Adresse mit dem Standort enthalten), und FOXcore meldete dieselben Fehler selbst. Seitdem nur noch in
# lernfaktor_rechnen: FOXdures Regel loggt einen Fehler beim Lesen als Ausnahme, lernfaktor_eigen gibt seine Art als lesefehler zurueck.
# Stumm ist nur dieser Faden; andere Faeden und andere Aufrufer des Kerns bleiben unberuehrt.
_FADEN = threading.local()


class _StummImSchatten(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return not getattr(_FADEN, "stumm", False)


_STUMM = _StummImSchatten()
for _name in (K.__name__, KA.__name__):
    if not any(isinstance(f, _StummImSchatten) for f in logging.getLogger(_name).filters):
        logging.getLogger(_name).addFilter(_STUMM)


@contextmanager
def _stumm():
    vorher = getattr(_FADEN, "stumm", False)
    _FADEN.stumm = True
    try:
        yield
    finally:
        _FADEN.stumm = vorher


class _Eintrag:
    """Ein Eintrag, wie der Kern ihn liest: die vier Schluessel der Einstellung und modified_at (Ersatz des Stichtags); seit Stufe 2d,
    Schritt 8 nur noch aus FOXhomes Kopie (prognose_eigen), bis dahin auch aus FOXcores Eintrag."""

    def __init__(self, optionen: Sequence[Any], modified_at: Any = None) -> None:
        self.options = {k: v for k, v in zip(OPTIONEN, optionen) if v is not None}
        self.modified_at = modified_at


class _VerlaufLeser:
    """FOXhomes Verlauf (die Tabelle solar_forecast_daily in der Form, die FOXcore anlegte), nur lesend und kurz: query_forecast_days
    wie history_store.FoxcoreHistoryStore (dieselbe Abfrage), mit mode=ro. Fenster, Zeilen und das Ende der Lesung las bis Stufe 2d, Schritt 8
    (10.12.2026) der Schatten (hatte FOXdure danach neu gerechnet?); seitdem liest prognose_eigen nur fehler."""

    def __init__(self, pfad: str, uhr: Callable[[], float]) -> None:
        self.pfad, self.uhr = pfad, uhr
        self.gelesen: Optional[Tuple[str, str, List[Dict[str, Any]]]] = None
        self.fehler: Optional[str] = None
        self.ende: Optional[float] = None

    def query_forecast_days(self, start_date: str, end_date: str) -> List[Dict[str, Any]]:
        try:
            if not os.path.exists(self.pfad):
                raise FileNotFoundError("der Verlauf fehlt")
            con = sqlite3.connect(f"file:{self.pfad}?mode=ro", uri=True, timeout=1.0)
            try:
                con.row_factory = sqlite3.Row
                zeilen = con.execute(
                    "SELECT date, forecast_kwh, forecast_at_utc, actual_kwh, actual_at_utc FROM solar_forecast_daily "
                    "WHERE date >= ? AND date < ? ORDER BY date ASC", (start_date, end_date)).fetchall()
            finally:
                con.close()
        except Exception as err:
            self.fehler = type(err).__name__
            raise
        self.ende = self.uhr()
        aus = [{"date": r["date"], "forecast_kwh": r["forecast_kwh"], "forecast_at_utc": r["forecast_at_utc"],
                "actual_kwh": r["actual_kwh"], "actual_at_utc": r["actual_at_utc"]} for r in zeilen]
        self.gelesen = (start_date, end_date, copy.deepcopy(aus))
        return aus


def lernfaktor_rechnen(pfad: str, optionen: Sequence[Any], modified_at: Any, ts: float, uhr: Callable[[], float]) -> Dict[str, Any]:
    """FOXdures Aufruf des Lernfaktors (kern/prognose_anzeige.solar_lernfaktor) mit der Datei pfad, zur Zeit ts (UTC wie FOXdure). Seit
    Stufe 2d, Schritt 8 nur noch mit FOXhomes Verlauf (prognose_eigen.lernfaktor_eigen), bis dahin auch mit FOXcores Datei (Schatten)."""
    leser = _VerlaufLeser(pfad, uhr)
    with _stumm():
        ergebnis = KA.solar_lernfaktor(leser, _Eintrag(optionen, modified_at), datetime.fromtimestamp(ts, tz=timezone.utc))
    return {"ergebnis": ergebnis, "gelesen": leser.gelesen, "fehler": leser.fehler, "ende": leser.ende}
