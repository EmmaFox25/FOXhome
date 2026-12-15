"""Pruefungen fuer Baustein 1, die Ladestand-Schaetzung (schatten.py), im Betrieb gegen die Attrappe.

Betreiber 29.11.2026: "Ja, Schatten bauen". Geprueft wird der Weg von HA zum Kern und zurueck: Anmeldung an den Quellen, Start
erst mit HA, Wechsel, Wecker zum naechsten Termin, volle Minute, die Berichtigung von Hand, die Meldung, Rechenfehler, Abmelden.

Seit Stufe 2d der Gliederung, Schritt 8 (10.12.2026, FOXcar, Teil 8d-A) ist Baustein 1 immer uebernommen, auch mit einem gespeicherten
false unter "FOXcar uebernehmen" (so richtet diese Pruefung ein): Die Meldung schickt er selbst ans Handy (bis dahin stand sie im
Schatten nur im Attribut, und V13 hiess: kein Dienstaufruf), er folgte jedem Helfer, den jemand schrieb (bis dahin nicht den 8
Automationen; die Pruefung dazu ist weg; seit Stufe 5c2b liest er keine Helfer mehr), und gelesen wird am Objekt (z, gefolgt, meldung, fehler): Den Sensor des Schattens (seit Stufe
2c nicht mehr angelegt, bis dahin durch die Klasse) gibt es nicht mehr, mit ihm gehen die Pruefungen seines Namens, seiner Abfrage und
wann er sich meldet. Den Topf Laden zeigt die FOXcar-Entitaet "Strom Laden". Seit Teil 8d-C gibt es auch 3a und 4a immer: die laufende
Fahrt, Merker und Fenster der Vorklimatisierung liest er bei ihnen ueber die Quellenweiche, bei HA hoert er auf die uebrigen 14 Quellen.

Seit Stufe 5c2b (12.12.2026) liest er keine Helfer mehr: Er beginnt mit seinem eigenen Speicher (hier gelegt wie nach einem frueheren
Lauf), ohne ihn mit den Vorgaben des Kerns, und von Hand berichtigt man den Ladestand mit dem Dienst foxhome.ladestand_setzen (bis dahin
schrieb man einen seiner 16 Helfer in HA, aus denen er beim ersten Start auch nahm).

Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_schatten.py
"""

from __future__ import annotations

import asyncio
import importlib
import os
import sys
import tempfile
from datetime import datetime, timezone
from types import SimpleNamespace
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

S = importlib.import_module("custom_components.foxhome.schatten")
L = importlib.import_module("custom_components.foxhome.kern.ladestand")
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


def Z(state, geaendert, gemeldet=None, attributes=None, kontext=None):
    return A.Zustand(state, attributes, geaendert=geaendert, gemeldet=gemeldet, kontext=kontext)


def wecken(eintrag, ts):
    """Ein Wecker von async_track_point_in_utc_time feuert einmal und ist dann verbraucht (wie in HA)."""
    eintrag[2] = False
    eintrag[1](datetime.fromtimestamp(ts, tz=timezone.utc))


t0 = T(29, 20, 0)
hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_schatten_"))
q = S.QUELLEN  # bis Stufe 5c2b dazu h = S.HELFER (16 Helfer in HA)
hass.states.werte.update({
    q["app"]: Z("unavailable", T(29, 12, 30)),
    q["tibber"]: Z("75", T(29, 13, 0), t0 - 30),
    q["ziel"]: Z("80", T(29, 1, 43)),
    q["auto_laedt"]: Z("off", T(29, 12, 10), t0 - 30),
    q["bewegung"]: Z("off", T(29, 12, 20)),
    q["zuendung"]: Z("off", T(29, 12, 20)),
    q["tempo"]: Z("0.0", T(29, 12, 20)),
    q["zaehler"]: Z("400.000", T(29, 12, 0)),
    q["leistung"]: Z("0.0", T(29, 12, 0)),
    q["stecker"]: Z("Available", T(29, 12, 0)),
    q["box"]: Z("Frei", T(29, 12, 0)),
    q["freigabe"]: Z("unavailable", T(29, 12, 0)),
    # seit Stufe 5c2b ohne die laufende Fahrt und den Merker der Vorklimatisierung (Helfer; er liest sie nur bei 4a und 3a)
    q["vorklima_fenster"]: Z("off", T(29, 7, 30)),
    S.HA_SCHAETZUNG: Z("75.5", T(29, 13, 0)),
})
# Seit Stufe 5c2b (12.12.2026) beginnt er mit seinem eigenen Speicher, hier gelegt wie nach einem frueheren Lauf: der Stand, den bis dahin
# HAs Helfer hielten und aus dem er beim ersten Start nahm. Ohne Speicher beginnt er mit den Vorgaben des Kerns (Pruefung nach dem Start).
A.SPEICHER[S.SPEICHER_SCHLUESSEL] = {"felder": {
    "anker": 75.5, "zaehler_anker": 400.0, "topf_anker": 90.0, "anker_zeit": T(29, 13, 0), "quelle": "tibber", "versatz": 3.22,
    "versatz_zeit": T(29, 11, 41), "punkte_je_kwh": 1.152, "laden": 90.0, "heizen": 10.0, "neben": 0.3, "offen": 0.0, "fenster": 0.0,
    "zaehlerstand": 400.0, "klasse": "laedt", "fenster_start": "", "ladeart": "aus", "ladeart_seit": T(29, 12, 0), "geschaetzt": 75.5,
    "vom_auto": False}, "uebernommen": True}
for liste in (A.ZUSTANDSHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.TAKTE):
    liste.clear()
eintrag = A.Eintrag(options=A.ALTE_SCHALTER)  # die vier alten Schalter aus (A.ALTE_SCHALTER)
hass.register_fehlt = set(A.OHNE_LADESTATION)  # seit Stufe 2d, Schritt 8 ohne Ladestation keine Box (bis dahin mit den alten Schaltern)
ok = asyncio.run(paket.async_setup_entry(hass, eintrag))
schatten = eintrag.runtime_data.schatten
U = importlib.import_module("custom_components.foxhome.uebernahme")

# --------------------------------------------------------------------------------------------------------------
# Anmeldung und Start
# --------------------------------------------------------------------------------------------------------------
gehoert = set()
for ids, f in A.ZUSTANDSHOERER:
    if getattr(f, "__self__", None) is schatten:
        gehoert |= set(ids)
# seit Stufe 2d, Schritt 8 (10.12.2026) ohne automation_triggered (bis dahin fuer den Kontextfilter der 8 Automationen). Seit Teil 8d-C
# gibt es 3a und 4a immer (auch mit gespeichertem false unter "FOXcar uebernehmen"): die laufende Fahrt, Merker und Fenster der
# Vorklimatisierung liest der Schatten bei ihnen ueber die Quellenweiche, nicht bei HA (bis dahin hoerte er hier auf alle 17 Quellen)
GEBUNDEN = {"fahrt", "vorklima_merker", "vorklima_fenster"}
# Seit Stufe 5c2b haben laufende Fahrt und Merker der Vorklimatisierung keine Quelle in HA mehr (None; bis dahin Helfer), und er hoert
# auf keinen seiner 16 Helfer mehr
check("LS Schatten: hoert auf die 14 Quellen bei HA, die nicht an der Quellenweiche haengen (laufende Fahrt, Merker und Fenster der "
      "Vorklimatisierung liefern seit Teil 8d-C immer 4a und 3a), auf die volle Minute (Sekunde 0), auf kein Ereignis des Busses und seit "
      "Stufe 5c2b auf keinen Helfer (bis dahin auf alle 16)",
      ok is True and gehoert == {e for r, e in q.items() if r not in GEBUNDEN} and None not in gehoert and len(gehoert) == 14
      and len(q) == 17 and {r for r, e in q.items() if e is None} == {"fahrt", "vorklima_merker"} and not hasattr(S, "HELFER")
      and set(schatten.gebunden) == GEBUNDEN
      and not [art for art, f in hass.bus.hoerer if getattr(f, "__self__", None) is schatten]
      and [s for f, s in A.MINUTEN if getattr(f, "__self__", None) is schatten] == [0]
      and sum(1 for f in A.STARTS if getattr(f, "__self__", None) is schatten) == 1,
      f"{sorted(map(str, gehoert ^ {e for r, e in q.items() if r not in GEBUNDEN}))} {sorted(schatten.gebunden)}")
A.wechsel(hass, q["tibber"], Z("74", t0 - 5, t0 - 5), t0 - 5)
check("LS Schatten: vor dem Start von HA rechnet er nichts (die Automationen hoeren dann auch noch nicht)",
      schatten.z is None and not schatten.bereit)
A.STARTS[0](hass)
z = schatten.z
check("LS Schatten: beim Start nimmt er seinen Speicher (Anker 75,5, Toepfe, Versatz, Zeit des Ankers; bis Stufe 5c2b beim ersten Start "
      "HAs Helfer) und rechnet selbst",
      schatten.bereit and z.anker == 75.5 and z.topf_anker == 90.0 and z.laden == 90.0 and z.versatz == 3.22
      and z.anker_zeit == T(29, 13, 0) and z.quelle == "tibber" and z.klasse == "laedt" and z.geschaetzt == 75.5
      and z.ladeart == "aus", f"{z}")
zo = schatten.zustand_ohne_speicher()
check("LS Schatten: ohne Speicher (erster Start) begaenne er seit Stufe 5c2b mit den Vorgaben des Kerns (kein Anker, kein Versatz, keine "
      "Punkte je kWh, keine Toepfe, keine Quelle) und dem Zustand der Vorlagen von HA (hier die Schaetzung 75,5); bis dahin mit HAs Helfern",
      zo == S.L.Zustand(geschaetzt=75.5, vom_auto=False) and zo.anker is None and zo.versatz is None and zo.punkte_je_kwh is None
      and zo.laden is None and zo.quelle == "", str(zo))

# --------------------------------------------------------------------------------------------------------------
# Wechsel einer Quelle: neuer App-Wert ohne Paar -> Anker = App + Versatz (52)
# --------------------------------------------------------------------------------------------------------------
t1 = T(29, 20, 5)
A.wechsel(hass, q["app"], Z("71.5", t1, t1), t1)
check("LS Schatten: App 71,5 ohne Paar -> Anker 71,5 + 3,22 = 74,72, Schaetzung 74,7, Quelle app",
      schatten.z.anker == 74.72 and schatten.z.geschaetzt == 74.7 and schatten.z.quelle == "app",
      f"{schatten.z.anker} {schatten.z.geschaetzt}")
z_vorher = schatten.z
A.wechsel(hass, q["app"], Z("71.5", t1, t1 + 30, attributes={"x": 1}), t1 + 30)
# Teil 4: in HA ist das ein state_changed; die Vorlagen, die die Entitaet lesen, rechnen neu (die App liest keine), die Ausloeser der
# Automationen (Wechsel des Zustands) laufen nicht. Bis dahin erwartete diese Pruefung gar keinen Schritt.
check("LS Schatten: nur ein Attribut der Quelle aendert sich (gleicher Zustand, gleicher Wechsel): kein Ausloeser, der Stand bleibt",
      schatten.z == z_vorher and schatten.z.anker == 74.72)

# --------------------------------------------------------------------------------------------------------------
# Berichtigung von Hand: seit Stufe 5c2b der Dienst foxhome.ladestand_setzen (Schatten.ladestand_setzen; der Dienst selbst am Ende). Bis
# dahin schrieb man einen Helfer, und er folgte jedem Schreiber (bis Stufe 2d, Schritt 8 nicht den 8 Automationen: Kontextfilter, mit
# seiner Pruefung weg); die Pruefungen dazu (Anker und Quelle wie die alte Vorklimatisierung, Punkte je kWh von Hand) sind weg.
# --------------------------------------------------------------------------------------------------------------
t_hand = t1 + 35
gelang = schatten.ladestand_setzen(74.0, t_hand)
check("LS Schatten: Ladestand setzen (74 %) stellt den Anker sofort: Quelle hand, Anker-Zeit jetzt, Zaehler- und Topf-Anker auf dem "
      "Stand von jetzt, die Schaetzung zeigt 74; gefolgt nennt das Feld",
      gelang is True and schatten.z.anker == 74.0 and schatten.z.quelle == "hand" and schatten.z.anker_zeit == t_hand
      and schatten.z.zaehler_anker == 400.0 and schatten.z.topf_anker == 90.0 and schatten.z.geschaetzt == 74.0
      and schatten.gefolgt == {"zeit": S.iso(t_hand), "feld": "anker", "wert": 74.0} and schatten.fehler is None,
      f"{schatten.z} {schatten.gefolgt}")

# --------------------------------------------------------------------------------------------------------------
# Wecker: der Zaehlerschritt wartet 1 s (82), der Wecker steht auf dem Termin
# --------------------------------------------------------------------------------------------------------------
t2 = T(29, 20, 10)
hass.states.werte[q["stecker"]] = Z("Charging", t2 - 60)
hass.states.werte[q["auto_laedt"]] = Z("on", t2 - 30, t2 - 5)
A.wechsel(hass, q["leistung"], Z("10.5", t2 - 1, t2 - 1), t2 - 1)
check("LS Schatten: Leistung 10,5 kW, das Auto meldet laden seit 30 s -> Ladeart laedt", schatten.z.ladeart == "laedt",
      str(schatten.z.ladeart))
A.wechsel(hass, q["zaehler"], Z("400.088", t2, t2), t2)
aktiv = [w for w in A.WECKER if w[2]]
check("LS Schatten: der Wecker steht genau 1 s nach dem Zaehlerschritt, noch nichts gebucht",
      len(aktiv) == 1 and abs(aktiv[0][0].timestamp() - (t2 + 1)) < 1e-6 and schatten.z.laden == 90.0, f"{aktiv}")
laden_vorher = schatten.z.laden
wecken(aktiv[0], t2 + 1)
check("LS Schatten: nach dem Wecken 0,088 kWh ins Laden, Zaehlerstand nachgezogen, kein Wecker mehr",
      abs(schatten.z.laden - (laden_vorher + 0.088)) < 1e-9 and schatten.z.zaehlerstand == 400.088
      and not [w for w in A.WECKER if w[2]], f"{schatten.z.laden} {schatten.z.zaehlerstand}")
strom_laden = next(e for e in hass.entitaeten if A.name_in_ha(e) == "FOXcar Strom Laden")
check("LS Schatten: den Topf Laden zeigt die FOXcar-Entitaet Strom Laden (bis Stufe 2d, Schritt 8 auch das Attribut des Sensors)",
      strom_laden.native_value == round(schatten.z.laden, 3), f"{strom_laden.native_value} {schatten.z.laden}")
# Teil 4 (Fund 3): der Speicher haelt auch den Zustand der Vorlagen (HA haelt ihn als RestoreSensor ueber den Start)
felder = schatten._daten()["felder"]
zr = schatten.zustand_aus_speicher(felder)
check("LS Schatten: der Speicher haelt Ladeart, ihren Wechsel, die Schaetzung und vom Auto; zurueckgelesen dieselben Werte",
      felder.get("ladeart") == "laedt" and zr.ladeart == "laedt" and zr.ladeart_seit == schatten.z.ladeart_seit
      and zr.geschaetzt == schatten.z.geschaetzt and zr.vom_auto == schatten.z.vom_auto, f"{felder.get('ladeart')} {zr.geschaetzt}")

# Kleiner Schritt, der die Schaetzung nicht aendert (bis Stufe 2d, Schritt 8 die Pruefung: der Sensor meldet sich nicht, H18)
A.wechsel(hass, q["zaehler"], Z("400.089", t2 + 15, t2 + 15), t2 + 15)
wecken([w for w in A.WECKER if w[2]][0], t2 + 16)

# --------------------------------------------------------------------------------------------------------------
# Volle Minute und Meldung nach einer Pause (bis Stufe 2d, Schritt 8 nur als Attribut)
# --------------------------------------------------------------------------------------------------------------
A.MINUTEN[0][0](datetime.fromtimestamp(T(29, 20, 11), tz=timezone.utc))
check("LS Schatten: die volle Minute laeuft durch den Kern (Ladeart bleibt laedt)", schatten.z.ladeart == "laedt" and schatten.fehler is None)
# Teil 4 (Fund 2): "Ladeart vom Auto" rechnet wie HAs Vorlage nur beim Start, zur vollen Minute und bei Wechseln des Ladestatus (auch nur
# der Attribute), nicht bei Wechseln anderer Quellen; frisch heisst unter 5 min seit der letzten Meldung des Autos (hier t2 - 5)
check("LS Schatten: zur vollen Minute rechnet vom Auto neu (Meldung 65 s alt -> an)", schatten.vom_auto() is True and schatten.werte()[-1] is True)
A.wechsel(hass, q["tempo"], Z("0.5", t2 + 400, t2 + 400), t2 + 400)
check("LS Schatten: ein Wechsel einer anderen Quelle (Tempo, Meldung jetzt 405 s alt) rechnet vom Auto nicht neu", schatten.vom_auto() is True)
A.wechsel(hass, q["auto_laedt"], Z("on", t2 - 30, t2 - 5, attributes={"x": 1}), t2 + 401)
check("LS Schatten: nur Attribute des Ladestatus (state_changed) rechnen vom Auto neu (406 s -> aus)", schatten.vom_auto() is False)
hass.states.werte[q["auto_laedt"]] = Z("on", t2 - 30, t2 - 5)
t3 = T(29, 23, 30)
hass.states.werte[q["freigabe"]] = Z("on", t3 - 600)
A.wechsel(hass, q["freigabe"], Z("off", t3, t3), t3)
wecker = [w for w in A.WECKER if w[2]]
check("LS Schatten: Pause (Freigabe an -> aus): Wecker in 5 min", len(wecker) == 1 and abs(wecker[0][0].timestamp() - (t3 + 300)) < 1e-6)
wecken(wecker[0], t3 + 300)
m = schatten.meldung
check("LS Schatten: kein App-Wert nach 5 min: die Meldung, nach 23 Uhr still",
      m is not None and m["still"] is True and "Ladung um 23:30 pausiert" in m["text"] and m["art"] == "kein_app_wert", str(m))
# Seit Stufe 2d, Schritt 8 schickt Baustein 1 sie selbst (bis dahin im Schatten kein einziger Dienstaufruf, V13)
gerufen = [argumente for argumente, _ in hass.services.echte_aufrufe()]
check("V13 Schatten: in Start, Wechseln und Weckern kein Dienstaufruf, die Meldung genau einmal ans Handy, nach 23 Uhr passiv",
      [g[:2] for g in gerufen] == [("notify", U.HANDY_DIENST)] and gerufen[0][2]["title"] == f"{S.AUTO_NAME}: kein Wert vom Auto"
      and gerufen[0][2]["message"] == m["text"] and gerufen[0][2]["data"] == {"push": {"interruption-level": "passive"}}, str(gerufen))

# Teil 4 (Saat 3): ein Zwischenstand der Schaetzung im Schritt (82 nach einer Wartezeit: Laden, dann offen = 0) erreicht die Entitaeten
# und, uebernommen, die Leser der Quellenweiche vor dem Endstand, in derselben Folge, in der HAs Vorlage beide Zustaende schreibt
echt_schritt = S.L.schritt
gesehen, geliefert = [], []


def mit_zwischenstand(z, q, e):
    erg = echt_schritt(z, q, e)
    hoch = S.L.Zustand(**{**erg.zustand.__dict__, "geschaetzt": round((erg.zustand.geschaetzt or 0.0) + 6.5, 1)})
    return S.L.Ergebnis(erg.zustand, erg.meldungen, erg.spur, (hoch,))


def melder():
    gesehen.append(schatten.werte()[1])


schatten.werte_zuhoerer.append(melder)
weg = schatten.abonnieren(lambda wert, alt, neu, jetzt: geliefert.append(neu.zustand) if wert == "geschaetzt" else None)
S.L.schritt = mit_zwischenstand
try:
    schatten._schritt(S.L.Ereignis("minute"), t3 + 330)
finally:
    S.L.schritt = echt_schritt
    schatten.werte_zuhoerer.remove(melder)
    weg()
g = schatten.z.geschaetzt
check("LS Schatten: ein Zwischenstand der Schaetzung geht vor dem Endstand an die Entitaeten und die Leser der Quellenweiche",
      gesehen == [round(g + 6.5, 1), g] and geliefert == [S.ha_text(round(g + 6.5, 1)), S.ha_text(g)], f"{gesehen} {geliefert}")

# --------------------------------------------------------------------------------------------------------------
# Rechenfehler und Abmelden
# --------------------------------------------------------------------------------------------------------------
echt = S.L.schritt


def kaputt(*_):
    raise ValueError("Probe")


S.L.schritt = kaputt
try:
    A.wechsel(hass, q["tibber"], Z("73", t3 + 400, t3 + 400), t3 + 400)
finally:
    S.L.schritt = echt
check("LS Schatten: ein Rechenfehler stoert HA nicht, fehler nennt ihn, der Zustand bleibt",
      "ValueError" in (schatten.fehler or "") and schatten.z is not None)
A.wechsel(hass, q["tibber"], Z("72", t3 + 460, t3 + 460), t3 + 460)
check("LS Schatten: beim naechsten Schritt ist der Fehler wieder weg", schatten.fehler is None)
# --------------------------------------------------------------------------------------------------------------
# Der Dienst foxhome.ladestand_setzen (seit Stufe 5c2b; uebernahme.auto_dienste_anmelden meldet ihn nur mit dem Auto an). Hier am Ende:
# ohne Zeit nimmt er die Uhr der Maschine, nicht die der Pruefung.
# --------------------------------------------------------------------------------------------------------------
FEHLER_DIENST = importlib.import_module("homeassistant.exceptions").ServiceValidationError


def dienst(holen, prozent):
    """Der Rumpf des Dienstes wie in HA (das Schema prueft HA vorher); gibt den Text eines Fehlers fuer den Aufrufer oder None."""
    rumpf, _ = S.auto_dienste(holen)["ladestand_setzen"]
    try:
        asyncio.run(rumpf(SimpleNamespace(data={"prozent": prozent})))
    except FEHLER_DIENST as fehler:
        return str(fehler)
    return None


check("LS Dienst: Ladestand setzen hat ein Feld, prozent: eine Zahl von 0 bis 100 (Display-Skala), auch als Text",
      set(S.auto_dienste(lambda: schatten)) == {"ladestand_setzen"}
      and S.SCHEMA_LADESTAND_SETZEN == {"prozent": ("All", ("Coerce", float), ("Range", 0, 100))}, str(S.SCHEMA_LADESTAND_SETZEN))
check("LS Dienst: ohne Auto lehnt er ab (der Aufrufer sieht den Grund)", dienst(lambda: None, 50) == "FOXhome: kein Auto eingerichtet")
anker_vorher = schatten.z.anker
schatten.bereit = False
try:
    abgelehnt = dienst(lambda: schatten, 50)
finally:
    schatten.bereit = True
check("LS Dienst: vor dem Start lehnt er ab (bitte gleich noch einmal), der Anker bleibt",
      "noch nicht bereit" in (abgelehnt or "") and schatten.z.anker == anker_vorher, str(abgelehnt))
check("LS Dienst: bereit setzt er den Ladestand (73 als Text), Quelle hand",
      dienst(lambda: schatten, "73") is None and schatten.z.anker == 73.0 and schatten.z.quelle == "hand" and schatten.fehler is None,
      f"{schatten.z.anker} {schatten.z.quelle} {schatten.fehler}")
check("LS Dienst: der Schatten hat kein von_hand (so fragt die Quellenweiche einen Erzeuger, ob ein Wert von Hand kam; beim Bau von 5c2b "
      "verdeckte die Methode des Dienstes unter diesem Namen die Frage, und 3a verlor jeden Wechsel von 1)",
      not hasattr(S.Schatten, "von_hand") and callable(getattr(S.Schatten, "ladestand_setzen", None)))

for abmelden in list(eintrag.beim_entladen):
    abmelden()
check("LS Schatten: Entladen meldet alles ab (Quellen, Minute, Start, Wecker, der Bus; bis Stufe 5c2b auch die Helfer)",
      not A.ZUSTANDSHOERER and not A.MINUTEN and not A.STARTS and not [w for w in A.WECKER if w[2]] and not hass.bus.hoerer)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
