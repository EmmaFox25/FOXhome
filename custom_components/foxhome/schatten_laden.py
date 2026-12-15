"""FOXhome: Laden steuern (Baustein 3a) in HA: die Quellen, Helfer, Vorlagen und Automationen, die laden_eigen.py liest oder ersetzt.

Bis Stufe 2d der Gliederung, Schritt 8 (10.12.2026) stand hier der Schatten von Laden steuern (Baustein 3a Stufe 3, 30.11.2026):
Der Kern (`kern/laden.py`) rechnete live mit, was 3 Automationen und 7 Vorlagen in HA taten, und verglich
jeden Dienstaufruf und jeden Wert der Vorlagen mit HA (Sensor `sensor.foxhome_laden_schatten`, seit Stufe 2c nicht mehr angelegt).
Seit Teil 3 der Uebernahme von FOXcar (04.12.2026) steuert FOXhome das Laden selbst (laden_eigen.py), die 3 Automationen sind aus;
uebernommen gab der Schatten nur noch an das eigene Laden weiter, verglichen hat er nur ohne FOXcar. Seit Schritt 8 entsteht das
eigene Laden direkt (bis Teil 8d-C nur mit FOXcar, seitdem immer). Hier bleiben die Rollen der Quellen, die Vorlagen und Automationen
von HA, die Teile, das Handy, die Knoepfe im Push und die Namen fuer den Kern. Bis Stufe 5c2b (12.12.2026) auch die Helfer (Lademodus
und die 3 Merker); seitdem fuehrt FOXhome den Lademodus als eigene Einstellung (5c1) und die Merker nur im eigenen Speicher.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from typing import Dict, Optional, Tuple

from .anlage_werte import wert
from . import bestand
from .kern import einrichtung as E
from .kern import laden as L

_FOXCORE = wert("FOXCORE", {})  # FOXcores Box und Ladeziel (anlage.py; ohne sie keine)
LADEPLAN_TAG = wert("LADEPLAN_TAG", "foxcar_ladeplan")  # die Kennung der Frage beim Anstecken

# Stufe 4c, dritter Teil (11.12.2026): was das Laden (laden_eigen.py) im Haushalt liest. Das Laden nimmt es aus dem Haushalt der
# Einrichtung (bestand.von: der seines Ausfuehrers); die Namen weiter unten (QUELLEN, VORLAGEN, HANDY, NAMEN) sind der Bestand der
# Anlage, fuer Tests und Werkzeuge. In Funktionen liest sie keiner (tests/test_einrichtung.py E07). Bis Stufe 5c2b (12.12.2026) standen
# hier auch die Helfer (HELFER, Feld im Kern -> Helfer in HA).
@dataclass(frozen=True)
class Stellen:
    quellen: Dict[str, Optional[str]]  # None: nur im Prozess (Quellenweiche), ohne Entitaet in HA
    vorlagen: Dict[str, str]
    handy: Tuple[str, Optional[str]]
    namen: L.Namen


def stellen(h: E.Haushalt) -> Stellen:
    """Die Stellen des Ladens im Haushalt h (Auto, Wallbox und das Handy und der Link des Haupteintrags)."""
    auto, box = E.daten(h, E.AUTO), E.daten(h, E.WALLBOX)
    namen = L.Namen(auto=auto[E.AUTO_NAME], aktion=AKTION.rstrip("_"), tag=LADEPLAN_TAG)
    url = E.ansicht(h, "foxcar")
    return Stellen(
        # Rolle im Kern -> Entitaet (der Kern kennt keine Entitaet, Regel H16)
        quellen={
            "status": _FOXCORE.get("box_status"),
            "schalter": _FOXCORE.get("box_laden"),
            "leistung": _FOXCORE.get("box_leistung"),
            "transaktion": box[E.BOX_TRANSAKTION],
            "soc": auto["ladestand"],
            "auto_ziel": auto["auto_ziel"],
            "rueckfall_ziel": _FOXCORE.get("ziel_soc"),
            # Stufe 5c2b: Punkte je kWh (Baustein 1), der Merkzettel seit der letzten Ladung (2) und die Einstellungen (5c: Akku,
            # Vorlauf, die zwei Abfahrten, der Knopf Nachladen) nur im Prozess (Quellenweiche); bis dahin stand hier ihr Helfer in HA
            "punkte": None,
            "akku_netto": None,
            "seit_ladung": None,
            "vorlauf": None,
            "vk1_an": None,
            "vk1_zeit": None,
            "vk1_tage": None,
            "vk2_an": None,
            "vk2_zeit": None,
            "vk2_tage": None,
            "knopf": None,
        },
        vorlagen={
            "ladeziel": auto["ladeziel"],
            "lp_start": auto["lp_start"],
            "vk_abfahrt": auto["vk_abfahrt"],
            "vk_fenster": auto["vorklima_fenster"],
            "vk_status": auto["vk_status"],
            "nachladen_ziel": auto["nachladen_ziel"],
            "nachladen_kwh": auto["nachladen_kwh"],
        },
        handy=("notify", E.handy(h)),
        namen=namen if url is None else replace(namen, url=url),
    )


AUTOMATIONEN: Dict[str, str] = wert("LADEN_AUTOMATIONEN", {})
TEILE = ("ladeplan", "vorklima", "nachladen")
AKTION = wert("LADEN_AKTION", "FOXCAR_LADEN_")  # die Knoepfe im Push: AKTION + SOFORT, ABFAHRT, NICHT
BESTAND = bestand.aus_bestand(stellen)  # der Bestand der Anlage, fuer Tests und Werkzeuge (ohne anlage.py OHNE_BESTAND)
QUELLEN, VORLAGEN = BESTAND.quellen, BESTAND.vorlagen
HANDY, NAMEN = BESTAND.handy, BESTAND.namen
NICHT_DA = ("unavailable", "unknown")


def _ts(zeit) -> float:
    return zeit.timestamp() if isinstance(zeit, datetime) else float(zeit)


def _mensch(zustand) -> bool:
    """Hat ein Mensch den Zustand ausgeloest (context.user_id)?"""
    return getattr(getattr(zustand, "context", None), "user_id", None) is not None
