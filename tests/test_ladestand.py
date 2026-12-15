"""Pruefungen fuer die Ladestand-Schaetzung (kern/ladestand.py, Baustein 1 des Umzugs der Auto-Logik). Ohne HA.

Zwei Teile:
1. Der Ablauf selbst: Reihenfolge wie in HA, Wartezeiten und "fuer x min" als Termine, Warteschlange der Automation
   82 (queued), der Eichpunkt (single), die Meldung nach einer Pause (restart), der Start, die volle Minute, der
   Anker der Vorklimatisierung. Dazu echte Faelle aus dem Recorder (Nachrechnen vom 29.11.2026).
2. Die Faelle aus den Pruefstaenden des Wallbox-Chats (tests/ladestand_faelle/faelle_*.py, je Datei die Quelle im
   Docstring). Sie waren dort die Regeln in pruefbarer Form; hier pruefen sie den Kern.

Namen beginnen mit "LS" (Ladestand-Schaetzung). Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_ladestand.py
"""

from __future__ import annotations

import ast
import importlib.util
import os
import re
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pfad  # noqa: E402

L = _pfad.kern_modul("ladestand")
W = L.Wert
ZONE = ZoneInfo("Europe/Berlin")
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


def stand(t, **quellen):
    return L.Quellen(jetzt=t, **quellen)


def lauf(z, q, ereignis):
    return L.schritt(z, q, ereignis)


def bis_ruhe(z, q_von_zeit, bis):
    """Termine bis `bis` abarbeiten; q_von_zeit(t) liefert die Quellen zu t."""
    meldungen = []
    while True:
        t = L.naechster_termin(z)
        if t is None or t > bis:
            return z, meldungen
        e = L.schritt(z, q_von_zeit(t), L.Ereignis("zeit"))
        z = e.zustand
        meldungen.extend(e.meldungen)


# --------------------------------------------------------------------------------------------------------------
# Grundlagen
# --------------------------------------------------------------------------------------------------------------
check("LS zahl wie is_number: Text, unknown, unavailable, leer, nan, inf",
      [L.zahl(x) for x in ("80.5", "unknown", "unavailable", "", "nan", "inf", None, " 7 ")] == [80.5, None, None, None, None, None, None, 7.0])
check("LS Punkte je kWh: 1,18 x (1 - 0,25 / kW), Grenzen 0,9 und 1,2, bis 1 kW 0",
      [L.punkte_je_kwh(p) for p in (11.0, 10.5, 3.4, 1.0, 0.5, 1.2)] == [1.153, 1.152, 1.093, 0.0, 0.0, 0.934],
      str([L.punkte_je_kwh(p) for p in (11.0, 10.5, 3.4, 1.0, 0.5, 1.2)]))

t0 = T(25, 6, 10, 43)
q0 = stand(t0, app=W("72.63", T(25, 6, 10, 23), T(25, 6, 10, 23)), tibber=W("75", t0, t0), ziel=W("80", T(24, 20, 0), T(25, 6, 10)),
           zaehler=W("280.000", t0 - 10, t0 - 10), leistung=W("10.5", t0 - 10, t0 - 10), auto_laedt=W("on", T(25, 5, 30), t0 - 30),
           stecker=W("Charging", T(25, 5, 29), T(25, 5, 29)), box=W("Laedt", T(25, 5, 29), T(25, 5, 29)), freigabe=W("on", T(25, 5, 29), T(25, 5, 29)))
z0 = L.Zustand(anker=77.16, zaehler_anker=279.0, topf_anker=20.0, anker_zeit=T(25, 6, 10, 23), quelle="app", versatz=4.53,
               punkte_je_kwh=1.152, laden=20.5, offen=0.0, heizen=1.0, neben=0.2, fenster=0.0, zaehlerstand=280.0,
               ladeart="laedt", ladeart_seit=T(25, 5, 31), klasse="laedt")
z0 = L.Zustand(**{**z0.__dict__, "geschaetzt": L.schaetzung(z0, q0)})
e1 = lauf(z0, q0, L.Ereignis("wechsel", "tibber", W("74", T(25, 5, 0), T(25, 6, 9, 43)), q0.tibber))
e2 = lauf(z0, q0, L.Ereignis("wechsel", "tibber", W("74", T(25, 5, 0), T(25, 6, 9, 43)), q0.tibber))
check("LS reine Funktion: gleiche Eingaben, gleiches Ergebnis (Zustand, Meldungen, Spur)", e1 == e2)
check("LS 25.11. 06:10:43 Lauf 1: beim Laden darf Tibber sofort runter (57 vor 81): Anker 75,5, Quelle tibber; das Paar setzt Versatz 2,87",
      e1.zustand.versatz == 2.87 and e1.zustand.anker == 75.5 and e1.zustand.quelle == "tibber",
      f"{e1.zustand.versatz} {e1.zustand.anker} {e1.zustand.quelle}")
check("LS ein Schritt veraendert den alten Zustand nicht (eingefroren)", z0.anker == 77.16 and z0.versatz == 4.53)

# --------------------------------------------------------------------------------------------------------------
# Automation 82: Warteschlange (queued) und Wartezeit 1 s
# --------------------------------------------------------------------------------------------------------------
t = T(24, 6, 47, 30)
qa = stand(t, zaehler=W("100.031", t, t), leistung=W("0.0", t - 60, t - 60), auto_laedt=W("on", t - 30, t - 10),
           stecker=W("Charging", t - 50, t - 50))
za = L.Zustand(anker=70.0, zaehler_anker=99.0, topf_anker=10.0, laden=10.0, offen=0.0, heizen=0.0, neben=0.0, fenster=0.0,
               zaehlerstand=100.0, punkte_je_kwh=1.15, ladeart="aus", ladeart_seit=t - 3600, klasse="laedt")
ea = lauf(za, qa, L.Ereignis("wechsel", "zaehler", W("100.000", t - 15, t - 15), qa.zaehler))
check("LS 82 Zaehlerschritt wartet 1 s (Termin), noch nichts gebucht", L.naechster_termin(ea.zustand) == t + 1
      and ea.zustand.laden == 10.0 and ea.zustand.boxstrom is not None)
# 12 ms spaeter kommt die Leistung: die Ladeart wechselt auf laedt (Tibber an, frisch) und stellt sich hinten an
qb = stand(t + 0.012, zaehler=qa.zaehler, leistung=W("10.4", t + 0.012, t + 0.012), auto_laedt=qa.auto_laedt, stecker=qa.stecker)
eb = lauf(ea.zustand, qb, L.Ereignis("wechsel", "leistung", qa.leistung, qb.leistung))
check("LS 82 Ladeart wechselt waehrend der Wartezeit: der Lauf steht in der Warteschlange",
      eb.zustand.ladeart == "laedt" and len(eb.zustand.warteschlange) == 1 and eb.zustand.warteschlange[0].ausloeser == "klasse",
      f"{eb.zustand.ladeart} {eb.zustand.warteschlange}")
qc = stand(t + 1, zaehler=qa.zaehler, leistung=qb.leistung, auto_laedt=qa.auto_laedt, stecker=qa.stecker)
ec = lauf(eb.zustand, qc, L.Ereignis("zeit"))
check("LS 82 nach 1 s liest der Zaehlerzweig die neue Ladeart: 0,031 kWh ins Laden (24.11. 06:47:30), Warteschlange leer",
      ec.zustand.laden == 10.031 and ec.zustand.neben == 0.0 and ec.zustand.zaehlerstand == 100.031 and not ec.zustand.warteschlange
      and ec.zustand.boxstrom is None, f"{ec.zustand.laden} {ec.zustand.neben} {ec.zustand.warteschlange}")
check("LS 82 die Schaetzung zaehlt die Lade-kWh: 70 + 0,031 x 1,15 = 70,0", ec.zustand.geschaetzt == 70.0, str(ec.zustand.geschaetzt))
check("LS 82 ohne Zwischenstand der Schaetzung: sie aendert sich im Schritt nicht", ec.zwischen == (), str(ec.zwischen))
# Teil 4 (Saat 3): Zwischenstaende wie HAs Vorlage. Der Lauf aus der Warteschlange schreibt im Termin, in HA nach der Wartezeit aus einem
# Zeitgeber, also ausserhalb des Verteilens eines Ereignisses: erst Laden + offen, dann offen = 0, und die Vorlage rechnet nach jedem
# Helfer (offen zaehlt einen Augenblick doppelt; HA 2026.10.4 in der Probe von Zug A: 03.12. 21:14:10,136 60,7 / 60,8 / 60,7). Laeuft
# 82 gleich im Wechsel der Ladeart, stellt HA die Wechsel der Helfer hinten an (core.EventBus, _event_queue): die Vorlage rechnet erst
# mit dem Endstand (19:17:03,875 ohne Zwischenstand)
za2 = L.Zustand(**{**za.__dict__, "offen": 0.5})
ea2 = lauf(za2, qa, L.Ereignis("wechsel", "zaehler", W("100.000", t - 15, t - 15), qa.zaehler))
eb2 = lauf(ea2.zustand, qb, L.Ereignis("wechsel", "leistung", qa.leistung, qb.leistung))
ec2 = lauf(eb2.zustand, qc, L.Ereignis("zeit"))
check("LS 82 im Termin (Warteschlange): Laden + offen zeigt die Vorlage einen Augenblick (71,2), dann offen = 0 (70,6)",
      [s.geschaetzt for s in ec2.zwischen] == [71.2] and ec2.zwischen[0].laden == 10.531 and ec2.zwischen[0].offen == 0.5
      and ec2.zustand.geschaetzt == 70.6 and ec2.zustand.offen == 0.0, f"{[s.geschaetzt for s in ec2.zwischen]} {ec2.zustand.geschaetzt}")
ed2 = lauf(za2, qb, L.Ereignis("wechsel", "leistung", qa.leistung, qb.leistung))
check("LS 82 gleich im Wechsel der Ladeart: dieselben zwei Helfer, die Vorlage rechnet erst mit dem Endstand (kein Zwischenstand)",
      ed2.zwischen == () and ed2.zustand.laden == 10.5 and ed2.zustand.offen == 0.0 and ed2.zustand.geschaetzt == 70.6,
      f"{[s.geschaetzt for s in ed2.zwischen]} {ed2.zustand.laden} {ed2.zustand.geschaetzt}")

# Schritt ueber 5 kWh oder rueckwaerts zaehlt nicht, nur der Zaehlerstand zieht nach
zd = ec.zustand
for alt_w, neu_w, name in (("100.031", "106.000", "ueber 5 kWh"), ("106.000", "105.000", "rueckwaerts")):
    qd = stand(t + 30, zaehler=W(neu_w, t + 30, t + 30), leistung=qb.leistung, auto_laedt=qa.auto_laedt, stecker=qa.stecker)
    ed = lauf(zd, qd, L.Ereignis("wechsel", "zaehler", W(alt_w, t + 15, t + 15), qd.zaehler))
    zd, _ = bis_ruhe(ed.zustand, lambda tt, qd=qd: L.Quellen(**{**qd.__dict__, "jetzt": tt}), t + 40)
    check(f"LS 82 Schritt {name}: kein Topf waechst, Zaehlerstand {neu_w}", zd.laden == 10.031 and zd.zaehlerstand == float(neu_w),
          f"{zd.laden} {zd.zaehlerstand}")

# --------------------------------------------------------------------------------------------------------------
# Eichpunkt (single, 5 s)
# --------------------------------------------------------------------------------------------------------------
t = T(24, 6, 57, 15)
qe = stand(t, app=W("77.9", t - 100, t - 100), tibber=W("80", t, t), ziel=W("80", T(24, 0, 0), t - 30),
           auto_laedt=W("off", t, t), zaehler=W("200.0", t - 5, t - 5), leistung=W("5.7", t - 5, t - 5),
           stecker=W("Charging", t - 3600, t - 3600), box=W("Laedt", t - 3600, t - 3600), freigabe=W("on", t - 3600, t - 3600))
ze = L.Zustand(anker=79.0, zaehler_anker=199.0, topf_anker=30.0, laden=30.5, offen=0.0, heizen=0.0, neben=0.0, fenster=0.0,
               zaehlerstand=200.0, punkte_je_kwh=1.15, versatz=1.5, quelle="app", anker_zeit=t - 100, ladeart="laedt",
               ladeart_seit=t - 3600, klasse="laedt")
ee = lauf(ze, qe, L.Ereignis("wechsel", "auto_laedt", W("on", t - 3600, t - 60), qe.auto_laedt))
check("LS 85 Selbststopp: Eichpunkt wartet 5 s", L.naechster_termin(ee.zustand) == t + 5 and ee.zustand.eichpunkt_laeuft
      and ee.zustand.anker == 79.0)
ee2 = lauf(ee.zustand, L.Quellen(**{**qe.__dict__, "jetzt": t + 2}),
           L.Ereignis("wechsel", "auto_laedt", W("on", t + 1, t + 1), W("off", t + 2, t + 2)))
check("LS 85 mode single: ein zweiter Stopp waehrend der 5 s startet keinen zweiten Lauf",
      len([x for x in ee2.zustand.termine if x.art == "eichpunkt"]) == 1)
q5 = L.Quellen(**{**qe.__dict__, "jetzt": t + 5})
ee3 = lauf(ee2.zustand, q5, L.Ereignis("zeit"))
check("LS 85 nach 5 s: Anker = Ziel 80, Quelle eichpunkt, Topf-Anker = Laden + offen, Zeit = jetzt",
      ee3.zustand.anker == 80.0 and ee3.zustand.quelle == "eichpunkt" and ee3.zustand.topf_anker == 30.5
      and ee3.zustand.anker_zeit == t + 5 and not ee3.zustand.eichpunkt_laeuft, str(ee3.zustand.anker))
check("LS 85 App-Wert 105 s alt (unter 2 min): Versatz = Ziel - App = 2,1", ee3.zustand.versatz == 2.1, str(ee3.zustand.versatz))
q5p = L.Quellen(**{**q5.__dict__, "freigabe": W("off", t + 3, t + 3)})
ee4 = lauf(ee2.zustand, q5p, L.Ereignis("zeit"))
check("LS 85 pausieren wir in den 5 s (Schalter aus), kein Eichpunkt", ee4.zustand.anker == 79.0 and ee4.zustand.quelle == "app")

# --------------------------------------------------------------------------------------------------------------
# Meldung nach einer Pause (restart, 5 min)
# --------------------------------------------------------------------------------------------------------------
t = T(25, 6, 29, 30)
qm = stand(t, freigabe=W("off", t, t), app=W("70.0", t - 900, t - 900), zaehler=W("10.0", t - 60, t - 60),
           vorklima_merker=W("", t - 3600, t - 3600))
zm = L.Zustand(anker=72.0, zaehler_anker=10.0, geschaetzt=72.0)
em = lauf(zm, qm, L.Ereignis("wechsel", "freigabe", W("on", t - 600, t - 600), qm.freigabe))
zm2, meld = bis_ruhe(em.zustand, lambda tt: L.Quellen(**{**qm.__dict__, "jetzt": tt}), t + 301)
check("LS 54 Pause, 5 min kein App-Wert: Meldung, nachts still (06:34 vor 7 Uhr), Text mit Uhrzeit und Schaetzung",
      len(meld) == 1 and meld[0].still and "Ladung um 06:29 pausiert" in meld[0].text and "Schätzung: 72,0 %" in meld[0].text,
      str(meld))
em2 = lauf(em.zustand, L.Quellen(**{**qm.__dict__, "jetzt": t + 120, "app": W("69.9", t + 120, t + 120)}),
           L.Ereignis("wechsel", "app", qm.app, W("69.9", t + 120, t + 120)))
zm3, meld2 = bis_ruhe(em2.zustand, lambda tt: L.Quellen(**{**qm.__dict__, "jetzt": tt}), t + 301)
check("LS 54 kommt in den 5 min ein App-Wert, keine Meldung", meld2 == [] and zm3.pause_seit is None)
em3 = lauf(em.zustand, L.Quellen(**{**qm.__dict__, "jetzt": t + 200, "freigabe": W("off", t + 200, t + 200)}),
           L.Ereignis("wechsel", "freigabe", W("on", t + 100, t + 100), W("off", t + 200, t + 200)))
zm4, meld3 = bis_ruhe(em3.zustand, lambda tt: L.Quellen(**{**qm.__dict__, "jetzt": tt}), t + 499)
check("LS 54 mode restart: eine neue Pause startet die 5 min neu (keine Meldung zur alten Zeit)",
      meld3 == [] and zm4.pause_seit == t + 200, f"{meld3} {zm4.pause_seit}")
zm5, meld4 = bis_ruhe(em.zustand, lambda tt: L.Quellen(**{**qm.__dict__, "jetzt": tt, "freigabe": W("on", t + 60, t + 60)}), t + 301)
check("LS 54 laeuft die Box nach 5 min wieder (Freigabe an), keine Meldung", meld4 == [])
check("LS 54 Merker vor weniger als 7 min geleert (Ende einer Vorklimatisierung): keine Meldung erlaubt",
      not L.meldung_erlaubt(L.Quellen(jetzt=t, vorklima_merker=W("", t - 300, t - 300)))
      and L.meldung_erlaubt(L.Quellen(jetzt=t, vorklima_merker=W("", t - 500, t - 500))))

# --------------------------------------------------------------------------------------------------------------
# Abgestellt: Termine 4 und 10 min nach Zuendung aus (57)
# --------------------------------------------------------------------------------------------------------------
t = T(27, 7, 30, 13)
qz = stand(t, zuendung=W("off", t, t), tibber=W("77", T(27, 7, 26, 5), t - 20), ziel=W("80", T(27, 0, 0), t - 60),
           zaehler=W("300.0", t - 3600, t - 3600), leistung=W("0.0", t - 3600, t - 3600), app=W("unavailable", T(27, 7, 29, 52), T(27, 7, 29, 52)),
           box=W("Frei", t - 1200, t - 1200))
zz = L.Zustand(anker=79.35, zaehler_anker=300.0, topf_anker=50.0, laden=50.0, offen=0.0, punkte_je_kwh=1.15, quelle="app",
               anker_zeit=T(27, 7, 23, 5), versatz=2.57, ladeart="aus", ladeart_seit=t - 1200)
zz = L.Zustand(**{**zz.__dict__, "geschaetzt": L.schaetzung(zz, qz)})
ez = lauf(zz, qz, L.Ereignis("wechsel", "zuendung", W("on", T(27, 7, 12, 0), t - 1), qz.zuendung))
check("LS 57 Zuendung aus: Termine nach 4 und 10 min", sorted(x.art for x in ez.zustand.termine) == ["abgestellt_10", "abgestellt_4"])
ez4 = lauf(ez.zustand, L.Quellen(**{**qz.__dict__, "jetzt": t + 240}), L.Ereignis("zeit"))
check("LS 57 4 min nach dem Abstellen: Tibber 77 juenger als der Anker, Schaetzung 79,4 mehr als 1 Punkt darueber -> 77,5 (27.11. 07:34)",
      ez4.zustand.anker == 77.5 and ez4.zustand.quelle == "tibber", f"{ez4.zustand.anker} {ez4.zustand.quelle}")
qz_an = L.Quellen(**{**qz.__dict__, "jetzt": t + 240, "zuendung": W("on", t + 100, t + 100)})
ez5 = lauf(ez.zustand, qz_an, L.Ereignis("zeit"))
check("LS 57 Zuendung dazwischen wieder an: der Termin verfaellt", ez5.zustand.anker == 79.35)

# --------------------------------------------------------------------------------------------------------------
# Start (HA-Neustart) und volle Minute
# --------------------------------------------------------------------------------------------------------------
t = T(27, 7, 6, 19)
qs = stand(t, leistung=W("unavailable", t - 18, t - 18), zaehler=W("unavailable", t - 18, t - 18), auto_laedt=W("off", t - 15, t - 15),
           vorklima_fenster=W("on", t - 17, t - 17))
zs = L.Zustand(anker=80.0, zaehler_anker=306.0, topf_anker=47.569, laden=47.569, offen=0.0, heizen=8.0, neben=0.2,
               fenster=0.5, fenster_start="78.0;1795680000", punkte_je_kwh=1.13, ladeart="heizt", ladeart_seit=t - 3600,
               geschaetzt=80.0, termine=(L.Termin(t + 30, 0, "eichpunkt"),), nr=1, eichpunkt_laeuft=True)
es = lauf(zs, qs, L.Ereignis("start"))
# Teil 4 (Fund 3, 04.12.2026): HAs Vorlagen sind RestoreSensor (HA 2026.10.4, components/template/template_entity.py:609); beim ersten
# Rechnen nach dem Start ist this.state also der letzte Wert vor dem Halt ("heizt"), und ohne Leistung haelt die Vorlage ihn (p fehlt ->
# this.state). Ihr letzter Wechsel ist danach der Start: HA schreibt die Entitaet neu (last_changed). Bis dahin erwartete diese Pruefung
# "aus" (Rechnen ohne this.state), die Probe von Zug A zeigte HA anders.
check("LS Start: laufende Ablaeufe weg, Ladeart mit this.state wie HA (Leistung fehlt -> bleibt heizt, Wechsel = Start), Schaetzung aus "
      "Anker und Toepfen",
      es.zustand.ladeart == "heizt" and es.zustand.ladeart_seit == t and not es.zustand.eichpunkt_laeuft and es.zustand.geschaetzt == 80.0
      and all(x.art == "boxstrom" for x in es.zustand.termine), f"{es.zustand.ladeart} {es.zustand.ladeart_seit} {es.zustand.termine}")
check("LS Start ohne this.state (erster Start, nichts wiederhergestellt): Leistung fehlt -> aus",
      lauf(L.Zustand(**{**zs.__dict__, "ladeart": None}), qs, L.Ereignis("start")).zustand.ladeart == "aus")
zg = L.Zustand(**{**zs.__dict__, "geschaetzt": 77.7, "topf_anker": None, "laden": None})
check("LS Start: die Schaetzung behaelt this.state, wo sie ihn braucht (kein Zaehler, keine Toepfe: wie HA der letzte Wert 77,7)",
      lauf(zg, qs, L.Ereignis("start")).zustand.geschaetzt == 77.7, str(lauf(zg, qs, L.Ereignis("start")).zustand.geschaetzt))
# Neuladen bei laufendem HA (Umschalten): fuer HAs Vorlagen kein Start, sie rechnen erst zur naechsten Minute oder beim naechsten Wechsel
qg = stand(t, leistung=W("0.0", t - 18, t - 18), zaehler=W("306.0", t - 18, t - 18), auto_laedt=W("off", t - 15, t - 15))
eg = lauf(L.Zustand(**{**zs.__dict__, "vom_auto": True}), qg, L.Ereignis("neu_geladen"))
check("LS neu geladen (Umschalten): Ladeart, ihr Wechsel und vom Auto bleiben (HA rechnet erst zur Minute: dann aus), Ablaeufe weg",
      eg.zustand.ladeart == "heizt" and eg.zustand.ladeart_seit == t - 3600 and eg.zustand.vom_auto and not eg.zustand.eichpunkt_laeuft
      and lauf(eg.zustand, qg, L.Ereignis("minute")).zustand.ladeart == "aus",
      f"{eg.zustand.ladeart} {eg.zustand.ladeart_seit} {eg.zustand.vom_auto}")
check("LS Start: mit Zurueckgehaltenem im Fenster prueft 82 nach 62 s (2 s + 1 min)",
      L.naechster_termin(es.zustand) == t + 62 and es.zustand.boxstrom is not None)
t = T(27, 7, 6, 25)
qn = stand(t, leistung=W("5.01", t, t), zaehler=W("306.0", t, t), auto_laedt=W("off", T(27, 7, 6, 4), T(27, 7, 6, 4)),
           stecker=W("Charging", t, t), vorklima_fenster=W("on", T(27, 7, 6, 2), T(27, 7, 6, 2)))
zn = L.Zustand(ladeart="aus", ladeart_seit=t - 6)
en = lauf(zn, qn, L.Ereignis("wechsel", "leistung", W("unavailable", t - 24, t - 24), qn.leistung))
check("LS Ladeart: neuer Strom, Auto meldet aus, Strom erst 0 s -> startet", en.zustand.ladeart == "startet", en.zustand.ladeart)
em8 = lauf(en.zustand, L.Quellen(**{**qn.__dict__, "jetzt": T(27, 7, 8, 0)}), L.Ereignis("minute"))
em_ = lauf(em8.zustand, L.Quellen(**{**qn.__dict__, "jetzt": T(27, 7, 9, 0)}), L.Ereignis("minute"))
check("LS volle Minute: 07:08 erst 95 s Strom -> startet; 07:09 nach 2 min entscheidet die Vorlage ohne neuen Messwert -> heizt",
      em8.zustand.ladeart == "startet" and em_.zustand.ladeart == "heizt" and em_.zustand.ladeart_seit == T(27, 7, 9, 0),
      f"{em8.zustand.ladeart} {em_.zustand.ladeart}")
check("LS still (waehrend des Starts): nur die Vorlage rechnet, kein Lauf der 82",
      lauf(zn, qn, L.Ereignis("wechsel", "leistung", W("unavailable", t - 24, t - 24), qn.leistung, still=True)).zustand.boxstrom is None)
# Teil 4: ein Wechsel nur der Attribute einer Entitaet der Vorlage ist in HA ein state_changed, die Vorlage rechnet neu (ein Wechsel der
# Ladeart stoesst dann die 82 an, deren Ausloeser die Ladeart ist); die Ausloeser auf die Quelle selbst hoeren auf Attribute nicht
ea = lauf(zn, qn, L.Ereignis("attribute", "leistung"))
check("LS nur Attribute der Leistung: die Vorlage Ladeart rechnet neu (startet), die 82 laeuft auf den Wechsel an (nach 3 min pruefen)",
      ea.zustand.ladeart == "startet" and [x.art for x in ea.zustand.termine] == ["ladeart_3min"], f"{ea.zustand.ladeart} {ea.zustand.termine}")
check("LS nur Attribute einer Quelle ausserhalb der Vorlage (App): die Ladeart rechnet nicht neu",
      lauf(zn, qn, L.Ereignis("attribute", "app")).zustand.ladeart == "aus")
# Teil 4 (Fund 2): "Ladeart vom Auto" rechnet HA beim Start, zur vollen Minute und bei jedem Wechsel ihrer einzigen Entitaet (dem
# Ladestatus des Autos, auch nur Attribute) neu, nicht bei Wechseln anderer Quellen; frisch heisst unter 5 min seit last_reported
t = T(27, 8, 0, 10)
qa = stand(t, leistung=W("5.0", t - 60, t - 60), auto_laedt=W("on", t - 3000, t - 290), stecker=W("Charging", t - 3000, t - 3000))
za = lauf(L.Zustand(ladeart="laedt", ladeart_seit=t - 3000), qa, L.Ereignis("start")).zustand
q20 = L.Quellen(**{**qa.__dict__, "jetzt": t + 20, "leistung": W("5.1", t + 20, t + 20)})
z20 = lauf(za, q20, L.Ereignis("wechsel", "leistung", qa.leistung, q20.leistung)).zustand
q50 = L.Quellen(**{**q20.__dict__, "jetzt": t + 50})
check("LS vom Auto: beim Start frisch (290 s); ein Wechsel der Leistung nach 310 s rechnet sie nicht neu, erst die volle Minute (aus)",
      za.vom_auto and z20.vom_auto and not lauf(z20, q50, L.Ereignis("minute")).zustand.vom_auto)
check("LS vom Auto: nur Attribute des Ladestatus (state_changed) rechnen sie neu (310 s -> aus)",
      not lauf(za, q20, L.Ereignis("attribute", "auto_laedt")).zustand.vom_auto)

# --------------------------------------------------------------------------------------------------------------
# Vorklimatisierung: Anker festhalten (heute schreibt ihn noch HA)
# --------------------------------------------------------------------------------------------------------------
t = T(25, 7, 17, 12)
qv = stand(t, zaehler=W("281.145", t - 5, t - 5), vorklima_merker=W("1795450000;80", T(25, 6, 0), T(25, 6, 0)))
zv = L.Zustand(anker=78.0, zaehler_anker=279.0, topf_anker=22.0, laden=24.545, offen=0.0, punkte_je_kwh=1.15)
zv = L.Zustand(**{**zv.__dict__, "geschaetzt": L.schaetzung(zv, qv)})
check("LS Vorklima-Deckel: Schaetzung hoechstens bis zum Ziel aus dem Merker (80)", zv.geschaetzt == 80.0, str(zv.geschaetzt))
ev = lauf(zv, qv, L.Ereignis("anker_halten"))
check("LS Vorklima-Ende: Anker = gekappte Schaetzung 80, Topf-Anker 24,545, Zaehler-Anker, Quelle vorklima",
      ev.zustand.anker == 80.0 and ev.zustand.topf_anker == 24.545 and ev.zustand.zaehler_anker == 281.145
      and ev.zustand.quelle == "vorklima", f"{ev.zustand.anker} {ev.zustand.topf_anker}")

# --------------------------------------------------------------------------------------------------------------
# Weg 1 der Uebernahme (30.11., Muster26: "dann weiter"): der Kern haelt den Anker am Fensterende selbst, wie der erste
# Block der Vorklimatisierung (Bedingung und Reihenfolge laut Wallbox-Chat 30.11. aus actions[2]); Werte vom 25.11. 07:17:12
# --------------------------------------------------------------------------------------------------------------
from dataclasses import replace as _ersetze  # noqa: E402

leer = W("", t, t)
ende = lauf(zv, _ersetze(qv, vorklima_merker=leer), L.Ereignis("wechsel", "vorklima_merker", qv.vorklima_merker, leer))
check("LS Vorklima-Ende selbst: Merker 'Zeit;80' -> leer, Deckel hatte gekappt (roh 80,927 > 80,05): Anker 80, Topf-Anker 24,545, "
      "Zaehler-Anker 281,145, Quelle vorklima, die Schaetzung bleibt bei 80",
      ende.zustand.anker == 80.0 and ende.zustand.topf_anker == 24.545 and ende.zustand.zaehler_anker == 281.145
      and ende.zustand.quelle == "vorklima" and ende.zustand.geschaetzt == 80.0 and L.roh_schaetzung(zv, qv) == 80.927,
      f"{ende.zustand.anker} {ende.zustand.geschaetzt} {L.roh_schaetzung(zv, qv)}")
check("LS Vorklima-Ende selbst: die Anker-Zeit bleibt (sonst schaerfte das Fahrtenbuch anders nach)", ende.zustand.anker_zeit == zv.anker_zeit)
check("LS Vorklima-Ende selbst: das Festhalten kommt vor allem anderen dieses Wechsels (Anker vor der Aufteilung im Fenster)",
      ende.spur and "Vorklima-Ende: Anker festgehalten bei 80.0" in ende.spur[0], str(ende.spur[:2]))
hand = W("hand", t, t)
e_hand = lauf(zv, _ersetze(qv, vorklima_merker=hand), L.Ereignis("wechsel", "vorklima_merker", qv.vorklima_merker, hand))
check("LS Vorklima-Ende selbst: auch beim Eingriff von Hand (Merker -> hand)", e_hand.zustand.anker == 80.0 and e_hand.zustand.quelle == "vorklima")
zk = L.Zustand(**{**zv.__dict__, "laden": 23.5})
zk = L.Zustand(**{**zk.__dict__, "geschaetzt": L.schaetzung(zk, qv)})
e_kein = lauf(zk, _ersetze(qv, vorklima_merker=leer), L.Ereignis("wechsel", "vorklima_merker", qv.vorklima_merker, leer))
check("LS Vorklima-Ende selbst: ohne Kappung (roh 79,725 nicht ueber 79,7 + 0,05) bleibt der Anker",
      zk.geschaetzt == 79.7 and e_kein.zustand.anker == 78.0 and e_kein.zustand.quelle == zk.quelle, f"{zk.geschaetzt} {e_kein.zustand.anker}")
neues = W("1795460000;85", t, t)
faelle = [
    ("neues Fenster (Ziffer -> Ziffer)", qv.vorklima_merker, neues, False),
    ("Start (leer -> Ziffer)", W("", t - 60, t - 60), qv.vorklima_merker, False),
    ("Ende nach Eingriff von Hand (hand -> leer)", W("hand", t - 60, t - 60), leer, False),
]
for name, alt_m, neu_m, still in faelle:
    e_x = lauf(zv, _ersetze(qv, vorklima_merker=neu_m), L.Ereignis("wechsel", "vorklima_merker", alt_m, neu_m, still=still))
    check(f"LS Vorklima-Ende selbst: kein Festhalten bei {name}", e_x.zustand.anker == 78.0, str(e_x.zustand.anker))
e_still = lauf(zv, _ersetze(qv, vorklima_merker=leer), L.Ereignis("wechsel", "vorklima_merker", qv.vorklima_merker, leer, still=True))
check("LS Vorklima-Ende selbst: waehrend des Starts von HA nicht (die Automation hoert dann nicht)", e_still.zustand.anker == 78.0)
qz = _ersetze(qv, zaehler=W("unavailable", t - 5, t - 5), vorklima_merker=leer)
e_z = lauf(zv, qz, L.Ereignis("wechsel", "vorklima_merker", qv.vorklima_merker, leer))
check("LS Vorklima-Ende selbst: ohne Zahl vom Boxzaehler nicht (zr | is_number)", e_z.zustand.anker == 78.0)
zh = L.Zustand(**{**zv.__dict__, "anker": 80.0, "topf_anker": 24.545, "zaehler_anker": 281.145, "quelle": "vorklima"})
zh = L.Zustand(**{**zh.__dict__, "geschaetzt": L.schaetzung(zh, qv)})
e_h = lauf(zh, _ersetze(qv, vorklima_merker=leer), L.Ereignis("wechsel", "vorklima_merker", qv.vorklima_merker, leer))
check("LS Vorklima-Ende selbst: hat HA den Anker schon gehalten (Schatten), haelt der Kern nicht noch einmal",
      e_h.zustand.anker == 80.0 and not any("Vorklima-Ende" in s for s in e_h.spur), str(e_h.spur[:2]))

# --------------------------------------------------------------------------------------------------------------
# Startregel ab Zuendung an (29.11.): voriger Zustand der App muss eine Zahl sein
# --------------------------------------------------------------------------------------------------------------
t = T(29, 11, 40, 46)
qa29 = stand(t, app=W("76.31545", t, t), tibber=W("80", T(28, 21, 59), T(28, 21, 59)), ziel=W("80", T(29, 1, 43, 47), T(29, 1, 43, 47)),
             zuendung=W("on", T(29, 11, 40, 18), T(29, 11, 40, 18)), zaehler=W("330.0", t - 60, t - 60), box=W("Frei", t - 9000, t - 9000))
za29 = L.Zustand(anker=80.0, zaehler_anker=330.0, topf_anker=70.0, laden=70.0, offen=0.0, versatz=1.9, quelle="app",
                 anker_zeit=T(28, 17, 20, 22), geschaetzt=80.0, ladeart="aus", ladeart_seit=T(28, 17, 0))
vorher_unavailable = W("unavailable", T(29, 1, 43, 44), T(29, 1, 43, 44))
vorher_zahl = W("67.60139", T(28, 17, 20, 22), T(28, 17, 23, 1))
# Bis 29.11. 22:44 verlangte der Zweig Zuendung als vorigen Zustand eine Zahl; am Anlassfall stand die App davor auf unavailable
# (Befund beim Nachrechnen). Der Wallbox-Chat hat den Waechter gestrichen (Muster26 dort: "ja du darfst"); der Kern folgt.
e29u = lauf(za29, qa29, L.Ereignis("wechsel", "app", vorher_unavailable, qa29.app))
check("LS 29.11. 11:40:46 wie im Recorder, voriger App-Zustand unavailable: seit 29.11. abends greift die Startregel (Versatz 3,68, "
      "Schaetzung bleibt 80); bis dahin Anker 78,22",
      L.start_neu(za29, qa29, vorher_unavailable, qa29.app) and e29u.zustand.anker == 80.0 and e29u.zustand.versatz == 3.68,
      f"{e29u.zustand.anker} {e29u.zustand.versatz}")
e29 = lauf(za29, qa29, L.Ereignis("wechsel", "app", vorher_zahl, qa29.app))
check("LS 29.11. mit einer Zahl als vorigem Zustand: nur der Versatz neu (3,68), Schaetzung bleibt 80",
      L.start_neu(za29, qa29, vorher_zahl, qa29.app) and e29.zustand.anker == 80.0 and e29.zustand.versatz == 3.68,
      f"{e29.zustand.anker} {e29.zustand.versatz}")

# --------------------------------------------------------------------------------------------------------------
# Berichtigung von Hand (Stufe 5c2b, 12.12.2026): der Dienst foxhome.ladestand_setzen statt des Helfers des Ankers
# --------------------------------------------------------------------------------------------------------------
def von_hand(z, q, text):
    return lauf(z, q, L.Ereignis("von_hand", neu=None if text is None else W(text, q.jetzt, q.jetzt)))


zh = von_hand(z0, q0, "64.0")
check("LS von Hand 64: Anker 64, Quelle hand, Zeit jetzt; Zaehler-Anker auf den Zaehler von jetzt (280 statt 279), Topf-Anker Laden + "
      "offen (20,5 statt 20); die Schaetzung zeigt den Anker",
      zh.zustand.anker == 64.0 and zh.zustand.quelle == "hand" and zh.zustand.anker_zeit == t0 and zh.zustand.zaehler_anker == 280.0
      and zh.zustand.topf_anker == 20.5 and zh.zustand.geschaetzt == 64.0 and zh.zustand.versatz == z0.versatz,
      f"{zh.zustand.anker} {zh.zustand.quelle} {zh.zustand.anker_zeit - t0} {zh.zustand.zaehler_anker} {zh.zustand.topf_anker} "
      f"{zh.zustand.geschaetzt}")
check("LS von Hand: die Spur nennt den Anker", any(s.endswith("von Hand -> Anker 64") for s in zh.spur), str(zh.spur))
weiter = lauf(zh.zustand, stand(t0 + 60, **{k: v for k, v in q0.__dict__.items() if k != "jetzt"}), L.Ereignis("minute"))
check("LS von Hand: die naechste volle Minute ohne neue kWh laesst den Anker stehen",
      weiter.zustand.anker == 64.0 and weiter.zustand.quelle == "hand" and weiter.zustand.geschaetzt == 64.0,
      f"{weiter.zustand.anker} {weiter.zustand.quelle} {weiter.zustand.geschaetzt}")
grenzen = [von_hand(z0, q0, x).zustand for x in ("120", "-5", "0", "63.456")]
check("LS von Hand: ueber 100 gilt 100, unter 0 gilt 0, 0 ist ein Wert (Quelle hand), zwei Nachkommastellen",
      [g.anker for g in grenzen] == [100.0, 0.0, 0.0, 63.46] and {g.quelle for g in grenzen} == {"hand"}
      and [g.geschaetzt for g in grenzen] == [100.0, 0.0, 0.0, 63.5],
      str([(g.anker, g.quelle, g.geschaetzt) for g in grenzen]))
ohne = [von_hand(z0, q0, x) for x in (None, "nan", "unavailable", "")]
check("LS von Hand ohne Zahl (fehlt, nan, unavailable, leer): nichts aendert sich, keine Spur",
      all(e.zustand == z0 and not e.spur for e in ohne), str([(e.zustand.anker, e.spur) for e in ohne]))
q_null = stand(t0, **{**{k: v for k, v in q0.__dict__.items() if k != "jetzt"}, "zaehler": W("0", t0, t0)})
q_kein = stand(t0, **{k: v for k, v in q0.__dict__.items() if k not in ("jetzt", "zaehler")})
z_ohne_topf = L.Zustand(**{**z0.__dict__, "laden": None})
zn, zk, zt = von_hand(z0, q_null, "64").zustand, von_hand(z0, q_kein, "64").zustand, von_hand(z_ohne_topf, q0, "64").zustand
check("LS von Hand: Zaehler 0 oder ohne Zaehler bleibt der alte Zaehler-Anker (279), ohne Topf Laden der alte Topf-Anker (20); "
      "der Anker steht trotzdem und die Schaetzung zeigt ihn",
      zn.zaehler_anker == 279.0 and zk.zaehler_anker == 279.0 and zt.topf_anker == 20.0 and zt.zaehler_anker == 280.0
      and {zn.anker, zk.anker, zt.anker} == {64.0} and {zn.geschaetzt, zk.geschaetzt, zt.geschaetzt} == {64.0},
      f"{zn.zaehler_anker} {zk.zaehler_anker} {zt.topf_anker} {zt.zaehler_anker} {zn.geschaetzt} {zk.geschaetzt} {zt.geschaetzt}")

# --------------------------------------------------------------------------------------------------------------
# Bauform
# --------------------------------------------------------------------------------------------------------------
baum = ast.parse(dict(_pfad.kern_quellen())["ladestand.py"])
docs = {id(k.body[0].value) for k in ast.walk(baum) if isinstance(k, (ast.Module, ast.ClassDef, ast.FunctionDef)) and k.body
        and isinstance(k.body[0], ast.Expr) and isinstance(k.body[0].value, ast.Constant)}
texte = [k.value for k in ast.walk(baum) if isinstance(k, ast.Constant) and isinstance(k.value, str) and id(k) not in docs]
entitaeten = [x for x in texte if re.search(r"\b(sensor|binary_sensor|input_\w+|switch|number|button|automation)\.[a-z0-9_]+", x)]
check("LS BAU der Kern nennt keine Entitaet, nur Rollen (Regel 18.09.: nicht geraetespezifisch)", not entitaeten, str(entitaeten))
check("LS BAU der Kern liest keine Uhr: die Zeit kommt nur aus den Quellen",
      not any(isinstance(k, ast.Attribute) and k.attr in ("time", "now", "utcnow", "monotonic") for k in ast.walk(baum)))

# --------------------------------------------------------------------------------------------------------------
# Faelle aus den Pruefstaenden
# --------------------------------------------------------------------------------------------------------------
ORDNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ladestand_faelle")
dateien = sorted(n for n in os.listdir(ORDNER) if n.startswith("faelle_") and n.endswith(".py")) if os.path.isdir(ORDNER) else []
for name in dateien:
    spec = importlib.util.spec_from_file_location(f"ladestand_faelle_{name[:-3]}", os.path.join(ORDNER, name))
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    vorher = ZAHL
    modul.pruefen(check, L)
    check(f"LS BAU {name} bringt Faelle mit", ZAHL - vorher > 0)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
