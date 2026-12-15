"""Pruefungen fuer die vorbereitete Uebernahme von Baustein 1 und 2 (uebernahme.py, die FOXcar-Entitaeten in sensor.py, der
eigene Speicher und die Einstellungen in schatten.py, schatten_meldungen.py, config_flow.py) im Betrieb gegen die Attrappe.

Muster26 30.11.2026 auf "8 sinnvolle Entitaeten statt 21 Helfern und 8 Vorlagen, die Zwischenwerte haelt FOXhome selbst":
"Ja, so vorbereiten". Eingeschaltet wird die Uebernahme erst auf sein Ja. Geprueft wird:
- im Schatten (Standard): die 8 FOXcar-Entitaeten zeigen FOXhomes Werte und melden sich nur bei neuen Werten; kein
  Dienstaufruf; beide Schatten speichern ihren Stand;
- uebernommen: Beginn mit dem eigenen Speicher statt der Helfer von HA; Meldungen und das Ausschalten des Waechters gehen
  hinaus, Helferwerte nicht; HAs Aufrufe werden nicht mehr verglichen;
- Uebernahme wieder aus: seit Stufe 2d der Gliederung (Schritt 5, 09.12.2026) keine Rueckgabe mehr (bis dahin ging der letzte
  Stand einmal in die alten Helfer): kein Aufruf, beide Schatten beginnen mit den Helfern von HA, ERLAUBT nennt sie nicht mehr;
- Einstellungen (Dialog, Neuladen bei Aenderung), Speichern beim Entladen, der Ausfuehrer (nur die erlaubte Liste, Fehler).
Seit Teil 0 der Uebernahme von FOXcar (03.12.2026) dazu: ein Schalter "FOXcar uebernehmen" fuer 1 und 2 mit dem Uebergang von den
beiden alten Schaltern (einmal gewarnt), und der Ausfuehrer je Ziel: erlaubte und verweigerte Ziele, mehrere Ziele, ohne Ziel, ein
fehlendes oder nicht verfuegbares Ziel und ein nicht angemeldeter notify-Dienst (ausgelassen, kein Fehler).
Seit Stufe 2d der Gliederung, Schritt 8 (10.12.2026, FOXcar, Teil 8d-A) sind Baustein 1 und 2 immer uebernommen: Ein gespeichertes
false unter "FOXcar uebernehmen" schaltet sie nicht mehr aus (Teil 1 laeuft damit, Teil 3 ist umgekehrt: nach einer Uebernahme
beginnen beide mit ihrem Speicher, nicht mit den Helfern von HA), die Speicher sagen immer "uebernommen = ja". Mit den Schatten gehen
die Pruefungen ihrer Sensoren (seit Stufe 2c nicht mehr angelegt, bis dahin durch die Klasse) und des ruhenden Vergleichs. Seit Teil 8d-C
schaltet ein gespeichertes false auch 3a, 4a und 4b nicht mehr aus (uebernahme.foxcar_uebernommen ist weg): neben den 8 Entitaeten stehen
immer die vier von Laden steuern und FOXcar Fahrt, Baustein 2 wartet beim Start auf 3a (Quellenweiche).
Seit Stufe 5c2b (12.12.2026) liest FOXhome keine Helfer des Autos mehr: Baustein 1 beginnt auch beim ersten Start nur mit seinem Speicher
(Teil 1 legt ihn deshalb wie nach einem frueheren Lauf, speicher_1; ohne Speicher die Vorgaben des Kerns, geprueft in
tests/test_schatten.py), Baustein 2 haelt seine Merker nur im eigenen Speicher, den Waechter fuehrt FOXhome in den Einstellungen des Autos
(5c; Teil 2 legt ihn dort an), und der Ausfuehrer schaltet keinen Helfer mehr: Seine Ziele prueft Teil 5 am Eintrag ins Fahrtenbuch (bis
dahin am Ausschalten des Waechters).

Aufruf:  /opt/homebrew/bin/python3.14 -I -B tests/test_uebernahme.py
"""

from __future__ import annotations

import asyncio
import copy
import importlib
import json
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

S = importlib.import_module("custom_components.foxhome.schatten")
SM = importlib.import_module("custom_components.foxhome.schatten_meldungen")
U = importlib.import_module("custom_components.foxhome.uebernahme")
CF = importlib.import_module("custom_components.foxhome.config_flow")
C = importlib.import_module("custom_components.foxhome.const")  # seit Stufe 3f ohne uebernommen und UEBERNAHME_SCHALTER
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


class KalEintrag:
    def __init__(self, start, ende, beschreibung):
        self.start, self.end, self.description = start, ende, beschreibung


class Kalender:
    def __init__(self, eintraege):
        self.eintraege = eintraege

    async def async_get_events(self, hass, von, bis):
        return [e for e in self.eintraege if e.start < bis and e.end > von]


class Komponente:
    def __init__(self, kalender):
        self.kalender = kalender

    def get_entity(self, entity_id):
        return self.kalender if entity_id == SM.KALENDER else None


jetzt0 = datetime.now(timezone.utc).timestamp()
lang = jetzt0 - 3 * 86400
lokal = datetime.fromtimestamp(jetzt0, ZONE)
FAHRTEN = [KalEintrag(lokal - timedelta(days=d, hours=2), lokal - timedelta(days=d, hours=1, minutes=40),
                      f"Fahrt\nDaten: fmt=1;b=x;e=x;k0=1;k1=2;km=12.0;s0={80 - d};s1={79 - d};kwh=2.5;verbrauch=1;akku=1")
           for d in range(1, 6)]
q = S.QUELLEN  # bis Stufe 5c2b dazu h = S.HELFER (die 16 Helfer von 1 in HA)
qm, vm = SM.QUELLEN, SM.VORLAGEN  # bis Stufe 5c2b dazu hm = SM.HELFER (die 5 Helfer von 2)


def speicher_1(anker=75.5):
    """Seit Stufe 5c2b: der Speicher von Baustein 1 wie nach einem frueheren Lauf, mit dem Stand, den bis dahin HAs Helfer hielten und
    aus dem er beim ersten Start nahm."""
    return {"foxhome.ladestand": {"felder": {
        "anker": anker, "zaehler_anker": 400.0, "topf_anker": 90.0, "anker_zeit": jetzt0 - 7200, "quelle": "tibber", "versatz": 3.22,
        "versatz_zeit": jetzt0 - 9000, "punkte_je_kwh": 1.152, "laden": 90.0, "heizen": 10.0, "neben": 0.3, "offen": 0.0,
        "fenster": 0.0, "zaehlerstand": 400.0, "klasse": "laedt", "fenster_start": ""}, "uebernommen": True}}


def zustaende(anker="75.5"):
    return {
        q["app"]: Z("unavailable", jetzt0 - 7200), q["tibber"]: Z("75", jetzt0 - 3600), q["ziel"]: Z("80", lang),
        q["auto_laedt"]: Z("off", jetzt0 - 3600), q["bewegung"]: Z("off", jetzt0 - 7200), q["zuendung"]: Z("off", jetzt0 - 7200),
        q["tempo"]: Z("0.0", jetzt0 - 7200), q["zaehler"]: Z("400.000", jetzt0 - 3600), q["leistung"]: Z("0.0", jetzt0 - 3600),
        q["stecker"]: Z("Available", jetzt0 - 3600), q["box"]: Z("Frei", jetzt0 - 3600), q["freigabe"]: Z("on", jetzt0 - 3600),
        q["vorklima_fenster"]: Z("off", lang),
        # seit Stufe 5c2b ohne laufende Fahrt und Merker der Vorklimatisierung (Helfer; 1 liest sie bei 4a und 3a) und ohne die 16
        # Helfer von 1 (ihr Stand steht in speicher_1)
        qm["soc"]: Z(anker, jetzt0 - 7200), qm["ziel"]: Z("80", lang), qm["ladeart"]: Z("aus", jetzt0 - 3600),
        qm["bordspannung"]: Z("12.71", jetzt0 - 600), qm["ort"]: Z("not_home", jetzt0 - 7200), qm["km_stand"]: Z("12345.6", jetzt0 - 7200),
        # seit Stufe 5c2b ohne Akku netto, Reserve und Waechter (Helfer; 2 liest sie bei 5c, mit den Vorgaben 77,0, 20,0 und aus; den
        # Waechter an legt Teil 2 in den Speicher von 5c) und ohne die 5 Helfer von 2 (seine Merker haelt er nur im eigenen Speicher)
        vm["restladezeit"]: Z("unknown", jetzt0 - 3600), vm["erreicht_um"]: Z("unknown", jetzt0 - 3600),
    }


def aufbauen(optionen=None, speicher=None, anker="75.5", alte_schalter=True, ladestation=False):
    for liste in (A.ZUSTANDSHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.TAKTE):
        liste.clear()
    A.SPEICHER.clear()
    A.AUSSTEHEND.clear()
    A.SPEICHER.update(copy.deepcopy(speicher or {}))
    hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_uebernahme_"))
    hass.states.werte.update(zustaende(anker))
    hass.data["calendar"] = Komponente(Kalender(FAHRTEN))
    if not ladestation:
        hass.register_fehlt = set(A.OHNE_LADESTATION)  # seit Stufe 2d, Schritt 8 ohne Ladestation keine Box (bis dahin mit den alten Schaltern)
    # ohne Angabe die vier alten Schalter aus (A.ALTE_SCHALTER, bis Stufe 3f VOR_2D); alte_schalter=False: die Einstellungen, wie sie sind
    eintrag = A.Eintrag(options={**A.ALTE_SCHALTER, **(optionen or {})} if alte_schalter else dict(optionen or {}))
    asyncio.run(paket.async_setup_entry(hass, eintrag))
    for e in hass.entitaeten:
        asyncio.run(e.async_added_to_hass())
    return hass, eintrag, eintrag.runtime_data


def starten(hass):
    for f in list(A.STARTS):
        f(hass)


FE = importlib.import_module("custom_components.foxhome.foxcar_einstellungen")


def foxcar(hass):
    """Die Sensoren am Geraet FOXcar mit ihren Namen wie in HA (Stufe 1); die zwoelf Einstellungen des Autos (seit Stufe 5c1, eigene
    Plattformen) prueft tests/test_foxcar_einstellungen.py."""
    return {A.name_in_ha(e): e for e in hass.entitaeten
            if (A.name_in_ha(e) or "").startswith("FOXcar") and not isinstance(e, FE.EinstellungEntitaet)}


def dienste(hass):
    return [(a[0][0], a[0][1], a[0][2]) for a in hass.services.echte_aufrufe()]


def wecken_bis(ts):
    while True:
        offen = sorted((w for w in A.WECKER if w[2]), key=lambda w: w[0])
        if not offen or offen[0][0].timestamp() > ts:
            return
        w = offen[0]
        w[2] = False
        w[1](w[0])


# --------------------------------------------------------------------------------------------------------------
# 1. Mit den Schaltern aus (A.ALTE_SCHALTER; bis Stufe 2d der Standard): bis Stufe 2d, Schritt 8 im Schatten, seitdem 1 und 2 uebernommen,
#    seit Teil 8d-C auch 3a, 4a und 4b
# --------------------------------------------------------------------------------------------------------------
hass, eintrag, system = aufbauen(speicher=speicher_1())  # seit Stufe 5c2b mit dem Speicher von 1 (bis dahin nahm er HAs Helfer)
# Seit Teil 8d-C (10.12.2026) stehen neben den 8 immer die vier von Laden steuern (3a) und FOXcar Fahrt (4a), bis dahin nur mit "FOXcar
# uebernehmen" (ihre Pruefungen: tests/test_uebernahme_laden.py, tests/test_uebernahme_fahrtenbuch.py); die Pruefungen hier gelten den 8.
# Seit Stufe 5c2a (12.12.2026) dazu km-Stand und Parkplatz des Fahrtenbuchs (4a; geprueft in tests/test_uebernahme_fahrtenbuch.py, Teil D).
DAZU_3A_4A = ["FOXcar Ladeziel", "FOXcar Box Ladeplan Start", "FOXcar Vorklima", "FOXcar Nachladen", "FOXcar Fahrt", "FOXcar km-Stand",
              "FOXcar Parkplatz"]
fx_alle = foxcar(hass)
fx = {n: e for n, e in fx_alle.items() if n not in DAZU_3A_4A}
# Seit Stufe 1 der Gliederung (09.12.2026): feste Kennungen, Namen wie in HA; Ladeart und Restladezeit stehen am Geraet FOXcar Box
check("UE die 8 FOXcar-Entitaeten: feste Kennungen (sensor.foxcar_...), Namen wie in HA, Einheiten und Klassen; seit Teil 8d-C dazu "
      "immer die vier von 3a und FOXcar Fahrt, seit Stufe 5c2a km-Stand und Parkplatz",
      sorted(set(fx_alle) - set(fx)) == sorted(DAZU_3A_4A)
      and list(fx) == ["FOXcar Ladestand", "FOXcar Box Ladeart", "FOXcar Strom Laden", "FOXcar Strom Klimatisierung",
                   "FOXcar Strom Nebenverbrauch", "FOXcar Box Restladezeit", "FOXcar Ladeziel erreicht", "FOXcar reicht noch"]
      and [e.entity_id for e in fx.values()] == ["sensor.foxcar_ladestand", "sensor.foxcar_ladeart", "sensor.foxcar_strom_laden",
                                                 "sensor.foxcar_strom_klimatisierung", "sensor.foxcar_strom_nebenverbrauch",
                                                 "sensor.foxcar_restladezeit", "sensor.foxcar_ladeziel_erreicht", "sensor.foxcar_reicht_noch"]
      and fx["FOXcar Ladestand"]._attr_native_unit_of_measurement == "%" and fx["FOXcar Strom Laden"]._attr_state_class == "total_increasing"
      and fx["FOXcar Strom Laden"]._attr_device_class == "energy" and fx["FOXcar Box Restladezeit"]._attr_native_unit_of_measurement == "min"
      and fx["FOXcar Ladeziel erreicht"]._attr_device_class == "timestamp" and fx["FOXcar reicht noch"]._attr_native_unit_of_measurement == "Tage"
      and all(e._attr_unique_id.startswith("eintrag1_foxcar_") for e in fx.values()))
check("UE seit Stufe 5c1 dazu die zwoelf Einstellungen des Autos am Geraet FOXcar, je mit fester Kennung",
      sorted(e.entity_id for e in hass.entitaeten if isinstance(e, FE.EinstellungEntitaet))
      == sorted(f.entity_id for f in FE.FELDER.values()) and len(FE.FELDER) == 12
      and all((A.name_in_ha(e) or "").startswith("FOXcar ") for e in hass.entitaeten if isinstance(e, FE.EinstellungEntitaet)))
check("UE HA fragt keine der 8 ab: jede meldet sich selbst, wenn sich ihr Wert aendert (vom_auto und 'erreicht um' zur vollen Minute)",
      all(e.should_poll is False for e in fx.values()), str([n for n, e in fx.items() if e.should_poll is not False]))
check("UE vor dem Start von HA zeigen sie nichts", all(e.native_value is None for e in fx.values()))
starten(hass)
ld = fx["FOXcar Ladestand"]
check("UE Ladestand wie HAs Schaetzung (75,5; seit Stufe 5c2b aus dem Speicher, bis dahin aus HAs Helfern), Anker, Quelle, Zeiten, "
      "Versatz und Punkte je kWh als Attribute",
      ld.native_value == 75.5 and ld.extra_state_attributes["anker"] == 75.5 and ld.extra_state_attributes["quelle"] == "tibber"
      and ld.extra_state_attributes["versatz"] == 3.22 and ld.extra_state_attributes["punkte_je_kwh"] == 1.152
      and ld.extra_state_attributes["anker_zeit"] == S.iso(jetzt0 - 7200), str(ld.extra_state_attributes))
check("UE Ladeart mit vom_auto: meldet das Auto seit ueber 5 min nichts (auto_laedt seit 1 h still), ist es nein",
      fx["FOXcar Box Ladeart"].extra_state_attributes == {"vom_auto": False}, str(fx["FOXcar Box Ladeart"].extra_state_attributes))
check("UE Ladeart aus; Strom Laden 90, Klimatisierung 10, Nebenverbrauch 0,3 kWh (die alten Toepfe)",
      fx["FOXcar Box Ladeart"].native_value == "aus" and fx["FOXcar Strom Laden"].native_value == 90.0
      and fx["FOXcar Strom Klimatisierung"].native_value == 10.0 and fx["FOXcar Strom Nebenverbrauch"].native_value == 0.3)
rn = fx["FOXcar reicht noch"]
check("UE reicht noch: Tage aus der Reserve beim Start, Verbrauch je Tag und 'seit Ladung' als Attribute (kein -1)",
      isinstance(rn.native_value, float) and rn.native_value > 0 and rn.extra_state_attributes["verbrauch_pro_tag"] > 0.3
      and isinstance(rn.extra_state_attributes["seit_ladung"], dict) and set(rn.extra_state_attributes["seit_ladung"]) == {"ab", "s", "km", "kwh", "n"},
      f"{rn.native_value} {rn.extra_state_attributes}")
check("UE ohne Laden: Restladezeit und Ladeziel erreicht unbekannt",
      fx["FOXcar Box Restladezeit"].native_value is None and fx["FOXcar Ladeziel erreicht"].native_value is None)
# bis Stufe 2d, Schritt 8 "im Schatten ruft FOXhome keinen einzigen Dienst"; seitdem uebernommen, beim Start ohne Anlass dazu
check("UE mit den Schaltern aus ruft FOXhome beim Start keinen einzigen Dienst", hass.services.echte_aufrufe() == [], str(dienste(hass)))
# Bis Stufe 2d, Schritt 8 hier die Sensoren der Schatten (durch die Klasse, seit Stufe 2c nicht mehr angelegt): "uebernommen" war nein.
# Bis Teil 8d-C speicherte Baustein 2 die Reserve nach dem Lesen des Fahrtenbuchs mit 10 s Verzoegerung nach (ohne 3a las er alles bei HA
# und speicherte sofort beim Start); seitdem wartet er auf 3a, liest dann das Fahrtenbuch, und das erste Speichern traegt die Reserve
check("UE beide Bausteine speichern ihren Stand beim Start sofort (seit Stufe 2d, Schritt 8 auch mit den Schaltern aus: uebernommen = "
      "ja); seit Teil 8d-C wartet Baustein 2 auf 3a (Quellenweiche), das erste Speichern traegt schon die Reserve nach dem Lesen des "
      "Fahrtenbuchs, nichts steht aus",
      A.SPEICHER["foxhome.ladestand"]["felder"]["anker"] == 75.5 and A.SPEICHER["foxhome.ladestand"]["uebernommen"] is True
      and A.SPEICHER["foxhome.meldungen"]["uebernommen"] is True and "foxhome.meldungen" not in A.AUSSTEHEND
      and len(system.meldungen.fahrten) > 0 and system.meldungen.z.reicht_tage is not None
      and A.SPEICHER["foxhome.meldungen"]["felder"]["reicht_tage"] == system.meldungen.z.reicht_tage
      and {"vorklima_merker", "ziel"} <= set(system.meldungen.gebunden),
      str((sorted(A.AUSSTEHEND), system.meldungen.z.reicht_tage, sorted(system.meldungen.gebunden))))
art_vorher = getattr(fx["FOXcar Box Ladeart"], "geschrieben", 0)
ld_vorher = getattr(ld, "geschrieben", 0)
t1 = jetzt0 + 60
A.wechsel(hass, q["app"], Z("71.5", t1), t1)
check("UE ein neuer App-Wert: der Ladestand meldet sich mit dem neuen Wert (71,5 + 3,22), die Ladeart nicht (unveraendert)",
      ld.native_value == 74.7 and getattr(ld, "geschrieben", 0) > ld_vorher and getattr(fx["FOXcar Box Ladeart"], "geschrieben", 0) == art_vorher,
      f"{ld.native_value} {getattr(ld, 'geschrieben', 0)} {ld_vorher}")
check("UE gespeichert wird verzoegert (10 s): der neue Anker wartet noch",
      A.SPEICHER["foxhome.ladestand"]["felder"]["anker"] == 75.5 and "foxhome.ladestand" in A.AUSSTEHEND)
asyncio.run(paket.async_unload_entry(hass, eintrag))
check("UE Entladen speichert den letzten Stand (der neue Anker steht im Speicher)", A.SPEICHER["foxhome.ladestand"]["felder"]["anker"] == 74.72,
      str(A.SPEICHER["foxhome.ladestand"]["felder"]["anker"]))

# --------------------------------------------------------------------------------------------------------------
# 2. Uebernommen (beide Bausteine)
# --------------------------------------------------------------------------------------------------------------
speicher = copy.deepcopy(A.SPEICHER)
speicher["foxhome.ladestand"]["felder"]["anker"] = 70.0  # anders als vorher (75,5; bis Stufe 5c2b HAs Helfer): so sieht man, woher er beginnt
# seit Stufe 5c2b der Waechter an im Speicher von 5c (bis dahin stand HAs Helfer auf an, und 5c nahm ihn beim ersten Start)
speicher["foxhome.foxcar_einstellungen"]["werte"]["waechter"] = True
hass, eintrag, system = aufbauen({"uebernahme_foxcar": True}, speicher)  # seit 03.12.2026 ein Schalter fuer 1 und 2
starten(hass)
fx = foxcar(hass)
check("UE uebernommen: beginnt mit dem eigenen Speicher (Anker 70,0; bis Stufe 5c2b stand daneben HAs Helfer mit 75,5)",
      system.schatten.z.anker == 70.0 and fx["FOXcar Ladestand"].native_value == 70.0, str(system.schatten.z.anker))
check("UE uebernommen: die Reserve beim Start rechnet, schreibt aber keinen Helfer (der Wert steht an 'FOXcar reicht noch')",
      not [d for d in dienste(hass) if d[0] in ("input_number", "input_text", "input_datetime")]
      and fx["FOXcar reicht noch"].native_value is not None, str(dienste(hass)))
t2 = jetzt0 + 120
SM_ = system.meldungen
A.wechsel(hass, qm["zuendung"], Z("on", t2), t2)
wecken_bis(t2 + 60)  # seit 30.11.2026 wartet der Lauf "an" bis 60 s auf das Ausschalten
gesendet = [d for d in dienste(hass) if d[0] == "notify"]
check("UE uebernommen: Auto eingeschaltet (Waechter an) -> FOXhome schickt die Meldung selbst (nach 60 s), den Merker behaelt es",
      len(gesendet) == 1 and gesendet[0][1] == "mobile_app_iphone_von_muster26" and gesendet[0][2]["title"] == "Auto eingeschaltet"
      and SM_.z.waechter_merker.startswith('{"t":'), str(gesendet))
A.wechsel(hass, qm["ort"], Z("home", t2 + 60), t2 + 60)
# Seit Stufe 5c1 (12.12.2026) ist der Waechter eine Einstellung von FOXhome (switch.foxcar_waechter): 2 schaltet ihn im Prozess aus,
# kein Dienst an den Helfer. Der Wechsel wirkt dann wirklich (die Attrappe fuehrte Dienste nie aus, der Helfer blieb an): 2 sieht ihn
# und meldet "Auto-Waechter aus" mit "wieder zu Hause", wie in HA nach dem Ausschalten des Helfers
wa = [d for d in dienste(hass) if d[0] == "notify" and d[2].get("title") == "Auto-Wächter aus"]
check("UE uebernommen: das Auto kommt heim -> FOXhome schaltet den Auto-Waechter aus (seit Stufe 5c1 die eigene Einstellung im Prozess, "
      "kein Dienst) und meldet es mit 'wieder zu Hause'",
      system.einstellungen.werte["waechter"] is False and system.einstellungen.herkunft["waechter"] == "eigen"
      and not [d for d in dienste(hass) if d[0] == "input_boolean"] and len(wa) == 1
      and wa[0][2]["message"].startswith("Das Auto ist wieder zu Hause."), str(dienste(hass)))
# bis Stufe 2d, Schritt 8 hier: "Aufrufe aus HA werden nicht mehr verglichen" (der Vergleich ist weg)
t3 = jetzt0 + 300
A.wechsel(hass, q["freigabe"], Z("off", t3), t3)
wecken_bis(t3 + 300)
pause = [d for d in dienste(hass) if d[0] == "notify" and d[2].get("title") == "Muster20: kein Wert vom Auto"]
check("UE uebernommen: 5 min nach der Pause ohne App-Wert schickt FOXhome die Meldung von Automation 54 (Titel, Text, Lautstaerke)",
      len(pause) == 1 and pause[0][2]["message"].startswith("Ladung um ") and "Schätzung: " in pause[0][2]["message"]
      and pause[0][2]["data"]["push"]["interruption-level"] in ("active", "passive"), str(pause))
check("UE uebernommen: nur Meldungen, kein einziger Helfer gesetzt (seit Stufe 5c1 auch der Waechter nicht: er ist FOXhomes)",
      {d[0] for d in dienste(hass)} == {"notify"} and system.meldungen.z.waechter_merker == "",
      str(({d[0] for d in dienste(hass)}, system.meldungen.z.waechter_merker)))
# bis Stufe 2d, Schritt 8 hier: "beide Schatten-Sensoren melden es der Karte" (die Sensoren sind weg)
check("UE uebernommen: der Speicher weiss es (uebernommen = ja)",
      A.SPEICHER["foxhome.ladestand"]["uebernommen"] is True and A.SPEICHER["foxhome.meldungen"]["uebernommen"] is True)
asyncio.run(paket.async_unload_entry(hass, eintrag))
nach_uebernahme = copy.deepcopy(A.SPEICHER)
# ein Merker, den es sonst nirgends gibt (bis Stufe 5c2b stand daneben HAs leerer Helfer): so sieht man unten, woher 2 beginnt (seit Stufe 5c1 leert der wirklich ausgeschaltete
# Waechter den Merker am Ende von Abschnitt 2, vorher blieb {"g":"zuhause"} stehen)
nach_uebernahme["foxhome.meldungen"]["felder"]["waechter_merker"] = '{"g":"zuhause"}'

# --------------------------------------------------------------------------------------------------------------
# 3. Ein gespeichertes false nach der Uebernahme (bis Stufe 2d der Gliederung, Schritt 5, 09.12.2026: die Rueckgabe in die alten
#    Helfer; bis Schritt 8 begannen beide dann mit den Helfern von HA, seitdem schaltet es nicht mehr aus)
# --------------------------------------------------------------------------------------------------------------
hass, eintrag, system = aufbauen({"uebernahme_foxcar": False}, nach_uebernahme)
starten(hass)
check("UE gespeichertes false nach der Uebernahme: keine Rueckgabe (seit Stufe 2d, Schritt 5), beim Start kein einziger Dienstaufruf",
      hass.services.echte_aufrufe() == [], str(dienste(hass)))
check("UE seit Stufe 2d, Schritt 8 schaltet ein gespeichertes false nicht aus: Baustein 1 beginnt mit seinem Speicher aus der Uebernahme "
      "(Anker 70,0; bis Stufe 5c2b stand daneben HAs Helfer mit 75,5)",
      system.schatten.z.anker == 70.0 and system.schatten.uebernommen is True
      and nach_uebernahme["foxhome.ladestand"]["felder"]["anker"] == 70.0 and not hasattr(system.schatten, "rueckgabe"),
      str(system.schatten.z.anker))
check("UE seit Stufe 2d, Schritt 8 ebenso Baustein 2: er beginnt mit seinem Speicher (Waechter-Merker aus der Uebernahme, nicht leer wie "
      "in HA)",
      system.meldungen.z.waechter_merker == '{"g":"zuhause"}' and system.meldungen.uebernommen is True
      and nach_uebernahme["foxhome.meldungen"]["felder"]["waechter_merker"] == '{"g":"zuhause"}'
      and not hasattr(system.meldungen, "rueckgabe"), str(system.meldungen.z.waechter_merker))
# bis Stufe 2d, Schritt 8 hier: "beide Schatten speichern ihren Stand aus HA, die Speicher sagen 'uebernommen = nein'"
# bis Stufe 5c2b gegen die 21 Helfer von 1 und 2 geprueft (S.HELFER, SM.HELFER; die gibt es seitdem nicht mehr)
check("UE wieder aus: ERLAUBT nennt keinen Helfer des Autos mehr (die 21 Zeilen der Rueckgabe sind seit Stufe 2d, Schritt 5 weg, seit 5c2b "
      "auch der Waechter); ein Helfer steht nur noch fuer die Anzeige der Freigabe (3b) darin",
      not [z for z in U.ERLAUBT if z[0] in ("input_number", "input_text", "input_datetime", "input_select")]
      and {z[2] for z in U.ERLAUBT if z[0] == "input_boolean"} == {"input_boolean.probe_wallbox_ladefreigabe"},
      str(sorted(z for z in U.ERLAUBT if z[0].startswith("input_"))))
nach_aus = copy.deepcopy(A.SPEICHER)
# bis Stufe 2d, Schritt 8 hier: "beim naechsten Start ebenso: kein Aufruf, der Schatten nimmt die Helfer von HA"

# --------------------------------------------------------------------------------------------------------------
# 4. Einstellungen, Neuladen, Ausfuehrer
# --------------------------------------------------------------------------------------------------------------
flow = CF.FoxhomeOptionsFlow()
flow.config_entry = A.Eintrag(options={"uebernahme_ladestand": True, "uebernahme_foxcar": True, "uebernahme_box": False})
form = asyncio.run(flow.async_step_init())
fertig = asyncio.run(flow.async_step_init({"uebernahme_foxcar": False, "uebernahme_quellen": False}))
# Seit 03.12.2026 (Vorbereitung der Uebernahme von Baustein 6) ein dritter Schalter, auch er Standard aus. Seit 03.12.2026 (Teil 0 der
# Uebernahme von FOXcar) steht statt der Schalter von Baustein 1 und 2 einer: "FOXcar uebernehmen"; gespeichert werden die alten nicht mehr.
# 04.12.2026, Teil 3 (3a): dazu eine Zahl, das Rueckfall-Ziel (Standard 80 %, 50 bis 100); gespeichert wird sie mit
# 04.12.2026, Teil 5 (3b): dazu der Schalter "Box stellen uebernehmen" (Standard aus) mit Adresse, Benutzer und Passwort der Box (leer,
# solange der Betreiber nichts eintraegt); gespeichert werden sie mit
# 05.12.2026, Baustein 5: dazu der Schalter "Geraete uebernehmen" (Standard aus, am Ende des Dialogs); gespeichert wird er mit
# 06.12.2026, S5: dahinter der Haken "Speicher einstellen" (weiter zur Speicher-Einstellung); er wird nicht gespeichert
# 09.12.2026, Stufe 2d der Gliederung: die vier Schalter der Uebernahme gelten als an, der Dialog bietet sie nicht mehr an; bis Stufe 3f
# schrieb er ihre gespeicherten Schluessel unveraendert zurueck, seitdem nicht mehr (eine Eingabe dafuer zaehlt weiter nicht); die
# alten Schalter von 1 und 2 schreibt er wie seit 03.12. nicht mehr
check("UE Einstellungen (seit Stufe 3f): ein Dialog mit dem Rueckfall-Ziel (Standard 80 %), Adresse und Anmeldung der Box und dem Haken "
      "zur Speicher-Einstellung, ohne die vier Schalter der Uebernahme; gespeichert werden weder die vier Schluessel noch die alten "
      "Schalter von 1 und 2 noch der Haken",
      form["type"] == "form" and list(form["data_schema"]) == ["rueckfall_ziel", "elli_adresse", "elli_benutzer", "elli_passwort",
                                                               "speicher_einstellen"]
      and fertig == {"type": "create_entry", "data": {"rueckfall_ziel": 80,
                                                      "elli_adresse": "", "elli_benutzer": "", "elli_passwort": ""}},
      str((form, fertig)))
flow_neu = CF.FoxhomeOptionsFlow()
flow_neu.config_entry = A.Eintrag(options={})
fertig_neu = asyncio.run(flow_neu.async_step_init({"rueckfall_ziel": 75}))
check("UE Einstellungen (seit Stufe 3f): ein neuer Haushalt (ohne Schluessel) bekommt keinen der vier Schalter in den Eintrag; const "
      "kennt sie nicht mehr",
      fertig_neu == {"type": "create_entry", "data": {"rueckfall_ziel": 75, "elli_adresse": "", "elli_benutzer": "", "elli_passwort": ""}}
      and not hasattr(C, "uebernommen") and not hasattr(C, "UEBERNAHME_SCHALTER") and not hasattr(CF, "voreinstellung"), str(fertig_neu))
check("UE Einstellungen: die Einrichtung bietet den Dialog an",
      isinstance(CF.FoxhomeConfigFlow.async_get_options_flow(eintrag), CF.FoxhomeOptionsFlow))
asyncio.run(eintrag.bei_aenderung[0](hass, eintrag))
check("UE eine geaenderte Einstellung laedt FOXhome neu", getattr(hass.config_entries, "neu_geladen", []) == [eintrag.entry_id])
de = json.load(open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations", "de.json"), encoding="utf-8"))
en = json.load(open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations", "en.json"), encoding="utf-8"))
# 04.12.2026, Teil 3 (3a): dazu die Texte fuer das Rueckfall-Ziel; Teil 5 (3b): dazu die fuer den Schalter von 3b und die Box
# 05.12.2026, Baustein 5: dazu die fuer den Schalter der Geraete (deutsch und englisch)
# 06.12.2026, S5: dazu die fuer den Haken zur Speicher-Einstellung (die Schritte selbst prueft tests/test_speicher_eigenschaften.py)
# 09.12.2026, Stufe 2d: ohne die vier Schalter; Titel "Einstellungen" statt "Uebernahme"
check("UE Einstellungen (seit Stufe 2d): deutsche und englische Texte fuer genau die Felder des Dialogs (Rueckfall-Ziel, Adresse und "
      "Anmeldung der Box, Haken zur Speicher-Einstellung), kein Schalter der Uebernahme mehr, Titel Einstellungen",
      all(set(s["options"]["step"]["init"]["data"]) == {"rueckfall_ziel", "elli_adresse", "elli_benutzer", "elli_passwort",
                                                         "speicher_einstellen"} for s in (de, en))
      and de["options"]["step"]["init"]["title"] == "Einstellungen" and en["options"]["step"]["init"]["title"] == "Settings"
      and not any("uebernahme_" in k for s in (de, en) for k in s["options"]["step"]["init"].get("data_description", {})))
aus = U.Ausfuehrer(hass)
n = len(hass.services.aufrufe)
# 04.12.2026, Teil 3 (3a): switch.turn_on steht seitdem auf der Liste (fuer switch.foxwallbox_laden); ein fremder Schalter ist ein
# nicht erlaubtes Ziel, ein Dienst ganz ohne Zeile jetzt light.turn_on
check("UE Ausfuehrer: was nicht auf der Liste steht, geht nicht hinaus (Fehler statt Aufruf)",
      aus.rufen("light", "turn_on", {"entity_id": "light.x"}) is False and aus.fehler == "nicht erlaubt: light.turn_on"
      and aus.rufen("switch", "turn_on", {"entity_id": "switch.x"}) is False and aus.fehler == "nicht erlaubt: switch.turn_on -> switch.x"
      and len(hass.services.aufrufe) == n)


async def wirft(*a, **k):
    raise RuntimeError("Probe")


echt = hass.services.async_call
hass.services.async_call = wirft
aus2 = U.Ausfuehrer(hass)
aus2.melden({"title": "x", "message": "y"})
hass.services.async_call = echt
check("UE Ausfuehrer: ein Fehler beim Rufen stoert Home Assistant nicht, er steht im Fehler", aus2.fehler == "notify.mobile_app_iphone_von_muster26: RuntimeError: Probe"
      and aus2.ausgefuehrt == 0, str(aus2.fehler))

# --------------------------------------------------------------------------------------------------------------
# 5. Teil 0 der Uebernahme von FOXcar (03.12.2026): der Ausfuehrer je Ziel
# --------------------------------------------------------------------------------------------------------------
HANDY = U.HANDY_DIENST


def neu_rufen(*a):
    """(Rueckgabe, neue Aufrufe, Ausfuehrer) fuer einen Aufruf mit frischem Ausfuehrer."""
    a3 = U.Ausfuehrer(hass)
    vorher = len(dienste(hass))
    r = a3.rufen(*a)
    return r, dienste(hass)[vorher:], a3


# Seit Stufe 2d, Schritt 5 (09.12.2026) ohne die Helfer der Rueckgabe: das erlaubte Ziel war das Ausschalten des Auto-Waechters. Seit Stufe
# 5c2b (12.12.2026) schaltet FOXhome den Waechter in seinen Einstellungen (5c), der Ausfuehrer keinen Helfer mehr: das erlaubte Ziel ist der
# Eintrag ins Fahrtenbuch (4a), in HA ein Kalender
KAL = next(z[2] for z in U.ERLAUBT if z[:2] == ("calendar", "create_event"))
FAHRT = {"summary": "Fahrt", "start_date_time": "2026-12-12 08:00:00", "end_date_time": "2026-12-12 08:20:00"}
hass.states.werte[KAL] = Z("off", lang)
r, neu, a3 = neu_rufen("calendar", "create_event", {"entity_id": KAL, **FAHRT})
check("UE Ziele: ein erlaubtes Ziel geht hinaus (ein Eintrag ins Fahrtenbuch; bis Stufe 5c2b der Auto-Waechter aus), gezaehlt, ohne Fehler",
      r is True and neu == [("calendar", "create_event", {"entity_id": KAL, **FAHRT})] and a3.ausgefuehrt == 1
      and a3.fehler is None and a3.verweigert == 0 and a3.ausgelassen == 0, str((r, neu)))
r, neu, a3 = neu_rufen("calendar", "create_event", {"entity_id": [KAL], **FAHRT})
check("UE Ziele: ein Ziel als Liste mit genau einem Eintrag gilt als dieses Ziel (das Fahrtenbuch)",
      r is True and neu == [("calendar", "create_event", {"entity_id": [KAL], **FAHRT})], str((r, neu)))
r, neu, a3 = neu_rufen("notify", HANDY, {"title": "t", "message": "m"})
check("UE Ziele: die Meldung ans Handy (Ziel = Name des Dienstes) geht hinaus", r is True and neu == [("notify", HANDY, {"title": "t", "message": "m"})])
verweigert = [
    # seit Stufe 5c2b steht input_number.set_value gar nicht mehr in ERLAUBT (bis dahin fuer Parkplatz und Versatz des Trackers, 4a;
    # die Meldung nannte dann das Ziel)
    ("input_number", "set_value", {"entity_id": "input_number.muster20_akku_netto", "value": 1.0}, "nicht erlaubt: input_number.set_value"),
    # 04.12.2026, Teil 5 (3b): die Anzeige der Freigabe steht seitdem in ERLAUBT, nur fuer 3b (Zug A wird verweigert, wie bisher)
    ("input_boolean", "turn_off", {"entity_id": "input_boolean.probe_wallbox_ladefreigabe"},
     "nicht erlaubt: input_boolean.turn_off -> input_boolean.probe_wallbox_ladefreigabe (nur 3b)"),
    # seit Stufe 2d, Schritt 5 (Teil 5b) steht input_text.set_value gar nicht mehr in ERLAUBT (bis dahin fuer die Merker von 5b)
    ("input_text", "set_value", {"entity_id": "input_text.ein_text", "value": "1"}, "nicht erlaubt: input_text.set_value"),
    ("notify", "mobile_app_anderes_handy", {"message": "m"}, "nicht erlaubt: notify.mobile_app_anderes_handy"),
    # 04.12.2026, Teil 3 (3a): input_boolean.turn_on steht seitdem auf der Liste (bis Stufe 2d, Schritt 5 fuer die Rueckgabe der Frage
    # gestellt, seit Teil 5 fuer die Anzeige der Freigabe), fuer den Waechter nicht; ein nicht erlaubter Dienst ist input_boolean.toggle.
    # Seit Stufe 5c2b gibt es den Helfer des Waechters fuer FOXhome nicht mehr (auch input_boolean.turn_off nur noch fuer die Freigabe):
    # statt seiner ein fremder Schalter
    ("input_boolean", "turn_on", {"entity_id": "input_boolean.fremder_schalter"},
     "nicht erlaubt: input_boolean.turn_on -> input_boolean.fremder_schalter"),
    ("input_boolean", "turn_off", {"entity_id": "input_boolean.fremder_schalter"},
     "nicht erlaubt: input_boolean.turn_off -> input_boolean.fremder_schalter"),
    ("input_boolean", "toggle", {"entity_id": "input_boolean.fremder_schalter"}, "nicht erlaubt: input_boolean.toggle"),
]
ergebnisse = [neu_rufen(d, s, x) + (erwartet,) for d, s, x, erwartet in verweigert]
check("UE Ziele: ein Ziel, das nicht in seiner Zeile steht, wird verweigert (fremder Helfer, fremder Schalter, Zahl als Text, fremdes "
      "Handy, nicht erlaubter Dienst): Fehler, gezaehlt, kein Aufruf",
      all(r is False and neu == [] and a3.fehler == erwartet and a3.verweigert == 1 and a3.ausgefuehrt == 0
          for r, neu, a3, erwartet in ergebnisse), str([(r, neu, a3.fehler) for r, neu, a3, _ in ergebnisse]))
mehrere = [  # bis Stufe 5c2b mit den Helfern von 1 und dem des Waechters
    ("calendar", "create_event", {"entity_id": [KAL, "calendar.anderer"], **FAHRT}),
    ("calendar", "create_event", {"entity_id": f"{KAL}, calendar.anderer", **FAHRT}),
    ("calendar", "create_event", {"entity_id": KAL, "area_id": "garage", **FAHRT}),
    ("calendar", "create_event", {"entity_id": KAL, "device_id": "abc", **FAHRT}),
    ("notify", HANDY, {"message": "m", "target": ["anderes"]}),
]
ergebnisse = [neu_rufen(*m) for m in mehrere]
check("UE Ziele: mehrere Ziele werden verweigert (Liste, Komma, dazu Bereich oder Geraet, bei notify ein anderer Empfaenger)",
      all(r is False and neu == [] and a3.fehler.startswith("mehrere Ziele: ") and a3.verweigert == 1 for r, neu, a3 in ergebnisse),
      str([(r, a3.fehler) for r, neu, a3 in ergebnisse]))
# bis Stufe 5c2b die ersten zwei mit input_number.set_value (seitdem nicht mehr in ERLAUBT: das faellt vor dem Ziel auf)
ohne = [("calendar", "create_event", dict(FAHRT)), ("calendar", "create_event", {"entity_id": [], **FAHRT}),
        ("input_boolean", "turn_off", {"entity_id": ""}), ("input_boolean", "turn_off", {"entity_id": None})]
ergebnisse = [neu_rufen(*o) for o in ohne]
check("UE Ziele: ohne Ziel (fehlt, leere Liste, leerer Text, None) wird verweigert",
      all(r is False and neu == [] and a3.fehler.startswith("ohne Ziel: ") and a3.verweigert == 1 for r, neu, a3 in ergebnisse),
      str([(r, a3.fehler) for r, neu, a3 in ergebnisse]))
gemerkt = hass.states.werte.pop(KAL)
r, neu, a3 = neu_rufen("calendar", "create_event", {"entity_id": KAL, **FAHRT})
hass.states.werte[KAL] = gemerkt
check("UE Ziele: fehlt das Ziel in HA, ruft der Ausfuehrer nicht: gezaehlt als ausgelassen, kein Fehler nach aussen",
      r is False and neu == [] and a3.fehler is None and a3.ausgelassen == 1 and a3.verweigert == 0 and a3.ausgefuehrt == 0
      and a3.letzter_ausgelassen["grund"] == "fehlt" and a3.letzter_ausgelassen["ziel"] == KAL, str(a3.letzter_ausgelassen))
gemerkt = hass.states.werte[KAL]
hass.states.werte[KAL] = Z("unavailable", jetzt0)
r, neu, a3 = neu_rufen("calendar", "create_event", {"entity_id": KAL, **FAHRT})
hass.states.werte[KAL] = Z("unknown", jetzt0)
r2, neu2, _ = neu_rufen("calendar", "create_event", {"entity_id": KAL, **FAHRT})
hass.states.werte[KAL] = gemerkt
check("UE Ziele: ein nicht verfuegbares Ziel ruft er nicht (ausgelassen, kein Fehler); 'unknown' ist kein Grund zum Auslassen",
      r is False and neu == [] and a3.fehler is None and a3.ausgelassen == 1 and a3.letzter_ausgelassen["grund"] == "nicht verfuegbar"
      and r2 is True and len(neu2) == 1, str((a3.letzter_ausgelassen, r2)))
hass.services.abgemeldet.add(("notify", HANDY))
aus4 = U.Ausfuehrer(hass)
vorher = len(dienste(hass))
r = aus4.melden({"title": "t", "message": "m"})
hass.services.abgemeldet.discard(("notify", HANDY))
r2 = aus4.melden({"title": "t", "message": "m"})
check("UE Ziele: ist der notify-Dienst nicht angemeldet, schickt er nichts (ausgelassen, kein Fehler); angemeldet wieder",
      r is False and aus4.ausgelassen == 1 and aus4.fehler is None and aus4.letzter_ausgelassen["grund"] == "Dienst nicht angemeldet"
      and r2 is True and aus4.ausgefuehrt == 1 and [d[0] for d in dienste(hass)[vorher:]] == ["notify"], str(aus4.letzter_ausgelassen))
check("UE Ziele: was er gerufen hat, rief er mit den Daten unveraendert (nur das Ziel geprueft)",
      dienste(hass)[-1] == ("notify", HANDY, {"title": "t", "message": "m"}))

# Uebergang von den beiden alten Schaltern
import logging  # noqa: E402


class Mitschrift(logging.Handler):
    def __init__(self):
        super().__init__(logging.WARNING)
        self.texte = []

    def emit(self, record):
        self.texte.append(record.getMessage())


# Seit Stufe 2d der Gliederung (09.12.2026): "FOXcar uebernehmen" gilt ohne Angabe als an (bis Stufe 3f const.uebernommen); die alten Schalter von 1
# und 2 (bis 03.12.) zaehlen nicht mehr, es gibt keinen Uebergang und keine Warnung dazu. Seit Schritt 8, Teil 8d-C schaltet auch ein
# gespeichertes false nichts mehr aus (bis dahin schaltete es ueber uebernahme.foxcar_uebernommen 3a, 4a und 4b aus).
schrift = Mitschrift()
logging.getLogger(U.__name__).addHandler(schrift)
lagen = [{}, {"uebernahme_ladestand": True}, {"uebernahme_meldungen": True}, {"uebernahme_ladestand": False, "uebernahme_meldungen": False},
         {"uebernahme_foxcar": True}, {"uebernahme_foxcar": False, "uebernahme_ladestand": True, "uebernahme_meldungen": True}, None]
teile = []
for o in lagen:
    hass, eintrag, system = aufbauen(o, alte_schalter=False)
    teile.append(tuple(type(getattr(system, n, None)).__name__ for n in ("laden", "fahrtenbuch", "pv"))
                 + (tuple(e.entity_id for e in hass.entitaeten),))
    asyncio.run(paket.async_unload_entry(hass, eintrag))
check("UE Stufe 2d: die alten Schalter zaehlen nicht mehr; seit Schritt 8, Teil 8d-C schaltet auch ein gespeichertes false unter 'FOXcar "
      "uebernehmen' nichts mehr aus: in allen 7 Lagen das eigene Laden, Fahrtenbuch und die PV-Rechnung, dieselben Entitaeten",
      not hasattr(U, "foxcar_uebernommen") and len(teile) == 7 and len(set(teile)) == 1
      and teile[0][:3] == ("EigenesLaden", "EigenesFahrtenbuch", "EigenePvRechnung" if _pfad.MIT_PV else "NoneType"),
      str([x[:3] + (len(x[3]),) for x in teile]))
# seit Stufe 5c1 (12.12.2026) liest 2 dazu Reserve, Akku netto und Waechter bei den Einstellungen des Autos (5c), seit 5c2a den km-Stand
# beim Fahrtenbuch (4a)
GEBUNDEN_2_5C1 = ["akku_netto", "km_stand", "ladeart", "punkte", "reserve", "soc", "versatz", "vorklima_merker", "waechter", "ziel"]
hass, eintrag, system = aufbauen({"uebernahme_quellen": False, "uebernahme_box": False, "uebernahme_geraete": False}, nach_aus,
                                 alte_schalter=False)
starten(hass)
check("UE Stufe 2d: ohne Angabe zu FOXcar beide Bausteine uebernommen (ein Zug), mit Quellenweiche, ohne Warnung",
      system.schatten.uebernommen is True and system.meldungen.uebernommen is True and system.meldungen.weiche is not None
      and sorted(system.meldungen.gebunden) == GEBUNDEN_2_5C1 and schrift.texte == [],
      str((schrift.texte, sorted(system.meldungen.gebunden))))
asyncio.run(paket.async_unload_entry(hass, eintrag))
hass, eintrag, system = aufbauen({"uebernahme_foxcar": False, "uebernahme_ladestand": True}, copy.deepcopy(A.SPEICHER))
starten(hass)
check("UE seit Stufe 2d, Schritt 8: steht der Schalter ausdruecklich auf aus, sind beide trotzdem uebernommen, mit Quellenweiche; seit "
      "Teil 8d-C schaltet ein gespeichertes false nichts mehr ab, 3a liefert wie ohne Angabe Ladeziel und Merker der Vorklimatisierung "
      "(bis dahin nur Ladestand, Ladeart, Punkte und Versatz bei Baustein 1; bis Schritt 8 im Schatten, keine Weiche)",
      system.schatten.uebernommen is True and system.meldungen.uebernommen is True and system.meldungen.weiche is not None
      and sorted(system.meldungen.gebunden) == GEBUNDEN_2_5C1
      and system.laden is not None and system.fahrtenbuch is not None and (system.pv is not None) == _pfad.MIT_PV,
      str(system.meldungen.gebunden))
logging.getLogger(U.__name__).removeHandler(schrift)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
