"""Laedt den Kern von FOXhome, ohne `custom_components/foxhome/__init__.py` auszufuehren.

Dort haengt ab Stufe 1 Home Assistant. Die Pruefungen sollen ohne HA laufen, so wie die FOXplugs-Suite in FOXcore
(`_load_module` dort). `FOXHOME_DIR` schaltet auf eine andere Kopie um, z. B. fuer Mutationsproben, ohne den Baum
anzufassen (Memory `mutationspruefung-ohne-baumeingriff`).
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
import types

WURZEL = os.environ.get("FOXHOME_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Stufe 6c der Gliederung: Im oeffentlichen Repo fehlt anlage.py (die Werte dieser Anlage). An ihre Stelle tritt die Probe, die die
# Ausfuhr aus ihr erzeugt (tests/_anlage_probe.py: dieselben Werte, jede persoenliche Kennung durch eine erfundene ersetzt). So pruefen
# die Suiten dort denselben Haushalt wie hier, nur mit erfundenen Namen. OEFFENTLICH sagt ihnen, dass sie dort laufen: Pruefungen mit
# echten Zustaenden der Anlage gehen nicht mit hinaus.
PROBE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_anlage_probe.py")
OEFFENTLICH = os.path.exists(PROBE) and not os.path.exists(os.path.join(WURZEL, "custom_components", "foxhome", "anlage.py"))


class _ProbeFinder:
    """Laedt custom_components.foxhome.anlage aus der Probe (nur im oeffentlichen Repo, dort fehlt die Datei der Anlage)."""

    NAME = "custom_components.foxhome.anlage"

    def find_spec(self, fullname, path=None, target=None):
        return importlib.util.spec_from_file_location(fullname, PROBE) if fullname == self.NAME else None


if OEFFENTLICH and not any(isinstance(f, _ProbeFinder) for f in sys.meta_path):
    sys.meta_path.insert(0, _ProbeFinder())


def da(*teile: str) -> bool:
    """Ob eine Datei der Integration da ist. Im oeffentlichen Repo fehlen die privaten: die PV-Rechnung des Betreibers (pv_eigen.py
    und ihre Module) und das nicht Verdrahtete (kern/planer.py, kern/lage.py, kern/hausprofil.py)."""
    return os.path.exists(os.path.join(WURZEL, "custom_components", "foxhome", *teile))


MIT_PV = da("pv_eigen.py")  # die PV-Rechnung des Betreibers; ohne sie fehlt nur sie (Stufe 6b)
MIT_PLANER = da("kern", "planer.py")  # Planer, Lage und Hausprofil (nicht verdrahtet, privat)


def kern_modul(name: str):
    for paket, pfad in (
        ("custom_components", os.path.join(WURZEL, "custom_components")),
        ("custom_components.foxhome", os.path.join(WURZEL, "custom_components", "foxhome")),
    ):
        if paket not in sys.modules:
            modul = types.ModuleType(paket)
            modul.__path__ = [pfad]
            sys.modules[paket] = modul
    return importlib.import_module(f"custom_components.foxhome.kern.{name}")


def integration():
    """Laedt die echte Integration `custom_components.foxhome` gegen die HA-Attrappe (tests/_ha_attrappe.py)."""
    import _ha_attrappe

    _ha_attrappe.installieren()
    if "custom_components" not in sys.modules:
        modul = types.ModuleType("custom_components")
        modul.__path__ = [os.path.join(WURZEL, "custom_components")]
        sys.modules["custom_components"] = modul
    sys.modules.pop("custom_components.foxhome", None)
    spec = importlib.util.spec_from_file_location(
        "custom_components.foxhome",
        os.path.join(WURZEL, "custom_components", "foxhome", "__init__.py"),
        submodule_search_locations=[os.path.join(WURZEL, "custom_components", "foxhome")],
    )
    paket = importlib.util.module_from_spec(spec)
    sys.modules["custom_components.foxhome"] = paket
    spec.loader.exec_module(paket)
    return paket


def paket():
    """Wie integration(), aber ohne `__init__.py` auszufuehren: die HA-Attrappe und das Paket, aus dem eine Pruefung einzelne Module
    laedt. Seit Stufe 4c, drittem Teil (11.12.2026) bauen die Leser ihre Stellen beim Import aus dem Bestand; ein kaputter Bestand
    (etwa ohne Wallbox) liesse sonst schon das Laden der Integration abstuerzen, bevor die Pruefung des Bestands ihn nennt."""
    import _ha_attrappe

    _ha_attrappe.installieren()
    for name, pfad in (
        ("custom_components", os.path.join(WURZEL, "custom_components")),
        ("custom_components.foxhome", os.path.join(WURZEL, "custom_components", "foxhome")),
    ):
        if name not in sys.modules:
            modul = types.ModuleType(name)
            modul.__path__ = [pfad]
            sys.modules[name] = modul
    return sys.modules["custom_components.foxhome"]


def integration_quellen():
    """(dateiname, text) der Integration ausserhalb des Kerns."""
    ordner = os.path.join(WURZEL, "custom_components", "foxhome")
    for name in sorted(os.listdir(ordner)):
        if name.endswith(".py"):
            with open(os.path.join(ordner, name), encoding="utf-8") as datei:
                yield name, datei.read()


def kern_quellen():
    """(dateiname, text) aller Kerndateien, fuer die Bauform-Pruefungen."""
    ordner = os.path.join(WURZEL, "custom_components", "foxhome", "kern")
    for name in sorted(os.listdir(ordner)):
        if name.endswith(".py"):
            with open(os.path.join(ordner, name), encoding="utf-8") as datei:
                yield name, datei.read()
