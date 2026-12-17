"""Diagnose von FOXhome (Stufe 4d, erster Teil, 11.12.2026; Plan docs/gliederung_plan_2026-12-08.md, Abschnitt 7, Stufe 4, 4d):
was ein Betreiber zur Hilfe weitergeben kann, ohne Zugang, Namen und Orte.

HA ruft async_get_config_entry_diagnostics und legt selbst seine Version, das Manifest und die Startzeiten dazu. FOXhome gibt:
- eintrag: die Version, den Haupteintrag (die Daten des Eintrags) und je Untereintrag Art und Daten, ohne IDs, Titel und Kennungen;
- optionen: die Einstellungen des Dialogs;
- maengel: was am Haushalt des Eintrags nicht stimmt (kern/einrichtung.maengel), samt seinen Geraeten, erst ab 1.2 (davor gilt der
  Bestand);
- lesesystem: welche Teile laufen, die Zusammenfassungen von Eintrag und Freigaben wie am Lesesystem, sein Fehler, welche Groessen ohne
  Wert sind und der Befund der Zugangsprobe der Box. Ohne Einrichtung (sie scheiterte) fehlt der Abschnitt.

Geschwaerzt wird nach Art des Werts, nicht nach einer Liste von Feldern; ein neues Feld ist so von selbst geschwaerzt:
- der Zugang der Box (Adresse, Benutzer, Passwort) ganz, gleich welcher Wert, wo er auch steht (Optionen oder Teil);
- eine Entitaet bis auf ihre Domaene (sensor.**REDACTED**), wenn die Domaene eine von HA ist, sonst ganz;
- jeder andere Text ganz (Handys, Namen, Modell, der Pfad des Dashboards, das Geraet der Box), ausser den festen Woertern des Modells
  (die Art der Box, die Klassen der Geraete);
- Zahlen, Wahrheitswerte und None bleiben (Akku, Grenzen, das Rueckfall-Ziel); Schluessel bleiben, ausser sie sind selbst Entitaeten.
In freien Texten (Fehler, Maengel, Befund) werden ersetzt: E-Mail-Adressen, Adressen mit Schema (URL), IP-Adressen, alles in Anfuehrungs-
zeichen und jedes Wort mit Punkt (Entitaeten bis auf ihre Domaene, Rechnernamen, Dateien), ausser reinen Zahlen wie 1.2.
"""
from __future__ import annotations

import re
from typing import Any, Optional

from . import migration
from .const import ELLI_ADRESSE, ELLI_BENUTZER, ELLI_PASSWORT
from .kern import einrichtung as E
from .kern.geraete import KLASSEN

GESCHWAERZT = "**REDACTED**"  # wie homeassistant.components.diagnostics.REDACTED (die Probe-HA prueft, dass es dasselbe ist)
ZUGANG = frozenset((ELLI_ADRESSE, ELLI_BENUTZER, ELLI_PASSWORT) + E.BOX_ZUGANG)  # in den Optionen (bis 1.3) und im Teil Wallbox (ab 1.4)
# die Domaenen, die eine geschwaerzte Entitaet behalten darf (HAs Plattformen und Helfer); jede andere Domaene kann ein Name sein
DOMAENEN = frozenset((
    "alarm_control_panel", "automation", "binary_sensor", "button", "calendar", "camera", "climate", "counter", "cover", "date",
    "datetime", "device_tracker", "event", "fan", "group", "humidifier", "image", "input_boolean", "input_button", "input_datetime",
    "input_number", "input_select", "input_text", "lawn_mower", "light", "lock", "media_player", "notify", "number", "person", "remote",
    "scene", "script", "select", "sensor", "siren", "sun", "switch", "text", "time", "timer", "todo", "update", "vacuum", "valve",
    "water_heater", "weather", "zone"))
FESTE_WOERTER = frozenset((E.BOX_OCPP, *KLASSEN))  # Woerter des Modells, die kein Betreiber waehlt

_ENTITAET = re.compile(r"^([a-z0-9_]+)\.[a-z0-9_]+$")
_MAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_URL = re.compile(r"\b[A-Za-z][A-Za-z0-9+.-]*://\S+")
_IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b")
_ZITAT = re.compile(r"'[^']*'|\"[^\"]*\"")
_MIT_PUNKT = re.compile(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+")
_ZAHL = re.compile(r"^[0-9]+(?:\.[0-9]+)*$")


def entitaet(wert: str) -> str:
    """Eine Entitaet bis auf ihre Domaene; ist die Domaene keine von HA, ganz geschwaerzt."""
    m = _ENTITAET.match(wert)
    return f"{m.group(1)}.{GESCHWAERZT}" if m and m.group(1) in DOMAENEN else GESCHWAERZT


def wert(w: Any) -> Any:
    """Ein Wert aus Eintrag, Teil oder Optionen, geschwaerzt (siehe oben); Zugang schwaerzt der Schluessel (werte)."""
    if isinstance(w, dict) or hasattr(w, "items"):
        return werte(w)
    if isinstance(w, (list, tuple, set, frozenset)):
        return [wert(v) for v in (sorted(w, key=str) if isinstance(w, (set, frozenset)) else w)]
    if w is None or isinstance(w, (bool, int, float)):
        return w
    if isinstance(w, str):
        if w in FESTE_WOERTER:
            return w
        return entitaet(w) if _ENTITAET.match(w) else GESCHWAERZT
    return GESCHWAERZT  # was es sonst ist, sagt die Diagnose nicht


def werte(d: Any) -> dict:
    """Ein dict geschwaerzt: der Zugang ganz, Schluessel, die Entitaeten sind, wie Entitaeten, sonst jeder Wert nach wert()."""
    aus: dict = {}
    for k, v in d.items():
        schluessel = entitaet(k) if isinstance(k, str) and _ENTITAET.match(k) else str(k)
        aus[schluessel] = GESCHWAERZT if k in ZUGANG else wert(v)
    return aus


def text(t: Any) -> Optional[str]:
    """Ein freier Text (Fehler, Mangel, Befund) mit ersetzten Adressen, Zitaten und Woertern mit Punkt; None bleibt None."""
    if t is None:
        return None
    s = _MAIL.sub(GESCHWAERZT, str(t))
    s = _URL.sub(GESCHWAERZT, s)
    s = _IP.sub(GESCHWAERZT, s)
    s = _ZITAT.sub(GESCHWAERZT, s)

    def mit_punkt(m: re.Match) -> str:
        wort = m.group(0)
        if _ZAHL.match(wort) or wort == GESCHWAERZT:
            return wort
        return entitaet(wort)

    return _MIT_PUNKT.sub(mit_punkt, s)


def befund(b: Any) -> Any:
    """Der Befund der Zugangsprobe (box_zugang.py): Zeitpunkte und Zahlen bleiben, Texte als freie Texte."""
    if not hasattr(b, "items"):
        return None if b is None else text(b)
    return {str(k): (v if v is None or isinstance(v, (bool, int, float)) else text(v)) for k, v in b.items()}


# was laeuft: der Name in der Diagnose -> das Feld am Lesesystem (__init__.Lesesystem)
TEILE_DES_LESESYSTEMS = (
    ("anzeige", "schatten"), ("meldungen", "meldungen"), ("laden", "laden"), ("fahrtenbuch", "fahrtenbuch"), ("box", "box_eigen"),
    ("pv_rechnung", "pv"), ("prognose", "prognose"), ("haus_speicher", "haus_speicher"), ("verlauf", "verlauf"),
    ("geraete", "geraete_eigen"), ("geraete_meldungen", "geraete_meldungen"), ("zugangsprobe", "zugang_pruefen"),
    ("ueberschuss", "ueberschuss"),  # seit 0.21.0: die Ueberschussgeraete (Waermepumpe, Heizung)
)


def diagnose(entry: Any, system: Any = None) -> dict:
    """Die Diagnose eines Eintrags (rein: der Eintrag und, wenn eingerichtet, sein Lesesystem)."""
    teile_roh = list((getattr(entry, "subentries", None) or {}).values())
    teile = [{"art": str(u.subentry_type), "daten": werte(getattr(u, "data", None) or {})} for u in teile_roh]
    teile.sort(key=lambda t: (t["art"], repr(t["daten"])))
    # der Haushalt, wie er im Eintrag steht, mit den Geraeten (migration.haushalt laesst sie weg: zur Laufzeit gilt FOXdevs Liste)
    h = E.haushalt_aus_eintrag(getattr(entry, "data", None), teile_roh) if migration.ist_1_2(entry) else None
    aus: dict = {
        "eintrag": {
            "version": f"{getattr(entry, 'version', 1)}.{getattr(entry, 'minor_version', 1)}",
            "haupt": werte(getattr(entry, "data", None) or {}),
            "teile": teile,
        },
        "optionen": werte(getattr(entry, "options", None) or {}),
        "maengel": None if h is None else [text(m) for m in E.maengel(h)],
    }
    if system is not None:
        aus_f = getattr(system, "ausfuehrer", None)
        aus["lesesystem"] = {
            "laeuft": {name: getattr(system, feld, None) is not None for name, feld in TEILE_DES_LESESYSTEMS},
            "eintrag": getattr(system, "eintrag", None),
            "freigaben": E.zusammenfassung(aus_f.freigaben) if aus_f is not None else None,
            "fehler": text(getattr(system, "fehler", None)),
            "groessen": len(getattr(system, "letzte_werte", None) or {}),
            "ohne_wert": sorted(str(n) for n, v in (getattr(system, "letzte_werte", None) or {}).items() if v is None),
            "box_zugang": befund(getattr(system, "box_zugang", None)),
        }
    return aus


async def async_get_config_entry_diagnostics(hass: Any, entry: Any) -> dict:
    """HAs Einstieg (Einstellungen > Geraete und Dienste > FOXhome > Diagnose herunterladen)."""
    return diagnose(entry, getattr(entry, "runtime_data", None))
