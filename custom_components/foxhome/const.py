"""Feste Werte von FOXhome."""

DOMAIN = "foxhome"
VERSION = "0.22.0"  # die Version der Geraete, wie "version" in manifest.json und VERSION der Karte (seit Stufe 6d eine Version;
# tests/test_teile.py T10 vergleicht mit manifest.json, tests/test_karte_auslieferung.py KA09 die Karte)
DATEI = "foxhome.db"  # die Ablage der Viertelstunden und Statuswechsel (kern/ablage.py)
# Stufe 4e der Gliederung (11.12.2026): die Ablage liegt in HAs .storage (/config/.storage/foxhome.db); bis dahin lag sie im
# Konfigurationsordner (/config/foxhome.db, hass.config.path(DATEI)), von dort zieht sie beim ersten Laden um (kern/ablage.umziehen)
ORT = (".storage", DATEI)
TAKT_S = 5  # alle 5 s lesen (seit 25.10.); geschrieben wird je Viertelstunde
#              und bei Statuswechseln. Das Dashboard liest die Quellen selbst, live, ueber denselben Katalog.
# Teil 3 (3a): das Ladeziel als letzter Rueckfall, wenn das Auto keins meldet und es keinen letzten Wert gibt (in HA FOXevvcs Ziel)
RUECKFALL_ZIEL = "rueckfall_ziel"
RUECKFALL_ZIEL_STANDARD = 80
RUECKFALL_ZIEL_GRENZEN = (50, 100)  # wie das Ziel im Auto (die Vorlage nimmt es nur zwischen 50 und 100 %)
# Bis Stufe 3f der Gliederung (11.12.2026) standen hier die vier Schalter der Uebernahme ("FOXcar uebernehmen" uebernahme_foxcar,
# "Quellen uebernehmen" uebernahme_quellen, "Box stellen uebernehmen" uebernahme_box, "Geraete uebernehmen" uebernahme_geraete)
# und uebernommen(), bis 03.12.2026 je ein Schalter fuer Baustein 1 und 2. Seit Stufe 2d (09.12.2026) bot der Dialog sie nicht mehr
# an, seit Schritt 8 (10.12.2026) las die Integration keinen mehr; seit 3f traegt der Dialog ihre gespeicherten Schluessel nicht mehr
# mit (beim naechsten Speichern fallen sie aus dem Eintrag).
PLATTFORMEN = ["sensor"]  # Statussensor und die Schatten (Ladestand-Schaetzung, Anzeige und Meldungen). Kein Schalter, keine Zahl, keine Auswahl, kein Knopf (Regel V13)
# Teil 5 der Uebernahme von FOXcar (3b Box stellen, 04.12.2026): Adresse und Anmeldung der lokalen Schnittstelle der Box (Elli), die
# der Betreiber selbst eintraegt. Die Anmeldung steht nie in einem Beleg, im Protokoll, an einem Sensor oder in der Diagnose.
ELLI_ADRESSE = "elli_adresse"
ELLI_BENUTZER = "elli_benutzer"
ELLI_PASSWORT = "elli_passwort"
# Ein leerer Benutzer gilt als dieser, wie bei FOXcore (service_user in ha_foxwallbox.py, DEFAULT_SETTINGS; 06.12.2026)
ELLI_BENUTZER_STANDARD = "technician"
# Die Plattformen der Box (switch, number, button und select, je nur mit ihren Entitaeten; Plan "V13 und die Dienststelle") gibt es
# mit der Ladestation in HA (box_eigen.ladestation_da), switch und number dazu mit den Geraeten (Baustein 5, Entitaeten von FOXdev).
PLATTFORMEN_BOX = ["switch", "number", "button", "select"]
PLATTFORMEN_GERAETE = ["switch", "number", "select"]  # select seit 0.21.0: die Wahl je Ueberschussgeraet
# Stufe 5c1: die Einstellungen des Autos; Stufe 5c2a: dazu der Parkplatz (device_tracker)
PLATTFORMEN_AUTO = ["number", "switch", "time", "text", "select", "button", "device_tracker"]


def elli_zugang(optionen) -> tuple:
    """Adresse, Benutzer und Passwort der Box aus den Einstellungen; ein leerer Benutzer gilt als ELLI_BENUTZER_STANDARD."""
    optionen = optionen or {}
    benutzer = str(optionen.get(ELLI_BENUTZER) or "").strip() or ELLI_BENUTZER_STANDARD
    return optionen.get(ELLI_ADRESSE), benutzer, optionen.get(ELLI_PASSWORT)


def plattformen(box: bool, geraete: bool = False, auto: bool = False) -> list:
    """Die Plattformen dieses Eintrags: sensor immer, die vier der Box nur mit der Box (Teil 5), switch und number auch mit den
    Geraeten (Baustein 5), die sechs der Einstellungen mit dem Auto (Stufe 5c1) und dessen Parkplatz (Stufe 5c2a); jede hoechstens
    einmal, in dieser Reihenfolge."""
    aus = PLATTFORMEN + (PLATTFORMEN_BOX if box else [])
    aus = aus + [p for p in (PLATTFORMEN_GERAETE if geraete else []) if p not in aus]
    return aus + [p for p in (PLATTFORMEN_AUTO if auto else []) if p not in aus]
