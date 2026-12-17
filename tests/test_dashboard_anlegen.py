"""Pruefungen fuer 0.22.0 (17.12.2026): FOXhome legt das Dashboard eines neuen Haushalts selbst an (dashboard.py, kern/dashboard.py).
Bis 0.21.1 kopierte der Betreiber dashboard/vorlage.yaml von Hand in HAs Raw-Konfigurationseditor. Jetzt prueft FOXhome einmal, wenn HA
gestartet ist, und legt hoechstens einmal an; ein vorhandenes Dashboard fasst es nie an. HAs Lovelace bildet die Pruefung nach (die
Liste der Dashboards mit dem Zuhoerer, der ein neues eintraegt, die Dashboards mit async_load und async_save, die Seiten des Frontends,
der Websocket-Befehl der Liste). Was nur HA selbst zeigen kann (die echte Liste, Seitenleiste, Speicher in .storage), prueft
werkzeuge/dashboard_ha.py in HA.

  DA01  die Einrichtung merkt die Pruefung fuer den Start von HA vor, einmal je Lauf von HA (ein zweites Einrichten merkt nichts vor)
  DA02  die Vorlage: fuenf Ansichten uebersicht, foxsun, foxcar, foxdev und haus, je als panel mit einer FOXhome-Karte, die den Pfad
        kennt; die vier Seitenkarten mit ansicht: seite; Zeile fuer Zeile wie dashboard/vorlage.yaml ohne ihre Kommentare
  DA03  der Pfad: ohne Pfad im Haupteintrag foxhome-dashboard, sonst sein erstes Stueck; keiner ohne Bindestrich oder mit anderen Zeichen
  DA04  FOXhome-Karten erkennt es auch in Stapeln, Abschnitten und Rastern; andere Karten und Strategien zaehlen nicht
  DA05  entscheiden: gemerkt vor vorhanden vor ungueltig vor belegt vor kein Weg
  DA06  ein neuer Haushalt: beim Start legt FOXhome "FOXhome" unter /foxhome-dashboard an (in der Seitenleiste, ohne Adminrechte, im
        Speicher von HA) und schreibt die Vorlage hinein; es merkt sich "angelegt"; das Log sagt es, ohne Warnung
  DA07  einmal: ein zweiter Start tut nichts und liest kein Dashboard; loescht der Betreiber das angelegte, bleibt es geloescht
  DA08  vorhanden: traegt ein Dashboard schon FOXhome-Karten (auch das Standard-Dashboard, auch verschachtelt), legt es keins an und
        schreibt in keins; es merkt sich den Pfad
  DA09  belegt: gibt es den Pfad schon (ein Dashboard ohne FOXhome-Karten oder eine andere Seite), legt es nichts an und schreibt nichts
  DA10  der Pfad aus dem Haupteintrag: das Dashboard kommt dorthin, die Karten kennen ihn; ein untauglicher wird gemerkt, nichts angelegt
  DA11  ohne Weg (ohne Lovelace, ohne den Befehl der Liste, eine fremde Liste, HAs Module fehlen): nichts angelegt, eine Warnung, nichts
        gemerkt; der naechste Start mit Weg legt an; HAs Adminpruefung vor der Methode stoert nicht
  DA12  ein Fehler beim Anlegen: eine Warnung, nichts gemerkt, die Einrichtung bleibt heil; der naechste Start legt an. Ein Dashboard, das
        sich nicht lesen laesst, und ein leeres zaehlen als ohne FOXhome-Karten
  DA13  entfernt oder deaktiviert, bevor HA gestartet ist: nichts angelegt, nichts gemerkt
  DA14  entfernen: der Speicher des Ausgangs geht mit (aufraeumen.SPEICHER), das Dashboard bleibt unberuehrt
  DA15  die Einrichtung nimmt den Pfad aus dem Haupteintrag, wie er beim Einrichten steht
  DA16  Entladen meldet die Pruefung ab (kein Start bleibt); lief sie noch nicht (Neuladen vor dem Start), merkt das naechste
        Einrichten sie neu vor, lief sie schon, nicht

    /opt/homebrew/bin/python3.14 -I -B tests/test_dashboard_anlegen.py
"""

from __future__ import annotations

import asyncio
import copy
import functools
import importlib
import logging
import os
import sys
import tempfile
import shutil
import types

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402

DB = importlib.import_module("custom_components.foxhome.dashboard")
KD = importlib.import_module("custom_components.foxhome.kern.dashboard")
AUF = importlib.import_module("custom_components.foxhome.aufraeumen")
CONST = importlib.import_module("custom_components.foxhome.const")
VORLAGE = os.path.join(_pfad.WURZEL, "dashboard", "vorlage.yaml")

ZAHL = 0
FEHLER = []
ORDNER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    """Wie in den anderen Suiten: still, wenn es stimmt; sonst eine Zeile FEHLER (die zaehlen die Mutationsproben)."""
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:1500])


class Fang(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.zeilen = []

    def emit(self, record):
        self.zeilen.append((record.levelname, record.getMessage()))


FANG = Fang()
logging.getLogger("custom_components.foxhome").addHandler(FANG)
logging.getLogger("custom_components.foxhome").setLevel(logging.DEBUG)


def zeilen(stufe):
    return [z for s, z in FANG.zeilen if s == stufe]


# ---------------------------------------------------------------------------------------------------------------------
# HAs Lovelace, nachgebildet: was dashboard.py davon liest und ruft
# ---------------------------------------------------------------------------------------------------------------------
class ConfigNotFound(Exception):
    """Wie HAs lovelace.const.ConfigNotFound: ein Dashboard ohne Konfiguration."""


class Konfig:
    """Ein Dashboard wie HAs LovelaceStorage: async_load gibt die Konfiguration oder wirft ConfigNotFound; async_save schreibt."""

    def __init__(self, konfig=None, kaputt=False):
        self.konfig = copy.deepcopy(konfig)
        self.kaputt = kaputt
        self.geladen = 0
        self.gespeichert = []

    async def async_load(self, force):
        self.geladen += 1
        if self.kaputt:
            raise RuntimeError("Probe: das YAML laesst sich nicht lesen")
        if self.konfig is None:
            raise ConfigNotFound
        return copy.deepcopy(self.konfig)

    async def async_save(self, konfig):
        self.gespeichert.append(copy.deepcopy(konfig))
        self.konfig = copy.deepcopy(konfig)


class Lovelace:
    """Wie HAs LovelaceData: das Woerterbuch der Dashboards (None ist das Standard-Dashboard)."""

    def __init__(self, dashboards):
        self.dashboards = dashboards


class DashboardsCollection:
    """Wie HAs Liste der Dashboards: async_create_item prueft wie HA (Bindestrich, freier Pfad), legt an, und ihr Zuhoerer traegt das neue,
    leere Dashboard und seine Seite ein, bevor sie zurueckkehrt."""

    def __init__(self, hass):
        self.hass = hass
        self.angelegt = []
        self.wirft = None

    async def async_create_item(self, daten):
        if self.wirft is not None:
            raise self.wirft
        url = daten["url_path"]
        if "-" not in url:
            raise ValueError("Url path needs to contain a hyphen (-)")
        if url in self.hass.seiten:
            raise RuntimeError("url_already_exists")
        self.angelegt.append(dict(daten))
        self.hass.data["lovelace"].dashboards[url] = Konfig()
        self.hass.seiten[url] = daten.get("title")
        return dict(daten, id=url.replace("-", "_"))


class FremdeListe:
    """Eine Liste, die keine von HAs Dashboards ist (etwa die der Ressourcen)."""

    async def async_create_item(self, daten):
        raise AssertionError("Probe: in eine fremde Liste darf FOXhome nichts anlegen")


class WsTeil:
    """Wie HAs DashboardsCollectionWebSocket: haelt die Liste; ws_list_item ist der Befehl, den HA eintraegt."""

    def __init__(self, liste):
        self.storage_collection = liste

    def ws_list_item(self, hass, connection, msg):
        return None


def module(an=True):
    """HAs Lovelace-Module: an, oder weg (dann scheitert der Import wie in einer HA ohne sie)."""
    namen = ("homeassistant.components.lovelace", "homeassistant.components.lovelace.const",
             "homeassistant.components.lovelace.dashboard")
    for n in namen:
        sys.modules.pop(n, None)
    if not an:
        return
    paket_l = types.ModuleType(namen[0])
    paket_l.__path__ = []
    const = types.ModuleType(namen[1])
    const.LOVELACE_DATA = "lovelace"
    const.ConfigNotFound = ConfigNotFound
    dash = types.ModuleType(namen[2])
    dash.DashboardsCollection = DashboardsCollection
    sys.modules.update({namen[0]: paket_l, namen[1]: const, namen[2]: dash})


def ordner():
    o = tempfile.mkdtemp(prefix="foxhome_dashboard_")
    ORDNER.append(o)
    return o


def welt(dashboards=None, seiten=(), lovelace=True, befehl=True, admin=False, liste=None, hass=None):
    """Ein hass mit Lovelace: die Dashboards (Pfad -> Konfig), dazu weitere Seiten des Frontends; der Befehl der Liste wie HA (mit
    admin wie HAs require_admin davor), sonst ohne. Gibt (hass, liste) zurueck."""
    h = hass or A.Hass(ordner())
    dashboards = dict(dashboards or {})
    h.seiten = {p: "Probe" for p in dashboards if p is not None}
    h.seiten.update({p: "Fremd" for p in seiten})
    if lovelace:
        h.data["lovelace"] = Lovelace(dashboards)
    liste = liste if liste is not None else DashboardsCollection(h)
    if befehl:
        methode = WsTeil(liste).ws_list_item
        if admin:
            @functools.wraps(methode)
            def methode_admin(hass, connection, msg):
                return methode(hass, connection, msg)

            h.data["websocket_api"] = {"lovelace/dashboards/list": (methode_admin, None)}
        else:
            h.data["websocket_api"] = {"lovelace/dashboards/list": (methode, None)}
    h.fremde_eintraege = {"foxhome": ["probe"]}  # FOXhome ist eingerichtet (DA13 nimmt es heraus)
    return h, liste


sys.modules["homeassistant.components.frontend"].async_panel_exists = lambda hass, p: p in getattr(hass, "seiten", {})
module(True)


def pruefen(hass, pfad=None):
    FANG.zeilen.clear()
    try:
        return asyncio.run(DB.pruefen(hass, pfad))
    except Exception as err:  # noqa: BLE001 - das Ergebnis der Pruefung: pruefen darf nie werfen
        return f"Ausnahme {type(err).__name__}: {err}"


def gemerkt():
    return copy.deepcopy(A.SPEICHER.get(DB.SPEICHER))


MIT_KARTE = {"views": [{"title": "Haus", "sections": [{"type": "grid", "cards": [
    {"type": "vertical-stack", "cards": [{"type": "entities"}, {"type": "custom:foxhome-sun-card", "ansicht": "seite"}]}]}]}]}
OHNE_KARTE = {"views": [{"title": "Haus", "cards": [{"type": "entities", "entities": ["sensor.probe_wert"]},
                                                    {"type": "custom:button-card", "name": "foxhome"}]}]}

# ---------------------------------------------------------------------------------------------------------------------
# DA01: die Einrichtung merkt die Pruefung vor, einmal je Lauf von HA
# ---------------------------------------------------------------------------------------------------------------------
def einrichten(hass, nr):
    for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS, A.BEGINNT, A.SPAETER, A.KOORDINATOREN, A.ORTSZEITEN,
                  A.TAKTE, A.AUSSTEHEND):
        liste.clear()
    hass.register_fehlt = set(A.OHNE_LADESTATION)
    e = A.Eintrag(entry_id=f"DA_{nr}", options={})
    try:
        ok = asyncio.run(paket.async_setup_entry(hass, e))
    except Exception as err:  # noqa: BLE001 - das Ergebnis der Pruefung
        ok = f"{type(err).__name__}: {err}"
    return ok, e


def unsere(starts):
    return [f for f in starts if getattr(f, "__qualname__", "").startswith("einrichten.<locals>._gestartet")
            and getattr(f, "__module__", "") == DB.__name__]


A.SPEICHER.clear()
h1, l1 = welt()
ok1, e1 = einrichten(h1, 1)
vorgemerkt1 = unsere(A.STARTS)
ok1b, _e1b = einrichten(h1, 2)  # Neuladen im selben Lauf von HA
vorgemerkt1b = unsere(A.STARTS)
check("DA01 die Einrichtung merkt die Pruefung fuer den Start von HA vor, einmal je Lauf von HA; ein zweites Einrichten merkt nichts vor",
      ok1 is True and ok1b is True and len(vorgemerkt1) == 1 and vorgemerkt1b == [] and h1.data.get(DB.MERKER) is True
      and not l1.angelegt and gemerkt() is None,
      f"{ok1} {ok1b} {len(vorgemerkt1)} {len(vorgemerkt1b)} {h1.data.get(DB.MERKER)}")

# ---------------------------------------------------------------------------------------------------------------------
# DA02-DA05: der Kern
# ---------------------------------------------------------------------------------------------------------------------
v = KD.vorlage("foxhome-dashboard")
ansichten = v.get("views") or []
karten = [a["cards"][0] for a in ansichten if len(a.get("cards") or []) == 1]


def als_zeilen(konfig):
    """Die Konfiguration in der Schreibweise der Vorlage (zwei Leerzeichen, Listen mit "- ")."""
    aus = ["views:"]
    for a in konfig["views"]:
        aus += [f"  - title: {a['title']}", f"    path: {a['path']}", f"    icon: {a['icon']}", f"    type: {a['type']}", "    cards:"]
        for k in a["cards"]:
            aus.append(f"      - type: {k['type']}")
            aus += [f"        {s}: {w}" for s, w in k.items() if s != "type"]
    return aus


with open(VORLAGE, encoding="utf-8") as f:
    aktiv = [z.rstrip() for z in f.read().split("\n") if z.strip() and not z.strip().startswith("#")]
check("DA02 die Vorlage: fuenf Ansichten uebersicht, foxsun, foxcar, foxdev und haus, je panel mit einer FOXhome-Karte, die den Pfad kennt; "
      "die vier Seitenkarten mit ansicht: seite; Zeile fuer Zeile wie dashboard/vorlage.yaml ohne ihre Kommentare",
      [a.get("path") for a in ansichten] == ["uebersicht", "foxsun", "foxcar", "foxdev", "haus"]
      and all(a.get("type") == "panel" for a in ansichten) and len(karten) == 5
      and [k["type"] for k in karten] == ["custom:foxhome-uebersicht-card", "custom:foxhome-sun-card", "custom:foxhome-car-card",
                                          "custom:foxhome-dev-card", "custom:foxhome-haus-card"]
      and all(k.get("dashboard") == "foxhome-dashboard" for k in karten)
      and [k.get("ansicht") for k in karten] == [None, "seite", "seite", "seite", "seite"]
      and KD.vorlage("anderer-pfad")["views"][3]["cards"][0]["dashboard"] == "anderer-pfad"
      and als_zeilen(v) == aktiv,
      f"{[a.get('path') for a in ansichten]} {set(als_zeilen(v)) ^ set(aktiv)}")

FAELLE_ZIEL = [(None, "foxhome-dashboard"), ("", "foxhome-dashboard"), ("/foxhome-dashboard", "foxhome-dashboard"),
               ("/energie-dashboard/foxcar", "energie-dashboard"), (" /mein-haus-2/ ", "mein-haus-2"), ("/lovelace", None),
               ("/Mein-Haus", None), ("/mein_haus-x", None), ("/-", None), ("/a-", None), (42, None), ("/", None)]
ist_ziel = [(p, KD.ziel(p)) for p, _s in FAELLE_ZIEL]
check("DA03 der Pfad: ohne Pfad im Haupteintrag foxhome-dashboard, sonst sein erstes Stueck; keiner ohne Bindestrich oder mit anderen "
      "Zeichen als a-z, 0-9 und -",
      ist_ziel == FAELLE_ZIEL, str([(p, i, s) for (p, i), (_p, s) in zip(ist_ziel, FAELLE_ZIEL) if i != s]))

check("DA04 FOXhome-Karten erkennt es auch in Stapeln, Abschnitten und Rastern; andere Karten und Strategien zaehlen nicht",
      KD.mit_karten(MIT_KARTE) and KD.mit_karten(KD.vorlage("x-y")) and not KD.mit_karten(OHNE_KARTE)
      and not KD.mit_karten({"strategy": {"type": "original-states"}}) and not KD.mit_karten(None) and not KD.mit_karten({})
      and not KD.mit_karten({"views": [{"cards": [{"type": "custom:foxhomes-andere"}]}]})
      and not KD.mit_karten({"views": [{"cards": [{"type": "foxhome-sun-card"}]}]})
      and KD.mit_karten([{"type": "custom:foxhome-dev-card"}]))

FAELLE_ENTSCHEIDEN = [
    (({"ausgang": "angelegt"}, "a-b", "c-d", True, True), "erledigt"),
    ((None, "a-b", "c-d", True, True), "vorhanden"),
    ((None, None, "c-d", False, False), "vorhanden"),
    ((None, None, None, False, True), "ungueltig"),
    ((None, "a-b", None, True, True), "belegt"),
    ((None, "a-b", None, True, False), "belegt"),
    ((None, "a-b", None, False, False), "kein_weg"),
    ((None, "a-b", None, False, True), "anlegen"),
    (({}, "a-b", None, False, True), "anlegen"),
]
ist_ent = [KD.entscheiden(*a) for a, _s in FAELLE_ENTSCHEIDEN]
check("DA05 entscheiden: gemerkt vor vorhanden vor ungueltig vor belegt vor kein Weg; sonst anlegen; gemerkt wird alles ausser kein Weg",
      ist_ent == [s for _a, s in FAELLE_ENTSCHEIDEN] and set(KD.MERKEN) == {"vorhanden", "ungueltig", "belegt", "angelegt"},
      str(ist_ent))

# ---------------------------------------------------------------------------------------------------------------------
# DA06-DA07: ein neuer Haushalt, einmal
# ---------------------------------------------------------------------------------------------------------------------
A.SPEICHER.clear()
standard = Konfig()  # HAs Standard-Dashboard ohne Konfiguration (automatisch erzeugt)
h6, l6 = h1, l1  # der hass aus DA01: die vorgemerkte Pruefung gehoert zu ihm
h6.data["lovelace"].dashboards[None] = standard
FANG.zeilen.clear()
asyncio.run(vorgemerkt1[0](h6)) if vorgemerkt1 else None  # die vorgemerkte Pruefung aus DA01, so wie HA sie beim Start ruft
neu6 = h6.data["lovelace"].dashboards.get("foxhome-dashboard")
m6 = gemerkt()
info6, warn6 = zeilen("INFO"), zeilen("WARNING")
check("DA06 ein neuer Haushalt: beim Start legt FOXhome \"FOXhome\" unter /foxhome-dashboard an (Seitenleiste, ohne Adminrechte, Speicher "
      "von HA) und schreibt die Vorlage hinein; es merkt sich \"angelegt\"; das Log sagt es, ohne Warnung",
      l6.angelegt == [{"url_path": "foxhome-dashboard", "title": "FOXhome", "icon": "mdi:home-lightning-bolt-outline",
                       "show_in_sidebar": True, "require_admin": False, "mode": "storage"}]
      and neu6 is not None and neu6.gespeichert == [KD.vorlage("foxhome-dashboard")] and not standard.gespeichert
      and isinstance(m6, dict) and m6.get("ausgang") == "angelegt" and m6.get("pfad") == "foxhome-dashboard"
      and m6.get("fassung") == CONST.VERSION and str(m6.get("um", "")).endswith("+00:00")
      and any("/foxhome-dashboard" in z and "angelegt" in z for z in info6) and not warn6,
      f"{l6.angelegt} {neu6 and neu6.gespeichert} {m6} {info6} {warn6}")

geladen_vor = (standard.geladen, getattr(neu6, "geladen", None))
aus7 = pruefen(h6)
geladen_nach = (standard.geladen, getattr(neu6, "geladen", None))
h6.data["lovelace"].dashboards.pop("foxhome-dashboard", None)  # der Betreiber loescht das angelegte Dashboard
h6.seiten.pop("foxhome-dashboard", None)
aus7b = pruefen(h6)
check("DA07 einmal: ein zweiter Start tut nichts und liest kein Dashboard; loescht der Betreiber das angelegte, bleibt es geloescht",
      aus7 == "erledigt" and aus7b == "erledigt" and geladen_vor == geladen_nach and len(l6.angelegt) == 1
      and "foxhome-dashboard" not in h6.data["lovelace"].dashboards and gemerkt() == m6 and not zeilen("WARNING"),
      f"{aus7} {aus7b} {geladen_vor} {geladen_nach} {len(l6.angelegt)}")

# ---------------------------------------------------------------------------------------------------------------------
# DA08-DA10: vorhanden, belegt, der Pfad aus dem Haupteintrag
# ---------------------------------------------------------------------------------------------------------------------
A.SPEICHER.clear()
eigenes = Konfig(MIT_KARTE)
h8, l8 = welt({None: Konfig(), "mein-dash": eigenes, "andere-sachen": Konfig(OHNE_KARTE)})
aus8 = pruefen(h8)
m8 = gemerkt()
A.SPEICHER.clear()
standard8 = Konfig(MIT_KARTE)
h8b, l8b = welt({None: standard8})
aus8b = pruefen(h8b)
m8b = gemerkt()
check("DA08 vorhanden: traegt ein Dashboard schon FOXhome-Karten (auch das Standard-Dashboard, auch verschachtelt), legt es keins an und "
      "schreibt in keins; es merkt sich den Pfad",
      aus8 == "vorhanden" and not l8.angelegt and eigenes.konfig == MIT_KARTE and not eigenes.gespeichert
      and "foxhome-dashboard" not in h8.data["lovelace"].dashboards and (m8 or {}).get("ausgang") == "vorhanden"
      and (m8 or {}).get("pfad") == "mein-dash"
      and aus8b == "vorhanden" and not l8b.angelegt and not standard8.gespeichert and (m8b or {}).get("pfad") == "lovelace"
      and not zeilen("WARNING"),
      f"{aus8} {l8.angelegt} {m8} {aus8b} {m8b}")

A.SPEICHER.clear()
fremdes = Konfig(OHNE_KARTE)
h9, l9 = welt({None: Konfig(), "foxhome-dashboard": fremdes})
aus9 = pruefen(h9)
m9 = gemerkt()
A.SPEICHER.clear()
h9b, l9b = welt({None: Konfig()}, seiten=("foxhome-dashboard",))  # eine andere Seite (Integration) unter dem Pfad
aus9b = pruefen(h9b)
check("DA09 belegt: gibt es den Pfad schon (ein Dashboard ohne FOXhome-Karten oder eine andere Seite), legt es nichts an und schreibt nichts",
      aus9 == "belegt" and not l9.angelegt and fremdes.konfig == OHNE_KARTE and not fremdes.gespeichert
      and (m9 or {}).get("ausgang") == "belegt" and (m9 or {}).get("pfad") == "foxhome-dashboard"
      and aus9b == "belegt" and not l9b.angelegt and "foxhome-dashboard" not in h9b.data["lovelace"].dashboards,
      f"{aus9} {l9.angelegt} {m9} {aus9b} {l9b.angelegt}")

A.SPEICHER.clear()
h10, l10 = welt({None: Konfig()})
aus10 = pruefen(h10, "/energie-dashboard/foxcar")
neu10 = h10.data["lovelace"].dashboards.get("energie-dashboard")
A.SPEICHER.clear()
h10b, l10b = welt({None: Konfig()})
aus10b = pruefen(h10b, "/lovelace")
m10b = gemerkt()
check("DA10 der Pfad aus dem Haupteintrag: das Dashboard kommt dorthin, die Karten kennen ihn; ein untauglicher wird gemerkt, nichts "
      "angelegt",
      aus10 == "angelegt" and [x["url_path"] for x in l10.angelegt] == ["energie-dashboard"] and neu10 is not None
      and neu10.gespeichert == [KD.vorlage("energie-dashboard")]
      and [a["cards"][0].get("dashboard") for a in neu10.gespeichert[0]["views"]] == ["energie-dashboard"] * 5
      and aus10b == "ungueltig" and not l10b.angelegt and (m10b or {}).get("ausgang") == "ungueltig",
      f"{aus10} {l10.angelegt} {aus10b} {m10b}")

# ---------------------------------------------------------------------------------------------------------------------
# DA11-DA14: ohne Weg, Fehler, entfernt vor dem Start, entfernen
# ---------------------------------------------------------------------------------------------------------------------
ohne_weg = []
for name, w in (("ohne Lovelace", dict(lovelace=False)), ("ohne Befehl", dict(befehl=False)), ("fremde Liste", dict(liste=FremdeListe()))):
    A.SPEICHER.clear()
    hw, lw = welt({None: Konfig()}, **w)
    ohne_weg.append((name, pruefen(hw), bool(zeilen("WARNING")), gemerkt(), list(getattr(lw, "angelegt", []))))
A.SPEICHER.clear()
module(False)
hm, lm = welt({None: Konfig()})
ohne_weg.append(("ohne Module", pruefen(hm), bool(zeilen("WARNING")), gemerkt(), list(lm.angelegt)))
module(True)
aus11 = pruefen(hm)  # der naechste Start, jetzt mit Weg
A.SPEICHER.clear()
ha, la = welt({None: Konfig()}, admin=True)
aus11b = pruefen(ha)
check("DA11 ohne Weg (ohne Lovelace, ohne den Befehl der Liste, eine fremde Liste, HAs Module fehlen): nichts angelegt, eine Warnung, nichts "
      "gemerkt; der naechste Start mit Weg legt an; HAs Adminpruefung vor der Methode stoert nicht",
      [(n, a, w_, m, ang) for n, a, w_, m, ang in ohne_weg] == [(n, "kein_weg", True, None, []) for n, *_r in ohne_weg]
      and aus11 == "angelegt" and len(lm.angelegt) == 1 and aus11b == "angelegt" and len(la.angelegt) == 1,
      f"{ohne_weg} {aus11} {aus11b}")

A.SPEICHER.clear()
h12, l12 = welt({None: Konfig(kaputt=True), "leer-dash": Konfig()})
l12.wirft = RuntimeError("Probe: die Liste ist voll")
aus12 = pruefen(h12)
warn12 = zeilen("WARNING")
m12 = gemerkt()
angelegt12 = list(l12.angelegt)
l12.wirft = None
aus12b = pruefen(h12)
check("DA12 ein Fehler beim Anlegen: eine Warnung, nichts gemerkt; der naechste Start legt an. Ein Dashboard, das sich nicht lesen laesst, "
      "und ein leeres zaehlen als ohne FOXhome-Karten",
      aus12 == "fehler" and m12 is None and any("RuntimeError" in z for z in warn12) and not angelegt12
      and aus12b == "angelegt" and [x["url_path"] for x in l12.angelegt] == ["foxhome-dashboard"]
      and (gemerkt() or {}).get("ausgang") == "angelegt",
      f"{aus12} {m12} {warn12} {aus12b} {l12.angelegt}")

A.SPEICHER.clear()
h13, l13 = welt({None: Konfig()})
h13.fremde_eintraege = {}
for liste in (A.STARTS,):
    liste.clear()
h13.data.pop(DB.MERKER, None)
DB.einrichten(h13, A.Eintrag(entry_id="DA_13", options={}))
v13 = unsere(A.STARTS)
asyncio.run(v13[0](h13)) if v13 else None
entfernt13 = (len(v13), list(l13.angelegt), gemerkt())
h13.fremde_eintraege = {"foxhome": [A.Eintrag(entry_id="DA_13", options={}, disabled_by="user")]}
asyncio.run(v13[0](h13)) if v13 else None
deaktiviert13 = (list(l13.angelegt), gemerkt())
h13.fremde_eintraege = {"foxhome": [A.Eintrag(entry_id="DA_13", options={})]}
asyncio.run(v13[0](h13)) if v13 else None
check("DA13 entfernt oder deaktiviert, bevor HA gestartet ist: nichts angelegt, nichts gemerkt (eingerichtet und an: angelegt)",
      entfernt13 == (1, [], None) and deaktiviert13 == ([], None) and len(l13.angelegt) == 1
      and (gemerkt() or {}).get("ausgang") == "angelegt",
      f"{entfernt13} {deaktiviert13} {l13.angelegt} {gemerkt()}")

A.SPEICHER.clear()
h14, l14 = welt({None: Konfig()})
pruefen(h14)
angelegt14 = h14.data["lovelace"].dashboards.get("foxhome-dashboard")
vorher14 = (copy.deepcopy(angelegt14.konfig) if angelegt14 else None, len(angelegt14.gespeichert) if angelegt14 else None)
A.SPEICHER["lovelace.foxhome_dashboard"] = {"config": "HAs eigener Speicher"}
try:
    asyncio.run(paket.async_remove_entry(h14, A.Eintrag(entry_id="DA_14", options={})))
    weg14 = True
except Exception as err:  # noqa: BLE001 - das Ergebnis der Pruefung
    weg14 = f"{type(err).__name__}: {err}"
check("DA14 entfernen: der Speicher des Ausgangs geht mit (aufraeumen.SPEICHER), das Dashboard bleibt unberuehrt",
      weg14 is True and DB.SPEICHER in AUF.SPEICHER and gemerkt() is None and angelegt14 is not None
      and (copy.deepcopy(angelegt14.konfig), len(angelegt14.gespeichert)) == vorher14
      and "foxhome-dashboard" in h14.data["lovelace"].dashboards and A.SPEICHER.get("lovelace.foxhome_dashboard") is not None,
      f"{weg14} {gemerkt()} {vorher14}")

A.SPEICHER.clear()
h15, l15 = welt({None: Konfig()})
h15.data.pop(DB.MERKER, None)
A.STARTS.clear()
e15 = A.Eintrag(entry_id="DA_15", options={})
e15.data = {"dashboard": "/haus-zentrale/foxdev"}
DB.einrichten(h15, e15)
v15 = unsere(A.STARTS)
asyncio.run(v15[0](h15)) if v15 else None
neu15 = h15.data["lovelace"].dashboards.get("haus-zentrale")
check("DA15 die Einrichtung nimmt den Pfad aus dem Haupteintrag, wie er beim Einrichten steht",
      len(v15) == 1 and [x["url_path"] for x in l15.angelegt] == ["haus-zentrale"] and neu15 is not None
      and neu15.gespeichert == [KD.vorlage("haus-zentrale")] and (gemerkt() or {}).get("pfad") == "haus-zentrale",
      f"{len(v15)} {l15.angelegt} {gemerkt()}")

A.SPEICHER.clear()
h16, l16 = welt({None: Konfig()})
h16.data.pop(DB.MERKER, None)
A.STARTS.clear()
e16 = A.Eintrag(entry_id="DA_16", options={})
DB.einrichten(h16, e16)
vor16 = len(unsere(A.STARTS))
for f in list(e16.beim_entladen):
    f()
nach16 = (len(unsere(A.STARTS)), h16.data.get(DB.MERKER))
e16b = A.Eintrag(entry_id="DA_16", options={})
DB.einrichten(h16, e16b)  # Neuladen vor dem Start: neu vorgemerkt
neu16 = unsere(A.STARTS)
asyncio.run(neu16[0](h16)) if neu16 else None  # HA ist gestartet: die Pruefung laeuft
for f in list(e16b.beim_entladen):
    f()
e16c = A.Eintrag(entry_id="DA_16", options={})
DB.einrichten(h16, e16c)  # Neuladen nach dem Start: nicht noch einmal
check("DA16 Entladen meldet die Pruefung ab (kein Start bleibt); lief sie noch nicht (Neuladen vor dem Start), merkt das naechste "
      "Einrichten sie neu vor, lief sie schon, nicht",
      vor16 == 1 and nach16 == (0, None) and len(neu16) == 1 and len(l16.angelegt) == 1 and not unsere(A.STARTS)
      and h16.data.get(DB.MERKER) is True,
      f"{vor16} {nach16} {len(neu16)} {len(l16.angelegt)} {len(unsere(A.STARTS))} {h16.data.get(DB.MERKER)}")

for o in ORDNER:
    shutil.rmtree(o, ignore_errors=True)
print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
