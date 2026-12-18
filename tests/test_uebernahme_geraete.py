"""Pruefungen fuer Baustein 5, die Uebernahme von FOXplugs (5a Schalten, 5b Meldungen; custom_components/foxhome/geraete_eigen.py,
docs/baustein5_uebernahme_2026-12-05.md), angelegt am 05.12.2026. Gegen die HA-Attrappe (tests/_ha_attrappe.py), ohne Home Assistant.

Teil A: die Faelle der Gegenprobe von 5a (tests/geraete_faelle, seit Stufe 3a FOXhomes eigener Stand) laufen durch FOXhomes
  uebernommenen Weg: FOXcores Eintrag und Ablage als Saat, einmal uebernommen (Optionen nur FOXplugs' Schluessel, Ablage nur lesend), der
  Koordinator, die Eingaenge aus FOXcores Instanz, die Kennungen aus der Registry (seit Stufe 2d ohne Schalt-Riegel; bis dahin offen,
  FOXplugs im Trockenlauf), jeder Aufruf ueber die Dienststelle (Teil 5a) an HA, die Dienste ueber ihren Rumpf, ein Neustart als neues
  EigeneGeraete mit demselben Speicher. Je Schritt muessen Aufrufe, Ereignisse, Antworten, Takte, Ablage, Optionen und Zustaende FOXcores
  sein (wie tests/test_geraete.py fuer den Kern allein), und an HA geht genau, was der Kern ruft, ausser einem Ziel, das fehlt oder nicht
  verfuegbar ist (das laesst die Dienststelle aus wie HA). Drei Dinge hatte FOXcores Pruefstand nicht, sie sind hier nachgestellt: die Welt
  folgt auch einem ausgelassenen Aufruf (dort ging jeder an die Welt); HAs Schema wandelt nicht um (dort rief der Pruefstand die Dienste
  ohne HA); Faelle mit platzendem Listener laufen bis zum ersten Platzen (uebernommen gibt es keinen Bus). Nicht tauglich: FOXcores
  Trockenlauf (uebernommen schaltet FOXhome selbst), ohne Koordinator oder Einrichtung, fremde Dosen (Teil G).
Teil B: seit Stufe 2d, Schritt 8 (10.12.2026) schaltet ein gespeichertes false unter "Geraete uebernehmen" nichts mehr aus (bis
  dahin entstand ausgeschaltet nichts: kein Dienst, keine Entitaet, kein Aufruf, kein Speicher, keine Plattform ausser sensor;
  es rechneten die Schatten von 5a und 5b, mit dem Log-Filter des Kerns).
Teil C: eingeschaltet die Einrichtung: acht Dienste unter foxhome (fuenf mit Antwort, seit 3e ein eigener), die Entitaeten von FOXdev,
  der Status mit FOXcores Attributen, Katalog und Dienste fuer die Karte, Entladen, Neuladen ohne zweite Uebernahme; die Schalter von 5
  und 6 unabhaengig.
Teil D: die Uebernahme der Ablage (einmal, nur lesend, einfuegen statt ueberschreiben) und der Optionen (nur FOXplugs' Schluessel).
Teil E: seit Stufe 2d ohne Schalt-Riegel: FOXdev schaltet in jedem Zustand von FOXplugs' Status, auch bei einem Wechsel mitten im
  Takt; die Dienststelle laesst den Teil nur mit Eintrag durch (sonst unterdrueckt, gezaehlt und belegt).
Teil F: 5b: Merker im eigenen Speicher, ein Knopf ruft FOXhomes Dienst (nie FOXcores), FOXcores Ereignisse loesen nichts aus, seit
  Stufe 2d ohne Melde-Riegel (eine der 10 Automationen an haelt nichts auf), seit Schritt 5 ohne Rueckgabe der Merker beim Ausschalten
  (der Speicher bleibt, wieder eingeschaltet geht es mit ihm weiter; bis dahin einmal, nur mit allen 10 aus), seit Schritt 8 ohne
  Ausschalten (ein Speicher aus einer frueheren Uebernahme gilt).
Teil H: S2 ohne FOXcore; seit Stufe 2d schaltet FOXdev in jedem Zustand von FOXcores Eintrag.
Teil G: nur die vier Dosen; Hauptschalter aus = Handbetrieb wie FOXplugs; Neuladen mitten im Lauf.

Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_uebernahme_geraete.py
         (UEBERNAHME_GERAETE_TEILE=BCDEFG faehrt nur diese Teile; so die Mutationsprobe, wo eine Mutation Teil A nicht trifft)
"""

from __future__ import annotations

import asyncio
import copy
import gzip
import hashlib
import importlib
import json
import logging
import os
import shutil
import sqlite3
import sys
import tempfile
import types
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402
import _geraete_lauf as L  # noqa: E402
import _geraete_meldungen_lauf as GL  # noqa: E402

GE = importlib.import_module("custom_components.foxhome.geraete_eigen")
SG = importlib.import_module("custom_components.foxhome.schatten_geraete")
SGM = importlib.import_module("custom_components.foxhome.schatten_geraete_meldungen")
SCH = importlib.import_module("custom_components.foxhome.schatten")
U = importlib.import_module("custom_components.foxhome.uebernahme")
KAT = importlib.import_module("custom_components.foxhome.katalog")
SENSOR = importlib.import_module("custom_components.foxhome.sensor")
CONST = importlib.import_module("custom_components.foxhome.const")
AB = importlib.import_module("custom_components.foxhome.geraete_ablage")
D = importlib.import_module("custom_components.foxhome.geraete_dienste")
K = importlib.import_module("custom_components.foxhome.kern.geraete")
KU = importlib.import_module("custom_components.foxhome.kern.geraete_uhr")
M = importlib.import_module("custom_components.foxhome.kern.geraete_meldungen")
E = importlib.import_module("custom_components.foxhome.kern.einrichtung")

UTC = timezone.utc
FAELLE = os.path.join(HIER, "geraete_faelle", "gegenprobe_2026-12-11.json.gz")  # die Daten aus dem Baum, nicht aus FOXHOME_DIR
# die vier Dosen der Anlage (bis Stufe 4b, dritter Teil uebernahme.GERAETE_DOSEN; seitdem stehen sie nur in FOXdevs Geraeteliste)
DOSEN = ("switch.probe_kuche_spulmaschine", "switch.probe_0000_waschmaschine_1", "switch.probe_000_waschmaschine_2", "switch.probe_0000_trockner_2")
SP, WM1, WM2, TR2 = DOSEN
MERKER = U.GERAETE_MERKER
LEISTUNG = {d: "sensor.%s_leistung" % d.split(".", 1)[1] for d in DOSEN}
FREMD = "switch.erfunden_dose"  # eine fuenfte Dose (Teil G), erfunden
REGISTER = {("sensor", "foxcore", "foxcore_grid_export"): L.IDS["grid_export"],
            ("sensor", "foxcore", "foxcore_foxdure_status"): L.IDS["foxdure_status"]}
NAMEN = {SP: "Spuelmaschine", WM1: "Waschmaschine 1", WM2: "Waschmaschine 2", TR2: "Trockner 2"}
PROFIL = {SP: "dishwasher", WM1: "washer", WM2: "washer", TR2: "dryer"}
GERAETE_LISTE = [{"name": NAMEN[d], "switch_entity_id": d, "power_entity_id": LEISTUNG[d], "profile": PROFIL[d]} for d in DOSEN]
# FOXcores Eintrag: FOXplugs' Schluessel und erfundene Zugangsdaten (oben und in FOXplugs' Abschnitt), die nie uebernommen werden duerfen
ERFUNDEN = ("erfunden-schluessel-0000", "erfunden-token-0001", "ERFUNDEN0SERIE", "erfunden-passwort-0002")
FC_OPTIONEN = {"foxplugs": {"foxplugs_active": True, "foxplugs_dry_run": True, "search_window_hours": 18.0,
                            "foxplugs_devices": json.dumps(GERAETE_LISTE), "passwort_probe": ERFUNDEN[3]},
               "api_key": ERFUNDEN[0], "tibber_token": ERFUNDEN[1], "seriennummer": ERFUNDEN[2], "foxdure": {"aktiv": True}}
SAAT = [["zeile", SP, {"state": "idle", "learned_slots": 3, "learned_duration_minutes": 44.0}],
        ["zeile", WM1, {"state": "idle", "learned_slots": 6, "learned_duration_minutes": 88.0}]]
FOXDURE_STATUS = ("ok", {"hourly_consumption_profile_kw": [0.4] * 24, "avg_house_consumption_kw": 0.45})
T0 = 1_795_348_800.0  # Ende November 2026, 12:00 UTC
ZAHL = 0
FEHLER = []
ORDNER = []
FOXCORE_AUFRUFE = []  # jeder Aufruf mit Domain foxcore, der in irgendeinem Teil HA erreicht haette (muss leer bleiben)
TEILE = os.environ.get("UEBERNAHME_GERAETE_TEILE", "ABCDEFGH")
if _pfad.OEFFENTLICH:  # Teil A (die Gegenprobe mit echten Zustaenden) bleibt privat (Stufe 6c)
    TEILE = TEILE.replace("A", "")


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


class Uhr:
    """Die Zeit von geraete_eigen und vom Schatten von 5b (time.time()); die Uhr des Kerns stellt uhr()."""

    t = T0

    def time(self):
        return self.t


UHR = Uhr()
GE.time = UHR
SGM.time = UHR


def uhr(t: float) -> None:
    UHR.t = t
    KU.utcnow = lambda: datetime.fromtimestamp(t, UTC)


class Mitschrift(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.zeilen = []

    def emit(self, record):
        self.zeilen.append((record.levelname, record.getMessage()))


LOG = Mitschrift()
for _modul in (GE, U):
    logging.getLogger(_modul.__name__).addHandler(LOG)
    logging.getLogger(_modul.__name__).setLevel(logging.DEBUG)
    logging.getLogger(_modul.__name__).propagate = False


def ordner_neu(name: str) -> str:
    pfad = tempfile.mkdtemp(prefix="uebernahme_geraete_%s_%d_" % (name, os.getpid()), dir=os.environ.get("TMPDIR"))
    ORDNER.append(pfad)
    return pfad


def listen_leeren(speicher: bool) -> None:
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.TAKTE, A.KOORDINATOREN, A.BEGINNT, A.SPAETER,
                  A.ORTSZEITEN):
        liste.clear()
    if speicher:
        A.SPEICHER.clear()
        A.AUSSTEHEND.clear()


def sha(pfad: str) -> str:
    with open(pfad, "rb") as datei:
        return hashlib.sha256(datei.read()).hexdigest()


def zst(state, attribute=None):
    return A.Zustand(state, attribute or {}, geaendert=UHR.t)


def ereignis(typ, daten, benutzer=None):
    e = A.Ereignis(daten, UHR.t)
    e.event_type = typ
    e.context.user_id = benutzer
    return e


def handler(hass, domain, dienst):
    """Der zuletzt angemeldete Rumpf eines Dienstes (die Attrappe zeichnet An- und Abmelden auf)."""
    h = None
    for a in hass.services.aufrufe:
        if a[0][:3] == ("register", domain, dienst):
            h = a[0][3]
        elif a[0][:3] == ("remove", domain, dienst):
            h = None
    return h


class Welt:
    """Ein HA mit FOXcores Eintrag (Optionen), FOXcores Ablage (Saat), FOXplugs' Status (Trockenlauf), den Dosen, den Merkern und den
    10 Automationen. speicher=False: derselbe Speicher wie zuvor (Neustart von HA)."""

    def __init__(self, ordner=None, fc_optionen=None, dry_run=True, automationen="off", saat=(), fc_ablage=True, speicher=True,
                 welt=None, merker="", extra=None):
        listen_leeren(speicher)
        self.ordner = ordner or ordner_neu("welt")
        self.hass = A.Hass(self.ordner)
        self.hass.register = dict(REGISTER)
        self.fc = A.Eintrag("fc1", options=json.loads(json.dumps(FC_OPTIONEN if fc_optionen is None else fc_optionen)))
        self.hass.fremde_eintraege = {"foxcore": [self.fc]}
        # Seit Stufe 2d, Schritt 8 liest 5a Prognose und FOXdures Zahlen nur bei FOXhome selbst (Baustein 6: prognose_quelle und
        # haus_speicher, unten); bis dahin ohne Baustein 6 bei FOXplugs' Instanz in FOXcore (geraete_eigen.fc_foxplugs)
        self.prognose, self.foxdure = L.Prognose(), L.Foxdure()
        self.fc_pfad = self.hass.config.path(".storage", SG.FOXCORE_DATEI)
        self.pfad = self.hass.config.path(".storage", AB.DB_FILENAME)
        os.makedirs(os.path.dirname(self.fc_pfad), exist_ok=True)
        if fc_ablage:
            self.fc_saat(saat)
        K._PROGRAMMLISTE = ()
        w = self.hass.states.werte
        if welt is None:
            for d in DOSEN:
                w[d] = zst("off")
                w[LEISTUNG[d]] = zst("0.0")
            w[L.IDS["grid_export"]] = zst("0.0")
            w[L.IDS["foxdure_status"]] = zst(*FOXDURE_STATUS)
        else:
            for eid, wert in welt.items():
                if wert is not None:
                    w[eid] = zst(wert[0], wert[1] if len(wert) > 1 else None)
        self.status(dry_run)
        if automationen is not None:
            for aut in GE.AUTOMATIONEN:
                w[aut] = zst(automationen)
        if merker is not None:
            for m in MERKER:
                w[m] = zst(merker[m] if isinstance(merker, dict) else merker, {"min": 0, "max": 255})
        for eid, wert in (extra or {}).items():
            w[eid] = zst(*wert) if isinstance(wert, tuple) else zst(wert)
        self.dosen_folgen()

    def prognose_quelle(self):
        """Wie FOXhomes eigene Prognose fuer 5a (prognose_quelle)."""
        return self.prognose

    def haus_speicher(self):
        """Wie FOXhomes Haus- und Speicherzahlen fuer 5a: stand_zahlen ist FOXdures Zusammenfassung der Welt."""
        return types.SimpleNamespace(stand_zahlen=self.foxdure.last_summary)

    def fc_saat(self, eintraege) -> None:
        store = AB.FoxcoreFoxplugsStore(self.fc_pfad)
        store._connect().close()
        L.saat_schreiben(store, list(eintraege or ()))

    def status(self, dry_run=True, art="aktiv") -> None:
        """FOXcores sensor.foxplugs_status: art "fehlt" (kein Sensor), "unavailable"/"unknown" (so der Zustand), "ohne" (ohne Attribut
        foxplugs_dry_run), sonst mit foxplugs_dry_run = dry_run."""
        w = self.hass.states.werte
        if art == "fehlt":
            w.pop(GE.STATUS_FOXPLUGS, None)
        elif art in ("unavailable", "unknown"):
            w[GE.STATUS_FOXPLUGS] = zst(art, {"foxplugs_dry_run": dry_run})  # auch mit dem Attribut: der Zustand allein schliesst
        elif art == "ohne":
            w[GE.STATUS_FOXPLUGS] = zst("Aktiv", {"foxplugs_active": True})
        else:
            w[GE.STATUS_FOXPLUGS] = zst("Aktiv", {"foxplugs_active": True, "foxplugs_dry_run": dry_run})

    def dosen_folgen(self) -> None:
        """HA: ein Schaltbefehl an eine Dose stellt sie (die Attrappe schreibt sonst nur mit); ausgang (Teil A) stellt einen anderen
        Ausgang; weiterleiten ruft FOXhomes angemeldete Dienste wirklich; nach_aufruf(domain, dienst, daten) danach."""
        hass = self.hass
        alt = hass.services.async_call
        welt = self
        self.nach_aufruf = None
        self.ausgang = None
        self.weiterleiten = False

        async def rufen(domain, dienst, daten=None, blocking=False, **schluessel):
            await alt(domain, dienst, daten, blocking=blocking, **schluessel)
            if domain == "foxcore":
                FOXCORE_AUFRUFE.append((domain, dienst, dict(daten or {})))
            ausgang = welt.ausgang or "folgt"
            if ausgang == "fehler":
                raise L.DienstAusfall("%s.%s nicht ausgefuehrt (gestellter Ausfall)" % (domain, dienst))
            if domain == "switch" and dienst in ("turn_on", "turn_off") and ausgang in ("folgt", "unerreichbar"):
                eid = (daten or {}).get("entity_id")
                hass.states.werte[eid] = zst("unavailable" if ausgang == "unerreichbar" else ("on" if dienst == "turn_on" else "off"))
            antwort = None
            if welt.weiterleiten and domain == "foxhome":
                h = handler(hass, domain, dienst)
                if h is not None:
                    antwort = await h(types.SimpleNamespace(data=dict(daten or {}), domain=domain, service=dienst))
            if welt.nach_aufruf is not None:
                welt.nach_aufruf(domain, dienst, dict(daten or {}))
            return antwort

        hass.services.async_call = rufen


def an_ha(hass) -> list:
    """Die Aufrufe, die HA erreicht haben (ohne An- und Abmelden von Diensten): (domain, dienst, daten)."""
    return [(a[0][0], a[0][1], dict(a[0][2] or {})) for a in hass.services.aufrufe if a[0] and a[0][0] not in ("register", "remove")]


def angemeldet(hass, art="register") -> list:
    return [a for a in hass.services.aufrufe if a[0] and a[0][0] == art]


def eigen_bauen(w: Welt, meldungen=None, riegel_5a=True, riegel_5b=True, aus=None):
    aus = aus or U.Ausfuehrer(w.hass)
    if riegel_5a:
        aus.riegel_geraete[U.TEIL_5A] = lambda: None  # wie __init__.py uebernommen: seit Stufe 2d ohne Schalt-Riegel offen
    if riegel_5b:
        aus.riegel_geraete[U.TEIL_5B] = lambda: None  # ebenso ohne Melde-Riegel
    e = GE.EigeneGeraete(w.hass, aus, prognose_quelle=w.prognose_quelle, haus_speicher=w.haus_speicher, meldungen=meldungen)
    asyncio.run(e.vorbereiten())
    return e, aus


def starten(e, t=None) -> None:
    """HA ist gestartet: anmelden, dann der erste Takt (wie async_at_started; aus der Liste genommen, damit ihn keiner doppelt ruft)."""
    if t is not None:
        uhr(t)
    e.anmelden()
    A.STARTS[:] = [f for f in A.STARTS if f != e._bei_start]
    e._bei_start()


def takt(e, t: float) -> None:
    uhr(t)
    asyncio.run(e.koordinator.async_refresh())


def schaltaufrufe(liste) -> list:
    return [(d, s, x.get("entity_id")) for d, s, x in liste if d == "switch"]


# ---------------------------------------------------------------------------------------------------------------------
# Teil A: die Faelle der Gegenprobe von 5a durch den uebernommenen Weg (je Fall im eigenen Prozess)
# ---------------------------------------------------------------------------------------------------------------------
class _Aufzeichner:
    """An der Stelle von 5b: nimmt FOXplugs' Ereignisse im Prozess an (wie EigeneMeldungen.ereignis)."""

    def __init__(self, seite):
        self.seite = seite

    def ereignis(self, typ, daten, t):
        self.seite.ereignisse.append([typ, json.loads(json.dumps(daten, default=str))])

    def status_gewechselt(self, status, t):
        pass


class EigenSeite(L.Seite):
    """Die Seite "FOXhome uebernommen" fuer die Faelle: eine Welt (die Zustaende der Attrappe), gerechnet von
    geraete_eigen.EigeneGeraete. Was der Kern ruft, steht in self.aufrufe (wie bei FOXcore), was HA erreicht, in hass.services."""

    name = "FOXhome uebernommen"

    def __init__(self, wurzel: str, fall: dict):
        super().__init__(wurzel, fall)
        self.welt = Welt(ordner=wurzel, fc_optionen=json.loads(json.dumps(fall["optionen"])), automationen=None, fc_ablage=False,
                         welt={}, merker=None)
        self.hass = self.welt.hass
        self.zustaende = self.hass.states.werte  # eine Welt: die Attrappe und die Seite
        self.ausfuehrer = U.Ausfuehrer(self.hass)
        self.ausfuehrer.riegel_geraete[U.TEIL_5A] = lambda: None  # wie __init__.py uebernommen (seit Stufe 2d ohne Schalt-Riegel)
        self.eigen = None
        self.kern_aufrufe: list = []
        self.erreicht_ok = self.erreicht_fehler = self.ausgelassen = 0
        self.nicht_ok: list = []
        self.neustarts = 0
        self.zaehler = {k: 0 for k in GE.ZAEHLER_5A}
        self.fc_vorher = None
        self.t = None
        L.logger_mitschneiden(K._LOGGER, self.log)

    def _neu(self):
        # Prognose und FOXdure der Seite (die Faelle stellen sie), wie FOXhomes eigene (seit Stufe 2d, Schritt 8 der einzige Weg)
        e = GE.EigeneGeraete(self.hass, self.ausfuehrer, prognose_quelle=lambda: self.prognose,
                             haus_speicher=lambda: types.SimpleNamespace(stand_zahlen=self.foxdure.last_summary),
                             meldungen=_Aufzeichner(self))
        asyncio.run(e.vorbereiten())
        if not e.bereit:
            raise AssertionError("FOXhome nicht bereit: %s" % e.fehler)
        e.anmelden()
        seite = self
        rufen = e._kern._hass.services.call

        def call(domain, service, data=None, blocking=False):
            data = dict(data or {})
            seite.aufrufe.append([domain, service, json.loads(json.dumps(data, default=str))])
            k = seite.n_aufruf
            seite.n_aufruf += 1
            ausgang = seite.ausgaenge[k] if k < len(seite.ausgaenge) else "folgt"
            ziel = data.get("entity_id") if domain == "switch" else None
            vorher_z = seite.hass.states.get(ziel) if ziel else None
            vorher = len(seite.hass.services.aufrufe)
            seite.welt.ausgang = ausgang
            fehler = None
            try:
                rufen(domain, service, data, blocking)
            except Exception as err:  # noqa: BLE001 - wie HA: der Kern bekommt die Ausnahme
                fehler = err
            seite.welt.ausgang = None
            erreicht = len(seite.hass.services.aufrufe) > vorher
            seite.kern_aufrufe.append((domain, service, data, erreicht))
            if erreicht:
                if fehler is None:
                    seite.erreicht_ok += 1
                else:
                    seite.erreicht_fehler += 1
                    raise fehler
                return None
            seite.ausgelassen += 1
            if fehler is not None or not (ziel and (vorher_z is None or vorher_z.state == "unavailable")):
                seite.nicht_ok.append({"t": seite.t, "aufruf": [domain, service, data], "fehler": repr(fehler),
                                       "zustand": None if vorher_z is None else vorher_z.state, "letzte": e.letzte[-1:]})
                if fehler is not None:
                    raise fehler
            # FOXcores Pruefstand kannte keine Dienststelle: dort folgte die Welt auch diesem Aufruf (sein gestellter Ausgang)
            if ausgang == "fehler":
                raise L.DienstAusfall("%s.%s nicht ausgefuehrt (gestellter Ausfall)" % (domain, service))
            if domain == "switch" and service in ("turn_on", "turn_off") and ausgang in ("folgt", "unerreichbar"):
                seite.zustaende[ziel] = L.Zst("unavailable" if ausgang == "unerreichbar" else ("on" if service == "turn_on" else "off"))
            return None

        e._kern._hass.services.call = call
        takt_echt = e._takt

        def takt_mit(prognose, foxdure):
            try:
                ergebnis = takt_echt(prognose, foxdure)
            except Exception as fehler:  # noqa: BLE001 - wie FOXcores Koordinator: gemerkt, der Lauf ungueltig
                seite.takt_fehler.append(L.fehler_wert(fehler))
                raise
            seite.takte.append(ergebnis)
            return ergebnis

        e._takt = takt_mit
        e.umgebung.takt_anfordern = self.anfordern
        return e

    def saat(self, eintraege):
        self.welt.fc_saat(eintraege)
        self.fc_vorher = sha(self.welt.fc_pfad)
        self.eigen = self._neu()

    def refresh(self):
        asyncio.run(self.eigen.koordinator.async_refresh())
        return self.eigen.koordinator.data

    def dienst_roh(self, name, daten):
        return asyncio.run(self.eigen._rumpf(name)(types.SimpleNamespace(data=dict(daten))))

    def helfer_roh(self, name, args):
        u = self.eigen.umgebung
        if name == "option":
            return D.option_setzen(u, *args)
        if name == "uebersteuerung":
            return D.uebersteuerung_setzen(u, *args)
        if name == "geraetefeld":
            return D.geraetefeld_setzen(u, *args)
        raise ValueError(name)

    def neustart(self):
        for k, v in self.eigen.zaehler.items():
            self.zaehler[k] += v
        self.eigen._abmelden()
        K._PROGRAMMLISTE = ()
        self.neustarts += 1
        self.eigen = self._neu()

    def uhr(self, t):
        uhr(t)

    def ablage_pfad(self):
        return self.eigen.pfad

    def schritt(self, s: dict) -> dict:
        self.t = s["t"]
        self.eintrag = self.eigen.eintrag
        self.kern_aufrufe = []
        vorher = len(an_ha(self.hass))
        aus = super().schritt(s)
        aus["zustaende"].pop(GE.STATUS_FOXPLUGS, None)
        neu = [[d, x, json.loads(json.dumps(y, default=str))] for d, x, y in an_ha(self.hass)[vorher:]]
        erwartet = [[d, x, json.loads(json.dumps(y, default=str))] for d, x, y, erreicht in self.kern_aufrufe if erreicht]
        if neu != erwartet:
            self.nicht_ok.append({"t": s["t"], "an_ha": neu[:4], "kern": erwartet[:4]})
        return aus


def fall_tauglich(fall: dict) -> tuple:
    """(tauglich, warum nicht). Uebernommen rechnet FOXhome mit seiner eigenen Einstellung (Trockenlauf aus), hat immer einen Koordinator
    und schaltet nur die vier Dosen."""
    fp = (fall.get("optionen") or {}).get("foxplugs") or {}
    if not fall.get("eingerichtet", True):
        return False, "ohne Einrichtung von FOXcore"
    if not fall.get("koordinator", True):
        return False, "ohne Koordinator"
    if fp.get("foxplugs_dry_run") is not False:
        return False, "FOXcores Trockenlauf"
    try:
        geraete = json.loads(fp.get("foxplugs_devices") or "[]")
    except (TypeError, ValueError):
        geraete = []
    if any(isinstance(g, dict) and g.get("switch_entity_id") not in DOSEN for g in geraete if isinstance(geraete, list)):
        return False, "fremde Dose"
    return True, ""


def fall_eigen(name: str) -> dict:
    """Ein Fall der Gegenprobe durch den uebernommenen Weg; im eigenen Prozess (Uhr, Programmliste und Schema sind Modulzustand)."""
    fall = next(f for f in L.faelle_laden(FAELLE)["faelle"] if f["name"] == name)  # seit Stufe 6b mit neuer Schreibhilfe
    wurzel = tempfile.mkdtemp(prefix="uebernahme_geraete_fall_%d_" % os.getpid(), dir=os.environ.get("TMPDIR"))
    umwandeln = SG.umwandeln
    SG.umwandeln = lambda dienst, daten: dict(daten)  # wie in der Gegenprobe: ohne HAs Typumwandlung (Kopf der Datei)
    stand = {"name": name, "schritte": 0, "gleich": 0, "erste": None, "fehler_schritte": 0, "bis_bus": None}
    try:
        seite = EigenSeite(wurzel, fall)
        try:
            K._PROGRAMMLISTE = ()
            seite.saat(fall.get("saat"))
            if "prognose" in fall:
                seite.prognose.last_forecast = (fall["prognose"] or {}).get("last_forecast")
            if "foxdure" in fall:
                seite.foxdure.last_summary = fall["foxdure"]
            seite.welt_setzen(fall.get("welt"))
            with L.programme_gesaet():  # Stufe 3a: die Programmliste der Faelle aus der Testdatei, nicht aus dem Kern
                for nr, s in enumerate(fall["schritte"]):
                    if "fehler" in (s.get("bus") or ()):
                        stand["bis_bus"] = nr  # uebernommen gibt es keinen Bus, der platzen koennte: der Vergleich endet hier
                        break
                    a = seite.schritt(s)
                    stand["schritte"] += 1
                    v = L.verdichten(L.wie_foxcore(a))
                    soll = dict(s["soll"])
                    if "fehler" in (s.get("ausgaenge") or ()):
                        # ein gestellter Ausfall: uebernommen heisst die Ausnahme SchaltFehler und traegt den Ausgang der Dienststelle
                        stand["fehler_schritte"] += 1
                        v.pop("log", None)
                        soll.pop("log", None)
                    if v == soll:
                        stand["gleich"] += 1
                    elif stand["erste"] is None:
                        teile = [k for k in sorted(set(v) | set(soll)) if v.get(k) != soll.get(k)]
                        stand["erste"] = "Schritt %d (%s, t=%s): %s" % (nr, s["art"], s["t"], "; ".join(
                            "%s ist %s, soll %s" % (k, json.dumps(v.get(k), ensure_ascii=False)[:300],
                                                    json.dumps(soll.get(k), ensure_ascii=False)[:300]) for k in teile))
        except Exception as fehler:  # noqa: BLE001 - ein Absturz ist ein Befund
            stand["erste"] = stand["erste"] or "Absturz nach %d Schritten: %s: %s" % (stand["schritte"], type(fehler).__name__, fehler)
        e = seite.eigen
        if e is not None:
            for k, v in e.zaehler.items():
                seite.zaehler[k] += v
        alle = an_ha(seite.hass)
        stand.update(
            an_ha=len(alle), schalten=sum(1 for a in alle if a[0] == "switch"),
            meldungen=sum(1 for a in alle if a[0] == "persistent_notification"), ok=seite.erreicht_ok, mit_fehler=seite.erreicht_fehler,
            ausgelassen=seite.ausgelassen, nicht_ok=seite.nicht_ok[:3], neustarts=seite.neustarts,
            fc_gleich=seite.fc_vorher is not None and sha(seite.welt.fc_pfad) == seite.fc_vorher, zaehler=dict(seite.zaehler),
            dienststelle=dict(seite.ausfuehrer.je_teil[U.TEIL_5A]),
            fremd=[a for a in alle if a[0] not in ("switch", "persistent_notification")][:3],
            ziele=sorted({str(a[2].get("entity_id") or a[2].get("notification_id")) for a in alle}),
            gefeuert=len(seite.hass.bus.gefeuert), uebernommen=e.ablage_uebernommen if e is not None else None)
    finally:
        SG.umwandeln = umwandeln
        shutil.rmtree(wurzel, ignore_errors=True)
    return stand


def teil_a() -> None:
    with gzip.open(FAELLE, "rt", encoding="utf-8") as datei:
        faelle = json.load(datei)["faelle"]
    tauglich = [f["name"] for f in faelle if fall_tauglich(f)[0]]
    nicht = {}
    for f in faelle:
        ok, grund = fall_tauglich(f)
        if not ok:
            nicht[grund] = nicht.get(grund, 0) + 1
    arbeiter = max(1, min(8, os.cpu_count() or 1))
    with ProcessPoolExecutor(max_workers=arbeiter) as pool:
        ergebnisse = list(pool.map(fall_eigen, tauglich))
    schritte = sum(e["schritte"] for e in ergebnisse)
    gleich = sum(e["gleich"] for e in ergebnisse)
    abweichend = [(e["name"], e["erste"]) for e in ergebnisse if e["erste"] is not None]
    bus = [e for e in ergebnisse if e["bis_bus"] is not None]
    z = {k: sum(e["zaehler"].get(k, 0) for e in ergebnisse) for k in GE.ZAEHLER_5A}
    print("Teil A: %d von %d Faellen tauglich (nicht: %s), davon %d bis zum ersten platzenden Listener; %d Schritte, %d gleich FOXcore; "
          "an HA %d (%d Schaltbefehle, %d Meldungen, %d mit gestelltem Fehler), %d ausgelassen, %d Neustarts, %d Schritte mit Ausfall"
          % (len(tauglich), len(faelle), ", ".join("%s %d" % kv for kv in sorted(nicht.items())), len(bus), schritte, gleich,
             sum(e["an_ha"] for e in ergebnisse), sum(e["schalten"] for e in ergebnisse), sum(e["meldungen"] for e in ergebnisse),
             sum(e["mit_fehler"] for e in ergebnisse), sum(e["ausgelassen"] for e in ergebnisse), sum(e["neustarts"] for e in ergebnisse),
             sum(e["fehler_schritte"] for e in ergebnisse)))
    # die dritte fremde Dose der Gegenprobe steht in einem Fall mit FOXcores Trockenlauf
    check("GU A tauglich: 41 der 49 Faelle (nicht: 2 Trockenlauf, 2 mit fremder Dose, 3 ohne Koordinator, 1 ohne Einrichtung)",
          len(tauglich) == 41 and nicht == {"FOXcores Trockenlauf": 2, "fremde Dose": 2, "ohne Koordinator": 3,
                                            "ohne Einrichtung von FOXcore": 1},
          str((len(tauglich), nicht)))
    check("GU A uebernommen rechnet FOXhome Schritt fuer Schritt wie FOXcores FOXplugs: Aufrufe, Ereignisse, Antworten, Takte, Ablage, "
          "Optionen, Zustaende (Pruefsummen der Gegenprobe)", not abweichend and gleich == schritte and schritte > 15000,
          json.dumps(abweichend[:3], ensure_ascii=False)[:2500])
    check("GU A an HA geht genau, was der Kern ruft, in derselben Reihenfolge; ausgelassen nur ein fehlendes oder nicht verfuegbares Ziel",
          all(not e["nicht_ok"] for e in ergebnisse),
          json.dumps([(e["name"], e["nicht_ok"]) for e in ergebnisse if e["nicht_ok"]][:2], default=str)[:1500])
    check("GU A an HA nur switch.turn_on/turn_off an die vier Dosen und foxplugs_start_failed_<Dose>; kein Ereignis in HA, nichts "
          "verweigert oder verriegelt",
          all(not e["fremd"] and e["gefeuert"] == 0 and e["dienststelle"]["verweigert"] == 0 and e["dienststelle"]["verriegelt"] == 0
              and set(e["ziele"]) <= set(DOSEN) | {U.GERAETE_MELDUNG + d for d in DOSEN} for e in ergebnisse)
          and sum(e["schalten"] for e in ergebnisse) > 100 and sum(e["meldungen"] for e in ergebnisse) >= 1,
          str([(e["name"], e["fremd"], e["ziele"], e["dienststelle"]) for e in ergebnisse
               if e["fremd"] or e["gefeuert"] or e["dienststelle"]["verweigert"] or e["dienststelle"]["verriegelt"]][:3]))
    check("GU A FOXcores Ablage nur gelesen (Bytes gleich), einmal uebernommen; Neustarts ohne zweite Uebernahme",
          all(e["fc_gleich"] and e["uebernommen"] for e in ergebnisse) and sum(e["neustarts"] for e in ergebnisse) >= 5,
          str([e["name"] for e in ergebnisse if not (e["fc_gleich"] and e["uebernommen"])]))
    check("GU A FOXhomes Zaehler stimmen: geschaltet + gemeldet = angenommen, fehler = mit Fehler, ausgelassen = ausgelassen, nichts "
          "unterdrueckt oder verweigert",
          z["geschaltet"] + z["gemeldet"] == sum(e["ok"] for e in ergebnisse) and z["fehler"] == sum(e["mit_fehler"] for e in ergebnisse)
          and z["ausgelassen"] == sum(e["ausgelassen"] for e in ergebnisse) and z["unterdrueckt"] == 0 and z["verweigert"] == 0
          and z["ereignisse"] > 0, str(z))
    check("GU A gestellte Ausfaelle: Schaltbefehle mit Fehler gehen an HA und FOXhome rechnet weiter wie FOXplugs (Log ohne Vergleich)",
          sum(e["fehler_schritte"] for e in ergebnisse) >= 5 and sum(e["mit_fehler"] for e in ergebnisse) >= 1,
          str((sum(e["fehler_schritte"] for e in ergebnisse), sum(e["mit_fehler"] for e in ergebnisse))))


# ---------------------------------------------------------------------------------------------------------------------
# Teil B und C: die Integration aus und ein
# ---------------------------------------------------------------------------------------------------------------------
class Integration:
    """FOXhome ueber async_setup_entry (wie HA: danach werden die Entitaeten hinzugefuegt)."""

    def __init__(self, welt: Welt, optionen: dict, alte_schalter: bool = True):
        self.w = welt
        self.hass = welt.hass
        self.hass.entitaeten.clear()
        self.hass.config_entries.weitergeleitet = []
        self.vorher = len(self.hass.services.aufrufe)
        # ohne Angabe die vier alten Schalter aus (A.ALTE_SCHALTER); alte_schalter=False: die Einstellungen, wie sie sind
        self.eintrag = A.Eintrag("foxhome1", options={**A.ALTE_SCHALTER, **dict(optionen)} if alte_schalter else dict(optionen))
        # seit Stufe 2d, Schritt 8 ohne Ladestation keine Box (bis dahin mit den alten Schaltern)
        self.hass.register_fehlt = set(getattr(self.hass, "register_fehlt", None) or ()) | A.OHNE_LADESTATION
        asyncio.run(paket.async_setup_entry(self.hass, self.eintrag))
        self.system = self.eintrag.runtime_data
        for x in list(self.hass.entitaeten):
            asyncio.run(x.async_added_to_hass())

    def starten(self):
        for f in list(A.STARTS):
            if f in A.STARTS:
                A.STARTS.remove(f)
                f(self.hass)

    def entladen(self):
        ok = asyncio.run(paket.async_unload_entry(self.hass, self.eintrag))
        for f in self.eintrag.beim_entladen:
            f()
        return ok

    def foxdev(self):
        return [x for x in self.hass.entitaeten if isinstance(x, GE.FoxdevEntitaet)]

    def lesesystem(self):
        return next(x for x in self.hass.entitaeten if isinstance(x, SENSOR.FoxhomeLesesystem))


def katalog_geraete(liste):
    return next((g for g in liste if g.get("name") == "geraete"), None)


def foxcore_status_attribute(daten):
    """Nachbau von FOXcores sensor.foxplugs_status (custom_components/foxcore/sensor.py, Commit 6fb9aec, value_fn und attrs_fn)."""
    fp = (daten or {}).get("foxplugs") or {}
    einstellungen = fp.get("settings") if isinstance(fp.get("settings"), dict) else {}
    return ("Aktiv" if einstellungen.get("foxplugs_active") else "Inaktiv",
            {**einstellungen, "devices": (fp.get("summary") or {}).get("devices") if isinstance(fp.get("summary"), dict) else None})


def kein_geheimnis() -> list:
    text = json.dumps(A.SPEICHER, default=str) + json.dumps({k: v() for k, v in A.AUSSTEHEND.items()}, default=str)
    return [s for s in ERFUNDEN if s in text]


# Seit Stufe 5c2b (12.12.2026) meldet FOXhome mit dem Auto dazu den Dienst ladestand_setzen an und ab (uebernahme.AUTO_DIENSTE); jede
# Welt hier hat ein Auto. Die acht der Geraete und die zwei lesenden bleiben, wie sie sind.
def teil_b() -> None:
    """Seit Stufe 2d, Schritt 8 (10.12.2026) gibt es keinen Weg ohne Uebernahme mehr: ein gespeichertes false unter "Geraete uebernehmen"
    schaltet nichts aus (bis dahin entstand dann nichts ausser den Schatten von 5a und 5b, die mit FOXcore verglichen)."""
    w = Welt(saat=SAAT)
    LOG.zeilen.clear()
    ib = Integration(w, {"uebernahme_geraete": False})
    s = ib.system
    check("GU B seit Stufe 2d, Schritt 8: ein gespeichertes false unter 'Geraete uebernehmen' schaltet nicht aus - FOXdev bereit, 5a und "
          "5b als eigene (kein Schatten), beide Teile mit Eintrag, die acht Dienste (und die zwei lesenden von Baustein 6), die "
          "Plattformen switch und number (seit Stufe 5c1 dazu die der Einstellungen des Autos, seit 5c2a device_tracker; seit 0.21.0 kommt "
          "select mit den Geraeten, die Wahl je Ueberschussgeraet)",
          s.geraete_eigen is not None and s.geraete_eigen.bereit and s.geraete is s.geraete_eigen
          and type(s.geraete_meldungen) is GE.EigeneMeldungen and s.geraete_meldungen.eigen is s.geraete_eigen
          and U.TEIL_5A in s.ausfuehrer.riegel_geraete and U.TEIL_5B in s.ausfuehrer.riegel_geraete
          and sorted(a[0][2] for a in angemeldet(w.hass)) == sorted(U.GERAETE_DIENSTE | U.LESENDE_DIENSTE | U.AUTO_DIENSTE)
          and w.hass.config_entries.weitergeleitet == ["sensor", "switch", "number", "select", "time", "text", "button", "device_tracker"] and ib.foxdev(),
          str((s.geraete_eigen, sorted(s.ausfuehrer.riegel_geraete), w.hass.config_entries.weitergeleitet)))
    ok = ib.entladen()
    check("GU B seit Stufe 2d, Schritt 8: das Entladen meldet die acht Dienste ab und speichert den Stand von 5a wie eingeschaltet "
          "(bis dahin ausgeschaltet ohne Abmelden und ohne Speicher); die zwei lesenden von Baustein 6 ebenso",
          ok and sorted(a[0][2] for a in angemeldet(w.hass, "remove")) == sorted(U.GERAETE_DIENSTE | U.LESENDE_DIENSTE | U.AUTO_DIENSTE)
          and GE.SPEICHER_5A in A.SPEICHER, str(sorted(A.SPEICHER)))


def teil_c() -> None:
    w = Welt(saat=SAAT)
    fc_sha = sha(w.fc_pfad)
    LOG.zeilen.clear()
    ic = Integration(w, {"uebernahme_geraete": True})
    s = ic.system
    e = s.geraete_eigen
    alle = sorted(a[0][2] for a in angemeldet(w.hass))
    reg = [a for a in angemeldet(w.hass) if a[0][2] in U.GERAETE_DIENSTE]
    namen = sorted(a[0][2] for a in reg)
    check("GU C ein: genau die acht Dienste der Geraete unter foxhome (die sieben von FOXplugs, seit Stufe 3e dazu "
          "foxdev_voreinstellungen), fuenf mit Antwort, je ihr Schema (dazu seit Stufe 2d, Schritt 8 immer die zwei lesenden von Baustein 6)",
          alle == sorted(U.GERAETE_DIENSTE | U.LESENDE_DIENSTE | U.AUTO_DIENSTE) and namen == sorted(U.GERAETE_DIENSTE)
          and all(a[0][1] == "foxhome" for a in reg)
          and all(a[1].get("supports_response") == ("optional" if a[0][2] in U.GERAETE_MIT_ANTWORT else "none") for a in reg)
          and all(a[1].get("schema") is GE.SCHEMATA[a[0][2]] for a in reg) and len(U.GERAETE_MIT_ANTWORT) == 5, str(namen))
    check("GU C ein: Plattformen sensor, switch, number (seit Stufe 5c1 dazu time, text, select und button der Einstellungen des Autos, "
          "seit 5c2a device_tracker des Parkplatzes; seit 0.21.0 select mit den Geraeten, vor time und text)",
          w.hass.config_entries.weitergeleitet == ["sensor", "switch", "number", "select", "time", "text", "button", "device_tracker"],
          str(w.hass.config_entries.weitergeleitet))
    fd = {x.entity_id: x for x in ic.foxdev()}
    soll_ids = {"sensor.foxdev_status", "switch.foxdev_hauptschalter", "number.foxdev_suchfenster"} | {
        "number.foxdev_%s_zyklusdauer" % d.split(".", 1)[1] for d in DOSEN}
    check("GU C ein: die Entitaeten von FOXdev (Status, Hauptschalter, Suchfenster, je Dose die Zyklusdauer), feste Kennungen, Namen "
          "aus der Uebersetzung, ohne Abfrage",
          set(fd) == soll_ids and all(x.should_poll is False and x._attr_has_entity_name is True for x in fd.values())
          and fd["sensor.foxdev_status"]._attr_unique_id == "foxhome1_foxdev_status"
          and fd["switch.foxdev_hauptschalter"]._attr_translation_key == "hauptschalter"
          and fd["number.foxdev_suchfenster"]._attr_translation_key == "suchfenster"
          and fd["number.foxdev_probe_kuche_spulmaschine_zyklusdauer"]._attr_unique_id
          == "foxhome1_foxdev_zyklusdauer_switch_probe_kuche_spulmaschine"
          # seit Stufe 1 der Gliederung (09.12.2026): der Name des Geraets steht am Geraet "FOXdev <Name>", nicht im Platzhalter
          and fd["number.foxdev_probe_kuche_spulmaschine_zyklusdauer"]._attr_device_info["name"] == "FOXdev " + NAMEN[SP]
          and fd["sensor.foxdev_status"]._attr_device_info["name"] == "FOXdev",
          str(sorted(fd)))
    uebersetzt = []
    for sprache in ("de", "en"):
        with open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations", f"{sprache}.json"), encoding="utf-8") as d:
            ent = json.load(d)["entity"]
        uebersetzt.append(bool(ent["sensor"]["status"]["name"] and ent["switch"]["hauptschalter"]["name"]
                               and ent["number"]["suchfenster"]["name"] and ent["number"]["zyklusdauer"]["name"]
                               and not [d["name"] for p in ent.values() for d in p.values() if "FOXdev" in d["name"] or "{" in d["name"]]))
    # Seit Stufe 1 der Gliederung (09.12.2026): die Uebersetzung ohne "FOXdev", HA stellt das Geraet davor ("FOXdev Status", "FOXdev
    # Spuelmaschine Zyklusdauer"); tests/test_teile.py prueft die Namen in HA
    check("GU C ein: Namen nach V12 in de und en (ohne Geraet, HA zeigt 'FOXdev ...')", uebersetzt == [True, True])
    g = A.SPEICHER.get(GE.SPEICHER_5A) or {}
    opt = g.get("optionen") or {}
    check("GU C ein: Optionen einmal aus FOXcores Eintrag, nur FOXplugs' Schluessel, eigener Trockenlauf aus",
          e is not None and e.bereit and set(opt) == set(GE.OPTIONEN) | {"foxplugs_dry_run"} and opt["foxplugs_dry_run"] is False
          and all(opt[k] == FC_OPTIONEN["foxplugs"][k] for k in GE.OPTIONEN) and g.get("optionen_von"), str(opt))
    check("GU C ein: keine Zugangsdaten aus FOXcores Eintrag im Speicher, im Log oder in der Anzeige",
          not kein_geheimnis() and not [z for z in LOG.zeilen if any(s_ in z[1] for s_ in ERFUNDEN)]
          and not any(s_ in json.dumps(e.anzeige(), default=str) for s_ in ERFUNDEN), str(kein_geheimnis()))
    fc_zeilen = L.ablage_auszug(w.fc_pfad)
    eigen_zeilen = L.ablage_auszug(w.pfad)
    check("GU C ein: FOXcores Ablage einmal uebernommen (dieselben Zeilen in FOXhomes Ablage), FOXcores Datei unberuehrt",
          g.get("ablage_uebernommen") and (g.get("ablage_zeilen") or {}).get("foxplugs_device_state") == 2
          and all(eigen_zeilen[t] == fc_zeilen[t] for t in SG.TABELLEN if t in fc_zeilen) and sha(w.fc_pfad) == fc_sha,
          str(g.get("ablage_zeilen")))
    attr = ic.lesesystem().extra_state_attributes
    kg = katalog_geraete(attr["katalog"])
    check("GU C ein: seit Stufe 4b, drittem Teil zeigt das Lesesystem die Freigaben des Ausfuehrers (Zahlen und Pruefsumme): FOXdev hat "
          "beim Einrichten seine vier Geraete gemeldet, 32 Zeilen (bis Stufe 5c2b 39, mit sieben Zeilen an Helfer des Autos), 12 fuer "
          "5a, 6 fuer 5b, die vier Ziele der Box",
          attr.get("freigaben") == E.zusammenfassung(s.ausfuehrer.freigaben)
          and {k: attr["freigaben"][k] for k in ("zeilen", "5a", "5b", "box")} == {"zeilen": 32, "5a": 12, "5b": 6, "box": 4}
          and {z[2] for z in s.ausfuehrer.freigaben.nur_5a if z[0] == "switch"} == set(DOSEN), attr.get("freigaben"))
    # seit Stufe 2d, Schritt 9 (10.12.2026) der feste Katalog, verglichen mit dem Eintrag in KATALOG (bis dahin mit den Schaltern)
    check("GU C ein: die Karte liest FOXhomes Status (Katalog mit Vorgaenger sensor.foxplugs_status, attribut und schluessel gleich)",
          attr["katalog"] == KAT.als_liste() and kg["entity_id"] == GE.STATUS_EIGEN
          and kg["vorgaenger"] == GE.STATUS_FOXPLUGS
          and {k: v for k, v in kg.items() if k not in ("entity_id", "vorgaenger")}
          == {k: v for k, v in katalog_geraete(KAT.als_liste(KAT.KATALOG)).items() if k not in ("entity_id", "vorgaenger")},
          str(kg))
    check("GU C ein: unter dienste Befehl und Programm bei foxhome mit den angemeldeten Namen, prognoseverlauf und zutritte bei foxhome "
          "(Baustein 6, seit Stufe 2d, Schritt 8 immer)",
          attr["dienste"] == {**KAT.dienste(), **KAT.dienste_geraete()}
          and attr["dienste"]["geraete_befehl"] == {"domain": "foxhome", "dienst": "foxplugs_befehl"}
          and attr["dienste"]["geraete_programm"] == {"domain": "foxhome", "dienst": "foxplugs_programm"}
          and {attr["dienste"]["geraete_befehl"]["dienst"], attr["dienste"]["geraete_programm"]["dienst"]} <= set(namen),
          str(attr.get("dienste")))
    w.hass.states.werte["automation.probe_wm1"] = zst("on")
    w.status(dry_run=False)
    offen_2d = (s.ausfuehrer._geraete_riegel_weil(U.TEIL_5A), s.ausfuehrer._geraete_riegel_weil(U.TEIL_5B))
    w.hass.states.werte["automation.probe_wm1"] = zst("off")
    w.status(dry_run=True)
    check("GU C ein: beide Riegel gesetzt, seit Stufe 2d offen (auch mit einer der 10 Automationen an und mit FOXplugs, das selbst "
          "schaltet), 5b uebernommen und nach dem ersten Takt von 5a, Meldeziele aus 5b; seit Schritt 8 halten die Felder geraete und "
          "geraete_meldungen 5a und 5b selbst (bis dahin die Schatten), der Kern loggt ohne Filter",
          U.TEIL_5A in s.ausfuehrer.riegel_geraete and U.TEIL_5B in s.ausfuehrer.riegel_geraete and offen_2d == (None, None)
          and type(s.geraete_meldungen) is GE.EigeneMeldungen and s.geraete_meldungen.eigen is e and s.geraete is e
          and s.geraete_meldungen._bei_start in e._nach_start and not logging.getLogger(K.__name__).filters
          and s.ausfuehrer.meldeziele == s.geraete_meldungen.meldeziele)
    check("GU C ein: vor dem Start kein Aufruf an HA und kein Takt", not an_ha(w.hass) and e.zaehler["takte"] == 0)
    ic.starten()
    status = fd["sensor.foxdev_status"]
    soll_zustand, soll_attr = foxcore_status_attribute(None if e.koordinator is None else e.koordinator.data)
    check("GU C ein: nach dem Start der erste Takt; sensor.foxdev_status mit FOXcores Zustand und Attributen (auch foxplugs_aktiv, "
          "foxplugs_dry_run, handbetrieb_seit, devices)",
          e.zaehler["takte"] == 1 and status.native_value == soll_zustand == "Aktiv" and status.extra_state_attributes == soll_attr
          and {"foxplugs_active", "foxplugs_aktiv", "foxplugs_dry_run", "handbetrieb_seit", "devices"} <= set(soll_attr)
          and soll_attr["foxplugs_dry_run"] is False and len(soll_attr["devices"]) == 4,
          str((e.zaehler, status.native_value, sorted(status.extra_state_attributes or {}))))
    k = e.koordinator or types.SimpleNamespace(angefragt=0, update_interval=None, entpreller=None)  # ohne Koordinator: sauber falsch
    n0 = k.angefragt
    A.wechsel(w.hass, LEISTUNG[SP], zst("3.0"), UHR.t)
    A.wechsel(w.hass, WM1, zst("on"), UHR.t)
    A.wechsel(w.hass, L.IDS["grid_export"], zst("100.0"), UHR.t)
    check("GU C ein: der Takt wie FOXplugs (alle 20 s, entprellt 2 s, nicht sofort); ein Wechsel an Dose oder Leistung fordert ihn an, "
          "ein anderer nicht",
          k.update_interval == timedelta(seconds=20) and k.entpreller is not None and k.entpreller.cooldown == 2.0
          and k.entpreller.immediate is False and k.angefragt - n0 == 2,
          str((k.update_interval, k.entpreller and (k.entpreller.cooldown, k.entpreller.immediate), k.angefragt - n0)))
    check("GU C ein: die Geraeteliste und ihre Einstellung nicht im Recorder (wie bei FOXcore); seit 0.21.0 auch die Ueberschussgeraete",
          GE.FoxdevStatus._unrecorded_attributes == frozenset({"devices", "foxplugs_devices", "ueberschuss"}))
    check("GU C ein: alles an HA nur ueber die Dienststelle (Teil 5a) an die vier Dosen",
          all(a[0] == "switch" and a[2].get("entity_id") in DOSEN for a in an_ha(w.hass))
          and s.ausfuehrer.je_teil[U.TEIL_5A]["ausgefuehrt"] == len(an_ha(w.hass)), str(an_ha(w.hass)))
    ok = ic.entladen()
    weg = sorted(a[0][2] for a in angemeldet(w.hass, "remove"))
    check("GU C ein: Entladen meldet die acht Dienste ab (und die zwei lesenden von Baustein 6), speichert den Stand (bis Stufe 2d, "
          "Schritt 8 schloss es dazu den Log-Filter)",
          ok and weg == sorted(U.GERAETE_DIENSTE | U.LESENDE_DIENSTE | U.AUTO_DIENSTE) and GE.SPEICHER_5A in A.SPEICHER, str(weg))

    # Neuladen: FOXcores Einstellung und Ablage aendern sich, FOXhome uebernimmt nicht noch einmal
    uebernommen = A.SPEICHER[GE.SPEICHER_5A]["ablage_uebernommen"]
    w.fc.options["foxplugs"]["search_window_hours"] = 30.0
    AB.FoxcoreFoxplugsStore(w.fc_pfad).set_device_state(TR2, state="idle", learned_slots=9)
    fc_sha2 = sha(w.fc_pfad)
    listen_leeren(False)
    ic2 = Integration(w, {"uebernahme_geraete": True})
    e2 = ic2.system.geraete_eigen
    check("GU C Neuladen: keine zweite Uebernahme (Optionen und Ablage bleiben FOXhomes), FOXcores Datei unberuehrt",
          e2 is not None and e2.optionen["search_window_hours"] == 18.0 and e2.ablage_uebernommen == uebernommen
          and (AB.FoxcoreFoxplugsStore(w.pfad).get_device_state(TR2) or {}).get("learned_slots") != 9 and sha(w.fc_pfad) == fc_sha2,
          str((e2 and e2.optionen.get("search_window_hours"), e2 and e2.ablage_uebernommen, uebernommen,
               AB.FoxcoreFoxplugsStore(w.pfad).get_device_state(TR2), sha(w.fc_pfad) == fc_sha2)))
    ic2.entladen()

    # Seit Stufe 2d, Schritt 8 sind 5 und 6 immer uebernommen (bis dahin unabhaengige Schalter); mit beiden gespeichert dasselbe. Seit
    # Schritt 9 (10.12.2026) liest das Lesesystem den festen Katalog (bis dahin hier mit system.uebernommen_6)
    w6 = Welt(saat=SAAT)
    ic6 = Integration(w6, {"uebernahme_geraete": True, "uebernahme_quellen": True})
    attr6 = ic6.lesesystem().extra_state_attributes
    reg6 = sorted(a[0][2] for a in angemeldet(w6.hass))
    check("GU C 5 und 6 ein: die acht Dienste und die zwei lesenden, Katalog und Dienste beider Uebernahmen",
          reg6 == sorted(U.GERAETE_DIENSTE | U.LESENDE_DIENSTE | U.AUTO_DIENSTE) and attr6["katalog"] == KAT.als_liste()
          and attr6["dienste"] == {**KAT.dienste(), **KAT.dienste_geraete()} and list(ic6.system.katalog) == list(KAT.katalog()),
          str(reg6))
    ic6.entladen()

    # FOXcores Ablage fehlt: die Uebernahme beginnt nicht, ohne Dienste und Entitaeten, ohne Speicher; der naechste Start versucht es neu
    wf = Welt(fc_ablage=False)
    LOG.zeilen.clear()
    icf = Integration(wf, {"uebernahme_geraete": True})
    check("GU C ohne FOXcores Ablage: nicht bereit, gewarnt, keine Dienste der Geraete (die zwei lesenden von Baustein 6 schon), keine "
          "Entitaet von FOXdev, nur sensor (seit Stufe 5c1 dazu die Plattformen der Einstellungen des Autos, sie kommen mit dem Auto, seit 5c2a "
          "auch device_tracker), "
          "kein Speicher von 5a",
          icf.system.geraete_eigen is None
          and sorted(a[0][2] for a in angemeldet(wf.hass)) == sorted(U.LESENDE_DIENSTE | U.AUTO_DIENSTE)
          and not icf.foxdev()
          and wf.hass.config_entries.weitergeleitet == ["sensor", "number", "switch", "time", "text", "select", "button", "device_tracker"]
          and GE.SPEICHER_5A not in A.SPEICHER
          and any("Ablage nicht uebernommen" in z[1] for z in LOG.zeilen if z[0] == "WARNING"), str(LOG.zeilen[-3:]))
    icf.entladen()

    # seit Stufe 2d (09.12.2026): ohne Angabe ist "Geraete uebernehmen" an (bis Stufe 3f const.uebernommen), ueber den echten Start
    wa = Welt(saat=SAAT)
    ica = Integration(wa, {k: v for k, v in A.ALTE_SCHALTER.items() if k != "uebernahme_geraete"}, alte_schalter=False)
    check("GU C seit Stufe 2d: ohne Angabe zu 'Geraete uebernehmen' uebernommen (FOXdev bereit, Teil 5a gesetzt, die acht Dienste)",
          "uebernahme_geraete" not in ica.eintrag.options and ica.system.geraete_eigen is not None
          and ica.system.geraete_eigen.bereit and U.TEIL_5A in ica.system.ausfuehrer.riegel_geraete
          and sorted(a[0][2] for a in angemeldet(wa.hass)) == sorted(U.GERAETE_DIENSTE | U.LESENDE_DIENSTE | U.AUTO_DIENSTE), str(ica.eintrag.options))
    ica.entladen()

    # Seit Stufe 2d, Schritt 8 hier (bis dahin in tests/test_schatten_geraete.py, die mit dem Schatten ging): die Umwandlungen von FOXcores
    # Schema fuer die sieben Dienste (schatten_geraete.umwandeln); der Auszug aus FOXdures Zusammenfassung (foxdure_auszug) ging mit dem
    # Schalter "Quellen uebernehmen" (unten die Eingaenge von 5a)
    def u(dienst, daten):
        try:
            return SG.umwandeln(dienst, daten)
        except Exception as fehler:  # noqa: BLE001 - die Ausnahme ist das Ergebnis
            return ("AUSNAHME", type(fehler).__name__, str(fehler))

    check("GU C Schema: cv.boolean wie HA (Text, Zahl, bool), cv.string macht aus einer Zahl Text",
          u("set_foxplugs_sperre", {"device_key": 5, "aktiv": "on"}) == {"device_key": "5", "aktiv": True}
          and u("set_foxplugs_sperre", {"device_key": "a", "aktiv": " False "}) == {"device_key": "a", "aktiv": False}
          and u("set_foxplugs_sperre", {"device_key": "a", "aktiv": 0}) == {"device_key": "a", "aktiv": False}
          and u("set_foxplugs", {"foxplugs_active": "enable", "search_window_hours": "12"})
          == {"foxplugs_active": True, "search_window_hours": 12.0})
    fehl = [d for d in ({"device_key": "a", "aktiv": "vielleicht"}, {"device_key": None, "aktiv": True},
                        {"device_key": ["a"], "aktiv": True})
            if not (isinstance(u("set_foxplugs_sperre", d), tuple) and u("set_foxplugs_sperre", d)[:2] == ("AUSNAHME", "ValueError"))]
    check("GU C Schema: was HA ablehnt, lehnt die Umwandlung ab (kein Wahrheitswert, None oder Liste als Text)", not fehl, str(fehl))
    p = u("foxplugs_programm", {"device_key": "a", "aktion": "anlegen", "dauer_min_von": "90", "dauer_min_bis": "90,5", "stellung": None})
    check("GU C Schema: vol.Any(None, Coerce(float), cv.string) und vol.Any(None, cv.string) wie bei FOXcore",
          p == {"device_key": "a", "aktion": "anlegen", "dauer_min_von": 90.0, "dauer_min_bis": "90,5", "stellung": None}, str(p))
    check("GU C Schema: Zeitfenster als Zahl (Coerce(int)), Felder ohne Regel bleiben, wie sie sind",
          u("set_foxplugs_device_override", {"device_key": "a", "manual_duration_slots_override": "3", "override": " Start "})
          == {"device_key": "a", "manual_duration_slots_override": 3, "override": " Start "})
    # Stufe 3d (11.12.2026): das Ziel der sechs Dienste eines Geraets ist das Geraet "FOXdev <Name>" (target, device_id). Die Attrappe
    # legt keine Geraete aus device_info an; hier wie HA beim Hinzufuegen jeder Zyklusdauer (async_get_or_create mit ihren Angaben).
    ziel_tests(w, ic)
    # Seit Stufe 2d, Schritt 8 (Quellen): 5a liest Prognose und FOXdures Zahlen nur bei FOXhome selbst (bis dahin ohne Baustein 6 bei
    # FOXplugs' Instanz in FOXcore, mit dem Auszug foxdure_auszug)
    tag = {"verbraucht_kwh": 3.2}
    prog = L.Prognose()
    prog.last_forecast = {"tage": [1, 2]}
    zahlen = {"day_balance": tag, "anderes": 1, "fleet_discharge_ceiling_w": 800}
    p1, f1 = GE.EigeneGeraete(w.hass, U.Ausfuehrer(w.hass), prognose_quelle=lambda: prog,
                              haus_speicher=lambda: types.SimpleNamespace(stand_zahlen=zahlen))._eingaben()
    ohne = GE.EigeneGeraete(w.hass, U.Ausfuehrer(w.hass))._eingaben()
    leer = GE.EigeneGeraete(w.hass, U.Ausfuehrer(w.hass), prognose_quelle=lambda: None,
                            haus_speicher=lambda: types.SimpleNamespace(stand_zahlen={}))._eingaben()
    check("GU C Eingaben: 5a liest FOXhomes Prognose und von FOXhomes Zahlen genau die vier Felder, die FOXplugs liest, als Kopien; "
          "ohne Quellen nichts, leere Zahlen bleiben leer (dann liest der Kern FOXdures Status-Sensor)",
          p1.last_forecast == {"tage": [1, 2]} and p1.last_forecast is not prog.last_forecast
          and f1.last_summary == {"day_balance": tag, "fleet_discharge_ceiling_w": 800} and f1.last_summary["day_balance"] is not tag
          and ohne == (None, None) and leer[0] is None and leer[1].last_summary == {}, str((p1, f1, ohne, leer)))


def ziel_tests(w: Welt, ic: "Integration") -> None:
    """Stufe 3d: das Geraet "FOXdev <Name>" als Ziel der Dienste (an der Attrappe; HA selbst: werkzeuge/geraete_ziel_ha.py)."""
    e = ic.system.geraete_eigen
    register = sys.modules["homeassistant.helpers.device_registry"].async_get(w.hass)
    geraet_id = {}
    for x in ic.foxdev():
        if isinstance(x, GE.FoxdevZyklusdauer):
            angaben = dict(x._attr_device_info)
            geraet_id[x.device_key] = register.async_get_or_create(config_entry_id=ic.eintrag.entry_id, **angaben).id
    foxdev_id = register.async_get_or_create(config_entry_id=ic.eintrag.entry_id, **dict(
        next(x for x in ic.foxdev() if x.entity_id == "sensor.foxdev_status")._attr_device_info)).id
    check("GU C 3d: je Dose ein Geraet FOXdev <Name> mit der Kennung aus teile.haushaltsgeraet, am Eintrag von FOXhome",
          sorted(geraet_id) == sorted(DOSEN) and len(set(geraet_id.values())) == 4 and e.entry_id == ic.eintrag.entry_id
          and all(teile_modul().kennung(ic.eintrag.entry_id, teile_modul().haushaltsgeraet(d)) in register.async_get(geraet_id[d]).identifiers
                  for d in DOSEN), str(geraet_id))
    gesehen = []
    echt = dict(D.DIENSTE)

    def rufen(name, daten):
        try:
            return ("ok", asyncio.run(e._rumpf(name)(types.SimpleNamespace(data=dict(daten)))))
        except Exception as fehler:  # noqa: BLE001 - die Ausnahme ist das Ergebnis
            return (type(fehler).__name__, str(fehler))

    for name in GE.MIT_GERAET:
        D.DIENSTE[name] = lambda u, daten, name=name: gesehen.append((name, dict(daten))) or {"device_key": daten.get("device_key")}
    pflicht = {"reset_foxplugs_learning": {"programm": "alle"}, "foxplugs_befehl": {"befehl": "automatik"},
               "set_foxplugs_sperre": {"aktiv": True}, "foxplugs_programm": {"aktion": "anlegen", "name": "Probe"}}
    try:
        treffer = []
        for name in sorted(GE.MIT_GERAET):
            for d in DOSEN:
                gesehen.clear()
                ergebnis = rufen(name, {"device_id": geraet_id[d], **pflicht.get(name, {})})
                liste = rufen(name, {"device_id": [geraet_id[d]], **pflicht.get(name, {})})
                treffer.append(ergebnis[0] == liste[0] == "ok" and [g[1].get("device_key") for g in gesehen] == [d, d]
                               and all("device_id" not in g[1] for g in gesehen))
        check("GU C 3d: alle sieben Dienste eines Geraets (seit 3e mit foxdev_voreinstellungen) rechnen mit der Dose des Ziels "
              "(device_id als Text und als Liste), je Dose; das Ziel selbst reicht der Rumpf nicht weiter",
              all(treffer) and len(treffer) == 28, str(treffer))
        gesehen.clear()
        alt = rufen("set_foxplugs_sperre", {"device_key": WM1, "aktiv": True})
        beide = rufen("set_foxplugs_sperre", {"device_key": WM2, "device_id": geraet_id[WM2], "aktiv": True})
        leer_ziel = rufen("set_foxplugs_sperre", {"device_key": TR2, "device_id": [], "entity_id": [], "aktiv": True})
        check("GU C 3d: device_key allein gilt weiter (die Karte bis Stufe 5), mit dem Ziel zusammen, wenn beide dasselbe Geraet nennen; "
              "leere Ziele zaehlen nicht",
              alt[0] == beide[0] == leer_ziel[0] == "ok" and [g[1]["device_key"] for g in gesehen] == [WM1, WM2, TR2], str((alt, beide)))
        vorher = e.zaehler["dienste_abgelehnt"]
        gesehen.clear()
        abgelehnt = {
            "widerspruch": rufen("set_foxplugs_sperre", {"device_key": WM1, "device_id": geraet_id[WM2], "aktiv": True}),
            "foxdev": rufen("foxplugs_befehl", {"device_id": foxdev_id, "befehl": "automatik"}),
            "unbekannt": rufen("foxplugs_befehl", {"device_id": "gibt_es_nicht", "befehl": "automatik"}),
            "zwei": rufen("foxplugs_befehl", {"device_id": [geraet_id[SP], geraet_id[WM1]], "befehl": "automatik"}),
            "bereich": rufen("foxplugs_befehl", {"area_id": "kueche", "befehl": "automatik"}),
            "entitaet": rufen("foxplugs_befehl", {"device_id": geraet_id[SP], "entity_id": SP, "befehl": "automatik"}),
            "nichts": rufen("foxplugs_befehl", {"befehl": "automatik"}),
        }
        texte = {k: v[1] for k, v in abgelehnt.items()}
        check("GU C 3d: abgelehnt mit einem Satz (ServiceValidationError, gezaehlt), ohne dass ein Dienst laeuft: verschiedene Geraete, "
              "FOXdev selbst, ein unbekanntes, zwei Geraete, ein Bereich, eine Entitaet, kein Geraet",
              all(v[0] == "ServiceValidationError" for v in abgelehnt.values()) and not gesehen
              and e.zaehler["dienste_abgelehnt"] - vorher == len(abgelehnt)
              and texte["widerspruch"] == GE.ZIEL_WIDERSPRUCH % (WM1, WM2) and texte["foxdev"] == texte["unbekannt"] == GE.ZIEL_FREMD
              and texte["zwei"] == GE.ZIEL_EIN_GERAET % 2 and texte["bereich"] == GE.ZIEL_NUR_GERAET % "area_id"
              and texte["entitaet"] == GE.ZIEL_NUR_GERAET % "entity_id" and texte["nichts"] == GE.ZIEL_FEHLT, str(abgelehnt))
        einstellen = rufen("set_foxplugs", {"device_id": geraet_id[SP], "foxplugs_active": True})
        check("GU C 3d: set_foxplugs gilt fuer alle Geraete und nimmt kein Ziel (wie HAs Schema: fremdes Feld)",
              einstellen[0] == "ServiceValidationError" and "device_id" in einstellen[1], str(einstellen))
        e.entry_id, gemerkt = "", e.entry_id
        ohne_eintrag = rufen("set_foxplugs_sperre", {"device_id": geraet_id[SP], "aktiv": True})
        e.entry_id = gemerkt
        check("GU C 3d: ohne Eintrag (vor der Plattform number) findet sich kein Ziel, abgelehnt statt geraten",
              ohne_eintrag == ("ServiceValidationError", GE.ZIEL_FREMD), str(ohne_eintrag))
    finally:
        D.DIENSTE.clear()
        D.DIENSTE.update(echt)
    echt_sperre = rufen("set_foxplugs_sperre", {"device_id": geraet_id[WM2], "aktiv": True})
    zurueck = rufen("set_foxplugs_sperre", {"device_id": geraet_id[WM2], "aktiv": False})
    check("GU C 3d: mit dem echten Dienst: die Sperre der Dose des Ziels steht danach scharf und wieder geloest (Antwort mit ihrer Kennung)",
          echt_sperre == ("ok", {"device_key": WM2, "sperre_aktiv": True}) and zurueck == ("ok", {"device_key": WM2, "sperre_aktiv": False}),
          str((echt_sperre, zurueck)))


def teile_modul():
    return importlib.import_module("custom_components.foxhome.teile")


# ---------------------------------------------------------------------------------------------------------------------
# Teil D: Uebernahme von Ablage und Optionen
# ---------------------------------------------------------------------------------------------------------------------
def teil_d() -> None:
    # einfuegen statt ueberschreiben
    w = Welt(saat=SAAT)
    vorab = AB.FoxcoreFoxplugsStore(w.pfad)
    vorab._connect().close()
    vorab.set_device_state(SP, state="idle", learned_slots=7)
    e, _ = eigen_bauen(w)
    st = AB.FoxcoreFoxplugsStore(w.pfad)
    check("GU D einfuegen statt ueberschreiben: was in FOXhomes Ablage steht, bleibt; der Rest kommt dazu (gezaehlt)",
          e.bereit and st.get_device_state(SP)["learned_slots"] == 7 and st.get_device_state(WM1)["learned_slots"] == 6
          and e.ablage_zeilen.get("foxplugs_device_state") == 1 and set(e.ablage_zeilen) == set(SG.TABELLEN), str(e.ablage_zeilen))

    # nur lesend
    w = Welt(saat=SAAT)
    fc_sha, fc_zeit = sha(w.fc_pfad), os.stat(w.fc_pfad).st_mtime_ns
    gesehen = []
    echt = sqlite3.connect

    def connect(ziel, *argumente, **schluessel):
        gesehen.append((str(ziel), bool(schluessel.get("uri"))))
        return echt(ziel, *argumente, **schluessel)

    sqlite3.connect = connect
    try:
        e, _ = eigen_bauen(w)
    finally:
        sqlite3.connect = echt
    fc = [x for x in gesehen if SG.FOXCORE_DATEI in x[0]]
    nebenan = [n for n in os.listdir(os.path.dirname(w.fc_pfad)) if n.startswith(SG.FOXCORE_DATEI) and n != SG.FOXCORE_DATEI]
    check("GU D nur lesend: FOXcores Datei nur als URI mit mode=ro geoeffnet, Bytes und Zeitstempel gleich, keine Begleitdatei",
          e.bereit and len(fc) == 1 and fc[0][0].endswith("?mode=ro") and fc[0][0].startswith("file:") and fc[0][1]
          and sha(w.fc_pfad) == fc_sha and os.stat(w.fc_pfad).st_mtime_ns == fc_zeit and not nebenan, str((fc, nebenan)))

    # fehlt FOXcores Ablage: nicht bereit, nichts gespeichert, der naechste Start versucht es neu
    w = Welt(fc_ablage=False)
    e, _ = eigen_bauen(w)
    check("GU D ohne FOXcores Ablage: nicht bereit, nichts gespeichert, keine eigene Ablage, kein Takt",
          not e.bereit and "Ablage nicht uebernommen" in (e.fehler or "") and GE.SPEICHER_5A not in A.SPEICHER
          and not os.path.exists(w.pfad) and e.anmelden() == [], str(e.fehler))
    w.fc_saat(SAAT)
    e2, _ = eigen_bauen(w)
    check("GU D der naechste Start uebernimmt, sobald FOXcores Ablage da ist",
          e2.bereit and AB.FoxcoreFoxplugsStore(w.pfad).get_device_state(WM1)["learned_slots"] == 6)

    # einmal: auch nach dem Neuladen nicht noch einmal (der Merker im Speicher), FOXcores spaetere Zeilen bleiben dort
    AB.FoxcoreFoxplugsStore(w.fc_pfad).set_device_state(TR2, state="idle", learned_slots=9)
    gerufen = []
    original = GE.ablage_uebernehmen
    GE.ablage_uebernehmen = lambda quelle, ziel: gerufen.append(quelle) or original(quelle, ziel)
    try:
        e3, _ = eigen_bauen(w)
    finally:
        GE.ablage_uebernehmen = original
    check("GU D einmal: nach dem Neuladen keine zweite Uebernahme, FOXcores neue Zeile kommt nicht",
          e3.bereit and not gerufen and e3.ablage_uebernommen == e2.ablage_uebernommen
          and AB.FoxcoreFoxplugsStore(w.pfad).get_device_state(TR2) is None, str(gerufen))

    # Optionen: nur FOXplugs' Schluessel, Trockenlauf aus, einmal
    w = Welt(saat=SAAT)
    e, _ = eigen_bauen(w)
    check("GU D Optionen: nur foxplugs_active, foxplugs_devices, search_window_hours und der eigene Trockenlauf aus; keine Zugangsdaten",
          set(e.optionen) == set(GE.OPTIONEN) | {"foxplugs_dry_run"} and e.optionen["foxplugs_dry_run"] is False
          and e.eintrag.options == {"foxplugs": e.optionen} and not kein_geheimnis(), str(sorted(e.optionen)))
    w.fc.options["foxplugs"]["foxplugs_active"] = False
    e2, _ = eigen_bauen(w)
    check("GU D Optionen einmal: eine spaetere Aenderung in FOXcore gilt nicht (FOXhomes eigene Einstellung)",
          e2.optionen["foxplugs_active"] is True and e2.optionen_von == e.optionen_von)
    # Seit Stufe 2d der Gliederung (09.12.2026): ohne FOXcores Einstellung von FOXplugs (ein neuer Haushalt) startet FOXdev im Handbetrieb
    # ohne Geraete und ohne Trockenlauf (GE.VOREINSTELLUNG); liegt FOXcores Ablage noch da, wird sie wie bisher einmal uebernommen
    for name, fremde in (("ohne FOXcores Eintrag", {}), ("ohne Abschnitt foxplugs", {"foxcore": [A.Eintrag("fc1", {"api_key": "x"})]})):
        w = Welt(saat=SAAT)
        w.hass.fremde_eintraege = fremde
        e, _ = eigen_bauen(w)
        check(f"GU D {name} (seit Stufe 2d): bereit im Handbetrieb ohne Geraete und ohne Trockenlauf, so gespeichert; FOXcores "
              "liegengebliebene Ablage einmal uebernommen; keine Zugangsdaten",
              e.bereit and e.fehler is None and e.optionen == GE.VOREINSTELLUNG and e.optionen["foxplugs_active"] is False
              and e.optionen["foxplugs_devices"] == "[]" and e.optionen["foxplugs_dry_run"] is False
              and e.optionen["search_window_hours"] == 24.0 and A.SPEICHER[GE.SPEICHER_5A]["optionen"] == GE.VOREINSTELLUNG
              and e.ablage_uebernommen and AB.FoxcoreFoxplugsStore(w.pfad).get_device_state(WM1)["learned_slots"] == 6
              and not kein_geheimnis(), str((e.fehler, e.optionen, e.ablage_zeilen)))
    w = Welt(fc_ablage=False)
    w.hass.fremde_eintraege = {}
    e, _ = eigen_bauen(w)
    con = sqlite3.connect(w.pfad)
    tabellen = {z[0]: con.execute(f"SELECT COUNT(*) FROM {z[0]}").fetchone()[0]
                for z in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    con.close()
    check("GU D neuer Haushalt (seit Stufe 2d): ohne FOXcores Eintrag und Ablage bereit, mit einer leeren eigenen Ablage (alle Tabellen, "
          "keine Zeile), FOXcores Datei nicht angelegt; der Merker steht, der naechste Start legt nichts neu an",
          e.bereit and e.optionen == GE.VOREINSTELLUNG and set(SG.TABELLEN) <= set(tabellen)
          and all(tabellen[x] == 0 for x in SG.TABELLEN) and e.ablage_zeilen == {x: 0 for x in SG.TABELLEN}
          and A.SPEICHER[GE.SPEICHER_5A]["ablage_uebernommen"] and not os.path.exists(w.fc_pfad), str((e.fehler, tabellen)))
    gerufen = []
    original = GE.ablage_anlegen
    GE.ablage_anlegen = lambda ziel: gerufen.append(ziel) or original(ziel)
    try:
        e2, _ = eigen_bauen(w)
    finally:
        GE.ablage_anlegen = original
    check("GU D neuer Haushalt (seit Stufe 2d): nach dem Neuladen bereit aus dem Speicher, ohne die Ablage noch einmal anzulegen",
          e2.bereit and not gerufen and e2.optionen == GE.VOREINSTELLUNG, str(gerufen))


# ---------------------------------------------------------------------------------------------------------------------
# Teil E: seit Stufe 2d der Gliederung (09.12.2026, Schritt 3) ohne Schalt-Riegel. Bis dahin schaltete FOXdev nur, solange FOXplugs
# foxplugs_dry_run genau true meldete; sonst ging nichts hinaus (unterdrueckt, gezaehlt, belegt)
# ---------------------------------------------------------------------------------------------------------------------
def handbetrieb(w: Welt, e, t0=T0) -> tuple:
    """Erster Takt mit Hauptschalter ein, dann aus: der Kern will jede ruhende Dose einmal einschalten. Gibt die Aufrufe an HA
    (vorher, nachher) zurueck."""
    starten(e, t0)
    vorher = an_ha(w.hass)
    uhr(t0 + 20)
    asyncio.run(e.option_setzen("foxplugs_active", False))
    return vorher, an_ha(w.hass)[len(vorher):]


def teil_e() -> None:
    # was der Kern im Handbetrieb einschaltet (Vergleich fuer die Faelle unten), FOXplugs im Trockenlauf
    w = Welt(saat=SAAT)
    e, aus = eigen_bauen(w)
    erst, offen = handbetrieb(w, e)
    soll = schaltaufrufe(offen)
    check("GU E Trockenlauf: Hauptschalter aus schaltet jede ruhende Dose einmal ein, ueber die Dienststelle",
          soll == [("switch", "turn_on", d) for d in DOSEN] and not erst and aus.je_teil[U.TEIL_5A]["ausgefuehrt"] == 4
          and e.zaehler["geschaltet"] == 4, str(soll))

    # jeder andere Zustand von FOXplugs' Status (bis Stufe 2d war der Riegel dann zu)
    tabelle = [dict(dry_run=False), dict(dry_run="true"), dict(dry_run=1), dict(dry_run=None), dict(dry_run="True"), dict(dry_run=0),
               dict(art="ohne"), dict(art="unavailable"), dict(art="unknown"), dict(art="fehlt")]
    falsch = []
    for angabe in tabelle:
        w = Welt(saat=SAAT)
        e, aus = eigen_bauen(w)
        w.status(**angabe)
        erst, jetzt = handbetrieb(w, e)
        if schaltaufrufe(jetzt) != soll or erst or e.zaehler["unterdrueckt"] or e.belege:
            falsch.append(angabe)
    check("GU E seit Stufe 2d: in jedem anderen Zustand von FOXplugs' Status (false, \"true\", 1, None, ohne Attribut, unavailable, "
          "unknown, ohne Sensor) schaltet FOXdev genauso, nichts unterdrueckt", not falsch, str(falsch))

    # FOXplugs schaltet selbst (foxplugs_dry_run false): bis Stufe 2d ging nichts hinaus
    w = Welt(saat=SAAT, dry_run=False)
    e, aus = eigen_bauen(w)
    erst, jetzt = handbetrieb(w, e)
    check("GU E seit Stufe 2d: meldet FOXplugs foxplugs_dry_run false, schaltet FOXdev trotzdem ueber die Dienststelle (Takte ohne "
          "Fehler); nichts unterdrueckt, keine Belege",
          schaltaufrufe(jetzt) == soll and not erst and e.zaehler["unterdrueckt"] == 0 and e.belege == []
          and e.zaehler["takte"] == 2 and e.zaehler["takt_fehler"] == 0 and aus.je_teil[U.TEIL_5A]["ausgefuehrt"] == 4
          and e.zaehler["geschaltet"] == 4, str((jetzt, e.zaehler, e.belege[-1:])))
    check("GU E seit Stufe 2d: kein Grund, nicht zu schalten (grund None), keine Probleme, die Anzeige ohne Schalt-Riegel und ohne Belege",
          e.grund() is None and e.probleme() == 0 and "schalt_riegel" not in e.anzeige() and e.anzeige()["belege"] == [],
          str((e.grund(), e.probleme(), sorted(e.anzeige()))))
    check("GU E seit Stufe 2d prueft der Teil vor dem Aufruf nichts mehr (kein schalt_riegel in geraete_eigen, kein Grund am Teil); es "
          "entscheidet die Dienststelle allein", not hasattr(GE, "schalt_riegel") and not hasattr(e, "riegel_grund"))

    # die Dienststelle zu (etwa ohne Eintrag): unterdrueckt, gezaehlt und belegt
    w = Welt(saat=SAAT)
    e, aus = eigen_bauen(w, riegel_5a=False)
    aus.riegel_geraete[U.TEIL_5A] = lambda: "zu (Probe)"
    _, zu = handbetrieb(w, e)
    check("GU E die Dienststelle zu (unmittelbar vor dem Aufruf): verriegelt, gezaehlt als unterdrueckt, je Dose belegt mit dem Grund, "
          "angezeigt (Probleme, Belege)",
          not zu and aus.je_teil[U.TEIL_5A]["verriegelt"] == 4 and e.zaehler["unterdrueckt"] == 4
          and [b["ziel"] for b in e.belege] == list(DOSEN) and all("zu (Probe)" in b["grund"] for b in e.belege)
          and e.probleme() == 4 and len(e.anzeige()["belege"]) == 4, str((zu, aus.je_teil[U.TEIL_5A], e.belege[-1:])))

    # FOXplugs verlaesst den Trockenlauf mitten im Takt: bis Stufe 2d gingen die uebrigen Aufrufe nicht hinaus
    w = Welt(saat=SAAT)
    e, aus = eigen_bauen(w)
    w.nach_aufruf = lambda d, s, x: w.status(False) if (d, s) == ("switch", "turn_on") else None
    _, jetzt = handbetrieb(w, e)
    check("GU E seit Stufe 2d: verlaesst FOXplugs mitten im Takt den Trockenlauf, gehen trotzdem alle vier Aufrufe hinaus",
          schaltaufrufe(jetzt) == soll and e.zaehler["unterdrueckt"] == 0 and e.zaehler["geschaltet"] == 4, str(jetzt))

    # die Dienststelle ohne Eintrag und mit einem Riegel, der wirft; nie FOXcores set_foxplugs
    w = Welt()
    leer = U.Ausfuehrer(w.hass)
    # seit Stufe 4b, drittem Teil: ohne gemeldete Geraete darf er keine Dose, auch bei offenem Riegel
    leer.riegel_geraete[U.TEIL_5A] = lambda: None
    a0 = asyncio.run(leer.ausfuehren("switch", "turn_on", {"entity_id": SP}, teil=U.TEIL_5A))
    del leer.riegel_geraete[U.TEIL_5A]
    check("GU E seit Stufe 4b: ein Ausfuehrer, dem FOXdev keine Geraete gemeldet hat, verweigert jede Dose (auch mit offenem Riegel)",
          a0.startswith("verweigert: nicht erlaubt") and not leer.freigaben.nur_5a and not an_ha(w.hass), a0)
    leer.geraete_setzen(E.geraete_aus_liste(GERAETE_LISTE))
    a1 = asyncio.run(leer.ausfuehren("switch", "turn_on", {"entity_id": SP}, teil=U.TEIL_5A))
    leer.riegel_geraete[U.TEIL_5A] = lambda: 1 / 0
    a2 = asyncio.run(leer.ausfuehren("switch", "turn_on", {"entity_id": SP}, teil=U.TEIL_5A))
    a3 = [asyncio.run(leer.ausfuehren("foxcore", "set_foxplugs", {"foxplugs_dry_run": True}, teil=t)) for t in (U.TEIL_5A, U.TEIL_5B)]
    check("GU E Dienststelle: ohne Eintrag zu, ein werfender Riegel zu; FOXcores set_foxplugs verweigert (5a und 5b); kein Aufruf",
          a1.startswith("verriegelt: Geraete uebernehmen ist aus") and a2.startswith("verriegelt: Riegel nicht lesbar (ZeroDivisionError)")
          and all(x.startswith("verweigert:") for x in a3) and not an_ha(w.hass), str((a1, a2, a3)))


# ---------------------------------------------------------------------------------------------------------------------
# Teil F: 5b, die Meldungen
# ---------------------------------------------------------------------------------------------------------------------
LESUNGEN: list = []  # Stufe 2d, Schritt 7: wie oft 5b die Einrichtung aus HA liest


def _anlage(unvollstaendig=()):
    k = GL.konfig_anlage()
    return k, {"fertig": len(k.fertig), "sperr": len(k.sperr), "sonne": True, "aus": list(GE.AUTOMATIONEN), "warnungen": [],
               "wortlaut": {}, "unvollstaendig": list(unvollstaendig)}


async def leser_anlage(hass):
    LESUNGEN.append("anlage")
    return _anlage()


async def leser_halb(hass):
    """Eine Automation war nicht lesbar (wie konfiguration_aus_ha sie unter unvollstaendig fuehrt)."""
    LESUNGEN.append("halb")
    return _anlage(unvollstaendig=["automation.probe_wm1"])


async def leser_weg(hass):
    """HA hat die Automationen nicht (etwa ohne die Blueprints): nichts zu lesen."""
    LESUNGEN.append("weg")
    return None, {"warnungen": ["HA hat keine Automationen geladen"]}


def welt_5b(**weiter) -> Welt:
    extra = {GL.SPRACHDIENST: "unknown", **{t: "idle" for t in GL.TABLETS}}
    return Welt(saat=SAAT, extra=extra, **weiter)


class Fuenf:
    """5a und 5b uebernommen wie in __init__.py, aber 5b startet ausdruecklich nach dem ersten Takt (die Attrappe hat keine
    Ereignisschleife: was 5a im Takt an 5b reicht, laeuft danach, wie HAs call_soon_threadsafe)."""

    def __init__(self, w: Welt, t0=T0, leser=None):
        self.w = w
        self.aus = U.Ausfuehrer(w.hass)
        self.aus.riegel_geraete[U.TEIL_5A] = self.aus.riegel_geraete[U.TEIL_5B] = lambda: None  # wie __init__.py (seit Stufe 2d offen)
        self.m = GE.EigeneMeldungen(w.hass, self.aus, konfig_leser=leser or leser_anlage, sonnenuntergang=lambda h, tag: None,
                                    blueprint_pruefer=False)
        asyncio.run(self.m.vorbereiten())
        self.e = GE.EigeneGeraete(w.hass, self.aus, prognose_quelle=w.prognose_quelle, haus_speicher=w.haus_speicher, meldungen=self.m)
        asyncio.run(self.e.vorbereiten())
        # Stufe 3c: FOXhomes Ablage traegt die Programmliste, wie beim Betreiber (bis 3c saete der Kern sie beim ersten Takt)
        L.programme_saeen(AB.FoxcoreFoxplugsStore(self.e.pfad))
        self.m.eigen = self.e
        self.aus.meldeziele = self.m.meldeziele
        self.spaeter = []
        self.e._spaeter = lambda f, *a: self.spaeter.append((f, a))
        self.ab = [U.geraete_dienste_anmelden(w.hass, GE.rumpfe(self.e))] + self.m.anmelden()
        starten(self.e, t0)
        self.abarbeiten()
        self.m._bei_start()

    def abarbeiten(self):
        while self.spaeter:
            f, a = self.spaeter.pop(0)
            f(*a)

    def wecken_bis(self, t):
        for _ in range(500):
            offen = [x for x in A.WECKER if x[2] and x[0].timestamp() <= t]
            if not offen:
                break
            x = min(offen, key=lambda y: y[0].timestamp())
            x[2] = False
            uhr(max(UHR.t, x[0].timestamp()))
            x[1](x[0])
            self.abarbeiten()
        uhr(max(UHR.t, t))

    def knopf(self, aktion="FOXPLUGS_SONNE_SPUELMASCHINE", benutzer=GL.P_BENUTZER[0]):
        self.w.hass.bus.feuern(M.KNOPF_EREIGNIS, ereignis(M.KNOPF_EREIGNIS, {"action": aktion}, benutzer))

    def ende(self):
        for f in self.ab:
            f()
        asyncio.run(self.m.abschluss())
        asyncio.run(self.e.abschluss())


def teil_f() -> None:
    werte = {m: "ha-%d" % i for i, m in enumerate(MERKER)}
    w = welt_5b(merker=werte)
    n_lesen = len(LESUNGEN)
    f = Fuenf(w)
    m = f.m
    k_anlage = GL.konfig_anlage()
    gesp = A.SPEICHER.get(GE.SPEICHER_5B) or {}
    check("GU F Stufe 2d, Schritt 7: beim ersten Start liest 5b die Einrichtung einmal aus HA und legt sie in den eigenen Speicher "
          "(Herkunft automationen, mit Zeit), genau die gelesene; die Blueprint-Dateien liest es nicht",
          LESUNGEN[n_lesen:] == ["anlage"] and m.konfig == k_anlage and m.konfig_von == GE.KONFIG_AUS_HA == "automationen"
          and isinstance(m.konfig_seit, str) and gesp.get("konfiguration") == M.konfiguration_als_daten(k_anlage)
          and gesp.get("konfiguration_von") == "automationen" and gesp.get("konfiguration_seit") == m.konfig_seit
          and m.konfig_info.get("von") == "automationen" and m._blueprint_pruefer is False and m.blueprints == {}
          and GE.EigeneMeldungen(w.hass, f.aus)._blueprint_pruefer is False,
          str((LESUNGEN[n_lesen:], m.konfig_von, sorted(gesp))))
    check("GU F Start: 5b liest die Einrichtung der 10 Automationen (auch aus), nimmt die Merker einmal aus HAs Helfern und speichert sie",
          m.bereit and m.uebernommen and m.merker_von == "helfer" and dict(m.z.merker) == werte
          and (A.SPEICHER.get(GE.SPEICHER_5B) or {}).get("merker") == werte and A.SPEICHER[GE.SPEICHER_5B]["uebernommen"] is True,
          str((m.bereit, m.merker_von, m.z and dict(m.z.merker), A.SPEICHER.get(GE.SPEICHER_5B))))
    check("GU F hoert nicht auf FOXcores Ereignisse, Ausloesungen und Dienstaufrufe, aber auf die Knoepfe",
          not [a for a, _ in w.hass.bus.hoerer if str(a).startswith("foxcore_") or a in ("automation_triggered", "call_service")]
          and M.KNOPF_EREIGNIS in [a for a, _ in w.hass.bus.hoerer], str([a for a, _ in w.hass.bus.hoerer]))
    auf_10 = sorted(getattr(akt, "__name__", repr(akt)) for ids, akt in A.ZUSTANDSHOERER if set(ids) & set(GE.AUTOMATIONEN))
    check("GU F seit Stufe 2d hoert 5b nicht mehr eigens auf die 10 Automationen (bis dahin fuer die Anzeige des Melde-Riegels); nur der "
          "Kern liest sie mit den Geraeten (an oder aus aendert die Einrichtung nicht)",
          not hasattr(m, "_riegel_wechsel") and set(auf_10) <= {"_zustand_dyn"} and auf_10, str(auf_10))
    vor_lesen, vor_neu = len(LESUNGEN), list(m.neu_angehaengt)
    for hoerer in [h for typ, h in w.hass.bus.hoerer if typ == "automation_reloaded"]:
        hoerer(ereignis("automation_reloaded", {}))
    check("GU F Stufe 2d, Schritt 7: das Neuladen der Automationen aendert die Einrichtung nicht mehr (kein Lesen, kein neues Anhaengen; "
          "bis dahin las 5b sie dann neu)",
          len(LESUNGEN) == vor_lesen and m.neu_angehaengt == vor_neu and m.konfig == k_anlage
          and "automation_reloaded" in [typ for typ, _ in w.hass.bus.hoerer], str((LESUNGEN[vor_lesen:], m.neu_angehaengt)))

    # ein Knopf ruft FOXhomes Dienst (er rechnet wirklich), nie FOXcores; die Antwort nach 6 s an das Handy des Druecker
    w.weiterleiten = True
    vorher = len(an_ha(w.hass))
    f.knopf()
    neu = an_ha(w.hass)[vorher:]
    check("GU F Knopf \"Sonne morgen\": foxhome.foxplugs_befehl sonne_morgen mit FOXplugs' Daten, ueber die Dienststelle (5b), FOXhomes "
          "Dienst rechnet",
          neu[:1] == [("foxhome", "foxplugs_befehl", {"device_key": SP, "befehl": "sonne_morgen", "programm": "sp-05"})]
          and m.zaehler_eigen["befehle"] == 1 and m.zaehler_eigen["knoepfe"] == 1 and f.e.zaehler["dienste"] == 1
          and f.e.zaehler["dienste_abgelehnt"] == 0 and f.aus.je_teil[U.TEIL_5B]["ausgefuehrt"] >= 1, str((neu, m.zaehler_eigen)))
    f.wecken_bis(UHR.t + 10)
    antwort = [a for a in an_ha(w.hass)[vorher:] if a[0] == "notify"]
    check("GU F Knopf: die Antwort an die Handys der Einrichtung (notify ueber die Dienststelle, 5b)",
          antwort and all(a[1] in ("mobile_app_handy_1", "mobile_app_handy_2") for a in antwort), str(antwort))

    # FOXcores Ereignisse loesen nichts aus; dasselbe Ereignis von 5a im Prozess schon
    vorher = len(an_ha(w.hass))
    z0 = m.zaehler_eigen["ereignisse"]
    daten = {"device_key": SP, "programm_name": "1h 65", "dauer_min": "57.5"}
    for typ in (M.EREIGNIS_FERTIG, M.EREIGNIS_FRUEH, M.EREIGNIS_KETTE):
        w.hass.bus.feuern(typ, ereignis(typ, dict(daten)))
    check("GU F ein foxcore_foxplugs_fertig (oder ende_erkannt, trocknen) auf HAs Bus loest uebernommen nichts aus",
          an_ha(w.hass)[vorher:] == [] and m.zaehler_eigen["ereignisse"] == z0, str(an_ha(w.hass)[vorher:]))
    m.ereignis(M.EREIGNIS_FERTIG, dict(daten), UHR.t)
    gemeldet = an_ha(w.hass)[vorher:]
    check("GU F dasselbe Ereignis von 5a (im Prozess): die Fertigmeldung an die Handys, ueber die Dienststelle",
          any(a[0] == "notify" for a in gemeldet) and all(a[0] in ("notify", "tts") for a in gemeldet), str(gemeldet))
    mit_link = [a[2]["data"]["url"] for a in antwort + gemeldet
                if a[0] == "notify" and isinstance(a[2].get("data"), dict) and "url" in a[2]["data"]]
    check("GU F S5 (Plan zum Abschalten von FOXcore, Frage 11): uebernommen fuehrt ein Tipp auf eine Meldung von 5b zu FOXhomes Seite "
          "der Geraete; der Kern behaelt fuer den Schatten den Wortlaut der Blueprints",
          bool(mit_link) and set(mit_link) == {"/foxhome-dashboard/foxdev"} and M.Quellen(jetzt=0.0).url == "/foxcore", str(mit_link))

    # Merker setzt der Kern im eigenen Speicher, nicht in HA
    vorher = len(an_ha(w.hass))
    n0 = m.zaehler_eigen["merker_gesetzt"]
    asyncio.run(m._ausfuehren(M.Aufruf(UHR.t, "automation.probe_spulmaschine_fortschritt_auf_dem_sperrbildschirm", "input_text",
                                       "set_value", json.dumps({"value": "x", "entity_id": [MERKER[0]]}))))
    check("GU F input_text.set_value eines Merkers geht uebernommen nicht an HA (gezaehlt)",
          an_ha(w.hass)[vorher:] == [] and m.zaehler_eigen["merker_gesetzt"] == n0 + 1)

    k = GL.konfig_anlage()
    zehn = {x.automation for x in k.fertig} | {x.automation for x in k.sperr} | {k.sonne.anbieten, k.sonne.knopf}
    check("GU F die Liste der 10 Automationen (geraete_eigen.AUTOMATIONEN; bis Stufe 2d, Schritt 5 las sie der Melde-Riegel der "
          "Rueckgabe, seitdem nur noch Namen) ist genau die der Einrichtung (Fertigmeldung, Sperrbildschirm, Sonne morgen)",
          set(GE.AUTOMATIONEN) == zehn and len(GE.AUTOMATIONEN) == len(zehn) == 10, str(sorted(set(GE.AUTOMATIONEN) ^ zehn)))
    weg = [n for n in ("melde_riegel", "automationen_an", "rueckgabe_meldungen", "zurueckgeben_meldungen") if hasattr(GE, n)]
    weg += [n for n in ("automationen_nicht_aus",) if hasattr(SCH, n)]
    check("GU F seit Stufe 2d, Schritt 5 ohne Rueckgabe der Merker und ohne ihren Melde-Riegel: geraete_eigen ohne melde_riegel, "
          "automationen_an, rueckgabe_meldungen und zurueckgeben_meldungen, schatten ohne automationen_nicht_aus", not weg, str(weg))
    knopf_aut = "automation.foxplugs_sonne_morgen_knopf"
    w.weiterleiten = False
    w.hass.states.werte[knopf_aut] = zst("on")
    vorher = len(an_ha(w.hass))
    b0 = m.zaehler_eigen["befehle"]
    LOG.zeilen.clear()
    f.knopf()
    f.knopf(benutzer=GL.P_BENUTZER[1])
    f.wecken_bis(UHR.t + 20)  # der zweite Druck wartet in der Warteschlange, bis der erste mit seiner Antwort (6 s) fertig ist
    befehle = [a for a in an_ha(w.hass)[vorher:] if a[:2] == ("foxhome", "foxplugs_befehl")]
    check("GU F seit Stufe 2d ohne Melde-Riegel: ist eine der 10 an (hier der Knopf), gehen beide Druecke trotzdem hinaus (zwei Befehle "
          "ueber die Dienststelle), nichts blockiert, keine Warnung",
          len(befehle) == 2 and m.zaehler_eigen["befehle"] - b0 == 2 and "blockiert" not in m.zaehler_eigen
          and not any(z[0] == "WARNING" and "nie zwei Absender" in z[1] for z in LOG.zeilen),
          str((befehle, m.zaehler_eigen, LOG.zeilen[-2:])))
    check("GU F seit Stufe 2d: kein Grund, nicht zu schicken (grund None), die Anzeige ohne Melde-Riegel und blockiert_von",
          m.grund() is None and "melde_riegel" not in m.anzeige() and "blockiert_von" not in m.anzeige()
          and not hasattr(m, "blockiert_von"), str((m.grund(), sorted(m.anzeige()))))
    # die Dienststelle zu (etwa ohne Eintrag), alle Automationen aus
    w.hass.states.werte[knopf_aut] = zst("off")
    f.wecken_bis(UHR.t + 30)
    f.aus.riegel_geraete[U.TEIL_5B] = lambda: "zu (Probe)"
    vorher = len(an_ha(w.hass))
    v0 = m.zaehler_eigen["verriegelt"]
    f.knopf()
    check("GU F die Dienststelle zu (unmittelbar vor dem Aufruf): verriegelt, gezaehlt, nichts geht hinaus",
          an_ha(w.hass)[vorher:] == [] and m.zaehler_eigen["verriegelt"] > v0, str(m.zaehler_eigen))
    f.aus.riegel_geraete[U.TEIL_5B] = lambda: None
    f.wecken_bis(UHR.t + 30)
    # eine Automation geht mitten in einer Meldung an: bis Stufe 2d ging danach nichts mehr hinaus
    vorher = len(an_ha(w.hass))
    w.nach_aufruf = lambda d, s, x: w.hass.states.werte.__setitem__("automation.probe_wm1", zst("on")) if d in ("notify", "tts") else None
    m.ereignis(M.EREIGNIS_FERTIG, {"device_key": WM1, "programm_name": "Baumwolle", "dauer_min": "95"}, UHR.t)
    w.nach_aufruf = None
    trotzdem = an_ha(w.hass)[vorher:]
    check("GU F seit Stufe 2d: geht mitten in einer Meldung eine Automation an, geht die Meldung trotzdem ganz hinaus (mehr als der "
          "erste Aufruf)", len(trotzdem) >= 2 and all(a[0] in ("notify", "tts") for a in trotzdem)
          and w.hass.states.get("automation.probe_wm1").state == "on", str(trotzdem))
    w.hass.states.werte["automation.probe_wm1"] = zst("off")

    # Neuladen: die Merker kommen aus FOXhomes Speicher, nicht mehr aus HAs Helfern
    gespeichert = dict(A.SPEICHER[GE.SPEICHER_5B]["merker"])
    f.ende()
    for mm in MERKER:
        w.hass.states.werte[mm] = zst("fremd", {"min": 0, "max": 255})
    listen_leeren(False)
    seit_vorher = A.SPEICHER[GE.SPEICHER_5B]["konfiguration_seit"]
    ziele_vorher = m.meldeziele()
    n_lesen = len(LESUNGEN)
    f2 = Fuenf(w, UHR.t + 60, leser=leser_weg)
    check("GU F Neuladen: der Kern beginnt mit den Merkern aus FOXhomes Speicher (nicht noch einmal aus HA)",
          f2.m.merker_von == "speicher" and dict(f2.m.z.merker) == gespeichert, str((f2.m.merker_von, f2.m.z and dict(f2.m.z.merker))))
    check("GU F Stufe 2d, Schritt 7: neu geladen kommt die Einrichtung aus dem eigenen Speicher, auch wenn HA die Automationen nicht mehr "
          "hat (nicht gelesen); Herkunft und Zeit bleiben, die Meldeziele der Dienststelle auch",
          f2.m.bereit and LESUNGEN[n_lesen:] == [] and f2.m.konfig == k_anlage and f2.m.konfig_info.get("von") == "speicher"
          and f2.m.konfig_von == "automationen" and f2.m.konfig_seit == seit_vorher and f2.m.meldeziele() == ziele_vorher != {},
          str((f2.m.bereit, LESUNGEN[n_lesen:], f2.m.konfig_info.get("von"), f2.m.konfig_seit, seit_vorher)))
    vor = len(an_ha(w.hass))
    f2.m.ereignis(M.EREIGNIS_FERTIG, {"device_key": WM1, "programm_name": "Baumwolle", "dauer_min": "95"}, UHR.t)
    neu = an_ha(w.hass)[vor:]
    check("GU F Stufe 2d, Schritt 7: mit der Einrichtung aus dem Speicher geht die Fertigmeldung hinaus wie vorher",
          len(neu) >= 2 and all(a[0] in ("notify", "tts") for a in neu), str(neu))
    f2.ende()
    check("GU F Stufe 2d, Schritt 7: der Abschluss behaelt die Einrichtung im Speicher (dieselbe, Herkunft und Zeit unveraendert)",
          A.SPEICHER[GE.SPEICHER_5B]["konfiguration"] == M.konfiguration_als_daten(k_anlage)
          and A.SPEICHER[GE.SPEICHER_5B]["konfiguration_von"] == "automationen" and A.SPEICHER[GE.SPEICHER_5B]["konfiguration_seit"] == seit_vorher)
    check("GU F Abschluss: der Speicher haelt die Uebernahme (uebernommen, Merker)",
          A.SPEICHER[GE.SPEICHER_5B]["uebernommen"] is True and A.SPEICHER[GE.SPEICHER_5B]["merker"] == gespeichert)

    # Seit Stufe 2d, Schritt 8 gibt es kein Ausschalten mehr (bis dahin rechnete ausgeschaltet der Schatten von 5b mit HAs Helfern und
    # liess FOXhomes Speicher, wie er war, GU F "ausgeschaltet nach einer Uebernahme"); ein Speicher aus einer frueheren Uebernahme gilt.
    rueck = {mm: "rueck-%d" % i for i, mm in enumerate(MERKER)}
    w = welt_5b(merker="ha")
    A.SPEICHER[GE.SPEICHER_5B] = {"uebernommen": True, "seit": "2026-12-05T10:00:00+00:00", "merker": dict(rueck), "zuletzt": None}
    f3 = Fuenf(w, UHR.t + 60)
    check("GU F mit dem Speicher einer frueheren Uebernahme: der Kern beginnt mit dessen Merkern (nicht mit HAs Helfern)",
          f3.m.merker_von == "speicher" and dict(f3.m.z.merker) == rueck, str((f3.m.merker_von, f3.m.z and dict(f3.m.z.merker))))
    f3.ende()
    listen_leeren(False)

    # Stufe 2d der Gliederung, Schritt 7 (09.12.2026): die Einrichtung im eigenen Speicher
    k_anlage = GL.konfig_anlage()
    # nicht ganz gelesen: gilt fuer den Lauf, kommt aber nicht in den Speicher; das Neuladen liest dann neu (wie bisher)
    w = welt_5b(merker="ha")
    A.SPEICHER.pop(GE.SPEICHER_5B, None)
    n_lesen = len(LESUNGEN)
    fh = Fuenf(w, UHR.t + 60, leser=leser_halb)
    for hoerer in [h for typ, h in w.hass.bus.hoerer if typ == "automation_reloaded"]:
        hoerer(ereignis("automation_reloaded", {}))
    check("GU F Stufe 2d, Schritt 7: eine nicht ganz gelesene Einrichtung gilt fuer diesen Lauf, kommt aber nicht in den Speicher; das "
          "Neuladen der Automationen liest dann neu",
          fh.m.bereit and fh.m.konfig == k_anlage and fh.m.konfig_von is None and LESUNGEN[n_lesen:] == ["halb", "halb"]
          and "konfiguration" not in (A.SPEICHER.get(GE.SPEICHER_5B) or {}) and fh.m.merker_von == "helfer",
          str((fh.m.bereit, LESUNGEN[n_lesen:], sorted(A.SPEICHER.get(GE.SPEICHER_5B) or {}))))
    fh.ende()
    listen_leeren(False)
    # eine leere Einrichtung (ein Haushalt ohne die Automationen) kommt auch nicht hinein
    w = welt_5b(merker="ha")
    A.SPEICHER.pop(GE.SPEICHER_5B, None)

    async def leser_leer(hass):
        LESUNGEN.append("leer")
        return M.Konfiguration(), {"fertig": 0, "sperr": 0, "sonne": False, "aus": [], "warnungen": [], "wortlaut": {}, "unvollstaendig": []}

    fl = Fuenf(w, UHR.t + 60, leser=leser_leer)
    # 0.22.2: dann gilt FOXhomes eigene Einrichtung (je Geraet von FOXdev eine Fertigmeldung an die Handys des Haupteintrags)
    handys_haupt = list(GE.bestand.von(fl.aus).haupt.get(E.HANDYS) or ())
    eigen_soll = M.konfiguration_aus_einrichtung(list(fl.e.geraete_schluessel()), handys_haupt)
    check("GU F Stufe 2d, Schritt 7: eine leere Einrichtung kommt nicht in den Speicher (der naechste Start liest wieder); seit 0.22.2 "
          "gilt dann FOXhomes eigene: je Geraet von FOXdev eine Fertigmeldung an die Handys des Haupteintrags, Herkunft einrichtung, "
          "auch sie nicht im Speicher, und die Dienststelle laesst genau diese Handys durch",
          fl.m.konfig == eigen_soll and len(eigen_soll.fertig) == len(fl.e.geraete_schluessel()) >= 2 and handys_haupt
          and not eigen_soll.sperr and eigen_soll.sonne is None and fl.m.bereit and fl.m.konfig_von is None
          and fl.m.konfig_info.get("von") == GE.KONFIG_AUS_EINRICHTUNG == "einrichtung"
          and "konfiguration" not in (A.SPEICHER.get(GE.SPEICHER_5B) or {})
          and fl.m.meldeziele().get("handys") == sorted({str(h).replace("notify.", "", 1) for h in handys_haupt}),
          str((sorted(A.SPEICHER.get(GE.SPEICHER_5B) or {}), fl.m.konfig, fl.m.konfig_info.get("von"), handys_haupt)))
    fl.ende()
    listen_leeren(False)
    # unlesbar im Speicher: neu aus HA, ersetzt; der Fehler nennt nur die Stelle; die Merker kommen dann aus HAs Helfern
    w = welt_5b(merker="ha")
    A.SPEICHER[GE.SPEICHER_5B] = {"konfiguration": {"fertig": "kaputt"}, "konfiguration_von": "automationen",
                                  "konfiguration_seit": "2026-12-10T03:00:00+00:00"}
    n_lesen = len(LESUNGEN)
    fk = Fuenf(w, UHR.t + 60)
    check("GU F Stufe 2d, Schritt 7: eine unlesbare Einrichtung im Speicher wird neu aus HA gelesen und ersetzt; der Fehler nennt nur "
          "die Stelle; ohne Merker im Speicher kommen sie aus HAs Helfern",
          fk.m.konfig_speicher_fehler == "konfiguration.fertig: Liste erwartet" and LESUNGEN[n_lesen:] == ["anlage"]
          and fk.m.konfig == k_anlage and A.SPEICHER[GE.SPEICHER_5B]["konfiguration"] == M.konfiguration_als_daten(k_anlage)
          and A.SPEICHER[GE.SPEICHER_5B]["konfiguration_seit"] != "2026-12-10T03:00:00+00:00" and fk.m.merker_von == "helfer"
          and A.SPEICHER[GE.SPEICHER_5B]["merker"] == {mm: "ha" for mm in MERKER},
          str((fk.m.konfig_speicher_fehler, LESUNGEN[n_lesen:], fk.m.merker_von)))
    fk.ende()
    listen_leeren(False)
    # nur die Einrichtung im Speicher (ohne Merker): sie gilt, die Merker kommen einmal aus HAs Helfern
    w = welt_5b(merker="ha")
    nur_konfig = {"konfiguration": M.konfiguration_als_daten(k_anlage), "konfiguration_von": "automationen",
                  "konfiguration_seit": "2026-12-10T03:00:00+00:00"}
    A.SPEICHER[GE.SPEICHER_5B] = copy.deepcopy(nur_konfig)
    n_lesen = len(LESUNGEN)
    fs = Fuenf(w, UHR.t + 60, leser=leser_weg)
    check("GU F Stufe 2d, Schritt 7: steht nur die Einrichtung im Speicher, gilt sie (nicht aus HA gelesen), die Merker kommen einmal aus "
          "HAs Helfern; danach haelt der Speicher beides",
          fs.m.bereit and LESUNGEN[n_lesen:] == [] and fs.m.konfig == k_anlage and fs.m.merker_von == "helfer"
          and A.SPEICHER[GE.SPEICHER_5B]["merker"] == {mm: "ha" for mm in MERKER}
          and all(A.SPEICHER[GE.SPEICHER_5B][s_] == nur_konfig[s_] for s_ in nur_konfig),
          str((fs.m.bereit, LESUNGEN[n_lesen:], fs.m.merker_von, sorted(A.SPEICHER.get(GE.SPEICHER_5B) or {}))))
    fs.ende()
    listen_leeren(False)
    # wirft der erste Schritt des Kerns, steht die gelesene Einrichtung trotzdem schon im Speicher (beim Lesen gespeichert)
    w = welt_5b(merker="ha")
    A.SPEICHER.pop(GE.SPEICHER_5B, None)
    original = GE.M.schritt

    def kern_wirft(*a, **k):
        raise RuntimeError("Kern kaputt")

    GE.M.schritt = kern_wirft
    try:
        fr = Fuenf(w, UHR.t + 60)
    finally:
        GE.M.schritt = original
    gesp = A.SPEICHER.get(GE.SPEICHER_5B) or {}
    check("GU F Stufe 2d, Schritt 7: wirft der erste Schritt des Kerns, steht die gelesene Einrichtung trotzdem schon im Speicher (ohne "
          "Merker: der Kern rechnete noch keinen Schritt)",
          fr.m.fehler_zahl >= 1 and gesp.get("konfiguration") == M.konfiguration_als_daten(k_anlage) and "merker" not in gesp
          and "uebernommen" not in gesp, str((fr.m.fehler_zahl, sorted(gesp))))
    fr.ende()


# ---------------------------------------------------------------------------------------------------------------------
# Teil G: nur die vier Dosen, Hauptschalter, Neuladen mitten im Lauf
# ---------------------------------------------------------------------------------------------------------------------
def teil_g() -> None:
    # Seit Stufe 4b, drittem Teil (11.12.2026): FOXdev meldet seine Geraeteliste dem Ausfuehrer, dessen Freigaben folgen ihr. Eine fuenfte
    # Dose in der Liste schaltet FOXdev darum wie die vier (bis dahin verweigert: die Liste der Uebernahme kannte nur die vier der Anlage);
    # eine Dose, die nicht (mehr) in der Liste steht, bleibt verweigert.
    fc = copy.deepcopy(FC_OPTIONEN)
    fc["foxplugs"]["foxplugs_devices"] = json.dumps(GERAETE_LISTE + [{"name": "Fremde Dose", "switch_entity_id": FREMD,
                                                                      "power_entity_id": "sensor.erfunden_dose_leistung",
                                                                      "profile": "washer"}])
    w = Welt(fc_optionen=fc, saat=SAAT, extra={FREMD: "off", "sensor.erfunden_dose_leistung": "0.0"})
    e, aus = eigen_bauen(w)
    _, zu = handbetrieb(w, e)
    check("GU G seit Stufe 4b: eine fuenfte Dose in der Geraeteliste schaltet FOXdev wie die vier (ihre Zeilen kamen mit der Liste), "
          "nichts verweigert",
          sorted(schaltaufrufe(zu)) == sorted(("switch", "turn_on", d) for d in DOSEN + (FREMD,)) and e.zaehler["verweigert"] == 0
          and aus.je_teil[U.TEIL_5A]["verweigert"] == 0
          and [t.daten["dose"] for t in aus.haushalt.von(E.GERAET)] == list(DOSEN) + [FREMD], str((zu, e.belege[-1:])))
    # die Liste ohne die fuenfte (wie set_foxplugs): ihre Zeilen gehen, die vier bleiben; ein Aufruf an sie wird verweigert
    e._spaeter = lambda f, *a: None  # ohne Speichern (die Attrappe hat keine Ereignisschleife)
    e._optionen_schreiben({K.CONF_FOXPLUGS: {**e.optionen, "foxplugs_devices": json.dumps(GERAETE_LISTE)}})
    a_fremd = asyncio.run(aus.ausfuehren("switch", "turn_off", {"entity_id": FREMD}, teil=U.TEIL_5A))
    check("GU G2 seit Stufe 4b: eine neue Einstellung meldet die Liste neu; was nicht mehr darin steht, wird verweigert, die vier bleiben",
          a_fremd.startswith("verweigert: nicht erlaubt") and {z[2] for z in aus.freigaben.nur_5a if z[0] == "switch"} == set(DOSEN)
          and [t.daten["dose"] for t in aus.haushalt.von(E.GERAET)] == list(DOSEN), (a_fremd, sorted(aus.freigaben.nur_5a)))

    # Hauptschalter aus = Handbetrieb wie FOXplugs: derselbe Ablauf durch den Kern allein (L.FhSeite, gleich FOXcore laut Gegenprobe)
    fall = {"optionen": {"foxplugs": {**{k: FC_OPTIONEN["foxplugs"][k] for k in GE.OPTIONEN}, "foxplugs_dry_run": False}},
            "eingerichtet": True, "koordinator": True}
    ref = L.FhSeite(ordner_neu("referenz"), fall)
    ref.saat(SAAT)
    ref.welt_setzen({**{d: ["off"] for d in DOSEN}, **{LEISTUNG[d]: ["0.0"] for d in DOSEN}, L.IDS["grid_export"]: ["0.0"],
                     L.IDS["foxdure_status"]: list(FOXDURE_STATUS)})
    K._PROGRAMMLISTE = ()
    r = [ref.schritt({"art": "takt", "t": T0})["aufrufe"]]
    ref.schritt({"art": "helfer", "helfer": "option", "args": ["foxplugs_active", False], "t": T0 + 20})
    r += [ref.schritt({"art": "takt", "t": T0 + 20})["aufrufe"], ref.schritt({"art": "takt", "t": T0 + 40})["aufrufe"],
          ref.schritt({"art": "takt", "t": T0 + 60})["aufrufe"]]
    K._PROGRAMMLISTE = ()
    w = Welt(saat=SAAT)
    e, aus = eigen_bauen(w)
    schalter = GE.FoxdevHauptschalter(e, "foxhome1")
    eigen = []
    starten(e, T0)
    eigen.append([list(a) for a in an_ha(w.hass)])
    n = len(an_ha(w.hass))
    uhr(T0 + 20)
    asyncio.run(schalter.async_turn_off())
    for t in (T0 + 40, T0 + 60):
        eigen.append([list(a) for a in an_ha(w.hass)[n:]])
        n = len(an_ha(w.hass))
        takt(e, t)
    eigen.append([list(a) for a in an_ha(w.hass)[n:]])
    check("GU G Hauptschalter aus (switch.foxdev_hauptschalter) = Handbetrieb wie FOXplugs: dieselben Schaltbefehle Takt fuer Takt, jede "
          "ruhende Dose einmal ein, danach nichts",
          eigen == r and [len(x) for x in r] == [0, 4, 0, 0] and schalter.is_on is False and e.optionen["foxplugs_active"] is False
          and e.status_lesen().attributes.get("handbetrieb_seit"), str((eigen, r)))

    # Neuladen mitten im Lauf: der Lauf steht in FOXhomes Ablage und laeuft weiter, ohne Schaltbefehl, ohne zweite Uebernahme
    LAUF_FELDER = ("handlauf_seit", "dwell_started_at", "cycle_energy_wh")
    w = Welt(saat=SAAT)
    e, aus = eigen_bauen(w)
    w.hass.states.werte[SP] = zst("on")
    starten(e, T0)
    for i in range(1, 8):
        w.hass.states.werte[LEISTUNG[SP]] = zst("1850.0")
        takt(e, T0 + 20 * i)
    lage = dict((e.geraet(SP) or {}).get("lage") or {})
    zeile = AB.FoxcoreFoxplugsStore(w.pfad).get_device_state(SP)
    n = len(an_ha(w.hass))
    uebernommen = e.ablage_uebernommen
    asyncio.run(e.abschluss())
    listen_leeren(False)
    e2, _ = eigen_bauen(w, aus=aus)
    starten(e2, T0 + 180)
    lage2 = dict((e2.geraet(SP) or {}).get("lage") or {})
    zeile2 = AB.FoxcoreFoxplugsStore(w.pfad).get_device_state(SP)
    check("GU G Neuladen mitten im Lauf (von Hand): derselbe Lauf (Stufe, handlauf_seit und dwell_started_at in der Ablage, die Arbeit "
          "waechst weiter), kein Schaltbefehl, keine zweite Uebernahme",
          lage.get("stufe") == lage2.get("stufe") == "handlauf" and zeile["handlauf_seit"] == T0 + 20
          and zeile2["handlauf_seit"] == zeile["handlauf_seit"] and zeile2["dwell_started_at"] == zeile["dwell_started_at"]
          and zeile2["cycle_energy_wh"] > zeile["cycle_energy_wh"] > 0
          and an_ha(w.hass)[n:] == [] and e2.ablage_uebernommen == uebernommen and w.hass.states.get(SP).state == "on",
          str((lage.get("stufe"), lage2.get("stufe"), {k: (zeile or {}).get(k) for k in LAUF_FELDER},
               {k: (zeile2 or {}).get(k) for k in LAUF_FELDER}, an_ha(w.hass)[n:])))


def teil_h() -> None:
    """S2 (Plan zum Abschalten von FOXcore, 06.12.2026): der Schalt-Riegel ohne FOXcore. Bis Stufe 2d offen, wenn FOXcores Eintrag
    geloescht oder deaktiviert war (ein ignorierter Fund zaehlte nicht), auch ohne FOXplugs' Status; ein aktiver Eintrag fragte weiter
    FOXplugs' Status. Seit Stufe 2d (09.12.2026, Schritt 3) ohne Schalt-Riegel: FOXdev schaltet in jedem dieser Zustaende."""
    def fc(disabled_by=None, source="user", nr="fc1"):
        return A.Eintrag(nr, options=json.loads(json.dumps(FC_OPTIONEN)), disabled_by=disabled_by, source=source)

    # der letzte Wert: bis Stufe 2d offen
    tabelle = [("aktiv, Trockenlauf", [fc()], dict(dry_run=True), True),
               ("aktiv, FOXplugs schaltet selbst", [fc()], dict(dry_run=False), False),
               ("aktiv, fehlerhaft (Status unavailable)", [fc()], dict(art="unavailable"), False),
               ("aktiv, laedt (Status fehlt)", [fc()], dict(art="fehlt"), False),
               ("deaktiviert, Status fehlt", [fc("user")], dict(art="fehlt"), True),
               ("deaktiviert, Status unavailable", [fc("user")], dict(art="unavailable"), True),
               ("deaktiviert, alter Status: schaltet selbst", [fc("user")], dict(dry_run=False), True),
               ("geloescht", [], dict(art="fehlt"), True),
               ("nur ein ignorierter Fund", [fc(source="ignore", nr="fc0")], dict(art="fehlt"), True),
               ("ignorierter Fund und aktiver Eintrag", [fc(source="ignore", nr="fc0"), fc()], dict(dry_run=False), False),
               ("zwei Eintraege, einer aktiv", [fc("user"), fc(nr="fc2")], dict(dry_run=False), False),
               ("zwei Eintraege, beide deaktiviert", [fc("user"), fc("user", nr="fc2")], dict(art="fehlt"), True)]
    alle_vier = [("switch", "turn_on", d) for d in DOSEN]
    falsch = []
    for name, eintraege, status, _offen_bis_2d in tabelle:
        w = Welt(saat=SAAT)
        e, aus = eigen_bauen(w)
        w.hass.fremde_eintraege = {"foxcore": eintraege}
        w.status(**status)
        erst, jetzt = handbetrieb(w, e)
        if schaltaufrufe(jetzt) != alle_vier or erst or e.zaehler["unterdrueckt"]:
            falsch.append(name)
    check("GU H seit Stufe 2d: in jedem der 12 Zustaende von FOXcores Eintrag und FOXplugs' Status (aktiv mit Trockenlauf, schaltet "
          "selbst, fehlerhaft, laedt; deaktiviert, geloescht, ignorierter Fund, zwei Eintraege) schaltet der Hauptschalter aus jede "
          "ruhende Dose einmal ein", not falsch, str(falsch))
    w = Welt(saat=SAAT)
    e, aus = eigen_bauen(w)
    w.hass.fremde_eintraege = {"foxcore": [fc()]}
    w.hass.config_entries.async_entries = lambda domain: 1 / 0
    w.status(art="fehlt")
    erst, jetzt = handbetrieb(w, e)
    check("GU H seit Stufe 2d: auch eine nicht lesbare Liste der Eintraege haelt FOXdev nicht an (aktiver Eintrag, ohne Status)",
          schaltaufrufe(jetzt) == alle_vier and not erst and e.zaehler["unterdrueckt"] == 0, str((jetzt, e.zaehler)))

    # Ende zu Ende: FOXcores Ablage und Einstellung sind uebernommen (Baustein 5), danach wird FOXcore deaktiviert bzw. geloescht
    for name, ohne in (("deaktiviert", lambda w: setattr(w.fc, "disabled_by", "user")),
                       ("geloescht", lambda w: setattr(w.hass, "fremde_eintraege", {"foxcore": []}))):
        w = Welt(saat=SAAT, dry_run=False)
        e, aus = eigen_bauen(w)
        ohne(w)
        w.status(art="fehlt")
        erst, offen = handbetrieb(w, e)
        check(f"GU H S2 Ende zu Ende, FOXcore {name}, FOXplugs' Status fehlt: der Hauptschalter aus schaltet jede ruhende Dose einmal ein, "
              "durch die Dienststelle",
              schaltaufrufe(offen) == [("switch", "turn_on", d) for d in DOSEN] and not erst
              and aus.je_teil[U.TEIL_5A]["ausgefuehrt"] == 4 and aus.je_teil[U.TEIL_5A]["verriegelt"] == 0
              and e.zaehler["geschaltet"] == 4 and e.zaehler["unterdrueckt"] == 0, str((offen, e.zaehler, aus.je_teil[U.TEIL_5A])))

    # FOXcore deaktiviert; nach dem ersten Einschalten ist er wieder aktiv, und FOXplugs schaltet selbst (bis Stufe 2d ging danach
    # nichts mehr hinaus)
    w = Welt(saat=SAAT, dry_run=False)
    e, aus = eigen_bauen(w)
    w.fc.disabled_by = "user"
    w.nach_aufruf = lambda d, s, x: setattr(w.fc, "disabled_by", None) if (d, s) == ("switch", "turn_on") else None
    _, jetzt = handbetrieb(w, e)
    check("GU H seit Stufe 2d: wird FOXcore nach dem ersten Einschalten wieder aktiv (FOXplugs schaltet selbst), gehen trotzdem alle vier "
          "Aufrufe desselben Takts hinaus",
          schaltaufrufe(jetzt) == alle_vier and e.zaehler["unterdrueckt"] == 0 and e.zaehler["geschaltet"] == 4, str(jetzt))

    # Die internen Kennungen fuer den Kern (FOXcores resolve_internal_reads): bis Stufe 3f loeste FOXdev sie aus der Registry auf
    # (umbenannt galt, abgeschaltet nicht; bis Stufe 2d, Schritt 8 pruefte das GS Registry am Schatten), gelesen hat der Kern zuletzt
    # nur FOXcores FOXdure-Status als Rueckfall. Seit 3f fragt FOXdev die Registry nicht mehr, auch wenn FOXcores Entitaeten darin
    # stehen und an sind.
    w = Welt(saat=SAAT)
    w.hass.register = {("sensor", "foxcore", "foxcore_foxplugs_status"): "sensor.foxplugs_status_2",
                       ("sensor", "foxcore", "foxcore_grid_export"): L.IDS["grid_export"],
                       ("sensor", "foxcore", "foxcore_evvc_mode"): "sensor.evvc_mode",
                       ("sensor", "foxcore", "foxcore_foxdure_status"): L.IDS["foxdure_status"]}
    e, aus = eigen_bauen(w)
    check("GU H Registry seit Stufe 3f: FOXdev loest FOXcores Entitaeten nicht mehr auf (auch eingetragen und an), der Kern bekommt "
          "keine internen Kennungen",
          not hasattr(e, "ids") and not hasattr(e, "_ids_aufloesen") and not hasattr(e._anbindung(), "interne_ids")
          and not hasattr(SG, "INTERN"), str(sorted(vars(e._anbindung()))))


def main() -> int:
    try:
        for name, teil in (("A", teil_a), ("B", teil_b), ("C", teil_c), ("D", teil_d), ("E", teil_e), ("F", teil_f), ("G", teil_g),
                           ("H", teil_h)):
            if name in TEILE:
                teil()
        check("GU nie ein Aufruf an FOXcore (weder set_foxplugs noch foxplugs_befehl)", not FOXCORE_AUFRUFE, str(FOXCORE_AUFRUFE[:3]))
    finally:
        for ordner in ORDNER:
            shutil.rmtree(ordner, ignore_errors=True)
    print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
