"""Pruefungen fuer die Geraete (Baustein 5a, FOXplugs nach FOXhome: kern/geraete.py, kern/geraete_sonne.py, kern/geraete_uhr.py,
geraete_ablage.py, geraete_dienste.py). Ohne HA, ohne FOXcore.

Teil A: die Faelle der Gegenprobe (werkzeuge/geraete_gegenprobe.py, 02.12.2026). Dort lief FOXcores eigener Code (ha_foxplugs.py,
solar_window.py, foxplugs_store.py und die sieben Dienste aus __init__.py, Commit 6fb9aec) neben FOXhomes Port an derselben Welt:
Szenen aus FOXcores Pruefungen, die Fixturen mit echten Recorder-Lesungen und zufaellige Laeufe. Gespeichert sind FOXcores Antworten;
FOXhome muss Schritt fuer Schritt dieselben Aufrufe, Ereignisse und Antworten liefern und dasselbe Log, dieselben Takte (Attribute
von sensor.foxplugs_status), dieselbe Ablage, dieselben Optionen und Zustaende (diese als Pruefsumme). So bleibt die Pruefung
gueltig, wenn FOXcore einmal abgeschaltet ist. Die Faelle laufen parallel (ein Prozess je Kern): jeder Takt oeffnet die Ablage wie
in FOXcore mehrmals, ein Schritt kostet 20 bis 80 ms.

Teil B: die Uhr (kern/geraete_uhr.py) gegen HAs Antworten (homeassistant/util/dt.py 2026.10.4 mit ciso8601 2.3.3, Europe/Berlin;
werkzeuge/geraete_uhr_probe.py).

Teil C: Regeln und Bauform einzeln, mit Muster26s Worten (docs/regelwerk.md, M01-M25) und FOXcores Bezeichnungen.

Teil D: Stufe 3e der Gliederung - die drei Klassen als eine Tabelle, je Geraet ueberschreibbar (Plan 4a, F5): Tabelle und Rollen,
die Pruefung, das Durchreichen bis in den Takt (Durchstich je Wert ueber die Anlage), der Dienst foxdev_voreinstellungen.

Namen beginnen mit "GE" (Geraete). Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_geraete.py
Umgebung FOXHOME_GERAETE_SCHNELL=1: Teil A je Fall nur bis zur ersten Abweichung und ohne die Abdeckung (fuer
werkzeuge/geraete_mutationen.py).
"""

from __future__ import annotations

import ast
import gzip
import json
import os
import shutil
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _geraete_lauf as L  # noqa: E402
import _pfad  # noqa: E402

K, U, A, D = L.K, L.U, L.A, L.D
BERLIN = ZoneInfo("Europe/Berlin")
UTC = timezone.utc
SCHNELL = os.environ.get("FOXHOME_GERAETE_SCHNELL") == "1"
ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


def _pruefen(fall, besitzer=None):
    return L.fall_pruefen(fall, bis_zum_ersten=SCHNELL, besitzer=besitzer)


def teil_a():
    daten = L.faelle_laden(os.path.join(HIER, "geraete_faelle", "gegenprobe_2026-12-11.json.gz"))  # seit Stufe 6b mit neuer Schreibhilfe
    faelle = daten["faelle"]
    # Stufe 3a: FOXhomes eigener Stand (werkzeuge/geraete_neuaufnahme.py), ohne Projektion gleich FOXcores Antworten. Stufe 3b:
    # mit Projektion gleich 3a, neu nur die drei Faelle mit fremden Klassen (gleichwertig mit nicht eingetragenen Geraeten).
    check("GE Gegenprobe: die Fixtur ist FOXhomes Neuaufnahme, ohne Projektion gleich FOXcores Antworten (Commit, HAs echte Uhr); "
          "seit 3b neu nur die drei Faelle mit fremden Klassen",
          all(x in daten.get("quelle", "") for x in ("geraete_neuaufnahme.py", "ohne Projektion gleich", "6fb9aec", "ciso8601",
                                                     "mit Projektion gleich der vorigen Datei (20512 Schritte; neu: "
                                                     "szene_profile_pumpe_lader, zufall_8, zufall_9)")),
          daten.get("quelle", ""))
    check("GE Gegenprobe: die Programmliste der Faelle hat die 31 Zeilen des Stamms vom 02.12.2026; seit 3c steht er nirgends sonst",
          len(L.PROGRAMMSTAMM) == 31 and len({(z["device_key"], z["programm_id"]) for z in L.PROGRAMMSTAMM}) == 31
          and not any(hasattr(K, n) for n in ("FOXPLUGS_PROGRAMMSTAMM", "programmliste_erstbefuellung"))
          and not hasattr(A.FoxcoreFoxplugsStore, "programmliste_sicherstellen") and not hasattr(A, "_programmliste_befuellen"))
    _takt = {"foxplugs": {"settings": {"x": 1}, "summary": {"devices": [
        {"device_key": "s", "charger_mode": "solar_only", "pump_runs_per_day": 1, "lage": {"bedienart": "programmgebunden", "stufe": "bereit"}}]}}}
    check("GE Gegenprobe: die Projektion nimmt Pumpe, Ladegeraet und Bedienart aus Takt, Antwort und Ablage, sonst nichts",
          L.PROJEKTION and L.projektion_takt(_takt) == {"foxplugs": {"settings": {"x": 1}, "summary": {"devices": [
              {"device_key": "s", "lage": {"stufe": "bereit"}}]}}}
          and L.projektion_lage({"bedienart": "dauerlaeufer", "stufe": "aus"}) == {"stufe": "aus"}
          and L.projektion_ablage({"foxplugs_device_state": {"spalten": ["device_key", "pump_runs_reset_date", "state"],
                                                             "zeilen": [["s", "2026-12-10", "idle"]]}, "foxplugs_meta": {"spalten": ["a"], "zeilen": [[1]]}})
          == {"foxplugs_device_state": {"spalten": ["device_key", "state"], "zeilen": [["s", "idle"]]},
              "foxplugs_meta": {"spalten": ["a"], "zeilen": [[1]]}})
    check("GE Gegenprobe: die zwei Sensoren der Welt (bis Stufe 3f die internen Entitaeten) sind dieselben wie im Pruefgeruest",
          daten.get("ids") == L.IDS)
    if SCHNELL and FEHLER:
        return  # Mutationsprobe: Teil B oder C ist schon gefallen, das reicht als Fund
    arbeiter = max(1, min(8, os.cpu_count() or 1))
    # die langen zuerst (gleichmaessig verteilt); in der Mutationsprobe die kurzen zuerst und Schluss beim ersten Fund
    faelle_sortiert = sorted(faelle, key=lambda f: len(f["schritte"]) * (1 if SCHNELL else -1))
    ergebnisse = {}
    if arbeiter > 1:
        pool = ProcessPoolExecutor(max_workers=arbeiter)
        auftraege = [pool.submit(_pruefen, f, os.getpid()) for f in faelle_sortiert]
        for auftrag in as_completed(auftraege):
            e = auftrag.result()
            ergebnisse[e["name"]] = e
            if SCHNELL and e["erste"] is not None:
                for prozess in list(getattr(pool, "_processes", {}).values()):
                    prozess.terminate()
                break
        pool.shutdown(wait=not SCHNELL, cancel_futures=True)
    else:
        for f in faelle_sortiert:
            e = _pruefen(f)
            ergebnisse[e["name"]] = e
            if SCHNELL and e["erste"] is not None:
                break
    zufall_gleich = zufall_soll = 0
    erste = ""
    for fall in faelle:
        if fall["name"] not in ergebnisse:
            continue  # nur in der Mutationsprobe: nach dem ersten Fund nicht mehr gefahren
        e = ergebnisse[fall["name"]]
        ok = e["gleich"] == e["soll_schritte"] and e["erste"] is None
        if fall["name"].startswith("zufall_"):
            zufall_gleich += e["gleich"]
            zufall_soll += e["soll_schritte"]
            erste = erste or (e["erste"] and "%s %s" % (fall["name"], e["erste"])) or ""
        else:
            check("GE Gegenprobe %s: %d Schritte wie FOXcore" % (fall["name"], e["soll_schritte"]), ok and e["soll_schritte"] > 0,
                  "%d von %d; %s" % (e["gleich"], e["soll_schritte"], e["erste"]))
    zufall = [f for f in faelle if f["name"].startswith("zufall_")]
    if SCHNELL:
        check("GE Gegenprobe Zufall (Mutationsprobe): jeder gefahrene Schritt wie FOXcore", zufall_gleich == zufall_soll,
              "%d von %d; %s" % (zufall_gleich, zufall_soll, erste))
        return
    check("GE Gegenprobe Zufall: %d Laeufe, jeder Schritt wie FOXcore (Aufrufe, Ereignisse, Log, Antworten, Takte, Ablage)" % len(zufall),
          zufall_gleich == zufall_soll > 2000, "%d von %d; %s" % (zufall_gleich, zufall_soll, erste))
    # Abdeckung: was die gespeicherten Faelle von FOXcore zeigen (FOXhome hat es oben Schritt fuer Schritt nachgemacht)
    z = Counter()
    for fall in faelle:
        for s in fall["schritte"]:
            z["art:" + s["art"]] += 1
            soll = s["soll"]
            for d, sv, dat in soll["aufrufe"]:
                z["aufruf:%s.%s" % (d, sv)] += 1
            for typ, dat in soll["ereignisse"]:
                z["ereignis:" + typ] += 1
                if typ == "foxcore_foxplugs_fertig":
                    z["fertig:dose_aus" if dat.get("dose_aus") else "fertig:dose_bleibt"] += 1
            if s["art"] == "dienst":
                a = soll["antwort"]
                z["dienst:%s:%s" % (s["dienst"], (a or {}).get("fehler", "ok") if isinstance(a, dict) else "ok")] += 1
            for f in soll["takt_fehler"]:
                z["taktfehler:" + f["fehler"]] += 1
            for a in s.get("ausgaenge") or ():
                z["ausgang:" + a] += 1
            for a in s.get("bus") or ():
                z["bus:" + a] += 1
    check("GE Gegenprobe deckt jede Art von Schritt ab", all(z["art:" + a] > 20 for a in ("takt", "dienst", "helfer", "neustart", "still")),
          str({k: v for k, v in z.items() if k.startswith("art:")}))
    # seit Stufe 3e ohne foxdev_voreinstellungen: den Dienst gibt es bei FOXcore nicht (die Faelle sind FOXcores), ihn prueft Teil D
    check("GE Gegenprobe deckt jeden Dienst von FOXcore angenommen und abgelehnt ab",
          all(z["dienst:%s:ok" % n] > 0 for n in set(D.DIENSTE) - {K.SERVICE_FOXDEV_VOREINSTELLUNGEN}) and all(z["dienst:%s:abgelehnt" % n] > 0 for n in (
              K.SERVICE_FOXPLUGS_BEFEHL, K.SERVICE_FOXPLUGS_PROGRAMM, K.SERVICE_RESET_FOXPLUGS_LEARNING, K.SERVICE_SET_FOXPLUGS_PROGRAM,
              K.SERVICE_SET_FOXPLUGS_SPERRE, K.SERVICE_SET_FOXPLUGS_DEVICE_OVERRIDE)) and z["dienst:%s:schema" % K.SERVICE_FOXPLUGS_BEFEHL] > 0,
          str({k: v for k, v in z.items() if k.startswith("dienst:")}))
    check("GE Gegenprobe deckt jeden Aufruf ab (Dose an, Dose aus, Benachrichtigung)", all(z["aufruf:" + a] > 5 for a in (
        "switch.turn_on", "switch.turn_off", "persistent_notification.create")), str({k: v for k, v in z.items() if k.startswith("aufruf:")}))
    check("GE Gegenprobe deckt jedes Ereignis ab (fertig, Ende erkannt, trocknen) und Fertig mit Dose aus",
          all(z["ereignis:" + e] > 0 for e in (K.EREIGNIS_FOXPLUGS_FERTIG, K.EREIGNIS_FOXPLUGS_ENDE_ERKANNT, K.EREIGNIS_FOXPLUGS_TROCKNEN))
          and z["fertig:dose_aus"] > 0, str({k: v for k, v in z.items() if k.startswith(("ereignis:", "fertig:"))}))
    check("GE Gegenprobe deckt jeden Ausgang der Aufrufe und des Busses ab", all(z["ausgang:" + a] > 5 for a in (
        "folgt", "bleibt", "unerreichbar", "fehler")) and z["bus:fehler"] > 0, str({k: v for k, v in z.items() if k.startswith(("ausgang", "bus"))}))
    check("GE Gegenprobe deckt einen Takt ab, der reisst (Plan-Prognose: der Koordinator behaelt die alten Daten)",
          z["taktfehler:NurAnzeigeQuelle"] > 0, str({k: v for k, v in z.items() if k.startswith("taktfehler")}))


def teil_b():
    daten = json.load(gzip.open(os.path.join(HIER, "geraete_faelle", "uhr_2026-12-02.json.gz"), "rt", encoding="utf-8"))
    gleich, falsch = L.uhr_vergleichen(daten, U)
    check("GE Uhr parse_datetime wie HA (ciso8601 und Rueckfall): %d Texte gleich" % gleich["parse_datetime"],
          not falsch["parse_datetime"] and gleich["parse_datetime"] > 10000, str(falsch["parse_datetime"][:3]))
    check("GE Uhr as_utc und as_local wie HA (auch Luecke und Doppelstunde der Zeitumstellung): %d gleich" % gleich["zeiten"],
          not falsch["zeiten"] and gleich["zeiten"] > 5000, str(falsch["zeiten"][:3]))
    check("GE Uhr utc_from_timestamp wie HA: %d gleich" % gleich["utc_from_timestamp"],
          not falsch["utc_from_timestamp"] and gleich["utc_from_timestamp"] > 1000, str(falsch["utc_from_timestamp"][:3]))
    check("GE Uhr: die Standardzone ist Europe/Berlin wie auf der Anlage", str(U.DEFAULT_TIME_ZONE) == "Europe/Berlin")
    check("GE Uhr: 24:00 ist Mitternacht des Folgetags (ciso8601), 23:59:60 wirft wie HA",
          U.parse_datetime("2026-11-20T24:00") == datetime(2026, 11, 21) and _wirft(lambda: U.parse_datetime("2026-11-20T23:59:60")))
    check("GE Uhr: ein naiver Wert ist Ortszeit (02:30 der Rueckstellnacht, erste Stunde, ist 00:30 UTC)",
          U.as_utc(datetime(2026, 10, 25, 2, 30)) == datetime(2026, 10, 25, 0, 30, tzinfo=UTC))


def _wirft(fn) -> bool:
    try:
        fn()
    except ValueError:
        return True
    return False


# --------------------------------------------------------------------------------------------------------------
# Teil C: Regeln und Bauform einzeln
# --------------------------------------------------------------------------------------------------------------
TR2, SP, WM1 = "switch.probe_0000_trockner_2", "switch.probe_kuche_spulmaschine", "switch.probe_0000_waschmaschine_1"


def geraet(key, name, profil, **mehr):
    return dict({"name": name, "switch_entity_id": key, "power_entity_id": key.replace("switch.", "sensor.") + "_w", "profile": profil}, **mehr)


GERAETE = [geraet(TR2, "Trockner 2", "dryer"), geraet(SP, "Spuelmaschine", "dishwasher"), geraet(WM1, "Waschmaschine 1", "washer")]
ORDNER = []  # Pruefordner von Teil C, am Ende geraeumt (Memory: Testlaeufe hinterlassen /tmp-Ordner)
ZEILE = {"state": "idle", "standby_baseline_w": 0.35, "learned_duration_minutes": 90.0, "learned_slots": 6,
         "cycles_logged_json": "[5400.0, 5300.0, 5500.0, 5600.0, 5200.0]"}


class Anlage:
    """Die FOXhome-Seite an einer kleinen Anlage mit drei kalibrierten Geraeten (Trockner, Spuelmaschine, Waschmaschine)."""

    def __init__(self, t, aktiv=True, sperre=(), programme=True, geraete=None):
        self.t = t
        geraete = GERAETE if geraete is None else geraete  # Stufe 3e: eine eigene Geraeteliste (mit Voreinstellungen)
        welt = {L.IDS["grid_export"]: ["0.0"]}
        for g in geraete:
            welt[g["switch_entity_id"]] = ["off"]
            welt[g["power_entity_id"]] = ["0.0"]
        self.fall = {"optionen": {"foxplugs": {"foxplugs_active": aktiv, "foxplugs_dry_run": False, "search_window_hours": 18.0,
                                               "foxplugs_devices": json.dumps(geraete)}},
                     "saat": [["zeile", g["switch_entity_id"], dict(ZEILE)] for g in geraete] + [["sperre", k, True] for k in sperre],
                     "welt": welt, "prognose": {"last_forecast": None}, "foxdure": {}, "schritte": []}
        ORDNER.append(tempfile.mkdtemp(prefix="geraete_regel_", dir=os.environ.get("TMPDIR")))
        self.seite = L.FhSeite(ORDNER[-1], self.fall)
        L.fall_fahren(self.seite, self.fall)
        if programme:  # Stufe 3c: die Programmliste steht von Anfang an in der Ablage, wie beim Betreiber; ohne sie ein neuer Haushalt
            L.programme_saeen(A.FoxcoreFoxplugsStore(self.seite.ablage_pfad()))

    def schritt(self, dt=20.0, **s):
        self.t += dt
        return self.seite.schritt(dict(s, t=self.t))

    def takt(self, dt=20.0, **s):
        return self.schritt(dt, art="takt", **s)

    def befehl(self, key, befehl, **daten):
        return self.schritt(2.0, art="dienst", dienst=K.SERVICE_FOXPLUGS_BEFEHL, daten=dict(daten, device_key=key, befehl=befehl))

    @staticmethod
    def geraete(a):
        return {g["device_key"]: g for g in ((a["takte"][-1]["foxplugs"]["summary"]["devices"]) if a["takte"] else [])}

    @staticmethod
    def zustand(a, key):
        """Der Zustand des Geraets im letzten Takt des Schritts; None, wenn es dort fehlt (dann faellt die Pruefung, statt abzubrechen)."""
        return (Anlage.geraete(a).get(key) or {}).get("state")


def teil_c():
    nacht = datetime(2026, 11, 20, 22, 0, tzinfo=BERLIN).timestamp()

    # M02: kuerzer als 10 min ist kein Lauf ("wenn der wert kleiner 10 ist verwerfen", 02.09.2026) - strikt kleiner
    check("GE M02 kuerzer als 10 min ist kein Lauf: 599,9 s verworfen, genau 600 s behalten",
          K.zyklus_zu_kurz(599.9) is True and K.zyklus_zu_kurz(600.0) is False and K.MIN_CREDITED_CYCLE_MINUTES == 10.0)

    # Laufbeginn: Grundlast + 25 W, mindestens 40 W (FOXcores CYCLE_START_MARGIN_W und CYCLE_START_MIN_ABSOLUTE_W)
    check("GE BAU Laufbeginn ab Grundlast + 25 W, mindestens 40 W: 1,55 W Grundlast -> 40 W, 20 W Grundlast -> 45 W",
          K._cycle_start_threshold_w(1.55) == 40.0 and K._cycle_start_threshold_w(20.0) == 45.0,
          "%s / %s" % (K._cycle_start_threshold_w(1.55), K._cycle_start_threshold_w(20.0)))

    # M17: "Sonne morgen" - der Zieltag ab 16 Uhr ist morgen ("16 Uhr passt", 26.09.2026)
    vor, ab = (datetime(2026, 11, 20, 15, 59, tzinfo=BERLIN).timestamp(), datetime(2026, 11, 20, 16, 0, tzinfo=BERLIN).timestamp())
    check("GE M17 Sonne morgen: um 15:59 ist der Zieltag heute, ab 16:00 morgen",
          K.sonne_morgen_zieltag(vor) == "2026-11-20" and K.sonne_morgen_zieltag(ab) == "2026-11-21",
          "%s / %s" % (K.sonne_morgen_zieltag(vor), K.sonne_morgen_zieltag(ab)))

    # M20: Ende sofort am Geraetezeichen - Bereitschaft 180 s, Selbstabschaltung 60 s (19.10.2026), laengere Tiefphase x 2
    bereit = {"standby_baseline_w": 0.35, "bereit_json": "[1.8, 1.9, 1.7]", "tief_kante_w": 3.3, "tief_s": 50.0}
    selbst = {"standby_baseline_w": 0.0, "schluss_aus_json": "[40.0, 55.0, 61.0]", "tief_kante_w": 1.5, "tief_s": 20.0}
    check("GE M20 Geraetezeichen Bereitschaft: S = Median 1,8 W + 0,5 W = 2,3 W, Haltezeit 180 s (Tiefphase 50 s), 240 s bei 120 s",
          K.zeichen_schwelle_w(bereit) == 2.3 and K.zeichen_haltezeit_s(bereit) == 180.0
          and K.zeichen_haltezeit_s(dict(bereit, tief_s=120.0)) == 240.0,
          "%s %s %s" % (K.zeichen_schwelle_w(bereit), K.zeichen_haltezeit_s(bereit), K.zeichen_haltezeit_s(dict(bereit, tief_s=120.0))))
    check("GE M20 Geraetezeichen Selbstabschaltung: drei Abschaltungen bis 300 s ohne Bereitschaft -> S = 0,5 W, Haltezeit 60 s",
          K.zeichen_schwelle_w(selbst) == 0.5 and K.zeichen_haltezeit_s(selbst) == 60.0,
          "%s %s" % (K.zeichen_schwelle_w(selbst), K.zeichen_haltezeit_s(selbst)))

    # M09: die Wartefrist - eine Zahl fuer alle Geraete, 6 bis 48 h; ohne lesbaren Wert der alte Deckel 18 h (12.09.2026)
    check("GE M09 Wartefrist 6 bis 48 h, ohne lesbaren Wert 18 h: 12 bleibt 12, 0 wird 6, 500 wird 48, None und 'x' werden 18",
          [K._wartefrist_stunden(w) for w in (12, 0, 500, None, "x")] == [12.0, 6.0, 48.0, 18.0, 18.0],
          str([K._wartefrist_stunden(w) for w in (12, 0, 500, None, "x")]))

    # M06: der Trockner laeuft immer sofort ("Nasse waesche faengt an zu stinken") - auch nachts ohne Sonne
    an = Anlage(nacht)
    an.takt()
    a = an.befehl(TR2, "programm_waehlen", programm="tr2-02")
    check("GE M06 der Trockner laeuft sofort: die Programmwahl um 22 Uhr ohne Prognose gibt im selben Aufruf Strom",
          (a["antwort"] or {}).get("angenommen") is True and ["switch", "turn_on", {"entity_id": TR2}] in a["aufrufe"], str(a["aufrufe"]))
    check("GE M06 ... und der Trockner steht danach in 'running'", Anlage.zustand(a, TR2) == "running", str(Anlage.zustand(a, TR2)))
    check("GE M06 das Profil dryer ist das einzige, das sofort laeuft (Rolle, nicht Geraet)", K.PROFILE_RUNS_IMMEDIATELY == {"dryer"})
    b = an.befehl(SP, "programm_waehlen", programm="sp-01")
    check("GE H06 die Spuelmaschine wartet ohne Prognose: die Wahl allein gibt keinen Dauerstrom zur Unzeit",
          (b["antwort"] or {}).get("angenommen") is True and Anlage.zustand(b, SP) not in ("running", None), str(Anlage.zustand(b, SP)))

    # M08: jede Betriebsart hat ihren eigenen Befehl - kein Knopf mit zwei Bedeutungen
    check("GE M08 eigene Befehle je Betriebsart (Automatik, Termin, Jetzt, Abbrechen, Sonne morgen, Trocknen, Nicht trocknen)",
          set(K.DIENST_BEFEHLE) == {"programm_waehlen", "automatik", "termin", "jetzt", "abbrechen", "sonne_morgen", "trocknen",
                                    "nicht_trocknen"})
    c = an.befehl(SP, "abbrechen", programm="sp-01")
    check("GE M08 abbrechen nimmt kein Programm (Abbrechen loescht auch die Wahl)",
          (c["antwort"] or {}).get("fehler") == "abgelehnt" and "abbrechen nimmt kein Programm" in (c["antwort"] or {}).get("text", ""), str(c["antwort"]))
    d = an.befehl(SP, "termin", fertig_um="2026-11-19T10:00")
    check("GE M08 ein Termin in der Vergangenheit wird abgelehnt", (d["antwort"] or {}).get("fehler") == "abgelehnt"
          and "in der Zukunft" in (d["antwort"] or {}).get("text", ""), str(d["antwort"]))
    e = an.befehl(SP, "termin", fertig_um="bald")
    check("GE M08 fertig_um muss eine Zeit sein (ISO 8601, ohne Zone Ortszeit)", (e["antwort"] or {}).get("fehler") == "abgelehnt"
          and "ist keine Zeit" in (e["antwort"] or {}).get("text", ""), str(e["antwort"]))
    f = an.schritt(2.0, art="dienst", dienst=K.SERVICE_FOXPLUGS_BEFEHL, daten={"device_key": SP, "befehl": "zaubern"})
    check("GE BAU ein unbekannter Befehl scheitert am Schema wie in HA (vol.In)", (f["antwort"] or {}).get("fehler") == "schema", str(f["antwort"]))
    g = an.befehl("switch.niemand", "jetzt")
    check("GE BAU ein Tippfehler im Geraet legt nichts an (kein FOXplugs-Geraet)", (g["antwort"] or {}).get("fehler") == "abgelehnt"
          and "kein FOXplugs-Geraet" in (g["antwort"] or {}).get("text", "") and "switch.niemand" not in json.dumps(g["ablage"]), str(g["antwort"]))

    # M24/N05: Hauptschalter aus heisst Handbetrieb - alle Dosen an, gemeldet wird weiter, Befehle abgelehnt
    hs = Anlage(nacht)
    hs.takt()
    hs.schritt(2.0, art="helfer", helfer="option", args=["foxplugs_active", False])
    h = hs.takt()
    an_gerufen = sorted(x[2]["entity_id"] for x in h["aufrufe"] if x[:2] == ["switch", "turn_on"])
    check("GE M24 Hauptschalter aus: alle drei Programmgeraete bekommen Strom (Handbetrieb)", an_gerufen == sorted([TR2, SP, WM1]),
          str(h["aufrufe"]))
    check("GE M24 ... und kein Ausschalten im Handbetrieb", not any(x[:2] == ["switch", "turn_off"] for x in h["aufrufe"]))
    einstell = h["takte"][-1]["foxplugs"]["settings"]
    check("GE M24 die Lage sagt Handbetrieb seit (fuer die Karte)", einstell["foxplugs_active"] is False and einstell["handbetrieb_seit"],
          str(einstell))
    i = hs.befehl(SP, "jetzt", programm="sp-01")
    check("GE M24 bei aus wird ein Befehl abgelehnt (Grund 'aus')", (i["antwort"] or {}).get("fehler") == "abgelehnt" and ": aus (" in (i["antwort"] or {}).get("text", ""),
          str(i["antwort"]))
    j = hs.schritt(2.0, art="dienst", dienst=K.SERVICE_SET_FOXPLUGS_DEVICE_OVERRIDE, daten={"device_key": SP, "override": "start"})
    check("GE M24 der alte Dienst lehnt override bei aus ab (78eccc2), Leeren bleibt erlaubt",
          (j["antwort"] or {}).get("fehler") == "abgelehnt" and "im Handbetrieb schaltet FOXplugs nichts" in (j["antwort"] or {}).get("text", "")
          and hs.schritt(2.0, art="dienst", dienst=K.SERVICE_SET_FOXPLUGS_DEVICE_OVERRIDE, daten={"device_key": SP, "override": ""})["antwort"] is None)
    # Die zweite Pruefung im Dienst selbst: ohne Schema (so rufen auch FOXcores Pruefungen den Handler) wird ein Tippfehler kein Befehl
    D.set_foxplugs_device_override(an.seite._umgebung(), {"device_key": WM1, "override": "strat"})
    check("GE BAU der Dienst prueft override selbst noch einmal: ohne Schema wird 'strat' kein Befehl (die Uebersteuerung bleibt leer)",
          A.FoxcoreFoxplugsStore(an.seite.pfad).get_manual_override(WM1) is None,
          str(A.FoxcoreFoxplugsStore(an.seite.pfad).get_manual_override(WM1)))
    hs.schritt(2.0, art="dienst", dienst=K.SERVICE_SET_FOXPLUGS, daten={"foxplugs_active": True})
    k = hs.takt()
    check("GE M24 wieder ein: handbetrieb_seit ist geleert", k["takte"][-1]["foxplugs"]["settings"]["handbetrieb_seit"] is None)

    # Stufe 3b: FOXdev kennt drei Klassen. Eine andere oder keine Klasse bleibt liegen (eine Zeile im Log), set_foxplugs weist sie ab.
    # (Bis 3b stand hier H03: der tote Preiszweig des Ladegeraets; mit dem Ladegeraet ist er ganz weg.)
    fremde = [geraet("switch.lader", "Lader", "charger", charger_mode="price_driven"), geraet("switch.heizung", "Heizung", "heater"),
              geraet("switch.ohne", "Ohne", ""), geraet("switch.pumpe", "Pumpe", "pump", pump_run_minutes=60)]
    roh = json.dumps(GERAETE + fremde)
    liegen = []
    gelesen = K._parse_foxplugs_devices(roh, liegen)
    check("GE 3b FOXdev kennt drei Klassen: Ladegeraet, Heizung, ohne Klasse und Pumpe bleiben liegen, die drei Geraete wie bisher",
          K.FOXPLUGS_PROFILES == {"washer", "dryer", "dishwasher"} and [g["switch_entity_id"] for g in gelesen] == [TR2, SP, WM1]
          and [(g["switch_entity_id"], g["profile"]) for g in liegen] == [("switch.lader", "charger"), ("switch.heizung", "heater"),
                                                                      ("switch.ohne", ""), ("switch.pumpe", "pump")]
          and not any(k.startswith(("charger", "pump")) for g in gelesen for k in g), json.dumps([gelesen, liegen])[:800])
    fr = Anlage(nacht)
    fr.takt()
    fr.schritt(2.0, art="helfer", helfer="option", args=["foxplugs_devices", roh])
    takte = [fr.takt() for _ in range(3)]
    warn = [z for a in takte for z in a["log"] if "bleibt liegen" in z[1]]
    check("GE 3b der Takt meldet jedes liegengelassene Geraet einmal ins Log (vier Warnungen in drei Takten), die drei laufen weiter",
          len(warn) == 4 and all(z[0] == "WARNING" for z in warn) and set(Anlage.geraete(takte[-1])) == {TR2, SP, WM1},
          json.dumps(warn, ensure_ascii=False)[:800])
    ab = fr.schritt(2.0, art="dienst", dienst=K.SERVICE_SET_FOXPLUGS, daten={"foxplugs_devices": json.dumps(GERAETE + fremde[:1])})
    check("GE 3b set_foxplugs weist eine Liste mit fremder Klasse ab und laesst die Optionen, wie sie sind",
          (ab["antwort"] or {}).get("fehler") == "abgelehnt" and "switch.lader" in (ab["antwort"] or {}).get("text", "")
          and "keine der drei" not in (ab["antwort"] or {}).get("text", "") and "switch.ohne" in json.dumps(fr.seite.eintrag.options),
          str(ab["antwort"]))

    def zeile(a, key):
        tab = (a["ablage"] or {}).get("foxplugs_device_state") or {"spalten": [], "zeilen": []}
        return next((dict(zip(tab["spalten"], z)) for z in tab["zeilen"] if z[tab["spalten"].index("device_key")] == key), None)

    vorher = zeile(fr.takt(), WM1)
    tipp = json.dumps([dict(g, profile="waschmaschine") if g["switch_entity_id"] == WM1 else g for g in GERAETE])
    fr.schritt(2.0, art="helfer", helfer="option", args=["foxplugs_devices", tipp])
    nach = [fr.takt() for _ in range(2)]
    check("GE 3b ein Tippfehler in der Klasse loescht nichts: die Waschmaschine liegt, ihre Zeile bleibt mit allem Gelernten stehen",
          vorher is not None and vorher.get("learned_duration_minutes") == 90.0 and all(zeile(a, WM1) == vorher for a in nach)
          and set(Anlage.geraete(nach[-1])) == {TR2, SP}, json.dumps([vorher, zeile(nach[-1], WM1)], default=str)[:600])

    # Stufe 3c: die Programme stehen nur noch in der Ablage. Ein neuer Haushalt startet leer, beim Betreiber bleibt die Liste stehen.
    def tabelle(a, name):
        tab = (a["ablage"] or {}).get(name) or {"spalten": [], "zeilen": []}
        return [dict(zip(tab["spalten"], z)) for z in tab["zeilen"]]

    leer = Anlage(nacht, programme=False)
    a = leer.takt()
    check("GE 3c ein neuer Haushalt startet mit leerer Programmliste: der Takt legt kein Programm an und keinen Merker",
          tabelle(a, "foxplugs_programme") == [] and not any(m["schluessel"] == "programmliste_befuellt" for m in tabelle(a, "foxplugs_meta"))
          and len(Anlage.geraete(a)) == 3 and all(g.get("programme") == [] for g in Anlage.geraete(a).values()) and K.programmliste() == [],
          json.dumps([tabelle(a, "foxplugs_programme")[:2], tabelle(a, "foxplugs_meta")], default=str)[:600])
    p = leer.schritt(2.0, art="dienst", dienst=K.SERVICE_FOXPLUGS_PROGRAMM,
                     daten={"device_key": WM1, "aktion": "anlegen", "name": "Bunt 40", "dauer_min_von": 59, "dauer_min_bis": 61})
    a = leer.takt()
    eigene = tabelle(a, "foxplugs_programme")
    check("GE 3c dort legt der Betreiber das erste Programm selbst an: Kennung p-01, quelle betreiber, im Takt bei der Waschmaschine",
          (p["antwort"] or {}).get("programm_id") == "p-01"
          and [(z["device_key"], z["programm_id"], z["quelle"]) for z in eigene] == [(WM1, "p-01", "betreiber")]
          and [(q["id"], q["quelle"]) for q in Anlage.geraete(a)[WM1].get("programme") or []] == [("p-01", "betreiber")],
          json.dumps([p["antwort"], eigene], default=str)[:600])
    bt = Anlage(nacht)
    a = bt.takt()
    liste = tabelle(a, "foxplugs_programme")
    check("GE 3c beim Betreiber bleibt die Liste, wie sie steht: der Takt liest die 31 Programme und schreibt keines dazu",
          sorted((z["device_key"], z["programm_id"], z["name"], z["quelle"]) for z in liste)
          == sorted((z["device_key"], z["programm_id"], z["name"], "stamm") for z in L.PROGRAMMSTAMM)
          and len(K.programmliste()) == 31
          and [q["id"] for q in Anlage.geraete(a)[WM1].get("programme") or []]
          == [z["programm_id"] for z in sorted(L.PROGRAMMSTAMM, key=lambda z: z["reihenfolge"]) if z["device_key"] == WM1],
          "%d Zeilen" % len(liste))

    # Die Dienste: Schema wie in HA
    check("GE BAU Schema: ein fehlendes Pflichtfeld scheitert vor dem Dienst", _schema_wirft(K.SERVICE_FOXPLUGS_BEFEHL, {"befehl": "jetzt"}))
    check("GE BAU Schema: ein fremdes Feld scheitert vor dem Dienst", _schema_wirft(K.SERVICE_SET_FOXPLUGS, {"foxplugs_aktiv": True}))
    check("GE BAU Schema: override wird wie _validate_override_value normalisiert (' ARM ' -> 'arm'), ein Tippfehler scheitert",
          D.daten_pruefen(K.SERVICE_SET_FOXPLUGS_DEVICE_OVERRIDE, {"device_key": SP, "override": " ARM "})["override"] == "arm"
          and _schema_wirft(K.SERVICE_SET_FOXPLUGS_DEVICE_OVERRIDE, {"device_key": SP, "override": "strat"}))
    check("GE BAU die acht Dienste (seit 3e mit foxdev_voreinstellungen), je mit Schema",
          set(D.DIENSTE) == set(D.SCHEMATA) and len(D.DIENSTE) == 8 and K.SERVICE_FOXDEV_VOREINSTELLUNGEN in D.DIENSTE)

    # Die Ablage: eigene Datei, Riegel gemeinsam, meta ueber die Ablage
    check("GE BAU die Ablage schreibt eine eigene Datei, nie FOXcores foxcore_foxplugs_state.db", A.DB_FILENAME == "foxhome_geraete.db")
    check("GE BAU ein Riegel fuer Ablage, Takt und Dienste (die Anbindung reicht geraete_ablage.RIEGEL herein)",
          A.RIEGEL is A._STATE_LOCK and an.seite.anbindung.riegel is A.RIEGEL)
    ORDNER.append(tempfile.mkdtemp(prefix="geraete_ablage_", dir=os.environ.get("TMPDIR")))
    pfad = os.path.join(ORDNER[-1], "x.db")
    st = A.FoxcoreFoxplugsStore(pfad)
    st.set_device_state(SP, state="armed", armed_at=1.5)
    st.meta_setzen("probe", "1")
    check("GE BAU Ablage: Zeile und foxplugs_meta ueber die Ablage selbst (store.meta_lesen/meta_setzen, wie meta_lesen in FOXcore)",
          st.get_device_state(SP)["state"] == "armed" and K.meta_lesen(st, "probe") == "1" and A.meta_lesen(st, "probe") == "1")
    K.meta_setzen(st, "probe", None)
    check("GE BAU Ablage: None loescht den Metawert", st.meta_lesen("probe") is None)

    # Bauform: seit Stufe 2 der Gliederung (09.12.2026) eigene Quelle (das Port-Werkzeug ist in Rente); nur die Anbindung
    quelle = open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "kern", "geraete.py"), encoding="utf-8").read()
    check("GE BAU der Kern ist eigene Quelle seit Stufe 2 und nennt seine Herkunft (FOXcores ha_foxplugs.py, Commit 6fb9aec)",
          "Eigene Quelle seit Stufe 2" in quelle[:900] and "foxcore/ha_foxplugs.py" in quelle[:900] and "6fb9aec" in quelle[:900]
          and "nicht von Hand" not in quelle[:900])
    baum = ast.parse(quelle)
    benutzt = sorted({n.attr for n in ast.walk(baum) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Attribute)
                      and n.value.attr == "_hass"} | {n.attr for n in ast.walk(baum) if isinstance(n, ast.Attribute)
                                                      and isinstance(n.value, ast.Name) and n.value.id == "hass"})
    check("GE BAU der Kern benutzt an der Anbindung genau states, services, bus und riegel (ablage ueber FoxcoreFoxplugsStore; bis "
          "Stufe 3f auch interne_ids)",
          benutzt == ["bus", "riegel", "services", "states"], str(benutzt))
    # Stufe 3f: kein Rueckfall mehr auf FOXcores FOXdure-Status. Die Anlage rechnet mit leerer Zusammenfassung; steht der Sensor
    # in der Welt (mit einem Profil), liest der Kern ihn trotzdem nicht, nur Dosen und Leistung der Geraete.
    ohne = Anlage(datetime(2026, 11, 20, 12, 0, tzinfo=BERLIN).timestamp())
    ohne.seite.welt_setzen({L.IDS["foxdure_status"]: ["ok", {"hourly_consumption_profile_kw": [5.0] * 24,
                                                            "avg_house_consumption_kw": 5.0}]})
    gelesen = []
    lesen = ohne.seite.anbindung.states.get
    ohne.seite.anbindung.states.get = lambda eid: (gelesen.append(eid), lesen(eid))[1]
    ohne.takt()
    ohne.takt()
    eigene = {g[k] for g in GERAETE for k in ("switch_entity_id", "power_entity_id")}
    check("GE BAU seit Stufe 3f liest der Kern FOXcores FOXdure-Status nicht mehr, auch bei leerer Zusammenfassung: gelesen werden "
          "nur Dosen und Leistung der Geraete",
          ohne.fall["foxdure"] == {} and bool(gelesen) and L.IDS["foxdure_status"] not in gelesen and set(gelesen) <= eigene,
          str(sorted(set(gelesen))))
    check("GE BAU keine async-Funktion im Kern (alles laeuft im Arbeitsfaden, wie FOXcores _tick)",
          not any(isinstance(n, ast.AsyncFunctionDef) for n in ast.walk(baum)))
    sonne = open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "kern", "geraete_sonne.py"), encoding="utf-8").read()
    ablage = open(A.__file__, encoding="utf-8").read()
    check("GE BAU Sonne und Ablage sind ebenfalls eigene Quelle seit Stufe 2 (Herkunft solar_window.py und foxplugs_store.py)",
          all("Eigene Quelle seit Stufe 2" in t[:900] and "nicht von Hand" not in t[:900] for t in (sonne, ablage))
          and "foxcore/solar_window.py" in sonne[:900] and "foxcore/foxplugs_store.py" in ablage[:900])


# --------------------------------------------------------------------------------------------------------------
# Teil D: Stufe 3e - die drei Klassen als Tabelle, je Geraet ueberschreibbar (Plan 4a, F5)
# --------------------------------------------------------------------------------------------------------------
LAUF = {"learned_duration_minutes": 90.0, "learned_slots": 6, "cycles_logged_json": "[5400.0, 5300.0, 5500.0]"}


def mit_voreinstellungen(**je_geraet):
    """GERAETE, dazu Voreinstellungen je Geraet (tr = Trockner 2, sp = Spuelmaschine, wm = Waschmaschine 1)."""
    vor = {{"tr": TR2, "sp": SP, "wm": WM1}[k]: v for k, v in je_geraet.items()}
    return [dict(g, voreinstellungen=vor[g["switch_entity_id"]]) if g["switch_entity_id"] in vor else g for g in GERAETE]


def _aufrufe_ohne(baum, namen, modul=None):
    """Aufrufe einer Funktion aus `namen` ohne das Schluesselwort voreinstellungen (im Kern per Name, sonst als modul.name)."""
    raus = []
    for n in ast.walk(baum):
        if isinstance(n, ast.Call):
            f = n.func
            if modul is None:
                name = f.id if isinstance(f, ast.Name) else None
            else:
                name = f.attr if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == modul else None
            if name in namen and not any(k.arg == "voreinstellungen" for k in n.keywords):
                raus.append((name, n.lineno))
    return raus


def teil_d():
    nacht = datetime(2026, 11, 20, 22, 0, tzinfo=BERLIN).timestamp()
    KL = K.KLASSEN

    # Die Tabelle traegt die Zahlen von vorher (Stand 3d), die Rollen sind aus ihr abgeleitet
    check("GE 3e die Tabelle traegt die Zahlen von vorher: Waschmaschine 4,5 h ab 8 Uhr, Ruhe 22-7, Anlauf 15; Spuelmaschine 6 h, Anlauf 20; "
          "Trockner sofort, Anlauf 15, Umladefrist 60; Leistung 0,60/0,55/0,60",
          [tuple(KL[p][n] for n in ("fenster_stunden", "fruehestens_uhr", "ruhe_von_uhr", "ruhe_bis_uhr", "anlauf_minuten",
                                    "umladefrist_minuten", "leistung_kw")) for p in ("washer", "dishwasher", "dryer")]
          == [(4.5, 8, 22, 7, 15.0, None, 0.60), (6.0, None, None, None, 20.0, None, 0.55), (None, None, None, None, 15.0, 60.0, 0.60)],
          json.dumps(KL))
    check("GE 3e die Rollen kommen aus der Tabelle: sofort und Knitterschutz nur der Trockner, Ende bei 0 W nur die Spuelmaschine, "
          "Quelle der Kette nur die Waschmaschine, niemand wartet auf den Trockner",
          K.PROFILE_RUNS_IMMEDIATELY == {"dryer"} and K.PROFILE_NACHLAUF_STOESSE == {"dryer"} and K.ENDE_ZEICHEN_SELBSTAUS_PROFILE == {"dishwasher"}
          and K.KETTE_QUELLE_PROFILE == {"washer"} and K.PROFILE_WAITS_FOR_DRYER == frozenset() and K.FOXPLUGS_PROFILES == set(KL))
    check("GE 3e die Laufklammer haelt jede Voreinstellung aus: Nenndauer hoechstens 334 min, gerechnet mit dem hoechsten erlaubten Anlauf (20 min)",
          K.PROGRAMM_NENNDAUER_MAX_MIN == 334.0 and K.ANLAUF_MINUTEN_MAX == K.VOREINSTELLUNG_GRENZEN["anlauf_minuten"][1] == 20.0
          and all(k["anlauf_minuten"] <= K.ANLAUF_MINUTEN_MAX for k in KL.values()))
    check("GE 3e ohne Voreinstellung die Klasse, mit ihr das Geraet: Anlauf 15 min = 900 s, eigene 5 min = 300 s, ohne Klasse 12 min wie vorher; "
          "Ruhezeit der Waschmaschine 22-7, die Spuelmaschine hat keine, eigene 21-6",
          K._startup_grace_s("washer", voreinstellungen={}) == 900.0 and K._startup_grace_s("washer", voreinstellungen={"anlauf_minuten": 5.0}) == 300.0
          and K._startup_grace_s("", voreinstellungen=None) == 720.0 and K.ruhezeit("washer", None) == (22, 7)
          and K.ruhezeit("dishwasher", None) is None and K.ruhezeit("dishwasher", {"ruhe_von_uhr": 21, "ruhe_bis_uhr": 6}) == (21, 6))

    # Die Pruefung: jedes Feld fuer sich, dann das Ganze
    def fehler(profil, roh):
        return K.voreinstellungen_pruefen(profil, roh)[1]

    faelle = [("washer", {"fenster_stunden": 3}, None), ("washer", {"fruehestens_uhr": 6.0}, None), ("dryer", {"umladefrist_minuten": 30}, None),
              ("washer", {"farbe": 1}, "keine Voreinstellung"), ("dryer", {"fenster_stunden": 3}, "gilt nicht für diese Klasse"),
              ("washer", {"umladefrist_minuten": 30}, "gilt nicht für diese Klasse"), ("washer", {"anlauf_minuten": True}, "keine Zahl"),
              ("washer", {"anlauf_minuten": "10"}, "keine Zahl"), ("washer", {"anlauf_minuten": float("nan")}, "keine Zahl"),
              ("washer", {"anlauf_minuten": float("inf")}, "keine Zahl"), ("washer", {"fruehestens_uhr": 7.5}, "volle Stunde"),
              ("washer", {"fenster_stunden": 0.5}, "zwischen 1 und 24"), ("washer", {"ruhe_von_uhr": 11}, "zwischen 12 und 23"),
              ("washer", {"ruhe_bis_uhr": 13}, "zwischen 0 und 12"), ("dishwasher", {"anlauf_minuten": 21}, "zwischen 1 und 20"),
              ("dryer", {"umladefrist_minuten": 5}, "zwischen 10 und 240"), ("washer", [1, 2], "keine Zuordnung")]
    falsch = [(p, r, s, fehler(p, r)) for p, r, s in faelle
              if not ((fehler(p, r) == []) if s is None else (len(fehler(p, r)) == 1 and s in fehler(p, r)[0]))]
    check("GE 3e Pruefung je Feld: bekannt, passt zur Klasse, Zahl (nicht wahr/falsch, Text, NaN, unendlich), volle Stunde, Grenzen",
          not falsch, json.dumps(falsch, ensure_ascii=False, default=str)[:800])
    check("GE 3e Pruefung des Ganzen: die Ruhezeit nur mit Beginn und Ende, zwischen Fruehgrenze und Ruhebeginn mindestens eine Stunde",
          "Beginn und Ende" in " ".join(fehler("dishwasher", {"ruhe_von_uhr": 21}))
          and "keine Stunde" in " ".join(fehler("washer", {"fruehestens_uhr": 22}))
          and "keine Stunde" in " ".join(fehler("washer", {"ruhe_von_uhr": 12, "ruhe_bis_uhr": 12}))
          and fehler("washer", {"fruehestens_uhr": 21}) == [] and fehler("dishwasher", {"ruhe_von_uhr": 21, "ruhe_bis_uhr": 6}) == []
          and fehler("washer", {"ruhe_bis_uhr": 0}) == [])
    neu, f1 = K.voreinstellungen_setzen("washer", {}, {"fruehestens_uhr": 6.0, "ruhe_bis_uhr": 6.0})
    neu2, f2 = K.voreinstellungen_setzen("washer", neu, {"fruehestens_uhr": None, "fenster_stunden": 4.5})
    neu3, f3 = K.voreinstellungen_setzen("washer", neu2, {"anlauf_minuten": 30})
    neu4, f4 = K.voreinstellungen_setzen("washer", neu2, {}, zuruecksetzen=True)
    check("GE 3e setzen: ein Wert ueberschreibt (Stunden ganzzahlig), None gibt ihn an die Klasse zurueck, der Wert der Klasse wird nicht "
          "gespeichert, mit einem Fehler bleibt alles, zuruecksetzen leert",
          (neu, f1) == ({"fruehestens_uhr": 6, "ruhe_bis_uhr": 6}, []) and isinstance(neu["fruehestens_uhr"], int)
          and (neu2, f2) == ({"ruhe_bis_uhr": 6}, []) and neu3 == neu2 and len(f3) == 1 and "zwischen 1 und 20" in f3[0]
          and (neu4, f4) == ({}, []), json.dumps([neu, f1, neu2, f2, neu3, f3, neu4, f4], ensure_ascii=False))

    # Die Geraeteliste: gueltig unter voreinstellungen, ungueltig als Saetze, ohne Eintrag wie vorher
    gelesen = {g["switch_entity_id"]: g for g in K._parse_foxplugs_devices(json.dumps(
        mit_voreinstellungen(wm={"fruehestens_uhr": 6, "ruhe_bis_uhr": 6}, sp={"fenster_stunden": 30})))}
    alt = K._parse_foxplugs_devices(json.dumps(GERAETE))
    check("GE 3e die Geraeteliste: gueltige Werte stehen unter voreinstellungen, ungueltige als Saetze (dann gilt die Klasse), ohne Eintrag "
          "ist ein Geraet Zeichen fuer Zeichen wie vorher",
          gelesen[WM1].get("voreinstellungen") == {"fruehestens_uhr": 6, "ruhe_bis_uhr": 6} and "voreinstellungen_fehler" not in gelesen[WM1]
          and "voreinstellungen" not in gelesen[SP] and "zwischen 1 und 24" in " ".join(gelesen[SP].get("voreinstellungen_fehler") or [])
          and gelesen[TR2] == alt[0] and all(set(g) == {"name", "switch_entity_id", "power_entity_id", "manual_duration_slots_override",
                                                        "profile", "nur_jetzt"} for g in alt),
          json.dumps(gelesen, ensure_ascii=False)[:800])
    fr = Anlage(nacht, geraete=mit_voreinstellungen(sp={"fenster_stunden": 30, "anlauf_minuten": 5}))
    takte = [fr.takt() for _ in range(3)]
    warn = [z for a in takte for z in a["log"] if "ungueltige Voreinstellungen" in z[1]]
    check("GE 3e ungueltige Voreinstellungen meldet der Takt einmal ins Log; das Geraet laeuft mit der Klasse (Marge 28,3 min wie ohne)",
          len(warn) == 1 and warn[0][0] == "WARNING" and Anlage.geraete(takte[-1])[SP]["lage"]["marge_min"] == 28.3,
          json.dumps([warn, Anlage.geraete(takte[-1]).get(SP, {}).get("lage", {}).get("marge_min")], ensure_ascii=False)[:600])
    vorher = json.dumps(fr.seite.eintrag.options)
    ab = fr.schritt(2.0, art="dienst", dienst=K.SERVICE_SET_FOXPLUGS,
                    daten={"foxplugs_devices": json.dumps(mit_voreinstellungen(sp={"ruhe_von_uhr": 21}))})
    check("GE 3e set_foxplugs weist ungueltige Voreinstellungen mit dem Satz ab und laesst die Optionen, wie sie sind",
          (ab["antwort"] or {}).get("fehler") == "abgelehnt" and "Beginn und Ende" in (ab["antwort"] or {}).get("text", "")
          and json.dumps(fr.seite.eintrag.options) == vorher, str(ab["antwort"]))

    # Durchstich ueber die Anlage: Fruehgrenze und Ruhezeit (frueheste Termine in Lage und Termin-Dienst)
    def termine(geraete):
        an = Anlage(nacht, geraete=geraete)
        st = A.FoxcoreFoxplugsStore(an.seite.ablage_pfad())
        st.set_program_state(WM1, "wm1-01", **LAUF)
        st.set_program_state(SP, "sp-01", **LAUF)
        an.takt()
        an.befehl(WM1, "programm_waehlen", programm="wm1-01")
        an.befehl(SP, "programm_waehlen", programm="sp-01")
        g = Anlage.geraete(an.takt())
        text = (an.befehl(WM1, "termin", fertig_um="2026-11-21T07:45")["antwort"] or {}).get("text", "")
        return {k: ((g.get(k) or {}).get("lage") or {}).get("fruehester_termin") for k in (WM1, SP)}, text

    klasse, text_k = termine(None)
    eigen, text_e = termine(mit_voreinstellungen(wm={"fruehestens_uhr": 6, "ruhe_bis_uhr": 6}, sp={"ruhe_von_uhr": 22, "ruhe_bis_uhr": 6}))
    check("GE 3e Durchstich Fruehgrenze: die Waschmaschine ist um 22 Uhr fruehestens um 9:52 fertig (Start 8 Uhr), mit eigener Fruehgrenze "
          "6 Uhr um 7:52 - in der Lage und in der Antwort des Termin-Dienstes",
          klasse[WM1] == "2026-11-21T08:52:00+00:00" and eigen[WM1] == "2026-11-21T06:52:00+00:00"
          and "fruehester erreichbarer Termin: 2026-11-21T09:52+01:00" in text_k
          and "fruehester erreichbarer Termin: 2026-11-21T07:52+01:00" in text_e, json.dumps([klasse, eigen, text_k, text_e], ensure_ascii=False))
    check("GE 3e Durchstich Ruhezeit an der Spuelmaschine (ihre Klasse hat keine): um 22 Uhr fruehestens um 0:12 fertig, mit Ruhe 22-6 Uhr "
          "um 7:57", klasse[SP] == "2026-11-20T23:12:00+00:00" and eigen[SP] == "2026-11-21T06:57:00+00:00", json.dumps([klasse, eigen]))

    # Durchstich: Anlauf (Fehlstart der Waschmaschine) und Umladefrist (Trockner), Minute fuer Minute ohne Laufbeginn
    def stille(geraete, minuten=25):
        an = Anlage(nacht, geraete=geraete)
        A.FoxcoreFoxplugsStore(an.seite.ablage_pfad()).set_program_state(WM1, "wm1-01", **LAUF)
        marge = Anlage.geraete(an.takt())[WM1]["lage"]["marge_min"]
        an.befehl(TR2, "programm_waehlen", programm="tr2-02")
        an.befehl(WM1, "jetzt", programm="wm1-01")
        welt, aus, letzte = {TR2: ["on"], WM1: ["on"]}, {}, None
        for minute in range(1, minuten + 1):
            letzte = an.takt(60.0, welt=welt)
            for x in letzte["aufrufe"]:
                if x[:2] == ["switch", "turn_off"]:
                    e = x[2]["entity_id"]
                    aus.setdefault(e, (minute, ((Anlage.geraete(letzte).get(e) or {}).get("lage") or {}).get("hinweis_text")))
                    welt[e] = ["off"]
        return marge, aus, Anlage.geraete(letzte)

    marge_k, aus_k, ende_k = stille(None)
    marge_e, aus_e, ende_e = stille(mit_voreinstellungen(tr={"umladefrist_minuten": 20}, wm={"anlauf_minuten": 5}))
    check("GE 3e Durchstich Anlauf: die Waschmaschine ohne Laufbeginn geht nach 15 min aus (Fehlstart), mit eigenem Anlauf nach 5 min; "
          "die Marge der Lage sinkt um dieselben 10 min",
          (aus_k.get(WM1) or (None,))[0] == 16 and (aus_e.get(WM1) or (None,))[0] == 6 and round(marge_k - marge_e, 1) == 10.0,
          json.dumps([marge_k, marge_e, aus_k, aus_e], ensure_ascii=False))
    check("GE 3e Durchstich Umladefrist: der Trockner ohne Laufbeginn bleibt 25 min an (Strom bis 60 min nach dem Einschalten), mit eigener "
          "Frist 20 min geht er nach 20 min aus und der Hinweis nennt die 20 min",
          TR2 not in aus_k and (ende_k.get(TR2) or {}).get("state") == "running"
          and ((ende_k.get(TR2) or {}).get("lage") or {}).get("umladen_bis") == "2026-11-20T22:00:22+00:00"
          and (aus_e.get(TR2) or (None,))[0] == 20 and "innerhalb von 20 min" in ((aus_e.get(TR2) or (None, ""))[1] or ""),
          json.dumps([aus_k, aus_e, ((ende_k.get(TR2) or {}).get("lage") or {}).get("umladen_bis")], ensure_ascii=False))

    # Fenster und Kette einzeln (das Fenster plant erst nach der Freigabe am Geraet; das Durchreichen pruefen die Riegel unten)
    jetzt = datetime(2026, 11, 20, 10, 0, tzinfo=UTC)
    f_k = K._plan_window("dishwasher", {"armed_at": jetzt.timestamp()}, jetzt, 18.0, needed_minutes=100.0, voreinstellungen={})
    f_e = K._plan_window("dishwasher", {"armed_at": jetzt.timestamp()}, jetzt, 18.0, needed_minutes=100.0, voreinstellungen={"fenster_stunden": 2.5})
    check("GE 3e Fenster: die Spuelmaschine, freigegeben um 11 Uhr, plant 6 h weit, mit eigenem Fenster 2,5 h",
          f_k is not None and f_e is not None and f_k[1] - f_k[0] == timedelta(hours=6) and f_e[1] - f_e[0] == timedelta(hours=2.5), str([f_k, f_e]))
    zeilen = {WM1: {"trocknen_geraet": TR2, "trocknen_programm": "tr2-02"}}
    check("GE 3e die Kette nennt die Umladefrist des Trockners der Ladung (frist_min im Ereignis), ohne ihn die der Klasse",
          K.kette_ereignis_daten("umladen", WM1, zeilen, {}, fristen={TR2: 25.0})["frist_min"] == 25.0
          and K.kette_ereignis_daten("umladen", WM1, zeilen, {}, fristen={})["frist_min"] == 60.0)

    def kette_mit(geraete):
        """Der Trockner hat die Ladung im eigenen Takt uebernommen (B4, eingeschaltet vor 2 min): Ereignis, Waschmaschine, Trockner."""
        jetzt_k = datetime(2026, 11, 20, 12, 0, tzinfo=UTC).timestamp()
        liste = K._parse_foxplugs_devices(json.dumps(geraete))
        geraet_k = {g["switch_entity_id"]: g for g in liste}
        zeilen_k = {WM1: {"state": "idle", "trocknen_status": "nass", "trocknen_geraet": TR2, "trocknen_programm": "tr2-02",
                          "trocknen_nass_seit": jetzt_k - 600.0, "trocknen_seit": jetzt_k - 3600.0},
                    TR2: {"state": "running", "powered_at": jetzt_k - 120.0, "kette_ladung": WM1}}
        plan = K.kette_plan(liste, zeilen_k, {}, {}, {}, jetzt_k)
        w = K.kette_lage("idle", {**zeilen_k[WM1], **plan["schreiben"].get(WM1, {})}, geraet_k[WM1], plan["lage"], jetzt_k)
        t = K.kette_lage("running", zeilen_k[TR2], geraet_k[TR2], plan["lage"], jetzt_k)
        return ([(e["frist_min"], e.get("strom_bis")) for e in plan["ereignisse"] if e.get("art") == "umladen"],
                (w["trocknen"] or {}).get("strom_bis"), t["umladen_bis"])

    k_klasse, k_eigen = kette_mit(GERAETE), kette_mit(mit_voreinstellungen(tr={"umladefrist_minuten": 30}))
    check("GE 3e die Kette rechnet mit der Umladefrist des Trockners: uebernimmt er die Ladung (eingeschaltet 11:58 UTC), steht der "
          "Strom bis 12:58 (Klasse, 60 min), mit eigener Frist 30 min bis 12:28 - im Ereignis, an der Waschmaschine und am Trockner",
          k_klasse == ([(60.0, "2026-11-20T12:58:00+00:00")], "2026-11-20T12:58:00+00:00", "2026-11-20T12:58:00+00:00")
          and k_eigen == ([(30.0, "2026-11-20T12:28:00+00:00")], "2026-11-20T12:28:00+00:00", "2026-11-20T12:28:00+00:00"),
          json.dumps([k_klasse, k_eigen]))

    # Der Dienst foxdev_voreinstellungen
    dv = Anlage(nacht)
    A.FoxcoreFoxplugsStore(dv.seite.ablage_pfad()).set_program_state(WM1, "wm1-01", **LAUF)
    dv.takt()

    def dienst(**daten):
        return dv.schritt(2.0, art="dienst", dienst=K.SERVICE_FOXDEV_VOREINSTELLUNGEN, daten=daten)["antwort"] or {}

    def eintrag(key):
        return next(g for g in json.loads(dv.seite.eintrag.options["foxplugs"]["foxplugs_devices"]) if g["switch_entity_id"] == key)

    optionen0 = json.dumps(dv.seite.eintrag.options)
    lesen, lesen_tr = dienst(device_key=WM1), dienst(device_key=TR2)
    check("GE 3e Dienst ohne Werte liest nur: je Voreinstellung der Klasse Wert, Klassenwert und Quelle (Waschmaschine fuenf, Trockner "
          "Anlauf und Umladefrist), nichts geschrieben",
          lesen.get("geaendert") is False and lesen.get("klasse") == "washer"
          and sorted(lesen.get("werte") or {}) == sorted(["fenster_stunden", "fruehestens_uhr", "ruhe_von_uhr", "ruhe_bis_uhr", "anlauf_minuten"])
          and (lesen.get("werte") or {}).get("fruehestens_uhr") == {"wert": 8, "klasse": 8, "quelle": "klasse"}
          and sorted(lesen_tr.get("werte") or {}) == ["anlauf_minuten", "umladefrist_minuten"]
          and json.dumps(dv.seite.eintrag.options) == optionen0, json.dumps([lesen, lesen_tr], ensure_ascii=False)[:800])
    setzen = dienst(device_key=WM1, fruehestens_uhr=6.0, ruhe_bis_uhr=6.0)
    dv.befehl(WM1, "programm_waehlen", programm="wm1-01")
    lage = (Anlage.geraete(dv.takt()).get(WM1) or {}).get("lage") or {}
    check("GE 3e Dienst setzt: gespeichert im Eintrag der Waschmaschine, der naechste Takt rechnet mit der eigenen Fruehgrenze (fertig ab 7:52)",
          setzen.get("geaendert") is True and eintrag(WM1).get("voreinstellungen") == {"fruehestens_uhr": 6, "ruhe_bis_uhr": 6}
          and (setzen.get("werte") or {}).get("fruehestens_uhr") == {"wert": 6, "klasse": 8, "quelle": "geraet"}
          and lage.get("fruehester_termin") == "2026-11-21T06:52:00+00:00", json.dumps([setzen, lage.get("fruehester_termin")], ensure_ascii=False)[:800])
    zurueck = dienst(device_key=WM1, fruehestens_uhr=None, ruhe_bis_uhr=7)
    check("GE 3e Dienst: None und der Wert der Klasse geben die Felder an die Klasse zurueck - der Eintrag hat dann keine voreinstellungen mehr",
          zurueck.get("geaendert") is True and "voreinstellungen" not in eintrag(WM1)
          and all(w["quelle"] == "klasse" for w in (zurueck.get("werte") or {"x": {"quelle": "?"}}).values()), json.dumps(zurueck, ensure_ascii=False))
    dienst(device_key=WM1, anlauf_minuten=10.0)
    leer = dienst(device_key=WM1, zuruecksetzen=True)
    check("GE 3e Dienst: zuruecksetzen leert alle eigenen Werte", leer.get("geaendert") is True and "voreinstellungen" not in eintrag(WM1),
          json.dumps(leer, ensure_ascii=False))
    optionen1 = json.dumps(dv.seite.eintrag.options)
    nein = [dienst(device_key=TR2, fenster_stunden=3.0), dienst(device_key=WM1, ruhe_von_uhr=11.0),
            dienst(device_key="switch.niemand", anlauf_minuten=5.0)]
    check("GE 3e Dienst lehnt mit einem Satz ab und schreibt nichts: Fenster am Trockner, Ruhebeginn 11 Uhr, ein fremdes Geraet",
          [x.get("fehler") for x in nein] == ["abgelehnt"] * 3 and "gilt nicht für diese Klasse" in nein[0].get("text", "")
          and "zwischen 12 und 23" in nein[1].get("text", "") and "kein Gerät von FOXdev" in nein[2].get("text", "")
          and json.dumps(dv.seite.eintrag.options) == optionen1, json.dumps(nein, ensure_ascii=False)[:800])
    check("GE 3e Dienst: Schema wie in HA - ein fremdes Feld scheitert, ohne Geraet scheitert es",
          _schema_wirft(K.SERVICE_FOXDEV_VOREINSTELLUNGEN, {"device_key": WM1, "farbe": 1})
          and _schema_wirft(K.SERVICE_FOXDEV_VOREINSTELLUNGEN, {"anlauf_minuten": 5.0}))

    # Riegel: das Durchreichen, die eine Lesestelle der Tabelle, die alten Namen, Beschreibung und Uebersetzung des Dienstes
    pfad = os.path.join(_pfad.WURZEL, "custom_components", "foxhome")
    quelle = open(os.path.join(pfad, "kern", "geraete.py"), encoding="utf-8").read()
    baum = ast.parse(quelle)
    mit = {}
    for n in ast.walk(baum):
        if isinstance(n, ast.FunctionDef) and "voreinstellungen" in [a.arg for a in n.args.kwonlyargs]:
            mit[n.name] = n.args.kw_defaults[[a.arg for a in n.args.kwonlyargs].index("voreinstellungen")] is None
    dienste_baum = ast.parse(open(os.path.join(pfad, "geraete_dienste.py"), encoding="utf-8").read())
    ohne = _aufrufe_ohne(baum, set(mit)) + _aufrufe_ohne(dienste_baum, set(mit), "G")
    eltern = {k: n for n in ast.walk(baum) for k in ast.iter_child_nodes(n)}

    def funktion(n):
        while n in eltern:
            n = eltern[n]
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return n.name
        return "<modul>"

    # Was hineingeht: im Durchreichen der Parameter selbst, am Einstieg die Voreinstellungen des Geraets (voreinstellungen_von) oder
    # voreinst[f] - nie {} oder None (sonst rechnete ein Weg still mit der Klasse)
    einstieg = {"voreinstellungen_von(device)", "voreinstellungen_von(geraet)", "voreinst[f]"}
    falsch_wert = [(ast.unparse(k.value), n.lineno) for n in ast.walk(baum)
                   if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in mit for k in n.keywords
                   if k.arg == "voreinstellungen"
                   and not (ast.unparse(k.value) == "voreinstellungen" if funktion(n) in mit else ast.unparse(k.value) in einstieg)]
    falsch_wert += [(ast.unparse(k.value), n.lineno) for n in ast.walk(dienste_baum)
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in mit for k in n.keywords
                    if k.arg == "voreinstellungen" and ast.unparse(k.value) != "G.voreinstellungen_von(geraet)"]
    voreinst = [ast.unparse(n.value) for n in ast.walk(baum) if isinstance(n, ast.Assign) and [ast.unparse(z) for z in n.targets] == ["voreinst"]]
    check("GE 3e Riegel Durchreichen: 30 Funktionen nehmen voreinstellungen als Schluesselwort ohne Vorgabe; jeder Aufruf (Kern und "
          "Dienste) reicht es weiter, unveraendert: im Durchreichen den Parameter, am Einstieg voreinstellungen_von(Geraet) oder "
          "voreinst[f] (einmal gebaut aus der Geraeteliste)",
          len(mit) == 30 and all(mit.values()) and not ohne and not falsch_wert
          and voreinst == ["{k: voreinstellungen_von(g) for k, g in ordnung}"], json.dumps([sorted(mit), ohne, falsch_wert, voreinst])[:800])

    leser = sorted({funktion(n) for n in ast.walk(baum) if isinstance(n, ast.Name) and n.id == "KLASSEN"})
    check("GE 3e Riegel Lesestelle: die Tabelle lesen nur klassenwert, die Pruefung und die Rollenmengen auf Modulebene - nie an ihr vorbei",
          leser == ["<modul>", "_gilt_fuer", "klassenwert", "voreinstellungen_pruefen"], str(leser))
    alt_namen = {"PROFILE_WINDOW_HOURS", "PROFILE_EARLIEST_HOUR", "PROFILE_QUIET_HOURS", "APPLIANCE_STARTUP_GRACE_BY_PROFILE",
                 "UMLADEFRIST_MINUTEN", "PROFILE_RUN_POWER_KW"}
    reste = []
    for wurzel, _ordner, dateien in os.walk(pfad):
        for datei in dateien:
            if datei.endswith(".py"):
                with open(os.path.join(wurzel, datei), encoding="utf-8") as f:
                    reste += [(datei, n.id) for n in ast.walk(ast.parse(f.read())) if isinstance(n, ast.Name) and n.id in alt_namen]
    check("GE 3e Riegel: die sechs alten Konstanten gibt es im Code nicht mehr (nur noch in Kommentaren)", not reste, str(reste))
    yaml = open(os.path.join(pfad, "services.yaml"), encoding="utf-8").read()
    block = yaml[yaml.index("\nfoxdev_voreinstellungen:\n"):]
    grenzen = {}
    for name in K.VOREINSTELLUNG_FELDER:
        teil = block[block.index("\n    %s:\n" % name):]
        grenzen[name] = (float(teil.split("min: ", 1)[1].split("\n", 1)[0]), float(teil.split("max: ", 1)[1].split("\n", 1)[0]))
    uebersetzt = [json.load(open(os.path.join(pfad, "translations", s + ".json"), encoding="utf-8"))["services"]["foxdev_voreinstellungen"]
                  for s in ("de", "en")]
    check("GE 3e services.yaml und Uebersetzungen: die Grenzen der Felder sind die der Pruefung, de und en beschreiben jedes Feld",
          grenzen == {n: (float(g[0]), float(g[1])) for n, g in K.VOREINSTELLUNG_GRENZEN.items()} and "zuruecksetzen:" in block
          and all(set(u["fields"]) == {"device_key", "zuruecksetzen", *K.VOREINSTELLUNG_FELDER} and u["name"] and u["description"] for u in uebersetzt),
          json.dumps([grenzen, [sorted(u["fields"]) for u in uebersetzt]], ensure_ascii=False)[:800])


def _schema_wirft(dienst, daten) -> bool:
    try:
        D.daten_pruefen(dienst, daten)
    except D.SchemaFehler:
        return True
    return False


def main():
    try:
        teil_c()
        teil_d()
        if not _pfad.OEFFENTLICH:  # die gespeicherten Antworten von HA und die Gegenprobe mit echten Zustaenden bleiben privat (6c)
            teil_b()
            teil_a()
    finally:
        for ordner in ORDNER:
            shutil.rmtree(ordner, ignore_errors=True)
        L.ordner_raeumen(os.getpid())
    print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
