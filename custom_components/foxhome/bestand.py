"""Der Bestand der Anlage als Haushalt (Stufe 4 der Gliederung, Schritt 4b, 11.12.2026; Plan docs/gliederung_plan_2026-12-08.md,
Abschnitt 7 "Stufe 4"). Bis 4c die Untereintraege traegt, rechnet FOXhome den Haushalt hier aus dem, was die Anlage heute hat: der
Haupteintrag (das Handy, seit 4b, fuenftem Teil auch Netzzaehler, Wetter, Aussentemperatur, Anwesenheit, Strompreis und der Pfad des
Dashboards), das Auto mit seinen Quellen und Helfern (seit 4b, viertem Teil alle, die FOXhome liest) und die Box ueber ocpp. Die Geraete fuehrt
FOXdevs Geraeteliste (Ablage foxhome.geraete); FOXdev gibt sie
beim Start und nach jeder Aenderung an den Ausfuehrer (seit 4b, drittem Teil; bis dahin standen die vier Dosen hier). Das Modell selbst
steht in kern/einrichtung.py.

Die entity_ids stehen hier einmal; was sie liest, liest sie hier (seit 4b die Freigabeliste in uebernahme.py). Die Rollen heissen wie in
den Modulen, die sie lesen. Die Zeilen der PV-Rechnung des Betreibers gehoeren zu keinem Teil, sie stehen weiter in uebernahme.py.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional, TypeVar, Union

from .anlage_werte import DA, wert
from .kern import einrichtung as E

# Haupteintrag: das Handy, an das FOXcar, die Box und die PV-Rechnung melden (notify-Dienst ohne "notify.")
HANDY = wert("HANDY", "")

# Haupteintrag, seit 4b, fuenftem Teil (11.12.2026): was FOXhome im Haus genau einmal liest (der Netzzaehler, Wetter,
# Aussentemperatur und Anwesenheit fuer die Karte, der Strompreis fuer den Verlauf) und der Pfad des Dashboards fuer die Links
# der Meldungen. Die einzige Stelle mit diesen entity_ids (tests/test_einrichtung.py E06), ausgenommen der Rueckfall des
# Netzzaehlers in FOXcores Bilanz (kern/haus_bilanz.py, bis Stufe 6) und der Preis der PV-Rechnung des Betreibers.
HAUPT: Dict[str, str] = wert("HAUPT", {})
DASHBOARD = "/foxhome-dashboard"  # der Pfad der Vorlage (dashboard/vorlage.yaml), ohne Bestand
# Die Links der Meldungen: die Ansicht FOXcar (Laden, Ladeziel, Waechter) und FOXdev (die Geraete)
LINK_FOXCAR = E.link(HAUPT.get(E.HAUPT_DASHBOARD, DASHBOARD), "foxcar")
LINK_FOXDEV = E.link(HAUPT.get(E.HAUPT_DASHBOARD, DASHBOARD), "foxdev")

# Auto (FOXcar): was FOXhome am Auto ruft (den Kalender, die Meldung) und liest. Bis Stufe 5c2b (12.12.2026) auch die Helfer und
# Merkzettel des Autos (Waechter, Parkplatz, km-Versatz, Lademodus, die Abfahrten und die inneren Werte von 1, 2, 3a und 4a; die
# Migration 1.6 -> 1.7 nimmt sie aus dem Untereintrag, migration.SAAT_ROLLEN). Die Helfer selbst bleiben in HA, bis der Betreiber sie
# freigibt; FOXhome liest und schreibt keinen davon.
AUTO: Dict[str, str] = wert("AUTO", {})

# Wallbox (FOXcar Box): die Box ueber ocpp, ihr ocpp-Geraet, was FOXhome an ihr liest und die drei Schalter, die FOXhome stellt. Seit
# 4b, zweiter Teil (11.12.2026) die einzige Stelle mit diesen entity_ids (tests/test_einrichtung.py E01).
WALLBOX: Dict[str, str] = wert("WALLBOX", {})


def haushalt() -> E.Haushalt:
    """Der Haushalt der Anlage ohne Geraete: der Haupteintrag (das Handy und HAUPT), das Auto und die Wallbox (in dieser Reihenfolge), mit
    festen Kennungen. Die Geraete kommen aus FOXdevs Geraeteliste (einrichtung.geraete_aus_liste, Ausfuehrer.geraete_setzen)."""
    teile = [t for t in (E.Teil(E.AUTO, "auto", "FOXcar", AUTO), E.Teil(E.WALLBOX, "wallbox", "FOXcar Box", WALLBOX)) if t.daten]
    return E.Haushalt(haupt={E.HANDYS: (HANDY,) if HANDY else (), **HAUPT}, teile=teile)


class _OhneBestand:
    """Der Bestand, wo es keinen gibt (ohne anlage.py, so im oeffentlichen Repo): jedes Feld ist None, falsch als Wahrheitswert. So
    laden die Module, die auf Modulebene die Stellen des Bestands fuer Tests und Werkzeuge der Anlage halten; die Leser nehmen ohnehin
    die Stellen ihres Haushalts (Stufe 6b der Gliederung)."""

    def __getattr__(self, name: str) -> None:
        if name.startswith("_"):
            raise AttributeError(name)
        return None

    def __bool__(self) -> bool:
        return False

    def __repr__(self) -> str:
        return "OHNE_BESTAND"


OHNE_BESTAND = _OhneBestand()
_T = TypeVar("_T")


def aus_bestand(bau: Callable[[E.Haushalt], _T]) -> Union[_T, _OhneBestand]:
    """bau(haushalt()): die Stellen eines Moduls im Bestand der Anlage; ohne anlage.py OHNE_BESTAND."""
    return bau(haushalt()) if DA else OHNE_BESTAND


def oder(h: Optional[E.Haushalt]) -> E.Haushalt:
    """Stufe 4c, dritter Teil (11.12.2026): der Haushalt h, ohne ihn der Bestand (vor der Migration, in Tests und Werkzeugen)."""
    return h if h is not None else haushalt()


def von(ausfuehrer: Any) -> E.Haushalt:
    """Der Haushalt, den ein Leser liest: der seines Ausfuehrers (bei der Einrichtung der des Eintrags, migration.haushalt); ohne
    Ausfuehrer der Bestand (oder)."""
    return oder(getattr(ausfuehrer, "haushalt", None))
