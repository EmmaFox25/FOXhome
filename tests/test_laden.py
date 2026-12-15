"""Pruefungen fuer Laden steuern (kern/laden.py, Baustein 3a des Umzugs der Auto-Logik). Ohne HA.

Teil A: 900 Faelle der Gegenprobe (werkzeuge/laden_gegenprobe.py, 30.11.2026): Lagen mit zufaelligen Zustaenden, in denen der
HA-Nachbau des Wallbox-Chats die sieben Vorlagen und je einen Lauf von Ladeplan, Vorklimatisierung oder Nachladen mit dem Wortlaut aus
HA (automations_jetzt.yaml, Stand 30.11. 18:52) gerechnet hat. Der Kern muss dieselben Vorlagenwerte und dieselben Dienstaufrufe
liefern. Die Gegenprobe selbst lief mit 12.000 Lagen gleich (alle Zweige getroffen); hier steht eine feste Auswahl, damit die
Pruefung ohne jinja2 laeuft.

Teil B: die Ablaeufe ueber die Zeit, die ein einzelner Lauf nicht zeigt: Ausloeser und ihre Filter (from/to), "30 s offen" und "2 min
Fahrzeug pausiert", die Startzeit als Zeit-Ausloeser, der Takt (nur beim Sprung auf wahr), Laeufe, die der Ladeplan selbst ausloest
(Lademodus), die Warteschlange der Vorklimatisierung nach dem Start von HA, Stopp, Helfer im Schatten, eine Wahl in FOXcar. Die
Erwartungen sind von Hand aus dem Wortlaut gerechnet.

Namen beginnen mit "LS" (Laden steuern). Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_laden.py
"""

from __future__ import annotations

import gzip
import json
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pfad  # noqa: E402

L = _pfad.kern_modul("laden")
W = L.Wert
ZONE = ZoneInfo("Europe/Berlin")
NAMEN = L.Namen(auto="Muster20", aktion="MUSTER20_LADEN", tag="muster20_ladeplan")
URL = "/foxhome-dashboard/foxcar"
ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


def T(tag, h, mi, s=0, monat=12):
    return datetime(2026, monat, tag, h, mi, s, tzinfo=ZONE).timestamp()


# --------------------------------------------------------------------------------------------------------------
# Teil A: die Faelle der Gegenprobe
# --------------------------------------------------------------------------------------------------------------
QUELLEN = {"sensor.foxwallbox_status": "status", "switch.foxwallbox_laden": "schalter", "number.foxwallbox_ladeleistung": "leistung",
           "sensor.probe_charger_transaction_id": "transaktion", "sensor.muster20_ladestand_geschatzt": "soc",
           "sensor.muster04_soll_ladezustand": "auto_ziel", "number.foxcore_foxevvc_ziel_soc": "rueckfall_ziel",
           "input_number.muster20_punkte_je_kwh": "punkte", "input_number.muster20_akku_netto": "akku_netto",
           "input_text.muster20_seit_ladung_intern": "seit_ladung", "input_number.muster20_vorklima_vorlauf": "vorlauf",
           "input_boolean.muster20_vorklima_1": "vk1_an", "input_datetime.muster20_vorklima_1_zeit": "vk1_zeit",
           "input_text.muster20_vorklima_1_tage": "vk1_tage", "input_boolean.muster20_vorklima_2": "vk2_an",
           "input_datetime.muster20_vorklima_2_zeit": "vk2_zeit", "input_text.muster20_vorklima_2_tage": "vk2_tage",
           "input_button.muster20_nachladen": "knopf"}
VORLAGEN = {"sensor.muster20_ladeziel": "ladeziel", "sensor.muster20_ladeplan_start": "lp_start", "sensor.muster20_vorklima_abfahrt": "vk_abfahrt",
            "binary_sensor.muster20_vorklima_fenster": "vk_fenster", "sensor.muster20_vorklima_status": "vk_status",
            "sensor.muster20_nachladen_ziel": "nachladen_ziel", "sensor.muster20_nachladen_kwh": "nachladen_kwh"}
ROLLE_DES_AUSLOESERS = {"switch.foxwallbox_laden": "schalter", "input_button.muster20_nachladen": "knopf", "input_select.muster20_lademodus": "lademodus",
                        "sensor.foxwallbox_status": "status", "binary_sensor.muster20_vorklima_fenster": "vk_fenster"}


def wert(j):
    return None if j is None else W(j["s"], j["c"], j["c"])


def gleich(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(gleich(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(gleich(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return float(a) == float(b)
    return a == b


if not _pfad.OEFFENTLICH:  # die Gegenprobe mit echten Zustaenden bleibt privat (Stufe 6c)
    faelle = json.load(gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "laden_faelle", "gegenprobe_2026-11-30.json.gz"), "rt",
                                 encoding="utf-8"))
    v_gleich = v_alle = l_gleich = 0
    erste_abweichung = ""
    for f in faelle:
        zs = f["zustaende"]
        a = f["ausloeser"]
        # Die Vorlagen hat der Nachbau vor dem Ausloeser gerechnet; der einzige Ausloeser, der eine ihrer Quellen aendert, ist der Status
        # der Box (Zustandswort): dafuer der Stand davor.
        vor = dict(zs, **{"sensor.foxwallbox_status": f["status_vor"]})
        q = L.Quellen(jetzt=f["jetzt"], namen=NAMEN, **{rolle: wert(vor.get(eid)) for eid, rolle in QUELLEN.items()})
        zl = L.ladeziel(q, f["letzter_ladeziel"])
        ab = L._utc_iso(L.vk_abfahrt(q))
        fe = L.vk_fenster(q, ab)
        kern = {"sensor.muster20_ladeziel": zl, "sensor.muster20_vorklima_abfahrt": ab, "binary_sensor.muster20_vorklima_fenster": fe,
                "sensor.muster20_ladeplan_start": L._utc_iso(L.lp_start(q, ab, zl)),
                "sensor.muster20_vorklima_status": L.vk_status(q, zs["input_text.muster20_vorklima_merker"]["s"], fe, ab),
                "sensor.muster20_nachladen_ziel": L.nachladen_ziel(q), "sensor.muster20_nachladen_kwh": L.nachladen_kwh(q)}
        for eid in VORLAGEN:
            v_alle += 1
            if kern[eid] == f["vorlagen_ha"][eid]:
                v_gleich += 1
            elif not erste_abweichung:
                erste_abweichung = f"Vorlage {eid}: HA {f['vorlagen_ha'][eid]} Kern {kern[eid]}"
        lm = zs["input_select.muster20_lademodus"]
        vorher = zs["input_number.muster20_ladeleistung_vorher"]["s"]
        z = L.Zustand(lademodus=lm["s"], lademodus_seit=lm["c"], lademodus_hand=lm["u"] is not None,
                      ladefrage=zs["input_boolean.muster20_ladefrage_gestellt"]["s"], vk_merker=zs["input_text.muster20_vorklima_merker"]["s"],
                      leistung_vorher=L.zahl(vorher), **{VORLAGEN[eid]: zs[eid]["s"] for eid in VORLAGEN})
        ql = L.Quellen(jetzt=f["jetzt_lauf"], namen=NAMEN, **{rolle: wert(zs.get(eid)) for eid, rolle in QUELLEN.items()})
        au = L.Ausloeser(a["id"], f["jetzt_lauf"], wert(a["alt"]), wert(a["neu"]), a["neu"] is not None and a["neu"]["u"] is not None,
                         ROLLE_DES_AUSLOESERS.get(a["entity"] or "", ""))
        w = L._Arbeit(z, ql)
        {"ladeplan": L._lp_lauf, "vorklima": L._vk_lauf, "nachladen": lambda w_, a_: L._nachladen(w_)}[f["art"]](w, au)
        ist = [[x.art, x.ziel, x.inhalt] for x in w.aufrufe]
        if len(ist) == len(f["aufrufe_ha"]) and all(x[0] == y[0] and x[1] == y[1] and gleich(x[2], y[2]) for x, y in zip(ist, f["aufrufe_ha"])):
            l_gleich += 1
        elif not erste_abweichung:
            erste_abweichung = f"Lauf {f['art']} {a['id']}: HA {f['aufrufe_ha']} Kern {ist}"
    mit_aufruf = sum(1 for f in faelle if f["aufrufe_ha"])
    check(f"LS Gegenprobe: alle {v_alle} Vorlagenwerte der 900 Lagen wie der HA-Nachbau (Ladeziel, Startzeit, Abfahrt, Fenster, Status, "
          "Nachladen Ziel und kWh)", v_gleich == v_alle, f"{v_gleich} von {v_alle}; {erste_abweichung}")
    check(f"LS Gegenprobe: alle 900 Laeufe ({mit_aufruf} mit Aufrufen) mit denselben Dienstaufrufen wie der HA-Nachbau",
          l_gleich == len(faelle), f"{l_gleich} von {len(faelle)}; {erste_abweichung}")
    check("LS Gegenprobe: die Faelle decken alle drei Automationen und Laeufe mit und ohne Aufruf ab",
          {f["art"] for f in faelle} == {"ladeplan", "vorklima", "nachladen"} and 100 < mit_aufruf < 800, str(mit_aufruf))


# --------------------------------------------------------------------------------------------------------------
# Teil B: Ablaeufe
# --------------------------------------------------------------------------------------------------------------
class Sim:
    """Ein kleiner Zeitlauf: Quellen wechseln, faellige Termine laufen dazwischen mit ihrer eigenen Zeit."""

    def __init__(self, z=None):
        self.z = z or L.Zustand()
        self.werte = {}
        self.aufrufe = []
        self.spur = []

    def q(self, t):
        return L.Quellen(jetzt=t, namen=NAMEN, **self.werte)

    def _schritt(self, t, e):
        erg = L.schritt(self.z, self.q(t), e)
        self.z = erg.zustand
        self.aufrufe.extend(erg.aufrufe)
        self.spur.extend(erg.spur)

    def bis(self, t):
        while True:
            n = L.naechster_termin(self.z)
            if n is None or n > t:
                return
            self._schritt(n, L.Ereignis("zeit"))

    def setze(self, t, rolle, zustand, still=False, hand=False):
        self.bis(t)
        alt = self.werte.get(rolle)
        gleich_ = alt is not None and alt.zustand == zustand
        neu = W(zustand, alt.geaendert if gleich_ else t, t)
        self.werte[rolle] = neu
        self._schritt(t, L.Ereignis("wechsel", rolle, alt, neu, hand=hand, still=still))

    def minute(self, t):
        self.bis(t)
        self._schritt(t, L.Ereignis("minute"))

    def minuten(self, von, bis):
        """Volle Minuten von `von` bis `bis` (beide volle Minuten), wie HA die Vorlagen mit now() rechnet."""
        t = von
        while t <= bis:
            self.minute(t)
            t += 60

    def start(self, t):
        self.bis(t)
        self._schritt(t, L.Ereignis("start"))

    def stopp(self, t):
        self.bis(t)
        self._schritt(t, L.Ereignis("stopp"))

    def wahl(self, t, wert, hand=True):
        self.bis(t)
        self._schritt(t, L.Ereignis("wahl", wert=wert, hand=hand))

    def aktion(self, t, wert):
        self.bis(t)
        self._schritt(t, L.Ereignis("aktion", wert=wert))

    def helfer(self, t, name, wert):
        self.bis(t)
        self._schritt(t, L.Ereignis("helfer", name, wert=wert))

    def von(self, ab=0, quelle=None):
        return [(a.quelle, a.art, a.ziel, a.inhalt) for a in self.aufrufe[ab:] if quelle is None or a.quelle == quelle]


def angesteckt_lage(t0, soc="60.0", modus="offen", vk1=None, schalter="off", status="Bereit"):
    """Ein Auto, das steckt (Box frei gemeldet), HA laeuft; die Vorlagen sind gerechnet. vk1 = (Uhrzeit, Tage) oder None."""
    s = Sim(L.Zustand(lademodus=modus))
    for rolle, w in (("status", status), ("schalter", schalter), ("leistung", "11000.0"), ("transaktion", "1234567"), ("soc", soc),
                     ("auto_ziel", "80"), ("rueckfall_ziel", "80.0"), ("punkte", "1.121"), ("akku_netto", "77.0"),
                     ("seit_ladung", '{"ab":"2026-11-28T21:59:27+01:00","s":80.0,"km":8,"kwh":3.4,"n":2}'), ("vorlauf", "17.0"),
                     ("vk1_an", "on" if vk1 else "off"), ("vk1_zeit", vk1[0] if vk1 else "06:10:00"), ("vk1_tage", vk1[1] if vk1 else ""),
                     ("vk2_an", "off"), ("vk2_zeit", "06:10:00"), ("vk2_tage", "67"), ("knopf", "2026-11-29T10:00:00+00:00")):
        s.setze(t0 - 900, rolle, w, still=True)
    s.start(t0 - 600)
    s.bis(t0 - 400)  # die Vorklimatisierung wartet nach dem Start 2 min
    return s


ZEITKRITISCH_LEISE = {"tag": "muster20_ladeplan", "group": "muster20_ladeplan", "url": URL, "push": {"interruption-level": "passive"}}

# 1. Anstecken: die Frage; ein Box-Aussetzer bringt keine zweite; Knopf Sofort: Wahl, Bestaetigung, Box frei
t0 = T(1, 18, 0)
s = Sim()
for rolle, w in (("status", "Frei"), ("schalter", "unavailable"), ("leistung", "11000.0"), ("transaktion", "0"), ("soc", "60.0"),
                 ("auto_ziel", "80"), ("punkte", "1.121"), ("vorlauf", "17.0"), ("vk1_an", "off"), ("vk2_an", "off"),
                 ("seit_ladung", '{"s":80.0}'), ("akku_netto", "77.0"), ("knopf", "2026-11-29T10:00:00+00:00")):
    s.setze(t0 - 900, rolle, w, still=True)
s.start(t0 - 600)
s.bis(t0 - 400)
check("LS nach dem Start: die Vorlagen sind gerechnet (Ziel 80 aus dem Auto, keine Abfahrt, Status aus), nichts gemeldet",
      s.z.ladeziel == "80" and s.z.vk_abfahrt == "unknown" and s.z.vk_fenster == "off" and s.z.vk_status == "aus" and s.aufrufe == [],
      f"{s.z.ladeziel} {s.z.vk_abfahrt} {s.z.vk_status} {s.aufrufe}")
n = len(s.aufrufe)
s.setze(t0, "status", "Bereit")
check("LS angesteckt (Frei -> Bereit): Lademodus offen, Frage mit Sofort und Gar nicht (ohne Abfahrt kein 'Zur Abfahrt'), Frage gemerkt",
      s.von(n) == [("ladeplan", "setzen", "lademodus", {"option": "offen"}),
                   ("ladeplan", "melden", "handy", {"title": "Muster20 angesteckt", "message": "60 % (Ziel 80 %). Wann laden? Ohne Antwort nur Klimatisieren.",
                                                    "data": {"tag": "muster20_ladeplan", "group": "muster20_ladeplan", "url": URL,
                                                             "actions": [{"action": "MUSTER20_LADEN_SOFORT", "title": "Sofort"},
                                                                         {"action": "MUSTER20_LADEN_NICHT", "title": "Gar nicht"}]}}),
                   ("ladeplan", "ein", "ladefrage", {})] and s.z.ladefrage == "on", str(s.von(n)))
n = len(s.aufrufe)
s.setze(t0 + 2, "transaktion", "1234567")
s.setze(t0 + 3, "schalter", "off")
check("LS die Box meldet die Ladung (Schalter unavailable -> off): ohne Fenster und ohne Wahl im Aussetzer nichts", s.von(n) == [], str(s.von(n)))
s.setze(t0 + 30, "status", "Nicht verfuegbar")
s.setze(t0 + 90, "status", "Bereit")
check("LS angesteckt nach einem Aussetzer der Box: keine zweite Frage, solange die erste offen ist (25.11.: hoechstens eine je Einstecken)",
      s.von(n) == [], str(s.von(n)))
n = len(s.aufrufe)
s.aktion(t0 + 120, "SOFORT")
check("LS Knopf Sofort: Lademodus sofort, leise Bestaetigung 'Muster20 lädt jetzt bis 80 %.', dann (ausgeloest vom Lademodus) Box frei",
      s.von(n) == [("ladeplan", "setzen", "lademodus", {"option": "sofort"}),
                   ("ladeplan", "melden", "handy", {"title": "Muster20", "message": "Muster20 lädt jetzt bis 80 %.", "data": ZEITKRITISCH_LEISE}),
                   ("ladeplan", "ein", "schalter", {})], str(s.von(n)))
n = len(s.aufrufe)
s.setze(t0 + 121, "schalter", "on")
check("LS der Schalter folgt (ohne Mensch): kein Lauf schaltet etwas", s.von(n) == [], str(s.von(n)))
s.setze(t0 + 4000, "status", "Frei")
check("LS abgesteckt: Lademodus offen, Frage vergessen, Push weg; die Vorklimatisierung hat nichts zu beenden",
      s.von(n) == [("ladeplan", "setzen", "lademodus", {"option": "offen"}), ("ladeplan", "aus", "ladefrage", {}),
                   ("ladeplan", "melden", "handy", {"message": "clear_notification", "data": {"tag": "muster20_ladeplan"}})]
      and s.z.lademodus == "offen" and s.z.ladefrage == "off", str(s.von(n)))
FRAGE_60 = ("ladeplan", "melden", "handy", {"title": "Muster20 angesteckt", "message": "60 % (Ziel 80 %). Wann laden? Ohne Antwort nur Klimatisieren.",
                                            "data": {"tag": "muster20_ladeplan", "group": "muster20_ladeplan", "url": URL,
                                                     "actions": [{"action": "MUSTER20_LADEN_SOFORT", "title": "Sofort"},
                                                                 {"action": "MUSTER20_LADEN_NICHT", "title": "Gar nicht"}]}})
FRAGE_GESTELLT = [("ladeplan", "setzen", "lademodus", {"option": "offen"}), FRAGE_60, ("ladeplan", "ein", "ladefrage", {})]
ABGESTECKT = [("ladeplan", "setzen", "lademodus", {"option": "offen"}), ("ladeplan", "aus", "ladefrage", {}),
              ("ladeplan", "melden", "handy", {"message": "clear_notification", "data": {"tag": "muster20_ladeplan"}})]


def fragen(s, ab):
    return [a for a in s.von(ab) if a[1] == "melden" and a[3].get("title") == "Muster20 angesteckt"]


n = len(s.aufrufe)
s.setze(t0 + 4001, "status", "Angesteckt")
check("LS Frei -> Angesteckt: noch keine Frage, eingesteckt gemerkt (08.12.2026)", s.von(n) == [] and s.z.eingesteckt, str(s.von(n)))
s.setze(t0 + 4031, "status", "Bereit")
check("LS ueber 'Angesteckt' statt direkt Frei -> Bereit: dieselbe Frage (seit 08.12.2026; bis dahin keine, der Ausloeser verlangte "
      "Frei -> Bereit)", s.von(n) == FRAGE_GESTELLT and s.z.ladefrage == "on" and not s.z.eingesteckt, str(s.von(n)))
n = len(s.aufrufe)
s.setze(t0 + 4060, "status", "Startet")
s.setze(t0 + 4090, "status", "Bereit")
check("LS nach der Frage keine zweite beim naechsten 'Bereit' (Startet -> Bereit)", not fragen(s, n), str(s.von(n)))

# 1b. Die Frage beim Anstecken auch ueber ein Zwischenwort (08.12.2026). Am 08.12. um 10:22 war das Auto nach "Ladung beenden" 4 s
#     abgesteckt; die Box meldet Ein- und Abstecken seitdem sofort (kern/box.py), dazwischen stand 13 s "Angesteckt".
t0 = T(8, 10, 22, 20)
s = angesteckt_lage(t0, modus="abfahrt", status="Angesteckt", schalter="unavailable")
s.helfer(t0 - 300, "ladefrage", "on")
n = len(s.aufrufe)
s.setze(t0, "status", "Frei")
s.setze(t0 + 4, "status", "Angesteckt")
s.setze(t0 + 7, "schalter", "off")  # die Box eroeffnet die Ladung (RemoteStart beim Einstecken)
s.setze(t0 + 17, "status", "Bereit")
check("LS 4 s umgesteckt (08.12. 10:22): erst abgesteckt (Lademodus offen, Frage vergessen, Push weg), dann die neue Frage",
      s.von(n) == ABGESTECKT + FRAGE_GESTELLT and s.z.ladefrage == "on" and s.z.lademodus == "offen", str(s.von(n)))

t0 = T(8, 12, 0)
s = angesteckt_lage(t0, modus="abfahrt", status="Angesteckt", schalter="unavailable")
s.helfer(t0 - 300, "ladefrage", "on")
n = len(s.aufrufe)
s.setze(t0, "status", "Nicht verfuegbar")
s.setze(t0 + 25, "status", "Angesteckt")
s.setze(t0 + 600, "status", "Bereit")  # eine neue Ladung ohne Abstecken, etwa mit der Karte an der Box
check("LS ohne Abstecken keine Frage: Wiederverbinden nach 'Ladung beenden', dann eine neue Ladung (Angesteckt -> Bereit)",
      not fragen(s, n) and s.z.ladefrage == "on" and s.z.lademodus == "abfahrt" and not s.z.eingesteckt, str(s.von(n)))

t0 = T(8, 14, 0)
s = angesteckt_lage(t0, status="Frei", schalter="unavailable")
n = len(s.aufrufe)
s.setze(t0, "status", "Angesteckt")
s.setze(t0 + 10, "status", "Nicht verfuegbar")
s.setze(t0 + 40, "status", "Bereit")
check("LS eingesteckt, dann ein Aussetzer der Box, dann 'Bereit': genau eine Frage", len(fragen(s, n)) == 1 and s.z.ladefrage == "on",
      str(s.von(n)))

t0 = T(8, 15, 0)
s = angesteckt_lage(t0, status="Frei", schalter="unavailable")
s.setze(t0, "status", "Nicht verfuegbar")
check("LS ein Aussetzer ohne Auto (Frei -> Nicht verfuegbar) ist kein Einstecken", not s.z.eingesteckt)
s.setze(t0 + 30, "status", "Frei")
n = len(s.aufrufe)
s.setze(t0 + 60, "status", "Angesteckt")
s.setze(t0 + 61, "status", "Frei")
check("LS vor der Ladung wieder abgesteckt: keine Frage, eingesteckt vergessen", not fragen(s, n) and not s.z.eingesteckt, str(s.von(n)))
s.setze(t0 + 120, "status", "Angesteckt")
s.setze(t0 + 135, "status", "Bereit")
check("LS danach eingesteckt bis 'Bereit': genau eine Frage", len(fragen(s, n)) == 1, str(s.von(n)))

t0 = T(8, 16, 0)
s = angesteckt_lage(t0, status="Frei", schalter="unavailable")
s.wahl(t0, "sofort")
n = len(s.aufrufe)
s.setze(t0 + 60, "status", "Angesteckt")
s.setze(t0 + 75, "status", "Bereit")
check("LS ueber 'Angesteckt' wie direkt (30.11.): eine Wahl ohne Auto haelt die Frage nicht auf, die Frage setzt den Lademodus offen",
      s.von(n) == FRAGE_GESTELLT and s.z.lademodus == "offen", str(s.von(n)))

# 2. Zur Abfahrt mit spaeterem Start: Bestaetigung mit Startzeit, Zeit-Ausloeser zur Startzeit, der Takt danach schaltet nicht doppelt
t0 = T(1, 23, 0)
s = angesteckt_lage(t0, vk1=("07:00:00", ""))
ab = T(2, 7, 0)
start = ab - 17 * 60 - 1800 - round(20 / 1.121 / (11 * 0.955) * 3600)
check("LS Startzeit: Abfahrt 07:00 - 17 min - 30 min - Ladedauer (20 Punkte / 1,121 / 10,505 kW) = 04:31:06, Fenster aus, Status geplant",
      s.z.lp_start == L._utc_iso(float(start)) and s.z.vk_abfahrt == L._utc_iso(ab) and s.z.vk_fenster == "off" and s.z.vk_status == "geplant"
      and datetime.fromtimestamp(start, ZONE).strftime("%H:%M:%S") == "04:31:06", f"{s.z.lp_start} {s.z.vk_abfahrt}")
n = len(s.aufrufe)
s.aktion(t0, "ABFAHRT")
check("LS Knopf Zur Abfahrt: Lademodus abfahrt, Bestaetigung 'Muster20 lädt zur Abfahrt morgen 07:00: Start 04:31.', die Box bleibt zu",
      s.von(n) == [("ladeplan", "setzen", "lademodus", {"option": "abfahrt"}),
                   ("ladeplan", "melden", "handy", {"title": "Muster20", "message": "Muster20 lädt zur Abfahrt morgen 07:00: Start 04:31.",
                                                    "data": ZEITKRITISCH_LEISE})], str(s.von(n)))
check("LS die Startzeit ist als Zeit-Ausloeser gestellt", any(x.art == "lp_start" and x.zeit == start for x in s.z.termine), str(s.z.termine))
n = len(s.aufrufe)
s.minuten(T(2, 4, 30), T(2, 4, 31))
check("LS vor der Startzeit (Takt um 04:31:00: 04:31:06 liegt mehr als 5 s voraus): nichts", s.von(n) == [], str(s.von(n)))
s.bis(start)
check("LS zur Startzeit (Zeit-Ausloeser 04:31:06): Box frei", s.von(n) == [("ladeplan", "ein", "schalter", {})], str(s.von(n)))
s.setze(start + 1, "schalter", "on")
n = len(s.aufrufe)
s.minute(T(2, 4, 32))
check("LS um 04:32 springt der Takt auf wahr, die Box ist aber schon frei: kein zweiter Befehl", s.von(n) == [] and s.z.takt is True, str(s.von(n)))

# 3. Wahl in FOXcar 'Zur Abfahrt', wenn der Start schon zurueckliegt: Box frei mit Bestaetigung; der Takt im selben Augenblick schaltet
#    nicht noch einmal (die Box steht nach dem Befehl schon auf an)
t0 = T(2, 4, 40)
s = angesteckt_lage(t0, vk1=("07:00:00", ""))
n = len(s.aufrufe)
s.wahl(t0, "abfahrt", hand=True)
check("LS Wahl 'Zur Abfahrt' von Hand nach der Startzeit: Box frei und leise bestaetigt; der Takt danach schaltet nicht doppelt",
      s.von(n) == [("ladeplan", "ein", "schalter", {}),
                   ("ladeplan", "melden", "handy", {"title": "Muster20", "message": "Muster20 lädt zur Abfahrt heute 07:00: Start 04:31.",
                                                    "data": ZEITKRITISCH_LEISE})], str(s.von(n)))
check("LS die Wahl von Hand ist gemerkt (fuer die Bestaetigung nach einem Aussetzer)", s.z.lademodus == "abfahrt" and s.z.lademodus_hand)

# 4. Vorklimatisierung ohne Ladewunsch: Fenster zur vollen Minute, 30 s spaeter Start mit 6,2 kW; Ende 15 min nach der Abfahrt
t0 = T(2, 6, 30)
s = angesteckt_lage(t0, modus="nicht", vk1=("07:00:00", ""))
n = len(s.aufrufe)
s.minuten(T(2, 6, 30), T(2, 6, 42))
check("LS vor 06:43 bleibt das Fenster zu", s.z.vk_fenster == "off" and s.von(n) == [], s.z.vk_fenster)
s.minute(T(2, 6, 43))
check("LS um 06:43 (Abfahrt minus 17 min) geht das Fenster auf, die 30-s-Uhr laeuft, noch kein Befehl; Status wartet",
      s.z.vk_fenster == "on" and s.z.vk_status == "wartet" and s.von(n) == [] and any(x.art == "vk_auf" for x in s.z.termine), str(s.von(n)))
s.bis(T(2, 6, 43, 30))
check("LS 30 s spaeter: Merker (Zeit;Ziel), ohne Ladewunsch die Leistung merken und 6210 W, dann die Box frei",
      s.von(n) == [("vorklima", "setzen", "vk_merker", {"value": f"{int(T(2, 6, 43, 30))};80"}),
                   ("vorklima", "setzen", "leistung_vorher", {"value": 11000.0}),
                   ("vorklima", "setzen", "leistung", {"value": 6210}),
                   ("vorklima", "ein", "schalter", {})] and s.z.vk_status == "laeuft", str(s.von(n)))
s.setze(T(2, 6, 43, 31), "schalter", "on")
s.setze(T(2, 6, 43, 31), "leistung", "6210.0")
n = len(s.aufrufe)
s.minuten(T(2, 6, 44), T(2, 7, 14))
check("LS waehrend des Fensters: nichts weiter (auch keine Pause durch den Ladeplan, 'nicht' pausiert im Fenster nicht)", s.von(n) == [],
      str(s.von(n)))
s.minute(T(2, 7, 15))
check("LS 15 min nach der Abfahrt: Box wieder pausiert, 11000 W zurueck, Merker leer, die einmalige Abfahrt aus",
      s.von(n) == [("vorklima", "aus", "schalter", {}), ("vorklima", "setzen", "leistung", {"value": 11000.0}),
                   ("vorklima", "setzen", "vk_merker", {"value": ""}), ("vorklima", "aus", "vk1_an", {})], str(s.von(n)))

t0 = T(2, 6, 30)
s = angesteckt_lage(t0, modus="offen", vk1=("07:00:00", ""))
s.minuten(T(2, 6, 30), T(2, 6, 43))
s.bis(T(2, 6, 43, 30))
s.setze(T(2, 6, 43, 31), "schalter", "on")
n = len(s.aufrufe)
s.wahl(T(2, 6, 50), "nicht", hand=True)
check("LS 'Gar nicht' von Hand im Fenster: keine Pause (das Klimatisieren laeuft), leise Bestaetigung mit dem Klimatisieren aus dem Haus",
      s.von(n) == [("ladeplan", "melden", "handy", {"title": "Muster20", "message": "Muster20 lädt nicht. Klimatisieren ab 06:43 aus dem Haus.",
                                                    "data": ZEITKRITISCH_LEISE})], str(s.von(n)))

# 5. Eingriff von Hand waehrend der Vorklimatisierung: FOXcar uebernimmt, das Ende pausiert nicht; der Ladeplan zieht den Modus nach
t0 = T(2, 6, 30)
s = angesteckt_lage(t0, modus="nicht", vk1=("07:00:00", ""))
s.minuten(T(2, 6, 30), T(2, 6, 43))
s.bis(T(2, 6, 43, 30))
s.setze(T(2, 6, 43, 31), "schalter", "on")
s.setze(T(2, 6, 43, 31), "leistung", "6210.0")
n = len(s.aufrufe)
s.setze(T(2, 6, 50), "schalter", "off", hand=True)
check("LS Pause von Hand im Fenster: Merker 'hand', 11000 W zurueck; der Ladeplan zieht den Modus nicht nach (steht schon auf nicht)",
      s.von(n) == [("vorklima", "setzen", "vk_merker", {"value": "hand"}), ("vorklima", "setzen", "leistung", {"value": 11000.0})]
      and s.z.vk_status == "von_hand", str(s.von(n)))
s.setze(T(2, 6, 50, 1), "leistung", "11000.0")
n = len(s.aufrufe)
s.setze(T(2, 6, 52), "schalter", "on", hand=True)
check("LS Start von Hand: der Ladeplan setzt den Modus sofort; danach (Modus) ist die Box schon an, kein Befehl",
      s.von(n) == [("ladeplan", "setzen", "lademodus", {"option": "sofort"})], str(s.von(n)))
n = len(s.aufrufe)
s.minuten(T(2, 6, 53), T(2, 7, 15))
check("LS am Ende des Fensters nach 'hand': keine Pause, nur der Merker leer und die einmalige Abfahrt aus",
      s.von(n) == [("vorklima", "setzen", "vk_merker", {"value": ""}), ("vorklima", "aus", "vk1_an", {})], str(s.von(n)))

# 6. Fahrzeug pausiert 2 min im Fenster bei freier Box: uebernehmen ohne zu schalten
t0 = T(2, 6, 30)
s = angesteckt_lage(t0, modus="sofort", vk1=("07:00:00", ""), schalter="on", status="Laedt", soc="79.6")
s.minuten(T(2, 6, 30), T(2, 6, 42))
s.setze(T(2, 6, 42, 50), "status", "Fahrzeug pausiert")
s.minute(T(2, 6, 43))
n = len(s.aufrufe)
s.bis(T(2, 6, 43, 30))
check("LS Fenster auf, 'Fahrzeug pausiert' erst seit 40 s: noch nicht uebernehmen (verlangt 110 s)", s.von(n) == [], str(s.von(n)))
s.bis(T(2, 6, 44, 50))
check("LS 2 min 'Fahrzeug pausiert' (voll): jetzt uebernehmen", s.von(n) == [("vorklima", "setzen", "vk_merker", {"value": f"{int(T(2, 6, 44, 50))};79.6"})],
      str(s.von(n)))
s = angesteckt_lage(t0, modus="sofort", vk1=("07:00:00", ""), schalter="on", status="Laedt", soc="79.6")
s.minuten(T(2, 6, 30), T(2, 6, 43))
n = len(s.aufrufe)
s.bis(T(2, 6, 43, 30))
check("LS Fenster auf bei schon freier Box (laedt): kein Start, nichts", s.von(n) == [], str(s.von(n)))
s.setze(T(2, 6, 44, 10), "status", "Fahrzeug pausiert")
s.bis(T(2, 6, 46, 9))
check("LS 'Fahrzeug pausiert' unter 2 min: noch nichts", s.von(n) == [], str(s.von(n)))
s.bis(T(2, 6, 46, 10))
check("LS 'Fahrzeug pausiert' 2 min: uebernehmen, Merker mit Zeit und Ladestand (79.6), ohne Befehl an die Box",
      s.von(n) == [("vorklima", "setzen", "vk_merker", {"value": f"{int(T(2, 6, 46, 10))};79.6"})], str(s.von(n)))

# 7. Nachladen-Knopf: Box frei (Nachladen) und Modus sofort (Ladeplan), danach kein zweiter Befehl
t0 = T(2, 12, 0)
s = angesteckt_lage(t0, soc="60.0")
check("LS Nachladen: Ziel 80 (seit der letzten Ladung), 17,8 kWh aus der Wallbox", s.z.nachladen_ziel == "80" and s.z.nachladen_kwh == "17.8",
      f"{s.z.nachladen_ziel} {s.z.nachladen_kwh}")
n = len(s.aufrufe)
s.setze(t0, "knopf", "2026-12-02T11:00:00+00:00", hand=True)
check("LS Nachladen gedrueckt: die Box frei (Nachladen), der Ladeplan setzt sofort; der Lauf danach sieht die Box schon an",
      s.von(n) == [("nachladen", "ein", "schalter", {}), ("ladeplan", "setzen", "lademodus", {"option": "sofort"})], str(s.von(n)))
s2 = angesteckt_lage(t0, soc="79.8")
n = len(s2.aufrufe)
s2.setze(t0, "knopf", "2026-12-02T11:00:00+00:00", hand=True)
check("LS Nachladen ohne Bedarf (weniger als 0,5 Punkte): Nachladen tut nichts, der Ladeplan setzt trotzdem sofort und gibt frei",
      s2.von(n) == [("ladeplan", "setzen", "lademodus", {"option": "sofort"}), ("ladeplan", "ein", "schalter", {})] and s2.z.nachladen_ziel == "0",
      str(s2.von(n)))

# 8. Neustart von HA: die Vorklimatisierung wartet 2 min, was dazwischen ausloest, wartet in der Schlange
t0 = T(2, 9, 0)
s = Sim(L.Zustand(vk_merker=f"{int(T(2, 6, 43))};80", leistung_vorher=11000.0))
for rolle, w in (("status", "Bereit"), ("schalter", "off"), ("leistung", "6210.0"), ("soc", "70.0"), ("auto_ziel", "80"), ("vorlauf", "17.0"),
                 ("vk1_an", "off"), ("vk2_an", "off")):
    s.setze(t0 - 600, rolle, w, still=True)
s.start(t0)
s.setze(t0 + 30, "status", "Frei")
check("LS nach dem Start wartet die Vorklimatisierung 2 min; 'abgesteckt' wartet dahinter, der Ladeplan handelt sofort",
      [a for a in s.von(0) if a[0] == "vorklima"] == [] and len(s.z.vk_schlange) == 1 and s.z.vk_lauf is not None, str(s.von(0)))
n = len(s.aufrufe)
s.bis(t0 + 120)
check("LS nach 2 min: Ende (kein Fenster), Box nicht schalten (aus), 11000 W zurueck, Merker leer; danach 'abgesteckt' ohne Merker: nichts",
      s.von(n, "vorklima") == [("vorklima", "setzen", "leistung", {"value": 11000.0}), ("vorklima", "setzen", "vk_merker", {"value": ""})]
      and s.z.vk_schlange == () and s.z.vk_lauf is None, str(s.von(n)))

# 9. Box-Aussetzer mit Wahl in der Zeit: nach der Rueckkehr handelt der Ladeplan (box_zurueck)
t0 = T(2, 20, 0)
s = angesteckt_lage(t0)
s.setze(t0, "schalter", "unavailable")
n = len(s.aufrufe)
s.wahl(t0 + 300, "sofort", hand=True)
check("LS Wahl Sofort waehrend des Aussetzers (Box nicht verfuegbar): noch kein Befehl, keine Bestaetigung (nicht angesteckt)",
      s.von(n) == [], str(s.von(n)))
s.setze(t0 + 900, "schalter", "off")
check("LS die Box ist zurueck (15 min): die Wahl im Aussetzer zaehlt, Box frei und leise bestaetigt (die Wahl kam von Hand)",
      s.von(n) == [("ladeplan", "ein", "schalter", {}),
                   ("ladeplan", "melden", "handy", {"title": "Muster20", "message": "Muster20 lädt jetzt bis 80 %.", "data": ZEITKRITISCH_LEISE})],
      str(s.von(n)))
s = angesteckt_lage(t0)
s.setze(t0, "schalter", "unavailable")
s.wahl(t0 + 300, "sofort", hand=True)
n = len(s.aufrufe)
s.setze(t0 + 2000, "schalter", "off")
check("LS ein Aussetzer ueber 30 min: die Wahl darin wird nicht nachgeholt", s.von(n) == [], str(s.von(n)))

# 10. Schatten: Helfer, die HA schreibt, uebernimmt der Kern ohne Ausloeser; Stopp: niemand hoert
s = angesteckt_lage(T(2, 21, 0))
n = len(s.aufrufe)
s.helfer(T(2, 21, 0), "lademodus", "sofort")
s.helfer(T(2, 21, 0), "vk_merker", "hand")
s.helfer(T(2, 21, 0), "leistung_vorher", "3680.0")
check("LS Helfer von HA: Lademodus, Merker und Leistung vorher uebernommen, kein Lauf, kein Aufruf",
      s.von(n) == [] and s.z.lademodus == "sofort" and not s.z.lademodus_hand and s.z.vk_merker == "hand" and s.z.vk_status == "von_hand"
      and s.z.leistung_vorher == 3680.0, str(s.von(n)))
s.stopp(T(2, 21, 1))
s.setze(T(2, 21, 2), "status", "Frei")
s.aktion(T(2, 21, 3), "SOFORT")
check("LS nach dem Stopp hoert keine Automation (abgesteckt, Knopf), keine Termine", s.von(n) == [] and s.z.termine == () and not s.z.bereit,
      str(s.von(n)))

t0 = T(1, 23, 0)
s = angesteckt_lage(t0, vk1=("07:00:00", ""))
s.aktion(t0, "ABFAHRT")
s.stopp(t0 + 60)
ohne_termine = s.z.termine == ()
n = len(s.aufrufe)
s.bis(T(2, 5, 0))
check("LS Stopp mit gestellter Startzeit: der Termin endet sofort mit HA, zur Startzeit kein Befehl", ohne_termine and s.von(n) == [], str(s.z.termine))

# Die Leistung zaehlt in der Startzeit hoechstens mit 11 kW
q11 = L.Quellen(jetzt=T(1, 23, 0), soc=W("60.0", 0, 0), punkte=W("1.121", 0, 0), leistung=W("11000.0", 0, 0), vorlauf=W("17.0", 0, 0))
q22 = L.Quellen(jetzt=T(1, 23, 0), soc=W("60.0", 0, 0), punkte=W("1.121", 0, 0), leistung=W("22000.0", 0, 0), vorlauf=W("17.0", 0, 0))
abf = L._utc_iso(T(2, 7, 0))
check("LS Startzeit: eine Leistung ueber 11 kW zaehlt wie 11 kW (das Auto zieht hoechstens 11)",
      L.lp_start(q22, abf, "80") == L.lp_start(q11, abf, "80") is not None)

# Die 5 s vor der Startzeit: der Takt zur vollen Minute gibt frei, wenn der Start hoechstens 5 s voraus liegt
tt = T(2, 4, 31)
z = L.Zustand(lademodus="abfahrt", lp_start=L._utc_iso(tt + 3), vk_abfahrt=L._utc_iso(T(2, 7, 0)))
qq = L.Quellen(jetzt=tt, schalter=W("off", 0, 0), vorlauf=W("17.0", 0, 0), soc=W("60.0", 0, 0))
w = L._Arbeit(z, qq)
L._lp_lauf(w, L.Ausloeser("takt", tt))
w2 = L._Arbeit(replace_ := L.Zustand(lademodus="abfahrt", lp_start=L._utc_iso(tt + 6), vk_abfahrt=L._utc_iso(T(2, 7, 0))), qq)
L._lp_lauf(w2, L.Ausloeser("takt", tt))
check("LS Takt 3 s vor der Startzeit: Box frei; 6 s davor: noch nicht", [x.art for x in w.aufrufe] == ["ein"] and w2.aufrufe == [],
      f"{w.aufrufe} {w2.aufrufe}")

# 11. Der Takt springt nur von falsch auf wahr; bleibt er wahr, feuert er nicht wieder
t0 = T(2, 5, 0)
s = angesteckt_lage(t0, modus="abfahrt", vk1=("07:00:00", ""))
check("LS beim Start war der Takt schon wahr (Start 04:31 vorbei): gemerkt, ohne auszuloesen", s.z.takt is True and s.von(0) == [], str(s.von(0)))
n = len(s.aufrufe)
s.minuten(T(2, 5, 1), T(2, 5, 3))
check("LS solange der Takt wahr bleibt, feuert er nicht", s.von(n) == [], str(s.von(n)))

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
