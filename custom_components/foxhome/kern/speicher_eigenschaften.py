"""Speicher aus Eigenschaften (S5 des Plans zum Abschalten von FOXcore, 06.12.2026; docs/foxcore_abschalten_plan_2026-12-06.md, 1.4).

Bis S7 rechnete FOXhomes Haus- und Speicherrechnung (6c) mit FOXcores Livekanal (Sonne, Akku) und FOXdures Geraetezeilen (Ladestand,
Kapazitaet, Boden, Obergrenze, Module), dazu FOXcores Netzzaehler, Ladeziel und Abgabedecke. Ohne FOXcore kommt all das aus Entitaeten,
die FOXhomes Einstellung nennt (H16: kein Geraetename, keine Regel eines Herstellers; wechselt die Anlage, etwa zur ESA, aendert sich nur
die Einstellung). Die Einstellung gilt nur mit Netzzaehler und mindestens einem Speicher (Einstellung.aktiv). Bis Stufe 2d, Schritt 6 der
Gliederung (09.12.2026) war die Quelle umschaltbar ("foxcore" als Vorgabe oder "einstellung"); seitdem ist die Einstellung die einzige.
Den gespeicherten Schluessel speicher_quelle liest FOXhome nicht mehr, der Dialog traegt ihn unveraendert mit (Rueckweg aus der
Sicherung).

Kein Home Assistant im Kern: gelesen wird ueber lesen(entity_id) -> (zustand, attribute) oder None.

- einstellung(optionen): die Einstellung aus FOXhomes Optionen, tolerant (Falsches faellt weg und steht in fehler).
- schnappschuesse(e, lesen): je Speicher die Eigenschaften fuer die Bilanz (kern/haus_bilanz.Speicherliste), je Geraet gerundet und der
  Inhalt nicht unter 0 wie FOXcores Geraete aus zendure_ha (ha_live._device_snapshots). Summen und gewichteten Ladestand rechnet die
  Bilanz mit FOXcores fleet_math (kern/flotte.py), so wie FOXcore aus seinen Geraeten.
- speicher_fuer_zahlen(e, lesen): die Speicher fuer zahlen() (kern/haus_speicher.Speicher), das Ladeziel und die Abgabedecke (wie
  FOXcores _fleet_rollup: je Speicher mit Nennleistung und Ladestand die Nennleistung, wenn er ueber seinem Boden steht, sonst 0).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Tuple

from . import flotte
from . import haus_speicher as HS

# Die Schluessel in FOXhomes Optionen (config_flow.py, Schritt "speicher"). OPT_QUELLE ("foxcore" oder "einstellung") gilt seit Stufe 2d,
# Schritt 6 nicht mehr: gelesen wird er nicht, der Dialog traegt einen gespeicherten unveraendert mit (Rueckweg aus der Sicherung)
OPT_QUELLE = "speicher_quelle"
OPT_NETZ = "speicher_netz"
# Seit 0.22.1: das Vorzeichen des Netzzaehlers umdrehen. Nie in den Optionen gespeichert: migration.speicher_optionen reicht es aus dem
# Haupteintrag (kern/einrichtung.NETZ_UMGEDREHT) herein, nur als True.
OPT_NETZ_UMGEDREHT = "speicher_netz_umgedreht"
OPT_LADEZIEL = "speicher_ladeziel"
OPT_SPEICHER = "speicher_liste"
OPTIONEN = (OPT_QUELLE, OPT_NETZ, OPT_LADEZIEL, OPT_SPEICHER)

VORGABE_LADEZIEL = 100.0     # wie FOXcore ohne eingestelltes Ziel (bis Stufe 2d, Schritt 8 schatten_haus_speicher.speicher_bauen)
VORGABE_BODEN = 10.0         # wie kern/haus_speicher.Speicher
VORGABE_OBERGRENZE = 100.0   # wie FOXcore ohne max_soc_percent (bis Stufe 2d, Schritt 8 schatten_haus_speicher.obergrenzen)
MAX_SPEICHER = 4

# Je Speicher die Felder der Einstellung: Entitaet oder Zahl (Kapazitaet, Grenzen, Nennleistung) oder nur Entitaet (Messwerte)
ENTITAET_ODER_ZAHL = ("kapazitaet", "boden", "obergrenze", "abgabe")
NUR_ENTITAET = ("ladestand", "inhalt", "sonne", "laden", "entladen")
FELDER = ("ladestand", "kapazitaet", "inhalt", "boden", "obergrenze", "sonne", "laden", "entladen", "abgabe", "module")

# Umrechnung in die Einheit der Rechnung; eine andere Einheit gilt als falsch eingestellt (kein Wert)
_FAKTOR = {"W": {"W": 1.0, "kW": 1000.0}, "kWh": {"kWh": 1.0, "Wh": 0.001}, "%": {"%": 1.0}}

Lesen = Callable[[str], Optional[Tuple[Any, Any]]]


class SpeicherFehlt(Exception):
    """Ein Speicher ohne Boden oder Obergrenze: zahlen() rechnet in diesem Takt nicht (der Grund ist der Text)."""


@dataclass(frozen=True)
class Speicher:
    """Ein Speicher der Einstellung. Leer heisst: nicht eingestellt."""

    ladestand: str                    # Entitaet, %
    kapazitaet: Any = None            # Entitaet (kWh) oder Zahl
    inhalt: str = ""                  # Entitaet (kWh); leer: Kapazitaet * (Ladestand - Boden) / 100
    boden: Any = VORGABE_BODEN        # Entitaet (%) oder Zahl: darunter gibt er nichts ab
    obergrenze: Any = VORGABE_OBERGRENZE  # Entitaet (%) oder Zahl: darueber laedt er nicht
    sonne: str = ""                   # Entitaet (W): die Leistung seiner eigenen Module; leer: ohne
    laden: str = ""                   # Entitaet (W, >= 0): Laden des Akkus
    entladen: str = ""                # Entitaet (W, >= 0): Entladen des Akkus
    abgabe: Any = None                # Nennleistung der Abgabe (W), Entitaet oder Zahl; ohne zaehlt er nicht zur Abgabedecke
    module: bool = False              # eigene Module (FOXdures solar_fed: Solar-Pool der Projektion); ohne Angabe: mit Sonne-Entitaet


@dataclass(frozen=True)
class Einstellung:
    netz: str = ""                    # Entitaet (W, + Bezug): der Netzzaehler der Bilanz
    netz_umgedreht: bool = False      # seit 0.22.1: der Zaehler zaehlt den Bezug negativ, die Bilanz dreht ihn um
    ladeziel: float = VORGABE_LADEZIEL
    speicher: Tuple[Speicher, ...] = ()
    fehler: Tuple[str, ...] = ()

    @property
    def aktiv(self) -> bool:
        """Sie reicht: Netzzaehler und mindestens ein Speicher (bis Stufe 2d, Schritt 6 dazu die Quelle "einstellung")."""
        return bool(self.netz) and bool(self.speicher)


def _entitaet(wert: Any) -> str:
    text = str(wert or "").strip() if not isinstance(wert, (bool, int, float)) else ""
    return text if "." in text and " " not in text and flotte.number(text) is None else ""


def entitaet(wert: Any) -> str:
    """Eine Entitaet, wie die Einstellung sie liest (ohne Rand), sonst leer; fuer die Migration der Liste in die Teile (Stufe 4d, fuenfter
    Teil: kern/einrichtung.speicher_aus_liste), damit sie genau die Speicher uebernimmt, die die Einstellung las."""
    return _entitaet(wert)


def _entitaet_oder_zahl(wert: Any, vorgabe: Any) -> Any:
    if isinstance(wert, bool) or wert is None or wert == "":
        return vorgabe
    e = _entitaet(wert)
    if e:
        return e
    zahl = flotte.number(wert)
    return vorgabe if zahl is None else zahl


def einstellung(optionen: Any) -> Einstellung:
    """Die Einstellung aus FOXhomes Optionen; ein Speicher ohne Ladestand faellt weg. Leer (weder Netzzaehler noch Speicher) ist sie nicht
    eingestellt, ohne Fehler; halb eingestellt nennt fehler, was fehlt (netz, keine_speicher). Die Quelle (OPT_QUELLE) liest sie seit
    Stufe 2d, Schritt 6 nicht mehr (bis dahin galt ohne sie FOXcore, eine falsche war der Fehler quelle)."""
    o = optionen if hasattr(optionen, "get") else {}
    fehler: List[str] = []
    netz = _entitaet(o.get(OPT_NETZ))
    umgedreht = bool(netz) and o.get(OPT_NETZ_UMGEDREHT) is True  # seit 0.22.1, nur mit Netzzaehler
    ziel = flotte.number(o.get(OPT_LADEZIEL))
    if ziel is None:
        ziel = VORGABE_LADEZIEL
    liste = o.get(OPT_SPEICHER) or []
    if not isinstance(liste, (list, tuple)):
        fehler.append("speicher")
        liste = []
    speicher: List[Speicher] = []
    for i, roh in enumerate(liste):
        if i >= MAX_SPEICHER:
            fehler.append(f"speicher_{i + 1}_zu_viele")
            continue
        if not isinstance(roh, dict):
            fehler.append(f"speicher_{i + 1}")
            continue
        soc = _entitaet(roh.get("ladestand"))
        if not soc:
            fehler.append(f"speicher_{i + 1}_ladestand")
            continue
        speicher.append(Speicher(ladestand=soc, kapazitaet=_entitaet_oder_zahl(roh.get("kapazitaet"), None),
                                 inhalt=_entitaet(roh.get("inhalt")), boden=_entitaet_oder_zahl(roh.get("boden"), VORGABE_BODEN),
                                 obergrenze=_entitaet_oder_zahl(roh.get("obergrenze"), VORGABE_OBERGRENZE),
                                 sonne=_entitaet(roh.get("sonne")), laden=_entitaet(roh.get("laden")),
                                 entladen=_entitaet(roh.get("entladen")), abgabe=_entitaet_oder_zahl(roh.get("abgabe"), None),
                                 module=roh["module"] if isinstance(roh.get("module"), bool) else bool(_entitaet(roh.get("sonne")))))
    if speicher and not netz:
        fehler.append("netz")
    if netz and not speicher:
        fehler.append("keine_speicher")
    return Einstellung(netz=netz, netz_umgedreht=umgedreht, ladeziel=ziel, speicher=tuple(speicher), fehler=tuple(fehler))


def wert(lesen: Lesen, quelle: Any, einheit: str) -> Optional[float]:
    """Eine Zahl aus der Einstellung: eine Zahl so, wie sie steht; eine Entitaet ueber lesen, umgerechnet in `einheit` (W aus kW, kWh aus
    Wh). Ohne Angabe der Einheit gilt die Zahl wie eingestellt (Grenzen als number-Entitaet tragen oft keine). Eine Entitaet ohne Zahl
    (unbekannt, nicht verfuegbar, nicht da) oder mit einer anderen Einheit: None."""
    if quelle is None or isinstance(quelle, bool) or quelle == "":
        return None
    if isinstance(quelle, (int, float)):
        return float(quelle) if quelle == quelle else None
    gelesen = lesen(quelle)
    if not gelesen:
        return None
    zustand, attribute = gelesen
    zahl = flotte.number(zustand)
    if zahl is None:
        return None
    ist = (attribute or {}).get("unit_of_measurement") if hasattr(attribute or {}, "get") else None
    if ist in (None, ""):
        return zahl
    faktor = _FAKTOR.get(einheit, {}).get(ist)
    return None if faktor is None else zahl * faktor


def _gerundet(zahl: Optional[float], stellen: int) -> Optional[float]:
    return None if zahl is None else round(zahl, stellen)


def schnappschuesse(e: Einstellung, lesen: Lesen) -> List[dict]:
    """Je Speicher die Eigenschaften fuer kern/haus_bilanz.Speicherliste, in der Reihenfolge der Einstellung. Fehlt ein Wert, steht None;
    die Bilanz summiert dann die anderen (fleet_math: "keine Daten" ist nicht 0). Ohne eigene Entitaet ist der Inhalt, was ueber dem Boden
    liegt (wie FOXcores Haushaltszahl available_reserve_kwh, ha_foxdure.py _fleet_rollup). Je Geraet gerundet wie FOXcores Geraete aus
    zendure_ha (ha_live._device_snapshots: Leistungen und Ladestand auf 1, Inhalt und Kapazitaet auf 2 Stellen, der Inhalt nicht unter 0),
    damit FOXhome aus denselben Zustaenden dieselben Summen bildet wie FOXcore."""
    aus: List[dict] = []
    for s in e.speicher:
        soc = wert(lesen, s.ladestand, "%")
        kapazitaet = wert(lesen, s.kapazitaet, "kWh")
        if s.inhalt:
            inhalt = wert(lesen, s.inhalt, "kWh")
        else:
            boden = wert(lesen, s.boden, "%")
            inhalt = (kapazitaet * (soc - boden) / 100 if kapazitaet is not None and soc is not None and boden is not None else None)
        aus.append({"solar_power_w": _gerundet(wert(lesen, s.sonne, "W"), 1) if s.sonne else None,
                    "battery_charge_flow_w": _gerundet(wert(lesen, s.laden, "W"), 1),
                    "battery_discharge_w": _gerundet(wert(lesen, s.entladen, "W"), 1),
                    "soc_percent": _gerundet(soc, 1),
                    "battery_available_kwh": None if inhalt is None else round(max(0.0, inhalt), 2),
                    "battery_capacity_kwh": _gerundet(kapazitaet, 2)})
    return aus


def speicher_fuer_zahlen(e: Einstellung, lesen: Lesen) -> Tuple[List[HS.Speicher], float, Optional[float]]:
    """Die Speicher fuer zahlen() (Schluessel speicher_1, speicher_2, ... in der Reihenfolge der Einstellung), das Ladeziel und die
    Abgabedecke. Ohne Boden oder Obergrenze (Entitaet ohne Zahl) wirft es SpeicherFehlt. Die Abgabedecke wie FOXcores _fleet_rollup
    (ha_foxdure.py 4119-4272, device_rated_discharge_w): ausgewertet wird ein Speicher mit Nennleistung und Ladestand (ohne Ladestand ist
    er nicht erreichbar, wie dort ein Geraet ohne soc_percent); er zaehlt mit seiner Nennleistung, wenn der Ladestand ueber dem Boden liegt,
    sonst mit 0; ohne einen ausgewerteten Speicher None. Auf ganze Watt gerundet wie dort (round(x, 0), eine Kommazahl)."""
    liste: List[HS.Speicher] = []
    decke_teile: List[float] = []
    for i, s in enumerate(e.speicher):
        soc = wert(lesen, s.ladestand, "%")
        boden = wert(lesen, s.boden, "%")
        obergrenze = wert(lesen, s.obergrenze, "%")
        if boden is None:
            raise SpeicherFehlt(f"speicher_{i + 1}_boden")
        if obergrenze is None:
            raise SpeicherFehlt(f"speicher_{i + 1}_obergrenze")
        liste.append(HS.Speicher(schluessel=f"speicher_{i + 1}", kapazitaet_kwh=wert(lesen, s.kapazitaet, "kWh"), ladestand_prozent=soc,
                                 boden_prozent=boden, max_prozent=obergrenze, mit_modulen=bool(s.module)))
        abgabe = wert(lesen, s.abgabe, "W")
        if abgabe is not None and soc is not None:
            decke_teile.append(max(0.0, abgabe) if soc > boden else 0.0)
    decke = HS._round(sum(decke_teile), 0) if decke_teile else None
    return liste, e.ladeziel, decke
