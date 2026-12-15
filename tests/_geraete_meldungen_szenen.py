"""Erzeugte Szenarien fuer die Gegenprobe der Meldungen (Baustein 5b): gezielte Szenen und Zufallslaeufe, beide aus Code (eine Saat
ergibt immer dasselbe Szenario; tests/test_geraete_meldungen.py erzeugt sie neu und prueft ihren Abdruck gegen die gespeicherte
Gegenprobe). Die Sonnenuntergaenge traegt die Gegenprobe ein (astral wie HA, Ort 0/0), sie stehen im Fall.

Szenen: Fertigmeldung (frueh, fertig, Ruecknahme, Ansage-Grenzen, Rundung, Kette mit allen Arten, ihre Knoepfe), Sperrbildschirm
(Schwall, Schonfrist, Neustart, Aussetzer, Handlauf, Merker von aussen, zu langer Merker, Geraetedauer, Spannen), Sonne morgen
(Abende mit jeder Bedingung, Sommer mit Sonnenuntergang, Knoepfe mit Zuordnung und Warteschlange).
"""
from __future__ import annotations

import hashlib
import json
import random
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import _geraete_meldungen_lauf as GL

BERLIN = ZoneInfo("Europe/Berlin")
UTC = timezone.utc
GERAETE = (GL.SP, GL.TR2, GL.WM1, GL.WM2)
NAMEN = {GL.SP: "Spuelmaschine", GL.TR2: "Trockner 2", GL.WM1: "Waschmaschine 1", GL.WM2: "Waschmaschine 2"}
OBJEKT = {k: k.split(".", 1)[1] for k in GERAETE}
PROGRAMME = {
    GL.SP: [{"id": "sp-02", "name": "auto 45-65", "gelernt_von_min": 95.4, "gelernt_bis_min": 101.5, "gelernte_zyklen": 3,
             "dauer_min_von": 90, "dauer_min_bis": 110},
            {"id": "sp-05", "name": "1h 65", "gelernt_von_min": 58.5, "gelernt_bis_min": 58.5, "gelernte_zyklen": 1, "dauer_min_von": 60,
             "dauer_min_bis": 60},
            {"id": "sp-07", "name": "Eco 50", "gelernt_von_min": None, "gelernt_bis_min": None, "gelernte_zyklen": 0, "dauer_min_von": 180,
             "dauer_min_bis": 225}],
    GL.WM1: [{"id": "wm1-05", "name": "Mix 30", "gelernt_von_min": 59.6, "gelernt_bis_min": 61.4, "gelernte_zyklen": 7, "dauer_min_von": 59,
              "dauer_min_bis": 59},
             {"id": "wm1-09", "name": "60", "gelernt_von_min": None, "gelernt_bis_min": None, "gelernte_zyklen": 0}],
    GL.WM2: [{"id": "wm2-04", "name": "Schnell/Mix", "gelernt_von_min": 44.5, "gelernt_bis_min": 46.5, "gelernte_zyklen": 2,
              "dauer_min_von": 44, "dauer_min_bis": 49}],
    GL.TR2: [{"id": "tr2-01", "name": "Schranktrocken", "gelernt_von_min": 120.0, "gelernt_bis_min": 150.0, "gelernte_zyklen": 5,
              "dauer_min_von": 110, "dauer_min_bis": 160}],
}


def ts(*a) -> float:
    return datetime(*a, tzinfo=BERLIN).timestamp()


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, UTC).isoformat(timespec="seconds")


def lage(**k) -> dict:
    l = {"laeuft_seit": None, "zustand": "bereit", "nachlauf": False, "programm_id": None, "programm_name": None, "dauer_quelle": None,
         "ende_erwartet": None, "stufe_text": "bereit", "start_geplant": None, "betriebsart": None, "stufe": "bereit",
         "sonne_morgen_tag": None}
    l.update(k)
    return l


def geraet(key, state="idle", programme=None, **k) -> dict:
    return {"device_key": key, "name": NAMEN[key], "state": state, "lage": lage(**k),
            "programme": PROGRAMME[key] if programme is None else programme}


def laeuft(key, seit, programm_id="sp-02", dauer_quelle="programm", ende=None, **k) -> dict:
    p = next((x for x in PROGRAMME[key] if x["id"] == programm_id), None)
    werte = dict(laeuft_seit=iso(seit), zustand="laeuft", programm_id=programm_id, programm_name=p["name"] if p else None,
                 dauer_quelle=dauer_quelle, ende_erwartet=iso(ende) if ende is not None else None, stufe="laeuft", stufe_text="läuft",
                 betriebsart="automatik")
    werte.update(k)
    return geraet(key, "running", **werte)


class Bau:
    """Ein Szenario Schritt fuer Schritt."""

    def __init__(self, name: str, start: float, konfig=None, geraete=None, merker=None, zuletzt=None, speicherladen=None, dosen=None):
        self.sz = {"name": name, "start": start, "ende": start, "konfig": GL.konfig_als_json(konfig or GL.konfig_anlage()), "sonne": [],
                   "anfang": {"geraete": geraete, "dosen": dosen if dosen is not None else {k: "off" for k in GERAETE},
                              "speicherladen": speicherladen, "merker": merker or {}, "zuletzt": zuletzt},
                   "schritte": []}
        self.stand = {k: geraet(k) for k in GERAETE}
        if isinstance(geraete, list):
            for g in geraete:
                if isinstance(g, dict) and g.get("device_key") in self.stand:
                    self.stand[g["device_key"]] = g

    def _s(self, t, *rest):
        self.sz["schritte"].append([t, *rest])
        self.sz["ende"] = max(self.sz["ende"], t + 120.0)

    def geraete(self, t, *neu, liste=None):
        for g in neu:
            self.stand[g["device_key"]] = g
        self._s(t, "geraete", liste if liste is not None else [self.stand[k] for k in GERAETE])

    def weg(self, t):
        self._s(t, "geraete", None)

    def dose(self, t, key, z):
        self._s(t, "dose", key, z)

    def ereignis(self, t, typ, daten, benutzer=None):
        self._s(t, "ereignis", typ, daten, benutzer)

    def merker(self, t, name, wert):
        self._s(t, "merker", name, wert)

    def speicher(self, t, attr):
        self._s(t, "speicherladen", attr)

    def neustart(self, t, dauer=30.0):
        self._s(t, "stopp")
        self._s(t + dauer, "start")

    def bis(self, t):
        self.sz["ende"] = max(self.sz["ende"], t)
        return self

    def fertig(self) -> dict:
        return self.sz


def abdruck(sz: dict) -> str:
    """Abdruck eines Szenarios ohne die Sonnenuntergaenge (die traegt die Gegenprobe ein)."""
    ohne = {k: v for k, v in sz.items() if k != "sonne"}
    return hashlib.sha256(json.dumps(ohne, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:16]


def merker_von(key):
    k = GL.konfig_anlage()
    return next(s.merker for s in k.sperr if s.geraet == key)


def basis_von(key):
    k = GL.konfig_anlage()
    return next(s.basis for s in k.sperr if s.geraet == key)


FRUEH, FERTIG, KETTE, KNOPF = GL.M.EREIGNIS_FRUEH, GL.M.EREIGNIS_FERTIG, GL.M.EREIGNIS_KETTE, GL.M.KNOPF_EREIGNIS


# --------------------------------------------------------------------------------------------------------------
# Gezielte Szenen
# --------------------------------------------------------------------------------------------------------------
def szene_fertig() -> dict:
    t0 = ts(2026, 11, 20, 6, 50)
    b = Bau("szene_fertig", t0)
    t = t0 + 60
    b.ereignis(t, FRUEH, {"device_key": GL.SP, "erkannt": True, "programm_name": "auto 45-65", "dauer_min": 58.5})  # vor 07:00: still
    b.ereignis(t + 100, FERTIG, {"device_key": GL.SP, "frueh_gemeldet": True, "programm_name": "auto 45-65", "dauer_min": 61.2})
    b.ereignis(ts(2026, 11, 20, 6, 59, 59) + 0.9, FERTIG, {"device_key": GL.WM1, "frueh_gemeldet": False, "programm_name": "Mix 30",
                                                         "dauer_min": 59.5})
    b.ereignis(ts(2026, 11, 20, 7, 0, 0), FERTIG, {"device_key": GL.WM2, "programm_name": "Schnell/Mix", "dauer_min": 0.4999})
    b.ereignis(ts(2026, 11, 20, 7, 5), FRUEH, {"device_key": GL.TR2, "erkannt": False})  # Ruecknahme
    b.ereignis(ts(2026, 11, 20, 7, 6), FRUEH, {"device_key": GL.TR2, "erkannt": True, "programm_name": ""})  # ohne Zusatz
    b.ereignis(ts(2026, 11, 20, 7, 7), FRUEH, {"device_key": GL.TR2, "programm_name": "Schranktrocken", "dauer_min": None})  # wirft
    b.ereignis(ts(2026, 11, 20, 7, 8), FERTIG, {"device_key": GL.SP, "programm_name": "1h 65", "dauer_min": "57,5"})  # wirft
    b.ereignis(ts(2026, 11, 20, 7, 9), FERTIG, {"device_key": GL.SP, "programm_name": "1h 65", "dauer_min": "57.5"})
    b.ereignis(ts(2026, 11, 20, 7, 10), FERTIG, {"device_key": GL.SP, "trocknen": None, "naechste_ladung": None, "programm_name": None})
    b.ereignis(ts(2026, 11, 20, 7, 11), FERTIG, {"device_key": GL.WM1, "trocknen": "tr2-01", "programm_name": "Mix 30", "dauer_min": 60})
    b.ereignis(ts(2026, 11, 20, 7, 12), FERTIG, {"device_key": GL.TR2, "naechste_ladung": False})
    b.ereignis(ts(2026, 11, 20, 7, 13), FERTIG, {"device_key": "switch.unbekannt"})
    b.ereignis(ts(2026, 11, 20, 7, 14), FERTIG, {"geraet": GL.SP})
    b.ereignis(ts(2026, 11, 20, 21, 59, 59) + 0.999, FRUEH, {"device_key": GL.WM2, "erkannt": True})
    b.ereignis(ts(2026, 11, 20, 22, 0, 0), FRUEH, {"device_key": GL.WM2, "erkannt": True, "programm_name": 40, "dauer_min": 44})
    b.ereignis(ts(2026, 11, 20, 23, 30), FERTIG, {"device_key": GL.SP, "frueh_gemeldet": False, "programm_name": "Eco 50", "dauer_min": 199.5})
    return b.fertig()


def szene_ruecknahme_text() -> dict:
    k = GL.konfig_anlage()
    f = list(k.fertig)
    f[0] = GL.M.Fertigmeldung(**{**f[0].__dict__, "ruecknahme_text": "Doch noch nicht fertig", "tablets": (), "programm_anhaengen": False})
    k = GL.M.Konfiguration(tuple(f), k.sperr, k.sonne)
    t0 = ts(2026, 11, 21, 12, 0)
    b = Bau("szene_ruecknahme_text", t0, konfig=k)
    b.ereignis(t0 + 10, FRUEH, {"device_key": GL.SP, "erkannt": True, "programm_name": "1h 65", "dauer_min": 58})
    b.ereignis(t0 + 70, FRUEH, {"device_key": GL.SP, "erkannt": False})
    b.ereignis(t0 + 130, FRUEH, {"device_key": GL.SP, "erkannt": 0})
    b.ereignis(t0 + 190, FERTIG, {"device_key": GL.SP, "frueh_gemeldet": "nein"})
    return b.fertig()


def szene_kette() -> dict:
    t0 = ts(2026, 11, 22, 21, 30)
    b = Bau("szene_kette", t0)
    w1 = GL.WM1
    arten = [
        {"art": "umladen", "anlass": "trocknerende", "name": "Waschmaschine 1", "programm_name": "Schranktrocken", "strom_bis": iso(t0 + 3600)},
        {"art": "umladen", "name": "Waschmaschine 1", "programm_id": "tr2-01", "strom_bis": iso(t0 + 1800)},
        {"art": "umladen", "name": "Waschmaschine 1"},
        {"art": "wartet", "name": "Waschmaschine 1", "trockner_ende": iso(t0 + 5000), "programm_name": "Schranktrocken"},
        {"art": "wartet", "name": "Waschmaschine 1"},
        {"art": "verbraucht", "name": "Waschmaschine 1", "trockner_start": iso(t0 + 600), "mit": ["Waschmaschine 2"], "war_dran": False},
        {"art": "verbraucht", "name": "Waschmaschine 1", "trockner_start": iso(t0 + 600), "mit": [], "war_dran": True},
        {"art": "verbraucht", "name": "Waschmaschine 1", "trockner_start": iso(t0 + 600), "mit": "WM2"},
        {"art": "verfallen", "name": "Waschmaschine 1", "nass_seit": iso(t0 - 4000), "frist_min": 60},
        {"art": "verfallen", "name": "Waschmaschine 1", "nass_seit": iso(t0 - 4000), "frist_min": 59.9},
        {"art": "verfallen", "name": "Waschmaschine 1", "nass_seit": iso(t0 - 4000)},  # frist_min fehlt: wirft
        {"art": "beendet"}, {"art": "zurueck"}, {"art": "neu", "name": "X"},
        {"art": "umladen", "name": "Waschmaschine 1", "strom_bis": "kaputt"},  # wirft
    ]
    for i, d in enumerate(arten):
        b.ereignis(t0 + 60 * (i + 1), KETTE, {"device_key": w1, **d})
    t = t0 + 60 * (len(arten) + 1)
    b.ereignis(t, KETTE, {"device_key": GL.WM2, "art": "umladen", "name": "Waschmaschine 2", "programm_name": "Schranktrocken"})
    # die Knoepfe dieser Meldungen und fremde
    for j, aktion in enumerate(["FOXPLUGS_NICHT_TROCKNEN_" + OBJEKT[w1], "FOXPLUGS_DANACH_TROCKNEN_" + OBJEKT[w1],
                                "FOXPLUGS_NICHT_TROCKNEN_" + OBJEKT[GL.WM2], "FOXPLUGS_NICHT_TROCKNEN_", "foxplugs_nicht_trocknen_" + OBJEKT[w1],
                                "FOXPLUGS_SONNE_NEIN"]):
        b.ereignis(t + 30 + 20 * j, KNOPF, {"action": aktion, "sourceDeviceID": GL.P_GERAET[j % 2]}, GL.P_BENUTZER[j % 2])
    b.ereignis(t + 200, KNOPF, {"reply_text": "x"})
    b.ereignis(t + 220, KNOPF, {"action": 5})
    return b.fertig()


def szene_sperr_grundlauf() -> dict:
    """Start mit Uhr, Nachlauf, zwei Enden; Programm- und Geraetedauer; Spannen."""
    t0 = ts(2026, 11, 23, 10, 0)
    b = Bau("szene_sperr_grundlauf", t0, geraete=[geraet(k) for k in GERAETE])
    sp = GL.SP
    s = t0 + 30
    b.geraete(s, laeuft(sp, s, "sp-02", ende=s + 6000))
    b.dose(s + 0.1, sp, "on")
    b.geraete(s + 1200, laeuft(sp, s, "sp-02", ende=s + 6000, nachlauf=True))  # Nachlauf mit Programmdauer
    b.ereignis(s + 1300, FERTIG, {"device_key": sp, "frueh_gemeldet": False, "programm_name": "auto 45-65", "dauer_min": 21.7})
    b.geraete(s + 1300.2, geraet(sp))
    b.dose(s + 1300.3, sp, "off")
    # Waschmaschine 1 mit Geraetedauer (keine Uhr, Nachlauf ohne Push), Waschmaschine 2 ohne Programm (Dauer unbekannt)
    s2 = t0 + 2000
    b.geraete(s2, laeuft(GL.WM1, s2, "wm1-05", dauer_quelle="geraet", ende=s2 + 3600))
    b.geraete(s2 + 400, laeuft(GL.WM1, s2, "wm1-05", dauer_quelle="geraet", ende=s2 + 3600, nachlauf=True))
    b.geraete(s2 + 500, laeuft(GL.WM2, s2 + 500, "wm2-xx", dauer_quelle="hand", ende=s2 + 400))  # Ende schon vorbei: keine Uhr
    b.geraete(s2 + 900, geraet(GL.WM1, "idle"))
    b.geraete(s2 + 1500, geraet(GL.WM2, "idle"), laeuft(GL.TR2, s2 + 1500, "tr2-01", ende=s2 + 9000, programm_name=None))
    b.geraete(s2 + 1900, laeuft(GL.SP, s2 + 1900, "sp-05", ende=s2 + 5500), laeuft(GL.WM1, s2 + 1900, "wm1-09", ende=s2 + 5000))
    b.geraete(s2 + 2600, laeuft(GL.SP, s2 + 1900, "sp-07", dauer_quelle="programm", ende=s2 + 15000))
    b.geraete(s2 + 4000, *(geraet(k) for k in GERAETE))
    return b.fertig()


def szene_sperr_schwall() -> dict:
    """Schwaelle gegen restart: Start und Beginn getrennt, Flattern binnen 3 s, Ende und neuer Start binnen der Schonfrist."""
    t0 = ts(2026, 11, 24, 8, 0)
    b = Bau("szene_sperr_schwall", t0, geraete=[geraet(k) for k in GERAETE])
    sp = GL.SP
    s = t0 + 10
    b.geraete(s, geraet(sp, "running", zustand="laeuft", stufe_text="läuft von Hand"))  # Handlauf: nur start
    b.geraete(s + 1.0, laeuft(sp, s, "sp-02", ende=s + 6000))  # beginn 1 s spaeter (restart)
    for i in range(12):  # Attribute wechseln, die Vorlagen nicht
        b.geraete(s + 1.2 + 0.2 * i, laeuft(sp, s, "sp-02", ende=s + 6000 + i))
    b.geraete(s + 20, geraet(sp))  # ende_still
    b.geraete(s + 21, laeuft(sp, s + 21, "sp-05", ende=s + 3600))  # gleich wieder (Schonfrist, Kennung jung)
    b.geraete(s + 40, laeuft(sp, s + 21, "sp-05", ende=s + 3600, nachlauf=True))  # nachlauf in der Schonfrist
    b.geraete(s + 50, laeuft(sp, s + 21, "sp-05", ende=s + 3600, nachlauf=False))
    b.geraete(s + 55, laeuft(sp, s + 21, "sp-05", ende=s + 3600, nachlauf=True))
    b.geraete(s + 90, geraet(sp))
    b.ereignis(s + 91, FERTIG, {"device_key": sp, "frueh_gemeldet": True})
    b.geraete(s + 92, laeuft(sp, s + 92, "sp-02", ende=s + 6000))
    b.geraete(s + 92.5, geraet(sp))
    b.geraete(s + 93, laeuft(sp, s + 93, "sp-02", ende=s + 6000))
    b.geraete(s + 400, geraet(sp))
    return b.fertig()


def szene_sperr_neustart() -> dict:
    """Neustart mitten im Lauf (Kennung aus dem Merker gilt weiter), nach 8 h (neue Kennung), im Leerlauf mit und ohne Merker,
    Status fehlt beim Start, Merker von aussen."""
    t0 = ts(2026, 11, 25, 9, 0)
    sp, w1 = GL.SP, GL.WM1
    b = Bau("szene_sperr_neustart", t0, geraete=[geraet(k) for k in GERAETE],
            merker={merker_von(GL.TR2): basis_von(GL.TR2) + "_" + str(int(t0 - 7200)), merker_von(GL.WM2): "fremd_123"})
    s = t0 + 60
    b.geraete(s, laeuft(sp, s, "sp-02", ende=s + 9000))
    b.neustart(s + 600)  # mitten im Lauf
    b.neustart(s + 1200, dauer=10)
    b.geraete(s + 1300, geraet(sp))
    b.geraete(s + 1400, laeuft(w1, s + 1400, "wm1-05", ende=s + 1400 + 40000))
    b.neustart(s + 1400 + 8 * 3600 + 100)  # Kennung ueber 8 h alt
    b.geraete(s + 1400 + 8 * 3600 + 400, geraet(w1))
    b.weg(s + 40000)
    b.neustart(s + 40010, dauer=20)  # Status fehlt beim Start
    b.geraete(s + 40040, *(geraet(k) for k in GERAETE))
    b.merker(s + 40100, merker_von(sp), basis_von(sp) + "_" + str(int(s + 40300)))  # aus der Zukunft
    b.geraete(s + 40150, laeuft(sp, s + 40150, "sp-02", ende=s + 49000))
    b.merker(s + 40500, merker_von(sp), basis_von(sp) + "_" + str(int(s + 40150 - 70)))  # vor dem Beginn (mehr als 60 s)
    b.neustart(s + 40600)
    b.merker(s + 41000, merker_von(sp), basis_von(sp) + "_" + str(int(s + 40150 - 50)))  # vor dem Beginn, im Spiel
    b.neustart(s + 41100)
    b.merker(s + 41500, merker_von(sp), "x" * 101)  # zu lang: set_value warnt nur
    b.merker(s + 41510, merker_von(sp), basis_von(sp) + "_" + str(int(s + 41500)) + "\n")
    b.neustart(s + 41600)
    b.geraete(s + 42000, geraet(sp))
    return b.fertig()


def szene_sperr_aussetzer() -> dict:
    """FOXplugs' Status faellt aus (unavailable) und kommt wieder: die Flanken feuern neu."""
    t0 = ts(2026, 11, 26, 14, 0)
    sp = GL.SP
    b = Bau("szene_sperr_aussetzer", t0, geraete=[geraet(k) for k in GERAETE])
    s = t0 + 20
    b.geraete(s, laeuft(sp, s, "sp-02", ende=s + 6000))
    b.weg(s + 1.5)  # binnen der 3 s
    b.geraete(s + 2.0, laeuft(sp, s, "sp-02", ende=s + 6000))
    b.weg(s + 30)  # in der Schonfrist
    b.geraete(s + 31, laeuft(sp, s, "sp-02", ende=s + 6000))
    b.weg(s + 300)  # spaeter
    b.geraete(s + 400, laeuft(sp, s, "sp-02", ende=s + 6000))
    b.geraete(s + 500, liste=[])  # leere Liste
    b.geraete(s + 600, laeuft(sp, s, "sp-02", ende=s + 6000))
    b.geraete(s + 700, liste=[{"device_key": sp, "name": "kaputt", "lage": None}, "Text", 5])
    b.geraete(s + 800, laeuft(sp, s, "sp-02", ende=s + 6000))
    b.geraete(s + 900, liste=[{"device_key": sp, "state": "running", "lage": {"zustand": "laeuft"}}])  # ohne laeuft_seit
    b.geraete(s + 1000, liste=[{"device_key": sp, "state": "running", "lage": {"laeuft_seit": None}}])
    b.geraete(s + 1100, geraet(sp))
    return b.fertig()


def szene_sperr_merker_lang() -> dict:
    """Eine Basis, mit der die Kennung ueber 100 Zeichen kommt: set_value warnt nur, der Blueprint haelt an, keine Karte."""
    k = GL.konfig_anlage()
    s = list(k.sperr)
    s[0] = GL.M.Sperrbildschirm(**{**s[0].__dict__, "basis": "b" * 95})
    s[1] = GL.M.Sperrbildschirm(**{**s[1].__dict__, "titel": ""})
    s[2] = GL.M.Sperrbildschirm(**{**s[2].__dict__, "merker_max": 30})
    k = GL.M.Konfiguration(k.fertig, tuple(s), k.sonne)
    t0 = ts(2026, 11, 27, 11, 0)
    b = Bau("szene_sperr_merker_lang", t0, konfig=k, geraete=[geraet(x) for x in GERAETE])
    b.geraete(t0 + 10, laeuft(GL.SP, t0 + 10, "sp-02", ende=t0 + 6000))
    b.geraete(t0 + 20, laeuft(GL.TR2, t0 + 20, "tr2-01", ende=t0 + 9000))
    b.geraete(t0 + 30, laeuft(GL.WM1, t0 + 30, "wm1-05", ende=t0 + 9000))
    b.geraete(t0 + 900, *(geraet(x) for x in GERAETE))
    return b.fertig()


def _speicher(t_ab, t_bis, kwh):
    return {"ueberschuss_ab": None if t_ab is None else iso(t_ab), "ueberschuss_bis": None if t_bis is None else iso(t_bis),
            "ueberschuss_kwh": kwh}


def szene_sonne_abende() -> dict:
    """Abende mit jeder Bedingung von "anbieten"; der Sonnenuntergang (Ort 0/0) liegt im Winter vor 19:55."""
    tag = ts(2026, 11, 28, 18, 0)
    frei = [geraet(k) for k in GERAETE]
    b = Bau("szene_sonne_abende", tag, geraete=frei)

    def morgen(d, h):  # d ist 18:00 eines Tages
        return d + 6 * 3600 + h * 3600

    d = [tag + n * 86400 for n in range(8)]
    b.speicher(d[0] + 60, _speicher(morgen(d[0], 11), morgen(d[0], 15), 3.45))  # 28.: fragt um 20:00
    b.speicher(d[1] + 60, _speicher(d[1] + 2 * 3600, d[1] + 3 * 3600, 3.0))  # 29.: Fenster heute
    b.speicher(d[2] + 60, _speicher(morgen(d[2], 11), morgen(d[2], 15), 1.94))  # 30.: unter 2 kWh
    b.speicher(d[3] + 60, _speicher(morgen(d[3], 11), morgen(d[3], 15), "2"))  # 01.: Text "2" reicht
    b.geraete(d[4] + 60, laeuft(GL.SP, d[4], "sp-02", ende=d[4] + 9000), geraet(GL.WM1, "armed"),
              geraet(GL.WM2, "idle", start_geplant=iso(d[4] + 50000)))  # 02.: keine Maschine frei
    b.speicher(d[4] + 61, _speicher(morgen(d[4], 11), morgen(d[4], 15), 4.0))
    b.geraete(d[5] + 60, *(geraet(k) for k in GERAETE))
    b.speicher(d[5] + 61, _speicher(morgen(d[5], 11), None, 4.0))  # 03.: bis fehlt, der Lauf wirft, last_triggered steht
    b.speicher(d[5] + 3 * 3600, _speicher(morgen(d[5], 11), morgen(d[5], 13), 4.0))
    b.speicher(d[6] + 60, None)  # 04.: keine Projektion
    b.speicher(d[7] + 60, _speicher(morgen(d[7], 10), morgen(d[7], 14), 2.05))  # 05.: fragt, dann Neustart
    b.neustart(d[7] + 2 * 3600 + 10)
    b.speicher(d[7] + 2 * 3600 + 100, _speicher(morgen(d[7], 10), morgen(d[7], 14), 2.06))
    return b.bis(d[7] + 5 * 3600).fertig()


def szene_sonne_sommer() -> dict:
    """Sommerabende: das Fenster liegt um 20:00 noch heute, morgen erst nach Sonnenuntergang + 15 min."""
    t0 = ts(2026, 6, 20, 19, 0)
    b = Bau("szene_sonne_sommer", t0, geraete=[geraet(k) for k in GERAETE], zuletzt=ts(2026, 6, 19, 20, 0, 0))
    b.speicher(t0 + 60, _speicher(t0 + 1800, t0 + 3000, 2.5))  # heute
    b.speicher(t0 + 3600 + 300, _speicher(t0 + 86400 - 9 * 3600, t0 + 86400 - 5 * 3600, 2.5))  # 20:05: morgen
    d2 = t0 + 86400
    b.speicher(d2 + 60, _speicher(d2 + 86400 - 9 * 3600, d2 + 86400 - 5 * 3600, 5.25))  # schon um 20:00 morgen
    return b.bis(d2 + 4 * 3600).fertig()


def szene_knopf() -> dict:
    """Knoepfe von "anbieten": Zuordnung ueber Benutzer und Geraet, Warteschlange (max 3), Bestaetigung am Geraet nach 6 s."""
    t0 = ts(2026, 11, 29, 20, 1)
    sp, w1, w2 = GL.SP, GL.WM1, GL.WM2
    b = Bau("szene_knopf", t0, geraete=[geraet(k) for k in GERAETE])
    u0 = GL.P_BENUTZER[0]
    u0_strich = u0[:8] + "-" + u0[8:12] + "-" + u0[12:]
    b.ereignis(t0 + 10, KNOPF, {"action": "FOXPLUGS_SONNE_SPUELMASCHINE"}, u0)
    b.geraete(t0 + 13, geraet(sp, "armed", programm_id="sp-05", betriebsart="sonne_morgen", stufe="gewaehlt",
                               sonne_morgen_tag=datetime.fromtimestamp(t0 + 86400, BERLIN).strftime("%Y-%m-%d")))
    b.dose(t0 + 13.5, sp, "on")
    b.ereignis(t0 + 60, KNOPF, {"action": "FOXPLUGS_SONNE_WM1", "sourceDeviceID": GL.P_GERAET[1]}, None)
    b.geraete(t0 + 62, geraet(w1, "scheduled", programm_id="wm1-05", betriebsart="sonne_morgen", stufe="geplant",
                               sonne_morgen_tag=datetime.fromtimestamp(t0, BERLIN).strftime("%Y-%m-%d")))
    b.ereignis(t0 + 120, KNOPF, {"action": "FOXPLUGS_SONNE_WM2", "sourceDeviceID": "unbekannt"}, "fremd")
    b.ereignis(t0 + 180, KNOPF, {"action": "FOXPLUGS_SONNE_WM2"}, u0_strich)
    # vier Knoepfe binnen 6 s: drei laufen nacheinander, der vierte faellt weg
    for i in range(4):
        b.ereignis(t0 + 300 + i, KNOPF, {"action": ["FOXPLUGS_SONNE_SPUELMASCHINE", "FOXPLUGS_SONNE_WM1", "FOXPLUGS_SONNE_WM2",
                                                    "FOXPLUGS_SONNE_WM1"][i], "sourceDeviceID": GL.P_GERAET[0]}, None)
    b.dose(t0 + 303, sp, "off")
    b.geraete(t0 + 304, geraet(sp, "idle", programm_id="sp-05", betriebsart="sonne_morgen", stufe="wartet"))
    b.ereignis(t0 + 400, KNOPF, {"action": "FOXPLUGS_SONNE_SPUELMASCHINE", "sourceDeviceID": ["liste"]}, None)  # wirft
    b.ereignis(t0 + 420, KNOPF, {"action": "FOXPLUGS_SONNE_NEIN"}, u0)
    b.weg(t0 + 500)
    b.ereignis(t0 + 501, KNOPF, {"action": "FOXPLUGS_SONNE_WM2"}, u0)
    b.neustart(t0 + 503, dauer=5)  # Neustart in der Wartezeit
    return b.fertig()


def szene_luecken() -> dict:
    """Grenzen, die die Mutationsprobe fand: Karte 7,5 h alt, Kette um 21:59:30, Nachlauf als Text, ein Geraet doppelt in der Liste,
    Programmname "None" mit Uhr (Meldung ohne Text: notify weist sie ab), Titel leer und Name None, ein Handy ohne Dienstnamen."""
    k = GL.konfig_anlage()
    sl = list(k.sperr)
    sl[1] = GL.M.Sperrbildschirm(**{**sl[1].__dict__, "titel": ""})
    fl = list(k.fertig)
    fl[1] = GL.M.Fertigmeldung(**{**fl[1].__dict__, "handys": (GL.P_HANDY[0], "notify", GL.P_HANDY[1])})
    k = GL.M.Konfiguration(tuple(fl), tuple(sl), k.sonne)
    t0 = ts(2026, 11, 30, 13, 0)
    b = Bau("szene_luecken", t0, konfig=k, geraete=[geraet(x) for x in GERAETE])
    s1 = t0 + 20
    b.geraete(s1, laeuft(GL.SP, s1, "sp-02", ende=s1 + 40000))
    b.neustart(s1 + 7.5 * 3600)  # Kennung 7,5 h alt: gilt noch
    b.geraete(s1 + 7.6 * 3600, geraet(GL.SP))
    t1 = ts(2026, 11, 30, 21, 59, 30)
    b.ereignis(t1, KETTE, {"device_key": GL.WM1, "art": "umladen", "name": "Waschmaschine 1"})
    b.ereignis(t1 + 1, FERTIG, {"device_key": GL.WM1, "programm_name": "Mix 30", "dauer_min": 60})
    t2 = t1 + 600
    b.geraete(t2, laeuft(GL.WM2, t2, "wm2-04", ende=t2 + 5000, nachlauf="nein"))
    b.geraete(t2 + 100, laeuft(GL.WM2, t2, "wm2-04", ende=t2 + 5000, nachlauf="yes"))
    b.geraete(t2 + 200, laeuft(GL.WM2, t2, "wm2-04", ende=t2 + 5000, nachlauf=False))
    b.geraete(t2 + 300, liste=[laeuft(GL.WM2, t2, "wm2-04", ende=t2 + 5000), geraet(GL.WM2), geraet(GL.SP), geraet(GL.TR2), geraet(GL.WM1)])
    b.geraete(t2 + 400, liste=[geraet(GL.WM2), laeuft(GL.WM2, t2, "wm2-04", ende=t2 + 5000), geraet(GL.SP), geraet(GL.TR2), geraet(GL.WM1)])
    b.geraete(t2 + 500, laeuft(GL.SP, t2 + 500, "sp-02", ende=t2 + 9000, programm_name="None"))
    tr = laeuft(GL.TR2, t2 + 600, "tr2-01", ende=t2 + 9000)
    tr["name"] = None
    b.geraete(t2 + 600, tr)
    b.geraete(t2 + 1200, *(geraet(x) for x in GERAETE))
    return b.fertig()


def szene_sonne_luecken() -> dict:
    """Sommer: gestern 00:30 Ortszeit (UTC noch der Vortag) gilt als heute nicht; ein Lauf um 20:00, der wirft, setzt last_triggered,
    der Sonnenuntergang fragt dann nicht mehr."""
    t0 = ts(2026, 7, 10, 19, 0)
    b = Bau("szene_sonne_luecken", t0, geraete=[geraet(k) for k in GERAETE], zuletzt=ts(2026, 7, 10, 0, 30),
            speicherladen=_speicher(ts(2026, 7, 11, 10, 0), ts(2026, 7, 11, 14, 0), 3.0))
    d2 = t0 + 86400
    b.speicher(d2 + 60, _speicher(ts(2026, 7, 12, 10, 0), None, 3.0))
    b.speicher(d2 + 3600 + 600, _speicher(ts(2026, 7, 12, 10, 0), ts(2026, 7, 12, 14, 0), 3.0))
    return b.bis(d2 + 4 * 3600).fertig()


SZENEN = (szene_fertig, szene_ruecknahme_text, szene_kette, szene_sperr_grundlauf, szene_sperr_schwall, szene_sperr_neustart,
          szene_sperr_aussetzer, szene_sperr_merker_lang, szene_sonne_abende, szene_sonne_sommer, szene_knopf, szene_luecken,
          szene_sonne_luecken)


# --------------------------------------------------------------------------------------------------------------
# Zufallslaeufe
# --------------------------------------------------------------------------------------------------------------
def _zufall_lage(r: random.Random, key: str, t: float, alt: dict) -> dict:
    """Ein neuer Stand fuer ein Geraet: oft der naechste im Lauf, manchmal ein Sprung, selten Unsinn."""
    progs = PROGRAMME[key]
    a = r.random()
    seit_alt = (alt.get("lage") or {}).get("laeuft_seit") if isinstance(alt.get("lage"), dict) else None
    if a < 0.22:
        return geraet(key, r.choice(["idle", "idle", "armed", "calibrating"]),
                      start_geplant=r.choice([None, None, iso(t + r.uniform(60, 40000))]),
                      programm_id=r.choice([None, progs[0]["id"]]), betriebsart=r.choice([None, "automatik", "sonne_morgen"]),
                      stufe=r.choice(["bereit", "gewaehlt", "wartet"]))
    if a < 0.62:
        p = r.choice(progs + [{"id": "x-99", "name": None}])
        seit = t - r.uniform(0, 7200) if (seit_alt is None or r.random() < 0.3) else None
        werte = dict(programm_id=p["id"], dauer_quelle=r.choice(["programm", "programm", "hand", "geraet", None]),
                     ende=t + r.uniform(-600, 9000) if r.random() < 0.85 else None, nachlauf=r.random() < 0.25,
                     programm_name=r.choice([p.get("name"), p.get("name"), None, "", "60"]))
        if seit is None:
            g = laeuft(key, t, **werte)
            g["lage"]["laeuft_seit"] = seit_alt
            return g
        return laeuft(key, seit, **werte)
    if a < 0.75:
        return geraet(key, "running", zustand="laeuft", stufe_text=r.choice(["läuft von Hand", None, ""]))  # Handlauf
    if a < 0.8:
        g = laeuft(key, t - r.uniform(0, 3000), progs[0]["id"], ende=t + 3000)
        g["lage"]["ende_erwartet"] = r.choice(["kaputt", "2026-13-45T10:00:00+00:00", 0, None])
        return g
    if a < 0.84:
        g = geraet(key)
        del g["lage"][r.choice(["laeuft_seit", "zustand", "nachlauf", "dauer_quelle"])]
        return g
    if a < 0.87:
        g = geraet(key)
        g["programme"] = r.choice([[], None, [{"id": "sp-02"}]])
        return g
    return geraet(key)


def zufall(nr: int, saat: int = 52026) -> dict:
    r = random.Random(saat * 1000003 + nr)
    tag = ts(2026, r.choice([3, 6, 10, 11, 12]), r.randint(1, 28), 0, 0)
    t0 = tag + r.choice([r.uniform(6 * 3600, 23 * 3600), r.uniform(19.5 * 3600, 20.6 * 3600)])
    zuletzt = r.choice([None, t0 - 86400, t0 - 600])
    merker = {}
    for key in GERAETE:
        if r.random() < 0.3:
            merker[merker_von(key)] = r.choice([basis_von(key) + "_" + str(int(t0 - r.uniform(0, 40000))), "", "fremd",
                                                basis_von(key) + "_" + str(int(t0 + 500))])
    k = GL.konfig_anlage()
    if r.random() < 0.15 and not merker:
        s = list(k.sperr)
        i = r.randrange(len(s))
        s[i] = GL.M.Sperrbildschirm(**{**s[i].__dict__, "titel": r.choice(["", "123", "True"]), "merker_max": r.choice([100, 30])})
        f = list(k.fertig)
        j = r.randrange(len(f))
        f[j] = GL.M.Fertigmeldung(**{**f[j].__dict__, "ruecknahme_text": r.choice(["", "zurück"]), "tablets": r.choice([(), GL.TABLETS]),
                                     "programm_anhaengen": r.random() < 0.5})
        k = GL.M.Konfiguration(tuple(f), tuple(s), k.sonne)
    b = Bau(f"zufall_{nr}", t0, konfig=k, geraete=r.choice([None, [geraet(x) for x in GERAETE]]), merker=merker, zuletzt=zuletzt,
            speicherladen=r.choice([None, _speicher(t0 + 86400, t0 + 90000, 2.4)]),
            dosen={x: r.choice(["off", "on"]) for x in GERAETE})
    t = t0
    for _ in range(r.randint(20, 90)):
        t += r.choice([r.uniform(0.05, 2.9), r.uniform(2.9, 3.2), r.uniform(3, 70), r.uniform(60, 900), 3.0, 60.0])
        a = r.random()
        if a < 0.5:
            neu = [_zufall_lage(r, key, t, b.stand[key]) for key in r.sample(GERAETE, r.choice([1, 1, 1, 2, 4]))]
            b.geraete(t, *neu)
        elif a < 0.53:
            b.weg(t)
        elif a < 0.63:
            key = r.choice(GERAETE + ("switch.anderes",))
            typ = r.choice([FRUEH, FERTIG, FERTIG, KETTE])
            d = {"device_key": key}
            if typ == FRUEH:
                d["erkannt"] = r.choice([True, True, False])
            if typ == FERTIG:
                d["frueh_gemeldet"] = r.choice([True, False])
            if typ in (FRUEH, FERTIG):
                if r.random() < 0.7:
                    d["programm_name"] = r.choice(["Mix 30", "auto 45-65", "", None])
                    d["dauer_min"] = r.choice([58.5, 59.5, 61.24, 0, None, 120])
                if r.random() < 0.2:
                    d[r.choice(["trocknen", "naechste_ladung"])] = r.choice([None, "tr2-01", False])
            if typ == KETTE:
                d.update({"art": r.choice(["umladen", "wartet", "verbraucht", "verfallen", "beendet", "zurueck"]), "name": NAMEN.get(key, "X"),
                          "anlass": r.choice([None, "trocknerende"]), "programm_name": r.choice([None, "Schranktrocken"]),
                          "strom_bis": r.choice([None, iso(t + 3600)]), "nass_seit": iso(t - 600), "trockner_start": iso(t + 60),
                          "trockner_ende": r.choice([None, iso(t + 5000)]), "war_dran": r.choice([True, False]),
                          "mit": r.choice([[], ["Waschmaschine 2"]]), "frist_min": r.choice([60, 45.5])})
            b.ereignis(t, typ, d)
        elif a < 0.68:
            aktion = r.choice(["FOXPLUGS_SONNE_SPUELMASCHINE", "FOXPLUGS_SONNE_WM1", "FOXPLUGS_SONNE_WM2", "FOXPLUGS_SONNE_NEIN",
                               "FOXPLUGS_NICHT_TROCKNEN_" + OBJEKT[r.choice(GERAETE)], "FOXPLUGS_DANACH_TROCKNEN_" + OBJEKT[r.choice(GERAETE)]])
            d = {"action": aktion}
            if r.random() < 0.6:
                d["sourceDeviceID"] = r.choice(list(GL.P_GERAET) + ["unbekannt"])
            b.ereignis(t, KNOPF, d, r.choice(list(GL.P_BENUTZER) + [None, "fremd"]))
        elif a < 0.72:
            b.dose(t, r.choice(GERAETE), r.choice(["on", "off", "unavailable"]))
        elif a < 0.75:
            key = r.choice(GERAETE)
            b.merker(t, merker_von(key), r.choice([basis_von(key) + "_" + str(int(t - r.uniform(0, 30000))), "", "x" * 101,
                                                   basis_von(key) + "_" + str(int(t + 120))]))
        elif a < 0.79:
            b.speicher(t, r.choice([None, _speicher(t + 86400 * r.choice([0, 1]), t + 90000, r.choice([1.5, 2.0, 3.3, None]))]))
        elif a < 0.83:
            dauer = r.choice([2.0, 10.0, 30.0])
            b.neustart(t, dauer)
            if r.random() < 0.3:
                b.weg(t + dauer / 2)
                b.geraete(t + dauer * 0.75)
            t += dauer
        else:
            t += r.uniform(600, 4000)
    return b.bis(t + 400).fertig()
