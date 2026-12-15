"""Gemeinsamer Treiber fuer Baustein 6a (Energieverlauf): ein Takt FOXhomes aus denselben Eingaben, die FOXcores history_collector
bekommt, und die Form, in der beide Dateien verglichen werden.

Genutzt von tests/test_verlauf.py (gespeicherte Faelle, ohne FOXcore); bis Stufe 2e der Gliederung auch von werkzeuge/
verlauf_nachrechnen.py (in Rente, zuletzt im Commit 3e04fe3). Bis Stufe 2 der
Gliederung (09.12.2026) auch von werkzeuge/verlauf_gegenprobe.py (FOXcores Code daneben); das Werkzeug ist in Rente (zuletzt im
Commit 1267de7).

Ein Takt als dict (so steht er in den Faellen):
  ausloeser   ISO-Zeit, zu der FOXcores Zeitausloeser feuert (hh:00/15/30/45:10 Ortszeit); daraus slot_anfang
  jetzt       ISO-Zeit der Lesung (FOXcore: datetime.now im Executor)
  energie     Inhalt von .storage/energy: ein JSON-Wert, oder {"_datei": "fehlt"} bzw. {"_datei": "text", "text": "..."} fuer eine
              fehlende bzw. kaputte Datei; fehlt der Schluessel, gilt die Datei des Takts davor
  zustaende   Entitaet -> Zustand (Text); fehlt eine Entitaet, gibt es sie nicht
  auto        FOXevvcs last_summary oder null
  preise      [Arbeitspreis, Grundpreis, Boersenpreis] wie gelesen (Boersenpreis nur fuer FOXcore; FOXhome laesst ihn weg)
  prognose    FOXsuns last_forecast oder null; nur_anzeige: die Instanz ist als Anzeige markiert
"""

from __future__ import annotations

import gzip
import hashlib
import importlib
import json
import os
import sqlite3
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pfad  # noqa: E402

V = _pfad.kern_modul("verlauf")
A = importlib.import_module("custom_components.foxhome.verlauf_ablage")
Q = importlib.import_module("custom_components.foxhome.verlauf_quellen")

TABELLEN = (("energy_price_history", "slot_start_utc"), ("meter_cursor", "entity_id"), ("solar_forecast_daily", "date"))
BOERSE = "dynamic_price_ct_kwh"


def wert(x: Any) -> Any:
    """Vergleichsform eines Werts: Zahlen exakt (repr), Texte und None wie sie sind."""
    if isinstance(x, bool):
        return x
    if isinstance(x, float):
        return "f" + repr(x)
    if isinstance(x, (list, tuple)):
        return [wert(y) for y in x]
    return x


def dump(pfad: str, boerse_weg: bool = True) -> Dict[str, List[Dict[str, Any]]]:
    """Alle drei Tabellen in Vergleichsform, nach Schluessel sortiert; ohne die Spalte des Boersenpreises (boerse_weg)."""
    if not os.path.exists(pfad):
        return {t: [] for t, _ in TABELLEN}
    con = sqlite3.connect(pfad)
    try:
        aus: Dict[str, List[Dict[str, Any]]] = {}
        for tabelle, schluessel in TABELLEN:
            spalten = [r[1] for r in con.execute(f"PRAGMA table_info({tabelle})")]
            zeilen = con.execute(f"SELECT * FROM {tabelle} ORDER BY {schluessel}").fetchall() if spalten else []
            aus[tabelle] = [{s: wert(v) for s, v in zip(spalten, z) if not (boerse_weg and s == BOERSE)} for z in zeilen]
        return aus
    finally:
        con.close()


def boerse_leer(pfad: str, slot_iso: str) -> bool:
    """FOXhome laesst die Spalte des Boersenpreises in jeder Zeile leer, die es schreibt (verlauf_quellen.preisspalten). Startzeilen
    (etwa FOXcores Bestand) behalten ihren Wert; ihn aendert nur record_slot, und das schreibt genau die Zeile des Takts."""
    if not os.path.exists(pfad):
        return True
    con = sqlite3.connect(pfad)
    try:
        return con.execute(f"SELECT COUNT(*) FROM energy_price_history WHERE slot_start_utc = ? AND {BOERSE} IS NOT NULL",
                           (slot_iso,)).fetchone()[0] == 0
    finally:
        con.close()


def stand(d: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def zeit(text: str) -> datetime:
    return datetime.fromisoformat(text)


def energie_schreiben(pfad: str, energie: Any) -> None:
    """Legt .storage/energy so an, wie der Takt sie beschreibt (fehlt, kaputter Text oder ein JSON-Wert)."""
    if isinstance(energie, dict) and energie.get("_datei") == "fehlt":
        if os.path.exists(pfad):
            os.remove(pfad)
        return
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad, "w", encoding="utf-8") as datei:
        if isinstance(energie, dict) and energie.get("_datei") == "text":
            datei.write(energie["text"])
        else:
            json.dump(energie, datei)


def saat_schreiben(pfad: str, saat: Optional[Dict[str, List[List[Any]]]]) -> None:
    """Startzeilen in eine Datei mit FOXcores Tabellen (beide Seiten bekommen dieselben). saat: Tabelle -> [[Spalten...], Zeile, ...]."""
    if not saat:
        return
    con = sqlite3.connect(pfad)
    try:
        for tabelle, inhalt in saat.items():
            spalten, zeilen = inhalt[0], inhalt[1:]
            con.executemany(f"INSERT OR REPLACE INTO {tabelle} ({', '.join(spalten)}) VALUES ({', '.join('?' * len(spalten))})",
                            [tuple(None if v is None else v for v in z) for z in zeilen])
        con.commit()
    finally:
        con.close()


def meldungen_form(meldungen: List[Tuple[Any, ...]]) -> List[Any]:
    return [wert(list(m)) for m in meldungen]


def foxhome_takt(ablage: Any, t: Dict[str, Any], energie_pfad: str, zone: Any) -> Tuple[Optional[Dict[str, Any]], List[Any], Optional[str]]:
    """Ein Takt FOXhomes: .storage/energy lesen (verlauf_quellen), Gruppen (Kern), Preise (verlauf_quellen), dann kern.takt.

    Gibt (Zeile wie an record_slot gegeben, Meldungen, Name der Ausnahme) zurueck. Was vor einer Ausnahme geschrieben ist, bleibt.
    """
    erg = V.Ergebnis()
    try:
        gruppen = V.gruppen_aus_energie(Q.energie_lesen(energie_pfad))
        arbeit, grund = (t.get("preise") or [None, None, None])[:2]
        eingang = V.Eingang(
            slot_start=V.slot_anfang(zeit(t["ausloeser"])),
            jetzt=zeit(t["jetzt"]),
            gruppen=gruppen,
            zustaende=t.get("zustaende") or {},
            auto=t.get("auto"),
            beiwerte=Q.preisspalten(arbeit, grund),
            prognose=t.get("prognose"),
            prognose_nur_anzeige=bool(t.get("nur_anzeige")),
            zone=zone,
        )
        V.takt(ablage, eingang, erg=erg)
    except Exception as fehler:  # noqa: BLE001 - die Ausnahme ist Teil der Antwort
        return (erg.zeile or None), meldungen_form(erg.meldungen), type(fehler).__name__
    return erg.zeile, meldungen_form(erg.meldungen), None


def zeile_lesen(pfad: str, slot_start_iso: str) -> Optional[Dict[str, Any]]:
    for z in dump(pfad)["energy_price_history"]:
        if z["slot_start_utc"] == slot_start_iso:
            return z
    return None


def fall_fahren(fall: Dict[str, Any], ordner: str) -> Tuple[int, Optional[str]]:
    """Faehrt einen gespeicherten Fall durch FOXhome. Gibt (Zahl der Takte, erste Abweichung oder None) zurueck."""
    wurzel = os.path.join(ordner, fall["name"].replace("/", "_"))
    os.makedirs(os.path.join(wurzel, ".storage"), exist_ok=True)
    pfad = os.path.join(wurzel, "verlauf.db")
    energie_pfad = os.path.join(wurzel, ".storage", "energy")
    ablage = A.FoxcoreHistoryStore(pfad)
    ablage._connect().close()  # die Tabellen anlegen, damit die Saat hineinpasst (FOXcore: dieselbe Reihenfolge im Werkzeug)
    saat_schreiben(pfad, fall.get("saat"))
    energie = {"_datei": "fehlt"}
    for i, t in enumerate(fall["takte"]):
        if "energie" in t:
            energie = t["energie"]
        energie_schreiben(energie_pfad, energie)
        zeile, meldungen, fehler = foxhome_takt(ablage, t, energie_pfad, fall["zone"])
        e = t["erwartet"]
        if fehler != e.get("fehler"):
            return i, f"Takt {i} ({t['ausloeser']}): Ausnahme {fehler!r}, FOXcore {e.get('fehler')!r}"
        if meldungen != e.get("meldungen", []):
            return i, f"Takt {i} ({t['ausloeser']}): Meldungen {meldungen}, FOXcore {e.get('meldungen')}"
        d = dump(pfad)
        if stand(d) != e["stand"]:
            return i, f"Takt {i} ({t['ausloeser']}): Datei {stand(d)}, FOXcore {e['stand']}; Zeile FOXhome {zeile}, erwartet {e.get('zeile')}"
        if not boerse_leer(pfad, V.slot_anfang(zeit(t["ausloeser"])).isoformat()):
            return i, f"Takt {i}: die Spalte des Boersenpreises ist nicht leer"
    if "ende" in fall and dump(pfad) != fall["ende"]:
        return len(fall["takte"]), "Ende: die Datei weicht ab"
    return len(fall["takte"]), None


def faelle_laden(pfad: str) -> List[Dict[str, Any]]:
    with gzip.open(pfad, "rt", encoding="utf-8") as datei:
        return json.load(datei)["faelle"]


# --------------------------------------------------------------------------------------------------------------
# Nachrechnen gegen FOXcores Datei (Stufe 2): Eingaenge aus HAs Recorder, Erwartung FOXcores Zeilen
# --------------------------------------------------------------------------------------------------------------
import bisect  # noqa: E402
from datetime import timedelta, timezone  # noqa: E402

VERGLEICH = ("grid_import_kwh", "grid_export_kwh", "solar_kwh", "battery_charge_kwh", "battery_discharge_kwh", "ev_charged_kwh",
             "ev_delivered_kwh", "ev_grid_kwh", "ev_storage_kwh", "ev_simulated", "fixed_price_ct_kwh", "fixed_base_price_eur_month")
SPALTE_GRUPPE = {"grid_import_kwh": "grid_import_kwh", "grid_export_kwh": "grid_export_kwh", "solar_kwh": "solar_kwh",
                 "battery_charge_kwh": "battery_charge_kwh", "battery_discharge_kwh": "battery_discharge_kwh"}
BOX = "sensor.box_zaehler"


class Reihe:
    """Zustaende einer Entitaet ueber die Zeit (Recorder), davor der Zustand der Kurzzeitstatistik (Zaehler ohne Zeile seit dem
    Aufraeumen des Recorders: dann hat er sich nicht bewegt, und die Statistik fuehrt seinen Stand)."""

    def __init__(self, zeilen, statistik=None) -> None:
        self.ts = [float(z[0]) for z in zeilen]
        self.wert = [z[1] for z in zeilen]
        self.stat = [(float(s[0]) + 300.0, s[1]) for s in (statistik or []) if s[1] is not None]

    def bei(self, t: float):
        i = bisect.bisect_right(self.ts, t)
        if i:
            return self.wert[i - 1]
        j = bisect.bisect_right([e for e, _ in self.stat], t)
        return self.stat[j - 1][1] if j else None

    def wechsel(self, von: float, bis: float) -> list:
        """Zeiten der Zeilen in (von, bis]."""
        return self.ts[bisect.bisect_right(self.ts, von):bisect.bisect_right(self.ts, bis)]


def nachrechnen(lesung: Dict[str, Any], ordner: str, versatz_s: float = 0.3, modell: bool = False) -> Dict[str, Any]:
    """Faehrt den Kern ueber FOXcores Takte im Zeitraum der Lesung und vergleicht jede Zeile Spalte fuer Spalte.

    Ein Takt je Zeile von FOXcore (FOXcore schreibt in jedem vollstaendigen Takt genau eine Zeile). Ausloeser slot + 15 min + 10 s; die
    Zeit der Lesung ist dort, wo FOXcore sie selbst festhielt (Prognose je Tag: forecast_at_utc und actual_at_utc), genau, sonst
    Ausloeser + versatz_s. Zustaende zur Zeit der Lesung.

    modell=False: die Box zur Zeit der Lesung, und wo FOXcore keine Zeile hat, lief kein Takt.
    modell=True: zwei Dinge, die FOXcore anders sieht als der Recorder, nachgebildet -
      (a) die Box kommt ueber FOXevvcs Zusammenfassung, die bis zu einen FOXevvc-Takt (30 s) alt ist: je Takt der Wert aus den 31 s
          vor dem Ausloeser, der FOXcores Zeile ergibt (gibt es keinen, bleibt der Wert zur Zeit der Lesung);
      (b) ein abgebrochener Takt: fehlt FOXcores Zeile, hat FOXcore in der Zeile danach aber Werte, obwohl die Zeiger 30 min alt
          waeren, dann lief der Takt bis in diese Gruppen und brach dann ab. Nachgebildet werden seine Zeiger (nur die fuehrenden
          Gruppen in FOXcores Reihenfolge; trifft das Muster keine solche Folge, bleibt es ungeklaert).
    """
    sp = lesung["foxcore"]["spalten"]
    fc = [dict(zip(sp, z)) for z in lesung["foxcore"]["zeilen"]]
    reihen = {e: Reihe(z, lesung.get("statistik", {}).get(e)) for e, z in lesung["zustaende"].items() if e not in ("prognose", "modus")}
    prog = lesung["zustaende"].get("prognose") or []
    prog_ts = [float(p[0]) for p in prog]
    modus = lesung["zustaende"].get("modus") or []
    modus_ts = [float(m[0]) for m in modus]
    genau = {}
    for _d, _fk, fat, _ak, aat in lesung["foxcore"]["prognose"]:
        for x in (fat, aat):
            if x:
                genau[V.slot_anfang(zeit(x)).isoformat()] = zeit(x)
    gruppen = lesung["gruppen"]
    entitaeten = [e for g in gruppen.values() for e in g if ":" not in e]
    pfad = os.path.join(ordner, "nachrechnen%s.db" % ("_modell" if modell else ""))
    if os.path.exists(pfad):
        os.remove(pfad)
    ablage = A.FoxcoreHistoryStore(pfad)
    laeufe = [zeit(s[0].replace(" ", "T") + ("+00:00" if "+" not in s[0] else "")).timestamp() for s in lesung.get("laeufe", []) if s[0]]

    def zustaende_bei(t: float) -> Dict[str, Any]:
        z = {e: reihen[e].bei(t) for e in entitaeten if e in reihen}
        return {e: (None if v is None else (v if isinstance(v, str) else repr(float(v)))) for e, v in z.items()}

    def box_bei(t: float) -> Optional[float]:
        b = V.zahl(reihen[BOX].bei(t)) if BOX in reihen else None
        return None if b is None else round(b, 3)

    takte: List[Dict[str, Any]] = []
    box_zeiger: Optional[Tuple[float, datetime]] = None  # (Stand, Zeit) des Box-Zeigers im Modell, wie der Kern ihn fuehrt
    abbrueche, box_alter = [], []
    for k, z in enumerate(fc):
        slot = zeit(z["slot_start_utc"])
        ausl = slot + timedelta(minutes=15, seconds=10)
        jetzt = genau.get(z["slot_start_utc"], ausl + timedelta(seconds=versatz_s))
        t = jetzt.timestamp()
        # (b) abgebrochener Takt in der Luecke davor
        if modell and k and slot - zeit(fc[k - 1]["slot_start_utc"]) == timedelta(minutes=30):
            reihe_g = list(V.GRUPPEN)
            mit = [g for g in reihe_g if z[g] is not None]
            n = 0
            while n < len(reihe_g) and reihe_g[n] in mit:
                n += 1
            if mit and set(mit) == set(reihe_g[:n]) and z["ev_charged_kwh"] is None:
                t_ab = (ausl - timedelta(minutes=15)).timestamp() + versatz_s
                j_ab = datetime.fromtimestamp(t_ab, timezone.utc)
                zu = zustaende_bei(t_ab)
                for g in reihe_g[:n]:
                    for e in gruppen[g]:
                        wert_e = V.zahl(zu.get(e))
                        if wert_e is not None:
                            ablage.set_meter_cursor(f"{g}:{e}", wert_e, j_ab)
                abbrueche.append({"slot_fehlt": (slot - timedelta(minutes=15)).isoformat(), "gruppen": reihe_g[:n]})
        zust = zustaende_bei(t)
        i = bisect.bisect_right(modus_ts, t)
        m_mode, m_leist = (modus[i - 1][2], modus[i - 1][3]) if i else ("real", 11000.0)
        box = box_bei(t)
        if modell and BOX in reihen:
            kandidaten = [box_bei(ausl.timestamp() - 31.0)] + [box_bei(x) for x in reihen[BOX].wechsel(ausl.timestamp() - 31.0, t)]
            kandidaten.append(box)
            ziel = z["ev_charged_kwh"]

            def ergibt(c):
                if c is None or box_zeiger is None or V.zeiger_veraltet(box_zeiger[1], jetzt):
                    return None
                d = c - box_zeiger[0]
                return None if d > V.auto_deckel_kwh(11000.0) else (d if d >= 0 else None)
            passend = [c for c in dict.fromkeys(kandidaten) if wert(ergibt(c)) == wert(ziel)]
            if passend and box not in passend:
                box_alter.append({"slot": z["slot_start_utc"], "lesung": box, "foxevvc": passend[0]})
                box = passend[0]
            if box is not None:
                box_zeiger = (box, jetzt)
        auto = {"vehicle_mode": m_mode or "real", "max_charging_power_w": 11000.0 if m_leist is None else m_leist,
                "total_charged_kwh": box, "total_delivered_kwh": None, "total_grid_charged_kwh": None, "total_storage_charged_kwh": None}
        j = bisect.bisect_right(prog_ts, t)
        prognose = None
        if j and prog[j - 1][1] not in ("unavailable", "unknown", None):
            prognose = {"ok": True, "today": {"date": prog[j - 1][2], "energy_kwh": prog[j - 1][3]}}
        arbeit = reihen["preis.arbeit"].bei(t) if "preis.arbeit" in reihen else None
        grund = reihen["preis.grund"].bei(t) if "preis.grund" in reihen else None
        erg = V.Ergebnis()
        V.takt(ablage, V.Eingang(slot_start=slot, jetzt=jetzt, gruppen=gruppen, zustaende=zust, auto=auto,
                                 beiwerte=Q.preisspalten(arbeit, grund), prognose=prognose, zone="Europe/Berlin"), erg=erg)
        spalt = {g: any(reihen[e].wechsel(ausl.timestamp(), ausl.timestamp() + 1.0) for e in gruppen[g] if e in reihen) for g in gruppen}
        spalt["box"] = bool(BOX in reihen and reihen[BOX].wechsel(ausl.timestamp() - 31.0, ausl.timestamp() + 1.0))
        neustart = any(takte and takte[-1]["t"] < s <= t for s in laeufe)
        bekannt = all(v is not None for e, v in zust.items())
        takte.append({"slot": z["slot_start_utc"], "t": t, "fc": z, "spalt": spalt, "neustart": neustart, "meldungen": erg.meldungen,
                      "arbeit_da": arbeit is not None, "grund_da": grund is not None, "bekannt": bekannt, "prognose": prognose})
    d = dump(pfad)
    fh = {r["slot_start_utc"]: r for r in d["energy_price_history"]}
    # Vorlauf: verglichen wird ab dem zweiten Takt, vor dem jede Entitaet einen Stand hatte
    erster = next((k + 1 for k in range(len(takte) - 1) if takte[k]["bekannt"]), len(takte))
    zeilen, abw = 0, []
    for k in range(erster, len(takte)):
        tk = takte[k]
        zeilen += 1
        h = fh[tk["slot"]]
        for spalte in VERGLEICH:
            a, b = wert(tk["fc"][spalte]), h[spalte]
            if a != b:
                abw.append({"k": k, "slot": tk["slot"], "spalte": spalte, "foxcore": tk["fc"][spalte], "foxhome": b})
    return {"takte": takte, "erster": erster, "zeilen": zeilen, "abweichungen": abw, "prognose": {r["date"]: r for r in d["solar_forecast_daily"]},
            "abbrueche": abbrueche, "box_alter": box_alter, "pfad": pfad}
