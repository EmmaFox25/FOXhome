"""Pruefungen fuer den oeffentlichen Teil des Pruefriegels (Stufe 6 der Gliederung, Plan docs/gliederung_plan_2026-12-08.md,
Abschnitt 6): werkzeuge/ausfuhr/riegel.py, im oeffentlichen Repo werkzeuge/riegel.py. Die Beispiele sind erfunden und werden erst zur
Laufzeit zusammengesetzt, damit diese Datei selbst keinen Fund enthaelt (RG05).

  RG01  jede Art wird gefunden: IPv4, IPv6, MAC, Koordinaten (Paar und Schluessel), FIN, Seriennummer (Form und Schluessel), Tokens
        (JWT, Bearer, Plattform-Schluessel, lange Hex- und Base64-Folgen, Zuweisung), E-Mail, Hostname im Heimnetz, Telefon, IBAN,
        Benutzerpfad, Strasse mit Hausnummer
  RG02  Harmloses bleibt still: Versionen, Uhrzeiten, Kommazahlen, 0.0.0.0 und 127.0.0.1, kurze Pruefsummen, Kennungen von FOXhome,
        threading.local(), Woerter auf -strasse ohne Hausnummer, Adressen unter example.com, Konstanten in Grossbuchstaben; seit
        16.12.2026 Bildnamen fuer hohe Aufloesung (wie das Icon), eine Adresse unter einer Domain wie 2x.de bleibt ein Fund
  RG03  die Marke "riegel: erlaubt" nimmt eine Zeile von den oeffentlichen Mustern aus; der Zusatz (privater Teil) prueft sie
        trotzdem; der Auszug ersetzt den Treffer
  RG04  keine Textdatei (kein UTF-8, Nullbyte) ist ein Fund
  RG05  der Riegel selbst und diese Datei sind ohne Fund
  RG06  ein PNG (seit 16.12.2026, das Icon) zaehlt nach seinem Aufbau: nur Bilddaten ist ohne Fund; ein Text-, EXIF- oder ICC-Block,
        Bytes hinter IEND, eine falsche Pruefsumme, ein abgeschnittenes Bild, IHDR nicht zuerst oder doppelt und ".png" ohne PNG sind
        Funde; unter anderem Namen bleibt ein PNG "binaer"; die Bilder unter custom_components/foxhome/brand/ sind ohne Fund

Aufruf (vom Repo aus):
    /opt/homebrew/bin/python3.14 -I -B tests/test_riegel.py
"""

from __future__ import annotations

import os
import struct
import sys
import tempfile
import zlib

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
for kandidat in (os.path.join(WURZEL, "werkzeuge", "ausfuhr"), os.path.join(WURZEL, "werkzeuge")):
    if os.path.exists(os.path.join(kandidat, "riegel.py")):
        sys.path.insert(0, kandidat)
        RIEGEL_DATEI = os.path.join(kandidat, "riegel.py")
        break
import riegel  # noqa: E402

ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    """Wie in den anderen Suiten: still, wenn es stimmt; sonst eine Zeile FEHLER."""
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:1500])


def arten(zeile: str) -> set:
    return {f.art for f in riegel.pruefe_text("x", zeile)}


P = "."  # Trenner, damit keine Adresse woertlich in dieser Datei steht
D = ":"
AT = "@"
beispiele = {
    "ipv4": "verbinde " + P.join(["10", "17", "4", "23"]) + ":8123",
    "ipv4 privat": "host = '" + P.join(["192", "168", "20", "7"]) + "'",
    "ipv6": "addr " + D.join(["2001", "db8", "85a3", "0", "0", "8a2e", "370", "7334"]),
    "ipv6 lokal": "via fe80" + D + D + "1c2a" + D + "3b4c" + D + "5d6e",
    "mac": "geraet " + D.join(["a4", "c1", "38", "0f", "9e", "21"]),
    "mac strich": "mac=" + "-".join(["A4", "C1", "38", "0F", "9E", "21"]),
    "koordinate": "home = (" + "52" + P + "51234" + ", " + "13" + P + "40567)",
    "koordinate schluessel": "latitude: " + "48" + P + "1373",
    "fin": "fin = '" + "WVW" + "ZZZ1KZ" + "4M" + "012345" + "'",
    "seriennummer": "seriell " + "HOA" + "29384" + "XK" + "7731",
    "seriennummer schluessel": "serial_number: " + "x7" + "f3-9" + "a2b",
    "token jwt": "auth " + "ey" + "JhbGciOiJIUzI1NiJ9" + P + "eyJzdWIiOiIxMjMifQ" + P + "abcd1234",
    "token bearer": "Authorization: " + "Bea" + "rer " + "abc" + "DEF123ghi456JKL789mno0",
    "token plattform": "key " + "gh" + "p_" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8",
    "token hex": "digest " + "9f86d081884c7d65" + "9a2feaa0c55ad015" + "a3bf4f1b2b0b822c",
    "token base64": "blob " + "QWxhZGRpbjpvcGVu" + "IHNlc2FtZQ9ZaXk3" + "Mjg0NTY3ODkwYWJj",
    "token zuweisung": "api" + "_key = '" + "s3cr3t" + "Wert" + "99'",
    "email": "kontakt " + "max.muster" + AT + "mailbox" + P + "de",
    "host": "url http://" + "tower" + P + "local" + ":5000",
    "host fern": "https://" + "abcdef123" + P + "ui" + P + "nabu" + P + "casa",
    "telefon": "tel " + "+" + "49 " + "6106 " + "123456",
    "iban": "konto " + "DE" + "89 " + "3704 0044 " + "0532 0130 00",
    "pfad": "datei " + "/Us" + "ers/" + "maxmuster" + "/Documents",
    "strasse": "wohnt " + "Haupt" + "strasse 12",
}
erwartet = {k: k.split(" ")[0] for k in beispiele}
for name, zeile in beispiele.items():
    check("RG01 gefunden: %s" % name, erwartet[name] in arten(zeile), sorted(arten(zeile)))

harmlos = [
    "version = '2026.12.2'", "um 12:30:45 Uhr", "pi = 3.14159", "bind " + P.join(["0"] * 4), "lokal " + P.join(["127", "0", "0", "1"]),
    "pruefsumme c22d6f38989c", "sensor.foxhome_lesesystem und switch.foxcar_laden", "_FADEN = threading" + P + "local()",
    "eine Einbahnstrasse ohne Nummer", "post " + "info" + AT + "example" + P + "com", "SERVICE_SET_FOXPLUGS_PROGRAM = 'x'",
    "MIN_CREDITED_CYCLE_MINUTES = 10.0", "Verlauf 1.2.3 und 4.5", "datum 2026-12-12T19:31:17+01:00",
    "fenster 4,5 h, 22-7 Uhr", "x = a +10 * 2000",
]
for zeile in harmlos:
    check("RG02 still: %s" % zeile[:40], not arten(zeile), sorted(arten(zeile)))
bildnamen, adresse = "icon" + AT + "2x" + P + "png, logo" + AT + "3x" + P + "webp", "max" + AT + "2x" + P + "de"
check("RG02 Bildnamen fuer hohe Aufloesung sind keine Adresse, eine Domain wie 2x.de bleibt ein Fund",
      not arten(bildnamen) and "email" in arten(adresse), "%s %s" % (sorted(arten(bildnamen)), sorted(arten(adresse))))

# RG03
z = beispiele["ipv4"] + "  # " + riegel.MARKE
check("RG03 die Marke nimmt die Zeile von den oeffentlichen Mustern aus", not arten(z), sorted(arten(z)))
funde = riegel.pruefe_text("x", z, lambda zeile: [(0, 8, "privat:wort")])
check("RG03 der Zusatz prueft die markierte Zeile trotzdem", [f.art for f in funde] == ["privat:wort"], funde)
f1 = riegel.pruefe_text("x", beispiele["mac"])
check("RG03 der Auszug ersetzt den Treffer", len(f1) == 1 and "«mac»" in f1[0].auszug and D.join(["a4", "c1"]) not in f1[0].auszug, f1)
check("RG03 Datei, Zeile und Spalte stimmen", riegel.pruefe_text("d.py", "x\n" + beispiele["mac"])[0][:3] == ("d.py", 2, 8))

# RG04
with tempfile.TemporaryDirectory() as tmp:
    p1, p2 = os.path.join(tmp, "a.bin"), os.path.join(tmp, "b.txt")
    with open(p1, "wb") as f:
        f.write(b"\xff\xfe\x00\x01")
    with open(p2, "wb") as f:
        f.write(b"text\x00mehr")
    check("RG04 kein UTF-8 ist ein Fund", [f.art for f in riegel.pruefe_datei(p1)] == ["binaer"])
    check("RG04 ein Nullbyte ist ein Fund", [f.art for f in riegel.pruefe_datei(p2)] == ["binaer"])

# RG05
for p in (RIEGEL_DATEI, os.path.abspath(__file__)):
    funde = riegel.pruefe_datei(p)
    check("RG05 ohne Fund: %s" % os.path.basename(p), not funde, riegel.bericht(funde))

# RG06 (seit 16.12.2026): ein PNG nach seinem Aufbau
def png(*bloecke: tuple, hinten: bytes = b"") -> bytes:
    roh = riegel.PNG_KOPF
    for typ, daten in bloecke:
        roh += struct.pack(">I", len(daten)) + typ + daten + struct.pack(">I", zlib.crc32(typ + daten))
    return roh + hinten


def arten_roh(name: str, roh: bytes) -> list:
    return [f.art for f in riegel.pruefe_roh(name, roh)]


KOPF = (b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
DATEN = (b"IDAT", zlib.compress(b"\x00" * 5))
ENDE = (b"IEND", b"")
gut = png(KOPF, DATEN, ENDE)
check("RG06 ein PNG nur mit Bilddaten ist ohne Fund", riegel.pruefe_roh("a.png", gut) == [], riegel.bericht(riegel.pruefe_roh("a.png", gut)))
for typ in (b"tEXt", b"zTXt", b"iTXt", b"eXIf", b"iCCP"):
    check("RG06 ein Block %s ist ein Fund" % typ.decode(), arten_roh("a.png", png(KOPF, (typ, b"Kommentar\x00etwas"), DATEN, ENDE)) == ["bild"])
check("RG06 Bytes hinter IEND sind ein Fund", arten_roh("a.png", png(KOPF, DATEN, ENDE, hinten=b"etwas")) == ["bild"])
kaputt = bytearray(gut)
kaputt[gut.index(b"IDAT") + 4] ^= 1  # das erste Byte der Bilddaten
check("RG06 eine falsche Pruefsumme ist ein Fund", arten_roh("a.png", bytes(kaputt)) == ["bild"])
check("RG06 ein abgeschnittenes PNG ist ein Fund", arten_roh("a.png", gut[:-6]) == ["bild"])
check("RG06 IHDR nicht zuerst ist ein Fund", arten_roh("a.png", png(DATEN, KOPF, ENDE)) == ["bild"])
check("RG06 IHDR doppelt ist ein Fund", arten_roh("a.png", png(KOPF, KOPF, DATEN, ENDE)) == ["bild"])
check("RG06 .png ohne PNG ist ein Fund", arten_roh("a.png", b"nur Text") == ["bild"])
check("RG06 ein PNG unter anderem Namen bleibt ein Fund 'binaer'", arten_roh("a.bin", gut) == ["binaer"])
with tempfile.TemporaryDirectory() as tmp:
    p = os.path.join(tmp, "b.png")
    with open(p, "wb") as f:
        f.write(gut)
    check("RG06 pruefe_datei nimmt denselben Weg", riegel.pruefe_datei(p) == [])
MARKE = os.path.join(WURZEL, "custom_components", "foxhome", "brand")
bilder = sorted(os.path.join(MARKE, n) for n in os.listdir(MARKE) if n.endswith(".png")) if os.path.isdir(MARKE) else []
funde = [f for b in bilder for f in riegel.pruefe_datei(b)]
check("RG06 die Bilder unter custom_components/foxhome/brand/ sind ohne Fund (mindestens icon.png und icon@2x.png)",
      len(bilder) >= 2 and not funde, riegel.bericht(funde) or str(bilder))

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
