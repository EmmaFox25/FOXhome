"""Nachrechnen Baustein 6c (Stufe 2) auf dem Mac: aus der Lesung von der Anlage (werkzeuge/haus_speicher_recorder.py; das Werkzeug ist
seit Stufe 2e der Gliederung in Rente, zuletzt im Commit 3e04fe3; die Lesung bleibt).

Auf der Anlage rechnet FOXhomes Kern schon dort, wo die Prognose-Stunden noetig sind (Projektion), weil sie die Anlage nicht
verlassen. Mitgebracht werden die Viertelstunden von FOXcores Energieverlauf, jeder Wechsel von Hausmittel und Hausprofil in FOXdures
Zusammenfassung und eine Stichprobe der Bilanz. Diese beiden Teile rechnet FOXhomes Kern hier noch einmal (auch in
tests/test_haus_speicher.py, Teil C) - so bleibt das Nachrechnen pruefbar, wenn FOXcore abgeschaltet ist:
  H  Hausmittel und Hausprofil an jedem Wechsel, mit den bis dahin geschriebenen Viertelstunden (10 s nach ihrem Ende);
  B  Hausverbrauch und Einspeisung der Stichprobe, mit FOXcores eigenen Eingaengen dieses Takts (Zaehler, Vorlage, Solar- und
     Akkuleistung als ein Speicher mit den Summen).
"""

from __future__ import annotations

import bisect
import types
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import _haus_speicher_lauf as L

HS, HB = L.HS, L.HB
UTC = timezone.utc
SPALTEN = ("slot_start_utc", "grid_import_kwh", "grid_export_kwh", "solar_kwh", "battery_charge_kwh", "battery_discharge_kwh",
           "ev_charged_kwh", "ev_simulated")
SCHREIB_S = 10.0


class Verlauf:
    def __init__(self, zeilen: list) -> None:
        self.zeilen = [dict(zip(SPALTEN, z)) for z in zeilen]
        self.texte = [z["slot_start_utc"] for z in self.zeilen]
        self.verfuegbar = [(datetime.fromisoformat(t) + timedelta(minutes=15, seconds=SCHREIB_S)).timestamp() for t in self.texte]

    def bis(self, t: datetime) -> int:
        return bisect.bisect_right(self.verfuegbar, t.timestamp())


class Ablage:
    def __init__(self, verlauf: Verlauf, k: int) -> None:
        self.v, self.k = verlauf, k

    def query_range(self, start: datetime, end: datetime) -> list:
        a, b = start.astimezone(UTC).isoformat(), end.astimezone(UTC).isoformat()
        i, j = bisect.bisect_left(self.v.texte, a, 0, self.k), bisect.bisect_left(self.v.texte, b, 0, self.k)
        return [dict(z) for z in self.v.zeilen[i:j]]


def haus(verlauf: Verlauf, t: datetime, k: int | None = None, k_profil: int | None = None) -> tuple:
    """Hausmittel und -profil wie in FOXdures Zusammenfassung; k: so viele Viertelstunden sind geschrieben, k_profil: ein eigener Stand
    fuer die zweite Lesung (das Profil) - FOXdure liest beide mit getrennten Abfragen."""
    k = verlauf.bis(t) if k is None else k
    ce = HS._average_house_consumption_kw(Ablage(verlauf, k), t)
    prof = HS._hourly_consumption_profile_kw(Ablage(verlauf, k if k_profil is None else k_profil), t, ce)
    return HS._round(ce.avg_kw, 3), [HS._round(v, 3) for v in prof.profile_kw]


def nachrechnen(lesung: dict) -> Dict[str, Any]:
    L.zone_setzen("Europe/Berlin")
    verlauf = Verlauf(lesung["zeilen"])
    h = {"wechsel": 0, "gleich": 0, "spaeter_geschrieben": 0, "wettlauf": 0, "abweichungen": [], "mitte": 0, "mitte_gleich": 0,
         "mitte_spaeter": 0}
    wechsel = lesung["haus_wechsel"]
    for i, (ts, avg, prof) in enumerate(wechsel):
        t = datetime.fromtimestamp(ts, UTC)
        h["wechsel"] += 1
        ist = haus(verlauf, t)
        k = verlauf.bis(t)
        if [ist[0], ist[1]] == [avg, prof]:
            h["gleich"] += 1
            if i + 1 < len(wechsel):
                # die Mitte bis zum naechsten Wechsel: dort muss FOXcores Wert noch stehen
                mitte = datetime.fromtimestamp((ts + wechsel[i + 1][0]) / 2.0, UTC)
                km = verlauf.bis(mitte)
                h["mitte"] += 1
                if list(haus(verlauf, mitte)) == [avg, prof]:
                    h["mitte_gleich"] += 1
                elif km and list(haus(verlauf, mitte, km - 1)) == [avg, prof]:
                    h["mitte_spaeter"] += 1
                else:
                    h["abweichungen"].append({"ts": mitte.timestamp(), "mitte": True})
            continue
        if k and list(haus(verlauf, t, k - 1)) == [avg, prof]:
            h["spaeter_geschrieben"] += 1  # FOXcore schrieb die neueste Viertelstunde spaeter als 10 s nach ihrem Ende
        elif k and list(haus(verlauf, t, k - 1, k)) == [avg, prof]:
            h["wettlauf"] += 1  # FOXcore schrieb zwischen FOXdures zwei Abfragen: das Mittel ohne, das Profil mit der neuen Viertelstunde
        else:
            h["abweichungen"].append({"ts": ts, "foxcore": avg, "foxhome": ist[0]})
    b = {"zeilen": 0, "gleich": 0, "abweichungen": [], "netz_anders": 0, "mit_vorlage": 0, "einspeisung": 0}
    p1 = "sensor.probe_tasmota_ebz_power"
    entry = L.Eintrag({"foxdure": {"p1_meter_entity_id": p1, "zendure_source": "native"}})
    for ts, zaehler, vorlage, sonne, akku, haus_fc, einsp_fc, netz_fc in lesung["bilanz_stichprobe"]:
        if HB._number(haus_fc) is None:
            continue  # FOXcores Hausverbrauch ohne Wert (Neustart): auf der Anlage schon ausgenommen
        b["zeilen"] += 1
        zust = {"sensor.probe_ebz_hausverbrauch": vorlage}
        if zaehler is not None:
            zust[p1] = zaehler
        s_akku = HB._number(akku)
        geraet = {"serial": "summe", "solar_power_w": HB._number(sonne), "battery_discharge_w": s_akku,
                  "battery_charge_flow_w": None if s_akku is None else 0.0}
        daten = HB.HomeAssistantLiveData(L.Anbindung({k: v for k, v in zust.items() if v is not None}), entry,
                                         HB.Speicherliste([geraet])).takt(datetime.fromtimestamp(ts, UTC))
        fl = daten["energy_flow"]
        if fl["grid_power_w"] != HB._number(netz_fc):
            b["netz_anders"] += 1
        if fl["grid_power_w"] is None and fl["house_consumption_w"] is not None:
            b["mit_vorlage"] += 1
        h_fc, e_fc = HB._number(haus_fc), HB._number(einsp_fc)
        if e_fc:
            b["einspeisung"] += 1
        if HB.hausverbrauch_w(daten) == h_fc and HB.netzeinspeisung_w(daten) == e_fc:
            b["gleich"] += 1
        else:
            b["abweichungen"].append({"ts": ts, "haus": [h_fc, HB.hausverbrauch_w(daten)], "einspeisung": [e_fc, HB.netzeinspeisung_w(daten)]})
    return {"H": h, "B": b, "anlage": {k: lesung[k] for k in ("H", "P", "B")}}
