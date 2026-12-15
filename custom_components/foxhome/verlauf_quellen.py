"""FOXhome, Baustein 6a Stufe 1 (02.12.2026): was der Energieverlauf ausser den Zaehlern liest, ausserhalb des Kerns.

Zwei Dinge, die FOXcores history_collector.py (Commit 6fb9aec) an anderer Stelle holt und die nicht in den Kern gehoeren:

  - energie_lesen: .storage/energy lesen wie history_collector._read_energy_source_entities (die Datei oeffnen und json.load; fehlt sie
    oder ist sie kein JSON, liefert FOXcore leere Gruppen). Die Gruppen daraus macht kern/verlauf.gruppen_aus_energie.
  - preisspalten: die drei Preisspalten einer Viertelstunde. Der Kern kennt keinen Preis (Regel H03, "Preise messen, speichern,
    anzeigen ja"); er reicht sie als Beiwerte durch.

Die Preise (Plan Baustein 6, entschieden 02.12.2026):
  - dynamic_price_ct_kwh, FOXcore: der Boersenpreis aus FOXdynergie (aWATTar/SMARD plus Aufschlag). Faellt weg (Plan Frage 2 und 4,
    H03; FOXhome rechnet ohne dynamischen Tarif). Die Spalte BLEIBT und bleibt LEER: Dieselbe Tabellenform wie FOXcore,
    damit FOXcores Bestand bei der Uebernahme ohne Umbau hineinpasst und jede Zeile Spalte fuer Spalte mit FOXcores Zeile vergleichbar
    ist. Kein Leser in FOXhome braucht sie (pv_quellen.py liest sie nicht).
  - fixed_price_ct_kwh, FOXcore: FOXdynergies Festpreis (Einstellung), auf 3 Stellen gerundet.
    FOXhome: der Arbeitspreis-Sensor der Einstellung (eine Vorlage, seit 29.11.2026; mit ihm rechnen FOXhome und die
    PV-Rechnung), gerundet wie FOXcore.
  - fixed_base_price_eur_month, FOXcore: FOXdynergies Grundpreis (Einstellung), auf 2 Stellen
    gerundet (etwa 11,4376 -> 11,44). FOXhome: der Grundpreis-Helfer der Einstellung (derselbe Ort wie der
    Arbeitspreis-Helfer). Eine Vorlage wie beim Arbeitspreis gibt es fuer ihn nicht.
Welche Entitaeten das sind, legt der Aufrufer fest (H16); hier stehen nur die Rechnungen.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional, Tuple

from . import bestand
from .kern import einrichtung as E

# Die Rollen des Strompreises im Haupteintrag, Rolle -> Domaene (seit 4b, fuenftem Teil, 11.12.2026; hier und nicht im Modell des
# Kerns, der keinen Preis kennt, H03)
PREIS_ROLLEN: Dict[str, str] = {"arbeitspreis": "sensor", "grundpreis": "input_number"}


def preise(h: E.Haushalt) -> Tuple[Optional[str], Optional[str]]:
    """Stufe 4c, dritter Teil (11.12.2026): Arbeits- und Grundpreis im Haupteintrag des Haushalts h (fehlt einer: None)."""
    return h.haupt.get("arbeitspreis"), h.haupt.get("grundpreis")


# Die Entitaeten der Anlage (Voreinstellung fuer Tests und Werkzeuge; H16: der Aufrufer darf andere nennen; der Schatten liest preise
# seines Haushalts), seit 4b, fuenftem Teil aus dem Haupteintrag des Bestands
ARBEITSPREIS, GRUNDPREIS = preise(bestand.haushalt())
ENERGIE_DATEI = (".storage", "energy")


def _number(value: Any) -> Optional[float]:
    """foxdynergie._number (= history_collector._number), wortgleich."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        text = str(value).strip().replace(",", ".")
        if text.lower() in {"", "unknown", "unavailable", "none", "null"}:
            return None
        number = float(text)
    except (TypeError, ValueError):
        return None
    return number if number == number else None


def _round(value: Any, digits: int = 3) -> Optional[float]:
    """foxdynergie._round, wortgleich."""
    number = _number(value)
    return None if number is None else round(number, digits)


def energie_lesen(pfad: str) -> Any:
    """history_collector._read_energy_source_entities, der Teil mit der Datei: json.load, bei OSError/JSONDecodeError {}.

    {} ergibt in kern/verlauf.gruppen_aus_energie leere Gruppen, wie FOXcore sie dann liefert. Andere Fehler (etwa kein UTF-8) wirft
    die Funktion weiter, wie FOXcore.
    """
    try:
        with open(pfad, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}


def preisspalten(arbeitspreis: Any, grundpreis: Any) -> Dict[str, Optional[float]]:
    """Die Beiwerte einer Viertelstunde: Boersenpreis leer, Arbeits- und Grundpreis aus den Zustaenden, gerundet wie FOXcore.

    FOXcore: history_collector._collect_sync liest _number(summary["fixed_work_price_ct_kwh"]) und
    _number(summary["fixed_base_price_eur_month"]); FOXdynergie legt dort _round(Einstellung, 3) bzw. _round(Einstellung, 2) ab.
    """
    return {
        "dynamic_price_ct_kwh": None,
        "fixed_price_ct_kwh": _number(_round(arbeitspreis, 3)),
        "fixed_base_price_eur_month": _number(_round(grundpreis, 2)),
    }
