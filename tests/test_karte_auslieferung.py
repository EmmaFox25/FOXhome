"""Pruefungen fuer Stufe 5a der Gliederung (12.12.2026; docs/gliederung_plan_2026-12-08.md, Abschnitt 5, Punkt 1): FOXhome liefert die
Karte selbst aus (karte.py). Bis hier kopierte der Betreiber foxhome-karten.js von Hand nach /config/www/foxhome und trug sie als
Ressource ein. Jetzt liegt sie in custom_components/foxhome/frontend/, und die Einrichtung meldet einmal je Lauf von HA einen statischen
Pfad, den Lader mit fester Adresse und den Lader als Zusatzmodul des Frontends an. Was nur HA selbst zeigen kann (HTTP, die Seite von HA,
der Browser), prueft werkzeuge/karte_ha.py in HA.

  KA01  die erste Einrichtung: der statische Pfad /foxhome_karte auf frontend/ der Integration mit langen Cache-Zeiten, der Lader unter
        /api/foxhome/karte_lader.js ohne Anmeldung (unter /api/, das HAs Service Worker immer aus dem Netz holt) und der Lader als
        Zusatzmodul (kein ES5), je genau einmal; die Einrichtung gelingt
  KA02  eine zweite Einrichtung im selben Lauf von HA (Neuladen des Eintrags): nichts doppelt, keine Warnung
  KA03  die Antwort des Laders: 200, JavaScript, ohne Cache, genau eine Zeile, die die Karte unter dem statischen Pfad mit den ersten 12
        Zeichen ihrer sha256 laedt
  KA04  ein neuer Kartenstand ohne Neustart: andere Bytes, andere Pruefsumme; gemerkt je mtime und Groesse (gleiche mtime und Groesse
        rechnen nicht neu)
  KA05  ohne Datei: der Lader antwortet trotzdem (200, ohne Cache) mit einer Zeile, die es in der Konsole meldet; das Log warnt
  KA06  ohne HTTP: eine Warnung, kein Lader, kein Zusatzmodul, die Einrichtung gelingt trotzdem; eine spaetere Einrichtung mit HTTP
        meldet alles an
  KA07  ohne Frontend: Pfad und Lader angemeldet, das Zusatzmodul nicht, eine Warnung; die Einrichtung gelingt
  KA08  entfernen: das Zusatzmodul ist heraus, Pfad und Lader bleiben (HA kann sie nicht abmelden); eine neue Einrichtung meldet nur das
        Zusatzmodul wieder an
  KA09  Dateien: die Karte liegt in frontend/ der Integration (mit ihren Karten; seit Stufe 6d mit der Version aus manifest.json, bis
        dahin 0.18.86), nicht mehr unter www/foxhome; dort bleiben
        Bilder (seit 5e auch anlage.webp) und die Musik-Bibliothek; die Karte holt sie seit 5e nur ueber logo_basis der Konfiguration (ohne Vorgabe
        im Code); manifest.json ordnet FOXhome nach frontend und http
  KA10  der Uebergang: die Karte meldet ihre Elemente nur an, wenn es sie noch nicht gibt (Ressource und Lader laden dieselbe Datei)
  KA11  das Icon (seit 0.20.1, 16.12.2026): brand/ der Integration (HA zeigt es seit 2026.3 selbst) enthaelt genau icon.png mit
        256 x 256 und icon@2x.png mit 512 x 512, je PNG in RGBA mit 8 Bit ohne Zeilensprung; freigestellt (Ecken durchsichtig, ein
        Viertel der Flaeche deckend), beschnitten (die lange Seite beruehrt beide Raender) und auf der kurzen mittig

    /opt/homebrew/bin/python3.14 -I -B tests/test_karte_auslieferung.py
"""

from __future__ import annotations

import asyncio
import hashlib
import importlib
import json
import logging
import os
import re
import shutil
import struct
import sys
import tempfile
import zlib

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

KA = importlib.import_module("custom_components.foxhome.karte")
TE = importlib.import_module("custom_components.foxhome.teile")
CODE = os.path.join(_pfad.WURZEL, "custom_components", "foxhome")
KARTE = os.path.join(CODE, "frontend", "foxhome-karten.js")
WWW = os.path.join(_pfad.WURZEL, "www", "foxhome")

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


def ordner(vorsatz="foxhome_karte_"):
    o = tempfile.mkdtemp(prefix=vorsatz)
    ORDNER.append(o)
    return o


class Fang(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.zeilen = []

    def emit(self, record):
        self.zeilen.append((record.levelname, record.getMessage()))


FANG = Fang()
logging.getLogger("custom_components.foxhome").addHandler(FANG)
logging.getLogger("custom_components.foxhome").setLevel(logging.DEBUG)


def einrichten(hass):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.SPEICHER, A.AUSSTEHEND):
        liste.clear()
    hass.register_fehlt = set(A.OHNE_LADESTATION)
    e = A.Eintrag(entry_id=f"KA_{len(EINTRAEGE)}", options={})
    EINTRAEGE.append(e.entry_id)
    FANG.zeilen.clear()
    try:
        ok = asyncio.run(paket.async_setup_entry(hass, e))
    except Exception as err:  # noqa: BLE001 - das Ergebnis der Pruefung
        ok = f"{type(err).__name__}: {err}"
    return ok, e


def warnungen(text=""):
    return [z for s, z in FANG.zeilen if s == "WARNING" and text in z]


def bild(hass):
    """Was angemeldet ist: Pfade (Adresse, Ordner, Cache), Ansichten (Adresse, Name, Anmeldung) und Zusatzmodule."""
    return ([(p.url_path, p.path, p.cache_headers) for p in hass.http.pfade],
            [(v.url, v.name, v.requires_auth) for v in hass.http.ansichten], list(hass.zusatzmodule))


def antwort(ansicht):
    return asyncio.run(ansicht.get(None))


SOLL = ([("/foxhome_karte", os.path.join(CODE, "frontend"), True)], [("/api/foxhome/karte_lader.js", "foxhome:karte_lader", False)],
        [("modul", "/api/foxhome/karte_lader.js")])

# ---------------------------------------------------------------------------------------------------------------------
# KA01-KA03: einrichten, zweimal, die Antwort
# ---------------------------------------------------------------------------------------------------------------------
h1 = A.Hass(ordner())
ok1, e1 = einrichten(h1)
bild1, warn1 = bild(h1), warnungen()
check("KA01 die erste Einrichtung: der statische Pfad /foxhome_karte auf frontend/ der Integration mit langen Cache-Zeiten, der Lader "
      "unter /api/foxhome/karte_lader.js ohne Anmeldung (unter /api/, das HAs Service Worker immer aus dem Netz holt) und der Lader als "
      "Zusatzmodul (kein ES5), je genau einmal; die Einrichtung gelingt",
      ok1 is True and bild1 == SOLL and os.path.realpath(KA.ORDNER) == os.path.realpath(os.path.join(CODE, "frontend")),
      f"{ok1} {bild1} {warn1}")

ok1b, _e1b = einrichten(h1)
check("KA02 eine zweite Einrichtung im selben Lauf von HA (Neuladen des Eintrags): nichts doppelt, keine Warnung",
      ok1b is True and bild(h1) == SOLL and warnungen() == [], f"{ok1b} {bild(h1)} {warnungen()}")

with open(KARTE, "rb") as f:
    sha = hashlib.sha256(f.read()).hexdigest()
a3 = antwort(h1.http.ansichten[0]) if h1.http.ansichten else None
check("KA03 die Antwort des Laders: 200, JavaScript, ohne Cache, genau eine Zeile, die die Karte unter dem statischen Pfad mit den ersten "
      "12 Zeichen ihrer sha256 laedt",
      a3 is not None and a3.status == 200 and a3.content_type == "text/javascript" and a3.headers == {"Cache-Control": "no-cache"}
      and a3.text == f'import "/foxhome_karte/foxhome-karten.js?v={sha[:12]}";\n',
      f"{vars(a3) if a3 else None} {sha[:12]}")

# ---------------------------------------------------------------------------------------------------------------------
# KA04-KA05: neuer Stand, keine Datei
# ---------------------------------------------------------------------------------------------------------------------
w4 = ordner()
p4 = os.path.join(w4, "foxhome-karten.js")
with open(p4, "wb") as f:
    f.write(b"export const VERSION = \"probe-1\";\n")
lader4 = KA._lader(A.Hass(w4), p4)
t4a = antwort(lader4).text
st4 = os.stat(p4)
with open(p4, "wb") as f:  # gleiche Groesse, andere Bytes, mtime zurueck: gemerkt
    f.write(b"export const VERSION = \"probe-2\";\n")
os.utime(p4, ns=(st4.st_atime_ns, st4.st_mtime_ns))
t4b = antwort(lader4).text
os.utime(p4, ns=(st4.st_atime_ns, st4.st_mtime_ns + 1_000_000_000))
t4c = antwort(lader4).text
with open(p4, "wb") as f:  # andere Groesse
    f.write(b"export const VERSION = \"probe-3, laenger\";\n")
os.utime(p4, ns=(st4.st_atime_ns, st4.st_mtime_ns + 1_000_000_000))
t4d = antwort(lader4).text
v = {t: re.findall(r"\?v=([0-9a-f]+)\"", t) for t in (t4a, t4b, t4c, t4d)}
soll4 = [hashlib.sha256(b).hexdigest()[:12] for b in (b"export const VERSION = \"probe-1\";\n", b"export const VERSION = \"probe-2\";\n",
                                                        b"export const VERSION = \"probe-3, laenger\";\n")]
check("KA04 ein neuer Kartenstand ohne Neustart: andere Bytes, andere Pruefsumme; gemerkt je mtime und Groesse (gleiche mtime und "
      "Groesse rechnen nicht neu)",
      v[t4a] == [soll4[0]] and v[t4b] == [soll4[0]] and v[t4c] == [soll4[1]] and v[t4d] == [soll4[2]], f"{v} {soll4}")

FANG.zeilen.clear()
os.remove(p4)
a5 = antwort(lader4)
check("KA05 ohne Datei: der Lader antwortet trotzdem (200, ohne Cache) mit einer Zeile, die es in der Konsole meldet; das Log warnt",
      a5.status == 200 and a5.headers == {"Cache-Control": "no-cache"} and a5.content_type == "text/javascript"
      and a5.text == 'console.error("FOXhome: die Karte fehlt (FileNotFoundError)");\n'
      and len(warnungen("Datei der Karte fehlt")) == 1, f"{vars(a5)} {FANG.zeilen}")

# ---------------------------------------------------------------------------------------------------------------------
# KA06-KA08: ohne HTTP, ohne Frontend, entfernen
# ---------------------------------------------------------------------------------------------------------------------
h6 = A.Hass(ordner())
h6.http.fehler = AttributeError("'NoneType' object has no attribute 'async_register_static_paths'")
ok6, _e6 = einrichten(h6)
bild6, warn6 = bild(h6), warnungen("nicht ausgeliefert")
h6.http.fehler = None
ok6b, _e6b = einrichten(h6)
check("KA06 ohne HTTP: eine Warnung, kein Lader, kein Zusatzmodul, die Einrichtung gelingt trotzdem; eine spaetere Einrichtung mit HTTP "
      "meldet alles an",
      ok6 is True and bild6 == ([], [], []) and len(warn6) == 1 and ok6b is True and bild(h6) == SOLL,
      f"{ok6} {bild6} {warn6} {ok6b} {bild(h6)}")

h7 = A.Hass(ordner())
h7.ohne_frontend = True
ok7, _e7 = einrichten(h7)
check("KA07 ohne Frontend: Pfad und Lader angemeldet, das Zusatzmodul nicht, eine Warnung; die Einrichtung gelingt",
      ok7 is True and bild(h7) == (SOLL[0], SOLL[1], []) and len(warnungen("nicht als Zusatzmodul angemeldet")) == 1
      and len(warnungen()) == 1, f"{ok7} {bild(h7)} {warnungen()}")

h8 = A.Hass(ordner())
ok8, e8 = einrichten(h8)
try:
    asyncio.run(paket.async_remove_entry(h8, e8))
    weg8 = None
except Exception as err:  # noqa: BLE001
    weg8 = f"{type(err).__name__}: {err}"
bild8 = bild(h8)
ok8b, _e8b = einrichten(h8)
check("KA08 entfernen: das Zusatzmodul ist heraus, Pfad und Lader bleiben (HA kann sie nicht abmelden); eine neue Einrichtung meldet nur "
      "das Zusatzmodul wieder an",
      ok8 is True and weg8 is None and bild8 == (SOLL[0], SOLL[1], []) and ok8b is True and bild(h8) == SOLL,
      f"{ok8} {weg8} {bild8} {bild(h8)}")

# ---------------------------------------------------------------------------------------------------------------------
# KA09-KA10: Dateien und der Uebergang
# ---------------------------------------------------------------------------------------------------------------------
quelle = open(KARTE, encoding="utf-8").read()
karten = re.findall(r'\["(foxhome-[a-z-]+-card)"', quelle)
manifest = json.load(open(os.path.join(CODE, "manifest.json"), encoding="utf-8"))
www = sorted(os.listdir(WWW)) if os.path.isdir(WWW) else None
check("KA09 Dateien: die Karte liegt in frontend/ der Integration (mit ihren Karten, seit Stufe 6d mit der Version aus manifest.json), nicht "
      "mehr unter www/foxhome; dort "
      "bleiben Bilder (seit 5e auch anlage.webp) und die Musik-Bibliothek; die Karte holt sie seit 5e nur ueber logo_basis der Konfiguration "
      "(ohne Vorgabe im Code); manifest.json ordnet FOXhome nach frontend und http",
      ('export const VERSION = "%s";' % manifest["version"]) in quelle and len(karten) >= 5 and '"/local/foxhome/"' not in quelle
      and (www is None if _pfad.OEFFENTLICH else  # www/ (Bilder, Musik) bleibt privat (Stufe 6c)
           www is not None and "foxhome-karten.js" not in www and "sendspin.js" in www and "FOXcar.webp" in www and "anlage.webp" in www)
      and "config.logo_basis" in quelle
      and sorted(manifest.get("after_dependencies") or []) == ["frontend", "http"] and manifest.get("dependencies") == []
      and os.listdir(os.path.join(CODE, "frontend")) == ["foxhome-karten.js"],
      f"{karten} {www} {manifest}")

check("KA10 der Uebergang: die Karte meldet ihre Elemente nur an, wenn es sie noch nicht gibt (Ressource und Lader laden dieselbe Datei)",
      quelle.count("customElements.define(") == 2 and "if (!customElements.get(name)) customElements.define(name, klasse);" in quelle
      and "if (!customElements.get(k.N" in quelle,
      str([z.strip()[:120] for z in quelle.splitlines() if "customElements.define(" in z]))

# ---------------------------------------------------------------------------------------------------------------------
# KA11: das Icon (seit 0.20.1)
# ---------------------------------------------------------------------------------------------------------------------
def png_lesen(pfad: str):
    """IHDR und die Deckkraft je Zeile eines PNG in RGBA mit 8 Bit, ohne Bibliothek (die fuenf Filter von PNG)."""
    with open(pfad, "rb") as f:
        roh = f.read()
    i, kopf, idat = 8, None, b""
    while i + 8 <= len(roh):
        laenge, typ = struct.unpack(">I4s", roh[i:i + 8])
        if typ == b"IHDR":
            kopf = struct.unpack(">IIBBBBB", roh[i + 8:i + 21])
        elif typ == b"IDAT":
            idat += roh[i + 8:i + 8 + laenge]
        i += 12 + laenge
    if not kopf or kopf[2:] != (8, 6, 0, 0, 0):
        return kopf, None
    breite, hoehe = kopf[0], kopf[1]
    daten, n, vorige, deckung = zlib.decompress(idat), breite * 4, bytearray(breite * 4), []
    for y in range(hoehe):
        art, z = daten[y * (n + 1)], bytearray(daten[y * (n + 1) + 1:(y + 1) * (n + 1)])
        if art == 2:
            z = bytearray((u + o) & 255 for u, o in zip(z, vorige))
        elif art in (1, 3, 4):
            for x in range(n):
                a = z[x - 4] if x >= 4 else 0
                if art == 1:
                    z[x] = (z[x] + a) & 255
                elif art == 3:
                    z[x] = (z[x] + (a + vorige[x]) // 2) & 255
                else:
                    b, c = vorige[x], (vorige[x - 4] if x >= 4 else 0)
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    z[x] = (z[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        deckung.append(bytes(z[3::4]))
        vorige = z
    return kopf, deckung


MARKE = os.path.join(CODE, "brand")
inhalt = sorted(os.listdir(MARKE)) if os.path.isdir(MARKE) else None
check("KA11 das Icon: brand/ der Integration enthaelt genau icon.png und icon@2x.png", inhalt == ["icon.png", "icon@2x.png"], str(inhalt))
for name, seite in (("icon.png", 256), ("icon@2x.png", 512)):
    pfad = os.path.join(MARKE, name)
    kopf, deckung = png_lesen(pfad) if os.path.exists(pfad) else (None, None)
    befund = kopf
    ok = kopf is not None and kopf[:2] == (seite, seite) and deckung is not None
    if ok:
        zeilen = [y for y, z in enumerate(deckung) if any(z)]
        spalten = [x for x in range(seite) if any(z[x] for z in deckung)]
        raender = (zeilen[0], seite - 1 - zeilen[-1], spalten[0], seite - 1 - spalten[-1])
        ecken = (deckung[0][0], deckung[0][-1], deckung[-1][0], deckung[-1][-1])
        voll = sum(z.count(255) for z in deckung)
        oben, unten, links, rechts = raender
        ok = (ecken == (0, 0, 0, 0) and voll >= seite * seite // 4
              and ((oben == unten == 0 and abs(links - rechts) <= 1) or (links == rechts == 0 and abs(oben - unten) <= 1)))
        befund = (kopf[:2], ecken, voll, raender)
    check("KA11 das Icon: %s mit %d x %d, RGBA mit 8 Bit ohne Zeilensprung, freigestellt, beschnitten und mittig" % (name, seite, seite),
          ok, str(befund))

for eid in EINTRAEGE:
    TE.zentrale_vergessen(eid)
for o in ORDNER:
    shutil.rmtree(o, ignore_errors=True)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
