# FOXhome, Baustein 5a Stufe 1 (02.12.2026): FOXplugs' Entscheidung als Kern (FOXdev in FOXhome).
#
# Eigene Quelle seit Stufe 2 der Gliederung (09.12.2026, docs/gliederung_plan_2026-12-08.md, 7). Entstanden Wort fuer Wort aus FOXcore
# custom_components/foxcore/ha_foxplugs.py (Commit 6fb9aec) mit werkzeuge/geraete_port.py. Abweichungen von damals sind im Text mit
# "FOXhome:" markiert. Das Werkzeug und die Gegenprobe gegen FOXcores Code (werkzeuge/geraete_gegenprobe.py) sind in Rente, zuletzt im
# Commit 1267de7. Die Datei wird jetzt direkt gepflegt.
"""Native Home Assistant FOXplugs (solar-scheduled controllable loads) helpers.

Controls Shelly 1PM/Plug smart relays wired in-line with appliances (washing
machine, dishwasher, dryer) so they run when the sun is expected to carry them
directly, instead of whenever they happen to be started. Bis #188 (20.08.2026)
war das Kriterium der Boersenpreis; seit der Betreiber den dynamischen Tarif
endgueltig verworfen hat, ist es die erwartete direkte Solardeckung - siehe die
Konstantengruppe bei SOLAR_BLOCK_DAYLIGHT_MIN_KW und
_select_best_solar_block. Mirrors FOXdure's
architecture (ha_foxdure.py) closely: a device-list config blob, a SQLite
per-device state store (foxplugs_store.py), and a pure decision core
(_step_device) fed real entity readings once per coordinator tick.

How a device gets scheduled: the Shelly is normally OFF. The user presses
"Laden" on the dashboard; FOXplugs switches the Shelly ON itself and waits.
The user selects the program at the appliance and presses its start button.
FOXplugs sees power rise above the learned standby baseline, concludes the
appliance is loaded and armed, and switches the Shelly back OFF. Later it
turns the Shelly ON for real inside the device's window; since the program
was already selected and started, the appliance just resumes. FOXplugs turns
it off again once it detects the cycle has finished (power back at baseline
and staying there).

An automatic run can be started ONLY that way - by the deliberate press of
"Laden". A bare ON-then-OFF pulse at the socket used to arm a device too, and
was removed on 2026-08-14: it required power to stay BELOW the cycle-start
threshold, which zero watts satisfies, so flipping the socket without
touching the appliance armed it and (for the dryer, which has no window)
energised it seconds later. See the dwell branch in _step_device.

Before a device is eligible for this automatic scheduling, it needs a
one-time calibration: 5 minutes of continuous standby-power tracking to learn
a baseline wattage, then 5 complete full cycles observed to learn a typical
duration (converted into a number of 15-minute price slots needed).
"""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

# FOXhome: kein homeassistant im Kern (Regel BAU). dt_util ist HAs Verhalten ohne HA (kern/geraete_uhr.py), solar_window ist
# kern/geraete_sonne.py. Ablage und Riegel sind eingesteckt: FoxcoreFoxplugsStore, meta_lesen und meta_setzen gleich unten, der
# Riegel in _tick - beide kommen ueber die Anbindung (Dateiende) aus geraete_ablage.py. Mit ihren Benutzern fallen weg: die
# Lauscher (callback, async_track_state_change_event), die Registry (resolve_internal_reads, async_report_internal_reads), der
# Preis (tariff.PRICE_CONTROL_ACTIVE, foxdynergie) und die Typen aus HA (HomeAssistant, ConfigEntry, ha_forecast).
from . import geraete_uhr as dt_util
from .geraete_sonne import (
    SLOT_HOURS,
    ceil_to_slot,
    house_rate_kw,
    next_daylight_surplus_kwh,
    parse_solar_forecast,
    slot_direct_solar_kwh,
    slot_solar_kwh,
)

_LOGGER = logging.getLogger(__name__)


def FoxcoreFoxplugsStore(anbindung: Any) -> Any:  # noqa: N802 - der Name der Ablage in FOXcore, damit jede Zeile darunter bleibt
    """FOXhome: die Ablage der Anbindung (geraete_ablage.FoxcoreFoxplugsStore auf FOXhomes eigener Datei).

    In FOXcore baut FoxcoreFoxplugsStore(hass) die Ablage auf .storage/foxcore_foxplugs_state.db. Hier reicht die Anbindung sie
    herein (Anbindung am Dateiende); der Kern oeffnet keine Datei.
    """
    return anbindung.ablage()


def meta_lesen(store: Any, schluessel: str) -> str | None:
    """FOXhome: ein Wert aus foxplugs_meta, oder None - die Ablage liest (geraete_ablage.meta_lesen, unter ihrem Riegel)."""
    return store.meta_lesen(schluessel)


def meta_setzen(store: Any, schluessel: str, wert: str | None) -> None:
    """FOXhome: einen Wert in foxplugs_meta setzen; None loescht ihn (geraete_ablage.meta_setzen, unter ihrem Riegel)."""
    store.meta_setzen(schluessel, wert)

CONF_FOXPLUGS = "foxplugs"
SERVICE_SET_FOXPLUGS = "set_foxplugs"
SERVICE_SET_FOXPLUGS_DEVICE_OVERRIDE = "set_foxplugs_device_override"
# Umbau Stufe 1: das Zuruecksetzen des Gelernten. Die Konstante steht HIER und
# nicht in const.py, weil dort keine einzige SERVICE_*-Konstante liegt - alle
# zwanzig vorhandenen wohnen im Modul ihres Dienstes (ha_evvc 6, evvc_trip_store
# 3, ha_foxdure 3, history_store 2, ha_foxplugs 2, foxdynergie 2, access_log 1,
# ha_forecast 1). Registriert wird sie in __init__.py, das dieses Modul bereits
# fuer die beiden Zeilen darueber importiert.
SERVICE_RESET_FOXPLUGS_LEARNING = "reset_foxplugs_learning"
# Umbau Stufe 2: welches Programm laeuft gerade. EIGENER Dienst und kein Feld
# an set_foxplugs_device_override - die Begruendung kommt vom Dashboard-Chat
# und trifft: die Uebersteuerung sagt "der Mensch uebersteuert die Automatik",
# die Programmwahl sagt "so sieht die Wirklichkeit gerade aus". Zwei
# verschiedene Aussagen; in einem Dienst liessen sie sich spaeter nicht mehr
# getrennt erlauben, protokollieren oder zuruecknehmen.
SERVICE_SET_FOXPLUGS_PROGRAM = "set_foxplugs_program"
# Der Sonderwert des Feldes "programm": das ganze Geraet statt eines Programms.
# Er steht als Konstante da, damit Dienst und Ablage denselben String benutzen
# und niemand ihn zweimal tippt. Dass keine Zeile des Programmstamms so heisst,
# ist keine Annahme - es wird in tests/test_foxplugs_step.py zugesichert.
FOXPLUGS_RESET_ALLE = "alle"
# Wie lange eine Programmwahl stehenbleibt, wenn kein Zyklus beginnt.
# Zwoelf Stunden, und die Zahl kommt vom Dashboard-Chat mit einer Begruendung,
# die ich nicht hatte: eine Vorwahl am ABEND fuer den Start am MORGEN ist ein
# normaler Fall. Ein Verfall nach zwei Stunden wuerde genau den bestrafen.
#
# Warum es ueberhaupt einen Verfall gibt - und das ist die haerte Haelfte:
# bliebe die Wahl stehen, ERBT sie der naechste Lauf. Wer einmal
# "Buegeltrocken" gewaehlt hat und beim naechsten Mal ein Zeitprogramm faehrt,
# ohne die Karte anzufassen, bekommt einen FALSCH einsortierten Lauf.
#
#   Ein falsch einsortierter Lauf ist unsichtbar, ein fehlender nicht.
#
# Deshalb faellt eine vergessene Wahl weg statt weiterzugelten: "kein Programm
# gewaehlt" heisst (so festgelegt) Handlauf, wird nicht
# gelernt, und das ist der harmlose Ausgang. Zusaetzlich wird die Wahl nach
# JEDEM gutgeschriebenen Zyklus geleert - der Verfall greift also nur, wenn
# gar kein Lauf kam.
PROGRAM_SELECTION_TTL_HOURS = 12.0
# Kuerzer als das ist kein Lauf. Betreiberentscheidung 02.09.2026: was kuerzer als 10 min ist,
# wird verworfen. STRIKT kleiner - genau 10,0 Minuten
# werden BEHALTEN, und die Grenze liegt damit bewusst so, dass das Grundig-
# Zeitprogramm 10 gerade noch durchkommt.
#
# Der Anlass ist gemessen: Waschmaschine 1 traegt unter ihren vier
# Kalibrierzyklen einen von 9,28 Minuten. Die kuerzeste Stellung dieses Geraets
# ist "Express 20" mit 20 Minuten - es KANN kein Programmlauf gewesen sein.
# Bis heute hatte die Dauergutschrift ueberhaupt keine Pruefung: die Energie
# hat ein Plausibilitaetstor (CYCLE_ENERGY_MIN/MAX_MEAN_KW), die Dauer hatte
# keins. Ein Viertel der Kalibrierung dieses Geraets ist ein Bruchstueck.
#
# WORAUF DIE REGEL WIRKT, und das ist keine Wahl gewesen: es gibt zur
# Gutschriftzeit nur EINE Dauer, naemlich below_since - cycle_started_at. Bis
# zum 19.09.2026 steckte der Nachlauf DARIN, weil jeder Knitterschutz-Stoss
# below_since zurueckstellte; die Trennung von Programm und Knitterschutz war
# hier als offene Entwurfsfrage gefuehrt.
# GEBAUT 19.09.2026 (entschieden: ist FOXplugs fertig, dann
# aus; PROFILE_NACHLAUF_STOESSE, Regel am Dateiende): beim Profil dryer stellen
# die Stoesse die Ruheuhr nicht mehr zurueck, below_since bleibt das echte
# Programmende, und gutgeschrieben wird die REINE Programmdauer. Fuer alle
# anderen Profile gilt der Satz davor unveraendert.
#
# WAS DAS FUER DAS ZEITPROGRAMM 10 HEISST (tr2-05, Trockner 2) - und hier hat
# sich die Lage mit dem 19.09.2026 UMGEDREHT: bis dahin war seine Gutschrift
# Programm PLUS Nachlauf (kleinster gemessener Nachlauf 13,3 min, also rund
# 23 min, weit ueber der Grenze). Seitdem ist sie die reine Programmdauer, und
# die liegt gemessen UNTER der Nenndauer: Zeitprogramm 20 lief 19,89 min
# (06.09., ohne Wahl), Zeitprogramm 30 29,43 / 29,79 min (08./15.09.) und
# 30,25 min (12.09., ohne Wahl), dazu 40,19 min am 19.09. (Zuordnung fraglich) - der
# Zaehler beginnt mit der ersten Lesung ab 40 W, nicht mit dem Startknopf.
# Ein Zeitprogramm 10 misst damit voraussichtlich knapp unter 10,0 min und wird
# VERWORFEN: kein Lernwert, keine Fertigmeldung (fertigmeldung_nach_takt), aber
# die Dose geht am erkannten Ende trotzdem aus. Gemessen ist das nicht - es
# gibt keinen Lauf von tr2-05 in den Spuren. Offene Betreiberfrage, die Grenze
# selbst ist seine Entscheidung vom 02.09. und bleibt unangetastet.
#
# Deshalb bleibt das Verwerfen nicht still: jeder verworfene Zyklus zaehlt in
# discarded_short_cycles hoch und steht in der Geraetezeile. Waechst der Zaehler
# beim Trockner, ist genau dieser ungemessene Fall eingetreten - und dann ist es
# eine sichtbare Zeile statt eines Programms, das nie fertig lernt.
MIN_CREDITED_CYCLE_MINUTES = 10.0

DEFAULT_SETTINGS = {
    "foxplugs_active": True,
    "foxplugs_devices": "[]",
    "search_window_hours": 24.0,
    # Logs "[DRY RUN] would turn on/off ..." instead of writing anything real
    # - same purpose as FOXdure's direct_control_dry_run: lets the whole
    # calibration/arm/schedule/dispatch flow be observed safely before any
    # real appliance gets switched on unattended.
    "foxplugs_dry_run": True,
}

SETTING_KEYS = tuple(DEFAULT_SETTINGS.keys())
BOOL_SETTING_KEYS = {"foxplugs_active", "foxplugs_dry_run"}
NUMBER_SETTING_KEYS = {"search_window_hours"}
TEXT_SETTING_KEYS = set(SETTING_KEYS) - BOOL_SETTING_KEYS - NUMBER_SETTING_KEYS

# Stufe 3b der Gliederung (11.12.2026): FOXdev kennt drei Klassen. Pumpe, Ladegeraet und die Dauerlaeufer (Heizung,
# Waermepumpe, Klima, Medien, Licht, Rollladen und "" ohne Profil) sind mit ihren Pfaden gegangen. Ein Geraet mit einer
# anderen oder ohne Klasse laesst _parse_foxplugs_devices liegen, der Takt meldet es einmal ins Log, set_foxplugs weist es ab.
# Bis 3b wurde ein unbekannter Wert still zu "", und "" lief als Dauerlaeufer.
# ======================================================================
# STUFE 3e DER GLIEDERUNG (11.12.2026): DIE DREI KLASSEN ALS TABELLE, JE GERAET UEBERSCHREIBBAR
#
# Plan 4a, F5 (Betreiber 08.12.2026): die festen Werte der drei Klassen werden Voreinstellungen, je Geraet
# aenderbar. KLASSEN ist die eine Tabelle je Klasse: die Rollen (fest, sie machen die Klasse aus) und die Werte
# (Voreinstellung). Ein Geraet ueberschreibt Werte in seinem Eintrag der Geraeteliste unter "voreinstellungen"
# (gesetzt ueber den Dienst foxdev_voreinstellungen). Gelesen wird jeder Wert ueber klassenwert(), nie an der
# Tabelle vorbei; der Kern reicht die Voreinstellungen eines Geraets von der Geraeteschleife bis dorthin durch
# (Schluesselwort voreinstellungen, ohne Vorgabe - ein vergessener Aufruf faellt auf, statt still die Klasse zu
# nehmen). Ohne Eintrag gilt die Klasse; die Zahlen sind die von vorher (Stand 3d), Zeichen fuer Zeichen.
#
#   Rollen   sofort            startet bei der Freigabe, ohne Fenster (er haelt die nasse Waesche)
#            nachlauf_stoesse  die Stoesse im Nachlauf (Knitterschutz) zaehlen nicht als neuer Lauf
#            selbstaus_ende    0 W darf Ende sein, das Geraet schaltet sich selbst ab
#            kette_quelle      "danach trocknen" (Quelle der Kette Waschen -> Trocknen)
#            wartet_auf_trockner  wartet, solange ein Trockner laeuft (seit 02.09.2026 keine Klasse)
#   Werte    fenster_stunden   so lange darf ein geplanter Start nach der Freigabe liegen (None: kein Fenster)
#            fruehestens_uhr   kein Start vor dieser vollen Stunde
#            ruhe_von_uhr, ruhe_bis_uhr
#                              der ganze Lauf ausserhalb dieser Zeit (ueber Mitternacht); None/None: keine Ruhezeit
#            anlauf_minuten    so lange darf eine eingeschaltete Dose still bleiben, bis die Maschine anlaeuft
#            umladefrist_minuten
#                              so lange wartet die Dose des Trockners auf den Menschen, der umlaedt
#            leistung_kw       angenommene Leistung im Lauf, solange nichts gelernt ist (keine Voreinstellung)
#
# Bis 3e standen die Werte einzeln: PROFILE_WINDOW_HOURS, PROFILE_EARLIEST_HOUR, PROFILE_QUIET_HOURS,
# APPLIANCE_STARTUP_GRACE_BY_PROFILE, UMLADEFRIST_MINUTEN und PROFILE_RUN_POWER_KW. Aeltere Kommentare in dieser
# Datei nennen sie noch so; gemeint ist der Wert in KLASSEN. Die Rollenmengen (PROFILE_RUNS_IMMEDIATELY,
# PROFILE_NACHLAUF_STOESSE, ENDE_ZEICHEN_SELBSTAUS_PROFILE, KETTE_QUELLE_PROFILE, PROFILE_WAITS_FOR_DRYER) bleiben,
# abgeleitet aus KLASSEN.
# ======================================================================
KLASSEN: dict[str, dict[str, Any]] = {
    "washer": {
        "sofort": False, "nachlauf_stoesse": False, "selbstaus_ende": False, "kette_quelle": True, "wartet_auf_trockner": False,
        "fenster_stunden": 4.5, "fruehestens_uhr": 8, "ruhe_von_uhr": 22, "ruhe_bis_uhr": 7, "anlauf_minuten": 15.0,
        "umladefrist_minuten": None, "leistung_kw": 0.60,
    },
    "dryer": {
        "sofort": True, "nachlauf_stoesse": True, "selbstaus_ende": False, "kette_quelle": False, "wartet_auf_trockner": False,
        "fenster_stunden": None, "fruehestens_uhr": None, "ruhe_von_uhr": None, "ruhe_bis_uhr": None, "anlauf_minuten": 15.0,
        "umladefrist_minuten": 60.0, "leistung_kw": 0.60,
    },
    "dishwasher": {
        "sofort": False, "nachlauf_stoesse": False, "selbstaus_ende": True, "kette_quelle": False, "wartet_auf_trockner": False,
        "fenster_stunden": 6.0, "fruehestens_uhr": None, "ruhe_von_uhr": None, "ruhe_bis_uhr": None, "anlauf_minuten": 20.0,
        "umladefrist_minuten": None, "leistung_kw": 0.55,
    },
}
FOXPLUGS_PROFILES = set(KLASSEN)  # die drei Klassen (Stufe 3b, Absatz oben)
# Die Werte, die ein Geraet ueberschreiben darf, mit ihren Grenzen (von, bis, volle Stunde?). anlauf_minuten hoechstens
# ANLAUF_MINUTEN_MAX: PROGRAMM_NENNDAUER_MAX_MIN rechnet mit ihr (die Laufklammer bleibt haltbar, wie lang ein Geraet
# auch anlaufen darf). Fenster, Fruehgrenze und Ruhezeit gelten nur fuer planende Klassen (ohne "sofort"), die
# Umladefrist nur fuer den Trockner. Die Ruhezeit reicht ueber Mitternacht (Beginn 12-23, Ende 0-12).
ANLAUF_MINUTEN_MAX = 20.0
VOREINSTELLUNG_GRENZEN: dict[str, tuple[float, float, bool]] = {
    "fenster_stunden": (1.0, 24.0, False),
    "fruehestens_uhr": (0, 23, True),
    "ruhe_von_uhr": (12, 23, True),
    "ruhe_bis_uhr": (0, 12, True),
    "anlauf_minuten": (1.0, ANLAUF_MINUTEN_MAX, False),
    "umladefrist_minuten": (10.0, 240.0, False),
}
VOREINSTELLUNG_FELDER = tuple(VOREINSTELLUNG_GRENZEN)
_NUR_PLANENDE = frozenset({"fenster_stunden", "fruehestens_uhr", "ruhe_von_uhr", "ruhe_bis_uhr"})
_NUR_SOFORT = frozenset({"umladefrist_minuten"})
# Rueckfall der Anzeigen, wenn die Lage einen Trockner nicht kennt (die Kette rechnet jeden Trockner selbst).
UMLADEFRIST_VORGABE_MIN: float = KLASSEN["dryer"]["umladefrist_minuten"]


def klassenwert(profile: str, name: str, voreinstellungen: dict[str, Any] | None) -> Any:
    """Der Wert `name` fuer ein Geraet der Klasse `profile`: seine Voreinstellung, sonst der Wert der Klasse (None bei
    fremder Klasse). Die EINE Stelle, an der ein Klassenwert gelesen wird (Stufe 3e)."""
    if voreinstellungen and name in voreinstellungen:
        return voreinstellungen[name]
    return (KLASSEN.get(profile) or {}).get(name)


def ruhezeit(profile: str, voreinstellungen: dict[str, Any] | None) -> tuple[int, int] | None:
    """(von, bis) der Ruhezeit in vollen Stunden ueber Mitternacht, oder None (keine)."""
    von = klassenwert(profile, "ruhe_von_uhr", voreinstellungen)
    bis = klassenwert(profile, "ruhe_bis_uhr", voreinstellungen)
    return None if von is None or bis is None else (int(von), int(bis))


def umladefrist_min(profile: str, voreinstellungen: dict[str, Any] | None) -> float:
    """Die Umladefrist in Minuten; ohne eine der Klasse (kein Trockner) UMLADEFRIST_VORGABE_MIN - gefragt wird nur am Trockner."""
    wert = klassenwert(profile, "umladefrist_minuten", voreinstellungen)
    return float(UMLADEFRIST_VORGABE_MIN if wert is None else wert)


def voreinstellungen_von(geraet: dict[str, Any] | None) -> dict[str, Any]:
    """Die Voreinstellungen aus dem Eintrag eines Geraets ({} ohne). _parse_foxplugs_devices hat sie geprueft."""
    roh = (geraet or {}).get("voreinstellungen")
    return dict(roh) if isinstance(roh, dict) else {}


def _gilt_fuer(profile: str, name: str) -> bool:
    """Gilt die Voreinstellung `name` fuer diese Klasse? (Fenster, Fruehgrenze, Ruhezeit: planend; Umladefrist: sofort)"""
    sofort = bool((KLASSEN.get(profile) or {}).get("sofort"))
    return not ((name in _NUR_PLANENDE and sofort) or (name in _NUR_SOFORT and not sofort))


def voreinstellungen_pruefen(profile: str, roh: Any) -> tuple[dict[str, Any], list[str]]:
    """(gueltig, fehler): die Voreinstellungen eines Geraets der Klasse `profile`, geprueft und vereinheitlicht. Rein.

    Fehler sind Saetze fuer den Menschen. Geprueft wird jedes Feld fuer sich (bekannt, Zahl, Grenzen, passt zur Klasse)
    und danach das Ganze mit den Werten der Klasse: die Ruhezeit ganz oder gar nicht, und zwischen der Fruehgrenze und
    dem Beginn der Ruhezeit mindestens eine Stunde.
    """
    if roh is None:
        return {}, []
    if not isinstance(roh, dict):
        return {}, ["die Voreinstellungen sind keine Zuordnung von Namen zu Werten"]
    if profile not in KLASSEN:
        return {}, ["unbekannte Klasse %r" % (profile,)]
    gueltig: dict[str, Any] = {}
    fehler: list[str] = []
    for name, wert in roh.items():
        grenzen = VOREINSTELLUNG_GRENZEN.get(name)
        if grenzen is None:
            fehler.append("%s ist keine Voreinstellung (bekannt: %s)" % (name, ", ".join(VOREINSTELLUNG_FELDER)))
            continue
        if not _gilt_fuer(profile, name):
            fehler.append("%s gilt nicht für diese Klasse (%s)" % (name, "nur für den Trockner" if name in _NUR_SOFORT
                                                                       else "der Trockner startet sofort nach der Freigabe"))
            continue
        if isinstance(wert, bool) or not isinstance(wert, (int, float)) or not math.isfinite(wert):
            fehler.append("%s ist keine Zahl" % name)
            continue
        unten, oben, ganz = grenzen
        if ganz and float(wert) != int(wert):
            fehler.append("%s ist eine volle Stunde, nicht %s" % (name, wert))
            continue
        if not unten <= wert <= oben:
            fehler.append("%s liegt zwischen %g und %g, nicht bei %g" % (name, unten, oben, wert))
            continue
        gueltig[name] = int(wert) if ganz else float(wert)
    if not fehler:
        fehler.extend(_voreinstellungen_zusammen(profile, gueltig))
    return gueltig, fehler


def _voreinstellungen_zusammen(profile: str, eigen: dict[str, Any]) -> list[str]:
    """Die Pruefung des Ganzen (Klasse und eigene Werte zusammen). Rein."""
    von = klassenwert(profile, "ruhe_von_uhr", eigen)
    bis = klassenwert(profile, "ruhe_bis_uhr", eigen)
    if (von is None) != (bis is None):
        return ["die Ruhezeit braucht Beginn und Ende (ruhe_von_uhr und ruhe_bis_uhr)"]
    if klassenwert(profile, "fenster_stunden", eigen) is None:
        return []
    frueh = max(int(klassenwert(profile, "fruehestens_uhr", eigen) or 0), int(bis or 0))
    if (von if von is not None else 24) - frueh < 1:
        return ["zwischen der Frühgrenze (%d Uhr) und dem Beginn der Ruhezeit (%s Uhr) bleibt keine Stunde" % (frueh, von)]
    return []


def voreinstellungen_setzen(
    profile: str, eigen: dict[str, Any] | None, werte: dict[str, Any], zuruecksetzen: bool = False
) -> tuple[dict[str, Any], list[str]]:
    """Stufe 3e, Dienst foxdev_voreinstellungen: (die neuen eigenen Werte, Fehler). Rein.

    Ausgangspunkt sind die bisherigen eigenen Werte, mit zuruecksetzen keine. Ein Wert ueberschreibt, None gibt das Feld an
    die Klasse zurueck. Geprueft wie in der Geraeteliste (voreinstellungen_pruefen); mit Fehlern bleibt alles, wie es war.
    Was dem Wert der Klasse gleicht, wird nicht gespeichert - dann gilt wieder die Klasse.
    """
    neu = {} if zuruecksetzen else dict(eigen or {})
    for name, wert in werte.items():
        if wert is None:
            neu.pop(name, None)
        else:
            neu[name] = wert
    gueltig, fehler = voreinstellungen_pruefen(profile, neu)
    if fehler:
        return dict(eigen or {}), fehler
    return {name: wert for name, wert in gueltig.items() if wert != klassenwert(profile, name, None)}, []


def klassenwerte(profile: str, voreinstellungen: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Je Voreinstellung, die fuer die Klasse gilt: {"wert", "klasse", "quelle": "geraet" | "klasse"}. Rein."""
    return {
        name: {"wert": klassenwert(profile, name, voreinstellungen), "klasse": klassenwert(profile, name, None),
               "quelle": "geraet" if voreinstellungen and name in voreinstellungen else "klasse"}
        for name in VOREINSTELLUNG_FELDER if _gilt_fuer(profile, name)
    }

FOXPLUGS_STATES = {
    "calibrating_standby",
    "calibrating_learning",
    "idle",
    "armed",
    "scheduled",
    "running",
}

# One-time per-device calibration.
STANDBY_TRACKING_MINUTES = 5.0
LEARNING_CYCLES_NEEDED = 5

# The Shelly on/off "arm pulse" (load appliance, select program, press start,
# switch off again) must be shorter than this to count as arming rather than
# a real/direct run - generous headroom for fumbling with an appliance's own
# controls.
ARM_PULSE_MAX_DWELL_S = 180.0

# Power must exceed the standby baseline by this much, or this absolute
# floor (whichever is higher - guards against near-zero baselines where a
# small margin would be noise-level), to count as "a cycle is running".
CYCLE_START_MARGIN_W = 25.0
CYCLE_START_MIN_ABSOLUTE_W = 40.0

# The "Laden" arm-wait cutoff reacts MUCH earlier than the generic
# cycle-start threshold above: a dishwasher's program starts with the
# drain pump and the water-intake valve (~10-30 W) and only crosses 40 W
# minutes later - confirmed live 2026-07-25: at the 40 W cutoff the
# Spülmaschine had already drawn water several times before power was cut,
# leaving a visibly half-started machine ("nicht richtig sauber gemacht"
# feel when opened later). In the arm context ultra-sensitivity is cheap:
# FOXplugs itself just powered the outlet and the user is standing at the
# machine pressing Start, so any sustained rise above electronics-standby
# means the program began. The generic 40 W threshold stays in place for
# every OTHER use (calibration cycle detection, arm-pulse vs direct-run
# dwell classification, the scheduled-state manual-run handover), where a
# door light or button press must not count as a running cycle.
ARM_CUTOFF_MARGIN_W = 8.0
ARM_CUTOFF_MIN_ABSOLUTE_W = 10.0
# ... but never within the first seconds after power-on: appliance
# electronics can briefly spike above the (deliberately tiny) cutoff
# threshold while booting, and no human selects + starts a program that
# fast anyway.
ARM_CUTOFF_MIN_AGE_S = 10.0

# Sustained low-power duration required to confirm a cycle has really ended
# (as opposed to a brief lull mid-cycle, e.g. between wash and rinse phases).
CYCLE_END_HOLD_MINUTES = 5.0

# Maximum power spread tolerated during the 5-minute standby-tracking window -
# a real cycle starting mid-calibration (or a noisy reading) invalidates the
# streak and restarts it.
STANDBY_FLAT_BAND_W = 5.0

# Programm und Knitterschutz getrennt (Betreiberentscheidung 19.09.2026: fertig heisst aus; Regel,
# Messung und Geltungsbereich am Dateiende, nachlauf_ruhe). Bei den Profilen in PROFILE_NACHLAUF_STOESSE stellt eine
# Auslenkung ueber dem Band (Grundlast + STANDBY_FLAT_BAND_W) von hoechstens NACHLAUF_STOSS_MAX_S Dauer und hoechstens
# NACHLAUF_STOSS_MAX_W Spitze die Ruheuhr NICHT zurueck; ein Ende gilt dort nur, waehrend die letzte Lesung im Band liegt
# und diese Strecke schon NACHLAUF_BAND_MIN_S dauert. Eine Eigenschaft des PROFILS, nie eines Geraets - gemessen ist sie
# aber nur an einem (Trockner 2, Waermepumpe, sieben Laeufe 06.-19.09.2026). Alle anderen Profile: die Regel davor.
PROFILE_NACHLAUF_STOESSE: frozenset[str] = frozenset(k for k, v in KLASSEN.items() if v["nachlauf_stoesse"])  # seit 3e aus KLASSEN
NACHLAUF_STOSS_MAX_S = 60.0    # D gegen die laengste Trommel-Auslenkung 41,7 s (samt Auslauf 46,6 s): nominal x1,44 / x1,29,
                               # WIRKSAM bis 75 s und damit x1,8 / x1,6 - gemessen wird zwischen Lesungen (Nacharbeit B2, unten)
NACHLAUF_STOSS_MAX_W = 150.0   # P: hoechste Stoss-Spitze 106,2 W (x1,41); erste Verdichterlesung im Programm >= 258,7 W (x1,72)
NACHLAUF_BAND_MIN_S = 30.0     # Q: einzige Delle in sieben Startfolgen 5,9 s (x5,1); kostet hoechstens 0,8 min Ende

# "Laden" dashboard button: FOXplugs turns the Shelly on itself and waits for
# the user to select+start the appliance's own program. If nobody does within
# this long, give up and switch back off rather than leaving it powered
# indefinitely.
ARM_REQUEST_TIMEOUT_MINUTES = 10.0

# How long an appliance may draw nothing after being switched on before the
# run counts as failed. Deliberately NOT ARM_REQUEST_TIMEOUT_MINUTES: that one
# waits for a HUMAN to start a program, this one waits for an already-started
# machine to spin up. Sharing the constant meant tuning one silently moved the
# other. Measured 2026-08-13: the dishwasher drew 0-3 W for its first three
# minutes and only then went above 100 W - a machine with a longer fill phase
# needs more, hence the per-profile table.
APPLIANCE_STARTUP_GRACE_MINUTES = 12.0
# Seit 3e in KLASSEN: anlauf_minuten (Spuelmaschine 20, Waschmaschine und Trockner 15; ohne Klasse die 12 oben) und
# umladefrist_minuten (Trockner 60, 1b 27.09.2026: eine eigene Zahl - sie wartet auf einen MENSCHEN, nicht auf eine
# gestartete Maschine, Dateiende).
# Hard bracket, independent of any measurement: if the power sensor dies, the
# socket must still be switched off eventually - that is the whole reason this
# watchdog exists ("sat in running with the Shelly powered FOREVER").
STARTUP_HARD_LIMIT_MINUTES = 45.0
# Retry budget for a failed start. Two attempts, then hand it to the user -
# and forget the failures after a day so three mishaps spread over weeks never
# add up to a permanent block.
FAILED_START_MAX_ATTEMPTS = 2
FAILED_START_COOLDOWN_MINUTES = 15.0
FAILED_START_DECAY_HOURS = 24.0
# A frozen plan (core restart, master switch, device disabled, Wi-Fi outage)
# must not fire hours later: a washing machine planned in the evening would
# otherwise start at 01:00, against an explicit house rule.
STALE_PLAN_MAX_MINUTES = 30.0


# Absolute bracket for a RUNNING appliance. The start-up watchdog only covers
# "no cycle ever began"; once a cycle has been detected, cycle-END detection
# needs live power readings, and a dead sensor or an "unavailable" switch would
# leave the socket on forever.
#
# Hier stand bis zum 03.09.2026 "independent of any measurement" und "such a
# hang is no longer local". BEIDES stimmt nicht mehr:
#   - messungsunabhaengig ist die KONSTANTE, nicht die wirksame Klammer - am
#     Verwendungsort wird eine gelernte Groesse hineinmultipliziert.
#   - PROFILE_WAITS_FOR_DRYER ist seit 4ac358c leer (Betreiber 02.09.2026: zwei
#     Waschmaschinen, ein Trockner - die Sperre haette genau den Ablauf
#     verhindert, fuer den die Programme gewaehlt werden). Ein haengendes Geraet
#     blockiert wieder nur SICH SELBST.
# Die Klammer bleibt trotzdem: sie ist der einzige Notausgang aus einer Dose,
# die sonst dauerhaft an bliebe.
RUN_HARD_LIMIT_MINUTES = 360.0

# Obergrenze fuer die WIRKSAME Klammer (Betreiber 03.09.2026: ein Deckel
# auf die Laufkammer). Am Verwendungsort steht max(360, 2 x learned_duration), und
# max() kann NUR lockern.
#
# Gemessen 03.09.2026, und es widerspricht der Vorlage, die diesen Deckel
# begruendet hat (docs/vorlage_foxplugs_laufklammer.md): der Wachstumspfad
# existiert im gebauten Code NICHT. Die Klammer liest die GERAETEzeile;
# _credit_program_cycle schreibt in die PROGRAMMzeile - eine eigene Tabelle, die
# _step_device nie zu sehen bekommt (get_program_state laeuft erst NACH dem
# Schritt, nur fuer die Anzeige). Und die Geraetezeile wird ausschliesslich in
# _credit_learning_cycle geschrieben, also nur im Zustand calibrating_learning,
# der nach dem fuenften Lauf verlassen und nie wieder betreten wird.
#
# Damit die Klammer ueber 360 steigt, muessten die fuenf KALIBRIERlaeufe im
# Mittel ueber drei Stunden liegen (heute: 61,07 / 76,87 / 92,03 min). Der
# Deckel ist also heute INERT und bleibt es, solange niemand die Programmzeile
# in die Geraetezeile zurueckschreibt. Er steht als Absicherung fuer genau
# diesen Fall; test_foxplugs_step.py haelt beide Seiten als Zusicherung fest -
# dass die Klammer heute nicht waechst, UND dass der Deckel greift, wenn sie es
# taete. 480 statt enger, weil der einzige reale Schaden das Abschneiden eines
# echten langen Laufs waere und der laengste gemessene Zyklus ~205 min hat.
RUN_HARD_LIMIT_MAX_MINUTES = 480.0
# Ceiling for the overrun margin. cycles_logged_json is only ever written during
# calibration, so one freak cycle (door opened mid-run, boil wash) is frozen in
# forever - uncapped, the margin can outgrow the window itself and then no block
# ever fits again, silently, on every single day.
OVERRUN_MARGIN_MAX_MINUTES = 45.0

# --- Household flow rules (operator spec, 2026-08-13) -----------------------
# The operator described a WORKFLOW, not per-appliance timers, and explicitly
# rejected a generic "deadline_hours per profile" model. Do not collapse this
# back into one number.
#
# BERICHTIGT 27.09.2026. Hier stand seit dem 21.08.2026 (#245, Schritt 3), die Profile "washer" und "dryer" seien
# aus foxplugs_devices ENTFERNT, Waschen und Trocknen zoegen in ein eigenes Modul FOXwash, und die Regeln unten
# seien "vorlaeufig tot". Das gilt nicht mehr: FOXwash wurde nicht gebaut, und foxplugs_devices der Anlage fuehrt
# Waschmaschine 1 und Waschmaschine 2 (Profil washer) und Trockner 2 (Profil dryer) neben der Spuelmaschine
# (Konfiguration der Anlage, nur gelesen 27.09.2026). Die Regeln unten wirken also an JEDEM Waschtag:
#   - PROFILE_EARLIEST_HOUR, PROFILE_WINDOW_HOURS und PROFILE_QUIET_HOURS planen beide Waschmaschinen
#     (nie vor 8 Uhr, Fenster 4,5 h seit 02.09.2026, der ganze Lauf vor 22 Uhr);
#   - PROFILE_RUNS_IMMEDIATELY macht den Trockner zum Sofortlaeufer ohne Fenster (die Programmwahl gibt Strom, B2),
#     und seit 27.09.2026 wartet seine Dose die Umladefrist (UMLADEFRIST_MINUTEN, Dateiende) auf den Menschen;
#   - PROFILE_WAITS_FOR_DRYER ist leer (Betreiber 02.09.2026, Begruendung dort).
# tests/test_foxplugs_step.py prueft sie an vielen Stellen direkt. Die Geschichte von #245 (Waisenzeilen und das
# Datum der Waescheregeln, a686f1c) steht in git, nicht mehr hier. Der Zyklus-Pfad traegt heute alle vier
# Programmgeraete. Wer hier aufraeumt, weil etwas "tot" aussieht: erst foxplugs_devices der Anlage ansehen -
# eine Konfiguration im Repo gibt es nicht, und die Aussage vom 21.08. war nach fuenf Wochen falsch.
#
# Washing machine: never before 08:00 - a run before sunrise comes straight out
# of the batteries - then a four-hour window, hard-stopped at the start of the
# quiet period. The quiet period covers the WHOLE run, not just its start: the
# rule exists so wet laundry does not sit in the drum overnight.
# Seit 3e in KLASSEN: fruehestens_uhr (Waschmaschine 8).
# Betreiberentscheidung 02.09.2026: die Waschmaschinen bekommen 4,5 statt 4,0
# Stunden. Nicht aus Grosszuegigkeit - das alte Fenster konnte die LAENGSTEN
# ECHTEN Programme beider Geraete nicht halten, und zwar auch dann nicht, wenn
# sie sauber gelernt sind.
#
# Gerechnet: eine Dauer d wird zu ceil(d/15) Bloecken, dazu die Marge aus
# _overrun_margin_minutes (ohne Ueberhang: 0 + CYCLE_END_HOLD_MINUTES 5 +
# Anlaufgnade 15 = 20 min). Bei 240 min Fenster passt damit hoechstens eine
# Dauer von 210 min. Darueber liegen "Eco Baumwolle 60/40" mit 220 und
# "Baumwolle Eco" mit 225 - beide durch Herstellerunterlagen belegt und
# ausgerechnet die beiden Eco-Programme.
#
# Die Zahl 4,5 und nicht 4,25: 255 min tragen nur 4 % Streuung des laengsten
# Laufs ueber dem Mittel, 270 min tragen 11 %. Die gemessene Streuung der
# Spuelmaschine INNERHALB eines Programms liegt bei 10 % (neun Laeufe "1h 65",
# Sweep vom 02.09.2026). Zwischen Programmen ist sie viel groesser - 58 % bei
# Waschmaschine 2 -, aber genau die nimmt das Lernen je Programm weg.
#
# Der Trockner steht bewusst nicht in dieser Tabelle (siehe unten).
# Seit 3e in KLASSEN: fenster_stunden (Waschmaschine 4,5, Spuelmaschine 6) und ruhe_von_uhr/ruhe_bis_uhr
# (Waschmaschine 22 bis 7).
# The dryer gets NO window: "für einen TR sollte es kein fenster geben". It
# holds the wet laundry from the wash before it, so it starts the moment it is
# released. This costs nothing - Trockner 2 draws 696 W, which the solar
# batteries carry on their own (1800 W is what remains without the AC storage).
# The windowed appliances are exactly the ones above that line: dishwasher
# 2323 W, washer 2 2177 W, washer 1 1887 W.
PROFILE_RUNS_IMMEDIATELY = {k for k, v in KLASSEN.items() if v["sofort"]}  # seit 3e aus KLASSEN (Rolle "sofort")
# One-way serialisation: a washing machine released while a dryer is running
# waits for the dryer to report finished. Never the other way round - the dryer
# is the one holding wet laundry.
# LEER seit dem 02.09.2026 - der Betreiber hat die Serialisierung aufgehoben.
# Grund: mit zwei Waschmaschinen und einem Trockner waere es fatal, wenn nach dem Umladen
# in den Trockner beide Waschmaschinen gesperrt wuerden.
#
# Sie stand hier seit dem 13.08.2026 mit der Begruendung "a washing machine
# released while a dryer is running waits for the dryer to report finished -
# the dryer is the one holding wet laundry". Der Satz beschreibt die Logistik
# richtig und die REIHENFOLGE falsch:
#
#   Der Haushalt waehlt die Programme SO, dass die Waschmaschine fertig ist,
#   WENN der Trockner fertig ist - damit er sofort wieder frei ist. Die Sperre
#   garantierte das Gegenteil: die Waschmaschine durfte erst ANFANGEN, wenn der
#   Trockner fertig war.
#
# Was sie gekostet hat, gemessen an den vier Trocknerlaeufen der Rohdaten:
# "laufend" ist Programm PLUS Knitterschutz, weil jeder Nachlaufstoss die
# Ende-Erkennung zurueckstellt.
#
#   23.08.  123,3 + 22,4  = 145,7 min      27.08.   19,9 + 13,3 =  33,2 min
#   24.08.   19,2 + 22,3  =  41,5 min      30.08.  203,8 + 118,3 = 322,1 min
#
# Am 30.08. waren also BEIDE Waschmaschinen 5 Stunden 22 Minuten gesperrt -
# davon knapp zwei Stunden, nachdem das Trocknerprogramm laengst durch war.
#
# NACHTRAG 19.09.2026: der Satz "laufend ist Programm PLUS Knitterschutz" gilt
# fuer den Trockner nicht mehr. Seit der Betreiberentscheidung vom 19.09. (fertig heisst aus,
# PROFILE_NACHLAUF_STOESSE, Dateiende) stellen
# die Stoesse die Ruheuhr des Profils dryer nicht zurueck; an den sieben
# erhaltenen Laeufen endet "laufend" 5,00 bis 5,83 min nach dem echten
# Programmende (ereignisgenau; mit Taktverzug bis 8,12 min - die Taktbasen
# stehen am Dateiende, Nacharbeit 23.09.2026), und die Dose geht dort aus.
# Die Rechnung oben bleibt als Beleg
# fuer die Aufhebung stehen - sie beschreibt, was die Menge damals gekostet hat.
# Eine wieder gefuellte Menge wuerde heute also kuerzer warten, aber immer noch
# mindestens bis Laufbeginn + Programmdauer + CYCLE_END_HOLD_MINUTES, solange eine
# gueltige Wahl die Mindestdauer traegt (lauf_ruhe_ab) - das deckt dieser Nachtrag
# nicht ab, gemessen ist nur das Laufende ohne Mindestdauer.
#
# WAS BLEIBT: die Rechnung. _fleet_power_check (#192) rechnet unabhaengig von
# dieser Menge, ob die Speicherflotte die Anlaufspitze traegt - seit der
# Betreiberentscheidung 16.09.2026 nur noch fuer die Anzeige (plan_detail
# "fleet"); sie haelt keinen Lauf mehr an, das Netz deckt den Rest. Die Sperre
# war NIE der Schutz gegen "beide zusammen ziehen zu viel".
#
# Die Maschinerie bleibt stehen, nur die Menge ist leer: kaeme ein Geraet dazu,
# das wirklich seriell laufen muss, ist es ein Eintrag und keine Neuentwicklung.
PROFILE_WAITS_FOR_DRYER: frozenset[str] = frozenset(k for k, v in KLASSEN.items() if v["wartet_auf_trockner"])  # seit 3e aus KLASSEN

# --- Fensterwahl nach Solardeckung (#188, Betreiberregel 15.08.2026) --------
# Die Rangfolge, nach der hier geplant wird (Lastverschiebung nur gegen
# Einspeisung):
#   1. Tagsueber in der Sonne - direkt ins Geraet, kein Speicher-Umweg, kein
#      Verlust. DER NORMALFALL, nicht die Ausnahme.
#   2. Nachts aus dem Speicher kostet gemessen rund EIN ACHTEL der verschobenen
#      Energie. Lohnt nur, wenn der frei werdende Platz am Folgetag Energie
#      auffaengt, die sonst EINGESPEIST worden waere - Einspeisung ist 0 ct wert.
#   3. Nachts OHNE Nachfuellen des Folgetags ist der teuerste Fall: die
#      ausgegebene Reserve wird spaeter zum vollen Arbeitspreis zurueckgekauft.
# Deshalb braucht ein Nachtfenster ZWEI Bedingungen, nicht eine.
#
# Ab dieser mittleren freien Solarleistung im Block gilt er als "in der Sonne".
# Darunter ist der Block dunkel und faellt unter die Nachtregel. Bewusst klein:
# das ist eine ERKENNUNGSschwelle ("ist da ueberhaupt Sonne?"), keine
# Regelschwelle - siehe die Hausregel dazu in
# feedback-foxdure-erkennung-ist-keine-regelschwelle.
#
# Als RATE (kW) und nicht als Blocksumme (kWh) formuliert, weil dieselbe
# Wetterlage sonst je nach Programmlaenge etwas anderes bedeutet: 0,10 kWh
# ueber 3 Slots sind 133 W mittlerer Ueberschuss, ueber 11 Slots nur noch 36 W.
# Ein langes Programm haette an einem trueben Tag als "Sonnenblock" gegolten
# und die ganze Nachtregel uebersprungen, waehrend ein kurzes bei identischem
# Wetter korrekt in sie hineinlief.
SOLAR_BLOCK_DAYLIGHT_MIN_KW = 0.10
# Zwei nahezu gleich gedeckte Bloecke sind ein Gleichstand, kein Vorsprung:
# Unterschiede unter dieser Schwelle sollen nicht ueber die Wahl entscheiden,
# sonst regiert Prognoserauschen. Aus demselben Grund wie oben eine Rate: das
# Rauschen eines doppelt so langen Blocks ist absolut auch doppelt so gross.
# Wer den Gleichstand gewinnt, steht in _select_best_solar_block - und ist im
# Hellen ein anderer als im Dunkeln.
SOLAR_BLOCK_TIE_KW = 0.05
# Nachtbedingung 1: so viel muss der naechste Sonnentag ueber den freien
# Speicherplatz hinaus erzeugen, damit "es wird ohnehin eingespeist" belastbar
# ist. Der Wert ist keine Zierde: der freie Platz wird zum PLANUNGSzeitpunkt
# gemessen, bis Sonnenaufgang zieht das Haus aber noch einmal rund 1,1-1,5 kWh
# aus der Flotte (gemessen 09.-15.08.2026: 0,96-1,91 kWh zwischen 00 und
# 07 Uhr) und schafft damit von selbst zusaetzlichen Platz. Ohne diesen Abstand
# waere die Bedingung genau um diesen Betrag zu optimistisch.
NIGHT_OVERFLOW_MIN_KWH = 1.5
# Nachtbedingung 2: Sicherheitsfaktor auf die Nachfuellmenge. Die Prognose muss
# den Nachtlauf nicht knapp, sondern mit Reserve wieder hereinholen - sonst
# landet man in Fall 3 der Rangfolge oben.
NIGHT_REFILL_MARGIN = 1.2
# Rueckfahrkarte aus dem Sonnen-Halt fuer Profile OHNE Sperrzeit (praktisch:
# der Geschirrspueler). Ohne sie waere "armed" wieder ein absorbierender
# Zustand, und diesmal ausgerechnet im Winter: wenn die Prognose ueber mehrere
# truebe Tage hinweg nie mehr Erzeugung als Hauslast verspricht, ist JEDER
# Block dunkel, die Nachtbedingungen sind bei fehlendem Ueberschuss dauerhaft
# nicht erfuellt - und das Geschirr staende bis zum naechsten Sonnentag.
# Seit 12.09.2026 steht diese Frist im Knopf (number.foxplugs_suchfenster,
# 6-48 h, Betreiberwahl 18); die Konstante hier ist nur noch der Rueckfall.
# Die Denkart: eine Ersparnis darf einen Hausdienst nicht ausfallen lassen.
#
# Fuer Profile MIT Sperrzeit gilt dieser Deckel NICHT - dort ist die Sperrzeit
# selbst die Frist ("damit nasse Waesche nicht ueber Nacht in der Trommel
# sitzt"), und der Halt endet am Ende des laufenden Fensters. Siehe die
# Verzweigung im armed-Zweig.
SOLAR_HOLD_MAX_HOURS = 18.0
# Angenommene MITTLERE Leistungsaufnahme eines Laufs, nur fuer die
# Energiebilanz der Nachtregel gebraucht (die Tagesbewertung kommt ohne aus).
# Das sind Schaetzungen aus typischen Programm-Energien (Waschmaschine rund
# 1,0 kWh in gut 1 3/4 h, Spuelmaschine rund 1,1 kWh in rund 2 h), NICHT die
# gemessenen Spitzen aus dem Modulkopf (1887-2323 W) - die gelten nur waehrend
# der Heizphase. Der berechnete Wert steht als expected_run_kwh in der
# Geraetezeile, damit er gegen die Wirklichkeit pruefbar ist statt unsichtbar
# zu bleiben.
# Seit 3e in KLASSEN: leistung_kw (Waschmaschine und Trockner 0,60, Spuelmaschine 0,55; ohne Klasse die Zahl darunter).
DEFAULT_RUN_POWER_KW = 0.60
# ... und ab dem ersten vollstaendig beobachteten Lauf braucht es die Schaetzung
# gar nicht mehr: FOXplugs zaehlt die Energie jedes Laufs mit und lernt daraus
# learned_cycle_kwh. Die Konstanten oben sind dann nur noch der Anfangswert fuer
# ein frisch eingerichtetes Geraet.
#
# Groesster Abstand zwischen zwei Leistungsmesswerten, der noch als
# durchgehende Messung zaehlt. Der Tick laeuft alle 20 s und zusaetzlich bei
# jeder Leistungsaenderung; eine groessere Luecke heisst, dass etwas nicht
# stimmte (Neustart, WLAN weg) - dann lieber zu wenig zaehlen als eine
# erfundene Flaeche unter der Kurve.
ENERGY_SAMPLE_MAX_GAP_S = 300.0
# Einzelmesswerte darueber sind Sensorunsinn - die groesste Maschine im Haus
# zieht 2323 W.
ENERGY_SAMPLE_MAX_W = 4000.0
# Gleitender Mittelwert statt Ueberschreiben: ein einzelner atypischer Lauf
# (Kochwaesche, Tuer waehrend des Laufs geoeffnet) soll die Schaetzung
# verschieben, nicht ersetzen.
CYCLE_ENERGY_LEARN_WEIGHT = 0.3
# Plausibilitaetsfenster fuer einen gezaehlten Lauf, als mittlere Leistung
# gegen die gemessene Laufdauer. Alles ausserhalb wird NICHT gelernt: darunter
# lag die Messung offensichtlich brach (Luecken, toter Sensor), darueber kann
# es keine Haushaltsmaschine an einer Schuko-Dose gewesen sein.
CYCLE_ENERGY_MIN_MEAN_KW = 0.05
CYCLE_ENERGY_MAX_MEAN_KW = 3.5
# #192: der Rueckfallabstand der Flottenpruefung - und er liegt bewusst auf der
# ZUENDseite, nicht auf der Planungsseite. Geplant wird gegen die nackte
# Rechnung, gezuendet wird noch bei 200 W Unterdeckung. Dieselbe Bauform wie
# die Start-/Stopp-Schwellen ueberall sonst in diesem Projekt (hoehere Huerde
# zum Anfangen, niedrigere zum Weitermachen), und aus zwei Gruenden genau
# herum:
#  - Ein Zuschlag auf der PLANUNGSseite haette den Fall gesperrt, den der
#    Betreiber selbst als tragfaehig aufgeschrieben hat: volle Flotte 2800 W
#    gegen 2323 W Spuelmaschine plus rund 400 W Hauslast. 77 W Luft, jede
#    Marge daraufgerechnet macht aus "traegt" ein "traegt nicht".
#  - Umgekehrt kostet die Toleranz hoechstens 200 W Netzbezug fuer einen
#    bereits geplanten Lauf - ungleich billiger als ein Geraet, das zwischen
#    "armed" und "scheduled" flattert und dabei jedes Mal in die Datenbank
#    schreibt (die drei Flatter-Bugs vom 19.08.2026 kamen alle aus fehlendem
#    Rueckfallabstand).
# Die Groesse ist dieselbe Groessenordnung wie FOXdures Entlade-Startschwelle:
# unterhalb von rund 200 W greift die Flotte ohnehin nicht ein, ein Ergebnis
# dichter als das ist keine belastbare Aussage. SEIT 16.09.2026 OHNE WIRKUNG: kein Schritt ruft mehr _fires_into_short_fleet.
FLEET_FIRE_TOLERANCE_W = 200.0
# #192: Notausgaenge, die die Flottenpruefung NICHT ueberstimmen durfte - seit der Betreiberentscheidung 16.09.2026 haelt
# sie nichts mehr an (_step_device, scheduled-Zweig: "HIER STAND DER FLOTTENHALT"). 21.08.2026: die Frist schlug die Pruefung.
# Nasse Waesche sitzt nicht ueber Nacht in der Trommel, nur weil die Speicher den Lauf gerade nicht tragen koennen - dann
# laeuft er eben aus dem Netz. Diese Notizen markieren genau die Blockwahlen,
# die aus einer solchen Frist entstanden sind - seit 1b-2 auch der Termin (termin_plan).
FLEET_CHECK_DEADLINE_NOTES = frozenset(
    {"deadline_earliest_start", "hold_expired_earliest_start", "termin"}
)


def programme_namen(device_key: str, nur_waehlbare: bool = False) -> list[str]:
    """Die Programmnamen dieses Geraets, in der Reihenfolge der Blende.

    Leere Liste fuer ein Geraet ohne Programme - das ist kein Fehlerfall:
    Trockner 1 laeuft im Haus mit, ist aber bewusst nicht in foxplugs_devices
    ("Nicht in unserem Stromkreis. Wird getrackt, nicht verwaltet").
    """
    return [z["name"] for z in programmliste(device_key) if not (nur_waehlbare and z["ausgeblendet"])]  # Stufe 4: Laufzeitliste (Dateiende)


def programm_id_fuer(device_key: str, eingabe: str) -> str | None:
    """Die stabile Kennung zu einer Eingabe - KENNUNG oder ANZEIGENAME.

    Der Schluessel der Ablage ist die Kennung (wm1-01, tr2-05, ...), nicht der
    Anzeigename. Der Grund kam vom Dashboard-Chat und trifft: die heutigen
    Namen sind TRANSLITERATIONEN - "Buntwaesche 40", "Spuelen/Schleudern".
    Irgendwann repariert die jemand auf richtige Umlaute, und dann braeche jede
    gespeicherte Wahl und jede gelernte Programmzeile. Nicht die Blende aendert
    sich, sondern unsere Abschrift davon.

    Beide Eingaben werden angenommen, und das ist kein Komfort, sondern noetig:
    die Dashboard-Karte schickt die Kennung, ein Mensch am Dienstfeld tippt
    "Buegeltrocken". Ein Feld, das nur Kennungen naehme, waere von Hand
    unbedienbar; eines, das nur Namen naehme, waere zerbrechlich.

    Die Kennung wird ZUERST geprueft. Sie ist die Adresse; der Name ist nur der
    zweite Weg dorthin.
    """
    for zeile in programmliste(device_key):  # Stufe 4: die Laufzeitliste samt ausgeblendeten (Dateiende)
        if zeile["device_key"] == device_key and zeile["id"] == eingabe:
            return str(zeile["id"])
    for zeile in programmliste(device_key):
        if zeile["device_key"] == device_key and zeile["name"] == eingabe:
            return str(zeile["id"])
    return None


def programm_bekannt(device_key: str, programm: str) -> bool:
    """Ob dieses Geraet ein Programm dieser Kennung oder dieses Namens hat.

    Gebraucht vom Dienst-Handler, BEVOR er etwas loescht. Das Feld "programm"
    ist ein freies Textfeld - eine Auswahlliste in services.yaml waere eine
    dritte Wahrheit neben Tabelle und Ablage geworden und liefe bei jeder neuen
    Stellung auseinander. Der Preis dafuer ist der Tippfehler, und den faengt
    diese Funktion: ohne sie waere "Buntwaesche 4O" ein Aufruf, der gruen
    zurueckkommt und nichts tut.

    SIE PRUEFT DAS PROGRAMM, NICHT DAS GERAET. Fuer den Sonderwert "alle" gibt
    sie True zurueck, ohne den device_key anzusehen - sie kann es nicht, denn
    ein Geraet darf null Programme haben (Trockner 1 laeuft im Haus mit, ist
    aber bewusst nicht in foxplugs_devices). Wuerde sie "alle" gegen den
    Programmstamm pruefen, faele genau dieser zulaessige Fall durch.

    Den Geraeteschluessel prueft deshalb reset_verweigerungsgrund an der
    gespeicherten Zeile. Wer hier eine zweite Pruefung vermutet, sucht sie
    vergeblich - das ist Absicht und keine Luecke, aber es muss dastehen: der
    Operator hat am 02.09.2026 gemessen, dass ('switch.0000_trockner_22',
    'alle') hier True ergibt.
    """
    return programm == FOXPLUGS_RESET_ALLE or programm_id_fuer(device_key, programm) is not None


def _als_iso(zeitstempel: Any) -> str | None:
    """Einen Unix-Zeitstempel als ISO-Zeichenkette MIT Zeitzone, oder None.

    Fuer die Geraetekachel. Der Store haelt Zeitstempel als Zahl, das Attribut
    traegt daneben schon scheduled_start_utc/scheduled_end_utc als ISO - und
    zwei Zeitformate im selben Attribut sind die Sorte Unterschied, die man ein
    Jahr spaeter uebersieht. Der Wunsch kam vom Dashboard-Chat und ist richtig.

    None bleibt None: "noch nie ein Zyklus" ist eine Aussage, keine fehlende
    Zeit. Der SCHLUESSEL wird trotzdem gesetzt - die Karte muss "noch kein
    Lauf" von "alte FOXplugs-Version" unterscheiden koennen, und ein fehlendes
    Attribut sieht in JavaScript aus wie null.
    """
    zahl = _number(zeitstempel)
    if zahl is None:
        return None
    return datetime.fromtimestamp(zahl, tz=timezone.utc).isoformat()


def zyklus_zu_kurz(duration_s: float | None) -> bool:
    """Ob dieser Lauf zu kurz ist, um ein Lauf zu sein.

    STRIKT kleiner als MIN_CREDITED_CYCLE_MINUTES - genau die Grenze wird
    behalten. Das ist der Wortlaut der Betreiberentscheidung ("kleiner 10") und
    kein Rundungsdetail: das Grundig-Zeitprogramm 10 soll gerade noch durch.

    None heisst "keine Dauer bekannt" und ist NICHT zu kurz - dieser Fall wird
    an anderer Stelle als Abbruch behandelt (_switch_off_cycle_credit), und
    zwei Regeln fuer denselben Fall waeren eine zu viel.
    """
    if duration_s is None:
        return False
    return duration_s / 60.0 < MIN_CREDITED_CYCLE_MINUTES


def gewaehltes_programm(stored: dict[str, Any] | None, now_ts: float) -> str | None:
    """Die GUELTIGE Programmwahl dieses Geraets, oder None.

    None heisst durchgehend "Handlauf" - entweder wurde nie gewaehlt, oder die
    Wahl ist aelter als PROGRAM_SELECTION_TTL_HOURS, ohne dass ein Auftrag laeuft
    (_auftrag_laeuft, seit 11.09.2026). Beide Faelle: es wird nichts gelernt.

    Reine Funktion, kein Nebeneffekt - sie LOESCHT die abgelaufene Wahl nicht,
    sie ignoriert sie nur. Das Loeschen gehoert in den Tick, der ohnehin
    schreibt; eine Lesefunktion, die nebenbei aufraeumt, waere in Tests nicht
    mehr gefahrlos aufrufbar.

    Fehlt der Zeitstempel bei gesetzter Wahl, gilt sie als ABGELAUFEN und nicht
    als frisch. Das ist die vorsichtige Richtung: der Fall entsteht nur durch
    eine von Hand geschriebene Zeile oder einen halben Schreibvorgang, und
    "nicht lernen" ist dann besser als "unter irgendeinem Programm lernen".
    """
    stored = stored or {}
    programm_id = stored.get("selected_program_id") or None
    if not programm_id:
        return None
    gewaehlt_at = _number(stored.get("selected_program_at"))
    if gewaehlt_at is None:
        return None
    if (now_ts - gewaehlt_at) / 3600.0 >= PROGRAM_SELECTION_TTL_HOURS and not _auftrag_laeuft(stored):
        return None
    return str(programm_id)


def _credit_program_cycle(program_stored: dict[str, Any] | None, duration_s: float) -> dict[str, Any]:
    """Einen fertigen Lauf in die Zeile SEINES Programms einrechnen.

    Bewusst dieselbe Rechnung wie _credit_learning_cycle fuer die Geraetezeile:
    die letzten LEARNING_CYCLES_NEEDED Dauern, Mittelwert daraus, Bloecke
    aufgerundet. Wer eine der beiden aendert, muss die andere mitziehen - und
    genau darauf gibt es eine Zusicherung, weil zwei Rechenwege fuer dieselbe
    Groesse die Producer/Consumer-Drift dieses Projekts sind.

    UNTERSCHIED zur Geraetezeile, und er ist Absicht: hier wird NICHT bei fuenf
    Zyklen aufgehoert. Die Geraetezeile friert ein, weil sie den Zustand
    calibrating_learning verlaesst und nie wieder betritt (gemessen 02.09.2026:
    Trockner 2 steht seit dem fuenften Lauf auf 76,87 min, einem Wert, den
    keiner seiner fuenf Laeufe beschreibt). Eine Programmzeile hat keinen
    Zustand - sie rechnet mit jedem Lauf weiter, und das Fenster von fuenf
    haelt sie trotzdem aktuell.
    """
    zyklen = (_load_cycles((program_stored or {}).get("cycles_logged_json")) + [duration_s])[
        -LEARNING_CYCLES_NEEDED:
    ]
    gelernt_minuten = (sum(zyklen) / len(zyklen)) / 60.0
    return {
        "cycles_logged_json": json.dumps(zyklen),
        "learned_duration_minutes": gelernt_minuten,
        "learned_slots": max(1, math.ceil(gelernt_minuten / 15.0)),
    }


def reset_verweigerungsgrund(stored: dict[str, Any] | None) -> str | None:
    """Warum ein Zuruecksetzen JETZT nicht gehen darf - oder None, wenn es darf.

    Reine Entscheidung, kein Nebeneffekt; die Ablage prueft nichts selbst.

    Verweigert wird, solange FOXplugs die Dose dieses Geraets eingeschaltet hat.
    Das Zuruecksetzen stellt state auf "calibrating_standby" - waehrend eines
    Laufs hiesse das: die Dose bleibt an, die Laufzeitklammer (:2178) verliert
    ihren Bezugspunkt (powered_at ist geleert), und die Zyklusende-Erkennung
    faengt bei null an. Uebrig bliebe ein eingeschaltetes Geraet, auf das
    niemand mehr schaut - und ein Trockner blockiert dabei ueber
    PROFILE_WAITS_FOR_DRYER weiter beide Waschmaschinen.

    Zwei Bedingungen, absichtlich doppelt: der Zustand sagt, was die
    Zustandsmaschine glaubt, powered_at sagt, was sie GETAN hat. Beide koennen
    einzeln danebenliegen - powered_at ueberlebt einen Neustart, der Zustand
    einen verpassten Takt.

    KEIN force-Schalter. Das waere eine neue Faehigkeit, die niemand verlangt
    hat. Haengt ein Geraet wirklich, greift spaetestens nach
    RUN_HARD_LIMIT_MINUTES die Klammer, und die Dose laesst sich von Hand
    ausschalten.

    stored is None heisst "fuer diesen Schluessel gibt es keine Zeile" und wird
    ABGELEHNT. Bis zum 02.09.2026 abends stand hier "stored or {}", und None
    lief damit durch alle Tore: kein Zustand, kein powered_at, also kein Grund.
    Der Operator hat gemessen, was das kostet - ein Tippfehler im device_key
    zusammen mit programm="alle" ergab einen Aufruf, der GRUEN zurueckkam und
    NICHTS tat:

        ('switch.0000_trockner_22', 'alle')  ->  {'geraetezeilen': 0, ...}

    programm_bekannt faengt den Tippfehler nicht, weil "alle" der Sonderwert
    ist und ohne Blick auf das Geraet durchgeht. Und die Namen laden dazu ein:
    zwei Dosen, deren entity_ids sich nur in der Zahl der Nullen unterscheiden
    (vier und drei). Der Schaden waere kein Datenverlust, sondern ein falsches Bild - der
    Betreiber wartet wochenlang auf eine Neukalibrierung, die nie begonnen hat.

    Dass eine Zeile fehlt, ist ausserdem der einzige Fall, in dem
    zuruecksetzen ohnehin nichts bewirken kann. Gemessen am 02.09.2026:
    reset_device_learning meldet geraetezeilen=1, sobald eine Zeile existiert -
    auch wenn nichts gelernt war. Die 0 heisst also immer "diesen Schluessel
    gibt es nicht", und eine Ablehnung nimmt niemandem etwas weg.
    """
    if stored is None:
        return (
            "fuer diesen Geraeteschluessel gibt es keine gespeicherte Zeile"
            " - Schreibweise pruefen (die entity_id der Dose, Zeichen fuer Zeichen wie in HA)"
        )
    stored = stored or {}
    if str(stored.get("state") or "") == "running":
        return "das Geraet laeuft gerade (Zustand \"running\")"
    if stored.get("powered_at") is not None:
        return "FOXplugs hat die Dose dieses Geraets eingeschaltet (powered_at gesetzt)"
    return None



def _startup_grace_s(profile: str, *, voreinstellungen: dict[str, Any] | None) -> float:
    """Seconds an appliance of this profile may stay silent after power-on."""
    wert = klassenwert(profile, "anlauf_minuten", voreinstellungen)
    return (APPLIANCE_STARTUP_GRACE_MINUTES if wert is None else float(wert)) * 60.0


def _overrun_margin_minutes(stored: dict[str, Any] | None, profile: str, needed_slots: int = 0, *, voreinstellungen: dict[str, Any] | None) -> float:
    """Minutes to keep free at the end of a window beyond the planned block.

    The block is sized from `learned_slots`, which derives from the MEAN of the
    logged cycles - so roughly half of all real runs are longer than the block
    planned for them. Checking a deadline against the planned block alone would
    let a wash finish inside the quiet period about half the time.
    """
    overrun = min(_ueberhang_roh_minuten(stored, needed_slots), OVERRUN_MARGIN_MAX_MINUTES)
    return overrun + CYCLE_END_HOLD_MINUTES + _startup_grace_s(profile, voreinstellungen=voreinstellungen) / 60.0


def _ueberhang_roh_minuten(stored: dict[str, Any] | None, needed_slots: int = 0) -> float:
    """Der UNGEKAPPTE Ueberhang: laengster gemessener Lauf minus geplantem Block.

    Herausgezogen am 04.09.2026, damit die Zahl EINMAL im Modul steht. Zwei
    Leser: _overrun_margin_minutes deckelt sie auf OVERRUN_MARGIN_MAX_MINUTES,
    die Geraetezeile weist aus, WIE VIEL dieser Deckel abgeschnitten hat.
    Waeren es zwei Rechnungen, driftete die Anzeige von der Planung weg - genau
    die Producer/Consumer-Drift, gegen die es in dieser Datei schon eine
    Zusicherung gibt.
    """
    cycles = _load_cycles((stored or {}).get("cycles_logged_json"))
    mean_minutes = _number((stored or {}).get("learned_duration_minutes")) or 0.0
    # Budget against the block ACTUALLY being planned, not the learned mean:
    # with manual_duration_slots_override those are two different numbers, and
    # the quiet period has to cover the real run either way.
    block_minutes = max(needed_slots * 15.0, mean_minutes) if needed_slots else mean_minutes
    longest_minutes = (max(cycles) / 60.0) if cycles else mean_minutes
    return max(0.0, longest_minutes - block_minutes)


def laufklammer_minuten(stored: dict[str, Any] | None) -> float:
    """Die WIRKSAME Laufklammer dieses Geraets, in Minuten.

    Herausgezogen am 04.09.2026 aus dem running-Zweig, weil sie dort berechnet
    wurde, die Dose abschaltet und in KEINER Anzeige vorkam. Der Deckel
    RUN_HARD_LIMIT_MAX_MINUTES (Betreiber 03.09.2026) deckelte damit eine Zahl,
    die niemand ablesen konnte - eine Auslieferung waere nicht nachpruefbar
    gewesen. Zwei Leser, EINE Formel: der Zweig, der abschaltet, und die
    Geraetezeile, die es ausweist.
    """
    return min(
        RUN_HARD_LIMIT_MAX_MINUTES,
        max(
            RUN_HARD_LIMIT_MINUTES,
            2.0 * (_number((stored or {}).get("learned_duration_minutes")) or 0.0),
        ),
    )


def _window_floor(profile: str, anchor_local: datetime, *, voreinstellungen: dict[str, Any] | None) -> datetime:
    """Raise an anchor to the earliest time this profile may start that day."""
    quiet = ruhezeit(profile, voreinstellungen)
    # The morning half of the quiet period is a floor in its own right - it must
    # not silently depend on fruehestens_uhr happening to be later.
    for hour in (klassenwert(profile, "fruehestens_uhr", voreinstellungen), quiet[1] if quiet else None):
        if hour is None:
            continue
        floor_local = anchor_local.replace(hour=hour, minute=0, second=0, microsecond=0)
        if anchor_local < floor_local:
            anchor_local = floor_local
    return anchor_local


def _window_from_anchor(profile: str, anchor_local: datetime, hours: float, *, voreinstellungen: dict[str, Any] | None) -> tuple[datetime, datetime] | None:
    """One window candidate derived from a single local anchor."""
    anchor_local = _window_floor(profile, anchor_local, voreinstellungen=voreinstellungen)
    quiet = ruhezeit(profile, voreinstellungen)
    if quiet is not None:
        quiet_start_local = anchor_local.replace(hour=quiet[0], minute=0, second=0, microsecond=0)
        if anchor_local >= quiet_start_local:
            # Released after the quiet period began - roll the whole window to
            # the next morning rather than clipping it to nothing.
            anchor_local = _window_floor(
                profile, (anchor_local + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0), voreinstellungen=voreinstellungen
            )
    anchor_utc = dt_util.as_utc(anchor_local)
    # Add the duration in UTC, not on the wall clock: adding 6 h to an aware
    # local datetime across a DST boundary is 5 h of real time on 2026-03-29 and
    # 7 h on 2026-10-25. Only the hour BOUNDARIES belong in local time.
    end_utc = anchor_utc + timedelta(hours=hours)
    if quiet is not None:
        end_utc = min(
            end_utc, dt_util.as_utc(anchor_local.replace(hour=quiet[0], minute=0, second=0, microsecond=0))
        )
    if end_utc <= anchor_utc:
        return None
    return (anchor_utc, end_utc)


def _plan_window(
    profile: str,
    stored: dict[str, Any] | None,
    now: datetime,
    search_window_hours: float,
    *,
    needed_minutes: float = 0.0, voreinstellungen: dict[str, Any] | None,
) -> tuple[datetime, datetime, bool] | None:
    """The UTC window this appliance may be scheduled in, plus whether it had to
    be re-anchored because the original one is used up.

    Anchored on `armed_at` - when the appliance was loaded and released - so a
    machine released at 06:30 gets 08:00-12:00 rather than a window that slides
    forward with every tick. But a window is only real while a full run still
    FITS inside it. Once it is used up (late release, the dryer held the machine
    back, prices missing, the plan went stale), re-anchor on now, and if even
    that is clipped to nothing by the 22:00 stop, on the next morning. Without
    this "armed" is an absorbing state: the window can never expire, so it is
    recomputed unchanged forever and the laundry sits in the drum until a human
    presses Start.
    """
    hours = klassenwert(profile, "fenster_stunden", voreinstellungen)
    if hours is None:
        # Unchanged behaviour for profiles the operator did not put a rule on.
        return (now, now + timedelta(hours=max(1.0, search_window_hours)), False)
    armed_at = _number((stored or {}).get("armed_at"))
    now_local = dt_util.as_local(now)
    anchors = [
        dt_util.as_local(dt_util.utc_from_timestamp(armed_at)) if armed_at is not None else now_local,
        now_local,
        (now_local + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0),
    ]
    for stretched in (False, True):
        # The second pass only matters when the run is structurally longer than
        # the deadline (a long eco programme plus its margin). The four hours
        # are the operator's DEADLINE, the quiet period is the hard barrier -
        # so stretch the window onto the run rather than refuse the run for
        # good. _window_from_anchor still clips at 22:00, so this cannot
        # produce a night run FOR A PROFILE WITH A QUIET PERIOD.
        #
        # PRAEZISIERT 02.09.2026: hier stand der Satz ohne diese
        # Einschraenkung, und so gelesen ist er falsch. Die 22-Uhr-Klemme kommt
        # aus PROFILE_QUIET_HOURS, und die kennt EINZIG "washer" - genau wie
        # PROFILE_EARLIEST_HOUR. Der Geschirrspueler hat also weder Sperrzeit
        # noch fruehste Stunde; sein Fenster ist schlicht
        # [Freigabe, Freigabe + 6 h] und reicht bei abendlicher Freigabe in die
        # Nacht. GEMESSEN am 28.08.2026: Freigabe 19:10, Blockstart 23:30, Lauf
        # bis 00:36 - und 23:30 ist exakt Freigabe + 6 h - 25 min Marge -
        # 75 min Block, also der spaeteste Start, den das Fenster hergibt
        # (docs/foxplugs_befunde_2026-09-02.md, Abschnitt 10).
        # Fuer die Waschmaschine, um die es in diesem Absatz geht, stimmt der
        # Satz unveraendert. Folgenlos fuer den Geschirrspueler ist er nur
        # deshalb, weil dieser Streck-Durchgang erst ab rund 5 3/4 Stunden
        # Laufzeit ueberhaupt greift und er mit 100 Minuten weit darunter
        # liegt - NICHT, weil eine Klemme ihn finge. Beide Faelle stehen als
        # Zusicherung in tests/test_foxplugs_step.py.
        #
        # Without this pass "armed" is an absorbing state
        # again - the very thing the anchor cascade removes, one level down and
        # completely silent: from a learned mean of about 2 h 45 upwards, all
        # three anchors fail at once and the machine never runs automatically.
        # Plus one slot: a stretched window exactly as long as the run passes
        # the fit check below, but the block search can only start on
        # quarter-hour boundaries (solar_window.ceil_to_slot). Released at 09:07, the first usable
        # start is 09:15 and the block then ends eight minutes past the window.
        # The 22:00 clip is unaffected - it is applied after this addition, and
        # a clipped window simply fails the fit check.
        span_hours = max(hours, needed_minutes / 60.0 + 0.25) if stretched else hours
        for index, anchor_local in enumerate(anchors):
            window = _window_from_anchor(profile, anchor_local, span_hours, voreinstellungen=voreinstellungen)
            if window is None:
                continue
            # ">=", not ">": a run that fills its window exactly is allowed, it
            # just has to start in the window's first minute.
            if window[1] - timedelta(minutes=needed_minutes) >= max(now, window[0]):
                return (window[0], window[1], index > 0 or stretched)
    return None


def _run_would_break_quiet(
    profile: str, stored: dict[str, Any] | None, now: datetime, needed_slots: int, *, voreinstellungen: dict[str, Any] | None
) -> bool:
    """True if switching on NOW would still be running inside the quiet period.

    The planner budgets its margin against the PLANNED block start, but a plan
    may legally fire up to STALE_PLAN_MAX_MINUTES late - and those 30 minutes
    push the real end straight past 22:00. Anchor the check on the actual
    switch-on instead: the same lesson as powered_at.
    """
    quiet = ruhezeit(profile, voreinstellungen)
    if quiet is None:
        return False
    now_local = dt_util.as_local(now)
    stop_local = now_local.replace(hour=quiet[0], minute=0, second=0, microsecond=0)
    if now_local >= stop_local or now_local.hour < quiet[1]:
        return True
    run_end = now + timedelta(
        minutes=needed_slots * 15.0 + _overrun_margin_minutes(stored, profile, needed_slots, voreinstellungen=voreinstellungen)
    )
    return run_end > dt_util.as_utc(stop_local)


def _failed_start_count(stored: dict[str, Any] | None, now_ts: float) -> int:
    """Failed-start counter with time decay (see FAILED_START_DECAY_HOURS)."""
    last = _number((stored or {}).get("last_failed_start_at"))
    if last is None or (now_ts - last) / 3600.0 >= FAILED_START_DECAY_HOURS:
        return 0
    return int((stored or {}).get("failed_start_count") or 0)


def _in_retry_cooldown(stored: dict[str, Any] | None, now_ts: float) -> bool:
    """True while a just-failed device must not be re-planned immediately -
    without this the very same block wins the search again and the device
    retries into the identical failure."""
    last = _number((stored or {}).get("last_failed_start_at"))
    return last is not None and (now_ts - last) / 60.0 < FAILED_START_COOLDOWN_MINUTES


def _failed_start_update(stored: dict[str, Any] | None, now_ts: float) -> dict[str, Any]:
    """A start attempt produced no cycle - go back to "armed", not "idle".

    The old code set state="idle" here and with it threw away the one fact
    that mattered: the machine is loaded and its program is pressed. Nobody
    re-planned afterwards, which is why the dishwasher stood still for
    2 h 39 min on 2026-08-13 until a human started it by hand.
    """
    attempts = _failed_start_count(stored, now_ts) + 1
    return {
        "cycle_started_at": None,
        "below_baseline_since": None,
        "scheduled_start_utc": None,
        "scheduled_end_utc": None,
        "powered_at": None,
        "failed_start_count": attempts,
        "last_failed_start_at": now_ts,
        # armed_at is deliberately NOT touched: it is the release time - the
        # anchor of the operator's four-hour deadline - not a state timestamp.
        # Re-stamping it here would hand the machine a fresh window on every
        # failed start, and "within 4 hours" would quietly become 5 or 6. The
        # retry clock is last_failed_start_at (see _in_retry_cooldown).
        "state": _fehlstart_folgezustand(stored, attempts),  # 1b-2: nach "Jetzt" idle (Dateiende)
        "_failed_attempts": attempts,
    }


def startversuch_anzeige(stored: dict[str, Any] | None, now_ts: float) -> dict[str, Any]:
    """Die drei Anzeigefelder zum Anlaufwaechter - reine Funktion, kein Steuerpfad.

    Anlass (Dashboard-Chat, 03.09.2026): am selben Tag stand die Spuelmaschine
    von 10:45:13 bis 11:05:21 unter Strom, ohne dass ein Zyklus begann - der
    Betreiber hatte das Programm gewaehlt, an der Maschine aber nicht auf Start
    gedrueckt. Der Anlaufwaechter (:2823) hat korrekt nach der
    dishwasher-Karenz von 20,0 min abgeschaltet und das Geraet wieder armiert.
    NUR: davon war nach aussen nichts zu sehen. failed_start_count und
    last_failed_start_at wurden nirgends veroeffentlicht, die Karte konnte also
    "Dose an, kein Lauf" anzeigen, aber nicht "Startversuch gescheitert, naechster
    ab HH:MM". Ein Solarblock verstrich, und niemand erfuhr, warum.

    Gemeldet wird der ZERFALLENE Zaehler aus _failed_start_count, nicht die rohe
    Spalte: nach FAILED_START_DECAY_HOURS behandelt das Modul einen alten
    Fehlversuch selbst als nicht geschehen. Wer die rohe Spalte anzeigte, wuerde
    eine Zahl zeigen, nach der das Modul nicht mehr handelt.

    naechster_versuch_ab ist None, sobald die Sperre abgelaufen ist - dann gibt
    es keinen Zeitpunkt mehr, auf den zu warten waere, und eine stehende Uhrzeit
    waere eine Behauptung ueber die Zukunft, die niemand einloest.
    """
    versuche = _failed_start_count(stored, now_ts)
    letzter = _number((stored or {}).get("last_failed_start_at"))
    if letzter is None or versuche <= 0:
        return {
            "startversuche": 0,
            "letzter_startversuch": None,
            "naechster_versuch_ab": None,
        }
    frei_ab = letzter + FAILED_START_COOLDOWN_MINUTES * 60.0
    return {
        "startversuche": versuche,
        "letzter_startversuch": _als_iso(letzter),
        "naechster_versuch_ab": _als_iso(frei_ab) if now_ts < frei_ab else None,
    }


def grundlast_anzeige(stored: dict[str, Any] | None, now_ts: float) -> dict[str, Any]:
    """Der Fortschritt der Grundlastmessung - reine Funktion, kein Steuerpfad.

    Anlass 04.09.2026: Waschmaschine 1 lief 22 Minuten mit sauberen 40 bis 323 W
    und wurde NICHT gebucht. Der Grund war nicht die Erkennungsschwelle - die
    liegt bei 40 W und war achtfach uebertroffen - sondern der Zustand: nach dem
    Zuruecksetzen war die Dose 18 Stunden aus, die Grundlastmessung konnte nicht
    anfangen, und eine Minute nach dem Einschalten begann der Waschgang. Jede
    Schwankung ueber STANDBY_FLAT_BAND_W setzt die Strecke zurueck, also lief sie
    erst NACH dem Waschgang durch.

    Sichtbar war davon nichts. Auf der Kachel stand "Lernt noch, 0 Zyklen
    gesammelt" - der Operator und der Karten-Chat haben das fuer eine normale
    Anlaufphase gehalten, und der Betreiber hat dasselbe Bild angesehen, ohne
    dass jemand die Zeile aufgriff. Neunter Fall desselben Musters an einem
    Abend: gerechnet, gespeichert, nie ausgewiesen.

    Alle drei Felder sind None, sobald keine Strecke laeuft - dann gibt es
    nichts zu zeigen, und eine stehende Zahl waere eine Behauptung.
    """
    seit = _number((stored or {}).get("standby_tracking_started_at"))
    if seit is None:
        return {
            "grundlast_misst_seit": None,
            "grundlast_spanne_w": None,
            "grundlast_noch_min": None,
        }
    min_w = _number((stored or {}).get("standby_min_w"))
    max_w = _number((stored or {}).get("standby_max_w"))
    rest = STANDBY_TRACKING_MINUTES - (now_ts - seit) / 60.0
    return {
        "grundlast_misst_seit": _als_iso(seit),
        "grundlast_spanne_w": (
            round(max_w - min_w, 1) if min_w is not None and max_w is not None else None
        ),
        "grundlast_noch_min": round(max(0.0, rest), 1),
    }


def _gelernte_spanne(cycles_json: Any) -> dict[str, Any]:
    """Kuerzester und laengster gemessener Lauf eines Programms, in Minuten.

    Reine Funktion, nur Anzeige. Beide None, solange nichts gelaufen ist.
    Begruendung am Verwendungsort.
    """
    zyklen = _load_cycles(cycles_json)
    if not zyklen:
        return {"gelernt_von_min": None, "gelernt_bis_min": None}
    return {
        "gelernt_von_min": round(min(zyklen) / 60.0, 1),
        "gelernt_bis_min": round(max(zyklen) / 60.0, 1),
    }


def _parse_foxplugs_devices(raw: str | None, liegen: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Parse the FOXplugs device list JSON blob into validated device dicts.

    Same JSON-blob-of-a-list pattern as _parse_foxdure_devices in
    ha_foxdure.py - an unbounded, user-managed device list rather than a
    fixed number of settings keys. Malformed/partial entries are dropped
    silently.

    Stufe 3b: ein vollstaendiger Eintrag ohne eine der drei Klassen (FOXPLUGS_PROFILES) bleibt ebenfalls liegen; mit
    `liegen` bekommt der Aufrufer ihn (name, switch_entity_id, profile) zum Melden. Stufe 3e: gueltige eigene Werte stehen
    unter "voreinstellungen", ungueltige als Saetze unter "voreinstellungen_fehler" (es gilt dann die Klasse). Stufe 4e: ein
    device_key des Eintrags (ohne Rand) steht auch im Geraet und im liegengelassenen, damit device_key_for ihn findet und
    orphan_device_keys die Zeilen eines umgezogenen Geraets nicht als Waisen nimmt.
    """
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    devices: list[dict[str, Any]] = []
    for entry in data:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()
        switch_entity_id = str(entry.get("switch_entity_id") or "").strip()
        power_entity_id = str(entry.get("power_entity_id") or "").strip()
        if not name or not switch_entity_id or not power_entity_id:
            continue
        manual_duration_slots_override = _number(entry.get("manual_duration_slots_override"))
        # Stufe 4e, dritter Teil (16.12.2026, Ablage je Geraet): der feste Schluessel des Geraets, nach dem die Ablage geht
        # (device_key_for); er bleibt, wenn das Geraet auf eine andere Dose umzieht. Ohne ihn (bisherige Listen, set_foxplugs) gilt
        # die Dose wie bisher.
        schluessel = entry.get("device_key")
        schluessel = {"device_key": schluessel.strip()} if isinstance(schluessel, str) and schluessel.strip() else {}
        # Die Klasse waehlt das Bild und den Zweig der Zustandsmaschine. Ohne eine der drei bleibt das Geraet liegen
        # (Stufe 3b), statt still als Dauerlaeufer zu laufen.
        profile = str(entry.get("profile") or "").strip()
        if profile not in FOXPLUGS_PROFILES:
            if liegen is not None:
                liegen.append({"name": name, "switch_entity_id": switch_entity_id, "profile": profile, **schluessel})
            continue
        geraet = (
            {
                "name": name,
                "switch_entity_id": switch_entity_id,
                "power_entity_id": power_entity_id,
                "manual_duration_slots_override": (
                    int(manual_duration_slots_override) if manual_duration_slots_override else None
                ),
                "profile": profile,
                "nur_jetzt": _bool_value(entry.get("nur_jetzt")) is True,
                **schluessel,
            }
        )
        # Stufe 3e: die eigenen Werte des Geraets (voreinstellungen_pruefen). Ganz oder gar nicht: mit einem Fehler gilt die
        # Klasse, und der Eintrag traegt die Saetze (der Takt meldet sie einmal ins Log, set_foxplugs weist sie ab).
        eigen, fehler = voreinstellungen_pruefen(profile, entry.get("voreinstellungen"))
        if fehler:
            geraet["voreinstellungen_fehler"] = fehler
        elif eigen:
            geraet["voreinstellungen"] = eigen
        devices.append(geraet)
    return devices


def orphan_device_keys(stored_keys: list[str], devices: list[dict[str, Any]]) -> list[str]:
    """Welche Zustandszeilen zu keinem konfigurierten Geraet mehr gehoeren.

    Aufgabe #245, Schritt 2. Eigene reine Funktion und nicht drei Zeilen im
    Tick, weil hier genau ein Fehler moeglich ist, der richtig weh tut - und
    der gehoert unter Test, nicht unter Home Assistant.

    DIE LEERE GERAETELISTE IST DER GEFAEHRLICHE FALL, nicht die volle: ein
    Tick mit noch nicht geladener oder kurzzeitig leerer Konfiguration wuerde
    sonst JEDE Zeile als Waise einstufen - und damit jede gelernte
    Programmdauer, jede Standby-Basislinie und jeden Kalibrierfortschritt des
    ganzen Haushalts loeschen, unwiederbringlich. Es wird deshalb gar nicht
    aufgeraeumt, solange kein einziges Geraet konfiguriert ist. Das kostet
    hoechstens, dass die letzten Zeilen stehen bleiben, wenn der Betreiber
    FOXplugs komplett leerraeumt - der Preis ist richtig herum.

    Der Schluessel kommt aus device_key_for, derselben Funktion, die ihn beim
    Schreiben bildet. Ihn hier ein zweites Mal aus dem Rohfeld abzuleiten
    (und dabei etwa zu strippen) waere der Producer/Consumer-Drift, an dem in
    diesem Projekt schon mehrere Bugs hingen - mit dem schlimmstmoeglichen
    Ergebnis: die Zeile eines LEBENDEN Geraets als Waise einzustufen.

    Ein per device_enabled abgeschaltetes Geraet steht weiterhin in der
    Konfiguration und ist damit KEINE Waise - es soll sein Gelerntes behalten.
    Seit Stufe 3b gilt das auch fuer ein liegengelassenes Geraet (keine der drei
    Klassen): der Takt reicht es mit herein.
    """
    configured = {key for key in (device_key_for(device) for device in devices) if key}
    if not configured:
        return []
    return [key for key in stored_keys if key not in configured]


def device_key_for(device: dict[str, Any]) -> str | None:
    """A device's stable identity - unlike FOXdure, FOXplugs has exactly one
    hardware source (a Shelly switch entity), so its own entity_id is a
    stable key with no dual-mode migration needed.

    Stufe 4e, dritter Teil (16.12.2026, Ablage je Geraet): der feste
    Schluessel aus FOXdevs Liste (device_key, aus der Kennung des Teils
    "Geraet"), sonst wie bisher die Dose. Geschaltet wird immer
    device["switch_entity_id"], nie der Schluessel: nach einem Umzug nennt
    er die alte Dose.
    """
    return device.get("device_key") or device.get("switch_entity_id") or None


def _load_cycles(raw: Any) -> list[float]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [float(item) for item in data if isinstance(item, (int, float))]


def _cycle_start_threshold_w(baseline_w: float) -> float:
    return max(baseline_w + CYCLE_START_MARGIN_W, CYCLE_START_MIN_ABSOLUTE_W)


def _arm_cutoff_threshold_w(baseline_w: float) -> float:
    return max(baseline_w + ARM_CUTOFF_MARGIN_W, ARM_CUTOFF_MIN_ABSOLUTE_W)


# _select_cheapest_contiguous_block - die Preisvariante der Blockwahl - ist am
# 21.08.2026 mit #255 B) ersatzlos entfallen. #188 hatte ihr die Zyklusgeraete
# abgenommen, der Pumpen-Zweig war ihr letzter Aufrufer. Ihre zwei
# dokumentierten Lehren leben weiter, ohne dass der tote Code sie tragen muss:
# der strukturelle Zusammenhangstest steckt jetzt in _select_best_solar_block
# (dort gegen die PROGNOSEreihe statt gegen die Preisreihe), und das Verbot
# rueckdatierter Blockstarts - Ursache des 43-Sekunden-Abbruchs der
# Spuelmaschine am 13.08.2026, weil der Anlauf-Waechter scheduled_start_utc als
# UHR liest - steckt in solar_window.ceil_to_slot, das nie abrundet.


def _daylight_min_kwh(needed_slots: int) -> float:
    """Ab dieser Blocksumme gilt ein Block als "in der Sonne" - abgeleitet aus
    der RATE SOLAR_BLOCK_DAYLIGHT_MIN_KW, damit die Schwelle fuer jedes
    Programm dasselbe Wetter bedeutet. Genau EINE Quelle fuer diese Zahl: die
    Blockwahl und der Aufrufer, der Tag- von Nachtregel trennt, muessen
    dieselbe Antwort bekommen."""
    return max(0, int(needed_slots)) * SLOT_HOURS * SOLAR_BLOCK_DAYLIGHT_MIN_KW


def _block_tie_kwh(needed_slots: int) -> float:
    """Toleranz, unterhalb derer zwei Bloecke als gleich gut gelten."""
    return max(0, int(needed_slots)) * SLOT_HOURS * SOLAR_BLOCK_TIE_KW


def _expected_run_kwh(profile: str, needed_slots: int, stored: dict[str, Any] | None = None) -> float:
    """Voraussichtliche Energie EINES Laufs, in kWh.

    Nur die Nachtregel braucht diese Zahl (wie viel Reserve ein Nachtlauf
    ausgibt und wieviel der Folgetag nachfuellen muesste) - die Tagesbewertung
    kommt ohne sie aus, weil sie Bloecke nach frei verfuegbarer Solarenergie
    rangiert und dafuer keine Geraeteleistung braucht.

    Bevorzugt den GEMESSENEN Wert (learned_cycle_kwh, siehe
    _accumulate_cycle_energy/_credit_cycle_energy). Erst solange noch kein
    vollstaendiger Lauf beobachtet wurde, greift die Schaetzung aus
    leistung_kw der Klasse (KLASSEN). Der Wert wandert als expected_run_kwh in die
    Geraetezeile und bleibt damit gegen die Wirklichkeit pruefbar.
    """
    learned = _number((stored or {}).get("learned_cycle_kwh"))
    if learned is not None and learned > 0.0:
        return learned
    power_kw = klassenwert(profile, "leistung_kw", None) or DEFAULT_RUN_POWER_KW
    return max(0, int(needed_slots)) * SLOT_HOURS * power_kw


def _accumulate_cycle_energy(
    stored: dict[str, Any] | None, now_ts: float, power_w: float | None, *, anker: float | None = None
) -> dict[str, Any]:
    """Energie des laufenden Zyklus fortschreiben (Wh), rein additiv.

    Aendert KEINE Entscheidung - der Aufrufer legt das Ergebnis nur zusaetzlich
    in seinen result-Dict. Das ist Absicht: der "running"-Zweig ist der
    heikelste Teil dieser Zustandsmaschine (Anlaufwaechter, Laufzeitklammer,
    Zyklusende-Erkennung), und ein Zaehler darf dort nichts anfassen.

    Die Zuordnung zum Lauf haengt an powered_at - dem Moment, in dem FOXplugs
    die Dose eingeschaltet hat. Ist der letzte Messzeitpunkt AELTER als das,
    gehoert der bisherige Zaehlerstand zu einem frueheren Lauf und faengt bei
    null an. Damit kann kein Rest aus einem alten Lauf in den naechsten
    lecken, ohne dass irgendein Zweig ans Zuruecksetzen denken muss.

    #192: dieselbe Klammer traegt jetzt auch die SPITZE dieses Laufs
    (cycle_peak_power_w). Sie steht hier und nicht in einem eigenen Zweig, weil
    genau diese Funktion schon die zwei Dinge kennt, die dafuer noetig sind -
    den aktuellen Messwert und die Zugehoerigkeit zum laufenden Lauf. Gelernt
    wird daraus erst am Laufende (_credit_cycle_energy), nach derselben
    Plausibilitaetspruefung wie die Energie.

    anker (A, 23.09.2026) ERSETZT powered_at als Nullpunkt - fuer den Handlauf,
    in dem powered_at None ist (FOXplugs hat dort nie geschaltet; an allen vier
    Geraeten der Anlage gemessen). Ohne ihn griffe die Ruecksetzklammer nie, und
    der Zaehlerstand eines frueheren FOXplugs-Laufs liefe in den Handlauf hinein.
    Ohne anker Zeichen fuer Zeichen wie davor.
    """
    powered_at = anker if anker is not None else _number((stored or {}).get("powered_at"))
    last = _number((stored or {}).get("energy_sample_at"))
    accumulated_wh = _number((stored or {}).get("cycle_energy_wh")) or 0.0
    peak_w = _number((stored or {}).get("cycle_peak_power_w")) or 0.0
    if powered_at is not None and (last is None or last < powered_at):
        accumulated_wh = 0.0
        peak_w = 0.0
        last = powered_at
    if power_w is None or last is None:
        # Messwert fehlt (Shelly kurz unavailable): Uhr weiterstellen, aber
        # nichts dazurechnen - geraten wird hier nicht.
        return {
            "energy_sample_at": now_ts,
            "cycle_energy_wh": round(accumulated_wh, 3),
            "cycle_peak_power_w": round(peak_w, 1) if peak_w > 0.0 else None,
        }
    gap_s = min(max(0.0, now_ts - last), ENERGY_SAMPLE_MAX_GAP_S)
    sample_w = min(max(0.0, power_w), ENERGY_SAMPLE_MAX_W)
    return {
        "energy_sample_at": now_ts,
        "cycle_energy_wh": round(accumulated_wh + sample_w * gap_s / 3600.0, 3),
        # Dieselbe Klemme wie beim Energiezaehler: ein Messwert oberhalb von
        # ENERGY_SAMPLE_MAX_W ist Sensorunsinn und darf sich nicht als
        # "Anlaufspitze" festsetzen - der gelernte Wert sinkt nie wieder.
        "cycle_peak_power_w": round(max(peak_w, sample_w), 1),
    }


def _credit_cycle_energy(stored: dict[str, Any] | None, duration_s: float | None) -> dict[str, Any]:
    """Einen fertigen Lauf in learned_cycle_kwh einrechnen und den Zaehler
    leeren.

    Gelernt wird nur, was plausibel ist: die mittlere Leistung ueber die
    gemessene Laufdauer muss zwischen CYCLE_ENERGY_MIN_MEAN_KW und
    CYCLE_ENERGY_MAX_MEAN_KW liegen. Darunter hat die Messung offensichtlich
    brachgelegen (Messluecken, toter Leistungssensor), darueber war es keine
    Haushaltsmaschine an einer Schuko-Dose. Ein verworfener Lauf laesst den
    bisherigen Lernwert unveraendert stehen - lieber der alte Wert als ein
    kaputter.

    #192: derselbe Anlass traegt die Anlaufspitze nach - learned_peak_power_w
    ist das MAXIMUM ueber die beobachteten Laeufe, kein gleitender Mittelwert
    wie die Energie. Der Unterschied ist Absicht: die Energie beschreibt einen
    typischen Lauf, die Spitze beschreibt, was das Geraet KANN. Eine Kochwaesche
    zieht mehr als ein Kurzprogramm, und die Flotte muss den schlimmeren Fall
    tragen - ein Mittelwert wuerde die Decke genau dann zu klein ansetzen, wenn
    es darauf ankommt. Deshalb sinkt der Wert auch nie wieder von selbst;
    gegen einen einzelnen Ausreisser stehen die Klemme in
    _accumulate_cycle_energy und dieselbe Plausibilitaetspruefung wie oben.
    """
    reset: dict[str, Any] = {
        "cycle_energy_wh": None,
        "energy_sample_at": None,
        "cycle_peak_power_w": None,
    }
    accumulated_wh = _number((stored or {}).get("cycle_energy_wh"))
    if accumulated_wh is None or duration_s is None or duration_s <= 0:
        return reset
    # Dieselbe Grenze wie bei der Dauer. Ohne sie waere ein Bruchstueck von der
    # Dauerliste ausgeschlossen, ginge aber weiter in den Energiewert ein - und
    # der speist die Solarplanung (_erwarteter_lauf_kwh). Zwei Toren fuer
    # denselben Lauf muessen dasselbe sagen.
    if zyklus_zu_kurz(duration_s):
        return reset
    kwh = accumulated_wh / 1000.0
    mean_kw = kwh / (duration_s / 3600.0)
    if not (CYCLE_ENERGY_MIN_MEAN_KW <= mean_kw <= CYCLE_ENERGY_MAX_MEAN_KW):
        return reset
    previous = _number((stored or {}).get("learned_cycle_kwh"))
    learned = kwh if previous is None else previous + CYCLE_ENERGY_LEARN_WEIGHT * (kwh - previous)
    credited: dict[str, Any] = {**reset, "learned_cycle_kwh": round(learned, 3), "_lauf_kwh": round(kwh, 3)}
    cycle_peak_w = _number((stored or {}).get("cycle_peak_power_w"))
    previous_peak_w = _number((stored or {}).get("learned_peak_power_w"))
    if cycle_peak_w is not None and cycle_peak_w > 0.0:
        credited.update(learned_peak_power_w=round(max(cycle_peak_w, previous_peak_w or 0.0), 1), _lauf_spitze_w=cycle_peak_w)
    return credited


def _fleet_power_check(
    *,
    peak_w: float | None,
    fleet_ceiling_w: float | None,
    at_utc: datetime,
    solar_kwh_by_hour_utc: dict[datetime, float] | None,
    solar_forecast_days: frozenset[str] | set[str] | None,
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None,
    tolerance_w: float = 0.0,
) -> dict[str, Any] | None:
    """Traegt die Speicherflotte die Anlaufspitze dieses Geraets zu diesem
    Zeitpunkt? (#192) SEIT 16.09.2026 NUR NOCH AUSKUNFT: "short" haelt nichts an.

    Rueckgabe ist ein kleines Dict mit der ganzen Rechnung (es wandert als
    plan_detail["fleet"] in die Geraetezeile, damit sie nachrechenbar ist
    statt nur behauptet) - oder None, wenn die Frage mit den
    vorliegenden Daten gar nicht zu beantworten ist.

    NONE HIESS "NICHT BLOCKIEREN" (bis 16.09.2026). Das war die zweite Abnahmebedingung
    der Aufgabe und dieselbe Regel wie bei fehlender Prognose ("no price, no
    reason to wait"): ein Waeschestueck darf nicht liegenbleiben, weil ein
    Sensor stumm ist. Unbekannt sind zwei Dinge - die Anlaufspitze (noch kein
    vollstaendiger Lauf beobachtet) und der Flottenzustand (FOXdure noch nicht
    gelaufen, Sensor weg, Attribut leer).

    DIE RECHNUNG. Die Decke kommt fertig aus FOXdure (fleet_discharge_ceiling_w
    auf der Zusammenfassung: Summe der Hardware-Abgabeleistung aller
    ONLINE-Geraete UEBER ihrem Entladeboden). Was sie tragen muss, ist NICHT
    die Anlaufspitze allein:

        Bedarf = Anlaufspitze + erwartete Hauslast - erwartete Erzeugung

    Die Hauslast gehoert dazu, weil die Frage "laeuft das Geraet netzfrei"
    lautet und der Rest des Hauses aus derselben Flotte trinkt. Die Erzeugung
    gehoert abgezogen, weil ein nach Solardeckung gewaehlter Block (#188) genau
    deshalb gewaehlt wurde: mittags traegt die SONNE den Lauf, nicht der
    Speicher. Ohne diesen Abzug wuerde die Pruefung ausgerechnet die sonnigen
    Bloecke sperren (2323 W Spitze + 500 W Haus liegen ueber der vollen
    Flottendecke von 2800 W) und damit die Fensterwahl aushebeln, die sie
    schuetzen soll. Im Dunkeln ist die Erzeugung 0 und der volle Betrag bleibt
    stehen - genau die fuenf gescheiterten Laeufe der Machbarkeitsmessung.

    Fehlt die Hauslast, wird ohne sie gerechnet (bestehendes Muster, siehe
    house_data_known in _step_device); fehlt die Prognose, wird ohne Erzeugung
    gerechnet - beides die konservative Richtung, aber keines von beiden macht
    die Aussage unmoeglich, deshalb fuehrt keines auf None.

    tolerance_w wird der DECKE zugeschlagen, nicht dem Bedarf: die Planung
    rechnet mit 0, _fires_into_short_fleet mit FLEET_FIRE_TOLERANCE_W. Warum in
    dieser Richtung, steht bei der Konstanten.
    """
    if peak_w is None or peak_w <= 0.0 or fleet_ceiling_w is None:
        return None
    house_kw = house_rate_kw(house_profile_kw, fallback_house_kw, at_utc)
    solar_kwh = slot_solar_kwh(solar_kwh_by_hour_utc or {}, solar_forecast_days, at_utc)
    house_w = (house_kw or 0.0) * 1000.0
    solar_w = (solar_kwh / SLOT_HOURS * 1000.0) if solar_kwh is not None else 0.0
    need_w = max(0.0, peak_w + house_w - solar_w)
    return {
        "peak_w": round(peak_w, 0),
        "house_w": round(house_w, 0),
        "solar_w": round(solar_w, 0),
        "need_w": round(need_w, 0),
        "ceiling_w": round(fleet_ceiling_w, 0),
        "tolerance_w": round(tolerance_w, 0),
        "short": fleet_ceiling_w + tolerance_w < need_w,
    }


def _fires_into_short_fleet(
    *,
    stored: dict[str, Any] | None,
    now: datetime,
    fleet_ceiling_w: float | None,
    solar_kwh_by_hour_utc: dict[datetime, float] | None,
    solar_forecast_days: frozenset[str] | set[str] | None,
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None,
) -> bool:
    """Die Flottenpruefung im Moment des Einschaltens (#192) - SEIT 16.09.2026 OHNE AUFRUFER IM MODUL.

    Bis zur Betreiberentscheidung 16.09.2026 (reicht die Sonne nicht und sind die Speicher leer,
    darf der Strom aus dem Netz kommen) hielt der "scheduled"-Zweig einen Block damit
    zurueck; ein Block aus einer FRIST (FLEET_CHECK_DEADLINE_NOTES) war davon ausgenommen. Der Aufruf ist weg,
    die Rechnung bleibt als reine Funktion stehen: sie ist die Beschreibung dessen, was bis dahin zuendete, und der
    Rueckweg waere wieder EIN Aufruf. Ein Syntaxbaum-Riegel in tests/test_foxplugs_step.py haelt fest, dass
    _step_device sie nicht ruft. Woher die Notiz kam: plan_note ist seit #188 eine echte Store-Spalte und
    ueberlebt damit den planenden Tick.
    Kein Anhalten heisst nicht "egal wann": Sonnenfenster, Wartefrist und Nachtregel planen unveraendert.
    """
    if str((stored or {}).get("plan_note") or "") in FLEET_CHECK_DEADLINE_NOTES:
        return False
    fleet = _fleet_power_check(
        peak_w=_number((stored or {}).get("learned_peak_power_w")),
        fleet_ceiling_w=fleet_ceiling_w,
        at_utc=now,
        solar_kwh_by_hour_utc=solar_kwh_by_hour_utc,
        solar_forecast_days=solar_forecast_days,
        house_profile_kw=house_profile_kw,
        fallback_house_kw=fallback_house_kw,
        tolerance_w=FLEET_FIRE_TOLERANCE_W,
    )
    return fleet is not None and bool(fleet["short"])


def _select_best_solar_block(
    now: datetime,
    needed_slots: int,
    *,
    search_window_end: datetime,
    solar_kwh_by_hour_utc: dict[datetime, float],
    forecast_days_local: frozenset[str] | set[str] | None,
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None,
) -> tuple[datetime, datetime, float] | None:
    """Der zusammenhaengende Block aus `needed_slots` Viertelstunden mit der
    groessten erwarteten DIREKTEN Solardeckung, fruehestens `now`, spaetestens
    endend zu `search_window_end`.

    Loest die Preisbewertung ab - fuer Wasch-/Spuel-/Trockenprogramme mit
    #188 (von #255 B) bis Stufe 3b auch fuer die Pumpe). Der Grund steht in der
    Konstantengruppe oben: tagsueber in der Sonne laufen kostet nichts, der
    Speicher-Umweg kostet gemessen ein Achtel, und ein Nachtlauf ohne
    Nachfuellen kostet den vollen Arbeitspreis.

    Bewertet wird pro Slot `Prognose - Hauslast`, also die Energie, die das
    Geraet WIRKLICH direkt bekommen kann - nicht die reine Erzeugung. Eine
    Stunde mit 1,5 kWh Prognose und 1,4 kWh Hauslast ist kein guter Block.

    Es wird bewusst NICHT auf die Aufnahmefaehigkeit des Geraets gedeckelt:
    FOXplugs kennt keine gelernte Laufleistung, und eine erfundene Konstante
    wuerde ueber den dann entstehenden Gleichstand entscheiden - lieber der
    Block mit dem meisten freien Strom, der traegt auch einen Prognosefehler.

    Das Slotraster wird hier SELBST erzeugt und nicht mehr aus der Preisreihe
    abgeleitet (dieselbe Entkopplung wie in FOXevvc #249) - die Entscheidung
    hat mit dem Boersenpreis nichts mehr zu tun und darf nicht an einer
    SMARD-Stoerung haengen. Die Zusammenhangspruefung bleibt und ist jetzt eine
    Pruefung auf die PROGNOSEreihe: ein Slot ohne verwertbare Prognose faellt
    aus der Kandidatenliste, und der strukturelle 15-Minuten-Abstandstest
    zerreisst jeden Block, der ueber diese Luecke hinweggehen wuerde. Ein
    Maschinenlauf kann nicht pausieren, und eine Datenluecke darf nicht
    stillschweigend ueberbrueckt werden.

    Rueckgabe (block_start_utc, block_end_utc, erwartete_direkte_deckung_kwh)
    oder None, wenn im Suchbereich kein vollstaendiger, durchgehend
    bewertbarer Block liegt. None heisst ausdruecklich NICHT "kein Fenster" -
    der Aufrufer faellt darauf auf sein bekanntes Verhalten zurueck.
    """
    if needed_slots <= 0:
        return None
    candidates: list[tuple[datetime, float]] = []
    cursor = ceil_to_slot(now)
    # Harte Obergrenze gegen jede denkbare Endlosschleife: mehr Viertelstunden
    # als in den Suchbereich passen, plus Reserve.
    max_slots = int((search_window_end - cursor).total_seconds() // (15 * 60)) + 2
    for _ in range(max(0, max_slots)):
        if cursor >= search_window_end:
            break
        covered = slot_direct_solar_kwh(
            solar_kwh_by_hour_utc, forecast_days_local, house_profile_kw, fallback_house_kw, cursor
        )
        if covered is not None:
            candidates.append((cursor, covered))
        cursor = cursor + timedelta(minutes=15)
    if len(candidates) < needed_slots:
        return None
    blocks: list[tuple[datetime, datetime, float]] = []
    for i in range(len(candidates) - needed_slots + 1):
        window = candidates[i : i + needed_slots]
        window_start = window[0][0]
        if window_start < now:
            continue
        contiguous = all(
            window[j][0] + timedelta(minutes=15) == window[j + 1][0] for j in range(len(window) - 1)
        )
        if not contiguous:
            continue
        window_end = window[-1][0] + timedelta(minutes=15)
        if window_end > search_window_end:
            continue
        blocks.append((window_start, window_end, sum(covered for _, covered in window)))
    if not blocks:
        return None
    # Erst das Maximum, DANN die Gleichstandsregel. Ein fortlaufender Vergleich
    # gegen "der bisher beste plus Toleranz" haette sich Kandidat fuer Kandidat
    # um je eine Toleranz nach unten durchhangeln koennen.
    best_kwh = max(covered for _, _, covered in blocks)
    near_best = [block for block in blocks if block[2] >= best_kwh - _block_tie_kwh(needed_slots)]
    if best_kwh >= _daylight_min_kwh(needed_slots):
        # Der zurueckgegebene Block muss die Tagschwelle SELBST halten, nicht
        # nur der Beste im Feld: der Aufrufer prueft dieselbe Schwelle noch
        # einmal, um Tag- von Nachtregel zu trennen. Ohne diesen Filter koennte
        # bei best_kwh = 0,12 ein gleichwertiger Block mit 0,08 gewinnen - und
        # der Aufrufer wuerde ihn dann als "dunkel" behandeln, obwohl hier die
        # Tag-Gleichstandsregel gegriffen hat. Zwei Stellen, dieselbe Schwelle,
        # verschiedene Antwort.
        near_best = [block for block in near_best if block[2] >= _daylight_min_kwh(needed_slots)]
        # Bei praktisch gleicher Deckung gewinnt der SPAETERE Block. Das ist
        # kein Geschmack, sondern im Backtest ueber die 14 Tage vom 07. bis
        # 20.08.2026 gemessen: der spaetere Block faengt 0,5-0,7 ct/Tag mehr
        # ein, ohne in einem einzigen Fall schlechter zu sein. Der Grund ist
        # die Beobachtung des Betreibers selbst - nicht die Erzeugung
        # entscheidet ueber die Einspeisung, sondern der PLATZ: vormittags
        # laedt die Flotte und schluckt jeden Ueberschuss, erst wenn sie voll
        # ist geht wirklich etwas ins Netz. Die Erzeugungsspitze und die
        # Einspeisespitze sind nicht dieselbe Stunde.
        return near_best[-1]
    # Im Dunkeln gibt es dieses Argument nicht - dort gewinnt der fruehere
    # Block (gemessen ebenfalls: abends kostete "spaeter" 0,45 ct/Tag), und die
    # Waesche soll nicht ohne Gegenwert warten.
    return near_best[0]


def _night_shift_check(
    day_balance: Any, run_kwh: float, next_day_surplus_kwh: float | None, next_day_local: str | None
) -> dict[str, Any]:
    """Die ZWEI Bedingungen fuer einen Lauf im Dunkeln - getrennt, nicht
    zu einer Zahl verrechnet.

    Betreiberregel vom 15.08.2026: ein Nachtlauf nimmt Energie aus dem
    Speicher und kostet damit rund ein Achtel Umwegverlust. Das lohnt nur,
    wenn BEIDE Dinge gelten:

      1. "Prognose sagt Ueberlauf": der Folgetag erzeugt mehr Ueberschuss, als
         noch Speicherplatz da ist - der durch den Nachtlauf frei werdende
         Platz faengt also Energie auf, die sonst eingespeist worden waere.
         Einspeisung ist 0 ct wert, dagegen rechnet sich ein Achtel Verlust.
      2. "Prognose reicht zum Nachfuellen": der Folgetag holt die ausgegebene
         Reserve mit Reserve wieder herein. Ohne das ist der Nachtlauf der
         TEUERSTE Fall - die Reserve wird spaeter zum vollen Arbeitspreis
         zurueckgekauft.

    `next_day_surplus_kwh` ist der BRUTTO-Ueberschuss des naechsten Sonnentags
    (siehe next_daylight_surplus_kwh - Stundensumme von max(0, Prognose minus
    Hauslast), NICHT die Tagesbilanz), der freie Speicherplatz kommt aus
    FOXdures day_balance. Fehlt eine der beiden Zahlen, ist das Ergebnis
    "data": False - keine Entscheidung, nicht "nein". Der Aufrufer faellt dann
    auf sein bekanntes Verhalten zurueck, statt ein Geraet auf Verdacht stehen
    zu lassen.
    """
    detail: dict[str, Any] = {"data": False, "allowed": False}
    storage_headroom_kwh = (
        _number(day_balance.get("storage_charge_headroom_kwh")) if isinstance(day_balance, dict) else None
    )
    if next_day_surplus_kwh is None or storage_headroom_kwh is None:
        return detail
    # Bedingung 1 - Ueberlauf: was der Folgetag ueber den freien Platz hinaus
    # erzeugt, geht ohnehin ins Netz. Nur dagegen lohnt der Umweg.
    expected_overflow_kwh = next_day_surplus_kwh - storage_headroom_kwh
    overflow_expected = expected_overflow_kwh > NIGHT_OVERFLOW_MIN_KWH
    # Bedingung 2 - Nachfuellen: was die Nacht ausgibt, muss der Folgetag mit
    # Sicherheitsabstand wieder hereinholen.
    refill_sufficient = next_day_surplus_kwh >= run_kwh * NIGHT_REFILL_MARGIN
    return {
        "data": True,
        "overflow_expected": overflow_expected,
        "refill_sufficient": refill_sufficient,
        "allowed": overflow_expected and refill_sufficient,
        "next_day_local": next_day_local,
        "next_day_surplus_kwh": round(next_day_surplus_kwh, 2),
        "storage_headroom_kwh": round(storage_headroom_kwh, 2),
        "expected_overflow_kwh": round(expected_overflow_kwh, 2),
        "run_kwh": round(run_kwh, 2),
    }


def _switch_off_cycle_credit(cycle_started_at: float | None, below_since: float | None) -> float | None:
    """Duration to credit when the switch goes off (confirmed, not merely
    unavailable) while a cycle was being tracked.

    If power had already dropped back to baseline (below_since set), the
    switch turning off is at least as reliable a completion signal as
    waiting out CYCLE_END_HOLD_MINUTES - that hold only ever confirms,
    never changes, the duration computed here (below_since - started_at).
    Returns None if this is a genuine abort (still mid-cycle, no
    below_since yet) or nothing was ever detected this dwell - both cases
    the caller should discard without crediting.
    """
    if cycle_started_at is not None and below_since is not None:
        return below_since - cycle_started_at
    return None


def _credit_learning_cycle(stored: dict[str, Any], cycle_started_at: float, below_since: float) -> dict[str, Any]:
    """Build the state update for crediting one completed calibration cycle.

    Shared by calibrating_learning's two completion paths: the normal
    CYCLE_END_HOLD_MINUTES-elapsed wait, and the switch-confirmed-off
    early-credit path (see _switch_off_cycle_credit).
    """
    duration_s = below_since - cycle_started_at
    # Ein zu kurzer Lauf wird NICHT angehaengt (Betreiber 02.09.2026: unter
    # 10 min verwerfen). Die Zustandsfelder darunter werden trotzdem gesetzt: der
    # Zyklus IST zu Ende, nur zaehlt er nicht als Lehrstueck. Wuerde er hier
    # haengenbleiben, stuende das Geraet fuer immer in calibrating_learning.
    _zu_kurz = zyklus_zu_kurz(duration_s)
    bestand = _load_cycles(stored.get("cycles_logged_json"))
    cycles = bestand if _zu_kurz else (bestand + [duration_s])[-LEARNING_CYCLES_NEEDED:]
    update: dict[str, Any] = {
        "cycles_logged_json": json.dumps(cycles),
        "dwell_started_at": None,
        "dwell_peak_power_w": None,
        "cycle_started_at": None,
        "below_baseline_since": None,
        "last_cycle_started_at": cycle_started_at,
        "last_cycle_ended_at": below_since,
        "last_cycle_duration_s": duration_s,
    }
    if len(cycles) >= LEARNING_CYCLES_NEEDED:
        learned_minutes = (sum(cycles) / len(cycles)) / 60.0
        update.update(
            learned_duration_minutes=learned_minutes,
            learned_slots=max(1, math.ceil(learned_minutes / 15.0)),
            state="idle",
        )
    return update


def _step_device(
    *,
    now: datetime,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    stored: dict[str, Any] | None,
    manual_override: str | None,
    search_window_hours: float,
    manual_duration_slots_override: int | None,
    profile: str = "",
    dryer_running: bool = False,
    solar_kwh_by_hour_utc: dict[datetime, float] | None = None,
    solar_forecast_days: frozenset[str] | set[str] | None = None,
    house_profile_kw: list[Any] | None = None,
    fallback_house_kw: float | None = None,
    day_balance: dict[str, Any] | None = None,
    fleet_ceiling_w: float | None = None,
    program_stored: dict[str, Any] | None = None, ladung_wartet: Any = None, voreinstellungen: dict[str, Any] | None,  # 1c 27.09.2026: Schnittstelle fuer Stufe 2 (Dateiende)
) -> dict[str, Any]:
    """Advance one FOXplugs device's state machine by one tick.

    Pure function of (now, current Shelly reading, prior persisted state, price forecast)
    -> the fields to persist via FoxcoreFoxplugsStore.set_device_state, plus an optional
    "_dispatch" instruction ("turn_on"/"turn_off") the caller (_tick) must act on - this
    function never touches hass itself.

    Only ONE state's logic runs per call (no same-tick cascading through
    multiple states) - a transition just relabels `state` in the returned
    dict; the next tick (seconds later) picks up the new state fresh with a
    real, current switch/power reading. This matters most for
    scheduled -> running: the actual switch.turn_on dispatch happens in the
    caller AFTER this function returns, so evaluating "running" detection
    logic against this same tick's (still-off) switch reading would
    immediately misfire as an aborted run.

    switch_is_on and switch_confirmed_off are deliberately separate
    booleans rather than one on/off flag: a Shelly briefly reporting
    "unavailable" (WiFi drop) is neither - cycle/dwell tracking below
    treats that as "unknown, skip this tick" rather than "switch is off",
    since a real relay's state doesn't change just because HA can't poll
    it for a few seconds. Only a confirmed "off" reading resets or credits
    in-progress tracking.

    States: calibrating_standby -> calibrating_learning -> idle (=
    "available") -> armed -> scheduled -> running -> back to idle.

    solar_kwh_by_hour_utc / solar_forecast_days / house_profile_kw /
    fallback_house_kw / day_balance sind die Fremddaten fuer die
    Fensterwahl nach Solardeckung (#188). Sie werden EINMAL je Tick im
    Aufrufer eingesammelt und hier nur gelesen - diese Funktion fasst hass
    nicht an. Fehlen sie, faellt der armed-Zweig auf den fruehestmoeglichen
    Start zurueck; die Waesche bleibt nie liegen, nur weil eine Prognose
    fehlt.

    fleet_ceiling_w ist dieselbe Sorte Fremddatum fuer #192: was die
    Speicherflotte in diesem Augenblick maximal ans Haus abgeben koennte,
    gerechnet von FOXdure (fleet_discharge_ceiling_w) und vom Aufrufer ueber
    hass.states hereingereicht - NIE ueber einen Modulimport, FOXplugs und
    FOXdure bleiben in beide Richtungen entkoppelt. None heisst "unbekannt"
    und blockiert nichts, siehe _fleet_power_check.
    """
    now_ts = now.timestamp()
    stored = stored or {}
    # Ein leeres dict heisst hier durchgehend "keine Prognose" und fuehrt im
    # armed-Zweig auf den Notausgang - NICHT auf "es kommt keine Sonne".
    solar_kwh_by_hour_utc = solar_kwh_by_hour_utc or {}
    # Fehlt JEDE Hauslast-Information (frische Installation, leere Historie,
    # FOXdure noch nicht gelaufen), wird OHNE Abzug bewertet statt gar nicht.
    # Sonst waere ein vollstaendig vorliegender Sonnentag als "keine Daten"
    # gewertet worden und die Maschine haette sofort losgelegt - im Zweifel
    # nachts. Der Abzug ist im Backtest ueber den 07.-20.08.2026 nur
    # 0,04 ct/Tag wert; ihn im Ausnahmefall wegzulassen ist ungleich billiger
    # als die Sonne zu verpassen. Sichtbar bleibt es ueber plan_detail.
    house_data_known = house_profile_kw is not None or fallback_house_kw is not None
    if not house_data_known:
        fallback_house_kw = 0.0
    state = str(stored.get("state") or "calibrating_standby")
    result: dict[str, Any] = {}

    if state == "calibrating_standby":
        if switch_confirmed_off:
            result.update(standby_tracking_started_at=None, standby_min_w=None, standby_max_w=None)
        elif switch_is_on and power_w is not None:
            started_at = stored.get("standby_tracking_started_at")
            min_w = stored.get("standby_min_w")
            max_w = stored.get("standby_max_w")
            if started_at is None:
                started_at, min_w, max_w = now_ts, power_w, power_w
            else:
                min_w = power_w if min_w is None else min(min_w, power_w)
                max_w = power_w if max_w is None else max(max_w, power_w)
                if (max_w - min_w) > STANDBY_FLAT_BAND_W:
                    # A real cycle started mid-calibration (or a noisy
                    # reading) - restart the streak from this sample.
                    started_at, min_w, max_w = now_ts, power_w, power_w
            result.update(standby_tracking_started_at=started_at, standby_min_w=min_w, standby_max_w=max_w)
            if (now_ts - started_at) / 60.0 >= STANDBY_TRACKING_MINUTES:
                result.update(
                    standby_baseline_w=(min_w + max_w) / 2.0,
                    standby_tracking_started_at=None,
                    standby_min_w=None,
                    standby_max_w=None,
                    state="calibrating_learning",
                )
        # else: switch state unavailable/unknown, or no power reading yet -
        # skip this tick rather than treating a connectivity blip as a
        # real cycle starting mid-calibration; preserves the streak.

    elif state == "calibrating_learning":
        baseline = _number(stored.get("standby_baseline_w")) or 0.0
        dwell_started_at = stored.get("dwell_started_at")
        dwell_peak = stored.get("dwell_peak_power_w")
        cycle_started_at = stored.get("cycle_started_at")
        below_since = stored.get("below_baseline_since")
        if manual_override == "arm":
            result.update(manual_override=None)  # 1b: im Einlernen gibt es nichts zu laden (Dateiende)
        elif manual_override == "run_now":
            if not switch_is_on:
                # "Manueller Lauf" during calibration: turn the Shelly on as if the user
                # had flipped the physical switch - dwell/cycle tracking below picks it
                # up from the next tick, so it still counts as a learned cycle.
                result.update(manual_override=None)
                result["_dispatch"] = "turn_on"
            else:
                # Switch is already on (the normal state throughout
                # calibration - standby/cycle tracking needs it on
                # continuously) - nothing to actually start, but the
                # override must still be cleared here or it lingers
                # unconsumed and fires an unplanned run later once
                # calibration finishes and state reaches idle (idle's own
                # manual_override=="run_now" handling triggers
                # unconditionally there, regardless of how old the click was).
                result.update(manual_override=None)
        if switch_confirmed_off:
            below_since = lauf_gutschrift_ende(stored, below_since); credited_duration_s = _switch_off_cycle_credit(cycle_started_at, below_since)
            if credited_duration_s is not None:
                result.update(_credit_learning_cycle(stored, cycle_started_at, below_since))
            else:
                # Switch off with no completed cycle detected - a stray
                # blip (or the appliance's own standby-detection abort) -
                # discard without crediting.
                result.update(dwell_started_at=None, dwell_peak_power_w=None, cycle_started_at=None, below_baseline_since=None)
        elif switch_is_on:
            if dwell_started_at is None:
                dwell_started_at, dwell_peak = now_ts, (power_w or 0.0)
            elif power_w is not None:
                dwell_peak = max(dwell_peak or 0.0, power_w)
            if power_w is not None and cycle_started_at is None and power_w >= _cycle_start_threshold_w(baseline):
                cycle_started_at = now_ts
            _stoss: dict[str, Any] = {}
            if cycle_started_at is not None and power_w is not None:
                below_since, _stoss = nachlauf_ruhe(stored, profile, below_since, power_w, now_ts, baseline + STANDBY_FLAT_BAND_W)  # 19.09.2026: Knitterschutz (Dateiende)
            result.update(
                dwell_started_at=dwell_started_at,
                dwell_peak_power_w=dwell_peak,
                cycle_started_at=cycle_started_at,
                below_baseline_since=below_since, **_stoss, **lauf_nach_takt(stored, cycle_started_at, below_since, power_w, now_ts, program_stored),
            ); result.update(lauf_beobachtung_nach_takt(stored, result, power_w, now_ts))  # Regel P 27.09.2026: Pausen, Selbstabschaltung, Riegel (Dateiende)
            if cycle_started_at is not None and below_since is not None and (now_ts - lauf_ruhe_ab({**stored, **result}, cycle_started_at, below_since, now_ts, program_stored)) / 60.0 >= ende_haltezeit_min({**stored, **result}, now_ts, program_stored) and nachlauf_ende_erlaubt({**stored, **result}, profile, below_since, now_ts):
                credit = _credit_learning_cycle(stored, cycle_started_at, lauf_gutschrift_ende({**stored, **result}, below_since))
                result.update(credit)
                if credit.get("state") == "idle" and switch_is_on:
                    # Calibration just finished via this hold-timer path
                    # (switch never confirmed off, unlike the
                    # switch_confirmed_off branch above) - the switch is
                    # still physically on at exactly the moment we transition
                    # to idle. Without turning it off here, idle's own
                    # arm-pulse dwell-tracking would start a brand-new dwell
                    # clock seeded with this already-low post-cycle power
                    # reading - an entirely ordinary "user notices the cycle
                    # finished and flips the switch off within 3 minutes"
                    # then gets misread as a fresh arm-pulse and jumps
                    # straight to "armed" with nothing actually loaded.
                    result["_dispatch"] = "turn_off"
        # else: switch state unavailable/unknown - skip this tick,
        # preserving dwell/cycle progress so a brief connectivity blip
        # mid-cycle doesn't truncate the learned duration or discard an
        # otherwise-complete run entirely.

    elif state == "idle":
        baseline = _number(stored.get("standby_baseline_w")) or 0.0
        needed_slots = planwerte(stored, program_stored, manual_duration_slots_override, voreinstellungen=voreinstellungen)["bloecke"]
        dwell_started_at = stored.get("dwell_started_at")
        dwell_peak = stored.get("dwell_peak_power_w")
        arm_requested_at = stored.get("arm_requested_at")
        if arm_requested_at is not None and manual_override not in ("arm", "run_now"):  # 26.09.2026: "Jetzt" ueberholt die Wartezeit, ohne Aus (Dateiende)
            # The "Laden" arm-wait was cancelled (override changed away from
            # "arm", e.g. via Automatik/Pause) before it finished - abort
            # cleanly rather than leaving the appliance powered with nothing
            # left watching for it to start. Hat sie schon angefangen: kein Aus (Weg 3, Dateiende).
            result.update(arm_requested_at=None)
            if switch_is_on and not laden_lauf_hat_begonnen(stored, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=program_stored, profile=profile):
                result["_dispatch"] = "turn_off"
        elif manual_override == "run_now":
            # "Manueller Lauf": skip arming/scheduling entirely, start now -
            # reuses the armed state's own "start" transition and, from
            # there, the existing running/cycle-end auto-off logic unchanged.
            # manual_override deliberately survives into "scheduled" and is
            # only consumed when the socket really switches on. Cleared here,
            # the operator's click is indistinguishable from an automatic plan
            # one tick later - and the quiet-period and dryer guards would
            # silently throw an explicit command away (for a washing machine
            # that is every evening from about 18:55, and all night).
            result.update(
                state="scheduled", **jetzt_ueberholt_wartezeit(arm_requested_at),  # 26.09.2026: aus der Laden-Wartezeit ohne Schnitt (Dateiende)
                scheduled_start_utc=now.isoformat(),
                scheduled_end_utc=(now + timedelta(minutes=15 * needed_slots)).isoformat(),
            )
        elif manual_override == "arm":
            # "Laden": FOXplugs itself turns the Shelly on, waits for the
            # user to start the program, then cuts power again immediately. Laeuft
            # schon ein Handlauf, wird der Druck verbraucht, ohne zu schalten (Dateiende).
            if arm_requested_at is None and laden_sperrgrund(handlauf_zeile(stored, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=program_stored, profile=profile), profile):
                result.update(manual_override=None)
            elif profile in PROFILE_RUNS_IMMEDIATELY:
                # A device with no window has nothing to defer, so the whole
                # arm dance - power up, watch for the programme start, cut the
                # power again, restore it at the slot - is not just pointless
                # but harmful. On 2026-08-14 the dryer's socket was cut 62
                # seconds after "Laden": merely switching the appliance ON
                # draws 15.4 W, past the 10 W arm cutoff, and the operator was
                # still turning the programme dial when the machine went dead.
                # Just give it power and leave it alone. The start-up watchdog
                # bounds the wait, and cycle-end detection switches it off.
                result.update(
                    state="running",
                    powered_at=now_ts,
                    manual_override=None,
                    arm_requested_at=None,
                    armed_at=now_ts,
                    failed_start_count=0,
                    last_failed_start_at=None,
                )
                result.update(einschalten_felder(stored, switch_is_on, switch_confirmed_off, now_ts, profile))  # 26.09.2026: das Einschalten wird nachgesehen (Dateiende)
            elif arm_requested_at is None:
                result.update(arm_requested_at=now_ts)
                result["_dispatch"] = "turn_on"
            elif (
                switch_is_on
                and power_w is not None
                and power_w >= _arm_cutoff_threshold_w(baseline)
                and (now_ts - arm_requested_at) >= ARM_CUTOFF_MIN_AGE_S and not laden_wartezeit_eingefroren(arm_requested_at, now_ts)
            ):
                result.update(
                    state="armed",
                    arm_requested_at=None,
                    manual_override=None,
                    armed_at=now_ts, laden_schnitt_at=now_ts,  # Stufe 3 29.09.2026: der Stempel des Laden-Schnitts, armed_at bleibt, was es ist (Dateiende)
                    failed_start_count=0,
                    last_failed_start_at=None,
                )
                result["_dispatch"] = "turn_off"
            elif (now_ts - arm_requested_at) / 60.0 >= ARM_REQUEST_TIMEOUT_MINUTES:
                # Nobody ever started the program - give up, switch back off.
                #
                # F2, repariert 02.09.2026 (freigegeben, sobald fertig
                # und sauber). Diese Frist stand bis
                # heute HINTER "elif not switch_is_on: pass" und konnte deshalb
                # nur ablaufen, solange das Relais "on" meldete. Meldet es das
                # nicht, lief die Wartezeit unbegrenzt weiter. Drei Lagen, in
                # denen genau das passiert:
                #   - der Shelly ist unavailable. Auf dieser Anlage der
                #     haeufigste Fall: an einer Dose ueber zehn Tage
                #     Dutzende Wechsel, am 30.08.2026 eine Luecke von 12:52 bis
                #     15:52. "unavailable" ist weder switch_is_on noch
                #     switch_confirmed_off.
                #   - das Relais hat gar nicht geschaltet (Geraet beim
                #     Dienstaufruf offline).
                #   - jemand hat von Hand ausgeschaltet, waehrend die Wartezeit
                #     lief.
                #
                # Der Schaden ist nicht "die Dose bleibt an" - der Wunsch
                # "arm" bleibt auf UNBESTIMMTE ZEIT stehen, und sobald die
                # Maschine irgendwann von Hand anlaeuft, greift die
                # Armierungserkennung mit ihrer bewusst winzigen Schwelle
                # (ARM_CUTOFF_MARGIN_W = 8 W) und schaltet die Dose ab. Ein
                # "Laden"-Klick von vorgestern schneidet dann einen HANDlauf
                # mitten im Programm ab - derselbe Schaden wie am 14.08.2026,
                # nur mit Tagen statt Sekunden dazwischen.
                #
                # Die Armierungserkennung darueber behaelt ihren Vorrang:
                # switch_is_on ist dort jetzt Teil ihrer EIGENEN Bedingung.
                # Damit ist das Verhalten bei meldendem Relais Zeichen fuer
                # Zeichen unveraendert; nur "Relais meldet nicht UND Frist ist um" endet jetzt, statt ewig zu warten.
                result.update(arm_requested_at=None, manual_override=None)
                if not laden_frist_lauf_haelt(stored, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=program_stored, profile=profile):  # Weg 10 + A1, Dateiende
                    result["_dispatch"] = "turn_off"
            else:  # 26.09.2026: die Dose NACHSEHEN - ein verlorenes Einschalten wird wiederholt, ein Hand-Aus nie (Dateiende)
                result.update(laden_dose_nachsehen(stored, arm_requested_at, switch_is_on, switch_confirmed_off, power_w, now_ts))
        elif switch_is_on:
            if dwell_started_at is None:
                dwell_started_at, dwell_peak = now_ts, (power_w or 0.0)
            elif power_w is not None:
                dwell_peak = max(dwell_peak or 0.0, power_w)
            result.update(dwell_started_at=dwell_started_at, dwell_peak_power_w=dwell_peak)
        elif switch_confirmed_off and dwell_started_at is not None:
            # A bare on/off pulse at the socket USED to arm the device here.
            # It no longer does. Operator rule, 2026-08-14: "Ein automatischer
            # Lauf darf nur geplant werden wenn er ueber die Schaltflaeche
            # laden eingeleitet wurde."
            #
            # Why it had to go: the test was "shorter than ARM_PULSE_MAX_DWELL_S
            # and peak BELOW the cycle-start threshold" - which zero watts
            # satisfies effortlessly. The standby baseline was measured to tell
            # when a machine really runs, and here it was used as a CEILING
            # instead of a floor. On 2026-08-14 flipping the dryer's socket on
            # and off for twelve seconds, with the appliance itself untouched,
            # produced: armed at 09:08:32, scheduled at 09:08:49, socket back on
            # at 09:09:01 - and a card reading "laeuft" at 0.6 W against a 0.7 W
            # standby baseline. Arming from an absence of evidence cannot be
            # made safe by tightening a threshold; only the deliberate act of
            # pressing "Laden" may start an automatic run.
            #
            # Dwell tracking itself stays: it still marks a direct/manual run,
            # whose duration is deliberately NOT learned from (that would drift
            # the learned cycle length with atypical loads).
            result.update(dwell_started_at=None, dwell_peak_power_w=None)
        # else: switch state unavailable/unknown (not confirmed off) while a
        # dwell was in progress - skip this tick and preserve dwell tracking,
        # rather than treating a WiFi blip as "switch turned off" and finalizing
        # a genuinely in-progress direct run as a completed arm-pulse.
        # Der Handlauf-Merker laeuft in JEDEM idle-Takt mit, egal welcher Zweig
        # oben griff, und wird beim Verlassen von idle geleert (Dateiende).
        result.update(handlauf_nach_takt(stored, result, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=program_stored, profile=profile))
        # A (23.09.2026): Energie und Spitze auch im Handlauf - bis hierher zaehlte sie NIEMAND in idle
        # (_accumulate_cycle_energy stand nur im running-Zweig, alle acht gemessenen Handlaeufe der Woche
        # meldeten kwh None). Der Anker ist der Merkerbeginn NACH diesem Takt; powered_at ist im Handlauf
        # None, ohne Anker liefe ein fremder Zaehlerstand herein. Gezaehlt wird nur, solange der Merker
        # steht - der Gutschrifttakt selbst zaehlt nicht mehr, sein Merker ist weg (Dateiende).
        # NACHARBEIT 23.09.2026: der Riegel "und switch_is_on" ist weg. Er war die eine Stelle, an der der Zaehler
        # in idle anders rechnete als in running (dort laeuft er in JEDEM Takt) - und die Abweichung erfand Energie:
        # bleibt die Uhr waehrend einer Schalterluecke stehen, verbucht die erste Lesung danach bis zu
        # ENERGY_SAMPLE_MAX_GAP_S (300 s) mit IHRER eigenen Leistung. Gemessen (Gegenpruefung, 60 min Luecke in der
        # Ruhe, danach 30 min mit 2000 W): 2,145 kWh gutgeschrieben gegen 1,990 kWh Spurintegral, +7,8 %; ohne den
        # Riegel 1,989 kWh. Ohne Lesung (power_w None, Dose unavailable) stellt _accumulate_cycle_energy nur die Uhr
        # weiter und rechnet nichts dazu - "geraten wird hier nicht", dieselbe Zeile wie in running.
        _hl_anker = _number(result.get("handlauf_seit", stored.get("handlauf_seit")))
        if _hl_anker is not None:
            result.update(_accumulate_cycle_energy(stored, now_ts, power_w, anker=_hl_anker))

    elif state == "armed":
        needed_slots = planwerte(stored, program_stored, manual_duration_slots_override, voreinstellungen=voreinstellungen)["bloecke"]
        if _number(stored.get("armed_at")) is None:
            # Backfill for a device that reached "armed" before this column
            # existed. Worth a log line: at exactly this moment a machine that
            # has been standing for hours can suddenly be scheduled.
            result.update(armed_at=now_ts)
            stored = {**(stored or {}), "armed_at": now_ts}
            result["_armed_backfilled"] = True
        if manual_override in ("start", "run_now"):  # 1b-2: "Jetzt" plant sofort, wie start
            # manual_override deliberately survives into "scheduled" and is
            # only consumed when the socket really switches on. Cleared here,
            # the operator's click is indistinguishable from an automatic plan
            # one tick later - and the quiet-period and dryer guards would
            # silently throw an explicit command away (for a washing machine
            # that is every evening from about 18:55, and all night).
            result.update(
                state="scheduled",
                scheduled_start_utc=now.isoformat(),
                scheduled_end_utc=(now + timedelta(minutes=15 * needed_slots)).isoformat(),
            )
        elif manual_override == "pause" or _in_retry_cooldown(stored, now_ts):
            # Paused, or cooling down after a failed start: without the cooldown the same block wins again and fails again.
            pass
        elif (_termin := termin_schritt(stored, needed_slots, planungszeile(stored, program_stored), profile, now, voreinstellungen=voreinstellungen)) is not None:
            result.update(_termin)  # 1b-2: ein Termin plant "fertig um" statt der Sonnensuche (Dateiende)
        elif (_sm := sonne_morgen_schritt(stored, needed_slots, planungszeile(stored, program_stored), profile, now, solar_kwh_by_hour_utc, solar_forecast_days, house_profile_kw, fallback_house_kw, voreinstellungen=voreinstellungen)) is not None or (_sm := gleichlauf_schritt(stored, needed_slots, planungszeile(stored, program_stored), profile, now, switch_is_on, power_w, voreinstellungen=voreinstellungen)) is not None:
            result.update(_sm)  # 26.09.2026: "Sonne morgen" plant nur in den morgigen Tag - keine Nachtregel, kein Fenster; Stufe 3 29.09.2026: danach der Gleichlauf, vor der Automatik (beides Dateiende)
        elif profile in PROFILE_RUNS_IMMEDIATELY:
            # No window, no search: released means start now.
            result.update(
                state="scheduled",
                scheduled_start_utc=now.isoformat(),
                scheduled_end_utc=(now + timedelta(minutes=15 * needed_slots)).isoformat(),
            )
        elif profile in PROFILE_WAITS_FOR_DRYER and dryer_running:
            # One-way serialisation: wait for the dryer to report finished, and
            # drag the window anchor along while waiting. The four hours are the
            # operator's washing deadline, not a countdown the dryer is allowed
            # to eat. The 22:00 stop is unaffected - it is derived from the
            # anchor's DAY, exactly as asked ("auch 4 h, nur begrenzt durch 22").
            result.update(armed_at=now_ts)
            result["_plan_note"] = "waiting_for_dryer"
        else:
            margin_minutes = _overrun_margin_minutes(planungszeile(stored, program_stored), profile, needed_slots, voreinstellungen=voreinstellungen)
            window = _plan_window(
                profile,
                stored,
                now,
                search_window_hours,
                needed_minutes=needed_slots * 15.0 + margin_minutes, voreinstellungen=voreinstellungen,
            )
            if window is None:
                result["_plan_note"] = "no_window"
            else:
                window_start, window_end, rolled = window
                # Only a real rule window needs the overrun margin. The
                # rule-less fallback is a plain search horizon and used to get
                # the full search_window_hours - do not shorten it here.
                if klassenwert(profile, "fenster_stunden", voreinstellungen) is None:
                    margin_minutes = 0.0
                search_from = max(now, window_start)
                search_end = window_end - timedelta(minutes=margin_minutes)
                # DIE BEIDEN FRISTEN, hochgezogen aus dem Dunkel-Zweig weiter
                # unten (#192). Sie beantworten "darf dieses Geraet ueberhaupt
                # noch warten" und werden jetzt von ZWEI Regeln gebraucht: der
                # Nachtregel wie bisher und der Flottenpruefung. Zweimal
                # gerechnet waeren es zwei Zahlen, die auseinanderlaufen
                # koennen - und der Betreiber hat die Frist ausdruecklich
                # ueber beide Regeln gestellt.
                #
                # (1) Profile MIT Sperrzeit haben eine echte Frist: die
                # Sperrzeit existiert laut Modulkopf genau deshalb, "damit
                # nasse Waesche nicht ueber Nacht in der Trommel sitzt".
                # _plan_window rollt ein verbrauchtes Fenster still weiter,
                # ein globaler Stundendeckel wuerde die Waschmaschine an
                # einem trueben Tag also Fenster fuer Fenster bis 22 Uhr
                # halten und die Waesche dann bis zum naechsten Morgen
                # liegen lassen - rund 23 Stunden statt der vier, die der
                # Betreiber vorgegeben hat. Deshalb: nur halten, solange in
                # DIESEM Fenster nach dem jetzigen Zeitpunkt noch ein
                # weiterer voller Lauf Platz haette.
                # (2) Profile OHNE Sperrzeit (Geschirrspueler) duerfen ueber
                # die Nacht warten - dort deckelt SOLAR_HOLD_MAX_HOURS.
                _armed_at = _number(stored.get("armed_at"))
                held_hours = (now_ts - _armed_at) / 3600.0 if _armed_at is not None else 0.0
                window_has_room = (search_end - search_from) >= timedelta(
                    minutes=15 * (needed_slots + 1)
                )
                deadline_reached = ruhezeit(profile, voreinstellungen) is not None and not window_has_room
                hold_expired = held_hours >= _wartefrist_stunden(search_window_hours)
                # Solange eine der beiden Fristen laeuft, darf gehalten werden -
                # danach nicht mehr, von keiner Regel.
                may_still_wait = not (deadline_reached or hold_expired)
                # #188: Bewertet wird die erwartete DIREKTE Solardeckung, nicht
                # mehr der Preis. Der Preis entscheidet fuer diese Profile gar
                # nichts mehr (PRICE_CONTROL_ACTIVE ist aus, der Betreiber hat
                # den dynamischen Tarif endgueltig verworfen). Die Preisreihe
                # wird im ganzen Modul nicht mehr gelesen.
                solar_block = (
                    _select_best_solar_block(
                        search_from,
                        needed_slots,
                        search_window_end=search_end,
                        solar_kwh_by_hour_utc=solar_kwh_by_hour_utc,
                        forecast_days_local=solar_forecast_days,
                        house_profile_kw=house_profile_kw,
                        fallback_house_kw=fallback_house_kw,
                    )
                    if search_end > search_from
                    else None
                )
                block = None
                # Warten, weil eine Regel es so will - zu unterscheiden von
                # "kein Block gefunden". Nur das Erste darf den Notausgang
                # unten ueberspringen.
                hold_for_sun = False
                # Die Deckung gehoert an den Block, der WIRKLICH geplant wird.
                # Vorab gesetzt wuerde sie im Notausgang die Zahl eines
                # Blocks zeigen, den niemand faehrt.
                planned_solar_kwh: float | None = None
                # Zwei verschiedene Gruende fuehren in denselben Notausgang -
                # "es gab gar keine Prognose" und "die Nachtregel hatte keine
                # Zahlen". Sie duerfen nicht dieselbe Notiz tragen, sonst sucht
                # man beim naechsten Mal an der falschen Stelle.
                fallback_note = "no_solar_data_earliest_start"
                run_kwh = _expected_run_kwh(profile, needed_slots, stored)
                plan_detail: dict[str, Any] = {"expected_run_kwh": round(run_kwh, 2)}
                if solar_block is not None:
                    plan_detail["best_block_solar_kwh"] = round(solar_block[2], 2)
                if not house_data_known:
                    # Bewertet wurde ohne Hausabzug (siehe oben). Kostet im
                    # Backtest 0,04 ct/Tag - aber es gehoert sichtbar
                    # dokumentiert, nicht stillschweigend gemacht.
                    plan_detail["house_profile"] = False
                if solar_block is not None and solar_block[2] >= _daylight_min_kwh(needed_slots):
                    # Der Normalfall: irgendwo im Fenster steht Sonne, und
                    # dieser Block faengt am meisten davon direkt ein.
                    block = solar_block
                    planned_solar_kwh = solar_block[2]
                    result["_plan_note"] = "solar_block"
                elif solar_block is not None:
                    # Jeder vollstaendige Block im Fenster ist dunkel. Damit
                    # gilt die Nachtregel - zwei getrennte Bedingungen.
                    next_day_surplus_kwh, next_day_local = next_daylight_surplus_kwh(
                        solar_kwh_by_hour_utc, house_profile_kw, fallback_house_kw, solar_block[1]
                    )
                    night = _night_shift_check(day_balance, run_kwh, next_day_surplus_kwh, next_day_local)
                    plan_detail["night"] = night
                    # GEPRUEFT UND VERWORFEN (Review 20.08.2026): "die Sonne
                    # kommt spaeter noch, also immer warten statt einen
                    # Akkulauf zu erlauben". Das klingt nach Rang 1 der
                    # Betreiberregel, schafft aber die Nachtregel ganz ab - die
                    # Sonne kommt IMMER spaeter noch, auch um 23:30. Genau fuer
                    # diesen Fall hat der Betreiber die zwei Bedingungen
                    # aufgeschrieben: wenn der Folgetag ueberlaeuft, ist der
                    # frei gemachte Platz mehr wert als das Achtel Umwegverlust.
                    # Der berechtigte Kern des Einwands - dass bereits geerntete
                    # Energie nicht als Nachfuellung von morgen zaehlen darf -
                    # steckt in next_daylight_surplus_kwh's Zeitgrenze.
                    #
                    # Warum der Halt ueberhaupt enden muss: sonst waere "armed"
                    # wieder ein absorbierender Zustand. Zwei verschiedene
                    # Deckel, weil zwei verschiedene Geraete gemeint sind -
                    # beide stehen jetzt oben bei search_from/search_end (#192),
                    # weil die Flottenpruefung dieselben Fristen achten muss.
                    plan_detail["held_hours"] = round(held_hours, 1)
                    if not may_still_wait:
                        # Warten hat sich nicht ausgezahlt - jetzt laeuft es
                        # trotzdem.
                        fallback_note = (
                            "deadline_earliest_start" if deadline_reached else "hold_expired_earliest_start"
                        )
                    elif not night["data"]:
                        # Keine belastbaren Zahlen fuer die Nachtregel -> unten
                        # in den Notausgang, nicht auf Verdacht stehen lassen.
                        fallback_note = "night_undecided_earliest_start"
                    elif night["allowed"]:
                        block = solar_block
                        planned_solar_kwh = solar_block[2]
                        result["_plan_note"] = "night_shift_pays_off"
                    else:
                        _nn = "night_no_overflow" if not night["overflow_expected"] else "night_no_refill"
                        _fw = frist_schritt(profile, stored, search_from, needed_slots, _wartefrist_stunden(search_window_hours), solar_kwh_by_hour_utc, solar_forecast_days, house_profile_kw, fallback_house_kw, _nn, voreinstellungen=voreinstellungen)  # Rumpf am Dateiende
                        hold_for_sun, block, planned_solar_kwh = _fw["halten"], _fw["block"], _fw["kwh"]
                        result["_plan_note"], plan_detail["frist"] = _fw["notiz"], _fw["detail"]
                if block is None and not hold_for_sun and search_end > search_from:
                    # Keine verwertbare Prognose, kein Grund zu warten. Die
                    # Blocksuche ist der EINZIGE automatische Weg von "armed"
                    # nach "scheduled" fuer Wasch- und Spuelmaschinen - ohne
                    # diesen Notausgang bliebe die nasse Waesche liegen, sobald
                    # die Prognose fehlt (Neustart, Quelle unavailable, Fenster
                    # jenseits des Prognosehorizonts). _plan_window hat bereits
                    # garantiert, dass ein voller Lauf plus Marge zwischen
                    # search_from und search_end PASST, dieser Block kann die
                    # 22-Uhr-Sperre also nicht ueberschreiten - und
                    # _run_would_break_quiet prueft es beim Zuenden erneut.
                    block = (search_from, search_from + timedelta(minutes=15 * needed_slots), 0.0)
                    result["_plan_note"] = fallback_note
                # #192: DIE FLOTTENRECHNUNG FUER DIESEN BLOCK - seit der
                # Betreiberentscheidung 16.09.2026 NUR NOCH AUSKUNFT: Reicht
                # die Sonne nicht und sind die Speicher leer, darf der Strom aus dem
                # Netz kommen. Der Block steht oben schon fest - Sonne zuerst, dann
                # Speicher (Sonnenfenster, Wartefrist, Nachtregel); was beide
                # nicht tragen, deckt das Netz.
                #
                # Gerechnet wird weiter wie bis dahin: am gewaehlten Block
                # (block[0], Hauslast und Erzeugung sind Stundenwerte) und nur,
                # solange eine Frist noch Warten erlaubt (may_still_wait) - so
                # zeigt plan_detail["fleet"] in jeder Lage dieselbe Rechnung
                # wie vorher. "short" darin sagt, ob die Flotte die Spitze
                # traegt; es entscheidet nichts. Gepinnt: die Decke aendert an
                # keiner Lage etwas ausser plan_detail["fleet"] (Suite).
                if block is not None and may_still_wait:
                    fleet = _fleet_power_check(
                        peak_w=_number(stored.get("learned_peak_power_w")),
                        fleet_ceiling_w=fleet_ceiling_w,
                        at_utc=block[0],
                        solar_kwh_by_hour_utc=solar_kwh_by_hour_utc,
                        solar_forecast_days=solar_forecast_days,
                        house_profile_kw=house_profile_kw,
                        fallback_house_kw=fallback_house_kw,
                    )
                    if fleet is not None:
                        plan_detail["fleet"] = fleet
                        # Bis 16.09.2026 stand hier der Halt: bei fleet["short"]
                        # kein scheduled_start_utc, das Geraet blieb "armed",
                        # plan_detail bekam held_hours und die Notiz hiess
                        # "fleet_power_short" - der naechste Tick pruefte neu,
                        # bis die Speicher wieder ueber ihren Entladeboden kamen
                        # oder eine Frist ihn aufhob. Ein Lauf, den Sonne und
                        # Speicher nicht tragen, wartete also auf die Speicher,
                        # statt aus dem Netz zu laufen - genau das hat der
                        # Betreiber aufgehoben. Die Notiz entsteht seitdem
                        # nirgends mehr; GRUND_TEXTE und die Karte fuehren sie
                        # nur noch fuer eine alte Zeile aus der Ablage.
                result["_plan_detail"] = plan_detail
                if block is not None:
                    block_start, block_end, _ = block
                    result.update(
                        state="scheduled",
                        scheduled_start_utc=block_start.isoformat(),
                        scheduled_end_utc=block_end.isoformat(),
                    )
                elif not hold_for_sun:
                    # "No block inside this window" and "the window was
                    # moved" must not read as the same thing. Der bewusste
                    # Sonnen-Halt hat seine eigene, praezisere Notiz und darf
                    # hier nicht ueberschrieben werden - sonst sieht "eine
                    # Regel haelt das Geraet zurueck" wieder aus wie "es
                    # findet einfach nichts", genau der Blindflug vom
                    # 13.08.2026. Bis 16.09.2026 galt dasselbe fuer den Halt
                    # wegen zu kleiner Flottendecke (fleet_short); den gibt
                    # es nicht mehr, siehe oben.
                    result["_plan_note"] = "rolled_to_next_window" if rolled else "no_window"
                # Erst JETZT, wenn die Notiz endgueltig feststeht: Notiz und
                # erwartete Deckung in echte Store-Spalten (kein "_"-Praefix),
                # nicht nur in die Tick-Telemetrie. Sie entstehen in genau dem
                # einen Tick, der plant, waehrend der Lauf danach stundenlang
                # im Zustand "scheduled" haengt - ohne Persistenz waere die
                # Begruendung 20 Sekunden nach der Entscheidung verschwunden
                # und der Abnahmenachweis der Aufgabe ("plan_note der
                # Geraetezeile") gar nicht durchfuehrbar.
                result["plan_note"] = result.get("_plan_note")
                result["plan_solar_kwh"] = (
                    round(planned_solar_kwh, 3) if planned_solar_kwh is not None else None
                )

    elif state == "scheduled":
        if manual_override == "pause":
            result.update(state="armed", scheduled_start_utc=None, scheduled_end_utc=None)
        else:
            baseline = _number(stored.get("standby_baseline_w")) or 0.0
            scheduled_start = dt_util.parse_datetime(str(stored.get("scheduled_start_utc") or ""))
            if (
                manual_override in ("start", "run_now")
                and scheduled_start is not None
                and now < dt_util.as_utc(scheduled_start)
            ):
                # An explicit hand start arriving while a block is already
                # planned for later: pull the block FORWARD instead of leaving
                # the click lying around. Otherwise nothing happens this tick
                # (no branch below fires before scheduled_start), and the
                # surviving command would later make `forced` true on a block
                # it has nothing to do with - switching off both guards.
                pulled_slots = planwerte(stored, program_stored, manual_duration_slots_override, voreinstellungen=voreinstellungen)["bloecke"]
                scheduled_start = now
                result.update(
                    scheduled_start_utc=now.isoformat(),
                    scheduled_end_utc=(now + timedelta(minutes=15 * pulled_slots)).isoformat(),
                )
            if switch_is_on and power_w is not None and power_w >= _cycle_start_threshold_w(baseline):
                # A real cycle started BY HAND before the scheduled slot
                # (user switched the Shelly on and pressed start themselves
                # because they needed the machine again right away) - the
                # scheduled run is now redundant. Hand over to the running
                # state's own cycle-end tracking (auto-off, back to idle)
                # with the schedule cleared, instead of leaving the stale
                # slot to fire later and pointlessly re-energize a machine
                # that already finished. No dispatch - it's already on.
                # Stamp powered_at here too. Without it the start-up watchdog
                # in the running branch reads whatever the PREVIOUS run left
                # behind - a value hours old - and a hand-started machine that
                # dips below the 40 W threshold for a single tick (the
                # dishwasher draws 0-3 W while it fills) is switched straight
                # back off. The 2026-08-13 failure through a different door.
                result.update(
                    state="running",
                    scheduled_start_utc=None,
                    scheduled_end_utc=None,
                    powered_at=now_ts,
                    # Spent here too: the hand-started cycle has been taken over.
                    manual_override=None,
                )
            elif scheduled_start is not None and now >= dt_util.as_utc(scheduled_start) and not gleichlauf_zurueckholen(stored, now_ts, manual_override):  # Stufe 3 29.09.2026: einen Block, den der Gleichlauf zurueckholt, nicht zuenden (Dateiende)
                needed_slots = planwerte(stored, program_stored, manual_duration_slots_override, voreinstellungen=voreinstellungen)["bloecke"]
                # A forced start is not an automatic plan. The two guards below
                # may only withdraw blocks the scheduler chose itself, or the
                # dashboard button is dead in the evening and at night - without
                # any feedback. `forced` must skip BOTH guards: skipping only
                # the quiet one would set up a flapping loop, because the armed
                # branch sees the surviving manual_override and re-plans on the
                # very next tick, one SQLite write each time.
                forced = manual_override in ("start", "run_now")
                if (now - dt_util.as_utc(scheduled_start)).total_seconds() / 60.0 > STALE_PLAN_MAX_MINUTES:
                    # The plan was frozen (core restart, master switch,
                    # device_enabled off, Wi-Fi outage) and must not fire
                    # hours late - a washing machine planned in the evening
                    # would otherwise start in the middle of the night. Back
                    # to armed; the next tick plans afresh. armed_at stays
                    # untouched: it is the release time, not a state stamp.
                    result.update(
                        state="armed",
                        scheduled_start_utc=None,
                        scheduled_end_utc=None,
                        manual_override=None,
                    )
                elif not forced and profile in PROFILE_WAITS_FOR_DRYER and dryer_running:
                    # The dryer started AFTER this block was planned. Checking
                    # the serialisation only while planning would miss exactly
                    # the outcome it exists to prevent: both running at once.
                    result.update(
                        state="armed", scheduled_start_utc=None, scheduled_end_utc=None, armed_at=now_ts
                    )
                    result["_plan_note"] = "waiting_for_dryer"
                elif not forced and _run_would_break_quiet(profile, planungszeile(stored, program_stored), now, needed_slots, voreinstellungen=voreinstellungen):
                    # A plan may legally fire up to STALE_PLAN_MAX_MINUTES late,
                    # and those 30 minutes push the real end past 22:00. The
                    # planner budgeted against the PLANNED start; this checks
                    # against the actual switch-on.
                    result.update(state="armed", scheduled_start_utc=None, scheduled_end_utc=None)
                    result["_plan_note"] = "no_window"
                # BETREIBERENTSCHEIDUNG 16.09.2026: HIER STAND DER FLOTTENHALT BEIM ZUENDEN, und er ist weg.
                # Reicht die Sonne nicht und sind die Speicher leer, darf der Strom aus dem Netz kommen.
                # Bis dahin fragte diese Stelle "laeuft das Geraet netzfrei?"
                # (_fires_into_short_fleet): ein geplanter Block, den die Flotte im Moment des Einschaltens nicht trug
                # (Decke plus FLEET_FIRE_TOLERANCE_W unter Spitze plus Hauslast minus Erzeugung), ging zurueck auf
                # "armed" mit plan_note "fleet_power_short", und der naechste Tick plante neu - ausgenommen Bloecke aus
                # einer Frist (FLEET_CHECK_DEADLINE_NOTES: Frist, Wartedeckel, Termin) und Handstarts.
                #
                # WAS BLEIBT: die Planung bevorzugt weiter Sonne, dann Speicher - Sonnenfenster, Wartefrist und
                # Nachtregel sind unberuehrt, ebenso die Speicherversorgung (allow_battery_supply, gelesen von FOXdure).
                # Ein geplanter Block zuendet jetzt, wann er geplant ist; was Sonne und Speicher dann nicht tragen,
                # deckt das Netz. Die Waechter darueber (veralteter Plan, Trockner, 22-Uhr-Sperre) bleiben, und ein
                # Handstart (forced) zuendet wie bisher.
                #
                # WAS DAS KOSTET, benannt: an einem trueben Abend mit leeren Speichern laeuft eine Maschine mit 2323 W
                # Spitze aus dem Netz, statt zu warten, bis die Speicher wieder ueber ihren Entladeboden kommen. Die
                # Rechnung dazu steht weiter in plan_detail["fleet"] des planenden Takts - "short" ist dort eine
                # Auskunft, keine Entscheidung.
                #
                # Gepinnt in tests/test_foxplugs_step.py: die frueheren Halt-Lagen zuenden, und _step_device ruft
                # _fires_into_short_fleet nicht mehr (Syntaxbaum). Der Vergleich gegen fe39966 an denselben Lagen (1736 x 8
                # Decken) war eine Handmessung; in der Suite steht, dass die Decke an keiner Lage etwas ausser der Rechnung aendert (M1: auch am echten Takt).
                else:
                    # powered_at is what the start-up watchdog below measures
                    # against. It MUST be stamped here, at the real switch-on,
                    # not read from scheduled_start_utc. The manual command, if
                    # there was one, is spent with this switch-on - left
                    # standing it would fire a second time later in "idle".
                    result.update(state="running", powered_at=now_ts, manual_override=None)
                    result.update(einschalten_felder(stored, switch_is_on, switch_confirmed_off, now_ts, profile))  # 26.09.2026: nie an eine unerreichbare Dose, und nachgesehen (Dateiende)
            elif (_smn := sonne_morgen_nachplanen(stored, planwerte(stored, program_stored, manual_duration_slots_override, voreinstellungen=voreinstellungen)["bloecke"], planungszeile(stored, program_stored), profile, now, solar_kwh_by_hour_utc, solar_forecast_days, house_profile_kw, fallback_house_kw, voreinstellungen=voreinstellungen)):
                result.update(_smn)  # 26.09.2026: "Sonne morgen" plant bis zum Block nach der gueltigen Prognose nach (Dateiende)

    elif state == "running":
        cycle_started_at = stored.get("cycle_started_at")
        below_since = stored.get("below_baseline_since")
        # Energie mitzaehlen (#188). Rein additiv - beeinflusst keine einzige
        # Entscheidung dieses Zweigs, sondern liefert nur den Rohwert, aus dem
        # bei Zyklusende learned_cycle_kwh wird. Bewusst als ERSTES, damit auch
        # die Ticks zaehlen, die weiter unten in einem Abbruchzweig enden.
        result.update({} if lauf_energie_wartet(stored, power_w, now_ts) else _accumulate_cycle_energy(stored, now_ts, None if lauf_energie_ruht(stored, power_w, now_ts, program_stored) or lauf_energie_verworfen(stored, power_w) else power_w))  # Nachlauf: Dateiende (N1)
        if manual_override in ("start", "run_now", "arm"):
            # The appliance is already running - the wish is granted. Left
            # standing, the command outlives the whole cycle and then either
            # fires again in "idle" or sleeps until the next arm pulse and
            # pulls THAT block forward, possibly into the night.
            result["manual_override"] = None
        # Absolute bracket. The start-up watchdog further down only covers "no
        # cycle ever began"; once one was detected, cycle-END detection needs
        # live power readings, and an "unavailable" switch skips the whole
        # branch. Seit 4ac358c blockiert ein haengendes Geraet wieder nur die
        # eigene Dose - die Klammer bleibt der Notausgang aus dieser einen.
        #
        # max() kann NUR lockern; RUN_HARD_LIMIT_MAX_MINUTES deckelt sie wieder.
        # Warum das heute nichts aendert und wofuer es trotzdem dasteht, steht
        # an der Konstanten.
        _powered_at = laufklammer_anker(stored, profile)  # Urteil 27.09.2026: am Profil mit Umladefrist ab dem LAUFBEGINN - die Umladefrist verbraucht die Klammer nicht (Dateiende)
        _hard_limit_minutes = laufklammer_minuten(stored)
        if _powered_at is not None and (now_ts - _powered_at) / 60.0 >= _hard_limit_minutes:
            result.update(
                state="idle",
                cycle_started_at=None,
                below_baseline_since=None,
                scheduled_start_utc=None,
                scheduled_end_utc=None,
                powered_at=None,
            )
            result["_dispatch"] = "turn_off"
            result["_plan_note"] = "run_hard_limit"
        elif switch_confirmed_off and not einschalten_offen(stored):  # 26.09.2026: nie AN gesehen -> kein Hand-Aus, sondern ein verlorenes Einschalten (Dateiende)
            # Turned off externally (not via our own dispatch - that only
            # happens below, after cycle-end is confirmed). If power had
            # already dropped back to baseline, credit the run anyway
            # (see _switch_off_cycle_credit) - only discard as an aborted
            # run when it was genuinely still mid-cycle.
            below_since = lauf_gutschrift_ende(stored, below_since); credited_duration_s = _switch_off_cycle_credit(cycle_started_at, below_since)
            result.update(
                state="idle",
                cycle_started_at=None,
                below_baseline_since=None,
                scheduled_start_utc=None,
                scheduled_end_utc=None,
                # Clear it, or the next run inherits this one's switch-on time
                # and the start-up watchdog fires against a stale clock.
                powered_at=None,
            )
            if credited_duration_s is not None:
                result.update(
                    last_cycle_started_at=cycle_started_at,
                    last_cycle_ended_at=below_since,
                    last_cycle_duration_s=credited_duration_s,
                )
                # Derselbe Anlass, dieselbe Bedingung: was als Laufdauer zaehlt,
                # zaehlt auch als Laufenergie (#188).
                result.update(_credit_cycle_energy({**stored, **result}, credited_duration_s))
            else:
                # Abgebrochener Lauf - Zaehler leeren, aber nichts lernen.
                # Auch die Spitze nicht (#192): ein Lauf, der nach zwei Minuten
                # abgebrochen wurde, hat die Heizphase gar nicht erreicht - sein
                # Hoechstwert beschriebe das Geraet falsch.
                result.update(cycle_energy_wh=None, energy_sample_at=None, cycle_peak_power_w=None); result.update(fehlstart_nach_aus(stored, profile, now_ts, voreinstellungen=voreinstellungen))  # N4: nie begonnen und Karenz um - der Fehlstart-Waechter hat geschaltet (Dateiende)
        elif switch_is_on:
            baseline = _number(stored.get("standby_baseline_w")) or 0.0
            if power_w is not None and cycle_started_at is None and power_w >= _cycle_start_threshold_w(baseline) and not kette_stoss_haelt(stored, power_w, now_ts):  # Stufe 2 28.09.2026: nach einem Trocknerende mit angelassener Dose kein Laufbeginn aus einem Knitterschutz-Stoss (B4, Dateiende)
                cycle_started_at = kette_laufbeginn(stored, now_ts)
            _stoss = {}
            if cycle_started_at is not None and power_w is not None:
                below_since, _stoss = nachlauf_ruhe(stored, profile, below_since, power_w, now_ts, baseline + STANDBY_FLAT_BAND_W)  # 19.09.2026: Knitterschutz (Dateiende)
            result.update(cycle_started_at=cycle_started_at, below_baseline_since=below_since, **_stoss, **lauf_nach_takt(stored, cycle_started_at, below_since, power_w, now_ts, program_stored)); result.update(ladung_trennen_felder(stored, result, power_w, now_ts, ladung_wartet)); result.update(lauf_beobachtung_nach_takt(stored, result, power_w, now_ts, programmzeile=program_stored, profile=profile))  # 1c 27.09.2026: nur mit Wunsch (Stufe 2); Regel P 27.09.: Pausen, Selbstabschaltung, Riegel - beides Dateiende
            if cycle_started_at is None:
                # Dispatched at the scheduled slot, but no real cycle ever
                # began - the armed program is gone (typically because the
                # user already ran the machine by hand in between, or
                # cancelled it at the appliance). Without this, the device
                # sat in "running" with the Shelly powered FOREVER, since
                # cycle-end detection only arms once a cycle has actually
                # started. Same grace window as the "Laden" arm-wait.
                # Measured from the moment the socket actually got power, NOT
                # from the planned block start. The old anchor
                # (scheduled_start_utc) could be back-dated by the block
                # search, and on 2026-08-13 it was: the search ran at 13:09:02
                # and picked the block that had begun at 13:00, so of the ten
                # grace minutes only 38 seconds were left when the dishwasher
                # was switched on at 13:09:22. It was cut at 13:10:05, having
                # drawn 0-3 W - a machine that needs three minutes to start
                # filling. Lowering the 40 W start threshold would NOT have
                # helped and would have been worse: below 10 W, standby itself
                # counts as a running cycle and the socket never switches off.
                powered_at = _number(stored.get("powered_at"))
                if powered_at is None:
                    # Row predates the column, or the device reached "running"
                    # on a path that does not stamp it. Adopt now, so the
                    # grace starts here rather than never expiring.
                    result.update(powered_at=now_ts)
                    powered_at = now_ts
                silent_s = now_ts - powered_at
                if silent_s >= anlauf_frist_s(profile, voreinstellungen=voreinstellungen) and not kette_stoss_zurueckgehalten(stored, power_w, now_ts, baseline):  # 1b 27.09.2026: am Profil mit Umladefrist 60 min, sonst die Anlaufkarenz wie davor; Urteil Stufe 2 28.09.2026 F4: nie, solange ein Laufbeginn als Stoss zurueckgehalten wird (beides Dateiende)
                    failure = umladefrist_aus_felder(now_ts) if umladefrist_gilt(profile) else _failed_start_update(stored, now_ts)
                    attempts = failure.pop("_failed_attempts", 1)
                    result.update(failure)
                    result["_dispatch"] = "turn_off"
                    if not umladefrist_gilt(profile):  # 1b: das Ende der Umladefrist ist KEIN Fehlstart - kein Zaehler, keine Meldung
                        # Reported through the result dict rather than logged here: this function is pure and has no
                        # device name. The caller owns both the name and hass.
                        result["_failed_start"] = {
                            "silent_s": silent_s,
                            "attempts": attempts,
                            "gave_up": failure.get("state") != "armed",
                        }
            if cycle_started_at is not None and below_since is not None and ((now_ts - lauf_ruhe_ab({**stored, **result}, cycle_started_at, below_since, now_ts, program_stored)) / 60.0 >= ende_haltezeit_min({**stored, **result}, now_ts, program_stored) or ende_zeichen({**stored, **result}, cycle_started_at, below_since, now_ts, program_stored, profile=profile) or ende_knitterschutz({**stored, **result}, below_since, now_ts, profile=profile) or ende_nullwatt({**stored, **result}, below_since, now_ts)) and nachlauf_ende_erlaubt({**stored, **result}, profile, below_since, now_ts):  # 06.11.2026 ebenso 15 min bei 0 W (Block NULLWATT); 19.10. Ende sofort: ODER das Geraet zeigt sein Ende - IN der Klammer von nachlauf_ende_erlaubt, mit der Rolle (Dateiende); 30.10.2026 ebenso der Knitterschutz (Block KNITTERSCHUTZ-ZEICHEN)
                below_since = lauf_gutschrift_ende({**stored, **result}, below_since); duration_s = below_since - cycle_started_at
                result.update(
                    state="idle",
                    cycle_started_at=None,
                    below_baseline_since=None,
                    scheduled_start_utc=None,
                    scheduled_end_utc=None,
                    powered_at=None,
                    last_cycle_started_at=cycle_started_at,
                    last_cycle_ended_at=below_since,
                    last_cycle_duration_s=duration_s,
                )
                # Der Normalfall eines sauber zu Ende beobachteten Laufs - hier
                # entsteht der gelernte Energiewert (#188).
                result.update(_credit_cycle_energy({**stored, **result}, duration_s))
                result.update({} if ladung_wartet else {"_dispatch": "turn_off"})  # Regel P 27.09.2026: wartet eine Ladung (Stufe 2), bleibt die Dose am erkannten Ende an (Dateiende)
        # else: switch state unavailable/unknown - skip this tick, same reasoning as calibrating_learning above.
        result.update(ruhe_luecke_im_lauf(stored, result, switch_is_on, switch_confirmed_off, now_ts)); result.update(einschalten_nach_lauftakt(stored, result, switch_is_on, switch_confirmed_off, now_ts, lambda: str(stored.get("betriebsart") or "") != "jetzt" and _run_would_break_quiet(profile, planungszeile(stored, program_stored), now, planwerte(stored, program_stored, manual_duration_slots_override, voreinstellungen=voreinstellungen)["bloecke"], voreinstellungen=voreinstellungen)))  # 26.09.2026; 19.10. Ende sofort: davor der Lueckenstempel (beides Dateiende)

    # --- A (23.09.2026): der VIERTE Gutschriftpfad, im idle-Zweig ----------
    # Er steht HIER und nicht im idle-Zweig oben, aus einem gemessenen Grund: fertig_handlauf_endet fragt
    # result["state"], und das setzt erst das setdefault darunter - im idle-Zweig traegt result den Schluessel
    # noch nicht, die Gutschrift fiele also NIE aus (gemessen 23.09.2026). Deshalb zieht das setdefault hier
    # herauf; fuer lauf_spalten_nach_takt und fertigmeldung_nach_takt ist das Zeichen fuer Zeichen dasselbe,
    # sie lesen result danach. Und er steht VOR dem Block darunter, damit dieser ihn ohne eine Zeile Sonderweg
    # mitnimmt - genau wie sein Kommentar es einlaedt.
    result.setdefault("state", state)
    _hl_gutschrift = handlauf_gutschrift(stored, result, switch_confirmed_off) if state == "idle" else {}
    if _hl_gutschrift:
        result.update(_hl_gutschrift)
        # Derselbe Anlass, dieselbe Bedingung wie in running: was als Laufdauer zaehlt, zaehlt auch als
        # Laufenergie (#188). Sie liefert _lauf_kwh / _lauf_spitze_w fuer den Block darunter und leert die
        # drei Energiespalten selbst.
        result.update(_credit_cycle_energy({**stored, **result}, _hl_gutschrift["last_cycle_duration_s"]))
    elif state == "idle":
        result.update(handlauf_energie_leeren(stored, result))  # kein Merker mehr, keine Gutschrift: nichts stehen lassen (R7)
        result.update(handlauf_wahl_verbraucht(stored, result, switch_confirmed_off, now_ts, program_stored))  # A3b: ein zu kurzer, aber VOLLSTAENDIGER Lauf verbraucht die Wahl (Dateiende)

    # --- Umbau Stufe 2: die Programmwahl auswerten -------------------------
    # EINE Stelle fuer alle drei Gutschriftpfade. last_cycle_duration_s wird
    # genau dann in result geschrieben, wenn in DIESEM Tick ein Zyklus fertig
    # geworden ist - von _credit_learning_cycle (:1618) und von den beiden
    # Wegen im running-Zweig (:2612, :2697), sonst nirgends. Sich daran zu
    # haengen ist billiger und sicherer, als drei Zweige einzeln anzufassen:
    # ein vierter Gutschriftpfad wuerde hier automatisch mitlaufen.
    _gewaehlt = gewaehltes_programm(stored, now_ts)
    if "last_cycle_duration_s" in result:
        if zyklus_zu_kurz(result.get("last_cycle_duration_s")):
            # Sichtbar verwerfen statt still. Waechst dieser Zaehler, ist genau
            # der ungemessene Fall eingetreten - ein echtes Programm unter der
            # Grenze - und es ist eine Zeile in der Geraetekachel statt eines
            # Programms, das nie fertig lernt.
            result["discarded_short_cycles"] = int(
                _number(stored.get("discarded_short_cycles")) or 0
            ) + 1
        elif _gewaehlt is not None:
            # Der Tick schreibt das in die Programmzeile; _step_device bleibt
            # eine reine Funktion und sagt nur, WAS zu tun ist.
            result["_program_credit"] = {
                "programm_id": _gewaehlt,
                "duration_s": result["last_cycle_duration_s"], "kwh": result.get("_lauf_kwh"), "spitze_w": result.get("_lauf_spitze_w"), **pause_credit_felder(stored, result, now_ts, program_stored, profile=profile),
            }
        else:
            # Lang genug, aber ohne gueltige Wahl: der Lauf war echt und hat
            # trotzdem nichts gelehrt. Seit der Betreiberabsprache vom
            # 03.09.2026 ("vorher die Programme auswaehlen") ist das der neue
            # stille Ausfall - die Maschine laeuft, die Kachel sieht normal
            # aus, und die Programmzeile bleibt leer. Ein VERGESSEN muss
            # auffallen; ein Handlauf ohne Wahl ist weiterhin erlaubt, er wird
            # nur nicht mehr verschwiegen.
            result["runs_without_program"] = int(
                _number(stored.get("runs_without_program")) or 0
            ) + 1
            result["last_run_without_program_at"] = now_ts
        # Geleert wird IMMER - auch ohne gueltige Wahl und auch dann, wenn
        # nichts gelernt wurde. Die Wahl beschreibt EINEN Lauf. Bliebe sie
        # stehen, erbte der naechste sie, und ein falsch einsortierter Lauf ist
        # unsichtbar, waehrend ein fehlender es nicht ist.
        result.update(selected_program_id=None, selected_program_at=None, **pause_geraet_felder(stored, result, now_ts, program_stored, endtakt_w=power_w if switch_is_on else None))  # Regel P 27.09.2026: Geraetewerte; 19.10. Ende sofort: die Endtakt-Lesung nur mit Dose AN (beides Dateiende)
    elif _gewaehlt is None and (stored.get("selected_program_id") or None):
        # Abgelaufen oder ohne Zeitstempel. gewaehltes_programm ignoriert die
        # Wahl nur - weggeraeumt wird sie hier, sonst stuende sie fuer immer in
        # der Geraetekachel und der Bediener hielte sie fuer gueltig.
        result.update(selected_program_id=None, selected_program_at=None)

    if _hl_gutschrift and result.get("_dispatch") is None and not ladung_wartet and handlauf_aus_nach_gutschrift(stored, result, power_w, now_ts, program_stored, profile=profile):  # Regel P 27.09.2026: wartet eine Ladung, kein Aus (Dateiende)
        # A2 (Betreiberentscheidung 23.09.2026): "fertig heisst Dose aus" gilt jetzt auch fuer den Handlauf - aber
        # nur fuer den GEWERTETEN, und "gewertet" verlangt seit der Nacharbeit einen BELEG, dass das Programm um ist
        # (Dateiende, A2 BRAUCHT EINEN BELEG). Ein Schaltbefehl, den dieser Takt schon hat, bleibt stehen: ein frisch
        # gedruecktes "Laden" (turn_on) darf A2 nicht ueberschreiben, der manuelle Eingriff steht ueber allem (18.09.2026).
        result["_dispatch"] = "turn_off"
    result.update(lauf_spalten_nach_takt(stored, result)); result.update(fertigmeldung_nach_takt(stored, result, profile, switch_confirmed_off, now_ts)); result.update(ende_erkannt_nach_takt(stored, result, profile, now_ts, program_stored)); result.update(umladefrist_nach_takt(stored, result))  # 1a/1b 27.09.2026 (Dateiende). Laufbeleg/Gutschriftende nur solange ein Lauf da ist (15.09.2026); die Fertigmeldung am selben Ort, nach BEIDEN Wegen (16.09.2026) - beides Dateiende
    return kette_nach_takt(stored, gleichlauf_nach_takt(stored, result, profile, switch_is_on, power_w, now, manual_override, planwerte(stored, program_stored, manual_duration_slots_override, voreinstellungen=voreinstellungen)["bloecke"], planungszeile(stored, program_stored), search_window_hours, voreinstellungen=voreinstellungen), profile, switch_is_on, switch_confirmed_off, power_w, now_ts, ladung_wartet)  # Stufe 2 28.09.2026: Wunsch "danach trocknen" und Umladefrist am Trocknerende; Stufe 3 29.09.2026: davor Pausenmessung und Gleichlauf (beides Dateiende)


class HomeAssistantFoxplugsData:
    """Automate FOXplugs (Shelly-controlled appliances) price-based scheduling."""

    def __init__(
        self,
        hass: Any,
        entry: Any,
        forecast_data: Any = None,
        foxdure_data: Any = None,
    ) -> None:
        self._hass = hass  # FOXhome: die Anbindung (Anbindung am Dateiende), genau die Oberflaeche, die dieses Modul benutzt
        self._entry = entry  # FOXhome: ein Objekt mit options wie der ConfigEntry (takt und hauptschalter_frisch lesen sie)
        # FOXhome: dynergie_data ist weg - es trug nur den Preis (price_ok) des toten Ladegeraet-Zweigs.
        # #188: die Solarprognose, aus der die Fensterwahl ihre erwartete
        # direkte Deckung rechnet - dasselbe Objekt, das FOXdure bekommt
        # (__init__.py reicht native_forecast an beide).
        self._forecast_data = forecast_data
        # #188: FOXdure als OBJEKT, nicht ueber seinen Sensor. Der Umweg ueber
        # die Entitaet waere hier eine Falle: __init__.py laesst die
        # Coordinator-Runde (in der foxdure garantiert vor foxplugs laeuft)
        # VOR async_forward_entry_setups laufen - beim allerersten Tick nach
        # jedem Neustart gibt es also noch gar keine Sensor-Entitaeten. Ein
        # beladenes, armiertes Geraet ueberlebt den Neustart in der SQLite-
        # Tabelle, und "keine Hausdaten" haette es genau dann sofort und im
        # Dunkeln gezuendet - der Fall, gegen den #188 gebaut ist. Das
        # Objekt hat seine last_summary zu diesem Zeitpunkt schon.
        self._foxdure_data = foxdure_data
        self.last_summary: dict[str, Any] = {}
        self._voreinstellungen_gemeldet: set[tuple[str, str]] = set()  # Stufe 3e: ungueltige Voreinstellungen, je Instanz einmal
        self._klassen_gemeldet: set[tuple[str, str]] = set()  # Stufe 3b: liegengelassene Geraete, je Instanz einmal im Log
        # FOXhome: _coordinator, _device_unsub und _tracked_entity_ids gehoerten zu den Lauschern in HA (weg, siehe takt).

    def takt(self) -> dict[str, Any]:
        """FOXhome: ein Takt ohne HA, an der Stelle von async_update (FOXcore ha_foxplugs.py:3188-3197).

        Wie dort: die Optionen des Eintrags lesen, die Geraeteliste parsen und _tick rechnen lassen; zurueck kommt dasselbe
        {"foxplugs": ...}. Die intern gelesenen Entitaeten (in FOXcore resolve_internal_reads auf der Registry, hier bis Stufe 3f
        die Anbindung interne_ids) gibt es seit Stufe 3f nicht mehr: gelesen wurde nur noch FOXcores FOXdure-Status als Rueckfall
        fuer eine leere Zusammenfassung, und den gibt es ohne FOXcore nicht. Was async_update daneben tat, gehoert zu HA und fehlt hier: die Lauscher auf Dose
        und Leistung (async_setup_device_listeners, async_unload, _sync_device_listeners - die Integration ruft takt() bei
        jedem Wechsel selbst, ab Stufe 3) und die Meldung fehlender interner Entitaeten an den Integrationswaechter.
        """
        config = _foxplugs_config(self._entry)
        liegen: list[dict[str, Any]] = []
        devices = _parse_foxplugs_devices(config.get("foxplugs_devices"), liegen)
        self._klassen_melden(liegen)
        self._voreinstellungen_melden(devices)
        result = self._tick(config, devices, liegen)
        snapshot = {"foxplugs": result}
        self.last_summary = result.get("summary") or {}
        return snapshot

    def _voreinstellungen_melden(self, devices: list[dict[str, Any]]) -> None:
        """Stufe 3e: ungueltige Voreinstellungen eines Geraets einmal je Instanz ins Log - es gelten die Werte der Klasse."""
        for g in devices:
            fehler = g.get("voreinstellungen_fehler")
            if not fehler:
                continue
            schluessel = (g["switch_entity_id"], "; ".join(fehler))
            if schluessel in self._voreinstellungen_gemeldet:
                continue
            self._voreinstellungen_gemeldet.add(schluessel)
            _LOGGER.warning("FOXdev: %s (%s) hat ungueltige Voreinstellungen (%s) - es gelten die Werte der Klasse",
                            g["name"], g["switch_entity_id"], "; ".join(fehler))

    def _klassen_melden(self, liegen: list[dict[str, Any]]) -> None:
        """Stufe 3b: ein Geraet ohne eine der drei Klassen einmal je Instanz ins Log (nach einem Neustart wieder einmal). Seit 0.21.0
        nicht das Ueberschussgeraet (Waermepumpe, Heizung): es liegt hier mit Absicht, ueberschuss_eigen.py schaltet es."""
        from .ueberschuss import KLASSE as UEBERSCHUSS_KLASSE

        for g in liegen:
            if g["profile"] == UEBERSCHUSS_KLASSE:
                continue
            schluessel = (g["switch_entity_id"], g["profile"])
            if schluessel in self._klassen_gemeldet:
                continue
            self._klassen_gemeldet.add(schluessel)
            _LOGGER.warning(
                "FOXdev: %s (%s) hat keine der drei Klassen (%s), sondern %r - das Geraet bleibt liegen",
                g["name"], g["switch_entity_id"], ", ".join(sorted(FOXPLUGS_PROFILES)), g["profile"],
            )

    def _tick(
        self, config: dict[str, Any], devices: list[dict[str, Any]],
        liegen: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Run one FOXplugs update tick under foxplugs_store's process-wide lock.

        Holds _STATE_LOCK for the whole call (not just each individual store
        call) - _tick_locked reads each device's state at the top of its loop
        iteration and only writes it back after a potentially-blocking switch
        dispatch, computing the write from what it read. Without the lock
        spanning that whole span, a manual-override dashboard click landing
        mid-iteration would have its change silently reverted by this tick's
        write of its now-stale snapshot.
        """
        with self._hass.riegel:  # FOXhome: der Riegel der Ablage, eingesteckt (geraete_ablage.RIEGEL)
            return self._tick_locked(config, devices, liegen)

    def _tick_locked(
        self, config: dict[str, Any], devices: list[dict[str, Any]],
        liegen: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        store = FoxcoreFoxplugsStore(self._hass); programmliste_laden(store)  # Stufe 4: die Laufzeitliste aus der Ablage, je Takt (Dateiende)
        active = _bool_setting(config, "foxplugs_active"); handbetrieb_seit = hauptschalter_seit(store, active)  # 01.10.2026 Hauptschalter: nur fuer die Lage (Dateiende)
        dry_run = _bool_setting(config, "foxplugs_dry_run")
        search_window_hours = _number(config.get("search_window_hours")) or DEFAULT_SETTINGS["search_window_hours"]

        # #188: die Fremddaten der Fensterwahl nach Solardeckung, einmal je
        # Tick eingesammelt und als Schluesselwortargumente an _step_device
        # gereicht, damit
        # _step_device eine reine Funktion bleibt und ohne Home Assistant
        # testbar ist.
        #
        # Beide Quellen sind OBJEKTE, nicht Entitaeten - siehe den Kommentar
        # bei self._foxdure_data im Konstruktor: der erste Tick nach jedem
        # Neustart laeuft, bevor es ueberhaupt Sensor-Entitaeten gibt. Den
        # Rueckfall auf FOXcores Sensor (falls FOXdure einmal nicht
        # durchgereicht war) gibt es seit Stufe 3f nicht mehr (FOXhome).
        solar_kwh_by_hour_utc, solar_forecast_days = parse_solar_forecast(self._forecast_data)
        foxdure_summary = getattr(self._foxdure_data, "last_summary", None)
        if not isinstance(foxdure_summary, dict):
            foxdure_summary = {}  # FOXhome, Stufe 3f: leer bleibt leer (bis dahin FOXcores foxdure_status)
        house_profile_kw = foxdure_summary.get("hourly_consumption_profile_kw")
        if not isinstance(house_profile_kw, list) or len(house_profile_kw) != 24:
            house_profile_kw = None
        fallback_house_kw = _number(foxdure_summary.get("avg_house_consumption_kw"))
        day_balance = foxdure_summary.get("day_balance")
        if not isinstance(day_balance, dict):
            day_balance = None
        # #192: die SOC-abhaengige Abgabedecke der Speicherflotte, aus
        # derselben schon gelesenen Zusammenfassung. Bewusst KEINE eigene
        # Rechnung hier: sie steht seit #194 in ha_foxdure.py, wo die
        # Geraetezeilen entstehen - eine Groesse, eine Rechenstelle. Und
        # bewusst ueber die Zusammenfassung/den Sensor statt ueber einen
        # Modulimport: die Gegenrichtung (FOXdure rechnet laufende
        # FOXplugs-Last aus seinem Entladebedarf heraus) macht es genauso, und
        # nur so kann im Tick keine zirkulaere Abhaengigkeit entstehen - beide
        # Seiten lesen einen bereits veroeffentlichten Zustand, keine laufende
        # Rechnung.
        fleet_ceiling_w = _number(foxdure_summary.get("fleet_discharge_ceiling_w"))

        now = dt_util.utcnow()
        # One-way serialisation (PROFILE_WAITS_FOR_DRYER): resolved once, before
        # the loop, so every washing machine in this tick sees the same answer
        # no matter what order the devices happen to come in.
        # Seit die Menge leer ist (Betreiber 02.09.2026), waere die Schleife
        # darunter ein Datenbanklesen je Geraet und Takt fuer ein Ergebnis, das
        # niemand liest. Der Wachposten bleibt stehen, er wird nur nicht mehr
        # bezogen.
        dryer_running = False
        for _candidate in devices:
            if (_candidate.get("profile") or "") not in PROFILE_RUNS_IMMEDIATELY:
                continue
            _candidate_key = device_key_for(_candidate)
            if not _candidate_key or not store.get_device_enabled(_candidate_key):
                # A disabled device's state machine does not advance at all (see
                # the gate below), so its row can sit at "running" forever - it
                # must not block a washing machine forever along with it.
                continue
            _row = store.get_device_state(_candidate_key) or {}
            _row_state = _row.get("state")
            if _row_state == "running":
                # "pause" does NOT stop a dryer that is already running (the
                # running branch never evaluates the override), so a paused-
                # but-physically-running dryer still blocks the washers -
                # checking the override BEFORE the state let a washing
                # machine start alongside it and rip the fleet's discharge
                # ceiling (H1, 2026-08-13: 2177 + 696 W > 2800 W max).
                _switch = self._hass.states.get(_candidate.get("switch_entity_id") or "")
                if _switch is not None and _switch.state == "off":
                    # Frozen "running" row with the relay demonstrably off.
                    continue
                dryer_running = True
                break
            if _row_state in ("armed", "scheduled") and _row.get("manual_override") != "pause":
                # A released dryer has no window - it starts within one or two
                # ticks. Counting only "running" would let a washing machine
                # slip through that gap and the two would run in parallel.
                # Only HERE does "pause" release the washers: a paused dryer
                # sits in "armed" indefinitely by design.
                dryer_running = True
                break
        device_summaries: list[dict[str, Any]] = []; _kette = kette_vor_schleife(self, store, devices, now, active, sonne=(solar_kwh_by_hour_utc, solar_forecast_days, house_profile_kw, fallback_house_kw))  # Stufe 2 28.09.2026: Waschen -> Trocknen, aufgeloest wie dryer_running, im EIGENEN try/except; Stufe 3 29.09.2026: die Sonne fuer den Gleichlauf (beides Dateiende)
        for device in devices:
          try:  # D 16.09.2026: ein Fehler bei EINEM Geraet nimmt die uebrigen nicht mit. Zwei Leerzeichen Einzug, damit keine Zeile des Rumpfs sich aendert (Dateiende)
            device_key = device_key_for(device)
            if not device_key:
                continue
            switch_entity_id = device["switch_entity_id"]
            switch_state = self._hass.states.get(switch_entity_id)
            switch_is_on = switch_state is not None and switch_state.state == "on"
            switch_confirmed_off = switch_state is not None and switch_state.state == "off"
            power_w = _first_number(self._hass, device["power_entity_id"])
            stored = hauptschalter_vor_schritt(self, store, device, device_key, active, dry_run, switch_is_on, switch_confirmed_off)  # 01.10.2026 Hauptschalter: AUS-/EIN-Uebergang und das EINE Einschalten, bei EIN ohne Uebergang nur das Lesen (Dateiende)
            manual_override = (stored or {}).get("manual_override")
            device_enabled = store.get_device_enabled(device_key); sperre_scharf = store.get_sperre_aktiv(device_key)  # 1b-2 Baustufe 3
            allow_battery_supply = store.get_allow_battery_supply(device_key)
            profile = device.get("profile") or ""

            # The master switch is a real e-stop, like FOXdure's
            # emergency_stop: while off, the state machine doesn't advance at
            # all (no calibration progress, no arm-pulse detection, nothing)
            # rather than just suppressing the final relay dispatch - a
            # "paused" appliance shouldn't silently keep learning or arming
            # itself in the background. device_enabled is the same kind of
            # gate, just per-device instead of household-wide (see the
            # dashboard's left photo badge) - a device the user hasn't opted
            # back into FOXplugs participation gets the identical treatment.
            result: dict[str, Any] = {}
            plan_note: str | None = None
            plan_detail: dict[str, Any] | None = None
            if (active or profile in HAUPTSCHALTER_PROFILE) and device_enabled:  # 01.10.2026: bei AUS laeuft der Takt eines Programmgeraets als Handbetrieb weiter (Dateiende)
                result = _bedienschritt(device,  # 1b-2: Vorstufe am Dateiende, dann _step_device
                    now=now,
                    switch_is_on=switch_is_on,
                    switch_confirmed_off=switch_confirmed_off,
                    power_w=power_w,
                    stored=stored,
                    manual_override=manual_override,
                    search_window_hours=search_window_hours,
                    manual_duration_slots_override=device.get("manual_duration_slots_override"),
                    profile=profile,
                    dryer_running=dryer_running,
                    solar_kwh_by_hour_utc=solar_kwh_by_hour_utc,
                    solar_forecast_days=solar_forecast_days,
                    house_profile_kw=house_profile_kw,
                    fallback_house_kw=fallback_house_kw,
                    day_balance=day_balance,
                    fleet_ceiling_w=fleet_ceiling_w, program_stored=auftrags_programmzeile(store, device_key, stored, now), sperre_aktiv=sperre_scharf, ladung_wartet=_kette["ladung_wartet"].get(device_key),  # Stufe 2 28.09.2026 (Dateiende)
                )
                dispatch = hauptschalter_nach_schritt(active, stored, result, device, switch_is_on, switch_confirmed_off, power_w, now)  # 01.10.2026: bei EIN ohne Uebernahme result.pop("_dispatch", None), bei AUS nie ein Schaltwunsch (Dateiende)
                if dispatch:
                    service = "turn_on" if dispatch == "turn_on" else "turn_off"
                    if dry_run:
                        _LOGGER.info(
                            "[DRY RUN] FOXplugs would %s %s (%s)", service, device["name"], switch_entity_id
                        )
                    elif hauptschalter_frisch(self, active, device, service):  # F3 01.10.2026: vor JEDEM Schaltaufruf die Option frisch (Dateiende)
                        self._hass.services.call(
                            "switch", service, {"entity_id": switch_entity_id}, blocking=True
                        )
                # A start that produced no cycle used to be completely silent:
                # this module had exactly one log call, so when the dishwasher
                # was cut after 43 s on 2026-08-13 and then stood still for
                # 2 h 39 min, the log had nothing to show for it.
                failed_start = einschaltfehler_melden(self._hass, device, device_key, result.pop("_failed_start", None), dry_run)  # 26.09.2026: ein verlorenes Einschalten meldet sich mit eigenem Satz (Dateiende)
                if failed_start is not None and failed_start.get("gave_up"):
                    _LOGGER.error(
                        "FOXplugs: %s drew no power for %.0f s after switching on, %d attempts -"
                        " giving up. The appliance is loaded but its program does not appear to be"
                        " running.",
                        device["name"],
                        failed_start["silent_s"],
                        failed_start["attempts"],
                    )
                    if not dry_run:
                        startfehler_meldung_sicher(self._hass, device_key,  # M3 16.09.2026: wirft sie, wird die Zeile trotzdem geschrieben (Dateiende)
                            "persistent_notification",
                            "create",
                            {
                                "title": "FOXplugs",
                                "message": (
                                    f"{device['name']} ließ sich nicht starten"
                                    f" ({failed_start['attempts']} Versuche). Das Gerät ist beladen,"
                                    " aber sein Programm läuft offenbar nicht – bitte am Gerät"
                                    " nachsehen."
                                ),
                                "notification_id": f"foxplugs_start_failed_{device_key}",
                            },
                            blocking=True,
                        )
                elif failed_start is not None:
                    _LOGGER.warning(
                        "FOXplugs: %s drew no power for %.0f s after switching on (attempt %d of %d)"
                        " - back to 'armed', re-planning in %.0f min instead of dropping the job",
                        device["name"],
                        failed_start["silent_s"],
                        failed_start["attempts"],
                        FAILED_START_MAX_ATTEMPTS,
                        FAILED_START_COOLDOWN_MINUTES,
                    )
                plan_note = result.pop("_plan_note", None)
                # #188: die Zahlen HINTER der Notiz (erwartete Deckung,
                # erwarteter Laufverbrauch, die beiden Nachtbedingungen
                # einzeln). Muss wie _plan_note vor der "_"-Saeuberung unten
                # herausgeholt werden - set_device_state baut sein SQL aus den
                # result-Keys, ein Streuner sprengt das INSERT.
                plan_detail = result.pop("_plan_detail", None)
                if result.pop("_armed_backfilled", False):
                    _LOGGER.info(
                        "FOXplugs: %s had no release timestamp yet - anchoring its window on now."
                        " A machine that has been standing may be scheduled from here on.",
                        device["name"],
                    )
                if plan_note == "run_hard_limit":
                    _LOGGER.error(
                        "FOXplugs: %s hit the absolute run limit and was switched off - cycle-end"
                        " detection never fired (dead power sensor or an unavailable switch?)",
                        device["name"],
                    )
                # Umbau Stufe 2: die Gutschrift je Programm. Wie _plan_note vor
                # der "_"-Saeuberung herausholen - und wie dort steht die
                # ENTSCHEIDUNG in _step_device, die SCHREIBUNG hier. Die
                # Zustandsmaschine bleibt eine reine Funktion.
                program_credit = result.pop("_program_credit", None); fertig = fertig_mit_frueh(result.pop("_fertig", None), result.pop("_frueh_gemeldet", False)); ende_erkannt = result.pop("_ende_erkannt", None)  # 1a 27.09.2026 (Dateiende); die Fertigmeldung wie _dispatch aus dem Ergebnis holen - gefeuert wird sie unten, NACH dem Schreiben (Dateiende)
                # Anything still prefixed with "_" is an internal signal, not a
                # column - set_device_state builds its SQL from these keys, so a
                # stray one would blow up the INSERT for the whole device.
                for _private_key in [k for k in result if k.startswith("_")]:
                    result.pop(_private_key, None)
                store.set_device_state(device_key, **result); fertigmeldung_melden(self._hass, fertig, device, device_key, dispatch, dry_run); ende_erkannt_melden(self._hass, ende_erkannt, device, device_key)  # 1a 27.09.2026: das fruehe Signal ebenso NACH dem Schreiben. F6 16.09.: das Feuern nimmt die uebrigen Geraete dieses Takts nicht mit
                if program_credit is not None:  # D 16.09.2026: HINTER der Geraetezeile - wirft deren Schreiben, fehlt der Lernwert, statt im naechsten Takt doppelt zu stehen (Dateiende)
                    _pid = str(program_credit["programm_id"])
                    store.set_program_state(
                        device_key,
                        _pid,
                        **_credit_program_cycle(
                            store.get_program_state(device_key, _pid),
                            float(program_credit["duration_s"]),
                        ),
                        updated_at_utc=now.isoformat(), **_credit_program_energy(store.get_program_state(device_key, _pid), program_credit, now.timestamp()), **_credit_program_pause(store.get_program_state(device_key, _pid), program_credit),
                    )

            def _merged(key: str) -> Any:
                return result[key] if key in result else (stored or {}).get(key)

            new_state = result.get("state", (stored or {}).get("state") or "calibrating_standby")
            if not device_enabled:
                # Always shows as explicitly disabled, regardless of
                # whatever state happened to be stored from before the
                # device was opted out - never a stale "Bereit"/"Kalibrierung..."
                # label that would misleadingly suggest it's still doing
                # something.
                new_state = "disabled"
            # Einmal rechnen, dann WOERTLICH in die Zeile schreiben. Nicht als
            # **-Auspacken: der Kachelvertrag in tests/test_foxplugs_step.py
            # sucht Zeichenketten-Schluessel im Syntaxbaum und saehe entpackte
            # Felder NICHT - der Riegel waere gruen, ohne etwas zu pruefen.
            # Genau diese Blindstelle hat am 03.09.2026 zugeschlagen:
            # failed_start_count existierte, wurde aber nie veroeffentlicht.
            startanzeige = startversuch_anzeige(
                {**(stored or {}), **result}, now.timestamp()
            )
            # EINE Abfrage je Geraet und Takt, nicht eine je Programm. Leer,
            # solange das Geraet noch kein Programm gefahren hat.
            programmzeilen = store.all_program_states(device_key)
            grundlast = grundlast_anzeige({**(stored or {}), **result}, now.timestamp())
            # Einmal je vorhandener Programmzeile, nicht einmal je Stammzeile.
            spannen = {_pid: _gelernte_spanne(_zeile.get("cycles_logged_json")) for _pid, _zeile in programmzeilen.items()}
            # Stufe 1a: je Programm, womit der Planer rechnen wuerde, wenn es gewaehlt ist (planwerte).
            plaene = {_z["id"]: planwerte({**(stored or {}), **result}, programmzeilen.get(_z["id"]), device.get(
                "manual_duration_slots_override"), profile, voreinstellungen=voreinstellungen_von(device)) for _z in programmliste(device_key)}  # Stufe 4: Laufzeitliste
            device_summaries.append(
                {
                    "device_key": device_key,
                    "name": device["name"],
                    "profile": profile,
                    "state": new_state,
                    # Why an armed device is not scheduled right now
                    # ("waiting_for_dryer" / "no_window" /
                    # "rolled_to_next_window"). Without this, "doing nothing"
                    # and "a rule is holding it back" look identical from
                    # outside - which is exactly how the 2026-08-13 dishwasher
                    # stall stayed invisible for 2 h 39 min.
                    # #188: plan_note ist DAUERHAFT geworden. `plan_note` ist
                    # die Notiz DIESES Ticks (und die einzige Quelle fuer die
                    # Zweige ausserhalb von "armed"); sobald der Lauf geplant
                    # ist, laeuft die Zustandsmaschine tickweise woanders
                    # durch und die Begruendung waere 20 Sekunden nach der
                    # Entscheidung fuer immer weg - womit der Abnahmenachweis
                    # der Aufgabe ("plan_note der Geraetezeile") gar nicht
                    # durchfuehrbar waere. Deshalb faellt es auf die
                    # gespeicherte Spalte zurueck, aber nur solange ueberhaupt
                    # ein Vorgang laeuft: an einem frisch beladenen Geraet darf
                    # keine Notiz von gestern kleben.
                    "plan_note": veroeffentlichte_plannotiz(
                        plan_note,
                        _merged("plan_note"),
                        new_state,
                    ),
                    # #188: die Rechnung hinter der Notiz - erwartete direkte
                    # Solardeckung des gewaehlten Blocks, erwarteter
                    # Laufverbrauch und, bei einem dunklen Fenster, die beiden
                    # Nachtbedingungen EINZELN (overflow_expected /
                    # refill_sufficient) statt zu einer Zahl verrechnet. Ohne
                    # das waere "warum liegt die Waesche noch da" wieder nur
                    # aus dem Log zu beantworten. "devices" ist per
                    # _unrecorded_attributes von der Recorder-Historie
                    # ausgenommen (#238), das kostet also keine Datenbank.
                    # Nur der Tick, der PLANT, fuellt es - die dauerhafte
                    # Begruendung steht in plan_note/plan_solar_kwh darunter.
                    "plan_detail": plan_detail,
                    # Die erwartete direkte Solardeckung des GEWAEHLTEN Blocks,
                    # aus derselben persistierten Quelle - die Zahl, an der die
                    # Wahl nachrechenbar ist.
                    "plan_solar_kwh": (
                        _merged("plan_solar_kwh") if new_state in ("scheduled", "running") else None
                    ),
                    "enabled": device_enabled,
                    "allow_battery_supply": allow_battery_supply,
                    "manual_override": _merged("manual_override"),
                    "arm_requested_at": _merged("arm_requested_at") if new_state == "idle" else None,
                    "standby_baseline_w": _merged("standby_baseline_w"),
                    "learned_duration_minutes": _merged("learned_duration_minutes"),
                    "learned_slots": _merged("learned_slots"),
                    "manual_duration_slots_override": device.get("manual_duration_slots_override"),
                    "cycles_learned": len(_load_cycles(_merged("cycles_logged_json"))),
                    # Stufe 1a (11.09.2026): die fertige Lage - die Karte zeichnet sie, sie rechnet nichts.
                    "lage": geraetelage(new_state, stored, result, programmzeilen, device, now, power_w, plan_note, active, sperre_scharf, search_window_hours, switch_is_on=switch_is_on if (switch_is_on or switch_confirmed_off) else None, kette=_kette["lage"], handbetrieb=not active and device_enabled and profile in HAUPTSCHALTER_PROFILE),  # kette: Stufe 2 28.09.2026; handbetrieb 01.10.2026 (beides Dateiende)
                    # Umbau Stufe 2, fuer die Geraetekachel. Drei Felder, alle nur zum ANZEIGEN - keine
                    # Entscheidung dieses Moduls liest sie zurueck.
                    # "programme" kommt aus der Programmliste (Stufe 4) und nicht aus den
                    # Lernzeilen: die Karte soll waehlen koennen, BEVOR ein Programm
                    # je gelaufen ist. Ein Geraet ohne Programme bekommt eine
                    # leere Liste - das ist kein Fehlerfall (Trockner 1 laeuft
                    # im Haus mit, gehoert aber nicht zu FOXplugs).
                    #
                    # Reihenfolge = Reihenfolge der Liste (reihenfolge, neu Angelegtes
                    # am Ende) = Reihenfolge der Blende. Der Dashboard-Chat verlaesst
                    # sich darauf. Ausgeblendete stehen mit ausgeblendet True darin.
                    # Seit 04.09.2026 stehen die GELERNTEN Werte daneben. Bis
                    # dahin wurden sie berechnet, gespeichert und nirgends
                    # gezeigt: um zu sehen, ob eine Gutschrift gebucht war,
                    # musste jemand die Datei auf der Box mit sqlite3 oeffnen.
                    # None heisst "dieses Programm ist noch nie gelaufen" und
                    # ist kein Fehlerfall - genau daran sieht die Karte, welche
                    # Stellung noch keine Erfahrung hat.
                    #
                    # Damit steht die Nennspanne des Herstellers neben der
                    # gemessenen Dauer, und der Unterschied ist ablesbar statt
                    # erklaerungsbeduerftig: die Zeitprogramme des Trockners
                    # messen laenger als sie heissen (Nachlaufphase), die
                    # Spuelmaschine kuerzer als der Prospektwert.
                    "programme": [
                        {
                            "id": zeile["id"], "ausgeblendet": bool(zeile["ausgeblendet"]), "quelle": zeile["quelle"],  # Stufe 4 (Dateiende)
                            "name": zeile["name"],
                            "stellung": zeile["stellung"],
                            "dauer_min_von": zeile["dauer_min_von"],
                            "dauer_min_bis": zeile["dauer_min_bis"],
                            "gelernt_min": _number((programmzeilen.get(zeile["id"]) or {}).get("learned_duration_minutes")),
                            "gelernt_bloecke": _number((programmzeilen.get(zeile["id"]) or {}).get("learned_slots")),
                            "gelernte_zyklen": _laeufe(programmzeilen.get(zeile["id"])),
                            # Stufe 1a (11.09.2026): womit der PLANER dieses Programm rechnen wuerde, wenn
                            # es gewaehlt ist - dieselbe Zahl, die er dann nimmt (planwerte). dauer_quelle
                            # sagt, woher sie kommt: "programm" (eigene Laeufe), "geraet" (noch keiner, dann
                            # das Geraetemittel), "hand" (Handvorgabe) oder "keine". Die Karte zeigte bis
                            # hierhin die Hersteller-Obergrenze - eine dritte Dauer, nach der niemand plant.
                            "dauer_plan_min": plaene[zeile["id"]]["dauer_min"],
                            "dauer_quelle": plaene[zeile["id"]]["quelle"],
                            # Energie und Spitze JE PROGRAMM, gelernt ab Stufe 1a. Gelesen werden sie erst mit
                            # den Lastprofilen; Nachtregel und Flotte rechnen bis dahin mit Geraetewerten.
                            "gelernt_kwh": _number((programmzeilen.get(zeile["id"]) or {}).get("learned_cycle_kwh")),
                            "gelernt_spitze_w": _number((programmzeilen.get(zeile["id"]) or {}).get("learned_peak_power_w")),
                            "zuletzt_gelaufen": _als_iso((programmzeilen.get(zeile["id"]) or {}).get("last_run_at")),
                            # Die BEOBACHTETE Spanne, nicht nur ihr Mittel.
                            # Beim ersten Trocknerlauf (04.09.2026) war das Programm
                            # kuerzer als angenommen, weil weniger Waesche drin war - Schranktrocken lief
                            # 76,9 min gegen 136 und 146 min der frueheren
                            # Laeufe. DASSELBE Programm, halbe Beladung, fast
                            # halbe Zeit.
                            #
                            # Die Beladung misst dieses Modul nicht und kann es
                            # nicht. Ein Mittelwert allein wiederholte deshalb
                            # je Programm genau den Fehler, den der eingefrorene
                            # Geraetewert eine Ebene hoeher macht: eine Zahl,
                            # die keinen ihrer Laeufe beschreibt. Von bis sagt,
                            # wie weit die Streuung wirklich geht.
                            # WOERTLICH, nicht als **-Auspacken: der
                            # Kachelvertrag sucht Zeichenketten-Schluessel im
                            # Syntaxbaum. Beim ersten Anlauf standen diese zwei
                            # Felder hier entpackt - der Riegel war gruen und
                            # haette ihr Verschwinden nicht gesehen. Dieselbe
                            # Falle wie bei den Startversuchsfeldern zwei
                            # Stunden vorher, im selben Modul.
                            "gelernt_von_min": (spannen.get(zeile["id"]) or {}).get(
                                "gelernt_von_min"
                            ),
                            "gelernt_bis_min": (spannen.get(zeile["id"]) or {}).get(
                                "gelernt_bis_min"
                            ), "vorschlag_min_von": programm_vorschlag(programmzeilen.get(zeile["id"]))["vorschlag_min_von"],
                        "vorschlag_min_bis": programm_vorschlag(programmzeilen.get(zeile["id"]))["vorschlag_min_bis"]}  # Stufe 4: gemessene Dauer als Vorschlag (Dateiende)
                        for zeile in programmliste(device_key)
                        if zeile["device_key"] == device_key
                    ],
                    # Was gerade gewaehlt IST. Ohne dieses Feld muesste die
                    # Karte sich ihren eigenen Zustand merken, und der driftet.
                    "programm_gewaehlt": _merged("selected_program_id"),
                    "gewaehlt_seit": _merged("selected_program_at"),
                    # Ueberlebt Lauf und Verfall. Die Karte stellt es als
                    # Vorschlag ganz nach vorn - "wie letztes Mal" ist auf
                    # einem Wandtablett der haeufigste Fall. Nichts in diesem
                    # Modul liest es zurueck.
                    "zuletzt_gewaehlt": _merged("last_selected_program_id"),
                    # "Lief von ... bis ..." ohne Rechnen in der Karte. Als ISO
                    # mit Zeitzone wie scheduled_start_utc daneben, nicht als
                    # Zahl - zwei Zeitformate in einem Attribut uebersieht man
                    # spaeter. None heisst "noch nie ein Zyklus"; der Schluessel
                    # steht trotzdem immer da.
                    # Der LAUFENDE Zyklus, nicht der letzte. Der Unterschied
                    # ist kein Detail: last_cycle_started_at wird an allen drei
                    # Gutschriftstellen erst BEIM ENDE geschrieben (:1727,
                    # :2721, :2806) und meint waehrend eines Laufs noch den
                    # VORIGEN. Eine Restzeit daraus waere aus einem Lauf von
                    # vorgestern gerechnet - und faellt niemandem auf, weil die
                    # Zahl plausibel aussieht. Der Dashboard-Chat hat danach
                    # gefragt, bevor er sie gebaut hat.
                    #
                    # None, sobald nichts laeuft. Damit kann die Karte gar
                    # keinen Fortschritt aus einem alten Wert rechnen.
                    "laeuft_seit": _als_iso(_merged("cycle_started_at")),
                    "last_cycle_started_at": _als_iso(_merged("last_cycle_started_at")),
                    "last_cycle_ended_at": _als_iso(_merged("last_cycle_ended_at")),
                    # Wie oft ein Lauf als "zu kurz" verworfen wurde. Steht
                    # hier, damit das Verwerfen nicht still ist - siehe
                    # MIN_CREDITED_CYCLE_MINUTES.
                    "discarded_short_cycles": _merged("discarded_short_cycles") or 0,
                    # Laeufe ohne Programmwahl - nichts gelernt. Anzeige, kein
                    # Steuerpfad. Begruendung an der Store-Spalte.
                    "laeufe_ohne_programm": _merged("runs_without_program") or 0,
                    # Die beiden Einschraenkungen, die dieses Modul berechnet,
                    # anwendet und bis heute nirgends ausgewiesen hat.
                    #
                    # laufklammer_min: nach so vielen Minuten unter Strom wird
                    # die Dose abgeschaltet, weil kein Zyklusende erkannt wurde.
                    # ueberhang_abgeschnitten_min: um so viele Minuten hat
                    # OVERRUN_MARGIN_MAX_MINUTES den Zuschlag gekuerzt, den der
                    # laengste gemessene Lauf gebraucht haette. 0 heisst, der
                    # Deckel hat nicht gegriffen - beim Trockner 2 waren es am
                    # 02.09.2026 gemessene 10,7 min, und niemand konnte es sehen.
                    # Warum ein Geraet in der Kalibrierung noch keine Zyklen
                    # sammelt: die ruhige Strecke laeuft noch, und jede
                    # Schwankung ueber STANDBY_FLAT_BAND_W setzt sie zurueck.
                    # Ohne diese drei Felder sieht "0 Zyklen gesammelt" wie eine
                    # normale Anlaufphase aus - auch dann, wenn gerade ein
                    # ganzer Waschgang daran vorbeigelaufen ist.
                    "grundlast_misst_seit": grundlast["grundlast_misst_seit"],
                    "grundlast_spanne_w": grundlast["grundlast_spanne_w"],
                    "grundlast_noch_min": grundlast["grundlast_noch_min"],
                    "laufklammer_min": laufklammer_minuten(
                        {**(stored or {}), **result}
                    ),
                    "ueberhang_min": _overrun_margin_minutes(
                        {**(stored or {}), **result},
                        profile,
                        int(_number(_merged("learned_slots")) or 0), voreinstellungen=voreinstellungen_von(device),
                    ),
                    "ueberhang_abgeschnitten_min": max(
                        0.0,
                        _ueberhang_roh_minuten(
                            {**(stored or {}), **result},
                            int(_number(_merged("learned_slots")) or 0),
                        )
                        - OVERRUN_MARGIN_MAX_MINUTES,
                    ),
                    "letzter_lauf_ohne_programm": _als_iso(
                        _merged("last_run_without_program_at")
                    ),
                    # Anlaufwaechter, drei Felder, NUR zum Anzeigen - keine
                    # Entscheidung dieses Moduls liest sie zurueck. Sie machen
                    # sichtbar, was am 03.09.2026 unsichtbar blieb: dass die
                    # Dose an war, kein Zyklus begann und deshalb abgeschaltet
                    # wurde. Begruendung in startversuch_anzeige.
                    "startversuche": startanzeige["startversuche"],
                    "letzter_startversuch": startanzeige["letzter_startversuch"],
                    "naechster_versuch_ab": startanzeige["naechster_versuch_ab"],
                    # Nur in scheduled und running: eine Zeile kann noch scheduled_* eines frueheren Plans tragen.
                    "scheduled_start_utc": _merged("scheduled_start_utc") if new_state in ("scheduled", "running") else None,
                    "scheduled_end_utc": _merged("scheduled_end_utc") if new_state in ("scheduled", "running") else None,
                    "last_cycle_duration_s": _merged("last_cycle_duration_s"),
                    # #188: die GEMESSENE Energie eines typischen Laufs. Erst
                    # damit rechnet die Nachtregel mit der Wirklichkeit statt
                    # mit PROFILE_RUN_POWER_KW; solange None, ist noch kein
                    # vollstaendiger Lauf beobachtet worden.
                    "learned_cycle_kwh": _merged("learned_cycle_kwh"),
                    # #192: die gelernte ANLAUFSPITZE, gegen die die
                    # Flottenrechnung rechnet. Solange None, ist noch kein
                    # vollstaendiger Lauf beobachtet worden - dann rechnet
                    # nichts. Der Wert gehoert sichtbar hierher, weil sonst
                    # niemand plan_detail["fleet"] nachrechnen kann (seit
                    # 16.09.2026 eine Auskunft, kein Halt mehr).
                    "learned_peak_power_w": _merged("learned_peak_power_w"),
                    "current_power_w": power_w,
                    "is_on": switch_is_on,
                }
            )
          except Exception as fehler:  # noqa: BLE001 - genau der Sinn: weiter mit dem naechsten Geraet dieses Takts
            geraet_fehler_melden(self, device, now.timestamp(), fehler)

        # Aufgabe #245, Schritt 2: Waisenzeilen abraeumen. `remove_device`
        # existierte seit jeher mit dem Docstring "used when a device is
        # removed from foxplugs_devices" - und wurde NIRGENDS aufgerufen. Ein
        # aus der Konfiguration entferntes Geraet liess seine Zeile fuer immer
        # stehen. Gemessen am 21.08.2026 auf der Box: vier von fuenf Zeilen
        # waren Waisen (die drei Waeschegeraete aus dem #245-Rueckbau plus ein
        # laengst entfernter Luftreiniger). Die Auswahl steht als reine
        # Funktion in orphan_device_keys - dort auch die Begruendung, warum
        # eine LEERE Geraeteliste bewusst gar nichts loescht.
        #
        # _STATE_LOCK ist eine RLock und wird vom Tick bereits gehalten;
        # remove_device nimmt sie erneut. Das ist erlaubt und hier eigens
        # nachgesehen worden, weil es sonst ein Selbst-Deadlock waere.
        # Stufe 3b: ein liegengelassenes Geraet (keine der drei Klassen) steht weiter in der Konfiguration und ist so wenig
        # eine Waise wie ein abgeschaltetes - ein Tippfehler in der Klasse loescht kein Gelerntes.
        for orphan_key in orphan_device_keys(store.all_device_keys(), [*devices, *(liegen or [])]):
            # Eine Zeile verschwindet nicht still: sie traegt die gelernte
            # Programmdauer und die Standby-Basislinie des Geraets, und wer sie
            # spaeter vermisst, soll im Log finden, wann sie ging.
            _LOGGER.info(
                "FOXplugs: Zustandszeile fuer %s entfernt - das Geraet steht nicht mehr in"
                " foxplugs_devices. Gelerntes (Programmdauer, Standby-Basislinie,"
                " Kalibrierung) geht damit verloren und muesste beim Wiedereinhaengen"
                " neu gelernt werden.",
                orphan_key,
            )
            store.remove_device(orphan_key)

        return {
            "settings": {
                "foxplugs_active": active, "foxplugs_aktiv": active, "handbetrieb_seit": handbetrieb_seit,  # 01.10.2026: die Schnittstelle zur Karte (Dateiende)
                "foxplugs_dry_run": dry_run,
                "search_window_hours": search_window_hours,
                "foxplugs_devices": str(config.get("foxplugs_devices") or "[]"),
            },
            "summary": {"devices": device_summaries},
        }


def normalize_foxplugs_service_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Return a compact FOXplugs option payload for config entry storage."""
    result: dict[str, Any] = {}
    for key in SETTING_KEYS:
        if key not in payload:
            continue
        value = payload.get(key)
        if key in BOOL_SETTING_KEYS:
            parsed = _bool_value(value)
            result[key] = bool(DEFAULT_SETTINGS[key]) if parsed is None else parsed
        elif key in NUMBER_SETTING_KEYS:
            number = _number(value)
            if number is not None:
                result[key] = number
        elif key in TEXT_SETTING_KEYS:
            result[key] = str(value or "").strip()
    return result


def _foxplugs_config(entry: Any) -> dict[str, Any]:
    raw = entry.options.get(CONF_FOXPLUGS)
    return raw if isinstance(raw, dict) else {}


# FOXhome: async_set_foxplugs_option, async_set_foxplugs_device_override und async_set_foxplugs_device_field (FOXcore
# ha_foxplugs.py:3848-3886) schrieben ueber HA in den Eintrag bzw. die Ablage. Ohne HA stehen sie in geraete_dienste.py
# (option_setzen, uebersteuerung_setzen, geraetefeld_setzen).


def _bool_setting(config: dict[str, Any], key: str) -> bool:
    value = config.get(key, DEFAULT_SETTINGS[key])
    parsed = _bool_value(value)
    return bool(DEFAULT_SETTINGS[key]) if parsed is None else parsed


def _bool_value(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    text = str(value or "").strip().lower()
    if text in {"true", "1", "yes", "on"}:
        return True
    if text in {"false", "0", "no", "off"}:
        return False
    return None


def _first_number(hass: Any, entity_id: str) -> float | None:
    if not entity_id:
        return None
    state = hass.states.get(entity_id)
    if state is None:
        return None
    return _number(state.state)


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        text = str(value).strip().replace(",", ".")
        if text.lower() in {"", "unknown", "unavailable", "none", "null"}:
            return None
        return float(text)
    except (TypeError, ValueError):
        return None


# ======================================================================
# STUFE 1a DER PROGRAMMWAHL-BEDIENUNG (11.09.2026)
#
# Betreiber, 11.09.2026: Lernen der Programme und Anzeige der Dauer sind fuer beide Dashboards wichtig;
# dazu seine Regel: Entscheider und Anzeige nehmen dieselbe Zahl. Bauplan: docs/bauplan_foxplugs_bedienung_
# 2026-09-11.md, Stufe 1a.
#
# Bis hierhin plante FOXplugs nur mit der GERAETEzeile, einem Mittel ueber alle
# Programme; die Programmzeile las der Schritt nie. Die Karte rechnete Restzeit
# und Ende mit einer DRITTEN Dauer, der Obergrenze des Herstellers. Gemessen am
# 11.09.2026, WM2 mit "Schnell/Mix" (wm2-04): Planbedarf 165 min aus der
# Geraetezeile, 110 min aus der Programmzeile.
#
# Ab hier gibt es EINE Quelle fuer die Dauer eines Auftrags: planwerte(). Die
# Blockzahl (vier Stellen im Schritt), die Marge (Planung und Zuendwaechter)
# und die veroeffentlichte Lage lesen alle aus ihr.
#
# WAS DIESE STUFE NICHT AENDERT: keine Sperre, keine neue Betriebsart, kein
# neuer Schaltweg (Stufe 1b). Energie und Spitze fuer Nachtregel und
# Flottenpruefung bleiben Geraetewerte; je Programm werden sie ab jetzt
# gelernt, gelesen erst mit den Lastprofilen. Die Geraetefelder der
# veroeffentlichten Zeile (learned_duration_minutes, learned_slots,
# ueberhang_min) bleiben, was sie sind: Angaben ueber das GERAET. Die Zahlen
# des AUFTRAGS stehen in "lage".

# Die Streuung eines Programms zaehlt fuer die Marge erst ab zwei Laeufen. Ein
# einzelner Lauf hat keinen Ueberhang (laengster Lauf = Mittel); die Marge waere
# dann nur Anlaufzeit plus Endhaltezeit - zu knapp fuer ein Programm, das je nach
# Beladung um die Haelfte schwankt (Trockner "Schranktrocken": 76,9 min gegen 136
# und 146 min). Bis dahin gilt die Streuung des Geraets.
PLAN_MARGE_AB_LAEUFEN = 2

# So lange zeigt die Lage nach dem Laufende "fertig" (Bauplan, Frage 11).
FERTIG_ANZEIGE_MINUTEN = 60.0

_PLANSPALTEN = ("learned_duration_minutes", "learned_slots", "cycles_logged_json")

# EINE Texttafel fuer alle Begruendungen. Bis hierhin fuehrte die Karte zwei
# (FOXplugs-Bereich 13 Kennungen, Tablet 4), und dieselbe Kennung hiess dort
# verschieden ("Sonnenfenster gewählt" / "Solarblock"). Die Texte sind die des
# FOXplugs-Bereichs, woertlich - der Haushalt kennt sie. Eine Kennung, die hier
# fehlt, bekommt grund_text None; die Karte zeigt dann die Kennung selbst, damit
# man sieht, dass es sie gibt.
GRUND_TEXTE: dict[str, str] = {
    "solar_block": "Sonnenfenster gewählt",
    "night_shift_pays_off": "Nachtlauf lohnt: morgen läuft der Speicher über",
    "night_no_overflow": "Wartet auf Sonne - nachts liefe nichts über",
    "night_no_refill": "Wartet auf Sonne - morgen füllt den Lauf nicht nach",
    "hold_expired_earliest_start": "Lange genug gewartet - läuft jetzt",
    "deadline_earliest_start": "Frist erreicht - läuft trotz fehlender Sonne",
    "no_solar_data_earliest_start": "Keine Solarprognose - frühestmöglich",
    "night_undecided_earliest_start": "Nachtregel ohne Zahlen - frühestmöglich",
    "waiting_for_dryer": "Wartet auf den Trockner",
    "no_window": "Kein passendes Fenster",
    "rolled_to_next_window": "Fenster verbraucht - nächstes Fenster",
    "fleet_power_short": "Wartet - Speicher tragen die Anlaufspitze nicht",
    "run_hard_limit": "Laufgrenze erreicht - abgeschaltet",
    # 1b-2: der Block aus termin_plan ("fertig um") - Sonne und Speicher halten ihn nicht auf.
    "termin": "Termin - startet so, dass es rechtzeitig fertig ist",
}


def _laeufe(zeile: dict[str, Any] | None) -> int:
    """Wie viele Laeufe eine Geraete- oder Programmzeile traegt."""
    return len(_load_cycles((zeile or {}).get("cycles_logged_json")))


def _programmzeile_traegt(program_stored: dict[str, Any] | None) -> bool:
    """Hat das gewaehlte Programm schon einen gelernten Lauf?"""
    return _laeufe(program_stored) >= 1 and (_number((program_stored or {}).get("learned_slots")) or 0) >= 1


def planungszeile(stored: dict[str, Any] | None, program_stored: dict[str, Any] | None) -> dict[str, Any]:
    """Die drei Spalten, aus denen Bloecke und Marge eines AUFTRAGS kommen.

    Die Programmzeile, sobald das gewaehlte Programm einen Lauf hat - sonst die
    Geraetezeile, NIE "ein Block": 26 von 31 Programmen waren am 11.09.2026 noch
    nie gelaufen, und das alte "or 1" haette ein 225-Minuten-Programm mit 35
    Minuten geplant. Die Streuung (cycles_logged_json, sie traegt die Marge) nimmt
    das Programm erst ab PLAN_MARGE_AB_LAEUFEN Laeufen.

    Bewusst NUR diese drei Spalten und nicht die ganze Zeile: die Laufklammer
    (laufklammer_minuten) und die Einlerngutschrift (_credit_learning_cycle)
    lesen die GERAETEzeile, und ein gemischtes dict stellte sie still auf
    Programmwerte um.
    """
    geraet = stored or {}
    if not _programmzeile_traegt(program_stored):
        return {spalte: geraet.get(spalte) for spalte in _PLANSPALTEN}
    programm = program_stored or {}
    return {
        "learned_duration_minutes": programm.get("learned_duration_minutes"),
        "learned_slots": programm.get("learned_slots"),
        "cycles_logged_json": (
            programm.get("cycles_logged_json")
            if _laeufe(programm) >= PLAN_MARGE_AB_LAEUFEN
            else geraet.get("cycles_logged_json")
        ),
    }


def planwerte(
    stored: dict[str, Any] | None,
    program_stored: dict[str, Any] | None,
    manual_duration_slots_override: Any,
    profile: str = "", *, voreinstellungen: dict[str, Any] | None,
) -> dict[str, Any]:
    """Dauer, Bloecke und Marge EINES Auftrags - fuer Planer und Anzeige dieselbe Zahl.

    Vorrang wie bisher an den Planungsstellen: die Handvorgabe des Geraets vor
    allem anderen, dann die Programmzeile, dann die Geraetezeile, zuletzt ein
    Block. `quelle` sagt, welche es war; die Anzeige nennt sie, damit ein
    Geraetemittel nicht als Programmangabe gelesen wird.

    `marge_min` ist exakt die Marge, mit der die Planung (_overrun_margin_minutes
    im armed-Zweig) und der Zuendwaechter (_run_would_break_quiet) rechnen: beide
    bekommen dieselbe planungszeile und dieselbe Blockzahl. Rechneten sie mit
    verschiedenen Zahlen, plante der eine, was der andere beim Zuenden verwirft.
    """
    zeile = planungszeile(stored, program_stored)
    hand = int(manual_duration_slots_override) if manual_duration_slots_override else 0
    gelernt = int(_number(zeile.get("learned_slots")) or 0)
    bloecke = int(hand or gelernt or 1)
    if hand:
        quelle = "hand"
    elif _programmzeile_traegt(program_stored):
        quelle = "programm"
    elif gelernt:
        quelle = "geraet"
    else:
        quelle = "keine"
    mittel = _number(zeile.get("learned_duration_minutes"))
    dauer_min = float(bloecke * 15) if hand else mittel
    marge_min = _overrun_margin_minutes(zeile, profile, bloecke, voreinstellungen=voreinstellungen)
    return {
        "dauer_min": round(dauer_min, 1) if dauer_min is not None else None,
        "bloecke": bloecke,
        "marge_min": round(marge_min, 1),
        "bedarf_min": round(bloecke * 15.0 + marge_min, 1),
        "quelle": quelle,
        "zyklen": _laeufe(program_stored) if quelle == "programm" else _laeufe(stored),
    }


def _auftrag_laeuft(stored: dict[str, Any] | None) -> bool:
    """Laeuft fuer dieses Geraet ein Auftrag? Solange ruht der 12-h-Verfall der Wahl.

    Bis 11.09.2026 verfiel die Wahl nach PROGRAM_SELECTION_TTL_HOURS in JEDEM
    Zustand. Die Nachtregel haelt aber bis zu SOLAR_HOLD_MAX_HOURS, und mitten im
    Auftrag sprang der Planer dann von der Programm- auf die Geraetedauer; die
    Gutschrift landete als "Lauf ohne Programm" (Bauplan, Annahme 1).
    """
    stored = stored or {}
    return stored.get("state") in ("armed", "scheduled", "running") or _number(
        stored.get("arm_requested_at")
    ) is not None


def auftrags_programmzeile(
    store: Any, device_key: str, stored: dict[str, Any] | None, now: datetime
) -> dict[str, Any] | None:
    """Die Programmzeile der GUELTIGEN Wahl, oder None - der Eingang des Schritts."""
    programm_id = gewaehltes_programm(stored, now.timestamp())
    return store.get_program_state(device_key, programm_id) if programm_id else None


def _credit_program_energy(
    program_stored: dict[str, Any] | None, program_credit: dict[str, Any], now_ts: float
) -> dict[str, Any]:
    """kWh und Spitze eines fertigen Laufs in die Zeile SEINES Programms.

    Nur ein Lauf, der das Plausibilitaetstor der Geraetezeile passiert hat
    (_credit_cycle_energy), bringt kWh und Spitze mit; ein verworfener oder ein
    Einlernlauf bringt keine. Anders als dort kein gleitender Mittelwert, sondern
    die letzten LEARNING_CYCLES_NEEDED Werte und ihr Mittel - dieselbe Rechnung
    wie die Dauer je Programm (_credit_program_cycle). Die Spitze ist das
    Maximum, wie in der Geraetezeile: sie beschreibt, was das Programm KANN.
    """
    zeile = program_stored or {}
    raus: dict[str, Any] = {"last_run_at": now_ts}
    kwh = _number(program_credit.get("kwh"))
    if kwh is not None and kwh > 0.0:
        werte = (_load_cycles(zeile.get("energies_logged_json")) + [kwh])[-LEARNING_CYCLES_NEEDED:]
        raus["energies_logged_json"] = json.dumps(werte)
        raus["learned_cycle_kwh"] = round(sum(werte) / len(werte), 3)
    spitze = _number(program_credit.get("spitze_w"))
    if spitze is not None and spitze > 0.0:
        raus["learned_peak_power_w"] = round(max(spitze, _number(zeile.get("learned_peak_power_w")) or 0.0), 1)
    return raus


def veroeffentlichte_plannotiz(plan_note: str | None, gespeichert: Any, state: str) -> str | None:
    """Die Plannotiz, die veroeffentlicht wird - EINE Regel fuer Geraetezeile und Lage.

    Bis 11.09.2026 stand sie ausgeschrieben im Zeilen-Literal (#188): die Notiz
    dieses Ticks, sonst die gespeicherte - aber nur, solange ein Vorgang laeuft,
    damit an einem frisch beladenen Geraet keine Notiz von gestern klebt.
    """
    if plan_note is not None:
        return plan_note
    return gespeichert if state in ("armed", "scheduled", "running") else None


def _zeitpunkt(roh: Any) -> datetime | None:
    """Ein Zeitstempel aus der Ablage (Zahl oder ISO-Text) als UTC-datetime."""
    if roh is None or roh == "":
        return None
    zahl = _number(roh)
    if zahl is not None:
        return datetime.fromtimestamp(zahl, tz=timezone.utc)
    wann = dt_util.parse_datetime(str(roh))
    return dt_util.as_utc(wann) if wann is not None else None


def geraetelage(
    state: str,
    stored: dict[str, Any] | None,
    result: dict[str, Any] | None,
    programmzeilen: dict[str, dict[str, Any]] | None,
    device: dict[str, Any],
    now: datetime,
    power_w: float | None,
    plan_note: str | None,
    aktiv: bool,
    sperre_aktiv: bool = False, search_window_hours: Any = None, switch_is_on: bool | None = None, kette: Any = None, handbetrieb: bool = False,
) -> dict[str, Any]:
    """Die fertige Lage eines Geraets. Die Karte zeichnet sie; sie rechnet nichts.

    Alle Zahlen kommen aus denselben Funktionen, mit denen FOXplugs entscheidet:
    die Dauer aus planwerte (wie der Planer), die Begruendung aus
    veroeffentlichte_plannotiz (wie die Geraetezeile), Energie und Spitze aus den
    Geraetewerten, mit denen Nachtregel und Flottenpruefung heute rechnen.

    Die Stufen: aus, einlernen, bereit, wartet_auf_start (Laden gedrueckt, noch
    kein Programmstart), wartet (Start erkannt, sucht oder haelt), geplant,
    startet (Dose fuer den Block an, das Programm hat noch nicht angefangen),
    laeuft, fertig (FERTIG_ANZEIGE_MINUTEN nach dem Laufende) und startfehler.
    Ein unbekannter Zustand geht als eigene Stufe
    durch, damit er sichtbar bleibt. handlauf: siehe laden_sperrgrund (1b, A).

    befehle, befehle_gruende und betriebsart (Stufe 1b-2): aus befehle_erlaubt,
    derselben Funktion, die der Dienst foxplugs_befehl und der Schritt
    (_bedienschritt) fragen. Die Lage bietet nur an, was eine AENDERUNG waere; die
    laufende Betriebsart steht in betriebsart, ihre Wiederholung nimmt der Dienst
    ohne Aenderung an (befehl_in_kraft).

    termin_fertig_um, termin_haltbar, fruehester_termin und termin_vorschlaege
    (Stufe 1b-2, Baustufe 2): aus termin_lage, also aus termin_plan - derselben
    Rechnung, mit der der Dienst einen Termin annimmt und der armed-Zweig ihn plant.

    sperre_aktiv und gesperrt (Stufe 1b-2, Baustufe 3): ob die Sperre dieses Geraets
    scharf ist, und ob sie gerade greift - gesperrt_jetzt, dieselbe Frage, die
    befehle_erlaubt stellt. Gesperrt bleibt die Befehlsliste bei der Programmwahl
    ("es darf ... nichts angezeigt werden was gerade gesperrt ist", 11.09.2026). Seit 2b
    dazu sperre_strom / _text / _bis: ob die Wahl der Dose noch Strom gibt, mit Uhrzeit. Seit 13.09.2026 zustand und zustand_text (geraete_zustand, Dateiende); switch_is_on ist die Lesung des Takts: True an, False bestaetigt aus, None unbekannt. Ein Handlauf mit gueltiger Wahl zeigt Satz und Restzeit wie laeuft (lauf_anzeige_stufe, Dateiende).

    Als dict-Literal mit woertlichen Schluesseln, nicht zusammengesetzt: der
    Lagevertrag in tests/test_foxplugs_step.py sucht sie im Syntaxbaum.
    """
    zeile = {**(stored or {}), **(result or {})}
    now_ts = now.timestamp()
    profile = str(device.get("profile") or "")
    device_key = device_key_for(device) or ""
    sperre_anz = sperre_anzeige(sperre_aktiv, {**zeile, "state": state}, profile, now_ts, aktiv)
    programm_id = gewaehltes_programm(zeile, now_ts)
    programm_zeile = (programmzeilen or {}).get(programm_id) if programm_id else None
    stamm = next(
        (z for z in programmliste(device_key) if z["id"] == programm_id), None  # Stufe 4: Laufzeitliste
    )
    erlaubt = befehle_erlaubt({**zeile, "state": state}, programm_zeile, device, now_ts, aktiv, sperre_aktiv, switch_is_on)
    termin = termin_lage({**zeile, "state": state}, programm_zeile, device, now, erlaubt)
    werte = planwerte(zeile, programm_zeile, device.get("manual_duration_slots_override"), profile, voreinstellungen=voreinstellungen_von(device))
    grund = veroeffentlichte_plannotiz(plan_note, zeile.get("plan_note"), state)
    start = startversuch_anzeige(zeile, now_ts)
    laufbeginn = _zeitpunkt(zeile.get("cycle_started_at"))
    geplant_ab = _zeitpunkt(zeile.get("scheduled_start_utc"))
    ende_lauf = _zeitpunkt(zeile.get("last_cycle_ended_at"))
    fehler_at = _zeitpunkt(zeile.get("last_failed_start_at"))

    if (not aktiv and not handbetrieb) or state == "disabled":  # 01.10.2026: im Handbetrieb die echte Stufe - Sperrbildschirm und Fertig laufen weiter (E2, Dateiende)
        stufe = "aus"
    elif state in ("calibrating_standby", "calibrating_learning"):
        stufe = "einlernen"
    elif state == "running":
        stufe = "laeuft" if laufbeginn is not None else "startet"
    elif state == "scheduled":
        stufe = "geplant"
    elif state == "armed":
        stufe = "startfehler" if start["startversuche"] > 0 else "wartet"
    elif state == "idle":
        if _number(zeile.get("arm_requested_at")) is not None or laden_sperrgrund(zeile, profile):
            stufe = "wartet_auf_start" if _number(zeile.get("arm_requested_at")) is not None else "handlauf"
        elif start["startversuche"] > 0 and fehler_at is not None and (ende_lauf is None or fehler_at > ende_lauf):
            stufe = "startfehler"
        elif ende_lauf is not None and (now - ende_lauf).total_seconds() / 60.0 < FERTIG_ANZEIGE_MINUTEN:
            stufe = "fertig"
        else:
            stufe = "bereit"
    else:
        stufe = str(state or "unbekannt")

    dauer = werte["dauer_min"]; anzeige = lauf_anzeige_stufe(stufe, programm_id)  # Betreiberbefund 13.09.2026 13:10 (N5, Dateiende)
    restzeit_min = fortschritt = ende = None; laufbeginn = _zeitpunkt(zeile.get("handlauf_seit")) if (stufe, anzeige) == ("handlauf", "laeuft") else laufbeginn
    nachlauf = False; zustand = geraete_zustand(stufe, programm_id, switch_is_on)  # Betreiberentscheidung 13.09.2026, Dateiende
    # 1d (27.09.2026): das erwartete Ende kommt aus EINER Rechnung (erwartete_dauer, Dateiende) - Programmzeile vor
    # Nenndauerband vor Geraetedauer, die Oberkante ist die Mindestdauer, an der abgeschaltet wird. Bis dahin rechnete die
    # Lage hier selbst mit der PLANdauer (planwerte, ohne Programmzeile die eingefrorene Geraetedauer): am 27.09. 15:50.
    _ende = ende_anzeige(zeile, programm_zeile, now, laufbeginn if anzeige == "laeuft" else geplant_ab if stufe == "geplant" else None,
                         anzeige == "laeuft", device.get("manual_duration_slots_override"))
    ende, nachlauf, restzeit_min, fortschritt = _ende["ende"], _ende["nachlauf"], _ende["restzeit_min"], _ende["fortschritt_prozent"]
    _hinweis = lage_hinweis(state, zeile, programm_zeile, now_ts, frist_min=umladefrist_min(profile, voreinstellungen_von(device))); _kl = gleichlauf_lage(kette_lage(state, zeile, device, kette, now_ts, aktiv), state, zeile, now_ts, programm_zeile); grund = gleichlauf_anzeige_grund(grund, state, zeile, programm_zeile)  # 1b/1c (27.09.2026); Stufe 2 28.09.2026; Stufe 3 29.09.2026, Anzeige 29.09. abends - alles Dateiende
    # dauer (oben) bleibt die PLANdauer und steht als dauer_min in der Lage, dauer_quelle nennt ihre Herkunft.
    return {
        "stufe": stufe,
        "programm_id": programm_id,
        "programm_name": stamm["name"] if stamm else None,
        "dauer_min": dauer,
        "bloecke": werte["bloecke"],
        "marge_min": werte["marge_min"],
        "bedarf_min": werte["bedarf_min"],
        "dauer_quelle": werte["quelle"],
        "dauer_zyklen": werte["zyklen"],
        "start_geplant": geplant_ab.isoformat() if stufe == "geplant" and geplant_ab else None,
        "laeuft_seit": laufbeginn.isoformat() if anzeige == "laeuft" and laufbeginn else None,
        "ende_erwartet": ende.isoformat() if ende else None, "ende_von": _ende["von"], "ende_bis": _ende["bis"], "ende_quelle": _ende["quelle"], "ende_erkannt_um": _ende["erkannt_um"],  # 1d/1a 27.09.2026
        "restzeit_min": restzeit_min,
        "fortschritt_prozent": fortschritt,
        "nachlauf": nachlauf, "hinweis": _hinweis["hinweis"], "hinweis_text": _hinweis["text"],  # 1b/1c 27.09.2026
        "fertig_um": ende_lauf.isoformat() if stufe == "fertig" and ende_lauf else None,
        "startversuche": start["startversuche"],
        "naechster_versuch_ab": start["naechster_versuch_ab"],
        "grund": grund,
        "grund_text": GRUND_TEXTE.get(grund) if grund else None,
        "plan_kwh": _number(zeile.get("learned_cycle_kwh")),
        "plan_spitze_w": _number(zeile.get("learned_peak_power_w")),
        "energie_quelle": "geraet",
        "leistung_w": power_w,
        "betriebsart": zeile.get("betriebsart") or ("hand" if stufe == "handlauf" else None),
        # Nacharbeit 26.09.2026: der Zieltag des Auftrags "Sonne morgen" (JJJJ-MM-TT, sonst None) - die Knopf-Automation
        # sagt damit "heute" oder "morgen", statt die Grenze SONNE_MORGEN_ABEND_STUNDE nachzubauen.
        "sonne_morgen_tag": sonne_morgen_tag(zeile),
        "befehle": [befehl for befehl in BEFEHLE if erlaubt[befehl] is None],
        "befehle_gruende": {befehl: grund for befehl, grund in erlaubt.items() if grund is not None},
        # Stufe 2: fuenf feste Plaetze mit Aufschrift und Grund; 2b: was die Wahl an Strom gibt.
        "sperre_strom": sperre_anz["strom"], "sperre_strom_text": sperre_anz["text"], "sperre_strom_bis": sperre_anz["bis"], "frist_bis": gleichlauf_frist_bis(warte_frist_bis(state, zeile, search_window_hours), state, zeile),
        "befehle_liste": befehls_liste(erlaubt),
        "stufe_text": gleichlauf_stufe_text(stufen_text(anzeige), anzeige, state, zeile), "zustand": zustand, "zustand_text": zustands_wort(zustand), "handbetrieb_text": None if aktiv else HANDBETRIEB_TEXT,  # handbetrieb_text: 01.10.2026 (Dateiende)
        "termin_fertig_um": termin["termin_fertig_um"],
        "termin_haltbar": termin["termin_haltbar"],
        "fruehester_termin": termin["fruehester_termin"],
        "termin_vorschlaege": termin["termin_vorschlaege"],
        "sperre_aktiv": bool(sperre_aktiv),
        "gesperrt": gesperrt_jetzt(sperre_aktiv, {**zeile, "state": state}, profile, now_ts, aktiv), "trocknen": _kl["trocknen"], "trocknen_frage": _kl["trocknen_frage"], "trocknen_grund": _kl["trocknen_grund"], "trocknen_vorschlag": _kl["trocknen_vorschlag"], "trocknen_programme": _kl["trocknen_programme"], "trocknen_trockner": _kl["trocknen_trockner"], "ladungen": _kl["ladungen"], "umladen_bis": _kl["umladen_bis"], "umladen_fuer": _kl["umladen_fuer"],  # Stufe 2 28.09.2026 (Dateiende)
    }


# ----------------------------------------------------------------------
# Stufe 1b, Entwurf A (11.09.2026): "Laden" schneidet keinen Handlauf ab.
#
# Befund: Laeuft eine Maschine schon VON HAND (Dose an, Programm laeuft) und
# jemand drueckt "Laden", setzt der erste Takt arm_requested_at, und der
# Laden-Schnitt nimmt ihr 10 bis 20 s spaeter den Strom, sobald sie
# _arm_cutoff_threshold_w zieht; in einer stromarmen Phase tut es die Frist
# ARM_REQUEST_TIMEOUT_MINUTES, und ein Abbruch (Automatik, zweiter Druck in der
# Zentrale) tut es sofort. Nachgespielt mit 28 echten Wasch- und Spuellaeufen,
# Druck je volle Minute zwischen erstem Wert >= 40 W und Programmende: jeder der
# 1679 Druecke endete im Schnitt (7 davon per Frist bei 0 bis 2,6 W).
#
# Die Reparatur sitzt am ERSTEN Laden-Takt: laeuft ein Handlauf, wird der Druck
# verbraucht (manual_override None), es wird nicht geschaltet und
# arm_requested_at nie gesetzt. Schnitt, Frist und Abbruchzweig haengen alle an
# arm_requested_at und sind fuer diesen Druck damit unerreichbar.
#
# "Laeuft ein Handlauf" braucht Gedaechtnis. Fertig und unbenutzt sind an der
# Leistung nicht zu trennen (Bereitschaft bei eingeschalteter Dose p99 <= 3,0 W,
# vor wie nach einem Lauf), und dwell_peak_power_w allein klemmt: nach einem
# Handlauf blieb die Dose 0,9 bis 20,5 h an (Median 8,9 h, n=10), so lange
# waere "Laden" gesperrt. Deshalb ein eigener Merker aus zwei Zeitstempeln:
#   Beginn  eine Lesung >= _arm_cutoff_threshold_w bei eingeschalteter Dose, also
#           genau das, was der Laden-Schnitt als Programmstart naehme. VOR dem
#           Druck ist es ein Handlauf. Die 40-W-Schwelle (_cycle_start_threshold_w)
#           saehe den Anlauf der Spuelmaschine nicht: 2,35 bis 3,36 min mit bis
#           37,2 W vor dem ersten Wert >= 40 W.
#   Ende    dieselbe Regel wie das Laufende im Zustand running: CYCLE_END_HOLD_MINUTES
#           am Stueck <= Grundlast + STANDBY_FLAT_BAND_W (beim Profil dryer seit dem
#           19.09.2026 ohne Zurueckstellen durch Knitterschutz-Stoesse <= D/P und nur im
#           Band nach Q - nachlauf_ruhe, Dateiende). Beendet wird er nur mit einer
#           echten Lesung im Band; eine Luecke ZWISCHEN zwei solchen Lesungen (Ausfall,
#           Neustart) zaehlt aber als Ruhe, wie beim Laufende in running. Laengste
#           solche Strecke MITTEN im Programm, 35 Laeufe aus 17 Tagen: TR2 3,90 min,
#           SP 3,41, WM2 1,81, WM1 0,50 - kein Lauf waere vor seinem Ende als vorbei
#           gewertet worden. Das gilt nur fuer die Programme, die in den 17 Tagen liefen
#           (kein Eco-Programm); in den washdata-Spuren hat ein WM1-Lauf vom 05.06.
#           Ruhen von 7,3, 5,8 und 37,8 min - dort faellt der Merker mitten im Lauf.
#           Die SP-Reserve haengt an ihrer Grundlast: bis 3,5 W haelt sie, heute 0,0 W.
#   wieder  jede neue Lesung >= Schwelle setzt ihn erneut; in 5 von 13
#           Einschaltungen von Hand liefen zwei oder mehr Programme.
#   leer    bei bestaetigtem Aus und beim Verlassen von idle (handlauf_nach_takt).
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - den Trockner (PROFILE_RUNS_IMMEDIATELY). Sein "Laden" schaltet nur ein und
#     schneidet keinen Lauf (0 von 891 nachgespielten Druecken vor Programmende);
#     sein Drehschalter zieht 15,4 bis 17,0 W, der Merker hielte schon das
#     Programmwaehlen fuer einen Lauf und lehnte ein gewolltes "Laden" ab.
#   - einen Handlauf, den der Merker nicht gesehen hat: begonnen, waehrend das
#     Geraet gesperrt oder FOXplugs aus war, oder mit einer Pause laenger als
#     CYCLE_END_HOLD_MINUTES im Band (in 17 Tagen keine; eco 50, Einweichen und
#     Spuelstopp liefen in der Zeit nicht). Dann wirkt "Laden" wie bisher.
#   - einen Programmstart, der beim Druck noch unter der Schwelle liegt: davon ist
#     "erst Laden, dann Start" an der Leistung nicht zu unterscheiden.
#   - "Jetzt" / "Manueller Lauf" (run_now) auf einen Handlauf: unveraendert. Die
#     Lage bietet es in der Stufe "handlauf" nicht an (seit 1b-2 befehle_erlaubt);
#     ein "Jetzt" des Dienstes foxplugs_befehl verwirft der Schritt dort (_bedienschritt).
#   - ein "Laden" mit alter Wartezeit aus einer gesperrten oder eingefrorenen
#     Zeile (arm_requested_at gesetzt): seit 1b-1b laden_wartezeit_eingefroren, unten.
#     NICHT mehr liegen bleibt ein "Laden" im Zustand running (verbraucht wie
#     "Jetzt", :2832) und im Einlernen (:2041): live stand es am 07.09.2026 bis
#     nach dem Laufende (Dose 21:53:04 wieder an, 22:03:22 aus) und am 06.09.2026
#     im Einlernen 32 h 33 min.


def handlauf_fortschreiben(
    stored: dict[str, Any] | None,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    now_ts: float, programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> dict[str, Any]:
    """Der Handlauf-Merker nach DIESEM Takt: handlauf_seit und handlauf_ruhe_seit.

    Rein; schreibt nichts. Ohne Lesung (Dose unavailable, keine Leistung) bleibt der
    Merker stehen, wie die Zyklusverfolgung in calibrating_learning und running. Mit gueltiger Wahl UND Laufbeleg (lauf_arbeit_s, hier mitgefuehrt) zaehlt die Ruhe erst ab Merker + Programmdauer (lauf_ruhe_ab, Betreiberentscheidung 15.09.2026 samt Neufassung 16.09., Dateiende).
    profile (19.09.2026): in PROFILE_NACHLAUF_STOESSE stellt ein Knitterschutz-Stoss die Ruhe nicht zurueck, und der Merker
    endet nur im Band nach NACHLAUF_BAND_MIN_S (nachlauf_ruhe, Dateiende); dann traegt das Ergebnis auch die beiden
    Stossfelder, sonst Zeichen fuer Zeichen wie davor.
    """
    zeile = stored or {}
    grundlast = _number(zeile.get("standby_baseline_w")) or 0.0
    seit = _number(zeile.get("handlauf_seit")); arbeit = _number(zeile.get("lauf_arbeit_s")) if seit is not None else None
    ruhe = _number(zeile.get("handlauf_ruhe_seit"))
    stoss: dict[str, Any] = {}
    if switch_confirmed_off:
        seit = ruhe = arbeit = None
    elif switch_is_on and power_w is not None:
        if seit is None and power_w >= _arm_cutoff_threshold_w(grundlast):
            seit = now_ts
        if seit is not None:
            ruhe, stoss = nachlauf_ruhe(zeile, profile, ruhe, power_w, now_ts, grundlast + STANDBY_FLAT_BAND_W); arbeit = lauf_arbeit_fortschreiben(zeile, arbeit, power_w, now_ts); beob = handlauf_beobachtung(zeile, {"handlauf_seit": seit, "handlauf_ruhe_seit": ruhe, "lauf_arbeit_s": arbeit}, True, power_w, now_ts, programmzeile=programmzeile, profile=profile)  # Regel P 27.09.2026: nur fuer den Riegel; Nacharbeit 20.10.: Programmzeile und Rolle fuer die Ausnahme des Zeichens (Dateiende)
            if (ende_ruhe_reicht(lauf_ruhe_ab({**zeile, **beob, "lauf_arbeit_s": arbeit, "lauf_gutschrift_bis": None}, seit, ruhe, now_ts, programmzeile), now_ts, {**zeile, **beob, "lauf_arbeit_s": arbeit}, programmzeile) or ende_zeichen({**zeile, **beob, "lauf_arbeit_s": arbeit}, seit, ruhe, now_ts, programmzeile, profile=profile) or ende_knitterschutz({**zeile, **beob, "lauf_arbeit_s": arbeit}, ruhe, now_ts, profile=profile) or ende_nullwatt({**zeile, **beob, "lauf_arbeit_s": arbeit}, ruhe, now_ts)) and nachlauf_ende_erlaubt({**zeile, **stoss}, profile, ruhe, now_ts):  # 19.10. Ende sofort, Bauschritt 5: das Zeichen wie an der Endstelle von running (Dateiende); 30.10.2026 ebenso der Knitterschutz (Block KNITTERSCHUTZ-ZEICHEN)
                seit = ruhe = arbeit = None
    if seit is None:
        stoss = nachlauf_leeren(zeile)  # ohne Merker keine Stossfelder - fuer die anderen Profile stehen nie welche da
    return {"handlauf_seit": seit, "handlauf_ruhe_seit": ruhe, **lauf_arbeit_felder(zeile, seit, arbeit, switch_is_on and lauf_arbeit_lesung(zeile, power_w), now_ts), **stoss}


def _handlauf_ruhe_reicht(ruhe: float | None, now_ts: float) -> bool:
    """Die Endhaltezeit des Laufendes im Zustand running, auf den Merker angewandt."""
    return ruhe is not None and (now_ts - ruhe) / 60.0 >= CYCLE_END_HOLD_MINUTES


def handlauf_zeile(
    stored: dict[str, Any] | None,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    now_ts: float, programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> dict[str, Any]:
    """Die Geraetezeile, wie sie nach diesem Takt aussieht - soweit es den Merker betrifft."""
    return {**(stored or {}), **handlauf_fortschreiben(stored, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=programmzeile, profile=profile)}


def handlauf_laeuft(zeile: dict[str, Any] | None) -> bool:
    """Laeuft laut Merker ein Handlauf? Nur Gedaechtnis, keine Uhr.

    Beendet wird der Merker allein in handlauf_fortschreiben, und nur auf eine echte
    Lesung im Band hin. Eine Uhr hier liesse ihn bei stummem Sensor ablaufen - genau
    die Wanduhr, die der Pin "Messwert fehlt" an den beiden Gutschriften festhaelt.
    """
    return _number((zeile or {}).get("handlauf_seit")) is not None


def laden_sperrgrund(zeile: dict[str, Any] | None, profile: str) -> str | None:
    """Warum "Laden" gerade abgelehnt wird, oder None. EINE Regel fuer Schritt und Lage.

    Der Schritt fragt mit handlauf_zeile (Merker nach diesem Takt), die Lage mit
    {**stored, **result} desselben Takts, in dem handlauf_nach_takt denselben Merker
    abgelegt hat. Beide sehen also dieselbe Zeile.
    """
    if profile in PROFILE_RUNS_IMMEDIATELY:
        return None
    return "handlauf" if handlauf_laeuft(zeile) else None


def handlauf_nach_takt(
    stored: dict[str, Any] | None,
    result: dict[str, Any] | None,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    now_ts: float, programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> dict[str, Any]:
    """Was vom Merker in die Ablage geht: fortgeschrieben, solange idle bleibt, sonst geleert.

    Geleert beim Verlassen von idle (Laden-Schnitt nach armed, "Jetzt" nach scheduled,
    Trockner nach running): der Merker beschreibt einen Handlauf, keinen Auftrag, und
    darf nicht in den naechsten idle-Abschnitt hinueberleben. Nur geaenderte Felder,
    damit ein Takt ohne Handlauf keine neuen Schluessel traegt.
    """
    zeile = stored or {}
    if (result or {}).get("state", zeile.get("state")) == "idle":
        neu = handlauf_fortschreiben(zeile, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=programmzeile, profile=profile); neu.update(handlauf_beobachtung(zeile, neu, switch_is_on, power_w, now_ts, programmzeile=programmzeile, profile=profile))  # Regel P 27.09.2026; Nacharbeit 20.10. (Dateiende)
    else:
        neu = {"handlauf_seit": None, "handlauf_ruhe_seit": None, "lauf_arbeit_s": None, "lauf_arbeit_at": None, **nachlauf_leeren(zeile), **{k: None for k in LAUF_BEOBACHTUNG_SPALTEN}}  # Beobachtung: Regel P 27.09.2026
    return {k: v for k, v in neu.items() if not spalte_unveraendert(zeile.get(k), v)}  # Regel P 27.09.2026: die JSON-Spalte lauf_pausen_json (Dateiende)


# ----------------------------------------------------------------------
# Stufe 1b-1b, Entwurf A (11.09.2026): nie ohne Plan schneiden - Wege 3 und 10.
#
# Befund (Karte der Schnittwege zu 1b-1): In einer ANGENOMMENEN Laden-Wartezeit
# (arm_requested_at gesetzt) schaltete FOXplugs an zwei Stellen ohne Blick darauf
# aus, ob die Maschine schon lief:
#   Weg 3   der Abbruch (Automatik-Knopf der Karte 'pause', zweiter Druck auf
#           "Laden" in der Zentrale '', "Jetzt" run_now): Dose aus. Hatte die
#           Maschine angefangen, blieb die Waesche ohne Plan stehen - genau der
#           Doppeldruck, den der Betreiber ausschliesst ("lieber getrennt").
#   Weg 10  eine Wartezeit aus einer eingefrorenen Zeile (Geraet gesperrt,
#           FOXplugs aus) wirkte im ersten Takt danach, als waere sie frisch: ein
#           Anlauf ab der Schnittschwelle galt als Programmstart nach "Laden"
#           (Schnitt, Plan), auch ein Handlauf aus der Zwischenzeit; ohne Anlauf
#           schaltete die Frist aus, auch wenn der Merker einen Lauf kannte.
#
# Die Regel: In der Wartezeit schaltet FOXplugs ohne Plan nur aus, solange die
# Maschine NICHT angefangen hat. "Angefangen" heisst: der Handlauf-Merker steht
# nach DIESEM Takt (laden_lauf_hat_begonnen) - dieselbe Messung, mit der 1b-1
# "Laden" ablehnt, also eine Lesung ab _arm_cutoff_threshold_w bei eingeschalteter
# Dose, seit der Merker zuletzt endete. Hat sie angefangen, verfaellt die
# Wartezeit ohne Schalten. Der Merker bleibt stehen, damit ist der Lauf ab da ein
# Handlauf wie in 1b-1: "Laden" wird abgelehnt, die Lage zeigt "handlauf".
#   Abbruch  schaltet nur ohne Merker aus. Der neue Befehl bleibt, wie er ist:
#            'pause' und None tun in idle nichts weiter; run_now uebernimmt den
#            Lauf im naechsten Takt wie "Jetzt" auf einen Handlauf (in 1b-1
#            unveraendert, die Lage bietet "Jetzt" dort nicht an).
#   Frist    raeumt Wartezeit und Befehl wie bisher, schaltet aber nur ohne Merker
#            aus. Das trifft auch den lebenden Frist-Takt: ein Lauf, der in der
#            Wartezeit einmal ueber der Schwelle war und seither darunter liegt,
#            wird nicht mehr ohne Plan geschnitten.
#   Schnitt  (nach armed, mit Plan) nur, solange die Wartezeit lebt. Der erste Takt
#            ab ARM_REQUEST_TIMEOUT_MINUTES beendet sie; ein lebender Takt sieht sie
#            also hoechstens einen Takt nach der Frist (alle 20 s, dazu ein Takt je
#            Dienstaufruf). Wer sie spaeter als Frist + LADEN_TAKTRESERVE_MINUTEN
#            sieht, hat Takte verpasst - die Zeile war eingefroren
#            (laden_wartezeit_eingefroren). Die Reserve laesst den lebenden
#            Frist-Takt, wie er ist: dort schlaegt die Armierung die Frist (F2).
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - ein Einfrieren, das vor Frist + Reserve endet (HA-Neustart um 40 s, eine
#     kurze Sperre): die Wartezeit lebt weiter, ein Anlauf darin gilt als
#     Laden-Start und wird geschnitten, auch einer, den jemand in der Sperre von
#     Hand gestartet hat.
#   - eine eingefrorene Wartezeit, deren erster Takt danach in eine stromarme Phase
#     eines Laufs faellt, den der Merker nicht gesehen hat (in der Sperre begonnen):
#     Frist-Aus wie bisher, ein Aus ohne Plan.
#   - ein Abbruch, waehrend die Maschine angefangen hat, aber noch nie die
#     Schnittschwelle erreicht hat: Aus wie bisher. An der Leistung ist das von
#     "noch nicht gestartet" nicht zu trennen (1b-1: "erst Laden, dann Start").
#   - ein Merker, der in der Wartezeit schon wieder beendet ist
#     (CYCLE_END_HOLD_MINUTES im Band): gilt als nicht angefangen.
#   - der zweite Druck in der Zentrale VOR dem Programmstart: bricht ab und
#     schaltet aus wie bisher. Die Kachel schaltet um statt zu wiederholen; das
#     gehoert in die Bedienung (Stufe 2), nicht in den Schritt.
#   - "Jetzt" in der Wartezeit bei laufender Maschine: kein Aus mehr, aber
#     FOXplugs uebernimmt den Lauf (scheduled, running) mit Laufende-Aus und
#     Lerneintrag, wie bei "Jetzt" auf einen Handlauf.

LADEN_TAKTRESERVE_MINUTEN = 2.0


def laden_lauf_hat_begonnen(
    stored: dict[str, Any] | None,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    now_ts: float, programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> bool:
    """Hat die Maschine in der Laden-Wartezeit angefangen? Der Merker nach DIESEM Takt.

    Ohne den Trockner-Vorbehalt von laden_sperrgrund: dort geht es darum, ob
    "Laden" angenommen wird, hier um ein Aus ohne Plan. Der Trockner hat ohnehin
    keine Wartezeit (PROFILE_RUNS_IMMEDIATELY).
    """
    return handlauf_laeuft(handlauf_zeile(stored, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=programmzeile, profile=profile))


def laden_wartezeit_eingefroren(arm_requested_at: float, now_ts: float) -> bool:
    """Sieht dieser Takt die Wartezeit spaeter, als ein lebender Takt sie je saehe?"""
    return (now_ts - arm_requested_at) / 60.0 >= ARM_REQUEST_TIMEOUT_MINUTES + LADEN_TAKTRESERVE_MINUTEN


# ======================================================================
# STUFE 1b-2, BAUSTUFE 1 (11.09.2026): DIE BEFEHLE
#
# Betreiber, 11.09.2026 (docs/foxplugs_bedienung_2026-09-11.md): ist ein Programm gewaehlt, gibt es die
# Wahl zwischen Automatik, Termin und Jetzt, und fuer die Knoepfe lieber getrennt: kein Knopf mit zwei
# Bedeutungen, ein nicht erkannter Druck darf beim zweiten Druck nichts anderes
# bewirken. Also ausdrueckliche, wiederholbare Befehle und ein ausdrueckliches
# Abbrechen, kein Umschalten.
#
# EINE Quelle: befehle_erlaubt. Drei Fragesteller:
#   Dienst   foxcore.foxplugs_befehl (__init__.py, Dateiende) prueft vor dem Schreiben.
#   Lage     geraetelage bietet genau die erlaubten Befehle an (Stufe 2 zeichnet sie).
#   Schritt  _bedienschritt prueft einen Dienstbefehl im ersten Takt seiner
#            Ausfuehrung noch einmal, mit dem Handlauf-Merker nach DIESEM Takt.
#
# Die Mechanik ist die bestehende: automatik und termin = "Laden" (arm), jetzt =
# run_now (der Trockner in idle: arm, sein Sofort-Weg), abbrechen = die Wartezeit
# bzw. armed/scheduled beenden. Neu ist die Spalte betriebsart (automatik|termin|
# jetzt|hand) samt termin_fertig_um: sie traegt den Auftrag, den die Uebersteuerung
# beim Einschalten vergisst, und lebt, solange er lebt (betriebsart_nach_takt).
#
# WAS DIESE BAUSTUFE NICHT AENDERT (Geltungsbereich):
#   - Die alten Uebersteuerungen (set_foxplugs_device_override: arm, run_now, start,
#     pause) wirken wie bis 6abd5ea; sie tragen keine Betriebsart, befehle_erlaubt
#     wird fuer sie nicht gefragt. EINE Ausnahme mit Absicht: run_now im Zustand
#     armed plant sofort wie "start" (bis 6abd5ea erst ueber einen geplanten Block,
#     und gar nicht, solange die Planung hielt).
#   - Keine Sperre (Baustufe 3). Deshalb schaltet die Programmwahl die Dose NICHT
#     ein; der Nachtrag des Betreibers vom 11.09. (mit der Programmwahl
#     aufgehoben, die Maschine braucht dann auch Strom) gehoert zur Sperre.
#   - Die Termin-Rechnung ("fertig um") steht im Block der Baustufe 2 darunter
#     (termin_plan). Bis sie stand, wurde termin mit einem Platzhaltergrund
#     abgelehnt; ein angenommener und wie Automatik geplanter Termin waere eine
#     Zusage gewesen, die nicht haelt.
#   - Ein Geraet ohne Programme bekommt keine Befehle (kein_programmgeraet). Seit Stufe 3b gibt es keines mehr;
#     der Riegel bleibt, falls FOXPLUGS_PROFILES und PROGRAMMGERAETE einmal auseinanderlaufen.
#   - Die Wiederholung einer laufenden Betriebsart bietet die Lage nicht an; der
#     Dienst nimmt sie ohne Aenderung an (befehl_in_kraft).

SERVICE_FOXPLUGS_BEFEHL = "foxplugs_befehl"
# Reihenfolge der Knoepfe, Programmwahl zuerst (dann Automatik, Termin, Jetzt).
BEFEHLE = ("programm_waehlen", "automatik", "termin", "jetzt", "abbrechen")
# Geraete mit Programmen. Automatik und Termin nur fuer die mit Fenster; der Trockner
# laeuft immer sofort (Betreiber 11.09.: nasse Waesche faengt an zu riechen).
PROGRAMMGERAETE = frozenset({"washer", "dishwasher", "dryer"})
PLANBARE_PROFILE = PROGRAMMGERAETE - PROFILE_RUNS_IMMEDIATELY
# Baustufe 2: so weit darf ein Termin "fertig um" hoechstens voraus liegen ("heute oder
# morgen"). Vorschlag, keine Betreiberzahl - sie begrenzt die Tastenliste der Karte
# (termin_vorschlaege) und faengt einen vertippten Tag oder Monat ab. Hier oben, weil die
# Texttafel sie nennt.
TERMIN_HORIZONT_STUNDEN = 24.0
# EINE Texttafel fuer die Ablehnungen, wie GRUND_TEXTE fuer die Plannotizen.
BEFEHL_GRUND_TEXTE: dict[str, str] = {
    "aus": "FOXplugs oder dieses Gerät ist ausgeschaltet",
    "kein_programmgeraet": "kein Programmgerät (Wasch-, Spülmaschine oder Trockner)",
    "zustand_unbekannt": "unbekannter Zustand",
    "keine_programme": "für dieses Gerät sind keine Programme hinterlegt",
    "immer_sofort": "läuft immer sofort - nur Jetzt",
    "nur_jetzt": "Wiederanlauf nach Stromunterbrechung nicht bestätigt - nur Jetzt (Gerätefeld nur_jetzt)",
    "einlernen": "lernt noch - im Einlernen gibt es nur Jetzt",
    "grundlast": "misst noch die Grundlast - Jetzt wirkt erst danach",
    "laeuft": "läuft gerade",
    # 23.09.2026: bis dahin "kein Abschalten, kein Lerneintrag". Beide Haelften sind mit A und A2 falsch geworden -
    # ein Handlauf MIT vorheriger Wahl wird gelernt, und danach schaltet FOXplugs die Dose ab. Wahr bleibt der Grund,
    # warum die Bedienung hier ablehnt: jetzt zu waehlen kaeme fuer diesen Lauf zu spaet.
    # 24.09.2026: DERSELBE Grund steht jetzt auch am Trockner an der Programmwahl (wahl_etikettiert_lauf fragt den
    # Merker, nicht das Profil). Der Text sagt darum, was der Bediener statt der Wahl tun kann. Er muss fuer ALLE VIER
    # Knoepfe stimmen, die diesen Grund tragen koennen (programm_waehlen, automatik, termin, jetzt) - es gibt einen
    # Text je GRUND, nicht je Knopf; deshalb steht hier "für diesen Lauf" und nicht "für diese Wahl".
    "handlauf": "läuft von Hand - für diesen Lauf zu spät: eine Wahl würde ihn nachträglich etikettieren und lernen. Nach dem Lauf geht es wieder; die Wahl LÖSCHEN geht jederzeit",
    # "wartet_auf_start" ("Laden wartet auf den Programmstart - erst abbrechen") ist seit 26.09.2026 kein Grund mehr (Dateiende).
    "auftrag_laeuft": "ein Auftrag läuft schon - erst abbrechen",
    "kein_programm": "erst ein Programm wählen",
    "termin_ohne_lauf": "Termin braucht mindestens einen gelernten Lauf dieses Programms",
    "termin_nicht_haltbar": "Termin nicht haltbar - zu früh, oder der Lauf fiele in die Ruhezeit oder vor die Frühgrenze",
    "termin_zu_weit": f"Termin liegt mehr als {TERMIN_HORIZONT_STUNDEN:g} h voraus",
    "nichts_abzubrechen": "nichts abzubrechen - kein Auftrag, keine Programmwahl und keine als eingeschaltet gemeldete Dose, oder Abbrechen ist schon vorgemerkt und wartet auf den nächsten Takt",
    "gesperrt": "gesperrt - die Dose bleibt stromlos, bis ein Programm gewählt ist",
}


def _abbrechbar(zeile: dict[str, Any] | None) -> bool:
    """Gibt es einen Auftrag, den "abbrechen" beenden kann, ohne eine laufende Maschine anzufassen?

    armed und scheduled (die Dose ist aus oder wird erst eingeschaltet), eine
    Laden-Wartezeit, oder ein Befehl, den noch kein Takt ausgefuehrt hat. running
    nie: FOXplugs schaltet eine laufende Maschine auf keinen Befehl hin ab.
    """
    z = zeile or {}
    state = z.get("state")
    if state in ("armed", "scheduled"):
        return True
    if state == "running":
        return False
    return _number(z.get("arm_requested_at")) is not None or z.get("manual_override") in ("arm", "run_now", "start")


def befehle_erlaubt(
    zeile: dict[str, Any] | None,
    programmzeile: dict[str, Any] | None,
    geraet: dict[str, Any],
    now_ts: float,
    aktiv: bool = True,
    sperre_aktiv: bool = False, switch_is_on: bool | None = None,
) -> dict[str, str | None]:
    """Welcher Befehl jetzt eine AENDERUNG bewirken darf: je Befehl None oder die Kennung des Grunds.

    zeile          die Geraetezeile (Schritt: Merker nach diesem Takt; Lage: {**stored,
                   **result}; Dienst: die Ablage, gelesen unter _STATE_LOCK)
    programmzeile  die Zeile der GUELTIGEN Programmwahl (auftrags_programmzeile)
    geraet         der Eintrag aus foxplugs_devices (profile, switch_entity_id, nur_jetzt)
    aktiv          FOXplugs an UND Geraet freigegeben
    sperre_aktiv   die Sperre dieses Geraets ist scharf (Baustufe 3, Vorgabe aus); switch_is_on die Lesung des Schalters (True/False/None), nur fuer abbrechen (13.09.2026)

    Reihenfolge der Gruende: erst das Geraet (aus, Profil, nur_jetzt), dann der
    Zustand, dann die Wahl. Die Wiederholung der laufenden Betriebsart ist hier keine
    Aenderung ("auftrag_laeuft"); der Dienst nimmt sie ohne Aenderung an
    (befehl_in_kraft). So bietet die Lage keinen Knopf an, der nichts tut, und ein
    zweiter Druck bewirkt nichts anderes als der erste.

    ZWEI Handlauf-Regeln, und sie sind mit Absicht verschieden (24.09.2026):
      automatik / termin / jetzt  laden_sperrgrund, dieselbe wie im Laden-Weg - der Trockner
                                  ist ausgenommen, sein Drehschalter zieht 15 bis 17 W und er
                                  hat gar keine Laden-Wartezeit.
      programm_waehlen            wahl_etikettiert_lauf, und die fragt den MERKER, also jedes
                                  Profil gleich. Gegenstand ist der Gutschriftpfad, nicht
                                  "Laden"; Begruendung und Messung stehen dort.
    """
    z = zeile or {}
    profile = str(geraet.get("profile") or "")
    state = str(z.get("state") or "calibrating_standby")
    if not aktiv or state == "disabled":
        return dict.fromkeys(BEFEHLE, "aus")
    if profile not in PROGRAMMGERAETE:
        return dict.fromkeys(BEFEHLE, "kein_programmgeraet")
    if state not in ("calibrating_standby", "calibrating_learning", "idle", "armed", "scheduled", "running"):
        return dict.fromkeys(BEFEHLE, "zustand_unbekannt")
    device_key = device_key_for(geraet) or ""
    wartet = state == "idle" and _number(z.get("arm_requested_at")) is not None
    handlauf = state == "idle" and not wartet and laden_sperrgrund(z, profile) is not None
    offen = _abbrechbar(z)

    if not programme_namen(device_key, nur_waehlbare=True):  # Stufe 4: ausgeblendete sind nicht waehlbar (Dateiende)
        wahl = "keine_programme"
    else:
        # A (23.09.2026): eine Wahl MITTEN im Lauf waere nachtraegliches Etikettieren - seit A wird ein Handlauf mit
        # gueltiger Wahl gelernt, und "wenn VORHER ein Programm gewaehlt war" ist die Betreiberbedingung. Die Frage
        # stellt wahl_etikettiert_lauf, dieselbe Funktion, die auch set_foxplugs_program fragt (Nacharbeit 23.09.).
        # Sie bekommt KEIN Profil (24.09.2026): der Grund der Wahl haengt am Merker, nicht an der Stufe daneben -
        # `handlauf` eine Zeile weiter oben ist die LADEN-Regel und gilt weiter fuer automatik/termin/jetzt.
        wahl = wahl_etikettiert_lauf(z)

    if profile not in PLANBARE_PROFILE:
        planbar = "immer_sofort"
    elif geraet.get("nur_jetzt"):
        planbar = "nur_jetzt"
    elif state in ("calibrating_standby", "calibrating_learning"):
        planbar = "einlernen"
    elif state == "running":
        planbar = "laeuft"
    elif handlauf:
        planbar = "handlauf"
    elif offen:
        planbar = "auftrag_laeuft"
    elif gewaehltes_programm(z, now_ts) is None:
        planbar = "kein_programm"
    else:
        planbar = None
    termin = planbar
    if termin == "auftrag_laeuft" and z.get("betriebsart") != "termin" and state != "scheduled":
        # B (Betreiberauftrag 23.09.2026: die Steuerung war umstaendlich): "Termin" ueberholt einen
        # Auftrag, den er ersetzen kann - genauso, wie "jetzt" das schon darf (es blockt nur gegen sich selbst). Ohne
        # das waere Termin unter B nach JEDER Programmwahl nur noch ueber Abbrechen erreichbar, denn die Wahl setzt
        # jetzt selbst einen Auftrag; und das ist der Normalfall: waehlen, beladen, starten - und erst dann an die
        # Uhrzeit denken. Nur gegen einen stehenden TERMIN bleibt es "auftrag_laeuft".
        # Die Kette darueber ist damit durch: uebrig sind genau die zwei Gruende hinter der offen-Regel. Sie hier
        # nachzuziehen statt offen aus der Kette zu heben, haelt die Gruendereihenfolge fuer automatik zeichengleich
        # (sonst hiesse dieselbe Lage fuer Automatik plotzlich "kein_programm" statt "auftrag_laeuft").
        # NICHT in scheduled (Nacharbeit 23.09.2026, Gegenpruefung): dort steht der Plan schon, und KEIN Takt rechnet
        # ihn neu - der Dienst nahm den Termin an, schrieb betriebsart und Frist, und der Lauf startete trotzdem zum
        # alten Block (gemessen: 60 Takte, scheduled_start_utc und plan_note unveraendert). Eine angenommene und
        # stillschweigend verworfene Frist ist schlimmer als ein ehrliches "erst abbrechen". In armed und in der
        # Laden-Wartezeit rechnet der Takt neu, dort ueberholt Termin weiter.
        termin = None if gewaehltes_programm(z, now_ts) is not None else "kein_programm"
    termin = sonne_morgen_ueberholbar(termin, z, now_ts)  # 26.09.2026: auch geplant, der Dienst plant neu (Dateiende)
    if termin is None and not _programmzeile_traegt(programmzeile):
        termin = "termin_ohne_lauf"
    elif termin is None and not _termin_erreichbar(z, programmzeile, geraet, now_ts):
        # Baustufe 2: kein einziger Termin im Horizont haltbar (ein Programm laenger als der
        # Tag zwischen Fruehgrenze und Ruhezeit) - dann keinen Knopf ohne Tastenliste anbieten.
        termin = "termin_nicht_haltbar"

    if state == "calibrating_standby":
        jetzt = "grundlast"
    elif state == "running":
        jetzt = "laeuft"
    elif handlauf:
        jetzt = "handlauf"
    elif wartet:  # 26.09.2026 (Betreiber 23.09.: ausser man waehlt Jetzt): Jetzt ueberholt die Laden-Wartezeit, vor UND nach dem
        jetzt = None  # Start an der Maschine - bis dahin "wartet_auf_start". Die Mechanik: jetzt_ueberholt_wartezeit (Dateiende)
    elif offen and z.get("betriebsart") == "jetzt":
        jetzt = "auftrag_laeuft"
    else:
        jetzt = None

    if abbrechen_lauf(z) and not umladen_wartet(z, profile):  # Betreiberentscheidung 13.09.2026: laeuft die Maschine, wird nie abgeschnitten (Dateiende); Urteil 27.09.: die Umladefrist ist kein Lauf
        abbrechen = "laeuft"
    elif abbrechen_etwas_da(z, now_ts, switch_is_on):  # Auftrag, gueltige Wahl oder Dose an - Abbrechen entfernt alles
        abbrechen = None
    else:
        abbrechen = "nichts_abzubrechen"
    if gesperrt_jetzt(sperre_aktiv, z, profile, now_ts, aktiv):
        # Baustufe 3: gesperrt gibt es genau einen Knopf, die Programmwahl. Betreiber
        # 11.09.2026: "es darf keinem Modul was bereitgestellt werden oder angezeigt
        # werden was gerade gesperrt ist". Auch "Jetzt" nicht - bis 6abd5ea lief ein
        # Jetzt ohne Programm und wurde als Lauf ohne Programm gezaehlt. Der Grund der
        # Programmwahl bleibt ihr eigener (handlauf, keine_programme): laeuft von Hand
        # ein Programm, waehlt man auch gesperrt keins dazu.
        return {befehl: (wahl if befehl == "programm_waehlen" else "gesperrt") for befehl in BEFEHLE}
    return {"programm_waehlen": wahl, "automatik": sonne_morgen_ueberholbar(planbar, z, now_ts), "termin": termin, "jetzt": jetzt, "abbrechen": abbrechen}  # 26.09.2026 (Dateiende)


def befehl_in_kraft(
    befehl: str,
    zeile: dict[str, Any] | None,
    now_ts: float,
    programm_id: str | None = None,
    fertig_um: float | None = None, switch_is_on: bool | None = None,
) -> bool:
    """Wirkt dieser Befehl schon? Dann nimmt der Dienst ihn an und aendert nichts.

    Verlangt ist Idempotenz: zweimal "jetzt" aendert nichts, und
    aus einer Wiederholung wird nie ein anderer Befehl. "abbrechen" wirkt schon, wenn
    nichts mehr zu entfernen ist und nichts laeuft (Betreiberentscheidung 13.09.2026) - ein zweiter Druck ist kein Fehler. Steht Abbrechen noch vor seinem Takt, wirkt keine Programmwahl schon: sie ist zum Entfernen vorgemerkt (15.09.2026, Dateiende).
    """
    z = zeile or {}
    auftrag = z.get("state") == "running" or _abbrechbar(z)
    if befehl in ("automatik", "jetzt"):
        return z.get("betriebsart") == befehl and auftrag
    if befehl == "termin":
        return (
            z.get("betriebsart") == "termin" and auftrag
            and _number(z.get("termin_fertig_um")) == _number(fertig_um)
        )
    if befehl == "abbrechen":
        return (z.get("state") == "running" and z.get("manual_override") == ABBRECHEN_WUNSCH and _number(z.get("cycle_started_at")) is None) or (not abbrechen_lauf(z) and not abbrechen_etwas_da(z, now_ts, switch_is_on))  # Urteil 2 27.09.2026: der Wunsch in der Umladefrist steht bis zu seinem Takt (Dateiende)
    if befehl == "programm_waehlen":
        return programm_id is not None and z.get("manual_override") != ABBRECHEN_WUNSCH and gewaehltes_programm(z, now_ts) == programm_id
    if befehl == SONNE_MORGEN:  # 26.09.2026: in Kraft, solange sein Zieltag nicht vorbei ist (Nacharbeit, Dateiende)
        return z.get("betriebsart") == SONNE_MORGEN and auftrag and sonne_morgen_in_kraft(z, now_ts)
    return False


def befehl_felder(
    befehl: str, zeile: dict[str, Any] | None, geraet: dict[str, Any], fertig_um: float | None = None,
    now_ts: float | None = None,
) -> dict[str, Any]:
    """Was der Dienst fuer einen erlaubten Befehl in die Geraetezeile schreibt - die bestehende Mechanik.

    abbrechen in armed/scheduled schreibt den Zustand selbst (idle): dort ist die Dose
    aus, es gibt nichts zu schalten, und ein Befehl "pause" hielte das Geraet nur
    angehalten in armed. Eine Laden-Wartezeit beendet der Takt (Abbruchzweig in idle);
    er schaltet nur ab, solange die Maschine nicht angefangen hat (1b-1b, Weg 3).
    Betreiberentscheidung 13.09.2026: ueber Programmwahl und Dose entscheidet der naechste Takt - Lauf begonnen: die Wahl bleibt, kein Aus; sonst Wahl weg, Dose aus (ABBRECHEN_WUNSCH, abbrechen_nach_takt, Dateiende).
    """
    z = zeile or {}
    if befehl in ("automatik", "termin", SONNE_MORGEN):
        return {
            "manual_override": "arm",
            "betriebsart": befehl,
            "termin_fertig_um": fertig_um if befehl == "termin" else None,
            **sonne_morgen_felder(befehl, z, now_ts),  # 26.09.2026: Zieltag, und aus einem Plan zurueck nach armed (Dateiende)
        }
    if befehl == "jetzt":
        sofort = str(geraet.get("profile") or "") in PROFILE_RUNS_IMMEDIATELY and z.get("state") == "idle"
        return {"manual_override": "arm" if sofort else "run_now", "betriebsart": "jetzt", "termin_fertig_um": None}
    if befehl == "programm_waehlen":
        # B (Betreiberauftrag 23.09.2026: nach der Programmwahl gilt immer Automatik,
        # ausser man waehlt Jetzt). Hier und nur hier, weil befehl_felder die EINZIGE
        # Stelle im Modul ist, die betriebsart auf einen Wert setzt - damit wirkt B fuer alle Wege des Dienstes
        # zugleich: Kartendialog, Ein-Tipp, die Automation "Sonne morgen" und jeden kuenftigen Aufrufer.
        # "Jetzt" und "Termin" ueberholen, weil der Dienst die Felder des AUSDRUECKLICHEN Befehls oben einmischt.
        profil = str(geraet.get("profile") or "")
        if z.get("state") != "idle" or _abbrechbar(z):
            return {}                                   # laeuft, Einlernen, oder ein Auftrag steht schon - nur Etikett
        if handlauf_laeuft(z):
            # NACHARBEIT 23.09.2026 (Gegenpruefung): laeuft schon ein Lauf, gibt die Wahl KEINEN Strom - sie ist dann
            # das Etikett, als das services.yaml sie beschreibt. Ohne diese Zeile machte B2 aus einem seit 30 min von
            # Hand laufenden Trockner im selben Takt einen FOXplugs-Lauf (state running, powered_at jetzt, turn_on)
            # und lernte die Dauer AB DEM DRUCK - genau die Verfaelschung, die am 19.09.2026 an tr2-07 schon einmal
            # 82,2 statt rund 40 min eingetragen hat. Fuer die planbaren Profile sagt laden_sperrgrund unten dasselbe;
            # der Trockner ist dort ausgenommen (Drehschalter 15-17 W), deshalb steht die Frage hier am Merker selbst.
            return {}
        if profil in PROFILE_RUNS_IMMEDIATELY:
            # B2 (ausdrueckliche Betreiberwahl 23.09.2026, gegen die Empfehlung): am Trockner gibt die Wahl Strom
            # wie "Jetzt". Das Geraet kennt keine Automatik ("immer_sofort"), ein Plan waere dort nichts. Folge,
            # benannt: ein Programm antippen startet die Maschine - nachsehen, ohne zu starten, geht dort nicht mehr.
            # Die Wirkung kommt aus DEMSELBEN Zweig wie der Knopf "Jetzt", nicht aus einer zweiten Fassung davon.
            return befehl_felder("jetzt", z, geraet)
        if profil not in PLANBARE_PROFILE or geraet.get("nur_jetzt") or laden_sperrgrund(z, profil):
            return {}                                   # kein Plan moeglich - die Wahl ist nur Etikett
        return {"manual_override": "arm", "betriebsart": "automatik", "termin_fertig_um": None}
    if befehl == "abbrechen":
        felder: dict[str, Any] = {"manual_override": ABBRECHEN_WUNSCH, "betriebsart": None, "termin_fertig_um": None}  # die Wahl nimmt erst der Takt (15.09.2026)
        if z.get("state") in ("armed", "scheduled"):  # Urteil 2 27.09.2026: NICHT die Umladefrist - dort bleibt die Zeile running, und der Takt mit Schalterlesung entscheidet (umladen_abbrechen_nach_takt, Dateiende)
            felder.update(
                state="idle", scheduled_start_utc=None, scheduled_end_utc=None, plan_note=None, plan_solar_kwh=None
            )
        return felder
    return {}


def _fehlstart_folgezustand(stored: dict[str, Any] | None, attempts: int) -> str:
    """Wohin ein Start ohne Anlauf fuehrt (_failed_start_update).

    Nach "Jetzt" (betriebsart jetzt) nach idle: wer "jetzt" gesagt hat, will keinen
    Plan, und ein zweiter Versuch aus armed waere ein Lauf, den niemand bestellt hat.
    Die Dose schaltet der running-Zweig ohnehin ab, die Programmwahl bleibt (geleert
    wird sie nur nach einem gutgeschriebenen Lauf oder nach PROGRAM_SELECTION_TTL_HOURS).
    Sonst wie bis 6abd5ea: zurueck nach armed, nach FAILED_START_MAX_ATTEMPTS idle.
    """
    if str((stored or {}).get("betriebsart") or "") == "jetzt":
        return "idle"
    return "armed" if attempts < FAILED_START_MAX_ATTEMPTS else "idle"


def betriebsart_nach_takt(stored: dict[str, Any] | None, result: dict[str, Any] | None) -> dict[str, Any]:
    """Die Betriebsart lebt, solange ihr Auftrag lebt - danach wird sie geleert.

    Ein Auftrag lebt in running (auch "startet"), armed und scheduled, in einer
    Laden-Wartezeit und solange ein Befehl auf seinen Takt wartet (_abbrechbar).
    Endet er (Laufende, Fehlstart nach Jetzt, Frist, Abbruch, Laufklammer, verworfener
    Befehl), steht die Zeile in idle ohne Auftrag, und betriebsart/termin_fertig_um
    werden leer. EINE Regel statt einer Zeile an jedem Ende; ein neues Ende laeuft
    mit. Nur geaenderte Felder, wie handlauf_nach_takt.
    """
    z = {**(stored or {}), **(result or {})}
    if z.get("betriebsart") is None and z.get("termin_fertig_um") is None and z.get("sonne_morgen_tag") is None:
        return {}
    if z.get("state") == "running" or _abbrechbar(z):
        return {}
    return {"betriebsart": None, "termin_fertig_um": None, **({"sonne_morgen_tag": None} if z.get("sonne_morgen_tag") is not None else {})}  # 26.09.2026


def _offener_dienstbefehl(stored: dict[str, Any] | None, manual_override: str | None) -> str | None:
    """Der Dienstbefehl, den dieser Takt zum ERSTEN Mal ausfuehrt, oder None.

    Nur in idle: nur dort kann zwischen Dienst und Takt ein Handlauf beginnen, der
    den Befehl unzulaessig macht. Eine laufende Wartezeit (arm_requested_at gesetzt)
    ist schon ausgefuehrt. Alte Uebersteuerungen (ohne betriebsart) sind keine
    Dienstbefehle und laufen unveraendert.
    """
    z = stored or {}
    art = z.get("betriebsart")
    if z.get("state") != "idle" or art not in ("automatik", "termin", "jetzt", SONNE_MORGEN):
        return None
    if manual_override == "run_now" and art == "jetzt":
        return art
    if manual_override == "arm" and _number(z.get("arm_requested_at")) is None:
        return art
    return None


def _bedienschritt(device: dict[str, Any], sperre_aktiv: bool = False, **kw: Any) -> dict[str, Any]:
    """Der Takt eines Geraets: Sperre, Dienstbefehl nachpruefen, _step_device, Betriebsart fortschreiben.

    Der Dienst prueft beim Aufruf; der Takt, der den Befehl ausfuehrt, fragt DIESELBE
    Funktion noch einmal, mit dem Handlauf-Merker nach diesem Takt (wie der Laden-Weg
    mit laden_sperrgrund). Anlass: ein "Jetzt" auf einen Handlauf, der zwischen Dienst
    und Takt begonnen hat, wuerde ihn uebernehmen (scheduled, Handstart-Uebergabe) und
    am Ende abschalten - gegen die Regel vom 14.08. Ein verworfener Befehl ist
    verbraucht, ohne zu schalten. Alles andere laeuft unveraendert durch _step_device.

    sperre_aktiv (Baustufe 3): die Sperre dieses Geraets. Sie wirkt VOR und NACH
    _step_device, nicht darin (sperre_takt): sie verbraucht einen Befehl, den sie nicht
    zulaesst, und sie schaltet die Dose - aber nur, wenn der Schritt selbst nicht
    schaltet. Damit ist der Schaltweg bei sperre_aktiv=False Zeichen fuer Zeichen der
    von 6abd5ea; die Vorgabe False ist die Vorgabe der Spalte. Zuletzt verbraucht abbrechen_nach_takt den Ausschaltwunsch nach Abbrechen (13.09.2026).
    """
    stored = kw.get("stored") or {}
    now_ts = kw["now"].timestamp()
    sperre = sperre_takt(
        sperre_aktiv, stored, str(device.get("profile") or ""),
        kw["switch_is_on"], kw["switch_confirmed_off"], kw["power_w"], now_ts, programmzeile=kw.get("program_stored"), voreinstellungen=voreinstellungen_von(device),
    )
    befehl = None if sperre["verbraucht"] else _offener_dienstbefehl(stored, kw.get("manual_override"))
    verwerfen = sperre["verbraucht"]
    if befehl is not None:
        zeile = {
            **handlauf_zeile(stored, kw["switch_is_on"], kw["switch_confirmed_off"], kw["power_w"], now_ts, programmzeile=kw.get("program_stored"), profile=str(device.get("profile") or "")),
            "manual_override": None,
            "betriebsart": None,
            "termin_fertig_um": None,
        }
        # sperre_aktiv steht hier mit Absicht, obwohl es heute nichts aendert: was die Sperre
        # verwirft, hat sperre_takt oben schon verbraucht (befehl ist dann None). Die Zeile
        # haelt die Regel "der Takt fragt DIESELBE Funktion wie der Dienst" auch dann, wenn
        # sich eine der beiden Seiten aendert. Kein Mutant deckt sie - sie ist doppelt.
        verwerfen = dienst_befehl_grund(befehl, befehle_erlaubt(zeile, kw.get("program_stored"), device, now_ts, True, sperre_aktiv), zeile, now_ts) is not None
    if verwerfen:
        kw["manual_override"] = None
        result = _step_device(**kw, voreinstellungen=voreinstellungen_von(device))
        result.update(manual_override=None, betriebsart=None, termin_fertig_um=None)
    else:
        result = _step_device(**kw, voreinstellungen=voreinstellungen_von(device))
        result.update(betriebsart_nach_takt(stored, result))
    if sperre["dispatch"] is not None and "_dispatch" not in result:
        result["_dispatch"] = sperre["dispatch"]  # nur, wenn der Schritt selbst nicht schaltet
    # Die drei Merkspalten gehen in DEMSELBEN Takt in die Ablage, in dem die Entscheidung
    # fiel - Bauform handlauf_nach_takt. Der Stempel haengt an LESUNGEN, nicht am Befehl.
    result.update(sperre_nach_takt(sperre_aktiv, stored, result, str(device.get("profile") or ""), kw["switch_is_on"], kw["switch_confirmed_off"], kw["power_w"], now_ts, programmzeile=kw.get("program_stored"))); return kette_hand_aus_nach_takt(stored, abbrechen_nach_takt(stored, result, kw["switch_is_on"], kw["switch_confirmed_off"], kw["power_w"], now_ts, programmzeile=kw.get("program_stored"), profile=str(device.get("profile") or "")), str(device.get("profile") or ""), kw["switch_is_on"], kw["switch_confirmed_off"], now_ts)  # Urteil Stufe 2 28.09.2026 F3: NACH Abbrechen - ein Mensch hat die Dose ausgeschaltet (Dateiende)


# ======================================================================
# STUFE 1b-2, BAUSTUFE 2 (11.09.2026): DER TERMIN "FERTIG UM"
#
# Betreiber, 11.09.2026 (docs/foxplugs_bedienung_2026-09-11.md): Termin heisst, man gibt an, wann die Maschine
# fertig sein soll, und sie startet so, dass sie dann fertig ist - Start = Termin minus gelernte Programmdauer mit Reserve. Dazu seine
# Regel "dieselbe Zahl fuer Entscheider und Anzeige".
#
# DIE RECHNUNG (termin_plan), EINE fuer Dienst, Schritt und Lage:
#   Bedarf   Bloecke x 15 + Marge aus planwerte/planungszeile (Ueberhang, Endhaltezeit,
#            Anlaufzeit) - UNGERUNDET, genau die Zahl, mit der der Zuendwaechter
#            (_run_would_break_quiet) die Nachtruhe prueft; die Lage zeigt sie gerundet als
#            bedarf_min. WM2 mit Schnell/Mix (wm2-04): 6 Bloecke + 20 min = 110 min.
#   Start    Termin minus Bedarf, auf die Viertelstunde ABgerundet (_viertelstunde_ab);
#            ceil_to_slot rundet nie ab, hier waere Aufrunden eine gebrochene Zusage.
#            fertig 17:00 -> 15:10 -> Start 15:00.
#   Grenzen  nie vor ceil_to_slot(jetzt), der naechsten Viertelstunde; nicht vor der
#            Fruehgrenze (_window_floor: PROFILE_EARLIEST_HOUR und Ende der Ruhezeit); und der
#            Zuendwaechter selbst, gefragt fuer Start + LADEN_TAKTRESERVE_MINUTEN - so spaet
#            zuendet ein lebender Takt hoechstens. Ohne die Reserve verwirft der Waechter einen
#            Block, dessen Bedarf genau um 22:00 endet, beim Zuenden (jetzt liegt dann Sekunden
#            nach dem Start), und der Termin pendelt zwischen armed und scheduled.
#   Fenster  PROFILE_WINDOW_HOURS gilt nicht: der Termin IST die Frist, die sonst das Fenster
#            setzt.
#   haltbar  der Start liegt in diesen Grenzen, und der Termin hoechstens
#            TERMIN_HORIZONT_STUNDEN voraus. Sonst termin_nicht_haltbar bzw. termin_zu_weit.
#            fruehester_termin = fruehester erlaubter Start + Bedarf, auf die Minute
#            AUFgerundet: so fuehrt er selbst wieder auf denselben Start.
#
# WER FRAGT:
#   Dienst   foxplugs_befehl lehnt einen nicht haltbaren Termin ab und nennt den fruehesten.
#   Schritt  armed plant einen Termin-Auftrag mit termin_schritt statt mit der Sonnensuche
#            (plan_note 'termin'). Ist er nicht mehr haltbar (Fehlstart, eingefrorener Takt,
#            lange Laden-Wartezeit): der frueheste erlaubte Start - die Waesche wartet nicht auf
#            einen Termin, der vorbei ist. Zwei Takte ergeben denselben Start, weil der Start
#            nur am Termin haengt und nicht an der Uhrzeit des Takts.
#   Zuenden  die Flotte haelt keinen Block mehr auf (Betreiberentscheidung 16.09.2026; bis dahin stand
#            'termin' dafuer in FLEET_CHECK_DEADLINE_NOTES); die Ruhezeitpruefung bleibt (siehe Grenzen).
#   Lage     termin_fertig_um, termin_haltbar, fruehester_termin, termin_vorschlaege
#            (termin_lage); befehle_erlaubt bietet termin nur an, wenn die Liste nicht leer ist.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - den Wiederanlauf nach der Stromunterbrechung. Der Termin setzt ihn voraus wie die
#     Automatik (WM1 bis zu seinem Test: nur_jetzt; die Spuelmaschine lief 2 von 6 Mal nicht
#     weiter).
#   - einen Anlauf, der laenger dauert als die Anlaufzeit in der Marge, und einen Lauf, der
#     laenger dauert als sein laengster gelernter: dann ist er spaeter fertig.
#   - die Laden-Wartezeit: wer den Programmstart erst nach der Viertelstunde drueckt, auf die
#     der Termin rechnete, bekommt den fruehesten Start danach (termin_haltbar false).
#   - Sonne und Speicher: ein Termin wartet auf keine Sonne und zieht notfalls Netz.
#   - eine Umwahl des Programms, nachdem der Block geplant ist: geplant wird nicht neu (wie 1a).
#   - einen Zuendzeitpunkt, der mehr als LADEN_TAKTRESERVE_MINUTEN nach dem Start liegt
#     (Neustart, Sperre): dann entscheidet der Zuendwaechter wie bei jedem Block, und der
#     naechste armed-Takt plant den fruehesten erlaubten Start.


def _viertelstunde_ab(moment: datetime) -> datetime:
    """Auf die Viertelstunde ABrunden (<= moment) - das Gegenstueck zu ceil_to_slot."""
    raster = SLOT_HOURS * 3600.0
    return datetime.fromtimestamp(math.floor(dt_util.as_utc(moment).timestamp() / raster) * raster, tz=timezone.utc)


def _minute_auf(moment: datetime) -> datetime:
    """Auf die volle Minute AUFrunden (>= moment)."""
    return datetime.fromtimestamp(math.ceil(dt_util.as_utc(moment).timestamp() / 60.0) * 60.0, tz=timezone.utc)


def termin_eingang(
    stored: dict[str, Any] | None, program_stored: dict[str, Any] | None, manual_duration_slots_override: Any, *, voreinstellungen: dict[str, Any] | None
) -> tuple[int, dict[str, Any]]:
    """Blockzahl und Planungszeile eines Auftrags - der Eingang von termin_plan fuer Dienst und Lage.

    Genau die zwei Groessen, die der Zuendwaechter im Schritt bekommt: needed_slots aus
    planwerte und planungszeile(stored, program_stored). Der Schritt reicht sie selbst herein
    (termin_schritt) - die Programmzeile erreicht _step_device nur ueber planwerte/planungszeile.
    """
    return planwerte(stored, program_stored, manual_duration_slots_override, voreinstellungen=voreinstellungen)["bloecke"], planungszeile(stored, program_stored)


def _termin_start_erlaubt(start: datetime, bloecke: int, zeile: dict[str, Any], profile: str, *, voreinstellungen: dict[str, Any] | None) -> bool:
    """Darf ein Termin-Block um `start` beginnen? Fruehgrenze, dann der Zuendwaechter mit Taktreserve."""
    start_local = dt_util.as_local(start)
    if _window_floor(profile, start_local, voreinstellungen=voreinstellungen) > start_local:
        return False
    return not _run_would_break_quiet(profile, zeile, start + timedelta(minutes=LADEN_TAKTRESERVE_MINUTEN), bloecke, voreinstellungen=voreinstellungen)


def _termin_grund(
    termin: datetime, bedarf: float, bloecke: int, zeile: dict[str, Any], profile: str, erster: datetime, grenze: datetime, *, voreinstellungen: dict[str, Any] | None
) -> str | None:
    """None, wenn der Termin haltbar ist, sonst seine Kennung. EINE Regel fuer den Termin und die Vorschlaege."""
    if termin > grenze:
        return "termin_zu_weit"
    start = _viertelstunde_ab(termin - timedelta(minutes=bedarf))
    if start < erster or not _termin_start_erlaubt(start, bloecke, zeile, profile, voreinstellungen=voreinstellungen):
        return "termin_nicht_haltbar"
    return None


def termin_plan(fertig_um: Any, bloecke: int, zeile: dict[str, Any], profile: str, now: datetime, *, voreinstellungen: dict[str, Any] | None) -> dict[str, Any]:
    """Die Rechnung "fertig um" - fuer Dienst, Schritt (termin_schritt) und Lage (termin_lage) dieselbe.

    fertig_um   der Termin (Zeitstempel oder ISO-Text), oder None: dann nur fruehester Termin
                und Vorschlaege
    bloecke, zeile
                Blockzahl (planwerte) und planungszeile - termin_eingang, im Schritt needed_slots
    Bedarf      bloecke x 15 + _overrun_margin_minutes(zeile, profile, bloecke), UNGERUNDET wie im
                Zuendwaechter; planwerte rundet dieselbe Zahl fuer die Anzeige (bedarf_min).
    Rueckgabe   bloecke, bedarf_min (ungerundet), fruehester_start, fruehester_termin,
                vorschlaege (haltbare Termine: der frueheste, dann jede volle Stunde bis zum
                Horizont), termin, termin_start (Termin minus Bedarf, abgerundet), haltbar,
                grund (None | termin_nicht_haltbar | termin_zu_weit) und start: der Block, den
                armed plant - termin_start, wenn haltbar, sonst der frueheste erlaubte Start
                (None, wenn es im Horizont keinen gibt).
    """
    bedarf = bloecke * 15.0 + _overrun_margin_minutes(zeile, profile, bloecke, voreinstellungen=voreinstellungen)
    erster = ceil_to_slot(now)
    grenze = dt_util.as_utc(now) + timedelta(hours=TERMIN_HORIZONT_STUNDEN)
    fruehester_start: datetime | None = None
    kandidat = erster
    while kandidat <= grenze:
        if _termin_start_erlaubt(kandidat, bloecke, zeile, profile, voreinstellungen=voreinstellungen):
            fruehester_start = kandidat
            break
        kandidat = kandidat + timedelta(minutes=15)
    fruehester_termin = _minute_auf(fruehester_start + timedelta(minutes=bedarf)) if fruehester_start else None
    kandidaten: list[datetime] = []
    if fruehester_termin is not None:
        kandidaten.append(fruehester_termin)
        stunde = fruehester_termin.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        while stunde <= grenze:
            kandidaten.append(stunde)
            stunde = stunde + timedelta(hours=1)
    plan: dict[str, Any] = {
        "bloecke": bloecke,
        "bedarf_min": bedarf,
        "fruehester_start": fruehester_start,
        "fruehester_termin": fruehester_termin,
        "vorschlaege": [k for k in kandidaten if _termin_grund(k, bedarf, bloecke, zeile, profile, erster, grenze, voreinstellungen=voreinstellungen) is None],
        "termin": None,
        "termin_start": None,
        "haltbar": None,
        "grund": None,
        "start": fruehester_start,
    }
    try:
        termin = _zeitpunkt(fertig_um)
    except (ValueError, OverflowError, OSError):
        # Eine REAL-Spalte kann alles enthalten, und diese Rechnung haengt seit 1b-2 im
        # SCHALTweg (armed), nicht nur in der Anzeige: ein unsinniger Zeitstempel darf den
        # Takt des Geraets nicht anhalten. Ohne Termin plant der armed-Zweig wie bisher.
        termin = None
    if termin is not None:
        grund = _termin_grund(termin, bedarf, bloecke, zeile, profile, erster, grenze, voreinstellungen=voreinstellungen)
        termin_start = _viertelstunde_ab(termin - timedelta(minutes=bedarf))
        plan.update(
            termin=termin,
            termin_start=termin_start,
            haltbar=grund is None,
            grund=grund,
            start=termin_start if grund is None else fruehester_start,
        )
    return plan


def _termin_erreichbar(
    zeile: dict[str, Any] | None, programmzeile: dict[str, Any] | None, geraet: dict[str, Any], now_ts: float
) -> bool:
    """Gibt es im Horizont ueberhaupt einen haltbaren Termin? (fuer befehle_erlaubt)"""
    bloecke, planzeile = termin_eingang(zeile, programmzeile, geraet.get("manual_duration_slots_override"), voreinstellungen=voreinstellungen_von(geraet))
    plan = termin_plan(
        None, bloecke, planzeile, str(geraet.get("profile") or ""), datetime.fromtimestamp(now_ts, tz=timezone.utc), voreinstellungen=voreinstellungen_von(geraet)
    )
    return bool(plan["vorschlaege"])


def termin_schritt(
    stored: dict[str, Any] | None, bloecke: int, zeile: dict[str, Any], profile: str, now: datetime, *, voreinstellungen: dict[str, Any] | None
) -> dict[str, Any] | None:
    """Der armed-Zweig fuer einen Termin-Auftrag: der Block aus termin_plan - oder None.

    bloecke und zeile sind needed_slots und planungszeile(stored, program_stored) des Schritts,
    dieselben Argumente wie beim Zuendwaechter. None, wenn die Zeile keinen Termin traegt
    (betriebsart, termin_fertig_um), das Profil nicht planbar ist oder im Horizont kein erlaubter
    Start liegt; dann plant der armed-Zweig wie bisher (Sonnensuche). plan_note 'termin' steht in
    FLEET_CHECK_DEADLINE_NOTES; beim Planen keine Flottenrechnung, wie bei den anderen Fristen
    (may_still_wait). Anhalten tut die Flotte seit 16.09.2026 ohnehin nichts mehr.
    """
    z = stored or {}
    if z.get("betriebsart") != "termin" or profile not in PLANBARE_PROFILE or _number(z.get("termin_fertig_um")) is None:
        return None
    plan = termin_plan(z.get("termin_fertig_um"), bloecke, zeile, profile, now, voreinstellungen=voreinstellungen)
    start = plan["start"]
    if start is None or plan["termin"] is None:
        return None
    return {
        "state": "scheduled",
        "scheduled_start_utc": start.isoformat(),
        "scheduled_end_utc": (start + timedelta(minutes=15 * plan["bloecke"])).isoformat(),
        # Store-Spalte UND Takt-Telemetrie, wie im Planer: der Zuendwaechter liest die Spalte.
        "plan_note": "termin",
        "plan_solar_kwh": None,
        "_plan_note": "termin",
        "_plan_detail": {
            "termin_fertig_um": plan["termin"].isoformat(),
            "termin_start": plan["termin_start"].isoformat(),
            "termin_haltbar": plan["haltbar"],
            "bedarf_min": round(plan["bedarf_min"], 1),
        },
    }


def termin_lage(
    zeile: dict[str, Any] | None,
    programm_zeile: dict[str, Any] | None,
    device: dict[str, Any],
    now: datetime,
    erlaubt: dict[str, str | None],
) -> dict[str, Any]:
    """Die vier Terminfelder der Lage - aus termin_plan, wie Dienst und Schritt.

    termin_fertig_um  der Termin des laufenden Auftrags (betriebsart termin), sonst None
    termin_haltbar    geplant/Lauf: traf der Plan den Termin (Start = Termin minus Bedarf)?
                      Laden-Wartezeit und armed: ist er von jetzt aus noch haltbar? Ohne Plan
                      im Lauf (von Hand vorgezogen) und ohne Termin: None
    fruehester_termin wann ein jetzt gegebener Termin fruehestens fertig sein kann - solange
                      termin angeboten wird oder der Termin-Auftrag noch nicht geplant ist
    termin_vorschlaege die haltbaren Termine fuer die Karte, NUR wenn termin angeboten wird
                      (befehle_erlaubt): nichts anzeigen, was gerade gesperrt ist
    """
    z = zeile or {}
    state = z.get("state")
    auftrag = (
        z.get("betriebsart") == "termin"
        and _number(z.get("termin_fertig_um")) is not None
        and (state == "running" or _abbrechbar(z))
    )
    angeboten = erlaubt.get("termin") is None
    if not (auftrag or angeboten):
        return {"termin_fertig_um": None, "termin_haltbar": None, "fruehester_termin": None, "termin_vorschlaege": []}
    bloecke, planzeile = termin_eingang(z, programm_zeile, device.get("manual_duration_slots_override"), voreinstellungen=voreinstellungen_von(device))
    plan = termin_plan(
        z.get("termin_fertig_um") if auftrag else None, bloecke, planzeile, str(device.get("profile") or ""), now, voreinstellungen=voreinstellungen_von(device)
    )
    # Ein unlesbarer Zeitstempel (termin_plan faengt ihn ab) ist wie kein Termin.
    auftrag = auftrag and plan["termin"] is not None
    geplant = state in ("scheduled", "running")
    haltbar = None
    if auftrag and geplant:
        start = _zeitpunkt(z.get("scheduled_start_utc"))
        haltbar = (start == plan["termin_start"]) if start is not None else None
    elif auftrag:
        haltbar = plan["haltbar"]
    frueh = plan["fruehester_termin"] if (angeboten or (auftrag and not geplant)) else None
    return {
        "termin_fertig_um": plan["termin"].isoformat() if auftrag else None,
        "termin_haltbar": haltbar,
        "fruehester_termin": frueh.isoformat() if frueh is not None else None,
        "termin_vorschlaege": [v.isoformat() for v in plan["vorschlaege"]] if angeboten else [],
    }


# ======================================================================
# STUFE 1b-2, BAUSTUFE 3 (12.09.2026): DIE SPERRE - GEBAUT, JE GERAET AUS
#
# Betreiber, 11.09.2026 (docs/foxplugs_bedienung_2026-09-11.md): die Maschine ist
# gesperrt, bis ein Programm gewaehlt ist. Dazu sein Nachtrag vom selben Tag:
# die Programmwahl hebt die Sperre auf, denn ohne Strom laesst sich das Geraet nicht bedienen und starten.
# Die Programmwahl hebt die
# Sperre also nicht nur auf, sie SCHALTET DIE DOSE EIN.
#
# JE GERAET AUS. sperre_aktiv ist eine Geraetespalte mit der Vorgabe NULL (aus), und
# scharf schaltet sie erst Stufe 2b - durch den Betreiber, je Geraet, mit dem
# Wartungsdienst foxcore.set_foxplugs_sperre, ohne neuen Code. Bis dahin ist dieser
# ganze Abschnitt unerreichbar: sperre_takt faellt in seiner ersten Zeile heraus, und
# befehle_erlaubt und die Lage fragen gesperrt_jetzt, das dasselbe tut. Deshalb schaltet
# 1b-2 ohne Scharfschaltung nichts anders als 6abd5ea (Differenzraster).
#
# DIE REGEL, in einem Satz: solange kein gueltiges Programm gewaehlt ist, hat die Dose
# keinen Strom - ausser es laeuft schon ein Programm. Mit gewaehltem Programm gibt die
# Sperre Strom, und zwar SPERRE_STROM_MINUTEN lang ab der Wahl; wer in dieser Zeit nicht
# startet, steht wieder ohne Strom da und waehlt neu.
#
#   gesperrt   sperre_aktiv, Profil mit Programmen, Zustand idle, kein gueltiges
#              Programm (gewaehltes_programm, also die 12-h-Frist aus 1a). Im Einlernen
#              (calibrating_*) greift die Sperre
#              nie; ist FOXplugs aus oder das Geraet nicht freigegeben, auch nicht - das
#              ist dasselbe Tor, das schon den Takt begrenzt.
#   Befehl     ein offener arm/run_now/start wird gesperrt VERBRAUCHT, ohne zu schalten
#              (wie ein verworfener Dienstbefehl). Eine schon angenommene
#              Laden-Wartezeit endet damit im Abbruchzweig von _step_device - der
#              schaltet nach 1b-1b nur ab, wenn die Maschine nicht angefangen hat.
#   Dose       gesperrt und an: aus. Mit Programm in der Stromfrist und aus: ein. Sonst
#              (Programm, aber Frist vorbei) aus. Die Sperre schaltet nur, wenn der
#              Schritt selbst nicht schaltet, und nie, solange ein Auftrag laeuft.
#   Lauf       "es laeuft schon" heisst: der Handlauf-Merker aus 1b-1 steht nach DIESEM
#              Takt (laden_lauf_hat_begonnen) - EINE Regel, dieselbe, mit der 1b-1 "Laden"
#              ablehnt und 1b-1b ein Aus ohne Plan verhindert: eine Lesung ab
#              _arm_cutoff_threshold_w (max(Grundlast+8, 10) W) bei eingeschalteter Dose,
#              zu Ende nach CYCLE_END_HOLD_MINUTES am Stueck im Band (Grundlast + 5 W).
#              BIS ZUR GEGENPRUEFUNG VOM 12.09.2026 stand eine ZWEITE, eigene Regel
#              daneben: zusaetzlich die Startschwelle _cycle_start_threshold_w (40 W) aus
#              dwell_peak_power_w oder der Lesung. Sie erklaerte eine ANGELAUFENE Maschine
#              fuer stillstehend - die Spuelmaschine zieht im Anlauf 2,4 bis 3,4 min bis
#              37 W - und die Sperre nahm ihr den Strom, sobald die Stromfrist der Wahl um
#              war. Zwei Massstaebe fuer dieselbe Frage sind der Fehler, nicht die Zahl.
#              Der Merker endet von selbst, die Sperre greift danach wieder (Zeile oben,
#              nachgemessen unten). Was die weggefallene Haelfte gedeckt hat und was sie
#              nicht gedeckt hat, steht im NACHTRAG AM DATEIENDE.
#   keine Lesung  power None, oder der Schalter meldet weder on noch off: nichts. Weder
#              abschalten noch einschalten - "unavailable" ist kein Zustand, und die
#              Frage "laeuft schon etwas" ist ohne Leistung nicht zu beantworten.
#
# WAS DIESE BAUSTUFE NICHT AENDERT (Geltungsbereich):
#   - Alles ohne sperre_aktiv. Die Spalte ist die einzige Tuer zu diesem Abschnitt.
#   - Die Regel vom 14.08. ("Hand-Ein: kein Abschalten, kein Lerneintrag") gilt fuer ein
#     SCHARF geschaltetes Geraet nicht mehr, und das ist die Folge der neuen
#     Betreiberregel: eine Dose, die ohne Programmwahl an ist, geht aus, auch wenn jemand
#     sie gerade von Hand eingeschaltet hat. Ausgenommen ist, was der Handlauf-Merker
#     als Lauf fuehrt - das bleibt ein Handlauf wie in 1b-1 (idle, kein Abschalten,
#     kein Lerneintrag, die Lage zeigt "handlauf").
#   - NICHT abgeschaltet wird seit dem 12.09.2026 damit auch ein Geraet, das schon durch
#     das EINSCHALTEN ueber _arm_cutoff_threshold_w zieht, ohne dass ein Programm laeuft:
#     der Drehschalter des Trockners zieht 15,4 bis 17,0 W. Das ist der Preis fuer "ein
#     laufendes Programm wird nie abgeschnitten"; ausgeschrieben im Nachtrag am Dateiende.
#   - Die Sperre uebernimmt einen Handlauf NICHT als Lauf (kein running, keine
#     Gutschrift). Der Bauplan sah das vor; ohne Programm waere es ein Lerneintrag ohne
#     Programm, und genau die sollen mit der Sperre aufhoeren. Offene Betreiberfrage.
#   - Die Stufe der Lage bleibt, wie sie war: ein gesperrtes Geraet steht "bereit". Neu
#     sind die Felder sperre_aktiv und gesperrt, und die leere Befehlsliste.
#   - Ein Geraet, dessen Leistungsmessung ausfaellt (power None), wird von der Sperre
#     weder abgeschaltet noch eingeschaltet. Die Sperre haelt dann gar nicht.
#   - Die Karte (Stufe 2) ist am 12.09.2026 ausgeliefert: sie bietet nur noch an, was
#     lage.befehle erlaubt. Der Taster (Stufe 3) fehlt weiter. Scharf wird sie in 2b.

# Die Profile, fuer die die Sperre ueberhaupt gilt: genau die mit Programmen (seit Stufe 3b alle drei Klassen).
SPERRE_PROFILE = PROGRAMMGERAETE
# Wie lange die Programmwahl der Dose Strom gibt. Dieselbe Zahl und derselbe Gedanke wie
# bei "Laden": eingeschaltet, damit der Bediener starten kann - faengt nichts an, wieder aus.
SPERRE_STROM_MINUTEN = ARM_REQUEST_TIMEOUT_MINUTES
# Der Wartungsdienst, mit dem der Betreiber die Sperre je Geraet scharf schaltet (Stufe 2b).
SERVICE_SET_FOXPLUGS_SPERRE = "set_foxplugs_sperre"
SERVICE_FOXDEV_VOREINSTELLUNGEN = "foxdev_voreinstellungen"  # Stufe 3e: Voreinstellungen je Geraet lesen und setzen


def sperre_greift(sperre_aktiv: bool, profile: str, state: str, aktiv: bool = True) -> bool:
    """Wirkt die Sperre bei diesem Geraet in diesem Zustand ueberhaupt?

    Ohne Scharfschaltung nie. Sonst nur im Zustand idle, nur bei einem Geraet mit
    Programmen und nur, solange FOXplugs an und das Geraet freigegeben ist. Im Einlernen
    faellt sie damit heraus (calibrating_standby, calibrating_learning), ebenso jeder
    laufende Auftrag (armed, scheduled, running).
    """
    return bool(sperre_aktiv) and bool(aktiv) and profile in SPERRE_PROFILE and state == "idle"


def gesperrt_jetzt(
    sperre_aktiv: bool, zeile: dict[str, Any] | None, profile: str, now_ts: float, aktiv: bool = True
) -> bool:
    """Haelt die Sperre dieses Geraet gerade stromlos? EINE Frage fuer Schritt, Befehle und Lage."""
    z = zeile or {}
    return sperre_greift(sperre_aktiv, profile, str(z.get("state") or ""), aktiv) and gewaehltes_programm(z, now_ts) is None


def sperre_lauf_laeuft(
    stored: dict[str, Any] | None,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    now_ts: float, programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> bool:
    """Laeuft ein Programm, das die Sperre nicht abschalten darf? EINE Regel: der Merker.

    Genau der Massstab von 1b-1 und 1b-1b (laden_lauf_hat_begonnen, Schwelle
    _arm_cutoff_threshold_w), seit der Gegenpruefung vom 12.09.2026 ohne die zweite,
    eigene 40-W-Regel. GELTUNGSBEREICH: der Merker endet CYCLE_END_HOLD_MINUTES nach
    dem letzten Wert im Band (mit gueltiger Wahl fruehestens ab Merker + Programmdauer, 15.09.2026, Dateiende). Die SPERRE haengt daran ab 2b eine eigene Haltbarkeit
    (SPERRE_RUHE_MINUTEN) - aber nur bei gueltiger Wahl. Nachtrag am Dateiende.
    """
    # Hier stand bis zum 12.09.2026 eine zweite Bedingung (dwell_peak_power_w bzw. die
    # Lesung >= _cycle_start_threshold_w); sie schnitt den Anlauf der Spuelmaschine ab.
    return laden_lauf_hat_begonnen(stored, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=programmzeile, profile=profile)


def sperre_strom_frist(zeile: dict[str, Any] | None, now_ts: float) -> bool:
    """Gibt die Programmwahl der Dose gerade noch Strom? SPERRE_STROM_MINUTEN ab der Wahl.

    Gerechnet ab selected_program_at, nicht ab dem Einschalten: so ist die Frist eine
    Eigenschaft der WAHL. Sie flattert deshalb nicht - nach ihrem Ablauf bleibt die Dose
    aus, statt im naechsten Takt wieder eingeschaltet zu werden. Wer wieder Strom will,
    waehlt das Programm neu; das ist derselbe Knopf mit derselben Wirkung.

    Damit beantwortet sich auch die Frage nach der VERFALLENEN Wahl (1a, 12 h): die
    Stromfrist ist lange vorher um, die Dose also laengst aus. Verfaellt die Wahl
    waehrend eines Handlaufs, schaltet die Sperre ab, sobald der Merker endet - also
    CYCLE_END_HOLD_MINUTES nach dem Laufende.
    """
    gewaehlt_at = _number((zeile or {}).get("selected_program_at"))
    return gewaehlt_at is not None and (now_ts - gewaehlt_at) / 60.0 < SPERRE_STROM_MINUTEN


def sperre_takt(
    sperre_aktiv: bool,
    stored: dict[str, Any] | None,
    profile: str,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    now_ts: float, programmzeile: dict[str, Any] | None = None, *, voreinstellungen: dict[str, Any] | None,
) -> dict[str, Any]:
    """Was die Sperre an diesem Takt SCHALTET - rein, ohne _step_device anzufassen.

    Wofuer sie zustaendig ist, beantwortet sperre_lage (Dateiende) - EINE Vorstufe fuer
    Schalten UND Merken. Die drei Merkspalten schreibt sperre_nach_takt, nicht dies hier.
      verbraucht  ein offener arm/run_now/start wird vor _step_device geloescht. Nur
                  gesperrt; ohne gueltiges Programm wird nicht eingeschaltet, und der
                  Druck soll nicht liegen bleiben.
      dispatch    "turn_on", "turn_off" oder None - was die Sperre an der Dose tut,
                  wenn der Schritt selbst nicht schaltet.
    """
    z = stored or {}
    nichts: dict[str, Any] = {"verbraucht": False, "dispatch": None}
    lage = sperre_lage(sperre_aktiv, z, profile, now_ts)  # Dateiende: greift sie, und wofuer
    if lage is None:
        # Nicht scharf, nicht idle, kein Programmgeraet - oder entsperrt mit laufendem
        # Auftrag ("Laden"-Wartezeit, "Jetzt"): der besitzt die Dose samt seinen Fristen.
        return nichts
    gesperrt = lage == "gesperrt"
    verbraucht = gesperrt and z.get("manual_override") in ("arm", "run_now", "start")
    if power_w is None or not (switch_is_on or switch_confirmed_off):
        return {"verbraucht": verbraucht, "dispatch": None}
    # Die eigene Gnadenfrist (SPERRE_RUHE_MINUTEN) gilt NUR bei gueltiger Wahl: ohne Wahl
    # waere sie ein Handstart-Fenster nach jedem Lauf, also die Umgehung der Sperre selbst.
    # 1b-1 und 1b-1b behalten CYCLE_END_HOLD_MINUTES (Nachtrag am Dateiende).
    if sperre_lauf_laeuft(z, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=programmzeile, profile=profile) or (
            not gesperrt and sperre_ruhe_frist(z, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=programmzeile, profile=profile)):
        return {"verbraucht": verbraucht, "dispatch": None}
    if not gesperrt and sperre_strom_frist(z, now_ts):
        return {"verbraucht": verbraucht, "dispatch": "turn_on" if switch_confirmed_off and sperre_fenster_steht(z, switch_is_on, switch_confirmed_off) not in ("aus", "verbraucht") else None}
    return {"verbraucht": verbraucht, "dispatch": "turn_off" if switch_is_on and not hauptschalter_uebernahme_haelt(z, profile, now_ts, voreinstellungen=voreinstellungen) else None}  # 01.10.2026: nach dem Wiedereinschalten erst ab, wenn sicher nichts laeuft (Dateiende)


# ======================================================================
# NACHTRAG 12.09.2026: EINE REGEL FUER "ES LAEUFT SCHON" (Gegenpruefung, Befund 1)
#
# BEFUND (Linse "verhalten"): mit scharfer Sperre wurde eine ANGELAUFENE Maschine
# stromlos, obwohl ein Programm gueltig gewaehlt war und der Handlauf-Merker aus 1b-1
# lief. Zwei Massstaebe fuer dieselbe Frage, und sie liefen auseinander:
#   - die Sperre nahm einen Lauf erst ab _cycle_start_threshold_w (40 W) an,
#   - die Stromfrist SPERRE_STROM_MINUTEN (10 min) laeuft ab selected_program_at.
# Startet der Bediener spaeter als die Frist und zieht die Maschine in der Zeit
# zwischen Merkerband (Grundlast + STANDBY_FLAT_BAND_W) und 40 W, fiel sie in beide
# Luecken zugleich: fuer die Sperre "laeuft nicht", fuer die Wahl "Frist um" - Dose aus.
# Gemessen an der Spuelmaschine: Anlauf 2,4 bis 3,4 min mit bis 37 W. Das verletzt die
# Regel: ein laufendes Programm wird nie abgeschnitten.
#
# REPARATUR: sperre_lauf_laeuft fragt nur noch laden_lauf_hat_begonnen - denselben
# Merker, mit dem 1b-1 "Laden" ablehnt und 1b-1b ein Aus ohne Plan verhindert. Eine
# Regel, ein Ort, ein Schwellenwert (_arm_cutoff_threshold_w). Das ist auch, was der
# Bauplan verlangt hat: docs/bauplan_foxplugs_bedienung_2026-09-11.md, Annahmentabelle,
# Zeile "Die Sperre schneidet keinen laufenden Waschgang ab" - "Keine Leistungsschwelle
# trennt das von Bereitschaft, nur Gedaechtnis". Die 40-W-Haelfte war genau die
# Leistungsschwelle, die dort ausgeschlossen ist.
#
# WAS DIE WEGGEFALLENE HAELFTE GEDECKT HAT - und was davon der Merker traegt:
#   getragen   "ein Lauf endet nie": das war der Vorwurf an dwell_peak_power_w, nicht
#              an der Schwelle. Der Merker endet CYCLE_END_HOLD_MINUTES nach dem letzten
#              Wert im Band, und die Sperre schaltet danach ab. Nachgemessen in der Suite
#              ("derselbe Lauf 6 min nach seinem Ende"): dwell_peak 2200 W, jetzt 1 W,
#              Merker abgelaufen - turn_off. Die 54,7 h Dauerstrom bei WM2 bleiben also
#              gedeckt; sie hingen am fehlenden Ende, nicht an der 40-W-Schwelle.
#   VERLOREN   ein Geraet, das schon durch das EINSCHALTEN ueber
#              _arm_cutoff_threshold_w zieht, ohne dass ein Programm laeuft: der
#              Drehschalter des Trockners zieht 15,4 bis 17,0 W. Solange er das tut,
#              fuehrt der Merker ihn als Lauf, und die Sperre schaltet die Dose NICHT
#              ab. Der Trockner steht damit da wie vor der Sperre, bis der Bediener
#              zurueckdreht (dann faellt er ins Band, und 5 min spaeter geht die Dose
#              aus) oder ein Programm waehlt. An der Leistung ist dieser Fall von einem
#              gestarteten Programm nicht zu unterscheiden - dieselbe Ununterscheidbarkeit,
#              die 1b-1 unter "erst Laden, dann Start" fuehrt. Der Betreiber bekommt
#              die Sperre also stumpf gegen den DREHSCHALTER und scharf gegen die
#              unbestellte, stille Dose (Bereitschaft p99 <= 3,0 W: unter dem Band).
#              Offene Betreiberfrage, wenn ihm das zu stumpf ist; ein Riegel dafuer
#              waere wieder eine zweite Regel und gehoert nicht hierher.
#
# WAS AUCH NACH DER REPARATUR NICHT GEDECKT IST (Geltungsbereich, ehrlich):
#   - eine stromarme Phase LAENGER als CYCLE_END_HOLD_MINUTES mitten im Lauf beendet den
#     Merker, und dann schaltet die Sperre ab. Gemessen: laengste Ruhe mitten im Programm
#     3,90 min (TR2), 3,41 (SP), 1,81 (WM2), 0,50 (WM1) aus 35 Laeufen in 17 Tagen - kein
#     Lauf waere getroffen worden. NICHT gedeckt ist der Wiederanlauf NACH einem Schnitt
#     (Spuelmaschine 8,5 min bei 3 W) und ein WM1-Lauf vom 05.06. aus den washdata-Spuren
#     (Ruhen 7,3 / 5,8 / 37,8 min). Dieselbe Grenze wie in 1b-1; sie ist die Grenze des
#     Merkers, und der ist jetzt die einzige Regel. OFFEN gegen den Bauplan: die 8,5 min
#     stehen DORT als Beispiel dafuer, was die Sperre nicht abschneiden darf - mit
#     CYCLE_END_HOLD_MINUTES = 5 min tut sie es trotzdem. Der Merker braeuchte dafuer ein
#     laengeres Ende oder eine zweite Quelle; beides ist Betreibersache und nicht 1b-2.
#   - ein Lauf, den der Merker nie gesehen hat (begonnen, waehrend das Geraet gesperrt
#     oder FOXplugs aus war): unveraendert nicht gedeckt.
#   - ein Programmstart, der beim Takt noch unter _arm_cutoff_threshold_w liegt.
#   - alles ohne sperre_aktiv: der ganze Abschnitt ist ohne Scharfschaltung unerreichbar,
#     die Reparatur aendert dort Zeichen fuer Zeichen nichts (Rasterzeilen der Suite).


# ----------------------------------------------------------------------
# Stufe 2, Lieferung 2 (12.09.2026): die zwei Texttafeln, die der Lage fehlten.
#
# WOZU. Der Betreiber hat am 11.09. festgelegt: FOXplugs rechnet Dauer,
# geplanten Start, Ende und Restzeit, beide Dashboards zeichnen nur. Gemessen
# am 12.09. hielt die Karte das an den TEXTEN nicht ein - sie fuehrte VIER
# eigene Tafeln (stateLabels 6 Schluessel, planNotes 12, _zpopGerZustand 8,
# _zpopGerPlanGrund 4), und eine davon trug die Kennung "price_block", die
# dieses Modul gar nicht mehr erzeugt. Das ist dieselbe Drift, gegen die
# GRUND_TEXTE schon einmal gebaut wurde, nur eine Ebene hoeher.
#
# DER PRUEFSTEIN, wo die Grenze liegt (aus der Gegenpruefung des Entwurfs):
# Ein Text, der eine ENTSCHEIDUNG, eine REGEL oder eine KENNUNG benennt -
# Zustandssatz, Ablehnungsgrund, Knopfaufschrift - gehoert hierher. Schmuck
# (Bilder, Farben, Kurzformen fuers Layout) bleibt in der Karte.
#
# WAS HIER NICHT DAZUKOMMT, und warum nicht:
#   - name, is_on und die Programmliste stehen schon als GESCHWISTERFELDER
#     neben der Lage in derselben Geraetezeile (name, is_on, programme[]) und
#     werden von diesem Modul gerechnet. Sie zu verdoppeln macht das Attribut
#     groesser, ohne eine einzige Entscheidung aus der Karte zu holen.
#   - sperre_strom_bis (wie lange die Programmwahl der Dose noch Strom gibt)
#     gehoert zu Baustufe 2b und wird gebaut, wenn die vier offenen Fragen der
#     Sperre beantwortet sind. Ein ungeprueftes Feld fuer eine Stufe, die nicht
#     entschieden ist, ist kein Vorsprung.
STUFEN_TEXTE: dict[str, str] = {
    "aus": "aus",
    "einlernen": "lernt noch",
    "bereit": "bereit",
    "handlauf": "läuft von Hand",
    "wartet_auf_start": "wartet auf den Programmstart",
    "wartet": "Start erkannt - sucht das Fenster",
    "geplant": "geplant",
    "startet": "Dose an - Programm hat noch nicht angefangen",
    "laeuft": "läuft",
    "fertig": "fertig",
    "startfehler": "Start nicht erkannt",
    # "unknown" schrieb dieses Modul bis Stufe 3b selbst (bei einem Dauerlaeufer ohne lesbare Dose). Der Text bleibt fuer
    # eine alte Zeile in der Ablage (Gegenpruefung 12.09.2026).
    "unknown": "Dose nicht erreichbar",
}
# Die Aufschriften der fuenf Befehle, in der Reihenfolge des Betreibers
# ("Automatik > Termin > Jetzt", die Programmwahl davor). Sie stehen hier und
# nicht in der Karte, weil eine Knopfaufschrift eine Kennung benennt.
BEFEHL_TEXTE: dict[str, str] = {
    "programm_waehlen": "Programm wählen",
    "automatik": "Automatik",
    "termin": "Termin",
    "jetzt": "Jetzt",
    "abbrechen": "Abbrechen",
}


def stufen_text(stufe: str) -> str:
    """Der Satz zu einer Stufe. Eine unbekannte Stufe wird BENANNT, nicht verschluckt.

    Dieselbe Haltung wie bei der Stufe selbst (geraetelage laesst einen
    unbekannten Zustand als eigene Stufe durch): ein neuer Wert soll auf der
    Karte auffallen, statt als leerer Text zu verschwinden.
    """
    text = STUFEN_TEXTE.get(str(stufe or ""))
    return text if text is not None else f"Zustand {stufe}"


def befehls_liste(erlaubt: dict[str, str | None]) -> list[dict[str, Any]]:
    """Alle FUENF Befehle in fester Reihenfolge - erlaubte und abgelehnte.

    WARUM ALLE FUENF und nicht nur die erlaubten: Der Betreiber hat am 11.09.
    den Doppeldruck ausgeschlossen (wird ein Druck nicht erkannt und
    man drueckt nochmal, lieber getrennte Knoepfe). Verschwindet ein abgelehnter
    Befehl aus der Reihe, ruecken die anderen nach, und der zweite Druck landet
    auf einem ANDEREN Knopf - dieselbe Fehlbedienung, nur anders herum. Mit
    dieser Liste zeichnet die Karte fuenf feste Plaetze, ohne selbst zu
    sortieren, zu beschriften oder zu entscheiden.

    Die knappe Form (befehle, befehle_gruende) bleibt daneben stehen: sie ist
    der Vertrag, gegen den die Tests und der Dienst pruefen, und sie ist die
    Form, in der 1b-2 ausgeliefert wurde.
    """
    liste: list[dict[str, Any]] = []
    for befehl in BEFEHLE:
        grund = erlaubt.get(befehl)
        liste.append({
            "befehl": befehl,
            "text": BEFEHL_TEXTE.get(befehl, befehl),
            "erlaubt": grund is None,
            "grund": grund,
            "grund_text": None if grund is None else BEFEHL_GRUND_TEXTE.get(grund, grund),
        })
    return liste


# ----------------------------------------------------------------------
# Betreiberentscheidung 12.09.2026: aus dem toten Knopf wird die Wartefrist.
# Gemessen war er wirklich tot - _plan_window benutzt search_window_hours nur
# im Zweig "hours is None", und PROFILE_WINDOW_HOURS fuehrt sowohl washer als
# auch dishwasher; der Trockner laeuft sofort, Pumpe und Ladegeraet haben
# eigene Zweige. Der Knopf erreichte also keines der vier Geraete.
#
# Die KLEMME steht hier und nicht an der Entitaet (number.py fuehrt 6..48):
# der Dienstweg, ueber den number.py und switch.py die Einstellung setzen,
# nimmt search_window_hours mit vol.Coerce(float) OHNE Bereich an und umgeht
# die Grenzen der Entitaet vollstaendig. (Den Namen dieses Dienstes schreibe
# ich hier NICHT aus: eine Zusicherung zaehlt seine Fundstellen im Paket, und
# eine Erwaehnung im Kommentar faerbt sie rot. Gemessen am 12.09.2026.) Ohne
# Klemme liesse sich die Frist per Dienstaufruf auf 0 oder 500 stellen - eine
# Frist 0 schickte jede Maschine im ersten Takt los.
# ----------------------------------------------------------------------
def _wartefrist_stunden(search_window_hours: Any) -> float:
    """Die Wartefrist in Stunden, geklemmt auf 6..48.

    Kein lesbarer Wert -> SOLAR_HOLD_MAX_HOURS (der alte Deckel, 18 h). Das ist
    die vorsichtige Richtung: eine fehlende Einstellung darf das Verhalten
    nicht aendern, sie faellt auf das zurueck, was vorher galt.

    Eine unsinnige Zahl -> die naechstliegende Grenze der Entitaet, nicht der
    Rueckfall. Wer 500 schreibt, will lange warten und bekommt 48; wer 0
    schreibt, will gar nicht warten und bekommt 6. Beides ist naeher an der
    Absicht als 18.
    """
    wert = _number(search_window_hours)
    if wert is None:
        return SOLAR_HOLD_MAX_HOURS
    return max(6.0, min(48.0, float(wert)))


# ----------------------------------------------------------------------
# Betreiberentscheidung 12.09.2026, Entscheidung 2:
#   ist in der Frist kein Fenster frei, gilt der beste Punkt; nicht spuelen, weil keine Sonne da ist,
#   ergibt wenig Sinn, sauberes Geschirr geht vor dem Strom im Speicher.
#
# Gefragt wird EINMAL - mit der BESTEHENDEN Blocksuche, nur ueber die ganze
# Frist statt ueber das Geraetefenster. Ihr Rueckgabewert beantwortet beide
# Fragen auf einen Schlag: liegt Sonne in der Frist (Block ueber der
# Tagschwelle -> weiter halten wie heute), und wenn nein, welcher Punkt ist
# der beste (derselbe Block -> fahren). Zwei getrennte Suchlaeufe waeren zwei
# Gleichstandsregeln, die auseinanderlaufen koennen.
#
# DREI Lagen, DREI Antworten - "keine Daten" ist NIE "kein Fenster":
#   Profil MIT Sperrzeit  -> halten wie heute. Fuer die Waschmaschine ist die
#                            Sperrzeit die Frist, nicht dieser Knopf. Ohne die
#                            Ausnahme bekaeme sie Bloecke um 02:00, die
#                            _run_would_break_quiet beim Zuenden wieder
#                            verwirft - ein stiller Dauerhalt im Takt, mit
#                            einem Schreibvorgang je Takt.
#   kein armed_at         -> halten wie heute. Der Backfill kann fehlen, und
#                            "None + timedelta" waere ein TypeError mitten im
#                            armed-Zweig: dieselbe Klasse Fehler wie die
#                            getoetete select-Plattform vom 12.09.
#   Blocksuche gibt None  -> halten wie heute. Reicht die Prognose nicht ueber
#                            die Frist, ist das FEHLENDES WISSEN. Ein
#                            Prognoseausfall darf keine Maschine zuenden.
#
# Was diese Funktion NICHT entscheidet: ob ueberhaupt gewartet werden darf
# (das ist hold_expired, Lieferung 1) und ob die Flotte den Block traegt (das
# rechnet der Aufrufer danach, seit 16.09.2026 nur zur Anzeige; "frist_bester_punkt"
# stand mit Absicht NICHT in FLEET_CHECK_DEADLINE_NOTES - die Frist laeuft ja noch).
# ----------------------------------------------------------------------
def frist_schritt(
    profile: str,
    stored: dict[str, Any] | None,
    search_from: datetime,
    needed_slots: int,
    frist_h: float,
    solar_kwh_by_hour_utc: dict[datetime, float] | None,
    solar_forecast_days: frozenset[str] | set[str] | None,
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None,
    nacht_notiz: str, *, voreinstellungen: dict[str, Any] | None,
) -> dict[str, Any]:
    """Halten oder den besten Punkt der Frist fahren.

    Rueckgabe IMMER mit allen vier Schluesseln, und IMMER entweder halten=True
    oder ein Block - der Aufrufer darf nie in den Notausgang fallen, weil hier
    etwas fehlt.

    Alles in "detail" ist JSON-faehig (ISO-Text, float, bool, None): es wandert
    ueber plan_detail in die Geraetezeile und wird geschrieben.
    """

    def _halt(grund: str, **rest: Any) -> dict[str, Any]:
        return {"halten": True, "block": None, "kwh": None, "notiz": nacht_notiz,
                "detail": {"grund": grund, **rest}}

    if ruhezeit(profile, voreinstellungen) is not None:
        return _halt("sperrzeit_profil")
    _armed = _number((stored or {}).get("armed_at"))
    if _armed is None:
        return _halt("kein_armed_at")
    # Eine DAUER ab der Freigabe, keine Wanduhrrechnung: an einem
    # Umstellungstag ist die Frist genauso lang wie sonst.
    frist_ende = dt_util.utc_from_timestamp(_armed) + timedelta(hours=float(frist_h))
    if frist_ende <= search_from:
        # Kann nur eintreten, wenn hold_expired ohnehin greift - dann sind wir
        # gar nicht hier. Trotzdem: nichts erfinden.
        return _halt("frist_schon_abgelaufen", frist_bis=frist_ende.isoformat())
    block = _select_best_solar_block(
        search_from,
        needed_slots,
        search_window_end=frist_ende,
        solar_kwh_by_hour_utc=solar_kwh_by_hour_utc or {},
        forecast_days_local=solar_forecast_days,
        house_profile_kw=house_profile_kw,
        fallback_house_kw=fallback_house_kw,
    )
    if block is None:
        return _halt("frist_nicht_beurteilbar", frist_bis=frist_ende.isoformat())
    if block[2] >= _daylight_min_kwh(needed_slots):
        return _halt(
            "sonnenfenster_in_der_frist",
            frist_bis=frist_ende.isoformat(),
            frist_sonne_kwh=round(block[2], 3),
            sonnenfenster_ab=block[0].isoformat(),
        )
    return {
        "halten": False,
        "block": block,
        "kwh": block[2],
        "notiz": "frist_bester_punkt",
        "detail": {
            "grund": "kein_fenster_in_der_frist",
            "frist_bis": frist_ende.isoformat(),
            "frist_stunden": round(float(frist_h), 1),
            "frist_sonne_kwh": round(block[2], 3),
            # Platzhalter fuer das zweite Mass (Speicherrang). Der Betreiber
            # hat es am 12.09. zurueckgestellt: im Dunkelfall faellt der
            # Speicherstand ohnehin streng, der hoechste Stand ist dann der
            # frueheste Punkt - dieselbe Antwort, die die Zeitregel gibt.
            "frist_speicher_kwh": None,
        },
    }


# Die neue Kennung aus frist_schritt. Bewusst per update() statt als Zeile im
# Literal bei :3883: eine eingefuegte Zeile dort verschoebe die sechs
# Doku-Verweise auf :3816, :3832, :4261, :4289, :5188 und :5273. Einen
# Vollstaendigkeitsvertrag ueber GRUND_TEXTE gibt es nicht (anders als bei
# BEFEHL_GRUND_TEXTE), und geraetelage liest den Text erst zur Laufzeit - ein
# Nachtrag hier wirkt also vollstaendig.
#
# NUR EINE neue Kennung: der Halte-Ausgang behaelt mit Absicht die heutige
# Notiz (night_no_overflow / night_no_refill). Damit taucht "frist_bester_punkt"
# nie im Zustand "armed" auf, und die planNotes-Tafel der Karte braucht keine
# Zeile.
GRUND_TEXTE.update({
    "frist_bester_punkt": "Kein Sonnenfenster in der Frist - bester Punkt",
})


# ======================================================================
# STUFE 2b (12.09.2026): DIE SPERRE WIRD SCHARF - was der Betreiber entschieden hat
#
# A "Von Hand aus heisst aus": Hat die Dose waehrend einer Programmwahl einmal EIN
#   gemeldet und der Bediener schaltet sie aus, bleibt sie aus. Wer wieder Strom
#   will, waehlt das Programm erneut - derselbe Knopf, dieselbe Wirkung. Traeger ist
#   ein MONOTONES Fenster (None -> gesehen -> aus -> verbraucht), verankert an
#   selected_program_at.
# B Eigene Gnadenfrist SPERRE_RUHE_MINUTEN = 20 statt der 5 Minuten, mit denen der
#   Handlauf-Merker endet - aber NUR fuer die Sperre und NUR bei gueltiger Wahl.
#   1b-1 und 1b-1b (die beiden Laden-Leser) behalten CYCLE_END_HOLD_MINUTES.
# C Scharf werden Spuelmaschine, Waschmaschine 2 und Waschmaschine 1. NICHT der
#   Trockner: er kennt keine Programmwahl und bekaeme ohne sie gar keinen Strom.
# D Unveraendert: 10 Minuten Strom ab der Programmwahl (SPERRE_STROM_MINUTEN).
#
# WARUM 20 MINUTEN - und was die Zahl NICHT deckt. Gemessen am 12.09.2026 ueber
# 17 Tage und 35 Laeufe (Recorder plus /backup/home-assistant_v2.db.vor-
# rueckimport-20260904), Band = Grundlast + STANDBY_FLAT_BAND_W:
#   Spuelmaschine 0,0 min | Waschmaschine 2 1,8 min | Waschmaschine 1 0,5 min |
#   Trockner 3,8 min   (die 45,9 min an WM1 am 12.09. waren der Wiederanlauftest des
#   Betreibers - Dose aus, keine Programmphase)
# Dazu die einzige erhaltene Huellkurve eines Langprogramms (ha_washdata, WM2
# "Baumwolle 90 Grad", 149,2 min, 259 Proben im Abstand 34,7 s): 1,2 min.
# NICHT GEDECKT: der WM1-Lauf vom 05.06.2026 mit 7,3 / 5,8 / 37,8 min Ruhe (Quelle
# ha_washdata, heute nicht mehr nachrechenbar) und die beiden nie gelaufenen
# Eco-Programme (WM1 "Eco Baumwolle 60/40" 175-220 min, Spuelmaschine "eco 50"
# 210 min, beide 0 gelernte Zyklen). Die Messmethode sieht ausserdem Ruhen ueber
# 25 min gar nicht: dort zerfaellt ein Lauf in zwei. Wer eine laengere Phase
# beobachtet, hebt die Zahl - sie ist eine Betreiberentscheidung, keine Messung.
# ======================================================================
SPERRE_RUHE_MINUTEN = 20.0


def sperre_lage(sperre_aktiv: bool, zeile: dict[str, Any] | None, profile: str, now_ts: float) -> str | None:
    """Wofuer die Sperre in diesem Takt zustaendig ist: "gesperrt", "wahl" - oder None.

    None heisst: sie greift gar nicht (nicht scharf, nicht idle, kein Programmgeraet),
    ODER sie haelt sich heraus, weil ein Auftrag die Dose besitzt (Laden-Wartezeit,
    "Jetzt"). EINE Frage fuer den Schaltweg (sperre_takt) und den Schreibweg
    (sperre_nach_takt) - sonst laufen Schalten und Merken auseinander.
    """
    z = zeile or {}
    if not sperre_greift(sperre_aktiv, profile, str(z.get("state") or ""), hauptschalter_zeile_ein(z)):  # 01.10.2026: im Handbetrieb greift die Sperre nicht (Dateiende)
        return None
    if gesperrt_jetzt(sperre_aktiv, z, profile, now_ts):
        return "gesperrt"
    if _number(z.get("arm_requested_at")) is not None or z.get("manual_override") in ("arm", "run_now", "start"):
        return None
    return "wahl"


def sperre_fenster_gespeichert(zeile: dict[str, Any] | None) -> str | None:
    """Die abgelegte Phase des Stromfensters - aber nur, wenn sie zur AKTUELLEN Wahl gehoert.

    Eine neue Programmwahl entwertet die alte Phase damit ohne Loeschzeile: sperre_wahl_at
    ist dann aelter als selected_program_at.
    """
    z = zeile or {}
    wahl_at = _number(z.get("selected_program_at"))
    anker = _number(z.get("sperre_wahl_at"))
    if wahl_at is None or anker is None or anker < wahl_at:
        return None
    phase = z.get("sperre_fenster")
    return phase if phase in ("gesehen", "aus", "verbraucht") else None


def sperre_fenster_steht(
    zeile: dict[str, Any] | None, switch_is_on: bool, switch_confirmed_off: bool
) -> str | None:
    """Die Phase NACH diesem Takt. Monoton, und nur aus LESUNGEN - nie aus einem Befehl.

    None -> "gesehen" braucht switch_is_on: erst wenn der Schalter selbst EIN gemeldet hat,
    gilt die Dose als eingeschaltet. Aus None fuehrt kein Weg nach "verbraucht" - deshalb
    kann der Takt unmittelbar nach dem turn_on (Befehl noch nicht quittiert, Lesung immer
    noch "aus") das Fenster nicht verbrauchen. Das ist die Falle, an der ein Entwurf
    stirbt, der den Stempel an den abgesetzten Befehl haengt.

    "gesehen" -> "aus" -> "verbraucht" braucht ZWEI aufeinanderfolgende Aus-Lesungen: ein
    einzelner falscher off-Report kostet das Fenster damit nicht, und im Takt "aus" wird
    trotzdem nicht eingeschaltet - der Bediener bekommt kein Klicken. "unavailable" ist
    weder on noch confirmed_off und aendert die Phase nicht.
    """
    z = zeile or {}
    if _number(z.get("selected_program_at")) is None:
        return None
    phase = sperre_fenster_gespeichert(z)
    if phase == "verbraucht":
        return "verbraucht"
    if switch_is_on:
        return "gesehen"
    if switch_confirmed_off and phase in ("gesehen", "aus"):
        return "verbraucht" if phase == "aus" else "aus"
    return phase


def sperre_strom_offen(zeile: dict[str, Any] | None, now_ts: float) -> bool:
    """Gibt die Wahl der Dose noch Strom - Frist UND Fenster? Die Frage des DIENSTES.

    sperre_strom_frist allein reicht dem Dienst nicht: nach einem Hand-Aus ist die Frist
    noch nicht um, aber die Sperre schaltet nicht mehr ein. Ohne diese Funktion waere die
    Wiederholung derselben Programmwahl "schon in Kraft" und der Bediener kaeme bis zum
    Fristende nicht an Strom - A waere eine Einbahnstrasse. Am Dienstweg gemessen.
    """
    return sperre_strom_frist(zeile, now_ts) and sperre_fenster_gespeichert(zeile) not in ("aus", "verbraucht")


def sperre_ruhe_spiegel(
    stored: dict[str, Any] | None,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    now_ts: float, programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> float | None:
    """Der Ruhebeginn, den die Sperre nach diesem Takt fuehrt - oder None.

    Drei Herkuenfte, eine Altersgrenze: (1) laeuft der Merker noch, ist es SEIN
    handlauf_ruhe_seit (None, solange die Maschine zieht); (2) stirbt er in DIESEM Takt,
    uebernimmt der Spiegel den Ruhebeginn, bevor handlauf_fortschreiben ihn loescht;
    (3) sonst die eigene Erinnerung. In allen drei Faellen gilt dieselbe Grenze
    sperre_ruhe_grenze_min (programmabhaengig), der Wert entwertet sich also auch dann,
    wenn ein Takt gefehlt hat (Neustart, Geraet abgeklemmt) - eine Luecke verlaengert nichts.

    Bei bestaetigtem Aus HART None, dieselbe Regel, mit der der Merker endet: die
    Gnadenfrist darf eine Aus-Phase nicht ueberleben und sich nicht in den naechsten
    Anschaltversuch hinueberretten.
    """
    z = stored or {}
    if switch_confirmed_off:
        return None
    neu = handlauf_fortschreiben(z, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=programmzeile, profile=profile)
    if neu["handlauf_seit"] is not None:
        return neu["handlauf_ruhe_seit"]
    ruhe = _number(z.get("handlauf_ruhe_seit")) if handlauf_laeuft(z) else _number(z.get("sperre_ruhe_seit"))
    return ruhe if ruhe is not None and (now_ts - ruhe) / 60.0 < sperre_ruhe_grenze_min(z) else None


def sperre_ruhe_frist(
    stored: dict[str, Any] | None,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    now_ts: float, programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> bool:
    """Haelt die eigene Gnadenfrist der Sperre noch? Nur der Spiegel, keine zweite Schwelle."""
    return sperre_ruhe_spiegel(stored, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=programmzeile, profile=profile) is not None


def sperre_nach_takt(
    sperre_aktiv: bool,
    stored: dict[str, Any] | None,
    result: dict[str, Any] | None,
    profile: str,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    now_ts: float, programmzeile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Was von der Sperre in die Ablage geht - der EINZIGE Schreiber der drei Spalten.

    Geleert, sobald die Sperre nicht zustaendig ist oder der Takt idle verlaesst: dieselbe
    Begruendung wie bei handlauf_nach_takt - die Lage beschreibt eine Programmwahl in idle,
    keinen Auftrag, und darf nicht in den naechsten Abschnitt hinueberleben. Nur GEAENDERTE
    Felder, damit ein Takt ohne Sperrgeschehen keine neuen Schluessel traegt.
    """
    z = stored or {}
    if sperre_lage(sperre_aktiv, z, profile, now_ts) is None or (result or {}).get("state", z.get("state")) != "idle":
        neu: dict[str, Any] = {"sperre_ruhe_seit": None, "sperre_fenster": None, "sperre_wahl_at": None}
    else:
        neu = {
            "sperre_ruhe_seit": sperre_ruhe_spiegel(z, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=programmzeile, profile=profile),
            "sperre_fenster": sperre_fenster_steht(z, switch_is_on, switch_confirmed_off),
            "sperre_wahl_at": _number(z.get("selected_program_at")),
        }
    return {k: v for k, v in neu.items()
            if (z.get(k) if k == "sperre_fenster" else _number(z.get(k))) != v}


# ----------------------------------------------------------------------
# Betreiberfrage vom 12.09.2026: Programme, die noch nie gelaufen sind, ohne Sperre laufen lassen und
# dabei lernen?
#
# Die Frage trifft das Richtige, so gestellt aber nicht: das Lernen speichert
# Dauer, Energie und Spitze - NICHT die Ruhestruktur. Ein gelerntes Programm waere in
# genau der Frage, um die es geht, ebenso unbekannt. Und ein Freifahrtschein ohne Ende
# ist der Fall, der WM2 einmal 54,7 h Dauerstrom gekostet hat.
#
# Was es stattdessen schon gibt: die NENNDAUER aus der Programmliste (bis Stufe 4 FOXPLUGS_PROGRAMMSTAMM) - vom
# Betreiber selbst eingetragen, unabhaengig davon, ob das Programm je gelaufen ist.
# 21 der 31 Programme fuehren eine, darunter die beiden nie gelaufenen Eco-Programme
# (WM1 "Eco Baumwolle 60/40" 220 min, Spuelmaschine "eco 50" 210 min). Die 10 ohne
# sind 8 Programme von WM2, dazu wm1-08 und tr2-03; dort traegt die gelernte
# GERAETEdauer (WM2 rund 92 min).
#
# Daraus die Regel: die Sperre schneidet nicht, solange das gewaehlte Programm
# ueberhaupt noch laufen koennte. Damit ist die Ruhephase gleichgueltig - gelernt oder
# nicht -, und die Zahl 20 ist nur noch der BODEN fuer den Fall, dass weder eine
# Nenndauer noch eine gelernte Dauer bekannt ist.
#
# Der Preis, benannt: nach einem frueh fertigen Lauf bleibt die Dose bis zur Nenndauer
# auf Bereitschaft. Gemessen ist die Bereitschaft p99 <= 3,0 W, bei "eco 50" also
# hoechstens rund 10 Wh oder 0,3 ct. Das ist die billigere Haelfte des Tauschs gegen
# einen Schnitt mitten im Lauf.
#
# NICHT gedeckt: ein Programm, dessen Nenndauer der Betreiber zu KURZ eingetragen hat.
# Dann gilt seine Zahl, nicht die Wirklichkeit - dieselbe Abhaengigkeit wie bei jedem
# anderen Stammwert (vorgabe_min, kwh_von).
# ----------------------------------------------------------------------
def sperre_nenndauer_min(programm_id: str | None, zeile: dict[str, Any] | None = None) -> float | None:
    """Die Nenndauer des Programms aus der Programmliste - die OBERE Kante (dauer_min_bis).

    Die Kennungen sind im ganzen Haus eindeutig (Stufe 4: nie wiederverwendet, foxplugs_store.py Dateiende); ein
    device_key ist hier also nicht noetig. Seit Stufe 4 aus der LAUFZEITliste, nicht aus FOXPLUGS_PROGRAMMSTAMM; mit
    der Geraetezeile gilt fuer einen laufenden Lauf die Dauer, mit der er begonnen hat (programm_nenndauer_fuer_lauf).
    Ohne Geraetezeile (zeile None) immer die Dauer der Liste; ausgeblendete Programme fuehren ihre Nenndauer weiter.
    """
    if not programm_id:
        return None
    eintrag = programm_eintrag(programm_id)
    return None if eintrag is None else programm_nenndauer_fuer_lauf(eintrag, zeile)


def sperre_ruhe_grenze_min(zeile: dict[str, Any] | None) -> float:
    """Wie lange die Sperre eine stromarme Phase aushaelt - programmabhaengig.

    Reihenfolge: Nenndauer des gewaehlten Programms, sonst die gelernte Geraetedauer,
    sonst der Boden SPERRE_RUHE_MINUTEN. Es wird immer das GROESSERE von Boden und
    gefundener Dauer genommen - ein 30-Minuten-Programm soll nicht schaerfer behandelt
    werden als eines ohne jede Angabe.

    Bewusst die Dauer und nicht "Dauer minus bisher gelaufen": der Laufbeginn ist nach
    dem Ende des Handlauf-Merkers nicht mehr bekannt, und ihn zusaetzlich zu merken
    waere eine vierte Spalte fuer einen Gewinn, der nur aus Bereitschaftsstrom besteht.
    """
    z = zeile or {}
    dauer = sperre_nenndauer_min(z.get("selected_program_id"), z)
    if dauer is None:
        dauer = _number(z.get("learned_duration_minutes"))
    return max(SPERRE_RUHE_MINUTEN, dauer) if dauer is not None else SPERRE_RUHE_MINUTEN


# ----------------------------------------------------------------------
# Stufe 2b, Anzeige: was die Programmwahl der Dose gerade an Strom gibt.
#
# Ohne sie steht eine stromlose Dose mit verbrauchtem Fenster auf der Kachel als
# "bereit, nicht gesperrt" - und die einzige Auskunft waere Raten. Die Kennung heisst
# in der Lage sperre_strom und nicht sperre_fenster, damit Anzeigewert und Spaltenwert
# nicht unter demselben Namen zwei Bedeutungen tragen: die Spalte fuehrt die Phase
# (gesehen/aus/verbraucht), die Lage die BEDEUTUNG fuer den Bediener.
#
# "bis" ist None, sobald das Fenster nicht mehr offen ist - kein Countdown fuer eine
# Dose, die ohnehin nicht mehr eingeschaltet wird.
# ----------------------------------------------------------------------
SPERRE_STROM_TEXTE: dict[str, str] = {
    "offen": "Strom bis {zeit} - bis dahin starten",
    "verbraucht": "von Hand ausgeschaltet - zum Starten das Programm erneut wählen",
    "frist_um": "die Programmwahl gibt keinen Strom mehr - Programm erneut wählen",
}


def sperre_anzeige(
    sperre_aktiv: bool,
    zeile: dict[str, Any] | None,
    profile: str,
    now_ts: float,
    aktiv: bool = True,
) -> dict[str, Any]:
    """Die drei Anzeigefelder der Sperre: strom, text, bis.

    strom ist None, solange die Sperre gar nicht greift oder das Geraet gesperrt ist -
    dort sagt schon "gesperrt" alles, und ein zweiter Satz daneben waere Laerm.
    """
    z = zeile or {}
    leer: dict[str, Any] = {"strom": None, "text": None, "bis": None}
    if not sperre_greift(sperre_aktiv, profile, str(z.get("state") or ""), aktiv):
        return leer
    if gesperrt_jetzt(sperre_aktiv, z, profile, now_ts, aktiv):
        return leer
    wahl_at = _number(z.get("selected_program_at"))
    if wahl_at is None:
        return leer
    if not sperre_strom_frist(z, now_ts):
        strom = "frist_um"
        bis = None
    elif sperre_fenster_gespeichert(z) in ("aus", "verbraucht"):
        strom = "verbraucht"
        bis = None
    else:
        strom = "offen"
        bis = dt_util.utc_from_timestamp(wahl_at + SPERRE_STROM_MINUTEN * 60.0).isoformat()
    text = SPERRE_STROM_TEXTE[strom]
    if bis is not None:
        text = text.format(zeit=dt_util.as_local(dt_util.utc_from_timestamp(
            wahl_at + SPERRE_STROM_MINUTEN * 60.0)).strftime("%H:%M"))
    return {"strom": strom, "text": text, "bis": bis}


# ----------------------------------------------------------------------
# Anzeige der Wartefrist (12.09.2026). Der Betreiber sah am Nachmittag nirgends, dass
# seine Spuelmaschine um 10:07 ohnehin gestartet waere - die Zahl lag nur im Kopf des
# Codes. Jetzt fuehrt die Lage sie als frist_bis.
#
# WAS DIE ZAHL IST: das Ende des Wartens auf Sonne, armed_at plus Wartefrist - also der
# Moment, an dem hold_expired greift. Deshalb heisst der Kartentext "Wartefrist bis" und
# NICHT "laeuft spaetestens": fuer die Waschmaschine kann der Start nach dem Fristende
# noch hinter die Sperrzeit 22-7 Uhr fallen, und die Karte soll nichts versprechen, was
# nur fuer den Geschirrspueler stimmt. Die Frist kann auch FRUEHER enden (Frist-Ausgang,
# Fensterende der Waschmaschine) - "bis" ist eine obere Kante des Wartens, keine
# Startzeit.
#
# Nur im Zustand armed: dort wird gewartet. In scheduled steht die Startzeit selbst in
# start_geplant, und ohne armed_at gibt es nichts zu rechnen.
# ----------------------------------------------------------------------
def warte_frist_bis(state: str, zeile: dict[str, Any] | None, search_window_hours: Any) -> str | None:
    """Wann das Warten auf Sonne spaetestens endet - ISO in UTC, oder None."""
    if state != "armed":
        return None
    armed_at = _number((zeile or {}).get("armed_at"))
    if armed_at is None:
        return None
    return dt_util.utc_from_timestamp(armed_at + _wartefrist_stunden(search_window_hours) * 3600.0).isoformat()


# ======================================================================
# BETREIBERENTSCHEIDUNG 13.09.2026: DAS ZUSTANDSWORT AUF DER KACHEL, UND ABBRECHEN ENTFERNT ALLES
#
# Vorgaben (Betreiber, 13.09.2026):
#   1 Statt des ewigen "bereit" ein Zustandswort: AUS (Dose aus, kein Programm), AN (Dose
#     an, kein Programm), GELADEN (Programm gewaehlt), WARTET (gestartet, wartet auf
#     Sonne), GEPLANT (startet um ...), LAEUFT (Restzeit ...), FERTIG (fertig um ...) -
#     "etc." fuer die Restfaelle.
#   2 Abbrechen entfernt ALLES: Auftrag weg, Programmwahl weg, Dose aus. AUSNAHME: laeuft
#     die Maschine, wird nie abgeschnitten - Abbrechen bleibt dann gesperrt ("laeuft").
# Die Inline-Liste statt Popup (Commit d650264) war eine Bauentscheidung, kein
# Betreiberwunsch; das Popup ist Sache der Karte und steht nicht hier.
#
# TEIL 1 - geraete_zustand. Die Stufe bleibt der Detailsatz (stufe, stufe_text); das Wort ist
# eine Abbildung der Stufe, bei "bereit" zusaetzlich der gueltigen Wahl und des Schalters.
# Der Schalter kommt als LESUNG aus dem Takt (True an, False bestaetigt aus, None
# unbekannt). Ohne Lesung heisst "bereit ohne Wahl" OFFLINE und nicht AUS: wer die Dose
# nicht sieht, behauptet nicht, sie sei aus. Eine unbekannte Stufe geht als eigenes Wort
# durch (stufe.upper()), dieselbe Haltung wie stufen_text.
#
# TEIL 2 - Abbrechen. Drei Fragen, je EINE Funktion fuer Dienst, Lage und Takt:
#   abbrechen_lauf       laeuft die Maschine? state running, der Handlauf-Merker (dieselbe
#                        Messung wie 1b-1 und sperre_lauf_laeuft) ausserhalb einer
#                        Laden-Wartezeit (Nacharbeit N1, unten), oder ein Lernlauf in
#                        calibrating_learning (cycle_started_at). Dann Grund "laeuft".
#   abbrechen_etwas_da   gibt es etwas zu entfernen? ein Auftrag (_abbrechbar), eine
#                        gueltige Wahl, oder die Dose ist an - solange der Ausschaltwunsch
#                        nicht schon steht (sonst waere der zweite Druck eine Aenderung).
#   abbrechen_nach_takt  der Takt verbraucht den Wunsch und entscheidet ueber Wahl und Dose.
# Der Dienst schreibt (befehl_felder): die Auftragsfelder leer wie bisher und manual_override =
# ABBRECHEN_WUNSCH. Die Wahl laesst er seit 15.09.2026 stehen (Nacharbeit am Dateiende: bis
# dahin leerte er sie, und ein begonnener Lauf verlor die Haltezeit der Sperre). Er SCHALTET
# NICHT - Grundsatz des Moduls: nur der Takt schaltet, und nur aus Lesungen. Der naechste Takt
# fragt, ob ein Lauf begonnen hat (laden_lauf_hat_begonnen, dieselbe Pruefung wie Weg 3): nein -
# er nimmt die Wahl und schaltet aus, wenn die Dose an ist; ja - die Wahl bleibt, kein Aus. Den
# Wunsch loescht er im selben Takt, so oder so. Ein spaeterer Lauf
# wird also nie von einem alten Abbrechen getroffen. Warum manual_override und keine neue
# Spalte: der Wunsch ist ein Befehl, der auf seinen Takt wartet - genau das, wofuer die
# Spalte da ist; und reset_device_learning leert sie schon.
#
# DIE LESER VON manual_override (grep am 13.09.2026) - keiner haelt den Wunsch fuer einen
# Auftrag oder fuer einen Startbefehl:
#   _abbrechbar, sperre_lage, sperre_takt (verbraucht)  fragen ("arm", "run_now", "start")
#   betriebsart_nach_takt                                ueber _abbrechbar
#   _offener_dienstbefehl                                nur run_now/arm mit Betriebsart
#   _step_device                                         vergleicht auf arm, run_now, start,
#                                                        pause; in einer Laden-Wartezeit
#                                                        greift der Abbruchzweig (Weg 3) wie
#                                                        bei jedem Wert ausser "arm"
#   Trockner-Wachposten im Takt                          nur "pause"
#   Karte (Geraetekachel, seit dashboard570 ohne         vergleicht nur mit "pause"
#   _zpopGerUeber, das mit dem eigenen Knopfwert verglich) - nie mit "abbrechen"
#   set_foxplugs_device_override                         nimmt den Wert nicht an
#
# MIT SCHARFER SPERRE: nimmt der Takt die Wahl, ist das Geraet ab dem naechsten Takt gesperrt
# (gesperrt_jetzt), und gesperrt schaltet sperre_takt nie ein. Bis zum 13.09. blieb die Wahl
# stehen, und nach einer Laden-Wartezeit war sperre_fenster geleert - innerhalb der
# 10-Minuten-Stromfrist lieferte die Sperre nach dem Abbrechen wieder turn_on. Im Wunsch-Takt
# selbst steht die Wahl seit 15.09.2026 noch; dort nimmt abbrechen_nach_takt jedes turn_on weg (R3).
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - einen Lauf, den der Merker nicht gesehen hat (begonnen, waehrend das Geraet gesperrt
#     oder FOXplugs aus war) und der im Wunsch-Takt unter _arm_cutoff_threshold_w liegt:
#     Aus. Dieselbe Grenze wie Weg 3 und Weg 10.
#   - einen Wunsch, dessen Takt nicht kommt, weil FOXplugs oder das Geraet zwischen Dienst und
#     Takt abgeschaltet wird: er bleibt in der Zeile und wirkt im ersten Takt danach. Der
#     Dienst lehnt ein abgeschaltetes Geraet ab ("aus") und stoesst den Takt sofort an; die
#     Luecke ist der Augenblick dazwischen.
#   - den Trockner mit gedrehtem Programmwahlschalter (15 bis 17 W): der Merker fuehrt das als
#     Lauf, Abbrechen heisst dann "laeuft", bis zurueckgedreht ist (Nachtrag 12.09.,
#     VERLOREN). Die Stufe zeigt dort weiter "bereit" - laden_sperrgrund nimmt den Trockner
#     aus, abbrechen_lauf mit Absicht nicht: ein von Hand laufender Trockner verloere sonst
#     seine Wahl, und aus schaltete ihn der Takt trotzdem nicht.
#   - einen Wunsch, den vor dem Takt ein neuer Befehl oder der alte Dienst
#     set_foxplugs_device_override ueberschreibt: er ist weg, die Dose bleibt, wie sie ist.
#     Eine NEUE Programmwahl ueber foxplugs_befehl vor dem Takt loescht ihn im Dienst (wer
#     waehlt, will Strom). Seit 15.09.2026 steht die alte Wahl bis zum Takt in der Zeile - der
#     Takt allein koennte die neue nicht mehr von ihr unterscheiden.
#   - eine Dose, deren Schalter der Dienst nicht lesen kann (unavailable): sie zaehlt nicht
#     als "an". Steht sonst nichts, ist Abbrechen "nichts_abzubrechen".
#   - calibrating_standby: die Grundlastmessung braucht die Dose an. Abbrechen schaltet sie
#     trotzdem aus (Abbrechen heisst Dose aus); die Messung beginnt beim naechsten Einschalten neu.
#     Laeuft dort (oder im Einlernen vor dem erkannten Lernlauf) eine Maschine an, bleibt sie an:
#     das haelt allein laden_lauf_hat_begonnen in abbrechen_nach_takt (Nacharbeit N2, unten).
# ======================================================================
ABBRECHEN_WUNSCH = "abbrechen"


def abbrechen_lauf(zeile: dict[str, Any] | None) -> bool:
    """Laeuft die Maschine, sodass Abbrechen gesperrt bleibt? EINE Regel fuer Dienst, Lage und Takt.

    Den Merker zaehlt sie NICHT in einer Laden-Wartezeit (arm_requested_at): dort ist Abbrechen
    der einzige Weg, den Laden-Schnitt zu verhindern, und der Takt schaltet eine angelaufene
    Maschine ohnehin nicht aus (Weg 3). Nacharbeit N1, unten.
    """
    z = zeile or {}
    state = z.get("state")
    return (
        state == "running"
        or (handlauf_laeuft(z) and _number(z.get("arm_requested_at")) is None)
        or (state == "calibrating_learning" and _number(z.get("cycle_started_at")) is not None)
    )


def abbrechen_etwas_da(zeile: dict[str, Any] | None, now_ts: float, switch_is_on: bool | None) -> bool:
    """Gibt es etwas, das Abbrechen entfernt: Auftrag, gueltige Wahl oder eine eingeschaltete Dose?

    Die Dose zaehlt nur mit einer Lesung (True). Steht der Wunsch schon, ist NICHTS mehr da:
    Auftrag und Laden-Wartezeit beendet er, ueber Wahl und Dose entscheidet sein Takt
    (abbrechen_nach_takt). Seit 15.09.2026 bleiben Wahl und arm_requested_at bis dahin in der
    Zeile - ohne diese Regel waere ein zweiter Druck vor dem Takt eine Aenderung, und
    befehl_in_kraft haette keine Wiederholung.
    """
    z = zeile or {}
    if z.get("manual_override") == ABBRECHEN_WUNSCH:
        return False
    return _abbrechbar(z) or gewaehltes_programm(z, now_ts) is not None or switch_is_on is True


def abbrechen_nach_takt(
    stored: dict[str, Any] | None,
    result: dict[str, Any],
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    now_ts: float, programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> dict[str, Any]:
    """Der Takt verbraucht den Wunsch nach Abbrechen - einmal, nur aus Lesungen. HIER faellt die Entscheidung ueber Wahl und Dose.

    Geloescht wird der Wunsch IMMER in diesem Takt, und in diesem Takt wird NIE eingeschaltet:
    die Wahl steht bis hierher noch in der Zeile, und die Sperre koennte bei offenem
    Stromfenster turn_on liefern (R3, Nacharbeit 15.09.2026 am Dateiende). Dann EINE Frage:
    hat ein Lauf begonnen? running vor dem Takt, ein Lauf nach dem Takt (abbrechen_lauf auf die
    Zeile danach) oder laden_lauf_hat_begonnen - der Merker nach DIESEM Takt, dieselbe Pruefung
    wie Weg 3. Ja: die Wahl bleibt, es wird nicht geschaltet (Betreiberentscheidung 13.09.2026,
    die Ausnahme hat Vorrang). Nein: die Wahl geht, und die Dose wird ausgeschaltet, wenn sie EIN
    meldet und der Schritt nicht schon selbst schaltet (Weg 3 oder die Sperre). Den Merker VOR dem
    Takt fragt diese Funktion mit Absicht nicht: endet er in diesem Takt, schaltet Weg 3 auch aus.
    Im Einlernen fuehrt handlauf_nach_takt keinen Merker; dort haelt ALLEIN laden_lauf_hat_begonnen
    (Nacharbeit N2). Eine NEUERE Programmwahl vor dem Takt kommt hier nicht mehr an: der Dienst
    loescht den Wunsch, wenn er sie schreibt (__init__.py, foxplugs_befehl).
    """
    z = stored or {}
    if z.get("manual_override") != ABBRECHEN_WUNSCH or umladen_wartet(z, profile):  # Urteil 2 27.09.2026: in der Umladefrist entscheidet der Takt mit Schalterlesung an der Laufschwelle (Dateiende)
        return result if z.get("manual_override") != ABBRECHEN_WUNSCH else umladen_abbrechen_nach_takt(z, result, switch_is_on, switch_confirmed_off, profile)
    if result.get("manual_override", ABBRECHEN_WUNSCH) == ABBRECHEN_WUNSCH:
        result["manual_override"] = None
    if result.get("_dispatch") == "turn_on":  # R3: solange der Wunsch in diesem Takt steht, kein Einschalten
        del result["_dispatch"]
    danach = {**z, **{k: v for k, v in result.items() if not k.startswith("_")}}
    lauf = (
        z.get("state") == "running"
        or abbrechen_lauf(danach)
        or laden_lauf_hat_begonnen(z, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=programmzeile, profile=profile)
    )
    if not lauf:
        result.update(selected_program_id=None, selected_program_at=None)
    if not lauf and switch_is_on and "_dispatch" not in result:
        result["_dispatch"] = "turn_off"
    return result


# Die Woerter der Kachel, Grossbuchstaben, wie vom Betreiber vorgegeben. Vertrag mit der Karte.
ZUSTAND_WORTE: dict[str, str] = {
    "aus": "AUS",
    "an": "AN",
    "geladen": "GELADEN",
    "wartet": "WARTET",
    "geplant": "GEPLANT",
    "startet": "STARTET",
    "laeuft": "LÄUFT",
    "fertig": "FERTIG",
    "fehler": "FEHLER",
    "lernt": "LERNT",
    "inaktiv": "INAKTIV",
    "offline": "OFFLINE",
}
# Stufe -> Zustand, ausser "bereit" (das braucht Wahl und Schalter, geraete_zustand).
STUFE_ZU_ZUSTAND: dict[str, str] = {
    "aus": "inaktiv",  # FOXplugs oder das Geraet ist abgeschaltet
    "einlernen": "lernt",
    "startet": "startet",
    "laeuft": "laeuft",
    "handlauf": "laeuft",
    "geplant": "geplant",
    "wartet": "wartet",
    "startfehler": "fehler",
    "wartet_auf_start": "geladen",
    "fertig": "fertig",
    "unknown": "offline",
}


def geraete_zustand(stufe: str, programm_id: str | None, switch_is_on: bool | None) -> str:
    """Das Zustandswort (Kennung) zu einer Stufe - Betreiberentscheidung 13.09.2026.

    bereit: gueltige Wahl (programm_id, also gewaehltes_programm) -> geladen; sonst der
    Schalter: an -> an, bestaetigt aus -> aus, unbekannt (None) -> offline. Eine
    unbekannte Stufe geht als sie selbst durch.
    """
    s = str(stufe or "")
    if s == "bereit":
        if programm_id:
            return "geladen"
        if switch_is_on is None:
            return "offline"
        return "an" if switch_is_on else "aus"
    return STUFE_ZU_ZUSTAND.get(s, s)


def zustands_wort(zustand: str) -> str:
    """Das Wort auf der Kachel; ein unbekannter Zustand wird in Grossbuchstaben benannt."""
    wort = ZUSTAND_WORTE.get(str(zustand or ""))
    return wort if wort is not None else str(zustand or "").upper()


# ======================================================================
# NACHARBEIT ZU d52a822 (13.09.2026): GEGENPRUEFUNG N1, N2, N4, N5
#
# N1 - Laden-Wartezeit mit schon gesetztem Merker. Laeuft die Maschine in den ersten
#   ARM_CUTOFF_MIN_AGE_S nach "Laden" an, setzt ein Takt in dieser Zeit (etwa der eines
#   Dienstaufrufs) den Merker; geschnitten wird erst im Takt danach. d52a822 las den Merker
#   hier als Lauf und sperrte Abbrechen ("laeuft") - der Laden-Schnitt nahm der angelaufenen
#   Maschine dann trotzdem den Strom, und niemand konnte es verhindern. Jetzt zaehlt der Merker
#   in der Wartezeit nicht (abbrechen_lauf): Abbrechen beendet die Wartezeit, leert den Auftrag
#   (die Wahl seit 15.09.2026 nicht mehr, Dateiende), und der Takt schaltet NICHT - Weg 3 im Schritt
#   und abbrechen_nach_takt fragen beide laden_lauf_hat_begonnen. Der Lauf geht als Handlauf
#   weiter; mit scharfer Sperre haelt ihn der Merker und danach die Haltezeit der Wahl. Das ist
#   Weg 3 wie vor d52a822, seit 15.09.2026 mit stehender Wahl.
#
# N2 - im Einlernen fuehrt handlauf_nach_takt keinen Merker (er lebt nur in idle), und
#   abbrechen_lauf kennt dort nur den Lernlauf mit cycle_started_at. Laeuft eine Maschine in
#   calibrating_standby oder vor dem erkannten Lernlauf an, haelt ALLEIN die Zeile
#   laden_lauf_hat_begonnen in abbrechen_nach_takt die Dose. Gepinnt in
#   tests/test_foxplugs_step.py, Suchbegriff "Nacharbeit N2".
#
# N4 - der Grundtext zu nichts_abzubrechen behauptete "die Dose ist nicht an". Der Grund
#   entsteht aber auch bei unbekanntem Schalter (keine Lesung) und bei stehendem
#   Ausschaltwunsch mit eingeschalteter Dose. Der Text sagt jetzt, was gemessen ist.
#
# N5 - Betreiberbefund 13.09.2026 13:10: Programm am Tablett gewaehlt, die Dose bekam Strom,
#   an der Maschine gestartet - die Kachel sagte "laeuft von Hand". Fuer den Betreiber ist das
#   ein Lauf SEINES Programms. Die Lage behaelt stufe "handlauf" (Befehle, Betriebsart "hand",
#   zustand LAEUFT, programm_name, fertig_um, frist_bis, sperre_strom_text bleiben, wie sie
#   sind); nur die ANZEIGE rechnet wie bei "laeuft": stufe_text "läuft" und laeuft_seit /
#   ende_erwartet / restzeit_min / fortschritt_prozent ab dem Merker (handlauf_seit) mit
#   lage.dauer_min. nachlauf faellt im selben Rechenblock mit an. handlauf_seit steht in der
#   Zeile {**stored, **result}: handlauf_nach_takt legt ihn in DEMSELBEN Takt ab, in dem die
#   Lage gerechnet wird. Ohne gueltige Wahl - nie gewaehlt oder nach
#   PROGRAM_SELECTION_TTL_HOURS verfallen (gewaehltes_programm) - bleibt "läuft von Hand" ohne
#   Restzeit. STUFEN_TEXTE bekommt keinen Eintrag: der Satz ist der von "laeuft".
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - N5: der Beginn ist der Merker, nicht der Programmstart - die erste Lesung ab
#     _arm_cutoff_threshold_w bei eingeschalteter Dose, also bis zu einen Takt spaeter. Ein
#     Anlauf, den der Merker nicht gesehen hat (FOXplugs aus, Geraet gesperrt, Dose
#     unavailable), zaehlt erst ab der ersten Lesung danach.
#   - N5: endet der Merker in einer stromarmen Phase (CYCLE_END_HOLD_MINUTES im Band) und setzt
#     neu, beginnt auch die Restzeit neu. Mit gueltiger Wahl endet er seit 15.09.2026 nicht vor Merker + Programmdauer (Dateiende).
#   - N5: die Dauer ist die des GEWAEHLTEN Programms. Hat jemand an der Maschine ein anderes
#     gestartet, ist die Restzeit falsch - FOXplugs sieht das Programm nicht. Verfaellt die Wahl
#     mitten im Handlauf (12 h nach der Wahl), springt die Anzeige auf "läuft von Hand".
#   - N1: ein Anlauf, der in der Wartezeit noch nie _arm_cutoff_threshold_w erreicht hat, ist
#     kein Merker - Abbrechen schaltet dann aus (Weg 3, unveraendert).
#   - N1: GESCHLOSSEN am 15.09.2026 (Dateiende). Bis dahin endete mit scharfer Sperre der Schutz
#     mit dem Merker: ohne Wahl (Abbrechen hatte sie geleert) galt die Haltbarkeit
#     sperre_ruhe_grenze_min nicht, eine stromarme Phase ab CYCLE_END_HOLD_MINUTES schaltete ab.
# ======================================================================
def lauf_anzeige_stufe(stufe: str, programm_id: str | None) -> str:
    """Nach welcher Stufe die Lage Satz und Restzeit ANZEIGT (N5): ein Handlauf mit gueltiger Wahl wie laeuft.

    programm_id ist gewaehltes_programm - eine verfallene Wahl ist dort schon None. Die Stufe
    selbst aendert sich nicht; das hier ist nur die Anzeige.
    """
    return "laeuft" if stufe == "handlauf" and programm_id else stufe


# ======================================================================
# NACHARBEIT 15.09.2026: ABBRECHEN LAESST DIE WAHL EINES BEGONNENEN LAUFS STEHEN
#
# BEFUND der Gegenpruefung an def182d, am 15.09. nachgemessen: scharfe Sperre, Laden-Wartezeit, die
# Maschine ist schon angelaufen (Merker). Abbrechen war erlaubt (N1) und LOESCHTE DIE WAHL - damit
# fiel die Haltezeit der Sperre weg, die nur mit gueltiger Wahl gilt (sperre_ruhe_grenze_min =
# max(SPERRE_RUHE_MINUTEN, Programmdauer)). Die Dose hielt nur noch der Merker, und eine stromarme
# Phase ab CYCLE_END_HOLD_MINUTES schaltete mitten im Lauf ab. Spuelmaschine, sp-05 (60 min): Laden
# 0 s, Anlauf 2000 W bei 5 s, Abbrechen bei 8 s, 2000 W bis 28 s, 3 W ab 48 s - erstes turn_off bei
# 348 s. Derselbe Verlauf als Handlauf mit Wahl ohne Abbrechen: erstes turn_off bei 3648 s. Die echte
# Spuelmaschine zog am 13.09.2026 13:09-13:12 zweieinhalb Minuten nach dem Start 1,7 bis 31 W.
#
# Betreiberentscheidung 13.09.2026: Abbrechen entfernt alles (Auftrag, Programmwahl, Dose aus).
# AUSNAHME: laeuft die Maschine, wird nie abgeschnitten. Die Ausnahme hat Vorrang. Daraus:
#   R1 Hat ein Lauf begonnen, laesst Abbrechen die Wahl STEHEN. Es beendet nur den Auftrag bzw. die
#      Wartezeit und schaltet nicht. Die Kachel zeigt LAEUFT mit Programm und Restzeit (N5), die
#      Haltezeit der Sperre schuetzt den Lauf wie jeden Handlauf mit Wahl.
#   R2 Das gilt auch, wenn der Lauf ZWISCHEN Druck und Takt beginnt. Deshalb entscheidet nicht der
#      Dienst, sondern der Takt, der den Wunsch verbraucht (abbrechen_nach_takt), mit Lesung:
#      laden_lauf_hat_begonnen, dieselbe Pruefung wie Weg 3. befehl_felder schreibt die Wahl nicht
#      mehr. Der Dienst setzt den Wunsch also auch dann, wenn beim Druck schon ein Merker steht (nur
#      in der Laden-Wartezeit moeglich, N1): er "schaltet aus" nur, wenn der Takt keinen Lauf sieht.
#   R3 Im Wunsch-Takt wird nie eingeschaltet. Die Wahl steht dort noch in der Zeile, und sperre_takt
#      lieferte bei offenem Stromfenster und bestaetigt ausgeschalteter Dose turn_on. Der Riegel sitzt
#      in abbrechen_nach_takt, dem letzten Wort ueber _dispatch in _bedienschritt; er faengt damit jede
#      Quelle, auch eine kuenftige im Schritt. Heute schaltet im Wunsch-Takt nur die Sperre ein: die
#      turn_on-Stellen von _step_device haengen an arm, run_now und am geplanten Start, und
#      befehl_felder macht aus armed/scheduled idle.
#   R4 Anzeige und Idempotenz. Steht der Wunsch, ist nichts mehr abzubrechen (abbrechen_etwas_da): ein
#      zweiter Druck vor dem Takt ist "unveraendert" - auch in der Laden-Wartezeit, wo er bis heute
#      "angenommen" war, weil arm_requested_at bis zum Takt stehen bleibt. Eine Programmwahl gilt dann
#      nicht als schon in Kraft (befehl_in_kraft); schreibt foxplugs_befehl eine Wahl, loescht es den
#      Wunsch (__init__.py) - der Takt koennte die neue Wahl von der alten nicht unterscheiden. Die LAGE
#      sieht einen stehenden Wunsch nie: der Takt rechnet sie aus {**stored, **result} NACH
#      abbrechen_nach_takt, und ein Takt ohne _bedienschritt (FOXplugs oder Geraet aus) zeigt die Stufe
#      "aus". Die Dienstantwort traegt die Lage nach coordinator.async_refresh (ohne Koordinator None);
#      bis dahin hat die Karte die Lage von vor dem Druck. Nach dem Wunsch-Takt: Lauf begonnen - LAEUFT
#      mit Programm; sonst AN ohne Programm (die Lesung dieses Takts meldet die Dose noch an), dann AUS.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - R5, bekannte Grenze wie Weg 3: ein Lauf, der im Wunsch-Takt noch nie die Merkerschwelle erreicht
#     hat, ist an der Leistung nicht von "nicht gestartet" zu unterscheiden - die Wahl geht, die Dose
#     geht aus. Die Schwelle ist _arm_cutoff_threshold_w = max(Grundlast + ARM_CUTOFF_MARGIN_W,
#     ARM_CUTOFF_MIN_ABSOLUTE_W) = max(Grundlast + 8 W, 10 W), bei einer Grundlast bis 2 W also 10 W.
#     Die Spuelmaschine liegt im Anlauf zeitweise darunter (1,7 W am 13.09.). Weil die Dienstantwort
#     den Takt sofort anstoesst, ist der Wunsch-Takt praktisch der Augenblick des Drucks. Gepinnt in
#     tests/test_foxplugs_step.py, Suchbegriff "Nacharbeit 15.09. R5".
#   - GESCHLOSSEN mit gueltiger Wahl am 15.09.2026 (Betreiberentscheidung, Dateiende): ein Lauf, dessen Merker in
#     einer stromarmen Phase laenger als CYCLE_END_HOLD_MINUTES endete, obwohl die Sperre ihn noch hielt. Die Lage zeigte
#     dort GELADEN, Abbrechen war erlaubt, der Takt sah keinen Lauf: Wahl weg, Dose aus. Der Merker endet jetzt nicht vor
#     Merker + Programmdauer + CYCLE_END_HOLD_MINUTES. OFFEN bleibt es ohne gueltige Wahl (dann gibt es auch keine
#     Haltezeit der Sperre) und nach Ablauf der Programmdauer: eine Ruhe ab dort beendet den Lauf wie bisher.
#     "Lauf begonnen" ist weiter der Merker - er haelt nur laenger.
#   - ein Merker, der IM Wunsch-Takt endet: gilt als nicht begonnen (wie Weg 3).
#   - der Trockner-Drehschalter (15 bis 17 W, der Merker fuehrt ihn als Lauf): wer nach Abbrechen und
#     vor dem Takt dreht, behaelt Wahl und Strom. Dieselbe Grenze wie in 1b-1 und N1.
#   - eine Wahl, die ein anderer Weg als foxplugs_befehl vor dem Takt schreibt (set_foxplugs_program):
#     sie loescht den Wunsch nicht, und der Takt nimmt sie ohne begonnenen Lauf mit.
#   - "Wahl loeschen" (programm_waehlen mit leerem programm) vor dem Takt bleibt eine Aenderung und
#     loescht auch, wenn der Lauf danach noch beginnt - dann ohne Haltezeit der Sperre.
# ======================================================================


# ======================================================================
# BETREIBERENTSCHEIDUNG 15.09.2026: EIN LAUF GILT, BIS SEINE PROGRAMMDAUER UM IST
#
# Gewaehlte Regel (15.09.2026): Ab dem Start gilt sie mindestens so lange als
# laufend, wie das gewählte Programm dauert (1h 65 -> 60 min, eco 50 -> 210 min). Pausen darin beenden den Lauf
# nicht; die Kachel bleibt auf LÄUFT, Abbrechen ist gesperrt, der Schieber fragt nach. Erst danach gilt wieder:
# 5 min Ruhe = fertig. Nebenwirkung: Wird das Programm an der Maschine selbst abgebrochen, steht bis zum Ende der
# Programmdauer LÄUFT und die Dose bleibt an. Die Nebenwirkung ist ausdruecklich angenommen. Vorrang hat weiter
# die Regel vom 13.09.2026: "Laeuft die Maschine, wird nie abgeschnitten."
#
# BEFUND AN 3b457a2 (Probe ueber _bedienschritt, Takt fuer Takt; Spuelmaschine, Wahl sp-05, Grundlast 0 W):
#   M1 Handlauf: 2000 W bis 60 s, ab 60 s 3 W. Im Takt bei 6 min ist der Merker weg (5 min im Band), die Lage
#      zeigt GELADEN, Abbrechen ist erlaubt; ein Abbrechen bei 6:20 min schaltet aus und nimmt die Wahl - mit und
#      ohne Sperre. Mit Sperre und ohne Abbrechen haelt deren eigene Haltezeit bis 61 min, Aus im Takt bei 65,5 min.
#   M2 FOXplugs-Lauf (running, eingeschaltet von FOXplugs): 10 min 2000 W, dann 3 W. Das erkannte Laufende
#      SCHALTET AUS: turn_off bei 15:20 min (5 min nach Ruhebeginn), Zustand idle, Gutschrift 620 s - bei 10 und bei
#      40 min Ruhe dasselbe. Eine lange Pause trifft dort also dasselbe Abschneiden; die Regel gilt auch dort.
#   M3 Lernwerte: Dauer = below_baseline_since - cycle_started_at (letzte Aktivitaet; 620 s auch dann, wenn das Ende
#      47 s spaeter erkannt wird); Energie = alle running-Takte bis zum erkennenden (0,35 kWh), Spitze = Maximum.
#      Programmzeile: _program_credit mit genau diesen drei Zahlen. Die Erkennungszeit steckt nur in der Energie.
#   Reale Ruhen mitten im Lauf: Spuelmaschine 13.09. 13:09-13:12 zweieinhalb Minuten 1,7-31 W; WM1 05.06.2026
#   (washdata-Spur) 37,8 min; Messung 12.09. bis 3,90 min.
#
# DIE REGEL (lauf_ruhe_ab), an den drei Stellen, an denen ein Lauf endet:
#   handlauf_fortschreiben    das Ende des Handlauf-Merkers - und damit alles, was ihn liest: Laden (laden_sperrgrund),
#                             Weg 3 und Weg 10 (laden_lauf_hat_begonnen), die Sperre (sperre_lauf_laeuft), Abbrechen
#                             (abbrechen_lauf, abbrechen_nach_takt) und die Kachel (Stufe handlauf, N5 LAEUFT/Restzeit).
#   running-Zweig             das Laufende mit Aus und Gutschrift.
#   calibrating_learning      das Ende eines Lernlaufs (und das Aus nach dem fuenften) - dieselbe Bauform wie running.
# Laufbeginn ist handlauf_seit bzw. cycle_started_at. Mit gueltiger Wahl (gewaehltes_programm) und bekannter
# Programmdauer (lauf_programmdauer_min) zaehlt eine Ruhe erst ab max(Ruhebeginn, Laufbeginn + Programmdauer); zu
# Ende ist der Lauf, wenn CYCLE_END_HOLD_MINUTES davon um sind. Ohne Wahl oder ohne jede Dauer ist das der
# Ruhebeginn - Zeichen fuer Zeichen die alte Regel.
#
# WARUM DIE 5 MINUTEN AB DEM ABLAUF DER PROGRAMMDAUER ZAEHLEN, nicht ab dem Ruhebeginn. "Pausen darin beenden den
# Lauf nicht ... Erst danach gilt wieder: 5 min Ruhe = fertig." Eine Ruhe, die in der Programmdauer beginnt, ist
# eine Pause DARIN; zaehlten ihre Minuten mit, beendete eine Ruhe ab Minute 50 eines 60-Minuten-Programms den Lauf
# genau bei 60 - ohne dass nach dem Ablauf auch nur eine Minute Ruhe beobachtet waere. So bestaetigen nach dem Ablauf
# dieselben 5 Minuten wie immer. Preis: hoechstens 5 min laenger als "ab Ruhebeginn", Bereitschaft p99 <= 3,0 W,
# also <= 0,25 Wh. Ein Programm, das laenger als seine Dauer laeuft, hat diese 5 Minuten als Reserve.
#
# WOHER DIE PROGRAMMDAUER KOMMT (lauf_programmdauer_min) - dieselben Quellen wie sperre_ruhe_grenze_min:
#   die Nenndauer (sperre_nenndauer_min, dauer_min_bis: sp-05 60, sp-03 210, wm1-07 220) und die gelernte Dauer
#   der Programmzeile; liegen BEIDE vor, die groessere. Fehlen beide, die gelernte Geraetedauer. Sonst None.
#   Warum die groessere: die Nenndauer ist die obere Kante aus der Anleitung, die gelernte das Mittel der letzten
#   bis zu fuenf echten Laeufe dieses Programms an dieser Maschine. Liegt das Mittel darueber (Anlage 15.09.2026,
#   gelesen: sp-05 62,07 gegen 60), untertreibt die Anleitung hier - mit der kleineren laege das Mindestende in
#   rund der Haelfte der Laeufe vor dem echten Ende, und der Vorrang "nie abschneiden" verlangt die groessere. Der
#   Preis sind die Minuten dazwischen auf Bereitschaft. Die Geraetedauer NUR ersatzweise: sie mischt Programme (TR2
#   Faktor 6,4) und sagt ueber ein Programm mit eigener Zahl nichts - sp-06 Vorspuelen (15 min) stuende sonst mit
#   61 min Geraetedauer 46 min zu lang auf LAEUFT. Kein Boden wie SPERRE_RUHE_MINUTEN: nach der Dauer gilt die
#   5-min-Regel des Betreibers, nicht die Gnadenfrist der Sperre. Anders als sperre_ruhe_grenze_min kennt diese
#   Funktion die gelernte PROGRAMMdauer - tr2-03 hat keine Nenndauer, gelernt 105,9 min, Geraet 76,9 (Anlage
#   15.09.2026); die Geraetedauer allein haette 29 min zu kurz gehalten. Eine Programmzeile, die eine andere
#   programm_id traegt als die gueltige Wahl, zaehlt nicht.
#
# EIN MASSSTAB JE TAKT. Die Programmzeile reist als programmzeile durch alle Merker-Leser eines Takts
# (_bedienschritt reicht kw program_stored an sperre_takt, handlauf_zeile, sperre_nach_takt und abbrechen_nach_takt;
# _step_device an seine vier idle-Aufrufe). Fehlte sie an einer Stelle, saehe dort die Sperre den Merker schon
# enden, waehrend handlauf_nach_takt ihn stehen laesst - zwei Programmdauern in einem Takt. Gepinnt: jeder Aufruf
# im Modul nennt programmzeile (Syntaxbaum), und ein Band mit gelernter Dauer ueber der Nenndauer faehrt es.
#
# LERNWERTE (S4). Am 15.09. stand hier "dieselbe Dauer, Energie und Spitze wie vor dem 15.09.2026". Das war zu
# stark; die Gegenpruefung an 7a8ff10 hat es widerlegt (B3), und die Nacharbeit repariert nur die Dauer. Was jetzt
# gilt, je Wert einzeln - was NICHT belegt ist, steht dabei:
#   DAUER: belegt unveraendert. Gutgeschrieben wird bis lauf_gutschrift_bis, also bis zum Ende nach der ALTEN Regel;
#     die Mindestdauer verschiebt nur, WANN das Ende erkannt wird. Zehn Trocknerlaeufe hintereinander mit Nachlauf
#     (Knitterschutz-Stoesse, 12-W-Lesungen, Drehschalter) schreiben Lauf fuer Lauf dieselben 3360 s gut wie ohne
#     Nachlauf, mit Nenndauer (tr2-02) wie ohne (tr2-03) - die gelernte Programmdauer waechst in keinem Lauf. Damit
#     ist auch die Rueckkopplung zu (die gelernte Dauer speist die Mindestdauer). Konvergenzprobe in der Suite.
#   ENERGIE: seit dem Befund 16.09.2026 wie die Dauer. Bis dahin wuchs sie im Nachlauf: lauf_energie_ruht sperrt einen
#     Takt nur, wenn die Lesung IM BAND liegt, und ein Knitterschutz-Stoss (in der Konvergenzprobe 100 W) lag darueber
#     und zaehlte - tr2-02 0,258 kWh ohne Nachlauf gegen 0,282 kWh mit (+9,3 %), tr2-03 0,258 gegen 0,270 kWh (+4,7 %).
#     Seitdem zaehlt eine Lesung ueber dem Band, solange ein Gutschriftende steht, nur, wenn sie es wieder aufmacht - eine
#     Arbeitslesung WARTET bis dahin, eine unter der Laufschwelle wird verworfen (lauf_energie_wartet, N1, Dateiende); ein Stoss faellt
#     heraus. Konvergenzprobe: 0,258 kWh mit wie ohne Nachlauf, zehn Laeufe, mit und ohne Nenndauer. Ein
#     Rueckkopplungsweg war es nie: lauf_programmdauer_min liest nur learned_duration_minutes, nie die Energie.
#     Die Geltungsgrenze der Regel (der Anlauf einer Wiederaufnahme wird mit EINER Leistung gerechnet) steht am
#     Dateiende; die alten Zahlen stehen in der Suite als Wirkungskontrolle.
#   SPITZE: im Nachlauf seit 16.09.2026 von der Bauart her unveraendert - eine wartende oder verworfene Lesung beruehrt
#     cycle_peak_power_w nicht. Vorher nur, WEIL der Nachlauf schwaecher ist als der Lauf: in der Konvergenzprobe
#     500 W Lauf gegen 100 W Stoss, an der Anlage 457-711 W gegen 78-106 W (Trockner 2, 06.09.-15.09.2026). Vor dem
#     Merken des Gutschriftendes (die Haltezeit selbst) gilt weiter das Alte.
#   Macht die Maschine das Gutschriftende wieder auf, war die Ruhe eine Pause, und der Takt zaehlt wie jeder andere.
#   NACHTRAG 19.09.2026 (Knitterschutz-Regel, Dateiende): die Konvergenzproben oben fahren seitdem mit der Regel DAVOR
#     (PROFILE_NACHLAUF_STOESSE leer) - sie pruefen das Geruest, das jedes andere Profil und der Trockner jenseits von
#     D/P traegt. Mit der Regel sind ihre synthetischen 100-W-Stoesse geduldeter Knitterschutz, und derselbe Trockner
#     schreibt 1800 s und 0,249 kWh gut (die 500-W-Phase), mit wie ohne Nachlauf - eigene Zeile in der Suite. Die
#     3360 s oben enthielten also schon Knitterschutz; die Zahlen bleiben als Beleg fuer das Geruest stehen.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich, S5):
#   - Programm an der Maschine abgebrochen: LAEUFT, Abbrechen gesperrt und die Dose an bis Laufbeginn +
#     Programmdauer + CYCLE_END_HOLD_MINUTES (angenommen). Startet in dieser Zeit ein NEUES Programm an der Maschine,
#     verschmilzt es mit dem alten zu EINEM Lauf: running lernt dann vom Beginn des ersten bis zum Ende des zweiten
#     (Dauer und Energie falsch, unter der gewaehlten Programmkennung). Das gab es vorher auch, nur mit 5 min Fenster.
#   - Anderes Programm an der Maschine als am Tablett gewaehlt: es gilt die Dauer des GEWAEHLTEN. Ist das echte
#     laenger und ruht nach Ablauf der gewaehlten Dauer laenger als CYCLE_END_HOLD_MINUTES, endet der Lauf dort wie
#     vor dem 15.09. (running schaltet aus, der Merker endet). Ist es kuerzer, steht LAEUFT bis zur gewaehlten Dauer.
#     Gelernt wird unter der gewaehlten Kennung, wie bisher.
#   - Wahl verfaellt waehrend des Laufs: in running (und armed/scheduled) nie (_auftrag_laeuft). Im Handlauf nach
#     PROGRAM_SELECTION_TTL_HOURS ab der WAHL (nicht ab dem Start): ab da gilt die alte Regel, eine Ruhe von
#     CYCLE_END_HOLD_MINUTES beendet den Merker. Nur fuer eine Wahl, die mehr als 12 h minus Programmdauer vor dem
#     Start fiel (eco 50: 8,5 h).
#   - Dose unavailable: ohne Lesung steht der Merker wie bisher (keine Uhr ohne Lesung), running ueberspringt die
#     Ende-Erkennung; eine Luecke zwischen zwei Lesungen im Band zaehlt als Ruhe wie bisher. Die Mindestdauer
#     verschiebt nur den Zaehlbeginn. Die Laufklammer (laufklammer_minuten, mindestens RUN_HARD_LIMIT_MINUTES 360)
#     bleibt der Notausgang. Sie zaehlt ab powered_at, das Mindestende ab Laufbeginn - dazwischen liegt der Anlauf, und
#     die Klammer schaltet ohne Gutschrift ab. Seit Stufe 4 ist die Nenndauer pflegbar; die Pflege begrenzt sie deshalb
#     auf PROGRAMM_NENNDAUER_MAX_MIN (334 min = 360 - Haltezeit 5 - Anlaufkarenz 20 - 1 min Takt-Reserve; am Trockner zaehlt die Klammer seit dem Urteil 27.09.2026 ab dem Laufbeginn; Herleitung am
#     Dateiende, Nacharbeit S3). Hier stand bis dahin "die laengste Nenndauer im Stamm (wm2-02, 225 min) plus 5 liegt
#     darunter" - richtig fuer den Stamm, aber ohne Anlauf gerechnet, und seit Stufe 4 kein Stamm mehr, der das traegt.
#   - Der Beginn ist der Merker (erste Lesung ab _arm_cutoff_threshold_w) bzw. cycle_started_at (erste ab 40 W),
#     nicht der Programmstart. In running liegt das Mindestende damit eher spaeter (die Spuelmaschine erreicht 40 W
#     2,4 bis 3,4 min nach dem Start). Ein Merker, den ein kurzer Anlauf vor dem eigentlichen Start setzte, zieht
#     das Mindestende um diese Zeit nach vorn; die 5 Minuten danach bleiben.
#   - Trockner (PROFILE_RUNS_IMMEDIATELY): mit Wahl bleibt er bis zu seiner Nenndauer running, tr2-02 Schranktrocken
#     dauer_min_bis 152 bei gelernt 76,9 min (Anlage 15.09.2026) - bis zu 80 min laenger LAEUFT und Dose an. Er haelt
#     damit keine Waschmaschine auf: PROFILE_WAITS_FOR_DRYER ist leer.
#   - calibrating_standby kennt keinen Lauf; dort bleibt alles, wie es war.
#   - Energie: ein Takt ohne Schalterlesung jenseits der alten Endezeit zaehlt mit Wahl keine Energie (vorher die
#     Bandleistung dieses Takts) - hoechstens Grundlast + STANDBY_FLAT_BAND_W je Minute, und nur mit Wahl.
#
# DAZU AUS DER NACHARBEIT 16.09.2026 (Laufbeleg und Gutschriftende; die Regel steht weiter unten):
#   - B7, bekannt und ABSICHTLICH NICHT GEAENDERT: in idle bleibt die Wahl nach einem Handlauf stehen, bis die
#     Gutschrift sie verbraucht oder PROGRAM_SELECTION_TTL_HOURS sie verfallen laesst. Ein ZWEITER Handlauf
#     innerhalb dieser 12 h erbt damit die Programmdauer des ersten, ohne dass jemand neu gewaehlt hat. Seit der
#     Nacharbeit braucht auch dieser zweite Lauf seinen eigenen Laufbeleg - ein Drehschalter oder eine Einschalt-
#     spitze erbt also nichts mehr, nur ein echter Lauf tut es. Was bleibt: zwei echte Laeufe hintereinander mit
#     verschiedenen Programmen, von denen nur das erste gewaehlt wurde, laufen beide auf der ersten Dauer. Nicht
#     repariert, weil jede Abhilfe eine Wahl erfinden oder eine gueltige wegwerfen muesste; beides ist schlechter
#     als die falsche Dauer, und der Vorrang "nie abschneiden" haelt in beide Richtungen.
#   - Verschmelzen ist der Normalfall, nicht die Ausnahme: startet in der Verlaengerung ein neuer Lauf, loescht
#     dessen Laufbeleg das gemerkte Gutschriftende und beide werden EIN Lauf. Am Recorder der Anlage
#     (06.09.-15.09.2026, 27 echte Laeufe, 20-s-Takt) kam eine Wiederaufnahme nach einer Ruhe ueber der Haltezeit
#     zweimal vor - WM1 06.09. und 12.09. -, und BEIDE Male war es der naechste Waschgang, kein Weiterlaufen. Der
#     erste Lauf wird dabei richtig gutgeschrieben (sein Gutschriftende steht fest), der zweite geht in ihm auf.
#   - Der Laufbeleg setzt voraus, dass ein echter Lauf EINE Lesung ab der Laufschwelle liefert (LAUF_ARBEIT_TAKTE).
#     Eine Maschine, die nie 40 W zieht, bekaeme ihn nie und liefe immer nach der alten Regel - an den vier
#     Maschinen des Haushalts kommt das nicht vor (kleinste Laufspitze der zehn Tage 317 W), an einer fuenften
#     waere es vor der Aufnahme zu messen.
#   - Ein einzelner Stoss ab der Laufschwelle, der zu KEINEM Lauf gehoert, erzeugt den Beleg und damit die
#     Mindestdauer. Gemessen ist das die Spuelmaschine am 14.09. 16:41:15 (40,8 W, 5,1 s) - einmal in zehn Tagen,
#     und im Takt nicht von der Eroeffnung der WM2 vom 12.09. zu unterscheiden. Bewusst getragen (R-VORRANG, siehe
#     DIE ZAHLEN). Was er kostet: in idle steht LAEUFT und Abbrechen ist gesperrt, bis die Programmdauer um ist -
#     die Dose schaltet dabei NIEMAND ein, ein Handlauf laeuft ohne FOXplugs. In einer Laden-Wartezeit kostet er
#     nichts mehr: dort entscheidet seit dem 16.09. laden_frist_lauf_haelt nach der alten Regel (A1).
#   - Zwei Stoesse zaehlen zusammen, auch mit Lesungen im Band dazwischen - das ist Absicht (Eroeffnung mit Pause)
#     und der Grund, warum die Wiederaufnahme ihre eigene, hoehere Zahl hat und jede Ruhe ueber der Haltezeit die
#     Arbeit wischt, sobald ein Gutschriftende steht.
# ======================================================================
def lauf_programmdauer_min(
    zeile: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None
) -> float | None:
    """Wie lange das GEWAEHLTE Programm mindestens als laufend gilt, in Minuten - oder None (dann die alte Regel).

    Nur mit gueltiger Wahl. Nenndauer (Stamm) und gelernte Programmdauer, von beiden die groessere; fehlen beide,
    die gelernte Geraetedauer. Eine Programmzeile mit fremder programm_id zaehlt nicht.
    """
    z = zeile or {}
    if gewaehltes_programm(z, now_ts) is None:
        return None
    eigene = programm_eigene_dauer_min(z, now_ts, programmzeile)
    if eigene is not None:
        return eigene
    geraet = _number(z.get("learned_duration_minutes"))
    return geraet if geraet is not None and geraet > 0.0 else None


def programm_eigene_dauer_min(
    zeile: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None
) -> float | None:
    """Die Dauer, die DIESES Programm selbst nennt: Nenndauer und gelernte Programmdauer, die groessere - oder None.

    Herausgeschnitten aus lauf_programmdauer_min (Nacharbeit 23.09.2026), Zeichen fuer Zeichen dieselbe Rechnung -
    nur OHNE die Geraetedauer, die jene ersatzweise nimmt. Der Unterschied ist die Richtung: die Geraetedauer HAELT
    den Merker laenger (vorsichtig, sie mischt Programme - TR2 Faktor 6,4), aber sie ist kein Beleg DARUEBER, dass
    dieses Programm um ist. A2 schaltet ab, und dafuer reicht ein Ersatzmass nicht: die WM2 fuehrt fuer wm2-01
    "Baumwolle" weder Nenndauer noch Lernzeile (Ablage 23.09.2026, nur gelesen), die Geraetedauer sagt dort 92,0 min -
    ein Baumwollprogramm laeuft laenger, und ein Aus nach 92 min waere ein Schnitt.
    """
    z = zeile or {}
    programm_id = gewaehltes_programm(z, now_ts)
    if programm_id is None:
        return None
    prog = programmzeile or {}
    gelernt = _number(prog.get("learned_duration_minutes")) if prog.get("programm_id") in (None, programm_id) else None
    eigene = [d for d in (sperre_nenndauer_min(programm_id, z), gelernt) if d is not None and d > 0.0]
    return max(eigene) if eigene else None


def lauf_ruhe_ab(
    zeile: dict[str, Any] | None, beginn: Any, ruhe: Any, now_ts: float, programmzeile: dict[str, Any] | None = None
) -> float | None:
    """Ab wann eine Ruhe fuer das Laufende zaehlt: ihr Beginn - mit gueltiger Wahl fruehestens Laufbeginn + Programmdauer.

    None nur ohne Ruhe. Die Haltezeit selbst (CYCLE_END_HOLD_MINUTES) liest diese Funktion nicht; das tun weiter die
    drei Ende-Erkennungen, sie bekommen hier nur ihren Zaehlbeginn.
    """
    ruhe_ts = _number(ruhe)
    if ruhe_ts is None:
        return None
    beginn_ts = _number(beginn)
    dauer = ende_zaehlboden_min(zeile, now_ts, programmzeile)  # Regel P 27.09.2026: gemessen der Boden F, im Kaltstart die Mindestdauer (Dateiende)
    if beginn_ts is None or dauer is None or not lauf_hat_beleg(zeile):  # ohne Laufbeleg die alte Regel (Nacharbeit, unten)
        return ende_riegel_ab(zeile, ruhe_ts, now_ts, programmzeile)  # Regel P: der Beobachtungsriegel, nur fuer gemessene Programme
    return ende_riegel_ab(zeile, max(ruhe_ts, beginn_ts + dauer * 60.0), now_ts, programmzeile)


def lauf_energie_ruht(
    stored: dict[str, Any] | None, power_w: float | None, now_ts: float, programmzeile: dict[str, Any] | None = None
) -> bool:
    """Zaehlt dieser running-Takt KEINE Energie, weil ihn nur die Mindestdauer noch im Lauf haelt?

    Genau dann, wenn die Mindestdauer den Zaehlbeginn der Ruhe verschiebt, die Ruhe schon beim vorigen Takt
    (energy_sample_at) so alt war, dass die alte Regel dort geendet haette, und die Lesung im Band liegt.
    """
    z = stored or {}
    ruhe = lauf_gutschrift_ende(z, _number(z.get("below_baseline_since")))  # gemerktes altes Ende, sonst die laufende Ruhe
    zuletzt = _number(z.get("energy_sample_at"))
    ab = lauf_ruhe_ab(z, z.get("cycle_started_at"), ruhe, now_ts, programmzeile)
    grundlast = _number(z.get("standby_baseline_w")) or 0.0
    return (
        ruhe is not None and ab is not None and ab > ruhe and zuletzt is not None
        and power_w is not None and power_w <= grundlast + STANDBY_FLAT_BAND_W
        and _handlauf_ruhe_reicht(ruhe, zuletzt)
    )


# ======================================================================
# NACHARBEIT 15.09.2026 (Gegenpruefung an 7a8ff10): LAUFBELEG UND GUTSCHRIFTENDE
#
# ANLASS. Die Mindestdauer des 15.09. haengt bis hierher am blossen Merker, und der faellt schon bei EINER Lesung
# ueber _arm_cutoff_threshold_w (10 W). Zwei Befunde daraus: eine einzige 12-W-Lesung in den ersten Sekunden nach
# dem Einschalten laesst die Laden-Frist einen begonnenen Lauf sehen und schaltet nie wieder aus (B1); und ein
# Trockner-Drehschalter (15-17 W) sperrt Abbrechen fuer die volle Programmdauer, waehrend die Kachel GELADEN zeigt
# (B2). Die Mindestdauer braucht also einen Beleg, der ueber eine Einzellesung hinausgeht.
#
# DIE REGEL (Neufassung 16.09.2026; die Fassung des 15.09. - eine Strecke ueber dem BAND, 2 min am Stueck - ist
# unten unter WARUM NICHT MEHR abgeraeumt). Gezaehlt wird die geleistete ARBEIT seit dem Merker: lauf_arbeit_s ist
# die ZEIT, die die Maschine AB DER LAUFSCHWELLE des Moduls gezogen hat (_cycle_start_threshold_w, also
# max(Grundlast + 25, 40) W - dieselbe, die cycle_started_at setzt; keine zweite Schwelle). Jede Lesung ab der
# Laufschwelle schreibt die Zeit seit der VORIGEN ARBEITSLESUNG dazu, gedeckelt auf LAUF_ARBEIT_LUECKE_S -
# dieselbe Bauform wie der Energiezaehler (_accumulate_cycle_energy), und derselbe Grund: eine Luecke im Messwert
# darf nicht zu Arbeit werden. In Sekunden und nicht in Lesungen, damit die Regel nicht am Taktabstand haengt.
# Eine Lesung unter der Laufschwelle zaehlt nicht und LOESCHT AUCH NICHTS: die Arbeit ist nicht zusammenhaengend,
# damit eine Eroeffnung mit Pause zaehlt. Der Drehschalter des Trockners (15-17 W) liegt unter der Laufschwelle -
# er kann eine Arbeit weder beginnen noch halten, anders als unter der Bandregel des 15.09.
#
# C1 (NACHGEZOGEN 16.09.2026, Gegenpruefung an 9bbeefa): NUR ZWISCHEN ZWEI ARBEITSLESUNGEN. Bis 9bbeefa war der
# Bezugspunkt lauf_arbeit_at JEDE Lesung dieses Laufs. Damit wurde eine MESSLUECKE zu Arbeit: eine Lesung ab der
# Laufschwelle, danach die Dose unavailable (power_w None, der Takt laeuft weiter und aendert nichts), dann wieder
# eine Lesung ab der Laufschwelle - und die ganze ungemessene Spanne bis zur Deckelung, 300 s, stand als geleistete
# Arbeit in der Zeile. Das sind mehr als LAUF_WIEDER_SEKUNDEN: eine einzige Messluecke reichte, um ein fertiges
# Gutschriftende wieder aufzumachen und einen verbuchten Lauf mit dem naechsten zu verschmelzen. Gemessen hat es
# niemand - der Fall war ungepinnt (die Pruefer-Mutation "lauf_arbeit_at laeuft auch OHNE Lesung mit" ueberlebte
# 823/823). Seither ist der Bezugspunkt NUR eine Arbeitslesung (lauf_arbeit_lesung): jeder Takt ohne sie - eine
# Lesung unter der Laufschwelle ODER gar keine - loescht ihn, und die naechste Arbeitslesung faengt bei 0 s an.
# Was das an den gemessenen Zahlen aendert: NICHTS an zusammenhaengenden Stoessen (n aufeinanderfolgende
# Arbeitslesungen sind (n-1) x Taktabstand, also weiter 40 s fuer die drei Knitterschutz-Lesungen und 300 s fuer
# die 16 der WM1 vom 12.09.); wo eine Lesung unter der Laufschwelle dazwischenliegt, zaehlt der Zaehler jetzt
# weniger, und das ist die Richtung, die gewollt ist.
# WAS C1 NICHT ABDECKT: eine Luecke im TAKT statt in der Lesung. Faellt der Takt selbst aus (HA neu gestartet,
# Geraet gesperrt, FOXplugs aus) und liegt links und rechts davon eine Arbeitslesung, zaehlt die Spanne weiter mit,
# gedeckelt auf LAUF_ARBEIT_LUECKE_S. Das ist der Unterschied zur Messluecke: dort war die Maschine unbeobachtet,
# hier zog sie vor UND nach der Luecke ab der Laufschwelle. Der Deckel bleibt damit genau das, wofuer er dasteht -
# ein Riegel gegen einen langsamen Takt, nicht mehr gegen einen stummen Sensor.
# BEIDE RICHTUNGEN SIND GEFAEHRLICH (F4, nachgezogen 16.09.2026) - der Zaehler bedient zwei Fragen mit
# entgegengesetzten Fehlern, und C1 hat oben nur die eine benannt:
#   ZU VIEL ist gefaehrlich fuer den BELEG. Zaehlt der Zaehler Zeit mit, die die Maschine gar nicht gearbeitet hat
#           (die Messluecke vor C1), gilt die Mindestdauer fuer einen Lauf, den es nicht gibt: die Dose bleibt an,
#           Abbrechen ist gesperrt, die Laden-Frist schaltet nie - Befunde B1/B2 der Gegenpruefung an 7a8ff10.
#   ZU WENIG ist gefaehrlich fuer die WIEDERAUFNAHME. Erreicht ein echter Wiederanlauf LAUF_WIEDER_SEKUNDEN nicht
#           mehr, bleibt ein gemerktes Gutschriftende stehen, und EIN Lauf zerfaellt in ZWEI - zwei Lerneintraege,
#           zwei Fertigmeldungen, die erste mitten im Programm. C1 nimmt dem Zaehler genau in dieser Richtung etwas
#           weg (jede Lesung unter der Laufschwelle setzt ihn auf 0 zurueck), deshalb steht die Gegenrechnung hier:
#           gemessen am eigenen Recorder-Zug 06.-16.09.2026 braucht der kleinste echte Wiederanlauf 300 s Arbeit am
#           Stueck (WM1 12.09. 12:13:12, 16 Lesungen) - Faktor 2,5 ueber der Huerde von 120 s. Beide Richtungen
#           haben ihre eigene rote Zeile in der Suite.
# Zwei Fragen, zwei getrennte Antworten, EIN Zaehler:
#   DER BELEG             ab wann gilt die Mindestdauer. Gemessen: ab der ERSTEN Lesung ab der Laufschwelle
#                         (lauf_arbeit_s steht dann auf 0.0 - "eine Lesung, noch keine Dauer"; NULL heisst "noch
#                         keine Arbeit"). Eine Zahl gibt es hier nicht; sie waere erfunden, siehe DIE ZAHLEN.
#   LAUF_WIEDER_SEKUNDEN  ab wann macht Arbeit ein gemerktes Gutschriftende wieder auf (die Wiederaufnahme).
#                         Gemessen: 120 s. Hoeher als der Beleg, weil sie eine schon getroffene Entscheidung
#                         umstoesst - ein Knitterschutz-Stoss darf einen fertigen Lauf nicht wieder aufmachen.
# Damit der Nachlauf sich nicht aufsummiert, wischt jede Ruhe ueber CYCLE_END_HOLD_MINUTES die Arbeit, SOBALD ein
# Gutschriftende steht (also nur im Nachlauf, nie in der Eroeffnung - dort traegt sie ja den Beleg). Vor dem
# Gutschriftende ist der erreichte Beleg dadurch nicht zu verlieren: der Zaehler waechst nur.
#
# DIE ZAHLEN (gemessen 16.09.2026 am Recorder der Anlage, nur lesend; 06.09.-15.09.2026, vier Maschinen,
# Grundlasten 0,00 / 1,55 / 1,55 / 0,35 W aus der lebenden Ablage. Gefahren auf dem
# ECHTEN Takt des Moduls, DEFAULT_FOXPLUGS_INTERVAL = 20 s, in allen 20 Phasenlagen. 29 Aktivitaetsfenster, davon
# 25 echte Laeufe.)
#
#   DER BELEG = die erste Lesung. HIER TRENNT KEINE ZAHL, UND ES GIBT KEINE, DIE ES TAETE - das ist gemessen, nicht
#   geschaetzt. Gegenueber stehen sich:
#     was der Beleg TRAGEN muss: die drei Eroeffnungen mit langem Stillstand. ALLE Sekunden hier zaehlen AB DEM
#       MERKER (der ersten Lesung ab _arm_cutoff_threshold_w) - das ist der Bezugspunkt, gegen den auch die Frist
#       darunter gerechnet wird. C3, nachgemessen 16.09.2026 am Recorder: bis 9bbeefa standen hier die Sekunden ab
#       der vollen Minute 13:09:00, also um 28,4 s zu gross; der Schluss war richtig, die Zahlen waren es nicht.
#       Spuelmaschine 13.09.: Aktivitaetsfenster ab 13:09:23,3 (1,7 W), Merker 13:09:28,4 (10,4 W), und ab da
#       >= 40 W nur 16,5 s (44,7 W bei 150,3 s bis 0 W bei 166,8 s); danach 0 W, das Programm laeuft erst ab
#       1243,4 s an. WM2 12.09. 12:12:12,9 (41,2 W, 2,2 s, dann 1073 s bei 0 W) und WM2 15.09. 15:03:26,9 (40,1 W,
#       1,1 s, dann 703 s bei 0 W); dort faellt der Merker MIT der Eroeffnung zusammen, die Sekunden sind also
#       dieselben wie vorher. In der unguenstigsten Phasenlage bietet jede der drei bis zur Frist, an der die
#       alte Regel schneiden wuerde (320 s nach dem Merker), GENAU EINE Lesung ab der Laufschwelle - also 0 s Arbeit.
#     was er ABWEISEN soll: die vier Nicht-Laeufe der zehn Tage. Drei bleiben unter der Laufschwelle (16,8 / 32,8 /
#       32,6 W, sie bekommen nie einen Merker). Der vierte, Spuelmaschine 14.09. 16:41:15, zieht 40,8 W fuer 5,1 s -
#       in 5 von 20 Phasenlagen GENAU EINE Lesung ab der Laufschwelle, also ebenfalls 0 s Arbeit.
#   Kleinstes Angebot der zu tragenden Seite = groesstes Angebot der abzuweisenden Seite = eine Lesung, 0 s. Wer
#   auch nur eine zweite Lesung verlangt, verliert alle drei Eroeffnungen - aber nicht aus demselben Grund, und die
#   Zahl dafuer stand bis 9bbeefa falsch da (C3, nachgemessen 16.09.2026). Gemessen an den BUENDELN ab der
#   Laufschwelle, von Buendelbeginn zu Buendelbeginn: WM2 12.09. 1154,0 s, WM2 15.09. 788,1 s - beide weit hinter der
#   Frist von 320 s. Die Spuelmaschine dagegen hat schon nach 192,3 s ein zweites Buendel; es liegt trotzdem
#   ausserhalb der Frist (342,6 s nach dem Merker) und dauert 2,1 s, wird also in den meisten Phasenlagen gar nicht
#   abgetastet. "800 bis 1160 s" galt fuer die beiden WM2-Faelle und nie fuer die Spuelmaschine; der Schluss - eine
#   zweite Lesung ist bis zur Frist bei keiner der drei zu haben - traegt unveraendert. Das ist keine Schwaeche der
#   Zahl, sondern des Messrasters: die
#   41,2-W-Spitze der WM2 vom 12.09. IST die Eroeffnung eines echten Waschgangs, und die 40,8-W-Spitze der
#   Spuelmaschine vom 14.09. sieht im Takt genau gleich aus. Getrennt werden koennten sie erst durch das, was 11 bis
#   18 min SPAETER kommt. Entschieden nach R-VORRANG ("laeuft die Maschine, wird nie abgeschnitten", Betreiber
#   13.09.): lieber tragen. Der Schutz gegen Dauerstrom haengt dafuer nicht mehr am Beleg - siehe A1 am Dateiende
#   (laden_frist_lauf_haelt). Was der Beleg trotz der fehlenden Zahl leistet: er liegt an der LAUFSCHWELLE statt am
#   Band. Eine 12-W-Lesung (B1) und der Drehschalter mit 15-17 W (B2) erzeugen ihn nicht mehr - genau die beiden
#   Befunde, wegen derer es ihn gibt.
#
#   LAUF_WIEDER_SEKUNDEN = 120 s. Hier trennt die Zahl sauber. Gemessen wurde lauf_arbeit_s selbst, ueber alle
#   STOESSE der zehn Tage (jede Arbeit zwischen zwei Ruhen ueber CYCLE_END_HOLD_MINUTES), alle 20 Phasenlagen,
#   54 Nicht-Lauf-Stoesse gegen 540 Laufstoesse:
#     UNTERE KANTE  40 s - der groesste Stoss, der KEIN Lauf ist (Trockner 2, die Knitterschutz-Drehungen im
#                   Nachlauf des langen Laufs vom 10.09. ab 22:03:35, drei Lesungen; alle uebrigen 0 oder 20 s).
#     OBERE KANTE   300 s - der kleinste Stoss, der ein Lauf ist (WM1 12.09. 12:13:12, 16 Lesungen). Die acht
#                   kleinsten: 300, 300, 320, 320, 320, 320, 340, 340 s.
#   120 s liegt zwischen beiden: Faktor 3,0 zur unteren, 2,5 zur oberen Kante. Dazwischen liegt NICHTS - zwischen
#   40 und 300 s kommt in den zehn Tagen kein einziger Stoss vor.
#
# WARUM NICHT MEHR "Strecke ueber dem Band, 2 min am Stueck" (die Fassung des 15.09., d1915c9). Zwei Befunde der
# Gegenpruefung, beide nachgemessen:
#   - Sie verlangte 2 min UNUNTERBROCHEN. Drei der 25 echten Laeufe (SP 13.09., WM2 12.09., WM2 15.09.) eroeffnen
#     mit einem kurzen Zug und stehen dann 11 bis 18 min still; sie bekamen nie einen Beleg, fielen auf die alte
#     Regel zurueck, und die Dose ging mitten im Programm aus. Fuer etwa jeden achten Lauf nahm die Fassung also
#     genau die Entscheidung zurueck, die sie schuetzen sollte. Deshalb zaehlt die Arbeit jetzt NICHT zusammenhaengend.
#   - Sie mass ueber dem BAND (Grundlast + STANDBY_FLAT_BAND_W). Der Trockner-Drehschalter (15-17 W) liegt darueber:
#     er konnte keine Strecke beginnen, aber jede HALTEN - eine Einschaltspitze davor genuegte. Deshalb zaehlt die
#     Arbeit jetzt ueber der LAUFSCHWELLE, an der ein Halten dieselbe Huerde ist wie ein Beginnen.
#
# ZWEI SPALTEN, nicht eine: waehrend einer Wiederaufnahme laeuft die neue Arbeit, WAEHREND das alte Gutschriftende
# noch steht. Sie schliessen sich also nicht aus.
# ======================================================================
LAUF_ARBEIT_LUECKE_S = 300.0
LAUF_WIEDER_SEKUNDEN = 120.0


def lauf_beleg_erreicht(arbeit: Any) -> bool:
    """Reicht die geleistete Arbeit fuer den Laufbeleg? JEDE reicht - gemessen trennt hier keine Zahl (siehe DIE ZAHLEN)."""
    return _number(arbeit) is not None


def lauf_wiederaufnahme_erreicht(arbeit: Any) -> bool:
    """Reicht sie, um ein gemerktes Gutschriftende wieder aufzumachen? Die hoehere Huerde - sie stoesst eine Entscheidung um."""
    return (_number(arbeit) or 0.0) >= LAUF_WIEDER_SEKUNDEN


def lauf_arbeit_lesung(zeile: dict[str, Any] | None, power_w: float | None) -> bool:
    """Ist das eine ARBEITSLESUNG - eine Lesung ab der Laufschwelle (_cycle_start_threshold_w)?

    EINE Stelle fuer die Frage, die der Zaehler zweimal braucht: ob diese Lesung Arbeit ZAEHLT
    (lauf_arbeit_fortschreiben) und ob sie als Bezugspunkt fuer die naechste STEHENBLEIBT
    (lauf_arbeit_felder). Beides muss dieselbe Antwort bekommen, sonst zaehlt der Zaehler gegen
    einen Bezugspunkt, den es nach seiner eigenen Regel nicht gibt - siehe C1 am Dateiende.
    """
    if power_w is None:
        return False
    return power_w >= _cycle_start_threshold_w(_number((zeile or {}).get("standby_baseline_w")) or 0.0)


def lauf_arbeit_fortschreiben(
    zeile: dict[str, Any] | None, bisher: Any, power_w: float | None, now_ts: float
) -> float | None:
    """lauf_arbeit_s nach dieser Lesung. None heisst "noch keine Arbeit", 0.0 "eine Lesung, noch keine Dauer".

    Arbeit ist die Zeit ZWISCHEN ZWEI AUFEINANDERFOLGENDEN Arbeitslesungen (lauf_arbeit_lesung), gedeckelt auf
    LAUF_ARBEIT_LUECKE_S - dieselbe Bauform wie der Energiezaehler (_accumulate_cycle_energy), und derselbe Grund:
    eine Luecke im Messwert darf nicht zu Arbeit werden. In Sekunden statt in Lesungen, damit die Regel nicht am
    Taktabstand haengt. Liegt zwischen den beiden ein Takt OHNE Arbeitslesung - eine Lesung unter der Laufschwelle
    oder gar keine (Dose unavailable) -, ist der Bezugspunkt weg und die erste Arbeitslesung danach zaehlt 0 s
    (lauf_arbeit_felder). Sie LOESCHT AUCH NICHTS: die Arbeit ist nicht zusammenhaengend, damit eine Eroeffnung mit
    Pause zaehlt. Ohne Lesung aendert sich der Zaehler nicht. Rein.
    """
    s = _number(bisher)
    if not lauf_arbeit_lesung(zeile, power_w):
        return s
    at = _number((zeile or {}).get("lauf_arbeit_at"))
    return 0.0 if s is None else s + (min(now_ts - at, LAUF_ARBEIT_LUECKE_S) if at is not None else 0.0)


def lauf_arbeit_felder(
    zeile: dict[str, Any] | None, beginn: Any, arbeit: float | None, arbeitslesung: bool, now_ts: float
) -> dict[str, Any]:
    """Die beiden Arbeitsfelder als Paar - ohne Lauf (beginn None) beide leer.

    lauf_arbeit_at fuehrt NUR die Arbeitslesungen mit (C1, 16.09.2026): sie ist der Bezugspunkt, gegen den die
    naechste Arbeitslesung ihre Luecke misst, und der darf nur eine andere Arbeitslesung sein. Jeder Takt ohne
    Arbeitslesung loescht ihn - danach faengt die Zaehlung bei 0 s an, statt eine ungemessene Spanne mitzunehmen.
    """
    if _number(beginn) is None:
        return {"lauf_arbeit_s": None, "lauf_arbeit_at": None}
    return {"lauf_arbeit_s": arbeit, "lauf_arbeit_at": now_ts if arbeitslesung else None}


def lauf_hat_beleg(zeile: dict[str, Any] | None) -> bool:
    """Ist dieser Lauf belegt? Genug geleistete Arbeit - oder ein gemerktes Gutschriftende, das es nur nach einem gibt."""
    z = zeile or {}
    return lauf_beleg_erreicht(z.get("lauf_arbeit_s")) or _number(z.get("lauf_gutschrift_bis")) is not None


def lauf_gutschrift_ende(zeile: dict[str, Any] | None, ruhe: Any) -> Any:
    """Bis wohin der Lauf gutgeschrieben wird: das gemerkte Ende nach der alten Regel, sonst der Beginn der laufenden Ruhe."""
    bis = _number((zeile or {}).get("lauf_gutschrift_bis"))
    return bis if bis is not None else ruhe


def lauf_nach_takt(
    stored: dict[str, Any] | None,
    beginn: Any,
    ruhe: Any,
    power_w: float | None,
    now_ts: float,
    programmzeile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """lauf_arbeit_s, lauf_arbeit_at und lauf_gutschrift_bis nach einem running- oder Einlern-Takt - nur geaenderte Felder.

    beginn und ruhe sind cycle_started_at und below_baseline_since NACH diesem Takt. Ohne Lesung bleibt die ARBEIT
    stehen (und das Gutschriftende) - der Bezugspunkt lauf_arbeit_at aber NICHT: er faellt, weil ein Takt ohne
    Arbeitslesung kein Bezugspunkt sein darf (C1, Dateiende; bis zum 16.09.2026 stand hier "alles").
    Reihenfolge: Arbeit fortschreiben; ist ein Gutschriftende gemerkt und LAUF_WIEDER_SEKUNDEN erreicht (sie zaehlen
    erst ab dem Merken), faellt es (Wiederaufnahme); dann merken, wenn die Ruhe die alte Haltezeit erreicht und nur die
    Mindestdauer den Lauf haelt; und zuletzt, SOLANGE ein Gutschriftende steht, die Arbeit bei jeder Ruhe ueber der
    Haltezeit wischen - sonst summierte sich der Nachlauf Stoss fuer Stoss zur Wiederaufnahme auf.
    """
    z = stored or {}
    arbeit, bis = _number(z.get("lauf_arbeit_s")), _number(z.get("lauf_gutschrift_bis"))
    if _number(beginn) is None or _number(z.get("cycle_started_at")) is None:
        arbeit = bis = None  # kein Lauf, oder einer, der erst in diesem Takt beginnt
    if _number(beginn) is not None and power_w is not None:
        arbeit = lauf_arbeit_fortschreiben(z, arbeit, power_w, now_ts)
        if bis is not None and lauf_wiederaufnahme_erreicht(arbeit):
            bis = None
        ruhe_ts = _number(ruhe)
        if (bis is None and ruhe_ts is not None and _handlauf_ruhe_reicht(ruhe_ts, now_ts)
                and lauf_ruhe_ab({**z, "lauf_arbeit_s": arbeit, "lauf_gutschrift_bis": None}, beginn, ruhe_ts, now_ts, programmzeile) > ruhe_ts):
            bis = ruhe_ts
        if bis is not None and _handlauf_ruhe_reicht(ruhe_ts, now_ts):
            arbeit = None  # Nachlauf: jede Ruhe ueber der Haltezeit wischt die Arbeit
    neu = {**lauf_arbeit_felder(z, beginn, arbeit, lauf_arbeit_lesung(z, power_w), now_ts), "lauf_gutschrift_bis": bis}
    return {k: v for k, v in neu.items() if _number(z.get(k)) != v}


def lauf_spalten_nach_takt(stored: dict[str, Any] | None, result: dict[str, Any] | None) -> dict[str, Any]:
    """Leert Arbeit und Gutschriftende, sobald nach dem Takt kein Lauf mehr da ist - nur, was gesetzt war.

    Lauf heisst: in idle der Handlauf-Merker (dort gibt es kein Gutschriftende), in running und calibrating_learning
    cycle_started_at, sonst nichts. So erbt kein Lauf die Arbeit eines frueheren, ohne dass jeder Ausgang daran denkt.
    Seit 19.09.2026 ebenso die beiden Stossfelder (NACHLAUF_SPALTEN): ohne Lauf keine offene Auslenkung.
    """
    z = {**(stored or {}), **{k: v for k, v in (result or {}).items() if not k.startswith("_")}}
    state = z.get("state")
    beginn = z.get("handlauf_seit") if state == "idle" else z.get("cycle_started_at") if state in ("running", "calibrating_learning") else None
    if _number(beginn) is None:
        leeren: tuple[str, ...] = ("lauf_arbeit_s", "lauf_arbeit_at", "lauf_gutschrift_bis", *NACHLAUF_SPALTEN, *LAUF_BEOBACHTUNG_SPALTEN)  # Stossfelder: 19.09.2026; Beobachtung des Laufs: Regel P 27.09.2026 (Dateiende)
    else:
        leeren = ("lauf_gutschrift_bis",) if state == "idle" else ()
    return {k: None for k in leeren if not spalte_unveraendert(z.get(k), None)}


# ----------------------------------------------------------------------
# A1 (16.09.2026, Gegenpruefung an d1915c9): DIE LADEN-FRIST HAENGT NICHT AM LAUFBELEG
#
# ANLASS. Die Mindestdauer des 15.09. haelt den Handlauf-Merker ueber sein altes Ende hinaus. Weg 10 fragt nach
# diesem Merker, um in einer Laden-Wartezeit NICHT ohne Plan abzuschalten. Beides zusammen heisst: ein Beleg in
# der Wartezeit laesst die Frist nie mehr schalten - Dauerstrom (Befund B1 der Gegenpruefung an 7a8ff10). Der
# 15.09. hatte das ueber die Huerde des Belegs entschaerft; seit die Huerde gemessen bei EINER Lesung ab der
# Laufschwelle liegt (siehe DIE ZAHLEN am Dateiende), traegt sie das nicht mehr allein.
#
# DIE REGEL. In der Laden-Wartezeit zaehlt allein, ob der Merker auch OHNE die Mindestdauer noch stuende - also
# nach der Regel vor dem 15.09.: er endet CYCLE_END_HOLD_MINUTES nach dem Ruhebeginn. Die Mindestdauer kann die
# Frist damit nie aushebeln, egal wie leicht ein Beleg zustande kommt. Ueberall sonst bleibt sie unangetastet:
# laeuft die Maschine wirklich, wird sie nicht abgeschnitten (R-VORRANG).
#
# WAS DAS NICHT ABDECKT: Weg 3 (Abbruch der Wartezeit, weiter oben) fragt weiter laden_lauf_hat_begonnen, also MIT
# Mindestdauer. Dort hat gerade jemand die Bedienung angefasst; ein Aus waere der Schnitt, den R-VORRANG verbietet.
# ----------------------------------------------------------------------
def laden_frist_lauf_haelt(
    stored: dict[str, Any] | None,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    now_ts: float, programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> bool:
    """Haelt ein Lauf die Laden-Frist ab, ohne zu schalten? Der Merker nach DIESEM Takt - nach der ALTEN Regel.

    Wie laden_lauf_hat_begonnen, aber ohne die Mindestdauer: steht der Merker nur noch, WEIL die Mindestdauer ihn
    haelt (die Ruhe ist schon ueber CYCLE_END_HOLD_MINUTES), schaltet die Frist ab wie vor dem 15.09.2026.
    """
    zeile = handlauf_zeile(stored, switch_is_on, switch_confirmed_off, power_w, now_ts, programmzeile=programmzeile, profile=profile)
    return handlauf_laeuft(zeile) and not _handlauf_ruhe_reicht(_number(zeile.get("handlauf_ruhe_seit")), now_ts)


# ======================================================================
# BETREIBERENTSCHEIDUNG 16.09.2026: DIE FERTIGMELDUNG
#
# Auftrag: nach ihrem Lauf melden sich die Maschinen fertig an den Tablets und auf den Handys
# und schalten dann aus. Gewaehlt wurde der Weg ueber das Modul: FOXplugs bestimmt
# den Moment "fertig" und meldet ihn EINMAL auf dem HA-Bus; die vorhandenen Fertigmeldungen des Betreibers
# (Automationen mit tts.speak auf Lautsprechern und Push an die Handys)
# haengen sich an dieses Ereignis, statt am Strom zu raten. Die Automationen selbst macht
# die Hauptsitzung mit dem Betreiber; DIESES Modul liefert nur das Ereignis und aendert keine Automation.
#
# WARUM UEBERHAUPT. Die bestehende Erkennung raet an der Leistung: unter 3 W fuer 3 min (Waschmaschinen), unter 8 W
# fuer 5 min (Trockner). WM1 stand im Eco-Programm 38 min unter dieser Schwelle MITTEN im Lauf (washdata-Spur
# 05.06.2026, 37,8 min Ruhe) - dort meldete die Automation "fertig", waehrend die Waesche noch lief. Das Modul weiss
# es besser, weil es die Mindestdauer des GEWAEHLTEN Programms kennt (Betreiberentscheidung 15.09.2026) und einen Lauf
# erst mit seiner Gutschrift beendet. Die Spuelmaschine, die bis heute gar keine Fertigmeldung hat, ist dabei kein
# Sonderfall - sie durchlaeuft dieselben Enden wie die drei anderen.
#
# DAS EREIGNIS: foxcore_foxplugs_fertig (EREIGNIS_FOXPLUGS_FERTIG), Modulstil wie foxcore_wallbox_authorize.
# WAS ES FUEHRT (event.data), und WAS JEDES FELD HEISST:
#   device_key      die Dose als Schluessel der Ablage (die entity_id der Dose, etwa switch.beispiel_dose).
#   name            der Anzeigename aus foxplugs_devices. Fehlt er, steht der device_key da - nie None.
#   profile         washer / dishwasher / dryer - die Rolle, nicht das Geraet.
#   programm_id     die GUELTIGE Wahl zum Laufende (gewaehltes_programm, sp-05 ...) oder None. Ein Handlauf ohne Wahl
#                   meldet also mit None, und das ist eine Aussage: es wurde nichts gelernt.
#   programm_name   ihr Anzeigename aus der Programmliste ("1h 65", Stufe 4) oder None. Fuer die Ansage, nicht zum Rechnen -
#                   die Kennung ist die Adresse (programm_id_fuer).
#   dauer_min       die GUTGESCHRIEBENE Dauer in Minuten, eine Nachkommastelle: last_cycle_duration_s/60 bzw. im
#                   Handlauf Ruhebeginn minus Merker. NICHT die Zeit bis zur Erkennung und NICHT die Programmdauer.
#   kwh             die Energie dieses Laufs (_lauf_kwh) oder None.
#   spitze_w        seine hoechste Leistung (_lauf_spitze_w) oder None.
#   beendet_um      ISO mit Zeitzone, UTC - der Zeitpunkt der letzten Aktivitaet, zu dem gutgeschrieben wurde. Das ist
#                   frueher als der Augenblick der Meldung, um bis zu CYCLE_END_HOLD_MINUTES plus die Mindestdauer.
#   lauf_art        automatik / termin / jetzt / hand / lernlauf - die einzige Stelle, an der das Wort entsteht, ist
#                   fertig_lauf_art; die fuenf sind dort aufgezaehlt und in den Zusicherungen alle gefahren.
#   dose_aus        True, wenn FOXplugs in DIESEM Takt wirklich ausgeschaltet hat. Im Trockenlauf und bei einer Dose,
#                   die schon von Hand aus war, steht False - das Feld beschreibt die Tat, nicht die Absicht.
#
# DER WEG (S2): die reinen Funktionen entscheiden, der Tick feuert. fertigmeldung_nach_takt haengt das fertige Paket
# als "_fertig" an das Ergebnis - dieselbe Bauform wie "_dispatch", "_program_credit" und "_failed_start". Gefeuert
# wird es in _tick_locked, an derselben Stelle, an der auch _dispatch faehrt, und zwar NACH store.set_device_state:
# haette der Schreibvorgang geworfen, saehe der naechste Takt denselben Lauf noch einmal, und die Meldung waere
# doppelt. hass.bus.fire und nicht async_fire - _tick_locked laeuft im Executor (async_add_executor_job), genau wie
# das hass.services.call daneben; async_fire gehoert auf den Event Loop.
#
# GENAU EINMAL JE LAUF (S3). Das Ereignis haengt an einem UEBERGANG, nie an einem Zustand: an
# last_cycle_duration_s IM ERGEBNIS dieses Takts (running und Einlernen) bzw. am Merker, der in DIESEM Takt endet
# (Handlauf). Beides steht nur in dem einen Takt in result und wird danach nie wieder erzeugt:
#   - nicht zweimal im selben Takt: es gibt einen Schluessel "_fertig", und die beiden Wege schliessen sich aus
#     (in idle gibt es keine Gutschrift, in running/Einlernen fuehrt handlauf_nach_takt keinen Merker).
#   - nicht im naechsten Takt: dort ist cycle_started_at bzw. der Merker leer.
#   - nicht nach einem Neustart: die Ablage traegt den Zustand NACH dem Laufende (idle, keine Zaehler). Ein Neustart
#     kann also keinen Uebergang wiederholen, den es vor ihm gab - er sieht nur das Ergebnis.
#   - keine Pause: haelt die Mindestdauer den Lauf (Betreiberentscheidung 15.09.), gibt es weder Gutschrift noch
#     Merkerende, also auch kein Ereignis (S5). Die Meldung kommt mit dem echten Ende.
#
# ABBRUCH MELDET NICHT, und die Regel dafuer ist EINE: das Ereignis haengt an der GUTSCHRIFT. Gemeldet wird genau,
# was das Modul als vollstaendigen Lauf verbucht.
#   - Abbrechen waehrend eines Laufs: der Takt schaltet nicht (abbrechen_nach_takt, R-VORRANG). Geht die Dose danach
#     aus, waehrend die Maschine noch zieht, ist below_baseline_since leer, _switch_off_cycle_credit gibt None - kein
#     Lernwert, keine Gutschrift, kein Ereignis.
#   - Dose von Hand aus MITTEN im Lauf: derselbe Weg, dasselbe Ergebnis - kein Ereignis.
#   - Dose von Hand aus, NACHDEM die Leistung schon im Band lag: hier meldet es. Begruendung: das Modul verbucht
#     diesen Lauf (_switch_off_cycle_credit rechnet below_since - cycle_started_at, der Lernwert entsteht, die
#     Programmzeile bekommt ihre Gutschrift). Der Lauf WAR fertig; das Ausschalten ist die Bestaetigung, nicht der
#     Abbruch. Eine Meldung zu unterdruecken, die das Modul im selben Atemzug als Lauf lernt, waeren zwei Wahrheiten
#     ueber denselben Lauf. Gepinnt, beide Haelften.
#   - zu kurz (zyklus_zu_kurz, unter MIN_CREDITED_CYCLE_MINUTES): keine Gutschrift, kein Ereignis. Dieselbe Grenze wie
#     ueberall sonst - ein einzelner Stoss ab 10 W setzt den Handlauf-Merker (DIE ZAHLEN), und ohne diesen Riegel
#     meldete er 5 min spaeter "fertig". Genau der Geraeuschmacher, den S5 ausschliesst.
#
# WAS DIE EMPFAENGER NICHT ERWARTEN DUERFEN (S6, Geltungsbereich):
#   - KEINE Punktlandung auf dem Programmende. beendet_um ist die letzte Aktivitaet; gefeuert wird
#     CYCLE_END_HOLD_MINUTES (5 min) spaeter, mit gueltiger Wahl zusaetzlich erst nach Laufbeginn + Programmdauer.
#     Eine Automation, die weiterhin am STROM triggert, meldet also frueher - sie meldet nur oefter falsch.
#   - KEIN Ersatz fuer die Stromregel bei jeder Maschine: dieses Ereignis kommt nur, solange FOXplugs aktiv ist, das
#     Geraet freigegeben ist. Ist FOXplugs
#     aus, kommt gar nichts.
#   - KEIN kwh und KEIN spitze_w im Handlauf und im Lernlauf: die Energie zaehlt nur der running-Zweig
#     (_accumulate_cycle_energy). Beide Felder stehen dann auf None, und None heisst "nicht gemessen", nicht "null".
#   - KEINE Meldung, wenn ein HANDLAUF mit der Dose beendet wird: der Merker ist reines Gedaechtnis, sein Ende bei
#     bestaetigtem Aus ist von einem Abbruch nicht zu trennen (es gibt dort keine Gutschrift, an der man es sehen
#     koennte). Wer am Ende eines Handlaufs die Dose zieht, bekommt keine Ansage. Bewusst getragen.
#   - KEIN Riegel gegen eine falsch einsortierte Programmwahl: programm_id/programm_name sind die WAHL, nicht das,
#     was an der Maschine eingestellt war (Geltungsbereich der Betreiberentscheidung 15.09.).
#   - OHNE gueltige Wahl gilt weiter die alte Regel, und die ZERSCHNEIDET lange Programme: gemessen am WM1-Eco mit
#     38 min Pause (washdata-Spur) meldet dasselbe Band ohne Wahl ZWEI Laeufe (90,0 und 52,0 min) statt eines ueber
#     180,0 min. Wer die Fertigmeldung will, waehlt das Programm - das ist keine Schwaeche des Ereignisses, sondern
#     genau die Luecke, wegen der es die Mindestdauer des 15.09. gibt. Gepinnt, beide Seiten.
#   - KEINE Reihenfolgezusage gegenueber dem Schaltbefehl: gefeuert wird nach dem Ausschalten und nach dem Schreiben
#     der Zeile. Eine Automation, die auf das Ereignis hin die Dose abfragt, sieht sie schon aus.
#   - dauer_min ist die gutgeschriebene Dauer des LAUFS, nicht die Belegungszeit der Maschine: der Anlauf vor der
#     Laufschwelle (Spuelmaschine 2,4 bis 3,4 min) und der Nachlauf zaehlen nicht mit.
# ======================================================================
EREIGNIS_FOXPLUGS_FERTIG = "foxcore_foxplugs_fertig"


def fertig_lauf_art(zeile: dict[str, Any] | None, state: str) -> str:
    """Woher der Lauf kam, der gerade endet - eines von fuenf Woertern: automatik, termin, jetzt, hand, lernlauf.

    KEINE Konstante daneben. Eine Liste der fuenf Woerter haette im Modul keinen Abnehmer (der Riegel #10-1d in
    tests/test_foxdure_control.py faengt genau das), und die Zusage waere schwaecher als die hier: das Wort entsteht
    an EINER Stelle, und die Zusicherungen fahren alle vier Wege und sehen alle fuenf Woerter wirklich entstehen.

    Der Zustand VOR dem Takt sagt den Weg: calibrating_learning ist ein Lernlauf, idle ein Handlauf (dort hat
    FOXplugs nie geschaltet), alles andere ist ein FOXplugs-Lauf. Welcher, steht in betriebsart - sie lebt genau
    solange wie ihr Auftrag (betriebsart_nach_takt) und wird erst NACH _step_device geleert, ist hier also noch da.
    Ohne Betriebsart bleibt "automatik": ein Lauf in running, den kein Dienstbefehl benannt hat (alte Uebersteuerung
    ueber das Dashboard, Zeile von vor Baustufe 1), ist fuer den Empfaenger nichts anderes als ein geplanter.
    """
    if state == "calibrating_learning":
        return "lernlauf"
    if state == "idle":
        return "hand"
    art = str((zeile or {}).get("betriebsart") or "")
    return art if art in ("automatik", "termin", "jetzt") else "automatik"


def fertig_handlauf_endet(stored: dict[str, Any] | None, result: dict[str, Any] | None, switch_confirmed_off: bool) -> bool:
    """Endet in DIESEM Takt ein Handlauf-Merker, WEIL der Lauf fertig ist?

    Drei Dinge muessen zusammenkommen, und jedes davon trennt einen anderen Fall ab:
    das Geraet bleibt in idle (sonst hat handlauf_nach_takt den Merker beim VERLASSEN von idle geleert - Laden-Schnitt,
    "Jetzt", Trockner nach running), die Dose meldet nicht bestaetigt aus (dann loescht handlauf_fortschreiben den
    Merker, ohne dass er fertig geworden waere), und der Merker stand vorher und steht danach nicht mehr.
    """
    z, r = stored or {}, result or {}
    if str(z.get("state") or "") != "idle" or r.get("state") != "idle" or switch_confirmed_off:
        return False
    return _number(z.get("handlauf_seit")) is not None and "handlauf_seit" in r and r.get("handlauf_seit") is None


def handlauf_gutschrift(stored: dict[str, Any] | None, result: dict[str, Any] | None, switch_confirmed_off: bool) -> dict[str, Any]:
    """Die Gutschriftfelder eines Handlaufs, der in DIESEM Takt fertig geworden ist - oder {}. Rein.

    Der VIERTE Schreiber von last_cycle_duration_s (A, 23.09.2026; auch ein mit "jetzt"
    gestarteter Lauf wird gewertet). Er entscheidet NICHTS weiter: alles
    Uebrige - Programmgutschrift, runs_without_program, das Leeren der Wahl - macht der Block "Umbau Stufe 2" in
    _step_device, der sich an genau diesen Schluessel haengt.

    Aufgehaengt an fertig_handlauf_endet, DERSELBEN Funktion, an der die Fertigmeldung schon haengt. Kein zweiter
    Detektor: sie verlangt idle vorher UND nachher, die Dose nicht bestaetigt aus, und den Merker vorher gesetzt und
    nachher weg. Damit erbt A den Knitterschutz (nachlauf_ruhe / nachlauf_ende_erlaubt), ohne ihn nachzubauen.

    Beginn und Ende kommen aus STORED, nicht aus result: im Gutschrifttakt steht dort schon None.

    ZWEI HUERDEN, und beide sind der Trockner-Riegel (gemessen, siehe DER HANDLAUF WIRD GEWERTET am Dateiende):
      lauf_hat_beleg   ohne Arbeit ab der Laufschwelle ist eine Strecke kein Lauf.
      zyklus_zu_kurz   ein Merker unter MIN_CREDITED_CYCLE_MINUTES wird GAR NICHT gemeldet - nicht gutgeschrieben,
                       nicht als discarded_short_cycles gezaehlt und er leert die Programmwahl nicht. Im Nachlauf des
                       Trockners zerfaellt der Merker in 3 bis 8 Merker je Trocknung (19.09.2026, B5); jeder davon ist
                       ein Knitterschutz-Stoss und kein Programm. Dieselbe Grenze zieht schon heute
                       fertigmeldung_nach_takt im Handlauf-Zweig, und die Suite pinnt an denselben sieben Spuren
                       "genau EINE Fertigmeldung je Lauf" - A feuert also genau dort, wo heute die Fertigmeldung
                       feuert, und nirgends sonst.
    """
    z, r = stored or {}, result or {}
    if not fertig_handlauf_endet(z, r, switch_confirmed_off):
        return {}
    beginn, ende = _number(z.get("handlauf_seit")), _number(z.get("handlauf_ruhe_seit"))
    if beginn is None or ende is None or ende <= beginn or not lauf_hat_beleg(z) or zyklus_zu_kurz(ende - beginn):
        return {}
    return {"last_cycle_started_at": beginn, "last_cycle_ended_at": ende, "last_cycle_duration_s": ende - beginn}


def handlauf_wahl_verbraucht(
    stored: dict[str, Any] | None, result: dict[str, Any] | None, switch_confirmed_off: bool,
    now_ts: float, programmzeile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Die Programmwahl leeren, weil ein ECHTER Handlauf sie verbraucht hat, ohne gutgeschrieben zu werden - oder {}.

    A3b (Nacharbeit 23.09.2026, Gegenpruefung). handlauf_gutschrift meldet einen Merker unter
    MIN_CREDITED_CYCLE_MINUTES gar nicht; damit leert auch niemand die Wahl, und sie steht bis zum Verfall
    (PROGRAM_SELECTION_TTL_HOURS) weiter da. Der NAECHSTE Handlauf - auch ein ganz anderes Programm - wird dann auf
    sie gebucht: falsche Dauer, falsche Energie, falsche Spitze in der falschen Programmzeile. Der Block "Umbau
    Stufe 2" begruendet zwei Bloecke weiter oben genau das Gegenteil ("Die Wahl beschreibt EINEN Lauf").

    ZWEI HUERDEN, und beide sind gemessen:
      lauf_hat_beleg   ohne Arbeit ab der Laufschwelle war kein Lauf da. Das trennt die Elektronik des gerade
                       eingeschalteten Geraets ab, die den Merker setzt, ohne dass jemand gestartet hat: gemessen
                       liegen die ersten Lesungen nach dem Einschalten bei 10,8 bis 23,0 W (Spuelmaschine 16,4, WM1
                       10,8, WM2 23,0, TR2 15,8) - ueber der Merkerschwelle, unter der Laufschwelle (40 W).
      eigene Dauer     der Merker muss die Dauer erreicht haben, die das GEWAEHLTE Programm selbst nennt
                       (programm_eigene_dauer_min). Das ist die Trennlinie zwischen "dieses kurze Programm ist
                       gelaufen" und "die Maschine hat gezuckt", und sie zieht sie ohne eine neue Zahl:
                         - ein Kurzprogramm, das fertig ist: wm2-07 "Super 15/30" mit 8 min Lernzeile und 8 min
                           Merker - die Wahl ist verbraucht, sonst erbt sie der naechste Lauf.
                         - der Fall des Betreibers vom 15.09.2026 (sp-05, 2000 W fuer 2,5 min, dann Ruhe): 2,7 min
                           gegen 61,07 min Programmdauer - die Wahl bleibt, die Maschine hat nur gezuckt, und die
                           Kachel zeigt weiter GELADEN.
                         - der Knitterschutz des Trockners, ohne eine Regel ueber den Trockner: die 31 Nachlauf-
                           Merker der sieben echten Spuren dauern 0,20 bis 4,15 min, tr2-07 nennt 59,98 min
                           (Faktor 14) und das kuerzeste Programm des Geraets 10 min (Faktor 2,4). Keine einzige
                           Loeschung, wo heute 0 stehen.
                       Ohne eigene Dauer (Programm ohne Nenndauer und ohne Lernzeile) bleibt die Wahl stehen -
                       benannt, nicht geheilt: der erste Lauf eines Kurzprogramms kann noch vererben.

    Gezaehlt wird dabei NICHT (kein discarded_short_cycles): das bliebe der Knitterschutz-Zaehler des Trockners,
    den A3 ausdruecklich nicht fuellt. Sichtbar wird der Fall trotzdem - der naechste Lauf ohne Wahl zaehlt als
    runs_without_program, und "ein fehlender Lauf ist sichtbar, ein falsch einsortierter nicht".
    """
    z, r = stored or {}, result or {}
    if not fertig_handlauf_endet(z, r, switch_confirmed_off) or not lauf_hat_beleg(z):
        return {}
    if not (z.get("selected_program_id") or None):
        return {}
    beginn, ende = _number(z.get("handlauf_seit")), _number(z.get("handlauf_ruhe_seit"))
    dauer_min = programm_eigene_dauer_min(z, now_ts, programmzeile)
    if beginn is None or ende is None or dauer_min is None or ende - beginn < dauer_min * 60.0:
        return {}
    return {"selected_program_id": None, "selected_program_at": None}


# A2 (Nacharbeit 23.09.2026): wie alt die Ruhe bei der Gutschrift sein muss, damit FOXplugs die Dose eines
# HANDlaufs abschaltet. KEINE neue Zahl - die Haltezeit des Laufendes, zweimal. Der Grund fuer die Verdoppelung ist
# die Unwucht zwischen Melden und Schalten: eine Fertigmeldung 65 s zu frueh kostet nichts, ein Aus 65 s zu frueh
# kostet eine Waesche. Wirkung, gemessen: mit der einfachen Haltezeit schaltete A2 ueberall dort, wo die Ruhe genau
# mit ihr alt wurde - also genau dort, wo die Mindestdauer den Lauf NICHT mehr hielt und das Merkerende die knappste
# Lesart ist. Die Marge entsteht von selbst, wenn die Mindestdauer traegt (Ruhe beim Ende = Programmdauer -
# Laufdauer + 5 min), und fehlt genau dann, wenn sie nicht traegt.
HANDLAUF_AUS_RUHE_MINUTEN = 2.0 * CYCLE_END_HOLD_MINUTES


# Die Gruende von befehle_erlaubt["programm_waehlen"], die nur das SETZEN einer Wahl verbieten. Das Loeschen
# etikettiert nichts - es nimmt ein Etikett weg - und bleibt darum erlaubt (Nacharbeit 23.09.2026).
WAHL_GRUENDE_NUR_SETZEN = ("laeuft", "handlauf")


def wahl_etikettiert_lauf(zeile: dict[str, Any] | None) -> str | None:
    """Wuerde eine Programmwahl JETZT einen schon laufenden Lauf nachtraeglich etikettieren? Der Grund, oder None.

    EINE Stelle fuer beide Dienstwege (Nacharbeit 23.09.2026): befehle_erlaubt stellt die Lage damit, und
    set_foxplugs_program - der befehle_erlaubt nicht fragen kann - dieselbe Frage. Vorher standen hier zwei
    Fassungen, und sie waren verschieden.

    "laeuft"   FOXplugs hat den Lauf selbst gestartet.
    "handlauf" DER MERKER STEHT (handlauf_laeuft), und zwar AUSSERHALB einer Laden-Wartezeit. Das "ausserhalb"
               (arm_requested_at) ist gemessen: in der Wartezeit ist der Merker in der Regel die Elektronik des
               gerade eingeschalteten Geraets, die Lage endet binnen zwei Takten (40 s), und ein Lauf, der dort
               wirklich anfaengt, wird armed - ein FOXplugs-Lauf, der diesen Gutschriftpfad gar nicht erreicht.
               Ohne das "ausserhalb" verlor der Ein-Tipp "Jetzt MIT anderem Programm" in der Wartezeit seine
               Uebernahme (:2325ff sagt sie ausdruecklich zu), weil der Dienst die Wahl vor dem Befehl prueft.

    DIE FRAGE HAENGT AM MERKER, NICHT AM PROFIL (24.09.2026, Befund der Schlusspruefung - selbst nachgemessen). Bis
    hierher fragte sie laden_sperrgrund, und das nimmt PROFILE_RUNS_IMMEDIATELY aus ("Laden" hat am Trockner keine
    Wartezeit). Damit fiel der Trockner - und nur er - durch die Klammer: eine NEUE Wahl mitten in einem 40-min-
    Handlauf wurde auf BEIDEN Dienstwegen angenommen, der GANZE Lauf auf das zuletzt genannte Programm gelernt
    (41,0 min und 1,334 kWh auf tr2-05 "Zeitprogramm 10", Nenndauer 10 min, statt auf tr2-07), und A2 fiel dabei
    mit aus (ohne Umschalten turn_off bei 56:00, mit Umschalten kein Schaltbefehl - die kuerzere Programmdauer
    verschiebt lauf_ruhe_ab). Der Gegenstand der Frage ist der GUTSCHRIFTPFAD, und der haengt am Merker: an
    fertig_handlauf_endet, derselben Bedingung, an der handlauf_gutschrift haengt - und an derselben Frage, die
    befehl_felder schon stellt (dort gibt die Wahl keinen Strom, solange ein Merker steht). "Laden" ist eine andere
    Frage; sie darf diese nicht mehr beantworten. Deshalb hat diese Funktion kein Profil-Argument mehr: eine
    profilabhaengige Antwort ist hier nicht mehr AUSDRUECKBAR (Betreiberregel 18.09.2026 "nicht geraetespezifisch
    bauen").

    Das LOESCHEN einer Wahl faellt nicht darunter - es etikettiert nichts. Die Dienste nehmen es deshalb auch dann
    an, wenn diese Funktion einen Grund nennt. Und ohne Merker ist die Wahl unveraendert erlaubt - B2 (am Trockner
    gibt sie Strom wie "Jetzt") wirkt weiter, sobald NICHTS laeuft, und die Wahl der naechsten Ladung ist wieder
    moeglich, sobald der Merker gestorben ist.

    WAS DAS NICHT ABDECKT: die LAGE fuehrt ihre Stufe weiter profilabhaengig (geraetelage fragt laden_sperrgrund),
    am Trockner zeigt die Kachel im Handlauf also "bereit", waehrend der Knopf mit "laeuft von Hand" ablehnt. Das
    ist eine lesbare Unstimmigkeit und steht hier absichtlich nicht mit drin: die Stufe traegt Restzeit, Fortschritt,
    Betriebsart und den Grund von "Jetzt" - sie zu verschieben ist eine eigene Entscheidung, keine Nacharbeit an
    dieser Klammer. Ebenso nicht abgedeckt: ein Nachlauf-Merker (Knitterschutz, gemessen 0,20 bis 4,15 min) ist
    ebenfalls ein Merker und lehnt die Wahl fuer die naechste Ladung so lange ab. Das ist die vorsichtige Richtung -
    wie lang ein gerade begonnener Merker wird, ist im Augenblick der Wahl nicht messbar - und das Loeschen bleibt
    jederzeit moeglich.
    """
    z = zeile or {}
    state = str(z.get("state") or "")
    if state == "running":
        return "laeuft"
    if state == "idle" and _number(z.get("arm_requested_at")) is None and handlauf_laeuft(z):
        return "handlauf"
    return None


# Die drei Spalten, die _accumulate_cycle_energy im Handlauf fuellt und _credit_cycle_energy nach einer Gutschrift leert.
HANDLAUF_ENERGIE_SPALTEN = ("cycle_energy_wh", "energy_sample_at", "cycle_peak_power_w")


def handlauf_energie_leeren(stored: dict[str, Any] | None, result: dict[str, Any] | None) -> dict[str, Any]:
    """Die drei Energiespalten auf None, wenn ein Merker in DIESEM Takt gestorben ist - nur, was gesetzt war.

    Stirbt der Merker OHNE Gutschrift (Dose bestaetigt aus, zu kurz, ohne Beleg, oder idle verlassen), leckt sonst
    ein Zaehlerstand in den naechsten Lauf: _accumulate_cycle_energy setzt seinen Nullpunkt im Handlauf am Anker
    (handlauf_seit), und der naechste Handlauf hat einen anderen. Nach einer Gutschrift leert _credit_cycle_energy
    sie selbst - deshalb steht dieser Aufruf im ANDEREN Zweig.

    Der Merker muss VORHER gestanden haben. Sonst raeumte diese Funktion Spalten weg, die sie nicht gefuellt hat:
    bis Stufe 3b gab es idle auch fuer Ladegeraet und Pumpe (eigene Zweige, kein Merker), und Spalten, die eine
    andere Stelle gefuellt hat, gehoeren dieser Funktion nicht.
    NICHT in lauf_spalten_nach_takt: die Liste dort gilt fuer jeden Zustand, und in running zaehlt der Zaehler
    schon VOR cycle_started_at (Anlauf).
    """
    z = {**(stored or {}), **{k: v for k, v in (result or {}).items() if not k.startswith("_")}}
    if _number((stored or {}).get("handlauf_seit")) is None or _number(z.get("handlauf_seit")) is not None:
        return {}
    return {k: None for k in HANDLAUF_ENERGIE_SPALTEN if _number(z.get(k)) is not None}


def handlauf_aus_nach_gutschrift(
    stored: dict[str, Any] | None, result: dict[str, Any] | None, power_w: float | None,
    now_ts: float, programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> bool:
    """Schaltet FOXplugs die Dose nach einem GEWERTETEN Handlauf ab? (A2, Betreiberentscheidung 23.09.2026.)

    "Gewertet" heisst VIER Dinge, und die mittleren ZWEI kamen in der Nacharbeit dazu (Gegenpruefung, unten unter
    NACHARBEIT ZUR GEGENPRUEFUNG DER BEDIENUNG):
      _program_credit    der Handlauf hat eine Programmgutschrift bekommen, es lag also eine gueltige Wahl vor.
      eigene Dauer       programm_eigene_dauer_min ist bekannt: DIESES Programm nennt selbst eine Dauer (Nenndauer
                         oder gelernte Programmzeile). Ausdruecklich OHNE die Geraetedauer, die lauf_ruhe_ab
                         ersatzweise nimmt - die haelt den Merker vorsichtig laenger, ist aber kein Beleg ueber
                         dieses Programm (programm_eigene_dauer_min, Begruendung dort).
      RUHE MIT MARGE     die Ruhe muss bei der Gutschrift schon HANDLAUF_AUS_RUHE_MINUTEN alt sein, nicht bloss die
                         Haltezeit. Das ist die eigentliche Reparatur: endet der Merker
                         genau mit der Haltezeit, ist die Ruhe erst 5 min alt - dann hat die Mindestdauer den Lauf
                         NICHT mehr gehalten, das Ende ist die knappste Lesart, und ein Aus dort kann eine
                         Innenpause abschneiden. Hielt die Mindestdauer ihn dagegen, ist die Ruhe beim Ende
                         Programmdauer - Laufdauer + 5 min alt, und das ist genau die Marge, die fehlte.
      Lesung im Band     die Lesung DIESES Takts. Der Merker endet ohnehin nur auf eine Lesung im Band
                         (handlauf_fortschreiben, nachlauf_ende_erlaubt) - die Bedingung schreibt fest, was der
                         Grund fuer das Aus ist, statt sie aus einer anderen Funktion zu erben.
    Ohne Wahl wird nichts gelernt und nichts geschaltet; auch das ist der R-VORRANG: nur mit gueltiger Wahl haelt
    lauf_ruhe_ab den Merker ueber die Programmdauer, und genau das hielt am 23.09.2026 die Dose der WM2 an, als
    83 s nach dem Ende der ALTEN Ruheregel eine zweite Ladung anlief (Messung am Dateiende).
    """
    if (result or {}).get("_program_credit") is None:
        return False
    if programm_eigene_dauer_min(stored, now_ts, programmzeile) is None:
        return False
    ruhe_beginn = _number((result or {}).get("last_cycle_ended_at"))
    gesehen = _number((stored or {}).get("lauf_gesehen_at"))  # 30.10.2026 Nachpruefung N2: die Luecke DIESES Takts wie in lauf_beobachtung
    knitter = {**(stored or {}), "lauf_letzte_w": power_w, **({"luecke_zuletzt_at": now_ts} if gesehen is not None and now_ts - gesehen > ENDE_LUECKE_KURZ_S else {})}
    if ruhe_beginn is None or ((now_ts - ruhe_beginn) / 60.0 < HANDLAUF_AUS_RUHE_MINUTEN and ende_regel(stored, now_ts, programmzeile)["regel"] != "gemessen" and not (selbstaus_liest_aus(stored, power_w, profile) and not zeichen_luecke_sperrt(stored, ruhe_beginn)) and not ende_knitterschutz(knitter, ruhe_beginn, now_ts, profile=profile)):  # Regel P 27.09.2026: gemessen gilt E1 (Dateiende); 24.10.2026: ein selbstabschaltendes Geraet, das AUS liest, braucht keine Marge - ausser eine Luecke nach der letzten Arbeit sperrt das Zeichen (Block 24.10. bei ende_zeichen_kaltstart_boden_min, Regel 3; Nachpruefung N2); 30.10.2026 Nacharbeit E2: ebenso nach dem Knitterschutz-Zeichen (Block KNITTERSCHUTZ-ZEICHEN, K3)
        return False
    grundlast = _number((stored or {}).get("standby_baseline_w")) or 0.0
    return power_w is not None and power_w <= grundlast + STANDBY_FLAT_BAND_W


def fertigmeldung_nach_takt(
    stored: dict[str, Any] | None,
    result: dict[str, Any] | None,
    profile: str,
    switch_confirmed_off: bool,
    now_ts: float,
) -> dict[str, Any]:
    """Das Paket "_fertig" nach diesem Takt, oder {}. Rein - sie feuert nichts, sie sagt nur, WAS zu melden ist.

    Zwei Wege, und sie schliessen sich aus: die Gutschrift (running und Einlernen, erkennbar an
    last_cycle_duration_s IM Ergebnis - dieselbe Naht, an der schon _program_credit haengt) und das Ende des
    Handlauf-Merkers in idle. Ein Lauf unter MIN_CREDITED_CYCLE_MINUTES meldet auf beiden Wegen nicht.
    """
    z, r = stored or {}, result or {}
    if "last_cycle_duration_s" in r:
        dauer_s, ende = _number(r.get("last_cycle_duration_s")), _number(r.get("last_cycle_ended_at"))
        kwh, spitze = r.get("_lauf_kwh"), r.get("_lauf_spitze_w")
    elif fertig_handlauf_endet(z, r, switch_confirmed_off):
        beginn, ende = _number(z.get("handlauf_seit")), _number(z.get("handlauf_ruhe_seit"))
        dauer_s = None if (beginn is None or ende is None) else ende - beginn
        kwh = spitze = None
    else:
        return {}
    if dauer_s is None or ende is None or zyklus_zu_kurz(dauer_s):
        return {}
    return {"_fertig": {
        "profile": profile,
        "programm_id": gewaehltes_programm(z, now_ts),
        "dauer_min": round(dauer_s / 60.0, 1),
        "kwh": _number(kwh),
        "spitze_w": None if _number(spitze) is None else round(float(spitze), 1),
        "beendet_um": _als_iso(ende),
        "lauf_art": fertig_lauf_art(z, str(z.get("state") or "")),
    }}


def programm_name_fuer(device_key: str, programm_id: Any) -> str | None:
    """Der Anzeigename zu einer Programmkennung, oder None. Die Umkehrung von programm_id_fuer, nur ueber die KENNUNG.

    Bewusst nicht ueber den Namen: hier ist die Kennung die Adresse, und ein Geraet ohne diese Kennung hat keinen
    Namen dafuer - auch dann nicht, wenn ein anderes Geraet ein Programm gleichen Namens fuehrt.
    """
    if not programm_id:
        return None
    for zeile in programmliste(device_key):  # Stufe 4: Laufzeitliste
        if zeile["device_key"] == device_key and zeile["id"] == programm_id:
            return str(zeile["name"])
    return None


def fertigmeldung_daten(
    fertig: dict[str, Any] | None, device: dict[str, Any], device_key: str, dispatch: str | None, dry_run: bool
) -> dict[str, Any] | None:
    """Die event.data der Fertigmeldung, oder None. Rein - der Gegenstand der Zusicherungen.

    Was der Schritt nicht wissen kann, kommt hier dazu: Geraetename und device_key (die reine Funktion kennt nur das
    Profil - dieselbe Arbeitsteilung wie bei _failed_start), der Programmname aus dem Stamm, und ob in DIESEM Takt
    wirklich ausgeschaltet wurde. Das Letzte steht erst hier fest: _dispatch ist bis zum Ende von _bedienschritt
    offen (Sperre, Abbrechen), und im Trockenlauf faehrt es gar nicht.
    """
    if not fertig:
        return None
    return {
        "device_key": device_key,
        "name": str(device.get("name") or device_key),
        **fertig,
        "programm_name": programm_name_fuer(device_key, fertig.get("programm_id")),
        "dose_aus": dispatch == "turn_off" and not dry_run,
    }


def fertigmeldung_feuern(
    hass: Any,
    fertig: dict[str, Any] | None,
    device: dict[str, Any],
    device_key: str,
    dispatch: str | None,
    dry_run: bool,
) -> dict[str, Any] | None:
    """Die Fertigmeldung auf den HA-Bus, genau einmal - neben ende_erkannt_melden (1a, 27.09.2026) die einzige Stelle, die einen Bus anfasst.

    hass.bus.fire und nicht async_fire: der Aufrufer ist _tick_locked im Executor (siehe Kommentarblock oben).
    Gibt die gefeuerten Daten zurueck, damit ein Pruefstand sie ohne Bus lesen kann.
    """
    daten = fertigmeldung_daten(fertig, device, device_key, dispatch, dry_run)
    if daten is None:
        return None
    hass.bus.fire(EREIGNIS_FOXPLUGS_FERTIG, daten)
    _LOGGER.info(
        "FOXplugs: %s ist fertig - %s, %.1f min, %s (%s)",
        daten["name"], daten.get("programm_name") or "ohne Programmwahl", daten["dauer_min"],
        "Dose aus" if daten["dose_aus"] else "Dose nicht geschaltet", daten["lauf_art"],
    )
    return daten


def fertigmeldung_melden(
    hass: Any,
    fertig: dict[str, Any] | None,
    device: dict[str, Any],
    device_key: str,
    dispatch: str | None,
    dry_run: bool,
) -> dict[str, Any] | None:
    """fertigmeldung_feuern, ohne die uebrigen Geraete dieses Takts mitzunehmen (F6, 16.09.2026).

    Bis D (16.09.2026) gab es um die Geraeteschleife in _tick_locked kein try/except: warf hass.bus.fire - ein Listener
    des Betreibers, ein nicht serialisierbares Feld -, blieben die Geraete NACH diesem ungetaktet. Seit D faengt die
    Schleife jeden Fehler je Geraet (geraet_fehler_melden, Dateiende). Diese Schicht bleibt trotzdem: ein geplatzter
    Listener soll DIESES Geraet nicht die Programmzeile und die Kachel kosten, die im Rumpf erst nach dem Feuern
    kommen.
    """
    try:
        return fertigmeldung_feuern(hass, fertig, device, device_key, dispatch, dry_run)
    except Exception:  # noqa: BLE001 - genau der Sinn dieser Funktion
        _LOGGER.exception(
            "FOXplugs: die Fertigmeldung fuer %s konnte nicht gefeuert werden - der Takt laeuft weiter", device_key
        )
        return None


# ----------------------------------------------------------------------
# F2 (16.09.2026, Gegenpruefung der Fertigmeldung): DIE WAHL KANN KUERZER SEIN ALS DER LAUF - GELTUNGSGRENZE
#
# DER FALL. Ist die gueltige Programmwahl kuerzer als der echte Lauf, endet die Mindestdauer des 15.09. mitten im
# Lauf, und ab da gilt wieder die alte Regel: die erste Ruhe ueber CYCLE_END_HOLD_MINUTES schliesst den Lauf ab -
# mit Gutschrift, Fertigmeldung und Abschalten. Nachgespielt: Wahl sp-05 (60 min), echter Lauf 120 min mit einer
# 12-min-Pause bei 70 min -> Meldung "fertig, 70,0 min" bei 4500 s und turn_off, waehrend die Maschine weiterlaeuft.
#
# WARUM HIER KEIN RIEGEL STEHT, und zwar begruendet statt stillschweigend:
#   - Ein Riegel "die Meldung setzt voraus, dass die Maschine seither wirklich still war" traegt nicht: sie WAR
#     still, 12 Minuten lang. An der Leistung ist eine Pause mitten im Lauf von einem Laufende nicht zu
#     unterscheiden - dieselbe Ununterscheidbarkeit, die schon 1b-1 unter "erst Laden, dann Start" fuehrt.
#   - Ein Riegel, der den Lauf ueber die Nenndauer hinaus haelt, waere die Rueckkehr zum Freifahrtschein ohne Ende -
#     der Fall, der WM2 einmal 54,7 h Dauerstrom gekostet hat.
#   - GEMESSEN ist die Lage am eigenen Recorder-Zug der Anlage, 06.-16.09.2026: 31 echte Laeufe, 165 Paare aus Lauf
#     und Programm mit Nenndauer. In NULL davon liegt nach Laufbeginn + Nenndauer und vor dem echten Laufende eine
#     Ruhe von CYCLE_END_HOLD_MINUTES oder mehr. Der Fall ist in zehn Tagen nicht vorgekommen. Zum Vergleich: 20 der
#     31 Laeufe dauern laenger als die Nenndauer MINDESTENS EINES Programms desselben Geraets plus 5 min (46 der 165
#     Paare, 27,9 %) - die Wahl kann also leicht zu kurz sein, sie faellt nur nicht mit einer Pause zusammen.
#   - Der einzige bekannte Lauf mit langen Pausen, WM1-Eco vom 05.06.2026 (Ruhen 7,3 / 5,8 / 37,8 min), ist mit der
#     RICHTIGEN Wahl (wm1-07, 220 min) gedeckt - das ist genau der Fall, fuer den es die Mindestdauer gibt.
# DIE GRENZE, benannt: wer ein Programm waehlt, das kuerzer ist als der Lauf, bekommt nach Ablauf der Nenndauer die
# alte Regel samt ihrer Fehlermoeglichkeit. Gepinnt, beide Haelften - die Meldung mitten im Lauf UND die Kontrolle,
# dass dieselbe Lage mit einer langen Wahl (sp-03, 210 min) genau EINE Meldung am echten Ende gibt.
# ----------------------------------------------------------------------


# ======================================================================
# BEFUND 16.09.2026 (ENERGIE IM NACHLAUF): DIE ENERGIE EINES LAUFS ENDET, WO SEINE GUTSCHRIFT ENDET
#
# ANLASS. Die Dauer eines Laufs endet am gemerkten Gutschriftende (lauf_gutschrift_bis), die Energie tat es bis hierhin
# nicht: lauf_energie_ruht sperrt nur Lesungen IM BAND, und ein Knitterschutz-Stoss liegt darueber. Gemessen in der
# Konvergenzprobe der Suite (synthetischer Trocknerlauf, 60-s-Takte): tr2-02 0,258 -> 0,282 kWh (+9,3 %), tr2-03
# 0,258 -> 0,270 kWh (+4,7 %). Dauer und Energie beschrieben also zwei verschiedene Laeufe.
#
# DIE REGEL (seit der Nacharbeit N1 am Dateiende wartet nur eine ARBEITSLESUNG). Steht ein Gutschriftende, zaehlt eine
# Lesung UEBER dem Band nur, wenn sie das Gutschriftende in DIESEM Takt wieder aufmacht - dieselbe Rechnung wie in
# lauf_nach_takt im selben Takt (lauf_arbeit_fortschreiben, dann lauf_wiederaufnahme_erreicht). Bis dahin WARTET eine
# Arbeitslesung: kein _accumulate_cycle_energy, Zaehlerstand, Spitze und Messuhr (energy_sample_at) bleiben stehen. Eine
# Lesung unter der Laufschwelle stellt die Uhr weiter, ohne zu zaehlen - ueber dem Band lauf_energie_verworfen, im Band
# lauf_energie_ruht -, das Wartende ist damit verworfen, der Stoss faellt ganz heraus. Macht eine Lesung das
# Gutschriftende wieder auf, zaehlt sie ihre Leistung ueber die Zeit seit der stehengebliebenen Uhr, gedeckelt auf
# ENERGY_SAMPLE_MAX_GAP_S - also ueber die Folge von Arbeitslesungen davor, den Anlauf. Ohne neue Spalte in der Ablage.
#
# WARUM NICHT EINFACH "nach dem Gutschriftende zaehlt nichts" (die Gegenprobe des 16.09.): das verliert jede Lesung
# einer echten Wiederaufnahme, bis LAUF_WIEDER_SEKUNDEN Arbeit erreicht sind - in 20-s-Takten sieben Lesungen. Beim
# WM1-Eco mit Schleudern bei 2000 W sind das 7 x 20 s x 2000 W = 77,8 Wh, die dem Lauf fehlten (gepinnt).
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - BERICHTIGT (N1, Dateiende): hier stand, die aufmachende Lesung rechne ueber die ganze Wartezeit und der Fehler
#     bleibe im Anlauf. Mit wartenden Lesungen UNTER der Laufschwelle davor (Abpumpen) stimmte das zweite nicht - die
#     Wartezeit zaehlte mit. Seitdem rechnet sie ueber die Folge von Arbeitslesungen davor; die Grenze dazu steht in N1.
#     Ein Anlauf ueber ENERGY_SAMPLE_MAX_GAP_S (300 s) Wanduhr verliert, was darueber liegt.
#   - Eine Lesung UNTER DER LAUFSCHWELLE (im Band oder darueber, N1) mitten im Anlauf verwirft das bis dahin Wartende;
#     gezaehlt wird nur der Teil danach. Eine Lesung ohne Wert (Dose unavailable) stellt die Uhr ebenfalls weiter.
#   - Die Spitze sieht vom Anlauf nur die aufmachende Lesung, von den Nachlauf-Stoessen nichts mehr.
#   - Ohne Gutschriftende (kein Laufbeleg, keine gueltige Wahl, oder die Ruhe hat die Haltezeit noch nicht erreicht)
#     gilt alles wie bisher - auch die Takte der Haltezeit selbst zaehlen weiter, mit und ohne Wahl gleich.
#   - Einlernen und Handlauf zaehlen keine Energie; daran aendert sich nichts.
#   - Die Fertigmeldung (foxcore_foxplugs_fertig, Feld kwh) liest dieselbe Gutschrift (_lauf_kwh) und folgt ohne
#     eigene Zeile; gepinnt am Paket des running-Zweigs.
# ======================================================================
def lauf_energie_wartet(stored: dict[str, Any] | None, power_w: float | None, now_ts: float) -> bool:
    """Wartet diese running-Lesung, statt zu zaehlen? Ja, wenn ein Gutschriftende steht, sie eine ARBEITSLESUNG ist (ab
    der Laufschwelle, N1) und das Gutschriftende in diesem Takt NICHT wieder aufmacht. Rein; wartend: kein _accumulate.
    """
    z = stored or {}
    if power_w is None or _number(z.get("lauf_gutschrift_bis")) is None:
        return False
    if not lauf_arbeit_lesung(z, power_w):
        return False  # darunter wartet nichts: im Band entscheidet lauf_energie_ruht, darueber lauf_energie_verworfen (N1)
    return not lauf_wiederaufnahme_erreicht(lauf_arbeit_fortschreiben(z, z.get("lauf_arbeit_s"), power_w, now_ts))


# ======================================================================
# D (16.09.2026): EIN FEHLER BEI EINEM GERAET NIMMT DIE UEBRIGEN NICHT MIT
#
# ANLASS. Bis hierhin gab es in _tick_locked kein try/except um die Geraeteschleife; abgesichert war seit F6 nur das
# Feuern der Fertigmeldung (fertigmeldung_melden). Ein Fehler irgendwo sonst im Rumpf - eine Zustandsabfrage, der
# Schaltbefehl, store.set_device_state, store.set_program_state, die Kachelrechnung - beendete den ganzen Takt: die
# Geraete NACH dem werfenden blieben ungetaktet, und die Zusammenfassung des Sensors blieb aus.
#
# DIE REGEL. Der Rumpf der Schleife steht in EINEM try, mit zwei Leerzeichen Einzug, damit keine Zeile des Rumpfs sich
# aendert. Wirft er, ruft der except-Zweig geraet_fehler_melden: eine Logzeile mit device_key, den Traceback hoechstens
# einmal je Geraet je GERAET_FEHLER_TRACEBACK_S (10 min), dazwischen nur Fehlerart und Text. Dann das naechste Geraet.
# Waisenpflege und Rueckgabe (settings, summary) laufen wie immer - der Sensor wird veroeffentlicht.
#
# IN WELCHEM ZUSTAND EIN GERAET NACH EINEM FEHLER MITTEN IM SCHRITT STEHT. Die Reihenfolge im Rumpf: lesen (Schalter,
# Leistung, Ablage), rechnen (_bedienschritt, rein), schalten (services.call), Startfehler melden, Geraetezeile schreiben
# (set_device_state), Fertigmeldung feuern (abgesichert), Programmzeile schreiben (set_program_state), Kachel rechnen.
# Die Programmzeile steht seit D HINTER der Geraetezeile; vorher stand sie davor.
#   (1) Fehler beim Lesen oder Rechnen: nichts ist geschehen. Der naechste Takt beginnt an derselben Zeile.
#   (2) Fehler nach dem Schalten und vor dem Schreiben (im Schaltbefehl selbst, in der Startfehler-Meldung, in
#       set_device_state): GESCHALTET - oder unbekannt, ob -, NICHT GESPEICHERT. Der naechste Takt liest die alte Zeile
#       und den NEUEN Schalterzustand und entscheidet neu. Am Laufende: "running" bei ausgeschalteter Dose, der Zweig
#       "von aussen aus" - EINMAL gutgeschrieben, gelernt und gemeldet (dose_aus False, im zweiten Takt wurde nicht
#       geschaltet); stuende die Programmzeile wie vor D VOR der Geraetezeile, stuende der Lernwert doppelt. Nach dem
#       Fehlstart-Waechter: bis zur Nacharbeit N4 (Dateiende) derselbe Zweig und idle - der Auftrag war still weg;
#       seitdem holt fehlstart_nach_aus den Waechter nach. Gepinnt beide ueber drei Takte (Schaltbefehl im ersten, Zeile
#       unveraendert; dann idle mit einem Programmlauf und einer Meldung bzw. armed mit failed_start_count 1).
#   (3) Fehler nach set_device_state (Programmzeile, Kachel): Geraetezeile und Meldung stehen. Wirft set_program_state,
#       FEHLT dieser eine Lernwert - verloren, nicht doppelt. Wirft die Kachelrechnung, fehlt das Geraet in DIESER
#       Zusammenfassung (summary.devices); gesteuert ist es, und der naechste Takt rechnet die Kachel neu.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - Die Vorschleife fuer dryer_running und die Waisenpflege nach der Schleife sind nicht abgesichert; ein Fehler dort
#     nimmt den Takt weiter mit. Beide lesen dieselbe Ablage wie jedes Geraet - faellt sie aus, stuenden ohnehin alle.
#   - Ein Geraet, das in jedem Takt wirft, fehlt in jeder Zusammenfassung: die Karte zeigt es nicht, und FOXdure rechnet
#     seine Last nicht heraus. Sichtbar ist es im Log - jeder Takt eine Zeile, alle 10 min mit Traceback.
#   - Fuer (2) gepinnt sind nur das Laufende und der Fehlstart-Waechter (N4). Die uebrigen Schaltstellen - Einschalten,
#     Laden-Frist, Laufklammer, Sperre, Abbrechen - entscheiden im naechsten Takt neu, ungepinnt, je nach Lage.
#   - Das Traceback-Gedaechtnis haengt am Objekt (HomeAssistantFoxplugsData); nach einem Neustart kommt der erste
#     Traceback sofort. Laeuft die Uhr zurueck, kommt er ebenfalls sofort.
#   - BaseException (KeyboardInterrupt, SystemExit, asyncio.CancelledError) faengt der Zweig bewusst nicht.
# ======================================================================
GERAET_FEHLER_TRACEBACK_S = 600.0


def geraet_fehler_melden(besitzer: Any, device: Any, now_ts: float, fehler: BaseException) -> bool:
    """Ein Fehler bei EINEM Geraet im Takt protokollieren, mit device_key - aus dem except-Zweig von _tick_locked.

    Den Traceback hoechstens einmal je Geraet je GERAET_FEHLER_TRACEBACK_S, sonst eine Zeile mit Fehlerart und Text.
    Das Gedaechtnis steht am besitzer (_geraet_fehler_zuletzt). Gibt zurueck, ob mit Traceback gemeldet wurde. Wirft nie.
    """
    try:
        schluessel = str(device_key_for(device) or "?")
    except Exception:  # noqa: BLE001 - ein kaputter Geraeteeintrag ist gerade der Fall, der hier ankommt
        schluessel = "?"
    zuletzt = getattr(besitzer, "_geraet_fehler_zuletzt", None)
    if not isinstance(zuletzt, dict):
        zuletzt = {}
        try:
            besitzer._geraet_fehler_zuletzt = zuletzt
        except Exception:  # noqa: BLE001
            pass
    vorher = _number(zuletzt.get(schluessel))
    mit_traceback = vorher is None or now_ts < vorher or now_ts - vorher >= GERAET_FEHLER_TRACEBACK_S
    try:
        if mit_traceback:
            zuletzt[schluessel] = now_ts
            _LOGGER.error("FOXplugs: Fehler bei %s - dieses Geraet ist in diesem Takt uebersprungen, die uebrigen laufen"
                          " weiter", schluessel, exc_info=fehler)
        else:
            _LOGGER.error("FOXplugs: Fehler bei %s, erneut (Traceback hoechstens alle %.0f min): %s: %s", schluessel,
                          GERAET_FEHLER_TRACEBACK_S / 60.0, type(fehler).__name__, fehler)
    except Exception:  # noqa: BLE001 - das Log darf die Schleife nicht doch noch beenden
        pass
    return mit_traceback


# ======================================================================
# NACHARBEIT N1 (16.09.2026, Gegenpruefung an 11fc4ee): NUR EINE ARBEITSLESUNG WARTET
#
# BEFUND. Bis 11fc4ee wartete JEDE Lesung ueber dem Band, solange ein Gutschriftende stand. Eine Lesung ueber dem Band,
# aber unter der Laufschwelle - Abpumpen mit 30 W, ein 12-W-Drehschalter - kann das Gutschriftende nie wieder aufmachen
# (sie ist keine Arbeit, lauf_arbeit_lesung), hielt die Messuhr aber trotzdem an. Kam danach eine echte Wiederaufnahme,
# rechnete die aufmachende Lesung ihre Leistung ueber die GANZE Wartezeit, gedeckelt auf 300 s. WM1-Eco mit 240 s
# Abpumpen vor dem Schleudern (2000 W): 1,895 kWh gegen 1,808 kWh der alten Regel ohne Wartestufe, +0,087 kWh - mehr
# als die alte Regel, die B gerade verbessern sollte. Die benannte Grenze ("der Anlauf wird mit EINER Leistung
# gerechnet") war damit falsch: gerechnet wurde die Wartezeit, nicht der Anlauf.
#
# DIE REGEL. Steht ein Gutschriftende, wartet nur eine ARBEITSLESUNG, die es nicht wieder aufmacht (lauf_energie_wartet).
# Eine Lesung ueber dem Band und unter der Laufschwelle wartet nicht, sie wird VERWORFEN (lauf_energie_verworfen): die
# Uhr geht weiter, gezaehlt wird nichts, die Spitze bleibt - dieselbe Behandlung wie eine Lesung im Band unter
# lauf_energie_ruht. Die Uhr steht damit nur noch ueber einer ununterbrochenen Folge von Arbeitslesungen still, und die
# aufmachende Lesung zaehlt ihre Leistung ueber genau diese Folge samt dem Abstand ihrer ersten Lesung zur Lesung davor
# (dieselbe Flaeche, die jede Lesung sonst auch bekommt), gedeckelt auf ENERGY_SAMPLE_MAX_GAP_S. Hoechstens also den
# Anlauf, nie die Wartezeit davor. Dieselbe Lage nach N1: 1,806 kWh, 0,002 kWh UNTER der alten Regel - genau das
# verworfene Abpumpen (240 s x 30 W). Gepinnt samt der Zahl von 11fc4ee als Wirkungskontrolle.
#
# WARUM NICHT "die aufmachende Lesung zaehlt hoechstens lauf_arbeit_s": die Arbeit zaehlt eine Folge von n Lesungen mit
# (n-1) Abstaenden, die Energie mit n. In der gepinnten WM1-Eco-Lage ohne jede Wartezeit fehlten dem Lauf dann 20 s x
# 2000 W - als Handprobe der Sitzung gefahren (nicht in der Suite): 1,795 statt 1,806 kWh. Verschlechtert haette sie
# also gerade die Lage, die der Befund nicht betrifft.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich; ersetzt die ersten beiden Punkte der Liste bei lauf_energie_wartet):
#   - Die Folge wird mit der Leistung EINER Lesung gerechnet, der aufmachenden. Liegen darin verschiedene Leistungen,
#     liegt der Fehler bei hoechstens (groesste minus kleinste Leistung der Folge) mal ihrer Dauer, in BEIDE Richtungen.
#     Zu wenig: 1000/2000 W wechselnd, die aufmachende mit 1000 W (gepinnt, -0,017 kWh). Zu viel: eine Pumpe UEBER der
#     Laufschwelle direkt vor dem Schleudern - sie ist Arbeit und gehoert zum Anlauf; 45 W 100 s lang vor 2000 W zaehlt
#     2000 W ueber 160 s (gepinnt, +0,055 kWh gegen die alte Regel, Schranke 1955 W x 160 s = 86,9 Wh; 11fc4ee ebenso).
#   - Eine Lesung unter der Laufschwelle MITTEN im Anlauf verwirft den Teil davor - und die naechste Arbeitslesung zaehlt
#     0 s Arbeit (C1: ihr Vorgaenger ist keine Arbeitslesung). Die Wiederaufnahme kommt nur, wenn danach genug
#     AUFEINANDERFOLGENDE Arbeitslesungen kommen (gepinnt: eine 30-W-Lesung nach drei Schleuderlesungen, -0,033 kWh gegen
#     die alte Regel; dort kommt sie, nur spaeter).
#     NACHARBEIT M2 (16.09.2026, Gegenpruefung an d489805): hier stand "lauf_arbeit_s zaehlt beide Teile, die
#     Wiederaufnahme kommt also - hoechstens dieser Teil". Das war zu mild. Wechseln sich Arbeitslesung und Lesung unter
#     der Laufschwelle TAKT FUER TAKT ab, zaehlt jede Arbeitslesung 0 s, die Arbeit waechst nie, die Wiederaufnahme kommt
#     waehrend der GANZEN Phase nicht, und dem Lauf fehlt die Energie der ganzen Phase - nicht ein Teil davor. Die
#     Schranke ist damit die Energie der Wechselphase selbst, und die Phase kann beliebig lang sein. Gepinnt als
#     Geltungsgrenze: WM1-Eco, das ganze Schleudern (720 s) im Wechsel 2000 W / 30 W - -0,203 kWh gegen die alte Regel
#     (360 s x 2000 W + 360 s x 30 W), bei gleicher Gutschriftdauer (die 400-W-Phase danach macht das Gutschriftende auf).
#     NICHT GEBESSERT, und warum. Ohne neue Spalte bliebe ein Hebel: eine Lesung ueber dem Band und unter der Laufschwelle
#     laesst den Bezugspunkt lauf_arbeit_at stehen, die naechste Arbeitslesung zaehlt die Zeit seit der vorigen
#     Arbeitslesung mit. Als Probe der Sitzung gefahren (nicht im Satz): in der Suite fallen damit genau die beiden
#     Geltungsgrenzen-Zeilen, sonst nichts. Eingebaut ist es trotzdem nicht: es zaehlt Zeit UNTER der Laufschwelle als
#     Arbeit, also die Richtung ZU VIEL aus F4 - und lauf_arbeit_s traegt Beleg und Wiederaufnahme, damit die Mindestdauer
#     und das Laufende, also Schaltentscheidungen. Die Trennzahl dafuer (40 s groesster Nicht-Lauf-Stoss gegen 300 s
#     kleinster Laufstoss, Recorder 06.-16.09.) ist mit der geaenderten Regel NICHT nachgemessen; ohne diese Messung waere
#     die Besserung eine Rueckkopplung in die Steuerung auf Verdacht.
#   - Die verworfenen Lesungen fehlen selbst: hoechstens ihre Leistung, also unter der Laufschwelle (max(Grundlast + 25,
#     40) W), mal ihrer Dauer. Das gilt fuer jede solche Lesung, solange ein Gutschriftende steht - gewollt im Nachlauf,
#     ein Verlust nur, wenn danach wirklich eine Wiederaufnahme kommt und die Phase darunter lang war.
#   - Ohne Gutschriftende aendert N1 nichts (lauf_energie_verworfen ist dann False), ebenso im Band und ohne Lesung.
# ======================================================================
def lauf_energie_verworfen(stored: dict[str, Any] | None, power_w: float | None) -> bool:
    """Stellt diese running-Lesung nur die Uhr weiter, ohne zu zaehlen? Ja, wenn ein Gutschriftende steht und sie ueber
    dem Band, aber unter der Laufschwelle liegt - sie kann das Gutschriftende nie wieder aufmachen (N1). Rein.
    """
    z = stored or {}
    if power_w is None or _number(z.get("lauf_gutschrift_bis")) is None:
        return False
    return power_w > (_number(z.get("standby_baseline_w")) or 0.0) + STANDBY_FLAT_BAND_W and not lauf_arbeit_lesung(z, power_w)


# ======================================================================
# NACHARBEIT N4 (16.09.2026, Gegenpruefung an 11fc4ee): GESCHALTET, NICHT GESPEICHERT - AUCH NACH DEM FEHLSTART-WAECHTER
#
# BEFUND. D sagt zu (2): der naechste Takt liest die alte Zeile und den neuen Schalterzustand und entscheidet neu -
# gepinnt am Laufende. Nach dem Fehlstart-Waechter (running, nie ein Lauf, Karenz um: turn_off, zurueck nach armed mit
# Neuversuch) galt das nicht: wirft danach set_device_state, steht die Zeile auf running bei ausgeschalteter Dose, und
# der naechste Takt nahm den Zweig "von aussen aus" - idle. Der geplante Auftrag war still weg, failed_start_count
# ebenso; die beladene Maschine wartete auf niemanden. Genau der Ausfall vom 13.08.2026, gegen den
# _failed_start_update gebaut ist.
#
# DIE REGEL. Im Zweig "von aussen aus" fragt fehlstart_nach_aus, ob die Lage die des Waechters ist: kein Lauf begonnen
# (cycle_started_at leer), powered_at gesetzt und seit powered_at die Anlaufkarenz um (_startup_grace_s oder
# STARTUP_HARD_LIMIT_MINUTES - dieselbe Bedingung wie der Waechter). Dann dieselbe Folge wie der Waechter:
# _failed_start_update (armed, nach FAILED_START_MAX_ATTEMPTS oder nach "Jetzt" idle, failed_start_count +1,
# last_failed_start_at) und dieselbe Meldung (_failed_start). Geschaltet wird nicht - die Dose ist schon aus.
#
# WARUM DAS KEIN ECHTES "VON AUSSEN AUS" UEBERSTIMMT: ist die Karenz um, waehrend die Dose noch an ist, schaltet der
# Waechter im selben Takt selbst ab und speichert armed - der running-Zweig wird danach nicht mehr betreten. Die Lage
# "running, aus, nie begonnen, Karenz um" entsteht also nur, wenn dieser Takt nicht gespeichert wurde oder den Waechter
# gar nicht erreichte (FOXplugs pausiert, Geraet nicht freigegeben, HA aus, Dose in dem Augenblick unavailable) - in
# jedem dieser Faelle haette der Waechter abgeschaltet und armed geschrieben, waere der Takt gelaufen und gespeichert.
# Vor Ablauf der Karenz bleibt "von aussen aus" idle wie bisher (gepinnt).
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - last_failed_start_at ist der Takt der Nachholung, nicht der des Schaltens - die Sperre fuer den Neuversuch
#     (FAILED_START_COOLDOWN_MINUTES) beginnt um einen Taktabstand spaeter.
#   - Die Meldung kommt zweimal, wenn sie im ersten Takt schon kam (Fehler erst in set_device_state): eine Logzeile mehr,
#     und nach dem letzten Versuch dieselbe persistent_notification noch einmal - gleiche notification_id, sie ersetzt sich.
#   - Hat jemand die Dose in einer solchen Luecke nach Ablauf der Karenz von Hand ausgeschaltet (etwa waehrend FOXplugs
#     pausiert), plant der naechste Takt neu, statt idle zu setzen - das, was der Waechter ohne die Luecke getan haette.
#     Ungepinnt; gepinnt sind der Fehler beim Schreiben (Takt) und die reine Funktion (Tafel).
#   - Die uebrigen Schaltstellen aus D (2) sind damit nicht abgedeckt; siehe dort.
# ======================================================================
def fehlstart_nach_aus(stored: dict[str, Any] | None, profile: str, now_ts: float, *, voreinstellungen: dict[str, Any] | None) -> dict[str, Any]:
    """running bei bestaetigt ausgeschalteter Dose: ist das die Lage nach dem Fehlstart-Waechter (N4)? Dann dessen Folge.

    Nie ein Lauf (cycle_started_at leer), powered_at gesetzt, Karenz seit powered_at um - dieselbe Bedingung wie der
    Waechter im running-Zweig. Rueckgabe: die Felder von _failed_start_update samt _failed_start, sonst {}. Rein.
    """
    z = stored or {}
    powered_at = _number(z.get("powered_at"))
    if _number(z.get("cycle_started_at")) is not None or powered_at is None:
        return {}
    silent_s = now_ts - powered_at
    if not silent_s >= anlauf_frist_s(profile, voreinstellungen=voreinstellungen):  # 1b 27.09.2026: DIESELBE Frist wie der Waechter (anlauf_frist_s, Dateiende)
        return {}
    failure = umladefrist_aus_felder(now_ts) if umladefrist_gilt(profile) else _failed_start_update(z, now_ts)
    attempts = failure.pop("_failed_attempts", 1)
    if not umladefrist_gilt(profile): failure["_failed_start"] = {"silent_s": silent_s, "attempts": attempts, "gave_up": failure.get("state") != "armed"}  # noqa: E701 - 1b: still
    return failure


# ======================================================================
# STUFE 4 (Betreiberentscheidungen 16.09.2026): DIE PROGRAMMLISTE IST IN FOXPLUGS PFLEGBAR
#
# Bauplan, Stufe 4: "Programmliste in FOXplugs pflegbar; die Konstante wird nur noch Erstbefuellung". Die Entscheidungen:
#   E1 UMFANG  Name, Waehlerstellung und Nenndauer (von-bis) aendern, Programme anlegen, ausblenden und wieder
#              einblenden (gelernte Werte bleiben), endgueltig loeschen samt gelernter Werte.
#   E2 ORT     die Pflege gibt es nur im FOXplugs-Reiter bzw. der Einrichtung - dieser Dienst. Minikachel, Tablett und
#              Programmdialog waehlen nur.
#   E3 OHNE NENNDAUER  ist ein Programm schon gelaufen, bietet die Pflegeseite die gemessene Dauer als Nenndauer an
#              (vorschlag_min_von/bis, dauer_uebernehmen). Bis dahin rechnet FOXplugs wie heute mit der Geraetedauer.
#   E4         keine erfundenen Startwerte: die WM2-Nenndauern traegt der Betreiber selbst ein.
# Vorrang behalten: "Laeuft die Maschine, wird nie abgeschnitten"; Lernwerte gehen nur beim ausdruecklichen Loeschen verloren.
#
# WO DIE LISTE LEBT. In der Ablage (geraete_ablage.py, Dateiende: Tabelle foxplugs_programme), und nur dort. Bis Stufe 3c
# der Gliederung (11.12.2026) wurde sie beim ersten Laden EINMAL aus dem Programmstamm im Code befuellt (31 Programme unter
# den Steckdosen einer Anlage, quelle "stamm"); dort steht sie seither in der Ablage, samt dem Merker der
# Erstbefuellung, den nichts mehr liest. Ein neuer Haushalt startet mit leerer Liste und legt seine Programme selbst an
# (foxplugs_programm), wie bis dahin schon jedes neue Geraet.
#
# WIE DIE LESER SIE BEKOMMEN: die LAUFZEITLISTE _PROGRAMMLISTE. Viele Leser sind reine Funktionen ohne Ablage
# (sperre_nenndauer_min, lauf_programmdauer_min ueber sperre_ruhe_grenze_min, programm_id_fuer, programme_namen,
# programm_name_fuer, befehle_erlaubt, geraetelage). Sie alle lesen programmliste(), und die Liste wird aus der Ablage
# geladen (programmliste_laden) - an jedem Punkt, an dem eine Entscheidung beginnt:
#   - am Anfang jedes Takts (_tick_locked, unter _STATE_LOCK),
#   - in den Diensten: foxplugs_befehl vor dem Aufloesen (mit programm) und unter _STATE_LOCK IMMER, bevor es entscheidet;
#     set_foxplugs_program unter _STATE_LOCK vor Pruefen und Schreiben; reset_foxplugs_learning vor dem Aufloesen,
#   - im Pflegedienst foxplugs_programm vor dem Pruefen und nach dem Schreiben, beides unter _STATE_LOCK.
# Vor dem ersten Laden ist die Liste LEER. Ein Weg, der das Laden vergisst, kennt also keine
# Programme und lehnt laut ab ("kein Programm von ..."), statt still mit Stammwerten zu rechnen, die der Betreiber
# vielleicht geaendert hat. Das ist die Richtung, in der ein Fehler sichtbar wird.
# LAUT HEISST NICHT HARMLOS (Nacharbeit S1, 16.09.2026): bis dahin lud foxplugs_befehl nur im Zweig mit programm. "Wahl
# loeschen" (programm leer) fragte befehle_erlaubt an einer leeren Liste, bekam keine_programme und liess die Wahl stehen
# - ein berechtigter Aufruf, abgelehnt, und nur in einem frischen Prozess vor dem ersten Takt. Die Suite faehrt deshalb
# jeden Dienstweg als ERSTEN Aufruf eines eigenen Kindprozesses (Zeilen "Nacharbeit S1 ... IM FRISCHEN PROZESS").
#
# DIE LESER, gemessen an 5615b56 (grep und Syntaxbaum, jeder Zugriff auf FOXPLUGS_PROGRAMMSTAMM im Paket): programme_namen,
# programm_id_fuer (zwei Schleifen), die Plantafel und die Liste "programme" der Geraetezeile im Takt, geraetelage
# (programm_name), befehle_erlaubt (keine_programme), sperre_nenndauer_min (und darueber sperre_ruhe_grenze_min und
# lauf_programmdauer_min), programm_name_fuer (Fertigmeldung). Neun Zugriffe, alle umgestellt. Ueber die Namen-Funktionen
# mitgezogen: programm_bekannt, foxplugs_befehl, set_foxplugs_program, reset_foxplugs_learning. Planer, Zuendwaechter,
# gewaehltes_programm und das Lernen je Programm (_program_credit, _credit_program_*) lesen die Liste NICHT: sie arbeiten
# mit der Kennung aus der Geraetezeile und der gelernten Programmzeile, die unter derselben Kennung bleiben.
# Ausserhalb des Pakets lasen die Konstante FOXcores Proben (docs/probe_verbund_foxplugs.py und die Stammtabelle-Gegenprobe
# gegen docs/programmstamm.csv). Seit Stufe 3c steht der Stamm nur noch als Testdatei da: seine 31 Zeilen sind die
# Programmliste der Gegenprobe der Geraete (tests/geraete_faelle/programmstamm_2026-12-02.json).
#
# AUSGEBLENDET. Steht weiter in devices[].programme (ausgeblendet True - die Pflegeseite braucht es), ist aber nicht
# waehlbar: foxplugs_befehl (programm_waehlen und jede Ein-Tipp-Wahl) und set_foxplugs_program lehnen es ab, und fuer
# befehle_erlaubt zaehlt es nicht als Programm ("keine_programme", wenn alle ausgeblendet sind). Aufloesen laesst es sich
# weiter (programm_id_fuer): einblenden, loeschen und reset_foxplugs_learning muessen es finden.
#
# DIE KENNUNG bleibt ueber Umbenennen stabil - sie ist der Schluessel der Liste UND der gelernten Programmzeile, ein
# Umbenennen schreibt nur den Namen. Neue Programme bekommen eine neue, nie wiederverwendete Kennung (foxplugs_store.py).
#
# DIE PRUEFUNGEN des Pflegedienstes (programm_pflegen, jede Ablehnung mit Kennung und deutschem Satz):
#   - Name nicht leer, je Geraet eindeutig (ohne Gross-/Kleinschreibung, auch gegen ausgeblendete), nicht "alle" (der
#     Sonderwert von reset_foxplugs_learning) und nicht gleich einer Kennung dieses Geraets (programm_id_fuer prueft die
#     Kennung zuerst - der Name waere sonst unerreichbar).
#   - Nenndauer: beide leer oder beide > 0, von <= bis, bis hoechstens PROGRAMM_NENNDAUER_MAX_MIN (334 min, Herleitung
#     gleich darunter). Bei "aendern" gilt das fuer das PAAR nach der Aenderung: fehlt ein Feld, bleibt sein Wert.
#     DIE OBERGRENZE (Nacharbeit S3, 16.09.2026, Gegenpruefung an f459af8). Bis dahin stand hier RUN_HARD_LIMIT_MINUTES
#     (360 min, "die kleinste wirksame Laufklammer"). Das uebersah zwei Posten: mit gueltiger Wahl endet ein Lauf
#     fruehestens bei Laufbeginn + Nenndauer + CYCLE_END_HOLD_MINUTES (lauf_ruhe_ab), die Laufklammer zaehlt aber ab
#     powered_at, und zwischen beiden liegt der Anlauf. Die Klammer wird im running-Zweig VOR der Ende-Erkennung geprueft
#     und schaltet OHNE Gutschrift ab (run_hard_limit) - mit 355 min Nenndauer und 30 s Anlauf gemessen: kein Lauf wird
#     gutgeschrieben, die Dose geht an der Klammer aus. Genau der Schnitt, den R-VORRANG verbietet.
#     Herleitung: Nenndauer + Haltezeit + Anlauf muessen unter der kleinsten Klammer bleiben. Der Anlauf ist hier NICHT die
#     gemessene Zahl (die Spuelmaschine erreicht 40 W 2,4 bis 3,4 min nach dem Einschalten), sondern die Anlaufkarenz, die
#     der Anlaufwaechter noch zulaesst (APPLIANCE_STARTUP_GRACE_BY_PROFILE, groesster Wert der Programmgeraete: Spuelmaschine
#     20 min) - ein langsamerer Anlauf bis dahin ist kein Fehlstart, und "nie abschneiden" soll nicht an der Messung einer
#     Maschine haengen. Dazu eine Minute Reserve fuer das Takt-Raster (DEFAULT_FOXPLUGS_INTERVAL 20 s; trifft das Laufende
#     auf denselben Takt wie die Klammer, gewinnt die Klammer): 360 - 5 - 20 - 1 = 334. Den Trockner (Umladefrist 60 min, 1b 27.09.2026)
#     traegt das nicht: seine Klammer zaehlt ab dem LAUFBEGINN (laufklammer_anker, Urteil 27.09.2026, Dateiende), er hat 354. Kosten: keine
#     gemessene - die laengste Nenndauer im Stamm hat 225 min (wm2-02). Gepinnt: die Kante (+0,5 und +1 abgelehnt), am Takt die Spuelmaschine an der Karenz und der Trockner an der Umladefrist.
#     GELTUNGSGRENZE: gerechnet ist mit der UNTERSTEN Klammer (360; laufklammer_minuten kann nur lockern) und einem Takt, der
#     kommt. Faellt genau zwischen Laufende und Klammer mehr als die Reserve an Takten aus, greift die Klammer zuerst. Meldet
#     die Dose im Anlauf unavailable, laeuft der Waechter nicht, und der Anlauf kann die Karenz ueberschreiten. Die gelernte
#     Programmdauer (lauf_programmdauer_min nimmt die groessere von Nenndauer und gelernter) begrenzt die Pflege nicht.
#   - ausblenden und loeschen sind abgelehnt, solange das Programm gewaehlt ist (gueltige Wahl, gewaehltes_programm) oder
#     ein Lauf mit ihm laeuft (programm_lauf_laeuft) - der Grund wird genannt.
#   - Felder, die zur Aktion nicht gehoeren, lehnen ab statt still zu verschwinden.
#
# DAUER AENDERN WAEHREND EINES LAUFS: erlaubt, wirkt fuer den NAECHSTEN Lauf. Begruendung: die Nenndauer traegt im Lauf
# die Mindestdauer (lauf_ruhe_ab: eine Ruhe zaehlt fruehestens ab Laufbeginn + Programmdauer) und die Gnadenfrist der
# Sperre (sperre_ruhe_grenze_min). Wirkte eine KUERZERE Nenndauer sofort, koennte eine stromarme Phase mitten im
# laufenden Programm auf einmal als Ende gelten und die Dose ausgehen - genau der Schnitt, den R-VORRANG verbietet. Eine
# laengere sofort wirken zu lassen, hielte nur die Dose laenger an, waere aber eine zweite Regel fuer dieselbe Aenderung.
# Deshalb eine Regel fuer beide Richtungen: der laufende Lauf behaelt die Dauer, mit der er begonnen hat. Gespeichert wird
# die neue Dauer sofort (und veroeffentlicht); fuer den laufenden Lauf merkt die Liste die alte (lauf_dauer_min_bis)
# zusammen mit dem Zeitpunkt der Wahl dieses Laufs (lauf_wahl_at = selected_program_at). Nachgeschlagen wird sie, solange
# die Geraetezeile noch DIESE Wahl traegt (programm_nenndauer_fuer_lauf); nach der Gutschrift ist die Wahl geleert, jede
# neue Wahl hat einen neuen Zeitpunkt. Laeuft kein Lauf, wirkt die Aenderung sofort - auch fuer eine schon gewaehlte,
# noch nicht gestartete Maschine: deren Lauf ist der naechste.
#
# DER VORSCHLAG (vorschlag_min_von/bis, dauer_uebernehmen). Aus den gelernten Laeufen der Programmzeile
# (cycles_logged_json, die letzten LEARNING_CYCLES_NEEDED Laeufe): von = kuerzester Lauf, auf volle Minuten ABgerundet;
# bis = laengster Lauf, auf volle Minuten AUFgerundet; ohne Lauf beide None. Warum so:
#   - bis ist die Kante, mit der gerechnet wird (sperre_nenndauer_min liest dauer_min_bis). Zu KURZ kann schneiden - die
#     Nenndauer ist dann kuerzer als ein echter Lauf, und eine Ruhe mitten darin zaehlt als Ende; zu LANG kostet nur
#     Bereitschaftsstrom (gemessen p99 <= 3 W, siehe die Sperre). Also der laengste Lauf, und aufgerundet, damit der
#     Vorschlag nie unter einem gemessenen Lauf liegt.
#   - NICHT das Mittel (gelernt_min): es liegt unter der Haelfte der Laeufe und waere fuer genau diese zu kurz. Das Mittel
#     nimmt lauf_programmdauer_min ohnehin schon selbst dazu (max aus Nenndauer und gelernter Programmdauer).
#   - von ist die Anzeige der Spanne wie beim Hersteller (von-bis), abgerundet, damit von <= bis auch bei einem Lauf gilt.
#   - volle Minuten, weil der Betreiber so eintraegt und der Stamm so fuehrt.
# GELTUNGSGRENZE: der Vorschlag sieht nur die letzten fuenf Laeufe (so viele fuehrt die Programmzeile) und nur Laeufe,
# die gutgeschrieben wurden (nicht zu kurz, mit gueltiger Wahl). Ein laengerer Lauf von frueher ist darin nicht mehr
# enthalten; eine volle Beladung, die in den letzten fuenf nicht vorkam, auch nicht. Der Betreiber sieht die Zahl vor
# dem Uebernehmen - der Dienst uebernimmt nichts von selbst.
# ======================================================================
SERVICE_FOXPLUGS_PROGRAMM = "foxplugs_programm"
PROGRAMM_AKTIONEN = ("anlegen", "aendern", "ausblenden", "einblenden", "loeschen", "dauer_uebernehmen")
PROGRAMM_FELDER = ("name", "stellung", "dauer_min_von", "dauer_min_bis")
PROGRAMM_NENNDAUER_TAKTRESERVE_MIN = 1.0  # Nacharbeit S3: das Takt-Raster zwischen Laufende und Laufklammer (Herleitung oben)
PROGRAMM_NENNDAUER_MAX_MIN = float(math.floor(
    RUN_HARD_LIMIT_MINUTES - CYCLE_END_HOLD_MINUTES
    - ANLAUF_MINUTEN_MAX  # seit 3e die obere Grenze der Voreinstellung anlauf_minuten (vorher der groesste Klassenwert, auch 20); am Trockner zaehlt die Klammer ab dem Laufbeginn (laufklammer_anker, Urteil 27.09.2026)
    - PROGRAMM_NENNDAUER_TAKTRESERVE_MIN))
PROGRAMM_GRUND_TEXTE: dict[str, str] = {
    "aktion_unbekannt": "unbekannte Aktion - gültig: " + ", ".join(PROGRAMM_AKTIONEN),
    "kein_programmgeraet": "dieses Gerät hat keine Programme (nur Wasch-, Spülmaschine und Trockner)",
    "programm_id_fehlt": "die Aktion braucht programm_id",
    "programm_id_bei_anlegen": "anlegen vergibt die Kennung selbst - programm_id nicht mitschicken",
    "programm_unbekannt": "dieses Gerät hat kein Programm mit dieser Kennung",
    "feld_nicht_erlaubt": "diese Aktion nimmt keine Felder für Name, Stellung oder Dauer",
    "nichts_zu_aendern": "aendern braucht mindestens eines der Felder name, stellung, dauer_min_von, dauer_min_bis",
    "name_leer": "der Name darf nicht leer sein",
    "name_doppelt": "dieses Gerät hat schon ein Programm mit diesem Namen",
    "name_reserviert": "'alle' ist als Name reserviert (Zurücksetzen aller Programme)",
    "name_ist_kennung": "der Name darf nicht die Kennung eines Programms dieses Geräts sein",
    "dauer_ungueltig": "die Dauer ist keine Zahl",
    "dauer_halb": "Nenndauer von und bis: beide angeben oder beide leer lassen",
    "dauer_nicht_positiv": "die Nenndauer muss größer als 0 Minuten sein",
    "dauer_von_gross": "die Nenndauer von darf nicht größer sein als bis",
    "dauer_zu_lang": f"die Nenndauer darf höchstens {PROGRAMM_NENNDAUER_MAX_MIN:g} Minuten betragen",
    "gewaehlt": "das Programm ist gerade gewählt - erst die Wahl löschen oder den Lauf abwarten",
    "laeuft": "mit diesem Programm läuft gerade ein Lauf - erst das Laufende abwarten",
    "kein_vorschlag": "noch kein gelernter Lauf - es gibt keine gemessene Dauer zum Übernehmen",
}

_PROGRAMMLISTE: tuple[dict[str, Any], ...] = ()


def _programmeintrag(zeile: dict[str, Any]) -> dict[str, Any]:
    """Eine Zeile der Ablage in der Form, die die Leser kennen - Schluessel "id" (wie bis 3c im Stamm)."""
    return {
        "id": str(zeile["programm_id"]), "device_key": str(zeile["device_key"]), "name": str(zeile["name"]),
        "stellung": zeile.get("stellung"), "dauer_min_von": _number(zeile.get("dauer_min_von")),
        "dauer_min_bis": _number(zeile.get("dauer_min_bis")), "ausgeblendet": bool(zeile.get("ausgeblendet")),
        "quelle": str(zeile.get("quelle") or "stamm"), "lauf_dauer_min_bis": _number(zeile.get("lauf_dauer_min_bis")),
        "lauf_wahl_at": _number(zeile.get("lauf_wahl_at")),
    }


def programmliste_laden(store: Any) -> tuple[dict[str, Any], ...]:
    """Die Laufzeitliste aus der Ablage laden, wie sie dort steht. Seit Stufe 3c ohne Erstbefuellung: leer bleibt leer."""
    global _PROGRAMMLISTE
    _PROGRAMMLISTE = tuple(_programmeintrag(z) for z in store.programmliste_lesen())
    return _PROGRAMMLISTE


def programmliste(device_key: str | None = None) -> list[dict[str, Any]]:
    """Die Laufzeitliste - eines Geraets oder aller, in der Reihenfolge der Blende, samt ausgeblendeten."""
    return [z for z in _PROGRAMMLISTE if device_key is None or z["device_key"] == device_key]


def programm_eintrag(programm_id: Any, device_key: str | None = None) -> dict[str, Any] | None:
    """Der Eintrag zu einer Kennung, oder None."""
    return next((z for z in programmliste(device_key) if z["id"] == programm_id), None) if programm_id else None


def programm_waehlbar(device_key: str, programm_id: Any) -> bool:
    """Darf dieses Programm gewaehlt werden? Es gehoert zu diesem Geraet und ist nicht ausgeblendet."""
    eintrag = programm_eintrag(programm_id, device_key)
    return eintrag is not None and not eintrag["ausgeblendet"]


def programm_vorschlag(programmzeile: dict[str, Any] | None) -> dict[str, float | None]:
    """Die gemessene Dauer als Nenndauer-Vorschlag: kuerzester Lauf abgerundet, laengster aufgerundet (Begruendung oben)."""
    zyklen = [d for d in _load_cycles((programmzeile or {}).get("cycles_logged_json")) if d > 0.0]
    if not zyklen:
        return {"vorschlag_min_von": None, "vorschlag_min_bis": None}
    return {
        "vorschlag_min_von": float(max(1, math.floor(min(zyklen) / 60.0))),
        "vorschlag_min_bis": float(max(1, math.ceil(max(zyklen) / 60.0))),
    }


def programm_lauf_laeuft(zeile: dict[str, Any] | None, programm_id: Any) -> bool:
    """Laeuft mit DIESEM Programm gerade ein Lauf? Die Geraetezeile traegt es als Wahl, und ein Lauf ist im Gang.

    "Im Gang" heisst: Zustand running, oder eines der Felder, die es nur waehrend eines Laufs gibt - Laufbeginn
    (cycle_started_at), von FOXplugs eingeschaltet (powered_at), Handlauf-Merker, Laufarbeit, Gutschriftende oder die
    Gnadenfrist der Sperre. Die Wahl zaehlt roh (selected_program_id), ohne die 12-h-Frist: ein langer Handlauf kann sie
    ueberdauern, und der Lauf laeuft dann trotzdem mit diesem Programm.
    """
    z = zeile or {}
    if not programm_id or str(z.get("selected_program_id") or "") != str(programm_id):
        return False
    return str(z.get("state") or "") == "running" or any(
        _number(z.get(k)) is not None
        for k in ("cycle_started_at", "powered_at", "handlauf_seit", "lauf_arbeit_s", "lauf_gutschrift_bis", "sperre_ruhe_seit")
    )


def programm_nenndauer_fuer_lauf(eintrag: dict[str, Any], zeile: dict[str, Any] | None) -> float | None:
    """dauer_min_bis - oder, solange die Geraetezeile die Wahl des Laufs traegt, fuer den die Dauer geaendert wurde, die alte."""
    z = zeile or {}
    gemerkt = _number(eintrag.get("lauf_wahl_at"))
    if (zeile is not None and gemerkt is not None and str(z.get("selected_program_id") or "") == eintrag["id"]
            and _number(z.get("selected_program_at")) == gemerkt):
        return _number(eintrag.get("lauf_dauer_min_bis"))
    return _number(eintrag.get("dauer_min_bis"))


def programm_pflege_grund(zeile: dict[str, Any] | None, programm_id: Any, now_ts: float) -> str | None:
    """Warum ausblenden oder loeschen JETZT nicht darf: "laeuft", "gewaehlt" - oder None."""
    if programm_lauf_laeuft(zeile, programm_id):
        return "laeuft"
    if programm_id and gewaehltes_programm(zeile, now_ts) == programm_id:
        return "gewaehlt"
    return None


def _pflege_dauer(roh: Any) -> tuple[bool, float | None]:
    """(gueltig, Wert): leer/None -> (True, None), eine endliche Zahl (auch "90" oder "90,5") -> (True, Zahl)."""
    if roh is None or (isinstance(roh, str) and not roh.strip()):
        return True, None
    if isinstance(roh, bool):
        return False, None
    try:
        wert = float(str(roh).strip().replace(",", "."))
    except ValueError:
        return False, None
    return (True, wert) if math.isfinite(wert) else (False, None)


def _pflege_dauerpaar(von: float | None, bis: float | None) -> str | None:
    if (von is None) != (bis is None):
        return "dauer_halb"
    if von is None or bis is None:
        return None
    if von <= 0.0 or bis <= 0.0:
        return "dauer_nicht_positiv"
    if von > bis:
        return "dauer_von_gross"
    return "dauer_zu_lang" if bis > PROGRAMM_NENNDAUER_MAX_MIN else None


def programm_pflegen(
    store: Any, geraet: dict[str, Any], aktion: str, programm_id: str | None, felder: dict[str, Any], now_ts: float
) -> dict[str, Any]:
    """Die Pflege EINES Programms: pruefen, schreiben, Laufzeitliste neu laden. Unter _STATE_LOCK zu rufen (der Dienst tut es).

    Rueckgabe {"ergebnis": "angenommen" | "unveraendert" | "abgelehnt", "grund": Kennung oder None, "text": Satz oder None,
    "programm_id": die Kennung, bei anlegen die neue}. Geschrieben wird nur bei "angenommen".
    """
    device_key = device_key_for(geraet) or ""

    def ab(grund: str) -> dict[str, Any]:
        return {"ergebnis": "abgelehnt", "grund": grund, "text": PROGRAMM_GRUND_TEXTE.get(grund, grund), "programm_id": programm_id}

    def gut(ergebnis: str, pid: Any) -> dict[str, Any]:
        programmliste_laden(store)
        return {"ergebnis": ergebnis, "grund": None, "text": None, "programm_id": pid}

    if aktion not in PROGRAMM_AKTIONEN:
        return ab("aktion_unbekannt")
    programmliste_laden(store)
    felder = {k: v for k, v in (felder or {}).items() if k in PROGRAMM_FELDER}
    if aktion not in ("anlegen", "aendern") and felder:
        return ab("feld_nicht_erlaubt")
    eintrag = None
    if aktion == "anlegen":
        if programm_id:
            return ab("programm_id_bei_anlegen")
        if str(geraet.get("profile") or "") not in PROGRAMMGERAETE:
            return ab("kein_programmgeraet")
    else:
        if not programm_id:
            return ab("programm_id_fehlt")
        eintrag = programm_eintrag(programm_id, device_key)
        if eintrag is None:
            return ab("programm_unbekannt")
    zeile = store.get_device_state(device_key) or {}

    if aktion in ("ausblenden", "einblenden"):
        ziel = aktion == "ausblenden"
        if eintrag["ausgeblendet"] == ziel:
            return gut("unveraendert", programm_id)
        grund = programm_pflege_grund(zeile, programm_id, now_ts) if ziel else None
        if grund is not None:
            return ab(grund)
        store.programm_setzen(device_key, programm_id, ausgeblendet=1 if ziel else 0)
        return gut("angenommen", programm_id)

    if aktion == "loeschen":
        grund = programm_pflege_grund(zeile, programm_id, now_ts)
        if grund is not None:
            return ab(grund)
        store.programm_loeschen(device_key, programm_id)
        return gut("angenommen", programm_id)

    if aktion == "dauer_uebernehmen":
        vorschlag = programm_vorschlag(store.get_program_state(device_key, programm_id))
        if vorschlag["vorschlag_min_bis"] is None:
            return ab("kein_vorschlag")
        felder = {"dauer_min_von": vorschlag["vorschlag_min_von"], "dauer_min_bis": vorschlag["vorschlag_min_bis"]}
    elif aktion == "aendern" and not felder:
        return ab("nichts_zu_aendern")

    alt = eintrag or {"name": None, "stellung": None, "dauer_min_von": None, "dauer_min_bis": None}
    neu: dict[str, Any] = {}
    if "name" in felder or aktion == "anlegen":
        name = str(felder.get("name") or "").strip()
        if not name:
            return ab("name_leer")
        if name.casefold() == FOXPLUGS_RESET_ALLE.casefold():
            return ab("name_reserviert")
        andere = [z for z in programmliste(device_key) if eintrag is None or z["id"] != eintrag["id"]]
        if any(z["name"].casefold() == name.casefold() for z in andere):
            return ab("name_doppelt")
        if any(z["id"].casefold() == name.casefold() for z in programmliste(device_key)):
            return ab("name_ist_kennung")
        neu["name"] = name
    if "stellung" in felder:
        neu["stellung"] = str(felder.get("stellung") or "").strip() or None
    werte = {}
    for feld in ("dauer_min_von", "dauer_min_bis"):
        if feld in felder:
            ok, wert = _pflege_dauer(felder[feld])
            if not ok:
                return ab("dauer_ungueltig")
            werte[feld] = wert
    if werte:
        von = werte.get("dauer_min_von", alt["dauer_min_von"])
        bis = werte.get("dauer_min_bis", alt["dauer_min_bis"])
        grund = _pflege_dauerpaar(von, bis)
        if grund is not None:
            return ab(grund)
        neu.update(dauer_min_von=von, dauer_min_bis=bis)

    if aktion == "anlegen":
        pid = store.programm_anlegen(device_key, neu["name"], neu.get("stellung"), neu.get("dauer_min_von"), neu.get("dauer_min_bis"))
        return gut("angenommen", pid)

    geaendert = {k: v for k, v in neu.items() if alt.get(k) != v}
    if not geaendert:
        return gut("unveraendert", programm_id)
    if "dauer_min_bis" in geaendert or "dauer_min_von" in geaendert:
        if programm_lauf_laeuft(zeile, programm_id):
            if _number(eintrag.get("lauf_wahl_at")) is None or _number(eintrag.get("lauf_wahl_at")) != _number(zeile.get("selected_program_at")):
                geaendert.update(lauf_dauer_min_bis=eintrag["dauer_min_bis"], lauf_wahl_at=_number(zeile.get("selected_program_at")))
        else:
            geaendert.update(lauf_dauer_min_bis=None, lauf_wahl_at=None)
    store.programm_setzen(device_key, programm_id, quelle="betreiber", **geaendert)
    return gut("angenommen", programm_id)


# ======================================================================
# NACHARBEIT M3 (16.09.2026, Gegenpruefung an d489805): DIE AUFGABE-MELDUNG HAELT DEN ZUSTANDSUEBERGANG NICHT AN
#
# BEFUND. Die Meldung "ließ sich nicht starten" (persistent_notification, gave_up) ging im Takt VOR set_device_state
# hinaus. Warf sie - dauerhaft, etwa weil der Dienst fehlt -, nahm der except-Zweig der Absicherung D das ganze Geraet
# mit: die Zeile blieb running bei ausgeschalteter Dose, der naechste Takt kam ueber fehlstart_nach_aus (N4) wieder zur
# Aufgabe, meldete wieder, warf wieder - jeder Takt ein Fehler und ein neuer Meldeaufruf, fuer immer. Vor N4 kam dasselbe
# Geraet ab Takt 2 stabil auf idle (der Zweig "von aussen aus" meldet nicht).
#
# DIE REGEL. Die Meldung geht ueber startfehler_meldung_sicher: wirft sie, steht eine Fehlerzeile mit device_key im Log,
# und der Takt macht weiter - Geraetezeile schreiben, Kachel rechnen. Der Zustandsuebergang haengt damit nicht mehr am
# Gelingen der Meldung. Die Meldung selbst kommt in diesem Fall NICHT nach (sie wird nicht erneut versucht): der Uebergang
# nach idle ist gespeichert, und die Logzeile "giving up" davor steht schon. Gepinnt ueber mehrere Takte in der Suite.
#
# DIE ZWEITE SCHMALE LAGE (benannt, nicht behoben): die Dose wird VOR Ablauf der Anlaufkarenz von aussen ausgeschaltet
# (running, powered_at gesetzt, noch kein Laufbeginn), und set_device_state wirft ueber die Karenz hinaus. Ohne den
# Schreibfehler haette der erste Takt "von aussen aus" gesehen und idle gespeichert. Mit ihm bleibt die Zeile running,
# bis die Karenz um ist - und dann nimmt fehlstart_nach_aus die Lage fuer einen Fehlstart: armed mit failed_start_count 1
# und Neuversuch (oder nach dem letzten Versuch idle mit Aufgabe-Meldung). Ein Mensch, der die Maschine absichtlich
# abgeschaltet hat, bekommt sie also nach der Wartezeit des Neuversuchs wieder eingeplant. Voraussetzung ist ein
# Schreibfehler, der die ganze Karenz (Spuelmaschine 20 min, Waschmaschine 15 min) ueberdauert; ungepinnt.
# ======================================================================
def startfehler_meldung_sicher(hass: Any, device_key: str, domain: str, service: str, data: dict[str, Any], blocking: bool = True) -> bool:
    """services.call fuer die Aufgabe-Meldung - wirft nie. True, wenn der Aufruf ohne Ausnahme zurueckkam (M3)."""
    try:
        hass.services.call(domain, service, data, blocking=blocking)
        return True
    except Exception as fehler:  # noqa: BLE001 - die Meldung darf den Zustandsuebergang nicht anhalten
        try:
            _LOGGER.error("FOXplugs: Meldung fuer %s nicht zugestellt (%s.%s): %s: %s", device_key, domain, service,
                          type(fehler).__name__, fehler)
        except Exception:  # noqa: BLE001
            pass
        return False


# ======================================================================
# BETREIBERENTSCHEIDUNG 19.09.2026: PROGRAMM UND KNITTERSCHUTZ GETRENNT
#
# Auftrag: ist ein Lauf fertig, geht die Dose aus. Fertig heisst: zum ECHTEN Programmende,
# nicht nach dem Knitterschutz - und bei fertig geht die Dose aus, das beendet den Knitterschutz. Bis hierher war beides
# eine offene Entwurfsfrage (MIN_CREDITED_CYCLE_MINUTES, PROFILE_WAITS_FOR_DRYER).
#
# BEFUND (Vermessung 19.09.2026, nur lesend: Live-Recorder mode=ro, Recorderauszug vom 16.09. - im Ueberlapp 1332 von 1332
# Zeilen ms-gleich -, washdata-Spuren, Store mode=ro; Rohlesungen der sieben Laeufe unveraendert in
# tests/fixtur_trockner2_nachlauf.py). Der Knitterschutz von Trockner 2 ist eine Folge von Stoessen: Trommel 67-106 W fuer
# 12-42 s, eine Delle 2-4 W fuer 3-7 s, ein Auslauf 8,6-9,8 W fuer 14-22 s, dazwischen 213-241 s Ruhe - rund alle 4:20 min,
# bis die Tuer aufgeht (12.09.: nach 60,7 min von selbst zu Ende). Jeder Stoss stellte die Ruheuhr zurueck: das Laufende
# kam 22,0 bis 66,2 min nach dem echten Programmende, und gutgeschrieben wurde Programm PLUS Nachlauf (tr2-07 steht bei
# 59,98 min fuer ein Zeitprogramm 30). Das Nachspiel der Regel davor trifft die Gutschriften im Store auf 0,001-0,17 s.
#
# DIE REGEL (nachlauf_ruhe, nachlauf_ende_erlaubt), nur fuer die Profile in PROFILE_NACHLAUF_STOESSE:
#   - Eine Auslenkung ueber dem Band (Grundlast + STANDBY_FLAT_BAND_W; von der ersten Lesung darueber bis zur ersten wieder
#     darin) von hoechstens NACHLAUF_STOSS_MAX_S (D = 60 s) und hoechstens NACHLAUF_STOSS_MAX_W (P = 150 W) stellt die
#     Ruheuhr NICHT zurueck. Die Ruhe beginnt also am echten Programmende und laeuft durch die Stoesse.
#   - Eine laengere oder hoehere stellt zurueck wie davor, in dem Augenblick, in dem sie es wird: bei der ersten Lesung
#     ueber P, bei der ersten Lesung ueber dem Band nach Beginn + D - und, wenn die Lesungen das nicht zeigen (der Sensor
#     meldet nur Aenderungen), spaetestens bei der ersten Lesung wieder im Band nach mehr als D: dann beginnt die Ruhe dort.
#     Sie ist damit Arbeit wie davor: die Gutschrift reicht bis zum Beginn der Ruhe NACH ihr.
#   - Ein Ende gilt nur, waehrend die letzte Lesung im Band liegt (nie mitten in einer Auslenkung) UND diese Strecke im
#     Band schon NACHLAUF_BAND_MIN_S (Q = 30 s) dauert.
#   Fuer jedes andere Profil ist nachlauf_ruhe Zeichen fuer Zeichen der Ausdruck davor ((ruhe or now) im Band, sonst None)
#   und nachlauf_ende_erlaubt immer True; das Ergebnis bekommt dort keinen neuen Schluessel.
#
# DIE ZAHLEN (gemessen, Abstand zu beiden Raendern):
#   D  muss ueber der laengsten Trommel-Auslenkung liegen (41,7 s; ganzer Stoss samt Auslauf, wenn die Dellenlesung fehlt,
#      46,6 s): nominal x1,44 / x1,29. Darunter liegen muss nichts - keine Trommelphase im Programm beginnt aus dem Band.
#      D = 30 versagt am 08.09. (erster Stoss 32,8 s), D = 45 liegt nur 3,3 s ueber 41,7 s und unter 46,6 s.
#      WIRKSAM ist D groesser als 60 s, und das ist die Zahl, die zaehlt (Nacharbeit 23.09.2026, Befund 2): nachlauf_ruhe
#      misst die Dauer einer Auslenkung zwischen LESUNGEN (now_ts - ruhe_stoss_seit), nicht ihre echte Dauer. Die erste
#      Lesung darin faellt bis zu einen Takt nach dem Beginn, die letzte bis zu einen Takt vor dem Ende; geduldet wird also
#      eine echte Auslenkung bis rund D + ein Takt. Gemessen am echten Schritt im 20-s-Raster ueber vier Phasenlagen des
#      Rasters (Suchbegriff "23.09. Nacharbeit Knitterschutz B2"): 60 s in allen vier geduldet, 61 und 65 s in drei, 70 s in
#      zwei, 75 s in einer, ab 79 s in keiner. Die wirksame Marge ueber 41,7 / 46,6 s ist damit x1,8 / x1,6, und sie zeigt in
#      die TOLERANTE Richtung: eine echte Arbeitsphase bis 75 s wird geschluckt. Fuer Trockner 2 heute folgenlos (keine
#      Lesung im Band waehrend eines Programms, siehe die Gefahrenseite unten), aber die Sicherheitsbegruendung ruht darauf.
#   P  muss ueber der hoechsten Stoss-Spitze liegen (106,2 W, x1,41) und unter der ersten Verdichterlesung nach jeder
#      Trommelphase im Programm (>= 258,7 W, x1,72). P = 200 gibt auf allen Daten dasselbe, aber nur x1,29 zum Verdichter.
#   Zeit: in KEINEM Hauptprogramm liegt eine Lesung im Band (7 Laeufe sekundengenau, 18 washdata-Einzelprogramme mit ~59 s
#      Abtastung; tiefster Wert 26,4 W) - die Ruheuhr laeuft vor dem Programmende nie, der Abstand ist die volle Haltezeit.
#   Q  schliesst eine zusammengesetzte Lage, die es vorher nicht gab: ein neues Programm in den letzten ~34 s vor Ablauf der
#      Haltezeit fiele mit seiner 1,2-W-Delle (Startfolge 15.09., 5,9 s) ins Ende - ohne Q an 34 von 901 Einfuegepunkten,
#      mit Q = 30 s an keinem. Einzige Delle in sieben Startfolgen: 5,9 s (x5,1). Kosten: hoechstens 0,8 min Ende (10.09.).
#   Ergebnis am Nachspiel: jeder der sieben Laeufe endet 5,00 bis 5,83 min nach dem echten Programmende, keiner vorher, und
#   gutgeschrieben wird die reine Programmdauer. Die Spanne haengt an der TAKTBASIS, und die drei Zahlen sind verschieden
#   (nachgemessen 23.09.2026, Befund 4; Suchbegriff "23.09. Nacharbeit Knitterschutz B3"): ereignisgenau ohne Taktverzug
#   5,00 bis 5,83 min, im reinen 20-s-Raster 5,01 bis 6,59 min, mit einem Takt je Lesung 5,02 bis 8,12 min. Die Zeilen der
#   Suite fahren die VEREINIGUNG beider Raster (feiner als jedes einzelne) und messen dort 5,0 bis 6,3 min - diese Zahl gilt
#   also fuer die Vereinigung, nicht fuer die beiden Basen einzeln. Richtung immer spaeter, nie frueher.
#   In der Suite am ECHTEN Schritt nachgefahren (Suchbegriff "19.09. Knitterschutz"), auf dieser Vereinigung: Gutschrift auf
#   die Lesung genau das Programmende, Energie 0,194 / 0,489 / 0,204 / 0,286 kWh fuer die vier zugeordneten Laeufe (Regel
#   davor 0,196 / 0,492 /
#   0,205 / 0,289). Mit der Regel davor liefert derselbe Schritt genau das Nachspiel "heute" (Wirkungskontrolle).
#
# WO SIE GILT - alle drei Ruheuhren des Moduls, dieselbe Funktion:
#   running                 Laufende mit Aus und Gutschrift (_step_device). Das Ende SCHALTET AUS wie davor - jetzt eben
#                           rund 5 min nach dem Programmende, und damit endet der Knitterschutz (gewollt).
#   calibrating_learning    das Ende eines Lernlaufs; nach dem fuenften schaltet es aus wie davor.
#   handlauf_fortschreiben  das Ende des Handlauf-Merkers in idle - und damit alles, was ihn liest (Sperre, Abbrechen, Kachel,
#                           Fertigmeldung "hand"). profile reist dafuer wie programmzeile durch jeden Merker-Leser eines
#                           Takts (gepinnt am Syntaxbaum): ein Leser ohne profile saehe den Merker nach der Regel davor.
# Das Geruest daran aendert sich nicht, es bekommt nur den erhaltenen Ruhebeginn: lauf_ruhe_ab zaehlt die Mindestdauer
# weiter ab Laufbeginn, lauf_nach_takt merkt als Gutschriftende (lauf_gutschrift_bis) das Programmende, die Arbeit wird bei
# stehendem Gutschriftende in JEDEM Takt gewischt (die Ruhe ist ja ueber der Haltezeit), ein Stoss erreicht also nie
# LAUF_WIEDER_SEKUNDEN und macht nichts wieder auf; lauf_energie_wartet/_verworfen/_ruht nehmen die Stoesse wie davor aus der
# Energie. last_cycle_ended_at und beendet_um der Fertigmeldung sind damit das Programmende.
#
# SCHALTEN, geprueft: running und das Einlernen schalten am Ende aus wie davor. Der Handlauf in idle schaltet am Ende des
# Merkers NICHT - _step_device fasst die Dose dort nie an, und daran aendert dieser Bau nichts. Die EINZIGE Stelle, die den
# Merker in einen Schaltbefehl uebersetzt, ist die Sperre (sperre_takt, nur scharf, nur idle): sie schaltet nach dem Merker
# (und ihrer Gnadenfrist) aus - mit dieser Regel entsprechend frueher: gesperrt und ohne Wahl 5,0 bis 8,1 min nach dem
# Programmende statt nach dem Knitterschutz (ALT +22,3 bis +48,4 min, in zwei von sieben Spuren gar nicht). Die Zahl haengt
# wie oben an der Taktbasis: je Lesung 5,02 bis 8,12 min, im 20-s-Raster 5,01 bis 6,59 min, auf der Vereinigung 5,0 bis 6,3
# min (nachgemessen 23.09.2026, Befund 5). OFFENE BETREIBERFRAGE, in der Suite beide Haelften gepinnt (Suchbegriff "OFFENE
# FRAGE Sperre"); an der Anlage ist die Sperre fuer Trockner 2 nicht scharf (sperre_aktiv NULL, lesend geprueft 23.09.2026 -
# Spuelmaschine und beide Waschmaschinen stehen auf 1), die Lage tritt dort heute nicht ein, wird aber in dem Augenblick
# scharf, in dem der Betreiber die Sperre fuer den Trockner setzt. Dass idle selbst nie schaltet, ist an allen sieben Spuren
# gepinnt, mit und ohne die Regel.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - Andere Profile. Die Spuelmaschine kennt Ruhe mit kurzen Auslenkungen MITTEN im Programm (13.09. 13:09-13:12, 1,7-31 W),
#     die Waschmaschinen Ruhen bis 37,8 min (WM1-Eco, washdata 05.06.) - dort schnitte diese Regel. Nicht anwenden, ohne zu
#     messen; PROFILE_NACHLAUF_STOESSE ist deshalb eine Menge mit einem Eintrag.
#   - Andere Trockner. P ist eine absolute Zahl und damit eine Eigenschaft DIESES Geraets: Trockner 1 (nicht in FOXplugs,
#     nur nachgespielt) stoesst mit bis 300,8 W - P = 150 wirkt dort nicht (Verhalten wie davor), schneidet aber nichts. Ein
#     P von 25 % der gelernten Spitze passte an beiden; nicht gebaut, weil nur nachgespielt.
#   - DIE FAMILIE "laufendes Programm pausiert" (R-VORRANG). Am 19.09. stand hier nur, die Gefahrenseite sei durch ABWESENHEIT
#     belegt. Nachgemessen 23.09.2026 (Befund 1 der Sicherheits-Gegenpruefung; Suchbegriff "23.09. Nacharbeit Knitterschutz
#     B1"), am echten Schritt, mit der eigenen Knitterschutz-Strecke jedes Laufs mitten in SEIN eigenes Programm verpflanzt:
#       (a) Haelt die Maschine in der Pause ihren Strom, schneidet die Regel NICHT. Dieselbe Strecke auf 7 / 9,5 / 12 /
#           26,4 W gehoben: in allen 28 Lagen (sieben Laeufe x vier Pegel) kommt kein Aus vor dem Wiederanlauf. Das traegt
#           allein die BANDKANTE, und zwar genauso wie VOR dem Umbau - nicht die D/P-Duldung. Bis zum 23.09.2026 stand hier
#           als Begruendung "weil eine Auslenkung ueber D zuruecksetzt wie davor"; das ist die falsche Ursache, die Duldung
#           kommt in (a) nie zum Tragen (berichtigt 23.09.2026, eigene Nachmessung am echten Schritt): bei einer Pause auf
#           7 W bleibt in JEDEM Takt bis zum Wiederanlauf der Ruhebeginn None und bleiben beide Stossfelder None, und mit
#           leerem PROFILE_NACHLAUF_STOESSE ist die Taktfolge bis dahin Zeichen fuer Zeichen dieselbe. Das gilt ohne jeden
#           Abstand zur Kante: 5,351 W (ein Tausendstel darueber) haelt in allen sieben Laeufen, die Bandkante selbst
#           (5,35 W - sie zaehlt als Band) schneidet in allen sieben, und zwischen 5,351 und 26,4 W aendert sich nichts
#           mehr. Wirkungskontrolle am selben Messstand: dieselbe Strecke ROH (Tiefstandby) schneidet mit der Regel in allen
#           sieben 1037,8 bis 1731,3 s vor dem Wiederanlauf, dort laeuft die Ruhe und die Taktfolge ist verschieden - der
#           Messstand misst also. Der gemessene Programm-Boden dieser Maschine ist 9,5 W, die Bandkante 5,35 W; ein Pegel in
#           dieser Hoehe ist damit Arbeit. Dass eine Pause DIESES Trockners dort liegt, ist damit nicht belegt - nur, dass
#           die Regel sie halten WUERDE, wenn sie dort liegt (siehe (c)).
#       (b) Mit gueltiger Wahl traegt die MINDESTDAUER den Riegel: in allen vier zugeordneten Laeufen kommt auch gegen die
#           rohe Verpflanzung kein Aus vor dem Wiederanlauf. Der Befund gilt also nur fuer Laeufe OHNE gueltige Wahl (drei
#           der sieben Laeufe der Fixtur haben keine).
#           GELTUNGSBEREICH, und er ist eng (berichtigt 23.09.2026, eigene Nachmessung): (b) gilt nur, solange die gelernten
#           Programmdauern den Knitterschutz noch ENTHALTEN, also mit den heutigen Anlagenzeilen (tr2-07 59,98 / tr2-03
#           105,91 min). Mit GEHEILTEN Werten - genau dem, was diese Regel ab jetzt gutschreibt - faellt der Riegel weg. Am
#           echten Schritt gemessen, je Lauf die Programmzeile auf die reine Dauer dieses Laufs gesetzt, sonst die rohe
#           Verpflanzung wie in B1: 08.09. tr2-07 (gelernt dann 29,43 min) schneidet 296,9 s vor dem Wiederanlauf, 19.09.
#           tr2-07 (40,19 min) 191,3 s; 15.09. tr2-07 (29,79 min) liegt mit 2,2 s knapp auf der anderen Seite (kein Aus,
#           aber auf der Messerschneide - ohne die Nenndauer sind es 5,0 s DIESER Seite), und nur 13.09. tr2-03 (62,83 min)
#           bleibt mit 2327,3 s Abstand heil. Mit den heutigen Zeilen dagegen kein Aus in 4 von 4. Fuer tr2-07 haelt dabei
#           nicht der gelernte Wert, sondern die NENNDAUER: "Zeitprogramm 30" gibt 30,0 min, und lauf_programmdauer_min
#           nimmt die groessere von beiden - unter 30,0 min heilt die Mindestdauer dieses Programms also gar nicht. (b) ist
#           damit eine Absicherung mit VERFALLSDATUM und kein Riegel: sie verfaellt mit den ersten geheilten Zeilen, je
#           Programm einzeln. NICHT in der Suite gepinnt (B1b faehrt die heutigen Zeilen); diese Zahlen sind eine
#           Handmessung vom 23.09.2026 und decken nichts.
#       (c) Der Rest ist eine WETTE, und sie steht hier als Wette: faellt die Maschine in der Pause zwischen den Stoessen ins
#           Band (1,0-1,2 W) und taktet dabei im Knitterschutz-Rhythmus, dann endet der Lauf 15 bis 29 min VOR dem
#           Wiederanlauf, und die Dose geht aus (die Regel davor schneidet dort in zwei von sieben Spuren auch, aber erst 23
#           bis 38 s davor). Keine Regel auf der LEISTUNGSSPUR kann die beiden trennen: die Eingabe ist Zeichen fuer Zeichen
#           der eigene Knitterschutz dieser Maschine. Die Regel wettet darauf, dass eine solche Spur der Knitterschutz IST -
#           belegt ist das durch 0 von 910 Lesungen im Band waehrend eines der sieben sekundengenauen Programme (tiefster Wert
#           dort 9,5 W, Bandkante 5,35 W; dazu 18 washdata-Programme mit ~59 s Abtastung, tiefster Wert 26,4 W) und dadurch,
#           dass der Knitterschutz erst NACH dem Programmende anlaeuft.
#           NICHT gemessen ist eine Pause dieses Trockners - keine der 25 Spuren hat eine. OFFENE BETREIBERFRAGE: entweder
#           die Wette bleibt, oder die Duldung braucht eine gueltige Wahl (dann traegt (b) sie, und ohne Wahl gilt die Regel
#           davor - heute wuerde die Entscheidung dann bei drei der sieben Laeufe nicht ankommen).
#     Die strukturelle Zusicherung davor - JEDES Lebenszeichen ueber dem Band haelt den Lauf offen - gilt fuer das Profil
#     dryer nicht mehr. Bis zum 23.09.2026 stand hier, an ihre Stelle traeten (a) plus (b) plus die Wette (c). Nach der
#     Nachmessung sind das nicht drei Saeulen: (a) ist keine, denn dort traegt die Bandkante, die auch vor dem Umbau schon
#     trug - die Regel aendert an dieser Lage nichts. Der Ersatz ist (b) plus die Wette (c), und (b) verfaellt mit den
#     ersten geheilten Lernwerten. Wer die Luecke schliessen will, muss also an (c) heran (Duldung nur mit gueltiger Wahl,
#     die offene Betreiberfrage dort) - und dann traegt (b) sie nur noch, solange sie nicht geheilt ist.
#   - Programme ohne sekundengenauen Lauf: Schranktrocken, Buegeltrocken, Extratrocken, Schonprogramm, Zeitprogramm 10. Das
#     Zeitprogramm 10 misst rein voraussichtlich knapp unter MIN_CREDITED_CYCLE_MINUTES und wird verworfen (keine
#     Fertigmeldung, die Dose geht trotzdem aus) - Herleitung dort.
#   - Die Mindestdauer bleibt, und damit kommt "wenn fertig ist dann aus" bei einem Lauf MIT Wahl nur so weit an, wie die
#     gelernte Dauer es zulaesst: der Lauf endet fruehestens Laufbeginn + Programmdauer + Haltezeit. Bis zum 23.09.2026
#     stand hier, sie komme dort "GAR NICHT AN" - das war aus EINEM Lauf (13.09., tr2-03) verallgemeinert und ist falsch
#     (berichtigt 23.09.2026, eigene Nachmessung am echten Schritt mit den heutigen Anlagenzeilen). Es haengt am Verhaeltnis
#     der gelernten Dauer zu diesem Lauf: liegt Laufbeginn + Mindestdauer + Haltezeit noch IM Knitterschutz, dann kommt die
#     Entscheidung schon heute an. Gemessen als Abstand des Endes zum echten Programmende, neue Regel gegen die Regel davor:
#     19.09. mit tr2-07 (gelernt 59,98 min) 24,83 min statt 47,16 min - 1340,0 s frueher; 08.09. (35,75 min), 13.09.
#     (48,26 min) und 15.09. (35,22 min) auf dieselbe Sekunde wie davor (0,0 s). Bei EINEM der vier zugeordneten Laeufe
#     kommt sie also heute an, bei drei nicht. Am 13.09. mit der echten Zeile tr2-03 (105,91 min) endet der Lauf mit der
#     Regel zur GLEICHEN Zeit wie mit der Regel davor (Unterschied hoechstens ein Takt) - verschieden ist DORT nur die
#     Gutschrift, 62,83 min reine Dauer gegen 105,91 min mit Nachlauf; genau das und nur das pinnt B4.
#     Lesend an der Anlage am 23.09.2026 (mode=ro, /config/.storage/foxcore_foxplugs_state.db, foxplugs_program_state):
#     fuenf Trockner-Programmzeilen - tr2-02 76,90 / tr2-03 105,91 / tr2-04 261,39 / tr2-06 81,14 / tr2-07 59,98 min. Die
#     Spalte heisst updated_at_utc und ist UTC; hier in Berliner Zeit (CEST, +2 h) umgerechnet, weil die Uhrzeiten bis zum
#     23.09.2026 als UTC-Werte hier standen und sich wie Ortszeit lasen: tr2-02 04.09. 22:35, tr2-03 13.09. 16:48, tr2-04
#     21.09. 17:24, tr2-06 23.09. 16:02 (14:02:49Z), tr2-07 19.09. 18:38 (16:38:01Z). "Alle mit Vor-19.09.-Werten" war die
#     falsche Zahl: nur ZWEI der fuenf Zeilen wurden vor dem 19.09. geschrieben, DREI am 19.09. oder danach, die letzte
#     heute. Den Knitterschutz enthalten sie trotzdem alle fuenf, und zwar aus einem anderen Grund: die Integration, die sie
#     schreibt, ist auf der Anlage noch der Stand vom 16.09.2026 18:26 CEST (/config/custom_components/foxcore/ha_foxplugs.py,
#     ohne nachlauf_ruhe - gemessen 23.09.2026), diese Regel ist dort nicht ausgeliefert. Die Verschmutzung waechst weiter,
#     solange das so ist. Die Werte HEILEN SICH ueber die naechsten Laeufe selbst, weil die Gutschrift jetzt die reine Dauer
#     ist (cycles_logged_json fuehrt bis zu fuenf Laeufe je Programm) - aber langsam, und nur dort, wo gewaehlt wird. Bis
#     dahin wirkt die Entscheidung nur bei Laeufen OHNE Wahl und bei dem einen Lauf mit Wahl, dessen Mindestdauer-Ende im
#     Knitterschutz liegt. Die Heilung ist dabei nicht nur Aufraeumen: mit ihr verfaellt die Absicherung (b) des R-VORRANGs
#     oben, sie oeffnet also die Pausenlage. Die Berichtigung ist KEIN Teil der Integration; der Weg dafuer steht aber schon
#     darin und braucht kein neues Skript: der Dienst reset_foxplugs_learning mit programm=<Kennung> ruft store.reset_program
#     und loescht GENAU diese Programmzeile (nicht die Geraetezeile, nicht die Grundlast, kein calibrating_standby;
#     abgelehnt waehrend eines Laufs, reset_verweigerungsgrund). Der naechste Lauf dieses Programms lernt dann die reine
#     Dauer. Das einmalige Korrekturskript der Vermessung 19.09. ist verloren und wird NICHT nachgebaut - es haette die
#     Rohlesungen neu aus dem Recorder gelesen, und reset_program leistet dasselbe ohne neuen Code. Betreiberfreigabe, nicht
#     Teil dieser Auslieferung.
#   - Takt: das Ende faellt auf den ersten Takt ab dem exakten Ende (20-s-Takt, dazu <= 2 s nach jeder Lesung), der im Band
#     liegt und Q erfuellt. Liegt der naechste Takt schon in einem Stoss, wartet er Stoss und Q ab - hoechstens D + Q + ein
#     Takt spaeter (13.09.: exakt 16:04:44,60, naechster Takt 16:04:50,06 im Stoss, Ende 75,6 s spaeter). Nie frueher.
#   - Handlauf in idle: nach dem Ende des Merkers setzt der naechste Stoss (ab _arm_cutoff_threshold_w = 10 W) einen NEUEN
#     Merker, der 5 min spaeter wieder endet - alle rund 4:20 min, bis zu einer Stunde lang. Gemessen 23.09.2026 (Befund 6):
#     der Merker ZERFAELLT in 3 bis 8 Merker je Nachlauf, davor war es genau einer. Die Kachel zeigt dann wiederholt einen
#     Handlauf; er ist kuerzer als MIN_CREDITED_CYCLE_MINUTES und meldet nicht (an allen sieben Spuren genau EINE
#     Fertigmeldung, davor keine am 10. und 12.09.), und geschaltet wird in KEINEM Takt aus idle, in beiden Fassungen.
#     Bedienfolge, am echten abbrechen_nach_takt gemessen: in den Takten, in denen kein Merker mehr steht, raeumt Abbrechen
#     die Programmwahl weg und schaltet aus (kein Lauf mehr), wo sie davor durch den ganzen Knitterschutz stehen blieb
#     (Betreiberentscheidung 13.09.2026). Keine Schaltfolge, aber eine Anzeige- und Bedienfolge.
#   - Ohne Lesung (Dose unavailable) aendert sich nichts; ein Ende in einem solchen Takt gilt nur, wenn die letzte Lesung im
#     Band lag und Q erfuellt ist - wie davor zaehlt eine Luecke zwischen zwei Lesungen im Band als Ruhe.
#   - Zusammengesetzt, nicht gemessen: macht eine echte Wiederaufnahme (ueber P oder laenger als D) bei stehendem
#     Gutschriftende die Ruhe neu auf, zaehlen die Stoesse in deren ersten 5 min zur Arbeit (hoechstens zwei). In den Spuren
#     kommt keine Lesung ueber P nach einem Programmende vor.
#   - Die neuen Spalten ruhe_stoss_seit und ruhe_band_seit (foxplugs_store.py, Dateiende) fehlen in einer Zeile von davor:
#     ein Lauf, der ueber die Auslieferung laeuft, nimmt den gespeicherten Ruhebeginn als Beginn der Strecke im Band.
#   - Die Laden-Frist (laden_frist_lauf_haelt, A1) fragt die Haltezeit weiter ohne Q und ohne "im Band" - fuer den Trockner
#     ohne Belang, er hat keine Laden-Wartezeit (PROFILE_RUNS_IMMEDIATELY: "Laden" schaltet ein und geht nach running).
# ======================================================================
NACHLAUF_SPALTEN = ("ruhe_stoss_seit", "ruhe_band_seit")


def nachlauf_ruhe(
    zeile: dict[str, Any] | None, profile: str, ruhe: Any, power_w: float, now_ts: float, band_w: float
) -> tuple[Any, dict[str, Any]]:
    """Der Ruhebeginn nach DIESER Lesung und die geaenderten Stossfelder - EINE Regel fuer alle drei Ruheuhren.

    ruhe ist der Ruhebeginn VOR der Lesung (below_baseline_since bzw. handlauf_ruhe_seit), band_w die Bandgrenze. Nur mit
    Lesung und laufendem Lauf aufzurufen - das prueft der Aufrufer wie davor. Ausserhalb von PROFILE_NACHLAUF_STOESSE der
    Ausdruck davor und {}; sonst ruhe_stoss_seit (Beginn der offenen Auslenkung) und ruhe_band_seit (Beginn der Strecke im
    Band), nur was sich gegen zeile aendert. Rein.
    """
    im_band = power_w <= band_w
    if profile not in PROFILE_NACHLAUF_STOESSE:
        return ((ruhe or now_ts) if im_band else None), {}
    z = zeile or {}
    ruhe_ts, stoss = _number(ruhe), _number(z.get("ruhe_stoss_seit"))
    zu_lang = stoss is not None and now_ts - stoss > NACHLAUF_STOSS_MAX_S
    if im_band and (ruhe_ts is None or zu_lang):
        neu_ruhe, neu = now_ts, {"ruhe_stoss_seit": None, "ruhe_band_seit": now_ts}  # die Ruhe beginnt hier (neu), wie davor
    elif im_band:
        band = now_ts if stoss is not None else _number(z.get("ruhe_band_seit"))
        neu_ruhe, neu = ruhe, {"ruhe_stoss_seit": None, "ruhe_band_seit": ruhe_ts if band is None else band}
    elif ruhe_ts is None or zu_lang or power_w > NACHLAUF_STOSS_MAX_W:
        neu_ruhe, neu = None, {"ruhe_stoss_seit": None, "ruhe_band_seit": None}  # Arbeit: zurueck wie davor
    else:
        neu_ruhe, neu = ruhe, {"ruhe_stoss_seit": now_ts if stoss is None else stoss, "ruhe_band_seit": None}  # geduldet
    return neu_ruhe, {k: v for k, v in neu.items() if _number(z.get(k)) != v}


def nachlauf_ende_erlaubt(zeile: dict[str, Any] | None, profile: str, ruhe: Any, now_ts: float) -> bool:
    """Darf die Ruheuhr in DIESEM Takt ein Ende feststellen? Ausserhalb von PROFILE_NACHLAUF_STOESSE immer.

    Sonst nur ohne offene Auslenkung und mit NACHLAUF_BAND_MIN_S im Band. zeile ist die Zeile NACH diesem Takt; fehlt
    ruhe_band_seit (Zeile von vor dem 19.09.2026), gilt der Ruhebeginn. Die Haltezeit selbst prueft weiter der Aufrufer.
    """
    if profile not in PROFILE_NACHLAUF_STOESSE:
        return True
    z = zeile or {}
    if _number(z.get("ruhe_stoss_seit")) is not None:
        return False
    band = _number(z.get("ruhe_band_seit"))
    band = _number(ruhe) if band is None else band
    return band is not None and now_ts - band >= NACHLAUF_BAND_MIN_S


def nachlauf_leeren(zeile: dict[str, Any] | None) -> dict[str, Any]:
    """Die gesetzten Stossfelder auf None - fuer die Ausgaenge ohne Lauf. Fuer andere Profile stehen nie welche: {}."""
    z = zeile or {}
    return {k: None for k in NACHLAUF_SPALTEN if _number(z.get(k)) is not None}


# ======================================================================
# 23.09.2026 - DER HANDLAUF WIRD GEWERTET (A/A2), DIE PROGRAMMWAHL SETZT AUTOMATIK (B/B2)
#
# BETREIBERAUFTRAG: ein mit Jetzt gestarteter Lauf soll gewertet werden, die Steuerung war umstaendlich;
# nach der Programmwahl gilt immer Automatik, ausser man waehlt Jetzt.
#
# BEFUND (Recorder der Anlage, 16.-23.09.2026, alle 19 Fertigmeldungen, ungefiltert): 8 von 19 Laeufen (42 %) waren
# Handlaeufe, ALLE ACHT mit gueltiger Programmwahl, und keiner wurde gelernt. Die Dauer wurde dabei schon gemessen
# und ans Handy gemeldet - nur die Gutschrift fehlte. Energie und Spitze fehlten wirklich: _accumulate_cycle_energy
# stand an genau EINER Stelle, im running-Zweig; alle acht meldeten kwh None.
#
# DIE VIER ENTSCHEIDUNGEN (Betreiber, 23.09.2026 abends):
#   A   Ein von Hand gestarteter Lauf wird gewertet, WENN eine gueltige Programmwahl vorlag - Dauer, Energie und
#       Spitze wie bei einem Lauf, den FOXplugs selbst gestartet hat. Ohne Wahl bleibt er ungelernt.
#   A2  Nach einem GEWERTETEN Handlauf schaltet FOXplugs die Dose aus, wie nach seinen eigenen Laeufen. Ausdrueckliche
#       Betreiberwahl GEGEN meine Empfehlung; die Folge ist benannt: die naechste Ladung braucht dann wieder Strom.
#   B   Die Programmwahl setzt sofort Automatik; "Jetzt" ueberholt sie, "Termin" setzt eine Frist.
#   B2  Am Trockner (Profil dryer, kennt keine Automatik) gibt die Programmwahl Strom, wie "Jetzt". Ebenfalls
#       ausdrueckliche Betreiberwahl gegen meine Empfehlung.
#
# WIE A GEBAUT IST. handlauf_gutschrift ist ein VIERTER Schreiber von last_cycle_duration_s, aufgehaengt an
# fertig_handlauf_endet - derselben Funktion, an der die Fertigmeldung schon haengt. Alles Weitere erledigt der
# Block "Umbau Stufe 2" in _step_device von selbst, weil er sich an genau diesen Schluessel haengt; sein Kommentar
# laedt einen vierten Weg ausdruecklich ein. Der Aufruf steht deshalb VOR diesem Block und hinter dem setdefault von
# result["state"] - das ist keine Geschmacksfrage: fertig_handlauf_endet liest result["state"], und im idle-Zweig
# traegt result den Schluessel noch gar nicht (gemessen; woertlich nach dem urspruenglichen Bauplan gebaut haette A
# NIE gefeuert). Energie und Spitze zaehlt derselbe Zaehler mit, nur mit handlauf_seit als ausdruecklichem Anker,
# weil powered_at im Handlauf None ist (an allen vier Geraeten gemessen); stirbt der Merker ohne Gutschrift, leert
# handlauf_energie_leeren die drei Spalten, sonst leckt ein Zaehlerstand in den naechsten Lauf.
#
# WAS BEWUSST NICHT GEBAUT IST: ein Gutschriftende (lauf_gutschrift_bis) in idle. Der urspruengliche Bauplan nannte
# es eine Pflichtbeigabe gegen den Doppellauf vom 23.09. (WM2, zwei Waschgaenge unter EINEM Merker, 177,6 min). Eine
# gegnerische Pruefung hat es widerlegt, und ich habe es selbst nachgefahren: an der Fixtur der Suite ("16.09.
# Fertigmeldung Weg Handlauf mit Wahl", WM1 Eco wm1-07 mit EINER legitimen Einwirkpause von 38 min ab Minute 90)
# schreibt die Beigabe 90,0 min / 1,5 kWh gut statt 180,0 min / 2,335 kWh - sie halbiert jedes Langprogramm mit
# Innenpause. Die Trennlinie, mit der der Bauplan sie begruendete ("18 von 18 Laeufen unter 4,0 min innerer Ruhe"),
# stammt aus einem Fenster ohne ein einziges Eco- oder Langprogramm. Der Preis dafuer steht in der Zusicherung
# "23.09. A/A2 an den ECHTEN Lesungen der WM2": der Doppellauf wird als EIN Lauf ueber 177,6 min gelernt. Ein
# verschmolzener Lauf ist ein falscher Datenpunkt - aber ein halbierter Eco-Lauf ist zwei davon (falsche Dauer UND
# falscher Planungsbedarf), und er trifft jedes Mal, nicht einmal.
#
# DER TROCKNER-RIEGEL (zyklus_zu_kurz in handlauf_gutschrift). Im Nachlauf des Trockners dreht der Knitterschutz alle
# rund 4:20 min die Trommel; jeder Stoss liegt ueber der Merkerschwelle (10 W) und setzt einen NEUEN Merker, der
# 5 min spaeter wieder endet - der Merker ZERFAELLT in 3 bis 8 Merker je Trocknung (gemessen 23.09.2026, B5, an den
# sieben echten Spuren der Fixtur tests/fixtur_trockner2_nachlauf.py). Ohne Riegel waere jedes dieser Enden ein
# Gutschriftende: 19 zusaetzliche discarded_short_cycles ueber sieben Spuren und 3 bis 8 geloeschte Programmwahlen
# je Spur, wo heute 0 stehen - und die Wahl der naechsten Ladung, die der Bediener waehrend des Knitterschutzes
# trifft, waere binnen vier Minuten wieder weg.
#   GEMESSEN, warum die Dauer trennt und die Nachlauf-Spalten nicht: die Merker der SIEBEN echten Trocknungen dauern
#   20,1 / 30,4 / 252,7 / 30,5 / 63,3 / 30,5 / 40,4 min, die 31 Nachlauf-Merker derselben Spuren 0,20 bis 4,15 min.
#   MIN_CREDITED_CYCLE_MINUTES = 10 liegt mit Faktor 2,4 auf beiden Seiten dazwischen. Die Nachlauf-Spalten dagegen
#   trennen NICHT: die Strecke im Band am Merkerende ist bei den echten Laeufen 32,1-190,2 s und bei den
#   Nachlauf-Merkern 31,3-319,7 s, die Zahl der Takte mit offener Auslenkung 4-14 gegen 0-10 - beide Bereiche
#   ueberlappen vollstaendig. Deshalb haengt der Riegel an der Dauer und nicht an ruhe_band_seit/ruhe_stoss_seit.
#   Er ist dabei KEINE neue Zahl: fertigmeldung_nach_takt zieht dieselbe Grenze im Handlauf-Zweig schon heute, und
#   die ausgelieferte Suite pinnt an genau diesen sieben Spuren "genau EINE Fertigmeldung je Lauf". A feuert also
#   genau dort, wo heute die Fertigmeldung feuert, und nirgends sonst.
#   FOLGE, ausgesprochen: ein echter Handlauf unter 10 min wird in idle auch nicht als discarded_short_cycles
#   gezaehlt, waehrend derselbe Lauf in running gezaehlt wuerde. Das ist Absicht - die idle-Population enthaelt
#   Knitterschutz-Rauschen, die running-Population nicht, weil FOXplugs dort am Laufende abschaltet. Zeichengleich
#   mit dem Stand davor ist es ohnehin: bis heute zaehlte ein kurzer Handlauf gar nichts.
#
# DER R-VORRANG VON A2. Geschaltet wird nur nach einer GEWERTETEN Gutschrift, also nur mit gueltiger Wahl, und nur
# auf eine Lesung im Band. Das ist nicht Vorsicht, sondern die Messung: an den echten Lesungen der WM2 vom
# 23.09.2026 (tests/fixtur_wm2_doppelladung.py) endet der Merker OHNE Wahl um 11:55:54 - 79 s BEVOR die zweite
# Ladung ihre erste Lesung ab der Laufschwelle zieht (11:57:13). Ein Aus dort haette sie abgeschnitten (seit Regel P 27.09.: fuer GEMESSENE Programme gewollt, E1, Dateiende). MIT Wahl
# haelt lauf_ruhe_ab (die Mindestdauer aus der Programmwahl) den Merker bis 13:34:57, also bis beide Ladungen
# fertig sind; dort faellt das einzige Aus. Dazu bleibt ein Schaltbefehl, den derselbe Takt schon hat, unangetastet:
# ein "Laden", das im Gutschrifttakt ankommt, wird nicht in ein Aus verwandelt (manueller Eingriff, 18.09.2026).
#
# runs_without_program ZAEHLT KUENFTIG AUCH HANDLAEUFE OHNE WAHL. Damit stehen zwei Populationen in einer Zahl - bis
# heute zaehlte sie nur Laeufe aus dem running-Zweig (Stand der Anlage: 1 und 2 ueber Wochen). Meine Entscheidung,
# und der Grund steht beim Zaehler selbst: "ein VERGESSEN muss auffallen", und genau das Vergessen, das der Betreiber
# meint, ist der Handlauf ohne Wahl. Wer die Zahl deutet, muss wissen, dass ihre Geschichte ab dem 23.09.2026
# inhomogen ist.
#
# WIE B GEBAUT IST. befehl_felder ist die EINE Stelle, die betriebsart auf einen Wert setzt (Syntaxbaum-Riegel in der
# Suite); B ist dort ein Zweig. Damit wirkt es fuer alle Wege des Dienstes zugleich - Kartendialog, Ein-Tipp, die
# Automation "Sonne morgen" und jeden kuenftigen Aufrufer. Der Dienst mischt die Felder der Wahl UNTER die des
# ausdruecklichen Befehls, "Jetzt" und "Termin" ueberholen also im selben Aufruf. Zwei Dinge gehoeren dazu:
#   - "Termin" darf einen Automatik-Auftrag ueberholen (befehle_erlaubt). Sonst waere Termin unter B nach JEDER Wahl
#     nur noch ueber Abbrechen erreichbar - und das ist der Normalfall: waehlen, beladen, starten, und ERST DANN an
#     die Uhrzeit denken. Gegen einen stehenden Termin bleibt es "auftrag_laeuft", wie "jetzt" es auch haelt.
#   - Ob die WAHL neu ist und ob ihr AUFTRAG neu ist, sind zwei Fragen (__init__.py). Nur die erste stempelt
#     selected_program_at neu, an dem die Stromfrist der scharfen Sperre haengt. Dieselbe Wahl nach abgelaufener
#     Wartezeit gibt so wieder Strom, ohne dass aus einer Wiederholung in running oder im Handlauf ein Dienstfehler
#     wird: dort gibt befehl_felder {} zurueck.
#
# DIE KLAMMER, OHNE DIE A NICHT DICHT IST. Seit A ein Etikett lernt, darf es nicht mitten im Lauf angeheftet werden.
# Zwei Loecher waren offen und sind beide zu: befehle_erlaubt fragte den Merker mit "not wartet" (in einer
# Laden-Wartezeit war die Wahl also erlaubt, obwohl die Maschine schon lief), und der alte Dienst
# set_foxplugs_program prueft befehle_erlaubt ueberhaupt nicht.
#   EIN DRITTES LOCH, und es war das aus DIESEM Satz (24.09.2026, Befund der Schlusspruefung - hier nachgemessen):
#   "Am Trockner bleibt die Wahl im Merker erlaubt und ist trotzdem kein Etikett, denn B2 macht daraus sofort einen
#   FOXplugs-Lauf." Der zweite Halbsatz war mit der Nacharbeit desselben Tages falsch geworden - genau dort hat
#   befehl_felder das `if handlauf_laeuft(z): return {}` bekommen, damit B2 einen laufenden Handlauf NICHT mehr
#   uebernimmt. Damit blieb am Trockner eine Wahl uebrig, die reines Etikett ist und gelernt wird: ein 40-min-
#   Handlauf, bei Minute 20 bzw. 38 umgeschaltet, landete auf BEIDEN Dienstwegen mit 41,0 min und 1,334 kWh auf
#   tr2-05 "Zeitprogramm 10" (Nenndauer 10 min) statt auf tr2-07, und A2 fiel mit aus (ohne Umschalten turn_off bei
#   56:00, mit Umschalten kein Schaltbefehl - die kuerzere Programmdauer verschiebt lauf_ruhe_ab). Wasch- und
#   Spuelmaschine lehnten dieselbe Wahl in derselben Messung mit "handlauf" ab. Die Klammer gab es also schon; der
#   Trockner fiel durch sie, weil sie laden_sperrgrund fragte und das PROFILE_RUNS_IMMEDIATELY ausnimmt.
#   ZU: wahl_etikettiert_lauf fragt den MERKER und hat kein Profil-Argument mehr - eine profilabhaengige Antwort ist
#   dort nicht mehr ausdrueckbar (Betreiberregel 18.09.2026 "nicht geraetespezifisch bauen"). Der Gegenstand der
#   Frage ist der Gutschriftpfad, und der haengt am Merker. Unberuehrt: B2 gibt Strom, wenn NICHTS laeuft, und nach
#   dem Laufende ist die naechste Ladung wieder waehlbar. Nicht mitrepariert, benannt: die LAGE fuehrt ihre Stufe
#   weiter profilabhaengig, am Trockner steht im Handlauf also "bereit" auf der Kachel, waehrend der Knopf mit
#   "laeuft von Hand" ablehnt (Begruendung bei wahl_etikettiert_lauf).
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - Ein von Hand ABGEBROCHENER Lauf wird gelernt (19.09.2026, wm2-04, 32,8 min gegen 82 min Nenndauer). Das ist
#     bei automatik heute genauso; jede Schwelle dagegen waere eine geratene Zahl, und ein Tor gegen die Nenndauer
#     haette drei von elf FOXplugs-Laeufen mit zerstoert (die Zeitprogramme des Trockners halten ihre Nenndauer
#     nicht ein).
#   - Der Handlauf beginnt frueher als derselbe Lauf in running: der Merker faellt bei 10 W, der Zyklus bei 40 W.
#     Gemessen 42 s = 0,7 min an einem 42-min-Lauf. Nicht korrigiert - eine zweite Beginn-Definition waere eine
#     zweite Wahrheit.
#   - Die drei Energietore des running-Zweigs (lauf_energie_ruht, lauf_energie_wartet, lauf_energie_verworfen)
#     wirken in idle nicht: sie haengen alle an lauf_gutschrift_bis, und das steht dort nie (siehe oben). Der
#     Unterschied ist die Standby-Energie der Haltezeit und der Verlaengerung durch die Mindestdauer.
#   - Endet der Merker, weil die Dose bestaetigt AUS meldet, gibt es keine Gutschrift - wie es heute auch keine
#     Fertigmeldung gibt. In 8 von 8 gemessenen Handlaeufen ging die Dose erst NACH der Fertigmeldung aus, der
#     knappste Abstand war 4,0 min.
#   - B ist an planbaren Profilen ein echter Eingriff: FOXplugs gibt Strom, wartet auf den Programmstart, schneidet
#     ihn bei erkanntem Start ab (armed) und legt den Lauf in einen Block. Wer waehlt, belaedt und sofort startet,
#     sieht die Maschine also stehenbleiben, bis der Block kommt - das ist gewollt ("Automatik"), aber es ist die
#     Kehrseite desselben Auftrags, und "Jetzt" ist der eine Tipp dagegen.
# ======================================================================


# ======================================================================
# 23.09.2026 - NACHARBEIT ZUR GEGENPRUEFUNG DER BEDIENUNG (A2 BRAUCHT EINEN BELEG, A2 BRAUCHT MARGE)
#
# Zwei Gegenpruefungen (Linsen SICHERHEIT und LERNEN) haben an dem Block darueber 16 Befunde gemeldet. Jeder ist
# hier erst selbst nachgefahren worden; was davon eine Regelzeile geaendert hat, steht unten. Der schwerste Befund
# betraf A2, und er war echt.
#
# DER SCHNITT (SICHERHEIT/kritisch, reproduziert). A2 schaltete die Dose nach jeder gewerteten Gutschrift ab. Der
# Merker endet aber CYCLE_END_HOLD_MINUTES nach lauf_ruhe_ab, und lauf_ruhe_ab ist ohne bekannte Programmdauer der
# BLOSSE Ruhebeginn: bei einem Programm ohne Nenndauer und ohne Lernzeile endete er an einem 170-min-Lauf mit einer
# Innenpause ab Minute 30 jedes Mal bei Minute 35 - und A2 schaltete dort ab, waehrend die Maschine noch 135 min zu
# laufen hatte. Nachgefahren an drei Pausenlaengen (5,5 / 8 / 38 min), jedes Mal Aus bei Minute 35. Und die Sache
# koppelt zurueck: die Gutschrift schreibt dann 30 min in die Programmzeile, und mit dieser Zahl schneidet der
# naechste Lauf an derselben Stelle wieder.
#
# WIE ES JETZT GEHT: A2 verlangt ZWEI unabhaengige Zeugen dafuer, dass das Programm um ist.
#   (1) DIE EIGENE DAUER DES PROGRAMMS (programm_eigene_dauer_min): Nenndauer oder gelernte Programmzeile, nicht die
#       Geraetedauer. Die Geraetedauer ist als Ersatzmass richtig, solange sie den Merker nur LAENGER haelt - das ist
#       die vorsichtige Richtung. Zum Abschalten reicht sie nicht: die WM2 fuehrt fuer wm2-01 "Baumwolle" weder
#       Nenndauer noch Lernzeile (Ablage 23.09.2026), die Geraetedauer sagt dort 92,0 min, und ein Baumwollprogramm
#       laeuft laenger. Wirkung: der erste Handlauf eines Programms wird weiter GELERNT, aber nicht mehr geschaltet.
#   (2) DIE RUHE MIT MARGE (HANDLAUF_AUS_RUHE_MINUTEN = 2 x CYCLE_END_HOLD_MINUTES): endet der Merker genau mit der
#       Haltezeit, ist die Ruhe erst 5 min alt - dann hat die Mindestdauer den Lauf NICHT gehalten, und die einzige
#       Aussage fuer "fertig" sind diese 5 min. Genau die sind gemessen zu knapp: an den echten Lesungen der WM2 vom
#       23.09. endet der Merker bei einer um 3 min verschobenen zweiten Ladung 65 s bevor sie wieder zieht. Hielt die
#       Mindestdauer dagegen, ist die Ruhe beim Ende Programmdauer - Laufdauer + 5 min alt; die Marge entsteht also
#       von selbst, wo sie gebraucht wird. Die Zahl ist keine neue - und ihr Geltungsbereich ist eng: im gemessenen
#       Fenster (16.-23.09.2026, alle 19 Fertigmeldungen) war die laengste Pause INNERHALB eines Laufes oder zwischen
#       zwei Ladungen 8,3 min (WM2, 23.09.), die Spuelmaschine hat 3,3 min. Die washdata-Spuren vom Mai bis August
#       kennen eine Einwirkpause von 37,8 min mitten in einem WM1-Lauf (05.06.2026) - GEGEN SOLCHE traegt die Marge
#       nicht, sondern Zeuge (1): eine Pause vor Laufbeginn + Programmdauer beendet den Merker gar nicht, und die
#       Eco-Programme, die so pausieren, nennen 175 bis 225 min Nenndauer. Die zwei Zeugen decken also zwei
#       verschiedene Faelle ab, und keiner ersetzt den anderen.
#
# WAS A2 DAMIT NICHT MEHR TUT, ausgesprochen: nach einem Lauf, der seine eigene Programmdauer VOLL ausgeschoepft hat,
# bleibt die Dose an. Gemessen an den sieben echten Trocknerspuren: mit Wahl tr2-07 (Programmdauer 59,98 min) schaltet
# A2 in zwei von sieben (30,4 und 40,4 min), in den laengeren nicht; an der WM2 vom 23.09. (177,6 min gegen 87 min)
# in keiner. Der Preis ist Bereitschaftsstrom (p99 <= 3 W, also <= 0,25 Wh je 5 min); der Gegenwert ist, dass kein
# laufendes Programm abgeschnitten wird. Die Unwucht ist der Grund: eine Fertigmeldung 65 s zu frueh kostet nichts,
# ein Aus 65 s zu frueh kostet eine Waesche.
#   NICHT GEBAUT, und warum: A2 spaeter feuern zu lassen (Dose noch an, Merker weg, Ruhe inzwischen 10 min alt)
#   braeuchte eine neue Ablagespalte "A2 schuldet noch ein Aus" - der Merker ist im Gutschrifttakt schon weg, und
#   ohne Spalte kann kein spaeterer Takt einen FOXplugs-Lauf von einem Handlauf unterscheiden. Das waere ein zweiter
#   Mechanismus mit eigenen Ausgaengen (Neustart, Handabschaltung, fremder Lauf) und gehoert nicht in eine Nacharbeit.
#
# DIE GRENZE, die bleibt: laeuft ein Programm deutlich LAENGER als seine eigene Dauer und hat dabei eine Ruhe ueber
# der Haltezeit, endet der Merker mitten drin - die Gutschrift ist dann zu klein, und der Fertigmeldung sieht man es
# nicht an. GESCHALTET wird dort nicht mehr (Zeuge 2 fehlt), die Dose bleibt also an. Dieselbe Grenze hat der
# running-Zweig: an denselben Baendern gemessen endet der Zyklus dort auf DIESELBE Minute und schaltet ab (idle und
# running, vier Lagen, jede identisch) - A2 hat den R-VORRANG also nicht als erste Regel gebrochen, sondern eine
# Messgrenze des Laufendes in die Handlauf-Population getragen. Repariert ist die Richtung, nicht die Messgrenze.
#
# DIE WAHL EINES ZU KURZEN LAUFS (A3b, handlauf_wahl_verbraucht). Ein Merker unter MIN_CREDITED_CYCLE_MINUTES meldet
# nichts - richtig gegen den Knitterschutz, aber damit leerte auch niemand die Programmwahl, und der naechste
# Handlauf erbte sie: gemessen 8 min auf wm2-04, dann 70 min eines anderen Programms, gebucht auf wm2-04. Geleert
# wird jetzt genau dann, wenn der Merker die Dauer SEINES Programms erreicht hat - "dieses Kurzprogramm ist gelaufen"
# gegen "die Maschine hat gezuckt". Die Trennlinie braucht keine neue Zahl und keine Regel ueber den Trockner: die 31
# Nachlauf-Merker der sieben echten Spuren dauern 0,20 bis 4,15 min gegen 59,98 min (tr2-07) und 10 min (kuerzestes
# Programm des Geraets), der Fall des Betreibers vom 15.09. 2,7 min gegen 61,07 min. Bleibt: der erste Lauf eines
# Kurzprogramms ohne Nenndauer und ohne Lernzeile kann noch vererben.
#
# DER ZAEHLER IN IDLE (A6b). Der Riegel "und switch_is_on" ist WEG. Er war die eine Stelle, an der der Zaehler in
# idle anders rechnete als in running, und die Abweichung erfand Energie: bleibt die Uhr in einer Schalterluecke
# stehen, verbucht die erste Lesung danach bis zu ENERGY_SAMPLE_MAX_GAP_S (300 s) mit IHRER eigenen Leistung -
# gemessen 2,145 gegen 1,990 kWh Spurintegral, +7,8 %. Ohne ihn 1,989 kWh. Der Preis steht dagegen und ist benannt:
# eine kurze Luecke in der ARBEITSphase holte der Riegel exakt zurueck, jetzt fehlt sie (2 min bei 2000 W = 0,066
# kWh). Entschieden nach der Regel, die in _accumulate_cycle_energy schon steht - "geraten wird hier nicht": die
# Luecke ist eine Untergrenze, der Riegel war eine Erfindung mit bis zu 0,33 kWh Hoechstfall.
#
# DIE BEDIENUNG (B). Drei Zeilen zurueckgenommen oder eingeschraenkt, jede an einer Messung:
#   - "Termin" ueberholt einen Automatik-Auftrag NICHT in scheduled. Dort steht der Plan, und kein Takt rechnet ihn
#     neu: der Dienst nahm den Termin an, schrieb betriebsart und Frist, und der Lauf startete trotzdem zum alten
#     Block (60 Takte nachgefahren, scheduled_start_utc und plan_note unveraendert). In armed und in der
#     Laden-Wartezeit rechnet der Takt neu, dort ueberholt er weiter.
#   - [ZURUECKGENOMMEN 26.09.2026, Dateiende: das war die Ursache des Handlaufs] Die Wahl setzt KEINEN Auftrag, solange die Sperre das Geraet stromlos haelt. Derselbe Aufruf von
#     befehle_erlaubt nennt automatik, termin, jetzt und abbrechen "gesperrt" und laesst allein die Programmwahl
#     stehen; durch diesen einen Knopf darf FOXplugs nicht ausfuehren, was er im selben Atemzug verbietet
#     (Betreiberregel 11.09.2026). Die Wahl selbst wirkt unveraendert: sie ist der Schluessel der Sperre, und die
#     Stromfrist der Sperre gibt danach Strom - wie vor dem 23.09.2026.
#   - Die Wahl gibt keinen Strom, solange ein Handlauf-Merker steht - an keinem Profil. Ohne diese Zeile machte B2
#     aus einem seit 30 min von Hand laufenden Trockner im selben Takt einen FOXplugs-Lauf und lernte ab dem Druck.
#     NACHTRAG 24.09.2026: dieselbe Zeile fragt jetzt auch die WAHL SELBST ab - bis dahin gab sie am Trockner nur
#     keinen Strom mehr, wurde aber weiter angenommen und gelernt (oben, "EIN DRITTES LOCH").
#   - "not wartet" ist in der Lage der Wahl ZURUECK (wahl_etikettiert_lauf). In der Laden-Wartezeit ist der Merker
#     gemessen die Elektronik des gerade eingeschalteten Geraets (erste Lesungen 10,8 bis 23,0 W, ueber der
#     Merkerschwelle, unter der Laufschwelle), und die Lage endet binnen zwei Takten; ein Lauf, der dort wirklich
#     anfaengt, wird armed. Der Riegel kostete dort mehr, als er brachte.
#   - Das LOESCHEN einer Wahl ist auf beiden Dienstwegen in jeder Lage erlaubt - es etikettiert nichts. Der alte
#     Dienst benennt einen laufenden FOXplugs-Lauf weiter nach (seine dokumentierte Aufgabe, die Dauer kommt dort aus
#     seinem eigenen cycle_started_at); gesperrt ist nur der HANDlauf.
#
# OFFEN, FUER DEN BETREIBER (nicht von mir entschieden). Die Gegenpruefung nennt als zweite Haelfte ihres B-Befundes,
# dass ein Tipp auf ein Programm die Maschine beim Start abschaltet. Das IST Automatik, wie sie seit Wochen laeuft
# (Strom, Wartezeit, Schnitt beim erkannten Start, Block) - neu ist nur, dass ein Programmtipp sie ausloest, und genau
# das war der Auftrag ("wenn man ein program gewaehlt hat sollte automattik immer gesetzt sein"). Es steht aber gegen
# den Wortlaut einer AELTEREN Betreiberregel, die in diesem Modul zweimal zitiert ist (14.08.2026: "Ein automatischer
# Lauf darf nur geplant werden wenn er ueber die Schaltflaeche laden eingeleitet wurde", :2300ff). Ihr GRUND - nicht
# aus dem Fehlen von Belegen armieren - ist durch einen Tipp auf der Karte gewahrt; ihr Wortlaut nicht. Welche der
# beiden Aussagen gilt, entscheidet der Betreiber; bis dahin bleibt B so, wie er es am 23.09. beauftragt hat.
#
# [UEBERHOLT 26.09.2026, Dateiende: Jetzt ist in der Wartezeit erlaubt] ZURUECKGEWIESEN, mit Messung: der Ein-Tipp "Jetzt mit anderem Programm" in der Laden-Wartezeit sei durch die
# Klammer verloren gegangen. Er war auch an 87a1402 abgelehnt - befehle_erlaubt gibt jetzt="wartet_auf_start", sobald
# arm_requested_at steht, unabhaengig von der Wahl. Auf diesem Weg war die Uebernahme nie erreichbar; geaendert hatte
# sich nur der Grund, und den gibt die Nacharbeit zurueck.
#
# DIE LERNWIRKUNG AN wm2-04, mit Zahlen (der Bericht nannte den Preis, aber nicht die Zahlen). Spielt man die acht
# echten Handlaeufe der Woche in zeitlicher Reihenfolge durch _credit_program_cycle / _credit_program_energy:
# sp-05 60,07 -> 60,41 min (Bloecke 5 -> 5), sp-06 14,68 -> 15,86 min (1 -> 2), wm1-03 42,23 -> 42,42 min (3 -> 3),
# wm2-01 neue Zeile 149,18 min / 10 Bloecke (erst dadurch wird Termin fuer wm2-01 moeglich - ein echter Gewinn),
# und wm2-04 81,92 -> 91,46 min, Bloecke 6 -> 7, Stichprobenspanne 78-87 -> 33-178 min. Zwei der fuenf Stichproben
# von wm2-04 sind keine Laeufe: der von Hand abgebrochene vom 19.09. (32,84 min) und der Doppelmerker vom 23.09.
# (177,61 min). Jeder kuenftige wm2-04-Block wird damit rund 15 min zu gross geplant, und der Termin-Dienst rechnet
# mit derselben Zahl. Das ist der Preis von A in Zahlen; A2 beruehrt ihn nicht.
# ======================================================================


# ======================================================================
# 26.09.2026 - DIE WAHL AM GESPERRTEN GERAET SETZT DEN AUFTRAG, UND DAS EINSCHALTEN DER WARTEZEIT WIRD NACHGESEHEN
#
# BEFUND DES BETREIBERS: Programm gewaehlt, gestartet, es sollte auf Sonne warten. An der
# Anlage (26.09., nur gelesen): Spuelmaschine, Sperre scharf, 09:00:41 Wahl sp-05, Dose in derselben Sekunde an
# ("Strom bis 09:10 - bis dahin starten"), 09:00:59 die erste Lesung ab der Laden-Schwelle (10,2 W), 09:04:55 Heizen
# mit 2,2 kW - gefuehrt als HANDLAUF. Die Zusage B vom 23.09. ("die Programmwahl setzt sofort Automatik") galt an
# genau den Geraeten nicht, an denen die Sperre scharf ist - also an Spuelmaschine, WM1 und WM2, allen drei planbaren.
#
# DIE URSACHE sass im Dienst foxplugs_befehl (__init__.py, Suchbegriff "26.09.2026 - HIER STAND"): der Auftrag der
# Wahl hing an "not gesperrt_jetzt(...)" auf der Zeile VOR der Wahl. Die erste Wahl an einem gesperrten Geraet fand
# dort immer "gesperrt" und setzte keinen Auftrag; die Stromfrist der Sperre gab danach Strom, und der Start wurde im
# idle-Zweig zum Handlauf-Merker (handlauf_nach_takt), weil kein "arm" die Laden-Wartezeit oeffnete. Eine ZWEITE
# Wahl (mit schon stehender Wahl) und der Ein-Tipp setzten den Auftrag - sie fragten die Zeile NACH der Wahl.
#
# WIE "WARTEN AUF SONNE" PHYSISCH GEHT (aus dem Modulkopf und dem idle-Zweig, am 24.09. an der Anlage gemessen):
# FOXplugs gibt der Dose Strom (Laden-Wartezeit, ARM_REQUEST_TIMEOUT_MINUTES), der Bediener waehlt und startet an der
# Maschine, und die erste Lesung ab _arm_cutoff_threshold_w nach ARM_CUTOFF_MIN_AGE_S schaltet die Dose sofort wieder
# AUS - armed. Der armed-Zweig plant den Block, scheduled schaltet zum Block ein, und die Maschine SETZT FORT
# ("since the program was already selected and started, the appliance just resumes"). 24.09.: Dose 06:35:14 an,
# 06:35:33 32,4 W, 06:35:35 aus, 10:45:19 an, 10:49:18 Heizen mit 2232 W, 11:53:17 aus. Der Start im Stromfenster nach
# einer Wahl ist also der SCHARFSTELLENDE Start; ein Handlauf bleibt ein Lauf ohne diese Vorgeschichte oder nach "Jetzt".
#
# DAS EINSCHALTEN DER WARTEZEIT, NACHGESEHEN (laden_dose_nachsehen). Home Assistant filtert eine Entitaet mit available
# False STILL aus einem Dienstaufruf (helpers/service.py, 2026.9.3: entity_candidates = [e for e in entity_candidates
# if e.available]) - kein Fehler, kein Log. Die Spuelmaschinen-Dose war seit dem 24.09. 43-mal je rund 1 s
# unavailable. Faellt der erste Takt der Wartezeit in so eine Sekunde, geht das turn_on ins Leere, und der Zweig
# wartete bis hierher mit "pass" auf eine Dose, die nie angeht: zehn Minuten "wartet auf den Programmstart" ohne
# Strom, dann still vorbei. Die Stromfrist der Sperre, die bis heute diesen Strom gab, schaltet dagegen in JEDEM Takt
# nach, solange die Dose zu dieser Wahl noch nie an war (sperre_fenster_steht) - die Reparatur des Auftrags haette
# diese Selbstheilung also still verloren. Jetzt fragt die Wartezeit dieselbe Frage: bestaetigt AUS und in DIESER
# Wartezeit noch nie AN gesehen -> das Einschalten wird wiederholt. Einmal an gesehen, wird nie mehr eingeschaltet:
# ein Aus danach ist ein Hand-Aus (Betreiberregel 18.09.2026, Handbefehl steht ueber allem), und die Wartezeit endet
# wie bisher mit ihrer Frist.
#   DAS GEDAECHTNIS ist dwell_started_at, das in idle ohnehin "Dose AN seit" fuehrt (der Dwell-Zweig "elif switch_is_on"
#   unter der Laden-Wartezeit). In der
#   Wartezeit bekommt es eine engere Bedeutung, und die steht hier: der ERSTE Takt dieser Wartezeit, der die Dose AN
#   meldete (>= arm_requested_at). Es wird in der Wartezeit NICHT beim Aus geleert - sonst waere "an gesehen, dann aus"
#   von "nie an" nicht zu trennen. Nach der Wartezeit fuehrt es der idle-Zweig wie zuvor weiter (Leeren beim
#   bestaetigten Aus). Gelesen wird die Spalte sonst nirgends in idle; eine eigene Spalte waere eine Aenderung an
#   foxplugs_store.py gewesen, die diese Runde nicht hat.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - Ein Hand-Aus, BEVOR die Dose in der Wartezeit je als AN gemeldet war (der Takt vor dem Einschalten und das
#     Einschalten liegen Sekunden auseinander): dort schaltet der naechste Takt wieder ein - dieselbe Grenze wie bei
#     der Stromfrist der Sperre ("aus None fuehrt kein Weg nach verbraucht").
#   - Der SCHNITT beim erkannten Start (turn_off, armed) wird nicht nachgesehen. Er faellt nur in einem Takt, der die
#     Dose gerade AN gelesen hat; verloren geht er nur, wenn sie in den Millisekunden zwischen Lesung und Aufruf
#     wegbricht. Dann laeuft die Maschine weiter, und scheduled uebernimmt sie beim ersten Wert ab
#     _cycle_start_threshold_w als Lauf (Zustand running, Kachel "laeuft") - sichtbar, und nie abgewuergt; aber
#     sie hat nicht auf Sonne gewartet. Gepinnt in der Suite (Suchbegriff "26.09. Sperre R7").
#   - Eine Dose, die die ganze Wartezeit unerreichbar bleibt: nichts kann schalten; die Wartezeit endet nach
#     ARM_REQUEST_TIMEOUT_MINUTES wie bisher, und bei scharfer Sperre sagt die Lage danach "frist_um".
# ======================================================================
def wahl_auftrag_felder(
    zeile: dict[str, Any] | None, geraet: dict[str, Any] | None, now_ts: float, aktiv: bool = True, sperre_aktiv: bool = False,
) -> dict[str, Any]:
    """Der Auftrag, den eine Programmwahl setzt (B, 23.09.2026) - nur geaenderte Felder, oder {}. EINE Stelle fuer BEIDE Dienstwege.

    zeile ist die Geraetezeile VOR der Wahl: ob ein Auftrag steht und ob die Maschine laeuft, darf die Wahl selbst
    nicht beantworten. Erlaubt ist, was befehle_erlaubt fuer programm_waehlen erlaubt - bei scharfer Sperre ist das
    genau die Wahl (sie ist der Schluessel), und darum fragt diese Funktion die Sperre NICHT noch einmal (die Ursache
    des Befunds vom 26.09.2026). Was geschrieben wird, sagt befehl_felder, die einzige Stelle fuer betriebsart.
    """
    z = zeile or {}
    if not geraet or befehle_erlaubt(z, None, geraet, now_ts, aktiv, sperre_aktiv)["programm_waehlen"] is not None:
        return {}
    return {k: v for k, v in befehl_felder("programm_waehlen", z, geraet).items() if z.get(k) != v}


def laden_dose_gesehen(stored: dict[str, Any] | None, arm_requested_at: Any) -> bool:
    """Hat die Dose in DIESER Laden-Wartezeit schon einmal AN gemeldet? dwell_started_at >= arm_requested_at."""
    anker = _number(arm_requested_at)
    gesehen = _number((stored or {}).get("dwell_started_at"))
    return anker is not None and gesehen is not None and gesehen >= anker


def laden_dose_nachsehen(
    stored: dict[str, Any] | None,
    arm_requested_at: Any,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    power_w: float | None,
    now_ts: float,
) -> dict[str, Any]:
    """Der Takt der Laden-Wartezeit, der weder schneidet noch die Frist beendet: die Dose nachsehen.

    AN        das erste Mal in dieser Wartezeit: merken (dwell_started_at, dwell_peak_power_w) - sonst nichts.
    AUS       bestaetigt aus und in dieser Wartezeit noch nie an: das Einschalten ging verloren -> turn_on.
              Schon einmal an: ein Hand-Aus, und der wird nie ueberstimmt.
    unbekannt unavailable: nichts - ein Befehl an eine unerreichbare Dose ginge wieder ins Leere.
    """
    if switch_is_on:
        return {} if laden_dose_gesehen(stored, arm_requested_at) else {"dwell_started_at": now_ts, "dwell_peak_power_w": power_w or 0.0}
    if switch_confirmed_off and not laden_dose_gesehen(stored, arm_requested_at):
        return {"_dispatch": "turn_on"}
    return {}


# ======================================================================
# 26.09.2026 (Nachbau zur Pruefung von 10b4b74) - "JETZT" UEBERHOLT DIE WARTEZEIT, UND DAS EINSCHALTEN ZUM LAUF WIRD
# NACHGESEHEN
#
# PUNKT 1 - "JETZT" IN DER LADEN-WARTEZEIT. Betreiberauftrag 23.09.2026: nach der Programmwahl
# gilt immer Automatik, ausser man waehlt Jetzt; Auslieferungsprotokoll 24.09., Regel B: "'Jetzt'
# und 'Termin' überholen." Seit 10b4b74 setzt die Wahl auch am gesperrten Geraet Automatik - und in genau der Lage, die
# danach kommt (Laden-Wartezeit, "wartet auf den Programmstart"), lehnte befehle_erlaubt "Jetzt" mit "wartet_auf_start
# ... erst abbrechen" ab. An einem gesperrten Geraet war das eine Sackgasse: Abbrechen loescht die Wahl, und die
# naechste Wahl setzt wieder Automatik.
#   WARUM DIE REGEL 1b-2 DA STAND (596e3ca, gelesen; Kommentar und Tests nennen keinen Grund, die Mechanik schon): ein
#   run_now in der Wartezeit lief in den ERSTEN Zweig von idle, den Abbruch der Wartezeit ("override changed away from
#   arm"): arm_requested_at weg und - solange laden_lauf_hat_begonnen nein sagt - turn_off. Erst der Takt danach machte
#   aus run_now "scheduled", und der uebernaechste schaltete wieder ein. Ein Jetzt haette der Maschine, an der der
#   Bediener gerade steht, also fuer zwei Takte den Strom genommen, und zwischen den beiden Takten stand die Zeile in
#   idle ohne Wartezeit mit offenem Befehl - der Takt fragt den Befehl dort noch einmal (_bedienschritt) und haette ihn
#   bei einem inzwischen gesetzten Merker als "handlauf" verworfen: die Maschine liefe, von Hand, ohne Auftrag (dieser
#   letzte Schritt aus dem Code gelesen, nicht gefahren; das turn_off ist gefahren - Mutation "Abbruchzweig nimmt run_now
#   wieder" macht die Suite rot). Das ist der Grund, der weiter gelten muss - er wird GELOEST statt gesperrt:
#   - der Abbruchzweig nimmt run_now nicht mehr (manual_override not in ("arm", "run_now")),
#   - der run_now-Zweig beendet die Wartezeit im SELBEN Takt (jetzt_ueberholt_wartezeit) und plant sofort (scheduled,
#     Start jetzt) - kein turn_off, kein Zwischentakt in idle, der Merker wird beim Verlassen von idle geleert.
#   Der Takt danach ist der bestehende Handstart-Weg: laeuft die Maschine schon mit Last, uebernimmt scheduled sie als
#   Lauf (keine Schaltung), sonst running mit turn_on an eine Dose, die ohnehin an ist. Die Maschine laeuft als
#   FOXplugs-Lauf mit der gewaehlten Programmkennung und wird am Laufende gelernt wie jeder Jetzt-Lauf. Ein doppelter
#   Start ist nicht moeglich: FOXplugs drueckt keine Taste an der Maschine, es gibt nur die Dose - und die bleibt an.
#   Vor UND nach dem Start an der Maschine gleich; der Ein-Tipp "jetzt" mit Programm ebenso (der Dienst prueft die Wahl
#   und dann den Befehl mit derselben Funktion). Der alte Dienst set_foxplugs_device_override (run_now ohne Betriebsart)
#   laeuft durch denselben Zweig und verliert damit ebenfalls den Schnitt-und-wieder-an-Wechsel.
#
# PUNKT 2 - DAS EINSCHALTEN ZUM LAUF DARF NICHT STILL VERLOREN GEHEN. Vorbestehend, trifft seit 10b4b74 aber den
# Hauptablauf der Spuelmaschine (Schnitt, Sonnenblock, Wiederaufnahme). Home Assistant filtert eine Entitaet mit
# available False still aus dem Dienstaufruf (helpers/service.py, 2026.9.3); die Spuelmaschinen-Dose war seit dem 24.09.
# 43-mal rund 1 s weg, und jeder Wechsel loest sofort einen Takt aus. Die Pruefung hat es nachgestellt:
#   X2a  Dose zum Blockbeginn 13:15 eine Sekunde unavailable: turn_on ins Leere, 13:15:01 liest der Takt "off", der
#        running-Zweig nimmt das fuer ein Ausschalten von aussen -> idle, Lauf verworfen, kein neuer Versuch. Die
#        Maschine steht pausiert, die Kachel sagt "bereit".
#   X3c  HA-Neustart 13:05-13:25 ueber den Blockbeginn: dasselbe, erster Takt nach dem Anlauf.
# DIE REGEL (derselbe Grundsatz wie laden_dose_nachsehen, 10b4b74): an jeder Stelle, die einen Lauf mit turn_on beginnt
# (scheduled zum Blockbeginn - das sind Automatik, Termin und Jetzt, dieselbe Stelle - und der Sofort-Weg des Trockners),
# fragt einschalten_felder die Lesung:
#   an            turn_on wie bisher; nichts ist offen - ein Aus danach ist ein Hand-Aus.
#   aus           turn_on, und das Einschalten ist OFFEN (einschalten_offen_seit, einschalten_versuche = 1).
#   unerreichbar  KEIN Befehl (er ginge ins Leere); das Einschalten ist offen mit 0 Befehlen.
# Im running-Zweig (einschalten_nach_lauftakt, NACH der Kette, die ein bestaetigtes Aus bei offenem Einschalten nicht
# mehr als Hand-Aus nimmt):
#   an                         nicht mehr offen. Ab hier ist jedes Aus ein Hand-Aus und wird NIE ueberstimmt
#                              (Betreiberregel 18.09.2026: "Handbefehl steht über allem") - der alte Zweig.
#   unerreichbar               nichts schicken, warten. Aufgegeben wird hier NUR, wenn nie ein Befehl hinausging (Frist
#                              um, 0 Befehle -> dose_nicht_erreichbar); ging einer hinaus, kann er angekommen sein, und
#                              der Takt wartet ohne Frist, bis die Dose wieder liest (Nacharbeit 26.09., unten).
#   aus, nie an                ein verlorenes Einschalten: turn_on, fruehestens EINSCHALTEN_ABSTAND_S nach dem letzten
#                              und hoechstens EINSCHALTEN_BEFEHLE_MAX Befehle; powered_at wird mit jedem Befehl neu
#                              gestempelt (der Anlaufwaechter misst ab dem Einschalten, das wirklich ankam).
#   zu lange offen / zu oft    AUFGEBEN, SICHTBAR: nach EINSCHALTEN_OFFEN_MAX_MINUTEN (der Verspaetung, die ein Plan
#                              sich leisten darf, STALE_PLAN_MAX_MINUTES) oder nach dem letzten Befehl ohne An - beides
#                              erst, wenn der letzte Befehl seine EINSCHALTEN_ABSTAND_S hatte; liest die Dose erst nach
#                              der Frist zum ersten Mal AUS (0 Befehle), wird zuerst eingeschaltet. Das ist
#                              ein Fehlstart (_failed_start_update): zurueck nach armed mit Neuversuch nach
#                              FAILED_START_COOLDOWN_MINUTES, nach FAILED_START_MAX_ATTEMPTS bzw. nach "Jetzt" idle mit
#                              persistent_notification. Die Lage zeigt "startfehler" mit Startversuchen, der Grund
#                              steht in plan_note (dose_nicht_erreichbar / dose_blieb_aus, GRUND_TEXTE), Log und Meldung
#                              nennen ihn (einschaltfehler_melden). Nie still verworfen, und die beladene Maschine
#                              bleibt eingeplant.
#   22-Uhr-Waechter            ein Befehl, der spaeter kommt als der Blockbeginn, fragt _run_would_break_quiet wie
#                              scheduled beim Zuenden - ausser nach "Jetzt" (dort ueberstimmt der Handbefehl auch
#                              im scheduled-Zweig beide Waechter). Bricht er die Ruhe: zurueck nach armed, no_window.
# Solange offen, sagt die Lage als Grund einschalten_offen ("Dose meldet noch nicht an - FOXplugs schaltet nach") - die
# Stufe bleibt "startet".
#
# DAS GEDAECHTNIS sind zwei neue Spalten (foxplugs_store.py, _einschaltspalten_nachziehen), keine Doppelbedeutung eines
# vorhandenen Felds: powered_at ist der Anker von Anlaufwaechter, Laufklammer und Energiezaehler, cycle_started_at kommt
# erst ab der Laufschwelle, dwell_started_at fuehrt in idle "Dose an seit" und in der Laden-Wartezeit "in dieser Wartezeit
# an gesehen" - eine dritte Bedeutung in running waere eine Falle. Die Spalte haelt fest, was OFFEN ist, nicht was
# gesehen wurde: leer heisst "nichts offen", und das ist die konservative Lesart - eine Zeile von vor diesem Stand (auch
# eine, die gerade in running steht) hat die Spalte leer, und ihr Aus bleibt ein Hand-Aus. Sie ueberlebt den Neustart
# (SQLite) und wird geleert, sobald die Dose AN gemeldet hat, sobald der Lauf running auf einem anderen Weg verlaesst
# (Laufklammer, Anlaufwaechter) und beim Aufgeben; reset_device_learning leert sie mit.
#
# NACH DEM NEUSTART. FOXplugs hat keine eigene Anlaufsperre (gelesen: ha_foxplugs.py kennt keine; die Regel "nach dem
# Neustart nur abfragen" vom 24.09.2026 gilt der Wallbox, ha_foxwallbox.anlauf_sperre). Was einen Neustart ueber den
# Blockbeginn traegt, ist der Zustand in der Ablage: scheduled (der Block zuendet im ersten Takt, der ihn faellig sieht,
# bis STALE_PLAN_MAX_MINUTES spaet) oder running mit offenem Einschalten. Ist die Dose im ersten Takt nach dem Anlauf noch
# unavailable (HA stellt sie erst her), geht kein Befehl hinaus; meldet sie AUS und war in diesem Lauf nie AN, wird
# eingeschaltet - die geplante Handlung, keine Anlaufhandlung. War sie in diesem Lauf einmal AN, ist die Spalte leer, und
# ein Aus nach dem Neustart bleibt ein Hand-Aus.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - Ein Hand-Aus, BEVOR ein Takt die Dose AN gelesen hat (zwischen Einschalten und dem naechsten Takt - der
#     FOXplugs-Koordinator entprellt den Takt nach einer Zustandsaenderung um rund 2 s, request_refresh_cooldown=2.0,
#     immediate=False in __init__.py; Pruefer A 26.09.): es wird als verlorenes Einschalten wiederholt, bis zu
#     EINSCHALTEN_BEFEHLE_MAX je Startversuch - nach dem Aufgeben plant FOXplugs neu und schaltet zum naechsten Block
#     wieder bis zu dreimal ein, erst nach FAILED_START_MAX_ATTEMPTS idle mit Meldung (gefahren: 6 Befehle). Dieselbe
#     Grenze wie bei der Stromfrist der Sperre und der Laden-Wartezeit ("aus None fuehrt kein Weg nach verbraucht").
#   - Das Einlernen (run_now in calibrating_learning): unveraendert. Pumpe und Ladegeraet mit ihren eigenen Laufregeln
#     sind seit Stufe 3b weg.
#   - Der SCHNITT beim erkannten Start (armed, turn_off) bleibt ungesehen - 10b4b74 R7, gepinnt.
#   - Ein Abbrechen, solange das Einschalten offen ist: der Zustand ist running, und dort lehnt befehle_erlaubt jeden
#     Befehl ab ("laeuft") - wie bisher in "startet". Das Aufgeben ist nach hoechstens EINSCHALTEN_OFFEN_MAX_MINUTEN da.
#   - Eine Dose, die in Wahrheit AN ist, waehrend sie unavailable bleibt: ging ein Befehl hinaus, wartet der Takt (seit
#     der Nacharbeit 26.09.) ohne Frist, bis sie wieder liest - AN: weiter wie jeder Lauf; AUS nach der Frist: aufgeben
#     (dose_blieb_aus). Liest sie nie wieder, bleibt der Lauf in running ("startet"), bis die Laufklammer
#     (laufklammer_minuten, mindestens RUN_HARD_LIMIT_MINUTES) ihn beendet - wie vor diesem Stand. Ging nie ein Befehl
#     hinaus (die Dose war schon zum Blockbeginn weg), gibt der Takt nach EINSCHALTEN_OFFEN_MAX_MINUTEN auf (armed),
#     ohne zu schalten; laeuft die Maschine dann doch, uebernimmt scheduled sie beim ersten Wert ab der Laufschwelle.
# ======================================================================
EINSCHALTEN_ABSTAND_S = 30.0
EINSCHALTEN_BEFEHLE_MAX = 3
EINSCHALTEN_OFFEN_MAX_MINUTEN = STALE_PLAN_MAX_MINUTES
EINSCHALTEN_OFFEN = "einschalten_offen"
GRUND_TEXTE.update({
    EINSCHALTEN_OFFEN: "Dose meldet noch nicht an - FOXplugs schaltet nach",
    "dose_nicht_erreichbar": "Dose zum Start nicht erreichbar - nicht eingeschaltet",
    "dose_blieb_aus": "Dose blieb trotz Einschalten aus",
})


def jetzt_ueberholt_wartezeit(arm_requested_at: Any) -> dict[str, Any]:
    """Punkt 1: run_now ("Jetzt") in einer Laden-Wartezeit beendet sie im selben Takt, ohne zu schalten - oder {}."""
    return {"arm_requested_at": None} if arm_requested_at is not None else {}


def einschalten_offen(stored: dict[str, Any] | None) -> bool:
    """Steht ein Einschalten zum Lauf aus, das noch kein Takt als AN gelesen hat?"""
    return _number((stored or {}).get("einschalten_offen_seit")) is not None


def einschalten_felder(
    stored: dict[str, Any] | None, switch_is_on: bool, switch_confirmed_off: bool, now_ts: float, profile: str = "",
) -> dict[str, Any]:
    """Das turn_on, mit dem ein Lauf beginnt (scheduled zum Block, Sofort-Weg des Trockners) - und was davon offen ist.

    an            turn_on wie bisher, nichts offen (eine offene Altlast wird geleert).
    aus           turn_on, offen seit jetzt, 1 Befehl.
    unerreichbar  KEIN Befehl, offen seit jetzt, 0 Befehle - einschalten_nach_lauftakt schickt ihn, sobald die Dose liest.
    """
    if switch_is_on:
        z = stored or {}
        alt = einschalten_offen(z) or z.get("einschalten_versuche") is not None
        return {"_dispatch": "turn_on", **({"einschalten_offen_seit": None, "einschalten_versuche": None} if alt else {})}
    if switch_confirmed_off:
        return {"_dispatch": "turn_on", "einschalten_offen_seit": now_ts, "einschalten_versuche": 1}
    return {"einschalten_offen_seit": now_ts, "einschalten_versuche": 0, "_plan_note": EINSCHALTEN_OFFEN}


def _einschalten_aufgeben(z: dict[str, Any], now_ts: float, seit: float, befehle: int, grund: str) -> dict[str, Any]:
    """Aufgeben ist ein Fehlstart (_failed_start_update: armed mit Neuversuch, nach dem letzten oder nach "Jetzt" idle)."""
    failure = _failed_start_update(z, now_ts)
    attempts = failure.pop("_failed_attempts", 1)
    failure.update(einschalten_offen_seit=None, einschalten_versuche=None, plan_note=grund, _plan_note=grund)
    failure["_failed_start"] = {"silent_s": now_ts - seit, "attempts": attempts, "gave_up": failure.get("state") != "armed",
                                "grund": grund, "befehle": befehle}
    return failure


def einschalten_nach_lauftakt(
    stored: dict[str, Any] | None,
    result: dict[str, Any] | None,
    switch_is_on: bool,
    switch_confirmed_off: bool,
    now_ts: float,
    ruhe_bricht: Any = None,
) -> dict[str, Any]:
    """Ein running-Takt mit offenem Einschalten: nachsehen (Regel im Kopf darueber). Nur geaenderte Felder, oder {}.

    ruhe_bricht ist eine Funktion ohne Argument (erst gerufen, wenn wirklich ein Befehl ginge): wuerde ein Einschalten
    JETZT die Ruhezeit brechen? None heisst nein.
    """
    z = stored or {}
    seit = _number(z.get("einschalten_offen_seit"))
    if seit is None:
        return {}
    leeren = {"einschalten_offen_seit": None, "einschalten_versuche": None}
    if switch_is_on or (result or {}).get("state", "running") != "running":
        return leeren  # AN gelesen, oder der Lauf endete in diesem Takt auf einem anderen Weg
    befehle = int(_number(z.get("einschalten_versuche")) or 0)
    zuletzt = _number(z.get("powered_at"))
    abgelaufen = (now_ts - seit) / 60.0 >= EINSCHALTEN_OFFEN_MAX_MINUTEN  # Nacharbeit 26.09.: die Frist fragt erst, WAS hinausging (Dateiende)
    if not switch_confirmed_off:
        if abgelaufen and befehle == 0:
            return _einschalten_aufgeben(z, now_ts, seit, befehle, "dose_nicht_erreichbar")  # nie erreicht, nie geschaltet
        return {"_plan_note": EINSCHALTEN_OFFEN}  # unerreichbar: nichts schicken, warten - ein Befehl kann angekommen sein
    if befehle > 0 and zuletzt is not None and now_ts - zuletzt < EINSCHALTEN_ABSTAND_S:
        return {"_plan_note": EINSCHALTEN_OFFEN}  # gerade geschickt: nicht in jedem Takt feuern, und nicht aufgeben
    if befehle >= EINSCHALTEN_BEFEHLE_MAX or (abgelaufen and befehle > 0):
        return _einschalten_aufgeben(z, now_ts, seit, befehle, "dose_blieb_aus")
    if ruhe_bricht is not None and ruhe_bricht():
        return {**leeren, "state": "armed", "scheduled_start_utc": None, "scheduled_end_utc": None, "powered_at": None,
                "cycle_started_at": None, "below_baseline_since": None, "_plan_note": "no_window"}
    return {"_dispatch": "turn_on", "einschalten_versuche": befehle + 1, "powered_at": now_ts, "_plan_note": EINSCHALTEN_OFFEN}


def einschaltfehler_melden(hass: Any, device: dict[str, Any], device_key: str, failed_start: Any, dry_run: bool) -> Any:
    """Log und Meldung fuer ein aufgegebenes Einschalten (grund gesetzt) - dann None; jeden anderen Fehlstart unveraendert zurueck.

    Der Fehlstart-Satz des Takts ("drew no power ... after switching on") traefe hier nicht zu: die Dose war gar nicht an.
    Dieselbe notification_id wie der Fehlstart - es ist derselbe Auftrag, eine Meldung ersetzt die andere.
    """
    if not isinstance(failed_start, dict) or not failed_start.get("grund"):
        return failed_start
    grund = str(failed_start["grund"])
    name = str(device.get("name") or device_key)
    befehle, attempts = int(failed_start.get("befehle") or 0), int(failed_start.get("attempts") or 1)
    if failed_start.get("gave_up"):
        _LOGGER.error(
            "FOXplugs: %s - switching on for the run never took effect (%s, %d switch commands in %.0f s), %d start"
            " attempts - giving up. The appliance is loaded and paused.",
            name, grund, befehle, float(failed_start.get("silent_s") or 0.0), attempts,
        )
        if not dry_run:
            startfehler_meldung_sicher(hass, device_key, "persistent_notification", "create", {
                "title": "FOXplugs",
                "message": (
                    f"{name}: {GRUND_TEXTE.get(grund, grund)} ({attempts} Startversuche). Das Gerät ist beladen und"
                    " wartet – bitte die Dose prüfen, dann Jetzt drücken oder das Programm neu wählen."
                ),
                "notification_id": f"foxplugs_start_failed_{device_key}",
            }, blocking=True)
    else:
        _LOGGER.warning(
            "FOXplugs: %s - switching on for the run never took effect (%s, %d switch commands in %.0f s, attempt %d"
            " of %d) - back to 'armed', re-planning in %.0f min instead of dropping the job",
            name, grund, befehle, float(failed_start.get("silent_s") or 0.0), attempts, FAILED_START_MAX_ATTEMPTS,
            FAILED_START_COOLDOWN_MINUTES,
        )
    return None


# ======================================================================
# 26.09.2026 NACHARBEIT (Pruefbefunde zu f5de5c7) - DIE FRIST DES OFFENEN EINSCHALTENS FRAGT ERST, WAS HINAUSGING
#
# einschalten_nach_lauftakt fragte die Frist EINSCHALTEN_OFFEN_MAX_MINUTEN als ERSTES - vor der Lesung, vor der Zahl der
# Befehle und vor dem Abstand. Gefahren (Pruefer A und B, nachgestellt in tests/test_foxplugs_step.py, Suchbegriff
# "26.09. Nacharbeit"):
#   - Ein ANGEKOMMENES Ein und danach > 30 min unerreichbare Dose (WLAN) oder > 30 min HA-Ausfall (OOM): Fehlstart bei
#     laufender Maschine - "Start nicht erkannt", Grund "nicht eingeschaltet" (falsch: ein Befehl ging hinaus), ein
#     verbrauchter Startversuch, nach "Jetzt" error-Log und persistent_notification "bitte die Dose pruefen", danach ein
#     Handlauf. An 10b4b74 wartete der running-Zweig in dieser Lage still - das war richtig und ist wieder so.
#   - Eine Dose, die die ganze Frist unerreichbar war und kurz danach AUS liest: aufgegeben ohne einen einzigen Befehl,
#     mit dem Grund "Dose blieb trotz Einschalten aus". Die Regel verlangt: "wird sie erreichbar und ist AUS, einschalten".
#   - Ein Befehl kurz vor der Frist bekam seine EINSCHALTEN_ABSTAND_S nicht; kam das Ein danach an, lief die Maschine unter
#     "Start nicht erkannt" und wurde mit falscher Dauer gelernt.
# JETZT, in dieser Reihenfolge (die Grenzen - Abstand, Hoechstzahl, 22-Uhr-Waechter - bleiben, wie sie waren):
#   unerreichbar   Frist um UND 0 Befehle: aufgeben, dose_nicht_erreichbar. Sonst warten - auch ueber die Frist, denn der
#                  Befehl kann angekommen sein (das Ende setzt dann die Lesung oder die Laufklammer).
#   aus            letzter Befehl juenger als EINSCHALTEN_ABSTAND_S: warten (auch ueber die Frist). Hoechstzahl erreicht,
#                  oder Frist um und mindestens 1 Befehl: aufgeben, dose_blieb_aus. Sonst einschalten - auch der ERSTE
#                  Befehl nach der Frist, wenn die Dose erst jetzt liest (hoechstens einer: 30 s spaeter entscheidet die
#                  naechste Lesung).
# Damit heisst dose_nicht_erreichbar ("nicht eingeschaltet") immer 0 Befehle und dose_blieb_aus immer mindestens einen.
# GRENZE, benannt: ging ein Befehl verloren UND bleibt die Dose danach dauerhaft unerreichbar, meldet sich nichts, bis sie
# wieder liest oder die Laufklammer greift - dieselbe Lage wie an 10b4b74, und FOXplugs kann an einer unerreichbaren Dose
# ohnehin nichts schalten.
# ======================================================================


# ======================================================================
# 26.09.2026 - DER AUFTRAG "SONNE MORGEN" (statt sofort bis morgen warten)
#
# ANLASS (Nachpruefung der Auslieferung b4fa37f, nachgestellt in tests/test_foxplugs_step.py, Suchbegriff "26.09. Sonne
# morgen"): die Push-Nachricht "Morgen Sonne ... kWh Ueberschuss" verspricht, den Lauf morgen in die Sonne zu legen. Ihr
# Knopf rief foxplugs_befehl mit automatik - und die Automatik plant abends nach IHREN Regeln: die Spuelmaschine lief um
# 20:15 aus dem Speicher (night_shift_pays_off, Nachtregel), Waschmaschine 2 nach einem Druck vor ~20:10 sofort (das
# 4,5-h-Fenster bis 22 Uhr hatte gerade noch Platz, aber keinen Sonnenblock: no_solar_data_earliest_start bzw.
# deadline_earliest_start). Vorbestehend, 6f33a60 tat dasselbe.
#
# DER AUFTRAG ist ein eigener Befehl des Dienstes (befehl sonne_morgen, Betriebsart sonne_morgen) - jede Betriebsart hat
# einen Befehl (Betreiber 11.09.2026: lieber getrennt). Er ist GENERISCH (Betreiberregel 18.09.2026): er haengt an
# PLANBARE_PROFILE und an den Profilregeln, an keinem Geraet. Die Karte bietet ihn NICHT als sechsten Knopf an (BEFEHLE,
# befehle_liste und die fuenf festen Plaetze bleiben); ihn setzen der Push-Knopf und jeder andere Dienstaufruf. Der
# Ein-Tipp mit programm geht wie bei automatik: die Wahl gibt Strom, der Auftrag darunter wird ueberstimmt.
#
# ABLAUF wie Automatik (Wahl -> Dose an -> Start an der Maschine -> Schnitt -> armed), aber der armed-Zweig plant
# AUSSCHLIESSLICH in den ZIELTAG (sonne_morgen_schritt):
#   Zieltag   beim Befehl festgelegt und abgelegt (Spalte sonne_morgen_tag): bis SONNE_MORGEN_ABEND_STUNDE (16 Uhr)
#             der LAUFENDE Tag, ab dann der naechste. NACHARBEIT 26.09.2026 (Nachpruefung an 7ea3048, ERNST): bis dahin
#             galt "der erste Tag, dessen 8 Uhr noch bevorsteht" - der Push "Morgen Sonne" und seine Knoepfe bleiben
#             aber ueber Nacht auf dem Handy liegen, und wer sie am angekuendigten Sonnentag nach 08:00 drueckte (beim
#             Beladen am Morgen), bekam UEBERmorgen; ein zweiter Druck nach 08:00 verlegte sogar einen stehenden Plan fuer
#             heute 14:00 still auf den naechsten Tag (gemessen: am 27.09. kein Einschalten). Die Grenze 16 Uhr: sie
#             liegt vor jeder Push-Zeit (die Anbieten-Automation fragt fruehestens um 19:55 - jeder Druck auf den Push
#             vom Abend meint also den naechsten Tag, SOLL 2 unveraendert), und hinter dem Mittag, in dem die
#             angekuendigte Sonne liegt (ein Druck am Morgen oder Mittag auf den Push vom Vorabend meint die Sonne von
#             HEUTE); spaeter waere der Rest des Rahmens (16 bis 22 Uhr) im Herbst und Winter Abend aus dem Speicher -
#             genau das, was "soll bis morgen warten" ausschliesst. Preis, benannt: an langen Sommertagen scheint nach
#             16 Uhr noch Sonne, ein Druck dann wartet trotzdem bis morgen. Ein zweiter Druck verlegt einen stehenden
#             Auftrag NIE: in Kraft ist er, solange sein Zieltag nicht vorbei ist (befehl_in_kraft).
#   Rahmen    08:00 bis 22:00 Ortszeit des Zieltags (SONNE_MORGEN_TAG_STUNDEN), dazu die Profilregeln (_window_floor,
#             Beginn der Ruhezeit); der Lauf endet samt Marge (_overrun_margin_minutes, dieselbe Zahl wie der
#             Zuendwaechter) im Rahmen. Die Zahlen sind die einzige schriftliche Tagesregel des Moduls: "Waschmaschine
#             nie vor 8" (vor Sonnenaufgang kaeme der Lauf aus den Batterien) und "hart bei 22 Uhr" (PROFILE_EARLIEST_HOUR,
#             PROFILE_QUIET_HOURS) - hier fuer JEDES planbare Profil, weil der Auftrag "morgen am Tag" heisst und nicht
#             "heute Nacht". Die Spuelmaschine, die sonst nachts laufen darf, bekommt damit fuer diesen Auftrag denselben Tag.
#   Ziel      der beste Sonnenblock im Rahmen, mit derselben Blocksuche und derselben Gleichstandsregel wie immer
#             (_select_best_solar_block, _daylight_min_kwh). KEIN Nachtlauf (keine Nachtregel), KEIN "Frist erreicht",
#             KEIN "fruehestmoeglich" am Abend des Drucks, keine Wartefrist-Rechnung, und die Fenster aus
#             PROFILE_WINDOW_HOURS (4,5 h Waschmaschine, 6 h Spuelmaschine) gelten NICHT - der Betreiber kennt den Preis:
#             Waesche liegt ueber Nacht. Ist der Zieltag der laufende Tag (Druck vor 16 Uhr), beginnt die Suche jetzt.
#   Rueckfall ohne brauchbare Sonne im Rahmen (Prognose dunkel): der Block, den die Blocksuche im Dunkeln waehlt - der
#             FRUEHERE unter den gleich guten ("die Waesche soll nicht ohne Gegenwert warten"), bei ganz dunklem Tag also
#             08:00 (bei schwacher Sonne unter der Tagschwelle der hellste Block, etwa 14:15 - daher sagt der Text
#             "läuft trotzdem am Tag", nicht "frühestmöglich"). Ohne Prognose fuer den Zieltag: fruehestmoeglich im Rahmen (die Bauform von
#             no_solar_data_earliest_start, nur im Rahmen). Spaetestens gilt immer: fertig samt Marge um 22:00 - der Lauf
#             ist morgen bis zum Abend durch. Nie in der Nacht, nie in einer Ruhezeit des Profils.
#   verbraucht Ist der Rahmen des Zieltags schon vorbei oder zu knapp (HA lag den Tag ueber still, Fehlstart am Abend),
#             plant der Auftrag in den Rahmen des NAECHSTEN Tags (hoechstens SONNE_MORGEN_ROLLTAGE Tage) - auch dann nie
#             in die Nacht.
#
# NACHPLANEN (sonne_morgen_nachplanen, scheduled-Zweig): der Plan wird bis zum Blockbeginn in jedem Takt gegen die
# GUELTIGE Prognose geprueft und nur verschoben, wenn sie etwas anderes sagt - Sonne woanders (mehr als der Gleichstand
# _block_tie_kwh besser), Sonne weg (Rueckfall auf den Morgen), Sonne neu (aus dem Rueckfall in die Sonne). Fehlt die
# Prognose (Neustart, Quelle unavailable), bleibt der Plan stehen: fehlendes Wissen verschiebt nichts. Die Automatik
# kennt dieses Nachplanen nicht - dort steht ein Plan bis zum Zuenden.
#
# HANDBEFEHLE stehen darueber, wie immer: "Jetzt" laeuft sofort (Vorziehen im scheduled-Zweig), "Abbrechen" beendet,
# "Termin" setzt eine Frist und "Automatik" plant nach den Automatik-Regeln - beide ersetzen den Auftrag auch, wenn er
# schon geplant ist (sonne_morgen_ueberholbar; der Dienst stellt dann auf armed zurueck, damit der naechste Takt neu
# plant: sonne_morgen_felder). Eine neue Programmwahl bei stehendem Auftrag bleibt, was sie immer ist: ein Etikett
# (befehl_felder programm_waehlen) - sie ersetzt den Auftrag NICHT, damit das Korrigieren des Programms den Lauf nicht
# still in die Nacht holt. Ein Hand-Aus nach dem ersten AN wird nie ueberstimmt (laden_dose_nachsehen,
# einschalten_nach_lauftakt - unveraendert). "Sonne morgen" selbst ersetzt einen stehenden Auftrag, der noch nicht laeuft.
#
# DER TROCKNER bekommt den Auftrag NICHT (Grund immer_sofort, wie automatik und termin): er haelt die nasse Waesche aus
# der Waschmaschine und laeuft nach Betreiberregel sofort (nasse Waesche faengt an zu riechen, 11.09.2026; keine
# Fensterregel, PROFILE_RUNS_IMMEDIATELY). Ein Ein-Tipp sonne_morgen mit Programm am Trockner wird ganz abgelehnt und
# laesst die Zeile unberuehrt - er gibt also auch keinen Strom (B2 gilt nur fuer die Wahl allein).
#
# ABLAGE: sonne_morgen_tag (TEXT, JJJJ-MM-TT) in foxplugs_device_state, NULL = bisheriges Verhalten. Gelesen wird die
# Spalte nur zusammen mit betriebsart sonne_morgen; geleert wird sie mit dem Auftrag (betriebsart_nach_takt). Ein
# HA-Neustart laesst Zeile und Plan stehen.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - einen Lauf, der laenger ist als der Rahmen (14 h minus Marge): er bleibt armed mit sonne_morgen_passt_nicht, bis
#     "Jetzt", "Termin", "Automatik" oder "Abbrechen" kommt.
#   - einen Plan, der wegen eines eingefrorenen Takts spaeter als STALE_PLAN_MAX_MINUTES zuenden wuerde: zurueck nach
#     armed wie jeder Plan, und der naechste Takt plant im Rest des Rahmens bzw. am naechsten Tag.
#   - die Spuelmaschine hat keinen Zuendwaechter fuer 22:00 (keine Ruhezeit im Profil): zuendet ein Block bis zu
#     STALE_PLAN_MAX_MINUTES spaet, endet er entsprechend spaeter.
# ======================================================================
SONNE_MORGEN = "sonne_morgen"
# Die Befehle, die der DIENST annimmt: die fuenf Knoepfe der Karte (BEFEHLE, gleiche Reihenfolge) und dahinter der
# Auftrag "Sonne morgen", den nur Dienstaufrufe setzen. Ein Literal, damit services.yaml und Schema gegen dasselbe
# pruefbar bleiben (tests/test_dienstschemata.py D23).
DIENST_BEFEHLE = ("programm_waehlen", "automatik", "termin", "jetzt", "abbrechen", "sonne_morgen", "trocknen", "nicht_trocknen")  # 28.09.2026 Stufe 2: KETTE_BEFEHLE (Dateiende)
# Der Tagesrahmen des Auftrags, Ortszeit (von, bis) - Herleitung im Kopf oben.
SONNE_MORGEN_TAG_STUNDEN = (8, 22)
# Bis zu dieser Stunde (Ortszeit) meint ein Druck den LAUFENDEN Tag, ab ihr den naechsten - Herleitung im Kopf oben.
SONNE_MORGEN_ABEND_STUNDE = 16
# So viele Tage ab dem Zieltag sucht der Auftrag einen Rahmen, in den der Lauf passt.
SONNE_MORGEN_ROLLTAGE = 3
# Die Plannotizen des Auftrags - eigene Kennungen, damit Lage und Kachel sagen, WARUM morgen um diese Zeit.
SM_SONNE = "sonne_morgen_sonne"
SM_OHNE_SONNE = "sonne_morgen_ohne_sonne"
SM_OHNE_PROGNOSE = "sonne_morgen_ohne_prognose"
SM_PASST_NICHT = "sonne_morgen_passt_nicht"
GRUND_TEXTE.update({
    SM_SONNE: "Sonne morgen - Sonnenfenster gewählt",
    # Nacharbeit 26.09.2026: bis dahin "... läuft am Tag frühestmöglich" - bei schwacher, aber nicht ganz fehlender
    # Sonne waehlt die Blocksuche aber den hellsten Block (etwa 14:15), nicht 08:00; der Satz stimmt jetzt in beiden Faellen.
    SM_OHNE_SONNE: "Sonne morgen - keine brauchbare Sonne erwartet, läuft trotzdem am Tag",
    SM_OHNE_PROGNOSE: "Sonne morgen - keine Prognose für den Tag, läuft am Tag frühestmöglich",
    SM_PASST_NICHT: "Sonne morgen - der Lauf passt nicht zwischen 8 und 22 Uhr",
})


def sonne_morgen_zieltag(now_ts: float) -> str:
    """Der Zieltag eines JETZT gegebenen Auftrags (JJJJ-MM-TT, Ortszeit): vor SONNE_MORGEN_ABEND_STUNDE der laufende Tag,
    ab ihr der naechste (Kopf oben, Nacharbeit 26.09.2026)."""
    lokal = dt_util.as_local(dt_util.utc_from_timestamp(float(now_ts)))
    abend = lokal.replace(hour=SONNE_MORGEN_ABEND_STUNDE, minute=0, second=0, microsecond=0)
    return (lokal if lokal < abend else lokal + timedelta(days=1)).date().isoformat()


def sonne_morgen_in_kraft(zeile: dict[str, Any] | None, now_ts: float) -> bool:
    """Wirkt ein stehender Auftrag "Sonne morgen" schon? Ja, solange sein Zieltag nicht VORBEI ist - nicht nur fuer
    denselben Zieltag: ein zweiter Druck (etwa auf den liegengebliebenen Push am Sonnentag nach 16 Uhr) darf einen
    stehenden Plan fuer heute nie auf morgen verlegen (Nacharbeit 26.09.2026). Ist der Zieltag vorbei (der Auftrag rollte
    oder haengt), ist ein neuer Druck eine Aenderung auf den neuen Zieltag. Die Frage "steht ueberhaupt ein Auftrag"
    stellt der Aufrufer (befehl_in_kraft)."""
    tag = sonne_morgen_tag(zeile)
    heute = dt_util.as_local(dt_util.utc_from_timestamp(float(now_ts))).date().isoformat()
    return tag is not None and tag >= heute


def sonne_morgen_tag(zeile: dict[str, Any] | None) -> str | None:
    """Der abgelegte Zieltag - nur bei Betriebsart sonne_morgen und nur, wenn er lesbar ist."""
    z = zeile or {}
    if z.get("betriebsart") != SONNE_MORGEN:
        return None
    try:
        return datetime.strptime(str(z.get("sonne_morgen_tag")), "%Y-%m-%d").date().isoformat()
    except (TypeError, ValueError):
        return None


def _sonne_morgen_ortszeit(tag: str, stunde: int, bezug: datetime) -> datetime:
    """tag (JJJJ-MM-TT) um stunde:00 Ortszeit, als zonenbewusste Ortszeit - die Umstellungstage rechnet die Zone."""
    t = datetime.strptime(tag, "%Y-%m-%d")
    return dt_util.as_local(bezug).replace(
        year=t.year, month=t.month, day=t.day, hour=stunde, minute=0, second=0, microsecond=0
    )


def sonne_morgen_rahmen(
    tag: str, profile: str, bloecke: int, marge_min: float, now: datetime, *, voreinstellungen: dict[str, Any] | None
) -> tuple[str, datetime, datetime, datetime, datetime] | None:
    """Der Rahmen, in den geplant wird: (Tag, von, bis, such_von, such_bis) in UTC - oder None, wenn kein Tag passt.

    von/bis   08:00 bis 22:00 Ortszeit des Tags, von gehoben auf die Fruehgrenze des Profils (_window_floor), bis
              gekappt am Beginn seiner Ruhezeit.
    such_von  nicht vor jetzt; such_bis = bis minus Marge: der Block endet so, dass der Lauf samt Marge um bis durch ist
              - dieselbe Rechnung wie der Zuendwaechter (_run_would_break_quiet).
    Passt der Lauf nicht mehr in den Rahmen des Zieltags, der naechste Tag (hoechstens SONNE_MORGEN_ROLLTAGE).
    """
    erster = datetime.strptime(tag, "%Y-%m-%d")
    jetzt = dt_util.as_utc(now)
    for versatz in range(SONNE_MORGEN_ROLLTAGE):
        d = (erster + timedelta(days=versatz)).date().isoformat()
        von_l = _window_floor(profile, _sonne_morgen_ortszeit(d, SONNE_MORGEN_TAG_STUNDEN[0], now), voreinstellungen=voreinstellungen)
        bis_l = _sonne_morgen_ortszeit(d, SONNE_MORGEN_TAG_STUNDEN[1], now)
        ruhe = ruhezeit(profile, voreinstellungen)
        if ruhe is not None and ruhe[0] > SONNE_MORGEN_TAG_STUNDEN[0]:
            bis_l = min(bis_l, _sonne_morgen_ortszeit(d, ruhe[0], now))
        von, bis = dt_util.as_utc(von_l), dt_util.as_utc(bis_l)
        such_von = max(jetzt, von)
        such_bis = bis - timedelta(minutes=marge_min)
        if ceil_to_slot(such_von) + timedelta(minutes=15 * bloecke) <= such_bis:
            return d, von, bis, such_von, such_bis
    return None


def sonne_morgen_plan(
    tag: str,
    bloecke: int,
    planzeile: dict[str, Any] | None,
    profile: str,
    now: datetime,
    solar_kwh_by_hour_utc: dict[datetime, float] | None,
    solar_forecast_days: frozenset[str] | set[str] | None,
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None, *, voreinstellungen: dict[str, Any] | None,
) -> dict[str, Any]:
    """Block und Notiz fuer den Zieltag: {"block": (start, ende, kwh | None) | None, "notiz", "detail"}."""
    marge = _overrun_margin_minutes(planzeile, profile, bloecke, voreinstellungen=voreinstellungen)
    detail: dict[str, Any] = {"zieltag": tag, "bedarf_min": round(bloecke * 15.0 + marge, 1)}
    rahmen = sonne_morgen_rahmen(tag, profile, bloecke, marge, now, voreinstellungen=voreinstellungen)
    if rahmen is None:
        return {"block": None, "notiz": SM_PASST_NICHT, "detail": detail}
    d, von, bis, such_von, such_bis = rahmen
    detail.update(tag=d, rahmen_von=von.isoformat(), rahmen_bis=bis.isoformat())
    block = _select_best_solar_block(
        such_von,
        bloecke,
        search_window_end=such_bis,
        solar_kwh_by_hour_utc=solar_kwh_by_hour_utc or {},
        forecast_days_local=solar_forecast_days,
        house_profile_kw=house_profile_kw,
        fallback_house_kw=fallback_house_kw,
    )
    if block is None:
        # Keine Prognose fuer den Tag: fruehestmoeglich im Rahmen - Nachplanen zieht in die Sonne, sobald sie da ist.
        return {"block": (such_von, such_von + timedelta(minutes=15 * bloecke), None), "notiz": SM_OHNE_PROGNOSE,
                "detail": detail}
    detail["bester_block_kwh"] = round(block[2], 3)
    return {"block": block, "notiz": SM_SONNE if block[2] >= _daylight_min_kwh(bloecke) else SM_OHNE_SONNE,
            "detail": detail}


def sonne_morgen_schritt(
    stored: dict[str, Any] | None,
    bloecke: int,
    planzeile: dict[str, Any] | None,
    profile: str,
    now: datetime,
    solar_kwh_by_hour_utc: dict[datetime, float] | None,
    solar_forecast_days: frozenset[str] | set[str] | None,
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None, *, voreinstellungen: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Der armed-Zweig fuer einen Auftrag "Sonne morgen" - oder None, wenn die Zeile keinen traegt.

    Rueckgabe wie termin_schritt: scheduled mit Block, plan_note und plan_solar_kwh als Store-Spalten, _plan_note und
    _plan_detail als Takt-Telemetrie. Passt der Lauf in keinen Rahmen, bleibt das Geraet armed (sonne_morgen_passt_nicht)
    - es faellt NIE auf die Automatik-Regeln zurueck, die ihn heute Nacht fahren koennten.
    """
    z = stored or {}
    if z.get("betriebsart") != SONNE_MORGEN or profile not in PLANBARE_PROFILE:
        return None
    # Ohne lesbaren Zieltag (die Spalte schreibt nur der Dienst): der Zieltag der Freigabe, sonst der von jetzt.
    tag = sonne_morgen_tag(z) or sonne_morgen_zieltag(_number(z.get("armed_at")) or now.timestamp())
    plan = sonne_morgen_plan(tag, bloecke, planzeile, profile, now, solar_kwh_by_hour_utc, solar_forecast_days,
                             house_profile_kw, fallback_house_kw, voreinstellungen=voreinstellungen)
    notiz, block = plan["notiz"], plan["block"]
    aus: dict[str, Any] = {"plan_note": notiz, "plan_solar_kwh": None, "_plan_note": notiz,
                           "_plan_detail": {"sonne_morgen": plan["detail"]}}
    if block is not None:
        start, ende, kwh = block
        aus.update(state="scheduled", scheduled_start_utc=start.isoformat(), scheduled_end_utc=ende.isoformat(),
                   plan_solar_kwh=round(kwh, 3) if kwh is not None else None)
    return aus


def _sonne_morgen_deckung(
    start: datetime,
    bloecke: int,
    solar_kwh_by_hour_utc: dict[datetime, float] | None,
    solar_forecast_days: frozenset[str] | set[str] | None,
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None,
) -> float | None:
    """Die direkte Deckung eines GEPLANTEN Blocks nach der jetzt gueltigen Prognose - None, sobald ein Slot unbekannt ist."""
    summe = 0.0
    for i in range(int(bloecke)):
        slot = slot_direct_solar_kwh(solar_kwh_by_hour_utc or {}, solar_forecast_days, house_profile_kw, fallback_house_kw,
                                     start + timedelta(minutes=15 * i))
        if slot is None:
            return None
        summe += slot
    return summe


def sonne_morgen_nachplanen(
    stored: dict[str, Any] | None,
    bloecke: int,
    planzeile: dict[str, Any] | None,
    profile: str,
    now: datetime,
    solar_kwh_by_hour_utc: dict[datetime, float] | None,
    solar_forecast_days: frozenset[str] | set[str] | None,
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None, *, voreinstellungen: dict[str, Any] | None,
) -> dict[str, Any]:
    """Der scheduled-Zweig VOR dem Block: nur geaenderte Felder, sonst {}.

    Verschoben wird nur auf eine andere Aussage der gueltigen Prognose: Sonne woanders (der neue Block ist um mehr als
    den Gleichstand besser als der geplante), Sonne weg (Rueckfall) oder Sonne neu. Ohne Prognose, im Dunkeln gegen
    einen dunklen Plan und innerhalb des Gleichstands bleibt der Plan - kein Flattern mit jeder Prognoseaktualisierung.
    Ein Handstart ("Jetzt", start) hat den Vorrang; dann nichts.
    """
    z = stored or {}
    if z.get("betriebsart") != SONNE_MORGEN or z.get("manual_override") in ("start", "run_now"):
        return {}
    start = _zeitpunkt(z.get("scheduled_start_utc"))
    if start is None or dt_util.as_utc(now) >= start:
        return {}
    neu = sonne_morgen_schritt(z, bloecke, planzeile, profile, now, solar_kwh_by_hour_utc, solar_forecast_days,
                               house_profile_kw, fallback_house_kw, voreinstellungen=voreinstellungen)
    if not neu or neu.get("state") != "scheduled" or neu["plan_note"] == SM_OHNE_PROGNOSE:
        return {}
    notiz, alt = neu["plan_note"], z.get("plan_note")
    neu_start = _zeitpunkt(neu["scheduled_start_utc"])
    if neu_start is None or dt_util.as_local(neu_start).date() != dt_util.as_local(start).date():
        # Nachgeplant wird nur innerhalb des Tags, fuer den der Plan steht. Rollte die Suche auf den naechsten Tag (der
        # Rest des Rahmens ist knapper als ein unausgerichteter Block, Sekunden vor seinem Beginn), bleibt der Plan.
        return {}
    if neu_start == start:
        if notiz == alt:
            return {}
        # Derselbe Block, eine andere Aussage (etwa: "keine Prognose" -> "keine Sonne") - nur die Begruendung.
        return {k: v for k, v in neu.items() if k not in ("state", "scheduled_start_utc", "scheduled_end_utc")}
    if notiz == alt == SM_OHNE_SONNE:
        return {}
    if notiz == alt == SM_SONNE:
        geplant = _sonne_morgen_deckung(start, bloecke, solar_kwh_by_hour_utc, solar_forecast_days, house_profile_kw,
                                        fallback_house_kw)
        if geplant is None or (neu.get("plan_solar_kwh") or 0.0) - geplant <= _block_tie_kwh(bloecke):
            return {}
    return {k: v for k, v in neu.items() if k != "state"}


def sonne_morgen_ueberholbar(grund: str | None, zeile: dict[str, Any] | None, now_ts: float) -> str | None:
    """"auftrag_laeuft" gilt nicht gegen einen Auftrag "Sonne morgen", der noch nicht laeuft - Automatik und Termin
    ersetzen ihn (auch geplant: sonne_morgen_felder stellt auf armed zurueck). Jeder andere Grund bleibt."""
    z = zeile or {}
    if (grund == "auftrag_laeuft" and z.get("betriebsart") == SONNE_MORGEN and z.get("state") != "running"
            and gewaehltes_programm(z, now_ts) is not None):
        return None
    return grund


def sonne_morgen_felder(befehl: str, zeile: dict[str, Any] | None, now_ts: float | None) -> dict[str, Any]:
    """Die Zusatzfelder zu befehl_felder (automatik, termin, sonne_morgen): der Zieltag des Auftrags, und - ersetzt ein
    Befehl einen GEPLANTEN Auftrag, an dem "Sonne morgen" beteiligt ist - zurueck nach armed ohne Plan, damit der
    naechste Takt nach den Regeln des neuen Auftrags plant. Sonst {} (die Felder von automatik und termin bleiben dann
    Zeichen fuer Zeichen die von b4fa37f)."""
    z = zeile or {}
    aus: dict[str, Any] = {}
    if befehl == SONNE_MORGEN:
        aus["sonne_morgen_tag"] = sonne_morgen_zieltag(now_ts if now_ts is not None else dt_util.utcnow().timestamp())
    if z.get("state") == "scheduled" and SONNE_MORGEN in (befehl, z.get("betriebsart")):
        aus.update(state="armed", scheduled_start_utc=None, scheduled_end_utc=None, plan_note=None, plan_solar_kwh=None)
    return aus


def dienst_befehl_grund(
    befehl: str, erlaubt: dict[str, str | None], zeile: dict[str, Any] | None, now_ts: float
) -> str | None:
    """Der Ablehnungsgrund eines DIENSTbefehls (DIENST_BEFEHLE) aus der Antwort von befehle_erlaubt - Dienst und Takt
    (_bedienschritt) fragen weiter DIESELBE Funktion und lesen ihre Antwort hier.

    Die fuenf Knoepfe stehen in der Antwort. "sonne_morgen" steht dort nicht (die Karte bietet ihn nicht an) und hat
    die Gruende der Automatik - Geraet, Profil (Trockner: immer_sofort), Einlernen, Lauf, Handlauf, Wahl, Sperre -, mit
    einer Ausnahme: ein stehender Auftrag, der noch nicht laeuft, haelt ihn nicht auf, er ersetzt ihn.
    """
    if befehl != SONNE_MORGEN:
        return erlaubt[befehl]
    grund = erlaubt["automatik"]
    if grund == "auftrag_laeuft" and gewaehltes_programm(zeile or {}, now_ts) is not None:
        return None
    return grund


# ======================================================================
# 27.09.2026 - WASCHEN -> TROCKNEN, STUFE 1: DEN BESTAND REPARIEREN (docs/bauplan_waschen_trocknen_2026-09-27.md, 80eea07)
#
# BETREIBERENTSCHEIDE 27.09.2026 (auf Rueckfrage): (1) Fruehe Meldung JA - "fertig / ab in den Trockner" kommt beim
# ERKANNTEN Ende, nicht an der Nenndauer-Oberkante; das Dose-Aus bleibt an der Mindestdauer (R-VORRANG: nie ein laufendes
# Programm abschneiden). (2) Umladefrist 60 min, bewusst ueber der 45-min-Klammer fuer tote Messstecker, freigegeben.
# (3) Rueckfrage "Danach trocknen?" und die Kette erst Stufe 2 - Stufe 1 ist so geschnitten, dass Stufe 2 andocken kann.
# (4) Gleichlauf spaeter. Dazu die stehenden Regeln: manueller Eingriff steht ueber allem, nicht geraetespezifisch bauen,
# die Kachel zeigt wenig (Lage-Felder duerfen wachsen, die Karte wird nicht angefasst).
#
# DIE MESSUNG DES TAGES (Recorder der Anlage und Ablage, nur gelesen; Uhrzeiten Ortszeit):
#   WM2 wm2-04 (Schnell/Mix, Nenndauer 75-87 min gepflegt), automatik: Lauf 12:46:36-13:59:08 (72,5 min), Fertigmeldung
#     14:18:37 = Laufbeginn + 87 + 5 min - 19,5 min nach dem echten Ende.
#   Trockner 2 tr2-02 (Schranktrocken, Nenndauer 95-152 min, KEINE Programmzeile - die fuenf wurden am 23.09. geloescht),
#     jetzt: Laufbeginn 14:33:57, Programmende 16:18:54 (104,95 min). Die Lage zeigte 15:50:51 (Laufbeginn + der seit dem
#     fuenften Lernlauf eingefrorenen Geraetedauer 76,87 min), abgeschaltet und gemeldet wird fruehestens 17:10:57
#     (Laufbeginn + 152 + 5 min). Davor, 14:16:36-14:31:44, stand er nach der Wahl 15 min mit 0-0,6 W unter Strom und ging
#     durch die ANLAUFGNADE aus (Fehlstart-Folge), weil der Mensch noch nicht umgeladen hatte.
#   WM1 wm1-02 (Baumwolle 60, Nenndauer 59), automatik: Lauf 13:26:11-14:25:59 (59,8 min), Fertigmeldung 14:31:02 - die
#     Mindestdauer (59) hielt hier nichts, gemeldet wurde 5 min nach dem Ende.
#
# ---------------------------------------------------------------------------------------------------------------------
# 1a  DAS FRUEHE SIGNAL "ENDE ERKANNT" (Ereignis foxcore_foxplugs_ende_erkannt, EREIGNIS_FOXPLUGS_ENDE_ERKANNT)
#
# DIE REGEL. Das Ende gilt als erkannt, sobald lauf_nach_takt das Gutschriftende merkt - die Ruhe hat die Haltezeit
# (CYCLE_END_HOLD_MINUTES) erreicht, und NUR die Mindestdauer des gewaehlten Programms haelt den Lauf noch (lauf_ruhe_ab).
# Der gemeldete Zeitpunkt ist das ECHTE Ende (der Ruhebeginn), bekannt ist er 5 min spaeter. Gutschrift, Aus und die
# Fertigmeldung bleiben, wo sie waren: an der Mindestdauer.
#   PAUSENSCHUTZ: erkannt wird nur, wenn die Ruhe nicht VOR Laufbeginn + kuerzester gelernter Dauer des Programms begann
#     (ende_pausenschutz_min). Ohne gelernte Dauer die UNTERKANTE DES NENNDAUERBANDS (dauer_min_von) - die kuerzeste Dauer,
#     die der Hersteller fuer dieses Programm nennt, dieselbe Rangfolge wie 1d. Ohne beides KEIN fruehes Signal: die
#     Geraetedauer mischt Programme (Trockner 2 Faktor 6,4) und ist keine Aussage darueber, wann DIESES Programm fruehestens
#     um sein kann. Was das fuer die heutigen Laeufe hiesse, gemessen:
#       Trockner 2 tr2-02: keine Programmzeile, Unterkante 95 min, Programm 104,95 min -> erkannt 16:23:54, rund 47 min vor dem
#         Aus (17:10:57). Mit der Regel "nur gelernte Dauer" gaebe es heute gar kein fruehes Signal.
#       WM2 wm2-04: die Zeile fuehrt heute fuenf Laeufe, der heutige (72,55 min) als letzter; die vier davor liegen bei
#         77,98-86,98 min. 72,5 min liegen unter 77,98 -> KEIN fruehes Signal, die Fertigmeldung bliebe bei 14:18:37. (Ob vor
#         dem heutigen Lauf ein fuenfter, heute verdraengter Lauf in der Zeile stand, ist aus der Ablage nicht mehr zu lesen;
#         nur ein Lauf unter 72,5 min haette das Ergebnis geaendert.) Ab dem naechsten Lauf gleicher Laenge greift das Signal.
#         So ist die Regel gewollt: ein Lauf, der kuerzer ist als jeder bisher gesehene, ist eher eine Pause als ein Ende.
#       WM1 wm1-02: die Mindestdauer hielt nichts (59 < 59,8 min) - kein Gutschriftende, also nichts Frueheres zu melden.
#   RUECKNAHME: macht eine echte Wiederaufnahme das Gutschriftende wieder auf (LAUF_WIEDER_SEKUNDEN Arbeit), wird das Signal
#     zurueckgenommen - dasselbe Ereignis mit erkannt False und dem Ende, das es zuruecknimmt. Eine neue Ruhe kann spaeter
#     wieder erkannt werden.
#   KEINE DOPPELMELDUNG: die Zeile merkt das gemeldete Ende (ende_gemeldet_um, foxplugs_store.py Dateiende); die
#     Fertigmeldung traegt frueh_gemeldet, und die Fertigmeldungs-Blueprint meldet dann nicht ein zweites Mal. Ohne
#     Mindestdauer (keine Wahl, oder die Ruhe beginnt erst nach Laufbeginn + Programmdauer) gibt es kein Gutschriftende,
#     also kein fruehes Signal - dann ist die normale Fertigmeldung die einzige, frueh_gemeldet False.
# DAS EREIGNIS (event.data): device_key, name, erkannt (True / False = Ruecknahme), profile, programm_id, programm_name,
#   dauer_min (Ruhebeginn minus Laufbeginn, wie die spaetere Gutschrift), beendet_um (das echte Ende, ISO UTC), strom_bis
#   (fruehestes Dose-Aus: Laufbeginn + Oberkante aus erwartete_dauer + Haltezeit - dieselbe Zahl wie ende_bis der Lage plus
#   Haltezeit) und lauf_art (fertig_lauf_art). Gefeuert wird im Tick NACH dem Schreiben der Zeile, wie die Fertigmeldung,
#   und abgesichert wie sie (ende_erkannt_melden) - auch im Trockenlauf, das Ereignis beschreibt die Beobachtung.
# DIE LAGE: ende_erkannt_um (ISO oder None); solange es steht, ist ende_erwartet dieses Ende, Restzeit 0, 100 %, kein
#   Nachlauf, und hinweis "neue_ladung_zaehlt_mit" (1c).
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - DER HANDLAUF (idle). Dort gibt es mit Absicht kein Gutschriftende (Block "WAS BEWUSST NICHT GEBAUT IST" oben); das
#     Ende eines Handlauf-Merkers wandert mit jeder unterbrochenen Ruhe, ein fruehes Signal dort muesste flattern oder der
#     spaeteren Gutschrift widersprechen. Ein Handlauf mit Wahl meldet weiter an der Mindestdauer. Seit die Programmwahl
#     Automatik setzt (B, 23.09.) und A2 nach einem gewerteten Handlauf ausschaltet, entsteht ein Handlauf mit Wahl nur
#     noch, wenn die Maschine bei eingeschalteter Dose von Hand gestartet wird (Fertigmeldungen seit 24.09.: zwei
#     Handlaeufe, beide Spuelmaschine sp-05, 60,0 und 61,1 min bei 60 min Nenndauer - dort gaebe es nichts zu gewinnen).
#   - Eine Pause NACH Laufbeginn + kuerzester gelernter Dauer (Spuelstopp, eine ungemessene Trocknerpause) meldet frueh
#     und nimmt bei der Wiederaufnahme zurueck. Die Dose bleibt davon unberuehrt - geschaltet wird hier nichts.
#   - Die Nenndauer-Unterkante wird bei einer Pflege waehrend des Laufs sofort wirksam (anders als die Oberkante, siehe
#     programm_nenndauer_fuer_lauf); faellt der Pausenschutz dadurch mitten im Lauf, nimmt der naechste Takt zurueck.
#   - Endet der Lauf ohne Gutschrift (Laufklammer), bleibt ein frueh gemeldetes Ende stehen; die Zeile vergisst es.
#
# ---------------------------------------------------------------------------------------------------------------------
# 1b  DIE UMLADEFRIST (UMLADEFRIST_MINUTEN = 60, an APPLIANCE_STARTUP_GRACE_BY_PROFILE)
#
# DIE REGEL. Ein Geraet, das Strom bekommt, BEVOR es beladen ist - also eines, das auf den Menschen wartet -, bekommt statt
# der Anlaufgnade die Umladefrist. Das ist eine Eigenschaft des PROFILS, nie eines Geraets: PROFILE_RUNS_IMMEDIATELY
# ("released means start now", heute dryer) ist genau die Menge, deren Dose bei der Freigabe (Programmwahl B2, Jetzt,
# Laden) eingeschaltet wird und dann auf das Umladen wartet (umladefrist_gilt). Nach Ablauf geht die Dose STILL aus:
# idle, kein failed_start_count, kein _failed_start (also keine Logzeile "drew no power", keine persistent_notification
# "liess sich nicht starten"), der Zeitpunkt steht in umladefrist_aus_at, und die Lage traegt FERTIG_ANZEIGE_MINUTEN lang
# den Hinweis "umladefrist_abgelaufen". Die Programmwahl bleibt; eine erneute Wahl gibt wieder Strom (B2).
#   Die Anlaufgnade fuer Maschinen, die schon laufen SOLLEN (washer / dishwasher nach "Dose an"), bleibt unveraendert -
#   anlauf_frist_s ist fuer sie Zeichen fuer Zeichen die Bedingung davor (Anlaufgnade oder 45-min-Klammer, die kleinere).
#   EINE Frist fuer beide Waechter: der running-Zweig und fehlstart_nach_aus (N4) fragen dieselbe anlauf_frist_s.
# DIE LAUFKLAMMER (R-VORRANG) - BERICHTIGT IM URTEIL 27.09.2026. Hier stand: die Klammer zaehlt ab powered_at, darum sinkt
# die Obergrenze der Nenndauer auf 360 - 5 - 60 - 1 = 294. Das sicherte nur EINEN Lauf mit Nenndauer: eine verschmolzene
# zweite Ladung (1c) oder eine Programmzeile aus ihr (332 min) lief nach 22-59 min Umladezeit in die Klammer - gemessen am
# 21.09., Schnitt mitten in der zweiten Ladung, ohne Meldung. Seitdem zaehlt sie am Profil mit Umladefrist ab dem
# LAUFBEGINN (laufklammer_anker, Block URTEIL unten), und die Obergrenze ist wieder 334 (die 20 min der Spuelmaschine).
# WAS DAS NICHT ABDECKT: ein toter Messstecker am Trockner haelt die Dose jetzt 60 statt 45 min (Betreiberfreigabe);
# der Hinweis verschwindet nach 60 min auch dann, wenn niemand die Kachel gesehen hat - das Aus steht im Log nicht als
# Fehler, aber umladefrist_aus_at bleibt bis zum naechsten Einschalten in der Zeile.
#
# ---------------------------------------------------------------------------------------------------------------------
# 1c  KEINE VERSCHMOLZENEN LADUNGEN - GEMESSEN NICHT SICHER TRENNBAR, DARUM EINE SCHNITTSTELLE UND EIN HINWEIS
#
# DER FALL. Beginnt eine neue Ladung, nachdem das Ende erkannt ist, und nur die Mindestdauer haelt den Lauf, dann macht
# ihr Laufbeleg das Gutschriftende wieder auf, und beide werden EIN Lauf (Block "Verschmelzen ist der Normalfall" oben).
# Am 21.09. gutgeschrieben: 261,4 min tr2-04 (tests/fixtur_trockner2_doppelladung.py). Das vergiftet die Lernwerte, auf
# die Stufe 3 bauen soll.
# GEMESSEN (Recorder 17.-27.09.2026, sensor.*_power, nur gelesen; dazu die washdata-Spuren 22.03.-15.08.2026 mit ~33 s
# Abtastung, /config/.storage/ha_washdata.*, nur gelesen):
#   PAUSEN INNERHALB EINES PROGRAMMS (Ruhe im Band, mindestens CYCLE_END_HOLD_MINUTES, vor dem Programmende):
#     Trockner 2: keine - in den fuenf Laeufen des Recorders keine Ruhe ueber 1 min vor dem Programmende, in den sieben
#       sekundengenauen Laeufen der Knitterfixtur 0 von 910 Lesungen im Band; der Knitterschutz DANACH ruht 3,6-4,0 min.
#     WM2: 1,8 min (21.09., in der Eroeffnung) - sonst keine ueber 1 min.  WM1: keine in vier Laeufen des Recorders.
#     WM1 washdata 05.06.: 7,3 / 5,8 / 37,8 / 9,0 min in einem 331-min-Zyklus (Eco), ab Minute 13,8 / 40,3 / 54,2 / 176.
#     Spuelmaschine: im Recorder keine ueber 1 min zwischen den Lesungen ab 40 W; die Eroeffnungen mit 11-18 min Stillstand
#       (12.09./13.09./15.09., Block DIE ZAHLEN oben) liegen VOR dem Hauptprogramm.
#   ABSTAND ZWISCHEN ZWEI LADUNGEN DERSELBEN MASCHINE (Programmende bis zur ersten Lesung ab 40 W der naechsten):
#     WM2 23.09.: 6,4 min Ruhe (die zweite Ladung zieht 79 s nach dem Ende der alten 5-min-Regel).
#     WM1 washdata: 6,9 / 9,4 / 9,5 min (25.05., 25.07., 31.07. - Doppelzyklen von 106-119 min bei 45-60-min-Programmen).
#     Trockner 2 21.09.: 19,1 min (13:59:55 bis 14:18:58). Ab der Umladezeit Waesche -> Trockner: Median 46 min (washdata).
#   DIE UEBERLAPPUNG: Pausen 5,8-37,8 min gegen Abstaende 6,4-19,1 min. An der Laenge der Ruhe ist nicht zu entscheiden, ob
#   das Programm pausiert oder die naechste Ladung beginnt. Die LAGE der Ruhe (vor oder nach Laufbeginn + kuerzester
#   gelernter Dauer, der Pausenschutz aus 1a) trennt die bekannten Faelle - aber sie ist eine Wette auf die ungemessenen:
#   ein Spuelstopp kurz vor dem Schleudern, eine Pause des Trockners (Wette (c) am Knitterschutz-Block). Getrennt hiesse
#   dann: die erste Haelfte gutgeschrieben und "fertig" gemeldet, waehrend die Waesche im Wasser steht. Das verbietet der
#   Auftrag ("eine echte Programmpause darf nie als Ende gelten"). Dazu: an BEIDEN gemessenen Doppelladungen haette der
#   Pausenschutz NICHT erkannt (WM2 23.09.: 77,1 min unter 77,98, dem kuerzesten der vier aelteren Laeufe, die die Zeile heute
#   fuehrt; Trockner 21.09.: 145,6 min unter der Nenndauer-Unterkante von Extratrocken 165, eine Programmzeile gab es nicht).
# ENTSCHEIDUNG: ohne Wunsch wird nicht getrennt (heute EIN Lauf wie bisher). Stattdessen:
#   (1) DIE SCHNITTSTELLE FUER STUFE 2: _step_device(ladung_wartet=...). Setzt Stufe 2 es (ein Wunsch "trocknen" wartet auf
#       genau dieses Geraet), trennt ladung_trennen_felder im Takt der Wiederaufnahme: Ladung 1 wird bis zum gemeldeten Ende
#       gutgeschrieben (Dauer bis lauf_gutschrift_bis, Energie und Spitze aus dem Zaehler VOR diesem Takt, Programmgutschrift
#       und Fertigmeldung mit frueh_gemeldet ueber den Block "Umbau Stufe 2"), Ladung 2 beginnt als neuer Lauf mit der ersten
#       Arbeitslesung der Wiederaufnahme (Takt minus lauf_arbeit_s), eigener Laufklammer (powered_at) und eigenem
#       Energiezaehler; kein Schaltbefehl, keine Ruecknahme. Getrennt wird NUR nach einem gemeldeten Ende - der Pausenschutz
#       bleibt also auch mit Wunsch. Heute setzt niemand das Argument; die Suite pinnt, dass es ohne Wirkung ist.
#   (2) DER HINWEIS: solange ein Ende gemeldet ist, sagt die Lage "neue_ladung_zaehlt_mit" mit der Uhrzeit, bis zu der die
#       Dose an bleibt. Wer vorher neu belaedt und startet, bekommt einen gemeinsamen Lauf; danach geht die Dose aus, und
#       eine neue Wahl gibt wieder Strom (B2) - dann ist es ein eigener Lauf.
# WAS DIE SCHNITTSTELLE NICHT ABDECKT: Ladung 2 beginnt ohne Programmwahl (die Wahl beschreibt EINEN Lauf und wird mit der
# Gutschrift von Ladung 1 geleert) - die Mindestdauer fuer Ladung 2 muss Stufe 2 mitbringen (das Programm aus dem Wunsch).
# Der Anlauf von Ladung 2 bis zur ersten Arbeitslesung nach der Ruhe zaehlt nicht (21.09.: die Trommel ab 14:18:58 mit 92 W
# liegt als geduldeter Stoss noch in der Ruhe, Ladung 2 beginnt mit dem Verdichter 14:19:49); seine Energie rechnet die
# aufmachende Lesung ueber die Zeit seit der ersten Arbeitslesung (_accumulate_cycle_energy, gedeckelt).
#
# ---------------------------------------------------------------------------------------------------------------------
# 1d  EINE TROCKNERZEIT - EINE RECHNUNG FUER DAS ERWARTETE ENDE (erwartete_dauer)
#
# Minuten ab Laufbeginn: von, erwartet, bis, quelle. Rangfolge: PROGRAMMZEILE (von = kuerzester gelernter Lauf, erwartet =
# ihr Mittel) > NENNDAUERBAND (von = Unterkante, erwartet = Oberkante) > GERAETEDAUER (Handvorgabe oder gelernte Geraetedauer,
# von = erwartet). bis ist immer die Mindestdauer, an der fruehestens abgeschaltet wird (lauf_programmdauer_min) - so zeigt
# die Lage nie ein Ende, das dem Abschalten widerspricht: ende_erwartet <= ende_bis, und das Dose-Aus liegt fruehestens bei
# ende_bis + Haltezeit. Fuer ALLE Programmgeraete, gepinnt an allen 31 Programmen der Liste.
# LESER: die Lage (ende_anzeige: ende_erwartet, ende_von, ende_bis, ende_quelle, Restzeit, Fortschritt, Nachlauf - fuer
# "laeuft" UND "geplant"), der Pausenschutz aus 1a (von) und das fruehe Signal (strom_bis). Der Planer rechnet weiter mit
# planwerte; dass er diese Funktion bekommt, ist Stufe 3 ("spaeter Plan").
# WAS SICH AENDERT: nur dort, wo ein Nenndauerband steht und keine Programmzeile - dort zeigte die Lage bis heute die
# Geraetedauer (27.09. Trockner 2: 15:50:51), jetzt die Oberkante (17:05:57) und die Spanne (16:08:57-17:05:57). Mit
# Programmzeile ist ende_erwartet Zeichen fuer Zeichen die Zahl davor (planwerte nimmt dieselbe Programmzeile); ohne Wahl die
# Geraetedauer wie davor. dauer_min und dauer_quelle der Lage bleiben die PLANdauer.
# WAS DAS NICHT ABDECKT: die Karte liest ende_von / ende_bis noch nicht (Karte 591 laeuft, die Karte wird hier nicht
# angefasst) - sie zeigt weiter "Ende ca." aus ende_erwartet, also die Oberkante, bis das Ende erkannt ist. Die Blueprint
# Sperrbildschirm zaehlt nur bei dauer_quelle programm/hand herunter; an ihr aendert sich nichts.
# ======================================================================
EREIGNIS_FOXPLUGS_ENDE_ERKANNT = "foxcore_foxplugs_ende_erkannt"

HINWEIS_TEXTE: dict[str, str] = {
    "umladefrist_abgelaufen": "Kein Start innerhalb von {frist} min - Strom wieder aus. Zum Trocknen das Programm erneut wählen.",
    "neue_ladung_zaehlt_mit": "Ende erkannt - die Dose bleibt bis {zeit} an. Eine neue Ladung davor zählt zu diesem Lauf.",
}


def umladefrist_gilt(profile: str) -> bool:
    """1b: Wartet die Dose dieses Profils nach dem Einschalten auf den MENSCHEN (Umladen), statt auf eine gestartete Maschine?

    Genau die Profile, die bei der Freigabe sofort Strom bekommen (PROFILE_RUNS_IMMEDIATELY) - eine Eigenschaft des
    Profils, nie eines Geraets (Betreiberregel 18.09.2026).
    """
    return profile in PROFILE_RUNS_IMMEDIATELY


def anlauf_frist_s(profile: str, *, voreinstellungen: dict[str, Any] | None) -> float:
    """1b: Wie lange der Anlaufwaechter eine eingeschaltete Dose ohne Laufbeginn stehen laesst, in Sekunden.

    Mit der Umladefrist des Geraets (umladefrist_minuten, seit 3e Klasse oder Voreinstellung); sonst die Bedingung davor, Zeichen fuer Zeichen: die Anlaufgnade des Profils oder
    STARTUP_HARD_LIMIT_MINUTES, die kleinere. EINE Stelle fuer den running-Zweig und fehlstart_nach_aus.
    """
    if umladefrist_gilt(profile):
        return umladefrist_min(profile, voreinstellungen) * 60.0
    return min(_startup_grace_s(profile, voreinstellungen=voreinstellungen), STARTUP_HARD_LIMIT_MINUTES * 60.0)


def umladefrist_aus_felder(now_ts: float) -> dict[str, Any]:
    """1b: das stille Aus nach der Umladefrist - dieselben Laufspalten wie _failed_start_update, ohne Zaehler, idle. Rein."""
    return {
        "cycle_started_at": None,
        "below_baseline_since": None,
        "scheduled_start_utc": None,
        "scheduled_end_utc": None,
        "powered_at": None,
        "state": "idle",
        "umladefrist_aus_at": now_ts,
    }


def umladefrist_nach_takt(stored: dict[str, Any] | None, result: dict[str, Any] | None) -> dict[str, Any]:
    """1b: den Zeitpunkt des stillen Aus leeren, sobald das Geraet idle verlaesst (ein neuer Auftrag) - nur, was gesetzt war."""
    z = {**(stored or {}), **{k: v for k, v in (result or {}).items() if not k.startswith("_")}}
    if _number(z.get("umladefrist_aus_at")) is None or z.get("state") == "idle":
        return {}
    return {"umladefrist_aus_at": None}


def erwartete_dauer(
    zeile: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None, hand_min: Any = None
) -> dict[str, Any]:
    """1d: das erwartete Ende EINES Laufs in Minuten ab Laufbeginn - von, erwartet, bis und die Quelle. Rein.

    Rangfolge Programmzeile (von = kuerzester gelernter Lauf, erwartet = Mittel) > Nenndauerband (von = Unterkante,
    erwartet = Oberkante) > Geraetedauer (hand_min, sonst die gelernte Geraetedauer). bis ist die Mindestdauer
    (lauf_programmdauer_min), an der fruehestens abgeschaltet wird, und nie kleiner als erwartet. Ohne jede Dauer alles None.
    """
    z = zeile or {}
    prog = programmzeile or {}
    programm_id = gewaehltes_programm(z, now_ts)
    von = erwartet = quelle = None
    if programm_id is not None and prog.get("programm_id") in (None, programm_id) and _programmzeile_traegt(prog):
        zyklen = [d / 60.0 for d in _load_cycles(prog.get("cycles_logged_json")) if d > 0.0]
        mittel = _number(prog.get("learned_duration_minutes"))
        if mittel and zyklen:
            von, erwartet, quelle = min(zyklen + [mittel]), mittel, "programm"
    if quelle is None and programm_id is not None:
        oben = sperre_nenndauer_min(programm_id, z)
        if oben is not None and oben > 0.0:
            unten = _number((programm_eintrag(programm_id) or {}).get("dauer_min_von"))
            von, erwartet, quelle = min(unten, oben) if unten is not None and unten > 0.0 else oben, oben, "nenndauer"
    if quelle is None:
        geraet = _number(hand_min) or _number(z.get("learned_duration_minutes"))
        if geraet is not None and geraet > 0.0:
            von = erwartet = geraet
            quelle = "geraet"
    if quelle is None:
        return {"von": None, "erwartet": None, "bis": None, "quelle": None}
    mindest = ende_zaehlboden_min(z, now_ts, programmzeile)  # Regel P 27.09.2026: gemessen der Boden F, sonst die Mindestdauer (Dateiende)
    return {"von": von, "erwartet": erwartet, "bis": max(erwartet, mindest) if mindest is not None else erwartet, "quelle": quelle}


def ende_pausenschutz_min(zeile: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None) -> float | None:
    """1a: die kuerzeste plausible Dauer des gewaehlten Programms - kuerzester gelernter Lauf, sonst Nenndauer-Unterkante, sonst None."""
    dauer = erwartete_dauer(zeile, now_ts, programmzeile)
    return dauer["von"] if dauer["quelle"] in ("programm", "nenndauer") else None


def ende_erkannt_um(zeile: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None) -> float | None:
    """1a: das ERKANNTE echte Ende (Ruhebeginn) eines laufenden Laufs, den nur noch die Mindestdauer haelt - oder None. Rein.

    Erkannt heisst: running oder Einlernen, lauf_gutschrift_bis steht, und die Ruhe begann nicht vor Laufbeginn +
    ende_pausenschutz_min. Ohne Pausenschutz-Grundlage nie.
    """
    z = zeile or {}
    if str(z.get("state") or "") not in ("running", "calibrating_learning"):
        return None
    beginn, bis = _number(z.get("cycle_started_at")), _number(z.get("lauf_gutschrift_bis"))
    if beginn is None or bis is None:
        return None
    boden = ende_pausenschutz_min(z, now_ts, programmzeile)
    return bis if boden is not None and bis - beginn >= boden * 60.0 and ende_regel(z, now_ts, programmzeile)["regel"] == "kaltstart" else None  # Regel P 27.09.2026: gemessen meldet das Aus (Dateiende)


def fruehestes_aus_ts(zeile: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None) -> float | None:
    """1a/1c: wann die Dose eines ruhenden Laufs fruehestens ausgeht - Laufbeginn + Oberkante (erwartete_dauer) + Haltezeit.

    Das Aus selbst entscheidet der running-Zweig (lauf_ruhe_ab); diese Zahl ist seine Vorhersage fuer eine Maschine, die bis
    dahin ruht - dieselbe fuer das fruehe Signal (strom_bis) und den Hinweis der Lage. None ohne Laufbeginn oder Dauer.
    """
    z = zeile or {}
    beginn = _number(z.get("cycle_started_at"))
    oben = erwartete_dauer(zeile, now_ts, programmzeile)["bis"]
    basis = None if beginn is None or oben is None else beginn + (oben + CYCLE_END_HOLD_MINUTES) * 60.0
    # 06.11.2026 (Block NULLWATT, Nacharbeit B5): ruht das Geraet schon bei 0 W hinter echter Arbeit, geht die Dose im running-Zweig
    # 15 min nach Beginn dieser Ruhe aus - der Hinweis "die Dose bleibt bis ..." und strom_bis nennen dann diese Zeit
    nw = nullwatt_aus_ts(z, z.get("below_baseline_since"), now_ts) if str(z.get("state") or "") == "running" else None
    return basis if nw is None else nw if basis is None else min(basis, nw)


def ende_erkannt_paket(
    zeile: dict[str, Any], now_ts: float, programmzeile: dict[str, Any] | None, profile: str, erkannt: bool, ende: float
) -> dict[str, Any]:
    """1a: das Paket "_ende_erkannt" - Signal (erkannt True) oder Ruecknahme (False) des Endes `ende`. Rein."""
    beginn = _number(zeile.get("cycle_started_at")) or ende
    return {
        "erkannt": erkannt,
        "profile": profile,
        "programm_id": gewaehltes_programm(zeile, now_ts),
        "dauer_min": round((ende - beginn) / 60.0, 1),
        "beendet_um": _als_iso(ende),
        "strom_bis": _als_iso(fruehestes_aus_ts(zeile, now_ts, programmzeile)),
        "lauf_art": fertig_lauf_art(zeile, str(zeile.get("state") or "")),
    }


def ende_erkannt_nach_takt(
    stored: dict[str, Any] | None, result: dict[str, Any] | None, profile: str, now_ts: float,
    programmzeile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """1a: was dieser Takt zum fruehen Signal beitraegt - die Spalte ende_gemeldet_um und die privaten Schluessel. Rein.

    Endet der Lauf in diesem Takt (Gutschrift) oder gibt es keinen mehr, wird die Spalte geleert, und mit einer
    Fertigmeldung kommt "_frueh_gemeldet" (war ein Ende gemeldet?). Laeuft er weiter: ein NEU erkanntes Ende wird gemerkt
    und gemeldet ("_ende_erkannt", erkannt True), ein gemeldetes, das nicht mehr erkannt ist, zurueckgenommen (False).
    """
    z, r = stored or {}, result or {}
    nach = {**z, **{k: v for k, v in r.items() if not k.startswith("_")}}
    gemeldet = _number(z.get("ende_gemeldet_um"))
    lauf = str(nach.get("state") or "") in ("running", "calibrating_learning") and _number(nach.get("cycle_started_at")) is not None
    if "last_cycle_duration_s" in r or not lauf:
        raus: dict[str, Any] = {"ende_gemeldet_um": None} if gemeldet is not None else {}
        if "_fertig" in r:
            raus["_frueh_gemeldet"] = gemeldet is not None
        return raus
    jetzt = ende_erkannt_um(nach, now_ts, programmzeile)
    if gemeldet is None and jetzt is not None:
        return {"ende_gemeldet_um": jetzt, "_ende_erkannt": ende_erkannt_paket(nach, now_ts, programmzeile, profile, True, jetzt)}
    if gemeldet is not None and jetzt is None:
        return {"ende_gemeldet_um": None, "_ende_erkannt": ende_erkannt_paket(z, now_ts, programmzeile, profile, False, gemeldet)}
    return {}


def fertig_mit_frueh(fertig: dict[str, Any] | None, frueh: Any) -> dict[str, Any] | None:
    """1a: das Paket der Fertigmeldung mit frueh_gemeldet - der Tick haengt es an, bevor fertigmeldung_daten es liest."""
    return {**fertig, "frueh_gemeldet": bool(frueh)} if fertig else None


def ende_erkannt_daten(paket: dict[str, Any] | None, device: dict[str, Any], device_key: str) -> dict[str, Any] | None:
    """1a: die event.data des fruehen Signals, oder None. Rein - Geraetename und Programmname kommen wie bei der Fertigmeldung dazu."""
    if not paket:
        return None
    return {
        "device_key": device_key,
        "name": str(device.get("name") or device_key),
        **paket,
        "programm_name": programm_name_fuer(device_key, paket.get("programm_id")),
    }


def ende_erkannt_melden(hass: Any, paket: dict[str, Any] | None, device: dict[str, Any], device_key: str) -> dict[str, Any] | None:
    """1a: das fruehe Signal auf den HA-Bus (hass.bus.fire, Executor wie die Fertigmeldung) - ein geplatzter Listener nimmt
    den Takt nicht mit (Bauform fertigmeldung_melden). Gibt die gefeuerten Daten zurueck, sonst None."""
    daten = ende_erkannt_daten(paket, device, device_key)
    if daten is None:
        return None
    try:
        hass.bus.fire(EREIGNIS_FOXPLUGS_ENDE_ERKANNT, daten)
    except Exception:  # noqa: BLE001 - genau der Sinn dieser Funktion
        _LOGGER.exception("FOXplugs: das fruehe Signal fuer %s konnte nicht gefeuert werden - der Takt laeuft weiter", device_key)
        return None
    _LOGGER.info(
        "FOXplugs: %s - Ende %s (%s, %.1f min, Ende %s)", daten["name"], "erkannt" if daten.get("erkannt") else "zurueckgenommen",
        daten.get("programm_name") or daten.get("programm_id") or "ohne Programmwahl", daten.get("dauer_min") or 0.0, daten.get("beendet_um"),
    )
    return daten


def ladung_trennen_felder(
    stored: dict[str, Any] | None, result: dict[str, Any] | None, power_w: float | None, now_ts: float, ladung_wartet: Any = None,
) -> dict[str, Any]:
    """1c: die Schnittstelle fuer Stufe 2 - trennt im Takt der Wiederaufnahme Ladung 1 und Ladung 2, sonst {}. Rein.

    Nur wenn ladung_wartet gesetzt ist (heute nie), ein Ende gemeldet war (ende_gemeldet_um, also MIT Pausenschutz) und
    lauf_nach_takt das Gutschriftende in DIESEM Takt wieder aufgemacht hat. Ladung 1: Gutschrift bis zum gemerkten Ende,
    Energie aus dem Zaehler vor diesem Takt. Ladung 2: Beginn = diese Lesung minus lauf_arbeit_s, eigene Laufklammer und
    eigener Energiezaehler. Die Programmzeile bekommt diese Funktion NICHT - sie entscheidet an der Spalte ende_gemeldet_um,
    in der der Pausenschutz schon steckt (Riegel "Trennung" der Suite: die Programmzeile erreicht nur, wer sie braucht).
    """
    if not ladung_wartet:
        return {}
    z, r = stored or {}, result or {}
    beginn, bis = _number(z.get("cycle_started_at")), _number(z.get("lauf_gutschrift_bis"))
    if beginn is None or bis is None or _number(z.get("ende_gemeldet_um")) is None:
        return {}
    if "lauf_gutschrift_bis" not in r or r.get("lauf_gutschrift_bis") is not None or _number(r.get("cycle_started_at")) is None:
        return {}
    arbeit = _number(r.get("lauf_arbeit_s", z.get("lauf_arbeit_s"))) or 0.0
    beginn2 = max(bis, now_ts - arbeit)
    dauer1 = bis - beginn
    leer = {"cycle_energy_wh": None, "energy_sample_at": None, "cycle_peak_power_w": None}
    return {
        "last_cycle_started_at": beginn,
        "last_cycle_ended_at": bis,
        "last_cycle_duration_s": dauer1,
        **_credit_cycle_energy(z, dauer1),
        "cycle_started_at": beginn2,
        "powered_at": beginn2,
        "below_baseline_since": None, **{k: None for k in LAUF_BEOBACHTUNG_SPALTEN},  # Regel P 27.09.2026: Ladung 2 beginnt ohne Beobachtung
        **_accumulate_cycle_energy({**z, **leer}, now_ts, power_w, anker=beginn2),
    }


def ende_anzeige(
    zeile: dict[str, Any] | None, programmzeile: dict[str, Any] | None, now: datetime, beginn: datetime | None,
    laeuft: bool, hand_bloecke: Any = None,
) -> dict[str, Any]:
    """1d: die Endfelder der Lage aus erwartete_dauer - fuer einen laufenden Lauf (laeuft, mit Restzeit, Fortschritt, Nachlauf)
    oder einen geplanten (nur das Ende). Ein gemeldetes Ende (1a) ersetzt das erwartete. Rein."""
    leer: dict[str, Any] = {"ende": None, "von": None, "bis": None, "quelle": None, "erkannt_um": None,
                            "nachlauf": False, "restzeit_min": None, "fortschritt_prozent": None}
    if beginn is None:
        return leer
    z = zeile or {}
    now_ts = now.timestamp()
    dauer = erwartete_dauer(z, now_ts, programmzeile, float(int(hand_bloecke) * 15) if hand_bloecke else None)
    if not dauer["erwartet"]:
        return leer
    b = beginn.timestamp()
    erkannt = (_number(z.get("ende_gemeldet_um"))
               if laeuft and str(z.get("state") or "") in ("running", "calibrating_learning") else None)
    minuten = (erkannt - b) / 60.0 if erkannt is not None else dauer["erwartet"]
    raus = {**leer, "ende": beginn + timedelta(minutes=minuten), "von": _als_iso(b + dauer["von"] * 60.0),
            "bis": _als_iso(b + dauer["bis"] * 60.0), "quelle": dauer["quelle"], "erkannt_um": _als_iso(erkannt)}
    if laeuft:
        vergangen = (now - beginn).total_seconds() / 60.0
        raus.update(
            nachlauf=erkannt is None and vergangen >= minuten,
            restzeit_min=round(max(0.0, minuten - vergangen), 1),
            fortschritt_prozent=round(min(100.0, max(0.0, vergangen / minuten * 100.0)), 1) if minuten > 0.0 else 100.0,
        )
    return raus


def lage_hinweis(
    state: str, zeile: dict[str, Any] | None, programmzeile: dict[str, Any] | None, now_ts: float, *, frist_min: float
) -> dict[str, Any]:
    """1b/1c: der Hinweis der Lage (Kennung und Satz) - Umladefrist abgelaufen, oder: eine neue Ladung zaehlt mit. Rein."""
    z = zeile or {}
    aus = _number(z.get("umladefrist_aus_at"))
    if state == "idle" and aus is not None and 0.0 <= now_ts - aus < FERTIG_ANZEIGE_MINUTEN * 60.0 and not handlauf_laeuft(z):
        return {"hinweis": "umladefrist_abgelaufen",
                "text": HINWEIS_TEXTE["umladefrist_abgelaufen"].format(frist=f"{frist_min:g}")}
    aus_ts = fruehestes_aus_ts(z, now_ts, programmzeile)
    if state in ("running", "calibrating_learning") and _number(z.get("ende_gemeldet_um")) is not None and aus_ts is not None:
        zeit = dt_util.as_local(datetime.fromtimestamp(aus_ts, tz=timezone.utc)).strftime("%H:%M")
        return {"hinweis": "neue_ladung_zaehlt_mit", "text": HINWEIS_TEXTE["neue_ladung_zaehlt_mit"].format(zeit=zeit)}
    return pause_hinweis(state, z, programmzeile, now_ts)  # Regel P 27.09.2026: der Grund eines Kaltstarts (Dateiende)


# ======================================================================
# 27.09.2026 - URTEIL UEBER STUFE 1 (Gegenpruefung von 5284308/57247b0, zwei Pruefer; tests/test_foxplugs_step.py, Suchbegriff
# "27.09. Urteil"). Zwei Reparaturen, beide an EIGENSCHAFTEN des Profils (umladefrist_gilt), nie an einem Geraet.
#
# (1) DIE UMLADEFRIST VERBRAUCHT DIE LAUFKLAMMER NICHT (Befund BLOCKIEREND, bestaetigt). Die Klammer zaehlte ab powered_at, und
#     powered_at setzt am Trockner die WAHL - bis zu 60 min vor dem Laufbeginn. Nachgefahren an den echten Lesungen vom 21.09.
#     (tests/fixtur_trockner2_doppelladung.py), nur die Umladezeit verschoben: bis 21 min wie bisher, ab 22 min run_hard_limit
#     ohne Gutschrift und ohne Meldung, ab rund 28 min MITTEN in der zweiten Ladung (59 min: um 16:34, 31 min vor ihrem Ende).
#     Dieselbe Ursache an EINER Ladung, sobald eine Programmzeile aus einer verschmolzenen Doppelladung stammt (332 min, so
#     schreibt 1c sie ohne Wunsch gut): ab 30 min Umladezeit kein Wort (Befund ERNST, bestaetigt). Die Obergrenze 294 der
#     Nenndauer sicherte nur einen Lauf mit Nenndauer, nicht diese beiden.
#     REGEL: am Profil mit Umladefrist zaehlt die Klammer ab dem Laufbeginn (laufklammer_anker), vor dem Laufbeginn ab powered_at
#     (dort beendet ohnehin der Anlaufwaechter die Umladefrist nach 60 min). Alle anderen Profile wie bisher ab powered_at: dort
#     liegt zwischen Einschalten und Laufbeginn hoechstens die Anlaufkarenz (15/20 min), und das rechnet die Obergrenze ein.
#     Folge: die Obergrenze der Nenndauer ist wieder 334 (die 20 min der Spuelmaschine), der Trockner hat 354.
#     NOTAUSGANG BLEIBT: stirbt der Messstecker mitten im Lauf, schneidet die Klammer den Trockner 360 min nach dem Laufbeginn
#     (gepinnt, U3). Die Dose eines Trockners ist damit hoechstens 60 + 360 min an (bis dahin 360, die Klammer zaehlte ab dem
#     Einschalten); ohne laufende Maschine davon hoechstens die 60 min Umladefrist (Betreiberfreigabe 27.09. ueber der 45-min-Klammer).
#
# (2) ABBRECHEN WAEHREND DER UMLADEFRIST (Befund ERNST, bestaetigt). Solange der Trockner auf den Menschen wartet (running, kein
#     Laufbeginn), galt Abbrechen als "laeuft" - 15 min lang bis 1b, seitdem 60 min. Die Lage bot keinen Knopf, ein Fehltipp auf ein
#     Programm (B2 gibt Strom) liess sich nur am Schalter der Dose zuruecknehmen. Gegen "manueller Eingriff steht ueber allem".
#     REGEL: am Profil mit Umladefrist, in running OHNE Laufbeginn (umladen_wartet), ist Abbrechen erlaubt. BERICHTIGT IM URTEIL 2
#     (Block unten): hier stand "der Dienst schreibt idle und leert powered_at, der Takt fragt den Handlauf-Merker" - der Merker
#     zaehlte den gedrehten Drehschalter (15-17 W) als Lauf, und ein Takt ohne Schalterlesung verbrauchte den Wunsch; beides liess
#     die Dose ohne Grenze an. Jetzt setzt der Dienst nur den Wunsch, und der Takt mit Schalterlesung entscheidet an der Laufschwelle.
#     UNVERAENDERT: jedes andere Profil in running (die Dose ist fuer einen Lauf an, die Maschine kann in einer stromarmen
#     Eroeffnung stecken - Betreiberentscheidung 13.09.2026), und der Trockner nach dem Laufbeginn.
# WAS DAS NICHT ABDECKT: die Programmwahl waehrend der Umladefrist bleibt "laeuft" (umstellen = Abbrechen, dann neu waehlen);
# der Hinweis "neue_ladung_zaehlt_mit" erscheint nur nach einem erkannten Ende, also nicht im Fall vom 21.09. ohne
# Programmzeile (Ladung 1 unter der Nenndauer-Unterkante) - dort verschmelzen zwei Ladungen weiter still (Stufe 2).
# ======================================================================
def laufklammer_anker(stored: dict[str, Any] | None, profile: str) -> float | None:
    """Urteil 27.09.2026: ab wann die Laufklammer zaehlt - powered_at, am Profil mit Umladefrist ab dem Laufbeginn. Rein.

    Ohne powered_at None (dann greift die Klammer nicht, wie davor). max(): ein Laufbeginn liegt nie vor dem Einschalten; steht er
    doch davor (uebernommener Handlauf), bleibt es beim spaeteren Zeitpunkt.
    """
    z = stored or {}
    an = _number(z.get("powered_at"))
    beginn = _number(z.get("cycle_started_at"))
    if an is not None and beginn is not None and umladefrist_gilt(profile):
        return max(an, beginn)
    return an


def umladen_wartet(zeile: dict[str, Any] | None, profile: str) -> bool:
    """Urteil 27.09.2026: wartet diese Dose die Umladefrist ab - Profil mit Umladefrist, running, eingeschaltet, KEIN Laufbeginn?"""
    z = zeile or {}
    return (umladefrist_gilt(profile) and str(z.get("state") or "") == "running"
            and _number(z.get("powered_at")) is not None and _number(z.get("cycle_started_at")) is None)


def umladen_abbrechen_felder(zeile: dict[str, Any] | None, profile: str) -> dict[str, Any]:
    """Urteil 27.09.2026, seit Urteil 2 die Felder des TAKTS: was Abbrechen in der Umladefrist schreibt, wenn kein Lauf begann - sonst {}.

    idle wie Abbrechen in armed/scheduled, powered_at und die Laufspalten leer (ohne powered_at zaehlt kein Waechter mehr), dazu
    ein offenes Einschalten. Wahl und Dose setzt umladen_abbrechen_nach_takt. Rein.
    """
    if not umladen_wartet(zeile, profile):
        return {}
    return {"state": "idle", "powered_at": None, "cycle_started_at": None, "below_baseline_since": None, "scheduled_start_utc": None,
            "scheduled_end_utc": None, "plan_note": None, "plan_solar_kwh": None, "einschalten_offen_seit": None, "einschalten_versuche": None}


# ======================================================================
# 27.09.2026 - URTEIL 2 UEBER STUFE 1 (Gegenpruefung von 2891910, drei Pruefer; tests/test_foxplugs_step.py, Suchbegriff
# "27.09. Urteil 2").
#
# ABBRECHEN IN DER UMLADEFRIST ENTSCHEIDET DER TAKT MIT SCHALTERLESUNG, AN DER LAUFSCHWELLE (Befund ERNST, Regression von
# 2891910, bestaetigt). Die Reparatur (2) im Block davor liess den DIENST idle schreiben und powered_at leeren; ueber die Dose
# entschied danach abbrechen_nach_takt wie in idle, mit dem Handlauf-Merker dieses Takts. Zwei Folgen, beide nachgefahren:
#   - Der Merker beginnt bei _arm_cutoff_threshold_w (Grundlast + 8, mindestens 10 W). Der gedrehte Drehschalter des Trockners
#     zieht 15-17 W (laden_sperrgrund nimmt das Profil genau deshalb aus): er galt als Lauf - kein Aus, die Wahl blieb, Abbrechen
#     danach "laeuft", eine neue Wahl "handlauf", und in idle gibt es keine Umladefrist mehr: die Dose blieb ohne Grenze an
#     (gemessen 24 h). Startete der Mensch dann, lief der Trockner als Handlauf auf die ALTE Wahl, und nach dem Ende blieb die
#     Dose an. Der Dienst hatte "angenommen" geantwortet.
#   - Las der Takt nach dem Dienst keinen Schalter (unavailable), verbrauchte er den Wunsch ohne zu schalten (die Regel vom
#     13.09. fuer idle); kam die Dose als AN zurueck, blieb sie an. Bis 57247b0 raeumte die Umladefrist nach 60 min auf.
# REGEL: in der Umladefrist (umladen_wartet) schreibt der Dienst NUR den Wunsch, wie bei einer Wahl oder einer Dose an in idle -
# die Zeile bleibt running, und mit ihr die Umladefrist und powered_at. Entscheiden tut der naechste Takt MIT Schalterlesung
# (umladen_abbrechen_nach_takt), und er fragt, was der running-Zweig in DIESEM Takt gesehen hat: einen Laufbeginn an der
# Laufschwelle (_cycle_start_threshold_w, dieselbe Schwelle wie ohne Abbrechen) - dann wird nichts abgeschnitten, die Wahl
# bleibt; sonst idle, Wahl weg, powered_at leer (umladen_abbrechen_felder), und die Dose aus, wenn sie AN meldet - ohne Fehlstart
# und ohne Hinweis der Umladefrist. Ohne Schalterlesung entscheidet kein Takt: der Wunsch bleibt stehen, die Umladefrist laeuft
# weiter (ihr Aus nach 60 min bleibt der Notausgang). Solange der Wunsch steht, ist ein zweiter Druck in Kraft (befehl_in_kraft)
# und kein Takt schaltet ein (R3). Eine Eigenschaft des Profils (umladefrist_gilt ueber umladen_wartet), nie eines Geraets.
# UNVERAENDERT: Abbrechen in idle, armed, scheduled und in der Laden-Wartezeit (dort verbraucht auch ein Takt ohne Lesung den
# Wunsch, 13.09.), jedes andere Profil in running und der Trockner nach dem Laufbeginn ("laeuft").
# WAS DAS NICHT ABDECKT: eine Leistungslesung, die zwischen Dienst und Takt fehlt, zaehlt nicht als Lauf (die Dose geht aus, wie in
# 2891910 und wie am Ende der Umladefrist); ein Trockner, dessen Dose von HAND eingeschaltet wurde (idle), fuehrt weiter den Merker
# ab 10 W - dort gilt ein gedrehter Drehschalter wie vor Stufe 1 als Handlauf.
#
# OFFEN, NICHT NEU DURCH STUFE 1 (Befund ERNST der Gegenpruefung, bestaetigt, nicht repariert): die Laufklammer zaehlt ab dem
# Laufbeginn der ERSTEN Ladung, und die Umladezeit ZWISCHEN zwei verschmolzenen Ladungen (1c) verbraucht sie weiter. Hebt eine
# Programmzeile aus einer frueheren Doppelladung die Mindestdauer ueber die Nenndauer (tr2-04: [332] oder [332; 145,3], so
# schreibt die Gutschrift eine Doppelladung ohne Wunsch), bleibt die Dose nach Ladung 1 bis Laufbeginn + 244 bzw. 337 min an,
# und eine zweite Ladung, die spaeter als rund 194 min nach Laufbeginn anfaengt, wird bei 360 min MITTEN im Programm geschnitten
# (run_hard_limit, ohne Gutschrift und Meldung). f8b8112 (Anlage) schneidet identisch. Neu durch Stufe 1 ist nur der Hinweis
# neue_ladung_zaehlt_mit, der eine Uhrzeit in diesem Fenster nennt - ihn zeichnet heute keine Karte. Die Reparatur (eine Klammer
# je Ladung, eine neue Spalte, Gesamtzeit ueber RUN_HARD_LIMIT_MAX_MINUTES) ist eine Betreiberfrage; bis dahin: die naechste
# Ladung erst nach dem Dose-Aus starten und neu waehlen.
# ======================================================================
def umladen_abbrechen_nach_takt(
    z: dict[str, Any], result: dict[str, Any], switch_is_on: bool, switch_confirmed_off: bool, profile: str
) -> dict[str, Any]:
    """Urteil 2 27.09.2026: der Takt verbraucht den Wunsch nach Abbrechen in der Umladefrist - nur mit Schalterlesung.

    z ist die Zeile VOR dem Takt (umladen_wartet), result das Ergebnis des running-Zweigs; veraendert und zurueckgegeben wird result.
    """
    if result.get("_dispatch") == "turn_on":  # R3 wie abbrechen_nach_takt: solange der Wunsch steht, kein Einschalten
        del result["_dispatch"]
    if (not switch_is_on and not switch_confirmed_off) or kette_abbrechen_wartet(z, result):  # Urteil Stufe 2 28.09.2026 F1: auch, solange ein Knitterschutz-Stoss offen ist (Dateiende)
        return result  # keine Lesung, keine Entscheidung: der Wunsch bleibt, die Umladefrist auch
    if result.get("manual_override", ABBRECHEN_WUNSCH) == ABBRECHEN_WUNSCH:
        result["manual_override"] = None
    if _number(result.get("cycle_started_at")) is not None:
        return result  # Laufbeginn in diesem Takt: nichts wird abgeschnitten, die Wahl bleibt (Betreiberentscheidung 13.09.2026)
    result.update(selected_program_id=None, selected_program_at=None, **umladen_abbrechen_felder(z, profile))
    result.pop("umladefrist_aus_at", None)  # endete die Frist im selben Takt: nach Abbrechen kein Hinweis der Umladefrist
    if switch_is_on and "_dispatch" not in result:
        result["_dispatch"] = "turn_off"
    return result


# ======================================================================
# 27.09.2026 abends - REGEL P: "FERTIG = AUS" AM ERKANNTEN ENDE (Betreiberentscheide E1 und E2; Suchbegriff in der Suite
# "27.09. Regel P"; Entwurf, Messungen und Kritik im Workflow wf_922d0319-56e, Rueckrechnung am echten Code im Commit dazu).
#
# ANLASS: der Trockner wurde von Hand ausgeschaltet, weil das Ende ewig nicht erkannt wurde; die Dose
# stand auf 1 W. Trockner 2 am 27.09., tr2-02 Schranktrocken (Nenndauer 95-152):
# echtes Ende 16:18:54, die Mindestdauer hielt die Dose bis 17:10:57 (Laufbeginn + 152 + 5), Hand-Aus 16:59:29.
#
# ENTSCHEIDE (Betreiber, 27.09.2026 abends, verbindlich):
#   E1  Die Dose geht GLEICH MIT DER FERTIGMELDUNG aus, sobald das Ende nach dieser Regel erkannt ist - nicht erst nach
#       max(T, 10 min). Den Fall WM2 23.09. (das Aus faellt 79 s vor den Start einer nachgeladenen zweiten Ladung) kennt er und
#       nimmt ihn in Kauf: Nachladen nach "fertig" ist KEIN laufendes Programm, er waehlt dann neu. Der Entscheid 1 des
#       Bauplans ("Dose-Aus bleibt an der Mindestdauer") ist damit fuer GEMESSENE Programme ueberholt (Nachtrag dort).
#   E2  Die im Recorder gemessenen Laeufe duerfen EINMALIG als Lernwerte nachgetragen werden - Pausenwerte und saubere
#       Laufdauern je Programm, nur wo die Zuordnung Lauf -> Programm belegt ist: docs/nachtrag_pausenwerte_2026-09-27.py,
#       Trockenlauf als Vorgabe, geschrieben wird erst bei der Auslieferung nach OK.
#
# DIE REGEL (ende_regel - EINE Stelle, die sagt, welche der drei gilt; alle Leser fragen sie). Die Ruheuhr bleibt, wie sie war:
# Band Grundlast + STANDBY_FLAT_BAND_W, beim Profil dryer die Stossduldung (nachlauf_ruhe), nur mit Lesung, ab Laufbeginn.
#   (1) GEMESSEN - gueltige Wahl, und die Programmzeile traegt mindestens einen beobachteten Lauf mit Pausenwerten
#       (pausen_n >= 1) an DERSELBEN Bandkante (+-ENDE_KANTE_TOLERANZ_W). Das Ende gilt, sobald die Ruhe T erreicht, gezaehlt
#       ab max(Ruhebeginn, Laufbeginn + F):
#         F = ENDE_BODEN_ANTEIL x Median der Laufdauern der Programmzeile (cycles_logged_json, die letzten fuenf);
#         T = max(Haltezeit, ENDE_PAUSE_FAKTOR x laengste gemessene innere Pause, deren ENDE hinter dem aktuellen Boden F liegt),
#             gedeckelt auf PROGRAMM_NENNDAUER_MAX_MIN + Haltezeit - F (die Laufklammer-Invariante), nie unter der Haltezeit.
#       Im Endtakt: Dose aus, Gutschrift, Fertigmeldung (E1) - ueber den Endpfad, der schon da war. Ein fruehes Signal (1a)
#       gibt es dort nicht mehr (ende_erkannt_um), also auch keine Ruecknahme.
#   (2) KALTSTART - gueltige Wahl, aber kein Pausenwert, Bandkante verschoben, Schlussphase still (unten), erster Messlauf zu kurz
#       (Urteil 27.09. nachts, Dateiende): Zeichen fuer Zeichen die Regel von 6eb9a2d - Mindestdauer, Haltezeit, das fruehe Signal 1a samt
#       Ruecknahme und Ladungstrennung. Der Lauf wird dabei beobachtet und gemessen; ab dem naechsten gilt (1).
#   (3) OHNE WAHL - kein Boden, T = max(Haltezeit, ENDE_PAUSE_FAKTOR x laengste KURZE (unter der Haltezeit) innere Pause des
#       GERAETS, pause_kurz_s, an derselben Bandkante). Laengere Pausen zaehlen dort nicht: eine verschmolzene zweite Ladung
#       trueg sonst ihren Umladeabstand als "Pause" ein.
#   (4) BEOBACHTUNGSRIEGEL fuer (1): liegen zwischen zwei Takten mit Schalter AN und Lesung mehr als ENDE_BEOBACHTUNG_LUECKE_S
#       (Neustart, OOM-Kill, Dose oder Sensor unavailable), zaehlt die Ruhe erst ab dem ersten Takt danach (lauf_beobachtet_ab),
#       und waehrend die Luecke andauert gar nicht. Eigene Spalten, nicht energy_sample_at - der Energiezaehler laeuft in JEDEM
#       running-Takt weiter, auch ohne Lesung (Kritik 4). NUR fuer (1), nicht fuer (3), obwohl der Entwurf beide nannte: (1)
#       nimmt den Schutz der Mindestdauer weg, den der Riegel ersetzt; (3) ist die Regel von 6eb9a2d, und dort ist "eine Luecke
#       zwischen zwei Lesungen im Band zaehlt als Ruhe" gewollt und in der Suite vielfach gepinnt (Wanduhr, Pin "Messwert
#       fehlt"). Ohne Wahl endet ein Lauf nach einem Neustart mitten in einer Pause also weiter wie am Stand davor.
# Ohne Laufbeleg gilt weiter die alte Regel (Ruhebeginn, Haltezeit) - wie in lauf_ruhe_ab.
#
# DIE MESSUNG DER INNEREN PAUSE (lauf_beobachtung, an allen drei Ruheuhren: running, Einlernen, Handlauf-Merker):
#   - unter der Haltezeit: jede Lesung, die die Ruheuhr zurueckstellt, beendet eine Pause (beim Trockner der Beginn des Stosses
#     ueber D/P, sonst der Takt der Lesung ueber dem Band).
#   - ab der Haltezeit: nur eine WIEDERAUFNAHME - in running/Einlernen macht LAUF_WIEDER_SEKUNDEN Arbeit das Gutschriftende
#     wieder auf (Laenge bis zur ersten Arbeitslesung, wie ladung_trennen_felder), im Handlauf (kein Gutschriftende) eine
#     Lesung ab der Laufschwelle. Ein Stoss nach der Haltezeit, der nichts wieder aufmacht, zaehlt nicht (WM1 13.09.: 29,5 W
#     fuer 6 s, 7,7 min nach dem Ende).
#   - gemerkt nur ab ENDE_PAUSE_MERK_MIN - kuerzere heben T nie ueber die Haltezeit. Die Schlussruhe zaehlt nie (sie endet nicht).
#   Gutgeschrieben in die Programmzeile (_credit_program_pause, im Takt hinter _credit_program_energy): die Pausenliste als
#   ueberdeckungsfreie Menge (pausen_front) - ein Eintrag faellt nur, wenn ein anderer ihn fuer JEDEN Boden ueberdeckt. T sinkt
#   also nie (Kritik 9, monotones Maximum); zurueck setzt es nur reset_program bzw. reset_foxplugs_learning.
#
# DIE STILLE SCHLUSSPHASE (Kritik 3; schluss_still). Ein Programm, das mit einer lastlosen Phase endet (Trocknen ohne Heizung),
# wuerde vom Kaltstart falsch gelernt: die Ruhe endet nie mit Arbeit, der Lauf gilt ab ihrem Beginn als fertig, und ab dem
# zweiten Lauf schnitte (1) die Phase ab. Geprueft wird an der SELBSTABSCHALTUNG, einer Eigenschaft des Geraets: die erste
# Lesung <= GERAET_AUS_W in der Schlussruhe (ruhe_aus_seit). Angenommene Laeufe schreiben ihren Abstand Ende -> Selbstab-
# schaltung in schluss_aus_json (Spuelmaschine gemessen 0,3-2,1 min, 21 von 22 Laeufen). Ein KALTSTARTlauf macht sein Programm
# nur dann gemessen, wenn seine Schlussruhe so endet: Selbstabschaltung spaetestens max(Haltezeit, ENDE_PAUSE_FAKTOR x
# laengster Abstand des Geraets) nach dem Ende - oder, wenn so lange nicht beobachtet wurde (Hand-Aus davor), kein Gegenbeleg.
# Sonst bleibt es Kaltstart, pause_grund = "schlussphase_still", und die Lage nennt den Grund (Hinweis "kaltstart_schlussphase").
# Pruefbar nur an einem Geraet, das sich nachweislich selbst abschaltet; ohne einen Wert in schluss_aus_json gibt es keinen Riegel.
#
# SCHALTEN: running schaltet am Ende aus wie davor (der Endpfad); der Handlauf mit GEMESSENEM Programm ebenso im Gutschrifttakt
# (handlauf_aus_nach_gutschrift - E1 ersetzt dort die Marge HANDLAUF_AUS_RUHE_MINUTEN, weil das Ende jetzt Boden + T hat und
# nicht mehr "Ruhebeginn + Haltezeit ohne zweiten Zeugen"). Ohne gemessenes Programm bleibt A2 wie am 23.09. gebaut (eigene
# Programmdauer UND 10 min Ruhe): dort ist das Ende weiter die knappste Lesart, und fuer genau diese Lage ist die Marge gemessen.
# Wartet eine Ladung (ladung_wartet, die Schnittstelle fuer Stufe 2), gibt es am erkannten Ende KEIN Aus - weder in running
# noch nach einem Handlauf; was dann mit der Dose geschieht, bringt Stufe 2 mit (heute setzt niemand das Argument).
#
# DIE RUECKRECHNUNG AM ECHTEN CODE (dieses Modul, _bedienschritt Takt fuer Takt, 20-s-Raster plus Sofort-Takt je Lesung mit 2 s
# Entprellung und neu anlaufendem Intervall wie der Koordinator; Tabelle und Verfahren: docs/rueckrechnung_regel_p_2026-09-27.md):
#   - 59 Laeufe aus dem Recorder 07.-27.09.2026 (Spuelmaschine 22, WM1 9, WM2 9, Trockner 2 11 + Fixtur 06.09., Trockner 1 7) und
#     83 washdata-Ladungen (WM1 24, WM2 20, Trockner 2 18, Trockner 1 21, Programmklasse = Geraet und Dauer +-20 %).
#   - SCHNITTE (Aus vor dem echten Ende): 0 - eingeschwungen (Werte aus den ANDEREN Laeufen des Programms), mit den Zeilen des
#     Nachtrags E2 und in der +50-%-Probe (jede innere Ruhe um die Haelfte gedehnt, Werte aus den ungedehnten Laeufen; vier
#     Phasenlagen im 20-s-Raster und ein 1-s-Takt je Lauf). Ohne Pausenwerte (Kaltstart) trifft der neue Code den alten (6eb9a2d)
#     in allen 59 Laeufen auf die Sekunde, und der alte trifft die Aus-Zeiten der Anlage bis auf die Schaltverzoegerung (2 s).
#   - Aus nach dem echten Ende, 52 FOXplugs-Laeufe, Stand 6eb9a2d mit den Zeilen der Anlage gegen Regel P nach dem Nachtrag:
#     Median 5,5 -> 6,0 min, Summe 754 -> 349 min. Trockner 2 Summe 342 -> 68 (Betreiberfall 17:11:15 -> 16:25:15), WM2 229 -> 85
#     (27.09.: 14:18:34 -> 14:04:16), WM1 56 -> 48, Spuelmaschine 127 -> 150: sp-05 hat seine Endphasenpausen (3,0 und 3,3-3,4 min)
#     hinter dem Boden, T = 6,72 min - 16 von 22 Laeufen enden bis zu 2 min SPAETER als heute. Das ist der Preis der Reserve.
#   - Ohne Wahl schneidet die WM1-Eco (washdata 05.06., Pause 7,3 min ab Minute 11,4) heute wie mit Regel P; mit Wahl haelt der
#     Boden sie (F 138,6 min, alle Pausen enden bis Minute 89,7).
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - Eine UNGEMESSENE Pause von mindestens T hinter dem Boden (Tuer lange offen, Pausetaste im letzten Zehntel eines Programms)
#     wird geschnitten und danach nie gelernt; bis 6eb9a2d hielt die Nenndauer-Oberkante sie (tr2-02: bis 152 statt ab 94,5 min).
#     An keiner Maschine gemessen - die Tuerprobe des Betreibers steht aus. Beim Trockner liegt "Tuer auf" mit 15,4-15,9 W ueber
#     dem Band; die Ruhe beginnt erst danach.
#   - Der Kaltstart haelt nur so weit, wie die Regel davor hielt: Programme ohne Nenndauer (an der Anlage 8 von 31, im Stamm 10)
#     halten den ersten Lauf nur bis zur Geraetedauer (Kritik 6, Zeile "Regel P12 KALTSTART EHRLICH").
#   - Der Riegel gilt nur fuer (1). Eine Zeile von vor der Auslieferung (lauf_gesehen_at leer) hat im ersten Takt danach keinen.
#   - Die Selbstabschaltung ist eine Heuristik an GERAET_AUS_W: am Trockner liegt nach dem Ende 0,9-1,4 W an, gelesene 0,0 W dort
#     sind Drehschalter oder Tuer (13.09. +48 min, 21.09. +10,8 min) - die Grenze wird dadurch weit, nie eng.
#   - Pausen unter ENDE_PAUSE_MERK_MIN werden nicht gemerkt; sp-05 liegt mit 3,0-3,4 min darueber. Die Bandkante bleibt tragend:
#     steigt die gelernte Grundlast der Spuelmaschine ueber rund 3,8 W, fallen ihre 8,8-9,2-W-Phasen ins Band - dann Kaltstart
#     ("bandkante"), weil die Werte nur an ihrer Kante gelten.
#   - Wartet eine Ladung, bleibt die Dose am Ende an und die Zeile geht nach idle - ohne Umladefrist. Stufe 2 muss das fortsetzen.
# ======================================================================
ENDE_PAUSE_FAKTOR = 2.0          # K: T = K x laengste Pause hinter dem Boden
ENDE_BODEN_ANTEIL = 0.9          # A: F = A x Median der Laufdauern
ENDE_PAUSE_MERK_MIN = 2.5        # kuerzere Pausen heben T nie ueber die Haltezeit (2 x 2,5 = 5) - sie werden nicht gemerkt
ENDE_BEOBACHTUNG_LUECKE_S = 60.0  # Beobachtungsriegel: groessere Luecke zwischen zwei Takten mit Lesung
ENDE_KANTE_TOLERANZ_W = 0.5      # ein Pausenwert gilt nur an seiner Bandkante +- diesem Wert
GERAET_AUS_W = 0.5               # "Geraet aus": die Selbstabschaltung liest 0,0 W; Bereitschaft nach dem Ende 0,9-3,1 W
PAUSEN_LISTE_MAX = 24            # Obergrenze der Pausenliste je Programm (ueberzaehlige werden ueberdeckend zusammengelegt)
LAUF_BEOBACHTUNG_SPALTEN = ("lauf_pausen_json", "ruhe_aus_seit", "lauf_gesehen_at", "lauf_beobachtet_ab",
                            # 19.10.2026 ENDE SOFORT (Block hinter pause_hinweis; Ablage foxplugs_store.py _ENDESPALTEN_GERAET_1910):
                            # die sieben Laufspalten des Endzeichens - geleert an denselben Stellen wie die von Regel P
                            "zeichen_seit", "tief_seit", "tief_offen_s", "lauf_tief_s", "lauf_letzte_w", "zeichen_arbeit_at",
                            "luecke_zuletzt_at",
                            # 30.10.2026 KNITTERSCHUTZ-ZEICHEN (Ablage foxplugs_store.py _KNITTERSPALTEN_3010): der Stoss dieser Ruhe
                            "knitter_stoss_at",
                            # 06.11.2026 NULLWATT (Ablage foxplugs_store.py _NULLWATTSPALTEN_0611): Ruhe bei 0 W und die Arbeit davor
                            "nullwatt_seit", "nullwatt_arbeit_wh", "nullwatt_at")
HINWEIS_TEXTE["kaltstart_schlussphase"] = ("Das Ende dieses Programms endete zuletzt mit einer langen stillen Phase - FOXplugs"
                                           " erkennt es noch nicht früh und hält die Dose bis zur längsten Programmdauer"
                                           " (ein Gerät, das sich selbst abschaltet, meldet schon dann fertig).")


def spalte_unveraendert(alt: Any, neu: Any) -> bool:
    """Steht in der Spalte schon dieser Wert? Zahlen wie ueberall im Modul ueber _number, die JSON-Listen dieses Blocks als Text."""
    if isinstance(neu, str) or (isinstance(alt, str) and alt.lstrip().startswith("[")):
        return alt == neu
    return _number(alt) == neu


def _pausen_laden(roh: Any) -> list[list[float]]:
    """[[Ende ab Laufbeginn s, Laenge s], ...] aus JSON, fehlerfest - was nicht zwei Zahlen sind, faellt weg. Rein."""
    try:
        daten = json.loads(roh) if isinstance(roh, str) and roh else (roh or [])
    except (TypeError, ValueError):
        return []
    raus: list[list[float]] = []
    for p in daten if isinstance(daten, list) else []:
        if (isinstance(p, (list, tuple)) and len(p) == 2
                and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in p)):
            raus.append([float(p[0]), float(p[1])])
    return raus


def pausen_front(alt: Any, neu: Any) -> list[list[float]]:
    """Die Pausenliste einer Programmzeile nach einem gemessenen Lauf: alt und neu vereinigt, ohne ueberdeckte Eintraege. Rein.

    (e, l) ist ueberdeckt, wenn ein anderer Eintrag (e2, l2) mit e2 >= e und l2 >= l dasteht - fuer JEDEN Boden liefert der dann
    dieselbe oder eine laengere Pause. Aufsteigend nach dem Ende, die Laengen fallen. Ueber PAUSEN_LISTE_MAX Eintraege werden die
    beiden spaetesten zu (spaeteres Ende, groessere Laenge) zusammengelegt: das ueberdeckt beide, T kann also nur steigen.
    """
    alle = sorted(_pausen_laden(alt) + _pausen_laden(neu), key=lambda p: (-p[0], -p[1]))
    front: list[list[float]] = []
    for ende, laenge in alle:  # absteigend nach dem Ende: behalten, wer laenger ist als alles mit spaeterem Ende
        if not front or laenge > front[-1][1]:
            front.append([ende, laenge])
    front.reverse()
    while len(front) > PAUSEN_LISTE_MAX:
        (e1, l1), (e2, l2) = front[-2], front[-1]
        front[-2:] = [[max(e1, e2), max(l1, l2)]]
    return front


def ende_band_w(zeile: dict[str, Any] | None) -> float:
    """Die Bandkante der Ruheuhr: Grundlast + STANDBY_FLAT_BAND_W - dieselbe Zahl, die running und der Merker benutzen."""
    return (_number((zeile or {}).get("standby_baseline_w")) or 0.0) + STANDBY_FLAT_BAND_W


def _median(werte: list[float]) -> float | None:
    w = sorted(werte)
    if not w:
        return None
    mitte = len(w) // 2
    return w[mitte] if len(w) % 2 else (w[mitte - 1] + w[mitte]) / 2.0


def ende_regel(zeile: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None) -> dict[str, Any]:
    """Regel P: welche Endregel fuer diesen Lauf gilt - "gemessen" (1), "kaltstart" (2) oder "ohne_wahl" (3). Rein.

    boden_min: Minuten ab Laufbeginn, ab denen eine Ruhe zaehlt (gemessen F, Kaltstart die Mindestdauer, ohne Wahl None).
    haltezeit_min: T. grund: warum ein Kaltstart (ungemessen / bandkante / schlussphase_still), sonst None. Eine Programmzeile mit
    fremder programm_id zaehlt nicht (wie lauf_programmdauer_min).
    """
    z = zeile or {}
    band = ende_band_w(z)
    programm_id = gewaehltes_programm(z, now_ts)
    if programm_id is None:
        kurz, kante = _number(z.get("pause_kurz_s")), _number(z.get("pause_kurz_band_w"))
        gilt = kurz is not None and kante is not None and abs(kante - band) <= ENDE_KANTE_TOLERANZ_W
        halte = max(CYCLE_END_HOLD_MINUTES, ENDE_PAUSE_FAKTOR * kurz / 60.0) if gilt else CYCLE_END_HOLD_MINUTES
        return {"regel": "ohne_wahl", "boden_min": None, "haltezeit_min": halte, "grund": None}
    prog = programmzeile or {}
    if prog.get("programm_id") not in (None, programm_id):
        prog = {}
    zyklen = [d / 60.0 for d in _load_cycles(prog.get("cycles_logged_json")) if d > 0.0][-LEARNING_CYCLES_NEEDED:]
    gemessen = int(_number(prog.get("pausen_n")) or 0)
    kante = _number(prog.get("pause_band_w"))
    if gemessen >= 1 and zyklen and kante is not None and abs(kante - band) <= ENDE_KANTE_TOLERANZ_W:
        boden = ENDE_BODEN_ANTEIL * (_median(zyklen) or 0.0)
        laengste = max((l for e, l in _pausen_laden(prog.get("pausen_logged_json")) if e > boden * 60.0), default=0.0)
        halte = min(max(CYCLE_END_HOLD_MINUTES, ENDE_PAUSE_FAKTOR * laengste / 60.0),
                    PROGRAMM_NENNDAUER_MAX_MIN + CYCLE_END_HOLD_MINUTES - boden)
        return {"regel": "gemessen", "boden_min": boden, "haltezeit_min": max(CYCLE_END_HOLD_MINUTES, halte), "grund": None}
    grund = (prog.get("pause_grund") if prog.get("pause_grund") in PAUSE_GRUND_HINWEIS  # Urteil 27.09. nachts: auch "lauf_unbelegt" (Dateiende)
             else "bandkante" if gemessen >= 1 and zyklen else "ungemessen")
    return {"regel": "kaltstart", "boden_min": lauf_programmdauer_min(z, now_ts, programmzeile),
            "haltezeit_min": CYCLE_END_HOLD_MINUTES, "grund": grund}


def ende_zaehlboden_min(zeile: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None) -> float | None:
    """Minuten ab Laufbeginn, vor denen eine Ruhe nicht zaehlt: gemessen F, im Kaltstart die Mindestdauer, ohne Wahl None."""
    return ende_regel(zeile, now_ts, programmzeile)["boden_min"]


def ende_haltezeit_min(zeile: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None) -> float:
    """T - wie lange die Ruhe ab lauf_ruhe_ab dauern muss. Ohne Laufbeleg die alte Regel (Haltezeit), wie in lauf_ruhe_ab."""
    if not lauf_hat_beleg(zeile):
        return CYCLE_END_HOLD_MINUTES
    return ende_regel(zeile, now_ts, programmzeile)["haltezeit_min"]


def ende_riegel_ab(
    zeile: dict[str, Any] | None, ab_ts: Any, now_ts: float, programmzeile: dict[str, Any] | None = None, immer: bool = False,
) -> Any:
    """Der Beobachtungsriegel (4), nur fuer GEMESSENE Programme: eine Ruhe zaehlt fruehestens ab lauf_beobachtet_ab, und solange
    die letzte Lesung laenger als ENDE_BEOBACHTUNG_LUECKE_S zurueckliegt (die Luecke dauert an), zaehlt sie gar nicht. Rein.
    immer (24.10.2026): auch ausserhalb von "gemessen" - nur das Zeichen im Kaltstart (ende_zeichen) setzt es; T bleibt ohne."""
    z = zeile or {}
    ab = _number(ab_ts)
    if ab is None or (not immer and ende_regel(z, now_ts, programmzeile)["regel"] != "gemessen"):
        return ab_ts
    gesehen, seit = _number(z.get("lauf_gesehen_at")), _number(z.get("lauf_beobachtet_ab"))
    if gesehen is not None and now_ts - gesehen > ENDE_BEOBACHTUNG_LUECKE_S:
        return max(ab, now_ts)
    return max(ab, seit) if seit is not None else ab


def ende_ruhe_reicht(ab_ts: Any, now_ts: float, zeile: dict[str, Any] | None, programmzeile: dict[str, Any] | None = None) -> bool:
    """Ist die Ruhe ab ab_ts (lauf_ruhe_ab) schon T alt? Die Frage des Handlauf-Merkers - running fragt dieselbe Zahl im Zweig."""
    ab = _number(ab_ts)
    return ab is not None and (now_ts - ab) / 60.0 >= ende_haltezeit_min(zeile, now_ts, programmzeile)


def lauf_beobachtung(
    zeile: dict[str, Any] | None, beginn: Any, ruhe_vor: Any, ruhe_nach: Any, bis_vor: Any, bis_nach: Any, arbeit: Any,
    power_w: float | None, now_ts: float, programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> dict[str, Any]:
    """Die Beobachtung eines laufenden Laufs nach DIESEM Takt - Pausen, Selbstabschaltung, Riegel; nur geaenderte Felder. Rein.

    zeile ist die Zeile VOR dem Takt (daraus die gemerkten Pausen, der Stossbeginn des Trockners und die Grundlast); beginn der
    Laufbeginn, ruhe_vor/ruhe_nach der Ruhebeginn vor und nach dem Takt, bis_vor/bis_nach das Gutschriftende (im Handlauf None),
    arbeit lauf_arbeit_s nach dem Takt. Ohne Lesung aendert sich nichts - auch der Riegel nicht: der naechste Takt mit Lesung
    misst die Luecke. Ohne Lauf werden die Spalten geleert.
    19.10.2026 Ende sofort (Block hinter pause_hinweis): ein Takt ohne Leistung stempelt luecke_zuletzt_at, ebenso ein Takt mit
    Lesung mehr als ENDE_LUECKE_KURZ_S nach dem vorigen; jeder Takt mit Lesung zaehlt das Endzeichen mit (zeichen_beobachtung).
    """
    z = zeile or {}
    beginn_ts = _number(beginn)
    if beginn_ts is None:
        return {k: None for k in LAUF_BEOBACHTUNG_SPALTEN if z.get(k) is not None}
    if power_w is None:
        return {"luecke_zuletzt_at": now_ts}  # 19.10. Ende sofort: Dose an ohne Leistung ist eine Beobachtungsluecke (Dateiende)
    neu: dict[str, Any] = {"lauf_gesehen_at": now_ts}
    gesehen = _number(z.get("lauf_gesehen_at"))
    if gesehen is not None and now_ts - gesehen > ENDE_BEOBACHTUNG_LUECKE_S:  # ohne gesehenen Takt keine Luecke: Beginn, Zeile von davor
        neu["lauf_beobachtet_ab"] = now_ts
    if gesehen is not None and now_ts - gesehen > ENDE_LUECKE_KURZ_S:  # 19.10. Ende sofort: der feine Stempel - ein Takt fehlte (Dateiende)
        neu["luecke_zuletzt_at"] = now_ts
    r_vor, r_nach, b_vor, b_nach = _number(ruhe_vor), _number(ruhe_nach), _number(bis_vor), _number(bis_nach)
    pausen = _pausen_laden(z.get("lauf_pausen_json"))
    vorher = len(pausen)
    if r_vor is not None and r_nach != r_vor and b_vor is None:
        stoss = _number(z.get("ruhe_stoss_seit"))
        ende = stoss if stoss is not None and stoss > r_vor else now_ts
        laenge = ende - r_vor
        schwelle = _cycle_start_threshold_w(_number(z.get("standby_baseline_w")) or 0.0)
        if laenge >= ENDE_PAUSE_MERK_MIN * 60.0 and (laenge < CYCLE_END_HOLD_MINUTES * 60.0 or power_w >= schwelle):
            pausen.append([ende - beginn_ts, laenge])
    arbeit_s = _number(arbeit)
    if b_vor is not None and b_nach is None and arbeit_s is not None and now_ts - arbeit_s - b_vor >= ENDE_PAUSE_MERK_MIN * 60.0:
        pausen.append([now_ts - arbeit_s - beginn_ts, now_ts - arbeit_s - b_vor])
    if len(pausen) != vorher:
        neu["lauf_pausen_json"] = json.dumps([[round(e, 1), round(l, 1)] for e, l in pausen])
    aus = _number(z.get("ruhe_aus_seit")) if r_nach is not None and r_nach == r_vor else None
    neu["ruhe_aus_seit"] = now_ts if r_nach is not None and aus is None and power_w <= GERAET_AUS_W else aus
    neu.update(zeichen_beobachtung(z, ruhe_vor, ruhe_nach, power_w, now_ts, beginn_ts, programmzeile, profile))  # 19.10. Ende sofort: Zeichen, Tiefphase, Arbeit; Laufbeginn, Programmzeile und Rolle nur fuer die Ausnahme (Nacharbeit 20.10., Dateiende)
    neu.update(knitter_beobachtung(z, ruhe_vor, ruhe_nach, power_w, now_ts, profile))  # 30.10.2026: der geduldete Stoss ab der Laufschwelle (Block KNITTERSCHUTZ-ZEICHEN)
    neu.update(nullwatt_beobachtung(z, power_w, now_ts))  # 06.11.2026: Ruhe bei 0 W und die Arbeit davor (Block NULLWATT)
    return {k: v for k, v in neu.items() if not spalte_unveraendert(z.get(k), v)}


def lauf_beobachtung_nach_takt(
    stored: dict[str, Any] | None, result: dict[str, Any] | None, power_w: float | None, now_ts: float,
    programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> dict[str, Any]:
    """lauf_beobachtung fuer running und das Einlernen - der Zweig hat Ruhe, Arbeit und Gutschriftende schon fortgeschrieben.

    Im Takt einer Gutschrift nichts (lauf_spalten_nach_takt leert danach); ein Lauf, der erst in diesem Takt beginnt, hat keine
    Ruhe von vorher.
    """
    z, r = stored or {}, result or {}
    if "last_cycle_duration_s" in r:
        return {}
    nach = {**z, **{k: v for k, v in r.items() if not k.startswith("_")}}
    lief = _number(z.get("cycle_started_at")) is not None
    return lauf_beobachtung(z, nach.get("cycle_started_at"), z.get("below_baseline_since") if lief else None,
                            nach.get("below_baseline_since"), z.get("lauf_gutschrift_bis") if lief else None,
                            nach.get("lauf_gutschrift_bis"), nach.get("lauf_arbeit_s"), power_w, now_ts, programmzeile, profile)


def handlauf_beobachtung(
    zeile: dict[str, Any] | None, merker: dict[str, Any], switch_is_on: bool, power_w: float | None, now_ts: float,
    programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> dict[str, Any]:
    """lauf_beobachtung fuer den Handlauf-Merker: zeile vor dem Takt, merker das Ergebnis von handlauf_fortschreiben. Kein
    Gutschriftende in idle; endet oder fehlt der Merker, werden die Spalten geleert. handlauf_fortschreiben selbst gibt sie
    nicht zurueck (seine Rueckgabe ist die Merker-Frage aller Leser) - abgelegt werden sie in handlauf_nach_takt. Rein."""
    z = zeile or {}
    seit = _number(merker.get("handlauf_seit"))
    if seit is None:
        return {k: None for k in LAUF_BEOBACHTUNG_SPALTEN if z.get(k) is not None}
    if not switch_is_on:
        return {"luecke_zuletzt_at": now_ts}  # 19.10. Ende sofort: ein Takt ohne Lesung bei laufendem Merker (wie running :3038, Dateiende)
    vorher = _number(z.get("handlauf_ruhe_seit")) if _number(z.get("handlauf_seit")) is not None else None
    return lauf_beobachtung(z, seit, vorher, merker.get("handlauf_ruhe_seit"), None, None, merker.get("lauf_arbeit_s"), power_w, now_ts,
                            programmzeile, profile)


def _ruhe_aus(stored: dict[str, Any] | None, result: dict[str, Any] | None) -> float | None:
    """Die Selbstabschaltung der Schlussruhe - aus diesem Takt (running), sonst aus der Zeile davor (der Handlauf leert sie)."""
    return next((x for x in (_number((result or {}).get("ruhe_aus_seit")), _number((stored or {}).get("ruhe_aus_seit"))) if x is not None), None)


def schluss_still(zeile: dict[str, Any] | None, ende: Any, aus: Any, now_ts: float) -> bool:
    """Kritik 3: endete die Schlussruhe dieses Laufs NICHT wie bei den angenommenen Laeufen des Geraets? Rein.

    zeile ist die Geraetezeile (schluss_aus_json), ende der Ruhebeginn, aus die erste Lesung "Geraet aus" in dieser Ruhe. Ohne
    einen Wert des Geraets nicht pruefbar - False.
    """
    zeichen = [s for s in _load_cycles((zeile or {}).get("schluss_aus_json")) if s >= 0.0]
    ende_ts, aus_ts = _number(ende), _number(aus)
    if not zeichen or ende_ts is None:
        return False
    grenze = max(CYCLE_END_HOLD_MINUTES * 60.0, ENDE_PAUSE_FAKTOR * max(zeichen))
    if aus_ts is not None and aus_ts >= ende_ts:
        return aus_ts - ende_ts > grenze
    return now_ts - ende_ts >= grenze


def pause_credit_felder(
    stored: dict[str, Any] | None, result: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None,
    profile: str = "",
) -> dict[str, Any]:
    """Was ein gutgeschriebener Lauf MIT gueltiger Wahl der Programmzeile mitbringt (in _program_credit) - Rein.

    pausen (die inneren Pausen dieses Laufs, aus der Zeile vor dem Gutschrifttakt: der Gutschrifttakt misst keine), band_w, die
    Regel, unter der er lief, und ob seine Schlussphase still war (nur im Kaltstart gefragt). Geschrieben wird im Takt
    (_credit_program_pause) - _step_device fasst die Programmzeile nicht an.
    """
    z = stored or {}
    regel = ende_regel(z, now_ts, programmzeile)["regel"]
    still = regel == "kaltstart" and schluss_still(z, (result or {}).get("last_cycle_ended_at"), _ruhe_aus(z, result), now_ts)
    return {"pausen": _pausen_laden(z.get("lauf_pausen_json")), "band_w": ende_band_w(z), "regel": regel, "schluss_still": still, "unbelegt": regel == "kaltstart" and lauf_unbelegt(z, result, now_ts),  # Urteil 27.09. nachts, Gegenprobe 28.09. (Dateiende)
            "frueh": (regel == "kaltstart" and selbstaus_rolle(z, profile)  # 24.10.2026 Nacharbeit (Block 24.10. bei ende_zeichen_kaltstart_boden_min, Regel 4):
                      and lauf_frueh_beendet(z, result, now_ts, programmzeile))}  # nur an einer Rolle mit Selbstabschaltung - Waschmaschine und Trockner lernen wie bisher (Nachpruefung N1)


def pause_geraet_felder(
    stored: dict[str, Any] | None, result: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None,
    endtakt_w: float | None = None,
) -> dict[str, Any]:
    """Die Geraetewerte nach einer Gutschrift (mit oder ohne Wahl): die laengste kurze Pause (monoton, an ihrer Bandkante) und
    die Selbstabschaltung nach dem Ende (nicht aus einem Kaltstartlauf mit stiller Schlussphase). Nur geaenderte Felder. Rein.

    19.10.2026 Ende sofort (Block hinter pause_hinweis): dazu die zwei Zeichen-Eigenschaften des Geraets - die Bereitschaft
    bereit_json aus endtakt_w (die Lesung DIESES Gutschrifttakts; der Aufrufer gibt sie nur mit Dose AN, sonst None: das Hand-Aus
    lernt nichts, N1b) und die Tiefphase tief_s/tief_kante_w aus lauf_tief_s, wenn S vor dieser Gutschrift feststand."""
    z, r = stored or {}, result or {}
    dauer = _number(r.get("last_cycle_duration_s"))
    if dauer is None or zyklus_zu_kurz(dauer):
        return {}
    band = ende_band_w(z)
    kurz = max((l for _e, l in _pausen_laden(z.get("lauf_pausen_json")) if l < CYCLE_END_HOLD_MINUTES * 60.0), default=0.0)
    alt, kante = _number(z.get("pause_kurz_s")), _number(z.get("pause_kurz_band_w"))
    if kante is None or abs(kante - band) > ENDE_KANTE_TOLERANZ_W:
        alt, kante = 0.0, band
    raus: dict[str, Any] = {"pause_kurz_s": max(alt or 0.0, kurz), "pause_kurz_band_w": kante}
    ende, aus = _number(r.get("last_cycle_ended_at")), _ruhe_aus(z, r)
    if ende is not None and aus is not None and aus >= ende:
        still = ende_regel(z, now_ts, programmzeile)["regel"] == "kaltstart" and schluss_still(z, ende, aus, now_ts)
        if not still:
            raus["schluss_aus_json"] = json.dumps(
                [round(s, 1) for s in (_load_cycles(z.get("schluss_aus_json")) + [aus - ende])][-LEARNING_CYCLES_NEEDED:])
    raus.update(zeichen_geraet_felder(z, r, band, endtakt_w))  # 19.10. Ende sofort (Dateiende)
    return {k: v for k, v in raus.items() if not spalte_unveraendert(z.get(k), v)}


def _credit_program_pause(program_stored: dict[str, Any] | None, program_credit: dict[str, Any] | None) -> dict[str, Any]:
    """Die Pausenwerte eines fertigen Laufs in die Zeile SEINES Programms - der dritte Baustein neben _credit_program_cycle und
    _credit_program_energy, im Takt geschrieben. Gemessen: die Liste waechst ueberdeckungsfrei (pausen_front). Kaltstart: die
    Liste beginnt mit diesem Lauf an seiner Bandkante - ausser die Schlussphase war still (dann nur der Grund). Rein."""
    zeile, k = program_stored or {}, program_credit or {}
    regel, band, pausen = k.get("regel"), _number(k.get("band_w")), k.get("pausen") or []
    if regel == "gemessen":
        return {"pausen_logged_json": json.dumps(pausen_front(zeile.get("pausen_logged_json"), pausen)),
                "pausen_n": int(_number(zeile.get("pausen_n")) or 0) + 1, "pause_grund": None}
    if regel == "kaltstart" and band is not None:
        if k.get("schluss_still") or k.get("unbelegt"):  # Urteil 27.09. nachts: ein zu kurzer erster Messlauf belegt nichts (Dateiende)
            return {"pause_grund": "schlussphase_still" if k.get("schluss_still") else "lauf_unbelegt"}
        if k.get("frueh"):  # 24.10.2026 Nacharbeit: vor der Mindestdauer beendet (Zeichen, Hand-Aus) - belegt nichts, bleibt Kaltstart
            return {}
        return {"pausen_logged_json": json.dumps(pausen_front(None, pausen)), "pausen_n": 1, "pause_band_w": band, "pause_grund": None}
    return {}


def pause_hinweis(state: str, zeile: dict[str, Any] | None, programmzeile: dict[str, Any] | None, now_ts: float) -> dict[str, Any]:
    """Der Hinweis der Lage, wenn ein Programm wegen einer stillen Schlussphase im Kaltstart bleibt (Kritik 3), sonst keiner. Rein."""
    regel = ende_regel(zeile, now_ts, programmzeile)
    if regel["regel"] == "kaltstart" and regel["grund"] in PAUSE_GRUND_HINWEIS:  # Urteil 27.09. nachts: auch "lauf_unbelegt" (Dateiende)
        return {"hinweis": PAUSE_GRUND_HINWEIS[regel["grund"]], "text": HINWEIS_TEXTE[PAUSE_GRUND_HINWEIS[regel["grund"]]]}
    return {"hinweis": None, "text": None}


# ======================================================================
# 19.10.2026 ENDE SOFORT - DAS GERAET SAGT, DASS ES FERTIG IST (docs/ende_sofort_spezifikation_2026-10-19.md, verbindlich in
# der Fassung c16de40; Ueberblick docs/ende_sofort_2026-10-19.md; Ablage foxplugs_store.py _ENDESPALTEN_GERAET_1910; Nachtrag der
# Lernwerte docs/nachtrag_endezeichen_2026-10-19.py). Suchbegriff in der Suite "19.10. Ende sofort".
#
# STAND: NACHARBEIT 20.10.2026 nach Pruefung 1 und 2 (rueckweg/foxplugs_ende_sofort_2026-10-19/nacharbeit_1/, docs/ende_sofort_2026-
# 10-19.md Abschnitt Nacharbeit; Suite ES8a-k) - gebaut sind Beobachtung und Lernen (Schritte 1+2), das Ende ueber das Zeichen hinter
# F (3), die Zone F_A...F und die Ausnahme "das Zeichen bleibt nach H stehen" (4, mit der Nacharbeit nur noch am Knitterschutz und
# nur, wenn H schon im vorigen Takt stand) und das ODER am Handlauf-Merker (5); die Suite pinnt dazu die Waechter +50 %, den V2-Rand
# und die Preise hinter F (6); dieser Kopf, das Dokument und das Nachtragsskript sind Schritt 7; die Abnahme-Rueckrechnung am Bau ist
# Schritt 8 (c5e613f, mit der Nacharbeit neu gefahren). Offen: run_all --head auf der Anlage (Schritt 9). ende_zeichen haengt
# als ODER IN der Klammer von nachlauf_ende_erlaubt an der Endstelle von running (dieselbe Zeile wie T) und am Merker in
# handlauf_fortschreiben (neben ende_ruhe_reicht) und erbt damit Aus, Gutschrift, Meldung, Kette, Hauptschalter, Knitterschutz
# und A2 (Aus nach einem gewerteten Handlauf) - einen eigenen Schaltweg hat es nicht.
#
# AUFTRAG (Betreiber 19.10.2026 gegen 13:50): Meldung und Dose aus sofort nach dem Ende; manche Maschine war schon
#   ausgeraeumt, bevor die Meldung kam.
#   Abnahmezahl (gegen 17:15): 2 Minuten - Meldung und Dose aus hoechstens 2 min nach dem echten Ende (der letzten
#   Arbeitslesung A). Sofort im Wortsinn geht nicht: am Pegel ist eine Pause von einem Ende nicht zu unterscheiden, jedes Zeichen
#   braucht eine Haltezeit; die Spuelmaschine schaltet sich erst 15,5-170,8 s nach dem Ruhebeginn selbst ab.
# BETREIBERENTSCHEIDE 19.10.2026 abends (auf Rueckfrage mit Empfehlung; Wortlaut in rueckweg/foxplugs_ende_sofort_2026-10-19/
#   betreiberwort_2026-10-19.md):
#   1. Pause hinter F: "Vorsichtiger: 3 min" = V2. Fuer Geraete mit Bereitschaftszeichen (Fassung a; heute WM1, WM2, Trockner 2)
#      ist der H-Boden ENDE_ZEICHEN_HALTE_S = 180 s statt 100 s - Pausen bis 3 min hinter F bleiben heil (gemessen: 180 s haelt,
#      ab 185 s geschnitten). LESART fuer selbstabschaltende Geraete (Fassung b; heute die Spuelmaschine): der Boden bleibt
#      ENDE_ZEICHEN_HALTE_AUS_S = 60 s, weil Frage 3 fuer die Spuelmaschine mit 60 s gerechnet war. Der Preis: die Spuelmaschine,
#      mitten im Programm hinter F an der Taste aus, gilt nach etwa 1 min als fertig und die Dose geht aus (gemessen: 60 s haelt,
#      ab 65 s); sie setzt nach einer Stromunterbrechung fort (5x im Recorder), sobald jemand die Dose wieder einschaltet.
#   2. Nachtrag der Lernwerte aus dem Recorder: ja - docs/nachtrag_endezeichen_2026-10-19.py, Trockenlauf gegen eine
#      KOPIE der Ablage; auf die Anlage geschrieben wird erst bei der Auslieferung (Spezifikation 11 Schritt 5).
#   3. Spuelmaschine etwa 3 statt 2 min: angenommen.
#   Ohne Programmwahl (ohne Wahl, Kaltstart) bleibt wie heute - eine benannte Grenze (unten 7), keine weitere Frage.
# BETREIBERREGELN, die hier gelten: nie ein laufendes Programm abschneiden (R-VORRANG); Fertig = Dose aus GLEICH mit der Meldung;
#   der Knitterschutz ist kein Lauf; Regeln an Eigenschaften (hier S, H und die Rolle), nie an ein Geraet; ein Handbefehl steht ueber
#   allem; wartet eine Ladung, gibt es am Ende kein Aus. Das Zeichen erbt all das von der Endstelle.
#
# S (zeichen_schwelle_w, Spezifikation 1.1) ist eine Eigenschaft des GERAETS, nie eines einzelnen Geraets:
#   (a) Bereitschaft: traegt bereit_json mindestens ENDE_ZEICHEN_N Werte in (GERAET_AUS_W, Bandkante], ist S = Median +
#       ENDE_ZEICHEN_MARGE_W;
#   (b) Selbstabschaltung: sonst S = GERAET_AUS_W, wenn bereit_json KEINEN Wert traegt (N1; die gespeicherte Liste, ungefiltert)
#       und schluss_aus_json mindestens ENDE_ZEICHEN_N Werte <= ENDE_ZEICHEN_SELBSTAUS_MAX_S (bis 24.10.2026: JEDER - Block 24.10.
#       bei ende_zeichen_kaltstart_boden_min, Regel 1);
#   sonst kein Zeichen - ebenso, wenn S + ENDE_ZEICHEN_ABSTAND_W ueber der Bandkante laege. (a) braucht drei Werte, (b) keinen:
#   die beiden schliessen sich aus.
# H (zeichen_haltezeit_s, 1.2): max(Boden, ENDE_PAUSE_FAKTOR x tief_s); der Boden ist ENDE_ZEICHEN_HALTE_AUS_S bei (b) und
#   ENDE_ZEICHEN_HALTE_S bei (a) (Betreiberentscheid 19.10.2026: V2 "Vorsichtiger: 3 min" fuer Bereitschaftsgeraete, die
#   Selbstabschaltung bleibt bei 60 s). Ohne tief_kante_w an der Kante S + 1 W (+- ENDE_KANTE_TOLERANZ_W) gibt es keinen Wert:
#   der Lauf ist ein Lernlauf.
# F_A (ende_zeichen_boden_min): ENDE_BODEN_ANTEIL x der KUERZESTE der Laeufe, aus denen ende_regel F bildet - nur "gemessen".
# Zaehlung (zeichen_beobachtung, aus lauf_beobachtung, 1.3): Zeichen ist eine Lesung <= S, bei (a) zusaetzlich > GERAET_AUS_W
#   (fuer ein Bereitschaftsgeraet ist 0 W der Drehschalter oder die Tuer, kein Endzeichen). zeichen_seit ist der erste Takt einer
#   ununterbrochenen Folge solcher Lesungen; jede andere Lesung setzt ihn zurueck, Takte ohne Lesung aendern nichts. AUSNAHME
#   (Bauschritt 4, eingegrenzt in der Nacharbeit 20.10.): an einer Rolle in PROFILE_NACHLAUF_STOESSE (heute dryer) bleibt das Zeichen
#   ueber eine andere Lesung stehen, wenn die Ruhe weiterlaeuft (below_baseline_since bzw. handlauf_ruhe_seit unveraendert - ein
#   geduldeter Knitterschutz-Stoss, eine Lesung im Band) UND es schon im vorigen Takt mit Lesung H gestanden hatte, gezaehlt wie die
#   Endbedingung (zeichen_zaehlt_ab: in der Zone ab Laufbeginn + F_A, hinter F ab Laufbeginn + F, vor F_A nie). Spuerbar ist sie
#   damit nur in der Zone (ES4a); hinter F haelt sie das Zeichen nur, wenn das Ende schon faellig war und ein Stoss es aufhielt
#   (ES3h). An 2394be8 galt sie an jeder Rolle und ab zeichen_seit bis jetzt - das schnitt Pausen, die vor F begannen, an der
#   Taste vor F_A und im Takt des Wiedereinschaltens (Pruefung 1 B1/B3, ES8a-f, ES8i, ES8j).
#   zeichen_arbeit_at ist der letzte Takt mit einer Lesung ab der Laufschwelle AUSSERHALB einer Ruhe - ein geduldeter
#   Knitterschutz-Stoss ist keine Programmarbeit. Die Tiefphase (Lesungen <= S + ENDE_ZEICHEN_ABSTAND_W) wird nur gemerkt
#   (lauf_tief_s), wenn danach eine Lesung ab der Laufschwelle die Ruhe brach; was bis zur Gutschrift offen bleibt, lag in der
#   Schlussruhe und zaehlt nie.
# Luecken (luecke_zuletzt_at): ein running-Takt mit Laufbeginn ohne Lesung (Dose weder an noch bestaetigt aus,
#   ruhe_luecke_im_lauf), ein Takt mit Dose an ohne Leistung, ein Takt mit Lesung mehr als ENDE_LUECKE_KURZ_S nach dem vorigen,
#   im Handlauf ein Takt ohne Lesung bei laufendem Merker.
# Lernen (zeichen_geraet_felder aus pause_geraet_felder, je Gutschrift, mit oder ohne Wahl): bereit_json += die Lesung DIESES
#   Gutschrifttakts, nur mit Dose AN und nur in (GERAET_AUS_W, Bandkante], die letzten LEARNING_CYCLES_NEEDED; tief_s (monoton) und
#   tief_kante_w aus lauf_tief_s, wenn S schon VOR dieser Gutschrift feststand - aus dem Ergebnis, und wo der Handlauf die Spalte dort
#   schon geleert hat, aus der Zeile davor (Nacharbeit 20.10., Pruefung 1 B2, ES8g).
# Ende (ende_zeichen, 1.4): wahr nur, wenn ALLES gilt - Regel (1) "gemessen" und Laufbeleg; S, H und F_A bestimmt; Rollenriegel:
#   Fassung (b) nur an einer Rolle in ENDE_ZEICHEN_SELBSTAUS_PROFILE (der Aufrufer reicht profile durch; die Vorgabe "" schliesst
#   den Riegel - ein Aufrufer ohne Rolle faellt an der Spuelmaschine still auf T zurueck, nie in einen Schnitt); nach der letzten
#   Luecke L = max(lauf_beobachtet_ab, luecke_zuletzt_at) begann die Ruhe NACH L und das Geraet ARBEITETE nach L; und HINTER F
#   jetzt - ende_riegel_ab(max(zeichen_seit, Laufbeginn + F)) >= H, ODER in der ZONE (Bauschritt 4) jetzt -
#   ende_riegel_ab(max(zeichen_seit, Laufbeginn + F_A)) >= max(H, T des Programms aus ende_haltezeit_min). Laufbeginn ist am Merker
#   der Merkerbeginn (handlauf_seit). Ohne Wahl, im Kaltstart, im Lernlauf und vor F_A gibt es kein Zeichen - dort gilt T wie heute.
#   (24.10.2026: im Kaltstart gilt an einer Rolle mit Selbstabschaltung (b) das Zeichen ab F_K - Block 24.10., Regel 2.)
#
# ZAHLEN (gerechnet am echten _bedienschritt, Rechenstand V2/V3 der Spezifikation - V3 ist V2 mit dem Rollenriegel, Laeufe und Lagen
#   byte-gleich; Recorder Oktober + September, Regel "gemessen"; Spezifikation 5 und 6, Werkzeuge rueckweg/.../spez/; die Abnahme
#   rechnet sie am Bau nach, Schritt 8): fertig im Median ab A heute -> neu Spuelmaschine 7,14 -> 3,13 min (ab der Selbstabschaltung
#   1,03, 24 von 24 binnen 1,3 min), WM1 5,37 -> 3,37, WM2 5,43 -> 3,46, Trockner 2 5,35 -> 3,46; Trockner 15.10. mit wartender
#   Ladung 30,00 -> 5,48 min (die Zone; die Umladefrist beginnt 24,5 min frueher). NACHARBEIT 20.10. (am Bau nachgerechnet,
#   nacharbeit_1/rueck/): zwei der 111 Laeufe enden jetzt wie heute statt frueher - Trockner 13.09. 14:57 (tr2-03) 58,59 -> 97,39 min
#   ab A, WM1 washdata 25.05. 11:18 4,55 -> 6,03 min; beide hatte nur die alte Ausnahme frueh beendet (Zeichen vor F_A bzw. das Ende
#   auf einer 0,0/0,5-W-Lesung im Takt, in dem H erreicht war); die Mediane bleiben. 0 Schnitte an 111 Laeufen, 0 in 220 Fahrten der
#   +50-%-Probe; knappster Abstand fertig - A 1,39 min (Spuelmaschine 14.09.). Mit V2 liegt keine Maschine im Median unter den 2 min
#   der Abnahmezahl - der gewaehlte Preis (Frage 1 und 3), die Abnahme legt die Zahl trotzdem vor.
#   Preis (Spezifikation 6): in 228 gebauten Lagen 13 neue Schnitte - Spuelmaschine an der Taste aus hinter F 90-420 s (5), eine
#   Bereitschaftspause von 300 s hinter F an WM1, WM2 und zwei Trocknerlaeufen (4), eine Bereitschaftspause in der Zone 420/600 s am
#   Trockner (2) und an der WM2 mit Fehlwahl (2). Schwellen hinter F: Bereitschaft haelt bis 180 s (heute 300 s), Trockner mit Tuer
#   bis 200 s (heute 320 s), Spuelmaschine an der Taste bis 60 s (heute 420 s); in der Zone eines streuenden Programms ab etwa 303 s.
#   Stromlagen (Ausfall, dann 0 W): 0 neue Schnitte in 260 + 130 Faellen, im Handlauf 0 von 48. Gepinnt in der Suite: ES4c und ES6d
#   (der Preis), ES6f (der V2-Rand), ES6a/b/c (+50 %, F_A).
# GRENZEN (Spezifikation 13; Wortlaut und Belege dort):
#   1. Pause hinter F (V2): Pausetaste, Tuer oder Nachlegen auf Bereitschaftspegel wird ab etwa 185 s geschnitten (Trockner mit Tuer
#      205 s), in der Zone ab etwa 303 s; an der Spuelmaschine reicht 0 W an der Taste ab etwa 65 s. Keine Maschine hat eine solche
#      Pause in den Daten - ob sie vorkommt, ist weder belegt noch ausgeschlossen.
#   2. Ungemessene Programme (sp-01 bis sp-04, wm2-02, wm1-01/-04/-06/-07, tr2-01/-05/-08 ohne Lauf in den Daten): das Zeichen gilt
#      erst nach dem Kaltstartlauf (24.10.2026: an einer Rolle mit Selbstabschaltung (b) schon im Kaltstart, ab F_K = 0,9 x
#      Nenndauer-Unterkante - Block 24.10., Regel 2). Eine stromlose Phase, die mit einem Ausschlag UNTER der Laufschwelle endet, lernt tief_s nicht -
#      liegt sie hinter F, schneidet das Zeichen sie ab dem zweiten Lauf (gerechnet, nicht gemessen). Am Trockner (Profil dryer)
#      bricht ein geduldeter Stoss die Ruhe nicht: eine Tiefphase, die er beendet, wird nie gelernt.
#   3. Trocknerschwanz: H 180 s gegen hoechstens 66 s Phase <= S in washdata (Probenabstand); im Recorder hoechstens 6 s <= 2 W. Die
#      wahre Dauer in washdata ist unbekannt.
#   4. Pegelabstand: die WM2 hat einen Einzelwert 3,9 W im Programm gegen S 3,5 W (0,4 W, eine Probe von 33 s). H haelt Einzelwerte,
#      nicht eine abgesunkene gehaltene Phase; die Grundlast im Zeitverlauf ist nicht gemessen.
#   5. 0 W ohne sichtbare Luecke an der Spuelmaschine (Fassung b): ein unsichtbarer Kurzausfall (kuerzer als die Entprellung,
#      zwischen zwei Takten) mit Warten bei 0 W oder eine 0-W-Fehllesung bei Dose an endet nach 60 s (Gegenprobe: 0 W ueber die ganze
#      Schwanzruhe 19.10. -> 144 s vor dem echten Ende). Im Programm kam an der Spuelmaschine keine Lesung <= 0,5 W vor (24 von 24
#      Laeufen); ob sie nach einem kurzen Ausfall bei 0 W wartet, ist nicht gemessen. An WM und Trockner ist 0 W kein Zeichen.
#      (24.10.2026: nach dem Anlaufzug wartet sie belegt bei 0 W, 13.09. 18 min - seitdem zaehlt das Zeichen der Fassung (b) nur, wenn
#      das Aus hinter dem Boden begann; Block 24.10., Regel 5.)
#   6. Shelly-Blips: ein Takt in einem unavailable-Blip stempelt eine Luecke, der Lauf endet dann ueber T wie heute (Oktober:
#      Spuelmaschine 224 Blips in 10 Tagen; in 24 Laeufen hat keiner dadurch den Gewinn verloren).
#   7. Ohne Wahl und Kaltstart (Betreiberentscheid): unveraendert T (WM 5 min, Trockner 8 min) - 7 der 111 Laeufe, im Oktober 1 von
#      25; das fruehe Signal 1a im Kaltstart meldet weiter ohne Aus. (24.10.2026: im Kaltstart endet eine Rolle mit Selbstabschaltung
#      an ihr, ab F_K - Block 24.10., Regel 2.)
#   8. Anlauf: mit Nachtrag ab dem ersten Lauf; ohne Nachtrag die Spuelmaschine ab dem zweiten, WM und Trockner ab dem fuenften. Der
#      Recorder haelt nur etwa zehn Tage: ein Geraet mit weniger als drei Laeufen mit Bereitschaft im Endtakt in diesem Fenster
#      bekommt durch den Nachtrag kein S (das Skript nimmt dafuer mehrere Recorderdateien). Nach jedem reset_device_learning den
#      Nachtrag erneut fahren, sonst beginnt das Lernen von vorn.
#   9. Die Meldung haengt am Schalten: wirft der Schaltaufruf, kommt sie erst mit dem naechsten Takt (unveraendert, nicht gemessen).
#   10. Die Tuer an Spuelmaschine und Waschmaschinen ist an der Leistung nicht zu sehen: ein Leeren vor fertig erkennt die Regel
#       nicht, sie kommt nur frueher.
#   11. Ein Lauf kuerzer als jeder gelernte desselben Programms bekommt kein frueheres Ende: vor F_A gibt es kein Zeichen, und ein
#       Trockner, der nach dem Knitterschutz auf 0,5 W faellt, zeigt danach keins mehr (13.09. tr2-03: 97,4 min wie heute; bis zur
#       Nacharbeit 20.10. 58,6 min, weil die alte Ausnahme das Zeichen von vor F_A ueber die Stoesse und die 0,5-W-Phase hielt) - am
#       Trockner ist "sofort" fuer kurze Sensorlaeufe nicht erreicht; das Knitterschutz-Muster als Zeichen vor F_A ist eine spaetere
#       Runde.
#   12. Kein Melder im Code: einen Schnitt durch das Zeichen sieht man nur im Recorder (Wirkungsnachweis nach 7 Tagen: jedes
#       Wieder-Einschalten binnen 15 min nach fertig mit einer Lesung ab 40 W ist ein Schnittverdacht).
#   13. Die Rechnung: Takt und Treppen nachgebildet (die Phase der HA-Sekunde nicht, <= 1 s), Programmzeilen rekonstruiert, washdata
#       ohne Schalter (Programmklassen nach Dauer +- 20 %); _tick_locked, die Kette vor der Schleife und die Blueprint sind nicht
#       nachgebaut.
#   14. Restweg in die Fassung (b): drei "Knopf aus vor fertig" in Folge und ein vierter Lauf ohne Bereitschaftswert gaeben einer
#       Waschmaschine S 0,5 / H 60 (ohne Riegel gemessen: WM2 05.08. 42,0 min vor dem Ende geschnitten); der Rollenriegel schliesst
#       das an washer und dryer. Offen bleiben ein falsch eingetragenes Profil (eine Waschmaschine als dishwasher) und ein Geraet der
#       Rolle dishwasher ohne Selbstabschaltung, das ein Mensch viermal in Folge vor fertig ausschaltet. Eine Waschmaschine oder ein
#       Trockner, die sich wirklich selbst abschalten, bekommen kein 0-W-Zeichen; sie enden ueber die Bereitschaft oder wie heute.
#   15. Ein kurzer Lauf (ein Schnitt dieser Regel oder jeder andere) geht in die letzten fuenf ein und senkt F_A fuer die naechsten
#       fuenf Laeufe desselben Programms - die Zone beginnt dann frueher (gerechnet, nicht gemessen).
#   16. Abnahmezahl: mit V2 liegt keine Maschine im Median unter 2 min ab A - der gewaehlte Preis, keine Abweichung.
#   17. (Nacharbeit 20.10., Betreiberfrage offen) In der Zone eines streuenden Trocknerprogramms haelt die Ausnahme das Zeichen
#       weiter ueber Lesungen im Band (dafuer ist sie da, ES4a): eine Bereitschaftspause von gut H, auf die Lesungen im Band bis T
#       folgen, endet in der Zone vor dem Ende (ES8k: 240 s 1,1 W + 100 s 3,0 W ab 15:40 -> fertig 15:45:17 mit Aus, 50 min vor dem
#       Ende). Nicht in der Preistabelle der Spezifikation; in 111 Laeufen kein Fall. Waschmaschine und Spuelmaschine haben die
#       Ausnahme nicht mehr (ES8i).
# ======================================================================
ENDE_ZEICHEN_N = 3                     # so viele Werte braucht eine Geraeteeigenschaft (bereit_json bzw. schluss_aus_json)
ENDE_ZEICHEN_MARGE_W = 0.5             # S = Bereitschaft + 0,5 W
ENDE_ZEICHEN_ABSTAND_W = 1.0           # Kante der Tiefphase S + 1,0 W: kommt ein Programm in die Naehe von S, waechst H
ENDE_ZEICHEN_SELBSTAUS_MAX_S = 300.0   # "schaltet sich selbst ab": mindestens ENDE_ZEICHEN_N gelernte Abschaltungen hoechstens 5 min nach dem Ende (bis 24.10.: jede) - die
#                                        zweite Sicherung neben N1; eigene Zahl, nicht CYCLE_END_HOLD_MINUTES x 60 (Riegel R3)
ENDE_ZEICHEN_HALTE_AUS_S = 60.0        # H-Boden bei (b): die Spuelmaschine liest im Programm nie <= 0,5 W (24 von 24 Laeufen)
ENDE_ZEICHEN_HALTE_S = 180.0           # H-Boden bei (a): Betreiberentscheid 19.10. V2 (untere Schranke 1,5 x 66 s = 99 s)
ENDE_LUECKE_KURZ_S = 30.0              # der Takt kommt sonst alle <= 22 s (20-s-Intervall + 2 s Entprellung)
ENDE_ZEICHEN_SELBSTAUS_PROFILE: frozenset[str] = frozenset(k for k, v in KLASSEN.items() if v["selbstaus_ende"])  # seit 3e aus KLASSEN. Rollenriegel (Spezifikation Z 12): Rollen, an denen
#                                        0 W ein Endzeichen sein darf - eine Menge wie PROFILE_NACHLAUF_STOESSE. An washer und dryer
#                                        ist 0 W der Drehschalter oder die Hand an der Dose; eine neue Rolle erst nach eigener Messung


def zeichen_schwelle_w(zeile: dict[str, Any] | None) -> float | None:
    """S: die Lesung, bis zu der das GERAET sein Ende zeigt - Bereitschaft + Marge (a), sonst die Selbstabschaltung (b), sonst
    None. Rein."""
    z = zeile or {}
    band = ende_band_w(z)
    roh = _load_cycles(z.get("bereit_json"))
    bereit = [w for w in roh if GERAET_AUS_W < w <= band]
    if len(bereit) >= ENDE_ZEICHEN_N:
        s = (_median(bereit) or 0.0) + ENDE_ZEICHEN_MARGE_W
        return s if s + ENDE_ZEICHEN_ABSTAND_W <= band else None
    aus = [x for x in _load_cycles(z.get("schluss_aus_json")) if x >= 0.0]
    if (not roh and sum(1 for x in aus if x <= ENDE_ZEICHEN_SELBSTAUS_MAX_S) >= ENDE_ZEICHEN_N
            and GERAET_AUS_W + ENDE_ZEICHEN_ABSTAND_W <= band):  # N1: (b) nur ohne jeden Bereitschaftswert; 24.10.2026: mindestens
        return GERAET_AUS_W                                      # N Abschaltungen <= MAX, nicht mehr JEDE (Block 24.10., Regel 1)
    return None


def zeichen_haltezeit_s(zeile: dict[str, Any] | None) -> float | None:
    """H: wie lange das Zeichen ununterbrochen stehen muss - nur mit gelernter Tiefphase an der Kante S + Abstand. Rein."""
    z = zeile or {}
    s = zeichen_schwelle_w(z)
    kante = _number(z.get("tief_kante_w"))
    if s is None or kante is None or abs(kante - (s + ENDE_ZEICHEN_ABSTAND_W)) > ENDE_KANTE_TOLERANZ_W:
        return None
    boden = ENDE_ZEICHEN_HALTE_AUS_S if s <= GERAET_AUS_W else ENDE_ZEICHEN_HALTE_S
    return max(boden, ENDE_PAUSE_FAKTOR * (_number(z.get("tief_s")) or 0.0))


def ende_zeichen_boden_min(zeile: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None) -> float | None:
    """F_A: ENDE_BODEN_ANTEIL x der KUERZESTE der Laeufe, aus denen ende_regel F bildet (dieselben letzten fuenf) - nur fuer ein
    gemessenes Programm; ohne Wahl, im Kaltstart und mit der Zeile eines anderen Programms None. Rein."""
    if ende_regel(zeile, now_ts, programmzeile)["regel"] != "gemessen":
        return None
    programm_id = gewaehltes_programm(zeile or {}, now_ts)
    prog = programmzeile or {}
    if prog.get("programm_id") not in (None, programm_id):
        return None
    zyklen = [d / 60.0 for d in _load_cycles(prog.get("cycles_logged_json")) if d > 0.0][-LEARNING_CYCLES_NEEDED:]
    return ENDE_BODEN_ANTEIL * min(zyklen) if zyklen else None


# ======================================================================
# 24.10.2026 - KALTSTART: AN EINER ROLLE MIT SELBSTABSCHALTUNG IST DAS AUS DAS ENDE (Suchbegriff in der Suite "24.10. Kaltstart")
#
# AUFTRAG (Betreiber 24.10.2026): umbauen, auf den Befund, dass die Spuelmaschine mit
#   "Chef 70" (sp-01) am 22.10. erst 16,9 min nach ihrer Selbstabschaltung fertig meldete (Zwischenmessung 24.10. mit
#   docs/ende_sofort_auswertung_2026-10-22.py), und den Vorschlag, bei der Spuelmaschine die Selbstabschaltung auch dort als Ende
#   zu nehmen. Der Wunsch dahinter ist der vom 19.10.: Meldung und Dose aus, sobald die Maschine fertig ist.
# BEFUND 1 (Recorder 22.10., Dose der Spuelmaschine, 371 Lesungen 20:43-23:37): Chef 70 heizte bis 22:41:48, trocknete
#   dann 31 min bei 2,8-3,0 W mit Pumpstoessen bis 27 W (der letzte 23:17:54-23:18:05) und schaltete sich um 23:20:04 selbst ab
#   (0,0 W). Vor der Selbstabschaltung lag im ganzen Lauf keine Lesung <= 0,5 W (nur 20:43:06, beim Einschalten der Dose). Es war
#   der erste Lauf des Programms - Regel P: Kaltstart, Grenze 2 des Blocks 19.10., also kein Zeichen: fertig 23:36:59 = Laufbeginn
#   20:46:38 + Oberkante 165 min + T 5 min. Die Gutschrift setzte pause_grund "schlussphase_still" (Selbstabschaltung 31,5 min nach
#   dem Arbeitsende): das Programm bleibt damit im Kaltstart, und jeder weitere Chef-70-Lauf endete ebenso spaet.
# BEFUND 2 (Ablage 24.10.): schluss_aus_json der Spuelmaschine [121.3, 30.6, 119.2, 116.3, 331.2]. Die Selbstabschaltung am 23.10.
#   (1h 65) kam 331,2 s nach dem Ende; (b) verlangte, dass JEDE gelernte Abschaltung <= ENDE_ZEICHEN_SELBSTAUS_MAX_S liegt. Seit
#   diesem einen Wert hatte die Spuelmaschine gar kein Zeichen mehr - jeder Lauf haette wieder ueber T geendet wie vor dem 21.10.,
#   bis der Wert aus den letzten fuenf faellt. Beobachtbar ist so ein Wert seit Regel P (T = 2 x spaete Pause, an sp-05 6,8 min);
#   die Gegenprobe vom 19.10. (rueckweg/foxplugs_ende_sofort_2026-10-19/gegenprobe_spez.md Abschnitt 3: "die Grenze trennt nichts,
#   was T nicht ohnehin abschneidet") rechnete mit T = 5 min.
# REGEL (an Eigenschaften - S, die Rolle, die Nenndauer -, nie an einem Geraet):
#   1. S Fassung (b) braucht mindestens ENDE_ZEICHEN_N der gelernten Abschaltungen <= ENDE_ZEICHEN_SELBSTAUS_MAX_S, nicht mehr JEDE.
#      Die Eigenschaft "schaltet sich selbst ab" tragen N1 und der Rollenriegel; ein langsamer Schluss (eine laengere Trockenphase)
#      nimmt sie nicht mehr weg. Dieselbe Rechnung im Nachtragsskript (docs/nachtrag_endezeichen_2026-10-19.py, schwelle).
#   2. Im KALTSTART (ende_regel "kaltstart": eine Wahl, aber kein gemessenes Programm - ungemessen, schlussphase_still,
#      lauf_unbelegt, bandkante) zaehlt das Zeichen, wenn S die Selbstabschaltung ist (b) und die Rolle in
#      ENDE_ZEICHEN_SELBSTAUS_PROFILE steht - und nur, wenn das Aus HINTER F_K = ENDE_BODEN_ANTEIL x Nenndauer-OBERKANTE (fuer den
#      laufenden Lauf eingefroren, nenndauer_oberkante_min) BEGANN; dann reicht H, mit dem Beobachtungsriegel (ende_riegel_ab,
#      immer=True) und der Lueckenregel wie hinter F. Ohne Nenndauer kein F_K, kein Zeichen. Ohne Wahl bleibt T (Betreiberentscheid
#      19.10.); Bereitschaftsgeraete (a) bekommen im Kaltstart kein Zeichen.
#   3. A2 (Aus nach einem gewerteten Handlauf) braucht die Marge HANDLAUF_AUS_RUHE_MINUTEN nicht, wenn ein Geraet mit S (b) an einer
#      solchen Rolle in diesem Takt AUS liest und keine Luecke nach der letzten Arbeit das Zeichen sperrt (zeichen_luecke_sperrt,
#      dieselbe Regel wie in ende_zeichen) - sonst meldete der Handlauf fertig und die Dose bliebe an (fertig = Dose aus GLEICH mit
#      der Meldung). Nachpruefung N2: an "vor der Mindestdauer" gebunden fehlte das Aus, wenn das Zeichen erst danach endete.
#   4. (Nacharbeit) Ein Kaltstartlauf an einer Rolle mit Selbstabschaltung (selbstaus_rolle), der vor seiner Mindestdauer endete
#      (lauf_frueh_beendet: das Zeichen oder ein Hand-Aus), macht sein Programm NICHT gemessen (pause_credit_felder "frueh",
#      _credit_program_pause) - er bleibt im Kaltstart. Waschmaschine und Trockner lernen wie bisher (Nachpruefung N1). Sonst lernte ein
#      einziger Preisfall (Taste aus hinter F_K, eine 0-W-Fehllesung) F aus dem verkuerzten Lauf und T aus keiner Pause, und T schnitte
#      danach jede Trockenphase (Gegenpruefung B1, derselbe Weg wie das Urteil zu Regel P vom 27.09.).
#   5. (Nacharbeit) Auch am GEMESSENEN Programm zaehlt das Zeichen der Fassung (b) nur, wenn das Aus hinter dem Boden begann - hinter
#      F hinter F, in der Zone hinter F_A. Ein Warten bei 0 W nach dem Anlaufzug (Spuelmaschine 13.09.: 44,7 W fuer 16,5 s, dann
#      18 min 0 W, siehe DIE ZAHLEN beim Laufbeleg) schaltete sonst ein kurzes Programm (sp-06, F rund 14 min) ab, bevor es anlief -
#      ohne Meldung (Gegenpruefung B2; am gemessenen Programm vorbestehend seit 21.10., durch Regel 1 wieder scharf).
# NACHARBEIT 24.10.2026 (Gegenpruefung an 76fb6bd, nachgerechnet am echten _bedienschritt; Befunde B1-B9 in
#   docs/auslieferung_kaltstart_2026-10-25.md): F_K von der Unter- auf die Oberkante (B3a: bei "auto 45-65", 90-160 min, lag F_K
#   bei 51 % der Oberkante; B9: die Unterkante folgte einer Aenderung mitten im Lauf), das Aus muss hinter dem Boden beginnen (B2, B3b),
#   Regel 4 (B1, B4 im neuen Weg), Regel 3 nur nach einem fruehen Ende (B5), Hinweistexte (B7).
# WARUM 0,9 x OBERKANTE: dieselbe Zahl wie F = 0,9 x Median am gemessenen Programm, hier an der laengsten Dauer, die der Katalog
#   nennt - der Preis bleibt damit wirklich im letzten Zehntel. Chef 70: F_K = 148,5 min = 23:15:08, die Selbstabschaltung kam
#   23:20:04 (153,4 min) - fertig 23:21:06 statt 23:36:46. Laeuft ein Programm deutlich kuerzer als 0,9 x seine Oberkante, gibt es
#   im Kaltstart kein Zeichen: es endet wie bisher ueber T.
# DER PREIS (derselbe wie hinter F, Betreiberentscheid 19.10. Frage 1 und 3): wer die Spuelmaschine im letzten Zehntel ihrer
#   Nenndauer-Oberkante an der Taste ausschaltet, bekommt nach etwa 1 min fertig, und die Dose geht aus; sie setzt fort, sobald
#   jemand die Dose wieder einschaltet - dann als Handlauf ohne Wahl, mit eigener Fertigmeldung (vorbestehend, wie hinter F).
#   Eine Pause oder ein Warten bei 0 W, das VOR F_K begann, endet nichts.
# GRENZEN:
#   1. Ist die Nenndauer zu kurz eingetragen (Oberkante unter 1,1 x der echten Dauer), liegt F_K vor der Selbstabschaltung - das
#      ist gewollt; ist sie zu lang (Oberkante ueber 1,1 x der echten Dauer), endet der Lauf wie bisher ueber T.
#   2. Eine Luecke nach der letzten Arbeit (>= 40 W) - ein Takt in einem Shelly-Blip, ein fehlender Takt - laesst den Lauf wie
#      bisher ueber T enden (Grenze 6 des Blocks 19.10.). Chef 70 trocknet 31 min nach der letzten Arbeit; an der Spuelmaschine
#      sind Blips haeufig (24.10.: ~20 am Tag, Median 0,4 s), ein Takt trifft selten einen.
#   3. VORBESTEHEND, nicht durch diese Runde: Endet ein Handlauf mit Wahl eines Programms mit langer stiller Trockenphase ueber T
#      (Merker + Mindestdauer + T, also nicht frueh), wird das Programm gemessen (im Handlauf ist das Ende die letzte Lesung ueber
#      dem Band, die Selbstabschaltung liegt dann nah dahinter) - und T schneidet danach die Trockenphase (Gegenpruefung B4: Chef 70
#      als Handlauf, danach Ende 23,6 min vor der Selbstabschaltung). Endet derselbe Handlauf ueber das Zeichen, verhindert Regel 4
#      das. Eigene Runde.
#   4. Waschmaschine und Trockner: unveraendert (Rollenriegel; (a) im Kaltstart ohne Zeichen).
#   5. Die Hinweise des fruehen Signals 1a nennen weiter die Mindestdauer ("die Dose bleibt bis ..."), auch wenn das Zeichen frueher
#      endet (Gegenpruefung B7, GERING).
#   6. VORBESTEHEND, nicht durch diese Runde: Laufbeginn ist der Anlaufzug (der Beleg = die erste Lesung >= 40 W). Wartet die
#      Spuelmaschine danach lange bei 0 W (Startvorwahl an der Maschine), zaehlen Mindestdauer bzw. F ab dem Zug - T kann dann die
#      Trockenphase des eigentlichen Programms schneiden (nachgerechnet: Chef 70 nach 150 min Warten endet heute wie neu 26 min vor
#      der Selbstabschaltung, ES9l). Das Zeichen endet dort nie frueher als T. Eigene Runde.
# ======================================================================
def ende_zeichen_kaltstart_boden_min(
    zeile: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None
) -> float | None:
    """F_K (24.10.2026, Nacharbeit): ab wann im KALTSTART die Selbstabschaltung das Ende ist - ENDE_BODEN_ANTEIL x die
    Nenndauer-OBERKANTE des gewaehlten Programms, wie sie fuer den laufenden Lauf gilt (nenndauer_oberkante_min), in Minuten ab
    Laufbeginn. Nur fuer ende_regel "kaltstart"; gemessen, ohne Wahl und ohne Nenndauer None. Rein."""
    if ende_regel(zeile, now_ts, programmzeile)["regel"] != "kaltstart":
        return None
    oben = nenndauer_oberkante_min(zeile, now_ts)
    return ENDE_BODEN_ANTEIL * oben if oben is not None else None


def nenndauer_oberkante_min(zeile: dict[str, Any] | None, now_ts: float) -> float | None:
    """Die Nenndauer-Oberkante des GEWAEHLTEN Programms, eingefroren fuer den laufenden Lauf (sperre_nenndauer_min mit der Zeile,
    programm_nenndauer_fuer_lauf) - ohne Wahl oder ohne Nenndauer None (24.10.2026 Nacharbeit, Gegenpruefung B3a/B9). Rein."""
    programm_id = gewaehltes_programm(zeile, now_ts)
    oben = sperre_nenndauer_min(programm_id, zeile) if programm_id else None
    return oben if oben is not None and oben > 0.0 else None


def lauf_frueh_beendet(
    zeile: dict[str, Any] | None, result: dict[str, Any] | None, now_ts: float, programmzeile: dict[str, Any] | None = None,
) -> bool:
    """Endet dieser gutgeschriebene Lauf VOR seiner Mindestdauer (Laufbeginn bzw. Merkerbeginn + lauf_programmdauer_min)? Im
    Kaltstart kann das nur das Zeichen (oder ein Hand-Aus) - T zaehlt die Ruhe erst ab der Mindestdauer. zeile ist die Zeile VOR
    dem Gutschrifttakt (sie traegt noch die Wahl), result die Gutschrift. Ohne Beginn oder Mindestdauer False (24.10.2026
    Nacharbeit, Gegenpruefung B1/B5). Rein."""
    beginn = _number((result or {}).get("last_cycle_started_at"))
    mindest = lauf_programmdauer_min(zeile, now_ts, programmzeile)
    return beginn is not None and mindest is not None and now_ts < beginn + mindest * 60.0


def zeichen_luecke_sperrt(zeile: dict[str, Any] | None, ruhe: Any) -> bool:
    """Die Lueckenregel des Zeichens (ende_zeichen): nach der letzten Luecke L = max(lauf_beobachtet_ab, luecke_zuletzt_at) zaehlt
    das Zeichen erst, wenn das Geraet nach L ARBEITETE (zeichen_arbeit_at) und die Ruhe nach L begann. True = die Luecke sperrt;
    ohne Luecke False, ohne Ruhebeginn (bei einer Luecke) True. Herausgezogen 24.10.2026 (Nachpruefung N2) fuer A2. Rein."""
    z = zeile or {}
    luecke = [x for x in (_number(z.get("lauf_beobachtet_ab")), _number(z.get("luecke_zuletzt_at"))) if x is not None]
    if not luecke:
        return False
    ruhe_ts = _number(ruhe)
    return ruhe_ts is None or ruhe_ts <= max(luecke) or (_number(z.get("zeichen_arbeit_at")) or 0.0) <= max(luecke)


def selbstaus_rolle(zeile: dict[str, Any] | None, profile: str = "") -> bool:
    """Ist das ein Geraet, das sich selbst abschaltet - S Fassung (b) an einer Rolle in ENDE_ZEICHEN_SELBSTAUS_PROFILE? Nur
    dort kann der Kaltstart ueber das Zeichen enden (Regel 2) - und nur dort gilt Regel 4 (Nachpruefung N1). Rein."""
    s = zeichen_schwelle_w(zeile)
    return profile in ENDE_ZEICHEN_SELBSTAUS_PROFILE and s is not None and s <= GERAET_AUS_W


def selbstaus_liest_aus(zeile: dict[str, Any] | None, power_w: Any, profile: str = "") -> bool:
    """Liest ein Geraet, das sich selbst abschaltet (S Fassung b, Rolle in ENDE_ZEICHEN_SELBSTAUS_PROFILE), in diesem Takt AUS
    (<= GERAET_AUS_W)? Fuer A2 (handlauf_aus_nach_gutschrift, Block 24.10. Regel 3). Rein."""
    w = _number(power_w)
    return selbstaus_rolle(zeile, profile) and w is not None and w <= GERAET_AUS_W


def ende_zeichen(
    zeile: dict[str, Any] | None, beginn: Any, ruhe: Any, now_ts: float, programmzeile: dict[str, Any] | None = None,
    profile: str = "",
) -> bool:
    """Zeigt das GERAET sein Ende? Die zweite Endbedingung neben T, als ODER IN der Klammer von nachlauf_ende_erlaubt an der
    Endstelle des running-Zweigs (Bauschritt 3) und am Handlauf-Merker (handlauf_fortschreiben, Bauschritt 5; Spezifikation 1.4).
    Hinter F reicht H; in der Zone zwischen F_A und F braucht das Zeichen max(H, T des Programms) (Bauschritt 4). zeile ist die
    Zeile NACH diesem Takt (die Zaehlung dieses Takts steht schon darin), beginn der Laufbeginn bzw. der Merkerbeginn, ruhe der
    Ruhebeginn, profile die Rolle des Geraets. Rein."""
    z = zeile or {}
    beginn_ts, ruhe_ts, seit = _number(beginn), _number(ruhe), _number(z.get("zeichen_seit"))
    if beginn_ts is None or ruhe_ts is None or seit is None or not lauf_hat_beleg(z):
        return False
    s, halte = zeichen_schwelle_w(z), zeichen_haltezeit_s(z)
    boden_a = ende_zeichen_boden_min(z, now_ts, programmzeile)  # nur fuer ein gemessenes Programm bestimmt (ohne Wahl, Kaltstart: None)
    boden_k = (ende_zeichen_kaltstart_boden_min(z, now_ts, programmzeile)  # 24.10.2026: im Kaltstart nur die Selbstabschaltung (b),
               if boden_a is None and s is not None and s <= GERAET_AUS_W else None)  # ab F_K (Block 24.10., Regel 2)
    if s is None or halte is None or (boden_a is None and boden_k is None):
        return False
    if s <= GERAET_AUS_W and profile not in ENDE_ZEICHEN_SELBSTAUS_PROFILE:
        return False  # Rollenriegel: 0 W ist nur an einer Rolle ein Endzeichen, die sich selbst abschaltet (Spezifikation Z 12)
    if zeichen_luecke_sperrt(z, ruhe_ts):
        return False  # nach einer Luecke zaehlt das Zeichen erst, wenn das Geraet danach ARBEITETE und die Ruhe danach begann
    aus_zeichen = s <= GERAET_AUS_W  # Fassung (b): das Geraet ist AUS
    if boden_a is None:  # 24.10.2026 Kaltstart: hinter F_K reicht H, mit dem Riegel - und das Aus muss HINTER F_K beginnen
        #   (Nacharbeit 24.10., Gegenpruefung B2/B3b: ein Warten bei 0 W nach dem Anlaufzug oder eine Pause von davor endet nichts)
        return seit >= beginn_ts + boden_k * 60.0 and now_ts - ende_riegel_ab(z, seit, now_ts, programmzeile, immer=True) >= halte
    boden = ende_regel(z, now_ts, programmzeile)["boden_min"] or boden_a  # F (ende_regel); gemessen ist er immer bestimmt
    if (not aus_zeichen or seit >= beginn_ts + boden * 60.0) and now_ts - ende_riegel_ab(z, max(seit, beginn_ts + boden * 60.0), now_ts, programmzeile) >= halte:
        return True  # hinter F reicht H (Fassung b seit 24.10. nur, wenn das Aus hinter F begann - Block 24.10., Nacharbeit)
    if aus_zeichen and seit < beginn_ts + boden_a * 60.0:
        return False  # Fassung (b): ein Aus von vor F_A (Warten nach dem Anlaufzug, 13.09.) zaehlt auch in der Zone nicht (24.10.)
    lang = max(halte, ende_haltezeit_min(z, now_ts, programmzeile) * 60.0)  # Bauschritt 4, die Zone F_A...F: dort haelt heute der
    #   Boden; das Zeichen zaehlt hier erst mit der Haltezeit von heute (T des Programms), nie kuerzer
    return now_ts - ende_riegel_ab(z, max(seit, beginn_ts + boden_a * 60.0), now_ts, programmzeile) >= lang


def zeichen_zaehlt_ab(z: dict[str, Any], beginn: Any, now_ts: float, programmzeile: dict[str, Any] | None = None) -> float | None:
    """Ab wann die Haltezeit des Zeichens JETZT zaehlt - dieselben Grenzen wie in ende_zeichen: hinter F Laufbeginn + F, in der
    Zone Laufbeginn + F_A; vor F_A, ohne Laufbeginn und ohne F_A (ohne Wahl, Kaltstart) None. Nur fuer die Ausnahme in
    zeichen_beobachtung (Nacharbeit 20.10.2026, Pruefung 1 B1). Rein."""
    beginn_ts, boden_a = _number(beginn), ende_zeichen_boden_min(z, now_ts, programmzeile)
    if beginn_ts is None or boden_a is None:
        return None
    boden = ende_regel(z, now_ts, programmzeile)["boden_min"] or boden_a
    f, f_a = beginn_ts + boden * 60.0, beginn_ts + boden_a * 60.0
    return f if now_ts >= f else (f_a if now_ts >= f_a else None)


def zeichen_beobachtung(
    z: dict[str, Any], ruhe_vor: Any, ruhe_nach: Any, power_w: float, now_ts: float, beginn: Any = None,
    programmzeile: dict[str, Any] | None = None, profile: str = "",
) -> dict[str, Any]:
    """Die Zeichenspalten nach DIESEM Takt - nur mit Lesung und laufendem Lauf aufgerufen (lauf_beobachtung, die auch filtert).
    z ist die Zeile VOR dem Takt, ruhe_vor/ruhe_nach der Ruhebeginn vor und nach dem Takt; beginn (Laufbeginn bzw. Merkerbeginn),
    programmzeile und profile nur fuer die Ausnahme (Nacharbeit 20.10.2026: nur an einer Rolle in PROFILE_NACHLAUF_STOESSE und nur,
    wenn das Zeichen H gestanden hat, gezaehlt wie in ende_zeichen - die Vorgaben schliessen sie). Rein."""
    neu: dict[str, Any] = {"lauf_letzte_w": power_w}
    schwelle = _cycle_start_threshold_w(_number(z.get("standby_baseline_w")) or 0.0)
    r_vor, r_nach = _number(ruhe_vor), _number(ruhe_nach)
    if power_w >= schwelle and r_nach is None:  # Arbeit nur ausserhalb einer Ruhe: ein geduldeter Stoss ist keine Programmarbeit
        neu["zeichen_arbeit_at"] = now_ts
    s = zeichen_schwelle_w(z)
    if s is None:
        neu.update(zeichen_seit=None, tief_seit=None, tief_offen_s=None)
        return neu
    zs, ts = _number(z.get("zeichen_seit")), _number(z.get("tief_seit"))
    offen, fest = _number(z.get("tief_offen_s")) or 0.0, _number(z.get("lauf_tief_s")) or 0.0
    zeichen = power_w <= s and (s <= GERAET_AUS_W or power_w > GERAET_AUS_W)  # bei (a) ist 0 W kein Endzeichen
    halte = zeichen_haltezeit_s(z)
    vorher = _number(z.get("lauf_gesehen_at"))  # der vorige Takt mit Lesung: bis dahin stand das Zeichen nachweislich
    ab = (zeichen_zaehlt_ab(z, beginn, now_ts, programmzeile)
          if zs is not None and vorher is not None and profile in PROFILE_NACHLAUF_STOESSE else None)
    bleibt = ab is not None and r_nach is not None and r_nach == r_vor and halte is not None and vorher - max(zs, ab) >= halte
    neu["zeichen_seit"] = (now_ts if zs is None else zs) if zeichen else (zs if bleibt else None)  # Bauschritt 4, die Ausnahme: stand
    #   das Zeichen schon H und laeuft die Ruhe weiter (Knitterschutz-Stoss, Lesung im Band), bleibt es stehen. Nacharbeit 20.10.2026
    #   (Pruefung 1 B1/B3): nur an einer Rolle mit Knitterschutz (PROFILE_NACHLAUF_STOESSE; anderswo setzt jede Lesung ueber S zurueck)
    #   und nur, wenn das Zeichen schon im VORIGEN Takt H gestanden hatte, gezaehlt wie die Endbedingung - in der Zone ab F_A, hinter
    #   F ab F, vor F_A nie. Damit ist sie spuerbar nur in der Zone (ES4a); hinter F haelt sie das Zeichen nur, wenn das Ende in einem
    #   frueheren Takt schon faellig war und etwas es aufhielt (nachlauf_ende_erlaubt bei einem Stoss) - sie verlaengert das Zeichen
    #   nie ueber den Preis des reinen Zeichens hinaus. Vorher (2394be8) zaehlte H ab zeichen_seit bis JETZT und an jeder Rolle: eine
    #   Pause, die vor F begann, und eine Lesung im Band danach schnitten hinter F und vor F_A (ES8a-f, ES8i)
    if power_w <= s + ENDE_ZEICHEN_ABSTAND_W:
        ts = now_ts if ts is None else ts
    elif ts is not None:
        offen, ts = max(offen, now_ts - ts), None
    if r_vor is not None and r_nach != r_vor and power_w >= schwelle:  # ARBEIT brach die Ruhe: was davor tief lag, lag IM Programm.
        fest, offen = max(fest, offen), 0.0                            # Tuerlampe, Ausschlag, Knitterschutz: bleibt offen
    neu.update(tief_seit=ts, tief_offen_s=offen or None, lauf_tief_s=fest or None)
    return neu


def ruhe_luecke_im_lauf(
    stored: dict[str, Any] | None, result: dict[str, Any] | None, switch_is_on: bool, switch_confirmed_off: bool, now_ts: float,
) -> dict[str, Any]:
    """Ein running-Takt mit Laufbeginn OHNE Lesung (Dose weder an noch bestaetigt aus) stempelt luecke_zuletzt_at. Aufgerufen
    hinter dem Zweig 'elif switch_is_on' - die einzige Stelle, die einen running-Takt mit Dose unavailable sieht. Rein."""
    z = {**(stored or {}), **{k: v for k, v in (result or {}).items() if not k.startswith("_")}}
    if _number(z.get("cycle_started_at")) is None or switch_is_on or switch_confirmed_off:
        return {}
    return {"luecke_zuletzt_at": now_ts}


def zeichen_geraet_felder(z: dict[str, Any], r: dict[str, Any], band: float, endtakt_w: Any) -> dict[str, Any]:
    """Die zwei Zeichen-Eigenschaften des Geraets nach einer Gutschrift (pause_geraet_felder, die auch filtert). z ist die Zeile
    VOR dem Gutschrifttakt, r das Ergebnis dieses Takts, endtakt_w die Lesung dieses Takts mit Dose AN, sonst None. Rein."""
    neu: dict[str, Any] = {}
    letzte = _number(endtakt_w)
    if letzte is not None and GERAET_AUS_W < letzte <= band:
        neu["bereit_json"] = json.dumps([round(w, 2) for w in (_load_cycles(z.get("bereit_json")) + [letzte])][-LEARNING_CYCLES_NEEDED:])
    s = zeichen_schwelle_w(z)
    if s is not None:  # die Tiefphase nur, wenn S VOR dieser Gutschrift feststand
        kante = s + ENDE_ZEICHEN_ABSTAND_W
        alt, k_alt = _number(z.get("tief_s")), _number(z.get("tief_kante_w"))
        if k_alt is None or abs(k_alt - kante) > ENDE_KANTE_TOLERANZ_W:
            alt, k_alt = 0.0, kante  # verschobene Kante: das Lernen beginnt neu
        fest = next((x for x in (_number(r.get("lauf_tief_s")), _number(z.get("lauf_tief_s"))) if x is not None), 0.0)  # Nacharbeit
        #   20.10.2026 (Pruefung 1 B2): der Handlauf leert die Spalte im Ergebnis VOR dieser Stelle (handlauf_nach_takt) - dann gilt
        #   die Zeile davor, wie in _ruhe_aus; vorher lernte ein Handlauf 0 und setzte trotzdem die Kante (ES8g)
        neu.update(tief_s=round(max(alt or 0.0, fest), 1), tief_kante_w=round(k_alt, 2))
    return neu


# ======================================================================
# 30.10.2026 KNITTERSCHUTZ-ZEICHEN - DER TROCKNER SAGT MIT SEINEM KNITTERSCHUTZ, DASS ER FERTIG IST (docs/knitterzeichen_2026-10-30.md;
# Ablage foxplugs_store.py _KNITTERSPALTEN_3010; Suchbegriff in der Suite "30.10. Knitterzeichen").
#
# ANLASS (29.10.2026, gemessen, nur gelesen): Trockner 2 heizte 19:34:06-20:01:57, kuehlte bis 20:02:56 bei ~80 W ab und fuhr danach
#   Knitterschutz-Stoesse alle 4:20 min (50-88 W, rund 35 s ueber dem Band). Gewaehlt war Extratrocken (tr2-04, aus der Kette); am
#   Geraet lief nach der Signatur Zeitprogramm 30 (gutzuschreiben 1790,6 s, tr2-07 1786,9-1787,7 s). tr2-04 ist gemessen: F 195,7 min,
#   F_A 131,0 min - vor F_A endet nach Regel P und Ende sofort nichts (Grenze 11 des Blocks 19.10.), und der HA-Neustart um 20:21:56
#   sperrte das Zeichen fuer den Rest des Laufs (Lueckenregel). Fertig und Dose aus waeren erst gegen 22:54 gekommen; der Betreiber hat
#   den Lauf um 21:11 auf tr2-07 nachbenannt. Dasselbe Muster am 24.10.: 19,9 min Kurzprogramm unter tr2-04, 31,8 min Knitterschutz,
#   dann von Hand neu gestartet - FOXplugs verschmolz beides zu 217,5 min und lernte die Wartezeit als Laufzeit.
# AUFTRAG (Betreiber 29./30.10.2026) nach dem Vorschlag "Knitterschutz-Muster als Endzeichen am Trockner,
#   unabhaengig von F, F_A, Programmwahl und Kaltstart; nach einer Luecke zaehlt nur ein Stoss nach der Luecke".
# REGEL (an Eigenschaften - die Rolle, S, die Laufschwelle -, nie an einem Geraet):
#   K1 Beobachtung (knitter_beobachtung, aus lauf_beobachtung - running und Handlauf-Merker; das Einlernen ruft lauf_beobachtung ohne
#      Rolle, dort wird nichts gemerkt): an einer Rolle in
#      PROFILE_NACHLAUF_STOESSE merkt knitter_stoss_at den Takt, in dem eine Lesung AB DER LAUFSCHWELLE kam und die Ruhe trotzdem
#      weiterlief - nachlauf_ruhe hat den Stoss geduldet (hoechstens NACHLAUF_STOSS_MAX_W, hoechstens NACHLAUF_STOSS_MAX_S am Stueck).
#      Bricht die Ruhe (Arbeit, ein zu langer oder zu hoher Stoss) oder beginnt eine neue, ist die Spalte leer.
#   K2 Ende (ende_knitterschutz): wahr nur, wenn ALLES gilt - Rolle in PROFILE_NACHLAUF_STOESSE; Laufbeleg; der Lauf lag einmal ueber
#      NACHLAUF_STOSS_MAX_W (cycle_peak_power_w, je Lauf ab powered_at bzw. Merkerbeginn - Nacharbeit 30.10., E1/G1); ein Stoss in DIESER Ruhe
#      (knitter_stoss_at nach dem Ruhebeginn); nach der letzten Luecke L = max(lauf_beobachtet_ab, luecke_zuletzt_at) kam der Stoss
#      NACH L; S bestimmt und die Lesung dieses Takts <= S (zurueck in der Bereitschaft oder darunter). Den Rest stellt die Endstelle:
#      kein offener Stoss und NACHLAUF_BAND_MIN_S im Band (nachlauf_ende_erlaubt).
#   K3 Das Zeichen haengt als ODER IN der Klammer von nachlauf_ende_erlaubt an der Endstelle von running und am Handlauf-Merker, neben
#      T und ende_zeichen. Es erbt Aus, Gutschrift (bis zum Ruhebeginn, lauf_gutschrift_ende - der Knitterschutz wird nie Laufzeit),
#      Meldung, Kette (ladung_wartet: kein Aus), Hauptschalter und A2; einen eigenen Schaltweg hat es nicht. A2 braucht nach einem
#      Ende ueber das Knitterschutz-Zeichen die Marge HANDLAUF_AUS_RUHE_MINUTEN nicht (Nacharbeit 30.10., E2: im Kaltstart endete der
#      Handlauf sonst mit fertig und die Dose blieb an); geprueft mit der Lesung und der Luecke DIESES Takts (Nachpruefung N2). Damit
#      gilt der Preis unten auch am Handlauf mit Wahl. Das Einlernen (calibrating_learning) endet weiter nur ueber T.
#   Unabhaengig von F, F_A, Wahl und Kaltstart: der Knitterschutz beginnt erst NACH dem Programmende. Fuer den Trockner ueberholt das
#   den Betreiberentscheid 19.10. (ohne Wahl und Kaltstart wie bisher; Auftrag 30.10.).
# WARUM DIE LAUFSCHWELLE: der Drehschalter zieht 15-17 W, Drehschalter und Tuer zusammen bis 38,4 W (Recorder 20.-29.10.) - beides
#   bleibt darunter und zaehlt nie (der Abstand ist knapp, 1,6 W). Die Stoesse erreichen 41,5-108 W. Ein Programmstart (S-Phase
#   77-118 W rund 50 s, dann Heizen ueber 150 W) bricht die Ruhe, bevor 30 s Band vergehen; ein Stoss laenger als 60 s ebenso.
# WARUM DIE SPITZE (Nacharbeit 30.10., Gegenpruefung E1/G1): wird ein Auftrag erteilt, waehrend ein voriges Programm noch im
#   Knitterschutz steht (Dose von Hand an, Wahl oder Kette), wird schon heute der naechste Stoss zum Laufbeginn (kette_stoss_haelt
#   schuetzt nur die Umladefrist nach einem Trocknerende); ohne diese Bedingung endete der folgende Stoss den "Lauf" und schaltete
#   den Auftrag nach 5-9 min still ab. Ebenso eine Start-Phase, der eine Ruhe vorausgeht. Ein echtes Programm heizt immer ueber
#   150 W (Recorder 258-650 W), ein Stoss und eine Start-Phase nie.
# WARUM EIN STOSS: ein zweiter (4:20 min spaeter) schuetzt nur gegen einen einzelnen Ausschlag ab 40 W aus der Bereitschaft, der nicht
#   der Knitterschutz ist - in den Daten keiner. Gegen eine Pause MITTEN im Programm, in der der Trockner selbst Stoesse faehrt, schuetzt
#   auch der zweite nicht. Erreicht ein Takt den Stoss nur im Ausklang (rund 9 W), zaehlt erst der naechste.
# DER PREIS: Haelt der Trockner MITTEN im Programm an und faehrt dabei Knitterschutz-Stoesse (etwa "Behaelter leeren"), gilt das als
#   fertig, und die Dose geht aus - in running und am Handlauf mit Wahl (A2). Am Handlauf OHNE Wahl bleibt die Dose an; das Programm
#   laeuft weiter und meldet am echten Ende ein zweites Mal fertig (Nachpruefung N3). In den 9 Heizphasen 20.-29.10. kam kein Stoss vor einem Programmende vor, jeder Neustart begann mit
#   dem Drehschalter. Ein solcher Halt ist nicht gemessen (die Wette (c) des Blocks 19.09.: die Leistungsspur trennt die beiden nicht).
# GRENZEN:
#   1. Ohne S (weniger als drei Bereitschaftswerte in bereit_json) kein Zeichen - wie ende_zeichen.
#   2. Ein Trockner ohne Knitterschutz zeigt kein Zeichen; er endet ueber ende_zeichen oder T wie bisher.
#   3. Wird nach dem Knitterschutz von Hand ein neues Programm gestartet, ist das ein neuer Lauf (Betreiberentscheid 27.09.: Nachladen
#      ist kein laufendes Programm) - die Dose ist dann schon aus.
#   4. Die Fehlwahl selbst (am Geraet ein anderes Programm als in FOXplugs) behebt das Zeichen nicht: der Lauf lernt weiter auf die
#      Wahl (29.10.: 29,8 min auf tr2-04 haetten F_A auf 26,9 min gesenkt). Eigene Frage.
#   5. Lueckenregel genau: ein Stoss, dessen Lesung im selben Takt wie die Luecke kommt (der erste Takt nach einem Neustart liegt im
#      Stoss), zaehlt nicht; die naechste Lesung ab der Laufschwelle desselben oder eines spaeteren Stosses zaehlt.
#   6. Wird nach dem Programmende, aber vor dem ersten Stoss nachgeladen und neu gestartet, verschmilzt der Lauf mit dem neuen wie
#      bisher (25.10.: Drehschalter 2:46 min nach dem Ende).
#   7. Eine Delle ins Band im Abkuehlen beginnt die Ruhe schon dort; die Gutschrift endet dann an der Delle (gerechnet: 34 s kuerzer).
# ======================================================================
def knitter_beobachtung(
    z: dict[str, Any], ruhe_vor: Any, ruhe_nach: Any, power_w: float, now_ts: float, profile: str = "",
) -> dict[str, Any]:
    """K1: knitter_stoss_at nach DIESEM Takt - nur mit Lesung und laufendem Lauf aufgerufen (lauf_beobachtung, die auch filtert).
    z ist die Zeile VOR dem Takt, ruhe_vor/ruhe_nach der Ruhebeginn vor und nach dem Takt. Ausserhalb von PROFILE_NACHLAUF_STOESSE
    nichts. Rein."""
    if profile not in PROFILE_NACHLAUF_STOESSE:
        return {}
    r_vor, r_nach = _number(ruhe_vor), _number(ruhe_nach)
    if r_nach is None or r_nach != r_vor:
        return {"knitter_stoss_at": None}  # keine Ruhe oder eine neue: ein Stoss von davor gehoert nicht zu ihr
    if power_w >= _cycle_start_threshold_w(_number(z.get("standby_baseline_w")) or 0.0):
        return {"knitter_stoss_at": now_ts}  # ab der Laufschwelle, und die Ruhe laeuft weiter: nachlauf_ruhe hat den Stoss geduldet
    return {"knitter_stoss_at": _number(z.get("knitter_stoss_at"))}


def ende_knitterschutz(zeile: dict[str, Any] | None, ruhe: Any, now_ts: float, profile: str = "") -> bool:
    """K2: Zeigt der Trockner sein Ende mit dem Knitterschutz? Die dritte Endbedingung neben T und ende_zeichen, als ODER IN der
    Klammer von nachlauf_ende_erlaubt an der Endstelle von running und am Handlauf-Merker (K3). zeile ist die Zeile NACH diesem Takt
    (die Beobachtung dieses Takts steht schon darin), ruhe der Ruhebeginn, profile die Rolle. now_ts nur fuer die Aufrufform. Rein."""
    z = zeile or {}
    stoss, ruhe_ts = _number(z.get("knitter_stoss_at")), _number(ruhe)
    if profile not in PROFILE_NACHLAUF_STOESSE or stoss is None or ruhe_ts is None or stoss <= ruhe_ts or not lauf_hat_beleg(z):
        return False
    if (_number(z.get("cycle_peak_power_w")) or 0.0) <= NACHLAUF_STOSS_MAX_W:
        return False  # Nacharbeit 30.10. (E1/G1): ohne eine Lesung, die nie ein Stoss ist, war der "Lauf" nur Knitterschutz oder ein Anlauf
    luecke = [x for x in (_number(z.get("lauf_beobachtet_ab")), _number(z.get("luecke_zuletzt_at"))) if x is not None]
    if luecke and stoss <= max(luecke):
        return False  # nach einer Luecke zaehlt nur ein Stoss, der nach ihr kam
    s, w = zeichen_schwelle_w(z), _number(z.get("lauf_letzte_w"))
    return s is not None and w is not None and w <= s


# ======================================================================
# 06.11.2026 - NULLWATT: 15 MINUTEN BEI 0 W HINTER ECHTER ARBEIT SIND DAS ENDE (Suchbegriff in der Suite "06.11. Nullwatt"; Ablage
# foxplugs_store.py _NULLWATTSPALTEN_0611; Doku docs/nullwatt_2026-11-06.md)
#
# AUFTRAG (Betreiber 06.11.2026 gegen 17:15): zieht eine Dose laenger als 15 Minuten 0 W,
#   darf sie aus - Anlass die Spuelmaschine mit sp-02 "auto 45-65" im Kaltstart (lauf_unbelegt): Selbstabschaltung 15:47:55,
#   die Dose blieb bis Laufbeginn + Oberkante 160 min + T 5 min an (17:33). Auf die Rueckfrage (alle Rollen, nur dort, wo FOXplugs
#   am Ende ohnehin ausschaltet, Neustart in einer ruhigen Minute): so gebaut.
# BEFUND (nur lesend, rueckweg/foxplugs_nullwatt_2026-11-06/nullwatt_messung.py; Recorder 27.10.-06.11., vier Dosen, 25
#   Einschaltungen mit Arbeit): die Regel griffe dreimal, alle sp-02 im Kaltstart (29.10. 47 min, 05.11. 90 min, 06.11. 87 min
#   frueher aus); in keinem Einschalten folgte auf eine Ruhe <= 0,5 W noch Arbeit. washdata Mai-August (80 Zyklen mit Kurve):
#   laengste Ruhe <= 0,5 W mit Arbeit danach 3,6 min - washdata trennt einen Zyklus aber an langen 0-W-Ruhen, dort ist die Methode
#   blind. Die WM1-Einweichpause 05.06. (37,8 min) liest 3,3-4,5 W, nicht 0.
# DIE GEFAHR, gegen die Regel 2 steht: das Warten bei 0 W nach dem Anlaufzug (DIE ZAHLEN beim Laufbeleg: Spuelmaschine 13.09.
#   44,7 W fuer 16,5 s, dann 18 min 0 W; WM2 12.09. 41,2 W fuer 2,2 s, dann 17,9 min 0 W; WM2 15.09. 11,7 min). Der Laufbeginn IST
#   der Anlaufzug - der Lauf laeuft also schon, und 15 min 0 W allein schnitten das Programm, bevor es anlief.
# REGEL (an Eigenschaften des Laufs, an jeder Rolle; NUR an der Endstelle von running, als ODER IN der Klammer von
#   nachlauf_ende_erlaubt - dort, wo FOXplugs heute am erkannten Ende ausschaltet, mit allem, was daran haengt: Gutschrift bis zum
#   Ruhebeginn wie bisher, Fertigmeldung, eine wartende Ladung haelt die Dose an):
#   1. Die Lesung liegt seit NULLWATT_MINUTEN am Stueck bei hoechstens GERAET_AUS_W (0,5 W, "Geraet aus") - nullwatt_seit.
#   2. Vor dieser Ruhe stand Arbeit: zwischen der vorigen Ruhe <= GERAET_AUS_W (oder dem Laufbeginn) und dem Beginn dieser zog das
#      Geraet mindestens NULLWATT_ARBEIT_WH - nullwatt_arbeit_wh, eingefroren, solange die Ruhe haelt. Der Anlaufzug vom 13.09. zog
#      etwa 0,2 Wh. Eine zweite Ladung, die nach dem Ende im selben Lauf mit einem Anlaufzug beginnt und dann wartet, endet so
#      ebenfalls nichts: ihre Arbeit zaehlt nach der Ruhe neu ab 0.
#   3. Luecken: ein Takt ohne Lesung aendert nichts (lauf_beobachtung); liegen zwischen zwei Takten mit Lesung mehr als
#      NULLWATT_LUECKE_S (ein HA-Neustart, ein langer Ausfall der Dose), beginnen Ruhe UND Arbeit neu - der Lauf endet dann
#      hoechstens wie bisher. Kurze Ausfaelle (Shelly-Blips, Median 0,4 s; die Waschkueche etwa alle 20 min) ueberbrueckt die Regel.
#   4. (Nacharbeit B3) Die Lesung ist frisch: liegt der letzte Takt mit Lesung mehr als NULLWATT_LUECKE_S zurueck (Dose an, Sensor
#      ohne Wert), entscheidet die Regel nichts - sonst fiele das Ende mitten in eine Luecke, am Beobachtungsriegel vorbei.
#   5. (Nacharbeit B1) Der Weg in die 0 W ging durch das Band: die erste Lesung <= 0,5 W dieser Ruhe (ruhe_aus_seit) liegt
#      mindestens NULLWATT_BANDRUHE_S hinter dem Ruhebeginn. So schliesst eine Selbstabschaltung ab (06.11.: 116 s bei 1,7-1,8 W
#      nach dem Trocknen); eine Taste aus mitten im Heizen oder ein Anlaufzug faellt direkt auf 0 W und endet nichts.
# ORTE (Nacharbeit B4): die Endstelle von running UND der Handlauf-Merker (handlauf_fortschreiben), je als viertes ODER hinter
#   ende_knitterschutz IN der Klammer von nachlauf_ende_erlaubt. Am Merker schaltet danach A2 aus (die Ruhe ist dann 15 min alt,
#   ueber HANDLAUF_AUS_RUHE_MINUTEN). Nicht im Einlernen.
# LERNEN: unveraendert - die Gutschrift reicht wie bisher bis zum Ruhebeginn. Ein Kaltstartlauf an einer Rolle mit
#   Selbstabschaltung, den die Regel vor seiner Mindestdauer beendet, gilt als frueh (Regel 4 des Blocks 24.10.) und macht sein
#   Programm nicht gemessen - solche Programme bleiben im Kaltstart und enden kuenftig 15 min nach dem Aus (Gegenpruefung B2, so
#   gewollt: kein neuer Lernweg aus einem fruehen Ende).
# DER PREIS (derselbe wie "fertig = aus", Betreiberentscheid 27.09.): wer in den letzten Minuten vor Ablauf ein neues Programm
#   startet, dessen Wassereinlauf bei hoechstens 0,5 W liest (die Spuelmaschine zieht dort 0-3 W bis 3,4 min), dem geht die Dose
#   aus - neu waehlen. Ebenso (Gegenpruefung B6): eine zweite Ladung, deren Anlaufzug zwischen zwei Takten liegt (WM2 12.09. 2,2 s,
#   15.09. 1,1 s) und danach bei 0 W wartet - kein Takt sieht den Zug, die Ruhe des ersten Laufs laeuft weiter. Und eine Pause am
#   Geraet (Taste aus) in einer stillen Phase, laenger als 15 min (B1 nur gemildert: aus dem Heizen heraus endet sie nichts).
# GRENZEN:
#   1. Ein Programm mit einer echten Ruhe <= 0,5 W ueber 15 min hinter 50 Wh Arbeit wuerde geschnitten. In den Daten gibt es keins
#      (oben); ob ein Geraet seine Elektronik mitten im Programm unter 0,5 W faellt, ist nicht gemessen, nur nie gesehen.
#   2. Eine Startvorwahl AM GERAET nach dem Ende eines Laufs (ohne Anlaufzug, bei 0 W) endet mit dem Lauf - vorbestehend: heute
#      schaltet dort Ende sofort bzw. die Oberkante ebenso aus, nur spaeter.
#   3. Die Lage (ende_bis, Restzeit, Fortschritt) kennt die Regel nicht und zeigt bis zum Aus die Werte wie bisher.
#   4. Das Einlernen bekommt die Regel nicht. (Bis zur Nacharbeit B4 stand hier auch der Handlauf-Merker, mit einer falschen
#      Begruendung: im Kaltstart haelt die Mindestdauer den Merker wie in running.)
#   5. Das fruehe Signal 1a (strom_bis) nennt die Zeit seines Takts - beginnt die 0-W-Ruhe erst danach, nennt es noch die alte; der
#      Hinweis der Lage rechnet jeden Takt neu (fruehestes_aus_ts, Nacharbeit B5).
# ======================================================================
NULLWATT_MINUTEN = 15.0      # Betreiber 06.11.2026: laenger als 15 min 0 W
NULLWATT_ARBEIT_WH = 50.0    # Arbeit vor der Ruhe: Anlaufzug 13.09. etwa 0,2 Wh, ein Programm mit Heizen, Waschen, Trocknen ein Vielfaches
NULLWATT_LUECKE_S = 120.0    # groessere Luecke zwischen zwei Takten mit Lesung: Ruhe und Arbeit beginnen neu (Takt sonst <= 22 s)
NULLWATT_BANDRUHE_S = 10.0   # Nacharbeit B1: vor der ersten Lesung <= 0,5 W dieser Ruhe lag mindestens ein Takt im Band (Takt 20 s)


def nullwatt_beobachtung(zeile: dict[str, Any] | None, power_w: float, now_ts: float) -> dict[str, Any]:
    """N1/N2: nullwatt_seit, nullwatt_arbeit_wh und nullwatt_at nach DIESEM Takt - nur mit Lesung und laufendem Lauf aufgerufen
    (lauf_beobachtung, die auch filtert). zeile ist die Zeile VOR dem Takt. Die Arbeit zaehlt die Lesung ueber die Zeit seit dem
    vorigen Takt mit Lesung (wie der Energiezaehler), nach einer Luecke ueber NULLWATT_LUECKE_S nichts. Rein."""
    z = zeile or {}
    seit, at = _number(z.get("nullwatt_seit")), _number(z.get("nullwatt_at"))
    arbeit = _number(z.get("nullwatt_arbeit_wh")) or 0.0
    luecke = at is not None and now_ts - at > NULLWATT_LUECKE_S
    if luecke:
        seit, arbeit = None, 0.0  # Regel 3: was in der Luecke geschah, ist unbekannt - Ruhe und Arbeit beginnen neu
    if power_w <= GERAET_AUS_W:
        return {"nullwatt_seit": now_ts if seit is None else seit, "nullwatt_arbeit_wh": round(arbeit, 3), "nullwatt_at": now_ts}
    if seit is not None:
        arbeit = 0.0  # Regel 2: die Ruhe ist vorbei, die Arbeit vor der naechsten zaehlt ab hier
    dt = 0.0 if at is None or luecke else now_ts - at
    return {"nullwatt_seit": None, "nullwatt_arbeit_wh": round(arbeit + power_w * dt / 3600.0, 3), "nullwatt_at": now_ts}


def nullwatt_aus_ts(zeile: dict[str, Any] | None, ruhe: Any, now_ts: float) -> float | None:
    """N3: wann die Nullwatt-Regel die Dose ausschaltet, wenn die Ruhe so bleibt - nullwatt_seit + NULLWATT_MINUTEN; None, wenn
    sie in dieser Ruhe nicht greift. zeile ist die Zeile NACH diesem Takt, ruhe der Ruhebeginn (below_baseline_since bzw.
    handlauf_ruhe_seit). Bedingungen: Regel 1 (Ruhe <= GERAET_AUS_W seit nullwatt_seit), Regel 2 (davor NULLWATT_ARBEIT_WH),
    Regel 4 (die Lesung ist frisch: der letzte Takt mit Lesung liegt hoechstens NULLWATT_LUECKE_S zurueck - Nacharbeit B3) und
    Regel 5 (der Weg in die 0 W ging durch das Band: ruhe_aus_seit liegt mindestens NULLWATT_BANDRUHE_S hinter dem Ruhebeginn -
    Nacharbeit B1). Rein."""
    z = zeile or {}
    seit, arbeit, at = _number(z.get("nullwatt_seit")), _number(z.get("nullwatt_arbeit_wh")), _number(z.get("nullwatt_at"))
    ruhe_ts, aus = _number(ruhe), _number(z.get("ruhe_aus_seit"))
    if seit is None or arbeit is None or arbeit < NULLWATT_ARBEIT_WH:
        return None
    if at is None or now_ts - at > NULLWATT_LUECKE_S:
        return None  # Regel 4: ohne frische Lesung entscheidet die Regel nichts - auch nicht mitten in einer Luecke
    if ruhe_ts is None or aus is None or aus - ruhe_ts < NULLWATT_BANDRUHE_S:
        return None  # Regel 5: ein Aus direkt aus der Arbeit (Taste aus im Heizen, ein Anlaufzug) ist kein Schluss mit Selbstabschaltung
    return seit + NULLWATT_MINUTEN * 60.0


def ende_nullwatt(zeile: dict[str, Any] | None, ruhe: Any, now_ts: float) -> bool:
    """N3: Zeigt das Geraet sein Ende mit NULLWATT_MINUTEN bei 0 W hinter echter Arbeit? Die vierte Endbedingung neben T,
    ende_zeichen und ende_knitterschutz, als ODER IN der Klammer von nachlauf_ende_erlaubt - an der Endstelle von running und
    (Nacharbeit B4) am Handlauf-Merker. zeile ist die Zeile NACH diesem Takt (die Beobachtung dieses Takts steht schon darin),
    ruhe der Ruhebeginn. Rein."""
    aus_ts = nullwatt_aus_ts(zeile, ruhe, now_ts)
    return aus_ts is not None and now_ts >= aus_ts


# ======================================================================
# 27.09.2026 nachts - URTEIL ZU REGEL P: DER ERSTE MESSLAUF MUSS ZUR NENNDAUER PASSEN (Gegenpruefung von 7203ef3, drei Pruefer;
# Suchbegriff in der Suite "27.09. Urteil Regel P").
#
# BEFUND (BLOCKIEREND bzw. ERNST, von zwei Pruefern unabhaengig gefunden, am echten Code nachgefahren): ein einziger zu kurz
# gutgeschriebener Kaltstartlauf machte sein Programm "gemessen" - pausen_n = 1 kam aus JEDER Gutschrift im Kaltstart. Die Wege
# dahin, alle am echten Schritt belegt: Abbruch an der Maschine (der Kaltstart haelt bis zur Oberkante und schreibt die Dauer bis
# zum Abbruch gut), Fehlwahl eines kuerzeren Programms (WM2 19.09.), Hand-Aus in einer Programmpause, ein HA-Neustart in einer
# langen Ruhe. Danach F = 0,9 x diese Dauer, und die Pausenliste kennt nur, was vor dem Abbruch lag: die echte WM1-Eco (washdata
# 05.06.) wurde nach einem 20-min-Abbruch unter wm1-07 in Minute 43 geschnitten, danach in 60 und 63,6 - jeder Schnitt wurde
# wieder als gemessener Lauf gebucht, die Pause, in der er fiel, nie gelernt. Bis 6eb9a2d hielt dieselbe Zeile den Lauf bis zur
# Nenndauer-Oberkante (Mindestdauer = max(Oberkante, gelernt)); der Weg war also neu und verletzte R-VORRANG.
#
# REGEL (an einer Eigenschaft des LAUFS, nie an einem Geraet): ein Kaltstartlauf macht sein Programm nur dann "gemessen", wenn
#   - er mindestens ENDE_BELEG_ANTEIL x die Nenndauer-Unterkante lief (dieselbe Unterkante wie erwartete_dauer, Quelle
#     "nenndauer", mit der Oberkante des laufenden Laufs), oder
#   - (ENTFALLEN mit der Gegenprobe 28.09., Dateiende: "ein frueherer Lauf derselben Zeile auf +-20 %" - zwei gleichartige
#     VERKUERZTE Laeufe, dieselbe Fehlwahl zweimal, bestaetigten einander, und jede spaetere echte Eco wurde geschnitten), oder
#   - das Programm keine Nenndauer hat: dann gibt es keinen Massstab, es bleibt wie bis 6eb9a2d (die gelernte Dauer galt ungeprueft).
# Sonst bleibt es Kaltstart (Mindestdauer mit der Oberkante, das fruehe Signal 1a), pause_grund = "lauf_unbelegt", und die Lage
# nennt den Grund (Hinweis "kaltstart_lauf_kurz"). Gutgeschrieben wird der Lauf trotzdem wie bisher (Dauer, Energie): er steht in
# cycles_logged_json (Planung; nach der ersten echten Messung zaehlt er im Median mit). Bestaetigen kann ihn keiner (28.09.).
# WARUM DIE ERSTE MESSUNG DIE STELLE IST: F darf spaeter sinken (ein Abbruch in einem gemessenen Programm senkt den Median, bei
# n <= 2 deutlich). Eine Pause haelt dann die Pausenliste - T = 2 x jede gemessene Pause hinter dem abgesenkten Boden -, und die
# beginnt jetzt immer mit einem Lauf, der zu seiner Nenndauer passt. Offen bleibt die Pause, die nie beobachtet wurde (unten).
#
# DIE ZAHLEN. ENDE_BELEG_ANTEIL 0,8: die belegten echten Laeufe liegen bei Wasch- und Spuelmaschine bei 0,94-1,40 x Unterkante
# (wm1-03 42,2/45, sp-05 58-64/60, sp-06 14,7-17,1/15, wm2-04 72,5-87/75, wm1-05 36-42/30), am Trockner bei 0,60 (tr2-03 62,8/105,
# Sensorprogramm, Unterkante vom Betreiber) und 0,88 (tr2-04 145,6/165). Die Abbrueche und Fehlwahlen der Befunde lagen bei
# 0,11-0,34 (20 / 41,5 / 51,9 / 59,8 min unter 175), Fehlwahlen zwischen Programmen eines Geraets bei 0,6-0,8 (sp-05 unter sp-02
# 0,67, tr2-02 unter tr2-04 0,64, wm1-03 unter wm1-01 0,72) - die faengt 0,8, eine 0,5 faengt sie nicht. Der Preis (seit 28.09.):
# ein Programm, das IMMER unter 0,8 x Unterkante endet (tr2-03), bleibt Kaltstart (Dose bis zur Oberkante, die Meldung 1a kommt
# trotzdem frueh), bis seine Nenndauer passt - die Lage sagt es (kaltstart_lauf_kurz). Die Bestaetigung (+-20 %) ist entfallen.
# Der Nachtrag E2 schreibt seine 13 Zeilen an dieser Pruefung vorbei (belegte Laeufe, Betreiberfreigabe): tr2-03 ist mit dem
# Nachtrag gemessen, ohne ihn erst mit einer Nenndauer, die zu 62,8 min passt.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich, ergaenzt den Block darueber):
#   - ein verkuerzter Lauf ueber 0,8 x Unterkante (Abbruch im letzten Fuenftel; ein Neustart spaet in einer Ruhe - Spuelmaschine
#     27.09.: 49,25 statt 57,79 min, 0,82) macht sein Programm gemessen, seine Pausenliste kennt nur, was davor lag. Eine Pause
#     dahinter, die nie beobachtet wurde und T uebersteigt, schneidet - dieselbe Klasse wie die ungemessene Pause oben.
#   - (seit 28.09. abgedeckt, Dateiende) zwei gleich kurze Laeufe bestaetigten einander.
#   - ohne Nenndauer (an der Anlage 8 Programme) gibt es keinen Massstab - wie am Stand davor.
#   - das fruehe Signal 1a im Kaltstart liest den kuerzesten gelernten Lauf (ende_pausenschutz_min) - ein gutgeschriebener
#     Abbruch zieht es vor, wie schon bei 6eb9a2d; geschaltet wird daraus nichts.
# ======================================================================
ENDE_BELEG_ANTEIL = 0.8     # ein Kaltstartlauf belegt sein Programm allein ab 0,8 x Nenndauer-Unterkante
# ENDE_BELEG_TOLERANZ (0,2) ist mit der Gegenprobe 28.09. entfallen: kein frueherer Lauf bestaetigt einen zu kurzen (Dateiende)
PAUSE_GRUND_HINWEIS = {"schlussphase_still": "kaltstart_schlussphase", "lauf_unbelegt": "kaltstart_lauf_kurz"}
HINWEIS_TEXTE["kaltstart_lauf_kurz"] = ("Die bisherigen Läufe dieses Programms waren deutlich kürzer als seine Nenndauer (anderes"
                                        " Programm gewählt oder abgebrochen?) - FOXplugs hält die Dose bis zur längsten Programmdauer"
                                        " (ein Gerät, das sich selbst abschaltet, meldet schon dann fertig)."
                                        " Läuft es wirklich so kurz, bitte die Nenndauer anpassen.")


def nenndauer_unterkante_min(zeile: dict[str, Any] | None, now_ts: float) -> float | None:
    """Die Nenndauer-Unterkante des GEWAEHLTEN Programms - dieselbe Zahl wie erwartete_dauer (min(von, bis), ohne von die
    Oberkante), mit der Oberkante des laufenden Laufs (sperre_nenndauer_min). Ohne Wahl oder ohne Nenndauer None. Rein."""
    programm_id = gewaehltes_programm(zeile, now_ts)
    oben = sperre_nenndauer_min(programm_id, zeile) if programm_id else None
    if oben is None or oben <= 0.0:
        return None
    unten = _number((programm_eintrag(programm_id) or {}).get("dauer_min_von"))
    return min(unten, oben) if unten is not None and unten > 0.0 else oben


def lauf_unbelegt(zeile: dict[str, Any] | None, result: dict[str, Any] | None, now_ts: float) -> bool:
    """Darf dieser gutgeschriebene Kaltstartlauf sein Programm NICHT gemessen machen? Ja, wenn er kuerzer lief als
    ENDE_BELEG_ANTEIL x die Nenndauer-Unterkante - gleich, was frueher in der Programmzeile steht (Gegenprobe 28.09., unten).
    zeile ist die Geraetezeile VOR dem Gutschrifttakt (sie traegt noch die Wahl). Ohne Nenndauer nie. Rein."""
    dauer = _number((result or {}).get("last_cycle_duration_s"))
    unten = nenndauer_unterkante_min(zeile, now_ts)
    return dauer is not None and unten is not None and dauer / 60.0 < ENDE_BELEG_ANTEIL * unten


# ======================================================================
# 28.09.2026 - GEGENPROBE ZU c00fe5a: KEIN FRUEHERER LAUF BESTAETIGT EINEN ZU KURZEN (Suchbegriff in der Suite
# "28.09. Gegenprobe Regel P"; Fixtur tests/fixtur_regel_p_gegenprobe.py).
#
# BEFUND (ERNST, am echten Schritt mit echten Lesungen nachgefahren): c00fe5a liess einen Kaltstartlauf unter 0,8 x Unterkante
# sein Programm trotzdem "gemessen" machen, wenn ein frueherer Lauf derselben Zeile auf +-20 % passte. Ein unbelegter Lauf bleibt
# aber in cycles_logged_json stehen - der ZWEITE gleichartige verkuerzte Lauf fand also immer seinen Zeugen. Gemessen: zweimal
# wm1-07 "Eco Baumwolle 60/40" (175-220) gewaehlt, gelaufen ist ein Alltagsprogramm der WM1 (Recorder 27.09., wm1-02
# "Baumwolle 60", 59,8 min; washdata 17.05.-10.08.: 5 von 24 WM1-Ladungen bei 58-65 min, 14 bei 39-47 min) - danach wurde
# die echte WM1-Eco (washdata 05.06.) in Minute 59,0 geschnitten (im Handlauf 58,0), mitten in ihrer 37,8-min-Einweichpause, und
# die naechste ebenso: dieselbe Selbstverstaerkung wie der Befund von 7203ef3, nur mit zwei Fehlwahlen statt einer. Ebenso
# zweimal Hand-Aus in derselben Pause (Gutschrift je 51,9 min): Schnitt in Minute 57,1 (Pruefstand der Gegenprobe). Die
# Bestaetigung konnte zwei VERKUERZTE Laeufe nicht von zwei ECHTEN kurzen unterscheiden - an den Lesungen gibt es keinen
# Unterschied, eine Fehlwahl ist ein vollstaendiger Lauf eines anderen Programms. Den Unterschied kennt nur der Betreiber.
#
# REGEL: ein Kaltstartlauf unter ENDE_BELEG_ANTEIL x Nenndauer-Unterkante macht sein Programm nie gemessen. Laeuft ein Programm
# wirklich so kurz (ein Sensorprogramm, dessen Katalogwert zu lang ist), sagt die Lage es (kaltstart_lauf_kurz) und der Betreiber
# passt die Nenndauer an - danach belegt der naechste Lauf. Bis dahin gilt der Kaltstart von 6eb9a2d: kein Schnitt, die Dose
# bleibt bis zur Oberkante an. Das ist die Richtung von R-VORRANG ("lieber wartet die Dose laenger").
#
# DER PREIS, gemessen an den 13 belegten Programmen des Nachtrags: nur tr2-03 (62,8 / 105) liegt unter 0,8 - der Nachtrag macht
# es trotzdem gemessen. Unter den 18 Programmen ohne Messung trifft es jedes, dessen Katalog-Unterkante ueber 1,25 x seiner
# echten Dauer liegt, bis die Nenndauer passt.
#
# WAS DAS NICHT ABDECKT: ein unbelegter Lauf bleibt im Zyklusfenster und senkt nach der ersten echten Messung den Boden F (Median
# der letzten fuenf) - die Pausenliste haelt dann jede Pause, die der belegte Lauf zeigte (zwei Fehlwahlen, dann die echte Eco:
# T = 2 x 37,8 min, das Aus kommt 75 min nach dem Ende, kein Schnitt). Eine Pause, die der belegte Lauf nicht zeigte, bleibt
# offen - die Klasse "ungemessene Pause" der Bloecke darueber. Ohne Nenndauer weiter kein Massstab.
# ======================================================================

# ======================================================================
# 28.09.2026 - WASCHEN -> TROCKNEN, STUFE 2: WUNSCH UND UMLADEN (Betreiber 28.09.2026; Bauplan
# docs/bauplan_waschen_trocknen_2026-09-27.md, Abschnitt Stufe 2; Suchbegriff in der Suite "28.09. Stufe 2").
#
# DER WUNSCH (27.09.): nach der Programmwahl an der Waschmaschine die Frage "trocknen?", bei Ja das
# Trocknerprogramm; ist die Waschmaschine fertig, kommt die Meldung, dann geht der Trockner an. Der Gleichlauf (Stufe 3)
# steht NICHT hier.
#
# BETREIBERENTSCHEIDE (verbindlich):
#   - Rueckfrage "Danach trocknen?" nach jeder Programmwahl an einer Waschmaschine, nur wenn ein freigegebener Trockner
#     existiert, vorbelegt mit der letzten Trocknerwahl, dazu [Nein] und [anderes]; unbeantwortet (60 s) = Nein. Die Karte
#     fragt; dieses Modul liefert die Felder (kette_lage) und den Dienstbefehl (trocknen / nicht_trocknen).
#   - "dann geht der Trockner an": beim ERKANNTEN Waschende bekommt der Trockner AUTOMATISCH Strom - ueber DENSELBEN Weg wie
#     seine Programmwahl heute (B2: wahl_auftrag_felder, dann der idle-Zweig mit "arm"), mit dem Programm aus dem Wunsch und
#     der Umladefrist UMLADEFRIST_MINUTEN; niemand startet -> still aus.
#   - Fertig = aus (E1) gilt weiter. Wartet eine Ladung auf den Trockner, bleibt SEINE Dose am Trocknerende an, und die
#     Umladefrist gilt fuer die naechste Ladung.
#   - Manueller Eingriff steht ueber allem, nie ein laufendes Programm abschneiden, nicht geraetespezifisch (Profile:
#     KETTE_QUELLE_PROFILE -> umladefrist_gilt), die Kachel zeigt wenig.
#
# DAS DATENMODELL (foxplugs_store.py, Dateiende). Der Wunsch steht in der Zeile der WASCHMASCHINE - eine Ladung je Maschine:
#   trocknen_programm   das Trocknerprogramm (Kennung); bleibt nach dem Ende als "zuletzt" stehen (Knopf "Danach trocknen")
#   trocknen_geraet     der Trockner (device_key), aus dem Programm aufgeloest - nie aus einem Namen
#   trocknen_status     gewuenscht (Waschende steht aus) -> nass (Waschende erkannt, wartet) -> umladen (der Trockner hat Strom
#                       fuer diese Ladung) -> leer (verbraucht oder beendet) oder verfallen (Umladefrist um, "nass seit")
#   trocknen_seit       wann gewuenscht                   trocknen_nass_seit   das ERKANNTE Waschende (Reihenfolge der Schlange)
#   trocknen_strom_um   wann der Trockner fuer sie Strom bekam (Umladefrist ab da)   trocknen_ende_um   wann sie verfiel
#   trocknen_gemeldet   die letzte Mitteilung dieser Kette (art des Ereignisses) - jede genau einmal, und was ausserhalb des
#                       Takts beendet wurde (Dienst, Programmwahl, Nachladen), raeumt der naechste Takt vom Handy
# Der Trockner fuehrt nur, fuer WELCHE Ladung seine Umladefrist (oder sein Lauf) gerade ist:
#   kette_ladung        die Waschmaschine dieser Ladung
#   kette_nachlauf_seit Umladefrist nach einem Trocknerende mit angelassener Dose (B4) - dort laeuft der Knitterschutz
#   kette_stoss_seit    Beginn einer Arbeitslesung in dieser Umladefrist, die noch ein Knitterschutz-Stoss sein kann
#   kette_hand_aus_um   wann ein MENSCH die Dose ausgeschaltet hat (Hand-Aus, Abbrechen) - Urteil 28.09. F3, Block am Dateiende
#
# DER ABLAUF:
#   B1  Dienst foxplugs_befehl: trocknen (programm = Trocknerprogramm, Kennung oder Name; ohne: das letzte dieser Maschine,
#       sonst die letzte Trocknerwahl) setzt den Wunsch, nicht_trocknen loescht ihn - KEIN Strom, kein Schaltbefehl
#       (kette_befehl_ausfuehren). Die Programmwahl an der Waschmaschine, auch jede Ein-Tipp-Wahl, und Abbrechen dort
#       loeschen einen Wunsch "gewuenscht" (kette_wahl_felder). BEGRUENDUNG: die Karte fragt nach JEDER Wahl neu, und die
#       Antwort gehoert zu dieser Wahl - ueberlebte ein alter Wunsch, hiesse "unbeantwortet = Nein" still "Ja (von vorhin)".
#       Ein Wunsch einer schon GEWASCHENEN Ladung (nass/umladen) bleibt davon unberuehrt; eine neue Ladung an derselben
#       Maschine kann dann keinen zweiten Wunsch tragen (vorige_ladung_wartet), und laeuft die Maschine wieder an (Nachladen,
#       23.09.), gilt der Wunsch fuer diesen Lauf (zurueck auf gewuenscht) - aber nur OHNE neue Programmwahl nach dem
#       Waschende (Urteil 28.09. F5: mit ihr ist der Lauf eine neue Ladung, und der Wunsch bleibt bei der gewaschenen).
#   B2  Das Waschende (kette_wm_nach_takt, im Takt der Waschmaschine): Gutschrift mit Fertigmeldung - Regel P, Kaltstart-Ende,
#       Handlauf -, im Kaltstart schon das fruehe Signal. Der Wunsch wird "nass", die Fertigmeldung traegt ihn (trocknen), und
#       der NAECHSTE Takt loest auf (kette_plan, vor der Geraeteschleife wie dryer_running, in einem EIGENEN try/except -
#       kette_vor_schleife): ist der Trockner frei (idle, freigegeben, kein Auftrag, kein Merker, und DERSELBE Weg wie seine
#       Programmwahl wuerde angenommen - kette_trockner_frei), bekommt er Wahl und Auftrag der Programmwahl (set_selected_program
#       und wahl_auftrag_felder); sein eigener Takt schaltet ein, und die Umladefrist laeuft. Sonst reiht sich die Ladung ein,
#       nach dem erkannten Waschende.
#   B3  Verbraucht ist ein Wunsch, sobald der Trockner NACH dem Ende dieser Ladung und nach dem Wunsch angelaufen ist
#       (kette_laufbeginn_nach: Laufbeginn in running, ein Handlauf mit der Arbeit einer Wiederaufnahme, oder ein schon
#       beendeter Lauf) - auch ein Handstart. Mehrere Wuensche werden zugleich verbraucht (zwei kleine Ladungen); die
#       Mitteilung sagt es, und ein Knopf "Danach trocknen" wuenscht die Ladung neu, falls sie nicht mit drin war (dann zaehlt
#       erst ein Trocknerstart NACH dem neuen Wunsch). Umladefrist um -> verfallen ("nass seit"), 60 min sichtbar.
#   B4  Trocknerende mit wartender Ladung (ladung_wartet, die Schnittstelle aus Stufe 1): kein Aus; im selben Takt beginnt die
#       Umladefrist der naechsten Ladung (kette_umladen_felder): running ohne Laufbeginn, powered_at jetzt, ihr Programm als
#       Wahl (Mindestdauer!), kette_ladung. Der Knitterschutz laeuft dabei weiter: in DIESER Umladefrist beginnt ein Lauf erst,
#       wenn die Arbeitslesung kein Stoss mehr sein kann - ueber NACHLAUF_STOSS_MAX_W oder laenger als NACHLAUF_STOSS_MAX_S
#       (kette_stoss_haelt, dieselben Grenzen wie nachlauf_ruhe) -, und dann ab ihrer ersten Lesung (kette_laufbeginn).
#       Gemessen 21.09.: Stoesse 32,6-73,7 W, laengster 40 s; Ladung 2 Trommel 92,4 W ab 14:18:58, Verdichter 476 W 51 s spaeter.
#       Steht Abbrechen an, wartet es, bis der Stoss entschieden ist (Urteil 28.09. F1, Block am Dateiende); beginnt dann ein
#       Lauf, wird nichts abgeschnitten (Betreiberentscheidung 13.09.).
#       Im Kaltstart ist das fruehe Signal das Trocknerende (die Mindestdauer haelt die Dose ohnehin); beginnt Ladung 2 darin,
#       trennt ladung_trennen_felder, und Ladung 2 bekommt hier ihr Programm.
#   B5  Aufgeloest vor der Geraeteschleife, in einem eigenen try/except: ein Fehler dort kostet die Kette EINES Takts, nie
#       den Takt der Geraete (die Vorschleife fuer dryer_running ist ungesichert - Block D vor geraet_fehler_melden).
#   B6  Mitteilungen: Ereignis foxcore_foxplugs_trocknen (device_key = die WASCHMASCHINE der Ladung; art umladen, wartet,
#       verbraucht, verfallen, beendet, zurueck), gefeuert nach dem Schreiben; die Blueprint Fertigmeldung schickt sie an beide
#       Handys mit einem tag je Kette (foxplugs_trocknen_<Dose>), nachts leise, mit [Nicht trocknen] bzw. [Danach trocknen]
#       (mobile_app_notification_action -> foxplugs_befehl). KEINE Doppelmeldung: traegt die Fertigmeldung der Waschmaschine
#       trocknen bzw. die des Trockners naechste_ladung, faellt ihre Handy-Mitteilung weg (die Ansage bleibt) - die Kette
#       meldet einen Takt spaeter mit allem, was die Fertigmeldung nicht wissen kann (Strom bis, Platz in der Schlange).
#
# MANUELLER EINGRIFF (beendet die Kette fuer DIESE Ladung): [Nicht trocknen] (der Trockner gibt seine Umladefrist zurueck -
# Abbrechen-Wunsch wie am Knopf -, oder haengt sie an die naechste wartende Ladung), Abbrechen oder Hand-Aus am Trockner in
# der Umladefrist (beendet), Abbrechen an der Waschmaschine und Hand-Aus mitten im Waschlauf (der Wunsch geht), ein Handstart
# des Trockners (verbraucht), Jetzt am Trockner (er laeuft, der Start verbraucht). Die Programmwahl am Trockner waehrend der
# Umladefrist bleibt "laeuft" (Urteil 27.09.); umgestellt wird ueber trocknen mit anderem Programm an der Waschmaschine - vor
# dem Start stellt das die Wahl des Trockners mit um, sonst lernte der Lauf in die falsche Zeile.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - Zwei Ladungen, deren Waschende beide VOR dem Trocknerstart liegen, gelten beide als verbraucht (Regel des Bauplans, zwei
#     kleine Ladungen). Kam nur eine hinein, sagt es die Mitteilung, und "Danach trocknen" reiht die zweite neu ein.
#   - Hand-Aus am Trockner in der Umladefrist beendet NUR diese Ladung - eine zweite wartet weiter, bekommt aber KEINEN Strom
#     von selbst, bis ein Mensch den Trockner wieder einschaltet (Urteil 28.09. F3, Block am Dateiende). Ob ein Hand-Aus alle
#     wartenden beenden soll, ist eine Betreiberfrage.
#   - Ein Knitterschutz-Stoss ueber NACHLAUF_STOSS_MAX_W oder laenger als NACHLAUF_STOSS_MAX_S in der Umladefrist nach dem
#     Trocknerende gilt als Laufbeginn der naechsten Ladung (gemessen hoechstens 73,7 W und 40 s).
#   - Die Kette kennt eine Ladung je Waschmaschine und einen Zieltrockner je Wunsch; mehrere Trockner gibt es heute nicht.
#   - Der Gleichlauf (Stufe 3), und die Automation "Sonne morgen" fragt nicht nach dem Trocknen (ihre Wahl loescht einen
#     Wunsch "gewuenscht" wie jede Programmwahl).
# ======================================================================
KETTE_QUELLE_PROFILE: frozenset[str] = frozenset(k for k, v in KLASSEN.items() if v["kette_quelle"])  # seit 3e aus KLASSEN; wer einen Wunsch "danach trocknen" traegt; Ziel: umladefrist_gilt
KETTE_BEFEHLE = ("trocknen", "nicht_trocknen")
EREIGNIS_FOXPLUGS_TROCKNEN = "foxcore_foxplugs_trocknen"
KETTE_STATUS = ("gewuenscht", "nass", "umladen", "verfallen")
KETTE_NASS_MAX_STUNDEN = PROGRAM_SELECTION_TTL_HOURS  # so lange wartet eine nasse Ladung hoechstens, so lange darf man nachtraeglich wuenschen
KETTE_TROCKNER_SPALTEN = ("kette_ladung", "kette_nachlauf_seit", "kette_stoss_seit")
KETTE_GRUND_TEXTE: dict[str, str] = {
    "aus": BEFEHL_GRUND_TEXTE["aus"],
    "kein_waschgeraet": "nur an einer Waschmaschine - der Wunsch gehoert zu ihrer Ladung",
    "kein_trockner": "kein freigegebener Trockner in FOXplugs",
    "vorige_ladung_wartet": "die vorige Ladung dieser Maschine wartet noch auf den Trockner - erst trocknen oder 'nicht trocknen'",
    "keine_ladung": "keine Ladung - erst ein Programm waehlen (oder die Maschine ist laenger als 12 h fertig)",
    "kein_programm": "kein Trocknerprogramm genannt, und es gibt noch keine letzte Trocknerwahl",
}
KETTE_STATUS_TEXTE: dict[str, str] = {
    "gewuenscht": "danach trocknen: {programm}",
    "nass": "fertig - wartet auf den Trockner ({programm})",
    "umladen": "ab in den Trockner ({programm})",
    "verfallen": "nass seit {nass} - der Trockner ist wieder aus",
}


def kette_quelle(profile: Any) -> bool:
    """Traegt ein Geraet dieses Profils einen Wunsch "danach trocknen"? Eine Eigenschaft des Profils (18.09.2026)."""
    return str(profile or "") in KETTE_QUELLE_PROFILE


def kette_ziel(profile: Any) -> bool:
    """Bekommt ein Geraet dieses Profils die Ladung - das Profil mit Umladefrist (umladefrist_gilt), heute dryer."""
    return umladefrist_gilt(str(profile or ""))


def kette_wunsch_leer() -> dict[str, Any]:
    """Der Wunsch ist weg - Programm und Trockner bleiben als "zuletzt", trocknen_gemeldet raeumt der naechste Takt."""
    return {"trocknen_status": None, "trocknen_seit": None, "trocknen_nass_seit": None, "trocknen_strom_um": None,
            "trocknen_ende_um": None, "trocknen_wartet_seit": None}  # Gegenprobe 28.09. zu 2823a16 (Dateiende)


def kette_trockner_leer() -> dict[str, Any]:
    return {k: None for k in KETTE_TROCKNER_SPALTEN}


def waschauftrag_lebt(zeile: dict[str, Any] | None, now_ts: float) -> bool:
    """Hat diese Maschine eine Ladung, die noch gewaschen wird oder werden soll? Lauf, Auftrag, Laden-Wartezeit, Handlauf,
    ein offener Befehl oder eine gueltige Programmwahl. Rein."""
    z = zeile or {}
    state = str(z.get("state") or "")
    if state in ("running", "armed", "scheduled"):
        return True
    if state == "calibrating_learning":
        return _number(z.get("cycle_started_at")) is not None
    if state != "idle":
        return False
    return (_number(z.get("arm_requested_at")) is not None or handlauf_laeuft(z)
            or z.get("manual_override") in ("arm", "run_now", "start") or gewaehltes_programm(z, now_ts) is not None)


def kette_ladung_da(zeile: dict[str, Any] | None, now_ts: float) -> bool:
    """Liegt eine gewaschene Ladung in der Maschine, fuer die man NACHTRAEGLICH trocknen wuenschen kann? idle ohne Auftrag, ein
    gutgeschriebenes Ende binnen KETTE_NASS_MAX_STUNDEN. Rein."""
    z = zeile or {}
    ende = _number(z.get("last_cycle_ended_at"))
    return (str(z.get("state") or "") == "idle" and not waschauftrag_lebt(z, now_ts) and ende is not None
            and 0.0 <= now_ts - ende <= KETTE_NASS_MAX_STUNDEN * 3600.0)


def kette_lauf_belegt(zeile: dict[str, Any] | None) -> bool:
    """Laeuft an dieser Maschine ein Lauf mit Beleg - running/Einlernen mit Laufbeginn, oder ein Handlauf mit Arbeit ab der
    Laufschwelle? Fuer "die Maschine laeuft wieder an" (Nachladen). Rein."""
    z = zeile or {}
    state = str(z.get("state") or "")
    if state in ("running", "calibrating_learning"):
        return _number(z.get("cycle_started_at")) is not None
    return state == "idle" and _number(z.get("handlauf_seit")) is not None and lauf_beleg_erreicht(z.get("lauf_arbeit_s"))


def kette_laufbeginn_nach(t_zeile: dict[str, Any] | None, ab_ts: Any) -> float | None:
    """B3: ist der Trockner NACH ab_ts angelaufen? Der frueheste solche Laufbeginn, sonst None. Rein.

    Ein Lauf in running (cycle_started_at - in der Umladefrist nach einem Trocknerende schon stossfest, kette_stoss_haelt), ein
    Handlauf mit der Arbeit einer WIEDERAUFNAHME (LAUF_WIEDER_SEKUNDEN: ein Knitterschutz-Stoss erreicht sie nie, 40 s gegen
    120 s; der Merker allein beginnt schon beim Drehschalter) oder ein schon beendeter Lauf (last_cycle_started_at).
    """
    z = t_zeile or {}
    ab = _number(ab_ts)
    if ab is None:
        return None
    state = str(z.get("state") or "")
    kandidaten = [_number(z.get("last_cycle_started_at"))]
    if state in ("running", "calibrating_learning"):
        kandidaten.append(_number(z.get("cycle_started_at")))
    if state == "idle" and lauf_wiederaufnahme_erreicht(z.get("lauf_arbeit_s")):
        kandidaten.append(_number(z.get("handlauf_seit")))
    treffer = [k for k in kandidaten if k is not None and k >= ab]
    return min(treffer) if treffer else None


def kette_stoss_haelt(stored: dict[str, Any] | None, power_w: Any, now_ts: float) -> bool:
    """B4: haelt diese Arbeitslesung den Laufbeginn noch zurueck - kann sie in der Umladefrist nach einem Trocknerende noch ein
    Knitterschutz-Stoss sein (bis NACHLAUF_STOSS_MAX_W, bis NACHLAUF_STOSS_MAX_S seit kette_stoss_seit)? Nie ausserhalb dieser
    Umladefrist. AUCH bei anstehendem Abbrechen (Urteil 28.09. F1): dann wartet Abbrechen auf die Entscheidung
    (kette_abbrechen_wartet) - bis e9969ea machte der Wunsch den Stoss zum Laufbeginn, und Abbrechen schnitt danach nichts mehr
    ab (die Dose blieb bei leerer Trommel bis zur Mindestdauer an). Rein; die Schwelle prueft der running-Zweig davor."""
    z = stored or {}
    if _number(z.get("kette_nachlauf_seit")) is None:
        return False
    w = _number(power_w)
    if w is None or w > NACHLAUF_STOSS_MAX_W:
        return False
    seit = _number(z.get("kette_stoss_seit"))
    return seit is None or now_ts - seit <= NACHLAUF_STOSS_MAX_S


def kette_laufbeginn(stored: dict[str, Any] | None, now_ts: float) -> float:
    """B4: der Laufbeginn, wenn der running-Zweig ihn JETZT feststellt - in der Umladefrist nach einem Trocknerende die erste
    Lesung der Arbeit (kette_stoss_seit), sonst dieser Takt wie davor. Rein."""
    z = stored or {}
    seit = _number(z.get("kette_stoss_seit"))
    if _number(z.get("kette_nachlauf_seit")) is not None and seit is not None and seit <= now_ts:
        return seit
    return now_ts


def _kette_nach(z: dict[str, Any], r: dict[str, Any]) -> dict[str, Any]:
    return {**z, **{k: v for k, v in r.items() if not k.startswith("_")}}


def kette_paket_wunsch(zeile: dict[str, Any] | None) -> dict[str, Any]:
    """Der Wunsch fuer die Pakete der Mitteilungen (Fertigmeldung: trocknen)."""
    z = zeile or {}
    pid, tk = z.get("trocknen_programm"), z.get("trocknen_geraet")
    return {"programm_id": pid, "programm_name": programm_name_fuer(str(tk or ""), pid), "trockner_key": tk}


def kette_umladen_felder(ladung: dict[str, Any], now_ts: float, profile: str = "dryer") -> dict[str, Any]:
    """B4: die Felder, mit denen am Trocknerende die Umladefrist der naechsten Ladung beginnt - wie der idle-Zweig nach "arm"
    (running, powered_at, armed_at, kein Fehlstart), die Dose ist schon an; dazu ihr Programm als Wahl und der Merker. Die
    Betriebsart setzt befehl_felder wie bei der Trocknerwahl (B2 = "jetzt") - die EINE Stelle dafuer (Riegel 23.09. B). Rein."""
    pid = ladung["programm_id"]
    auftrag = {k: v for k, v in befehl_felder("jetzt", {"state": "idle"}, {"profile": profile}).items() if k != "manual_override"}
    return {"state": "running", "powered_at": now_ts, "armed_at": now_ts, "cycle_started_at": None, "below_baseline_since": None,
            "scheduled_start_utc": None, "scheduled_end_utc": None, "manual_override": None, "arm_requested_at": None,
            **auftrag, "failed_start_count": 0, "last_failed_start_at": None,
            "selected_program_id": pid, "selected_program_at": now_ts, "last_selected_program_id": pid,
            "umladefrist_aus_at": None, "ende_gemeldet_um": None, "handlauf_seit": None, "handlauf_ruhe_seit": None,
            "lauf_arbeit_s": None, "lauf_arbeit_at": None, "lauf_gutschrift_bis": None,
            "kette_ladung": ladung["wm"], "kette_nachlauf_seit": now_ts, "kette_stoss_seit": None}


def kette_wm_nach_takt(
    z: dict[str, Any], r: dict[str, Any], switch_confirmed_off: bool, now_ts: float
) -> dict[str, Any]:
    """B2/B1: was der Takt einer WASCHMASCHINE am Wunsch aendert - nur geaenderte Felder. Haengt trocknen an das Paket der
    Fertigmeldung bzw. des fruehen Signals (dort, wo das Waschende erkannt ist)."""
    status = z.get("trocknen_status")
    if status not in ("gewuenscht", "nass", "umladen"):
        return {}
    nach = _kette_nach(z, r)
    frueh = r.get("_ende_erkannt") if isinstance(r.get("_ende_erkannt"), dict) else None
    fertig = r.get("_fertig") if isinstance(r.get("_fertig"), dict) else None
    if status == "gewuenscht":
        ende, paket = None, None
        if fertig is not None:
            ende, paket = _number(r.get("last_cycle_ended_at")) or now_ts, fertig
        elif frueh is not None and frueh.get("erkannt"):
            ende, paket = _number(r.get("ende_gemeldet_um")) or now_ts, frueh
        if paket is not None:
            paket["trocknen"] = kette_paket_wunsch(z)
            return {"trocknen_status": "nass", "trocknen_nass_seit": ende, "trocknen_wartet_seit": now_ts}  # Gegenprobe 28.09. zu 2823a16: seit wann sie wartet (Dateiende)
        if str(z.get("state") or "") == "running" and nach.get("state") == "idle" and switch_confirmed_off:
            return kette_wunsch_leer()  # Hand-Aus mitten im Waschlauf: manueller Eingriff beendet die Kette dieser Ladung
        return {}
    # nass/umladen: das fruehe Signal zurueckgenommen (Kaltstart), oder die Maschine laeuft wieder an (Nachladen) - die Ladung
    # ist wieder in der Waesche, der Wunsch gilt fuer diesen Lauf. NICHT nach einer neuen Programmwahl (Urteil 28.09. F5): dann
    # ist es eine neue Ladung, und der Wunsch bleibt bei der gewaschenen
    if (frueh is not None and frueh.get("erkannt") is False) or (kette_lauf_belegt(nach) and not kette_lauf_belegt(z)
                                                                  and not kette_neue_ladung(z)):
        return {"trocknen_status": "gewuenscht", "trocknen_nass_seit": None, "trocknen_strom_um": None, "trocknen_wartet_seit": None}
    return {}


def kette_trockner_nach_takt(
    z: dict[str, Any], r: dict[str, Any], switch_is_on: bool, power_w: Any, now_ts: float, ladung_wartet: Any = None,
    profile: str = "dryer",
) -> dict[str, Any]:
    """B4: was der Takt des TROCKNERS fuer die Kette tut - nur geaenderte Felder; haengt naechste_ladung an die Pakete."""
    raus: dict[str, Any] = {}
    lw = ladung_wartet if isinstance(ladung_wartet, dict) and ladung_wartet.get("wm") and ladung_wartet.get("programm_id") else None
    nach = _kette_nach(z, r)
    if lw is not None:
        naechste = {"device_key": lw["wm"], "name": lw.get("name") or lw["wm"], "programm_id": lw["programm_id"],
                    "programm_name": lw.get("programm_name")}
        fertig = r.get("_fertig") if isinstance(r.get("_fertig"), dict) else None
        frueh = r.get("_ende_erkannt") if isinstance(r.get("_ende_erkannt"), dict) else None
        if "last_cycle_duration_s" in r and nach.get("state") == "idle" and r.get("_dispatch") is None and switch_is_on:
            raus.update(kette_umladen_felder(lw, now_ts, profile))  # Trocknerende, kein Aus: die Umladefrist der naechsten Ladung
            if fertig is not None:
                fertig["naechste_ladung"] = naechste
        elif ("last_cycle_duration_s" in r and nach.get("state") == "running"
              and _number(nach.get("cycle_started_at")) is not None):
            raus.update(selected_program_id=lw["programm_id"], selected_program_at=now_ts,  # 1c-Trennung: Ladung 2 laeuft schon
                        last_selected_program_id=lw["programm_id"], kette_ladung=lw["wm"])
            if fertig is not None:
                fertig["naechste_ladung"] = naechste
        elif frueh is not None and frueh.get("erkannt"):
            raus["kette_ladung"] = lw["wm"]  # Kaltstart: das fruehe Signal ist das Trocknerende, die Mindestdauer haelt die Dose
            frueh["naechste_ladung"] = naechste
    nach = {**nach, **raus}
    if _number(nach.get("kette_nachlauf_seit")) is not None:
        if nach.get("state") == "running" and _number(nach.get("cycle_started_at")) is None:
            seit = None
            if switch_is_on and lauf_arbeit_lesung(nach, power_w):  # eine Arbeitslesung: der Stoss beginnt hier oder laeuft weiter
                seit = _number(z.get("kette_stoss_seit")) or now_ts
            if seit != _number(nach.get("kette_stoss_seit")):
                raus["kette_stoss_seit"] = seit
        else:
            raus.update(kette_nachlauf_seit=None, kette_stoss_seit=None)  # Lauf begonnen oder Umladefrist vorbei
    return raus


def kette_nach_takt(
    stored: dict[str, Any] | None, result: dict[str, Any], profile: str, switch_is_on: bool, switch_confirmed_off: bool,
    power_w: Any, now_ts: float, ladung_wartet: Any = None,
) -> dict[str, Any]:
    """Stufe 2 am Ende von _step_device: der Wunsch der Waschmaschine bzw. die Umladefrist des Trockners. Veraendert und gibt
    result zurueck (auch die Pakete _fertig / _ende_erkannt)."""
    z = stored or {}
    if kette_quelle(profile):
        result.update(kette_wm_nach_takt(z, result, switch_confirmed_off, now_ts))
    elif kette_ziel(profile):
        result.update(kette_trockner_nach_takt(z, result, switch_is_on, power_w, now_ts, ladung_wartet, profile))
    return result


def kette_trockner_frei(
    t: dict[str, Any] | None, geraet: dict[str, Any], programm_id: Any, freigegeben: bool, sperre_aktiv: bool,
    lesung: Any, now_ts: float,
) -> dict[str, Any] | None:
    """B2: der Auftrag der Programmwahl, wenn der Trockner JETZT fuer eine Ladung Strom bekommen darf - sonst None. Rein.

    Frei heisst: freigegeben, idle, kein Befehl, keine Laden-Wartezeit, kein Handlauf-Merker, keiner kann in diesem Takt
    beginnen (Lesung unter _arm_cutoff_threshold_w), das Programm ist waehlbar, und DERSELBE Weg wie die Programmwahl heute
    nimmt an: wahl_auftrag_felder (die Stelle beider Dienstwege) gibt "arm", und die Nachpruefung des Takts
    (_bedienschritt: dienst_befehl_grund fuer "jetzt" auf der Zeile mit dem Merker nach diesem Takt) laesst ihn stehen.
    """
    z = t or {}
    key = device_key_for(geraet) or ""
    profile = str(geraet.get("profile") or "")
    if not freigegeben or str(z.get("state") or "") != "idle" or not programm_id or not programm_waehlbar(key, programm_id):
        return None
    if z.get("manual_override") or _number(z.get("arm_requested_at")) is not None or handlauf_laeuft(z):
        return None
    an, aus, w = (tuple(lesung) + (None, None, None))[:3] if lesung else (False, False, None)
    if an and _number(w) is not None and _number(w) >= _arm_cutoff_threshold_w(_number(z.get("standby_baseline_w")) or 0.0):
        return None
    auftrag = wahl_auftrag_felder(z, geraet, now_ts, True, sperre_aktiv)
    if auftrag.get("manual_override") != "arm":
        return None
    # Die Nachpruefung des Takts: dieselbe Zeile, wie _bedienschritt sie fragt - ohne Befehl, mit der Wahl. Den Merker nach diesem
    # Takt braucht sie nicht: kein Merker steht (oben), keiner kann in diesem Takt beginnen (Lesung), und am Profil mit
    # Sofortlauf fragt "jetzt" ihn ohnehin nicht (laden_sperrgrund nimmt es aus).
    zeile = {**z, "manual_override": None, "selected_program_id": programm_id, "selected_program_at": now_ts,
             **{k: None for k in ("betriebsart", "termin_fertig_um") if k in z}}
    if dienst_befehl_grund("jetzt", befehle_erlaubt(zeile, None, geraet, now_ts, True, sperre_aktiv), zeile, now_ts) is not None:
        return None
    return auftrag


def kette_ereignis_daten(
    art: str, wm: str, zeilen: dict[str, dict[str, Any]], namen: dict[str, str], *, fristen: dict[str, float], **extra: Any
) -> dict[str, Any]:
    """Die event.data von foxcore_foxplugs_trocknen - device_key ist die WASCHMASCHINE der Ladung. Rein."""
    z = zeilen.get(wm) or {}
    tk, pid = z.get("trocknen_geraet"), z.get("trocknen_programm")
    return {"device_key": wm, "name": namen.get(wm, wm), "art": art, "programm_id": pid,
            "programm_name": programm_name_fuer(str(tk or ""), pid), "trockner_key": tk,
            "trockner_name": namen.get(str(tk)) if tk else None, "nass_seit": _als_iso(z.get("trocknen_nass_seit")),
            "frist_min": fristen.get(str(tk or ""), UMLADEFRIST_VORGABE_MIN), **extra}


def _kette_trockner_ende(t: dict[str, Any], programmzeile: dict[str, Any] | None, now_ts: float) -> str | None:
    """Wann der laufende Trockner voraussichtlich fertig ist (erwartete_dauer, dieselbe Rechnung wie seine Lage), sonst None."""
    beginn = _number(t.get("cycle_started_at"))
    if str(t.get("state") or "") != "running" or beginn is None:
        return None
    erwartet = erwartete_dauer(t, now_ts, programmzeile)["erwartet"]
    return _als_iso(beginn + erwartet * 60.0) if erwartet else None


def kette_plan(
    geraete: list[dict[str, Any]], zeilen: dict[str, dict[str, Any]], freigaben: dict[str, bool], sperren: dict[str, bool],
    lesungen: dict[str, Any], now_ts: float, aktiv: bool = True, programmzeilen: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """B2-B4 vor der Geraeteschleife: was die Kette in diesem Takt schreibt, waehlt und meldet - rein, alles aus den Zeilen.

    Rueckgabe: schreiben {key: felder}, wahlen {key: (programm_id, ts)} (set_selected_program - der Weg der Programmwahl),
    ereignisse [event.data], ladung_wartet {trockner: {wm, name, programm_id, programm_name, nass_seit}} fuer _step_device,
    lage {geraete, frage, namen} fuer kette_lage. programmzeilen {trockner: Programmzeile der Wahl} nur fuer "fertig ca.".
    """
    ordnung = [(device_key_for(g), g) for g in geraete if device_key_for(g)]
    geraet = {k: g for k, g in ordnung}
    zeilen = {k: dict(zeilen.get(k) or {}) for k, _g in ordnung}
    profil = {k: str(g.get("profile") or "") for k, g in ordnung}
    namen = {k: str(g.get("name") or k) for k, g in ordnung}
    quellen = [k for k, _g in ordnung if kette_quelle(profil[k])]
    trockner = [k for k, _g in ordnung if kette_ziel(profil[k])]
    fristen = {k: umladefrist_min(profil[k], voreinstellungen_von(geraet[k])) for k in trockner}  # Stufe 3e: je Trockner, Minuten
    schreiben: dict[str, dict[str, Any]] = {}
    wahlen: dict[str, tuple[str, float]] = {}
    ereignisse: list[dict[str, Any]] = []

    def setze(k: str, **felder: Any) -> None:
        schreiben.setdefault(k, {}).update(felder)
        zeilen[k].update(felder)

    def melde(wm: str, art: str, **extra: Any) -> None:
        ereignisse.append(kette_ereignis_daten(art, wm, zeilen, namen, fristen=fristen, **extra))

    def haelt(t: dict[str, Any], tk: str, wm: str) -> bool:  # hat der Trockner seine Umladefrist fuer diese Ladung?
        return t.get("kette_ladung") == wm and (umladen_wartet(t, profil[tk]) or (
            str(t.get("state") or "") == "running" and _number(t.get("ende_gemeldet_um")) is not None))

    schlange: dict[str, list[str]] = {tk: [] for tk in trockner}
    if aktiv:
        verbraucht: dict[tuple[str, float], list[str]] = {}
        for wm in quellen:
            z = zeilen[wm]
            st, gemeldet = z.get("trocknen_status"), z.get("trocknen_gemeldet")
            if st == "verfallen":
                if now_ts - (_number(z.get("trocknen_ende_um")) or 0.0) >= FERTIG_ANZEIGE_MINUTEN * 60.0:
                    setze(wm, **kette_wunsch_leer(), trocknen_gemeldet=None)
                continue
            if st not in ("nass", "umladen"):
                if gemeldet:  # ausserhalb beendet (Dienst, Programmwahl, Abbrechen) oder zurueck (Nachladen): vom Handy raeumen
                    melde(wm, "zurueck" if st == "gewuenscht" else "beendet")
                    setze(wm, trocknen_gemeldet=None)
                if st is not None and (st != "gewuenscht" or not waschauftrag_lebt(z, now_ts)):
                    setze(wm, **kette_wunsch_leer())  # keine Ladung mehr, die gewaschen wird (Wahl verfallen, Lauf abgebrochen)
                continue
            tk = str(z.get("trocknen_geraet") or "")
            t = zeilen.get(tk) if tk in trockner else None
            nass = _number(z.get("trocknen_nass_seit")) or now_ts
            if t is not None:
                start = kette_laufbeginn_nach(t, max(nass, _number(z.get("trocknen_seit")) or nass))
                if start is not None:
                    verbraucht.setdefault((tk, start), []).append(wm)
                    continue
            if t is not None and st == "umladen":
                if haelt(t, tk, wm):
                    an = _number(t.get("powered_at"))
                    if umladen_wartet(t, profil[tk]) and an is not None and an > (_number(z.get("trocknen_strom_um")) or 0.0):
                        setze(wm, trocknen_strom_um=an)  # Urteil 28.09. F2: im Kaltstart beginnt die Umladefrist erst an der Mindestdauer
                    if now_ts - (_number(zeilen[wm].get("trocknen_strom_um")) or now_ts) <= KETTE_NASS_MAX_STUNDEN * 3600.0:
                        continue
                elif t.get("kette_ladung") == wm and str(t.get("state") or "") == "idle" and t.get("manual_override") == "arm":
                    continue  # der Takt des Trockners hat die Wahl noch nicht ausgefuehrt (Geraet gesperrt oder aus)
                aus = _number(t.get("umladefrist_aus_at"))
                if (t.get("kette_ladung") == wm and aus is not None and aus >= (_number(z.get("trocknen_strom_um")) or 0.0)
                        or haelt(t, tk, wm)):
                    melde(wm, "verfallen")
                    setze(wm, trocknen_status="verfallen", trocknen_ende_um=now_ts, trocknen_gemeldet="verfallen")
                else:
                    melde(wm, "beendet")  # Hand-Aus oder Abbrechen am Trockner in der Umladefrist
                    setze(wm, **kette_wunsch_leer(), trocknen_gemeldet=None)
                if t.get("kette_ladung") == wm:
                    setze(tk, **kette_trockner_leer())
                continue
            if t is not None and haelt(t, tk, wm):  # B4 (oder Kaltstart-Ende): der Trockner hat sie im eigenen Takt uebernommen
                umladen = umladen_wartet(t, profil[tk])
                strom_um = _number(t.get("powered_at")) if umladen else now_ts
                setze(wm, trocknen_status="umladen", trocknen_strom_um=strom_um or now_ts, trocknen_gemeldet="umladen")
                melde(wm, "umladen", anlass="trocknerende", strom_bis=_als_iso((strom_um or now_ts) + fristen[tk] * 60.0) if umladen else None)
                continue
            if now_ts - nass > KETTE_NASS_MAX_STUNDEN * 3600.0:
                melde(wm, "verfallen")
                setze(wm, trocknen_status="verfallen", trocknen_ende_um=now_ts, trocknen_gemeldet="verfallen")
                continue
            if tk in schlange:
                schlange[tk].append(wm)
        for (tk, start), wms in verbraucht.items():
            for wm in wms:
                war_dran = zeilen[tk].get("kette_ladung") == wm or zeilen[wm].get("trocknen_status") == "umladen"
                melde(wm, "verbraucht", war_dran=war_dran, trockner_start=_als_iso(start),
                      mit=[namen[w] for w in wms if w != wm])
                setze(wm, **kette_wunsch_leer(), trocknen_gemeldet=None)
            if zeilen[tk].get("kette_ladung") in wms:
                setze(tk, kette_ladung=None)
        for tk in trockner:
            schlange[tk].sort(key=lambda w: (_number(zeilen[w].get("trocknen_nass_seit")) or 0.0, w))
            t, x = zeilen[tk], zeilen[tk].get("kette_ladung")
            if x and not (zeilen.get(x, {}).get("trocknen_status") in ("nass", "umladen")
                          and zeilen.get(x, {}).get("trocknen_geraet") == tk):
                # verwaist: der Wunsch ist weg ([Nicht trocknen], Nachladen, zurueckgenommen) - umhaengen oder zurueckgeben
                if umladen_wartet(t, profil[tk]) and schlange[tk] and programm_waehlbar(tk, zeilen[schlange[tk][0]].get("trocknen_programm")):
                    y = schlange[tk].pop(0)
                    pid = str(zeilen[y].get("trocknen_programm"))
                    wahlen[tk] = (pid, now_ts)
                    zeilen[tk].update(selected_program_id=pid, selected_program_at=now_ts, last_selected_program_id=pid)
                    setze(tk, kette_ladung=y, powered_at=now_ts)
                    setze(y, trocknen_status="umladen", trocknen_strom_um=now_ts, trocknen_gemeldet="umladen")
                    melde(y, "umladen", anlass="waschende", strom_bis=_als_iso(now_ts + fristen[tk] * 60.0))
                elif umladen_wartet(t, profil[tk]):
                    setze(tk, manual_override=ABBRECHEN_WUNSCH, kette_ladung=None)  # wie Abbrechen am Knopf (Urteil 2); der Stossschutz
                    # (kette_nachlauf_seit, kette_stoss_seit) BLEIBT - der Knitterschutz laeuft weiter (Urteil 28.09. F1)
                else:
                    setze(tk, **kette_trockner_leer())
            belegt = bool(zeilen[tk].get("kette_ladung")) or any(
                zeilen[w].get("trocknen_status") == "umladen" and zeilen[w].get("trocknen_geraet") == tk for w in quellen)
            hand_aus = _number(zeilen[tk].get("kette_hand_aus_um"))  # Urteil 28.09. F3: nach Hand-Aus/Abbrechen nur neue Ladungen
            frei_fuer = [w for w in schlange[tk] if hand_aus is None or kette_wartet_seit(zeilen[w], now_ts) > hand_aus]  # Gegenprobe 28.09. zu 2823a16: seit wann sie WARTET, nicht das Waschende (Dateiende)
            if frei_fuer and not belegt:
                y = frei_fuer[0]
                pid = zeilen[y].get("trocknen_programm")
                auftrag = kette_trockner_frei(zeilen[tk], geraet[tk], pid, bool(freigaben.get(tk)), bool(sperren.get(tk)),
                                              lesungen.get(tk), now_ts)
                if auftrag is not None:
                    schlange[tk].remove(y)
                    wahlen[tk] = (str(pid), now_ts)
                    zeilen[tk].update(selected_program_id=pid, selected_program_at=now_ts, last_selected_program_id=pid)
                    setze(tk, **auftrag, kette_ladung=y, kette_nachlauf_seit=None, kette_stoss_seit=None)
                    setze(y, trocknen_status="umladen", trocknen_strom_um=now_ts, trocknen_gemeldet="umladen")
                    melde(y, "umladen", anlass="waschende", strom_bis=_als_iso(now_ts + fristen[tk] * 60.0))
            ende = _kette_trockner_ende(zeilen[tk], (programmzeilen or {}).get(tk), now_ts)
            for platz, w in enumerate(schlange[tk], 1):
                if zeilen[w].get("trocknen_gemeldet") != "wartet":
                    melde(w, "wartet", platz=platz, trockner_ende=ende)
                    setze(w, trocknen_gemeldet="wartet")
    ladung_wartet: dict[str, dict[str, Any]] = {}
    lage_geraete: dict[str, dict[str, Any]] = {}
    for tk in trockner:
        wartend = sorted((w for w in quellen if zeilen[w].get("trocknen_geraet") == tk
                          and zeilen[w].get("trocknen_status") in ("nass", "umladen")),
                         key=lambda w: (zeilen[w].get("trocknen_status") != "umladen",
                                        _number(zeilen[w].get("trocknen_nass_seit")) or 0.0, w))
        lage_geraete[tk] = {"ladungen": [{
            "device_key": w, "name": namen[w], "programm_id": zeilen[w].get("trocknen_programm"),
            "programm_name": programm_name_fuer(tk, zeilen[w].get("trocknen_programm")),
            "status": zeilen[w].get("trocknen_status"), "nass_seit": _als_iso(zeilen[w].get("trocknen_nass_seit")),
            "strom_bis": (_als_iso((_number(zeilen[w].get("trocknen_strom_um")) or 0.0) + fristen[tk] * 60.0)
                          if zeilen[w].get("trocknen_status") == "umladen" and _number(zeilen[w].get("trocknen_strom_um")) else None),
        } for w in wartend]}
        nass = [w for w in wartend if zeilen[w].get("trocknen_status") == "nass"]
        for platz, w in enumerate(nass, 1):
            lage_geraete[w] = {"platz": platz}
        # Urteil 28.09. F2: im Kaltstart hat der Trockner die Ladung am fruehen Signal schon (umladen), laeuft aber bis zur
        # Mindestdauer weiter - sie wartet weiter auf sein Ende (sonst dort das Aus vor dem Umladen und keine 1c-Trennung)
        vor = [w for w in wartend if zeilen[w].get("trocknen_status") == "umladen" and haelt(zeilen[tk], tk, w)
               and not umladen_wartet(zeilen[tk], profil[tk])]
        if (vor or nass) and aktiv:
            y = (vor + nass)[0]
            ladung_wartet[tk] = {"wm": y, "name": namen[y], "programm_id": zeilen[y].get("trocknen_programm"),
                                 "programm_name": programm_name_fuer(tk, zeilen[y].get("trocknen_programm")),
                                 "nass_seit": _number(zeilen[y].get("trocknen_nass_seit"))}
    frage = None
    for tk in trockner:
        if freigaben.get(tk) and aktiv:
            letzte = zeilen[tk].get("last_selected_program_id")
            frage = {"device_key": tk, "name": namen[tk],
                     "vorschlag": ({"programm_id": letzte, "programm_name": programm_name_fuer(tk, letzte)}
                                   if letzte and programm_waehlbar(tk, letzte) else None),
                     "programme": [{"id": e["id"], "name": e["name"]} for e in programmliste(tk) if not e["ausgeblendet"]]}
            break
    return {"schreiben": schreiben, "wahlen": wahlen, "ereignisse": ereignisse, "ladung_wartet": ladung_wartet,
            "lage": {"geraete": lage_geraete, "frage": frage, "namen": namen, "fristen": fristen}}


def kette_ereignis_melden(hass: Any, daten: dict[str, Any]) -> bool:
    """foxcore_foxplugs_trocknen auf den Bus - ein geplatzter Listener nimmt den Takt nicht mit (Bauform ende_erkannt_melden)."""
    try:
        hass.bus.fire(EREIGNIS_FOXPLUGS_TROCKNEN, daten)
    except Exception:  # noqa: BLE001 - genau der Sinn dieser Funktion
        _LOGGER.exception("FOXplugs: die Kettenmeldung %s fuer %s konnte nicht gefeuert werden", daten.get("art"), daten.get("device_key"))
        return False
    _LOGGER.info("FOXplugs: Trocknen %s - %s (%s)", daten.get("art"), daten.get("name"), daten.get("programm_name") or daten.get("programm_id"))
    return True


def kette_vor_schleife(besitzer: Any, store: Any, devices: list[dict[str, Any]], now: datetime, aktiv: bool, sonne: Any = None) -> dict[str, Any]:
    """B5: die Kette vor der Geraeteschleife - lesen, kette_plan, schreiben, melden - in einem EIGENEN try/except.

    Gibt den Zusammenhang fuer die Schleife zurueck (ladung_wartet, lage); nach einem Fehler einen leeren, und der Takt der
    Geraete laeuft ungestoert (ohne Kette in diesem Takt). Den Traceback hoechstens alle GERAET_FEHLER_TRACEBACK_S.
    """
    leer: dict[str, Any] = {"ladung_wartet": {}, "lage": None}
    try:
        now_ts = now.timestamp()
        hass = besitzer._hass
        kette = [d for d in devices if device_key_for(d) and (kette_quelle(d.get("profile")) or kette_ziel(d.get("profile")))]
        if not any(kette_quelle(d.get("profile")) for d in kette) or not any(kette_ziel(d.get("profile")) for d in kette):
            return leer
        zeilen = {device_key_for(d): store.get_device_state(device_key_for(d)) or {} for d in kette}  # nur die Geraete der Kette
        freigaben, sperren, lesungen, programmzeilen = {}, {}, {}, {}
        for d in kette:
            k = device_key_for(d)
            if not kette_ziel(d.get("profile")):
                continue
            freigaben[k], sperren[k] = store.get_device_enabled(k), store.get_sperre_aktiv(k)
            schalter = hass.states.get(str(d.get("switch_entity_id") or ""))
            lesungen[k] = (schalter is not None and schalter.state == "on", schalter is not None and schalter.state == "off",
                           _first_number(hass, str(d.get("power_entity_id") or "")))
            pid = gewaehltes_programm(zeilen.get(k), now_ts)
            programmzeilen[k] = store.get_program_state(k, pid) if pid else None
        plan = gleichlauf_nach_kette(besitzer, store, kette, zeilen, now, aktiv, sonne, kette_plan(kette, zeilen, freigaben, sperren, lesungen, now_ts, aktiv, programmzeilen))  # Stufe 3 29.09.2026: der Gleichlauf nach der Kette, mit EIGENEM try/except (Dateiende)
        for k, (pid, zeit) in plan["wahlen"].items():
            store.set_selected_program(k, pid, zeit)
        for k, felder in plan["schreiben"].items():
            store.set_device_state(k, **felder)
        for daten in plan["ereignisse"]:
            kette_ereignis_melden(hass, daten)
        return {"ladung_wartet": plan["ladung_wartet"], "lage": plan["lage"]}
    except Exception as fehler:  # noqa: BLE001 - B5: die Kette darf den Takt der Geraete nie mitnehmen
        geraet_fehler_melden(besitzer, {"switch_entity_id": "kette"}, now.timestamp(), fehler)
        return leer


def kette_trocknen_grund(
    zeile: dict[str, Any] | None, geraet: dict[str, Any], aktiv: bool, trockner: Any, now_ts: float
) -> str | None:
    """Warum "trocknen" gerade abgelehnt wird, oder None - EINE Regel fuer Dienst und Lage. trockner: der Zieltrockner
    (freigegeben), sonst None. Rein."""
    z = zeile or {}
    if not kette_quelle(geraet.get("profile")):
        return "kein_waschgeraet"
    if not aktiv or str(z.get("state") or "") == "disabled":
        return "aus"
    if not trockner:
        return "kein_trockner"
    st = z.get("trocknen_status")
    lebt = waschauftrag_lebt(z, now_ts)
    if st in ("nass", "umladen") and lebt:
        return "vorige_ladung_wartet"
    if st in ("gewuenscht", "nass", "umladen") or lebt or kette_ladung_da(z, now_ts):
        return None
    return "keine_ladung"


def kette_lage(
    state: str, zeile: dict[str, Any] | None, device: dict[str, Any], kette: Any, now_ts: float, aktiv: bool = True
) -> dict[str, Any]:
    """Die Lage-Felder der Kette (K1, fuer die Karte - sie rechnet nichts). Jeder Schluessel steht immer da. Rein."""
    raus: dict[str, Any] = {"trocknen": None, "trocknen_frage": False, "trocknen_grund": None, "trocknen_vorschlag": None,
                            "trocknen_programme": [], "trocknen_trockner": None, "ladungen": [], "umladen_bis": None,
                            "umladen_fuer": None}
    z = {**(zeile or {}), "state": state}
    profile = str(device.get("profile") or "")
    key = device_key_for(device) or ""
    ctx = kette if isinstance(kette, dict) else {}
    geraete = ctx.get("geraete") or {}
    namen = ctx.get("namen") or {}
    if kette_quelle(profile):
        frage = ctx.get("frage")
        st = z.get("trocknen_status")
        grund = kette_trocknen_grund(z, device, aktiv, frage, now_ts)
        if st in KETTE_STATUS:
            tk, pid = z.get("trocknen_geraet"), z.get("trocknen_programm")
            name = programm_name_fuer(str(tk or ""), pid) or pid
            strom_um = _number(z.get("trocknen_strom_um"))
            strom_bis = strom_um + float((ctx.get("fristen") or {}).get(str(tk or ""), UMLADEFRIST_VORGABE_MIN)) * 60.0 if st == "umladen" and strom_um is not None else None
            nass = _number(z.get("trocknen_nass_seit"))
            text = KETTE_STATUS_TEXTE[st].format(programm=name, nass=(dt_util.as_local(datetime.fromtimestamp(
                nass, tz=timezone.utc)).strftime("%H:%M") if nass is not None else "?"))
            if strom_bis is not None:
                text += " - Strom bis " + dt_util.as_local(datetime.fromtimestamp(strom_bis, tz=timezone.utc)).strftime("%H:%M")
            raus["trocknen"] = {"programm_id": pid, "programm_name": name, "status": st, "status_text": text, "trockner_key": tk,
                                "trockner_name": namen.get(str(tk)) if tk else None, "gesetzt_um": _als_iso(z.get("trocknen_seit")),
                                "nass_seit": _als_iso(nass), "strom_bis": _als_iso(strom_bis),
                                "platz": (geraete.get(key) or {}).get("platz") if st == "nass" else None}
        raus["trocknen_grund"] = grund
        raus["trocknen_frage"] = grund is None and st in (None, "verfallen") and waschauftrag_lebt(z, now_ts)
        if frage:
            raus.update(trocknen_trockner={"device_key": frage["device_key"], "name": frage["name"]},
                        trocknen_vorschlag=frage.get("vorschlag"), trocknen_programme=list(frage.get("programme") or []))
    elif kette_ziel(profile):
        raus["ladungen"] = list((geraete.get(key) or {}).get("ladungen") or [])
        if umladen_wartet(z, profile):
            raus["umladen_bis"] = _als_iso((_number(z.get("powered_at")) or now_ts) + umladefrist_min(profile, voreinstellungen_von(device)) * 60.0)
        x = z.get("kette_ladung")
        if x:
            raus["umladen_fuer"] = {"device_key": x, "name": namen.get(str(x), str(x))}
    return raus


def kette_wahl_felder(
    stored: dict[str, Any] | None, geraet: dict[str, Any], befehl: str, programm_id: Any, wahl_loeschen: bool
) -> dict[str, Any]:
    """B1 im Dienst foxplugs_befehl: eine Programmwahl (auch Ein-Tipp oder Loeschen) oder Abbrechen an der Waschmaschine loescht
    einen Wunsch "gewuenscht" - die Karte fragt nach der Wahl neu, unbeantwortet = Nein. Sonst {}. Rein."""
    z = stored or {}
    if not kette_quelle(geraet.get("profile")) or z.get("trocknen_status") != "gewuenscht":
        return {}
    if befehl == "abbrechen" or programm_id is not None or wahl_loeschen:
        return kette_wunsch_leer()
    return {}


def kette_programm_aufloesen(
    zeile: dict[str, Any] | None, trockner: list[dict[str, Any]], programm: str, trockner_zeilen: dict[str, dict[str, Any]]
) -> tuple[str | None, str | None, str | None]:
    """(Trockner, Programmkennung, Fehlertext) fuer "trocknen". Mit programm: der erste freigegebene Trockner, der es kennt
    (programm_id_fuer: Kennung oder Name). Ohne: der Trockner des letzten Wunsches (sonst der erste), sein letztes Programm
    dieser Maschine, sonst seine letzte Wahl. Rein bis auf die Laufzeitliste."""
    z = zeile or {}
    schluessel = [k for k in (device_key_for(g) for g in trockner) if k]
    if programm:
        for tk in schluessel:
            pid = programm_id_fuer(tk, programm)
            if pid:
                if not programm_waehlbar(tk, pid):
                    return None, None, f"'{programm}' ist fuer {tk} ausgeblendet - erst in der FOXplugs-Programmpflege wieder einblenden"
                return tk, pid, None
        gueltig = [n for tk in schluessel for n in programme_namen(tk, nur_waehlbare=True)]
        return None, None, (f"'{programm}' ist kein Programm eines freigegebenen Trockners. Gueltig: "
                            + (", ".join(gueltig) if gueltig else "(keins)"))
    if not schluessel:
        return None, None, None
    tk = z.get("trocknen_geraet") if z.get("trocknen_geraet") in schluessel else schluessel[0]
    for pid in (z.get("trocknen_programm") if tk == z.get("trocknen_geraet") else None,
                (trockner_zeilen.get(tk) or {}).get("last_selected_program_id")):
        if pid and programm_waehlbar(tk, pid):
            return tk, str(pid), None
    return tk, None, None


def kette_befehl_ausfuehren(
    store: Any, geraete: list[dict[str, Any]], aktiv: bool, device_key: str, befehl: str, programm: str, now_ts: float
) -> tuple[str, str | None, str | None]:
    """B1: der Dienstbefehl trocknen / nicht_trocknen - unter _STATE_LOCK aufzurufen. Schreibt nur den Wunsch (und vor dem
    Trocknerstart die umgestellte Wahl des Trockners), NIE einen Schaltbefehl.

    Rueckgabe (ergebnis, grund, text): angenommen | unveraendert | abgelehnt (grund, KETTE_GRUND_TEXTE) | fehler (text).
    """
    geraet = next((g for g in geraete if device_key_for(g) == device_key), None)
    if geraet is None:
        return "fehler", None, f"'{device_key}' ist kein FOXplugs-Geraet - Schreibweise pruefen"
    if befehl not in KETTE_BEFEHLE:
        return "fehler", None, f"'{befehl}' ist kein Befehl der Kette"
    zeile = store.get_device_state(device_key)
    if zeile is None:
        return "fehler", None, f"fuer '{device_key}' gibt es noch keine Geraetezeile - erst einen FOXplugs-Takt abwarten"
    programmliste_laden(store)
    st = zeile.get("trocknen_status")
    if befehl == "nicht_trocknen":
        if programm:
            return "fehler", None, "nicht_trocknen nimmt kein Programm"
        if not kette_quelle(geraet.get("profile")):
            return "abgelehnt", "kein_waschgeraet", None
        if st not in KETTE_STATUS:
            return "unveraendert", None, None
        store.set_device_state(device_key, **kette_wunsch_leer())
        return "angenommen", None, None
    if not kette_quelle(geraet.get("profile")):
        return "abgelehnt", "kein_waschgeraet", None
    trockner = [g for g in geraete if kette_ziel(g.get("profile")) and device_key_for(g)
                and store.get_device_enabled(device_key_for(g))]
    if not trockner:
        return "abgelehnt", "kein_trockner", None
    trockner_zeilen = {device_key_for(g): store.get_device_state(device_key_for(g)) or {} for g in trockner}
    tk, pid, fehler = kette_programm_aufloesen(zeile, trockner, programm, trockner_zeilen)
    if fehler:
        return "fehler", None, fehler
    grund = kette_trocknen_grund(zeile, geraet, aktiv and store.get_device_enabled(device_key), tk, now_ts)
    if grund is None and pid is None:
        grund = "kein_programm"
    if grund is not None:
        return "abgelehnt", grund, None
    if st in ("gewuenscht", "nass", "umladen"):
        if pid == zeile.get("trocknen_programm") and tk == zeile.get("trocknen_geraet"):
            return "unveraendert", None, None
        felder: dict[str, Any] = {"trocknen_programm": pid, "trocknen_geraet": tk}
        if st == "umladen":
            t = trockner_zeilen.get(str(tk)) or {}
            tprofil = next((str(g.get("profile") or "") for g in trockner if device_key_for(g) == tk), "")
            if tk == zeile.get("trocknen_geraet") and t.get("kette_ladung") == device_key and umladen_wartet(t, tprofil):
                store.set_selected_program(tk, pid, now_ts)  # vor dem Start umstellen - sonst lernte der Lauf in die falsche Zeile
            else:
                felder.update(trocknen_status="nass", trocknen_strom_um=None)  # anderer Trockner: der alte gibt die Frist zurueck
        store.set_device_state(device_key, **felder)
        return "angenommen", None, None
    lebt = waschauftrag_lebt(zeile, now_ts)
    store.set_device_state(device_key, trocknen_programm=pid, trocknen_geraet=tk, trocknen_seit=now_ts,
                           trocknen_status="gewuenscht" if lebt else "nass",
                           trocknen_nass_seit=None if lebt else _number(zeile.get("last_cycle_ended_at")),
                           trocknen_strom_um=None, trocknen_ende_um=None, trocknen_wartet_seit=None if lebt else now_ts)  # Gegenprobe 28.09. zu 2823a16 (Dateiende)
    return "angenommen", None, None


# ======================================================================
# 28.09.2026 - URTEIL UEBER STUFE 2 (drei Pruefberichte zu 450fcda/1f84f2a/e9969ea; Suchbegriff in der Suite
# "28.09. Urteil Stufe 2"). Jeder ERNST-Befund am ECHTEN Takt mit echten Lesungen nachgefahren, vorher rot, repariert an der
# Stelle, an der entschieden wird:
#
# F1  ABBRECHEN UND [NICHT TROCKNEN] IM KNITTERSCHUTZ (B4). kette_stoss_haelt nahm den Stossschutz weg, sobald Abbrechen anstand -
#     die Stosslesung (21.09. 14:09:21, 43,7 W) wurde zum Laufbeginn, und umladen_abbrechen_nach_takt sah "Lauf begonnen": kein
#     Aus, die Dose blieb bei leerer Trommel bis 16:25:34 an (Regel-P-Boden), WM1 galt als "verbraucht". [Nicht trocknen] kam
#     denselben Weg, weil der verwaist-Zweig mit dem Abbrechen-Wunsch auch kette_nachlauf_seit leerte. REGEL: ein moeglicher
#     Stoss bleibt auch bei anstehendem Abbrechen ein Stoss; Abbrechen WARTET, bis er entschieden ist (kette_abbrechen_wartet,
#     hoechstens NACHLAUF_STOSS_MAX_S): endet er, geht die Dose aus; wird er ein Lauf (ueber NACHLAUF_STOSS_MAX_W oder laenger),
#     beginnt der Lauf ab seiner ersten Lesung und nichts wird abgeschnitten (13.09.). Der verwaist-Zweig leert nur kette_ladung
#     - der Knitterschutz gehoert zum Trockner, nicht zur Ladung. GEMESSEN: Aus 14:09:38 statt 16:25:34; ein echter Start unter
#     Abbrechen (Trommel 14:18:58) laeuft 167,4 min weiter.
#
# F4  DAS ENDE DER UMLADEFRIST SCHNEIDET KEINEN START AB. Der Stossschutz hielt den Laufbeginn bis zu 60 s zurueck, der
#     Anlaufwaechter zaehlte weiter ab powered_at - eine Trommel in den letzten ~51 s der Frist nach einem Trocknerende wurde
#     geschnitten (21.09.: Trommel 92 W, Verdichter 51 s spaeter). REGEL: solange der running-Zweig einen Laufbeginn als Stoss
#     zurueckhaelt (kette_stoss_zurueckgehalten, DIESELBE Bedingung), loest das Fristende kein Aus aus. Ein echter
#     Knitterschutz-Stoss genau am Fristende verschiebt das Aus um hoechstens NACHLAUF_STOSS_MAX_S.
#
# F2  KALTSTART DES TROCKNERS MIT WARTENDER LADUNG. Das fruehe Signal ist dort das Trocknerende; die Ladung wurde "umladen", und
#     ladung_wartet galt nur fuer "nass" - an der Mindestdauer kam das Aus vor dem Umladen, danach "beendet"; eine zweite Ladung
#     in der Mindestdauer wurde nicht getrennt (EIN Lauf von 322 min unter tr2-02); zwei wartende vertauschten die Reihenfolge.
#     REGEL: die "umladen"-Ladung, fuer die der Trockner NOCH LAEUFT (haelt, nicht umladen_wartet), bleibt ladung_wartet und geht
#     jeder nassen vor. Und die Lage nennt ihr "Strom bis" ab dem Beginn der Frist (powered_at an der Mindestdauer), nicht ab dem
#     fruehen Signal - dieselbe Uhrzeit wie am Trockner.
#
# F3  EIN MENSCH SCHALTET DEN TROCKNER AUS - DIE KETTE SCHALTET IHN NICHT WIEDER EIN. Hand-Aus oder Abbrechen am Trockner mit
#     wartender Ladung: kette_trockner_frei sah eine freie Dose, und der naechste Takt schaltete ein - 2 s nach einem Hand-Aus
#     mitten im Lauf, 20 s nach Abbrechen (Relais aus, an). Gegen "manueller Eingriff steht ueber allem". REGEL: der Takt des
#     Trockners stempelt kette_hand_aus_um, wenn ein Mensch die Dose ausschaltet (kette_hand_aus: Dose AUS ohne eigenes Schalten
#     aus running oder einem Handlauf, oder Abbrechen ausgefuehrt - am ENDE des Bedienschritts, nach abbrechen_nach_takt:
#     kette_hand_aus_nach_takt); eine Ladung, die davor schon wartete, bekommt dann keinen Strom
#     von selbst - sie bleibt "nass" in der Schlange. Der Stempel faellt, sobald die Dose wieder AN ist (Hand-Ein, Programmwahl,
#     Jetzt): dann uebernimmt die Kette wie immer (Umladefrist fuer die erste wartende). Eine Ladung, die NACH dem Hand-Aus fertig
#     wird, ist ein neuer Anlass und bekommt den Trockner wie immer.
#
# F5  EINE NEUE LADUNG ERBT DEN WUNSCH NICHT. Ist die gewaschene Ladung "nass" oder "umladen", fragt die Lage nach einer neuen Wahl
#     nicht (vorige_ladung_wartet) - aber die Nachlade-Regel (gebaut fuer den 23.09.: Hand-Ein ohne neue Wahl) machte den Wunsch
#     beim Anlaufen zu dem der NEUEN Ladung ("gewuenscht"), und die alte fiel still aus der Schlange. Aus einer nie gestellten
#     Frage wurde ein Ja. REGEL: eine Programmwahl NACH dem erkannten Waschende (kette_neue_ladung) macht den naechsten Lauf zu
#     einer neuen Ladung - der Wunsch bleibt bei der gewaschenen (Schlange, Mitteilung, B4).
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - F5: die NEUE Ladung bekommt keinen eigenen Wunsch, solange die alte wartet (ein Wunsch je Maschine) - die Rueckfrage kommt
#     dann nicht (Grund vorige_ladung_wartet). Zwei Wuensche je Maschine sind eine Betreiberfrage. Ein Hand-Ein ohne neue Wahl
#     gilt weiter als Nachladen derselben Ladung (23.09.).
#   - F3: die wartende Ladung behaelt ihre Mitteilung ("danach dran"); sie verfaellt nach KETTE_NASS_MAX_STUNDEN, wenn niemand
#     den Trockner wieder einschaltet. Eine Dose, die von selbst aus und wieder AN kommt (Stromausfall der Dose), gilt als
#     Hand-Aus nur, wenn sie dazwischen AUS gemeldet hat.
#   - F1/F4: die Trommel eines echten Starts unter NACHLAUF_STOSS_MAX_W wartet bis zu NACHLAUF_STOSS_MAX_S, bevor Abbrechen oder
#     das Fristende entschieden wird.
# ======================================================================
def kette_stoss_zurueckgehalten(stored: dict[str, Any] | None, power_w: Any, now_ts: float, baseline_w: Any) -> bool:
    """Urteil 28.09. F4: haelt der running-Zweig in DIESEM Takt einen Laufbeginn zurueck, weil die Arbeitslesung noch ein
    Knitterschutz-Stoss sein kann? Dieselbe Bedingung wie dort (Laufschwelle, dann kette_stoss_haelt). Rein."""
    w = _number(power_w)
    return w is not None and w >= _cycle_start_threshold_w(_number(baseline_w) or 0.0) and kette_stoss_haelt(stored, w, now_ts)


def kette_abbrechen_wartet(z: dict[str, Any] | None, result: dict[str, Any] | None) -> bool:
    """Urteil 28.09. F1: wartet Abbrechen in der Umladefrist auf die Entscheidung eines Stosses - ist nach diesem Takt eine
    Arbeitslesung offen (kette_stoss_seit) und kein Lauf begonnen? Dann weder Aus noch Laufbeginn, der Wunsch bleibt. Rein."""
    r = result or {}
    stoss = r["kette_stoss_seit"] if "kette_stoss_seit" in r else (z or {}).get("kette_stoss_seit")
    return _number(stoss) is not None and _number(r.get("cycle_started_at")) is None


def kette_hand_aus(z: dict[str, Any] | None, r: dict[str, Any], switch_confirmed_off: bool) -> bool:
    """Urteil 28.09. F3: hat in DIESEM Takt ein MENSCH die Dose des Trockners ausgeschaltet oder ausschalten lassen? Abbrechen,
    das in diesem Takt ausgefuehrt wird (idle), oder Hand-Aus: die Dose meldet AUS, ohne dass FOXplugs schaltete, aus running
    (Umladefrist oder Lauf) oder aus einem Handlauf - ein verlorenes Einschalten (einschalten_offen) ist keins. Rein."""
    zz = z or {}
    if str(_kette_nach(zz, r).get("state") or "") != "idle":
        return False
    if zz.get("manual_override") == ABBRECHEN_WUNSCH and (r.get("_dispatch") == "turn_off" or switch_confirmed_off):
        return True
    return bool(switch_confirmed_off and r.get("_dispatch") is None and not einschalten_offen(zz)
                and (str(zz.get("state") or "") == "running" or handlauf_laeuft(zz)))


def kette_neue_ladung(z: dict[str, Any] | None) -> bool:
    """Urteil 28.09. F5: steht an dieser Waschmaschine eine Programmwahl, die NACH dem erkannten Waschende getroffen wurde? Dann
    ist ihr naechster Lauf eine neue Ladung, und der Wunsch der gewaschenen gehoert nicht zu ihm. Rein."""
    zz = z or {}
    wahl, nass = _number(zz.get("selected_program_at")), _number(zz.get("trocknen_nass_seit"))
    return zz.get("selected_program_id") is not None and wahl is not None and nass is not None and wahl > nass


def kette_hand_aus_nach_takt(
    stored: dict[str, Any] | None, result: dict[str, Any], profile: str, switch_is_on: bool, switch_confirmed_off: bool, now_ts: float
) -> dict[str, Any]:
    """Urteil 28.09. F3, am Ende von _bedienschritt (nach abbrechen_nach_takt - erst dort ist Abbrechen ausgefuehrt): am Trockner
    kette_hand_aus_um stempeln, wenn ein Mensch die Dose in diesem Takt ausgeschaltet hat, und leeren, sobald sie wieder AN ist.
    Veraendert und gibt result zurueck."""
    if not kette_ziel(profile):
        return result
    z = stored or {}
    if kette_hand_aus(z, result, switch_confirmed_off):
        result["kette_hand_aus_um"] = now_ts
    elif switch_is_on and _number(z.get("kette_hand_aus_um")) is not None:
        result["kette_hand_aus_um"] = None  # die Dose ist wieder an (Hand-Ein, Programmwahl, Jetzt): der Riegel ist erledigt
    return result


# ======================================================================
# 28.09.2026 - GEGENPROBE ZU 2823a16 (Urteil Stufe 2, F3; Suchbegriff in der Suite "28.09. Gegenprobe Urteil Stufe 2").
#
# BEFUND ERNST (geschluckter Handbefehl, am ECHTEN Takt mit den Lesungen vom 27.09. nachgefahren, an 2823a16/972dbaf rot, an e9969ea
# nicht): der Riegel nach einem Hand-Aus (kette_hand_aus_um) sollte nur Ladungen halten, die beim Hand-Aus SCHON WARTETEN - er
# verglich aber mit trocknen_nass_seit, und das ist das Waschende selbst: der Ruhebeginn (last_cycle_ended_at), Minuten VOR der
# Erkennung, beim nachtraeglichen Wunsch sogar Stunden davor. Zwei Folgen, beide gemessen:
#   (a) Hand-Aus am Trockner um 14:28:00; WM1 wusch da noch (Wunsch "gewuenscht"), Ruhebeginn 14:25:59, erkannt und gemeldet
#       14:31:04 - die Kette meldete "wartet, Platz 1 - der Trockner ist noch belegt", und der Trockner blieb aus (bis zum
#       Verfall nach KETTE_NASS_MAX_STUNDEN). Gegen die eigene Regel "eine Ladung, die NACH dem Hand-Aus fertig wird, bekommt den
#       Trockner wie immer" und gegen "dann geht der Trockner an".
#   (b) [Nicht trocknen] um 14:10 (die Kette bricht die Umladefrist ab - das zaehlt als Hand-Aus), dann "Danach trocknen" um 14:12
#       an derselben Maschine: der Dienst antwortete "angenommen", die Ladung wurde "nass" mit dem Waschende 13:59:08, und der
#       Trockner bekam nie Strom. Dasselbe nach einem Hand-Aus an der Dose. Der NEUERE Handbefehl verlor gegen den aelteren.
# REGEL: der Riegel vergleicht mit trocknen_wartet_seit - seit wann die Ladung in der Schlange steht: der Takt, der ihr Waschende
# erkannt hat (kette_wm_nach_takt), bzw. der Dienst, der sie nachtraeglich wuenscht (kette_befehl_ausfuehren). trocknen_nass_seit
# bleibt das Waschende (Reihenfolge der Schlange, "nass seit", Verbrauch ab dem Waschende). Ohne den Wert (eine Zeile von davor)
# gilt das Waschende wie in 2823a16. Im selben Takt wie der Hand-Aus erkannt: gehalten (">"), der Handgriff geht vor.
# WAS DAS NICHT ABDECKT: eine Ladung, die beim Hand-Aus wartete, bleibt gehalten, bis die Dose wieder AN ist (Betreiberfrage 1 des
# Urteils); ein erneutes "Danach trocknen" mit demselben Programm aendert daran nichts ("unveraendert").
# ======================================================================
def kette_wartet_seit(zeile: dict[str, Any] | None, now_ts: float) -> float:
    """Gegenprobe 28.09. zu 2823a16: seit wann diese Ladung in der Schlange wartet - trocknen_wartet_seit, ohne ihn (Zeile von davor)
    das Waschende trocknen_nass_seit, ohne beides jetzt. Rein."""
    z = zeile or {}
    for feld in ("trocknen_wartet_seit", "trocknen_nass_seit"):
        wert = _number(z.get(feld))
        if wert is not None:
            return wert
    return now_ts


# ======================================================================
# 29.09.2026 - WASCHEN -> TROCKNEN, STUFE 3: DER GLEICHLAUF (Betreiber 28.09.2026: schaltet sich selbst frei;
# Suchbegriff in der Suite "29.09. Stufe 3"). Bauplan docs/bauplan_waschen_trocknen_2026-09-27.md (Abschnitt Stufe 3), Entwurf
# und Kritik des Workflows wf_519c2b7c-7fd mit den Aenderungen A1-A8, Protokoll docs/stufe3_gleichlauf_2026-09-29.md.
#
# BETREIBERENTSCHEIDE 28.09.2026 23:30 (verbindlich):
#   E1  Verschoben wird NUR, wenn der Trockner (kuerzester gelernter Lauf seines Programms) laenger braucht als die Waesche
#       (Mittel des Waschprogramms) - sonst nie, mit Zeitprogramm 20/30 also nie -, und NUR die Maschine, die NACH dem Laufbeleg
#       der anderen Ladung beladen wurde (Laden-Schnitt). Gleichzeitig beladen: Stufe 2 unveraendert. Seit 29.09.2026 abends
#       heisst gleichzeitig: die zwei Beladungen liegen hoechstens
#       GLEICHLAUF_GLEICHZEITIG_S auseinander, seit 30.09.2026 (Trockner ausgenommen)
#       gezaehlt zwischen den zwei Druecken auf "Laden" - die genaue Regel steht an der Entscheidungsstelle,
#       gleichlauf_vorgaenger.
#   E2  Die im Recorder gemessenen Fortsetzen-Faelle werden EINMAL nachgetragen - Skript mit Trockenlauf,
#       docs/nachtrag_fortsetzen_2026-09-29.py, ausgefuehrt erst bei der Auslieferung nach OK.
#   E3  Selbstfreigabe je Paar: das Trocknerprogramm hat >= 2 saubere Laeufe, das Waschprogramm >= 1, die Maschine hat belegtes
#       Fortsetzen ueber die geplante Wartezeit. Fehlt etwas: Stufe 2 Zeichen fuer Zeichen.
#   Dazu die Regeln davor: nie ein laufendes Programm abschneiden; der manuelle Eingriff geht vor (Jetzt, Termin, Abbrechen,
#   Sonne morgen, Hand-Aus, [Nicht trocknen]); nicht geraetespezifisch; "blockieren darf er die Waschmaschinen gar nicht"
#   (02.09.2026) - nie unbegrenzt halten, lieber nicht verschieben als zu lange halten.
#
# WER GEHALTEN WIRD (gleichlauf_vorgaenger): eine Waschmaschine F mit Wunsch "gewuenscht" fuer den Trockner T, armed oder scheduled
# aus der Automatik (kein Jetzt, betriebsart automatik oder leer), mit Laden-Schnitt (laden_schnitt_at, NEU - armed_at bleibt, was
# es ist), und GENAU EINE Ladung vor ihr, deren Laufbeleg VOR dem Schnitt von F liegt: T laeuft mit Laufbeleg, oder eine andere
# Waschmaschine mit Wunsch fuer T laeuft (Laufbeleg) oder ist schon gewaschen (nass/umladen) - eine Waschmaschine nur, wenn sie
# mehr als GLEICHLAUF_GLEICHZEITIG_S vor F beladen wurde (29.09. abends, "gleichzeitig" = 5 min; seit 30.09. zwischen den Druecken
# auf "Laden"). Keine solche Ladung: F ist nicht
# die Zweite - Stufe 2, kein Zeichen. Noch eine Ladung fuer T dazu (A7): nicht frei, dritte_ladung.
#
# FREIGABE (gleichlauf_freigabe; E1/E3), sonst gleichlauf_status "nicht_frei" mit Grund - und Stufe 2 Zeichen fuer Zeichen:
#   trocknerprogramm_ungemessen  weniger als GLEICHLAUF_TROCKNER_MIN_LAEUFE Laeufe in der Programmzeile, oder pause_grund gesetzt
#                                (dann endete ein Lauf nicht sauber - "sauber" heisst: seit dem 23.09. gemessen, Ende am Ruhebeginn)
#   waschprogramm_ungemessen     die Wahl von F hat keinen gelernten Lauf
#   fortsetzen_unbelegt          fortsetzen_belegt: keine fortgesetzte Pause unter dem kuerzesten Fehlfall
#   trockner_kuerzer             V = D_min - W - P < 0. P macht "D_min > W" (E1) strenger, nie lockerer
#   pausengrenze, abend          (A5) der erwartete Start laege hinter der Kappe bzw. es gibt heute keinen mehr - ueber die geplante
#                                Wartezeit ist das Fortsetzen dann nicht belegt (E3). Nacharbeit 29.09. (Pruefung Regel und Daten): auch
#                                pausengrenze, wenn vor der Kappe gar kein Start erlaubt ist (nachts: Kappe vor der Fruehgrenze), und
#                                abend, wenn die Ladung davor erst NACH dem Haltende fertig wird - dann endete der Halt sicher ohne
#                                Gleichlauf (R3), er verschoebe nur
#   dritte_ladung                (A7)
# D_min = kuerzester gelernter Lauf des Trocknerprogramms (wie erwartete_dauer "von"), W = Mittel der letzten fuenf Laeufe des
# Waschprogramms, P = laengster gemessener Wiederanlauf der Maschine + LADEN_TAKTRESERVE_MINUTEN.
#
# RECHNUNG (gleichlauf_rechnung), EINMAL am Laufbeleg ds des Trockners: Ziel Z = ds + D_min; S = floor15(Z - W - P); Kappe
# S <= gleichlauf_kappe_um = floor15(Schnitt + belegt - GLEICHLAUF_RESERVE_MIN) (A1/A4) und S <= gleichlauf_halt_bis (Nacharbeit
# 29.09., Pruefung Anzeige: der Start bekommt am Abend dieselbe Reserve wie der Halt - bis dahin durfte er genau auf den letzten
# erlaubten Start fallen, und ein Verzug ab 11 min (wm1-02) warf ihn bis morgen 08:00 in die Ruhe); vergangen -> jetzt; mehr als 15 min voraus:
# die Sonnensuche NUR zwischen S-15 und S; dann _termin_start_erlaubt, sonst in Viertelstunden FRUEHER bis jetzt; kein erlaubter
# Start -> Rueckfall. Frueher ist immer erlaubt, spaeter nie. NICHT ueber termin_plan: dessen Marge legte das Ende zu frueh.
#
# ZUSTANDSLAUF (Spalten gleichlauf_* der Waschmaschine, foxplugs_store.py _GLEICHLAUFSPALTEN_2909):
#   None -> nicht_frei | wartet (die Ladung vor ihr ist eine Waschmaschine) | geplant (T laeuft schon) - vor der Schleife.
#   wartet -> geplant am Laufbeleg nach gleichlauf_seit, sobald die Ladung davor verbraucht ist; die Freigabe wird dabei mit dem
#             Programm des Trockners nachgeprueft (R5).
#   geplant -> nachgefuehrt EINMAL: der Trocknerlauf ist vorbei, bevor F startet (Ende, Hand-Aus) -> Start jetzt. Danach aendert
#             nichts mehr den Start.
#   -> aus, klebt, bis F armed/scheduled verlaesst: kein_laufbeleg (R1), pausengrenze/abend (R2/R3, nur in wartet), nicht_erlaubt
#      (R4), trockner_kuerzer/trocknerprogramm_ungemessen am Laufbeleg (R5), veraltet/ruhe/pause/zurueck (R6: jede Rueckkehr
#      scheduled -> armed aus einem Gleichlauf-Plan, A3), hand (R7: Dose von Hand an, oder ein Befehl setzt die Betriebsart),
#      ohne_bestaetigung (kein Stempel aus diesem Takt, B2), wunsch_weg, vorrang (Jetzt/Termin/Sonne morgen), dritte_ladung.
# HALT NUR MIT FRISCHER BESTAETIGUNG (B2/A2): die Aufloesung vor der Schleife (gleichlauf_plan) stempelt gleichlauf_geprueft_um in
# jedem Takt, in dem der Halt weiter gilt; der Schritt haelt nur mit dem Stempel DIESES Takts und prueft R2/R3 selbst aus der Zeile
# (gleichlauf_halt_bis). Wirft die Aufloesung oder laeuft sie nicht, endet der Halt im selben Takt.
# KAPPE FUER JEDEN AUSGANG (B1/A1): nach einem echten Halt (gleichlauf_seit vor diesem Takt) plant jeder Rueckfall normal - liegt der
# Start danach hinter gleichlauf_kappe_um, war das Fenster neu verankert oder bleibt die Maschine ohne Block, gilt der frueheste
# erlaubte Start (hold_expired_earliest_start). Die Kappe ueberlebt Wunsch weg, neue Wahl und [Nicht trocknen].
# JEDER START DURCH _termin_start_erlaubt, JEDE RUECKKEHR NACH armed AUS EINEM GLEICHLAUF-PLAN IST "aus" (B3/A3): derselbe Block
# wird nie neu geplant, und vor der Fruehgrenze startet nichts.
#
# FORTSETZEN (fortsetzen_nach_takt), eine GEMESSENE Eigenschaft je Geraet: am ersten Laufbeginn nach einem Einschalten aus scheduled
# (_dispatch turn_on) nach einem Laden-Schnitt [Pause = powered_at - Schnitt, Anlauf = Laufbeginn - powered_at, Schnitt]; nach einem
# Fehlstart des Anlaufwaechters [Pause, None, Schnitt]. Fortgesetzt heisst Anlauf <= FORTSETZ_ANLAUF_GRENZE_S (gemessen alle
# Wiederanlaeufe <= 176 s, die Fehlfaelle 661 und 668 s); belegt ist die laengste fortgesetzte Pause UNTER der kuerzesten
# Fehlfall-Pause der letzten FORTSETZ_FENSTER Schnitte. Ein Handstart in scheduled und ein Einschalten ohne Befehl messen nichts.
#
# KEINE NEUE EREIGNISART auf foxcore_foxplugs_trocknen (die Blueprint schickte bei unbekannter art einen leeren Push), die Karte ist
# unveraendert: Halt = Stufe wartet mit grund waiting_for_dryer (den Text gibt es), geplant = grund gleichlauf (GRUND_TEXTE), ein
# Zusatz am status_text des Wunsches, frist_bis = Ende des Halts; trocknen.gleichlauf fuehrt die Zahlen fuer die Diagnose.
# ANZEIGE (29.09. abends, Pruefung Anzeige): die Lage nennt jede Lage wahr - im Halt der stufe_text (gleichlauf_stufe_text), und
# gleichlauf_anzeige_grund waehlt die Kennung, die die Lage zeigt (nie die Spalte plan_note, die die Schaltwege lesen):
# waiting_for_dryer nach dem Halt -> gleichlauf_halt_vorbei; gleichlauf vorgezogen / nachgefuehrt / aufgehoben / im Lauf -> je eine
# eigene Kennung. Der Rueckfall mit Start in der Zukunft plant mit der Kennung gleichlauf_nach_ruhe (gleichlauf_kappe_takt).
# Nacharbeit 30.09. (Urteil, Pruefbefunde GERING zu e79ceb8): im Lauf heisst es "abgestimmt auf den Trockner" nur, wenn der
# Gleichlauf den Start getragen hat - nach [Nicht trocknen], Jetzt, Termin oder Hand-An im Plan "Wartet nicht mehr auf den
# Trockner"; in armed MIT Plan (Pause im Halt, dann lief der Trockner an) zeigt die Lage den Plan - Grund und frist_bis (der
# geplante Start) - statt "Wartet auf den Trockner" neben der Wartefrist der Sonnensuche.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - Stand der Ablage 28.09.2026: kein Paar ist frei - tr2-06/tr2-07 sind kuerzer als jede Waesche, tr2-02/03/04 haben je einen
#     Lauf, und ohne den Nachtrag ist keine Maschine belegt. Bis dahin laeuft alles wie Stufe 2.
#   - Das Ziel trifft hoechstens auf etwa +-15 min (W streut, wm2-04 72,5-98,6 min; dazu das Viertelstundenraster). Laeuft der
#     Trockner laenger als D_min (Sensorprogramm), wartet die Ladung - die sichere Richtung.
#   - Die Umladezeit des Menschen kennt die Rechnung nicht: der Halt endet an der Kappe, auch wenn der Trockner spaeter startet.
#   - Liegt nach einem Rueckfall vor der Kappe kein erlaubter Start mehr (Neustart am Abend), gilt der naechste erlaubte - wie
#     in Stufe 2; die Pause kann dann ueber dem Beleg liegen.
#   - Ein Ausfall ueber den Gleichlauf-Start hinweg zuendet noch bis STALE_PLAN_MAX_MINUTES (30 min) spaet, die Kappe traegt aber nur
#     GLEICHLAUF_RESERVE_MIN (15 min): die Pause kann dann bis etwa 15 min ueber dem Beleg liegen - nur nach einem Ausfall, und
#     starten ist dann die beste Wahl (Pruefung 29.09., Gefahr und Regel). Am Abend traegt der Start seit der Nacharbeit dieselbe
#     Reserve (wm1-02 faellt ab 20:41 in die Ruhe: der Block 20:15 vertraegt 26 min Verzug, der Block 20:30 vertrug 11).
#   - Der Anlaufwaechter (Anlaufgnade, zwei Versuche) bleibt der einzige schnittaehnliche Weg: er schneidet kein Programm ab, nimmt
#     aber einer Maschine, die nicht fortsetzt, den Strom. Jeder solche Fall wird gelernt und senkt belegt.
#   - Wer zwei Waschmaschinen binnen 5 min belaedt, bekommt keinen Halt (29.09. abends; bis dahin entschied der Laufbeleg der
#     ersten, 76-90 s nach Dose an). Seit 30.09. (entschieden) zaehlt der Druck auf "Laden", nicht mehr der Laden-Schnitt: an
#     der Grenze entscheidet der Mensch, nicht der Takt, und K1 (Laden 09:00 und 09:05) ist gleichzeitig. Fehlt ein Stempel, gilt
#     die bisherige Regel (Schnitt, sonst Laufbeleg), nie mit einem groesseren Abstand als beide Regeln. Drei Lagen, in denen der
#     Stempel nicht der Druck ist: (1) eine Korrektur der Wahl in der Laden-Wartezeit (anderes Programm, ohne neuen Strom) stempelt
#     neu - dann zaehlt die Korrektur, fuer F hoechstens bis zu ihrem Schnitt spaeter als der Druck; (2) nach abgelaufener Wartezeit
#     gibt ein Knopf ohne Programm (Automatik, Termin, Sonne morgen - auch mit scharfer Sperre) oder ohne Sperre dieselbe Wahl wieder
#     Strom, ohne neu zu stempeln: fuer F zaehlt der alte Stempel im Laden-Fenster (GLEICHLAUF_LADEN_FENSTER_S, 12 min; der Abstand
#     wird kleiner), fuer die erste nie - ihr Fenster ist die Wartezeit selbst (GLEICHLAUF_LADEN_FENSTER_ERSTE_S, Urteil 30.09.); endet
#     ein Auftrag der ersten VOR dem Ablauf, ohne dass die Wahl faellt (roher Dienst "pause"; ob Ab- und Wiederfreigeben des Geraets
#     in der Wartezeit dasselbe tut, ist nicht nachgefahren), und wird er ohne neuen Stempel neu gesetzt, kann ein alter Stempel noch
#     darin liegen, der Abstand wird dann um hoechstens die Zeit bis zum neuen Auftrag zu gross; (3) korrigiert jemand die Wahl an F
#     nach ihrem Schnitt und setzt den Wunsch neu, gilt fuer F die bisherige Regel - war sie bis dahin gleichzeitig, kann sie so die
#     Zweite werden (um den Unterschied der Wege vom Druck zum Schnitt, K1 23 s). Die Karte zeigt einen Halt sofort, und Jetzt geht
#     vor.
#   - Anzeige: ein Start im Gleichlauf-Plan ueber den ROHEN Dienst (override start/run_now ohne Betriebsart) zeigt im Lauf weiter
#     "abgestimmt auf den Trockner" - im Lauf unterscheidet ihn keine Spalte vom eigenen Block (die Gleichlauf-Spalten sind leer);
#     die Karte setzt Jetzt immer mit Betriebsart. Eine Pause (nur ueber den Dienst) zeigt die Lage nicht, wie in Stufe 2: haelt
#     sie ueber den geplanten Start hinaus, bleiben "Start 11:00" und frist_bis stehen, bis der naechste Plan sie ersetzt, und
#     nachgefuehrt heisst es in der Pause "startet jetzt".
# ======================================================================
FORTSETZ_ANLAUF_GRENZE_S = 300.0   # Wiederanlauf gemessen <= 176 s (WM2 76-90 s, WM1 6-42 s, Spuelmaschine 152-176 s); Fehlfaelle 661/668 s
FORTSETZ_FENSTER = 10              # die letzten zehn Schnitte je Geraet: ein Fehlfall veraltet nach zehn neueren
GLEICHLAUF_TROCKNER_MIN_LAEUFE = 2
GLEICHLAUF_RESERVE_MIN = 15.0      # Kappe und Halt enden eine Viertelstunde vor der belegten Pause bzw. dem letzten Start heute
GLEICHLAUF_FRISCH_S = 1.0          # B2: der Stempel der Aufloesung muss aus DIESEM Takt sein (dasselbe now wie der Schritt)
GLEICHLAUF_LAUFBELEG_VORLAUF_S = NACHLAUF_STOSS_MAX_S + 60.0  # kette_laufbeginn datiert den Laufbeginn auf den Stoss zurueck
GLEICHLAUF_NOTIZ = "gleichlauf"
GLEICHLAUF_AKTIV = ("wartet", "geplant", "nachgefuehrt")
GLEICHLAUF_FELDER = ("gleichlauf_status", "gleichlauf_grund", "gleichlauf_seit", "gleichlauf_geprueft_um", "gleichlauf_vor",
                     "gleichlauf_kappe_um", "gleichlauf_halt_bis", "gleichlauf_trockner_start", "gleichlauf_ziel_um",
                     "gleichlauf_start_um")
GLEICHLAUF_GRUND_KURZ: dict[str, str] = {
    "kein_laufbeleg": "Trockner nicht gestartet",
    "pausengrenze": "längere Pause nicht belegt",
    "abend": "sonst heute kein Start mehr",
    "nicht_erlaubt": "Start fiele in die Ruhezeit",
    "veraltet": "Plan verpasst",
    "ruhe": "Start fiele in die Ruhezeit",
    "pause": "angehalten",
    "zurueck": "Plan zurückgenommen",
    "trockner_kuerzer": "Trockner kürzer als die Wäsche",
    "trocknerprogramm_ungemessen": "Trocknerprogramm noch nicht gemessen",
    "hand": "von Hand übernommen",
    "vorrang": "Befehl geht vor",
    "ohne_bestaetigung": "Kette nicht bestätigt",
    "wunsch_weg": "nicht mehr trocknen",
    "dritte_ladung": "dritte Ladung",
}
GRUND_TEXTE.update({GLEICHLAUF_NOTIZ: "Gleichlauf - fertig mit dem Trockner"})
# 29.09.2026 abends: "gleichzeitig beladen" = hoechstens 5 min, seit
# 30.09.2026 zwischen den Druecken auf "Laden" (der Trockner bleibt ausgenommen) - die Regel
# und ihre Zeitstempel an der Entscheidungsstelle, gleichlauf_vorgaenger.
GLEICHLAUF_GLEICHZEITIG_S = 300.0
GLEICHLAUF_EINTRAG_TOLERANZ_S = 1.0  # Pause und Anlauf eines Fortsetzen-Eintrags sind je auf 0,1 s gerundet
# Das Laden-Fenster (30.09.): so lange liegt ein Laden-Schnitt bei lebendem Takt hoechstens nach dem Druck, der ihn ausgeloest hat -
# die Wartezeit (ARM_REQUEST_TIMEOUT_MINUTES ab arm_requested_at, dem ersten Takt nach dem Druck; geschnitten wird danach hoechstens
# noch im Takt, in dem sie ablaeuft) und die Taktreserve LADEN_TAKTRESERVE_MINUTEN fuer diesen Takt und den zwischen Druck und
# arm_requested_at. Ein aelterer Stempel gehoert zu einem frueheren Druck (gleichlauf_laden_druck) - oder, nach einem stockenden Takt
# (laden_wartezeit_eingefroren zaehlt ab arm_requested_at), selten zu diesem; F faellt dann auf die bisherige Regel zurueck.
GLEICHLAUF_LADEN_FENSTER_S = (ARM_REQUEST_TIMEOUT_MINUTES + LADEN_TAKTRESERVE_MINUTEN) * 60.0
# Das Laden-Fenster der ERSTEN (Urteil 30.09.2026, Pruefbefund GERING zu 353a849): nur die Wartezeit selbst. Ein alter Stempel, dessen
# Wartezeit abgelaufen ist und den "Automatik" (ebenso Termin, Sonne morgen, ohne Sperre dieselbe Wahl) ohne neuen Stempel wieder
# scharf macht, liegt IMMER mehr als ARM_REQUEST_TIMEOUT_MINUTES vor dem neuen Schnitt (Ablauf >= 10 min nach arm_requested_at >= Druck,
# dann ein neuer Auftrag, ein neuer Takt und ARM_CUTOFF_MIN_AGE_S bis zum Schnitt) - im Fenster von F laege er bis zu 12 min davor
# und zaehlte, und ein zu frueher Druck der ersten macht den Abstand zu GROSS (Halt). Die Begruendung an gleichlauf_vorgaenger.
GLEICHLAUF_LADEN_FENSTER_ERSTE_S = ARM_REQUEST_TIMEOUT_MINUTES * 60.0
# Die Kennungen der ANZEIGE (Pruefung Anzeige 29.09.; Kopf, "ANZEIGE"). Nur gleichlauf_nach_ruhe steht in plan_note (der Rueckfall
# mit Start in der Zukunft, gleichlauf_kappe_takt) - die uebrigen waehlt allein die Lage (gleichlauf_anzeige_grund), denn
# waiting_for_dryer und gleichlauf lesen Schaltwege (Halt, Rueckholung, eigener Block).
GLEICHLAUF_NACH_RUHE = "gleichlauf_nach_ruhe"
GLEICHLAUF_VOR_TROCKNER = "gleichlauf_vor_trockner"
GLEICHLAUF_NACHGEFUEHRT = "gleichlauf_nachgefuehrt"
GLEICHLAUF_AUFGEHOBEN = "gleichlauf_aufgehoben"
GLEICHLAUF_START = "gleichlauf_start"
GLEICHLAUF_HALT_VORBEI = "gleichlauf_halt_vorbei"
GLEICHLAUF_HALT_STUFE_TEXT = "Start erkannt - wartet auf den Trocknerstart"
GLEICHLAUF_PLAN_STUFE_TEXT = "Start erkannt - Gleichlauf geplant"  # armed mit Plan: der Takt der Rueckholung, oder Pause
GRUND_TEXTE.update({
    GLEICHLAUF_NACH_RUHE: "Lange genug gewartet - startet nach der Ruhezeit",  # der frueheste erlaubte Start liegt nach der Ruhe
    GLEICHLAUF_VOR_TROCKNER: "Gleichlauf - fertig vor dem Trockner",  # Kappe, Abend, Ruhezeit oder Sonne zogen den Start vor
    GLEICHLAUF_NACHGEFUEHRT: "Trockner schon fertig - startet jetzt",
    GLEICHLAUF_AUFGEHOBEN: "Gleichlauf aufgehoben - Start bleibt",  # "aus" im Plan (etwa [Nicht trocknen]): der Block bleibt stehen
    GLEICHLAUF_START: "Gleichlauf - abgestimmt auf den Trockner",  # im Lauf, oder "vorgezogen" ist nicht bestimmbar
    GLEICHLAUF_HALT_VORBEI: "Wartet nicht mehr auf den Trockner",
})


def fortsetz_eintraege(roh: Any) -> list[list[Any]]:
    """fortsetz_json als Liste [[Pause s, Anlauf s oder None, Schnitt], ...], nach dem Schnitt geordnet; Unlesbares faellt weg. Rein."""
    try:
        werte = json.loads(roh) if isinstance(roh, str) and roh else roh
    except (TypeError, ValueError):
        return []
    raus: list[list[Any]] = []
    for e in werte if isinstance(werte, (list, tuple)) else []:
        if not isinstance(e, (list, tuple)) or len(e) < 3:
            continue
        pause, anlauf, schnitt = _number(e[0]), _number(e[1]), _number(e[2])
        if pause is None or pause < 0.0 or schnitt is None:
            continue
        raus.append([pause, anlauf, schnitt])
    return sorted(raus, key=lambda e: e[2])


def fortsetzen_belegt(roh: Any) -> dict[str, Any]:
    """E3: bis zu welcher Laden-Pause diese Maschine ihr Programm BELEGT fortsetzt. Rein.

    Aus den letzten FORTSETZ_FENSTER Schnitten: fortgesetzt heisst Anlauf <= FORTSETZ_ANLAUF_GRENZE_S, ein Fehlfall ist ein laengerer
    Anlauf oder keiner (Fehlstart). belegt_min ist die laengste fortgesetzte Pause UNTER der kuerzesten Fehlfall-Pause - ein Fehlfall
    nach 23 min sperrt jede laengere Pause, auch eine frueher gelungene. anlauf_max_s ist der laengste Wiederanlauf der fortgesetzten.
    """
    r = fortsetz_eintraege(roh)[-FORTSETZ_FENSTER:]
    ok = [e for e in r if e[1] is not None and e[1] <= FORTSETZ_ANLAUF_GRENZE_S]
    fehl = [e for e in r if e[1] is None or e[1] > FORTSETZ_ANLAUF_GRENZE_S]
    grenze = min((e[0] for e in fehl), default=math.inf)
    tragend = [e[0] for e in ok if e[0] < grenze]
    return {"belegt_min": max(tragend) / 60.0 if tragend else 0.0, "anlauf_max_s": max((e[1] for e in ok), default=None),
            "n_ok": len(ok), "n_fehl": len(fehl)}


def fortsetzen_nach_takt(stored: dict[str, Any] | None, result: dict[str, Any] | None, now_ts: float) -> dict[str, Any]:
    """E3: die Pausenmessung am Takt eines Geraets mit Laden-Schnitt - nur geaenderte Felder. Rein.

    Ein Eintrag entsteht am ersten Laufbeginn nach einem Einschalten aus scheduled mit Befehl (turn_on) und nach einem Fehlstart des
    Anlaufwaechters (_failed_start ohne grund - "Dose nicht erreichbar" ist kein Befund ueber die Maschine). Ein Handstart in
    scheduled und ein Einschalten ohne Befehl nehmen den Stempel ohne Eintrag; ausserhalb von armed/scheduled/running faellt er.
    """
    z = stored or {}
    r = result or {}
    schnitt = _number(z.get("laden_schnitt_at"))
    if schnitt is None:
        return {}
    vor, nach = str(z.get("state") or ""), str(_kette_nach(z, r).get("state") or "")
    if vor == "scheduled" and nach == "running":
        return {} if r.get("_dispatch") == "turn_on" else {"laden_schnitt_at": None}
    if vor == "running":
        an = _number(z.get("powered_at"))
        beginn = _number(r.get("cycle_started_at")) if _number(z.get("cycle_started_at")) is None else None
        fehl = r.get("_failed_start") if isinstance(r.get("_failed_start"), dict) else None
        eintrag = None
        if beginn is not None and an is not None:
            eintrag = [round(an - schnitt, 1), round(beginn - an, 1), schnitt]
        elif fehl is not None and not fehl.get("grund") and an is not None:
            eintrag = [round(an - schnitt, 1), None, schnitt]
        if eintrag is not None:
            liste = [e for e in fortsetz_eintraege(z.get("fortsetz_json")) if abs(e[2] - schnitt) > 0.5] + [eintrag]
            return {"fortsetz_json": json.dumps(sorted(liste, key=lambda e: e[2])[-FORTSETZ_FENSTER:]), "laden_schnitt_at": None}
    if nach not in ("armed", "scheduled", "running"):
        return {"laden_schnitt_at": None}
    return {}


def gleichlauf_leer() -> dict[str, Any]:
    return {k: None for k in GLEICHLAUF_FELDER}


def gleichlauf_freigabe(
    trocknerzeile: dict[str, Any] | None, waschzeile: dict[str, Any] | None, fortsetz_roh: Any
) -> tuple[str | None, dict[str, Any]]:
    """E1/E3: ist das Paar (Trocknerprogramm, Waschprogramm, Maschine) frei? (None, Werte) oder (Grund, Werte). Rein."""
    t = trocknerzeile or {}
    zyklen = [d / 60.0 for d in _load_cycles(t.get("cycles_logged_json")) if d > 0.0]
    fort = fortsetzen_belegt(fortsetz_roh)
    werte: dict[str, Any] = {"d_min": None, "w": None, "p": None, "v": None, "belegt_min": fort["belegt_min"],
                             "anlauf_max_s": fort["anlauf_max_s"], "trockner_laeufe": len(zyklen)}
    if len(zyklen) < GLEICHLAUF_TROCKNER_MIN_LAEUFE or t.get("pause_grund"):
        return "trocknerprogramm_ungemessen", werte
    mittel = _number(t.get("learned_duration_minutes"))
    werte["d_min"] = min(zyklen + ([mittel] if mittel else []))
    w = _number((waschzeile or {}).get("learned_duration_minutes"))
    if not _programmzeile_traegt(waschzeile) or not w:
        return "waschprogramm_ungemessen", werte
    werte["w"] = w
    if fort["belegt_min"] <= 0.0 or fort["anlauf_max_s"] is None:
        return "fortsetzen_unbelegt", werte
    werte["p"] = fort["anlauf_max_s"] / 60.0 + LADEN_TAKTRESERVE_MINUTEN
    werte["v"] = werte["d_min"] - w - werte["p"]
    if werte["v"] < 0.0:
        return "trockner_kuerzer", werte
    return None, werte


def gleichlauf_kappe(schnitt_ts: float, belegt_min: float) -> float:
    """A1/A4: der spaeteste Start nach einem Laden-Schnitt - die belegte Pause minus GLEICHLAUF_RESERVE_MIN, abgerundet. Rein."""
    return _viertelstunde_ab(datetime.fromtimestamp(schnitt_ts + (belegt_min - GLEICHLAUF_RESERVE_MIN) * 60.0, tz=timezone.utc)).timestamp()


def gleichlauf_letzter_start(now: datetime, bloecke: int, zeile: dict[str, Any], profile: str, *, voreinstellungen: dict[str, Any] | None) -> datetime | None:
    """R3: der letzte erlaubte Start HEUTE (_termin_start_erlaubt, Viertelstunden bis zum Beginn der Ruhezeit), sonst None. Ohne
    Ruhezeit des Profils keine Abendgrenze (der Horizont von termin_plan). Rein."""
    quiet = ruhezeit(profile, voreinstellungen)
    if quiet is None:
        return dt_util.as_utc(now) + timedelta(hours=TERMIN_HORIZONT_STUNDEN)
    s = _viertelstunde_ab(dt_util.as_local(now).replace(hour=quiet[0], minute=0, second=0, microsecond=0))
    boden = _viertelstunde_ab(now)
    while s >= boden:
        if _termin_start_erlaubt(s, bloecke, zeile, profile, voreinstellungen=voreinstellungen):
            return s
        s = s - timedelta(minutes=15)
    return None


def gleichlauf_rechnung(
    ziel: datetime, w_min: float, p_min: float, kappe: datetime | None, now: datetime, bloecke: int, zeile: dict[str, Any],
    profile: str, sonne: Any = None, *, voreinstellungen: dict[str, Any] | None,
) -> dict[str, Any]:
    """Der Start des Gleichlaufs - EINMAL am Laufbeleg (Regel im Kopf). Rueckgabe start (None: kein erlaubter), roh (floor15 vor
    Kappe und Sonne), grund. sonne = (solar_kwh_by_hour_utc, solar_forecast_days, house_profile_kw, fallback_house_kw) oder None. Rein."""
    jetzt = dt_util.as_utc(now)
    roh = _viertelstunde_ab(ziel - timedelta(minutes=w_min + p_min))
    s = min(roh, kappe) if kappe is not None else roh
    if s <= jetzt:
        s = jetzt
    elif sonne is not None and s - timedelta(minutes=15) >= jetzt:
        kwh, tage, haus, haus_kw = (tuple(sonne) + (None, None, None, None))[:4]
        if haus is None and haus_kw is None:
            haus_kw = 0.0  # wie _step_device: ohne jede Hauslast OHNE Abzug bewerten, nicht gar nicht (sonst findet die Suche nie etwas)
        if kwh:
            block = _select_best_solar_block(s - timedelta(minutes=15), bloecke, search_window_end=s + timedelta(minutes=15 * bloecke),
                                             solar_kwh_by_hour_utc=kwh, forecast_days_local=tage, house_profile_kw=haus,
                                             fallback_house_kw=haus_kw)
            if block is not None and block[0] < s and block[2] >= _daylight_min_kwh(bloecke):
                s = block[0]
    while not _termin_start_erlaubt(s, bloecke, zeile, profile, voreinstellungen=voreinstellungen) and s > jetzt:
        s = max(jetzt, s - timedelta(minutes=15))
    if not _termin_start_erlaubt(s, bloecke, zeile, profile, voreinstellungen=voreinstellungen):
        return {"start": None, "roh": roh, "grund": "nicht_erlaubt"}
    return {"start": s, "roh": roh, "grund": None}


def _gleichlauf_trocknerlauf(t: dict[str, Any] | None) -> float | None:
    """Laeuft der Trockner JETZT mit Laufbeleg - running mit Laufbeginn, oder ein Handlauf mit der Arbeit einer Wiederaufnahme (wie
    kette_laufbeginn_nach)? Sein Laufbeginn, sonst None. Rein."""
    z = t or {}
    st = str(z.get("state") or "")
    if st in ("running", "calibrating_learning"):
        return _number(z.get("cycle_started_at"))
    if st == "idle" and handlauf_laeuft(z) and lauf_wiederaufnahme_erreicht(z.get("lauf_arbeit_s")):
        return _number(z.get("handlauf_seit"))
    return None


def _gleichlauf_waschlauf(z: dict[str, Any]) -> float | None:
    """Laufbeginn einer Waschmaschine mit Laufbeleg (kette_lauf_belegt), sonst None. Rein."""
    if not kette_lauf_belegt(z):
        return None
    if str(z.get("state") or "") in ("running", "calibrating_learning"):
        return _number(z.get("cycle_started_at"))
    return _number(z.get("handlauf_seit"))


def gleichlauf_ladungen(
    f: str, zeilen: dict[str, dict[str, Any]], quellen: list[str], tk: str, now_ts: float
) -> list[tuple[str, float | None]]:
    """Die Ladungen fuer den Trockner tk ausser der von f: (Schluessel, Laufbeleg oder None). Der Trockner selbst, wenn er mit
    Laufbeleg laeuft; jede andere Waschmaschine mit Wunsch fuer tk - gewaschen (nass/umladen, Beleg = Beginn ihres Waschlaufs) oder
    mit Auftrag (gewuenscht, Beleg nur mit laufendem Lauf). Rein."""
    raus: list[tuple[str, float | None]] = []
    ds = _gleichlauf_trocknerlauf(zeilen.get(tk))
    if ds is not None:
        raus.append((tk, ds))
    for w in quellen:
        z = zeilen.get(w) or {}
        if w == f or z.get("trocknen_geraet") != tk:
            continue
        st = z.get("trocknen_status")
        if st in ("nass", "umladen"):
            raus.append((w, _number(z.get("last_cycle_started_at"))))
        elif st == "gewuenscht" and waschauftrag_lebt(z, now_ts):
            raus.append((w, _gleichlauf_waschlauf(z)))
    return raus


def gleichlauf_beladen_um(z: dict[str, Any] | None, beleg: float) -> float:
    """Wann wurde die Ladung einer Waschmaschine beladen, deren Laufbeleg `beleg` ist? Ihr Laden-Schnitt, wenn ihr Lauf einen hatte,
    sonst der Laufbeleg selbst - die Regel vom 29.09. abends, seit 30.09. der Rueckfall ohne Stempel des Drucks auf "Laden" (Regel
    und Begruendung an gleichlauf_vorgaenger). Rein.

    Den Schnitt eines laufenden (oder gewaschenen) Laufs traegt nur noch sein Fortsetzen-Eintrag [Pause, Anlauf, Schnitt]:
    laden_schnitt_at faellt am Laufbeginn (fortsetzen_nach_takt), und armed_at bleibt nach einem Lauf ohne Schnitt auf dem alten
    stehen (A1: Stufe 3 liest es nicht). Zu DIESEM Lauf gehoert der Eintrag, dessen Laufbeginn Schnitt + Pause + Anlauf der
    Laufbeleg ist (fortsetzen_nach_takt schreibt ihn im Takt des Laufbeginns aus genau diesen Stempeln)."""
    schnitt = gleichlauf_lauf_schnitt(z, beleg)
    return schnitt if schnitt is not None else beleg


def gleichlauf_lauf_schnitt(z: dict[str, Any] | None, beleg: float) -> float | None:
    """Der Laden-Schnitt des Laufs mit dem Laufbeleg `beleg`, aus seinem Fortsetzen-Eintrag - sonst None (Regel an
    gleichlauf_beladen_um). Rein."""
    for pause, anlauf, schnitt in fortsetz_eintraege((z or {}).get("fortsetz_json")):
        if anlauf is not None and schnitt <= beleg and abs(schnitt + pause + anlauf - beleg) <= GLEICHLAUF_EINTRAG_TOLERANZ_S:
            return schnitt
    return None


def gleichlauf_laden_druck(z: dict[str, Any] | None, schnitt: float | None, fenster: float = GLEICHLAUF_LADEN_FENSTER_S) -> float | None:
    """30.09.2026: der Druck auf "Laden", der den Laden-Schnitt `schnitt` ausgeloest hat - selected_program_at, wenn eine Wahl steht
    und ihr Stempel nicht nach dem Schnitt und hoechstens `fenster` vor ihm liegt (F: GLEICHLAUF_LADEN_FENSTER_S, die erste:
    GLEICHLAUF_LADEN_FENSTER_ERSTE_S); sonst None (dann gehoert er zu einer spaeteren Wahl oder einem frueheren Druck - Regel und
    Begruendung an gleichlauf_vorgaenger). Rein."""
    zz = z or {}
    wahl = _number(zz.get("selected_program_at"))
    if schnitt is None or wahl is None or not (zz.get("selected_program_id") or None):
        return None
    return wahl if wahl <= schnitt and schnitt - wahl <= fenster else None


def gleichlauf_vorgaenger(
    f: str, zeilen: dict[str, dict[str, Any]], quellen: list[str], tk: str, now_ts: float
) -> tuple[str | None, str | None, float | None]:
    """E1/A7: wer ist VOR f? ("vor", Schluessel, Laufbeleg) - genau eine Ladung, deren Laufbeleg vor dem Laden-Schnitt von f liegt
    und die nicht gleichzeitig beladen wurde, und sonst keine; ("dritte_ladung", None, None) - eine davor und noch eine; (None, None,
    None) - f ist nicht die Zweite. Rein."""
    schnitt = _number((zeilen.get(f) or {}).get("laden_schnitt_at"))
    if schnitt is None:
        return None, None, None
    ladungen = gleichlauf_ladungen(f, zeilen, quellen, tk, now_ts)
    # GLEICHZEITIG BELADEN. Betreiber 29.09.2026: grosszuegiger, 5 Minuten; Betreiberentscheid 30.09.2026 (zwei offene Fragen
    # des Protokolls docs/stufe3_runde2_2026-09-29.md): ab dem Druck auf Laden, der Trockner bleibt ausgenommen. Bis zum 29.09. hiess gleichzeitig "vor dem Laufbeleg der ersten" (E1
    # woertlich). Das bleibt (b < schnitt), und dazu gilt: eine WASCHMASCHINE, auf deren "Laden" hoechstens GLEICHLAUF_GLEICHZEITIG_S
    # (einschliesslich) vor dem "Laden" von F gedrueckt wurde, ist nicht vor ihr - F ist dann nicht die Zweite: Stufe 2 Zeichen fuer
    # Zeichen, kein Status. Vom 29.09. abends bis zum 30.09. zaehlten die Laden-Schnitte (der Start an der Maschine).
    # DER STEMPEL DES DRUCKS ist selected_program_at: die Zeit des Dienstaufrufs, der die Wahl schreibt und ihr (B, 23.09.) den Auftrag
    # "Laden" gibt - sekundengenau, kein Takt, keine Meldung der Dose, nicht der Start an der Maschine. Zu DIESEM Laden gehoert er, wenn
    # er nicht nach dessen Schnitt und hoechstens GLEICHLAUF_LADEN_FENSTER_S vor ihm liegt (gleichlauf_laden_druck). Wann er fehlt,
    # geleert oder ueberschrieben wird:
    #   F        armed/scheduled mit Laden-Schnitt: die Wahl steht mit dem Auftrag, der 12-h-Verfall ruht (_auftrag_laeuft), ein
    #            Neustart laesst sie in der Ablage. Eine ANDERE Wahl danach (Programm korrigiert) stempelt neu, NACH dem Schnitt - sie
    #            gibt keinen Strom (befehl_felder {} in armed/scheduled), ist also kein Druck auf "Laden", und sie loescht den Wunsch
    #            (kette_wahl_felder): F wird erst mit neuem Wunsch wieder gefragt, dann ohne Stempel. Dieselbe Wahl noch einmal
    #            stempelt nur mit scharfer Sperre nach verbrauchtem Fenster neu (__init__.py, wahl_neu) - ebenfalls nach dem Schnitt.
    #            Ohne Wahl (roher Dienst "arm") kein Stempel; frei ist F dann ohnehin nicht (waschprogramm_ungemessen).
    #   die erste ihr Stempel, wenn ihr Lauf einen Laden-Schnitt hatte (der Fortsetzen-Eintrag DIESES Laufs, gleichlauf_lauf_schnitt)
    #            und er zu diesem Schnitt gehoert - fuer sie im engeren Fenster GLEICHLAUF_LADEN_FENSTER_ERSTE_S (Urteil 30.09.,
    #            DAS FENSTER DER ERSTEN unten). Im Lauf ist eine neue Wahl gesperrt ("laeuft", wahl_etikettiert_lauf); geleert
    #            wird sie am gutgeschriebenen Zyklus (nass/umladen nach dem Waschende tragen also meist keinen Stempel mehr; das fruehe
    #            Signal im Lauf schon) oder von Hand (Wahl loeschen); die Wahl der naechsten Ladung an der gewaschenen Maschine
    #            (kette_neue_ladung) liegt nach dem Schnitt. OHNE Schnitt in diesem Lauf (Handstart, Handlauf, "Jetzt" - auch mit Wahl
    #            -, ein Handstart im Plan) bindet nichts die Wahl an genau diesen Lauf: ein Handlauf kann eine Wahl von vor Stunden
    #            tragen. Dann kein Stempel.
    #   lauf_wahl_at traegt ihn NICHT: es steht in der Programmliste statt an der Maschine, und nur, wenn die Nenndauer im Lauf
    #            geaendert wurde (programm_nenndauer_fuer_lauf).
    # FEHLT EIN STEMPEL, gilt die bisherige Regel in der sicheren Richtung ("lieber nicht verschieben als zu lange halten", 02.09. - im
    # Zweifel gleichzeitig, also Stufe 2): ohne Stempel von F ganz die bisherige (ihr Schnitt gegen Schnitt bzw. Laufbeleg der ersten,
    # gleichlauf_beladen_um); ohne Stempel der ersten ihr Schnitt bzw. Laufbeleg gegen den Druck von F - beide liegen nie vor ihrem
    # Druck, der Abstand wird hoechstens kleiner. NIE gemischt der Schnitt von F gegen den Druck der ersten: das rechnete F den Weg
    # vom Druck zum Start an, der Abstand laege ueber beiden Regeln.
    #   Trockner ausgenommen (Betreiberentscheid 30.09.2026): laeuft er vor F, ist seine Ladung die
    #            gewaschene davor - wer im selben Gang umlaedt und neu belaedt, ist genau der Fall, fuer den der Gleichlauf gebaut ist
    #            (F soll mit ihm fertig werden). Fuer ihn gilt allein der Laufbeleg vor dem Schnitt, wie seit E1.
    # DAS FENSTER DER ERSTEN (Urteil 30.09.2026, Pruefbefund GERING zu 353a849, "neuer falscher Halt"): laeuft die Wartezeit der
    #            ersten ab, macht "Automatik" sie mit dem ALTEN Stempel wieder scharf - ebenso Termin und Sonne morgen (die Knoepfe
    #            senden kein Programm, wahl_neu in __init__.py bleibt falsch) und ohne Sperre dieselbe Wahl; auch mit scharfer Sperre,
    #            denn gesperrt_jetzt fragt nur die Wahl. Ein zu FRUEHER Druck der ersten macht den Abstand zu GROSS, der gefaehrliche
    #            Fehler (gemessen am echten Takt: WM1 hielt bis 11:00 statt 09:05, 4:00 zwischen "Automatik" und ihrem Druck; Suite Z5).
    #            Ein solcher Stempel liegt immer mehr als ARM_REQUEST_TIMEOUT_MINUTES vor ihrem Schnitt (Begruendung an der Konstante),
    #            einer ihres eigenen Drucks nur dann, wenn sie erst in den letzten Takten ihrer Wartezeit startet (der Takt zwischen
    #            Druck und arm_requested_at, und der Schnitt geht im Takt des Ablaufs der Frist vor). Fuer die erste zaehlt der
    #            Stempel darum nur bis GLEICHLAUF_LADEN_FENSTER_ERSTE_S vor ihrem Schnitt, sonst ihr Schnitt: der Abstand wird
    #            kleiner, im Zweifel gleichzeitig (so wie bis zum 30.09. mit den Schnitten). F behaelt GLEICHLAUF_LADEN_FENSTER_S - ihr
    #            alter Stempel macht den Abstand kleiner (ungefaehrlich), ein engeres Fenster schickte sie dagegen auf ihren Schnitt, und
    #            der Abstand wuerde groesser. Offene Wege: Kopf, WAS DAS NICHT ABDECKT, (2).
    # WETTLAUF AN DER GRENZE: beide Stempel sind Zeiten von Dienstaufrufen. Der Takt (~20 s), die Meldung der Dose und der Weg vom Druck
    # zum Start an der Maschine (K1 der Suite: WM2 42 s, WM1 65 s vom Druck zum Schnitt - bis zum 30.09. entschied diese Asymmetrie
    # an der Grenze mit) zaehlen nicht mehr: 5:00 zwischen den Druecken ist gleichzeitig, 5:01 nicht - sofern der Laufbeleg der ersten
    # vor dem Schnitt von F liegt (b < schnitt, E1; sonst ist F nie die Zweite, gleich, wie weit die Druecke auseinander liegen).
    # Stabil ist die Frage fuer die STEMPEL: F wird bis zu ihrer Entscheidung in jedem Takt neu gefragt; ihr Stempel steht, solange sie
    # armed/scheduled ist (s.o.); der der ersten steht oder faellt (Gutschrift, Wahl loeschen), und dann gilt ihr Schnitt bzw.
    # Laufbeleg, der Abstand wird kleiner. Die Gegenrichtung ist ohne Folge, der Status klebt. Aus gleichzeitig wird dennoch "vor":
    # (1) mit einer neuen Wahl an F und neuem Wunsch (Korrektur, dieselbe Wahl mit Sperre nach der Stromfrist, Wahl loeschen und neu -
    # dann die bisherige Regel, Kopf, WAS DAS NICHT ABDECKT, (3)); (2) mit dem fruehen Signal an der ersten, solange sie noch laeuft
    # (nass/umladen im Lauf): gleichlauf_ladungen nimmt dann last_cycle_started_at, den Beginn ihres VORIGEN Laufs (geschrieben erst am
    # Laufende) - ist einer vermerkt, wird F die Zweite. (2) ist so seit Stufe 3, vom 30.09. unberuehrt und offen (Pruefbefund GERING
    # zu 353a849; ein anderer Laufbeleg dort aendert Schaltwege ausserhalb dieser Frage - eigene Runde).
    druck_f = gleichlauf_laden_druck(zeilen.get(f), schnitt)

    def abstand(k: str, b: float) -> float:
        z = zeilen.get(k)
        bisher = gleichlauf_beladen_um(z, b)
        if druck_f is None:
            return schnitt - bisher
        druck = gleichlauf_laden_druck(z, gleichlauf_lauf_schnitt(z, b), GLEICHLAUF_LADEN_FENSTER_ERSTE_S)
        return druck_f - (druck if druck is not None else bisher)

    vor = [(k, b) for k, b in ladungen if b is not None and b < schnitt
           and (k == tk or abstand(k, b) > GLEICHLAUF_GLEICHZEITIG_S)]
    if not vor:
        return None, None, None
    if len(ladungen) > 1:
        return "dritte_ladung", None, None
    return "vor", vor[0][0], vor[0][1]


def _gleichlauf_ts(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, tz=timezone.utc)


def gleichlauf_plan(
    geraete: list[dict[str, Any]], zeilen: dict[str, dict[str, Any]], programmzeilen: dict[tuple[str, str], dict[str, Any] | None],
    now_ts: float, aktiv: bool = True, sonne: Any = None,
) -> dict[str, Any]:
    """Stufe 3 vor der Geraeteschleife, nach kette_plan: der Zustandslauf jeder Waschmaschine (Kopf) - rein, alles aus den Zeilen.

    zeilen: der Stand NACH kette_plan (Schreiben und Wahlen eingemischt), programmzeilen {(Geraet, Programm): Zeile}. Schreibt nur
    die Spalten gleichlauf_* von Waschmaschinen in armed/scheduled - nie state, nie den Trockner, nie eine laufende Maschine.
    Rueckgabe {"schreiben": {Schluessel: Felder}}.
    """
    ordnung = [(device_key_for(g), g) for g in geraete if device_key_for(g)]
    profil = {k: str(g.get("profile") or "") for k, g in ordnung}
    handdauer = {k: g.get("manual_duration_slots_override") for k, g in ordnung}
    voreinst = {k: voreinstellungen_von(g) for k, g in ordnung}  # Stufe 3e
    zeilen = {k: dict(zeilen.get(k) or {}) for k, _g in ordnung}
    quellen = [k for k, _g in ordnung if kette_quelle(profil[k])]
    trockner = {k for k, _g in ordnung if kette_ziel(profil[k])}
    pz = programmzeilen or {}
    now = _gleichlauf_ts(now_ts)
    schreiben: dict[str, dict[str, Any]] = {}
    if not aktiv:
        return {"schreiben": schreiben}

    def setze(k: str, **felder: Any) -> None:
        schreiben.setdefault(k, {}).update(felder)
        zeilen[k].update(felder)

    def aus(k: str, grund: str) -> None:
        setze(k, gleichlauf_status="aus", gleichlauf_grund=grund, gleichlauf_geprueft_um=None)

    def prog(k: Any, pid: Any) -> dict[str, Any] | None:
        return pz.get((str(k), str(pid))) if k and pid else None

    for f in quellen:
        z = zeilen[f]
        st = z.get("gleichlauf_status")
        if str(z.get("state") or "") not in ("armed", "scheduled") or st in ("aus", "nicht_frei"):
            continue  # ausserhalb von armed/scheduled leert der Takt der Maschine (gleichlauf_nach_takt)
        automatik = z.get("manual_override") not in ("start", "run_now") and z.get("betriebsart") in (None, "automatik")
        tk = str(z.get("trocknen_geraet") or "")
        wunsch = z.get("trocknen_status") == "gewuenscht" and tk in trockner
        wprog = prog(f, gewaehltes_programm(z, now_ts))
        bloecke = planwerte(z, wprog, handdauer.get(f), voreinstellungen=voreinst[f])["bloecke"]
        planzeile = planungszeile(z, wprog)

        def rechnen(ds: float, tprog: dict[str, Any] | None, kappe: float) -> tuple[str | None, dict[str, Any], dict[str, Any] | None]:
            grund, werte = gleichlauf_freigabe(tprog, wprog, z.get("fortsetz_json"))
            if grund is not None:
                return grund, werte, None
            r = gleichlauf_rechnung(_gleichlauf_ts(ds + werte["d_min"] * 60.0), werte["w"], werte["p"], _gleichlauf_ts(kappe), now,
                                    bloecke, planzeile, profil[f], sonne, voreinstellungen=voreinst[f])
            return r["grund"], werte, r

        if st in GLEICHLAUF_AKTIV:
            if not automatik:
                aus(f, "hand")
            elif not wunsch:
                aus(f, "wunsch_weg")  # [Nicht trocknen], neue Wahl: der Grund ist weg - ein Block bleibt (<= Kappe), die Kappe auch
            elif st == "wartet":
                seit = _number(z.get("gleichlauf_seit")) or now_ts
                bis, kappe = _number(z.get("gleichlauf_halt_bis")), _number(z.get("gleichlauf_kappe_um"))
                vk = str(z.get("gleichlauf_vor") or "")
                v = zeilen.get(vk) or {}
                if bis is None or kappe is None or now_ts >= bis:
                    aus(f, "pausengrenze" if bis is None or kappe is None or bis >= kappe else "abend")
                elif vk in quellen and v.get("trocknen_geraet") == tk and v.get("trocknen_status") in ("gewuenscht", "nass", "umladen"):
                    if any(k != vk for k, _b in gleichlauf_ladungen(f, zeilen, quellen, tk, now_ts)):
                        aus(f, "dritte_ladung")
                    else:
                        setze(f, gleichlauf_geprueft_um=now_ts)  # B2: der Halt gilt in DIESEM Takt weiter
                else:
                    ds = kette_laufbeginn_nach(zeilen.get(tk), seit - GLEICHLAUF_LAUFBELEG_VORLAUF_S)
                    if ds is None:
                        aus(f, "kein_laufbeleg")
                    elif any(k != tk for k, _b in gleichlauf_ladungen(f, zeilen, quellen, tk, now_ts)):
                        aus(f, "dritte_ladung")
                    else:
                        grund, werte, r = rechnen(ds, prog(tk, gewaehltes_programm(zeilen.get(tk), now_ts)), min(kappe, bis))
                        if grund is not None or r is None:
                            aus(f, grund or "nicht_erlaubt")
                        else:
                            setze(f, gleichlauf_status="geplant", gleichlauf_grund=None, gleichlauf_trockner_start=ds,
                                  gleichlauf_ziel_um=ds + werte["d_min"] * 60.0, gleichlauf_start_um=r["start"].timestamp(),
                                  gleichlauf_geprueft_um=now_ts)
            else:
                start_um, ds = _number(z.get("gleichlauf_start_um")), _number(z.get("gleichlauf_trockner_start"))
                lauf = _gleichlauf_trocknerlauf(zeilen.get(tk))
                if (st == "geplant" and start_um is not None and ds is not None and now_ts < start_um
                        and (lauf is None or abs(lauf - ds) > 1.0)):
                    setze(f, gleichlauf_status="nachgefuehrt", gleichlauf_start_um=now_ts)  # EINMAL: der Trockner ist fertig
            continue
        schnitt = _number(z.get("laden_schnitt_at"))
        if not (wunsch and automatik and schnitt is not None):
            continue
        art, vk, vbeleg = gleichlauf_vorgaenger(f, zeilen, quellen, tk, now_ts)
        if art is None:
            continue  # nicht die Zweite (E1): Stufe 2, kein Zeichen
        if art == "dritte_ladung":
            setze(f, gleichlauf_status="nicht_frei", gleichlauf_grund="dritte_ladung")
            continue
        v = zeilen.get(vk) or {}
        tprog = prog(tk, gewaehltes_programm(zeilen.get(tk), now_ts)) if vk == tk else prog(tk, v.get("trocknen_programm"))
        grund, werte = gleichlauf_freigabe(tprog, wprog, z.get("fortsetz_json"))
        if grund is not None:
            setze(f, gleichlauf_status="nicht_frei", gleichlauf_grund=grund)
            continue
        kappe = gleichlauf_kappe(schnitt, werte["belegt_min"])
        letzter = gleichlauf_letzter_start(now, bloecke, planzeile, profil[f], voreinstellungen=voreinst[f])
        abend = letzter.timestamp() - GLEICHLAUF_RESERVE_MIN * 60.0 if letzter is not None else None
        if vk == tk or str(v.get("trocknen_status") or "") != "gewuenscht":
            ds_erwartet = vbeleg if vk == tk else now_ts
        else:
            dauer = erwartete_dauer(v, now_ts, prog(vk, gewaehltes_programm(v, now_ts)))["erwartet"]
            ds_erwartet = max(now_ts, (vbeleg or now_ts) + (dauer or 0.0) * 60.0)
        roh = _viertelstunde_ab(_gleichlauf_ts(ds_erwartet + (werte["d_min"] - werte["w"] - werte["p"]) * 60.0)).timestamp()
        frueh = gleichlauf_fruehester_start(now, bloecke, planzeile, profil[f], voreinstellungen=voreinst[f])
        if now_ts >= kappe or roh > kappe or frueh is None or frueh.timestamp() > kappe:
            # A5: ueber die Wartezeit nicht belegt (E3) - auch, wenn vor der Kappe gar kein Start erlaubt ist (Nacharbeit 29.09.)
            setze(f, gleichlauf_status="nicht_frei", gleichlauf_grund="pausengrenze")
            continue
        if abend is None or now_ts >= abend or (vk != tk and ds_erwartet >= abend):
            # A5: R3 waere schon beim Haltebeginn wahr, oder die Ladung davor wird erst nach dem Haltende fertig - der Halt endete
            # sicher ohne Gleichlauf (Nacharbeit 29.09.). Mit T schon laufend: heute kein Start mehr mit Reserve - Stufe 2
            setze(f, gleichlauf_status="nicht_frei", gleichlauf_grund="abend")
            continue
        halt = {"gleichlauf_grund": None, "gleichlauf_seit": now_ts, "gleichlauf_geprueft_um": now_ts, "gleichlauf_vor": vk,
                "gleichlauf_kappe_um": kappe, "gleichlauf_halt_bis": min(kappe, abend)}
        if vk != tk:
            setze(f, gleichlauf_status="wartet", **halt)
            continue
        grund, werte, r = rechnen(vbeleg, tprog, halt["gleichlauf_halt_bis"])  # T laeuft schon: EINMAL rechnen, jetzt (R3 nur in wartet)
        if grund is not None or r is None:
            setze(f, gleichlauf_status="nicht_frei", gleichlauf_grund=grund or "nicht_erlaubt")
            continue
        setze(f, gleichlauf_status="geplant", **halt, gleichlauf_trockner_start=vbeleg,
              gleichlauf_ziel_um=vbeleg + werte["d_min"] * 60.0, gleichlauf_start_um=r["start"].timestamp())
    return {"schreiben": schreiben}


def gleichlauf_nach_kette(
    besitzer: Any, store: Any, kette: list[dict[str, Any]], zeilen: dict[str, dict[str, Any]], now: datetime, aktiv: bool,
    sonne: Any, plan: dict[str, Any],
) -> dict[str, Any]:
    """B5 fuer Stufe 3: gleichlauf_plan nach kette_plan in kette_vor_schleife - mit EIGENEM try/except. Ein Fehler kostet den
    Gleichlauf dieses Takts (kein Stempel: der Halt endet im Schritt, B2), nie die Kette und nie den Takt der Geraete. Laedt die
    Programmzeilen nur, wenn eine Waschmaschine einen Laden-Schnitt oder einen Gleichlauf traegt. Gibt plan zurueck (ergaenzt)."""
    try:
        now_ts = now.timestamp()
        schreiben = plan.get("schreiben") if isinstance(plan.get("schreiben"), dict) else {}
        sicht = {k: {**(zeilen.get(k) or {}), **(schreiben.get(k) or {})} for k in zeilen}
        for k, (pid, zeit) in (plan.get("wahlen") or {}).items():
            if k in sicht:
                sicht[k].update(selected_program_id=pid, selected_program_at=zeit, last_selected_program_id=pid)
        quellen = [device_key_for(d) for d in kette if kette_quelle(d.get("profile")) and device_key_for(d)]
        if not any(_number((sicht.get(k) or {}).get("laden_schnitt_at")) is not None or (sicht.get(k) or {}).get("gleichlauf_status")
                   for k in quellen):
            return plan
        programmzeilen: dict[tuple[str, str], dict[str, Any] | None] = {}
        for d in kette:
            k = device_key_for(d)
            z = sicht.get(k) or {}
            paare = [(k, gewaehltes_programm(z, now_ts))]
            if kette_quelle(d.get("profile")):
                paare.append((z.get("trocknen_geraet"), z.get("trocknen_programm")))
            for gk, pid in paare:
                if gk and pid and (str(gk), str(pid)) not in programmzeilen:
                    programmzeilen[(str(gk), str(pid))] = store.get_program_state(str(gk), str(pid))
        gl = gleichlauf_plan(kette, sicht, programmzeilen, now_ts, aktiv, sonne)
        for k, felder in gl["schreiben"].items():
            schreiben.setdefault(k, {}).update(felder)
        plan["schreiben"] = schreiben
        return plan
    except Exception as fehler:  # noqa: BLE001 - B5: der Gleichlauf darf weder die Kette noch den Takt mitnehmen
        geraet_fehler_melden(besitzer, {"switch_entity_id": "gleichlauf"}, now.timestamp(), fehler)
        return plan


def gleichlauf_halt(
    stored: dict[str, Any] | None, now_ts: float, switch_is_on: bool = False, power_w: Any = None
) -> tuple[bool, str | None]:
    """B2/A2: haelt der Schritt in DIESEM Takt? (True, None) oder (False, Grund) - allein aus der Zeile: der Stempel der Aufloesung
    aus diesem Takt, R2/R3 an gleichlauf_halt_bis, R7 (Dose von Hand an, Leistung ab der Laufschwelle). Rein."""
    z = stored or {}
    if z.get("gleichlauf_status") != "wartet":
        return False, None
    geprueft = _number(z.get("gleichlauf_geprueft_um"))
    if geprueft is None or abs(now_ts - geprueft) > GLEICHLAUF_FRISCH_S:
        return False, "ohne_bestaetigung"
    bis, kappe = _number(z.get("gleichlauf_halt_bis")), _number(z.get("gleichlauf_kappe_um"))
    if bis is None or kappe is None or now_ts >= bis:
        return False, "pausengrenze" if bis is None or kappe is None or bis >= kappe else "abend"
    w = _number(power_w)
    if switch_is_on and w is not None and w >= _cycle_start_threshold_w(_number(z.get("standby_baseline_w")) or 0.0):
        return False, "hand"
    return True, None


def gleichlauf_schritt(
    stored: dict[str, Any] | None, bloecke: int, zeile: dict[str, Any], profile: str, now: datetime, switch_is_on: bool = False,
    power_w: Any = None, *, voreinstellungen: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Der armed-Zweig fuer den Gleichlauf - NACH Jetzt, Pause, Termin und Sonne morgen (die Zweigfolge gibt ihnen Vorrang), VOR
    der Automatik. wartet: halten (keine Zustandsaenderung, armed_at bleibt) oder None. geplant/nachgefuehrt: der Block ab
    max(gleichlauf_start_um, jetzt), wenn _termin_start_erlaubt (B3), sonst None. None: die Automatik plant, und gleichlauf_nach_takt
    setzt "aus" mit Grund und die Kappe (A1). Rein."""
    z = stored or {}
    if not kette_quelle(profile):
        return None
    st = z.get("gleichlauf_status")
    if st == "wartet":
        if gleichlauf_halt(z, now.timestamp(), switch_is_on, power_w)[0]:
            return {"plan_note": "waiting_for_dryer", "_plan_note": "waiting_for_dryer"}
        return None
    start_um = _number(z.get("gleichlauf_start_um"))
    if st not in ("geplant", "nachgefuehrt") or start_um is None:
        return None
    start = max(_gleichlauf_ts(start_um), dt_util.as_utc(now))
    if not _termin_start_erlaubt(start, bloecke, zeile, profile, voreinstellungen=voreinstellungen):
        return None
    return {
        "state": "scheduled",
        "scheduled_start_utc": start.isoformat(),
        "scheduled_end_utc": (start + timedelta(minutes=15 * bloecke)).isoformat(),
        "plan_note": GLEICHLAUF_NOTIZ,
        "plan_solar_kwh": None,
        "gleichlauf_start_um": start.timestamp(),
        "_plan_note": GLEICHLAUF_NOTIZ,
        "_plan_detail": {"gleichlauf_ziel_um": _als_iso(z.get("gleichlauf_ziel_um")),
                         "gleichlauf_trockner_start": _als_iso(z.get("gleichlauf_trockner_start")),
                         "gleichlauf_kappe_um": _als_iso(z.get("gleichlauf_kappe_um"))},
    }


def gleichlauf_zurueckholen(stored: dict[str, Any] | None, now_ts: float, manual_override: Any = None) -> bool:
    """A6: soll ein geplanter Block dieser Maschine zurueck nach armed? Nur aus der Automatik (nie ein Handbefehl, M9), nur bei
    wartet mit gueltigem Halt oder bei geplant/nachgefuehrt mit einem Block, der NICHT der Gleichlauf-Block ist - nie bei aus oder
    ohne Gleichlauf (B6). Im scheduled-Zweig VOR dem Zuenden gefragt; zurueckgeholt wird in gleichlauf_nach_takt. Rein."""
    z = stored or {}
    if manual_override in ("start", "run_now") or z.get("manual_override") in ("start", "run_now"):
        return False
    if z.get("betriebsart") not in (None, "automatik"):
        return False
    st = z.get("gleichlauf_status")
    if st == "wartet":
        return gleichlauf_halt(z, now_ts)[0]
    if st in ("geplant", "nachgefuehrt"):
        start_um = _number(z.get("gleichlauf_start_um"))
        geplant = _zeitpunkt(z.get("scheduled_start_utc"))
        return start_um is not None and not (z.get("plan_note") == GLEICHLAUF_NOTIZ and geplant is not None
                                             and abs(geplant.timestamp() - start_um) < 1.0)
    return False


def gleichlauf_fruehester_start(now: datetime, bloecke: int, zeile: dict[str, Any], profile: str, *, voreinstellungen: dict[str, Any] | None) -> datetime | None:
    """Der frueheste erlaubte Start ab jetzt: jetzt, wenn _termin_start_erlaubt, sonst die erste erlaubte Viertelstunde im Horizont
    TERMIN_HORIZONT_STUNDEN - dieselbe Frage wie der frueheste Start eines Termins, ohne dessen Termin. None: keiner. Rein."""
    jetzt = dt_util.as_utc(now)
    if _termin_start_erlaubt(jetzt, bloecke, zeile, profile, voreinstellungen=voreinstellungen):
        return jetzt
    kandidat, grenze = ceil_to_slot(jetzt), jetzt + timedelta(hours=TERMIN_HORIZONT_STUNDEN)
    while kandidat <= grenze:
        if _termin_start_erlaubt(kandidat, bloecke, zeile, profile, voreinstellungen=voreinstellungen):
            return kandidat
        kandidat = kandidat + timedelta(minutes=15)
    return None


def gleichlauf_kappe_takt(
    stored: dict[str, Any] | None, result: dict[str, Any], profile: str, now: datetime, manual_override: Any, bloecke: int,
    zeile: dict[str, Any], search_window_hours: Any, *, voreinstellungen: dict[str, Any] | None,
) -> dict[str, Any]:
    """A1 (B1): nach einem ECHTEN Halt (gleichlauf_seit vor diesem Takt) und dem Rueckfall ("aus") gilt fuer jeden automatischen
    Plan die Kappe: Start hinter gleichlauf_kappe_um, ein neu verankertes Fenster oder kein Block -> der frueheste erlaubte Start
    (hold_expired_earliest_start). Nie gegen einen Befehl (Jetzt, Pause, Termin, Sonne morgen), nie in der Sperre nach einem
    Fehlstart. Nur geaenderte Felder. Rein."""
    z = stored or {}
    now_ts = now.timestamp()
    kappe, seit = _number(z.get("gleichlauf_kappe_um")), _number(z.get("gleichlauf_seit"))
    if kappe is None or seit is None or seit >= now_ts:
        return {}
    if manual_override in ("start", "run_now", "pause") or z.get("betriebsart") not in (None, "automatik") or _in_retry_cooldown(z, now_ts):
        return {}
    nach = _kette_nach(z, result)
    start = _zeitpunkt(nach.get("scheduled_start_utc")) if nach.get("state") == "scheduled" else None
    if start is not None and start.timestamp() <= kappe + 0.5:
        fenster = _plan_window(profile, nach, now, _number(search_window_hours) or DEFAULT_SETTINGS["search_window_hours"],
                               needed_minutes=bloecke * 15.0 + _overrun_margin_minutes(zeile, profile, bloecke, voreinstellungen=voreinstellungen), voreinstellungen=voreinstellungen)
        if fenster is not None and not fenster[2]:
            return {}
    frueh = gleichlauf_fruehester_start(now, bloecke, zeile, profile, voreinstellungen=voreinstellungen)
    if frueh is None:
        return {}
    # Pruefung Anzeige 29.09.: "Lange genug gewartet - laeuft jetzt" stand neben "startet morgen um 08:00". Liegt der frueheste
    # erlaubte Start in der Zukunft, liegt er hinter der Ruhezeit (_termin_start_erlaubt: Fruehgrenze, Ruhewaechter) - eigene Kennung.
    notiz = "hold_expired_earliest_start" if frueh <= dt_util.as_utc(now) else GLEICHLAUF_NACH_RUHE
    return {"state": "scheduled", "scheduled_start_utc": frueh.isoformat(),
            "scheduled_end_utc": (frueh + timedelta(minutes=15 * bloecke)).isoformat(),
            "plan_note": notiz, "plan_solar_kwh": None, "_plan_note": notiz,
            "_plan_detail": {"gleichlauf_kappe_um": _als_iso(kappe), "gleichlauf_grund": nach.get("gleichlauf_grund"),
                             "verworfen": _als_iso(start.timestamp()) if start is not None else None}}


def _gleichlauf_ausgangsgrund(
    z: dict[str, Any], result: dict[str, Any], now: datetime, switch_is_on: bool, power_w: Any, bloecke: int,
    zeile: dict[str, Any], profile: str, *, voreinstellungen: dict[str, Any] | None,
) -> str | None:
    """Warum der Gleichlauf in diesem armed-Takt NICHT gewirkt hat - oder None, wenn nur ein Halt ohne Plan davorstand (Pause,
    Sperre nach Fehlstart): dann bleibt er. Rein."""
    st = z.get("gleichlauf_status")
    geplant = _kette_nach(z, result).get("state") == "scheduled"
    if st == "wartet":
        halten, grund = gleichlauf_halt(z, now.timestamp(), switch_is_on, power_w)
        if not halten:
            return grund
        return "vorrang" if geplant else None
    start_um = _number(z.get("gleichlauf_start_um"))
    if start_um is None:
        return "zurueck"
    if not _termin_start_erlaubt(max(_gleichlauf_ts(start_um), dt_util.as_utc(now)), bloecke, zeile, profile, voreinstellungen=voreinstellungen):
        return "nicht_erlaubt"
    return "vorrang" if geplant else None


def gleichlauf_nach_takt(
    stored: dict[str, Any] | None, result: dict[str, Any], profile: str, switch_is_on: bool, power_w: Any, now: datetime,
    manual_override: Any, bloecke: int, zeile: dict[str, Any], search_window_hours: Any, *, voreinstellungen: dict[str, Any] | None,
) -> dict[str, Any]:
    """Stufe 3 am Ende von _step_device, VOR kette_nach_takt: die Pausenmessung (fortsetzen_nach_takt) jedes Geraets, und an der
    Waschmaschine der Gleichlauf nach dem Schritt - leeren ausserhalb von armed/scheduled, die Rueckholung (A6), "aus" bei jeder
    anderen Rueckkehr nach armed (A3) und wenn der Schritt nicht wirkte, danach die Kappe (A1). Veraendert und gibt result zurueck."""
    z = stored or {}
    now_ts = now.timestamp()
    result.update(fortsetzen_nach_takt(z, result, now_ts))
    if not kette_quelle(profile):
        return result
    st = z.get("gleichlauf_status")
    vor = str(z.get("state") or "")
    nach = str(_kette_nach(z, result).get("state") or "")
    if nach not in ("armed", "scheduled"):
        if any(z.get(k) is not None for k in GLEICHLAUF_FELDER):
            result.update(gleichlauf_leer())
        return result
    if st not in GLEICHLAUF_AKTIV and st != "aus":
        return result
    if vor == "scheduled" and nach == "scheduled" and gleichlauf_zurueckholen(z, now_ts, manual_override):
        result.update(state="armed", scheduled_start_utc=None, scheduled_end_utc=None)
        if st == "wartet":
            result.update(plan_note="waiting_for_dryer", _plan_note="waiting_for_dryer")
        return result
    if vor == "scheduled" and nach == "armed" and st in ("geplant", "nachgefuehrt"):
        geplant = _zeitpunkt(z.get("scheduled_start_utc"))
        veraltet = geplant is not None and (now_ts - geplant.timestamp()) / 60.0 > STALE_PLAN_MAX_MINUTES
        grund = ("pause" if manual_override == "pause" else "veraltet" if veraltet
                 else "ruhe" if result.get("_plan_note") == "no_window" else "zurueck")
        result.update(gleichlauf_status="aus", gleichlauf_grund=grund)
        return result
    if vor != "armed":
        return result
    if st in GLEICHLAUF_AKTIV:
        gehalten = nach == "armed" and result.get("_plan_note") == "waiting_for_dryer"
        eigen = nach == "scheduled" and result.get("plan_note") == GLEICHLAUF_NOTIZ
        if gehalten or eigen:
            return result
        grund = _gleichlauf_ausgangsgrund(z, result, now, switch_is_on, power_w, bloecke, zeile, profile, voreinstellungen=voreinstellungen)
        if grund is None:
            return result
        result.update(gleichlauf_status="aus", gleichlauf_grund=grund, gleichlauf_geprueft_um=None)
    result.update(gleichlauf_kappe_takt({**z, **{k: v for k, v in result.items() if k.startswith("gleichlauf_")}}, result, profile,
                                        now, manual_override, bloecke, zeile, search_window_hours, voreinstellungen=voreinstellungen))
    return result


def gleichlauf_vorgezogen(zeile: dict[str, Any] | None, waschzeile: dict[str, Any] | None) -> bool | None:
    """Liegt der geplante Gleichlauf-Start VOR dem gerechneten (roh = floor15(Ziel - W - P), wie gleichlauf_rechnung) - also hat die
    Kappe, das Haltende am Abend, die Ruhezeit oder die Sonne ihn vorgezogen, und die Waesche ist eine Viertelstunde oder mehr vor
    dem Trockner fertig? None: nicht bestimmbar (W oder P fehlt). W und P wie gleichlauf_freigabe: das Waschprogramm (die
    Programmzeile der Lage) und der Fortsetzen-Beleg der Maschine - beide aendern sich erst mit ihrem naechsten Lauf. Rein."""
    z = zeile or {}
    start, ziel = _number(z.get("gleichlauf_start_um")), _number(z.get("gleichlauf_ziel_um"))
    w = _number((waschzeile or {}).get("learned_duration_minutes"))
    anlauf = fortsetzen_belegt(z.get("fortsetz_json"))["anlauf_max_s"]
    if start is None or ziel is None or not w or anlauf is None:
        return None
    roh = _viertelstunde_ab(_gleichlauf_ts(ziel - (w + anlauf / 60.0 + LADEN_TAKTRESERVE_MINUTEN) * 60.0)).timestamp()
    return start < roh - 0.5


def gleichlauf_anzeige_grund(grund: str | None, state: str, zeile: dict[str, Any] | None, waschzeile: Any = None) -> str | None:
    """Die Kennung, die die LAGE fuer den Grund zeigt (Pruefung Anzeige 29.09.) - plan_note selbst bleibt, die Schaltwege lesen es.
    Ohne Gleichlauf dieselbe Kennung (Stufe 2 Zeichen fuer Zeichen). Rein.

    waiting_for_dryer   nur, solange die Maschine wirklich wartet (armed); nach dem Halt - Jetzt, Hand, Pause mit Haltende - klebt
                        die Spalte bis zum naechsten Plan: dann gleichlauf_halt_vorbei. Der alte Trocknerhalt (Notiz dieses Takts in
                        armed, ohne Gleichlauf) bleibt, was er ist. In armed MIT Gleichlauf-Plan (geplant/nachgefuehrt: der Trockner
                        laeuft oder ist fertig) klebt sie aus dem Halt, weil kein Plan-Takt sie ueberschrieb (Pause im Halt, dann lief
                        der Trockner an): dort gilt der Plan wie bei gleichlauf (Nacharbeit 30.09., Pruefbefund GERING: es stand
                        "Wartet auf den Trockner", der Trockner lief seit 10:26). Der alte Trocknerhalt steht nie neben einem Plan.
    gleichlauf          armed/scheduled - geplant: vorgezogen -> gleichlauf_vor_trockner, nicht bestimmbar -> gleichlauf_start;
                        nachgefuehrt -> gleichlauf_nachgefuehrt (auch im Takt der Rueckholung, armed); sonst ("aus", der Block
                        bleibt stehen, etwa nach [Nicht trocknen]) -> gleichlauf_aufgehoben, in armed (kein Block mehr)
                        gleichlauf_halt_vorbei; im Lauf (die Spalten sind dann leer, "vorgezogen" ist nicht mehr bestimmbar) ->
                        gleichlauf_start NUR, wenn der Gleichlauf den Start getragen hat - dieselben Fragen, mit denen
                        gleichlauf_plan ihn aufhebt, an den Spalten, die der Lauf behaelt: Wunsch (trocknen_status gewuenscht - im
                        Lauf auch nass oder umladen: das fruehe Signal der Kaltstart-Regel setzt nass, solange die Maschine noch
                        laeuft, danach kann umladen folgen; N1 der Gegenprobe 30.09., der Wunsch ist dann nicht weg, er schreitet
                        fort; [Nicht trocknen] leert ihn), Automatik (betriebsart leer oder automatik; Jetzt und Termin setzen sie) und
                        FOXplugs hat eingeschaltet (scheduled_start_utc steht; ein Hand-An leert es). Sonst gleichlauf_halt_vorbei
                        (Nacharbeit 30.09., Pruefbefund GERING: nach [Nicht trocknen] oder Jetzt im Plan stand "abgestimmt auf den
                        Trockner")."""
    z = zeile or {}
    st = z.get("gleichlauf_status")
    if grund == "waiting_for_dryer":
        if not (state == "armed" and st in ("geplant", "nachgefuehrt")):
            return GLEICHLAUF_HALT_VORBEI if state in ("scheduled", "running") or (state == "armed" and st == "aus") else grund
        grund = GLEICHLAUF_NOTIZ  # armed mit Plan: die Lage zeigt den Plan
    if grund != GLEICHLAUF_NOTIZ:
        return grund
    if state == "running":
        getragen = (z.get("trocknen_status") in ("gewuenscht", "nass", "umladen") and z.get("betriebsart") in (None, "automatik")
                    and bool(z.get("scheduled_start_utc")))
        return GLEICHLAUF_START if getragen else GLEICHLAUF_HALT_VORBEI
    if state not in ("armed", "scheduled"):
        return grund
    if st == "nachgefuehrt":
        return GLEICHLAUF_NACHGEFUEHRT
    if st != "geplant":
        return GLEICHLAUF_AUFGEHOBEN if state == "scheduled" else GLEICHLAUF_HALT_VORBEI
    vorgezogen = gleichlauf_vorgezogen(z, waschzeile)
    return grund if vorgezogen is False else GLEICHLAUF_VOR_TROCKNER if vorgezogen else GLEICHLAUF_START


def gleichlauf_stufe_text(text: Any, anzeige: Any, state: str, zeile: dict[str, Any] | None) -> Any:
    """stufe_text in armed mit Gleichlauf (Pruefung Anzeige 29.09.: im Halt stand "Start erkannt - sucht das Fenster" - FOXplugs sucht
    kein Fenster, es haelt): im Halt GLEICHLAUF_HALT_STUFE_TEXT, mit Gleichlauf-Plan (Takt der Rueckholung, Pause)
    GLEICHLAUF_PLAN_STUFE_TEXT. Sonst der Satz, wie er ist. Rein."""
    st = (zeile or {}).get("gleichlauf_status")
    if anzeige == "wartet" and state == "armed" and st in GLEICHLAUF_AKTIV:
        return GLEICHLAUF_HALT_STUFE_TEXT if st == "wartet" else GLEICHLAUF_PLAN_STUFE_TEXT
    return text


def gleichlauf_lage(kl: dict[str, Any], state: str, zeile: dict[str, Any] | None, now_ts: float, waschzeile: Any = None) -> dict[str, Any]:
    """Die Lage des Gleichlaufs an der Waschmaschine (Karte unveraendert): trocknen.gleichlauf fuer die Diagnose und ein Zusatz am
    status_text des Wunsches - wartet (bis), geplant (Start, fertig mit dem Trockner ca.; vorgezogen oder nicht bestimmbar: Trockner
    fertig ca.; nachgefuehrt: Trockner schon fertig), aus nach einem echten Halt (Grund). nicht_frei zeigt nichts. waschzeile: die
    Programmzeile der Lage (gleichlauf_vorgezogen). Rein."""
    z = zeile or {}
    st = z.get("gleichlauf_status")
    tr = kl.get("trocknen") if isinstance(kl, dict) else None
    if not st or not isinstance(tr, dict):
        return kl

    def uhr(ts: Any) -> str | None:
        wert = _number(ts)
        return dt_util.as_local(_gleichlauf_ts(wert)).strftime("%H:%M") if wert is not None else None

    grund = z.get("gleichlauf_grund")
    vorgezogen = gleichlauf_vorgezogen(z, waschzeile) if st == "geplant" else None
    info = {"status": st, "grund": grund, "start": _als_iso(z.get("gleichlauf_start_um")), "ziel": _als_iso(z.get("gleichlauf_ziel_um")),
            "bis": _als_iso(z.get("gleichlauf_halt_bis")), "kappe": _als_iso(z.get("gleichlauf_kappe_um")),
            "trockner_start": _als_iso(z.get("gleichlauf_trockner_start")), "vorgezogen": vorgezogen}
    zusatz = ""
    if st == "wartet" and state == "armed" and uhr(z.get("gleichlauf_halt_bis")):
        zusatz = f" · wartet auf den Trocknerstart (bis {uhr(z.get('gleichlauf_halt_bis'))})"
    elif st == "nachgefuehrt" and state in ("armed", "scheduled") and uhr(z.get("gleichlauf_start_um")):
        zusatz = f" · Gleichlauf: Trockner schon fertig, Start {uhr(z.get('gleichlauf_start_um'))}"  # das alte Ziel ist vorbei
    elif st == "geplant" and state in ("armed", "scheduled") and uhr(z.get("gleichlauf_start_um")):
        zusatz = f" · Gleichlauf: Start {uhr(z.get('gleichlauf_start_um'))}"
        if uhr(z.get("gleichlauf_ziel_um")):
            wort = "fertig mit dem Trockner" if vorgezogen is False else "Trockner fertig"
            zusatz += f", {wort} ca. {uhr(z.get('gleichlauf_ziel_um'))}"
    elif st == "aus" and _number(z.get("gleichlauf_seit")) is not None:
        zusatz = " · kein Gleichlauf: " + GLEICHLAUF_GRUND_KURZ.get(str(grund), str(grund))
    neu = {**tr, "gleichlauf": info}
    if zusatz and tr.get("status") == "gewuenscht":
        neu["status_text"] = str(tr.get("status_text") or "") + zusatz
    return {**kl, "trocknen": neu}


def gleichlauf_frist_bis(frist: str | None, state: str, zeile: dict[str, Any] | None) -> str | None:
    """frist_bis der Lage: waehrend des Halts das Ende des Halts (gleichlauf_halt_bis) statt der Wartefrist ab armed_at; in armed mit
    Gleichlauf-Plan (geplant/nachgefuehrt: Takt der Rueckholung, Pause) der geplante Start (gleichlauf_start_um) - die Wartefrist der
    Sonnensuche entscheidet dann nichts (Nacharbeit 30.09., Pruefbefund GERING: neben "Start 11:00" stand "Wartefrist bis" morgen
    09:06). Rein."""
    z = zeile or {}
    st = z.get("gleichlauf_status")
    bis = _number(z.get("gleichlauf_halt_bis" if st == "wartet" else "gleichlauf_start_um"))
    if state == "armed" and st in GLEICHLAUF_AKTIV and bis is not None:
        return dt_util.utc_from_timestamp(bis).isoformat()  # dasselbe Format wie warte_frist_bis
    return frist


# ======================================================================
# 01.10.2026: DER HAUPTSCHALTER "FOXplugs Ein/Aus" (foxplugs_active) - HANDBETRIEB STATT EINFRIEREN
#
# Betreiber 01.10.2026: ein Hauptschalter; an verhaelt sich FOXplugs wie bisher, aus regelt es nichts, alle verbundenen
# Geraete werden eingeschaltet und jedes wird wieder von Hand geschaltet und gestartet. Dazu seine Entscheide vom selben Tag:
#   E1 Ausschalten: ohne Nachfrage alles einschalten - ein wartender Lauf startet dann eben.
#   E2 Meldungen: weiter melden - FOXplugs misst und lernt weiter, Fertigmeldung und Sperrbildschirm laufen, aber KEIN Schalten.
#   E3 Wiedereinschalten: Laeufe uebernehmen, ruhende aus - ein Handlauf wird NIE abgeschnitten; ruhende Geraete gehen erst aus,
#      wenn sicher nichts laeuft.
# BIS HIERHER (Befund 01.10.2026) fror AUS nur ein: kein Schaltaufruf mehr, aber auch nichts losgelassen, keine Zeile geschrieben,
# und beim Wiedereinschalten konnten Sperre, eingefrorene Laden-Wartezeit und Laufklammer einen in der AUS-Zeit von Hand
# gestarteten Lauf abschneiden. Bericht und Belege: docs/foxplugs_hauptschalter_2026-10-01.md.
#
# DIE REGEL, in vier Saetzen:
#   AUS-Uebergang (hauptschalter_aus_felder)  jede Zeile eines Programmgeraets verliert ihren Auftrag (Befehl, Laden-Wartezeit,
#            Plan, Fehlstartzaehler, Wunsch "danach trocknen", Gleichlauf - Betriebsart, Termin und Sonne morgen leert danach
#            betriebsart_nach_takt, die EINE Regel dafuer, sobald kein Auftrag mehr lebt); armed/scheduled
#            und "Dose an, Programm nicht angefangen" werden idle. Ein laufender Lauf bleibt ein Lauf (running bzw. Handlauf-
#            Merker), ohne Laufklammer. Die Programmwahl bleibt nur, wo die Maschine fuer sie beladen ist oder laeuft.
#   Einschalten (hauptschalter_einschalten)  jede Dose eines Programmgeraets - auch eines nicht freigegebenen - bekommt EINMAL
#            ein turn_on, und nur, wenn sie bestaetigt AUS liest; eine unerreichbare, sobald sie liest (F2). Danach ist sie
#            Hand-Sache: ein Hand-Aus bleibt aus. (Pumpe, Ladegeraet und Dauerlaeufer blieben, wie sie waren; sie sind seit
#            Stufe 3b weg.)
#   Handbetrieb (hauptschalter_nach_schritt)  der Takt laeuft weiter (Messen, Laufbeginn/-ende, Lernen, Fertigmeldung, Lage),
#            sein Schaltwunsch wird verworfen; die Sperre greift nicht (sperre_lage). Befehle lehnt die Bedienung ab ("aus").
#   Wiedereinschalten (hauptschalter_ein_felder, hauptschalter_uebernahme_haelt)  ein laufender Lauf wird uebernommen, die
#            Laufklammer zaehlt ab EIN; die Sperre schaltet NICHT AB, bis sicher nichts laeuft - die Dose hat seit EIN mindestens
#            die Anlaufkarenz des Profils gesehen UND war am Stueck hauptschalter_ruhe_grenze_min lang ruhig (mit Lesung, ohne
#            Luecke, ohne Merker, unter der Merkerschwelle oder bestaetigt aus). Die Ruhe aus dem Handbetrieb zaehlt mit. Endet die
#            Uebernahme, schaltet die Sperre eine ruhende Dose ab (E3 "ruhende aus") - eine Dose OHNE Sperre bleibt, wie sie ist:
#            Hand-Sache wie heute (Urteil 01.10.2026, unten).
#
# WARUM DIESES FENSTER "SICHER" IST: R ist die laengste Laufdauer, die dieses Geraet kennt (Nenndauer jedes seiner Programme,
# laengster gemessener Lauf, gelernte Dauer, Boden der Sperre 20 min) plus Haltezeit und Anlaufkarenz - dieselbe Marge, mit
# der der Planer einen Lauf vor die Ruhezeit legt (_overrun_margin_minutes). Ein Lauf, der zu einem Zeitpunkt t noch laeuft,
# hat hoechstens R vorher begonnen und zeigt innerhalb der Anlaufkarenz eine Lesung ueber der Merkerschwelle. War die Dose
# ueber [t - R, t] ruhig, hat also kein Lauf mehr als die Anlaufkarenz vor t begonnen; die Laeufe der letzten Anlaufkarenz
# sind wegen "seit EIN mindestens die Anlaufkarenz" nach EIN begonnen - fuer sie gilt die Sperre wie heute. Der Wassereinlauf
# der Spuelmaschine (0-3 W, gemessen bis 3,4 min) liegt innerhalb der 20 min Karenz; lange Innenpausen (WM1 37,8 min) liegen
# innerhalb R, weil sie in einem Lauf liegen. Eine Ruhe am Stueck aus dem Handbetrieb zaehlt nur mit Lesungen ohne Luecke
# (ENDE_BEOBACHTUNG_LUECKE_S) - ein HA-Neustart setzt sie zurueck.
#
# URTEIL 01.10.2026 (Pruefbefund ERNST, nachgefahren): bis hierher schaltete das Ende der Uebernahme auch eine Dose OHNE Sperre
# ab (hauptschalter_ruhend_an). Der Satz "fuer sie gilt die Sperre wie heute" traegt dort nicht: ohne Sperre schaltet HEUTE
# nichts eine ruhende AN-Dose ab. Ein Handstart ohne Wahl kurz vor dem Ende der Uebernahme, im Anlauf unter der Merkerschwelle
# (Wassereinlauf 2 W), wurde abgeschnitten - Spuelmaschine bei EIN + 20 min, Waschmaschine bei EIN + 15 min. "Sicher nichts
# laeuft" ist an der Leistung ALLEIN nie zu haben: ein Start in den letzten Minuten vor jedem Zeitpunkt ist im Anlauf von
# Bereitschaft nicht zu trennen ("keine Leistungsschwelle trennt das von Bereitschaft, nur Gedaechtnis", Nachtrag 12.09.).
# Die Sperre nimmt diese Grenze in Kauf, weil der Betreiber sie mit ihr gewaehlt hat (ohne Wahl kein Strom, Geltungsbereich
# 12.09.: "ein Programmstart, der beim Takt noch unter _arm_cutoff_threshold_w liegt"). Ohne Sperre gibt es diese Wahl nicht -
# deshalb dort kein Aus: "ruhende aus" gilt, wo die Sperre scharf ist; jede andere Dose ist nach EIN Hand-Sache wie heute.
#
# WAS DAS NICHT ABDECKT (Geltungsbereich):
#   - eine Startzeitvorwahl am Geraet (Startverzoegerung bei ~1 W): sie ist an der Leistung nicht von Bereitschaft zu trennen;
#     ist sie laenger als R, schaltet die Sperre nach R ab. Dieselbe Grenze wie heute bei jeder Hand-Ein-Dose mit Sperre.
#   - ein Programm, das laenger laeuft als jede bekannte Dauer plus Marge, oder eine zu kurz eingetragene Nenndauer.
#   - ein Handlauf ohne Wahl wird nicht AN SEINEM ENDE abgeschaltet (A2 verlangt eine Wahl); mit Sperre geht die Dose R nach
#     der letzten Aktivitaet aus ("ruhende aus"), ohne Sperre bleibt sie an. Die Uebernahme haelt, bis die Dose R am Stueck
#     MIT Lesung ruhig war: jede Lesung ohne Wert (unavailable) beginnt die Ruhe neu. Auf der Anlage liest die Spuelmaschine
#     im Median nur 26 min am Stueck (Recorder 7 Tage, Pruefbericht 01.10.) - die Sperre bleibt nach EIN dort also Stunden
#     bis Tage ausgesetzt, die Dose so lange an (Bereitschaft p99 <= 3,0 W). Sicher (es wird nichts geschnitten), aber kein
#     "hoechstens R".
#   - der alte Dienst set_foxplugs_program nimmt im Handbetrieb weiter eine Wahl (ohne Auftrag); sie etikettiert dann den
#     naechsten Handlauf. Er schaltet nichts.
# ======================================================================
HAUPTSCHALTER_PROFILE = PROGRAMMGERAETE
HANDBETRIEB_TEXT = "FOXplugs aus - Handbetrieb"
HAUPTSCHALTER_AUS_SEIT = "hauptschalter_aus_seit"  # Schluessel in foxplugs_meta: nur fuer die Lage (handbetrieb_seit)
HAUPTSCHALTER_SPALTEN = ("hs_aus_seit", "hs_einschalten_offen", "hs_uebernahme_at", "hs_uebernahme_min", "hs_ruhe_seit",
                         "hs_ruhe_gesehen_at")
# Was der AUS-Uebergang leert: alles, was nach dem Wiedereinschalten von selbst schalten koennte - und nichts Gelerntes.
HAUPTSCHALTER_AUFTRAG_FELDER = ("manual_override", "arm_requested_at", "armed_at", "laden_schnitt_at", "einschalten_offen_seit",
                                "einschalten_versuche", "failed_start_count", "last_failed_start_at")
HAUPTSCHALTER_BEFEHLE = ("start", "pause", "arm", "run_now")


def _hs_geaendert(zeile: dict[str, Any], neu: dict[str, Any]) -> dict[str, Any]:
    """Nur die Felder, die sich aendern - die hs_-Spalten immer (sie tragen den Uebergang selbst)."""
    return {k: v for k, v in neu.items() if k in HAUPTSCHALTER_SPALTEN or zeile.get(k) != v}


def hauptschalter_zeile_ein(zeile: dict[str, Any] | None) -> bool:
    """Steht diese Zeile NICHT im Handbetrieb? Die Zeilenfrage der Sperre (sperre_lage) - ein Merkmal der Zeile, nicht der Option."""
    return _number((zeile or {}).get("hs_aus_seit")) is None


def hauptschalter_seit(store: Any, aktiv: bool) -> str | None:
    """handbetrieb_seit fuer die Lage (ISO) - gesetzt beim ersten AUS-Takt, geleert beim ersten EIN-Takt. Nur Anzeige.

    In foxplugs_meta, damit es einen Neustart uebersteht (F6). Bei EIN eine Leseabfrage je Takt, sonst nichts.
    """
    alt = meta_lesen(store, HAUPTSCHALTER_AUS_SEIT)
    if aktiv:
        if alt is not None:
            meta_setzen(store, HAUPTSCHALTER_AUS_SEIT, None)
        return None
    if alt is None:
        alt = dt_util.utcnow().isoformat()
        meta_setzen(store, HAUPTSCHALTER_AUS_SEIT, alt)
    return alt


def hauptschalter_frisch(besitzer: Any, aktiv_im_takt: bool, device: dict[str, Any] | None = None, service: str | None = None) -> bool:
    """F3: steht der Hauptschalter JETZT noch so, wie der Takt ihn zu Beginn gelesen hat? Vor JEDEM Schaltaufruf gefragt.

    Der Takt liest die Option einmal (async_update) und rechnet dann im Executor; ein Umlegen dazwischen sah er bis hierher
    nicht und schaltete noch einmal. Gelesen wird die Option des Eintrags, nicht eine Kopie. Ohne Eintrag (Pruefstand ohne
    ConfigEntry) gilt der Wert des Takts.
    """
    entry = getattr(besitzer, "_entry", None)
    if entry is None:
        return True
    jetzt = _bool_setting(_foxplugs_config(entry), "foxplugs_active")
    if jetzt == aktiv_im_takt:
        return True
    _LOGGER.info(
        "FOXplugs: Hauptschalter waehrend des Takts umgelegt (%s -> %s) - %s fuer %s unterlassen",
        "ein" if aktiv_im_takt else "aus", "ein" if jetzt else "aus", service or "Schalten",
        (device or {}).get("name") or (device or {}).get("switch_entity_id") or "?",
    )
    return False


def hauptschalter_aus_felder(zeile: dict[str, Any] | None, now_ts: float) -> dict[str, Any]:
    """Der AUS-Uebergang einer Zeile (F1) - nur geaenderte Felder plus die hs_-Spalten. Rein.

    Leert den Auftrag (HAUPTSCHALTER_AUFTRAG_FELDER, Wunsch "danach trocknen", Gleichlauf; die Betriebsart leert der Takt danach
    selbst, betriebsart_nach_takt); armed/scheduled und "running ohne
    Laufbeginn" werden idle samt Plan. Ein running MIT Laufbeginn bleibt ein Lauf, ohne powered_at: die Laufklammer zaehlt im
    Handbetrieb nicht, und der Energiezaehler laeuft ohne Anker weiter (_accumulate_cycle_energy setzt nur bei einem Anker
    zurueck). Die Programmwahl bleibt, wo die Maschine fuer sie beladen ist oder laeuft (armed, scheduled, running,
    Laden-Wartezeit, Handlauf) - sie ist das Etikett DIESES Laufs; sonst geht sie.
    """
    z = zeile or {}
    state = str(z.get("state") or "")
    beginn = _number(z.get("cycle_started_at"))
    neu: dict[str, Any] = {
        "hs_aus_seit": now_ts, "hs_einschalten_offen": now_ts, "hs_uebernahme_at": None, "hs_uebernahme_min": None,
        "hs_ruhe_seit": None, "hs_ruhe_gesehen_at": None,
        **dict.fromkeys(HAUPTSCHALTER_AUFTRAG_FELDER), **kette_wunsch_leer(), **kette_trockner_leer(), **gleichlauf_leer(),
    }
    beladen = state in ("armed", "scheduled", "running") or _number(z.get("arm_requested_at")) is not None or handlauf_laeuft(z)
    if state in ("armed", "scheduled") or (state == "running" and beginn is None):
        neu.update(state="idle", scheduled_start_utc=None, scheduled_end_utc=None, powered_at=None, cycle_started_at=None,
                   below_baseline_since=None, plan_note=None, plan_solar_kwh=None, **dict.fromkeys(HANDLAUF_ENERGIE_SPALTEN))
    elif state == "running":
        neu.update(powered_at=None, scheduled_start_utc=None, scheduled_end_utc=None)
    if not beladen:
        neu.update(selected_program_id=None, selected_program_at=None)
    return _hs_geaendert(z, neu)


def hauptschalter_ruhe_grenze_min(
    zeile: dict[str, Any] | None, programmzeilen: dict[str, dict[str, Any]] | None, programme: list[dict[str, Any]] | None,
    profile: str, *, voreinstellungen: dict[str, Any] | None,
) -> float:
    """R: wie lange eine Dose nach dem Wiedereinschalten am Stueck ruhig sein muss, bis die Sperre abschalten darf. Rein.

    Die laengste Laufdauer, die dieses Geraet kennt - Nenndauer (dauer_min_bis) jedes seiner Programme, laengster gemessener
    Lauf und gelernte Dauer je Programm und je Geraet, Boden sperre_ruhe_grenze_min -, dazu die Marge des Planers
    (_overrun_margin_minutes ohne Ueberhang: Haltezeit plus Anlaufkarenz). Begruendung im Kopf des Abschnitts.
    """
    z = zeile or {}
    werte = [_number(z.get("learned_duration_minutes")) or 0.0]
    werte += [d / 60.0 for d in _load_cycles(z.get("cycles_logged_json"))]
    for pz in (programmzeilen or {}).values():
        werte.append(_number((pz or {}).get("learned_duration_minutes")) or 0.0)
        werte += [d / 60.0 for d in _load_cycles((pz or {}).get("cycles_logged_json"))]
    for p in programme or []:
        werte.append(_number((p or {}).get("dauer_min_bis")) or 0.0)
    return round(max(max(werte), sperre_ruhe_grenze_min(None)) + _overrun_margin_minutes(None, profile, voreinstellungen=voreinstellungen), 1)


def hauptschalter_ein_felder(zeile: dict[str, Any] | None, now_ts: float, grenze_min: float) -> dict[str, Any]:
    """Der EIN-Uebergang einer Zeile (F5, E3) - nur geaenderte Felder plus die hs_-Spalten. Rein.

    Beginnt die Uebernahme (hs_uebernahme_at, R in hs_uebernahme_min); die Ruhe aus dem Handbetrieb (hs_ruhe_seit) bleibt
    stehen und zaehlt. Eine Laden-Wartezeit (arm_requested_at) entsteht nur im Takt und kann aus dem Handbetrieb nicht
    kommen; sie wird trotzdem geleert. Ein BEFEHL (manual_override) bleibt (Urteil 01.10.2026, Pruefbefund GERING): jeder
    AUS-Takt leert ihn vor dem Schritt, und beide Dienste lehnen bei AUS ab - steht hier einer, hat ein Dienst ihn NACH dem
    Umlegen auf EIN angenommen ("angenommen" geantwortet), und er gilt. Bis hierher ging er still verloren.
    Ein running mit Laufbeginn bekommt powered_at ab der letzten Messung (energy_sample_at, sonst jetzt): die Laufklammer
    zaehlt ab EIN statt ab einem Einschalten vor der AUS-Zeit, und der Energiezaehler setzt nicht zurueck (sein Anker liegt
    dann nicht nach der letzten Messung). Ein running ohne Laufbeginn oder ein armed/scheduled - im Handbetrieb nicht
    entstehbar, eine Altlast - wird idle.
    """
    z = zeile or {}
    state = str(z.get("state") or "")
    neu: dict[str, Any] = {
        "hs_aus_seit": None, "hs_einschalten_offen": None, "hs_uebernahme_at": now_ts, "hs_uebernahme_min": float(grenze_min),
        "arm_requested_at": None,
    }
    if state in ("armed", "scheduled") or (state == "running" and _number(z.get("cycle_started_at")) is None):
        neu.update(state="idle", scheduled_start_utc=None, scheduled_end_utc=None, powered_at=None)
    elif state == "running":
        neu.update(powered_at=_number(z.get("energy_sample_at")) or now_ts)
    return _hs_geaendert(z, neu)


def hauptschalter_einschalten(
    besitzer: Any, device: dict[str, Any], switch_is_on: bool, switch_confirmed_off: bool, dry_run: bool
) -> bool:
    """Das EINE Einschalten beim Ausschalten (F1, E1) und das nachgeholte einer unerreichbaren Dose (F2). True heisst erledigt.

    Erledigt ist es, sobald die Dose AN liest (dann ohne Befehl) oder ein turn_on ohne Fehler zurueckkam. Liest sie weder an
    noch aus (unavailable), wird gewartet. Vor dem Befehl die Option frisch (hauptschalter_frisch): ist FOXplugs inzwischen
    wieder EIN, wird nicht geschaltet - der EIN-Uebergang leert den Merker.
    """
    entity_id = str(device.get("switch_entity_id") or "")
    name = device.get("name") or entity_id
    if switch_is_on:
        return True
    if not switch_confirmed_off or not hauptschalter_frisch(besitzer, False, device, "turn_on"):
        return False
    if dry_run:
        _LOGGER.info("[DRY RUN] FOXplugs would %s %s (%s) - Hauptschalter aus", "turn_on", name, entity_id)
        return True
    try:
        besitzer._hass.services.call("switch", "turn_on", {"entity_id": entity_id}, blocking=True)
    except Exception as fehler:  # noqa: BLE001 - nicht erledigt, der naechste Takt versucht es wieder
        _LOGGER.warning("FOXplugs aus: %s liess sich nicht einschalten (%s) - neuer Versuch im naechsten Takt", name, fehler)
        return False
    _LOGGER.info("FOXplugs aus: %s eingeschaltet - ab jetzt Handbetrieb, FOXplugs schaltet diese Dose nicht mehr", name)
    return True


def hauptschalter_vor_schritt(
    besitzer: Any, store: Any, device: dict[str, Any], device_key: str, aktiv: bool, dry_run: bool,
    switch_is_on: bool, switch_confirmed_off: bool,
) -> dict[str, Any] | None:
    """Die Geraetezeile fuer diesen Takt - mit den Uebergaengen des Hauptschalters. Bei EIN ohne Uebergang: nur das Lesen.

    AUS: beim ersten AUS-Takt der Zeile hauptschalter_aus_felder (geloggt, was geleert wurde), danach ein im Handbetrieb
    geschriebener Befehl geleert (er wirkt nicht), dann das offene Einschalten. EIN: beim ersten EIN-Takt nach AUS
    hauptschalter_ein_felder. Nur Programmgeraete; alle anderen Zeilen gehen unberuehrt durch.
    """
    zeile = store.get_device_state(device_key)
    profile = str(device.get("profile") or "")
    if profile not in HAUPTSCHALTER_PROFILE:
        return zeile
    z = zeile or {}
    name = device.get("name") or device_key
    if aktiv:
        if hauptschalter_zeile_ein(z):
            return zeile
        now_ts = dt_util.utcnow().timestamp()
        grenze = hauptschalter_ruhe_grenze_min(z, store.all_program_states(device_key), programmliste(device_key), profile, voreinstellungen=voreinstellungen_von(device))
        neu = hauptschalter_ein_felder(z, now_ts, grenze)
        store.set_device_state(device_key, **neu)
        _LOGGER.info(
            "FOXplugs wieder ein: %s - Uebernahme: ein laufender Lauf laeuft weiter; die Sperre schaltet erst ab, wenn die Dose"
            " %.0f min am Stueck ruhig war (geleert: %s)", name, grenze,
            ", ".join(sorted(k for k in neu if k not in HAUPTSCHALTER_SPALTEN and z.get(k) is not None)) or "nichts",
        )
        return store.get_device_state(device_key)
    now_ts = dt_util.utcnow().timestamp()
    neu = {}
    if hauptschalter_zeile_ein(z):
        neu = hauptschalter_aus_felder(z, now_ts)
        _LOGGER.info(
            "FOXplugs aus: %s im Handbetrieb (Zustand %s -> %s) - geleert: %s%s", name, z.get("state"), neu.get("state", z.get("state")),
            ", ".join(sorted(k for k in neu if k not in HAUPTSCHALTER_SPALTEN and z.get(k) is not None)) or "nichts",
            f"; betriebsart {z.get('betriebsart')} endet mit dem Auftrag (betriebsart_nach_takt)" if z.get("betriebsart") else "",
        )
    elif z.get("manual_override") is not None:
        neu = {"manual_override": None}
        _LOGGER.info("FOXplugs aus: Befehl %s fuer %s im Handbetrieb verworfen", z.get("manual_override"), name)
    if neu:
        store.set_device_state(device_key, **neu)
        z = {**z, **neu}
    if _number(z.get("hs_einschalten_offen")) is not None and hauptschalter_einschalten(
            besitzer, device, switch_is_on, switch_confirmed_off, dry_run):
        store.set_device_state(device_key, hs_einschalten_offen=None)
    return store.get_device_state(device_key)


def hauptschalter_uebernahme_haelt(zeile: dict[str, Any] | None, profile: str, now_ts: float, *, voreinstellungen: dict[str, Any] | None) -> bool:
    """Haelt die Uebernahme nach dem Wiedereinschalten die Sperre noch vom Abschalten ab? Rein; Regel im Kopf des Abschnitts."""
    z = zeile or {}
    ein = _number(z.get("hs_uebernahme_at"))
    if ein is None:
        return False
    if now_ts - ein < _startup_grace_s(profile, voreinstellungen=voreinstellungen):
        return True
    seit, gesehen = _number(z.get("hs_ruhe_seit")), _number(z.get("hs_ruhe_gesehen_at"))
    if seit is None or gesehen is None or now_ts - gesehen > ENDE_BEOBACHTUNG_LUECKE_S:
        return True
    return (now_ts - seit) / 60.0 < (_number(z.get("hs_uebernahme_min")) or sperre_ruhe_grenze_min(None))


def hauptschalter_ruhe_felder(
    stored: dict[str, Any] | None, result: dict[str, Any] | None, switch_is_on: bool, switch_confirmed_off: bool,
    power_w: float | None, now_ts: float,
) -> dict[str, Any]:
    """Die Ruhe am Stueck nach DIESEM Takt (hs_ruhe_seit, hs_ruhe_gesehen_at) - nur geaenderte Felder. Rein.

    Ruhig heisst: eine Lesung (bestaetigt aus, oder an mit Leistung), idle oder Einlernen ohne Laufbeginn, kein Handlauf-
    Merker, Leistung unter _arm_cutoff_threshold_w (der Merkerschwelle). Keine Lesung oder etwas laeuft: zurueck auf None.
    Eine Luecke ueber ENDE_BEOBACHTUNG_LUECKE_S seit der letzten ruhigen Lesung beginnt die Ruhe neu.
    """
    z0 = stored or {}
    z = {**z0, **{k: v for k, v in (result or {}).items() if not k.startswith("_")}}
    lesung = switch_confirmed_off or (switch_is_on and power_w is not None)
    laeuft = (str(z.get("state") or "") not in ("idle", "calibrating_standby", "calibrating_learning")
              or handlauf_laeuft(z) or _number(z.get("cycle_started_at")) is not None
              or (switch_is_on and power_w is not None and power_w >= _arm_cutoff_threshold_w(_number(z.get("standby_baseline_w")) or 0.0)))
    if not lesung or laeuft:
        neu: dict[str, Any] = {"hs_ruhe_seit": None, "hs_ruhe_gesehen_at": None}
    else:
        seit, gesehen = _number(z0.get("hs_ruhe_seit")), _number(z0.get("hs_ruhe_gesehen_at"))
        if seit is None or gesehen is None or now_ts - gesehen > ENDE_BEOBACHTUNG_LUECKE_S:
            seit = now_ts
        neu = {"hs_ruhe_seit": seit, "hs_ruhe_gesehen_at": now_ts}
    return {k: v for k, v in neu.items() if _number(z0.get(k)) != v}


def handbetrieb_ergebnis(stored: dict[str, Any] | None, result: dict[str, Any]) -> str | None:
    """Was vom Takt im Handbetrieb bleibt: KEIN Schaltwunsch, kein Fehlstart, kein Auftrag. Aendert result, gibt den
    verworfenen Schaltwunsch zurueck (fuer das Log).

    armed/scheduled - und ein running, das nicht schon vorher running war - werden idle samt Plan: im Handbetrieb plant
    FOXplugs nichts und startet nichts. Aus einer Zeile nach hauptschalter_aus_felder entsteht das nicht; die Klammer
    steht fuer eine Zeile, die zwischen zwei Takten von aussen geschrieben wurde.
    """
    weg = result.pop("_dispatch", None)
    result.pop("_failed_start", None)
    vorher = str((stored or {}).get("state") or "")
    nach = str(result.get("state", vorher) or "")
    if nach in ("armed", "scheduled") or (nach == "running" and vorher != "running"):
        result.update(state="idle", scheduled_start_utc=None, scheduled_end_utc=None, powered_at=None, cycle_started_at=None,
                      below_baseline_since=None, **dict.fromkeys(HAUPTSCHALTER_AUFTRAG_FELDER))
        _LOGGER.warning("FOXplugs aus: eine Zeile wollte im Handbetrieb nach %s - zurueck nach idle", nach)
    return weg


def hauptschalter_nach_schritt(
    aktiv: bool, stored: dict[str, Any] | None, result: dict[str, Any], device: dict[str, Any],
    switch_is_on: bool, switch_confirmed_off: bool, power_w: float | None, now: datetime,
) -> str | None:
    """Der Schaltwunsch dieses Takts - bei EIN ohne Uebernahme genau result.pop("_dispatch", None), sonst nichts weiter.

    AUS: handbetrieb_ergebnis (kein Schaltwunsch) und die Ruhe am Stueck. EIN mit Uebernahme: die Ruhe fortschreiben; haelt
    hauptschalter_uebernahme_haelt nicht mehr UND ist auch dieser Takt ruhig, endet die Uebernahme (hs_-Spalten leer, geloggt).
    Ein eigenes Aus gibt es hier NICHT (Urteil 01.10.2026, Kopf des Abschnitts): bei scharfer Sperre schaltet die Sperre die
    ruhende Dose im selben Takt ab (E3 "ruhende aus"), ohne Sperre bleibt die Dose, wie sie ist - Hand-Sache wie heute. Der
    Schaltwunsch ist damit auch mit Uebernahme genau result.pop("_dispatch", None).
    """
    z = stored or {}
    now_ts = now.timestamp()
    name = device.get("name") or device.get("switch_entity_id")
    if aktiv:
        dispatch = result.pop("_dispatch", None)
        if _number(z.get("hs_uebernahme_at")) is None:
            return dispatch
        ruhe = hauptschalter_ruhe_felder(z, result, switch_is_on, switch_confirmed_off, power_w, now_ts)
        if hauptschalter_uebernahme_haelt(z, str(device.get("profile") or ""), now_ts, voreinstellungen=voreinstellungen_von(device)) or {**z, **ruhe}.get("hs_ruhe_seit") is None:
            result.update(ruhe)  # haelt noch - oder dieser Takt ist nicht ruhig (Lauf, keine Lesung): die Ruhe beginnt neu
            return dispatch
        result.update(hs_uebernahme_at=None, hs_uebernahme_min=None, hs_ruhe_seit=None, hs_ruhe_gesehen_at=None)
        _LOGGER.info(
            "FOXplugs: %s - Uebernahme nach dem Wiedereinschalten beendet, die Dose war mindestens %.0f min am Stueck ruhig - %s", name,
            _number(z.get("hs_uebernahme_min")) or 0.0,
            "die Sperre schaltet sie ab" if dispatch == "turn_off" else "ohne Aus der Sperre bleibt sie, wie sie ist (Hand-Sache)",
        )
        return dispatch
    weg = handbetrieb_ergebnis(z, result)
    if weg:
        _LOGGER.info("FOXplugs aus (Handbetrieb): %s haette %s geschaltet - nicht geschaltet", name, weg)
    result.update(hauptschalter_ruhe_felder(z, result, switch_is_on, switch_confirmed_off, power_w, now_ts))
    return None


def hauptschalter_override_grund(aktiv: bool, override: Any) -> str | None:
    """Der alte Dienst set_foxplugs_device_override: ein Befehl (start/pause/arm/run_now) bei AUS wird abgelehnt ("aus").
    Leeren (Automatik, None) bleibt erlaubt. Dieselbe Kennung wie befehle_erlaubt bei AUS."""
    return "aus" if not aktiv and override in HAUPTSCHALTER_BEFEHLE else None


# ======================================================================
# FOXhome (Baustein 5a): DIE ANBINDUNG
#
# self._hass ist in FOXhome nicht Home Assistant, sondern die Anbindung: genau die Oberflaeche, die dieses Modul an HA
# benutzt hat, und nichts darueber. Im Pruefstand ist sie eine Attrappe (tests/_geraete_lauf.py), in der Integration
# (ab Stufe 3) ein duenner Ueberzug ueber hass.states, hass.services und hass.bus. Wo FOXcore hass.services.call und
# hass.bus.fire aus dem Executor rief, ruft der Kern sie genauso: synchron, im Takt, unter dem Riegel.
# ======================================================================
class Anbindung(Protocol):
    """Was der Kern an der Anbindung benutzt (FOXcore: hass)."""

    states: Any    # states.get(entity_id) -> Zustand mit .state und .attributes, oder None (4 Stellen, wie hass.states.get;
                   # bis Stufe 3f 5, die fuenfte las FOXcores FOXdure-Status)
    services: Any  # services.call(domain, service, data, blocking=True) - switch.turn_on/turn_off, persistent_notification.create
    bus: Any       # bus.fire(event_type, data) - foxcore_foxplugs_fertig, foxcore_foxplugs_ende_erkannt, foxcore_foxplugs_trocknen
    riegel: Any    # der Riegel der Ablage (geraete_ablage.RIEGEL), gemeinsam fuer Takt, Ablage und Dienste

    def ablage(self) -> Any: ...  # die Ablage (geraete_ablage.FoxcoreFoxplugsStore) - FoxcoreFoxplugsStore(hass) oben

    # bis Stufe 3f auch interne_ids() -> {"foxdure_status": entity_id} (FOXcores resolve_internal_reads; seit 3b ohne grid_export)
