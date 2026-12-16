"""Pruefungen fuer Baustein 5b Stufe 3: der Schatten der Meldungen (custom_components/foxhome/schatten_geraete_meldungen.py) an der
HA-Attrappe (tests/_ha_attrappe.py), ohne Home Assistant.

- Wiedergabe: alle 262 Faelle der Gegenprobe (tests/geraete_meldungen_faelle/gegenprobe_2026-12-02.json.gz; Szenen und Zufall neu
  erzeugt, ihr Abdruck geprueft) laufen durch den Schatten: die Eingaben des Szenarios als Zustaende und Ereignisse, dazu genau die
  Laeufe (automation_triggered) und Aufrufe (call_service), die HA 2026.10.4 in der Gegenprobe gemacht hat, mit ihrem Kontext. Jeder
  Aufruf und jeder Lauf muss gleich sein, nichts nur auf einer Seite; Start und Stopp wie ein Neustart von HA.
- Gezielt: ein fehlender und ein zusaetzlicher Aufruf, die Kennung eine Sekunde spaeter, abgeleitete Aufrufe, Anhaengen bei laufendem HA,
  Neuladen und An/Aus der Automationen, Lesefehler, ein Termin ohne Wirkung, die Konfiguration aus dem Wortlaut, V13 im Betrieb.
- Seit Stufe 2d, Schritt 8 (10.12.2026, Geraete, Teil 8b1) ohne den Sensor des Schattens (die Klasse ist weg; bis dahin der Zustand,
  der Datenschutz im Sensor und was nicht in den Recorder geht).
- Seit Stufe 2d, Schritt 8 (Teil 8b2) vergleicht das Modul nicht mehr mit HA; es ist die Grundlage der eigenen Meldungen
  (geraete_eigen.EigeneMeldungen). Die Wiedergabe gibt ihr seitdem nur die Eingaben des Szenarios (HAs Laeufe und Aufrufe nur mit ihrer
  Wirkung auf die Merker und last_triggered, still, so wie HA sie nach einem Neustart hielte) und legt ihre Aufrufe, Laeufe und Merker
  neben die von HA (GL.vergleich, wie den Kern allein in tests/test_geraete_meldungen.py). Gezielt gehen damit der fehlende und der
  zusaetzliche Aufruf, die Kennung eine Sekunde spaeter, die abgeleiteten Aufrufe, Laeufe vor dem Start und fremde Automationen (das
  war der Vergleich). Die echte Maschine pruefte bis dahin werkzeuge/geraete_meldungen_schatten_ha.py (mit dem Vergleich weg).
- Seit Stufe 4e, drittem Teil (16.12.2026, Ablage je Geraet): die Einrichtung nennt ein Geraet mit seinem Schluessel; beobachtet und
  gelesen wird die Dose, an der es heute haengt (_dose_zu), in den Quellen unter dem Schluessel.

    /opt/homebrew/bin/python3.14 tests/test_schatten_geraete_meldungen.py
"""
from __future__ import annotations

import asyncio
import dataclasses
import gzip
import importlib
import json
import os
import sys
import tempfile
import types
from datetime import datetime, timezone

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
import _pfad  # noqa: E402

paket = _pfad.integration()
import _ha_attrappe as A  # noqa: E402
import _geraete_meldungen_lauf as GL  # noqa: E402
import _geraete_meldungen_szenen as SZ  # noqa: E402

SGM = importlib.import_module("custom_components.foxhome.schatten_geraete_meldungen")
M = SGM.M
FAELLE = os.path.join(HIER, "geraete_meldungen_faelle", "gegenprobe_2026-12-02.json.gz")
SONNE_JSON = os.path.join(os.path.dirname(HIER), "werkzeuge", "geraete_meldungen_sonne.json")  # neben der Pruefung, nicht in FOXHOME_DIR

ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print(f"FEHLER: {name}" + (f"  [{detail}]" if detail else ""))


class Uhr:
    """Die Zeit des Schattens (er liest time.time())."""

    t = 0.0

    def time(self):
        return self.t


UHR = Uhr()
SGM.time = UHR


def _zustand(state, attribute=None, kontext=None):
    return A.Zustand(state, attribute or {}, geaendert=UHR.t, kontext=kontext)


class Lauf:
    """Ein Szenario an der Attrappe: setzt Zustaende, feuert Ereignisse, weckt die Termine des Schattens in ihrer Reihenfolge."""

    def __init__(self, sz: dict, konfig=None, leser=None, laeuft=False):
        for liste in (A.ZUSTANDSHOERER, A.MELDEHOERER, A.WECKER, A.MINUTEN, A.STARTS):
            liste.clear()
        self.sz = sz
        self.konfig = konfig if konfig is not None else GL.konfig_aus_json(sz["konfig"])
        self.hass = A.Hass(tempfile.mkdtemp(prefix="sgm_"))
        self.hass.state = types.SimpleNamespace(name="running" if laeuft else "not_running")
        self.leser_aufrufe = 0
        self._leser = leser
        sonne = {}
        for s in sz.get("sonne") or ():
            sonne[datetime.fromtimestamp(s, SZ.BERLIN).date()] = s
        self.sonne = sonne
        a = sz.get("anfang") or {}
        UHR.t = sz["start"] - 10.0
        self._status(a.get("geraete"), still=True)
        for eid, z in (a.get("dosen") or {}).items():
            self.hass.states.werte[eid] = _zustand(z)
        if "speicherladen" in a:
            self._speicherladen(a["speicherladen"], still=True)
        for s in self.konfig.sperr:
            self.hass.states.werte[s.merker] = _zustand((a.get("merker") or {}).get(s.merker, ""), {"min": s.merker_min, "max": s.merker_max})
        for aut in self._automationen():
            attr = {}
            if self.konfig.sonne is not None and aut == self.konfig.sonne.anbieten and a.get("zuletzt") is not None:
                attr["last_triggered"] = datetime.fromtimestamp(a["zuletzt"], timezone.utc)
            self.hass.states.werte[aut] = _zustand("on", attr)
        self.schatten = None
        self.ab = []
        self.aufrufe, self.laeufe, self.merker = [], [], {}  # was der Kern rief und lief, seine Merker (ab_)

    def _automationen(self):
        k = self.konfig
        aus = [f.automation for f in k.fertig] + [s.automation for s in k.sperr]
        if k.sonne is not None:
            aus += [k.sonne.anbieten, k.sonne.knopf]
        return aus

    async def _lesen(self, hass):
        self.leser_aufrufe += 1
        if self._leser is not None:
            return await self._leser(hass)
        return self.konfig, {"fertig": len(self.konfig.fertig), "sperr": len(self.konfig.sperr), "sonne": self.konfig.sonne is not None,
                             "aus": [], "warnungen": [], "wortlaut": {}}

    def _sonnenuntergang(self, hass, tag):
        return self.sonne.get(tag)

    def an(self):
        self.schatten = SGM.GeraeteMeldungenSchatten(self.hass, konfig_leser=self._lesen, sonnenuntergang=self._sonnenuntergang,
                                                     blueprint_pruefer=False)
        self.ab = self.schatten.anmelden()

    def ab_(self):
        """Baut die Grundlage ab und behaelt, was der Kern bis dahin rief und lief, und seine Merker (fuer GL.vergleich)."""
        s = self.schatten
        if s is None:
            return
        self.aufrufe += [[a[0], a[1], a[2], a[3], a[4]] for a in s.aufrufe_kern]
        self.laeufe += [[x[0], x[1], x[2]] for x in s.laeufe_kern]
        if s.z is not None:
            self.merker = dict(s.z.merker)
        for f in self.ab:
            f()
        self.schatten, self.ab = None, []

    def starten(self):
        self.hass.state = types.SimpleNamespace(name="running")
        for cb in list(A.STARTS):
            A.STARTS.remove(cb)
            cb(self.hass)

    # Eingaben ---------------------------------------------------------------------------------------------------------
    def _wechsel(self, eid, neu):
        A.wechsel(self.hass, eid, neu, UHR.t)

    def _status(self, devices, still=False):
        neu = (_zustand("unavailable", {"friendly_name": "FOXplugs Status"}) if devices is None else
               _zustand("Aktiv", {"foxplugs_active": True, "devices": devices, "friendly_name": "FOXplugs Status"}))
        if still:
            self.hass.states.werte[SGM.STATUS] = neu
        else:
            self._wechsel(SGM.STATUS, neu)

    def _speicherladen(self, attr, still=False):
        neu = _zustand("unavailable") if attr is None else _zustand("ok", dict(attr))
        if still:
            self.hass.states.werte[SGM.SPEICHERLADEN] = neu
        else:
            self._wechsel(SGM.SPEICHERLADEN, neu)

    def _dose(self, eid, z):
        if z is None:
            alt = self.hass.states.werte.pop(eid, None)
            ereignis = A.Ereignis({"entity_id": eid, "old_state": alt, "new_state": None}, UHR.t)
            for ids, aktion in list(A.ZUSTANDSHOERER):
                if eid in ids:
                    aktion(ereignis)
        else:
            self._wechsel(eid, _zustand(z))

    def feuern(self, typ, daten, benutzer=None, kontext=None):
        e = A.Ereignis(daten, UHR.t, kontext)
        e.event_type = typ
        e.context.user_id = benutzer
        self.hass.bus.feuern(typ, e)

    def ha_lauf(self, aut):
        """Ein Lauf in HA, nur seine Wirkung: bei "anbieten" last_triggered (wie restore_state es zurueckholt), still (seit Stufe 2d,
        Schritt 8 hoert die Grundlage nicht mehr auf automation_triggered; bis dahin feuerte der Lauf es fuer den Vergleich)."""
        if self.konfig.sonne is not None and aut == self.konfig.sonne.anbieten:
            alt = self.hass.states.werte.get(aut)
            attr = dict(alt.attributes) if alt is not None else {}
            attr["last_triggered"] = datetime.fromtimestamp(UHR.t, timezone.utc)
            self.hass.states.werte[aut] = _zustand(alt.state if alt is not None else "on", attr)

    def ha_aufruf(self, aut, domain, dienst, daten):
        """Ein Aufruf in HA, nur seine Wirkung auf den Merker (input_text haelt nur, was in seine Laenge passt), still: so liest die
        Grundlage nach einem Neustart, was HA hielte (seit Stufe 2d, Schritt 8 ohne call_service; bis dahin fuer den Vergleich)."""
        if (domain, dienst) == ("input_text", "set_value") and isinstance(daten.get("entity_id"), list):
            name = daten["entity_id"][0]
            alt = self.hass.states.werte.get(name)
            attr = dict(alt.attributes) if alt is not None else {}
            wert = str(daten.get("value"))
            if int(attr.get("min", 0)) <= len(wert) <= int(attr.get("max", 100)) and (alt is None or alt.state != wert):
                self.hass.states.werte[name] = _zustand(wert, attr)

    def wecken_bis(self, t):
        """Faellige Wecker des Schattens in ihrer Reihenfolge bis t (wie HAs Zeitgeber; ein Wecker, der sich im Kreis stellt, endet hier
        nach 2000 Runden und faellt dann als Abweichung auf)."""
        for _ in range(2000):
            offen = [w for w in A.WECKER if w[2] and w[0].timestamp() <= t]
            if not offen:
                break
            w = min(offen, key=lambda x: x[0].timestamp())
            w[2] = False
            if len(A.WECKER) > 200:
                A.WECKER[:] = [x for x in A.WECKER if x[2]]
            UHR.t = max(UHR.t, w[0].timestamp())
            w[1](w[0])
        UHR.t = max(UHR.t, t)


def wiedergabe(sz: dict, ha: dict) -> dict:
    """Ein Szenario der Gegenprobe durch die Grundlage: die Eingaben in Zeitfolge, HAs Laeufe und Aufrufe dazwischen nur mit ihrer
    Wirkung (still); Start und Stopp wie ein Neustart von HA. Gibt zurueck, was der Kern rief und lief, und seine Merker am Ende (seit
    Stufe 2d, Schritt 8; bis dahin die Zahlen des Vergleichs)."""
    L = Lauf(sz)
    L.an()
    eintraege = []
    for i, s in enumerate(GL.schritte_ordnen(sz)):
        eintraege.append((s[0], 0, i, "schritt", s))
    for i, x in enumerate(ha["laeufe"]):
        eintraege.append((x[0], 1, i, "lauf", x))
    for i, x in enumerate(ha["aufrufe"]):
        eintraege.append((x[0], 2, i, "aufruf", x))
    eintraege.sort(key=lambda e: (e[0], e[1], e[2]))
    for t, _, _, art, x in eintraege:
        L.wecken_bis(t)
        UHR.t = t
        if art == "lauf":
            L.ha_lauf(x[1])
        elif art == "aufruf":
            L.ha_aufruf(x[1], x[2], x[3], x[4])
        else:
            a = x[1]
            if a == "start":
                L.starten()
            elif a == "stopp":
                L.ab_()
                L.hass.state = types.SimpleNamespace(name="not_running")
                L.an()
            elif a == "geraete":
                L._status(x[2])
            elif a == "dose":
                L._dose(x[2], x[3])
            elif a == "speicherladen":
                L._speicherladen(x[2])
            elif a == "ereignis":
                L.feuern(x[2], x[3], x[4] if len(x) > 4 else None, kontext=f"e{t}")
            elif a == "merker":
                grenzen = next(((s.merker_min, s.merker_max) for s in L.konfig.sperr if s.merker == x[2]), (0, 100))
                if grenzen[0] <= len(str(x[3])) <= grenzen[1]:
                    alt = L.hass.states.werte.get(x[2])
                    L._wechsel(x[2], _zustand(str(x[3]), dict(alt.attributes) if alt else {}, kontext="szenario"))
    L.wecken_bis(sz["ende"] + 0.5)
    L.ab_()
    return {"aufrufe": L.aufrufe, "laeufe": L.laeufe, "merker": L.merker, "hass": L.hass}


# ======================================================================================================================
# 1. Wiedergabe aller Faelle der Gegenprobe
# ======================================================================================================================
def teil_wiedergabe():
    daten = json.load(gzip.open(FAELLE, "rt", encoding="utf-8"))
    szenen = {fn().get("name"): fn for fn in SZ.SZENEN}
    je_art, dienste, gefeuert, abdruck_falsch, erste = {}, 0, 0, 0, None
    for fall in daten["faelle"]:
        art = fall["art"]
        if art == "foxplugs":
            sz = fall["szenario"]
        elif art == "szene":
            sz = szenen[fall["name"]]()
        else:
            sz = SZ.zufall(fall["nr"], fall["saat"])
        if art != "foxplugs" and SZ.abdruck(sz) != fall["abdruck"]:
            abdruck_falsch += 1
            continue
        sz = dict(sz, sonne=fall["sonne"])
        r = wiedergabe(sz, fall["ha"])
        v = GL.vergleich(fall["ha"], r, tuple(x["basis"] for x in sz["konfig"]["sperr"]))
        abw = len(v["abweichungen"]) + len(v["laeufe_abweichungen"]) + len(v["merker_abweichungen"]) + (v["kern"] != v["ha"])
        st = je_art.setdefault(art, {"faelle": 0, "aufrufe": 0, "gleich": 0, "laeufe": 0, "laeufe_gleich": 0, "abweichungen": 0})
        st["faelle"] += 1
        st["aufrufe"] += len(fall["ha"]["aufrufe"])
        st["gleich"] += v["gleich"]
        st["laeufe"] += len(fall["ha"]["laeufe"])
        st["laeufe_gleich"] += v["laeufe_gleich"]
        st["abweichungen"] += abw
        dienste += len(r["hass"].services.aufrufe)
        gefeuert += len(r["hass"].bus.gefeuert)
        if erste is None and abw:
            erste = (fall["name"], (v["abweichungen"] + v["laeufe_abweichungen"])[:1], v["merker_abweichungen"], v["kern"], v["ha"])
    for art, st in je_art.items():
        print(f"Wiedergabe {art}: {st['faelle']} Faelle, Aufrufe {st['gleich']}/{st['aufrufe']}, Laeufe {st['laeufe_gleich']}/{st['laeufe']}, "
              f"Abweichungen {st['abweichungen']}")
        check(f"Wiedergabe {art}: die Grundlage an der Attrappe ruft und laeuft wie HA, jeder Aufruf und jeder Lauf, dazu die Merker am "
              "Ende (seit Stufe 2d, Schritt 8 neben HAs Aufrufen gelegt; bis dahin verglich sie selbst)",
              st["faelle"] > 0 and st["gleich"] == st["aufrufe"] and st["laeufe_gleich"] == st["laeufe"] and st["abweichungen"] == 0,
              str((st, erste)))
    check("Wiedergabe: die Szenen und Zufallslaeufe sind die der Gegenprobe (Abdruck)", abdruck_falsch == 0, str(abdruck_falsch))
    check("V13 im Betrieb: in allen 262 Faellen kein Dienstaufruf und kein Ereignis von der Grundlage (ausfuehren kann nur "
          "EigeneMeldungen, ueber die Dienststelle)", dienste == 0 and gefeuert == 0,
          f"{dienste} Dienste, {gefeuert} Ereignisse")


# ======================================================================================================================
# 2. Gezielt
# ======================================================================================================================
def _fertig_szenario():
    sz = SZ.szene_fertig()
    return dict(sz, sonne=[])


def teil_gezielt():
    # Anhaengen bei laufendem HA (seit Stufe 2d, Schritt 8 ohne die Laeufe vor dem Start, ohne fremde Automationen und ohne die Faelle
    # des Vergleichs: ein fehlender und ein zusaetzlicher Aufruf, die Kennung eine Sekunde spaeter, abgeleitete Aufrufe)
    L = Lauf(_fertig_szenario(), laeuft=True)
    UHR.t = L.sz["start"]
    L.an()
    check("Anhaengen: laeuft HA schon, haengt der Schatten an (kein Start-Ausloeser)", L.schatten._start_art == "anhaengen")
    L.ab_()

    # Neuladen, An/Aus, Entfernen
    L = Lauf(_fertig_szenario())
    L.an()
    UHR.t = L.sz["start"]
    L.starten()
    n = L.leser_aufrufe
    aut = L.konfig.fertig[0].automation
    UHR.t += 10
    L._wechsel(aut, _zustand("off"))
    check("An/Aus: schaltet jemand eine der Automationen aus, liest der Schatten neu und haengt an",
          L.leser_aufrufe == n + 1 and L.schatten.neu_angehaengt and L.schatten.neu_angehaengt[-1]["grund"].endswith("aus"),
          str(L.schatten.neu_angehaengt))
    alt = L.hass.states.werte.pop(aut)
    ereignis = A.Ereignis({"entity_id": aut, "old_state": alt, "new_state": None}, UHR.t)
    for ids, aktion in list(A.ZUSTANDSHOERER):
        if aut in ids:
            aktion(ereignis)
    check("An/Aus: Entfernen und Anlegen beim Neuladen loesen nichts aus (dafuer kommt automation_reloaded)", L.leser_aufrufe == n + 1)
    L.feuern("automation_reloaded", {})
    check("Neuladen: automation_reloaded liest neu und haengt an", L.leser_aufrufe == n + 2 and len(L.schatten.neu_angehaengt) == 2)
    L.ab_()

    # Lesefehler: kein Absturz, nicht bereit, wartende Eingaben verfallen; das naechste Neuladen klappt
    async def kaputt(hass):
        raise KeyError("variables")

    L = Lauf(_fertig_szenario(), leser=kaputt)
    L.an()
    UHR.t = L.sz["start"]
    L.starten()
    check("Lesefehler: der Schatten ist nicht bereit, zeigt den Fehler ohne Text des Wortlauts und stoert nichts",
          not L.schatten.bereit and "nicht lesbar (KeyError)" in (L.schatten.fehler or "") and not L.schatten._wartend, str(L.schatten.fehler))
    L._status([])
    L._leser = None
    L.feuern("automation_reloaded", {})
    check("Lesefehler: nach dem naechsten Neuladen rechnet der Schatten", L.schatten.bereit and L.schatten.fehler is None)
    L.ab_()

    # Ein Termin ohne Wirkung weckt nicht im Kreis
    L = Lauf(_fertig_szenario())
    L.an()
    UHR.t = L.sz["start"]
    L.starten()
    s = L.schatten
    s.z = dataclasses.replace(s.z, abend=UHR.t - 5.0)
    s.konfig = dataclasses.replace(s.konfig, sonne=None)
    s._bis(UHR.t)
    s._wecker()
    check("Termin ohne Wirkung: der Schatten weckt sich erst 60 s spaeter wieder, nicht sofort im Kreis",
          s._haengt is not None and s._wecker_ts is not None and s._wecker_ts >= UHR.t + 59, str((s._haengt, s._wecker_ts, UHR.t)))
    L.ab_()


def teil_spaeter_wecker():
    """HAs Wecker kommt spaet: FOXplugs' Status wechselt knapp nach dem Ende einer Wartezeit, bevor der Wecker des Schattens lief. Der
    Termin muss mit dem Stand davor rechnen (so wie HA am Ende seiner Wartezeit gelesen hat), nicht mit dem neuen."""
    sz = dict(SZ.szene_sperr_grundlauf(), sonne=[])

    def bis_zur_wartezeit(L):
        for s_ in GL.schritte_ordnen(sz):
            L.wecken_bis(s_[0])
            UHR.t = s_[0]
            if s_[1] == "start":
                L.starten()
            elif s_[1] == "geraete":
                L._status(s_[2])
            elif s_[1] == "dose":
                L._dose(s_[2], s_[3])
            st = next((x for x in L.schatten.z.sperr if x.lauf is not None and x.lauf.phase == "entprellen"), None)
            if st is not None and s_[1] != "start":
                return st
        return None

    def mit(wecker_zuerst):
        L = Lauf(sz)
        L.an()
        st = bis_zur_wartezeit(L)
        if st is None:
            return None, None, None
        geraet = next(x.geraet for x in L.konfig.sperr if x.automation == st.automation)
        devices = json.loads(json.dumps(L.hass.states.get(SGM.STATUS).attributes["devices"]))
        for d in devices:
            if d.get("device_key") == geraet:
                d["name"] = "Anders"
                lage = d.get("lage") or {}
                for feld in ("programm_name", "stufe_text", "zustand"):
                    if isinstance(lage.get(feld), str):
                        lage[feld] = "anders"
        t = st.lauf.bis + 0.001
        if wecker_zuerst:
            L.wecken_bis(t)
        UHR.t = t
        L._status(devices)
        aufrufe = [(x[1], x[2], x[3], json.dumps(x[4], sort_keys=True)) for x in L.schatten.aufrufe_kern if x[1] == st.automation]
        alt_status = json.loads(json.dumps(L.hass.states.get(SGM.STATUS).attributes["devices"]))
        L.ab_()
        return aufrufe, devices, st

    rechtzeitig, devices, st = mit(True)
    spaet, _, _ = mit(False)
    check("Spaeter Wecker: kommt der Wechsel vor dem Wecker, rechnet der Termin trotzdem mit dem Stand davor (wie HA)",
          rechtzeitig is not None and bool(rechtzeitig) and spaet == rechtzeitig, f"{rechtzeitig!r:.300} / {spaet!r:.300}")
    # nicht leer: mit dem neuen Stand saehe die Meldung anders aus (sonst prueft der Fall nichts)
    L = Lauf(sz)
    L.an()
    st2 = bis_zur_wartezeit(L)
    q = L.schatten.quellen(st2.lauf.bis)
    r_alt = M.schritt(L.schatten.z, q, M.Ereignis("zeit"))
    r_neu = M.schritt(L.schatten.z, dataclasses.replace(q, geraete=devices), M.Ereignis("zeit"))
    L.ab_()
    check("Spaeter Wecker: der Fall prueft etwas (mit dem neuen Stand saehe der Aufruf anders aus)",
          [a.daten for a in r_alt.aufrufe] != [a.daten for a in r_neu.aufrufe], str([a.daten for a in r_alt.aufrufe])[:300])


def teil_dose_je_geraet():
    """Stufe 4e, dritter Teil (16.12.2026, Ablage je Geraet): zieht ein Geraet auf eine andere Dose um, nennt die Einrichtung der
    Meldungen es weiter mit seinem Schluessel (bisher die Dose); die Grundlage beobachtet und liest die Dose von heute (_dose_zu; in
    geraete_eigen fragt sie FOXdevs Liste) und fuehrt ihren Zustand in den Quellen unter dem Schluessel, so wie der Kern ihn sucht."""
    L = Lauf(_fertig_szenario())
    L.an()
    k = next(f.geraet for f in L.konfig.fertig if f.geraet)
    neu = "switch.dose_umgezogen"
    L.schatten._dose_zu = lambda schluessel: neu if schluessel == k else schluessel
    L.hass.states.werte[neu] = _zustand("on")
    L.hass.states.werte[k] = _zustand("off")  # die alte Dose: jetzt ein anderes Geraet oder keins
    UHR.t = L.sz["start"]
    L.starten()
    s = L.schatten
    vorher = dict(s.quellen(UHR.t).dosen)
    UHR.t += 5
    L._dose(neu, "off")
    nachher = dict(s.quellen(UHR.t).dosen)
    check("Stufe 4e: die Dose eines umgezogenen Geraets wird beobachtet und unter seinem Schluessel gelesen, die alte nicht; ein Wechsel "
          "an der neuen Dose kommt an",
          s.bereit and vorher.get(k) == "on" and nachher.get(k) == "off" and neu not in vorher and neu in s._dosen and k not in s._dosen
          and s._dose_von.get(k) == neu, f"{vorher.get(k)} {nachher.get(k)} {sorted(s._dosen)[:6]}")
    L.ab_()
    L = Lauf(_fertig_szenario())
    L.an()
    UHR.t = L.sz["start"]
    L.starten()
    schluessel = [f.geraet for f in L.konfig.fertig if f.geraet] + [x.geraet for x in L.konfig.sperr if x.geraet]
    check("Stufe 4e: ohne Umzug (die Grundlage allein) ist die Dose der Schluessel selbst, wie in HAs Automationen",
          L.schatten.bereit and L.schatten._dose_von == {x: x for x in schluessel} and set(L.schatten._dosen) == set(schluessel),
          f"{len(L.schatten._dose_von)} {len(schluessel)}")
    L.ab_()


def teil_konfiguration():
    sonne = json.load(open(SONNE_JSON, encoding="utf-8"))
    check("Konfiguration: die beiden Automationen Sonne morgen werden an ihrem Aufbau erkannt, andere nicht",
          SGM.sonne_art(sonne["anbieten"]) == "anbieten" and SGM.sonne_art(sonne["knopf"]) == "knopf"
          and SGM.sonne_art({"variables": {"handys": []}, "triggers": [{"trigger": "time"}]}) is None and SGM.sonne_art(None) is None)
    warnungen = []
    so = SGM.sonne_aus_wortlaut("automation.foxplugs_sonne_morgen_waesche_und_spuelen_anbieten", sonne["anbieten"],
                                "automation.foxplugs_sonne_morgen_knopf", sonne["knopf"], warnungen)
    soll = GL.konfig_anlage().sonne
    check("Konfiguration: Sonne morgen aus dem Wortlaut ist genau die der Anlage (Handys, Personen, Geraete, Maschinen, Zeiten, Schwelle)",
          so == soll and warnungen == [], f"{so!r:.400} {warnungen}")
    anders = json.loads(json.dumps(sonne))
    anders["knopf"]["variables"]["alle_handys"] = ["notify.mobile_app_handy_1"]
    warnungen = []
    SGM.sonne_aus_wortlaut("a", anders["anbieten"], "k", anders["knopf"], warnungen)
    check("Konfiguration: verschiedene Handys in anbieten und Knopf sind eine Warnung (ohne Dienstnamen)",
          len(warnungen) == 1 and "mobile_app" not in warnungen[0], str(warnungen))
    k = GL.konfig_anlage()
    f, s = k.fertig[0], k.sperr[0]
    eingaben_f = {"geraet": f.geraet, "ansage": f.ansage, "tablets": list(f.tablets), "sprachdienst": f.sprachdienst, "ansage_ab": f.ansage_ab,
                  "ansage_bis": f.ansage_bis, "handy_text": f.handy_text, "programm_anhaengen": f.programm_anhaengen,
                  "ruecknahme_text": f.ruecknahme_text, "handys": list(f.handys)}
    eingaben_s = {"geraet": s.geraet, "titel": s.titel, "symbol": s.symbol, "farbe": s.farbe, "tag": s.basis, "merker": s.merker,
                  "handys": list(s.handys)}
    check("Konfiguration: Fertigmeldung und Sperrbildschirm aus HAs Eingaben (mit den Vorgaben des Blueprints) wie in der Anlage",
          SGM.fertig_aus_eingaben(f.automation, eingaben_f) == f
          and SGM.sperr_aus_eingaben(s.automation, eingaben_s, {"min": s.merker_min, "max": s.merker_max}) == s)
    check("Konfiguration: ohne Merker-Laenge gilt die von input_text (0 bis 100), sonst die des Merkers",
          SGM.sperr_aus_eingaben(s.automation, eingaben_s, None).merker_max == 100
          and SGM.sperr_aus_eingaben(s.automation, eingaben_s, {"min": 3, "max": 255}) == dataclasses.replace(s, merker_min=3, merker_max=255))
    leer = SGM.fertig_aus_eingaben("automation.x", {"geraet": "switch.x", "handys": ["notify.mobile_app_handy_1"]})
    v = M.Fertigmeldung("automation.x", "switch.x", ("notify.mobile_app_handy_1",))
    check("Konfiguration: fehlt eine Eingabe, gilt die Vorgabe (sonst die des Kerns), Texte bleiben Texte",
          leer == v and SGM.fertig_aus_eingaben("automation.x", {"geraet": "switch.x", "tablets": "media_player.a"}).tablets == ("media_player.a",))
    check("Konfiguration: der config_hash wie ha-mcp (sha256 des sortierten, kompakten JSON, 16 Zeichen)",
          SGM.config_hash({"b": 1, "a": [1, "ü"]}) == __import__("hashlib").sha256(b'{"a":[1,"\\u00fc"],"b":1}').hexdigest()[:16])
    check("Konfiguration: der Wortlaut vom 02.12. steht als Pruefsumme im Code, nicht als Text (Blueprints sha256, Automationen config_hash)",
          len(SGM.SHA_BLUEPRINTS) == 2 and all(len(v) == 64 for v in SGM.SHA_BLUEPRINTS.values())
          and SGM.SONNE_HASH == {"anbieten": "3192aee2f14902c6", "knopf": "0238034b2e46e17b"})
    quelltext = open(SGM.__file__, encoding="utf-8").read()
    check("Datenschutz: im Schatten steht kein Handy, kein Benutzer, keine Geraete-Kennung (nur die eigene Meldung des Betreibers nicht "
          "einmal die)", "mobile_app_" not in quelltext.replace("mobile_app_notification_action", "") and not __import__("re").search(r"\b[0-9a-f]{32}\b", quelltext))


def teil_konfiguration_ha_versionen():
    """04.12.2026: HA 2026.12.0 fuehrt die Blueprint-Eingaben als raw_blueprint_inputs (bis 2026.11 _blueprint_inputs). Auf der Anlage
    fand der Schatten danach 0 von 8 Automationen, still. konfiguration_aus_ha an nachgebauten Automationen beider Formen, ohne HA."""
    k = GL.konfig_anlage()
    f, s = k.fertig[0], k.sperr[0]
    eingaben = {
        SGM.BP_FERTIG: {"geraet": f.geraet, "ansage": f.ansage, "tablets": list(f.tablets), "sprachdienst": f.sprachdienst,
                        "ansage_ab": f.ansage_ab, "ansage_bis": f.ansage_bis, "handy_text": f.handy_text,
                        "programm_anhaengen": f.programm_anhaengen, "ruecknahme_text": f.ruecknahme_text, "handys": list(f.handys)},
        SGM.BP_SPERR: {"geraet": s.geraet, "titel": s.titel, "symbol": s.symbol, "farbe": s.farbe, "tag": s.basis, "merker": s.merker,
                       "handys": list(s.handys)}}

    class Automation:
        def __init__(self, eid, pfad, form):
            self.entity_id, self.raw_config = eid, {"triggers": [], "actions": []}
            self._pfad = pfad
            block = {"use_blueprint": {"path": pfad, "input": dict(eingaben[pfad])}}
            if form == "2026.12":
                self.raw_blueprint_inputs = block
            elif form == "2026.10":
                self._blueprint_inputs = block
            elif form == "nicht_geladen":  # wie HAs UnavailableAutomationEntity: ohne Eingaben und Blueprint, mit der Rohfassung
                self.raw_config = {"id": eid.split(".", 1)[1], "alias": eid, **block}
                self._pfad = None

        @property
        def referenced_blueprint(self):  # in HA beider Versionen oeffentlich (liest den Block unter seinem jeweiligen Namen)
            return self._pfad

    class Blueprints:
        async def async_inputs_from_config(self, bi):
            return types.SimpleNamespace(inputs_with_default=dict(bi["use_blueprint"]["input"]))

    def mit_ha(form, aus=(), mit_aus=False):
        hass = A.Hass(tempfile.mkdtemp(prefix="sgm_konfig_"))
        ents = [Automation(f.automation, SGM.BP_FERTIG, form), Automation(s.automation, SGM.BP_SPERR, form)]
        hass.data["automation"] = types.SimpleNamespace(entities=ents)
        for e in ents:
            hass.states.werte[e.entity_id] = A.Zustand("unavailable" if form == "nicht_geladen" else "off" if e.entity_id in aus else "on")
        neu = {}
        for name in ("homeassistant.components.automation", "homeassistant.components.automation.helpers"):
            if name not in sys.modules:
                neu[name] = sys.modules[name] = types.ModuleType(name)
        sys.modules["homeassistant.components.automation"].automations_with_blueprint = (
            lambda h, pfad: [e.entity_id for e in h.data["automation"].entities if e.referenced_blueprint == pfad])
        sys.modules["homeassistant.components.automation.helpers"].async_get_blueprints = lambda h: Blueprints()
        try:
            return asyncio.run(SGM.konfiguration_aus_ha(hass, mit_aus=mit_aus))
        finally:
            for name in neu:
                sys.modules.pop(name, None)

    for form in ("2026.12", "2026.10"):
        konfig, info = mit_ha(form)
        check(f"Konfiguration aus HA {form}: Fertigmeldung und Sperrbildschirm werden gelesen, wie in der Anlage",
              info["fertig"] == 1 and info["sperr"] == 1 and konfig.fertig == (f,) and konfig.sperr[0].automation == s.automation
              and not any("nicht lesbar" in w for w in info["warnungen"]), f"{info}")
    konfig, info = mit_ha("unbekannt")
    check("Konfiguration: kennt HA eine Automation des Blueprints, deren Eingaben der Schatten nicht findet, ist das eine Warnung je "
          "Automation und keine stille 0",
          info["fertig"] == 0 and info["sperr"] == 0 and sum("Blueprint-Eingaben nicht lesbar" in w for w in info["warnungen"]) == 2
          and any(w.startswith("keine Fertigmeldung und kein Sperrbildschirm") for w in info["warnungen"]), f"{info}")
    konfig, info = mit_ha("2026.12", aus=(f.automation,))
    check("Konfiguration: eine ausgeschaltete Automation des Blueprints fehlt und steht unter aus, ohne Warnung zu den Eingaben",
          info["fertig"] == 0 and info["sperr"] == 1 and info["aus"] == [f.automation]
          and not any("nicht lesbar" in w or w.startswith("keine Fertigmeldung") for w in info["warnungen"]), f"{info}")
    # Stufe 2d, Schritt 7 (10.12.2026): eine Automation der Blueprints, die HA nicht laden konnte (die Blueprint-Datei fehlt), fuehrt HA
    # als UnavailableAutomationEntity: nicht verfuegbar, ohne Blueprint-Eingaben, referenced_blueprint None, nur mit der Rohfassung
    konfig, info = mit_ha("nicht_geladen", mit_aus=True)
    check("Konfiguration: eine Automation der Blueprints, die HA nicht laden konnte (Blueprint fehlt), ist mit mit_aus unvollstaendig und "
          "je eine Warnung, nicht still weggelassen (seit Stufe 2d, Schritt 7: sonst kaeme eine halbe Einrichtung in FOXhomes Speicher)",
          info["fertig"] == 0 and info["sperr"] == 0 and info["unvollstaendig"] == [f.automation, s.automation]
          and info["aus"] == [f.automation, s.automation]
          and sum("Blueprint-Eingaben nicht lesbar" in w for w in info["warnungen"]) == 2, f"{info}")
    konfig, info = mit_ha("nicht_geladen")
    check("Konfiguration: ohne mit_aus (der Schatten) steht sie unter aus, ohne Warnung zu den Eingaben und nicht unvollstaendig",
          info["fertig"] == 0 and info["sperr"] == 0 and info["aus"] == [f.automation, s.automation] and not info["unvollstaendig"]
          and not any("nicht lesbar" in w for w in info["warnungen"]), f"{info}")


if not _pfad.OEFFENTLICH:  # der Wortlaut der Automationen der Anlage bleibt privat (Stufe 6c)
    teil_konfiguration()
teil_konfiguration_ha_versionen()
teil_gezielt()
teil_spaeter_wecker()
teil_dose_je_geraet()
if not _pfad.OEFFENTLICH:  # die Gegenprobe mit echten Zustaenden bleibt privat (Stufe 6c)
    teil_wiedergabe()
print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
