"""Die Teile eines Haushalts als Daten, rein und ohne Home Assistant (Stufe 4 der Gliederung, Schritt 4b, angelegt am 11.12.2026; Plan
docs/gliederung_plan_2026-12-08.md, Abschnitte 4 und 7 "Stufe 4"; ohne eigenes Ja auf die Freigabe des Betreibers vom 11.12.2026).

Ein Haushalt ist der Haupteintrag (was es im Haus genau einmal gibt) und seine Teile: Sonne und Speicher (beliebig viele, ohne eigenes
Geraet; FOXsun zeigt die Summen), Auto und Wallbox (hoechstens je eins; die Geraete FOXcar und FOXcar Box) und Geraete (je eins
"FOXdev <Name>"). Ab 4c sind die Teile HAs Untereintraege; bis dahin rechnet die Integration den Haushalt aus ihrem Bestand
(bestand.py). Der Kern kennt weiter keine Entitaet (Regel H16): Jede entity_id steht nur in den Daten eines Teils.

Aus den Teilen entsteht die Freigabeliste (`freigaben`): FOXhome ruft einen Dienst nur an einem Ziel, das ein Teil ihm zuweist, Zeile fuer
Zeile wie bis 4b die feste Liste in uebernahme.py (Domain, Dienst, Ziel; das Ziel ist die Entitaet, bei notify der Name des Dienstes, bei
persistent_notification die Kennung der Meldung, bei ocpp das Geraet der Box, bei FOXhomes Befehlsdienst der Schluessel des Geraets).
Was zu keinem Teil gehoert (die PV-Rechnung des Betreibers), reicht die Integration als `zusaetzlich` herein. Ein Ziel in der falschen
Domaene gibt nichts frei: lieber ein verweigerter Aufruf als ein Schalter, den kein Teil meint (`maengel` nennt es).

Die Zeilen der Geraete sind wie bisher getrennt: 5a (die Dose schalten, die Meldung "liess sich nicht starten") und 5b (die Meldungen und
der Befehlsdienst; Handy und Sprachdienst als Platzhalter, welche gelten, sagt die Einrichtung der Meldungen). Nur ihr Teil ruft sie. Die
Ziele der Box ruft nur der Teil 3b, er darf dazu die Handys. Die Geraete selbst kommen seit 4b, drittem Teil, aus FOXdevs Geraeteliste
(`geraete_aus_liste`, `mit_geraeten`): wer keine Geraete gemeldet hat, darf keine Dose. Was FOXhome am Auto nur liest (seit dem vierten
Teil `AUTO_GELESEN`, Rolle -> Domaene), gibt nichts frei; `maengel` prueft die Domaene. Ebenso seit dem fuenften Teil, was FOXhome im
Haupteintrag nur liest (`HAUPT_GELESEN`: Netzzaehler, Wetter, Aussentemperatur, Anwesenheit; den Strompreis liest der Verlauf, der
Kern kennt keinen Preis, H03), dazu der Pfad des Dashboards fuer die Links der Meldungen (`HAUPT_DASHBOARD`, `link`).

Seit 4c steht der Haushalt in HAs Eintrag (`eintrag_daten`, `untereintraege`, `haushalt_aus_eintrag`): der Haupteintrag in den Daten
des Eintrags, jedes Teil ein Untereintrag. Die Untereintraege der Geraete folgten FOXdevs Geraeteliste (`geraete_abgleich`).

Seit 4d, zweitem Teil, traegt die Einrichtung die Geraete: Der Dialog "Geraet" legt sie an und aendert sie (`geraet_pruefen`,
`geraet_teil`), FOXdevs Liste folgt den Untereintraegen (`liste_aus_geraeten`). Was FOXdev je Geraet sonst fuehrt (die Zyklusdauer von
Hand, "nur jetzt", die Voreinstellungen), bleibt je Geraet in der Liste.

Seit Stufe 4e, drittem Teil (16.12.2026, Ablage je Geraet): Jedes Geraet hat einen festen Schluessel (`geraet_schluessel`, in der
Kennung seines Teils; FOXdevs device_key), nach dem FOXdev seine Ablage ordnet. Die Dose ist nur noch, was FOXdev schaltet, und laesst
sich im Dialog aendern; Gelerntes, Programme, Zyklusdauer und Verlauf bleiben beim Geraet. Die Freigaben schalten die Dose und nennen
bei der Meldung "liess sich nicht starten" und beim Befehlsdienst den Schluessel. Bei jedem bisherigen Geraet ist der Schluessel seine
Dose von damals; ein neues bekommt seine Dose, ausser ein anderes traegt sie schon als Schluessel (`geraet_schluessel_neu`).

Seit 4d, drittem Teil, ist die Wallbox ein Dialog (`wallbox_pruefen`, `wallbox_teil`), und ihr Zugang (Adresse, Benutzer und Passwort
der eigenen Schnittstelle der Box) steht im Teil, unter eigenen Schluesseln ohne Marke (`BOX_ZUGANG`; die Optionen nannten sie nach der
Box, die Migration schreibt sie um). Ein Teil nennt ihn nie, auch nicht in seiner Darstellung (`Teil.__repr__`); die Diagnose schwaerzt ihn
nach dem Schluessel.

Seit 4d, fuenftem Teil, sind die Speicher Teile (`speicher_pruefen`, `speicher_teil`): je Speicher ein Untereintrag mit den Feldern der
Speicher-Einstellung (kern/speicher_eigenschaften), Kennung der Ladestand. Die Migration nimmt sie aus der Liste in den Optionen
(`speicher_aus_liste`). Im zweiten Abschnitt des fuenften Teils wird der Haupteintrag ein Dialog (`haupt_pruefen`, `haupt_daten`): HAs
"Neu konfigurieren" am Eintrag aendert seine Daten, ihr Format bleibt (Eintrag 1.5). Im dritten Abschnitt (Eintrag 1.6) kommen
Netzzaehler und Ladeziel der Speicher dazu: der Netzzaehler ist die Rolle NETZ, die die Karte schon las, das Ladeziel ein eigenes Feld
(`HAUPT_LADEZIEL`, `ladeziel`); mit Speichern braucht es den Netzzaehler.

Seit 4d, viertem Teil (Weg 1: nur "Neu konfigurieren"), aendert HAs "Neu konfigurieren" am Teil Auto Name, Modell, die
Quellen an Auto, Tracker und Handy und die Ziele, die FOXhome am Auto schaltet oder schreibt (`auto_pruefen`, `auto_teil`; bis Stufe
6f alles Pflicht). Den Rest des Teils (die Kennung der Meldung, die Helfer, Vorlagen und Merkzettel bis Stufe 5) fragt der Dialog nicht,
er bleibt. Seit Stufe 6f (15.12.2026) legt der Dialog ein Auto auch an (`auto_teil` ohne gespeichertes Teil); Pflicht sind seitdem nur
Name, Modell und der Ladestand aus der App (`AUTO_PFLICHT`), eine leere Rolle steht als None im Teil.

Seit Stufe 6g (15.12.2026) sind die Flaechen der Solarprognose Teile "Sonne" (`sonne_pruefen`, `sonne_teil`, `sonne_kennung`): je Flaeche
Leistung, Neigung, Ausrichtung und wahlweise das Fenster, in dem Sonne darauf faellt. `flaechen` gibt sie der Prognose im Format ihrer
Einstellung; ohne Teil "Sonne" rechnet die Prognose mit ihrer gespeicherten Einstellung wie bisher.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Dict, FrozenSet, Iterable, List, Mapping, Optional, Tuple

from . import speicher_eigenschaften as SE
from .ueberschuss import KLASSE as UEBERSCHUSS_KLASSE

# Die Arten der Teile (ab 4c die subentry_type der Untereintraege)
SONNE = "sonne"
SPEICHER = "speicher"
AUTO = "auto"
WALLBOX = "wallbox"
GERAET = "geraet"
ARTEN: Tuple[str, ...] = (SONNE, SPEICHER, AUTO, WALLBOX, GERAET)
HOECHSTENS = {AUTO: 1, WALLBOX: 1}

# Haupteintrag
HANDYS = "handys"  # die Namen der notify-Dienste der Handys (ohne "notify."): Meldungen von FOXcar, Box und PV-Rechnung
HAUPT_DASHBOARD = "dashboard"  # Text: der Pfad des Dashboards ("/<pfad>"); die Meldungen verlinken seine Ansichten (link)
# Seit 4d, fuenftem Teil, drittem Abschnitt (Eintrag 1.6): das Ladeziel der Speicher (Zahl in %, 0 bis 100; ohne gilt
# SE.VORGABE_LADEZIEL), bis 1.5 in den Optionen unter demselben Schluessel. Den Netzzaehler (NETZ, eine Rolle in HAUPT_GELESEN) liest ab
# 1.6 auch die Speicher-Einstellung, mit Speichern ist er Pflicht.
HAUPT_LADEZIEL = SE.OPT_LADEZIEL
NETZ = "netz_w"
# Seit 0.22.1 (18.12.2026): zaehlt der Netzzaehler den Bezug negativ (nachts im Minus), dreht FOXhome sein Vorzeichen um. Ein Schalter
# im Dialog Neu konfigurieren gleich unter der Netzleistung; gespeichert wird nur True (netz_umgedreht). Er gilt fuer die Netzleistung
# und ihre Phasen, beim Lesen (katalog.py -> kern/lesen.zahl: Karte, Aufnahme, Ueberschuss) und in der Bilanz (kern/haus_bilanz.py
# ueber die Speicher-Einstellung); die Zaehlerstaende (kWh) zaehlen ohne Vorzeichen.
NETZ_UMGEDREHT = "netz_umgedreht"
# Was FOXhome im Haupteintrag nur liest (seit 4b, fuenftem Teil), Rolle -> Domaene; die Rollen heissen wie im Katalog
HAUPT_GELESEN: Mapping[str, str] = MappingProxyType({
    # der Netzzaehler: Leistung (+ Bezug), je Phase, die Zaehlerstaende von Bezug und Einspeisung
    "netz_w": "sensor", "netz_l1_w": "sensor", "netz_l2_w": "sensor", "netz_l3_w": "sensor", "netz_bezug_kwh": "sensor",
    "netz_einspeisung_kwh": "sensor",
    # nur fuer die Karte: die Wetterlage, die Aussentemperatur, wer zu Hause ist
    "wetter": "weather", "aussen_c": "sensor", "anwesenheit": "person",
})

# Auto: Rolle -> entity_id (bzw. die Kennung einer Meldung in HA); die Rollen heissen wie in den Modulen, die sie lesen. Bis Stufe 5c2b
# (12.12.2026, Eintrag 1.7) standen hier auch die Ziele Waechter, Parkplatz (Breite, Laenge), km-Versatz, Lademodus und die zwei
# einmaligen Abfahrten: Helfer, die FOXhome schaltete oder schrieb. Seit 5c1 und 5c2a haelt FOXhome sie selbst (migration.SAAT_ROLLEN).
AUTO_KALENDER = "kalender"  # calendar: das Fahrtenbuch (Baustein 4a)
AUTO_MELDUNG = "meldung"  # Kennung der Meldung in HA "Fahrt ohne Ende" (4a)
# Seit 4b, viertem Teil (11.12.2026): Name und Modell (Texte in den Meldungen) und was FOXhome am Auto nur liest, Rolle -> Domaene: die
# Quellen und die Vorlagen von FOXcar. Die Rollen heissen wie in der Quellenweiche (quellenweiche.TAFEL) oder den Modulen, die sie lesen;
# wo zwei Module dasselbe Wort fuer Verschiedenes nehmen, mit Zusatz. Bis Stufe 5c2b (12.12.2026) auch die Helfer des Autos und Merkzettel
# (F6): die inneren Werte von 1, 2, 3a und 4a und die zwoelf Einstellungen. FOXhome haelt sie seit der Uebernahme im eigenen Speicher, die
# Einstellungen seit 5c1 als eigene Entitaeten; die Migration 1.6 -> 1.7 nimmt die Rollen aus dem Untereintrag (migration.nach_1_7).
AUTO_NAME = "name"  # Text: der Name des Autos in den Meldungen ("<name> laedt")
AUTO_MODELL = "modell"  # Text: das Modell in den Meldungen der 12-V-Batterie
AUTO_GELESEN: Mapping[str, str] = MappingProxyType({
    # das Auto (EU-Integration, Tibber), der Tracker, das Handy unterwegs
    "app": "sensor", "app_ladestatus": "sensor", "app_reichweite": "sensor", "tibber": "sensor", "auto_ziel": "sensor",
    "auto_laedt": "binary_sensor", "eu_km": "sensor", "tracker": "device_tracker", "bewegung": "binary_sensor",
    "zuendung": "binary_sensor", "tempo": "sensor", "bordspannung": "sensor", "km_stand": "sensor", "iphone": "device_tracker",
    "adresse": "sensor",
    # die Vorlagen der Ladestand-Schaetzung (Baustein 1)
    "ladestand": "sensor", "ladeart": "sensor", "vom_auto": "binary_sensor",
    # die Vorlagen von Anzeige und Meldungen (Baustein 2)
    "ladeziel": "sensor", "restladezeit": "sensor", "erreicht_um": "sensor",
    # die Vorlagen von Laden steuern (3a)
    "lp_start": "sensor", "vk_abfahrt": "sensor", "vk_status": "sensor", "vorklima_fenster": "binary_sensor", "nachladen_ziel": "sensor",
    "nachladen_kwh": "sensor",
})

# Wallbox: die Rollen wie im Kern der Box (schatten_box.QUELLEN)
BOX_ART = "art"
BOX_OCPP = "ocpp"  # heute die einzige Art: OCPP direkt an HA
BOX_GERAET = "geraet"  # das ocpp-Geraet (devid)
BOX_STATUS = "status"  # sensor: Status des Steckers
BOX_LEISTUNG = "leistung"  # sensor: Ladeleistung
BOX_STROM = "strom"  # sensor: Ladestrom
BOX_ZAEHLER = "zaehler"  # sensor: Zaehlerstand (kWh, steigt)
BOX_SITZUNG = "sitzung"  # sensor: geladen in dieser Sitzung
BOX_TRANSAKTION = "transaktion"  # sensor: Transaktion (0 = keine)
BOX_STOPPGRUND = "stoppgrund"  # sensor: Grund des letzten Ladeendes
BOX_SOC = "soc"  # sensor: Ladestand laut Box
BOX_MERKMALE = "merkmale"  # sensor: was die Box kann (SMART)
BOX_EINHEIT = "einheit"  # sensor: die Antwort der Box auf die Abfrage ihrer Einstellung (Einheit der Ladeleistung)
BOX_GELESEN: Tuple[str, ...] = (BOX_STATUS, BOX_LEISTUNG, BOX_STROM, BOX_ZAEHLER, BOX_SITZUNG, BOX_TRANSAKTION, BOX_STOPPGRUND, BOX_SOC,
                                BOX_MERKMALE, BOX_EINHEIT)  # die Rollen, die FOXhome an der Box nur liest (alle sensor)
BOX_LADEN = "laden_schalter"  # switch: Laden an/aus
BOX_VERFUEGBAR = "verfuegbar_schalter"  # switch: Verfuegbarkeit
BOX_FREIGABE = "freigabe"  # input_boolean: die Anzeige der Ladefreigabe

# Geraet
GERAET_DOSE = "dose"  # switch: die Steckdose, die FOXdev schaltet (seit Stufe 4e, drittem Teil, im Dialog aenderbar)
GERAET_LEISTUNG = "leistung"  # sensor: der Leistungsmesser an der Dose
GERAET_KLASSE = "klasse"  # die Klasse in FOXdevs Liste (prueft der Kern der Geraete)
GERAET_NAME = "name"  # nur im Dialog (4d): der Name, im Untereintrag sein Titel, in FOXdevs Liste "name"
GERAET_VORSATZ = "geraet_"  # die Kennung eines Geraets (unique_id seines Untereintrags) ist dieser Vorsatz und sein Schluessel
GERAET_SCHLUESSEL = "device_key"  # Stufe 4e: der Schluessel in FOXdevs Liste (fest; ordnet die Ablage, die Dose schaltet)

# Feste Namen der Zeilen der Geraete (wie FOXplugs und seine 10 Automationen; keine Entitaet eines Haushalts)
MELDUNG_STARTFEHLER = "foxplugs_start_failed_"  # + der Schluessel des Geraets: die Meldung "liess sich nicht starten"
BEFEHLSDIENST = ("foxhome", "foxplugs_befehl")  # FOXhomes eigener Befehlsdienst der Geraete, Ziel ist der Schluessel des Geraets
PLATZHALTER_HANDY = "<handy der geraete>"  # ein Handy aus der Einrichtung der Meldungen der Geraete
PLATZHALTER_SPRACHDIENST = "<sprachdienst der geraete>"  # der Sprachdienst der Ansage (mit den Tablets)

Zeile = Tuple[str, str, str]


def _nur_lesen(daten: Optional[Mapping[str, Any]]) -> Mapping[str, Any]:
    return MappingProxyType(dict(daten or {}))


@dataclass(frozen=True)
class Teil:
    """Ein Teil des Haushalts: Art, feste Kennung (ab 4c die unique_id des Untereintrags), Titel und Daten (Rolle -> Wert)."""

    art: str
    kennung: str
    titel: str
    daten: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))

    def __post_init__(self) -> None:
        object.__setattr__(self, "daten", _nur_lesen(self.daten))

    def __repr__(self) -> str:
        """Seit 4d, drittem Teil: ohne den Wert des Zugangs der Box (BOX_ZUGANG), damit ein Teil im Protokoll oder in einer Ausnahme
        ihn nie nennt."""
        daten = {k: (VERDECKT if k in BOX_ZUGANG and v else v) for k, v in self.daten.items()}
        return f"Teil(art={self.art!r}, kennung={self.kennung!r}, titel={self.titel!r}, daten={daten!r})"


@dataclass(frozen=True)
class Haushalt:
    """Der Haupteintrag (haupt) und die Teile, in ihrer Reihenfolge."""

    haupt: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    teile: Tuple[Teil, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "haupt", _nur_lesen(self.haupt))
        object.__setattr__(self, "teile", tuple(self.teile))

    def von(self, art: str) -> Tuple[Teil, ...]:
        return tuple(t for t in self.teile if t.art == art)

    def eins(self, art: str) -> Optional[Teil]:
        """Das erste Teil dieser Art (Auto und Wallbox gibt es hoechstens einmal), sonst None."""
        alle = self.von(art)
        return alle[0] if alle else None


@dataclass(frozen=True)
class Freigaben:
    """Was FOXhome rufen darf: alle Zeilen, die nur fuer 5a und nur fuer 5b, die Ziele der Box (nur 3b), was 3b rufen darf, die Handys."""

    erlaubt: FrozenSet[Zeile]
    nur_5a: FrozenSet[Zeile]
    nur_5b: FrozenSet[Zeile]
    box_ziele: FrozenSet[str]
    ziele_3b: FrozenSet[str]
    handys: Tuple[str, ...]


def domaene(entity_id: Any) -> Optional[str]:
    """Die Domaene einer entity_id ("switch" aus "switch.dose"), sonst None (kein Text, kein Punkt, leer davor oder danach, Leerzeichen,
    Komma)."""
    if not isinstance(entity_id, str) or entity_id != entity_id.strip() or "," in entity_id or " " in entity_id:
        return None
    teile = entity_id.split(".")
    if len(teile) != 2 or not teile[0] or not teile[1]:
        return None
    return teile[0]


def _in(entity_id: Any, erwartet: str) -> bool:
    return domaene(entity_id) == erwartet


def _kennung(wert: Any) -> bool:
    """Ein Name ohne Punkt und ohne Leerzeichen (notify-Dienst, Kennung einer Meldung, ocpp-Geraet)."""
    return isinstance(wert, str) and bool(wert) and wert == wert.strip() and "." not in wert and " " not in wert and "," not in wert


def _pfad(wert: Any) -> bool:
    """Ein Pfad in HA: beginnt mit "/", hat mehr als das und kein Leerzeichen."""
    return isinstance(wert, str) and wert.startswith("/") and len(wert.rstrip("/")) > 1 and not any(z.isspace() for z in wert)


def link(pfad: str, ansicht: str) -> str:
    """Der Link einer Ansicht des Dashboards fuer data.url der Meldungen: "<pfad>/<ansicht>" (seit 4b, fuenftem Teil)."""
    return f"{pfad.rstrip('/')}/{ansicht}"


# Stufe 4c, dritter Teil (11.12.2026): so lesen die Leser den Haushalt der Einrichtung (Ausfuehrer.haushalt)
def daten(h: Haushalt, art: str) -> Mapping[str, Any]:
    """Die Daten des (ersten) Teils dieser Art; gibt es das Teil nicht, leer."""
    t = h.eins(art)
    return t.daten if t is not None else MappingProxyType({})


def handy(h: Haushalt) -> Optional[str]:
    """Das Handy, an das FOXcar, die Box und die PV-Rechnung melden: das erste im Haupteintrag (notify-Dienst ohne "notify."), sonst
    None."""
    handys = h.haupt.get(HANDYS) or ()
    return handys[0] if handys else None


def ansicht(h: Haushalt, name: str) -> Optional[str]:
    """Der Link einer Ansicht des Dashboards im Haupteintrag (link); ohne Pfad None (dann bleibt die Vorgabe der Meldung)."""
    pfad = h.haupt.get(HAUPT_DASHBOARD)
    return link(pfad, name) if pfad else None


# Was ein Ziel sein muss, je Art und Rolle (fuer freigaben und maengel)
# Stufe 5c2b (12.12.2026): am Auto nur noch der Kalender. Waechter, Parkplatz, km-Versatz, Lademodus und die zwei einmaligen Abfahrten
# fielen weg: FOXhome setzt sie seit 5c1 und 5c2a im eigenen Speicher und ruft dafuer keinen Dienst mehr.
_AUTO_ZIELE: Tuple[Tuple[str, str, str, str], ...] = (
    # (Rolle, Domaene, Domain des Dienstes, Dienst)
    (AUTO_KALENDER, "calendar", "calendar", "create_event"),
)
_BOX_ZIELE: Tuple[Tuple[str, str], ...] = ((BOX_LADEN, "switch"), (BOX_VERFUEGBAR, "switch"), (BOX_FREIGABE, "input_boolean"))


def maengel(h: Haushalt) -> List[str]:
    """Was an diesem Haushalt nicht stimmt, als Saetze (leer: alles gut). Gibt nichts frei und wirft nicht: Ein Ziel in der falschen
    Domaene laesst `freigaben` weg, ein zweites Auto oder eine zweite Wallbox bleiben unbeachtet."""
    aus: List[str] = []
    kennungen = [t.kennung for t in h.teile]
    for k in sorted({k for k in kennungen if kennungen.count(k) > 1}):
        aus.append(f"Kennung doppelt: {k}")
    for t in h.teile:
        if t.art not in ARTEN:
            aus.append(f"unbekannte Art: {t.art} ({t.kennung})")
    for art, grenze in HOECHSTENS.items():
        if len(h.von(art)) > grenze:
            aus.append(f"mehr als {grenze} {art}: es gilt das erste")
    for n in h.haupt.get(HANDYS) or ():
        if not _kennung(n):
            aus.append(f"Handy kein notify-Dienst: {n!r}")
    for rolle, dom in HAUPT_GELESEN.items():
        wert = h.haupt.get(rolle)
        if wert is not None and not _in(wert, dom):
            aus.append(f"Haupteintrag {rolle}: keine {dom}-Entitaet: {wert!r}")
    if h.haupt.get(HAUPT_DASHBOARD) is not None and not _pfad(h.haupt.get(HAUPT_DASHBOARD)):
        aus.append(f"Haupteintrag {HAUPT_DASHBOARD}: kein Pfad: {h.haupt.get(HAUPT_DASHBOARD)!r}")
    if h.haupt.get(HAUPT_LADEZIEL) is not None and ladeziel(h.haupt.get(HAUPT_LADEZIEL)) is None:
        aus.append(f"Haupteintrag {HAUPT_LADEZIEL}: keine Zahl von 0 bis 100: {h.haupt.get(HAUPT_LADEZIEL)!r}")
    auto = h.eins(AUTO)
    if auto is not None:
        for rolle, dom, _d, _s in _AUTO_ZIELE:
            wert = auto.daten.get(rolle)
            if wert is not None and not _in(wert, dom):
                aus.append(f"Auto {rolle}: keine {dom}-Entitaet: {wert!r}")
        if auto.daten.get(AUTO_MELDUNG) is not None and not _kennung(auto.daten.get(AUTO_MELDUNG)):
            aus.append(f"Auto {AUTO_MELDUNG}: keine Kennung: {auto.daten.get(AUTO_MELDUNG)!r}")
        for rolle, dom in AUTO_GELESEN.items():
            wert = auto.daten.get(rolle)
            if wert is not None and not _in(wert, dom):
                aus.append(f"Auto {rolle}: keine {dom}-Entitaet: {wert!r}")
        for rolle in (AUTO_NAME, AUTO_MODELL):
            wert = auto.daten.get(rolle)
            if wert is not None and not (isinstance(wert, str) and wert.strip()):
                aus.append(f"Auto {rolle}: kein Text: {wert!r}")
    box = h.eins(WALLBOX)
    if box is not None:
        if box.daten.get(BOX_ART, BOX_OCPP) != BOX_OCPP:
            aus.append(f"Wallbox: unbekannte Art {box.daten.get(BOX_ART)!r}")
        if box.daten.get(BOX_GERAET) is not None and not _kennung(box.daten.get(BOX_GERAET)):
            aus.append(f"Wallbox {BOX_GERAET}: keine Kennung: {box.daten.get(BOX_GERAET)!r}")
        for rolle, dom in _BOX_ZIELE + tuple((r, "sensor") for r in BOX_GELESEN):
            wert = box.daten.get(rolle)
            if wert is not None and not _in(wert, dom):
                aus.append(f"Wallbox {rolle}: keine {dom}-Entitaet: {wert!r}")
    dosen: List[str] = []
    for g in h.von(GERAET):
        dose = g.daten.get(GERAET_DOSE)
        if not _in(dose, "switch"):
            aus.append(f"Geraet {g.kennung}: Dose keine switch-Entitaet: {dose!r}")
        elif dose in dosen:
            aus.append(f"Dose doppelt: {dose}")
        else:
            dosen.append(dose)
        leistung = g.daten.get(GERAET_LEISTUNG)
        if leistung is not None and not _in(leistung, "sensor"):
            aus.append(f"Geraet {g.kennung}: Leistung keine sensor-Entitaet: {leistung!r}")
    for s in h.von(SPEICHER):  # Stufe 4d, fuenfter Teil
        if not _in(s.daten.get(SPEICHER_LADESTAND), "sensor"):
            aus.append(f"Speicher {s.kennung}: Ladestand keine sensor-Entitaet: {s.daten.get(SPEICHER_LADESTAND)!r}")
    for s in h.von(SONNE):  # Stufe 6g: die Pflichtfelder einer Flaeche
        for feld in SONNE_PFLICHT:
            if not _im_bereich(s.daten.get(feld), feld):
                kleinste, groesste = SONNE_GRENZEN[feld]
                aus.append(f"Sonne {s.kennung}: {feld} keine Zahl von {kleinste:g} bis {groesste:g}: {s.daten.get(feld)!r}")
    return aus


def geraete_aus_liste(geraete: Iterable[Any]) -> Tuple[Teil, ...]:
    """Die Teile der Geraete aus FOXdevs Geraeteliste, in ihrer Reihenfolge (je Eintrag name, switch_entity_id, power_entity_id und
    profile, wie kern/geraete._parse_foxplugs_devices sie liefert, seit Stufe 4e dazu device_key). Kennung "geraet_" und der Schluessel
    des Geraets (device_key; ohne ihn die Dose, wie bisher), Titel der Name (ohne Namen die Dose). Ein Eintrag ohne Dose bleibt liegen;
    was sonst nicht stimmt, nennt maengel."""
    teile: List[Teil] = []
    for g in geraete:
        if not isinstance(g, Mapping):
            continue
        dose = g.get("switch_entity_id")
        if not isinstance(dose, str) or not dose:
            continue
        daten = {GERAET_DOSE: dose}
        for rolle, schluessel in ((GERAET_LEISTUNG, "power_entity_id"), (GERAET_KLASSE, "profile")):
            if g.get(schluessel):
                daten[rolle] = g[schluessel]
        fest = g.get(GERAET_SCHLUESSEL)
        fest = fest.strip() if isinstance(fest, str) and fest.strip() else dose  # Stufe 4e: der feste Schluessel, ohne ihn die Dose
        teile.append(Teil(GERAET, geraet_kennung(fest), str(g.get("name") or "").strip() or dose, daten))
    return tuple(teile)


def mit_geraeten(h: Haushalt, geraete: Iterable[Teil]) -> Haushalt:
    """Derselbe Haushalt mit diesen Geraeten statt seiner bisherigen; die anderen Teile bleiben vorn in ihrer Reihenfolge. Ein Teil
    anderer Art unter `geraete` bleibt liegen."""
    return Haushalt(haupt=h.haupt, teile=tuple(t for t in h.teile if t.art != GERAET) + tuple(t for t in geraete if t.art == GERAET))


# Stufe 4c (11.12.2026): der Haushalt in HAs Eintrag (Eintragsversion 1.2). Der Haupteintrag steht in den Daten des Eintrags (Rolle ->
# Wert; die Handys in JSON als Liste), jedes Teil ist ein Untereintrag: subentry_type die Art, unique_id die Kennung, title der Titel,
# data die Daten. Die Geraete folgen FOXdevs Geraeteliste (geraete_abgleich), bis die Einrichtung sie selbst traegt (4d).


def eintrag_daten(h: Haushalt) -> Dict[str, Any]:
    """Die Daten des Haupteintrags, wie HA sie speichert (Tupel als Listen)."""
    return {rolle: list(wert) if isinstance(wert, tuple) else wert for rolle, wert in h.haupt.items()}


def untereintraege(h: Haushalt) -> Tuple[Teil, ...]:
    """Die Teile, die Untereintraege werden, in ihrer Reihenfolge: nur bekannte Arten mit Kennung, von Auto und Wallbox nur das erste
    (HOECHSTENS) und jede Kennung nur einmal, die erste (HA lehnt zwei Untereintraege mit derselben unique_id ab)."""
    aus: List[Teil] = []
    for t in h.teile:
        if t.art not in ARTEN or not isinstance(t.kennung, str) or not t.kennung.strip():
            continue
        if any(a.kennung == t.kennung for a in aus):
            continue
        if t.art in HOECHSTENS and sum(a.art == t.art for a in aus) >= HOECHSTENS[t.art]:
            continue
        aus.append(t)
    return tuple(aus)


def haushalt_aus_eintrag(daten: Optional[Mapping[str, Any]], untereintraege: Iterable[Any]) -> Haushalt:
    """Der Haushalt aus HAs Eintrag: der Haupteintrag aus seinen Daten (die Handys als Tupel), die Teile aus den Untereintraegen (wie HAs
    ConfigSubentry: subentry_type, unique_id, title, data) in ihrer Reihenfolge. Unbekannte Arten und Untereintraege ohne Kennung
    bleiben liegen; was sonst nicht stimmt, nennt maengel."""
    haupt = {rolle: tuple(wert) if rolle == HANDYS and isinstance(wert, list) else wert for rolle, wert in dict(daten or {}).items()}
    teile: List[Teil] = []
    for u in untereintraege:
        art, kennung = getattr(u, "subentry_type", None), getattr(u, "unique_id", None)
        if art not in ARTEN or not isinstance(kennung, str) or not kennung.strip():
            continue
        teile.append(Teil(art, kennung, str(getattr(u, "title", None) or ""), dict(getattr(u, "data", None) or {})))
    return Haushalt(haupt=haupt, teile=tuple(teile))


def geraete_abgleich(vorhanden: Iterable[Teil], soll: Iterable[Teil]) -> Tuple[Tuple[Teil, ...], Tuple[Teil, ...], Tuple[str, ...]]:
    """Was an den Untereintraegen der Geraete zu tun ist, damit sie FOXdevs Geraeteliste folgen (soll, etwa aus geraete_aus_liste):
    (dazu, aendern, weg). dazu: die Geraete der Liste ohne Untereintrag; aendern: die, deren Titel oder Daten anders sind (Titel und
    Daten aus der Liste); weg: die Kennungen der Untereintraege, die die Liste nicht nennt. Nur Geraete; je Kennung zaehlt die erste."""
    ist: Dict[str, Teil] = {}
    for t in vorhanden:
        if t.art == GERAET:
            ist.setdefault(t.kennung, t)
    gewollt: Dict[str, Teil] = {}
    for t in soll:
        if t.art == GERAET:
            gewollt.setdefault(t.kennung, t)
    dazu = tuple(t for k, t in gewollt.items() if k not in ist)
    aendern = tuple(t for k, t in gewollt.items() if k in ist and (ist[k].titel != t.titel or dict(ist[k].daten) != dict(t.daten)))
    weg = tuple(k for k in ist if k not in gewollt)
    return dazu, aendern, weg


def freigaben(h: Haushalt, zusaetzlich: Iterable[Zeile] = ()) -> Freigaben:
    """Die Freigabeliste aus den Teilen (und den Zeilen, die zu keinem Teil gehoeren). Nur gueltige Ziele; von Auto und Wallbox nur das
    erste; eine Dose nur einmal."""
    zeilen = set(zusaetzlich)
    handys = tuple(dict.fromkeys(n for n in (h.haupt.get(HANDYS) or ()) if _kennung(n)))
    zeilen.update(("notify", n, n) for n in handys)
    auto = h.eins(AUTO)
    if auto is not None:
        for rolle, dom, d, s in _AUTO_ZIELE:
            if _in(auto.daten.get(rolle), dom):
                zeilen.add((d, s, auto.daten[rolle]))
        if _kennung(auto.daten.get(AUTO_MELDUNG)):
            zeilen.add(("persistent_notification", "create", auto.daten[AUTO_MELDUNG]))
    box_ziele = set()
    box = h.eins(WALLBOX)
    if box is not None and box.daten.get(BOX_ART, BOX_OCPP) == BOX_OCPP:
        if _kennung(box.daten.get(BOX_GERAET)):
            zeilen.add(("ocpp", "set_charge_rate", box.daten[BOX_GERAET]))
            box_ziele.add(box.daten[BOX_GERAET])
        for rolle, dom in _BOX_ZIELE:
            eid = box.daten.get(rolle)
            if _in(eid, dom):
                zeilen.update(((dom, "turn_on", eid), (dom, "turn_off", eid)))
                box_ziele.add(eid)
    nur_5a, nur_5b = set(), set()
    for g in h.von(GERAET):
        dose = g.daten.get(GERAET_DOSE)
        if not _in(dose, "switch"):
            continue  # eine Dose zweimal gibt dieselben Zeilen (Mengen)
        # Stufe 4e: geschaltet wird die Dose; die Meldung und der Befehlsdienst nennen das Geraet mit seinem Schluessel (device_key), der
        # nach einem Umzug auf eine andere Dose bleibt (bis dahin war er die Dose)
        fest = geraet_schluessel(g.kennung, g.daten) or dose
        nur_5a.update((("switch", "turn_on", dose), ("switch", "turn_off", dose),
                       ("persistent_notification", "create", MELDUNG_STARTFEHLER + fest)))
        nur_5b.add((*BEFEHLSDIENST, fest))
    if nur_5b:
        nur_5b.update((("notify", PLATZHALTER_HANDY, PLATZHALTER_HANDY), ("tts", "speak", PLATZHALTER_SPRACHDIENST)))
    return Freigaben(erlaubt=frozenset(zeilen | nur_5a | nur_5b), nur_5a=frozenset(nur_5a), nur_5b=frozenset(nur_5b),
                     box_ziele=frozenset(box_ziele), ziele_3b=frozenset(box_ziele | set(handys)), handys=handys)


def zusammenfassung(f: Freigaben) -> dict:
    """Die Freigaben als Zahlen und Pruefsumme (die Zeilen selbst nennen Entitaeten des Haushalts): fuer das Lesesystem, damit nach
    jedem Start zu sehen ist, dass Bestand und Geraeteliste dieselben Zeilen geben. Die Pruefsumme haengt an jeder Zeile, nicht an
    ihrer Reihenfolge."""
    zeilen = sorted(f.erlaubt)
    return {"zeilen": len(zeilen), "5a": len(f.nur_5a), "5b": len(f.nur_5b), "box": len(f.box_ziele),
            "pruefsumme": hashlib.sha256(json.dumps(zeilen).encode("utf-8")).hexdigest()[:16]}


# Stufe 4d, zweiter Teil (11.12.2026): die Einrichtung traegt die Geraete. Der Dialog "Geraet" prueft hier, was eingegeben wurde, und
# FOXdevs Liste folgt den Untereintraegen der Geraete.
# Stufe 4e, dritter Teil (16.12.2026, Ablage je Geraet): FOXdev ordnet seine Ablage (Gelerntes, Programme, Zyklusdauer, Verlauf) nach
# dem Schluessel des Geraets, nicht nach seiner Dose. Der Schluessel steckt fest in der Kennung des Teils ("geraet_" und der
# Schluessel), vergeben beim Anlegen: die Dose von damals (so bei jedem bisherigen Geraet; FOXdevs Zeilen, die unique_id der
# Zyklusdauer und die Meldungen tragen ihn schon), oder "geraet_" und eine Zahl, wenn ein anderes Geraet diese Dose als Schluessel
# traegt. Zieht ein Geraet um, aendert der Dialog nur die Dose; Kennung und Schluessel bleiben.
def geraet_kennung(schluessel: str) -> str:
    """Die feste Kennung eines Geraets (die unique_id seines Untereintrags): "geraet_" und sein Schluessel (bei bisherigen Geraeten
    die Dose)."""
    return f"{GERAET_VORSATZ}{schluessel}"


def geraet_schluessel(kennung: Any, daten: Optional[Mapping[str, Any]] = None) -> Optional[str]:
    """Stufe 4e: der Schluessel eines Geraets (device_key in FOXdevs Liste und Ablage) aus der Kennung seines Teils, nie aus der Dose von
    heute. Ohne Kennung dieser Form ("geraet_" und etwas) die Dose der Daten wie bisher, ohne Dose None."""
    if isinstance(kennung, str) and kennung.startswith(GERAET_VORSATZ) and len(kennung) > len(GERAET_VORSATZ):
        return kennung[len(GERAET_VORSATZ):]
    dose = (daten or {}).get(GERAET_DOSE)
    return dose if isinstance(dose, str) and dose else None


def geraet_schluessel_neu(dose: str, andere: Iterable[Teil]) -> str:
    """Stufe 4e: der Schluessel eines neuen Geraets: seine Dose, wie bisher (dann bleiben FOXdevs Zeilen und die unique_id der Zyklusdauer
    in der Form von bisher, und die Karte findet den Zaehler der Dose ueber ihn). Traegt ein anderes Geraet die Dose schon als Schluessel
    (es zog von ihr weg), "geraet_" und die kleinste Zahl ab 1, die keins traegt; sonst teilten sich zwei Geraete Kennung und Ablage."""
    vergeben = {geraet_schluessel(t.kennung, t.daten) for t in andere if t.art == GERAET}
    if dose not in vergeben:
        return dose
    nummer = 1
    while f"{GERAET_VORSATZ}{nummer}" in vergeben:
        nummer += 1
    return f"{GERAET_VORSATZ}{nummer}"


def listen_schluessel(eintrag: Any) -> Optional[str]:
    """Stufe 4e: der Schluessel eines Eintrags in FOXdevs Liste, wie sie gespeichert ist, so wie der Kern der Geraete ihn liest
    (kern/geraete._parse_foxplugs_devices, dann device_key_for): device_key ohne Rand, ohne ihn die Dose ohne Rand (in bisherigen
    Listen und in denen von set_foxplugs); sonst None."""
    if not isinstance(eintrag, Mapping):
        return None
    fest = eintrag.get(GERAET_SCHLUESSEL)
    if isinstance(fest, str) and fest.strip():
        return fest.strip()
    return str(eintrag.get("switch_entity_id") or "").strip() or None


def geraet_pruefen(eingabe: Mapping[str, Any], andere: Iterable[Teil], klassen: Iterable[str]) -> Dict[str, str]:
    """Was an einer Eingabe des Dialogs "Geraet" nicht stimmt, je Feld als Schluessel des Fehlertexts (leer: gut). andere: die anderen
    Teile des Haushalts (nur Geraete zaehlen; beim Aendern ohne das geaenderte), klassen: die Klassen, die FOXdev kennt. Ein Name gilt
    ohne Leerzeichen am Rand und ohne Gross- und Kleinschreibung: zweimal "Trockner" waeren zwei Geraete "FOXdev Trockner"."""
    fehler: Dict[str, str] = {}
    geraete = [t for t in andere if t.art == GERAET]
    name = eingabe.get(GERAET_NAME)
    name = name.strip() if isinstance(name, str) else ""
    if not name:
        fehler[GERAET_NAME] = "name_fehlt"
    elif any(str(t.titel).strip().casefold() == name.casefold() for t in geraete):
        fehler[GERAET_NAME] = "name_vergeben"
    dose = eingabe.get(GERAET_DOSE)
    if not _in(dose, "switch"):
        fehler[GERAET_DOSE] = "keine_dose"
    elif any(t.daten.get(GERAET_DOSE) == dose for t in geraete):
        fehler[GERAET_DOSE] = "dose_vergeben"
    # Seit 0.21.0: ein Ueberschussgeraet (Waermepumpe, Heizung) schaltet FOXdev nach der Wahl, nicht nach Programmen; sein
    # Leistungsmesser ist frei (mit ihm lernt es den Bedarf). Ist einer genannt, muss er ein Sensor sein.
    leistung = eingabe.get(GERAET_LEISTUNG)
    if not _in(leistung, "sensor") and (eingabe.get(GERAET_KLASSE) != UEBERSCHUSS_KLASSE or leistung not in (None, "")):
        fehler[GERAET_LEISTUNG] = "keine_leistung"
    if eingabe.get(GERAET_KLASSE) not in set(klassen):
        fehler[GERAET_KLASSE] = "keine_klasse"
    return fehler


def geraet_teil(eingabe: Mapping[str, Any], andere: Iterable[Teil] = ()) -> Teil:
    """Das Teil eines Geraets aus einer geprueften Eingabe des Dialogs: Kennung aus dem Schluessel eines neuen Geraets
    (geraet_schluessel_neu; andere: die anderen Teile des Haushalts, seit Stufe 4e), Titel der Name (ohne Rand), Daten Dose,
    Leistungsmesser und Klasse. Beim Aendern zaehlen nur Titel und Daten: die Kennung des Untereintrags bleibt, auch mit einer anderen
    Dose."""
    dose = str(eingabe[GERAET_DOSE])
    daten = {GERAET_DOSE: dose, GERAET_LEISTUNG: str(eingabe.get(GERAET_LEISTUNG) or ""), GERAET_KLASSE: str(eingabe[GERAET_KLASSE])}
    if not daten[GERAET_LEISTUNG]:
        del daten[GERAET_LEISTUNG]  # seit 0.21.0: ein Ueberschussgeraet ohne Leistungsmesser
    return Teil(GERAET, geraet_kennung(geraet_schluessel_neu(dose, andere)), str(eingabe[GERAET_NAME]).strip(), daten)


def liste_aus_geraeten(geraete: Iterable[Teil], liste: Any) -> List[Dict[str, Any]]:
    """FOXdevs Geraeteliste aus den Geraeten der Einrichtung, in ihrer Reihenfolge: Name (der Titel), Dose, Leistungsmesser und Klasse
    aus dem Teil, seit Stufe 4e dazu der Schluessel des Geraets (device_key, aus seiner Kennung); alles andere je Schluessel aus der
    bisherigen Liste (liste: FOXdevs Liste, wie sie gespeichert ist, als Liste von dicts; ein Eintrag ohne device_key hat die Dose als
    Schluessel, listen_schluessel). So bleibt beim Umzug auf eine andere Dose, was FOXdev je Geraet fuehrt, und eine bisherige Liste
    bekommt genau einmal je Geraet den Schluessel dazu. Was die bisherige Liste ohne Geraet der Einrichtung nennt, faellt weg; ein Geraet
    ohne Dose, mit einer Dose oder einem Schluessel, die schon vorkamen, auch."""
    alt: Dict[str, Mapping[str, Any]] = {}
    for g in liste if isinstance(liste, (list, tuple)) else ():
        schluessel = listen_schluessel(g)
        if schluessel is not None:
            alt.setdefault(schluessel, g)
    aus: List[Dict[str, Any]] = []
    for t in geraete:
        dose = t.daten.get(GERAET_DOSE) if t.art == GERAET else None
        fest = geraet_schluessel(t.kennung, t.daten) if dose else None
        if not isinstance(dose, str) or not dose or any(g["switch_entity_id"] == dose for g in aus):
            continue
        if any(g[GERAET_SCHLUESSEL] == fest for g in aus):  # Stufe 4e: ein Schluessel zweimal (zwei Untereintraege, eine Kennung)
            continue
        g = dict(alt.get(fest) or {})
        g.update({"name": str(t.titel), "switch_entity_id": dose, "power_entity_id": str(t.daten.get(GERAET_LEISTUNG) or ""),
                  "profile": str(t.daten.get(GERAET_KLASSE) or ""), GERAET_SCHLUESSEL: fest})
        aus.append(g)
    return aus


# Stufe 4d, dritter Teil (11.12.2026): die Wallbox als Dialog, ihr Zugang im Teil. Die Schluessel des Zugangs tragen keine Marke (die
# Optionen nannten sie nach der Box; migration.ZUGANG_DER_OPTIONEN ordnet sie zu), die Kennung und der Titel sind dieselben wie seit 4c.
BOX_ADRESSE = "zugang_adresse"  # Text: Adresse der eigenen Schnittstelle der Box (Host oder IP, ohne Leerzeichen)
BOX_BENUTZER = "zugang_benutzer"  # Text: Benutzer; leer gilt der der Box (const.ELLI_BENUTZER_STANDARD)
BOX_PASSWORT = "zugang_passwort"  # Text: Passwort; steht nie in einem Formular, einem Protokoll oder der Diagnose
BOX_ZUGANG: Tuple[str, ...] = (BOX_ADRESSE, BOX_BENUTZER, BOX_PASSWORT)
VERDECKT = "**********"
BOX_KENNUNG = "wallbox"
BOX_TITEL = "FOXcar Box"
# Was der Dialog "Wallbox" fragt, Rolle -> Domaene, in dieser Reihenfolge. Die Art ist fest OCPP (BOX_OCPP), der Dialog fragt sie nicht.
# Pflicht ist alles, was FOXhome ohne Rueckfall liest (die Schatten lesen es mit box[...]: schatten.py, schatten_box.py,
# schatten_laden.py, schatten_fahrtenbuch.py, schatten_meldungen.py); frei sind nur Strom, Sitzung, Stoppgrund und SoC, die der Katalog
# mit get liest (tests/test_dialog_wallbox.py ruft die Schatten mit einer Wallbox aus genau den Pflichtfeldern).
BOX_ROLLEN: Tuple[Tuple[str, str], ...] = _BOX_ZIELE[:2] + tuple((r, "sensor") for r in BOX_GELESEN) + _BOX_ZIELE[2:]
BOX_PFLICHT: FrozenSet[str] = frozenset((BOX_GERAET, BOX_STATUS, BOX_LADEN, BOX_VERFUEGBAR, BOX_FREIGABE, BOX_TRANSAKTION, BOX_MERKMALE,
                                         BOX_EINHEIT, BOX_ZAEHLER, BOX_LEISTUNG))


def _text(wert: Any) -> str:
    return wert.strip() if isinstance(wert, str) else ""


def _passwort(eingabe: Mapping[str, Any], alt: Optional[Teil]) -> str:
    """Das Passwort, das gilt: das eingegebene, wie es ist (wie bis 4d im Optionsdialog, ohne den Rand zu kuerzen), sonst das gespeicherte;
    nur Leerzeichen gelten als leer."""
    for wert in (eingabe.get(BOX_PASSWORT), (alt.daten if alt is not None else {}).get(BOX_PASSWORT)):
        if isinstance(wert, str) and wert.strip():
            return wert
    return ""


def _adresse(wert: str) -> bool:
    """Host oder IP, ein Port erlaubt: die Schnittstelle der Box baut daraus https://<Adresse>/... (elli.py), also ohne Schema, Pfad,
    Leerzeichen und Anmeldung."""
    return bool(wert) and not any(z.isspace() or z in "/\\@?#" for z in wert)


def wallbox_pruefen(eingabe: Mapping[str, Any], alt: Optional[Teil] = None) -> Dict[str, str]:
    """Was an einer Eingabe des Dialogs "Wallbox" nicht stimmt, je Feld als Schluessel des Fehlertexts (leer: gut). alt: die gespeicherte
    Wallbox beim Aendern (ein leeres Passwort laesst ihres stehen). Ein Zugang braucht Adresse und Passwort; eine leere Adresse heisst
    ohne Zugang (dann zaehlt das Passwort nicht)."""
    fehler: Dict[str, str] = {}
    if not _kennung(_text(eingabe.get(BOX_GERAET))):
        fehler[BOX_GERAET] = "keine_kennung"
    for rolle, dom in BOX_ROLLEN:
        wert = eingabe.get(rolle)
        if wert in (None, ""):
            if rolle in BOX_PFLICHT:
                fehler[rolle] = "fehlt"
        elif not _in(wert, dom):
            fehler[rolle] = f"keine_{dom}"
    adresse = _text(eingabe.get(BOX_ADRESSE))
    if adresse and not _adresse(adresse):
        fehler[BOX_ADRESSE] = "keine_adresse"
    if adresse and not _passwort(eingabe, alt):
        fehler[BOX_PASSWORT] = "passwort_fehlt"
    return fehler


def wallbox_teil(eingabe: Mapping[str, Any], alt: Optional[Teil] = None) -> Teil:
    """Das Teil der Wallbox aus einer geprueften Eingabe: Kennung und Titel fest, Art OCPP, das Geraet, je Rolle die Entitaet (eine leere
    faellt weg), der Zugang (Adresse und Benutzer ohne Rand, ein leerer Benutzer faellt weg; das Passwort, wie es ist, ein leeres laesst
    das gespeicherte stehen; eine leere Adresse nimmt den ganzen Zugang weg). Was der Dialog nicht kennt, bleibt aus dem gespeicherten
    Teil."""
    daten: Dict[str, Any] = dict(alt.daten) if alt is not None else {}
    for k in (BOX_ART, BOX_GERAET) + tuple(r for r, _ in BOX_ROLLEN) + BOX_ZUGANG:
        daten.pop(k, None)
    daten[BOX_ART] = BOX_OCPP
    daten[BOX_GERAET] = _text(eingabe.get(BOX_GERAET))
    for rolle, _ in BOX_ROLLEN:
        if eingabe.get(rolle) not in (None, ""):
            daten[rolle] = str(eingabe[rolle])
    adresse = _text(eingabe.get(BOX_ADRESSE))
    if adresse:
        daten[BOX_ADRESSE] = adresse
        if _text(eingabe.get(BOX_BENUTZER)):
            daten[BOX_BENUTZER] = _text(eingabe.get(BOX_BENUTZER))
        daten[BOX_PASSWORT] = _passwort(eingabe, alt)
    return Teil(WALLBOX, BOX_KENNUNG, BOX_TITEL, daten)


def box_zugang(h: Haushalt) -> Dict[str, Any]:
    """Der Zugang der Box aus dem Teil Wallbox (die Schluessel von BOX_ZUGANG, nur die eingetragenen); ohne Wallbox leer."""
    box = h.eins(WALLBOX)
    return {k: box.daten[k] for k in BOX_ZUGANG if box is not None and k in box.daten}


# Stufe 4d, fuenfter Teil (11.12.2026): die Speicher als Teile (Dialog "Speicher", beliebig viele, ohne eigenes Geraet). Die Felder sind die
# der Speicher-Einstellung (S5, kern/speicher_eigenschaften: je Feld eine Entitaet, bei Kapazitaet, Boden, Obergrenze und Nennleistung statt
# ihrer auch eine Zahl); die Daten eines Teils sind ein Eintrag der Liste, die speicher_eigenschaften.einstellung liest. Kennung ist der
# Ladestand: ein anderer ist ein neuer Speicher.
SPEICHER_NAME = "name"  # nur im Dialog: der Name, im Untereintrag sein Titel
SPEICHER_LADESTAND = "ladestand"  # sensor (%): Pflicht, zugleich die Kennung
# die Felder des Dialogs in seiner Reihenfolge: die der Einstellung ohne module (das leitet die Einstellung aus der Sonne ab; ein
# gespeichertes bleibt)
SPEICHER_FELDER: Tuple[str, ...] = tuple(f for f in SE.FELDER if f != "module")
# je Feld, das nur eine Entitaet sein kann, ihre Domaenen
SPEICHER_NUR_ENTITAET: Mapping[str, Tuple[str, ...]] = MappingProxyType({
    "ladestand": ("sensor",), "inhalt": ("sensor",), "sonne": ("sensor",), "laden": ("sensor",), "entladen": ("sensor",)})
# je Feld, das eine Entitaet oder eine Zahl sein kann: die Domaenen der Entitaet, die kleinste und die groesste Zahl (das Zahlfeld des
# Formulars heisst <feld>_zahl; steht beides da, gilt die Entitaet)
SPEICHER_ENTITAET_ODER_ZAHL: Mapping[str, Tuple[Tuple[str, ...], float, float]] = MappingProxyType({
    "kapazitaet": (("sensor", "number", "input_number"), 0, 200), "boden": (("number", "sensor", "input_number"), 0, 100),
    "obergrenze": (("number", "sensor", "input_number"), 0, 100), "abgabe": (("number", "sensor", "input_number"), 0, 20000)})
SPEICHER_ZAHL = "_zahl"


def speicher_kennung(ladestand: str) -> str:
    """Die feste Kennung eines Speichers (die unique_id seines Untereintrags): "speicher_" und die Entitaet seines Ladestands."""
    return f"speicher_{ladestand}"


def _zahl(wert: Any) -> Optional[float]:
    """Eine endliche Zahl (auch als Text), sonst None; ein Wahrheitswert ist keine Zahl."""
    if isinstance(wert, bool) or wert is None or (isinstance(wert, str) and not wert.strip()):
        return None
    try:
        zahl = float(wert)
    except (TypeError, ValueError):
        return None
    return zahl if zahl - zahl == 0 else None


def speicher_pruefen(eingabe: Mapping[str, Any], andere: Iterable[Teil]) -> Dict[str, str]:
    """Was an einer Eingabe des Dialogs "Speicher" nicht stimmt, je Feld als Schluessel des Fehlertexts (leer: gut). andere: die anderen
    Teile des Haushalts (nur Speicher zaehlen; beim Aendern ohne den geaenderten). Name und Ladestand sind Pflicht und je nur einmal da
    (der Name ohne Rand und ohne Gross- und Kleinschreibung); eine Entitaet in einer ihrer Domaenen; eine Zahl (nur ohne Entitaet) in
    ihrem Bereich, der Fehler am Zahlfeld."""
    fehler: Dict[str, str] = {}
    speicher = [t for t in andere if t.art == SPEICHER]
    name = _text(eingabe.get(SPEICHER_NAME))
    if not name:
        fehler[SPEICHER_NAME] = "name_fehlt"
    elif any(t.titel.strip().casefold() == name.casefold() for t in speicher):
        fehler[SPEICHER_NAME] = "name_vergeben"
    for feld in SPEICHER_FELDER:
        wert = eingabe.get(feld)
        domaenen = SPEICHER_NUR_ENTITAET[feld] if feld in SPEICHER_NUR_ENTITAET else SPEICHER_ENTITAET_ODER_ZAHL[feld][0]
        if wert not in (None, ""):
            if domaene(wert) not in domaenen:
                fehler[feld] = "keine_sensor" if domaenen == ("sensor",) else "keine_entitaet"
            elif feld == SPEICHER_LADESTAND and any(t.kennung == speicher_kennung(wert) for t in speicher):
                fehler[feld] = "ladestand_vergeben"
            continue
        if feld == SPEICHER_LADESTAND:
            fehler[feld] = "ladestand_fehlt"
        elif feld in SPEICHER_ENTITAET_ODER_ZAHL and eingabe.get(feld + SPEICHER_ZAHL) not in (None, ""):
            _d, kleinste, groesste = SPEICHER_ENTITAET_ODER_ZAHL[feld]
            zahl = _zahl(eingabe.get(feld + SPEICHER_ZAHL))
            if zahl is None or not kleinste <= zahl <= groesste:
                fehler[feld + SPEICHER_ZAHL] = "ausser_bereich"
    return fehler


def speicher_teil(eingabe: Mapping[str, Any], alt: Optional[Teil] = None) -> Teil:
    """Das Teil eines Speichers aus einer geprueften Eingabe: Kennung aus dem Ladestand, Titel der Name (ohne Rand), je Feld die Entitaet,
    sonst (bei Kapazitaet, Boden, Obergrenze und Nennleistung) die Zahl; ein leeres Feld faellt weg (dann gilt die Vorgabe der
    Einstellung). alt: der gespeicherte Speicher beim Aendern; was der Dialog nicht kennt (etwa module), bleibt aus ihm."""
    daten: Dict[str, Any] = {k: v for k, v in (alt.daten.items() if alt is not None else ()) if k not in SPEICHER_FELDER}
    for feld in SPEICHER_FELDER:
        entitaet = _text(eingabe.get(feld))
        if entitaet:
            daten[feld] = entitaet
        elif feld in SPEICHER_ENTITAET_ODER_ZAHL and _zahl(eingabe.get(feld + SPEICHER_ZAHL)) is not None:
            daten[feld] = _zahl(eingabe.get(feld + SPEICHER_ZAHL))
    return Teil(SPEICHER, speicher_kennung(str(daten.get(SPEICHER_LADESTAND) or "")), _text(eingabe.get(SPEICHER_NAME)), daten)


def speicher_aus_liste(roh: Any, nummer: int) -> Optional[Teil]:
    """Ein Speicher aus einem Eintrag der Liste in den Optionen (bis 1.4) als Teil fuer die Migration: Kennung aus dem Ladestand, Titel
    "Speicher <nummer>", die Daten, wie sie sind (auch module), der Ladestand, wie die Einstellung ihn liest (ohne Rand). Ohne einen
    solchen Ladestand None: die Einstellung liess einen solchen Eintrag schon immer weg."""
    ladestand = SE.entitaet(roh.get(SPEICHER_LADESTAND)) if isinstance(roh, Mapping) else ""
    if not ladestand:
        return None
    return Teil(SPEICHER, speicher_kennung(ladestand), f"Speicher {nummer}", {**dict(roh), SPEICHER_LADESTAND: ladestand})


# Stufe 4d, fuenfter Teil, zweiter Abschnitt (11.12.2026): der Haupteintrag als Dialog (HAs "Neu konfigurieren" am Eintrag). Die Felder
# sind seine Daten, wie eintrag_daten sie speichert: die Handys, der Pfad des Dashboards und was FOXhome im Haus genau einmal liest
# (HAUPT_GELESEN). Alle frei: Die Leser lesen den Haupteintrag mit get, ohne Handy meldet FOXcar nicht, ohne Pfad bleiben die Links der
# Meldungen bei ihrer Vorgabe. Weitere Rollen (die Preise des Verlaufs; der Kern kennt keinen Preis, H03) reicht der Dialog als zusatz
# herein.
HAUPT_FELDER: Tuple[str, ...] = (HANDYS, HAUPT_DASHBOARD) + tuple(HAUPT_GELESEN) + (NETZ_UMGEDREHT,)  # der Schalter seit 0.22.1
NOTIFY = "notify."  # ein Handy darf mit dem Vorsatz des Dienstes kommen ("notify.<name>"), gespeichert wird es ohne


def _handys(wert: Any) -> Optional[List[str]]:
    """Die Handys einer Eingabe als Liste ohne Rand und ohne den Vorsatz "notify.", jedes nur einmal, in ihrer Reihenfolge; leere fallen
    weg. Ein einzelner Text gilt als ein Handy. Was keine Liste von Texten ist, gibt None."""
    if wert is None:
        return []
    roh = [wert] if isinstance(wert, str) else list(wert) if isinstance(wert, (list, tuple)) else None
    if roh is None or not all(isinstance(n, str) for n in roh):
        return None
    aus: List[str] = []
    for n in roh:
        n = n.strip()
        n = n[len(NOTIFY):] if n.startswith(NOTIFY) else n
        if n and n not in aus:
            aus.append(n)
    return aus


def haupt_pruefen(eingabe: Mapping[str, Any], zusatz: Mapping[str, str] = MappingProxyType({}), speicher: int = 0) -> Dict[str, str]:
    """Was an einer Eingabe des Haupteintrag-Dialogs nicht stimmt, je Feld als Schluessel des Fehlertexts (leer: gut). Jedes Handy ein
    notify-Dienst (ohne Punkt, Leerzeichen und Komma; der Vorsatz "notify." ist erlaubt), der Pfad ein Pfad, jede Rolle (HAUPT_GELESEN
    und zusatz, Rolle -> Domaene) eine Entitaet ihrer Domaene, das Ladeziel eine Zahl von 0 bis 100. Leer ist jedes Feld erlaubt, nur
    braucht es mit Speichern den Netzzaehler (speicher: wie viele es gibt; der Dialog zaehlt sie erst ab Eintrag 1.6, bis dahin steht der
    Netzzaehler der Speicher in den Optionen)."""
    fehler: Dict[str, str] = {}
    handys = _handys(eingabe.get(HANDYS))
    if handys is None or not all(_kennung(n) for n in handys):
        fehler[HANDYS] = "kein_dienst"
    pfad = _text(eingabe.get(HAUPT_DASHBOARD))
    if pfad and not _pfad(pfad):
        fehler[HAUPT_DASHBOARD] = "kein_pfad"
    for rolle, dom in {**HAUPT_GELESEN, **zusatz}.items():
        wert = eingabe.get(rolle)
        if wert not in (None, "") and not _in(wert, dom):
            fehler[rolle] = f"keine_{dom}"
    if eingabe.get(HAUPT_LADEZIEL) not in (None, "") and ladeziel(eingabe.get(HAUPT_LADEZIEL)) is None:
        fehler[HAUPT_LADEZIEL] = "kein_ladeziel"
    if speicher and NETZ not in fehler and not _text(eingabe.get(NETZ)):
        fehler[NETZ] = "netz_fehlt"
    return fehler


def netz_umgedreht(haupt: Optional[Mapping[str, Any]]) -> bool:
    """Ob der Haupteintrag das Vorzeichen des Netzzaehlers umdreht (seit 0.22.1, NETZ_UMGEDREHT): nur ein gespeichertes True."""
    return (haupt or {}).get(NETZ_UMGEDREHT) is True


def haupt_daten(eingabe: Mapping[str, Any], alt: Optional[Mapping[str, Any]] = None, zusatz: Iterable[str] = ()) -> Dict[str, Any]:
    """Die Daten des Haupteintrags aus einer geprueften Eingabe, wie eintrag_daten sie speichert: die Handys als Liste (_handys), der Pfad
    ohne Rand, je Rolle (HAUPT_GELESEN und zusatz) die Entitaet; ein leeres Feld faellt weg. Was der Dialog nicht kennt, bleibt aus alt
    (den gespeicherten Daten). Das Ladeziel als Zahl (float); leer faellt es weg, dann gilt die Vorgabe der Einstellung."""
    rollen = tuple(HAUPT_GELESEN) + tuple(r for r in zusatz if r not in HAUPT_GELESEN)
    daten: Dict[str, Any] = {k: v for k, v in dict(alt or {}).items() if k not in HAUPT_FELDER + rollen}
    daten.pop(HAUPT_LADEZIEL, None)  # das Ladeziel fuehrt der Dialog selbst (bis Eintrag 1.5 steht es nicht in den Daten)
    handys = _handys(eingabe.get(HANDYS)) or []
    if handys:
        daten[HANDYS] = handys
    pfad = _text(eingabe.get(HAUPT_DASHBOARD))
    if pfad:
        daten[HAUPT_DASHBOARD] = pfad
    for rolle in rollen:
        if eingabe.get(rolle) not in (None, ""):
            daten[rolle] = str(eingabe[rolle])
    if eingabe.get(NETZ_UMGEDREHT) is True:  # seit 0.22.1; aus faellt er weg wie ein leeres Feld
        daten[NETZ_UMGEDREHT] = True
    ziel = ladeziel(eingabe.get(HAUPT_LADEZIEL))
    if ziel is not None:
        daten[HAUPT_LADEZIEL] = ziel
    return daten


# Stufe 4d, fuenfter Teil, dritter Abschnitt (11.12.2026; Eintrag 1.6): Netzzaehler und Ladeziel der Speicher stehen im Haupteintrag. Der
# Dialog "Neu konfigurieren" zeigt das Ladeziel ab 1.6; die Migration (migration.nach_1_6) nimmt beides aus den Optionen.
LADEZIEL_GRENZEN: Tuple[float, float] = (0.0, 100.0)


def ladeziel(wert: Any) -> Optional[float]:
    """Ein Ladeziel als Zahl in % von 0 bis 100 (auch als Text, wie es HAs Formular liefern koennte), sonst None: leer, ein bool, keine
    Zahl oder ausserhalb."""
    if isinstance(wert, bool) or wert in (None, ""):
        return None
    if isinstance(wert, (int, float)):
        zahl: Optional[float] = float(wert)
    else:
        try:
            zahl = float(str(wert).strip().replace(",", "."))
        except ValueError:
            return None
    return zahl if zahl == zahl and LADEZIEL_GRENZEN[0] <= zahl <= LADEZIEL_GRENZEN[1] else None


# Stufe 4d, vierter Teil (11.12.2026; Weg 1: nur "Neu konfigurieren"): das Auto als Dialog. HAs "Neu konfigurieren"
# am Teil Auto aendert Name und Modell (AUTO_TEXTE), die Quellen an Auto, Tracker und Handy (AUTO_QUELLEN, die Domaene aus AUTO_GELESEN)
# und die Ziele, die FOXhome am Auto schaltet oder schreibt (_AUTO_ZIELE, seit Stufe 5c2b nur der Kalender). Den Rest des Teils fragt
# der Dialog nicht: die Kennung der Meldung und die Vorlagen von FOXcar (F6: sie werden Entitaeten von FOXcar). Er bleibt, wie er ist.
# Bis Stufe 5c2b fragte er dazu Waechter, Parkplatz, km-Versatz, Lademodus und die zwei einmaligen Abfahrten (Helfer, die FOXhome
# schaltete oder schrieb). Bis Stufe 6f (15.12.2026) war jedes Feld Pflicht und anlegen ging nicht: die Schatten lasen jede Rolle ohne
# Rueckfall, und ein neues Auto haette dieselben Vorlagen gebraucht. Seit 6f legt der Dialog ein Auto an (auto_teil ohne alt): jede Rolle
# steht im Teil (die Schatten lesen sie mit auto[...]), eine leere als None, die Vorlagen immer als None (FOXhome rechnet ohne sie), die
# Meldung "Fahrt ohne Ende" mit der Kennung des Kerns. Pflicht sind nur Name, Modell und der Ladestand aus der App (AUTO_PFLICHT); eine
# leere Rolle lesen die Bausteine als "nicht da" (tests/test_dialog_auto.py DA12).
AUTO_TEXTE: Tuple[str, ...] = (AUTO_NAME, AUTO_MODELL)
AUTO_QUELLEN: Tuple[str, ...] = ("app", "app_ladestatus", "app_reichweite", "tibber", "auto_ziel", "auto_laedt", "eu_km", "tracker",
                                 "bewegung", "zuendung", "tempo", "bordspannung", "km_stand", "iphone", "adresse")
AUTO_DIALOG: Tuple[Tuple[str, str], ...] = (tuple((r, AUTO_GELESEN[r]) for r in AUTO_QUELLEN)
                                            + tuple((r, dom) for r, dom, _d, _s in _AUTO_ZIELE))
AUTO_FELDER: Tuple[str, ...] = AUTO_TEXTE + tuple(r for r, _ in AUTO_DIALOG)
AUTO_PFLICHT: Tuple[str, ...] = (AUTO_NAME, AUTO_MODELL, "app")  # Stufe 6f: ohne Ladestand rechnet FOXcar nichts
AUTO_KENNUNG, AUTO_TITEL = "auto", "FOXcar"  # Stufe 6f: Kennung und Titel eines neuen Autos, wie das Auto der Anlage (bestand.py)
AUTO_MELDUNG_VORGABE = "fahrtenbuch_ohne_ende"  # Stufe 6f: die Kennung der Meldung "Fahrt ohne Ende" im Kern (kern/fahrtenbuch.Namen)


def auto_pruefen(eingabe: Mapping[str, Any]) -> Dict[str, str]:
    """Was an einer Eingabe des Dialogs "Auto" nicht stimmt, je Feld als Schluessel des Fehlertexts (leer: gut): Name und Modell je ein
    Text (nicht nur Leerzeichen), jede eingetragene Rolle (AUTO_DIALOG) eine Entitaet ihrer Domaene. Pflicht (fehlt) ist seit Stufe 6f
    nur AUTO_PFLICHT, bis dahin jedes Feld."""
    fehler: Dict[str, str] = {}
    for rolle in AUTO_TEXTE:
        if not _text(eingabe.get(rolle)):
            fehler[rolle] = "fehlt"
    for rolle, dom in AUTO_DIALOG:
        wert = eingabe.get(rolle)
        if wert in (None, ""):
            if rolle in AUTO_PFLICHT:
                fehler[rolle] = "fehlt"
        elif not _in(wert, dom):
            fehler[rolle] = f"keine_{dom}"
    return fehler


def auto_teil(eingabe: Mapping[str, Any], alt: Optional[Teil] = None) -> Teil:
    """Das Teil Auto aus einer geprueften Eingabe: Name und Modell ohne Rand, je Rolle (AUTO_DIALOG) die Entitaet, eine leere (seit Stufe
    6f erlaubt) als None. Beim Aendern Kennung und Titel des gespeicherten Teils (alt), und was der Dialog nicht kennt (die Kennung der
    Meldung, die Vorlagen; bis Stufe 5 auch Helfer und Merkzettel), bleibt aus alt. Seit Stufe 6f beim Anlegen (ohne alt): Kennung
    AUTO_KENNUNG und Titel AUTO_TITEL, jede gelesene Rolle (AUTO_GELESEN) und jedes Ziel im Teil, die Vorlagen als None, die Meldung mit
    AUTO_MELDUNG_VORGABE."""
    if alt is None:
        daten: Dict[str, Any] = {rolle: None for rolle in AUTO_GELESEN}  # die Ziele (der Kalender) setzt die Schleife unten
        daten[AUTO_MELDUNG] = AUTO_MELDUNG_VORGABE
        kennung, titel = AUTO_KENNUNG, AUTO_TITEL
    else:
        daten, kennung, titel = dict(alt.daten), alt.kennung, alt.titel
    for rolle in AUTO_TEXTE:
        daten[rolle] = _text(eingabe.get(rolle))
    for rolle, _ in AUTO_DIALOG:
        wert = eingabe.get(rolle)
        daten[rolle] = None if wert in (None, "") else str(wert)
    return Teil(AUTO, kennung, titel, daten)


# Stufe 6g (15.12.2026, Betreiber: "Auto und Flaechen gehoeren dazu"): die Flaechen der Solarprognose als Teile "Sonne" (Dialog "Sonne",
# beliebig viele, ohne eigenes Geraet). Ein Teil ist eine Flaeche: der Name (Titel), die Leistung in kWp, Neigung und Ausrichtung in Grad
# und wahlweise das Fenster, in dem Sonne darauf faellt (Ortszeit in Stunden, etwa eine Wand, die das Haus ab Mittag beschattet). Die
# Ausrichtung zaehlt wie bei Open-Meteo, das sie unveraendert bekommt: 0 Sueden, -90 Osten, 90 Westen, 180 Norden. Die Prognose
# (prognose_eigen.py) rechnet mit allen Flaechen zusammen (`flaechen`, im Format von FOXcores Einstellung, kern/prognose._forecast_config);
# ohne Teil "Sonne" bleibt es bei ihrer gespeicherten Einstellung. Kennung ist "flaeche_<n>" mit der kleinsten freien Zahl: ein neuer Name
# aendert nur den Titel. Leistung und Zaehler einer Quelle ohne Speicher traegt der Teil nicht (FOXsun zeigt die Module an den Speichern).
SONNE_NAME = "name"  # nur im Dialog: der Name, im Untereintrag sein Titel
SONNE_KWP = "kwp"  # die Leistung der Module in kWp
SONNE_NEIGUNG = "neigung"  # Grad: 0 flach, 90 senkrecht
SONNE_AUSRICHTUNG = "ausrichtung"  # Grad wie bei Open-Meteo: 0 Sueden, -90 Osten, 90 Westen, 180 Norden
SONNE_AB = "sonne_ab"  # frei: ab dieser Stunde (Ortszeit) faellt Sonne auf die Flaeche
SONNE_BIS = "sonne_bis"  # frei: bis zu dieser Stunde
SONNE_FELDER: Tuple[str, ...] = (SONNE_KWP, SONNE_NEIGUNG, SONNE_AUSRICHTUNG, SONNE_AB, SONNE_BIS)
SONNE_PFLICHT: Tuple[str, ...] = (SONNE_KWP, SONNE_NEIGUNG, SONNE_AUSRICHTUNG)
# je Feld die kleinste und die groesste Zahl
SONNE_GRENZEN: Mapping[str, Tuple[float, float]] = MappingProxyType({
    SONNE_KWP: (0.01, 1000.0), SONNE_NEIGUNG: (0.0, 90.0), SONNE_AUSRICHTUNG: (-180.0, 180.0), SONNE_AB: (0.0, 24.0),
    SONNE_BIS: (0.0, 24.0)})
SONNE_KENNUNG = "flaeche_"
# je Feld der Schluessel einer Flaeche in der Einstellung der Prognose
SONNE_PROGNOSE: Tuple[Tuple[str, str], ...] = ((SONNE_KWP, "installed_kwp"), (SONNE_NEIGUNG, "tilt"), (SONNE_AUSRICHTUNG, "azimuth"),
                                               (SONNE_AB, "sun_start_hour"), (SONNE_BIS, "sun_end_hour"))


def _im_bereich(wert: Any, feld: str) -> bool:
    """Ob wert eine Zahl im Bereich des Felds ist (SONNE_GRENZEN)."""
    zahl = _zahl(wert)
    kleinste, groesste = SONNE_GRENZEN[feld]
    return zahl is not None and kleinste <= zahl <= groesste


def sonne_kennung(andere: Iterable[Teil]) -> str:
    """Die Kennung einer neuen Flaeche: "flaeche_" und die kleinste Zahl ab 1, die kein anderes Teil "Sonne" traegt."""
    vergeben = {t.kennung for t in andere if t.art == SONNE}
    nummer = 1
    while f"{SONNE_KENNUNG}{nummer}" in vergeben:
        nummer += 1
    return f"{SONNE_KENNUNG}{nummer}"


def sonne_pruefen(eingabe: Mapping[str, Any], andere: Iterable[Teil]) -> Dict[str, str]:
    """Was an einer Eingabe des Dialogs "Sonne" nicht stimmt, je Feld als Schluessel des Fehlertexts (leer: gut). andere: die anderen
    Teile des Haushalts (nur Flaechen zaehlen; beim Aendern ohne die geaenderte). Der Name ist Pflicht und nur einmal da (ohne Rand und
    ohne Gross- und Kleinschreibung); Leistung, Neigung und Ausrichtung sind Pflicht, jede Zahl liegt in ihrem Bereich; stehen Anfang und
    Ende des Fensters da, liegt der Anfang davor (der Fehler am Ende)."""
    fehler: Dict[str, str] = {}
    flaechen_da = [t for t in andere if t.art == SONNE]
    name = _text(eingabe.get(SONNE_NAME))
    if not name:
        fehler[SONNE_NAME] = "name_fehlt"
    elif any(t.titel.strip().casefold() == name.casefold() for t in flaechen_da):
        fehler[SONNE_NAME] = "name_vergeben"
    for feld in SONNE_FELDER:
        wert = eingabe.get(feld)
        if wert in (None, ""):
            if feld in SONNE_PFLICHT:
                fehler[feld] = "fehlt"
        elif not _im_bereich(wert, feld):
            fehler[feld] = "ausser_bereich"
    ab, bis = _zahl(eingabe.get(SONNE_AB)), _zahl(eingabe.get(SONNE_BIS))
    if SONNE_AB not in fehler and SONNE_BIS not in fehler and ab is not None and bis is not None and ab >= bis:
        fehler[SONNE_BIS] = "bis_vor_ab"
    return fehler


def sonne_teil(eingabe: Mapping[str, Any], andere: Iterable[Teil] = (), alt: Optional[Teil] = None) -> Teil:
    """Das Teil einer Flaeche aus einer geprueften Eingabe: beim Anlegen die Kennung aus den anderen Teilen (sonne_kennung), beim Aendern
    die von alt; Titel der Name ohne Rand; je Feld die Zahl als float, ein leeres freies Feld faellt weg (dann ist die Flaeche auf der
    Seite nicht begrenzt). Was der Dialog nicht kennt, bleibt aus alt."""
    daten: Dict[str, Any] = {k: v for k, v in (alt.daten.items() if alt is not None else ()) if k not in SONNE_FELDER}
    for feld in SONNE_FELDER:
        zahl = _zahl(eingabe.get(feld))
        if zahl is not None:
            daten[feld] = zahl
    kennung = alt.kennung if alt is not None else sonne_kennung(andere)
    return Teil(SONNE, kennung, _text(eingabe.get(SONNE_NAME)), daten)


def flaechen(h: Haushalt) -> List[Dict[str, Any]]:
    """Die Flaechen des Haushalts fuer die Prognose, im Format der Flaechen in FOXcores Einstellung (solar_forecast.surfaces): je Teil
    "Sonne" mit einer Leistung ueber 0 die Kennung als id, der Titel als name und je eingetragenem Feld sein Schluessel (SONNE_PROGNOSE),
    in der Reihenfolge der Teile. Ohne Teil "Sonne" eine leere Liste. Was fehlt, setzt der Kern der Prognose wie bei FOXcore."""
    aus: List[Dict[str, Any]] = []
    for t in h.von(SONNE):
        kwp = _zahl(t.daten.get(SONNE_KWP))
        if kwp is None or kwp <= 0:
            continue
        flaeche: Dict[str, Any] = {"id": t.kennung, "name": _text(t.titel) or t.kennung}
        for feld, schluessel in SONNE_PROGNOSE:
            zahl = _zahl(t.daten.get(feld))
            if zahl is not None:
                flaeche[schluessel] = zahl
        aus.append(flaeche)
    return aus
