"""Fuer tests/test_geraete.py (Baustein 5a, FOXplugs als Kern der Geraete). Bis Stufe 2 der Gliederung (09.12.2026) auch fuer
werkzeuge/geraete_gegenprobe.py, das FOXcores Code daneben laufen liess; das Werkzeug ist in Rente (zuletzt im Commit 1267de7).

Eine Seite ist eine kleine Anlage um FOXplugs herum: die Zustaende von HA (Dosen, Leistung, Einspeisung, FOXdures Status), die
Dienste (switch.turn_on/turn_off, persistent_notification.create; mitgeschrieben, mit gestelltem Ausgang je Aufruf), der Bus
(mitgeschrieben, ein Listener darf platzen), die Uhr, der Eintrag mit den Optionen, die Ablage (eine eigene SQLite-Datei), die
Prognose und FOXdure als Objekte (wie FOXcore sie hereinreicht) und der Koordinator (async_refresh: ein Takt, dessen Fehler HA
abfaengt und die alten Daten behaelt; async_request_refresh: nur angefordert). Die FOXhome-Seite steht hier (kern/geraete.py,
geraete_ablage.py, geraete_dienste.py), die FOXcore-Seite stand im Werkzeug (sie brauchte FOXcores Repo).

Ein Fall ist ein Drehbuch: Optionen, Saatzeilen der Ablage, Prognose und FOXdure am Anfang, dann Schritte. Ein Schritt stellt die
Uhr, setzt Zustaende der Welt (nur die Aenderungen), aendert bei Bedarf Prognose, FOXdure oder Optionen und tut eines: takt,
dienst (einer der acht Dienste, durch das Schema wie in HA), helfer (Option, Uebersteuerung, Geraetefeld), neustart (neue
Instanz auf derselben Ablage, Programmliste leer wie nach einem Start) oder still (nur die Welt aendert sich). Mitgeschrieben
werden die Aufrufe, die Ereignisse, das Log, die Antwort, die Takte (die Attribute von sensor.foxplugs_status), die Fehler der
Takte, die Ablage (alle Tabellen, alle Zeilen und Spalten), die Optionen und die Zustaende danach.

Seit Stufe 3a der Gliederung (begonnen 10.12.2026) haelt die Gegenprobe FOXhomes eigenen Stand fest (werkzeuge/geraete_neuaufnahme.py
nimmt die Sollwerte mit dem Code des Baums neu auf). Die Programmliste schreibt der Lauf aus tests/geraete_faelle/
programmstamm_2026-12-02.json in die Ablage, sobald der Kern sie das erste Mal laedt (programme_gesaet); seit 3c gibt es keinen
Stamm im Kern mehr, der sie saeen koennte. Die
Pruefsummen lassen die Felder von Pumpe, Ladegeraet und Dauerlaeufer weg (PROJEKTION, WEG_TAKT, WEG_LAGE, WEG_ABLAGE), denn die
gehen mit 3b. Neue Felder darf ein spaeterer Schritt hier ergaenzen; ein Feld, das schon in den Sollwerten steckt, nur mit einer
neuen Aufnahme.
"""
from __future__ import annotations

import asyncio
import contextlib
import gzip
import hashlib
import importlib
import json
import logging
import math
import os
import re
import sqlite3
import sys
import types
from datetime import date, datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pfad  # noqa: E402
try:  # privat seit Stufe 6d: FOXhomes neue Texte auf FOXcores Wortlaut, nur fuer die Gegenproben (tests/_wortlaut_foxcore.py)
    from _wortlaut_foxcore import wie_foxcore  # noqa: E402
except ImportError:  # oeffentlich: dort laufen keine Gegenproben mit FOXcores Antworten
    def wie_foxcore(x):
        return x

K = _pfad.kern_modul("geraete")
U = _pfad.kern_modul("geraete_uhr")
A = importlib.import_module("custom_components.foxhome.geraete_ablage")
D = importlib.import_module("custom_components.foxhome.geraete_dienste")

# Bis Stufe 3f die internen Entitaeten des Kerns (interne_ids); seitdem nur noch zwei Sensoren in der Welt der Faelle, die der Kern
# nicht liest (die Falldatei nennt sie unter "ids").
IDS = {"grid_export": "sensor.pruef_einspeisung", "foxdure_status": "sensor.pruef_foxdure_status"}
UTC = timezone.utc

# Stufe 3a: die Programmliste der Faelle (die 31 Zeilen des Stamms vom 02.12.2026, seit 3c vom Pruefstand in die Ablage
# geschrieben) und was die Pruefsummen weglassen
PROGRAMMSTAMM_DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "geraete_faelle", "programmstamm_2026-12-02.json")
with open(PROGRAMMSTAMM_DATEI, encoding="utf-8") as _datei:
    PROGRAMMSTAMM = json.load(_datei)
PROJEKTION = True  # werkzeuge/geraete_neuaufnahme.py schaltet sie fuer den Abgleich mit der alten Datei ab
WEG_TAKT = ("charger_mode", "charger_condition_met", "pump_run_minutes", "pump_runs_per_day", "pump_runs_completed_today")
WEG_LAGE = ("bedienart",)  # "dauerlaeufer" oder "programmgebunden"; mit den Dauerlaeufern (3b) ohne Sinn, kein Leser
WEG_ABLAGE = {"foxplugs_device_state": ("pump_runs_completed_today", "pump_runs_reset_date")}


# Stufe 6b: die Schreibhilfe in FOXplugs' Antworten nennt keine Dose der Anlage mehr. Die aufgezeichneten Faelle tragen FOXcores Wortlaut;
# beim Laden tritt der neue an seine Stelle (nur dieser Satz, sonst bleibt der Vergleich Wort fuer Wort).
SCHREIBHILFE_ALT = re.compile(r"\(switch\.[0-9a-z_]+ hat vier Nullen, switch\.[0-9a-z_]+ drei\)")
SCHREIBHILFE_NEU = "(die entity_id der Dose, Zeichen fuer Zeichen wie in HA)"


def faelle_laden(pfad: str) -> dict:
    """Die Faelle einer Gegenprobe (json.gz), mit FOXhomes Schreibhilfe statt FOXcores."""
    with gzip.open(pfad, "rt", encoding="utf-8") as datei:
        return json.loads(SCHREIBHILFE_ALT.sub(SCHREIBHILFE_NEU, datei.read()))


def programme_saeen(store) -> bool:
    """Die Programmliste der Faelle in eine Ablage, wie bis 3c die Erstbefuellung im Kern (programmliste_sicherstellen) sie schrieb:
    nur, wenn der Merker "programmliste_befuellt" fehlt, dann die Zeilen aus PROGRAMMSTAMM (INSERT OR IGNORE), den Zaehler der
    Kennungen (eins ueber jeder Nummer, die dann in Liste, Lernzeilen, Wahl oder "zuletzt gewaehlt" steht) und den Merker, in einer
    Transaktion. Eigenes SQL, nicht der Code der Ablage: der Pruefstand speist sich nicht aus dem Pruefling. True, wenn gesaet."""
    conn = store._connect()  # legt die Ablage samt allen Tabellen an, wie der erste Zugriff im Kern
    try:
        if conn.execute("SELECT 1 FROM foxplugs_meta WHERE schluessel = 'programmliste_befuellt'").fetchone() is not None:
            return False
        for z in PROGRAMMSTAMM:
            conn.execute(
                "INSERT OR IGNORE INTO foxplugs_programme(device_key, programm_id, reihenfolge, name, stellung, dauer_min_von,"
                " dauer_min_bis, ausgeblendet, quelle) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (z["device_key"], z["programm_id"], int(z["reihenfolge"]), z["name"], z.get("stellung"), z.get("dauer_min_von"),
                 z.get("dauer_min_bis"), 1 if z.get("ausgeblendet") else 0, z.get("quelle") or "stamm"))
        kennungen = [str(r[0]) for r in conn.execute(
            "SELECT programm_id FROM foxplugs_programme UNION ALL SELECT programm_id FROM foxplugs_program_state")]
        for wahl, zuletzt in conn.execute("SELECT selected_program_id, last_selected_program_id FROM foxplugs_device_state"):
            kennungen += [str(k) for k in (wahl, zuletzt) if k]
        nummern = [int(k.rpartition("-")[2]) for k in kennungen if k.rpartition("-")[1] and k.rpartition("-")[2].isdigit()]
        conn.execute("INSERT INTO foxplugs_meta(schluessel, wert) VALUES ('programmliste_naechste_nummer', ?)"
                     " ON CONFLICT(schluessel) DO UPDATE SET wert = excluded.wert", (str(1 + max(nummern, default=0)),))
        conn.execute("INSERT INTO foxplugs_meta(schluessel, wert) VALUES ('programmliste_befuellt', ?)"
                     " ON CONFLICT(schluessel) DO NOTHING", (str(len(PROGRAMMSTAMM)),))
        conn.commit()
        return True
    finally:
        conn.close()


@contextlib.contextmanager
def programme_gesaet():
    """Waehrend eines Falls steht die Programmliste der Faelle in der Ablage, sobald der Kern sie das erste Mal laedt: vor dem
    Lesen saet programme_saeen (einmal, ueber den Merker). Bis 3c tat das die Erstbefuellung im Kern an genau dieser Stelle, und so
    stehen die Sollwerte in der Gegenprobe. Beim Betreiber steht die Liste laengst; ein Unterschied zeigte sich nur in der Ablage
    vor dem ersten Laden (Fall ohne Einrichtung, Fall, der mit einem Neustart beginnt)."""
    lesen = A.FoxcoreFoxplugsStore.programmliste_lesen

    def lesen_nach_saat(store):
        programme_saeen(store)
        return lesen(store)

    A.FoxcoreFoxplugsStore.programmliste_lesen = lesen_nach_saat
    try:
        yield
    finally:
        A.FoxcoreFoxplugsStore.programmliste_lesen = lesen


def projektion_lage(lage):
    """Die Lage eines Geraets (im Takt und in der Antwort eines Befehls) ohne die Bedienart (Stufe 3a)."""
    if not PROJEKTION or not isinstance(lage, dict):
        return lage
    return {k: v for k, v in lage.items() if k not in WEG_LAGE}


def _geraetezeile(g):
    if not isinstance(g, dict):
        return g
    aus = {k: v for k, v in g.items() if k not in WEG_TAKT}
    if "lage" in aus:
        aus["lage"] = projektion_lage(aus["lage"])
    return aus


def projektion_takt(takt):
    """Ein Takt (foxplugs.summary.devices, wie am Sensor) ohne die Felder von Pumpe und Ladegeraet und ohne die Bedienart (Stufe 3a)."""
    if not PROJEKTION or not isinstance(takt, dict):
        return takt
    fp = takt.get("foxplugs")
    summary = fp.get("summary") if isinstance(fp, dict) else None
    if not isinstance(summary, dict) or not isinstance(summary.get("devices"), list):
        return takt
    return {**takt, "foxplugs": {**fp, "summary": {**summary, "devices": [_geraetezeile(g) for g in summary["devices"]]}}}


def projektion_ablage(ablage):
    """Die Ablage ohne die Spalten der Pumpe (Stufe 3a)."""
    if not PROJEKTION or not isinstance(ablage, dict):
        return ablage
    aus = dict(ablage)
    for tabelle, weg in WEG_ABLAGE.items():
        if tabelle in aus:
            spalten = aus[tabelle]["spalten"]
            behalten = [i for i, s in enumerate(spalten) if s not in weg]
            aus[tabelle] = {"spalten": [spalten[i] for i in behalten],
                            "zeilen": [[z[i] for i in behalten] for z in aus[tabelle]["zeilen"]]}
    return aus


class Zst:
    """Ein Zustand wie HAs State: state und attributes."""

    def __init__(self, state, attributes=None):
        self.state = state
        self.attributes = dict(attributes or {})


class DienstAusfall(Exception):
    """Ein Dienstaufruf scheitert (in HA etwa HomeAssistantError) - der gestellte Ausgang "fehler"."""


class BusAusfall(Exception):
    """Ein Listener am Bus platzt - der gestellte Ausgang "fehler" beim Feuern."""


class Eintrag:
    def __init__(self, optionen):
        self.options = json.loads(json.dumps(optionen))
        self.entry_id = "e1"
        self.data = {}


class Prognose:
    """FOXcores Solarprognose als Objekt (parse_solar_forecast liest last_forecast; nur_anzeige markiert die Plan-Prognose)."""

    def __init__(self):
        self.last_forecast = {}


class Foxdure:
    """FOXdure als Objekt (der Takt liest last_summary; leer heisst: Rueckfall auf FOXdures Status-Sensor)."""

    def __init__(self):
        self.last_summary = {}


def kanon(x):
    """Vergleichbar und stabil: Mengen sortiert, Tupel als Listen, Zeitpunkte als ISO, NaN als Text."""
    if isinstance(x, dict):
        return {str(k): kanon(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [kanon(v) for v in x]
    if isinstance(x, (set, frozenset)):
        return sorted((kanon(v) for v in x), key=lambda v: json.dumps(v, sort_keys=True, default=str))
    if isinstance(x, (datetime, date)):
        return {"zeit": x.isoformat()}
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        return {"zahl": repr(x)}
    if isinstance(x, bytes):
        return {"bytes": x.hex()}
    if x is None or isinstance(x, (bool, int, float, str)):
        return x
    return {"objekt": type(x).__name__, "text": str(x)}


def h16(x) -> str:
    return hashlib.sha256(json.dumps(kanon(x), sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]


def ablage_auszug(pfad: str) -> dict:
    """Alle Tabellen der Ablage: Spalten in Reihenfolge, Zeilen sortiert. Nur lesend."""
    if not os.path.exists(pfad):
        return {}
    conn = sqlite3.connect("file:%s?mode=ro" % pfad, uri=True)
    try:
        aus = {}
        for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall():
            spalten = [z[1] for z in conn.execute("PRAGMA table_info(%s)" % name).fetchall()]
            zeilen = [list(z) for z in conn.execute("SELECT * FROM %s" % name).fetchall()]
            zeilen.sort(key=lambda z: json.dumps(kanon(z), default=str))
            aus[name] = {"spalten": spalten, "zeilen": zeilen}
        return aus
    finally:
        conn.close()


def fehler_wert(fehler: BaseException) -> dict:
    """Eine Ausnahme als Antwort; die Ablehnung durch einen Dienst heisst auf beiden Seiten "abgelehnt"."""
    art = type(fehler).__name__
    if art in ("ServiceValidationError", "DienstFehler"):
        art = "abgelehnt"
    if art in ("SchemaFehler", "Invalid", "MultipleInvalid"):
        art = "schema"
    return {"fehler": art, "text": str(fehler)}


class _Mitschnitt(logging.Handler):
    def __init__(self, ziel):
        super().__init__(logging.DEBUG)
        self.ziel = ziel

    def emit(self, record):
        try:
            text = record.getMessage()
        except Exception as e:  # noqa: BLE001
            text = "<unformatierbar: %s>" % e
        exc = record.exc_info[0].__name__ if record.exc_info and record.exc_info[0] else None
        self.ziel.append([record.levelname, text, exc])


def logger_mitschneiden(logger: logging.Logger, ziel: list) -> None:
    for h in list(logger.handlers):
        if isinstance(h, _Mitschnitt):
            logger.removeHandler(h)
    logger.addHandler(_Mitschnitt(ziel))
    logger.setLevel(logging.DEBUG)
    logger.propagate = False


# --------------------------------------------------------------------------------------------------------------
# Die Seite (fuer beide gleich)
# --------------------------------------------------------------------------------------------------------------
class Seite:
    name = "?"

    def __init__(self, wurzel: str, fall: dict):
        self.wurzel = wurzel
        self.zustaende: dict[str, Zst] = {}
        self.eintrag = Eintrag(fall["optionen"]) if fall.get("eingerichtet", True) else None
        self.mit_koordinator = fall.get("koordinator", True)
        self.prognose = Prognose()
        self.foxdure = Foxdure()
        self.daten = None
        self.log: list = []
        self.aufrufe: list = []
        self.ereignisse: list = []
        self.takte: list = []
        self.takt_fehler: list = []
        self.ausgaenge: list = []
        self.bus_ausgaenge: list = []
        self.n_aufruf = self.n_bus = self.angefordert = 0

    # --- was beide Seiten an HA sehen ------------------------------------------------------------------------
    def get(self, eid):
        return self.zustaende.get(eid)

    def call(self, domain, service, data, blocking=False):
        data = json.loads(json.dumps(data, default=str))
        self.aufrufe.append([domain, service, data])
        k = self.n_aufruf
        self.n_aufruf += 1
        ausgang = self.ausgaenge[k] if k < len(self.ausgaenge) else "folgt"
        if ausgang == "fehler":
            raise DienstAusfall("%s.%s nicht ausgefuehrt (gestellter Ausfall)" % (domain, service))
        if domain == "switch" and service in ("turn_on", "turn_off"):
            eid = str(data.get("entity_id") or "")
            if ausgang == "folgt":
                self.zustaende[eid] = Zst("on" if service == "turn_on" else "off")
            elif ausgang == "unerreichbar":
                self.zustaende[eid] = Zst("unavailable")
        return None

    def fire(self, typ, data):
        self.ereignisse.append([typ, json.loads(json.dumps(data, default=str))])
        k = self.n_bus
        self.n_bus += 1
        if k < len(self.bus_ausgaenge) and self.bus_ausgaenge[k] == "fehler":
            raise BusAusfall("Listener fuer %s geplatzt (gestellt)" % typ)

    # --- der Koordinator --------------------------------------------------------------------------------------
    def refresh(self):
        """coordinator.async_refresh: ein Takt; wirft er, haelt HA die alten Daten (und meldet den Fehler)."""
        try:
            snap = self.takt_roh()
        except Exception as fehler:  # noqa: BLE001 - so wie DataUpdateCoordinator
            self.takt_fehler.append(fehler_wert(fehler))
            return self.daten
        self.daten = snap
        self.takte.append(snap)
        return snap

    def anfordern(self):
        """coordinator.async_request_refresh: entprellt - der Takt kommt spaeter."""
        self.angefordert += 1

    # --- je Seite ---------------------------------------------------------------------------------------------
    def takt_roh(self):
        raise NotImplementedError

    def dienst_roh(self, name, daten):
        raise NotImplementedError

    def helfer_roh(self, name, args):
        raise NotImplementedError

    def neustart(self):
        raise NotImplementedError

    def uhr(self, t):
        raise NotImplementedError

    def ablage_pfad(self):
        raise NotImplementedError

    def saat(self, eintraege):
        raise NotImplementedError

    # --- der Schritt -----------------------------------------------------------------------------------------
    def welt_setzen(self, welt: dict):
        for eid, wert in (welt or {}).items():
            if wert is None:
                self.zustaende.pop(eid, None)
            else:
                self.zustaende[eid] = Zst(wert[0], wert[1] if len(wert) > 1 else None)

    def schritt(self, s: dict) -> dict:
        self.log.clear()
        self.aufrufe, self.ereignisse, self.takte, self.takt_fehler = [], [], [], []
        self.ausgaenge, self.bus_ausgaenge = list(s.get("ausgaenge") or ()), list(s.get("bus") or ())
        self.n_aufruf = self.n_bus = self.angefordert = 0
        self.uhr(s["t"])
        self.welt_setzen(s.get("welt"))
        if "prognose" in s:
            p = s["prognose"] or {}
            self.prognose.last_forecast = p.get("last_forecast")
            if p.get("nur_anzeige"):
                self.prognose.nur_anzeige = True
            elif hasattr(self.prognose, "nur_anzeige"):
                del self.prognose.nur_anzeige
        if "foxdure" in s:
            self.foxdure.last_summary = s["foxdure"]
        if "optionen" in s and self.eintrag is not None:
            self.eintrag.options = json.loads(json.dumps(s["optionen"]))
        art = s["art"]
        antwort = None
        if art == "takt":
            self.refresh()
        elif art == "dienst":
            try:
                daten = D.daten_pruefen(s["dienst"], s["daten"])
            except D.SchemaFehler as fehler:
                antwort = fehler_wert(fehler)
            else:
                try:
                    antwort = self.dienst_roh(s["dienst"], daten)
                except Exception as fehler:  # noqa: BLE001 - die Ablehnung ist die Antwort
                    antwort = fehler_wert(fehler)
        elif art == "helfer":
            try:
                antwort = self.helfer_roh(s["helfer"], s["args"])
            except Exception as fehler:  # noqa: BLE001
                antwort = fehler_wert(fehler)
        elif art == "neustart":
            self.neustart()
        elif art != "still":
            raise ValueError(art)
        return {
            "aufrufe": self.aufrufe, "ereignisse": self.ereignisse, "log": list(self.log), "antwort": kanon(antwort),
            "takte": [kanon(t) for t in self.takte], "takt_fehler": self.takt_fehler, "angefordert": self.angefordert,
            "ablage": ablage_auszug(self.ablage_pfad()), "optionen": kanon(self.eintrag.options if self.eintrag else None),
            "zustaende": {e: [z.state, kanon(z.attributes)] for e, z in sorted(self.zustaende.items())},
        }


def verdichten(aus: dict) -> dict:
    """Was ein Fall speichert: Aufrufe, Ereignisse und Fehler ganz, das Grosse als Pruefsumme."""
    antwort = aus["antwort"]
    if isinstance(antwort, dict) and ("lage" in antwort or "programme" in antwort):
        antwort = {k: (h16(projektion_lage(v) if k == "lage" else v) if k in ("lage", "programme") else v) for k, v in antwort.items()}
    return {"aufrufe": aus["aufrufe"], "ereignisse": aus["ereignisse"], "antwort": antwort,
            "takte": [h16(projektion_takt(t)) for t in aus["takte"]], "takt_fehler": aus["takt_fehler"],
            "angefordert": aus["angefordert"], "log": h16(aus["log"]), "ablage": h16(projektion_ablage(aus["ablage"])),
            "optionen": h16(aus["optionen"]), "zustaende": h16(aus["zustaende"])}


def unterschiede(a: dict, b: dict) -> list:
    """Welche Teile zweier Schrittausgaben sich unterscheiden (Name, a, b)."""
    return [(k, a.get(k), b.get(k)) for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


# --------------------------------------------------------------------------------------------------------------
# Die FOXhome-Seite
# --------------------------------------------------------------------------------------------------------------
class FhSeite(Seite):
    name = "FOXhome"

    def __init__(self, wurzel: str, fall: dict):
        super().__init__(wurzel, fall)
        self.pfad = os.path.join(wurzel, A.DB_FILENAME)
        seite = self
        self.anbindung = types.SimpleNamespace(
            states=types.SimpleNamespace(get=self.get), services=types.SimpleNamespace(call=self.call),
            bus=types.SimpleNamespace(fire=self.fire), riegel=A.RIEGEL, ablage=lambda: A.FoxcoreFoxplugsStore(seite.pfad))
        logger_mitschneiden(K._LOGGER, self.log)
        self.inst = self._instanz()

    def _instanz(self):
        return K.HomeAssistantFoxplugsData(self.anbindung, self.eintrag or Eintrag({}), self.prognose, self.foxdure)

    def takt_roh(self):
        return self.inst.takt()

    def dienst_roh(self, name, daten):
        return D.DIENSTE[name](self._umgebung(), daten)

    def _umgebung(self):
        seite = self

        def schreiben(options):
            seite.eintrag.options = options

        return types.SimpleNamespace(
            eintrag=self.eintrag, states=self.anbindung.states, riegel=A.RIEGEL, ablage=self.anbindung.ablage,
            optionen_schreiben=schreiben, takt_sofort=(self.refresh if self.mit_koordinator else (lambda: None)),
            takt_anfordern=(self.anfordern if self.mit_koordinator else (lambda: None)))

    def helfer_roh(self, name, args):
        u = self._umgebung()
        if name == "option":
            return D.option_setzen(u, *args)
        if name == "uebersteuerung":
            return D.uebersteuerung_setzen(u, *args)
        if name == "geraetefeld":
            return D.geraetefeld_setzen(u, *args)
        raise ValueError(name)

    def neustart(self):
        K._PROGRAMMLISTE = ()
        self.daten = None
        self.inst = self._instanz()

    def uhr(self, t):
        U.utcnow = lambda: datetime.fromtimestamp(t, UTC)

    def ablage_pfad(self):
        return self.pfad

    def saat(self, eintraege):
        store = A.FoxcoreFoxplugsStore(self.pfad)
        saat_schreiben(store, eintraege)


def saat_schreiben(store, eintraege):
    """Saatzeilen in eine Ablage (beide Seiten gleich): [methode, argumente...]."""
    for e in eintraege or ():
        art = e[0]
        if art == "zeile":
            store.set_device_state(e[1], **e[2])
        elif art == "programm":
            store.set_program_state(e[1], e[2], **e[3])
        elif art == "sperre":
            store.set_sperre_aktiv(e[1], bool(e[2]))
        elif art == "frei":
            store.set_device_enabled(e[1], bool(e[2]))
        elif art == "speicher":
            store.set_allow_battery_supply(e[1], bool(e[2]))
        else:
            raise ValueError(art)


def fall_fahren(seite: Seite, fall: dict, rueckruf=None) -> list:
    """Einen Fall auf einer Seite fahren; gibt die Schrittausgaben zurueck (rueckruf(nr, schritt, ausgabe) je Schritt)."""
    K._PROGRAMMLISTE = ()
    seite.saat(fall.get("saat"))
    if "prognose" in fall:
        seite.prognose.last_forecast = (fall["prognose"] or {}).get("last_forecast")
    if "foxdure" in fall:
        seite.foxdure.last_summary = fall["foxdure"]
    seite.welt_setzen(fall.get("welt"))
    aus = []
    # "programme": false - ein Fall ohne Programmliste, wie ein neuer Haushalt (Stufe 3c)
    with programme_gesaet() if fall.get("programme", True) else contextlib.nullcontext():
        for nr, s in enumerate(fall["schritte"]):
            a = seite.schritt(s)
            aus.append(a)
            if rueckruf is not None:
                rueckruf(nr, s, a)
    return aus


def asyncio_laufen(coro):
    return asyncio.run(coro)


def fall_pruefen(fall: dict, bis_zum_ersten: bool = False, besitzer: int | None = None) -> dict:
    """Einen gespeicherten Fall auf der FOXhome-Seite nachfahren und Schritt fuer Schritt mit FOXcores Antworten vergleichen.

    Der Pruefordner traegt die Prozessnummer des Besitzers (Standard: dieser Prozess). Beendet die Pruefung ihre Arbeiter vorzeitig
    (FOXHOME_GERAETE_SCHNELL), raeumt der Besitzer die Ordner danach selbst (ordner_raeumen)."""
    import shutil
    import tempfile

    wurzel = tempfile.mkdtemp(prefix="geraete_test_%d_" % (besitzer or os.getpid()), dir=os.environ.get("TMPDIR"))
    stand = {"gleich": 0, "erste": None, "schritte": 0}
    try:
        seite = FhSeite(wurzel, fall)

        class _Halt(Exception):
            pass

        def rueck(nr, s, a):
            stand["schritte"] += 1
            v = verdichten(wie_foxcore(a))
            if v == s["soll"]:
                stand["gleich"] += 1
            elif stand["erste"] is None:
                teile = [k for k in sorted(set(v) | set(s["soll"])) if v.get(k) != s["soll"].get(k)]
                stand["erste"] = "Schritt %d (%s): %s" % (nr, s["art"], ", ".join(
                    "%s ist %s, soll %s" % (k, json.dumps(v.get(k), ensure_ascii=False)[:160],
                                            json.dumps(s["soll"].get(k), ensure_ascii=False)[:160]) for k in teile))
                if bis_zum_ersten:
                    raise _Halt()

        try:
            fall_fahren(seite, fall, rueck)
        except _Halt:
            pass
        except Exception as fehler:  # noqa: BLE001 - ein Absturz ist ein Befund, keine Antwort
            stand["erste"] = stand["erste"] or "Absturz nach %d Schritten: %s: %s" % (stand["schritte"], type(fehler).__name__, fehler)
            stand["absturz"] = True
    finally:
        shutil.rmtree(wurzel, ignore_errors=True)
    return {"name": fall["name"], "soll_schritte": len(fall["schritte"]), **stand}


# --------------------------------------------------------------------------------------------------------------
# Die Uhr gegen HAs Antworten (werkzeuge/geraete_uhr_probe.py schreibt sie, tests/test_geraete.py rechnet sie nach)
# --------------------------------------------------------------------------------------------------------------
def uhr_als_wert(ergebnis):
    """Ein Ergebnis vergleichbar: None, eine Ausnahme (Art, Text) oder ein Zeitpunkt (isoformat, Zonenart, Versatz)."""
    from zoneinfo import ZoneInfo

    if isinstance(ergebnis, BaseException):
        return {"fehler": type(ergebnis).__name__, "text": str(ergebnis)}
    if ergebnis is None:
        return None
    if ergebnis.tzinfo is None:
        art = "keine"
    elif ergebnis.tzinfo == UTC:
        art = "utc"
    elif ergebnis.tzinfo is ZoneInfo("Europe/Berlin"):
        art = "berlin"
    else:
        art = "versatz"
    versatz = ergebnis.utcoffset()
    return {"iso": ergebnis.isoformat(), "zone": art, "versatz_s": None if versatz is None else versatz.total_seconds()}


def uhr_zeit_aus_text(t: dict):
    from datetime import timedelta
    from zoneinfo import ZoneInfo

    wert = datetime.fromisoformat(t["iso"]).replace(fold=t["fold"])
    if t["art"] == "naiv":
        return wert
    if t["art"] == "utc":
        return wert.replace(tzinfo=UTC)
    if t["art"] == "berlin":
        return wert.replace(tzinfo=ZoneInfo("Europe/Berlin"))
    return wert.replace(tzinfo=timezone(timedelta(minutes=t["versatz_min"])))


def uhr_rufen(fn, *args):
    try:
        return fn(*args)
    except Exception as fehler:  # noqa: BLE001 - die Ausnahme ist Teil der Antwort
        return fehler


def uhr_vergleichen(daten: dict, uhr) -> tuple:
    """(gleich je Art, falsch je Art) fuer die gespeicherten Antworten HAs gegen eine Uhr (kern/geraete_uhr.py)."""
    gleich = {"parse_datetime": 0, "zeiten": 0, "utc_from_timestamp": 0}
    falsch = {"parse_datetime": [], "zeiten": [], "utc_from_timestamp": []}
    for text, soll in daten["parse_datetime"]:
        ist = uhr_als_wert(uhr_rufen(uhr.parse_datetime, text))
        if ist == soll:
            gleich["parse_datetime"] += 1
        else:
            falsch["parse_datetime"].append((text, ist, soll))
    for name, zeit, soll in daten["zeiten"]:
        ist = uhr_als_wert(uhr_rufen(getattr(uhr, name), uhr_zeit_aus_text(zeit)))
        if ist == soll:
            gleich["zeiten"] += 1
        else:
            falsch["zeiten"].append((name, zeit, ist, soll))
    for ts, soll in daten["utc_from_timestamp"]:
        ist = uhr_als_wert(uhr_rufen(uhr.utc_from_timestamp, ts))
        if ist == soll:
            gleich["utc_from_timestamp"] += 1
        else:
            falsch["utc_from_timestamp"].append((ts, ist, soll))
    return gleich, falsch


def ordner_raeumen(besitzer: int) -> None:
    """Die Pruefordner eines Besitzers (fall_pruefen) loeschen - auch die von vorzeitig beendeten Arbeitern."""
    import glob
    import shutil
    import tempfile

    for ordner in glob.glob(os.path.join(os.environ.get("TMPDIR") or tempfile.gettempdir(), "geraete_test_%d_*" % besitzer)):
        shutil.rmtree(ordner, ignore_errors=True)
