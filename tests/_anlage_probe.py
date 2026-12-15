"""Die Werte dieser Anlage (Stufe 6b der Gliederung): der Bestand des Betreibers und was aus FOXcores Zeit noch gelesen wird. Gelesen
ueber anlage_werte.wert. Privat: liste.txt nimmt diese Datei aus, sie geht nie ins oeffentliche Repo (werkzeuge/ausfuhr/)."""

from __future__ import annotations

from typing import Dict

from .kern import einrichtung as E
from .kern import fahrtenbuch as F

# aus bestand.py (HANDY): das Handy des Haupteintrags
HANDY = "mobile_app_iphone_von_muster26"

# aus bestand.py (HAUPT): der Haupteintrag
HAUPT: Dict[str, str] = {
    "netz_w": "sensor.probe_tasmota_ebz_power",
    "netz_l1_w": "sensor.probe_tasmota_ebz_36_7_0",
    "netz_l2_w": "sensor.probe_tasmota_ebz_56_7_0",
    "netz_l3_w": "sensor.probe_tasmota_ebz_76_7_0",
    "netz_bezug_kwh": "sensor.probe_tasmota_ebz_e_in",
    "netz_einspeisung_kwh": "sensor.probe_tasmota_ebz_e_out",
    "wetter": "weather.probe_forecast_home",
    "aussen_c": "sensor.probe_esszimmer_esszimmer_temperatur",
    "anwesenheit": "person.muster26",
    "arbeitspreis": "sensor.probe_strom_arbeitspreis",
    "grundpreis": "input_number.probe_strom_grundpreis_fix",
    E.HAUPT_DASHBOARD: "/foxhome-dashboard",
}

# aus bestand.py (AUTO): das Auto
AUTO: Dict[str, str] = {
    E.AUTO_KALENDER: "calendar.probe_fahrtenbuch",
    E.AUTO_MELDUNG: "muster20_fahrtenbuch_ohne_ende",
    # seit 4b, viertem Teil: Name und Modell fuer die Meldungen und was FOXhome am Auto nur liest (E.AUTO_GELESEN)
    E.AUTO_NAME: "Muster20",
    E.AUTO_MODELL: "Muster04",
    # das Auto (EU-Integration, Tibber), der Tracker, das Handy unterwegs
    "app": "sensor.muster20_car_battery",
    "app_ladestatus": "sensor.muster20_car_charging_status",
    "app_reichweite": "sensor.muster20_car_range_remaining",
    "tibber": "sensor.muster04_ladezustand",
    "auto_ziel": "sensor.muster04_soll_ladezustand",
    "auto_laedt": "binary_sensor.muster04_ladestatus",
    "eu_km": "sensor.probe_mein_datenpaket_kilometerstand",
    "tracker": "device_tracker.muster20_tracker",
    "bewegung": "binary_sensor.muster20_tracker_bewegung",
    "zuendung": "binary_sensor.muster20_tracker_zundung",
    "tempo": "sensor.muster20_tracker_geschwindigkeit",
    "bordspannung": "sensor.muster20_tracker_bordspannung",
    "km_stand": "sensor.muster20_tracker_km_stand",
    "iphone": "device_tracker.muster26",
    "adresse": "sensor.iphone_von_muster26_geocoded_location",
    # die Vorlagen der Ladestand-Schaetzung (Baustein 1)
    "ladestand": "sensor.muster20_ladestand_geschatzt",
    "ladeart": "sensor.muster20_ladeart",
    "vom_auto": "binary_sensor.muster20_ladeart_vom_auto",
    # die Vorlagen von Anzeige und Meldungen (Baustein 2)
    "ladeziel": "sensor.muster20_ladeziel",
    "restladezeit": "sensor.muster20_restladezeit",
    "erreicht_um": "sensor.muster20_ladeziel_erreicht_um",
    # die Vorlagen von Laden steuern (3a)
    "lp_start": "sensor.muster20_ladeplan_start",
    "vk_abfahrt": "sensor.muster20_vorklima_abfahrt",
    "vk_status": "sensor.muster20_vorklima_status",
    "vorklima_fenster": "binary_sensor.muster20_vorklima_fenster",
    "nachladen_ziel": "sensor.muster20_nachladen_ziel",
    "nachladen_kwh": "sensor.muster20_nachladen_kwh",
}

# aus bestand.py (WALLBOX): die Wallbox
WALLBOX: Dict[str, str] = {
    E.BOX_ART: E.BOX_OCPP,
    E.BOX_GERAET: "charger",
    E.BOX_STATUS: "sensor.probe_charger_status_connector",
    E.BOX_LEISTUNG: "sensor.probe_charger_power_active_import",
    E.BOX_STROM: "sensor.probe_charger_current_import",
    E.BOX_ZAEHLER: "sensor.probe_charger_energy_active_import_register",
    E.BOX_SITZUNG: "sensor.probe_charger_energy_session",
    E.BOX_TRANSAKTION: "sensor.probe_charger_transaction_id",
    E.BOX_STOPPGRUND: "sensor.probe_charger_stop_reason",
    E.BOX_SOC: "sensor.probe_charger_soc",
    E.BOX_MERKMALE: "sensor.probe_charger_features",
    E.BOX_EINHEIT: "sensor.probe_charger_timestamp_config_response",
    E.BOX_LADEN: "switch.probe_charger_charge_control",
    E.BOX_VERFUEGBAR: "switch.probe_charger_availability",
    E.BOX_FREIGABE: "input_boolean.probe_wallbox_ladefreigabe",
}

# Kennungen der Meldungen (schatten_laden.py, schatten_meldungen.py)
LADEPLAN_TAG = 'muster20_ladeplan'
MELDUNG_KARTE = 'muster20_laden_'
MELDUNG_ZIEL_TAG = 'muster20_ladeziel_erreicht'

# aus schatten_laden.py (AUTOMATIONEN): die Automationen des Ladens in HA
LADEN_AUTOMATIONEN: Dict[str, str] = {
    "automation.muster20_nachladen_auf_den_stand_nach_der_letzten_ladung": "nachladen",
    "automation.muster20_vorklimatisierung_mit_hausstrom": "vorklima",
    "automation.muster20_ladeplan_frage_beim_anstecken": "ladeplan",
}

# aus schatten_laden.py (AKTION)
LADEN_AKTION = "MUSTER20_LADEN_"  # die Knoepfe im Push: MUSTER20_LADEN_SOFORT, _ABFAHRT, _NICHT

# aus schatten_fahrtenbuch.py (AUTOMATIONEN): die Automationen des Fahrtenbuchs in HA
FAHRTENBUCH_AUTOMATIONEN: Dict[str, str] = {
    "automation.muster20_fahrtenbuch_fahrt_beginnt_carplay": F.BEGINNT_CARPLAY,
    "automation.muster20_fahrtenbuch_fahrt_endet_carplay": F.ENDET_CARPLAY,
    "automation.muster20_fahrtenbuch_km_stand_zuordnen": F.KM_ZUORDNEN,
    "automation.muster20_fahrtenbuch_liegengebliebenes_nachts_abschliessen": F.NACHTS,
    "automation.muster20_fahrtenbuch_eintrag_schreiben": F.EINTRAG,
    "automation.muster20_fahrtenbuch_fahrt_endet_ohne_carplay_signal": F.OHNE_SIGNAL,
    "automation.muster20_fahrtenbuch_fahrt_beginnt_ohne_bluetooth_signal": F.OHNE_BT,
    "automation.muster20_fahrtenbuch_ladestand_am_beginn_nachscharfen": F.NACHSCHAERFEN,
    "automation.muster20_fahrtenbuch_fahrt_beginnt_zundung": F.BEGINNT_ZUENDUNG,
    "automation.muster20_fahrtenbuch_fahrt_endet_zundung": F.ENDET_ZUENDUNG,
    "automation.muster20_fahrtenbuch_standzeit_buchen": F.STANDZEIT,
}

# aus geraete_eigen.py (AUTOMATIONEN): die 10 Automationen von FOXplugs
GERAETE_AUTOMATIONEN = (
    "automation.probe_spulmaschine_fertigmeldung",
    "automation.probe_wm1",
    "automation.probe_waschmaschine_2_fertigmeldung",
    "automation.probe_trockner2",
    "automation.probe_spulmaschine_fortschritt_auf_dem_sperrbildschirm",
    "automation.probe_trockner_2_fortschritt_auf_dem_sperrbildschirm",
    "automation.probe_waschmaschine_1_fortschritt_auf_dem_sperrbildschirm",
    "automation.probe_waschmaschine_2_fortschritt_auf_dem_sperrbildschirm",
    "automation.foxplugs_sonne_morgen_waesche_und_spuelen_anbieten",
    "automation.foxplugs_sonne_morgen_knopf",
)

# aus uebernahme.py (PV_FEHLER_MONAT)
PV_FEHLER_MONAT = "muster20_pv_rechnung_fehler"

# aus uebernahme.py (PV_FEHLER_AUSBLICK)
PV_FEHLER_AUSBLICK = "muster20_pv_ausblick_fehler"

# aus uebernahme.py (PV_MONATSMELDUNG)
PV_MONATSMELDUNG = "muster20_pv_rechnung_JJJJ-MM"

# aus uebernahme.py (GERAETE_MERKER): die 4 Merker der Sperrbildschirme
GERAETE_MERKER = ("input_text.foxplugs_sperrbildschirm_spulmaschine", "input_text.foxplugs_sperrbildschirm_trockner_2",
                  "input_text.foxplugs_sperrbildschirm_waschmaschine_1", "input_text.foxplugs_sperrbildschirm_waschmaschine_2")

# FOXcores Entitaeten, die FOXhome beim Betreiber noch nennt (alle seit dem Abschalten von FOXcore ohne Wert; die Leser kommen ohne sie aus)
FOXCORE: Dict[str, str] = {
    "box_status": "sensor.foxwallbox_status",
    "box_laden": "switch.foxwallbox_laden",
    "box_leistung": "number.foxwallbox_ladeleistung",
    "ziel_soc": "number.foxcore_foxevvc_ziel_soc",
    "foxplugs_status": "sensor.foxplugs_status",
    "speicherladen": "sensor.foxcore_foxdure_speicherladen",
}

# katalog.py: die Vorgaenger der 11 Nachfolger (Statistik und Verlauf vor der Uebernahme; nie loeschen)
KATALOG_VORGAENGER: Dict[str, str] = {
    "haus_w": "sensor.foxcore_hausverbrauch",
    "sonne_w": "sensor.foxcore_solarleistung",
    "speicher_w": "sensor.foxcore_akku_leistung",
    "speicher_soc": "sensor.foxcore_speicher_soc",
    "speicher_inhalt_kwh": "sensor.foxcore_speicher_verfugbar",
    "speicher_kapazitaet_kwh": "sensor.foxcore_speicher_kapazitat",
    "prognose_heute_kwh": "sensor.foxcore_solar_forecast_heute",
    "prognose_morgen_kwh": "sensor.foxcore_solar_forecast_morgen",
    "foxwallbox_status": "sensor.foxwallbox_status",
    "auto_soc": "sensor.foxcore_fahrzeug_soc",
    "geraete": "sensor.foxplugs_status",
}

# schatten_geraete_meldungen.py: sha256 der zwei Blueprints aus FOXcores Repo (Fertigmeldung, Sperrbildschirm)
BLUEPRINT_SHA = ('d78ca5d7386bf84c0a086c35cb8a449d5739e486f60b1fce9940a1dd33a8b6c2',  # riegel: erlaubt (sha256 der Blueprints, kein Geheimnis)
                 'e094c80ac3afb8b67e899aa8b89abf1396a48a5357acce8170def7a8e92b824a')  # riegel: erlaubt


# aus katalog.py (BEDIENUNG_FOXCORE): FOXcores FOXwallbox als Vorgaenger der Bedienung
BEDIENUNG_VORGAENGER = {
    "laden": "switch.foxwallbox_laden",
    "ladeleistung": "number.foxwallbox_ladeleistung",
    "beenden": "button.foxwallbox_ladung_beenden",
    "not_aus": "switch.foxwallbox_not_aus_stoppen_und_sperren",
    "phasenwahl": "select.foxwallbox_phasenwahl",
}

# kern/prognose_anzeige.py (bis Stufe 6b das Feld foxcore_entitaet): FOXcores entity_id je Sensor der Prognose, fuer Schatten und Nachrechnen
PROGNOSE_FOXCORE: Dict[str, str] = {
    "solar_forecast_today": "sensor.foxcore_solar_forecast_heute",
    "solar_forecast_tomorrow": "sensor.foxcore_solar_forecast_morgen",
    "solar_forecast_day_after_tomorrow": "sensor.foxcore_solar_forecast_ubermorgen",
    "solar_forecast_in_three_days": "sensor.foxcore_solar_forecast_in_3_tagen",
    "solar_forecast_peak_today": "sensor.foxcore_solar_forecast_peak_heute",
    "solar_forecast_plan_status": "sensor.foxcore_solar_plan_status",
    "solar_forecast_plan_today": "sensor.foxcore_solar_plan_heute",
    "solar_forecast_plan_tomorrow": "sensor.foxcore_solar_plan_morgen",
    "solar_forecast_plan_delta_today": "sensor.foxcore_solar_plan_mehrertrag_heute",
    "solar_forecast_plan_peak_today": "sensor.foxcore_solar_plan_beste_stunde_heute",
}

# aus schatten_fahrtenbuch.py (EREIGNISSE): die Ereignisse der Kurzbefehle des Betreibers
FAHRTENBUCH_EREIGNISSE: Dict[str, str] = {
    "muster20_carplay_verbunden": F.VERBUNDEN, "muster20_carplay_getrennt": F.GETRENNT,
    "muster20_fahrtenbuch_ende_nachtragen": F.ENDE_NACHTRAGEN, "muster20_fahrtenbuch_km_nachtragen": F.KM_NACHTRAGEN,
    "muster20_fahrtenbuch_start_ladestand_nachtragen": F.START_LADESTAND, "muster20_fahrtenbuch_eintrag": F.EINTRAG_EREIGNIS,
}

# Bilanz (kern/haus_bilanz.LIVE_SOURCES, eingetragen von schatten_haus_speicher): Netzzaehler und Hausverbrauchs-Vorlage als
# Rueckfall, wie FOXcore sie fest verdrahtet hatte (bis Stufe 6b im Kern)
LIVE_SOURCES = {'grid_power': ('sensor.probe_tasmota_ebz_power',), 'house_power': ('sensor.probe_ebz_hausverbrauch',)}
