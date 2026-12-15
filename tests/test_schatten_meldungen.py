"""Pruefungen fuer Baustein 2, Anzeige und Meldungen (schatten_meldungen.py), im Betrieb gegen die Attrappe.

Betreiber 30.11.2026: "Ja, Schatten bauen". Geprueft wird der Weg von HA zum Kern und zurueck: Anmeldung, Start erst mit HA und mit
dem Fahrtenbuch (direkt beim Kalender, kein Dienst), Wecker, volle und zehnte Minute, Waechter von Hand, fehlender Kalender, Warten
waehrend des Lesens, Rechenfehler, kein Dienstaufruf, Abmelden; dazu Teil 4 (Start von HA, Neuladen, Meldung des geladenen Stands).

Seit Stufe 2d der Gliederung, Schritt 8 (10.12.2026, FOXcar, Teil 8d-A) vergleicht Baustein 2 nicht mehr mit HA, und er ist immer
uebernommen. Die Pruefung richtet ihn deshalb von Hand ein (ohne Quellenweiche, er liest alles bei HA, und ohne Ausfuehrer, er ruft
nichts); was der Kern ruft, steht in aufrufe_kern. Bis dahin richtete sie die Integration mit A.VOR_2D (seit 3f ALTE_SCHALTER) ein (der Schatten las alles bei
HA) und pruefte durch die Klasse den Sensor des Schattens (seit Stufe 2c nicht mehr angelegt). Mit dem Vergleich gehen die Paare mit HAs
Aufrufen (auch der Helferwert als Objekt und die Kennung eine Sekunde spaeter), "nur HA" und "nur FOXhome" nach 15 s, was eine
Abweichung nennt, die Werte der Vorlagen von HA gegen die des Kerns, der Helfer der eigenen Automationen (Kontextfilter), der
Wettlauf beim Start und der Sensor. Was Baustein 2 selbst schickt und schaltet, pruefen tests/test_uebernahme.py und
tests/test_quellenweiche.py.

Seit Stufe 5c2b (12.12.2026) haelt Baustein 2 seine 5 Merker nur im eigenen Speicher und hoert auf keinen Helfer mehr (die Pruefung "ein
Helfer, den jemand von Hand schreibt" ist weg), und 6 seiner Rollen haben keine Entitaet in HA mehr: Punkte, Versatz und Merker der
Vorklimatisierung (von 1 und 3a), Akku netto, Reserve und Waechter (von 5c). Die Pruefung bindet diese 6 an eine kleine Weiche (Weiche6,
mit denselben Werten; bis dahin las er sie hier bei HA), alles andere liest er weiter bei HA.

Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_schatten_meldungen.py
"""

from __future__ import annotations

import asyncio
import importlib
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

SM = importlib.import_module("custom_components.foxhome.schatten_meldungen")
M = importlib.import_module("custom_components.foxhome.kern.meldungen")
L = importlib.import_module("custom_components.foxhome.kern.ladestand")
QW = importlib.import_module("custom_components.foxhome.quellenweiche")
ZONE = ZoneInfo("Europe/Berlin")
ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


def Z(state, geaendert, attributes=None, kontext=None):
    return A.Zustand(state, attributes, geaendert=geaendert, kontext=kontext)


def dt(ts):
    return datetime.fromtimestamp(ts, tz=timezone.utc)


class KalEintrag:
    def __init__(self, start, ende, beschreibung):
        self.start, self.end, self.description, self.summary = start, ende, beschreibung, "Fahrt"


class Kalender:
    def __init__(self, eintraege):
        self.eintraege = eintraege
        self.anfragen = []

    async def async_get_events(self, hass, von, bis):
        self.anfragen.append((von, bis))
        return [e for e in self.eintraege if e.start < bis and e.end > von]


class Komponente:
    def __init__(self, kalender):
        self.kalender = kalender

    def get_entity(self, entity_id):
        return self.kalender if entity_id == SM.KALENDER else None


for liste in (A.ZUSTANDSHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.TAKTE):
    liste.clear()
hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_meldungen_"))
q, v = SM.QUELLEN, SM.VORLAGEN  # bis Stufe 5c2b dazu h = SM.HELFER (seine 5 Helfer in HA)
jetzt0 = datetime.now(timezone.utc).timestamp()
lang = jetzt0 - 3 * 86400
hass.states.werte.update({
    q["soc"]: Z("72.4", jetzt0 - 3600), q["ziel"]: Z("80", lang), q["leistung"]: Z("0.0", jetzt0 - 3600),
    q["ladeart"]: Z("aus", jetzt0 - 3600), q["box"]: Z("Frei", jetzt0 - 3600),
    q["bordspannung"]: Z("12.71", jetzt0 - 600), q["zuendung"]: Z("off", jetzt0 - 7200), q["bewegung"]: Z("off", jetzt0 - 7200),
    q["ort"]: Z("not_home", jetzt0 - 7200), q["tempo"]: Z("0", jetzt0 - 7200), q["km_stand"]: Z("12345.6", jetzt0 - 7200),
    # seit Stufe 5c2b ohne Punkte (1,152), Versatz (3,7), Merker der Vorklimatisierung (leer), Akku netto (77,0), Reserve (20,0) und
    # Waechter (aus): dieselben Werte stehen in Weiche6. Und ohne seine 5 Helfer (Merker leer, seit der Ladung leer, Merker des Waechters
    # leer, reicht noch 4,0, je Tag 10,0); die rechnet der Start ohne Speicher neu
    v["restladezeit"]: Z("unknown", jetzt0 - 3600), v["erreicht_um"]: Z("unknown", jetzt0 - 3600),
})
lokal = datetime.fromtimestamp(jetzt0, ZONE)
fahrten = [KalEintrag(lokal - timedelta(days=d, hours=2), lokal - timedelta(days=d, hours=1, minutes=40),
                      f"Fahrt zur Arbeit\nDaten: fmt=1;b=x;e=x;k0=1;k1=2;km=12.0;s0={80 - d};s1={79 - d};kwh=2.5;verbrauch=1;akku=1")
           for d in range(1, 6)]
kalender = Kalender(fahrten)
hass.data["calendar"] = Komponente(kalender)
# Seit Stufe 5c2b (12.12.2026): die 6 Rollen von Baustein 2 ohne Entitaet in HA, wie die Tafel der Quellenweiche sie bindet
SAAT_2 = {rolle: (r.erzeuger, r.wert) for r in QW.TAFEL.values() if r.entitaet is None and r.wert for b, rolle in r.leser if b == "2"}


class Weiche6:
    """Die Quellenweiche fuer Baustein 2, nur mit den 6 Rollen ohne Entitaet (SAAT_2): wie quellenweiche.Quellenweiche gibt sie die
    gebundenen Rollen, ihren Wert und ihre Wechsel (an jede Rolle des gemeldeten Werts); stellen() steht fuer einen Erzeuger."""

    def __init__(self, werte):
        self.werte = dict(werte)  # (Erzeuger, Wert) -> Wert
        self.hoerer = []

    def gebunden(self, leser):
        return dict(SAAT_2) if leser == "2" else {}

    def wert(self, erzeuger, wert):
        return self.werte.get((erzeuger, wert))

    def abonnieren(self, leser, rueckruf):
        self.hoerer.append(rueckruf)
        return lambda: self.hoerer.remove(rueckruf)

    def bereit(self, leser):
        return True

    def wenn_bereit(self, leser, fortsetzen):
        fortsetzen()

    def von_hand(self, erzeuger, wert):
        return False

    def stellen(self, rolle, neu, jetzt):
        schluessel = SAAT_2[rolle]
        alt = self.werte.get(schluessel)
        self.werte[schluessel] = neu
        for r in list(self.hoerer):
            for rr, s in SAAT_2.items():
                if s == schluessel:
                    r(rr, alt, neu, jetzt)


def w(text, t):
    return L.Wert(text, t, t)


weiche6 = Weiche6({SAAT_2["punkte"]: w("1.152", lang), SAAT_2["versatz"]: w("3.7", lang), SAAT_2["vorklima_merker"]: w("", lang),
                   SAAT_2["akku_netto"]: w("77.0", lang), SAAT_2["reserve"]: w("20.0", lang), SAAT_2["waechter"]: w("off", jetzt0 - 7200)})
# Seit Stufe 2d, Schritt 8 (10.12.2026) von Hand: in der Einrichtung liest Baustein 2 Ladestand, Ladeart, Punkte und Versatz ueber die
# Quellenweiche bei Baustein 1 und schickt seine Meldungen (bis dahin die Einrichtung mit A.VOR_2D, seit 3f ALTE_SCHALTER: der Schatten las alles bei HA)
# Seit Stufe 5c2b mit Weiche6 (bis dahin ohne Weiche: er las alles bei HA)
ms = SM.MeldungenSchatten(hass, weiche=weiche6)
ab = ms.anmelden()


def eigene(liste):
    return [x for x in liste if getattr(x[0] if isinstance(x, (tuple, list)) else x, "__self__", None) is ms]


def wecken_bis(ts):
    """Die Wecker des Schattens bis ts in ihrer Reihenfolge (jeder feuert einmal, wie in HA)."""
    while True:
        offen = sorted((w for w in A.WECKER if w[2] and getattr(w[1], "__self__", None) is ms), key=lambda w: w[0])
        if not offen or offen[0][0].timestamp() > ts:
            return
        w = offen[0]
        w[2] = False
        w[1](w[0])


def minute(ts):
    for f, sekunde in list(A.MINUTEN):
        if getattr(f, "__self__", None) is ms:
            f(dt(ts))


# --------------------------------------------------------------------------------------------------------------
# Anmeldung und Start
# --------------------------------------------------------------------------------------------------------------
gehoert = set()
for ids, aktion in A.ZUSTANDSHOERER:
    if getattr(aktion, "__self__", None) is ms:
        gehoert |= set(ids)
# bis Stufe 2d, Schritt 8 auch auf die 2 Vorlagen von HA, automation_triggered und call_service (fuer den Vergleich); bis Stufe 5c2b auf
# alle 17 Quellen und seine 5 Helfer bei HA
check("MS hoert auf 11 Quellen bei HA (die 6 ohne Entitaet bei der Weiche) und die volle Minute, seit Stufe 5c2b auf keinen Helfer mehr "
      "(bis dahin auf 5), auf kein Ereignis des Busses",
      gehoert == {e for r, e in q.items() if r not in SAAT_2} and None not in gehoert and len(gehoert) == 11 and len(q) == 17
      and set(SAAT_2) == {r for r, e in q.items() if e is None} and len(SAAT_2) == 6 and ms.gebunden == SAAT_2
      and len(weiche6.hoerer) == 1 and not hasattr(SM, "HELFER")
      and not [a for a, f in hass.bus.hoerer if getattr(f, "__self__", None) is ms]
      and [s for f, s in A.MINUTEN if getattr(f, "__self__", None) is ms] == [0]
      and sum(1 for f in A.STARTS if getattr(f, "__self__", None) is ms) == 1, str(len(gehoert)))
A.wechsel(hass, q["soc"], Z("72.3", jetzt0 - 5), jetzt0 - 5)
check("MS vor dem Start von HA rechnet er nichts", ms.z is None and ms.aufrufe_kern == [])
for f in A.STARTS:
    if getattr(f, "__self__", None) is ms:
        f(hass)
t0 = ms.gestartet_ts
check("MS beim Start: Fahrtenbuch direkt beim Kalender gelesen (15 Tage zurueck), die Reserve rechnet sofort (3 Aufrufe des Kerns)",
      len(kalender.anfragen) == 1 and len(ms.fahrten) == 5 and ms.fahrten_fehler is None
      and [x[2:4] for x in ms.aufrufe_kern] == [("setzen", "reicht_tage"), ("setzen", "pro_tag"), ("setzen", "seit_ladung")]
      and abs((kalender.anfragen[0][1] - kalender.anfragen[0][0]).total_seconds() - (15 * 86400 + 120)) < 1, str(ms.aufrufe_kern))
check("MS beim Start: reicht noch und seit der Ladung gerechnet (ohne Speicher seit Stufe 5c2b aus den Vorgaben, bis dahin von HAs "
      "Helfern), der Lade-Timer wartet 2 min (Wecker)",
      ms.z.reicht_tage is not None and ms.z.seit_ladung.startswith("{") and ms.z.lt_lauf is not None
      and any(w[2] and abs(w[0].timestamp() - (t0 + 120)) < 0.01 for w in A.WECKER if getattr(w[1], "__self__", None) is ms))

# Lade-Timer: Start nach 30 s "laedt" (bis Stufe 2d, Schritt 8 hier zuvor die Paare mit HAs Reserve)
t1 = t0 + 200
for eid, wert in ((q["box"], "Laedt"), (q["leistung"], "10.5")):
    A.wechsel(hass, eid, Z(wert, t1 - 60), t1 - 60)
wecken_bis(t1 - 1)  # der Neustart-Lauf (nach 2 min): nichts zu tun
A.wechsel(hass, q["ladeart"], Z("laedt", t1), t1)
wecken_bis(t1 + 30)
lt = [x for x in ms.aufrufe_kern if x[1] == "ladetimer"]
check("MS Lade-Timer: der Wecker bringt den Start nach 30 s, Merker und Karte des Kerns",
      [x[2:4] for x in lt] == [("setzen", "merker"), ("melden", "handy")] and lt[1][4]["title"] == "Muster20 lädt"
      and lt[1][4]["data"]["tag"] == f"muster20_laden_{int(t1 + 30)}", str(lt))

# --------------------------------------------------------------------------------------------------------------
# Minutenschlaege wie in HA zur vollen Minute; die zehnte nur, wo die Reserve gemeint ist (bis Stufe 2d, Schritt 8 hier die Abweichungen)
# --------------------------------------------------------------------------------------------------------------
def naechste_minute(nach, zehnte=False):
    m = (int(nach) // 60 + 1) * 60
    while (datetime.fromtimestamp(m, ZONE).minute % 10 == 0) != zehnte:
        m += 60
    return float(m)


m1 = naechste_minute(t1 + 60)
minute(m1)
m2 = naechste_minute(m1)
minute(m2)
vorher_kern = len(ms.aufrufe_kern)
weiche6.stellen("waechter", w("on", m2 + 5), m2 + 5)  # seit Stufe 5c2b bei 5c (bis dahin der Helfer in HA, von Hand)
m3 = naechste_minute(m2)
minute(m3)
# bis Stufe 2d, Schritt 8 dieselbe Pruefung als 2 x "nur FOXhome" (HA meldete nicht)
waechter = [x for x in ms.aufrufe_kern[vorher_kern:] if x[1] == "waechter"]
check("MS Waechter eingeschaltet: der Kern setzt seinen Merker und meldet 'Auto-Wächter an' (2 Aufrufe)",
      [x[2:4] for x in waechter] == [("setzen", "waechter_merker"), ("melden", "handy")] and waechter[1][4]["title"] == "Auto-Wächter an",
      str(waechter))
# bis Stufe 5c2b hier: "ein Helfer, den jemand von Hand schreibt: Baustein 2 folgt ihm" (seitdem hoert er auf keinen Helfer mehr)

# Die Vorlagen des Kerns (die Leistung stoesst nur die Vorlagen an, keinen Lade-Timer; bis Stufe 2d, Schritt 8 hier auch HAs Werte
# gegen die des Kerns)
A.wechsel(hass, q["leistung"], Z("10.0", m3 + 10), m3 + 10)
m4 = naechste_minute(m3)
minute(m4)
vorher = ms.z.erreicht_um
A.wechsel(hass, q["leistung"], Z("10.0", m3 + 10, attributes={"neu": 1}), m4 + 5)
check("MS ein Wechsel nur der Attribute der Leistung laesst 'erreicht um' neu rechnen (5 s spaeter, now() weiter)",
      ms.z.erreicht_um != vorher and M._zeitstempel(ms.z.erreicht_um, 0) - M._zeitstempel(vorher, 0) > 1, f"{vorher} {ms.z.erreicht_um}")

# Die zehnte Minute: Fahrtenbuch lesen, dann die Reserve
m5 = naechste_minute(m4)
minute(m5)
t10 = naechste_minute(m5, zehnte=True)  # bis Stufe 2d, Schritt 8 nach den Minuten m6 bis m9 der Vorlagen von HA
n = len(kalender.anfragen)
vorher_kern = len(ms.aufrufe_kern)
minute(t10)
check("MS zur zehnten Minute: Fahrtenbuch neu gelesen, Reserve gerechnet (3 neue Aufrufe des Kerns)",
      len(kalender.anfragen) == n + 1
      and [x[2:4] for x in ms.aufrufe_kern[vorher_kern:]] == [("setzen", "reicht_tage"), ("setzen", "pro_tag"), ("setzen", "seit_ladung")],
      f"{len(kalender.anfragen)} {ms.aufrufe_kern[vorher_kern:]}")
hass.data["calendar"] = None
t10b = naechste_minute(t10, zehnte=True)
vorher_kern = len(ms.aufrufe_kern)
minute(t10b)
check("MS ohne Kalender: der Fehler steht da, die Reserve rechnet mit dem letzten Stand weiter (3 neue Aufrufe des Kerns)",
      ms.fahrten_fehler == "calendar.probe_fahrtenbuch nicht gefunden" and len(ms.fahrten) == 5
      and [x[3] for x in ms.aufrufe_kern[vorher_kern:] if x[1] == "reserve"] == ["reicht_tage", "pro_tag", "seit_ladung"],
      f"{ms.fahrten_fehler} {ms.aufrufe_kern[vorher_kern:]}")
hass.data["calendar"] = Komponente(kalender)

# Warten waehrend des Lesens: was kommt, laeuft danach in seiner Reihenfolge
ms._liest = True
A.wechsel(hass, q["bordspannung"], Z("12.10", t10 + 700), t10 + 700)
check("MS waehrend das Fahrtenbuch gelesen wird, wartet ein Wechsel", len(ms._wartend) == 1 and not any(t.art == "v122" for t in ms.z.termine))
asyncio.run(ms._lesen_und_weiter(t10 + 700))
check("MS ... und laeuft danach (12 V: die 70-min-Uhr steht)", ms._wartend == [] and any(t.art == "v122" for t in ms.z.termine))

# Rechenfehler stoert HA nicht
echt = M.schritt
M.schritt = lambda *a, **k: (_ for _ in ()).throw(ValueError("Probe"))
A.wechsel(hass, q["soc"], Z("73.5", t10 + 800), t10 + 800)
M.schritt = echt
check("MS ein Rechenfehler steht in fehler, Home Assistant laeuft weiter", ms.fehler == "ValueError: Probe")
A.wechsel(hass, q["soc"], Z("73.6", t10 + 810), t10 + 810)
check("MS nach dem naechsten guten Schritt ist der Fehler weg", ms.fehler is None)

# bis Stufe 2d, Schritt 8: "der Schatten ruft keinen einzigen Dienst"; seitdem ruft Baustein 2 ueber den Ausfuehrer, den es hier nicht gibt
check("V13 im Betrieb: ohne Ausfuehrer ruft Baustein 2 keinen einzigen Dienst (auch nicht calendar.get_events)",
      hass.services.echte_aufrufe() == [], str(hass.services.echte_aufrufe()))

for abmelden in ab:
    abmelden()
check("MS Abmelden: keine Hoerer, keine Minute, kein Start, kein aktiver Wecker mehr",
      not A.ZUSTANDSHOERER and not A.MINUTEN and not A.STARTS and not [w for w in A.WECKER if w[2]] and not hass.bus.hoerer,
      f"{len(A.ZUSTANDSHOERER)} {len(A.MINUTEN)} {len(A.STARTS)} {len(hass.bus.hoerer)}")


# Hilfen fuer Teil 4: ein neuer Baustein 2 von Hand (bis Stufe 2d, Schritt 8 auch fuer den Wettlauf beim Start, mit dem Vergleich weg)
def neuer_schatten():
    s = SM.MeldungenSchatten(hass)
    return s, s.anmelden()


def starten(s):
    for f in list(A.STARTS):
        if getattr(f, "__self__", None) is s:
            f(hass)


# --------------------------------------------------------------------------------------------------------------
# Teil 4 (04.12.2026, Probe von Zug A): Start von HA, Neuladen bei laufendem HA, Meldung des geladenen Stands
# --------------------------------------------------------------------------------------------------------------
s4, ab4 = neuer_schatten()
beginnt = [f for f in A.BEGINNT if getattr(f, "__self__", None) is s4]
gemeldet = []
s4.stand_zuhoerer.append(lambda: gemeldet.append(s4.z is not None and not s4.bereit))
for f in beginnt:
    f(hass)
t_beginn = s4._ha_start_ts
try:
    starten(s4)
    f_start4 = None
except Exception as e:  # seit Stufe 6f: die Attrappe wirft wie HA ohne Kennung; punkte hat hier (ohne Quellenweiche) keine Entitaet
    f_start4 = e
check("MS Start von HA: der Schatten merkt sich EVENT_HOMEASSISTANT_START (da rechnet HA seine Vorlagen), meldet den geladenen Stand vor "
      "dem eigenen Start (stand_zuhoerer) und rechnet die Reserve sofort wie die Automation; seit Stufe 6f ohne Ausnahme, auch wenn eine "
      "Quelle der Vorlagen keine Entitaet hat (punkte ohne Quellenweiche)",
      f_start4 is None and len(beginnt) == 1 and t_beginn is not None and gemeldet == [True] and s4.bereit
      and [x[3] for x in s4.aufrufe_kern if x[1] == "reserve"] == ["reicht_tage", "pro_tag", "seit_ladung"],
      f"{f_start4!r} {gemeldet} {s4.aufrufe_kern}")
alt_leistung = hass.states.werte[q["leistung"]]
s4._ha_start_ts = 2e9
check("MS Vorlagen beim Start: ohne spaeteren Wechsel einer ihrer Quellen rechnete HA zuletzt beim Start", s4._vorlagen_um() == 2e9)
hass.states.werte[q["leistung"]] = Z("0.0", 2e9 + 5)
check("MS Vorlagen beim Start: wechselte danach eine ihrer Quellen (hier die Leistung), rechnete HA da zuletzt", s4._vorlagen_um() == 2e9 + 5)
s4.gebunden = {"leistung": ("1", "leistung")}
check("MS Vorlagen beim Start: eine gebundene Rolle (Quellenweiche) zaehlt nicht, sie stand in HA schon beim Start da",
      s4._vorlagen_um() == 2e9)
s4.gebunden = {}
hass.states.werte[q["leistung"]] = alt_leistung
for f in ab4:
    f()
s6, ab6 = neuer_schatten()
s6.stand_zuhoerer.append(lambda: 1 / 0)
try:
    starten(s6)
except ZeroDivisionError:
    pass
check("MS wirft ein Wartender beim Melden des Stands, beginnt 2 trotzdem (gewarnt; der Start von 2 leidet nicht unter dem Signal)",
      s6.bereit and s6.z is not None)
for f in ab6:
    f()
hass.state = A.CoreState.running  # Neuladen (Umschalten der Uebernahme): HA laeuft schon
s5, ab5 = neuer_schatten()
starten(s5)
hass.state = A.CoreState.not_running
check("MS neu geladen bei laufendem HA: fuer HA kein Start, die Reserve rechnet erst im naechsten 10-Minuten-Takt (wie die Automation, "
      "die beim Umschalten weiterlief)", s5.bereit and [x for x in s5.aufrufe_kern if x[1] == "reserve"] == [], f"{s5.aufrufe_kern}")
for f in ab5:
    f()

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
