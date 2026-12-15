"""Pruefungen fuer Anzeige und Meldungen (kern/meldungen.py, Baustein 2 des Umzugs der Auto-Logik). Ohne HA.

Je Teil die Regeln aus den Beschreibungen der Automationen (Uebergabe des Wallbox-Chats, Stand 29.11.2026 23:10) und der
Wortlaut der Automationen (automations.yaml, am 30.11. unveraendert): die Vorlagen Restladezeit und "erreicht um", der
Lade-Timer (Start nach 30 s "laedt", Takt nach 2 s, Update ab 60 s, Ende sofort oder nach 10 min, Schonfrist, Meldung am
Ziel, Neustart, 7 h 45 min, Warteschlange), die Reserve (Fenster, Ladungen, abgebrochene Ladung, gespeicherte Ladung,
Grenzen der Helfer), die 12-V-Meldungen (70 min, scharf und entschaerft, 0 V) und der Auto-Waechter. Die Erwartungen sind
von Hand aus dem Wortlaut gerechnet; das Nachrechnen gegen den Recorder (Stufe 2) prueft danach gegen HA selbst.

Namen beginnen mit "MD" (Meldungen). Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_meldungen.py
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import replace
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pfad  # noqa: E402

M = _pfad.kern_modul("meldungen")
W = M.Wert
ZONE = ZoneInfo("Europe/Berlin")
NAMEN = M.Namen(auto="Muster20", modell="Muster04", karte="muster20_laden_", ziel_tag="muster20_ladeziel_erreicht")
URL = "/foxhome-dashboard/foxcar"
ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


def T(tag, h, mi, s=0):
    return datetime(2026, 11, tag, h, mi, s, tzinfo=ZONE).timestamp()


def iso_utc(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds")


def hhmm(ts):
    return datetime.fromtimestamp(ts, ZONE).strftime("%H:%M")


class Sim:
    """Ein kleiner Zeitlauf: Quellen wechseln, faellige Termine laufen dazwischen mit ihrer eigenen Zeit."""

    def __init__(self, z=None):
        self.z = z or M.Zustand()
        self.werte = {}
        self.fahrten = ()
        self.aufrufe = []
        self.spur = []

    def q(self, t):
        return M.Quellen(jetzt=t, fahrten=self.fahrten, namen=NAMEN, **self.werte)

    def _schritt(self, t, e):
        erg = M.schritt(self.z, self.q(t), e)
        self.z = erg.zustand
        self.aufrufe.extend(erg.aufrufe)
        self.spur.extend(erg.spur)

    def bis(self, t):
        while True:
            n = M.naechster_termin(self.z)
            if n is None or n > t:
                return
            self._schritt(n, M.Ereignis("zeit"))

    def setze(self, t, rolle, zustand, still=False):
        self.bis(t)
        alt = self.werte.get(rolle)
        gleich = alt is not None and alt.zustand == zustand
        neu = W(zustand, alt.geaendert if gleich else t, t)
        self.werte[rolle] = neu
        self._schritt(t, M.Ereignis("wechsel", rolle, alt, neu, still=still))

    def minute(self, t):
        self.bis(t)
        self._schritt(t, M.Ereignis("minute"))

    def start(self, t, vorlagen_um=None):
        self.bis(t)
        self._schritt(t, M.Ereignis("start", vorlagen_um=vorlagen_um))

    def neu_geladen(self, t):
        self.bis(t)
        self._schritt(t, M.Ereignis("neu_geladen"))

    def stopp(self, t):
        self.bis(t)
        self._schritt(t, M.Ereignis("stopp"))

    def helfer(self, t, name, wert):
        self.bis(t)
        self._schritt(t, M.Ereignis("helfer", name, wert=wert))

    def von(self, quelle, ab=0):
        return [(a.art, a.ziel, a.inhalt) for a in self.aufrufe[ab:] if a.quelle == quelle]


def karte(tag, zeile, krit, when=None, leise=False):
    d = {"tag": tag, "live_update": True}
    if when is not None:
        d.update({"chronometer": True, "when": when})
    d.update({"critical_text": krit, "notification_icon": "mdi:ev-plug-type2", "notification_icon_color": "#A855F7",
              "progress_bar_color": "#A855F7", "url": URL})
    if leise:
        d["silent"] = True
    return ("melden", "handy", {"title": "Muster20 lädt", "message": zeile, "data": d})


def weg(tag):
    return ("melden", "handy", {"message": "clear_notification", "data": {"tag": tag}})


def merker(wert):
    return ("setzen", "merker", {"value": wert})


# --------------------------------------------------------------------------------------------------------------
# Werte wie in HA
# --------------------------------------------------------------------------------------------------------------
check("MD round wie HA: 0 Stellen ganze Zahl, sonst float (auch aus int), half-even wie Python",
      [M._rund(49.603), M._rund(0, 1), M._rund(-1, 1), M._rund(12.05, 2), M._rund(2.5), M._rund(3.5)] == [50, 0.0, -1.0, 12.05, 2, 4]
      and isinstance(M._rund(0, 1), float) and isinstance(M._rund(49.6), int))
check("MD int-Filter wie Jinja: '42' 42, '42.7' 42, '' und 'x' der Ersatz",
      [M._jint("42", 0), M._jint("42.7", 0), M._jint("", 0), M._jint("x", -1)] == [42, 42, 0, -1])
check("MD sum wie HAs Jinja (synchron: Pythons sum mit Ausgleich, echtes HA 03.12.): 10 x 0,1 = 1,0, 0,1 + 0,2 + 0,2 = 0,5, leer 0",
      M._jsum([0.1] * 10) == 1.0 and M._jsum([0.1, 0.2, 0.2]) == 0.5 and M._jsum([]) == 0 and isinstance(M._jsum([]), int))
check("MD to_json wie HA: ohne Leerzeichen, float bleibt float, Umlaute bleiben",
      M._json({"ab": "", "s": 80.0, "km": 8, "kwh": 0.0, "n": 0, "t": "ä"}) == '{"ab":"","s":80.0,"km":8,"kwh":0.0,"n":0,"t":"ä"}')

# --------------------------------------------------------------------------------------------------------------
# Vorlagen Restladezeit und "Ladeziel erreicht um" (25.11.2026: Ziel im Auto)
# --------------------------------------------------------------------------------------------------------------
t0 = T(30, 10, 0, 0)
q = M.Quellen(jetzt=t0, soc=W("70.0", 0, 0), ziel=W("80", 0, 0), punkte=W("1.152", 0, 0), leistung=W("10.5", 0, 0))
check("MD Restladezeit: (80 - 70) / 1,152 / 10,5 x 60 = 49,6 -> 50 min", M.restladezeit(q) == 50, str(M.restladezeit(q)))
check("MD Restladezeit: unter 1 kW, am Ziel, ueber dem Ziel, ohne Ladestand je None",
      [M.restladezeit(replace(q, leistung=W("0.9", 0, 0))), M.restladezeit(replace(q, soc=W("80", 0, 0))),
       M.restladezeit(replace(q, soc=W("80.5", 0, 0))), M.restladezeit(replace(q, soc=W("unavailable", 0, 0)))] == [None] * 4)
check("MD Restladezeit: ohne Punkte je kWh 1,165 (49,05 -> 49)", M.restladezeit(replace(q, punkte=None)) == 49)
check("MD erreicht um: jetzt + 2976,19 s, als Zeitsensor in UTC auf die Sekunde abgeschnitten",
      M.erreicht_um(q) == "2026-11-30T09:49:36+00:00", str(M.erreicht_um(q)))
check("MD erreicht um: ohne Laden None", M.erreicht_um(replace(q, leistung=W("0", 0, 0))) is None)

s = Sim()
for rolle, wert in (("soc", "70.0"), ("ziel", "80"), ("punkte", "1.152"), ("leistung", "10.5")):
    s.setze(t0, rolle, wert, still=True)
check("MD Vorlagen rechnen bei jedem Wechsel, auch waehrend des Starts", (s.z.restladezeit, s.z.erreicht_um) == ("50", "2026-11-30T09:49:36+00:00"))
s.setze(t0 + 20, "leistung", "10.5")  # nur Attribute: gleicher Zustand, neue Meldung
check("MD erreicht um rechnet auch bei einem Wechsel nur der Attribute neu (now() ist 20 s weiter)",
      s.z.erreicht_um == "2026-11-30T09:49:56+00:00" and s.z.restladezeit == "50", s.z.erreicht_um)
s.minute(t0 + 60)
check("MD erreicht um rechnet zur vollen Minute neu, solange geladen wird (now() in der Rechnung)", s.z.erreicht_um == "2026-11-30T09:50:36+00:00")
s.setze(t0 + 70, "leistung", "0.4")
s.minute(t0 + 120)
check("MD ohne Laden: beide unknown, keine Rechnung zur vollen Minute",
      (s.z.restladezeit, s.z.erreicht_um, s.z.erreicht_mit_zeit) == ("unknown", "unknown", False))
s.setze(t0 + 130, "leistung", "10.5")
s.setze(t0 + 131, "punkte", "0")
check("MD Punkte je kWh 0 beim Laden: die Vorlage wirft in HA, beide unavailable",
      (s.z.restladezeit, s.z.erreicht_um) == ("unavailable", "unavailable"))

# Teil 4 (Fund 4): beim Start rechnet HA beide Vorlagen neu (EVENT_HOMEASSISTANT_START), ohne this.state; ohne Leistung (die Box ist nach
# dem Neustart noch nicht da) beide unknown. Bis dahin behielt der Kern hier den Stand vor dem Halt.
s = Sim(M.Zustand(restladezeit="50", erreicht_um="2026-11-30T09:49:36+00:00", erreicht_mit_zeit=True))
for rolle, wert in (("soc", "70.0"), ("ziel", "80"), ("punkte", "1.152")):
    s.werte[rolle] = W(wert, t0 - 600, t0 - 600)
s.stopp(t0 - 60)
s.start(t0 + 30, vorlagen_um=t0)
check("MD Start: Restladezeit und Ladeziel erreicht rechnen neu wie in HA (ohne Leistung unknown)",
      (s.z.restladezeit, s.z.erreicht_um, s.z.erreicht_mit_zeit) == ("unknown", "unknown", False), f"{s.z.restladezeit} {s.z.erreicht_um}")
s = Sim(M.Zustand(restladezeit="40", erreicht_um="2026-11-30T09:30:00+00:00", erreicht_mit_zeit=True))
for rolle, wert in (("soc", "70.0"), ("ziel", "80"), ("punkte", "1.152"), ("leistung", "10.5")):
    s.werte[rolle] = W(wert, t0 - 600, t0 - 600)
s.stopp(t0 - 60)
s.start(t0 + 0.7, vorlagen_um=t0 + 0.2)
check("MD Start: 'erreicht um' mit der Zeit, zu der HA rechnete (Start von HA, nicht der eigene Start 0,5 s spaeter)",
      (s.z.restladezeit, s.z.erreicht_um) == ("50", "2026-11-30T09:49:36+00:00"), f"{s.z.restladezeit} {s.z.erreicht_um}")
s = Sim()
s.werte.update({rolle: W(wert, t0 - 600, t0 - 600) for rolle, wert in (("soc", "70.0"), ("ziel", "80"), ("punkte", "1.152"), ("leistung", "10.5"))})
s.start(t0 + 61, vorlagen_um=t0 + 59)
check("MD Start: lag nach HAs Rechnung eine volle Minute, rechnete HA da neu (now()): mit dieser Minute",
      s.z.erreicht_um == "2026-11-30T09:50:36+00:00", s.z.erreicht_um)

# --------------------------------------------------------------------------------------------------------------
# Lade-Timer
# --------------------------------------------------------------------------------------------------------------
def lt_lage(t_start):
    s = Sim()
    for rolle, wert in (("box", "Laedt"), ("soc", "70.0"), ("ziel", "80"), ("punkte", "1.152"), ("leistung", "10.5"),
                        ("vorklima_merker", ""), ("ladeart", "heizt")):
        s.setze(t_start - 600, rolle, wert, still=True)
    return s


s = lt_lage(t0)
eta0 = int(t0 - 600 + 2976.19)  # erreicht um, gerechnet beim letzten Wechsel der Vorlagen-Quellen (t0 - 600)
s.setze(t0, "ladeart", "laedt")
check("MD LT Start-Ausloeser: 30 s nach 'laedt' (davor nichts)", s.von("ladetimer") == [] and any(t.art == "lt_start" for t in s.z.termine))
s.bis(t0 + 30)
tag1 = f"muster20_laden_{int(t0 + 30)}"
check("MD LT Start nach 30 s: Merker 'Kennung;Fertig;Prozent;Ziel', dann die Karte mit Uhr, '70 % → 80 %' und 'fertig um'",
      s.von("ladetimer") == [merker(f"{tag1};{eta0};70;80"), karte(tag1, f"fertig um {hhmm(eta0)}", "70 % → 80 %", when=eta0)],
      str(s.von("ladetimer")))
n = len(s.aufrufe)
s.setze(t0 + 45, "soc", "71.0")
s.bis(t0 + 60)
check("MD LT Takt keine 60 s nach dem Start: kein Update (Schonfrist)", s.von("ladetimer", n) == [])
s.setze(t0 + 100, "soc", "71.3")
check("MD LT Takt wartet 2 s (28.11.): direkt danach noch nichts", s.von("ladetimer", n) == [])
s.bis(t0 + 102)
eta1 = int(t0 + 100 + (80 - 71.3) / 1.152 / 10.5 * 3600)
check("MD LT Update bei neuem vollen Prozent: leise, gleiche Kennung, Merker danach",
      s.von("ladetimer", n) == [karte(tag1, f"fertig um {hhmm(eta1)}", "71 % → 80 %", when=eta1, leise=True), merker(f"{tag1};{eta1};71;80")],
      str(s.von("ladetimer", n)))
n = len(s.aufrufe)
s.setze(t0 + 200, "leistung", "7.0")
s.bis(t0 + 210)
check("MD LT eine neue Leistung allein stoesst keinen Lauf an (nur Ladestand und Ziel)", s.von("ladetimer", n) == [])
s.setze(t0 + 220, "soc", "71.6")
s.bis(t0 + 222)
eta2 = int(t0 + 220 + (80 - 71.6) / 1.152 / 7.0 * 3600)
check("MD LT Update, wenn sich die Fertig-Zeit um mindestens 3 min verschiebt (gleiches Prozent)",
      s.von("ladetimer", n) == [karte(tag1, f"fertig um {hhmm(eta2)}", "71 % → 80 %", when=eta2, leise=True), merker(f"{tag1};{eta2};71;80")],
      str(s.von("ladetimer", n)))
n = len(s.aufrufe)
s.setze(t0 + 240, "soc", "71.7")
s.bis(t0 + 250)
check("MD LT kein Update bei weniger als 3 min Verschiebung", s.von("ladetimer", n) == [])
s.setze(t0 + 260, "soc", "71.4")  # gleiches Prozent, Fertig-Zeit (t0 + 260 + 3779 s) gut 2 min nach der gemerkten
s.bis(t0 + 262)
check("MD LT ... auch nicht bei gut 2 min (erst ab 180 s)", s.von("ladetimer", n) == [] and 60 <= abs(int(t0 + 260 + 8.6 / 1.152 / 7.0 * 3600) - eta2) < 180,
      str(int(t0 + 260 + 8.6 / 1.152 / 7.0 * 3600) - eta2))
s.setze(t0 + 300, "ziel", "90")
s.bis(t0 + 302)
eta3 = int(t0 + 300 + (90 - 71.4) / 1.152 / 7.0 * 3600)  # Ladestand zuletzt 71,4
check("MD LT Update bei neuem Ziel", s.von("ladetimer", n) == [karte(tag1, f"fertig um {hhmm(eta3)}", "71 % → 90 %", when=eta3, leise=True),
                                                             merker(f"{tag1};{eta3};71;90")], str(s.von("ladetimer", n)))
s.setze(t0 + 400, "ziel", "80")
s.bis(t0 + 402)
n = len(s.aufrufe)
s.setze(t0 + 500, "soc", "79.4")
s.bis(t0 + 503)
n = len(s.aufrufe)
t_ende = t0 + 600
s.setze(t_ende, "box", "Fahrzeug pausiert")
check("MD LT Ende bei 'Fahrzeug pausiert' ab Ziel - 1 (14.11.): Karte weg, Merker leer, Meldung am Ziel (tags laut)",
      s.von("ladetimer", n) == [weg(tag1), merker(""),
                                ("melden", "handy", {"title": "Muster20: 80 % erreicht", "message": f"Ladeziel erreicht um {hhmm(t_ende)}. Das Auto hat das Laden beendet.",
                                                     "data": {"tag": "muster20_ladeziel_erreicht", "url": URL, "push": {"interruption-level": "active"}}})],
      str(s.von("ladetimer", n)))
check("MD LT nach dem Ende ist der Merker leer und nichts laeuft", s.z.merker == "" and s.z.lt_lauf is None)

# nachts still; Pausiert und Beendet mit ihrem Text
for status, rest in (("Pausiert", ", Laden pausiert. Zum Abstecken in FOXcar „Beenden“ halten."),
                     ("Beendet", ". Die Ladung ist beendet, das Kabel kann ab.")):
    tn = T(30, 23, 30)
    s = lt_lage(tn)
    s.setze(tn, "ladeart", "laedt")
    s.bis(tn + 30)
    tag = f"muster20_laden_{int(tn + 30)}"
    s.setze(tn + 200, "soc", "79.2")
    s.bis(tn + 202)
    n = len(s.aufrufe)
    s.setze(tn + 300, "box", status)
    check(f"MD LT Ende bei '{status}': nachts (23-7 Uhr) still, Text je Status",
          s.von("ladetimer", n) == [weg(tag), merker(""),
                                    ("melden", "handy", {"title": "Muster20: 80 % erreicht", "message": f"Ladeziel erreicht um {hhmm(tn + 300)}{rest}",
                                                         "data": {"tag": "muster20_ladeziel_erreicht", "url": URL, "push": {"interruption-level": "passive"}}})],
          str(s.von("ladetimer", n)))

tn = T(30, 22, 30)
s = lt_lage(tn)
s.setze(tn, "ladeart", "laedt")
s.bis(tn + 30)
s.setze(tn + 200, "soc", "79.2")
s.bis(tn + 202)
s.setze(tn + 300, "box", "Beendet")
check("MD LT um 22:35 ist die Meldung am Ziel noch laut (still erst ab 23 Uhr)",
      s.von("ladetimer")[-1][2]["data"]["push"] == {"interruption-level": "active"}, str(s.von("ladetimer")[-1]))

# 'Fahrzeug pausiert' unter dem Ziel: erst nach 10 min ohne 'Laedt' abraeumen, ohne Meldung
s = lt_lage(t0)
s.setze(t0, "ladeart", "laedt")
s.bis(t0 + 30)
s.setze(t0 + 200, "soc", "75.0")
s.bis(t0 + 202)
n = len(s.aufrufe)
s.setze(t0 + 300, "box", "Fahrzeug pausiert")
s.bis(t0 + 899)
check("MD LT 'Fahrzeug pausiert' unter Ziel - 1: die Karte bleibt (Phasenwechsel und Pausen raeumen nicht ab)", s.von("ladetimer", n) == [])
s.bis(t0 + 900)
check("MD LT nach 10 min ohne 'Laedt': Karte weg, Merker leer, keine Meldung am Ziel",
      s.von("ladetimer", n) == [weg(tag1), merker("")], str(s.von("ladetimer", n)))
s = lt_lage(t0)
s.setze(t0, "ladeart", "laedt")
s.bis(t0 + 30)
n = len(s.aufrufe)
s.setze(t0 + 300.902, "box", "Startet")  # 28.11. 21:58:54.902: Box auf "Startet", HA raeumte um 22:08:54.903 ab
s.bis(t0 + 900.902)
check("MD LT nach genau 10 min ohne 'Laedt' auch mit Bruchteilen der Sekunde (HA laeuft ms danach; 28.11. 22:08:54)",
      s.von("ladetimer", n) == [weg(tag1), merker("")], str(s.von("ladetimer", n)))
z1 = M.Zustand(merker=f"{tag1};0;70;80", termine=(M.Termin(1795899534.9022038 + 600, 0, "lt_ende_lang", 1795899534.9022038),), nr=1)
q1 = M.Quellen(jetzt=1795899534.9022038 + 600, namen=NAMEN, box=W("Startet", 1795899534.902204, 1795900105.8655043))
check("MD LT die Marke gilt auf 1 ms (der Recorder legt dieselbe Wechselzeit mit 7 oder 6 Nachkommastellen ab), "
      "und die 10 min zaehlen trotz 599,9999998 s als erreicht (28.11. 22:08:54)",
      [(a.art, a.ziel) for a in M.schritt(z1, q1, M.Ereignis("zeit")).aufrufe] == [("melden", "handy"), ("setzen", "merker")])
s = lt_lage(t0)
s.setze(t0, "ladeart", "laedt")
s.bis(t0 + 30)
n = len(s.aufrufe)
s.setze(t0 + 300, "box", "Phasenwechsel")
s.setze(t0 + 375, "box", "Laedt")
s.bis(t0 + 1500)
check("MD LT ein Phasenwechsel (~75 s) raeumt nicht ab: zurueck auf 'Laedt' verfaellt die 10-min-Uhr", s.von("ladetimer", n) == [])

# Schonfrist und Warteschlange
s = lt_lage(t0)
s.setze(t0, "ladeart", "laedt")
s.bis(t0 + 30)
s.setze(t0 + 40, "soc", "79.5")
s.bis(t0 + 42)
n = len(s.aufrufe)
s.setze(t0 + 50, "box", "Pausiert")
check("MD LT Ende 20 s nach dem Start: die junge Karte bekommt ihre 60 s (Schonfrist), erst dann weg",
      s.von("ladetimer", n) == [] and s.z.lt_lauf is not None and s.z.lt_lauf.phase == "schonfrist" and s.z.lt_lauf.bis == t0 + 30 + 60)
for i in range(12):
    s.setze(t0 + 55 + i, "soc", f"{79.6 + i / 100:.2f}")
check("MD LT waehrend der Schonfrist warten Ausloeser (queued); hoechstens 10 Laeufe zusammen, der Rest verfaellt",
      len(s.z.lt_schlange) == 9, str(len(s.z.lt_schlange)))
s.bis(t0 + 90)
check("MD LT nach der Schonfrist: Karte weg, Merker leer, Meldung am Ziel",
      [a[2].get("message", "")[:14] for a in s.von("ladetimer", n)] == ["clear_notifica", "", "Ladeziel errei"], str(s.von("ladetimer", n)))
s.bis(t0 + 200)
check("MD LT die wartenden Takt-Laeufe danach: ohne Karte und ohne Laden tun sie nichts", len(s.von("ladetimer", n)) == 3 and s.z.lt_schlange == ())

# Was keine Karte bekommt
s = lt_lage(t0)
s.setze(t0, "ladeart", "laedt")
s.setze(t0 + 10, "ladeart", "heizt")
s.bis(t0 + 100)
check("MD LT 'laedt' keine 30 s: kein Start", s.von("ladetimer") == [])
s = lt_lage(t0)
s.setze(t0, "ladeart", "laedt")
s.setze(t0 + 5, "soc", "70.5")
s.bis(t0 + 8)
check("MD LT ein Takt in den ersten 25 s nach 'laedt' startet nichts (das Auto muss selbst laden melden, 23.11.)", s.von("ladetimer") == [])
s = lt_lage(t0)
s.setze(t0 - 5, "vorklima_merker", "1795994400;80")
s.setze(t0, "ladeart", "laedt")
s.bis(t0 + 100)
check("MD LT keine Karte, solange die Vorklimatisierung die Box freigegeben hat (Merker mit Ziffer, 23.11.)", s.von("ladetimer") == [])
s = lt_lage(t0)
s.setze(t0 - 5, "box", "Pausiert")
s.setze(t0, "ladeart", "laedt")
s.bis(t0 + 100)
check("MD LT ohne 'Laedt' der Box kein Start", s.von("ladetimer") == [])
s = lt_lage(t0)
s.setze(t0 - 5, "leistung", "0.5")
s.setze(t0, "ladeart", "laedt")
s.bis(t0 + 30)
check("MD LT ohne Fertig-Zeit: Karte ohne Uhr mit 'Restzeit folgt'",
      s.von("ladetimer") == [merker(f"{tag1};0;70;80"), karte(tag1, "Restzeit folgt", "70 % → 80 %")], str(s.von("ladetimer")))
s = lt_lage(t0)
s.setze(t0 - 5, "leistung", "0.5")
s.setze(t0 - 4, "soc", "81.2")
s.setze(t0, "ladeart", "laedt")
s.bis(t0 + 30)
check("MD LT ueber dem Ziel: 'über dem Ladeziel', ohne Ladestand 'bis 80 %'",
      s.von("ladetimer")[1][2]["message"] == "über dem Ladeziel" and s.von("ladetimer")[1][2]["data"]["critical_text"] == "81 % → 80 %")
s = lt_lage(t0)
s.setze(t0 - 4, "soc", "unavailable")
s.setze(t0, "ladeart", "laedt")
s.bis(t0 + 30)
check("MD LT ohne Ladestand: 'bis 80 %' und 'Restzeit folgt'",
      s.von("ladetimer")[1][2]["data"]["critical_text"] == "bis 80 %" and s.von("ladetimer")[1][2]["message"] == "Restzeit folgt")

# alte Fertig-Zeit aus dem Merker, wenn die Vorlage gerade keine hat
s = lt_lage(t0)
s.setze(t0, "ladeart", "laedt")
s.bis(t0 + 30)
s.setze(t0 + 90, "leistung", "0.8")
n = len(s.aufrufe)
s.setze(t0 + 100, "soc", "71.1")
s.bis(t0 + 102)
check("MD LT faellt die Fertig-Zeit kurz weg, bleibt die alte aus dem Merker stehen",
      s.von("ladetimer", n) == [karte(tag1, f"fertig um {hhmm(eta0)}", "71 % → 80 %", when=eta0, leise=True), merker(f"{tag1};{eta0};71;80")],
      str(s.von("ladetimer", n)))

# Neustart: 2 min warten, dann mit der Kennung aus dem Merker weiter
s = lt_lage(t0)
s.z = replace(s.z, merker=f"muster20_laden_{int(t0 - 3600)};{int(t0 + 1800)};70;80")
s.stopp(t0)
s.setze(t0 + 30, "soc", "72.0", still=True)
# Teil 4: HA rechnete die beiden Vorlagen zuletzt beim Wechsel des Ladestands (t0 + 30, waehrend des Starts); diese Zeit gibt der
# Schatten beim Start mit (vorlagen_um), denn seit Fund 4 rechnet der Kern die Vorlagen beim Start neu wie HA
s.start(t0 + 60, vorlagen_um=t0 + 30)
n = len(s.aufrufe)
s.bis(t0 + 179)
check("MD LT nach dem Start von HA erst 2 min warten", s.von("ladetimer", n) == [])
s.bis(t0 + 180)
eta_n = int(t0 + 30 + (80 - 72.0) / 1.152 / 10.5 * 3600)
check("MD LT nach 2 min mit der Kennung aus dem Merker weiter (hier Update)",
      s.von("ladetimer", n) == [karte(f"muster20_laden_{int(t0 - 3600)}", f"fertig um {hhmm(eta_n)}", "72 % → 80 %", when=eta_n, leise=True),
                                merker(f"muster20_laden_{int(t0 - 3600)};{eta_n};72;80")], str(s.von("ladetimer", n)))

# 7 h 45 min: neue Karte, die alte geht weg
s = lt_lage(t0)
alt = f"muster20_laden_{int(t0 - 27900)}"
s.z = replace(s.z, merker=f"{alt};{eta0};69;80")
s.setze(t0 - 100, "ladeart", "laedt", still=True)
n = len(s.aufrufe)
s.setze(t0, "soc", "70.2")
s.bis(t0 + 2)
tag_n = f"muster20_laden_{int(t0 + 2)}"
eta_7 = int(t0 + (80 - 70.2) / 1.152 / 10.5 * 3600)
check("MD LT nach 7 h 45 min eine neue Karte (iOS beendet jede nach 8 h): alte weg, Merker, neue",
      s.von("ladetimer", n) == [weg(alt), merker(f"{tag_n};{eta_7};70;80"), karte(tag_n, f"fertig um {hhmm(eta_7)}", "70 % → 80 %", when=eta_7)],
      str(s.von("ladetimer", n)))

# --------------------------------------------------------------------------------------------------------------
# Reicht noch bis zur Reserve
# --------------------------------------------------------------------------------------------------------------
def fahrt(tag, h0, m0, h1, m1, km, kwh, s0, s1):
    b = datetime(2026, 11, tag, h0, m0, tzinfo=ZONE).isoformat()
    e = datetime(2026, 11, tag, h1, m1, tzinfo=ZONE).isoformat()
    return M.Fahrt(b, e, f"Fahrt\\nDaten: fmt=1;b=x;e=x;k0=1;k1=2;km={km};s0={s0};s1={s1};kwh={kwh};verbrauch=1;akku=1;km_genau=0")


F1 = fahrt(20, 8, 0, 8, 30, 12.3, 3.1, 80.0, 76.0)
F2 = fahrt(22, 17, 0, 17, 20, 8.0, 2.0, 76.0, 73.5)
F3 = fahrt(25, 7, 30, 8, 0, 15.0, 4.2, 80.0, 75.0)  # davor geladen: 73,5 -> 80
F4 = fahrt(28, 18, 0, 18, 15, 5.0, 1.5, 75.0, 73.6)
jr = T(30, 12, 0)
qr = M.Quellen(jetzt=jr, soc=W("73.0", 0, 0), ziel=W("80", 0, 0), versatz=W("3.0", 0, 0), reserve=W("20.0", 0, 0),
               akku_netto=W("77.0", 0, 0), fahrten=(F4, F2, F3, F1))
erg = M.reicht_noch(qr, "")
kwh14 = 3.1 + 2.0 + 4.2 + 1.5
pro_tag = kwh14 / 10.5  # vom 20.11. 00:00 (erste Fahrt) bis 30.11. 12:00
check("MD Reserve: Verbrauch je Tag = kWh der Fahrten / abgedeckte Tage ab 00:00 der ersten (10,5)",
      erg["pro_tag"] == round(pro_tag, 1) == 1.0, str(erg))
check("MD Reserve: reicht = (Ladestand - Versatz - Reserve) x Akku / 100 / Verbrauch (23.11.: mit der App-Zahl)",
      erg["reicht"] == round(50 * 77 / 100 / pro_tag, 1) == 37.4, str(erg))
check("MD Reserve: seit der Ladung vor der dritten Fahrt (Sprung 73,5 -> 80 >= 1,5): 2 Fahrten, 20 km, 5,7 kWh, ab ihrem Beginn, s 80",
      {k: erg[k] for k in ("km", "kwh", "n", "ab", "s")} == {"km": 20, "kwh": round(4.2 + 1.5, 1), "n": 2, "ab": "2026-11-25T07:30:00+01:00", "s": 80.0},
      str(erg))
s = Sim()
s.fahrten = (F1, F2, F3, F4)
for rolle, wert in (("soc", "73.0"), ("ziel", "80"), ("versatz", "3.0"), ("reserve", "20.0"), ("akku_netto", "77.0")):
    s.setze(jr - 60, rolle, wert, still=True)
s.minute(jr)
check("MD Reserve laeuft zur zehnten Minute: Tage, Verbrauch, dann 'seit Ladung' als JSON wie to_json",
      s.von("reserve") == [("setzen", "reicht_tage", {"value": 37.4}), ("setzen", "pro_tag", {"value": 1.0}),
                           ("setzen", "seit_ladung", {"value": '{"ab":"2026-11-25T07:30:00+01:00","s":80.0,"km":20,"kwh":5.7,"n":2}'})],
      str(s.von("reserve")))
n = len(s.aufrufe)
s.minute(jr + 300)
check("MD Reserve laeuft nicht zur fuenften Minute", s.von("reserve", n) == [])
erg = M.reicht_noch(replace(qr, soc=W("80.0", 0, 0)), "")
check("MD Reserve: seit der letzten Fahrt geladen (73,6 -> 80): keine Fahrt seitdem, ab jetzt, s = Ladestand",
      {k: erg[k] for k in ("km", "kwh", "n", "ab", "s")} == {"km": 0, "kwh": 0.0, "n": 0, "ab": "2026-11-30T12:00:00+01:00", "s": 80.0}
      and isinstance(erg["kwh"], float), str(erg))
gespeichert = '{"ab":"2026-11-30T12:00:00+01:00","s":80.0,"km":0,"kwh":0.0,"n":0}'
erg = M.reicht_noch(replace(qr, jetzt=jr + 600, soc=W("79.9", 0, 0)), gespeichert)
check("MD Reserve: gespeicherte Ladung nach der letzten Fahrt bleibt mit ihrem ab und s (Ladestand faellt nur leicht)",
      (erg["ab"], erg["s"], erg["n"]) == ("2026-11-30T12:00:00+01:00", 80.0, 0), str(erg))
A = '{"ab":"2026-11-25T07:30:00+01:00","s":80.0,"km":20,"kwh":5.7,"n":2}'
F5 = fahrt(29, 9, 0, 9, 30, 6.0, 1.8, 76.0, 74.0)  # 73,6 -> 76: abgebrochene Ladung, unter Ziel/s - 1 = 79
erg = M.reicht_noch(replace(qr, fahrten=(F1, F2, F3, F4, F5), soc=W("74.0", 0, 0)), A)
check("MD Reserve: eine abgebrochene Ladung setzt nicht zurueck (21.11.: erst ab dem alten Stand bzw. Ziel - 1)",
      (erg["n"], erg["km"], erg["ab"], erg["s"]) == (3, 26, "2026-11-25T07:30:00+01:00", 80.0), str(erg))
erg = M.reicht_noch(replace(qr, fahrten=(F1, F2, fahrt(25, 7, 30, 8, 0, 15.0, 4.2, 75.5, 75.0), F4)), "")
check("MD Reserve: ein Sprung um 2 Punkte zwischen zwei Fahrten ist eine Ladung (ab 1,5)", (erg["n"], erg["s"]) == (2, 75.5), str(erg))
F5v = fahrt(29, 9, 0, 9, 30, 6.0, 1.8, 79.5, 77.0)
erg = M.reicht_noch(replace(qr, fahrten=(F1, F2, F3, F4, F5v), soc=W("77.0", 0, 0)), A)
check("MD Reserve: eine vollstaendige Ladung (bis Ziel - 1) setzt zurueck", (erg["n"], erg["km"], erg["s"]) == (1, 6, 79.5), str(erg))
erg = M.reicht_noch(replace(qr, fahrten=(fahrt(20, 8, 0, 8, 30, 3.0, 1.0, 80.0, 79.0),)), "")
check("MD Reserve: Verbrauch unter 0,3 kWh je Tag: reicht -1 (unbekannt), als float wie HAs round(1)",
      erg["reicht"] == -1.0 and isinstance(erg["reicht"], float) and erg["pro_tag"] == 0.1, str(erg))
erg = M.reicht_noch(replace(qr, fahrten=()), "")
check("MD Reserve: ohne Fahrten Verbrauch und reicht -1, 'seit Ladung' leer mit s -1.0",
      erg == {"km": 0, "kwh": 0.0, "n": 0, "ab": "", "s": -1.0, "pro_tag": -1.0, "reicht": -1.0}, str(erg))
vor14 = fahrt(16, 11, 0, 12, 0, 50.0, 10.0, 90.0, 80.0)  # endet genau 14 Tage vor jetzt: liegt nicht mehr im Fenster
erg = M.reicht_noch(replace(qr, fahrten=(vor14, F1, F2, F3, F4)), "")
check("MD Reserve: das Fenster ist jetzt - 14 Tage bis jetzt + 1 min, was davor endet, zaehlt nicht", erg["pro_tag"] == 1.0, str(erg))
erg = M.reicht_noch(replace(qr, fahrten=(F1, F2, F3, F4, fahrt(30, 12, 0, 12, 30, 1.0, 10.5, 73.0, 70.0))), "")
check("MD Reserve: ... und eine Fahrt, die genau jetzt beginnt, zaehlt mit (das Fenster reicht bis jetzt + 1 min)",
      erg["pro_tag"] == round((kwh14 + 10.5) / 10.5, 1) == 2.0, str(erg))
# 03.12.2026: ein genauer Gleichstand x,x5 rundet HA ab, weil das zweite now() der Vorlage (tage14) spaeter kommt als das erste
# (start14): bei vollem Fenster ist tage14 etwas groesser als 14 (26.11. 8,5, 02.12. 9,4, 03.12. 8,9; 950 Laeufe nachgerechnet)
voll_b = (fahrt(16, 13, 0, 13, 30, 9.0, 8.9, 80.0, 70.0), fahrt(20, 8, 0, 8, 30, 4.0, 3.8, 70.0, 66.0), fahrt(25, 8, 0, 8, 30, 1.0, 0.6, 66.0, 65.0))
voll_a = (fahrt(16, 13, 0, 13, 30, 9.0, 2.4, 80.0, 70.0), fahrt(20, 8, 0, 8, 30, 4.0, 5.1, 70.0, 66.0), fahrt(25, 8, 0, 8, 30, 1.0, 5.8, 66.0, 65.0))
erg_b, erg_a = M.reicht_noch(replace(qr, fahrten=voll_b), ""), M.reicht_noch(replace(qr, fahrten=voll_a), "")
check("MD Reserve: volles Fenster, 13,3 kWh / 14 = 0,95 genau: HA rundet ab (0,9), auch wo die Summe knapp darueber liegt",
      erg_b["pro_tag"] == erg_a["pro_tag"] == 0.9 and round(sum([8.9, 3.8, 0.6], 0) / 14, 1) == 1.0
      and round((2.4 + 5.1 + 5.8) / 14, 1) == 1.0, f"{erg_b} {erg_a}")
seit3 = (fahrt(26, 8, 0, 8, 30, 24.6, 0.5, 80.0, 79.5), fahrt(27, 8, 0, 8, 30, 14.3, 0.5, 79.5, 79.0), fahrt(28, 8, 0, 8, 30, 19.6, 0.5, 79.0, 78.5))
erg = M.reicht_noch(replace(qr, fahrten=seit3), "")
check("MD Reserve: km seit der Ladung mit Pythons sum (24,6 + 14,3 + 19,6 = 58,5, gerundet 58 wie echtes HA; von links 59)",
      (erg["km"], erg["n"]) == (58, 3) and round(24.6 + 14.3 + 19.6) == 59, str(erg))
s = Sim()
s.fahrten = tuple(fahrt(28, 8, i, 8, i + 1, 1.0, 1000.0, 80.0, 79.0) for i in range(3))
s.setze(jr - 60, "soc", "73.0", still=True)
s.minute(jr)
check("MD Reserve: Verbrauch ueber 200 (Grenze des Helfers): HA wirft beim zweiten Setzen, 'seit Ladung' bleibt",
      [a[1] for a in s.von("reserve")] == ["reicht_tage"] and s.z.seit_ladung == "", str(s.von("reserve")))

# --------------------------------------------------------------------------------------------------------------
# 12-V-Batterie
# --------------------------------------------------------------------------------------------------------------
tv = T(30, 2, 0)
s = Sim()
s.setze(tv - 60, "bordspannung", "12.70", still=True)
s.start(tv - 30)
s.setze(tv, "bordspannung", "12.10")
s.setze(tv + 1800, "bordspannung", "12.05")
s.bis(tv + 4199)
check("MD 12V unter 12,2 V: 70 min warten, Wechsel darunter halten die Uhr", s.von("v122") == [] and s.von("v119") == [])
s.bis(tv + 4200)
check("MD 12V nach 70 min unter 12,2 V die Warnung mit der Spannung (round 2)",
      s.von("v122") == [("melden", "handy", {"title": "Muster04: 12-V-Batterie schwach",
                                             "message": "Bordspannung 12.05 V seit über einer Stunde, die 12-V-Batterie ist etwa halb voll. Zum Nachladen das Auto 15–30 Minuten einschalten."})]
      and s.von("v119") == [], str(s.von("v122")))
s.setze(tv + 5000, "bordspannung", "12.08")
s.bis(tv + 10000)
check("MD 12V nach der Meldung entschaerft, bis die Spannung wieder darueber lag", len(s.von("v122")) == 1)
s.setze(tv + 11000, "bordspannung", "12.75")
s.setze(tv + 12000, "bordspannung", "12.10")
s.bis(tv + 12000 + 4200)
check("MD 12V wieder darueber und darunter: wieder scharf, wieder eine Warnung", len(s.von("v122")) == 2)
s = Sim()
s.setze(tv - 60, "bordspannung", "12.70", still=True)
s.start(tv - 30)
s.setze(tv, "bordspannung", "12.15")
s.setze(tv + 3000, "bordspannung", "12.30")
s.bis(tv + 9000)
check("MD 12V zurueck ueber 12,2 V vor 70 min: keine Meldung", s.von("v122") == [])
s.setze(tv + 9100, "bordspannung", "12.10")
s.setze(tv + 9200, "bordspannung", "unavailable")
s.setze(tv + 9300, "bordspannung", "12.10")
s.bis(tv + 9100 + 4200)
check("MD 12V unavailable unterbricht: die Uhr beginnt danach neu", s.von("v122") == [])
s.bis(tv + 9300 + 4200)
check("MD 12V ... und meldet 70 min nach dem neuen Beginn", len(s.von("v122")) == 1)
s = Sim()
s.setze(tv - 60, "bordspannung", "12.70", still=True)
s.start(tv - 30)
s.setze(tv, "bordspannung", "11.80")
s.setze(tv + 600, "bordspannung", "0")
s.bis(tv + 5000)
check("MD 12V 0 V (Tracker ohne Strom) zaehlt nicht: am Ende keine Meldung (Bedingung ueber 5)", s.von("v122") == [] and s.von("v119") == [])
s = Sim()
s.setze(tv - 60, "bordspannung", "12.70", still=True)
s.start(tv - 30)
s.setze(tv, "bordspannung", "11.85")
s.bis(tv + 4200)
check("MD 12V unter 11,9 V: Warnung und die dringende Meldung (time-sensitive)",
      s.von("v119") == [("melden", "handy", {"title": "Muster04: 12-V-Batterie fast leer",
                                             "message": "Bordspannung 11.85 V – das Auto startet womöglich nicht mehr zuverlässig. Bitte bald einschalten und etwa 30 Minuten eingeschaltet lassen, dann lädt es die 12-V-Batterie aus dem großen Akku nach.",
                                             "data": {"push": {"interruption-level": "time-sensitive"}}})]
      and len(s.von("v122")) == 1, str(s.von("v119")))
s = Sim()
s.setze(tv - 60, "bordspannung", "12.00", still=True)
s.start(tv - 30)
s.setze(tv, "bordspannung", "12.10")
s.bis(tv + 9000)
check("MD 12V liegt die Spannung beim Start schon darunter: keine Meldung, bis sie einmal darueber war", s.von("v122") == [])

# --------------------------------------------------------------------------------------------------------------
# Auto-Waechter
# --------------------------------------------------------------------------------------------------------------
tw = T(29, 23, 0)
s = Sim()
for rolle, wert in (("waechter", "off"), ("zuendung", "off"), ("bewegung", "off"), ("ort", "home"), ("km_stand", "12345.6"), ("tempo", "0")):
    s.setze(tw - 600, rolle, wert, still=True)
s.setze(tw, "waechter", "on")
check("MD W einschalten: Merker leer, Bestaetigung mit Link auf FOXcar",
      s.von("waechter") == [("setzen", "waechter_merker", {"value": ""}),
                            ("melden", "handy", {"title": "Auto-Wächter an", "message": "Ich melde dir, wenn das Auto eingeschaltet wird, wenn es fährt und wenn es wieder aus ist. Kommt es nach Hause, schaltet sich der Wächter aus.",
                                                 "data": {"url": URL}})], str(s.von("waechter")))
ZK = {"url": URL, "push": {"interruption-level": "time-sensitive"}}
s.setze(tw + 60, "ort", "not_home")
n = len(s.aufrufe)
s.setze(tw + 360, "zuendung", "on")
check("MD W Auto eingeschaltet: erst wartet der Lauf bis 60 s auf das Ausschalten (30.11.), noch keine Meldung",
      s.von("waechter", n) == [] and s.z.w_lauf is not None and M.naechster_termin(s.z) == tw + 420, str(s.von("waechter", n)))
s.bis(tw + 420)
check("MD W Auto eingeschaltet: nach 60 s noch an: Merker {t (Einschaltzeit), km}, zeitkritische Meldung 'seit' mit der Uhrzeit des Einschaltens",
      s.von("waechter", n) == [("setzen", "waechter_merker", {"value": '{"t":"2026-11-29T23:06:00+01:00","km":12345.6}'}),
                               ("melden", "handy", {"title": "Auto eingeschaltet", "message": "Das Auto ist seit 23:06 eingeschaltet.", "data": ZK})]
      and s.z.w_lauf is None, str(s.von("waechter", n)))
n = len(s.aufrufe)
s.setze(tw + 599, "tempo", "23.4")
s.setze(tw + 600, "bewegung", "on")
check("MD W Auto faehrt: Merker mit f, Meldung mit km/h",
      s.von("waechter", n) == [("setzen", "waechter_merker", {"value": '{"t":"2026-11-29T23:06:00+01:00","km":12345.6,"f":"2026-11-29T23:10:00+01:00"}'}),
                               ("melden", "handy", {"title": "Auto fährt", "message": "Das Auto fährt seit 23:10 (23 km/h).", "data": ZK})],
      str(s.von("waechter", n)))
n = len(s.aufrufe)
s.setze(tw + 800, "bewegung", "off")
s.setze(tw + 900, "bewegung", "on")
check("MD W faehrt erneut binnen 10 min: keine Meldung", s.von("waechter", n) == [])
s.setze(tw + 1250, "bewegung", "off")
s.setze(tw + 1259, "tempo", "0.4")
s.setze(tw + 1260, "bewegung", "on")
check("MD W nach 10 min wieder eine Fahr-Meldung (unter 1 km/h ohne Tempo)",
      [a[2]["message"] for a in s.von("waechter", n) if a[0] == "melden"] == ["Das Auto fährt seit 23:21."], str(s.von("waechter", n)))
n = len(s.aufrufe)
s.setze(tw + 2399, "km_stand", "12352.9")
s.setze(tw + 2400, "zuendung", "off")
check("MD W wieder aus: Dauer seit dem Einschalten (34 min) und km mit Komma, Merker leer",
      s.von("waechter", n) == [("setzen", "waechter_merker", {"value": ""}),
                               ("melden", "handy", {"title": "Auto wieder aus", "message": "Das Auto wurde um 23:40 ausgeschaltet, nach 34 min. Laut Tracker gefahren: 7,3 km.", "data": ZK})],
      str(s.von("waechter", n)))
n = len(s.aufrufe)
s.setze(tw + 2500, "tempo", "5")
s.setze(tw + 2501, "bewegung", "off")
s.setze(tw + 2502, "bewegung", "on")
check("MD W faehrt bei Zuendung aus: Hinweis auf Abschleppen",
      [a[2]["message"] for a in s.von("waechter", n) if a[0] == "melden"] == ["Das Auto fährt seit 23:41 (5 km/h). Die Zündung ist aus – wird es abgeschleppt oder verladen?"],
      str(s.von("waechter", n)))
n = len(s.aufrufe)
s.setze(tw + 3000, "ort", "home")
check("MD W nach Hause (not_home -> home): Merker {g: zuhause}, dann ausschalten",
      s.von("waechter", n) == [("setzen", "waechter_merker", {"value": '{"g":"zuhause"}'}), ("ausschalten", "waechter", {})], str(s.von("waechter", n)))
n = len(s.aufrufe)
s.setze(tw + 3001, "waechter", "off")
check("MD W ausgeschaltet nach der Heimkehr: 'Das Auto ist wieder zu Hause.' vorneweg",
      s.von("waechter", n) == [("setzen", "waechter_merker", {"value": ""}),
                               ("melden", "handy", {"title": "Auto-Wächter aus", "message": "Das Auto ist wieder zu Hause. Es kommen keine Meldungen mehr, wenn das Auto eingeschaltet oder bewegt wird.",
                                                    "data": {"url": URL}})], str(s.von("waechter", n)))
n = len(s.aufrufe)
s.setze(tw + 4000, "zuendung", "on")
s.setze(tw + 4100, "ort", "not_home")
s.setze(tw + 4200, "bewegung", "off")
s.setze(tw + 4300, "bewegung", "on")
check("MD W aus: Einschalten und Fahren melden nichts", s.von("waechter", n) == [])
s = Sim()
for rolle, wert in (("waechter", "on"), ("zuendung", "unavailable"), ("ort", "Arbeit"), ("km_stand", "unknown")):
    s.setze(tw - 600, rolle, wert, still=True)
s.setze(tw, "zuendung", "on")
s.setze(tw + 60, "ort", "home")
check("MD W aus unavailable und aus einer Zone zaehlt nicht (Ausloeser mit from)", s.von("waechter") == [])
s.setze(tw + 120, "zuendung", "off")
check("MD W wieder aus ohne Merker: Dauer seit dem Wechsel auf an, km unbekannt",
      [a[2]["message"] for a in s.von("waechter") if a[0] == "melden"] == ["Das Auto wurde um 23:02 ausgeschaltet, nach 2 min. Laut Tracker gefahren: unbekannt."],
      str(s.von("waechter")))
s = Sim()
for rolle, wert in (("waechter", "on"), ("zuendung", "off"), ("km_stand", "100.0")):
    s.setze(tw - 600, rolle, wert, still=True)
s.setze(tw, "zuendung", "on")
s.setze(tw + 300, "zuendung", "off")
check("MD W ein paar Meter: '0,0 km (ein paar Meter im Schritttempo zählt der Tracker nicht)'",
      s.von("waechter")[-1][2]["message"].endswith("gefahren: 0,0 km (ein paar Meter im Schritttempo zählt der Tracker nicht)."), str(s.von("waechter")))
s = Sim()
s.setze(tw - 600, "waechter", "off", still=True)
s.setze(tw, "waechter", "on", still=True)
check("MD W waehrend des Starts zaehlt nichts", s.von("waechter") == [])

# 30.11.2026 18:51 (Wallbox-Chat, Muster26: "ja zusammenfassen"): kurzes An und Aus wird eine Meldung
def w_sim(an=True):
    s = Sim()
    for rolle, wert in (("waechter", "on" if an else "off"), ("zuendung", "off"), ("bewegung", "off"), ("ort", "not_home"),
                        ("km_stand", "200.0"), ("tempo", "0")):
        s.setze(tw - 600, rolle, wert, still=True)
    return s
s = w_sim()
s.setze(tw, "zuendung", "on")
s.setze(tw + 20, "zuendung", "off")
check("MD W kurz (20 s): eine Meldung 'Auto kurz eingeschaltet' mit der Uhrzeit des Einschaltens, Merker {k}; der Aus-Lauf danach leert nur den Merker",
      s.von("waechter") == [("setzen", "waechter_merker", {"value": '{"k":"2026-11-29T23:00:20+01:00"}'}),
                            ("melden", "handy", {"title": "Auto kurz eingeschaltet", "message": "Das Auto war um 23:00 für 20 s eingeschaltet.", "data": ZK}),
                            ("setzen", "waechter_merker", {"value": ""})]
      and s.z.w_lauf is None and s.z.w_schlange == () and M.naechster_termin(s.z) is None, str(s.von("waechter")))
s = w_sim()
s.setze(tw, "zuendung", "on")
s.setze(tw + 0.4, "zuendung", "off")
check("MD W kurz unter einer halben Sekunde: 'für 1 s' (mindestens 1)",
      [a[2]["message"] for a in s.von("waechter") if a[0] == "melden"] == ["Das Auto war um 23:00 für 1 s eingeschaltet."], str(s.von("waechter")))
s = w_sim()
s.setze(tw + 59.5, "zuendung", "on")
s.setze(tw + 119, "zuendung", "off")
check("MD W kurz 59,5 s: gerundet wie HA (round), Uhrzeit vom Start des Laufs",
      [a[2]["message"] for a in s.von("waechter") if a[0] == "melden"] == ["Das Auto war um 23:00 für 60 s eingeschaltet."], str(s.von("waechter")))
s = w_sim()
s.setze(tw, "zuendung", "on")
s.setze(tw + 30, "km_stand", "201.2")
s.setze(tw + 125, "zuendung", "off")
check("MD W 61 s und mehr: erst nach 60 s 'Auto eingeschaltet' (km vom Start des Laufs), beim Ausschalten 'Auto wieder aus' mit Dauer und km",
      [(a[0], a[2].get("title"), a[2].get("message") or a[2].get("value")) for a in s.von("waechter")]
      == [("setzen", None, '{"t":"2026-11-29T23:00:00+01:00","km":200.0}'),
          ("melden", "Auto eingeschaltet", "Das Auto ist seit 23:00 eingeschaltet."),
          ("setzen", None, ""),
          ("melden", "Auto wieder aus", "Das Auto wurde um 23:02 ausgeschaltet, nach 2 min. Laut Tracker gefahren: 1,2 km.")],
      str(s.von("waechter")))
s = w_sim()
s.setze(tw, "zuendung", "on")
s.setze(tw + 9, "tempo", "12")
s.setze(tw + 10, "bewegung", "on")
check("MD W faehrt waehrend des Wartens: der Lauf wartet in der Schlange (queued), noch keine Meldung",
      s.von("waechter") == [] and len(s.z.w_schlange) == 1 and s.z.w_schlange[0].art == "faehrt", str(s.von("waechter")))
s.bis(tw + 60)
check("MD W faehrt waehrend des Wartens: nach 60 s erst 'Auto eingeschaltet', dann 'Auto fährt' mit der Uhrzeit seines Starts",
      [(a[2].get("title"), a[2].get("message")) for a in s.von("waechter") if a[0] == "melden"]
      == [("Auto eingeschaltet", "Das Auto ist seit 23:00 eingeschaltet."), ("Auto fährt", "Das Auto fährt seit 23:01 (12 km/h).")]
      and s.z.w_schlange == (), str(s.von("waechter")))
s = w_sim()
s.setze(tw, "zuendung", "on")
s.setze(tw + 10, "bewegung", "on")
s.setze(tw + 30, "zuendung", "off")
check("MD W faehrt und aus binnen 60 s: kurz, dann der Fahr-Lauf (ersetzt k, Zuendung aus: Hinweis), dann der Aus-Lauf wie HA ohne t und km",
      [(a[2].get("title"), a[2].get("message")) for a in s.von("waechter") if a[0] == "melden"]
      == [("Auto kurz eingeschaltet", "Das Auto war um 23:00 für 30 s eingeschaltet."),
          ("Auto fährt", "Das Auto fährt seit 23:00. Die Zündung ist aus – wird es abgeschleppt oder verladen?"),
          ("Auto wieder aus", "Das Auto wurde um 23:00 ausgeschaltet, nach 0 min. Laut Tracker gefahren: unbekannt.")],
      str(s.von("waechter")))
s = w_sim()
s.setze(tw, "zuendung", "on")
s.setze(tw + 10, "zuendung", "unavailable")
s.setze(tw + 20, "zuendung", "off")
s.bis(tw + 60)
check("MD W ueber unavailable aus: das Warten hoert es nicht (from on), nach 60 s zaehlt der Zustand: kurz, Sekunden bis zum letzten Wechsel",
      s.von("waechter") == [("setzen", "waechter_merker", {"value": '{"k":"2026-11-29T23:01:00+01:00"}'}),
                            ("melden", "handy", {"title": "Auto kurz eingeschaltet", "message": "Das Auto war um 23:00 für 20 s eingeschaltet.", "data": ZK})],
      str(s.von("waechter")))
s = w_sim(an=False)
s.setze(tw, "zuendung", "on")
s.setze(tw + 20, "zuendung", "off")
check("MD W Waechter aus: der Lauf 'an' wartet nicht, nichts gemeldet", s.von("waechter") == [] and s.z.w_lauf is None and M.naechster_termin(s.z) is None)
s = w_sim()
s.setze(tw, "zuendung", "on")
s.setze(tw + 30, "waechter", "off")
s.bis(tw + 60)
check("MD W ausgeschaltet waehrend des Wartens: der Lauf 'an' meldet nach 60 s trotzdem (Bedingung galt beim Start), danach 'Auto-Wächter aus'",
      [a[2].get("title") for a in s.von("waechter") if a[0] == "melden"] == ["Auto eingeschaltet", "Auto-Wächter aus"], str(s.von("waechter")))
s = w_sim()
s.setze(tw, "zuendung", "on")
s.stopp(tw + 30)
s.bis(tw + 120)
check("MD W Stopp waehrend des Wartens: der Lauf endet ohne Meldung", s.von("waechter") == [] and s.z.w_lauf is None)
s = w_sim()
for i in range(12):
    s.setze(tw + 1 + i, "waechter", "off" if i % 2 == 0 else "on")
check("MD W hoechstens 10 Laeufe (max 10): ohne wartenden Lauf laeuft jeder Schalterwechsel sofort", len([a for a in s.von("waechter") if a[0] == "melden"]) == 12)
s = w_sim()
s.setze(tw, "zuendung", "on")
for i in range(20):
    s.setze(tw + 1 + i, "bewegung", "on" if i % 2 == 0 else "off")
check("MD W hoechstens 10 Laeufe: hinter dem wartenden Lauf 9 in der Schlange, der zehnte Fahr-Ausloeser faellt weg",
      len(s.z.w_schlange) == 9 and any("verworfen" in x for x in s.spur), f"{len(s.z.w_schlange)} in der Schlange")
check("MD Vergleich: die Merker-Zeiten t, f und k duerfen bis 2 s abweichen (HA schreibt Millisekunden spaeter), mehr nicht",
      M.gleich_wie_ha('{"k":"2026-11-30T12:58:16+01:00"}', {"k": "2026-11-30T12:58:17+01:00"}, "muster20_laden_")
      and not M.gleich_wie_ha('{"k":"2026-11-30T12:58:16+01:00"}', {"k": "2026-11-30T12:58:20+01:00"}, "muster20_laden_")
      and M.gleich_wie_ha('{"t":"2026-11-30T12:58:08+01:00","km":200.0}', '{"t":"2026-11-30T12:58:09+01:00","km":200.0}', "muster20_laden_"))
# Der echte Fall vom 30.11.2026 12:58 (Recorder): zweimal kurz an. Mit der alten Fassung vier Meldungen, mit der neuen zwei.
s = w_sim()
for zeit, wert in (("12:58:08.447402", "on"), ("12:58:16.446816", "off"), ("12:58:56.742273", "on"), ("12:59:08.946784", "off")):
    s.setze(datetime.fromisoformat(f"2026-11-30T{zeit}+01:00").timestamp(), "zuendung", wert)
s.bis(datetime.fromisoformat("2026-11-30T13:10:00+01:00").timestamp())
check("MD W echter Fall 30.11. 12:58: zwei Meldungen statt vier (8 s und 12 s), der Merker danach leer",
      [a[2]["message"] for a in s.von("waechter") if a[0] == "melden"]
      == ["Das Auto war um 12:58 für 8 s eingeschaltet.", "Das Auto war um 12:58 für 12 s eingeschaltet."] and s.z.waechter_merker == "",
      str(s.von("waechter")))

# --------------------------------------------------------------------------------------------------------------
# Ablauf: Start, Stopp, Helfer
# --------------------------------------------------------------------------------------------------------------
s = Sim()
s.setze(jr - 60, "soc", "73.0", still=True)
s.stopp(jr - 30)
s.minute(jr)
s.setze(jr + 5, "box", "Pausiert")
s.setze(jr + 6, "waechter", "off")
s.setze(jr + 7, "waechter", "on")
check("MD nach dem Stopp hoeren die Automationen nicht (keine Reserve zur zehnten Minute, kein Lade-Timer, kein Waechter)",
      s.aufrufe == [] and s.z.bereit is False, str(s.aufrufe))
s.start(jr + 30)
check("MD beim Start: die Reserve laeuft sofort, der Lade-Timer wartet 2 min",
      [a.ziel for a in s.aufrufe if a.quelle == "reserve"] == ["reicht_tage", "pro_tag", "seit_ladung"]
      and s.z.lt_lauf is not None and s.z.lt_lauf.ausloesung.art == "neustart" and s.z.lt_lauf.bis == jr + 150)
# Teil 4: Neuladen bei laufendem HA (Umschalten der Uebernahme) ist fuer HA kein Start; die Automation der Reserve lief weiter und rechnet
# erst zur naechsten zehnten Minute, die Vorlagen rechnen nicht neu
s2 = Sim(replace(s.z, restladezeit="50"))
s2.werte, s2.fahrten = dict(s.werte), s.fahrten
s2.neu_geladen(jr + 31)
check("MD neu geladen: keine Reserve sofort, die Vorlagen bleiben, der Lade-Timer wartet wie beim Start",
      [a for a in s2.aufrufe if a.quelle == "reserve"] == [] and s2.z.restladezeit == "50" and s2.z.bereit
      and s2.z.lt_lauf is not None and s2.z.lt_lauf.ausloesung.art == "neustart", str(s2.aufrufe))
s2.minute(jr + 600)
check("MD neu geladen: die Reserve zur naechsten zehnten Minute",
      [a.ziel for a in s2.aufrufe if a.quelle == "reserve"] == ["reicht_tage", "pro_tag", "seit_ladung"], str(s2.aufrufe))
s.helfer(jr + 40, "merker", "muster20_laden_1795990000;0;70;80")
s.helfer(jr + 41, "reicht_tage", "12.5")
check("MD ein Helfer, den jemand anders schreibt, gilt fuer den Kern weiter", s.z.merker == "muster20_laden_1795990000;0;70;80" and s.z.reicht_tage == 12.5)
check("MD naechster Termin ist die Wartezeit des Lade-Timers", M.naechster_termin(s.z) == jr + 150)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
