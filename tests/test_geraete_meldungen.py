"""Pruefungen fuer FOXplugs' Meldungen als Kern (Baustein 5b, kern/geraete_meldungen.py). Laeuft ohne Home Assistant.

Zwei Teile:
- Regeln einzeln, mit von Hand gerechneten Erwartungen (Texte, Kennungen, Zeiten wie HA sie schreibt und rechnet).
- Die Konfiguration als Daten fuer FOXhomes eigenen Speicher (KD, Stufe 2d der Gliederung, Schritt 7): hin und zurueck genau, zurueck
  streng nach den Typen der Felder.
- Die Gegenprobe gegen HA 2026.10.4 selbst (werkzeuge/geraete_meldungen_gegenprobe.py, gespeichert in
  tests/geraete_meldungen_faelle/gegenprobe_2026-12-02.json.gz): jedes Szenario noch einmal durch den Kern, jeder Aufruf, jeder Lauf
  und die Merker muessen gleich sein. Szenen und Zufallslaeufe erzeugt der Code neu (ihr Abdruck muss stimmen), die FOXplugs-Faelle
  stehen ganz im Fall.

Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_geraete_meldungen.py
"""
from __future__ import annotations

import gzip
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _geraete_meldungen_lauf as GL  # noqa: E402
import _geraete_meldungen_szenen as SZ  # noqa: E402
import _pfad  # noqa: E402

M = GL.M
ZAHL = 0
FEHLER = []
FAELLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "geraete_meldungen_faelle", "gegenprobe_2026-12-02.json.gz")


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{str(detail)[:900]}]" if detail else ""))


H1, H2 = GL.P_HANDY
SP, WM1, WM2, TR2 = GL.SP, GL.WM1, GL.WM2, GL.TR2
A_SP_F, A_WM1_F = "automation.probe_spulmaschine_fertigmeldung", "automation.probe_wm1"
A_SP_S = "automation.probe_spulmaschine_fortschritt_auf_dem_sperrbildschirm"
A_TR_S = "automation.probe_trockner_2_fortschritt_auf_dem_sperrbildschirm"
A_WM1_S = "automation.probe_waschmaschine_1_fortschritt_auf_dem_sperrbildschirm"
A_AN, A_KN = "automation.foxplugs_sonne_morgen_waesche_und_spuelen_anbieten", "automation.foxplugs_sonne_morgen_knopf"
M_SP, M_TR, M_WM1 = ("input_text.foxplugs_sperrbildschirm_spulmaschine", "input_text.foxplugs_sperrbildschirm_trockner_2",
                     "input_text.foxplugs_sperrbildschirm_waschmaschine_1")
FRUEH, FERTIG, KETTE, KNOPF = "foxcore_foxplugs_ende_erkannt", "foxcore_foxplugs_fertig", "foxcore_foxplugs_trocknen", "mobile_app_notification_action"
ts, iso, Bau = SZ.ts, SZ.iso, SZ.Bau
FREI = [SZ.geraet(k) for k in SZ.GERAETE]


def fahre(b) -> dict:
    sz = b.fertig() if isinstance(b, Bau) else b
    return GL.kern_fahren(sz)


def von(r, aut, ab=None, bis=None):
    return [a for a in r["aufrufe"] if a[1] == aut and (ab is None or a[0] >= ab) and (bis is None or a[0] <= bis)]


def kurz(aufrufe):
    """[(Sekunden ab t, Dienst, Daten)] fuer Vergleiche."""
    return [(a[2] + "." + a[3], a[4]) for a in aufrufe]


def nah(a, b, eps=0.01):
    return abs(a - b) <= eps


# --------------------------------------------------------------------------------------------------------------
# M13/N04 Fertigmeldung: frueh, fertig, Ansage, Zusatz, Ruecknahme, Kette
# --------------------------------------------------------------------------------------------------------------
t0 = ts(2026, 11, 20, 10, 0)
b = Bau("f1", t0)
b.ereignis(t0 + 60, FRUEH, {"device_key": SP, "erkannt": True, "programm_name": "auto 45-65", "dauer_min": 58.5})
b.ereignis(t0 + 120, FERTIG, {"device_key": SP, "frueh_gemeldet": True, "programm_name": "auto 45-65", "dauer_min": 61.2})
b.ereignis(t0 + 180, FERTIG, {"device_key": SP, "frueh_gemeldet": False, "programm_name": "1h 65", "dauer_min": 59.5})
b.ereignis(t0 + 240, FERTIG, {"device_key": WM1, "programm_name": "Mix 30", "dauer_min": 0.4999})
r = fahre(b)
TEXT = "Die Spülmaschine ist fertig! 🍽️ Bitte ausräumen."
TTS = ("tts.speak", {"cache": True, "media_player_entity_id": list(GL.TABLETS), "message": "Die Spülmaschine ist fertig",
                     "entity_id": ["tts.probe_home_assistant_cloud"]})
erw = [TTS, ("notify.mobile_app_handy_1", {"message": TEXT + " (auto 45-65, 58 min)", "data": {"tag": "foxplugs_fertig_probe_kuche_spulmaschine"}}),
       ("notify.mobile_app_handy_2", {"message": TEXT + " (auto 45-65, 58 min)", "data": {"tag": "foxplugs_fertig_probe_kuche_spulmaschine"}})]
check("M13 frueh (Ende erkannt) um 10:01: zuerst die Ansage, dann beide Handys, Zusatz \"(Programm, 58 min)\" mit HAs round (58,5 -> 58)",
      kurz(von(r, A_SP_F, t0 + 59, t0 + 61)) == erw, kurz(von(r, A_SP_F, t0 + 59, t0 + 61)))
check("M13 fertig mit frueh_gemeldet: kein zweites Mal (der Lauf zaehlt, Aufrufe keine)",
      von(r, A_SP_F, t0 + 119, t0 + 121) == [] and any(l[1] == A_SP_F and nah(l[0], t0 + 120) for l in r["laeufe"]))
check("M13 fertig ohne fruehe Meldung: gemeldet, 59,5 -> 60 min (gerade Zahl)",
      [x[1]["message"] for x in kurz(von(r, A_SP_F, t0 + 179, t0 + 181))[1:]] == [TEXT + " (1h 65, 60 min)"] * 2)
check("M13 0,4999 min gibt \"0 min\"; die Waschmaschine meldet mit ihrem Text und tag",
      kurz(von(r, A_WM1_F))[1:] == [("notify.mobile_app_handy_1", {"message": "Die Wäsche in der Waschmaschine 1 ist fertig! 🧺 (Mix 30, 0 min)",
                                                                   "data": {"tag": "foxplugs_fertig_probe_0000_waschmaschine_1"}}),
                                    ("notify.mobile_app_handy_2", {"message": "Die Wäsche in der Waschmaschine 1 ist fertig! 🧺 (Mix 30, 0 min)",
                                                                   "data": {"tag": "foxplugs_fertig_probe_0000_waschmaschine_1"}})])
check("M13 die Meldung kommt im selben Augenblick wie das Ereignis (kein Warten)", all(nah(a[0], t0 + 60, 1e-3) for a in von(r, A_SP_F, t0 + 59, t0 + 61)))

b = Bau("f2", ts(2026, 11, 20, 6, 0))
for t, d in ((ts(2026, 11, 20, 6, 59, 59) + 0.9, SP), (ts(2026, 11, 20, 7, 0, 0), WM1), (ts(2026, 11, 20, 21, 59, 59) + 0.999, SP),
             (ts(2026, 11, 20, 22, 0, 0), WM1)):
    b.ereignis(t, FERTIG, {"device_key": d})
r = fahre(b)
dienste = [[a[2] for a in r["aufrufe"] if nah(a[0], t, 1e-4)] for t in (ts(2026, 11, 20, 6, 59, 59) + 0.9, ts(2026, 11, 20, 7, 0, 0),
                                                                      ts(2026, 11, 20, 21, 59, 59) + 0.999, ts(2026, 11, 20, 22, 0, 0))]
check("M13 Ansage nur von 07:00:00 bis vor 22:00:00 (06:59:59,9 und 22:00:00 nur Handys), ohne Programm kein Zusatz",
      dienste == [["notify", "notify"], ["tts", "notify", "notify"], ["tts", "notify", "notify"], ["notify", "notify"]]
      and r["aufrufe"][0][4] == {"message": TEXT, "data": {"tag": "foxplugs_fertig_probe_kuche_spulmaschine"}}, dienste)

b = Bau("f3", t0)
b.ereignis(t0 + 10, FRUEH, {"device_key": SP, "erkannt": False})
b.ereignis(t0 + 20, FERTIG, {"device_key": SP, "trocknen": "tr2-01", "programm_name": "1h 65", "dauer_min": 60})
b.ereignis(t0 + 30, FERTIG, {"device_key": SP, "naechste_ladung": False})
b.ereignis(t0 + 40, FERTIG, {"device_key": SP, "trocknen": None, "naechste_ladung": None, "programm_name": ""})
b.ereignis(t0 + 50, FRUEH, {"device_key": SP, "programm_name": "1h 65", "dauer_min": None})
b.ereignis(t0 + 60, FERTIG, {"device_key": "switch.anderes"})
b.ereignis(t0 + 70, FERTIG, {"geraet": SP})
r = fahre(b)
check("M13 Ruecknahme (erkannt false): die fruehe Meldung raeumen, keine Ansage",
      kurz(von(r, A_SP_F, t0 + 9, t0 + 11)) == [(f"notify.mobile_app_handy_{i}", {"message": "clear_notification",
                                                                                   "data": {"tag": "foxplugs_fertig_probe_kuche_spulmaschine"}}) for i in (1, 2)])
check("M19 Wunsch \"danach trocknen\" (oder naechste Ladung, auch False): nur die Ansage, die Kette meldet aufs Handy",
      kurz(von(r, A_SP_F, t0 + 19, t0 + 31)) == [TTS, TTS])
check("M13 trocknen und naechste_ladung None, Programm leer: gemeldet ohne Zusatz",
      [x[1] for x in kurz(von(r, A_SP_F, t0 + 39, t0 + 41))][1:] == [{"message": TEXT, "data": {"tag": "foxplugs_fertig_probe_kuche_spulmaschine"}}] * 2)
check("M13 Programm ohne Dauer (None): round wirft, HA bricht den ganzen Lauf ab - keine Ansage, keine Meldung",
      von(r, A_SP_F, t0 + 49, t0 + 51) == [] and any(l[1] == A_SP_F and nah(l[0], t0 + 50) for l in r["laeufe"]))
check("M13 Ereignis eines anderen Geraets oder ohne device_key: kein Lauf, kein Aufruf",
      von(r, A_SP_F, t0 + 59) == [] and not any(nah(l[0], t0 + 60) or nah(l[0], t0 + 70) for l in r["laeufe"]))

k = GL.konfig_anlage()
f = list(k.fertig)
f[0] = M.Fertigmeldung(**{**f[0].__dict__, "ruecknahme_text": "Doch noch nicht", "tablets": (), "programm_anhaengen": False})
b = Bau("f4", t0, konfig=M.Konfiguration(tuple(f), k.sperr, k.sonne))
b.ereignis(t0 + 10, FRUEH, {"device_key": SP, "erkannt": False})
b.ereignis(t0 + 20, FRUEH, {"device_key": SP, "programm_name": "1h 65", "dauer_min": 61})
r = fahre(b)
check("M13 mit Ruecknahmetext ersetzt er die Meldung; ohne Tablets keine Ansage; ohne Anhaengen kein Zusatz",
      [x[1]["message"] for x in kurz(von(r, A_SP_F))] == ["Doch noch nicht"] * 2 + [TEXT] * 2 and all(a[2] == "notify" for a in von(r, A_SP_F)))

# Kette Waschen -> Trocknen (28.09.)
tk = ts(2026, 11, 22, 21, 30)
b = Bau("k1", tk)
b.ereignis(tk + 10, KETTE, {"device_key": WM1, "art": "umladen", "anlass": "trocknerende", "name": "Waschmaschine 1",
                            "programm_name": "Schranktrocken", "strom_bis": iso(tk + 3600)})
b.ereignis(tk + 20, KETTE, {"device_key": WM1, "art": "umladen", "name": "Waschmaschine 1", "programm_id": "tr2-01"})
b.ereignis(tk + 30, KETTE, {"device_key": WM1, "art": "wartet", "name": "Waschmaschine 1", "trockner_ende": iso(tk + 5000)})
b.ereignis(tk + 40, KETTE, {"device_key": WM1, "art": "verbraucht", "name": "Waschmaschine 1", "trockner_start": iso(tk + 600),
                            "mit": ["Waschmaschine 2", "Trockner 1"], "war_dran": False})
b.ereignis(tk + 50, KETTE, {"device_key": WM1, "art": "verbraucht", "war_dran": True})
b.ereignis(tk + 60, KETTE, {"device_key": WM1, "art": "verfallen", "name": "Waschmaschine 1", "nass_seit": iso(tk - 4000), "frist_min": 59.9})
b.ereignis(tk + 70, KETTE, {"device_key": WM1, "art": "beendet"})
b.ereignis(tk + 80, KETTE, {"device_key": WM1, "art": "neu", "name": "X"})
b.ereignis(tk + 2400, KETTE, {"device_key": WM1, "art": "umladen", "name": "Waschmaschine 1"})
r = fahre(b)
ka = [a[4] for a in von(r, A_WM1_F) if a[3] == "mobile_app_handy_1"]
NICHT = [{"action": "FOXPLUGS_NICHT_TROCKNEN_probe_0000_waschmaschine_1", "title": "Nicht trocknen"}]  # riegel: erlaubt (Aktionen der Meldungen, kein Geheimnis)
DANACH = [{"action": "FOXPLUGS_DANACH_TROCKNEN_probe_0000_waschmaschine_1", "title": "Danach trocknen"}]  # riegel: erlaubt (Aktionen der Meldungen, kein Geheimnis)


def kette(titel, text, knopf, stufe):
    return {"title": titel, "message": text, "data": {"tag": "foxplugs_trocknen_probe_0000_waschmaschine_1", "group": "foxplugs", "url": "/foxcore",
                                                      "actions": knopf, "push": {"interruption-level": stufe}}}


RAEUMEN = {"message": "clear_notification", "data": {"tag": "foxplugs_trocknen_probe_0000_waschmaschine_1"}}
check("N03 Trockner fertig, Waesche rein: \"Waschmaschine 1-Wäsche rein (Schranktrocken) – Strom bis 22:30.\" mit [Nicht trocknen]",
      ka[0] == kette("Trockner fertig", "Waschmaschine 1-Wäsche rein (Schranktrocken) – Strom bis 22:30.", NICHT, "active"), ka[0])
check("N03 Ab in den Trockner: Programmkennung statt Name, ohne Strom-bis kein Zusatz",
      ka[1] == kette("Waschmaschine 1 fertig", "Ab in den Trockner (tr2-01).", NICHT, "active"), ka[1])
check("M19 Trockner belegt: Ende ca. 22:53, ohne Programm \"Trockner\"",
      ka[2] == kette("Waschmaschine 1 fertig", "Der Trockner ist noch belegt (fertig ca. 22:53) – die Wäsche ist danach dran (Trockner).",
                     NICHT, "active"), ka[2])
check("M19 als mit im Trockner gezaehlt: immer leise, [Danach trocknen], die anderen mit Komma",
      ka[3] == kette("Waschmaschine 1-Wäsche", "FOXdev zählt sie als mit im Trockner (Start 21:40, zusammen mit Waschmaschine 2, Trockner 1). "
                     "Falls nicht: Danach trocknen.", DANACH, "passive"), ka[3])
check("M19 war_dran und beendet: die Kettenmeldung raeumen", ka[4] == RAEUMEN and ka[6] == RAEUMEN)
check("M19 nass seit 20:23, Frist 59,9 min gibt \"59 min\" (int schneidet ab)",
      ka[5] == kette("Waschmaschine 1-Wäsche nass", "Nass seit 20:23 – der Trockner hatte 59 min Strom und ist wieder aus.", [], "active"), ka[5])
check("M19 unbekannte Art: Titel \"X-Wäsche\", leerer Text, keine Knoepfe (so tut es der Blueprint)",
      ka[7] == kette("X-Wäsche", "", [], "active"), ka[7])
check("M19 nach 22:00 leise (passive)", ka[8]["data"]["push"] == {"interruption-level": "passive"})
b = Bau("k2", tk)
for i, aktion in enumerate(["FOXPLUGS_NICHT_TROCKNEN_probe_0000_waschmaschine_1", "FOXPLUGS_DANACH_TROCKNEN_probe_0000_waschmaschine_1",  # riegel: erlaubt (Aktionen der Meldungen, kein Geheimnis)
                            "FOXPLUGS_NICHT_TROCKNEN_probe_000_waschmaschine_2", "foxplugs_nicht_trocknen_probe_0000_waschmaschine_1", "FOXPLUGS_SONNE_NEIN"]):  # riegel: erlaubt (Aktionen der Meldungen, kein Geheimnis)
    b.ereignis(tk + 10 * (i + 1), KNOPF, {"action": aktion})
r = fahre(b)
befehle = [(round(a[0] - tk), a[1], a[4]) for a in r["aufrufe"] if a[2] == "foxcore"]
check("M19 Knoepfe der Kette: nur die eigene Dose, Gross/klein genau; nicht_trocknen bzw. trocknen an FOXplugs",
      befehle == [(10, A_WM1_F, {"device_key": WM1, "befehl": "nicht_trocknen"}), (20, A_WM1_F, {"device_key": WM1, "befehl": "trocknen"}),
                  (30, "automation.probe_waschmaschine_2_fertigmeldung", {"device_key": WM2, "befehl": "nicht_trocknen"})], befehle)
check("M13 jeder Knopf startet alle vier Fertigmeldungen (Ausloeser ohne Filter), Laeufe 5 x 4",
      sum(1 for l in r["laeufe"] if l[2] == "knopf") == 20)

# --------------------------------------------------------------------------------------------------------------
# N02 Fortschritt auf dem Sperrbildschirm
# --------------------------------------------------------------------------------------------------------------
t1 = ts(2026, 11, 23, 10, 0)
s1 = t1 + 30
b = Bau("s1", t1, geraete=FREI)
b.geraete(s1, SZ.laeuft(SP, s1, "sp-02", ende=s1 + 6000))
b.geraete(s1 + 1200, SZ.laeuft(SP, s1, "sp-02", ende=s1 + 6000, nachlauf=True))
b.ereignis(s1 + 1300, FERTIG, {"device_key": SP, "frueh_gemeldet": True})
r = fahre(b)
kenn = "foxplugs_live_spuelmaschine_" + str(int(s1))
sp_a = von(r, A_SP_S)
UHR = {"title": "Spülmaschine", "message": "auto 45-65", "data": {
    "tag": kenn, "live_update": True, "chronometer": True, "when": int(s1 + 6000), "critical_text": "ca. 95–102 min (3 Läufe)",
    "notification_icon": "mdi:dishwasher", "notification_icon_color": "#26C6DA", "url": "/foxcore"}}
check("N02 Lauf beginnt: 3 s spaeter Merker mit neuer Kennung <Basis>_<Ausloesung>, dann beide Handys mit Uhr bis zum Ende",
      kurz(sp_a[:3]) == [("input_text.set_value", {"value": kenn, "entity_id": [M_SP]}), ("notify.mobile_app_handy_1", UHR),
                         ("notify.mobile_app_handy_2", UHR)] and all(nah(a[0], s1 + 3, 1e-3) for a in sp_a[:3]), kurz(sp_a[:3]))
check("N02 start und beginn schlagen zugleich um: zwei Laeufe, einer laeuft (restart)",
      [l[2] for l in r["laeufe"] if l[1] == A_SP_S and nah(l[0], s1, 1e-3)] == ["start", "beginn"] and len([a for a in sp_a if nah(a[0], s1 + 3)]) == 3)
NACH = {"title": "Spülmaschine", "message": "Nachlauf – Ende noch nicht erkannt – seit 10:00", "data": {
    "tag": kenn, "live_update": True, "critical_text": "Nachlauf", "notification_icon": "mdi:dishwasher", "notification_icon_color": "#26C6DA",
    "url": "/foxcore"}}
check("N02 Nachlauf (Programmdauer): Update mit derselben Kennung, ohne Uhr, \"Nachlauf\", kein neuer Merker",
      kurz([a for a in sp_a if nah(a[0], s1 + 1203)]) == [("notify.mobile_app_handy_1", NACH), ("notify.mobile_app_handy_2", NACH)],
      kurz([a for a in sp_a if nah(a[0], s1 + 1203)]))
check("N02 Fertig-Ereignis: 3 s spaeter die Karte mit der Kennung aus dem Merker raeumen, danach den Merker leeren",
      kurz([a for a in sp_a if nah(a[0], s1 + 1303)]) == [("notify.mobile_app_handy_1", {"message": "clear_notification", "data": {"tag": kenn}}),
                                                         ("notify.mobile_app_handy_2", {"message": "clear_notification", "data": {"tag": kenn}}),
                                                         ("input_text.set_value", {"value": "", "entity_id": [M_SP]})]
      and r["merker"].get(M_SP) == "")

# Schwall und Schonfrist
b = Bau("s2", t1, geraete=FREI)
b.geraete(s1, SZ.geraet(SP, "running", zustand="laeuft", stufe_text="läuft von Hand"))
b.geraete(s1 + 1, SZ.laeuft(SP, s1, "sp-02", ende=s1 + 6000))
b.geraete(s1 + 1.5, SZ.laeuft(SP, s1, "sp-02", ende=s1 + 6001))
b.geraete(s1 + 20, SZ.laeuft(SP, s1, "sp-02", ende=s1 + 6000, nachlauf=True))
r = fahre(b)
sp_a = von(r, A_SP_S)
kenn = "foxplugs_live_spuelmaschine_" + str(int(s1 + 1))
check("N02 Schwall: Start (Handlauf) und 1 s spaeter Beginn ergeben einen Lauf 3 s nach dem letzten Ausloeser, Kennung aus dessen Zeit",
      [round(a[0] - s1, 3) for a in sp_a[:3]] == [4.0, 4.0, 4.0] and sp_a[0][4]["value"] == kenn, [(round(a[0] - s1, 3), a[3]) for a in sp_a])
check("N02 Schonfrist: der Nachlauf 19 s nach der Karte wartet, bis die Kennung 60 s alt ist (Ausloesung 20 s, dann 3 s, dann 38 s)",
      [round(a[0] - s1, 3) for a in sp_a[3:]] == [61.0, 61.0] and all(a[4]["data"]["tag"] == kenn for a in sp_a[3:]),
      [round(a[0] - s1, 3) for a in sp_a])

# Geraetedauer, Handlauf, Titel aus FOXplugs, Spannen
k = GL.konfig_anlage()
sl = list(k.sperr)
sl[1] = M.Sperrbildschirm(**{**sl[1].__dict__, "titel": ""})
b = Bau("s3", t1, konfig=M.Konfiguration(k.fertig, tuple(sl), k.sonne), geraete=FREI)
b.geraete(s1, SZ.laeuft(WM1, s1, "wm1-05", dauer_quelle="geraet", ende=s1 + 3600))
b.geraete(s1 + 400, SZ.laeuft(WM1, s1, "wm1-05", dauer_quelle="geraet", ende=s1 + 3600, nachlauf=True))
b.geraete(s1 + 500, SZ.geraet(TR2, "running", programme=[], zustand="laeuft", stufe_text=None))
b.geraete(s1 + 600, SZ.laeuft(SP, s1 + 600, "sp-05", ende=s1 + 4000))
b.geraete(s1 + 700, SZ.laeuft(SP, s1 + 600, "sp-07", ende=s1 + 14000))
r = fahre(b)
w = [a[4] for a in von(r, A_WM1_S) if a[3] == "mobile_app_handy_1"]
check("N02 Geraetedauer: keine Uhr, \"Mix 30 – seit 10:00\", die Spanne gelernt 59,6-61,4 als \"ca. 60–61 min (7 Läufe)\"",
      w == [{"title": "Waschmaschine 1", "message": "Mix 30 – seit 10:00", "data": {
          "tag": "foxplugs_live_waschmaschine_1_" + str(int(s1)), "live_update": True, "critical_text": "ca. 60–61 min (7 Läufe)",
          "notification_icon": "mdi:washing-machine", "notification_icon_color": "#26C6DA", "url": "/foxcore"}}], w)
check("N02 Nachlauf bei Geraetedauer: kein Push (rechnet gegen das Geraetemittel)", len(von(r, A_WM1_S)) == 3)
tr = [a[4] for a in von(r, A_TR_S) if a[2] == "notify"]
check("N02 Handlauf ohne Wahl (Titel leer): Kopf aus FOXplugs \"Trockner 2\", \"läuft\" (stufe_text None), ohne Beginn, Dauer unbekannt",
      tr and tr[0]["title"] == "Trockner 2" and tr[0]["message"] == "läuft" and tr[0]["data"]["critical_text"] == "Dauer unbekannt"
      and "chronometer" not in tr[0]["data"], tr)
sp = [a[4] for a in von(r, A_SP_S) if a[3] == "mobile_app_handy_1"]
check("N02 Spannen: gelernt 58,5/58,5 aus einem Lauf \"ca. 58 min (1 Lauf)\"; ungelernt 180-225 \"ca. 180–225 min laut Programm\"",
      [x["data"]["critical_text"] for x in sp] == ["ca. 58 min (1 Lauf)"], [x["data"]["critical_text"] for x in sp])

# Neustart, alte Kennungen, Merker
t2 = ts(2026, 11, 25, 9, 0)
s2 = t2 + 60
alt_tr = "foxplugs_live_trockner_2_" + str(int(t2 - 7200))
b = Bau("s4", t2, geraete=FREI, merker={M_TR: alt_tr, "input_text.foxplugs_sperrbildschirm_waschmaschine_2": "fremd_123"})
b.geraete(s2, SZ.laeuft(SP, s2, "sp-02", ende=s2 + 9000))
b.neustart(s2 + 600)
b.geraete(s2 + 900, SZ.laeuft(WM1, s2 + 900, "wm1-05", ende=s2 + 50000))
b.neustart(s2 + 900 + 8 * 3600 + 100)
r = fahre(b)
tr = von(r, A_TR_S)
check("N02 Start von HA im Leerlauf mit Kennung im Merker: Karte raeumen, Merker leeren; fremder Merker (WM2) zaehlt als leer",
      kurz(tr) == [("notify.mobile_app_handy_1", {"message": "clear_notification", "data": {"tag": alt_tr}}),
                   ("notify.mobile_app_handy_2", {"message": "clear_notification", "data": {"tag": alt_tr}}),
                   ("input_text.set_value", {"value": "", "entity_id": [M_TR]})]
      and von(r, "automation.probe_waschmaschine_2_fortschritt_auf_dem_sperrbildschirm") == [], kurz(tr))
kenn = "foxplugs_live_spuelmaschine_" + str(int(s2))
nach_neustart = [a for a in von(r, A_SP_S) if s2 + 600 < a[0] < s2 + 800]
check("N02 Neustart mitten im Lauf: die Kennung aus dem Merker gilt weiter (Update ohne Merker), 3 s nach dem Start",
      [a[2] for a in nach_neustart] == ["notify", "notify"] and all(a[4]["data"]["tag"] == kenn for a in nach_neustart)
      and nah(nach_neustart[0][0], s2 + 600 + 30 + 3, 1e-3), [(round(a[0] - s2, 3), a[2], a[4].get("data", {}).get("tag")) for a in nach_neustart])
wm = [a for a in von(r, A_WM1_S) if a[0] > s2 + 900 + 8 * 3600]
neu_k = "foxplugs_live_waschmaschine_1_" + str(int(s2 + 900 + 8 * 3600 + 100 + 30))
check("N02 Neustart, Kennung ueber 8 h alt: alte Karte raeumen, neue Kennung in den Merker, dann senden",
      [(a[2], a[4].get("data", {}).get("tag") if a[2] == "notify" else a[4]["value"]) for a in wm] ==
      [("notify", "foxplugs_live_waschmaschine_1_" + str(int(s2 + 900)))] * 2 + [("input_text", neu_k), ("notify", neu_k), ("notify", neu_k)],
      [(a[2], a[4]) for a in wm])

b = Bau("s5", t2, geraete=[SZ.laeuft(SP, t2 - 100, "sp-02", ende=t2 + 5000)] + FREI[1:])
b.geraete(t2 + 50, SZ.laeuft(SP, t2 - 100, "sp-02", ende=t2 + 5001))
r = fahre(b)
check("N02 Flanke: laeuft es schon beim Anhaengen, feuern start und beginn nicht; nur der Start von HA traegt die Karte",
      [l[2] for l in r["laeufe"] if l[1] == A_SP_S] == ["neustart"] and len(von(r, A_SP_S)) == 3)

b = Bau("s6", t2, geraete=FREI)
b.merker(t2 + 10, M_SP, "foxplugs_live_spuelmaschine_" + str(int(t2 + 300)))
b.geraete(t2 + 20, SZ.laeuft(SP, t2 + 20, "sp-02", ende=t2 + 5000))
b.merker(t2 + 100, M_SP, "foxplugs_live_spuelmaschine_" + str(int(t2 + 20 - 70)))
b.neustart(t2 + 200)
b.merker(t2 + 400, M_SP, "foxplugs_live_spuelmaschine_" + str(int(t2 + 20 - 50)) + "\n")
b.neustart(t2 + 500)
r = fahre(b)
werte = [a[4]["value"] for a in von(r, A_SP_S) if a[2] == "input_text"]
check("N02 Merker aus der Zukunft und vor dem Beginn (mehr als 60 s): neue Kennung; im Spiel von 60 s (mit Zeilenumbruch) gilt er",
      werte == ["foxplugs_live_spuelmaschine_" + str(int(t2 + 20)), "foxplugs_live_spuelmaschine_" + str(int(t2 + 230))]
      and [a[4]["data"]["tag"] for a in von(r, A_SP_S) if a[2] == "notify" and a[0] > t2 + 500][:1] ==
      ["foxplugs_live_spuelmaschine_" + str(int(t2 + 20 - 50))], werte)

k = GL.konfig_anlage()
sl = list(k.sperr)
sl[0] = M.Sperrbildschirm(**{**sl[0].__dict__, "basis": "b" * 95})
b = Bau("s7", t2, konfig=M.Konfiguration(k.fertig, tuple(sl), k.sonne), geraete=FREI)
b.geraete(t2 + 10, SZ.laeuft(SP, t2 + 10, "sp-02", ende=t2 + 5000))
r = fahre(b)
check("N02 Kennung ueber 100 Zeichen: set_value geht hinaus (HA warnt nur), der Merker bleibt, der Lauf haelt an - keine Karte",
      [a[2] for a in von(r, A_SP_S)] == ["input_text"] and r["merker"].get(M_SP, "") == "")

b = Bau("s8", t2, geraete=FREI)
b.geraete(t2 + 10, SZ.laeuft(SP, t2 + 10, "sp-02", ende=t2 + 5000))
b.weg(t2 + 11)
b.geraete(t2 + 12, SZ.laeuft(SP, t2 + 10, "sp-02", ende=t2 + 5000))
b.weg(t2 + 300)
b.geraete(t2 + 400, SZ.laeuft(SP, t2 + 10, "sp-02", ende=t2 + 5000))
r = fahre(b)
check("N02 Aussetzer: FOXplugs' Status kurz weg und wieder da feuert die Flanken neu; binnen 3 s bleibt es ein Lauf, spaeter ein Update",
      [round(a[0] - t2, 3) for a in von(r, A_SP_S)] == [15.0, 15.0, 15.0, 403.0, 403.0]
      and len({a[4]["data"]["tag"] for a in von(r, A_SP_S) if a[2] == "notify"}) == 1, [round(a[0] - t2, 3) for a in von(r, A_SP_S)])

# --------------------------------------------------------------------------------------------------------------
# M17 Sonne morgen: anbieten und Knopf
# --------------------------------------------------------------------------------------------------------------
abend = ts(2026, 11, 28, 18, 0)
SPEICHER = {"ueberschuss_ab": iso(ts(2026, 11, 29, 11, 0)), "ueberschuss_bis": iso(ts(2026, 11, 29, 15, 0)), "ueberschuss_kwh": 3.45}
b = Bau("a1", abend, geraete=[SZ.geraet(SP), SZ.geraet(WM1, "armed"), SZ.geraet(WM2), SZ.geraet(TR2)], speicherladen=SPEICHER)
b.bis(abend + 3 * 3600)
r = fahre(b)
an = von(r, A_AN)
FRAGE = {"title": "Morgen Sonne: 3,5 kWh Ueberschuss",
         "message": "Zwischen 11:00 und 15:00 kommt mehr Sonne, als das Haus braucht. Heute Abend einfuellen? Druecke den Knopf, wenn du an der "
                    "Maschine stehst: das Programm wird gewaehlt und die Dose hat 10 Minuten Strom. Du startest, FOXdev haelt den Lauf und legt "
                    "ihn morgen in die Sonne.",
         "data": {"tag": "foxplugs_sonne_morgen", "group": "foxplugs", "url": "/foxcore", "actions": [
             {"action": "FOXPLUGS_SONNE_SPUELMASCHINE", "title": "Spuelmaschine", "authenticationRequired": True},
             {"action": "FOXPLUGS_SONNE_WM2", "title": "Waschmaschine 2", "authenticationRequired": True},
             {"action": "FOXPLUGS_SONNE_NEIN", "title": "Heute nicht", "destructive": True}]}}
check("M17 um 20:00 (+50 ms Versatz): Frage an beide Handys, 3,45 kWh als \"3,5\", Knoepfe nur fuer freie Maschinen, dazu \"Heute nicht\"",
      kurz(an) == [("notify.mobile_app_handy_1", FRAGE), ("notify.mobile_app_handy_2", FRAGE)]
      and all(nah(a[0], ts(2026, 11, 28, 20, 0) + 0.05, 1e-3) for a in an), kurz(an))


def frage(speicher, zuletzt=None, geraete=None, tag=(2026, 11, 28)):
    b = Bau("a", ts(*tag, 18, 0), geraete=geraete or FREI, speicherladen=speicher, zuletzt=zuletzt)
    b.bis(ts(*tag, 18, 0) + 5 * 3600)
    return von(fahre(b), A_AN)


heute = {**SPEICHER, "ueberschuss_ab": iso(ts(2026, 11, 28, 21, 0))}
check("M17 Fenster heute (Sommerabend-Fall): keine Frage", frage(heute) == [])
check("M17 unter 2 kWh keine Frage, Text \"2\" reicht (float)",
      frage({**SPEICHER, "ueberschuss_kwh": 1.99}) == [] and len(frage({**SPEICHER, "ueberschuss_kwh": "2"})) == 2)
check("M17 hoechstens einmal je Abend: heute schon gefragt (19:00) keine Frage, gestern ja",
      frage(SPEICHER, zuletzt=ts(2026, 11, 28, 19, 0)) == [] and len(frage(SPEICHER, zuletzt=ts(2026, 11, 27, 20, 0))) == 2)
check("M17 keine Maschine frei (laeuft, gewaehlt, geplant): keine Frage",
      frage(SPEICHER, geraete=[SZ.laeuft(SP, abend, "sp-02", ende=abend + 9000), SZ.geraet(WM1, "armed"),
                               SZ.geraet(WM2, start_geplant=iso(abend + 60000)), SZ.geraet(TR2)]) == [])
b = Bau("a2", abend, geraete=FREI, speicherladen={**SPEICHER, "ueberschuss_bis": None})
b.speicher(abend + 2 * 3600 + 600, SPEICHER)
b.bis(abend + 5 * 3600)
r = fahre(b)
check("M17 Ende des Fensters fehlt: HA rechnet die Variable nicht und bricht ab; last_triggered steht trotzdem, keine zweite Frage",
      von(r, A_AN) == [] and [l[2] for l in r["laeufe"] if l[1] == A_AN] == ["abend"])
sommer = ts(2026, 6, 20, 19, 0)
b = Bau("a3", sommer, geraete=FREI, speicherladen={**SPEICHER, "ueberschuss_ab": iso(sommer + 1800), "ueberschuss_bis": iso(sommer + 3000)})
b.speicher(sommer + 3600 + 300, {"ueberschuss_ab": iso(ts(2026, 6, 21, 10, 0)), "ueberschuss_bis": iso(ts(2026, 6, 21, 14, 0)), "ueberschuss_kwh": 2.5})
b.bis(sommer + 4 * 3600)
sz = b.fertig()
sz["sonne"] = [ts(2026, 6, 20, 20, 10, 30)]
r = fahre(sz)
check("M17 Sommerabend: um 20:00 liegt das Fenster heute, gefragt wird zum Sonnenuntergang + 15 min (20:25:30)",
      [round(a[0] - ts(2026, 6, 20, 20, 25, 30), 3) for a in von(r, A_AN)] == [0.0, 0.0] and [l[2] for l in r["laeufe"] if l[1] == A_AN] ==
      ["sonnenuntergang"], [round(a[0] - sommer, 3) for a in von(r, A_AN)])

tk = ts(2026, 11, 29, 20, 1)
morgen_tag = "2026-11-30"
b = Bau("n1", tk, geraete=FREI)
b.ereignis(tk + 10, KNOPF, {"action": "FOXPLUGS_SONNE_SPUELMASCHINE"}, GL.P_BENUTZER[0])
b.geraete(tk + 13, SZ.geraet(SP, "armed", programm_id="sp-05", betriebsart="sonne_morgen", stufe="gewaehlt", sonne_morgen_tag=morgen_tag))
b.dose(tk + 13.5, SP, "on")
r = fahre(b)
kn = von(r, A_KN)
KN = [{"action": "FOXPLUGS_SONNE_WM1", "title": "Waschmaschine 1", "authenticationRequired": True},
      {"action": "FOXPLUGS_SONNE_WM2", "title": "Waschmaschine 2", "authenticationRequired": True}]
check("M17 Knopf: sofort foxcore.foxplugs_befehl sonne_morgen mit dem meistgenutzten Programm",
      kurz(kn[:1]) == [("foxcore.foxplugs_befehl", {"device_key": SP, "befehl": "sonne_morgen", "programm": "sp-05"})] and nah(kn[0][0], tk + 10, 1e-3))
check("M17 nach 6 s am Geraet bestaetigt: \"Spuelmaschine: bereit\" ans drueckende Handy, morgen, noch zwei Maschinen frei",
      kurz(kn[1:2]) == [("notify.mobile_app_handy_1", {
          "title": "Spuelmaschine: bereit",
          "message": "Programm 1h 65 gewaehlt, die Dose hat 10 Minuten Strom - jetzt an der Maschine starten. FOXdev haelt den Lauf und legt "
                     "ihn morgen in die Sonne (ohne Sonne trotzdem tagsueber). Noch eine Maschine?",
          "data": {"tag": "foxplugs_sonne_morgen", "group": "foxplugs", "url": "/foxcore", "actions": KN}})] and nah(kn[1][0], tk + 16, 1e-3), kurz(kn))
check("M17 das andere Handy: \"Person 1 hat die Spuelmaschine vorbereitet\", leise",
      kurz(kn[2:]) == [("notify.mobile_app_handy_2", {
          "title": "Person 1 hat die Spuelmaschine vorbereitet", "message": "Programm 1h 65, der Lauf kommt morgen in die Sonne. Noch eine andere Maschine?",
          "data": {"tag": "foxplugs_sonne_morgen", "group": "foxplugs", "url": "/foxcore", "push": {"interruption-level": "passive"}, "actions": KN}})])

b = Bau("n2", tk, geraete=FREI)
b.ereignis(tk + 10, KNOPF, {"action": "FOXPLUGS_SONNE_WM1", "sourceDeviceID": GL.P_GERAET[1]}, None)
b.geraete(tk + 12, SZ.geraet(WM1, "scheduled", programm_id="wm1-05", betriebsart="sonne_morgen", stufe="geplant", sonne_morgen_tag="2026-11-29"))
b.ereignis(tk + 100, KNOPF, {"action": "FOXPLUGS_SONNE_WM2", "sourceDeviceID": "unbekannt"}, "fremd")
u = GL.P_BENUTZER[0]
b.ereignis(tk + 200, KNOPF, {"action": "FOXPLUGS_SONNE_WM2"}, u[:8] + "-" + u[8:12] + "-" + u[12:])
r = fahre(b)
kn = von(r, A_KN)
check("M17 Zuordnung ueber das Geraet (sourceDeviceID) zu Person 2: Bestaetigung an Handy 2, schon geplant (Dose aus), heute",
      [(a[3], a[4].get("title"), a[4].get("message")) for a in kn[1:3]] ==
      [("mobile_app_handy_2", "Waschmaschine 1: bereit", "Programm Mix 30 - der Lauf ist schon gestartet; FOXdev legt ihn heute in die Sonne "
                                                         "(ohne Sonne trotzdem tagsueber). Noch eine Maschine?"),
       ("mobile_app_handy_1", "Person 2 hat die Waschmaschine 1 vorbereitet", "Programm Mix 30, der Lauf kommt heute in die Sonne. Noch eine "
                                                                              "andere Maschine?")],
      [(a[3], a[4].get("title"), a[4].get("message")) for a in kn[1:3]])
nicht = [a for a in kn if a[0] > tk + 100 and a[0] < tk + 150 and a[2] == "notify"]
check("M17 unbekannt: die Antwort an beide; nicht geklappt mit Grund und \"time-sensitive\"",
      [(a[3], a[4]) for a in nicht] == [(h.split(".")[1], {
          "title": "Waschmaschine 2: hat nicht geklappt",
          "message": "Gewaehlt ist nichts, Auftrag keiner, die Dose ist off. Bitte in der FOXcard nachsehen - dort steht auch der Grund.",
          "data": {"tag": "foxplugs_sonne_morgen", "group": "foxplugs", "url": "/foxcore", "push": {"interruption-level": "time-sensitive"}}})
          for h in (H1, H2)], nicht)
check("M17 Benutzer mit Bindestrichen: replace('-', '') findet Person 1",
      [a[3] for a in kn if a[0] > tk + 200 and a[2] == "notify"] == ["mobile_app_handy_1"])

b = Bau("n3", tk, geraete=FREI)
for i, aktion in enumerate(["FOXPLUGS_SONNE_SPUELMASCHINE", "FOXPLUGS_SONNE_WM1", "FOXPLUGS_SONNE_WM2", "FOXPLUGS_SONNE_WM1"]):
    b.ereignis(tk + 10 + i, KNOPF, {"action": aktion}, GL.P_BENUTZER[0])
r = fahre(b)
befehle = [(round(a[0] - tk, 3), a[4]["device_key"]) for a in von(r, A_KN) if a[2] == "foxcore"]
check("M17 vier Knoepfe in 3 s (queued, max 3): drei Laeufe nacheinander (je 6 s), der vierte faellt weg",
      befehle == [(10.0, SP), (16.0, WM1), (22.0, WM2)] and len([l for l in r["laeufe"] if l[1] == A_KN]) == 3, befehle)

# Grenzen aus der Mutationsprobe
b = Bau("l1", t1, geraete=FREI)
b.geraete(s1, SZ.laeuft(SP, s1, "sp-02", ende=s1 + 40000))
b.neustart(s1 + 7.5 * 3600)
r = fahre(b)
nach = [a for a in von(r, A_SP_S) if a[0] > s1 + 7.5 * 3600]
check("N02 Kennung 7,5 h alt (unter 8 h): nach dem Neustart gilt sie weiter, Update ohne neuen Merker",
      [(a[2], a[4].get("data", {}).get("tag")) for a in nach] == [("notify", "foxplugs_live_spuelmaschine_" + str(int(s1)))] * 2,
      [(a[2], a[4]) for a in nach])
k = GL.konfig_anlage()
sl, fl = list(k.sperr), list(k.fertig)
sl[1] = M.Sperrbildschirm(**{**sl[1].__dict__, "titel": ""})
fl[1] = M.Fertigmeldung(**{**fl[1].__dict__, "handys": (H1, "notify", H2)})
b = Bau("l2", ts(2026, 11, 30, 21, 0), konfig=M.Konfiguration(tuple(fl), tuple(sl), k.sonne), geraete=FREI)
tl = ts(2026, 11, 30, 21, 59, 30)
b.ereignis(tl, KETTE, {"device_key": WM1, "art": "umladen", "name": "Waschmaschine 1"})
b.geraete(tl + 100, SZ.laeuft(WM2, tl + 100, "wm2-04", ende=tl + 5000, nachlauf="nein"))
b.geraete(tl + 200, SZ.laeuft(WM2, tl + 100, "wm2-04", ende=tl + 5000, nachlauf="yes"))
b.geraete(tl + 300, SZ.laeuft(SP, tl + 300, "sp-02", ende=tl + 9000, programm_name="None"))
tr = SZ.laeuft(TR2, tl + 400, "tr2-01", ende=tl + 9000)
tr["name"] = None
b.geraete(tl + 400, tr)
r = fahre(b)
check("M19 Kette um 21:59:30: noch nicht leise (active); ein Handy ohne Dienstnamen (\"notify\") wird uebersprungen, die anderen bekommen sie",
      [(a[3], a[4]["data"]["push"]["interruption-level"]) for a in von(r, A_WM1_F)] == [("mobile_app_handy_1", "active"), ("mobile_app_handy_2", "active")],
      [(a[3], a[4]) for a in von(r, A_WM1_F)])
check("N02 Nachlauf als Text: \"nein\" ist fuer HA falsch (kein Ausloeser), \"yes\" wahr (ein Lauf, aber kein Push: die Bedingung will \"true\")",
      [l[2] for l in r["laeufe"] if l[1] == "automation.probe_waschmaschine_2_fortschritt_auf_dem_sperrbildschirm" and l[0] > tl] ==
      ["start", "beginn", "nachlauf"]
      and len(von(r, "automation.probe_waschmaschine_2_fortschritt_auf_dem_sperrbildschirm")) == 3)
check("N02 Programmname \"None\" mit Uhr: die Meldung hat keinen Text, notify weist sie ab und der Lauf endet nach dem Merker",
      [a[2] for a in von(r, A_SP_S)] == ["input_text"])
check("N02 Titel leer und Name None: Meldung ohne Titel, der Lauf endet nach dem Merker", [a[2] for a in von(r, A_TR_S)] == ["input_text"])
check("BAU die Geraeteliste liefert das erste passende Geraet (selectattr | first)",
      M._geraet(M.Quellen(jetzt=0, geraete=[{"device_key": SP, "name": "erstes"}, {"device_key": SP, "name": "zweites"}]), SP)["name"] == "erstes")
b = Bau("l3", ts(2026, 7, 10, 19, 0), geraete=FREI, zuletzt=ts(2026, 7, 10, 0, 30),
        speicherladen={"ueberschuss_ab": iso(ts(2026, 7, 11, 10, 0)), "ueberschuss_bis": iso(ts(2026, 7, 11, 14, 0)), "ueberschuss_kwh": 3.0})
b.speicher(ts(2026, 7, 11, 19, 1), {"ueberschuss_ab": iso(ts(2026, 7, 12, 10, 0)), "ueberschuss_bis": None, "ueberschuss_kwh": 3.0})
b.speicher(ts(2026, 7, 11, 20, 10), {"ueberschuss_ab": iso(ts(2026, 7, 12, 10, 0)), "ueberschuss_bis": iso(ts(2026, 7, 12, 14, 0)),
                                     "ueberschuss_kwh": 3.0})
b.bis(ts(2026, 7, 11, 23, 0))
sz = b.fertig()
sz["sonne"] = [ts(2026, 7, 10, 20, 10), ts(2026, 7, 11, 20, 10)]
r = fahre(sz)
check("M17 heute 00:30 gefragt (UTC noch gestern): heute keine Frage; morgen wirft der Lauf um 20:00, der Sonnenuntergang fragt nicht mehr",
      von(r, A_AN) == [] and [(l[2], round(l[0] - ts(2026, 7, 11, 20, 0), 2)) for l in r["laeufe"] if l[1] == A_AN] == [("abend", 0.05)],
      [(l[2], l[0]) for l in r["laeufe"] if l[1] == A_AN])

# --------------------------------------------------------------------------------------------------------------
# BAU Ablauf, Werte wie HA, Vergleich
# --------------------------------------------------------------------------------------------------------------
b = Bau("b1", t2, geraete=FREI)
b.geraete(t2 + 10, SZ.laeuft(SP, t2 + 10, "sp-02", ende=t2 + 5000))
b._s(t2 + 11, "stopp")
b.ereignis(t2 + 12, FERTIG, {"device_key": SP})
b._s(t2 + 40, "start")
r = fahre(b)
check("BAU Stopp beendet den Lauf in seinen 3 s; zwischen Stopp und Start hoert keine Automation; nach dem Start traegt \"neustart\" die Karte",
      [round(a[0] - t2, 3) for a in r["aufrufe"]] == [43.0, 43.0, 43.0] and von(r, A_SP_F) == [], [round(a[0] - t2, 3) for a in r["aufrufe"]])
konf = GL.konfig_anlage()
q = M.Quellen(jetzt=t2, konfig=konf, geraete=FREI)
e = M.schritt(M.Zustand(bereit=False), q, M.Ereignis("start"))
check("BAU naechster Termin nach dem Start: die 3 s der vier Sperrbildschirme",
      M.naechster_termin(e.zustand) is not None and nah(M.naechster_termin(e.zustand), t2 + 3, 1e-3) and len(e.laeufe) == 4)
e2 = M.schritt(e.zustand, M.Quellen(jetzt=t2 + 1, konfig=konf, geraete=FREI), M.Ereignis("helfer", quelle=M_SP, wert="x_1"))
check("BAU Merker von aussen setzbar (der Schatten gleicht an HAs input_text an)", dict(e2.zustand.merker).get(M_SP) == "x_1")
check("BAU wie_ha liest Text wie HA zurueck: Zahlen, Listen, None; Text mit Fuehrungsnull und \"1e3\" bleibt Text",
      [M.wie_ha(x) for x in ("58", "1.5", "[1, 'a']", "None", "007", "1e3", "True", "sp-05", "")] ==
      [58, 1.5, [1, "a"], None, "007", "1e3", True, "sp-05", ""])
check("BAU Bedingung gilt nur bei \"true\": 1 und \"ja\" sind falsch", [M._bed(x) for x in (True, 1, "ja", "True ", False)] == [True, False, False, True, False])
check("BAU Jinjas Undefiniert ist nicht None (\"is not none\" wahr), falsch und leer, gleich nur sich selbst",
      M._ga({}, "x") is M.UNDEF and M._ga({}, "x") is not None and not M.UNDEF and str(M.UNDEF) == "" and M.UNDEF != "" and M.UNDEF == M.UNDEF)
try:
    M._ga(M.UNDEF, "y")
    check("BAU Attribut von Undefiniert wirft", False)
except M.Vorlagenfehler:
    check("BAU Attribut von Undefiniert wirft", True)
check("BAU int ohne Ersatz wirft, mit Ersatz nicht; round(0) gibt int, round(1) float",
      M._jint("12.7", 0) == 12 and M._jint("x", 0) == 0 and isinstance(M._jround(58.5, 0), int) and isinstance(M._jround(3, 1), float))
check("BAU Vergleich wie HA: Typen genau (1 != 1.0, True != 1), Reihenfolge der Schluessel zaehlt, Kennung mit Spiel nur, wenn gewollt",
      not M.gleich_wie_ha({"a": 1}, {"a": 1.0}) and not M.gleich_wie_ha([True], [1]) and not M.gleich_wie_ha({"a": 1, "b": 2}, {"b": 2, "a": 1})
      and M.gleich_wie_ha("x_100", "x_101", ("x",), 1) and not M.gleich_wie_ha("x_100", "x_101", ("x",)))
konf = GL.konfig_anlage()
tq = ts(2026, 11, 20, 12, 0)
z0 = M.schritt(M.Zustand(bereit=False), M.Quellen(jetzt=tq, konfig=konf, geraete=FREI), M.Ereignis("anhaengen")).zustand
e3 = M.schritt(z0, M.Quellen(jetzt=tq + 5, konfig=konf, geraete=FREI, dienste=frozenset({"tts.speak", "notify.mobile_app_handy_2"})),
               M.Ereignis("ereignis", typ=FERTIG, daten={"device_key": SP}))
check("BAU fehlt ein Dienst (ServiceNotFound, hier Handy 1), endet der Lauf auch mit continue_on_error: nur die Ansage, Handy 2 nicht",
      [(a.domain, a.dienst) for a in e3.aufrufe] == [("tts", "speak")], [(a.domain, a.dienst) for a in e3.aufrufe])
check("BAU anhaengen: kein Lauf \"neustart\" (HA lief schon)", M.schritt(M.Zustand(bereit=False), M.Quellen(jetzt=tq, konfig=konf, geraete=FREI),
                                                                    M.Ereignis("anhaengen")).laeufe == ())
check("BAU Konfiguration mit Vorlage im Text wird erkannt (der Kern naehme sie roh)",
      M.pruefe_konfiguration(M.Konfiguration((M.Fertigmeldung("a", SP, (H1,), handy_text="{{ 1 }}"),))) != []
      and M.pruefe_konfiguration(GL.konfig_anlage()) == [])

# --------------------------------------------------------------------------------------------------------------
# KD Die Konfiguration als Daten (Stufe 2d der Gliederung, Schritt 7, 09.12.2026): FOXhome haelt die Einrichtung der Meldungen im
# eigenen Speicher, einmal aus HAs Automationen uebernommen (geraete_eigen.EigeneMeldungen)
# --------------------------------------------------------------------------------------------------------------
kd = M.konfiguration_als_daten(konf)


def kd_lesen(d):
    """konfiguration_aus_daten; ein Fehler als Text (die Pruefung faellt dann, statt abzubrechen)."""
    try:
        return M.konfiguration_aus_daten(d)
    except Exception as err:  # noqa: BLE001
        return f"{type(err).__name__}: {err}"


check("KD hin: dasselbe wie dataclasses.asdict mit Listen statt Tupeln (das Format der gespeicherten Gegenprobe); nur Texte, Zahlen, "
      "Wahrheitswerte, Listen und Woerterbuecher",
      kd == GL.konfig_als_json(konf) and json.loads(json.dumps(kd)) == kd and kd["sonne"]["geraete"] == [list(g) for g in konf.sonne.geraete]
      and isinstance(kd["fertig"][0]["handys"], list), str(kd)[:300])
check("KD hin und zurueck: die Konfiguration der Anlage genau (Tupel, Zahlen mit Komma, Umlaute und Zeichen der Texte)",
      kd_lesen(kd) == konf and kd_lesen(json.loads(json.dumps(kd, ensure_ascii=False))) == konf
      and type(kd_lesen(kd).sonne.nach_sonnenuntergang_s) is float
      and type(kd_lesen(kd).fertig[0].handys) is tuple and type(kd_lesen(kd).sonne.geraete[0]) is tuple)
check("KD die leere Konfiguration, eine ohne Sonne morgen und ein leeres Woerterbuch (alle Felder haben Vorgaben)",
      kd_lesen(M.konfiguration_als_daten(M.Konfiguration())) == M.Konfiguration()
      and kd_lesen({"fertig": kd["fertig"], "sperr": [], "sonne": None}) == M.Konfiguration(konf.fertig, (), None)
      and kd_lesen({}) == M.Konfiguration())


def kd_fehler(aendern):
    """Die Meldung von konfiguration_aus_daten fuer eine geaenderte Kopie (None: kein Fehler)."""
    d = json.loads(json.dumps(kd))
    if callable(aendern):
        aendern(d)
    else:
        d = aendern
    try:
        M.konfiguration_aus_daten(d)
    except ValueError as err:
        return str(err)
    except Exception as err:  # noqa: BLE001 - nur ValueError ist vorgesehen; alles andere faellt in der Pruefung auf
        return f"{type(err).__name__}: {err}"
    return None


FALSCH = [
    (lambda d: d["fertig"][0].__setitem__("handys", "notify.erfunden_handy_x"), "konfiguration.fertig[0].handys: Liste erwartet"),
    (lambda d: d["fertig"][0]["handys"].__setitem__(0, 17), "konfiguration.fertig[0].handys[0]: str erwartet"),
    (lambda d: d["fertig"][1].__setitem__("programm_anhaengen", 1), "konfiguration.fertig[1].programm_anhaengen: bool erwartet"),
    (lambda d: d["sperr"][0].__setitem__("merker_min", "0"), "konfiguration.sperr[0].merker_min: int erwartet"),
    (lambda d: d["sperr"][2].__setitem__("merker_max", True), "konfiguration.sperr[2].merker_max: int erwartet"),
    (lambda d: d["sonne"].__setitem__("nach_sonnenuntergang_s", "900"), "konfiguration.sonne.nach_sonnenuntergang_s: Zahl erwartet"),
    (lambda d: d["sonne"].__setitem__("schwelle_kwh", False), "konfiguration.sonne.schwelle_kwh: Zahl erwartet"),
    (lambda d: d["sonne"]["geraete"][1].append("dritter"), "konfiguration.sonne.geraete[1]: 2 Werte erwartet"),
    (lambda d: d["sonne"]["maschinen"][2].pop("knopf"), "konfiguration.sonne.maschinen[2].knopf fehlt"),
    (lambda d: d["sperr"][3].pop("automation"), "konfiguration.sperr[3].automation fehlt"),
    (lambda d: d.__setitem__("fertig", {"a": 1}), "konfiguration.fertig: Liste erwartet"),
    (lambda d: d.__setitem__("sonne", ["x"]), "konfiguration.sonne: Woerterbuch erwartet"),
    (None, "konfiguration: Woerterbuch erwartet"),
    ([kd], "konfiguration: Woerterbuch erwartet"),
    ("konfiguration", "konfiguration: Woerterbuch erwartet"),
]
meldungen_kd = [kd_fehler(a) for a, _ in FALSCH]
check("KD zurueck streng: falscher Typ (Text statt Liste, Zahl statt Text, Zahl statt Wahrheitswert und umgekehrt, Text statt Zahl), "
      "falsche Laenge eines Paars, fehlendes Pflichtfeld, kein Woerterbuch - je ein ValueError mit der Stelle",
      meldungen_kd == [m for _, m in FALSCH], str([(x, m) for x, (_, m) in zip(meldungen_kd, FALSCH) if x != m]))
check("KD die Meldung nennt keinen Wert (nur die Stelle)", not any("erfunden_handy" in (m or "") or "dritter" in (m or "") for m in meldungen_kd))
mehr = json.loads(json.dumps(kd))
mehr["fertig"][0]["neu_in_spaeterer_fassung"] = 1
mehr["zusatz"] = {"x": 1}
weniger = json.loads(json.dumps(kd))
for f_ in weniger["fertig"]:
    f_.pop("ansage_ab")
weniger["sonne"].pop("tag")
ganz = json.loads(json.dumps(kd))
ganz["sonne"]["schwelle_kwh"] = 2
check("KD unbekannte Schluessel bleiben unbeachtet, fehlende Felder mit Vorgabe nehmen sie, eine ganze Zahl gilt fuer ein Feld mit Komma",
      kd_lesen(mehr) == konf and kd_lesen(weniger) == konf and kd_lesen(ganz) == konf
      and type(kd_lesen(ganz).sonne.schwelle_kwh) is float)

# --------------------------------------------------------------------------------------------------------------
# Gegenprobe gegen HA 2026.10.4 (gespeichert)
# --------------------------------------------------------------------------------------------------------------
if not _pfad.OEFFENTLICH:  # Gegenprobe und Nachrechnen mit echten Zustaenden bleiben privat (Stufe 6c)
    daten = json.load(gzip.open(FAELLE, "rt", encoding="utf-8")) if os.path.exists(FAELLE) else {"faelle": []}
    check("BAU die gespeicherte Gegenprobe ist da (Szenen, Zufallslaeufe und FOXplugs-Faelle)",
          {f["art"] for f in daten["faelle"]} == {"szene", "zufall", "foxplugs"}, str({f["art"] for f in daten["faelle"]}))
    szenen = {fn.__name__: fn for fn in SZ.SZENEN}
    je_art = {}
    rund = {"zahl": 0, "falsch": []}
    for fall in daten["faelle"]:
        art = fall["art"]
        stand = je_art.setdefault(art, {"faelle": 0, "aufrufe": 0, "gleich": 0, "laeufe": 0, "laeufe_gleich": 0, "abdruck_falsch": 0, "erste": None})
        if art == "foxplugs":
            sz = fall["szenario"]
        elif art == "szene":
            sz = szenen[fall["name"]]()
        else:
            sz = SZ.zufall(fall["nr"], fall["saat"])
        kk = GL.konfig_aus_json(sz["konfig"])  # KD: jede Konfiguration der Gegenprobe hin und zurueck
        rund["zahl"] += 1
        if M.konfiguration_als_daten(kk) != GL.konfig_als_json(kk) or kd_lesen(M.konfiguration_als_daten(kk)) != kk:
            rund["falsch"].append(fall.get("name") or fall.get("nr"))
        if art != "foxplugs" and SZ.abdruck(sz) != fall["abdruck"]:
            stand["abdruck_falsch"] += 1
            continue
        sz["sonne"] = fall["sonne"]
        kern = GL.kern_fahren(sz)
        v = GL.vergleich(fall["ha"], kern, tuple(s["basis"] for s in sz["konfig"]["sperr"]))
        stand["faelle"] += 1
        stand["aufrufe"] += len(fall["ha"]["aufrufe"])
        stand["gleich"] += v["gleich"]
        stand["laeufe"] += len(fall["ha"]["laeufe"])
        stand["laeufe_gleich"] += v["laeufe_gleich"]
        if (v["abweichungen"] or v["laeufe_abweichungen"] or v["merker_abweichungen"] or v["kern"] != v["ha"]) and stand["erste"] is None:
            stand["erste"] = f"{fall['name']}: {(v['abweichungen'] + v['laeufe_abweichungen'])[:1]} {v['merker_abweichungen']}"
    check(f"KD hin und zurueck: die Konfiguration jedes der {rund['zahl']} Faelle der Gegenprobe genau",
          rund["zahl"] == len(daten["faelle"]) == 262 and not rund["falsch"], str((rund["zahl"], rund["falsch"][:5])))
    for art, st in sorted(je_art.items()):
        check(f"BAU Gegenprobe {art}: {st['faelle']} Faelle, {st['aufrufe']} Aufrufe und {st['laeufe']} Laeufe von HA, der Kern gleich",
              st["faelle"] > 0 and st["abdruck_falsch"] == 0 and st["gleich"] == st["aufrufe"] and st["laeufe_gleich"] == st["laeufe"]
              and st["erste"] is None, json.dumps(st, ensure_ascii=False)[:900])
        print(f"Gegenprobe {art}: {st['faelle']} Faelle, Aufrufe {st['gleich']}/{st['aufrufe']}, Laeufe {st['laeufe_gleich']}/{st['laeufe']}")

    # --------------------------------------------------------------------------------------------------------------
    # M13 Nachrechnen gegen den Recorder (Teil A, gespeichert): die vier Fertigmeldungen aus den echten Ereignissen der Anlage
    # (tests/geraete_meldungen_faelle/recorder_2026-12-02.json.gz, Personen und Kennungen als Platzhalter; werkzeuge/geraete_meldungen_nachrechnen.py)
    # --------------------------------------------------------------------------------------------------------------
    LESUNG = os.path.join(os.path.dirname(FAELLE), "recorder_2026-12-02.json.gz")
    lesung = json.load(gzip.open(LESUNG, "rt", encoding="utf-8"))
    k = GL.konfig_anlage()
    auts = {f.automation for f in k.fertig}
    sz = {"name": "recorder_a", "start": lesung["von"] + 1.0, "anfang_art": "anhaengen", "ende": lesung["bis"] + 600,
          "konfig": GL.konfig_als_json(M.Konfiguration(k.fertig, (), None)), "sonne": [],
          "anfang": {"geraete": None, "dosen": {}, "speicherladen": None, "merker": {}, "zuletzt": None},
          "schritte": [[t, "ereignis", typ, d, rest[0] if rest else None] for t, typ, d, *rest in lesung["ereignisse"] if t > lesung["von"] + 1.0]
          + [[t, "stopp" if n == "homeassistant_stop" else "start"] for n, t in lesung["starts"]
             if n in ("homeassistant_stop", "homeassistant_started") and lesung["von"] + 1.0 < t < lesung["bis"]]}
    kern = [a for a in GL.kern_fahren(sz)["aufrufe"] if a[1] in auts]
    echt = [a for a in lesung["aufrufe"] if a[1] in auts and a[2] != "media_player"]
    paare = [(e, x) for e, x in zip(sorted(echt, key=lambda a: (a[1], a[0])), sorted(kern, key=lambda a: (a[1], a[0])))]
    gleich = sum(1 for e, x in paare if e[1:4] == x[1:4] and abs(e[0] - x[0]) <= 1.0 and M.gleich_wie_ha(GL.wie_blueprint(x[4]), e[4]))
    check(f"M13 Nachrechnen: die {len(echt)} echten Aufrufe der Fertigmeldungen (22.11. bis 02.12.) kommen aus dem Kern genau so, binnen 1 s",
          len(echt) > 0 and len(kern) == len(echt) and gleich == len(echt), f"echt {len(echt)}, Kern {len(kern)}, gleich {gleich}")
    print(f"Nachrechnen A: {gleich} von {len(echt)} echten Aufrufen gleich")

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
