"""Pruefungen fuer Stufe 4d der Gliederung, ersten Teil (11.12.2026): die Diagnose (custom_components/foxhome/diagnostics.py).

  D01  der Bestand als Eintrag 1.1 mit dem Zugang der Box in den Optionen: die Diagnose ist JSON; der Zugang steht ganz geschwaerzt,
       keiner seiner Werte steht irgendwo in ihr; keine IDs des Eintrags
  D02  der Bestand samt Geraeten als Eintrag 1.2 mit Untereintraegen: je Teil nur Art und Daten (keine Titel, Kennungen oder IDs);
       jeder Wert der Diagnose ist geschwaerzt, eine geschwaerzte Entitaet mit Domaene, ein festes Wort des Modells, eine Zahl, ein
       Wahrheitswert oder None; kein Text des Haushalts steht in ihr (auch nicht in Maengeln, Fehler und Befund)
  D03  die Form: der Haupteintrag und jeder Teil behalten ihre Schluessel, Zahlen und Domaenen bleiben, die Optionen ebenso
  D04  mit dem Lesesystem (eingerichtet in der Attrappe): was laeuft (FOXcar im Bestand, ohne Teile nicht), Eintrag und Freigaben wie
       am Lesesystem; Fehler und Befund der Zugangsprobe als geschwaerzte Texte
  D05  freie Texte: E-Mail, Adressen mit Schema, IP, Zitate und Woerter mit Punkt ersetzt, Entitaeten mit Domaene, Zahlen wie 1.2 nicht
  D06  ein Zugang, der wie eine Entitaet aussieht, und ein Zugang in den Daten eines Teils stehen ganz geschwaerzt; eine Entitaet mit
       einer Domaene, die es in HA nicht gibt, auch
  D07  Maengel: ein Haushalt mit falschen Werten (Handy, Ladestand des Autos, Dose eines Geraets); die Diagnose nennt die Maengel ohne
       diese Werte

    /opt/homebrew/bin/python3.14 -I -B tests/test_diagnose.py
"""

from __future__ import annotations

import asyncio
import importlib
import json
import os
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402
import _teile_welt  # noqa: E402

E = importlib.import_module("custom_components.foxhome.kern.einrichtung")
bestand = importlib.import_module("custom_components.foxhome.bestand")
C = importlib.import_module("custom_components.foxhome.const")
D = importlib.import_module("custom_components.foxhome.diagnostics")

ZAHL = 0
FEHLER = []
X = D.GESCHWAERZT


def check(name: str, bedingung: bool, detail: str = "") -> None:
    """Wie in den anderen Suiten: still, wenn es stimmt; sonst eine Zeile FEHLER (die zaehlen die Mutationsproben)."""
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:1500])


def texte(x):
    """Alle Texte einer Struktur (Werte und Schluessel)."""
    if isinstance(x, str):
        yield x
    elif hasattr(x, "items"):
        for k, v in x.items():
            yield from texte(k)
            yield from texte(v)
    elif isinstance(x, (list, tuple, set, frozenset)):
        for v in x:
            yield from texte(v)


def blaetter(x):
    """Alle Werte (ohne Schluessel) einer Struktur."""
    if hasattr(x, "items"):
        for v in x.values():
            yield from blaetter(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from blaetter(v)
    else:
        yield x


ZUGANG = {C.ELLI_ADRESSE: "https://box-im-keller.example:8443", C.ELLI_BENUTZER: "kellerbenutzer", C.ELLI_PASSWORT: "geheim.wort"}
GERAETE = E.geraete_aus_liste(_teile_welt.GERAETELISTE_ANLAGE)
H = E.mit_geraeten(bestand.haushalt(), GERAETE)
# die Texte des Haushalts, die in keiner Diagnose stehen duerfen (ausser den festen Woertern): jede Entitaet ohne Domaene, jeder
# andere Text ganz, die Titel und Kennungen der Teile
FESTE = set(D.FESTE_WOERTER)
HAUSHALTSTEXTE = set()
for t in [w for w in texte(E.eintrag_daten(H)) if w not in E.eintrag_daten(H)] + [w for teil in H.teile for w in texte(dict(teil.daten))]:
    HAUSHALTSTEXTE.add(t.split(".", 1)[1] if "." in t and D._ENTITAET.match(t) else t)
for teil in H.teile:
    HAUSHALTSTEXTE |= {teil.titel, teil.kennung}
HAUSHALTSTEXTE -= FESTE | set(E.ARTEN)  # Auto und Wallbox heissen als Kennung wie ihre Art
HAUSHALTSTEXTE -= {k for teil in H.teile for k in teil.daten} | set(E.eintrag_daten(H))  # Rollen sind Schluessel, keine Werte
HAUSHALTSTEXTE = {t for t in HAUSHALTSTEXTE if len(t) >= 3}


def eintrag_1_2(h, optionen=None):
    eintrag = A.Eintrag(options=optionen)
    eintrag.version, eintrag.minor_version = 1, 2
    eintrag.data = E.eintrag_daten(h)
    eintrag.subentries = {u.subentry_id: u for u in (A.Untereintrag(data=dict(t.daten), subentry_type=t.art, title=t.titel,
                                                                    unique_id=t.kennung) for t in E.untereintraege(h))}
    return eintrag


def erlaubt(w) -> bool:
    """Ein Wert, der in der Diagnose stehen darf (D02)."""
    if w is None or isinstance(w, (bool, int, float)):
        return True
    return (w == X or w in FESTE or w in E.ARTEN or w in ("1.1", "1.2")
            or (isinstance(w, str) and w.endswith("." + X) and w[:-len(X) - 1] in D.DOMAENEN))


# ---------------------------------------------------------------------------------------------------------------------
# D01 der Bestand als Eintrag 1.1 mit dem Zugang der Box
# ---------------------------------------------------------------------------------------------------------------------
e11 = A.Eintrag(options={**ZUGANG, C.RUECKFALL_ZIEL: 80})
e11.entry_id = "01KEINEIDINDERDIAGNOSE11"  # riegel: erlaubt (erfundene Kennung)
d11 = D.diagnose(e11)
roh11 = json.dumps(d11, ensure_ascii=False)
check("D01 Eintrag 1.1 mit dem Zugang der Box: JSON, der Zugang ganz geschwaerzt, keiner seiner Werte (auch kein Teil davon) und nicht "
      "die ID des Eintrags in der Diagnose; ohne 1.2 keine Maengel",
      json.loads(roh11) == d11 and all(d11["optionen"][k] == X for k in ZUGANG)
      and not any(teil in roh11 for teil in ("box-im-keller", "8443", "kellerbenutzer", "geheim", e11.entry_id))
      and d11["maengel"] is None and d11["eintrag"]["version"] == "1.1" and d11["eintrag"]["teile"] == [],
      roh11[:600])

# ---------------------------------------------------------------------------------------------------------------------
# D02, D03 der Bestand samt Geraeten als Eintrag 1.2
# ---------------------------------------------------------------------------------------------------------------------
e12 = eintrag_1_2(H, {**ZUGANG, C.RUECKFALL_ZIEL: 75})
e12.entry_id = "01KEINEIDINDERDIAGNOSE12"  # riegel: erlaubt (erfundene Kennung)
d12 = D.diagnose(e12)
roh12 = json.dumps(d12, ensure_ascii=False)
falsch12 = sorted({repr(w) for w in blaetter({k: v for k, v in d12.items() if k != "maengel"}) if not erlaubt(w)})
lecks12 = sorted(t for t in HAUSHALTSTEXTE | set(e12.subentries) | {e12.entry_id} if t in roh12)
check("D02 Eintrag 1.2: je Teil nur Art und Daten; jeder Wert geschwaerzt, eine Entitaet mit Domaene, ein festes Wort, Zahl, "
      "Wahrheitswert oder None; kein Text des Haushalts (Entitaet ohne Domaene, Handy, Name, Pfad, Titel, Kennung) und keine ID in der "
      "Diagnose",
      not falsch12 and not lecks12 and all(set(t) == {"art", "daten"} for t in d12["eintrag"]["teile"])
      and sorted(t["art"] for t in d12["eintrag"]["teile"]) == sorted(t.art for t in E.untereintraege(H)),
      f"{falsch12[:8]} {lecks12[:8]}")

haupt_roh = E.eintrag_daten(H)
auto_roh = dict(E.daten(H, E.AUTO))
auto_d = next(t["daten"] for t in d12["eintrag"]["teile"] if t["art"] == E.AUTO)
box_d = next(t["daten"] for t in d12["eintrag"]["teile"] if t["art"] == E.WALLBOX)
check("D03 die Form: Haupteintrag und Teile behalten ihre Schluessel; eine Entitaet behaelt ihre Domaene, die Art der Box und die Klasse "
      "eines Geraets bleiben, das Rueckfall-Ziel bleibt eine Zahl, der Name des Autos und das Handy sind geschwaerzt",
      set(d12["eintrag"]["haupt"]) == set(haupt_roh) and set(auto_d) == set(auto_roh)
      and auto_d["ladestand"] == "sensor." + X and auto_d[E.AUTO_NAME] == X and box_d[E.BOX_ART] == E.BOX_OCPP
      and d12["eintrag"]["haupt"][E.HANDYS] == [X] * len(haupt_roh[E.HANDYS])
      and sorted(t["daten"].get(E.GERAET_KLASSE) for t in d12["eintrag"]["teile"] if t["art"] == E.GERAET)
      == sorted(t.daten.get(E.GERAET_KLASSE) for t in GERAETE)
      and d12["optionen"][C.RUECKFALL_ZIEL] == 75 and d12["eintrag"]["version"] == "1.2" and isinstance(d12["maengel"], list),
      f"{auto_d} {box_d}")

# ---------------------------------------------------------------------------------------------------------------------
# D04 mit dem Lesesystem
# ---------------------------------------------------------------------------------------------------------------------


def einrichten(eintrag, entry_id):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.SPEICHER, A.AUSSTEHEND):
        liste.clear()
    hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_diagnose_"))
    eintrag.entry_id = entry_id
    ok = asyncio.run(paket.async_setup_entry(hass, eintrag))
    return ok, hass


# ohne Geraete wie tests/test_haushalt.py: deren Abgleich braucht die Geraete-Registry, die die Attrappe nicht hat
e_b = eintrag_1_2(bestand.haushalt(), {C.ELLI_ADRESSE: "https://192.0.2.11"})  # riegel: erlaubt (Adresse aus dem Dokumentationsnetz)
ok_b, hass_b = einrichten(e_b, "diagnose_bestand")
sys_b = e_b.runtime_data
sys_b.fehler = "KeyError: 'sensor.geheimer_zaehler' bei box-im-keller.example (192.0.2.11)"  # riegel: erlaubt (Adresse aus dem Dokumentationsnetz)
sys_b.box_zugang = {"geprueft": "2026-12-11T13:00:00+00:00", "ergebnis": "fehlgeschlagen: Cannot connect to host box.kellernetz:443",
                    "phase": 3}
d_b = asyncio.run(D.async_get_config_entry_diagnostics(hass_b, e_b))
e_0 = eintrag_1_2(E.Haushalt())
ok_0, hass_0 = einrichten(e_0, "diagnose_frisch")
d_0 = asyncio.run(D.async_get_config_entry_diagnostics(hass_0, e_0))
lb = d_b.get("lesesystem") or {}
l0 = d_0.get("lesesystem") or {}
LAUFEN = ("anzeige", "meldungen", "laden", "fahrtenbuch", "box", "zugangsprobe")
check("D04 mit dem Lesesystem: im Bestand laufen Anzeige, Laden, Fahrtenbuch, Box und Zugangsprobe, ohne Teile nichts davon; Eintrag "
      "und Freigaben wie am Lesesystem; Fehler und Befund geschwaerzt (Zahlen und Zeitpunkte bleiben)",
      ok_b is True and ok_0 is True and bool(lb) and bool(l0) and all(lb.get("laeuft", {}).get(k) for k in LAUFEN)
      and not any(l0.get("laeuft", {}).get(k, True) for k in LAUFEN)
      and lb.get("eintrag") == sys_b.eintrag and lb.get("freigaben") == E.zusammenfassung(sys_b.ausfuehrer.freigaben)
      and "geheimer_zaehler" not in json.dumps(lb) and "kellernetz" not in json.dumps(lb) and "192.0.2" not in json.dumps(lb)
      and "box-im-keller" not in json.dumps(lb) and (lb.get("box_zugang") or {}).get("phase") == 3
      and str((lb.get("box_zugang") or {}).get("geprueft")).startswith("2026") and str(lb.get("fehler")).startswith("KeyError: "),
      f"{lb.get('laeuft')} {l0.get('laeuft')} {lb.get('fehler')} {lb.get('box_zugang')}")

# ---------------------------------------------------------------------------------------------------------------------
# D05 freie Texte
# ---------------------------------------------------------------------------------------------------------------------
probe = D.text("Version 1.2: 'Gartenhaus' an sensor.wechselrichter_garten und switch.dose_keller, Fehler bei wr.local "  # riegel: erlaubt (erfundene Rechnernamen)
               "(192.0.2.10:8080, https://wr.local/api?x=1, http://kellerkiste:8080/ocpp), Post an jemand@example.org, z.B. fritz.box")  # riegel: erlaubt (Adresse aus dem Dokumentationsnetz)
check("D05 freie Texte: Zitat, Entitaeten (mit Domaene), Rechnername, IP, Adresse und E-Mail ersetzt; 1.2 bleibt",
      probe is not None and "1.2" in probe and "sensor." + X in probe and "switch." + X in probe
      and not any(w in probe for w in ("Gartenhaus", "wechselrichter", "dose_keller", "wr.local", "192.0.2.10", "jemand", "example",  # riegel: erlaubt (Adresse aus dem Dokumentationsnetz)
                                       "fritz", "8080", "kellerkiste")),
      str(probe))

# ---------------------------------------------------------------------------------------------------------------------
# D06 Zugang in jeder Form
# ---------------------------------------------------------------------------------------------------------------------
w6 = D.werte({C.ELLI_PASSWORT: "sensor.passwort", C.ELLI_BENUTZER: 12345, "teil": {C.ELLI_ADRESSE: "sensor.adresse"},
              "fremd": "unbekannt.domaene_x", "liste": ["person.jemand", "mobile_app_handy"], "switch.dose_im_keller": 1})
check("D06 Zugang, der wie eine Entitaet aussieht oder eine Zahl ist, und Zugang in einem Teil ganz geschwaerzt; eine Entitaet mit "
      "unbekannter Domaene ganz; ein Schluessel, der eine Entitaet ist, wie eine Entitaet",
      w6 == {C.ELLI_PASSWORT: X, C.ELLI_BENUTZER: X, "teil": {C.ELLI_ADRESSE: X}, "fremd": X, "liste": ["person." + X, X],
             "switch." + X: 1}, str(w6))

# ---------------------------------------------------------------------------------------------------------------------
# D07 Maengel ohne ihre Werte
# ---------------------------------------------------------------------------------------------------------------------
auto7 = next(teil for teil in H.teile if teil.art == E.AUTO)
geraet7 = next(teil for teil in H.teile if teil.art == E.GERAET)
h7 = E.Haushalt(haupt={**dict(H.haupt), E.HANDYS: ["kein handy von klaus"]},
                teile=tuple(teil for teil in H.teile if teil not in (auto7, geraet7))
                + (E.Teil(E.AUTO, auto7.kennung, auto7.titel, {**dict(auto7.daten), "ladestand": "Ladestand Gartenauto"}),
                   E.Teil(E.GERAET, geraet7.kennung, geraet7.titel, {**dict(geraet7.daten), E.GERAET_DOSE: "steckdose im schuppen"})))
d7 = D.diagnose(eintrag_1_2(h7))
roh7 = json.dumps(d7["maengel"], ensure_ascii=False)
check("D07 Maengel: die Diagnose nennt sie (Handy, Ladestand, Dose), ohne die falschen Werte und ohne die Kennung des Geraets",
      len(d7["maengel"] or []) >= 3 and not any(w in roh7 for w in ("klaus", "Gartenauto", "schuppen", geraet7.kennung.split(".")[-1]))
      and "Handy" in roh7 and "ladestand" in roh7,
      roh7)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
