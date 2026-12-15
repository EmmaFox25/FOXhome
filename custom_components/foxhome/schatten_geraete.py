"""FOXhome, Baustein 5a: was vom Schatten der Geraete (FOXplugs) bleibt.

Bis Stufe 2d der Gliederung, Schritt 8 (10.12.2026; docs/gliederung_plan_2026-12-08.md) stand hier der Schatten der Geraete
(GeraeteSchatten, Baustein 5a Stufe 3 vom 02.12.2026, docs/baustein5a_geraete_schatten_2026-12-02.md): der Kern (kern/geraete.py,
FOXplugs Wort fuer Wort) rechnete live mit, was FOXcores FOXplugs tat, und verglich Lage, Aufrufe, Ereignisse und Ablage; ein
Log-Filter hielt zurueck, was der Kern loggte (es stand schon in FOXcores Log). Seit der Uebernahme (Baustein 5, 05.12.2026) rechnet
und schaltet FOXhome selbst (geraete_eigen.EigeneGeraete), der Schatten gab nur noch dorthin weiter; FOXcore ist seit S8 am 07.12.2026
aus, es gab nichts mehr zu vergleichen. Geblieben ist, was geraete_eigen von hier nimmt:
  - die Umwandlungen von FOXcores Schema fuer die sieben Dienste von FOXplugs (umwandeln; HAs call_service traegt die Daten davor);
  - FOXcores Namen fuer die einmalige Uebernahme beim ersten Oeffnen: Domaene, Datei der Ablage (nur lesend, _uri), ihre vier
    Tabellen und die intern gelesenen Entitaeten.
Seitdem loggt der Kern der Geraete ohne Filter, wie FOXplugs. Seit Schritt 8 auch ohne den Auszug aus FOXdures Zusammenfassung
(foxdure_auszug, fuer FOXcores FOXplugs ohne Baustein 6): die Geraete lesen FOXhomes eigene Zahlen (geraete_eigen._eingaben).
"""

from __future__ import annotations

from numbers import Number
from pathlib import Path
from typing import Any, Callable, Dict

from .kern import geraete as K

FOXCORE = "foxcore"
FOXCORE_DATEI = "foxcore_foxplugs_state.db"
# Bis Stufe 3f stand hier INTERN, FOXcores intern gelesene Entitaeten (entity_helpers.FOXCORE_INTERNAL_READS), die FOXdev fuer
# den Kern aus der Registry aufloeste; gelesen hat er zuletzt nur foxdure_status (seit Stufe 3b ohne grid_export).
TABELLEN = ("foxplugs_device_state", "foxplugs_program_state", "foxplugs_programme", "foxplugs_meta")


# ----------------------------------------------------------------------------------------------------------------------
# Was FOXcores Schema an den Daten umwandelt, bevor sein Dienst sie sieht (call_service traegt die Daten davor)
# ----------------------------------------------------------------------------------------------------------------------


def _text(wert: Any) -> str:
    """cv.string"""
    if wert is None or isinstance(wert, (list, dict)):
        raise ValueError("value should be a string")
    return str(wert)


def _ja_nein(wert: Any) -> bool:
    """cv.boolean"""
    if isinstance(wert, bool):
        return wert
    if isinstance(wert, str):
        w = wert.lower().strip()
        if w in ("1", "true", "yes", "on", "enable"):
            return True
        if w in ("0", "false", "no", "off", "disable"):
            return False
    elif isinstance(wert, Number):
        return wert != 0
    raise ValueError("invalid boolean value %s" % (wert,))


def _oder_nichts(*arten: Callable[[Any], Any]) -> Callable[[Any], Any]:
    """vol.Any(None, ...)"""
    def umwandeln(wert: Any) -> Any:
        if wert is None:
            return None
        for art in arten:
            try:
                return art(wert)
            except (TypeError, ValueError):
                continue
        raise ValueError("no valid value for %r" % (wert,))
    return umwandeln


# FOXcore __init__.py (6fb9aec), die Schemata der sieben Dienste; vol.Coerce(float/int) ist float/int. "befehl" und "aktion" sind
# vol.In ohne Umwandlung, "override" normalisiert geraete_dienste.daten_pruefen.
UMWANDLUNG: Dict[str, Dict[str, Callable[[Any], Any]]] = {
    K.SERVICE_SET_FOXPLUGS: {"foxplugs_active": _ja_nein, "foxplugs_devices": _text, "search_window_hours": float,
                             "foxplugs_dry_run": _ja_nein},
    K.SERVICE_SET_FOXPLUGS_DEVICE_OVERRIDE: {"device_key": _text, "manual_duration_slots_override": int, "enabled": _ja_nein,
                                            "allow_battery_supply": _ja_nein},
    K.SERVICE_RESET_FOXPLUGS_LEARNING: {"device_key": _text, "programm": _text},
    K.SERVICE_SET_FOXPLUGS_PROGRAM: {"device_key": _text, "programm": _text},
    K.SERVICE_FOXPLUGS_BEFEHL: {"device_key": _text, "fertig_um": _text, "programm": _text},
    K.SERVICE_SET_FOXPLUGS_SPERRE: {"device_key": _text, "aktiv": _ja_nein},
    K.SERVICE_FOXPLUGS_PROGRAMM: {"device_key": _text, "programm_id": _text, "name": _text, "stellung": _oder_nichts(_text),
                                  "dauer_min_von": _oder_nichts(float, _text), "dauer_min_bis": _oder_nichts(float, _text)},
    K.SERVICE_FOXDEV_VOREINSTELLUNGEN: {"device_key": _text, **{feld: _oder_nichts(float) for feld in K.VOREINSTELLUNG_FELDER},
                                        "zuruecksetzen": _ja_nein},  # Stufe 3e
}


def umwandeln(dienst: str, daten: Dict[str, Any]) -> Dict[str, Any]:
    regeln = UMWANDLUNG.get(dienst, {})
    return {k: (regeln[k](v) if k in regeln else v) for k, v in dict(daten).items()}


# ----------------------------------------------------------------------------------------------------------------------
# FOXcores Ablage nur lesend
# ----------------------------------------------------------------------------------------------------------------------
def _uri(pfad: str) -> str:
    return Path(pfad).resolve().as_uri() + "?mode=ro"
