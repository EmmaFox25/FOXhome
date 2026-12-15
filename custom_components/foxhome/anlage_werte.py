"""Werte einer bestimmten Anlage (Stufe 6b der Gliederung, Plan docs/gliederung_plan_2026-12-08.md, Abschnitt 6).

Ein Haushalt, der FOXhome schon vor der Einrichtung in Teilen hatte, bringt Werte mit, die nur bei ihm gelten: seinen Bestand (die
Entitaeten vor der Migration), die Vorgaenger fuer den Rueckblick der Karte, alte Automationen und Merker aus der Zeit davor und die
Kennungen seiner Meldungen. Sie stehen in anlage.py. Diese Datei liegt nur im privaten Repo und auf der Anlage, fuer die sie gilt; ins
oeffentliche Repo geht sie nicht. Ohne sie gelten die neutralen Vorgaben: kein Bestand, keine Vorgaenger, keine alten Automationen, die
Meldungen tragen die Kennungen von FOXcar.
"""

from __future__ import annotations

from importlib.util import find_spec
from typing import Any

# Erst nachsehen, ob die Datei da ist, dann laden: so bleibt ein Fehler in anlage.py ein Fehler (ein ImportError aus "from . import"
# allein sagt nicht, ob die Datei fehlt oder etwas in ihr).
if find_spec(f"{__package__}.anlage") is not None:
    from . import anlage as _ANLAGE
else:
    _ANLAGE = None

DA = _ANLAGE is not None  # ob anlage.py da ist


def wert(name: str, vorgabe: Any) -> Any:
    """Der Wert name aus anlage.py; ohne die Datei die Vorgabe. Fehlt name in einer vorhandenen anlage.py, ist das ein Fehler
    (AttributeError), kein stilles Ausweichen auf die Vorgabe."""
    return getattr(_ANLAGE, name) if _ANLAGE is not None else vorgabe
