"""Pruefungen fuer Stufe 1 der Gliederung (custom_components/foxhome/teile.py, Plan docs/gliederung_plan_2026-12-08.md, Abschnitt 3),
angelegt am 09.12.2026: die Geraete von FOXhome, Namen ohne Geraet, Klassen der Entitaeten, feste entity_ids; an der HA-Attrappe, ohne
HA (HA selbst prueft werkzeuge/teile_ha.py an einer Kopie der echten Registry).

Bezug ist die Registry der Anlage vom 09.12.2026 gegen 01:30 (nur gelesen; die Eintrags-ID ersetzt durch E1): alle 55 Entitaeten von
FOXhome mit entity_id, unique_id und dem Namen, den HA zeigt (VORHER). Die Plattformen von FOXhome legen mit allen Uebernahmen und den vier
Haushaltsgeraeten der Anlage ihre Entitaeten an; verglichen wird Entitaet fuer Entitaet:
  A  dieselben entity_ids (seit Stufe 2c die 55 ohne die 11 Schatten, also 44), jede selbst gesetzt, mit derselben unique_id;
  B  derselbe Name in HA ("Geraet Name" wie HAs legacy friendly name) fuer alle ausser den neun der Box, die "FOXcar Box ..." heissen,
     ihr Zustand "FOXcar Box"; jede Entitaet hat einen Namen ohne Geraet (has_entity_name);
  C  die Geraete: fuenf feste und je Haushaltsgeraet eins, Dienst-Geraete von FOXhome mit der Version aus manifest.json, ohne Raum, jedes
     ausser der Zentrale haengt an ihr (via_device_id); welche Entitaet an welchem Geraet steht;
  D  die Klassen: das Lesesystem Diagnose (bis Stufe 2c auch die Schatten), Suchfenster und Zyklusdauer Konfiguration, sonst keine;
  E  die Uebersetzungen ohne "FOXdev" (HA stellt das Geraet davor), deutsch und englisch fuer dieselben Schluessel;
  F  die Kennung eines Haushaltsgeraets wie in der unique_id seiner Zyklusdauer; die Zentrale einmal je Eintrag, beim Entladen vergessen;
  G  HA 2026.12 (DeviceInfo als Datenklasse, seit 09.12.2026): kein Zugriff wie auf ein dict, den HA dort als abgekuendigt meldet;
  H  Stufe 2c (09.12.2026): die 11 Schatten der Uebernahmezeit legt FOXhome nicht mehr an (darum 44 der 55) und nimmt ihre Eintraege
     aus der Registry, nur die eigenen.

    /opt/homebrew/bin/python3.14 -I -B tests/test_teile.py
"""
from __future__ import annotations

import asyncio
import importlib
import json
import os
import sys
import tempfile
import types

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

teile = importlib.import_module("custom_components.foxhome.teile")
const = importlib.import_module("custom_components.foxhome.const")
GE = importlib.import_module("custom_components.foxhome.geraete_eigen")
# seit Stufe 5c2a (12.12.2026) dazu device_tracker (der Parkplatz des Autos)
PLATTFORMEN = {p: importlib.import_module(f"custom_components.foxhome.{p}")
               for p in ("sensor", "switch", "number", "select", "button", "device_tracker")}
ORDNER_INT = os.path.join(_pfad.WURZEL, "custom_components", "foxhome")

ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:1500])


from _teile_welt import BOX, HAUSHALTSGERAETE, VORHER, fahrtenbuch_neu, welt  # noqa: E402

# Seit Stufe 5c2a (12.12.2026): km-Stand und Parkplatz am Geraet FOXcar, nicht in der Registry vom 09.12.; dazu, also 46 statt 44
NEU = fahrtenbuch_neu(_pfad.WURZEL)
ANZAHL = 44 + len(NEU)


def anlegen(entry_id="E1", mit_zentrale=True, register=None):
    """Die Entitaeten aller fuenf Plattformen, wie HA sie bekommt; vorher die Zentrale wie in async_setup_entry. `register`: die
    Entitaets-Registry vorher {(domain, plattform, unique_id): entity_id} (seit Stufe 2c)."""
    hass = A.Hass(tempfile.mkdtemp(prefix="teile_"))
    if register is not None:
        hass.register = dict(register)
    eintrag = A.Eintrag(entry_id=entry_id)
    eintrag.runtime_data = welt()
    if mit_zentrale:
        teile.zentrale_anlegen(hass, eintrag)
    entitaeten = []
    for name, modul in PLATTFORMEN.items():
        vorher = len(entitaeten)
        asyncio.run(modul.async_setup_entry(hass, eintrag, entitaeten.extend))
        for e in entitaeten[vorher:]:
            e.plattform_attrappe = name
    return hass, eintrag, entitaeten


UEBERSETZUNG = {s: json.load(open(os.path.join(ORDNER_INT, "translations", f"{s}.json"), encoding="utf-8")) for s in ("de", "en")}


def eigener_name(e, sprache="de"):
    """Der Name ohne Geraet: _attr_name, sonst die Uebersetzung (wie HA mit translation_key und Platzhaltern)."""
    if hasattr(e, "_attr_name"):
        return e._attr_name
    text = UEBERSETZUNG[sprache]["entity"][e.plattform_attrappe][e._attr_translation_key]["name"]
    return text.format(**(getattr(e, "_attr_translation_placeholders", None) or {}))


def name_in_ha(e, sprache="de"):
    """Wie HAs legacy friendly name (helpers/entity_registry.py, 2026.10): mit Namen ohne Geraet "Geraet Name", ohne Namen das Geraet."""
    eigen = eigener_name(e, sprache)
    if not e._attr_has_entity_name:
        return eigen
    geraet = e._attr_device_info["name"]
    return f"{geraet} {eigen}" if eigen else geraet


hass, eintrag, alle = anlegen()
nach_id = {e.entity_id: e for e in alle}
vorher = {eid: (uid, name) for eid, uid, name in VORHER}
schatten = {eid for eid, uid, _ in VORHER if uid.endswith("_schatten")}  # die 11 Schatten, seit Stufe 2c nicht mehr angelegt
soll = (set(vorher) - schatten) | set(NEU)

# ---------------------------------------------------------------------------------------------------------------------- A
check("T01 dieselben entity_ids wie in der Registry der Anlage ausser den 11 Schatten (seit Stufe 2c), 44, seit Stufe 5c2a dazu km-Stand "
      "und Parkplatz (46), jede einmal und von der Entitaet selbst gesetzt",
      len(schatten) == 11 and len(NEU) == 2 and len(alle) == ANZAHL == len(nach_id) and set(nach_id) == soll and all(e.entity_id for e in alle),
      sorted(set(nach_id) ^ soll))
check("T02 jede mit derselben unique_id (Eintrags-ID und fester Schluessel), seit Stufe 5c2a km-Stand und Parkplatz mit ihrem",
      all(e._attr_unique_id == f"E1_{vorher[eid][0]}" for eid, e in nach_id.items() if eid in vorher)
      and all(nach_id[eid]._attr_unique_id == f"E1_{n['uid']}" for eid, n in NEU.items()),
      [(eid, e._attr_unique_id) for eid, e in nach_id.items() if eid in vorher and e._attr_unique_id != f"E1_{vorher[eid][0]}"])
check("T03 jede entity_id beginnt mit ihrer Plattform",
      all(eid.split(".", 1)[0] == e.plattform_attrappe for eid, e in nach_id.items()),
      [(eid, e.plattform_attrappe) for eid, e in nach_id.items() if eid.split(".", 1)[0] != e.plattform_attrappe])

# ---------------------------------------------------------------------------------------------------------------------- B
check("T04 jede Entitaet hat einen Namen ohne Geraet (has_entity_name), keiner beginnt mit FOXhome, FOXsun, FOXcar oder FOXdev",
      all(e._attr_has_entity_name is True for e in alle)
      and not [eid for eid, e in nach_id.items() if str(eigener_name(e) or "").startswith(("FOXhome", "FOXsun", "FOXcar", "FOXdev"))],
      [eid for eid, e in nach_id.items() if e._attr_has_entity_name is not True or str(eigener_name(e) or "").startswith("FOX")])
gleich = {eid: (name_in_ha(e), vorher[eid][1]) for eid, e in nach_id.items() if eid in vorher and eid not in BOX}
check("T05 derselbe Name in HA wie vorher fuer die 35 ausserhalb der Box (46 bis Stufe 2c, mit den 11 Schatten)",
      len(gleich) == 35 and all(neu == alt for neu, alt in gleich.values()), {k: v for k, v in gleich.items() if v[0] != v[1]})
box_namen = {eid: name_in_ha(nach_id[eid]) for eid in BOX if eid in nach_id}
box_soll = {eid: "FOXcar Box" + vorher[eid][1][len("FOXcar"):] if eid != "sensor.foxcar_box" else "FOXcar Box" for eid in BOX}
check("T05b seit Stufe 5c2a: 'FOXcar km-Stand' und 'FOXcar Parkplatz' (am Geraet FOXcar, Name ohne Geraet)",
      {eid: name_in_ha(nach_id[eid]) for eid in NEU} == {eid: n["name"] for eid, n in NEU.items()},
      {eid: name_in_ha(nach_id[eid]) for eid in NEU})
check("T06 die neun der Box heissen in HA 'FOXcar Box ...' (Laden, Not-Aus, Ladeleistung, Phasenwahl, Ladeart, Ladeplan Start, Restladezeit, "
      "Ladung beenden), ihr Zustand 'FOXcar Box' (ohne eigenen Namen)",
      box_namen == box_soll and nach_id["sensor.foxcar_box"]._attr_name is None
      and box_soll["switch.foxcar_laden"] == "FOXcar Box Laden", {k: (box_namen.get(k), v) for k, v in box_soll.items() if box_namen.get(k) != v})

# ---------------------------------------------------------------------------------------------------------------------- C
manifest = json.load(open(os.path.join(ORDNER_INT, "manifest.json"), encoding="utf-8"))
geraete = {}
for e in alle:
    info = e._attr_device_info
    (kennung,) = info["identifiers"]
    geraete.setdefault(kennung, []).append(e.entity_id)
zentrale_id = (teile._ZENTRALEN.get("E1") or (None, None))[0]
fest = {("foxhome", f"E1_{t}") for t in ("zentrale", "foxsun", "foxcar", "foxcar_box", "foxdev")}
haushalt = {("foxhome", "E1_foxdev_" + GE._slug(k)) for k, _ in HAUSHALTSGERAETE}
check("T07 fuenf feste Geraete und je Haushaltsgeraet eins (9), jede Entitaet an genau einem",
      set(geraete) == fest | haushalt and len(geraete) == 9 and sum(len(v) for v in geraete.values()) == ANZAHL, sorted(geraete))
soll_je_geraet = {"zentrale": 1, "foxsun": 17, "foxcar": 10 + len(NEU), "foxcar_box": 9, "foxdev": 3}
ist_je_geraet = {k[1][3:]: len(v) for k, v in geraete.items() if k in fest}
check("T08 Zentrale 1 (das Lesesystem; bis Stufe 2c 12 mit den Schatten), FOXsun 17, FOXcar 10 (seit Stufe 5c2a 12: km-Stand und "
      "Parkplatz), FOXcar Box 9 (genau BOX), FOXdev 3, je Haushaltsgeraet seine Zyklusdauer",
      ist_je_geraet == soll_je_geraet and set(geraete[("foxhome", "E1_foxcar_box")]) == BOX
      and set(NEU) <= set(geraete[("foxhome", "E1_foxcar")])
      and all(len(geraete[k]) == 1 and geraete[k][0].endswith("_zyklusdauer") for k in haushalt)
      and all(eid.startswith("sensor.foxhome_") for eid in geraete[("foxhome", "E1_zentrale")])
      and all(eid.startswith("sensor.foxsun_") for eid in geraete[("foxhome", "E1_foxsun")]),
      (ist_je_geraet, sorted(geraete.get(("foxhome", "E1_foxcar_box"), []))))
angaben = {tuple(sorted(e._attr_device_info["identifiers"]))[0]: e._attr_device_info for e in alle}
namen = {k[1][3:]: v["name"] for k, v in angaben.items()}
check("T09 die Namen der Geraete: FOXhome, FOXsun, FOXcar, FOXcar Box, FOXdev und 'FOXdev <Name>' je Haushaltsgeraet",
      {k: namen[k] for k in soll_je_geraet} == {"zentrale": "FOXhome", "foxsun": "FOXsun", "foxcar": "FOXcar", "foxcar_box": "FOXcar Box",
                                                "foxdev": "FOXdev"}
      and sorted(v for k, v in namen.items() if k not in soll_je_geraet) == sorted("FOXdev " + n for _, n in HAUSHALTSGERAETE), namen)
check("T10 alle Dienst-Geraete von FOXhome mit der Version aus manifest.json, ohne Raum, ohne Verbindungen",
      const.VERSION == manifest["version"]
      and all(v["entry_type"] == "service" and v["manufacturer"] == "FOXhome" and v["sw_version"] == manifest["version"]
              and "suggested_area" not in v and "connections" not in v and v.get("model") for v in angaben.values()),
      [(k, v) for k, v in angaben.items() if v.get("entry_type") != "service" or "suggested_area" in v])
check("T11 jedes Geraet ausser der Zentrale haengt an ihr (via_device_id = die Geraete-ID, die die Einrichtung angelegt hat); die "
      "Zentrale an keinem; kein abgekuendigtes via_device",
      zentrale_id is not None and all(v.get("via_device_id") == zentrale_id for k, v in angaben.items() if k != ("foxhome", "E1_zentrale"))
      and "via_device_id" not in angaben[("foxhome", "E1_zentrale")] and not [v for v in angaben.values() if "via_device" in v]
      and hass.angelegte_geraete[("foxhome", "E1_zentrale")].id == zentrale_id
      and hass.angelegte_geraete[("foxhome", "E1_zentrale")].config_entry_id == "E1",
      (zentrale_id, {k: v.get("via_device_id") for k, v in angaben.items()}))

# ---------------------------------------------------------------------------------------------------------------------- D
klassen = {eid: getattr(e, "_attr_entity_category", None) for eid, e in nach_id.items()}
diagnose = {eid for eid, k in klassen.items() if k == "diagnostic"}
konfig = {eid for eid, k in klassen.items() if k == "config"}
check("T12 Diagnose genau das Lesesystem (bis Stufe 2c auch die 11 Schatten), Konfiguration genau Suchfenster und die vier "
      "Zyklusdauern, sonst keine Klasse",
      diagnose == set(geraete[("foxhome", "E1_zentrale")]) == {"sensor.foxhome_lesesystem"}
      and konfig == {"number.foxdev_suchfenster"} | {eid for eid in nach_id if eid.endswith("_zyklusdauer")} and len(konfig) == 5
      and all(k is None for eid, k in klassen.items() if eid not in diagnose | konfig), (sorted(diagnose), sorted(konfig)))

# ---------------------------------------------------------------------------------------------------------------------- E
ue = {s: UEBERSETZUNG[s]["entity"] for s in ("de", "en")}
schluessel = {s: {(p, k) for p, d in ue[s].items() for k in d} for s in ue}
check("T13 die Uebersetzungen der FOXdev-Entitaeten ohne 'FOXdev' und ohne Platzhalter, deutsch und englisch fuer dieselben Schluessel; "
      "seit 0.21.0 dazu je Ueberschussgeraet die Wahl und fuenf Werte (tests/test_ueberschuss.py)",
      schluessel["de"] == schluessel["en"] == {("sensor", "status"), ("switch", "hauptschalter"), ("number", "suchfenster"),
                                                ("number", "zyklusdauer"), ("select", "betrieb"), ("number", "bedarf"),
                                                ("number", "an_nach"), ("number", "aus_nach"), ("number", "mindestlauf"),
                                                ("number", "mindestpause")}
      and not [d["name"] for s in ue for p in ue[s].values() for d in p.values() if "FOXdev" in d["name"] or "{" in d["name"]],
      ue)
check("T14 englisch: 'FOXdev Main switch', 'FOXdev Spülmaschine Cycle duration' (das Geraet bleibt, wie es heisst)",
      name_in_ha(nach_id["switch.foxdev_hauptschalter"], "en") == "FOXdev Main switch"
      and name_in_ha(nach_id["number.foxdev_probe_kuche_spulmaschine_zyklusdauer"], "en") == "FOXdev Spülmaschine Cycle duration",
      (name_in_ha(nach_id["switch.foxdev_hauptschalter"], "en"), name_in_ha(nach_id["number.foxdev_probe_kuche_spulmaschine_zyklusdauer"], "en")))

# ---------------------------------------------------------------------------------------------------------------------- F
proben = ["switch.probe_kuche_spulmaschine", "switch.0000_Trockner_2", "Switch.Ä-Dose 3", "", None, "switch..x__y"]
check("T15 die Kennung eines Haushaltsgeraets schreibt die Dose wie die unique_id seiner Zyklusdauer (FOXcores slug)",
      all(teile.haushaltsgeraet(k) == "foxdev_" + GE._slug(k) for k in proben), [(k, teile.haushaltsgeraet(k), GE._slug(k)) for k in proben])
ohne_name = teile.haushaltsgeraet_info("E1", "switch.dose_7", "  ")
check("T16 ein Haushaltsgeraet ohne Namen heisst 'FOXdev' und die Kennung seiner Dose",
      ohne_name["name"] == "FOXdev dose_7" and ohne_name["model"] == "Haushaltsgerät", ohne_name)
erste = teile.zentrale_anlegen(hass, eintrag)
zweite = teile.zentrale_anlegen(hass, eintrag)
check("T17 die Zentrale einmal je Eintrag: ein zweites Anlegen (Neuladen) findet dasselbe Geraet",
      erste == zweite == zentrale_id and len([k for k in hass.angelegte_geraete if k == ("foxhome", "E1_zentrale")]) == 1, (erste, zweite))
teile.zentrale_vergessen("E1")
ohne = teile.info("E1", teile.FOXSUN)
_, _, frisch = anlegen("E2", mit_zentrale=False)
check("T18 entladen vergisst die Zentrale; ohne Einrichtung (etwa in einer Pruefung) haengen die Geraete an keiner, IDs und Namen gleich",
      "via_device_id" not in ohne and all("via_device_id" not in e._attr_device_info for e in frisch)
      and sorted(e.entity_id for e in frisch) == sorted(soll)
      and all(e._attr_unique_id.startswith("E2_") for e in frisch), ohne)
check("T19 ein anderer Haushalt (andere Eintrags-ID): dieselben entity_ids und Namen, eigene Geraete",
      sorted((e.entity_id, name_in_ha(e)) for e in frisch) == sorted((e.entity_id, name_in_ha(e)) for e in alle)
      and {tuple(e._attr_device_info["identifiers"])[0][1][:3] for e in frisch} == {"E2_"})
hass_weg, eintrag_weg, _ = anlegen("E3")
geraete_weg = hass_weg.angelegte_geraete
geraete_weg.pop(("foxhome", "E3_zentrale"))  # das Geraet der Zentrale ist nicht mehr im Register
nach_weg = []
for name, modul in PLATTFORMEN.items():
    asyncio.run(modul.async_setup_entry(hass_weg, eintrag_weg, nach_weg.extend))
check("T21 gibt es das Geraet der Zentrale nicht mehr im Register, stehen die Teile ohne via_device_id (HA lehnte sonst das Geraet und "
      "damit die Entitaet ab); alle 44 (seit Stufe 5c2a 46) entstehen trotzdem, IDs gleich",
      len(nach_weg) == ANZAHL and all("via_device_id" not in e._attr_device_info for e in nach_weg)
      and sorted(e.entity_id for e in nach_weg) == sorted(soll) and teile._zentrale("E3") is None
      and teile._zentrale("unbekannt") is None, sum("via_device_id" in e._attr_device_info for e in nach_weg))
teile.zentrale_vergessen("E3")
quelltext_teile = open(os.path.join(ORDNER_INT, "teile.py"), encoding="utf-8").read()
quelltext_init = open(os.path.join(ORDNER_INT, "__init__.py"), encoding="utf-8").read()
check("T20 die Einrichtung legt die Zentrale vor dem Weiterleiten an die Plattformen an und vergisst sie beim Entladen",
      0 < quelltext_init.index("teile.zentrale_anlegen(hass, entry)") < quelltext_init.index("async_forward_entry_setups(entry, system.plattformen)")
      and "teile.zentrale_vergessen(entry.entry_id)" in quelltext_init and "suggested_area=" not in quelltext_teile
      and 'angaben["suggested_area"]' not in quelltext_teile)

# ---------------------------------------------------------------------------------------------------------------------- G
# HA 2026.12 (helpers/device_registry.py am Tag 2026.12.0): DeviceInfo ist eine Datenklasse (KW_ONLY, slots, jedes Feld ungesetzt =
# Undefined). Jeder Zugriff wie auf ein dict geht ueber _DeviceInfoMapping und meldet sich als abgekuendigt (bis 2027.12): Lesen und
# Setzen eines Schluessels, in, get, keys (auch Entpacken mit **), items, update; as_dict() gibt die gesetzten Felder. Beim Einspielen am
# 09.12.2026 stand das zweimal im Log (via_device_id per Schluessel, die Zentrale entpackt). Die Attrappe unten zaehlt jeden solchen Zugriff.
import dataclasses  # noqa: E402

class _Ungesetzt:
    """Wie HAs Undefined (ein hashbarer Waechter, sonst lehnt dataclass ihn als Vorgabe ab)."""

    __slots__ = ()

    def __repr__(self):
        return "Undefined"


UNGESETZT = _Ungesetzt()
ZUGRIFFE: list = []


class _WieDict:
    """Wie HAs _DeviceInfoMapping 2026.12, nur dass jeder Zugriff wie auf ein dict in ZUGRIFFE landet statt im Log."""

    __slots__ = ()
    __iter__ = None

    def __getitem__(self, schluessel):
        ZUGRIFFE.append(f"liest [{schluessel!r}]")
        wert = getattr(self, schluessel, UNGESETZT)
        if wert is UNGESETZT:
            raise KeyError(schluessel)
        return wert

    def __setitem__(self, schluessel, wert):
        ZUGRIFFE.append(f"setzt [{schluessel!r}]")
        setattr(self, schluessel, wert)

    def __contains__(self, schluessel):
        ZUGRIFFE.append(f"fragt {schluessel!r} in")
        return getattr(self, schluessel, UNGESETZT) is not UNGESETZT

    def keys(self):
        ZUGRIFFE.append("keys oder **")
        return tuple(self.as_dict())

    def items(self):
        ZUGRIFFE.append("items")
        return tuple(self.as_dict().items())

    def get(self, schluessel, vorgabe=None):
        ZUGRIFFE.append(f"get({schluessel!r})")
        wert = getattr(self, schluessel, UNGESETZT)
        return vorgabe if wert is UNGESETZT else wert

    def update(self, *args, **kwargs):
        ZUGRIFFE.append("update")
        for k, v in dict(*args, **kwargs).items():
            setattr(self, k, v)

    def as_dict(self):
        return {f.name: getattr(self, f.name) for f in dataclasses.fields(self) if getattr(self, f.name) is not UNGESETZT}


@dataclasses.dataclass(eq=False, repr=False, slots=True)
class DeviceInfo2026_12(_WieDict):
    _: dataclasses.KW_ONLY
    configuration_url: object = UNGESETZT
    connections: object = UNGESETZT
    entry_type: object = UNGESETZT
    identifiers: object = UNGESETZT
    manufacturer: object = UNGESETZT
    model: object = UNGESETZT
    model_id: object = UNGESETZT
    name: object = UNGESETZT
    serial_number: object = UNGESETZT
    suggested_area: object = UNGESETZT
    sw_version: object = UNGESETZT
    hw_version: object = UNGESETZT
    translation_key: object = UNGESETZT
    translation_placeholders: object = UNGESETZT
    via_device_id: object = UNGESETZT


bisher = teile.DeviceInfo
teile.DeviceInfo = DeviceInfo2026_12
try:
    hass_12, _, alle_12 = anlegen("E4")
    zentrale_12 = (teile._ZENTRALEN.get("E4") or (None, None))[0]
    einzeln_12 = [teile.info("E4", teile.FOXCAR_BOX), teile.haushaltsgeraet_info("E4", "switch.dose_7", "")]
finally:
    teile.DeviceInfo = bisher
infos_12 = [e._attr_device_info for e in alle_12] + einzeln_12
zentrale_kennung = ("foxhome", "E4_zentrale")
check("T22 HA 2026.12 (DeviceInfo als Datenklasse): Einrichtung, alle Plattformen und die Angaben eines Geraets ohne einen Zugriff wie "
      "auf ein dict; jede Entitaet traegt eine DeviceInfo mit allen Angaben, die Teile haengen ueber via_device_id an der Zentrale, die "
      "Zentrale an keiner und steht im Register",
      not ZUGRIFFE and len(alle_12) == ANZAHL and all(type(i) is DeviceInfo2026_12 for i in infos_12)
      and all(i.manufacturer == "FOXhome" and i.entry_type == "service" and i.sw_version == manifest["version"] and i.model
              and i.name and i.suggested_area is UNGESETZT and len(i.identifiers) == 1 for i in infos_12)
      and zentrale_12 is not None and zentrale_kennung in hass_12.angelegte_geraete
      and hass_12.angelegte_geraete[zentrale_kennung].id == zentrale_12
      and all((i.via_device_id is UNGESETZT) if sorted(i.identifiers)[0] == zentrale_kennung else (i.via_device_id == zentrale_12)
              for i in infos_12)
      and sum(sorted(i.identifiers)[0] == zentrale_kennung for i in infos_12) == 1,
      (ZUGRIFFE[:6], len(alle_12), zentrale_12))
teile.zentrale_vergessen("E4")

# ---------------------------------------------------------------------------------------------------------------------- H
# Stufe 2c (09.12.2026): Die Einrichtung des Sensors nimmt die Eintraege der 11 Schatten aus der Registry, nur die dieses Eintrags
reg_vorher = {("sensor", "foxhome", f"E5_{uid}"): eid for eid, uid, _ in VORHER}
reg_vorher[("sensor", "foxhome", "E6_box_schatten")] = "sensor.foxhome_box_schatten_2"  # derselbe Schatten eines anderen Eintrags
reg_vorher[("sensor", "andere", "E5_box_schatten")] = "sensor.andere_box_schatten"  # dieselbe unique_id einer anderen Integration
hass_23, _, alle_23 = anlegen("E5", register=reg_vorher)
weg_23 = list(getattr(hass_23, "register_entfernt", None) or [])
zweit_23 = teile.schatten_vergessen(hass_23, "E5")
check("T23 Stufe 2c: die Einrichtung nimmt genau die 11 Schatten dieses Eintrags aus der Registry (in der Reihenfolge von SCHATTEN_WEG), "
      "alle anderen Eintraege bleiben, auch derselbe Schatten eines anderen Eintrags oder einer anderen Integration; ein zweites Mal "
      "findet sie nichts; SCHATTEN_WEG sind genau die 11 Schatten in der Registry der Anlage",
      weg_23 == [f"sensor.foxhome_{n}_schatten" for n in teile.SCHATTEN_WEG] and set(weg_23) == schatten
      and set(hass_23.register.values()) == set(reg_vorher.values()) - schatten
      and {f"{n}_schatten" for n in teile.SCHATTEN_WEG} == {uid for _, uid, _ in VORHER if uid.endswith("_schatten")}
      and zweit_23 == [] and len(alle_23) == ANZAHL and not [e for e in alle_23 if "schatten" in e.entity_id],
      (weg_23, sorted(set(hass_23.register.values()) ^ (set(reg_vorher.values()) - schatten))))
teile.zentrale_vergessen("E5")


# Stufe 4c (11.12.2026): Anlegen je Teil (teile.hinzufuegen), die Kennung der Haushaltsgeraete ohne Dose, der Haushalt aus dem Eintrag
Untereintrag = sys.modules["homeassistant.config_entries"].ConfigSubentry
E4 = importlib.import_module("custom_components.foxhome.kern.einrichtung")
MIG = importlib.import_module("custom_components.foxhome.migration")
BEST = importlib.import_module("custom_components.foxhome.bestand")
from _teile_welt import GERAETELISTE_ANLAGE  # noqa: E402


def anlegen_je_teil(entry_id, unter):
    hass = A.Hass(tempfile.mkdtemp(prefix="teile4c_"))
    eintrag = A.Eintrag(entry_id=entry_id)
    eintrag.subentries = {u.subentry_id: u for u in unter}
    eintrag.runtime_data = welt()
    teile.zentrale_anlegen(hass, eintrag)
    teile.geraete_merken(eintrag)
    aufrufe = []
    for name, modul in PLATTFORMEN.items():
        asyncio.run(modul.async_setup_entry(hass, eintrag, lambda neue, n=name, **kw: aufrufe.append((n, kw, list(neue)))))
    return eintrag, aufrufe


_, aufrufe0 = anlegen_je_teil("E8", [])
check("T22 ohne Untereintraege legt jede Plattform alles in einem Aufruf ohne Untereintrag an, wie bis 4c (44 Entitaeten, seit "
      "Stufe 5c2a 46)",
      all(kw == {} for _, kw, _ in aufrufe0) and len({n for n, _, _ in aufrufe0}) == len(aufrufe0)
      and sum(len(neue) for _, _, neue in aufrufe0) == ANZAHL, [(n, kw, len(neue)) for n, kw, neue in aufrufe0])

dose0, dose1 = HAUSHALTSGERAETE[0][0], HAUSHALTSGERAETE[1][0]
u_auto = Untereintrag(data={}, subentry_type=E4.AUTO, title="A", unique_id="auto")
u_box = Untereintrag(data={}, subentry_type=E4.WALLBOX, title="Box", unique_id="wallbox")
u_g0 = Untereintrag(data={E4.GERAET_DOSE: dose0}, subentry_type=E4.GERAET, title="G0", unique_id="geraet_" + dose0)
u_g1 = Untereintrag(data={E4.GERAET_DOSE: dose1}, subentry_type=E4.GERAET, title="G1", unique_id="geraet_" + dose1)
e9, aufrufe9 = anlegen_je_teil("E9", [u_auto, u_box, u_g0, u_g1])
je_unter = {}
for _, kw, neue in aufrufe9:
    for e in neue:
        je_unter.setdefault(kw.get("config_subentry_id"), []).append(e)
stimmig = all(teile.untereintrag(e9, getattr(e, teile.TEIL_ATTRIBUT, None)) == kw.get("config_subentry_id")
              for _, kw, neue in aufrufe9 for e in neue)
check("T23 mit Untereintraegen: jede Entitaet im Untereintrag ihres Teils (FOXcar 10 beim Auto, seit Stufe 5c2a 12, FOXcar Box 9 bei der "
      "Wallbox, je eine Zyklusdauer bei ihrem Geraet), die anderen ohne (auch die Zyklusdauern der Geraete ohne Untereintrag); je "
      "Plattform und Untereintrag ein Aufruf",
      stimmig and len(je_unter.get(u_auto.subentry_id, [])) == 10 + len(NEU) and len(je_unter.get(u_box.subentry_id, [])) == 9
      and [e.entity_id for e in je_unter.get(u_g0.subentry_id, [])] == [e.entity_id for e in je_unter.get(u_g0.subentry_id, [])][:1]
      and len(je_unter.get(u_g0.subentry_id, [])) == 1 and len(je_unter.get(u_g1.subentry_id, [])) == 1
      and sum(len(v) for v in je_unter.values()) == ANZAHL and len(je_unter.get(None, [])) == 44 - 10 - 9 - 2
      and len(aufrufe9) == len({(n, kw.get("config_subentry_id")) for n, kw, _ in aufrufe9}),
      {k: len(v) for k, v in je_unter.items()})

zyklus = {e.device_key: e for e in je_unter.get(u_g0.subentry_id, []) + je_unter.get(u_g1.subentry_id, []) + je_unter.get(None, [])
          if hasattr(e, "device_key")}
neu0 = ("foxhome", f"E9_foxdev_{u_g0.subentry_id}")
alt2 = teile.kennung("E9", teile.haushaltsgeraet(HAUSHALTSGERAETE[2][0]))
check("T24 die Kennung eines Haushaltsgeraets mit Untereintrag ist der Untereintrag (ohne Dose), ohne Untereintrag wie bisher die Dose; "
      "haushaltsgeraet_schluessel findet die Dose ueber beide; entladen vergisst die Untereintraege",
      set(zyklus[dose0]._attr_device_info["identifiers"]) == {neu0}
      and set(zyklus[HAUSHALTSGERAETE[2][0]]._attr_device_info["identifiers"]) == {alt2}
      and teile.haushaltsgeraet_schluessel("E9", {neu0}, [dose1, dose0]) == dose0
      and teile.haushaltsgeraet_schluessel("E9", {alt2}, [dose0, HAUSHALTSGERAETE[2][0]]) == HAUSHALTSGERAETE[2][0]
      and teile.haushaltsgeraet_schluessel("E9", {neu0}, [dose1]) is None
      and (teile.zentrale_vergessen("E9") or teile.haushaltsgeraet_teil("E9", dose0) == teile.haushaltsgeraet(dose0)),
      sorted(zyklus))
check("T25 untereintrag: unbekannte Teile, keine Zeichenkette, FOXsun, FOXdev und ein Untereintrag anderer Art unter 'foxdev_' -> None",
      all(teile.untereintrag(e9, x) is None for x in (None, 5, "foxsun", "foxdev", "zentrale", "foxdev_" + u_auto.subentry_id, "foxdev_x"))
      and teile.untereintrag(e9, "foxdev_" + u_g1.subentry_id) == u_g1.subentry_id
      and teile.untereintrag(e9, teile.FOXCAR) == u_auto.subentry_id and teile.untereintrag(A.Eintrag(), teile.FOXCAR) is None)

h_best = BEST.haushalt()
h_voll = E4.mit_geraeten(h_best, E4.geraete_aus_liste(GERAETELISTE_ANLAGE))
e10 = A.Eintrag(entry_id="E10")
e10.version, e10.minor_version = 1, 1
e10.data = E4.eintrag_daten(h_best)
e10.subentries = {u.subentry_id: u for u in (Untereintrag(data=dict(x.daten), subentry_type=x.art, title=x.titel, unique_id=x.kennung)
                                             for x in E4.untereintraege(h_voll))}
vorher_11 = MIG.haushalt(e10)
e10.minor_version = 2
check("T26 der Haushalt aus dem Eintrag: vor 1.2 keiner (der Bestand gilt), ab 1.2 Haupteintrag und Teile aus Daten und Untereintraegen, "
      "ohne die Geraete (die meldet FOXdev); gleich dem Bestand; 1.3 zaehlt mit, 2.x nicht",
      vorher_11 is None and MIG.haushalt(e10) == h_best and len(e10.subentries) == 6 and MIG.ist_1_2(e10)
      and MIG.ist_1_2(types.SimpleNamespace(version=1, minor_version=3)) and not MIG.ist_1_2(types.SimpleNamespace(version=2, minor_version=2))
      and not MIG.ist_1_2(types.SimpleNamespace()), MIG.haushalt(e10) == h_best)

_, _, alle_t27 = anlegen("E11")
teile_t27 = {getattr(e, teile.TEIL_ATTRIBUT, None) for e in alle_t27}
check("T27 jede der 44 Entitaeten kennt ihren Teil (einordnen, haushaltsgeraet_einordnen): die fuenf festen und je Haushaltsgeraet seiner",
      None not in teile_t27 and {x for x in teile_t27 if not x.startswith(teile.HAUSHALTSGERAET)}
      == {teile.ZENTRALE, teile.FOXSUN, teile.FOXCAR, teile.FOXCAR_BOX, teile.FOXDEV}
      and len([x for x in teile_t27 if x.startswith(teile.HAUSHALTSGERAET)]) == len(HAUSHALTSGERAETE), sorted(map(str, teile_t27)))
check("T28 die Zusammenfassung des Eintrags fuers Lesesystem: Version und Untereintraege je Art, ohne Daten",
      MIG.zusammenfassung(e10) == {"version": "1.2", "untereintraege": {"auto": 1, "geraet": 4, "wallbox": 1}}
      and MIG.zusammenfassung(e9) == {"version": "1.1", "untereintraege": {"auto": 1, "geraet": 2, "wallbox": 1}}
      and MIG.zusammenfassung(A.Eintrag()) == {"version": "1.1", "untereintraege": {}}, MIG.zusammenfassung(e10))
for eid in ("E8", "E10", "E11"):
    teile.zentrale_vergessen(eid)

# ---------------------------------------------------------------------------------------------------------------------- I
# 16.12.2026: verwaiste Geraete loeschen (teile.loeschbar, async_remove_config_entry_device in __init__.py). HA ruft die Funktion mit dem
# Eintrag und dem Geraeteeintrag (id, identifiers, config_subentry_id) und lehnt bei False ab (Quelltext 2026.10.4:
# components/config/device_registry.py, _async_remove_device). Die Entitaeten am Geraet liest FOXhome wie HA mit
# async_entries_for_device (ohne abgeschaltete); die Attrappe kennt die Funktion nicht, hier nachgebaut aus hass.registry_je_geraet.
import inspect  # noqa: E402

ER = sys.modules["homeassistant.helpers.entity_registry"]
ER.async_entries_for_device = lambda register, device_id, include_disabled_entities=False: [
    x for x in (getattr(register._hass, "registry_je_geraet", None) or {}).get(device_id, ())
    if include_disabled_entities or x.disabled_by is None]
GELADEN_ZUSTAND = types.SimpleNamespace(value="loaded")  # wie HAs ConfigEntryState.LOADED

u_a12 = Untereintrag(data={}, subentry_type=E4.AUTO, title="A", unique_id="auto")
u_g12 = Untereintrag(data={E4.GERAET_DOSE: dose0}, subentry_type=E4.GERAET, title="G0", unique_id="geraet_" + dose0)
u_s12 = Untereintrag(data={}, subentry_type=E4.SONNE, title="S", unique_id="sonne")  # ein Teil ohne eigenes Geraet
e12 = A.Eintrag(entry_id="E12")
e12.state = GELADEN_ZUSTAND
e12.subentries = {u.subentry_id: u for u in (u_a12, u_g12, u_s12)}
hass12 = A.Hass(tempfile.mkdtemp(prefix="teile_loeschen_"))
hass12.registry_je_geraet = {}


def geraet12(gid, *kennungen, unter=None):
    """Ein Geraeteeintrag wie HAs DeviceEntry (seit 2026.10 genau ein Eintrag und hoechstens ein Untereintrag)."""
    return types.SimpleNamespace(id=gid, config_entry_id="E12", config_subentry_id=unter,
                                 identifiers={k if isinstance(k, tuple) else teile.kennung("E12", k) for k in kennungen})


def entitaet12(gid, entity_id, zustand=None, eintrag="E12", aus=None):
    """Eine Entitaet am Geraet gid: Eintrag in der Registry, dazu ihr Zustand (None: keiner; restored wie HA fuer einen Eintrag ohne
    Entitaet)."""
    hass12.registry_je_geraet.setdefault(gid, []).append(
        types.SimpleNamespace(entity_id=entity_id, config_entry_id=eintrag, device_id=gid, disabled_by=aus))
    if zustand is not None:
        hass12.states.werte[entity_id] = zustand


def loeschbar12(g, eintrag=e12):
    return teile.loeschbar(hass12, eintrag, g)


alt_dose0 = teile.haushaltsgeraet(dose0)  # die Kennung mit der Dose (bis 4c; bleibt liegen, wenn das Umhaengen ein neues schon fand)
lebend12 = {teile.ZENTRALE, teile.FOXSUN, teile.FOXDEV, teile.FOXCAR, teile.HAUSHALTSGERAET + u_g12.subentry_id}
check("T29 lebende Teile: Zentrale, FOXsun und FOXdev immer, FOXcar mit dem Auto, FOXcar Box nur mit der Wallbox, je Haushaltsgeraet mit "
      "Untereintrag sein Teil (ohne Untereintraege nur die drei)",
      teile.lebende_teile(e12) == lebend12 and teile.lebende_teile(A.Eintrag(entry_id="E13")) == {teile.ZENTRALE, teile.FOXSUN, teile.FOXDEV}
      and teile.lebende_teile(e9) == lebend12 - {teile.HAUSHALTSGERAET + u_g12.subentry_id} | {
          teile.FOXCAR_BOX, teile.HAUSHALTSGERAET + u_g0.subentry_id, teile.HAUSHALTSGERAET + u_g1.subentry_id},
      sorted(teile.lebende_teile(e12)))
nicht12 = {
    "Zentrale": geraet12("g_zentrale", teile.ZENTRALE),
    "FOXsun": geraet12("g_foxsun", teile.FOXSUN),
    "FOXdev": geraet12("g_foxdev", teile.FOXDEV),
    "FOXcar beim Auto": geraet12("g_foxcar", teile.FOXCAR, unter=u_a12.subentry_id),
    "FOXcar am Haupteintrag, solange es das Auto gibt": geraet12("g_foxcar_haupt", teile.FOXCAR),
    "FOXdev <Name> in seinem Untereintrag": geraet12("g_geraet", teile.HAUSHALTSGERAET + u_g12.subentry_id, unter=u_g12.subentry_id),
    "FOXdev <Name> am Haupteintrag, solange es den Untereintrag gibt": geraet12("g_geraet_haupt", teile.HAUSHALTSGERAET + u_g12.subentry_id),
    "ohne Kennung in einem bestehenden Untereintrag": geraet12("g_sonne", unter=u_s12.subentry_id),
}
check("T30 nicht loeschbar: die Zentrale, FOXsun, FOXdev, FOXcar mit dem Auto (auch noch am Haupteintrag), FOXdev <Name> mit seinem "
      "Untereintrag (auch noch am Haupteintrag) und jedes Geraet in einem bestehenden Untereintrag",
      not any(loeschbar12(g) for g in nicht12.values()), [n for n, g in nicht12.items() if loeschbar12(g)])
verwaist12 = {
    "FOXcar Box ohne Wallbox": geraet12("g_box", teile.FOXCAR_BOX),
    "FOXdev <Name> mit der alten Kennung (Dose)": geraet12("g_alt", alt_dose0),
    "FOXdev <Name> eines entfernten Untereintrags": geraet12("g_weg", teile.HAUSHALTSGERAET + "weg"),
    "in einem Untereintrag, den es nicht mehr gibt": geraet12("g_unter_weg", alt_dose0, unter="weg"),
    "ohne Kennung": geraet12("g_leer"),
    "mit der Kennung der Zentrale eines anderen Eintrags": geraet12("g_fremd", teile.kennung("E99", teile.ZENTRALE)),
}
check("T31 loeschbar sind verwaiste Geraete: FOXcar Box ohne Wallbox, FOXdev <Name> mit der alten Kennung oder eines entfernten "
      "Untereintrags, eins in einem Untereintrag, den es nicht mehr gibt, eins ohne oder mit fremder Kennung",
      all(loeschbar12(g) for g in verwaist12.values()), [n for n, g in verwaist12.items() if not loeschbar12(g)])
g_lebt = geraet12("g_lebt", teile.haushaltsgeraet("switch.neu"))
entitaet12("g_lebt", "number.foxdev_neu_zyklusdauer", A.Zustand("90"))
g_rest = geraet12("g_rest", teile.haushaltsgeraet("switch.alt"))
entitaet12("g_rest", "number.foxdev_alt_zyklusdauer", A.Zustand("unavailable", {"restored": True}))
entitaet12("g_rest", "sensor.fremd_am_geraet", A.Zustand("5"), eintrag="E_ANDERS")
entitaet12("g_rest", "number.foxdev_alt_aus", A.Zustand("7"), aus="user")  # abgeschaltet: async_entries_for_device liefert ihn nicht
entitaet12("g_rest", "number.foxdev_alt_ohne_zustand")
g_unav = geraet12("g_unav", teile.haushaltsgeraet("switch.stoert"))
entitaet12("g_unav", "number.foxdev_stoert_zyklusdauer", A.Zustand("unavailable"))
check("T32 eine Entitaet dieses Eintrags, die FOXhome gerade stellt (Zustand ohne restored, auch unavailable), haelt ein sonst verwaistes "
      "Geraet (etwa die Zyklusdauer eines Geraets, das zur Laufzeit dazukam); eine wiederhergestellte, eine ohne Zustand, eine "
      "abgeschaltete oder eine eines anderen Eintrags nicht",
      not loeschbar12(g_lebt) and not loeschbar12(g_unav) and loeschbar12(g_rest),
      (loeschbar12(g_lebt), loeschbar12(g_unav), loeschbar12(g_rest)))
ungeladen = []
for zustand in (None, types.SimpleNamespace(value="not_loaded"), types.SimpleNamespace(value="setup_error")):
    e_u = A.Eintrag(entry_id="E12")
    e_u.subentries = e12.subentries
    if zustand is not None:
        e_u.state = zustand
    ungeladen.append(any(loeschbar12(g, e_u) for g in verwaist12.values()))
alle12 = list(nicht12.values()) + list(verwaist12.values()) + [g_lebt, g_rest, g_unav]
check("T33 ohne geladenen Eintrag nichts (nicht geladen, Fehler, ohne Zustand); __init__.py hat async_remove_config_entry_device "
      "(daran erkennt HA supports_remove_device), eine Koroutine, die fuer jedes Geraet wie teile.loeschbar antwortet",
      ungeladen == [False, False, False] and inspect.iscoroutinefunction(getattr(paket, "async_remove_config_entry_device", None))
      and [asyncio.run(paket.async_remove_config_entry_device(hass12, e12, g)) for g in alle12] == [loeschbar12(g) for g in alle12]
      and [loeschbar12(g) for g in alle12].count(True) == len(verwaist12) + 1,
      (ungeladen, [loeschbar12(g) for g in alle12]))

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
