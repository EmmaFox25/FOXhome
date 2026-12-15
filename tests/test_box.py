"""Pruefungen fuer Box stellen (kern/box.py, Baustein 3b des Umzugs der Auto-Logik: FOXwallbox nach FOXhome). Ohne HA, ohne FOXcore.

Teil A: die Faelle der Gegenprobe (werkzeuge/box_gegenprobe.py, 01.12.2026). Dort lief FOXcores eigener Code (ha_foxwallbox.py mit der
echten Modulinstanz, Lauscher, Takt, Nachzug, Pausewache und den Bedienwegen) neben dem Kern an derselben Anlage: 21 Szenen aus FOXcores
eigenen Pruefungen und zufaellige Laeufe. Gespeichert sind FOXcores Antworten; der Kern muss Schritt fuer Schritt dieselben Aufrufe,
dieselben Belege (jedes Feld, die Vorgaenge als Gruppen), dasselbe Statuswort und dieselben Merker liefern. So bleibt die Pruefung
gueltig, wenn FOXcore einmal abgeschaltet ist (seit S8, 07.12.2026). Das Werkzeug ist seit Stufe 2e der Gliederung in Rente (zuletzt im
Commit 3e04fe3); die Faelle in tests/box_faelle bleiben.

Teil B: die Regeln einzeln, mit Muster26s Worten und FOXcores Bezeichnungen (tests/test_foxwallbox_sim_gate.py), die Erwartungen von
Hand gerechnet: Einstecken, Ladebeginn, Start, Pause, Abstecken, Not-Aus, Lesesperre nach dem Start, Nachzug, Pausewache, Beenden,
Phase, Einheit, Raster, Statuswort, Ausgaenge der Aufrufe.

Namen beginnen mit "BX" (Box). Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_box.py
"""

from __future__ import annotations

import gzip
import json
import os
import sys
from collections import Counter
from dataclasses import replace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pfad  # noqa: E402

B = _pfad.kern_modul("box")
WB = _pfad.kern_modul("wallbox")
ZAHL = 0
FEHLER = []

T0 = 1795284000.0  # 20.11.2026 18:00 UTC
LADEN, VERFUEGBAR, FREIGABE = "switch.probe_charger_charge_control", "switch.probe_charger_availability", "input_boolean.probe_wallbox_ladefreigabe"
NAMEN = B.Namen(laden_schalter=LADEN, verfuegbar_schalter=VERFUEGBAR, freigabe=FREIGABE, geraet="charger", praefix="sensor.charger",
                wunsch_schalter="switch.foxwallbox_laden", wer="FOXcore", einheit_vorgabe="Power")
STEMPEL = "2026-11-20T17:00:00+00:00"
SMART = "Core,FirmwareManagement,SmartCharging"


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


def merker(z):
    return {
        "laden": z.laden, "anlauf": z.anlauf, "hergeleitet": z.hergeleitet, "geladen_tx": z.geladen_tx, "nachzug_tx": z.nachzug_tx,
        "tx_gelesen": z.tx_gelesen, "nachzug_gemeldet": z.nachzug_gemeldet, "grenze_tx": z.grenze_tx,
        "pausewache_bis": None if z.pausewache_bis is None else round(z.pausewache_bis, 3), "pausewache_tx": z.pausewache_tx,
        "pausewache_zahl": z.pausewache_zahl, "phase_angefordert": z.phase_angefordert, "phase_wunsch": z.phase_wunsch,
        "sollwert_w": float(z.sollwert_w), "notaus": z.notaus,
    }


def gruppen(liste):
    namen = {}
    return [namen.setdefault(b, len(namen)) for b in liste]


def ohne_vorgang(belege):
    return [{k: v for k, v in b.items() if k != "vorgang"} for b in belege]


# --------------------------------------------------------------------------------------------------------------
# Teil A: die Faelle der Gegenprobe (FOXcores Antworten)
# --------------------------------------------------------------------------------------------------------------
if not _pfad.OEFFENTLICH:  # die Gegenprobe mit echten Zustaenden bleibt privat (Stufe 6c)
    from _wortlaut_foxcore import wie_foxcore  # seit 6d: FOXhomes neue Texte auf FOXcores Wortlaut (privat)
    daten = json.load(gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "box_faelle", "gegenprobe_2026-12-01.json.gz"), "rt",
                                encoding="utf-8"))
    namen_gp = B.Namen(**daten["namen"])
    deckung = Counter()
    zufall_gleich = zufall_schritte = 0
    erste_abweichung = ""
    for fall in daten["faelle"]:
        z = B.schritt(B.Zustand(sollwert_w=float(fall["soll"]), notaus=fall["notaus"]), B.Quellen(jetzt=T0, namen=namen_gp),
                      B.Ereignis("start", wert=fall["kennung"])).zustand
        gleich = schritte = 0
        for s in fall["schritte"]:
            if "q" not in s:
                z = replace(z, **s["merker"])
                continue
            e = dict(s["e"])
            e["ausgaenge"] = tuple(e.get("ausgaenge", ()))
            erg = B.schritt(z, B.Quellen(namen=namen_gp, **s["q"]), B.Ereignis(**e))
            z = erg.zustand
            aufrufe = wie_foxcore([[a.domain, a.dienst, a.inhalt] for a in erg.aufrufe])
            belege = wie_foxcore([b.als_ereignis() for b in erg.belege])
            ok = (aufrufe == s["aufrufe"] and ohne_vorgang(belege) == ohne_vorgang(s["belege"])
                  and gruppen([b["vorgang"] for b in belege]) == gruppen([b["vorgang"] for b in s["belege"]])
                  and (e["art"] != "takt" or z.wort == s["wort"]) and merker(z) == s["merker"])
            schritte += 1
            gleich += ok
            if not ok and not erste_abweichung:
                erste_abweichung = "%s Schritt %d %s" % (fall["name"], schritte, e)
            deckung["art:" + e["art"]] += 1
            for b in s["belege"]:
                deckung["beleg:%s/%s" % (b["quelle"], b["ergebnis"])] += 1
                if "NICHT abgesetzt (" in (b["grund"] or ""):
                    deckung["nachzug:" + b["grund"].split("NICHT abgesetzt (")[1].split(")")[0]] += 1
            for a in s["aufrufe"]:
                deckung["aufruf:%s.%s" % (a[0], a[1])] += 1
            if e["art"] == "takt":
                deckung["wort:%s" % s["wort"]] += 1
            for t in erg.spur:
                if "Pausewache: " in t:
                    deckung["wache:" + t.split("Pausewache: ")[1]] += 1
        if fall["name"].startswith("szene_"):
            check("BX Gegenprobe %s: %d Schritte wie FOXcore" % (fall["name"][6:], schritte), gleich == schritte and schritte > 0,
                  "%d von %d; %s" % (gleich, schritte, erste_abweichung))
        else:
            zufall_gleich += gleich
            zufall_schritte += schritte
    check("BX Gegenprobe Zufall: jeder Schritt wie FOXcore (Aufrufe, Belege, Statuswort, Merker)",
          zufall_gleich == zufall_schritte > 5000, "%d von %d; %s" % (zufall_gleich, zufall_schritte, erste_abweichung))
    check("BX Gegenprobe deckt jedes Ereignis ab", all(deckung["art:" + a] > 50 for a in
                                                       ("takt", "wechsel", "zeit", "laden", "leistung", "beenden", "notaus", "phase", "start")),
          str({k: v for k, v in deckung.items() if k.startswith("art:")}))
    check("BX Gegenprobe deckt jedes Statuswort ab", all(deckung["wort:" + w] > 5 for w in (
        "Frei", "Angesteckt", "Bereit", "Startet", "Laedt", "Pausiert", "Fahrzeug pausiert", "Beendet", "Not-Aus", "Stoerung", "Nicht verfuegbar",
        "Unbekannt")))
    check("BX Gegenprobe deckt jeden verweigerten Nachzug ab", all(deckung["nachzug:" + v] > 5 for v in B.ABHILFE_FAELLE))
    check("BX Gegenprobe deckt jeden Ausgang der Pausewache ab", all(deckung["wache:" + v] > 5 for v in (
        "gestartet", "anlaufsperre", "keine_ladung", "pausiert", "aufgegeben", "nachgeschickt")))
    check("BX Gegenprobe deckt jeden Aufruf ab", all(deckung["aufruf:" + a] > 50 for a in (
        "ocpp.set_charge_rate", "switch.turn_on", "switch.turn_off", "input_boolean.turn_on", "input_boolean.turn_off", "rest.phase")))
    check("BX Gegenprobe deckt jedes Ergebnis jeder Quelle ab", all(deckung["beleg:%s/%s" % (q, r)] > 0 for q, r in (
        ("hand", "abgesetzt"), ("hand", "verweigert"), ("hand", "ohne_gegenstand"), ("hand", "keine_transaktion"), ("hand", "fehlgeschlagen"),
        ("nachzug", "abgesetzt"), ("nachzug", "verweigert"), ("nachzug", "ohne_gegenstand"), ("nachzug", "fehlgeschlagen"),
        ("einstecken", "abgesetzt"), ("einstecken", "verweigert"), ("einstecken", "ohne_gegenstand"), ("dienst", "abgesetzt"),
        ("karte", "abgesetzt"), ("tick", "verweigert"))))


# --------------------------------------------------------------------------------------------------------------
# Teil B: die Regeln einzeln
# --------------------------------------------------------------------------------------------------------------
class Box:
    """Der Kern an einer Anlage aus Rohwerten; die Freigabe-Anzeige folgt den Aufrufen wie in HA."""

    def __init__(self, soll=4200.0, notaus=False, phase="threePhase", vorher=None, **welt):
        self.t = T0
        self.welt = dict(status="Available", transaktion="0", freigabe="off", laden_schalter="off", verfuegbar_schalter="on",
                         einheit="Power", einheit_stempel=STEMPEL, merkmale=SMART, dienst_da=True)
        self.welt.update(welt)
        self.phase = phase
        self.z = B.Zustand(sollwert_w=float(soll), notaus=notaus, vorher=vorher)
        self.aufrufe, self.belege, self.spur = [], [], []
        self.schritt("start", wert="k")

    def q(self, takt=False):
        return B.Quellen(jetzt=self.t, namen=NAMEN, phase_soll=self.phase if takt else None, **self.welt)

    def schritt(self, art, ausgaenge=(), **kw):
        erg = B.schritt(self.z, self.q(art == "takt"), B.Ereignis(art, ausgaenge=tuple(ausgaenge), **kw))
        self.z = erg.zustand
        for a in erg.aufrufe:
            if a.ziel == "freigabe" and self.welt.get("freigabe") is not None:
                self.welt["freigabe"] = "on" if a.dienst == "turn_on" else "off"
        self.aufrufe += erg.aufrufe
        self.belege += erg.belege
        self.spur += erg.spur
        return erg

    def nach(self, s):
        ziel = self.t + s
        while self.z.pausewache_bis is not None and self.z.pausewache_bis <= ziel:
            self.t = self.z.pausewache_bis
            self.schritt("zeit")
        self.t = ziel

    def takt(self):
        self.nach(2)
        return self.schritt("takt")

    def wechsel(self, rolle, neu, ausgaenge=()):
        self.nach(2)
        feld = "status" if rolle == "status" else "transaktion"
        alt = self.welt[feld]
        self.welt[feld] = neu
        return self.schritt("wechsel", rolle=rolle, alt=alt, neu=neu, ausgaenge=ausgaenge)

    def bedienen(self, art, wert=None, von="hand", ausgaenge=()):
        self.nach(2)
        return self.schritt(art, wert=wert, von=von, ausgaenge=ausgaenge)


def kurz(aufrufe):
    """Aufrufe kurz: ('profil', tx, W), ('laden_schalter', 'an'), ('freigabe', 'aus'), ('phase', wert) ..."""
    aus = []
    for a in aufrufe:
        d = a.inhalt
        if a.ziel == "profil":
            p = d["custom_profile"]
            aus.append(("profil", p["transactionId"], p["chargingSchedule"]["chargingSchedulePeriod"][0]["limit"]))
        elif a.ziel == "phase":
            aus.append(("phase", d["wert"]))
        else:
            aus.append((a.ziel, "an" if a.dienst == "turn_on" else "aus"))
    return aus


def belegt(belege):
    return [(b.quelle, b.weg, b.ergebnis) for b in belege]


# 29.10.: Einstecken, Ladebeginn, Start, Pause, Abstecken
b = Box(soll=4200)
b.takt()
b.merker_vor = b.z.anlauf
erg = b.wechsel("status", "Preparing")
check("BX Einstecken (29.10. \"jedes Auto mit 0 W freigeben\"): Freigabe-Anzeige ein, RemoteStart, kein Profil",
      kurz(erg.aufrufe) == [("freigabe", "an"), ("laden_schalter", "an")], str(kurz(erg.aufrufe)))
check("BX Einstecken: belegt als Quelle 'einstecken', Wunsch aus mit 0 W; Einstecken allein laedt nie (28.09.)",
      [(x.quelle, x.ergebnis, x.wunsch_laden, x.wunsch_watt) for x in erg.belege] == [("einstecken", "abgesetzt", "aus", 0.0)]
      and b.z.laden is False)
check("BX Einstecken ist ein Handgriff: die Lesesperre nach dem Start faellt", b.merker_vor is True and b.z.anlauf is False)
check("BX Einstecken: das Wort folgt sofort, nicht erst im Takt (08.12.2026): 'Angesteckt', solange keine Ladung offen ist",
      b.z.wort == "Angesteckt", str(b.z.wort))
b.welt["status"] = "SuspendedEVSE"
erg = b.wechsel("transaktion", "7401")
check("BX Ladebeginn: sofort 0 W als TxProfile in genau diese Ladung (Nachzug), kein RemoteStop",
      kurz(erg.aufrufe) == [("profil", 7401, 0)] and belegt(erg.belege) == [("nachzug", "ocpp", "abgesetzt")], str(kurz(erg.aufrufe)))
erg = b.takt()
check("BX Ladebeginn: der Takt danach schickt nichts nach (genau einmal je Ladung), Wort 'Bereit'",
      erg.aufrufe == () and b.z.wort == "Bereit", f"{erg.aufrufe} {b.z.wort}")
erg = b.bedienen("laden", True)
check("BX Start: Sollwert 4200 -> 4140 W (Raster, abgerundet) als TxProfile in dieselbe Ladung, kein zweiter RemoteStart",
      kurz(erg.aufrufe) == [("profil", 7401, 4140)], str(kurz(erg.aufrufe)))
check("BX Start: der Beleg nennt den gerasterten Wunsch (4140) und Quelle 'hand'",
      [(x.quelle, x.wunsch_laden, x.wunsch_watt) for x in erg.belege] == [("hand", "ein", 4140.0)])
b.takt()
check("BX Start: Wort 'Startet', bis die Box laedt", b.z.wort == "Startet", str(b.z.wort))
b.wechsel("status", "Charging")
b.takt()
check("BX Laden: Wort 'Laedt'", b.z.wort == "Laedt", str(b.z.wort))
erg = b.bedienen("laden", False)
check("BX Pause ist 0 W in der offenen Ladung, nie RemoteStop (29.10.: ein RemoteStop sperrt bis zum Abstecken)",
      kurz(erg.aufrufe) == [("profil", 7401, 0)], str(kurz(erg.aufrufe)))
b.wechsel("status", "SuspendedEVSE")
b.takt()
check("BX Pause nach dem Laden: Wort 'Pausiert' (nicht 'Bereit'), die Ladung bleibt offen",
      b.z.wort == "Pausiert" and b.welt["transaktion"] == "7401", str(b.z.wort))
n = len(b.aufrufe)
b.wechsel("status", "Finishing")
erg = b.wechsel("status", "Available")
check("BX Abstecken (29.10. \"beim Abstecken auf aus\"): Freigabe-Anzeige aus, kein Befehl an die Box",
      kurz(b.aufrufe[n:]) == [("freigabe", "aus")] and erg.belege == (), str(kurz(b.aufrufe[n:])))
check("BX Abstecken: das Wort ist sofort 'Frei', nicht erst im Takt (08.12.2026)", b.z.wort == "Frei", str(b.z.wort))
b.wechsel("transaktion", "0")
b.takt()
check("BX nach dem Abstecken: Wort 'Frei'", b.z.wort == "Frei", str(b.z.wort))

# 08.12.2026, 10:22: nach "Ladung beenden" 4 s umgesteckt, zwischen zwei Takten. Bis dahin zeigte das Wort dabei nie "Frei".
b = Box(status="SuspendedEV", transaktion="0", freigabe="on")
b.takt()
w_vor = b.z.wort
b.wechsel("status", "Available")
w_ab = b.z.wort
erg = b.wechsel("status", "Preparing")
w_an = b.z.wort
check("BX 4 s umgesteckt (08.12.): das Wort 'Angesteckt' -> 'Frei' -> 'Angesteckt' ohne Takt; das Einstecken gibt frei und startet",
      (w_vor, w_ab, w_an) == ("Angesteckt", "Frei", "Angesteckt") and kurz(erg.aufrufe) == [("freigabe", "an"), ("laden_schalter", "an")],
      f"{w_vor} {w_ab} {w_an} {kurz(erg.aufrufe)}")
b.welt["status"] = "SuspendedEVSE"
b.wechsel("transaktion", "7402")
b.takt()
check("BX 4 s umgesteckt: mit der neuen Ladung zeigt der Takt 'Bereit'", b.z.wort == "Bereit", str(b.z.wort))

# Kein Einstecken: Wiederverbinden und der erste Zustand nach dem Start
b = Box(status="unavailable")
w0 = b.z.wort
erg1 = b.wechsel("status", "Preparing")
erg2 = b.schritt("wechsel", rolle="status", alt=None, neu="Preparing")
check("BX kein Einstecken: Wiederverbinden (unavailable -> Preparing) und der erste Zustand nach dem Start schicken nichts",
      erg1.aufrufe == erg2.aufrufe == () and erg1.belege == erg2.belege == () and b.z.anlauf is True)
check("BX kein Einstecken: das Wort bleibt bis zum Takt (sofort folgt es nur dem Ein- und Abstecken, 08.12.)", b.z.wort == w0,
      f"{w0} {b.z.wort}")
check("BX nach dem Start ohne Auto: Wort 'Angesteckt' gibt es nur ohne offene Ladung", B.status_wort(
    "suspendedevse", "SuspendedEVSE", tx_offen=False, laden=False, schon_geladen=False, notaus=False) == "Angesteckt")

# Not-Aus
b = Box(notaus=True)
erg = b.wechsel("status", "Preparing")
check("BX Not-Aus: Einstecken gibt nicht frei - kein Befehl, Beleg 'verweigert', die Lesesperre bleibt",
      erg.aufrufe == () and belegt(erg.belege) == [("einstecken", "keiner", "verweigert")] and b.z.anlauf is True)
b = Box(status="Charging", transaktion="51", freigabe="on")
b.takt()
erg = b.bedienen("notaus", True)
check("BX Not-Aus setzt beide Frames: RemoteStop, dann ChangeAvailability Inoperative; der Riegel steht",
      kurz(erg.aufrufe) == [("laden_schalter", "aus"), ("verfuegbar_schalter", "aus")] and b.z.notaus is True, str(kurz(erg.aufrufe)))
check("BX Not-Aus: beide Frames einzeln belegt, ein Vorgang", [x.grund.split(" auf ")[0] for x in erg.belege] == [
    "Not-Aus: RemoteStop", "Not-Aus: ChangeAvailability Inoperative"] and len({x.vorgang for x in erg.belege}) == 1)
check("BX Not-Aus hebt die Lesesperre nach dem Start nicht auf (24.09-N1)", b.z.anlauf is True)
n = len(b.aufrufe)
erg_s = b.bedienen("laden", True)
erg_l = b.bedienen("leistung", 3000)
erg_p = b.bedienen("phase", "onePhase")
check("BX Not-Aus: kein Start, keine Leistung, keine Phase - auch nicht von Hand, jeweils belegt 'verweigert'",
      b.aufrufe[n:] == [] and [x.ergebnis for x in erg_s.belege + erg_l.belege + erg_p.belege] == ["verweigert"] * 3)
check("BX Not-Aus: ein verweigerter Druck hebt die Lesesperre nicht auf (24.09-S5)", b.z.anlauf is True)
erg = b.bedienen("laden", False)
check("BX Not-Aus: eine Pause geht durch (ein Not-Aus, der das Abschalten verhindert, waere ein Widerspruch)",
      kurz(erg.aufrufe) == [("profil", 51, 0)], str(kurz(erg.aufrufe)))
erg = b.bedienen("notaus", False, von="dienst")
check("BX Not-Aus aufheben gibt nur die Verfuegbarkeit zurueck und startet nichts",
      kurz(erg.aufrufe) == [("verfuegbar_schalter", "an")] and b.z.notaus is False and b.z.laden is False, str(kurz(erg.aufrufe)))
b = Box(transaktion="0")
erg = b.bedienen("notaus", True, ausgaenge=("fehler:HomeAssistantError: Ladepunkt nicht verbunden",))
check("BX Not-Aus: wirft der RemoteStop, geht die Sperre trotzdem hinaus, und der Beleg heisst 'fehlgeschlagen' (24.09-N2)",
      kurz(erg.aufrufe) == [("laden_schalter", "aus"), ("verfuegbar_schalter", "aus")]
      and [x.ergebnis for x in erg.belege] == ["fehlgeschlagen", "abgesetzt"]
      and "NICHT abgesetzt: HomeAssistantError: Ladepunkt nicht verbunden" in erg.belege[0].grund, str(erg.belege))
erg = B.schritt(B.Zustand(), B.Quellen(jetzt=T0, namen=NAMEN, laden_schalter="off", verfuegbar_schalter="on"),
                B.Ereignis("notaus", wert=True))
check("BX Not-Aus ohne offene Ladung: der RemoteStop geht hinaus, heisst aber 'ohne_gegenstand' (keine Transaktion offen)",
      [x.ergebnis for x in erg.belege] == ["ohne_gegenstand", "abgesetzt"] and "aber keine Transaktion offen" in erg.belege[0].grund)

# Lesesperre nach dem Start (24.09. "nur abfragen nichts schalten"; 18.09. Eingriff von Hand steht ueber allem)
b = Box(status="Charging", transaktion="61", freigabe="on")
b.takt()
n = len(b.aufrufe)
erg = b.bedienen("laden", True, von="tick")
erg2 = b.bedienen("phase", "onePhase", von="tick")
check("BX Lesesperre: eine automatische Quelle stellt nach dem Start nichts, verweigert unter ihrer eigenen Quelle",
      b.aufrufe[n:] == [] and belegt(erg.belege + erg2.belege) == [("tick", "keiner", "verweigert")] * 2 and b.z.anlauf is True)
erg = b.bedienen("leistung", 6210)
check("BX Lesesperre: ein Handeingriff kommt durch und hebt sie auf; der Sollwert setzt die Grenze, ohne die Ladung anzufassen",
      b.z.anlauf is False and kurz(erg.aufrufe)[-1] == ("profil", 61, 6210) and ("laden_schalter", "an") not in kurz(erg.aufrufe))
check("BX Automationen zaehlen als von Hand (eins zu eins, 30.11.): 'hand' steht in der Liste, die die Sperre aufhebt",
      "hand" in B.MENSCH and "tick" not in B.MENSCH and "nachzug" not in B.MENSCH)

# Neustart in eine Ladung
for status, laden, wort in (("Charging", True, "Laedt"), ("SuspendedEVSE", False, "Bereit"), ("SuspendedEV", True, "Fahrzeug pausiert")):
    b = Box(status=status, transaktion="7401", freigabe="off")
    erg = b.takt()
    check("BX Neustart in eine Ladung (%s): Start/Pause=%s aus der Box, Freigabe-Anzeige ein, kein Befehl an die Box, Wort '%s'"
          % (status, laden, wort), b.z.laden is laden and kurz(erg.aufrufe) == [("freigabe", "an")] and b.z.wort == wort,
          f"{b.z.laden} {kurz(erg.aufrufe)} {b.z.wort}")
check("BX Neustart in eine Ladung: im Stellbuch steht, dass die Grenze nicht nachgezogen wird (erste Lesung) und was hilft",
      belegt(erg.belege) == [("nachzug", "keiner", "verweigert")] and "(erste_lesung)" in erg.belege[0].grund
      and "tippt den Sollwert einmal an" in erg.belege[0].grund)
erg = b.takt()
check("BX Neustart: der Takt danach stellt nichts und bucht nichts", erg.belege == () and erg.aufrufe == ())
b = Box(status="Available", transaktion="0", freigabe="off")
erg = b.takt()
check("BX Neustart ohne Ladung: der Freigabe-Helfer wird nicht angefasst", erg.aufrufe == ())
check("BX Neustart ohne Ladung: die erste Lesung heisst 'ohne Ladung'", b.z.erste_lesung == "ohne Ladung" and b.z.laden is False)


# Neustart bei SuspendedEV (09.12.2026, Muster26: "Neustart-Fehler beheben"): Start/Pause aus dem letzten Befehl dieser Ladung im
# Stellbuch. Am 08.12. um 12:57 stand nach einer Pause (0 W um 12:20) der Schalter auf an, und der Ladeplan schaltete nicht mehr ein.
def zeile(wunsch, tx, ergebnis="abgesetzt", quelle="hand", status="SuspendedEV"):
    return {"wunsch_laden": wunsch, "box_transaktion": tx, "ergebnis": ergebnis, "quelle": quelle, "box_status": status}


# die Zeilen des 08.12. wie im Stellbuch der Anlage (neueste zuerst; die Nummern der Ladungen hier erfunden)
AM_8_12 = [zeile(None, 7401, "verweigert", "nachzug"), zeile("aus", 7401), zeile("ein", 7401, status="SuspendedEVSE"),
           zeile("aus", 7401, quelle="nachzug", status="Charging"), zeile("aus", 7401, quelle="nachzug", status="Preparing"),
           zeile("aus", 0, quelle="einstecken", status="Preparing"), zeile("aus", 7400, status="Charging"), zeile("ein", 7400)]
check("BX letzter_wunsch: am 08.12. die Pause von 12:20 (die Zeile der ersten Lesung danach hat keinen Wunsch)",
      B.letzter_wunsch(AM_8_12) == (7401, False), str(B.letzter_wunsch(AM_8_12)))
check("BX letzter_wunsch: 'verriegelt' (die Integration) und Zeilen ohne offene Ladung zaehlen nicht; verweigert zaehlt (der Wunsch gilt "
      "auch ohne Annahme, wie Start/Pause im Zustand)",
      B.letzter_wunsch([zeile("aus", 7401, "verriegelt"), zeile("aus", 0), zeile("ein", None), zeile("ein", 7401, "verweigert")])
      == (7401, True))
check("BX letzter_wunsch: ohne solche Zeile None", B.letzter_wunsch([]) is None and B.letzter_wunsch([zeile(None, 7401)]) is None)

for vorher, status, laden, wort, quelle in (
        ((7401, False), "SuspendedEV", False, "Bereit", "Stellbuch"),  # der Fall vom 08.12.: Pause, das Auto schlaeft
        ((7401, True), "SuspendedEV", True, "Fahrzeug pausiert", "Stellbuch"),  # Start, das Auto hoert selbst auf
        ((7400, False), "SuspendedEV", True, "Fahrzeug pausiert", "Box"),  # Pause einer anderen Ladung: FOXcores Regel
        (None, "SuspendedEV", True, "Fahrzeug pausiert", "Box"),  # nichts im Stellbuch: FOXcores Regel
        ((7401, True), "SuspendedEVSE", False, "Bereit", "Box"),  # nur bei SuspendedEV
        ((7401, False), "Charging", True, "Laedt", "Box")):
    b = Box(status=status, transaktion="7401", freigabe="off", vorher=vorher)
    erg = b.takt()
    check("BX Neustart bei %s, im Stellbuch %s: Start/Pause=%s (%s), Wort '%s', kein Befehl an die Box, Grenze nicht nachgezogen"
          % (status, vorher, laden, quelle, wort),
          b.z.laden is laden and b.z.wort == wort and b.z.erste_lesung == quelle and kurz(erg.aufrufe) == [("freigabe", "an")]
          and belegt(erg.belege) == [("nachzug", "keiner", "verweigert")] and b.z.vorher is None,
          f"{b.z.laden} {b.z.wort} {b.z.erste_lesung} {kurz(erg.aufrufe)} {belegt(erg.belege)} {b.z.vorher}")

b = Box(status="SuspendedEV", transaktion="7401", freigabe="off", vorher=(7401, False))
b.takt()
erg = b.bedienen("laden", True)
check("BX nach dem Neustart in die Pause: der Ladeplan startet (Start von Hand), die Grenze geht in diese Ladung",
      b.z.laden is True and b.z.anlauf is False and kurz(erg.aufrufe)[-1] == ("profil", 7401, 4140), str(kurz(erg.aufrufe)))
check("BX ... und die Spur sagt, woher die erste Lesung kam",
      any("Start/Pause aus dem Stellbuch: Pause" in s for s in b.spur), str(b.spur))

b = Box(status="SuspendedEV", transaktion="unavailable", freigabe="off", vorher=(7401, False))
b.takt()
erste_offen = b.z.hergeleitet is False and b.z.vorher == (7401, False)
b.bedienen("laden", True)
b.welt["transaktion"] = "7401"
b.takt()
check("BX Neustart, erste Lesung erst nach einem Handgriff (Transaktion vorher unlesbar): das Stellbuch vom Start ist ueberholt, es gilt "
      "FOXcores Regel, der Handgriff bleibt",
      erste_offen and b.z.laden is True and b.z.erste_lesung == "Box" and b.z.vorher is None, f"{erste_offen} {b.z}")
z = B.schritt(B.Zustand(vorher=(7401, False)), B.Quellen(jetzt=T0, namen=NAMEN), B.Ereignis("start", wert="k")).zustand
check("BX der Start behaelt den letzten Befehl fuer die erste Lesung", z.vorher == (7401, False) and z.anlauf is True and z.kennung == "k")

# Nachzug: genau einmal je Ladung
b = Box(status="Preparing", freigabe="on")
b.z = replace(b.z, anlauf=False, laden=True)
b.takt()
erg = b.wechsel("transaktion", "1")
check("BX Nachzug: springt die Transaktion 0 -> 1, geht der gemerkte Sollwert genau einmal hinaus, ohne RemoteStart",
      kurz(erg.aufrufe) == [("profil", 1, 4140)] and erg.belege[0].quelle == "nachzug"
      and erg.belege[0].grund.startswith("Nachzug zur Transaktion 1 (beim Start war noch keine offen)"), str(kurz(erg.aufrufe)))
check("BX Nachzug: derselbe Uebergang ein zweites Mal gesehen -> kein zweiter", b.wechsel("transaktion", "1").aufrufe == ()
      and b.takt().aufrufe == ())
b.wechsel("transaktion", "0")
b.takt()
check("BX Nachzug: Transaktion zu (der Takt sieht die 0) und mit derselben Nummer neu -> zweiter Nachzug", kurz(b.wechsel("transaktion", "1").aufrufe) == [
    ("profil", 1, 4140)])
check("BX Nachzug: eine andere Nummer ohne 0 dazwischen ist auch eine neue Ladung", kurz(b.wechsel("transaktion", "2").aufrufe) == [
    ("profil", 2, 4140)])
b.wechsel("transaktion", "unavailable")
b.takt()
check("BX Nachzug: 2 -> unavailable -> 2 ist keine neue Ladung (unlesbar ist nicht 0)", b.wechsel("transaktion", "2").aufrufe == ()
      and b.takt().aufrufe == ())
check("BX transaktion_lesen: 0 und unlesbar sind zwei Antworten", B.transaktion_lesen("0") == 0 and B.transaktion_lesen("unavailable") is None
      and B.transaktion_lesen(None) is None and B.transaktion_lesen("7.0") == 7 and B.transaktion_lesen("abc") is None)
b = Box(status="Preparing", freigabe="on")
b.z = replace(b.z, anlauf=False, laden=False)
b.takt()
erg = b.wechsel("transaktion", "3")
check("BX Nachzug bei Pause: 0 W bis zum Start", kurz(erg.aufrufe) == [("profil", 3, 0)]
      and erg.belege[0].grund.startswith("Nachzug zur Transaktion 3: 0 W bis zum Start"))

# Nachzug verweigert: Lesesperre, Not-Aus, ohne Freigabe, Freigabe unlesbar, ohne Sollwert
b = Box(status="Charging", freigabe="on")
b.takt()
erg = b.wechsel("transaktion", "11")
check("BX Nachzug: steht die Lesesperre, kein Nachzug, ein Beleg (anlaufsperre) - und sie bleibt stehen",
      erg.aufrufe == () and "(anlaufsperre)" in erg.belege[0].grund and b.z.anlauf is True)
erg = b.takt()
check("BX Nachzug verweigert: dieselbe Lage wird einmal gebucht, nicht in jedem Takt (Daempfer)", erg.belege == ())
erg = b.bedienen("leistung", 4200)
erg2 = b.takt()
check("BX Nachzug: nach einem Handeingriff (Sollwert, bei Pause nur gemerkt) kommt er im naechsten Takt, bei Pause mit 0 W",
      erg.aufrufe == () and b.z.anlauf is False and kurz(erg2.aufrufe) == [("profil", 11, 0)], f"{kurz(erg.aufrufe)} {kurz(erg2.aufrufe)}")
for wie, kw, verdikt in (("Not-Aus", {"notaus": True}, "notaus"), ("ohne Freigabe", {"freigabe": "off"}, "keine_freigabe"),
                         ("Freigabe unlesbar", {"freigabe": None}, "freigabe_unlesbar"), ("ohne lieferbaren Sollwert", {"soll": 0.0}, "kein_sollwert")):
    args = {"freigabe": "on"}
    args.update(kw)
    b = Box(status="Charging", **args)
    b.z = replace(b.z, anlauf=False, laden=True)
    b.takt()
    erg = b.wechsel("transaktion", "12")
    check("BX Nachzug %s: nichts gestellt, Beleg nennt den Grund (%s)" % (wie, verdikt),
          erg.aufrufe == () and len(erg.belege) == 1 and "(%s)" % verdikt in erg.belege[0].grund, f"{erg.aufrufe} {erg.belege}")
b = Box(status="Charging", freigabe=None)
b.z = replace(b.z, anlauf=False, laden=True)
b.takt()
b.wechsel("transaktion", "14")
b.welt["freigabe"] = "on"
erg = b.takt()
check("BX Nachzug: kehrt der Freigabe-Helfer zurueck, kommt der Nachzug (25.09-R13)", kurz(erg.aufrufe) == [("profil", 14, 4140)],
      str(kurz(erg.aufrufe)))
b = Box(status="Charging", freigabe="on", notaus=True)
b.z = replace(b.z, anlauf=False, laden=True)
b.takt()
b.wechsel("transaktion", "15")
b.bedienen("notaus", False)
erg = b.takt()
erg2 = b.takt()
check("BX Nachzug: wird der Not-Aus bei laufender Ladung aufgehoben, kommt der Nachzug nach - genau einmal (25.09-R4)",
      kurz(erg.aufrufe) == [("profil", 15, 4140)] and erg2.aufrufe == (), f"{kurz(erg.aufrufe)} {kurz(erg2.aufrufe)}")
b = Box(status="Charging", transaktion="unavailable", freigabe="on")
b.takt()
b.welt["transaktion"] = "21"
erg = b.takt()
check("BX Nachzug: war die erste Lesung unlesbar, ist die erste Zahl immer noch die erste Lesung (25.09-N18)",
      erg.aufrufe == () and b.z.nachzug_tx == 21, str(kurz(erg.aufrufe)))
check("BX ... und sie steht als 'erste_lesung' im Stellbuch", any("(erste_lesung)" in (x.grund or "") for x in erg.belege))

# Der Nachzug schaltet die Phase nicht (25.09-R2); ein Bedienvorgang fuehrt sie nach
b = Box(status="Preparing", freigabe="on", phase="onePhase", soll=6187)
b.z = replace(b.z, anlauf=False, laden=True)
b.takt()
erg = b.wechsel("transaktion", "7")
check("BX Nachzug: keine Phase, auch wenn die Lage abweicht (6187 W bei einphasig); die Grenze geht hinein",
      kurz(erg.aufrufe) == [("profil", 7, 5520)], str(kurz(erg.aufrufe)))
erg = b.bedienen("leistung", 6187)
check("BX Bedienvorgang: der Handwert legt die Phase fest (ab 4140 W dreiphasig), dann die Grenze",
      kurz(erg.aufrufe) == [("phase", "threePhase"), ("profil", 7, 5520)], str(kurz(erg.aufrufe)))

# Wiederverwendete Nummer (25.09-S1)
b = Box(status="Charging", freigabe="on")
b.z = replace(b.z, anlauf=False, laden=True)
b.takt()
b.wechsel("transaktion", "5")
check("BX Grenze gebucht fuer Ladung 5", b.z.grenze_tx == 5)
b.wechsel("transaktion", "unavailable")
b.takt()
check("BX innerhalb derselben Ladung bleibt die Grenze gebucht, auch ueber eine unlesbare Lesung", b.z.grenze_tx == 5)
b.wechsel("transaktion", "0")
b.takt()
check("BX eine geschlossene Ladung verwirft die Grenze: eine wiederverwendete Nummer erbt sie nicht", b.z.grenze_tx is None)

# Pausewache (05.11.)
b = Box()
b.takt()
b.wechsel("status", "Preparing")
b.wechsel("transaktion", "7401")
n = len(b.aufrufe)
erg = b.wechsel("status", "Charging")
check("BX Pausewache (A): Charging bei Pause plant genau eine Nachschau nach 10 s, sofort kein Befehl",
      erg.aufrufe == () and b.z.pausewache_bis == b.t + 10.0, f"{erg.aufrufe} {b.z.pausewache_bis} {b.t}")
b.nach(11)
check("BX Pausewache (B): laedt die Box noch, geht 0 W erneut hinaus (TxProfile, kein RemoteStop), belegt mit dem Anlass",
      kurz(b.aufrufe[n:]) == [("profil", 7401, 0)] and b.belege[-1].grund.startswith("Pausewache: die Box laedt trotz Pause, 0 W erneut (Versuch 1 von 3)"),
      str(kurz(b.aufrufe[n:])))
b.wechsel("status", "SuspendedEVSE")
n = len(b.aufrufe)
b.nach(11)
check("BX Pausewache (C): pausiert die Box, bleibt es bei der einen Wiederholung", b.aufrufe[n:] == [] and b.z.pausewache_bis is None)
b.wechsel("status", "Charging")
b.bedienen("laden", True)
n = len(b.aufrufe)
b.nach(11)
check("BX Pausewache (E): Start nach der Planung - die Nachschau schickt keine 0 W hinterher", b.aufrufe[n:] == [])
b.bedienen("laden", False)
b.wechsel("status", "SuspendedEV")
n = len(b.aufrufe)
b.wechsel("status", "Charging")
b.nach(60)
check("BX Pausewache (G): lehnt die Box immer ab, gehen genau drei Wiederholungen je Ladung hinaus, danach keine",
      kurz(b.aufrufe[n:]).count(("profil", 7401, 0)) == 2 and b.z.pausewache_zahl == 3, f"{kurz(b.aufrufe[n:])} {b.z.pausewache_zahl}")
b.wechsel("status", "Charging")
check("BX Pausewache: Charging -> Charging plant nichts neu", b.z.pausewache_bis is None)
b.wechsel("status", "SuspendedEV")
b.wechsel("status", "Charging")
b.wechsel("status", "Available")
check("BX Pausewache (I): Abstecken sagt die ausstehende Nachschau ab", b.z.pausewache_bis is None)
b.wechsel("transaktion", "0")
n = len(b.aufrufe)
b.wechsel("status", "Charging")
check("BX Pausewache (L): Available -> Charging gibt frei (Einstecken) und plant die Nachschau",
      kurz(b.aufrufe[n:]) == [("freigabe", "an"), ("laden_schalter", "an")] and b.z.pausewache_bis is not None, str(kurz(b.aufrufe[n:])))
b.wechsel("transaktion", "7402")
b.nach(11)
check("BX Pausewache (H): eine neue Ladung zaehlt von vorn", b.z.pausewache_tx == 7402 and b.z.pausewache_zahl == 1)
b = Box(status="SuspendedEVSE", transaktion="31", freigabe="on")
b.takt()
n = len(b.aufrufe)
b.wechsel("status", "Charging")
b.nach(12)
check("BX Pausewache (J): nach dem Neustart stellt die Nachschau nichts und schreibt keinen Beleg",
      b.aufrufe[n:] == [] and "anlaufsperre" in b.spur[-1])
b.bedienen("laden", True)
b.wechsel("status", "SuspendedEV")
b.wechsel("status", "Charging")
check("BX Pausewache (F): Charging bei Start ist der gewollte Fall - keine Nachschau", b.z.pausewache_bis is None)

# Ladung beenden (30.10.)
b = Box()
erg = b.bedienen("beenden")
check("BX Beenden ohne offene Ladung: kein Befehl, Beleg 'nichts zu beenden'", erg.aufrufe == ()
      and erg.belege[0].grund == "Ladung beenden: keine Ladung offen - nichts zu beenden")
b.welt.update(status="SuspendedEVSE", transaktion="41")
b.bedienen("notaus", True)
erg = b.bedienen("beenden")
check("BX Beenden bei offener Ladung, auch bei Not-Aus: genau ein RemoteStop, kein TxProfile, Wunsch aus",
      kurz(erg.aufrufe) == [("laden_schalter", "aus")] and b.z.laden is False and erg.belege[0].wunsch_laden == "aus")
b = Box(status="SuspendedEVSE", transaktion="41")
b.takt()
b.bedienen("beenden")
check("BX Beenden nach dem Neustart ist ein Handgriff: die Lesesperre faellt", b.z.anlauf is False)
b.welt["laden_schalter"] = "unavailable"
erg = b.bedienen("beenden")
check("BX Beenden mit unavailable Ladeschalter: gerufen, aber 'ohne_gegenstand' gebucht", kurz(erg.aufrufe) == [("laden_schalter", "aus")]
      and erg.belege[0].ergebnis == "ohne_gegenstand")
b.welt["laden_schalter"] = None
erg = b.bedienen("beenden")
check("BX Beenden ohne Ladeschalter: nicht gerufen, 'fehlgeschlagen' (24.09-N3)", erg.aufrufe == () and erg.belege[0].ergebnis == "fehlgeschlagen")

# Start ohne Auto, Leistung bei Pause, Pause ohne Ladung, unter 1380 W
b = Box()
b.takt()
b.z = replace(b.z, anlauf=False)
erg = b.bedienen("laden", True)
check("BX Start ohne Auto: verweigert ('kein Auto angesteckt'), kein Befehl, der Wunsch faellt auf Pause (29.10.)",
      erg.aufrufe == () and "kein Auto angesteckt" in erg.belege[0].grund and b.z.laden is False)
erg = b.bedienen("laden", False)
check("BX Pause ohne Ladung: kein Befehl, 'ohne_gegenstand'", erg.aufrufe == () and erg.belege[0].ergebnis == "ohne_gegenstand")
erg = b.bedienen("leistung", 2000)
check("BX Leistung bei Pause: nur gemerkt, geht erst mit dem Start an die Box", erg.aufrufe == () and b.z.sollwert_w == 2000.0
      and erg.belege[0].grund.startswith("gemerkt - Start/Pause steht auf Pause"))
b.welt["status"] = "Preparing"
erg = b.bedienen("laden", True)
check("BX Start mit Auto, Ladung noch nicht offen: Phase nach dem Handwert, RemoteStart; der Wunsch bleibt an; Grenze folgt (Nachzug)",
      kurz(erg.aufrufe) == [("phase", "onePhase"), ("laden_schalter", "an")] and b.z.laden is True
      and erg.belege[-1].ergebnis == "keine_transaktion", str(kurz(erg.aufrufe)))
b.welt.update(transaktion="101", status="SuspendedEVSE")
b.takt()
erg = b.bedienen("leistung", 1000)
check("BX unter der kleinsten Stufe (1000 W): Pause statt Drosseln, 0 W in die Ladung", kurz(erg.aufrufe) == [("profil", 101, 0)],
      str(kurz(erg.aufrufe)))
b.takt()
check("BX der Takt hebt einen Sollwert unter 1380 W auf 1380 W an", b.z.sollwert_w == 1380.0)
b.bedienen("leistung", 4321.06)
check("BX der Sollwert wird auf 0,1 W gemerkt, wie FOXcore ihn speichert (4321,06 -> 4321,1)", b.z.sollwert_w == 4321.1, str(b.z.sollwert_w))

# Phase
check("BX Phase von Hand (29.10.): bis 3680 W einphasig, ab 4140 W dreiphasig; nichts, wenn die Lage stimmt oder nichts lieferbar ist",
      [B.phase_fuer_handwert(w, a) for w, a in ((3680, "threePhase"), (4140, "onePhase"), (3680, "onePhase"), (11000, "threePhase"),
                                                 (1000, "threePhase"), (3900, None), (4139.9, "automatic"))]
      == ["onePhase", "threePhase", None, None, None, "onePhase", "onePhase"])
check("BX Phase automatisch: 500 W Puffer um 3680 W (3180/4180)",
      [B.phase_fuer_leistung(w, a) for w, a in ((4180, "onePhase"), (4181, "onePhase"), (3180, "threePhase"), (3179, "threePhase"),
                                                 (3179, None), (5000, None), ("x", None))]
      == [None, "threePhase", None, "onePhase", "onePhase", None, None])
b = Box(status="Charging", transaktion="71", freigabe="on", phase="onePhase")
b.z = replace(b.z, anlauf=False, laden=True)
b.takt()
erg = b.bedienen("leistung", 6900, ausgaenge=("nein",))
check("BX Phase abgelehnt: nicht als erfolgt gebucht, Beleg 'fehlgeschlagen', der Stellbefehl geht trotzdem hinaus (24.09. P4)",
      kurz(erg.aufrufe) == [("phase", "threePhase"), ("profil", 71, 6900)]
      and [(x.weg, x.ergebnis) for x in erg.belege] == [("rest", "fehlgeschlagen"), ("ocpp", "abgesetzt")] and b.z.phase_wunsch is None,
      f"{kurz(erg.aufrufe)} {belegt(erg.belege)}")
erg = b.bedienen("phase", "onePhase", ausgaenge=("nein",))
check("BX Phasenwahl von Hand: auch ihr Misserfolg ist belegt", erg.belege[0].ergebnis == "fehlgeschlagen"
      and erg.belege[0].grund == "Box hat die Umschaltung nicht angenommen - auch der Wiederholversuch nicht")

# Einheit und Dienst (25.09.)
b = Box(status="Charging", transaktion="81", freigabe="on")
b.takt()
b.z = replace(b.z, anlauf=False, laden=True)
b.welt["dienst_da"] = False
erg = b.bedienen("leistung", 4140)
check("BX ohne den Dienst ocpp.set_charge_rate: nichts gerufen, 'verweigert', Weg 'keiner'", kurz(erg.aufrufe) == []
      and (erg.belege[-1].weg, erg.belege[-1].ergebnis) == ("keiner", "verweigert"), str(kurz(erg.aufrufe)))
b.welt.update(dienst_da=True, einheit="Current")
erg = b.bedienen("leistung", 4140)
check("BX meldet die Box Ampere, geht die Watt-Grenze nicht hinaus (ocpp rechnete still um, 25.09.)", kurz(erg.aufrufe) == []
      and "die Box nimmt Watt aber nicht an (Einheit: Ampere laut box (Antwort von %s))" % STEMPEL in erg.belege[-1].grund)
b.welt.update(einheit=None)
erg = b.bedienen("leistung", 4140)
check("BX ohne Antwort der Box gilt die Vorgabe Power - mit ihrer Herkunft", kurz(erg.aufrufe) == [("profil", 81, 4140)]
      and "Einheit: Watt laut voreinstellung - die Box wurde in diesem Moment nicht gefragt" in erg.belege[-1].grund)
b.welt.update(einheit="Power", merkmale="Core,FirmwareManagement")
erg = b.bedienen("leistung", 4140)
check("BX ohne SMART: abgesetzt, mit dem Hinweis, dass die Box das Profil vermutlich ablehnt",
      "ACHTUNG: %s_features meldet 'Core,FirmwareManagement', kein SMART" % NAMEN.praefix in erg.belege[-1].grund)
check("BX Einheit: Power heisst Watt, alles Unerkannte heisst Ampere", B.nimmt_watt("Power") and B.nimmt_watt("Current,Power")
      and B.nimmt_watt("watt;A") and not B.nimmt_watt("Current") and not B.nimmt_watt("") and not B.nimmt_watt(None) and not B.nimmt_watt("xyz"))

# Profil, Raster, Statuswort
check("BX TxProfile: Kennung 3001, Stufe 1, Relative, Watt, Transaktion und Grenze als ganze Zahl (nie dauerhaft: EEPROM)",
      B.tx_profil(7401, 4140) == {"chargingProfileId": 3001, "stackLevel": 1, "chargingProfilePurpose": "TxProfile",
                                   "chargingProfileKind": "Relative", "transactionId": 7401,
                                   "chargingSchedule": {"chargingRateUnit": "W", "chargingSchedulePeriod": [{"startPeriod": 0, "limit": 4140}]}})


def raster_foxcore(w):
    """FOXcores deliverable_charge_power_w (ha_foxwallbox.py, Stand 01.12.2026), zum Vergleich mit kern/wallbox.py."""
    cap = min(float(w), 11000.0)
    if cap >= 11000.0:
        return 11000.0
    if cap >= 4140.0:
        return 4140.0 + (min(16, 6 + int((cap - 4140.0) / 690.0)) - 6) * 690.0
    if cap >= 1380.0:
        s = 1380.0 + (min(16, 6 + int((cap - 1380.0) / 230.0)) - 6) * 230.0
        return s if s >= 1380 else 0.0
    return 0.0


check("BX Raster: kern/wallbox.py rechnet auf dem 0,1-W-Raster (so speichert FOXcore den Sollwert) wie FOXcore",
      all(WB.lieferbar_w(i / 10.0) == raster_foxcore(i / 10.0) for i in range(-100, 120001)))
check("BX Raster (29.10.): 1400 -> 1380, 1379 und 1310 -> 0, 4200 -> 4140, 3900 -> 3680, 10999 -> 10350",
      [WB.lieferbar_w(w) for w in (1400, 1379, 1310, 4200, 3900, 10999, 11000, 12000)] == [1380, 0, 0, 4140, 3680, 10350, 11000, 11000])
woerter = [("available", dict(tx_offen=False, laden=False, schon_geladen=False, notaus=False), "Frei"),
           ("preparing", dict(tx_offen=False, laden=False, schon_geladen=False, notaus=False), "Angesteckt"),
           ("suspendedevse", dict(tx_offen=True, laden=False, schon_geladen=False, notaus=False), "Bereit"),
           ("suspendedevse", dict(tx_offen=True, laden=True, schon_geladen=False, notaus=False), "Startet"),
           ("charging", dict(tx_offen=True, laden=True, schon_geladen=True, notaus=False), "Laedt"),
           ("suspendedevse", dict(tx_offen=True, laden=False, schon_geladen=True, notaus=False), "Pausiert"),
           ("suspendedev", dict(tx_offen=True, laden=True, schon_geladen=True, notaus=False), "Fahrzeug pausiert"),
           ("finishing", dict(tx_offen=True, laden=False, schon_geladen=True, notaus=False), "Beendet"),
           ("faulted", dict(tx_offen=False, laden=False, schon_geladen=False, notaus=False), "Stoerung"),
           ("unavailable", dict(tx_offen=False, laden=False, schon_geladen=False, notaus=False), "Nicht verfuegbar"),
           ("charging", dict(tx_offen=True, laden=True, schon_geladen=True, notaus=True), "Not-Aus")]
check("BX Statuswort wie FOXcore (29.10.): die elf Lagen", [B.status_wort(n, n, **kw) for n, kw, _ in woerter] == [w for _, _, w in woerter],
      str([B.status_wort(n, n, **kw) for n, kw, _ in woerter]))
check("BX Statuswort: ein unbekannter Rohstatus wird durchgereicht, leer heisst Unbekannt",
      B.status_wort("reserved", "Reserved", tx_offen=False, laden=False, schon_geladen=False, notaus=False) == "Reserved"
      and B.status_wort("", "", tx_offen=False, laden=False, schon_geladen=False, notaus=False) == "Unbekannt")
check("BX Nachzug-Pruefung: die Reihenfolge nennt die haerteste Sperre (Not-Aus vor Lesesperre vor dem Wunsch)",
      B.nachzug_pruefung(tx_jetzt=5, schon_gelesen=True, nachgezogen_tx=None, freigabe=False, lieferbar=0, anlauf=True, notaus=True, laden=True)
      == "notaus"
      and B.nachzug_pruefung(tx_jetzt=5, schon_gelesen=True, nachgezogen_tx=None, freigabe=False, lieferbar=0, anlauf=True, notaus=False,
                             laden=True) == "anlaufsperre"
      and B.nachzug_pruefung(tx_jetzt=5, schon_gelesen=True, nachgezogen_tx=None, freigabe=None, lieferbar=0, anlauf=False, notaus=False,
                             laden=False) == "nachziehen")

# Ausgaenge der Aufrufe: durchrechnen
b = Box(status="Preparing", freigabe="on", phase="threePhase")
b.z = replace(b.z, anlauf=False)
gesehen = []


def ausfuehren(a):
    gesehen.append(a.ziel)
    return {"phase": "nein", "laden_schalter": "zeitablauf"}.get(a.ziel, "ok")


erg = B.durchrechnen(b.z, b.q(), B.Ereignis("laden", wert=True, von="hand"), ausfuehren)
check("BX durchrechnen: jeder Aufruf wird genau einmal ausgefuehrt, in der Reihenfolge des Kerns", gesehen == ["phase", "laden_schalter"])
check("BX durchrechnen: die Belege tragen die wahren Ausgaenge (Phase abgelehnt, Zeitablauf am RemoteStart)",
      [(x.weg, x.ergebnis) for x in erg.belege] == [("rest", "fehlgeschlagen"), ("ocpp", "fehlgeschlagen"), ("keiner", "keine_transaktion")]
      and erg.belege[1].grund.startswith("RemoteStart auf switch.probe_charger_charge_control: Zeitablauf nach 15 s"), str(belegt(erg.belege)))
check("BX durchrechnen = ein Schritt mit denselben Ausgaengen", erg == B.schritt(b.z, b.q(), B.Ereignis("laden", wert=True, von="hand",
                                                                                                         ausgaenge=("nein", "zeitablauf"))))
check("BX reine Rechnung: gleiche Eingabe, gleiches Ergebnis", B.schritt(b.z, b.q(), B.Ereignis("takt")) == B.schritt(b.z, b.q(), B.Ereignis("takt")))
check("BX Start einer neuen Instanz: die Einstellungen bleiben, alles andere beginnt von vorn, nur lesen",
      B.schritt(replace(B.Zustand(sollwert_w=6210.0, notaus=True), laden=True, anlauf=False, nachzug_tx=5),
                B.Quellen(jetzt=T0), B.Ereignis("start", wert="x")).zustand
      == B.Zustand(sollwert_w=6210.0, notaus=True, anlauf=True, anlauf_seit=T0, kennung="x"))

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
