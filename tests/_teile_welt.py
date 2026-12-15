"""Die gemeinsame Welt fuer Stufe 1 der Gliederung (09.12.2026): tests/test_teile.py (an der HA-Attrappe) und werkzeuge/teile_ha.py (in HA
2026.10.4) legen damit dieselben Entitaeten an: die 55 der Registry, seit Stufe 2c (09.12.2026) ohne die 11 Schatten, also 44.
Ohne HA-Importe.

VORHER ist die Registry der Anlage vom 09.12.2026 gegen 01:30 (nur gelesen; die Eintrags-ID weggelassen): entity_id, unique_id ohne die
Eintrags-ID und der Name, den HA zeigt.
"""
from __future__ import annotations

import ast
import os
import types

# Die Registry der Anlage am 09.12.2026 (entity_id, unique_id ohne die Eintrags-ID, Name in HA)
VORHER = [
    ('button.foxcar_ladung_beenden', 'foxcar_ladung_beenden', 'FOXcar Ladung beenden'),
    ('number.foxcar_ladeleistung', 'foxcar_ladeleistung', 'FOXcar Ladeleistung'),
    ('number.foxdev_probe_0000_trockner_2_zyklusdauer', 'foxdev_zyklusdauer_switch_probe_0000_trockner_2', 'FOXdev Trockner 2 Zyklusdauer'),
    ('number.foxdev_probe_0000_waschmaschine_1_zyklusdauer', 'foxdev_zyklusdauer_switch_probe_0000_waschmaschine_1', 'FOXdev Waschmaschine 1 Zyklusdauer'),
    ('number.foxdev_probe_000_waschmaschine_2_zyklusdauer', 'foxdev_zyklusdauer_switch_probe_000_waschmaschine_2', 'FOXdev Waschmaschine 2 Zyklusdauer'),
    ('number.foxdev_probe_kuche_spulmaschine_zyklusdauer', 'foxdev_zyklusdauer_switch_probe_kuche_spulmaschine', 'FOXdev Spülmaschine Zyklusdauer'),
    ('number.foxdev_suchfenster', 'foxdev_suchfenster', 'FOXdev Suchfenster'),
    ('select.foxcar_phasenwahl', 'foxcar_phasenwahl', 'FOXcar Phasenwahl'),
    ('sensor.foxcar_box', 'foxcar_box', 'FOXcar Box'),
    ('sensor.foxcar_fahrt', 'foxcar_fahrt', 'FOXcar Fahrt'),
    ('sensor.foxcar_ladeart', 'foxcar_ladeart', 'FOXcar Ladeart'),
    ('sensor.foxcar_ladeplan_start', 'foxcar_ladeplan_start', 'FOXcar Ladeplan Start'),
    ('sensor.foxcar_ladestand', 'foxcar_ladestand', 'FOXcar Ladestand'),
    ('sensor.foxcar_ladeziel', 'foxcar_ladeziel', 'FOXcar Ladeziel'),
    ('sensor.foxcar_ladeziel_erreicht', 'foxcar_ladeziel_erreicht', 'FOXcar Ladeziel erreicht'),
    ('sensor.foxcar_nachladen', 'foxcar_nachladen', 'FOXcar Nachladen'),
    ('sensor.foxcar_reicht_noch', 'foxcar_reicht_noch', 'FOXcar reicht noch'),
    ('sensor.foxcar_restladezeit', 'foxcar_restladezeit', 'FOXcar Restladezeit'),
    ('sensor.foxcar_strom_klimatisierung', 'foxcar_strom_klimatisierung', 'FOXcar Strom Klimatisierung'),
    ('sensor.foxcar_strom_laden', 'foxcar_strom_laden', 'FOXcar Strom Laden'),
    ('sensor.foxcar_strom_nebenverbrauch', 'foxcar_strom_nebenverbrauch', 'FOXcar Strom Nebenverbrauch'),
    ('sensor.foxcar_vorklima', 'foxcar_vorklima', 'FOXcar Vorklima'),
    ('sensor.foxdev_status', 'foxdev_status', 'FOXdev Status'),
    ('sensor.foxhome_box_schatten', 'box_schatten', 'FOXhome Box Schatten'),
    ('sensor.foxhome_fahrtenbuch_schatten', 'fahrtenbuch_schatten', 'FOXhome Fahrtenbuch Schatten'),
    ('sensor.foxhome_geraete_meldungen_schatten', 'geraete_meldungen_schatten', 'FOXhome Geraete Meldungen Schatten'),
    ('sensor.foxhome_geraete_schatten', 'geraete_schatten', 'FOXhome Geraete Schatten'),
    ('sensor.foxhome_haus_speicher_schatten', 'haus_speicher_schatten', 'FOXhome Haus Speicher Schatten'),
    ('sensor.foxhome_laden_schatten', 'laden_schatten', 'FOXhome Laden Schatten'),
    ('sensor.foxhome_ladestand_schatten', 'ladestand_schatten', 'FOXhome Ladestand Schatten'),
    ('sensor.foxhome_lesesystem', 'lesesystem', 'FOXhome Lesesystem'),
    ('sensor.foxhome_meldungen_schatten', 'meldungen_schatten', 'FOXhome Meldungen Schatten'),
    ('sensor.foxhome_prognose_schatten', 'prognose_schatten', 'FOXhome Prognose Schatten'),
    ('sensor.foxhome_pv_schatten', 'pv_schatten', 'FOXhome PV Schatten'),
    ('sensor.foxhome_verlauf_schatten', 'verlauf_schatten', 'FOXhome Verlauf Schatten'),
    ('sensor.foxsun_hausverbrauch', 'foxsun_hausverbrauch', 'FOXsun Hausverbrauch'),
    ('sensor.foxsun_netzeinspeisung', 'foxsun_netzeinspeisung', 'FOXsun Netzeinspeisung'),
    ('sensor.foxsun_plan_heute', 'foxsun_plan_heute', 'FOXsun Plan heute'),
    ('sensor.foxsun_plan_morgen', 'foxsun_plan_morgen', 'FOXsun Plan morgen'),
    ('sensor.foxsun_plan_status', 'foxsun_plan_status', 'FOXsun Plan Status'),
    ('sensor.foxsun_prognose_heute', 'foxsun_prognose_heute', 'FOXsun Prognose heute'),
    ('sensor.foxsun_prognose_in_3_tagen', 'foxsun_prognose_in_3_tagen', 'FOXsun Prognose in 3 Tagen'),
    ('sensor.foxsun_prognose_morgen', 'foxsun_prognose_morgen', 'FOXsun Prognose morgen'),
    ('sensor.foxsun_prognose_uebermorgen', 'foxsun_prognose_uebermorgen', 'FOXsun Prognose übermorgen'),
    ('sensor.foxsun_pv_ausblick', 'foxsun_pv_ausblick', 'FOXsun PV-Ausblick'),
    ('sensor.foxsun_pv_rechnung', 'foxsun_pv_rechnung', 'FOXsun PV-Rechnung'),
    ('sensor.foxsun_pv_rechnung_speicher', 'foxsun_pv_rechnung_speicher', 'FOXsun PV-Rechnung Speicher'),
    ('sensor.foxsun_sonnenleistung', 'foxsun_sonnenleistung', 'FOXsun Sonnenleistung'),
    ('sensor.foxsun_speicher_inhalt', 'foxsun_speicher_inhalt', 'FOXsun Speicher Inhalt'),
    ('sensor.foxsun_speicher_kapazitaet', 'foxsun_speicher_kapazitaet', 'FOXsun Speicher Kapazität'),
    ('sensor.foxsun_speicher_ladestand', 'foxsun_speicher_ladestand', 'FOXsun Speicher Ladestand'),
    ('sensor.foxsun_speicherleistung', 'foxsun_speicherleistung', 'FOXsun Speicherleistung'),
    ('switch.foxcar_laden', 'foxcar_laden', 'FOXcar Laden'),
    ('switch.foxcar_not_aus', 'foxcar_not_aus', 'FOXcar Not-Aus'),
    ('switch.foxdev_hauptschalter', 'foxdev_hauptschalter', 'FOXdev Hauptschalter'),
]
# Die vier Haushaltsgeraete der Anlage (Dose, Name), wie sie die Zyklusdauer in VORHER traegt
HAUSHALTSGERAETE = [("switch.probe_kuche_spulmaschine", "Spülmaschine"), ("switch.probe_0000_waschmaschine_1", "Waschmaschine 1"),
                    ("switch.probe_000_waschmaschine_2", "Waschmaschine 2"), ("switch.probe_0000_trockner_2", "Trockner 2")]
# Die Geraeteliste der Anlage, wie FOXdev sie fuehrt (Ablage foxhome.geraete; am 11.12.2026 an sensor.foxdev_status gelesen, nur die
# vier Schluessel, die der Kern prueft): in dieser Reihenfolge, mit Leistungsmesser und Klasse. Seit Stufe 4b, drittem Teil, kommen die
# Freigaben der Geraete aus ihr (Ausfuehrer.geraete_setzen); tests/test_lesen.py V13 und tests/test_einrichtung.py C03 rechnen mit ihr.
GERAETELISTE_ANLAGE = [
    {"name": "Spülmaschine", "switch_entity_id": "switch.probe_kuche_spulmaschine", "power_entity_id": "sensor.probe_kuche_spulmaschine_leistung",
     "profile": "dishwasher"},
    {"name": "Trockner 2", "switch_entity_id": "switch.probe_0000_trockner_2", "power_entity_id": "sensor.probe_0000_trockner_2_power",
     "profile": "dryer"},
    {"name": "Waschmaschine 2", "switch_entity_id": "switch.probe_000_waschmaschine_2", "power_entity_id": "sensor.probe_000_waschmaschine_2_power",
     "profile": "washer"},
    {"name": "Waschmaschine 1", "switch_entity_id": "switch.probe_0000_waschmaschine_1", "power_entity_id": "sensor.probe_0000_waschmaschine_1_power",
     "profile": "washer"},
]
# Die neun der Box (Plan, Abschnitt 3): ihr Name in HA beginnt mit "FOXcar Box"
BOX = {"sensor.foxcar_box", "switch.foxcar_laden", "switch.foxcar_not_aus", "number.foxcar_ladeleistung", "select.foxcar_phasenwahl",
       "sensor.foxcar_ladeart", "sensor.foxcar_ladeplan_start", "sensor.foxcar_restladezeit", "button.foxcar_ladung_beenden"}


def welt() -> types.SimpleNamespace:
    """Was die Einrichtung mit allen Uebernahmen in entry.runtime_data legt, nur so weit, wie die Plattformen es beim Anlegen lesen."""
    leer = types.SimpleNamespace
    geraete = leer(geraete_schluessel=lambda: list(HAUSHALTSGERAETE), zyklus_bekannt=set(), entry_id=None, neue_entitaeten=None)
    return leer(schatten=leer(), meldungen=leer(), laden=leer(eigen=leer()), box=leer(), fahrtenbuch=leer(eigen=leer()), pv=leer(),
                geraete=leer(), geraete_meldungen=leer(), verlauf=leer(), prognose=leer(uebernommen=True),
                haus_speicher=leer(uebernommen=True), box_eigen=leer(), geraete_eigen=geraete)


# Seit Stufe 5c2a (12.12.2026): km-Stand und Parkplatz des Autos am Geraet FOXcar (sensor.py, device_tracker.py): entity_id -> unique_id
# ohne die Eintrags-ID, Name in HA, Kategorie Konfiguration (nein)
FAHRTENBUCH_5C2A = {
    "sensor.foxcar_km_stand": {"uid": "foxcar_km_stand", "name": "FOXcar km-Stand", "konfig": False},
    "device_tracker.foxcar_parkplatz": {"uid": "foxcar_parkplatz", "name": "FOXcar Parkplatz", "konfig": False},
}


def fahrtenbuch_neu(wurzel: str) -> dict:
    """Seit Stufe 5c2a: die zwei neuen Entitaeten des Fahrtenbuchs (FAHRTENBUCH_5C2A), wenn der Baum sie hat: ganz oder gar nicht,
    device_tracker.py und die Klasse FoxcarKmStand in sensor.py nur zusammen (sonst ValueError); vor 5c2a leer. Fuer tests/test_teile.py
    und die Werkzeuge der Anlage (teile_anlage_pruefen.py, eintrag_anlage_pruefen.py)."""
    ordner = os.path.join(wurzel, "custom_components", "foxhome")
    tracker = os.path.exists(os.path.join(ordner, "device_tracker.py"))
    with open(os.path.join(ordner, "sensor.py"), encoding="utf-8") as datei:
        km = "class FoxcarKmStand(" in datei.read()
    if tracker != km:
        raise ValueError("Stufe 5c2a halb: device_tracker.py und FoxcarKmStand gibt es nur zusammen")
    return {k: dict(v) for k, v in FAHRTENBUCH_5C2A.items()} if tracker else {}


def einstellungen(wurzel: str) -> dict:
    """Seit Stufe 5c1 (12.12.2026): die zwoelf Einstellungen des Autos aus FELDER in custom_components/foxhome/foxcar_einstellungen.py,
    ohne HA-Importe gelesen (ast; die Plattformen aus den Konstanten der Datei): entity_id -> Schluessel, Name in HA (das Geraet FOXcar
    und der Name der Entitaet) und ob sie in HAs Kategorie Konfiguration steht. Fuer werkzeuge/teile_anlage_pruefen.py und
    werkzeuge/eintrag_anlage_pruefen.py; tests/test_foxcar_einstellungen.py FE13 vergleicht mit FELDER. Ohne die Datei (vor 5c1) leer."""
    pfad = os.path.join(wurzel, "custom_components", "foxhome", "foxcar_einstellungen.py")
    if not os.path.exists(pfad):
        return {}
    with open(pfad, encoding="utf-8") as datei:
        baum = ast.parse(datei.read())
    konstanten: dict = {}
    for knoten in baum.body:
        if isinstance(knoten, ast.Assign) and len(knoten.targets) == 1:
            ziel, wert = knoten.targets[0], knoten.value
            paare = (zip(ziel.elts, wert.elts) if isinstance(ziel, ast.Tuple) and isinstance(wert, ast.Tuple)
                     else [(ziel, wert)])
            for name, w in paare:
                if isinstance(name, ast.Name) and isinstance(w, ast.Constant) and isinstance(w.value, str):
                    konstanten[name.id] = w.value
    felder = next(k.value for k in baum.body if isinstance(k, ast.AnnAssign) and getattr(k.target, "id", None) == "FELDER")
    aus = {}
    for schluessel, aufruf in zip(felder.keys, felder.values):
        plattform = konstanten[aufruf.args[0].id]
        objekt, name = aufruf.args[1].value, aufruf.args[2].value
        konfig = any(kw.arg == "einstellung" and kw.value.value is True for kw in aufruf.keywords)
        aus[f"{plattform}.foxcar_{objekt}"] = {"schluessel": schluessel.value, "name": f"FOXcar {name}", "konfig": konfig}
    return aus
