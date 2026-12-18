"""Gemeinsam fuer tests/test_geraete_meldungen.py und werkzeuge/geraete_meldungen_gegenprobe.py (Baustein 5b, FOXplugs' Meldungen).

Ein Szenario ist ein Drehbuch fuer die 10 Automationen: die Konfiguration (als JSON), die Sonnenuntergaenge, der Anfang (FOXplugs'
Status, Dosen, Speicherladen, Merker, last_triggered von "anbieten") und Schritte mit Zeit:
  [t, "geraete", devices|None]          FOXplugs' Status (Attribut devices; None: unavailable ohne Attribute)
  [t, "dose", entity_id, zustand]       eine Dose
  [t, "speicherladen", attribute|None]  die Projektion Speicherladen
  [t, "ereignis", typ, daten, benutzer] ein Ereignis auf dem Bus (benutzer = context.user_id)
  [t, "merker", merker, wert]           jemand anders setzt einen Merker
  [t, "stopp"] / [t, "start"]           HA haelt an / ist gestartet (Startjobs, dann EVENT_HOMEASSISTANT_STARTED)
HA startet zu "start" des Szenarios. `kern_fahren` faehrt es durch den Kern (kern/geraete_meldungen.py), werkzeuge/geraete_meldungen_ha.py
durch HA 2026.10.4 selbst; `vergleich` legt beide nebeneinander.

Datenschutz: Handys, Benutzer, Namen und Geraete-Kennungen der Knopf-Automation stehen hier nur als Platzhalter (P_*).
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, replace
from itertools import zip_longest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _pfad  # noqa: E402

M = _pfad.kern_modul("geraete_meldungen")

P_HANDY = ("notify.mobile_app_handy_1", "notify.mobile_app_handy_2")
P_BENUTZER = ("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa1", "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb2")  # riegel: erlaubt (erfundene Kennung)
P_NAME = ("Person 1", "Person 2")
P_GERAET = ("00000000-0000-4000-8000-00000000000A", "00000000-0000-4000-8000-00000000000B")
TABLETS = ("media_player.probe_tab_xxl_14", "media_player.probe_tab_buero", "media_player.probe_tab_bad_eg", "media_player.probe_tab_klingel")
SPRACHDIENST = "tts.probe_home_assistant_cloud"

SP, WM1, WM2, TR2 = "switch.probe_kuche_spulmaschine", "switch.probe_0000_waschmaschine_1", "switch.probe_000_waschmaschine_2", "switch.probe_0000_trockner_2"


def konfig_anlage(handys=P_HANDY) -> "M.Konfiguration":
    """Die 10 Automationen der Anlage (Eingaben wie ha_config_get_automation sie am 02.12.2026 zeigte), Handys und Personen als
    Platzhalter."""
    F = M.Fertigmeldung
    S = M.Sperrbildschirm
    fertig = (
        F("automation.probe_spulmaschine_fertigmeldung", SP, handys, TABLETS, SPRACHDIENST, "Die Spülmaschine ist fertig",
          "Die Spülmaschine ist fertig! 🍽️ Bitte ausräumen."),
        F("automation.probe_wm1", WM1, handys, TABLETS, SPRACHDIENST, "Die Waschmaschine 1 ist fertig",
          "Die Wäsche in der Waschmaschine 1 ist fertig! 🧺"),
        F("automation.probe_waschmaschine_2_fertigmeldung", WM2, handys, TABLETS, SPRACHDIENST, "Die Waschmaschine 2 ist fertig",
          "Die Wäsche in der Waschmaschine 2 ist fertig! 🧺"),
        F("automation.probe_trockner2", TR2, handys, TABLETS, SPRACHDIENST, "Der Trockner ist fertig", "Die Wäsche im Trockner 2 ist fertig! 🧺"),
    )
    sperr = (
        S("automation.probe_spulmaschine_fortschritt_auf_dem_sperrbildschirm", SP, "foxplugs_live_spuelmaschine",
          "input_text.foxplugs_sperrbildschirm_spulmaschine", handys, "mdi:dishwasher", "Spülmaschine"),
        S("automation.probe_trockner_2_fortschritt_auf_dem_sperrbildschirm", TR2, "foxplugs_live_trockner_2",
          "input_text.foxplugs_sperrbildschirm_trockner_2", handys, "mdi:tumble-dryer", "Trockner 2"),
        S("automation.probe_waschmaschine_1_fortschritt_auf_dem_sperrbildschirm", WM1, "foxplugs_live_waschmaschine_1",
          "input_text.foxplugs_sperrbildschirm_waschmaschine_1", handys, "mdi:washing-machine", "Waschmaschine 1"),
        S("automation.probe_waschmaschine_2_fortschritt_auf_dem_sperrbildschirm", WM2, "foxplugs_live_waschmaschine_2",
          "input_text.foxplugs_sperrbildschirm_waschmaschine_2", handys, "mdi:washing-machine", "Waschmaschine 2"),
    )
    sonne = M.SonneMorgen(
        "automation.foxplugs_sonne_morgen_waesche_und_spuelen_anbieten", "automation.foxplugs_sonne_morgen_knopf", tuple(P_HANDY),
        (M.Maschine(SP, "FOXPLUGS_SONNE_SPUELMASCHINE", "Spuelmaschine", "sp-05", "Spuelmaschine"),
         M.Maschine(WM1, "FOXPLUGS_SONNE_WM1", "Waschmaschine 1", "wm1-05", "Waschmaschine 1"),
         M.Maschine(WM2, "FOXPLUGS_SONNE_WM2", "Waschmaschine 2", "wm2-04", "Waschmaschine 2")),
        (M.Person(P_BENUTZER[0], P_NAME[0], P_HANDY[0]), M.Person(P_BENUTZER[1], P_NAME[1], P_HANDY[1])),
        ((P_GERAET[0], P_BENUTZER[0]), (P_GERAET[1], P_BENUTZER[1])))
    return M.Konfiguration(fertig, sperr, sonne)


def konfig_als_json(k) -> dict:
    return json.loads(json.dumps(asdict(k)))


def konfig_aus_json(d: dict) -> "M.Konfiguration":
    def tupel(x):
        return tuple(tupel(y) for y in x) if isinstance(x, list) else x

    fertig = tuple(M.Fertigmeldung(**{k: tupel(v) for k, v in f.items()}) for f in d.get("fertig") or ())
    sperr = tuple(M.Sperrbildschirm(**{k: tupel(v) for k, v in s.items()}) for s in d.get("sperr") or ())
    so = d.get("sonne")
    sonne = None
    if so:
        werte = {k: tupel(v) for k, v in so.items() if k not in ("maschinen", "personen")}
        sonne = M.SonneMorgen(maschinen=tuple(M.Maschine(**m) for m in so["maschinen"]),
                              personen=tuple(M.Person(**p) for p in so.get("personen") or ()), **werte)
    return M.Konfiguration(fertig, sperr, sonne)


# --------------------------------------------------------------------------------------------------------------
# FOXplugs' Geraeteliste auf das kuerzen, was die Automationen lesen
# --------------------------------------------------------------------------------------------------------------
GERAET_FELDER = ("device_key", "name", "state", "lage", "programme")
LAGE_FELDER = ("laeuft_seit", "zustand", "nachlauf", "programm_id", "programm_name", "dauer_quelle", "ende_erwartet", "stufe_text",
               "start_geplant", "betriebsart", "stufe", "sonne_morgen_tag")
PROGRAMM_FELDER = ("id", "name", "gelernt_von_min", "gelernt_bis_min", "gelernte_zyklen", "dauer_min_von", "dauer_min_bis")


def geraete_kurz(devices):
    """Nur die Felder, die eine der 10 Automationen liest (die Reihenfolge bleibt). Die Gegenprobe faehrt HA und den Kern mit
    derselben gekuerzten Liste; FOXplugs' uebrige Felder sind Text, Zahlen, Wahrheitswerte und None (literal_eval liest sie
    zurueck) und aendern an den Vorlagen nichts."""
    if not isinstance(devices, list):
        return devices
    aus = []
    for g in devices:
        if not isinstance(g, dict):
            aus.append(g)
            continue
        h = {k: g[k] for k in GERAET_FELDER if k in g}
        if isinstance(h.get("lage"), dict):
            h["lage"] = {k: h["lage"][k] for k in LAGE_FELDER if k in h["lage"]}
        if isinstance(h.get("programme"), list):
            h["programme"] = [{k: p[k] for k in PROGRAMM_FELDER if k in p} if isinstance(p, dict) else p for p in h["programme"]]
        aus.append(h)
    return aus


# --------------------------------------------------------------------------------------------------------------
# Ein Szenario durch den Kern
# --------------------------------------------------------------------------------------------------------------
def schritte_ordnen(sz: dict) -> list:
    """Der Start des Szenarios zuerst, dann die Schritte nach Zeit (gleiche Zeiten in ihrer Reihenfolge). Kein Schritt darf genau
    auf einen Start fallen: In HA haengen sich die Ausloeser in Startjobs an, die erst nach Eingaben derselben Zeit fertig sind.
    "anfang": "anhaengen" (Nachrechnen: HA lief schon) haengt die Ausloeser an, ohne dass "homeassistant start" feuert."""
    alle = [[sz["start"], sz.get("anfang_art", "start")]] + [s for _, s in sorted(enumerate(sz["schritte"]), key=lambda x: (x[1][0], x[0]))]
    starts = [s[0] for s in alle if s[1] == "start"]
    for s in alle:
        if s[1] != "start" and any(abs(s[0] - t) < 1e-3 for t in starts):
            raise ValueError(f"{sz.get('name')}: Schritt {s[1]} faellt auf einen Start ({s[0]})")
        if s[0] < sz["start"]:
            raise ValueError(f"{sz.get('name')}: Schritt {s[1]} liegt vor dem Start von HA ({s[0]})")
    return alle


def kern_fahren(sz: dict) -> dict:
    K = M
    konfig = konfig_aus_json(sz["konfig"])
    a = sz.get("anfang") or {}
    q = K.Quellen(jetzt=sz["start"], konfig=konfig, geraete=a.get("geraete"), dosen=dict(a.get("dosen") or {}),
                  speicherladen=a.get("speicherladen"), sonnenuntergaenge=tuple(sz.get("sonne") or ()))
    z = K.Zustand(merker=tuple(sorted((a.get("merker") or {}).items())), zuletzt=a.get("zuletzt"), bereit=False)
    aufrufe, laeufe, spur = [], [], []
    stand = {"z": z, "q": q}

    def lauf(e, t):
        r = K.schritt(stand["z"], replace(stand["q"], jetzt=t), e)
        stand["z"] = r.zustand
        aufrufe.extend(r.aufrufe)
        laeufe.extend(r.laeufe)
        spur.extend(r.spur)

    def bis(t):
        for _ in range(100000):
            nt = K.naechster_termin(stand["z"])
            if nt is None or nt > t:
                return
            lauf(K.Ereignis("zeit"), nt)
        raise RuntimeError("Termine laufen nicht ab")

    for s in schritte_ordnen(sz):
        t, art = s[0], s[1]
        bis(t)
        if art == "geraete":
            stand["q"] = replace(stand["q"], geraete=s[2])
            lauf(K.Ereignis("wechsel"), t)
        elif art == "dose":
            dosen = dict(stand["q"].dosen)
            if s[3] is None:
                dosen.pop(s[2], None)
            else:
                dosen[s[2]] = s[3]
            stand["q"] = replace(stand["q"], dosen=dosen)
        elif art == "speicherladen":
            stand["q"] = replace(stand["q"], speicherladen=s[2])
        elif art == "ereignis":
            lauf(K.Ereignis("ereignis", typ=s[2], daten=s[3], benutzer=s[4] if len(s) > 4 else None), t)
        elif art == "merker":  # input_text.set_value von aussen: ausserhalb der Laenge warnt HA nur, der Merker bleibt
            grenzen = next(((x.merker_min, x.merker_max) for x in konfig.sperr if x.merker == s[2]), (0, 100))
            if grenzen[0] <= len(str(s[3])) <= grenzen[1]:
                lauf(K.Ereignis("helfer", quelle=s[2], wert=s[3]), t)
        elif art in ("stopp", "start", "anhaengen"):
            lauf(K.Ereignis(art), t)
        else:
            raise ValueError(art)
    bis(sz["ende"])
    return {"aufrufe": [[x.zeit, x.automation, x.domain, x.dienst, json.loads(x.daten)] for x in aufrufe],
            "laeufe": [[x.zeit, x.automation, x.ausloeser] for x in laeufe], "merker": dict(stand["z"].merker), "spur": spur}


# --------------------------------------------------------------------------------------------------------------
# Vergleich
# --------------------------------------------------------------------------------------------------------------
ZEIT_S = 0.002  # beide rechnen mit gestellter Uhr; Zeiten weichen nur im Rundungsfehler ab

# 0.22.3 (18.12.2026): Die Meldungen des Kerns sagen FOXdev, wo die Blueprints und die beiden Automationen "Sonne morgen" (und mit ihnen
# HA in den gespeicherten Gegenproben und der Recorder) FOXplugs sagen. Vor dem Vergleich bildet wie_blueprint genau diese Stuecke des
# Kerns auf ihren Wortlaut zurueck (wie tests/_wortlaut_foxcore.py fuer FOXcore): jedes ein ganzer Satzteil, der Kopf eines
# Sperrbildschirms ohne Titel und Namen nur als ganzer Text. Sonst bleibt alles, wie es ist; aendert sich ein Text weiter, faellt er auf.
BLUEPRINT_PAARE = (
    ("FOXdev zählt sie als mit im Trockner", "FOXplugs zählt sie als mit im Trockner"),
    ("Du startest, FOXdev haelt den Lauf", "Du startest, FOXplugs haelt den Lauf"),
    ("jetzt an der Maschine starten. FOXdev haelt den Lauf", "jetzt an der Maschine starten. FOXplugs haelt den Lauf"),
    ("der Lauf ist schon gestartet; FOXdev legt ihn", "der Lauf ist schon gestartet; FOXplugs legt ihn"),
)
BLUEPRINT_GANZ = {"FOXdev": "FOXplugs"}


def wie_blueprint(x):
    """Der Inhalt eines Aufrufs des Kerns im Wortlaut der Blueprints (BLUEPRINT_PAARE); Art und Reihenfolge der Schluessel bleiben."""
    if isinstance(x, str):
        if x in BLUEPRINT_GANZ:
            return BLUEPRINT_GANZ[x]
        for neu, alt in BLUEPRINT_PAARE:
            if neu in x:
                x = x.replace(neu, alt)
        return x
    if isinstance(x, dict):
        return {k: wie_blueprint(v) for k, v in x.items()}
    if isinstance(x, list):
        return [wie_blueprint(v) for v in x]
    if isinstance(x, tuple):
        return tuple(wie_blueprint(v) for v in x)
    return x


def vergleich(ha: dict, kern: dict, basen=()) -> dict:
    """Jeder Aufruf: je Automation in Reihenfolge, gleiche Zeit (auf ZEIT_S), gleicher Dienst, gleiche Daten (Typen und Reihenfolge
    der Schluessel wie in HA). Dazu die Laeufe (automation_triggered: Zeit je Automation) und die Merker am Ende."""
    def je_aut(liste, i):
        aus = {}
        for x in liste:
            aus.setdefault(x[i], []).append(x)
        return aus

    gleich, abw = 0, []
    ha_a, ke_a = je_aut(ha["aufrufe"], 1), je_aut(kern["aufrufe"], 1)
    for aut in sorted(set(ha_a) | set(ke_a), key=str):
        for h, k in zip_longest(ha_a.get(aut, []), ke_a.get(aut, [])):
            if h is not None and k is not None and abs(h[0] - k[0]) <= ZEIT_S and h[2:4] == k[2:4] \
                    and M.gleich_wie_ha(wie_blueprint(k[4]), h[4], tuple(basen)):
                gleich += 1
            else:
                abw.append({"automation": aut, "ha": h, "kern": k})
    l_gleich, l_abw = 0, []
    ha_l, ke_l = je_aut(ha["laeufe"], 1), je_aut(kern["laeufe"], 1)
    for aut in sorted(set(ha_l) | set(ke_l), key=str):
        for h, k in zip_longest(ha_l.get(aut, []), ke_l.get(aut, [])):
            if h is not None and k is not None and abs(h[0] - k[0]) <= ZEIT_S:
                l_gleich += 1
            else:
                l_abw.append({"automation": aut, "ha": h, "kern": k})
    m_abw = {n: (ha["merker"].get(n), kern["merker"].get(n, "")) for n in sorted(set(ha["merker"]) | set(kern["merker"]))
             if (ha["merker"].get(n) or "") != (kern["merker"].get(n) or "")}
    return {"gleich": gleich, "abweichungen": abw, "laeufe_gleich": l_gleich, "laeufe_abweichungen": l_abw, "merker_abweichungen": m_abw,
            "ha": len(ha["aufrufe"]), "kern": len(kern["aufrufe"])}
