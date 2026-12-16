"""Ein Szenario durch den Kern des Fahrtenbuchs (kern/fahrtenbuch.py), so wie HA es erlebt: Quellen fuehren, die Vorlage Zuendung
rechnen, Fragen beantworten (die Spur aus den eigenen Zeilen wie im Recorder, OpenStreetMap aus `geo`), Neustarts. Geteilt von
tests/test_fahrtenbuch.py und werkzeuge/fahrtenbuch_gegenprobe.py (dort laeuft dasselbe Szenario durch HAs eigene Maschine).

Ein Szenario ist JSON:
  {"name", "start": Zeit des ersten Starts, "ende": Zeit,
   "zustaende": {entity_id: [Zustand, Attribute]}   (stehen vor dem Start da),
   "merk": {Merkzettel-Rolle: Text}, "zahlen": {"breite": Text, "laenge": Text},
   "aus": [ausgeschaltete Automationen],
   "schritte": [[Zeit, "zustand", entity_id, Zustand, Attribute], [Zeit, "ereignis", Typ, Daten], [Zeit, "neustart", {aenderungen}],
                [Zeit, "automation", Automation, an]]}
Ein Neustart: um Zeit hoert HA auf (alle Laeufe enden), die Quellen sind weg; NEU_DA spaeter melden sie sich neu (ohne Ausloeser,
die Automationen hoeren noch nicht; mit den Aenderungen, die waehrend des Neustarts kamen), NEU_START spaeter haengen sich die
Automationen an (EVENT_HOMEASSISTANT_STARTED).
Das Protokoll (wie bei HA): "aufrufe" [[Zeit, Art, Ziel, Daten]] ohne die Fragen, "merk" [[Zeit, Rolle, Wert]] (Wechsel der Helfer),
"zuendung" [[Zeit, Zustand]] (Vorlage), "starts" [Zeiten].
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from dataclasses import replace
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pfad  # noqa: E402

F = _pfad.kern_modul("fahrtenbuch")

ENTITAETEN = {
    "device_tracker.muster20_tracker": "tracker",
    "binary_sensor.muster20_tracker_bewegung": "bewegung",
    "sensor.muster20_tracker_geschwindigkeit": "tempo",
    "binary_sensor.muster20_tracker_zundung": "zuendung",
    "device_tracker.muster26": "iphone",
    "sensor.iphone_von_muster26_geocoded_location": "adresse",
    "sensor.muster20_car_battery": "app",
    "sensor.muster20_ladestand_geschatzt": "schaetzung",
    "input_datetime.muster20_ladestand_zeit": "anker_zeit",
    "input_number.muster20_ladestand_anker": "anker",
    "input_number.muster20_anzeige_versatz": "anzeige_versatz",
    "input_number.muster20_akku_netto": "akku",
    "input_number.muster20_tracker_km_versatz": "km_versatz",
    "sensor.probe_charger_energy_active_import_register": "zaehler",
    "sensor.probe_mein_datenpaket_kilometerstand": "eu_km",
}
ZUENDUNG_ID = "binary_sensor.muster20_tracker_zundung"
TRACKER_ID = "device_tracker.muster20_tracker"
# Was die Skripte aus dem Recorder lesen (Zeilen)
SPUR_TEILEN = {"tracker": TRACKER_ID, "schaetzung": "sensor.muster20_ladestand_geschatzt"}
SPUR_STANDZEIT = {"zuendung": ZUENDUNG_ID, "bewegung": "binary_sensor.muster20_tracker_bewegung",
                  "box": "sensor.probe_charger_power_active_import", "ladeart": "sensor.muster20_ladeart",
                  "schaetzung": "sensor.muster20_ladestand_geschatzt", "anker_zeit": "input_datetime.muster20_ladestand_zeit"}
ZEILEN_FUER = set(SPUR_TEILEN.values()) | set(SPUR_STANDZEIT.values())
MERK = {"input_text.muster20_fahrt_laufend_intern": "laufend", "input_text.muster20_fahrt_wartet_auf_km_intern": "wartet",
        "input_text.muster20_fahrt_wartet_auf_km_2_intern": "wartet2", "input_text.muster20_parkplatz_intern": "parkplatz",
        "input_text.muster20_app_wach_seit_intern": "app_wach", "input_text.muster20_standzeit_intern": "standzeit"}
ZAHLEN = {"input_number.muster20_parkplatz_breite": "breite", "input_number.muster20_parkplatz_laenge": "laenge"}
EREIGNISSE = {"muster20_carplay_verbunden": F.VERBUNDEN, "muster20_carplay_getrennt": F.GETRENNT,
              "muster20_fahrtenbuch_ende_nachtragen": F.ENDE_NACHTRAGEN, "muster20_fahrtenbuch_km_nachtragen": F.KM_NACHTRAGEN,
              "muster20_fahrtenbuch_start_ladestand_nachtragen": F.START_LADESTAND, "muster20_fahrtenbuch_eintrag": F.EINTRAG_EREIGNIS}
EREIGNIS_NAME = {v: k for k, v in EREIGNISSE.items()}
NAMEN = F.Namen(meldung_titel="Fahrtenbuch", meldung_id="muster20_fahrtenbuch_ohne_ende")
AUTOMATIONEN = {  # Entitaet in HA -> Automation im Kern
    "automation.muster20_fahrtenbuch_fahrt_beginnt_carplay": F.BEGINNT_CARPLAY, "automation.muster20_fahrtenbuch_fahrt_endet_carplay": F.ENDET_CARPLAY,
    "automation.muster20_fahrtenbuch_km_stand_zuordnen": F.KM_ZUORDNEN, "automation.muster20_fahrtenbuch_liegengebliebenes_nachts_abschliessen": F.NACHTS,
    "automation.muster20_fahrtenbuch_eintrag_schreiben": F.EINTRAG, "automation.muster20_fahrtenbuch_fahrt_endet_ohne_carplay_signal": F.OHNE_SIGNAL,
    "automation.muster20_fahrtenbuch_fahrt_beginnt_ohne_bluetooth_signal": F.OHNE_BT,
    "automation.muster20_fahrtenbuch_ladestand_am_beginn_nachscharfen": F.NACHSCHAERFEN,
    "automation.muster20_fahrtenbuch_fahrt_beginnt_zundung": F.BEGINNT_ZUENDUNG, "automation.muster20_fahrtenbuch_fahrt_endet_zundung": F.ENDET_ZUENDUNG,
    "automation.muster20_fahrtenbuch_standzeit_buchen": F.STANDZEIT}
AUTOMATION_ID = {v: k for k, v in AUTOMATIONEN.items()}

LATENZ_OSM = 0.7  # s bis zur Antwort von Nominatim
LATENZ_SPUR = 0.05  # s fuer das Lesen des Recorders
NEU_DA = 0.5  # s nach dem Stopp: die Quellen melden sich neu
NEU_START = 1.0  # s nach dem Stopp: die Automationen haengen sich an


# --------------------------------------------------------------------------------------------------------------
# OpenStreetMap im Pruefstand: eine feste Antwort je Position (auf 4 Stellen), fuer HA und Kern gleich
# --------------------------------------------------------------------------------------------------------------
def geo(lat: float, lon: float) -> Dict[str, Any]:
    """Antwort von Nominatim fuer die gerundete Position, oder {"fehler": Typ} (Netz, Zeitueberschreitung)."""
    h = int(hashlib.sha256(f"{lat:.4f},{lon:.4f}".encode()).hexdigest()[:8], 16)
    art = h % 20
    nr = str(h % 47 + 1)
    if art < 12:
        a = {"road": f"Lindenweg {h % 89}", "house_number": nr, ("town", "city", "village")[h % 3]: f"Neustadt {h % 7}"}
        if art == 3:
            a.pop("house_number")
        if art == 4:
            a = {"pedestrian": "Marktplatz", "suburb": "Altstadt"}
        return {"address": a, "display_name": f"{nr}, Lindenweg, Neustadt"}
    if art == 12:
        return {"address": {"footway": "Uferpfad am langen Wasser mit Blick über die Wiesen", "house_number": nr,
                            "municipality": "Großgemeinde Süd-Überland an der Weißach"}, "display_name": "lang"}
    if art == 13:
        return {"address": {}, "display_name": "Nur eine Anzeige, Irgendwo"}
    if art == 14:
        return {"address": {}, "display_name": ""}
    if art == 15:
        return {"fehler": "TimeoutError"}
    if art == 16:
        return {"fehler": "HTTPError"}
    if art == 17:
        return {"address": {"industrial": "Gewerbegebiet Nord", "village": "Neustadt 1"}, "display_name": "x"}
    return {"address": {"road": "Hauptstraße", "house_number": nr, "suburb": "Mitte"}, "display_name": "y"}


# --------------------------------------------------------------------------------------------------------------
# Zustaende wie in HA
# --------------------------------------------------------------------------------------------------------------
def _stand_neu(alt: Optional[F.Stand], zustand: str, attr: Dict[str, Any], t: float, neu_da: bool = False):
    """Wie hass.states.async_set: (neuer Stand, Wechsel?). Gleicher Zustand und gleiche Attribute: nur gemeldet."""
    if alt is not None and not neu_da and alt.zustand == zustand and alt.attr == attr:
        return replace(alt, gemeldet=t), False
    geaendert = t if (alt is None or neu_da or alt.zustand != zustand) else alt.geaendert
    return F.Stand(zustand, dict(attr), geaendert, t, t), True


class Lauf:
    def __init__(self, szenario: Dict[str, Any], antworter=None):
        self.s = szenario
        self.antworter = antworter  # (Aufruf, Daten) -> (Zeit, Antwort) oder None: dann wie im Pruefstand
        self.vorlage_selbst = szenario.get("vorlage_selbst", True)
        self.km_faktor = szenario.get("km_faktor")  # seit 16.12.2026: der Faktor der Strecke (fahrtenbuch_eigen), sonst keiner
        self.st: Dict[str, F.Stand] = {}  # entity_id -> Stand
        self.zeilen: Dict[str, List[list]] = {e: [] for e in ZEILEN_FUER}
        self.z = F.Zustand(**{**{k: v for k, v in szenario.get("merk", {}).items()},
                              **{k: v for k, v in szenario.get("zahlen", {}).items()}}, aus=tuple(szenario.get("aus", ())))
        self.aufrufe: List[list] = []
        self.merk: List[list] = []
        self.zuendung: List[list] = []
        self.starts: List[float] = []
        self.spur: List[str] = []
        self.antworten: List[Tuple[float, int, Dict[str, Any]]] = []
        self.jetzt = szenario["start"]

    # ---- Quellen
    def quellen(self, t: float) -> F.Quellen:
        k = {ENTITAETEN[e]: s for e, s in self.st.items() if e in ENTITAETEN}
        return F.Quellen(jetzt=t, namen=NAMEN, km_faktor=self.km_faktor, **k)

    def _zeile(self, eid: str, stand: F.Stand) -> None:
        if eid in self.zeilen:
            self.zeilen[eid].append([stand.aktualisiert, stand.zustand, dict(stand.attr)])

    def _setzen(self, eid: str, zustand: str, attr: Dict[str, Any], t: float, neu_da: bool = False):
        alt = self.st.get(eid)
        neu, gewechselt = _stand_neu(alt, zustand, attr, t, neu_da)
        self.st[eid] = neu
        if gewechselt:
            self._zeile(eid, neu)
        return alt, neu, gewechselt

    def _vorlage(self, t: float, neu_da: bool = False) -> Optional[Tuple]:
        """Die Vorlage Zuendung folgt dem Tracker im selben Augenblick (HA stellt ihren Wechsel hinten an)."""
        z = F.vorlage_zuendung(self.st.get(TRACKER_ID))
        alt = self.st.get(ZUENDUNG_ID)
        if alt is not None and alt.zustand == z and not neu_da:
            return None
        a, n, _ = self._setzen(ZUENDUNG_ID, z, {"device_class": "power"}, t, neu_da)
        self.zuendung.append([t, z])
        return a, n

    # ---- Kern
    def _schritt(self, e: F.Ereignis, t: float) -> None:
        q = self.quellen(t)
        vorher = self.z
        erg = F.schritt(self.z, q, e)
        self.z = erg.zustand
        self.spur.extend(erg.spur)
        stand = {r: getattr(vorher, r) for r in ("laufend", "wartet", "wartet2", "parkplatz", "app_wach", "standzeit", "breite", "laenge")}
        for a in erg.aufrufe:
            d = a.inhalt
            if a.art == "frage":
                self.antworten.append(self._antwort(a, d))
                continue
            self.aufrufe.append([a.zeit, a.art, a.ziel, d])
            # Wechsel der Helfer wie in HA: ein neuer Wert, der in den Helfer passt
            if a.art == "setzen" and len(d["value"]) <= F.MERK_MAX[a.ziel] and d["value"] != stand[a.ziel]:
                stand[a.ziel] = d["value"]
                self.merk.append([a.zeit, a.ziel, d["value"]])
            elif a.art == "zahl" and str(float(d["value"])) != stand[a.ziel]:
                lo, hi = F.ZAHL_GRENZEN[a.ziel]
                if lo <= float(d["value"]) <= hi:
                    stand[a.ziel] = str(float(d["value"]))
                    self.merk.append([a.zeit, a.ziel, stand[a.ziel]])

    def _antwort(self, a, d) -> Tuple[float, int, Dict[str, Any]]:
        nr = d["nr"]
        if self.antworter is not None:
            r = self.antworter(self, a, d)
            if r is not None:
                return (r[0], nr, r[1])
        if a.ziel == "osm":
            return (a.zeit + LATENZ_OSM + F.SPAET, nr, geo(d["lat"], d["lon"]))
        if a.ziel == "spur_teilen":
            antwort = {"tracker": self._spur(SPUR_TEILEN["tracker"], d["ab_tracker"], a.zeit),
                       "schaetzung": self._spur(SPUR_TEILEN["schaetzung"], d["ab_schaetzung"], a.zeit)}
            return (a.zeit + LATENZ_SPUR + F.SPAET, nr, antwort)
        if a.ziel == "spur_standzeit":
            antwort = {k: self._spur(eid, d["ab"], a.zeit) for k, eid in SPUR_STANDZEIT.items()}
            return (a.zeit + LATENZ_SPUR + F.SPAET, nr, antwort)
        raise ValueError(a.ziel)

    def _spur(self, eid: str, ab: float, bis: float) -> List[list]:
        """Alle Zeilen ab `ab` bis jetzt und die letzte davor (wie der Recorder sie haelt)."""
        z = [x for x in self.zeilen.get(eid, []) if x[0] <= bis]
        vor = [x for x in z if x[0] < ab][-1:]
        return [list(x) for x in vor + [x for x in z if x[0] >= ab]]

    # ---- Ablauf
    def _start_zustaende(self, t: float, zustaende: Dict[str, list]) -> None:
        for eid, v in zustaende.items():
            if len(v) >= 5:  # mit Zeiten (Nachrechnen): last_changed, last_updated, last_reported wie im Recorder
                self.st[eid] = F.Stand(v[0], dict(v[1]), v[2], v[3], v[4])
                self._zeile(eid, self.st[eid])
            else:
                self._setzen(eid, v[0], v[1], t, neu_da=True)
        if self.vorlage_selbst:
            self._vorlage(t, neu_da=True)

    def _faellig(self) -> Optional[float]:
        kandidaten = []
        nt = F.naechster_termin(self.z, self.quellen(self.jetzt))
        if nt is not None:
            kandidaten.append(nt)
        if self.antworten:
            kandidaten.append(min(x[0] for x in self.antworten))
        return min(kandidaten) if kandidaten else None

    def _bis(self, t: float) -> None:
        """Termine und Antworten bis einschliesslich t."""
        while True:
            f = self._faellig()
            if f is None or f > t:
                return
            antwort = min(self.antworten, key=lambda x: (x[0], x[1])) if self.antworten else None
            nt = F.naechster_termin(self.z, self.quellen(self.jetzt))
            if antwort is not None and (nt is None or antwort[0] <= nt):
                self.antworten.remove(antwort)
                self.jetzt = max(self.jetzt, antwort[0])
                self._schritt(F.Ereignis("antwort", frage=antwort[1], daten=antwort[2]), self.jetzt)
            else:
                self.jetzt = max(self.jetzt, nt)
                self._schritt(F.Ereignis("zeit"), self.jetzt)

    def laufen(self) -> Dict[str, Any]:
        s = self.s
        t0 = s["start"]
        self._start_zustaende(t0 - NEU_START + NEU_DA, s.get("zustaende", {}))
        self.jetzt = t0
        self.starts.append(t0)
        self._schritt(F.Ereignis("start"), t0)
        for schritt in sorted(s["schritte"], key=lambda x: x[0]):
            t = schritt[0]
            if t > s["ende"]:
                break  # HA laeuft nur bis zum Ende des Szenarios
            self._bis(t)
            self.jetzt = max(self.jetzt, t)
            if schritt[1] == "zustand":
                eid, zustand, attr = schritt[2], schritt[3], schritt[4]
                alt, neu, gewechselt = self._setzen(eid, zustand, attr, t)
                if eid in ENTITAETEN and gewechselt:
                    self._schritt(F.Ereignis("wechsel", quelle=ENTITAETEN[eid], alt=alt, neu=neu), t)
                elif eid in ENTITAETEN:
                    self._schritt(F.Ereignis("zeit"), t)  # nur gemeldet: die Quellen tragen den neuen Zeitpunkt
                if eid == TRACKER_ID and self.vorlage_selbst:
                    v = self._vorlage(t)
                    if v is not None:
                        self._schritt(F.Ereignis("wechsel", quelle="zuendung", alt=v[0], neu=v[1]), t)
            elif schritt[1] == "ereignis":
                rolle = EREIGNISSE.get(schritt[2])
                if rolle is not None:
                    self._schritt(F.Ereignis("ereignis", quelle=rolle, daten=dict(schritt[3]), gefeuert=t), t)
            elif schritt[1] == "automation":  # eine Automation an oder aus (automation.turn_on/turn_off)
                self._schritt(F.Ereignis("schalten", quelle=schritt[2], daten={"an": bool(schritt[3])}), t)
            elif schritt[1] == "stopp":  # HA haelt an (Nachrechnen: echte Zeiten); die Quellen sind weg
                self._schritt(F.Ereignis("stopp"), t)
                self.antworten = []
                self.st = {}
            elif schritt[1] == "start":  # die Automationen haengen sich an (EVENT_HOMEASSISTANT_STARTED)
                self.starts.append(t)
                self._schritt(F.Ereignis("start"), t)
            elif schritt[1] == "neustart":
                self._schritt(F.Ereignis("stopp"), t)
                self.antworten = []
                zustaende = {eid: [st.zustand, st.attr] for eid, st in self.st.items() if eid != ZUENDUNG_ID}
                if len(schritt) > 2:  # was sich waehrend des Neustarts geaendert hat (ohne Ausloeser)
                    zustaende.update({eid: list(v) for eid, v in schritt[2].items()})
                self.st = {}
                self._start_zustaende(t + NEU_DA, zustaende)
                self.jetzt = t + NEU_START
                self.starts.append(self.jetzt)
                self._schritt(F.Ereignis("start"), self.jetzt)
        self._bis(s["ende"])
        return {"aufrufe": self.aufrufe, "merk": self.merk, "zuendung": self.zuendung, "starts": self.starts}


def lauf(szenario: Dict[str, Any]) -> Dict[str, Any]:
    return Lauf(szenario).laufen()


# --------------------------------------------------------------------------------------------------------------
# Vergleich mit HA
# --------------------------------------------------------------------------------------------------------------
TOLERANZ_S = 0.01


def _norm(x: Any) -> Any:
    """Werte vergleichbar machen: Zahlen als float, Text, Listen und Woerterbuecher rekursiv."""
    if isinstance(x, bool) or x is None:
        return x
    if isinstance(x, (int, float)):
        return float(x)
    if isinstance(x, dict):
        return {k: _norm(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_norm(v) for v in x]
    return x


def vergleichen(kern: Dict[str, Any], ha: Dict[str, Any]) -> List[str]:
    """Abweichungen zwischen dem Protokoll des Kerns und dem von HA: Aufrufe je Ziel in ihrer Reihenfolge (Zeit auf 10 ms, Inhalt
    genau), die Wechsel der Helfer, die Starts."""
    aus: List[str] = []

    def gruppe(liste, schluessel):
        g: Dict[Any, List] = {}
        for x in liste:
            g.setdefault(schluessel(x), []).append(x)
        return g

    ka = gruppe(kern["aufrufe"], lambda x: (x[1], x[2]))
    ha_a = gruppe(ha["aufrufe"], lambda x: (x[1], x[2]))
    for k in sorted(set(ka) | set(ha_a), key=str):
        a, b = ka.get(k, []), ha_a.get(k, [])
        for i in range(max(len(a), len(b))):
            x = a[i] if i < len(a) else None
            y = b[i] if i < len(b) else None
            if x is None or y is None:
                aus.append(f"{k}: Nr. {i + 1} nur bei {'HA' if x is None else 'Kern'}: {(y or x)[0]:.3f} {json.dumps((y or x)[3], ensure_ascii=False)[:300]}")
                continue
            if abs(x[0] - y[0]) > TOLERANZ_S or _norm(x[3]) != _norm(y[3]):
                aus.append(f"{k}: Nr. {i + 1} Kern {x[0]:.3f} {json.dumps(x[3], ensure_ascii=False)[:300]} | HA {y[0]:.3f} "
                           f"{json.dumps(y[3], ensure_ascii=False)[:300]}")
    km = gruppe(kern["merk"], lambda x: x[1])
    hm = gruppe(ha["merk"], lambda x: x[1])
    for k in sorted(set(km) | set(hm)):
        a, b = km.get(k, []), hm.get(k, [])
        for i in range(max(len(a), len(b))):
            x = a[i] if i < len(a) else None
            y = b[i] if i < len(b) else None
            if x is None or y is None or abs(x[0] - y[0]) > TOLERANZ_S or x[2] != y[2]:
                aus.append(f"Helfer {k}: Nr. {i + 1} Kern {x} | HA {y}")
    if [round(t, 2) for t in kern["starts"]] != [round(t, 2) for t in ha["starts"]]:
        aus.append(f"Starts Kern {kern['starts']} | HA {ha['starts']}")
    if [[round(t, 3), z] for t, z in kern.get("zuendung", [])] != [[round(t, 3), z] for t, z in ha.get("zuendung", [])]:
        aus.append(f"Vorlage Zuendung Kern {kern.get('zuendung')} | HA {ha.get('zuendung')}")
    return aus
