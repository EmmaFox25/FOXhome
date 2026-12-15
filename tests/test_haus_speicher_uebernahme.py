"""Pruefungen fuer FOXhomes eigene Bilanz und Haus- und Speicherzahlen (Baustein 6c), angelegt am 03.12.2026 fuer die Uebernahme
(docs/uebernahme_baustein6_vorbereitung_2026-12-03.md): FOXhome rechnet die Bilanz und die Haus- und Speicherzahlen selbst
(custom_components/foxhome/schatten_haus_speicher.py, dazu die Sensoren sensor.foxsun_hausverbrauch, sensor.foxsun_netzeinspeisung und
seit S5 die fuenf Werte der Speicher), an der HA-Attrappe, ohne HA. Bis Stufe 2d, Schritt 8 der Gliederung (10.12.2026,
docs/gliederung_plan_2026-12-08.md) war das der Weg mit uebernommen=True; ohne ihn verglich der Schatten mit FOXcore
(tests/test_schatten_haus_speicher.py, seitdem weg; was davon bleibt, pruefen hier Abschnitt R und das Orakel unterschiede).

Seit Stufe 2d, Schritt 6 der Gliederung (09.12.2026) rechnet FOXhome nur noch mit der Speicher-Einstellung (kern/speicher_eigenschaften.py;
bis dahin war FOXcore die Vorgabe, und die Abschnitte B bis E rechneten mit FOXcores Livekanal und FOXdures Geraetezeilen). Die Welt mit
der Einstellung (WeltE) stellt drei Speicher wie auf der Anlage mit erfundenen Entitaeten dar; die Erwartungen rechnet sie von Hand aus
ihren eigenen Zustaenden. FOXcore steht weiter als Attrappe daneben (sein Livekanal ist FOXhomes Kern mit FOXcores Eingaengen, alle 2 s,
Sekunde 0,7; FOXdure legt seine Geraetezeilen ab, Sekunde 1,3 und 31,3; FOXsun ersetzt seine Prognose 5,5 s nach jeder Viertelstunde, die
Welt dann auch ihre eigene): als Beleg, dass FOXhome ihn nicht liest (bis Schritt 8 auch fuer den Vergleich ohne Uebernahme). FOXhomes
Verlauf ist eine Datei mit den Zeilen, die 6a nach der Uebergabe hat; 6a schreibt zur Sekunde 10 die gerade beendete Viertelstunde dazu.
Geprueft wird:
  A  die Anmeldung: nur der eigene Takt (2 s und 3 s), kein Lauscher an FOXcores Sensoren (bis Schritt 8 dazu ohne die Uebernahme der
     Vergleich wie bisher).
  B  die Bilanz: eine Stunde, jede Bilanz exakt wie von Hand (Netz, Ladestaende und Leistungen wechseln, zeitweise fehlt ein Wert oder
     traegt eine fremde Einheit), waehrend FOXcore daneben laeuft; der Netzzaehler der Einstellung, der fest verdrahtete als Rueckfall und
     die Vorlage.
  C  die Sensoren: mit den Haus- und Speicherzahlen angelegt (ohne sie keiner), Name, Kennung, Klasse und Einheit, die Werte der Bilanz,
     verfuegbar nur mit ihr, schreiben nur bei Aenderung.
  D  zahlen(): erst mit der Uebergabe von 6a (Merker), gelesen beim ersten Takt und 12 s nach jeder Viertelstunde, nachgelesen hoechstens
     NACHLESEN_MAX-mal; jedes Ergebnis exakt wie zahlen() auf FOXhomes Datei (query_range) mit den Speichern der Einstellung; die
     Prognose-Quelle; je Prognose eine Kopie; andere Zone, eine Ausnahme im Kern, ein laufender Takt.
  E  Ruhe und Schutz: V13, FOXcores Objekte und beide Dateien unberuehrt, Abmelden, Takte spaet (bis Schritt 8 dazu kein Vergleich und
     der Sensor des Schattens: selten gemeldet, ohne Kennung und ohne Entitaet der Einstellung).
  F  die Einstellung im Einzelnen: ein Takt von Hand, FOXcore mit anderen Zahlen wird nicht gelesen, ohne Prognose-Quelle, Boden oder
     Obergrenze fehlen, ohne gueltige Einstellung (Grund einstellung, auch mit FOXcore daneben, ohne neues Schreiben), eine gespeicherte
     Quelle "foxcore" gilt nicht mehr (bis Schritt 8 dazu: nicht uebernommen rechnet FOXhome nicht selbst).
  R  der Leser und die Form (bis Schritt 8 in tests/test_schatten_haus_speicher.py): die erwartete Viertelstunde, der Leser gegen FOXcores
     query_range auf derselben Datei, eine zweite Lesung, ein Fenster ausserhalb der Lesung, die Ablage fuer zahlen(), Zeilen exakt gleich,
     die Kopie der Prognose; V13 und die Form am Quelltext.

    /opt/homebrew/bin/python3.14 -I -B tests/test_haus_speicher_uebernahme.py
"""
from __future__ import annotations

import ast
import asyncio
import copy
import hashlib
import heapq
import importlib
import json
import math
import os
import random
import re
import sqlite3
import sys
import tempfile
import types
from datetime import datetime, timedelta, timezone
from types import MappingProxyType
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402
import _haus_speicher_lauf as L  # noqa: E402

SH = importlib.import_module("custom_components.foxhome.schatten_haus_speicher")
SV = importlib.import_module("custom_components.foxhome.schatten_verlauf")
sensor = importlib.import_module("custom_components.foxhome.sensor")
GS = importlib.import_module("custom_components.foxhome.kern.geraete_sonne")
HS, HB, VA = SH.HS, SH.HB, L.VA

ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail[:600]}]" if detail else ""))


# Das Orakel: der exakte Vergleich, Wort fuer Wort aus schatten_haus_speicher.py (dort bis Stufe 2d, Schritt 8 fuer den Vergleich mit
# FOXcore; seitdem nur noch hier). Feldnamen bereinigt, keine Werte.
FELDER_JE_TEIL = 4
_SICHER = re.compile(r"^[A-Za-z0-9_\-]{1,40}$")   # ein Schluessel, der als Feldname stehen darf


def _feld(pfad, schluessel):  # in schatten_haus_speicher.py _pfad (hier heisst so das Modul der Pfade)
    text = str(schluessel)
    return f"{pfad}.{text if _SICHER.match(text) else '?'}"


def unterschiede(a, b, pfad="", aus=None, grenze=FELDER_JE_TEIL):
    """Wo a und b sich unterscheiden, exakt: Typ (int, float und bool getrennt), Zahlen per repr, Schluessel mit Reihenfolge, Laenge.
    Hoechstens `grenze` Feldnamen, keine Werte (wie schatten_prognose.unterschiede)."""
    aus = [] if aus is None else aus
    if len(aus) >= grenze:
        return aus
    if type(a) is not type(b):
        aus.append(pfad or ".")
        return aus
    if isinstance(a, dict):
        if list(a) != list(b):
            weg = [k for k in a if k not in b] + [k for k in b if k not in a]
            for k in weg[: max(1, grenze - len(aus))]:
                aus.append(_feld(pfad, k))
            if not weg:
                aus.append((pfad or ".") + "(reihenfolge)")
        for k in a:
            if k in b:
                unterschiede(a[k], b[k], _feld(pfad, k), aus, grenze)
        return aus
    if isinstance(a, (list, tuple)):
        if len(a) != len(b):
            aus.append((pfad or ".") + "(laenge)")
            return aus
        for i, (x, y) in enumerate(zip(a, b)):
            unterschiede(x, y, f"{pfad}[{i}]", aus, grenze)
        return aus
    if isinstance(a, float):
        if repr(a) != repr(b):
            aus.append(pfad or ".")
        return aus
    if a != b:
        aus.append(pfad or ".")
    return aus


def gleich(a, b):
    return not unterschiede(a, b, grenze=1)


TZ = ZoneInfo("Europe/Berlin")
UTC = timezone.utc
SERIEN = ("SERIE-GEHEIM-0001", "SERIE-GEHEIM-0002", "SERIE-GEHEIM-0003")
LAT6 = 12.345678          # erfunden, im Arabischen Meer (Abschnitt R)
ORT = "Teststrasse 5, Testdorf"  # riegel: erlaubt (erfundene Adresse)
TOKEN = "token-geheim-4711"  # riegel: erlaubt (erfundene Zugangsdaten)
METER, VORLAGE, METER_NEU = "sensor.probe_tasmota_ebz_power", "sensor.probe_ebz_hausverbrauch", "sensor.zaehler_neu"


def geraete():
    """Drei Speicher wie auf der Anlage (Kapazitaeten 5,76 / 2,88 / 5,28, einer ohne Module), mit erfundenen Seriennummern."""
    return [{"name": "Speicher A", "serial": SERIEN[0], "capacity_kwh": 5.76, "discharge_reserve_soc_percent": 10, "max_soc_percent": 100,
             "solar_fed": True},
            {"name": "Speicher B", "serial": SERIEN[1], "capacity_kwh": 2.88, "discharge_reserve_soc_percent": 15, "max_soc_percent": 95,
             "solar_fed": False},
            {"name": "Speicher C", "serial": SERIEN[2], "capacity_kwh": 5.28, "discharge_reserve_soc_percent": 10, "max_soc_percent": 99,
             "solar_fed": True}]


def optionen(gs=None, ziel=100, p1=METER):
    return {"foxdure": {"storage_charging_enabled": True, "mode": "smart", "target_soc_percent": ziel,
                        "foxdure_devices": json.dumps(geraete() if gs is None else gs), "zendure_source": "native", "p1_meter_entity_id": p1,
                        "zendure_api_token": TOKEN},
            "solar_forecast": {"enabled": True, "location_name": ORT, "source": "open_meteo"}}


def lokal(jahr, monat, tag, stunde, minute, sekunde=0.0) -> float:
    return datetime(jahr, monat, tag, stunde, minute, tzinfo=TZ).timestamp() + sekunde


def utc(t: float) -> datetime:
    return datetime.fromtimestamp(t, UTC)


def text(t: float) -> str:
    return utc(t).isoformat()


def sha(pfad):
    with open(pfad, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def ha_text(wert):
    """Der Zustand, wie HA ihn schreibt (Entity._stringify_state, FLOAT_PRECISION 15)."""
    if wert is None:
        return "unknown"
    if isinstance(wert, str):
        return wert
    if isinstance(wert, float):
        return format(wert, ".15")
    return str(wert)


class Koordinator:
    def __init__(self):
        self.data = None


class FcFoxsun:
    """FOXsuns echte Instanz: last_forecast, bei jedem Takt ersetzt."""

    def __init__(self):
        self.last_forecast = {}


def prognose_lf(tag, saat=5, **x):
    return L.prognose_aus({"saat": saat, "zone": "Europe/Berlin", "tag": tag, "spitze_kwh": 0.9, "tage": 4, **x}).last_forecast


START = lokal(2026, 12, 4, 9, 58, 30.0)


class Welt:
    def __init__(self, start=START, opt=None, merker=True, zone="Europe/Berlin", prognose_quelle=None, vorlauf=True, einstellung=None):
        for liste in (A.MINUTEN, A.ZUSTANDSHOERER, A.MELDEHOERER):
            liste.clear()
        self.ordner = tempfile.mkdtemp(prefix="foxhome_hs_uebernahme_")
        os.makedirs(os.path.join(self.ordner, ".storage"))
        self.hass = A.Hass(self.ordner)
        self.hass.config.time_zone = zone
        self.t = start
        self.eintrag = types.SimpleNamespace(entry_id="fc1", options=MappingProxyType(opt or optionen()))
        self.hass.fremde_eintraege = {"foxcore": [self.eintrag]}
        self.fc_pfad = os.path.join(self.ordner, ".storage", "foxcore_history.db")
        self.vl_pfad = os.path.join(self.ordner, ".storage", "foxhome_verlauf.db")
        spec = {"saat": 61, "von": text(start - 16 * 86400), "bis": text(start + 3 * 86400), "zone": "Europe/Berlin", "sonne_kwh": 0.15}
        self.zeilen = {z[0]: z for z in L.zeilen_aus(spec)}
        bisher = [z for s, z in self.zeilen.items() if datetime.fromisoformat(s).timestamp() + 910 <= start]
        for pfad in (self.fc_pfad, self.vl_pfad):
            VA.FoxcoreHistoryStore(pfad)._connect().close()
            L.ablage_fuellen(pfad, bisher)
        if merker:
            self.merker()
        # seit S5 (06.12.2026) mit dem Inhalt ueber dem Boden, damit FOXcores Livekanal auch battery_available_kwh fuehrt (Abschnitt F)
        self.schnapp = {SERIEN[0]: {"soc_percent": 55, "battery_capacity_kwh": 5.76, "battery_available_kwh": 2.59},
                        SERIEN[1]: {"soc_percent": 31, "battery_capacity_kwh": 2.88, "battery_available_kwh": 0.46},
                        SERIEN[2]: {"soc_percent": 78, "battery_capacity_kwh": 5.28, "battery_available_kwh": 3.59}}
        self.leistung = {SERIEN[0]: {"solar_power_w": 140, "battery_charge_flow_w": 0, "battery_discharge_w": 60, "output_w": 60},
                         SERIEN[1]: {"solar_power_w": 0, "battery_charge_flow_w": 30, "battery_discharge_w": 0, "output_w": 0},
                         SERIEN[2]: {"solar_power_w": 210, "battery_charge_flow_w": 50, "battery_discharge_w": 0, "output_w": 0}}
        self.decke = 2400.0
        self.setzen(METER, 312.0)
        self.setzen(METER_NEU, 512.0)
        self.setzen(VORLAGE, 298.4)
        self.sonne = FcFoxsun()
        self.k_fd, self.k_live = Koordinator(), Koordinator()
        self.hass.data["foxcore"] = {"fc1": {"coordinators": {"foxdure": self.k_fd, "live": self.k_live}, "solar_forecast": self.sonne}}
        self.sonne.last_forecast = prognose_lf(datetime.fromtimestamp(start, TZ).date().isoformat())
        self.fc_werte = None
        self.geschrieben_um = 0.0
        self.ohne_6a = set()
        self.heap, self.nr = [], 0
        self.vergleiche = []
        self.alle = False  # sonst nur jede 15. Sekunde und 12 s nach der Viertelstunde verglichen (Laufzeit)
        self.bilanz_folge = []
        if vorlauf:
            # FOXcore laeuft schon, wenn FOXhome startet: ein Takt des Livekanals und einer FOXdures
            self.live_takt()
            self.fd_takt()
        self.s = SH.HausSpeicherSchatten(self.hass, uhr=lambda: self.t, prognose_quelle=prognose_quelle, speicher_einstellung=einstellung)
        self.ab = self.s.anmelden()
        self.haus = sensor.FoxsunHausverbrauch(self.s, "e1")
        self.einsp = sensor.FoxsunNetzeinspeisung(self.s, "e1")
        self.speicher_sensoren = [k(self.s, "e1") for k in sensor.FOXSUN_SPEICHER]  # seit S5 (Abschnitt F)
        for e in (self.haus, self.einsp, *self.speicher_sensoren):  # bis Stufe 2d, Schritt 8 dazu der Sensor des Schattens
            asyncio.run(e.async_added_to_hass())

    def merker(self):
        SV.EigeneDatei(self.vl_pfad).merker_setzen(modus=SV.MODUS_UEBERNOMMEN, uebergabe={"um": text(self.t), "foxcore": True, "zeilen": 1})

    def setzen(self, eid, wert):
        z = A.Zustand(ha_text(wert), {"unit_of_measurement": "W"}, geaendert=self.t)
        z.entity_id = eid  # HAs Zustaende tragen ihre entity_id (HB._first_entity_id liest sie)
        A.wechsel(self.hass, eid, z, self.t)

    def zustand(self, eid, wert, einheit):
        """S5: ein Zustand mit eigener Einheit (oder ohne); wert als Text wie in HA."""
        z = A.Zustand(wert, {"unit_of_measurement": einheit} if einheit else {}, geaendert=self.t)
        z.entity_id = eid
        A.wechsel(self.hass, eid, z, self.t)

    # FOXcore -----------------------------------------------------------------------------------------------------------
    def eingaenge(self):
        """Wie FOXdures Schleife: Geraete aus der Einstellung, Ladestand und Kapazitaet aus dem Schnappschuss, Boden und Obergrenze aus
        der Einstellung; die Zeilen gerundet und nach Rangstufe sortiert (Geraete ohne Module zuletzt)."""
        fd = self.eintrag.options["foxdure"]
        ziel = HS._number(fd.get("target_soc_percent"))
        ziel = 100.0 if ziel is None else ziel
        speicher, zeilen = [], []
        for g in json.loads(fd["foxdure_devices"]):
            key = g["serial"]
            snap = self.schnapp.get(key) or {}
            soc, cap = HS._number(snap.get("soc_percent")), HS._number(snap.get("battery_capacity_kwh"))
            boden = HS._number(g.get("discharge_reserve_soc_percent"))
            mx = HS._number(g.get("max_soc_percent"))
            speicher.append(HS.Speicher(schluessel=key, kapazitaet_kwh=cap, ladestand_prozent=soc, boden_prozent=boden, max_prozent=mx,
                                        mit_modulen=bool(g["solar_fed"])))
            zeilen.append({"name": g["name"], "device_key": key, "serial": key, "soc_percent": HS._round(soc, 1),
                           "capacity_kwh": HS._round(cap, 2), "solar_fed": bool(g["solar_fed"]),
                           "discharge_reserve_soc_percent": HS._round(boden, 1), "max_soc_percent": HS._round(mx, 1), "local_ip": "192.0.2.17"})  # riegel: erlaubt (Adresse aus dem Dokumentationsnetz)
        zeilen.sort(key=lambda z: 0 if z["solar_fed"] else 1)
        return speicher, zeilen, ziel

    def fd_takt(self):
        _, zeilen, ziel = self.eingaenge()
        self.k_fd.data = {"foxdure": {"summary": {"target_soc_percent": HS._round(ziel, 1), "fleet_discharge_ceiling_w": self.decke,
                                                   "day_balance": {"computed_at": text(self.t)}, "devices": zeilen}}}

    def live_takt(self):
        snaps = [dict(self.leistung[s], soc_percent=self.schnapp[s]["soc_percent"], battery_capacity_kwh=self.schnapp[s]["battery_capacity_kwh"],
                      battery_available_kwh=self.schnapp[s].get("battery_available_kwh"), serial=s) for s in SERIEN]
        daten = HB.HomeAssistantLiveData(self.hass, self.eintrag, HB.Speicherliste(snaps)).takt(utc(self.t))
        self.k_live.data = daten
        self.fc_werte = (HB.hausverbrauch_w(daten), HB.netzeinspeisung_w(daten))

    def sonne_takt(self, saat=None):
        tag = datetime.fromtimestamp(self.t, TZ).date().isoformat()
        self.sonne.last_forecast = prognose_lf(tag, saat=int(self.t // 900) if saat is None else saat)

    def schreiben_6a(self):
        """Zur Sekunde 10: FOXcores Sammler und FOXhomes 6a schreiben die gerade beendete Viertelstunde (6a nicht zu den Zeiten in ohne_6a)."""
        zeile = self.zeilen.get(text(math.floor((self.t - 910) / 900) * 900))
        if zeile is None:
            return
        L.ablage_fuellen(self.fc_pfad, [zeile])
        if self.t not in self.ohne_6a:
            L.ablage_fuellen(self.vl_pfad, [zeile])
            self.geschrieben_um = self.t

    # FOXhome -----------------------------------------------------------------------------------------------------------
    def erwartet(self, t, prognose=None):
        """zahlen() auf FOXhomes Datei (query_range), mit FOXdures Speichern (Schluessel wie FOXdure) und FOXsuns Instanz."""
        speicher, _, ziel = self.eingaenge()
        return HS.zahlen(VA.FoxcoreHistoryStore(self.vl_pfad), utc(t), self.sonne if prognose is None else prognose, speicher, ziel, self.decke)

    def bilanz(self):
        self.s._eigen_bilanz_zeit(utc(self.t))
        self.bilanz_folge.append((self.t, self.s.bilanz_ok, self.s.haus_w, self.s.einspeisung_w, self.fc_werte))

    def zahlen(self):
        vorher = self.s.eigene["zahlen"]
        self.s._eigen_zahlen_zeit(utc(self.t))
        st = self.s._eigen_stand
        probe = self.alle or round(self.t) % 15 == 0 or round(self.t) % 900 == 12
        if probe and self.s.eigene["zahlen"] > vorher and st is not None and st.start >= self.geschrieben_um:
            fh = self.s.stand_zahlen
            self.vergleiche.append((self.t, unterschiede(self.erwartet(self.t), fh, "zahlen")))

    # Zeitplan ----------------------------------------------------------------------------------------------------------
    def plan(self, t, fn):
        heapq.heappush(self.heap, (t, self.nr, fn))
        self.nr += 1

    def betrieb(self, von, bis, fd=True, live=True, sonne=True, zahlen_spaet=0.0):
        m = math.floor(von / 60) * 60
        while m < bis:
            for s in range(0, 60, 2):
                if von <= m + s < bis:
                    self.plan(m + s, self.bilanz)
                if live and von <= m + s + 0.7 < bis:
                    self.plan(m + s + 0.7, self.live_takt)
            for s in range(0, 60, 3):
                if von <= m + s < bis:
                    self.plan(m + s + zahlen_spaet, self.zahlen)  # zahlen_spaet: HA ruft mit der echten Zeit (zeitgeber.py)
            if fd:
                for s in (1.3, 31.3):
                    if von <= m + s < bis:
                        self.plan(m + s, self.fd_takt)
            if m % 900 == 0:
                if von <= m + 10 < bis:
                    self.plan(m + 10, self.schreiben_6a)
                if sonne and von <= m + 5.5 < bis:
                    self.plan(m + 5.5, self.sonne_takt)
            m += 60

    def bis(self, t_ende):
        while self.heap and self.heap[0][0] <= t_ende:
            t, _, fn = heapq.heappop(self.heap)
            self.t = max(self.t, t)
            fn()
        self.t = max(self.t, t_ende)

    def lesungen(self):
        return self.s.kosten.werte.get("lesen", [0])[0]


# =====================================================================================================================
# Die Welt mit der Einstellung (S5; seit Stufe 2d, Schritt 6 die einzige Quelle der eigenen Rechnung)
# =====================================================================================================================
SE = SH.SE


def r(x, n):
    return None if x is None else round(x, n)


fuenf = lambda s: (s.sonne_w, s.speicher_w, s.speicher_soc, s.speicher_inhalt_kwh, s.speicher_kapazitaet_kwh)  # noqa: E731

# Drei Speicher wie auf der Anlage mit erfundenen Entitaeten, Einheiten gemischt (Wh, kW, ohne); ein eigener Netzzaehler, nicht FOXcores
# fest verdrahteter (der bleibt bei 312 W stehen). Seit Stufe 2d, Schritt 6 ohne den Schluessel der Quelle (er gilt nicht mehr, Abschnitt F)
NETZ_E = "sensor.netz_einstellung"
OPT_E = {"speicher_netz": NETZ_E, "speicher_ladeziel": 90,
         "speicher_liste": [
             {"ladestand": "sensor.sp1_ladestand", "kapazitaet": "sensor.sp1_kapazitaet", "boden": "number.sp1_min_soc",
              "obergrenze": "number.sp1_soc_set", "sonne": "sensor.sp1_sonne", "laden": "sensor.sp1_laden", "entladen": "sensor.sp1_entladen",
              "abgabe": 2400},
             {"ladestand": "sensor.sp2_ladestand", "kapazitaet": 2.88, "inhalt": "sensor.sp2_inhalt", "boden": 15,
              "obergrenze": "number.sp2_soc_set", "laden": "sensor.sp2_laden", "entladen": "sensor.sp2_entladen", "abgabe": "number.sp2_abgabe"},
             {"ladestand": "sensor.sp3_ladestand", "kapazitaet": "sensor.sp3_kapazitaet", "boden": "number.sp3_min_soc", "obergrenze": 99,
              "sonne": "sensor.sp3_sonne", "laden": "sensor.sp3_laden", "entladen": "sensor.sp3_entladen", "abgabe": 2400}]}
ZUSTAENDE_E = {
    "sensor.sp1_ladestand": ("55", "%"), "sensor.sp1_kapazitaet": ("5760", "Wh"), "number.sp1_min_soc": ("10", "%"),
    "number.sp1_soc_set": ("100", "%"), "sensor.sp1_sonne": ("0.14", "kW"), "sensor.sp1_laden": ("0", "W"), "sensor.sp1_entladen": ("60", "W"),
    "sensor.sp2_ladestand": ("31", "%"), "sensor.sp2_inhalt": ("0.4608", "kWh"), "number.sp2_soc_set": ("95", "%"),
    "sensor.sp2_laden": ("30", "W"), "sensor.sp2_entladen": ("0", "W"), "number.sp2_abgabe": ("0.8", "kW"),
    "sensor.sp3_ladestand": ("78", "%"), "sensor.sp3_kapazitaet": ("5.28", "kWh"), "number.sp3_min_soc": ("10", None),
    "sensor.sp3_sonne": ("210", "W"), "sensor.sp3_laden": ("50", "W"), "sensor.sp3_entladen": ("0", "W"),
}
EIGEN_F = L.Prognose(prognose_lf(datetime.fromtimestamp(START, TZ).date().isoformat(), saat=77))
EINHEITEN = {"W": {"W": 1.0, "kW": 1000.0}, "kWh": {"kWh": 1.0, "Wh": 1 / 1000}, "%": {"%": 1.0}}
EIGENE = object()  # Vorgabe der Prognose-Quelle: die eigene Prognose der Welt


class WeltE(Welt):
    """Die Einstellung: Zustaende der Speicher wie von zendure_ha (je Geraet Ladestand, Leistungen, Grenzen), FOXcore ganz weg (oder
    mit eigenen, anderen Zahlen da: foxcore=True). Die Erwartungen rechnet die Welt von Hand aus ihren eigenen Zustaenden, nicht ueber den
    Kern. Die Prognose kommt aus prognose_quelle, als Vorgabe die eigene der Welt (self.prognose, anfangs wie EIGEN_F); sonne_takt ersetzt
    sie wie FOXsun seine."""

    def __init__(self, opt_e=None, foxcore=False, prognose_quelle=EIGENE, **kw):
        self.prognose = L.Prognose(copy.deepcopy(EIGEN_F.last_forecast))
        if prognose_quelle is EIGENE:
            prognose_quelle = lambda: self.prognose  # noqa: E731
        super().__init__(einstellung=SE.einstellung(OPT_E if opt_e is None else opt_e), vorlauf=foxcore, prognose_quelle=prognose_quelle,
                         **kw)
        self.werte = {}
        for eid, (wert, einheit) in ZUSTAENDE_E.items():
            self.zustand(eid, wert, einheit)
        self.zustand(NETZ_E, "312.0", "W")
        if not foxcore:
            self.hass.data.pop("foxcore", None)
            self.hass.fremde_eintraege = {}

    def zustand(self, eid, wert, einheit):
        if getattr(self, "werte", None) is not None:
            self.werte[eid] = (wert, einheit)
        super().zustand(eid, wert, einheit)

    def sonne_takt(self, saat=None):
        """FOXsun ersetzt seine Prognose (gelesen wird sie nicht mehr), die Welt ihre eigene ebenso, mit anderer Saat."""
        super().sonne_takt(saat)
        tag = datetime.fromtimestamp(self.t, TZ).date().isoformat()
        self.prognose.last_forecast = prognose_lf(tag, saat=int(self.t // 900) + 7 if saat is None else saat + 7)

    def zahl(self, eid, ziel):
        """Der Wert von Hand: Zahl oder None (unbekannt, nicht verfuegbar, fremde Einheit); ohne Einheit wie er steht."""
        wert, einheit = self.werte.get(eid, (None, None))
        try:
            x = float(wert)
        except (TypeError, ValueError):
            return None
        if einheit is None:
            return x
        faktor = EINHEITEN[ziel].get(einheit)
        return None if faktor is None else x * faktor

    def von_hand(self):
        z = self.zahl
        soc = [z("sensor.sp1_ladestand", "%"), z("sensor.sp2_ladestand", "%"), z("sensor.sp3_ladestand", "%")]
        kap = [z("sensor.sp1_kapazitaet", "kWh"), 2.88, z("sensor.sp3_kapazitaet", "kWh")]
        boden = [z("number.sp1_min_soc", "%"), 15.0, z("number.sp3_min_soc", "%")]
        ober = [z("number.sp1_soc_set", "%"), z("number.sp2_soc_set", "%"), 99.0]
        sonne = [z("sensor.sp1_sonne", "W"), None, z("sensor.sp3_sonne", "W")]
        laden = [z(f"sensor.sp{i}_laden", "W") for i in (1, 2, 3)]
        entladen = [z(f"sensor.sp{i}_entladen", "W") for i in (1, 2, 3)]

        def ueber_boden(i):
            return None if None in (soc[i], kap[i], boden[i]) else max(0.0, kap[i] * (soc[i] - boden[i]) / 100)

        inhalt = [ueber_boden(0), z("sensor.sp2_inhalt", "kWh"), ueber_boden(2)]
        abgabe = [2400.0, z("number.sp2_abgabe", "W"), 2400.0]

        def summe(werte):
            da = [x for x in werte if x is not None]
            t = 0.0
            for x in da:
                t += x
            return t if da else None

        # die Bilanz mit je Geraet gerundeten Werten wie FOXcores Geraete aus zendure_ha (Leistung und Ladestand 1, kWh 2 Stellen)
        r1 = lambda werte: [r(x, 1) for x in werte]  # noqa: E731
        s_sonne, s_laden, s_entladen = summe(r1(sonne)), summe(r1(laden)), summe(r1(entladen))
        akku = None if s_laden is None and s_entladen is None else float(s_entladen or 0) - float(s_laden or 0)
        netz = z(NETZ_E, "W")
        haus = max(float(s_sonne or 0) + netz + float(akku or 0), 0.0)
        gewichtet, kap_summe = 0.0, 0.0
        for so, ka in zip(r1(soc), [r(x, 2) for x in kap]):
            if so is not None and ka is not None and ka > 0:
                gewichtet += so * ka
                kap_summe += ka
        bilanz = (r(haus, 1), r(max(-netz, 0.0), 1), r(s_sonne, 1), r(akku, 1), r(gewichtet / kap_summe if kap_summe else None, 1),
                  r(summe([None if x is None else round(max(0.0, x), 2) for x in inhalt]), 2), r(summe([r(x, 2) for x in kap]), 2))
        speicher = [HS.Speicher(schluessel=f"speicher_{i + 1}", kapazitaet_kwh=kap[i], ladestand_prozent=soc[i], boden_prozent=boden[i],
                                max_prozent=ober[i], mit_modulen=i != 1) for i in range(3)]
        # die Decke braucht zahlen() nur mit allen Boeden (sonst rechnet es nicht); fuer die Bilanz bleibt sie ohne Boden ungerechnet
        teile = [(abgabe[i] if soc[i] > boden[i] else 0.0) for i in range(3)
                 if abgabe[i] is not None and soc[i] is not None and boden[i] is not None]
        return bilanz, speicher, 90.0, (round(sum(teile), 0) if teile else None)

    def erwartet(self, t, prognose=None):
        """zahlen() auf FOXhomes Datei (query_range) mit den Speichern, dem Ladeziel und der Decke von Hand und der eigenen Prognose."""
        _, speicher, ziel, decke = self.von_hand()
        return HS.zahlen(VA.FoxcoreHistoryStore(self.vl_pfad), utc(t), self.prognose if prognose is None else prognose, speicher, ziel, decke)

    def bilanz(self):
        self.s._eigen_bilanz_zeit(utc(self.t))
        werte = (self.s.haus_w, self.s.einspeisung_w) + fuenf(self.s)
        lage = (self.werte.get("sensor.sp2_ladestand", ("",))[0] == "unavailable", self.werte.get("sensor.sp3_sonne", ("", ""))[1] == "A",
                self.werte.get("sensor.sp2_entladen", ("",))[0] == "unknown")
        self.bilanz_folge.append((self.t, self.s.bilanz_ok, werte, self.von_hand()[0], lage))


# =====================================================================================================================
# A  Anmeldung
# =====================================================================================================================
# Bis Stufe 2d, Schritt 8 hier zuerst "A nicht uebernommen: wie bisher der Blick alle 5 s und die Lauscher an FOXcores zwei Sensoren"
w = WeltE(foxcore=True)
mein = sorted((a.__name__, sek) for a, sek in A.MINUTEN if getattr(a, "__self__", None) is w.s)
hoerer = [ids for ids, a in A.ZUSTANDSHOERER + A.MELDEHOERER if getattr(a, "__self__", None) is w.s]
check("A genau der eigene Takt - die Bilanz zu jeder geraden Sekunde, zahlen() zu jeder dritten; kein Lauscher an FOXcore",
      mein == [("_eigen_bilanz_zeit", tuple(range(0, 60, 2))), ("_eigen_zahlen_zeit", tuple(range(0, 60, 3)))] and not hoerer, str(mein))
check("A die Lesungen von FOXhomes Verlauf fallen auf Takte von zahlen() (12 s nach der Viertelstunde, nachgelesen zur Sekunde 27 und 57)",
      SH.EIGEN_LESE_S in SH.EIGEN_ZAHLEN_SEKUNDEN and set(SH.LESE_SEKUNDEN) <= set(SH.EIGEN_ZAHLEN_SEKUNDEN) and SH.EIGEN_LESE_S == 12)

# =====================================================================================================================
# B  Bilanz
# =====================================================================================================================
# Eine Stunde: Netz, Ladestaende und Leistungen wechseln je Minute (0,3 s nach FOXhomes Takt), zeitweise fehlt ein Wert oder traegt eine
# fremde Einheit; FOXcore laeuft daneben (Livekanal, FOXdure, FOXsun). Jede Bilanz exakt gegen die Werte von Hand (bis Stufe 2d, Schritt 6
# hier Zelle fuer Zelle gegen FOXcores Livekanal, mit seinen Summen als Speicher)
r5 = random.Random(11)
for k in range(0, 3600, 60):
    t_w = w.t + 60 + k + 0.3

    def wechseln(k=k, a=r5.randint(5, 100), b=r5.randint(5, 100), c=r5.randint(5, 100), n=round(r5.uniform(-1500.0, 2600.0), 1),
                 s1=round(r5.uniform(0.0, 0.9), 3), s3=r5.randint(0, 400), l1=r5.randint(0, 600), e2=r5.randint(0, 300),
                 i2=round(r5.uniform(0.0, 2.4), 4)):
        w.zustand(NETZ_E, str(n), "W")
        w.zustand("sensor.sp1_ladestand", str(a), "%")
        w.zustand("sensor.sp2_ladestand", "unavailable" if k % 900 == 300 else str(b), "%")
        w.zustand("sensor.sp3_ladestand", str(c), "%")
        w.zustand("sensor.sp1_sonne", str(s1), "kW")
        w.zustand("sensor.sp3_sonne", str(s3), "A" if k % 900 == 600 else "W")
        w.zustand("sensor.sp1_laden", str(l1), "W")
        w.zustand("sensor.sp2_entladen", "unknown" if k % 1200 == 0 else str(e2), "W")
        w.zustand("sensor.sp2_inhalt", str(i2), "kWh")
    w.plan(t_w, wechseln)
w.betrieb(w.t + 1, w.t + 3601)
w.bis(w.t + 3601)
folge = list(w.bilanz_folge)
gleich_b = [b for b in folge if b[1] and repr(b[2]) == repr(b[3])]  # seit Stufe 2d, Schritt 8 nicht mehr "gleich" (das Orakel heisst so)
check("B eine Stunde: jede Bilanz exakt wie von Hand (Hausverbrauch, Einspeisung und die fuenf Werte der Speicher), FOXcore lief daneben",
      len(folge) >= 1790 and len(gleich_b) == len(folge),
      f"{len(gleich_b)} von {len(folge)}: {[b for b in folge if b not in gleich_b][:2]}")
check("B darunter Takte ohne Ladestand eines Speichers, mit fremder Einheit an einer Sonne, ohne Entladen eines Speichers, mit Einspeisung "
      "und mit Bezug",
      all(sum(1 for b in folge if b[4][i]) >= 30 for i in range(3)) and any(b[3][1] and b[3][1] > 0 for b in folge)
      and any(b[3][1] == 0.0 for b in folge) and len({b[3][4] for b in folge}) > 30 and len({b[3][2] for b in folge}) > 30,
      str([sum(1 for b in folge if b[4][i]) for i in range(3)]))
check("B gezaehlt: jede Bilanz, kein fehlender Eingang, kein Rechenfehler",
      w.s.eigene["bilanz"] == len(w.bilanz_folge) and w.s.eigene["eingang_fehlt"] == 0 and w.s.rechenfehler == 0 and w.s.bilanz_ok is True
      and not w.s.gruende, f"{w.s.eigene} {w.s.rechenfehler} {w.s.gruende} {len(w.bilanz_folge)}")

# Der Netzzaehler der Einstellung, nicht FOXcores fest verdrahteter; faellt er aus, gilt wie bei FOXcore der fest verdrahtete
# (kern/haus_bilanz.LIVE_SOURCES, 312 W), fallen beide aus, der Hausverbrauch aus der Vorlage (298,4 W) und die Einspeisung unbekannt
wz = WeltE(foxcore=True)
wz.zustand(NETZ_E, "512.0", "W")
wz.t += 1.3
wz.bilanz()
check("B der Netzzaehler der Einstellung (512 W), nicht der fest verdrahtete (312 W): Hausverbrauch 842 W",
      wz.s.haus_w == 842.0 == wz.von_hand()[0][0] and wz.s.einspeisung_w == 0.0 and wz.s.bilanz_ok, f"{wz.s.haus_w} {wz.s.einspeisung_w}")
wz.zustand(NETZ_E, "unavailable", "W")
wz.t += 1.3
wz.s._eigen_bilanz_zeit(utc(wz.t))  # von Hand rechnet die Welt nur mit ihrem Netzzaehler
check("B der Netzzaehler der Einstellung faellt aus: der fest verdrahtete als Rueckfall wie bei FOXcore (Hausverbrauch 642 W)",
      (wz.s.haus_w, wz.s.einspeisung_w) == (642.0, 0.0) and wz.s.bilanz_ok, f"{wz.s.haus_w} {wz.s.einspeisung_w}")
wz.setzen(METER, "unavailable")
wz.t += 1.3
wz.s._eigen_bilanz_zeit(utc(wz.t))
check("B beide Zaehler nicht verfuegbar: der Hausverbrauch aus der Vorlage, die Einspeisung unbekannt - wie FOXcore",
      (wz.s.haus_w, wz.s.einspeisung_w) == (298.4, None) and wz.s.bilanz_ok is True, f"{wz.s.haus_w} {wz.s.einspeisung_w}")
check("B Sensoren dabei: Hausverbrauch 298.4, Einspeisung verfuegbar ohne Wert (HA: unknown, wie FOXcores)",
      wz.haus.available and wz.haus.native_value == 298.4 and wz.einsp.available and wz.einsp.native_value is None)

# =====================================================================================================================
# C  Sensoren
# =====================================================================================================================
def eingerichtet(schatten):
    gesammelt = []
    eintrag = types.SimpleNamespace(entry_id="e1", runtime_data=types.SimpleNamespace(haus_speicher=schatten))
    asyncio.run(sensor.async_setup_entry(None, eintrag, gesammelt.extend))
    return gesammelt


ent_ein = eingerichtet(w.s)
ent_aus = eingerichtet(None)  # die Haus- und Speicherzahlen starten nicht (bis Stufe 2d, Schritt 8: ohne die Uebernahme)
foxsun_ein = [e for e in ent_ein if isinstance(e, sensor._FoxsunLeistung)]
# 06.12.2026, S5: dazu die fuenf Werte der Speicher; den Sensor des Schattens legt die Einrichtung seit Stufe 2c (09.12.2026) nicht mehr
# an, seit Stufe 2d, Schritt 8 gibt es seine Klasse nicht mehr
check("C die zwei Sensoren nur mit den Haus- und Speicherzahlen angelegt (ohne sie keiner, mit ihnen beide und seit S5 die fuenf der "
      "Speicher)",
      not [e for e in ent_aus if isinstance(e, sensor._FoxsunLeistung)]
      and sorted(type(e).__name__ for e in foxsun_ein) == ["FoxsunHausverbrauch", "FoxsunNetzeinspeisung", "FoxsunSonnenleistung",
                                                           "FoxsunSpeicherInhalt", "FoxsunSpeicherKapazitaet", "FoxsunSpeicherLadestand",
                                                           "FoxsunSpeicherleistung"])
# Seit Stufe 1 der Gliederung (09.12.2026, teile.py): Name ohne Geraet am Geraet FOXsun, HA zeigt weiter "FOXsun Hausverbrauch"; die
# entity_id setzt der Sensor selbst (vorher aus dem Namen abgeleitet, dieselbe)
check("C Namen und Kennungen: Hausverbrauch / Netzeinspeisung am Geraet FOXsun (in HA 'FOXsun ...'), feste entity_id sensor.foxsun_*, "
      "unique_id e1_foxsun_*",
      [(e._attr_name, e.entity_id, e._attr_unique_id, e._attr_device_info["name"]) for e in (w.haus, w.einsp)]
      == [("Hausverbrauch", "sensor.foxsun_hausverbrauch", "e1_foxsun_hausverbrauch", "FOXsun"),
          ("Netzeinspeisung", "sensor.foxsun_netzeinspeisung", "e1_foxsun_netzeinspeisung", "FOXsun")]
      and all(e._attr_has_entity_name is True for e in (w.haus, w.einsp)))
check("C wie FOXcores: Leistung, Messwert, W; meldet sich selbst (nicht abgefragt)",
      all(e._attr_device_class == "power" and e._attr_state_class == "measurement" and e._attr_native_unit_of_measurement == "W"
          and e.should_poll is False for e in (w.haus, w.einsp)))
check("C die fuenf Sensoren der Speicher: feste entity_id sensor.foxsun_*, unique_id e1_foxsun_*, Klasse und Einheit wie FOXcores (Leistung "
      "W, Leistung W, Batterie %, ohne Klasse kWh, ohne Klasse kWh), Messwert, nicht abgefragt",
      [(x.entity_id, x._attr_unique_id, x._attr_device_class, x._attr_native_unit_of_measurement) for x in w.speicher_sensoren]
      == [("sensor.foxsun_sonnenleistung", "e1_foxsun_sonnenleistung", "power", "W"),
          ("sensor.foxsun_speicherleistung", "e1_foxsun_speicherleistung", "power", "W"),
          ("sensor.foxsun_speicher_ladestand", "e1_foxsun_speicher_ladestand", "battery", "%"),
          ("sensor.foxsun_speicher_inhalt", "e1_foxsun_speicher_inhalt", None, "kWh"),
          ("sensor.foxsun_speicher_kapazitaet", "e1_foxsun_speicher_kapazitaet", None, "kWh")]
      and all(x._attr_state_class == "measurement" and x.should_poll is False and x._attr_has_entity_name is True
              and x._attr_device_info["name"] == "FOXsun" for x in w.speicher_sensoren),  # seit Stufe 1 der Gliederung am Geraet FOXsun
      str([(x.entity_id, x._attr_unique_id, x._attr_device_class, x._attr_native_unit_of_measurement) for x in w.speicher_sensoren]))
check("C die sieben Sensoren zeigen die Werte der letzten Bilanz, verfuegbar mit ihr",
      (w.haus.native_value, w.einsp.native_value) + tuple(x.native_value for x in w.speicher_sensoren) == folge[-1][2]
      and all(x.available for x in [w.haus, w.einsp, *w.speicher_sensoren]), str(folge[-1]))
wechsel_haus = sum(1 for a, b in zip([None] + folge, folge)
                   if a is None or (a[1], repr(a[2][0] if a[1] else None)) != (b[1], repr(b[2][0] if b[1] else None)))
wechsel_sonne = sum(1 for a, b in zip([None] + folge, folge)
                    if a is None or (a[1], repr(a[2][2] if a[1] else None)) != (b[1], repr(b[2][2] if b[1] else None)))
check("C schreiben nur bei Aenderung (Wert oder Verfuegbarkeit), nicht alle 2 s: der Hausverbrauch und die Sonnenleistung",
      getattr(w.haus, "geschrieben", 0) == wechsel_haus < len(folge) and getattr(w.speicher_sensoren[0], "geschrieben", 0) == wechsel_sonne
      < len(folge), f"{getattr(w.haus, 'geschrieben', 0)} {wechsel_haus} {getattr(w.speicher_sensoren[0], 'geschrieben', 0)} {wechsel_sonne}")
check("C derselbe Zustand wie von Hand (wie HA ihn schreibt)",
      ha_text(w.haus.native_value) == ha_text(folge[-1][3][0]) and ha_text(w.einsp.native_value) == ha_text(folge[-1][3][1]))
w.t += 2.0
w.bilanz()  # nimmt den letzten Wechsel der Stunde mit (0,3 s nach dem letzten Takt)
vorher = getattr(w.haus, "geschrieben", 0)
w.t += 2.0
w.bilanz()
check("C gleicher Wert im naechsten Takt: kein neues Schreiben", getattr(w.haus, "geschrieben", 0) == vorher)
for f in w.haus.__dict__.get("_beim_entfernen", []) + w.einsp.__dict__.get("_beim_entfernen", []):
    f()
check("C entfernt: die Sensoren hoeren nicht mehr zu", w.haus._pruefen not in w.s.werte_zuhoerer and w.einsp._pruefen not in w.s.werte_zuhoerer)

# =====================================================================================================================
# D  zahlen()
# =====================================================================================================================
check("D eine Stunde: zahlen() gerechnet, jedes Ergebnis mit aktuellem Stand exakt wie zahlen() von Hand auf FOXhomes Datei (Speicher "
      "speicher_1..3, Ladeziel 90, Abgabedecke aus Nennleistungen und Ladestaenden; 13 Felder)",
      len(w.vergleiche) >= 240 and all(not d for _, d in w.vergleiche),
      f"{len(w.vergleiche)} {[(text(t), d) for t, d in w.vergleiche if d][:3]}")
check("D verglichen auch nach jeder neuen Viertelstunde (6a schrieb um :10, gelesen um :12)",
      sum(1 for t, _ in w.vergleiche if (t % 900) == 12) >= 4, str([text(t) for t, _ in w.vergleiche if (t % 900) == 12]))
check("D gelesen: beim ersten Takt und 12 s nach jeder Viertelstunde, sonst nicht (die neue Zeile war jedes Mal da)",
      w.lesungen() == 1 + 4 and w.s.lesungen["gelesen"] == 5 and w.s.verlauf_bereit is True, f"{w.lesungen()} {w.s.lesungen}")
st_vor = [t for t, _ in w.vergleiche]
check("D zwischen :10 und :12 rechnet zahlen() mit dem Stand vor der neuen Viertelstunde (nicht verglichen), danach mit ihr",
      not [t for t in st_vor if 10 <= t % 900 < 12] and w.s._eigen_stand.hat(SH.erwartete_viertelstunde(w.t)))
check("D gezaehlt: kein fehlender Eingang, keine Ausnahme, nichts ausgelassen; bereit",
      w.s.eigene["eingang_fehlt"] == 0 and w.s.eigene["ausnahmen"] == 0 and w.s.eigene["ausgelassen"] == 0 and w.s.bereit,
      f"{w.s.eigene} {w.s.gruende}")
check("D je neuem Prognose-Objekt eine Kopie (die Prognose wechselt 5,5 s nach jeder Viertelstunde), nicht je Takt",
      w.s.kosten.werte["prognose_kopie"][0] == 1 + 4, str(w.s.kosten.werte.get("prognose_kopie")))
check("D das Ergebnis traegt die 13 Felder von FOXdures Zusammenfassung, die Zeit des Takts in day_balance",
      tuple(w.s.stand_zahlen) == SH.FELDER and w.s.stand_zahlen["day_balance"]["computed_at"] == text(w.s.zahlen_um))

# Ohne die Uebergabe von 6a (kein Merker) rechnet zahlen() nicht; gelesen wird nur der Merker, alle 30 s
wm = WeltE(merker=False)
wm.alle = True
wm.betrieb(wm.t + 1, wm.t + 241, fd=False, live=False)
wm.bis(wm.t + 241)
check("D ohne Uebergabe von 6a: kein zahlen(), Grund verlauf; nur der Merker gelesen (erster Takt, 10:00:12, achtmal Sekunde 27 und 57)",
      wm.s.stand_zahlen is None and wm.s.verlauf_bereit is False and set(wm.s.gruende) == {"verlauf"} and wm.s.gruende["verlauf"] > 70 and wm.s.lesungen["gelesen"] == 0
      and wm.lesungen() == 1 + 1 + 8 and wm.s.bereit is False, f"{wm.s.gruende} {wm.lesungen()} {wm.s.lesungen}")
# bis Stufe 2d, Schritt 8 hier: "D waehrenddessen meldet sich der Sensor des Schattens nicht bei jedem fehlenden Eingang"
SV.EigeneDatei(wm.vl_pfad).merker_setzen(modus=SV.MODUS_UEBERNOMMEN)
wm.betrieb(wm.t + 1, wm.t + 61, fd=False, live=False)
wm.bis(wm.t + 61)
check("D Merker uebernommen, aber ohne Uebergabe: noch nicht bereit", wm.s.verlauf_bereit is False and wm.s.stand_zahlen is None)
wm.merker()
t_merker = wm.t
wm.betrieb(wm.t + 1, wm.t + 121, fd=False, live=False)
wm.bis(wm.t + 121)
erst = min((t for t, _ in wm.vergleiche), default=None)
check("D 6a macht die Uebergabe: zur naechsten Sekunde 27 oder 57 gelesen, ab da zahlen(), exakt",
      erst is not None and erst - t_merker <= 33 and wm.s.verlauf_bereit and all(not d for _, d in wm.vergleiche) and wm.s.bereit,
      f"{erst and erst - t_merker} {wm.s.lesungen}")

# 6a schreibt eine Viertelstunde nicht (H6): nachgelesen hoechstens NACHLESEN_MAX-mal
wn = WeltE()
wn.betrieb(wn.t + 1, wn.t + 1000, fd=False, live=False)
q = math.ceil(wn.t / 900) * 900
wn.ohne_6a.add(q + 10)
wn.bis(q + 9)
vor_n = wn.lesungen()
wn.bis(q + 899)
check("D die neue Viertelstunde fehlt: um :12 gelesen, dann NACHLESEN_MAX-mal (Sekunde 27 und 57), dann nicht mehr bis zur naechsten",
      wn.lesungen() - vor_n == 1 + SH.NACHLESEN_MAX == 5 and not wn.s._eigen_stand.hat(SH.erwartete_viertelstunde(wn.t)),
      f"{wn.lesungen() - vor_n}")
check("D dabei weiter zahlen() mit dem Stand, den 6a geschrieben hat (exakt gegen die Datei)", all(not d for _, d in wn.vergleiche)
      and wn.s.eigene["eingang_fehlt"] == 0, f"{wn.s.eigene} {wn.s.gruende} {[(text(t), d) for t, d in wn.vergleiche if d][:3]}")

# Die Prognose-Quelle (6b): sie gilt, keine andere, auch nicht FOXsuns Instanz bei FOXcore
eigen = L.Prognose(prognose_lf(datetime.fromtimestamp(START, TZ).date().isoformat(), saat=99))
wp = WeltE(foxcore=True, prognose_quelle=lambda: eigen)
wp.t += 1.7
wp.zahlen()
check("D die Prognose-Quelle gilt: zahlen() exakt mit ihr, nicht mit einer anderen und nicht mit FOXsuns Instanz bei FOXcore",
      wp.s.stand_zahlen is not None and not unterschiede(wp.erwartet(wp.t, eigen), wp.s.stand_zahlen)
      and unterschiede(wp.erwartet(wp.t), wp.s.stand_zahlen) and unterschiede(wp.erwartet(wp.t, wp.sonne), wp.s.stand_zahlen),
      str(wp.s.gruende))


def quelle_wirft():
    raise RuntimeError("Quelle kaputt")


for q_fn, name in ((quelle_wirft, "wirft"), (lambda: None, "ohne Objekt")):
    wq = WeltE(foxcore=True, prognose_quelle=q_fn)
    wq.t += 1.7
    wq.zahlen()
    check(f"D Prognose-Quelle {name}: kein zahlen(), Grund prognose, kein Rechenfehler (FOXsuns Instanz bei FOXcore springt nicht ein)",
          wq.s.stand_zahlen is None and wq.s.gruende.get("prognose") == 1 and wq.s.rechenfehler == 0, str(wq.s.gruende))

# Andere Zone
wu = WeltE(zone="UTC")
wu.t += 1.7
wu.zahlen()
check("D HA in anderer Zone: kein zahlen() (der Kern rechnet in Europe/Berlin), Grund zone", wu.s.stand_zahlen is None
      and wu.s.gruende.get("zone") == 1, str(wu.s.gruende))

# Eine Ausnahme im Kern; ein Takt, waehrend der vorige noch rechnet
wx = WeltE()
wx.t += 1.7
original = SH.HS.zahlen


def kern_wirft(*a, **k):
    raise RuntimeError("Kern kaputt")


SH.HS.zahlen = kern_wirft
try:
    wx.zahlen()
finally:
    SH.HS.zahlen = original
check("D Ausnahme im Kern: gezaehlt (Ausnahme und Rechenfehler), Fehler nur mit Art und Stelle (bis Stufe 2d, Schritt 8 dazu der Wert "
      "des Sensors des Schattens 1)",
      wx.s.eigene["ausnahmen"] == 1 and wx.s.rechenfehler == 1
      and wx.s.fehler.startswith("RuntimeError (") and "Kern kaputt" not in wx.s.fehler and wx.s._eigen_rechnet is False, str(wx.s.fehler))
wx.t += 3.0
wx.zahlen()
check("D danach wieder zahlen(), Fehler geloescht", wx.s.stand_zahlen is not None and wx.s.fehler is None)
wx.s._eigen_rechnet = True
wx.t += 3.0
wx.zahlen()
check("D ein Takt, waehrend der vorige noch rechnet: ausgelassen", wx.s.eigene["ausgelassen"] == 1)
wx.s._eigen_rechnet = False

# =====================================================================================================================
# E  Ruhe und Schutz
# =====================================================================================================================
# Bis Stufe 2d, Schritt 8 hier "E kein Vergleich" (weder Takte noch Bilanz verglichen, obwohl FOXcore lief) und drei Pruefungen am Sensor
# des Schattens (selten gemeldet, Attribute uebernommen, keine Kennung und keine Entitaet der Einstellung); beides ging mit dem Vergleich
vor_fc = copy.deepcopy((w.k_fd.data, w.k_live.data, w.sonne.last_forecast, dict(w.eintrag.options)))
for _ in range(5):
    w.t += 3.0
    w.bilanz()
    w.zahlen()
check("E FOXcores Objekte unberuehrt: Geraetezeilen, Livekanal, Prognose und Einstellung nach FOXhomes Takten wie davor",
      (w.k_fd.data, w.k_live.data, w.sonne.last_forecast, dict(w.eintrag.options)) == vor_fc)
check("E V13: in keiner Welt ein Dienstaufruf oder ein Ereignis",
      all(x.hass.services.aufrufe == [] and x.hass.bus.gefeuert == [] for x in (w, wz, wm, wn, wp, wq, wu, wx)))
we = WeltE(foxcore=True)
we.betrieb(we.t + 1, lokal(2026, 12, 4, 10, 7))
we.bis(lokal(2026, 12, 4, 10, 0, 11.0))
vor = (sha(we.vl_pfad), sha(we.fc_pfad), we.lesungen())
we.bis(lokal(2026, 12, 4, 10, 6))
check("E beide Dateien nur gelesen: von 10:00:11 bis 10:06 (darin die Lesung um 10:00:12) FOXhomes Verlauf und FOXcores Datei unveraendert",
      (sha(we.vl_pfad), sha(we.fc_pfad)) == vor[:2] and we.lesungen() == vor[2] + 1, f"{we.lesungen()} {vor[2]}")
for f in we.ab:
    f()
z_vor = (dict(we.s.eigene), we.lesungen())
we.t += 3.0
we.s._eigen_bilanz_zeit(utc(we.t))
we.s._eigen_zahlen_zeit(utc(we.t))
check("E abgemeldet: kein Takt mehr, keine Lesung", (dict(we.s.eigene), we.lesungen()) == z_vor
      and not [a for a, _ in A.MINUTEN if getattr(a, "__self__", None) is we.s])

# 04.12.2026: HA ruft den Zeitgeber mit der echten Zeit; kommt der Takt von :12 1,3 s spaet, liest FOXhome seinen Verlauf trotzdem
# dann und nicht erst zur Sekunde 27 (zeitgeber.py)
wg = WeltE()
wg.betrieb(wg.t + 1, lokal(2026, 12, 4, 10, 7), fd=False, live=False, zahlen_spaet=1.3)
wg.bis(lokal(2026, 12, 4, 10, 0, 11.0))
vor_g = wg.lesungen()
wg.bis(lokal(2026, 12, 4, 10, 0, 14.0))
check("E Takte 1,3 s spaet: die Lesung von :12 kommt mit dem Takt um :13,3, nicht erst zur Sekunde 27", wg.lesungen() == vor_g + 1,
      f"{wg.lesungen()} {vor_g}")
for f in wg.ab:
    f()

# =====================================================================================================================
# F  Die Einstellung im Einzelnen
# =====================================================================================================================
we5 = WeltE()
erste = we5.von_hand()[0]
we5.t += 1.0
we5.bilanz()
check("F ohne FOXcore ein Takt: Hausverbrauch 642 W (Sonne 140 + 210, Netz 312, Akku 60 - 80), Einspeisung 0, Sonne 350 W, Speicher "
      "-20 W, Ladestand 58,8 % (nach Kapazitaet gewichtet), Inhalt 6,64 kWh, Kapazitaet 13,92 kWh",
      we5.s.bilanz_ok and erste == (642.0, 0.0, 350.0, -20.0, 58.8, 6.64, 13.92) and we5.bilanz_folge[-1][2] == erste and not we5.s.gruende,
      f"{we5.bilanz_folge[-1]} {we5.s.gruende}")
check("F die fuenf Sensoren und die zwei Leistungen zeigen diese Werte",
      (we5.haus.native_value, we5.einsp.native_value) + tuple(x.native_value for x in we5.speicher_sensoren) == erste
      and all(x.available for x in [we5.haus, we5.einsp, *we5.speicher_sensoren]))

# FOXcore ist da, mit eigenen (anderen) Zahlen: FOXhome liest ihn nicht
wfc = WeltE(foxcore=True)
wfc.leistung[SERIEN[0]]["solar_power_w"] = 900  # FOXcores Geraete mit anderen Zahlen als die Einstellung, seine Decke auch
wfc.schnapp[SERIEN[1]]["soc_percent"] = 80
wfc.decke = 1234.0
wfc.live_takt()
wfc.fd_takt()
vor_fc5 = copy.deepcopy((wfc.k_fd.data, wfc.k_live.data, wfc.sonne.last_forecast))
wfc.t += 1.0
wfc.bilanz()
wfc.t += 0.7
wfc.zahlen()
check("F FOXcore ist da: die Bilanz bleibt die der Einstellung (nicht FOXcores), zahlen() exakt von Hand; FOXcores Objekte unberuehrt",
      wfc.bilanz_folge[-1][2] == wfc.von_hand()[0] and wfc.bilanz_folge[-1][2][:2] != wfc.fc_werte and wfc.s.stand_zahlen is not None
      and not unterschiede(wfc.erwartet(wfc.t), wfc.s.stand_zahlen)
      and copy.deepcopy((wfc.k_fd.data, wfc.k_live.data, wfc.sonne.last_forecast)) == vor_fc5, f"{wfc.bilanz_folge[-1]} {wfc.fc_werte}")
wfp = WeltE(foxcore=True, prognose_quelle=None)
wfp.t += 1.7
wfp.zahlen()
check("F ohne Prognose-Quelle kein zahlen() (Grund prognose): FOXsuns Instanz bei FOXcore springt nicht ein",
      wfp.s.stand_zahlen is None and wfp.s.gruende.get("prognose") == 1 and wfp.s.rechenfehler == 0, str(wfp.s.gruende))

# Boden oder Obergrenze fehlen
wbo = WeltE()
wbo.t += 1.7
wbo.zahlen()
ok_vor = wbo.s.stand_zahlen is not None
wbo.zustand("number.sp1_min_soc", "unavailable", "%")
wbo.t += 3.0
wbo.zahlen()
um_vor = wbo.s.zahlen_um
wbo.zustand("number.sp1_min_soc", "10", "%")
wbo.zustand("number.sp2_soc_set", "unknown", "%")
wbo.t += 3.0
wbo.zahlen()
wbo.zustand("number.sp2_soc_set", "95", "%")
wbo.t += 3.0
wbo.zahlen()
check("F Boden eines Speichers ohne Zahl: kein zahlen() (Grund speicher_1_boden), Obergrenze ohne Zahl ebenso (speicher_2_obergrenze); "
      "das letzte Ergebnis bleibt, danach wieder exakt; kein Rechenfehler",
      ok_vor and wbo.s.gruende == {"speicher_1_boden": 1, "speicher_2_obergrenze": 1} and wbo.s.rechenfehler == 0 and um_vor is not None
      and wbo.s.zahlen_um == wbo.t and not unterschiede(wbo.erwartet(wbo.t), wbo.s.stand_zahlen), str(wbo.s.gruende))
wbo.zustand("number.sp1_min_soc", "unavailable", "%")
wbo.t += 1.0
wbo.bilanz()
check("F ohne Boden rechnet die Bilanz weiter: der Inhalt dieses Speichers fehlt, die anderen zaehlen",
      wbo.s.bilanz_ok and wbo.bilanz_folge[-1][2] == wbo.von_hand()[0] and wbo.s.speicher_inhalt_kwh == r(0.4608 + 5.28 * 68.0 / 100, 2),
      str(wbo.bilanz_folge[-1]))

# Bis Stufe 2d, Schritt 8 hier "F nicht uebernommen rechnet FOXhome nicht selbst, auch mit Einstellung" (der Schatten verglich dann)

# Ohne gueltige Einstellung (halb eingestellt oder gar nicht): keine Bilanz, kein zahlen(), auch nicht mit FOXcore daneben (bis Stufe 2d,
# Schritt 6 rechnete FOXhome dann mit FOXcores Livekanal und FOXdures Zeilen)
ohne_e = []
for opt_e, name, fehler_e in ((dict(OPT_E, speicher_netz=""), "eine Einstellung ohne Netzzaehler", ["netz"]),
                              (dict(OPT_E, speicher_liste=[]), "eine Einstellung ohne Speicher", ["keine_speicher"]),
                              ({}, "ganz ohne Einstellung (ein neuer Haushalt)", [])):
    wun = WeltE(opt_e=opt_e, foxcore=True)
    ohne_e.append(wun)
    wun.t += 1.0
    wun.bilanz()
    wun.t += 0.7
    wun.zahlen()
    sieben = [wun.haus, wun.einsp, *wun.speicher_sensoren]
    check(f"F {name}: keine Bilanz und kein zahlen() (Grund einstellung), auch mit FOXcore daneben; die sieben Sensoren nicht verfuegbar; "
          f"die Einstellung nennt die Fehler {fehler_e} (bis Stufe 2d, Schritt 8 auch der Sensor des Schattens)",
          not wun.s.einstellung.aktiv and wun.s.bilanz_ok is False and wun.s.stand_zahlen is None and wun.s.gruende == {"einstellung": 2}
          and wun.s.rechenfehler == 0 and not any(x.available for x in sieben) and all(x.native_value is None for x in sieben)
          and list(wun.s.einstellung.fehler) == fehler_e, f"{wun.s.gruende} {wun.s.einstellung.fehler}")
    geschrieben_vor = [getattr(x, "geschrieben", 0) for x in sieben]
    wun.betrieb(wun.t + 1, wun.t + 61, fd=False, live=False)
    wun.bis(wun.t + 61)
    check(f"F {name}, eine Minute: jeder Takt zaehlt den Grund, aber kein Sensor schreibt neu (H18; nicht alle 2 s) - die sieben schrieben "
          f"einmal (nicht verfuegbar)",
          wun.s.gruende["einstellung"] >= 2 + 45 and [getattr(x, "geschrieben", 0) for x in sieben] == geschrieben_vor
          and max(geschrieben_vor) <= 1 and wun.s.eigene["bilanz"] == wun.s.eigene["zahlen"] == 0,
          f"{wun.s.gruende} {geschrieben_vor} {[getattr(x, 'geschrieben', 0) for x in sieben]}")

# Eine gespeicherte Quelle "foxcore" (vor Schritt 6 die Vorgabe) gilt nicht mehr: die Einstellung rechnet
wqf = WeltE(opt_e=dict(OPT_E, speicher_quelle="foxcore"), foxcore=True)
wqf.t += 1.0
wqf.bilanz()
wqf.t += 0.7
wqf.zahlen()
check("F eine gespeicherte Quelle foxcore gilt seit Stufe 2d, Schritt 6 nicht mehr: Bilanz und zahlen() aus der Einstellung, exakt von "
      "Hand; FOXcore daneben bleibt ungelesen",
      wqf.s.einstellung == SE.einstellung(OPT_E) and wqf.bilanz_folge[-1][2] == wqf.von_hand()[0] and wqf.s.stand_zahlen is not None
      and not unterschiede(wqf.erwartet(wqf.t), wqf.s.stand_zahlen) and not wqf.s.gruende,
      f"{wqf.bilanz_folge[-1]} {wqf.s.gruende}")
check("F V13: in keiner Welt dieses Abschnitts ein Dienstaufruf oder ein Ereignis",
      all(x.hass.services.aufrufe == [] and x.hass.bus.gefeuert == [] for x in (we5, wfc, wfp, wbo, *ohne_e, wqf)))

# =====================================================================================================================
# R  Der Leser und die Form (bis Stufe 2d, Schritt 8 in tests/test_schatten_haus_speicher.py, Teil A und N)
# =====================================================================================================================
q_r = lokal(2026, 12, 3, 10, 15)
check("R die erwartete Viertelstunde: vor dem Schreiben des Verlaufs (Sekunde 10) die vorvorige, ab dann die gerade beendete",
      SH.erwartete_viertelstunde(q_r + 9.999) == SH.zeit_text(datetime.fromtimestamp(q_r - 1800, UTC))
      and SH.erwartete_viertelstunde(q_r + 10) == SH.zeit_text(datetime.fromtimestamp(q_r - 900, UTC))
      and SH.erwartete_viertelstunde(q_r + 899) == SH.zeit_text(datetime.fromtimestamp(q_r - 900, UTC))
      and SH.erwartete_viertelstunde(q_r + 10).endswith(":00+00:00"))

# Der Leser gegen FOXcores Abfrage auf derselben Datei: auch mit Zeiten, die keine ISO-Zeiten in UTC sind, mit ganzen Zahlen und Luecken
ordner_r = tempfile.mkdtemp(prefix="foxhome_haus_speicher_r_")
pfad_r = os.path.join(ordner_r, "foxhome_verlauf.db")
VA.FoxcoreHistoryStore(pfad_r)._connect().close()
L.ablage_fuellen(pfad_r, L.zeilen_aus({"saat": 3, "von": "2026-11-14T00:00:00+00:00", "bis": "2026-12-04T00:00:00+00:00",
                                       "form": "gemischt", "null": 0.05, "int": False, "luecken": [["2026-11-30T03:00:00+00:00",
                                                                                                    "2026-11-30T09:00:00+00:00"]]}))
con_r = sqlite3.connect(pfad_r)
con_r.execute("UPDATE energy_price_history SET grid_import_kwh = 1 WHERE rowid % 37 = 0")  # ganze Zahl in einer REAL-Spalte
con_r.execute("INSERT OR REPLACE INTO energy_price_history (slot_start_utc, grid_import_kwh) VALUES ('2026-12-01T10:00:00.5+00:00', 0.2)")
con_r.commit()
con_r.close()
store_r = VA.FoxcoreHistoryStore(pfad_r)
zufall_r = random.Random(11)
abw_r, n_zeilen_r, n_fenster_r = [], 0, 0
basis_r = datetime(2026, 12, 2, 12, 0, tzinfo=UTC).timestamp()
for i_r in range(160):
    t_r = basis_r + zufall_r.uniform(-86400, 86400)
    if i_r % 4 == 0:
        t_r = math.floor(t_r / 900) * 900  # genau auf der Grenze (ohne Mikrosekunden)
    elif i_r % 4 == 1:
        t_r = math.floor(t_r) + 0.5
    jetzt_r = datetime.fromtimestamp(t_r, UTC) if i_r % 3 else datetime.fromtimestamp(t_r, TZ)
    stand_r, _ = SH.zeilen_lesen(pfad_r, SH.zeit_text(jetzt_r - timedelta(days=14, hours=1)), SH.zeit_text(jetzt_r + timedelta(days=2)))
    for fenster_r in (timedelta(hours=48), timedelta(days=14), timedelta(minutes=15)):
        fc_r = store_r.query_range(jetzt_r - fenster_r, jetzt_r)
        fh_r = SH.StandAblage(stand_r).query_range(jetzt_r - fenster_r, jetzt_r)
        n_zeilen_r += len(fc_r)
        n_fenster_r += 1
        if unterschiede(fc_r, fh_r, "q"):
            abw_r.append((i_r, str(fenster_r), unterschiede(fc_r, fh_r, "q")))
check("R der Leser liefert genau, was FOXcores query_range liefert (Reihenfolge, Typen, Textvergleich der Zeiten): 480 Fenster auf "
      "derselben Datei, auch an Grenzen, mit Bruchteilen, Ortszeit, gemischten Zeitformen, ganzen Zahlen und Luecken",
      not abw_r and n_fenster_r == 480 and n_zeilen_r > 100000, f"{abw_r[:3]} {n_zeilen_r}")
stand1_r, _ = SH.zeilen_lesen(pfad_r, "2026-11-01", "2026-12-10")
con_r = sqlite3.connect(pfad_r)
i_g_r = next(i for i, z in enumerate(stand1_r.zeilen) if str(z["slot_start_utc"]).startswith("2026-11-25T12"))
con_r.execute("UPDATE energy_price_history SET solar_kwh = 0.5 WHERE slot_start_utc = ?", (stand1_r.zeilen[i_g_r]["slot_start_utc"],))
con_r.commit()
con_r.close()
stand2_r, _ = SH.zeilen_lesen(pfad_r, "2026-11-01", "2026-12-10", stand1_r)
check("R eine zweite Lesung nimmt unveraenderte Zeilen der vorigen (dasselbe Objekt), die geaenderte neu",
      all(a is b for a, b in zip(stand1_r.zeilen[:i_g_r], stand2_r.zeilen[:i_g_r])) and stand2_r.zeilen[i_g_r] is not stand1_r.zeilen[i_g_r]
      and stand2_r.zeilen[i_g_r]["solar_kwh"] == 0.5 and stand2_r.zeilen[i_g_r + 1] is stand1_r.zeilen[i_g_r + 1])
try:
    stand1_r.abfrage("2026-10-01", "2026-12-01")
    fenster_geprueft_r = False
except SH._EingangFehlt:
    fenster_geprueft_r = True
check("R ein Fenster ausserhalb der Lesung ist nicht nachzustellen (statt still zu wenige Zeilen)", fenster_geprueft_r)
abl_r = SH.StandAblage(stand1_r)
x1_r = abl_r.query_range(datetime(2026, 11, 20, tzinfo=UTC), datetime(2026, 12, 3, tzinfo=UTC))
x2_r = abl_r.query_range(datetime(2026, 11, 20, tzinfo=UTC), datetime(2026, 12, 3, tzinfo=UTC))
z_x1_r = next(z for z in stand1_r.zeilen if z["slot_start_utc"] == x1_r[0]["slot_start_utc"])
check("R die Ablage fuer zahlen(): jeder Aufruf liest denselben Stand, als Kopien (bis Stufe 2d, Schritt 8 las der erste Aufruf im "
      "Vergleich einen eigenen Stand)",
      gleich(x1_r, x2_r) and len(x1_r) > 1000 and x1_r[0] is not x2_r[0] and x1_r[0] is not z_x1_r and x1_r[0] == z_x1_r)
check("R Zeilen exakt gleich heisst: dieselben Schluessel, je Wert derselbe Typ und dieselbe Schreibweise (1 ist nicht 1.0, -0.0 nicht "
      "0.0)",
      SH._zeile_gleich({"a": 1.0, "b": None}, {"a": 1.0, "b": None}) and not SH._zeile_gleich({"a": 1}, {"a": 1.0})
      and not SH._zeile_gleich({"a": 0.0}, {"a": -0.0}) and not SH._zeile_gleich({"a": 1.0, "b": 2}, {"b": 2, "a": 1.0}))

orig_r = L.Prognose(prognose_lf("2026-12-03", kaputt=0.1, fehlend=0.05))
orig_r.last_forecast["latitude"], orig_r.last_forecast["url"] = LAT6, f"https://x/?latitude={LAT6}"
kopie_r = SH.prognose_kopie(orig_r)
plan_inst_r = L.Prognose(prognose_lf("2026-12-03"), nur_anzeige=True)
plan_last_r = L.Prognose(dict(prognose_lf("2026-12-03"), plan=True))


def _plan_wirft(p):
    try:
        GS.parse_solar_forecast(p)
    except GS.NurAnzeigeQuelle:
        return True
    return False


check("R die Kopie der Prognose: parse_solar_forecast liest daraus dasselbe wie aus dem Original (auch kaputte Stunden), ohne Standort; "
      "die Plan-Merker an Instanz und Nutzlast bleiben (#296); leer und None wie dort",
      GS.parse_solar_forecast(kopie_r) == GS.parse_solar_forecast(orig_r) and len(GS.parse_solar_forecast(orig_r)[0]) > 50
      and "latitude" not in json.dumps(kopie_r.last_forecast) and str(LAT6) not in json.dumps(kopie_r.last_forecast)
      and _plan_wirft(SH.prognose_kopie(plan_inst_r)) and _plan_wirft(SH.prognose_kopie(plan_last_r))
      and GS.parse_solar_forecast(SH.prognose_kopie(L.Prognose(None))) == ({}, frozenset())
      and GS.parse_solar_forecast(SH.prognose_kopie(L.Prognose({}))) == ({}, frozenset())
      and kopie_r.last_forecast["hours"][0] is not orig_r.last_forecast["hours"][0])

# V13 und die Form am Quelltext
quelle_r = open(SH.__file__, encoding="utf-8").read()
baum_r = ast.parse(quelle_r)
VERBOTEN = {"async_call", "call_service", "async_register", "async_set", "async_set_internal", "async_remove", "services", "fire",
            "async_fire", "async_fire_internal"}
FOXCORE_METHODEN = {"async_add_listener", "async_request_refresh", "async_refresh", "async_set_updated_data", "async_shutdown", "snapshots",
                    "async_update", "async_forecast", "async_update_listeners", "async_update_entry", "async_config_entry_first_refresh",
                    "record_slot", "_tick", "_tick_mit_zaehlung", "async_ensure_fresh", "invalidate_cache"}
namen_r = {k.attr for k in ast.walk(baum_r) if isinstance(k, ast.Attribute)}
check("R V13 die eigene Rechnung ruft keinen Dienst, setzt keinen Zustand, feuert nichts", not (namen_r & VERBOTEN),
      str(namen_r & VERBOTEN))
check("R V13 keine Methode FOXcores (kein Lauscher, keine Auffrischung, kein Schnappschuss des Zendure-Managers)",
      not (namen_r & FOXCORE_METHODEN), str(namen_r & FOXCORE_METHODEN))
zuweisungen_r = []
for k in ast.walk(baum_r):
    ziele = k.targets if isinstance(k, ast.Assign) else ([k.target] if isinstance(k, (ast.AugAssign, ast.AnnAssign)) else [])
    for z in ziele:
        for tz in (z.elts if isinstance(z, ast.Tuple) else [z]):
            if isinstance(tz, ast.Attribute) and not (isinstance(tz.value, ast.Name) and tz.value.id in ("self", "con", "stand")):
                zuweisungen_r.append(f"{ast.unparse(tz)}:{k.lineno}")
# bis Stufe 2d, Schritt 8 dazu der Faden der stummen Warnungen (_FADEN) und der Ausschnitt eines Stands (neu)
check("R V13 keine Zuweisung an fremde Objekte (nur an sich selbst, die Verbindung und die Lesung)", not zuweisungen_r, str(zuweisungen_r))
check("R BAU die Datei nur lesend geoeffnet (mode=ro, uri=True, kurzer timeout), zwei Stellen: Merker und Zeilen von FOXhomes Verlauf "
      "(bis Stufe 2d, Schritt 8 die Zeilen auch aus FOXcores Datei)",
      quelle_r.count("sqlite3.connect(") == 2
      and quelle_r.count('sqlite3.connect(f"file:{pfad}?mode=ro", uri=True, timeout=1.0)') == 2)
check("R BAU FOXcores Abfrage: dieselben Spalten, dieselbe Bedingung und Ordnung wie history_store.query_range (Text des SQL)",
      " ".join(SH.SQL_ZEILEN.split()) == " ".join(("SELECT slot_start_utc, grid_import_kwh, grid_export_kwh, solar_kwh, "
                                                    "battery_charge_kwh, battery_discharge_kwh, dynamic_price_ct_kwh, fixed_price_ct_kwh, "
                                                    "ev_charged_kwh, ev_delivered_kwh, fixed_base_price_eur_month, ev_grid_kwh, "
                                                    "ev_storage_kwh, ev_simulated FROM energy_price_history WHERE slot_start_utc >= ? "
                                                    "AND slot_start_utc < ? ORDER BY slot_start_utc ASC").split()))
check("R BAU die 13 Felder sind die von zahlen(), die Geraete- und Projektionsfelder die des Kerns",
      tuple(HS.zahlen(SH.StandAblage(SH.Stand("", "~", [])), datetime(2026, 12, 3, 10, tzinfo=UTC), None, [])) == SH.FELDER
      and set(HS.GERAETE_FELDER) <= set(SH.FELDER) and set(HS.PROJEKTION_FELDER) <= set(SH.FELDER))
print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
