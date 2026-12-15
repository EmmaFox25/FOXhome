"""FOXhome: die Box in HA (ocpp-Integration und Freigabe-Anzeige), ihre Phasen und die Quellen des Kerns der Box.

Bis Stufe 2d der Gliederung, Schritt 8 (10.12.2026) stand hier der Schatten der Box (Baustein 3b Stufe 3, 01.12.2026):
Der Kern (`kern/box.py`) rechnete live mit, was FOXcores FOXwallbox mit der Box tat, und verglich Aufrufe, Belege,
Statuswort und Wunsch mit FOXcore (Sensor `sensor.foxhome_box_schatten`, seit Stufe 2c nicht mehr angelegt). FOXcore ist seit S8
(07.12.2026) aus, es gab nichts mehr zu vergleichen. Die Wache gegen fremde Aufrufe an die Box (bis dahin hier) steht seitdem in
`box_eigen.py`, der Befund der Zugangsprobe (bis dahin hier) am Lesesystem. Hier bleiben die Rollen der Box, die Einheit der
Ladeleistung, die Phasen und die Ziele der Wache.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from . import bestand
from .kern import einrichtung as E
from .kern import box as B



@dataclass(frozen=True)
class Stellen:
    """Stufe 4c, dritter Teil (11.12.2026): was FOXhome an der Box im Haushalt liest. Quellen: Rolle im Kern -> Entitaet
    (ocpp-Integration und Freigabe-Anzeige; das Teil Wallbox nennt die Rollen wie der Kern), die Entitaet mit der Einheit der
    Ladeleistung, die Ziele der Wache und das ocpp-Geraet."""

    quellen: Dict[str, str]
    einheit: str
    box_ziele: Tuple[str, str, str]  # was die Wache als Ziel erkennt
    geraet: str


def stellen(h: E.Haushalt) -> Stellen:
    """Die Stellen der Box im Haushalt h (das Teil Wallbox)."""
    box = E.daten(h, E.WALLBOX)
    q = {rolle: box[rolle] for rolle in (E.BOX_STATUS, E.BOX_TRANSAKTION, E.BOX_FREIGABE, E.BOX_LADEN, E.BOX_VERFUEGBAR, E.BOX_MERKMALE)}
    return Stellen(quellen=q, einheit=box[E.BOX_EINHEIT], box_ziele=(q["laden_schalter"], q["verfuegbar_schalter"], q["freigabe"]),
                   geraet=box[E.BOX_GERAET])


# Der Bestand der Anlage, fuer Tests und Werkzeuge; die Box liest die Stellen ihres Haushalts (tests/test_einrichtung.py E07)
BESTAND = bestand.aus_bestand(stellen)  # ohne anlage.py OHNE_BESTAND
QUELLEN: Dict[str, str] = BESTAND.quellen
EINHEIT = BESTAND.einheit
EINHEIT_SCHLUESSEL = "ChargingScheduleAllowedChargingRateUnit"
PHASEN = {"Automatik": "automatic", "1-phasig": "onePhase", "3-phasig": "threePhase"}
BOX_ZIELE = BESTAND.box_ziele


def quellen(hass: Any, jetzt: float, namen: B.Namen, st: Optional[Stellen] = None) -> B.Quellen:
    """Die Quellen des Kerns, wie HA sie gerade zeigt, mit der Einheit der Ladeleistung und ob ocpp geladen ist (ohne Phase; die liest
    FOXhome selbst an der Box, box_eigen.py). Seit Stufe 4c, drittem Teil, an den Stellen st (ohne: der Bestand)."""
    st = st if st is not None else stellen(bestand.oder(None))
    def zustand(eid: str):
        z = hass.states.get(eid)
        return None if z is None else str(z.state)

    ts = hass.states.get(st.einheit)
    einheit = None if ts is None else (getattr(ts, "attributes", None) or {}).get(EINHEIT_SCHLUESSEL)
    return B.Quellen(
        jetzt=jetzt, einheit=None if einheit is None else str(einheit), einheit_stempel=None if ts is None else str(ts.state),
        dienst_da="ocpp" in getattr(hass.config, "components", ()), phase_soll=None, namen=namen,
        **{rolle: zustand(eid) for rolle, eid in st.quellen.items()})
