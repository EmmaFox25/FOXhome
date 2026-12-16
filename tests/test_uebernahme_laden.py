"""Pruefungen fuer das uebernommene Laden steuern (laden_eigen.py, Teil 3 der Uebernahme von FOXcar: 3a) gegen die Attrappe.

Teil 3 des Plans docs/uebernahme_foxcar_3_4_vorbereitung_2026-12-03.md: Mit dem Schalter "FOXcar uebernehmen" tut FOXhome selbst, was
die 3 Automationen des Ladens (Ladeplan mit der Frage beim Anstecken, Vorklimatisierung mit Hausstrom, Nachladen) mit ihren 7 Vorlagen
tun. Geprueft wird:

Teil A faehrt zufaellige Tage (feste Saat) durch FOXhome uebernommen und daneben durch den Kern allein (der Bezug, hier unabhaengig von
laden_eigen.py nachgebaut): Abfahrten einstellen, Anstecken mit Frage, Knoepfe im Push, Wahl in FOXcar (mit und ohne Mensch), Laden,
Fenster der Vorklimatisierung, Aussetzer der Box, Eingriffe von Hand, Nachladen, Abstecken, Werte von Baustein 1 und 2 (Quellenweiche),
eine der 3 Automationen an (seit Stufe 2d ohne Riegel), Neustarts von HA (mit dem eigenen Speicher, Wechsel waehrend HA steht) und
Neuladen. Die Welt antwortet auf jeden Aufruf wie HA (Helfer sofort), die Box (Attrappe von FOXhomes Box) auf jeden Befehl nach 0,25 s.
Erwartet nach jedem Schritt: genau die Aufrufe des Kerns ueber den Ausfuehrer und die Befehle an die Box (Reihenfolge, Dienst, Ziel,
Inhalt; die Merker nicht, die stehen im eigenen Speicher), derselbe Zustand des Kerns, dieselben Zustaende in HA, dieselben Zaehler
(ausgelassen), die Merker im Speicher und die vier FOXcar-Entitaeten nach dem Kern; jeder Aufruf mit eigenem Kontext ohne Mensch,
geschrieben wird nur bei Aenderung. Seit Stufe 2d der Gliederung (Schritt 4, 09.12.2026) gehen die Befehle an die Box nur noch an
FOXhomes Box, nie an FOXcores FOXwallbox (switch.foxwallbox_laden, number.foxwallbox_ladeleistung); die Box zeigt Wunsch und Sollwert
hier weiter an diesen beiden Entitaeten (die Rollen von 3a ohne Quellenweiche). Ohne Box lehnt 3a sie sichtbar ab (UL28).

Teil B: seit Stufe 2d kein Riegel mehr (bis dahin: nie zwei Schreiber), seit Schritt 5 keine Rueckgabe mehr (Schalter aus schreibt
nichts, der Speicher bleibt; bis dahin gingen die 3 Merker einmal an HA), das Rueckfall-Ziel aus der Einstellung (nicht FOXevvcs Zahl) und die Quelle des Ladeziels, eigene Aufrufe (weder "von Hand"
noch Wahl), Start (die Vorklimatisierung wartet 2 min), Neuladen (ohne Start-Ausloeser), Anhalten, Speicher, Warten auf Baustein 1 und
2, die vier Sensoren (bis Stufe 2d, Schritt 8 dazu der Sensor des Schattens), ein gespeichertes false unter "FOXcar uebernehmen" (seit
Teil 8d-C schaltet es nichts mehr ab: das eigene Laden wie mit dem Schalter an; von Schritt 8 bis 8d-C ohne eigenes Laden: keine Entitaet,
kein Aufruf, kein Speicher; bis dahin verglich der Schatten mit HA), die Einrichtung, die Huelle Erzeuger2 und 3a als Erzeuger fuer 1 und
2.

Seit Stufe 5c2b (12.12.2026) liest 3a nichts mehr aus HAs Helfern des Autos: Ohne eigenen Speicher beginnen die 3 Merker mit den
Vorgaben (MERKER_VORGABE, merker_von "vorgabe"; bis dahin aus HAs Helfern, "helfer"); Lademodus, Abfahrten, Vorlauf, Akku netto und
der Knopf Nachladen kommen nur aus FOXhomes Einstellungen des Autos (foxcar_einstellungen.py, Erzeuger 5c der Quellenweiche; ohne sie
"offen" und leer), und Lademodus und Abfahrt aus setzt 3a dort als eigenen Schritt (ohne sie bleibt der Aufruf aus, nicht gerufen;
bis dahin ging er an HAs Helfer). Der Pruefstand hat deshalb die Einstellungen (mit Speicher, EINST_GRUND) und daneben HAs alte Helfer
mit anderen Werten (HELFER_GRUND): Teil A setzt die Einstellungen, wie FOXcar es am Handy und an der Wand tut (einstellung, knopf),
und aendert die alten Helfer als Rauschen (eigener Zufall, der Plan bleibt derselbe); der Bezug fuehrt die Einstellungen selbst (Wert,
letzter Wechsel, von Hand, Herkunft). Verglichen werden die Aufrufe an die Einstellungen als Zeilen der Welt, FOXhomes eigener Stand
der Einstellungen (mit Speicher) und dass die alten Helfer in beiden Welten gleich bleiben. Wo Teil B den Helfer pruefte (UL10 Hoerer,
UL14, UL24 und UL83 Herkunft, UL16b Lademodus beim Start, UL20 bis UL27 und UL50 bis UL55 die Aufrufe, UL86 ZIELE und MERKER),
prueft er seitdem das neue Verhalten und belegt, was es nicht mehr gibt, als Fehlen. Neu sind UL16c (Start ohne Speicher: die Vorgaben
der Einstellungen, kein alter Helfer) und UL25b (ohne die Einstellungen in der Quellenweiche setzt 3a den Lademodus nirgends: nicht
gerufen, mit Fehler).

Seit 16.12.2026 (toter Code seit 5c2b geraeumt): 3a hoert nicht mehr auf die Ausloesungen der 3 Automationen (UL11) und fuehrt kein
"gefolgt" mehr (UL54, UL55). Neu ist UL25c: was das Setzen in den Einstellungen zurueckgibt, zaehlt; nimmt die Einstellung den Wert
nicht (nicht bereit, entladen) und steht sie nicht schon darauf, ist der Aufruf nicht gerufen, mit Fehler; ein gleicher Wert gilt wie
in HA am Helfer als gesetzt.

Namen beginnen mit "UL". Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_uebernahme_laden.py
(UL_SAATEN=<a,b,...> und UL_TAGE=<n> stellen Teil A anders ein.)
"""

from __future__ import annotations

import asyncio
import copy
import importlib
import json
import logging
import os
import random
import sys
import tempfile
import types
from dataclasses import fields, replace
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

LE = importlib.import_module("custom_components.foxhome.laden_eigen")
FE = importlib.import_module("custom_components.foxhome.foxcar_einstellungen")
S1 = importlib.import_module("custom_components.foxhome.schatten")
QW = importlib.import_module("custom_components.foxhome.quellenweiche")
U = importlib.import_module("custom_components.foxhome.uebernahme")
SEN = importlib.import_module("custom_components.foxhome.sensor")
C = importlib.import_module("custom_components.foxhome.const")
L = importlib.import_module("custom_components.foxhome.kern.laden")
W = L.Wert
ZONE = ZoneInfo("Europe/Berlin")
ZAHL = 0
FEHLER = []

# Namen der Anlage, hier ausgeschrieben (nicht aus laden_eigen.py: eine Mutation dort darf die Pruefung nicht mitziehen)
STATUS, SCHALTER, LEISTUNG, TRANSAKTION = ("sensor.foxwallbox_status", "switch.foxwallbox_laden", "number.foxwallbox_ladeleistung",
                                           "sensor.probe_charger_transaction_id")
SOC_HA, AUTO_ZIEL, EVVC_ZIEL = "sensor.muster20_ladestand_geschatzt", "sensor.muster04_soll_ladezustand", "number.foxcore_foxevvc_ziel_soc"
PUNKTE_HA, AKKU, SEIT_HA, VORLAUF = ("input_number.muster20_punkte_je_kwh", "input_number.muster20_akku_netto",
                                     "input_text.muster20_seit_ladung_intern", "input_number.muster20_vorklima_vorlauf")
VK1, VK1_ZEIT, VK1_TAGE = "input_boolean.muster20_vorklima_1", "input_datetime.muster20_vorklima_1_zeit", "input_text.muster20_vorklima_1_tage"
VK2, VK2_ZEIT, VK2_TAGE = "input_boolean.muster20_vorklima_2", "input_datetime.muster20_vorklima_2_zeit", "input_text.muster20_vorklima_2_tage"
KNOPF = "input_button.muster20_nachladen"
LADEMODUS, LADEFRAGE, MERKER_VK, LEISTUNG_VORHER = ("input_select.muster20_lademodus", "input_boolean.muster20_ladefrage_gestellt",
                                                    "input_text.muster20_vorklima_merker", "input_number.muster20_ladeleistung_vorher")
LADEZIEL_HA = "sensor.muster20_ladeziel"
LADEPLAN_A = "automation.muster20_ladeplan_frage_beim_anstecken"
VORKLIMA_A = "automation.muster20_vorklimatisierung_mit_hausstrom"
NACHLADEN_A = "automation.muster20_nachladen_auf_den_stand_nach_der_letzten_ladung"
DREI = (NACHLADEN_A, VORKLIMA_A, LADEPLAN_A)
PAUSE_A = "automation.muster20_laden_am_ladeziel_pausieren"  # aus seit 25.11., nicht nachgebaut, war nie im Riegel
STELLT_NICHT = "switch.foxwallbox_stellt_nicht"
# Rolle im Kern -> Entitaet bei HA (wie schatten_laden.stellen). Bis Stufe 5c2b (12.12.2026) standen hier auch die Helfer der
# Einstellungen des Autos (Akku netto, Vorlauf, die zwei Abfahrten, der Knopf Nachladen) und die alten Entitaeten von Punkten je kWh und
# Merkzettel; seitdem liest 3a sie nur im Prozess (Quellenweiche: 1, 2 und 5c), ohne Entitaet in HA
ROLLEN = {"status": STATUS, "schalter": SCHALTER, "leistung": LEISTUNG, "transaktion": TRANSAKTION, "soc": SOC_HA, "auto_ziel": AUTO_ZIEL,
          "rueckfall_ziel": EVVC_ZIEL}
ROLLE_VON = {eid: rolle for rolle, eid in ROLLEN.items()}
GEBUNDEN = {"soc": ("1", "geschaetzt"), "punkte": ("1", "punkte_je_kwh"), "seit_ladung": ("2", "seit_ladung")}
# seit Stufe 2d, Schritt 8 gibt es die Box mit der Ladestation in HA, gleich, was unter "Box stellen uebernehmen" steht (bis dahin schaltete
# das gespeicherte false vor 2d sie ab); 3a liest dann Status, Wunsch und Sollwert der Box bei 3b
GEBUNDEN_3B = {"status": ("3b", "wort"), "schalter": ("3b", "wunsch"), "leistung": ("3b", "sollwert")}
# seit Stufe 5c1 (12.12.2026) liest 3a die neun Einstellungen des Autos, die es braucht, bei 5c (Lademodus, Abfahrten, Vorlauf, Akku
# netto und den Knopf Nachladen); seit 5c2b nur dort (bis dahin ohne die Einstellungen bei HAs Helfern)
GEBUNDEN_5C = {"vorlauf": ("5c", "vorlauf"), "akku_netto": ("5c", "akku_netto"), "vk1_an": ("5c", "vk1_an"), "vk1_zeit": ("5c", "vk1_zeit"),
               "vk1_tage": ("5c", "vk1_tage"), "vk2_an": ("5c", "vk2_an"), "vk2_zeit": ("5c", "vk2_zeit"), "vk2_tage": ("5c", "vk2_tage"),
               "lademodus": ("5c", "lademodus"), "knopf": ("5c", "nachladen_knopf")}
ROLLE_5C = {wert: rolle for rolle, (_e, wert) in GEBUNDEN_5C.items() if rolle != "lademodus"}  # Schluessel der Einstellung -> Rolle
NICHT_BEI_HA = set(GEBUNDEN) | {"rueckfall_ziel"}  # uebernommen liest 3a diese Rollen nicht bei HA
ROLLE_E1 = {"geschaetzt": "soc", "punkte_je_kwh": "punkte"}
MERKER_FELDER = ("ladefrage", "vk_merker", "leistung_vorher")
# seit Stufe 5c2b: ohne eigenen Speicher beginnen die 3 Merker so (bis dahin aus HAs Helfern LADEFRAGE, MERKER_VK und LEISTUNG_VORHER)
MERKER_VORGABE = {"ladefrage": "off", "vk_merker": "", "leistung_vorher": None}
# Stufe 5c1: Lademodus und die einmaligen Abfahrten setzt 3a in FOXhomes Einstellungen des Autos (Ziel im Kern -> Schluessel, Wert;
# None: die Option aus dem Aufruf). Bis Stufe 5c2b gingen sie ohne die Einstellungen an HAs Helfer (DIENST: Ziel -> Domain, Dienst,
# Helfer); seitdem bleiben sie dann aus (nicht gerufen)
EINST_BEFEHL = {("setzen", "lademodus"): ("lademodus", None), ("aus", "vk1_an"): ("vk1_an", False), ("aus", "vk2_an"): ("vk2_an", False)}
LADEMODI = ("offen", "sofort", "abfahrt", "nicht")
# seit Stufe 2d, Schritt 4 an FOXhomes Box (Bedienung, Entitaet, an der die Box es hier zeigt; bis dahin der Aufruf an FOXcores FOXwallbox)
BOX_DIENST = {("ein", "schalter"): ("laden", "switch", "turn_on", SCHALTER), ("aus", "schalter"): ("laden", "switch", "turn_off", SCHALTER),
              ("setzen", "leistung"): ("leistung", "number", "set_value", LEISTUNG)}
NAMEN = L.Namen(auto=S1.AUTO_NAME, aktion="MUSTER20_LADEN", tag="muster20_ladeplan")
AKTION = "MUSTER20_LADEN_"
HANDY = ("notify", U.HANDY_DIENST)
NUTZER = "nutzer1"
BOX_S = 0.25  # die Box meldet den neuen Zustand 0,2 bis 0,3 s nach dem Befehl, bevor der Aufruf zurueckkehrt
HALT = "homeassistant_stop"
SPEICHER = "foxhome.laden"
TAG = {"tag": "muster20_ladeplan", "group": "muster20_ladeplan", "url": "/foxhome-dashboard/foxcar"}
STILL = {**TAG, "push": {"interruption-level": "passive"}}
SEIT_ALT = '{"ab":"2026-11-28T21:59:27+01:00","s":70.0,"km":8,"kwh":3.4,"n":2}'  # HAs Merkzettel (veraltet, 3a liest ihn nicht)
SEIT_NEU = '{"ab":"2026-12-05T21:59:27+01:00","s":80.0,"km":8,"kwh":3.4,"n":2}'  # was Baustein 2 im Prozess liefert
SPEICHER_5C = "foxhome.foxcar_einstellungen"
# Stand der Einstellungen im Speicher, mit dem der Pruefstand beginnt (Werte in FOXhomes Form, letzter Wechsel vor 3 Tagen): die Werte,
# mit denen bis Stufe 5c2b HAs Helfer begannen
EINST_GRUND = {"vorlauf": 17.0, "reserve": 20.0, "akku_netto": 77.0, "vk1_an": False, "vk1_zeit": "06:10:00", "vk1_tage": "",
               "vk2_an": False, "vk2_zeit": "07:30:00", "vk2_tage": "67", "waechter": False, "lademodus": "offen",
               "nachladen_knopf": "2026-12-05T10:00:00+00:00"}
# HAs alte Helfer des Autos: seit Stufe 5c2b liest und schreibt 3a keinen von ihnen. Der Pruefstand beginnt sie mit anderen Werten als
# die Einstellungen (die 3 Merker wie bis dahin), Teil A aendert sie (RAUSCHEN, auch von Hand); in beiden Welten stehen sie gleich
HELFER_GRUND = {LADEMODUS: "nicht", VORLAUF: "40.0", AKKU: "75.0", VK1: "on", VK1_ZEIT: "05:20:00", VK1_TAGE: "1234567", VK2: "on",
                VK2_ZEIT: "06:45:00", VK2_TAGE: "", KNOPF: "2026-12-04T08:00:00+00:00", LADEFRAGE: "off", MERKER_VK: "",
                LEISTUNG_VORHER: "11000.0", PUNKTE_HA: "0.95", SEIT_HA: SEIT_ALT}
HELFER_ALT = tuple(HELFER_GRUND)
RAUSCHEN = {LADEMODUS: ("sofort", "abfahrt", "nicht", "offen"), VORLAUF: ("10.0", "25.0", "60.0"), AKKU: ("70.0", "77.0"),
            VK1: ("on", "off"), VK1_ZEIT: ("04:00:00", "09:30:00"), VK1_TAGE: ("", "12345"), VK2: ("on", "off"),
            VK2_ZEIT: ("05:15:00", "08:00:00"), VK2_TAGE: ("", "67"),
            KNOPF: ("2026-12-07T06:00:00+00:00", "2026-12-08T19:30:00+00:00"), LADEFRAGE: ("on", "off"),
            MERKER_VK: ("", "hand", "1765090000;80"), LEISTUNG_VORHER: ("4140.0", "7360.0")}
# bis Stufe 5c2b verglich Teil A hier die Helfer der Einstellungen (Ziel der Aufrufe und Quelle); seitdem bleiben alle alten Helfer
# unberuehrt
WELT_VERGLEICH = (STATUS, SCHALTER, LEISTUNG, TRANSAKTION, AUTO_ZIEL) + HELFER_ALT


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{str(detail)[:900]}]" if detail else ""))


def dt(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc)


def lokal(tag, h, mi, s=0):
    """Ortszeit ab Sonntag, 06.12.2026 (Tag 0)."""
    return datetime(2026, 12, 6 + tag, h, mi, s, tzinfo=ZONE).timestamp()


START_T = lokal(0, 14, 0, 7)  # HA startet; ganze Sekunden, die volle Minute kommt mit 0,25 s (HAs Zeitgeber nach der Sekunde)


def sofort(coro):
    """Eine Coroutine ohne Ereignisschleife bis zum Ende (in der Attrappe wartet sie nie wirklich)."""
    try:
        coro.send(None)
    except StopIteration as ende:
        return ende.value
    coro.close()
    raise RuntimeError("Coroutine wartet")


LOG = []


class Mitschrift(logging.Handler):
    def emit(self, record):
        LOG.append((record.name, record.getMessage()))


for _modul in (LE, U, QW):
    logging.getLogger(_modul.__name__).addHandler(Mitschrift(logging.WARNING))


def warnungen(text):
    return [m for _n, m in LOG if text in m]


def aufraeumen(speicher=None):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.TAKTE, A.ORTSZEITEN, A.KOORDINATOREN, A.SPAETER):
        liste.clear()
    A.SPEICHER.clear()
    A.AUSSTEHEND.clear()
    LOG.clear()
    if speicher:
        A.SPEICHER.update(copy.deepcopy(speicher))


def kopie(z):
    n = A.Zustand(z.state, z.attributes, geaendert=z.last_changed.timestamp(), gemeldet=z.last_reported.timestamp(), kontext=z.context.id)
    n.context.user_id = z.context.user_id
    return n


def wert(z):
    """Ein Zustand als Wert des Kerns (Text, letzter Wechsel, letzte Meldung), hier selbst gerechnet."""
    if z is None:
        return None
    g = z.last_changed.timestamp()
    return W(str(z.state), g, max(z.last_reported.timestamp(), g))


def text_5c(v):
    """Ein Wert der Einstellungen als Text, wie FOXhome ihn liefert (hier selbst gerechnet): an/aus, Zahl mit 15 Stellen, sonst der
    Text; None (der Knopf, nie gedrueckt) unknown."""
    if isinstance(v, bool):
        return "on" if v else "off"
    if isinstance(v, (int, float)):
        return f"{float(v):.15}"
    return "unknown" if v is None else str(v)


def wirkung(alt, domain, dienst, daten, uhr):
    """Was HA und FOXwallbox auf einen Aufruf tun: (neuer Zustand, Zeit) oder None. Helfer sofort (seit Stufe 5c2b ruft 3a keinen; ruft er
    doch einen, wechselt er hier und faellt im Vergleich der Welt auf), Schalter und Sollwert der Box nach 0,25 s (nur, wenn sie verfuegbar
    sind); ein gleicher Zustand ist kein Wechsel."""
    if domain == "input_select" and dienst == "select_option":
        neu, zeit = str(daten.get("option")), uhr
    elif domain == "input_boolean" and dienst in ("turn_on", "turn_off"):
        neu, zeit = ("on" if dienst == "turn_on" else "off"), uhr
    elif domain == "input_number" and dienst == "set_value":
        neu, zeit = str(float(daten.get("value"))), uhr
    elif domain == "input_text" and dienst == "set_value":
        neu, zeit = str(daten.get("value")), uhr
    elif domain == "switch" and alt in ("on", "off"):
        neu, zeit = ("on" if dienst == "turn_on" else "off"), uhr + BOX_S
    elif domain == "number" and alt not in ("unavailable", "unknown"):
        neu, zeit = str(float(daten.get("value"))), uhr + BOX_S
    else:
        return None
    return None if neu == alt else (neu, zeit)


def unterschied(a, b):
    if a is None or b is None:
        return f"{a!r} / {b!r}"
    return {f.name: (getattr(a, f.name), getattr(b, f.name)) for f in fields(a) if getattr(a, f.name) != getattr(b, f.name)}


def grundwelt(ladeziel_ha="80", aenderungen=None, soc="61.3"):
    """Das Auto steht abgesteckt; HA hat die alten Werte von 1 und 2 (veraltet), FOXevvcs Ziel 75 %, alle 3 Automationen aus; die alten
    Helfer des Autos stehen seit Stufe 5c2b anders als FOXhomes Einstellungen (HELFER_GRUND; bis dahin waren sie die Einstellungen)."""
    lang = START_T - 3 * 86400
    z = {STATUS: "Frei", SCHALTER: "unavailable", LEISTUNG: "11000.0", TRANSAKTION: "0", SOC_HA: "52.0", AUTO_ZIEL: "80",
         EVVC_ZIEL: "75.0", **HELFER_GRUND, LADEZIEL_HA: ladeziel_ha, LADEPLAN_A: "off", VORKLIMA_A: "off", NACHLADEN_A: "off",
         PAUSE_A: "off", STELLT_NICHT: "off"}
    z.update(aenderungen or {})
    zustaende = {eid: A.Zustand(s, geaendert=lang) for eid, s in z.items() if s is not None}
    e1 = {"geschaetzt": W(soc, lang, lang), "punkte_je_kwh": W("1.121", lang, lang)}
    return zustaende, e1, SEIT_NEU


# --------------------------------------------------------------------------------------------------------------
# Der Pruefstand: HA (Attrappe) mit FOXhome uebernommen
# --------------------------------------------------------------------------------------------------------------
class Erzeuger1:
    """Baustein 1 als Erzeuger (Attrappe): Ladestand und Punkte je kWh im Prozess; jede Aenderung als Wechsel an die Abonnenten."""

    uebernommen = True

    def __init__(self, werte):
        self.werte = dict(werte)
        self.bereit = True
        self.abonnenten = []
        self.wartend = []

    def geliefert(self, wert_name):
        return self.werte.get(wert_name)

    def abonnieren(self, rueckruf):
        self.abonnenten.append(rueckruf)
        return lambda: self.abonnenten.remove(rueckruf) if rueckruf in self.abonnenten else None

    def wenn_bereit(self, fortsetzen):
        if self.bereit:
            fortsetzen()
        else:
            self.wartend.append(fortsetzen)

    def bereit_werden(self):
        self.bereit = True
        wartend, self.wartend = self.wartend, []
        for f in wartend:
            f()

    def setzen(self, wert_name, text, t):
        alt = self.werte.get(wert_name)
        if alt is not None and alt.zustand == text:
            return False
        neu = W(text, t, t)
        self.werte[wert_name] = neu
        for f in list(self.abonnenten):
            f(wert_name, alt, neu, t)
        return True


class Welt(A._Dienste):
    """HAs Dienste mit der Box: zeichnet jeden Aufruf auf (mit Kontext und blocking) und tut, was HA und FOXwallbox darauf tun."""

    def __init__(self, stand):
        super().__init__()
        self.stand = stand
        self.gerufen = []
        self.werfen = None  # eine Pruefung laesst HA werfen

    async def async_call(self, domain, dienst, daten=None, blocking=False, context=None, **schluessel):
        self.aufrufe.append(((domain, dienst, daten), dict(schluessel, blocking=blocking, context=context)))
        self.gerufen.append({"dienst": (domain, dienst, copy.deepcopy(daten)), "kontext": context, "blocking": blocking,
                             "zeit": self.stand.uhr[0]})
        if self.werfen is not None:
            raise self.werfen
        self.stand.wirken(domain, dienst, dict(daten or {}), context)


def box_zeile(art, ziel, inhalt):
    """Ein Befehl an die Box als Zeile der Welt: ("box", "laden", {"wert": an}) oder ("box", "leistung", {"wert": W})."""
    bedienung = BOX_DIENST[(art, ziel)][0]
    return ("box", bedienung, {"wert": art == "ein" if bedienung == "laden" else inhalt.get("value")})


class BoxAttrappe:
    """FOXhomes Box fuer 3a: nimmt jede Bedienung an (ohne Ladung wirkt sie nicht, wie die Box), schreibt sie als Zeile in die Welt (in der
    Reihenfolge der Aufrufe) und wirkt wie die Box an Schalter und Sollwert (nach 0,25 s, eigener Kontext ohne Mensch). Wirft HA
    (welt.werfen), wirkt sie nicht und wirft auch nicht (die Box belegt den Fehler selbst). Eine Pruefung schliesst sie (zu: Grund der
    Verriegelung; offen) oder laesst sie nicht annehmen (ohne Stand)."""

    def __init__(self, stand):
        self.stand = stand
        self.offen, self.grund, self.zu, self.annehmen = True, None, None, True
        self.bedient = []

    def verriegelung(self):
        return self.zu

    async def bedienen_warten(self, art, wert=None, von="hand", mensch=False):
        self.bedient.append((art, wert, von, mensch))
        if not self.annehmen:
            return False
        welt = self.stand.welt
        welt.gerufen.append({"dienst": ("box", art, {"wert": wert}), "kontext": None, "blocking": None, "zeit": self.stand.uhr[0],
                             "box": True})
        if welt.werfen is None:
            if art == "laden":
                self.stand.wirken("switch", "turn_on" if wert else "turn_off", {"entity_id": SCHALTER}, A.Context())
            else:
                self.stand.wirken("number", "set_value", {"entity_id": LEISTUNG, "value": wert}, A.Context())
        return True


class Pruefstand:
    """EigenesLaden am Ausfuehrer (bis Stufe 2d, Schritt 8 im LadenSchatten, der uebernommen nur weitergab), die Quellenweiche mit
    Baustein 1 (Attrappe) und 2 (die Huelle Erzeuger2 um eine Attrappe seines Schattens), seit Stufe 5c1 die Einstellungen des Autos
    (Erzeuger 5c, echt, mit ihrem Speicher: EINST_GRUND und einst, letzter Wechsel vor 3 Tagen oder einst_zeiten; speicher_5c=False:
    ohne Speicher, mit_5c=False: keine Einstellungen), die vier FOXcar-Entitaeten und FOXhomes Box (Attrappe; box=False: keine); die
    Welt antwortet wie HA und die Box."""

    def __init__(self, zustaende, e1_werte, seit, rueckfall=80, speicher=None, laeuft=False, box=True, einst=None, einst_zeiten=None,
                 mit_5c=True, speicher_5c=True):
        aufraeumen(speicher)
        if mit_5c and speicher_5c:  # seit Stufe 5c2b der Stand der Einstellungen im eigenen Speicher (ohne ihn die Vorgaben)
            werte = dict(EINST_GRUND, **(einst or {}))
            A.SPEICHER.setdefault(SPEICHER_5C, {"werte": werte, "geaendert": {k: (einst_zeiten or {}).get(k, START_T - 3 * 86400)
                                                                              for k in werte}})
        self.uhr = [START_T]
        self.hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_ul_"))
        if laeuft:
            self.hass.state = "running"
        self.welt = Welt(self)
        self.hass.services = self.welt
        self.hass.states.werte.update({eid: kopie(z) for eid, z in zustaende.items()})
        self.aus = U.Ausfuehrer(self.hass)
        self.e1 = Erzeuger1(e1_werte)
        self.b2 = types.SimpleNamespace(uebernommen=True, z=types.SimpleNamespace(seit_ladung=seit), werte_zuhoerer=[])
        self.rueckfall = rueckfall
        self.box = BoxAttrappe(self) if box else None
        self.mit_5c = mit_5c
        self.fe = None
        self._aussen = False  # FOXcar setzt (einstellen, druecken): keine Zeile in der Welt
        self.ls = self.e2 = self.weiche = None
        self.ab = []
        self.sensoren = []
        self.schriebe = {}
        self.h18 = []
        self.geladen = False
        self.nr = 0
        self.einrichten()

    @property
    def eigen(self):
        return self.ls

    def einrichten(self):
        self.e2 = QW.Erzeuger2(self.hass, lambda: self.b2, uhr=lambda: self.uhr[0])
        self.weiche = QW.Quellenweiche({"1": lambda: self.e1, "2": lambda: self.e2, "3a": lambda: self.eigen})
        self.fe = None
        if self.mit_5c:
            # wie __init__.py seit Stufe 5c1: die Einstellungen des Autos vor 3a, mit ihrem Speicher, in der Weiche als Erzeuger 5c. Was 3a
            # dort setzt, steht als Zeile in der Welt (in der Reihenfolge der Aufrufe); was FOXcar setzt (einstellen, druecken), nicht
            self.fe = FE.FoxcarEinstellungen(self.hass)
            self.fe.uhr = lambda: self.uhr[0]
            echt = self.fe.setzen

            def setzen(schluessel, wert, hand=False, eigen=False):
                aussen, self._aussen = self._aussen, False
                if not aussen:
                    self.welt.gerufen.append({"dienst": ("5c", schluessel, {"wert": wert}), "kontext": None, "blocking": None,
                                              "zeit": self.uhr[0], "einst": True, "hand": hand, "eigen": eigen})
                return echt(schluessel, wert, hand=hand, eigen=eigen)

            self.fe.setzen = setzen
            sofort(self.fe.vorbereiten())
            self.weiche.dazu("5c", lambda: self.fe)
        self.ls = LE.EigenesLaden(self.hass, self.aus, self.weiche, rueckfall_ziel=self.rueckfall)
        sofort(self.ls.vorbereiten())
        if self.eigen is not None and self.box is not None:
            self.eigen.box = lambda: self.box  # wie __init__.py vor dem Anmelden von 3a
        if self.eigen is not None:
            self.eigen.einstellungen = lambda: self.fe  # wie __init__.py seit Stufe 5c1, vor dem Anmelden von 3a
        self.ab = (self.fe.anmelden() if self.fe is not None else []) + self.ls.anmelden()
        self.sensoren = []
        self.schriebe = {}
        if self.eigen is not None:
            self.eigen.uhr = lambda: self.uhr[0]
            self.sensoren = SEN.laden_entitaeten(self.eigen, "eintrag1")
            for s in self.sensoren:
                liste = self.schriebe.setdefault(s._attr_unique_id, [])
                s.async_write_ha_state = (lambda s=s, liste=liste: liste.append(
                    (s.native_value, json.dumps(s.extra_state_attributes, sort_keys=True, default=str))))
                sofort(s.async_added_to_hass())
        self.geladen = True

    def h18_pruefen(self):
        """Regel H18: ein Sensor schreibt nur, wenn sich Wert oder Attribute gegenueber dem letzten Schreiben geaendert haben."""
        for k, liste in self.schriebe.items():
            self.h18 += [(k, a) for a, b in zip(liste, liste[1:]) if a == b]

    def starten(self):
        """HA ist gestartet: die Starts der Einstellungen (vor 3a angemeldet, wie __init__.py) und von 3a, in ihrer Reihenfolge."""
        eigene = [x for x in (self.fe, self.ls) if x is not None]
        for f in [f for f in A.STARTS if any(getattr(f, "__self__", None) is x for x in eigene)]:
            A.STARTS.remove(f)
            f(self.hass)

    def entladen(self):
        self.h18_pruefen()
        for s in self.sensoren:
            for f in s.__dict__.get("_beim_entfernen", []):
                f()
        sofort(self.ls.abschluss())
        if self.fe is not None:
            sofort(self.fe.abschluss())  # wie __init__.py: nach 3a die Einstellungen
        for f in self.ab:
            f()
        self.ab = []
        self.geladen = False

    def wirken(self, domain, dienst, daten, kontext):
        eid = daten.get("entity_id")
        alt = self.hass.states.get(eid) if isinstance(eid, str) else None
        if alt is None:
            return
        w = wirkung(alt.state, domain, dienst, daten, self.uhr[0])
        if w is None:
            return
        neu, zeit = w
        z = A.Zustand(neu, alt.attributes, geaendert=zeit, kontext=getattr(kontext, "id", None))
        z.context.user_id = getattr(kontext, "user_id", None)
        A.wechsel(self.hass, eid, z, zeit)

    def setzen(self, eid, zustand, t, hand=False, kontext=None):
        self.nr += 1
        alt = self.hass.states.get(eid)
        z = A.Zustand(zustand, alt.attributes if alt is not None else {}, geaendert=t, kontext=kontext or f"aussen{self.nr}")
        if hand:
            z.context.user_id = NUTZER
        self.uhr[0] = t
        A.wechsel(self.hass, eid, z, t)
        return z

    def einstellen(self, schluessel, wert, t, hand=False):
        """FOXcar setzt eine Einstellung des Autos (Handy, Wand; hand: ein Mensch), seit Stufe 5c2b statt HAs Helfer; True: geaendert."""
        self.uhr[0] = t
        self._aussen = True
        try:
            return self.fe.setzen(schluessel, wert, hand=hand)
        finally:
            self._aussen = False

    def druecken(self, t):
        """Ein Mensch drueckt den Knopf Nachladen an FOXcar (seit Stufe 5c2b statt HAs input_button); True: gedrueckt."""
        self.uhr[0] = t
        self._aussen = True
        try:
            return self.fe.druecken(hand=True)
        finally:
            self._aussen = False

    def nur_attribute(self, eid, t):
        self.nr += 1
        alt = self.hass.states.get(eid)
        z = A.Zustand(alt.state, dict(alt.attributes, nr=self.nr), geaendert=alt.last_changed.timestamp(), gemeldet=t,
                      kontext=f"aussen{self.nr}")
        self.uhr[0] = t
        A.wechsel(self.hass, eid, z, t)
        return z

    def aktion(self, name, t):
        self.uhr[0] = t
        self.hass.bus.feuern("mobile_app_notification_action", A.Ereignis({"action": name}, t))

    def e1_setzen(self, wert_name, text, t):
        self.uhr[0] = t
        return self.e1.setzen(wert_name, text, t)

    def seit_setzen(self, text, t):
        self.uhr[0] = t
        self.b2.z = types.SimpleNamespace(seit_ladung=text)
        for f in list(self.b2.werte_zuhoerer):
            f()

    def minute(self, t):
        self.uhr[0] = t
        for f, _sekunde in list(A.MINUTEN):
            if getattr(f, "__self__", None) is self.eigen:
                f(dt(t))

    def wecker_zeit(self):
        offen = [w[0].timestamp() for w in A.WECKER if w[2] and getattr(w[1], "__self__", None) is self.eigen]
        return min(offen) if offen else None

    def wecken(self, t):
        offen = sorted((w for w in A.WECKER if w[2] and getattr(w[1], "__self__", None) is self.eigen and w[0].timestamp() <= t),
                       key=lambda w: w[0])
        if offen:
            offen[0][2] = False
            self.uhr[0] = offen[0][0].timestamp()
            offen[0][1](offen[0][0])

    def wecken_bis(self, t):
        while (self.wecker_zeit() or t + 1) <= t:
            self.wecken(t)

    def vorlaufen(self, von, bis):
        """Volle Minuten (0,25 s nach der Sekunde) und Wecker bis `bis`, in ihrer Reihenfolge."""
        tick = (int(von) // 60 + 1) * 60 + 0.25
        while True:
            wf = self.wecker_zeit()
            t = min(x for x in (tick, wf) if x is not None)
            if t > bis:
                return
            if wf is not None and wf <= t:
                self.wecken(t)
            if tick <= t:
                self.minute(tick)
                tick += 60.0

    def dienste(self):
        return [g["dienst"] for g in self.welt.gerufen]


# --------------------------------------------------------------------------------------------------------------
# Der Bezug: der Kern allein (unabhaengig von laden_eigen.py), eigene Welt mit denselben Wirkungen
# --------------------------------------------------------------------------------------------------------------
class Bezug:
    def __init__(self, zustaende, e1_werte, seit, rueckfall=80, einst=None, einst_zeiten=None, mit_5c=True):
        self.welt = {eid: kopie(z) for eid, z in zustaende.items()}
        self.e1 = dict(e1_werte)
        self.seit = W(seit, START_T, START_T)
        self.rueckfall = W(str(rueckfall), 0.0, 0.0)
        self.z = None
        self.bereit = False
        self.erwartet = []
        self.ausgelassen = 0
        # Aufrufe, waehrend eine der 3 Automationen an war, ueber alle Starts: seit Stufe 2d (kein Riegel) gehen sie trotzdem hinaus;
        # gezaehlt nur, damit Teil A den Fall nachweislich trifft
        self.mit_automation_an = 0
        # seit Stufe 5c2b: FOXhomes Einstellungen des Autos, wie der Bezug sie fuehrt (Schluessel -> [Text, letzter Wechsel, von Hand,
        # Herkunft]); mit_5c=False: es gibt sie nicht
        self.mit_5c = mit_5c
        self.e5c = {k: [text_5c(v), (einst_zeiten or {}).get(k, START_T - 3 * 86400), False, "speicher"]
                    for k, v in dict(EINST_GRUND, **(einst or {})).items()}

    def quellen(self, t):
        werte = {rolle: wert(self.welt.get(eid)) for rolle, eid in ROLLEN.items() if rolle not in NICHT_BEI_HA}
        werte.update(soc=self.e1["geschaetzt"], punkte=self.e1["punkte_je_kwh"], seit_ladung=self.seit, rueckfall_ziel=self.rueckfall)
        if self.mit_5c:  # seit Stufe 5c2b nur aus den Einstellungen (Erzeuger 5c), ohne sie leer (bis dahin aus HAs Helfern)
            werte.update({rolle: W(self.e5c[k][0], self.e5c[k][1], self.e5c[k][1]) for k, rolle in ROLLE_5C.items()})
        return L.Quellen(jetzt=t, namen=NAMEN, **werte)

    def verarbeiten(self, e, t, uhr, anhaengen=False):
        """Ein Ereignis in den Kern; was seine Aufrufe in der Welt wechseln, ist danach dran (der Reihe nach)."""
        schlange = [(e, t, anhaengen)]
        while schlange:
            e, t, ohne_neustart = schlange.pop(0)
            erg = L.schritt(self.z, self.quellen(t), e)
            z = erg.zustand
            if ohne_neustart and z.vk_lauf is not None and z.vk_lauf.ausloeser.id == "neustart":
                z = replace(z, vk_lauf=None, termine=tuple(x for x in z.termine if x.art != "vk_weiter"))
            self.z = z
            for a in erg.aufrufe:
                schlange.extend((e2, t2, False) for e2, t2 in self.rufen(a, uhr))

    def rufen(self, a, uhr):
        if a.ziel in MERKER_FELDER:
            return []
        if any(getattr(self.welt.get(eid), "state", None) != "off" for eid in DREI):
            self.mit_automation_an += 1  # seit Stufe 2d kein Riegel: der Aufruf geht trotzdem hinaus
        d = a.inhalt
        if a.ziel == "handy":
            self.erwartet.append(HANDY + (d,))
            return []
        if (a.art, a.ziel) in EINST_BEFEHL:
            return self.selbst_einstellen(a, d, uhr)
        if (a.art, a.ziel) not in BOX_DIENST:
            self.ausgelassen += 1  # ein anderer Aufruf (der Kern kennt keinen): 3a ruft ihn nicht
            return []
        domain, dienst, eid = BOX_DIENST[(a.art, a.ziel)][1:]
        daten = {"entity_id": eid, **{k: d[k] for k in ("option", "value") if k in d}}
        alt = self.welt.get(eid)
        # seit Stufe 2d, Schritt 4 an FOXhomes Box: sie nimmt jeden Befehl an (ohne Ladung wirkt er nicht; nie ausgelassen). Bis Stufe
        # 5c2b gingen hier auch Lademodus und Abfahrten aus an HAs Helfer (DIENST; nicht verfuegbar: ausgelassen)
        self.erwartet.append(box_zeile(a.art, a.ziel, d))
        if alt is None:
            return []
        w = wirkung(alt.state, domain, dienst, daten, uhr)
        if w is None:
            return []
        neu, zeit = w
        z = A.Zustand(neu, alt.attributes, geaendert=zeit, kontext="eigen")
        self.welt[eid] = z
        rolle = ROLLE_VON.get(eid)
        if rolle is None or rolle in NICHT_BEI_HA:
            return []
        return [(L.Ereignis("wechsel", rolle, wert(alt), wert(z), hand=False), zeit)]

    def selbst_einstellen(self, a, d, uhr):
        """Lademodus oder Abfahrt aus: seit Stufe 5c1 in FOXhomes Einstellung als eigener Schritt (kein Mensch, Herkunft eigen), als Zeile
        der Welt; ohne die Einstellungen bleibt er seit 5c2b aus (nicht gerufen; bis dahin an HAs Helfer). Der Lademodus, den 3a selbst
        setzt, ist keine Wahl; eine Abfahrt aus ist ein Wechsel ihrer Rolle wie vorher am Helfer."""
        schluessel, fest = EINST_BEFEHL[(a.art, a.ziel)]
        if not self.mit_5c:
            self.ausgelassen += 1
            return []
        neu = d.get("option") if fest is None else fest
        self.erwartet.append(("5c", schluessel, {"wert": neu}))
        text, alt = text_5c(neu), self.e5c[schluessel]
        if (schluessel == "lademodus" and text not in LADEMODI) or text == alt[0]:
            return []
        self.e5c[schluessel] = [text, uhr, False, "eigen"]
        if schluessel == "lademodus":
            return []
        return [(L.Ereignis("wechsel", ROLLE_5C[schluessel], W(alt[0], alt[1], alt[1]), W(text, uhr, uhr), hand=False), uhr)]

    def zustand(self, eid, z, t):
        alt = self.welt.get(eid)
        self.welt[eid] = z
        if not self.bereit or (alt is not None and z.state == alt.state and z.last_changed == alt.last_changed):
            return
        rolle = ROLLE_VON.get(eid)
        hand = z.context.user_id is not None
        if rolle is not None and rolle not in NICHT_BEI_HA:
            self.verarbeiten(L.Ereignis("wechsel", rolle, wert(alt), wert(z), hand=hand), t, t)
        # bis Stufe 5c2b war ein Wechsel an HAs Helfer des Lademodus eine Wahl und die Helfer der Einstellungen waren Quellen; seitdem
        # waehlt FOXcar nur in FOXhomes Einstellung (einstellung), die alten Helfer bewirken nichts

    def einstellung(self, k, text, t, hand=False):
        """FOXcar setzt eine Einstellung (Handy, Wand; hand: ein Mensch), seit Stufe 5c2b statt HAs Helfer; False: gleicher Wert. Der
        Lademodus ist eine Wahl, wenn er nicht schon der des Kerns ist; was 3a sonst liest, ein Wechsel seiner Rolle."""
        alt = self.e5c[k]
        if text == alt[0]:
            return False
        self.e5c[k] = [text, t, bool(hand), "gesetzt"]
        if self.bereit and k == "lademodus" and text != self.z.lademodus:
            self.verarbeiten(L.Ereignis("wahl", wert=text, hand=bool(hand)), t, t)
        elif self.bereit and k in ROLLE_5C:
            self.verarbeiten(L.Ereignis("wechsel", ROLLE_5C[k], W(alt[0], alt[1], alt[1]), W(text, t, t), hand=bool(hand)), t, t)
        return True

    def aktion(self, name, t):
        if self.bereit and name.startswith(AKTION):
            self.verarbeiten(L.Ereignis("aktion", wert=name[len(AKTION):]), t, t)

    def e1_setzen(self, wert_name, text, t):
        alt = self.e1.get(wert_name)
        if alt is not None and alt.zustand == text:
            return
        self.e1[wert_name] = W(text, t, t)
        if self.bereit:
            self.verarbeiten(L.Ereignis("wechsel", ROLLE_E1[wert_name], alt, self.e1[wert_name]), t, t)

    def seit_setzen(self, text, t):
        alt = self.seit
        if alt.zustand == text:
            return
        self.seit = W(text, t, t)
        if self.bereit:
            self.verarbeiten(L.Ereignis("wechsel", "seit_ladung", alt, self.seit), t, t)

    def minute(self, t):
        if self.bereit:
            self.verarbeiten(L.Ereignis("minute"), t, t)

    def zeit(self, t):
        if self.bereit:
            self.verarbeiten(L.Ereignis("zeit"), t, t)

    def stopp(self, t):
        self.z = L.schritt(self.z, self.quellen(t), L.Ereignis("stopp")).zustand
        self.bereit = False

    def start(self, t, anhaengen=False):
        """Beim ersten Start die Merker aus den Vorgaben (seit Stufe 5c2b; bis dahin aus HAs Helfern) und das Ladeziel aus HAs Vorlage,
        danach der eigene Stand; der Lademodus aus FOXhomes Einstellung mit ihrem letzten Wechsel (ohne sie "offen"; bis 5c2b aus HAs
        Helfer mit user_id). Jedes Laden liest die Einstellungen neu aus ihrem Speicher: nicht mehr von Hand, Herkunft Speicher."""
        def text(eid, ersatz):
            z = self.welt.get(eid)
            return ersatz if z is None or z.state in ("unavailable", "unknown") else z.state

        if self.z is None:
            merker = dict(MERKER_VORGABE, ladeziel=text(LADEZIEL_HA, "unknown"))
        else:
            merker = {f: getattr(self.z, f) for f in MERKER_FELDER + ("ladeziel",)}
        if self.mit_5c:
            for e in self.e5c.values():
                e[2], e[3] = False, "speicher"
            self.z = L.Zustand(lademodus=self.e5c["lademodus"][0], lademodus_seit=self.e5c["lademodus"][1], lademodus_hand=False,
                               **merker)
        else:
            self.z = L.Zustand(lademodus="offen", **merker)
        self.bereit = True
        self.ausgelassen = 0
        self.verarbeiten(L.Ereignis("start"), t, t, anhaengen=anhaengen)


def sensor_soll(z):
    """Was die vier FOXcar-Entitaeten nach dem Kern zeigen (Wert, Attribute; beim Ladeziel die Quelle nicht, die prueft Teil B)."""
    lz, nk, nz = L.zahl(z.ladeziel), L.zahl(z.nachladen_kwh), L.zahl(z.nachladen_ziel)
    try:
        start = datetime.fromisoformat(z.lp_start)
    except (TypeError, ValueError):
        start = None
    return {"eintrag1_foxcar_ladeziel": (None if lz is None else int(round(lz)), None),
            "eintrag1_foxcar_ladeplan_start": (start, {}),
            "eintrag1_foxcar_vorklima": (z.vk_status, {"abfahrt": None if z.vk_abfahrt in ("unknown", "unavailable", "") else z.vk_abfahrt,
                                                       "fenster": z.vk_fenster == "on"}),
            "eintrag1_foxcar_nachladen": (nk, {"ziel": None if nz is None else int(round(nz))})}


def vergleich(st, bz, lauf):
    fox, soll, n = st.welt.gerufen, bz.erwartet, lauf["n"]
    if len(fox) != len(soll) or any(fox[i]["dienst"] != soll[i] for i in range(n, len(fox))):
        i = next(i for i in range(n, max(len(fox), len(soll)) + 1) if i >= len(fox) or i >= len(soll) or fox[i]["dienst"] != soll[i])
        return f"Aufruf {i}: FOXhome {[g['dienst'] for g in fox[i:i + 2]]} Bezug {soll[i:i + 2]}"
    lauf["n"] = len(fox)
    e = st.eigen
    if e.z != bz.z:
        return f"Zustand des Kerns: {unterschied(e.z, bz.z)}"
    if (e.nicht_gerufen, e.ausnahmen) != (bz.ausgelassen, 0):
        return f"Zaehler (nicht gerufen, Ausnahmen): {(e.nicht_gerufen, e.ausnahmen, e.fehler)} gegen {(bz.ausgelassen, 0)}"
    for eid in WELT_VERGLEICH:
        a, b = st.hass.states.get(eid), bz.welt.get(eid)
        if (a.state, a.last_changed) != (b.state, b.last_changed):
            return f"Welt {eid}: {(a.state, a.last_changed)} gegen {(b.state, b.last_changed)}"
    if st.geladen and st.fe is not None and st.fe.bereit:
        # seit Stufe 5c2b FOXhomes eigener Stand der Einstellungen (Text, letzter Wechsel, von Hand, Herkunft; Speicher) statt HAs Helfern
        gesp5 = A.SPEICHER.get(SPEICHER_5C) or {}
        for k, soll5 in bz.e5c.items():
            w = st.fe.geliefert(k)
            ist5 = [w.zustand, w.geaendert, st.fe.von_hand(k), st.fe.herkunft.get(k)]
            if ist5 != soll5:
                return f"Einstellung {k}: {ist5} gegen {soll5}"
            ist5 = [text_5c((gesp5.get("werte") or {}).get(k)), (gesp5.get("geaendert") or {}).get(k)]
            if ist5 != soll5[:2]:
                return f"Speicher der Einstellung {k}: {ist5} gegen {soll5[:2]}"
    if st.geladen and e.bereit:
        gesp = A.SPEICHER.get(SPEICHER) or {}
        merker = {f: getattr(bz.z, f) for f in MERKER_FELDER}
        if gesp.get("merker") != merker or gesp.get("ladeziel") != bz.z.ladeziel or gesp.get("uebernommen") is not True:
            return f"Speicher: {gesp} gegen {merker}, {bz.z.ladeziel}"
        soll = sensor_soll(bz.z)
        for s in st.sensoren:
            wert_soll, attr_soll = soll[s._attr_unique_id]
            if s.native_value != wert_soll or (attr_soll is not None and s.extra_state_attributes != attr_soll):
                return f"Sensor {s._attr_name}: {(s.native_value, s.extra_state_attributes)} gegen {(wert_soll, attr_soll)}"
            zuletzt = st.schriebe[s._attr_unique_id][-1:]
            jetzt = (s.native_value, json.dumps(s.extra_state_attributes, sort_keys=True, default=str))
            if zuletzt != [jetzt]:
                return f"Sensor {s._attr_name} meldete sich nicht: zuletzt geschrieben {zuletzt}, jetzt {jetzt}"
    return None


# --------------------------------------------------------------------------------------------------------------
# Teil A: zufaellige Tage, FOXhome uebernommen gegen den Kern allein
# --------------------------------------------------------------------------------------------------------------
AKTIONEN = ((AKTION + "SOFORT", 35), (AKTION + "ABFAHRT", 40), (AKTION + "NICHT", 25))


def gewichtet(r, paare):
    x = r.uniform(0, sum(g for _w, g in paare))
    for w, g in paare:
        x -= g
        if x <= 0:
            return w
    return paare[-1][0]


def szenario(saat, tage):
    """Der Plan: (Zeit, Nr, Art, Daten...), nach Zeit. Arten mit Absicht (Laden, Box folgt, von Hand) entscheiden erst beim Anwenden.
    Seit Stufe 5c2b setzt FOXcar die Einstellungen in FOXhome (einstellung, knopf; bis dahin HAs Helfer, setzen), mit denselben Zuegen des
    Zufalls; HAs alte Helfer aendern sich mit einem eigenen Zufall (RAUSCHEN), so bleibt der Plan sonst derselbe."""
    r = random.Random(saat)
    rr = random.Random(saat * 7919 + 1)
    p = []

    def plus(t, *e):
        p.append((float(int(t)), len(p)) + e)

    def stecken(an, ab):
        """Angesteckt von an bis ab: Frage, Knoepfe, Wahl, Laden, Aussetzer, Eingriffe; danach der Merkzettel seit der Ladung (2)."""
        plus(an - 300, "soc_fahrt", round(r.uniform(3, 30), 1))
        plus(an, "setzen", STATUS, "Bereit", False)
        plus(an + 2, "setzen", TRANSAKTION, str(r.randint(100, 999)), False)
        plus(an + 4, "setzen", SCHALTER, "off", False)
        if r.random() < 0.15:  # eine der 3 Automationen an, genau wenn der Kern ruft (Frage, Wahl, Knopf; seit Stufe 2d ohne Riegel)
            eid = r.choice(DREI)
            plus(an - r.randint(5, 120), "setzen", eid, "on", False)
            plus(an + r.randint(60, 1800), "setzen", eid, "off", False)
        if r.random() < 0.8:
            plus(an + r.randint(5, 900), "aktion", gewichtet(r, AKTIONEN))
        if r.random() < 0.15:
            plus(an + r.randint(900, 5400), "aktion", gewichtet(r, AKTIONEN))
        if r.random() < 0.3:  # seit Stufe 5c2b an FOXhomes Lademodus (bis dahin an HAs Helfer)
            plus(an + r.randint(300, 7200), "einstellung", "lademodus", r.choice(["sofort", "abfahrt", "nicht", "offen"]),
                 r.random() < 0.8)
        for x in range(int(an) + 60, int(ab) - 30, 300):
            plus(x, "soc_tick", round(r.uniform(0.3, 1.6), 1))
        for x in range(int(an) + 30, int(ab) - 30, 120):
            plus(x, "box_folgt")
        if r.random() < 0.25 and ab - an > 3600:
            a = r.uniform(an + 600, ab - 2400)
            plus(a, "setzen", STATUS, "Nicht verfuegbar", False)
            plus(a + 1, "setzen", SCHALTER, "unavailable", False)
            d = r.choice([45, 300, 1500, 2100])
            plus(a + d, "setzen", STATUS, "Bereit", False)
            plus(a + d + 1, "setzen", SCHALTER, r.choice(["off", "off", "on"]), False)
        if r.random() < 0.3:
            plus(r.uniform(an + 60, ab - 60), "schalter_hand")
        if r.random() < 0.25:
            plus(r.uniform(an + 60, ab - 60), "leistung_hand", r.choice(["11000.0", "7360.0", "4140.0", "6210.0"]))
        if r.random() < 0.25:
            plus(r.uniform(an + 60, ab - 60), "knopf")
        plus(ab, "setzen", STATUS, "Frei", False)
        plus(ab + 1, "setzen", SCHALTER, "unavailable", False)
        plus(ab + 2, "setzen", TRANSAKTION, "0", False)
        plus(ab + 3, "seit_neu")

    for tag in range(tage):
        abend = lokal(tag, 19, 0) + r.randint(0, 3 * 3600)
        abfahrt = None
        if r.random() < 0.8:
            h, mi = r.randint(5, 8), r.choice(range(0, 60, 5))
            an1 = r.random() < 0.75
            plus(abend, "einstellung", "vk1_zeit", f"{h:02d}:{mi:02d}:00", True)
            plus(abend + 5, "einstellung", "vk1_tage", r.choice(["", "", "12345", "1234567", "67", "3"]), True)
            plus(abend + 10, "einstellung", "vk1_an", an1, True)
            abfahrt = lokal(tag + 1, h, mi) if an1 else None
            if abfahrt and r.random() < 0.2:  # eine an um den Beginn der Vorklimatisierung (6,2 kW, Box frei; seit 2d ohne Riegel)
                eid = r.choice(DREI)
                plus(abfahrt - r.randint(20, 40) * 60, "setzen", eid, "on", False)
                plus(abfahrt + r.randint(-10, 20) * 60, "setzen", eid, "off", False)
        if r.random() < 0.4:
            h, mi = r.randint(5, 9), r.choice(range(0, 60, 5))
            plus(abend + 30, "einstellung", "vk2_zeit", f"{h:02d}:{mi:02d}:00", True)
            plus(abend + 35, "einstellung", "vk2_tage", r.choice(["", "", "", "67", "12345"]), True)
            plus(abend + 40, "einstellung", "vk2_an", r.random() < 0.7, True)
        if r.random() < 0.2:  # FOXhomes Vorlauf nimmt 15 bis 120 min (bis Stufe 5c2b am Helfer auch 10)
            plus(abend + 60, "einstellung", "vorlauf", r.choice([15.0, 17.0, 25.0, 40.0]), True)
        if r.random() < 0.35:
            plus(lokal(tag, 15, 0) + r.randint(0, 20 * 3600), "setzen", AUTO_ZIEL, r.choice(["80", "90", "100", "70", "50", "45",
                                                                                           "unavailable"]), False)
        if r.random() < 0.85:
            an = lokal(tag, 17, 30) + r.randint(0, 5 * 3600)
            ab = abfahrt + r.randint(-20, 25) * 60 if abfahrt else lokal(tag + 1, 6, 30) + r.randint(0, 9000)
            stecken(an, ab)
        if r.random() < 0.3:
            an = lokal(tag + 1, 12, 0) + r.randint(0, 7200)
            stecken(an, an + r.randint(1800, 9000))
        for _ in range(3):
            plus(lokal(tag, 15, 0) + r.randint(0, 20 * 3600), "attribute", r.choice([STATUS, AUTO_ZIEL, VK1, VORLAUF, LEISTUNG, KNOPF]))
        for _ in range(2):
            eid = r.choice([SOC_HA, PUNKTE_HA, SEIT_HA, EVVC_ZIEL])
            neu = {SOC_HA: str(round(r.uniform(20, 90), 1)), PUNKTE_HA: r.choice(["0.9", "1.3"]), EVVC_ZIEL: r.choice(["60.0", "85.0"]),
                   SEIT_HA: SEIT_ALT.replace("70.0", str(r.randint(40, 95)) + ".0")}[eid]
            plus(lokal(tag, 15, 0) + r.randint(0, 20 * 3600), "setzen", eid, neu, False)
        if r.random() < 0.2:
            plus(lokal(tag, 15, 0) + r.randint(0, 20 * 3600), "punkte", r.choice(["1.05", "1.121", "1.2"]))
        if r.random() < 0.05:
            plus(lokal(tag, 15, 0) + r.randint(0, 20 * 3600), "einstellung", "akku_netto", r.choice([75.0, 77.0]), True)
        if r.random() < 0.1:
            plus(lokal(tag, 15, 0) + r.randint(0, 20 * 3600), "knopf")
        if r.random() < 0.2:
            a = lokal(tag, 18, 0) + r.randint(0, 14 * 3600)
            eid = r.choice(DREI)
            plus(a, "setzen", eid, "on", False)
            plus(a + r.randint(600, 5400), "setzen", eid, "off", False)
        if r.random() < 0.35:
            plus(lokal(tag, 18, 0) + r.randint(0, 16 * 3600), "neustart", r.randint(20, 150))
        if r.random() < 0.25:
            plus(lokal(tag, 18, 0) + r.randint(0, 16 * 3600), "neuladen")
        for _ in range(4):  # seit Stufe 5c2b: HAs alte Helfer aendern sich (auch von Hand); 3a liest und schreibt keinen von ihnen
            eid = rr.choice(tuple(RAUSCHEN))
            plus(lokal(tag, 15, 0) + rr.randint(0, 20 * 3600), "setzen", eid, rr.choice(RAUSCHEN[eid]), rr.random() < 0.5)
    p.sort()
    return p


def anwenden(st, bz, t, art, d):
    """Eine Eingabe auf beide Welten (FOXhome sieht sie als Ereignis von HA, der Bezug als Ereignis des Kerns); False: nichts geschehen."""
    w = st.hass.states
    if art == "setzen":
        eid, zustand, hand = d
        alt = w.get(eid)
        if alt is not None and alt.state == zustand:
            return False
        z = st.setzen(eid, zustand, t, hand)
        bz.zustand(eid, kopie(z), t)
    elif art == "attribute":
        z = st.nur_attribute(d[0], t)
        bz.zustand(d[0], kopie(z), t)
    elif art == "aktion":
        st.aktion(d[0], t)
        bz.aktion(d[0], t)
    elif art in ("soc_fahrt", "soc_tick"):
        soc = float(st.e1.werte["geschaetzt"].zustand)
        if art == "soc_tick" and (w.get(SCHALTER).state != "on" or w.get(STATUS).state != "Laedt"):
            return False
        neu = min(100.0, round(soc + d[0], 1)) if art == "soc_tick" else max(5.0, round(soc - d[0], 1))
        if neu == soc:
            return False
        st.e1_setzen("geschaetzt", str(neu), t)
        bz.e1_setzen("geschaetzt", str(neu), t)
    elif art == "punkte":
        st.e1_setzen("punkte_je_kwh", d[0], t)
        bz.e1_setzen("punkte_je_kwh", d[0], t)
    elif art == "seit_neu":
        text = json.dumps({"ab": datetime.fromtimestamp(t, ZONE).isoformat(timespec="seconds"),
                           "s": float(st.e1.werte["geschaetzt"].zustand), "km": 0, "kwh": 0.0, "n": 0}, separators=(",", ":"))
        st.seit_setzen(text, t)
        bz.seit_setzen(text, t)
    elif art == "box_folgt":
        status = w.get(STATUS).state
        if status not in ("Bereit", "Laedt", "Fahrzeug pausiert"):
            return False
        ziel = L.zahl(w.get(AUTO_ZIEL).state)
        ziel = ziel if ziel is not None and 50 <= ziel <= 100 else 100.0
        soc = float(st.e1.werte["geschaetzt"].zustand)
        neu = ("Laedt" if soc < ziel - 0.5 else "Fahrzeug pausiert") if w.get(SCHALTER).state == "on" else "Bereit"
        return anwenden(st, bz, t, "setzen", (STATUS, neu, False))
    elif art == "schalter_hand":
        s = w.get(SCHALTER).state
        return s in ("on", "off") and anwenden(st, bz, t, "setzen", (SCHALTER, "off" if s == "on" else "on", True))
    elif art == "leistung_hand":
        return w.get(LEISTUNG).state != "unavailable" and anwenden(st, bz, t, "setzen", (LEISTUNG, d[0], True))
    elif art == "einstellung":
        # seit Stufe 5c2b setzt FOXcar (Handy, Wand) die Einstellungen in FOXhome (bis dahin HAs Helfer); steht HA, setzt sie keiner
        if not st.geladen:
            return False
        k, w5, hand = d
        st.einstellen(k, w5, t, hand)
        return bz.einstellung(k, text_5c(w5), t, hand)
    elif art == "knopf":
        # seit Stufe 5c2b drueckt ein Mensch den Knopf Nachladen an FOXcar: die Zeit des Drucks (bis dahin HAs input_button)
        if not st.geladen:
            return False
        text = dt(t).isoformat()
        if text == bz.e5c["nachladen_knopf"][0]:
            text = dt(t + 1e-6).isoformat()
        st.druecken(t)
        return bz.einstellung("nachladen_knopf", text, t, True)
    return True


def vorlaufen(st, bz, bis, lauf):
    """Volle Minuten und faellige Zeiten bis `bis`, fuer beide in derselben Reihenfolge; nach jedem der Vergleich."""
    while True:
        tick = lauf["tick"]
        wf = st.wecker_zeit() if st.geladen else None
        wb = L.naechster_termin(bz.z) if bz.bereit and bz.z is not None else None
        t = min(x for x in (tick, wf, wb) if x is not None)
        if t > bis:
            return None
        st.uhr[0] = t
        if wf is not None and wf <= t:
            st.wecken(t)
            lauf["termine"] += 1
        if wb is not None and wb <= t:
            bz.zeit(t)
        if tick <= t:
            if st.geladen:
                st.minute(t)
            bz.minute(t)
            lauf["tick"] = tick + 60.0
            lauf["takte"] += 1
        fehler = vergleich(st, bz, lauf)
        if fehler:
            return f"{fehler} (bei {datetime.fromtimestamp(t, ZONE):%d.%m. %H:%M:%S}, Takt oder Termin)"


def neu_starten(st, bz, t, mitten):
    st.uhr[0] = t
    st.hass.state = "running" if mitten else "starting"
    st.einrichten()
    st.starten()
    st.hass.state = "running"
    bz.start(t, anhaengen=mitten)


def teil_a(saat, tage, rueckfall=80, ladeziel_ha="80"):
    zustaende, e1_werte, seit = grundwelt(ladeziel_ha=ladeziel_ha)
    st = Pruefstand(zustaende, e1_werte, seit, rueckfall=rueckfall)
    bz = Bezug(zustaende, e1_werte, seit, rueckfall=rueckfall)
    lauf = {"tick": (int(START_T) // 60 + 1) * 60 + 0.25, "takte": 0, "termine": 0, "eingaben": 0, "neustarts": 0, "neuladen": 0, "n": 0}
    st.uhr[0] = START_T
    st.starten()
    bz.start(START_T)
    fehler = vergleich(st, bz, lauf)
    ausfall_bis = None
    plan = szenario(saat, tage)
    for x in plan:
        if fehler:
            break
        tp, art, d = x[0], x[2], x[3:]
        if ausfall_bis is not None and tp >= ausfall_bis:
            fehler = vorlaufen(st, bz, ausfall_bis, lauf)
            if fehler:
                break
            neu_starten(st, bz, ausfall_bis, mitten=False)
            ausfall_bis = None
            fehler = vergleich(st, bz, lauf)
            if fehler:
                break
        fehler = vorlaufen(st, bz, tp, lauf)
        if fehler:
            break
        st.uhr[0] = tp
        wo = f"{art} {d} um {datetime.fromtimestamp(tp, ZONE):%d.%m. %H:%M:%S}"
        if art in ("neustart", "neuladen") and ausfall_bis is not None:
            continue
        if art == "neustart":
            st.hass.bus.feuern(HALT, A.Ereignis({}, tp))
            bz.stopp(tp)
            st.entladen()
            ausfall_bis = tp + d[0]
            lauf["neustarts"] += 1
        elif art == "neuladen":
            st.entladen()
            neu_starten(st, bz, tp, mitten=True)
            lauf["neuladen"] += 1
        elif anwenden(st, bz, tp, art, d):  # steht HA (ausfall_bis), aendert sich nur die Welt: niemand hoert zu
            lauf["eingaben"] += 1
        fehler = vergleich(st, bz, lauf)
        if fehler:
            fehler = f"{fehler} (nach {wo})"
    if not fehler:
        ende = plan[-1][0] + 3600
        if ausfall_bis is not None:
            fehler = vorlaufen(st, bz, ausfall_bis, lauf)
            if not fehler:
                neu_starten(st, bz, ausfall_bis, mitten=False)
                fehler = vergleich(st, bz, lauf)
        fehler = fehler or vorlaufen(st, bz, ende, lauf)
    if st.geladen:
        st.h18_pruefen()
    return st, bz, lauf, fehler


def art_des_aufrufs(dienst):
    domain, name, daten = dienst
    if domain == "box":
        return ("Box an" if daten["wert"] else "Box aus") if name == "laden" else f"Box Sollwert {daten['wert']}"
    if domain == "5c":
        return f"5c {name}"  # seit Stufe 5c1 Lademodus und Abfahrt aus in FOXhomes Einstellungen (bis 5c2b ohne sie an HAs Helfer)
    if (domain, name) == HANDY:
        if daten.get("message") == "clear_notification":
            return "Frage weg"
        return "Frage" if "actions" in daten.get("data", {}) else "Bestaetigung"
    return f"{domain}.{name} {daten.get('entity_id', '').split('.')[-1]}" + (f" {daten['value']}" if domain == "number" else "")


SAATEN = [int(x) for x in os.environ.get("UL_SAATEN", "11,12,13,14").split(",")]
TAGE = int(os.environ.get("UL_TAGE", "5"))
abdeckung = {}
zusammen = {"neustarts": 0, "neuladen": 0, "mit_automation_an": 0, "eingaben": 0, "termine": 0}
for i, saat in enumerate(SAATEN):
    # die dritte Saat beginnt ohne HAs Ladeziel (unknown) und mit Rueckfall-Ziel 70 aus der Einstellung
    st, bz, lauf, fehler = teil_a(saat, TAGE, rueckfall=70 if i == 2 else 80, ladeziel_ha="unknown" if i == 2 else "80")
    for g in st.welt.gerufen:
        abdeckung[art_des_aufrufs(g["dienst"])] = abdeckung.get(art_des_aufrufs(g["dienst"]), 0) + 1
    for k in ("neustarts", "neuladen", "eingaben", "termine"):
        zusammen[k] += lauf[k]
    zusammen["mit_automation_an"] += bz.mit_automation_an
    check(f"UL01 Saat {saat} ({TAGE} Tage, {lauf['eingaben']} Eingaben, {lauf['takte']} Minuten, {lauf['termine']} Termine, "
          f"{lauf['neustarts']} Neustarts, {lauf['neuladen']}-mal neu geladen, {len(st.welt.gerufen)} Aufrufe): FOXhome uebernommen ruft "
          "ueber den Ausfuehrer genau, was der Kern ruft, und steht danach wie er (Kern, HA, Zaehler, Speicher, Sensoren)",
          fehler is None and len(st.welt.gerufen) > 20, fehler or len(st.welt.gerufen))
    ueber_ha = [g for g in st.welt.gerufen if not g.get("box") and not g.get("einst")]
    an_box = [g for g in st.welt.gerufen if g.get("box")]
    einst = [g for g in st.welt.gerufen if g.get("einst")]
    kontexte = [g["kontext"] for g in ueber_ha]
    check(f"UL02 Saat {saat}: jeder Aufruf ueber den Ausfuehrer mit eigenem Kontext (neu, ohne Mensch) und blocking, seit Stufe 5c2b nur "
          "noch ans Handy (bis dahin auch an HAs Helfer); kein Ereignis, kein anderer Dienst, keiner an einen alten Helfer; die Befehle "
          "an die Box nur an FOXhomes Box (seit Stufe 2d, Schritt 4 nie an FOXcores FOXwallbox), keiner abgelehnt; Lademodus und Abfahrt "
          "aus nur in FOXhomes Einstellungen, als eigener Schritt (nicht von Hand)",
          all(isinstance(k, A.Context) and k.user_id is None for k in kontexte) and len({k.id for k in kontexte}) == len(kontexte)
          and all(g["blocking"] is True for g in ueber_ha) and not st.hass.bus.gefeuert
          and all(g["dienst"][:2] == HANDY for g in ueber_ha)
          and not [g for g in st.welt.gerufen if g["dienst"][2].get("entity_id") in HELFER_ALT + (SCHALTER, LEISTUNG)]
          and len(st.box.bedient) == len(an_box) > 0 and st.eigen.box_abgelehnt == 0
          and all(g["eigen"] is True and g["hand"] is False and g["dienst"][1] in ("lademodus", "vk1_an", "vk2_an") for g in einst),
          [(g["dienst"][:2], g["kontext"]) for g in st.welt.gerufen[:3]])
    check(f"UL03 Saat {saat}: die vier FOXcar-Entitaeten schreiben nur, wenn sich Wert oder Attribut aendern (H18)", not st.h18, st.h18[:3])
# bis Stufe 5c2b gingen Lademodus und die einmaligen Abfahrten aus an HAs Helfer (input_select.select_option, input_boolean.turn_off)
SOLL_ARTEN = {"Frage", "Bestaetigung", "Frage weg", "5c lademodus", "Box an", "Box aus", "Box Sollwert 6210", "5c vk1_an", "5c vk2_an"}
check("UL04 Teil A trifft jede Art von Aufruf (Frage, Bestaetigung, Frage weg, Lademodus in FOXhomes Einstellung, Box an und aus, 6,2 kW "
      "und zurueck, beide einmaligen Abfahrten aus in FOXhomes Einstellungen), dazu Aufrufe bei einer der 3 Automationen an (seit Stufe "
      "2d ohne Riegel), Neustarts, Neuladen und Termine",
      SOLL_ARTEN <= set(abdeckung) and any(k.startswith("Box Sollwert") and not k.endswith(" 6210") for k in abdeckung)
      and zusammen["mit_automation_an"] > 0 and zusammen["neustarts"] > 0 and zusammen["neuladen"] > 0 and zusammen["termine"] > 20,
      (sorted(abdeckung.items()), zusammen))

# --------------------------------------------------------------------------------------------------------------
# Teil B
# --------------------------------------------------------------------------------------------------------------
T0 = START_T


def stand(aenderungen=None, ladeziel_ha="80", soc="61.3", **schluessel):
    zustaende, e1_werte, seit = grundwelt(ladeziel_ha=ladeziel_ha, aenderungen=aenderungen, soc=soc)
    return Pruefstand(zustaende, e1_werte, seit, **schluessel)


ANGESTECKT = {STATUS: "Bereit", SCHALTER: "off", TRANSAKTION: "5"}

# UL10-UL19 Anmeldung und Start (HAs alte Helfer der 3 Merker stehen hier anders als die Vorgaben)
st = stand({LADEFRAGE: "on", MERKER_VK: "1765090000;80", LEISTUNG_VORHER: "4140.0"})
e = st.eigen
hoert, hoert_lm = set(), set()
for ids, aktion in A.ZUSTANDSHOERER:
    if getattr(aktion, "__self__", None) is e:
        (hoert_lm if aktion.__name__ == "_lademodus" else hoert).update(ids)
alte = sorted(set(HELFER_ALT) & {eid for ids, _aktion in A.ZUSTANDSHOERER for eid in ids})
check("UL10 3a hoert bei HA auf die Quellen ohne die gebundenen (Ladestand bei 1, seit Stufe 5c1 die Einstellungen bei 5c) und ohne "
      "FOXevvcs Ziel: Status, Schalter, Sollwert und Transaktion der Box und das Ziel im Auto; seit Stufe 5c2b hoert in FOXhome keiner auf "
      "einen alten Helfer des Autos (bis dahin 3a auf die Helfer der Einstellungen und, mit eigenem Hoerer, auf den Lademodus); nicht auf "
      "die 3 Merker, die 7 Vorlagen und die Automationen",
      hoert == {STATUS, SCHALTER, LEISTUNG, TRANSAKTION, AUTO_ZIEL} and hoert_lm == set() and alte == []
      and not hasattr(LE.EigenesLaden, "_lademodus"), (sorted(hoert), sorted(hoert_lm), alte))
typen = sorted(a for a, f in st.hass.bus.hoerer if getattr(f, "__self__", None) is e)
check("UL11 auf dem Bus: die Knoepfe im Push und das Anhalten von HA (kein call_service: der Vergleich ruht; seit 16.12.2026 keine "
      "Ausloesungen der Automationen mehr, die seit Stufe 5c2b niemand las); die volle Minute (Sekunde 0) und ein Start",
      typen == sorted(["mobile_app_notification_action", HALT])
      and [s for f, s in A.MINUTEN if getattr(f, "__self__", None) is e] == [0]
      and sum(1 for f in A.STARTS if getattr(f, "__self__", None) is e) == 1, typen)
check("UL12 die Quellenweiche bindet Ladestand und Punkte je kWh an Baustein 1, den Merkzettel seit der Ladung an 2 (Erzeuger2), seit "
      "Stufe 5c1 Lademodus, Abfahrten, Vorlauf, Akku netto und den Knopf Nachladen an die Einstellungen des Autos (5c)",
      e.gebunden == {**GEBUNDEN, **GEBUNDEN_5C}, e.gebunden)
check("UL13 vor dem Start: nicht bereit, kein Zustand, die vier Sensoren ohne Wert", not e.bereit and e.z is None
      and all(s.native_value is None and s.extra_state_attributes == {} for s in st.sensoren))
st.starten()
gesp = A.SPEICHER.get(SPEICHER) or {}
check("UL14 erster Start nach dem Einschalten: die Merker aus den Vorgaben (seit Stufe 5c2b; bis dahin aus HAs Helfern, hier andere), "
      "das Ladeziel aus HAs Vorlage, sofort im eigenen Speicher (uebernommen, seit, Quelle des Ladeziels)",
      e.bereit and e.merker_von == "vorgabe" and e.anfang == "start"
      and gesp.get("uebernommen") is True and gesp.get("seit") == S1.iso(T0) and gesp.get("merker") == MERKER_VORGABE
      and (e.z.ladefrage, e.z.vk_merker, e.z.leistung_vorher) == ("off", "", None)
      and gesp.get("ladeziel") == "80" and gesp.get("ladeziel_quelle") == "Auto" and st.dienste() == [], gesp)
wecker = [w for w in A.WECKER if w[2] and getattr(w[1], "__self__", None) is e]
check("UL15 die Vorklimatisierung wartet nach dem Start von HA 2 min (Lauf neustart, Wecker)",
      e.z.vk_lauf is not None and e.z.vk_lauf.ausloeser.id == "neustart" and len(wecker) == 1
      and abs(wecker[0][0].timestamp() - (T0 + 120)) < 1e-3, (e.z.vk_lauf, [w[0] for w in wecker]))

SPEICHER_ALT = {SPEICHER: {"uebernommen": True, "seit": "2026-12-01T00:00:00+00:00", "merker": {"ladefrage": "off", "vk_merker": "hand",
                                                                                                "leistung_vorher": 7360.0},
                           "ladeziel": "85", "ladeziel_quelle": "letzter Wert"}}
st = stand({LADEFRAGE: "on", LEISTUNG_VORHER: "4140.0", AUTO_ZIEL: "unavailable"}, ladeziel_ha="90", speicher=SPEICHER_ALT)
st.starten()
e = st.eigen
check("UL16 danach nur der eigene Speicher (HAs Helfer und Vorlage, hier andere, zaehlen nicht mehr); seit bleibt",
      e.merker_von == "speicher" and (e.z.ladefrage, e.z.vk_merker, e.z.leistung_vorher, e.z.ladeziel) == ("off", "hand", 7360.0, "85")
      and e.seit == "2026-12-01T00:00:00+00:00" and e.z.vk_status == "von_hand" and e.ladeziel_quelle == "letzter Wert",
      (e.merker_von, e.z.ladefrage, e.z.vk_merker, e.z.leistung_vorher, e.z.ladeziel, e.seit))

# bis Stufe 5c2b nahm jeder Start den Lademodus aus HAs Helfer (FOXcar waehlte dort), mit Zeit und 'von Hand' (user_id) der letzten
# Wahl. Seitdem steht der Helfer hier anders, zuletzt von Hand gewaehlt
lademodus_start = {}
for fall in ("Speicher", "von Hand", "ohne Einstellungen"):
    st = stand(einst={"lademodus": "abfahrt"}, einst_zeiten={"lademodus": T0 - 600}, mit_5c=fall != "ohne Einstellungen")
    am_helfer = A.Zustand("sofort", geaendert=T0 - 60, kontext="wahl_am_helfer")
    am_helfer.context.user_id = NUTZER
    st.hass.states.werte[LADEMODUS] = am_helfer
    if fall == "von Hand":
        st.einstellen("lademodus", "nicht", T0 - 30, hand=True)  # FOXcar, bevor 3a beginnt
        st.uhr[0] = T0
    st.starten()
    lademodus_start[fall] = (st.eigen.z.lademodus, st.eigen.z.lademodus_seit, st.eigen.z.lademodus_hand)
check("UL16b den Lademodus nimmt jeder Start aus FOXhomes Einstellung (seit Stufe 5c1; FOXcar waehlt dort), mit Zeit und 'von Hand' des "
      "letzten Wechsels (aus dem Speicher nicht von Hand); seit 5c2b nie aus HAs Helfer (bis dahin mit user_id): ohne die Einstellungen "
      "offen",
      lademodus_start == {"Speicher": ("abfahrt", T0 - 600, False), "von Hand": ("nicht", T0 - 30, True),
                          "ohne Einstellungen": ("offen", 0.0, False)}, lademodus_start)
st = stand(speicher_5c=False)
st.starten()
q = st.eigen.quellen(T0)
ROLLEN_5C = ("vorlauf", "akku_netto", "vk1_an", "vk1_zeit", "vk1_tage", "vk2_an", "vk2_zeit", "vk2_tage", "knopf")
vorgaben = tuple(getattr(q, rolle).zustand for rolle in ROLLEN_5C)
gesp5 = (A.SPEICHER.get(SPEICHER_5C) or {}).get("werte") or {}
check("UL16c seit Stufe 5c2b: ohne Speicher beginnen die Einstellungen des Autos mit FOXhomes Vorgaben (Vorlauf 30 min, Akku netto "
      "77 kWh, beide Abfahrten aus um 07:00, Knopf nie gedrueckt, Lademodus offen; letzter Wechsel der Start) und schreiben sie in ihren "
      "Speicher; 3a liest sie, nicht HAs alte Helfer (hier andere; bis dahin nahm der erste Start ohne Speicher einmal deren Werte), und "
      "schreibt keinen Helfer",
      vorgaben == ("30.0", "77.0", "off", "07:00:00", "", "off", "07:00:00", "", "unknown")
      and all(getattr(q, rolle).geaendert == T0 for rolle in ROLLEN_5C)
      and (st.eigen.z.lademodus, st.eigen.z.lademodus_seit, st.eigen.z.lademodus_hand) == ("offen", T0, False)
      and set(st.fe.herkunft.values()) == {"vorgabe"} and (gesp5.get("vorlauf"), gesp5.get("lademodus")) == (30.0, "offen")
      and st.dienste() == [] and all(st.hass.states.get(eid).state == HELFER_GRUND[eid] for eid in HELFER_ALT),
      (vorgaben, st.fe.herkunft, gesp5))

# die Vorklimatisierung beim Start: Fenster offen (Abfahrt 06:10, Vorlauf 17 min), angesteckt, Box aus
T6 = lokal(1, 6, 0, 7)
# bis Stufe 5c2b oeffnete HAs Helfer Vorklima 1 das Fenster (FENSTER: angesteckt und VK1 an); seitdem FOXhomes Einstellung (FENSTER_5C)
FENSTER, FENSTER_5C = dict(ANGESTECKT), {"vk1_an": True}
st = stand(FENSTER, einst=FENSTER_5C)
st.uhr[0] = T6
st.starten()
e = st.eigen
fenster_start = e.z.vk_fenster
st.vorlaufen(T6, T6 + 119)
vorher = list(st.dienste())
st.vorlaufen(T6 + 119, T6 + 121)
merker_ts = int(T6 + 120)
check("UL17 nach dem Start von HA wartet die Vorklimatisierung 2 min (bis dahin kein Aufruf), dann beginnt sie im offenen Fenster: 6,2 kW, "
      "Box frei (an FOXhomes Box); der Merker steht im eigenen Speicher, nicht in HA (kein alter Helfer aendert sich)",
      fenster_start == "on" and vorher == [] and st.dienste() == [("box", "leistung", {"wert": 6210}), ("box", "laden", {"wert": True})]
      and e.z.vk_merker == f"{merker_ts};80" and e.z.leistung_vorher == 11000.0
      and A.SPEICHER[SPEICHER]["merker"]["vk_merker"] == f"{merker_ts};80" and st.hass.states.get(MERKER_VK).state == ""
      and all(st.hass.states.get(eid).state == HELFER_GRUND[eid] for eid in HELFER_ALT)
      and st.hass.states.get(SCHALTER).state == "on" and st.hass.states.get(LEISTUNG).state == "6210.0", (vorher, st.dienste()))
st = stand(FENSTER, laeuft=True, einst=FENSTER_5C)
st.uhr[0] = T6
st.starten()
e = st.eigen
st.vorlaufen(T6, T6 + 300)
check("UL18 laedt FOXhome neu, waehrend HA laeuft, haengt der Kern sich an ohne den Start-Ausloeser: kein Lauf neustart, kein Aufruf "
      "nach 2 min", e.anfang == "angehaengt" and e.z.vk_lauf is None and not [x for x in e.z.termine if x.art == "vk_weiter"]
      and st.dienste() == [] and e.z.vk_fenster == "on", (e.anfang, e.z.vk_lauf, e.z.termine, st.dienste()))
st = stand(FENSTER, einst=FENSTER_5C)
st.uhr[0] = T6
st.starten()
e = st.eigen
st.vorlaufen(T6, T6 + 60)
wecker_vorher = st.wecker_zeit()
st.hass.bus.feuern(HALT, A.Ereignis({}, T6 + 61))
z_halt = e.z
wecker_nach_halt = st.wecker_zeit()
st.vorlaufen(T6 + 61, T6 + 400)
st.setzen(STATUS, "Frei", T6 + 401)
check("UL19 haelt HA an, enden die Laeufe (der Kern bekommt stopp: keine Termine, kein Lauf), kein Wecker mehr; danach kein Aufruf und "
      "kein Schritt", z_halt.termine == () and z_halt.vk_lauf is None and z_halt.bereit is False and e._entladen
      and wecker_vorher is not None and wecker_nach_halt is None and st.wecker_zeit() is None and st.dienste() == [] and e.z is z_halt,
      (z_halt.termine, z_halt.vk_lauf, wecker_vorher, wecker_nach_halt, st.dienste()))

# UL20-UL29: seit Stufe 2d der Gliederung (09.12.2026, Schritt 3) ohne Riegel. Bis dahin rief FOXhome nichts, solange eine der 3
# Automationen nicht aus war (nie zwei Schreiber; gezaehlt als blockiert, einmal gewarnt)
# seit Stufe 5c1 setzt 3a den Lademodus in FOXhomes Einstellung (Zeile ("5c", "lademodus"); bis 5c2b ohne sie an HAs Helfer)
st = stand()
st.starten()
e = st.eigen
st.hass.states.werte[VORKLIMA_A] = A.Zustand("on", geaendert=T0)
st.setzen(STATUS, "Bereit", T0 + 10)
an_1 = ([d[:2] for d in st.dienste()], e.z.ladefrage, len(warnungen("nicht aus")))
st.aktion(AKTION + "SOFORT", T0 + 20)
an_2 = ([d[:2] for d in st.dienste()[2:]], len(warnungen("nicht aus")), e.z.lademodus)
check("UL20 seit Stufe 2d: ist eine der 3 Automationen an, ruft FOXhome trotzdem (Frage und Lademodus beim Anstecken, nach dem Knopf "
      "Sofort Lademodus und Bestaetigung), ohne Warnung und ohne Zaehler blockiert",
      sorted(an_1[0]) == sorted([("5c", "lademodus"), HANDY]) and an_1[1:] == ("on", 0)
      and sorted(an_2[0]) == sorted([("5c", "lademodus"), HANDY]) and an_2[1:] == (0, "sofort")
      and not hasattr(e, "blockiert") and "blockiert" not in e.anzeige(), (an_1, an_2))
st.hass.states.werte[VORKLIMA_A] = A.Zustand("off", geaendert=T0 + 25)
st.aktion(AKTION + "NICHT", T0 + 30)
frei = [d[:2] for d in st.dienste()[4:]]
st.hass.states.werte[VORKLIMA_A] = A.Zustand("on", geaendert=T0 + 35)
st.aktion(AKTION + "SOFORT", T0 + 40)
wieder = [d[:2] for d in st.dienste()[6:]]
check("UL21 seit Stufe 2d: mit allen 3 aus geht es ueber den Ausfuehrer wie mit einer an, danach mit einer an wieder, nie eine Warnung",
      frei == [("5c", "lademodus"), HANDY] and wieder == [("5c", "lademodus"), HANDY]
      and warnungen("nicht aus") == [], (frei, wieder, warnungen("nicht aus")))
del st.hass.states.werte[LADEPLAN_A]
st.hass.states.werte[VORKLIMA_A] = A.Zustand("off", geaendert=T0 + 45)
st.aktion(AKTION + "NICHT", T0 + 50)
fehlt = len(st.dienste())
st.hass.states.werte[LADEPLAN_A] = A.Zustand("unavailable", geaendert=T0 + 52)
st.aktion(AKTION + "SOFORT", T0 + 53)
check("UL22 seit Stufe 2d: auch eine Automation ohne Zustand, die die Registry noch kennt, oder eine nicht verfuegbare haelt FOXhome "
      "nicht auf", fehlt == 10 and len(st.dienste()) == 12, (fehlt, st.dienste()[8:]))
st.hass.states.werte[LADEPLAN_A] = A.Zustand("off", geaendert=T0 + 55)
st.hass.states.werte[PAUSE_A] = A.Zustand("on", geaendert=T0 + 55)
st.aktion(AKTION + "SOFORT", T0 + 60)
check("UL23 'Laden am Ladeziel pausieren' an: FOXhome ruft wie immer (nicht nachgebaut; gehoerte nie zum Riegel)",
      len(st.dienste()) == 14, st.dienste()[12:])
st.hass.states.werte[NACHLADEN_A] = A.Zustand("on", geaendert=T0 + 65)
st.aktion(AKTION + "NICHT", T0 + 70)
eigene = e.anzeige()
# 10.12.2026, Stufe 2d, Schritt 8: bis dahin zeigte der Sensor des Schattens Probleme und Angaben (gemeldet bei einer Aenderung, die
# Angaben nicht im Recorder); seitdem gibt es ihn nicht mehr, geprueft wird am eigenen Laden
check("UL24 die eigenen Probleme mit einer der 3 an: keine (seit Stufe 2d ohne blockiert); die eigenen Angaben (Zaehler, Herkunft) ohne "
      "Rueckgabe (seit Stufe 2d, Schritt 5)", e.probleme() == 0 and "blockiert" not in eigene and eigene["merker_von"] == "vorgabe"
      and eigene["aufrufe"]["melden"] == 8 and "rueckgabe" not in eigene and eigene["bereit"] is True, (e.probleme(), eigene))
st = stand(ANGESTECKT)
st.starten()
e = st.eigen
st.welt.werfen = RuntimeError("Probe")
st.aktion(AKTION + "SOFORT", T0 + 10)
st.welt.werfen = None
geworfen = (len(st.dienste()), e.nicht_gerufen, dict(e.aufrufe))
st.hass.states.werte[LADEMODUS] = A.Zustand("unavailable", geaendert=T0 + 15)  # HAs alter Helfer: seit Stufe 5c2b ohne Belang
e.einstellungen = lambda: None  # FOXhomes Einstellungen fehlen
st.aktion(AKTION + "NICHT", T0 + 20)
check("UL25 wirft HA (der Aufruf ans Handy ueber den Ausfuehrer; der Befehl an die Box geht seit Stufe 2d, Schritt 4 an FOXhomes Box, die "
      "den Fehler selbst belegt; der Lademodus seit Stufe 5c1 im Prozess an FOXhomes Einstellung, bis 5c2b ueber den Ausfuehrer an HAs "
      "Helfer) oder fehlen die Einstellungen (der Lademodus seit 5c2b: nicht gesetzt, mit Fehler; bis dahin liess der Ausfuehrer ihn aus, "
      "wenn HAs Helfer nicht verfuegbar war), zaehlt das als 'nicht gerufen' (ein Problem); die Schlange des Teils laeuft weiter",
      geworfen == (3, 1, {"melden": 0, "lademodus": 1, "box": 1, "abfahrt_aus": 0}) and e.nicht_gerufen == 2 and e.aufrufe["melden"] == 1
      and e.aufrufe["lademodus"] == 1 and e.fehler == "ohne Einstellungen des Autos: setzen lademodus"
      and [x["ergebnis"] for x in e.letzte if x["art"] == "lademodus"] == ["gesetzt", "ohne Einstellungen"]
      and e.probleme() == 2 and e.ausnahmen == 0 and not any(e._laeuft.values()) and st.aus.ausgelassen == 0
      and st.hass.states.get(SCHALTER).state == "off" and e.box_abgelehnt == 0 and st.fe.werte["lademodus"] == "sofort"
      and st.dienste()[3:] == [HANDY + ({"title": S1.AUTO_NAME, "message": f"{S1.AUTO_NAME} lädt nicht.", "data": STILL},)],
      (geworfen, e.nicht_gerufen, e.aufrufe, e.fehler, e.probleme(), st.aus.ausgelassen, st.dienste()[3:]))
st = stand(ANGESTECKT, mit_5c=False)
st.starten()
e = st.eigen
st.aktion(AKTION + "SOFORT", T0 + 10)
check("UL25b ohne FOXhomes Einstellungen (nicht in der Quellenweiche) setzt 3a den Lademodus nirgends, seit Stufe 5c2b auch nicht an HAs "
      "Helfer (bis dahin ging der Aufruf dann ueber den Ausfuehrer dorthin): nicht gerufen, mit Fehler; der Kern rechnet mit seinem "
      "Lademodus weiter, Bestaetigung und Box wie immer",
      [d[:2] for d in st.dienste()] == [HANDY, ("box", "laden")] and e.nicht_gerufen == 1 and e.z.lademodus == "sofort"
      and e.fehler == "ohne Einstellungen des Autos: setzen lademodus" and e.aufrufe["lademodus"] == 0 and e.gebunden == GEBUNDEN
      and st.hass.states.get(LADEMODUS).state == HELFER_GRUND[LADEMODUS], (st.dienste(), e.nicht_gerufen, e.fehler, e.gebunden))

# UL25c (16.12.2026): was das Setzen in den Einstellungen zurueckgibt, zaehlt (bis dahin galt jeder Aufruf als gesetzt; Plan, Stufe 5c1:
# "prueft e.setzen nicht"). Ein gleicher Wert aendert nichts (setzen gibt False) und gilt wie in HA am Helfer als gesetzt; nimmt die
# Einstellung den Wert nicht (nicht bereit, entladen), ist der Aufruf nicht gerufen, mit Fehler.
st = stand(ANGESTECKT)
st.starten()
e = st.eigen
vorher = st.fe.werte["lademodus"]
anders = "nicht" if vorher != "nicht" else "sofort"


def lademodus_setzen(option, t):
    return L.Aufruf(t, "ladeplan", "setzen", "lademodus", json.dumps({"option": option}))


basis = (e.nicht_gerufen, dict(e.aufrufe), e.fehler, st.fe.werte["vk1_an"])
antworten = [e._an_die_einstellungen(L.Aufruf(T0 + 10, "vorklima", "aus", "vk1_an", "{}")),  # Abfahrt 1 ist schon aus (EINST_GRUND)
             e._an_die_einstellungen(lademodus_setzen(vorher, T0 + 11))]  # derselbe Lademodus
gleich = (e.nicht_gerufen, dict(e.aufrufe), e.fehler, [x["ergebnis"] for x in e.letzte[-2:]], st.fe.werte["vk1_an"])
st.fe.bereit = False  # die Einstellungen sind (noch) nicht bereit
antworten.append(e._an_die_einstellungen(lademodus_setzen(anders, T0 + 12)))
nicht_bereit = (e.nicht_gerufen, dict(e.aufrufe), e.fehler, dict(e.letzte[-1], zeit=None), st.fe.werte["lademodus"])
st.fe.bereit, st.fe._entladen = True, True  # entladen, der alte Wert steht noch da
antworten.append(e._an_die_einstellungen(lademodus_setzen(anders, T0 + 13)))
entladen = (e.nicht_gerufen, dict(e.aufrufe), [x["ergebnis"] for x in e.letzte[-2:]], st.fe.werte["lademodus"])
st.fe._entladen = False
check("UL25c das Setzen in den Einstellungen zaehlt, was es zurueckgibt (seit 16.12.2026): ein gleicher Wert (Abfahrt 1 schon aus, "
      "derselbe Lademodus) gilt als gesetzt; nimmt die Einstellung den Lademodus nicht (nicht bereit, entladen), ist der Aufruf nicht "
      "gerufen, mit Fehler und in den letzten Aufrufen, der Wert bleibt; der Riegel ist danach offen",
      antworten == [True] * 4 and basis[3] is False
      and gleich == (basis[0], {**basis[1], "abfahrt_aus": basis[1]["abfahrt_aus"] + 1, "lademodus": basis[1]["lademodus"] + 1},
                     basis[2], ["gesetzt", "gesetzt"], False)
      and nicht_bereit == (basis[0] + 1, gleich[1], "Einstellung des Autos nicht gesetzt: setzen lademodus",
                           {"zeit": None, "art": "lademodus", "ergebnis": "nicht gesetzt"}, vorher)
      and entladen == (basis[0] + 2, gleich[1], ["nicht gesetzt", "nicht gesetzt"], vorher)
      and e._setzt_selbst is False and e.probleme() == basis[0] + 2,
      (antworten, basis, gleich, nicht_bereit, entladen, e._setzt_selbst))

# UL28: seit Stufe 2d der Gliederung (Schritt 4, 09.12.2026) gehen die Befehle an die Box nur an FOXhomes Box. Gibt es keine (keine
# Ladestation in HA), ist sie zu (FOXhome entladen; vor dem Anmelden) oder nimmt sie nicht an (ohne Stand), lehnt 3a sichtbar ab; bis
# dahin gingen sie dann an FOXcores FOXwallbox. Die Probleme von 3a zeigt seit Stufe 2c kein Sensor mehr: deshalb die Meldung ans Handy.
AUFRUF_EIN = L.Aufruf(T0 + 10, "ladeplan", "ein", "schalter", "{}")
st = stand(ANGESTECKT, box=False)
st.starten()
e = st.eigen
t28 = st.uhr[0]
sofort(e._rufen(AUFRUF_EIN))  # die erste Ablehnung: sofort ans Handy
st.uhr[0] = t28 + 3599  # die Fristen fest, nicht aus dem Pruefling
sofort(e._rufen(L.Aufruf(T0 + 20, "ladeplan", "setzen", "leistung", '{"value": 6210}')))  # noch keine Stunde: nicht ans Handy
st.uhr[0] = t28 + 3600
sofort(e._rufen(L.Aufruf(T0 + 3610, "ladeplan", "aus", "schalter", "{}")))  # eine Stunde nach der ersten Meldung: wieder ans Handy
meldungen = [g["dienst"][2] for g in st.welt.gerufen if g["dienst"][:2] == HANDY]
check("UL28 ohne Box (keine Ladestation in HA) lehnt 3a jeden Befehl an die Box sichtbar ab, nie an FOXcores FOXwallbox: kein Aufruf an "
      "die Box, gezaehlt (nicht gerufen, box_abgelehnt, ein Problem je Befehl), Fehler, Warnung, in den letzten Aufrufen; die erste "
      "Ablehnung sofort ans Handy, dann hoechstens einmal je Stunde",
      [g["dienst"][0] for g in st.welt.gerufen] == ["notify", "notify"] and e.nicht_gerufen == 3 and e.box_abgelehnt == 3
      and e.an_die_box == 0 and e.aufrufe["box"] == 0 and e.probleme() == 3 and e.fehler == "Befehl an die Box abgelehnt: keine Box"
      and [x["ergebnis"] for x in e.letzte[-3:]] == ["abgelehnt: keine Box"] * 3 and [x["art"] for x in e.letzte[-3:]] == ["box"] * 3
      and len(warnungen("an die Box abgelehnt (keine Box)")) == 3 and e.anzeige()["box_abgelehnt"] == 3
      and meldungen == [{"title": "FOXhome: Ladebefehl abgelehnt",
                         "message": "Start ging nicht an die Box: keine Box (1x seit dem Start). Bitte die Box in FOXhome und die "
                                    "Ladestation in HA prüfen."},
                        {"title": "FOXhome: Ladebefehl abgelehnt",
                         "message": "Pause ging nicht an die Box: keine Box (3x seit dem Start). Bitte die Box in FOXhome und die "
                                    "Ladestation in HA prüfen."}]
      and st.hass.states.get(SCHALTER).state == "off",
      (st.dienste(), e.nicht_gerufen, e.box_abgelehnt, e.fehler, e.letzte[-3:], meldungen))
abgelehnt = {}
for fall in ("FOXhome entladen", "Box zu", "Box ohne Stand", "Sollwert"):
    st = stand(ANGESTECKT)
    if fall == "FOXhome entladen":
        st.box.zu = fall
    elif fall == "Box zu":
        st.box.offen = False
    elif fall == "Box ohne Stand":
        st.box.annehmen = False
    else:
        st.box.offen, st.box.grund = False, "noch nicht angemeldet"
    st.starten()
    e = st.eigen
    sofort(e._rufen(L.Aufruf(T0 + 10, "ladeplan", "setzen", "leistung", '{"value": 6210}') if fall == "Sollwert" else AUFRUF_EIN))
    abgelehnt[fall] = (e.fehler, e.letzte[-1]["ergebnis"], e.box_abgelehnt, e.nicht_gerufen, list(st.box.bedient),
                       [g["dienst"][2]["message"].split(" (")[0] for g in st.welt.gerufen if g["dienst"][:2] == HANDY])
check("UL28b ebenso abgelehnt, wenn die Box zu ist (FOXhome entladen; vor dem Anmelden mit ihrem Grund oder 'Box zu') oder den Befehl "
      "nicht annimmt (ohne Stand); gefragt wird die Box nur, wenn sie offen ist",
      abgelehnt == {
          "FOXhome entladen": ("Befehl an die Box abgelehnt: FOXhome entladen", "abgelehnt: FOXhome entladen", 1, 1, [],
                               ["Start ging nicht an die Box: FOXhome entladen"]),
          "Box zu": ("Befehl an die Box abgelehnt: Box zu", "abgelehnt: Box zu", 1, 1, [], ["Start ging nicht an die Box: Box zu"]),
          "Box ohne Stand": ("Befehl an die Box abgelehnt: Box ohne Stand", "abgelehnt: Box ohne Stand", 1, 1,
                             [("laden", True, "hand", False)], ["Start ging nicht an die Box: Box ohne Stand"]),
          "Sollwert": ("Befehl an die Box abgelehnt: noch nicht angemeldet", "abgelehnt: noch nicht angemeldet", 1, 1, [],
                       ["Sollwert 6210 W ging nicht an die Box: noch nicht angemeldet"])}, abgelehnt)

# UL30-UL39 Schalter aus nach einer Uebernahme, ueber die ganze Einrichtung. Bis Stufe 2d der Gliederung (Schritt 5, 09.12.2026) gingen
# die 3 Merker dann einmal an HAs Helfer zurueck (mit einer der 3 Automationen an nichts, die Merker blieben unter nicht_zurueck); seitdem
# schreibt FOXhome nichts, der eigene Speicher bleibt, und eingeschaltet macht 3a mit ihm weiter. Seit Schritt 8 (10.12.2026) gibt es
# ausgeschaltet kein Laden in FOXhome (bis dahin begann der Schatten mit HAs Helfern); UL33 (dasselbe mit einer der 3 an) und UL35 (ohne
# fruehere Uebernahme, wie UL80) sind seitdem weg. Seit Teil 8d-C schaltet ein gespeichertes false nichts mehr ab: 3a macht auch dann mit
# seinem Speicher weiter.
MERKER_ZURUECK = {"ladefrage": "on", "vk_merker": "1765090000;80", "leistung_vorher": 7360.0}
UEBERNOMMEN = {SPEICHER: {"uebernommen": True, "seit": "2026-12-01T00:00:00+00:00", "merker": dict(MERKER_ZURUECK), "ladeziel": "80",
                          "ladeziel_quelle": "Auto"}}


def einrichten(optionen, speicher=None, aenderungen=None, laeuft=False):
    aufraeumen(speicher)
    hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_ul_int_"))
    if laeuft:
        hass.state = "running"
    zustaende, _e1, _seit = grundwelt(aenderungen=aenderungen)
    hass.states.werte.update(zustaende)
    eintrag = A.Eintrag(options={**A.ALTE_SCHALTER, **(optionen or {})})  # ohne Angabe die vier alten Schalter aus (A.ALTE_SCHALTER)
    asyncio.run(paket.async_setup_entry(hass, eintrag))
    for x in hass.entitaeten:
        asyncio.run(x.async_added_to_hass())
    return hass, eintrag, eintrag.runtime_data


def alle_starten(hass):
    for f in list(A.STARTS):
        f(hass)
    for _ in range(50):  # Erzeuger2 sieht alle 0,1 s nach, ob 2 seinen Stand hat
        offen = [s for s in A.SPAETER if s[2] and s[0] < 1]
        if not offen:
            break
        for s in offen:
            s[2] = False
            s[1](None)


def merker_dienste(hass):
    return [a[0] for a in hass.services.echte_aufrufe() if (a[0][2] or {}).get("entity_id") in (LADEFRAGE, MERKER_VK, LEISTUNG_VORHER)]


hass, eintrag, system = einrichten({}, speicher=UEBERNOMMEN)
alle_starten(hass)
eigen = system.laden
check("UL30 gespeichertes false nach der Uebernahme: seit Stufe 2d, Schritt 5 keine Rueckgabe mehr, beim Start kein einziger "
      "Dienstaufruf; seit Teil 8d-C schaltet es nichts ab, 3a macht mit seinem Speicher weiter (die 3 Merker und das Ladeziel von dort, "
      "nicht aus HAs Helfern; von Schritt 8 bis 8d-C gab es dann kein Laden, bis dahin begann der Schatten mit HAs Helfern)",
      hass.services.echte_aufrufe() == [] and eigen is not None and eigen.merker_von == "speicher"
      and (eigen.z.ladefrage, eigen.z.vk_merker, eigen.z.leistung_vorher) == ("on", "1765090000;80", 7360.0) and eigen.z.ladeziel == "80",
      (getattr(eigen, "merker_von", None), merker_dienste(hass), hass.services.echte_aufrufe()[:3]))
check("UL31 der eigene Speicher bleibt, wie er ist (uebernommen, die 3 Merker, das Ladeziel; kein Vermerk einer Rueckgabe); seit Teil 8d-C "
      "schreibt 3a ihn mit der Zeit des Speicherns fort",
      {k: v for k, v in (A.SPEICHER.get(SPEICHER) or {}).items() if k != "gespeichert"} == UEBERNOMMEN[SPEICHER]
      and "gespeichert" in (A.SPEICHER.get(SPEICHER) or {}), A.SPEICHER.get(SPEICHER))
hass, eintrag, system = einrichten({"uebernahme_foxcar": True}, speicher=copy.deepcopy(A.SPEICHER))
alle_starten(hass)
eigen = system.laden
check("UL32 der naechste Start mit dem Schalter an (wie seit Zug A auf der Anlage; bis Teil 8d-C: wieder eingeschaltet): 3a macht mit "
      "seinem Speicher weiter (die 3 Merker und das Ladeziel von dort, nicht aus HAs Helfern)",
      eigen is not None and eigen.merker_von == "speicher" and (eigen.z.ladefrage, eigen.z.vk_merker, eigen.z.leistung_vorher)
      == ("on", "1765090000;80", 7360.0) and eigen.z.ladeziel == "80" and merker_dienste(hass) == [],
      (getattr(eigen, "merker_von", None), merker_dienste(hass)))
check("UL34 die Rueckgabe ist aus dem Code: laden_eigen ohne rueckgabe_laden, zurueckgeben, RUECKGABE und Pruefung der Automationen "
      "(bis Stufe 2d, Schritt 8 auch der Schatten ohne Merker zum Zurueckgeben)",
      not any(hasattr(LE, n) for n in ("rueckgabe_laden", "zurueckgeben", "RUECKGABE", "_automationen_an")))

# UL40-UL49 Rueckfall-Ziel und die Quelle des Ladeziels
check("UL40 die Einstellung Rueckfall-Ziel: ganze Prozent von 50 bis 100, sonst 80 (fehlt, Text, Wahrheitswert, ausserhalb)",
      [U.rueckfall_ziel(o) for o in ({}, None, {C.RUECKFALL_ZIEL: 70}, {C.RUECKFALL_ZIEL: 70.4}, {C.RUECKFALL_ZIEL: "75"},
                                     {C.RUECKFALL_ZIEL: True}, {C.RUECKFALL_ZIEL: 40}, {C.RUECKFALL_ZIEL: 101}, {C.RUECKFALL_ZIEL: "x"},
                                     {C.RUECKFALL_ZIEL: 50}, {C.RUECKFALL_ZIEL: 100})] == [80, 80, 70, 70, 75, 80, 80, 80, 80, 50, 100])
st = stand({AUTO_ZIEL: "unavailable", EVVC_ZIEL: "85.0"}, ladeziel_ha="unknown", rueckfall=70)
st.starten()
e = st.eigen
lz = st.sensoren[0]
w_start = (e.z.ladeziel, e.ladeziel_quelle, e.quellen(T0).rueckfall_ziel.zustand, lz.native_value, lz.extra_state_attributes)
check("UL41 uebernommen gilt das Rueckfall-Ziel aus der Einstellung (70), nicht FOXevvcs Zahl (85): ohne Ziel im Auto und ohne letzten "
      "Wert ist das Ladeziel 70, Quelle Rueckfall", w_start == ("70", "Rückfall", "70", 70, {"quelle": "Rückfall"}), w_start)
st.setzen(AUTO_ZIEL, "90", T0 + 10)
w_auto = (e.z.ladeziel, e.ladeziel_quelle, lz.extra_state_attributes)
st.setzen(AUTO_ZIEL, "unavailable", T0 + 20)
w_weg = (e.z.ladeziel, e.ladeziel_quelle)
st.setzen(AUTO_ZIEL, "40", T0 + 30)
w_unter = (e.z.ladeziel, e.ladeziel_quelle)
check("UL42 die Quelle des Ladeziels: meldet das Auto 50 bis 100 %, 'Auto'; danach haelt die Vorlage den letzten Wert ('letzter Wert'), "
      "auch wenn das Auto Unpassendes meldet", w_auto == ("90", "Auto", {"quelle": "Auto"}) and w_weg == ("90", "letzter Wert")
      and w_unter == ("90", "letzter Wert"), (w_auto, w_weg, w_unter))
st = stand({AUTO_ZIEL: "unavailable"}, ladeziel_ha="unknown", rueckfall=70)
st.starten()
st.entladen()
st.einrichten()
st.starten()
check("UL43 nach einem Neustart bleiben Ladeziel und Quelle (Rueckfall) aus dem eigenen Speicher",
      (st.eigen.z.ladeziel, st.eigen.ladeziel_quelle, st.eigen.merker_von) == ("70", "Rückfall", "speicher"),
      (st.eigen.z.ladeziel, st.eigen.ladeziel_quelle, st.eigen.merker_von))
# UL44 (der Schatten, ausgeschaltet, las weiter FOXevvcs Zahl wie HA) bis Stufe 2d, Schritt 8 (10.12.2026)

# UL50-UL59 eigene Aufrufe: weder 'von Hand' noch Wahl
st = stand(ANGESTECKT)
st.starten()
e = st.eigen
st.aktion(AKTION + "SOFORT", T0 + 10)
sofort_dienste = list(st.dienste())
kontexte = [g["kontext"] for g in st.welt.gerufen]
check("UL50 Sofort im Push: der Lademodus in FOXhomes Einstellung als eigener Schritt (seit Stufe 5c1: im Prozess, ohne Kontext, nicht "
      "von Hand; bis 5c2b ohne sie ueber den Ausfuehrer an HAs Helfer, der seitdem bleibt), die stille Bestaetigung mit eigenem Kontext "
      "(ohne Mensch) ueber den Ausfuehrer, Box frei an FOXhomes Box (Bedienung hand, kein Mensch); der eigene Wechsel der Box ist kein "
      "Eingriff von Hand (kein weiterer Aufruf)",
      sofort_dienste == [("5c", "lademodus", {"wert": "sofort"}),
                         HANDY + ({"title": S1.AUTO_NAME, "message": f"{S1.AUTO_NAME} lädt jetzt bis 80 %.", "data": STILL},),
                         ("box", "laden", {"wert": True})]
      and kontexte[0] is None and kontexte[2] is None and isinstance(kontexte[1], A.Context) and kontexte[1].user_id is None
      and st.aus.ausgefuehrt == 1 and st.box.bedient == [("laden", True, "hand", False)] and e.an_die_box == 1
      and e.aufrufe == {"melden": 1, "lademodus": 1, "box": 1, "abfahrt_aus": 0} and e.gewaehlt is None
      and (st.fe.werte["lademodus"], st.fe.herkunft["lademodus"], st.fe.von_hand("lademodus")) == ("sofort", "eigen", False)
      and st.hass.states.get(SCHALTER).state == "on" and st.hass.states.get(LADEMODUS).state == HELFER_GRUND[LADEMODUS], sofort_dienste)
st.uhr[0] = T0 + 15
e._an_die_einstellungen(L.Aufruf(T0 + 15, "ladeplan", "setzen", "lademodus", '{"option": "abfahrt"}'))
check("UL51 setzt 3a den Lademodus selbst, ist das keine Wahl, auch mit anderem Wert (seit Stufe 5c1 waehrend des eigenen Setzens; bis "
      "5c2b am eigenen Kontext des Helfers)",
      e.gewaehlt is None and e.z.lademodus == "sofort" and (st.fe.werte["lademodus"], st.fe.herkunft["lademodus"]) == ("abfahrt", "eigen")
      and st.dienste()[3:] == [("5c", "lademodus", {"wert": "abfahrt"})], (e.gewaehlt, e.z.lademodus, st.dienste()[3:]))
st.einstellen("lademodus", "nicht", T0 + 20, hand=True)
check("UL52 waehlt ein Mensch in FOXcar (seit Stufe 5c2b nur in FOXhomes Einstellung, von Hand; bis dahin am Helfer mit user_id), ist es "
      "eine Wahl von Hand: der Ladeplan pausiert die Box und bestaetigt still",
      e.gewaehlt == {"zeit": S1.iso(T0 + 20), "wert": "nicht", "von_hand": True} and e.z.lademodus_hand is True
      and st.dienste()[4:] == [("box", "laden", {"wert": False}),
                               HANDY + ({"title": S1.AUTO_NAME, "message": f"{S1.AUTO_NAME} lädt nicht.", "data": STILL},)],
      (e.gewaehlt, st.dienste()[4:]))
st.einstellen("lademodus", "sofort", T0 + 30)
check("UL53 eine Wahl ohne Mensch handelt, bestaetigt aber nicht", e.gewaehlt["von_hand"] is False
      and st.dienste()[6:] == [("box", "laden", {"wert": True})], st.dienste()[6:])
st.hass.states.werte[LADEPLAN_A] = A.Zustand("on", geaendert=T0 + 35)
st.hass.bus.feuern("automation_triggered", A.Ereignis({"entity_id": LADEPLAN_A, "name": "x"}, T0 + 40, "ha_lauf1"))
st.setzen(LADEMODUS, "abfahrt", T0 + 40, kontext="ha_lauf1")
check("UL54 schreibt eine der 3 Automationen HAs alten Helfer des Lademodus, bewirkt das seit Stufe 5c2b nichts (bis dahin folgte der Kern "
      "ohne Ausloeser, gefolgt; seit 16.12.2026 hoert 3a nicht mehr auf die Ausloesung): keine Wahl, kein Lauf, kein Aufruf, FOXhomes "
      "Einstellung bleibt",
      e.z.lademodus == "sofort" and e.gewaehlt["wert"] == "sofort" and st.fe.werte["lademodus"] == "sofort"
      and len(st.dienste()) == 7, (e.z.lademodus, st.dienste()[7:]))
st.hass.bus.feuern("automation_triggered", A.Ereignis({"entity_id": LADEPLAN_A, "name": "x"}, T0 + 50, "ha_lauf2"))
st.einstellen("lademodus", "nicht", T0 + 50)
st.hass.states.werte[LADEPLAN_A] = A.Zustand("off", geaendert=T0 + 55)
check("UL55 waehlt FOXcar den Lademodus, waehrend eine der 3 Automationen laeuft, ist es eine Wahl (seit Stufe 5c2b gibt es kein Folgen "
      "mehr; bis dahin machte nur der Kontext einer anderen Automation keinen Helfer daraus): ohne Mensch pausiert die Box, still",
      e.gewaehlt["wert"] == "nicht" and e.gewaehlt["von_hand"] is False and e.z.lademodus == "nicht"
      and st.dienste()[7:] == [("box", "laden", {"wert": False})], (e.gewaehlt, st.dienste()[7:]))
st.aktion("ANDERE_AKTION", T0 + 60)
st.aktion(AKTION + "WEISS_NICHT", T0 + 61)
st.nur_attribute(STATUS, T0 + 62)
st.nur_attribute(LADEMODUS, T0 + 63)
check("UL56 fremde Knoepfe, unbekannte Antworten und Wechsel nur der Attribute bewirken nichts", len(st.dienste()) == 8, st.dienste()[8:])

# UL60-UL69 die vier FOXcar-Entitaeten
st = stand()
namen = [(A.name_in_ha(s), s._attr_unique_id, s._attr_icon, getattr(s, "_attr_native_unit_of_measurement", None),
          getattr(s, "_attr_device_class", None), s.should_poll) for s in st.sensoren]
check("UL60 vier Entitaeten mit festen Namen und Kennungen (sensor.foxcar_...), melden sich selbst (should_poll aus)",
      namen == [("FOXcar Ladeziel", "eintrag1_foxcar_ladeziel", "mdi:battery-charging-high", "%", None, False),
                ("FOXcar Box Ladeplan Start", "eintrag1_foxcar_ladeplan_start", "mdi:clock-start", None, "timestamp", False),  # seit Stufe 1 an der Box
                ("FOXcar Vorklima", "eintrag1_foxcar_vorklima", "mdi:car-defrost-front", None, None, False),
                ("FOXcar Nachladen", "eintrag1_foxcar_nachladen", "mdi:battery-plus-outline", "kWh", "energy", False)], namen)
st.starten()
werte = [(s.native_value, s.extra_state_attributes) for s in st.sensoren]
check("UL61 nach dem Start: Ladeziel 80 % (Auto), keine Startzeit (keine Abfahrt), Vorklima aus, Nachladen 16,7 kWh bis 80 %",
      werte == [(80, {"quelle": "Auto"}), (None, {}), ("aus", {"abfahrt": None, "fenster": False}), (16.7, {"ziel": 80})], werte)
schriebe = {k: len(v) for k, v in st.schriebe.items()}
st.vorlaufen(T0, T0 + 300)
gleich = {k: len(v) for k, v in st.schriebe.items()} == schriebe
st.einstellen("vk1_an", True, T0 + 310, hand=True)  # seit Stufe 5c2b nicht mehr HAs Helfer
neu = {k: len(v) - schriebe[k] for k, v in st.schriebe.items()}
lp = st.sensoren[1].native_value
check("UL62 volle Minuten ohne Aenderung schreiben nicht; eine Abfahrt schreibt Vorklima (geplant, Abfahrt) und die Startzeit je einmal, "
      "die anderen nicht (H18)", gleich and neu == {"eintrag1_foxcar_ladeziel": 0, "eintrag1_foxcar_ladeplan_start": 1,
                                                    "eintrag1_foxcar_vorklima": 1, "eintrag1_foxcar_nachladen": 0}
      and st.sensoren[2].native_value == "geplant" and st.sensoren[2].extra_state_attributes["abfahrt"] == st.eigen.z.vk_abfahrt
      and isinstance(lp, datetime) and lp.tzinfo is not None and lp == datetime.fromisoformat(st.eigen.z.lp_start), (gleich, neu, lp))
# UL63 (der Sensor des Schattens: Wert 0 Probleme, bereit, gestartet) bis Stufe 2d, Schritt 8 (10.12.2026)

st = stand(soc="unknown", einst={"vk1_an": True})
st.starten()
schriebe = {k: len(v) for k, v in st.schriebe.items()}
abfahrt_vorher = st.eigen.z.vk_abfahrt
st.einstellen("vk1_zeit", "07:30:00", T0 + 20, hand=True)
neu = {k: len(v) - schriebe[k] for k, v in st.schriebe.items()}
vk = st.sensoren[2]
check("UL64 eine andere Abfahrt bei gleichem Zustand (geplant; ohne Ladestand keine Startzeit) schreibt Vorklima (Attribut abfahrt) "
      "einmal, sonst nichts", neu == {"eintrag1_foxcar_ladeziel": 0, "eintrag1_foxcar_ladeplan_start": 0, "eintrag1_foxcar_vorklima": 1,
                               "eintrag1_foxcar_nachladen": 0} and vk.native_value == "geplant" and st.eigen.z.vk_abfahrt != abfahrt_vorher
      and st.sensoren[1].native_value is None
      and st.schriebe["eintrag1_foxcar_vorklima"][-1] == (vk.native_value, json.dumps(vk.extra_state_attributes, sort_keys=True)),
      (neu, abfahrt_vorher, st.eigen.z.vk_abfahrt, vk.native_value))

# UL70-UL79 Speicher, Warten auf 1 und 2, Entladen


class KaputterSpeicher:
    """Die Datei laesst sich nicht lesen (etwa kaputt); Schreiben ginge (gezaehlt)."""
    geschrieben = []

    def __init__(self, *a, **k):
        pass

    async def async_load(self):
        raise OSError("Probe")

    async def async_save(self, daten):
        KaputterSpeicher.geschrieben.append(daten)

    def async_delay_save(self, daten_von, delay=0):
        KaputterSpeicher.geschrieben.append(daten_von())


echt_store = LE.Store
LE.Store = KaputterSpeicher
try:
    st = stand(ANGESTECKT)
    st.starten()
    st.aktion(AKTION + "SOFORT", T0 + 10)
finally:
    LE.Store = echt_store
e = st.eigen
check("UL70 ist der eigene Speicher nicht lesbar, kennt FOXhome die Merker nicht: es beginnt nicht (ohne Ausnahme), ruft nichts, ein "
      "Problem (bis Stufe 2d, Schritt 8 am Sensor des Schattens), gewarnt; den Speicher schreibt es nicht ueber",
      e.speicher_fehler is not None and not e.bereit and st.dienste() == [] and e.probleme() == 1 and warnungen("Speicher nicht gelesen")
      and KaputterSpeicher.geschrieben == [], (e.speicher_fehler, e.bereit, len(KaputterSpeicher.geschrieben)))
st = stand()
st.e1.bereit = False
st.starten()
e = st.eigen
warten = [s for s in A.SPAETER if s[2] and getattr(s[1], "__self__", None) is e]
bereit_vorher = e.bereit
schon_geliefert = [e.geliefert(w) for w in LE.LIEFERT]
st.e1.bereit_werden()
check("UL71 Start: 3a wartet auf Baustein 1 (Quellenweiche, hoechstens 60 s) und beginnt, sobald er bereit ist; der Wecker fuer das "
      "Warten ist dann ab. Ladeziel, Fenster und Merker liefert 3a schon beim Warten (1 und 2 lesen sie bei ihrem eigenen Start)",
      bereit_vorher is False and len(warten) == 1 and warten[0][0] == 60.0 and e.bereit and warten[0][2] is False
      and e.weiche_fehler is None and [w.zustand if w is not None else None for w in schon_geliefert] == ["80", "off", ""],
      (bereit_vorher, warten, e.bereit, schon_geliefert))
st = stand()
st.b2.z = None
st.starten()
e = st.eigen
abfrage = [s for s in A.SPAETER if s[2] and getattr(s[1], "__self__", None) is st.e2]
bereit_vorher = e.bereit
st.b2.z = types.SimpleNamespace(seit_ladung=SEIT_NEU)
for s in abfrage[:1]:
    s[2] = False
    s[1](None)
check("UL72 3a wartet auch auf Baustein 2 (die Huelle sieht alle 0,1 s nach, ob 2 seinen Stand hat) und beginnt dann mit dessen Merkzettel",
      bereit_vorher is False and len(abfrage) == 1 and abfrage[0][0] == 0.1 and e.bereit
      and e.quellen(T0).seit_ladung.zustand == SEIT_NEU, (bereit_vorher, abfrage, e.bereit))
st = stand()
st.e1.bereit = False
st.starten()
e = st.eigen
next(s for s in A.SPAETER if s[2] and getattr(s[1], "__self__", None) is e)[1](None)
check("UL73 kommt Baustein 1 nicht, beginnt 3a nach 60 s ohne ihn und sagt es (weiche_fehler, Warnung)",
      e.bereit and e.weiche_fehler is not None and warnungen("Quellenweiche"), (e.bereit, e.weiche_fehler))
st = stand(ANGESTECKT)
st.starten()
e = st.eigen
st.setzen(STATUS, "Frei", T0 + 10)
st.setzen(STATUS, "Bereit", T0 + 20)
e.z = replace(e.z, vk_merker="hand")  # ein Stand, den nur das Entladen in den Speicher bringt
sofort(e.abschluss())
gesp = copy.deepcopy(A.SPEICHER[SPEICHER])
st.aktion(AKTION + "SOFORT", T0 + 30)
check("UL74 beim Entladen der letzte Stand in den Speicher; danach rechnet und ruft diese Instanz nichts mehr",
      gesp["merker"]["vk_merker"] == "hand" and gesp["merker"]["ladefrage"] == "on" and len(st.dienste()) == 4
      and A.SPEICHER[SPEICHER] == gesp, (gesp, st.dienste()))

# UL80-UL89 die Einrichtung (bis Teil 8d-C: aus und an)
hass, eintrag, system = einrichten({})
alle_starten(hass)
A.wechsel(hass, STATUS, A.Zustand("Bereit", geaendert=T0 + 10), T0 + 10)
laden_sensoren = [x for x in hass.entitaeten if isinstance(x, SEN._FoxcarLaden)]
check("UL80 ein gespeichertes false (A.ALTE_SCHALTER) schaltet seit Teil 8d-C nichts mehr ab: das eigene Laden mit genau den vier Entitaeten, "
      "bereit, mit eigenem Speicher (bis dahin kein eigenes Laden, keine Entitaet, nichts im Speicher; bis Stufe 2d, Schritt 8 verglich "
      "dann der Schatten mit HA)",
      isinstance(system.laden, LE.EigenesLaden) and system.laden.bereit
      and [x._attr_unique_id for x in laden_sensoren] == ["eintrag1_foxcar_ladeziel", "eintrag1_foxcar_ladeplan_start",
                                                          "eintrag1_foxcar_vorklima", "eintrag1_foxcar_nachladen"]
      and (A.SPEICHER.get(SPEICHER) or {}).get("uebernommen") is True,
      (system.laden, len(laden_sensoren), A.SPEICHER.get(SPEICHER)))
hass, eintrag, system = einrichten({"uebernahme_foxcar": True, C.RUECKFALL_ZIEL: 65})
eigen = system.laden
laden_sensoren = [x for x in hass.entitaeten if isinstance(x, SEN._FoxcarLaden)]
check("UL81 mit dem Schalter an (wie auf der Anlage): das eigene Laden mit dem Rueckfall-Ziel der Einstellung und genau die vier "
      "Entitaeten",
      eigen is not None and eigen.rueckfall_ziel == 65 and [x._attr_unique_id for x in laden_sensoren] == [
          "eintrag1_foxcar_ladeziel", "eintrag1_foxcar_ladeplan_start", "eintrag1_foxcar_vorklima", "eintrag1_foxcar_nachladen"],
      (eigen, [x._attr_unique_id for x in laden_sensoren]))
check("UL82 die Quellenweiche: 3a liest bei 1 und 2 und seit Stufe 2d, Schritt 8 mit der Box (die Ladestation ist in HA) Status, Wunsch "
      "und Sollwert bei 3b, seit Stufe 5c1 die Einstellungen des Autos bei 5c; Baustein 1 und 2 lesen Ladeziel, Merker und Fenster der "
      "Vorklimatisierung bei 3a",
      eigen.gebunden == {**GEBUNDEN, **GEBUNDEN_3B, **GEBUNDEN_5C} and system.box_eigen is not None
      and system.schatten.gebunden.get("vorklima_merker") == ("3a", "vk_merker")
      and system.schatten.gebunden.get("vorklima_fenster") == ("3a", "vk_fenster")
      and system.meldungen.gebunden.get("ziel") == ("3a", "ladeziel")
      and system.meldungen.gebunden.get("vorklima_merker") == ("3a", "vk_merker"),
      (eigen.gebunden, system.schatten.gebunden, system.meldungen.gebunden))
alle_starten(hass)
w2 = system.meldungen.weiche.wert("3a", "ladeziel")
fe = system.einstellungen
check("UL83 nach dem Start: 3a bereit, Baustein 2 liest das Ladeziel im Prozess bei 3a (HAs Vorlage zaehlt nicht mehr); ohne Speicher "
      "die Merker und die Einstellungen des Autos aus den Vorgaben (seit Stufe 5c2b; bis dahin aus HAs Helfern, hier andere), und 3a "
      "liest diese Einstellungen",
      eigen.bereit and w2 is not None and w2.zustand == eigen.z.ladeziel == "80" and eigen.merker_von == "vorgabe"
      and fe is not None and fe.bereit and set(fe.herkunft.values()) == {"vorgabe"}
      and (fe.werte["vorlauf"], fe.werte["vk1_an"], fe.werte["lademodus"]) == (30.0, False, "offen")
      and (eigen.quellen(T0).vorlauf.zustand, eigen.z.lademodus) == ("30.0", "offen"),
      (eigen.bereit, w2, eigen.merker_von, getattr(fe, "herkunft", None)))
eigen.z = replace(eigen.z, vk_merker="hand")
asyncio.run(paket.async_unload_entry(hass, eintrag))
check("UL84 Entladen der Integration: 3a schreibt seinen letzten Stand in den Speicher und rechnet danach nicht mehr",
      eigen._entladen is True and A.SPEICHER[SPEICHER]["merker"]["vk_merker"] == "hand", A.SPEICHER.get(SPEICHER))
de = json.load(open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations", "de.json"), encoding="utf-8"))
en = json.load(open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations", "en.json"), encoding="utf-8"))
texte_de, texte_en = json.dumps(de, ensure_ascii=False), json.dumps(en, ensure_ascii=False)
# 09.12.2026, Stufe 2d der Gliederung: den Schalter gibt es im Dialog nicht mehr (FOXcar mit 3a gilt ohne Angabe als uebernommen);
# 10.12.2026, Teil 8d-C: auch uebernahme.foxcar_uebernommen ist weg (3a gibt es immer, UL80)
check("UL85 seit Stufe 2d: kein Schalter fuer FOXcar mehr in den Texten, seit Teil 8d-C auch keine Abfrage mehr (3a gibt es immer); die "
      "Einstellung Rueckfall-Ziel hat einen Namen (deutsch und englisch)",
      "uebernahme_foxcar" not in texte_de and "uebernahme_foxcar" not in texte_en and not hasattr(U, "foxcar_uebernommen")
      and de["options"]["step"]["init"]["data"].get(C.RUECKFALL_ZIEL) and en["options"]["step"]["init"]["data"].get(C.RUECKFALL_ZIEL))
check("UL86 V13: 3a ruft nichts mehr ueber Zeilen in ERLAUBT: Lademodus und Abfahrten aus setzt es seit Stufe 5c1 im Prozess in FOXhomes "
      "Einstellungen (bis 5c2b ohne sie an HAs Helfer, ZIELE; seitdem gibt es die Zeilen nicht mehr), die Befehle an die Box im Prozess "
      "an FOXhomes Box (seit Stufe 2d, Schritt 4: FOXcores Schalter und Schieber stehen nicht mehr in ERLAUBT); den Schalter 'stellt "
      "nicht' nie; die 3 Merker nie (seit Schritt 5 keine Rueckgabe mehr, seit 5c2b auch kein Lesen: MERKER ist weg, ohne Speicher die "
      "Vorgaben); kein alter Helfer des Autos steht in ERLAUBT",
      not hasattr(LE, "ZIELE") and not hasattr(LE, "MERKER") and not hasattr(eigen, "ziele") and not hasattr(eigen, "merker")
      and LE.EINSTELLUNG_BEFEHLE == EINST_BEFEHL and LE.MERKER_FELDER == MERKER_FELDER and LE.MERKER_VORGABE == MERKER_VORGABE
      and LE.BOX_BEFEHLE == (("ein", "schalter"), ("aus", "schalter"), ("setzen", "leistung"))
      and not [z for z in U.ERLAUBT if z[2] in (STELLT_NICHT, SCHALTER, LEISTUNG) + HELFER_ALT]
      # seit 16.12.2026 ohne den Hoerer auf die Ausloesungen: die Namen der 3 nur noch in schatten_laden (fuer die Gegenproben hier)
      and set(LE.SL.AUTOMATIONEN) == set(DREI) and not hasattr(LE, "AUTOMATIONEN") and LE.HA_HAELT_AN == HALT,
      (sorted(z for z in U.ERLAUBT if z[2] in HELFER_ALT), LE.EINSTELLUNG_BEFEHLE, LE.MERKER_VORGABE))

# UL90-UL99 die Huelle Erzeuger2 und 3a als Erzeuger
aufraeumen()
h2 = A.Hass(tempfile.mkdtemp())
u2 = [100.0]
m2 = types.SimpleNamespace(uebernommen=True, z=None, werte_zuhoerer=[])
e2 = QW.Erzeuger2(h2, lambda: m2, uhr=lambda: u2[0])
fortgesetzt = []
e2.wenn_bereit(lambda: fortgesetzt.append(u2[0]))
a1 = [s for s in A.SPAETER if s[2]]
u2[0] = 100.1
for s in a1[:1]:
    s[2] = False
    s[1](None)
a2 = [s for s in A.SPAETER if s[2]]
m2.z = types.SimpleNamespace(seit_ladung="A")
u2[0] = 100.2
for s in a2[:1]:
    s[2] = False
    s[1](None)
check("UL90 Erzeuger2: bereit, sobald 2 seinen Stand hat; bis dahin sieht er alle 0,1 s nach und setzt dann einmal fort",
      e2.uebernommen and len(a1) == 1 and a1[0][0] == 0.1 and len(a2) == 1 and fortgesetzt == [100.2] and e2.bereit
      and not [s for s in A.SPAETER if s[2]], (a1, a2, fortgesetzt))
gemeldet = []
ab2 = e2.abonnieren(lambda *x: gemeldet.append(x))
erster = e2.geliefert("seit_ladung")
u2[0] = 101.0
for f in list(m2.werte_zuhoerer):
    f()
m2.z = types.SimpleNamespace(seit_ladung="B")
for f in list(m2.werte_zuhoerer):
    f()
check("UL91 der erste Wert ist kein Wechsel (Zeit des ersten Lesens); ein neuer Stand von 2 kommt als Wechsel, ein gleicher nicht",
      erster == W("A", 100.2, 100.2) and gemeldet == [("seit_ladung", W("A", 100.2, 100.2), W("B", 101.0, 101.0), 101.0)]
      and e2.geliefert("seit_ladung") == W("B", 101.0, 101.0), (erster, gemeldet))
ab2()
check("UL92 ohne Abonnenten haengt die Huelle nicht mehr an 2", m2.werte_zuhoerer == [])
m3 = types.SimpleNamespace(uebernommen=True, z=None, werte_zuhoerer=[])
u3 = [0.0]
e3 = QW.Erzeuger2(h2, lambda: m3, uhr=lambda: u3[0])
e3.wenn_bereit(lambda: None)
u3[0] = 301.0
a3 = next(s for s in A.SPAETER if s[2])
a3[2] = False
a3[1](None)
check("UL93 hoechstens 300 s sieht die Huelle nach (dann wartet 3a nur noch seine 60 s)", not [s for s in A.SPAETER if s[2]])
# Teil 4 (04.12.2026): der Schatten von 2 meldet das Laden seines Stands (stand_zuhoerer); die Huelle setzt dann sofort fort, ohne
# Nachsehen alle 0,1 s (in der Probe von Zug A begannen 3a und der Lade-Timer sonst bis zu 0,1 s spaeter als in HA)
m4 = types.SimpleNamespace(uebernommen=True, z=None, werte_zuhoerer=[], stand_zuhoerer=[])
u4 = [500.0]
e4 = QW.Erzeuger2(h2, lambda: m4, uhr=lambda: u4[0])
fort4 = []
e4.wenn_bereit(lambda: fort4.append(u4[0]))
haengt = list(m4.stand_zuhoerer)
abfrage4 = [s for s in A.SPAETER if s[2] and getattr(s[1], "__self__", None) is e4]
u4[0] = 500.02
m4.z = types.SimpleNamespace(seit_ladung="C")
for f in list(m4.stand_zuhoerer):
    f()
check("UL93b meldet 2 das Laden seines Stands, setzt die Huelle sofort fort (kein Nachsehen alle 0,1 s) und haengt danach nicht mehr daran",
      len(haengt) == 1 and abfrage4 == [] and fort4 == [500.02] and m4.stand_zuhoerer == [] and e4.bereit, (haengt, abfrage4, fort4))

st = stand(FENSTER, einst=FENSTER_5C)
st.uhr[0] = T6
e = st.eigen
geliefert_vorher = e.geliefert("ladeziel")
erhalten = []
e.abonnieren(lambda *x: erhalten.append(x))
st.starten()
start_lieferung = list(erhalten)
st.vorlaufen(T6, T6 + 121)
check("UL94 3a als Erzeuger: vor dem Start nichts; beim Start die ersten Werte (alt None: fuer 1 und 2 kein Wechsel) in der Reihenfolge "
      "Ladeziel, Fenster, Merker; beginnt die Vorklimatisierung, kommt der Merker als Wechsel",
      geliefert_vorher is None and start_lieferung == [("ladeziel", None, W("80", T6, T6), T6), ("vk_fenster", None, W("on", T6, T6), T6),
                                                       ("vk_merker", None, W("", T6, T6), T6)]
      and erhalten[3:] == [("vk_merker", W("", T6, T6), W(f"{merker_ts};80", T6 + 120, T6 + 120), T6 + 120)]
      and e.geliefert("vk_merker").zustand == f"{merker_ts};80", (start_lieferung, erhalten[3:]))
e.abonnieren(lambda *x: 1 / 0)
try:
    st.setzen(AUTO_ZIEL, "90", T6 + 130)
    durch = None
except Exception as err:  # noqa: BLE001 - die Pruefung zaehlt es als Fehler
    durch = err
check("UL95 wirft ein Leser, laeuft 3a weiter (gewarnt, nichts schlaegt bis zu HA durch)",
      durch is None and e.z.ladeziel == "90" and warnungen("Leser warf") and e.ausnahmen == 0,
      (durch, e.z.ladeziel, warnungen("Leser warf")))

# UL26-UL27 (08.12.2026) geloeschte Automationen: S8 loeschte am 07.12. 21:05 die 3 des Riegels, und FOXhome lud in der Nacht nicht.
# Seit Stufe 2d (kein Riegel) aendern geloeschte, fehlende und abgeschaltete Automationen nichts mehr
DREI = [NACHLADEN_A, VORKLIMA_A, LADEPLAN_A]
st = stand()
st.starten()
e = st.eigen
for eid in DREI:
    del st.hass.states.werte[eid]
st.hass.register_fehlt = set(DREI)
st.hass.state = A.CoreState.starting
st.setzen(STATUS, "Bereit", T0 + 10)
st.aktion(AKTION + "SOFORT", T0 + 20)
hoch = [d[:2] for d in st.dienste()]
st.hass.state = A.CoreState.running
st.aktion(AKTION + "NICHT", T0 + 30)
laeuft = [d[:2] for d in st.dienste()[4:]]
check("UL26 seit Stufe 2d: geloeschte Automationen (kein Zustand, kein Eintrag in der Registry) halten FOXhome nicht auf, auch nicht, "
      "solange HA hochfaehrt (bis dahin sperrten sie dann)",
      len(hoch) == 4 and HANDY in hoch and laeuft == [("5c", "lademodus"), HANDY], (hoch, laeuft))
st.hass.register_fehlt = {NACHLADEN_A, VORKLIMA_A}
st.aktion(AKTION + "SOFORT", T0 + 40)
eintrag = len(st.dienste())
st.hass.states.werte[NACHLADEN_A] = A.Zustand("off", geaendert=T0 + 45)
st.hass.states.werte[VORKLIMA_A] = A.Zustand("off", geaendert=T0 + 45)
st.hass.register_aus = {LADEPLAN_A}
st.hass.state = A.CoreState.starting
st.aktion(AKTION + "NICHT", T0 + 50)
abgeschaltet = [d[:2] for d in st.dienste()[8:]]
check("UL27 seit Stufe 2d: auch eine ohne Zustand mit Eintrag in der Registry oder eine in der Registry abgeschaltete aendert nichts, "
      "beim Hochfahren wie bei laufendem HA",
      eintrag == 8 and abgeschaltet == [("5c", "lademodus"), HANDY], (eintrag, abgeschaltet))

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
