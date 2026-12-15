"""Pruefungen fuer die Quellenweiche (quellenweiche.py, Teil 0 der Uebernahme von FOXcar, 03.12.2026) gegen die Attrappe.

Der Betreiber am 03.12.2026 (Teil 0, "Grundlage"): eine Tafel Rolle -> Entitaet in HA, Erzeuger, Wert in FOXhome; ist der Erzeuger
uebernommen, liest der uebernommene Leser die Rolle im Prozess bei ihm, sonst bei HA. Geprueft wird:
- die Tafel am Code: jede Rolle wie in den QUELLEN ihrer Leser, vollstaendig (kein Leser liest live eine Entitaet eines anderen
  FOXcar-Bausteins ausserhalb der Tafel), jeder Erzeuger erzeugt seine Entitaet, die Spalte Recorder; Teil 0 bindet genau Ladestand,
  Ladeart, Punkte und Versatz von 1 fuer 2, und nur das liefert 1;
- jede Rolle mit Erzeuger an (beim Erzeuger, derselbe Wert wie an den FOXcar-Entitaeten, Text wie HAs Zustand) und ohne Weiche (bei HA,
  der Stand vor Teil 0);
- ein Wechsel nur eines Attributs der FOXcar-Entitaeten (Punkte, Versatz) ist ein Wechsel; Baustein 2 bekommt vom Erzeuger dasselbe
  Ereignis wie heute vom Zustandswechsel der alten Entitaet und rechnet damit;
- Baustein 2 uebernommen rechnet mit FOXhomes Ladestand, auch wenn HAs Vorlagen nicht verfuegbar sind oder fehlen (Lade-Timer,
  Reserve); ohne die Weiche nachweislich nicht;
- Start: Baustein 2 wartet auf Baustein 1 (auch in umgekehrter Reihenfolge), hoechstens WEICHE_WARTEN_S; Abmelden; ein Fehler beim
  Leser stoert den Erzeuger nicht; spaet gebunden.
Seit Teil 2 (4a Fahrtenbuch, 03.12.2026) bindet die Tafel dazu Anker und Anker-Zeit von 1 fuer 4a und die laufende Fahrt von 4a fuer
1; die Pruefungen dazu im Betrieb stehen in tests/test_uebernahme_fahrtenbuch.py, hier die Tafel und die Zahl der Abonnenten.
Seit Teil 3 (3a Laden steuern, 04.12.2026) bindet sie dazu den Merkzettel seit der letzten Ladung von 2 fuer 3a und Ladeziel, Merker und
Fenster der Vorklimatisierung von 3a fuer 1 und 2; die Pruefungen dazu im Betrieb stehen in tests/test_uebernahme_laden.py.
Seit Stufe 2d der Gliederung, Schritt 8 (10.12.2026, FOXcar, Teil 8d-A) sind Baustein 1 und 2 immer uebernommen, und die Einrichtung
baut die Weiche immer. Mit dem Schalter gehen die Pruefungen fuer "ausgeschaltet" (bis dahin Abschnitt 5: keine Weiche, alles bei HA,
der Schatten von 1 liefert nichts, der Schatten von 2 nimmt keine Weiche, Baustein 2 hoert auf alle 17 Quellen); einen nicht
uebernommenen Erzeuger stellt seitdem eine Attrappe. Auf HAs zwei Vorlagen hoert Baustein 2 nicht mehr (der Vergleich ist weg).
Seit Stufe 5c2b (12.12.2026) liest FOXhome keine Helfer des Autos mehr: Die Tafel fuehrt die 19 Rollen der Saat (12 Einstellungen und 7
Helfer der Bausteine) ohne Entitaet in HA, ihre Leser haben dort die Quelle None, und die Welt dieser Pruefungen hat keine Helfer mehr (bis
dahin standen dort HAs Helfer von 1 und 2, die von 1 auf einem alten Stand). Versatz und Punkte je kWh aendert seitdem nur noch der Kern
von 1 (bis dahin auch von Hand am Helfer, dem FOXhome folgte); die Pruefungen "Attribut als Wechsel" stellen dafuer den Stand des Kerns.

Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_quellenweiche.py
"""

from __future__ import annotations

import asyncio
import copy
import importlib
import logging
import math
import os
import sys
import tempfile
import types
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

S = importlib.import_module("custom_components.foxhome.schatten")
SM = importlib.import_module("custom_components.foxhome.schatten_meldungen")
SL = importlib.import_module("custom_components.foxhome.schatten_laden")
SF = importlib.import_module("custom_components.foxhome.schatten_fahrtenbuch")
SB = importlib.import_module("custom_components.foxhome.schatten_box")
PQ = importlib.import_module("custom_components.foxhome.pv_quellen") if _pfad.MIT_PV else None  # privat (Stufe 6c)
QW = importlib.import_module("custom_components.foxhome.quellenweiche")
LE = importlib.import_module("custom_components.foxhome.laden_eigen")
U = importlib.import_module("custom_components.foxhome.uebernahme")
M = importlib.import_module("custom_components.foxhome.kern.meldungen")
ZONE = ZoneInfo("Europe/Berlin")
ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


def Z(state, geaendert, attributes=None, kontext=None, gemeldet=None):
    return A.Zustand(state, attributes, geaendert=geaendert, gemeldet=gemeldet, kontext=kontext)


class KalEintrag:
    def __init__(self, start, ende, beschreibung):
        self.start, self.end, self.description = start, ende, beschreibung


class Kalender:
    def __init__(self, eintraege):
        self.eintraege = eintraege

    async def async_get_events(self, hass, von, bis):
        return [e for e in self.eintraege if e.start < bis and e.end > von]


class Komponente:
    def __init__(self, kalender):
        self.kalender = kalender

    def get_entity(self, entity_id):
        return self.kalender if entity_id == SM.KALENDER else None


jetzt0 = datetime.now(timezone.utc).timestamp()
lang = jetzt0 - 3 * 86400
lokal = datetime.fromtimestamp(jetzt0, ZONE)
FAHRTEN = [KalEintrag(lokal - timedelta(days=d, hours=2), lokal - timedelta(days=d, hours=1, minutes=40),
                      f"Fahrt\nDaten: fmt=1;b=x;e=x;k0=1;k1=2;km=12.0;s0={80 - d};s1={79 - d};kwh=2.5;verbrauch=1;akku=1")
           for d in range(1, 6)]
q = S.QUELLEN  # bis Stufe 5c2b dazu h = S.HELFER und hm = SM.HELFER (die Helfer von 1 und 2 in HA)
qm, vm = SM.QUELLEN, SM.VORLAGEN
ALTE = (qm["soc"], qm["ladeart"])  # HAs Vorlagen von Baustein 1, die Baustein 2 liest (Punkte und Versatz waren bis 5c2b Helfer)
GEBUNDEN = {"soc": ("1", "geschaetzt"), "ladeart": ("1", "ladeart"), "punkte": ("1", "punkte_je_kwh"), "versatz": ("1", "versatz")}
# 04.12.2026, Teil 3 (3a): was Baustein 2 seitdem bei 3a liest (Ladeziel, Merker der Vorklimatisierung)
GEBUNDEN_3A = {"ziel": ("3a", "ladeziel"), "vorklima_merker": ("3a", "vk_merker")}
# seit Stufe 2d, Schritt 8: die Box gibt es mit der Ladestation in HA, gleich, was unter "Box stellen uebernehmen" steht (bis dahin
# schaltete das gespeicherte false vor 2d sie ab); Baustein 2 liest den Status der Box dann bei 3b
GEBUNDEN_3B = {"box": ("3b", "wort")}


def welt(vorlagen="fehlend"):
    """Das Auto laedt daheim seit 10 min (Box, Leistung, Stecker, das Auto meldet frisch). FOXhome haelt Versatz 4,0 und Punkte 1,16 im
    eigenen Speicher (bis Stufe 5c2b standen hier dazu HAs Helfer von 1 und 2, die von 1 auf einem alten Stand: Versatz 3,22, Punkte
    1,152). HAs Vorlagen von 1: fehlend, nicht verfuegbar oder veraltet."""
    w = {
        q["app"]: Z("unavailable", jetzt0 - 7200), q["tibber"]: Z("75", jetzt0 - 3600), q["ziel"]: Z("80", lang),
        q["auto_laedt"]: Z("on", jetzt0 - 540, gemeldet=jetzt0 - 30), q["bewegung"]: Z("off", jetzt0 - 7200),
        q["zuendung"]: Z("off", jetzt0 - 7200), q["tempo"]: Z("0.0", jetzt0 - 7200), q["zaehler"]: Z("400.000", jetzt0 - 60),
        q["leistung"]: Z("11.0", jetzt0 - 600), q["stecker"]: Z("Charging", jetzt0 - 600), q["box"]: Z("Laedt", jetzt0 - 600),
        q["freigabe"]: Z("on", jetzt0 - 600), q["vorklima_fenster"]: Z("off", lang),
        # seit Stufe 5c2b ohne die laufende Fahrt und den Merker der Vorklimatisierung (Helfer; 1 liest sie nur noch bei 4a und 3a) und
        # ohne HAs Helfer von 1 (Anker, Versatz, Punkte je kWh, Toepfe ...)
        qm["ziel"]: Z("80", lang),
        # seit Stufe 5c2b ohne Akku netto, Reserve und Waechter (Helfer; 2 liest sie nur bei 5c, Vorgaben 77,0, 20,0 und aus) und ohne
        # HAs Helfer von 2 (Merker, seit der Ladung, Merker des Waechters, reicht noch, je Tag)
        qm["bordspannung"]: Z("12.71", jetzt0 - 600), qm["ort"]: Z("home", jetzt0 - 7200), qm["km_stand"]: Z("12345.6", jetzt0 - 7200),
        vm["restladezeit"]: Z("unknown", jetzt0 - 3600), vm["erreicht_um"]: Z("unknown", jetzt0 - 3600),
    }
    if vorlagen == "unavailable":
        w.update({e: Z("unavailable", jetzt0 - 3600) for e in ALTE})
    elif vorlagen == "veraltet":
        w.update({qm["soc"]: Z("61.0", jetzt0 - 86400), qm["ladeart"]: Z("aus", jetzt0 - 86400)})
    elif vorlagen != "fehlend":
        raise ValueError(vorlagen)
    return w


FELDER_1 = {"anker": 75.5, "zaehler_anker": 400.0, "topf_anker": 90.0, "anker_zeit": jetzt0 - 7200, "quelle": "tibber", "versatz": 4.0,
            "versatz_zeit": jetzt0 - 9000, "punkte_je_kwh": 1.16, "laden": 90.0, "heizen": 10.0, "neben": 0.3, "offen": 0.0,
            "fenster": 0.0, "zaehlerstand": 400.0, "klasse": "laedt", "fenster_start": ""}
FELDER_2 = {"merker": "", "seit_ladung": '{"ab":"","s":-1.0,"km":0,"kwh":0.0,"n":0}', "waechter_merker": "", "reicht_tage": 4.0,
            "pro_tag": 10.0, "restladezeit": "unknown", "erreicht_um": "unknown"}
SPEICHER = {"foxhome.ladestand": {"felder": FELDER_1, "uebernommen": True, "gespeichert": "2026-12-03T06:00:00+00:00"},
            "foxhome.meldungen": {"felder": FELDER_2, "uebernommen": True, "gespeichert": "2026-12-03T06:00:00+00:00"}}


def leeren():
    for liste in (A.ZUSTANDSHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.TAKTE, A.SPAETER):
        liste.clear()
    A.SPEICHER.clear()
    A.AUSSTEHEND.clear()
    A.SPEICHER.update(copy.deepcopy(SPEICHER))


def neue_hass(vorlagen="fehlend"):
    hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_weiche_"))
    hass.states.werte.update(welt(vorlagen))
    hass.data["calendar"] = Komponente(Kalender(FAHRTEN))
    return hass


def aufbauen(optionen=None, vorlagen="fehlend"):
    """Die ganze Integration (Einrichtung wie auf der Anlage) mit den FOXcar-Entitaeten."""
    leeren()
    hass = neue_hass(vorlagen)
    eintrag = A.Eintrag(options={**A.ALTE_SCHALTER, **(optionen or {})})  # ohne Angabe die vier alten Schalter aus (A.ALTE_SCHALTER)
    asyncio.run(paket.async_setup_entry(hass, eintrag))
    for e in hass.entitaeten:
        asyncio.run(e.async_added_to_hass())
    return hass, eintrag, eintrag.runtime_data


def von_hand(vorlagen="fehlend", weiche=True):
    """Nur Baustein 1 und 2 uebernommen, von Hand gebaut wie in __init__.py; weiche=False ist der Stand vor Teil 0 (Befund A)."""
    leeren()
    hass = neue_hass(vorlagen)
    aus = U.Ausfuehrer(hass)
    s1 = S.Schatten(hass, ausfuehrer=aus)
    s1.anmelden()
    w = QW.Quellenweiche({"1": lambda: s1}) if weiche else None
    ms = SM.MeldungenSchatten(hass, ausfuehrer=aus, weiche=w)
    ab = ms.anmelden()
    return hass, s1, ms, ab


def starten(hass, umgekehrt=False):
    for f in (list(reversed(A.STARTS)) if umgekehrt else list(A.STARTS)):
        f(hass)


def dienste(hass):
    return [(a[0][0], a[0][1], a[0][2]) for a in hass.services.aufrufe]


def karten(hass):
    """Was ans Handy ging: (Titel, Text, oben rechts), ohne die Kennung der Karte (sie enthaelt die Startzeit)."""
    return [(d[2].get("title"), d[2].get("message"), (d[2].get("data") or {}).get("critical_text")) for d in dienste(hass)
            if d[0] == "notify"]


def wecken_bis(ts):
    while True:
        offen = sorted((w for w in A.WECKER if w[2]), key=lambda w: w[0])
        if not offen or offen[0][0].timestamp() > ts:
            return
        w = offen[0]
        w[2] = False
        w[1](w[0])


# Der gemeinsame Ablauf (Abschnitte 2 bis 4) zu festen Zeiten, damit die Laeufe vergleichbar sind (Ladeziel erreicht, "fertig um"):
T_ZAEHLER = jetzt0 + 240.0  # 1 kWh mehr an der Box; jeder Lauf muss bis dahin gestartet sein und den Lade-Timer (2 min) hinter sich haben
MINUTE_FEST = math.ceil((jetzt0 + 250) / 60) * 60  # die volle Minute danach
if datetime.fromtimestamp(MINUTE_FEST, ZONE).minute % 10 == 0:
    # nie auf einem Zehnminutentakt: dort rechnet Baustein 2 die Reserve neu (time_pattern /10, wie HA), und die Pruefungen der Reserve
    # beim Start (Abschnitte 3 und 6) gelten dann nicht (03.12.2026: in jeder zehnten Minute 35 von 37, gefunden beim Bau von Teil 1)
    MINUTE_FEST += 60


def minute(ts):
    """Termine bis ts, dann die volle Minute wie in HA (Baustein 1 vor 2, wie angemeldet)."""
    wecken_bis(ts)
    for aktion, _sekunde in list(A.MINUTEN):
        aktion(datetime.fromtimestamp(ts, timezone.utc))


def ablauf(hass, m):
    """Start, Lade-Timer nach 2 min, das Auto meldet sich wieder (frisch), 1 kWh mehr an der Box (der Kern von 1 bucht 1 s spaeter),
    die volle Minute. Gibt zurueck, ob der Lauf rechtzeitig war und was nach dem Lade-Timer ans Handy ging."""
    starten(hass)
    rechtzeitig = m.gestartet_ts + 121 < T_ZAEHLER - 10
    wecken_bis(m.gestartet_ts + 121)
    nach_start = karten(hass)
    hass.states.werte[q["auto_laedt"]] = Z("on", jetzt0 - 540, gemeldet=T_ZAEHLER - 5)  # gleicher Zustand: in HA kein Wechsel
    A.wechsel(hass, q["zaehler"], Z("401.000", T_ZAEHLER), T_ZAEHLER)
    minute(MINUTE_FEST)
    return rechtzeitig, nach_start


def ergebnis(m):
    """Was Baustein 2 gerechnet hat: die Karten ans Handy, Reserve (Tage, Verbrauch je Tag), Restladezeit, Ladeziel erreicht."""
    return (karten(m.hass), m.z.reicht_tage, m.z.pro_tag, m.z.restladezeit, m.z.erreicht_um)


def hoert(objekt):
    ids = set()
    for eids, aktion in A.ZUSTANDSHOERER:
        if getattr(aktion, "__self__", None) is objekt:
            ids |= set(eids)
    return ids


def wert_tupel(w):
    return None if w is None else (w.zustand, w.geaendert, w.gemeldet)


def zt(w):
    """Der Text eines Werts, None ohne Wert (eine Pruefung faellt dann sauber statt abzubrechen)."""
    return None if w is None else w.zustand


def zahl_von(w):
    try:
        return float(w.zustand)
    except (AttributeError, TypeError, ValueError):
        return float("nan")


def mitschreiben(ms):
    """Jedes Ereignis, das Baustein 2 bekommt, mit seiner Zeit."""
    liste = []
    echt = ms._ereignis

    def spion(ereignis, jetzt):
        liste.append((ereignis, jetzt))
        echt(ereignis, jetzt)

    ms._ereignis = spion
    return liste


LOG = []


class Mitschrift(logging.Handler):
    def emit(self, record):
        LOG.append((record.name, record.getMessage()))


for _modul in (S, SM, QW, U):
    logging.getLogger(_modul.__name__).addHandler(Mitschrift(logging.WARNING))


# --------------------------------------------------------------------------------------------------------------
# 1. Die Tafel am Code
# --------------------------------------------------------------------------------------------------------------
T = QW.TAFEL
QUELLEN_JE = {"1": S.QUELLEN, "2": SM.QUELLEN, "3a": SL.QUELLEN, "3b": SB.QUELLEN, "4a": SF.QUELLEN}
# Was die FOXcar-Bausteine heute in HA erzeugen: Helfer ihrer Automationen und ihre Vorlagen (die Ladeart ist eine Vorlage von 1,
# Nachfolger sensor.foxcar_ladeart), bei 3b die Entitaeten der FOXwallbox, bei 4a die Merker des Fahrtenbuchs. Die Namen der FOXwallbox
# standen bis Stufe 2d, Schritt 8 im Box-Schatten (schatten_box.py); seitdem hier.
FOXWALLBOX = {"sensor.foxwallbox_status", "switch.foxwallbox_laden", "number.foxwallbox_ladeleistung",
              "switch.foxwallbox_not_aus_stoppen_und_sperren", "select.foxwallbox_phasenwahl", "button.foxwallbox_ladung_beenden",
              "switch.foxwallbox_stellt_nicht"}
# Seit Stufe 5c1 (12.12.2026) erzeugt die Einstellungen des Autos FOXhome selbst (Erzeuger 5c, foxcar_einstellungen.py); ihre Entitaet in
# der Tafel war bis 5c2b der Helfer aus dem Untereintrag. 2 und 3a lasen einige davon als eigene Helfer (HELFER, sie schrieben sie auch:
# Lademodus, Abfahrten, Waechter); seitdem erzeugt sie 5c, nicht mehr 2 oder 3a.
# Seit Stufe 5c2b (12.12.2026) liest FOXhome keine Helfer mehr: Die 19 Rollen der Saat (die 12 Einstellungen und 7 Helfer der Bausteine:
# Punkte, Versatz, Anker und Anker-Zeit von 1, seit der Ladung von 2, Merker der Vorklimatisierung von 3a, die laufende Fahrt von 4a)
# stehen in der Tafel ohne Entitaet, ihre Leser haben die Quelle None und lesen sie nur im Prozess. Was die Bausteine heute in HA erzeugen,
# sind nur noch Vorlagen (1, 2, 3a), die FOXwallbox (3b) und die alte Vorlage des km-Stands (4a); bis dahin dazu die Helfer (HELFER von 1,
# 2 und 3a, MERK von 4a, die Einstellungen fuer 5c).
FE = importlib.import_module("custom_components.foxhome.foxcar_einstellungen")
BESTAND = importlib.import_module("custom_components.foxhome.bestand")
MIG = importlib.import_module("custom_components.foxhome.migration")
ERZEUGT = {"1": {S.HA_SCHAETZUNG, "sensor.muster20_ladeart"},
           "2": set(SM.VORLAGEN.values()),
           "3a": set(SL.VORLAGEN.values()),
           "3b": FOXWALLBOX,
           # seit Stufe 5c2a (12.12.2026) der km-Stand: die alte Vorlage rechnet mit dem Versatz, den 4a seit 11.12. am EU-Wert
           # nachstellt; seit 5c2a haelt FOXhome den Versatz selbst und liefert den km-Stand an Leser 2
           "4a": {BESTAND.AUTO["km_stand"]},
           "5c": set()}
OHNE_ENTITAET = {n for n, r in T.items() if r.entitaet is None}
# 4a haelt seinen Versatz selbst (seit 5c2a; kein Erzeuger in der Tafel): die einzige Quelle None, die kein anderer Baustein liefert
EIGEN_OHNE_ENTITAET = {("4a", "km_versatz")}
# den Lademodus liest 3a seit 5c1 nur ueber die Weiche (laden_eigen.py), er steht nicht in seinen QUELLEN
NUR_WEICHE = {("3a", "lademodus")}
falsch = [(name, b, rolle) for name, r in T.items() for b, rolle in r.leser if QUELLEN_JE.get(b, {}).get(rolle) != r.entitaet]
check("QW Tafel: jede Rolle eines Lesers ist in dessen Kern dieselbe Entitaet (QUELLEN von 1, 2, 3a und 4a; seit 5c2b bei den 19 Rollen "
      "der Saat die Quelle None); die 19 sind genau die Rollen der Saat in der Tafel, und die Schatten fuehren keine Helfer mehr",
      not falsch and {b for r in T.values() for b, _ in r.leser} == {"1", "2", "3a", "4a"}
      and OHNE_ENTITAET == set(T) & set(MIG.SAAT_ROLLEN) and len(OHNE_ENTITAET) == 19
      and not any(hasattr(m, "HELFER") for m in (S, SM, SL)) and not hasattr(SF, "MERK"), str((falsch, sorted(OHNE_ENTITAET))))
quer = {(b, rolle) for b, qq in QUELLEN_JE.items() for rolle, e in qq.items()
        if e is not None and any(e in ERZEUGT[x] for x in ERZEUGT if x != b)}
nur_im_prozess = {(b, rolle) for b, qq in QUELLEN_JE.items() for rolle, e in qq.items() if e is None}
in_tafel = {(b, rolle) for r in T.values() for b, rolle in r.leser}
erklaert = quer | (nur_im_prozess - EIGEN_OHNE_ENTITAET) | NUR_WEICHE
check("QW Tafel vollstaendig: was 1, 2, 3a, 3b und 4a live von einem anderen FOXcar-Baustein lesen, steht in der Tafel, und nur das "
      "(seit 5c1 mit den 14 Lesern der zwoelf Einstellungen, seit 5c2a mit dem km-Stand fuer 2); seit 5c2b steht jede Rolle ohne Quelle "
      "in HA in der Tafel (nur den eigenen Versatz haelt 4a selbst)",
      erklaert == in_tafel and EIGEN_OHNE_ENTITAET <= nur_im_prozess
      and not NUR_WEICHE & {(b, r) for b, qq in QUELLEN_JE.items() for r in qq}
      and len(in_tafel) == 37 and sum(1 for r in T.values() if r.erzeuger == "5c" for _ in r.leser) == 14,
      str(sorted(erklaert ^ in_tafel)))
mit_entitaet = [r for r in T.values() if r.entitaet is not None]
check("QW Tafel: jeder Erzeuger erzeugt seine Entitaet heute in HA (Vorlage, FOXwallbox), jede Entitaet einmal; seit 5c2b haben nur noch "
      "8 der 27 Rollen eine (bis dahin alle, mit den Helfern)",
      all(r.entitaet in ERZEUGT[r.erzeuger] for r in mit_entitaet) and len({r.entitaet for r in mit_entitaet}) == len(mit_entitaet) == 8
      and len(T) == 27,
      str([n for n, r in T.items() if r.entitaet is not None and r.entitaet not in ERZEUGT[r.erzeuger]]))
alle_erzeugt = set().union(*ERZEUGT.values())
check("QW Tafel: die Spalte Recorder - die Spur von 4a (Ladestand, Ladeart, Anker-Zeit) und der Ladestand von 4b, wie ihr Code liest; "
      "die Anker-Zeit seit 5c2b nur an FOXhomes Ladestand (ihr Helfer ist aus der Spur; ohne Uebernahme keine Abschnitte)",
      {r.entitaet for r in T.values() if "4a" in r.recorder and r.entitaet} == {e for e in SF.SPUR_IDS if e in alle_erzeugt}
      and (PQ is None or {r.entitaet for r in T.values() if "4b" in r.recorder} == {PQ.PvLeser.LADESTAND})
      and all(set(r.recorder) <= {"4a", "4b"} for r in T.values())
      and SF.SPUR_STANDZEIT["anker_zeit"] is None and None not in SF.SPUR_IDS
      and QW.recorder_quellen("anker_zeit", "4a", True, T) == [("sensor.foxcar_ladestand", "anker_zeit", QW.FOXCAR_BEGINN, None)]
      and QW.recorder_quellen("anker_zeit", "4a", False, T) == [])
check("QW Welt ohne Quelle None (seit 5c2b haben die 19 Rollen der Saat keine Entitaet in HA; bis dahin standen ihre Helfer hier)",
      None not in welt() and None not in welt("unavailable") and None not in welt("veraltet"))
gebunden_tafel = {n for n, r in T.items() if r.wert is not None}
# Fuer Leser 2 gebunden (Teil 0): die vier Zeilen, die ab Abschnitt 2 an den FOXcar-Entitaeten geprueft werden
gebunden_2 = {n for n in gebunden_tafel if T[n].erzeuger == "1" and any(b == "2" for b, _ in T[n].leser)}
# 03.12.2026, Teil 2 (4a): dazu Anker und Anker-Zeit von 1 (Leser 4a) und die laufende Fahrt von 4a (Leser 1); 1 liefert seitdem 6
# Werte (LIEFERT), 4a einen ("laufend")
# 04.12.2026, Teil 3 (3a): dazu der Merkzettel seit der letzten Ladung von 2 (Leser 3a, ueber die Huelle Erzeuger2) und Ladeziel, Merker und
# Fenster der Vorklimatisierung von 3a (Leser 1 und 2); 3a liefert diese drei (laden_eigen.LIEFERT), die Huelle von 2 einen
gebunden_3 = {"seit_ladung", "ladeziel", "vorklima_merker", "vorklima_fenster"}
# 04.12.2026, Teil 5 (3b): dazu Status, Wunsch und Sollwert der Box von 3b (Leser 1, 2 und 3a), nur mit der Box (bis Stufe 2d, Schritt 8
# mit "Box stellen uebernehmen", seitdem mit der Ladestation in HA; ohne sie gibt es den Erzeuger 3b nicht, die Rollen bleiben bei HA); 3b
# liefert diese drei (box_eigen.Erzeuger3b.LIEFERT)
gebunden_3b = {"box_status", "box_wunsch", "box_sollwert"}
# 12.12.2026, Stufe 5c1: dazu die zwoelf Einstellungen des Autos von 5c (Leser 2, 3a und 4a); 5c liefert jede unter ihrem Schluessel
gebunden_5c = set(FE.FELDER)
# 12.12.2026, Stufe 5c2a: dazu der km-Stand von 4a (Leser 2); 4a liefert seitdem zwei Werte (fahrtenbuch_eigen.LIEFERT)
gebunden_4a = {"km_stand"}
FBE = importlib.import_module("custom_components.foxhome.fahrtenbuch_eigen")
EB = importlib.import_module("custom_components.foxhome.box_eigen")
check("QW Teil 0 bindet genau Ladestand, Ladeart, Punkte je kWh und Versatz von Baustein 1, Teil 2 dazu Anker und Anker-Zeit von 1 und "
      "die laufende Fahrt von 4a, Teil 3 den Merkzettel seit der letzten Ladung von 2 und Ladeziel, Merker und Fenster der "
      "Vorklimatisierung von 3a, Teil 5 Status, Wunsch und Sollwert der Box von 3b; genau das liefern der Schatten von 1 (LIEFERT), "
      "die Huelle von 2, 3a und 3b; seit Stufe 5c1 die zwoelf Einstellungen des Autos von 5c, seit 5c2a der km-Stand von 4a",
      gebunden_2 == {"ladestand", "ladeart", "punkte_je_kwh", "versatz"}
      and gebunden_tafel == gebunden_2 | {"anker", "anker_zeit", "fahrt"} | gebunden_3 | gebunden_3b | gebunden_5c | gebunden_4a
      and all(T[n].erzeuger == "1" for n in gebunden_tafel - {"fahrt"} - gebunden_3 - gebunden_3b - gebunden_5c - gebunden_4a)
      and T["fahrt"].erzeuger == "4a"
      and T["fahrt"].wert == "laufend" and T["fahrt"].leser == (("1", "fahrt"),)
      and (T["km_stand"].erzeuger, T["km_stand"].wert, T["km_stand"].leser) == ("4a", "km_stand", (("2", "km_stand"),))
      and T["km_stand"].foxhome == ("sensor.foxcar_km_stand", None) and FBE.LIEFERT == ("laufend", "km_stand")
      and {T[n].wert for n in gebunden_tafel - {"fahrt"} - gebunden_3 - gebunden_3b - gebunden_5c - gebunden_4a} == set(S.LIEFERT)
      and len(S.LIEFERT) == 6
      and {T[n].erzeuger for n in gebunden_5c} == {"5c"} and all(T[n].wert == n for n in gebunden_5c)
      and set(FE.FoxcarEinstellungen.LIEFERT) == gebunden_5c and len(gebunden_5c) == 12
      and {T[n].erzeuger for n in gebunden_3b} == {"3b"} and {T[n].wert for n in gebunden_3b} == set(EB.Erzeuger3b.LIEFERT)
      and len(EB.Erzeuger3b.LIEFERT) == 3
      and (T["seit_ladung"].erzeuger, T["seit_ladung"].wert) == ("2", "seit_ladung") and QW.Erzeuger2.LIEFERT == ("seit_ladung",)
      and {T[n].erzeuger for n in gebunden_3 - {"seit_ladung"}} == {"3a"}
      and {T[n].wert for n in gebunden_3 - {"seit_ladung"}} == set(LE.LIEFERT) and len(LE.LIEFERT) == 3, str(gebunden_tafel))
von_1_2 = {(b, rolle) for r in T.values() if r.erzeuger in ("1", "2") for b, rolle in r.leser if b in ("1", "2")}
check("QW Baustein 1 und 2 lesen von den Erzeugern 1 und 2 nur diese vier Rollen (alle gebunden; 1 liest nichts von 2, 2 nichts von "
      "sich selbst); was die Tafel sonst nicht bindet, bleibt bei HA (3a, 3b, 4b; 4a seit Teil 2 nur seine Rollen von 1)",
      von_1_2 == {("2", r) for r in GEBUNDEN} and all(T[n].wert is None for n in T if n not in gebunden_tafel), str(von_1_2))
check("QW ha_text schreibt wie HA: None -> unknown, Text bleibt, Kommazahl mit 15 gueltigen Stellen (3,200000000000003 -> 3.2, "
      "80,0 -> 80.0), ganze Zahl ohne Komma",
      QW.ha_text(None) == "unknown" and QW.ha_text("laedt") == "laedt" and QW.ha_text(3.200000000000003) == "3.2"
      and QW.ha_text(80.0) == "80.0" and QW.ha_text(1.153) == "1.153" and QW.ha_text(-0.5) == "-0.5" and QW.ha_text(5) == "5"
      and QW.ha_text(0.1 + 0.2) == "0.3" and QW.ha_text(12345.6789012345) == "12345.6789012345")

# --------------------------------------------------------------------------------------------------------------
# 2. Erzeuger an: uebernommen, HAs Vorlagen fehlen
# --------------------------------------------------------------------------------------------------------------
hass, eintrag, system = aufbauen({"uebernahme_foxcar": True}, "fehlend")
s1, ms = system.schatten, system.meldungen
# 04.12.2026, Teil 3 (3a): dazu Ladeziel und Merker der Vorklimatisierung bei 3a (2 hoert auf 11 statt 13 Quellen bei HA), und beim
# Erzeuger 1 meldet sich auch 3a an (Ladestand, Punkte je kWh): 3 Abonnenten statt 2. Seit Stufe 2d, Schritt 8 mit der Box (die Ladestation
# ist in HA) den Status der Box bei 3b: 10 Quellen bei HA; seit Teil 8d-A (Stufe 2d, Schritt 8) ohne HAs 2 Vorlagen (der Vergleich ist weg)
# Seit Stufe 5c1 (12.12.2026) liest 2 Reserve, Akku netto und den Waechter (drei seiner Quellen) bei den Einstellungen des Autos (5c):
# 7 Quellen und die 5 Helfer bei HA
GEBUNDEN_5C = {"reserve": ("5c", "reserve"), "akku_netto": ("5c", "akku_netto"), "waechter": ("5c", "waechter")}
# Seit Stufe 5c2a (12.12.2026) liest 2 den km-Stand bei 4a (FOXhome haelt den Versatz): 6 Quellen und die 5 Helfer bei HA
GEBUNDEN_4A = {"km_stand": ("4a", "km_stand")}
GEBUNDEN_2_ALLE = {**GEBUNDEN, **GEBUNDEN_3A, **GEBUNDEN_3B, **GEBUNDEN_5C, **GEBUNDEN_4A}
# Seit Stufe 5c2b (12.12.2026) haelt 2 seine 5 Merker (Merker, seit der Ladung, Merker des Waechters, reicht noch, je Tag) nur im eigenen
# Speicher und hoert nicht mehr auf ihre Helfer: nur noch auf die 6 Quellen bei HA; die gebundenen Rollen der Saat haben keine Quelle in HA
check("QW an: Baustein 2 bindet Ladestand, Ladeart, Punkte und Versatz an Baustein 1, seit Teil 3 Ladeziel und Merker der "
      "Vorklimatisierung an 3a, seit Stufe 2d, Schritt 8 mit der Box ihren Status an 3b, seit Stufe 5c1 Reserve, Akku netto und Waechter "
      "an 5c, seit 5c2a den km-Stand an 4a, und hoert dafuer nicht auf HA (6 Quellen; bis Stufe 5c2b dazu 5 Helfer), sondern auf die "
      "Erzeuger",
      ms.gebunden == GEBUNDEN_2_ALLE
      and len([r for r in qm if r not in GEBUNDEN_2_ALLE]) == 6
      and hoert(ms) == {e for r, e in qm.items() if r not in GEBUNDEN_2_ALLE} and None not in hoert(ms)
      and {r for r, e in qm.items() if e is None} == {"punkte", "versatz", "vorklima_merker", *GEBUNDEN_5C}
      and len(s1._abonnenten) == 3,
      str((sorted(set(ms.gebunden) ^ set(GEBUNDEN_2_ALLE)), len([r for r in qm if r not in GEBUNDEN_2_ALLE]), len(hoert(ms)),
           len(s1._abonnenten))))
rechtzeitig, nach_start = ablauf(hass, ms)
t_start = ms.gestartet_ts
# seit Stufe 1 der Gliederung (09.12.2026): die Namen wie in HA, die Ladeart steht an der Box ("FOXcar Box Ladeart")
fx = {A.name_in_ha(e): e for e in hass.entitaeten if (A.name_in_ha(e) or "").startswith("FOXcar")}
ld, la = fx["FOXcar Ladestand"], fx["FOXcar Box Ladeart"]
# 04.12.2026, Teil 3 (3a): seitdem wartet 2 auch auf 3a, das nach ihm startet (Reihenfolge der Einrichtung): der Wecker fuer das Warten
# steht kurz und ist ab, sobald 3a bereit ist; 2 beginnt gleich nach 3a
l3a = system.laden
check("QW an: der Start wartet nicht auf Baustein 1, wenn er schon bereit ist (die Reihenfolge der Einrichtung), seit Teil 3 auf 3a "
      "(startet nach 2; der Wecker fuer das Warten ist danach ab), und beginnt mit deren Werten",
      ms.bereit and s1.bereit and l3a.bereit and ms.gestartet_ts >= s1.gestartet_ts and ms.gestartet_ts >= l3a.gestartet_ts
      and ms.weiche_fehler is None and rechtzeitig and [x[2] for x in A.SPAETER if getattr(x[1], "__self__", None) is ms] == [False]
      and LOG == [], str(LOG))
sofort = []
s1.wenn_bereit(lambda: sofort.append(1))
check("QW Erzeuger: wer nach dem Start auf ihn wartet, wird sofort gerufen und nicht vorgemerkt", sofort == [1] and s1._wenn_bereit == [])
quellen = ms.quellen(MINUTE_FEST)
check("QW an: jede gebundene Rolle liest Baustein 2 beim Erzeuger (derselbe Wert), als Text wie HA ihn zeigt (ha_text des Felds)",
      all(getattr(quellen, r) is s1.geliefert(w) and zt(s1.geliefert(w)) == QW.ha_text(getattr(s1.z, w)) for r, (_, w) in GEBUNDEN.items()),
      str({r: wert_tupel(getattr(quellen, r)) for r in GEBUNDEN}))
check("QW an: der Wert in FOXhome ist der an den FOXcar-Entitaeten (Spalte foxhome: Zustand oder Attribut), FOXhomes eigener Stand "
      "aus dem Speicher (Versatz 4,0, Punkte 1,16; bis Stufe 5c2b standen daneben HAs alte Helfer mit 3,22 und 1,152)",
      zt(quellen.soc) == QW.ha_text(ld.native_value) and zt(quellen.ladeart) == la.native_value == "laedt"
      and zt(quellen.punkte) == QW.ha_text(ld.extra_state_attributes["punkte_je_kwh"]) == "1.16"
      and zt(quellen.versatz) == QW.ha_text(ld.extra_state_attributes["versatz"]) == "4.0"
      and all(T[n].foxhome[0] == (ld if T[n].foxhome[0].endswith("ladestand") else la).entity_id  # seit Stufe 1 fest gesetzt
              for n in gebunden_2), str(wert_tupel(quellen.soc)))
# 04.12.2026, Teil 3 (3a): 11 statt 13 Rollen bei HA, Ladeziel und Merker der Vorklimatisierung bei 3a; seit Stufe 2d, Schritt 8 mit der
# Box 10, ihr Status bei 3b. Seit Stufe 5c2b liest 2 Reserve, Akku netto und Waechter nur bei 5c (bis dahin glich ihr Wert dem Helfer in
# HA, aus dem 5c beim ersten Start nahm; seitdem die Vorgaben 20,0, 77,0 und aus): 6 Rollen bei HA
check("QW an: die anderen 6 Rollen liest Baustein 2 weiter bei HA, Ladeziel und Merker der Vorklimatisierung seit Teil 3 bei 3a, den "
      "Status der Box seit Stufe 2d, Schritt 8 bei 3b (die Box gibt es mit der Ladestation), seit Stufe 5c2a den km-Stand bei 4a, seit "
      "5c2b Reserve, Akku netto und Waechter nur bei 5c (mit den Vorgaben)",
      all(wert_tupel(getattr(quellen, r)) == wert_tupel(S.wert_aus(hass.states.get(e))) for r, e in qm.items()
          if r not in GEBUNDEN_2_ALLE)
      and all(getattr(quellen, r) is l3a.geliefert(w) for r, (_, w) in GEBUNDEN_3A.items())
      and all(wert_tupel(getattr(quellen, r)) == wert_tupel(system.einstellungen.geliefert(w)) for r, (_, w) in GEBUNDEN_5C.items())
      and [zt(getattr(quellen, r)) for r in ("reserve", "akku_netto", "waechter")] == ["20.0", "77.0", "off"]
      and all(wert_tupel(getattr(quellen, r)) == wert_tupel(system.box_eigen.erzeuger.geliefert(w)) for r, (_, w) in GEBUNDEN_3B.items())
      and system.box_eigen is not None)
fb4 = system.fahrtenbuch
# seit Stufe 5c2b nimmt 4a den Versatz beim ersten Start nicht mehr aus dem Helfer (seine Quelle ist None), sondern die Vorgabe 0,0
km_vorlage = FBE.F.vorlage_km_stand(SF.stand_aus(hass.states.get(SF.QUELLEN["tracker"])), SF.stand_aus(Z("0.0", t_start)))
check("QW an, seit Stufe 5c2a: den km-Stand liest Baustein 2 bei 4a (derselbe Wert), wie die alte Vorlage aus dem Zaehler des Trackers und "
      "dem Versatz von 4a (seit 5c2b beim ersten Start die Vorgabe 0,0, bis dahin einmal aus dem Helfer; nicht HAs Vorlage)",
      quellen.km_stand is fb4.geliefert("km_stand") and zt(quellen.km_stand) == fb4.km_stand_text() == km_vorlage
      and fb4.zahlen_von.get("km_versatz") == "vorgabe" and fb4.versatz == "0.0" and SF.QUELLEN["km_versatz"] is None,
      str((zt(quellen.km_stand), km_vorlage, fb4.zahlen_von)))
soc_start = int(math.floor(zahl_von(s1.geliefert("geschaetzt")))) - 1  # vor der kWh an der Box (75,5 -> 76,7)
check("QW an, HAs Vorlagen fehlen: der Lade-Timer nach dem Neustart (2 min) zeigt die Karte mit FOXhomes Ladestand und Ladeart",
      len(nach_start) == 1 and nach_start[0][0] == "Muster20 lädt" and nach_start[0][2] == f"{soc_start} % → 80 %", str(nach_start))
lt = karten(hass)
check("QW an: 1 kWh mehr an der Box hebt FOXhomes Ladestand, und der Lade-Timer frischt die Karte damit auf (Ladestand und 'fertig um' "
      "aus FOXhomes Ladestand und Punkten je kWh)",
      len(lt) == 2 and lt[1][0] == "Muster20 lädt" and lt[1][2] == f"{soc_start + 1} % → 80 %" and lt[1][1].startswith("fertig um "), str(lt))
seit = FELDER_2["seit_ladung"]
# seit Stufe 5c2b haben die Rollen der Saat keine Entitaet in HA mehr: Ziel und Merker der Vorklimatisierung von 3a, Reserve, Akku netto
# und Waechter von 5c (bis dahin bei HA: dieselben Werte)
von_hand_q = M.Quellen(jetzt=t_start, fahrten=ms.fahrten, namen=SM.NAMEN, **{
    r: (S.wert_aus(Z("75.5", t_start)) if r == "soc" else s1.geliefert(GEBUNDEN[r][1]) if r in GEBUNDEN
        else l3a.geliefert(GEBUNDEN_3A[r][1]) if r in GEBUNDEN_3A
        else system.einstellungen.geliefert(GEBUNDEN_5C[r][1]) if r in GEBUNDEN_5C
        else S.wert_aus(hass.states.get(e))) for r, e in qm.items()})
erwartet = M.reicht_noch(von_hand_q, seit)
check("QW an, HAs Vorlagen fehlen: die Reserve beim Start rechnet mit FOXhomes Ladestand und Versatz ('reicht noch' wie von Hand "
      "gerechnet, kein -1)",
      ms.z.reicht_tage == erwartet["reicht"] and ms.z.reicht_tage > 0 and fx["FOXcar reicht noch"].native_value == ms.z.reicht_tage,
      f"{ms.z.reicht_tage} {erwartet}")
q_minute = ms.quellen(MINUTE_FEST)
check("QW an, HAs Vorlagen fehlen: auf den neuen Ladestand rechnet Baustein 2 Restladezeit und Ladeziel erreicht mit FOXhomes Ladestand "
      "und Punkten je kWh (wie von Hand gerechnet; Ladeziel erreicht zur vollen Minute neu, wie HA eine Vorlage mit now())",
      ms.z.restladezeit == str(M.restladezeit(q_minute)) and ms.z.restladezeit not in ("unknown", "None")
      and ms.z.erreicht_um == M.erreicht_um(q_minute) and q_minute.soc is s1.geliefert("geschaetzt")
      and q_minute.punkte is s1.geliefert("punkte_je_kwh"), f"{ms.z.restladezeit} {ms.z.erreicht_um}")
ergebnis_fehlend = ergebnis(ms)

# Attribut als Wechsel: Versatz und Punkte aendert der Kern (81 Versatz, 58 Punkte je kWh), am FOXcar-Ladestand nur Attribute. Bis Stufe
# 5c2b stellte die Pruefung sie von Hand am Helfer (FOXhome folgte); den Weg gibt es seitdem nicht mehr. Sie stellt den Stand des Kerns und
# laesst den Schatten melden und liefern wie am Ende jedes Schritts (_schritt; die Wege im Kern prueft tests/test_ladestand.py)


def kern_stellt(t, **felder):
    s1.z = replace(s1.z, **felder)
    s1._werte_melden()
    s1._liefern(t)


ereignisse = mitschreiben(ms)
vorher_ld, vorher_geschrieben = ld.native_value, getattr(ld, "geschrieben", 0)
alt_v = s1.geliefert("versatz")
t1 = MINUTE_FEST + 20
kern_stellt(t1, versatz=5.0, versatz_zeit=t1)
check("QW Attribut: einen neuen Versatz des Kerns zeigt der FOXcar-Ladestand nur als Attribut, der Erzeuger meldet ihn als Wechsel der "
      "Rolle versatz (alter und neuer Wert, Zeit des Wechsels)",
      ld.native_value == vorher_ld and getattr(ld, "geschrieben", 0) == vorher_geschrieben + 1
      and [(e.art, e.quelle, wert_tupel(e.alt), wert_tupel(e.neu), j) for e, j in ereignisse]
      == [("wechsel", "versatz", wert_tupel(alt_v), ("5.0", t1, t1), t1)], str([(e.quelle, j) for e, j in ereignisse]))
ereignisse.clear()
rest_vorher = ms.z.restladezeit
t2 = MINUTE_FEST + 30
kern_stellt(t2, punkte_je_kwh=1.18)
check("QW Attribut: neue Punkte je kWh des Kerns ebenso (nur ein Attribut am Ladestand), und Baustein 2 rechnet darauf die Vorlagen neu "
      "wie bis Stufe 5c2b auf den Wechsel des alten Helfers (Restladezeit mit 1,18)",
      ld.native_value == vorher_ld and [(e.quelle, e.neu.zustand, j) for e, j in ereignisse] == [("punkte", "1.18", t2)]
      and ms.z.restladezeit != rest_vorher and ms.z.restladezeit == str(M.restladezeit(ms.quellen(t2))),
      f"{rest_vorher} -> {ms.z.restladezeit}; {[(e.quelle, j) for e, j in ereignisse]}")
ereignisse.clear()
alt_soc = s1.geliefert("geschaetzt")
t_z = MINUTE_FEST + 40
A.wechsel(hass, q["zaehler"], Z("402.000", t_z), t_z)
sofort_gemeldet = list(ereignisse)
wecken_bis(t_z + 1)  # der Kern bucht den Zaehlerschritt 1 s spaeter (wie die Automation in HA)
neu_soc = s1.geliefert("geschaetzt")
check("QW Wechsel aus dem Kern: 1 kWh mehr an der Box (Ladeart laedt) hebt FOXhomes Ladestand, sobald der Kern den Schritt bucht; der "
      "Erzeuger meldet genau diesen Wechsel mit der Zeit des Schritts, und Baustein 2 rechnet die Vorlagen damit",
      sofort_gemeldet == [] and [(e.quelle, wert_tupel(e.alt), wert_tupel(e.neu), j) for e, j in ereignisse]
      == [("soc", wert_tupel(alt_soc), (QW.ha_text(s1.z.geschaetzt), t_z + 1, t_z + 1), t_z + 1)]
      and zahl_von(neu_soc) > zahl_von(alt_soc) and zt(neu_soc) == QW.ha_text(ld.native_value)
      and ms.z.restladezeit == str(M.restladezeit(ms.quellen(t_z + 1))), f"{wert_tupel(alt_soc)} -> {wert_tupel(neu_soc)}; {ereignisse}")
ereignisse.clear()
alt_soc = s1.geliefert("geschaetzt")
t3 = MINUTE_FEST + 50
s1.z = replace(s1.z, geschaetzt=round(zahl_von(alt_soc) + 0.8, 1))
s1._liefern(t3)
e_neu = ereignisse[0][0] if ereignisse else None
wie_ha = M.Ereignis("wechsel", "soc", S.wert_aus(Z(zt(alt_soc), alt_soc.geaendert if alt_soc else 0.0)),
                    S.wert_aus(Z(QW.ha_text(s1.z.geschaetzt), t3)))
check("QW Wechsel wie HA: ein neuer Ladestand beim Erzeuger gibt Baustein 2 genau das Ereignis, das heute HAs Zustandswechsel der alten "
      "Entitaet gibt (Rolle soc, alter und neuer Wert, Zeit des Wechsels)",
      len(ereignisse) == 1 and e_neu == wie_ha and ereignisse[0][1] == t3, f"{e_neu} / {wie_ha}")
ereignisse.clear()
s1._liefern(t3 + 1)
check("QW Wechsel: ohne Aenderung meldet der Erzeuger nichts (wie HA: derselbe Zustand ist kein Wechsel)", ereignisse == [])
gemerkt_k = s1.z.punkte_je_kwh
s1.z = replace(s1.z, punkte_je_kwh=None)
s1._liefern(t3 + 1.5)
k_ohne = s1.geliefert("punkte_je_kwh")
s1.z = replace(s1.z, punkte_je_kwh=gemerkt_k)
s1._liefern(t3 + 1.6)
check("QW Erzeuger: ein Wert ohne Zahl heisst wie ein Sensor ohne Wert in HA (unknown, nicht None); Baustein 2 bekommt hin und zurueck "
      "je einen Wechsel", zt(k_ohne) == "unknown" and zt(s1.geliefert("punkte_je_kwh")) == QW.ha_text(gemerkt_k)
      and [(e.quelle, e.neu.zustand) for e, _ in ereignisse] == [("punkte", "unknown"), ("punkte", QW.ha_text(gemerkt_k))],
      str([(e.quelle, e.neu.zustand) for e, _ in ereignisse]))
ereignisse.clear()
schlecht = []


def wirft(*a):
    schlecht.append(a)
    raise RuntimeError("Probe")


ab_schlecht = s1.abonnieren(wirft)
LOG.clear()
s1.z = replace(s1.z, geschaetzt=round(s1.z.geschaetzt + 0.3, 1))
try:
    s1._liefern(t3 + 2)
    geworfen = None
except Exception as fehler:  # noqa: BLE001 - die Pruefung faellt sauber
    geworfen = fehler
ab_schlecht()
check("QW ein Fehler bei einem Leser stoert weder den Erzeuger noch die anderen Leser (Baustein 2 bekommt den Wechsel trotzdem); "
      "der Schatten von 1 warnt einmal",
      geworfen is None and len(schlecht) == 1 and [e.quelle for e, _ in ereignisse] == ["soc"] and len(s1._abonnenten) == 3  # 3a: Teil 3
      and [n for n, m in LOG if "Leser warf RuntimeError" in m] == [S.__name__] and len(LOG) == 1, str(LOG))
LOG.clear()
for f in eintrag.beim_entladen:
    f()
check("QW Abmelden: beim Entladen melden sich Baustein 2 und 4a beim Erzeuger ab", s1._abonnenten == [])

# --------------------------------------------------------------------------------------------------------------
# 3. Nicht verfuegbar oder veraltet: dasselbe wie fehlend
# --------------------------------------------------------------------------------------------------------------
gleich = []
for lage in ("unavailable", "veraltet"):
    hass, eintrag, system = aufbauen({"uebernahme_foxcar": True}, lage)
    rechtzeitig, _ = ablauf(hass, system.meldungen)
    m, qq = system.meldungen, system.meldungen.quellen(MINUTE_FEST)
    gleich.append((lage, rechtzeitig and ergebnis(m) == ergebnis_fehlend,
                   (zt(qq.soc), zt(qq.ladeart)) == (zt(system.schatten.geliefert("geschaetzt")), "laedt"),
                   (hass.states.get(qm["soc"]).state, hass.states.get(qm["ladeart"]).state)))
check("QW an: sind HAs Vorlagen nicht verfuegbar oder veraltet (61 %, aus), rechnet Baustein 2 genau wie bei fehlenden (Karte, "
      "Reserve, Restladezeit, erreicht um) mit FOXhomes Ladestand und Ladeart",
      gleich == [("unavailable", True, True, ("unavailable", "unavailable")), ("veraltet", True, True, ("61.0", "aus"))]
      and LOG == [], str((gleich, LOG)))

# --------------------------------------------------------------------------------------------------------------
# 4. Ohne Weiche (Stand vor Teil 0, Befund A): nachweislich nicht
# --------------------------------------------------------------------------------------------------------------
ohne = []
for lage in ("fehlend", "veraltet"):
    hass, s1x, msx, _ = von_hand(lage, weiche=False)
    rechtzeitig, _ = ablauf(hass, msx)
    ohne.append((lage, ergebnis(msx), msx.quellen(MINUTE_FEST).soc, rechtzeitig))
check("QW ohne Weiche (der Stand vor Teil 0): fehlen HAs Vorlagen, gibt es keine Karte, keine Reserve (-1) und keine Restladezeit; sind "
      "sie veraltet, rechnet Baustein 2 mit 61 % und 'aus' (keine Karte, andere Reserve und Restladezeit) - beides anders als mit der Weiche",
      ohne[0][1][0] == [] and ohne[0][1][1] == -1 and ohne[0][1][3] in ("unknown", "None") and ohne[0][2] is None
      and ohne[1][1][0] == [] and ohne[1][1][1] != ergebnis_fehlend[1] and ohne[1][1][3] != ergebnis_fehlend[3]
      and zt(ohne[1][2]) == "61.0" and ohne[0][3] and ohne[1][3], str(ohne))
hass, s1x, msx, _ = von_hand("fehlend", weiche=True)
rechtzeitig, _ = ablauf(hass, msx)
check("QW von Hand gebaut wie in der Einrichtung, mit Weiche: dasselbe wie die Einrichtung (Gegenprobe zur Probe ohne Weiche)",
      rechtzeitig and ergebnis(msx) == ergebnis_fehlend, str(ergebnis(msx)))

# (bis Stufe 2d, Schritt 8 hier Abschnitt 5: ausgeschaltet alles bei HA wie bisher; mit dem Schalter weg)
# --------------------------------------------------------------------------------------------------------------
# 6. Start: Reihenfolge, Warten, spaet gebunden
# --------------------------------------------------------------------------------------------------------------
hass, s1, ms, ab = von_hand("fehlend")
vor_bereit = []
echt_ereignis = ms._ereignis


def spion_vor_bereit(ereignis, jetzt):
    if not ms.bereit:
        vor_bereit.append(ereignis)
    echt_ereignis(ereignis, jetzt)


ms._ereignis = spion_vor_bereit
starten(hass, umgekehrt=True)  # erst Baustein 2, dann 1 (in HA laufen beide Speicher im Executor, die Reihenfolge ist offen)
check("QW Start umgekehrt: Baustein 2 wartet auf Baustein 1 und beginnt mit dessen Werten (Reserve mit Ladestand), der Wecker fuer das "
      "Warten ist ab; vor 'bereit' bekommt sein Kern keinen Wechsel des Erzeugers",
      ms.bereit and ms.gestartet_ts >= s1.gestartet_ts and ms.z.reicht_tage == ergebnis_fehlend[1]
      and all(not x[2] for x in A.SPAETER if getattr(x[1], "__self__", None) is ms) and ms.weiche_fehler is None and vor_bereit == [],
      f"{ms.z.reicht_tage} {[x[0] for x in A.SPAETER]} {vor_bereit}")
hass, s1, ms, ab = von_hand("fehlend")
for f in list(A.STARTS):
    if getattr(f, "__self__", None) is ms:
        f(hass)
warten = [x for x in A.SPAETER if getattr(x[1], "__self__", None) is ms]
vor_ablauf = ms.bereit
LOG.clear()
if warten:
    warten[0][1](None)
gestartet = ms.gestartet_ts
check("QW Start ohne Baustein 1: Baustein 2 wartet hoechstens WEICHE_WARTEN_S, beginnt dann ohne dessen Werte (Reserve -1) und meldet "
      "es (Warnung, weiche_fehler)", vor_ablauf is False and len(warten) == 1 and warten[0][0] == SM.WEICHE_WARTEN_S == 60.0
      and ms.bereit and ms.z.reicht_tage == -1 and ms.weiche_fehler is not None
      and [n for n, m in LOG if "Quellenweiche" in m] == [SM.__name__] and len(LOG) == 1, str((warten, ms.z.reicht_tage, LOG)))
ereignisse = mitschreiben(ms)
for f in list(A.STARTS):
    if getattr(f, "__self__", None) is s1:
        f(hass)
check("QW Start ohne Baustein 1: kommt er spaeter, beginnt Baustein 2 nicht noch einmal, die Werte kommen als Wechsel",
      ms.gestartet_ts == gestartet and sorted(e.quelle for e, _ in ereignisse) == sorted(GEBUNDEN)
      and all(e.alt is None for e, _ in ereignisse), str([(e.quelle, e.alt) for e, _ in ereignisse]))
hass, s1, ms, ab = von_hand("fehlend")
for f in list(A.STARTS):
    if getattr(f, "__self__", None) is ms:
        f(hass)
warten = [x for x in A.SPAETER if getattr(x[1], "__self__", None) is ms]
for f in ab:
    f()
for f in list(A.STARTS):
    if getattr(f, "__self__", None) is s1:
        f(hass)
check("QW Entladen waehrend des Wartens: der Wecker fuer das Warten ist ab, beim Erzeuger abgemeldet, und kommt Baustein 1 danach, "
      "beginnt Baustein 2 nicht mehr", len(warten) == 1 and warten[0][2] is False and s1._abonnenten == [] and not ms.bereit and s1.bereit,
      str((warten, ms.bereit)))
halter = [None]
w = QW.Quellenweiche({"1": lambda: halter[0]})
leer = (w.gebunden("2"), w.wert("1", "geschaetzt"), w.bereit("2"))
halter[0] = s1
an = (w.gebunden("2"), w.wert("1", "geschaetzt") is s1.geliefert("geschaetzt"), w.gebunden("3a"), w.gebunden("4a"), w.gebunden("1"))
# 03.12.2026, Teil 2 (4a): seit Anker und Anker-Zeit einen Wert haben, hat jede Rolle von 1 und 4a einen; "ohne Wert in FOXhome nicht
# gebunden" prueft deshalb eine Probe-Rolle von 1, die nur hier in der Tafel steht (danach wieder weg)
QW.TAFEL["probe_ohne_wert"] = QW.Rolle("input_text.probe_ohne_wert", "1", (("2", "probe"), ("4a", "probe")))
try:
    ohne_wert = (w.gebunden("2"), w.gebunden("4a"))
finally:
    del QW.TAFEL["probe_ohne_wert"]
# seit Stufe 2d, Schritt 8 ist Baustein 1 immer uebernommen: den nicht uebernommenen Erzeuger stellt eine Attrappe (bis dahin der Schatten)
schatten_1 = types.SimpleNamespace(uebernommen=False, bereit=True, geliefert=lambda wert: None, abonnieren=lambda r: (lambda: None),
                                   wenn_bereit=lambda f: f())
halter[0] = schatten_1
aus_ = (w.gebunden("2"), w.wert("1", "geschaetzt"))
check("QW spaet gebunden: die Weiche holt den Erzeuger erst beim Lesen (vorher keiner: nichts gebunden; dann gebunden und sein Wert); "
      "ist er nicht uebernommen, bindet sie nichts und Baustein 2 laese HA. Fuer 3a stuende sie bereit (erst sein Teil "
      "gibt ihm die Weiche), 4a bindet sie seit Teil 2 auch Anker und Anker-Zeit, Rollen ohne Wert in FOXhome bindet sie nicht, "
      "Baustein 1 liest nichts von 1",
      leer == ({}, None, True)
      and an == (GEBUNDEN, True, {"soc": ("1", "geschaetzt"), "punkte": ("1", "punkte_je_kwh")},
                 {"schaetzung": ("1", "geschaetzt"), "anzeige_versatz": ("1", "versatz"), "anker": ("1", "anker"),
                  "anker_zeit": ("1", "anker_zeit")}, {})
      and ohne_wert == (an[0], an[3]) and "probe_ohne_wert" not in QW.TAFEL
      and aus_ == ({}, None) and w.gebunden("3a") == {} and w.gebunden("1") == {}, str((leer, an, aus_, ohne_wert)))
fb = types.SimpleNamespace(uebernommen=False, bereit=True, geliefert=lambda wert: None, abonnieren=lambda r: (lambda: None),
                           wenn_bereit=lambda f: f())
w4 = QW.Quellenweiche({"1": lambda: s1, "4a": lambda: fb})
vorher_4a = (w4.gebunden("1"), w4.gebunden("2") == GEBUNDEN)
fb.uebernommen = True
nachher_4a = (w4.gebunden("1"), w4.gebunden("2") == {**GEBUNDEN, **GEBUNDEN_4A})
check("QW spaet gebunden, Teil 2: Baustein 1 liest die laufende Fahrt bei 4a nur, wenn 4a uebernommen ist; an dem, was 2 bindet, "
      "aendert 4a seit Stufe 5c2a nur den km-Stand", vorher_4a == ({}, True) and nachher_4a == ({"fahrt": ("4a", "laufend")}, True),
      str((vorher_4a, nachher_4a)))

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
