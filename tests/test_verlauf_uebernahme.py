"""Pruefungen fuer FOXhomes eigenen Energieverlauf (Baustein 6a, custom_components/foxhome/schatten_verlauf.py), an der HA-Attrappe,
ohne HA. Bis Stufe 2d der Gliederung, Schritt 8 (10.12.2026) waren es die Pruefungen der vorbereiteten Uebernahme von Baustein 6a,
Teil 2 (docs/uebernahme_baustein6_vorbereitung_2026-12-03.md, mit uebernommen=True), neben denen des Schattens in
tests/test_schatten_verlauf.py; was dort den bleibenden Weg prueft, steht seitdem hier (Starttag, mode=ro, geplant, spaete Rueckrufe,
zwei Schritte zugleich, die Prognose nur zur Anzeige). Der Vergleich mit FOXcore, der Rueckweg und der Sensor gingen mit dem Schatten.

FOXcore steht als Attrappe da: Sein Takt ist der Kern mit FOXcores Eingaengen und seiner eigenen Datei (.storage/foxcore_history.db).
Geprueft wird:
  A  die Uebergabe (EigeneDatei.uebergabe) an gebauten Dateien: Viertelstunden einfuegen, nie ueberschreiben; Tage (die fruehere
     Morgenprognose, der Istwert am Starttag, der Starttag um Mitternacht Ortszeit); Zeiger (FOXcores, wo neuer, keiner geloescht);
     zweimal gerufen aendert sich nichts mehr; FOXcores Datei bleibt, wie sie ist (nur lesend geoeffnet); fremde Spalten, leere und
     fehlende Datei.
  B  der Betrieb: angemeldet zu :03 und :10, die erste Viertelstunde mit der Uebergabe, die eigene Lesung als Eingang, kein Angleichen,
     Neustart, ein Merker "schatten" aus der Zeit vor Schritt 8, die Prognose-Quelle (auch nur zur Anzeige, #296), eine Ausnahme im
     Kern, ohne und mit kaputter FOXcore-Datei, ein Fehler um :03, gerade gestartet, zwei Schritte zugleich, Mitternacht mit dem
     Istwert, spaete Rueckrufe (zeitgeber.geplant), V13.
  C  S5 des Plans zum Abschalten von FOXcore (06.12.2026): die Zusammenfassung des Autos selbst (eigenes_auto): auto_eigen (Einheiten
     des Zaehlers der Box, die Grenze aus FOXhomes Schieber), mit FOXcore (auch FOXevvc einen Takt alt), ohne FOXcore (der Netzbezug
     beim Laden bleibt stehen; Gegenprobe ohne eigenes_auto), der Wechsel per Neuladen mit dem weiterlaufenden Zeiger, dann FOXcore aus;
     ohne eigenes_auto zaehlt FOXevvcs Zusammenfassung.

    /opt/homebrew/bin/python3.14 -I -B tests/test_verlauf_uebernahme.py
"""
from __future__ import annotations

import hashlib
import importlib
import inspect
import json
import os
import sqlite3
import sys
import tempfile
import types
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

SV = importlib.import_module("custom_components.foxhome.schatten_verlauf")
K = SV.K
VA = SV.VA
VQ = SV.VQ

ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


TZ = ZoneInfo("Europe/Berlin")
UTC = timezone.utc
SERIE = "ab12cd34ef"  # steht fuer die Seriennummer im Namen der Speicher-Entitaeten (bis Stufe 2d, Schritt 8: nie in Angaben des Sensors)
BEZUG, EINSP, SONNE_A, SONNE_B = "sensor.netz_bezug", "sensor.netz_einspeisung", "sensor.sonne_a", "sensor.sonne_b"
LADEN, ENTLADEN = f"sensor.speicher_{SERIE}_geladen", f"sensor.speicher_{SERIE}_entladen"
ENERGIE = {"data": {"energy_sources": [
    {"type": "grid", "stat_energy_from": BEZUG, "stat_energy_to": EINSP},
    {"type": "solar", "stat_energy_from": SONNE_A},
    {"type": "solar", "stat_energy_from": SONNE_B},
    {"type": "battery", "stat_energy_from": ENTLADEN, "stat_energy_to": LADEN},
]}}


def slot_lokal(jahr, monat, tag, stunde, minute) -> datetime:
    return datetime(jahr, monat, tag, stunde, minute, tzinfo=TZ).astimezone(UTC)


def iso(t: datetime) -> str:
    return t.astimezone(UTC).isoformat()


def sha(pfad):
    with open(pfad, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def zeilen(pfad):
    """Alle Viertelstunden einer Datei mit allen Spalten (ohne Datei: keine)."""
    if not os.path.exists(pfad):
        return {}
    con = sqlite3.connect(pfad)
    con.row_factory = sqlite3.Row
    try:
        return {r["slot_start_utc"]: {k: r[k] for k in r.keys()} for r in con.execute("SELECT * FROM energy_price_history")}
    except sqlite3.OperationalError:
        return {}
    finally:
        con.close()


def tage(pfad):
    con = sqlite3.connect(pfad)
    con.row_factory = sqlite3.Row
    try:
        return {r["date"]: {k: r[k] for k in r.keys()} for r in con.execute("SELECT * FROM solar_forecast_daily")}
    finally:
        con.close()


def zeiger(pfad):
    if not os.path.exists(pfad):
        return {}
    con = sqlite3.connect(f"file:{pfad}?mode=ro", uri=True)
    try:
        return {r[0]: (r[1], r[2]) for r in con.execute("SELECT entity_id, last_value_kwh, last_seen_utc FROM meter_cursor")}
    except sqlite3.OperationalError:
        return {}
    finally:
        con.close()


# Die Spalten, in denen FOXhomes Zeile FOXcores gleichen muss (alle ausser dem Boersenpreis, H03). Bis Stufe 2d, Schritt 8 standen sie
# als SPALTEN und die Regel als gleich in schatten_verlauf.py (der Vergleich des Schattens).
SPALTEN = K.SPALTEN + ("fixed_price_ct_kwh", "fixed_base_price_eur_month")


def gleich(a, b) -> bool:
    """Exakt gleich; None nur mit None (die Zahlen sind bitgleich, Bericht 6a)."""
    if a is None or b is None:
        return a is None and b is None
    return a == b


def gleich_in(a, b, spalten) -> list:
    return [s for s in spalten if not gleich(a.get(s), b.get(s))]


# =====================================================================================================================
# Teil A: die Uebergabe an gebauten Dateien
# =====================================================================================================================
def datei_bauen(pfad, zeilen_liste, tage_liste, zeiger_dict):
    """Eine Datei in FOXcores Form (verlauf_ablage legt die Tabellen an) mit diesen Viertelstunden, Tagen und Zeigern."""
    con = VA.FoxcoreHistoryStore(pfad)._connect()
    try:
        for z in zeilen_liste:
            spalten = list(z)
            con.execute(f"INSERT INTO energy_price_history({','.join(spalten)}) VALUES ({','.join('?' * len(spalten))})",
                        [z[s] for s in spalten])
        for t in tage_liste:
            con.execute("INSERT INTO solar_forecast_daily(date, forecast_kwh, forecast_at_utc, actual_kwh, actual_at_utc) "
                        "VALUES (?, ?, ?, ?, ?)", t)
        for k, (v, s) in zeiger_dict.items():
            con.execute("INSERT INTO meter_cursor(entity_id, last_value_kwh, last_seen_utc) VALUES (?, ?, ?)", (k, v, s))
        con.commit()
    finally:
        con.close()


def fc_zeile(slot: datetime, i: int) -> dict:
    return {"slot_start_utc": iso(slot), "grid_import_kwh": round(0.1 + 0.001 * i, 6), "grid_export_kwh": 0.0,
            "solar_kwh": round(0.05 * (i % 7), 6), "battery_charge_kwh": 0.02, "battery_discharge_kwh": 0.01,
            "dynamic_price_ct_kwh": 31.5, "fixed_price_ct_kwh": 29.46, "ev_charged_kwh": 0.0, "ev_delivered_kwh": 0.0,
            "fixed_base_price_eur_month": 11.44, "ev_grid_kwh": 0.0, "ev_storage_kwh": 0.0, "ev_simulated": 0}


ordner = tempfile.mkdtemp(prefix="foxhome_uebergabe_")
FC = os.path.join(ordner, "fc.db")
EIGEN = os.path.join(ordner, "eigen.db")
anfang = slot_lokal(2026, 11, 30, 0, 0)
fc_zeilen_liste = [fc_zeile(anfang + timedelta(minutes=15 * i), i) for i in range(3 * 96)]
start_eigen = slot_lokal(2026, 12, 1, 10, 0)
luecke = iso(slot_lokal(2026, 12, 2, 8, 0))
anders = iso(slot_lokal(2026, 12, 2, 12, 0))
eigene_liste = []
for z in fc_zeilen_liste:
    if z["slot_start_utc"] < iso(start_eigen) or z["slot_start_utc"] == luecke:
        continue
    e = dict(z, dynamic_price_ct_kwh=None)  # H03: FOXhome laesst den Boersenpreis leer
    if z["slot_start_utc"] == anders:
        e["solar_kwh"] = 9.999  # eine eigene Zeile, die anders ist als FOXcores: bleibt
    eigene_liste.append(e)
FC_TAGE = [("2026-11-30", 5.0, "2026-11-30T05:00:10+00:00", 3.1, "2026-12-01T00:00:10+00:00"),
           ("2026-12-01", 6.0, "2026-12-01T05:00:10+00:00", 4.2, "2026-12-02T00:00:10+00:00"),
           ("2026-12-02", 7.1, "2026-12-02T05:15:10+00:00", 4.40, "2026-12-03T00:00:10+00:00"),
           ("2026-12-03", 8.0, "2026-12-03T05:00:10+00:00", 3.3, "2026-12-04T00:00:10+00:00")]
EIGENE_TAGE = [("2026-12-01", 6.3, "2026-12-01T09:15:10+00:00", 2.2, "2026-12-02T00:00:10+00:00"),  # Starttag: spaeter, nur ein Teil
               ("2026-12-02", 7.0, "2026-12-02T05:00:10+00:00", 4.44, "2026-12-03T00:00:10+00:00"),  # frueher; ganzer Tag
               ("2026-12-03", 8.0, "2026-12-03T05:00:10+00:00", None, None)]  # noch ohne Istwert
FC_ZEIGER = {"k1": (10.0, "2026-12-02T22:45:10.100000+00:00"), "k2": (20.0, "2026-12-02T22:30:10+00:00"),
             "k3": (30.0, "2026-12-02T22:45:10+00:00")}
EIGENE_ZEIGER = {"k1": (9.0, "2026-12-02T22:30:10+00:00"), "k2": (21.0, "2026-12-02T22:45:10+00:00"),
                 "k4": (40.0, "2026-12-02T22:45:10+00:00")}
datei_bauen(FC, fc_zeilen_liste, FC_TAGE, FC_ZEIGER)
datei_bauen(EIGEN, eigene_liste, EIGENE_TAGE, EIGENE_ZEIGER)
fc_sha = sha(FC)
vorher_eigen = zeilen(EIGEN)
fc_alle = zeilen(FC)
datei = SV.EigeneDatei(EIGEN)
erg = datei.uebergabe(FC, "Europe/Berlin")
fehlend = [s for s in fc_alle if s not in vorher_eigen]
check("A Zahlen: 137 Viertelstunden (136 vor FOXhomes Start, eine Luecke), ein Tag, eine Morgenprognose, zwei Istwerte, zwei Zeiger",
      erg == {"foxcore": True, "zeilen": 137, "tage": 1, "morgen": 1, "ist": 2, "zeiger": 2, "beginn_vorher": iso(start_eigen)}
      and len(fehlend) == 137, f"{erg} {len(fehlend)}")
nachher = zeilen(EIGEN)
check("A nie ueberschreiben: jede eigene Zeile wie vorher, auch die abweichende und der leere Boersenpreis",
      all(nachher[s] == z for s, z in vorher_eigen.items()) and nachher[anders]["solar_kwh"] == 9.999
      and nachher[iso(start_eigen)]["dynamic_price_ct_kwh"] is None)
check("A eingefuegt: jede fehlende Zeile Spalte fuer Spalte wie FOXcores, mit seinem Boersenpreis",
      len(nachher) == len(fc_alle) and all(nachher[s] == fc_alle[s] for s in fehlend) and nachher[luecke]["dynamic_price_ct_kwh"] == 31.5)
t = tage(EIGEN)
check("A Tage: der fehlende Tag ganz von FOXcore", t["2026-11-30"] == dict(zip(("date", "forecast_kwh", "forecast_at_utc", "actual_kwh",
                                                                          "actual_at_utc"), FC_TAGE[0])), str(t.get("2026-11-30")))
check("A Starttag: FOXcores fruehere Morgenprognose und sein Istwert (FOXhome summierte nur einen Teil des Tages)",
      (t["2026-12-01"]["forecast_kwh"], t["2026-12-01"]["forecast_at_utc"], t["2026-12-01"]["actual_kwh"]) == (6.0, FC_TAGE[1][2], 4.2),
      str(t["2026-12-01"]))
check("A ganzer Tag: FOXhomes fruehere Morgenprognose und sein Istwert bleiben",
      (t["2026-12-02"]["forecast_kwh"], t["2026-12-02"]["forecast_at_utc"], t["2026-12-02"]["actual_kwh"]) == (7.0, EIGENE_TAGE[1][2], 4.44),
      str(t["2026-12-02"]))
check("A ohne eigenen Istwert: FOXcores", (t["2026-12-03"]["actual_kwh"], t["2026-12-03"]["actual_at_utc"]) == (3.3, FC_TAGE[3][4])
      and t["2026-12-03"]["forecast_at_utc"] == EIGENE_TAGE[2][2], str(t["2026-12-03"]))
z = zeiger(EIGEN)
check("A Zeiger: FOXcores, wo neuer oder fehlend; FOXhomes neuerer und sein eigener bleiben",
      z == {"k1": FC_ZEIGER["k1"], "k2": EIGENE_ZEIGER["k2"], "k3": FC_ZEIGER["k3"], "k4": EIGENE_ZEIGER["k4"]}, str(z))
check("A FOXcores Datei bleibt, wie sie war", sha(FC) == fc_sha)
stand = (zeilen(EIGEN), tage(EIGEN), zeiger(EIGEN))
erg2 = datei.uebergabe(FC, "Europe/Berlin")
check("A zweimal gerufen: nichts mehr zu tun, nichts geaendert",
      erg2 == {"foxcore": True, "zeilen": 0, "tage": 0, "morgen": 0, "ist": 0, "zeiger": 0, "beginn_vorher": iso(anfang)}
      and (zeilen(EIGEN), tage(EIGEN), zeiger(EIGEN)) == stand, str(erg2))

# FOXhome leer, FOXcore mit einer Spalte, die FOXhome nicht kennt
FC2, EIGEN2 = os.path.join(ordner, "fc2.db"), os.path.join(ordner, "eigen2.db")
datei_bauen(FC2, fc_zeilen_liste[:10], FC_TAGE[:2], FC_ZEIGER)
con = sqlite3.connect(FC2)
con.execute("ALTER TABLE energy_price_history ADD COLUMN zukunft_kwh REAL")
con.execute("UPDATE energy_price_history SET zukunft_kwh = 1.5")
con.commit()
con.close()
erg = SV.EigeneDatei(EIGEN2).uebergabe(FC2, "Europe/Berlin")
z2 = zeilen(EIGEN2)
check("A FOXhome leer: alles von FOXcore; eine fremde Spalte bleibt draussen",
      erg == {"foxcore": True, "zeilen": 10, "tage": 2, "morgen": 0, "ist": 0, "zeiger": 3, "beginn_vorher": None}
      and all("zukunft_kwh" not in r for r in z2.values())
      and all(z2[r["slot_start_utc"]] == r for r in fc_zeilen_liste[:10]), str(erg))
# ohne FOXcores Datei und mit einer leeren
ohne = os.path.join(ordner, "gibt_es_nicht.db")
erg = SV.EigeneDatei(os.path.join(ordner, "eigen3.db")).uebergabe(ohne, "Europe/Berlin")
check("A ohne FOXcores Datei: nichts uebergeben, nichts bei FOXcore angelegt",
      erg == {"foxcore": False, "zeilen": 0, "tage": 0, "morgen": 0, "ist": 0, "zeiger": 0} and not os.path.exists(ohne), str(erg))
leer = os.path.join(ordner, "leer.db")
open(leer, "wb").close()
erg = SV.EigeneDatei(os.path.join(ordner, "eigen4.db")).uebergabe(leer, "Europe/Berlin")
check("A leere FOXcore-Datei (ohne Tabellen): nichts uebergeben, kein Fehler, die Datei bleibt leer",
      erg == {"foxcore": True, "zeilen": 0, "tage": 0, "morgen": 0, "ist": 0, "zeiger": 0, "beginn_vorher": None}
      and os.path.getsize(leer) == 0, str(erg))
# bis Stufe 2d, Schritt 8 in tests/test_schatten_verlauf.py (Teil A)
check("A Starttag: der Tag beginnt um Mitternacht Ortszeit (FOXhome ab 00:30 hat den Tag nicht ganz, ab 23:30 am Vortag schon); ein "
      "Tag, der kein Datum ist, ist keiner",
      SV._starttag("2026-12-03", slot_lokal(2026, 12, 3, 0, 30), "Europe/Berlin") is True
      and SV._starttag("2026-12-03", slot_lokal(2026, 12, 2, 23, 30), "Europe/Berlin") is False
      and SV._starttag("kein Tag", slot_lokal(2026, 12, 3, 0, 30), "Europe/Berlin") is False)
check("A FOXcores Datei nur lesend geoeffnet (sqlite mode=ro)",
      "?mode=ro" in inspect.getsource(SV.EigeneDatei.uebergabe) and "uri=True" in inspect.getsource(SV.EigeneDatei.uebergabe))


# =====================================================================================================================
# Teil B: der Betrieb
# =====================================================================================================================
class Uhr:
    t = 1.8e9

    def time(self):
        return self.t


class Evvc:
    """FOXevvc: ohne eigenes_auto liest FOXhome seine Zusammenfassung bis zur ESA aus FOXcore (Koordinator "evvc")."""

    def __init__(self):
        self.last_summary = {"vehicle_mode": "real", "max_charging_power_w": 11000, "total_charged_kwh": 500.0,
                             "total_delivered_kwh": 480.0, "total_grid_charged_kwh": 200.0, "total_storage_charged_kwh": 100.0}

    async def async_update(self):
        return {}


class Welt:
    def __init__(self, mit_foxcore_datei=True, prognose_quelle=None, eigenes_auto=False):
        self.eigenes_auto = eigenes_auto  # Teil C (S5): die Zusammenfassung des Autos selbst
        self.ordner = tempfile.mkdtemp(prefix="foxhome_verlauf_uebernahme_")
        os.makedirs(os.path.join(self.ordner, ".storage"))
        with open(os.path.join(self.ordner, ".storage", "energy"), "w", encoding="utf-8") as f:
            json.dump(ENERGIE, f)
        self.hass = A.Hass(self.ordner)
        self.hass.config.time_zone = "Europe/Berlin"
        self.evvc = Evvc()
        self.prognose = types.SimpleNamespace(last_forecast=None)
        self.dynergie = {"current_price_ct_kwh": 31.5, "fixed_work_price_ct_kwh": 29.46, "fixed_base_price_eur_month": 11.44}
        self.hass.data["foxcore"] = {"e1": {"coordinators": {"evvc": types.SimpleNamespace(_update_method=self.evvc.async_update)},
                                            "solar_forecast": self.prognose}}
        self.fc_pfad = os.path.join(self.ordner, ".storage", "foxcore_history.db")
        self.eigen_pfad = os.path.join(self.ordner, ".storage", VA.DB_FILENAME)
        self.fc = VA.FoxcoreHistoryStore(self.fc_pfad)
        if mit_foxcore_datei:
            self.fc.get_meter_cursor("-")  # legt FOXcores Datei an
        self.uhr = Uhr()
        self.neu(prognose_quelle)
        self.zaehler = {BEZUG: 1000.0, EINSP: 300.0, SONNE_A: 2000.0, SONNE_B: 700.0, LADEN: 150.0, ENTLADEN: 140.0}
        self.setzen()
        self.hass.states.werte[VQ.ARBEITSPREIS] = A.Zustand("29.46")
        self.hass.states.werte[VQ.GRUNDPREIS] = A.Zustand("11.4376")

    def neu(self, prognose_quelle=None):
        """Ein neuer Verlauf auf denselben Dateien: Neuladen oder Neustart (bis Stufe 2d, Schritt 8 auch der Schalter)."""
        self.s = SV.VerlaufSchatten(self.hass, uhr=self.uhr.time, prognose_quelle=prognose_quelle, eigenes_auto=self.eigenes_auto)
        self.s.anmelden()

    def setzen(self):
        for eid, wert in self.zaehler.items():
            self.hass.states.werte[eid] = A.Zustand(str(round(wert, 6)))

    def vorruecken(self, bezug=0.1, einsp=0.0, a=0.2, b=0.05, laden=0.1, entladen=0.0, auto=0.0):
        for eid, d in ((BEZUG, bezug), (EINSP, einsp), (SONNE_A, a), (SONNE_B, b), (LADEN, laden), (ENTLADEN, entladen)):
            self.zaehler[eid] += d
        s = self.evvc.last_summary
        if auto:
            s["total_charged_kwh"] = round(s["total_charged_kwh"] + auto, 3)
            s["total_delivered_kwh"] = round(s["total_delivered_kwh"] + auto * 0.95, 3)
            s["total_grid_charged_kwh"] = round(s["total_grid_charged_kwh"] + auto * 0.6, 3)
            s["total_storage_charged_kwh"] = round(s["total_storage_charged_kwh"] + auto * 0.4, 3)
        self.setzen()

    def fc_takt(self, slot: datetime, jetzt: datetime):
        """FOXcores Takt: .storage/energy, Zustaende, FOXevvc, FOXdynergie, FOXsun -> FOXcores Datei."""
        gruppen = K.gruppen_aus_energie(VQ.energie_lesen(os.path.join(self.ordner, ".storage", "energy")))
        zustaende = {}
        for g in K.GRUPPEN:
            for eid in gruppen[g]:
                z = self.hass.states.get(eid)
                if z is not None:
                    zustaende[eid] = z.state
        beiwerte = {"dynamic_price_ct_kwh": K.zahl(self.dynergie.get("current_price_ct_kwh")),
                    "fixed_price_ct_kwh": K.zahl(self.dynergie.get("fixed_work_price_ct_kwh")),
                    "fixed_base_price_eur_month": K.zahl(self.dynergie.get("fixed_base_price_eur_month"))}
        eingang = K.Eingang(slot_start=slot, jetzt=jetzt, gruppen=gruppen, zustaende=zustaende, auto=self.evvc.last_summary,
                            beiwerte=beiwerte, prognose=self.prognose.last_forecast,
                            prognose_nur_anzeige=bool(getattr(self.prognose, "nur_anzeige", False)), zone="Europe/Berlin")
        try:
            K.takt(self.fc, eingang)
        except Exception as err:  # noqa: BLE001 - wie FOXcores _async_collect
            return err
        return None

    def takt(self, slot: datetime, vor=True, lesen=True, fc=True, spaet=timedelta(0)):
        """Eine Viertelstunde: :03, :10 (FOXhome liest und rechnet sofort), FOXcores Takt. `spaet`: so viel spaeter kommen die Rueckrufe
        des Verlaufs (HA ruft mit der echten Zeit). Bis Stufe 2d, Schritt 8 danach :25 und :55, der Vergleich des Schattens."""
        def t(s):
            return (slot + timedelta(minutes=15, seconds=s)).astimezone(TZ) + spaet

        self.uhr.t = t(0).timestamp()
        if vor:
            self.s._zeit(t(3))
        if lesen:
            self.s._zeit(t(10))
        if fc:
            self.fc_takt(slot, slot + timedelta(minutes=15, seconds=10, microseconds=234567))

    def fc_sql(self, sql, *a):
        con = sqlite3.connect(self.fc_pfad)
        try:
            con.execute(sql, a)
            con.commit()
        finally:
            con.close()

    def merker(self):
        return SV.EigeneDatei(self.eigen_pfad).merker()


ENERGIESPALTEN = ("grid_import_kwh", "grid_export_kwh", "solar_kwh", "battery_charge_kwh", "battery_discharge_kwh")
AUTOSPALTEN = ("ev_charged_kwh", "ev_delivered_kwh", "ev_grid_kwh", "ev_storage_kwh")
alle_welten = []

# --- B1/B2: FOXcore lief allein, FOXhome uebernimmt mit leerer Datei ---------------------------------------------------
w = Welt()
alle_welten.append(w)
sekunden = [s for f, s in A.MINUTEN if getattr(f, "__self__", None) is w.s]
check("B angemeldet zu :03 und :10 jeder Viertelstunde, sonst nichts (bis Stufe 2d, Schritt 8 auch :25 und :55 fuer den Vergleich)",
      sekunden == [(3, 10)] and (SV.VOR_S, SV.LESEN_S) == (3, 10), str(sekunden))
slot = slot_lokal(2026, 12, 3, 10, 0)
for _ in range(6):  # FOXcores Bestand: sechs Viertelstunden ohne FOXhome
    w.vorruecken()
    w.fc_takt(slot, slot + timedelta(minutes=15, seconds=10, microseconds=234567))
    slot += timedelta(minutes=15)
fc_vorher = zeilen(w.fc_pfad)
fc_zeiger_vorher = zeiger(w.fc_pfad)
fc_sha = sha(w.fc_pfad)
w.vorruecken(auto=0.7)
w.takt(slot, lesen=False, fc=False)  # nur :03
m = w.merker()
check("B erste Viertelstunde, :03: die Uebergabe einmal, mit Zahlen; der Merker steht auf uebernommen",
      m.get("modus") == "uebernommen" and w.s.uebergabe == m.get("uebergabe")
      and {k: w.s.uebergabe.get(k) for k in ("foxcore", "zeilen", "tage", "zeiger")} == {"foxcore": True, "zeilen": 6, "tage": 0, "zeiger": 10}
      and w.s.uebergabe.get("um") == iso(datetime.fromtimestamp(w.uhr.t, UTC)), f"{m} {w.s.uebergabe}")
check("B die Uebergabe laesst FOXcores Datei, wie sie ist", sha(w.fc_pfad) == fc_sha)
check("B die Uebergabe: FOXhomes Zeilen und Zeiger gleich FOXcores", zeilen(w.eigen_pfad) == fc_vorher
      and zeiger(w.eigen_pfad) == fc_zeiger_vorher, f"{len(zeilen(w.eigen_pfad))} {len(fc_vorher)}")
w.takt(slot, vor=False)  # :10 und FOXcores Takt
eigen, fc = zeilen(w.eigen_pfad), zeilen(w.fc_pfad)
check("B :10 die eigene Lesung rechnet sofort: die Zeile gleich FOXcores aus denselben Zustaenden (Energie, Auto, Fest- und Grundpreis), "
      "von FOXcores uebergebenen Zeigern, nichts verworfen (bis Stufe 2d, Schritt 8 auch nach dem Wechsel vom Schatten, B3)",
      iso(slot) in eigen and not gleich_in(eigen[iso(slot)], fc[iso(slot)], SPALTEN)
      and all(eigen[iso(slot)][s] is not None for s in ENERGIESPALTEN + AUTOSPALTEN),
      f"{eigen.get(iso(slot))} {fc.get(iso(slot))}")
check("B den Boersenpreis laesst FOXhome leer (H03), FOXcore nicht",
      eigen[iso(slot)]["dynamic_price_ct_kwh"] is None and fc[iso(slot)]["dynamic_price_ct_kwh"] == 31.5)
abweichend = []
for i in range(8):
    slot += timedelta(minutes=15)
    w.vorruecken(bezug=0.1 + 0.01 * i, einsp=0.02 * (i % 3), a=0.2 + 0.03 * i, laden=0.05 * (i % 2), entladen=0.04 * (i % 3 == 0),
                 auto=0.3 if i in (2, 3, 6) else 0.0)
    w.takt(slot)
    eigen, fc = zeilen(w.eigen_pfad), zeilen(w.fc_pfad)
    if iso(slot) not in eigen or gleich_in(eigen[iso(slot)], fc[iso(slot)], SPALTEN):
        abweichend.append(iso(slot))
check("B acht Viertelstunden: jede eigene Zeile gleich FOXcores (FOXevvcs Zusammenfassung weiter aus FOXcore)", not abweichend
      and w.s.eigene == {"takte": 9, "ausnahmen": 0, "ausgelassen": 0}, f"{abweichend} {w.s.eigene}")
ze, zf = zeiger(w.eigen_pfad), zeiger(w.fc_pfad)
check("B die Zeiger: gleiche Staende wie FOXcore, aber FOXhomes eigene Zeit (die seiner Lesung)",
      {k: v[0] for k, v in ze.items()} == {k: v[0] for k, v in zf.items()}
      and all(v[1] == iso(slot + timedelta(minutes=15, seconds=10)) for v in ze.values()) and ze != zf, f"{ze} {zf}")
# FOXcores Zeiger verstellt: FOXhome gleicht nicht an
slot += timedelta(minutes=15)
w.vorruecken(bezug=0.1)
w.fc_sql("UPDATE meter_cursor SET last_value_kwh = 0, last_seen_utc = ? WHERE entity_id = ?",
         iso(slot + timedelta(minutes=15)), f"grid_import_kwh:{BEZUG}")
eigener_vorher = zeiger(w.eigen_pfad)[f"grid_import_kwh:{BEZUG}"]
w.takt(slot, lesen=False, fc=False)
check("B :03 ohne Angleichen: FOXcores verstellter Zeiger kommt nicht herueber",
      zeiger(w.eigen_pfad)[f"grid_import_kwh:{BEZUG}"] == eigener_vorher, str(zeiger(w.eigen_pfad)[f"grid_import_kwh:{BEZUG}"]))
w.takt(slot, vor=False)
eigen, fc = zeilen(w.eigen_pfad), zeilen(w.fc_pfad)
check("B FOXhome rechnet aus seinem eigenen Zeiger weiter (0,1 kWh), FOXcores Zeile verwirft den Sprung",
      abs(eigen[iso(slot)]["grid_import_kwh"] - 0.1) < 1e-9 and fc[iso(slot)]["grid_import_kwh"] is None,
      f"{eigen[iso(slot)]['grid_import_kwh']} {fc[iso(slot)]['grid_import_kwh']}")

# --- B4: Neustart: keine zweite Uebergabe (bis Stufe 2d, Schritt 8 nach B3, dem Wechsel vom Schatten zwischen FOXcores Takt und dem
# Vergleich; seitdem in der Welt von B1/B2) -----------------------------------------------------------------------------------
erste = dict(w.s.uebergabe)
w.neu()
slot += timedelta(minutes=15)
w.vorruecken(bezug=0.1)
w.fc_sql("UPDATE meter_cursor SET last_value_kwh = 0, last_seen_utc = ? WHERE entity_id = ?",
         iso(slot + timedelta(minutes=20)), f"grid_import_kwh:{BEZUG}")
w.takt(slot)
eigen = zeilen(w.eigen_pfad)
check("B Neustart: keine zweite Uebergabe (der Merker sagt uebernommen); FOXhome kennt die erste",
      w.s.uebergabe == erste and w.merker()["uebergabe"] == erste and w.s.eigene["takte"] == 1, f"{w.s.uebergabe} {erste}")
check("B Neustart: FOXcores neuerer Zeiger kommt nicht herueber, FOXhome rechnet seine 0,1 kWh",
      abs(eigen[iso(slot)]["grid_import_kwh"] - 0.1) < 1e-9, str(eigen[iso(slot)]))

# --- B5: ein Merker "schatten" (bis Stufe 2d, Schritt 8 setzte ihn der Rueckweg, Schalter aus): die Uebergabe noch einmal ----------
SV.EigeneDatei(w.eigen_pfad).merker_setzen(modus="schatten", schatten_seit=iso(slot))
w.neu()
slot += timedelta(minutes=15)
w.vorruecken()
w.takt(slot)
m = w.merker()
check("B Merker schatten aus der Zeit vor Schritt 8: die Uebergabe laeuft noch einmal (neue Zeit), danach rechnet FOXhome selbst",
      m.get("modus") == "uebernommen" and w.s.uebergabe is not None and w.s.uebergabe["um"] != erste["um"]
      and m.get("uebergabe") == w.s.uebergabe and w.s.eigene["takte"] == 1, f"{m} {erste}")

# --- B6: die Prognose-Quelle ---------------------------------------------------------------------------------------------
quelle = types.SimpleNamespace(last_forecast=None, nur_anzeige=False)
w = Welt(prognose_quelle=lambda: quelle)
alle_welten.append(w)
slot = slot_lokal(2026, 12, 3, 5, 30)
for _ in range(4):  # 05:30, 05:45, 06:00, 06:15
    lokal = (slot + timedelta(minutes=15)).astimezone(TZ)
    quelle.last_forecast = {"ok": True, "today": {"date": lokal.date().isoformat(), "energy_kwh": 7.7}}
    w.prognose.last_forecast = {"ok": True, "today": {"date": lokal.date().isoformat(), "energy_kwh": 5.0}}
    w.vorruecken()
    w.takt(slot)
    slot += timedelta(minutes=15)
check("B die Morgenprognose kommt aus der genannten Quelle, nicht aus FOXcores Objekt",
      tage(w.eigen_pfad).get("2026-12-03", {}).get("forecast_kwh") == 7.7 and tage(w.fc_pfad).get("2026-12-03", {}).get("forecast_kwh") == 5.0,
      f"{tage(w.eigen_pfad)} {tage(w.fc_pfad)}")
# die Quelle nur zur Anzeige (#296, die Plan-Prognose; bis Stufe 2d, Schritt 8 in tests/test_schatten_verlauf.py): ab 06:00 gemeldet,
# nicht gebucht
quelle_anz = types.SimpleNamespace(last_forecast={"ok": True, "today": {"date": "2026-12-03", "energy_kwh": 7.0}}, nur_anzeige=True)
w = Welt(prognose_quelle=lambda: quelle_anz)
alle_welten.append(w)
slot = slot_lokal(2026, 12, 3, 5, 45)
for _ in range(2):  # 05:45 und 06:00
    w.vorruecken()
    w.takt(slot)
    slot += timedelta(minutes=15)
check("B Quelle nur zur Anzeige (#296): ab 06:00 gemeldet (nur_anzeige), keine Morgenprognose gebucht, die Viertelstunden stehen",
      w.s.meldungen.get("nur_anzeige") == 1 and "2026-12-03" not in tage(w.eigen_pfad) and len(zeilen(w.eigen_pfad)) == 2
      and w.s.eigene["ausnahmen"] == 0, f"{w.s.meldungen} {tage(w.eigen_pfad)}")
quelle_anz.nur_anzeige = False
w.vorruecken()
w.takt(slot)
check("B danach eine Quelle fuer die Buchfuehrung: die Morgenprognose steht (06:15), keine neue Meldung",
      (tage(w.eigen_pfad).get("2026-12-03") or {}).get("forecast_kwh") == 7.0 and w.s.meldungen.get("nur_anzeige") == 1,
      f"{w.s.meldungen} {tage(w.eigen_pfad)}")


def quelle_kaputt():
    raise RuntimeError("Probe: Quelle antwortet nicht")


w = Welt(prognose_quelle=quelle_kaputt)
alle_welten.append(w)
slot = slot_lokal(2026, 12, 3, 7, 0)
for _ in range(2):
    w.vorruecken()
    w.takt(slot)
    slot += timedelta(minutes=15)
check("B antwortet die Quelle nicht: die Viertelstunde steht trotzdem, ohne Morgenprognose, ohne Ausnahme",
      len(zeilen(w.eigen_pfad)) == 2 and "2026-12-03" not in tage(w.eigen_pfad) and w.s.eigene["ausnahmen"] == 0 and w.s.rechenfehler == 0,
      f"{w.s.eigene} {tage(w.eigen_pfad)}")

# --- B7: eine Ausnahme im Kern (eine kaputte Prognose, wie FOXcore sie auch werfen liesse) -------------------------------
quelle_b7 = types.SimpleNamespace(last_forecast=["kaputt"], nur_anzeige=False)
w = Welt(prognose_quelle=lambda: quelle_b7)
alle_welten.append(w)
slot = slot_lokal(2026, 12, 3, 9, 0)
w.vorruecken()
w.takt(slot)
check("B Ausnahme im Kern: gezaehlt und in den letzten, die Zeile der Viertelstunde steht",
      w.s.eigene["ausnahmen"] == 1 and iso(slot) in zeilen(w.eigen_pfad)
      and any("AttributeError" in (e.get("ausnahme") or "") for e in w.s.letzte)
      and (w.s.letzter_takt or {}).get("ergebnis") == "ausnahme", f"{w.s.eigene} {list(w.s.letzte)}")
quelle_b7.last_forecast = {"ok": True, "today": {"date": "2026-12-03", "energy_kwh": 4.0}}
slot += timedelta(minutes=15)
w.vorruecken()
w.takt(slot)
check("B danach geht es weiter: keine neue Ausnahme, die Morgenprognose steht", w.s.eigene == {"takte": 2, "ausnahmen": 1, "ausgelassen": 0}
      and tage(w.eigen_pfad)["2026-12-03"]["forecast_kwh"] == 4.0 and (w.s.letzter_takt or {}).get("ergebnis") == "geschrieben",
      f"{w.s.eigene}")

# --- B8: ohne FOXcores Datei (nach der ESA) und mit einer kaputten ------------------------------------------------------
w = Welt(mit_foxcore_datei=False)
alle_welten.append(w)
slot = slot_lokal(2026, 12, 3, 11, 0)
for _ in range(2):
    w.vorruecken(bezug=0.1)
    w.takt(slot, fc=False)
    slot += timedelta(minutes=15)
eigen = zeilen(w.eigen_pfad)
check("B ohne FOXcores Datei: Uebergabe ohne FOXcore, der Merker steht; FOXhome rechnet selbst, nichts bei FOXcore angelegt",
      w.s.uebergabe is not None and w.s.uebergabe["foxcore"] is False and w.merker().get("modus") == "uebernommen"
      and not os.path.exists(w.fc_pfad) and w.s.rechenfehler == 0 and len(eigen) == 2
      and abs(eigen[iso(slot - timedelta(minutes=15))]["grid_import_kwh"] - 0.1) < 1e-9, f"{w.s.uebergabe} {w.s.fehler}")
w = Welt()
alle_welten.append(w)
with open(w.fc_pfad, "wb") as f:
    f.write(b"keine Datenbank " * 64)
slot = slot_lokal(2026, 12, 3, 12, 0)
w.vorruecken()
w.takt(slot, fc=False)
check("B kaputte FOXcore-Datei: die Uebergabe scheitert und wird gemeldet, der Merker bleibt offen, FOXhome rechnet trotzdem",
      w.s.rechenfehler == 1 and (w.s.fehler or "").startswith("Uebergabe:") and w.merker().get("modus") is None
      and w.s.uebergabe is None and w.s.eigene["takte"] == 1 and iso(slot) in zeilen(w.eigen_pfad), f"{w.s.fehler} {w.merker()}")
os.remove(w.fc_pfad)
w.fc.get_meter_cursor("-")
slot += timedelta(minutes=15)
w.vorruecken()
w.takt(slot)
check("B beim naechsten :03 laeuft die Uebergabe noch einmal und gelingt; der Fehler ist weg",
      w.merker().get("modus") == "uebernommen" and w.s.uebergabe is not None and w.s.fehler is None and w.s.rechenfehler == 1,
      f"{w.s.fehler} {w.merker()}")
# ein Fehler um :03 selbst (eine .storage/energy ohne UTF-8 wirft wie bei FOXcore): gezaehlt, beim naechsten :03 vorbei
w = Welt()
alle_welten.append(w)
energie = os.path.join(w.ordner, ".storage", "energy")
with open(energie, "wb") as f:
    f.write(b"\xff\xfe kein Text")
slot = slot_lokal(2026, 12, 3, 12, 30)
w.vorruecken()
w.takt(slot, fc=False)
check("B Fehler um :03 (.storage/energy ohne UTF-8): als Rechenfehler gezaehlt, mit dem Fehler; keine Uebergabe, nicht bereit, um :10 "
      "ausgelassen",
      w.s.rechenfehler == 1 and (w.s.fehler or "").startswith("UnicodeDecodeError") and w.merker() == {} and w.s.uebergabe is None
      and w.s.bereit is False and w.s.eigene == {"takte": 0, "ausnahmen": 0, "ausgelassen": 1} and zeilen(w.eigen_pfad) == {},
      f"{w.s.fehler} {w.s.eigene}")
with open(energie, "w", encoding="utf-8") as f:
    json.dump(ENERGIE, f)
slot += timedelta(minutes=15)
w.vorruecken()
w.takt(slot, fc=False)
check("B danach beim naechsten :03 die Uebergabe, der Fehler ist weg, FOXhome rechnet",
      w.merker().get("modus") == "uebernommen" and w.s.uebergabe is not None and w.s.fehler is None and w.s.rechenfehler == 1
      and w.s.bereit is True and iso(slot) in zeilen(w.eigen_pfad), f"{w.s.fehler} {w.merker()}")

# --- B9: gerade gestartet, :10 vor dem ersten :03 -----------------------------------------------------------------------
w = Welt()
alle_welten.append(w)
slot = slot_lokal(2026, 12, 3, 13, 0)
w.vorruecken()
w.takt(slot, vor=False, fc=False)
check("B gestartet nach :03: diese Viertelstunde ausgelassen (FOXhome kennt die Zaehler noch nicht), keine Zeile",
      w.s.eigene == {"takte": 0, "ausnahmen": 0, "ausgelassen": 1} and zeilen(w.eigen_pfad) == {}, f"{w.s.eigene}")
# zwei Schritte zugleich (bis Stufe 2d, Schritt 8 in tests/test_schatten_verlauf.py): laeuft noch einer, faellt :03 aus
w = Welt()
alle_welten.append(w)
slot = slot_lokal(2026, 12, 3, 13, 30)
w.vorruecken()
w.s._laeuft = True
w.takt(slot, fc=False)
check("BAU laeuft noch ein Schritt, faellt :03 aus: keine Uebergabe, nicht bereit, um :10 ausgelassen",
      w.s.uebergabe is None and w.merker() == {} and w.s.bereit is False and w.s.eigene == {"takte": 0, "ausnahmen": 0, "ausgelassen": 1},
      f"{w.s.uebergabe} {w.s.eigene}")
w.s._laeuft = False
slot += timedelta(minutes=15)
w.vorruecken()
w.takt(slot, fc=False)
check("BAU danach die Uebergabe beim naechsten :03, und FOXhome rechnet",
      w.merker().get("modus") == "uebernommen" and w.s.uebergabe is not None
      and w.s.eigene == {"takte": 1, "ausnahmen": 0, "ausgelassen": 1} and iso(slot) in zeilen(w.eigen_pfad),
      f"{w.s.uebergabe} {w.s.eigene}")

# --- B10: ein ganzer Tag: Uebergabe am Morgen, Mitternacht, der Istwert aus FOXhomes eigener Datei -----------------------
quelle_tag = types.SimpleNamespace(last_forecast=None, nur_anzeige=False)
w = Welt(prognose_quelle=lambda: quelle_tag)
alle_welten.append(w)
slot = slot_lokal(2026, 12, 4, 0, 0)


def sonne(slot_) -> float:
    stunde = (slot_ + timedelta(minutes=15)).astimezone(TZ).hour
    return 0.15 if 9 <= stunde < 15 else 0.0


def prognose_setzen(slot_):
    tag = (slot_ + timedelta(minutes=15)).astimezone(TZ).date().isoformat()
    quelle_tag.last_forecast = {"ok": True, "today": {"date": tag, "energy_kwh": 6.0}}
    w.prognose.last_forecast = {"ok": True, "today": {"date": tag, "energy_kwh": 6.0}}


while slot < slot_lokal(2026, 12, 4, 5, 0):  # FOXcore allein bis 05:00
    prognose_setzen(slot)
    w.vorruecken(a=sonne(slot), b=0.0)
    w.fc_takt(slot, slot + timedelta(minutes=15, seconds=10, microseconds=234567))
    slot += timedelta(minutes=15)
while slot < slot_lokal(2026, 12, 5, 0, 30):
    prognose_setzen(slot)
    w.vorruecken(a=sonne(slot), b=0.0)
    w.takt(slot)
    slot += timedelta(minutes=15)
te, tf = tage(w.eigen_pfad).get("2026-12-04") or {}, tage(w.fc_pfad).get("2026-12-04") or {}
von, bis = iso(slot_lokal(2026, 12, 4, 0, 0)), iso(slot_lokal(2026, 12, 5, 0, 0))
summe = sum(z["solar_kwh"] or 0.0 for s, z in zeilen(w.eigen_pfad).items() if von <= s < bis)
check("B ganzer Tag: FOXhomes Datei hat alle 96 Viertelstunden (20 aus der Uebergabe), der Istwert ist ihre Summe und gleich FOXcores",
      len([s for s in zeilen(w.eigen_pfad) if von <= s < bis]) == 96 and w.s.uebergabe["zeilen"] == 20
      and te.get("actual_kwh") is not None and abs(te["actual_kwh"] - summe) < 1e-9 and abs(summe - 0.15 * 24) < 1e-9
      and tf.get("actual_kwh") == te.get("actual_kwh"), f"{te} {tf} {summe} {w.s.uebergabe}")
check("B ganzer Tag: die Morgenprognose um 06:15 mit FOXhomes eigener Zeit, Wert wie FOXcores",
      te.get("forecast_kwh") == 6.0 and te.get("forecast_at_utc") == iso(slot_lokal(2026, 12, 4, 6, 15) + timedelta(seconds=10))
      and tf.get("forecast_kwh") == 6.0, f"{te} {tf}")
check("B ganzer Tag: jede eigene Zeile gleich FOXcores", not [s for s, z in zeilen(w.eigen_pfad).items()
                                                            if gleich_in(z, zeilen(w.fc_pfad).get(s) or {}, SPALTEN)])

# --- B11: spaete Rueckrufe (04.12.2026; bis Stufe 2d, Schritt 8 in tests/test_schatten_verlauf.py, Teil F) --------------------
# HA ruft den Zeitgeber mit der echten Zeit (helpers/event.py: "Fetch time again"), 50 bis 500 ms nach der vollen Sekunde; haengt die
# Schleife, steht dort die naechste Sekunde. Am 04.12. fehlte so zweimal die Lesung um :10 (02:30:10 und 05:30:10), und FOXhomes
# Zeile hatte keine Preise (zeitgeber.py).
ZG = importlib.import_module("custom_components.foxhome.zeitgeber")
p0 = datetime(2026, 12, 4, 2, 30, 10, tzinfo=TZ)
schritte = (SV.VOR_S, SV.LESEN_S)
check("F geplant: genau, 0,45 s spaet und 1,3 s spaet gilt der Schritt von :10; :04,2 ist :03; :56 ist :10; die Minute danach "
      "(:00,4) ist :10 der Minute davor; die Zeitzone bleibt",
      ZG.geplant(p0, schritte) == p0 and ZG.geplant(p0 + timedelta(microseconds=450000), schritte) == p0
      and ZG.geplant(p0 + timedelta(seconds=1, microseconds=300000), schritte) == p0
      and ZG.geplant(p0.replace(second=4, microsecond=200000), schritte) == p0.replace(second=3)
      and ZG.geplant(p0.replace(second=56), schritte) == p0
      and ZG.geplant(p0.replace(minute=31, second=0, microsecond=400000), schritte) == p0
      and ZG.geplant(p0, schritte).tzinfo is TZ)
w = Welt()
alle_welten.append(w)
slot = slot_lokal(2026, 12, 3, 14, 0)
for i in range(4):
    w.vorruecken()
    w.takt(slot, spaet=timedelta(seconds=1, microseconds=300000) if i % 2 else timedelta(microseconds=450000))
    slot += timedelta(minutes=15)
eigen, fc = zeilen(w.eigen_pfad), zeilen(w.fc_pfad)
check("F Rueckrufe 0,45 s und 1,3 s spaet (:03,45, :11,3 ...): jede Viertelstunde vorbereitet, gelesen und gerechnet, jede Zeile gleich "
      "FOXcores, auch die Preise",
      w.s.eigene == {"takte": 4, "ausnahmen": 0, "ausgelassen": 0} and len(eigen) == 4
      and not [s for s in eigen if gleich_in(eigen[s], fc.get(s) or {}, SPALTEN)]
      and all(z["fixed_price_ct_kwh"] == 29.46 and z["fixed_base_price_eur_month"] is not None for z in eigen.values()),
      f"{w.s.eigene} {len(eigen)}")

# =====================================================================================================================
# Teil C: S5 des Plans zum Abschalten von FOXcore (06.12.2026): die Zusammenfassung des Autos selbst (eigenes_auto)
# =====================================================================================================================
REGISTER, SCHIEBER = SV.AUTO_ZAEHLER_BOX, SV.AUTO_LADELEISTUNG


def box(wert, einheit="kWh"):
    """Der Lebenszaehler der Box (Energy Active Import Register), wie HA ihn fuehrt."""
    return A.Zustand(str(wert), {} if einheit is None else {"state_class": "total_increasing", "unit_of_measurement": einheit})


def schieber(grenze=11000):
    """FOXhomes Schieber der Ladeleistung (3b); sein max ist die eingestellte Grenze."""
    return A.Zustand("11000.0", {"min": 1380, "step": 230, "unit_of_measurement": "W"} | ({} if grenze is None else {"max": grenze}))


def lesen_aus(werte, gefragt=None):
    def lesen(eid):
        if gefragt is not None:
            gefragt.append(eid)
        return werte.get(eid)
    return lesen


def echt(kwh, grenze=11000):
    """FOXevvcs Zusammenfassung im echten Betrieb (ha_evvc): der Zaehler der Box, die drei anderen None."""
    return {"vehicle_mode": "real", "max_charging_power_w": grenze, "total_charged_kwh": kwh, "total_delivered_kwh": None,
            "total_grid_charged_kwh": None, "total_storage_charged_kwh": None}


def nahe(a, b) -> bool:
    return a is not None and b is not None and abs(a - b) < 1e-9


# --- C1: auto_eigen ------------------------------------------------------------------------------------------------------
gefragt = []
e = SV.auto_eigen(lesen_aus({REGISTER: box("420.743"), SCHIEBER: schieber()}, gefragt), SV.AUTO_ZAEHLER_BOX)
check("C auto_eigen: Modus real, die Grenze aus dem max des Schiebers, der Zaehler der Box in kWh, die drei anderen None; "
      "die Felder des Kerns in seiner Reihenfolge; gelesen nur die Box und der Schieber",
      e == echt(420.743) and tuple(e) == SV.AUTO_FELDER and set(gefragt) == {REGISTER, SCHIEBER}
      and REGISTER == "sensor.probe_charger_energy_active_import_register", f"{e} {gefragt}")
zaehler_faelle = {"Wh": (box("420743", "Wh"), 420.743), "kWh ganz": (box("421"), 421.0), "MWh": (box("0.420743", "MWh"), None),
                  "ohne Einheit": (box("420.743", None), None), "unavailable": (box("unavailable"), None),
                  "unknown": (box("unknown"), None), "kein Wert": (box("", "kWh"), None), "fehlt": (None, None)}
falsch = []
for name, (z, soll) in zaehler_faelle.items():
    werte = {SCHIEBER: schieber()} | ({} if z is None else {REGISTER: z})
    e = SV.auto_eigen(lesen_aus(werte), SV.AUTO_ZAEHLER_BOX)
    if not ((e["total_charged_kwh"] is None if soll is None else nahe(e["total_charged_kwh"], soll))
            and {k: v for k, v in e.items() if k != "total_charged_kwh"} == {k: v for k, v in echt(0).items() if k != "total_charged_kwh"}):
        falsch.append((name, e))
check("C auto_eigen: der Zaehler in kWh, Wh durch 1000; eine andere Einheit, keine, kein Wert oder keine Box: None (wie FOXevvc ohne "
      "Zaehler), der Rest bleibt", not falsch, str(falsch))
grenz_faelle = {"ohne Schieber": (None, None), "ohne max": (schieber(None), None), "max 7400": (schieber(7400), 7400.0),
                "max als Text": (schieber("3680"), 3680.0), "max kaputt": (schieber("viel"), None)}
falsch = []
for name, (n, soll) in grenz_faelle.items():
    werte = {REGISTER: box("420.743")} | ({} if n is None else {SCHIEBER: n})
    e = SV.auto_eigen(lesen_aus(werte), SV.AUTO_ZAEHLER_BOX)
    if not (e["max_charging_power_w"] == soll and e["vehicle_mode"] == "real" and e["total_charged_kwh"] == 420.743):
        falsch.append((name, e))
check("C auto_eigen: die Grenze ist das max des Schiebers (als Zahl), ohne Schieber oder max None (der Kern nimmt dann die Decke "
      "der Box)", not falsch, str(falsch))
check("C auto_eigen ohne alles: Modus real, sonst None (wie FOXevvc im echten Betrieb ohne Box)",
      SV.auto_eigen(lesen_aus({}), SV.AUTO_ZAEHLER_BOX) == echt(None, None)
      # seit Stufe 4c, drittem Teil: ohne das Teil Wallbox kein Zaehler, gefragt wird er dann nicht
      and SV.auto_eigen(lesen_aus({REGISTER: box("420.743"), SCHIEBER: schieber()}, gefragt_ohne := []), None) == echt(None)
      and gefragt_ohne == [SCHIEBER])

# --- C2: mit eigenes_auto, FOXcore laeuft noch (S7; bis Stufe 2d, Schritt 8 dazu der Vergleich je Lesung mit FOXevvc, C2 war
# auto_abweichend) -------------------------------------------------------------------------------------------------------------
w = Welt(eigenes_auto=True)
alle_welten.append(w)
stand = 420.743
w.evvc.last_summary = echt(stand)
w.hass.states.werte[REGISTER] = box(stand)
w.hass.states.werte[SCHIEBER] = schieber()
slot = slot_lokal(2026, 12, 6, 16, 0)
for _ in range(3):  # FOXcore allein: sein Zeiger group:ev_charged_kwh:real steht auf dem Zaehler der Box (gemessen am 06.12.)
    w.vorruecken()
    w.fc_takt(slot, slot + timedelta(minutes=15, seconds=10, microseconds=234567))
    slot += timedelta(minutes=15)
check("C FOXcores Zeiger des Autos im echten Betrieb steht auf dem Zaehler der Box",
      zeiger(w.fc_pfad).get("group:ev_charged_kwh:real", (None,))[0] == stand, str(zeiger(w.fc_pfad)))
laden = (0.0, 1.2, 2.5, 2.5, 0.8, 0.0)  # kWh je Viertelstunde; 2,5 kWh sind 10 kW, der Netzbezug traegt die Ladung (2,6 kWh)
erste_eigene = slot
for kwh in laden:
    stand = round(stand + kwh, 3)
    w.evvc.last_summary = echt(stand)
    w.hass.states.werte[REGISTER] = box(stand)
    w.vorruecken(bezug=0.1 + kwh)
    w.takt(slot)
    slot += timedelta(minutes=15)
eigen, fc = zeilen(w.eigen_pfad), zeilen(w.fc_pfad)
reihe = [eigen.get(iso(erste_eigene + timedelta(minutes=15 * i))) or {} for i in range(len(laden))]
check("C mit FOXcore: jede eigene Zeile gleich FOXcores, auch beim Laden mit 2,6 kWh Netzbezug (Deckel des echten Betriebs)",
      all(iso(erste_eigene + timedelta(minutes=15 * i)) in eigen for i in range(len(laden)))
      and not [s for s in eigen if s >= iso(erste_eigene) and gleich_in(eigen[s], fc.get(s) or {}, SPALTEN)], "")
check("C mit FOXcore: geladen je Viertelstunde wie der Zaehler der Box, der Netzanteil hoechstens der Netzbezug, abgegeben und "
      "Speicher leer (im echten Betrieb nicht aufgeschluesselt), ev_simulated 0",
      all(nahe(z.get("ev_charged_kwh"), kwh) and nahe(z.get("ev_grid_kwh"), min(kwh, z.get("grid_import_kwh") or 0.0))
          and z.get("ev_delivered_kwh") is None and z.get("ev_storage_kwh") is None and z.get("ev_simulated") == 0
          for z, kwh in zip(reihe, laden)) and nahe(reihe[2].get("grid_import_kwh"), 2.6), str(reihe[2]))
# FOXevvcs Zusammenfassung einen Takt alt: die Box zaehlt schon weiter
alt = stand
stand = round(stand + 1.0, 3)
w.hass.states.werte[REGISTER] = box(stand)
w.vorruecken(bezug=1.1)
w.takt(slot)
eigen, fc = zeilen(w.eigen_pfad), zeilen(w.fc_pfad)
check("C FOXevvc einen Takt alt: FOXhome bucht die Ladung aus dem Zaehler der Box in ihre Viertelstunde, FOXcore noch nicht",
      nahe(eigen[iso(slot)]["ev_charged_kwh"], 1.0) and nahe(fc[iso(slot)]["ev_charged_kwh"], 0.0)
      and nahe(eigen[iso(slot)]["ev_grid_kwh"], 1.0), f"{eigen[iso(slot)]['ev_charged_kwh']} {fc[iso(slot)]['ev_charged_kwh']}")
spaet = slot
slot += timedelta(minutes=15)
w.evvc.last_summary = echt(stand)  # FOXevvc holt auf
w.vorruecken()
w.takt(slot)
eigen, fc = zeilen(w.eigen_pfad), zeilen(w.fc_pfad)
geladen_e = sum(z["ev_charged_kwh"] or 0.0 for s, z in eigen.items() if s >= iso(spaet))
geladen_f = sum(z["ev_charged_kwh"] or 0.0 for s, z in fc.items() if s >= iso(spaet))
check("C danach holt FOXevvc auf: geladen ueber beide Viertelstunden in beiden Dateien 1,0 kWh",
      nahe(geladen_e, 1.0) and nahe(geladen_f, 1.0), f"{geladen_e} {geladen_f}")

# --- C3: ohne FOXcore (nach dem Abschalttag) ------------------------------------------------------------------------------
gegen = {}
for eigenes in (True, False):
    w = Welt(mit_foxcore_datei=False, eigenes_auto=eigenes)
    alle_welten.append(w)
    del w.hass.data["foxcore"]
    stand = 420.743
    w.hass.states.werte[SCHIEBER] = schieber()
    slot = slot_lokal(2026, 12, 6, 18, 0)
    for kwh in (0.0, 0.0, 2.5, 0.0):
        stand = round(stand + kwh, 3)
        w.hass.states.werte[REGISTER] = box(stand)
        w.vorruecken(bezug=0.1 + kwh)
        w.takt(slot, fc=False)
        slot += timedelta(minutes=15)
    gegen[eigenes] = (w, zeilen(w.eigen_pfad).get(iso(slot - timedelta(minutes=30))) or {})
w, z = gegen[True]
check("C ohne FOXcore mit eigenes_auto: die Ladeviertelstunde mit 2,5 kWh aus dem Zaehler der Box, dem Netzanteil und den 2,6 kWh "
      "Netzbezug (Deckel des echten Betriebs); ev_simulated 0; keine Meldung des Kerns",
      nahe(z.get("ev_charged_kwh"), 2.5) and nahe(z.get("ev_grid_kwh"), 2.5) and nahe(z.get("grid_import_kwh"), 2.6)
      and z.get("ev_delivered_kwh") is None and z.get("ev_storage_kwh") is None and z.get("ev_simulated") == 0
      and w.s.meldungen.get("unplausibel", 0) == 0, f"{z} {w.s.meldungen}")
w, z = gegen[False]
check("C Gegenprobe ohne FOXcore und ohne eigenes_auto: kein Auto, der Netzbezug der Ladeviertelstunde verworfen (Deckel 2 kWh) und "
      "gemeldet",
      z.get("ev_charged_kwh") is None and z.get("ev_grid_kwh") is None and z.get("grid_import_kwh") is None
      and z.get("ev_simulated") is None and w.s.meldungen.get("unplausibel", 0) >= 1, f"{z} {w.s.meldungen}")

# --- C4: der Wechsel (Einstellung umgestellt, FOXhome laedt neu), dann FOXcore aus ------------------------------------------
w = Welt(eigenes_auto=False)
alle_welten.append(w)
stand = 420.743
w.evvc.last_summary = echt(stand)
w.hass.states.werte[REGISTER] = box(stand)
w.hass.states.werte[SCHIEBER] = schieber()
slot = slot_lokal(2026, 12, 7, 10, 0)
for kwh in (0.0, 0.6):
    stand = round(stand + kwh, 3)
    w.evvc.last_summary = echt(stand)
    w.hass.states.werte[REGISTER] = box(stand)
    w.vorruecken(bezug=0.1 + kwh)
    w.takt(slot)
    slot += timedelta(minutes=15)
w.eigenes_auto = True
w.neu()
wechsel = slot
for kwh in (0.9, 0.5):
    stand = round(stand + kwh, 3)
    w.evvc.last_summary = echt(stand)
    w.hass.states.werte[REGISTER] = box(stand)
    w.vorruecken(bezug=0.1 + kwh)
    w.takt(slot)
    slot += timedelta(minutes=15)
eigen, fc = zeilen(w.eigen_pfad), zeilen(w.fc_pfad)
check("C nach dem Wechsel laeuft der Zeiger weiter: die erste Viertelstunde mit 0,9 kWh, gleich FOXcores",
      nahe(eigen[iso(wechsel)]["ev_charged_kwh"], 0.9) and not gleich_in(eigen[iso(wechsel)], fc[iso(wechsel)], SPALTEN),
      str(eigen[iso(wechsel)]))
del w.hass.data["foxcore"]  # FOXcore aus (S8)
aus = slot
for kwh in (0.7, 0.0):
    stand = round(stand + kwh, 3)
    w.hass.states.werte[REGISTER] = box(stand)
    w.vorruecken(bezug=0.1 + kwh)
    w.takt(slot, fc=False)
    slot += timedelta(minutes=15)
eigen = zeilen(w.eigen_pfad)
geladen = sum(z["ev_charged_kwh"] or 0.0 for s, z in eigen.items() if s >= iso(wechsel))
check("C FOXcore aus: FOXhome bucht weiter aus dem Zaehler der Box (0,7 kWh), seit dem Wechsel so viel wie die Box zaehlt",
      nahe(eigen[iso(aus)]["ev_charged_kwh"], 0.7) and nahe(geladen, 0.9 + 0.5 + 0.7), f"{eigen[iso(aus)]} {geladen}")

# --- C5: ohne eigenes_auto zaehlt FOXevvcs Zusammenfassung (bis Stufe 2d, Schritt 8 "die Schalter": im Schatten zaehlte eigenes_auto
# nicht) -------------------------------------------------------------------------------------------------------------------------
w = Welt(eigenes_auto=False)
alle_welten.append(w)
stand = 420.743
w.evvc.last_summary = echt(stand)
w.hass.states.werte[SCHIEBER] = schieber()
slot = slot_lokal(2026, 12, 7, 13, 0)
for kwh, kasten in ((0.0, "500.0"), (0.6, "999.0")):
    stand = round(stand + kwh, 3)
    w.evvc.last_summary = echt(stand)
    w.hass.states.werte[REGISTER] = box(kasten)
    w.vorruecken(bezug=0.1 + kwh)
    w.takt(slot)
    slot += timedelta(minutes=15)
z = zeilen(w.eigen_pfad).get(iso(slot - timedelta(minutes=15))) or {}
check("C ohne eigenes_auto: geladen aus FOXevvcs Zusammenfassung (0,6), nicht aus der Box", nahe(z.get("ev_charged_kwh"), 0.6), str(z))

# --- V13 ------------------------------------------------------------------------------------------------------------------
check("B V13: in keiner Welt ein Dienstaufruf oder ein Ereignis",
      all(x.hass.services.aufrufe == [] and x.hass.bus.gefeuert == [] for x in alle_welten))

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
