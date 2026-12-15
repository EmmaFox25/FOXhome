"""Das Stellraster der Wallbox: welche Leistung die Box wirklich liefern kann.

Regel A01 (17.08.2026): die Wallbox kann weniger abgeben als gewuenscht.
Gerechnet wird mit lieferbaren Stufen, nie mit glatten Wunschleistungen.

Seit 25.11.2026 das Raster, das FOXcore seit 29.10.2026 stellt (Wallbox-Chat 25.11.: seit 29.10. gilt in FOXcore
230 V, 1380-3680 W in 230er-Schritten einphasig, 4140-10350 W in 690er-Schritten dreiphasig, dazu 11000. Unter 6 A
laedt die Box nicht). Die Box rechnet Watt mit 230 V in Ampere um (gemessen am
29.10.2026: einphasig laedt sie mit 1380 W, mit 1370 W nicht):

    einphasig   6 A ... 16 A  = 1380 W ... 3680 W, 230 W je Ampere
    dreiphasig  6 A ... 15 A  = 4140 W ... 10350 W, 690 W je Ampere, dazu 11000 W (16 A waeren 11040 W, die Box
                                gibt hoechstens 11000 W)

Dazwischen liegt eine Totzone (3680 bis 4140 W): dort bleibt nur die naechstniedrigere einphasige Stufe. Bis zum
25.11.2026 stand hier das Raster aus der gelieferten Leistung vom 16.08.2026 (1310-3490 W und 4125-11000 W, je zehn
gleiche Schritte); als Sollwert war es zu niedrig, 1310 W luden nicht.

Der Boden ist die 6-A-Stufe selbst. Seit 20.08.2026 bis 1400 W hinunter (getestet).
Unter dem Boden wird nicht gedrosselt, sondern gestoppt (IEC-Mindeststrom).
"""

from __future__ import annotations

from typing import Tuple

VOLT = 230.0
AMPERE_MIN = 6
AMPERE_MAX = 16
BOX_MAX_W = 11000.0
EINPHASIG_MIN_W = VOLT * AMPERE_MIN  # 1380 W
EINPHASIG_MAX_W = VOLT * AMPERE_MAX  # 3680 W
DREIPHASIG_MIN_W = 3 * VOLT * AMPERE_MIN  # 4140 W
DREIPHASIG_MAX_W = BOX_MAX_W  # 11000 W (3 x 230 V x 16 A = 11040 W, gedeckelt)
AMPERE_STUFEN = AMPERE_MAX - AMPERE_MIN  # 10 Schritte, 6 A bis 16 A

# Kleinste Menge, fuer die ein Ladestart lohnt: 15 Minuten mit der kleinsten Stufe.
# Sie haengt an der Box, nicht an einer gewaehlten Zahl; der Schattenbetrieb zeigt, ob sie traegt.
MINDESTMENGE_KWH = EINPHASIG_MIN_W * 0.25 / 1000.0


def _stufen() -> Tuple[float, ...]:
    ampere = range(AMPERE_MIN, AMPERE_MAX + 1)
    ein = [VOLT * a for a in ampere]
    drei = sorted({min(3 * VOLT * a, BOX_MAX_W) for a in ampere})
    return tuple(sorted(ein + drei))


STUFEN_W = _stufen()


def lieferbar_w(wunsch_w: float) -> float:
    """Die groesste Stufe, die den Wunsch nicht uebersteigt; 0, wenn der Wunsch unter dem Boden liegt."""
    beste = 0.0
    for stufe in STUFEN_W:
        if stufe <= wunsch_w + 1e-9:
            beste = stufe
        else:
            break
    return beste
