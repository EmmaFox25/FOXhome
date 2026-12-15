"""Pruefungen fuer die Zutritte (Baustein 6d: FOXcores Zutrittsprotokoll nach FOXhome, kern/zutritte.py aus access_log.py erzeugt).
Ohne HA, ohne FOXcore, ohne Anlage.

Teil A: Regeln und Bauform einzeln, von Hand gerechnet, auf Recordern mit HAs Schema (tests/_zutritte_lauf.SCHEMA_SQL, wortgleich mit
HA 2026.10.4). Alle Namen und Kennungen sind erfunden; die Werte stehen hier fest und kommen nicht aus dem Kern.

Teil B: die Faelle der Gegenprobe (werkzeuge/zutritte_gegenprobe.py, 03.12.2026). Dort lief FOXcores eigener Code (access_log.py,
Commit 6fb9aec, das echte async_get_access_log) in HA 2026.10.4 neben FOXhome, mit HAs Recorder-Schema und HAs Geraeteregister.
Gespeichert sind je Fall der Recorder, HAs Antworten des Registers je Kennung und FOXcores Antworten und Log-Zeilen als Pruefsumme;
FOXhome muss dasselbe liefern. So bleibt die Pruefung gueltig, wenn FOXcore abgeschaltet ist.

Namen beginnen mit "6D" (Zutritte) oder mit der Kennung einer Regel aus docs/regelwerk.md bzw. der Bauform (BAU).
Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_zutritte.py
"""

from __future__ import annotations

import ast
import gzip
import hashlib
import json
import logging
import math
import os
import re
import shutil
import sqlite3
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402
import _zutritte_lauf as L  # noqa: E402

K = L.K
FAELLE = os.path.join(HIER, "zutritte_faelle", "gegenprobe_2026-12-03.json.gz")
ZAHL = 0
FEHLER = []
LOG = L.mitschreiben(logging.getLogger(K.__name__))


def check(name: str, bedingung, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


def versuch(fn, *a):
    """Ergebnis oder Ausnahme - eine Mutation, die wirft, laesst die Pruefung fallen, nicht die Suite."""
    try:
        return fn(*a), None
    except Exception as e:  # noqa: BLE001
        return None, e


def e(ts, name="", device_id="", tag_id="") -> dict:
    return {"ts": ts, "tag_id": tag_id, "name": name, "device_id": device_id}


P_A, H_A = "Testperson A - HomeKey (Person)", "Testperson A - iPhone (Geraet)"
P_B, H_B = "Testperson B - HomeKey (Person)", "Testperson B - Watch (Geraet)"


def js(**d) -> str:
    return json.dumps(d, separators=(",", ":"), ensure_ascii=False)


def teil_a(ordner: str) -> None:
    # ---------------------------------------------------------------------------------------------------------------
    # Bauform
    # ---------------------------------------------------------------------------------------------------------------
    pfad = os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "kern", "zutritte.py")
    with open(pfad, "rb") as datei:
        roh = datei.read()
    text = roh.decode("utf-8")
    check("6D der Kern ist eigene Quelle seit Stufe 2 und nennt seine Herkunft (FOXcores access_log.py, Commit 6fb9aec)",
          "Eigene Quelle seit Stufe 2" in text[:900] and "foxcore/access_log.py" in text[:900] and "6fb9aec" in text[:900]
          and "nicht von Hand" not in text[:900])
    baum = ast.parse(text)
    importe = [n for n in ast.walk(baum) if isinstance(n, (ast.Import, ast.ImportFrom))]
    namen = {a.name.split(".")[0] for n in importe for a in n.names} | {(getattr(n, "module", None) or "").split(".")[0] for n in importe}
    check("BAU kein Home Assistant, keine Uhr und kein Warten im Kern (kein homeassistant, time, asyncio; kein async, kein await)",
          not namen & {"homeassistant", "time", "asyncio", "aiohttp"}
          and not any(isinstance(n, (ast.AsyncFunctionDef, ast.Await)) for n in ast.walk(baum)), str(sorted(namen)))
    check("6D die Konstanten wie FOXcore: Doppelfenster 2,0 s, Marke \"(person)\", Recorder home-assistant_v2.db",
          (K.DOPPEL_FENSTER_S, K._PERSONEN_MARKE, K.RECORDER_DATEI) == (2.0, "(person)", "home-assistant_v2.db"))
    check("V13 kein Dienst im Kern: kein Dienstname (FOXcores SERVICE_GET_ACCESS_LOG faellt weg), keine Registrierung",
          not hasattr(K, "SERVICE_GET_ACCESS_LOG") and "async_register" not in text.replace("# ", ""))

    # ---------------------------------------------------------------------------------------------------------------
    # Der Beginn des Fensters (FOXcore: time.time() - max(0.1, float(stunden)) * 3600.0)
    # ---------------------------------------------------------------------------------------------------------------
    j = 1796292000.5
    werte = [versuch(K.fenster_beginn, s, j)[0] for s in (24, 0.05, 0, -3, "24", 720, 0.1)]
    check("6D Fenster: 24 h = 86.400 s vor jetzt; 0,05 h, 0 h und -3 h zaehlen wie 0,1 h (360 s); der Text \"24\" wie 24; 720 h = 30 Tage",
          werte == [j - 86400.0, j - 360.0, j - 360.0, j - 360.0, j - 86400.0, j - 2592000.0, j - 360.0], str(werte))

    # ---------------------------------------------------------------------------------------------------------------
    # lies_scans: HAs Recorder nur lesend, nur tag_scanned, nach der Zeit
    # ---------------------------------------------------------------------------------------------------------------
    db = os.path.join(ordner, "a.db")
    J = 1796292000.0
    zeilen = [
        [J - 100.0, "tag_scanned", js(tag_id="t8", name=P_A, device_id="g1")],
        [J - 99.9997, "tag_scanned", js(tag_id="t6", name=H_A, device_id="g1")],
        [J - 50.0, "state_changed", js(tag_id="t8", name=P_A, device_id="g1")],
        [J - 45.0, "tag_scanned_x", js(tag_id="t8", name=P_A, device_id="g1")],
        [J - 40.0, "tag_scanned", '{"tag_id":"t8","name":'],
        [J - 35.0, "tag_scanned", "[1,2]"],
        [J - 30.0, "tag_scanned", "null"],
        [J - 20.0, "tag_scanned", None],
        [J - 10.0, "tag_scanned", js(tag_id=None, name="")],
        [J - 3600.0, "tag_scanned", js(tag_id="grenze", name=P_B, device_id="g2")],
        [math.nextafter(J - 3600.0, math.inf), "tag_scanned", js(tag_id="danach", name=P_B, device_id="g2")],
        [J - 200.0, "tag_scanned", js(tag_id="spaet", name=P_B, device_id="g2")],  # zuletzt eingefuegt, liegt frueher
    ]
    L.recorder_bauen(db, zeilen)
    with open(db, "rb") as datei:
        vorher = hashlib.sha256(datei.read()).hexdigest()
    liste, fehler = versuch(K.lies_scans, db, J - 3600.0)
    soll = [e(math.nextafter(J - 3600.0, math.inf), P_B, "g2", "danach"), e(J - 200.0, P_B, "g2", "spaet"), e(J - 100.0, P_A, "g1", "t8"),
            e(J - 99.9997, H_A, "g1", "t6"), e(J - 20.0), e(J - 10.0)]
    check("6D lies_scans: nur tag_scanned (nicht state_changed, nicht tag_scanned_x), nach der Zeit geordnet (auch spaet eingefuegt), "
          "kaputtes JSON, JSON-Liste und null uebersprungen, ohne Daten ein leerer Eintrag", L.summe(liste) == L.summe(soll), str(fehler or liste))
    check("6D lies_scans: ein Scan genau auf dem Fensteranfang zaehlt nicht, eine Spur danach schon (\">\")",
          liste is not None and liste[0]["tag_id"] == "danach" and not any(x["tag_id"] == "grenze" for x in liste))
    check("6D lies_scans: Fehlendes wird \"\" (tag_id null, name \"\", ohne device_id), ts ist eine Gleitkommazahl",
          liste is not None and liste[-1] == {"ts": J - 10.0, "tag_id": "", "name": "", "device_id": ""}
          and all(type(x["ts"]) is float for x in liste))
    with open(db, "rb") as datei:
        nachher = hashlib.sha256(datei.read()).hexdigest()
    fehlt = os.path.join(ordner, "gibt_es_nicht.db")
    _, f_fehlt = versuch(K.lies_scans, fehlt, 0.0)
    check("6D lies_scans liest nur: die Datei bleibt byte-gleich; eine fehlende Datei wird nicht angelegt (sqlite3.OperationalError)",
          vorher == nachher and isinstance(f_fehlt, sqlite3.OperationalError) and not os.path.exists(fehlt), repr(f_fehlt))
    alle, _ = versuch(K.lies_scans, db, 0.0)
    check("6D lies_scans ab 0: alles im Recorder, auch der Scan auf dem Fensteranfang (7 Eintraege)", alle is not None and len(alle) == 7
          and alle[0]["tag_id"] == "grenze", str(alle and len(alle)))

    # ---------------------------------------------------------------------------------------------------------------
    # entdoppeln: die zwei Ereignisse eines HomeKey-Taps
    # ---------------------------------------------------------------------------------------------------------------
    def ent(liste):
        return versuch(K.entdoppeln, liste)[0]

    check("6D HomeKey-Tap: die Person zuerst bleibt, das Geraet 0,3 ms spaeter faellt weg",
          ent([e(100.0, P_A, "g1", "t8"), e(100.0003, H_A, "g1", "t6")]) == [e(100.0, P_A, "g1", "t8")])
    check("6D HomeKey-Tap: das Geraet zuerst wird durch die Person 0,3 ms spaeter ersetzt (mit deren Zeit und Kennung)",
          ent([e(100.0, H_A, "g1", "t6"), e(100.0003, P_A, "g1", "t8")]) == [e(100.0003, P_A, "g1", "t8")])
    knapp = math.nextafter(102.0, math.inf)
    check("6D Doppelfenster: genau 2,0 s ist derselbe Tap, 2,0 s und eine Spur sind zwei Taps",
          ent([e(100.0, H_A, "g1"), e(102.0, P_A, "g1")]) == [e(102.0, P_A, "g1")]
          and ent([e(100.0, H_A, "g1"), e(knapp, P_A, "g1")]) == [e(100.0, H_A, "g1"), e(knapp, P_A, "g1")])
    check("6D nur derselbe Leser: ein anderer Leser dazwischen trennt (verglichen wird nur mit dem letzten behaltenen); ohne device_id "
          "gilt \"\" als ein Leser",
          ent([e(100.0, P_A, "g1"), e(100.1, H_B, "g2"), e(100.2, H_A, "g1")]) == [e(100.0, P_A, "g1"), e(100.1, H_B, "g2"), e(100.2, H_A, "g1")]
          and ent([e(100.0, H_A, ""), e(100.5, P_B, "")]) == [e(100.5, P_B, "")])
    gross = ent([e(1.0, H_A, "g1"), e(1.1, "Testperson A - HomeKey (PERSON)", "g1"), e(10.0, H_A, "g1"), e(10.1, "x (pErSoN)", "g1"),
                 e(20.0, H_A, "g1"), e(20.1, "Testperson A Person", "g1"), e(30.0, H_A, "g1"), e(30.1, "Testperson A ( Person )", "g1")])
    check("6D Personen-Marke ohne Gross- und Kleinschreibung: \"(PERSON)\" und \"(pErSoN)\" gewinnen, \"Person\" ohne Klammern und "
          "\"( Person )\" nicht", gross is not None and [x["name"] for x in gross] == ["Testperson A - HomeKey (PERSON)", "x (pErSoN)", H_A, H_A],
          str(gross and [x["name"] for x in gross]))
    check("6D zwei Personen in einem Tap: die erste bleibt; Person, Geraet, Person: die erste Person bleibt",
          ent([e(1.0, P_A, "g1"), e(1.0003, P_B, "g1")]) == [e(1.0, P_A, "g1")]
          and ent([e(5.0, P_A, "g1"), e(5.0003, H_A, "g1"), e(5.5, P_B, "g1")]) == [e(5.0, P_A, "g1")])
    check("6D Abstand in beide Richtungen (abs): ein frueherer Scan desselben Lesers 1,5 s davor gehoert zum Tap",
          ent([e(10.0, H_A, "g1"), e(8.5, P_A, "g1")]) == [e(8.5, P_A, "g1")] and ent([e(10.0, H_A, "g1"), e(7.9, P_A, "g1")]) == [
              e(10.0, H_A, "g1"), e(7.9, P_A, "g1")])
    eingang = [e(1.0, H_A, "g1"), e(1.0003, P_A, "g1"), e(50.0, P_B, "g2")]
    kopie = json.dumps(eingang)
    aus = ent(eingang)
    check("6D entdoppeln kopiert: kein Ergebnis ist ein Eingang, der Eingang bleibt unveraendert",
          aus is not None and len(aus) == 2 and not any(a is x for a in aus for x in eingang) and json.dumps(eingang) == kopie)

    # ---------------------------------------------------------------------------------------------------------------
    # antwort: Leser, Reihenfolge, Grenze, Fehler
    # ---------------------------------------------------------------------------------------------------------------
    reg = L.Register([["g1", "Haustuer Probe", "Leser Probe 1"], ["g2", None, "Leser Probe 2"], ["g3", None, None], ["g4", "", "Leser Probe 4"],
                      ["g6", None, ""], ["", "Leer Probe", "Leer Probe"]])
    roh = [e(1.0, P_A, "g1", "a"), e(2.0, P_A, "g2", "b"), e(3.0, P_A, "g3", "c"), e(4.0, P_A, "g4", "d"), e(5.0, P_A, "g5", "e"),
           e(6.0, P_A, "g6", "f"), e(7.0, P_A, "", "g")]
    a, f = versuch(K.antwort, roh, reg, 0)
    leser = [x["reader"] for x in (a or {}).get("events", [])]
    check("6D Leser = name_by_user, sonst name, sonst \"\"; ein Geraet, das das Register nicht kennt, und eines ohne Namen geben \"\"",
          leser == ["", "", "", "Leser Probe 4", "", "Leser Probe 2", "Haustuer Probe"], str(f or leser))
    check("6D ohne device_id fragt die Antwort das Register nicht (auch wenn es eine leere Kennung kennt)",
          "" not in reg.abfragen and sorted(reg.abfragen) == ["g1", "g2", "g3", "g4", "g5", "g6"], str(reg.abfragen))
    a, f = versuch(K.antwort, [e(1.5, P_A, "g1", "x"), e(9.25, H_B, "g2", "y")], L.Register([["g1", None, "Leser Probe 1"]]), 20)
    check("6D Antwort: neueste zuerst, je Eintrag ts, name, reader, tag_id in dieser Reihenfolge, sonst nur \"events\"",
          L.summe(a) == L.summe({"events": [{"ts": 9.25, "name": H_B, "reader": "", "tag_id": "y"},
                                            {"ts": 1.5, "name": P_A, "reader": "Leser Probe 1", "tag_id": "x"}]}), str(f or a))
    viele = [e(float(i), P_A, f"g{i % 7}", f"t{i}") for i in range(10)]
    ts = {g: [x["ts"] for x in (versuch(K.antwort, viele, L.Register([]), g)[0] or {}).get("events", [])] for g in (1, 3, 0, -1, 10, 11)}
    check("6D Grenze schneidet nach dem Sortieren (die neuesten bleiben); 0 und -1 heissen ohne Grenze; mehr als da ist schadet nicht",
          ts[1] == [9.0] and ts[3] == [9.0, 8.0, 7.0] and ts[0] == ts[-1] == [float(i) for i in range(9, -1, -1)] and ts[10] == ts[11] == ts[0],
          str(ts))
    gleich = [e(5.0, P_A, "g1", "erst"), e(5.0, P_B, "g2", "dann"), e(4.0, P_A, "g3", "vorher")]
    a, _ = versuch(K.antwort, gleich, L.Register([]), 20)
    check("6D gleiche Zeit: die Reihenfolge des Lesens bleibt (stabil sortiert, auch umgekehrt)",
          a is not None and [x["tag_id"] for x in a["events"]] == ["erst", "dann", "vorher"], str(a))
    LOG.zeilen = []
    a, f = versuch(K.antwort, sqlite3.OperationalError("database is locked"), L.Register([]), 20)
    check("6D Fehlerantwort statt leerer Liste: ein sqlite3.Error gibt {\"events\": [], \"error\": Text} und eine Warnung mit dem Fehler",
          a == {"events": [], "error": "database is locked"}
          and LOG.zeilen == [["WARNING", "Zutrittsprotokoll nicht lesbar: %s", ["database is locked"]]], str((a, f, LOG.zeilen)))
    a, f = versuch(K.antwort, sqlite3.DatabaseError("file is not a database"), L.Register([]), 20)
    check("6D auch sqlite3.DatabaseError (keine Datenbank) ist ein Lesefehler mit Fehlerantwort",
          a == {"events": [], "error": "file is not a database"}, str((a, f)))
    LOG.zeilen = []
    fremd = ValueError("could not convert string to float: 'x'")
    a, f = versuch(K.antwort, fremd, L.Register([]), 20)
    check("6D jede andere Ausnahme des Lesens geht weiter wie in FOXcore am await (dasselbe Objekt), ohne Warnung",
          a is None and f is fremd and LOG.zeilen == [], str((a, f, LOG.zeilen)))

    # ---------------------------------------------------------------------------------------------------------------
    # Der Dienst, zusammengesetzt wie im Kern beschrieben (fenster_beginn, lies_scans, antwort)
    # ---------------------------------------------------------------------------------------------------------------
    kaputt = os.path.join(ordner, "kaputt.db")
    L.recorder_bauen(kaputt, {"_art": "kaputt", "bytes": "00" * 64 + "ff" * 512})
    leer = os.path.join(ordner, "ohne.db")
    L.recorder_bauen(leer, {"_art": "ohne_tabellen"})
    antw = [versuch(L.dienst, K, p, L.Register([]), 24, 20, J)[0] for p in (fehlt, kaputt, leer)]
    check("6D Dienst: fehlende Datei, kaputte Datei und Datei ohne Tabellen geben je die Fehlerantwort mit SQLites Text",
          antw == [{"events": [], "error": "unable to open database file"}, {"events": [], "error": "file is not a database"},
                   {"events": [], "error": "no such table: events"}], str(antw))
    db2 = os.path.join(ordner, "b.db")
    L.recorder_bauen(db2, [[J - 7200.0, "tag_scanned", js(tag_id="t6", name=H_A, device_id="g1")],
                           [J - 7199.9997, "tag_scanned", js(tag_id="t8", name=P_A, device_id="g1")],
                           [J - 3000.0, "tag_scanned", js(tag_id="u8", name=P_B, device_id="g2")],
                           [J - 2999.9997, "tag_scanned", js(tag_id="u6", name=H_B, device_id="g2")],
                           [J - 90000.0, "tag_scanned", js(tag_id="alt", name=P_A, device_id="g1")],
                           [J - 60.0, "tag_scanned", js(tag_id="t8", name=P_A, device_id="g3")]])
    a, f = versuch(L.dienst, K, db2, L.Register([["g1", "Eingang Probe", "Leser Probe 1"], ["g2", None, "Leser Probe 2"]]), 24, 20, J)
    check("6D Dienst Ende zu Ende: drei Taps in 24 h an drei Lesern (einer ohne Registereintrag), der Tap von gestern faellt heraus",
          L.summe(a) == L.summe({"events": [{"ts": J - 60.0, "name": P_A, "reader": "", "tag_id": "t8"},
                                            {"ts": J - 3000.0, "name": P_B, "reader": "Leser Probe 2", "tag_id": "u8"},
                                            {"ts": J - 7199.9997, "name": P_A, "reader": "Eingang Probe", "tag_id": "t8"}]}), str(f or a))


def teil_b(ordner: str) -> None:
    with gzip.open(FAELLE, "rt", encoding="utf-8") as datei:
        daten = json.load(datei)
    meta, faelle = daten["meta"], daten["faelle"]
    check("6D Gegenprobe: die Faelle nennen FOXcores Commit und Pruefsumme, die Fassung des Erzeugers, HA 2026.10.4 mit Schema 53, HAs "
          "Schema wortgleich zu SCHEMA_SQL und 0 Abweichungen beim Schreiben",
          meta.get("commit") == "6fb9aec" and meta.get("foxcore_sha256", "").startswith("6c2a4e32762310f2") and meta.get("erzeuger") == L.ERZEUGER
          and meta.get("ha_version") == "2026.10.4" and meta.get("ha_schema") == 53 and meta.get("schema_sql") == list(L.SCHEMA_SQL)
          and meta.get("abweichungen") == 0, str({k: v for k, v in meta.items() if k != "schema_sql"}))
    zufall = {"laeufe": 0, "aufrufe": 0, "falsch": []}
    kurz_alle = []
    for nr, fall in enumerate(faelle):
        sub = os.path.join(ordner, f"b{nr:03d}")
        os.makedirs(sub)
        db = os.path.join(sub, "home-assistant_v2.db")
        L.recorder_bauen(db, fall["recorder"])
        falsch = []
        for a in fall["aufrufe"]:
            LOG.zeilen = []
            erg = L.ergebnis(L.dienst, K, db, L.Register(fall["register"]), a["stunden"], a["grenze"], a["jetzt"])
            if L.summe(erg) != a["erwartet"] or L.summe(LOG.zeilen) != a["log"]:
                falsch.append(f"Aufruf {a['stunden']!r}/{a['grenze']!r}: FOXcore {a['kurz']}, FOXhome {L.kurz(erg)}")
            kurz_alle.append((fall["name"], a))
        for fn in fall["funktionen"]:
            if fn["fn"] == "lies_scans":
                erg = L.ergebnis(K.lies_scans, db, fn["seit"])
            else:
                vorher = L.summe(fn["roh"])
                erg = L.ergebnis(L.entdoppeln_mit_kopien, K.entdoppeln, fn["roh"])
                erg.append(L.summe(fn["roh"]) == vorher)
            if L.summe(erg) != fn["erwartet"]:
                falsch.append(f"{fn['fn']}: FOXhome {L.kurz(erg)}")
        if fall["name"].startswith("zufall_"):
            zufall["laeufe"] += 1
            zufall["aufrufe"] += len(fall["aufrufe"])
            zufall["falsch"] += [f"{fall['name']}: {x}" for x in falsch]
        else:
            check(f"6D Gegenprobe {fall['name']}: {len(fall['aufrufe'])} Aufrufe und {len(fall['funktionen'])} Funktionsaufrufe wie FOXcore",
                  not falsch and fall["aufrufe"], "; ".join(falsch[:2]))
    check(f"6D Gegenprobe Zufall: {zufall['laeufe']} Laeufe mit {zufall['aufrufe']} Aufrufen, jeder wie FOXcore",
          not zufall["falsch"] and zufall["laeufe"] >= 30, "; ".join(zufall["falsch"][:2]))
    kurz = [a["kurz"] for _, a in kurz_alle]
    fehlerantworten = {n for n, a in kurz_alle if a["kurz"].get("error")}
    ausnahmen = {a["kurz"].get("ausnahme") for _, a in kurz_alle} - {None}
    schnitt = sum(1 for _, a in kurz_alle if isinstance(a["grenze"], int) and not isinstance(a["grenze"], bool) and a["grenze"] > 0
                  and a["kurz"].get("events") == a["grenze"])
    namen = {f["name"] for f in faelle}
    check("6D die Faelle treffen Fehlerantworten (fehlende, kaputte, leere Datei, ohne Tabellen), weitergereichte Ausnahmen (TypeError, "
          "ValueError, AttributeError), die Grenze und jede Szene der Regeln",
          {"fehler_datei_fehlt", "fehler_kaputt", "fehler_leere_datei", "fehler_ohne_tabellen"} <= fehlerantworten
          and {"TypeError", "ValueError", "AttributeError"} <= ausnahmen and schnitt >= 20 and len(kurz) >= 250
          and {"doppel_person_zuerst", "doppel_person_zuletzt", "doppel_genau_2s", "doppel_knapp_ueber_2s", "mehrere_leser", "ohne_device_id",
               "kaputtes_json", "json_ohne_dict", "leerer_name", "person_schreibweisen", "fenstergrenze", "andere_ereignistypen",
               "grenzen_1_20_200", "stunden_005_01_24_720", "register_formen"} <= namen,
          str((sorted(fehlerantworten), sorted(ausnahmen), schnitt, len(kurz))))
    register = {z[0]: z for f in faelle for z in f["register"]}
    arten = {"nbu": 0, "name": 0, "keins": 0, "unbekannt": 0}
    for z in register.values():
        arten["unbekannt" if len(z) == 2 else "nbu" if z[1] else "name" if z[2] else "keins"] += 1
    check("6D HAs Register in den Faellen: Geraete mit name_by_user, nur mit name, ohne beides und unbekannte Kennungen",
          min(arten.values()) >= 5, str(arten))
    namen_reg = {x for z in register.values() if len(z) == 3 for x in z[1:] if x}
    namen_scan = set()
    for f in faelle:
        for z in f["recorder"] if isinstance(f["recorder"], list) else []:
            roh_daten = bytes.fromhex(z[2]["_bytes"]) if isinstance(z[2], dict) and "_bytes" in z[2] else z[2]
            try:
                w = json.loads(roh_daten) if isinstance(roh_daten, (str, bytes)) else None
            except ValueError:
                w = None
            if isinstance(w, dict) and isinstance(w.get("name"), str):
                namen_scan.add(w["name"])
    fremd = sorted(n for n in namen_scan if not re.fullmatch(r"(Testperson .*|Probe-Chip|)", n))
    fremd += sorted(n for n in namen_reg if not re.search(r"Probe|Teil|Haupt|Nutzer", n))
    check("6D die Faelle tragen nur erfundene Namen: jeder gescannte Name \"Testperson ...\" oder \"Probe-Chip\", jeder Name im Register mit "
          "\"Probe\", \"Teil\", \"Haupt\" oder \"Nutzer\"", not fremd and len(namen_scan) >= 20 and len(namen_reg) >= 20, str(fremd[:5]))


def main() -> int:
    ordner = tempfile.mkdtemp(prefix="test_zutritte_")
    try:
        teil_a(ordner)
        if not _pfad.OEFFENTLICH:  # die Gegenprobe mit echten Zustaenden bleibt privat (Stufe 6c)
            teil_b(ordner)
    finally:
        shutil.rmtree(ordner, ignore_errors=True)
    print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
