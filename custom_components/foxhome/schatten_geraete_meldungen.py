"""FOXhome, Baustein 5b: die Einrichtung von FOXplugs' Meldungen aus HA und die Grundlage der eigenen Meldungen.

Seit Stufe 2d der Gliederung, Schritt 8 (10.12.2026; docs/gliederung_plan_2026-12-08.md) ist der Vergleich mit HA weg (unten
"Vergleich", bis dahin): die Ausloesungen und Dienstaufrufe der 10 Automationen, ihre Paare mit den Aufrufen des Kerns, die Zaehler,
das Angleichen an HA und der Sensor. FOXhome schickt die Meldungen seit der Uebernahme (05.12.2026) selbst
(geraete_eigen.EigeneMeldungen, eine Unterklasse); FOXcore ist seit S8 am 07.12.2026 aus. Geblieben sind das Lesen der Einrichtung
aus HA (konfiguration_aus_ha; seit Schritt 7 einmal, dann haelt EigeneMeldungen sie im eigenen Speicher) und die Grundlage: der
Zustand des Kerns, seine Eingaenge und der Wecker. Allein rechnet die Grundlage nur und merkt sich, was der Kern rufen wuerde
(aufrufe_kern, laeufe_kern; fuer die Pruefungen); einen Merker, den jemand setzt, bekommt der Kern als "helfer".

Bis dahin, Baustein 5b Stufe 3: FOXplugs' Meldungen im Schatten.

Freigegeben am 02.12.2026 (Bauen und Einspielen in eigener Verantwortung, 5b und die
folgenden Schritte). Der Kern (`kern/geraete_meldungen.py`, Stufe 1
und 2: gegen HA 2026.10.4 selbst ohne Abweichung) rechnet live mit, was heute 10 Automationen in HA tun: die vier Fertigmeldungen und
die vier Fortschritte auf dem Sperrbildschirm (beides Blueprints) und die beiden Automationen "Sonne morgen" (anbieten, Knopf).
FOXhome schickt, setzt und feuert nichts (Regel V13); es rechnet nur und vergleicht.

Konfiguration aus HA, nicht aus dem Repo: Welche Automationen es gibt, ihre Eingaben, Handys, Benutzer und Namen liest der Schatten beim
Start aus HAs eigener Maschine: die Instanzen der beiden Blueprints (`foxcore/foxplugs_fertigmeldung.yaml`, `..._sperrbildschirm.yaml`)
mit HAs Eingaben samt den Vorgaben des Blueprints (`inputs_with_default`), die beiden Automationen "Sonne morgen" an ihrem Aufbau (Zeit-
und Sonnen-Ausloeser mit `handys`; Knopf-Ereignisse mit `wer_map`, `geraet_map` und `alle_handys`) und ihrem Wortlaut. Personen,
Benutzer- und Geraete-Kennungen stehen darum nirgends im Repo. Ob der Wortlaut noch der vom 02.12. ist, nach dem der Kern gebaut ist,
zeigt der Sensor (`konfiguration.wortlaut`: sha256 der Blueprint-Dateien, config_hash der beiden Automationen, dieselben Werte wie in
HA am 02.12.). Ausgeschaltete Automationen rechnet der Kern nicht mit. Laedt HA die Automationen neu oder schaltet eine an oder aus,
liest der Schatten neu und haengt die Ausloeser im Kern neu an.

Eingaben des Kerns: FOXplugs' Status (Attribut `devices`; jeder state_changed ist ein "wechsel", wie HAs Vorlagen-Ausloeser neu rechnen),
die Dosen, die Projektion Speicherladen, die Sonnenuntergaenge, wie HAs sun-Ausloeser sie rechnet, FOXplugs' Ereignisse und die Knoepfe
(`mobile_app_notification_action` mit `context.user_id`). Merker, die jemand ausserhalb der 10 Automationen setzt, bekommt der Kern als
"helfer". Beginnt der Schatten mit HA, laeuft im Kern "start" (Ausloeser anhaengen, dann "homeassistant start"); laedt FOXhome bei
laufendem HA, laeuft "anhaengen" (ohne Start-Ausloeser). Vorher stehen die Merker und `last_triggered` von "anbieten" aus HA im Kern.
Faellige Termine des Kerns laufen vor jedem Eingang mit dem Stand davor; was beim Lesen der Konfiguration ankommt, wartet und laeuft
danach in seiner Reihenfolge.

Vergleich: Jeder Dienstaufruf einer der 10 Automationen in HA (Ereignis `call_service`, den Lauf erkennt der Kontext von
`automation_triggered`) sucht sein Gegenstueck unter den Aufrufen des Kerns: gleiche Automation, gleicher Dienst, gleiche Daten nach
`gleich_wie_ha` (Typen und Reihenfolge der Schluessel wie in HA; Kennungen `<Basis>_<Sekunden>` duerfen um SPIEL_S abweichen, HA nimmt
`now()` ein paar Millisekunden nach dem Ereignis) binnen FENSTER_S (ein echter Push dauert im Median 0,28 s, gemessen bis 8 s; danach erst
kommt der naechste Aufruf des Laufs). Gezaehlt werden notify.*, tts.speak, input_text.set_value und foxcore.foxplugs_befehl; was ein
Dienst im selben Kontext weiter aufruft (tts.speak -> media_player.play_media, FOXcores Befehl -> die Dose), zaehlt nicht. Dazu jeder
Lauf (`automation_triggered`) gegen die Laeufe des Kerns. Was nach WARTEN_S kein Gegenstueck hat, ist "nur HA" oder "nur FOXhome".
Danach folgt der Kern HA: ein Merker, den HA anders gesetzt hat (auch die Kennung eine Sekunde spaeter), und `last_triggered` von
"anbieten" nach einem ungleichen Lauf. Laeufe, die vor dem Start des Schattens ausgeloest wurden, zaehlen nicht.

Grenzen (Bericht docs/baustein5b_foxplugs_meldungen_2026-12-02.md): Der Kern rechnet Aufrufe als sofort fertig; schneidet ein neuer
Ausloeser in HA einen Lauf mitten in seinen Pushes ab (restart), sendet der Kern beide. Fehlende Dienste kennt der Schatten nicht (V13:
kein Blick in HAs Dienste), er rechnet, als gaebe es alle.

Seit der Uebernahme von FOXplugs (Baustein 5, 05.12.2026, Schalter "Geraete uebernehmen", Standard aus): uebernommen ruht der Vergleich,
FOXhome schickt die Meldungen selbst (geraete_eigen.EigeneMeldungen, eine Unterklasse dieses Schattens: Status und Projektion stehen
dafuer in self.status und self.speicherladen, gelesen ueber _zustand_lesen, und die Einrichtung kommt auch ausgeschaltet, mit_aus; seit
Stufe 2d der Gliederung, Schritt 7, liest sie das nur noch einmal und haelt sie dann im eigenen Speicher).
Ausgeschaltet nach einer Uebernahme beginnt der Schatten mit HAs Helfern wie oben; FOXhomes Speicher bleibt unberuehrt (bis Stufe 2d,
Schritt 5 gab der Start die 4 Merker daraus einmal an HAs Helfer zurueck, nur mit allen 10 Automationen aus).
"""

from __future__ import annotations

import ast
import hashlib
import json
import logging
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_point_in_utc_time,
    async_track_state_change_event,
)
from homeassistant.helpers.start import async_at_started

from .anlage_werte import wert
from .kern import geraete_meldungen as M
from .kern.zeit import ortszeit
from .schatten import iso

_FOXCORE = wert("FOXCORE", {})  # FOXcores Status von FOXplugs und FOXdure (anlage.py; ohne sie keiner)

_LOGGER = logging.getLogger(__name__)

STATUS = _FOXCORE.get("foxplugs_status")
SPEICHERLADEN = _FOXCORE.get("speicherladen")
BP_FERTIG = "foxcore/foxplugs_fertigmeldung.yaml"
BP_SPERR = "foxcore/foxplugs_sperrbildschirm.yaml"
# Der Wortlaut, nach dem der Kern gebaut ist (02.12.2026, gelesen in HA): sha256 der Blueprint-Dateien, config_hash der Automationen.
SHA_BLUEPRINTS = dict(zip((BP_FERTIG, BP_SPERR), wert("BLUEPRINT_SHA", ())))
SONNE_HASH = {"anbieten": "3192aee2f14902c6", "knopf": "0238034b2e46e17b"}
SONNE_TAG = "foxplugs_sonne_morgen"
EREIGNISSE = (M.EREIGNIS_FRUEH, M.EREIGNIS_FERTIG, M.EREIGNIS_KETTE, M.KNOPF_EREIGNIS)
MERKEN_MAX = 2000  # so viele Aufrufe und Laeufe des Kerns merkt sich die Grundlage allein (aufrufe_kern, laeufe_kern)
NICHT_DA = ("unavailable", "unknown")


# ----------------------------------------------------------------------------------------------------------------------
# Hilfen
# ----------------------------------------------------------------------------------------------------------------------
def config_hash(cfg: Any) -> str:
    """Wie ha-mcp den config_hash einer Automation rechnet (sha256 des sortierten, kompakten JSON, 16 Zeichen)."""
    return hashlib.sha256(json.dumps(cfg, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()[:16]


def _tupel(x: Any) -> Tuple[Any, ...]:
    if isinstance(x, (list, tuple)):
        return tuple(x)
    return (x,) if isinstance(x, str) and x else ()


def _zeit(event) -> float:
    ts = getattr(event, "time_fired_timestamp", None)
    if isinstance(ts, (int, float)):
        return float(ts)
    tf = getattr(event, "time_fired", None)
    return tf.timestamp() if isinstance(tf, datetime) else time.time()


def _laeuft(hass) -> bool:
    """HA laeuft schon (FOXhome laedt neu): dann haengt der Kern nur an, statt zu starten."""
    zustand = getattr(hass, "state", None)
    return getattr(zustand, "name", None) == "running"


def _ts(wert: Any) -> Optional[float]:
    if isinstance(wert, datetime):
        return wert.timestamp()
    if isinstance(wert, str) and wert:
        try:
            return datetime.fromisoformat(wert).timestamp()
        except ValueError:
            return None
    return None


def _sekunden(text: Any) -> float:
    """'00:15:00' oder '-00:15:00' als Sekunden (Versatz des sun-Ausloesers)."""
    s = str(text).strip()
    vorzeichen = -1.0 if s.startswith("-") else 1.0
    teile = [float(x) for x in s.lstrip("+-").split(":")]
    while len(teile) < 3:
        teile.insert(0, 0.0)
    return vorzeichen * (teile[0] * 3600 + teile[1] * 60 + teile[2])


def _sha256_datei(pfad: str) -> Optional[str]:
    try:
        with open(pfad, "rb") as datei:
            return hashlib.sha256(datei.read()).hexdigest()
    except OSError:
        return None


# ----------------------------------------------------------------------------------------------------------------------
# Konfiguration aus HA
# ----------------------------------------------------------------------------------------------------------------------
def _liste(roh: dict, neu: str, alt: str) -> list:
    wert = roh.get(neu, roh.get(alt))
    return wert if isinstance(wert, list) else ([wert] if isinstance(wert, dict) else [])


def sonne_art(roh: Any) -> Optional[str]:
    """Welche der beiden Automationen "Sonne morgen" das ist, an ihrem Aufbau (nicht am Namen)."""
    if not isinstance(roh, dict) or not isinstance(roh.get("variables"), dict) or SONNE_TAG not in json.dumps(roh, default=str):
        return None
    v = roh["variables"]
    arten = {t.get("trigger", t.get("platform")) for t in _liste(roh, "triggers", "trigger") if isinstance(t, dict)}
    if {"wer_map", "geraet_map", "alle_handys"} <= set(v) and "event" in arten:
        return "knopf"
    if "handys" in v and {"time", "sun"} <= arten:
        return "anbieten"
    return None


def fertig_aus_eingaben(eid: str, w: dict) -> M.Fertigmeldung:
    v = M.Fertigmeldung(automation=eid, geraet="", handys=())
    return M.Fertigmeldung(
        automation=eid, geraet=str(w.get("geraet") or ""), handys=_tupel(w.get("handys")), tablets=_tupel(w.get("tablets")),
        sprachdienst=str(w.get("sprachdienst") or ""), ansage=str(w.get("ansage", v.ansage)),
        handy_text=str(w.get("handy_text", v.handy_text)), ansage_ab=str(w.get("ansage_ab", v.ansage_ab)),
        ansage_bis=str(w.get("ansage_bis", v.ansage_bis)), programm_anhaengen=bool(w.get("programm_anhaengen", v.programm_anhaengen)),
        ruecknahme_text=str(w.get("ruecknahme_text") or ""))


def sperr_aus_eingaben(eid: str, w: dict, merker_attribute: Optional[dict]) -> M.Sperrbildschirm:
    a = merker_attribute or {}

    def ganz(x, ersatz):
        try:
            return int(x)
        except (TypeError, ValueError):
            return ersatz

    return M.Sperrbildschirm(
        automation=eid, geraet=str(w.get("geraet") or ""), basis=str(w.get("tag") or ""), merker=str(w.get("merker") or ""),
        handys=_tupel(w.get("handys")), symbol=str(w.get("symbol") or ""), titel=str(w.get("titel") or ""),
        farbe=str(w.get("farbe") or "#26C6DA"), merker_min=ganz(a.get("min"), 0), merker_max=ganz(a.get("max"), 100))


_KARTE_NACH_ID = re.compile(r"^\{\{\s*(\{.*\})\s*\[\s*trigger\.id\s*\]\s*\}\}$", re.S)
_LISTE_M = re.compile(r"\{%-?\s*set m = (\[.*?\])\s*-?%\}", re.S)
_SCHWELLE = re.compile(r"ueberschuss_kwh'\s*\)\s*\|\s*float\(0\)\s*\)\s*>=\s*([0-9]+(?:\.[0-9]+)?)")


def _variablen_im_ersten_schritt(roh: dict) -> dict:
    for s in _liste(roh, "actions", "action"):
        if isinstance(s, dict) and isinstance(s.get("variables"), dict):
            return s["variables"]
    raise KeyError("variables")


def sonne_aus_wortlaut(eid_anbieten: str, anbieten: dict, eid_knopf: str, knopf: dict, warnungen: List[str]) -> M.SonneMorgen:
    """Die beiden Automationen "Sonne morgen" als Konfiguration des Kerns: Handys, Personen und Geraete aus ihren Variablen, die
    Maschinen aus dem Wortlaut (Knoepfe, Programme, Namen), Zeiten aus den Ausloesern und Bedingungen."""
    va, vk = anbieten["variables"], knopf["variables"]
    handys = _tupel(va["handys"])
    if _tupel(vk["alle_handys"]) != handys:
        warnungen.append("Sonne morgen: die Handys von anbieten und Knopf sind verschieden (der Kern nimmt die von anbieten)")
    personen = tuple(M.Person(str(b), str(p["name"]), str(p["handy"])) for b, p in vk["wer_map"].items())
    geraete = tuple((str(d), str(b)) for d, b in vk["geraet_map"].items())
    knopf_von = {}
    for t in _liste(knopf, "triggers", "trigger"):
        if isinstance(t, dict) and t.get("event_type") == M.KNOPF_EREIGNIS and isinstance(t.get("event_data"), dict) and t.get("id"):
            knopf_von[t["id"]] = t["event_data"].get("action")
    v0 = _variablen_im_ersten_schritt(knopf)
    programm = ast.literal_eval(_KARTE_NACH_ID.match(str(v0["programm"]).strip()).group(1))
    name = ast.literal_eval(_KARTE_NACH_ID.match(str(v0["name"]).strip()).group(1))
    liste = ast.literal_eval(_LISTE_M.search(str(_variablen_im_ersten_schritt(anbieten)["knoepfe"])).group(1))
    maschinen = []
    for x in liste:
        if knopf_von.get(x["key"]) != x["id"]:
            warnungen.append(f"Sonne morgen: Knopf {x['id']} loest im Knopf nicht {x['key']} aus")
        maschinen.append(M.Maschine(x["key"], x["id"], x["title"], programm[x["key"]], name[x["key"]]))
    um, nach = "20:00:00", 900.0
    for t in _liste(anbieten, "triggers", "trigger"):
        art = t.get("trigger", t.get("platform")) if isinstance(t, dict) else None
        if art == "time":
            um = str(t["at"])
        elif art == "sun" and t.get("event") == "sunset":
            nach = _sekunden(t.get("offset", "0"))
    ab, bis, schwelle = "19:55:00", "23:30:00", 2.0
    for b in _liste(anbieten, "conditions", "condition"):
        if isinstance(b, dict) and b.get("condition") == "time":
            ab, bis = str(b.get("after", ab)), str(b.get("before", bis))
        elif isinstance(b, dict) and b.get("condition") == "template":
            treffer = _SCHWELLE.search(str(b.get("value_template", "")))
            if treffer:
                schwelle = float(treffer.group(1))
    return M.SonneMorgen(anbieten=eid_anbieten, knopf=eid_knopf, handys=handys, maschinen=tuple(maschinen), personen=personen,
                         geraete=geraete, um=um, nach_sonnenuntergang_s=nach, fenster_ab=ab, fenster_bis=bis, schwelle_kwh=schwelle,
                         tag=SONNE_TAG)


def blueprint_eingaben(ent) -> Optional[dict]:
    """Der use_blueprint-Block einer Automation (Pfad und Eingaben), wie HA ihn an der Entitaet fuehrt.

    HA 2026.12 nennt ihn oeffentlich raw_blueprint_inputs; bis 2026.11 hiess er _blueprint_inputs. Auf der Anlage kam 2026.12.0 am
    03.12.2026 um 21:19: Seitdem fand der Schatten 0 von 8 Automationen der beiden Blueprints, ohne Warnung (gefunden 04.12.)."""
    for name in ("raw_blueprint_inputs", "_blueprint_inputs"):
        bi = getattr(ent, name, None)
        if isinstance(bi, dict):
            return bi
    return None


def _blueprint_aus_roh(roh: Any) -> Optional[str]:
    """Der Blueprint einer Automation, die HA nicht laden konnte (Stufe 2d, Schritt 7): Fehlt etwa die Blueprint-Datei, fuehrt HA sie als
    nicht verfuegbar (UnavailableAutomationEntity), ohne Blueprint-Eingaben und ohne referenced_blueprint, aber mit ihrer Rohfassung
    (use_blueprint mit dem Pfad). Ohne das fiele sie still weg, und eine halbe Einrichtung kaeme in FOXhomes Speicher."""
    block = roh.get("use_blueprint") if isinstance(roh, dict) else None
    pfad = block.get("path") if isinstance(block, dict) else None
    return pfad if isinstance(pfad, str) else None


async def konfiguration_aus_ha(hass: HomeAssistant, mit_aus: bool = False) -> Tuple[Optional[M.Konfiguration], dict]:
    """Die 10 Automationen, wie HA sie gerade hat (in HAs Reihenfolge; ausgeschaltete fehlen), und was dazu zu sagen ist.

    Welche Automation zu welchem Blueprint gehoert, sagt auch HAs oeffentliche Hilfe automations_with_blueprint (dieselbe, mit der
    HA das Loeschen eines benutzten Blueprints verweigert). Findet sie eine, deren Eingaben der Schatten nicht lesen kann, ist das
    eine Warnung, und nicht wie bis 04.12. ein stilles Weglassen.

    mit_aus (Baustein 5 uebernommen, 05.12.2026): auch die ausgeschalteten (uebernommen sind alle 10 aus, FOXhome rechnet ihre
    Einrichtung); sie stehen trotzdem unter "aus".

    unvollstaendig (Stufe 2d der Gliederung, Schritt 7, 09.12.2026): was nicht gelesen werden konnte (eine Automation oder "sonne"). Nur
    eine ganz gelesene Einrichtung uebernimmt geraete_eigen.EigeneMeldungen in den eigenen Speicher. Dazu zaehlt auch eine Automation der
    Blueprints, die HA nicht laden konnte (nicht verfuegbar, etwa weil die Blueprint-Datei fehlt; _blueprint_aus_roh): mit mit_aus ist
    sie unvollstaendig, ohne steht sie wie eine ausgeschaltete unter "aus". Erzeugt ein Blueprint eine Automation, die HA nicht pruefen
    kann, fuehrt HA nur die erzeugte Fassung; die erkennt der Leser nicht."""
    info: Dict[str, Any] = {"fertig": 0, "sperr": 0, "sonne": False, "aus": [], "warnungen": [], "wortlaut": {}, "unvollstaendig": []}
    komponente = hass.data.get("automation")
    if komponente is None or not hasattr(komponente, "entities"):
        info["warnungen"].append("HA hat keine Automationen geladen")
        return None, info
    # erst hier: die Attrappe der Pruefungen hat beides nicht
    from homeassistant.components.automation import automations_with_blueprint
    from homeassistant.components.automation.helpers import async_get_blueprints

    blueprints = async_get_blueprints(hass)
    laut_ha = {eid: BP_FERTIG for eid in automations_with_blueprint(hass, BP_FERTIG)}
    laut_ha.update({eid: BP_SPERR for eid in automations_with_blueprint(hass, BP_SPERR)})
    fertig, sperr, unlesbar = [], [], []
    sonne: Dict[str, Tuple[str, dict]] = {}
    for ent in list(komponente.entities):
        eid = getattr(ent, "entity_id", None)
        bi = blueprint_eingaben(ent)
        pfad = ((bi or {}).get("use_blueprint") or {}).get("path") if bi is not None else None
        pfad = pfad or laut_ha.get(eid)
        roh = getattr(ent, "raw_config", None)
        pfad = pfad or _blueprint_aus_roh(roh)
        art = "fertig" if pfad == BP_FERTIG else "sperr" if pfad == BP_SPERR else (None if pfad else sonne_art(roh))
        if art is None or not eid:
            continue
        zustand = hass.states.get(eid)
        if zustand is None or zustand.state != "on":
            info["aus"].append(eid)
            if not mit_aus:
                continue
        if art in ("fertig", "sperr"):
            if bi is None:
                unlesbar.append(eid)
                info["unvollstaendig"].append(eid)
                info["warnungen"].append(f"{eid}: Blueprint-Eingaben nicht lesbar (Name an der Entitaet nach einem HA-Update anders?)")
                continue
            try:
                werte = dict((await blueprints.async_inputs_from_config(bi)).inputs_with_default)
            except Exception as err:  # noqa: BLE001 - eine unlesbare Instanz darf die anderen nicht mitnehmen
                info["unvollstaendig"].append(eid)
                info["warnungen"].append(f"{eid}: Eingaben nicht lesbar ({type(err).__name__})")
                continue
            if art == "fertig":
                fertig.append(fertig_aus_eingaben(eid, werte))
            else:
                merker = hass.states.get(str(werte.get("merker") or ""))
                sperr.append(sperr_aus_eingaben(eid, werte, None if merker is None else dict(merker.attributes)))
        elif art in sonne:
            info["unvollstaendig"].append(eid)
            info["warnungen"].append(f"Sonne morgen: {art} doppelt ({eid})")
        else:
            sonne[art] = (eid, dict(roh))
    so = None
    if "anbieten" in sonne and "knopf" in sonne:
        for art, (_, roh) in sonne.items():
            info["wortlaut"][art] = "gleich" if config_hash(roh) == SONNE_HASH[art] else "anders"
        try:
            so = sonne_aus_wortlaut(sonne["anbieten"][0], sonne["anbieten"][1], sonne["knopf"][0], sonne["knopf"][1], info["warnungen"])
        except (KeyError, TypeError, ValueError, SyntaxError, AttributeError) as err:
            info["unvollstaendig"].append("sonne")
            info["warnungen"].append(f"Sonne morgen nicht lesbar ({type(err).__name__})")
    elif sonne:
        info["unvollstaendig"].append("sonne")
        info["warnungen"].append("Sonne morgen: nur eine der beiden Automationen ist an, der Kern rechnet beide nicht")
    konfig = M.Konfiguration(tuple(fertig), tuple(sperr), so)
    info.update(fertig=len(fertig), sperr=len(sperr), sonne=so is not None)
    if not fertig and not sperr:
        info["warnungen"].append("keine Fertigmeldung und kein Sperrbildschirm an")  # bis Stufe 3f mit der Zahl der Anlage vom 02.12.
    info["warnungen"].extend(M.pruefe_konfiguration(konfig))
    # Bis 0.22.2 auch ohne eine Fertigmeldung und ohne einen Sperrbildschirm: das schrieb jeder Haushalt ohne die Automationen bei jedem
    # Start und jedem Neuladen der Automationen (17.12.2026); dort gilt seit 0.22.2 FOXhomes eigene Einrichtung (geraete_eigen)
    if unlesbar:
        _LOGGER.warning("FOXhome Meldungen der Geraete: %d Fertigmeldungen, %d Sperrbildschirme gelesen, %d Automationen nicht lesbar",
                        len(fertig), len(sperr), len(unlesbar))
    return konfig, info


async def blueprints_pruefen(hass: HomeAssistant) -> Dict[str, str]:
    """sha256 der beiden Blueprint-Dateien gegen den Stand vom 02.12. (im Executor, nach dem Start: der Start wartet auf keine Datei)."""
    aus = {}
    for pfad, soll in SHA_BLUEPRINTS.items():
        ist = await hass.async_add_executor_job(_sha256_datei, hass.config.path("blueprints", "automation", *pfad.split("/")))
        aus[os.path.basename(pfad)] = "fehlt" if ist is None else ("gleich" if ist == soll else "anders")
    return aus


def sonnenuntergang_aus_ha(hass: HomeAssistant, tag: date) -> Optional[float]:
    """Der Sonnenuntergang eines Ortsdatums, wie HAs sun-Ausloeser ihn rechnet (get_astral_event_next nimmt dieselbe Funktion)."""
    from homeassistant.helpers.sun import get_astral_event_date  # erst hier: die Attrappe der Pruefungen hat es nicht

    zeit = get_astral_event_date(hass, "sunset", tag)
    return None if zeit is None else zeit.timestamp()


# ----------------------------------------------------------------------------------------------------------------------
# Der Schatten
# ----------------------------------------------------------------------------------------------------------------------
class GeraeteMeldungenSchatten:
    """Haelt den Zustand des Kerns, gibt ihm die Eingaenge und weckt sich zum naechsten Termin: die Grundlage von
    geraete_eigen.EigeneMeldungen (bis Stufe 2d, Schritt 8 verglich sie dazu mit HA, allein als Schatten)."""

    def __init__(self, hass: HomeAssistant, konfig_leser: Optional[Callable] = None,
                 sonnenuntergang: Optional[Callable[[HomeAssistant, date], Optional[float]]] = None,
                 blueprint_pruefer: Optional[Callable] = None, ausfuehrer: Any = None) -> None:
        self.hass = hass
        # Baustein 5 (05.12.2026): uebernommen ist dies geraete_eigen.EigeneMeldungen (eigener Status, eigene Projektion bei 6, die
        # Dienststelle); seit Stufe 2d, Schritt 8 gibt es nur noch sie, die Grundlage allein rechnet nur (fuer die Pruefungen).
        self.uebernommen = False
        self.status = STATUS
        self.speicherladen = SPEICHERLADEN
        self.ausfuehrer = ausfuehrer
        self._konfig_leser = konfig_leser or konfiguration_aus_ha
        self._blueprint_pruefer = blueprint_pruefer if blueprint_pruefer is not None else blueprints_pruefen
        self.blueprints: Dict[str, str] = {}
        self._sonnenuntergang = sonnenuntergang or sonnenuntergang_aus_ha
        self.konfig: Optional[M.Konfiguration] = None
        self.konfig_info: dict = {}
        self.konfig_gelesen_ts: Optional[float] = None
        self.z: Optional[M.Zustand] = None
        self.gestartet = False  # HA ist gestartet (oder lief schon): ab hier zaehlen die Eingaenge
        self.bereit = False  # die Konfiguration ist gelesen, der Kern rechnet
        self.start_art: Optional[str] = None
        self.gestartet_ts: Optional[float] = None
        self.neu_angehaengt: List[dict] = []
        self.fehler: Optional[str] = None
        self.fehler_zahl = 0
        self.zuhoerer: List[Callable[[], None]] = []
        # was der Kern rufen wuerde, und seine Laeufe (die Grundlage allein; EigeneMeldungen fuehrt aus und merkt sich hier nichts)
        self.aufrufe_kern: List[tuple] = []  # (zeit, automation, domain, dienst, inhalt)
        self.laeufe_kern: List[tuple] = []  # (zeit, automation, ausloeser)
        self._automationen: Dict[str, str] = {}  # entity_id -> fertig / sperr / anbieten / knopf
        self._merker: Dict[str, str] = {}  # Merker -> Automation
        self._dosen: Tuple[str, ...] = ()
        self._dose_von: Dict[str, str] = {}  # Stufe 4e: Schluessel eines Geraets der Einrichtung -> die Dose, die gelesen wird (_dose_zu)
        self._handy_nr: Dict[str, int] = {}
        self._spiegel: Dict[str, Any] = {}
        self._liest = False
        self._wartend: List[tuple] = []
        self._ab_dyn: Optional[Callable[[], None]] = None
        self._wecker_ab: Optional[Callable[[], None]] = None
        self._wecker_ts: Optional[float] = None
        self._sonne_tage: Dict[date, Optional[float]] = {}
        self._sichtbar: tuple = ()
        self._start_art = "start"
        self._haengt: Optional[float] = None

    # ------------------------------------------------------------------------------------------------------------------
    def anmelden(self) -> List[Callable[[], None]]:
        """Hoert auf FOXplugs' Status, die Projektion, FOXplugs' Ereignisse und die Knoepfe und das Neuladen der Automationen; Dosen,
        Merker und die Automationen selbst kommen mit der Konfiguration (bis Stufe 2d, Schritt 8 fuer den Vergleich dazu auf Ausloesungen,
        Dienstaufrufe und die volle Minute). EigeneMeldungen meldet sich selbst an."""
        self._start_art = "anhaengen" if _laeuft(self.hass) else "start"
        ab = [
            async_track_state_change_event(self.hass, [self.status, self.speicherladen], self._zustand_fest),
            self.hass.bus.async_listen("automation_reloaded", self._neu_geladen),
        ]
        ab += [self.hass.bus.async_listen(typ, self._bus) for typ in EREIGNISSE]
        ab.append(async_at_started(self.hass, self._bei_start))
        ab.append(self._aufraeumen)
        return ab

    def _aufraeumen(self) -> None:
        if self._ab_dyn is not None:
            self._ab_dyn()
        self._ab_dyn = None
        self._wecker_aus()

    def _wecker_aus(self) -> None:
        if self._wecker_ab is not None:
            self._wecker_ab()
        self._wecker_ab = None
        self._wecker_ts = None

    # ------------------------------------------------------------------------------------------------------------------
    @callback
    def _bei_start(self, _hass=None) -> None:
        """HA ist gestartet (oder lief schon, als FOXhome lud)."""
        self._start(self._start_art)

    def _start(self, art: str) -> None:
        t = time.time()
        for eid in (self.status, self.speicherladen):
            if eid:  # ohne anlage.py nennt keiner FOXcores Projektion (speicherladen None); HA warf dann bei jedem Start (17.12.2026)
                self._spiegel[eid] = self._zustand_lesen(eid)
        self.gestartet = True
        self.start_art = art
        self.gestartet_ts = t
        self._liest = True
        self.hass.async_create_task(self._konfig_laden(art, t, None))
        if self._blueprint_pruefer:
            self.hass.async_create_task(self._blueprints_lesen())

    async def _blueprints_lesen(self) -> None:
        try:
            self.blueprints = await self._blueprint_pruefer(self.hass)
        except Exception as err:  # noqa: BLE001 - nur eine Anzeige
            self.blueprints = {"fehler": type(err).__name__}
        self._melden()

    @callback
    def _neu_geladen(self, event) -> None:
        if self.gestartet:
            self._neu_anhaengen("Automationen neu geladen", _zeit(event))

    def _neu_anhaengen(self, grund: str, t: float) -> None:
        if self._liest:
            self._wartend.append(("neu", grund, t))
            return
        self._liest = True
        self.hass.async_create_task(self._konfig_laden("anhaengen", t, grund))

    async def _konfig_laden(self, art: str, t: float, grund: Optional[str]) -> None:
        """Konfiguration lesen; beim ersten Mal den Stand aus HA in den Kern, sonst erst die faelligen Termine mit der alten
        Konfiguration; dann start bzw. anhaengen zur Zeit t; danach laeuft, was inzwischen kam."""
        neu = None
        try:
            try:
                konfig, info = await self._konfig_leser(self.hass)
            except Exception as err:  # noqa: BLE001 - ein Lesefehler darf Home Assistant nicht stoeren
                konfig, info = None, {"warnungen": [f"Konfiguration nicht lesbar ({type(err).__name__})"]}
            self.konfig_info = info
            self.konfig_gelesen_ts = time.time()
            if konfig is None:
                self.fehler = "; ".join(info.get("warnungen") or ["keine Konfiguration"])
                self.bereit = False
            else:
                if self.z is not None and self.bereit:
                    self._bis(t)
                self._konfig_setzen(konfig)
                if self.z is None:
                    self.z = M.Zustand(merker=self._merker_aus_ha(), zuletzt=self._zuletzt_aus_ha(), bereit=False)
                self.bereit = True
                self.fehler = None
                if grund is not None:
                    self.neu_angehaengt = (self.neu_angehaengt + [{"zeit": iso(t), "grund": grund}])[-5:]
                self._schritt(M.Ereignis(art), t)
        finally:
            self._liest = False
            wartend, self._wartend = self._wartend, []
        for eintrag in wartend:
            if eintrag[0] == "neu":
                neu = eintrag
            elif self.bereit:
                self._verarbeiten(eintrag)
            elif eintrag[0] == "quelle":
                self._spiegel[eintrag[1]] = eintrag[2]
        if self.bereit:
            self._wecker()
        self._melden()
        if neu is not None:
            self._neu_anhaengen(neu[1], neu[2])

    def _konfig_setzen(self, konfig: M.Konfiguration) -> None:
        self.konfig = konfig
        aut = {f.automation: "fertig" for f in konfig.fertig}
        aut.update({s.automation: "sperr" for s in konfig.sperr})
        if konfig.sonne is not None:
            aut[konfig.sonne.anbieten] = "anbieten"
            aut[konfig.sonne.knopf] = "knopf"
        self._automationen = aut
        self._merker = {s.merker: s.automation for s in konfig.sperr}
        schluessel = [f.geraet for f in konfig.fertig] + [s.geraet for s in konfig.sperr]
        if konfig.sonne is not None:
            schluessel += [m.schluessel for m in konfig.sonne.maschinen]
        # Stufe 4e, dritter Teil (16.12.2026, Ablage je Geraet): die Einrichtung nennt jedes Geraet mit seinem Schluessel (bisher die
        # Dose, wie in HAs Automationen); beobachtet und gelesen wird die Dose, an der es heute haengt
        self._dose_von = {k: self._dose_zu(k) for k in dict.fromkeys(k for k in schluessel if k)}
        self._dosen = tuple(dict.fromkeys(self._dose_von.values()))
        handys = [h for f in konfig.fertig for h in f.handys] + [h for s in konfig.sperr for h in s.handys]
        if konfig.sonne is not None:
            handys += list(konfig.sonne.handys) + [p.handy for p in konfig.sonne.personen]
        self._handy_nr = {h: i + 1 for i, h in enumerate(dict.fromkeys(str(h) for h in handys))}
        if self._ab_dyn is not None:
            self._ab_dyn()
        # Die Automationen selbst (an/aus), alle Automationen der Konfiguration lesen: auch ausgeschaltete, damit das Anschalten zaehlt.
        beobachtet = set(self._dosen) | set(self._merker) | set(aut) | set(self.konfig_info.get("aus") or ())
        self._ab_dyn = async_track_state_change_event(self.hass, sorted(beobachtet), self._zustand_dyn)
        for eid in self._dosen:
            self._spiegel[eid] = self.hass.states.get(eid)

    def _dose_zu(self, schluessel: str) -> str:
        """Stufe 4e: die Dose zum Schluessel eines Geraets; hier der Schluessel selbst (in HAs Automationen ist er die Dose), uebernommen
        aus FOXdevs Liste (geraete_eigen.EigeneMeldungen)."""
        return schluessel

    def _zustand_lesen(self, eid: str) -> Any:
        """Ein Zustand aus HA (uebernommen liest geraete_eigen den eigenen Status im Prozess)."""
        return self.hass.states.get(eid)

    def _merker_aus_ha(self) -> Tuple[Tuple[str, str], ...]:
        aus = []
        for name in self._merker:
            z = self.hass.states.get(name)
            if z is not None and z.state not in NICHT_DA:
                aus.append((name, str(z.state)))
        return tuple(sorted(aus))

    def _zuletzt_aus_ha(self) -> Optional[float]:
        if self.konfig is None or self.konfig.sonne is None:
            return None
        z = self.hass.states.get(self.konfig.sonne.anbieten)
        return None if z is None else _ts(z.attributes.get("last_triggered"))

    # ------------------------------------------------------------------------------------------------------------------
    @callback
    def _zustand_fest(self, event) -> None:
        eid = event.data.get("entity_id")
        neu = event.data.get("new_state")
        if not self.gestartet:
            self._spiegel[eid] = neu
            return
        self._eingang(("quelle", eid, neu, _zeit(event)))

    @callback
    def _zustand_dyn(self, event) -> None:
        if not self.gestartet:
            return
        eid = event.data.get("entity_id")
        alt, neu = event.data.get("old_state"), event.data.get("new_state")
        t = _zeit(event)
        if eid in self._automationen or eid in (self.konfig_info.get("aus") or ()):
            if alt is not None and neu is not None and alt.state != neu.state:
                self._neu_anhaengen(f"{eid} {'an' if neu is not None and neu.state == 'on' else 'aus'}", t)
            return
        if eid in self._merker:
            if neu is None or neu.state in NICHT_DA:
                return
            self._eingang(("merker", eid, str(neu.state), t))
            return
        if eid in self._dosen:
            self._eingang(("quelle", eid, neu, t))

    @callback
    def _bus(self, event) -> None:
        if not self.gestartet:
            return
        daten = event.data
        benutzer = getattr(getattr(event, "context", None), "user_id", None)
        self._eingang(("bus", event.event_type, dict(daten) if isinstance(daten, dict) else daten, benutzer, _zeit(event)))

    def _eingang(self, eintrag: tuple) -> None:
        if self._liest:
            self._wartend.append(eintrag)
            return
        if not self.bereit:
            if eintrag[0] == "quelle":
                self._spiegel[eintrag[1]] = eintrag[2]
            return
        self._verarbeiten(eintrag)
        self._wecker()
        self._melden()

    def _verarbeiten(self, eintrag: tuple) -> None:
        art, t = eintrag[0], eintrag[-1]
        self._bis(t)
        if art == "quelle":
            self._spiegel[eintrag[1]] = eintrag[2]
            if eintrag[1] == self.status:
                self._schritt(M.Ereignis("wechsel"), t)
        elif art == "bus":
            self._schritt(M.Ereignis("ereignis", typ=eintrag[1], daten=eintrag[2], benutzer=eintrag[3]), t)
        elif art == "merker":
            self._schritt(M.Ereignis("helfer", quelle=eintrag[1], wert=eintrag[2]), t)
        elif art == "zuletzt":
            self._schritt(M.Ereignis("zuletzt", wert=eintrag[1]), t)

    @callback
    def _termin(self, jetzt) -> None:
        """Der Wecker: bis zum Termin rechnen, auf den er gestellt war. HA weckt zur Zeit auf die Mikrosekunde gerundet, der Termin des
        Kerns liegt eine Spur danach (SPAET); mit time.time() allein bliebe er liegen, und der Wecker stellte sich im Kreis neu."""
        termin = self._wecker_ts
        self._wecker_ab = None
        self._wecker_ts = None
        if not self.bereit or self._liest:
            return
        self._bis(max(time.time(), termin if termin is not None else 0.0))
        self._wecker()
        self._melden()

    # ------------------------------------------------------------------------------------------------------------------
    def _sonne(self, t: float) -> Tuple[float, ...]:
        """Sonnenuntergaenge vom Ortsdatum gestern bis uebermorgen (der sun-Ausloeser sucht ab gestern)."""
        heute = ortszeit(t).date()
        aus = []
        for d in range(-1, 3):
            tag = heute + timedelta(days=d)
            if tag not in self._sonne_tage:
                try:
                    self._sonne_tage[tag] = self._sonnenuntergang(self.hass, tag)
                except Exception:  # noqa: BLE001 - ohne Sonnenuntergang bleibt nur 20:00
                    self._sonne_tage[tag] = None
                if len(self._sonne_tage) > 16:
                    self._sonne_tage = {k: v for k, v in self._sonne_tage.items() if abs((k - heute).days) <= 3}
            if self._sonne_tage.get(tag) is not None:
                aus.append(self._sonne_tage[tag])
        return tuple(aus)

    def quellen(self, t: float) -> M.Quellen:
        st = self._spiegel.get(self.status)
        geraete = None if st is None else st.attributes.get("devices")
        dosen = {k: s.state for k, eid in self._dose_von.items() if (s := self._spiegel.get(eid)) is not None}
        sp = self._spiegel.get(self.speicherladen)
        return M.Quellen(jetzt=t, konfig=self.konfig, geraete=geraete, dosen=dosen,
                         speicherladen=None if sp is None else dict(sp.attributes), sonnenuntergaenge=self._sonne(t))

    def _bis(self, t: float) -> None:
        """Faellige Termine des Kerns bis t, jeder mit seiner eigenen Zeit, mit dem Stand vor dem naechsten Eingang."""
        for _ in range(10000):
            nt = M.naechster_termin(self.z) if self.z is not None else None
            if nt is None or nt > t:
                return
            vorher = self.z
            self._schritt(M.Ereignis("zeit"), nt)
            if self.z is vorher:
                self._haengt = nt  # ein Termin ohne Wirkung (sollte es nicht geben): nicht im Kreis wecken
                return

    def _schritt(self, ereignis: M.Ereignis, t: float) -> None:
        if self.z is None or self.konfig is None:
            return
        try:
            r = M.schritt(self.z, self.quellen(t), ereignis)
        except Exception as err:  # noqa: BLE001 - ein Rechenfehler darf Home Assistant nicht stoeren
            self.fehler = f"{type(err).__name__}: {err}"
            self.fehler_zahl += 1
            _LOGGER.warning("FOXhome Meldungen der Geraete (Grundlage): %s bei %s", self.fehler, ereignis.art)
            return
        self.z = r.zustand
        for a in r.aufrufe:
            self.aufrufe_kern.append((a.zeit, a.automation, a.domain, a.dienst, a.inhalt))
        for lauf in r.laeufe:
            self.laeufe_kern.append((lauf.zeit, lauf.automation, lauf.ausloeser))
        del self.aufrufe_kern[:-MERKEN_MAX]
        del self.laeufe_kern[:-MERKEN_MAX]

    def _wecker(self) -> None:
        termin = M.naechster_termin(self.z) if self.z is not None else None
        if termin is not None and self._haengt is not None and termin <= self._haengt:
            termin = max(termin, time.time()) + 60.0
        else:
            self._haengt = None
        if termin == self._wecker_ts:
            return
        self._wecker_aus()
        if termin is not None:
            self._wecker_ab = async_track_point_in_utc_time(self.hass, self._termin, datetime.fromtimestamp(termin, tz=timezone.utc))
            self._wecker_ts = termin

    # ------------------------------------------------------------------------------------------------------------------
    def _label(self, domain: str, dienst: str) -> str:
        """Der Dienst fuer die Anzeige, ein Handy nur als Nummer (EigeneMeldungen, letzte_eigen)."""
        if domain == "notify":
            nr = self._handy_nr.get(f"notify.{dienst}")
            return f"notify: Handy {nr}" if nr else "notify: anderes Ziel"
        return f"{domain}.{dienst}"

    def sichtbar(self) -> tuple:
        return (self.bereit, self.fehler, self.fehler_zahl, len(self.neu_angehaengt), self.konfig_gelesen_ts,
                tuple(sorted(self.blueprints.items())))

    def _melden(self) -> None:
        jetzt = self.sichtbar()
        if jetzt == self._sichtbar:
            return
        self._sichtbar = jetzt
        for melden in list(self.zuhoerer):
            melden()
