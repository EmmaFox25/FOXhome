"""Pruefungen fuer Stufe 4e der Gliederung, ersten Teil (11.12.2026): FOXhomes Ablage liegt in HAs .storage, und entfernt der Betreiber
FOXhome in HA, raeumt es sie weg.

Bis hier lag die Ablage der Viertelstunden und Statuswechsel im Konfigurationsordner (/config/foxhome.db), alles andere schon in .storage.
Jetzt zieht die Datei beim ersten Laden nach .storage um (kern/ablage.umziehen, samt dem, was SQLite neben sie legt). Liegt dort schon
eine, gilt sie, und die alte bleibt unberuehrt (der Fall nach einem Rueckweg mit der Fassung davor). Entfernt der Betreiber FOXhome, raeumt
async_remove_entry die Speicher von HAs Store und die Dateien weg (aufraeumen.py): genau FOXhomes Namen, Fremdes bleibt. Was nur HA
selbst zeigen kann (HAs Entfernen mit Entladen, Store und Registry), prueft werkzeuge/ablage_ha.py in HA.

  AO01  umziehen: die Datei mit Journal und WAL zieht um (gleiche Bytes), am alten Ort bleibt nichts; Befund "umgezogen"
  AO02  umziehen ohne alte Datei: "frisch" (nichts angelegt) bzw. "da" (die neue bleibt, wie sie ist)
  AO03  umziehen, wenn beide da sind: "beide", keine Datei geaendert, keine bewegt
  AO04  umziehen bricht beim Umbenennen der Datei ab: der Fehler geht an den Aufrufer, die Begleiter liegen wieder neben der alten Datei,
        am neuen Ort nichts
  AO05  die Einrichtung mit einer alten Ablage: sie liegt danach in .storage mit allen Zeilen, am alten Ort nichts mehr, und der Takt
        schreibt dorthin; das Log sagt es (Info)
  AO06  die Einrichtung mit beiden Dateien: es gilt die in .storage, die alte bleibt Byte fuer Byte; das Log warnt
  AO07  die Einrichtung, wenn der Umzug scheitert: sie gelingt mit der Ablage am alten Ort, das Log nennt den Fehler; ein frischer Ordner
        beginnt in .storage
  AO08  entfernen: die zehn Speicher (seit 5c1 mit den Einstellungen des Autos), die vier Dateien mit Begleitern, der Rest frueherer
        Fassungen, die Ablage der PV-Rechnung (seit dem zweiten Teil von 4e), Zwischenordner und die Ablage am alten Ort sind weg; Fremdes bleibt (FOXcore, HAs Dashboards und Eintraege,
        ein unbekannter Name mit foxhome, der Ordner des Skripts der PV-Rechnung, die Sicherungen des Einspielens, ein Ordner mit dem Namen
        einer Datei, eine Datei und ein Link mit dem Namen der Ablage der PV-Rechnung)
  AO09  die Listen sind vollstaendig: jeder Speicher, den der Code mit HAs Store anlegt, steht in SPEICHER, jede eigene SQLite-Datei in
        DATEIEN, und jede Datei dort kommt im Code vor; ORDNER und ORDNER_VORSATZ wie pv_eigen (Ablage, Zwischenordner); nichts von
        FOXcore
  AO10  Texte: der Einrichtungsdialog nennt den neuen Ort, deutsch und englisch, den alten nicht mehr

    /opt/homebrew/bin/python3.14 -I -B tests/test_ablage_ort.py
"""

from __future__ import annotations

import ast
import asyncio
import importlib
import json
import logging
import os
import re
import shutil
import sqlite3
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

ABL = importlib.import_module("custom_components.foxhome.kern.ablage")
AUF = importlib.import_module("custom_components.foxhome.aufraeumen")
CONST = importlib.import_module("custom_components.foxhome.const")
ERF = importlib.import_module("custom_components.foxhome.kern.erfassung")
TE = importlib.import_module("custom_components.foxhome.teile")
PE = importlib.import_module("custom_components.foxhome.pv_eigen") if _pfad.MIT_PV else None  # privat (Stufe 6c)
CODE = os.path.join(_pfad.WURZEL, "custom_components", "foxhome")

ZAHL = 0
FEHLER = []
ORDNER = []
EINTRAEGE = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    """Wie in den anderen Suiten: still, wenn es stimmt; sonst eine Zeile FEHLER (die zaehlen die Mutationsproben)."""
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:1500])


def ordner(vorsatz="foxhome_ablage_ort_"):
    o = tempfile.mkdtemp(prefix=vorsatz)
    ORDNER.append(o)
    return o


def schreiben(pfad, inhalt: bytes):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad, "wb") as f:
        f.write(inhalt)


def lesen(pfad):
    """Der Inhalt einer Datei; None, wenn es sie nicht gibt (eine Mutation soll eine Pruefung kippen, nicht die Suite abbrechen)."""
    try:
        with open(pfad, "rb") as f:
            return f.read()
    except OSError:
        return None


def baum(wurzel):
    """Alle Dateien unter wurzel (relativ) mit ihrem Inhalt."""
    aus = {}
    for verz, _ordner, dateien in os.walk(wurzel):
        for d in dateien:
            p = os.path.join(verz, d)
            aus[os.path.relpath(p, wurzel)] = lesen(p)
    return aus


class Fang(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.zeilen = []

    def emit(self, record):
        self.zeilen.append((record.levelname, record.getMessage()))


FANG = Fang()
logging.getLogger("custom_components.foxhome").addHandler(FANG)
logging.getLogger("custom_components.foxhome").setLevel(logging.DEBUG)


def alte_ablage(pfad, zeilen=3):
    """Eine Ablage mit dem Schema und ein paar Viertelstunden und Ereignissen (wie die Fassung davor sie schreibt)."""
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    a = ABL.Ablage(pfad)
    a.anlegen()
    a.schreibe([ERF.Zeile(anfang_ts=1765400000 + 900 * i, name="netz_w", n=1, mittel=100.0 + i, kleinster=100.0, groesster=110.0,
                          letzter=105.0, text=None) for i in range(zeilen)],
               [ERF.Ereignis(ts=1765400000.5, name="wallbox_status", alt="Available", neu="Charging", art="wechsel")])
    return a.zaehle()


def einrichten(hass):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.SPEICHER, A.AUSSTEHEND):
        liste.clear()
    hass.register_fehlt = set(A.OHNE_LADESTATION)
    e = A.Eintrag(entry_id=f"AO_{len(EINTRAEGE)}", options={})
    EINTRAEGE.append(e.entry_id)
    FANG.zeilen.clear()
    try:
        ok = asyncio.run(paket.async_setup_entry(hass, e))
    except Exception as err:  # noqa: BLE001 - das Ergebnis der Pruefung
        ok = f"{type(err).__name__}: {err}"
    return ok, e


def log(stufe, text):
    return [z for s, z in FANG.zeilen if s == stufe and text in z]


# ---------------------------------------------------------------------------------------------------------------------
# AO01-AO04: umziehen
# ---------------------------------------------------------------------------------------------------------------------
w = ordner()
alt, neu = os.path.join(w, "foxhome.db"), os.path.join(w, ".storage", "foxhome.db")
alte_ablage(alt)
schreiben(alt + "-journal", b"journal")
schreiben(alt + "-wal", b"wal")
vorher = {n: lesen(alt + n) for n in ("", "-journal", "-wal")}
befund = ABL.umziehen(alt, neu)
check("AO01 umziehen: die Datei mit Journal und WAL zieht um (gleiche Bytes), am alten Ort bleibt nichts; Befund \"umgezogen\"",
      befund == "umgezogen" and {n: lesen(neu + n) for n in ("", "-journal", "-wal")} == vorher
      and not any(os.path.lexists(alt + n) for n in ("", "-journal", "-wal", "-shm")) and not os.path.lexists(neu + "-shm"),
      f"{befund} {sorted(baum(w))}")

w2 = ordner()
alt2, neu2 = os.path.join(w2, "foxhome.db"), os.path.join(w2, ".storage", "foxhome.db")
b_frisch = ABL.umziehen(alt2, neu2)
frisch_leer = baum(w2) == {} and not os.path.isdir(os.path.join(w2, ".storage"))
schreiben(neu2, b"neu")
b_da = ABL.umziehen(alt2, neu2)
check("AO02 umziehen ohne alte Datei: \"frisch\" (nichts angelegt) bzw. \"da\" (die neue bleibt, wie sie ist)",
      b_frisch == "frisch" and frisch_leer and b_da == "da" and baum(w2) == {os.path.join(".storage", "foxhome.db"): b"neu"},
      f"{b_frisch} {frisch_leer} {b_da} {sorted(baum(w2))}")

w3 = ordner()
alt3, neu3 = os.path.join(w3, "foxhome.db"), os.path.join(w3, ".storage", "foxhome.db")
schreiben(alt3, b"alt")
schreiben(alt3 + "-journal", b"alt-journal")
schreiben(neu3, b"neu")
vor3 = baum(w3)
b_beide = ABL.umziehen(alt3, neu3)
check("AO03 umziehen, wenn beide da sind: \"beide\", keine Datei geaendert, keine bewegt",
      b_beide == "beide" and baum(w3) == vor3, f"{b_beide} {sorted(baum(w3))}")

w4 = ordner()
alt4, neu4 = os.path.join(w4, "foxhome.db"), os.path.join(w4, ".storage", "foxhome.db")
schreiben(alt4, b"datei")
schreiben(alt4 + "-journal", b"journal")
schreiben(alt4 + "-shm", b"shm")
echt_replace = ABL.os.replace


def bricht_ab(quelle, ziel):
    if quelle == alt4:
        raise PermissionError("Probe: Umbenennen verweigert")
    return echt_replace(quelle, ziel)


ABL.os.replace = bricht_ab
try:
    try:
        ABL.umziehen(alt4, neu4)
        geworfen = None
    except OSError as err:
        geworfen = type(err).__name__
finally:
    ABL.os.replace = echt_replace
check("AO04 umziehen bricht beim Umbenennen der Datei ab: der Fehler geht an den Aufrufer, die Begleiter liegen wieder neben der alten "
      "Datei, am neuen Ort nichts",
      geworfen == "PermissionError" and baum(w4) == {"foxhome.db": b"datei", "foxhome.db-journal": b"journal", "foxhome.db-shm": b"shm"},
      f"{geworfen} {sorted(baum(w4))}")

# ---------------------------------------------------------------------------------------------------------------------
# AO05-AO07: die Einrichtung
# ---------------------------------------------------------------------------------------------------------------------
w5 = ordner()
zahl5 = alte_ablage(os.path.join(w5, "foxhome.db"))
h5 = A.Hass(w5)
ok5, e5 = einrichten(h5)
sys5 = e5.runtime_data
pfad5 = getattr(getattr(sys5, "ablage", None), "pfad", None)
zahl5_neu = sys5.ablage.zaehle() if sys5 is not None else None
zeilen_vor = None
if sys5 is not None and A.TAKTE:
    from datetime import datetime, timedelta, timezone

    takt = A.TAKTE[0][1]
    start = datetime.fromtimestamp(1765500000, tz=timezone.utc)
    asyncio.run(takt(start))
    asyncio.run(takt(start + timedelta(seconds=900)))
    zeilen_vor = sys5.ablage.zaehle()
check("AO05 die Einrichtung mit einer alten Ablage: sie liegt danach in .storage mit allen Zeilen, am alten Ort nichts mehr, und der Takt "
      "schreibt dorthin; das Log sagt es (Info)",
      ok5 is True and pfad5 == os.path.join(w5, ".storage", "foxhome.db") and zahl5_neu == zahl5
      and not os.path.lexists(os.path.join(w5, "foxhome.db")) and zeilen_vor is not None and zeilen_vor[0] == zahl5[0] + 1
      and log("INFO", "nach .storage umgezogen") and not log("WARNING", "Ablage") and not log("ERROR", "Ablage"),
      f"{ok5} {pfad5} {zahl5} {zahl5_neu} {zeilen_vor} {FANG.zeilen[-6:]}")

w6 = ordner()
alte_ablage(os.path.join(w6, ".storage", "foxhome.db"), zeilen=5)
alte_ablage(os.path.join(w6, "foxhome.db"), zeilen=2)
alt6 = lesen(os.path.join(w6, "foxhome.db"))
ok6, e6 = einrichten(A.Hass(w6))
sys6 = e6.runtime_data
check("AO06 die Einrichtung mit beiden Dateien: es gilt die in .storage, die alte bleibt Byte fuer Byte; das Log warnt",
      ok6 is True and sys6.ablage.pfad == os.path.join(w6, ".storage", "foxhome.db") and sys6.ablage.zaehle()[0] == 5
      and lesen(os.path.join(w6, "foxhome.db")) == alt6 and len(log("WARNING", "noch einmal im Konfigurationsordner")) == 1,
      f"{ok6} {getattr(getattr(sys6, 'ablage', None), 'pfad', None)} {FANG.zeilen[-6:]}")

w7 = ordner()
zahl7 = alte_ablage(os.path.join(w7, "foxhome.db"))
schreiben(os.path.join(w7, ".storage"), b"keine Ablage, eine Datei")  # .storage ist hier eine Datei: makedirs scheitert
ok7, e7 = einrichten(A.Hass(w7))
sys7 = e7.runtime_data
log7 = [z for s, z in FANG.zeilen if s == "ERROR" and "zieht nicht nach .storage um" in z]
w7b = ordner()
ok7b, e7b = einrichten(A.Hass(w7b))
check("AO07 die Einrichtung, wenn der Umzug scheitert: sie gelingt mit der Ablage am alten Ort, das Log nennt den Fehler; ein frischer "
      "Ordner beginnt in .storage",
      ok7 is True and sys7.ablage.pfad == os.path.join(w7, "foxhome.db") and sys7.ablage.zaehle() == zahl7 and len(log7) == 1
      and ok7b is True and e7b.runtime_data.ablage.pfad == os.path.join(w7b, ".storage", "foxhome.db")
      and os.path.isfile(os.path.join(w7b, ".storage", "foxhome.db")) and not os.path.lexists(os.path.join(w7b, "foxhome.db")),
      f"{ok7} {getattr(getattr(sys7, 'ablage', None), 'pfad', None)} {log7} {ok7b}")

# ---------------------------------------------------------------------------------------------------------------------
# AO08: entfernen
# ---------------------------------------------------------------------------------------------------------------------
w8 = ordner()
ordner_name = os.path.join(".storage", AUF.RESTE[0] + "-shm")  # ein Ordner mit dem Namen einer Datei: bleibt samt Inhalt
eigene = []
for name in AUF.DATEIEN + AUF.RESTE:
    for endung in ("",) + ABL.BEGLEITER:
        if os.path.join(".storage", name + endung) != ordner_name:
            eigene.append(os.path.join(".storage", name + endung))
eigene += ["foxhome.db", "foxhome.db-journal", os.path.join(".storage", "foxhome_pv_sicherung_abc123", "pv_rechnung", "2026-11.json"),
           os.path.join(".storage", "foxhome_pv_sicherung_abc123", "pv_plan_tage.csv"),
           os.path.join(".storage", "foxhome_pv_umzug_def456", "pv_plan_tage.csv"),
           os.path.join(".storage", "foxhome_pv_rechnung", "2026-11.json"),
           os.path.join(".storage", "foxhome_pv_rechnung", "pv_plan_tage.csv")]
fremde = [os.path.join(".storage", n) for n in ("foxcore_history.db", "foxcore_foxplugs_state.db", "lovelace.foxhome_dashboard",
                                                "lovelace.foxhome_links", "core.config_entries", "core.entity_registry",
                                                "foxhome.unbekannt", "foxhome_neu.db", "local_calendar.fahrtenbuch.ics")]
fremde += [os.path.join("muster20", "pv_rechnung", "2026-11.json"), os.path.join("muster20", "pv_plan_tage.csv"),
           os.path.join("foxhome_sicherung", "4d7", "foxhome_vorher.tar"), "home-assistant_v2.db", os.path.join(ordner_name, "inhalt"),
           os.path.join("anderswo", "foxhome_pv_rechnung", "2026-11.json")]
for n in eigene + fremde:
    schreiben(os.path.join(w8, n), n.encode())
w8b = ordner()  # die Ablage der PV-Rechnung einmal als Datei, einmal als Link auf einen fremden Ordner: beides bleibt
schreiben(os.path.join(w8b, ".storage", "foxhome_pv_rechnung"), b"keine Ablage")
os.symlink(os.path.join(w8, "anderswo", "foxhome_pv_rechnung"), os.path.join(w8, ".storage", "foxhome_pv_umzug_link"))
A.SPEICHER.clear()
A.AUSSTEHEND.clear()
for k in AUF.SPEICHER + ("foxcore.einstellung", "lovelace.foxhome_dashboard", "foxhome.fremd"):
    A.SPEICHER[k] = {"probe": k}
A.AUSSTEHEND["foxhome.laden"] = lambda: {"spaet": True}
h8 = A.Hass(w8)
e8 = A.Eintrag(entry_id="AO_entfernen", options={})
FANG.zeilen.clear()
try:
    asyncio.run(paket.async_remove_entry(h8, e8))
    f8 = None
except Exception as err:  # noqa: BLE001 - das Ergebnis der Pruefung
    f8 = f"{type(err).__name__}: {err}"
rest8 = baum(w8)
weg8b, fehler8b = AUF.wegraeumen(w8b)
rest8b = baum(w8b)
check("AO08 entfernen: die zehn Speicher, die vier Dateien mit Begleitern, der Rest frueherer Fassungen, die Ablage der PV-Rechnung, "
      "Zwischenordner und die Ablage am alten Ort sind weg; Fremdes bleibt (FOXcore, HAs Dashboards und Eintraege, ein unbekannter Name "
      "mit foxhome, der Ordner des Skripts der PV-Rechnung, die Sicherungen des Einspielens, ein Ordner mit dem Namen einer Datei, eine "
      "Datei und ein Link mit dem Namen der Ablage oder eines Zwischenordners)",
      f8 is None and set(rest8) == set(fremde) and all(rest8[n] == n.encode() for n in fremde)
      and os.path.islink(os.path.join(w8, ".storage", "foxhome_pv_umzug_link"))
      and weg8b == [] and fehler8b == [] and rest8b == {os.path.join(".storage", "foxhome_pv_rechnung"): b"keine Ablage"}
      and sorted(A.SPEICHER) == ["foxcore.einstellung", "foxhome.fremd", "lovelace.foxhome_dashboard"] and not A.AUSSTEHEND
      and len(log("INFO", "Ablage weggeraeumt")) == 1 and not log("WARNING", "nicht weggeraeumt"),
      f"{f8} weg zu viel: {sorted(set(fremde) - set(rest8))} uebrig: {sorted(set(rest8) - set(fremde))} {sorted(A.SPEICHER)} "
      f"{FANG.zeilen[-4:]}")

# ---------------------------------------------------------------------------------------------------------------------
# AO09: die Listen sind vollstaendig
# ---------------------------------------------------------------------------------------------------------------------
store_schluessel, unaufgeloest, db_namen = set(), [], set()
for verz, _o, dateien in os.walk(CODE):
    for d in dateien:
        if not d.endswith(".py") or d == "aufraeumen.py":
            continue
        pfad = os.path.join(verz, d)
        baum_ast = ast.parse(open(pfad, encoding="utf-8").read())
        konst = {z.targets[0].id: z.value.value for z in baum_ast.body
                 if isinstance(z, ast.Assign) and len(z.targets) == 1 and isinstance(z.targets[0], ast.Name)
                 and isinstance(z.value, ast.Constant) and isinstance(z.value.value, str)}
        for k in ast.walk(baum_ast):
            if isinstance(k, ast.Call) and (getattr(k.func, "id", None) == "Store" or getattr(k.func, "attr", None) == "Store"):
                arg = k.args[2] if len(k.args) > 2 else None
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    store_schluessel.add(arg.value)
                elif isinstance(arg, ast.Name) and arg.id in konst:
                    store_schluessel.add(konst[arg.id])
                else:
                    unaufgeloest.append((os.path.relpath(pfad, CODE), getattr(arg, "id", None)))
            if isinstance(k, ast.Constant) and isinstance(k.value, str) and re.fullmatch(r"fox(home|core)[a-z_]*\.db", k.value):
                db_namen.add(k.value)
eigene_db = {n for n in db_namen if n.startswith("foxhome")}
# Ohne die PV-Rechnung des Betreibers (oeffentliches Repo, Stufe 6c) legt niemand ihren Speicher an; aufraeumen.py nennt ihn trotzdem
# (es raeumt ihn weg, wo es ihn gibt).
PV_SPEICHER = {"foxhome.pv_rechnung"}
check("AO09 die Listen sind vollstaendig: jeder Speicher, den der Code mit HAs Store anlegt, steht in SPEICHER, jede eigene SQLite-Datei in "
      "DATEIEN, und jede Datei dort kommt im Code vor; ORDNER und ORDNER_VORSATZ wie pv_eigen (Ablage, Zwischenordner); nichts von FOXcore",
      store_schluessel == set(AUF.SPEICHER) - (set() if _pfad.MIT_PV else PV_SPEICHER)
      and unaufgeloest == [("__init__.py", "schluessel")] and eigene_db == set(AUF.DATEIEN)
      and not any(n.startswith("foxcore") for n in AUF.SPEICHER + AUF.DATEIEN + AUF.RESTE + AUF.ORDNER
                  + AUF.ORDNER_VORSATZ)
      and (PE is None or PE.ABLAGE == (".storage",) + AUF.ORDNER and AUF.ORDNER_VORSATZ == (PE.ZWISCHEN,) + PE.ZWISCHEN_FRUEHER)
      and {n for n in db_namen if n.startswith("foxcore")} and CONST.DATEI in AUF.DATEIEN and CONST.ORT == (".storage", CONST.DATEI),
      f"{sorted(store_schluessel ^ set(AUF.SPEICHER))} {unaufgeloest} {sorted(eigene_db ^ set(AUF.DATEIEN))} {sorted(db_namen)}")

# ---------------------------------------------------------------------------------------------------------------------
# AO10: Texte
# ---------------------------------------------------------------------------------------------------------------------
texte = {s: json.load(open(os.path.join(CODE, "translations", f"{s}.json"), encoding="utf-8")) for s in ("de", "en")}
roh = {s: json.dumps(t, ensure_ascii=False) for s, t in texte.items()}
check("AO10 Texte: der Einrichtungsdialog nennt den neuen Ort, deutsch und englisch, den alten nicht mehr",
      all("/config/.storage/foxhome.db" in texte[s]["config"]["step"]["user"]["description"] for s in ("de", "en"))
      and not any(re.search(r"/config/foxhome\.db", roh[s]) for s in ("de", "en")),
      str({s: texte[s]["config"]["step"]["user"]["description"][:200] for s in ("de", "en")}))

for eid in EINTRAEGE:
    TE.zentrale_vergessen(eid)
for o in ORDNER:
    shutil.rmtree(o, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
