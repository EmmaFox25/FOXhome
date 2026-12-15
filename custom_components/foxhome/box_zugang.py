"""FOXhome: Zugangsprobe der Box (lokale Elli-Schnittstelle), nur lesend (06.12.2026).

Anlass: Der Betreiber hat den Box-Zugang in FOXhomes Einstellungen eingetragen und fragt, ob er stimmt. Bis dahin meldete sich FOXhome
an der Box nur zum Schreiben an (Phasenwechsel nach Zug B); ein falscher Zugang fiele erst beim ersten Phasenwechsel auf, also mitten
in einer Ladung. Die Probe meldet sich deshalb nach jedem Laden von FOXhome einmal an und liest den Zustand des Phasenrelais: GET auf
denselben Endpunkt, den FOXcore alle 30 s liest. An der Box aendert sich nichts.

Sie misst dabei, was der Plan vom 03.12. vor Zug B verlangt: Haelt die Box zwei Anmeldungen zugleich? Nach FENSTER_S liest sie noch
einmal mit demselben Token, ohne neue Anmeldung. Gilt es noch, haelt die Box beide; ein 401 heisst, eine andere Anmeldung hat FOXhomes
Token verdraengt (bis S8 war das FOXcores). Bis Stufe 2d, Schritt 8 (10.12.2026) schaute sie im selben Fenster alle 5 s auf FOXcores
Phasenwahl (ohne gueltigen Wert hatte FOXhomes Anmeldung FOXcores Token verdraengt) und verglich die gelesene Phase mit ihr; FOXcore
ist seit S8 aus. Seit S3 des Plans zum Abschalten von FOXcore (06.12.2026) liest FOXhome die Phase nach jeder
Auffrischung der Box selbst, mit derselben Schnittstelle (ein Token): bekommt eine Lesung im Fenster ein 401 (elli.abgelaufen), war das
Token verdraengt, auch wenn die zweite Lesung danach mit dem neuen gelingt.

Ein leerer Benutzer gilt als "technician" wie bei FOXcore (const.ELLI_BENUTZER_STANDARD, FOXcores service_user); lehnt die Box die
Anmeldung ab, steht dabei, dass auch eine zweite Anmeldung neben einer anderen der Grund sein kann (das sieht die Probe nicht;
bis Stufe 3f hiess es "neben FOXcore").

Gestartet wird sie erst ANLAUF_S nach dem Laden (FOXcore hat dann sein Token) und nur, wenn die Box frei ist (Transaktion lesbar und 0):
Fiele FOXcores Phasenlesung waehrend einer Ladung einmal aus, schickte ein Handwert in diesen 30 s die Phase mit. Laedt die Box, wartet
sie (hoechstens WARTEN_BIS_S). Das Ergebnis steht im Attribut box_zugang von sensor.foxhome_lesesystem (bis Stufe 2c am Sensor des
Box-Schattens) und im Protokoll, nie mit
Adresse, Benutzer, Passwort oder Token.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Awaitable, Callable, Dict, List, Optional

from . import bestand
from . import schatten_box as SB
from .kern import box as B
from .kern import einrichtung as E
from .schatten import iso

_LOGGER = logging.getLogger(__name__)

ANLAUF_S = 60.0  # nach dem Laden: FOXcore hat sein Token, HA und ocpp sind angelaufen
FENSTER_S = 70.0  # zwischen der ersten und der zweiten Lesung (bis S8: zwei Abfragen von FOXcore, alle 30 s)
WARTEN_S = 60.0  # laedt die Box, schaut die Probe so oft wieder
WARTEN_BIS_S = 12 * 3600.0  # danach gibt sie auf (bis zum naechsten Laden von FOXhome)
FELDER = ("Adresse", "Benutzer", "Passwort")
ABGELEHNT = "Box lehnt die Anmeldung ab"  # elli.py bei HTTP 401 auf die Anmeldung
# bis Stufe 3f: "... oder die Box nimmt neben FOXcore keine zweite Anmeldung an"
HINWEIS_ABGELEHNT = "Benutzer oder Passwort falsch, oder die Box nimmt neben einer anderen Anmeldung keine zweite an"


def fehlende_felder(adresse: Any, benutzer: Any, passwort: Any) -> List[str]:
    """Welche Felder des Box-Zugangs leer sind (nur die Namen)."""
    return [name for name, wert in zip(FELDER, (adresse, benutzer, passwort)) if not str(wert or "").strip()]


def _zustand(hass: Any, eid: str) -> Optional[str]:
    z = hass.states.get(eid)
    return None if z is None else str(z.state)


def box_frei(hass: Any, transaktion: str) -> bool:
    """Frei heisst: die Transaktion der Box (die Entitaet transaktion) ist lesbar und 0. Nicht lesbar (etwa beim Start von HA) zaehlt
    wie laden."""
    tx = B.transaktion_lesen(_zustand(hass, transaktion))
    return tx is not None and tx == 0


async def pruefen(hass: Any, elli: Any, fehlend: List[str], melden: Callable[[Dict[str, Any]], None],
                  warten: Callable[[float], Awaitable[Any]], uhr: Callable[[], float] = time.time,
                  haushalt: Optional[E.Haushalt] = None) -> Dict[str, Any]:
    """Die Probe; meldet jeden Zwischenstand ueber `melden` und gibt das Ergebnis zurueck. Wirft nie (ausser beim Abbruch). Seit Stufe 4c,
    drittem Teil, an der Box des Haushalts (ohne: der Bestand)."""
    transaktion = SB.stellen(bestand.oder(haushalt)).quellen["transaktion"]
    if fehlend:
        ergebnis = {"geprueft": iso(uhr()), "ergebnis": "unvollstaendig: " + ", ".join(fehlend) + " fehlt"}
        melden(ergebnis)
        _LOGGER.warning("FOXhome Box-Zugang unvollstaendig: %s fehlt (Einstellungen von FOXhome)", ", ".join(fehlend))
        return ergebnis
    melden({"ergebnis": "wartet auf den Anlauf"})
    await warten(ANLAUF_S)
    gewartet = 0.0
    while not box_frei(hass, transaktion):
        if gewartet >= WARTEN_BIS_S:
            ergebnis = {"geprueft": iso(uhr()), "ergebnis": "nicht geprueft: die Box war 12 h nicht frei"}
            melden(ergebnis)
            return ergebnis
        melden({"ergebnis": "wartet: die Box laedt oder ist nicht lesbar", "seit": iso(uhr() - gewartet)})
        await warten(WARTEN_S)
        gewartet += WARTEN_S
    erst = await elli.phase_lesen()
    if erst is None:
        fehler = str(getattr(elli, "letzter_fehler", None) or "unbekannt")
        ergebnis = {"geprueft": iso(uhr()), "ergebnis": "fehlgeschlagen: " + fehler}
        if fehler == ABGELEHNT:
            ergebnis["hinweis"] = HINWEIS_ABGELEHNT
        melden(ergebnis)
        _LOGGER.warning("FOXhome Box-Zugang: %s", ergebnis["ergebnis"])
        return ergebnis
    ergebnis = {"ergebnis": "angemeldet, Phase gelesen", "phase": erst.get("value"), "relais": erst.get("currentState"),
                "modus": erst.get("mode"), "zwei_anmeldungen": "wird gemessen"}
    melden(dict(ergebnis))
    abgelaufen = getattr(elli, "abgelaufen", 0)  # S3: auch die Lesungen fuer den Kern im Fenster
    await warten(FENSTER_S)
    verdraengt = getattr(elli, "abgelaufen", 0) - abgelaufen
    zweit = await elli.phase_lesen(neu_anmelden=False)
    fehler = None if zweit is not None else str(getattr(elli, "letzter_fehler", None) or "unbekannt")
    ergebnis.update(geprueft=iso(uhr()),
                    zwei_anmeldungen=False if verdraengt > 0 else (True if zweit is not None
                                                                    else (False if fehler == "Token abgelaufen" else None)))
    if verdraengt > 0:
        ergebnis["abgelaufen_im_fenster"] = verdraengt
    if fehler is not None and fehler != "Token abgelaufen":
        ergebnis["zweite_lesung"] = fehler
    melden(ergebnis)
    _LOGGER.info("FOXhome Box-Zugang: angemeldet, Phase %s; zwei Anmeldungen zugleich: %s", ergebnis["phase"],
                 ergebnis["zwei_anmeldungen"])
    return ergebnis
