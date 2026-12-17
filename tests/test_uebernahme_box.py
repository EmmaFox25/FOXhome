"""Pruefungen fuer 3b Box stellen uebernommen (box_eigen.py, Teil 5 der Uebernahme von FOXcar) gegen die Attrappe.

Teil 5 des Plans docs/uebernahme_foxcar_3_4_vorbereitung_2026-12-03.md, entschieden am 04.12.2026: Mit dem Schalter "Box stellen
uebernehmen" stellt FOXhome die Box selbst wie FOXcores FOXwallbox, nur solange FOXcores "stellt nicht" auf on steht und Zug A an ist
(Verriegelung mit zwei Riegeln). Geprueft wird:

Teil A, der Pruefstand (Box-Schatten, FOXhomes Box, Dienststelle mit Stellbuch und die sechs Entitaeten, verdrahtet wie in __init__.py;
die Welt antwortet wie HA, ocpp und FOXcore und meldet jeden Aufruf wie HA mit call_service): kein Aufruf an die Box, solange "stellt
nicht" nicht on ist; Uebernehmen ohne Umschalten (FOXcores Stand aus dem Schatten, auch die abgesagte Pausewache; gesendet erst beim
naechsten Ereignis); die Bedienung an den Entitaeten eins zu eins; Belege mit dem wahren Ausgang (abgesetzt, fehlgeschlagen mit dem
Fehler, Zeitablauf, ohne Gegenstand, Phase angenommen oder nicht) als Ereignis foxhome_wallbox_stellbefehl und im Stellbuch; der Spiegel
(nur bei Aenderung, nie 0 W); der sofortige Stopp bei off, unavailable, unknown und fehlend, auch mitten in einem Schritt (zweiter
Riegel), und eine Bedienung bei zu (erster Riegel); die Lesesperre nach Start, Neuladen und erneutem Oeffnen; der Not-Aus-Riegel ueber
den Neustart; der Abgleich vor der Rueckgabe; die Wache; der Herzschlag; die Dienststelle fuer 3b (verweigert, verriegelt, ausgelassen,
Zaehler je Teil, Belege); die lokale Schnittstelle der Box (Elli) gegen eine Attrappe der Sitzung, die Anmeldung nirgends.

Teil B, die Integration (async_setup_entry): ausgeschaltet keine Entitaet, keine Plattform ausser sensor, kein Aufruf, kein Speicher;
eingeschaltet die vier Plattformen mit genau den sechs Entitaeten, Katalog und Bedienung fuer die Karte, die Quellenweiche mit 3b; Zug A
aus haelt die Box zu; 3a stellt im Prozess an FOXhomes Box, wenn sie offen ist, sonst wie heute an FOXcore; Start und Pause von Hand an
switch.foxcar_laden setzen den Lademodus wie heute an FOXcores Schalter; Ausschalten gibt zurueck, Neuladen nicht.

Teil C: Zufallslaeufe (feste Saat) mit Bedienungen, Steckerwechseln, FOXcores Aufrufen und "stellt nicht" in allen Lagen, auch mitten
in einem Aufruf: kein Aufruf an Box oder Spiegel, waehrend "stellt nicht" nicht on ist; die Verriegelung folgt dem Schalter sofort.

S3 des Plans zum Abschalten von FOXcore (06.12.2026, UB113-UB126): FOXhome liest die Phase nach jeder Auffrischung selbst an der
Box (nach dem Schritt, als Hintergrundaufgabe, eine Lesung zur Zeit, danach noch einmal, wenn waehrenddessen eine Auffrischung kam),
das Ergebnis durch die Schlange; vor der ersten Lesung die Phase des Stands; eine gescheiterte Lesung heisst leer; der Vergleich mit
FOXcores Phasenwahl im Attribut phase_box (nicht im Recorder, geschrieben sofort bei Aenderung, nie je Lesung); ohne Box-Zugang wie bis S3 an FOXcores Phasenwahl;
die Schnittstelle stellt und liest nacheinander (eine Anmeldung) und zaehlt die Antworten 401; die Zugangsprobe rechnet sie ein.

Neustart bei SuspendedEV (09.12.2026, UB128-UB130): nach einer Pause nimmt die erste Lesung Start/Pause aus dem letzten Befehl
dieser Ladung im Stellbuch (es bleibt in .storage wie der Speicher), danach schaltet der Ladeplan die Box wieder ein; in eine andere
Ladung gilt FOXcores Regel.

Stufe 1 der Gliederung (09.12.2026, UB131): die Einrichtung legt das Geraet der Zentrale an, jede Entitaet steht an einem Geraet, jedes
ausser der Zentrale haengt an ihr (Namen, Klassen und Kennungen aller 55 prueft tests/test_teile.py).

Stufe 2d, Schritt 3c (09.12.2026): Die Box ist ab dem Anmelden offen, gleich wie 'stellt nicht' steht, ohne Zug A und ohne S2
(FOXcores Eintrag); zu ist sie nur nach dem Entladen ("FOXhome entladen", auch mitten in einem Schritt: UB34, UB36). Die Pruefungen der
alten Riegel und des Uebernehmens aus dem Schatten stehen umgekehrt da: jeder Anfang ist neu (eigener Speicher, Lesesperre), Aufrufe
gehen auch bei 'stellt nicht' off, unavailable, unknown oder fehlend an die Box (Teil C zaehlt sie, UB90), EigeneBox nimmt kein zug_a
mehr (UB37). Was oben zu den Riegeln, zum Uebernehmen und zu Zug A steht, galt bis dahin.

Stufe 2d, Schritt 4 (09.12.2026): Kein Spiegel mehr in FOXcores Schieber und Not-Aus, keine Phase mehr von FOXcores Phasenwahl (ohne
Box-Zugang bleibt sie leer) und kein Vergleich der Lesungen mit ihr; ohne eigenen Speicher gelten die Vorgaben (4200 W, kein
Not-Aus-Riegel) statt FOXcores Entitaeten; 3b liefert den Lesern nur noch FOXhomes Werte (vor dem Anmelden den letzten, UB04b); die
Dienststelle laesst FOXcores Not-Aus-Dienst, Schalter und Schieber nicht mehr zu (UB65). Die Pruefungen dazu stehen umgekehrt da
(UB19-UB28, UB44-UB48, UB60, UB87, UB88, UB113, UB114, UB120, UB126); Teil C zaehlt jeden Aufruf an FOXcore als Abweichung (UB90).

Stufe 2d, Schritt 5 (09.12.2026, Teil 5c): Keine Rueckgabe mehr. Das Ausschalten von 'Box stellen uebernehmen' oder Zug A entlaedt nur,
ohne Abgleich des Not-Aus an der Box, ebenso jedes Neuladen (UB86-UB88); zurueckgeben, _abgleichen, RUECKGABE und der erste Riegel vor
jedem Schritt (_verriegelt) sind weg (UB60), UB61-UB63 mit ihnen. Was oben zum Abgleich vor der Rueckgabe, zum ersten Riegel und zum
Ausschalten steht, galt bis dahin.

Stufe 2d, Schritt 8 (10.12.2026, Box): Kein Box-Schatten mehr (tests/test_schatten_box.py ist weg). Die Box gibt es mit der
Ladestation in HA, gleich, was unter 'Box stellen uebernehmen' steht (UB80, UB80a); die Wache hoert selbst auf die
Dienstaufrufe (UB132); die Zugangsprobe wartet ohne FOXcores Phasenwahl (UB105-UB108); die Quellen der Box (Einheit der
Ladeleistung, ocpp geladen) prueft UB133. Was oben zum Box-Schatten steht, galt bis dahin.

Namen beginnen mit "UB". Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_uebernahme_box.py
(UB_LAEUFE=<n> stellt Teil C anders ein.)
"""

from __future__ import annotations

import asyncio
import atexit
import base64
import copy
import importlib
import json
import logging
import os
import random
import shutil
import ssl
import sys
import tempfile
from datetime import datetime, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

BE = importlib.import_module("custom_components.foxhome.box_eigen")
iso = importlib.import_module("custom_components.foxhome.schatten").iso
U = importlib.import_module("custom_components.foxhome.uebernahme")
SEN = importlib.import_module("custom_components.foxhome.sensor")
SW = importlib.import_module("custom_components.foxhome.switch")
NU = importlib.import_module("custom_components.foxhome.number")
BU = importlib.import_module("custom_components.foxhome.button")
SE = importlib.import_module("custom_components.foxhome.select")
EL = importlib.import_module("custom_components.foxhome.elli")
STB = importlib.import_module("custom_components.foxhome.stellbuch")
C = importlib.import_module("custom_components.foxhome.const")
KAT = importlib.import_module("custom_components.foxhome.katalog")
B = importlib.import_module("custom_components.foxhome.kern.box")
L = importlib.import_module("custom_components.foxhome.kern.laden")
ZAHL = 0
FEHLER = []
# Alle Ordner der Pruefungen unter einem, beim Ende entfernt (Teil C legt je Lauf einen an; sonst blieben je Aufruf rund 400
# im Temp-Ordner zurueck)
WURZEL = tempfile.mkdtemp(prefix="foxhome_ub_")
atexit.register(shutil.rmtree, WURZEL, True)

# Namen der Anlage, hier ausgeschrieben (nicht aus box_eigen.py: eine Mutation dort darf die Pruefung nicht mitziehen)
STELLT_NICHT = "switch.foxwallbox_stellt_nicht"
STATUS_FC, WUNSCH_FC, SOLLWERT_FC = "sensor.foxwallbox_status", "switch.foxwallbox_laden", "number.foxwallbox_ladeleistung"
NOTAUS_FC, PHASENWAHL_FC = "switch.foxwallbox_not_aus_stoppen_und_sperren", "select.foxwallbox_phasenwahl"
STECKER, TX, FREIGABE = "sensor.probe_charger_status_connector", "sensor.probe_charger_transaction_id", "input_boolean.probe_wallbox_ladefreigabe"
LADEN_SW, VERF_SW, MERKMALE = "switch.probe_charger_charge_control", "switch.probe_charger_availability", "sensor.probe_charger_features"
EINHEIT = "sensor.probe_charger_timestamp_config_response"
BELEG_FC, BELEG_FH = "foxcore_wallbox_stellbefehl", "foxhome_wallbox_stellbefehl"
LADEMODUS = "input_select.muster20_lademodus"
SECHS = ("sensor.foxcar_box", "switch.foxcar_laden", "switch.foxcar_not_aus", "number.foxcar_ladeleistung", "button.foxcar_ladung_beenden",
         "select.foxcar_phasenwahl")
NUTZER = "nutzer1"
SPEICHER = "foxhome.box"
# Erfundene Zugangsdaten der Box (nie echte; Regel: in Pruefungen nur erfundene Werte)
ADRESSE, BENUTZER, PASSWORT = "box.beispiel.test", "pruefer-x7", "kennwort-erfunden-41"  # riegel: erlaubt (erfundene Zugangsdaten)
T0 = datetime(2026, 12, 6, 14, 0, 7, tzinfo=timezone.utc).timestamp()
GRUND_OFF = "switch.foxwallbox_stellt_nicht ist off"
WELT = {STECKER: "Available", TX: "0", FREIGABE: "off", LADEN_SW: "off", VERF_SW: "on", MERKMALE: "CORE|FW|SMART|RES|REM|AUTH",
        EINHEIT: ("2026-11-20T17:00:00+00:00", {"ChargingScheduleAllowedChargingRateUnit": "Power"}), STATUS_FC: "Frei",
        WUNSCH_FC: "unavailable", SOLLWERT_FC: "4200.0", NOTAUS_FC: "off", PHASENWAHL_FC: "3-phasig", STELLT_NICHT: "off"}
# Was 3a (Teil B) in HA liest: wie in tests/test_uebernahme_laden.py, alle 3 Automationen aus
WELT_3A = {"sensor.muster20_ladestand_geschatzt": "52.0", "sensor.muster04_soll_ladezustand": "80", "number.foxcore_foxevvc_ziel_soc": "75.0",
           "input_number.muster20_punkte_je_kwh": "0.95", "input_number.muster20_akku_netto": "77.0",
           "input_text.muster20_seit_ladung_intern": '{"ab":"2026-11-28T21:59:27+01:00","s":70.0,"km":8,"kwh":3.4,"n":2}',
           "input_number.muster20_vorklima_vorlauf": "17.0", "input_boolean.muster20_vorklima_1": "off",
           "input_datetime.muster20_vorklima_1_zeit": "06:10:00",
           "input_text.muster20_vorklima_1_tage": "", "input_boolean.muster20_vorklima_2": "off", "input_datetime.muster20_vorklima_2_zeit": "07:30:00",
           "input_text.muster20_vorklima_2_tage": "67", "input_button.muster20_nachladen": "2026-12-05T10:00:00+00:00", LADEMODUS: "offen",
           "input_boolean.muster20_ladefrage_gestellt": "off", "input_text.muster20_vorklima_merker": "",
           "input_number.muster20_ladeleistung_vorher": "11000.0",
           "sensor.muster20_ladeziel": "80", "automation.muster20_ladeplan_frage_beim_anstecken": "off",
           "automation.muster20_vorklimatisierung_mit_hausstrom": "off",
           "automation.muster20_nachladen_auf_den_stand_nach_der_letzten_ladung": "off",
           "automation.muster20_laden_am_ladeziel_pausieren": "off"}


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{str(detail)[:1200]}]" if detail else ""))


LOG = []


class Mitschrift(logging.Handler):
    def emit(self, record):
        LOG.append((record.name, record.levelno, record.getMessage()))


for _modul in (BE, U, EL, STB):
    logging.getLogger(_modul.__name__).addHandler(Mitschrift(logging.DEBUG))
    logging.getLogger(_modul.__name__).setLevel(logging.DEBUG)


def aufraeumen(speicher=None):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.TAKTE, A.ORTSZEITEN, A.KOORDINATOREN,
                  A.SPAETER):
        liste.clear()
    A.SPEICHER.clear()
    A.AUSSTEHEND.clear()
    LOG.clear()
    if speicher:
        A.SPEICHER.update(copy.deepcopy(speicher))


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def frueher_gespeichert(lademodus=None, ladefrage=None, t=T0 - 3600):
    """Seit Stufe 5c2b (12.12.2026): Was bis dahin HAs Helfer beim ersten Start gaben (den Lademodus fuer FOXhomes Einstellungen des
    Autos, die offene Frage fuer 3a), steht im Speicher wie nach einem frueheren Lauf; FOXhome liest die Helfer nicht mehr."""
    sp = {}
    if lademodus is not None:
        sp["foxhome.foxcar_einstellungen"] = {"werte": {"lademodus": lademodus}, "geaendert": {"lademodus": t}}
    if ladefrage is not None:
        sp["foxhome.laden"] = {"uebernommen": True, "seit": iso(t), "ladeziel": "80",
                               "merker": {"ladefrage": ladefrage, "vk_merker": "", "leistung_vorher": None}}
    return sp


class Hass(A.Hass):
    """Die Attrappe mit HAs eager Aufgaben (HA 2026.10): in einer laufenden Schleife laeuft eine neue Aufgabe sofort bis zu ihrem ersten
    Warten; ohne Schleife laeuft sie hier zu Ende."""

    def async_create_task(self, ziel, name=None, eager_start=True):
        self.aufgaben.append(name or getattr(ziel, "__name__", "aufgabe"))
        try:
            schleife = asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(ziel)
        return asyncio.Task(ziel, loop=schleife, eager_start=True)

    def async_create_background_task(self, ziel, name, eager_start=True):
        """Die Lesung der Phase (S3): wie async_create_task eager, der Name eigens vermerkt."""
        self.hintergrund.append(name)
        try:
            schleife = asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(ziel)
        return asyncio.Task(ziel, loop=schleife, eager_start=True)


class Welt(A._Dienste):
    """HAs Dienste: zeichnet jeden Aufruf auf (Kontext, blocking und der Zustand von "stellt nicht" in dem Moment), meldet ihn wie HA
    (call_service vor dem Aufruf) und tut, was HA, ocpp und FOXcore darauf tun. Eine Pruefung kann werfen, schlafen (Zeitablauf) oder
    mitten im Aufruf etwas tun lassen."""

    def __init__(self, anlage):
        super().__init__()
        self.anlage = anlage
        self.gerufen = []
        self.werfen = {}  # (domain, dienst, ziel) -> Ausnahme
        self.schlafen = {}  # (domain, dienst, ziel) -> Sekunden
        self.waehrend = []  # je Aufruf eine Handlung nach der Meldung und vor der Wirkung
        self.angemeldet |= {("ocpp", "set_charge_rate"), ("foxcore", "wallbox_notaus")}

    async def async_call(self, domain, dienst, daten=None, blocking=False, context=None, **schluessel):
        a = self.anlage
        daten = dict(daten or {})
        ziel = daten.get("entity_id", daten.get("devid"))
        sn = a.hass.states.get(STELLT_NICHT)
        self.aufrufe.append(((domain, dienst, daten), dict(schluessel, blocking=blocking, context=context)))
        self.gerufen.append({"dienst": (domain, dienst, copy.deepcopy(daten)), "kontext": context, "blocking": blocking,
                             "zeit": a.uhr[0], "stellt_nicht": None if sn is None else sn.state})
        e = A.Ereignis({"domain": domain, "service": dienst, "service_data": daten}, a.uhr[0], getattr(context, "id", None))
        e.context.user_id = getattr(context, "user_id", None)
        e.context.parent_id = getattr(context, "parent_id", None)
        a.hass.bus.feuern("call_service", e)
        if self.waehrend:
            self.waehrend.pop(0)()
        if (domain, dienst, ziel) in self.schlafen:
            await asyncio.sleep(self.schlafen[(domain, dienst, ziel)])
        if (domain, dienst, ziel) in self.werfen:
            raise self.werfen[(domain, dienst, ziel)]
        a.wirken(domain, dienst, daten, context)


def stand_von(x):
    if isinstance(x, SEN.FoxcarBox):
        return (x.available, x.native_value, json.dumps(x.extra_state_attributes, sort_keys=True, default=str))
    return (x.available, x._box.anzeige.get(x.SCHLUESSEL))


class Anlage:
    """HA (Attrappe) mit der Box, FOXcores FOXwallbox und der Welt."""

    def __init__(self, werte=None, t=T0, mit_3a=False, foxcore=None):
        self.uhr = [t]
        self.ordner = tempfile.mkdtemp(prefix="anlage_", dir=WURZEL)
        self.hass = Hass(self.ordner)
        self.hass.config.components = {"ocpp", "foxcore"}
        # FOXcores Eintrag wie auf der Anlage (aktiv); S2: ohne ihn (geloescht) oder deaktiviert waere die Box auch ohne "stellt nicht" offen
        self.hass.fremde_eintraege = {"foxcore": [A.Eintrag("fc1")] if foxcore is None else list(foxcore)}
        self.welt = Welt(self)
        self.hass.services = self.welt
        basis = dict(WELT, **WELT_3A) if mit_3a else dict(WELT)
        for eid, w in dict(basis, **(werte or {})).items():
            if w is None:
                continue
            wert, attr = w if isinstance(w, tuple) else (w, None)
            self.hass.states.werte[eid] = A.Zustand(wert, attr, geaendert=t - 3600)
        self.nr = 0

    def zeit(self, t=None):
        if t is not None:
            self.uhr[0] = t
        return self.uhr[0]

    def setzen(self, eid, wert, t=None, mensch=False, kontext=None):
        t = self.zeit(t)
        self.nr += 1
        alt = self.hass.states.get(eid)
        z = A.Zustand(wert, alt.attributes if alt is not None else {}, geaendert=t, kontext=kontext or f"aussen{self.nr}")
        if mensch:
            z.context.user_id = NUTZER
        A.wechsel(self.hass, eid, z, t)

    def entfernen(self, eid, t=None):
        t = self.zeit(t)
        alt = self.hass.states.werte.pop(eid, None)
        e = A.Ereignis({"entity_id": eid, "old_state": alt, "new_state": None}, t)
        for ids, aktion in list(A.ZUSTANDSHOERER):
            if eid in ids:
                aktion(e)

    def auffrischen(self, wort, t=None):
        """FOXcores Auffrischung: sensor.foxwallbox_status (gewechselt oder nur gemeldet)."""
        t = self.zeit(t)
        alt = self.hass.states.get(STATUS_FC)
        if alt is not None and alt.state == wort:
            A.melden(self.hass, STATUS_FC, t)
        else:
            self.setzen(STATUS_FC, wort, t)

    def fremd(self, domain, dienst, daten, t=None, mensch=False, automation=False):
        """Ein Aufruf eines anderen (FOXcore, ein Mensch, eine Automation): HA meldet ihn (call_service), dann wirkt er."""
        t = self.zeit(t)
        self.nr += 1
        e = A.Ereignis({"domain": domain, "service": dienst, "service_data": dict(daten)}, t, f"fremd{self.nr}")
        if mensch:
            e.context.user_id = NUTZER
        if automation:
            e.context.parent_id = "ausloeser1"
        self.hass.bus.feuern("call_service", e)
        self.wirken(domain, dienst, dict(daten), None)

    def beleg_fc(self, grund, t=None):
        t = self.zeit(t)
        self.hass.bus.feuern(BELEG_FC, A.Ereignis({"at_utc": "x", "wunsch_laden": None, "wunsch_watt": None, "wunsch_phase": None,
                                                    "weg": "keiner", "ergebnis": "ohne_gegenstand", "quelle": "hand", "grund": grund,
                                                    "vorgang": "fc-v1", "box_status": None, "box_transaktion": 0}, t))

    def umschalten(self, an, t=None):
        """FOXcores Schalter "stellt nicht", wie FOXcore ihn umlegt: erst der Umschalt-Beleg, dann der Schalter."""
        t = self.zeit(t)
        self.beleg_fc("FOXwallbox stellt nicht: %s - Pruefung" % ("an" if an else "aus"), t)
        self.setzen(STELLT_NICHT, "on" if an else "off", t + 0.01, mensch=True)

    def wirken(self, domain, dienst, daten, kontext):
        """Was HA, ocpp und FOXcore auf einen Aufruf tun (den Stecker und die Ladung stellt die Pruefung)."""
        kid = getattr(kontext, "id", None)
        eid = daten.get("entity_id")
        alt = self.hass.states.get(eid) if isinstance(eid, str) else None
        if domain in ("switch", "input_boolean") and dienst in ("turn_on", "turn_off"):
            neu = "on" if dienst == "turn_on" else "off"
            if alt is not None and alt.state in ("on", "off") and alt.state != neu:
                self.setzen(eid, neu, kontext=kid)
        elif domain == "number" and dienst == "set_value":
            if alt is not None and alt.state not in ("unavailable", "unknown") and float(alt.state) != float(daten["value"]):
                self.setzen(eid, str(float(daten["value"])), kontext=kid)
        elif domain == "input_select" and dienst == "select_option":
            if alt is not None and alt.state != daten.get("option"):
                self.setzen(eid, str(daten.get("option")), kontext=kid)
        elif domain == "foxcore" and dienst == "wallbox_notaus":
            neu = "on" if daten.get("aktiv") else "off"
            fc = self.hass.states.get(NOTAUS_FC)
            if fc is not None and fc.state != neu:
                self.setzen(NOTAUS_FC, neu, kontext=kid)

    def takt(self, t=None):
        self.zeit(t)
        self.box._takt()

    def minute(self, t):
        self.zeit(t)
        for f, _sekunde in list(A.MINUTEN):
            if getattr(f, "__self__", None) is self.box:
                f(datetime.fromtimestamp(t, tz=timezone.utc))

    def wecker(self):
        return sorted(w[0].timestamp() for w in A.WECKER if w[2] and getattr(w[1], "__self__", None) is self.box)

    def wecken(self, t):
        for w in sorted((w for w in A.WECKER if w[2] and getattr(w[1], "__self__", None) is self.box and w[0].timestamp() <= t + 1e-9),
                        key=lambda w: w[0]):
            if w[2]:
                w[2] = False
                self.zeit(w[0].timestamp())
                w[1](w[0])

    def gerufen(self, ab=0):
        return [g["dienst"] for g in self.welt.gerufen[ab:]]

    def belege(self, ab=0):
        return [d for a, d in self.hass.bus.gefeuert if a == BELEG_FH][ab:]


class Stand(Anlage):
    """Der Pruefstand: FOXhomes Box, Dienststelle (Verriegelung, Stellbuch, Elli) und die sechs Entitaeten, verdrahtet wie in __init__.py
    (bis Stufe 2d, Schritt 8 dazu der Box-Schatten, nach der Box angemeldet); jedes Schreiben einer Entitaet wird mitgeschrieben."""

    def __init__(self, werte=None, speicher=None, elli="attrappe", t=T0, foxcore=None):
        """`elli`: die lokale Schnittstelle der Box; ohne Angabe eine ElliAttrappe (sie liest threePhase wie FOXcores Phasenwahl in
        WELT), None: kein Box-Zugang eingetragen."""
        aufraeumen(speicher)
        super().__init__(werte, t, foxcore=foxcore)
        self.aus = U.Ausfuehrer(self.hass)
        self.box = BE.EigeneBox(self.hass, self.aus, uhr=lambda: self.uhr[0])
        self.aus.stellbuch = STB.Stellbuch(os.path.join(self.ordner, ".storage", STB.DATEI))  # vor dem Speicher, wie in __init__.py
        asyncio.run(self.box.vorbereiten())
        self.aus.verriegelung = self.box.verriegelung
        self.aus.elli = ElliAttrappe() if elli == "attrappe" else elli
        self.ab = list(self.box.anmelden())
        self.sensor = SEN.FoxcarBox(self.box, "eintrag1")
        self.laden = SW.FoxcarLaden(self.box, "eintrag1")
        self.notaus = SW.FoxcarNotAus(self.box, "eintrag1")
        self.leistung = NU.FoxcarLadeleistung(self.box, "eintrag1")
        self.beenden = BU.FoxcarLadungBeenden(self.box, "eintrag1")
        self.phase = SE.FoxcarPhasenwahl(self.box, "eintrag1")
        self.sechs = [self.sensor, self.laden, self.notaus, self.leistung, self.beenden, self.phase]
        self.schriebe = {}
        for x in self.sechs:
            liste = self.schriebe.setdefault(x._attr_unique_id, [])
            x.async_write_ha_state = (lambda x=x, liste=liste: liste.append(stand_von(x)))
            asyncio.run(x.async_added_to_hass())

    def bedienen(self, x, methode, *argumente, mensch=True):
        """Eine Bedienung an einer Entitaet wie HA: der Kontext des Aufrufs steht an der Entitaet (ein Mensch: user_id)."""
        x._context = A.Context(user_id=NUTZER if mensch else None)
        asyncio.run(getattr(x, methode)(*argumente))

    def h18(self):
        """Regel H18: die fuenf Bedienentitaeten schreiben nur bei einer Aenderung (der Sensor schreibt dazu den Herzschlag)."""
        doppelt = []
        for x in self.sechs[1:]:
            liste = self.schriebe[x._attr_unique_id]
            doppelt += [(x._attr_unique_id, a) for a, b in zip(liste, liste[1:]) if a == b]
        return doppelt

    def entladen(self):
        asyncio.run(self.box.abschluss())
        for f in self.ab:
            f()
        for x in self.sechs:
            for f in x.__dict__.get("_beim_entfernen", []):
                f()


class ElliAttrappe:
    """Die lokale Schnittstelle der Box: antwortet beim Setzen der Reihe nach (True, False oder eine Ausnahme) und merkt sich die Werte;
    seit S3 auch beim Lesen: der Reihe nach `lesungen` (ein Zustand, None fuer eine gescheiterte Lesung mit `fehler` als letzter_fehler,
    oder eine Ausnahme), danach der Zustand des Relais (angenommene Werte stellen es um, wie an der Box)."""

    def __init__(self, antworten=None, lesungen=None, relais="threePhase"):
        self.antworten = list(antworten or [])
        self.gesetzt = []
        self.lesungen = list(lesungen or [])
        self.relais = relais
        self.gelesen = 0
        self.letzter_fehler = None
        self.abgelaufen = 0
        self.fehler = "Box nicht erreichbar (TimeoutError)"

    async def phase_setzen(self, wert):
        self.gesetzt.append(wert)
        a = self.antworten.pop(0) if self.antworten else True
        if isinstance(a, BaseException):
            raise a
        if a:
            self.relais = wert
        return a

    async def phase_lesen(self, neu_anmelden=True):
        self.gelesen += 1
        a = self.lesungen.pop(0) if self.lesungen else zustand_relais(self.relais)
        if isinstance(a, BaseException):
            raise a
        self.letzter_fehler = None if a is not None else self.fehler
        return a


def zustand_relais(wert, relais=None):
    """Die Antwort der Box auf GET (elli.phase_lesen): value, currentState, mode, limitationReason."""
    return {"value": wert, "currentState": relais or wert, "mode": "manual", "limitationReason": ""}


def profil(tx, watt):
    return ("ocpp", "set_charge_rate", {"devid": "charger", "conn_id": 1, "custom_profile": B.tx_profil(tx, watt)})


def ohne_zeit(beleg):
    return {k: v for k, v in beleg.items() if k != "at_utc"}


# ==============================================================================================================
# Teil A
# ==============================================================================================================
# UB01-UB04 Anmeldung; "stellt nicht" off beim Start: zu, nichts geht hinaus
st = Stand(elli=ElliAttrappe())
box, aus = st.box, st.aus
hoert = {}
for _ids, _aktion in A.ZUSTANDSHOERER:
    if getattr(_aktion, "__self__", None) is box:
        hoert[_aktion.__name__] = set(_ids)
check("UB01 Anmeldung: Steckerstatus und Transaktion, der 30-s-Takt und die volle Minute (Herzschlag); seit Stufe 2d kein Lauscher auf "
      "'stellt nicht' mehr (bis dahin schloss er die Verriegelung), seit Schritt 4 keiner auf FOXcores Phasenwahl (bis dahin ohne "
      "Box-Zugang die Phase, UB113)",
      hoert == {"_quelle": {STECKER, TX}}
      and [i.total_seconds() for _h, f, i in A.TAKTE if getattr(f, "__self__", None) is box] == [30.0]
      and [s for f, s in A.MINUTEN if getattr(f, "__self__", None) is box] == [0], (hoert, A.TAKTE, A.MINUTEN))
check("UB02 seit Stufe 2d offen beim Start, auch mit 'stellt nicht' off (bis dahin zu, bis FOXcore den Schalter an legte): neu wie "
      "FOXcores Modulinstanz mit Lesesperre, ohne eigenen Speicher mit der Vorgabe 4200 W (bis Schritt 4 aus FOXcores Schieber, UB47), "
      "Phase gelesen; kein Aufruf, kein Beleg; verfuegbar (Start/Pause und Ladung beenden erst mit dem Auto), kein Grund am Sensor; ohne "
      "Zaehler fuer Schliessen und Uebernehmen (bis Stufe 2d, Schritt 8 nannte der Box-Schatten dazu die Uebernahme)",
      box.offen is True and box.grund is None and box.verriegelung() is None and box.anfang == "neu" and box.z.anlauf is True
      and box.z.laden is False and box.z.sollwert_w == 4200.0 and box.z.phase_angefordert == "threePhase"
      and st.welt.gerufen == [] and st.belege() == [] and [x.available for x in st.sechs] == [True, False, True, True, False, True]
      and st.sensor.extra_state_attributes["verriegelung"] == "offen" and st.sensor.extra_state_attributes["grund"] is None
      and box.zaehler["oeffnungen"] == 1 and "schliessungen" not in box.zaehler and "uebernommen" not in box.zaehler,
      (box.offen, box.grund, box.anfang, [x.available for x in st.sechs], st.welt.gerufen))
# Ein Handgriff hebt die Lesesperre auf (Pause: die Leistung nur gemerkt); dann Einstecken und Ladung eroeffnet. Seit Stufe 2d stellt hier
# FOXhome, was bis dahin FOXcore stellte, solange die Verriegelung zu war (Anzeige ein, RemoteStart, Nachzug 0 W)
st.zeit(T0 + 5)
st.bedienen(st.leistung, "async_set_native_value", 4200.0)
st.setzen(STECKER, "Preparing", T0 + 10)
st.setzen(TX, "7", T0 + 12)
st.takt(T0 + 14)
check("UB03 seit Stufe 2d stellt FOXhome von Beginn an: nach dem Handgriff (Pause, gemerkt) beim Einstecken Anzeige ein und RemoteStart, "
      "zur Ladung 0 W (Nachzug), je mit eigenem Kontext ohne Mensch und belegt; keine Wache: sie erkennt die Aufrufe als eigene (bis Stufe "
      "2d, Schritt 8 zaehlte der Box-Schatten sie)",
      [g["dienst"] for g in st.welt.gerufen] == [("input_boolean", "turn_on", {"entity_id": FREIGABE}),
                                                 ("switch", "turn_on", {"entity_id": LADEN_SW}), profil(7, 0)]
      and all(g["kontext"] is not None and g["kontext"].user_id is None and aus.ist_eigen(g["kontext"].id) for g in st.welt.gerufen)
      and [(b["quelle"], b["ergebnis"], b["vorgang"]) for b in st.belege()] == [
          ("hand", "ohne_gegenstand", f"{box.kennung}-v1"), ("einstecken", "abgesetzt", f"{box.kennung}-v2"),
          ("nachzug", "abgesetzt", f"{box.kennung}-v3")]
      and box.z.anlauf is False and box.zaehler["wache"] == 0 and aus.stellbuch.zahl() == 3,
      (st.gerufen(), st.belege(), box.zaehler))
check("UB04 3b liefert den Lesern FOXhomes Werte von Beginn an (bis Stufe 2d FOXcores, solange FOXcore stellte)",
      box.erzeuger.quelle() == "foxhome" and box.erzeuger.geliefert("wort").zustand == st.sensor.native_value == "Bereit",
      (box.erzeuger.quelle(), st.sensor.native_value))


class BoxFuer3b:
    """Nur was Erzeuger3b von der Box liest: offen, die Anzeige und die Uhr."""

    def __init__(self):
        self.offen, self.anzeige, self.uhr = False, {"wort": "Bereit", "laden": False, "sollwert": 4200.0}, lambda: T0


b3 = BoxFuer3b()
e3 = BE.Erzeuger3b(b3)
gesehen_3b = []
e3.abonnieren(lambda wert, alt, neu, _t: gesehen_3b.append((wert, None if alt is None else alt.zustand, neu.zustand)))


def zustand_3b(wert):
    w = e3.geliefert(wert)
    return None if w is None else w.zustand


vorher_3b = (e3.quelle(), e3.geliefert("wort"))
e3.melden()
leer_3b = list(gesehen_3b)
b3.offen = True
e3.melden()
offen_3b = (e3.quelle(), zustand_3b("wort"), zustand_3b("wunsch"), zustand_3b("sollwert"), list(gesehen_3b))
b3.offen = False
b3.anzeige = {"wort": "Laedt", "laden": True, "sollwert": 6900.0}
e3.melden()
halten_3b = (e3.quelle(), zustand_3b("wort"), len(gesehen_3b))
check("UB04b 3b als Erzeuger (seit Stufe 2d, Schritt 4 ohne FOXcore): vor dem Anmelden haelt er (ohne letzten Wert keiner, keine "
      "Meldung), angemeldet FOXhomes Werte als Text wie HA (Status, Wunsch an oder aus, Sollwert), je Wechsel eine Meldung an die "
      "Abonnenten; ginge die Box wieder zu, hielte er den letzten Wert",
      vorher_3b == ("halten", None) and leer_3b == [] and offen_3b[:4] == ("foxhome", "Bereit", "off", "4200.0")
      and offen_3b[4] == [("wort", None, "Bereit"), ("wunsch", None, "off"), ("sollwert", None, "4200.0")]
      and halten_3b == ("halten", "Bereit", 3), (vorher_3b, leer_3b, offen_3b, halten_3b))

# UB10-UB15 das Auto laedt trotz Pause, die Pausewache. Bis Stufe 2d plante sie hier FOXcores Stand, und FOXhome uebernahm ihn beim Oeffnen
# (auch die abgesagte Pausewache); seit 2d plant sie FOXhomes eigener Stand
st.setzen(STECKER, "Charging", T0 + 15)  # das Auto laedt trotz Pause: der Kern plant die Pausewache (10 s)
st.takt(T0 + 16)
check("UB10 seit Stufe 2d nimmt FOXhome keinen fremden Stand mehr (bis dahin FOXcores aus dem Schatten, Anfang 'uebernommen'): der Anfang "
      "bleibt 'neu' mit eigener Kennung, die Box ging nie zu",
      box.anfang == "neu" and box.z.kennung == box.kennung and box.letzter_riegel["offen"] is True and box.zaehler["oeffnungen"] == 1
      and not hasattr(box, "_fc_gestellt") and not hasattr(box, "zug_a"), (box.anfang, box.letzter_riegel, box.zaehler))
check("UB11 die Pausewache plant FOXhomes eigener Stand: laedt das Auto trotz Pause, geht 0 W nach 10 s erneut hinaus (Wecker), bis dahin "
      "kein Aufruf", box.z.pausewache_bis == T0 + 25 and st.wecker() == [T0 + 25] and len(st.welt.gerufen) == 3,
      (box.z.pausewache_bis, st.wecker(), st.gerufen()))
check("UB12 die sechs Entitaeten zeigen FOXhomes Stand: Laedt, Pause, 4200 W, kein Not-Aus, 3-phasig",
      all(x.available for x in st.sechs) and st.sensor.native_value == "Laedt" and st.laden.is_on is False
      and st.leistung.native_value == 4200.0 and st.notaus.is_on is False and st.phase.current_option == "3-phasig",
      ([x.available for x in st.sechs], st.sensor.native_value))
check("UB13 3b liefert den Lesern FOXhomes Werte von Beginn an (bis Stufe 2d, Schritt 8 nannte der Box-Schatten dazu die Uebernahme)",
      box.erzeuger.quelle() == "foxhome" and box.erzeuger.geliefert("wort").zustand == "Laedt", box.erzeuger.quelle())
n0, b0 = len(st.welt.gerufen), len(st.belege())
st.wecken(T0 + 25)
g = st.welt.gerufen[n0:]
bel = st.belege(b0)
check("UB14 die Pausewache schickt 0 W in die offene Ladung, blockierend mit eigenem Kontext (kein Mensch), seit Stufe 2d auch mit "
      "'stellt nicht' off; die Wache erkennt den Aufruf als FOXhomes eigenen",
      [x["dienst"] for x in g] == [profil(7, 0)] and g[0]["blocking"] is True and g[0]["kontext"] is not None
      and g[0]["kontext"].user_id is None and g[0]["stellt_nicht"] == "off" and aus.ist_eigen(g[0]["kontext"].id)
      and box.zaehler["wache"] == 0 and st.wecker() == [T0 + 35], (st.gerufen(n0), box.zaehler, st.wecker()))
check("UB15 der Beleg mit dem wahren Ausgang, Feld fuer Feld wie FOXcores (Ereignis foxhome_wallbox_stellbefehl), und dieselbe Zeile im "
      "Stellbuch",
      len(bel) == 1 and bel[0]["at_utc"] == iso(T0 + 25) and bel[0]["weg"] == "ocpp" and bel[0]["ergebnis"] == "abgesetzt"
      and bel[0]["quelle"] == "nachzug" and bel[0]["wunsch_laden"] == "aus" and bel[0]["wunsch_watt"] == 0.0
      and bel[0]["box_status"] == "Charging" and bel[0]["box_transaktion"] == 7 and bel[0]["vorgang"] == f"{box.kennung}-v4"
      and str(bel[0]["grund"]).startswith("Pausewache: die Box laedt trotz Pause, 0 W erneut (Versuch 1 von 3)")
      and set(bel[0]) == set(STB.SPALTEN) and aus.stellbuch.zahl() == 4
      and aus.stellbuch.letzte(1)[0] == {k: bel[0][k] for k in STB.SPALTEN},
      (bel, aus.stellbuch.letzte(1)))

# UB20-UB29 Bedienung an den Entitaeten eins zu eins, Belege, der Spiegel
n0, b0 = len(st.welt.gerufen), len(st.belege())
st.zeit(T0 + 26)
st.bedienen(st.laden, "async_turn_on")
check("UB20 Start von Hand an switch.foxcar_laden: die Grenze in die offene Ladung (Sollwert 4200 W, gerastert 4140 W, Phase bleibt), "
      "Beleg ein/abgesetzt/hand; der Schalter zeigt Start",
      st.gerufen(n0) == [profil(7, 4140)] and [ohne_zeit(b) for b in st.belege(b0)] == [{
          "wunsch_laden": "ein", "wunsch_watt": 4140.0, "wunsch_phase": None, "weg": "ocpp", "ergebnis": "abgesetzt", "quelle": "hand",
          "grund": st.belege(b0)[0]["grund"], "vorgang": f"{box.kennung}-v5", "box_status": "Charging", "box_transaktion": 7}]
      and st.belege(b0)[0]["grund"].startswith("abgesetzt, Ergebnis unbekannt: TxProfile 4140 W in Transaktion 7")
      and st.laden.is_on is True and box.z.laden is True, (st.gerufen(n0), st.belege(b0)))
n0, b0 = len(st.welt.gerufen), len(st.belege())
st.zeit(T0 + 30)
st.bedienen(st.leistung, "async_set_native_value", 6900.0)
check("UB21 Ladeleistung von Hand: die Grenze geht hinaus (eigener Kontext), sonst nichts; seit Stufe 2d, Schritt 4 kein Spiegel mehr in "
      "FOXcores Schieber (er bleibt auf 4200 W, ohne Zaehler)",
      st.gerufen(n0) == [profil(7, 6900)] and aus.ist_eigen(st.welt.gerufen[-1]["kontext"].id)
      and st.hass.states.get(SOLLWERT_FC).state == "4200.0" and box.z.sollwert_w == 6900.0 and st.leistung.native_value == 6900.0
      and not [k for k in box.zaehler if k.startswith("spiegel")] and [b["ergebnis"] for b in st.belege(b0)] == ["abgesetzt"],
      (st.gerufen(n0), st.belege(b0)))
n0 = len(st.welt.gerufen)
st.zeit(T0 + 31)
st.bedienen(st.leistung, "async_set_native_value", 6900.0)
st.takt(T0 + 31.5)
check("UB22 derselbe Sollwert noch einmal: die Grenze wie bei FOXcore; der Takt sendet nichts",
      st.gerufen(n0) == [profil(7, 6900)] and box.z.sollwert_w == 6900.0, st.gerufen(n0))
n0, b0 = len(st.welt.gerufen), len(st.belege())
st.zeit(T0 + 32)
asyncio.run(box.bedienen_warten("leistung", 0.0))
st.takt(T0 + 32.5)
check("UB23 0 W (im Prozess, wie 3a): 0 W in die offene Ladung (bis Stufe 2d, Schritt 4 nie 0 W in FOXcores Schieber, seitdem nichts)",
      st.gerufen(n0) == [profil(7, 0)] and st.hass.states.get(SOLLWERT_FC).state == "4200.0" and box.z.sollwert_w == 0.0
      and [(b["wunsch_watt"], b["ergebnis"]) for b in st.belege(b0)] == [(0.0, "abgesetzt")], (st.gerufen(n0), st.belege(b0)))
n0 = len(st.welt.gerufen)
st.zeit(T0 + 33)
asyncio.run(box.bedienen_warten("leistung", 1000.0))
check("UB24 1000 W: unter der kleinsten Stufe 0 W in die Ladung; der Takt danach hebt den Sollwert auf 1380 W wie FOXcore (bis Stufe 2d, "
      "Schritt 4 spiegelte FOXhome erst dann)",
      st.gerufen(n0) == [profil(7, 0)] and box.z.sollwert_w == 1380.0 and st.hass.states.get(SOLLWERT_FC).state == "4200.0",
      st.gerufen(n0))
n0 = len(st.welt.gerufen)
st.fremd("number", "set_value", {"entity_id": SOLLWERT_FC, "value": 6210.0}, T0 + 34, mensch=True)
st.takt(T0 + 34.5)
zwischen = st.gerufen(n0)
st.zeit(T0 + 36)
asyncio.run(box.bedienen_warten("leistung", 4200.0))
check("UB19 verstellt jemand FOXcores Schieber, folgt FOXhome ihm nicht und schreibt nie hinein (bis Stufe 2d, Schritt 4 schrieb der "
      "Spiegel nur FOXhomes eigene Aenderungen); ein neuer eigener Sollwert geht nur an die Box",
      zwischen == [] and box.z.sollwert_w == 4200.0 and st.gerufen(n0) == [profil(7, 4140)]
      and st.hass.states.get(SOLLWERT_FC).state == "6210.0", (zwischen, st.gerufen(n0)))
n0, b0 = len(st.welt.gerufen), len(st.belege())
st.zeit(T0 + 40)
st.bedienen(st.phase, "async_select_option", "1-phasig")
st.zeit(T0 + 41)
st.elli_vorher = list(aus.elli.gesetzt)
aus.elli.antworten = [False]
st.bedienen(st.phase, "async_select_option", "Automatik")
check("UB25 Phasenwahl von Hand ueber die lokale Schnittstelle (kein Dienst in HA): angenommen -> rest/abgesetzt; nicht angenommen -> "
      "rest/fehlgeschlagen mit FOXcores Text",
      st.gerufen(n0) == [] and aus.elli.gesetzt == ["onePhase", "automatic"]
      and [(b["weg"], b["ergebnis"], b["wunsch_phase"], b["grund"]) for b in st.belege(b0)] == [
          ("rest", "abgesetzt", "onePhase", None),
          ("rest", "fehlgeschlagen", "automatic", "Box hat die Umschaltung nicht angenommen - auch der Wiederholversuch nicht")]
      and aus.je_teil["3b"]["ausgefuehrt"] >= 1, (st.gerufen(n0), st.belege(b0), aus.elli.gesetzt))
n0, b0 = len(st.welt.gerufen), len(st.belege())
st.zeit(T0 + 50)
st.bedienen(st.beenden, "async_press")
check("UB26 Ladung beenden von Hand: RemoteStop auf den Ladeschalter der Box, Beleg abgesetzt; die Wache erkennt den eigenen Aufruf",
      st.gerufen(n0) == [("switch", "turn_off", {"entity_id": LADEN_SW})]
      and [(b["weg"], b["ergebnis"], b["quelle"], b["wunsch_laden"]) for b in st.belege(b0)] == [("ocpp", "abgesetzt", "hand", "aus")]
      and st.belege(b0)[0]["grund"].startswith("Ladung beenden: RemoteStop auf switch.probe_charger_charge_control")
      and box.zaehler["wache"] == 0, (st.gerufen(n0), st.belege(b0)))
st.setzen(TX, "0", T0 + 52)
st.setzen(STECKER, "Finishing", T0 + 52.5)
n0, b0 = len(st.welt.gerufen), len(st.belege())
fehler_vorher = aus.je_teil["3b"]["fehler"]
st.welt.werfen[("switch", "turn_off", VERF_SW)] = RuntimeError("Box antwortet nicht")
st.zeit(T0 + 60)
st.bedienen(st.notaus, "async_turn_on")
st.welt.werfen.clear()
check("UB27 Not-Aus von Hand eins zu eins: RemoteStop (ohne Ladung: ohne Gegenstand), dann ChangeAvailability; wirft HA, steht der "
      "Fehler im Beleg (fehlgeschlagen); seit Stufe 2d, Schritt 4 kein Spiegel mehr in FOXcores Not-Aus-Dienst (er bleibt aus)",
      st.gerufen(n0) == [("switch", "turn_off", {"entity_id": LADEN_SW}), ("switch", "turn_off", {"entity_id": VERF_SW})]
      and [(b["ergebnis"], b["quelle"]) for b in st.belege(b0)] == [("ohne_gegenstand", "hand"), ("fehlgeschlagen", "hand")]
      and st.belege(b0)[1]["grund"] == ("Not-Aus: ChangeAvailability Inoperative auf switch.probe_charger_availability: RuntimeError: Box "
                                        "antwortet nicht")
      and aus.je_teil["3b"]["fehler"] == fehler_vorher + 1 and "RuntimeError: Box antwortet nicht" in str(aus.fehler)
      and box.z.notaus is True and st.hass.states.get(NOTAUS_FC).state == "off" and "spiegel_notaus" not in box.zaehler
      and st.notaus.is_on is True and st.laden.available is False and st.sensor.native_value == "Not-Aus",
      (st.gerufen(n0), st.belege(b0), aus.fehler))
n0, b0 = len(st.welt.gerufen), len(st.belege())
U.AUFRUF_FRIST_S = 0.05
st.welt.schlafen[("switch", "turn_on", VERF_SW)] = 0.5
st.zeit(T0 + 70)
st.bedienen(st.notaus, "async_turn_off")
U.AUFRUF_FRIST_S = 15.0
st.welt.schlafen.clear()
check("UB28 Not-Aus aufheben mit Zeitablauf: der Aufruf wird nach der Frist abgebrochen, der Beleg sagt es wie FOXcore (fehlgeschlagen, "
      "Zeitablauf); kein Spiegel mehr (seit Stufe 2d, Schritt 4)",
      st.gerufen(n0) == [("switch", "turn_on", {"entity_id": VERF_SW})]
      and [b["ergebnis"] for b in st.belege(b0)] == ["fehlgeschlagen"]
      and "Zeitablauf nach 15 s - der Aufruf auf switch.probe_charger_availability wurde abgebrochen" in st.belege(b0)[0]["grund"]
      and aus.fehler == "switch.turn_on: Zeitablauf nach 0.05 s" and st.hass.states.get(VERF_SW).state == "on"
      and box.z.notaus is False and st.hass.states.get(NOTAUS_FC).state == "off", (st.gerufen(n0), st.belege(b0), aus.fehler))
check("UB29 Regel H18: die Bedienentitaeten schrieben nur bei einer Aenderung; der Sensor nennt die Zaehler der Dienststelle fuer 3b, die "
      "eigenen Zaehler und die juengsten Belege nicht im Recorder",
      st.h18() == []
      and {"dienststelle", "zaehler", "belege", "letzter_riegel", "zuletzt_wache"} <= set(SEN.FoxcarBox._unrecorded_attributes)
      and st.sensor.extra_state_attributes["dienststelle"] == aus.je_teil["3b"]
      and st.sensor.extra_state_attributes["belege"] == aus.belege[-U.BELEGE_MAX:] and len(aus.belege) == U.BELEGE_MAX
      and all(getattr(x, "should_poll", True) is False for x in st.sechs), st.h18())

# UB50-UB54 die Wache und der Herzschlag (offen)
n0 = len(st.welt.gerufen)
je_teil_vorher = copy.deepcopy(aus.je_teil)
st.fremd("switch", "turn_on", {"entity_id": LADEN_SW}, T0 + 100)
g = st.welt.gerufen[n0:]
check("UB50 Wache: ein anderer Absender (bis S8: FOXcore) ruft die Box, obwohl FOXhome stellt -> sofort eine Meldung ans Handy (gezaehlt "
      "bei 3b), am Sensor die Zahl; seit Stufe 2d, Schritt 4 nennt sie keinen Absender und raet, FOXcores Eintrag zu pruefen",
      [x["dienst"][:2] for x in g] == [("notify", U.HANDY_DIENST)] and g[0]["dienst"][2]["title"] == "FOXhome: Box doppelt gesteuert"
      and g[0]["dienst"][2]["message"].startswith("Ein anderer Absender hat switch.turn_on an die Box geschickt, obwohl FOXhome stellt")
      and g[0]["dienst"][2]["message"].endswith("Bitte pruefen, ob noch ein anderes System die Box stellt.")
      and "(1x seit dem Start)" in g[0]["dienst"][2]["message"]
      and box.zaehler["wache"] == 1 and st.sensor.extra_state_attributes["wache"] == 1
      and json.loads(st.schriebe[st.sensor._attr_unique_id][-1][2])["wache"] == 1
      and aus.je_teil["3b"]["ausgefuehrt"] == je_teil_vorher["3b"]["ausgefuehrt"] + 1 and aus.je_teil["zug_a"] == je_teil_vorher["zug_a"]
      and st.sensor.extra_state_attributes["zuletzt_wache"]["dienst"] == "switch.turn_on", (st.gerufen(n0), aus.je_teil))
n0 = len(st.welt.gerufen)
st.fremd("ocpp", "set_charge_rate", {"devid": "charger", "conn_id": 1, "custom_profile": B.tx_profil(7, 0)}, T0 + 700)
st.fremd("switch", "turn_off", {"entity_id": LADEN_SW}, T0 + 800, mensch=True)
st.fremd("switch", "turn_on", {"entity_id": LADEN_SW}, T0 + 900, automation=True)
zwischen = st.gerufen(n0)
st.fremd("switch", "turn_off", {"entity_id": VERF_SW}, T0 + 100 + 3601)
check("UB51 die Wache meldet hoechstens einmal je Stunde (dazwischen nur gezaehlt); ein Mensch oder eine Automation an der Box ist "
      "keine Doppelsteuerung; nach einer Stunde wieder eine Meldung",
      zwischen == [] and box.zaehler["wache"] == 3 and [x[:2] for x in st.gerufen(n0)] == [("notify", U.HANDY_DIENST)]
      and "(3x seit dem Start)" in st.gerufen(n0)[0][2]["message"], (zwischen, st.gerufen(n0), box.zaehler))
k = st.sensor._attr_unique_id
vorher = len(st.schriebe[k])
st.sensor._pruefen()
st.sensor._pruefen()
gleich = len(st.schriebe[k]) == vorher
st.minute(T0 + 4560)
st.minute(T0 + 4620)
check("UB52 Herzschlag: sensor.foxcar_box schreibt jede volle Minute denselben Zustand noch einmal (HA: last_reported); ohne Herzschlag "
      "schreibt er nur bei einer Aenderung",
      gleich and len(st.schriebe[k]) == vorher + 2 and st.schriebe[k][-1] == st.schriebe[k][-2] == stand_von(st.sensor)
      and box.herz_ts == T0 + 4620, (vorher, len(st.schriebe[k]), st.schriebe[k][-3:]))

# UB30-UB33 seit Stufe 2d laesst 'stellt nicht' off die Box offen; FOXcores Aufruf weckt die Wache; eine Bedienung stellt (bis dahin:
# sofort zu ohne Aufruf, danach FOXcore ohne Wache, eine Bedienung bei zu nur belegt: der erste Riegel)
n0, b0 = len(st.welt.gerufen), len(st.belege())
verf_30, schriebe_30 = [x.available for x in st.sechs], {u: len(s) for u, s in st.schriebe.items()}
st.umschalten(False, T0 + 5000)
check("UB30 seit Stufe 2d laesst 'stellt nicht' off die Box offen (bis dahin sofort zu, die Entitaeten nicht verfuegbar, Grund an beiden "
      "Sensoren): kein Aufruf, kein Beleg, die sechs Entitaeten wie zuvor und ohne Schreiben, kein Grund am Sensor; 3b liefert weiter "
      "FOXhomes Werte",
      box.offen and box.grund is None and box.verriegelung() is None and st.gerufen(n0) == [] and st.belege(b0) == []
      and [x.available for x in st.sechs] == verf_30 and any(verf_30) and {u: len(s) for u, s in st.schriebe.items()} == schriebe_30
      and st.sensor.extra_state_attributes["verriegelung"] == "offen" and st.sensor.extra_state_attributes["grund"] is None
      and box.erzeuger.quelle() == "foxhome" and box.zaehler["oeffnungen"] == 1,
      (box.offen, box.grund, st.gerufen(n0), [x.available for x in st.sechs]))
st.minute(T0 + 5040)
check("UB31 der Herzschlag schlaegt weiter (verfuegbar, unveraendert; bis Stufe 2d bei zu nicht verfuegbar)",
      st.schriebe[k][-1] == st.schriebe[k][-2] and st.schriebe[k][-1][0] is True, st.schriebe[k][-2:])
n0 = len(st.welt.gerufen)
st.fremd("switch", "turn_on", {"entity_id": LADEN_SW}, T0 + 5100)
check("UB32 seit Stufe 2d weckt FOXcores Aufruf an die Box auch mit 'stellt nicht' off die Wache (bis dahin zu: keine Wache): gezaehlt, "
      "ohne Aufruf von FOXhome; die letzte Meldung ans Handy kam vor weniger als einer Stunde (hoechstens eine je Stunde)",
      st.gerufen(n0) == [] and box.zaehler["wache"] == 4 and box.wache_zuletzt["zeit"] == iso(T0 + 5100)
      and box.wache_letzte is not None and T0 + 5100 - box.wache_letzte < BE.WACHE_S, (st.gerufen(n0), box.zaehler, box.wache_zuletzt))
n0, b0 = len(st.welt.gerufen), len(st.belege())
nr_vorher, verriegelt_vorher = box.z.vorgang_nr, aus.verriegelt
st.zeit(T0 + 5200)
asyncio.run(box.bedienen_warten("laden", True, mensch=True))
v33 = f"{box.kennung}-v{nr_vorher + 1}"
check("UB33 seit Stufe 2d stellt eine Bedienung auch mit 'stellt nicht' off (bis dahin bei zu kein Schritt, nur ein Beleg 'verriegelt', "
      "erster Riegel): Laden ein von Hand mit 4200 W schaltet dreiphasig (Handwert), dann RemoteStart, die Grenze gemerkt (keine Ladung "
      "offen); nichts verriegelt",
      st.gerufen(n0) == [("switch", "turn_on", {"entity_id": LADEN_SW})] and box.z.laden is True
      and [(b["weg"], b["ergebnis"], b["vorgang"]) for b in st.belege(b0)] == [
          ("rest", "abgesetzt", v33), ("ocpp", "abgesetzt", v33), ("keiner", "keine_transaktion", v33)]
      and aus.verriegelt == verriegelt_vorher and box.zaehler["verriegelt"] == 0, (st.gerufen(n0), st.belege(b0)))
st.entladen()

# UB34-UB37 der zweite Riegel mitten im Schritt (seit Stufe 2d nur noch das Entladen); 'stellt nicht' unavailable, unknown, fehlend
st2 = Stand({STELLT_NICHT: "on", STECKER: "SuspendedEV", TX: "9", FREIGABE: "on", LADEN_SW: "on"})
n0, b0 = len(st2.welt.gerufen), len(st2.belege())
st2.welt.waehrend.append(lambda: st2.hass.async_create_task(st2.box.abschluss(), "entladen"))  # HA entlaedt FOXhome mitten im Schritt
st2.zeit(T0 + 10)
st2.bedienen(st2.notaus, "async_turn_on")
g = st2.welt.gerufen[n0:]
check("UB34 zweiter Riegel: entlaedt HA FOXhome mitten im Not-Aus (seit Stufe 2d der einzige Grund; bis dahin auch 'stellt nicht' off), "
      "geht nach dem RemoteStop nichts mehr hinaus: die Dienststelle verriegelt ChangeAvailability (einen Spiegel gibt es seit Stufe 2d, "
      "Schritt 4 nicht mehr); Beleg 'verriegelt' mit dem Grund",
      [x["dienst"] for x in g] == [("switch", "turn_off", {"entity_id": LADEN_SW})] and g[0]["stellt_nicht"] == "on"
      and [(b["ergebnis"], b["grund"]) for b in st2.belege(b0)] == [
          ("abgesetzt", "Not-Aus: RemoteStop auf switch.probe_charger_charge_control"),
          ("verriegelt", "verriegelt: FOXhome entladen - nichts gesendet")]
      and st2.aus.je_teil["3b"]["verriegelt"] == 1 and st2.box.zaehler["verriegelt"] == 1
      and st2.box.verriegelung() == "FOXhome entladen" and "spiegel_notaus" not in st2.box.zaehler
      and st2.hass.states.get(NOTAUS_FC).state == "off", ([x["dienst"] for x in g], st2.belege(b0), st2.aus.je_teil))
n0 = len(st2.welt.gerufen)
ausgaenge = [asyncio.run(st2.aus.ausfuehren("switch", "turn_on", {"entity_id": LADEN_SW})),
             asyncio.run(st2.aus.ausfuehren("ocpp", "set_charge_rate", {"devid": "charger", "conn_id": 1, "custom_profile": {}})),
             asyncio.run(st2.aus.phase_setzen("threePhase"))]
nach_entladen = asyncio.run(st2.box.bedienen_warten("laden", True))
check("UB36 nach dem Entladen (seit Stufe 2d der einzige Grund fuer zu) verriegelt die Dienststelle jeden Aufruf von 3b an Box und Phase "
      "(ohne Aufruf, gezaehlt; bis Schritt 4 auch den Spiegel); die Meldung ans Handy nicht; eine Bedienung nimmt die Box nicht mehr an "
      "und sagt es (seit Schritt 4; 3a lehnt den Befehl dann sichtbar ab)",
      ausgaenge == ["verriegelt: FOXhome entladen"] * 3 and nach_entladen is False and st2.gerufen(n0) == []
      and st2.aus.melden({"message": "m"}, U.TEIL_BOX) is True and [x[:2] for x in st2.gerufen(n0)] == [("notify", U.HANDY_DIENST)],
      (ausgaenge, st2.gerufen(n0)))
st2.entladen()
st35 = Stand({STELLT_NICHT: "on", STECKER: "SuspendedEV", TX: "9", FREIGABE: "on", LADEN_SW: "on"})
LAGEN_35 = ("on", "unavailable", "on", "unknown", "on", None, "off")
ergebnisse = []
for lage in LAGEN_35:
    n0 = len(st35.welt.gerufen)
    if lage is None:
        st35.entfernen(STELLT_NICHT)
    else:
        st35.setzen(STELLT_NICHT, lage)
    ergebnisse.append((lage, st35.box.offen, st35.box.grund, st35.box.anfang, st35.laden.available or st35.leistung.available,
                       st35.gerufen(n0)))
check("UB35 seit Stufe 2d offen bei unavailable, unknown, fehlend und off (bis dahin sofort zu, danach mit FOXcores Stand oder dem eigenen "
      "wieder offen): kein Aufruf, die Entitaeten verfuegbar, kein neuer Anfang; der Sensor der Box ohne Grund und ohne Schreiben (bis "
      "Stufe 2d, Schritt 8 dazu der Box-Schatten)",
      ergebnisse == [(lage, True, None, "neu", True, []) for lage in LAGEN_35] and st35.sensor.extra_state_attributes["grund"] is None
      and st35.schriebe[st35.sensor._attr_unique_id] == [] and st35.box.zaehler["oeffnungen"] == 1, ergebnisse)
st35.entladen()
st3 = Stand({STELLT_NICHT: "on"})
st3.setzen(STELLT_NICHT, "off", T0 + 1)
st3.setzen(STELLT_NICHT, "on", T0 + 2)
st3.bedienen(st3.laden, "async_turn_on")


def nimmt_zug_a():
    try:
        BE.EigeneBox(st3.hass, st3.aus, zug_a=True)
    except TypeError:
        return False
    return True


check("UB37 seit Stufe 2d ohne Zug A (bis dahin hielt Zug A aus die Box zu, auch mit 'stellt nicht' on): die Box nimmt ihn nicht mehr an; "
      "'stellt nicht' aus und wieder an aendert nichts, die Bedienung wird nicht verriegelt",
      st3.box.offen and st3.box.grund is None and not nimmt_zug_a() and st3.box.zaehler["verriegelt"] == 0
      and st3.aus.je_teil["3b"]["verriegelt"] == 0 and all(x.available for x in st3.sechs if x not in (st3.laden, st3.beenden)),
      (st3.box.grund, st3.welt.gerufen, st3.aus.je_teil["3b"]))
st3.entladen()
# UB92 (05.12., beim Bau der Karte gefunden): FOXcores Knopf "Ladung beenden" ist nur mit offener Ladung verfuegbar (button.py,
# _ladung_offen), auch bei Not-Aus; HA laesst einen Druck auf einen nicht verfuegbaren Knopf still aus
st92 = Stand({STELLT_NICHT: "on", STECKER: "Charging", TX: "9", FREIGABE: "on", LADEN_SW: "on"})
st92.takt(T0 + 2)
mit_ladung = (st92.beenden.available, st92.laden.available)
st92.zeit(T0 + 5)
st92.bedienen(st92.notaus, "async_turn_on")
bei_notaus = (st92.beenden.available, st92.laden.available, st92.notaus.is_on)
st92.setzen(TX, "0", T0 + 6)
st92.takt(T0 + 7)
ohne_ladung = (st92.beenden.available, (st92.schriebe.get(st92.beenden._attr_unique_id) or [None])[-1], st92.h18())
check("UB92 Ladung beenden wie FOXcores Knopf: verfuegbar nur mit offener Ladung, auch bei Not-Aus; ohne Ladung nicht verfuegbar (ein "
      "Schreiben), HA liesse einen Druck still aus",
      mit_ladung == (True, True) and bei_notaus == (True, False, True) and ohne_ladung == (False, (False, None), []),
      (mit_ladung, bei_notaus, ohne_ladung))
st92.entladen()
st10 = Stand({STELLT_NICHT: "on", STECKER: "Charging", TX: "9", FREIGABE: "on", LADEN_SW: "on"})
st10.zeit(T0 + 5)
st10.bedienen(st10.laden, "async_turn_off")
st10.setzen(STECKER, "SuspendedEV", T0 + 6)
st10.setzen(STECKER, "Charging", T0 + 7)
geplant = (st10.box.z.pausewache_bis, st10.wecker())
st10.setzen(STELLT_NICHT, "unavailable", T0 + 8)
bleibt_10 = (st10.box.z.pausewache_bis, st10.wecker())
st10.setzen(STELLT_NICHT, "on", T0 + 9)
n0 = len(st10.welt.gerufen)
st10.wecken(T0 + 20)
wache_10 = (st10.gerufen(n0), st10.box.z.pausewache_bis, st10.wecker())
st10.entladen()
n0 = len(st10.welt.gerufen)
st10.wecken(T0 + 40)
check("UB38 seit Stufe 2d sagt 'stellt nicht' unavailable eine geplante Pausewache nicht mehr ab (bis dahin schloss die Box und sagte sie "
      "ab, wie FOXcore bei 'stellt nicht'): nach 10 s gehen 0 W in die Ladung, der naechste Versuch ist geplant; erst das Entladen sagt "
      "ihn ab, danach kein Aufruf",
      geplant == bleibt_10 == (T0 + 17, [T0 + 17]) and wache_10 == ([profil(9, 0)], T0 + 27, [T0 + 27]) and st10.box.anfang == "neu"
      and st10.wecker() == [] and st10.gerufen(n0) == [], (geplant, bleibt_10, wache_10, st10.wecker(), st10.gerufen(n0)))

# UB40-UB46 die Lesesperre nach Start, Neuladen und erneutem Oeffnen; der Not-Aus-Riegel ueber den Neustart
st4 = Stand({STELLT_NICHT: "on", STECKER: "Preparing", FREIGABE: "on", LADEN_SW: "on"})
check("UB40 Start mit offener Verriegelung: neu wie FOXcores Modulinstanz (Lesesperre), die erste Lesung sofort, Sollwert und Not-Aus von "
      "FOXcore (ohne eigenen Speicher), kein Aufruf",
      st4.box.offen and st4.box.anfang == "neu" and st4.box.z.anlauf is True and st4.box.z.hergeleitet is True
      and st4.box.z.wort == "Angesteckt" and st4.box.z.sollwert_w == 4200.0 and st4.box.z.notaus is False
      and st4.box.z.kennung == st4.box.kennung and st4.welt.gerufen == [] and st4.belege() == [],
      (st4.box.z, st4.welt.gerufen, st4.belege()))
b0 = len(st4.belege())
st4.setzen(TX, "11", T0 + 5)
check("UB41 Lesesperre nach dem Start: die neue Ladung bekommt keinen Nachzug (verweigert, anlaufsperre), nichts geht hinaus",
      st4.welt.gerufen == [] and [(b["ergebnis"], b["quelle"]) for b in st4.belege(b0)] == [("verweigert", "nachzug")]
      and "(anlaufsperre)" in st4.belege(b0)[0]["grund"], st4.belege(b0))
n0, b0 = len(st4.welt.gerufen), len(st4.belege())
st4.zeit(T0 + 10)
st4.bedienen(st4.leistung, "async_set_native_value", 4200.0)
check("UB42 ein Handgriff (derselbe Sollwert) hebt die Lesesperre auf; der Takt danach zieht 0 W nach (Pause), wie FOXcore",
      st4.box.z.anlauf is False and st4.gerufen(n0) == [profil(11, 0)]
      and json.loads(st4.schriebe[st4.sensor._attr_unique_id][-1][2])["lesesperre"] is False
      and [(b["ergebnis"], b["quelle"]) for b in st4.belege(b0)] == [("ohne_gegenstand", "hand"), ("abgesetzt", "nachzug")],
      (st4.gerufen(n0), st4.belege(b0)))
st4.zeit(T0 + 20)
st4.bedienen(st4.notaus, "async_turn_on")
im_speicher_vorher = SPEICHER in A.SPEICHER
ausstehend = SPEICHER in A.AUSSTEHEND
notaus_seit = st4.box.z.notaus_seit
st4.entladen()
gesp = copy.deepcopy(A.SPEICHER.get(SPEICHER) or {})
check("UB43 der eigene Speicher: verzoegert nach einer Aenderung, sofort beim Entladen; Not-Aus-Riegel mit Zeit, Sollwert, Wunsch",
      not im_speicher_vorher and ausstehend and gesp.get("notaus") is True and gesp.get("notaus_seit") == T0 + 20 == notaus_seit
      and gesp.get("sollwert_w") == 4200.0 and gesp.get("laden") is False, gesp)
st5 = Stand({STELLT_NICHT: "on", STECKER: "Preparing", TX: "11", FREIGABE: "on", LADEN_SW: "off", VERF_SW: "off", NOTAUS_FC: "off"},
            speicher={SPEICHER: gesp}, t=T0 + 100)
check("UB44 Neuladen mit offener Verriegelung: wieder neu mit Lesesperre; der Not-Aus-Riegel kommt aus dem eigenen Speicher (auch wenn "
      "FOXcores Not-Aus aus zeigt); seit Stufe 2d, Schritt 4 setzt kein Spiegel FOXcores Not-Aus wieder",
      st5.box.anfang == "neu" and st5.box.z.anlauf is True and st5.box.z.notaus is True and st5.box.z.notaus_seit == T0 + 20
      and st5.box.z.wort == "Not-Aus" and st5.gerufen() == []
      and st5.notaus.is_on is True and st5.laden.available is False, (st5.box.z, st5.gerufen()))
b0 = len(st5.belege())
st5.setzen(TX, "12", T0 + 105)
check("UB45 Lesesperre nach dem Neuladen (und Not-Aus): keine Grenze in die neue Ladung",
      st5.gerufen() == [] and [b["ergebnis"] for b in st5.belege(b0)] == ["verweigert"],
      (st5.gerufen(), st5.belege(b0)))
st5.zeit(T0 + 110)
st5.bedienen(st5.notaus, "async_turn_off")
st5.bedienen(st5.laden, "async_turn_on")
lesesperre_weg = st5.box.z.anlauf is False
st5.setzen(STELLT_NICHT, "unavailable", T0 + 120)
st5.setzen(STELLT_NICHT, "on", T0 + 130)
b0, n0 = len(st5.belege()), len(st5.welt.gerufen)
st5.setzen(TX, "13", T0 + 135)
check("UB46 seit Stufe 2d oeffnet nichts neu, wenn 'stellt nicht' unavailable und wieder on wird (bis dahin: der eigene Stand wieder, mit "
      "Lesesperre): ohne Lesesperre bekommt die neue Ladung ihren Nachzug (die Grenze aus dem Sollwert)",
      lesesperre_weg and st5.box.anfang == "neu" and st5.box.zaehler["oeffnungen"] == 1 and st5.box.z.anlauf is False
      and st5.box.z.laden is True and st5.box.z.notaus is False and st5.gerufen(n0) == [profil(13, 4140)]
      and [(b["ergebnis"], b["quelle"]) for b in st5.belege(b0)] == [("abgesetzt", "nachzug")],
      (st5.box.anfang, st5.box.z, st5.belege(b0)))
st5.fremd("number", "set_value", {"entity_id": SOLLWERT_FC, "value": 6210.0}, T0 + 140, mensch=True)  # von Hand an FOXcores Schieber
n0 = len(st5.welt.gerufen)
st5.takt(T0 + 141)
offen_verstellt = st5.gerufen(n0)
st5.setzen(STELLT_NICHT, "unavailable", T0 + 150)
st5.setzen(STELLT_NICHT, "on", T0 + 160)
n0 = len(st5.welt.gerufen)
st5.takt(T0 + 165)
umgelegt = st5.gerufen(n0)
st5.entladen()
st48 = Stand({STELLT_NICHT: "on", STECKER: "Preparing", TX: "13", FREIGABE: "on", LADEN_SW: "on", SOLLWERT_FC: "6210.0"},
             speicher={SPEICHER: copy.deepcopy(A.SPEICHER.get(SPEICHER))}, t=T0 + 170)  # Neuladen, FOXcores Schieber steht anders
erster = st48.gerufen()
st48.takt(T0 + 200)
check("UB48 FOXcores Schieber von Hand verstellt: FOXhome schreibt nicht zurueck, auch nicht, wenn 'stellt nicht' unavailable und wieder "
      "on wird, und seit Stufe 2d, Schritt 4 auch nicht nach dem Neuladen (bis dahin spiegelte der erste Schritt nach dem Oeffnen "
      "FOXhomes Sollwert einmal); der Sollwert kommt aus dem eigenen Speicher",
      offen_verstellt == [] and umgelegt == [] and st48.box.anfang == "neu" and erster == [] and st48.gerufen() == []
      and st48.hass.states.get(SOLLWERT_FC).state == "6210.0" and st48.box.z.sollwert_w == 4200.0,
      (offen_verstellt, umgelegt, erster, st48.gerufen()))
st48.entladen()
st9 = Stand({STELLT_NICHT: "on"})  # ohne Auto: der Handgriff aendert nur die Lesesperre
vorher_9 = stand_von(st9.sensor)
n9 = len(st9.schriebe[st9.sensor._attr_unique_id])
st9.zeit(T0 + 10)
st9.bedienen(st9.leistung, "async_set_native_value", 4200.0)
neu_9 = st9.schriebe[st9.sensor._attr_unique_id][n9:]
check("UB49 der Sensor der Box meldet sich, wenn nur die Lesesperre faellt (Handgriff ohne Auto: Wort, Verriegelung und Anfang bleiben)",
      st9.box.z.anlauf is False and len(neu_9) == 1 and json.loads(vorher_9[2])["lesesperre"] is True
      and json.loads(neu_9[0][2])["lesesperre"] is False and neu_9[0][:2] == vorher_9[:2]
      and all(json.loads(neu_9[0][2])[k] == json.loads(vorher_9[2])[k] for k in ("verriegelung", "grund", "anfang", "wache", "fehler")),
      (vorher_9, neu_9))
st9.entladen()
st6 = Stand({STELLT_NICHT: "on", NOTAUS_FC: "on", SOLLWERT_FC: "6900.0"})
check("UB47 ohne eigenen Speicher seit Stufe 2d, Schritt 4 die Vorgaben (kein Not-Aus-Riegel, 4200 W), auch wenn FOXcores Not-Aus an "
      "und sein Schieber anders steht (bis dahin galten sie); kein Aufruf", st6.box.z.notaus is False and st6.box.z.notaus_seit == 0.0
      and st6.box.z.sollwert_w == 4200.0 and st6.welt.gerufen == [], (st6.box.z, st6.gerufen()))
st6.entladen()
gesp_39 = dict(gesp, sollwert_w=6900.0, notaus=True, notaus_seit=T0 - 500)
st39 = Stand({STELLT_NICHT: None, NOTAUS_FC: None, SOLLWERT_FC: None, STATUS_FC: None, WUNSCH_FC: None, PHASENWAHL_FC: None,
              STECKER: "Preparing", TX: "5", VERF_SW: "off"}, speicher={SPEICHER: gesp_39})
start_39 = (st39.box.offen, st39.box.anfang, st39.box.z.sollwert_w, st39.box.z.notaus, st39.box.z.notaus_seit, st39.box.z.anlauf,
            st39.gerufen())
st39.setzen(STELLT_NICHT, "on", T0 + 1)  # FOXcores Schalter erscheint vor Not-Aus und Sollwert
st39.setzen(NOTAUS_FC, "on", T0 + 1.1)
st39.setzen(SOLLWERT_FC, "6900.0", T0 + 1.2)
n0 = len(st39.welt.gerufen)
st39.takt(T0 + 30)
check("UB39 HA-Start, FOXhome vor FOXcore: seit Stufe 2d offen ab dem Start (bis dahin zu, bis 'stellt nicht' erschien), neu aus dem "
      "eigenen Speicher (6900 W, Not-Aus mit Zeit; bis Stufe 2d, Schritt 8 rechnete der Schatten daneben mit den Vorgaben), nur die "
      "Anzeige der Freigabe (sie folgt dem "
      "Stecker); erscheinen FOXcores Schalter, Not-Aus und Sollwert danach, beginnt nichts neu und nichts geht an FOXcore (seit Schritt 4 "
      "kein Spiegel)",
      start_39 == (True, "neu", 6900.0, True, T0 - 500, True, [("input_boolean", "turn_on", {"entity_id": FREIGABE})])
      and st39.box.anfang == "neu" and st39.box.zaehler["oeffnungen"] == 1 and st39.box.z.sollwert_w == 6900.0
      and st39.box.z.notaus is True and st39.box.z.notaus_seit == T0 - 500 and st39.box.z.anlauf is True and st39.gerufen(n0) == []
      and st39.hass.states.get(NOTAUS_FC).state == "on" and st39.hass.states.get(SOLLWERT_FC).state == "6900.0",
      (start_39, st39.box.anfang, st39.box.z, st39.gerufen(n0)))
st39.entladen()
elli53 = ElliAttrappe()
st53 = Stand({STELLT_NICHT: None, NOTAUS_FC: None, SOLLWERT_FC: None, STATUS_FC: None, WUNSCH_FC: None, PHASENWAHL_FC: None,
              STECKER: "Charging", TX: "5", FREIGABE: "on"}, speicher={SPEICHER: dict(gesp, sollwert_w=6900.0, notaus=False)}, elli=elli53)
st53.setzen(STELLT_NICHT, "on", T0 + 1)  # FOXcores Schalter erscheint vor seiner Phasenwahl (Plattform switch vor select)
phase_53, gelesen_53 = st53.box.z.phase_angefordert, elli53.gelesen
st53.setzen(PHASENWAHL_FC, "3-phasig", T0 + 1.1)
n0, b0 = len(st53.welt.gerufen), len(st53.belege())
st53.zeit(T0 + 5)
st53.bedienen(st53.leistung, "async_set_native_value", 6900.0)  # vor dem naechsten Takt
check("UB53 HA-Start, FOXhome vor FOXcore (seit S3 mit Box-Zugang): beim Oeffnen liest FOXhome die Phase gleich selbst an der Box, nicht "
      "erst an FOXcores Phasenwahl (sie erscheint erst nach 'stellt nicht'); eine Bedienung vor dem naechsten Takt schickt deshalb keine "
      "Phase an die Box, die Auffrischung danach liest wieder",
      phase_53 == "threePhase" and gelesen_53 == 1 and st53.box.anfang == "neu" and st53.box.z.phase_angefordert == "threePhase"
      and elli53.gesetzt == [] and elli53.gelesen == 2 and st53.gerufen(n0) == [profil(5, 6900)]
      and [b["weg"] for b in st53.belege(b0)] == ["ocpp"],
      (phase_53, gelesen_53, st53.box.z, elli53.gesetzt, elli53.gelesen, st53.gerufen(n0), st53.belege(b0)))
st53.entladen()
st113 = Stand({STELLT_NICHT: None, NOTAUS_FC: None, SOLLWERT_FC: None, STATUS_FC: None, WUNSCH_FC: None, PHASENWAHL_FC: None,
               STECKER: "Charging", TX: "5", FREIGABE: "on"}, speicher={SPEICHER: dict(gesp, sollwert_w=6900.0, notaus=False)}, elli=None)
st113.setzen(STELLT_NICHT, "on", T0 + 1)
phase_113 = st113.box.z.phase_angefordert
st113.setzen(PHASENWAHL_FC, "1-phasig", T0 + 1.1)
phase_113b = st113.box.z.phase_angefordert
st113.setzen(PHASENWAHL_FC, "3-phasig", T0 + 2)  # FOXcores naechste Auffrischung las eine neue Lage
phase_113c = st113.box.z.phase_angefordert
n0, b0 = len(st113.welt.gerufen), len(st113.belege())
st113.zeit(T0 + 5)
st113.bedienen(st113.leistung, "async_set_native_value", 6900.0)  # vor dem naechsten Takt
st113.takt(T0 + 30)
check("UB113 ohne Box-Zugang seit Stufe 2d, Schritt 4 keine Phase (bis dahin FOXcores Phasenwahl, die es seit S8 nicht mehr gab): der "
      "eigene Stand folgt ihr nicht, auch keiner neuen Lage; keine Lesung an der Box, das Attribut phase_box ohne Quelle; ein Handwert "
      "ab 4140 W versucht die Phase und scheitert sichtbar (ohne Schnittstelle), die Grenze geht trotzdem hinaus",
      (phase_113, phase_113b, phase_113c) == (None, None, None) and st113.box.liest_selbst() is False
      and st113.gerufen(n0) == [profil(5, 6900)]
      and [(b["weg"], b["ergebnis"], b["wunsch_phase"]) for b in st113.belege(b0)] == [("rest", "fehlgeschlagen", "threePhase"),
                                                                                        ("ocpp", "abgesetzt", None)]
      and st113.box.z.phase_angefordert is None and st113.hass.hintergrund == [] and st113.box.phase_liest is False
      and st113.sensor.extra_state_attributes["phase_box"]["quelle"] is None,
      (phase_113, phase_113b, phase_113c, st113.gerufen(n0), st113.belege(b0), st113.hass.hintergrund))
st113.entladen()
# UB133 die Quellen der Box im Kern (seit Stufe 2d, Schritt 8 hier, bis dahin prueften sie auch tests/test_schatten_box.py): die Einheit
# der Ladeleistung aus der Konfig-Antwort der Box, mit ihrer Zeit; ohne die ocpp-Integration gibt es kein Leistungsprofil
st133 = Stand({STECKER: "Charging", TX: "5", FREIGABE: "on",
               EINHEIT: ("2026-11-20T17:00:00+00:00", {"ChargingScheduleAllowedChargingRateUnit": "Current"})})
n0, b0 = len(st133.welt.gerufen), len(st133.belege())
st133.zeit(T0 + 5)
st133.bedienen(st133.leistung, "async_set_native_value", 6900.0)
ampere_133 = (st133.gerufen(n0), [(b["weg"], b["ergebnis"], b["grund"]) for b in st133.belege(b0)])
st133.entladen()
st133b = Stand({STECKER: "Charging", TX: "5", FREIGABE: "on"})
st133b.hass.config.components = {"foxcore"}
n0, b0 = len(st133b.welt.gerufen), len(st133b.belege())
st133b.zeit(T0 + 5)
st133b.bedienen(st133b.leistung, "async_set_native_value", 6900.0)
ohne_ocpp_133 = (st133b.gerufen(n0), [(b["weg"], b["ergebnis"], b["grund"]) for b in st133b.belege(b0)])
st133b.hass.config.components = {"ocpp", "foxcore"}
st133b.zeit(T0 + 6)
st133b.bedienen(st133b.leistung, "async_set_native_value", 4140.0)
mit_ocpp_133 = (st133b.gerufen(n0), [(b["weg"], b["ergebnis"], b["grund"]) for b in st133b.belege(b0)])
st133b.entladen()
check("UB133 die Quellen der Box (seit Stufe 2d, Schritt 8 hier): meldet die Box Ampere (Konfig-Antwort), geht kein Profil in Watt "
      "hinaus, der Beleg nennt die Einheit mit der Zeit der Antwort; ohne die ocpp-Integration ebenso keines, mit ihr wieder (Watt laut "
      "Box)",
      ampere_133[0] == [] and [x[:2] for x in ampere_133[1]] == [("keiner", "verweigert")]
      and "nimmt Watt aber nicht an (Einheit: Ampere laut box (Antwort von 2026-11-20T17:00:00+00:00))" in ampere_133[1][0][2]
      and ohne_ocpp_133[0] == [] and [x[:2] for x in ohne_ocpp_133[1]] == [("keiner", "verweigert")]
      and "die ocpp-Integration ist nicht geladen" in ohne_ocpp_133[1][0][2]
      and mit_ocpp_133[0] == [profil(5, 4140)] and [x[:2] for x in mit_ocpp_133[1]] == [("keiner", "verweigert"), ("ocpp", "abgesetzt")]
      and "Einheit: Watt laut box (Antwort von 2026-11-20T17:00:00+00:00)" in mit_ocpp_133[1][1][2],
      (ampere_133, ohne_ocpp_133, mit_ocpp_133))
st54 = Stand({STATUS_FC: None, STECKER: "unknown", TX: "3", FREIGABE: "on"})
st54.auffrischen("unknown", T0 + 1)  # die Box meldet "unknown": FOXcores Wort ist dann "unknown" (der Rohwert), die Auffrischung fertig
st54.beleg_fc("FOXwallbox stellt nicht: an - Pruefung", T0 + 2)
st54.setzen(STELLT_NICHT, "on", T0 + 2.01, mensch=True)
check("UB54 die Box meldet 'unknown': eine fertige Auffrischung; FOXhome liest selbst zum ersten Mal (bis Stufe 2d erbte es das beim "
      "Uebernehmen vom Schatten, bis Schritt 8 las der Schatten daneben mit): der Nachzug verweigert (erste Lesung), ohne Aufruf",
      st54.box.anfang == "neu"
      and st54.box.z.wort == "unknown" and st54.box.z.hergeleitet is True and st54.box.z.nachzug_tx == 3 and st54.box.z.tx_gelesen is True
      and [(b["ergebnis"], b["quelle"], "(erste_lesung)" in b["grund"]) for b in st54.belege()] == [("verweigert", "nachzug", True)]
      and st54.welt.gerufen == [], (st54.box.z, st54.belege(), st54.gerufen()))
st54.entladen()

# UB60-UB63 bis Stufe 2d, Schritt 5 die Rueckgabe: beim Ausschalten der Not-Aus der Box abgeglichen (RemoteStop und ChangeAvailability
# nach dem Riegel, Belege mit Quelle rueckgabe; bis Schritt 4 zuerst der Spiegel). Seitdem gibt es sie nicht mehr (UB60; das Ausschalten
# pruefen UB86-UB88 an der Integration), UB61-UB63 gingen mit ihr.
weg_60 = [n for n in ("zurueckgeben", "_abgleichen", "_verriegelt") if hasattr(BE.EigeneBox, n)]
weg_60 += [n for n in ("RUECKGABE", "RUECKGABE_FRIST_S") if hasattr(BE, n)]
check("UB60 die Rueckgabe ist aus dem Code: box_eigen ohne zurueckgeben, _abgleichen, RUECKGABE und RUECKGABE_FRIST_S, ebenso ohne den "
      "ersten Riegel vor jedem Schritt (_verriegelt; seit Stufe 2d, Schritt 3c erreichte ihn keine Bedienung mehr)", not weg_60, weg_60)
st7 = Stand({STELLT_NICHT: "on"})
st7.zeit(T0 + 10)
st7.bedienen(st7.notaus, "async_turn_on")
st7.entladen()
n0 = len(st7.welt.gerufen)
nach_entladen = asyncio.run(st7.aus.ausfuehren("switch", "turn_on", {"entity_id": VERF_SW}))
check("UB64 nach dem Entladen verriegelt die Dienststelle jeden Aufruf von 3b, auch mit 'stellt nicht' on; eine Bedienung kommt nicht "
      "mehr in die Schlange",
      nach_entladen == "verriegelt: FOXhome entladen" and st7.box.verriegelung() == "FOXhome entladen"
      and st7.box.bedienen("laden", True) is False and st7.gerufen(n0) == [], (nach_entladen, st7.gerufen(n0)))

# UB65-UB69 die Dienststelle fuer 3b
KALENDER_4A = next(z for d, s, z in U.FREIGABEN.erlaubt if (d, s) == ("calendar", "create_event"))  # seit Stufe 5c2b (UB65)
st9 = Stand({STELLT_NICHT: "on"})
a9 = st9.aus
n0 = len(st9.welt.gerufen)
verweigert = [
    (a9.ausfuehren("switch", "turn_on", {"entity_id": STELLT_NICHT}), "verweigert: nicht erlaubt: switch.turn_on -> " + STELLT_NICHT),
    (a9.ausfuehren("switch", "turn_off", {"entity_id": STELLT_NICHT}), "verweigert: nicht erlaubt: switch.turn_off -> " + STELLT_NICHT),
    (a9.ausfuehren("switch", "turn_on", {"entity_id": LADEN_SW}, U.TEIL_ZUG_A),
     "verweigert: nicht erlaubt: switch.turn_on -> switch.probe_charger_charge_control (nur 3b)"),
    # bis Stufe 5c2b: "... -> input_select.muster20_lademodus (nicht 3b)"; seitdem steht der Dienst gar nicht mehr in ERLAUBT (3a stellt den
    # Lademodus an FOXhomes Einstellung im Prozess)
    (a9.ausfuehren("input_select", "select_option", {"entity_id": LADEMODUS, "option": "sofort"}),
     "verweigert: nicht erlaubt: input_select.select_option"),
    # seit Stufe 5c2b, was auf der Liste steht, aber nicht fuer 3b (das pruefte bis dahin der Lademodus oben): der Kalender von 4a
    (a9.ausfuehren("calendar", "create_event", {"entity_id": KALENDER_4A, "summary": "Fahrt", "start_date_time": "2026-12-12 08:00:00",
                                                "end_date_time": "2026-12-12 08:30:00"}),
     "verweigert: nicht erlaubt: calendar.create_event -> " + KALENDER_4A + " (nicht 3b)"),
    (a9.ausfuehren("ocpp", "set_charge_rate", {"entity_id": LADEN_SW, "devid": "charger"}),
     "verweigert: nicht erlaubt: ocpp.set_charge_rate mit entity_id"),
    (a9.ausfuehren("ocpp", "set_charge_rate", {"conn_id": 1}), "verweigert: ohne Ziel: ocpp.set_charge_rate"),
    (a9.ausfuehren("ocpp", "set_charge_rate", {"devid": "andere_box"}), "verweigert: nicht erlaubt: ocpp.set_charge_rate -> andere_box"),
    (a9.ausfuehren("foxcore", "wallbox_notaus", {"aktiv": True}), "verweigert: nicht erlaubt: foxcore.wallbox_notaus"),
    (a9.ausfuehren("number", "set_value", {"entity_id": SOLLWERT_FC, "value": 4200.0}), "verweigert: nicht erlaubt: number.set_value"),
    (a9.ausfuehren("switch", "turn_on", {"entity_id": LADEN_SW, "device_id": "geraet1"}), "verweigert: mehrere Ziele: switch.turn_on"),
    (a9.ausfuehren("switch", "turn_on", {"entity_id": [LADEN_SW, VERF_SW]}), "verweigert: mehrere Ziele: switch.turn_on"),
    (a9.phase_setzen("threePhase", U.TEIL_ZUG_A), "verweigert: nicht erlaubt: Phase der Box fuer zug_a (nur 3b)"),
]
ist = [asyncio.run(c) for c, _soll in verweigert]
zug_a = [a9.rufen("switch", "turn_on", {"entity_id": LADEN_SW}), a9.rufen("ocpp", "set_charge_rate", {"devid": "charger"}),
         a9.rufen("foxcore", "wallbox_notaus", {"aktiv": True}), a9.rufen("input_boolean", "turn_on", {"entity_id": FREIGABE})]
check("UB65 die Dienststelle verweigert (ohne Aufruf, gezaehlt je Teil): FOXcores 'stellt nicht' nie, die Box nur fuer 3b, fuer 3b nur "
      "Box und Handy, ocpp nur ans Geraet der Box, nie mehrere Ziele; seit Stufe 2d, Schritt 4 weder FOXcores Not-Aus-Dienst noch "
      "seinen Schieber (bis dahin der Spiegel)",
      ist == [soll for _c, soll in verweigert] and zug_a == [False] * 4 and st9.gerufen(n0) == []
      and a9.je_teil["3b"]["verweigert"] == 11 and a9.je_teil["zug_a"]["verweigert"] == 6,  # 3b bis Stufe 5c2b 10 (ohne den Kalender)
      ([(i, s) for i, (_c, s) in zip(ist, verweigert) if i != s], zug_a, a9.je_teil))
st9.setzen(VERF_SW, "unavailable", T0 + 1)
st9.welt.abgemeldet.add(("ocpp", "set_charge_rate"))
ausgelassen = [asyncio.run(a9.ausfuehren("switch", "turn_off", {"entity_id": VERF_SW})),
               asyncio.run(a9.ausfuehren("ocpp", "set_charge_rate", {"devid": "charger", "conn_id": 1, "custom_profile": {}}))]
st9.welt.abgemeldet.clear()
check("UB66 ausgelassen (kein Aufruf, kein Fehler, gezaehlt): ein nicht verfuegbares Ziel, ein nicht angemeldeter Dienst",
      ausgelassen == ["ausgelassen: nicht verfuegbar", "ausgelassen: Dienst nicht angemeldet"] and st9.gerufen(n0) == []
      and a9.je_teil["3b"]["ausgelassen"] == 2, (ausgelassen, a9.je_teil))
st9.setzen(LADEN_SW, "unavailable", T0 + 2)
st9.setzen(STECKER, "Preparing", T0 + 3)
st9.setzen(TX, "4", T0 + 4)
b0, n0 = len(st9.belege()), len(st9.welt.gerufen)
st9.zeit(T0 + 5)
st9.bedienen(st9.beenden, "async_press")
check("UB67 der Ladeschalter der Box ist nicht verfuegbar: HA liesse den Aufruf still aus, FOXhome laesst ihn aus und belegt wie FOXcore "
      "den Zweifel (ohne Gegenstand)",
      st9.gerufen(n0) == [] and [b["ergebnis"] for b in st9.belege(b0)] == ["ohne_gegenstand"]
      and "ist unavailable - die ocpp-Integration sendet dann keinen Frame" in st9.belege(b0)[0]["grund"], st9.belege(b0))
a9.verriegelung = lambda: 1 / 0
kaputt = asyncio.run(a9.ausfuehren("switch", "turn_on", {"entity_id": VERF_SW}))
a9.verriegelung = None
ohne = asyncio.run(a9.ausfuehren("switch", "turn_on", {"entity_id": VERF_SW}))
a9.verriegelung = st9.box.verriegelung
a9.elli = None
ohne_elli = asyncio.run(a9.phase_setzen("onePhase"))
a9.elli = ElliAttrappe([RuntimeError("weg"), True, False])
phasen = [asyncio.run(a9.phase_setzen(w)) for w in ("onePhase", "threePhase", "automatic")]
check("UB68 im Zweifel zu: eine Verriegelung, die wirft, oder keine; die Phase ohne Schnittstelle, mit Fehler, angenommen, nicht "
      "angenommen",
      kaputt == "verriegelt: Verriegelung nicht lesbar (ZeroDivisionError)" and ohne == "verriegelt: Box stellen uebernehmen ist aus"
      and ohne_elli == "fehler:ElliFehlt: Adresse und Anmeldung der Box sind nicht eingetragen"
      and phasen == ["fehler:RuntimeError", "ok", "nein"] and st9.gerufen(n0) == [], (kaputt, ohne, ohne_elli, phasen))


class KaputtesStellbuch:
    def schreiben(self, beleg):
        raise OSError("Platte voll")


st9.hass.bus.async_fire = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("Bus weg"))
a9.stellbuch = KaputtesStellbuch()
try:
    asyncio.run(a9.beleg([{"weg": "keiner", "ergebnis": "verriegelt", "quelle": "hand", "grund": "x"}]))
    geworfen = None
except Exception as err:  # noqa: BLE001
    geworfen = err
check("UB69 ein Beleg wirft nie (der Bus und das Stellbuch duerfen den Stellweg nicht reissen); beides steht als Warnung im Protokoll",
      geworfen is None and a9.belege[-1]["grund"] == "x"
      and any("Stellbefehl nicht gefeuert: RuntimeError" in m for _n, _l, m in LOG)
      and any("Stellbuch nicht geschrieben: OSError" in m for _n, _l, m in LOG), (geworfen, LOG[-3:]))
st9.entladen()
sb = STB.Stellbuch(os.path.join(tempfile.mkdtemp(prefix="stellbuch_", dir=WURZEL), ".storage", STB.DATEI))
max_vorher = STB.MAX_ZEILEN
STB.MAX_ZEILEN = 5
ids = [sb.schreiben({"at_utc": f"t{i}", "weg": "ocpp", "ergebnis": "abgesetzt", "quelle": "hand", "vorgang": f"v{i}"}) for i in range(8)]
STB.MAX_ZEILEN = max_vorher
check("UB59 das Stellbuch haelt die juengsten 2.000 Zeilen (hier auf 5 gestellt): die aeltesten gehen bei jedem Schreiben, die neueste "
      "steht vorn",
      max_vorher == 2000 and ids == list(range(1, 9)) and sb.zahl() == 5
      and [z["vorgang"] for z in sb.letzte(10)] == ["v7", "v6", "v5", "v4", "v3"], (ids, sb.zahl(), sb.letzte(10)))


# UB70-UB77 die lokale Schnittstelle der Box (Elli) gegen eine Attrappe der Sitzung; die Anmeldung steht nirgends
class Antwort:
    def __init__(self, status, kopf=None):
        self.status = status
        self.headers = dict(kopf or {})

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False


class Sitzung:
    def __init__(self, antworten=None):
        self.antworten = list(antworten or [])
        self.anfragen = []

    def _anfrage(self, art, url, **kw):
        self.anfragen.append((art, url, kw))
        a = self.antworten.pop(0)
        if isinstance(a, BaseException):
            raise a
        return Antwort(*a)

    def post(self, url, **kw):
        return self._anfrage("POST", url, **kw)

    def put(self, url, **kw):
        return self._anfrage("PUT", url, **kw)


class AntwortText(Antwort):
    def __init__(self, status, kopf=None, text=""):
        super().__init__(status, kopf)
        self._text = text

    async def text(self):
        return self._text


class SitzungLesen(Sitzung):
    """Wie Sitzung, dazu GET mit Rumpf: eine Antwort ist (status,), (status, kopf) oder (status, kopf, text)."""

    def get(self, url, **kw):
        self.anfragen.append(("GET", url, kw))
        a = self.antworten.pop(0)
        if isinstance(a, BaseException):
            raise a
        return AntwortText(*a)


class SitzungBox(SitzungLesen):
    """Die Box fuer die Integration seit S3: POST und PUT der Reihe nach wie Sitzung; GET liest das Relais (ein angenommener PUT stellt es
    um, wie an der Box), solange keine eigene Antwort in `lesungen` wartet."""

    def __init__(self, antworten=None, relais="threePhase", lesungen=None):
        super().__init__(antworten)
        self.relais = relais
        self.lesungen = list(lesungen or [])

    def put(self, url, **kw):
        a = super().put(url, **kw)
        if a.status < 300 or a.status == 422:
            self.relais = kw["json"]["value"]
        return a

    def get(self, url, **kw):
        if self.lesungen:
            self.antworten.insert(0, self.lesungen.pop(0))
            return super().get(url, **kw)
        self.anfragen.append(("GET", url, kw))
        return AntwortText(200, {}, json.dumps({"value": self.relais, "currentState": self.relais, "mode": "manual",
                                                "limitationReason": ""}))


def jwt(exp=None):
    nutz = {} if exp is None else {"exp": exp}
    teil = base64.urlsafe_b64encode(json.dumps(nutz).encode()).decode().rstrip("=")
    return f"kopf.{teil}.signatur"


LOG.clear()
hz = Hass(tempfile.mkdtemp(prefix="elli_", dir=WURZEL))
uhr_m, uhr_w = [1000.0], [T0]
TOKEN = jwt(T0 + 300)
hz.sitzung = Sitzung([(200, {"Authorization": TOKEN}), (200,), (200,)])
el = EL.ElliSchnittstelle(hz, ADRESSE, BENUTZER, PASSWORT, uhr=lambda: uhr_m[0], wanduhr=lambda: uhr_w[0])
ja = asyncio.run(el.phase_setzen("threePhase"))
uhr_m[0] += 254
ja2 = asyncio.run(el.phase_setzen("onePhase"))
anf = hz.sitzung.anfragen
k0 = anf[0][2]
check("UB70 Anmeldung wie FOXcore: POST an den Service-Zugang mit user/pass, ohne gehaltene Verbindung, TLS ohne Zertifikats- und "
      "Namenspruefung, Frist 8 s; das Token kommt im Kopf und geht ohne 'Bearer' zurueck; PUT auf das Phasenrelais",
      ja is True and ja2 is True and [(a[0], a[1]) for a in anf] == [
          ("POST", f"https://{ADRESSE}/api/v2/jwt/login"), ("PUT", f"https://{ADRESSE}/api/v2/system/relais-switch/state"),
          ("PUT", f"https://{ADRESSE}/api/v2/system/relais-switch/state")]
      and k0["data"] == {"user": BENUTZER, "pass": PASSWORT} and k0["headers"] == {"Connection": "close"}
      and k0["timeout"] == ("ClientTimeout", 8.0) and isinstance(k0["ssl"], ssl.SSLContext) and k0["ssl"].verify_mode == ssl.CERT_NONE
      and k0["ssl"].check_hostname is False and anf[1][2]["json"] == {"value": "threePhase"}
      and anf[1][2]["headers"] == {"Authorization": TOKEN, "Connection": "close"} and anf[2][2]["json"] == {"value": "onePhase"}
      and el.anmeldungen == 1 and el.letzter_fehler is None, (anf, el.anmeldungen))
uhr_m[0] += 2  # 256 s nach der Anmeldung: das Token (exp in 300 s) lebt bis exp weniger 45 s
hz.sitzung = Sitzung([(200, {"Authorization": jwt()}), (422,)])
neu_an = asyncio.run(el.phase_setzen("automatic"))
sitzung_neu = hz.sitzung
uhr_m[0] += 599
hz.sitzung = Sitzung([(401,), (200, {"Authorization": jwt(T0 + 99999)}), (200,)])
nach_401 = asyncio.run(el.phase_setzen("threePhase"))
bis_lang = el._token_bis - uhr_m[0]
check("UB71 Lebensdauer des Tokens: bis exp weniger 45 s, ohne lesbares exp 600 s, hoechstens 626 s; 422 gilt als angenommen; 401 heisst "
      "abgelaufen: genau ein Wiederholversuch mit frischer Anmeldung",
      neu_an is True and [a[0] for a in sitzung_neu.anfragen] == ["POST", "PUT"] and nach_401 is True
      and [a[0] for a in hz.sitzung.anfragen] == ["PUT", "POST", "PUT"] and el.anmeldungen == 3 and abs(bis_lang - 626.0) < 1e-6,
      (hz.sitzung.anfragen, el.anmeldungen, bis_lang))
faelle = []
for antworten, wert in (([(401,), (200, {"Authorization": jwt()}), (401,)], "onePhase"), ([(400,)], "onePhase"),
                        ([TimeoutError("zu langsam")], "onePhase"), ([(403,)], "onePhase")):
    hz.sitzung = Sitzung(antworten)
    el._token, el._token_bis = "alt", uhr_m[0] + 100
    faelle.append((asyncio.run(el.phase_setzen(wert)), el.letzter_fehler, [a[0] for a in hz.sitzung.anfragen]))
check("UB72 nicht angenommen: zweimal 401 (Token abgelaufen), 400 und 403 ohne Wiederholung, eine Transportstoerung ohne Wiederholung",
      faelle == [(False, "Token abgelaufen", ["PUT", "POST", "PUT"]), (False, "HTTP 400", ["PUT"]), (False, "TimeoutError", ["PUT"]),
                 (False, "HTTP 403", ["PUT"])], faelle)
faelle = []
for antworten in ([(401,)], [(500,)], [OSError(f"keine Verbindung zu {ADRESSE} fuer {BENUTZER}")], [(200, {})]):
    hz.sitzung = Sitzung(antworten)
    el._token = None
    faelle.append((asyncio.run(el.phase_setzen("onePhase")), el.letzter_fehler))
leer = EL.ElliSchnittstelle(hz, ADRESSE, BENUTZER, "")
hz.sitzung = Sitzung([])
faelle.append((asyncio.run(leer.phase_setzen("onePhase")), leer.letzter_fehler))
faelle.append((asyncio.run(el.phase_setzen("zweiPhasen")), el.letzter_fehler))
check("UB73 Anmeldung gescheitert (abgelehnt, HTTP 500, Netz, kein Token), nicht eingetragen, ein ungueltiger Wert: False mit der Art des "
      "Fehlers, nie mit Adresse oder Anmeldung; ohne Eintrag und mit ungueltigem Wert keine Anfrage",
      faelle == [(False, "Box lehnt die Anmeldung ab"), (False, "Anmeldung fehlgeschlagen (HTTP 500)"),
                 (False, "Box nicht erreichbar (OSError)"), (False, "Box lieferte kein Token"),
                 (False, "Adresse oder Anmeldung der Box fehlt"), (False, "ungueltiger Phasenwert")]
      and hz.sitzung.anfragen == [] and leer.eingetragen is False and el.eingetragen is True, faelle)
geheim = (ADRESSE, BENUTZER, PASSWORT, TOKEN)
protokoll = json.dumps(LOG, default=str)
check("UB74 die Anmeldung steht nirgends: nicht in der Darstellung, nicht im letzten Fehler, nicht im Protokoll",
      repr(el) == "ElliSchnittstelle(eingetragen=True)" and not any(s in protokoll for s in geheim)
      and not any(s in str(el.letzter_fehler) for s in geheim) and EL.ablauf(TOKEN) == T0 + 300 and EL.ablauf("kein.jwt") is None,
      [s for s in geheim if s in protokoll])

# ==============================================================================================================
# Teil B: die Integration
# ==============================================================================================================


class Integration(Anlage):
    """FOXhome ueber async_setup_entry mit den gegebenen Einstellungen (wie HA: danach werden die Entitaeten hinzugefuegt)."""

    def __init__(self, optionen, werte=None, speicher=None, t=T0, sitzung=None, stellbuch=None, register_fehlt=None, register_aus=None):
        aufraeumen(speicher)
        super().__init__(werte, t, mit_3a=True)
        # Stufe 2d (09.12.2026): Eintraege, die im Entitaetsregister fehlen oder deaktiviert sind (etwa der Ladeschalter ohne Ladestation)
        self.hass.register_fehlt, self.hass.register_aus = set(register_fehlt or ()), set(register_aus or ())
        if stellbuch is not None:
            # ein Neustart behaelt .storage: das Stellbuch einer frueheren Anlage (09.12.2026)
            ziel = os.path.join(self.ordner, ".storage", STB.DATEI)
            os.makedirs(os.path.dirname(ziel), exist_ok=True)
            shutil.copyfile(stellbuch, ziel)
        if sitzung is not None:
            self.hass.sitzung = sitzung  # HAs gemeinsame Sitzung schon beim Einrichten (S3: die erste Lesung der Phase beim Oeffnen)
        self.eintrag = A.Eintrag(options={**A.ALTE_SCHALTER, **(optionen or {})})  # ohne Angabe die vier alten Schalter aus (A.ALTE_SCHALTER)
        asyncio.run(paket.async_setup_entry(self.hass, self.eintrag))
        self.system = self.eintrag.runtime_data
        for x in self.hass.entitaeten:
            asyncio.run(x.async_added_to_hass())
        self.box = self.system.box_eigen
        self.aus = self.system.ausfuehrer

    def entitaet(self, klasse):
        return [x for x in self.hass.entitaeten if type(x).__name__ == klasse]

    def starten(self):
        for f in list(A.STARTS):
            f(self.hass)
        for _ in range(50):  # Erzeuger2 sieht alle 0,1 s nach, ob 2 seinen Stand hat
            offen = [s for s in A.SPAETER if s[2] and s[0] < 1]
            if not offen:
                break
            for s in offen:
                s[2] = False
                s[1](None)

    def entladen(self, neue_optionen=None):
        if neue_optionen is not None:
            self.eintrag.options = dict(neue_optionen)
        ok = asyncio.run(paket.async_unload_entry(self.hass, self.eintrag))
        for f in self.eintrag.beim_entladen:
            f()
        return ok


CF = importlib.import_module("custom_components.foxhome.config_flow")
KEIN = object()
gesehen = {}
vol_vorher = (CF.vol.Required, CF.vol.Optional)
CF.vol.Required = lambda name, default=KEIN: gesehen.__setitem__(name, ("pflicht", default)) or name
CF.vol.Optional = lambda name, default=KEIN: gesehen.__setitem__(name, ("frei", default)) or name
try:
    flow = CF.FoxhomeOptionsFlow()
    flow.config_entry = A.Eintrag(options={"uebernahme_foxcar": True, "uebernahme_box": True, "elli_adresse": ADRESSE,
                                           "elli_benutzer": BENUTZER, "elli_passwort": PASSWORT})
    form = asyncio.run(flow.async_step_init())
finally:
    CF.vol.Required, CF.vol.Optional = vol_vorher
leer = asyncio.run(flow.async_step_init({"uebernahme_foxcar": True, "uebernahme_box": True, "elli_adresse": "  " + ADRESSE + " ",
                                         "elli_benutzer": BENUTZER, "elli_passwort": ""}))
neu_pw = asyncio.run(flow.async_step_init({"uebernahme_foxcar": True, "uebernahme_box": True, "elli_passwort": "anderes-kennwort-9"}))
# 09.12.2026, Stufe 2d der Gliederung: der Schalter 'Box stellen uebernehmen' steht nicht mehr im Dialog (er gilt als an); bis Stufe
# 3f blieb sein gespeicherter Stand, seitdem faellt er beim Speichern weg (mit "FOXcar uebernehmen"); eine Eingabe zaehlt nicht
check("UB75 Einstellungen: seit Stufe 2d ohne den Schalter 'Box stellen uebernehmen' (sein gespeicherter Stand faellt seit 3f beim "
      "Speichern weg); Adresse und "
      "Benutzer mit dem gespeicherten Stand voreingestellt, das Passwort nie (Passwortfeld ohne Voreinstellung); leer gelassen bleibt das "
      "gespeicherte, fehlen Adresse und Benutzer, bleiben die gespeicherten; Leerzeichen um die Adresse fallen weg",
      "uebernahme_box" not in gesehen and gesehen.get("elli_adresse") == ("frei", ADRESSE)
      and gesehen.get("elli_benutzer") == ("frei", BENUTZER) and gesehen.get("elli_passwort") == ("frei", KEIN)
      and form["data_schema"]["elli_passwort"].konfig.type == "password"
      and leer["data"]["elli_adresse"] == ADRESSE and leer["data"]["elli_passwort"] == PASSWORT
      and "uebernahme_box" not in leer["data"] and "uebernahme_foxcar" not in leer["data"]
      and neu_pw["data"]["elli_passwort"] == "anderes-kennwort-9" and neu_pw["data"]["elli_adresse"] == ADRESSE
      and neu_pw["data"]["elli_benutzer"] == BENUTZER, ({k: v for k, v in gesehen.items() if k.startswith("elli")}, leer, neu_pw))

BOX_KLASSEN = ("FoxcarBox", "FoxcarLaden", "FoxcarNotAus", "FoxcarLadeleistung", "FoxcarLadungBeenden", "FoxcarPhasenwahl")
ib = Integration({"uebernahme_foxcar": True}, {STELLT_NICHT: "on"}, register_fehlt={LADEN_SW})
ib.fremd("switch", "turn_on", {"entity_id": LADEN_SW}, T0 + 5)
ib.setzen(STECKER, "Preparing", T0 + 6)
ib.entladen()
ordner_speicher = os.path.join(ib.ordner, ".storage")
check("UB80 ohne Ladestation in HA (bis Stufe 2d, Schritt 8 auch mit 'Box stellen uebernehmen' aus, vor 2d der Standard): nur die "
      "Plattform sensor (seit Schritt 8 dazu switch und number der Geraete, die immer FOXhomes sind), keine der sechs Entitaeten, keine eigene Box, keine Verriegelung, kein Stellbuch, kein Speicher, kein Aufruf "
      "von 3b, keine Wache (bis Schritt 8 dazu: der Box-Schatten ohne Uebernahme); seit Stufe 5c1 dazu die Plattformen der Einstellungen "
      "des Autos, seit 5c2a device_tracker (der Parkplatz); seit 0.21.0 select mit den Geraeten (die Wahl der Ueberschussgeraete) gleich "
      "nach number",
      ib.hass.config_entries.weitergeleitet == ["sensor", "switch", "number", "select", "time", "text", "button", "device_tracker"]
      and ib.system.box_eigen is None
      and not [x for x in ib.hass.entitaeten if type(x).__name__ in BOX_KLASSEN] and ib.aus.verriegelung is None
      and ib.aus.stellbuch is None and ib.aus.elli is None and SPEICHER not in A.SPEICHER and SPEICHER not in A.AUSSTEHEND
      and not (os.path.isdir(ordner_speicher) and STB.DATEI in os.listdir(ordner_speicher))
      and all(v == 0 for v in ib.aus.je_teil["3b"].values()) and not hasattr(ib.system, "box")
      and getattr(ib.system.laden, "box", None) is None and "3b" not in ib.system.schatten.weiche._erzeuger
      and not [g for g in ib.welt.gerufen if g["dienst"][0] in ("ocpp", "foxcore")],
      (ib.hass.config_entries.weitergeleitet, ib.system.box_eigen, A.SPEICHER.keys(), ib.aus.je_teil))
lese = ib.entitaet("FoxhomeLesesystem")[0].extra_state_attributes
z_ib = ib.system.zustaende()
# Seit Stufe 2d, Schritt 9 (10.12.2026) umgekehrt: bis dahin nannte der Katalog ohne Box FOXcores Status (aufgenommen mit dessen Wert) und
# die Bedienung der Karte FOXcores Entitaeten ohne Vorgaenger
check("UB81 ohne Box: der Katalog nennt trotzdem FOXhomes Status (sensor.foxcar_box, Vorgaenger FOXcores), die Bedienung der Karte "
      "FOXhomes Entitaeten mit FOXcores als Vorgaenger; aufgenommen wird kein Wert, auch wenn FOXcores Status einen hat (seit Stufe 2d, "
      "Schritt 9)",
      [g for g in lese["katalog"] if g["name"] == "foxwallbox_status"][0]["entity_id"] == "sensor.foxcar_box"
      and [g for g in lese["katalog"] if g["name"] == "foxwallbox_status"][0]["vorgaenger"] == STATUS_FC
      and lese["bedienung"]["laden"] == {"entity_id": "switch.foxcar_laden", "vorgaenger": WUNSCH_FC}
      and lese["bedienung"] == KAT.bedienung() and getattr(ib.hass.states.get(STATUS_FC), "state", None) == "Frei"
      and "sensor.foxcar_box" in z_ib and z_ib["sensor.foxcar_box"] is None and STATUS_FC not in z_ib,
      (lese["bedienung"], z_ib.get("sensor.foxcar_box")))

ia = Integration({"uebernahme_foxcar": True, "uebernahme_box": False}, {STELLT_NICHT: "on"})
check("UB80a seit Stufe 2d, Schritt 8 schaltet ein gespeichertes 'Box stellen uebernehmen' aus (vor 2d der Standard) die Box nicht mehr "
      "ab: mit der Ladestation die eigene Box mit ihren sechs Entitaeten, offen, mit Verriegelung und Stellbuch",
      ia.system.box_eigen is not None and len([x for x in ia.hass.entitaeten if type(x).__name__ in BOX_KLASSEN]) == 6
      and ia.box.offen and ia.aus.verriegelung == ia.box.verriegelung and ia.aus.stellbuch is not None,
      (ia.system.box_eigen, [type(x).__name__ for x in ia.hass.entitaeten]))
ia.entladen()

AN = {"uebernahme_foxcar": True, "uebernahme_box": True}
ANGESTECKT = {STECKER: "Preparing", TX: "5", FREIGABE: "on", LADEN_SW: "on", STATUS_FC: "Bereit", WUNSCH_FC: "off"}

# Stufe 2d der Gliederung (09.12.2026): die Box gibt es nur, wenn es die Ladestation in HA gibt (box_eigen.ladestation_da: der Ladeschalter
# der ocpp-Integration im Entitaetsregister, nicht deaktiviert); ist das Register nicht lesbar, gilt sie als da (wie vor 2d)
h_ls = A.Hass(tempfile.mkdtemp(prefix="ladestation_", dir=WURZEL))
ls_da = BE.ladestation_da(h_ls)
h_ls.register_fehlt = {LADEN_SW}
ls_fehlt = BE.ladestation_da(h_ls)
h_ls.register_fehlt, h_ls.register_aus = set(), {LADEN_SW}
ls_aus = BE.ladestation_da(h_ls)
h_ls.register_aus = {VERF_SW}
ls_anderer = BE.ladestation_da(h_ls)
er_vorher = BE.er.async_get


def _kaputt(_hass):
    raise RuntimeError("Register nicht lesbar")


BE.er.async_get = _kaputt
try:
    ls_kaputt = BE.ladestation_da(h_ls)
finally:
    BE.er.async_get = er_vorher
check("UB2D1 Stufe 2d: die Ladestation gilt als da, wenn ihr Ladeschalter im Entitaetsregister steht und nicht deaktiviert ist; fehlt er "
      "oder ist er deaktiviert, nicht (ein anderer deaktivierter Eintrag zaehlt nicht); ist das Register nicht lesbar, gilt sie als da",
      ls_da is True and ls_fehlt is False and ls_aus is False and ls_anderer is True and ls_kaputt is True,
      str((ls_da, ls_fehlt, ls_aus, ls_anderer, ls_kaputt)))
for ls_name, ls_register in (("ohne Ladestation", {"register_fehlt": {LADEN_SW}}), ("Ladestation deaktiviert", {"register_aus": {LADEN_SW}})):
    i_ls = Integration(AN, dict(ANGESTECKT, **{STELLT_NICHT: "on"}), **ls_register)
    check(f"UB2D2 Stufe 2d, {ls_name}: trotz 'Box stellen uebernehmen' keine eigene Box, keine der sechs Entitaeten, keine Verriegelung, "
          "kein Stellbuch, kein Aufruf von 3b; FOXcar (Baustein 1) ist uebernommen",
          i_ls.system.box_eigen is None and not [x for x in i_ls.hass.entitaeten if type(x).__name__ in BOX_KLASSEN]
          and i_ls.aus.verriegelung is None and i_ls.aus.stellbuch is None and all(v == 0 for v in i_ls.aus.je_teil["3b"].values())
          and i_ls.system.schatten.uebernommen is True,
          (ls_name, i_ls.system.box_eigen, [type(x).__name__ for x in i_ls.hass.entitaeten]))
    i_ls.entladen()
ic = Integration(AN, dict(ANGESTECKT, **{STELLT_NICHT: "on"}))
check("UB2D3 Stufe 2d: mit der Ladestation (Ladeschalter im Register, aktiv) die eigene Box mit ihren sechs Entitaeten",
      ic.system.box_eigen is not None and len([x for x in ic.hass.entitaeten if type(x).__name__ in BOX_KLASSEN]) == 6,
      str([type(x).__name__ for x in ic.hass.entitaeten]))
sechs = {type(x).__name__: x for x in ic.hass.entitaeten if type(x).__name__ in BOX_KLASSEN}
lese = ic.entitaet("FoxhomeLesesystem")[0].extra_state_attributes


def eid_aus_name(name):
    return "".join(c if c.isalnum() else "_" for c in name.lower()).replace("__", "_").strip("_")


# Seit Stufe 1 der Gliederung (09.12.2026, teile.py): Namen ohne Geraet am Geraet FOXcar Box, die Kennungen setzen die Entitaeten selbst;
# HA zeigt "FOXcar Box" und das Geraet davor ("FOXcar Box Laden")
check("UB82 eingeschaltet: die vier Plattformen dazu, genau die sechs Entitaeten mit festen Kennungen am Geraet FOXcar Box (in HA "
      "'FOXcar Box ...'), alle ohne Abfrage (seit Stufe 5c1 dazu time und text der Einstellungen des Autos, seit 5c2a device_tracker)",
      ic.hass.config_entries.weitergeleitet == ["sensor", "switch", "number", "button", "select", "time", "text", "device_tracker"]
      and len(sechs) == 6
      and len([x for x in ic.hass.entitaeten if type(x).__name__ in BOX_KLASSEN]) == 6
      and sorted(x.entity_id for x in sechs.values()) == sorted(SECHS)
      and sorted(f"{d}.foxcar_{eid_aus_name(x._attr_name)}" for d, x in zip(("switch", "switch", "number", "button", "select"),
                                                                            [sechs[k] for k in BOX_KLASSEN[1:]]))
      == sorted(SECHS[1:])  # SECHS[0] ist der Zustand sensor.foxcar_box, ohne eigenen Namen
      and sechs["FoxcarBox"]._attr_name is None and {x._attr_device_info["name"] for x in sechs.values()} == {"FOXcar Box"}
      and all(x._attr_has_entity_name is True for x in sechs.values())
      and [sechs[k]._attr_unique_id for k in BOX_KLASSEN] == ["eintrag1_foxcar_box", "eintrag1_foxcar_laden", "eintrag1_foxcar_not_aus",
                                                              "eintrag1_foxcar_ladeleistung", "eintrag1_foxcar_ladung_beenden",
                                                              "eintrag1_foxcar_phasenwahl"]
      and all(x.should_poll is False for x in sechs.values()) and sechs["FoxcarLadeleistung"]._attr_native_min_value == 1380.0
      and sechs["FoxcarLadeleistung"]._attr_native_max_value == 11000.0 and sechs["FoxcarPhasenwahl"]._attr_options == [
          "Automatik", "1-phasig", "3-phasig"], (ic.hass.config_entries.weitergeleitet, sorted(sechs)))
zentrale_g = getattr(ic.hass, "angelegte_geraete", {}).get(("foxhome", "eintrag1_zentrale"))
an_zentrale = [x for x in ic.hass.entitaeten if x._attr_device_info["identifiers"] == {("foxhome", "eintrag1_zentrale")}]
check("UB131 Stufe 1 der Gliederung: die Einrichtung legt das Geraet der Zentrale an (FOXhome, Dienst, am Eintrag); jede Entitaet steht an "
      "einem Geraet, jedes ausser der Zentrale haengt an ihr; an der Zentrale Lesesystem und Schatten",
      zentrale_g is not None and zentrale_g.config_entry_id == "eintrag1" and zentrale_g.name == "FOXhome"
      and zentrale_g.entry_type == "service"
      and all(x._attr_device_info.get("via_device_id") == zentrale_g.id for x in ic.hass.entitaeten if x not in an_zentrale)
      and all("via_device_id" not in x._attr_device_info for x in an_zentrale) and an_zentrale
      and all(x.entity_id.startswith("sensor.foxhome_") for x in an_zentrale),
      (zentrale_g, sorted(x.entity_id for x in an_zentrale)))
check("UB83 eingeschaltet: Verriegelung, Stellbuch in .storage, ohne Anmeldung keine Schnittstelle; der Katalog nimmt den Status bei "
      "sensor.foxcar_box (Vorgaenger FOXcores), die Karte bedient FOXhomes Entitaeten; die Quellenweiche hat 3b fuer 1, 2 und 3a",
      ic.aus.verriegelung == ic.box.verriegelung and ic.aus.stellbuch.pfad == os.path.join(ic.ordner, ".storage", STB.DATEI)
      and ic.aus.elli is None and [g for g in lese["katalog"] if g["name"] == "foxwallbox_status"][0]["entity_id"] == "sensor.foxcar_box"
      and [g for g in lese["katalog"] if g["name"] == "foxwallbox_status"][0]["vorgaenger"] == STATUS_FC
      and lese["bedienung"]["laden"] == {"entity_id": "switch.foxcar_laden", "vorgaenger": WUNSCH_FC}
      and ic.system.laden.gebunden.get("schalter") == ("3b", "wunsch")
      and ic.system.laden.gebunden.get("status") == ("3b", "wort")
      and ic.system.laden.gebunden.get("leistung") == ("3b", "sollwert") and ic.system.schatten.gebunden.get("box") == ("3b", "wort")
      and callable(ic.system.laden.box) and ic.system.laden.box() is ic.box and ic.box.offen and ic.box.anfang == "neu",
      (ic.aus.stellbuch, lese["bedienung"], ic.system.laden.gebunden))
z_fehlt = ic.system.zustaende().get("sensor.foxcar_box")
ic.hass.states.werte["sensor.foxcar_box"] = A.Zustand("unavailable", {}, geaendert=T0)
z_nv = ic.system.zustaende().get("sensor.foxcar_box")
ic.hass.states.werte["sensor.foxcar_box"] = A.Zustand("Angesteckt", {"verriegelung": "offen"}, geaendert=T0)
z_eigen = ic.system.zustaende().get("sensor.foxcar_box")
del ic.hass.states.werte["sensor.foxcar_box"]
# Seit Stufe 2d, Schritt 9 (10.12.2026) umgekehrt: bis dahin nahm das Lesesystem den Vorgaenger auf, solange sensor.foxcar_box fehlte oder
# nicht verfuegbar war (FOXcore stellte dann; FOXcores Status gibt es seit S8 am 07.12. nicht mehr)
check("UB78 das Lesesystem nimmt den Status der Box nur bei sensor.foxcar_box auf: fehlt er, kein Wert, nicht verfuegbar bleibt nicht "
      "verfuegbar; FOXcores Status (der Vorgaenger, hier 'Bereit') wird nie gelesen",
      z_fehlt is None and z_nv == ("unavailable", {}) and z_eigen == ("Angesteckt", {"verriegelung": "offen"})
      and getattr(ic.hass.states.get(STATUS_FC), "state", None) == "Bereit" and STATUS_FC not in ic.system.zustaende(),
      (z_fehlt, z_nv, z_eigen))
ic.starten()
n0 = len(ic.welt.gerufen)
lm = [g for g in ic.welt.gerufen if g["dienst"][:2] == ("input_select", "select_option")]
laden_x = sechs["FoxcarLaden"]
laden_x._context = A.Context(user_id=NUTZER)
ic.zeit(T0 + 60)
asyncio.run(laden_x.async_turn_on())
start_rufe = ic.gerufen(n0)
lm_start = ic.system.einstellungen.werte["lademodus"]
n1 = len(ic.welt.gerufen)
ic.zeit(T0 + 120)
asyncio.run(laden_x.async_turn_off())
pause_rufe = ic.gerufen(n1)
# seit Stufe 5c1 (12.12.2026) zieht 3a den Lademodus in FOXhomes Einstellung nach (im Prozess, select.foxcar_lademodus), kein Dienst an
# den Helfer; der Helfer bleibt, wie er war
check("UB84 Start und Pause von Hand an switch.foxcar_laden: FOXhomes Box stellt (Grenze 4140 W, dann 0 W), und 3a zieht den Lademodus "
      "nach wie heute bei FOXcores Schalter (sofort, nicht; seit Stufe 5c1 in der eigenen Einstellung, ohne Dienst); FOXcores Schalter "
      "bleibt unberuehrt",
      ic.system.laden.bereit and lm == [] and start_rufe == [profil(5, 4140)] and lm_start == "sofort"
      and pause_rufe == [profil(5, 0)] and ic.system.einstellungen.werte["lademodus"] == "nicht"
      and ic.system.einstellungen.herkunft["lademodus"] == "eigen" and ic.hass.states.get(LADEMODUS).state == "offen",
      (start_rufe, pause_rufe, lm_start, ic.system.einstellungen.werte["lademodus"]))
n0 = len(ic.welt.gerufen)
b0 = len(ic.belege())
ic.zeit(T0 + 180)
asyncio.run(ic.system.laden._rufen(L.Aufruf(T0 + 180, "ladeplan", "ein", "schalter", "{}")))
check("UB85 3a offen: der Befehl an die Box geht im Prozess an FOXhomes Box (Bedienung hand), nicht an FOXcores FOXwallbox; 3a zieht "
      "den Lademodus nicht nach (kein Mensch); ohne Box-Zugang scheitert die Phase dabei sichtbar (seit Stufe 2d, Schritt 4, UB113)",
      ic.gerufen(n0) == [profil(5, 4140)] and ic.system.laden.an_die_box == 1
      and [(b["weg"], b["quelle"], b["wunsch_laden"], b["ergebnis"]) for b in ic.belege(b0)] == [
          ("rest", "hand", None, "fehlgeschlagen"), ("ocpp", "hand", "ein", "abgesetzt")]
      and ic.system.einstellungen.werte["lademodus"] == "nicht", (ic.gerufen(n0), ic.belege(b0)))
n0 = len(ic.welt.gerufen)
ic.fremd("switch", "turn_off", {"entity_id": LADEN_SW}, T0 + 190)
check("UB79 eingeschaltet verdrahtet: ruft ein anderer Absender (bis S8: FOXcore) bei offener Verriegelung die Box, meldet die Wache es "
      "ans Handy; FOXhomes eigene Aufrufe davor (drei) erkennt sie an ihrem Kontext (seit Stufe 2d, Schritt 8 selbst, bis dahin der "
      "Box-Schatten)",
      [x[:2] for x in ic.gerufen(n0)] == [("notify", U.HANDY_DIENST)] and ic.box.zaehler["wache"] == 1,
      (ic.gerufen(n0), ic.box.zaehler))
n0, w0 = len(ic.welt.gerufen), ic.box.zaehler["wache"]
ic.fremd("input_boolean", "turn_on", {"entity_id": "input_boolean.etwas_anderes"}, T0 + 191)
ic.fremd("light", "turn_on", {"entity_id": ["light.flur"]}, T0 + 192)
w_fremd = ic.box.zaehler["wache"]
ic.fremd("switch", "turn_on", {"entity_id": [VERF_SW, "switch.etwas_anderes"]}, T0 + 193)
w_liste = ic.box.zaehler["wache"]
ic.fremd("ocpp", "reset", {"devid": "charger"}, T0 + 194)
w_ocpp = ic.box.zaehler["wache"]
ic.fremd("ocpp", "reset", {"devid": "charger"}, T0 + 195, mensch=True)
ic.fremd("switch", "turn_off", {"entity_id": LADEN_SW}, T0 + 196, automation=True)
check("UB132 seit Stufe 2d, Schritt 8 hoert die eigene Box selbst auf die Dienstaufrufe (bis dahin gab der Box-Schatten sie weiter): "
      "fremde Aufrufe an andere Entitaeten weckt die Wache nicht, einer an die Box (auch als Liste, erste Entitaet) und jeder an ocpp "
      "schon, ein Mensch oder eine Automation nie; innerhalb der Stunde nur gezaehlt, ohne Meldung",
      w_fremd == w0 and w_liste == w0 + 1 and w_ocpp == w0 + 2 and ic.box.zaehler["wache"] == w0 + 2 and ic.gerufen(n0) == []
      and ic.box.wache_zuletzt["dienst"] == "ocpp.reset",
      (w0, w_fremd, w_liste, w_ocpp, ic.box.zaehler["wache"], ic.gerufen(n0), ic.box.wache_zuletzt))
ic.setzen(SOLLWERT_FC, "6900.0", T0 + 200)  # FOXcores Schieber steht anders als FOXhomes Sollwert (bis Schritt 4: der Spiegel)
# die Box ist nicht verfuegbar, ohne Not-Aus-Riegel (bis Stufe 2d, Schritt 5 machte die Rueckgabe sie beim Ausschalten verfuegbar)
ic.setzen(VERF_SW, "off", T0 + 201)
n0 = len(ic.welt.gerufen)
ic.entladen()
check("UB86 Neuladen mit unveraenderter Einstellung: kein Abgleich des Not-Aus, obwohl die Box ohne Riegel nicht verfuegbar ist, kein "
      "Aufruf (seit Stufe 2d, Schritt 5 gibt es keine Rueckgabe mehr, auch bis dahin keine beim Neuladen); die Box speichert ihren Stand "
      "und stellt nichts mehr",
      ic.gerufen(n0) == [] and ic.box.entladen and A.SPEICHER.get(SPEICHER, {}).get("sollwert_w") == 4200.0, ic.gerufen(n0))
speicher_ic = copy.deepcopy(A.SPEICHER)
id_ = Integration(AN, dict(ANGESTECKT, **{STELLT_NICHT: "on", SOLLWERT_FC: "6900.0"}), speicher=speicher_ic)
id_.starten()
start_d = id_.gerufen()
id_.setzen(SOLLWERT_FC, "6210.0", T0 + 30)
id_.setzen(VERF_SW, "off", T0 + 31)
n0, b0 = len(id_.welt.gerufen), len(id_.belege())
id_.entladen({"uebernahme_foxcar": True, "uebernahme_box": False})
check("UB87 nach dem Neuladen Sollwert aus dem eigenen Speicher (seit Stufe 2d, Schritt 4 ohne Spiegel in FOXcores Schieber, der anders "
      "steht); seit Schritt 5 entlaedt das Ausschalten von 'Box stellen uebernehmen' nur: kein Abgleich, obwohl die Box ohne Riegel "
      "nicht verfuegbar ist, kein Aufruf, kein Beleg (bis dahin machte die Rueckgabe sie zuerst verfuegbar)",
      start_d == [] and id_.box.z.sollwert_w == 4200.0 and id_.gerufen(n0) == [] and id_.belege(b0) == [] and id_.box.entladen
      and id_.hass.states.get(SOLLWERT_FC).state == "6210.0", (start_d, id_.gerufen(n0), id_.belege(b0)))
ie = Integration(AN, dict(ANGESTECKT, **{STELLT_NICHT: "on"}))
ie.starten()
ie.setzen(SOLLWERT_FC, "6210.0", T0 + 30)
ie.setzen(VERF_SW, "off", T0 + 31)
n0, b0 = len(ie.welt.gerufen), len(ie.belege())
ie.entladen({"uebernahme_foxcar": False, "uebernahme_box": True})
check("UB88 ebenso das Entladen mit gespeichertem false unter Zug A (seit Teil 8d-C schaltet es nichts mehr aus): kein Aufruf, kein "
      "Beleg, die Box entladen (bis Stufe 2d, Schritt 5 gab es ebenso zurueck: die Verfuegbarkeit der Box, Beleg Quelle rueckgabe; bis "
      "Schritt 4 zuerst der Spiegel in FOXcores Schieber)",
      ie.gerufen(n0) == [] and ie.belege(b0) == [] and ie.box.entladen, (ie.gerufen(n0), ie.belege(b0)))
ig = Integration(AN, dict(ANGESTECKT, **{STELLT_NICHT: "off"}))
ig.starten()
n0 = len(ig.welt.gerufen)
asyncio.run(ig.system.laden._rufen(L.Aufruf(T0 + 10, "ladeplan", "ein", "schalter", "{}")))
zu_rufe = ig.gerufen(n0)
ig.setzen(STELLT_NICHT, "on", T0 + 20, mensch=True)
ig.entladen({"uebernahme_foxcar": True, "uebernahme_box": False})
ih = Integration({"uebernahme_box": True}, dict(ANGESTECKT, **{STELLT_NICHT: "on"}))
ih_lage = (getattr(ih.box, "offen", None), getattr(ih.box, "grund", "keine Box"))  # ohne Box kein Absturz
ih.entladen()
check("UB89 seit Stufe 2d geht der Befehl von 3a auch mit 'stellt nicht' off an FOXhomes Box (bis dahin an FOXcores FOXwallbox: die Box "
      "war zu), als Bedienung: die Grenze in die offene Ladung; 'Box stellen uebernehmen' mit gespeichertem false unter Zug A (seit Teil "
      "8d-C ohne Wirkung) haelt die Box nicht mehr zu (bis dahin: keine Quellenweiche)",
      zu_rufe == [profil(5, 4140)] and ig.system.laden.an_die_box == 1 and ih_lage == (True, None) and ih.welt.gerufen == []
      and ih.hass.config_entries.weitergeleitet == ["sensor", "switch", "number", "button", "select", "time", "text", "device_tracker"],
      (zu_rufe, ih_lage))

MIT_ELLI = dict(AN, elli_adresse=ADRESSE, elli_benutzer=BENUTZER, elli_passwort=PASSWORT)
ohne_pw = Integration(dict(MIT_ELLI, elli_passwort=""), dict(ANGESTECKT, **{STELLT_NICHT: "on"}))
ohne_pw_elli = ohne_pw.aus.elli
ohne_pw.entladen()
LOG.clear()
TOKEN_J, TOKEN_J2 = jwt(T0 + 600), jwt(T0 + 900)
# S3: die Box antwortet schon beim Einrichten (die erste Lesung der Phase beim Oeffnen); POST und PUT der Reihe nach, GET aus dem Relais
ij = Integration(MIT_ELLI, dict(ANGESTECKT, **{STELLT_NICHT: "on"}), sitzung=SitzungBox(
    [(200, {"Authorization": TOKEN_J}), (200,), (401,), (200, {}), (200, {"Authorization": TOKEN_J2}),
     OSError(f"{ADRESSE} {BENUTZER} weg")]))
ij.starten()
check("UB76 die lokale Schnittstelle der Box nur mit Adresse, Benutzer und Passwort (fehlt eins: keine)",
      isinstance(ij.aus.elli, EL.ElliSchnittstelle) and ij.aus.elli.eingetragen and ohne_pw_elli is None, (ij.aus.elli, ohne_pw_elli))
phase_x = [x for x in ij.hass.entitaeten if type(x).__name__ == "FoxcarPhasenwahl"][0]
anfragen_start, phase_start = [a[0] for a in ij.hass.sitzung.anfragen], phase_x.current_option
b0, n0 = len(ij.belege()), len(ij.welt.gerufen)
for t, wert in ((T0 + 60, "1-phasig"), (T0 + 1000, "3-phasig"), (T0 + 1060, "Automatik")):
    ij.zeit(t)
    phase_x._context = A.Context(user_id=NUTZER)
    asyncio.run(phase_x.async_select_option(wert))
anfragen = ij.hass.sitzung.anfragen
phase_ende = phase_x.current_option
pb_ij = ij.entitaet("FoxcarBox")[0].extra_state_attributes["phase_box"]
ij.entladen()
geheim = (ADRESSE, BENUTZER, PASSWORT, TOKEN_J, TOKEN_J2)
alles = json.dumps({"zustaende": {e: (z.state, z.attributes) for e, z in ij.hass.states.werte.items()},
                    "entitaeten": [(type(x).__name__, getattr(x, "native_value", None), getattr(x, "extra_state_attributes", None))
                                   for x in ij.hass.entitaeten],
                    "ereignisse": ij.hass.bus.gefeuert, "stellbuch": ij.aus.stellbuch.letzte(100), "protokoll": LOG,
                    "belege": ij.aus.belege, "darstellung": [repr(ij.aus.elli), repr(ij.aus)]}, default=str)
check("UB77 Phasenwahl an select.foxcar_phasenwahl ueber die lokale Schnittstelle (HAs gemeinsame Sitzung): angenommen, dann eine "
      "abgelehnte Anmeldung (kein Token) und ein Netzfehler; seit S3 liest FOXhome die Phase beim Oeffnen und nach jeder Auffrischung "
      "selbst mit derselben Schnittstelle (die Lesung nach der abgelehnten Anmeldung meldet sich neu an, zaehlt das 401) und zeigt, was "
      "die Box hat (1-phasig); die Anmeldung steht nirgends (Zustaende, Attribute, Ereignisse, Stellbuch, Protokoll, Darstellung), nur in "
      "der Anfrage an die Box",
      anfragen_start == ["POST", "GET"] and phase_start == "3-phasig"
      and [a[0] for a in anfragen] == ["POST", "GET", "PUT", "GET", "PUT", "POST", "POST", "GET", "PUT", "GET"]
      and anfragen[0][2]["data"] == {"user": BENUTZER, "pass": PASSWORT} and ij.gerufen(n0) == []
      and [(b["weg"], b["ergebnis"], b["wunsch_phase"]) for b in ij.belege(b0)] == [
          ("rest", "abgesetzt", "onePhase"), ("rest", "fehlgeschlagen", "threePhase"), ("rest", "fehlgeschlagen", "automatic")]
      and phase_ende == "1-phasig" and pb_ij["quelle"] == "box" and pb_ij["wert"] == "onePhase" and pb_ij["abgelaufen"] == 1
      and pb_ij["ausfaelle"] == 0 and not [s for s in geheim if s in alles],
      ([a[:2] for a in anfragen], ij.belege(b0), phase_ende, pb_ij, [s for s in geheim if s in alles]))

# ==============================================================================================================
# Teil C: Zufallslaeufe
# ==============================================================================================================
BOX_RUFE = {("switch", LADEN_SW), ("switch", VERF_SW), ("input_boolean", FREIGABE)}  # bis Stufe 2d, Schritt 4 auch der Spiegel
AN_FOXCORE = (SOLLWERT_FC, NOTAUS_FC, WUNSCH_FC, STELLT_NICHT)


def ziel_der_box(g):
    dom, _srv, daten = g["dienst"]
    return dom == "ocpp" or (dom, daten.get("entity_id")) in BOX_RUFE


def an_foxcore(g):
    """Seit Stufe 2d, Schritt 4 ruft FOXhome nichts mehr bei FOXcore (bis dahin den Spiegel in Schieber und Not-Aus)."""
    dom, _srv, daten = g["dienst"]
    return dom == "foxcore" or daten.get("entity_id") in AN_FOXCORE


def zufall(saat, schritte=48):
    r = random.Random(saat)
    lage = r.choice(["on", "on", "on", "off", "unavailable"])
    r.random()  # bis Stufe 2d: Zug A (in 10 % aus); gezogen wie bisher, damit die Laeufe dieselben bleiben
    st = Stand({STELLT_NICHT: lage, STECKER: r.choice(["Available", "Preparing", "Charging", "SuspendedEV"]), TX: r.choice(["0", "5"]),
                LADEN_SW: r.choice(["on", "off"]), FREIGABE: r.choice(["on", "off"])},
               elli=ElliAttrappe([r.random() > 0.2 for _ in range(60)]))
    t = T0
    tx = 5
    abweichungen = []
    for i in range(schritte):
        t += r.uniform(0.5, 25.0)
        st.zeit(t)
        art = r.choice(["stecker", "tx", "takt", "takt", "laden", "leistung", "beenden", "notaus", "phase", "fremd", "riegel", "riegel",
                        "minute", "wecken"])
        if r.random() < 0.15:
            st.welt.waehrend.append(lambda: st.setzen(STELLT_NICHT, r.choice(["off", "unavailable", "unknown", "on"])))
        if art == "stecker":
            st.setzen(STECKER, r.choice(["Available", "Preparing", "Charging", "SuspendedEV", "SuspendedEVSE", "Finishing", "Faulted"]))
        elif art == "tx":
            tx += 1
            st.setzen(TX, str(tx) if r.random() < 0.7 else "0")
        elif art == "takt":
            st.takt()
        elif art in ("laden", "leistung", "beenden", "notaus", "phase"):
            wert = {"laden": r.random() < 0.6, "leistung": r.choice([0.0, 1000.0, 1380.0, 4200.0, 6900.0, 11000.0]), "beenden": None,
                    "notaus": r.random() < 0.3, "phase": r.choice(["onePhase", "threePhase", "automatic"])}[art]
            asyncio.run(st.box.bedienen_warten(art, wert, mensch=r.random() < 0.7))
        elif art == "fremd":
            st.fremd("switch", r.choice(["turn_on", "turn_off"]), {"entity_id": r.choice([LADEN_SW, VERF_SW])})
        elif art == "riegel":
            neu = r.choice(["on", "on", "on", "off", "unavailable", "unknown", None])
            if neu is None:
                st.entfernen(STELLT_NICHT)
            else:
                st.setzen(STELLT_NICHT, neu, mensch=True)
        elif art == "minute":
            st.minute(t)
        else:
            st.wecken(t)
        st.welt.waehrend.clear()
        sn = st.hass.states.get(STELLT_NICHT)
        if st.box.offen is not True or st.box.grund is not None:  # seit Stufe 2d offen in jeder Lage (bis dahin nur mit "on" und Zug A)
            abweichungen.append((i, art, "zu", st.box.grund, None if sn is None else sn.state))
    for g in st.welt.gerufen:
        if ziel_der_box(g) and (g["kontext"] is None or g["kontext"].user_id is not None or not st.aus.ist_eigen(g["kontext"].id)):
            abweichungen.append(("Aufruf ohne eigenen Kontext", g["dienst"][:2]))
        if an_foxcore(g):
            abweichungen.append(("Aufruf an FOXcore", g["dienst"][:2]))
    st.entladen()
    rufe = [g for g in st.welt.gerufen if ziel_der_box(g)]
    ohne_sn = sum(1 for g in rufe if g["stellt_nicht"] != "on")
    return abweichungen, len(rufe), st.box.zaehler["verriegelt"] + st.aus.je_teil["3b"]["verriegelt"], st.h18(), ohne_sn


# ==============================================================================================================
# UB93-UB100 S2 (Plan zum Abschalten von FOXcore, 06.12.2026): die Verriegelung ohne FOXcore. Offen, wenn FOXcores Eintrag geloescht
# oder deaktiviert ist (ein ignorierter Fund zaehlt nicht), auch ohne "stellt nicht"; ein aktiver Eintrag fragt weiter den Schalter,
# auch wenn er nicht geladen ist. Die Folgen wie HA 2026.10 (config_entries.py, helpers/entity.py): Deaktivieren setzt erst disabled_by
# und entlaedt dann (FOXcores Entitaeten unavailable); Loeschen entlaedt erst (unavailable, der Eintrag noch aktiv), nimmt dann den
# Eintrag heraus und zuletzt die Entitaeten (Zustand weg).
OHNE_FC = {STELLT_NICHT: None, NOTAUS_FC: None, SOLLWERT_FC: None, STATUS_FC: None, WUNSCH_FC: None, PHASENWAHL_FC: None,
           STECKER: "SuspendedEV", TX: "9", FREIGABE: "on", LADEN_SW: "on"}
MIT_FC = {STELLT_NICHT: "on", STECKER: "SuspendedEV", TX: "9", FREIGABE: "on", LADEN_SW: "on"}
UNAVAILABLE = f"{STELLT_NICHT} ist unavailable"
st93 = Stand(OHNE_FC, foxcore=[A.Eintrag("fc1", disabled_by="user")])
offen_93 = (st93.box.offen, st93.box.grund, st93.box.anfang, st93.box.verriegelung(), st93.aus._verriegelt_weil(),
            st93.box.erzeuger.quelle())
verfuegbar_93 = [x.available for x in st93.sechs]
n93 = len(st93.welt.gerufen)
st93.bedienen(st93.leistung, "async_set_native_value", 6000.0)
rufe_93 = [g for g in st93.welt.gerufen[n93:] if ziel_der_box(g)]
check("UB93 S2: FOXcores Eintrag deaktiviert, FOXcores Entitaeten weg: beim Start offen (neuer eigener Stand, kein Grund), alle "
      "sechs Entitaeten verfuegbar (seit S3 auch die Phasenwahl: FOXhome liest die Phase selbst an der Box), 3b liefert FOXhomes Werte; "
      "eine Bedienung geht durch beide Riegel hinaus, mit eigenem Kontext ohne Mensch",
      offen_93 == (True, None, "neu", None, None, "foxhome") and verfuegbar_93 == [True] * 6 and rufe_93
      and all(g["kontext"] is not None and g["kontext"].user_id is None and st93.aus.ist_eigen(g["kontext"].id) for g in rufe_93)
      and st93.aus.je_teil["3b"]["verriegelt"] == 0 and st93.box.zaehler["verriegelt"] == 0,
      (offen_93, verfuegbar_93, st93.gerufen(n93), st93.aus.je_teil["3b"]))
st93.entladen()
st114 = Stand(OHNE_FC, foxcore=[A.Eintrag("fc1", disabled_by="user")], elli=None)
verfuegbar_114 = [x.available for x in st114.sechs]
pb_114 = st114.sensor.extra_state_attributes["phase_box"]
check("UB114 S2 ohne Box-Zugang: die Phase bleibt leer und die Phasenwahl nicht verfuegbar (FOXhome kann sie ohne Zugang auch nicht "
      "stellen); keine Lesung, das Attribut phase_box ohne Quelle (bis Stufe 2d, Schritt 4: FOXcore)",
      verfuegbar_114 == [True] * 5 + [False] and st114.box.z.phase_angefordert is None and st114.hass.hintergrund == []
      and pb_114["quelle"] is None and pb_114["wert"] is None and pb_114["abgelaufen"] is None, (verfuegbar_114, pb_114))
st114.entladen()
st94 = Stand(dict(OHNE_FC, **{STELLT_NICHT: "unavailable"}), foxcore=[])
check("UB94 S2: FOXcores Eintrag geloescht, 'stellt nicht' noch unavailable: offen",
      (st94.box.offen, st94.box.grund, st94.box.verriegelung()) == (True, None, None), (st94.box.offen, st94.box.grund))
st94.entladen()
st95 = Stand(dict(OHNE_FC, **{STELLT_NICHT: "unavailable"}))  # Eintrag aktiv (Vorgabe), FOXcore fehlerhaft: HA schreibt unavailable
st95.bedienen(st95.leistung, "async_set_native_value", 6000.0)
lage_95a = (st95.box.offen, st95.box.grund, [g["dienst"][:2] for g in st95.welt.gerufen if ziel_der_box(g)])
st95.entladen()
st95 = Stand(OHNE_FC)  # Eintrag aktiv, FOXcore laedt noch: "stellt nicht" fehlt
lage_95b = (st95.box.offen, st95.box.grund)
st95.entladen()
check("UB95 seit Stufe 2d offen auch mit aktivem, nicht geladenem Eintrag (fehlerhaft: 'stellt nicht' unavailable; laedt: fehlt), die "
      "Bedienung geht an die Box (bis dahin zu wie vor S2, kein Aufruf)",
      lage_95a[:2] == (True, None) and lage_95a[2] and lage_95b == (True, None), (lage_95a, lage_95b))
lage_96 = []
for eintraege in ([A.Eintrag("fc0", source="ignore")], [A.Eintrag("fc0", source="ignore"), A.Eintrag("fc1")],
                  [A.Eintrag("fc1", disabled_by="user"), A.Eintrag("fc2")]):
    st96 = Stand(OHNE_FC, foxcore=eintraege)
    lage_96.append(st96.box.offen)
    st96.entladen()
check("UB96 seit Stufe 2d offen gleich welche Eintraege FOXcore hat (bis dahin: nur ein ignorierter Fund zaehlte wie geloescht; daneben "
      "ein aktiver Eintrag: zu; von zwei Eintraegen einer aktiv: zu)", lage_96 == [True, True, True], lage_96)
st97 = Stand()  # Eintrag aktiv, "stellt nicht" off
st97.hass.config_entries.async_entries = lambda domain: 1 / 0
zu_97 = st97.box.verriegelung()
st97.setzen(STELLT_NICHT, "on", T0 + 1, mensch=True)
check("UB97 seit Stufe 2d liest die Verriegelung FOXcores Eintraege nicht mehr: auch mit nicht lesbarer Liste offen, mit 'stellt nicht' "
      "off wie on (bis dahin entschied dann der Schalter)", zu_97 is None and st97.box.offen and st97.box.verriegelung() is None,
      (zu_97, st97.box.offen))
st97.entladen()


def loeschen_wie_ha(takt_zuerst):
    st = Stand(MIT_FC)
    lage = [(st.box.offen, st.box.grund)]
    st.setzen(STELLT_NICHT, "unavailable", T0 + 5)  # HA entlaedt FOXcore, der Eintrag ist noch aktiv
    lage.append((st.box.offen, st.box.grund))
    st.hass.fremde_eintraege = {"foxcore": []}  # HA nimmt den Eintrag heraus (kein Zustand meldet das)
    lage.append((st.box.offen, st.box.grund))
    if takt_zuerst:
        st.takt(T0 + 30)  # der Takt prueft neu
        lage.append((st.box.offen, st.box.anfang))
        st.entfernen(STELLT_NICHT, T0 + 31)  # HA nimmt FOXcores Entitaeten heraus
    else:
        st.entfernen(STELLT_NICHT, T0 + 6)
        lage.append((st.box.offen, st.box.anfang))
        st.takt(T0 + 30)
    lage.append((st.box.offen, st.box.grund))
    st.entladen()
    return lage


soll_98 = [(True, None), (True, None), (True, None), (True, "neu"), (True, None)]
l98a, l98b = loeschen_wie_ha(True), loeschen_wie_ha(False)
check("UB98 seit Stufe 2d aendert Loeschen wie HA nichts ('stellt nicht' unavailable, dann weg, der Eintrag weg, der Takt): offen, kein "
      "neuer Anfang (bis dahin schloss unavailable, und der eigene Stand kam mit Lesesperre wieder)",
      l98a == soll_98 and l98b == soll_98, (l98a, l98b))
st99 = Stand(MIT_FC)
oeff_99 = st99.box.zaehler["oeffnungen"]
st99.hass.fremde_eintraege["foxcore"][0].disabled_by = "user"  # HA setzt disabled_by zuerst ...
st99.setzen(STELLT_NICHT, "unavailable", T0 + 5)  # ... und entlaedt dann FOXcore
st99.takt(T0 + 30)
lage_99 = (st99.box.offen, st99.box.grund, st99.box.zaehler["oeffnungen"] - oeff_99)
st99.hass.fremde_eintraege["foxcore"][0].disabled_by = None  # wieder aktiviert: FOXcore laedt ...
st99.setzen(STELLT_NICHT, "off", T0 + 40, mensch=True)  # ... und stellte bis Stufe 2d wieder
check("UB99 seit Stufe 2d: Deaktivieren wie HA laesst die Box offen, auch ueber den Takt; wieder aktiviert und 'stellt nicht' off: weiter "
      "offen, ohne neuen Anfang (bis dahin zu: FOXcore stellte wieder)",
      lage_99 == (True, None, 0) and (st99.box.offen, st99.box.grund, st99.box.zaehler["oeffnungen"]) == (True, None, oeff_99),
      (lage_99, st99.box.offen, st99.box.grund))
st99.entladen()
st100 = Stand(OHNE_FC, foxcore=[A.Eintrag("fc1", disabled_by="user")])
vorher_100 = (st100.box.offen, st100.box.grund)
st100.entladen()
check("UB100 von der Verriegelung bleibt seit Stufe 2d nur das Entladen: davor offen (bis dahin hielt Zug A aus sie auch ohne FOXcore zu), "
      "danach zu", vorher_100 == (True, None) and st100.box.verriegelung() == "FOXhome entladen", (vorher_100, st100.box.verriegelung()))

laeufe = int(os.environ.get("UB_LAEUFE", "400"))
alle, rufe_zahl, verriegelt_zahl, h18_alle, ohne_sn_zahl = [], 0, 0, [], 0
for saat in range(1, laeufe + 1):
    abw, n_rufe, n_verr, doppelt, n_ohne = zufall(saat)
    alle += [(saat, a) for a in abw]
    rufe_zahl += n_rufe
    verriegelt_zahl += n_verr
    h18_alle += [(saat, d) for d in doppelt]
    ohne_sn_zahl += n_ohne
check(f"UB90 {laeufe} Zufallslaeufe: seit Stufe 2d bleibt die Box offen, gleich wie 'stellt nicht' steht (auch mitten in einem Schritt "
      "umgelegt), nichts verriegelt, Aufrufe auch ohne 'stellt nicht' on (bis dahin keiner, und Zug A aus hielt sie zu); jeder mit eigenem "
      "Kontext ohne Mensch; seit Schritt 4 keiner an FOXcore",
      not alle and rufe_zahl > laeufe and verriegelt_zahl == 0 and ohne_sn_zahl > laeufe // 10,
      (alle[:8], rufe_zahl, verriegelt_zahl, ohne_sn_zahl))
check("UB91 Regel H18 auch in den Zufallslaeufen: die Bedienentitaeten schreiben nur bei einer Aenderung", not h18_alle, h18_alle[:5])

# ==============================================================================================================
# Die Zugangsprobe der Box (box_zugang.py, 06.12.2026): einmal lesend anmelden, zwei Anmeldungen messen, nie die Anmeldung zeigen
# ==============================================================================================================
BZ = importlib.import_module("custom_components.foxhome.box_zugang")
logging.getLogger(BZ.__name__).addHandler(Mitschrift(logging.DEBUG))
logging.getLogger(BZ.__name__).setLevel(logging.DEBUG)


ZUSTAND_3 = json.dumps({"currentState": "threePhase", "limitationReason": "", "mode": "automatic", "value": "threePhase", "mehr": 1})
PHASE_URL = f"https://{ADRESSE}/api/v2/system/relais-switch/state"
LOG.clear()
hl = Hass(tempfile.mkdtemp(prefix="zugang_", dir=WURZEL))
uhr_l = [5000.0]
TOKEN_L = jwt(T0 + 600)
hl.sitzung = SitzungLesen([(200, {"Authorization": TOKEN_L}), (200, {}, ZUSTAND_3), (200, {}, ZUSTAND_3)])
el_l = EL.ElliSchnittstelle(hl, ADRESSE, BENUTZER, PASSWORT, uhr=lambda: uhr_l[0], wanduhr=lambda: T0)
z1 = asyncio.run(el_l.phase_lesen())
z2 = asyncio.run(el_l.phase_lesen())
anf = hl.sitzung.anfragen
check("UB101 Phase lesen wie FOXcores Abfrage: anmelden, dann GET auf das Phasenrelais mit dem Token ohne 'Bearer', ohne gehaltene "
      "Verbindung, TLS ohne Pruefung, Frist 8 s; zurueck kommen value, currentState, mode und limitationReason; das Token wird gehalten",
      z1 == z2 == {"value": "threePhase", "currentState": "threePhase", "mode": "automatic", "limitationReason": ""}
      and [(a[0], a[1]) for a in anf] == [("POST", f"https://{ADRESSE}/api/v2/jwt/login"), ("GET", PHASE_URL), ("GET", PHASE_URL)]
      and anf[1][2]["headers"] == {"Authorization": TOKEN_L, "Connection": "close"} and anf[1][2]["timeout"] == ("ClientTimeout", 8.0)
      and anf[1][2]["ssl"].verify_mode == ssl.CERT_NONE and el_l.anmeldungen == 1 and el_l.letzter_fehler is None, (anf, z1))
hl.sitzung = SitzungLesen([(401,), (200, {"Authorization": jwt(T0 + 600)}), (200, {}, ZUSTAND_3)])
nach_401 = asyncio.run(el_l.phase_lesen())
s_401 = [a[0] for a in hl.sitzung.anfragen]
hl.sitzung = SitzungLesen([(401,)])
ohne_neu = asyncio.run(el_l.phase_lesen(neu_anmelden=False))
f_ohne_neu, s_ohne_neu = el_l.letzter_fehler, [a[0] for a in hl.sitzung.anfragen]
el_l._token = None
hl.sitzung = SitzungLesen([])
ohne_token = asyncio.run(el_l.phase_lesen(neu_anmelden=False))
f_ohne_token = el_l.letzter_fehler
el_l._token, el_l._token_bis = "alt", uhr_l[0] - 1
abgelaufen = asyncio.run(el_l.phase_lesen(neu_anmelden=False))
check("UB102 401 beim Lesen: genau eine neue Anmeldung; ohne neue Anmeldung (die Messung der Zugangsprobe) kein POST und keine "
      "Wiederholung, 401 heisst 'Token abgelaufen'; ohne gueltiges Token keine Anfrage",
      nach_401 is not None and s_401 == ["GET", "POST", "GET"] and ohne_neu is None and f_ohne_neu == "Token abgelaufen"
      and s_ohne_neu == ["GET"] and ohne_token is None and f_ohne_token == "kein gueltiges Token" and hl.sitzung.anfragen == []
      and abgelaufen is None and el_l.letzter_fehler == "kein gueltiges Token", (s_401, f_ohne_neu, s_ohne_neu, f_ohne_token))
faelle = []
for antworten in ([(403,)], [TimeoutError("zu langsam")], [(200, {}, "kein json")], [(200, {}, "[1, 2]")],
                  [OSError(f"keine Verbindung zu {ADRESSE} fuer {BENUTZER}")]):
    hl.sitzung = SitzungLesen(antworten)
    el_l._token, el_l._token_bis = "alt", uhr_l[0] + 100
    faelle.append((asyncio.run(el_l.phase_lesen()), el_l.letzter_fehler, [a[0] for a in hl.sitzung.anfragen]))
el_l._token = None
hl.sitzung = SitzungLesen([(401,)])
faelle.append((asyncio.run(el_l.phase_lesen()), el_l.letzter_fehler, [a[0] for a in hl.sitzung.anfragen]))
check("UB103 nicht lesbar: HTTP 403, Zeitablauf, kein JSON, kein Zustand, Netz (nur die Art, nie Adresse oder Anmeldung), Anmeldung "
      "abgelehnt (ohne GET): None mit dem Grund, ohne Wiederholung",
      faelle == [(None, "Phase nicht lesbar (HTTP 403)", ["GET"]), (None, "Box nicht erreichbar (TimeoutError)", ["GET"]),
                 (None, "Antwort nicht lesbar", ["GET"]), (None, "Antwort ohne Zustand", ["GET"]),
                 (None, "Box nicht erreichbar (OSError)", ["GET"]), (None, "Box lehnt die Anmeldung ab", ["POST"])], faelle)


class Probe:
    """Die Zugangsprobe gegen die Attrappe: Zustaende der Box, eine Sitzung, ein Warten ohne Zeit; `tx_folge` setzt je Warten den Zustand
    der Transaktion. Bis Stufe 2d, Schritt 8 dazu FOXcores Phasenwahl (je Schritt des Fensters)."""

    def __init__(self, antworten, tx="0", tx_folge=None, fehlend=(), elli=True):
        self.h = Hass(tempfile.mkdtemp(prefix="zugang_probe_", dir=WURZEL))
        self.h.sitzung = SitzungLesen(antworten)
        self.setzen(TX, tx)
        self.tx_folge = list(tx_folge or [])
        self.gewartet, self.staende = [], []
        self.elli = EL.ElliSchnittstelle(self.h, ADRESSE, BENUTZER, PASSWORT, uhr=lambda: 100.0, wanduhr=lambda: T0) if elli else None
        self.fehlend = list(fehlend)

    def setzen(self, eid, zustand):
        if zustand is None:
            self.h.states.werte.pop(eid, None)
        else:
            self.h.states.werte[eid] = A.Zustand(zustand)

    async def warten(self, s):
        self.gewartet.append(s)
        if len(self.gewartet) > 1 and s == BZ.WARTEN_S and self.tx_folge:  # das erste Warten ist der Anlauf
            self.setzen(TX, self.tx_folge.pop(0))

    def laufen(self):
        self.ergebnis = asyncio.run(BZ.pruefen(self.h, self.elli, self.fehlend, self.staende.append, self.warten, uhr=lambda: T0))
        return self.ergebnis

    def anfragen(self):
        return [a[0] for a in self.h.sitzung.anfragen]


LOG.clear()
pf = Probe([], fehlend=["Passwort"], elli=False)
pf.laufen()
check("UB104 Zugangsprobe mit unvollstaendigem Zugang: sagt, was fehlt, ohne Warten und ohne Anfrage; eine Warnung im Protokoll",
      pf.ergebnis == {"geprueft": iso(T0), "ergebnis": "unvollstaendig: Passwort fehlt"} and pf.gewartet == [] and pf.anfragen() == []
      and pf.staende == [pf.ergebnis] and any("Passwort fehlt" in str(z) for z in LOG), (pf.ergebnis, pf.gewartet, LOG[-2:]))
OK_3 = [(200, {"Authorization": TOKEN_L}), (200, {}, ZUSTAND_3), (200, {}, ZUSTAND_3)]
pg = Probe(list(OK_3))
pg.laufen()
check("UB105 Zugangsprobe gut: nach dem Anlauf (60 s) und bei freier Box einmal anmelden und lesen, das Fenster (70 s) abwarten, dann "
      "mit demselben Token noch einmal lesen: zwei Anmeldungen zugleich ja (bis Stufe 2d, Schritt 8 schaute sie im Fenster alle 5 s auf "
      "FOXcores Phasenwahl und verglich die Phase mit ihr)",
      pg.ergebnis == {"ergebnis": "angemeldet, Phase gelesen", "phase": "threePhase", "relais": "threePhase", "modus": "automatic",
                      "zwei_anmeldungen": True, "geprueft": iso(T0)}
      and pg.gewartet == [BZ.ANLAUF_S, BZ.FENSTER_S] and BZ.FENSTER_S == 70.0 and pg.anfragen() == ["POST", "GET", "GET"]
      and [s.get("ergebnis") for s in pg.staende] == ["wartet auf den Anlauf", "angemeldet, Phase gelesen", "angemeldet, Phase gelesen"]
      and pg.staende[1]["zwei_anmeldungen"] == "wird gemessen" and pg.elli.anmeldungen == 1, (pg.ergebnis, pg.gewartet, pg.anfragen()))
pe = Probe([(200, {"Authorization": TOKEN_L}), (200, {}, ZUSTAND_3), (401,)])
pe.laufen()
check("UB106 die Box haelt nur eine Anmeldung: die zweite Lesung mit demselben Token bekommt 401 (zwei Anmeldungen nein, ohne neue "
      "Anmeldung; bis Stufe 2d, Schritt 8 dazu, wie lange FOXcores Phasenwahl im Fenster ohne Wert war)",
      pe.ergebnis["zwei_anmeldungen"] is False and pe.anfragen() == ["POST", "GET", "GET"]
      and "zweite_lesung" not in pe.ergebnis and pe.ergebnis["ergebnis"] == "angemeldet, Phase gelesen", (pe.ergebnis, pe.anfragen()))
pw = Probe(list(OK_3), tx="7", tx_folge=["7", "unavailable", "0"])
pw.laufen()
pn = Probe([], tx="unknown", tx_folge=["7", "7"])
gross = BZ.WARTEN_BIS_S
BZ.WARTEN_BIS_S = 3 * BZ.WARTEN_S
try:
    pn.laufen()
finally:
    BZ.WARTEN_BIS_S = gross
check("UB107 Zugangsprobe bei ladender oder nicht lesbarer Box: wartet je 60 s, bis die Transaktion lesbar 0 ist, und meldet das; "
      "nach der Frist (hier 3 min, sonst 12 h) gibt sie auf, ohne Anfrage",
      pw.gewartet[:4] == [BZ.ANLAUF_S, BZ.WARTEN_S, BZ.WARTEN_S, BZ.WARTEN_S] and pw.gewartet[4:] == [BZ.FENSTER_S]
      and pw.anfragen() == ["POST", "GET", "GET"] and pw.ergebnis["zwei_anmeldungen"] is True
      and [s["ergebnis"] for s in pw.staende[1:4]] == ["wartet: die Box laedt oder ist nicht lesbar"] * 3
      and pn.ergebnis == {"geprueft": iso(T0), "ergebnis": "nicht geprueft: die Box war 12 h nicht frei"} and pn.anfragen() == []
      and pn.gewartet == [BZ.ANLAUF_S] + [BZ.WARTEN_S] * 3, (pw.gewartet, pw.staende[:5], pn.ergebnis, pn.gewartet))
LOG.clear()
pa = Probe([(401,)])
pa.laufen()
pz = Probe([(200, {"Authorization": TOKEN_L}), (200, {}, ZUSTAND_3), TimeoutError("weg")])
pz.laufen()
check("UB108 Zugangsprobe: Anmeldung abgelehnt (fehlgeschlagen mit dem Hinweis, dass auch eine zweite Anmeldung neben einer anderen "
      "der Grund sein kann, bis Stufe 3f 'neben FOXcore'; keine zweite Lesung, Warnung); zweite Lesung gestoert (zwei Anmeldungen "
      "offen, mit dem Grund); bis Stufe 2d, Schritt 8 "
      "dazu die Phase anders als FOXcores und FOXcore ohne Wert",
      pa.ergebnis == {"geprueft": iso(T0), "ergebnis": "fehlgeschlagen: Box lehnt die Anmeldung ab",
                      "hinweis": "Benutzer oder Passwort falsch, oder die Box nimmt neben einer anderen Anmeldung keine zweite an"}
      and pa.anfragen() == ["POST"]
      and pa.gewartet == [BZ.ANLAUF_S] and any("Box lehnt die Anmeldung ab" in str(z) for z in LOG)
      and pz.ergebnis["zwei_anmeldungen"] is None and pz.ergebnis["zweite_lesung"] == "Box nicht erreichbar (TimeoutError)",
      (pa.ergebnis, pz.ergebnis))
alles = json.dumps([p.staende for p in (pf, pg, pe, pw, pn, pa, pz)] + [LOG], default=str)
check("UB109 die Anmeldung steht nirgends: nicht in den Staenden und Ergebnissen der Zugangsprobe, nicht im Protokoll",
      not any(s in alles for s in (ADRESSE, BENUTZER, PASSWORT, TOKEN_L)), [s for s in (ADRESSE, BENUTZER, PASSWORT) if s in alles])


# Die Zugangsprobe in der Integration (__init__.py)
gewartet_iz = []


async def warten_iz(s):
    gewartet_iz.append(s)


FREI_3 = dict(ANGESTECKT, **{STELLT_NICHT: "off", TX: "0", PHASENWAHL_FC: "3-phasig"})
iz = Integration(MIT_ELLI, FREI_3)
iz.hass.sitzung = SitzungLesen(list(OK_3))
les_iz = iz.entitaet("FoxhomeLesesystem")[0]
vor_iz = getattr(les_iz, "geschrieben", 0)
an_iz = iz.aus.elli.anmeldungen  # seit Stufe 2d las die Box beim Oeffnen schon selbst (offen auch mit 'stellt nicht' off)
erg_iz = asyncio.run(iz.system.zugang_pruefen(warten=warten_iz))
attr_iz = les_iz.extra_state_attributes.get("box_zugang")
check("UB110 in der Integration: mit eingetragenem Zugang startet FOXhome die Zugangsprobe als Hintergrundaufgabe des Eintrags (endet mit "
      "dem Entladen); mit 'Box stellen uebernehmen' dieselbe Schnittstelle wie die Dienststelle; das Ergebnis steht im Attribut "
      "box_zugang des Lesesystems (seit Stufe 2c, 09.12.2026; vorher am Box-Schatten, der es bis Stufe 2d, Schritt 8 weiter hielt), das "
      "ihn haelt und sich dafuer neu schreibt; "
      "die Probe meldet sich einmal an",
      iz.eintrag.hintergrund == ["foxhome_box_zugang"] and attr_iz == erg_iz and iz.system.box_zugang == erg_iz
      and getattr(les_iz, "geschrieben", 0) > vor_iz and erg_iz["ergebnis"] == "angemeldet, Phase gelesen"
      and erg_iz["zwei_anmeldungen"] is True and iz.aus.elli is not None and iz.aus.elli.anmeldungen == an_iz + 1
      and [a[0] for a in iz.hass.sitzung.anfragen] == ["POST", "GET", "GET"], (iz.eintrag.hintergrund, attr_iz))
iz.entladen()
ik = Integration(MIT_ELLI, FREI_3, register_fehlt={LADEN_SW})  # bis Stufe 2d, Schritt 8: 'Box stellen uebernehmen' aus
ik.hass.sitzung = SitzungLesen(list(OK_3))
erg_ik = asyncio.run(ik.system.zugang_pruefen(warten=warten_iz))
ik_elli = ik.aus.elli
ik.entladen()
iu = Integration(dict(MIT_ELLI, elli_benutzer=""), FREI_3)
iu.hass.sitzung = SitzungLesen(list(OK_3))
erg_iu = asyncio.run(iu.system.zugang_pruefen(warten=warten_iz))
nutzer_iu = [a[2]["data"]["user"] for a in iu.hass.sitzung.anfragen if a[0] == "POST"]
iu_elli = iu.aus.elli
iu.entladen()
ip = Integration(dict(MIT_ELLI, elli_passwort=""), FREI_3)
ip.hass.sitzung = SitzungLesen([])
erg_ip = asyncio.run(ip.system.zugang_pruefen(warten=warten_iz))
attr_ip = ip.entitaet("FoxhomeLesesystem")[0].extra_state_attributes.get("box_zugang")
ip_elli = ip.aus.elli
ip.entladen()
io = Integration(AN, FREI_3)
attr_io = io.entitaet("FoxhomeLesesystem")[0].extra_state_attributes
io.entladen()
check("UB111 Zugangsprobe in der Integration: ohne Box (ohne Ladestation in HA; bis Stufe 2d, Schritt 8 auch ohne 'Box stellen "
      "uebernehmen') mit eigener Schnittstelle (die Dienststelle bleibt ohne); "
      "ein leerer Benutzer gilt als 'technician' wie bei FOXcore (auch fuer die Dienststelle); ohne Passwort sagt sie, was fehlt, ohne "
      "Anfrage und ohne Schnittstelle; ganz ohne Zugang keine Probe und kein Attribut",
      ik_elli is None and erg_ik["ergebnis"] == "angemeldet, Phase gelesen" and erg_ik["zwei_anmeldungen"] is True
      and erg_iu["ergebnis"] == "angemeldet, Phase gelesen" and nutzer_iu == ["technician"] and iu_elli is not None
      and erg_ip["ergebnis"] == "unvollstaendig: Passwort fehlt" and attr_ip == erg_ip and ip.hass.sitzung.anfragen == []
      and ip_elli is None and io.system.zugang_pruefen is None and io.eintrag.hintergrund == [] and "box_zugang" not in attr_io,
      (ik_elli, erg_ik, erg_iu, nutzer_iu, erg_ip, io.eintrag.hintergrund))
C = importlib.import_module("custom_components.foxhome.const")
check("UB112 Benutzer der Box: leer, nur Leerzeichen oder fehlend gilt als 'technician' (FOXcores service_user), ein eingetragener bleibt "
      "(ohne Leerzeichen am Rand); Adresse und Passwort unveraendert",
      [C.elli_zugang(o)[1] for o in ({}, {"elli_benutzer": ""}, {"elli_benutzer": "  "}, {"elli_benutzer": None}, None)]
      == ["technician"] * 5
      and C.elli_zugang({"elli_adresse": "a", "elli_benutzer": " ich ", "elli_passwort": "p"}) == ("a", "ich", "p")
      and C.ELLI_BENUTZER_STANDARD == "technician", [C.elli_zugang(o) for o in ({}, {"elli_benutzer": "  "})])


# ==============================================================================================================
# UB115-UB126 S3 des Plans zum Abschalten von FOXcore (06.12.2026): FOXhome liest die Phase nach jeder Auffrischung selbst an der Box
# (box_eigen.py, elli.phase_lesen), vergleicht sie mit FOXcores Phasenwahl und zeigt das im Attribut phase_box
# ==============================================================================================================
class ElliMitschrift(ElliAttrappe):
    """Wie ElliAttrappe, schreibt Stellen und Lesen der Reihe nach mit (beim Lesen den Wert, den die Box in dem Moment hat). Mit `weiter`
    (ein asyncio.Event) antwortet eine Lesung erst, wenn es gesetzt ist, mit dem Stand zur Zeit der Frage (eine Lesung, die vor einem
    Phasenwechsel fragte)."""

    def __init__(self, *argumente, **schluessel):
        super().__init__(*argumente, **schluessel)
        self.folge = []
        self.weiter = None

    async def phase_setzen(self, wert):
        ok = await super().phase_setzen(wert)
        self.folge.append(("setzen", wert, ok))
        return ok

    async def phase_lesen(self, neu_anmelden=True):
        self.gelesen += 1
        stand = zustand_relais(self.relais)
        self.folge.append(("lesen", self.relais))
        if self.weiter is not None:
            await self.weiter.wait()
        self.letzter_fehler = None
        return stand


def warnungen(text):
    return len([z for z in LOG if z[1] == logging.WARNING and text in z[2]])


def hinweise(text):
    return len([z for z in LOG if z[1] == logging.INFO and text in z[2]])


MIT_AUTO = {STELLT_NICHT: "on", STECKER: "Charging", TX: "5", FREIGABE: "on"}
el115 = ElliMitschrift()
st115 = Stand(MIT_AUTO, elli=el115)
start_115 = (list(el115.folge), list(st115.hass.hintergrund), st115.box.z.phase_angefordert, st115.phase.current_option)
st115.zeit(T0 + 10)
st115.bedienen(st115.phase, "async_select_option", "1-phasig")
bed_115 = (el115.folge[1:], st115.box.z.phase_angefordert, st115.phase.current_option)
st115.setzen(STECKER, "SuspendedEV", T0 + 12)  # ein Wechsel am Stecker: keine Auffrischung, keine Lesung
wechsel_115 = len(el115.folge)
st115.takt(T0 + 30)
check("UB115 S3: FOXhome liest die Phase selbst an der Box, beim Oeffnen (die erste Auffrischung) und nach jeder Auffrischung, erst wenn "
      "deren Schritt durch ist (nach einer Phasenwahl also den neuen Stand), als Hintergrundaufgabe; das Ergebnis kommt durch die "
      "Schlange in den eigenen Stand und an die Phasenwahl; ein Wechsel am Stecker liest nicht",
      start_115 == ([("lesen", "threePhase")], ["foxhome_box_phase"], "threePhase", "3-phasig")
      and bed_115 == ([("setzen", "onePhase", True), ("lesen", "onePhase")], "onePhase", "1-phasig") and wechsel_115 == 3
      and el115.folge[3:] == [("lesen", "onePhase")] and st115.hass.hintergrund == ["foxhome_box_phase"] * 3
      and st115.box.phase_box == "onePhase" and st115.box.phase_liest is False,
      (start_115, bed_115, el115.folge, st115.hass.hintergrund))
st115.entladen()
el116 = ElliAttrappe()
st116 = Stand(MIT_AUTO, elli=el116)
k116 = len(st116.schriebe[st116.phase._attr_unique_id])
st116.setzen(PHASENWAHL_FC, "1-phasig", T0 + 5)  # FOXcores Phasenwahl zeigt eine andere Lage als die Box
fc_116 = st116.box.z.phase_angefordert
st116.takt(T0 + 30)
takt_116 = st116.box.z.phase_angefordert
schriebe_116 = st116.schriebe[st116.phase._attr_unique_id][k116:]
n0, b0 = len(st116.welt.gerufen), len(st116.belege())
st116.zeit(T0 + 40)
st116.bedienen(st116.leistung, "async_set_native_value", 6900.0)
check("UB116 S3 mit Box-Zugang: FOXcores Phasenwahl treibt den eigenen Stand nicht mehr, weder sofort noch im Takt (die Phasenwahl "
      "schreibt nichts, auch nicht kurz bis zur Lesung); ein Handwert ab 4140 W rechnet gegen die an der Box gelesene Phase (dreiphasig) "
      "und schickt keine Phase",
      fc_116 == takt_116 == "threePhase" and schriebe_116 == [] and el116.gesetzt == [] and [g for g in st116.gerufen(n0) if g[0] == "ocpp"] == [profil(5, 6900)]
      and [b["weg"] for b in st116.belege(b0)] == ["ocpp"] and st116.box.z.phase_angefordert == "threePhase",
      (fc_116, takt_116, schriebe_116, el116.gesetzt, st116.gerufen(n0), st116.belege(b0)))
st116.entladen()
class ElliLangsam(ElliAttrappe):
    """Die erste Lesung haengt, bis die Schleife endet, die sie anstiess (in HA: noch unterwegs); bis dahin hat FOXhome nichts gelesen."""

    async def phase_lesen(self, neu_anmelden=True):
        if self.gelesen == 0:
            self.gelesen += 1
            await asyncio.Event().wait()
        return await super().phase_lesen(neu_anmelden)


el117 = ElliLangsam(relais="onePhase")
st117 = Stand(MIT_AUTO, elli=el117)  # seit Stufe 2d offen ab dem Start; die erste Lesung beim Oeffnen haengt
vor_117 = (st117.box.anfang, st117.box.z.phase_angefordert, el117.gelesen, st117.box.phase_liest, st117.phase.available)
k117 = len(st117.schriebe[st117.phase._attr_unique_id])
st117.zeit(T0 + 10)
st117.bedienen(st117.leistung, "async_set_native_value", 6900.0)  # ein Handwert ab 4140 W schaltet dreiphasig (ueber REST)
check("UB117 S3: vor der ersten eigenen Lesung behaelt der Takt die Phase des Stands (hier vom Handwert umgeschaltet; bis Stufe 2d aus "
      "FOXcores Stand uebernommen), nicht leer: die Phasenwahl springt nicht zurueck auf 'nicht verfuegbar', bevor die erste Lesung die "
      "Lage bringt",
      vor_117 == ("neu", None, 1, False, False) and el117.gesetzt == ["threePhase"] and el117.gelesen == 2
      and st117.schriebe[st117.phase._attr_unique_id][k117:] == [(True, "3-phasig")] and st117.box.z.phase_angefordert == "threePhase"
      and st117.box.phase_box == "threePhase", (vor_117, el117.gesetzt, el117.gelesen, st117.schriebe[st117.phase._attr_unique_id][k117:]))
st117.entladen()
el118 = ElliAttrappe(lesungen=[None, None, RuntimeError("Box weg"), zustand_relais("zweiPhasen"), zustand_relais("onePhase"), None])
st118 = Stand({STELLT_NICHT: "on"}, elli=el118)  # die erste Lesung beim Oeffnen scheitert


def pb_118():
    return copy.deepcopy(st118.sensor.extra_state_attributes["phase_box"])


eins_118 = (st118.box.z.phase_angefordert, st118.phase.available, pb_118())
fehler_118 = []
for k in (1, 2, 3):
    st118.takt(T0 + 30 * k)
    fehler_118.append(st118.box.phase_lesung["fehler"])
w_118 = warnungen("Phase der Box nicht gelesen")
st118.takt(T0 + 120)  # gelesen: onePhase
gut_118 = (st118.box.z.phase_angefordert, st118.phase.current_option, pb_118(), hinweise("Phase der Box wieder gelesen"))
st118.takt(T0 + 150)  # scheitert wieder: ein zweiter Ausfall
zwei_118 = (pb_118(), warnungen("Phase der Box nicht gelesen"), st118.box.z.phase_angefordert)
check("UB118 S3: eine gescheiterte Lesung heisst leer wie bei FOXcore (die Phasenwahl nicht verfuegbar), mit dem Grund (Netz, Ausnahme, "
      "unbekannter Wert), ein Ausfall je Folge mit einer Warnung; die naechste gute Lesung bringt die Phase zurueck (ein Hinweis)",
      eins_118[:2] == (None, False) and eins_118[2]["fehler"] == "Box nicht erreichbar (TimeoutError)"
      and eins_118[2]["fehler_seit"] == iso(T0) and eins_118[2]["ausfaelle"] == 1 and eins_118[2]["wert"] is None
      and fehler_118 == ["Box nicht erreichbar (TimeoutError)", "RuntimeError", "unbekannter Phasenwert"] and w_118 == 1
      and gut_118[:2] == ("onePhase", "1-phasig") and gut_118[2]["fehler"] is None and gut_118[2]["fehler_seit"] is None
      and gut_118[2]["ausfaelle"] == 1 and gut_118[2]["wert"] == "onePhase" and gut_118[2]["relais"] == "onePhase"
      and gut_118[2]["modus"] == "manual" and gut_118[3] == 1
      and zwei_118[0]["ausfaelle"] == 2 and zwei_118[0]["fehler_seit"] == iso(T0 + 150) and zwei_118[1:] == (2, None),
      (eins_118, fehler_118, w_118, gut_118, zwei_118))
st118.entladen()
el119 = ElliMitschrift()
st119 = Stand(MIT_AUTO, elli=el119)
h119 = len(st119.hass.hintergrund)


async def lauf_119():
    el119.weiter = asyncio.Event()
    st119.zeit(T0 + 30)
    st119.box._takt()  # die Auffrischung; die Lesung danach wartet an der Box
    await asyncio.sleep(0)
    liest = st119.box.phase_liest
    st119.phase._context = A.Context(user_id=NUTZER)
    await st119.phase.async_select_option("1-phasig")  # ein Phasenwechsel, waehrend die Lesung wartet, mit Auffrischung danach
    nochmal = st119.box._phase_nochmal
    el119.weiter.set()
    for _ in range(10):
        await asyncio.sleep(0)
    return liest, nochmal


liest_119, nochmal_119 = asyncio.run(lauf_119())
check("UB119 S3: eine Lesung zur Zeit; kommt waehrend einer Lesung eine Auffrischung (hier nach einer Phasenwahl), liest FOXhome danach "
      "noch einmal: die erste Lesung fragte vor dem Wechsel (dreiphasig), die zweite bringt die neue Lage; eine Hintergrundaufgabe",
      liest_119 is True and nochmal_119 is True
      and el119.folge[1:] == [("lesen", "threePhase"), ("setzen", "onePhase", True), ("lesen", "onePhase")]
      and st119.hass.hintergrund[h119:] == ["foxhome_box_phase"] and st119.box.z.phase_angefordert == "onePhase"
      and st119.box.phase_liest is False and st119.phase.current_option == "1-phasig",
      (liest_119, nochmal_119, el119.folge, st119.hass.hintergrund[h119:], st119.box.z.phase_angefordert))
st119.entladen()
st120 = Stand({STELLT_NICHT: "on"})  # die Box dreiphasig, FOXcores Phasenwahl 3-phasig


def pb_120():
    return copy.deepcopy(st120.sensor.extra_state_attributes["phase_box"])


st120.takt(T0 + 30)
gleich_120 = pb_120()
n120 = len(st120.schriebe[st120.sensor._attr_unique_id])
st120.setzen(PHASENWAHL_FC, "1-phasig", T0 + 40)  # FOXcores Phasenwahl zeigt eine andere Lage als die Box
for t in (T0 + 60, T0 + 150, T0 + 151, T0 + 180):
    st120.takt(t)
anders_120 = pb_120()
schriebe_120 = len(st120.schriebe[st120.sensor._attr_unique_id]) - n120
check("UB120 seit Stufe 2d, Schritt 4 vergleicht FOXhome die Lesungen nicht mehr mit FOXcores Phasenwahl (bis dahin die Pruefung des Plans "
      "aus S3: Abweichungen mit Dauer im Attribut, eine Warnung nach mehr als 90 s): zeigt sie eine andere Lage, aendert sich phase_box "
      "nicht, der Sensor schreibt nicht, keine Warnung und kein Hinweis",
      gleich_120 == anders_120 and schriebe_120 == 0 and warnungen("weicht seit") == 0 and hinweise("FOXcores Phasenwahl") == 0
      and not {"anders_als_foxcore", "anders_seit", "laengste_abweichung_s", "abweichungen"} & set(anders_120)
      and anders_120["quelle"] == "box" and anders_120["wert"] == "threePhase", (gleich_120, anders_120, schriebe_120))
st120.entladen()
st121 = Stand({STELLT_NICHT: "on"})
pb_121 = st121.sensor.extra_state_attributes["phase_box"]
n121 = len(st121.schriebe[st121.sensor._attr_unique_id])
for k in range(1, 6):
    st121.takt(T0 + 30 * k)
check("UB121 S3, Regel H18: phase_box steht nicht im Recorder und aendert sich nicht je Lesung (fuenf gleiche Lesungen: kein neuer Stand "
      "des Sensors), nur bei neuer Lage oder Ausfall (seit Stufe 2d, Schritt 4 ohne den Vergleich mit FOXcore); die Schluessel wie "
      "dokumentiert, ohne Zeit je Lesung",
      "phase_box" in SEN.FoxcarBox._unrecorded_attributes and st121.aus.elli.gelesen == 6
      and st121.sensor.extra_state_attributes["phase_box"] == pb_121 and len(st121.schriebe[st121.sensor._attr_unique_id]) == n121
      and sorted(pb_121) == sorted(["quelle", "wert", "relais", "modus", "fehler", "fehler_seit", "ausfaelle", "abgelaufen"])
      and pb_121["quelle"] == "box" and pb_121["wert"] == "threePhase", (pb_121, st121.aus.elli.gelesen))
st121.entladen()
# UB126: gefunden mit werkzeuge/box_uebernahme_ha.py (06.12.2026): der Sensor schrieb phase_box erst mit dem Herzschlag der vollen Minute
el126 = ElliAttrappe(lesungen=[zustand_relais("threePhase"), zustand_relais("onePhase"), None, zustand_relais("onePhase"),
                               zustand_relais("onePhase")], relais="onePhase")  # danach liest sie das Relais (1-phasig)
st126 = Stand({STELLT_NICHT: "on"}, elli=el126)  # FOXcores Phasenwahl zeigt 3-phasig (WELT)
uid126 = st126.sensor._attr_unique_id


def geschrieben_126():
    """Wie oft der Sensor geschrieben hat und ob sein zuletzt geschriebener Stand die jetzige phase_box zeigt."""
    liste = st126.schriebe[uid126]
    return len(liste), bool(liste) and json.loads(liste[-1][2])["phase_box"] == st126.sensor.extra_state_attributes["phase_box"]


n126 = len(st126.schriebe[uid126])
st126.takt(T0 + 30)  # eine neue Lage (1-phasig)
neu_126 = geschrieben_126()
st126.takt(T0 + 60)  # ein Ausfall
aus_126 = geschrieben_126()
st126.takt(T0 + 90)  # wieder gelesen
zurueck_126 = geschrieben_126()
st126.setzen(PHASENWAHL_FC, "1-phasig", T0 + 100)  # bis Stufe 2d, Schritt 4 endete damit eine Abweichung (ein neuer Stand)
st126.takt(T0 + 120)  # dieselbe Phase wie vorher
ende_126 = geschrieben_126()
st126.takt(T0 + 150)  # nichts Neues
still_126 = geschrieben_126()
el126.lesungen.append(zustand_relais("onePhase", "threePhase"))  # dieselbe Phase, aber das Relais meldet noch 3-phasig
st126.takt(T0 + 180)
relais_126 = geschrieben_126()
pb_126 = st126.sensor.extra_state_attributes["phase_box"]
check("UB126 S3 (gefunden mit werkzeuge/box_uebernahme_ha.py): eine neue Lage, ein Ausfall und die naechste gute Lesung schreiben "
      "sensor.foxcar_box sofort, je einmal, nicht erst mit dem Herzschlag der vollen Minute; der geschriebene Stand zeigt die jetzige "
      "phase_box; gleiche Lesungen danach schreiben nicht, auch nicht, wenn FOXcores Phasenwahl wechselt (seit Stufe 2d, Schritt 4 kein "
      "Vergleich mehr: bis dahin schrieb das Ende einer Abweichung); dieselbe Phase mit anderem Relais schreibt sofort (phase_box neu)",
      neu_126 == (n126 + 1, True) and aus_126 == (n126 + 2, True) and zurueck_126 == (n126 + 3, True)
      and ende_126 == (n126 + 3, True) and still_126 == (n126 + 3, True) and relais_126 == (n126 + 4, True) and el126.gelesen == 7
      and pb_126["wert"] == "onePhase" and pb_126["relais"] == "threePhase" and "anders_als_foxcore" not in pb_126
      and pb_126["ausfaelle"] == 1 and pb_126["fehler"] is None,
      (n126, neu_126, aus_126, zurueck_126, ende_126, still_126, relais_126, el126.gelesen, pb_126))
st126.entladen()


class AntwortZaeh(AntwortText):
    """Eine Antwort, die beim Oeffnen erst andere Aufgaben laufen laesst (wie eine Anfrage im Netz)."""

    async def __aenter__(self):
        for _ in range(3):
            await asyncio.sleep(0)
        return self


class SitzungZaeh:
    """Die Box mit festen Antworten je Art (POST mit Token, PUT angenommen, GET mit dem Zustand), jede erst nach einem Wechsel zu anderen
    Aufgaben; die Anfragen der Reihe nach."""

    def __init__(self, token):
        self.token = token
        self.anfragen = []

    def _antwort(self, art, url, kw, *antwort):
        self.anfragen.append((art, url, kw))
        return AntwortZaeh(*antwort)

    def post(self, url, **kw):
        return self._antwort("POST", url, kw, 200, {"Authorization": self.token})

    def put(self, url, **kw):
        return self._antwort("PUT", url, kw, 200)

    def get(self, url, **kw):
        return self._antwort("GET", url, kw, 200, {}, ZUSTAND_3)


hs = Hass(tempfile.mkdtemp(prefix="elli_sperre_", dir=WURZEL))
hs.sitzung = SitzungZaeh(jwt(T0 + 600))
el_s = EL.ElliSchnittstelle(hs, ADRESSE, BENUTZER, PASSWORT, uhr=lambda: 100.0, wanduhr=lambda: T0)


async def zugleich_122():
    return await asyncio.gather(el_s.phase_lesen(), el_s.phase_setzen("onePhase"), el_s.phase_lesen())


erg_122 = asyncio.run(zugleich_122())
check("UB122 S3: eine Anfrage zur Zeit je Schnittstelle: Lesen fuer den Kern und Stellen zugleich melden sich nur einmal an und teilen das "
      "Token (die Box haelt neben FOXcore womoeglich nur eine weitere Anmeldung)",
      erg_122[0] == erg_122[2] == {"value": "threePhase", "currentState": "threePhase", "mode": "automatic", "limitationReason": ""}
      and erg_122[1] is True and [a[0] for a in hs.sitzung.anfragen] == ["POST", "GET", "PUT", "GET"] and el_s.anmeldungen == 1,
      ([a[0] for a in hs.sitzung.anfragen], el_s.anmeldungen, erg_122))
ha_ = Hass(tempfile.mkdtemp(prefix="elli_abgelaufen_", dir=WURZEL))
el_a = EL.ElliSchnittstelle(ha_, ADRESSE, BENUTZER, PASSWORT, uhr=lambda: 100.0, wanduhr=lambda: T0)
ha_.sitzung = SitzungLesen([(200, {"Authorization": jwt(T0 + 600)}), (401,), (200, {"Authorization": jwt(T0 + 600)}),
                            (200, {}, ZUSTAND_3), (401,), (200, {"Authorization": jwt(T0 + 600)}), (200,), (401,)])
r1_123 = asyncio.run(el_a.phase_lesen())
s1_123 = asyncio.run(el_a.phase_setzen("onePhase"))
el_a._token = None
r2_123 = asyncio.run(el_a.phase_lesen())
check("UB123 S3: abgelaufen zaehlt die Antworten 401 auf Lesen und Stellen (das Token endete vor seiner Zeit), nicht eine abgelehnte "
      "Anmeldung",
      r1_123 is not None and s1_123 is True and r2_123 is None and el_a.letzter_fehler == "Box lehnt die Anmeldung ab"
      and el_a.abgelaufen == 2 and el_a.anmeldungen == 4
      and [a[0] for a in ha_.sitzung.anfragen] == ["POST", "GET", "POST", "GET", "PUT", "POST", "PUT", "POST"],
      (el_a.abgelaufen, el_a.anmeldungen, [a[0] for a in ha_.sitzung.anfragen]))


class ProbeMitKern(Probe):
    """Die Zugangsprobe, waehrend FOXhomes Box im Fenster selbst die Phase liest (S3): im Fenster eine Lesung fuer den Kern mit derselben
    Schnittstelle (bis Stufe 2d, Schritt 8 beim dritten von 14 Warten im Fenster)."""

    kern = None

    async def warten(self, s):
        await super().warten(s)
        if s == BZ.FENSTER_S and len(self.gewartet) == 2:
            self.kern = await self.elli.phase_lesen()


TOKEN_L2 = jwt(T0 + 900)
pk = ProbeMitKern([(200, {"Authorization": TOKEN_L}), (200, {}, ZUSTAND_3), (401,), (200, {"Authorization": TOKEN_L2}),
                   (200, {}, ZUSTAND_3), (200, {}, ZUSTAND_3)])
pk.laufen()
pk2 = ProbeMitKern(list(OK_3) + [(200, {}, ZUSTAND_3)])
pk2.laufen()
check("UB124 S3 und die Zugangsprobe: bekommt die Lesung fuer den Kern im Fenster ein 401 (Token verdraengt) und meldet sich neu an, heisst "
      "das 'zwei Anmeldungen nein', obwohl die zweite Lesung mit dem neuen Token gelingt (abgelaufen_im_fenster); gelingt sie mit dem "
      "gehaltenen Token, bleibt es ja; das 401 der zweiten Lesung selbst zaehlt nicht als im Fenster (UB106)",
      pk.ergebnis["zwei_anmeldungen"] is False and pk.ergebnis["abgelaufen_im_fenster"] == 1 and pk.kern is not None
      and pk.anfragen() == ["POST", "GET", "GET", "POST", "GET", "GET"] and "zweite_lesung" not in pk.ergebnis
      and pk2.ergebnis["zwei_anmeldungen"] is True and "abgelaufen_im_fenster" not in pk2.ergebnis
      and pk2.anfragen() == ["POST", "GET", "GET", "GET"] and pk2.elli.abgelaufen == 0 and pk2.kern is not None
      and "abgelaufen_im_fenster" not in pe.ergebnis and pe.elli.abgelaufen == 1,
      (pk.ergebnis, pk.anfragen(), pk2.ergebnis, pk2.anfragen()))
st125 = Stand({STELLT_NICHT: "on"})
st125.setzen(STELLT_NICHT, "off", T0 + 10, mensch=True)  # bis Stufe 2d: FOXcore stellt wieder, zu, der eigene Stand ruht
g125 = st125.aus.elli.gelesen
st125.aus.elli.relais = "onePhase"
st125.takt(T0 + 30)
lage_125 = (st125.box.offen, st125.aus.elli.gelesen - g125, st125.box.z.phase_angefordert)
st125.entladen()
st126 = Stand({STELLT_NICHT: "off"})  # bis Stufe 2d zu seit dem Start: kein eigener Stand
start_126 = (st126.box.z is not None, st126.aus.elli.gelesen, list(st126.hass.hintergrund))
st126.entladen()
st126.takt(T0 + 30)
check("UB125 S3: seit Stufe 2d liest der Takt gleich, wie 'stellt nicht' steht (bis dahin bei zu weiter mit dem ruhenden Stand, ohne "
      "eigenen Stand nicht), schon beim Start; nach dem Entladen nicht mehr",
      lage_125 == (True, 1, "onePhase") and start_126 == (True, 1, ["foxhome_box_phase"]) and st126.aus.elli.gelesen == 1
      and st126.hass.hintergrund == ["foxhome_box_phase"], (lage_125, start_126, st126.aus.elli.gelesen, st126.hass.hintergrund))

# 08.12.2026, 10:22: nach "Ladung beenden" 4 s umgesteckt, zwischen zwei Takten. Das Wort zeigte nie "Frei", 3a vergass die alte Frage
# nicht und stellte keine neue. Seitdem meldet die Box Ein- und Abstecken sofort, und 3a fragt beim ersten "Bereit" nach "Frei".
# Seit Stufe 5c2b (12.12.2026) stehen Lademodus und offene Frage im Speicher (bis dahin nahm der erste Start sie aus HAs Helfern)
iu = Integration(AN, {STELLT_NICHT: "on", STECKER: "SuspendedEV", TX: "0", FREIGABE: "on", LADEN_SW: "off", STATUS_FC: "Angesteckt",
                      WUNSCH_FC: "unavailable", LADEMODUS: "abfahrt", "input_boolean.muster20_ladefrage_gestellt": "on"},
                 speicher=frueher_gespeichert(lademodus="abfahrt", ladefrage="on"))
lm_127 = (iu.system.einstellungen.werte["lademodus"], iu.system.einstellungen.herkunft["lademodus"])
iu.starten()
iu.takt(T0 + 30)
w127 = [iu.box.z.wort]
n0 = len(iu.welt.gerufen)
iu.setzen(STECKER, "Available", T0 + 40)
w127.append(iu.box.z.wort)
iu.setzen(STECKER, "Preparing", T0 + 44)
w127.append(iu.box.z.wort)
iu.setzen(TX, "6", T0 + 47)
iu.setzen(STECKER, "SuspendedEVSE", T0 + 48)
iu.takt(T0 + 60)
w127.append(iu.box.z.wort)
r127 = iu.gerufen(n0)
frage127 = [d for d in r127 if d[0] == "notify" and str(d[2].get("title", "")).endswith(" angesteckt")]
weg127 = [d for d in r127 if d[0] == "notify" and d[2].get("message") == "clear_notification"]
check("UB127 4 s umgesteckt nach 'Ladung beenden' (08.12.2026), zwischen zwei Takten: das Wort zeigt sofort 'Frei' und 'Angesteckt', "
      "3a vergisst die alte Frage (Push weg, Lademodus offen) und fragt beim ersten 'Bereit' neu; das Einstecken startet die Box",
      w127 == ["Angesteckt", "Frei", "Angesteckt", "Bereit"] and len(frage127) == 1 and len(weg127) == 1
      and lm_127 == ("abfahrt", "speicher")
      and iu.system.einstellungen.werte["lademodus"] == "offen" and iu.system.laden.z.ladefrage == "on"
      and any(d[:2] == ("switch", "turn_on") and d[2].get("entity_id") == LADEN_SW for d in r127), (w127, r127))
iu.entladen()

# UB128-UB130 (09.12.2026, Muster26: "Neustart-Fehler beheben"): Neustart mit steckendem Auto in SuspendedEV nach einer Pause. Am 08.12.
# um 12:57 stand danach switch.foxcar_laden auf an (FOXcores erste Lesung nahm bei SuspendedEV immer Start), und der Ladeplan schaltete in
# dieser Ladung nicht mehr ein. Jetzt nimmt die erste Lesung dort den letzten Befehl dieser Ladung aus dem Stellbuch (es bleibt beim
# Neustart in .storage liegen wie der Speicher).
NEUSTART_WELT = {STELLT_NICHT: "on", TX: "21", FREIGABE: "on", LADEN_SW: "on", STATUS_FC: "Bereit", WUNSCH_FC: "unavailable",
                 LADEMODUS: "abfahrt"}
# seit Stufe 5c2b (12.12.2026) der Lademodus im Speicher (bis dahin nahm der erste Start ihn aus HAs Helfer, NEUSTART_WELT)
iv = Integration(AN, dict(NEUSTART_WELT, **{STECKER: "SuspendedEVSE"}), speicher=frueher_gespeichert(lademodus="abfahrt"))
lm_128 = iv.system.einstellungen.werte["lademodus"]
iv.starten()
iv.takt(T0 + 30)
laden_v = iv.entitaet("FoxcarLaden")[0]
laden_v._context = A.Context(user_id=None)  # der Ladeplan (eine Automation), kein Mensch
iv.zeit(T0 + 60)
asyncio.run(laden_v.async_turn_on())
iv.setzen(STECKER, "Charging", T0 + 70)
iv.zeit(T0 + 600)
asyncio.run(laden_v.async_turn_off())
iv.setzen(STECKER, "SuspendedEV", T0 + 900)  # das Auto schlaeft; die 0-W-Grenze gilt in der Box weiter
iv.takt(T0 + 930)
vor_neustart = (iv.box.z.laden, laden_v.is_on, [(b["wunsch_laden"], b["box_transaktion"]) for b in iv.belege() if b["wunsch_laden"]])
stellbuch_v = iv.aus.stellbuch.pfad
gesp_v = copy.deepcopy(A.SPEICHER)
iv.entladen()
iw = Integration(AN, dict(NEUSTART_WELT, **{STECKER: "SuspendedEV"}), speicher=gesp_v, t=T0 + 1000, stellbuch=stellbuch_v)
iw.starten()
iw.takt(T0 + 1030)
laden_w = iw.entitaet("FoxcarLaden")[0]
sensor_w = iw.entitaet("FoxcarBox")[0]
nach_neustart = (iw.box.z.laden, laden_w.is_on, iw.box.z.wort, sensor_w.extra_state_attributes.get("erste_lesung"), iw.box.vorher,
                 sensor_w.extra_state_attributes.get("stellbuch_beim_start"))
box_rufe_w = [g for g in iw.gerufen() if g[0] in ("ocpp", "switch", "rest")]
check("UB128 Neustart in SuspendedEV nach einer Pause: Start/Pause aus dem letzten Befehl dieser Ladung im Stellbuch (aus), Wort "
      "'Bereit', am Sensor erste_lesung 'Stellbuch' und stellbuch_beim_start 'Pause', kein Befehl an die Box",
      vor_neustart == (False, False, [("ein", 21), ("aus", 21)])
      and nach_neustart == (False, False, "Bereit", "Stellbuch", (21, False), "Pause") and box_rufe_w == []
      and lm_128 == "abfahrt" and iw.system.einstellungen.werte["lademodus"] == "abfahrt",
      (vor_neustart, nach_neustart, box_rufe_w))
n0 = len(iw.welt.gerufen)
# in FOXcar "Sofort" gewaehlt: seit Stufe 5c2b an FOXhomes Auswahl select.foxcar_lademodus, von Hand (bis dahin am Helfer, den 5c1 und
# 5c2a als Rueckkanal nahmen)
wahl_w = next(x for x in iw.hass.entitaeten if getattr(x, "entity_id", None) == "select.foxcar_lademodus")
wahl_w._context = A.Context(user_id=NUTZER)
iw.system.einstellungen.uhr = lambda: iw.uhr[0]
iw.zeit(T0 + 1100)
asyncio.run(wahl_w.async_select_option("sofort"))
check("UB129 ... danach schaltet der Ladeplan die Box wieder ein: 'Sofort' in FOXcar gibt die Grenze in diese Ladung (am 08.12. blieb "
      "sie zu, weil der Schalter auf an stand)",
      profil(21, 4140) in iw.gerufen(n0) and iw.box.z.laden is True and laden_w.is_on is True, iw.gerufen(n0))
iw.entladen()
ix = Integration(AN, dict(NEUSTART_WELT, **{STECKER: "SuspendedEV", TX: "22"}), speicher=gesp_v, t=T0 + 2000, stellbuch=stellbuch_v)
ix.starten()
ix.takt(T0 + 2030)
check("UB130 Neustart in eine andere Ladung (Pause im Stellbuch gilt fuer 21, offen ist 22): FOXcores Regel, Start (erste_lesung 'Box')",
      ix.box.vorher == (21, False) and ix.box.z.laden is True and ix.box.z.erste_lesung == "Box"
      and ix.entitaet("FoxcarLaden")[0].is_on is True, (ix.box.vorher, ix.box.z))
ix.entladen()

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
