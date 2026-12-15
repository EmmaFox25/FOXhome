"""Die Geraete von FOXhome in HA (Stufe 1 der Gliederung, 09.12.2026; Plan docs/gliederung_plan_2026-12-08.md, Abschnitt 3).

Jedes Geraet ist ein Teil des Hauses, so wie die Karte es zeigt:
- FOXhome, die Zentrale: das Lesesystem (als Diagnose; bis Stufe 2c auch die 11 Schatten aus der Uebernahmezeit, `schatten_vergessen`);
- FOXsun: Sonne, Haus, Netz, Speicher, Prognose, PV-Plan und PV-Rechnung;
- FOXcar: das Auto (Ladestand, Ladeziel, "reicht noch", Nachladen, Fahrt, Vorklima, Strom fuer Laden, Klima und Nebenverbrauch);
- FOXcar Box: die Wallbox und das Laden (Zustand, Laden, Not-Aus, Leistung, Phasen, Ladeart, Ladeplan, Restzeit, Beenden);
- FOXdev: alle Haushaltsgeraete zusammen (Status, Hauptschalter, Suchfenster);
- je Haushaltsgeraet "FOXdev <Name>" mit seiner Zyklusdauer.

Alle sind Dienst-Geraete (DeviceEntryType.SERVICE), Hersteller FOXhome, Version die der Integration, ohne Raum: Die Haus-Seite der Karte
sucht ueber Geraete und Raeume, dort soll FOXhome nicht erscheinen (geprueft am 09.12.2026: die Karte liest Geraete nur fuer Raeume,
Schloesser, Saugroboter, Drucker, Hausschalter mit Label und das Auto ueber zwei Kennungen; nichts davon traegt eine FOXhome-Entitaet).
Die Teile haengen ueber via_device_id an der Zentrale. HA 2026.10 hat via_device abgekuendigt (bis 2027.8, Ersatz via_device_id, die
Geraete-ID); Kind-Geraete (ChildDeviceInfo) stellen den Namen des Elterngeraets vor jeden Namen und kommen darum nicht in Frage. Deshalb
legt die Einrichtung die Zentrale zuerst selbst an (`zentrale_anlegen`) und merkt sich ihre Geraete-ID. Eine via_device_id, die HA
nicht kennt, laesst HA das Geraet ablehnen und die Entitaet gar nicht anlegen (DeviceInfoError, Quelltext 2026.10); darum haengt ein Teil
nur an der Zentrale, solange es sie im Geraeteregister gibt, sonst steht es ohne (`_zentrale`).

Die Entitaeten tragen einen Namen ohne Geraet (has_entity_name), HA zeigt "Geraet Name": "FOXsun Sonnenleistung" bleibt
"FOXsun Sonnenleistung", die Bedienung der Box heisst "FOXcar Box Laden", ihr Zustand "FOXcar Box". Die entity_id legt FOXhome selbst
fest, in jedem Haushalt gleich (`einordnen`; HA nimmt sie als suggested_object_id, ohne Geraet oder Raum davor). Beim Betreiber stehen alle
55 ohnehin in der Registry: HA aendert eine bestehende entity_id nur, wenn jemand sie ausdruecklich umbenennt (Quelltext 2026.10:
async_get_or_create aktualisiert Geraet, Name und Klasse, die entity_id nur mit new_entity_id).

Die Kennung eines Geraets ist fest und nie aus etwas abgeleitet, das sich aendern kann: die Eintrags-ID und der Teil. Bei einem
Haushaltsgeraet diente bis Stufe 4c die entity_id seiner Dose als Kennung, wie fuer seine Ablage; seit 4c ist es der Untereintrag
seines Teils (haushaltsgeraet_teil; ohne Untereintrag, etwa vor der Migration, wie bisher die Dose).

Seit Stufe 4c (11.12.2026) gehoeren FOXcar, FOXcar Box und die Haushaltsgeraete je einem Untereintrag des Eintrags (migration.py). Jede
Entitaet merkt sich ihren Teil (einordnen); `hinzufuegen` legt sie im Untereintrag des Teils an (`untereintrag`), sonst haengte HA
sie bei jedem Start zurueck.

DeviceInfo ist bis HA 2026.11 ein TypedDict (ein dict), ab 2026.12 eine Datenklasse. Dort meldet HA jeden Zugriff wie auf ein dict
(einen Schluessel setzen oder lesen, `in`, `get`, `keys`, Entpacken mit **) im Log als abgekuendigt, bis 2027.12 (gesehen beim
Einspielen am 09.12.2026: teile.py setzte via_device_id per Schluessel und entpackte die Angaben der Zentrale). Darum baut FOXhome die
Angaben als einfaches dict (`_angaben`) und macht daraus in einem Zug die DeviceInfo (`info`); das Geraeteregister bekommt das dict
selbst (`zentrale_anlegen`). FOXhome liest eine DeviceInfo nie.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple

from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import DOMAIN, VERSION
from .kern import einrichtung as E

ZENTRALE = "zentrale"
FOXSUN = "foxsun"
FOXCAR = "foxcar"
FOXCAR_BOX = "foxcar_box"
FOXDEV = "foxdev"
HAUSHALTSGERAET = "foxdev_"  # davor: der Teil eines Haushaltsgeraets ist "foxdev_" und die Kennung seiner Dose

HERSTELLER = "FOXhome"
NAMEN = {ZENTRALE: "FOXhome", FOXSUN: "FOXsun", FOXCAR: "FOXcar", FOXCAR_BOX: "FOXcar Box", FOXDEV: "FOXdev"}
MODELLE = {ZENTRALE: "Zentrale", FOXSUN: "Sonne, Haus, Netz und Speicher", FOXCAR: "Auto", FOXCAR_BOX: "Wallbox",
           FOXDEV: "Haushaltsgeräte"}
MODELL_HAUSHALTSGERAET = "Haushaltsgerät"

_ZENTRALEN: Dict[str, Tuple[str, Any]] = {}  # Eintrags-ID -> (Geraete-ID der Zentrale, HAs Geraeteregister), von zentrale_anlegen
_GERAETE: Dict[str, Dict[str, str]] = {}  # Stufe 4c: Eintrags-ID -> {Dose: ID des Untereintrags ihres Geraets}, von geraete_merken
_ART = {FOXCAR: E.AUTO, FOXCAR_BOX: E.WALLBOX}  # Stufe 4c: die Geraete, die je einem Teil gehoeren, und seine Art
TEIL_ATTRIBUT = "_foxhome_teil"  # Stufe 4c: an jeder Entitaet ihr Teil (einordnen), fuer hinzufuegen
# Stufe 5b (12.12.2026): Eintrags-ID -> {unique_id: feste entity_id}, von hinzufuegen, fuer die Teileliste der Karte (teileliste.py)
_FEST: Dict[str, Dict[str, str]] = {}


def kennung(entry_id: str, teil: str) -> tuple:
    """Die feste Kennung eines Geraets in HAs Geraeteregister."""
    return (DOMAIN, f"{entry_id}_{teil}")


def haushaltsgeraet(device_key: Any) -> str:
    """Der Teil eines Haushaltsgeraets: "foxdev_" und die Kennung seiner Dose, so geschrieben wie in der unique_id seiner Zyklusdauer
    (FOXcores slug: Kleinbuchstaben, Ziffern, sonst "_")."""
    slug = re.sub(r"[^a-z0-9]+", "_", str(device_key or "").strip().lower()).strip("_") or "unknown"
    return HAUSHALTSGERAET + slug


def _zentrale(entry_id: str) -> Optional[str]:
    """Die Geraete-ID der Zentrale fuer via_device_id, wenn es das Geraet im Register noch gibt; sonst None (dann ohne via_device_id,
    die Entitaet entsteht trotzdem)."""
    gemerkt = _ZENTRALEN.get(entry_id)
    if gemerkt is None:
        return None
    geraet_id, register = gemerkt
    try:
        return geraet_id if register.async_get(geraet_id) is not None else None
    except Exception:  # noqa: BLE001 - die Einrichtung einer Entitaet scheitert nie an der Verbindung zur Zentrale
        return None


def _angaben(entry_id: str, teil: str, name: Optional[str] = None) -> Dict[str, Any]:
    """Die Angaben zum Geraet eines Teils als einfaches dict, mit den Schluesseln von DeviceInfo und async_get_or_create. Ohne Raum (kein
    suggested_area). Die Teile haengen an der Zentrale, sobald die Einrichtung sie angelegt hat; vorher (etwa in einer Pruefung ohne
    Einrichtung) und ohne das Geraet der Zentrale im Register ohne via_device_id."""
    angaben: Dict[str, Any] = {
        "identifiers": {kennung(entry_id, teil)},
        "name": name or NAMEN.get(teil) or teil,
        "manufacturer": HERSTELLER,
        "model": MODELLE.get(teil, MODELL_HAUSHALTSGERAET),
        "sw_version": VERSION,
        "entry_type": DeviceEntryType.SERVICE,
    }
    zentrale = _zentrale(entry_id) if teil != ZENTRALE else None
    if zentrale is not None:
        angaben["via_device_id"] = zentrale
    return angaben


def info(entry_id: str, teil: str, name: Optional[str] = None) -> DeviceInfo:
    """Die Angaben zum Geraet eines Teils, wie HA sie in device_info erwartet: in einem Zug gebaut, danach nie gesetzt oder gelesen (HA
    2026.12, Kopf der Datei)."""
    return DeviceInfo(**_angaben(entry_id, teil, name))


def geraete_merken(entry: Any) -> None:
    """Stufe 4c: merkt sich zu jeder Dose den Untereintrag ihres Geraets (bei der Einrichtung vor den Plattformen)."""
    _GERAETE[entry.entry_id] = {str(u.data.get(E.GERAET_DOSE)): sid for sid, u in (getattr(entry, "subentries", None) or {}).items()
                                if u.subentry_type == E.GERAET and u.data.get(E.GERAET_DOSE)}


def haushaltsgeraet_teil(entry_id: str, device_key: Any) -> str:
    """Der Teil eines Haushaltsgeraets: seit 4c mit Untereintrag "foxdev_" und dessen ID (die Kennung ohne die Dose), sonst wie bisher
    "foxdev_" und die Dose (haushaltsgeraet)."""
    sid = _GERAETE.get(entry_id, {}).get(str(device_key))
    return HAUSHALTSGERAET + sid if sid else haushaltsgeraet(device_key)


def haushaltsgeraet_info(entry_id: str, device_key: Any, name: Any) -> DeviceInfo:
    """Das Geraet "FOXdev <Name>" eines Haushaltsgeraets; ohne Namen steht die Kennung seiner Dose da."""
    anzeige = str(name or "").strip() or str(device_key or "").split(".", 1)[-1]
    return info(entry_id, haushaltsgeraet_teil(entry_id, device_key), f"{NAMEN[FOXDEV]} {anzeige}")


def haushaltsgeraet_einordnen(entitaet: Any, entry_id: str, device_key: Any, name: Any) -> None:
    """Setzt an einer Entitaet eines Haushaltsgeraets ihr Geraet und ihren Teil (die entity_id setzt sie selbst)."""
    entitaet._attr_device_info = haushaltsgeraet_info(entry_id, device_key, name)
    setattr(entitaet, TEIL_ATTRIBUT, haushaltsgeraet_teil(entry_id, device_key))


def haushaltsgeraet_schluessel(entry_id: str, kennungen: Any, schluessel: Any) -> Optional[str]:
    """Stufe 3d: die Kennung der Dose (device_key) zum Geraet "FOXdev <Name>" mit diesen Kennungen aus HAs Geraeteregister
    (identifiers); schluessel sind die Kennungen der Dosen in der Geraeteliste. None, wenn die Kennungen kein Haushaltsgeraet dieses
    Eintrags nennen (etwa FOXdev selbst, FOXcar oder ein Geraet einer anderen Integration)."""
    vorhanden = set(kennungen or ())
    for k in schluessel:
        if kennung(entry_id, haushaltsgeraet(k)) in vorhanden or kennung(entry_id, haushaltsgeraet_teil(entry_id, k)) in vorhanden:
            return str(k)
    return None


def einordnen(entitaet: Any, entry_id: str, teil: str, entity_id: str, name: Optional[str] = None) -> None:
    """Setzt an einer Entitaet die feste entity_id (in jedem Haushalt gleich), ihr Geraet und ihren Teil (Stufe 4c)."""
    entitaet.entity_id = entity_id
    entitaet._attr_device_info = info(entry_id, teil, name)
    setattr(entitaet, TEIL_ATTRIBUT, teil)


def untereintrag(entry: Any, teil: Any) -> Optional[str]:
    """Stufe 4c: die ID des Untereintrags, dem das Geraet eines Teils gehoert (FOXcar: das Auto, FOXcar Box: die Wallbox, ein
    Haushaltsgeraet: sein Geraet), sonst None (der Haupteintrag)."""
    unter = getattr(entry, "subentries", None) or {}
    if not isinstance(teil, str):
        return None
    if teil in _ART:
        return next((sid for sid, u in unter.items() if u.subentry_type == _ART[teil]), None)
    if teil.startswith(HAUSHALTSGERAET):
        sid = teil[len(HAUSHALTSGERAET):]
        return sid if sid in unter and unter[sid].subentry_type == E.GERAET else None
    return None


def hinzufuegen(entry: Any, async_add_entities: Any, entitaeten: Any) -> None:
    """Stufe 4c: legt die Entitaeten an, jede im Untereintrag ihres Teils (sonst haengte HA sie bei jedem Start zurueck); die des
    Haupteintrags in einem Aufruf ohne Untereintrag, wie bis 4c alle. Seit Stufe 5b merkt es sich je Entitaet die feste entity_id zur
    unique_id (feste_ids)."""
    gruppen: Dict[Optional[str], list] = {}
    fest = _FEST.setdefault(entry.entry_id, {})
    for e in entitaeten:
        gruppen.setdefault(untereintrag(entry, getattr(e, TEIL_ATTRIBUT, None)), []).append(e)
        # Stufe 5b: vor dem Anlegen traegt die Entitaet noch die feste entity_id aus einordnen; HA setzt danach die aus der Registry
        uid = getattr(e, "_attr_unique_id", None)
        if isinstance(uid, str) and isinstance(getattr(e, "entity_id", None), str):
            fest[uid] = e.entity_id
    for sid, gruppe in gruppen.items():
        if sid is None:
            async_add_entities(gruppe)
        else:
            async_add_entities(gruppe, config_subentry_id=sid)


def zentrale_anlegen(hass: Any, entry: Any) -> str:
    """Legt das Geraet der Zentrale an (oder findet es wieder) und merkt sich seine ID; vor dem Weiterleiten an die Plattformen, damit
    jede Entitaet ihr Geraet gleich an der Zentrale anlegt."""
    from homeassistant.helpers import device_registry as dr

    register = dr.async_get(hass)
    geraet = register.async_get_or_create(config_entry_id=entry.entry_id, **_angaben(entry.entry_id, ZENTRALE))
    _ZENTRALEN[entry.entry_id] = (geraet.id, register)
    return geraet.id


def zentrale_vergessen(entry_id: str) -> None:
    """Beim Entladen: die gemerkte ID weg (das Geraet bleibt in HA, solange es den Eintrag gibt), seit 4c auch die der Geraete."""
    _ZENTRALEN.pop(entry_id, None)
    _GERAETE.pop(entry_id, None)
    _FEST.pop(entry_id, None)


def feste_ids(entry_id: str) -> Dict[str, str]:
    """Stufe 5b: je unique_id die feste entity_id der Entitaet (wie einordnen sie setzt), seit dem Anlegen in diesem Lauf."""
    return dict(_FEST.get(entry_id) or {})


# Stufe 2c der Gliederung (09.12.2026): Die 11 Schatten-Sensoren aus der Uebernahmezeit legt FOXhome nicht mehr an. Ihre Eintraege in der
# Entitaets-Registry (unique_id "<Eintrags-ID>_<name>_schatten") nimmt die Einrichtung heraus; sonst zeigte HA sie nach dem Neustart als
# "nicht verfuegbar" (HA schreibt beim Start fuer jeden Eintrag ohne Entitaet einen Rest mit restored, Quelltext 2026.10). Nur Eintraege
# dieser Integration und dieses Eintrags; einen, den es nicht mehr gibt, uebergeht HA (async_remove).
SCHATTEN_WEG = ("ladestand", "meldungen", "laden", "box", "fahrtenbuch", "pv", "geraete", "geraete_meldungen", "verlauf", "prognose",
                "haus_speicher")


def schatten_vergessen(hass: Any, entry_id: str) -> list:
    """Nimmt die Eintraege der 11 Schatten-Sensoren aus der Entitaets-Registry; gibt die entity_ids zurueck, die es noch gab."""
    register = er.async_get(hass)
    weg = []
    for name in SCHATTEN_WEG:
        entity_id = register.async_get_entity_id("sensor", DOMAIN, f"{entry_id}_{name}_schatten")
        if entity_id is not None:
            register.async_remove(entity_id)
            weg.append(entity_id)
    return weg
