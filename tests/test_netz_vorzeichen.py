"""0.22.1 (18.12.2026): das Vorzeichen des Netzzaehlers. Zaehlt ein Zaehler den Bezug negativ (nachts im Minus), schaltet der Betreiber
unter "Neu konfigurieren" gleich unter der Netzleistung einen Schalter ein (kern/einrichtung.NETZ_UMGEDREHT, gespeichert nur als True).
FOXhome dreht dann das Vorzeichen der Netzleistung und ihrer Phasen um: beim Lesen (katalog.py -> kern/lesen.zahl; dasselbe rechnet die
Karte im Browser, tests/karte_probe/rechnen.mjs KP15) und in der Bilanz (migration.speicher_optionen -> kern/speicher_eigenschaften ->
schatten_haus_speicher.bilanz_einstellung -> kern/haus_bilanz._netzleistung). Die Bilanz liest den Zaehler seitdem auch mit Einheit wie
das Lesen (W oder kW; ohne Angabe W wie bisher; eine andere ist kein Wert).

NV01 bis NV03: das Modell (Schluessel, Lesart, Daten und Pruefung des Dialogs), das Formular
NV04 bis NV05: das Lesen und der Katalog (Karte, Aufnahme, Ueberschuss)
NV06 bis NV08: die Einstellung der Speicher und die Bilanz (Einheit, Vorzeichen, Null, von der Einrichtung bis zur Einspeisung)
NV09: die Texte

Alle Entitaeten sind Namen der Pruefung (sensor.probe_*), alle Zahlen erfunden.

Aufruf: python3.14 -I tests/test_netz_vorzeichen.py (von run_all.py gesammelt). Eine Zeile FEHLER je verfehlter Zusicherung.
"""

from __future__ import annotations

import importlib
import json
import math
import os
import sys
import types
from datetime import datetime, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402,F401

E = importlib.import_module("custom_components.foxhome.kern.einrichtung")
L = importlib.import_module("custom_components.foxhome.kern.lesen")
SE = importlib.import_module("custom_components.foxhome.kern.speicher_eigenschaften")
HB = importlib.import_module("custom_components.foxhome.kern.haus_bilanz")
MIG = importlib.import_module("custom_components.foxhome.migration")
CF = importlib.import_module("custom_components.foxhome.config_flow")
KAT = importlib.import_module("custom_components.foxhome.katalog")
SHS = importlib.import_module("custom_components.foxhome.schatten_haus_speicher")

ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    """Wie in den anderen Suiten: still, wenn es stimmt; sonst eine Zeile FEHLER (die zaehlen die Mutationsproben)."""
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:1500])


def versuche(f, *args, **kw):
    """(Ergebnis, None) oder (None, Ausnahme): eine Mutation, die abstuerzen laesst, soll als FEHLER zaehlen, nicht als Absturz."""
    try:
        return f(*args, **kw), None
    except Exception as fehler:  # noqa: BLE001
        return None, fehler


def positiv_null(x) -> bool:
    """0.0 und nicht -0.0 (eine -0.0 stuende als "-0.0" in Aufnahme und Karte)."""
    return isinstance(x, float) and x == 0.0 and math.copysign(1.0, x) == 1.0


NETZ = "sensor.probe_netz"
PHASEN = {"netz_l1_w": "sensor.probe_l1", "netz_l2_w": "sensor.probe_l2", "netz_l3_w": "sensor.probe_l3"}
W, KW = {"unit_of_measurement": "W"}, {"unit_of_measurement": "kW"}
T = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)

# ---------------------------------------------------------------------------------------------------------------------
# NV01 bis NV03: das Modell und das Formular
# ---------------------------------------------------------------------------------------------------------------------
lesart = [E.netz_umgedreht(h) for h in ({E.NETZ_UMGEDREHT: True}, {E.NETZ_UMGEDREHT: False}, {E.NETZ_UMGEDREHT: "true"},
                                        {E.NETZ_UMGEDREHT: 1}, {E.NETZ_UMGEDREHT: "on"}, {E.NETZ_UMGEDREHT: None}, {}, None)]
check("NV01 der Schalter ist ein Feld des Haupteintrags (HAUPT_FELDER), keine gelesene Rolle (HAUPT_GELESEN: der Katalog und der Bestand "
      "lesen ihn nicht als Entitaet); er gilt nur als gespeichertes True (nicht \"true\", 1, \"on\")",
      E.NETZ_UMGEDREHT == "netz_umgedreht" and E.NETZ_UMGEDREHT in E.HAUPT_FELDER and E.NETZ_UMGEDREHT not in E.HAUPT_GELESEN
      and lesart == [True, False, False, False, False, False, False, False], str(lesart))

ALT = {E.NETZ: NETZ, "zukunft": 1}
an2, f_an2 = versuche(E.haupt_daten, {E.NETZ: NETZ, E.NETZ_UMGEDREHT: True}, ALT)
aus2 = [versuche(E.haupt_daten, ein, {**ALT, E.NETZ_UMGEDREHT: True})[0]
        for ein in ({E.NETZ: NETZ}, {E.NETZ: NETZ, E.NETZ_UMGEDREHT: False}, {E.NETZ: NETZ, E.NETZ_UMGEDREHT: "true"},
                    {E.NETZ: NETZ, E.NETZ_UMGEDREHT: 1})]
check("NV02 die Daten des Dialogs: eingeschaltet steht True in den Daten (was der Dialog nicht kennt, bleibt); ausgeschaltet, nicht "
      "geschickt oder kein bool faellt ein gespeichertes weg wie ein leeres Feld",
      f_an2 is None and an2 == {E.NETZ: NETZ, E.NETZ_UMGEDREHT: True, "zukunft": 1}
      and all(d == {E.NETZ: NETZ, "zukunft": 1} for d in aus2), f"{f_an2!r} {an2} {aus2}")
pruef2 = [versuche(E.haupt_pruefen, {E.NETZ: NETZ, **zusatz}) for zusatz in ({E.NETZ_UMGEDREHT: True}, {E.NETZ_UMGEDREHT: False}, {})]
check("NV02 die Pruefung des Dialogs hat am Schalter nichts auszusetzen (an, aus, nicht geschickt)",
      all(f is None and r == {} for r, f in pruef2), str(pruef2))

for ladeziel in (False, True):
    # In der Attrappe ist das Schema das Woerterbuch Feld -> Auswahl (vol.Schema und vol.Optional geben nur weiter); dass kein Feld Pflicht
    # ist, zeigt HA selbst (werkzeuge/haupt_dialog_ha.py HD02)
    s3, f3 = versuche(CF.haupt_schema, [], ladeziel)
    namen3 = [str(k) for k in (s3 or {})]
    i3 = namen3.index(E.NETZ) if E.NETZ in namen3 else -9
    schalter3 = (s3 or {}).get(E.NETZ_UMGEDREHT)
    check(f"NV03 das Formular (ladeziel={ladeziel}): gleich unter der Netzleistung der Schalter als Ja/Nein (BooleanSelector), nur "
          "einmal; das Ladeziel bleibt zuletzt",
          f3 is None and i3 >= 0 and namen3[i3 + 1:i3 + 2] == [E.NETZ_UMGEDREHT] and type(schalter3).__name__ == "BooleanSelector"
          and namen3.count(E.NETZ_UMGEDREHT) == 1 and (not ladeziel or namen3[-1] == E.HAUPT_LADEZIEL),
          f"{f3!r} {namen3} {type(schalter3).__name__}")

# ---------------------------------------------------------------------------------------------------------------------
# NV04 bis NV05: das Lesen und der Katalog
# ---------------------------------------------------------------------------------------------------------------------
G_UM = L.Groesse("netz_w", NETZ, L.ZAHL, "FOXsun", "Netz der Probe", "W", umgedreht=True)
G_PH = L.Groesse("netz_l1_w", "sensor.probe_l1", L.ZAHL, "FOXsun", "Phase der Probe", "W", einheit_ohne_angabe="W", umgedreht=True)
G_ROH = L.Groesse("roh", "sensor.probe_roh", L.ZAHL, "FOXsun", "ohne Einheit", umgedreht=True)
G_NORMAL = L.Groesse("netz_w", NETZ, L.ZAHL, "FOXsun", "Netz der Probe", "W")
VA = {"unit_of_measurement": "VA"}
werte4 = [L.zahl("500", W, G_UM), L.zahl("-1.2", KW, G_UM), L.zahl("unavailable", W, G_UM), L.zahl("5", VA, G_UM),
          L.zahl("300", {}, G_PH), L.zahl("42", {}, G_ROH), L.zahl("500", W, G_NORMAL), L.zahl("-1.2", KW, G_NORMAL)]
null4 = L.zahl("0", W, G_UM)
check("NV04 kern/lesen.zahl mit umgedreht: das Vorzeichen andersherum nach der Umrechnung (kW zu W), auch ohne Zieleinheit und mit der "
      "angenommenen Einheit der Phasen; ohne Wert und mit unbekannter Einheit None; ohne den Schalter wie immer",
      werte4 == [-500.0, 1200.0, None, None, -300.0, -42.0, 500.0, -1200.0], str(werte4))
check("NV04 eine Null bleibt 0.0 (keine -0.0 in Aufnahme und Karte)", positiv_null(null4), repr(null4))
w4 = L.messwerte({NETZ: ("-750", W), "sensor.probe_haus": ("400", W)},
                 [G_UM, L.Groesse("haus_w", "sensor.probe_haus", L.ZAHL, "FOXsun", "Haus der Probe", "W")])
check("NV04 messwerte (das Lesesystem): die Einspeisung des umgedrehten Zaehlers wird Bezug, andere Groessen bleiben",
      w4.get("netz_w") == 750.0 and w4.get("haus_w") == 400.0, str(w4))


def haushalt(**haupt):
    return E.haushalt_aus_eintrag({E.NETZ: NETZ, **PHASEN, **haupt}, [])


kat_an, f_kat_an = versuche(KAT.katalog, haushalt(**{E.NETZ_UMGEDREHT: True}))
kat_aus, f_kat_aus = versuche(KAT.katalog, haushalt())
um_an = sorted(g.name for g in (kat_an or ()) if g.umgedreht)
um_aus = sorted(g.name for g in (kat_aus or ()) if g.umgedreht)
check("NV05 der Katalog im Haushalt: mit dem Schalter genau Netzleistung und Phasen umgedreht (nicht die Zaehlerstaende, nicht Haus, "
      "Sonne, Speicher); ohne ihn keine Groesse",
      f_kat_an is None and f_kat_aus is None and um_an == ["netz_l1_w", "netz_l2_w", "netz_l3_w", "netz_w"] and um_aus == []
      and len(kat_an) == len(kat_aus), f"{f_kat_an!r} {um_an} {um_aus}")
liste5 = json.loads(json.dumps(KAT.als_liste(kat_an or ())))
check("NV05 der Katalog fuer die Karte (als_liste, am Statussensor) traegt umgedreht je Groesse: die Karte rechnet im Browser dasselbe",
      all("umgedreht" in g for g in liste5) and sorted(g["name"] for g in liste5 if g["umgedreht"] is True) == um_an,
      str([(g.get("name"), g.get("umgedreht")) for g in liste5][:8]))

# ---------------------------------------------------------------------------------------------------------------------
# NV06 bis NV08: die Einstellung der Speicher und die Bilanz
# ---------------------------------------------------------------------------------------------------------------------
SP = {"ladestand": "sensor.probe_soc", "kapazitaet": 2.5, "sonne": "sensor.probe_sonne"}


def eintrag(daten: dict, speicher: bool = True, nebenversion: int = MIG.NEBENVERSION):
    unter = {"u1": types.SimpleNamespace(subentry_type=E.SPEICHER, unique_id="speicher_probe_1", title="Speicher 1", data=dict(SP))}
    return types.SimpleNamespace(version=MIG.VERSION, minor_version=nebenversion, data=dict(daten), options={},
                                 subentries=unter if speicher else {})


opt_an = MIG.speicher_optionen(eintrag({E.NETZ: NETZ, E.NETZ_UMGEDREHT: True}))
opt_aus = MIG.speicher_optionen(eintrag({E.NETZ: NETZ}))
opt_ohne_sp = MIG.speicher_optionen(eintrag({E.NETZ: NETZ, E.NETZ_UMGEDREHT: True}, speicher=False))
e_an, e_aus, e_ohne_sp = SE.einstellung(opt_an), SE.einstellung(opt_aus), SE.einstellung(opt_ohne_sp)
check("NV06 die Optionen der Einstellung (migration.speicher_optionen): mit Speichern reicht der Haupteintrag den Schalter herein (nur als "
      "True), ohne ihn fehlt er; ohne Speicher weder Netzzaehler noch Schalter",
      opt_an.get(SE.OPT_NETZ) == NETZ and opt_an.get(SE.OPT_NETZ_UMGEDREHT) is True and SE.OPT_NETZ_UMGEDREHT not in opt_aus
      and SE.OPT_NETZ not in opt_ohne_sp and SE.OPT_NETZ_UMGEDREHT not in opt_ohne_sp,
      f"{sorted(opt_an)} {sorted(opt_aus)} {sorted(opt_ohne_sp)}")
lesart6 = [SE.einstellung(o).netz_umgedreht for o in ({SE.OPT_NETZ: NETZ, SE.OPT_NETZ_UMGEDREHT: "true"},
                                                       {SE.OPT_NETZ_UMGEDREHT: True}, {SE.OPT_NETZ: NETZ, SE.OPT_NETZ_UMGEDREHT: 1})]
check("NV06 die Einstellung: umgedreht mit dem Schalter, sonst nicht; ohne Speicher keine (nicht aktiv); ein Text, eine Zahl oder der "
      "Schalter ohne Netzzaehler zaehlen nicht",
      e_an.netz_umgedreht is True and e_an.aktiv and e_aus.netz_umgedreht is False and e_aus.aktiv
      and e_ohne_sp.netz_umgedreht is False and not e_ohne_sp.aktiv and lesart6 == [False, False, False],
      f"{e_an.netz_umgedreht} {e_aus.netz_umgedreht} {e_ohne_sp.netz_umgedreht} {lesart6}")


class Zustand:
    def __init__(self, state, attributes):
        self.state, self.attributes = state, dict(attributes)


class Hass:
    """Was die Bilanz an HA liest: states.get (Zustand mit Attributen, fuer die Einheit)."""

    def __init__(self, zustaende: dict) -> None:
        z = {k: Zustand(*v) for k, v in zustaende.items()}
        self.states = types.SimpleNamespace(get=z.get)


def bilanz(netz, umgedreht=None, sonne=600.0):
    foxdure = {"p1_meter_entity_id": NETZ}
    if umgedreht is not None:
        foxdure["p1_meter_umgedreht"] = umgedreht
    daten = HB.HomeAssistantLiveData(Hass({NETZ: netz}), types.SimpleNamespace(options={"foxdure": foxdure}),
                                     HB.Speicherliste([{"solar_power_w": sonne}])).takt(T)
    return daten["energy_flow"]


fl_an, fl_aus = bilanz(("500", W), True), bilanz(("500", W))
check("NV07 die Bilanz mit dem Schalter: Netz +500 W des Zaehlers ist Einspeisung 500 W, Bezug 0, Haus 600 - 500 = 100; ohne ihn Bezug "
      "500 W, Haus 1100 (wie bisher)",
      (fl_an["grid_power_w"], fl_an["grid_import_w"], fl_an["grid_export_w"], fl_an["house_consumption_w"]) == (-500.0, 0.0, 500.0, 100.0)
      and (fl_aus["grid_power_w"], fl_aus["grid_import_w"], fl_aus["grid_export_w"], fl_aus["house_consumption_w"])
      == (500.0, 500.0, 0.0, 1100.0), f"{fl_an} {fl_aus}")
einheit7 = [bilanz(z)["grid_power_w"] for z in (("0.5", KW), ("500", {}), ("500", {"unit_of_measurement": "VA"}), ("1,5", KW))]
einheit7_um = bilanz(("-0.25", KW), True)["grid_power_w"]
check("NV07 die Bilanz liest den Zaehler mit Einheit wie das Lesen: kW zu W, ohne Angabe W wie bisher, eine unbekannte Einheit ist kein "
      "Wert; das Vorzeichen nach der Umrechnung",
      einheit7 == [500.0, 500.0, None, 1500.0] and einheit7_um == 250.0, f"{einheit7} {einheit7_um}")
null7, null7_aus = bilanz(("0", W), True), bilanz(("0", W))
# Die Einspeisung bei genau 0 W ist schon ohne den Schalter -0.0 (FOXcores max(-0.0, 0.0)); der Schalter aendert daran nichts
check("NV07 eine Null bleibt 0.0 (der Schalter macht aus 0 W keine -0.0; die Bilanz bei 0 W ist mit und ohne ihn dieselbe, bis aufs "
      "Vorzeichen jeder Null); nur ein gespeichertes True dreht (\"true\" nicht)",
      positiv_null(null7["grid_power_w"]) and repr(null7) == repr(null7_aus) and bilanz(("500", W), "true")["grid_power_w"] == 500.0,
      f"{null7['grid_power_w']!r} {null7 == null7_aus}")

# Von der Einrichtung bis zur Einspeisung: der Haupteintrag mit Schalter, die Optionen der Einstellung, die Bilanz eines Takts wie
# schatten_haus_speicher (dort alle 2 s) und die zwei Werte der Sensoren Hausverbrauch und Netzeinspeisung
ZUST8 = {NETZ: ("320", W), "sensor.probe_soc": ("55", {"unit_of_measurement": "%"}), "sensor.probe_sonne": ("700", W)}


def lesen8(entity_id):
    z = ZUST8.get(entity_id)
    return None if z is None else (z[0], dict(z[1]))


ende8 = {}
for name, daten8 in (("an", {E.NETZ: NETZ, E.NETZ_UMGEDREHT: True}), ("aus", {E.NETZ: NETZ})):
    e8 = SE.einstellung(MIG.speicher_optionen(eintrag(daten8)))
    b8, f8 = versuche(SHS.bilanz_einstellung, Hass(ZUST8), e8, lesen8, T)
    ende8[name] = (f8 is None, HB.netzeinspeisung_w(b8), HB.hausverbrauch_w(b8)) if b8 is not None else (False, repr(f8), None)
check("NV08 von der Einrichtung bis zu den Sensoren: Zaehler +320 W, Sonne 700 W; mit dem Schalter Einspeisung 320 W und Haus 380 W, "
      "ohne ihn Einspeisung 0 und Haus 1020 W",
      ende8 == {"an": (True, 320.0, 380.0), "aus": (True, 0.0, 1020.0)}, str(ende8))

# ---------------------------------------------------------------------------------------------------------------------
# NV09: die Texte
# ---------------------------------------------------------------------------------------------------------------------
texte9 = {}
for sprache, schalter, einheit in (("de", "Schalter", "kW"), ("en", "switch", "kW")):
    with open(os.path.join(_pfad.WURZEL, "custom_components", "foxhome", "translations", f"{sprache}.json"), encoding="utf-8") as datei:
        r9 = json.load(datei)["config"]["step"]["reconfigure"]
    texte9[sprache] = (bool(str(r9["data"].get(E.NETZ_UMGEDREHT) or "").strip()),
                       bool(str(r9["data_description"].get(E.NETZ_UMGEDREHT) or "").strip()),
                       schalter in r9["data_description"].get(E.NETZ, "") and einheit in r9["data_description"].get(E.NETZ, ""),
                       list(r9["data"]).index(E.NETZ_UMGEDREHT) == list(r9["data"]).index(E.NETZ) + 1
                       if E.NETZ_UMGEDREHT in r9["data"] else False)
check("NV09 die Texte (de und en): der Schalter mit Name und Erklaerung, gleich nach der Netzleistung; deren Erklaerung nennt kW und den "
      "Schalter", texte9 == {"de": (True, True, True, True), "en": (True, True, True, True)}, str(texte9))

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
