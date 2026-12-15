"""Pruefungen fuer Stufe 4 der Gliederung, Schritt 4c, dritter Teil (11.12.2026): die Leser lesen den Haushalt der Einrichtung.

Bis dahin lasen sie die Entitaeten der Anlage aus bestand.py, auch mit einem Eintrag 1.2. Seitdem nimmt jeder Leser beim Bau die Stellen
seines Haushalts (Ausfuehrer.haushalt, ab 1.2 aus Eintrag und Untereintraegen; bestand.von, bestand.oder). Die Modulnamen (QUELLEN,
TAFEL, KATALOG ...; bis Stufe 5c2b auch HELFER, MERK und MERKZETTEL) bleiben als Bestand der Anlage fuer Tests und Werkzeuge.

  G01  am Quelltext (AST): keine Funktion und keine Methode der Integration liest einen Modulnamen, der aus bestand.py stammt (auch ueber
       andere solche Namen, Importe und Modul-Aliase), und bestand nur ueber oder() und von(). Drei Ausnahmen mit Grund: die
       Quellenweiche liest von der Tafel nur die Spalten, die nicht am Haushalt haengen; die Spur des Fahrtenbuchs nur FOXhomes eigene
       Entitaeten (FOXCAR_IDS); die Migration 1.1 -> 1.2 schreibt den Bestand der Anlage in ihren Eintrag. Die Analyse findet alle drei
       wirklich (sonst waere die Liste veraltet).
  G02  ein fremder Haushalt, der Bestand mit anderen Namen (jede Entitaet, die Namen, das Handy, das Geraet der Box, der Pfad des
       Dashboards): die Einrichtung mit einem Eintrag 1.2 hoert und liest genau, was sie mit dem Bestand hoert und liest, umbenannt;
       keine Entitaet des Bestands
  G03  die Bauvorschriften im fremden Haushalt nennen keine Entitaet des Bestands (Schatten, Laden, Meldungen, Fahrtenbuch, Box, Tafel,
       Katalog, Preise), und die Leser der Einrichtung tragen die Stellen ihres Haushalts
  G04  ein frischer Eintrag 1.2 ohne Teile (und einer mit Auto ohne Wallbox): die Einrichtung gelingt ohne FOXcar und ohne Box, der
       Katalog ohne Netzzaehler und Box,
       der Verlauf ohne Preise und Zaehler der Box; die Tafel ohne alte Entitaeten (die PV-Rechnung liest dann nur FOXhomes Ladestand)
  G05  der Bestand: die Modulnamen sind die Bauvorschriften im Bestand
  G06  am Quelltext (AST): keine Funktion nutzt `self`, ohne es als Parameter zu haben (beim Umbau lasen vier statische Methoden
       self.stellen; Python merkt das erst beim Aufruf)

    /opt/homebrew/bin/python3.14 -I -B tests/test_haushalt.py
"""

from __future__ import annotations

import ast
import asyncio
import importlib
import os
import re
import sys
import tempfile
from datetime import datetime, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

E = importlib.import_module("custom_components.foxhome.kern.einrichtung")
bestand = importlib.import_module("custom_components.foxhome.bestand")
SCH = importlib.import_module("custom_components.foxhome.schatten")
SL = importlib.import_module("custom_components.foxhome.schatten_laden")
SM = importlib.import_module("custom_components.foxhome.schatten_meldungen")
SF = importlib.import_module("custom_components.foxhome.schatten_fahrtenbuch")
SB = importlib.import_module("custom_components.foxhome.schatten_box")
QW = importlib.import_module("custom_components.foxhome.quellenweiche")
KAT = importlib.import_module("custom_components.foxhome.katalog")
VQ = importlib.import_module("custom_components.foxhome.verlauf_quellen")
LE = importlib.import_module("custom_components.foxhome.laden_eigen")
FE = importlib.import_module("custom_components.foxhome.fahrtenbuch_eigen")
BE = importlib.import_module("custom_components.foxhome.box_eigen")
BZ = importlib.import_module("custom_components.foxhome.box_zugang")
C = importlib.import_module("custom_components.foxhome.const")

ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    """Wie in den anderen Suiten: still, wenn es stimmt; sonst eine Zeile FEHLER (die zaehlen die Mutationsproben)."""
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:1500])


# ---------------------------------------------------------------------------------------------------------------------
# G01 am Quelltext
# ---------------------------------------------------------------------------------------------------------------------
WURZEL = os.path.join(_pfad.WURZEL, "custom_components", "foxhome")
ERLAUBT_BESTAND = {"oder", "von"}  # was Funktionen von bestand lesen duerfen (bestand.haushalt() nur auf Modulebene)
AUSNAHMEN = {("quellenweiche.py", "Quellenweiche", "TAFEL"), ("fahrtenbuch_eigen.py", "Spur", "FOXCAR_IDS"),
             ("migration.py", "nach_1_2", "bestand.haushalt")}  # die Migration schreibt den Bestand der Anlage in ihren Eintrag


def analyse(wurzel: str):
    """Je Modul die aus bestand abgeleiteten Modulnamen und die Lesestellen in Funktionen, Methoden und Klassen:
    [(modul, oberster Name, gelesener Name, Zeile)]."""
    baeume = {}
    for wo, _, dateien in os.walk(wurzel):
        for d in dateien:
            if d.endswith(".py") and d != "bestand.py":
                p = os.path.join(wo, d)
                with open(p, encoding="utf-8") as f:
                    baeume[os.path.relpath(p, wurzel).replace(os.sep, "/")] = ast.parse(f.read())

    def modulpfad(modul, ebene, name):
        teile = modul.split("/")[:-1]
        if ebene > 1:
            teile = teile[:len(teile) - (ebene - 1)]
        pfad = "/".join(teile + (name.split(".") if name else []))
        for kandidat in (pfad + ".py", pfad + "/__init__.py"):
            if kandidat in baeume:
                return kandidat
        return None

    abg = {m: set() for m in baeume}
    importe = {m: {} for m in baeume}
    module = {m: {} for m in baeume}
    for m, b in baeume.items():
        for k in b.body:
            if isinstance(k, ast.ImportFrom) and k.level:
                q = modulpfad(m, k.level, k.module)
                for a in k.names:
                    if q:
                        importe[m][a.asname or a.name] = (q, a.name)
                    else:
                        qm = modulpfad(m, k.level, ((k.module + ".") if k.module else "") + a.name)
                        if qm:
                            module[m][a.asname or a.name] = qm

    def stammt(knoten, m):
        for n in ast.walk(knoten):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in abg[m]:
                return True
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                if n.value.id == "bestand":
                    return True
                if n.value.id in module[m] and n.attr in abg[module[m][n.value.id]]:
                    return True
        return False

    while True:
        neu = False
        for m, b in baeume.items():
            for lokal, (q, name) in importe[m].items():
                if name in abg[q] and lokal not in abg[m]:
                    abg[m].add(lokal)
                    neu = True
            for k in b.body:
                if isinstance(k, (ast.Assign, ast.AnnAssign)) and k.value is not None and stammt(k.value, m):
                    for t in (k.targets if isinstance(k, ast.Assign) else [k.target]):
                        for n in ast.walk(t):
                            if isinstance(n, ast.Name) and n.id not in abg[m]:
                                abg[m].add(n.id)
                                neu = True
        if not neu:
            break
    stellen = []
    for m, b in sorted(baeume.items()):
        for k in b.body:
            if not isinstance(k, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            for n in ast.walk(k):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in abg[m]:
                    stellen.append((m, k.name, n.id, n.lineno))
                elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                    if n.value.id == "bestand" and n.attr not in ERLAUBT_BESTAND:
                        stellen.append((m, k.name, "bestand." + n.attr, n.lineno))
                    elif n.value.id in module[m] and n.attr in abg[module[m][n.value.id]]:
                        stellen.append((m, k.name, n.value.id + "." + n.attr, n.lineno))
    return abg, stellen


abg, stellen = analyse(WURZEL)
offen = [s for s in stellen if (s[0], s[1], s[2]) not in AUSNAHMEN]
gefunden = {(s[0], s[1], s[2]) for s in stellen}
check("G01 keine Funktion und keine Methode liest einen Namen aus dem Bestand (nur bestand.oder und von); die drei Ausnahmen gibt "
      "es wirklich, und die Analyse erkennt die Modulnamen der Leser als abgeleitet",
      not offen and AUSNAHMEN <= gefunden
      and {"QUELLEN", "AUTO_NAME"} <= abg["schatten.py"] and {"TAFEL"} <= abg["quellenweiche.py"]
      and {"FOXCAR_IDS", "TAFEL"} <= abg["fahrtenbuch_eigen.py"] and {"KATALOG"} <= abg["katalog.py"]
      and {"FREIGABEN", "ERLAUBT"} <= abg["uebernahme.py"],
      str(offen))

# Gegenprobe der Analyse: eine Methode, die QUELLEN liest, ein Alias-Zugriff und ein bestand.AUTO in einer Funktion fallen auf
with tempfile.TemporaryDirectory(prefix="foxhome_g01_") as probe:
    with open(os.path.join(probe, "a.py"), "w", encoding="utf-8") as f:
        f.write("from . import bestand\nQUELLEN = {'x': bestand.AUTO['x']}\nDAVON = dict(QUELLEN)\n"
                "class K:\n    def f(self):\n        return DAVON['x']\n"
                "def g():\n    return bestand.AUTO['y']\n"
                "def h():\n    return bestand.oder(None)\n"
                "def j():\n    return bestand.haushalt()\n")
    with open(os.path.join(probe, "b.py"), "w", encoding="utf-8") as f:
        f.write("from . import a as AA\nfrom .a import QUELLEN\n"
                "def i():\n    return AA.DAVON, QUELLEN\n")
    _, stellen_probe = analyse(probe)
check("G01 Gegenprobe: die Analyse findet abgeleitete Namen in Methoden, ueber Importe und Aliase, bestand.AUTO und bestand.haushalt() "
      "in Funktionen; bestand.oder bleibt erlaubt",
      sorted((s[0], s[1], s[2]) for s in stellen_probe)
      == [("a.py", "K", "DAVON"), ("a.py", "g", "bestand.AUTO"), ("a.py", "j", "bestand.haushalt"), ("b.py", "i", "AA.DAVON"),
          ("b.py", "i", "QUELLEN")],
      str(stellen_probe))

# ---------------------------------------------------------------------------------------------------------------------
# Der fremde Haushalt: der Bestand mit anderen Namen
# ---------------------------------------------------------------------------------------------------------------------
ENTITAET = re.compile(r"^[a-z_]+\.[a-z0-9_]+$")
GERAET = bestand.WALLBOX[E.BOX_GERAET]


def fremd(wert):
    if isinstance(wert, str):
        if ENTITAET.match(wert):
            domaene, rest = wert.split(".", 1)
            return f"{domaene}.fremd_{rest}"
        if wert.startswith("/"):
            return "/fremd" + wert
        return "fremd_" + wert
    if isinstance(wert, (list, tuple)):
        return type(wert)(fremd(w) for w in wert)
    return wert


h_best = bestand.haushalt()
h_fremd = E.Haushalt(haupt={k: fremd(v) for k, v in h_best.haupt.items()},
                     teile=[E.Teil(t.art, t.kennung, t.titel, {k: (v if k == E.BOX_ART else fremd(v)) for k, v in t.daten.items()})
                            for t in h_best.teile])
BESTAND_IDS = {v for d in (bestand.AUTO, bestand.WALLBOX, bestand.HAUPT) for v in d.values() if isinstance(v, str) and ENTITAET.match(v)}


def umbenannt(eid: str) -> str:
    """Wie eine Entitaet des Bestands im fremden Haushalt heisst; die Sensoren der Box tragen das Geraet als Praefix."""
    if eid in BESTAND_IDS:
        return fremd(eid)
    if eid.startswith(f"sensor.{GERAET}_"):
        return "sensor.fremd_" + eid[len("sensor."):]
    return eid


def ist_bestand(eid: str) -> bool:
    return eid in BESTAND_IDS or eid.startswith(f"sensor.{GERAET}_")


def einrichten(eintrag, entry_id):
    """Richtet die Integration gegen die Attrappe ein und gibt (ok, gehoert, gelesen, system): die entity_ids, auf die sie hoert, und die
    sie liest (bei der Einrichtung, je Leser einmal seine Quellen und in einem Takt des Lesesystems, der den Katalog liest)."""
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.SPEICHER, A.AUSSTEHEND):
        liste.clear()  # auch der Speicher: sonst fuehrte der zweite Lauf fort, was der erste uebernommen hat (pv_eigen.vorbereiten)
    hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_haushalt_"))
    gelesen = []
    lesen = hass.states.get
    hass.states.get = lambda eid: (gelesen.append(eid), lesen(eid))[1]
    eintrag.entry_id = entry_id
    ok = asyncio.run(paket.async_setup_entry(hass, eintrag))
    system = eintrag.runtime_data
    jetzt = 1_765_450_000.0
    for leser in (system.schatten, system.laden, system.meldungen, system.fahrtenbuch):
        if leser is not None:
            leser.quellen(jetzt)
    if system.box_eigen is not None:
        system.box_eigen._quellen(jetzt)
    asyncio.run(system.takt(datetime.fromtimestamp(jetzt, tz=timezone.utc)))
    gehoert = {eid for ids, _ in A.ZUSTANDSHOERER + A.MELDEHOERER for eid in ids}
    return ok, gehoert, {e for e in gelesen if isinstance(e, str)}, system


def versuche(f, *args, **kw):
    """(Ergebnis, None) oder (None, Ausnahme): eine Mutation, die abstuerzen laesst, soll als FEHLER zaehlen, nicht als Absturz."""
    try:
        return f(*args, **kw), None
    except Exception as fehler:  # noqa: BLE001
        return None, fehler


def eintrag_1_2(h, optionen=None):
    eintrag = A.Eintrag(options=optionen)
    eintrag.version, eintrag.minor_version = 1, 2
    eintrag.data = E.eintrag_daten(h)
    eintrag.subentries = {u.subentry_id: u for u in (A.Untereintrag(data=dict(t.daten), subentry_type=t.art, title=t.titel,
                                                                    unique_id=t.kennung) for t in E.untereintraege(h))}
    return eintrag


ok_b, gehoert_b, gelesen_b, sys_b = einrichten(A.Eintrag(), "haushalt_bestand")
# der fremde Eintrag mit einem Teil des Box-Zugangs: dann richtet die Einrichtung die Zugangsprobe ein (ohne Benutzer und Passwort
# meldet sie nur, was fehlt; ihre Aufgabe schliesst die Attrappe ungelaufen)
ok_f, gehoert_f, gelesen_f, sys_f = einrichten(eintrag_1_2(h_fremd, {C.ELLI_ADRESSE: "https://box.invalid"}), "haushalt_fremd")
check("G02 fremder Haushalt (Eintrag 1.2): die Einrichtung hoert auf genau das, worauf sie mit dem Bestand hoert, umbenannt, und auf keine "
      "Entitaet des Bestands",
      # seit Stufe 5c2b (12.12.2026) 22 (bis dahin 58): auf die Helfer des Autos hoert keiner mehr, gelesen wird dasselbe (am Stand 7f7e827
      # verglichen: 50 Entitaeten, nach Domaene gleich)
      ok_b is True and ok_f is True and len(gehoert_b) > 20 and {umbenannt(e) for e in gehoert_b} == gehoert_f
      and not [e for e in gehoert_f if ist_bestand(e)],
      f"fehlen {sorted({umbenannt(e) for e in gehoert_b} - gehoert_f)[:20]} zuviel {sorted(gehoert_f - {umbenannt(e) for e in gehoert_b})[:20]}")
benutzt_b = gehoert_b | gelesen_b
teil_ids = {name: {k for k, v in d.items() if isinstance(v, str) and ENTITAET.match(v) and v in benutzt_b}
            for name, d in (("auto", bestand.AUTO), ("wallbox", bestand.WALLBOX), ("haupt", bestand.HAUPT))}
check("G02 fremder Haushalt: sie liest genau, was sie mit dem Bestand liest, umbenannt, und keine Entitaet des Bestands; mit dem Bestand "
      "hoert oder liest sie dabei alle Entitaeten der Wallbox, die des Haupteintrags bis auf die Preise (die liest der Verlauf beim "
      "Rechnen) und mindestens 16 des Autos (bis Stufe 5c2b 50, mit den Helfern; die anderen sind der Kalender, ein Ziel, und Vorlagen, "
      "die die Leser bei der Einrichtung nicht lesen)",
      {umbenannt(e) for e in gelesen_b} == gelesen_f and not [e for e in gelesen_f if ist_bestand(e)]
      and teil_ids["wallbox"] == {k for k, v in bestand.WALLBOX.items() if isinstance(v, str) and ENTITAET.match(v)}
      and teil_ids["haupt"] == {k for k, v in bestand.HAUPT.items() if isinstance(v, str) and ENTITAET.match(v)} - {"arbeitspreis", "grundpreis"}
      and len(teil_ids["auto"]) >= 16,
      f"fehlen {sorted({umbenannt(e) for e in gelesen_b} - gelesen_f)[:20]} zuviel {sorted(gelesen_f - {umbenannt(e) for e in gelesen_b})[:20]} "
      f"Auto {len(teil_ids['auto'])}, nicht benutzt {sorted(set(bestand.AUTO) - teil_ids['auto'])}")

# ---------------------------------------------------------------------------------------------------------------------
# G03 die Bauvorschriften im fremden Haushalt
# ---------------------------------------------------------------------------------------------------------------------


def werte(x):
    """Alle Zeichenketten in einer Struktur (dicts mit Schluesseln, Listen, Datenklassen)."""
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from werte(k)
            yield from werte(v)
    elif isinstance(x, (list, tuple, set, frozenset)):
        for v in x:
            yield from werte(v)
    elif hasattr(x, "__dataclass_fields__"):
        for name in x.__dataclass_fields__:
            yield from werte(getattr(x, name))


stellen_fremd = {
    "schatten": SCH.stellen(h_fremd), "laden": SL.stellen(h_fremd), "meldungen": SM.stellen(h_fremd), "fahrtenbuch": SF.stellen(h_fremd),
    "box": SB.stellen(h_fremd), "tafel": QW.tafel(h_fremd), "katalog": KAT.katalog(h_fremd), "preise": VQ.preise(h_fremd),
    # bis Stufe 5c2b (12.12.2026) dazu Merker und Ziele von 3a, Merkzettel und Parkplatz des Fahrtenbuchs (Helfer des Autos)
    "box_namen": BE.namen(SB.stellen(h_fremd)), "spur": FE.spur_abschnitte(h_fremd),
}
aus_bestand = {k: sorted({w for w in werte(v) if ist_bestand(w)}) for k, v in stellen_fremd.items()}
check("G03 die Bauvorschriften im fremden Haushalt nennen keine Entitaet des Bestands, und die Namen und Links sind die fremden",
      not any(aus_bestand.values())
      and stellen_fremd["schatten"].auto_name == "fremd_" + bestand.AUTO[E.AUTO_NAME]
      and stellen_fremd["laden"].handy == ("notify", "fremd_" + bestand.HANDY)
      and stellen_fremd["meldungen"].namen.url == stellen_fremd["laden"].namen.url == "/fremd" + bestand.HAUPT[E.HAUPT_DASHBOARD] + "/foxcar"
      and stellen_fremd["box"].geraet == "fremd_" + GERAET and stellen_fremd["box_namen"].praefix == "sensor.fremd_" + GERAET,
      str({k: v for k, v in aus_bestand.items() if v}))
leser_f = {"schatten": sys_f.schatten.stellen, "laden": sys_f.laden.stellen, "meldungen": sys_f.meldungen.stellen,
           "fahrtenbuch": sys_f.fahrtenbuch.stellen, "box": sys_f.box_eigen.stellen}
check("G03 die Leser der Einrichtung tragen die Stellen ihres Haushalts (Schatten, Laden, Meldungen, Fahrtenbuch, Box), der Ausfuehrer "
      "meldet an sein Handy, das Lesesystem fuehrt den Katalog des Haushalts",
      all(leser_f[k] == stellen_fremd[k] for k in leser_f) and sys_f.fahrtenbuch.spur.stellen == stellen_fremd["fahrtenbuch"]
      and E.handy(sys_f.ausfuehrer.haushalt) == "fremd_" + bestand.HANDY and sys_f.katalog == stellen_fremd["katalog"]
      and sys_b.katalog == KAT.katalog()
      and sys_f.verlauf._preise == stellen_fremd["preise"] and sys_f.verlauf._zaehler_box == fremd(bestand.WALLBOX[E.BOX_ZAEHLER])
      and sys_b.verlauf._preise == (VQ.ARBEITSPREIS, VQ.GRUNDPREIS),
      str({k: leser_f[k] == stellen_fremd[k] for k in leser_f}))



def zugang_liest(h):
    """Was die Zugangsprobe der Box liest (box_zugang.pruefen), solange die Box nicht frei ist (ohne Zustand: bis sie aufgibt)."""
    hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_zugang_"))
    gelesen = []
    lesen = hass.states.get
    hass.states.get = lambda eid: (gelesen.append(eid), lesen(eid))[1]

    async def warten(_s):
        return None

    ergebnis = asyncio.run(BZ.pruefen(hass, None, [], lambda _e: None, warten, uhr=lambda: 0.0, haushalt=h))
    return set(gelesen), ergebnis.get("ergebnis", "")


hass_f = sys_f.ausfuehrer.hass
hass_f.services.angemeldet.add(("notify", "fremd_" + bestand.HANDY))
gemeldet_f = sys_f.ausfuehrer.melden({"title": "t", "message": "m"})
letzter_f = hass_f.services.echte_aufrufe()[-1][0][:2] if hass_f.services.echte_aufrufe() else None
bestand_verweigert = sys_f.ausfuehrer.rufen("notify", bestand.HANDY, {"title": "t", "message": "m"}) is False
zugang_f, zugang_b = zugang_liest(h_fremd), zugang_liest(None)
gerufen_mit = {}
pruefen_echt = BZ.pruefen
BZ.pruefen = lambda *args, **kw: gerufen_mit.update(kw)
try:
    sys_f.zugang_pruefen()
finally:
    BZ.pruefen = pruefen_echt
check("G03 die Lesestellen ausserhalb der Quellen: der Ausfuehrer meldet ans Handy seines Haushalts (das des Bestands verweigert er), "
      "FOXdev verlinkt in sein Dashboard, die PV-Rechnung liest den Ladestand nach der Tafel des Haushalts, die Zugangsprobe die "
      "Transaktion seiner Box",
      gemeldet_f is True and letzter_f == ("notify", "fremd_" + bestand.HANDY) and bestand_verweigert
      and sys_f.geraete is not None
      and sys_f.geraete.meldungen.quellen(1_765_450_000.0).url == E.ansicht(h_fremd, "foxdev") != bestand.LINK_FOXDEV
      and sys_b.geraete.meldungen.quellen(1_765_450_000.0).url == bestand.LINK_FOXDEV
      and (sys_f.pv.ladestand_quellen() == QW.recorder_quellen("ladestand", "4b", True, QW.tafel(h_fremd))
           and sys_b.pv.ladestand_quellen() == QW.recorder_quellen("ladestand", "4b", True, QW.TAFEL) != sys_f.pv.ladestand_quellen()
           if _pfad.MIT_PV else sys_f.pv is None and sys_b.pv is None)  # ohne die PV-Rechnung (oeffentlich) keine
      and zugang_f == ({SB.stellen(h_fremd).quellen["transaktion"]}, zugang_b[1])
      and zugang_b[0] == {SB.QUELLEN["transaktion"]} and "12 h" in zugang_b[1] and gerufen_mit.get("haushalt") == h_fremd,
      str((gemeldet_f, letzter_f, bestand_verweigert, zugang_f, zugang_b, gerufen_mit.get("haushalt") == h_fremd)))

# ---------------------------------------------------------------------------------------------------------------------
# G04 ein frischer Eintrag 1.2 ohne Teile
# ---------------------------------------------------------------------------------------------------------------------
eintrag_0 = eintrag_1_2(E.Haushalt())
frisch, fehler_0 = versuche(einrichten, eintrag_0, "haushalt_frisch")
ok_0, gehoert_0, gelesen_0, sys_0 = frisch if frisch is not None else (fehler_0, set(), set(), None)
namen_0 = {g.name for g in sys_0.katalog} if sys_0 is not None else set()
da_0, fehler_da_0 = versuche(BE.ladestation_da, A.Hass(tempfile.mkdtemp(prefix="foxhome_da_")), E.Haushalt())


def entladen(eintrag):
    """Entlaedt die Integration (async_unload_entry): ohne FOXcar darf das Entladen an keinem fehlenden Teil scheitern."""
    return asyncio.run(paket.async_unload_entry(A.Hass(tempfile.mkdtemp(prefix="foxhome_entladen_")), eintrag))


entladen_0, fehler_entladen_0 = versuche(entladen, eintrag_0) if frisch is not None else (None, None)
check("G04 frischer Eintrag 1.2 ohne Teile: die Einrichtung gelingt ohne FOXcar (Schatten, Laden, Meldungen, Fahrtenbuch) und ohne Box; "
      "der Katalog ohne Netzzaehler, Box, Wetter und Anwesenheit; gehoert und gelesen wird keine Entitaet des Bestands; sie entlaedt "
      "ohne Fehler",
      ok_0 is True and entladen_0 is True and sys_0.schatten is None and sys_0.laden is None and sys_0.meldungen is None and sys_0.fahrtenbuch is None
      and sys_0.box_eigen is None and da_0 is False
      and not {"netz_w", "wallbox_status", "wallbox_w", "wetter", "anwesenheit"} & namen_0 and "haus_w" in namen_0
      and not [e for e in gehoert_0 | gelesen_0 if ist_bestand(e)] and VQ.preise(E.Haushalt()) == (None, None)
      and sys_0.verlauf._preise == (None, None) and sys_0.verlauf._zaehler_box is None,
      f"{fehler_0!r} {fehler_da_0!r} {fehler_entladen_0!r} {sorted(namen_0)} {sorted(e for e in gehoert_0 | gelesen_0 if ist_bestand(e))}")

h_nur_auto = E.Haushalt(haupt=h_fremd.haupt, teile=tuple(x for x in h_fremd.teile if x.art != E.WALLBOX))
eintrag_nur_auto = eintrag_1_2(h_nur_auto)
nur_auto, fehler_nur_auto = versuche(einrichten, eintrag_nur_auto, "haushalt_nur_auto")
entladen_nur_auto, fehler_entladen_nur_auto = versuche(entladen, eintrag_nur_auto) if nur_auto is not None else (None, None)
check("G04 ein Auto ohne Wallbox: die Einrichtung gelingt ohne FOXcar und ohne Box (FOXcar liest Zaehler, Leistung und Stecker der "
      "Wallbox); sie entlaedt ohne Fehler",
      nur_auto is not None and nur_auto[0] is True and entladen_nur_auto is True and nur_auto[3].schatten is None and nur_auto[3].laden is None
      and nur_auto[3].meldungen is None and nur_auto[3].fahrtenbuch is None and nur_auto[3].box_eigen is None,
      f"{fehler_nur_auto!r} {fehler_entladen_nur_auto!r}")

tafel_0, fehler_tafel_0 = versuche(QW.tafel, E.Haushalt())
quellen_0, _ = versuche(lambda: (QW.recorder_quellen("ladestand", "4b", True, tafel_0), QW.recorder_quellen("ladestand", "4b", False, tafel_0)))
check("G04 ohne das Teil Auto steht die Tafel ohne alte Entitaeten; die PV-Rechnung liest den Ladestand dann nur aus FOXhomes eigenem "
      "Sensor (uebernommen) oder gar nicht (sonst brach ihr Lauf mit KeyError ab)",
      tafel_0 is not None and all(r.entitaet is None for r in tafel_0.values() if r.erzeuger in ("1", "2", "3a"))
      and quellen_0 == ([("sensor.foxcar_ladestand", None, QW.FOXCAR_BEGINN, None)], [])
      and QW.recorder_quellen("ladestand", "4b", False, QW.TAFEL) == [(bestand.AUTO["ladestand"], None, None, None)],
      f"{fehler_tafel_0!r} {quellen_0}")

# ---------------------------------------------------------------------------------------------------------------------
# G05 der Bestand
# ---------------------------------------------------------------------------------------------------------------------
st_sch, st_sl, st_sm, st_sf, st_sb = (m.stellen(h_best) for m in (SCH, SL, SM, SF, SB))
check("G05 die Modulnamen sind die Bauvorschriften im Bestand (Tests und Werkzeuge lesen sie weiter)",
      (SCH.QUELLEN, SCH.HA_SCHAETZUNG, SCH.AUTO_NAME) == (st_sch.quellen, st_sch.ha_schaetzung, st_sch.auto_name)
      and (SL.QUELLEN, SL.VORLAGEN, SL.HANDY, SL.NAMEN) == (st_sl.quellen, st_sl.vorlagen, st_sl.handy, st_sl.namen)
      and (SM.QUELLEN, SM.KALENDER, SM.NAMEN, SM.HANDY) == (st_sm.quellen, st_sm.kalender, st_sm.namen, st_sm.handy)
      and (SF.QUELLEN, SF.SPUR_IDS, SF.NAMEN, SF.SPUR_DAUER) == (st_sf.quellen, st_sf.spur_ids, st_sf.namen, st_sf.spur_dauer)
      and (SB.QUELLEN, SB.EINHEIT, SB.BOX_ZIELE) == (st_sb.quellen, st_sb.einheit, st_sb.box_ziele)
      and QW.TAFEL == QW.tafel(h_best) and KAT.KATALOG == KAT._katalog(h_best) and (VQ.ARBEITSPREIS, VQ.GRUNDPREIS) == VQ.preise(h_best)
      and BE.NAMEN == BE.namen(st_sb)
      and bestand.oder(None) == h_best and bestand.von(None) == h_best and bestand.oder(h_fremd) is h_fremd,
      "")

# ---------------------------------------------------------------------------------------------------------------------
# G06 self nur mit Parameter
# ---------------------------------------------------------------------------------------------------------------------


def self_ohne_parameter(wurzel: str):
    funde = []
    for wo, _, dateien in os.walk(wurzel):
        for d in dateien:
            if not d.endswith(".py"):
                continue
            p = os.path.join(wo, d)
            with open(p, encoding="utf-8") as f:
                baum = ast.parse(f.read())

            def besuche(knoten, gebunden):
                for kind in ast.iter_child_nodes(knoten):
                    if isinstance(kind, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                        a = kind.args
                        namen = {x.arg for x in a.posonlyargs + a.args + a.kwonlyargs}
                        namen |= {x.arg for x in (a.vararg, a.kwarg) if x is not None}
                        besuche(kind, gebunden | namen)
                    elif isinstance(kind, ast.ClassDef):
                        besuche(kind, set())
                    else:
                        if isinstance(kind, ast.Name) and kind.id == "self" and "self" not in gebunden:
                            funde.append((os.path.relpath(p, wurzel), kind.lineno))
                        besuche(kind, gebunden)

            besuche(baum, set())
    return funde


with tempfile.TemporaryDirectory(prefix="foxhome_g06_") as probe:
    with open(os.path.join(probe, "a.py"), "w", encoding="utf-8") as f:
        f.write("class K:\n    @staticmethod\n    def f(x):\n        return self.y\n"
                "    def g(self):\n        return [lambda: self.y, (lambda z: z)(self)]\n"
                "def h():\n    return self\n")
    probe_funde = self_ohne_parameter(probe)
funde_g06 = self_ohne_parameter(WURZEL)
check("G06 keine Funktion der Integration nutzt self ohne Parameter (Gegenprobe: die statische Methode und die Funktion fallen auf, die "
      "Lambda in der Methode nicht)",
      funde_g06 == [] and probe_funde == [("a.py", 4), ("a.py", 8)], f"{funde_g06} {probe_funde}")

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
