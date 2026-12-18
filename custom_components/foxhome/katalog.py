"""Der Katalog dieser Anlage: welche Groesse FOXhome aus welcher Entitaet liest. Stand 25.10.2026, lesend erhoben.

Alles hier ist Konfiguration, keine Regel: Wechselt eine Quelle (die ESA statt der Zendures, Tibber fuer den Ladestand),
aendert sich nur diese Datei. Die Lese- und Aufnahmelogik im Kern kennt keine Entitaet und kein Geraet (Regel H16).

Bestand am 25.10.2026 (Recorder, nur gelesen):
- Netz: der Zaehler `sensor.tasmota_ebz_*` (Leistung W mit + = Bezug, je Phase ohne Einheitsangabe, Zaehlerstaende kWh).
- Haus, Sonne, Speicher: die Bilanzwerte von FOXcore (`sensor.foxcore_*`); `foxcore_akku_leistung` mit + = Abgabe.
- Wallbox: die ocpp-Integration (`sensor.charger_*`, Leistung in kW) und FOXcores Sicht (`sensor.foxwallbox_status`).
- Wetter: eine weather-Entitaet (etwa Met.no) fuer die Lage, ein Aussenfuehler
  (etwa SwitchBot) fuer die Temperatur; nachgetragen 25.10.2026 fuer den Kopf des Dashboards.
- Auto: `sensor.foxcore_fahrzeug_soc`. Er steht auf unknown, bis eine Quelle eingetragen ist (Wallbox oder Tibber, A10).
- Geraete: die Liste `devices` am FOXplugs-Status (live gelesen 25.10.: je Eintrag `device_key`, `name`, `state`,
  `current_power_w`, `is_on`, darin `lage.zustand` und `lage.programm_name`). Der Recorder speichert diese Liste nicht.

Seit Stufe 2d der Gliederung, Schritt 9 (10.12.2026, docs/gliederung_plan_2026-12-08.md) zeigt der Katalog fest auf FOXhome: Die 11
Groessen aus NACHFOLGER (Haus und Prognose aus Baustein 6, der Status der Box aus 3b, die Geraete aus 5, Sonne, Speicher und Auto aus S7)
lesen FOXhomes eigene Entitaeten, je mit der Entitaet aus KATALOG als Vorgaenger. Den Vorgaenger braucht der Rueckblick der Karte: Die
Statistik einer neuen Entitaet beginnt mit ihrem Anlegen, davor liest die Karte die des Vorgaengers (nie loeschen). KATALOG und die vier
Tabellen der Bausteine bleiben als Herkunft stehen. Bis dahin waehlten vier Schalter je Baustein zwischen FOXcores und FOXhomes Eintrag
(katalog(uebernommen_6), mit_box, mit_geraeten, mit_eigenen; ebenso Prognosetage, Dienste und Bedienung der Karte); auf der Anlage
standen seit Schritt 8 alle an.
Ohne Ladestation in HA nennt der Katalog seitdem auch sensor.foxcar_box (es gibt ihn dann nicht: kein Wert, wie vorher bei FOXcores
Status); ohne gueltige Speicher-Einstellung sind die fuenf Sensoren von Sonne und Speicher nicht verfuegbar (ebenso kein Wert).
Seit Stufe 4b, fuenftem Teil (11.12.2026) stehen die Entitaeten des Haupteintrags (Netzzaehler, Wetter, Aussentemperatur,
Anwesenheit) wie die der Box nur im Bestand (bestand.HAUPT); die Liste oben nennt sie als Herkunft.
"""

from __future__ import annotations

from dataclasses import asdict, replace
from typing import Dict

from .anlage_werte import wert
from . import bestand
from .kern import einrichtung as E
from .kern.lesen import GERAETE, TEXT, ZAHL, Groesse

SUN, CAR, DEV = "FOXsun", "FOXcar", "FOXdev"

# Seit Stufe 6b: die Vorgaenger der 11 Nachfolger stehen in anlage.py (beim Betreiber FOXcores Entitaeten). Ohne sie nennt KATALOG
# schon den Nachfolger, und katalog() setzt keinen Vorgaenger.
VORGAENGER: Dict[str, str] = wert("KATALOG_VORGAENGER", {})


def _vorgaenger(name: str) -> str:
    return VORGAENGER.get(name) or NACHFOLGER[name]

def _katalog(h: E.Haushalt) -> tuple:
    """Stufe 4c, dritter Teil (11.12.2026): der Katalog im Haushalt h (Netzzaehler, Wetter, Aussentemperatur und Anwesenheit aus dem
    Haupteintrag, die Box aus dem Teil Wallbox). Eine Groesse, deren Entitaet der Haushalt nicht nennt, fehlt."""
    haupt, box = h.haupt, E.daten(h, E.WALLBOX)
    um = E.netz_umgedreht(haupt)  # seit 0.22.1: zaehlt der Netzzaehler den Bezug negativ, dreht das Lesen Leistung und Phasen um
    return tuple(g for g in (
        # FOXsun: Netz, Haus, Sonne, Speicher, Prognose
        Groesse("netz_w", haupt.get("netz_w"), ZAHL, SUN, "Netzleistung am Zähler, + Bezug, − Einspeisung", "W", umgedreht=um),
        Groesse("netz_l1_w", haupt.get("netz_l1_w"), ZAHL, SUN, "Netzleistung Phase L1", "W", einheit_ohne_angabe="W", umgedreht=um),
        Groesse("netz_l2_w", haupt.get("netz_l2_w"), ZAHL, SUN, "Netzleistung Phase L2", "W", einheit_ohne_angabe="W", umgedreht=um),
        Groesse("netz_l3_w", haupt.get("netz_l3_w"), ZAHL, SUN, "Netzleistung Phase L3", "W", einheit_ohne_angabe="W", umgedreht=um),
        Groesse("netz_bezug_kwh", haupt.get("netz_bezug_kwh"), ZAHL, SUN, "Zählerstand Bezug", "kWh"),
        Groesse("netz_einspeisung_kwh", haupt.get("netz_einspeisung_kwh"), ZAHL, SUN, "Zählerstand Einspeisung", "kWh"),
        Groesse("haus_w", _vorgaenger("haus_w"), ZAHL, SUN, "Hausverbrauch (Bilanz aus Netz, Sonne, Speicher)", "W"),
        Groesse("sonne_w", _vorgaenger("sonne_w"), ZAHL, SUN, "Sonnenleistung", "W"),
        Groesse("speicher_w", _vorgaenger("speicher_w"), ZAHL, SUN, "Speicherleistung, + Abgabe, − Laden", "W"),
        Groesse("speicher_soc", _vorgaenger("speicher_soc"), ZAHL, SUN, "Ladestand der Speicher", "%"),
        Groesse("speicher_inhalt_kwh", _vorgaenger("speicher_inhalt_kwh"), ZAHL, SUN, "nutzbarer Inhalt der Speicher", "kWh"),
        Groesse("speicher_kapazitaet_kwh", _vorgaenger("speicher_kapazitaet_kwh"), ZAHL, SUN, "Kapazität der Speicher", "kWh"),
        Groesse("prognose_heute_kwh", _vorgaenger("prognose_heute_kwh"), ZAHL, SUN, "Sonnenprognose heute", "kWh"),
        Groesse("prognose_morgen_kwh", _vorgaenger("prognose_morgen_kwh"), ZAHL, SUN, "Sonnenprognose morgen", "kWh"),
        Groesse("wetter", haupt.get("wetter"), TEXT, SUN, "Wetterlage laut Vorhersage (Met.no), z. B. rainy"),
        Groesse("aussen_c", haupt.get("aussen_c"), ZAHL, SUN,
                "Außentemperatur", "°C"),
        # FOXcar: Wallbox und Auto
        Groesse("wallbox_status", box.get(E.BOX_STATUS), TEXT, CAR, "Status der Wallbox (OCPP)"),
        Groesse("wallbox_w", box.get(E.BOX_LEISTUNG), ZAHL, CAR, "Ladeleistung", "W"),
        Groesse("wallbox_strom_a", box.get(E.BOX_STROM), ZAHL, CAR, "Ladestrom", "A"),
        Groesse("wallbox_zaehler_kwh", box.get(E.BOX_ZAEHLER), ZAHL, CAR, "Zählerstand der Wallbox", "kWh"),
        Groesse("wallbox_sitzung_kwh", box.get(E.BOX_SITZUNG), ZAHL, CAR, "geladen in dieser Sitzung", "kWh"),
        Groesse("wallbox_transaktion", box.get(E.BOX_TRANSAKTION), TEXT, CAR, "Transaktion der Wallbox (0 = keine)"),
        Groesse("wallbox_stoppgrund", box.get(E.BOX_STOPPGRUND), TEXT, CAR, "Grund des letzten Ladeendes"),
        Groesse("wallbox_freigabe", box.get(E.BOX_LADEN), TEXT, CAR, "Ladefreigabe (nur gelesen)"),
        Groesse("wallbox_soc", box.get(E.BOX_SOC), ZAHL, CAR, "Ladestand laut Wallbox (beim Wechselstromladen meist 0)", "%"),
        Groesse("foxwallbox_status", _vorgaenger("foxwallbox_status"), TEXT, CAR, "Status der Wallbox (FOXcar Box)"),
        Groesse("auto_soc", _vorgaenger("auto_soc"), ZAHL, CAR, "Ladestand des Autos", "%"),
        Groesse("anwesenheit", haupt.get("anwesenheit"), TEXT, CAR, "Anwesenheit: zu Hause oder unterwegs"),
        # FOXdev: die Geraete
        Groesse("geraete", _vorgaenger("geraete"), GERAETE, DEV, "Geräte von FOXdev",
                attribut="devices", schluessel="device_key",
                felder=(("name", "name", TEXT), ("profil", "profile", TEXT), ("zustand", "lage.zustand", TEXT),
                        ("programm", "lage.programm_name", TEXT), ("leistung_w", "current_power_w", ZAHL), ("dose", "is_on", TEXT),
                        ("restzeit_min", "lage.restzeit_min", ZAHL), ("fortschritt", "lage.fortschritt_prozent", ZAHL))),
    ) if g.entity_id)




# Die Nachfolger, je Baustein in der Tabelle, mit der er kam (seit Stufe 2d, Schritt 9 gelten alle vier fest, NACHFOLGER unten).
# Baustein 6, Vorbereitung der Uebernahme (03.12.2026, docs/uebernahme_baustein6_vorbereitung_2026-12-03.md): Haus und Prognose zeigen auf
# FOXhomes eigene Sensoren. Der Vorgaenger bleibt genannt: Die Statistik der neuen Sensoren beginnt am Uebernahmetag, davor liest die
# Karte die des Vorgaengers (nie loeschen). Bis Stufe 2d, Schritt 8 hing das am Schalter "Quellen uebernehmen" (aus zeigte alles auf
# FOXcore).
UEBERNOMMEN_6 = {
    "haus_w": "sensor.foxsun_hausverbrauch",
    "prognose_heute_kwh": "sensor.foxsun_prognose_heute",
    "prognose_morgen_kwh": "sensor.foxsun_prognose_morgen",
}

# Teil 5 der Uebernahme von FOXcar (3b Box stellen, 04.12.2026): Der Status der Box zeigt auf FOXhomes eigenen Sensor, der Vorgaenger
# bleibt genannt (wie bei 6). Bis Stufe 2d, Schritt 9 galt das nur mit FOXhomes Box (seit Schritt 8 mit der Ladestation in HA), und
# solange der Sensor fehlte oder nicht verfuegbar war, nahm das Lesesystem den Vorgaenger auf (FOXcore stellte dann).
UEBERNOMMEN_3B = {
    "foxwallbox_status": "sensor.foxcar_box",
}
# Womit die Karte die Box bedient: FOXhomes Entitaeten, mit FOXcores FOXwallbox als Vorgaenger (bis Stufe 2d, Schritt 9 ohne FOXhomes Box
# FOXcores, ohne Vorgaenger)
BEDIENUNG_FOXCORE: Dict[str, str] = wert("BEDIENUNG_VORGAENGER", {})
BEDIENUNG_FOXHOME = {
    "laden": "switch.foxcar_laden",
    "ladeleistung": "number.foxcar_ladeleistung",
    "beenden": "button.foxcar_ladung_beenden",
    "not_aus": "switch.foxcar_not_aus",
    "phasenwahl": "select.foxcar_phasenwahl",
}

# Baustein 5 (Uebernahme von FOXplugs, 05.12.2026): Die Geraete zeigen auf FOXhomes eigenen Status (dieselben Attribute wie
# sensor.foxplugs_status, die Liste unter devices), der Vorgaenger bleibt genannt (wie bei 6 und 3b); attribut, schluessel und felder
# bleiben. Bis Stufe 2d, Schritt 8 hing das am Schalter "Geraete uebernehmen" (aus genau wie in KATALOG, ohne Vorgaenger).
UEBERNOMMEN_5 = {
    "geraete": "sensor.foxdev_status",
}
# Die zwei Dienste der Seite FOXdev (Befehl, Programmpflege): FOXhomes, mit demselben Namen, denselben Daten und derselben Antwort wie
# FOXcores (uebernahme.GERAETE_DIENSTE); bis Stufe 2d, Schritt 9 ohne Baustein 5 FOXcores.
DIENSTE_GERAETE = {"geraete_befehl": "foxplugs_befehl", "geraete_programm": "foxplugs_programm"}

# S5 des Plans zum Abschalten von FOXcore (06.12.2026, docs/foxcore_abschalten_plan_2026-12-06.md): FOXhome liest nichts mehr aus FOXcore.
# Sonne und Speicher zeigen auf FOXhomes fuenf eigene Sensoren (aus derselben Bilanz wie der Hausverbrauch, mit der Speicher-Einstellung
# aus kern/speicher_eigenschaften.py), das Auto auf FOXhomes Ladestand (Baustein 1). Der Vorgaenger bleibt genannt (wie bei 6, 3b und 5):
# Die Statistik der neuen Sensoren beginnt mit ihrem Anlegen, davor liest die Karte die des Vorgaengers. Bis Stufe 2d, Schritt 9 galt das
# nur mit gueltiger Einstellung (ohne sie blieb der Katalog bei FOXcore).
UEBERNOMMEN_S7 = {
    "sonne_w": "sensor.foxsun_sonnenleistung",
    "speicher_w": "sensor.foxsun_speicherleistung",
    "speicher_soc": "sensor.foxsun_speicher_ladestand",
    "speicher_inhalt_kwh": "sensor.foxsun_speicher_inhalt",
    "speicher_kapazitaet_kwh": "sensor.foxsun_speicher_kapazitaet",
    "auto_soc": "sensor.foxcar_ladestand",
}

# Alle 11 Nachfolger zusammen (seit Stufe 2d, Schritt 9, 10.12.2026): Der Katalog zeigt fest auf sie, je mit der Entitaet aus KATALOG als
# Vorgaenger. Die vier Tabellen oben haben keinen Namen gemeinsam.
NACHFOLGER = {**UEBERNOMMEN_6, **UEBERNOMMEN_3B, **UEBERNOMMEN_5, **UEBERNOMMEN_S7}

KATALOG = _katalog(bestand.haushalt())  # der Bestand der Anlage, fuer Tests und Werkzeuge; das Lesesystem liest katalog(haushalt)

# Die vier Prognosetage der Karte (FOXsun blaettert bis in 3 Tagen): FOXhomes Sensoren (bis Stufe 2d, Schritt 9 ohne Baustein 6
# FOXcores). Aufgenommen werden nur heute und morgen (Katalog oben).
PROGNOSE_TAGE_FOXHOME = ("sensor.foxsun_prognose_heute", "sensor.foxsun_prognose_morgen", "sensor.foxsun_prognose_uebermorgen",
                         "sensor.foxsun_prognose_in_3_tagen")

# Die zwei lesenden Dienste der Karte (Prognose-Rueckblick, "Heute an den Tueren"): FOXhomes, mit demselben Namen und Schema wie FOXcores
# (uebernahme.LESENDE_DIENSTE); bis Stufe 2d, Schritt 9 ohne Baustein 6 FOXcores.
DIENSTE = {"prognoseverlauf": "get_solar_forecast_history", "zutritte": "get_access_log"}


def katalog(h: E.Haushalt | None = None) -> tuple:
    """Der Katalog: KATALOG, die Groessen aus NACHFOLGER zeigen auf FOXhomes Entitaeten, je mit der aus KATALOG als Vorgaenger. Bis
    Stufe 2d, Schritt 9 waehlten ihn die Schalter von 6, 3b, 5 und die Speicher-Einstellung (mit_box, mit_geraeten, mit_eigenen). Seit
    Stufe 4c, drittem Teil, im Haushalt h (ohne: der Bestand)."""
    basis = _katalog(bestand.oder(h))
    return tuple(replace(g, entity_id=NACHFOLGER[g.name], vorgaenger=g.entity_id if g.entity_id != NACHFOLGER[g.name] else "")
                 if g.name in NACHFOLGER else g for g in basis)


def prognose_tage() -> list:
    return list(PROGNOSE_TAGE_FOXHOME)


def dienste() -> dict:
    """Je lesendem Dienst der Karte: Domain und Name."""
    return {schluessel: {"domain": "foxhome", "dienst": name} for schluessel, name in DIENSTE.items()}


def dienste_geraete() -> dict:
    """Baustein 5: je Dienst der Seite FOXdev Domain und Name."""
    return {schluessel: {"domain": "foxhome", "dienst": name} for schluessel, name in DIENSTE_GERAETE.items()}


def bedienung() -> dict:
    """Teil 5 (3b): je Bedienung der Box die Entitaet, mit der Karte und Automationen sie bedienen, und ihr Vorgaenger."""
    return {k: {"entity_id": eid, "vorgaenger": BEDIENUNG_FOXCORE.get(k, "")} for k, eid in BEDIENUNG_FOXHOME.items()}


def als_liste(groessen: tuple | None = None) -> list:
    """Der Katalog fuer die Dashboard-Karte: dieselbe Zuordnung, mit der FOXhome aufnimmt (Regel H12, eine Zahl). Das Lesesystem gibt
    seinen eigenen (groessen), ohne Angabe gilt katalog()."""
    return [asdict(g) for g in (katalog() if groessen is None else groessen)]
