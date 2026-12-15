"""FOXhome, Baustein 6a: FOXhomes eigener Energieverlauf, mit der Uebergabe aus FOXcores Datei (02.12.2026, seit Stufe 2d ohne Schatten).

Plan Baustein 6 (docs/baustein6_foxcore_quellen_plan_2026-12-02.md, angenommen am 02.12.2026):
der Energieverlauf zieht eins zu eins aus FOXcore nach FOXhome (6a).
Stufe 1 und 2 (kern/verlauf.py, verlauf_ablage.py, verlauf_quellen.py; Gegenprobe gegen FOXcores Code, Nachrechnen gegen FOXcores
Datei) stehen in docs/baustein6a_energieverlauf_2026-12-02.md.

Bis Stufe 2d der Gliederung, Schritt 8 (10.12.2026; docs/gliederung_plan_2026-12-08.md) stand hier auch der Schatten des Verlaufs
(Baustein 6a Stufe 3): Ohne Uebernahme rechnete der Kern FOXcores Takt mit FOXcores Staenden nach, um :25 (und :55, fehlte FOXcores
Zeile noch) verglich er mit FOXcores Datei (/config/.storage/foxcore_history.db: die Zeile der Viertelstunde, die Zeiger nach dem Takt,
die Prognose je Tag, die eigene Lesung von :10), um :03 glich er die eigenen Zeiger an FOXcores an; der Rueckweg setzte den Merker der
Uebernahme auf "schatten" zurueck, der Sensor sensor.foxhome_verlauf_schatten (seit Stufe 2c nicht mehr angelegt) zeigte die Zahlen
(er hoerte auf zuhoerer und zeigte auch gestartet_ts und beginn; die drei gingen mit ihm).
Nach der Uebernahme verglich er FOXhomes eigene Zusammenfassung des Autos mit FOXevvcs (S5). FOXhome fuehrt den Verlauf seit der
Uebernahme von Baustein 6 (06.12.2026) selbst, FOXcore ist seit S8 am 07.12.2026 aus, es gab nichts mehr zu vergleichen. Geblieben ist
FOXhomes eigener Verlauf; die Klasse behaelt ihren Namen VerlaufSchatten (die HA-Proben ersetzen sie beim Namen).

Je Viertelstunde rechnet der Kern FOXcores Takt (history_collector._collect_sync, hh:00/15/30/45:10 Ortszeit) aus FOXhomes eigener
Lesung und schreibt in FOXhomes eigene Datei (/config/.storage/foxhome_verlauf.db). In Sekunden nach hh:00/15/30/45 Ortszeit:
  :03  .storage/energy lesen: welche Zaehler. Beim ersten Mal einmal die Uebergabe (EigeneDatei.uebergabe): FOXcores Viertelstunden
       und Tage, die in FOXhomes Datei fehlen, und FOXcores Zeiger, wo sie neuer sind; ohne FOXcores Datei uebergibt sie nichts. Ob sie
       schon lief, sagt der Merker in FOXhomes Datei (Tabelle foxhome_uebernahme, Modus "uebernommen" mit der Uebergabe); steht dort
       "schatten" (ein Rueckweg vor Stufe 2d, Schritt 8), laeuft sie noch einmal, zweimal gerufen aendert sie nichts. Den Merker lesen
       auch Haus/Speicher (schatten_haus_speicher) und der Lernfaktor der eigenen Prognose (prognose_eigen.merker_gesetzt).
  :10  selbst lesen, was FOXcore zu dieser Zeit las: die Zaehler der Gruppen, die Zusammenfassung des Autos, die Prognose, Arbeits- und
       Grundpreis, die Zone (in der Ereignisschleife, ohne Datei). Die Lesung ist der Eingang des Kerns; er rechnet sofort und schreibt
       in FOXhomes Datei.
Die Zusammenfassung des Autos las FOXhome bis zur ESA aus FOXevvc in FOXcore; seit S5 des Plans zum Abschalten von FOXcore (06.12.2026)
mit eigenes_auto (bis Stufe 2d, Schritt 9 nur ohne FOXcore, Lesesystem.ohne_foxcore; seitdem immer) setzt FOXhome sie selbst zusammen
(auto_eigen: Modus real, FOXhomes Grenze der Ladeleistung, der Zaehler der Box). Die Prognose kommt aus der Quelle, die der Aufrufer nennt
(prognose_quelle, FOXhomes eigene, 6b); ohne sie keine (bis Stufe 2d, Schritt 8 dann FOXsuns aus FOXcore).

FOXcores Datei wird nur von der Uebergabe gelesen: sqlite mode=ro, kurze Abfragen, keine offene Verbindung, nur um :03 (nie um :10:
sie laeuft ohne WAL, ein Leser liesse FOXcores Schreiben warten). In FOXcore und HA wird nichts gesetzt, gerufen oder gefeuert (V13).
"""

from __future__ import annotations

import asyncio
import copy
import json
import logging
import os
import sqlite3
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_utc_time_change

from . import bestand
from . import verlauf_ablage as VA
from . import verlauf_quellen as VQ
from .kern import einrichtung as E
from .kern import verlauf as K
from .zeitgeber import geplant

_LOGGER = logging.getLogger(__name__)

FOXCORE = "foxcore"
FC_DATEI = (".storage", "foxcore_history.db")
EIGENE_DATEI = (".storage", VA.DB_FILENAME)
MINUTEN = (0, 15, 30, 45)
VOR_S, LESEN_S = 3, 10  # bis Stufe 2d, Schritt 8 dazu RECHNEN_S, NACHSEHEN_S = 25, 55 (der Vergleich)
# Was der Kern aus FOXevvcs Zusammenfassung liest (kern/verlauf.py, takt)
AUTO_FELDER = ("vehicle_mode", "max_charging_power_w") + tuple(f for _, f in K.AUTO_ZAEHLER)
# S5 des Plans zum Abschalten von FOXcore (06.12.2026, docs/foxcore_abschalten_plan_2026-12-06.md, Abschnitt 1.6): Ohne FOXcore setzt
# FOXhome die Zusammenfassung selbst zusammen, wie FOXevvc sie im echten Betrieb fuehrt (ha_evvc, Summary): Modus "real", die
# eingestellte Ladeleistung, total_charged_kwh ist der Lebenszaehler der Box (#223, "Energy Active Import Register", nie die Energie der
# Sitzung), die drei anderen Zaehler None (im echten Betrieb nicht aufgeschluesselt, #199 und #286; den Netzanteil leitet der Kern ab).
# Gemessen am 06.12.: FOXcores Zeiger group:ev_charged_kwh:real stand auf dem Wert dieses Zaehlers (420,743 kWh), die drei anderen
# Zeiger seit 23.09. (Simulation) unveraendert; FOXcore meldete den Modus real und 11000 W, FOXhomes Schieber geht bis 11000 W.
AUTO_ZAEHLER_BOX = bestand.WALLBOX.get(E.BOX_ZAEHLER)  # seit Stufe 4b aus dem Bestand (ohne anlage.py None)
AUTO_LADELEISTUNG = "number.foxcar_ladeleistung"  # FOXhomes Schieber der Ladeleistung (3b), sein max ist die eingestellte Grenze
LETZTE = 10
MERKER = "foxhome_uebernahme"  # in FOXhomes eigener Datei: modus und die letzte Uebergabe mit ihren Zahlen
MODUS_UEBERNOMMEN = "uebernommen"  # bis Stufe 2d, Schritt 8 setzte der Rueckweg des Schattens "schatten"


# ----------------------------------------------------------------------------------------------------------------------
# Kleine Rechnungen
# ----------------------------------------------------------------------------------------------------------------------
def _iso(t: Optional[datetime]) -> Optional[str]:
    return None if t is None else t.astimezone(timezone.utc).isoformat()


def _zeit(text: Any) -> Optional[datetime]:
    """Eine Zeit aus der Datei; ohne Versatz gilt UTC (wie history_store.get_meter_cursor)."""
    try:
        t = datetime.fromisoformat(str(text))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo is not None else t.replace(tzinfo=timezone.utc)


def eingang_selbst(slot: datetime, jetzt: datetime, gruppen: Mapping[str, Sequence[str]], lesung: Mapping[str, Any]) -> K.Eingang:
    """Der Eingang des Kerns: alles aus der eigenen Lesung von :10, so wie FOXcores _collect_sync liest (Zustaende der Zaehler,
    FOXevvcs Zusammenfassung, Prognose, Preise, Zone). `jetzt` ist die Zeit der Lesung. Bis Stufe 2d, Schritt 8 gab es daneben
    den Eingang des Schattens (eingang_bauen, mit FOXcores Staenden)."""
    preise = lesung.get("preise") or (None, None)
    auto = lesung.get("auto")
    return K.Eingang(slot_start=slot, jetzt=jetzt, gruppen={g: list(gruppen.get(g) or ()) for g in K.GRUPPEN},
                     zustaende=dict(lesung.get("zustaende") or {}), auto=None if auto is None else dict(auto),
                     beiwerte=VQ.preisspalten(preise[0], preise[1]), prognose=lesung.get("prognose"),
                     prognose_nur_anzeige=bool(lesung.get("nur_anzeige")), zone=lesung.get("zone") or "UTC")


def _frueher(fc_zeit: Any, eigen_kwh: Any, eigen_zeit: Any) -> bool:
    """Gilt bei der Uebergabe FOXcores Morgenprognose eines Tages statt FOXhomes? Ja, wenn FOXhome keine hat oder FOXcore sie frueher
    festhielt: der erste Wert ab 06:00 gewinnt (verlauf_ablage.record_forecast_morning)."""
    if eigen_kwh is None:
        return True
    a, b = _zeit(fc_zeit), _zeit(eigen_zeit)
    return a is not None and b is not None and a < b


def auto_eigen(lesen: Callable[[str], Any], zaehler_box: Optional[str]) -> Dict[str, Any]:
    """S5: FOXevvcs Zusammenfassung im echten Betrieb, selbst zusammengesetzt (Kopf: AUTO_ZAEHLER_BOX). lesen(entity_id) gibt HAs Zustand
    oder None. Der Zaehler der Box in kWh (Wh umgerechnet); eine andere Einheit oder kein Wert: None, wie FOXevvc ohne Zaehler. Die
    Grenze ist das max von FOXhomes Schieber; ohne ihn None (der Kern nimmt dann die Decke der Box, auto_rueckfall_w)."""
    zaehler = None
    z = lesen(zaehler_box) if zaehler_box else None  # Stufe 4c, dritter Teil: der Zaehler der Box im Haushalt (ohne Wallbox keiner)
    if z is not None:
        wert = K.zahl(z.state)
        einheit = (getattr(z, "attributes", None) or {}).get("unit_of_measurement")
        if wert is not None and einheit in ("kWh", "Wh"):
            zaehler = wert / 1000.0 if einheit == "Wh" else wert
    n = lesen(AUTO_LADELEISTUNG)
    grenze = K.zahl((getattr(n, "attributes", None) or {}).get("max")) if n is not None else None
    return {"vehicle_mode": "real", "max_charging_power_w": grenze, "total_charged_kwh": zaehler, "total_delivered_kwh": None,
            "total_grid_charged_kwh": None, "total_storage_charged_kwh": None}


def _starttag(tag: str, beginn: datetime, zone: Any) -> bool:
    """Begann FOXhomes Datei (`beginn`, ihre erste Viertelstunde) erst nach Mitternacht dieses Tages, Ortszeit? Dann summierte FOXhome
    nur einen Teil des Tages (Starttag). Bis Stufe 2d, Schritt 8 auch fuer die Morgenprognose im Vergleich."""
    try:
        d = datetime.fromisoformat(tag).date()
    except ValueError:
        return False
    mitternacht = datetime(d.year, d.month, d.day, tzinfo=K.zone_von(zone))
    return mitternacht.astimezone(timezone.utc) < beginn


# ----------------------------------------------------------------------------------------------------------------------
# FOXhomes Datei und die Uebergabe aus FOXcores (im Executor)
# ----------------------------------------------------------------------------------------------------------------------
class EigeneDatei:
    """FOXhomes Datei des Verlaufs: die Ablage des Kerns (verlauf_ablage, FOXcores Form), der Merker der Uebernahme und die Uebergabe
    aus FOXcores Datei (bis Stufe 2d, Schritt 8 dazu, was der Vergleich las und angleichen musste: Zeiger, Zeile, Prognose je Tag)."""

    def __init__(self, pfad: str) -> None:
        self.pfad = pfad
        self.ablage = VA.FoxcoreHistoryStore(pfad)

    def _verbinden(self) -> sqlite3.Connection:
        con = self.ablage._connect()  # legt Datei und Tabellen an wie FOXcore
        return con

    def beginn(self) -> Optional[datetime]:
        """Die erste Viertelstunde der Datei: seit wann FOXhome mitschreibt."""
        con = self._verbinden()
        try:
            r = con.execute("SELECT MIN(slot_start_utc) FROM energy_price_history").fetchone()
            return _zeit(r[0]) if r and r[0] else None
        finally:
            con.close()

    # ---- Uebernahme ---------------------------------------------------------------------------------------------------
    def merker(self) -> Dict[str, Any]:
        """Der Merker der Uebernahme: {"modus": ..., "uebergabe": {...}, ...}; leer, solange keiner gesetzt ist."""
        con = self._verbinden()
        try:
            con.execute(f"CREATE TABLE IF NOT EXISTS {MERKER} (schluessel TEXT PRIMARY KEY, wert TEXT)")
            return {str(r[0]): json.loads(r[1]) for r in con.execute(f"SELECT schluessel, wert FROM {MERKER}")}
        finally:
            con.close()

    def merker_setzen(self, **werte: Any) -> None:
        con = self._verbinden()
        try:
            con.execute(f"CREATE TABLE IF NOT EXISTS {MERKER} (schluessel TEXT PRIMARY KEY, wert TEXT)")
            con.executemany(f"INSERT INTO {MERKER}(schluessel, wert) VALUES (?, ?) "
                            "ON CONFLICT(schluessel) DO UPDATE SET wert = excluded.wert",
                            [(k, json.dumps(v, sort_keys=True)) for k, v in werte.items()])
            con.commit()
        finally:
            con.close()

    def uebergabe(self, fc_pfad: str, zone: Any) -> Dict[str, Any]:
        """Beim ersten :03 nach dem Start, solange der Merker nicht "uebernommen" sagt (im Executor; bis Stufe 2d, Schritt 8 beim
        Wechsel vom Schatten zur Uebernahme): was FOXcores Datei hat und FOXhomes nicht. FOXcores Datei nur lesend.

        - Viertelstunden: jede Zeile, die hier fehlt, mit allen Spalten, die beide Tabellen haben. Einfuegen, nie ueberschreiben.
          FOXcores Boersenpreis kommt mit: FOXhome misst ihn nicht (H03), die Spalte steht fuer genau diesen Bestand bereit.
        - Tage: jeder Tag, der hier fehlt. Hat FOXhome den Tag schon, gilt die fruehere Morgenprognose (der erste Wert ab 06:00 gewinnt).
          Den Istwert nimmt FOXhome von FOXcore, wenn es selbst keinen hat oder seine Datei erst nach Mitternacht dieses Tages begann:
          Dann summierte FOXhome nur einen Teil des Tages (Starttag).
        - Zeiger: FOXcores, wo er neuer ist oder hier fehlt; keiner wird geloescht. Ist FOXcores Zeiger neuer, rechnet die erste eigene
          Viertelstunde von dort (bis Stufe 2d, Schritt 8 etwa, wenn der Wechsel zwischen FOXcores Takt um :10 und dem Vergleich um :25
          kam: dann trug FOXcores Zeiger die Viertelstunde, deren Zeile hier fehlte).

        Das Nachtragen zaehlt nie doppelt: Ein Zeiger, der aelter als 20 min ist, bucht keinen Sprung (H6, kern/verlauf.zeiger_veraltet).
        Eine Luecke im eigenen Verlauf steckt also nie in der naechsten eigenen Zeile. Zweimal gerufen aendert sich nichts mehr.
        """
        if not os.path.exists(fc_pfad):
            return {"foxcore": False, "zeilen": 0, "tage": 0, "morgen": 0, "ist": 0, "zeiger": 0}
        beginn_vorher = self.beginn()
        fc = sqlite3.connect(f"file:{fc_pfad}?mode=ro", uri=True, timeout=2.0)
        try:
            fc.row_factory = sqlite3.Row
            tabellen = {str(r[0]) for r in fc.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            fc_spalten = [str(r["name"]) for r in fc.execute("PRAGMA table_info(energy_price_history)")]
            fc_zeilen = fc.execute("SELECT * FROM energy_price_history").fetchall() if "energy_price_history" in tabellen else []
            fc_tage = ({str(r["date"]): {k: r[k] for k in r.keys()} for r in fc.execute("SELECT * FROM solar_forecast_daily")}
                       if "solar_forecast_daily" in tabellen else {})
            fc_zeiger = ({str(r[0]): (r[1], r[2]) for r in fc.execute("SELECT entity_id, last_value_kwh, last_seen_utc FROM meter_cursor")}
                         if "meter_cursor" in tabellen else {})
        finally:
            fc.close()
        con = self._verbinden()
        try:
            eigene_spalten = {str(r["name"]) for r in con.execute("PRAGMA table_info(energy_price_history)")}
            spalten = [s for s in fc_spalten if s in eigene_spalten]
            zeilen = 0
            if "slot_start_utc" in spalten and fc_zeilen:
                namen = ", ".join('"%s"' % s.replace('"', '""') for s in spalten)
                vorher = con.total_changes
                con.executemany(f"INSERT OR IGNORE INTO energy_price_history({namen}) VALUES ({', '.join('?' * len(spalten))})",
                                [tuple(r[s] for s in spalten) for r in fc_zeilen])
                zeilen = con.total_changes - vorher
            eigene_tage = {str(r["date"]): {k: r[k] for k in r.keys()} for r in con.execute("SELECT * FROM solar_forecast_daily")}
            tage = morgen = ist = 0
            for tag, f in sorted(fc_tage.items()):
                u = eigene_tage.get(tag)
                if u is None:
                    con.execute("INSERT INTO solar_forecast_daily(date, forecast_kwh, forecast_at_utc, actual_kwh, actual_at_utc) "
                                "VALUES (?, ?, ?, ?, ?)",
                                (tag, f.get("forecast_kwh"), f.get("forecast_at_utc"), f.get("actual_kwh"), f.get("actual_at_utc")))
                    tage += 1
                    continue
                if f.get("forecast_kwh") is not None and _frueher(f.get("forecast_at_utc"), u.get("forecast_kwh"), u.get("forecast_at_utc")):
                    con.execute("UPDATE solar_forecast_daily SET forecast_kwh = ?, forecast_at_utc = ? WHERE date = ?",
                                (f.get("forecast_kwh"), f.get("forecast_at_utc"), tag))
                    morgen += 1
                ist_fc = (f.get("actual_kwh"), f.get("actual_at_utc"))
                if (ist_fc[0] is not None and ist_fc != (u.get("actual_kwh"), u.get("actual_at_utc"))
                        and (u.get("actual_kwh") is None
                             or (beginn_vorher is not None and _starttag(tag, beginn_vorher, zone)))):
                    con.execute("UPDATE solar_forecast_daily SET actual_kwh = ?, actual_at_utc = ? WHERE date = ?", (*ist_fc, tag))
                    ist += 1
            eigene_zeiger = {str(r[0]): (r[1], r[2]) for r in
                             con.execute("SELECT entity_id, last_value_kwh, last_seen_utc FROM meter_cursor")}
            neu = []
            for schluessel, (wert, gesehen) in sorted(fc_zeiger.items()):
                eigen = eigene_zeiger.get(schluessel)
                t_fc = _zeit(gesehen)
                t_eigen = None if eigen is None else _zeit(eigen[1])
                if eigen is None or (t_fc is not None and (t_eigen is None or t_fc > t_eigen)):
                    neu.append((schluessel, wert, gesehen))
            if neu:
                con.executemany("INSERT INTO meter_cursor(entity_id, last_value_kwh, last_seen_utc) VALUES (?, ?, ?) "
                                "ON CONFLICT(entity_id) DO UPDATE SET last_value_kwh = excluded.last_value_kwh, "
                                "last_seen_utc = excluded.last_seen_utc", neu)
            con.commit()
        finally:
            con.close()
        return {"foxcore": True, "zeilen": zeilen, "tage": tage, "morgen": morgen, "ist": ist, "zeiger": len(neu),
                "beginn_vorher": _iso(beginn_vorher)}


# ----------------------------------------------------------------------------------------------------------------------
# Der Verlauf in HA
# ----------------------------------------------------------------------------------------------------------------------
class VerlaufSchatten:
    """FOXhomes eigener Energieverlauf (Kopf der Datei). Schreibt nur in die eigene Datei; liest FOXcores Datei (die Uebergabe) und
    FOXevvc nur. Den Namen behaelt sie aus der Zeit des Schattens (bis Stufe 2d, Schritt 8 schaltete der Parameter uebernommen zwischen
    dem Vergleich und diesem Weg): die HA-Proben ersetzen sie beim Namen.

    prognose_quelle: wer die Prognose liefert (ein Aufruf ohne Argumente, der ein Objekt mit last_forecast und nur_anzeige gibt wie FOXcores
    solar_forecast); ohne sie keine. eigenes_auto: die Zusammenfassung des Autos selbst (auto_eigen) statt FOXevvcs.
    """

    def __init__(self, hass: HomeAssistant, uhr: Callable[[], float] = time.time,
                 prognose_quelle: Optional[Callable[[], Any]] = None, eigenes_auto: bool = False,
                 haushalt: Optional[E.Haushalt] = None) -> None:
        self.hass = hass
        # Stufe 4c, dritter Teil: was er im Haushalt liest (ohne Angabe der Bestand): die zwei Preise und den Zaehler der Box
        h = bestand.oder(haushalt)
        self._preise = VQ.preise(h)
        self._zaehler_box: Optional[str] = E.daten(h, E.WALLBOX).get(E.BOX_ZAEHLER)
        self._uhr = uhr
        self._prognose_quelle = prognose_quelle
        # S5: die Zusammenfassung des Autos selbst (auto_eigen) statt aus FOXevvc; bis Stufe 2d, Schritt 8 je Lesung mit FOXevvcs
        # verglichen, solange FOXcore lief (gleich, abweichend, je Feld; ohne FOXcore gezaehlt)
        self.eigenes_auto = bool(eigenes_auto)
        self.eigene = {"takte": 0, "ausnahmen": 0, "ausgelassen": 0}  # die eigenen Takte um :10
        self.uebergabe: Optional[Dict[str, Any]] = None  # die Uebergabe mit ihren Zahlen (auch eine fruehere, aus dem Merker)
        self._merker_offen = True  # beim ersten :03 den Merker der Uebernahme lesen und je nach Modus setzen
        self._sperre = asyncio.Lock()  # :03 und :10 nacheinander, nie zugleich
        self.fc_pfad = hass.config.path(*FC_DATEI)
        self.eigen = EigeneDatei(hass.config.path(*EIGENE_DATEI))
        self.bereit = False
        self.gruppen: Dict[str, List[str]] = {}
        self._lesung: Dict[str, Dict[str, Any]] = {}  # die Lesung von :10 bis zum eigenen Takt derselben Viertelstunde
        self._laeuft = False
        self.meldungen: Dict[str, int] = {}
        self.rechenfehler = 0
        self.fehler: Optional[str] = None
        self.letzte: deque = deque(maxlen=LETZTE)
        self.letzter_takt: Optional[Dict[str, Any]] = None

    # ------------------------------------------------------------------------------------------------------------------
    def anmelden(self) -> List[Callable[[], None]]:
        return [async_track_utc_time_change(self.hass, self._zeit, minute=MINUTEN, second=(VOR_S, LESEN_S), local=True)]

    # ------------------------------------------------------------------------------------------------------------------
    @callback
    def _zeit(self, jetzt: datetime) -> None:
        # Der Schritt haengt an der geplanten Sekunde, nicht an der echten: HA ruft mit der echten Zeit, und kommt der Rueckruf eine
        # Sekunde spaet, fehlte sonst der Schritt (04.12.2026: die Lesung um 02:30:10 und 05:30:10, zeitgeber.py)
        plan = geplant(jetzt, (VOR_S, LESEN_S))
        slot = K.slot_anfang(plan)
        if plan.second == LESEN_S:
            self._selbst_lesen(slot)
            self._eigenen_takt_starten(slot, jetzt)
        elif plan.second == VOR_S:
            self.hass.async_create_task(self._schritt(slot), name="foxhome_verlauf_vorbereiten")

    async def _schritt(self, slot: datetime) -> None:
        """:03, nie zwei zugleich."""
        if self._laeuft:
            return
        self._laeuft = True
        try:
            await self._vorbereiten(slot)
        except Exception as err:  # noqa: BLE001 - :03 darf HA nicht stoeren (Fehler der Uebergabe faengt _vorbereiten selbst)
            self.rechenfehler += 1
            self.fehler = f"{type(err).__name__}: {err}"
            _LOGGER.warning("FOXhome: Verlauf um :03: %s", self.fehler)
        finally:
            self._laeuft = False

    async def _vorbereiten(self, slot: datetime) -> None:
        """:03 - .storage/energy lesen. Beim ersten Mal einmal die Uebergabe, danach steht der Merker auf "uebernommen" (bis Stufe 2d,
        Schritt 8 hiess dies _vorbereiten_uebernommen; der Schatten glich hier die Zeiger an). Schlaegt sie fehl, laeuft sie beim
        naechsten :03 noch einmal; die eigenen Takte halten nicht an."""
        merker_offen = self._merker_offen
        zone = str(getattr(self.hass.config, "time_zone", None) or "UTC")
        um = _iso(datetime.fromtimestamp(self._uhr(), timezone.utc))

        def arbeit():
            roh = VQ.energie_lesen(self.hass.config.path(*VQ.ENERGIE_DATEI))
            uebergabe = fehler = None
            if merker_offen:
                merker = self.eigen.merker()
                if merker.get("modus") == MODUS_UEBERNOMMEN:
                    uebergabe = merker.get("uebergabe")
                else:
                    try:
                        uebergabe = {"um": um, **self.eigen.uebergabe(self.fc_pfad, zone)}
                        self.eigen.merker_setzen(modus=MODUS_UEBERNOMMEN, uebergabe=uebergabe)
                    except Exception as err:  # noqa: BLE001 - als Fehler melden und beim naechsten :03 noch einmal
                        uebergabe, fehler = None, f"{type(err).__name__}: {err}"
            return K.gruppen_aus_energie(roh), uebergabe, fehler

        async with self._sperre:
            gruppen, uebergabe, fehler = await self.hass.async_add_executor_job(arbeit)
        self.gruppen = gruppen
        self.bereit = True
        if fehler is not None:
            self.rechenfehler += 1
            self.fehler = f"Uebergabe: {fehler}"
            _LOGGER.warning("FOXhome: Uebergabe des Verlaufs: %s", fehler)
            return
        if merker_offen:
            self._merker_offen = False
            self.uebergabe = uebergabe
        self.fehler = None  # ein frueherer Fehler (um :03 oder im eigenen Takt) ist vorbei

    @callback
    def _eigenen_takt_starten(self, slot: datetime, jetzt: datetime) -> None:
        """:10 - die eben gelesene Viertelstunde an den Kern. Ohne Lesung (vor dem ersten :03, gerade gestartet) kennt FOXhome die
        Zaehler noch nicht: ausgelassen, wie FOXcores erster Takt nach einem Neustart nur die Zeiger setzt."""
        lesung = self._lesung.pop(_iso(slot), None)
        if lesung is None:
            self.eigene["ausgelassen"] += 1
            return
        self.hass.async_create_task(self._eigener_takt(slot, jetzt.astimezone(timezone.utc), lesung), name="foxhome_verlauf")

    async def _eigener_takt(self, slot: datetime, jetzt: datetime, lesung: Mapping[str, Any]) -> None:
        """Der eigene Takt: der Kern rechnet die Viertelstunde aus der eigenen Lesung und schreibt in FOXhomes Datei (im Executor)."""
        eingang = eingang_selbst(slot, jetzt, {g: list(v) for g, v in self.gruppen.items()}, lesung)
        erg = K.Ergebnis()

        def arbeit():
            try:
                K.takt(self.eigen.ablage, eingang, erg=erg)
            except Exception as err:  # noqa: BLE001 - wie FOXcore: der Takt meldet und uebergeht (history_collector._async_collect)
                return f"{type(err).__name__}: {err}"
            return None

        try:
            async with self._sperre:
                ausnahme = await self.hass.async_add_executor_job(arbeit)
        except Exception as err:  # noqa: BLE001 - der Verlauf darf HA nicht stoeren
            self.rechenfehler += 1
            self.fehler = f"{type(err).__name__}: {err}"
            _LOGGER.warning("FOXhome: Verlauf: %s", self.fehler)
            return
        self.eigene["takte"] += 1
        eintrag = {"slot": _iso(slot), "art": "eigen", "um": self._uhr()}
        if ausnahme is not None:
            self.eigene["ausnahmen"] += 1
            self.letzte.append({**eintrag, "ausnahme": ausnahme})
        for m in erg.meldungen:
            self.meldungen[m[1]] = self.meldungen.get(m[1], 0) + 1
        self.letzter_takt = {**eintrag, "ergebnis": "ausnahme" if ausnahme is not None else "geschrieben"}

    @callback
    def _selbst_lesen(self, slot: datetime) -> None:
        """:10 - was FOXcore in diesem Augenblick las, selbst gelesen (Kopien; FOXevvc bleibt unberuehrt). Die Prognose kommt aus
        prognose_quelle, wenn der Aufrufer eine nennt (bis Stufe 2d, Schritt 8 sonst FOXsuns aus FOXcore)."""
        if not self.gruppen:
            return
        zustaende = {}
        for gruppe in K.GRUPPEN:
            for eid in self.gruppen.get(gruppe) or ():
                z = self.hass.states.get(eid)
                zustaende[eid] = None if z is None else z.state
        evvc, prognose_quelle = self._fc_objekte(), None
        if self._prognose_quelle is not None:
            try:
                prognose_quelle = self._prognose_quelle()
            except Exception:  # noqa: BLE001 - ohne Prognose bucht der Kern die Morgenprognose einen Takt spaeter
                _LOGGER.debug("FOXhome: Verlauf: die Prognose-Quelle antwortet nicht", exc_info=True)
                prognose_quelle = None
        summe = getattr(evvc, "last_summary", None) if evvc is not None else None
        auto = None
        if evvc is not None:
            summe = summe or {}
            auto = {k: summe.get(k) for k in AUTO_FELDER}
        if self.eigenes_auto:
            auto = auto_eigen(self.hass.states.get, self._zaehler_box)
        prognose = copy.deepcopy(getattr(prognose_quelle, "last_forecast", None)) if prognose_quelle is not None else None
        preise = []
        for eid in self._preise:
            z = self.hass.states.get(eid) if eid else None
            preise.append(None if z is None else z.state)
        self._lesung[_iso(slot)] = {"zustaende": zustaende, "auto": auto, "prognose": prognose,
                                    "nur_anzeige": bool(getattr(prognose_quelle, K.NUR_ANZEIGE, False)),
                                    "preise": tuple(preise), "zone": str(getattr(self.hass.config, "time_zone", None) or "UTC")}

    def _fc_objekte(self) -> Any:
        """FOXevvc (seine Zusammenfassung) aus FOXcores hass.data, nur gelesen (wie history_collector es bekommt: native_evvc); bis
        Stufe 2d, Schritt 8 dazu FOXsuns echte Prognose (native_forecast) fuer einen Aufrufer ohne prognose_quelle."""
        evvc = None
        for wert in ((getattr(self.hass, "data", None) or {}).get(FOXCORE) or {}).values():
            if not isinstance(wert, dict):
                continue
            koordinator = (wert.get("coordinators") or {}).get("evvc")
            evvc = evvc or getattr(getattr(koordinator, "_update_method", None), "__self__", None)
        return evvc
