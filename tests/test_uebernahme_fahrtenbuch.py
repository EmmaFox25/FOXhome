"""Pruefungen fuer das uebernommene Fahrtenbuch (fahrtenbuch_eigen.py, Teil 2 der Uebernahme von FOXcar: 4a) gegen die Attrappe.

Teil 2 des Plans docs/uebernahme_foxcar_3_4_vorbereitung_2026-12-03.md: Mit dem Schalter "FOXcar uebernehmen" tut FOXhome selbst, was
die 6 laufenden Automationen des Fahrtenbuchs mit ihren drei Skripten tun (die 5 abgeschalteten ziehen nicht um). Geprueft wird:

Teil A spielt die gespeicherten Faelle der Gegenprobe, in denen HA genau die 6 Automationen laufen liess (die 5 aus, kein Schalten),
durch FOXhome uebernommen: die Eingaben des Szenarios als Zustandswechsel und Ereignisse, HAs Vorlage Zuendung aus HAs Protokoll,
Baustein 1 als Spiegel der alten Entitaeten (Quellenweiche, FOXcar-Entitaeten fuer die Spur), die Spur aus einer Nachbildung des
Recorders, OpenStreetMap aus `geo` mit der Laufzeit des Pruefstands, Neustarts mit dem eigenen Speicher. Erwartet: Termine, Meldungen
und Parkplatz wie HA (Zeit auf 10 ms, Inhalt genau), dieselben Wechsel der Merkzettel und am Ende dieselben Merkzettel (auch im
Speicher); kein Ereignis, kein Skript, kein anderer Dienst; je Abstellen eine Frage an OpenStreetMap mit der gerundeten Position.

Teil B: seit Stufe 2d kein Riegel mehr (bis dahin: nie zwei Schreiber), seit Schritt 5 keine Rueckgabe (Schalter aus schreibt nichts,
der Speicher bleibt), OpenStreetMap (Adresse, Parameter,
User-Agent, Fehler, nichts Persoenliches), ein gespeichertes false unter "FOXcar uebernehmen" (seit Teil 8d-C schaltet es nichts
mehr ab: das eigene Fahrtenbuch wie mit dem Schalter an; von Schritt 8 bis 8d-C ohne eigenes Fahrtenbuch: keine Entitaet, kein Aufruf,
kein Speicher; bis dahin verglich der Schatten mit HA), sensor.foxcar_fahrt (Zustaende, nur bei Aenderung, nichts Grosses im Recorder),
Quellenweiche und Spur ("Sensor und Vorgaenger"), Start, Neuladen ohne Start-Ausloeser, Anhalten von HA, Speicherfehler, Warten auf
Baustein 1, Ereignisse von aussen, Parkplatz ausserhalb der Grenzen, die Meldung in HA.

Teil C: der km-Abgleich am EU-Wert (seit 11.12.2026). Teil D, seit Stufe 5c2a (12.12.2026): Parkplatz und Versatz haelt FOXhome im
eigenen Speicher statt in drei Helfern (einmal aus ihnen uebernommen, auf Aenderungen von aussen hoert es weiter), dazu die Entitaeten
sensor.foxcar_km_stand und device_tracker.foxcar_parkplatz am Geraet FOXcar; Teil A erwartet den Parkplatz seitdem im Speicher.

Seit Stufe 5c2b (12.12.2026) liest FOXhome keinen Helfer des Autos mehr (Merkzettel, Parkplatz, Versatz des Trackers, Anker, Anker-Zeit,
Versatz der Anzeige, Akku): Ohne Speicher beginnt das Fahrtenbuch mit der Vorgabe (leere Merkzettel, Parkplatz und Versatz 0), auch
wenn HAs Helfer anderes halten (UF60, UF90, UF92); Aenderungen an den alten Helfern merkt es nicht mehr (UF84, UF93, UF94), es hoert auf
keinen (UF51; Baustein 1 dort seitdem auf keine gebundene Rolle), die Freigaben nennen fuer 4a nur Kalender und Meldung (UF74, UF89), und
die Namen der Rueckkanaele und Saaten gibt es nicht mehr (UF97). Dass ein neuer Versatz als Wechsel in den Kern geht, zeigt seitdem der
km-Abgleich (UF83; bis dahin der Rueckkanal in UF93). Die Faelle der Teile A und C beginnen darum mit dem eigenen Speicher, der den
Stand der Helfer am Anfang des Falls haelt (vorrat; bis 5c2b ohne Speicher, der erste Start nahm ihn aus den Helfern); den Akku liefern
die Einstellungen des Autos (5c, Erzeuger5c), und die Spur liest die Anker-Zeit nur noch an sensor.foxcar_ladestand
(BEGINN_PRUEFSTAND). Die Gegenprobe vergleicht weiter Termine, Meldungen und Parkplaetze mit HA, die Merkzettel und den Parkplatz am
Ende mit FOXhomes eigenem Stand.

Im oeffentlichen Repo (seit 16.12.2026; _pfad.OEFFENTLICH) fehlen die Faelle der Gegenprobe (sie bleiben privat, Stufe 6c): Teil A und
die Faelle von Teil C (UF80 bis UF82) laufen nur hier. Teil B braucht sie nur als Buehne und spielt draussen auf zwei erfundenen Faellen
im selben Format (drei Fahrten an einem Morgen und die Szene zwoelf_stunden_genau nachgebaut, Positionen im Atlantik), HAs Protokoll
dort aus dem Lauf des Kerns; der Rest von Teil C und Teil D brauchen keine Faelle.

Namen beginnen mit "UF". Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_uebernahme_fahrtenbuch.py
(UF_NUR=<Teil des Namens> spielt in Teil A nur passende Faelle.)
"""

from __future__ import annotations

import asyncio
import copy
import gzip
import importlib
import io
import json
import logging
import re
import os
import sys
import tempfile
import time
import types
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import replace
from datetime import datetime, timedelta, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402
import _fahrtenbuch_lauf as FL  # noqa: E402

FE = importlib.import_module("custom_components.foxhome.fahrtenbuch_eigen")
S1 = importlib.import_module("custom_components.foxhome.schatten")
QW = importlib.import_module("custom_components.foxhome.quellenweiche")
U = importlib.import_module("custom_components.foxhome.uebernahme")
SEN = importlib.import_module("custom_components.foxhome.sensor")
DT = importlib.import_module("custom_components.foxhome.device_tracker")  # seit Stufe 5c2a
C = importlib.import_module("custom_components.foxhome.const")
LS = importlib.import_module("custom_components.foxhome.kern.ladestand")
F = FL.F
ZAHL = 0
FEHLER = []

# Namen der Anlage aus dem Treiber der Gegenprobe (nicht aus fahrtenbuch_eigen.py: eine Mutation dort darf die Pruefung nicht mitziehen)
AUS5 = (F.BEGINNT_CARPLAY, F.ENDET_CARPLAY, F.KM_ZUORDNEN, F.OHNE_SIGNAL, F.OHNE_BT)
SECHS_IDS = [eid for eid, aut in FL.AUTOMATIONEN.items() if aut not in AUS5]
FUENF_IDS = [eid for eid, aut in FL.AUTOMATIONEN.items() if aut in AUS5]
MERK_ROLLEN = ("laufend", "wartet", "wartet2", "parkplatz", "app_wach", "standzeit")
FUENF_MERK = ("laufend", "wartet", "wartet2", "parkplatz", "standzeit")
MERK_ID = {v: k for k, v in FL.MERK.items()}
ZAHL_ID = {v: k for k, v in FL.ZAHLEN.items()}
KALENDER = "calendar.probe_fahrtenbuch"
MELDUNG = "muster20_fahrtenbuch_ohne_ende"
SPEICHER = "foxhome.fahrtenbuch"
HALT = "homeassistant_stop"
SCH, AZ, ANK, VERS, LADEART = ("sensor.muster20_ladestand_geschatzt", "input_datetime.muster20_ladestand_zeit", "input_number.muster20_ladestand_anker",
                               "input_number.muster20_anzeige_versatz", "sensor.muster20_ladeart")
FX_LADESTAND, FX_LADEART = "sensor.foxcar_ladestand", "sensor.foxcar_ladeart"
SPIEGEL = {SCH: "geschaetzt", AZ: "anker_zeit", ANK: "anker", VERS: "versatz", LADEART: "ladeart"}
BEGINN = datetime(2026, 11, 30, 15, 9, 39, tzinfo=timezone.utc).timestamp()  # FOXCAR_BEGINN, hier unabhaengig vom Code
# Seit Stufe 5c2b liest die Spur die Anker-Zeit nur noch an sensor.foxcar_ladestand, ab FOXCAR_BEGINN (bis dahin davor an der alten
# input_datetime). Die meisten Faelle der Gegenprobe liegen davor (sie reichen vom 24.10.2026 bis zum 28.03.2027). Im Pruefstand
# schreibt Erzeuger1 die FOXcar-Entitaeten von Anfang an; der Treiber legt das Fahrtenbuch darum mit diesem Beginn an (vor dem ersten
# Fall): Jedes Fenster der Spur liegt dann danach, wie auf der Anlage seit dem 11.12.2026 (die Spur haelt 10,5 Tage, SPUR_S). Mit dem
# echten Beginn fehlten in 32 der 65 Faelle Termine der Standzeit (gemessen am 12.12.2026); UF53 und UF54 pruefen den echten.
BEGINN_PRUEFSTAND = datetime(2026, 10, 1, tzinfo=timezone.utc).timestamp()
# Teil C (km-Abgleich, seit 11.12.2026): Namen der Anlage, nicht aus dem Code
VERSATZ_ID = "input_number.muster20_tracker_km_versatz"
EU_ID = "sensor.probe_mein_datenpaket_kilometerstand"
# Seit Stufe 5c2b: der alte Helfer des Akkus (netto); FOXhome kennt ihn nicht mehr, im Pruefstand liefert ihn 5c (Erzeuger5c)
AKKU_ID = next(eid for eid, rolle in FL.ENTITAETEN.items() if rolle == "akku")


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{str(detail)[:900]}]" if detail else ""))


def dt(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc)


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


for _modul in (FE, U):
    logging.getLogger(_modul.__name__).addHandler(Mitschrift(logging.WARNING))


# --------------------------------------------------------------------------------------------------------------
# Der Recorder: jede Zeile, die HA schreibt; abgefragt wie in HA 2026.10 (wie bis Stufe 2d, Schritt 8 tests/test_schatten_fahrtenbuch.py)
# --------------------------------------------------------------------------------------------------------------
VERLAUF = {}
ABFRAGEN = []
SIGNIFICANT_DOMAINS = {"climate", "device_tracker", "humidifier", "thermostat", "water_heater"}


class _Recorder:
    async def async_add_executor_job(self, funktion, *argumente):
        return funktion(*argumente)


def _anfang(eid, s):
    vor = [z for z in VERLAUF.get(eid, []) if z.last_updated.timestamp() < s][-1:]
    return [A.Zustand(z.state, z.attributes, geaendert=s) for z in vor]


def get_significant_states(hass, start_time, end_time=None, entity_ids=None, filters=None, include_start_time_state=True,
                           significant_changes_only=True, minimal_response=False, no_attributes=False, compressed_state_format=False):
    ABFRAGEN.append((start_time.timestamp(), end_time.timestamp() if end_time else None, list(entity_ids or []),
                     include_start_time_state, significant_changes_only, minimal_response, no_attributes))
    s, e = start_time.timestamp(), (end_time.timestamp() if end_time else float("inf"))
    aus = {}
    for eid in entity_ids:
        zeilen = [z for z in VERLAUF.get(eid, []) if s < z.last_updated.timestamp() < e and not (
            significant_changes_only and eid.split(".")[0] not in SIGNIFICANT_DOMAINS and z.last_changed != z.last_updated)]
        if minimal_response or no_attributes:
            zeilen = [A.Zustand(z.state, {}, geaendert=z.last_changed.timestamp()) for z in zeilen]
        zeilen = (_anfang(eid, s) if include_start_time_state else []) + zeilen
        if zeilen:
            aus[eid] = zeilen
    return aus


_rec = types.ModuleType("homeassistant.components.recorder")
_rec.get_instance = lambda hass: _Recorder()
_hist = types.ModuleType("homeassistant.components.recorder.history")
_hist.get_significant_states = get_significant_states
sys.modules["homeassistant.components.recorder"] = _rec
sys.modules["homeassistant.components.recorder.history"] = _hist


def aufraeumen(speicher=None):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.TAKTE, A.ORTSZEITEN, A.KOORDINATOREN, A.SPAETER):
        liste.clear()
    A.SPEICHER.clear()
    A.AUSSTEHEND.clear()
    VERLAUF.clear()
    ABFRAGEN.clear()
    LOG.clear()
    if speicher:
        A.SPEICHER.update(copy.deepcopy(speicher))


# --------------------------------------------------------------------------------------------------------------
# Der Pruefstand: HA mit FOXhome uebernommen
# --------------------------------------------------------------------------------------------------------------
class Dienste(A._Dienste):
    """Wie die Attrappe (zeichnet auf); setzt dazu Helfer wie HA (input_text, input_number), damit ein Neustart sie liest."""

    def __init__(self, treiber):
        super().__init__()
        self.treiber = treiber

    async def async_call(self, domain, service, data=None, blocking=False, **schluessel):
        self.aufrufe.append(((domain, service, dict(data or {})), dict(schluessel, blocking=blocking)))
        self.treiber.dienst(domain, service, dict(data or {}))


class Erzeuger1:
    """Baustein 1 uebernommen im Pruefstand: liefert, was HAs alte Entitaeten zeigen (so soll Baustein 1 liefern, Teil 0,
    tests/test_quellenweiche.py), meldet jeden Wechsel und schreibt dazu die FOXcar-Entitaeten wie FOXhome (Spur ab FOXCAR_BEGINN)."""

    def __init__(self, treiber):
        self.treiber = treiber
        self.uebernommen = True
        self.bereit = True
        self.ruhig = False
        self.werte = {}
        self._abonnenten = []
        self._wenn_bereit = []

    def geliefert(self, wert):
        return self.werte.get(wert)

    def abonnieren(self, rueckruf):
        self._abonnenten.append(rueckruf)
        return lambda: self._abonnenten.remove(rueckruf) if rueckruf in self._abonnenten else None

    def wenn_bereit(self, fortsetzen):
        if self.bereit:
            fortsetzen()
        else:
            self._wenn_bereit.append(fortsetzen)

    def bereit_werden(self):
        self.bereit = True
        wartend, self._wenn_bereit = self._wenn_bereit, []
        for f in wartend:
            f()

    @staticmethod
    def _wert(eid, z):
        text = z.state
        if eid == AZ:
            ts = z.attributes.get("timestamp")
            text = QW.ha_text(float(ts)) if isinstance(ts, (int, float)) else z.state
        return LS.Wert(text, z.last_changed.timestamp(), z.last_reported.timestamp())

    def spiegeln(self, eid, z, t, still):
        if self.ruhig:
            return
        wert = SPIEGEL[eid]
        alt = self.werte.get(wert)
        self.werte[wert] = self._wert(eid, z)
        self.foxcar(t, still)
        if not still:
            for rueckruf in list(self._abonnenten):
                rueckruf(wert, alt, self.werte[wert], t)

    def alles(self, t, neu=False):
        for eid, wert in SPIEGEL.items():
            z = self.treiber.hass.states.get(eid)
            if z is not None:
                self.werte[wert] = self._wert(eid, z)
        self.foxcar(t, True, neu)

    def foxcar(self, t, still, neu=False):
        st = self.treiber.hass.states

        def zustand(eid):
            z = st.get(eid)
            return z.state if z is not None else "unknown"
        az = st.get(AZ)
        ts = az.attributes.get("timestamp") if az is not None else None
        attr = {"anker": zustand(ANK), "anker_zeit": S1.iso(float(ts)) if isinstance(ts, (int, float)) else None, "versatz": zustand(VERS)}
        self.treiber.setzen(FX_LADESTAND, zustand(SCH), attr, t, still=still, neu=neu)
        self.treiber.setzen(FX_LADEART, zustand(LADEART), {"vom_auto": False}, t, still=still, neu=neu)


class Erzeuger5c:
    """Seit Stufe 5c2b: die Einstellungen des Autos (5c) im Pruefstand. 4a liest bei ihnen nur den Akku (netto), im Prozess; geliefert
    wird, was HA im alten Helfer zeigt (wie Erzeuger1 die alten Entitaeten spiegelt; in den Faellen aendert er sich nie). Bis 5c2b las
    FOXhome ohne 5c den Helfer selbst; seitdem kennt es ihn nicht mehr, ohne 5c rechnete der Kern mit seiner Vorgabe 77 kWh."""

    uebernommen = True
    bereit = True

    def __init__(self, treiber):
        self.treiber = treiber

    def geliefert(self, wert):
        z = self.treiber.hass.states.get(AKKU_ID) if wert == "akku_netto" else None
        return None if z is None else LS.Wert(z.state, z.last_changed.timestamp(), z.last_reported.timestamp())

    @staticmethod
    def abonnieren(rueckruf):
        return lambda: None

    @staticmethod
    def wenn_bereit(fortsetzen):
        fortsetzen()


class Treiber:
    """Ein Szenario durch FOXhome uebernommen (EigenesFahrtenbuch mit Quellenweiche und Ausfuehrer), Neustarts eingeschlossen."""

    def __init__(self, szenario, ha=None, mitten=False, an=(), fehlt=(), speicher=None, osm=None, helfer=None, recorder=True,
                 ohne_kalender=False, zustand_an="on", geloescht=False, km_abgleich=False):
        # speicher: seit Stufe 5c2b ohne Angabe der eigene Speicher mit dem Stand der Helfer am Anfang des Falls (vorrat), wie auf der
        # Anlage seit der Uebernahme; {} ohne Speicher (der erste Start: leer, Vorgabe 0). Bis dahin ohne Angabe ohne Speicher, und der
        # erste Start nahm den Stand einmal aus den Helfern (helfer: ihre Merkzettel, sonst die des Falls; seitdem nur noch HAs Sicht)
        aufraeumen(vorrat(szenario) if speicher is None else speicher)
        # km_abgleich: wie auf der Anlage (seit 11.12.2026); sonst wie HAs 6 Automationen, ohne ihn (die Faelle der Gegenprobe)
        self.km_abgleich = km_abgleich
        # (Zeit, Wert, Zuendung, Zaehler des Trackers, EU-Wert) je neuer Versatz: bis Stufe 5c2a ein Aufruf an den Helfer, seitdem im
        # eigenen Speicher (EigenesFahrtenbuch._versatz_setzen)
        self.versatz_geschrieben = []
        self.s = szenario
        self.ha = ha or {"zuendung": []}
        self.hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_uf_"))
        self.hass.services = Dienste(self)
        self.hass.async_create_task = self._aufgabe
        if mitten:
            self.hass.state = "running"
        self.geloescht = geloescht  # die fehlenden sind geloescht (kein Eintrag in der Registry), HA laeuft nach dem Start ganz
        if geloescht:
            self.hass.register_fehlt = set(fehlt)
        self.hass.config.components = {"recorder"} if recorder else set()
        self.jetzt = szenario["start"] - 1.0
        self.osm_antwort = osm or FL.geo
        self.osm_offen = []  # [Zeit, Nr, Coroutine]
        self.osm_fragen = []  # (Zeit, lat, lon): gefragt
        self.osm_geholt = []  # (lat, lon): beim Pruefstand angekommen
        self.alle = []
        self.ab = []
        self.e = None
        self.gestartet = False
        self.bis_her = None  # bis hierher ist der Plan gelaufen (laufen(bis=...) laesst sich fortsetzen)
        # wie HAs Protokoll: [Zeit, Art, Ziel, Daten] fuer Kalender, Meldung, Parkplatz (ausgefuehrt; der Parkplatz seit Stufe 5c2a im
        # eigenen Speicher: gezaehlt)
        self.aufrufe = []
        self.merk = []  # [Zeit, Rolle, Wert]: Wechsel der Merkzettel und des Parkplatzes (bis Stufe 5c2a HAs Helfer), beide im Speicher
        self.fremd = []  # jeder andere Dienstaufruf
        self.aufgabe_fehler = []  # Ausnahmen in Aufgaben und Rueckrufen (HA protokollierte sie)
        self.wecker_nach_halt = None
        self.eintraege = []  # (Art, Ergebnis, Zeit) jedes Aufrufs, wie FOXhome ihn eintraegt
        self.stand = {r: szenario.get("merk", {}).get(r, "") for r in MERK_ROLLEN}
        self.stand.update({r: str(float(szenario.get("zahlen", {}).get(r, "0.0"))) for r in ZAHL_ID})
        self.e1 = Erzeuger1(self)
        self.e5c = Erzeuger5c(self)  # seit Stufe 5c2b: den Akku gibt es nur noch im Prozess
        self.weiche = QW.Quellenweiche({"1": lambda: self.e1, "4a": lambda: self.e, "5c": lambda: self.e5c})
        t_da = szenario["start"] - FL.NEU_START + FL.NEU_DA
        self.e1.ruhig = True
        for eid, (zustand, attr) in szenario.get("zustaende", {}).items():
            self.setzen(eid, zustand, attr, t_da, still=True)
        self.e1.ruhig = False
        self.e1.alles(t_da)
        helfer = helfer if helfer is not None else szenario.get("merk", {})
        for rolle, eid in MERK_ID.items():
            self.setzen(eid, helfer.get(rolle, ""), {}, t_da - 60, still=True)
        for rolle, eid in ZAHL_ID.items():
            self.setzen(eid, self.stand[rolle], {"min": -90.0 if rolle == "breite" else -180.0}, t_da - 60, still=True)
        for eid in FL.AUTOMATIONEN:
            if eid not in fehlt:
                self.setzen(eid, zustand_an if eid in an else "off", {}, t_da - 60, still=True)
        if not ohne_kalender:
            self.setzen(KALENDER, "off", {}, t_da - 60, still=True)
        self.neues()

    # ---- HA
    def _aufgabe(self, ziel, name=None, eager_start=True):
        self.hass.aufgaben.append(name or "aufgabe")
        if name == "foxhome_fahrtenbuch_osm":
            self.osm_offen.append([self.jetzt + FL.LATENZ_OSM + F.SPAET, len(self.osm_fragen), ziel])
            return None
        return self._ausfuehren_lassen(ziel)

    def _ausfuehren_lassen(self, ziel):
        try:
            return sofort(ziel)
        except Exception as fehler:  # noqa: BLE001 - wie HA: die Aufgabe endet, die Ausnahme steht im Protokoll
            self.aufgabe_fehler.append(type(fehler).__name__)
            return None

    def _osm_holen(self, lat, lon):
        self.osm_geholt.append((lat, lon))
        return self.osm_antwort(lat, lon)

    def dienst(self, domain, service, data):
        """Ein Helfer, den jemand setzt, steht danach in HA (seit Stufe 5c2a setzt FOXhome keinen mehr: UF02, UF82)."""
        if domain in ("input_text", "input_number") and service == "set_value":
            eid = data["entity_id"]
            alt = self.hass.states.get(eid)
            text = str(data["value"]) if domain == "input_text" else str(float(data["value"]))
            self.setzen(eid, text, alt.attributes if alt is not None else {}, self.jetzt)

    def versatz_neu(self, text):
        """Seit Stufe 5c2a: ein neuer Versatz im eigenen Speicher, dazu Zuendung, Zaehler des Trackers und EU-Wert in diesem Augenblick
        (bis dahin aufgezeichnet beim Aufruf an den Helfer)."""
        z, trk, eu = (self.hass.states.get(x) for x in (FL.ZUENDUNG_ID, FL.TRACKER_ID, EU_ID))
        self.versatz_geschrieben.append((self.jetzt, float(text), z.state if z else None,
                                         trk.attributes.get("odometer") if trk else None, eu.state if eu else None))

    def setzen(self, eid, zustand, attr, t, still=False, neu=False):
        """Wie hass.states.async_set: gleicher Zustand und gleiche Attribute melden nur (keine Zeile, kein Wechsel). `neu`: die
        Entitaet meldet sich nach einem Neustart neu (last_changed neu, eine Zeile)."""
        alt = self.hass.states.werte.get(eid)
        if not neu and alt is not None and alt.state == zustand and alt.attributes == dict(attr):
            alt.last_reported = dt(t)
            return
        lc = alt.last_changed.timestamp() if (not neu and alt is not None and alt.state == zustand) else t
        z = A.Zustand(zustand, attr, geaendert=lc)
        z.last_updated = dt(t)
        z.last_reported = dt(t)
        VERLAUF.setdefault(eid, []).append(z)
        if still:
            self.hass.states.werte[eid] = z
        else:
            A.wechsel(self.hass, eid, z, t)
        if eid in SPIEGEL:
            self.e1.spiegeln(eid, z, t, still)

    def feuern(self, typ, daten, t):
        e = A.Ereignis(daten, t)
        e.event_type = typ
        self.hass.bus.feuern(typ, e)

    # ---- FOXhome
    def neues(self):
        """FOXhome laedt (beim Start von HA, vor "gestartet"): eigener Speicher, Lauscher an. Seit Stufe 5c2b mit dem Beginn der
        FOXcar-Entitaeten im Pruefstand (BEGINN_PRUEFSTAND: die Spur nimmt ihn beim Anlegen)."""
        echt_beginn = QW.FOXCAR_BEGINN
        QW.FOXCAR_BEGINN = BEGINN_PRUEFSTAND
        try:
            e = FE.EigenesFahrtenbuch(self.hass, U.Ausfuehrer(self.hass), self.weiche)
        finally:
            QW.FOXCAR_BEGINN = echt_beginn
        e.uhr = lambda: self.jetzt
        if not self.km_abgleich:
            e.km_abgleich_an = False
        e.osm_holen = self._osm_holen
        echt_ausfuehren = e._ausfuehren
        e._ausfuehren = lambda a, e=e, echt=echt_ausfuehren: self._ausfuehren(e, echt, a)
        echt_osm = e._osm

        def osm(nr, lat, lon, echt=echt_osm):
            self.osm_fragen.append((self.jetzt, lat, lon))
            return echt(nr, lat, lon)
        e._osm = osm
        echt_eintragen = e._eintragen

        def eintragen(art, ergebnis, echt=echt_eintragen):
            self.eintraege.append((art, ergebnis, self.jetzt))
            return echt(art, ergebnis)
        e._eintragen = eintragen
        echt_versatz = e._versatz_setzen

        def versatz_setzen(text, jetzt, echt=echt_versatz):
            self.versatz_neu(text)
            return echt(text, jetzt)
        e._versatz_setzen = versatz_setzen
        self.e = e
        sofort(e.vorbereiten())
        self.ab = e.anmelden()
        self.alle.append(e)
        return e

    def _ausfuehren(self, e, echt, a):
        if a.art == "setzen" and a.ziel in self.stand:
            d = a.inhalt
            if len(d["value"]) <= F.MERK_MAX[a.ziel] and d["value"] != self.stand[a.ziel]:
                self.stand[a.ziel] = d["value"]
                self.merk.append([a.zeit, a.ziel, d["value"]])
        vorher, zahl_vorher = len(self.hass.services.aufrufe), e.aufrufe["zahl"]
        echt(a)
        if a.art == "zahl" and e.aufrufe["zahl"] > zahl_vorher:
            # seit Stufe 5c2a steht der Parkplatz im Zustand des Kerns und im eigenen Speicher: ausgefuehrt heisst gezaehlt (bis dahin
            # der Aufruf an HAs Helfer, nur in seinen Grenzen, mit dem Wert als Zahl)
            rolle, wert = a.ziel, float(a.inhalt["value"])
            self.aufrufe.append([a.zeit, "zahl", rolle, {"value": wert}])
            if str(wert) != self.stand[rolle]:
                self.stand[rolle] = str(wert)
                self.merk.append([a.zeit, rolle, str(wert)])
        for (dom, dienst, daten), _k in self.hass.services.aufrufe[vorher:]:
            if (dom, dienst) == ("calendar", "create_event") and daten.get("entity_id") == KALENDER:
                self.aufrufe.append([a.zeit, "kalender", "kalender", {k: v for k, v in daten.items() if k != "entity_id"}])
            elif (dom, dienst) == ("persistent_notification", "create"):
                self.aufrufe.append([a.zeit, "meldung", "meldung", dict(daten)])
            else:
                self.fremd.append((dom, dienst, daten))

    def starten(self, t):
        """HA ist gestartet: was async_at_started vorgemerkt hat, laeuft einmal."""
        self.jetzt = max(self.jetzt, t)
        self.gestartet = True
        if self.geloescht:
            self.hass.state = A.CoreState.running
        while A.STARTS:
            try:
                A.STARTS.pop(0)(self.hass)
            except Exception as fehler:  # noqa: BLE001 - wie HA: der Rueckruf endet, die Ausnahme steht im Protokoll
                self.aufgabe_fehler.append(type(fehler).__name__)

    def wecken_bis(self, t):
        """Termine des laufenden FOXhome und Antworten von OpenStreetMap bis t, in ihrer Zeit (bei gleicher Zeit zuerst die Antwort)."""
        while True:
            if len(A.WECKER) > 400:
                A.WECKER[:] = [w for w in A.WECKER if w[2]]
            kandidaten = [(o[0], 0, o[1], o) for o in self.osm_offen]
            if self.e is not None:
                kandidaten += [(w[0].timestamp(), 1, i, w) for i, w in enumerate(A.WECKER)
                               if w[2] and getattr(w[1], "__self__", None) is self.e]
            if not kandidaten:
                return
            k = min(kandidaten, key=lambda x: (x[0], x[1], x[2]))
            if k[0] > t + 1e-9:
                return
            self.jetzt = max(self.jetzt, k[0])
            if k[1] == 0:
                self.osm_offen.remove(k[3])
                self._ausfuehren_lassen(k[3][2])
            else:
                k[3][2] = False
                k[3][1](k[3][0])

    def stopp(self, t):
        """HA haelt an: FOXhome bekommt homeassistant_stop; die Lauscher enden mit HA."""
        self.wecken_bis(t)
        self.jetzt = max(self.jetzt, t)
        self.feuern(HALT, {}, t)
        self.wecker_nach_halt = getattr(self.e, "_wecker_ab", None)  # vor dem Ende der Lauscher: HA laeuft noch eine Weile
        for f in self.ab:
            f()
        self.ab = []
        self.e = None

    def neu_da(self, t, aenderungen):
        """Die Quellen melden sich neu (mit dem, was sich waehrend des Neustarts aenderte); Helfer und Automationen stellt HA wieder
        her, die Vorlage Zuendung rechnet HA neu (aus HAs Protokoll), die FOXcar-Entitaeten entstehen neu."""
        neu = {eid: (z.state, z.attributes) for eid, z in self.hass.states.werte.items()
               if (eid in FL.ENTITAETEN or eid in FL.ZEILEN_FUER) and eid != FL.ZUENDUNG_ID}
        neu.update({eid: (v[0], v[1]) for eid, v in aenderungen.items()})
        self.e1.ruhig = True
        for eid, (zustand, attr) in neu.items():
            self.setzen(eid, zustand, attr, t, still=True, neu=True)
        self.e1.ruhig = False
        self.e1.alles(t, neu=True)

    def laufen(self, extra=(), bis=None):
        s = self.s
        plan, neu_da = [], []
        for x in list(s["schritte"]) + list(extra):
            if x[0] > s["ende"]:
                continue
            if x[1] == "neustart":
                plan += [(x[0], 3, ["stopp"]), (x[0] + FL.NEU_DA, -1, ["neu_da", x[2] if len(x) > 2 else {}]),
                         (x[0] + FL.NEU_START, -1, ["neu_start"])]
                neu_da.append(x[0] + FL.NEU_DA)
            else:
                plan.append((x[0], 0, x))
        for t, z in self.ha.get("zuendung", []):
            plan.append((t, 0.5, ["zuendung", z]))
        plan.sort(key=lambda p: (p[0], p[1]))
        for t, _rang, x in plan:
            if self.bis_her is not None and t <= self.bis_her:
                continue
            if bis is not None and t > bis:
                break
            if not self.gestartet and t >= s["start"]:
                self.starten(s["start"])
            self.wecken_bis(t)
            self.jetzt = max(self.jetzt, t)
            if x[0] == "stopp":
                self.stopp(t)
            elif x[0] == "neu_da":
                self.neu_da(t, x[1])
            elif x[0] == "neu_start":
                self.neues()
                self.starten(t)
            elif x[0] == "zuendung":
                self.setzen(FL.ZUENDUNG_ID, x[1], {"device_class": "power"}, t, neu=any(abs(t - n) < 1e-6 for n in neu_da))
            elif x[1] == "zustand":
                self.setzen(x[2], x[3], x[4], t)
            elif x[1] == "ereignis":
                self.feuern(x[2], dict(x[3]), t)
            else:
                raise ValueError(x)
        if not self.gestartet:
            self.starten(s["start"])
        ende = s["ende"] if bis is None else min(bis, s["ende"])
        self.wecken_bis(ende)
        self.jetzt = max(self.jetzt, ende)
        self.bis_her = ende
        return self

    def protokoll(self):
        return {"aufrufe": self.aufrufe, "merk": self.merk, "zuendung": self.ha.get("zuendung", []),
                "starts": [e.gestartet_ts for e in self.alle if e.gestartet_ts is not None]}

    def summe(self, art):
        return sum(getattr(e, art) if not isinstance(getattr(e, art), dict) else sum(getattr(e, art).values()) for e in self.alle)


def soll_aus(ha):
    """Was HA getan hat, so wie FOXhome es tut: Kalender, Meldung, Parkplatz (nur in den Grenzen des Helfers: sonst wirft HA, und
    FOXhome ruft nicht), die Wechsel der Helfer, die Starts."""
    aufrufe = [a for a in ha["aufrufe"] if a[1] in ("kalender", "meldung")
               or (a[1] == "zahl" and F.ZAHL_GRENZEN[a[2]][0] <= float(a[3]["value"]) <= F.ZAHL_GRENZEN[a[2]][1])]
    return {"aufrufe": aufrufe, "merk": ha["merk"], "zuendung": ha.get("zuendung", []), "starts": ha["starts"]}


def ende_soll(s, ha):
    st = {r: s.get("merk", {}).get(r, "") for r in MERK_ROLLEN}
    for _t, r, w in ha["merk"]:
        if r in st:
            st[r] = w
    return st


def kern_fragen(s):
    """Die Fragen des Kerns im Lauf der Gegenprobe (tests/_fahrtenbuch_lauf.py): an OpenStreetMap (Position) und nach der Spur. HA
    fragt Nominatim auch im Skript zum Teilen (je Grenze); das steht nicht in HAs Protokoll, nur hier."""
    fragen = {"osm": [], "spur": 0}

    def antworter(lauf, a, d):
        if a.ziel == "osm":
            fragen["osm"].append((d["lat"], d["lon"]))
        else:
            fragen["spur"] += 1
        return None
    FL.Lauf(s, antworter=antworter).laufen()
    return fragen


def teilfolge(kurz, lang):
    it = iter(lang)
    return all(x in it for x in kurz)


def nur_sechs(s):
    s = copy.deepcopy(s)
    s["aus"] = list(AUS5)
    s["schritte"] = [x for x in s["schritte"] if x[1] != "automation"]
    return s


def vorrat(s):
    """Seit Stufe 5c2b (12.12.2026) liest FOXhome keinen Helfer des Autos mehr: ohne Speicher begaenne es mit leeren Merkzetteln,
    Parkplatz und Versatz 0 (die Vorgabe, UF60, UF90), HA dagegen mit dem Stand seiner Helfer. Auf der Anlage fuehrt FOXhome das
    Fahrtenbuch seit der Uebernahme (03.12.2026) mit dem eigenen Speicher; hier haelt er, was HAs Helfer am Anfang des Falls halten: die
    5 Merkzettel, den Parkplatz und den Versatz mit dem Wechsel seines Helfers. Bis 5c2b begannen die Laeufe ohne Speicher, und FOXhome
    nahm den Stand beim ersten Start einmal aus den Helfern."""
    t_da = s["start"] - FL.NEU_START + FL.NEU_DA
    return {SPEICHER: {"uebernommen": True, "seit": S1.iso(t_da - 86400),
                       "merkzettel": {r: s.get("merk", {}).get(r, "") for r in FUENF_MERK},
                       "zahlen": {r: str(float(s.get("zahlen", {}).get(r, "0.0"))) for r in ZAHL_ID},
                       "km_versatz": {"wert": str(float(s["zustaende"][VERSATZ_ID][0])), "geaendert": t_da},
                       "gespeichert": S1.iso(t_da - 60)}}


# --------------------------------------------------------------------------------------------------------------
# Erfundene Faelle (seit 16.12.2026, fuer das oeffentliche Repo): Dort fehlen die Faelle der Gegenprobe (sie bleiben privat, Stufe 6c).
# Teil B braucht sie nur als Buehne; draussen spielt er auf zwei erfundenen Faellen, gebaut wie die Szenen in
# werkzeuge/fahrtenbuch_gegenprobe.py (Werte erfunden, Positionen im Atlantik). HAs Protokoll gibt dort der Lauf des Kerns (wie in UF73).
# --------------------------------------------------------------------------------------------------------------
ROLLE_ID = {rolle: eid for eid, rolle in FL.ENTITAETEN.items()}
MEZ = timezone(timedelta(hours=1))  # die Ortszeit der Faelle (November)


def _mez(t):
    return datetime.fromtimestamp(t, MEZ).isoformat()


def _trk(zone, zuendung, km, pos):
    """Ein Wechsel des Trackers ohne die Zeit: [entity_id, Zustand, Attribute]."""
    return [FL.TRACKER_ID, zone, {"ignition": zuendung, "odometer": km, "latitude": pos[0], "longitude": pos[1],
                                  "io800": 14100 if zuendung else 12600}]


def _anker_zeit(ts):
    """Die Anker-Zeit wie HAs input_datetime: Zustand in Ortszeit, Attribute wie anker_attr in werkzeuge/fahrtenbuch_gegenprobe.py."""
    d = datetime.fromtimestamp(int(ts), MEZ)
    return [d.strftime("%Y-%m-%d %H:%M:%S"), {"has_date": True, "has_time": True, "editable": True, "year": d.year, "month": d.month,
                                               "day": d.day, "hour": d.hour, "minute": d.minute, "second": d.second,
                                               "timestamp": float(int(ts))}]


def _app_wert(t, soc):
    """Ein frischer Wert der App und gleich danach der Anker (Zeit, Wert, Schaetzung), wie app_wert in der Gegenprobe: die Wechsel,
    die 4a bei Baustein 1 hoert (UF10, UF12, UF13, UF14)."""
    return [[t, "zustand", ROLLE_ID["app"], str(round(soc - 2.5, 2)), {}],
            [t + 0.3, "zustand", ROLLE_ID["anker_zeit"], *_anker_zeit(int(t) + 1)],
            [t + 0.4, "zustand", ROLLE_ID["anker"], str(round(soc, 3)), {}],
            [t + 0.5, "zustand", ROLLE_ID["schaetzung"], str(round(soc, 1)), {}]]


def _erfunden(name, start, ende, schritte, merk=None, zahlen=None, pos=(53.1, -24.6)):
    """Ein Szenario im Format der Gegenprobe (tests/_fahrtenbuch_lauf.py) mit genau den 6 Automationen, die Ausgangslage wie in den
    Szenen der Gegenprobe; dazu HAs Protokoll aus dem Lauf des Kerns."""
    eu_zeit = datetime.fromtimestamp(start - 50000, timezone.utc).isoformat()
    s = {"name": name, "start": start, "ende": ende, "merk": merk or {}, "zahlen": zahlen or {}, "aus": list(AUS5), "schritte": schritte,
         "zustaende": {FL.TRACKER_ID: _trk("home", False, 5070000, pos)[1:], ROLLE_ID["bewegung"]: ["off", {}],
                       ROLLE_ID["tempo"]: ["0", {}],
                       ROLLE_ID["iphone"]: ["home", {"latitude": pos[0], "longitude": pos[1], "gps_accuracy": 10}],
                       ROLLE_ID["adresse"]: ["x", {"Name": "Lindenweg", "Locality": "Neustadt"}], ROLLE_ID["app"]: ["74.0", {}],
                       ROLLE_ID["schaetzung"]: ["76.5", {}], ROLLE_ID["anker_zeit"]: _anker_zeit(start - 3600),
                       ROLLE_ID["anker"]: ["76.5", {}], ROLLE_ID["anzeige_versatz"]: ["2.5", {}], ROLLE_ID["akku"]: ["77.0", {}],
                       ROLLE_ID["km_versatz"]: ["1.837", {}], ROLLE_ID["zaehler"]: ["5234.5", {}],
                       ROLLE_ID["eu_km"]: ["5070", {"data_captured_at": eu_zeit}], FL.SPUR_STANDZEIT["box"]: ["0.0", {}],
                       FL.SPUR_STANDZEIT["ladeart"]: ["aus", {}]}}
    return {"szenario": s, "ha": FL.Lauf(s).laufen()}


def drei_fahrten():
    """Drei Fahrten mit dem Tracker an einem Morgen, knapp 30 min auseinander (Zuendung, erste Bewegung, unterwegs alle 20 s, keine
    Bewegung, Abstellen): zur Arbeit, irgendwohin ausserhalb jeder Zone (nur dort fragt der Kern OpenStreetMap) und nach Hause. Die
    App meldet den Ladestand mit dem Anker kurz nach der Zuendung und unterwegs (wie in den aufgezeichneten Faellen). Die Positionen
    haben mehr als 4 Stellen (UF35)."""
    t0 = datetime(2026, 11, 27, 7, 0, tzinfo=MEZ).timestamp()
    t, km, pos, zone, soc, schritte = t0 + 120, 5070000, (53.1, -24.6), "home", 76.5, []
    for ziel in ("Arbeit", "not_home", "home"):
        soc = round(soc - 0.2, 1)  # im Stand verloren, die App meldet es nach der Zuendung
        schritte += [[t, "zustand", *_trk(zone, True, km, pos)], *_app_wert(t + 20, soc),
                     [t + 30, "zustand", ROLLE_ID["bewegung"], "on", {}]]
        for i in range(10):
            km, pos = km + 250, (round(pos[0] + 0.002237, 6), round(pos[1] + 0.000413, 6))
            schritte.append([t + 40 + 20 * i, "zustand", *_trk("not_home", True, km, pos)])
        soc = round(soc - 1.1, 1)  # unterwegs
        schritte += _app_wert(t + 145, soc)
        schritte += [[t + 260, "zustand", ROLLE_ID["bewegung"], "off", {}], [t + 290, "zustand", *_trk(ziel, False, km + 40, pos)]]
        t, km, zone = t + 1790, km + 40, ziel
    parkplatz = F._json({"o": "Zuhause", "e": _mez(t0 - 7200), "s": 76.5})
    return _erfunden("erfunden_drei_fahrten", t0, t - 600, schritte, merk={"parkplatz": parkplatz},
                     zahlen={"breite": "53.1", "laenge": "-24.6"})


def zwoelf_stunden():
    """Die Szene zwoelf_stunden_genau der Gegenprobe, nachgebaut: um 03:30 ist ein Wartezettel 12 h 10 s alt (geht ins Fahrtenbuch),
    einer 11 h 59 min 50 s (bleibt), die laufende Fahrt 12 h 50 s (verworfen, die Meldung in HA)."""
    nacht = datetime(2026, 11, 27, 3, 30, tzinfo=MEZ).timestamp()
    w = F._json({"b": _mez(nacht - 43800), "e": _mez(nacht - 43210), "s0": 60.0, "s1": 59.0, "z": -1, "k0": 5000, "o0": "Arbeit",
                 "o1": "Zuhause"})
    w2 = F._json({"b": _mez(nacht - 44000), "e": _mez(nacht - 43190 + 7200), "s0": 61.0, "s1": 60.0, "z": -1, "k0": 4998,
                  "o0": "Zuhause", "o1": "Arbeit"})
    laufend = F._json({"b": _mez(nacht - 43250), "s0": 59.0, "k0": 5002, "o0": "Zuhause"})
    iphone = [nacht - 60, "zustand", ROLLE_ID["iphone"], "home", {"latitude": 53.1 + 0.0002, "longitude": -24.6, "gps_accuracy": 10}]
    return _erfunden("szene_zwoelf_stunden_genau", nacht - 600, nacht + 600, [iphone],
                     merk={"wartet": w, "wartet2": w2, "laufend": laufend})


# --------------------------------------------------------------------------------------------------------------
# Teil A: die Faelle der Gegenprobe mit genau den 6 Automationen, durch FOXhome uebernommen
# --------------------------------------------------------------------------------------------------------------
if _pfad.OEFFENTLICH:  # die Faelle der Gegenprobe bleiben privat (Stufe 6c); draussen die erfundenen, nur als Buehne fuer Teil B
    faelle = [drei_fahrten(), zwoelf_stunden()]
else:
    faelle = json.load(gzip.open(os.path.join(HIER, "fahrtenbuch_faelle", "gegenprobe_2026-12-01.json.gz"), "rt", encoding="utf-8"))
sechs = [f for f in faelle if set(f["szenario"].get("aus", ())) == set(AUS5)
         and not any(x[1] == "automation" for x in f["szenario"]["schritte"])]
nur = os.environ.get("UF_NUR")
if not _pfad.OEFFENTLICH:  # Teil A vergleicht mit HA: nur mit den Faellen der Gegenprobe (privat)
    falsch, ende_falsch, speicher_falsch, fremd, gefeuert = [], [], [], [], []
    osm_falsch, ungerundet, spur_falsch, probleme = [], [], [], []
    zahlen_falsch, saat_falsch, helfer_beruehrt = [], [], []  # seit Stufe 5c2a
    zaehler = {"aufrufe": 0, "kalender": 0, "zahl": 0, "osm": 0, "spur": 0, "neustarts": 0, "merk": 0, "von_speicher": 0}
    beginn = time.time()
    for f in sechs:
        s, ha = f["szenario"], f["ha"]
        if nur and nur not in s["name"]:
            continue
        d = Treiber(s, ha).laufen()  # seit Stufe 5c2b mit dem eigenen Speicher aus dem Fall (vorrat; bis dahin ohne, aus den Helfern)
        soll = soll_aus(ha)
        abw = FL.vergleichen(d.protokoll(), soll)
        zaehler["aufrufe"] += len(soll["aufrufe"])
        zaehler["kalender"] += sum(1 for a in soll["aufrufe"] if a[1] == "kalender")
        zaehler["zahl"] += sum(1 for a in soll["aufrufe"] if a[1] == "zahl")
        zaehler["merk"] += len(soll["merk"])
        zaehler["neustarts"] += len(d.alle) - 1
        zaehler["von_speicher"] += sum(1 for e in d.alle[1:] if e.merkzettel_von == "speicher")
        if abw:
            falsch.append(f"{s['name']}: {len(abw)} {abw[:2]}")
        soll_ende = ende_soll(s, ha)
        e = d.alle[-1]
        ist_ende = {r: getattr(e.z, r) for r in MERK_ROLLEN}
        if ist_ende != soll_ende:
            ende_falsch.append(f"{s['name']}: {[r for r in MERK_ROLLEN if ist_ende[r] != soll_ende[r]]}")
        gesp = A.SPEICHER.get(SPEICHER) or {}
        if not (gesp.get("uebernommen") is True and gesp.get("merkzettel") == {r: soll_ende[r] for r in FUENF_MERK}):
            speicher_falsch.append(s["name"])
        if d.fremd or [a for a in d.hass.services.aufrufe if a[0][0] not in ("calendar", "persistent_notification")]:
            fremd.append(f"{s['name']}: {d.fremd[:2]}")
        # seit Stufe 5c2a: der Parkplatz am Ende wie HAs Helfer, im eigenen Speicher; der Versatz wie am Anfang (ohne Abgleich, wie HA);
        # seit 5c2b jeder Start aus dem Speicher (bis dahin der erste einmal aus den Helfern); die alten Helfer bleiben, wie sie waren
        soll_zahlen = {r: str(float(s.get("zahlen", {}).get(r, "0.0"))) for r in ZAHL_ID}
        for _t, r, w in ha["merk"]:
            if r in soll_zahlen:
                soll_zahlen[r] = w
        versatz_anfang = str(float(s["zustaende"][VERSATZ_ID][0]))
        if not (gesp.get("zahlen") == soll_zahlen == {r: getattr(e.z, r) for r in ZAHL_ID}
                and (gesp.get("km_versatz") or {}).get("wert") == versatz_anfang == e.versatz):
            zahlen_falsch.append(f"{s['name']}: {gesp.get('zahlen') == soll_zahlen} {(gesp.get('km_versatz') or {}).get('wert')}")
        # seit Stufe 5c2b jeder Start aus dem Speicher, auch der erste (bis dahin der erste einmal aus den Helfern: zahlen_von "helfer")
        if any(x.zahlen_von != {"breite": "speicher", "laenge": "speicher", "km_versatz": "speicher"} or x.merkzettel_von != "speicher"
               for x in d.alle):
            saat_falsch.append(f"{s['name']}: {[(x.merkzettel_von, x.zahlen_von) for x in d.alle][:3]}")
        if any(d.hass.states.get(eid).state != str(float(s.get("zahlen", {}).get(r, "0.0"))) for r, eid in ZAHL_ID.items()) \
                or float(d.hass.states.get(VERSATZ_ID).state) != float(s["zustaende"][VERSATZ_ID][0]):
            helfer_beruehrt.append(s["name"])
        if d.hass.bus.gefeuert:
            gefeuert.append(f"{s['name']}: {d.hass.bus.gefeuert[:2]}")
        # HAs Skript fragt Nominatim nur mit einer Position (nicht 0,0, in den Grenzen), auf 4 Stellen gerundet (osm_adresse.py); dazu
        # fragt das Skript zum Teilen je Grenze (nicht in HAs Protokoll: dafuer der Lauf des Kerns)
        ha_osm = [F.osm_position(a[3]["lat"], a[3]["lon"]) for a in ha["aufrufe"] if a[1] == "skript" and a[2] == "osm"]
        ha_osm = [p for p in ha_osm if p is not None]
        kf = kern_fragen(s)
        zaehler["osm"] += len(kf["osm"])
        ist_osm = [(lat, lon) for _t, lat, lon in d.osm_fragen]
        if ist_osm != kf["osm"] or not teilfolge(ha_osm, ist_osm) or len(d.osm_geholt) != len(ist_osm):
            osm_falsch.append(f"{s['name']}: FOXhome {len(ist_osm)}/{len(d.osm_geholt)}, Kern {len(kf['osm'])}, HAs Skript {len(ha_osm)}")
        if any(round(lat, 4) != lat or round(lon, 4) != lon for _t, lat, lon in d.osm_fragen):
            ungerundet.append(s["name"])
        zaehler["spur"] += kf["spur"]
        if d.summe("spur_fragen") != kf["spur"] or any(x.spur.geladen is not True for x in d.alle):
            spur_falsch.append(f"{s['name']}: {d.summe('spur_fragen')}/{kf['spur']} {[x.spur.geladen for x in d.alle]}")
        if any(x.probleme() or x.ausserhalb or x.fehler for x in d.alle) or d.aufgabe_fehler:
            probleme.append(f"{s['name']}: {[(x.probleme(), x.ausserhalb, x.fehler) for x in d.alle]} {d.aufgabe_fehler[:2]}")
    dauer = time.time() - beginn
    anzahl = sum(1 for f in sechs if not nur or nur in f["szenario"]["name"])
    check(f"UF00 {anzahl} Faelle der Gegenprobe mit genau den 6 Automationen ({zaehler['aufrufe']} Termine und Parkplaetze von HA, "
          f"{zaehler['neustarts']} Neustarts) durch FOXhome uebernommen: Termine, Meldungen und Parkplatz wie HA (Zeit auf 10 ms, Inhalt "
          "genau), dieselben Wechsel der Merkzettel und Helfer", not falsch, f"{len(falsch)}: " + " || ".join(falsch[:3]))
    check("UF01 am Ende stehen die Merkzettel wie HAs Helfer (App wach leer wie in HA), und der eigene Speicher haelt die 5 (uebernommen)",
          not ende_falsch and not speicher_falsch, str((ende_falsch[:3], speicher_falsch[:3])))
    check("UF01b seit Stufe 5c2a: am Ende steht der Parkplatz im eigenen Speicher wie in HAs Helfern, der Versatz wie am Anfang (ohne "
          "Abgleich, wie HA); seit 5c2b jeder Start aus dem Speicher, auch der erste (bis dahin der erste einmal aus den drei Helfern); "
          "die alten Helfer bleiben, wie sie waren", not zahlen_falsch and not saat_falsch and not helfer_beruehrt,
          str((zahlen_falsch[:3], saat_falsch[:3], helfer_beruehrt[:3])))
    check("UF02 kein Ereignis gefeuert (auch nicht Eintrag oder Ladestand nachtragen), kein Skript, kein anderer Dienst: nur Kalender und "
          "Meldung (bis Stufe 5c2a auch der Parkplatz an HAs Helfern)", not gefeuert and not fremd, str((gefeuert[:2], fremd[:2])))
    check("UF03 OpenStreetMap: je Abstellen und je Grenze einer geteilten Fahrt genau eine Anfrage (wie der Kern fragt; jede Frage von HAs "
          "Skript dabei, in Reihenfolge), mit der Position auf 4 Stellen gerundet; ohne Position keine", not osm_falsch and not ungerundet,
          str((osm_falsch[:3], ungerundet[:3])))
    check("UF04 die Spur (Teilen, Standzeit) beantwortet FOXhome selbst, so oft der Kern fragt; nach jedem Start aus dem Recorder",
          not spur_falsch, "; ".join(spur_falsch[:3]))
    check("UF05 dabei kein Problem: nichts blockiert, nichts ausgelassen, keine Ausnahme (auch nicht in einer Aufgabe), kein Parkplatz "
          "ausserhalb", not probleme,
          "; ".join(probleme[:3]))
    if not nur:
        # 03.12.2026: 65 Faelle (30 mit Neustart, 35 Neustarts); HA rief 151 Termine und 196 Parkplaetze, 884 Wechsel der Helfer; 50
        # Anfragen an Nominatim (mit denen im Skript zum Teilen), 156 Fragen nach der Spur
        check("UF06 die Faelle tragen: Termine, Parkplaetze, OpenStreetMap, Spur und Neustarts in Menge; nach jedem Neustart beginnt "
              "FOXhome mit seinem Speicher", anzahl == 65 and zaehler["kalender"] >= 150 and zaehler["zahl"] >= 190 and zaehler["osm"] >= 45
              and zaehler["spur"] >= 150 and zaehler["merk"] >= 850 and zaehler["neustarts"] >= 35
              and zaehler["von_speicher"] == zaehler["neustarts"], (anzahl, zaehler))
    print(f"(Teil A: {anzahl} Faelle in {dauer:.0f} s; {zaehler})")


# --------------------------------------------------------------------------------------------------------------
# Teil B
# --------------------------------------------------------------------------------------------------------------
def fall(name):
    return next(f for f in faelle if f["szenario"]["name"] == name)


def osm_gefragt(ha):
    """Die Zeiten, zu denen HAs Skript Nominatim fragte (mit Position)."""
    return [a[0] for a in ha["aufrufe"] if a[1] == "skript" and a[2] == "osm" and F.osm_position(a[3]["lat"], a[3]["lon"]) is not None]


def mit_termin():
    """Der erste Fall mit genau den 6, ohne Neustart, mit Termin und einer Frage an Nominatim."""
    for f in sechs:
        a = f["ha"]["aufrufe"]
        if (not any(x[1] == "neustart" for x in f["szenario"]["schritte"]) and any(x[1] == "kalender" for x in a)
                and osm_gefragt(f["ha"])):
            return f
    raise AssertionError("kein Fall mit Termin")


def warnungen(text):
    return [m for n, m in LOG if text in m]


# UF10-UF19: seit Stufe 2d der Gliederung (09.12.2026, Schritt 3) ohne Riegel. Bis dahin schrieb FOXhome nichts und fragte OpenStreetMap
# nicht, solange eine der 6 Automationen nicht aus war (nie zwei Schreiber; gezaehlt als blockiert, einmal gewarnt)
f_t = mit_termin()
s_t, ha_t = f_t["szenario"], f_t["ha"]
erster_termin = min(a[0] for a in ha_t["aufrufe"] if a[1] == "kalender")
for i, eid in enumerate(SECHS_IDS):
    d = Treiber(s_t, ha_t, an=(eid,)).laufen()
    e = d.alle[-1]
    if i == 0:
        d0, e0 = d, e
    ok = (not FL.vergleichen(d.protokoll(), soll_aus(ha_t)) and d.osm_fragen and e.probleme() == 0 and d.merk
          and warnungen("nicht aus") == [])
    if not ok:
        break
check("UF10 seit Stufe 2d: laeuft eine der 6 Automationen (jede einzeln probiert), schreibt FOXhome trotzdem wie HA (Termine, "
      "Parkplaetze) und fragt OpenStreetMap; kein Problem, keine Warnung",
      ok, (eid, FL.vergleichen(d.protokoll(), soll_aus(ha_t))[:2], len(d.osm_fragen), e.probleme(), LOG[:3]))
check("UF11 seit Stufe 2d: die Frage an OpenStreetMap geht auch mit einer an hinaus, die eigene Anzeige (bis Stufe 2d, Schritt 8 am "
      "Sensor des Schattens) kennt kein blockiert mehr (weder Zaehler noch von welcher noch als Ergebnis)",
      e0.osm["anfragen"] >= 1 and "blockiert" not in e0.anzeige() and "blockiert_von" not in e0.anzeige()
      and not any(x["ergebnis"] == "blockiert" for x in e0.anzeige()["letzte"]) and not hasattr(e0, "blockiert"),
      (e0.osm, e0.anzeige()))
d = Treiber(s_t, ha_t, fehlt=(SECHS_IDS[3],)).laufen()
d_nv = Treiber(s_t, ha_t, an=(SECHS_IDS[2],), zustand_an="unavailable").laufen()
check("UF12 seit Stufe 2d: fehlt eine der 6 in HA (die Registry kennt sie noch) oder ist sie nicht verfuegbar, schreibt FOXhome wie HA",
      not FL.vergleichen(d.protokoll(), soll_aus(ha_t)) and not FL.vergleichen(d_nv.protokoll(), soll_aus(ha_t)),
      (FL.vergleichen(d.protokoll(), soll_aus(ha_t))[:2], FL.vergleichen(d_nv.protokoll(), soll_aus(ha_t))[:2]))
d = Treiber(s_t, ha_t, fehlt=(SECHS_IDS[3],), geloescht=True).laufen()
d_frei = Treiber(s_t, ha_t).laufen()
check("UF12b ist sie geloescht (kein Eintrag in der Registry), schreibt FOXhome wie mit allen aus (seit 08.12.2026 bei laufendem HA, "
      "seit Stufe 2d immer)", d.aufrufe and len(d.aufrufe) == len(d_frei.aufrufe), (len(d.aufrufe), len(d_frei.aufrufe)))
d = Treiber(s_t, ha_t, an=tuple(FUENF_IDS)).laufen()
check("UF13 die 5 abgeschalteten (sie ziehen nicht um, Muster26 03.12.; nie im Riegel): laufen sie, schreibt FOXhome wie HA",
      not FL.vergleichen(d.protokoll(), soll_aus(ha_t)) and d.alle[-1].probleme() == 0, d.alle[-1].probleme())
d = Treiber(s_t, ha_t, ohne_kalender=True).laufen()
e = d.alle[-1]
check("UF15 fehlt der Kalender in HA, laesst der Ausfuehrer den Termin aus: gezaehlt (nicht gerufen) als Problem, der Parkplatz geht",
      e.nicht_gerufen >= 1 and e.probleme() == e.nicht_gerufen and not [a for a in d.hass.services.aufrufe if a[0][0] == "calendar"]
      and [a for a in d.aufrufe if a[1] == "zahl"], (e.nicht_gerufen, e.probleme()))
# an bis nach dem ersten Termin, dann aus, vor dem letzten wieder an: seit Stufe 2d schreibt FOXhome durchgehend (bis dahin blockiert
# und gewarnt, solange sie an war)


def luecken(ha):
    t = sorted(a[0] for a in ha["aufrufe"] if a[1] == "kalender")
    return [(a + b) / 2 for a, b in zip(t, t[1:]) if b - a > 600]


f_2 = next(f for f in sechs if not any(x[1] == "neustart" for x in f["szenario"]["schritte"]) and len(luecken(f["ha"])) >= 2)
s_2, ha_2 = f_2["szenario"], f_2["ha"]
t_aus, t_an = luecken(ha_2)[0], luecken(ha_2)[-1]
d = Treiber(s_2, ha_2, an=(SECHS_IDS[1],))
d.laufen(bis=t_aus)
termine_vorher = len([a for a in d.aufrufe if a[1] == "kalender"])
d.setzen(SECHS_IDS[1], "off", {}, t_aus + 1)
d.laufen(bis=t_an)
frei_termine = len([a for a in d.aufrufe if a[1] == "kalender"])
d.setzen(SECHS_IDS[1], "on", {}, t_an + 1)
d.laufen()
ha_termine = len([a for a in ha_2["aufrufe"] if a[1] == "kalender"])
check("UF14 seit Stufe 2d: an, aus und wieder an aendert nichts: FOXhome schreibt jeden Termin wie HA (vor, zwischen und nach den "
      "Wechseln), nie eine Warnung",
      termine_vorher >= 1 and frei_termine > termine_vorher and len([a for a in d.aufrufe if a[1] == "kalender"]) == ha_termine
      > frei_termine and warnungen("nicht aus") == [],
      (termine_vorher, frei_termine, len([a for a in d.aufrufe if a[1] == "kalender"]), ha_termine, warnungen("nicht aus")))

# UF20-UF29 Schalter aus nach einer Uebernahme. Bis Stufe 2d der Gliederung (Schritt 5, 09.12.2026) gingen die 5 Merkzettel dann einmal
# an HAs Helfer zurueck; seitdem schreibt FOXhome nichts, der eigene Speicher bleibt, und eingeschaltet macht 4a mit ihm weiter.
# Seit Schritt 8 (10.12.2026) gibt es ausgeschaltet kein Fahrtenbuch in FOXhome; UF20 bis UF22 und UF24 (der Schatten allein: kein
# Aufruf, mit HAs Helfern, der Speicher unberuehrt, auch mit einer der 6 an und ohne fruehere Uebernahme) sind weg, ueber die
# Einrichtung pruefen das UF40 und UF48. UF23 nimmt seitdem das eigene Fahrtenbuch allein. Seit Teil 8d-C schaltet ein gespeichertes
# false nichts mehr ab (UF40, UF48).
MERK_TEXTE = {"laufend": '{"b":"2026-11-27T08:00:00+01:00","s0":70.0}', "wartet": '{"b":"x","e":"y"}', "wartet2": "",
              "parkplatz": '{"lat":53.51,"lon":-24.52}', "standzeit": '{"seit":"2026-11-27T07:00:00+01:00"}'}


def schalter_aus_welt(an=(), speicher=True):
    aufraeumen({SPEICHER: {"uebernommen": True, "seit": "2026-12-03T10:00:00+00:00", "merkzettel": dict(MERK_TEXTE)}} if speicher
               else None)
    hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_uf_rueck_"))
    for eid in FL.AUTOMATIONEN:
        hass.states.werte[eid] = A.Zustand("on" if eid in an else "off", geaendert=1.0)
    for eid in FL.MERK:
        hass.states.werte[eid] = A.Zustand("alt", geaendert=1.0)
    for eid in FL.ZAHLEN:
        hass.states.werte[eid] = A.Zustand("0.0", geaendert=1.0)
    hass.states.werte[KALENDER] = A.Zustand("off", geaendert=1.0)
    return hass


def eigen_start(hass):
    fb = FE.EigenesFahrtenbuch(hass, U.Ausfuehrer(hass))
    asyncio.run(fb.vorbereiten())
    ab = fb.anmelden()
    for f in list(A.STARTS):
        f(hass)
    return fb, ab


def gesetzt(hass):
    return [(a[0][0], a[0][1], a[0][2].get("entity_id"), a[0][2].get("value")) for a in hass.services.aufrufe]


hass = schalter_aus_welt()
fb, ab = eigen_start(hass)
check("UF23 wieder eingeschaltet: das Fahrtenbuch macht mit seinem Speicher weiter (die 5 Merkzettel von dort, nicht aus HAs Helfern)",
      fb.merkzettel_von == "speicher" and all(getattr(fb.z, r) == MERK_TEXTE[r] for r in FUENF_MERK)
      and not [g for g in gesetzt(hass) if g[2] in MERK_ID.values()], (fb.merkzettel_von, gesetzt(hass)))
for f in ab:
    f()

# UF30-UF39 OpenStreetMap
ANFRAGEN = []


class _Antwort(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def urlopen_probe(antwort):
    def urlopen(req, timeout=None):
        ANFRAGEN.append((req.full_url, dict(req.header_items()), timeout, req.get_method(), req.data))
        if isinstance(antwort, Exception):
            raise antwort
        return _Antwort(antwort)
    return urlopen


def holen(antwort):
    echt_urlopen = urllib.request.urlopen
    urllib.request.urlopen = urlopen_probe(antwort)
    try:
        return FE.osm_holen(12.3456, 65.4321)  # riegel: erlaubt (erfunden, ein Punkt im Meer)
    except Exception as fehler:  # noqa: BLE001 - die Pruefung faellt sauber
        return {"geworfen": type(fehler).__name__}
    finally:
        urllib.request.urlopen = echt_urlopen


r_ok = holen(json.dumps({"address": {"road": "Musterweg"}}).encode())
r_zeit = holen(TimeoutError("Probe"))
r_netz = holen(urllib.error.URLError("Probe"))
r_kaputt = holen(b"kein json")
url, kopf, frist, methode, nutzlast = ANFRAGEN[0]
teile = urllib.parse.urlsplit(url)
q = urllib.parse.parse_qs(teile.query)
check("UF30 die Anfrage wie osm_adresse.py: Nominatim reverse, GET ohne Inhalt, Parameter genau format, lat, lon, zoom, addressdetails, "
      "accept-language; Frist 15 s",
      (teile.scheme, teile.netloc, teile.path) == ("https", "nominatim.openstreetmap.org", "/reverse") and methode == "GET"
      and nutzlast is None and q == {"format": ["jsonv2"], "lat": ["12.3456"], "lon": ["65.4321"], "zoom": ["18"], "addressdetails": ["1"],
                                     "accept-language": ["de"]} and frist == 15.0, (url, frist))
ua = kopf.get("User-agent", "")
check("UF31 nichts Persoenliches: als Kopf nur ein eigener, allgemeiner User-Agent (FOXhome-Fahrtenbuch), ohne Kontaktdaten, keine "
      "E-Mail, kein Name in der Anfrage", list(kopf) == ["User-agent"] and ua == "FOXhome-Fahrtenbuch" and "@" not in url + ua
      and "mail" not in (url + ua).lower() and "http" not in ua.lower(), (kopf, url))
check("UF32 Antwort als Objekt; Zeitueberschreitung, Netzfehler und kaputtes JSON enden als Fehler mit dem Typ (wie das Skript: ohne Ort)",
      r_ok == {"address": {"road": "Musterweg"}} and r_zeit == {"fehler": "TimeoutError"} and r_netz == {"fehler": "URLError"}
      and r_kaputt.get("fehler") in ("JSONDecodeError", "ValueError"), (r_ok, r_zeit, r_netz, r_kaputt))
# Antwort ohne Objekt (Liste), Ausnahme in der Anfrage: der Kern bekommt einen Fehler, keine Ausnahme
for antwort, name in (([], "Liste"), (RuntimeError("Probe"), "Ausnahme")):
    def osm_falsch(lat, lon, antwort=antwort):
        if isinstance(antwort, Exception):
            raise antwort
        return antwort
    d = Treiber(s_t, ha_t, osm=osm_falsch).laufen()
    e = d.alle[-1]
    ergebnis = (e.osm["fehler"], e.osm["anfragen"], e.ausnahmen + len(d.aufgabe_fehler), len([a for a in d.aufrufe if a[1] == "kalender"]))
    if name == "Liste":
        e_liste = ergebnis
    else:
        e_aus = ergebnis
check("UF33 antwortet OpenStreetMap ohne Objekt oder wirft die Anfrage, nimmt der Kern den Rueckfall ohne Ort: der Termin kommt trotzdem, "
      "keine Ausnahme", e_liste[0] == e_liste[1] >= 1 and e_liste[2] == 0 and e_liste[3] >= 1
      and e_aus[0] == e_aus[1] >= 1 and e_aus[2] == 0 and e_aus[3] >= 1, (e_liste, e_aus))
d = Treiber(s_t, ha_t).laufen()
e = d.alle[-1]
positionen = {f"{lat:.4f}" for _t, lat, _lon in d.osm_fragen} | {f"{lon:.4f}" for _t, _lat, lon in d.osm_fragen}
sichtbar = json.dumps(e.anzeige(), ensure_ascii=False) + json.dumps(LOG, ensure_ascii=False)
check("UF34 Position und Ort stehen weder in der Anzeige (bis Stufe 2d, Schritt 8 am Sensor des Schattens) noch im Protokoll; die "
      "Positionen sind erfunden und "
      "gerundet", positionen and not any(p in sichtbar for p in positionen) and "Lindenweg" not in sichtbar
      and all(round(lat, 4) == lat for _t, lat, _lon in d.osm_fragen), positionen)
check("UF35 die Faelle (draussen die erfundenen) haben Positionen mit mehr als 4 Stellen (sonst sagten UF03 und UF34 zum Runden nichts)",
      any(round(x[4]["latitude"], 4) != x[4]["latitude"] for f in sechs for x in f["szenario"]["schritte"]
          if x[1] == "zustand" and x[2] == FL.TRACKER_ID and isinstance(x[4].get("latitude"), float)))

# UF40-UF49 die Einrichtung (bis Teil 8d-C: aus und an), Sensoren
GRUND = {SCH: "70.0", ANK: "70.0", VERS: "2.0", FL.TRACKER_ID: "home"}


def einrichten(optionen, laeuft=False, speicher=None, helfer=None):
    """helfer: seit Stufe 5c2b {Entitaet: Zustand} alte Helfer des Autos mit einem Stand (FOXhome liest sie nicht mehr)."""
    aufraeumen(speicher)
    hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_uf_int_"))
    if laeuft:
        hass.state = "running"
    for eid in FL.AUTOMATIONEN:
        hass.states.werte[eid] = A.Zustand("off", geaendert=1.0)
    for eid in FL.MERK:
        hass.states.werte[eid] = A.Zustand("", geaendert=1.0)
    for eid in FL.ZAHLEN:
        hass.states.werte[eid] = A.Zustand("0.0", geaendert=1.0)
    hass.states.werte[KALENDER] = A.Zustand("off", geaendert=1.0)
    for eid, zustand in GRUND.items():
        hass.states.werte[eid] = A.Zustand(zustand, {"ignition": False} if eid == FL.TRACKER_ID else {}, geaendert=1.0)
    for eid, zustand in (helfer or {}).items():
        hass.states.werte[eid] = A.Zustand(zustand, geaendert=1.0)
    eintrag = A.Eintrag(options={**A.ALTE_SCHALTER, **(optionen or {})})  # ohne Angabe die vier alten Schalter aus (A.ALTE_SCHALTER)
    asyncio.run(paket.async_setup_entry(hass, eintrag))
    for x in hass.entitaeten:
        asyncio.run(x.async_added_to_hass())
    return hass, eintrag, eintrag.runtime_data


def fb_dienste(hass):
    return [a[0] for a in hass.services.aufrufe if a[0][0] in ("calendar", "input_text") or (a[0][0] == "input_number" and
            str(a[0][2].get("entity_id", "")).startswith("input_number.muster20_parkplatz")) or (a[0][0] == "persistent_notification"
            and a[0][2].get("notification_id") == MELDUNG)]


hass, eintrag, system = einrichten({})
for f in list(A.STARTS):
    f(hass)
t_jetzt = time.time()
for eid, z in ((FL.TRACKER_ID, "not_home"), ("binary_sensor.muster20_tracker_bewegung", "on")):
    A.wechsel(hass, eid, A.Zustand(z, {"ignition": True} if eid == FL.TRACKER_ID else {}, geaendert=t_jetzt), t_jetzt)
check("UF40 ein gespeichertes false (A.ALTE_SCHALTER) schaltet seit Teil 8d-C nichts mehr ab: das eigene Fahrtenbuch, bereit, mit genau einer "
      "Entitaet sensor.foxcar_fahrt, dem eigenen Speicher (uebernommen) und dem Hoerer auf das Anhalten von HA; kein Aufruf ohne Anlass "
      "(bis dahin kein Fahrtenbuch, keine Entitaet, kein Speicher, kein Hoerer; bis Stufe 2d, Schritt 8 verglich dann der Schatten mit HA)",
      isinstance(system.fahrtenbuch, FE.EigenesFahrtenbuch) and system.fahrtenbuch.bereit
      and [x.entity_id for x in hass.entitaeten if isinstance(x, SEN.FoxcarFahrt)] == ["sensor.foxcar_fahrt"] and fb_dienste(hass) == []
      and (A.SPEICHER.get(SPEICHER) or {}).get("uebernommen") is True
      and [h[0] for h in hass.bus.hoerer if isinstance(getattr(h[1], "__self__", None), FE.EigenesFahrtenbuch)] == ["homeassistant_stop"],
      (fb_dienste(hass), list(A.SPEICHER)))
hass, eintrag, system = einrichten({"uebernahme_foxcar": True})
eigen = system.fahrtenbuch
fahrt = [x for x in hass.entitaeten if isinstance(x, SEN.FoxcarFahrt)]
fx = fahrt[0] if fahrt else None
check("UF41 mit dem Schalter an (wie auf der Anlage): das eigene Fahrtenbuch und genau eine Entitaet FOXcar Fahrt (feste unique_id, "
      "fragt HA nicht ab, die 5 Merkzettel nicht im Recorder); vor dem Start ohne Wert",
      eigen is not None and len(fahrt) == 1 and fx._attr_unique_id == "eintrag1_foxcar_fahrt" and A.name_in_ha(fx) == "FOXcar Fahrt"
      and fx.should_poll is False and set(FUENF_MERK) <= set(fx._unrecorded_attributes) and fx.native_value is None
      and fx.extra_state_attributes == {}, (len(fahrt), getattr(fx, "_unrecorded_attributes", None)))
for f in list(A.STARTS):
    f(hass)
geschrieben_start = getattr(fx, "geschrieben", 0)
werte_start = (fx.native_value, fx.extra_state_attributes)
eigen._werte_melden()
check("UF42 nach dem Start: steht, die Merkzettel als Attribute (leer: None; seit 16.12.2026 dazu km_faktor, ohne Punkte None); noch "
      "einmal gemeldet ohne Aenderung schreibt nicht (H18); ohne Speicher seit Stufe 5c2b mit der Vorgabe (bis dahin aus HAs Helfern, "
      "hier ebenso leer)",
      werte_start == ("steht", {**{r: None for r in FUENF_MERK}, "km_faktor": None}) and geschrieben_start >= 1
      and getattr(fx, "geschrieben", 0) == geschrieben_start and eigen.merkzettel_von == "vorgabe" and eigen.anfang == "start",
      (werte_start, geschrieben_start, getattr(fx, "geschrieben", 0)))
eigen.z = replace(eigen.z, laufend='{"b":"2026-12-03T08:00:00+01:00","s0":70.0}')
eigen._werte_melden()
w_faehrt = (fx.native_value, fx.extra_state_attributes["laufend"], getattr(fx, "geschrieben", 0))
eigen.z = replace(eigen.z, laufend="", wartet='{"b":"x"}')
eigen._werte_melden()
w_wartet = (fx.native_value, getattr(fx, "geschrieben", 0))
eigen.z = replace(eigen.z, wartet="", wartet2='{"b":"y"}')
eigen._werte_melden()
w_wartet2 = fx.native_value
eigen.z = replace(eigen.z, wartet2="")
eigen._werte_melden()
check("UF43 FOXcar Fahrt: faehrt (laufende Fahrt), wartet auf km (einer der zwei Wartezettel), sonst steht; jede Aenderung einmal "
      "geschrieben", w_faehrt[0] == "fährt" and w_faehrt[1] == {"b": "2026-12-03T08:00:00+01:00", "s0": 70.0}
      and w_faehrt[2] == geschrieben_start + 1 and w_wartet == ("wartet auf km", geschrieben_start + 2) and w_wartet2 == "wartet auf km"
      and fx.native_value == "steht", (w_faehrt, w_wartet, w_wartet2, fx.native_value))
g99 = getattr(fx, "geschrieben", 0)
eigen.km_punkte = [[1.0, 5620.0, 5602.463], [2.0, 5723.0, 5702.463]]
eigen._werte_melden()
w99 = (fx.extra_state_attributes.get("km_faktor"), getattr(fx, "geschrieben", 0) - g99, "km_faktor" in fx._unrecorded_attributes)
eigen._werte_melden()
w99_noch = getattr(fx, "geschrieben", 0) - g99
eigen.km_punkte = []
eigen._werte_melden()
check("UF99 seit 16.12.2026 nennt FOXcar Fahrt den Faktor der Strecke (km_faktor, im Recorder): ein neuer Faktor allein schreibt einmal "
      "(die Karte rechnet damit die Strecke einer wartenden Fahrt), derselbe noch einmal nicht; ohne Punkte wieder None",
      w99 == (1.03, 1, False) and w99_noch == 1 and fx.extra_state_attributes.get("km_faktor") is None
      and getattr(fx, "geschrieben", 0) - g99 == 2, (w99, w99_noch, fx.extra_state_attributes.get("km_faktor")))
# UF44 (der Sensor des Schattens zeigt uebernommen und das eigene Fahrtenbuch) und UF45b (er zeigt ein Problem und meldet sich) bis
# Stufe 2d, Schritt 8 (10.12.2026); UF45 prueft seitdem am eigenen Fahrtenbuch
hass.states.werte[SECHS_IDS[0]] = A.Zustand("on", geaendert=2.0)
check("UF45 seit Stufe 2d: ist eine der 6 an, ist das kein Problem mehr (bis dahin blockierte jeder Aufruf; bis Schritt 8 am Sensor des "
      "Schattens)", not hasattr(eigen, "_frei") and eigen.probleme() == 0 and eigen.bereit, (eigen.probleme(), eigen.bereit))
hass.states.werte[SECHS_IDS[0]] = A.Zustand("off", geaendert=3.0)
de = json.load(open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations", "de.json"), encoding="utf-8"))
en = json.load(open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations", "en.json"), encoding="utf-8"))
texte_de = json.dumps(de, ensure_ascii=False)
texte_en = json.dumps(en, ensure_ascii=False)
# 04.12.2026, Teil 3 (3a): seitdem nennt er auch 3a ("Bausteine 1, 2, 3a, 4a und 4b")
# 09.12.2026, Stufe 2d der Gliederung: den Schalter gibt es im Dialog nicht mehr, FOXcar (mit 4a) gilt ohne Angabe als uebernommen; die
# Beschreibung des Dialogs nennt das Fahrtenbuch. 10.12.2026, Teil 8d-C: auch uebernahme.foxcar_uebernommen ist weg (4a gibt es immer)
check("UF46 seit Stufe 2d: kein Schalter fuer FOXcar mehr in den Texten, seit Teil 8d-C auch keine Abfrage mehr (4a gibt es immer), die "
      "Beschreibung des Dialogs nennt das Fahrtenbuch (deutsch und englisch)",
      "uebernahme_foxcar" not in texte_de and "uebernahme_foxcar" not in texte_en and not hasattr(U, "foxcar_uebernommen")
      and "Fahrtenbuch" in de["options"]["step"]["init"]["description"] and "trip log" in en["options"]["step"]["init"]["description"])

# UF50-UF59 Quellenweiche und Spur
check("UF50 die Quellenweiche: 4a liest Ladestand, Versatz, Anker und Anker-Zeit bei Baustein 1 im Prozess, Baustein 1 die laufende "
      "Fahrt bei 4a; seit Stufe 5c1 den Akku (netto) bei den Einstellungen des Autos (5c)",
      eigen.gebunden == {"schaetzung": ("1", "geschaetzt"), "anzeige_versatz": ("1", "versatz"), "anker": ("1", "anker"),
                         "anker_zeit": ("1", "anker_zeit"), "akku": ("5c", "akku_netto")}
      and system.schatten.gebunden.get("fahrt") == ("4a", "laufend"), (eigen.gebunden, system.schatten.gebunden))
hoert = set()
for ids, aktion in A.ZUSTANDSHOERER:
    if getattr(aktion, "__self__", None) is eigen:
        hoert |= set(ids)
hoert_1 = set()
for ids, aktion in A.ZUSTANDSHOERER:
    if getattr(aktion, "__self__", None) is system.schatten and getattr(aktion, "__name__", "") == "_quelle":
        hoert_1 |= set(ids)
# seit Stufe 5c2b: die alten Helfer des Autos, die 4a bis dahin las oder hoerte (Merkzettel, Parkplatz, Versatz des Trackers, Anker,
# Anker-Zeit, Versatz der Anzeige, Akku)
ALTE_HELFER = set(MERK_ID.values()) | set(ZAHL_ID.values()) | {VERSATZ_ID, ANK, AZ, VERS, AKKU_ID}
# seit Stufe 5c2b kennt Baustein 1 HAs Merkzettel der Fahrt nicht mehr (die Rolle fahrt hat keine Entitaet, Eintrag 1.7): dass er fuer
# gebundene Rollen nicht auf HA hoert, zeigen seitdem die mit Entitaet (Box, Freigabe, Fenster der Vorklimatisierung)
quellen_1, gebunden_1 = system.schatten.stellen.quellen, system.schatten.gebunden
check("UF51 4a hoert fuer die gebundenen Rollen nicht auf HA (Anker und Versatz nicht; die alte Schaetzung und Ladeart nur fuer die "
      "Spur vor dem Beginn der FOXcar-Entitaeten), dafuer auf die FOXcar-Entitaeten (Spur); seit Stufe 5c2b auf keinen alten Helfer des "
      "Autos (bis dahin seit 5c2a auf Parkplatz und Versatz des Trackers, fuer die Spur auf die Anker-Zeit); Baustein 1 hoert nicht auf "
      "HAs Merkzettel der laufenden Fahrt und seit Stufe 5c2b auf keine gebundene Rolle (Box, Freigabe, Fenster der Vorklimatisierung), "
      "sonst auf jede seiner Quellen bei HA",
      not hoert & ALTE_HELFER and {SCH, LADEART, FX_LADESTAND, FX_LADEART, FL.TRACKER_ID} <= hoert
      and hoert_1 and MERK_ID["laufend"] not in hoert_1
      and {"box", "freigabe", "vorklima_fenster"} <= {r for r in gebunden_1 if quellen_1.get(r)}
      and hoert_1 == {e for r, e in quellen_1.items() if r not in gebunden_1 and e},
      (sorted(hoert & ALTE_HELFER), sorted(hoert), sorted(hoert_1), sorted(gebunden_1)))
erzeugt = []
echt_schritt_1 = system.schatten._schritt
# das Abo der Einrichtung ruft Baustein 1, der seinen Kern ruft: der Schritt zeigt, was ankommt
system.schatten._schritt = lambda ereignis, jetzt: (erzeugt.append((ereignis.art, ereignis.quelle, getattr(ereignis.neu, "zustand", None))),
                                                    echt_schritt_1(ereignis, jetzt))
eigen.z = replace(eigen.z, laufend='{"b":"2026-12-03T09:00:00+01:00","s0":71.0}')
eigen._liefern(time.time())
del system.schatten._schritt
fahrt_1 = system.schatten.quellen(time.time()).fahrt
check("UF52 Baustein 1 liest die laufende Fahrt im Prozess bei 4a: ein Wechsel kommt als Wechsel der Rolle fahrt in seinen Kern, mit dem "
      "Text wie in HAs Merkzettel (der in HA bleibt leer)", erzeugt == [("wechsel", "fahrt", '{"b":"2026-12-03T09:00:00+01:00","s0":71.0}')]
      and system.schatten.weiche.wert("4a", "laufend").zustand == eigen.z.laufend and getattr(fahrt_1, "zustand", None) == eigen.z.laufend
      and hass.states.get(MERK_ID["laufend"]).state == "", (erzeugt, fahrt_1))
ab_ = FE.spur_abschnitte(importlib.import_module("custom_components.foxhome.bestand").haushalt())
check("UF53 die Spur liest Schaetzung und Ladeart 'Sensor und Vorgaenger' (die FOXcar-Entitaet ab ihrem Beginn, davor die alte), die "
      "Anker-Zeit seit Stufe 5c2b nur an der FOXcar-Entitaet ab ihrem Beginn (bis dahin davor an der alten input_datetime, einem "
      "Helfer), Tracker, Zuendung, Bewegung und Box bei HA wie bisher",
      ab_["schaetzung"] == [(SCH, None, None, BEGINN), (FX_LADESTAND, None, BEGINN, None)]
      and ab_["ladeart"] == [(LADEART, None, None, BEGINN), (FX_LADEART, None, BEGINN, None)]
      and ab_["anker_zeit"] == [(FX_LADESTAND, "anker_zeit", BEGINN, None)]
      and all(ab_[r] == [(eid, None, None, None)] for r, eid in (("tracker", FL.TRACKER_ID), ("zuendung", FL.ZUENDUNG_ID),
                                                                   ("bewegung", "binary_sensor.muster20_tracker_bewegung"),
                                                                   ("box", "sensor.probe_charger_power_active_import"))), ab_)
sp = FE.Spur()
t0 = BEGINN + 100.0


def zst(zustand, attr, lc, lu):
    z = A.Zustand(zustand, attr, geaendert=lc)
    z.last_updated = dt(lu)
    z.last_reported = dt(lu)
    return z


sp.neu(SCH, zst("60.0", {}, BEGINN - 50, BEGINN - 50))  # alte Entitaet vor dem Beginn: zaehlt
sp.neu(SCH, zst("61.0", {}, t0 - 10, t0 - 10))  # alte Entitaet nach dem Beginn: zaehlt nicht mehr
# seit Stufe 5c2b zaehlt die alte input_datetime der Anker-Zeit auch vor dem Beginn nicht mehr (bis dahin wie die alte Schaetzung)
sp.neu(AZ, zst(FE._lokal(BEGINN - 40), {"timestamp": BEGINN - 40}, BEGINN - 40, BEGINN - 40))
sp.neu(FX_LADESTAND, zst("62.0", {"anker_zeit": S1.iso(t0)}, t0, t0))
sp.neu(FX_LADESTAND, zst("62.0", {"anker_zeit": S1.iso(t0 + 5)}, t0, t0 + 5))  # nur Attribute: keine Zeile der Schaetzung
sp.neu(FX_LADESTAND, zst("62.0", {"anker_zeit": S1.iso(t0 + 5), "versatz": "3.0"}, t0, t0 + 8))  # Anker-Zeit gleich: keine Zeile
sp.neu(FX_LADESTAND, zst("63.0", {"anker_zeit": S1.iso(t0 + 5)}, t0 + 20, t0 + 20))
sch_zeilen = sp.antwort("schaetzung", BEGINN - 100, t0 + 30)
az_zeilen = sp.antwort("anker_zeit", t0 - 1, t0 + 30)
az_alle = sp.antwort("anker_zeit", BEGINN - 100, t0 + 30)
check("UF54 Zeilen der Spur wie die alte Entitaet: vor dem Beginn die alte, danach die FOXcar-Entitaet; keine Zeile, in der sich nur "
      "Attribute aenderten; die Anker-Zeit als Zeile der alten input_datetime (Ortszeit, timestamp), nur wenn sie sich aendert, seit "
      "Stufe 5c2b nur aus der FOXcar-Entitaet (die alte input_datetime vor dem Beginn zaehlt nicht mehr)",
      [x[:2] for x in sch_zeilen] == [[BEGINN - 50, "60.0"], [t0, "62.0"], [t0 + 20, "63.0"]]
      and [(x[0], x[2]) for x in az_zeilen] == [(t0, {"timestamp": t0}), (t0 + 5, {"timestamp": t0 + 5})]
      and az_zeilen[0][1] == FE._lokal(t0) and [x[0] for x in az_alle] == [t0, t0 + 5], (sch_zeilen, az_zeilen, az_alle))
check("UF55 die Spur antwortet mit der letzten Zeile vor dem Fenster und allen darin, ueber beide Abschnitte",
      [x[0] for x in sp.antwort("schaetzung", t0 + 10, t0 + 30)] == [t0, t0 + 20]
      and [x[0] for x in sp.antwort("schaetzung", BEGINN, t0 + 30)] == [BEGINN - 50, t0, t0 + 20],
      sp.antwort("schaetzung", t0 + 10, t0 + 30))
# UF56 seit Stufe 2d, Schritt 8 (10.12.2026): was bis dahin nur test_schatten_fahrtenbuch am Spurbuch des Schattens pruefte (SF07),
# am eigenen Fahrtenbuch; ohne UF56 ueberlebten "Tracker nur 1 statt 3 Tage" und "Spur ohne Bordspannung"
TRK_ATTR = {"ignition": False, "odometer": 5070000, "latitude": 53.5, "longitude": -24.5, "io800": 12600, "speed": 0}
trk_zeile = FE.Spur()._zeile((FL.TRACKER_ID, None, None, None), zst("home", TRK_ATTR, t0, t0), None)
sp = FE.Spur()
jetzt_56 = BEGINN + 20 * 86400
for i in range(6):
    sp.neu(FL.TRACKER_ID, zst("not_home", dict(TRK_ATTR, odometer=1000 * i), jetzt_56 - (5 - i) * 86400, jetzt_56 - (5 - i) * 86400))
    sp.neu(FL.ZUENDUNG_ID, zst(str(i), {}, jetzt_56 - (13 - i) * 86400, jetzt_56 - (13 - i) * 86400))
sp.kuerzen(jetzt_56)
km_56 = [x[2].get("odometer") for x in sp.antwort("tracker", 0, jetzt_56)]
zuendung_56 = [x[1] for x in sp.antwort("zuendung", 0, jetzt_56)]
check("UF56 die Spur haelt vom Tracker nur, was die Skripte lesen (km, Position, Bordspannung), und kuerzt den Tracker nach 3 Tagen, "
      "alles andere nach 10,5 Tagen, je mit der letzten Zeile davor",
      trk_zeile[2] == {"odometer": 5070000, "latitude": 53.5, "longitude": -24.5, "io800": 12600}
      and km_56 == [1000, 2000, 3000, 4000, 5000] and zuendung_56 == ["2", "3", "4", "5"], (trk_zeile, km_56, zuendung_56))

# UF47/UF48 nach UF50-UF55: die lesen die Einrichtung aus UF41
UEBERNOMMEN = {SPEICHER: {"uebernommen": True, "seit": "2026-12-01T00:00:00+00:00", "merkzettel": dict(MERK_TEXTE)}}
hass, eintrag, system = einrichten({"uebernahme_foxcar": True}, speicher=UEBERNOMMEN)
for f in list(A.STARTS):
    f(hass)
fx2 = next(x for x in hass.entitaeten if isinstance(x, SEN.FoxcarFahrt))
fahrt_47 = system.schatten.quellen(time.time()).fahrt
check("UF47 eingerichtet nach einem Neustart: das Fahrtenbuch beginnt mit seinem Speicher (FOXcar Fahrt: faehrt), nicht mit HAs Helfern; "
      "Baustein 1 hat die laufende Fahrt von Anfang an", system.fahrtenbuch.merkzettel_von == "speicher"
      and system.fahrtenbuch.z.laufend == MERK_TEXTE["laufend"] and fx2.native_value == "fährt" and fb_dienste(hass) == []
      and getattr(fahrt_47, "zustand", None) == MERK_TEXTE["laufend"],
      (system.fahrtenbuch.merkzettel_von, fx2.native_value, fahrt_47))
eigen_47 = system.fahrtenbuch
eigen_47.z = replace(eigen_47.z, parkplatz='{"lat":0.0}')  # ein Stand, den nur das Entladen in den Speicher bringt
asyncio.run(paket.async_unload_entry(hass, eintrag))
check("UF49 Entladen der Integration: das Fahrtenbuch schreibt seinen letzten Stand in den Speicher und rechnet danach nicht mehr",
      eigen_47._entladen is True and A.SPEICHER[SPEICHER].get("merkzettel", {}).get("parkplatz") == '{"lat":0.0}',
      (eigen_47._entladen, A.SPEICHER[SPEICHER].get("merkzettel", {}).get("parkplatz")))
# seit Stufe 5c2b halten die alten Helfer des Parkplatzes und des Versatzes dabei einen Stand (ausgedachte Werte): FOXhome liest sie nicht
HELFER_48 = {ZAHL_ID["breite"]: "1.5", ZAHL_ID["laenge"]: "2.5", VERSATZ_ID: "1.837"}
hass, eintrag, system = einrichten({}, speicher=UEBERNOMMEN, helfer=HELFER_48)
for f in list(A.STARTS):
    f(hass)
check("UF48 eingerichtet mit gespeichertem false nach der Uebernahme: seit Stufe 2d, Schritt 5 keine Rueckgabe mehr (kein Aufruf); seit "
      "Teil 8d-C schaltet es nichts ab, das Fahrtenbuch macht wie in UF47 mit seinem Speicher weiter (FOXcar Fahrt: faehrt), der Speicher "
      "bleibt, wie er ist (mit der Zeit des Speicherns; seit Stufe 5c2a dazu Parkplatz und Versatz: kennt der Speicher sie nicht, seit "
      "5c2b die Vorgabe 0, auch wenn die alten Helfer anderes halten; bis dahin einmal aus ihnen; seit 16.12.2026 ohne Punkte des "
      "Faktors der Strecke, die lernt es neu); von Schritt 8 bis 8d-C gab es dann "
      "kein Fahrtenbuch, bis dahin den Schatten",
      fb_dienste(hass) == [] and system.fahrtenbuch is not None and system.fahrtenbuch.merkzettel_von == "speicher"
      and system.fahrtenbuch.z.laufend == MERK_TEXTE["laufend"]
      and [x.native_value for x in hass.entitaeten if isinstance(x, SEN.FoxcarFahrt)] == ["fährt"]
      and {k: v for k, v in A.SPEICHER[SPEICHER].items() if k not in ("gespeichert", "zahlen", "km_versatz", "km_punkte")}
      == UEBERNOMMEN[SPEICHER] and A.SPEICHER[SPEICHER].get("km_punkte") == []
      and A.SPEICHER[SPEICHER].get("zahlen") == {"breite": "0.0", "laenge": "0.0"}
      and (A.SPEICHER[SPEICHER].get("km_versatz") or {}).get("wert") == "0.0"
      and system.fahrtenbuch.zahlen_von == {"breite": "vorgabe", "laenge": "vorgabe", "km_versatz": "vorgabe"}
      and hass.states.get(ZAHL_ID["breite"]).state == "1.5" and hass.states.get(VERSATZ_ID).state == "1.837",
      (fb_dienste(hass), getattr(system.fahrtenbuch, "merkzettel_von", None), system.fahrtenbuch.zahlen_von, A.SPEICHER[SPEICHER]))

# UF60-UF69 Start, Speicher, Neuladen, Anhalten
s_kurz = copy.deepcopy(s_t)
# seit Stufe 5c2b ohne Speicher, und HAs Helfer halten die Merkzettel und den Parkplatz des Falls (bis dahin ohne Speicher mit leeren
# Helfern: der erste Start nahm die Merkzettel einmal von dort)
d = Treiber(s_kurz, ha_t, speicher={})
d.starten(s_kurz["start"])
e1 = d.alle[-1]
helfer_60 = [d.hass.states.get(eid).state for eid in (*MERK_ID.values(), *ZAHL_ID.values(), VERSATZ_ID)]
start_60 = ({r: getattr(e1.z, r) for r in FUENF_MERK}, e1.z.breite, e1.z.laenge, e1.versatz, dict(e1.zahlen_von))
gesp0 = copy.deepcopy(A.SPEICHER.get(SPEICHER)) or {}
d.laufen(bis=erster_termin - 30)
gesp1 = copy.deepcopy(A.SPEICHER.get(SPEICHER)) or {}
check("UF60 erster Start nach dem Einschalten, ohne Speicher: seit Stufe 5c2b mit der Vorgabe (leere Merkzettel, Parkplatz und Versatz "
      "0; seit 16.12.2026 keine Punkte des Faktors der Strecke), auch wenn HAs Helfer anderes halten (bis dahin die Merkzettel einmal aus ihnen); sofort im eigenen Speicher (uebernommen, "
      "seit), danach mit jedem Wechsel",
      e1.merkzettel_von == "vorgabe" and len([h for h in helfer_60 if h not in ("", "0.0")]) >= 3
      and start_60 == ({r: "" for r in FUENF_MERK}, "0.0", "0.0", "0.0", dict.fromkeys(("breite", "laenge", "km_versatz"), "vorgabe"))
      and {k: v for k, v in gesp0.items() if k != "gespeichert"} == {
          "uebernommen": True, "seit": e1.seit, "merkzettel": {r: "" for r in FUENF_MERK}, "zahlen": {"breite": "0.0", "laenge": "0.0"},
          "km_versatz": {"wert": "0.0", "geaendert": e1.versatz_ts}, "km_punkte": []}
      and gesp1.get("uebernommen") is True and gesp1.get("seit") == e1.seit
      and gesp1["merkzettel"] == {r: getattr(e1.z, r) for r in FUENF_MERK} != gesp0["merkzettel"], (start_60, gesp0, gesp1))
fremder = {SPEICHER: {"uebernommen": True, "seit": "2026-12-01T00:00:00+00:00", "merkzettel": dict(MERK_TEXTE)}}
d = Treiber(s_kurz, ha_t, speicher=fremder)
d.starten(s_kurz["start"])
e2 = d.alle[-1]
check("UF61 danach nur noch der eigene Speicher: HAs Helfer (hier andere) zaehlen nicht (seit Stufe 5c2b nie, bis dahin beim ersten "
      "Start); seit bleibt; kennt er Parkplatz und Versatz nicht, die Vorgabe 0, nicht die Helfer",
      e2.merkzettel_von == "speicher" and all(getattr(e2.z, r) == MERK_TEXTE[r] for r in FUENF_MERK)
      and e2.seit == "2026-12-01T00:00:00+00:00" and (e2.z.breite, e2.z.laenge, e2.versatz) == ("0.0", "0.0", "0.0")
      and e2.zahlen_von == {"breite": "vorgabe", "laenge": "vorgabe", "km_versatz": "vorgabe"},
      (e2.merkzettel_von, e2.z.laufend, e2.zahlen_von))
d_start = Treiber(s_kurz, ha_t)
d_start.starten(s_kurz["start"])
d_mitten = Treiber(s_kurz, ha_t, mitten=True)
d_mitten.starten(s_kurz["start"])
laeufe_start = d_start.alle[-1].anzeige()["laeufe"]
laeufe_mitten = d_mitten.alle[-1].anzeige()["laeufe"]
check("UF62 laedt FOXhome neu, waehrend HA laeuft, haengt der Kern seine Ausloeser an ohne die Start-Ausloeser (keine Laeufe 'nach dem "
      "Start'); beim Start von HA laufen sie",
      d_mitten.alle[-1].anfang == "angehaengt" and laeufe_mitten == [] and d_start.alle[-1].anfang == "start"
      and "beginnt_zuendung:nach_start" in laeufe_start and "endet_zuendung:nach_neustart" in laeufe_start, (laeufe_start, laeufe_mitten))
# Anhalten: mitten in einer Frage an OpenStreetMap
d = Treiber(s_t, ha_t)
erste_osm = min(osm_gefragt(ha_t))
d.laufen(bis=erste_osm + 0.1)
offen_vorher = len(d.osm_offen)
e_alt = d.e
vorher_dienste = len(d.hass.services.aufrufe)
d.stopp(erste_osm + 0.2)
d.wecken_bis(erste_osm + 5)
d.setzen(FL.TRACKER_ID, "home", {"ignition": True, "latitude": 53.6, "longitude": -24.6}, erste_osm + 6)
check("UF63 haelt HA an, enden die Laeufe (der Kern bekommt stopp), kein Wecker mehr (schon mit dem Ereignis); eine spaete Antwort von "
      "OpenStreetMap und neue Wechsel treffen niemanden (kein Aufruf)",
      offen_vorher == 1 and e_alt.z.laeufe == () and e_alt._wecker_ab is None and d.wecker_nach_halt is None
      and len(d.hass.services.aufrufe) == vorher_dienste and not d.osm_offen, (offen_vorher, e_alt.z.laeufe, len(d.osm_offen)))


class KaputterSpeicher:
    def __init__(self, *a, **k):
        pass

    async def async_load(self):
        raise OSError("Probe")

    async def async_save(self, daten):
        raise OSError("Probe")

    def async_delay_save(self, daten_von, delay=0):
        raise OSError("Probe")


echt_store = FE.Store
FE.Store = KaputterSpeicher
try:
    d = Treiber(s_t, ha_t).laufen()
finally:
    FE.Store = echt_store
e = d.alle[-1]
check("UF64 ist der eigene Speicher nicht lesbar, kennt FOXhome die Merkzettel nicht: es beginnt nicht (ohne Ausnahme), schreibt nichts, "
      "ein Problem, gewarnt", e.speicher_fehler is not None and not e.bereit and not d.aufrufe and e.probleme() == 1
      and warnungen("Speicher nicht gelesen") and not d.aufgabe_fehler, (e.speicher_fehler, e.bereit, len(d.aufrufe), d.aufgabe_fehler))
d = Treiber(s_t, ha_t)
d.e1.bereit = False
d.starten(s_t["start"])
e = d.alle[-1]
wartet = (e.bereit, [x for x in A.SPAETER if x[2] and getattr(x[1], "__self__", None) is e],
          {w: getattr(e.geliefert(w), "zustand", None) for w in FE.LIEFERT}, {"laufend": e.z.laufend, "km_stand": e.km_stand_text()})
d.e1.bereit_werden()
check("UF65 Start: 4a wartet auf Baustein 1 (Quellenweiche, hoechstens 60 s) und beginnt, sobald er bereit ist; der Wecker fuer das "
      "Warten ist dann ab; schon waehrend des Wartens liefert er laufende Fahrt und km-Stand (seit Stufe 5c2a beide) aus dem Speicher",
      wartet[0] is False and len(wartet[1]) == 1 and wartet[1][0][0] == 60.0 and e.bereit
      and wartet[1][0][2] is False and e.weiche_fehler is None and wartet[2] == wartet[3] and set(wartet[2]) == {"laufend", "km_stand"},
      wartet)
d = Treiber(s_t, ha_t)
d.e1.bereit = False
d.starten(s_t["start"])
e = d.alle[-1]
spaeter = [x for x in A.SPAETER if x[2] and getattr(x[1], "__self__", None) is e]
spaeter[0][1](None)
check("UF66 kommt Baustein 1 nicht, beginnt 4a nach 60 s ohne ihn und sagt es (weiche_fehler, Warnung)",
      e.bereit and e.weiche_fehler is not None and warnungen("Quellenweiche"), (e.bereit, e.weiche_fehler))
# Entladen: der Stand im Speicher, danach nichts mehr
d = Treiber(s_t, ha_t)
d.laufen(bis=erste_osm + 0.1)
e = d.e
sofort(e.abschluss())
gesp = copy.deepcopy(A.SPEICHER[SPEICHER])
vorher_dienste = len(d.hass.services.aufrufe)
d.wecken_bis(erste_osm + 30)
check("UF67 beim Entladen der letzte Stand in den Speicher; eine Antwort danach rechnet und schreibt nichts",
      gesp["merkzettel"] == {r: getattr(e.z, r) for r in FUENF_MERK} and len(d.hass.services.aufrufe) == vorher_dienste
      and A.SPEICHER[SPEICHER] == gesp, gesp)

# UF70-UF79 von aussen, Grenzen, Meldung
d = Treiber(s_t, ha_t)
d.starten(s_t["start"])
e = d.e
typen = sorted(h[0] for h in d.hass.bus.hoerer if getattr(h[1], "__self__", None) is e or getattr(h[1], "__qualname__", "").startswith(
    "EigenesFahrtenbuch."))
d.feuern("muster20_carplay_verbunden", {}, s_t["start"] + 1)
d.feuern("muster20_fahrtenbuch_km_nachtragen", {}, s_t["start"] + 2)
eintrag_daten = next(a[3] for f in sechs for a in f["ha"]["aufrufe"] if a[1] == "ereignis" and a[2] == "eintrag")
d.jetzt = s_t["start"] + 3
d.feuern("muster20_fahrtenbuch_eintrag", copy.deepcopy(eintrag_daten), s_t["start"] + 3)
d.wecken_bis(s_t["start"] + 60)
check("UF70 von aussen hoert FOXhome genau die zwei Ereignisse, auf die eine der 6 hoert (Eintrag schreiben, Ladestand nachtragen), "
      "dazu das Anhalten von HA; die Ereignisse der CarPlay-Wege und Nachtraege nicht",
      typen == sorted(["muster20_fahrtenbuch_eintrag", "muster20_fahrtenbuch_start_ladestand_nachtragen", HALT]), typen)
check("UF71 ein Eintrag von aussen (Kurzbefehl) geht wie in HA in den Kern: ein Termin im Kalender; CarPlay und km nachtragen bewirken "
      "nichts", len([a for a in d.aufrufe if a[1] == "kalender"]) == 1 and not d.hass.bus.gefeuert, d.aufrufe)
d = Treiber(s_t, ha_t)
d.starten(s_t["start"])
e = d.e
vorher, zahl_vorher, z_vorher = len(d.hass.services.aufrufe), e.aufrufe["zahl"], (e.z.breite, e.z.laenge)
for ziel, wert in (("breite", 95.0), ("laenge", -181.0), ("laenge", -24.5)):
    e._ausfuehren(F.Aufruf(s_t["start"] + 5, "pruefung", "zahl", ziel, json.dumps({"value": wert})))
dienste_zahl = [a[0] for a in d.hass.services.aufrufe[vorher:]]
check("UF72 ein Parkplatz ausserhalb der Grenzen (Breite +-90, Laenge +-180) zaehlt als ausserhalb (bis Stufe 5c2a warf dort HAs "
      "Helfer), einer in den Grenzen als gespeichert; seit 5c2a geht keiner an HA, und den Wert setzt der Kern selbst (hier ohne Kern: "
      "der Zustand bleibt)", e.ausserhalb == 2 and e.aufrufe["zahl"] == zahl_vorher + 1 and dienste_zahl == []
      and e.letzte[-1]["art"] == "zahl" and e.letzte[-1]["ergebnis"] == "gespeichert" and (e.z.breite, e.z.laenge) == z_vorher,
      (e.ausserhalb, e.aufrufe, dienste_zahl, e.letzte[-1:]))
f_m = fall("szene_zwoelf_stunden_genau")
s_m = nur_sechs(f_m["szenario"])
soll_m = FL.Lauf(s_m).laufen()
d = Treiber(s_m, soll_m).laufen()
meldungen = [a for a in d.aufrufe if a[1] == "meldung"]
check("UF73 die Meldung in HA (Fahrt ohne Ende) ueber den Ausfuehrer, Kennung muster20_fahrtenbuch_ohne_ende, wie der Kern mit den 6 "
      "(Gegenstueck: der Lauf des Kerns)", len(meldungen) == 1 and meldungen[0][3].get("notification_id") == MELDUNG
      and meldungen[0][3].get("title") == "Fahrtenbuch" and not FL.vergleichen(d.protokoll(), soll_aus(soll_m)),
      (meldungen, FL.vergleichen(d.protokoll(), soll_aus(soll_m))[:2]))
check("UF74 V13: ERLAUBT nennt fuer 4a genau Kalender und Meldung (bis Stufe 2d, Schritt 5 auch die 5 Merkzettel der Rueckgabe, bis "
      "Stufe 5c2b den Parkplatz und seit 11.12.2026 den Versatz des Trackers, seit 5c2a ungenutzt); FOXhome ersetzt die 6, nicht die 5 "
      "abgeschalteten",
      {z for z in U.ERLAUBT if z[2] in (KALENDER, MELDUNG, VERSATZ_ID) or z[2] in FL.ZAHLEN or z[2] in FL.MERK} == {
          ("calendar", "create_event", KALENDER), ("persistent_notification", "create", MELDUNG)}
      and set(FE.SECHS) == set(SECHS_IDS) and set(FE.AUS) == set(AUS5))

# --------------------------------------------------------------------------------------------------------------
# Teil C: km-Stand am EU-Wert (seit 11.12.2026; Plan docs/gliederung_plan_2026-12-08.md "Danach", Betreiber 11.12.: "Erst nach Stufe 3").
# In HA gibt es dafuer keine Automation: die Faelle laufen mit dem Abgleich wie auf der Anlage; gegen HA bleibt alles gleich, was nicht
# am km-Stand haengt (Zeiten, Strecke des Trackers, Verbrauch, Ladestand, Orte, Parkplatz, Meldungen). Die Faelle (UF80 bis UF82)
# laufen nur hier (seit 16.12.2026; sie bleiben privat), UF83 bis UF89 brauchen keine und laufen auch draussen.
# --------------------------------------------------------------------------------------------------------------
KM_FELDER = ("k", "k0", "k1", "kg0", "kg1")


def ohne_km_stand(prot):
    """Das Protokoll ohne den km-Stand: in den Terminen die Klammer der Strecke (km-Stand von bis) und k0, k1, km der Datenzeile, in
    den Merkzetteln k, k0, k1, kg0, kg1. km_genau, Verbrauch und alles andere bleiben stehen."""
    def merk(wert):
        if isinstance(wert, str) and wert.startswith("{"):
            try:
                d = json.loads(wert)
            except ValueError:
                return wert
            if isinstance(d, dict):
                return json.dumps({k: v for k, v in d.items() if k not in KM_FELDER}, sort_keys=True)
        return wert

    def daten(art, d):
        if art != "kalender" or not isinstance(d, dict) or not isinstance(d.get("description"), str):
            return d
        text = re.sub(r"^(Strecke: .*?) \(.*\)$", r"\1", d["description"], flags=re.M)
        text = re.sub(r";k0=[^;]*;k1=[^;]*;km=[^;]*;", ";k0=;k1=;km=;", text)
        return dict(d, description=text)
    return {"aufrufe": [[a[0], a[1], a[2], daten(a[1], a[3])] for a in prot["aufrufe"]],
            "merk": [[m[0], m[1], merk(m[2])] for m in prot["merk"]], "zuendung": prot["zuendung"], "starts": prot["starts"]}


if not _pfad.OEFFENTLICH:  # die Faelle der Gegenprobe mit dem Abgleich (UF80-UF82) bleiben privat; UF83 bis UF89 laufen auch draussen
    km_falsch, km_wirkung, km_probleme, km_fremd, km_zuendung, km_rechnung, km_doppelt = [], [], [], [], [], [], []
    km_faelle, km_zahl = 0, 0
    beginn = time.time()
    for f in sechs:
        s, ha = f["szenario"], f["ha"]
        if nur and nur not in s["name"]:
            continue
        d = Treiber(s, ha, km_abgleich=True).laufen()
        soll = soll_aus(ha)
        abw = FL.vergleichen(ohne_km_stand(d.protokoll()), ohne_km_stand(soll))
        if abw:
            km_falsch.append(f"{s['name']}: {len(abw)} {abw[:2]}")
        g = d.versatz_geschrieben
        if g:
            km_faelle += 1
            km_zahl += len(g)
            if FL.vergleichen(d.protokoll(), soll):
                km_wirkung.append(s["name"])
        if any(x.probleme() or x.abgleich["ausnahmen"] or x.abgleich["nicht_gerufen"] or x.ausserhalb or x.fehler for x in d.alle) \
                or d.aufgabe_fehler:
            km_probleme.append(f"{s['name']}: {[(x.probleme(), x.abgleich) for x in d.alle]} {d.aufgabe_fehler[:2]}")
        if d.fremd or [a for a in d.hass.services.aufrufe if a[0][0] == "input_number"]:  # seit Stufe 5c2a keiner, auch kein Versatz
            km_fremd.append(s["name"])
        km_zuendung += [(s["name"], x[0]) for x in g if x[2] != "off"]
        # gleich nach dem Schreiben ist der km-Stand (Zaehler/1000 plus Versatz) der EU-Wert; der Versatz mit hoechstens 3 Stellen
        km_rechnung += [(s["name"], x) for x in g if not (isinstance(x[3], (int, float)) and abs(x[3] / 1000 + x[1] - float(x[4])) < 6e-4
                                                          and round(x[1], 3) == x[1])]
        # je EU-Wert hoechstens einmal: zwischen zwei Aufrufen kam ein neuer Wert (anderer Zeitpunkt der Aufnahme)
        eu_zeiten = [(z.last_updated.timestamp(), z.attributes.get("data_captured_at")) for z in VERLAUF.get(EU_ID, [])]
        for a_, b_ in zip(g, g[1:]):
            dazwischen = {c for t_, c in eu_zeiten if a_[0] - 1e-6 <= t_ <= b_[0] + 1e-6}
            if len(dazwischen) < 2:
                km_doppelt.append((s["name"], a_[0], b_[0]))
    dauer = time.time() - beginn
    check("UF80 km-Abgleich (11.12.2026) in den Faellen der Gegenprobe, wie auf der Anlage an: gegen HA bleibt alles gleich, was nicht am "
          "km-Stand haengt (Termine mit Zeit, Strecke des Trackers, Energie und Verbrauch, Meldungen, Parkplatz, Merkzettel ohne k-Werte): "
          "nie mitten in einer Fahrt oder vor ihrem Eintrag nachgestellt",
          not km_falsch, f"{len(km_falsch)}: " + " || ".join(km_falsch[:3]))
    # 11.12.2026: 8 Faelle mit Abgleich, 9 Mal nachgestellt, in 2 davon mit Wirkung auf den km-Stand im Fahrtenbuch (die anderen stellen
    # nach dem letzten Termin nach); die meisten EU-Werte der Faelle nimmt das Auto beim Abstellen auf, die zaehlen nicht
    if not nur:
        check("UF81 dabei nachgestellt in mehreren Faellen, mit Wirkung auf den km-Stand im Fahrtenbuch; jedes Mal mit Zuendung aus, "
              "danach ist der km-Stand der EU-Wert (Versatz auf 3 Stellen), je EU-Wert hoechstens einmal",
              km_faelle >= 8 and km_zahl >= 9 and len(km_wirkung) >= 2 and not km_zuendung and not km_rechnung and not km_doppelt,
              (km_faelle, km_zahl, len(km_wirkung), km_zuendung[:2], km_rechnung[:2], km_doppelt[:2]))
    check("UF82 dabei kein Problem (kein Aufruf verweigert, keine Ausnahme, auch nicht in einer Aufgabe), kein Helfer geschrieben (bis "
          "Stufe 5c2a Parkplatz und Versatz, seitdem keiner)", not km_probleme and not km_fremd, (km_probleme[:2], km_fremd[:3]))
    print(f"(Teil C: {km_faelle} Faelle mit Abgleich, {km_zahl} Mal nachgestellt, in {dauer:.0f} s)")

# UF83-UF89: ein Fahrtenbuch in HA (die Attrappe), der EU-Wert kommt als Wechsel des Sensors
T_KM = BEGINN + 10 * 86400  # irgendwann nach FOXCAR_BEGINN
PARK_KM = {"o": "Zuhause", "e": datetime.fromtimestamp(T_KM - 3600, timezone.utc).isoformat(), "s": 70.0}


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def km_welt(merk=None, zuendung="off", aus_seit=T_KM - 3600, parkplatz=None, gespeichert=None, versatz="1.837"):
    """Seit Stufe 5c2a dazu: `parkplatz` {Rolle: Zustand} die alten Helfer des Parkplatzes (sonst fehlen sie), `gespeichert` mehr im
    Speicher (zahlen, km_versatz), `versatz` der Zustand des alten Helfers (None: fehlt)."""
    m = {"laufend": "", "wartet": "", "wartet2": "", "parkplatz": json.dumps(PARK_KM), "standzeit": ""}
    m.update(merk or {})
    aufraeumen({SPEICHER: {"uebernommen": True, "seit": "2026-12-10T00:00:00+00:00", "merkzettel": m, **(gespeichert or {})}})
    hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_uf_km_"))
    for eid in FL.AUTOMATIONEN:
        hass.states.werte[eid] = A.Zustand("off", geaendert=1.0)
    hass.states.werte[KALENDER] = A.Zustand("off", geaendert=1.0)
    hass.states.werte[FL.TRACKER_ID] = A.Zustand("home", {"odometer": 5602463, "ignition": zuendung == "on"}, geaendert=T_KM - 3600)
    hass.states.werte[FL.ZUENDUNG_ID] = A.Zustand(zuendung, geaendert=aus_seit)
    if versatz is not None:
        hass.states.werte[VERSATZ_ID] = A.Zustand(versatz, {"min": -1000, "max": 1000, "step": 0.001}, geaendert=T_KM - 86400)
    for rolle, zustand in (parkplatz or {}).items():
        hass.states.werte[ZAHL_ID[rolle]] = A.Zustand(zustand, {"min": -90.0 if rolle == "breite" else -180.0}, geaendert=T_KM - 86400)
    hass.states.werte[EU_ID] = A.Zustand("5600", {"data_captured_at": utc(T_KM - 7200)}, geaendert=T_KM - 7200)
    fb, ab = eigen_start(hass)
    fb.uhr = lambda: T_KM
    # seit Stufe 5c2a: jeder neue Versatz (im eigenen Speicher; bis dahin ein Aufruf an den Helfer)
    fb.pruef_versatz = []
    echt = fb._versatz_setzen
    fb._versatz_setzen = lambda text, jetzt, echt=echt, fb=fb: (fb.pruef_versatz.append(float(text)), echt(text, jetzt))[1]
    return hass, fb, ab


KM_AUSNAHMEN = []  # Ausnahmen aus dem Rueckruf (HA protokolliert sie und laeuft weiter)


def eu_kommt(hass, km, aufgenommen, t=T_KM, **attr):
    try:
        A.wechsel(hass, EU_ID, A.Zustand(str(km), dict({"data_captured_at": utc(aufgenommen)}, **attr), geaendert=t), t)
    except Exception as err:  # noqa: BLE001
        KM_AUSNAHMEN.append(f"{type(err).__name__}: {err}")


def versatz_gesetzt(fb, ab_nr):
    """Seit Stufe 5c2a: die neuen Versaetze im eigenen Speicher ab Nummer ab_nr (bis dahin die Aufrufe an den Helfer)."""
    return fb.pruef_versatz[ab_nr:]


hass, fb, ab = km_welt()
n0, d0, log0 = len(gesetzt(hass)), len(fb.pruef_versatz), len(LOG)
# seit Stufe 5c2b: was als Wechsel des Versatzes in den Kern geht (Art, alt, neu); bis dahin zeigte es UF93 am Rueckkanal
kern_km = []
echt_schritt = fb._schritt
fb._schritt = lambda ereignis, jetzt: (kern_km.append((ereignis.art, getattr(ereignis.alt, "zustand", None),
                                                       getattr(ereignis.neu, "zustand", None)))
                                       if ereignis.quelle == "km_versatz" else None, echt_schritt(ereignis, jetzt))[1]
eu_kommt(hass, 5620, T_KM - 1800)
del fb._schritt
gesp_km = (A.SPEICHER.get(SPEICHER) or {}).get("km_versatz")
check("UF83 ein EU-Wert im Stand (Zuendung seit 1 h aus, aufgenommen 30 min danach): FOXhome stellt den Versatz nach, genau einmal "
      "(5620 - 5602,463 = 17,537), seit Stufe 5c2a im eigenen Speicher (bis dahin ueber den Ausfuehrer am Helfer): kein Aufruf an HA, "
      "der alte Helfer bleibt; der km-Stand ist danach der EU-Wert (fuer die Leser und die Entitaet); gezaehlt, eingetragen, kein "
      "Problem, keine Warnung; der neue Versatz geht als Wechsel in den Kern (ein Lauf koennte auf den km-Stand warten; seit Stufe 5c2b "
      "hier, bis dahin am Rueckkanal in UF93), von der Vorgabe 0 aus",
      fb.bereit and versatz_gesetzt(fb, d0) == [17.537] and gesetzt(hass)[n0:] == [] and hass.states.get(VERSATZ_ID).state == "1.837"
      and fb.versatz == "17.537" and gesp_km == {"wert": "17.537", "geaendert": T_KM}
      and fb.km_stand() == 5620.0 and getattr(fb.geliefert("km_stand"), "zustand", None) == "5620.0"
      and fb.anzeige()["km_abgleich"]["nachgestellt"] == 1 and fb.anzeige()["km_abgleich"]["letzter"]["grund"] == "nachgestellt"
      and ("km_abgleich", "gespeichert") in [(x["art"], x["ergebnis"]) for x in fb.letzte[-3:]] and fb.probleme() == 0
      and len(LOG) == log0 and kern_km == [("wechsel", "0.0", fb.versatz)],
      (fb.bereit, versatz_gesetzt(fb, d0), gesetzt(hass)[n0:], gesp_km, fb.km_stand(), fb.anzeige()["km_abgleich"], fb.letzte[-3:],
       LOG[log0:], kern_km))
d1 = len(fb.pruef_versatz)
eu_kommt(hass, 5620, T_KM - 1800, T_KM + 5, quelle="noch einmal")  # nur ein anderes Attribut: kein neuer EU-Wert
# der alte Helfer bekommt von aussen einen anderen Wert: seit Stufe 5c2b merkt FOXhome davon nichts (bis dahin nahm es Aenderungen
# am Helfer, Zaehler helfer_uebernommen; hier stand derselbe Wert, den FOXhome hatte: nichts uebernommen). Naehme es ihn, stellte
# der EU-Wert danach nach.
A.wechsel(hass, VERSATZ_ID, A.Zustand("5.5", {"min": -1000, "max": 1000, "step": 0.001}, geaendert=T_KM + 6), T_KM + 6)
eu_kommt(hass, 5620, T_KM - 600, T_KM + 900)
eu_kommt(hass, 5621, T_KM - 300, T_KM + 1800)
check("UF84 derselbe EU-Wert noch einmal: nichts; der alte Helfer von aussen auf einen anderen Wert: nichts (seit Stufe 5c2b, bis dahin "
      "uebernommen); ein neuer EU-Wert, der stimmt (unter 0,5 km): nichts; ein neuer, 1 km weiter: wieder nachgestellt (18,537)",
      versatz_gesetzt(fb, d1) == [18.537] and fb.anzeige()["km_abgleich"]["nachgestellt"] == 2 and fb.versatz == "18.537"
      and hass.states.get(VERSATZ_ID).state == "5.5" and "helfer_uebernommen" not in fb.anzeige(),
      (versatz_gesetzt(fb, d1), fb.anzeige()["km_abgleich"], hass.states.get(VERSATZ_ID).state))
for f_ in ab:
    f_()
gruende = []
for welt, aufgenommen in ((dict(zuendung="on", aus_seit=T_KM - 1200), T_KM - 600),  # Zuendung an
                          (dict(aus_seit=T_KM - 600), T_KM - 900),  # aufgenommen, bevor die Zuendung aus ging
                          (dict(merk={"laufend": json.dumps({"b": utc(T_KM - 900), "s0": 70.0, "k0": 5604, "kg0": 5604.3,
                                                             "o0": "Zuhause", "q": "t"})}), T_KM - 600)):  # eine Fahrt laeuft
    hass, fb, ab = km_welt(**welt)
    n0 = len(fb.pruef_versatz)
    eu_kommt(hass, 5620, aufgenommen)
    gruende.append((versatz_gesetzt(fb, n0), fb.anzeige()["km_abgleich"]["letzter"]["grund"], fb.probleme()))
    for f_ in ab:
        f_()
check("UF85 nicht mit Zuendung an, nicht mit einem Wert von vor dem Ausschalten, nicht waehrend einer Fahrt (der Grund steht in der "
      "Anzeige, kein Problem)", gruende == [([], "Zuendung nicht aus", 0), ([], "nicht im Stand aufgenommen", 0),
                                           ([], "eine Fahrt laeuft", 0)], gruende)
hass, fb, ab = km_welt()
# Stufe 5c2a: ohne Helfer braucht der Abgleich den Ausfuehrer nicht mehr (bis dahin UF86: verweigert er, kein Aufruf, ein Problem);
# ohne die Freigabe des Versatzes stellt FOXhome genauso nach
frei = fb.ausfuehrer.freigaben
fb.ausfuehrer.freigaben = replace(frei, erlaubt=frozenset(z for z in frei.erlaubt if z[2] != VERSATZ_ID))
try:
    n0, d0, log0 = len(gesetzt(hass)), len(fb.pruef_versatz), len(LOG)
    eu_kommt(hass, 5620, T_KM - 1800)
finally:
    fb.ausfuehrer.freigaben = frei
check("UF86 seit Stufe 5c2a braucht der Abgleich keine Freigabe mehr: ohne die des Versatzes nachgestellt wie in UF83, kein Aufruf, "
      "nichts verweigert, kein Problem", versatz_gesetzt(fb, d0) == [17.537] and gesetzt(hass)[n0:] == []
      and fb.abgleich["nicht_gerufen"] == 0 and fb.probleme() == 0 and len(LOG) == log0,
      (versatz_gesetzt(fb, d0), fb.abgleich, LOG[log0:]))
for f_ in ab:
    f_()
hass, fb, ab = km_welt()
echt_abgleich = FE.F.km_abgleich


def wirft(*_a, **_k):
    raise RuntimeError("Probe")


FE.F.km_abgleich = wirft
try:
    n0, log0 = len(fb.pruef_versatz), len(LOG)
    eu_kommt(hass, 5620, T_KM - 1800)
finally:
    FE.F.km_abgleich = echt_abgleich
eu_kommt(hass, 5621, T_KM - 900, T_KM + 600)
check("UF87 wirft die Rechnung: Home Assistant merkt nichts, gezaehlt als Problem, eine Warnung mit dem Typ; der naechste EU-Wert "
      "stellt wieder nach, der Kern rechnet weiter", fb.abgleich["ausnahmen"] == 1 and fb.probleme() == 1 and fb.ausnahmen == 0
      and len(warnungen("km-Abgleich: RuntimeError")) == 1 and versatz_gesetzt(fb, n0) == [18.537] and not KM_AUSNAHMEN,
      (fb.abgleich, fb.ausnahmen, LOG[log0:], versatz_gesetzt(fb, n0), KM_AUSNAHMEN[:2]))
for f_ in ab:
    f_()
hass, fb, ab = km_welt()
gerufen = []
FE.F.km_abgleich = lambda *a_, **k_: gerufen.append(1) or echt_abgleich(*a_, **k_)
try:
    fb.km_abgleich_an = False
    n0 = len(fb.pruef_versatz)
    eu_kommt(hass, 5620, T_KM - 1800)
    aus_ = (versatz_gesetzt(fb, n0), len(gerufen))
    fb.km_abgleich_an = True
    eu_kommt(hass, 5621, T_KM - 900, T_KM + 600)
finally:
    FE.F.km_abgleich = echt_abgleich
check("UF88 ausgeschaltet (der Pruefstand der Gegenprobe): nicht gerechnet, nichts geschrieben; eingeschaltet (wie ab Werk) wieder",
      aus_ == ([], 0) and versatz_gesetzt(fb, n0) == [18.537] and len(gerufen) == 1
      and FE.EigenesFahrtenbuch(hass, U.Ausfuehrer(hass)).km_abgleich_an is True, (aus_, versatz_gesetzt(fb, n0), gerufen))
for f_ in ab:
    f_()
check("UF89 die Namen: der EU-Sensor ist der der Anlage; den Versatz haelt FOXhome selbst (eigene Quelle, nicht in der Tafel der "
      "Quellenweiche: 4a laese sich sonst selbst); seit Stufe 5c2b ohne den alten Helfer des Versatzes: keine Quelle in HA, nicht in den "
      "Freigaben, kein Name dafuer (bis dahin FE.VERSATZ_HELFER und FE.QUELLEN: seit 5c2a einmal uebernommen und von aussen geaendert "
      "gehoert, in den Freigaben ungenutzt)",
      not hasattr(FE, "VERSATZ_HELFER") and not hasattr(FE, "QUELLEN") and FE.SF.QUELLEN["km_versatz"] is None
      and FE.SF.QUELLEN["eu_km"] == EU_ID and not [z for z in U.ERLAUBT if VERSATZ_ID in z] and FE.EIGENE_QUELLEN == ("km_versatz",)
      and "km_versatz" not in QW.TAFEL and FE.LIEFERT == ("laufend", "km_stand"),
      (FE.SF.QUELLEN.get("km_versatz"), FE.EIGENE_QUELLEN, FE.LIEFERT))

# --------------------------------------------------------------------------------------------------------------
# Teil D: Stufe 5c2a (12.12.2026; Plan docs/gliederung_plan_2026-12-08.md, 5c2): Parkplatz und Versatz haelt FOXhome selbst.
# Seit Stufe 5c2b (am selben Tag) liest es die alten Helfer dafuer nicht mehr, weder beim ersten Start noch bei Aenderungen von aussen
# --------------------------------------------------------------------------------------------------------------
PARK_H = {"breite": "12.5", "laenge": "-33.25"}  # ausgedachte Werte, keine Lage der Anlage
WARTUNG = {"min": -1000, "max": 1000, "step": 0.001}


def helfer_aendern(hass, eid, zustand, t, **attr):
    """Jemand aendert einen alten Helfer (von Hand, eine Automation): ein Wechsel in HA mit den bisherigen Attributen."""
    alt = hass.states.get(eid)
    A.wechsel(hass, eid, A.Zustand(zustand, dict(alt.attributes if alt is not None else {}, **attr), geaendert=t), t)


hass, fb, ab = km_welt(parkplatz=PARK_H)
gesp1 = copy.deepcopy(A.SPEICHER.get(SPEICHER) or {})
saat1 = (dict(fb.zahlen_von), fb.z.breite, fb.z.laenge, fb.versatz)
check("UF90 erster Start, der Speicher kennt Parkplatz und Versatz nicht (wie einer von vor Stufe 5c2a): seit Stufe 5c2b die Vorgabe 0, "
      "auch wenn die drei alten Helfer anderes halten (bis dahin einmal aus ihnen, der Versatz mit dem letzten Wechsel seines Helfers), "
      "gleich im Speicher (zahlen, km_versatz); kein Parkplatz, der km-Stand mit Versatz 0 (5602,463); kein Aufruf, keine Warnung, die "
      "Helfer bleiben, wie sie sind",
      saat1 == ({"breite": "vorgabe", "laenge": "vorgabe", "km_versatz": "vorgabe"}, "0.0", "0.0", "0.0")
      and gesp1.get("zahlen") == {"breite": "0.0", "laenge": "0.0"}
      and gesp1.get("km_versatz") == {"wert": "0.0", "geaendert": fb.versatz_ts}
      and fb.parkplatz_lage() is None and fb.km_stand() == 5602.5 and getattr(fb.geliefert("km_stand"), "zustand", None) == "5602.5"
      and [hass.states.get(eid).state for eid in (ZAHL_ID["breite"], ZAHL_ID["laenge"], VERSATZ_ID)] == ["12.5", "-33.25", "1.837"]
      and gesetzt(hass) == [] and not LOG, (saat1, gesp1.get("zahlen"), gesp1.get("km_versatz"), fb.km_stand(), LOG[:2]))
for f_ in ab:
    f_()
# seit Stufe 5c2b: der Speicher kennt Parkplatz und Versatz, die alten Helfer halten anderes (bis dahin kam der Stand beim ersten Start
# aus ihnen, UF90); im Neustart stehen sie noch einmal anders da, ohne Wechsel (wie HA sie nach dem Start wiederherstellt)
GESP_PV = {"zahlen": dict(PARK_H), "km_versatz": {"wert": "1.837", "geaendert": T_KM - 86400}}
hass, fb, ab = km_welt(parkplatz={"breite": "40.0", "laenge": "-20.0"}, versatz="9.0", gespeichert=GESP_PV)
erst = (dict(fb.zahlen_von), fb.z.breite, fb.z.laenge, fb.versatz, fb.versatz_ts, fb.parkplatz_lage(), fb.km_stand())
for f_ in ab:
    f_()
hass.states.werte[ZAHL_ID["breite"]] = A.Zustand("41.0", {"min": -90.0}, geaendert=T_KM + 10)
hass.states.werte[VERSATZ_ID] = A.Zustand("8.0", WARTUNG, geaendert=T_KM + 10)
A.STARTS.clear()
fb2, ab2 = eigen_start(hass)
check("UF91 jeder Start nimmt Parkplatz und Versatz aus dem Speicher (seit Stufe 5c2b auch der erste), auch wenn die alten Helfer anders "
      "stehen, auch im Neustart (ohne Wechsel); der Parkplatz steht bereit, der km-Stand rechnet mit dem Versatz (5602,463 + 1,837); kein "
      "Aufruf",
      erst == ({"breite": "speicher", "laenge": "speicher", "km_versatz": "speicher"}, "12.5", "-33.25", "1.837", T_KM - 86400,
               (12.5, -33.25), 5604.3)
      and fb2.zahlen_von == {"breite": "speicher", "laenge": "speicher", "km_versatz": "speicher"}
      and (fb2.z.breite, fb2.z.laenge, fb2.versatz, fb2.versatz_ts) == ("12.5", "-33.25", "1.837", T_KM - 86400) and gesetzt(hass) == [],
      (erst, fb2.zahlen_von, fb2.z.breite, fb2.versatz))
for f_ in ab2:
    f_()
# seit Stufe 5c2b gueltige Helfer zu jedem kaputten Speicher (bis dahin hier ungueltige Helfer: unbekannt, ausserhalb, fehlend)
kaputt = [{"zahlen": {"breite": "abc", "laenge": "1.0"}, "km_versatz": {"wert": "2.0", "geaendert": T_KM - 50}},  # keine Zahl
          {"zahlen": {"breite": "95.0", "laenge": "1.0"}, "km_versatz": {"wert": "2.0", "geaendert": T_KM - 50}},  # ausserhalb
          {"zahlen": dict(PARK_H), "km_versatz": {"wert": "2000", "geaendert": T_KM - 50}},  # Versatz ausserhalb der Grenzen
          {"zahlen": dict(PARK_H), "km_versatz": {"wert": "2.0"}},  # ohne Zeit des Wechsels
          {"zahlen": dict(PARK_H)}]  # ohne Versatz
zurueck = []
for gesp_ in kaputt:
    hass, fb, ab = km_welt(parkplatz=PARK_H, gespeichert=gesp_)
    zurueck.append((dict(fb.zahlen_von), fb.z.breite, fb.z.laenge, fb.versatz, fb.parkplatz_lage(), fb.km_stand()))
    for f_ in ab:
        f_()
check("UF92 ein Speicher mit ungueltigem Parkplatz oder Versatz (keine Zahl, ausserhalb der Grenzen, ohne Zeit des Wechsels, ohne "
      "Versatz) gilt nicht: die Vorgabe 0 wie ein neuer Helfer, kein Parkplatz, der km-Stand mit Versatz 0; seit Stufe 5c2b nicht die "
      "Helfer, auch wenn sie gueltig sind (bis dahin wieder einmal aus ihnen, ohne gueltigen Helfer die Vorgabe)",
      zurueck == [({"breite": "vorgabe", "laenge": "vorgabe", "km_versatz": "vorgabe"}, "0.0", "0.0", "0.0", None, 5602.5)] * len(kaputt),
      zurueck)

hass, fb, ab = km_welt(parkplatz=PARK_H, gespeichert=GESP_PV)
geliefert, gemeldet = [], []
fb.abonnieren(lambda wert, alt, neu, t: geliefert.append((wert, alt.zustand if alt else None, neu.zustand)))
fb.werte_zuhoerer.append(lambda: gemeldet.append(fb.km_stand()))
d0, gesp_vor, letzte_vor = len(fb.pruef_versatz), copy.deepcopy(A.SPEICHER.get(SPEICHER)), len(fb.letzte)
helfer_aendern(hass, VERSATZ_ID, "1.837", T_KM + 1, step=0.01)  # nur ein Attribut
helfer_aendern(hass, VERSATZ_ID, "unavailable", T_KM + 2)  # HA laedt den Helfer neu
helfer_aendern(hass, VERSATZ_ID, "5.0", T_KM + 3)  # von unavailable
helfer_aendern(hass, VERSATZ_ID, "2000", T_KM + 4)  # ausserhalb der Grenzen
helfer_aendern(hass, VERSATZ_ID, "abc", T_KM + 5)  # keine Zahl
helfer_aendern(hass, VERSATZ_ID, "3.5", T_KM + 6)  # von Hand
nachher = (fb.versatz, fb.versatz_ts, versatz_gesetzt(fb, d0), list(geliefert), list(gemeldet), fb.km_stand(), len(fb.letzte) - letzte_vor)
gesp_nach = copy.deepcopy(A.SPEICHER.get(SPEICHER))
for f_ in ab:
    f_()
check("UF93 aendert jemand den alten Helfer des Versatzes (von Hand, Neuladen, ausserhalb der Grenzen), merkt FOXhome seit Stufe 5c2b "
      "nichts davon: der Versatz bleibt, auch im Speicher, nichts geht an den Kern, nichts geliefert oder gemeldet, nichts eingetragen, "
      "kein Problem, keine Warnung, kein Aufruf (bis dahin nahm es einen gueltigen Wert sofort, Zaehler helfer_uebernommen)",
      nachher == ("1.837", T_KM - 86400, [], [], [], 5604.3, 0) and gesp_nach == gesp_vor and fb.probleme() == 0 and not LOG
      and gesetzt(hass) == [], (nachher, LOG[:2]))

hass, fb, ab = km_welt(parkplatz=PARK_H, gespeichert=GESP_PV)
lagen = []
fb.werte_zuhoerer.append(lambda: lagen.append(fb.parkplatz_lage()))
gesp_vor, letzte_vor = copy.deepcopy(A.SPEICHER.get(SPEICHER)), len(fb.letzte)
helfer_aendern(hass, ZAHL_ID["breite"], "40.0", T_KM + 1)  # von Hand
helfer_aendern(hass, ZAHL_ID["laenge"], "-34", T_KM + 3)  # von Hand
check("UF94 ebenso der Parkplatz: am alten Helfer von Hand geaendert, seit Stufe 5c2b ohne Wirkung (bis dahin sofort im Zustand und im "
      "Speicher, die Entitaet erfuhr es): der Parkplatz bleibt, auch im Speicher, die Entitaet erfaehrt nichts, nichts eingetragen, keine "
      "Warnung, kein Aufruf",
      (fb.z.breite, fb.z.laenge, fb.parkplatz_lage()) == ("12.5", "-33.25", (12.5, -33.25)) and lagen == []
      and A.SPEICHER.get(SPEICHER) == gesp_vor and len(fb.letzte) == letzte_vor and fb.probleme() == 0 and not LOG
      and gesetzt(hass) == [], (fb.z.breite, fb.z.laenge, lagen, len(fb.letzte) - letzte_vor))
for f_ in ab:
    f_()

hass, eintrag, system = einrichten({"uebernahme_foxcar": True})
eigen = system.fahrtenbuch
km_e = next((x for x in hass.entitaeten if isinstance(x, SEN.FoxcarKmStand)), None)
pp_e = next((x for x in hass.entitaeten if isinstance(x, DT.FoxcarParkplatz)), None)
check("UF95 die zwei neuen Entitaeten am Geraet FOXcar mit festen Kennungen: FOXcar km-Stand (km, Strecke, Zustandsklasse total, eine "
      "Stelle) und FOXcar Parkplatz (GPS, Genauigkeit 0, ohne Kategorie: kein Diagnosewert wie sonst bei Trackern); HA fragt keine ab",
      km_e is not None and pp_e is not None and km_e.entity_id == "sensor.foxcar_km_stand"
      and pp_e.entity_id == "device_tracker.foxcar_parkplatz" and km_e._attr_unique_id == "eintrag1_foxcar_km_stand"
      and pp_e._attr_unique_id == "eintrag1_foxcar_parkplatz" and A.name_in_ha(km_e) == "FOXcar km-Stand"
      and A.name_in_ha(pp_e) == "FOXcar Parkplatz" and km_e._attr_native_unit_of_measurement == "km"
      and km_e._attr_device_class == "distance" and km_e._attr_state_class == "total" and km_e._attr_suggested_display_precision == 1
      and pp_e._attr_entity_category is None and pp_e.source_type == "gps" and pp_e.location_accuracy == 0
      and km_e.should_poll is False and pp_e.should_poll is False,
      [(x.entity_id, getattr(x, "_attr_unique_id", None)) for x in (km_e, pp_e) if x is not None])
vor_start = (km_e.native_value, pp_e.available, pp_e.latitude)
for f in list(A.STARTS):
    f(hass)
t5 = time.time()
geschrieben0 = (getattr(km_e, "geschrieben", 0), getattr(pp_e, "geschrieben", 0))
A.wechsel(hass, FL.TRACKER_ID, A.Zustand("home", {"ignition": False, "odometer": 5602463}, geaendert=t5), t5)
km_nach = (km_e.native_value, getattr(km_e, "geschrieben", 0) - geschrieben0[0])
# seit Stufe 5c2b kommt der Parkplatz nur aus FOXhomes eigenem Stand (hier gesetzt wie in UF43; bis dahin ueber die alten Helfer)
eigen.z = replace(eigen.z, breite="12.5")
eigen._werte_melden()
halb = (pp_e.available, getattr(pp_e, "geschrieben", 0) - geschrieben0[1])
eigen.z = replace(eigen.z, laenge="-33.25")
eigen._werte_melden()
pp_nach = (pp_e.available, pp_e.latitude, pp_e.longitude, pp_e.state, pp_e.state_attributes,
           getattr(pp_e, "geschrieben", 0) - geschrieben0[1])
eigen._werte_melden()
noch_einmal = (getattr(km_e, "geschrieben", 0) - geschrieben0[0], getattr(pp_e, "geschrieben", 0) - geschrieben0[1])
check("UF96 vor dem Start beide ohne Wert (nicht verfuegbar); der km-Stand kommt mit dem Zaehler des Trackers (Versatz hier die "
      "Vorgabe 0), der Parkplatz erst mit beiden Zahlen (eine 0: nicht verfuegbar, wie die alte Vorlage), mit Lage und Genauigkeit als "
      "Attributen; jede schreibt nur bei Aenderung (H18)",
      vor_start == (None, False, None) and km_nach == (5602.5, 1) and halb == (False, 0)
      and pp_nach == (True, 12.5, -33.25, "not_home", {"in_zones": [], "source_type": "gps", "latitude": 12.5, "longitude": -33.25,
                                                       "gps_accuracy": 0}, 1)
      and noch_einmal == (1, 1), (vor_start, km_nach, halb, pp_nach, noch_einmal))
FE_WEG = ("QUELLEN", "VERSATZ_HELFER", "MERKZETTEL", "PARKPLATZ", "merkzettel", "parkplatz")
EIGEN_WEG = ("helfer_uebernommen", "merkzettel_helfer", "parkplatz_helfer", "versatz_helfer", "_helfer_geaendert")
check("UF97 seit Stufe 5c2b fehlen die Namen der alten Helfer und ihres Rueckkanals: im Fahrtenbuch QUELLEN, VERSATZ_HELFER, "
      "MERKZETTEL, PARKPLATZ, merkzettel() und parkplatz(), am eigenen Fahrtenbuch helfer_uebernommen, merkzettel_helfer, "
      "parkplatz_helfer, versatz_helfer und _helfer_geaendert (auch nicht in der Anzeige), im Schatten des Fahrtenbuchs MERK und "
      "ZAHLEN, am Ausfuehrer helfer_schreiben und ausschalten; die Merkzettel sind die 5 Rollen (ohne App wach); Anker, Anker-Zeit, "
      "beide Versaetze und den Akku liest der Kern ohne Entitaet in HA",
      not [n for n in FE_WEG if hasattr(FE, n)] and not [n for n in EIGEN_WEG if hasattr(eigen, n)]
      and "helfer_uebernommen" not in eigen.anzeige() and not [n for n in ("MERK", "ZAHLEN") if hasattr(FE.SF, n)]
      and not [n for n in ("helfer_schreiben", "ausschalten") if hasattr(U.Ausfuehrer, n)] and FE.MERKZETTEL_ROLLEN == FUENF_MERK
      and all(FE.SF.QUELLEN[r] is None for r in ("anker", "anker_zeit", "anzeige_versatz", "akku", "km_versatz")),
      ([n for n in FE_WEG if hasattr(FE, n)], [n for n in EIGEN_WEG if hasattr(eigen, n)], FE.MERKZETTEL_ROLLEN))

# UF98 (16.12.2026, Strecke am EU-Wert): die Punkte des Faktors am eigenen Fahrtenbuch, im Speicher, nach dem Neustart, an den Kern
hass, fb, ab = km_welt()
eu_kommt(hass, 5620, T_KM - 1800)
uf98 = [([list(p) for p in fb.km_punkte], fb.anzeige().get("km_faktor"), fb.anzeige().get("km_punkte"), fb.quellen(T_KM).km_faktor)]
hass.states.werte[FL.TRACKER_ID] = A.Zustand("home", {"odometer": 5702463, "ignition": False}, geaendert=T_KM - 3600)
eu_kommt(hass, 5723, T_KM - 900)  # 100 km Tracker, 103 km EU: Faktor 1,03; der Versatz wird 20,537
uf98.append(([list(p) for p in fb.km_punkte], fb.anzeige().get("km_faktor"), fb.anzeige().get("km_punkte"), fb.quellen(T_KM).km_faktor,
             fb.versatz))
hass.states.werte[FL.TRACKER_ID] = A.Zustand("home", {"odometer": 5714463, "ignition": False}, geaendert=T_KM - 3600)
eu_kommt(hass, 5735, T_KM - 300)  # 12 km weiter, der km-Stand stimmt (5714,463 + 20,537): kein Nachstellen, aber ein Punkt
gesp_98 = copy.deepcopy((A.SPEICHER.get(SPEICHER) or {}).get("km_punkte"))
uf98.append(([list(p) for p in fb.km_punkte], fb.quellen(T_KM).km_faktor, fb.anzeige().get("km_abgleich", {}).get("letzter"),
             fb.probleme()))
for f_ in ab:
    f_()
fb2, ab2 = eigen_start(hass)
fb2.uhr = lambda: T_KM
geladen_98 = ([list(p) for p in fb2.km_punkte], fb2.quellen(T_KM).km_faktor)
fb2.km_abgleich_an = False
aus_98 = fb2.quellen(T_KM).km_faktor
fb2.km_abgleich_an = True
hass.states.werte[FL.ZUENDUNG_ID] = A.Zustand("on", geaendert=T_KM - 120)
eu_kommt(hass, 5740, T_KM - 60)  # mit Zuendung an: kein Punkt
an_98 = [list(p) for p in fb2.km_punkte]
for f_ in ab2:
    f_()
P98 = [[T_KM, 5620.0, 5602.463], [T_KM, 5723.0, 5702.463], [T_KM, 5735.0, 5714.463]]
check("UF98 Strecke am EU-Wert (16.12.2026): jeder EU-Wert im Stand ist ein Punkt (auch wenn der km-Stand stimmt), der erste gibt noch "
      "keinen Faktor, ab 100 km Tracker gilt er (103 durch 100 = 1,03; mit dem dritten 115 durch 112 = 1,0268) und geht mit den Quellen "
      "in den Kern; die Anzeige nennt Faktor und Zahl der Punkte; die Punkte stehen im Speicher, auch ohne Nachstellen; nach dem Neustart "
      "dieselben, mit demselben Faktor; ohne km-Abgleich (Pruefstand der Gegenprobe) kein Faktor; mit Zuendung an kein Punkt",
      uf98[0] == ([P98[0]], None, 1, None) and uf98[1] == (P98[:2], 1.03, 2, 1.03, "20.537")
      and uf98[2][0] == P98 and uf98[2][1] == 1.0268 and (uf98[2][2] or {}).get("grund") == "km-Stand stimmt" and uf98[2][3] == 0
      and gesp_98 == P98 and geladen_98 == (P98, 1.0268) and aus_98 is None and an_98 == P98 and not KM_AUSNAHMEN,
      (uf98, gesp_98, geladen_98, aus_98, an_98, KM_AUSNAHMEN))

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
