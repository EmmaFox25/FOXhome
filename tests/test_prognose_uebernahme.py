"""Pruefungen fuer die vorbereitete Uebernahme von Baustein 6b (docs/uebernahme_baustein6_vorbereitung_2026-12-03.md), angelegt am
03.12.2026: FOXhome holt und rechnet FOXsuns Solarprognose selbst (custom_components/foxhome/prognose_eigen.py, dazu die sieben Sensoren
sensor.foxsun_prognose_* und sensor.foxsun_plan_*), an der HA-Attrappe, ohne HA und ohne Netz. Bis Stufe 2d, Schritt 8 (10.12.2026)
entstand die eigene Prognose im Schatten der Prognose (schatten_prognose.PrognoseSchatten mit uebernommen=True); seitdem ist sie selbst
das Feld prognose des Lesesystems, und G und H pruefen sie ohne ihn.

Open-Meteo ist eine gestellte Sitzung (tests/_prognose_lauf.antwort: je Neigung/Azimut, Zone, Ortstag und Modelllauf alle 75 min; jeder
Abruf dauert 0,2 s gestellte Zeit). Der Standort ist erfunden (im Meer). Geprueft wird:
  A  der Abruf: FOXcores Wortlaut der drei Fehler, 15 s, Accept-Kopf, die Maske fuer Adresse und Standort, der Cache (30 min, Ortsdatum,
     Uhr nach dem Abruf, Fehler nie), je Adresse ein Abruf, nach dem ersten Fehler keiner mehr.
  B  die Einstellung: einmal und nur lesend aus FOXcores Eintrag, ohne Standort und Adresse; der Standort aus HAs Heimatort auf 0,01 Grad;
     danach die Kopie; ohne FOXcores Eintrag sauber nicht verfuegbar.
  C  der Zeitplan: drei Koordinatoren (900 s, 30 s, 3600 s), die ersten Laeufe in FOXcores Reihenfolge, der zweite Lauf nach 30 s, HAs
     gemeinsame Sitzung, Abmelden.
  D  der Takt: Zeit vor dem Abruf, gleich dem Kern mit denselben Antworten, Cache und Ortstag, Fehler mit FOXcores Wortlaut ohne Adresse.
  E  die Plan-Runde: leerer Cache, erst Plan, dann heute, gemeinsame Adresse einmal, Alter und Dauer, Plan- und Heute-Fehler, Plan aus.
  F  der Lernfaktor: erst ab dem Merker, aus FOXhomes Verlauf (nicht FOXcores Datei), FOXdures Regel mit UTC, im Plan ab der naechsten
     Runde; bei einem Lesefehler die Warnungen des Kerns stumm (seit Stufe 2d, Schritt 8 hier, bis dahin in test_schatten_prognose).
  G  die Sensoren: nur mit der eigenen Prognose, feste entity_ids, wie FOXcores (Wert, Attribute, Einheit, Klasse, Recorder), nur bei
     Aenderung.
  H  die Verdrahtung: nur FOXhomes eigener Abmelder, quelle(), die Zaehler (anzeige), V13 (auch die Hilfen aus schatten_prognose), kein
     Standort in Zaehlern oder Log. Bis Stufe 2d, Schritt 8 dazu der Schatten: Vergleich ruht, uebernommen und eigene im Sensor, ohne
     Uebernahme wie bisher.
  I  die Flaechen der Einrichtung (Stufe 6g, Teile "Sonne"): sie gehen vor, auch vor FOXcores Eintrag; Guete und Plan bleiben aus der
     Kopie, die unter "vorher" bleibt; der Stichtag rueckt nur bei anderen Flaechen vor; gespeichert wird nur, was sich aendert; ohne
     Flaechen gilt wieder die Kopie, ohne sie keine Prognose.

    /opt/homebrew/bin/python3.14 -I -B tests/test_prognose_uebernahme.py
"""
from __future__ import annotations

import ast
import asyncio
import copy
import importlib
import json
import logging
import os
import shutil
import sqlite3
import sys
import tempfile
import types
from datetime import datetime, timedelta, timezone
from types import MappingProxyType
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402
import _prognose_lauf as L  # noqa: E402

EP = importlib.import_module("custom_components.foxhome.prognose_eigen")
SP = importlib.import_module("custom_components.foxhome.schatten_prognose")
SV = importlib.import_module("custom_components.foxhome.schatten_verlauf")
VA = importlib.import_module("custom_components.foxhome.verlauf_ablage")
sensor = importlib.import_module("custom_components.foxhome.sensor")
K, KA = EP.K, EP.KA

ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail[:600]}]" if detail else ""))


TZ = ZoneInfo("Europe/Berlin")
UTC = timezone.utc
LAT6, LON6 = 12.345678, 56.789012  # erfunden, im Arabischen Meer; riegel: erlaubt (erfundener Standort im Arabischen Meer)
ORT = "Teststrasse 5, Testdorf"  # riegel: erlaubt (erfundene Adresse)
MODIFIED = datetime(2026, 11, 1, 8, 0, tzinfo=UTC)
ANLAGE = [
    {"id": "pv_1", "name": "Wand Sued", "installed_wp": 1500.0, "tilt": 90.0, "azimuth": 0.0, "sun_start_hour": 8.0, "sun_end_hour": 16.0, "color": "#73ff00"},
    {"id": "pv_2", "name": "Wand Sued 2", "installed_wp": 500.0, "tilt": 21.0, "azimuth": 0.0, "sun_start_hour": 8.0, "sun_end_hour": 15.0, "color": "#f1f500"},
    {"id": "pv_3", "name": "Wand Garten", "installed_wp": 700.0, "tilt": 90.0, "azimuth": 0.0, "sun_start_hour": 9.0, "sun_end_hour": 16.0, "color": "#8400db"},
    {"id": "pv_4", "name": "Flachdach", "installed_wp": 700.0, "tilt": 0.0, "azimuth": 90.0, "sun_start_hour": 7.0, "sun_end_hour": 14.0, "color": "#a30000"},
]
PLAN_ANLAGE = [
    {"id": "plan_3", "name": "Wand Ost", "installed_wp": 5500.0, "tilt": 90.0, "azimuth": -90.0, "sun_start_hour": 8.0, "sun_end_hour": 13.0, "color": "#a30000"},
    {"id": "plan_1", "name": "Wand Sued", "installed_wp": 3500.0, "tilt": 90.0, "azimuth": 0.0, "sun_start_hour": 8.0, "sun_end_hour": 16.0, "color": "#3ea6ff"},
    {"id": "plan_2", "name": "Carport", "installed_wp": 1000.0, "tilt": 35.0, "azimuth": 0.0, "sun_start_hour": 9.0, "sun_end_hour": 14.0, "color": "#ff4fd8"},
]
OPTIONEN = {
    "solar_forecast": {"enabled": True, "latitude": LAT6, "location_name": ORT, "location_query": "Testdorf", "longitude": LON6,
                       "performance_factor": 0.87, "performance_preset": "standard", "source": "open_meteo", "surfaces": ANLAGE,
                       "timezone": "Europe/Berlin"},
    "solar_forecast_plan": {"enabled": True, "surfaces": PLAN_ANLAGE},
    "solar_forecast_geaendert_at": "2026-10-25T09:37:04.439362+00:00",
    "solar_forecast_plan_geaendert_at": "2026-10-22T20:35:53.630304+00:00",
    "fremder_schluessel": {"token": "token-geheim-4711"},
}


def lokal(jahr, monat, tag, stunde, minute, sekunde=0.0) -> float:
    return datetime(jahr, monat, tag, stunde, minute, tzinfo=TZ).timestamp() + sekunde


T0 = lokal(2026, 12, 2, 10, 0)


# ---------------------------------------------------------------------------------------------------------------------
# Die Welt: gestellte Uhr und Open-Meteo in klein
# ---------------------------------------------------------------------------------------------------------------------
class Welt:
    def __init__(self, t: float) -> None:
        self.t = t
        self.basis = t - 5000.0
        self.gets = []          # (url, headers, Zeit vor dem Abruf)
        self.zuletzt = {}       # url -> die zuletzt gelieferte Antwort (dasselbe Objekt)
        self.fehler = {}        # "Neigung/Azimut" oder "*" -> Ausnahme, (status, text), "liste" oder "langsam"
        self.dauer = 0.2

    def uhr(self) -> float:
        return self.t

    def mono(self) -> float:
        return self.t - self.basis


class _Antwort:
    def __init__(self, status, text, daten=None) -> None:
        self.status, self._text, self._daten = status, text, daten

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def text(self):
        return self._text

    async def json(self, content_type=None):
        return self._daten


class Sitzung:
    def __init__(self, welt: Welt) -> None:
        self.welt = welt

    async def get(self, url, headers=None):
        w = self.welt
        w.gets.append((url, dict(headers or {}), w.t))
        q = parse_qs(urlsplit(url).query)
        k = f"{q['tilt'][0]}/{q['azimuth'][0]}"
        f = w.fehler.get(k, w.fehler.get("*"))
        if f == "langsam":
            await asyncio.sleep(1.0)
        w.t += w.dauer
        if isinstance(f, BaseException):
            raise f
        if isinstance(f, tuple):
            return _Antwort(f[0], f[1])
        if f == "liste":
            return _Antwort(200, "[]", [1, 2, 3])
        tz = q["timezone"][0]
        tag = datetime.fromtimestamp(w.t, UTC).astimezone(ZoneInfo(tz)).date().isoformat()
        daten = L.antwort("probe", {"k": k, "tz": tz, "tag": tag, "lauf": int(w.t // 4500), "art": ""})
        w.zuletzt[url] = daten
        return _Antwort(200, "{}", daten)


def kennung(url: str) -> str:
    q = parse_qs(urlsplit(url).query)
    return f"{q['tilt'][0]}/{q['azimuth'][0]}"


ORDNER_WEG = []  # seit Stufe 6g: die Ordner der Pruefung, am Ende weggeraeumt (bis dahin blieben sie liegen)


def hass_neu(fc: bool = True, optionen=None, modified_at=MODIFIED):
    ordner = tempfile.mkdtemp(prefix="foxhome_prognose_ueb_")
    ORDNER_WEG.append(ordner)
    os.makedirs(os.path.join(ordner, ".storage"), exist_ok=True)
    hass = A.Hass(ordner)
    hass.config.time_zone = "Europe/Berlin"
    hass.config.latitude, hass.config.longitude = LAT6, LON6
    if fc:
        hass.fremde_eintraege = {"foxcore": [types.SimpleNamespace(
            entry_id="fc1", domain="foxcore", modified_at=modified_at,
            options=MappingProxyType(copy.deepcopy(OPTIONEN if optionen is None else optionen)))]}
    return hass


def starten(hass, welt: Welt, sitzung="eigen"):
    A.KOORDINATOREN.clear()
    A.SPAETER.clear()
    e = EP.EigenePrognose(hass, uhr=welt.uhr, mono=welt.mono, sitzung=(lambda: Sitzung(welt)) if sitzung == "eigen" else None)
    ab = e.anmelden()
    return e, ab


def lauf(e, art):
    asyncio.run(e.koordinatoren[art].async_refresh())


class Mitschrift(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.DEBUG)
        self.saetze = []

    def emit(self, record) -> None:
        self.saetze.append((record.levelname, record.name, record.getMessage()))


LOG = Mitschrift()
logging.getLogger("custom_components.foxhome").addHandler(LOG)
logging.getLogger("custom_components.foxhome").setLevel(logging.DEBUG)


def ohne_standort(text: str) -> bool:
    """Kein Standort (sechs oder zwei Stellen), keine Adresse, kein Ortsname im Text."""
    return not any(s in text for s in ("12.34", "12.35", "56.78", "56.79", "api.open-meteo", "latitude=", "Teststrasse", "Testdorf"))


# =====================================================================================================================
# Teil A: der Abruf
# =====================================================================================================================
w = Welt(T0)
abruf = EP.Abruf(lambda: Sitzung(w), w.mono, lambda: (12.35, 56.79))
URL = "https://api.open-meteo.com/v1/forecast?latitude=12.35&longitude=56.79&hourly=x&timezone=Europe%2FBerlin&forecast_days=4&tilt=90.0&azimuth=0.0"
URL2 = URL.replace("tilt=90.0", "tilt=21.0")


def fehler_von(url=URL, datum="2026-12-02"):
    try:
        asyncio.run(abruf.json(url, datum))
    except Exception as err:  # noqa: BLE001
        return err
    return None


langer_text = "x" * 300
w.fehler["*"] = (503, langer_text)
err = fehler_von()
check("A Wortlaut ab Status 400: 'Open-Meteo HTTP <status>: ' und die ersten 160 Zeichen der Antwort",
      isinstance(err, RuntimeError) and str(err) == "Open-Meteo HTTP 503: " + "x" * 160, repr(err)[:200])
w.fehler["*"] = EP.ClientError("Cannot connect to host api.open-meteo.com:443 ssl:default")
err = fehler_von()
check("A Wortlaut eines Netzfehlers: 'Open-Meteo nicht erreichbar: <Fehler>'",
      str(err) == "Open-Meteo nicht erreichbar: Cannot connect to host api.open-meteo.com:443 ssl:default", str(err))
w.fehler["*"] = "langsam"
check("A die Zeitgrenze ist FOXcores 15 s", EP.ABRUF_GRENZE_S == 15)
EP.ABRUF_GRENZE_S = 0.01
err = fehler_von()
EP.ABRUF_GRENZE_S = 15
check("A die Zeitgrenze umfasst den Abruf und wird zu 'Open-Meteo nicht erreichbar: ' (leerer Text wie FOXcores TimeoutError)",
      str(err) == "Open-Meteo nicht erreichbar: ", repr(err))
w.fehler["*"] = "liste"
err = fehler_von()
vorher = len(w.gets)
w.fehler.clear()
err2 = fehler_von()
check("A keine JSON-Struktur: FOXcores Wortlaut, nicht gespeichert (der naechste Aufruf holt neu)",
      str(err) == "Open-Meteo lieferte keine JSON-Struktur" and err2 is None and len(w.gets) == vorher + 1 and URL in abruf.cache)
check("A der Abruf fragt mit 'Accept: application/json' und FOXhomes Kennung (Stufe 6b)",
      all(h == {"Accept": "application/json", "User-Agent": "FOXhome-Prognose"} for _, h, _ in w.gets), str(w.gets[-1][1]))
w.fehler["*"] = EP.ClientError(f"Connection timeout to host {URL}")
err = fehler_von(URL2)
check("A ein Fehlertext mit der Adresse kommt ohne Adresse und Standort an (Maske), sonst Wort fuer Wort",
      str(err) == "Open-Meteo nicht erreichbar: Connection timeout to host <adresse>" and ohne_standort(str(err)), str(err))
text = EP.maskieren("Given: 12.345678, 56.79 und Status 503 bei 0.5 kWh, siehe http://x.y/z?latitude=12.35", (12.35, 56.79))
check("A die Maske: Kommazahlen nahe am Standort werden <zahl>, andere Zahlen bleiben, jede Adresse wird <adresse>",
      text == "Given: <zahl>, <zahl> und Status 503 bei 0.5 kWh, siehe <adresse>", text)
w.fehler.clear()
abruf.leeren()
w.t = T0
w.gets.clear()
a1 = asyncio.run(abruf.json(URL, "2026-12-02"))           # geholt 0..0,2 s, Uhr nach dem Abruf
w.t = T0 + 1800.1
a2 = asyncio.run(abruf.json(URL, "2026-12-02"))
n_nach_hit = len(w.gets)
w.t = T0 + 0.2 + 1800.0
a3 = asyncio.run(abruf.json(URL, "2026-12-02"))
check("A Cache: juenger als 30 min (gemessen ab dem Ende des Abrufs) aus dem Cache, genau 30 min alt neu geholt",
      a2 is a1 and n_nach_hit == 1 and len(w.gets) == 2 and a3 is not a1, f"{n_nach_hit} {len(w.gets)}")
w.t = T0 + 0.2 + 1800.0 + 60.0
a4 = asyncio.run(abruf.json(URL, "2026-12-03"))
check("A Cache: ein anderes Ortsdatum holt neu, auch nach einer Minute", a4 is not a3 and len(w.gets) == 3)
w.gets.clear()
abruf.leeren()
aus_cache_vorher = abruf.aus_cache
paare = K.abrufe(K._forecast_config(types.SimpleNamespace(options={"solar_forecast": dict(OPTIONEN["solar_forecast"])})))
antworten, aelteste = asyncio.run(abruf.antworten(paare, "2026-12-02"))
check("A je verschiedene Adresse ein Abruf: vier Flaechen, drei Adressen, drei Abrufe in der Reihenfolge der Flaechen; gleiche Adresse, "
      "dieselbe Antwort; die aelteste Uhr ist die des ersten Abrufs",
      [kennung(u) for u, _, _ in w.gets] == ["90.0/0.0", "21.0/0.0", "0.0/90.0"] and len(antworten) == 4 and antworten[0] is antworten[2]
      and abruf.aus_cache == aus_cache_vorher and aelteste == abruf.cache[paare[0][1]][0], str([kennung(u) for u, _, _ in w.gets]))
w.gets.clear()
abruf.leeren()
w.fehler["21.0/0.0"] = (500, "kaputt")
antworten, aelteste = asyncio.run(abruf.antworten(paare, "2026-12-02"))
check("A nach dem ersten Fehler holt der Takt nichts mehr; die restlichen Flaechen tragen dieselbe Ausnahme, keine aelteste Uhr",
      [kennung(u) for u, _, _ in w.gets] == ["90.0/0.0", "21.0/0.0"] and isinstance(antworten[0], dict)
      and antworten[1] is antworten[3] and isinstance(antworten[1], RuntimeError) and aelteste is None,
      str([kennung(u) for u, _, _ in w.gets]))
w.fehler.clear()

# =====================================================================================================================
# Teil B: die Einstellung
# =====================================================================================================================
A.SPEICHER.clear()
w = Welt(T0)
hass = hass_neu()
fc_eintrag = hass.fremde_eintraege["foxcore"][0]
fc_vorher = copy.deepcopy(dict(fc_eintrag.options))
e, ab = starten(hass, w)
gespeichert = A.SPEICHER.get(EP.EINSTELLUNG_SCHLUESSEL)
text = json.dumps(gespeichert, sort_keys=True)
g_opt = (gespeichert or {}).get("optionen") or {}
# die vier Schluessel fest (seit Stufe 2d, Schritt 8; bis dahin schatten_prognose.OPTIONEN, die Pruefung sah so den Pruefling selbst)
VIER = {"solar_forecast", "solar_forecast_plan", "solar_forecast_geaendert_at", "solar_forecast_plan_geaendert_at"}
check("B Start: die Einstellung einmal kopiert, genau die vier Schluessel der Prognose, in FOXhomes Ablage",
      e.einstellung == "kopiert" and isinstance(gespeichert, dict) and set(g_opt) == VIER
      and g_opt.get("solar_forecast", {}).get("surfaces") == ANLAGE
      and g_opt.get("solar_forecast_plan") == OPTIONEN["solar_forecast_plan"], str(gespeichert)[:300])
check("B die Kopie ohne Standort und Adresse (latitude, longitude, location_name, location_query fehlen), mit dem Merker, dass FOXcore einen "
      "hatte", isinstance(gespeichert, dict) and not (set(g_opt.get("solar_forecast", {})) & EP.STANDORT_SCHLUESSEL)
      and gespeichert.get("mit_standort") is True and ohne_standort(text) and "token-geheim" not in text, text[:300])
check("B FOXcores Eintrag nur gelesen: dieselben Optionen, nichts geschrieben", dict(fc_eintrag.options) == fc_vorher
      and hass.fremde_eintraege["foxcore"][0] is fc_eintrag)
check("B der Ersatz des Stichtags ist FOXcores modified_at", (gespeichert or {}).get("stichtag_ersatz") == MODIFIED.isoformat()
      and e._ersatz == MODIFIED)
sf = e._eintrag.options["solar_forecast"]
urls = [u for u, _, _ in w.gets]
check("B der Standort kommt aus HAs Heimatort, auf 0,01 Grad (nur im Speicher), und geht so an Open-Meteo",
      sf["latitude"] == round(LAT6, 2) and sf["longitude"] == round(LON6, 2) and urls
      and all(parse_qs(urlsplit(u).query)["latitude"] == [str(round(LAT6, 2))]
              and parse_qs(urlsplit(u).query)["longitude"] == [str(round(LON6, 2))] for u in urls))
for f in ab:
    f()
neu_opt = copy.deepcopy(OPTIONEN)
neu_opt["solar_forecast"]["performance_factor"] = 0.5
hass2 = hass_neu(optionen=neu_opt)
w2 = Welt(T0 + 3600.0)
e2, ab2 = starten(hass2, w2)
check("B zweiter Start: FOXhome nimmt seine Kopie, nicht FOXcores neue Einstellung",
      e2.einstellung == "geladen" and e2._eintrag.options["solar_forecast"]["performance_factor"] == 0.87
      and A.SPEICHER.get(EP.EINSTELLUNG_SCHLUESSEL) == gespeichert is not None)
for f in ab2:
    f()
A.SPEICHER.clear()
hass3 = hass_neu(fc=False)
w3 = Welt(T0)
try:
    e3, ab3 = starten(hass3, w3)
    absturz = None
except Exception as ausnahme:  # noqa: BLE001
    absturz, e3, ab3 = ausnahme, None, []
check("B FOXcores Eintrag fehlt: kein Absturz, nichts kopiert oder geholt, kein Koordinator, keine Quelle, nicht verfuegbar",
      absturz is None and e3.einstellung == "fehlt" and not A.SPEICHER and not w3.gets and e3.koordinatoren == {}
      and e3.quelle() is None and not e3.verfuegbar(EP.ECHT) and not e3.verfuegbar(EP.PLAN) and e3.bereit is False, repr(absturz))
for f in ab3:
    f()
hass3.fremde_eintraege = hass_neu().fremde_eintraege
e3b, ab3b = starten(hass3, w3)
check("B der naechste Start mit FOXcores Eintrag kopiert", e3b.einstellung == "kopiert" and e3b.bereit and EP.EINSTELLUNG_SCHLUESSEL in A.SPEICHER)
for f in ab3b:
    f()
A.SPEICHER.clear()
ohne = copy.deepcopy(OPTIONEN)
del ohne["solar_forecast"]["latitude"], ohne["solar_forecast"]["longitude"]
hass4 = hass_neu(optionen=ohne)
w4 = Welt(T0)
e4, ab4 = starten(hass4, w4)
check("B hatte FOXcore keinen Standort, nimmt FOXhome keinen: nicht eingerichtet, kein Abruf (wie FOXcore)",
      (A.SPEICHER.get(EP.EINSTELLUNG_SCHLUESSEL) or {}).get("mit_standort") is False and "latitude" not in e4._eintrag.options["solar_forecast"]
      and not w4.gets and K._forecast_config(e4._eintrag)["configured"] is False)
for f in ab4:
    f()

# =====================================================================================================================
# Teil C: der Zeitplan
# =====================================================================================================================
A.SPEICHER.clear()
w = Welt(T0)
hass = hass_neu()
e, ab = starten(hass, w)
koord = e.koordinatoren
check("C drei Koordinatoren von HA: Prognose 900 s, Lernfaktor 30 s, Plan 3600 s, ohne Eintrag, mit ihrem Lauf",
      {a: (k.update_interval, k.config_entry) for a, k in koord.items()}
      == {EP.ECHT: (timedelta(seconds=900), None), EP.LERNFAKTOR: (timedelta(seconds=30), None), EP.PLAN: (timedelta(seconds=3600), None)}
      and koord[EP.ECHT].update_method == e._takt_holen and koord[EP.PLAN].update_method == e._plan_holen
      and koord[EP.LERNFAKTOR].update_method == e._lernfaktor_holen)
check("C beim Start lief jeder einmal, in FOXcores Reihenfolge (Prognose, Lernfaktor, Plan), danach je ein Lauscher (damit plant HA den Takt)",
      EP.REIHENFOLGE == (EP.ECHT, EP.LERNFAKTOR, EP.PLAN) and all(k.laeufe == 1 and len(k._listeners) == 1 for k in koord.values())
      and e.zaehler["takte"] == 1 and e.zaehler["runden"] == 1 and e.zaehler["lernfaktor"] == 1 and e.bereit)
spaeter = [x for x in A.SPAETER if x[2]]
check("C der zweite Lauf der Prognose 30 s nach dem Start (FOXcores _refresh_forecast_later)", len(spaeter) == 1 and spaeter[0][0] == 30)
w.t += 30.0
if spaeter:
    asyncio.run(spaeter[0][1](None))
check("C der zweite Lauf geht ueber request_refresh der Prognose", koord[EP.ECHT].angefragt == 1 and koord[EP.ECHT].laeufe == 2
      and koord[EP.PLAN].laeufe == 1)
for f in ab:
    f()
check("C Abmelden: der zweite Lauf abgebrochen, kein Lauscher mehr, alle drei Koordinatoren beendet",
      not [x for x in A.SPAETER if x[2]] and all(not k._listeners and k.beendet for k in koord.values()))
A.SPEICHER.clear()
w = Welt(T0)
hass = hass_neu()
hass.sitzung = Sitzung(w)
e, ab = starten(hass, w, sitzung=None)
check("C ohne eigene Angabe holt FOXhome mit HAs gemeinsamer Sitzung (async_get_clientsession), wie FOXcore", len(w.gets) >= 3 and e._sitzung is hass.sitzung)
for f in ab:
    f()

# =====================================================================================================================
# Teil D: der Takt
# =====================================================================================================================
A.SPEICHER.clear()
w = Welt(T0)
hass = hass_neu()
e, ab = starten(hass, w)
gesehen = []
_echt_takt = e.echt.takt
e.echt.takt = lambda antworten, jetzt: (gesehen.append((list(antworten), jetzt)), _echt_takt(antworten, jetzt))[1]
zwilling = K.HomeAssistantSolarForecast(hass, e._eintrag)
cache = e._abruf[EP.ECHT].cache
zwilling.takt([cache[u][2] for _, u in K.abrufe(K._forecast_config(e._eintrag))], datetime.fromtimestamp(T0, UTC))
w.t = T0 + 900.4
vor = len(w.gets)
lauf(e, EP.ECHT)
paare = K.abrufe(K._forecast_config(e._eintrag))
antworten, jetzt = gesehen[-1]
erwartet = zwilling.takt([cache[u][2] for _, u in paare], datetime.fromtimestamp(T0 + 900.4, UTC))
check("D ein Takt im Cache-Fenster: kein Abruf, die Zeit vor dem Abruf, je Flaeche die Antwort ihrer Adresse in der Reihenfolge der Flaechen",
      len(w.gets) == vor and jetzt == datetime.fromtimestamp(T0 + 900.4, UTC)
      and all(a is cache[u][2] for a, (_, u) in zip(antworten, paare)) and len(antworten) == 4, f"{len(w.gets)} {vor}")
check("D der Takt ist der Kern mit denselben Antworten (Daten und last_forecast wie eine zweite Instanz des Kerns)",
      e.daten(EP.ECHT) == erwartet and e.echt.last_forecast == zwilling.last_forecast and e.echt._display_days == zwilling._display_days)
w.t = T0 + 1800.4
lauf(e, EP.ECHT)
check("D nach 30 min holt der Takt neu (drei Adressen)", len(w.gets) == vor + 3 and e.daten(EP.ECHT)["solar_forecast"]["forecast"]["fetched_at"]
      == datetime.fromtimestamp(T0 + 1800.4, TZ).isoformat())
w.t = lokal(2026, 12, 2, 23, 50)
lauf(e, EP.ECHT)
n = len(w.gets)
w.t = lokal(2026, 12, 3, 0, 5)
lauf(e, EP.ECHT)
heute = e.daten(EP.ECHT)["solar_forecast"]["forecast"]["today"]
check("D nach Mitternacht holt der Takt neu (Ortsdatum), auch nach 15 min; heute ist der neue Tag", len(w.gets) == n + 3
      and heute.get("date") == "2026-12-03", str(heute.get("date")))
LOG.saetze.clear()
letzte = copy.deepcopy(e.echt.last_forecast)
w.t = lokal(2026, 12, 3, 0, 40)
w.fehler["*"] = EP.ClientError(f"Connection timeout to host {paare[0][1]}")
lauf(e, EP.ECHT)
sf = e.daten(EP.ECHT)["solar_forecast"]
warn = [s for s in LOG.saetze if s[0] == "WARNING"]
check("D Fehler: FOXcores Wortlaut in api_error (ohne Adresse), ok False, die letzten Werte bleiben, last_forecast unveraendert",
      sf["forecast"].get("api_error") == "Open-Meteo nicht erreichbar: Connection timeout to host <adresse>" and sf["forecast"].get("ok") is False
      and sf["forecast"].get("stale") is True and e.echt.last_forecast == letzte and sf["config"].get("api_error") == sf["forecast"].get("api_error"),
      str(sf["forecast"].get("api_error")))
check("D die Warnung des Kerns kommt wie bei FOXcore, aber ohne Adresse und Standort",
      len(warn) == 1 and "keeping last known values" in warn[0][2] and ohne_standort(warn[0][2]), str(warn))
n = len(w.gets)
w.fehler.clear()
w.t = lokal(2026, 12, 3, 0, 45)
lauf(e, EP.ECHT)
check("D ein Fehler wird nicht gespeichert: der naechste Takt (5 min spaeter) holt die fehlende Adresse neu und ist wieder ok",
      len(w.gets) == n + 3 and e.daten(EP.ECHT)["solar_forecast"]["forecast"]["ok"] is True, f"{len(w.gets) - n}")
_takt_vorher = e.echt.takt


def _wirft(antworten, jetzt):
    raise ValueError(f"geheim {paare[0][1]}")


e.echt.takt = _wirft
LOG.saetze.clear()
w.t = lokal(2026, 12, 3, 0, 50)
lauf(e, EP.ECHT)
k = e.koordinatoren[EP.ECHT]
check("D eine Ausnahme im Takt (ein Fehler im Code): HA bekommt UpdateFailed nur mit Art und Stelle, ohne ihren Text; gezaehlt; nicht "
      "verfuegbar", k.last_update_success is False and type(k.letzter_fehler).__name__ == "UpdateFailed"
      and "geheim" not in str(k.letzter_fehler) and ohne_standort(str(k.letzter_fehler)) and e.zaehler["ausnahmen"] == 1
      and str(e.fehler).startswith("ValueError bei ") and not e.verfuegbar(EP.ECHT), str(e.fehler))
e.echt.takt = _takt_vorher
w.t = lokal(2026, 12, 3, 0, 55)
lauf(e, EP.ECHT)
check("D der naechste Takt ohne Ausnahme ist wieder verfuegbar", k.last_update_success is True and e.verfuegbar(EP.ECHT))
for f in ab:
    f()

# =====================================================================================================================
# Teil E: die Plan-Runde
# =====================================================================================================================
A.SPEICHER.clear()
w = Welt(T0)
hass = hass_neu()
e, ab = starten(hass, w)
runden = []
_plan_takt = e.plan.plan_takt
e.plan.plan_takt = lambda eingang: (runden.append(eingang), _plan_takt(eingang))[1]
w.t = T0 + 600.0
w.gets.clear()
lauf(e, EP.PLAN)
r = runden[-1]
ks = [kennung(u) for u, _, _ in w.gets]
check("E die Runde faengt mit leerem Cache an: 10 min nach der vorigen holt sie neu",
      len(w.gets) == 5 and e._abruf[EP.PLAN].abrufe == 10, str(ks))
check("E erst die Plan-Flaechen, dann die heutigen; die Adresse, die beide brauchen, einmal; abrufe = verschiedene Adressen der Runde",
      ks == ["90.0/-90.0", "90.0/0.0", "35.0/0.0", "21.0/0.0", "0.0/90.0"] and r.abrufe == 5
      and e.daten(EP.PLAN)["solar_forecast_plan"]["summary"].get("runde_abrufe", 5) == 5, str(ks))
check("E Alter je Seite (aelteste benutzte Antwort) und Dauer aus der monotonen Uhr, nach den Abrufen gemessen",
      abs(r.plan_alter_s - 0.8) < 1e-6 and abs(r.heute_alter_s - 0.6) < 1e-6 and abs(r.dauer_s - 1.0) < 1e-6,
      f"{r.plan_alter_s} {r.heute_alter_s} {r.dauer_s}")
check("E jede Seite mit ihrer eigenen Zeit: der Plan vor seinen Abrufen, heute nach den Abrufen des Plans",
      r.plan_jetzt == datetime.fromtimestamp(T0 + 600.0, UTC) and r.heute_jetzt == datetime.fromtimestamp(T0 + 600.6, UTC)
      and e.daten(EP.PLAN)["solar_forecast_plan"]["heute_forecast"]["fetched_at"] == datetime.fromtimestamp(T0 + 600.6, TZ).isoformat())
w.gets.clear()
w.t = T0 + 3600.0
w.fehler["90.0/0.0"] = (503, '{"error":true}')
LOG.saetze.clear()
lauf(e, EP.PLAN)
sp = e.daten(EP.PLAN)["solar_forecast_plan"]
check("E faellt eine Adresse des Plans aus, holt die Runde die heutigen nicht; 'Plan aus' mit FOXcores Wortlaut",
      [kennung(u) for u, _, _ in w.gets] == ["90.0/-90.0", "90.0/0.0"] and sp["config"].get("api_error") == 'Open-Meteo HTTP 503: {"error":true}'
      and sp["summary"].get("plan_aktiv") is False and "Open-Meteo nicht erreichbar: Open-Meteo HTTP 503" in str(sp["summary"]),
      str([kennung(u) for u, _, _ in w.gets]))
w.gets.clear()
w.t = T0 + 7200.0
w.fehler = {"21.0/0.0": (502, "weg")}
lauf(e, EP.PLAN)
sp = e.daten(EP.PLAN)["solar_forecast_plan"]
r = runden[-1]
check("E faellt nur eine heutige Adresse aus: der Plan steht, die Heute-Spalte ist leer, mit FOXcores Grund; kein Alter fuer heute",
      sp["summary"].get("plan_aktiv") is True and sp["heute_forecast"] == {} and r.heute_alter_s is None and r.plan_alter_s is not None
      and "Open-Meteo lieferte in dieser Runde fuer die heutigen Flaechen nichts: Open-Meteo HTTP 502: weg" in str(sp["summary"]))
w.fehler.clear()
for f in ab:
    f()
A.SPEICHER.clear()
aus_opt = copy.deepcopy(OPTIONEN)
aus_opt["solar_forecast_plan"]["enabled"] = False
w = Welt(T0)
hass = hass_neu(optionen=aus_opt)
e, ab = starten(hass, w)
check("E Plan aus (abgeschaltet, Flaechen da): keine Runde, kein Abruf fuer den Plan, 'Aus' wie FOXcore",
      [kennung(u) for u, _, _ in w.gets] == ["90.0/0.0", "21.0/0.0", "0.0/90.0"] and e._abruf[EP.PLAN].abrufe == 0
      and KA.wert("solar_forecast_plan_status", e.daten(EP.PLAN)) == "Aus")
for f in ab:
    f()

# =====================================================================================================================
# Teil F: der Lernfaktor
# =====================================================================================================================


def tage_schreiben(pfad: str, faktor: float) -> None:
    VA.FoxcoreHistoryStore(pfad)._connect().close()
    con = sqlite3.connect(pfad)
    tag0 = datetime.fromtimestamp(T0, TZ).date()
    for i in range(16, 0, -1):
        d = tag0 - timedelta(days=i)
        f = round(2.0 + (i % 5) * 0.7, 3)
        con.execute("INSERT OR REPLACE INTO solar_forecast_daily (date, forecast_kwh, forecast_at_utc, actual_kwh, actual_at_utc) "
                    "VALUES (?, ?, ?, ?, ?)", (d.isoformat(), f, f"{d.isoformat()}T05:15:10+00:00", round(f * faktor * (0.8 + (i % 3) * 0.1), 3),
                                               f"{(d + timedelta(days=1)).isoformat()}T00:15:10+00:00"))
    con.commit()
    con.close()


def erwartet_lf(pfad: str, ts: float, optionen) -> dict:
    now = datetime.fromtimestamp(ts, UTC)
    tage = VA.FoxcoreHistoryStore(pfad).query_forecast_days((now - timedelta(days=15)).date().isoformat(),
                                                             (now + timedelta(days=1)).date().isoformat())
    return K.lerne_leistungskorrektur(tage, K.prognose_stichtag(optionen, MODIFIED), now)


A.SPEICHER.clear()
w = Welt(T0)
hass = hass_neu()
vl_pfad = hass.config.path(".storage", "foxhome_verlauf.db")
fc_pfad = hass.config.path(".storage", "foxcore_history.db")
try:
    lf_ohne, absturz = EP.lernfaktor_eigen(vl_pfad, (), None, T0, w.uhr)["ergebnis"], None
except Exception as ausnahme:  # noqa: BLE001
    lf_ohne, absturz = "absturz", ausnahme
check("F fehlt FOXhomes Verlauf ganz: kein Lernfaktor, keine Datei angelegt, kein Absturz",
      absturz is None and lf_ohne is None and not os.path.exists(vl_pfad), repr(absturz))
tage_schreiben(vl_pfad, 1.0)
tage_schreiben(fc_pfad, 1.25)
e, ab = starten(hass, w)
check("F vor dem Merker der Uebergabe kein Lernfaktor; der Plan zeigt keinen",
      e.daten(EP.LERNFAKTOR) is None and e.merker is False and e._lernfaktor_lesen() is None
      and e.daten(EP.PLAN)["solar_forecast_plan"]["summary"]["lernfaktor"].get("korrektur") is None)
SV.EigeneDatei(vl_pfad).merker_setzen(modus="uebernommen")
w.t += 30.0
lauf(e, EP.LERNFAKTOR)
check("F ein Merker ohne Uebergabe genuegt nicht", e.daten(EP.LERNFAKTOR) is None and e.merker is False)
SV.EigeneDatei(vl_pfad).merker_setzen(modus="uebernommen", uebergabe={"um": "2026-12-02T09:00:00+00:00"})
w.t += 30.0
lauf(e, EP.LERNFAKTOR)
soll = erwartet_lf(vl_pfad, w.t, dict(OPTIONEN))
fc_soll = erwartet_lf(fc_pfad, w.t, dict(OPTIONEN))
check("F ab dem Merker: FOXdures Regel auf FOXhomes Verlauf, mit FOXdures Zeit (UTC) und Stichtag, nicht aus FOXcores Datei",
      e.merker is True and e.daten(EP.LERNFAKTOR) == soll and isinstance(soll.get("korrektur"), float) and soll != fc_soll,
      f"{e.daten(EP.LERNFAKTOR)} {soll} {fc_soll}")
summary_vorher = copy.deepcopy(e.daten(EP.PLAN)["solar_forecast_plan"]["summary"])
w.t += 3600.0
lauf(e, EP.PLAN)
summary = e.daten(EP.PLAN)["solar_forecast_plan"]["summary"]
check("F der Plan zeigt ihn ab der naechsten Runde (wie FOXcores Plan FOXdures Wert liest)",
      summary_vorher["lernfaktor"].get("korrektur") is None and summary["lernfaktor"].get("korrektur") == soll["korrektur"]
      and summary["lernfaktor"].get("tage") == soll["tage"],
      str(summary.get("lernfaktor")))
fc_inhalt = open(fc_pfad, "rb").read()
verbindungen = []
_verbinden = sqlite3.connect


def _spion(ziel, *args, **kwargs):
    verbindungen.append((str(ziel), bool(kwargs.get("uri"))))
    return _verbinden(ziel, *args, **kwargs)


sqlite3.connect = _spion
try:
    w.t += 30.0
    lauf(e, EP.LERNFAKTOR)
finally:
    sqlite3.connect = _verbinden
check("F FOXcores Datei bleibt unberuehrt", open(fc_pfad, "rb").read() == fc_inhalt)
check("F FOXhomes Verlauf nur lesend geoeffnet (mode=ro), FOXcores Datei gar nicht",
      len(verbindungen) >= 2 and all(z == f"file:{vl_pfad}?mode=ro" and uri for z, uri in verbindungen), str(len(verbindungen)))
for f in ab:
    f()
e, ab = starten(hass, w)
check("F steht der Merker schon beim Start, zeigt schon die erste Runde des Plans den Lernfaktor (FOXcores Reihenfolge: foxdure vor "
      "forecast_plan)", e.daten(EP.PLAN)["solar_forecast_plan"]["summary"]["lernfaktor"].get("korrektur")
      == erwartet_lf(vl_pfad, w.t, dict(OPTIONEN))["korrektur"] is not None)
for f in ab:
    f()
# Seit Stufe 2d, Schritt 8 (10.12.2026) hier, bis dahin in tests/test_schatten_prognose.py: ein Verlauf mit dem Merker, aber ohne die
# Tabelle der Prognose. FOXdures Regel loggt den Lesefehler als Ausnahme (kern/prognose_anzeige.solar_lernfaktor); lernfaktor_rechnen
# haelt die Warnungen des Kerns dabei in diesem Faden stumm, danach sind sie wieder zu hoeren.
ORDNER_WEG.append(tempfile.mkdtemp(prefix="foxhome_prognose_ueb_"))
kaputt = os.path.join(ORDNER_WEG[-1], "foxhome_verlauf.db")
con = sqlite3.connect(kaputt)
con.execute("CREATE TABLE foxhome_uebernahme (schluessel TEXT PRIMARY KEY, wert TEXT)")
con.executemany("INSERT INTO foxhome_uebernahme (schluessel, wert) VALUES (?, ?)",
                [("modus", json.dumps("uebernommen")), ("uebergabe", json.dumps({"um": "2026-12-02T09:00:00+00:00"}))])
con.commit()
con.close()
n_log = len(LOG.saetze)
erg_kaputt = EP.lernfaktor_eigen(kaputt, (), None, T0, w.uhr)
kern_log = [x for x in LOG.saetze[n_log:] if x[1] in (K.__name__, KA.__name__)]
logging.getLogger(KA.__name__).warning("Probe nach dem Lernfaktor")
check("F ein Lesefehler im Verlauf nach dem Merker: kein Lernfaktor, die Art als lesefehler; die Warnungen des Kerns sind dabei stumm "
      "und danach wieder zu hoeren", erg_kaputt.get("merker") is True and erg_kaputt.get("lesefehler") == "OperationalError"
      and erg_kaputt.get("ergebnis") == {"korrektur": None, "tage": 0, "wirkt": False} and not kern_log
      and [x[2] for x in LOG.saetze[n_log:] if x[1] == KA.__name__] == ["Probe nach dem Lernfaktor"], f"{erg_kaputt} {kern_log[:2]}")

# =====================================================================================================================
# Teil G: die Sensoren
# =====================================================================================================================
A.SPEICHER.clear()
w = Welt(T0)
hass = hass_neu()
# Seit Stufe 2d, Schritt 8 (10.12.2026) ist die eigene Prognose selbst das Feld prognose des Lesesystems (bis dahin hielt der Schatten der
# Prognose sie mit uebernommen=True als eigen)
s = EP.EigenePrognose(hass, uhr=w.uhr, mono=w.mono, sitzung=lambda: Sitzung(w))
eintrag = types.SimpleNamespace(entry_id="e1", runtime_data=types.SimpleNamespace(prognose=s))
entitaeten = []
asyncio.run(sensor.async_setup_entry(hass, eintrag, entitaeten.extend))
fs = [x for x in entitaeten if isinstance(x, sensor._FoxsunPrognose)]
check("G sieben Sensoren mit der Uebernahme: feste entity_ids, Namen, unique_id",
      [x.entity_id for x in fs] == ["sensor.foxsun_prognose_heute", "sensor.foxsun_prognose_morgen", "sensor.foxsun_prognose_uebermorgen",
                                    "sensor.foxsun_prognose_in_3_tagen", "sensor.foxsun_plan_heute", "sensor.foxsun_plan_morgen",
                                    "sensor.foxsun_plan_status"]
      and [A.name_in_ha(x) for x in fs] == ["FOXsun Prognose heute", "FOXsun Prognose morgen", "FOXsun Prognose übermorgen",
                                         "FOXsun Prognose in 3 Tagen", "FOXsun Plan heute", "FOXsun Plan morgen", "FOXsun Plan Status"]
      and all(x._attr_unique_id == "e1_" + x.entity_id.split(".", 1)[1] for x in fs) and all(x.should_poll is False for x in fs),
      str([x.entity_id for x in fs]))
KAT = importlib.import_module("custom_components.foxhome.katalog")
check("G der Katalog der Uebernahme (Prognose heute und morgen, die vier Prognosetage) zeigt auf genau diese entity_ids",
      set(KAT.prognose_tage()) <= {x.entity_id for x in fs}
      and {g.entity_id for g in KAT.katalog() if g.name in ("prognose_heute_kwh", "prognose_morgen_kwh")} <= {x.entity_id for x in fs},
      str(KAT.prognose_tage()))
check("G Einheit, Zustandsklasse, Geraeteklasse und die Attribute, die der Recorder nicht sieht, wie FOXcores Gegenstueck",
      all(x._attr_native_unit_of_measurement == KA.NACH_KEY[x._schluessel].einheit
          and x._attr_state_class == KA.NACH_KEY[x._schluessel].zustandsklasse and x._attr_device_class is None
          and type(x)._unrecorded_attributes == KA.NACH_KEY[x._schluessel].unaufgezeichnet for x in fs)
      and sensor.FoxsunPlanStatus._unrecorded_attributes >= KA.UNAUFGEZEICHNET_ORT
      and not (sensor.FoxsunPrognoseHeute._unrecorded_attributes & KA.UNAUFGEZEICHNET_ORT))
check("G vor dem Start nicht verfuegbar, ohne Wert und Attribute", all(not x.available and x.native_value is None
                                                                        and x.extra_state_attributes is None for x in fs))
for x in fs:
    asyncio.run(x.async_added_to_hass())
ab = s.anmelden()
check("G nach dem Start: Wert und Attribute sind FOXcores value_fn und attrs_fn auf FOXhomes Daten",
      all(x.available and x.native_value == KA.wert(x._schluessel, s.daten(x._art))
          and x.extra_state_attributes == KA.attribute(x._schluessel, s.daten(x._art)) for x in fs)
      and fs[0].native_value is not None and fs[6].native_value == "Aktiv", str([x.native_value for x in fs]))
if set(s.koordinatoren) == {EP.ECHT, EP.LERNFAKTOR, EP.PLAN}:
    geschrieben = [getattr(x, "geschrieben", 0) for x in fs]
    w.t += 30.0
    for x in [x for x in A.SPAETER if x[2]][:1]:
        asyncio.run(x[1](None))
    nach_zweitem = [getattr(x, "geschrieben", 0) for x in fs]
    w.t += 30.0
    lauf(s, EP.LERNFAKTOR)
    check("G ein Lauf ohne Aenderung schreibt nicht: weder der zweite Lauf aus dem Cache noch ein Lauf des Lernfaktors",
          nach_zweitem == geschrieben and [getattr(x, "geschrieben", 0) for x in fs] == nach_zweitem
          and s.koordinatoren[EP.ECHT].laeufe == 2,
          f"{geschrieben} {nach_zweitem}")
    d = copy.deepcopy(s.koordinatoren[EP.ECHT].data)
    d["solar_forecast"]["forecast"]["today"]["energy_kwh"] = round(d["solar_forecast"]["forecast"]["today"]["energy_kwh"] + 1.0, 3)
    s.koordinatoren[EP.ECHT].data = d
    s._gemeldet()
    check("G eine Aenderung schreibt nur den betroffenen Sensor, einmal", [getattr(x, "geschrieben", 0) for x in fs]
          == [nach_zweitem[0] + 1] + nach_zweitem[1:], f"{nach_zweitem} {[getattr(x, 'geschrieben', 0) for x in fs]}")
    s.koordinatoren[EP.ECHT].last_update_success = False
    s._gemeldet()
    check("G nach einem Lauf, der warf, nicht verfuegbar (wie FOXcores CoordinatorEntity) und so geschrieben; der Plan bleibt",
          not fs[0].available and fs[0].native_value is None and fs[0].extra_state_attributes is None and fs[4].available
          and [getattr(x, "geschrieben", 0) for x in fs] == [nach_zweitem[0] + 2] + [n + 1 for n in nach_zweitem[1:4]] + nach_zweitem[4:])
    s.koordinatoren[EP.ECHT].last_update_success = True
    s._gemeldet()
    spaet = sensor.FoxsunPlanHeute(s, "e1")
    asyncio.run(spaet.async_added_to_hass())
    s._gemeldet()
    check("G ein Sensor, der nach dem Start dazukommt, schreibt nicht gleich noch einmal (HA schreibt ihn beim Hinzufuegen)",
          getattr(spaet, "geschrieben", 0) == 0 and spaet.available and spaet.native_value == fs[4].native_value)
else:
    check("G die eigene Prognose laeuft (drei Koordinatoren)", False)
for f in ab:
    f()
A.SPEICHER.clear()
ent_aus = []
asyncio.run(sensor.async_setup_entry(hass, types.SimpleNamespace(entry_id="e1", runtime_data=types.SimpleNamespace(prognose=None)),
                                     ent_aus.extend))
check("G ohne die eigene Prognose (ihre Einrichtung warf) gibt es die sieben Sensoren nicht, nur das Lesesystem (bis Stufe 2d, Schritt 8: "
      "ohne die Uebernahme, am Schatten der Prognose; bis Stufe 2c, 09.12.2026, dazu dessen Sensor)",
      not [x for x in ent_aus if isinstance(x, sensor._FoxsunPrognose)] and [type(x).__name__ for x in ent_aus] == ["FoxhomeLesesystem"])

# =====================================================================================================================
# Teil H: die Verdrahtung, Ruhe und Schutz (bis Stufe 2d, Schritt 8, 10.12.2026, dazu der Schatten der Prognose)
# =====================================================================================================================
A.SPEICHER.clear()
for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.MINUTEN):
    liste.clear()
w = Welt(T0)
hass = hass_neu()
s = EP.EigenePrognose(hass, uhr=w.uhr, mono=w.mono, sitzung=lambda: Sitzung(w))
gemeldet = []
s.daten_zuhoerer.append(lambda: gemeldet.append(1))
check("H vor dem Start: keine Quelle, nicht bereit", s.quelle() is None and s.bereit is False and s.anzeige().get("einstellung") == "offen")
ab = s.anmelden()
check("H kein Zeitgeber, kein Lauscher an FOXcores Sensoren; nur FOXhomes eigener Abmelder (bis Stufe 2d, Schritt 8 dazu der des "
      "Schattens, dessen Vergleich uebernommen ruhte)", not A.ZUSTANDSHOERER and not A.MELDEHOERER and not A.MINUTEN and len(ab) == 1)
check("H quelle(): FOXhomes echte Instanz (last_forecast, keine Plan-Instanz) fuer Verlauf und Haus- und Speicherzahlen",
      s.echt is not None and s.quelle() is s.echt and getattr(s.quelle(), "nur_anzeige", None) is False
      and (getattr(s.quelle(), "last_forecast", None) or {}).get("ok") is True)
attr = s.anzeige()
check("H die Zaehler der eigenen Prognose, ohne Werte (bis Stufe 2d, Schritt 8 am Sensor des Schattens unter eigene): kopiert, ein Takt, "
      "eine Runde, acht Abrufe, bereit und gemeldet", attr.get("einstellung") == "kopiert" and attr.get("takte") == 1
      and attr.get("runden") == 1 and attr.get("abrufe") == 8 and attr.get("bereit") is True and s.bereit and gemeldet, str(attr))
text = json.dumps(attr, default=str)
check("H kein Standort und keine Adresse in den Zaehlern (bis Stufe 2d, Schritt 8: im Sensor des Schattens)", ohne_standort(text),
      text[:300])
for f in ab:
    f()
VERBOTEN = {"async_call", "call_service", "async_register", "async_set", "async_set_internal", "async_remove", "services", "fire",
            "async_fire", "async_fire_internal", "async_update_entry"}
namen = set()
for datei in (EP.__file__, SP.__file__):  # seit Stufe 2d, Schritt 8 auch die Hilfen (bis dahin in tests/test_schatten_prognose.py)
    namen |= {k.attr for k in ast.walk(ast.parse(open(datei, encoding="utf-8").read())) if isinstance(k, ast.Attribute)}
check("H V13: die eigene Prognose und ihre Hilfen aus schatten_prognose rufen keinen Dienst, setzen keinen Zustand, feuern nichts, "
      "schreiben FOXcores Eintrag nicht", not (namen & VERBOTEN), str(namen & VERBOTEN))
foxhome_log = [x for x in LOG.saetze if x[1].startswith("custom_components.foxhome")]
check("H im Log FOXhomes nie ein Standort oder eine Adresse", foxhome_log and all(ohne_standort(x[2]) for x in foxhome_log),
      str([x for x in foxhome_log if not ohne_standort(x[2])][:2]))

# =====================================================================================================================
# Teil I: die Flaechen der Einrichtung (Stufe 6g, 15.12.2026)
# =====================================================================================================================
FLAECHEN = [{"id": "flaeche_1", "name": "Dach", "installed_kwp": 5.2, "tilt": 30.0, "azimuth": 45.0},
            {"id": "flaeche_2", "name": "Huette", "installed_kwp": 1.5, "tilt": 0.0, "azimuth": 0.0, "sun_start_hour": 8.0,
             "sun_end_hour": 15.5}]
SCHLUESSEL = EP.EINSTELLUNG_SCHLUESSEL


def starten_mit(hass, welt, flaechen):
    A.KOORDINATOREN.clear()
    A.SPAETER.clear()
    e = EP.EigenePrognose(hass, uhr=welt.uhr, mono=welt.mono, sitzung=lambda: Sitzung(welt), flaechen=flaechen)
    return e, e.anmelden()


def winkel(url):
    q = parse_qs(urlsplit(url).query)
    return float(q["tilt"][0]), float(q["azimuth"][0])


def jetzt_iso(welt_t):
    return datetime.fromtimestamp(welt_t, UTC).isoformat()


A.SPEICHER.clear()
w = Welt(T0)
hass = hass_neu()  # mit FOXcores Eintrag: die Flaechen gehen trotzdem vor
t_start = w.t
e, ab = starten_mit(hass, w, FLAECHEN)
g = A.SPEICHER.get(SCHLUESSEL) or {}
sf = (g.get("optionen") or {}).get("solar_forecast") or {}
check("I erster Start mit Flaechen: Einstellung aus der Einrichtung (nicht aus FOXcores Eintrag), gespeichert mit Quelle, Standort aus HA, "
      "den Flaechen, Open-Meteo, eingeschaltet, dem Stichtag jetzt; nichts vorher; bereit",
      e.einstellung == "einrichtung" and e.bereit and g.get("quelle") == "einrichtung" and g.get("mit_standort") is True
      and "vorher" not in g and sf.get("surfaces") == FLAECHEN and sf.get("source") == "open_meteo" and sf.get("enabled") is True
      and set(sf) == {"source", "enabled", "surfaces"}
      and g["optionen"].get("solar_forecast_geaendert_at") == jetzt_iso(t_start) and set(g["optionen"]) == {"solar_forecast",
                                                                                                            "solar_forecast_geaendert_at"},
      str(g)[:600])
urls = [u for u, _, _ in w.gets]
check("I die Abrufe gehen je Flaeche mit ihrer Neigung und Ausrichtung an Open-Meteo, am Standort aus HAs Heimatort auf 0,01 Grad",
      urls and {winkel(u) for u in urls} == {(30.0, 45.0), (0.0, 0.0)}
      and all(parse_qs(urlsplit(u).query)["latitude"] == [str(round(LAT6, 2))] for u in urls), str([winkel(u) for u in urls]))
for f in ab:
    f()

# mit einer Kopie aus FOXcore: erst ohne Flaechen (kopiert), dann mit
A.SPEICHER.clear()
w = Welt(T0)
hass = hass_neu()
e, ab = starten_mit(hass, w, [])
kopie = copy.deepcopy(A.SPEICHER.get(SCHLUESSEL))
for f in ab:
    f()
w.t += 86400.0
t2 = w.t
e, ab = starten_mit(hass, w, FLAECHEN)
g2 = A.SPEICHER.get(SCHLUESSEL) or {}
o2 = g2.get("optionen") or {}
check("I mit FOXcores Kopie: die Flaechen gehen vor, Guete, Zeitzone und Plan mit seinem Stichtag bleiben aus der Kopie, der Stichtag der "
      "Prognose rueckt vor, die Kopie bleibt unter vorher",
      e.einstellung == "einrichtung" and kopie and kopie.get("optionen") and g2.get("vorher") == kopie
      and o2["solar_forecast"].get("surfaces") == FLAECHEN and o2["solar_forecast"].get("performance_factor") == 0.87
      and o2["solar_forecast"].get("performance_preset") == "standard" and o2["solar_forecast"].get("timezone") == "Europe/Berlin"
      and o2.get("solar_forecast_plan") == OPTIONEN["solar_forecast_plan"]
      and o2.get("solar_forecast_plan_geaendert_at") == OPTIONEN["solar_forecast_plan_geaendert_at"]
      and o2.get("solar_forecast_geaendert_at") == jetzt_iso(t2) != OPTIONEN["solar_forecast_geaendert_at"]
      and e._eintrag.options["solar_forecast"].get("performance_factor") == 0.87, str(g2)[:700])
for f in ab:
    f()
vorher_obj = A.SPEICHER.get(SCHLUESSEL)
stichtag2 = o2.get("solar_forecast_geaendert_at")
w.t += 86400.0
e, ab = starten_mit(hass, w, copy.deepcopy(FLAECHEN))
check("I dieselben Flaechen noch einmal: nichts gespeichert, der Stichtag bleibt",
      e.einstellung == "einrichtung" and A.SPEICHER.get(SCHLUESSEL) is vorher_obj
      and e._eintrag.options.get("solar_forecast_geaendert_at") == stichtag2)
for f in ab:
    f()
anders = copy.deepcopy(FLAECHEN)
anders[1]["installed_kwp"] = 2.0
w.t += 86400.0
t4 = w.t
e, ab = starten_mit(hass, w, anders)
g4 = A.SPEICHER.get(SCHLUESSEL) or {}
check("I andere Flaechen: gespeichert, der Stichtag rueckt vor, vorher bleibt die Kopie",
      e.einstellung == "einrichtung" and g4["optionen"]["solar_forecast"]["surfaces"] == anders
      and g4["optionen"]["solar_forecast_geaendert_at"] == jetzt_iso(t4) != stichtag2 and g4.get("vorher") == kopie, str(g4)[:500])
for f in ab:
    f()
w.t += 86400.0
e, ab = starten_mit(hass, w, [])
check("I ohne Flaechen gilt wieder die Kopie aus FOXcore (gespeichert, geladen, mit ihren Flaechen und ihrer Guete)",
      e.einstellung == "geladen" and A.SPEICHER.get(SCHLUESSEL) == kopie
      and e._eintrag.options["solar_forecast"]["surfaces"] == ANLAGE and e.bereit, str(A.SPEICHER.get(SCHLUESSEL))[:300])
for f in ab:
    f()

# ein neuer Haushalt ohne FOXcore
A.SPEICHER.clear()
w = Welt(T0)
hass = hass_neu(fc=False)
e, ab = starten_mit(hass, w, FLAECHEN)
check("I neuer Haushalt ohne FOXcore: mit Flaechen gibt es eine Prognose", e.einstellung == "einrichtung" and e.bereit and e.quelle()
      and e.verfuegbar(EP.ECHT) and w.gets)
for f in ab:
    f()
w.t += 86400.0
zahl_abrufe = len(w.gets)
e, ab = starten_mit(hass, w, [])
g6 = A.SPEICHER.get(SCHLUESSEL)
check("I neuer Haushalt, alle Flaechen entfernt: keine Prognose, nichts geholt; gespeichert nur die Marke, dass die Einrichtung leer ist "
      "(keine gueltige Einstellung mehr, auch nicht fuer eine aeltere Fassung)",
      e.einstellung == "fehlt" and not e.bereit and e.quelle() is None and len(w.gets) == zahl_abrufe
      and isinstance(g6, dict) and g6.get("quelle") == "einrichtung" and "optionen" not in g6 and g6.get("geleert_um"), str(g6))
for f in ab:
    f()
w.t += 86400.0
e, ab = starten_mit(hass, w, FLAECHEN[:1])
check("I danach wieder eine Flaeche: Prognose mit ihr, ohne vorher", e.einstellung == "einrichtung" and e.bereit
      and "vorher" not in (A.SPEICHER.get(SCHLUESSEL) or {}))
for f in ab:
    f()
einst = EP.einstellung_aus_flaechen(FLAECHEN, {"quelle": "einrichtung", "geleert_um": "x"}, datetime(2026, 12, 15, tzinfo=UTC))
check("I einstellung_aus_flaechen mit einer Marke statt einer Einstellung: wie ohne gespeicherte",
      einst == EP.einstellung_aus_flaechen(FLAECHEN, None, datetime(2026, 12, 15, tzinfo=UTC)) and "vorher" not in einst)

for ordner in ORDNER_WEG:
    shutil.rmtree(ordner, ignore_errors=True)
print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
