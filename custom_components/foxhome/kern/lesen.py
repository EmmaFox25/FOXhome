"""Die Lese-Schicht: aus HA-Zustaenden werden Messwerte in festen Einheiten. Nur lesen, nichts rechnen, nichts stellen.

Seit 25.10.2026 (Regelwerk V14): erst rein lesen, der Rest kommt danach. Diese Datei
liest; was eine Groesse bedeutet und woraus sie kommt, steht im Katalog (`custom_components/foxhome/katalog.py`).

Regeln, die hier gelten:
- "unknown", "unavailable", leer und nicht lesbare Zahlen werden zu None, nie zu 0. Eine Null hiesse "die Wallbox laedt
  nicht" oder "das Haus braucht nichts". Fehlendes Wissen ist kein Wert.
- Einheiten werden umgerechnet (kW -> W, Wh -> kWh). Eine unbekannte Einheit ergibt None statt einer geratenen Zahl.
  Liefert eine Quelle gar keine Einheit (die Phasenwerte des Netzzaehlers), nimmt der Katalog sie ausdruecklich an.
- Seit 0.22.1: Zaehlt eine Quelle andersherum (ein Netzzaehler, der den Bezug negativ zaehlt), dreht die Groesse das Vorzeichen um
  (umgedreht, nach der Umrechnung; eine Null bleibt 0.0). Ob, sagt die Einrichtung, nicht der Code.
- Geraetelisten (z. B. `devices` am FOXplugs-Status) werden in einzelne Groessen je Geraet zerlegt, mit dem Geraeteschluessel
  im Namen. Welche Geraete es gibt, sagt die Quelle, nicht der Code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Optional, Tuple, Union

ZAHL = "zahl"
TEXT = "text"
GERAETE = "geraete"

FEHLT = frozenset({"", "unknown", "unavailable", "none", "None"})

UMRECHNUNG: Dict[str, Dict[str, float]] = {
    "W": {"W": 1.0, "kW": 1000.0},
    "kWh": {"kWh": 1.0, "Wh": 0.001},
    "%": {"%": 1.0},
    "A": {"A": 1.0},
    "V": {"V": 1.0},
    "°C": {"°C": 1.0},
}

Wert = Union[float, str, None]


@dataclass(frozen=True)
class Groesse:
    name: str  # Name im Lesesystem, z. B. "netz_w"
    entity_id: str
    art: str  # ZAHL, TEXT oder GERAETE
    teil: str  # "FOXsun", "FOXcar" oder "FOXdev"
    text: str  # was die Groesse ist, auf Deutsch
    einheit: str = ""  # Zieleinheit fuer Zahlen
    einheit_ohne_angabe: str = ""  # gilt, wenn die Quelle keine Einheit nennt (nur ausdruecklich)
    attribut: str = ""  # bei GERAETE: das Attribut mit der Liste
    schluessel: str = ""  # bei GERAETE: das Feld, das ein Geraet benennt
    felder: Tuple[Tuple[str, str, str], ...] = field(default_factory=tuple)  # bei GERAETE: (kurzname, pfad, ZAHL|TEXT)
    vorgaenger: str = ""  # die Entitaet davor (seit der Uebernahme von Baustein 6): Statistik und Verlauf vor dem Wechsel
    umgedreht: bool = False  # seit 0.22.1: das Vorzeichen umdrehen (bei ZAHL), wenn die Quelle andersherum zaehlt


def roh_zahl(zustand: Any) -> Optional[float]:
    if zustand is None or isinstance(zustand, bool) or str(zustand).strip() in FEHLT:
        return None
    try:
        wert = float(zustand)
    except (TypeError, ValueError):
        return None
    if wert != wert or wert in (float("inf"), float("-inf")):
        return None
    return wert


def zahl(zustand: Optional[str], attribute: Mapping[str, Any], groesse: Groesse) -> Optional[float]:
    wert = roh_zahl(zustand)
    if wert is None:
        return None
    if not groesse.einheit:
        return _vorzeichen(wert, groesse)
    einheit = attribute.get("unit_of_measurement") if attribute else None
    if not einheit:
        einheit = groesse.einheit_ohne_angabe or None
    faktor = UMRECHNUNG.get(groesse.einheit, {}).get(einheit) if einheit else None
    if faktor is None:
        return None
    return _vorzeichen(wert * faktor, groesse)


def _vorzeichen(wert: float, groesse: Groesse) -> float:
    """Seit 0.22.1: umgedreht das Vorzeichen andersherum, eine Null bleibt 0.0 (keine -0.0 in Aufnahme und Karte)."""
    return -wert if groesse.umgedreht and wert else wert


def text(zustand: Any) -> Optional[str]:
    if isinstance(zustand, bool):
        return "an" if zustand else "aus"
    if zustand is None or str(zustand).strip() in FEHLT:
        return None
    return str(zustand)


def _pfad(eintrag: Mapping[str, Any], pfad: str) -> Any:
    wert: Any = eintrag
    for teil in pfad.split("."):
        if not isinstance(wert, Mapping):
            return None
        wert = wert.get(teil)
    return wert


def _geraete(attribute: Mapping[str, Any], groesse: Groesse) -> Dict[str, Wert]:
    werte: Dict[str, Wert] = {}
    liste = attribute.get(groesse.attribut) if attribute else None
    if not isinstance(liste, list):
        return werte
    for eintrag in liste:
        if not isinstance(eintrag, Mapping):
            continue
        kennung = eintrag.get(groesse.schluessel)
        if not kennung:
            continue
        for kurz, pfad, art in groesse.felder:
            name = f"{groesse.name}.{kennung}.{kurz}"
            roh = _pfad(eintrag, pfad)
            werte[name] = roh_zahl(roh) if art == ZAHL else text(roh)
    return werte


def ist_text(katalog):
    """Liefert eine Pruefung "ist dieser Name eine Textgroesse?" - auch fuer die Geraetefelder mit wechselnden Namen."""
    texte = {g.name for g in katalog if g.art == TEXT}
    geraete = [(g.name, tuple(kurz for kurz, _pfad_, a in g.felder if a == TEXT)) for g in katalog if g.art == GERAETE]

    def pruefe(name: str) -> bool:
        if name in texte:
            return True
        for wurzel, felder in geraete:
            if name == f"{wurzel}.status":
                return True
            if name.startswith(wurzel + ".") and any(name.endswith("." + f) for f in felder):
                return True
        return False

    return pruefe


def messwerte(zustaende: Mapping[str, Optional[Tuple[Optional[str], Mapping[str, Any]]]], katalog) -> Dict[str, Wert]:
    """`zustaende`: entity_id -> (state, attributes) oder None, wenn es die Entitaet nicht gibt."""
    werte: Dict[str, Wert] = {}
    for g in katalog:
        z = zustaende.get(g.entity_id)
        zustand, attribute = (z if z is not None else (None, {}))
        if g.art == ZAHL:
            werte[g.name] = zahl(zustand, attribute or {}, g)
        elif g.art == TEXT:
            werte[g.name] = text(zustand)
        elif g.art == GERAETE:
            werte[f"{g.name}.status"] = text(zustand)
            werte.update(_geraete(attribute or {}, g))
        else:
            raise ValueError(f"unbekannte Art {g.art!r} bei {g.name}")
    return werte
