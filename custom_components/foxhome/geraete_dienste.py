"""FOXhome, Baustein 5a: die Dienste der Geraete ohne HA - was FOXcores sieben FOXplugs-Dienste pruefen, schreiben und antworten.

Vorlage ist FOXcores custom_components/foxcore/__init__.py (Commit 6fb9aec, sha256 40f132a8...): set_foxplugs (1490-1520),
set_foxplugs_device_override (1522-1581), reset_foxplugs_learning (1583-1687), set_foxplugs_program (1689-1790), foxplugs_befehl
(2846-3104, mit den Kettenbefehlen trocknen/nicht_trocknen aus _async_kette_befehl), set_foxplugs_sperre (3125-3169) und
foxplugs_programm (3193-3276), dazu ihre Helfer _hauptschalter_override_pruefen, _alter_dienst_geraet und
_alter_dienst_wahl_schreiben. Die Rumpfe sind Wort fuer Wort uebernommen, in derselben Reihenfolge der Pruefungen und
Schreibvorgaenge; die Regeln selbst stehen im Kern (kern/geraete.py), die Dienste fragen ihn nur.

Ohne HA heisst:
  - ein Dienst ist eine Funktion (umgebung, daten) -> Antwort. Registriert wird erst in Stufe 3 (mit SCHEMATA unten als Vorlage).
  - Abgelehnt wird mit DienstFehler und FOXcores Text (in HA wird daraus ServiceValidationError).
  - hass.async_add_executor_job faellt weg: die Funktionen laufen ohnehin im Arbeitsfaden; wo FOXcore unter _STATE_LOCK
    pruefte und schrieb, halten sie denselben Riegel (umgebung.riegel = geraete_ablage.RIEGEL, derselbe wie im Takt).
  - Der Koordinator ist die Umgebung: takt_sofort() an der Stelle von coordinator.async_refresh() (die Antwort traegt die Lage
    NACH dem Befehl), takt_anfordern() an der Stelle von async_request_refresh(). Ohne Koordinator gibt takt_sofort None.
  - Die drei Hilfen aus ha_foxplugs.py, die ueber HA schrieben (async_set_foxplugs_option, async_set_foxplugs_device_override,
    async_set_foxplugs_device_field), stehen hier als option_setzen, uebersteuerung_setzen und geraetefeld_setzen.
Die Texte sind FOXcores Texte; nur "FOXcore ist nicht eingerichtet" heisst seit Stufe 3f "FOXdev ist nicht eingerichtet".

Seit Stufe 3e dazu foxdev_voreinstellungen (ohne Vorbild in FOXcore): die Voreinstellungen eines Geraets lesen und setzen.

Seit Stufe 4d, zweitem Teil (11.12.2026), traegt die Einrichtung die Geraete (Eintrag 1.3): FOXdevs Liste folgt ihr, und set_foxplugs
weist eine Liste (foxplugs_devices) ab, sobald das gilt (umgebung.liste_aus_einrichtung); sonst ginge sie beim naechsten Start verloren.
Geraete legt der Dialog "Geraet" in HA an, aendert und entfernt sie. Die anderen Schluessel von set_foxplugs bleiben, wie sie sind.

Seit Stufe 4e, drittem Teil (16.12.2026, Ablage je Geraet): device_key ist der feste Schluessel des Geraets, nicht mehr immer seine
Dose. Die Dienste finden einen Eintrag der gespeicherten Liste darum ueber seinen Schluessel (einrichtung.listen_schluessel, wie der
Kern ihn liest), nicht ueber switch_entity_id; sonst schrieben die Zyklusdauer, das Feld und die Voreinstellungen eines umgezogenen
Geraets ins Leere.
"""

from __future__ import annotations

import json
from typing import Any, Protocol

from .kern import einrichtung as E
from .kern import geraete as G
from .kern import geraete_uhr as dt_util


class DienstFehler(Exception):
    """Ein abgelehnter Dienstaufruf (in HA: ServiceValidationError), mit FOXcores Text."""


class Umgebung(Protocol):
    """Was ein Dienst braucht (FOXcore: hass und der Koordinator von FOXplugs)."""

    eintrag: Any  # der Eintrag mit .options (dict), None ohne Einrichtung - hass.config_entries.async_entries(DOMAIN)[0]
    states: Any   # states.get(entity_id) - der Befehlsdienst liest den Schalter (Abbrechen entfernt auch "Dose an")
    riegel: Any   # geraete_ablage.RIEGEL - derselbe Riegel wie Takt und Ablage

    def ablage(self) -> Any: ...  # geraete_ablage.FoxcoreFoxplugsStore - FoxcoreFoxplugsStore(hass)

    def optionen_schreiben(self, options: dict) -> None: ...  # hass.config_entries.async_update_entry(entry, options=options)

    def takt_sofort(self) -> dict | None: ...  # coordinator.async_refresh(); coordinator.data - None ohne Koordinator

    def takt_anfordern(self) -> None: ...  # coordinator.async_request_refresh() - nichts ohne Koordinator

    # Stufe 4d, zweiter Teil: True, sobald FOXdevs Liste der Einrichtung folgt (dann weist set_foxplugs eine Liste ab); fehlt es, False
    liste_aus_einrichtung: bool


# Die Schemata der Dienste, wie FOXcore sie registriert (vol.Schema in __init__.py). "pflicht"/"frei": Feldnamen; "in": erlaubte
# Werte (vol.In); "override": der Pruefer _validate_override_value (leer oder einer der Werte, klein geschrieben, ohne Leerraum).
OVERRIDE_WERTE = ("start", "pause", "arm", "run_now")
SCHEMATA: dict[str, dict[str, Any]] = {
    G.SERVICE_SET_FOXPLUGS: {"pflicht": (), "frei": ("foxplugs_active", "foxplugs_devices", "search_window_hours", "foxplugs_dry_run")},
    G.SERVICE_SET_FOXPLUGS_DEVICE_OVERRIDE: {"pflicht": ("device_key",),
                                             "frei": ("override", "manual_duration_slots_override", "enabled", "allow_battery_supply")},
    G.SERVICE_RESET_FOXPLUGS_LEARNING: {"pflicht": ("device_key", "programm"), "frei": ()},
    G.SERVICE_SET_FOXPLUGS_PROGRAM: {"pflicht": ("device_key",), "frei": ("programm",)},
    G.SERVICE_FOXPLUGS_BEFEHL: {"pflicht": ("device_key", "befehl"), "frei": ("fertig_um", "programm"), "in": {"befehl": G.DIENST_BEFEHLE}},
    G.SERVICE_SET_FOXPLUGS_SPERRE: {"pflicht": ("device_key", "aktiv"), "frei": ()},
    G.SERVICE_FOXPLUGS_PROGRAMM: {"pflicht": ("device_key", "aktion"), "frei": ("programm_id",) + G.PROGRAMM_FELDER,
                                  "in": {"aktion": G.PROGRAMM_AKTIONEN}},
    G.SERVICE_FOXDEV_VOREINSTELLUNGEN: {"pflicht": ("device_key",), "frei": G.VOREINSTELLUNG_FELDER + ("zuruecksetzen",)},
}


class SchemaFehler(DienstFehler):
    """Was das Schema in HA ablehnt, bevor der Dienst laeuft (vol.Invalid)."""


def daten_pruefen(dienst: str, daten: dict[str, Any]) -> dict[str, Any]:
    """Was HA vor dem Dienst prueft, soweit es Entscheidungen traegt: Pflichtfeld fehlt, fremdes Feld, Wert ausserhalb von vol.In,
    und der Override-Pruefer (normalisiert). Typumwandlungen (cv.boolean, vol.Coerce) macht erst die Registrierung in Stufe 3."""
    schema = SCHEMATA[dienst]
    for feld in schema["pflicht"]:
        if feld not in daten:
            raise SchemaFehler("required key not provided @ data['%s']" % feld)
    erlaubt = set(schema["pflicht"]) | set(schema["frei"])
    for feld in daten:
        if feld not in erlaubt:
            raise SchemaFehler("extra keys not allowed @ data['%s']" % feld)
    for feld, werte in schema.get("in", {}).items():
        if feld in daten and daten[feld] not in werte:
            raise SchemaFehler("value must be one of %r @ data['%s']" % (sorted(werte), feld))
    aus = dict(daten)
    if dienst == G.SERVICE_SET_FOXPLUGS_DEVICE_OVERRIDE and "override" in aus:
        normalisiert = str(aus["override"] or "").strip().lower()
        if normalisiert and normalisiert not in OVERRIDE_WERTE:
            raise SchemaFehler("override must be empty or one of %s, got %r" % (OVERRIDE_WERTE, aus["override"]))
        aus["override"] = normalisiert
    return aus


def _eintrag(u: Umgebung) -> Any:
    return getattr(u, "eintrag", None)


# --------------------------------------------------------------------------------------------------------------------------------
# set_foxplugs (FOXcore __init__.py 1490-1520)
# --------------------------------------------------------------------------------------------------------------------------------
LISTE_IN_DER_EINRICHTUNG = ("Die Geräte stehen in der Einrichtung von FOXhome: in Home Assistant bei FOXhome „Gerät hinzufügen“, "
                            "ein Gerät dort ändern oder entfernen.")


def set_foxplugs(u: Umgebung, daten: dict[str, Any]) -> None:
    entry = _eintrag(u)
    if entry is None:
        return None
    payload = G.normalize_foxplugs_service_payload(dict(daten))
    if "foxplugs_devices" in payload and getattr(u, "liste_aus_einrichtung", False):
        raise DienstFehler(LISTE_IN_DER_EINRICHTUNG)
    if "foxplugs_devices" in payload:
        # Stufe 3b: FOXdev kennt drei Klassen. Ein Eintrag mit einer anderen oder ohne Klasse wird nicht gespeichert.
        liegen: list[dict[str, Any]] = []
        geraete = G._parse_foxplugs_devices(payload["foxplugs_devices"], liegen)
        if liegen:
            raise DienstFehler("FOXdev kennt nur die Klassen %s: %s" % (
                ", ".join(sorted(G.FOXPLUGS_PROFILES)),
                "; ".join("%s (%s) hat %s" % (g["name"], g["switch_entity_id"], repr(g["profile"]) if g["profile"] else "keine")
                          for g in liegen)))
        # Stufe 3e: ungueltige Voreinstellungen werden ebenfalls nicht gespeichert (im Takt gaelte sonst still die Klasse).
        falsch = [g for g in geraete if g.get("voreinstellungen_fehler")]
        if falsch:
            raise DienstFehler("Ungültige Voreinstellungen: %s" % "; ".join(
                "%s (%s): %s" % (g["name"], g["switch_entity_id"], ", ".join(g["voreinstellungen_fehler"])) for g in falsch))
    options = dict(entry.options or {})
    config = dict(options.get(G.CONF_FOXPLUGS) or {})
    config.update(payload)
    options[G.CONF_FOXPLUGS] = config
    u.optionen_schreiben(options)
    u.takt_anfordern()
    return None


# --------------------------------------------------------------------------------------------------------------------------------
# set_foxplugs_device_override (1522-1581) mit _hauptschalter_override_pruefen (Dateiende)
# --------------------------------------------------------------------------------------------------------------------------------
def _hauptschalter_override_pruefen(u: Umgebung, override: str | None) -> None:
    """DienstFehler, wenn ein Befehl bei ausgeschaltetem FOXplugs kommt; sonst nichts."""
    entry = _eintrag(u)
    aktiv = G._bool_setting(G._foxplugs_config(entry), "foxplugs_active") if entry is not None else True
    grund = G.hauptschalter_override_grund(aktiv, override)
    if grund is not None:
        raise DienstFehler(
            f"override {override} abgelehnt: {grund} ({G.BEFEHL_GRUND_TEXTE.get(grund, grund)}) - im Handbetrieb schaltet FOXplugs nichts"
        )


def set_foxplugs_device_override(u: Umgebung, daten: dict[str, Any]) -> None:
    device_key = str(daten["device_key"]).strip()
    store = u.ablage()
    if "override" in daten:
        override_raw = daten.get("override") or ""
        override_value = override_raw if override_raw in OVERRIDE_WERTE else None
        _hauptschalter_override_pruefen(u, override_value)
        store.set_manual_override(device_key, override_value)

    if "enabled" in daten:
        store.set_device_enabled(device_key, bool(daten["enabled"]))

    if "allow_battery_supply" in daten:
        store.set_allow_battery_supply(device_key, bool(daten["allow_battery_supply"]))

    entry = _eintrag(u)
    if entry is None:
        return None

    if "manual_duration_slots_override" in daten:
        options = dict(entry.options or {})
        config = dict(options.get(G.CONF_FOXPLUGS) or {})
        try:
            device_list = json.loads(config.get("foxplugs_devices") or "[]")
        except (TypeError, ValueError):
            device_list = []
        if isinstance(device_list, list):
            changed = False
            for item in device_list:
                if isinstance(item, dict) and E.listen_schluessel(item) == device_key:
                    item["manual_duration_slots_override"] = daten["manual_duration_slots_override"]
                    changed = True
            if changed:
                config["foxplugs_devices"] = json.dumps(device_list)
                options[G.CONF_FOXPLUGS] = config
                u.optionen_schreiben(options)

    u.takt_anfordern()
    return None


# --------------------------------------------------------------------------------------------------------------------------------
# reset_foxplugs_learning (1583-1687)
# --------------------------------------------------------------------------------------------------------------------------------
def reset_foxplugs_learning(u: Umgebung, daten: dict[str, Any]) -> dict[str, Any]:
    device_key = str(daten["device_key"]).strip()
    programm = str(daten["programm"]).strip()
    store = u.ablage()
    G.programmliste_laden(store)  # Stufe 4: aus der Ablage

    if not G.programm_bekannt(device_key, programm):
        bekannt = G.programme_namen(device_key)
        raise DienstFehler(
            f"'{programm}' ist kein Programm von {device_key}. Gueltig: "
            + (", ".join(bekannt) if bekannt else "(dieses Geraet hat keine)")
            + f" - oder '{G.FOXPLUGS_RESET_ALLE}' fuer das ganze Geraet."
        )

    stored = store.get_device_state(device_key)
    grund = G.reset_verweigerungsgrund(stored)
    if grund is not None:
        raise DienstFehler(
            f"Zuruecksetzen abgelehnt: {grund}."
            " Erst den Lauf abwarten oder die Dose von Hand ausschalten."
        )

    if programm == G.FOXPLUGS_RESET_ALLE:
        ergebnis = store.reset_device_learning(device_key)
        antwort = {
            "geraet": device_key,
            "programm": programm,
            "geraetezeilen": ergebnis["geraetezeilen"],
            "programmzeilen": ergebnis["programmzeilen"],
        }
    else:
        programm_id = G.programm_id_fuer(device_key, programm)
        if programm_id is None:
            raise DienstFehler(
                f"'{programm}' gilt als bekannt, laesst sich aber nicht auf eine"
                f" Kennung aufloesen. Das ist ein Fehler in der Programmliste von"
                f" {device_key}, kein Bedienfehler."
            )
        zeilen = store.reset_program(device_key, programm_id)
        antwort = {
            "geraet": device_key,
            "programm": programm_id,
            "geraetezeilen": 0,
            "programmzeilen": zeilen,
            "hinweis": (
                "Solange das Lernen je Programm nicht steht (Stufe 2), gibt es"
                " keine Programmzeilen - 0 ist hier der erwartete Wert."
            ),
        }

    if _eintrag(u) is not None:
        u.takt_anfordern()
    return antwort


# --------------------------------------------------------------------------------------------------------------------------------
# set_foxplugs_program (1689-1790) mit _alter_dienst_geraet und _alter_dienst_wahl_schreiben (Dateiende)
# --------------------------------------------------------------------------------------------------------------------------------
def _alter_dienst_geraet(u: Umgebung, device_key: str) -> tuple[dict | None, bool]:
    """Der Eintrag des Geraets aus foxplugs_devices und der FOXplugs-Hauptschalter - (None, False) ohne Einrichtung."""
    entry = _eintrag(u)
    if entry is None:
        return None, False
    config = G._foxplugs_config(entry)
    geraet = next((d for d in G._parse_foxplugs_devices(config.get("foxplugs_devices")) if G.device_key_for(d) == device_key), None)
    return geraet, G._bool_setting(config, "foxplugs_active")


def _alter_dienst_wahl_schreiben(store: Any, device_key: str, zeile: dict, programm_id: str, jetzt: float,
                                 geraet: dict | None, aktiv: bool) -> None:
    """Wahl schreiben und, wo die Wahl einen Auftrag setzt, auch ihn - aus der Zeile VOR der Wahl, unter dem Riegel des Aufrufers."""
    auftrag = G.wahl_auftrag_felder(zeile, geraet, jetzt, aktiv and store.get_device_enabled(device_key),
                                    store.get_sperre_aktiv(device_key))
    store.set_selected_program(device_key, programm_id, jetzt)
    if auftrag:
        store.set_device_state(device_key, **auftrag)


def set_foxplugs_program(u: Umgebung, daten: dict[str, Any]) -> None:
    device_key = str(daten["device_key"]).strip()
    programm = str(daten.get("programm") or "").strip()
    store = u.ablage()
    wahl_geraet, wahl_aktiv = _alter_dienst_geraet(u, device_key)

    def _ausfuehren():
        with u.riegel:
            G.programmliste_laden(store)  # Stufe 4: aus der Ablage, unter dem Riegel
            zeile = store.get_device_state(device_key)
            if zeile is None:
                return "unbekannt", None
            if not programm:
                store.set_selected_program(device_key, None, None)
                return "geleert", None
            if G.wahl_etikettiert_lauf(zeile) == "handlauf":
                return "laeuft", None
            programm_id = G.programm_id_fuer(device_key, programm)
            if programm_id is None or not G.programm_waehlbar(device_key, programm_id):
                return "nicht_waehlbar", G.programme_namen(device_key, nur_waehlbare=True)
            _alter_dienst_wahl_schreiben(store, device_key, zeile, programm_id, dt_util.utcnow().timestamp(), wahl_geraet, wahl_aktiv)
            return "gewaehlt", None

    ergebnis, bekannt = _ausfuehren()
    if ergebnis == "unbekannt":
        raise DienstFehler(
            f"'{device_key}' ist FOXplugs nicht bekannt - Schreibweise pruefen"
            " (die entity_id der Dose, Zeichen fuer Zeichen wie in HA)."
        )
    if ergebnis == "laeuft":
        raise DienstFehler(
            f"{device_key} laeuft gerade von Hand - eine Programmwahl mitten im Handlauf wuerde ihn"
            " nachtraeglich etikettieren und lernen (das Programm muss VORHER gewaehlt"
            " sein). Die Wahl LOESCHEN geht jederzeit (Feld programm leer lassen)."
        )
    if ergebnis == "nicht_waehlbar":
        raise DienstFehler(
            f"'{programm}' ist kein waehlbares Programm von {device_key} (unbekannt oder ausgeblendet). Gueltig: "
            + (", ".join(bekannt) if bekannt else "(dieses Geraet hat keine)")
        )

    if _eintrag(u) is None:
        return None
    u.takt_anfordern()
    return None


# --------------------------------------------------------------------------------------------------------------------------------
# foxplugs_befehl (2846-3104), die Kettenbefehle aus _async_kette_befehl (Dateiende)
# --------------------------------------------------------------------------------------------------------------------------------
def _lage_nach_takt(u: Umgebung, device_key: str, feld: str) -> Any:
    """Der sofortige Takt (coordinator.async_refresh) und das Feld des Geraets aus seiner Lage - None ohne Koordinator."""
    daten = u.takt_sofort()
    if daten is None:
        return None
    wert = None
    for eintrag in (((daten or {}).get("foxplugs") or {}).get("summary") or {}).get("devices") or []:
        if eintrag.get("device_key") == device_key:
            wert = eintrag.get(feld)
    return wert


def _kette_befehl(u: Umgebung, device_key: str, befehl: str, programm: str) -> dict[str, Any]:
    entry = _eintrag(u)
    if entry is None:
        raise DienstFehler("FOXdev ist nicht eingerichtet")
    config = G._foxplugs_config(entry)
    geraete = G._parse_foxplugs_devices(config.get("foxplugs_devices"))
    aktiv = G._bool_setting(config, "foxplugs_active")
    store = u.ablage()
    zeitpunkt = dt_util.utcnow().timestamp()

    def _ausfuehren():
        with u.riegel:
            return G.kette_befehl_ausfuehren(store, geraete, aktiv, device_key, befehl, programm, zeitpunkt)

    ergebnis, grund, text = _ausfuehren()
    if ergebnis == "fehler":
        raise DienstFehler(text)
    if ergebnis == "abgelehnt":
        raise DienstFehler(f"{befehl} fuer {device_key} abgelehnt: {grund} ({G.KETTE_GRUND_TEXTE.get(grund, grund)})")
    lage = _lage_nach_takt(u, device_key, "lage")  # die Lage NACH dem Befehl - und der Takt loest die Kette gleich auf
    return {"angenommen": True, "grund": None if ergebnis == "angenommen" else "unveraendert", "lage": lage}


def foxplugs_befehl(u: Umgebung, daten: dict[str, Any]) -> dict[str, Any]:
    device_key = str(daten["device_key"]).strip()
    befehl = str(daten["befehl"]).strip()
    programm = str(daten.get("programm") or "").strip()
    fertig_roh = str(daten.get("fertig_um") or "").strip()
    if befehl in G.KETTE_BEFEHLE:  # Stufe 2 28.09.2026: trocknen / nicht_trocknen - der Wunsch der Waschmaschine, KEIN Strom
        return _kette_befehl(u, device_key, befehl, programm)
    if befehl not in G.DIENST_BEFEHLE:
        raise DienstFehler(f"'{befehl}' ist kein Befehl. Gueltig: {', '.join(G.DIENST_BEFEHLE)}")
    entry = _eintrag(u)
    if entry is None:
        raise DienstFehler("FOXdev ist nicht eingerichtet")
    config = G._foxplugs_config(entry)
    geraet = next(
        (d for d in G._parse_foxplugs_devices(config.get("foxplugs_devices")) if G.device_key_for(d) == device_key),
        None,
    )
    if geraet is None:
        raise DienstFehler(
            f"'{device_key}' ist kein FOXplugs-Geraet - Schreibweise pruefen"
            " (die entity_id der Dose, Zeichen fuer Zeichen wie in HA)."
        )
    wahl_loeschen = befehl == "programm_waehlen" and "programm" in daten and not programm
    programm_id = None
    if programm:
        G.programmliste_laden(u.ablage())
        if befehl == "abbrechen":
            raise DienstFehler(
                "abbrechen nimmt kein Programm - Abbrechen loescht auch die Programmwahl (ausser, ein Lauf hat schon begonnen)"
            )
        programm_id = G.programm_id_fuer(device_key, programm)
        if programm_id is None:
            bekannt = G.programme_namen(device_key, nur_waehlbare=True)
            raise DienstFehler(
                f"'{programm}' ist kein Programm von {device_key}. Gueltig: "
                + (", ".join(bekannt) if bekannt else "(dieses Geraet hat keine)")
            )
        if not G.programm_waehlbar(device_key, programm_id):
            raise DienstFehler(
                f"'{programm}' ist fuer {device_key} ausgeblendet - erst in der FOXplugs-Programmpflege wieder einblenden"
            )
    elif befehl == "programm_waehlen" and not wahl_loeschen:
        raise DienstFehler(
            "programm_waehlen braucht das Feld programm - leer uebergeben loescht die Wahl"
        )
    fertig_um = None
    if fertig_roh:
        wann = dt_util.parse_datetime(fertig_roh)
        if wann is None:
            raise DienstFehler(
                f"fertig_um '{fertig_roh}' ist keine Zeit (ISO 8601, z. B. 2026-09-12T17:00; ohne Zone Ortszeit)"
            )
        fertig_um = dt_util.as_utc(wann).timestamp()
    zeitpunkt = dt_util.utcnow()
    if befehl == "termin" and (fertig_um is None or fertig_um <= zeitpunkt.timestamp()):
        raise DienstFehler("termin braucht fertig_um, und zwar in der Zukunft")
    aktiv = G._bool_setting(config, "foxplugs_active")
    store = u.ablage()

    def _ausfuehren():
        with u.riegel:
            stored = store.get_device_state(device_key)
            if stored is None:
                return "keine_zeile", None, None
            G.programmliste_laden(store)
            if programm_id is not None and not G.programm_waehlbar(device_key, programm_id):
                return "ausgeblendet", None, None
            frei = aktiv and store.get_device_enabled(device_key)
            sperre = store.get_sperre_aktiv(device_key)  # Baustufe 3
            zeile = dict(stored)
            schalter = u.states.get(str(geraet.get("switch_entity_id") or ""))
            dose_an = (schalter.state == "on") if schalter is not None and schalter.state in ("on", "off") else None
            wahl_neu = programm_id is not None and (
                not G.befehl_in_kraft("programm_waehlen", zeile, zeitpunkt.timestamp(), programm_id)
                or (sperre and not G.sperre_strom_offen(zeile, zeitpunkt.timestamp()))
            )
            loeschen_neu = wahl_loeschen and G.gewaehltes_programm(zeile, zeitpunkt.timestamp()) is not None
            wahl_auftrag: dict = {}
            if wahl_neu or loeschen_neu or programm_id is not None:
                grund = G.befehle_erlaubt(
                    zeile, G.auftrags_programmzeile(store, device_key, zeile, zeitpunkt), geraet,
                    zeitpunkt.timestamp(), frei, sperre, dose_an,
                )["programm_waehlen"]
                if wahl_neu and grund is not None:
                    return "abgelehnt", grund, None
                if loeschen_neu and grund is not None and grund not in G.WAHL_GRUENDE_NUR_SETZEN:
                    return "abgelehnt", grund, None
                if grund is None and programm_id is not None and not loeschen_neu:
                    wahl_auftrag = G.wahl_auftrag_felder(zeile, geraet, zeitpunkt.timestamp(), frei, sperre)
                if wahl_neu:
                    zeile.update(selected_program_id=programm_id, selected_program_at=zeitpunkt.timestamp())
            felder: dict = {}
            if befehl != "programm_waehlen" and not G.befehl_in_kraft(
                befehl, zeile, zeitpunkt.timestamp(), programm_id, fertig_um, dose_an
            ):
                programmzeile = G.auftrags_programmzeile(store, device_key, zeile, zeitpunkt)
                grund = G.dienst_befehl_grund(befehl, G.befehle_erlaubt(zeile, programmzeile, geraet, zeitpunkt.timestamp(), frei, sperre,
                                                                        dose_an), zeile, zeitpunkt.timestamp())
                if grund is not None:
                    return "abgelehnt", grund, None
                if befehl == "termin":
                    bloecke, planzeile = G.termin_eingang(
                        zeile, programmzeile, geraet.get("manual_duration_slots_override"),
                        voreinstellungen=G.voreinstellungen_von(geraet),
                    )
                    plan = G.termin_plan(fertig_um, bloecke, planzeile, str(geraet.get("profile") or ""), zeitpunkt,
                                         voreinstellungen=G.voreinstellungen_von(geraet))
                    if plan["grund"] is not None:
                        return "abgelehnt", plan["grund"], plan["fruehester_termin"]
                felder = G.befehl_felder(befehl, zeile, geraet, fertig_um, zeitpunkt.timestamp())
            felder = {**wahl_auftrag, **felder, **G.kette_wahl_felder(stored, geraet, befehl, programm_id, wahl_loeschen)}
            if loeschen_neu:
                store.set_selected_program(device_key, None, None)
            elif wahl_neu:
                store.set_selected_program(device_key, programm_id, zeitpunkt.timestamp())
                if stored.get("manual_override") == G.ABBRECHEN_WUNSCH and "manual_override" not in felder:
                    felder = {**felder, "manual_override": None}
            if felder:
                store.set_device_state(device_key, **felder)
            return ("angenommen" if wahl_neu or loeschen_neu or felder else "unveraendert"), None, None

    ergebnis, grund, fruehester = _ausfuehren()
    if ergebnis == "keine_zeile":
        raise DienstFehler(
            f"fuer '{device_key}' gibt es noch keine Geraetezeile - erst einen FOXplugs-Takt abwarten"
        )
    if ergebnis == "ausgeblendet":
        raise DienstFehler(
            f"'{programm}' ist fuer {device_key} ausgeblendet - erst in der FOXplugs-Programmpflege wieder einblenden"
        )
    if ergebnis == "abgelehnt":
        zusatz = (
            f" - fruehester erreichbarer Termin: {dt_util.as_local(fruehester).isoformat(timespec='minutes')}"
            if fruehester is not None else ""
        )
        raise DienstFehler(
            f"{befehl} fuer {device_key} abgelehnt: {grund} ({G.BEFEHL_GRUND_TEXTE.get(grund, grund)}){zusatz}"
        )
    lage = _lage_nach_takt(u, device_key, "lage")
    return {"angenommen": True, "grund": None if ergebnis == "angenommen" else "unveraendert", "lage": lage}


# --------------------------------------------------------------------------------------------------------------------------------
# set_foxplugs_sperre (3125-3169)
# --------------------------------------------------------------------------------------------------------------------------------
def set_foxplugs_sperre(u: Umgebung, daten: dict[str, Any]) -> dict[str, Any]:
    device_key = str(daten["device_key"]).strip()
    aktiv = bool(daten["aktiv"])
    entry = _eintrag(u)
    if entry is None:
        raise DienstFehler("FOXdev ist nicht eingerichtet")
    geraete = G._parse_foxplugs_devices(G._foxplugs_config(entry).get("foxplugs_devices"))
    if not any(G.device_key_for(d) == device_key for d in geraete):
        raise DienstFehler(
            f"'{device_key}' ist kein FOXplugs-Geraet - Schreibweise pruefen"
            " (die entity_id der Dose, Zeichen fuer Zeichen wie in HA)."
        )
    store = u.ablage()
    store.set_sperre_aktiv(device_key, aktiv)
    steht = store.get_sperre_aktiv(device_key)
    u.takt_sofort()
    return {"device_key": device_key, "sperre_aktiv": bool(steht)}


# --------------------------------------------------------------------------------------------------------------------------------
# foxplugs_programm (3193-3276)
# --------------------------------------------------------------------------------------------------------------------------------
def foxplugs_programm(u: Umgebung, daten: dict[str, Any]) -> dict[str, Any]:
    device_key = str(daten["device_key"]).strip()
    aktion = str(daten["aktion"]).strip()
    programm_id = str(daten.get("programm_id") or "").strip() or None
    felder = {feld: daten[feld] for feld in G.PROGRAMM_FELDER if feld in daten}
    if aktion not in G.PROGRAMM_AKTIONEN:
        raise DienstFehler(f"'{aktion}' ist keine Aktion. Gueltig: {', '.join(G.PROGRAMM_AKTIONEN)}")
    entry = _eintrag(u)
    if entry is None:
        raise DienstFehler("FOXdev ist nicht eingerichtet")
    geraet = next(
        (d for d in G._parse_foxplugs_devices(G._foxplugs_config(entry).get("foxplugs_devices")) if G.device_key_for(d) == device_key),
        None,
    )
    if geraet is None:
        raise DienstFehler(
            f"'{device_key}' ist kein FOXplugs-Geraet - Schreibweise pruefen"
            " (die entity_id der Dose, Zeichen fuer Zeichen wie in HA)."
        )
    zeitpunkt = dt_util.utcnow()
    store = u.ablage()

    def _ausfuehren():
        with u.riegel:
            return G.programm_pflegen(store, geraet, aktion, programm_id, felder, zeitpunkt.timestamp())

    ergebnis = _ausfuehren()
    if ergebnis["ergebnis"] == "abgelehnt":
        raise DienstFehler(
            f"{aktion} fuer {device_key}{' ' + programm_id if programm_id else ''} abgelehnt: {ergebnis['text']} ({ergebnis['grund']})"
        )
    programme = _lage_nach_takt(u, device_key, "programme")
    return {
        "angenommen": True,
        "grund": None if ergebnis["ergebnis"] == "angenommen" else "unveraendert",
        "programm_id": ergebnis["programm_id"],
        "programme": programme,
    }


# --------------------------------------------------------------------------------------------------------------------------------
# foxdev_voreinstellungen (Stufe 3e, ohne Vorbild in FOXcore)
# --------------------------------------------------------------------------------------------------------------------------------
def foxdev_voreinstellungen(u: Umgebung, daten: dict[str, Any]) -> dict[str, Any]:
    """Stufe 3e (Plan 4a, F5): die Voreinstellungen eines Geraets lesen und setzen.

    Ohne Werte und ohne zuruecksetzen nur lesen. Ein Wert ueberschreibt den der Klasse, None (oder der Wert der Klasse) gibt
    ihn an die Klasse zurueck, zuruecksetzen leert vorher alle eigenen Werte. Geprueft wie in der Geraeteliste
    (G.voreinstellungen_setzen); was nicht passt, lehnt der Dienst mit den Saetzen ab und schreibt nichts. Gespeichert wird im
    Eintrag des Geraets in foxplugs_devices, wie die Zyklusdauer (geraetefeld_setzen). Ungueltige gespeicherte Werte galten
    nie (es galt die Klasse) und fallen beim naechsten Setzen weg.
    Antwort: device_key, klasse, werte (je Voreinstellung der Klasse: wert, klasse, quelle) und geaendert.
    """
    device_key = str(daten["device_key"]).strip()
    entry = _eintrag(u)
    if entry is None:
        raise DienstFehler("FOXdev ist nicht eingerichtet")
    options = dict(entry.options or {})
    config = dict(options.get(G.CONF_FOXPLUGS) or {})
    geraet = next((d for d in G._parse_foxplugs_devices(config.get("foxplugs_devices")) if G.device_key_for(d) == device_key), None)
    if geraet is None:
        raise DienstFehler(f"'{device_key}' ist kein Gerät von FOXdev.")
    profil = str(geraet["profile"])
    eigen = G.voreinstellungen_von(geraet)
    werte = {name: daten[name] for name in G.VOREINSTELLUNG_FELDER if name in daten}
    zuruecksetzen = bool(daten.get("zuruecksetzen"))
    geaendert = False
    if werte or zuruecksetzen:
        neu, fehler = G.voreinstellungen_setzen(profil, eigen, werte, zuruecksetzen)
        if fehler:
            raise DienstFehler("Voreinstellungen abgelehnt: " + "; ".join(fehler))
        if neu != eigen or geraet.get("voreinstellungen_fehler"):
            liste = json.loads(config.get("foxplugs_devices") or "[]")
            for item in liste:
                if isinstance(item, dict) and E.listen_schluessel(item) == device_key:
                    if neu:
                        item["voreinstellungen"] = neu
                    else:
                        item.pop("voreinstellungen", None)
            config["foxplugs_devices"] = json.dumps(liste)
            options[G.CONF_FOXPLUGS] = config
            u.optionen_schreiben(options)
            u.takt_anfordern()
            eigen, geaendert = neu, True
    return {"device_key": device_key, "klasse": profil, "werte": G.klassenwerte(profil, eigen), "geaendert": geaendert}


# --------------------------------------------------------------------------------------------------------------------------------
# Die drei Hilfen aus ha_foxplugs.py (3848-3886), die ueber HA schrieben - fuer Schalter, Suchfenster und Zyklusdauer (Stufe 3)
# --------------------------------------------------------------------------------------------------------------------------------
def option_setzen(u: Umgebung, key: str, value: Any) -> None:
    """async_set_foxplugs_option: eine FOXplugs-Option im Eintrag (Hauptschalter, Suchfenster)."""
    entry = _eintrag(u)
    options = dict(entry.options or {})
    config = dict(options.get(G.CONF_FOXPLUGS) or {})
    config[key] = value
    options[G.CONF_FOXPLUGS] = config
    u.optionen_schreiben(options)


def uebersteuerung_setzen(u: Umgebung, device_key: str, override: str | None) -> None:
    """async_set_foxplugs_device_override: die Uebersteuerung eines Geraets in der Ablage (start/pause/None)."""
    u.ablage().set_manual_override(device_key, override)


def geraetefeld_setzen(u: Umgebung, device_key: str, field: str, value: Any) -> None:
    """async_set_foxplugs_device_field: ein Feld je Geraet in foxplugs_devices (z. B. manual_duration_slots_override)."""
    entry = _eintrag(u)
    options = dict(entry.options or {})
    config = dict(options.get(G.CONF_FOXPLUGS) or {})
    try:
        device_list = json.loads(config.get("foxplugs_devices") or "[]")
    except (TypeError, ValueError):
        device_list = []
    if not isinstance(device_list, list):
        device_list = []
    changed = False
    for item in device_list:
        if isinstance(item, dict) and E.listen_schluessel(item) == device_key:
            item[field] = value
            changed = True
    if changed:
        config["foxplugs_devices"] = json.dumps(device_list)
        options[G.CONF_FOXPLUGS] = config
        u.optionen_schreiben(options)


DIENSTE = {
    G.SERVICE_SET_FOXPLUGS: set_foxplugs,
    G.SERVICE_SET_FOXPLUGS_DEVICE_OVERRIDE: set_foxplugs_device_override,
    G.SERVICE_RESET_FOXPLUGS_LEARNING: reset_foxplugs_learning,
    G.SERVICE_SET_FOXPLUGS_PROGRAM: set_foxplugs_program,
    G.SERVICE_FOXPLUGS_BEFEHL: foxplugs_befehl,
    G.SERVICE_SET_FOXPLUGS_SPERRE: set_foxplugs_sperre,
    G.SERVICE_FOXPLUGS_PROGRAMM: foxplugs_programm,
    G.SERVICE_FOXDEV_VOREINSTELLUNGEN: foxdev_voreinstellungen,
}
