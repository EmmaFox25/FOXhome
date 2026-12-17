"""Ueberschussgeraete von FOXdev: eine Waermepumpe oder Heizung an einem Schalter (Dose oder Relais), die FOXdev nicht nach Programmen
plant, sondern nach einer Wahl schaltet: aus, an oder mit dem Ueberschuss. Rein, ohne Home Assistant; der Takt in ueberschuss_eigen.py
liest die Messwerte, ruft beobachten() und entscheiden() und schaltet.

Die Regel (Betreiber 17.12.2026):
- Ueberschuss: an, wenn eine Weile (an_nach_min, Vorgabe 5) mehr ins Netz geht, als das Geraet braucht. Der Speicher laedt so zuerst:
  ins Netz geht erst, was er nicht nimmt. Aus, wenn es eine Weile (aus_nach_min, Vorgabe 5) Strom aus dem Netz oder aus dem Speicher
  zieht.
- Laeuft es mit dem Ueberschuss, dann mindestens mindestlauf_min (Vorgabe 30); ist es aus, dann mindestens mindestpause_min (Vorgabe
  15) Pause. An und Aus gelten sofort.
- Die Werte sind je Geraet aenderbar (VORGABEN, GRENZEN).
- Ein Schalten von Hand (an der Dose, in HA) setzt die Wahl auf an oder aus: Hand geht vor. Ein Wechsel nach "nicht erreichbar" ist
  kein Schalten von Hand (der erste Blick danach).
- Ein neues Geraet hat noch keine Wahl: der erste Blick auf den Schalter macht sie (laeuft es, an, sonst aus). Das Anlegen schaltet
  also nichts, auch keine Heizung im Winter aus.
- Ist FOXdev im Handbetrieb (Hauptschalter aus) oder im Probelauf, schaltet der Ueberschuss nichts; die Wahl an oder aus gilt auch
  dann sofort (ein Eingriff von Hand).

Messwerte je Probe: netz_w am Netzanschluss (+ Bezug, - Einspeisung) und speicher_w aller Speicher (+ Abgabe, - Laden; ohne Speicher
None, gilt als 0). Der Zaehler am Netz springt im Sekundentakt um Hunderte Watt; es zaehlt darum der Median ueber das ganze Fenster,
und nur, wenn die Proben das Fenster abdecken.
"""
from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

KLASSE = "heat_pump"
WAHLEN = ("aus", "an", "ueberschuss")

# Die Werte je Geraet: Vorgabe und Grenzen (von, bis). bedarf_w 0: gelernt aus dem eigenen Leistungsmesser, sonst BEDARF_VORGABE_W.
VORGABEN: Dict[str, float] = {"bedarf_w": 0.0, "an_nach_min": 5.0, "aus_nach_min": 5.0, "mindestlauf_min": 30.0,
                              "mindestpause_min": 15.0}
GRENZEN: Dict[str, Tuple[float, float]] = {"bedarf_w": (0.0, 10000.0), "an_nach_min": (1.0, 60.0), "aus_nach_min": (1.0, 60.0),
                                           "mindestlauf_min": (0.0, 240.0), "mindestpause_min": (0.0, 240.0)}
WERTE = tuple(VORGABEN)
BEDARF_VORGABE_W = 1500.0  # ohne eigene Angabe und bevor eine Messung gelernt ist
BEZUG_TOLERANZ_W = 50.0  # so viel aus Netz und Speicher zusammen gilt noch nicht als Bezug (Rauschen des Zaehlers)
LAUF_SCHWELLE_W = 50.0  # ab so viel misst ein eigener Leistungsmesser einen Lauf (zum Lernen des Bedarfs)
LERNEN_MIN = 3  # so viele Laufmessungen, bevor der gelernte Bedarf gilt
LERNEN_MAX = 30  # so viele behaelt es (die juengsten)
HAND_FRIST_S = 60.0  # ein Wechsel so lange nach unserem Befehl in dieselbe Richtung ist unserer; so lange wiederholt es ihn nicht
DECKUNG = 0.8  # die Proben muessen so viel des Fensters abdecken (aelteste so weit zurueck)
MIN_PROBEN = 3
PROBEN_MAX_S = 3700.0  # aelter wird verworfen (das laengste Fenster ist 60 min)

Probe = Tuple[float, Optional[float], Optional[float]]  # (Zeit, netz_w, speicher_w)


def _zahl(x: Any) -> Optional[float]:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or x != x or x in (float("inf"), float("-inf")):
        return None
    return float(x)


@dataclass
class Zustand:
    """Was FOXdev je Ueberschussgeraet fuehrt. Gespeichert werden wahl, werte, an_seit, aus_seit und gelernt (als_dict); ist_an und
    der letzte Befehl gelten nur bis zum Neustart (danach zaehlt der erste Blick)."""
    wahl: Optional[str] = None  # None: noch keine (ein neues Geraet); der erste Blick auf den Schalter macht sie, siehe beobachten
    werte: Dict[str, float] = field(default_factory=dict)  # nur die geaenderten (gueltige, siehe werte_setzen)
    an_seit: Optional[float] = None
    aus_seit: Optional[float] = None
    gelernt: List[float] = field(default_factory=list)
    ist_an: Optional[bool] = None
    geschaltet_um: Optional[float] = None
    geschaltet_auf: Optional[bool] = None
    neue_wahl: bool = False  # seit der letzten Wahl kein Befehl: der naechste geht sofort hinaus, auch derselbe binnen der Frist

    def als_dict(self) -> Dict[str, Any]:
        return {"wahl": self.wahl, "werte": dict(self.werte), "an_seit": self.an_seit, "aus_seit": self.aus_seit,
                "gelernt": list(self.gelernt)}

    @classmethod
    def aus_dict(cls, d: Any) -> "Zustand":
        d = d if isinstance(d, Mapping) else {}
        z = cls(wahl=d.get("wahl") if d.get("wahl") in WAHLEN else None, an_seit=_zahl(d.get("an_seit")),
                aus_seit=_zahl(d.get("aus_seit")))
        roh = d.get("werte")
        for name, wert in (roh.items() if isinstance(roh, Mapping) else ()):
            wert_setzen(z, name, wert)
        gelernt = [_zahl(x) for x in (d.get("gelernt") if isinstance(d.get("gelernt"), list) else [])]
        z.gelernt = [w for w in gelernt if w is not None and w >= LAUF_SCHWELLE_W][-LERNEN_MAX:]
        return z


@dataclass(frozen=True)
class Entscheid:
    soll: Optional[bool]  # True einschalten, False ausschalten, None nichts tun
    grund: str  # kurz, fuer Attribute und Pruefungen
    text: str  # fuer die Karte
    bis: Optional[float] = None  # Ende einer Sperre (Mindestlauf, Pause), sonst None


def wert_setzen(z: Zustand, name: str, wert: Any) -> bool:
    """Einen Wert des Geraets setzen (Zahl in den Grenzen); die Vorgabe selbst nimmt ihn wieder heraus. Gibt zurueck, ob er gilt."""
    x = _zahl(wert)
    if name not in GRENZEN or x is None or not GRENZEN[name][0] <= x <= GRENZEN[name][1]:
        return False
    if x == VORGABEN[name]:
        z.werte.pop(name, None)
    else:
        z.werte[name] = x
    return True


def werte(z: Zustand) -> Dict[str, float]:
    """Die Werte des Geraets: die gesetzten, sonst die Vorgaben."""
    return {name: z.werte.get(name, vorgabe) for name, vorgabe in VORGABEN.items()}


def bedarf(z: Zustand) -> Tuple[float, str]:
    """Was das Geraet braucht (W) und woher die Zahl kommt: eingestellt, gelernt (Median der Laufmessungen) oder Vorgabe."""
    eingestellt = werte(z)["bedarf_w"]
    if eingestellt > 0:
        return eingestellt, "eingestellt"
    if len(z.gelernt) >= LERNEN_MIN:
        return float(statistics.median(z.gelernt)), "gelernt"
    return BEDARF_VORGABE_W, "vorgabe"


def beobachten(z: Zustand, ist_an: Optional[bool], jetzt: float, eigen_w: Optional[float] = None) -> Optional[str]:
    """Den gesehenen Schaltzustand nachfuehren (je Takt vor entscheiden). Gibt "hand_an" oder "hand_aus" zurueck, wenn ein Wechsel nicht
    unserer war (kein Befehl in dieselbe Richtung in den letzten HAND_FRIST_S): die Wahl folgt ihm. Nicht erreichbar (None) bricht die
    Kette ab; der erste Blick danach (und nach einem Neustart) ist kein Wechsel: laeuft es, zaehlt der Mindestlauf ab dem gespeicherten
    Start, wenn es schon lief, sonst ab jetzt; ist es aus und lief es vorher, beginnt die Pause jetzt. Hat das Geraet noch keine Wahl
    (neu angelegt), uebernimmt sie dieser erste Blick: an oder aus, wie der Schalter steht. Laeuft es und misst ein eigener
    Leistungsmesser einen Lauf, lernt es den Bedarf."""
    if ist_an is None:
        z.ist_an = None
        return None
    hand = None
    lief = z.an_seit is not None and (z.aus_seit is None or z.an_seit > z.aus_seit)
    if z.ist_an is None:
        if z.wahl is None:
            z.wahl = "an" if ist_an else "aus"
        if ist_an and not lief:
            z.an_seit = jetzt
        elif not ist_an and lief:
            z.aus_seit = jetzt
    elif ist_an != z.ist_an:
        unserer = (z.geschaltet_auf is ist_an and z.geschaltet_um is not None and 0.0 <= jetzt - z.geschaltet_um <= HAND_FRIST_S)
        if ist_an:
            z.an_seit = jetzt
        else:
            z.aus_seit = jetzt
        if not unserer:
            z.wahl = "an" if ist_an else "aus"
            hand = "hand_an" if ist_an else "hand_aus"
    z.ist_an = ist_an
    w = _zahl(eigen_w)
    if ist_an and w is not None and w >= LAUF_SCHWELLE_W:
        z.gelernt = (z.gelernt + [w])[-LERNEN_MAX:]
    return hand


def _fenster(proben: Sequence[Tuple[float, Optional[float]]], jetzt: float, minuten: float) -> Tuple[Optional[float], bool]:
    """(Median, gedeckt): der Median der gueltigen Werte im Fenster, wenn sie es abdecken (die aelteste gueltige mindestens DECKUNG des
    Fensters zurueck, MIN_PROBEN), sonst None; gedeckt sagt, ob ueberhaupt Proben (gueltig oder nicht) das ganze Fenster zurueckreichen."""
    beginn = jetzt - minuten * 60.0
    alle = [(t, x) for t, x in proben if beginn - 60.0 <= t <= jetzt]
    gedeckt = bool(alle) and jetzt - min(t for t, _ in alle) >= DECKUNG * minuten * 60.0
    gut = [(t, x) for t, x in alle if t >= beginn and x is not None]
    if len(gut) < MIN_PROBEN or jetzt - min(t for t, _ in gut) < DECKUNG * minuten * 60.0:
        return None, gedeckt
    return float(statistics.median(x for _, x in gut)), gedeckt


def frei_und_bezug(proben: Sequence[Probe]) -> List[Tuple[float, Optional[float], Optional[float]]]:
    """Je Probe (Zeit, frei_w, bezug_w): frei ist, was ins Netz geht, abzueglich dessen, was ein Speicher dabei abgibt; Bezug, was aus
    Netz und Speicher kommt. Ohne netz_w beide None."""
    aus = []
    for t, n, s in proben:
        n, s = _zahl(n), max(0.0, _zahl(s) or 0.0)
        aus.append((t, None, None) if n is None else (t, -n - s, max(0.0, n) + s))
    return aus


def entscheiden(z: Zustand, proben: Sequence[Probe], jetzt: float, aktiv: bool = True, probelauf: bool = False) -> Entscheid:
    """Was jetzt zu tun ist. proben: (Zeit, netz_w, speicher_w), aelteste zuerst, je Takt eine (auch ohne Werte). z.ist_an ist der
    gesehene Zustand (beobachten zuerst). aktiv False: FOXdev im Handbetrieb; probelauf True: FOXdev schaltet nur zum Schein. Beides
    gilt nur fuer den Ueberschuss: die Wahl an oder aus ist ein Eingriff von Hand, und der gilt sofort und genau so, auch im Handbetrieb
    (Regel des Betreibers vom 18.09.2026)."""
    if z.ist_an is None or z.wahl is None:  # ohne Wahl: vor dem ersten Blick auf den Schalter (beobachten macht sie)
        return Entscheid(None, "nicht_erreichbar", "Schalter nicht erreichbar")
    automatik = z.wahl not in ("an", "aus")
    if automatik and not aktiv:
        return Entscheid(None, "handbetrieb", "FOXdev im Handbetrieb")
    w = werte(z)
    e = _regel(z, proben, jetzt, w)
    if e.soll is not None and probelauf and automatik:
        return Entscheid(None, "probelauf", "Probelauf: würde " + ("einschalten" if e.soll else "ausschalten"), e.bis)
    if (e.soll is not None and not z.neue_wahl and z.geschaltet_auf is e.soll and z.geschaltet_um is not None
            and 0.0 <= jetzt - z.geschaltet_um < HAND_FRIST_S):
        return Entscheid(None, "wartet_auf_schalter", "wartet auf den Schalter", e.bis)
    return e


def _regel(z: Zustand, proben: Sequence[Probe], jetzt: float, w: Mapping[str, float]) -> Entscheid:
    # Die Texte sagen den Grund, nicht ob es laeuft (das steht in ist_an); "bis" mit der Zeit in bis (die Karte setzt sie in Ortszeit an).
    if z.wahl == "an":
        return Entscheid(None if z.ist_an else True, "wahl_an", "An gewählt")
    if z.wahl == "aus":
        return Entscheid(False if z.ist_an else None, "wahl_aus", "Aus gewählt")
    reihen = frei_und_bezug(proben)
    if z.ist_an:
        bis = (z.an_seit if z.an_seit is not None else jetzt) + w["mindestlauf_min"] * 60.0
        if jetzt < bis:
            return Entscheid(None, "mindestlauf", "Mindestlauf bis", bis)
        bezug, gedeckt = _fenster([(t, b) for t, _, b in reihen], jetzt, w["aus_nach_min"])
        if bezug is None:
            if gedeckt and not any(b is not None for t, _, b in reihen if t >= jetzt - w["aus_nach_min"] * 60.0):
                return Entscheid(False, "keine_messung", "keine Messung am Netz")
            return Entscheid(None, "misst", "misst noch")
        if bezug > BEZUG_TOLERANZ_W:
            return Entscheid(False, "bezug", "zieht Strom aus Netz oder Speicher")
        return Entscheid(None, "ueberschuss", "mit Überschuss")
    bis = (z.aus_seit if z.aus_seit is not None else jetzt) + w["mindestpause_min"] * 60.0
    if z.aus_seit is not None and jetzt < bis:
        return Entscheid(None, "pause", "Pause bis", bis)
    frei, _ = _fenster([(t, f) for t, f, _ in reihen], jetzt, w["an_nach_min"])
    if frei is not None and frei >= bedarf(z)[0]:
        return Entscheid(True, "ueberschuss_da", "genug Überschuss")
    return Entscheid(None, "zu_wenig", "wartet auf Überschuss")


def befohlen(z: Zustand, soll: bool, jetzt: float) -> None:
    """Nach einem eigenen Befehl: merken, damit beobachten den folgenden Wechsel nicht fuer Hand haelt."""
    z.geschaltet_auf, z.geschaltet_um = soll, jetzt
    z.neue_wahl = False


def wahl_setzen(z: Zustand, wahl: Any) -> bool:
    """Die Wahl (Knopf in der Karte, Auswahl in HA). Gibt zurueck, ob sie gilt. Ein neuer Befehl darf sofort folgen; der letzte bleibt
    fuer beobachten gemerkt: nach Aus und gleich An ist das spaete Aus des Schalters noch unseres, kein Eingriff von Hand."""
    if wahl not in WAHLEN:
        return False
    z.wahl = wahl
    z.neue_wahl = True
    return True


def proben_kuerzen(proben: List[Probe], jetzt: float) -> List[Probe]:
    return [p for p in proben if 0.0 <= jetzt - p[0] <= PROBEN_MAX_S]


def geraete_aus_liste(roh: Any) -> List[Dict[str, Any]]:
    """Die Ueberschussgeraete aus FOXdevs Geraeteliste (JSON wie unter foxplugs_devices, oder schon als Liste): je Eintrag der Klasse
    KLASSE mit Name, Dose und Schluessel (device_key, ohne ihn die Dose) {name, switch_entity_id, power_entity_id (oder ""), device_key,
    profile}. Der Leistungsmesser ist hier frei; der Kern laesst diese Eintraege liegen (kern/geraete._parse_foxplugs_devices)."""
    if isinstance(roh, str):
        try:
            roh = json.loads(roh)
        except (TypeError, ValueError):
            return []
    aus: List[Dict[str, Any]] = []
    for g in roh if isinstance(roh, list) else ():
        if not isinstance(g, Mapping) or str(g.get("profile") or "").strip() != KLASSE:
            continue
        name, dose = str(g.get("name") or "").strip(), str(g.get("switch_entity_id") or "").strip()
        if not name or not dose.startswith("switch.") or any(a["switch_entity_id"] == dose for a in aus):
            continue
        schluessel = g.get("device_key")
        schluessel = schluessel.strip() if isinstance(schluessel, str) and schluessel.strip() else dose
        if any(a["device_key"] == schluessel for a in aus):
            continue
        aus.append({"name": name, "switch_entity_id": dose, "power_entity_id": str(g.get("power_entity_id") or "").strip(),
                    "device_key": schluessel, "profile": KLASSE})
    return aus
