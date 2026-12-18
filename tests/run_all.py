"""Faehrt die Suiten des oeffentlichen Repos und zaehlt zusammen.

Gruen heisst: jede erwartete Suite lief, jede mit Exit-Code 0, und zusammen mindestens MINDEST_ZUSICHERUNGEN (tests/_laeufer.py).
Die Pruefungen sprechen von einem erfundenen Haushalt: tests/_anlage_probe.py steht fuer die Werte einer Anlage, die im Repo fehlen
(custom_components/foxhome/anlage.py), und tests/_ha_attrappe.py fuer Home Assistant. Sie brauchen nur Python 3.14 mit seiner
Standardbibliothek, kein Home Assistant und kein Netz.

Aufruf (vom Repo aus):  python3.14 -I tests/run_all.py

(Im privaten Repo heisst diese Datei tests/run_oeffentlich.py; die Ausfuhr legt sie als tests/run_all.py ab. Stufe 6c der Gliederung.)
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _laeufer  # noqa: E402

PYTHON_MINDESTENS = (3, 14)
ERWARTETE_SUITEN = [
    "test_ablage_ort.py", "test_box.py", "test_dashboard_vorlage.py", "test_dashboard_anlegen.py", "test_diagnose.py", "test_dialog_auto.py", "test_dialog_geraet.py", "test_dialog_haupt.py",
    "test_dialog_sonne.py", "test_dialog_speicher.py", "test_dialog_wallbox.py", "test_einrichtung.py", "test_fahrtenbuch.py",
    "test_foxcar_einstellungen.py", "test_geraete.py", "test_geraete_meldungen.py", "test_haus_speicher.py",
    "test_haus_speicher_uebernahme.py", "test_haushalt.py", "test_karte_auslieferung.py", "test_karte_probe.py", "test_laden.py", "test_ladestand.py",
    "test_meldungen.py", "test_netz_haupt.py", "test_netz_vorzeichen.py", "test_ohne_anlage.py", "test_prognose.py", "test_prognose_uebernahme.py", "test_quellenweiche.py",
    "test_riegel.py", "test_schatten.py", "test_schatten_geraete_meldungen.py", "test_schatten_meldungen.py",
    "test_speicher_eigenschaften.py", "test_teile.py", "test_teileliste.py", "test_uebernahme.py", "test_uebernahme_box.py",
    "test_uebernahme_fahrtenbuch.py", "test_uebernahme_geraete.py", "test_uebernahme_laden.py", "test_uebernahme_quellen.py",
    "test_ueberschuss.py", "test_verlauf.py", "test_verlauf_uebernahme.py", "test_zutritte.py"]
# Der Boden: die Zahl der Zusicherungen bei der ersten Ausfuhr (Stufe 6c). Er wird nur angehoben.
# Stufe 6d (12.12.2026): dazu tests/test_dashboard_vorlage.py (6, mit dem oeffentlichen README) = 1749.
# Stufe 6g (15.12.2026): dazu tests/test_dialog_sonne.py (17) und Teil I von tests/test_prognose_uebernahme.py (10) = 1776.
# Stufe 6f (15.12.2026, ein Auto anlegen): tests/test_dialog_auto.py +6 = 1782.
# 16.12.2026 (das Icon, 0.20.1): tests/test_riegel.py +16, tests/test_karte_auslieferung.py +3 = 1801.
# 16.12.2026 (technische Reste): tests/test_laden.py -1 (das Ereignis "helfer" des Kerns ist weg, die Pruefung war tot),
# tests/test_uebernahme_laden.py +1 (UL25c), tests/test_teile.py +5 (T29-T33, Geraete loeschen) = 1806.
# 16.12.2026 (Stufe 4e, dritter Teil, FOXdevs Ablage je Geraet): tests/test_dialog_geraet.py +12, tests/test_schatten_geraete_meldungen.py
# +2 = 1815 allein auf 1801 (gezaehlt in der Ausfuhr: ausfuhr.py tests --arbeitsbaum, 41 Suiten).
# 16.12.2026 (zusammengefuehrt mit dem Fahrtenbuch am EU-Wert, dazu TL12 der Teileliste): 1834 (gezaehlt in der Ausfuhr:
# ausfuhr.py tests --arbeitsbaum, 41 Suiten).
# 16.12.2026 (die Fahrtenbuch-Uebernahme oeffentlich): dazu tests/test_uebernahme_fahrtenbuch.py (60: Teil B auf erfundenen Faellen,
# UF83 bis UF89 aus Teil C, Teil D; Teil A und UF80 bis UF82 mit den Faellen der Gegenprobe bleiben privat) = 1894 (gezaehlt in der
# Ausfuhr: ausfuhr.py tests --arbeitsbaum, 42 Suiten).
# 16.12.2026 (Kartenprobe ohne Browser): tests/test_karte_probe.py bringt mit node 34 ein, ohne node 0; der Boden rechnet nicht mit
# ihr (die Suite prueft ihre Zahl selbst) und bleibt 1894.
# 17.12.2026 (FOXhome ohne anlage.py und ohne Probe, wie bei jedem, der es einbaut; dort warf der Start der Meldungen der Geraete bei
# jedem Start von HA): tests/test_ohne_anlage.py (3, neu) = 1897.
# 17.12.2026 (0.21.0, Ueberschussgeraete von FOXdev: Waermepumpe oder Heizung von Hand an oder aus oder mit dem Ueberschuss):
# tests/test_ueberschuss.py (37, neu) = 1934.
# 17.12.2026 (0.22.0, FOXhome legt das Dashboard eines neuen Haushalts einmal selbst an): tests/test_dashboard_anlegen.py
# (16, neu) = 1950.
# 18.12.2026 (0.22.1, der Schalter fuer das Vorzeichen des Netzzaehlers unter Neu konfigurieren): tests/test_netz_vorzeichen.py
# (17, neu) = 1967.
# 18.12.2026 (0.22.2, die Fertigmeldungen aus FOXhomes eigener Einrichtung, wo die Automationen der Blueprints fehlen):
# tests/test_ohne_anlage.py (3, jetzt 6: OA04 bis OA06) = 1970.
MINDEST_ZUSICHERUNGEN = 1970


def main() -> int:
    if sys.version_info[:2] < PYTHON_MINDESTENS:
        print("Die Pruefungen brauchen Python %d.%d (wie Home Assistant), hier laeuft %d.%d" % (PYTHON_MINDESTENS + sys.version_info[:2]))
        return 2
    return _laeufer.main(ERWARTETE_SUITEN, MINDEST_ZUSICHERUNGEN)


if __name__ == "__main__":
    sys.exit(main())
