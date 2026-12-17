"""Stufe 4e der Gliederung, erster Teil (11.12.2026; docs/gliederung_plan_2026-12-08.md, Abschnitt 4 und 7): was FOXhome selbst
ablegt, und das Wegraeumen, wenn der Betreiber FOXhome in HA entfernt (async_remove_entry in __init__.py, nach HAs Entladen).

FOXhomes Ablage liegt in HAs .storage:
  - die zwoelf Speicher von HAs Store (SPEICHER): Laden, Ladestand, Meldungen, Fahrtenbuch, Box, Geraete und ihre Meldungen, Prognose,
    PV-Rechnung, seit Stufe 5c1 die Einstellungen des Autos, seit 0.21.0 die Ueberschussgeraete und seit 0.22.0 der Ausgang des
    Dashboards (dashboard.py; das Dashboard selbst ist HAs und bleibt); sie raeumt HAs Store selbst weg (Store.async_remove, auch ein
    noch geplantes Schreiben);
  - vier SQLite-Dateien (DATEIEN): die Viertelstunden (seit 4e hier, bis dahin /config/foxhome.db, const.ORT), FOXdevs Ablage, der
    Verlauf und das Stellbuch der Box, je mit dem, was SQLite neben sie legt (kern.ablage.BEGLEITER);
  - die Ablage der PV-Rechnung (ORDNER, seit dem zweiten Teil von 4e; bis dahin im Ordner des Skripts des Wallbox-Chats);
  - Reste frueherer Fassungen (RESTE) und Zwischenordner eines abgebrochenen Kopierens (ORDNER_VORSATZ).
Dazu die Ablage am alten Ort, falls sie dort noch liegt (nach einem Rueckweg, kern.ablage.umziehen laesst sie dann liegen).

Was nicht FOXhome gehoert, bleibt: FOXcores Dateien (foxcore_*), HAs eigene (Eintraege, Registry, Dashboards wie lovelace.foxhome_*),
der Ordner des Skripts der PV-Rechnung (er gehoert dem Wallbox-Chat; FOXhome schrieb dort bis zum zweiten Teil von 4e), die
Sicherungen unter /config/foxhome_sicherung/ (sie legt das Einspielen an, nicht FOXhome). Darum stehen hier Namen, kein Muster: Ein neuer
Speicher oder eine neue Datei kommt hier dazu (tests/test_ablage_ort.py vergleicht mit dem Code).

Entfernen einzelner Teile (Untereintraege) raeumt nichts weg: HA nimmt deren Geraete und Entitaeten, die Ablage bleibt fuer ein spaeteres
Wiederanlegen.
"""

from __future__ import annotations

import os
import shutil
from typing import List, Tuple

from .const import DATEI
from .kern.ablage import BEGLEITER

SPEICHER: Tuple[str, ...] = ("foxhome.box", "foxhome.dashboard", "foxhome.fahrtenbuch", "foxhome.foxcar_einstellungen", "foxhome.geraete",
                             "foxhome.geraete_meldungen", "foxhome.laden", "foxhome.ladestand", "foxhome.meldungen", "foxhome.prognose",
                             "foxhome.pv_rechnung", "foxhome.ueberschuss")
DATEIEN: Tuple[str, ...] = (DATEI, "foxhome_geraete.db", "foxhome_verlauf.db", "foxhome_wallbox_stellbuch.db")
RESTE: Tuple[str, ...] = ("foxhome_geraete_schatten.db",)  # die Ablage des Schattens von 5a, bis Stufe 2d, Schritt 8b1 (b203835)
ORDNER: Tuple[str, ...] = ("foxhome_pv_rechnung",)  # pv_eigen.ABLAGE: die Ablage der PV-Rechnung (seit 4e, zweitem Teil)
# pv_eigen.ZWISCHEN und ZWISCHEN_FRUEHER: Zwischenordner des Umzugs (seit 4e) und der Sicherung (bis 4e), nach einem Abbruch
ORDNER_VORSATZ: Tuple[str, ...] = ("foxhome_pv_umzug_", "foxhome_pv_sicherung_")


def wegraeumen(wurzel: str) -> Tuple[List[str], List[str]]:
    """Im Executor: entfernt FOXhomes Dateien und Ordner in .storage (ohne die Speicher von HAs Store) und die Ablage am alten Ort.
    Gibt die entfernten Namen (relativ zu `wurzel`) und die, bei denen es scheiterte, zurueck; ein Fehler haelt die anderen nicht auf."""
    weg: List[str] = []
    fehler: List[str] = []
    storage = os.path.join(wurzel, ".storage")
    dateien = [os.path.join(".storage", name + endung) for name in DATEIEN + RESTE for endung in ("",) + BEGLEITER]
    dateien += [DATEI + endung for endung in ("",) + BEGLEITER]  # der alte Ort der Ablage (bis Stufe 4e)
    for name in dateien:
        pfad = os.path.join(wurzel, name)
        if not (os.path.isfile(pfad) or os.path.islink(pfad)):
            continue
        try:
            os.remove(pfad)
            weg.append(name)
        except OSError:
            fehler.append(name)
    try:
        inhalt = sorted(os.listdir(storage))
    except OSError:
        inhalt = []
    for name in inhalt:
        pfad = os.path.join(storage, name)
        if (name in ORDNER or name.startswith(ORDNER_VORSATZ)) and os.path.isdir(pfad) and not os.path.islink(pfad):
            try:
                shutil.rmtree(pfad)
                weg.append(os.path.join(".storage", name))
            except OSError:
                fehler.append(os.path.join(".storage", name))
    return weg, fehler
