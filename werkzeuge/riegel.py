"""Pruefriegel der Ausfuhr, oeffentlicher Teil (Stufe 6 der Gliederung, Plan docs/gliederung_plan_2026-12-08.md, Abschnitt 6).

Sucht in Textdateien nach allgemeinen Mustern, die in einem oeffentlichen Repo nichts verloren haben: Adressen im Netz (IPv4, IPv6,
MAC, Hostnamen im Heimnetz oder bei Fernzugaengen), Koordinaten, Fahrzeug-Identnummern, Seriennummern, Schluessel und Tokens,
E-Mail-Adressen, Telefonnummern, IBANs, Benutzerpfade und Strassen mit Hausnummer. Der private Teil (Woerter und Entitaeten eines Haushalts, nur als
Pruefsummen) steht nicht hier; ihn bringt das Ausfuhrskript mit, wenn es ihn hat.

Eine Zeile mit der Marke "riegel: erlaubt" ist von den oeffentlichen Mustern ausgenommen (etwa eine Pruefsumme von Code); der private
Teil prueft sie trotzdem.

Ein PNG (seit 16.12.2026 das Icon unter custom_components/foxhome/brand/) ist keine Textdatei. Daran prueft der Riegel den Aufbau: nur
Bildbloecke (IHDR, PLTE, tRNS, IDAT, IEND), IHDR zuerst, jede Pruefsumme stimmt, hinter IEND nichts mehr. Text, EXIF, ein ICC-Profil oder
angehaengte Bytes, also die Stellen, an denen in einem Bild Woerter stehen koennen, sind ein Fund. Was das Bild zeigt, sieht er nicht.
Jede andere Datei, die kein Text ist, bleibt ein Fund.

Aufruf:  python3 -I werkzeuge/riegel.py <datei oder ordner> ...     (Exit 1, wenn etwas gefunden wurde)
"""

from __future__ import annotations

import os
import re
import struct
import sys
import zlib
from typing import Callable, Iterable, List, NamedTuple, Optional, Sequence, Tuple

MARKE = "riegel: erlaubt"
AUSZUG = 160


class Fund(NamedTuple):
    datei: str
    zeile: int
    spalte: int
    art: str
    auszug: str


_OKTETT = r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
_HEX4 = r"[0-9A-Fa-f]{1,4}"

# (Art, Muster, Pruefung des Treffers oder None)
MUSTER: List[Tuple[str, "re.Pattern[str]", Optional[Callable[[str], bool]]]] = []


def _muster(art: str, ausdruck: str, pruefung: Optional[Callable[[str], bool]] = None, flags: int = 0) -> None:
    MUSTER.append((art, re.compile(ausdruck, flags), pruefung))


def _ipv4_ok(t: str) -> bool:
    # 0.0.0.0 (alle Schnittstellen), 127.0.0.1 und 255.255.255.255 sagen nichts ueber einen Haushalt
    return t not in ("0.0.0.0", "127.0.0.1", "255.255.255.255")


def _hex_lang_ok(t: str) -> bool:
    # nur Hex mit Ziffern und Buchstaben (eine Folge nur aus Ziffern ist eine Zahl)
    return bool(re.search(r"[0-9]", t)) and bool(re.search(r"[a-fA-F]", t))


def _base64_ok(t: str) -> bool:
    return bool(re.search(r"[a-z]", t)) and bool(re.search(r"[A-Z]", t)) and len(re.findall(r"[0-9]", t)) >= 3


def _email_ok(t: str) -> bool:
    dom = t.rsplit("@", 1)[1].lower()
    if re.fullmatch(r"\d+x\.(?:png|jpe?g|webp|gif|svg)", dom):  # seit 16.12.2026: ein Bild fuer hohe Aufloesung (icon@2x.png)
        return False
    return not (dom in ("example.com", "example.org", "example.net") or dom.endswith(".example") or dom.endswith(".invalid"))


_muster("ipv4", r"(?<![\w.])(?:%s\.){3}%s(?![\w.])" % (_OKTETT, _OKTETT), _ipv4_ok)
_muster("ipv6", r"(?<![\w:])(?:%s:){5,7}%s(?![\w:])" % (_HEX4, _HEX4),
        lambda t: not re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", t))  # sechs Paare sind eine MAC
_muster("ipv6", r"(?i)(?<![\w:])(?:fe80|fd[0-9a-f]{2}|2a0[0-9a-f])(?::[0-9a-f]{0,4}){2,7}(?![\w:])")
_muster("mac", r"(?<![\w:-])[0-9A-Fa-f]{2}([:-])(?:[0-9A-Fa-f]{2}\1){4}[0-9A-Fa-f]{2}(?![\w:-])")
_muster("koordinate", r"(?<![\w.])[-+]?[1-8]?\d\.\d{4,}\s*[,;/ ]\s*[-+]?(?:1[0-7]\d|[1-9]?\d)\.\d{4,}(?![\w.])")
_muster("koordinate", r"(?i)\b(?:lat|latitude|lon|lng|longitude|breite|laenge|länge)\b[\"'\s:=]{1,6}[-+]?\d{1,3}\.\d{3,}")
_muster("fin", r"(?<![A-Za-z0-9])(?=[A-HJ-NPR-Z0-9]{17}(?![A-Za-z0-9]))(?=(?:[A-Z]*[0-9]){3})(?=(?:[0-9]*[A-Z]){3})"
               r"[A-HJ-NPR-Z0-9]{17}")
_muster("seriennummer", r"(?<![A-Za-z0-9])(?=[A-Z0-9]{10,24}(?![A-Za-z0-9]))(?=(?:[A-Z]*[0-9]){3})(?=(?:[0-9]*[A-Z]){2})"
                        r"[A-Z0-9]{10,24}")
_muster("seriennummer", r"(?i)\b(?:serial|serial_?number|seriennummer|serien-?nr)\b[\"'\s:=]{1,6}(?=[A-Za-z-]*\d)[A-Za-z0-9-]{6,}")
_muster("token", r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}")
_muster("token", r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{20,}")
_muster("token", r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|xox[abpr]-[A-Za-z0-9-]{10,})")
_muster("token", r"(?<![0-9A-Za-z])[0-9a-fA-F]{32,}(?![0-9A-Za-z])", _hex_lang_ok)
_muster("token", r"(?<![A-Za-z0-9+/])[A-Za-z0-9+/_-]{40,}={0,2}(?![A-Za-z0-9+/=])", _base64_ok)
_muster("token", r"(?i)\b(?:api[_-]?key|access[_-]?token|token|secret|passwor[dt]|kennwort|passwort)\b\s*[:=]\s*[\"'][^\"'\s]{8,}[\"']")
_muster("email", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}", _email_ok)
_muster("host", r"(?i)\b[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.(?:local|lan|fritz\.box|ui\.nabu\.casa|duckdns\.org|ts\.net|myfritz\.net"
                r"|dyndns\.org|ddns\.net|freeddns\.org)\b(?![.(-])", lambda t: not t.lower().startswith("threading."))
_muster("telefon", r"(?<![\w+])\+\d{2}[\s/-]?\d{2,5}[\s/-]?\d{3,}(?:[\s/-]?\d+)?")
_muster("iban", r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}(?:\s?[A-Z0-9]{1,3})?\b")
_muster("pfad", r"(?:/Users/|/home/|[A-Za-z]:\\\\?Users\\\\?)[A-Za-z0-9._-]+")
_muster("strasse", r"(?i)\b[a-zäöüß-]{3,}(?:straße|strasse|str\.|weg|gasse|allee|platz|ring)\s*\d{1,4}[a-z]?\b")


def maskiert(zeile: str, stellen: Sequence[Tuple[int, int, str]]) -> str:
    """Die Zeile mit jedem Treffer ersetzt durch «art», auf AUSZUG Zeichen gekuerzt."""
    aus, pos = [], 0
    for a, e, art in sorted(stellen):
        if a < pos:
            continue
        aus.append(zeile[pos:a])
        aus.append("«%s»" % art)
        pos = e
    aus.append(zeile[pos:])
    s = "".join(aus).strip()
    return s if len(s) <= AUSZUG else s[:AUSZUG - 1] + "…"


def treffer_oeffentlich(zeile: str) -> List[Tuple[int, int, str]]:
    """Alle Treffer der oeffentlichen Muster in einer Zeile als (anfang, ende, art)."""
    if MARKE in zeile:
        return []
    aus = []
    for art, rx, pruefung in MUSTER:
        for m in rx.finditer(zeile):
            if pruefung is None or pruefung(m.group(0)):
                aus.append((m.start(), m.end(), art))
    return aus


# Ein zweiter Pruefer (der private Teil) bekommt jede Zeile und gibt seine Treffer im selben Format
Zusatz = Callable[[str], List[Tuple[int, int, str]]]


def pruefe_text(datei: str, text: str, zusatz: Optional[Zusatz] = None) -> List[Fund]:
    funde: List[Fund] = []
    for nr, zeile in enumerate(text.split("\n"), 1):
        stellen = treffer_oeffentlich(zeile) + (zusatz(zeile) if zusatz else [])
        if stellen:
            auszug = maskiert(zeile, stellen)
            funde += [Fund(datei, nr, a + 1, art, auszug) for a, e, art in sorted(stellen)]
    return funde


PNG_KOPF = b"\x89PNG\r\n\x1a\n"
PNG_BLOECKE = (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND")


def pruefe_png(name: str, roh: bytes) -> List[Fund]:
    """Ein PNG nach seinem Aufbau (siehe oben); leer, wenn es nur Bilddaten enthaelt."""
    def fund(text: str) -> List[Fund]:
        return [Fund(name, 0, 0, "bild", text)]

    if not roh.startswith(PNG_KOPF):
        return fund("keine PNG-Datei")
    i, erster = len(PNG_KOPF), True
    while True:
        if i + 12 > len(roh):
            return fund("PNG abgeschnitten")
        laenge, typ = struct.unpack(">I4s", roh[i:i + 8])
        ende = i + 12 + laenge
        if ende > len(roh):
            return fund("PNG abgeschnitten")
        art = typ.decode("ascii", "replace")
        if struct.unpack(">I", roh[ende - 4:ende])[0] != zlib.crc32(roh[i + 4:ende - 4]):
            return fund("Pruefsumme des Blocks %s falsch" % art)
        if typ not in PNG_BLOECKE:
            return fund("Block %s: erlaubt sind nur Bilddaten (%s)" % (art, ", ".join(b.decode() for b in PNG_BLOECKE)))
        if (typ == b"IHDR") != erster:
            return fund("IHDR muss der erste Block sein und darf nur einmal stehen")
        erster, i = False, ende
        if typ == b"IEND":
            break
    if i != len(roh):
        return fund("%d Bytes hinter IEND" % (len(roh) - i))
    return []


def pruefe_roh(name: str, roh: bytes, zusatz: Optional[Zusatz] = None) -> List[Fund]:
    """Eine Datei als Bytes: Text nach den Mustern, ein PNG (nach der Endung) nach seinem Aufbau, alles andere ist ein Fund."""
    if name.lower().endswith(".png"):
        return pruefe_png(name, roh)
    try:
        text = roh.decode("utf-8")
    except UnicodeDecodeError:
        return [Fund(name, 0, 0, "binaer", "keine Textdatei (UTF-8)")]
    if "\x00" in text:
        return [Fund(name, 0, 0, "binaer", "Nullbyte in der Datei")]
    return pruefe_text(name, text, zusatz)


def pruefe_datei(pfad: str, name: Optional[str] = None, zusatz: Optional[Zusatz] = None) -> List[Fund]:
    with open(pfad, "rb") as f:
        return pruefe_roh(name or pfad, f.read(), zusatz)


def dateien(wurzeln: Iterable[str]) -> List[str]:
    aus = []
    for w in wurzeln:
        if os.path.isdir(w):
            for d, ordner, namen in os.walk(w):
                ordner[:] = sorted(o for o in ordner if o not in (".git", "__pycache__"))
                aus += [os.path.join(d, n) for n in sorted(namen)]
        else:
            aus.append(w)
    return aus


def bericht(funde: Sequence[Fund]) -> str:
    return "\n".join("%s:%d:%d  %-12s %s" % (f.datei, f.zeile, f.spalte, f.art, f.auszug) for f in funde)


def main(argv: Sequence[str]) -> int:
    if not argv:
        print(__doc__.strip().split("\n\n")[-1])
        return 2
    funde: List[Fund] = []
    for p in dateien(argv):
        funde += pruefe_datei(p)
    if funde:
        print(bericht(funde))
    print("Riegel: %d Funde" % len(funde))
    return 1 if funde else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
