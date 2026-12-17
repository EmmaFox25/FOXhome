"""Pruefungen fuer FOXhome ohne anlage.py (17.12.2026): so, wie es bei jedem laeuft, der es aus dem oeffentlichen Repo einbaut.

Die anderen Suiten pruefen mit den Werten einer Anlage: im privaten Repo mit custom_components/foxhome/anlage.py, im oeffentlichen mit der
Probe tests/_anlage_probe.py, die die Ausfuhr daraus erzeugt. Wer FOXhome ueber den Marketplace einbaut, hat keine von beiden; dann gelten
die neutralen Vorgaben aus anlage_werte.py. Ein solcher Haushalt schrieb bei jedem Start von HA "FOXhome Geraete: der Start nach dem ersten
Takt ging schief": die Meldungen der Geraete (5b) fragten HA nach FOXcores Projektion, die ohne anlage.py keine ID hat
(schatten_geraete_meldungen._start), und begannen nie. Diese Suite sperrt den Namen der Datei, bevor sie die Integration laedt (find_spec
gibt dann None, wie ohne Datei), und faehrt Einrichtung und Start von HA an der HA-Attrappe.

  OA01  die Lage: anlage_werte.DA ist falsch, FOXcores Status und Projektion haben keine ID (sonst prueft die Suite nichts)
  OA02  ein frischer Eintrag ohne Teile, wie ihn der Einrichtungsdialog anlegt: die Einrichtung gelingt, HA startet (jeder vorgemerkte
        Start laeuft), jede Aufgabe, die dabei entsteht, endet ohne Ausnahme, die Meldungen der Geraete beginnen (gestartet, ihre
        Einrichtung gelesen), und es steht keine Warnung und kein Fehler im Log
  OA03  ein Haushalt aus den Dialogen (Haupteintrag, Flaeche, Speicher, Auto, Wallbox, ein Geraet; Entitaeten der Probe, die es in HA
        nicht gibt): ebenso

    /opt/homebrew/bin/python3.14 -I -B tests/test_ohne_anlage.py
"""

from __future__ import annotations

import asyncio
import importlib
import logging
import os
import shutil
import sys
import tempfile

# Vor jedem Import der Integration: der Name der Datei der Anlage ist gesperrt. Fuer einen Namen, der in sys.modules auf None steht, gibt
# importlib.util.find_spec None zurueck; anlage_werte.py sieht dann keine anlage.py, im privaten Repo wie im oeffentlichen (dort auch vor
# der Probe, die tests/_pfad.py sonst an ihre Stelle setzt).
ANLAGE = "custom_components.foxhome.anlage"
sys.modules[ANLAGE] = None

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

AW = importlib.import_module("custom_components.foxhome.anlage_werte")
E = importlib.import_module("custom_components.foxhome.kern.einrichtung")
GE = importlib.import_module("custom_components.foxhome.geraete_eigen")
SGM = importlib.import_module("custom_components.foxhome.schatten_geraete_meldungen")
MIG = importlib.import_module("custom_components.foxhome.migration")

ZAHL = 0
FEHLER = []
ORDNER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:2500])


class Protokoll(logging.Handler):
    """Was im Log ab Warnung steht, von jedem Logger (FOXhome, die Attrappe, asyncio)."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.saetze = []

    def emit(self, satz: logging.LogRecord) -> None:
        self.saetze.append(satz)


PROTOKOLL = Protokoll()
logging.getLogger().addHandler(PROTOKOLL)


def eintrag_aus(h, entry_id: str):
    """Der Eintrag, wie HA ihn nach den Dialogen haelt: die Version, die diese Fassung schreibt, der Haushalt in Daten und Untereintraegen."""
    e = A.Eintrag(entry_id=entry_id, options={})
    e.version, e.minor_version = 1, MIG.NEBENVERSION
    e.data = E.eintrag_daten(h)
    e.subentries = {u.subentry_id: u for u in (A.Untereintrag(data=dict(t.daten), subentry_type=t.art, title=t.titel, unique_id=t.kennung)
                                               for t in E.untereintraege(h))}
    return e


async def _einrichten_und_starten(eintrag) -> dict:
    """async_setup_entry, dann der Start von HA wie dort (erst async_at_start, dann async_at_started), dann jede Aufgabe bis zum Ende."""
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE):
        liste.clear()
    A.SPEICHER.clear()
    A.AUSSTEHEND.clear()
    PROTOKOLL.saetze.clear()
    ordner = tempfile.mkdtemp(prefix="foxhome_ohne_anlage_")
    ORDNER.append(ordner)
    hass = A.Hass(ordner)
    aufgaben = []
    for name in ("async_create_task", "async_create_background_task"):
        roh = getattr(hass, name)

        def merken(ziel, *args, _roh=roh, **kw):
            f = _roh(ziel, *args, **kw)
            if isinstance(f, asyncio.Future):
                aufgaben.append(f)
            return f

        setattr(hass, name, merken)
    ok = await paket.async_setup_entry(hass, eintrag)
    vorgemerkt = list(A.BEGINNT) + list(A.STARTS)
    hass.state = A.CoreState.running
    gelaufen = 0
    for aktion in vorgemerkt:
        r = aktion(hass)
        if asyncio.iscoroutine(r):
            await r
        gelaufen += 1
    haengt = []
    for _ in range(50):
        offen = [f for f in aufgaben if not f.done()]
        if not offen:
            break
        _fertig, haengt = await asyncio.wait(offen, timeout=30)
        if haengt:
            break
    ausnahmen = [f.exception() for f in aufgaben if f.done() and not f.cancelled() and f.exception() is not None]
    return {"ok": ok, "vorgemerkt": len(vorgemerkt), "gelaufen": gelaufen, "aufgaben": len(aufgaben), "haengt": len(haengt),
            "ausnahmen": ausnahmen, "system": eintrag.runtime_data,
            "log": [(s.levelname, s.name, s.getMessage()) for s in PROTOKOLL.saetze]}


def einrichten_und_starten(eintrag) -> dict:
    return asyncio.run(_einrichten_und_starten(eintrag))


def sauber(lauf: dict) -> bool:
    """Einrichtung und Start ohne Spur: gelungen, jeder vorgemerkte Start gelaufen, keine Aufgabe haengt oder warf, das Log leer, und die
    Meldungen der Geraete haben begonnen (der Teil, der ohne anlage.py beim Start warf)."""
    m = getattr(lauf["system"], "geraete_meldungen", None)
    return (lauf["ok"] is True and lauf["vorgemerkt"] >= 1 and lauf["gelaufen"] == lauf["vorgemerkt"] and not lauf["haengt"]
            and not lauf["ausnahmen"] and not lauf["log"] and m is not None and m.gestartet is True and m.konfig_gelesen_ts is not None)


def befund(lauf: dict) -> str:
    m = getattr(lauf["system"], "geraete_meldungen", None)
    return (f"ok {lauf['ok']}, Starts {lauf['gelaufen']} von {lauf['vorgemerkt']}, Aufgaben {lauf['aufgaben']} (haengen {lauf['haengt']}), "
            f"Ausnahmen {[repr(a) for a in lauf['ausnahmen']]}, Log {lauf['log']}, "
            f"5b gestartet {getattr(m, 'gestartet', None)} gelesen {getattr(m, 'konfig_gelesen_ts', None) is not None}")


# ---------------------------------------------------------------------------------------------------------------------
# OA01 die Lage
# ---------------------------------------------------------------------------------------------------------------------
check("OA01 ohne anlage.py: anlage_werte.DA ist falsch, FOXcores Status und Projektion haben keine ID",
      AW.DA is False and AW.wert("FOXCORE", "vorgabe") == "vorgabe" and SGM.SPEICHERLADEN is None and SGM.STATUS is None
      and GE.STATUS_FOXPLUGS is None,
      f"DA {AW.DA}, Projektion {SGM.SPEICHERLADEN!r}, Status {SGM.STATUS!r} {GE.STATUS_FOXPLUGS!r}")

# ---------------------------------------------------------------------------------------------------------------------
# OA02 ein frischer Eintrag ohne Teile
# ---------------------------------------------------------------------------------------------------------------------
lauf_leer = einrichten_und_starten(eintrag_aus(E.Haushalt(), "ohne_anlage_leer"))
check("OA02 frischer Eintrag ohne Teile: Einrichtung und Start von HA ohne Warnung und Fehler, die Meldungen der Geraete beginnen",
      sauber(lauf_leer), befund(lauf_leer))

# ---------------------------------------------------------------------------------------------------------------------
# OA03 ein Haushalt aus den Dialogen
# ---------------------------------------------------------------------------------------------------------------------
HAUPT = {E.HANDYS: ["mobile_app_probe_handy"], E.HAUPT_DASHBOARD: "/probe-dashboard",
         **{rolle: f"{dom}.probe_{rolle}" for rolle, dom in E.HAUPT_GELESEN.items()}}
FLAECHE = E.sonne_teil({"name": "Probedach", "kwp": 4.2, "neigung": 30, "ausrichtung": 0}, ())
SPEICHER = E.speicher_teil({"name": "Probespeicher", "ladestand": "sensor.probe_speicher_ladestand", "kapazitaet_zahl": 5,
                            "laden": "sensor.probe_speicher_laden", "entladen": "sensor.probe_speicher_entladen", "abgabe_zahl": 800})
AUTO = E.auto_teil({"name": "Probeauto", "modell": "Probemodell", **{r: f"{d}.probe_auto_{r}" for r, d in E.AUTO_DIALOG}})
BOX = E.wallbox_teil({E.BOX_GERAET: "probebox", **{r: f"{d}.probe_box_{r}" for r, d in E.BOX_ROLLEN}})
GERAET = E.geraet_teil({E.GERAET_NAME: "Probespuelmaschine", E.GERAET_KLASSE: "dishwasher", E.GERAET_DOSE: "switch.probe_dose",
                        E.GERAET_LEISTUNG: "sensor.probe_dose_leistung"})
H_DIALOGE = E.mit_geraeten(E.Haushalt(haupt=E.haupt_daten(HAUPT), teile=(FLAECHE, SPEICHER, AUTO, BOX)), (GERAET,))
lauf_voll = einrichten_und_starten(eintrag_aus(H_DIALOGE, "ohne_anlage_voll"))
check("OA03 Haushalt aus den Dialogen (Flaeche, Speicher, Auto, Wallbox, ein Geraet): Einrichtung und Start von HA ohne Warnung und "
      "Fehler, die Meldungen der Geraete beginnen",
      sorted(t.art for t in H_DIALOGE.teile) == sorted([E.SONNE, E.SPEICHER, E.AUTO, E.WALLBOX, E.GERAET]) and sauber(lauf_voll),
      f"Teile {sorted(t.art for t in H_DIALOGE.teile)}; {befund(lauf_voll)}")

for o in ORDNER:
    shutil.rmtree(o, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
