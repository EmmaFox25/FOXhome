"""Zeit in FOXhome: gerechnet wird in echten Sekunden (UTC-Zeitstempel), gelesen in Ortszeit.

Warum so: Ein Tag hat in Europe/Berlin 23, 24 oder 25 Stunden. Wer in Ortsstunden zaehlt, verliert in der
Nacht der Umstellung eine Stunde oder zaehlt eine doppelt. FOXdure rechnete in dieser Nacht nur einen Teil des
Nachtfensters (Befund 27.08.2026, Sanierungsplan, Konflikt A). Deshalb laufen alle Schritte ueber Sekunden, und
nur die Frage "welche Ortsstunde ist das?" geht ueber die Zone.

Grenze: Berlin weicht von UTC um ganze Stunden ab. Darum faellt das 15-min-Raster in UTC auf das Raster in
Ortszeit. Fuer eine Zone mit halben Stunden stimmte `schritte` nicht mehr.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterator, Tuple

from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Europe/Berlin")
SCHRITT_S = 900  # 15 Minuten


def ortszeit(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, tz=timezone.utc).astimezone(ZONE)


def ortsstunde(ts: float) -> int:
    return ortszeit(ts).hour


def ist_wochenende(ts: float) -> bool:
    return ortszeit(ts).weekday() >= 5


def zeitstempel(jahr: int, monat: int, tag: int, stunde: int = 0, minute: int = 0, *, fold: int = 0) -> float:
    """Ortszeit -> Zeitstempel. `fold=1` waehlt in der Rueckstellnacht die zweite 02:00-Stunde."""
    return datetime(jahr, monat, tag, stunde, minute, tzinfo=ZONE, fold=fold).timestamp()


def schritte(von_ts: float, bis_ts: float, schritt_s: int = SCHRITT_S) -> Iterator[Tuple[float, float]]:
    """Teilt [von, bis) an den Viertelstundengrenzen. Liefert (anfang_ts, dauer_s); Rand-Schritte sind kuerzer."""
    t = float(von_ts)
    while t < bis_ts:
        naechste = (int(t) // schritt_s + 1) * schritt_s
        ende = min(float(naechste), float(bis_ts))
        yield t, ende - t
        t = ende
