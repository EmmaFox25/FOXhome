"""FOXhome: die geplante Zeit eines Zeitgebers (04.12.2026).

Home Assistant ruft den Rueckruf von async_track_utc_time_change mit der echten Zeit, nicht mit der geplanten
(helpers/event.py, _TrackUTCTimeChange._pattern_time_change_listener: "Fetch time again because we want the actual time"), und
jeder Zeitgeber kommt 50 bis 500 ms nach seiner vollen Sekunde (RANDOM_MICROSECOND_MIN/MAX, je Anmeldung fest). Haengt die
Ereignisschleife in dem Augenblick eine halbe Sekunde, steht im Rueckruf schon die naechste Sekunde. Wer nach jetzt.second
verzweigt, laesst den Schritt dann aus: Am 04.12.2026 fehlte dem Verlaufs-Schatten (6a) so zweimal die eigene Lesung um :10
(02:30:10 und 05:30:10), und FOXhomes Zeile hatte keine Preise.

geplant() gibt die Zeit zurueck, zu der HA den Rueckruf geplant hatte: die letzte Zeit bis jetzt, deren Sekunde zu den
angemeldeten gehoert. Das stimmt, solange der Rueckruf weniger spaet kommt als der Abstand zur naechsten angemeldeten Sekunde.
Kommt er spaeter, hat HA die dazwischen ohnehin ausgelassen: Es plant den naechsten Rueckruf ab der echten Zeit.
Rechnen soll der Aufrufer weiter mit der echten Zeit; nur die Wahl des Schritts haengt an der geplanten.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Iterable, Optional


def geplant(jetzt: datetime, sekunden: Iterable[int]) -> datetime:
    """Die geplante Zeit des Rueckrufs (volle Sekunde, Zeitzone von jetzt): die letzte Zeit bis jetzt mit einer der Sekunden."""
    basis = jetzt.replace(microsecond=0)
    beste: Optional[datetime] = None
    for s in sekunden:
        kandidat = basis.replace(second=s)
        if kandidat > basis:
            kandidat -= timedelta(minutes=1)  # diese Sekunde kommt in dieser Minute erst noch: die der Minute davor
        if beste is None or kandidat > beste:
            beste = kandidat
    return basis if beste is None else beste
