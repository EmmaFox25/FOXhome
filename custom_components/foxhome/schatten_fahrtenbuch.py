"""FOXhome: das Fahrtenbuch (Baustein 4a) in HA: die Quellen, Merkzettel, Automationen, Ereignisse und die Spur, die
fahrtenbuch_eigen.py liest oder ersetzt.

Bis Stufe 2d der Gliederung, Schritt 8 (10.12.2026) stand hier der Schatten des Fahrtenbuchs (Baustein 4a Stufe 3, 01.12.2026, "Ja,
Schatten bauen"): Der Kern (`kern/fahrtenbuch.py`) rechnete live mit, was 11 Automationen des Fahrtenbuchs und ihre drei Skripte in
HA taten, beantwortete Spur und OpenStreetMap ohne eigene Wirkung (die Spur aus seinem Spurbuch) und verglich jeden Dienstaufruf und
jedes Ereignis mit HA (Sensor `sensor.foxhome_fahrtenbuch_schatten`, seit Stufe 2c nicht mehr angelegt). Seit Teil 2 der Uebernahme
von FOXcar (03.12.2026) fuehrt FOXhome das Fahrtenbuch selbst (fahrtenbuch_eigen.py), die 6 laufenden Automationen sind aus;
uebernommen gab der Schatten nur noch an das eigene Fahrtenbuch weiter, verglichen hat er nur ohne FOXcar. Seit Schritt 8 entsteht das
eigene Fahrtenbuch direkt (bis Teil 8d-C nur mit FOXcar, seitdem immer). Hier bleiben die Rollen der Quellen, was die Skripte im Recorder
lesen (die Spur), die Automationen und Ereignisse von HA, der Kalender, die Namen fuer den Kern und die Umrechnung eines Zustands von HA.
Bis Stufe 5c2b (12.12.2026) auch die Merkzettel und Parkplatz-Helfer in HA (MERK, ZAHLEN); seitdem stehen sie nur in FOXhomes Speicher.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Optional, Tuple

from .anlage_werte import wert
from . import bestand
from .kern import einrichtung as E
from .kern import fahrtenbuch as F

# Stufe 4c, dritter Teil (11.12.2026): was das Fahrtenbuch (fahrtenbuch_eigen.py) im Haushalt liest. Es nimmt es aus dem Haushalt
# der Einrichtung (bestand.von: der seines Ausfuehrers); die Namen weiter unten (QUELLEN, SPUR_TEILEN, SPUR_STANDZEIT, SPUR_IDS,
# SPUR_ATTRIBUTE, KALENDER, NAMEN, SPUR_DAUER) sind der Bestand der Anlage, fuer Tests und Werkzeuge. In Funktionen liest sie keiner
# (tests/test_einrichtung.py E07). Bis Stufe 5c2b (12.12.2026) standen hier auch MERK und ZAHLEN (Helfer in HA -> Rolle im Kern).
@dataclass(frozen=True)
class Stellen:
    quellen: Dict[str, Optional[str]]  # None: nur im Prozess (Quellenweiche oder FOXhomes Speicher), ohne Entitaet in HA
    spur_teilen: Dict[str, str]
    spur_standzeit: Dict[str, Optional[str]]  # None: nur aus spur_abschnitte (fahrtenbuch_eigen.py), ohne alte Entitaet
    spur_ids: Tuple[str, ...]
    spur_attribute: Dict[str, Tuple[str, ...]]
    kalender: Optional[str]  # seit Stufe 6f None ohne Kalender in der Einrichtung (dann keine Fahrten im Kalender)
    namen: F.Namen
    spur_dauer: Dict[str, float]


def stellen(h: E.Haushalt) -> Stellen:
    """Die Stellen des Fahrtenbuchs im Haushalt h (Auto und Wallbox)."""
    auto, box = E.daten(h, E.AUTO), E.daten(h, E.WALLBOX)
    # Rolle im Kern -> Entitaet (der Kern kennt keine Entitaet, Regel H16)
    quellen = {
        "tracker": auto["tracker"],
        "bewegung": auto["bewegung"],
        "tempo": auto["tempo"],
        "zuendung": auto["zuendung"],
        "iphone": auto["iphone"],
        "adresse": auto["adresse"],
        "app": auto["app"],
        "schaetzung": auto["ladestand"],
        # Stufe 5c2b: Anker, Anker-Zeit und Versatz der Anzeige (Baustein 1) und der Akku (Einstellung, 5c) nur im Prozess
        # (Quellenweiche), der Versatz des Trackers in FOXhomes Speicher (seit 5c2a); bis dahin stand hier ihr Helfer in HA
        "anker_zeit": None,
        "anker": None,
        "anzeige_versatz": None,
        "akku": None,
        "km_versatz": None,
        "zaehler": box[E.BOX_ZAEHLER],
        "eu_km": auto["eu_km"],
    }
    # Was die Skripte im Recorder lesen (Rolle der Spur -> Entitaet)
    spur_teilen = {"tracker": quellen["tracker"], "schaetzung": quellen["schaetzung"]}
    spur_standzeit = {"zuendung": quellen["zuendung"], "bewegung": quellen["bewegung"], "box": box[E.BOX_LEISTUNG],
                      "ladeart": auto["ladeart"], "schaetzung": quellen["schaetzung"], "anker_zeit": quellen["anker_zeit"]}
    return Stellen(
        quellen=quellen, spur_teilen=spur_teilen, spur_standzeit=spur_standzeit,
        spur_ids=tuple(sorted({eid for eid in (*spur_teilen.values(), *spur_standzeit.values()) if eid})),
        # Was die Skripte von einer Zeile lesen: Teilen vom Tracker km-Zaehler, Position und Bordspannung, Standzeit vom Anker die Zeit
        # (seit Stufe 5c2b nur noch als Attribut der FOXcar-Entitaet, spur_abschnitte; bis dahin auch das Attribut timestamp der alten
        # input_datetime); sonst nur den Zustand. Mehr haelt die Spur nicht (fahrtenbuch_eigen.py; der Tracker meldet viele Attribute, die
        # Box beim Laden alle paar Sekunden).
        # (seit Stufe 6f ohne Tracker keine)
        spur_attribute={quellen["tracker"]: ("odometer", "latitude", "longitude", "io800")} if quellen["tracker"] else {},
        kalender=auto[E.AUTO_KALENDER],
        # seit Stufe 6f ohne Kennung im Teil die des Kerns
        namen=F.Namen(meldung_titel="Fahrtenbuch", meldung_id=auto[E.AUTO_MELDUNG] or E.AUTO_MELDUNG_VORGABE),
        # Den Tracker liest nur Teilen, ab dem Beginn der Fahrt (Fahrten ueber 12 h verfallen, nachts wird abgeschlossen)
        spur_dauer={quellen["tracker"]: 3 * 86400} if quellen["tracker"] else {},
    )


BESTAND = bestand.aus_bestand(stellen)  # der Bestand der Anlage, fuer Tests und Werkzeuge (ohne anlage.py OHNE_BESTAND)
QUELLEN: Dict[str, Optional[str]] = BESTAND.quellen
SPUR_TEILEN, SPUR_STANDZEIT, SPUR_IDS = BESTAND.spur_teilen, BESTAND.spur_standzeit, BESTAND.spur_ids
SPUR_ATTRIBUTE: Dict[str, Tuple[str, ...]] = BESTAND.spur_attribute
AUTOMATIONEN: Dict[str, str] = wert("FAHRTENBUCH_AUTOMATIONEN", {})
EREIGNISSE: Dict[str, str] = wert("FAHRTENBUCH_EREIGNISSE", {
    "foxcar_carplay_verbunden": F.VERBUNDEN, "foxcar_carplay_getrennt": F.GETRENNT,
    "foxcar_fahrtenbuch_ende_nachtragen": F.ENDE_NACHTRAGEN, "foxcar_fahrtenbuch_km_nachtragen": F.KM_NACHTRAGEN,
    "foxcar_fahrtenbuch_start_ladestand_nachtragen": F.START_LADESTAND, "foxcar_fahrtenbuch_eintrag": F.EINTRAG_EREIGNIS,
})
KALENDER, NAMEN = BESTAND.kalender, BESTAND.namen
SPUR_LATENZ_S = 0.05  # so spaet kommt die Spur (wie in der Gegenprobe): bis dahin wartet der Lauf wie in HA auf sein Skript
SPUR_S = 10.5 * 86400  # so weit zurueck haelt die Spur Zeilen (standzeit.py liest hoechstens 10 Tage)
SPUR_DAUER: Dict[str, float] = BESTAND.spur_dauer
NICHT_DA = ("unavailable", "unknown")


def _ts(zeit) -> float:
    return zeit.timestamp() if isinstance(zeit, datetime) else float(zeit)


def stand_aus(zustand) -> Optional[F.Stand]:
    """Ein Zustand von HA als Stand des Kerns: Text, Attribute, last_changed, last_updated, last_reported (Sekunden)."""
    if zustand is None:
        return None
    lc = _ts(zustand.last_changed)
    lu = _ts(getattr(zustand, "last_updated", None) or zustand.last_changed)
    lr = _ts(getattr(zustand, "last_reported", None) or getattr(zustand, "last_updated", None) or zustand.last_changed)
    return F.Stand(str(zustand.state), _klar(dict(zustand.attributes)), lc, max(lu, lc), max(lr, lu, lc))


def _klar(wert: Any) -> Any:
    """Was HA mitgibt (auch Ergebnisse der Vorlagen, Zeiten), als schlichte Werte. Ein Merkzettel-Text, den HA als Woerterbuch liest,
    bleibt sein Text (render_result)."""
    text = getattr(wert, "render_result", None)
    if isinstance(text, str):
        return text
    try:
        return json.loads(json.dumps(wert, default=str))
    except (TypeError, ValueError):
        return str(wert)
