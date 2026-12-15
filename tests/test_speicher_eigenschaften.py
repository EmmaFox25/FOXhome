"""Pruefungen fuer S5 des Plans zum Abschalten von FOXcore (docs/foxcore_abschalten_plan_2026-12-06.md, 1.4), angelegt am 06.12.2026:
die Speicher-Einstellung (custom_components/foxhome/kern/speicher_eigenschaften.py), ihr Dialog (config_flow.py, Schritte "speicher" und
"speicher_eintrag"), der Katalog mit FOXhomes eigenen Sensoren (katalog.UEBERNOMMEN_S7) und die Einrichtung, an der HA-Attrappe, ohne HA.
Die Rechnung des Schattens mit der Einstellung prueft tests/test_haus_speicher_uebernahme.py, Abschnitt F.

Geprueft wird:
  K    der Kern: die Einstellung aus den Optionen (tolerant, Fehler nur als Schluessel), Werte mit Einheiten, die Schnappschuesse fuer die
       Bilanz, Speicher, Ladeziel und Abgabedecke fuer zahlen() - die Erwartungen als Zahlen von Hand.
  D    der Dialog: der Haken im ersten Schritt; ohne ihn bleibt die gespeicherte Einstellung; Netzzaehler, Ladeziel und Zahl der
       Speicher mit Fehlern (leer oder vollstaendig; seit Stufe 2d, Schritt 6 ohne die Quelle, eine gespeicherte bleibt unveraendert); je
       Speicher die Felder (die Entitaet geht vor der Zahl); gespeichert und vom Kern wieder gelesen; die Texte deutsch und englisch.
  KAT  der Katalog: Sonne, Speicher und Auto auf FOXhomes Sensoren mit Vorgaenger (seit Stufe 2d, Schritt 9 fest, gegen KATALOG geprueft;
       bis dahin nur mit der Einstellung); die Nachfolger sind FOXhomes Entitaeten; das Lesesystem nimmt sie immer, ohne Schalter.
  E    die Einrichtung: mit der Einstellung liest das Lesesystem FOXhomes Sensoren und der Schatten rechnet mit ihr, auch mit einer
       gespeicherten Quelle FOXcore (seit Stufe 2d, Schritt 6); mit einer unvollstaendigen Einstellung rechnet der Schatten nicht mit ihr,
       der Katalog bleibt bei FOXhomes Sensoren (ohne Wert, der Vorgaenger wird nicht gelesen) und der Verlauf setzt das Auto selbst
       zusammen (beides seit Schritt 9; bis dahin blieben Katalog und Verlauf wie vor S5).

    /opt/homebrew/bin/python3.14 -I -B tests/test_speicher_eigenschaften.py
"""
from __future__ import annotations

import asyncio
import copy
import importlib
import json
import os
import sys
import tempfile

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

SE = importlib.import_module("custom_components.foxhome.kern.speicher_eigenschaften")
HS = importlib.import_module("custom_components.foxhome.kern.haus_speicher")
CF = importlib.import_module("custom_components.foxhome.config_flow")
KAT = importlib.import_module("custom_components.foxhome.katalog")
SENSOR = importlib.import_module("custom_components.foxhome.sensor")
ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail[:700]}]" if detail else ""))


METER = "sensor.netz_probe"


def optionen(**aenderung) -> dict:
    """Drei Speicher wie auf der Anlage (5,76 / 2,88 / 5,28 kWh, der zweite ohne Module), mit erfundenen Entitaeten: Kapazitaet als
    Entitaet in Wh, als Zahl und als Entitaet in kWh; Boden und Obergrenze als Entitaet oder Zahl; die Nennleistung als Zahl oder als
    Entitaet in kW."""
    o = {"speicher_quelle": "einstellung", "speicher_netz": METER, "speicher_ladeziel": 90,
         "speicher_liste": [
             {"ladestand": "sensor.sp1_ladestand", "kapazitaet": "sensor.sp1_kapazitaet", "boden": "number.sp1_min_soc",
              "obergrenze": "number.sp1_soc_set", "sonne": "sensor.sp1_sonne", "laden": "sensor.sp1_laden",
              "entladen": "sensor.sp1_entladen", "abgabe": 2400},
             {"ladestand": "sensor.sp2_ladestand", "kapazitaet": 2.88, "inhalt": "sensor.sp2_inhalt", "boden": 15,
              "obergrenze": "number.sp2_soc_set", "laden": "sensor.sp2_laden", "entladen": "sensor.sp2_entladen",
              "abgabe": "number.sp2_abgabe"},
             {"ladestand": "sensor.sp3_ladestand", "kapazitaet": "sensor.sp3_kapazitaet", "boden": "number.sp3_min_soc",
              "obergrenze": 99, "sonne": "sensor.sp3_sonne", "laden": "sensor.sp3_laden", "entladen": "sensor.sp3_entladen",
              "abgabe": 2400}]}
    o.update(aenderung)
    return o


ZUSTAENDE = {
    "sensor.sp1_ladestand": ("55", "%"), "sensor.sp1_kapazitaet": ("5760", "Wh"), "number.sp1_min_soc": ("10", "%"),
    "number.sp1_soc_set": ("100", "%"), "sensor.sp1_sonne": ("0.14", "kW"), "sensor.sp1_laden": ("0", "W"),
    "sensor.sp1_entladen": ("60", "W"),
    "sensor.sp2_ladestand": ("31", "%"), "sensor.sp2_inhalt": ("0.4608", "kWh"), "number.sp2_soc_set": ("95", "%"),
    "sensor.sp2_laden": ("30", "W"), "sensor.sp2_entladen": ("0", "W"), "number.sp2_abgabe": ("0.8", "kW"),
    "sensor.sp3_ladestand": ("78", "%"), "sensor.sp3_kapazitaet": ("5.28", "kWh"), "number.sp3_min_soc": ("10", None),
    "sensor.sp3_sonne": ("210", "W"), "sensor.sp3_laden": ("50", "W"), "sensor.sp3_entladen": ("0", "W"),
}


def leser(mit=None):
    """lesen(entity_id) wie der Schatten: (Zustand, Attribute) oder None; mit: Aenderungen (None = nicht da)."""
    z = dict(ZUSTAENDE)
    z.update(mit or {})

    def lesen(eid):
        w = z.get(eid)
        if w is None:
            return None
        return w[0], ({"unit_of_measurement": w[1]} if w[1] else {})
    return lesen


# =====================================================================================================================
# K  der Kern
# =====================================================================================================================
e0 = SE.einstellung({})
check("K ohne Speicher-Einstellung: nicht aktiv, kein Fehler, kein Speicher, Ladeziel 100 wie FOXcore ohne Ziel",
      not e0.aktiv and e0.fehler == () and e0.speicher == () and e0.ladeziel == 100.0 and e0.netz == ""
      and SE.einstellung(None) == e0 and SE.einstellung("unsinn") == e0, str(e0))
check("K seit Stufe 2d, Schritt 6 ohne Quelle: die Einstellung hat kein Feld dafuer, und was unter speicher_quelle steht (foxcore, "
      "einstellung, Unsinn oder nichts), aendert nichts",
      "quelle" not in SE.Einstellung.__dataclass_fields__ and not hasattr(SE, "QUELLEN") and not hasattr(SE, "QUELLE_FOXCORE")
      and all(SE.einstellung(dict(optionen(), speicher_quelle=q)) == SE.einstellung({k: v for k, v in optionen().items()
                                                                                    if k != "speicher_quelle"}) for q in ("foxcore", "einstellung", "zendure", "", None)))

e = SE.einstellung(optionen())
s1, s2, s3 = e.speicher
check("K die volle Einstellung: aktiv, Netzzaehler, Ladeziel 90, drei Speicher in ihrer Reihenfolge, kein Fehler",
      e.aktiv and e.netz == METER and e.ladeziel == 90.0 and e.fehler == ()
      and [s.ladestand for s in e.speicher] == ["sensor.sp1_ladestand", "sensor.sp2_ladestand", "sensor.sp3_ladestand"], str(e))
check("K je Feld Entitaet oder Zahl, wie eingestellt; ohne Angabe Boden 10, Obergrenze 100, Kapazitaet und Nennleistung keine",
      (s1.kapazitaet, s1.boden, s1.obergrenze, s1.abgabe, s1.inhalt, s1.sonne)
      == ("sensor.sp1_kapazitaet", "number.sp1_min_soc", "number.sp1_soc_set", 2400.0, "", "sensor.sp1_sonne")
      and (s2.kapazitaet, s2.boden, s2.obergrenze, s2.abgabe, s2.inhalt, s2.sonne)
      == (2.88, 15.0, "number.sp2_soc_set", "number.sp2_abgabe", "sensor.sp2_inhalt", "")
      and (s3.boden, s3.obergrenze) == ("number.sp3_min_soc", 99.0)
      and SE.einstellung({"speicher_liste": [{"ladestand": "sensor.x"}]}).speicher[0]
      == SE.Speicher(ladestand="sensor.x", kapazitaet=None, inhalt="", boden=10.0, obergrenze=100.0, sonne="", laden="", entladen="",
                     abgabe=None, module=False), str(e.speicher))
check("K Module: mit Sonne-Entitaet ja, ohne nein; eine ausdrueckliche Angabe (wahr oder falsch) geht vor, ein Text ist keine",
      (s1.module, s2.module, s3.module) == (True, False, True)
      and SE.einstellung({"speicher_liste": [{"ladestand": "sensor.x", "sonne": "sensor.s", "module": False}]}).speicher[0].module is False
      and SE.einstellung({"speicher_liste": [{"ladestand": "sensor.x", "module": True}]}).speicher[0].module is True
      and SE.einstellung({"speicher_liste": [{"ladestand": "sensor.x", "module": "ja"}]}).speicher[0].module is False)

ef = SE.einstellung({"speicher_quelle": "zendure", "speicher_liste": "sensor.x"})
check("K eine Liste, die keine ist, gilt als keine (Fehler speicher); die falsche Quelle daneben ist seit Stufe 2d, Schritt 6 kein Fehler "
      "mehr (bis dahin: quelle)",
      ef.fehler == ("speicher",) and not ef.aktiv and ef.speicher == (), str(ef))
eg = SE.einstellung({"speicher_quelle": "einstellung", "speicher_netz": METER,
                     "speicher_liste": [{"ladestand": "sensor.a"}, "sensor.b", {"kapazitaet": 5}, {"ladestand": "2.5"}, {"ladestand": "sensor.c"},
                                        {"ladestand": "sensor.d"}]})
check("K tolerant: ein Eintrag, der kein Woerterbuch ist, einer ohne Ladestand und einer mit einer Zahl als Ladestand fallen weg, ab dem "
      "fuenften Eintrag sind es zu viele; die Fehler nennen nur Nummer und Art; der eine gute Speicher reicht",
      [s.ladestand for s in eg.speicher] == ["sensor.a"] and eg.aktiv
      and eg.fehler == ("speicher_2", "speicher_3_ladestand", "speicher_4_ladestand", "speicher_5_zu_viele", "speicher_6_zu_viele"), str(eg))
en = SE.einstellung({"speicher_liste": [{"ladestand": "sensor.a"}]})
ek = SE.einstellung({"speicher_netz": METER})
check("K halb eingestellt: Speicher ohne Netzzaehler Fehler netz, Netzzaehler ohne Speicher Fehler keine_speicher, beide nicht aktiv "
      "(bis Stufe 2d, Schritt 6 nur mit der Quelle einstellung); ganz leer kein Fehler",
      en.fehler == ("netz",) and not en.aktiv and ek.fehler == ("keine_speicher",) and not ek.aktiv
      and SE.einstellung({"speicher_netz": "", "speicher_liste": []}).fehler == (), str((en, ek)))
ef2 = SE.einstellung(optionen(speicher_quelle="foxcore"))
check("K eine gespeicherte Quelle FOXcore mit voller Einstellung: aktiv, kein Fehler (bis Stufe 2d, Schritt 6 nicht aktiv)",
      len(ef2.speicher) == 3 and ef2.aktiv and ef2.fehler == () and ef2 == e)
eb = SE.einstellung({"speicher_quelle": "einstellung", "speicher_netz": "  sensor.netz  ", "speicher_ladeziel": "85,5",
                     "speicher_liste": [{"ladestand": " sensor.a ", "kapazitaet": "5,76", "boden": "number.b", "obergrenze": "",
                                         "abgabe": True, "sonne": "sensor s", "inhalt": 3}]})
sb = eb.speicher[0]
check("K Texte: Leerzeichen um Entitaeten fallen weg, Zahlen als Text (auch mit Komma) sind Zahlen, eine Entitaet mit Leerzeichen gilt "
      "nicht, leer und wahr/falsch gelten als nicht angegeben, eine Zahl ist keine Inhalt-Entitaet",
      eb.netz == "sensor.netz" and eb.ladeziel == 85.5 and sb.ladestand == "sensor.a" and sb.kapazitaet == 5.76 and sb.boden == "number.b"
      and sb.obergrenze == 100.0 and sb.abgabe is None and sb.sonne == "" and sb.module is False and sb.inhalt == "", str(eb))

lesen = leser()
check("K Wert: eine Zahl so, wie sie steht; eine Entitaet mit ihrer Einheit umgerechnet (kW in W, Wh in kWh), ohne Einheit wie sie steht",
      SE.wert(lesen, 2400.0, "W") == 2400.0 and SE.wert(lesen, 7, "%") == 7.0 and SE.wert(lesen, "sensor.sp1_sonne", "W") == 140.0
      and SE.wert(lesen, "sensor.sp1_kapazitaet", "kWh") == 5.76 and SE.wert(lesen, "number.sp3_min_soc", "%") == 10.0
      and SE.wert(lesen, "number.sp2_abgabe", "W") == 800.0 and SE.wert(lesen, "sensor.sp1_laden", "W") == 0.0)
check("K Wert: eine fremde Einheit, unbekannt, nicht verfuegbar, nicht da, wahr/falsch, NaN oder leer: kein Wert",
      SE.wert(leser({"sensor.a": ("5", "A")}), "sensor.a", "W") is None
      and SE.wert(leser({"sensor.a": ("5", "W")}), "sensor.a", "%") is None
      and SE.wert(leser({"sensor.a": ("unknown", "W")}), "sensor.a", "W") is None
      and SE.wert(leser({"sensor.a": ("unavailable", "W")}), "sensor.a", "W") is None
      and SE.wert(lesen, "sensor.gibt_es_nicht", "W") is None and SE.wert(lesen, True, "W") is None
      and SE.wert(lesen, float("nan"), "W") is None and SE.wert(lesen, None, "W") is None and SE.wert(lesen, "", "W") is None)

sn = SE.schnappschuesse(e, lesen)
check("K Schnappschuesse fuer die Bilanz: je Speicher Sonne (nur mit Entitaet), Laden, Entladen, Ladestand, Inhalt und Kapazitaet in den "
      "Einheiten der Rechnung; ohne Inhalt-Entitaet der Teil ueber dem Boden (2,592 und 3,5904 kWh), auf 2 Stellen wie FOXcore",
      sn == [{"solar_power_w": 140.0, "battery_charge_flow_w": 0.0, "battery_discharge_w": 60.0, "soc_percent": 55.0,
              "battery_available_kwh": 2.59, "battery_capacity_kwh": 5.76},
             {"solar_power_w": None, "battery_charge_flow_w": 30.0, "battery_discharge_w": 0.0, "soc_percent": 31.0,
              "battery_available_kwh": 0.46, "battery_capacity_kwh": 2.88},
             {"solar_power_w": 210.0, "battery_charge_flow_w": 50.0, "battery_discharge_w": 0.0, "soc_percent": 78.0,
              "battery_available_kwh": 3.59, "battery_capacity_kwh": 5.28}], str(sn))
sn_r = SE.schnappschuesse(e, leser({"sensor.sp1_sonne": ("0.14049", "kW"), "sensor.sp1_laden": ("12.34", "W"), "sensor.sp1_ladestand": ("55.46", "%"),
                                    "sensor.sp3_kapazitaet": ("5284.4", "Wh"), "sensor.sp2_inhalt": ("-0.12", "kWh"),
                                    "sensor.sp3_entladen": ("7.25", "W")}))
check("K je Geraet gerundet wie FOXcores Geraete aus zendure_ha (ha_live._device_snapshots): Leistungen und Ladestand auf 1 Stelle, "
      "Kapazitaet und Inhalt auf 2; ein negativer Inhalt aus der Entitaet zaehlt 0",
      (sn_r[0]["solar_power_w"], sn_r[0]["battery_charge_flow_w"], sn_r[0]["soc_percent"], sn_r[0]["battery_available_kwh"],
       sn_r[2]["battery_capacity_kwh"], sn_r[2]["battery_available_kwh"], sn_r[1]["battery_available_kwh"], sn_r[2]["battery_discharge_w"])
      == (140.5, 12.3, 55.5, round(5.76 * 45.46 / 100, 2), 5.28, round(5.2844 * 68.0 / 100, 2), 0.0, round(7.25, 1)), str(sn_r))
sn2 = SE.schnappschuesse(e, leser({"sensor.sp1_ladestand": ("unavailable", "%"), "sensor.sp3_ladestand": ("5", "%"),
                                   "sensor.sp2_ladestand": None}))
check("K ohne Ladestand kein Inhalt (ausser aus der eigenen Entitaet), unter dem Boden 0 statt negativ; die Kapazitaet bleibt",
      sn2[0]["soc_percent"] is None and sn2[0]["battery_available_kwh"] is None and sn2[0]["battery_capacity_kwh"] == 5.76
      and sn2[1]["soc_percent"] is None and sn2[1]["battery_available_kwh"] == 0.46 and sn2[2]["battery_available_kwh"] == 0.0, str(sn2))

sp, ziel, decke = SE.speicher_fuer_zahlen(e, lesen)
check("K zahlen(): die Speicher als speicher_1..3 in der Reihenfolge der Einstellung mit Kapazitaet, Ladestand, Boden, Obergrenze und "
      "Modulen; das Ladeziel der Einstellung; die Abgabedecke 2400 + 800 + 2400 = 5600 W, auf ganze Watt gerundet (wie FOXcore eine "
      "Kommazahl)",
      sp == [HS.Speicher(schluessel="speicher_1", kapazitaet_kwh=5.76, ladestand_prozent=55.0, boden_prozent=10.0, max_prozent=100.0,
                         mit_modulen=True),
             HS.Speicher(schluessel="speicher_2", kapazitaet_kwh=2.88, ladestand_prozent=31.0, boden_prozent=15.0, max_prozent=95.0,
                         mit_modulen=False),
             HS.Speicher(schluessel="speicher_3", kapazitaet_kwh=5.28, ladestand_prozent=78.0, boden_prozent=10.0, max_prozent=99.0,
                         mit_modulen=True)]
      and ziel == 90.0 and decke == 5600.0 and type(decke) is float, str((sp, ziel, decke)))
d_boden = SE.speicher_fuer_zahlen(e, leser({"sensor.sp1_ladestand": ("10", "%")}))[2]
d_soc = SE.speicher_fuer_zahlen(e, leser({"sensor.sp3_ladestand": ("unavailable", "%")}))[2]
d_abg = SE.speicher_fuer_zahlen(e, leser({"number.sp2_abgabe": ("unavailable", "kW")}))[2]
ohne_abgabe = optionen()
for roh in ohne_abgabe["speicher_liste"]:
    roh.pop("abgabe")
d_keine = SE.speicher_fuer_zahlen(SE.einstellung(ohne_abgabe), lesen)[2]
mit_neg = optionen()
mit_neg["speicher_liste"][0]["abgabe"] = -500
d_neg = SE.speicher_fuer_zahlen(SE.einstellung(mit_neg), lesen)[2]
nur_3 = optionen()
for roh in nur_3["speicher_liste"][:2]:
    roh.pop("abgabe")
d_nur3_ohne_soc = SE.speicher_fuer_zahlen(SE.einstellung(nur_3), leser({"sensor.sp3_ladestand": ("unavailable", "%")}))[2]
d_nur3_boden = SE.speicher_fuer_zahlen(SE.einstellung(nur_3), leser({"sensor.sp3_ladestand": ("10", "%")}))[2]
check("K Abgabedecke wie FOXcores _fleet_rollup: auf dem Boden 0 (ausgewertet), ohne Ladestand nicht ausgewertet, ohne Nennleistung auch "
      "nicht; ohne jeden ausgewerteten Speicher keine Decke (nur einer mit Nennleistung und ohne Ladestand: keine, auf dem Boden: 0); "
      "eine negative Nennleistung als 0",
      (d_boden, d_soc, d_abg, d_keine, d_neg, d_nur3_ohne_soc, d_nur3_boden) == (3200.0, 3200.0, 4800.0, None, 3200.0, None, 0.0),
      str((d_boden, d_soc, d_abg, d_keine, d_neg, d_nur3_ohne_soc, d_nur3_boden)))
d_bruch = SE.speicher_fuer_zahlen(e, leser({"number.sp2_abgabe": ("0.8006", "kW")}))[2]
check("K Abgabedecke gerundet wie dort: 2400 + 800,6 + 2400 = 5600,6 W ergibt 5601 W (eine Kommazahl)",
      d_bruch == 5601.0 and type(d_bruch) is float, repr(d_bruch))
fehlt = []
for mit in ({"number.sp1_min_soc": ("unavailable", "%")}, {"number.sp2_soc_set": ("unknown", "%")}, {"number.sp3_min_soc": None}):
    try:
        SE.speicher_fuer_zahlen(e, leser(mit))
        fehlt.append(None)
    except SE.SpeicherFehlt as err:
        fehlt.append(str(err))
check("K zahlen(): ohne Boden oder Obergrenze (Entitaet ohne Zahl oder nicht da) kein Takt, der Grund nennt Speicher und Feld",
      fehlt == ["speicher_1_boden", "speicher_2_obergrenze", "speicher_3_boden"], str(fehlt))

# =====================================================================================================================
# D  der Dialog
# =====================================================================================================================
KEIN = object()
gesehen: dict = {}


def erfassen(fn, *args):
    """fn(*args) mit vol.Required/Optional, die je Feld Art, Vorgabe und Vorschlag festhalten (wie UB75)."""
    gesehen.clear()
    vor = (CF.vol.Required, CF.vol.Optional)
    CF.vol.Required = lambda name, default=KEIN, description=None: gesehen.__setitem__(name, ("pflicht", default, description)) or name
    CF.vol.Optional = lambda name, default=KEIN, description=None: gesehen.__setitem__(name, ("frei", default, description)) or name
    try:
        return asyncio.run(fn(*args))
    finally:
        CF.vol.Required, CF.vol.Optional = vor


# Ein Eintrag wie auf der Anlage, mit den vier alten Schaltern der Uebernahme (SCHALTER_AN); seit Stufe 3f traegt der Dialog sie nicht
# mehr mit, sie fallen beim Speichern weg (bis dahin blieben sie). Als Eingabe zaehlen sie weiter nicht.
GESPEICHERT = {"uebernahme_foxcar": True, "uebernahme_quellen": True, "rueckfall_ziel": 80, "uebernahme_box": True,
               "elli_adresse": "192.0.2.5", "elli_benutzer": "technician", "elli_passwort": "kennwort-probe", "uebernahme_geraete": True,  # riegel: erlaubt (Adresse aus dem Dokumentationsnetz)
               **optionen()}
SCHALTER_AN = {"uebernahme_foxcar": True, "uebernahme_quellen": True, "uebernahme_box": True, "uebernahme_geraete": True}


def neuer_flow(gespeichert=None):
    flow = CF.FoxhomeOptionsFlow()
    flow.config_entry = A.Eintrag(options=copy.deepcopy(GESPEICHERT if gespeichert is None else gespeichert))
    return flow


f = neuer_flow()
form = erfassen(f.async_step_init)
check("D erster Schritt: zuletzt der Haken 'Speicher einstellen', frei, Standard aus",
      list(form["data_schema"])[-1] == "speicher_einstellen" and gesehen.get("speicher_einstellen") == ("frei", False, None), str(gesehen))
ohne = asyncio.run(f.async_step_init(dict(SCHALTER_AN)))
check("D ohne den Haken: gespeichert wie bisher und dazu die Speicher-Einstellung unveraendert (der Dialog ersetzt alle Optionen); "
      "das Passwort bleibt; der Haken selbst wird nicht gespeichert, seit Stufe 3f auch die vier alten Schalter nicht",
      ohne["type"] == "create_entry" and {k: ohne["data"].get(k) for k in SE.OPTIONEN} == {k: GESPEICHERT[k] for k in SE.OPTIONEN}
      and ohne["data"]["elli_passwort"] == "kennwort-probe" and not {"speicher_einstellen", "speicher_anzahl"} & set(ohne["data"])
      and set(ohne["data"]) == set(GESPEICHERT) - set(SCHALTER_AN), str(ohne))
check("D die mitgetragene Liste ist eine Kopie, nicht die gespeicherte selbst",
      ohne["data"]["speicher_liste"] is not f.config_entry.options["speicher_liste"]
      and ohne["data"]["speicher_liste"] == GESPEICHERT["speicher_liste"])
ohne_leer = asyncio.run(neuer_flow({}).async_step_init({}))
check("D ohne gespeicherte Speicher-Einstellung kommt keiner ihrer Schluessel dazu", not set(SE.OPTIONEN) & set(ohne_leer["data"]),
      str(ohne_leer))

f2 = neuer_flow()
f_sp = erfassen(f2.async_step_init, {**SCHALTER_AN, "speicher_einstellen": True})
check("D mit dem Haken: weiter zum Schritt 'speicher' mit Netzzaehler, Ladeziel und Zahl der Speicher (seit Stufe 2d, Schritt 6 ohne die "
      "Quelle), voreingestellt mit dem Gespeicherten (der Netzzaehler als Vorschlag, leer geraeumt faellt er weg)",
      f_sp["type"] == "form" and f_sp["step_id"] == "speicher"
      and list(f_sp["data_schema"]) == ["speicher_netz", "speicher_ladeziel", "speicher_anzahl"]
      and gesehen["speicher_netz"] == ("frei", KEIN, {"suggested_value": METER})
      and gesehen["speicher_ladeziel"][:2] == ("pflicht", 90.0) and gesehen["speicher_anzahl"][:2] == ("pflicht", 3), str(gesehen))
ds = f_sp["data_schema"]
check("D keine Auswahl der Quelle mehr; der Netzzaehler eine Sensor-Entitaet, das Ladeziel 0 bis 100 %, die Zahl der Speicher 0 bis 4",
      # seit Stufe 4d, zweitem Teil, braucht der Dialog "Geraet" die Auswahl (Klasse): geprueft wird das Schema dieses Schritts
      "speicher_quelle" not in ds and not any(type(v).__name__ == "SelectSelector" for v in ds.values())
      and ds["speicher_netz"].konfig.domain == "sensor"
      and (ds["speicher_ladeziel"].konfig.min, ds["speicher_ladeziel"].konfig.max, ds["speicher_ladeziel"].konfig.unit_of_measurement)
      == (0, 100, "%") and (ds["speicher_anzahl"].konfig.min, ds["speicher_anzahl"].konfig.max) == (0, SE.MAX_SPEICHER))
fe = asyncio.run(f2.async_step_speicher({"speicher_netz": METER, "speicher_ladeziel": 90, "speicher_anzahl": 0}))
fe2 = asyncio.run(f2.async_step_speicher({"speicher_netz": " ", "speicher_ladeziel": 90, "speicher_anzahl": 2}))
check("D halb eingestellt: Netzzaehler ohne Speicher derselbe Schritt mit dem Fehler keine_speicher, Speicher ohne Netzzaehler (Leerzeichen "
      "zaehlen nicht) mit netz_fehlt",
      fe["type"] == "form" and fe["step_id"] == "speicher" and fe.get("errors") == {"speicher_anzahl": "keine_speicher"}
      and fe2["type"] == "form" and fe2.get("errors") == {"speicher_netz": "netz_fehlt"}, str((fe, fe2)))
f5 = neuer_flow()
asyncio.run(f5.async_step_init({**SCHALTER_AN, "speicher_einstellen": True}))
fe5 = erfassen(f5.async_step_speicher, {"speicher_netz": " ", "speicher_ladeziel": 75, "speicher_anzahl": 2.0})
gesehen5 = dict(gesehen)
fe6 = erfassen(f5.async_step_speicher, {"speicher_netz": "sensor.netz_neu", "speicher_ladeziel": 95, "speicher_anzahl": 0})
check("D nach einem Fehler steht die Eingabe im Formular, nicht der gespeicherte Stand (seit Stufe 3f; bis dahin kamen Netzzaehler, "
      "Ladeziel 90 und 3 Speicher zurueck, die HA-Probe speicher_dialog_ha.py sah es): netz_fehlt mit leerem Netzzaehler ohne Vorschlag, "
      "Ladeziel 75 und 2 Speicher; keine_speicher mit dem eingegebenen Netzzaehler als Vorschlag, Ladeziel 95 und 0 Speichern",
      fe5["type"] == "form" and fe5.get("errors") == {"speicher_netz": "netz_fehlt"} and gesehen5["speicher_netz"] == ("frei", KEIN, None)
      and gesehen5["speicher_ladeziel"][:2] == ("pflicht", 75.0) and gesehen5["speicher_anzahl"][:2] == ("pflicht", 2)
      and fe6["type"] == "form" and fe6.get("errors") == {"speicher_anzahl": "keine_speicher"}
      and gesehen["speicher_netz"] == ("frei", KEIN, {"suggested_value": "sensor.netz_neu"})
      and gesehen["speicher_ladeziel"][:2] == ("pflicht", 95.0) and gesehen["speicher_anzahl"][:2] == ("pflicht", 0), str((gesehen5, gesehen)))
fe3 = asyncio.run(f2.async_step_speicher({"speicher_quelle": "foxcore", "speicher_netz": METER, "speicher_ladeziel": 90, "speicher_anzahl": 0}))
check("D eine Quelle in der Eingabe (etwa foxcore aus einer alten Fassung) erspart den Fehler nicht mehr (bis Stufe 2d, Schritt 6 schon)",
      fe3["type"] == "form" and fe3.get("errors") == {"speicher_anzahl": "keine_speicher"}, str(fe3))
f0 = asyncio.run(f2.async_step_speicher({"speicher_ladeziel": 100, "speicher_anzahl": 0}))
check("D ganz leer (kein Netzzaehler, 0 Speicher): gespeichert mit leerer Liste, ohne Netzzaehler, die gespeicherte Quelle unveraendert; die "
      "anderen Einstellungen bleiben (seit Stufe 3f ohne die alten Schalter); der Kern liest das als nicht eingestellt, ohne Fehler",
      f0["type"] == "create_entry" and f0["data"].get("speicher_quelle") == "einstellung" and f0["data"]["speicher_liste"] == []
      and "speicher_netz" not in f0["data"] and f0["data"]["speicher_ladeziel"] == 100.0 and not set(SCHALTER_AN) & set(f0["data"])
      and f0["data"]["elli_passwort"] == "kennwort-probe" and not SE.einstellung(f0["data"]).aktiv and SE.einstellung(f0["data"]).fehler == (),
      str(f0))

f3 = neuer_flow()
asyncio.run(f3.async_step_init({**SCHALTER_AN, "speicher_einstellen": True}))
f1 = erfassen(f3.async_step_speicher, {"speicher_netz": "sensor.netz_neu", "speicher_ladeziel": 95, "speicher_anzahl": 2.0})
FELDER_EINTRAG = ["ladestand", "kapazitaet", "kapazitaet_zahl", "inhalt", "boden", "boden_zahl", "obergrenze", "obergrenze_zahl", "sonne",
                  "laden", "entladen", "abgabe", "abgabe_zahl"]
check("D zwei Speicher: weiter zu 'speicher_eintrag' fuer Speicher 1 von 2, voreingestellt mit dem gespeicherten ersten (die Entitaet ins "
      "Entitaetsfeld, die Zahl ins Zahlfeld); nur der Ladestand ist Pflicht",
      f1["step_id"] == "speicher_eintrag" and f1.get("description_placeholders") == {"nummer": "1", "anzahl": "2"}
      and list(f1["data_schema"]) == FELDER_EINTRAG
      and gesehen["ladestand"] == ("pflicht", KEIN, {"suggested_value": "sensor.sp1_ladestand"})
      and gesehen["kapazitaet"] == ("frei", KEIN, {"suggested_value": "sensor.sp1_kapazitaet"})
      and gesehen["kapazitaet_zahl"] == ("frei", KEIN, None) and gesehen["inhalt"] == ("frei", KEIN, None)
      and gesehen["abgabe"] == ("frei", KEIN, None) and gesehen["abgabe_zahl"] == ("frei", KEIN, {"suggested_value": 2400})
      and all(gesehen[k][0] == "frei" for k in FELDER_EINTRAG[1:]), str(gesehen))
de1 = f1["data_schema"]
check("D die Felder: Messwerte nur als Sensor-Entitaet; Boden, Obergrenze und Nennleistung als number, sensor oder input_number, dazu ein "
      "Zahlfeld mit Einheit und Grenzen",
      all(de1[k].konfig.domain == ["sensor"] for k in ("ladestand", "inhalt", "sonne", "laden", "entladen"))
      and all(de1[k].konfig.domain == ["number", "sensor", "input_number"] for k in ("boden", "obergrenze", "abgabe"))
      and de1["kapazitaet"].konfig.domain == ["sensor", "number", "input_number"]
      and [(de1[k].konfig.min, de1[k].konfig.max, de1[k].konfig.unit_of_measurement) for k in
           ("kapazitaet_zahl", "boden_zahl", "obergrenze_zahl", "abgabe_zahl")] == [(0, 200, "kWh"), (0, 100, "%"), (0, 100, "%"),
                                                                                  (0, 20000, "W")])
f2b = erfassen(f3.async_step_speicher_eintrag, {"ladestand": "sensor.neu1_ladestand", "kapazitaet": "sensor.neu1_kap", "kapazitaet_zahl": 5.0,
                                                "boden_zahl": 12, "obergrenze": "", "sonne": "sensor.neu1_sonne", "abgabe_zahl": 2400})
check("D nach Speicher 1: Speicher 2 von 2, voreingestellt mit dem gespeicherten zweiten",
      f2b["step_id"] == "speicher_eintrag" and f2b.get("description_placeholders") == {"nummer": "2", "anzahl": "2"}
      and gesehen["ladestand"][2] == {"suggested_value": "sensor.sp2_ladestand"} and gesehen["kapazitaet_zahl"][2] == {"suggested_value": 2.88}
      and gesehen["boden_zahl"][2] == {"suggested_value": 15} and gesehen["abgabe"][2] == {"suggested_value": "number.sp2_abgabe"},
      str(gesehen))
f3b = asyncio.run(f3.async_step_speicher_eintrag({"ladestand": "sensor.neu2_ladestand", "kapazitaet_zahl": 2.88, "inhalt": "sensor.neu2_inhalt",
                                                  "obergrenze_zahl": 95, "laden": "sensor.neu2_laden", "entladen": "sensor.neu2_entladen"}))
check("D nach dem letzten Speicher gespeichert: Netzzaehler, Ladeziel und genau die zwei Speicher (der dritte gespeicherte faellt weg); "
      "die Entitaet geht vor der Zahl, leere Felder fallen weg, Module stehen nicht drin; die gespeicherte Quelle und die anderen "
      "Einstellungen bleiben",
      f3b["type"] == "create_entry" and f3b["data"].get("speicher_quelle") == "einstellung" and f3b["data"]["speicher_netz"] == "sensor.netz_neu"
      and f3b["data"]["speicher_ladeziel"] == 95.0
      and f3b["data"]["speicher_liste"] == [{"ladestand": "sensor.neu1_ladestand", "kapazitaet": "sensor.neu1_kap", "boden": 12.0,
                                             "sonne": "sensor.neu1_sonne", "abgabe": 2400.0},
                                            {"ladestand": "sensor.neu2_ladestand", "kapazitaet": 2.88, "inhalt": "sensor.neu2_inhalt",
                                             "obergrenze": 95.0, "laden": "sensor.neu2_laden", "entladen": "sensor.neu2_entladen"}]
      and "uebernahme_box" not in f3b["data"] and f3b["data"]["elli_passwort"] == "kennwort-probe", str(f3b))
eg2 = SE.einstellung(f3b["data"])
check("D das Gespeicherte liest der Kern als aktive Einstellung mit zwei Speichern (Module aus der Sonne-Entitaet)",
      eg2.aktiv and eg2.fehler == () and [s.module for s in eg2.speicher] == [True, False] and eg2.speicher[0].boden == 12.0
      and eg2.speicher[1].obergrenze == 95.0 and eg2.netz == "sensor.netz_neu", str(eg2))
f4 = neuer_flow({k: v for k, v in GESPEICHERT.items() if k != "speicher_quelle"})
asyncio.run(f4.async_step_init({**SCHALTER_AN, "speicher_einstellen": True}))
asyncio.run(f4.async_step_speicher({"speicher_netz": "sensor.netz_neu", "speicher_ladeziel": 95, "speicher_anzahl": 1}))
f4b = asyncio.run(f4.async_step_speicher_eintrag({"ladestand": "sensor.neu1_ladestand"}))
check("D ohne gespeicherte Quelle legt der Dialog keine an (seit Stufe 2d, Schritt 6); gespeichert wird trotzdem eine aktive Einstellung",
      f4b["type"] == "create_entry" and "speicher_quelle" not in f4b["data"] and f4b["data"]["speicher_liste"] == [{"ladestand": "sensor.neu1_ladestand"}]
      and SE.einstellung(f4b["data"]).aktiv, str(f4b))
direkt = asyncio.run(neuer_flow().async_step_speicher())
direkt2 = asyncio.run(neuer_flow().async_step_speicher_eintrag({"ladestand": "sensor.x"}))
check("D ohne den ersten Schritt (direkt aufgerufen) zeigen beide Schritte den ersten, speichern nichts",
      direkt["type"] == "form" and direkt["step_id"] == "init" and direkt2["type"] == "form" and direkt2["step_id"] == "init")
check("D speicher_eintrag: die Entitaet vor der Zahl, die Zahl als float, leere Felder und Leerzeichen fallen weg, fremde Schluessel und "
      "Module nicht",
      CF.speicher_eintrag({"ladestand": " sensor.a ", "kapazitaet": "", "kapazitaet_zahl": 3, "boden": "number.b", "boden_zahl": 9,
                           "sonne": None, "fremd": "x", "module": True, "obergrenze_zahl": ""}) == {"ladestand": "sensor.a", "kapazitaet": 3.0,
                                                                                                  "boden": "number.b"})
de = json.load(open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations", "de.json"), encoding="utf-8"))
en_t = json.load(open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations", "en.json"), encoding="utf-8"))
felder_sp, felder_ein = set(CF.speicher_schema({})), set(CF.speicher_eintrag_schema({}))
texte_ok = []
for sprache in (de, en_t):
    st = sprache["options"]["step"]
    texte_ok.append(set(st["speicher"]["data"]) == felder_sp and set(st["speicher_eintrag"]["data"]) == felder_ein
                    and "{nummer}" in st["speicher_eintrag"]["title"] and "{anzahl}" in st["speicher_eintrag"]["title"]
                    and all(st[s]["description"] for s in ("speicher", "speicher_eintrag"))
                    # seit Stufe 4d, fuenftem Teil, dazu speicher_fehlen (Schritt speicher_netz ab Eintrag 1.5, test_dialog_speicher DS12)
                    and set(sprache["options"]["error"]) == {"netz_fehlt", "keine_speicher", "speicher_fehlen"}
                    and "speicher_quelle" not in json.dumps(sprache)
                    and set(sprache.get("selector", {})) == {"befehl", "aktion", "override", "klasse"}
                    and "speicher_einstellen" in st["init"]["data"])
check("D Texte deutsch und englisch: je Feld der zwei Schritte, Titel mit Nummer und Anzahl, Beschreibungen, beide Fehler und der Haken; "
      "seit Stufe 2d, Schritt 6 kein Text mehr zur Quelle (seit 3d unter selector nur die drei Auswahlen der Dienste, seit 4d, zweitem "
      "Teil, dazu die Klasse des Dialogs Geraet)",
      texte_ok == [True, True], str(texte_ok))

# =====================================================================================================================
# KAT  der Katalog
# =====================================================================================================================
# Seit Stufe 2d, Schritt 9 (10.12.2026) fest der Katalog mit allen Nachfolgern (katalog.NACHFOLGER), gegen KATALOG (den Stand vom 25.10.)
# geprueft. Weg sind "KAT ohne die Einstellung: derselbe Katalog (dasselbe Objekt)" und "KAT fuer die Karte: als_liste mit dem vierten
# Schalter traegt die Nachfolger, ohne ihn die bisherige Liste" (mit_eigenen und die Schalter von als_liste gingen mit dem Code).
kat = KAT.katalog()
geaendert = {g.name: (g.entity_id, g.vorgaenger) for g, a in zip(kat, KAT.KATALOG) if g != a}
S7_PAARE = {"sonne_w": ("sensor.foxsun_sonnenleistung", "sensor.foxcore_solarleistung"),
            "speicher_w": ("sensor.foxsun_speicherleistung", "sensor.foxcore_akku_leistung"),
            "speicher_soc": ("sensor.foxsun_speicher_ladestand", "sensor.foxcore_speicher_soc"),
            "speicher_inhalt_kwh": ("sensor.foxsun_speicher_inhalt", "sensor.foxcore_speicher_verfugbar"),
            "speicher_kapazitaet_kwh": ("sensor.foxsun_speicher_kapazitaet", "sensor.foxcore_speicher_kapazitat"),
            "auto_soc": ("sensor.foxcar_ladestand", "sensor.foxcore_fahrzeug_soc")}
check("KAT Sonne, die vier Groessen der Speicher und das Auto zeigen auf FOXhomes Sensoren, je mit FOXcores Entitaet als Vorgaenger "
      "(seit Stufe 2d, Schritt 9 fest; anders als in KATALOG sonst nur Haus, Prognose, Box und Geraete)",
      {n: geaendert.get(n) for n in S7_PAARE} == S7_PAARE
      and set(geaendert) - set(S7_PAARE) == {"haus_w", "prognose_heute_kwh", "prognose_morgen_kwh", "foxwallbox_status", "geraete"},
      str(geaendert))
check("KAT sonst Feld fuer Feld gleich: Namen, Reihenfolge, Art, Teil, Text, Einheit",
      [g.name for g in kat] == [g.name for g in KAT.KATALOG]
      and all((g.art, g.teil, g.text, g.einheit, g.einheit_ohne_angabe, g.attribut, g.schluessel, g.felder)
              == (a.art, a.teil, a.text, a.einheit, a.einheit_ohne_angabe, a.attribut, a.schluessel, a.felder)
              for g, a in zip(kat, KAT.KATALOG)))
quelltext = open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "sensor.py"), encoding="utf-8").read()
check("KAT die Nachfolger sind FOXhomes Entitaeten: die fuenf Speicherwerte mit fester entity_id, das Auto FOXcars Ladestand (Baustein 1)",
      {f"sensor.{k._objekt}" for k in SENSOR.FOXSUN_SPEICHER} == {v for n, v in KAT.UEBERNOMMEN_S7.items() if n != "auto_soc"}
      and KAT.UEBERNOMMEN_S7["auto_soc"] == "sensor.foxcar_ladestand" and '"ladestand", "Ladestand"' in quelltext and 'teile.einordnen(self, entry_id, self._teil, f"sensor.foxcar_{schluessel}")' in quelltext
      and {k._wert for k in SENSOR.FOXSUN_SPEICHER} == {n for n in KAT.UEBERNOMMEN_S7 if n != "auto_soc"})
# Seit Stufe 2d, Schritt 9 (10.12.2026) ohne Schalter: bis dahin nahm das Lesesystem die Nachfolger genau mit gueltiger Einstellung
# (ohne_foxcore), sonst den Katalog von Baustein 6 (bis Schritt 8 nur mit dem Riegel Baustein 6, ohne ihn gab es die fuenf Sensoren nicht)
ls = paket.Lesesystem(A.Hass(tempfile.mkdtemp(prefix="foxhome_se_")), None)
try:
    paket.Lesesystem(A.Hass(tempfile.mkdtemp(prefix="foxhome_se_")), None, ohne_foxcore=False)
    nimmt_schalter = True
except TypeError:
    nimmt_schalter = False
check("KAT das Lesesystem nimmt die Nachfolger immer: der Katalog fest, ohne Schalter (kein ohne_foxcore, kein uebernommen_6, _3b, _5)",
      list(ls.katalog) == list(KAT.katalog()) and not nimmt_schalter
      and not [n for n in ("ohne_foxcore", "uebernommen_6", "uebernommen_3b", "uebernommen_5") if hasattr(ls, n)])

# =====================================================================================================================
# E  die Einrichtung
# =====================================================================================================================


def aufbauen(opts):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.TAKTE):
        liste.clear()
    A.SPEICHER.clear()
    A.AUSSTEHEND.clear()
    hass = A.Hass(tempfile.mkdtemp(prefix="foxhome_se_einrichtung_"))
    hass.register_fehlt = set(A.OHNE_LADESTATION)  # seit Stufe 2d, Schritt 8 ohne Ladestation keine Box (bis dahin mit den alten Schaltern)
    eintrag = A.Eintrag(options={**A.ALTE_SCHALTER, **(opts or {})})  # ohne Angabe die vier alten Schalter aus (A.ALTE_SCHALTER)
    asyncio.run(paket.async_setup_entry(hass, eintrag))
    return hass, eintrag


def entladen(hass, eintrag):
    asyncio.run(paket.async_unload_entry(hass, eintrag))
    for abmelden in eintrag.beim_entladen:
        abmelden()


def sensor_von(hass, klasse):
    return next(x for x in hass.entitaeten if isinstance(x, klasse))


hass, eintrag = aufbauen({"uebernahme_quellen": True, **optionen()})
rd = eintrag.runtime_data
# Seit Stufe 2d, Schritt 8 (10.12.2026) sind die Geraete immer FOXhomes: im Katalog der Karte FOXdev Status (dritter Schalter immer an);
# seit Schritt 9 der Katalog fest mit allen Nachfolgern (auch dem Status der Box ohne Ladestation; bis dahin mit rd.ohne_foxcore)
attr = sensor_von(hass, SENSOR.FoxhomeLesesystem).extra_state_attributes
z = set(rd.zustaende())
check("E Baustein 6 und die Einstellung: das Lesesystem liest Sonne, Speicher und Auto bei FOXhome (der Karte der Katalog mit Nachfolgern), "
      "der Schatten rechnet mit der Einstellung",
      attr["katalog"] == KAT.als_liste()
      and rd.haus_speicher.einstellung == SE.einstellung(optionen()) and rd.haus_speicher.einstellung.aktiv
      and {"sensor.foxsun_sonnenleistung", "sensor.foxsun_speicher_ladestand", "sensor.foxcar_ladestand"} <= z
      and not {"sensor.foxcore_solarleistung", "sensor.foxcore_speicher_soc", "sensor.foxcore_fahrzeug_soc"} & z, str(sorted(z)))
# Bis Stufe 2d, Schritt 8 hier "E der Sensor des Schattens nennt keine Quelle mehr und keine Entitaet der Einstellung"; den Sensor gibt es
# seit Stufe 2c nicht mehr, die Klasse ging mit dem Vergleich
check("E die fuenf Speicherwerte sind angelegt (seit Stufe 2d, Schritt 8 immer, bis dahin mit Baustein 6), mit fester entity_id",
      sorted(x.entity_id for x in hass.entitaeten if isinstance(x, SENSOR._FoxsunSpeicherwert))
      == sorted(f"sensor.{k._objekt}" for k in SENSOR.FOXSUN_SPEICHER))
check("E der Verlauf (6a) setzt die Zusammenfassung des Autos selbst zusammen (S5, eigenes_auto; seit Stufe 2d, Schritt 9 immer, bis dahin "
      "nur mit Baustein 6 und der Einstellung)",
      rd.verlauf is not None and rd.verlauf.eigenes_auto is True)
entladen(hass, eintrag)
hass, eintrag = aufbauen({"uebernahme_quellen": True, **optionen(speicher_quelle="foxcore")})
rd = eintrag.runtime_data
attr = sensor_von(hass, SENSOR.FoxhomeLesesystem).extra_state_attributes
check("E eine gespeicherte Quelle FOXcore gilt seit Stufe 2d, Schritt 6 nicht mehr: dasselbe wie mit der Einstellung (Katalog mit "
      "Nachfolgern, der Schatten mit der Einstellung)",
      attr["katalog"] == KAT.als_liste() and rd.haus_speicher.einstellung.aktiv
      and rd.haus_speicher.einstellung == SE.einstellung(optionen()), str(rd.haus_speicher.einstellung.fehler))
check("E mit der gespeicherten Quelle FOXcore setzt der Verlauf das Auto selbst zusammen (eigenes_auto)",
      rd.verlauf is not None and rd.verlauf.eigenes_auto is True)
entladen(hass, eintrag)
# Bis Stufe 2d, Schritt 8 auch "ohne Baustein 6" (ein gespeichertes false unter "Quellen uebernehmen"; seitdem schaltet es nichts aus)
for opts, name, fehler_erwartet in (({"uebernahme_quellen": True, **optionen(speicher_netz="")}, "mit einer Einstellung ohne Netzzaehler",
                                     ["netz"]),):
    hass, eintrag = aufbauen(opts)
    rd = eintrag.runtime_data
    attr = sensor_von(hass, SENSOR.FoxhomeLesesystem).extra_state_attributes
    # Seit Stufe 2d, Schritt 9 (10.12.2026) auch ohne gueltige Einstellung der Katalog mit Nachfolgern: FOXhomes Sensoren von Sonne und
    # Speicher haben dann keinen Wert, gelesen wird nur die Entitaet aus dem Katalog, nie FOXcores Vorgaenger (hier mit Wert gestellt).
    # Bis dahin "der Katalog ohne Nachfolger wie bisher" (Sonne und Speicher aus FOXcore) und "der Verlauf liest das Auto weiter aus
    # FOXevvc (eigenes_auto aus)".
    hass.states.werte["sensor.foxcore_solarleistung"] = A.Zustand("1234")
    z = rd.zustaende()
    check(f"E {name}: der Katalog mit Nachfolgern (seit Stufe 2d, Schritt 9); Sonne ohne Wert, FOXcores Vorgaenger nicht gelesen; der "
          f"Schatten rechnet nicht mit der Einstellung (ohne Netzzaehler gilt sie nicht)",
          attr["katalog"] == KAT.als_liste()
          # die Fehler der Einstellung am Schatten selbst (bis Stufe 2d, Schritt 8 an seinem Sensor, mit uebernommen)
          and not rd.haus_speicher.einstellung.aktiv and list(rd.haus_speicher.einstellung.fehler) == fehler_erwartet
          and "sensor.foxsun_sonnenleistung" in z and z["sensor.foxsun_sonnenleistung"] is None
          and "sensor.foxcore_solarleistung" not in z and not [v for v in z.values() if v and v[0] == "1234"],
          str((rd.haus_speicher.einstellung.fehler, z.get("sensor.foxsun_sonnenleistung"))))
    check(f"E {name}: der Verlauf setzt das Auto trotzdem selbst zusammen (eigenes_auto, seit Stufe 2d, Schritt 9 immer)",
          rd.verlauf is not None and rd.verlauf.eigenes_auto is True)
    entladen(hass, eintrag)

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
