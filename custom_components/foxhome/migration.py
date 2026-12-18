"""Der Haushalt in HAs Eintrag (Stufe 4c der Gliederung, 11.12.2026; Plan docs/gliederung_plan_2026-12-08.md, Abschnitte 4 und 7 "Stufe 4";
ohne eigenes Ja auf die Freigabe des Betreibers vom 11.12.2026).

Die Migration 1.1 -> 1.2 (`nach_1_2`, aus async_migrate_entry): Der Haupteintrag des Bestands kommt in die Daten des Eintrags, Auto und
Wallbox werden Untereintraege (kern/einrichtung.untereintraege), und ihre Geraete FOXcar und FOXcar Box ziehen samt Entitaeten dorthin:
erst die Entitaeten, dann das Geraet (die vorsichtige Reihenfolge; in der Probe mit HA 2026.10.4 machte die umgekehrte keinen
Unterschied, werkzeuge/eintrag_ha.py). Die entity_ids, unique_ids und Geraete-IDs bleiben. Wiederholbar: was schon da ist, bleibt; erst wenn alles steht, bekommt der Eintrag die Version 1.2. Wirft etwas,
bleibt er 1.1 und laedt wie bisher aus dem Bestand, der naechste Start versucht es wieder.

Die Geraete (`geraete_abgleichen`, bei jeder Einrichtung ab 1.2, vor den Plattformen): Ihre Untereintraege folgen FOXdevs Geraeteliste
(kern/einrichtung.geraete_abgleich), bis die Einrichtung sie selbst traegt (4d). Ein neuer Untereintrag bekommt das Geraet "FOXdev <Name>",
das es schon gibt, samt Entitaeten, und dessen Kennung ohne die Dose (teile.haushaltsgeraet_teil). Einen, den die Liste nicht mehr nennt,
loescht FOXhome nicht: er bleibt mit Geraet und Entitaeten, wie bisher die Eintraege eines entfernten Geraets in der Registry, und kommt
das Geraet wieder, nimmt es ihn wieder. So loescht auch eine leere oder unlesbare Liste nichts; entfernen kann ihn der Betreiber (mit 4d
ueber den Dialog). Nur mit geladener Liste (FOXdev bereit): sonst bleibt alles, wie es ist. Die unique_id der Zyklusdauer behaelt die
Dose, an der das Geraet angelegt wurde: seit Stufe 4e, drittem Teil (16.12.2026, Ablage je Geraet), ist sie sein fester Schluessel
(kern/einrichtung.geraet_schluessel, in der Kennung des Untereintrags), auch wenn es im Dialog auf eine andere Dose umzieht.

Die Plattformen legen jede Entitaet im Untereintrag ihres Teils an (teile.hinzufuegen), sonst haengte HA sie bei jedem Start zurueck. Der
Rueckweg mit der alten Fassung laedt (eine hoehere Nebenversion haelt sie nicht auf): Sie legt ihre Entitaeten ohne Untereintrag an, HA
haengt sie und ihre Geraete zurueck, die entity_ids bleiben; fuer die Haushaltsgeraete legt sie Geraete mit der alten Kennung an.

Seit Stufe 4d, zweitem Teil (11.12.2026), traegt die Einrichtung die Geraete (Eintragsversion 1.3): Der Dialog "Geraet" legt sie an und
aendert sie, entfernt werden sie mit HAs eigenem Entfernen des Untereintrags (HA nimmt Geraet und Entitaeten mit), und FOXdevs Liste
folgt den Untereintraegen (geraete_eigen.geraete_aus_einrichtung, bei jeder Einrichtung vor dem ersten Takt). Die Migration 1.2 -> 1.3
(`nach_1_3`) gleicht dafuer ein letztes Mal in der alten Richtung ab, mit FOXdevs gespeicherter Liste: was die Liste nennt, bekommt seinen
Untereintrag, und einen, den sie nicht nennt, entfernt sie (bis dahin war die Liste die Wahrheit). Ohne gespeicherte Liste (FOXdev war
nie bereit) bleiben die Untereintraege, wie sie sind. Der Rueckweg mit der Fassung von 4c laedt 1.3 (hoehere Nebenversion) und gleicht
in der alten Richtung ab; weil die Liste den Untereintraegen folgt, aendert das nichts.

Seit Stufe 4d, drittem Teil (11.12.2026), ist die Wallbox ein Dialog, und ihr Zugang steht im Teil (Eintragsversion 1.4). Die Migration
1.3 -> 1.4 (`nach_1_4`) zieht Adresse, Benutzer und Passwort aus den Optionen in die Daten des Untereintrags der Wallbox, dort unter den
Schluesseln des Teils (kern/einrichtung.BOX_ZUGANG; in den Optionen hiessen sie nach der Box, `ZUGANG_DER_OPTIONEN`): erst in den
Untereintrag, dann aus den Optionen (bricht es dazwischen ab, steht er zweimal, nie keinmal). Ohne Wallbox bleiben die Optionen, wie sie sind. Der Rueckweg mit einer Fassung vor 4d, drittem Teil, laedt 1.4, findet den Zugang
aber nicht mehr in den Optionen: Die Box laeuft dann ohne ihre Schnittstelle, bis der Betreiber ihn dort wieder eintraegt (oder die Ablage
der Eintraege aus der Sicherung vor dem Einspielen zurueckkommt).

Seit Stufe 4d, fuenftem Teil (11.12.2026), sind die Speicher Teile (Eintragsversion 1.5): je Speicher ein Untereintrag (Dialog "Speicher",
kern/einrichtung.speicher_teil), in den Optionen bleiben Netzzaehler und Ladeziel. Die Migration 1.4 -> 1.5 (`nach_1_5`) macht aus jedem
Eintrag der Liste in den Optionen einen Untereintrag ("Speicher 1", "Speicher 2", ... in der Reihenfolge der Liste, die Daten, wie sie
sind; gezaehlt die uebernommenen): erst die Untereintraege, dann die Liste aus den Optionen. Wiederholbar: einen Speicher, den es schon gibt (dieselbe Kennung), legt
sie nicht noch einmal an. Ein Eintrag ohne Ladestand oder einer, dessen Ladestand schon ein Speicher hat, bleibt weg (die Einstellung
liess ihn schon immer weg bzw. rechnete ihn doppelt) und wird gezaehlt. Die Einstellung liest ab 1.5 die Untereintraege
(`speicher_optionen`). Der Rueckweg mit einer Fassung vor dem fuenften Teil laedt 1.5, findet aber keine Liste: Haus- und Speicherzahlen
bleiben dann leer, bis die Sicherung vor dem Einspielen zurueckkommt.

Seit dem dritten Abschnitt des fuenften Teils (11.12.2026, Eintragsversion 1.6) stehen Netzzaehler und Ladeziel der Speicher im
Haupteintrag: der Netzzaehler als die Rolle, die die Karte schon las (kern/einrichtung.NETZ), das Ladeziel als eigenes Feld
(kern/einrichtung.HAUPT_LADEZIEL); beides aendert HAs "Neu konfigurieren" am Eintrag. Die Migration 1.5 -> 1.6 (`nach_1_6`) nimmt beides
aus den Optionen, in einem Schritt mit den Daten. Nennen Optionen und Haupteintrag verschiedene Netzzaehler, wartet sie
(`NetzzaehlerUneins`): Der Eintrag bleibt 1.5 und rechnet wie bisher, bis einer der beiden angeglichen ist. Ab 1.6 liest die Einstellung
beides aus den Daten (`speicher_optionen`). Der Rueckweg mit einer Fassung davor laedt 1.6, findet aber keinen Netzzaehler in den
Optionen: Haus- und Speicherzahlen bleiben leer, bis die Sicherung vor dem Einspielen zurueckkommt.

Seit Stufe 5c2b (12.12.2026, Eintragsversion 1.7) nennt der Untereintrag des Autos nur noch, was FOXhome am Auto liest oder ruft: die
Quellen, die Vorlagen von FOXcar, den Kalender, die Kennung der Meldung, Name und Modell. Die inneren Werte von 1, 2, 3a und 4a haelt
FOXhome seit der Uebernahme im eigenen Speicher, die zwoelf Einstellungen seit 5c1, Parkplatz und km-Versatz seit 5c2a; ihre Helfer
waren nur noch Saat fuer einen Start ohne Speicher und Rueckkanal. Die Migration 1.6 -> 1.7 (`nach_1_7`) nimmt diese Rollen
(`SAAT_ROLLEN`) aus den Daten des Untereintrags; die Helfer in HA bleiben, bis der Betreiber sie freigibt. Ohne Speicher beginnt
FOXhome seitdem mit den Vorgaben. Scheitert sie, bleibt der Eintrag 1.6: Die Rollen stehen dann noch da, aber keine Fassung ab 5c2b
liest sie. Der Rueckweg mit einer Fassung davor laedt 1.7, findet die Rollen aber nicht: FOXcar (Schatten, Meldungen, Laden,
Fahrtenbuch) laesst sich dann nicht einrichten, bis die Sicherung vor dem Einspielen zurueckkommt.
"""

from __future__ import annotations

import logging
from types import MappingProxyType
from typing import Any, Dict, Iterable, Optional, Tuple

from homeassistant.config_entries import ConfigSubentry
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from . import bestand, teile
from .const import ELLI_ADRESSE, ELLI_BENUTZER, ELLI_PASSWORT
from .kern import einrichtung as E
from .kern import flotte
from .kern import speicher_eigenschaften as SE

_LOGGER = logging.getLogger(__name__)

VERSION = 1
NEBENVERSION_HAUSHALT = 2  # 1.2: der Haushalt in den Daten und Untereintraegen des Eintrags (4c)
NEBENVERSION_GERAETE = 3  # 1.3: die Einrichtung traegt die Geraete, FOXdevs Liste folgt ihr (4d, zweiter Teil)
NEBENVERSION_WALLBOX = 4  # 1.4: die Wallbox ist ein Dialog, ihr Zugang steht im Teil (4d, dritter Teil)
NEBENVERSION_SPEICHER = 5  # 1.5: die Speicher sind Teile, in den Optionen bleiben Netzzaehler und Ladeziel (4d, fuenfter Teil)
NEBENVERSION_NETZ = 6  # 1.6: Netzzaehler und Ladeziel der Speicher im Haupteintrag, nicht mehr in den Optionen (4d, fuenfter Teil, 5c)
NEBENVERSION_SAAT = 7  # 1.7: die Saat-Rollen des Autos sind weg (Stufe 5c2b)
NEBENVERSION = NEBENVERSION_SAAT  # die Version, die diese Fassung schreibt
# Stufe 5c2b (12.12.2026): was die Migration 1.6 -> 1.7 aus dem Untereintrag des Autos nimmt. Bis dahin standen die Rollen in
# kern/einrichtung.AUTO_GELESEN (die Helfer und Merkzettel) oder waren Ziele (Waechter, Parkplatz, km-Versatz, Lademodus, Abfahrten).
SAAT_ROLLEN: Tuple[str, ...] = (
    # die inneren Werte der Ladestand-Schaetzung (Baustein 1)
    "anker", "anker_zeit", "zaehler_anker", "topf_anker", "quelle", "versatz", "versatz_zeit", "punkte_je_kwh", "boxstrom_laden",
    "boxstrom_heizen", "boxstrom_neben", "boxstrom_offen", "boxstrom_fenster", "boxstrom_zaehlerstand", "boxstrom_klasse",
    "boxstrom_fenster_start",
    # die inneren Werte von Anzeige und Meldungen (Baustein 2)
    "ladetimer_merker", "seit_ladung", "waechter_merker", "reicht_tage", "pro_tag",
    # die Merker von Laden steuern (3a)
    "ladefrage", "vorklima_merker", "leistung_vorher",
    # die Merkzettel des Fahrtenbuchs (4a)
    "fahrt", "fahrt_wartet", "fahrt_wartet2", "parkplatz_merker", "app_wach", "standzeit_merker",
    # die zwoelf Einstellungen (seit 5c1 foxcar_einstellungen.py)
    "vorlauf", "reserve", "akku_netto", "vk1_an", "vk1_zeit", "vk1_tage", "vk2_an", "vk2_zeit", "vk2_tage", "waechter", "lademodus",
    "nachladen_knopf",
    # Parkplatz und km-Versatz (seit 5c2a im Speicher des Fahrtenbuchs)
    "parkplatz_breite", "parkplatz_laenge", "km_versatz",
)
GERAETE_DER_TEILE: Tuple[Tuple[str, str], ...] = ((teile.FOXCAR, E.AUTO), (teile.FOXCAR_BOX, E.WALLBOX))
# der Zugang der Box: je Wert der Schluessel in den Optionen (bis 1.3, nach der Box benannt) und der im Teil Wallbox (ab 1.4, ohne Marke)
ZUGANG_DER_OPTIONEN: Tuple[Tuple[str, str], ...] = ((ELLI_ADRESSE, E.BOX_ADRESSE), (ELLI_BENUTZER, E.BOX_BENUTZER),
                                                    (ELLI_PASSWORT, E.BOX_PASSWORT))


def ist_1_2(entry: Any) -> bool:
    """Ob der Eintrag schon den Haushalt traegt (Version 1.2 oder eine spaetere Nebenversion)."""
    return getattr(entry, "version", 1) == VERSION and (getattr(entry, "minor_version", 1) or 1) >= NEBENVERSION_HAUSHALT


def traegt_geraete(entry: Any) -> bool:
    """Ob die Einrichtung die Geraete traegt (Version 1.3 oder spaeter): dann folgt FOXdevs Liste den Untereintraegen."""
    return getattr(entry, "version", 1) == VERSION and (getattr(entry, "minor_version", 1) or 1) >= NEBENVERSION_GERAETE


def traegt_zugang(entry: Any) -> bool:
    """Ob der Zugang der Box im Teil Wallbox steht (Version 1.4 oder spaeter); sonst steht er in den Optionen."""
    return getattr(entry, "version", 1) == VERSION and (getattr(entry, "minor_version", 1) or 1) >= NEBENVERSION_WALLBOX


def traegt_speicher(entry: Any) -> bool:
    """Ob die Speicher Teile sind (Version 1.5 oder spaeter); sonst stehen sie in der Liste der Optionen."""
    return getattr(entry, "version", 1) == VERSION and (getattr(entry, "minor_version", 1) or 1) >= NEBENVERSION_SPEICHER


def traegt_netz(entry: Any) -> bool:
    """Ob Netzzaehler und Ladeziel der Speicher im Haupteintrag stehen (Version 1.6 oder spaeter); sonst in den Optionen."""
    return getattr(entry, "version", 1) == VERSION and (getattr(entry, "minor_version", 1) or 1) >= NEBENVERSION_NETZ


def speicher_optionen(entry: Any) -> Dict[str, Any]:
    """Die Optionen, wie die Speicher-Einstellung sie liest (kern/speicher_eigenschaften.einstellung): ab 1.5 die Optionen mit der Liste
    aus den Untereintraegen der Speicher (ihre Daten, in ihrer Reihenfolge), sonst die Optionen, wie sie sind. Ab 1.6 kommen
    Netzzaehler und Ladeziel aus dem Haupteintrag (den Daten des Eintrags), nie aus den Optionen; den Netzzaehler nur, wenn es Speicher
    gibt (ohne sie gehoert er allein der Karte, und die Einstellung bleibt leer statt halb)."""
    optionen = dict(getattr(entry, "options", None) or {})
    if not traegt_speicher(entry):
        return optionen
    teile = E.haushalt_aus_eintrag(None, (getattr(entry, "subentries", None) or {}).values()).von(E.SPEICHER)
    if traegt_netz(entry):
        daten = getattr(entry, "data", None) or {}
        optionen = {k: v for k, v in optionen.items() if k not in (SE.OPT_NETZ, SE.OPT_LADEZIEL, SE.OPT_NETZ_UMGEDREHT)}
        if teile and daten.get(E.NETZ) not in (None, ""):
            optionen[SE.OPT_NETZ] = daten[E.NETZ]
            if E.netz_umgedreht(daten):  # seit 0.22.1: das Vorzeichen des Netzzaehlers fuer die Bilanz
                optionen[SE.OPT_NETZ_UMGEDREHT] = True
        if daten.get(E.HAUPT_LADEZIEL) not in (None, ""):
            optionen[SE.OPT_LADEZIEL] = daten[E.HAUPT_LADEZIEL]
    return {**optionen, SE.OPT_SPEICHER: [dict(t.daten) for t in teile]}


class NetzzaehlerUneins(Exception):
    """Die Optionen nennen fuer die Speicher einen anderen Netzzaehler als der Haupteintrag: die Migration auf 1.6 wartet, bis beide
    gleich sind (oder einer leer ist). Traegt keinen Wert."""


def nach_1_7(hass: Any, entry: Any) -> Dict[str, int]:
    """Die Migration 1.6 -> 1.7 ohne die Version selbst (die setzt async_migrate_entry): die Saat-Rollen (SAAT_ROLLEN) aus den Daten der
    Untereintraege des Autos; alles andere bleibt, wie es ist. Ohne Auto oder ohne eine dieser Rollen aendert sich nichts. Wiederholbar.
    Gibt zurueck, was geschah (nur Zahlen, nie eine Entitaet)."""
    befund = {"autos": 0, "weg": 0}
    for u in list((getattr(entry, "subentries", None) or {}).values()):
        if u.subentry_type != E.AUTO:
            continue
        befund["autos"] += 1
        daten = dict(u.data)
        weg = [r for r in SAAT_ROLLEN if r in daten]
        if weg:
            hass.config_entries.async_update_subentry(entry, u, data={k: v for k, v in daten.items() if k not in SAAT_ROLLEN})
            befund["weg"] += len(weg)
    return befund


def nach_1_6(hass: Any, entry: Any) -> Dict[str, int]:
    """Die Migration 1.5 -> 1.6 ohne die Version selbst (die setzt async_migrate_entry): Netzzaehler und Ladeziel der Speicher aus den
    Optionen in die Daten des Eintrags (den Haupteintrag), die Schluessel der Speicher-Einstellung aus den Optionen, beides in einem
    Schritt (HAs async_update_entry schreibt Daten und Optionen zusammen). Der Netzzaehler zieht nur, wo der Haupteintrag keinen hat;
    nennt der denselben, bleibt er; nennt er einen anderen, wirft sie NetzzaehlerUneins und aendert nichts. Das Ladeziel zieht als die
    Zahl, die die Einstellung las (keine Zahl: es faellt weg, wie die Einstellung es schon wegliess). Gibt zurueck, was geschah (nur
    Zahlen, nie eine Entitaet)."""
    optionen = dict(getattr(entry, "options", None) or {})
    daten = dict(getattr(entry, "data", None) or {})
    netz = SE.entitaet(optionen.get(SE.OPT_NETZ))
    haupt = str(daten.get(E.NETZ) or "").strip()
    if netz and haupt and netz != haupt:
        raise NetzzaehlerUneins()
    befund = {"netz": int(bool(netz) and not haupt), "netz_gleich": int(bool(netz) and netz == haupt), "ladeziel": 0, "weg": 0}
    if netz and not haupt:
        daten[E.NETZ] = netz
    ziel = flotte.number(optionen.get(SE.OPT_LADEZIEL))
    if ziel is not None:
        daten[E.HAUPT_LADEZIEL] = ziel
        befund["ladeziel"] = 1
    befund["weg"] = sum(k in optionen for k in SE.OPTIONEN)
    hass.config_entries.async_update_entry(entry, data=daten, options={k: v for k, v in optionen.items() if k not in SE.OPTIONEN})
    return befund


def nach_1_5(hass: Any, entry: Any) -> Dict[str, int]:
    """Die Migration 1.4 -> 1.5 ohne die Version selbst (die setzt async_migrate_entry): aus jedem Eintrag der Liste in den Optionen ein
    Untereintrag, erst sie, dann die Liste aus den Optionen. Gibt zurueck, was geschah (nur Zahlen)."""
    optionen = dict(getattr(entry, "options", None) or {})
    liste = optionen.get(SE.OPT_SPEICHER)
    befund = {"speicher": 0, "schon_da": 0, "ohne_ladestand": 0, "doppelt": 0, "keine_liste": 0}
    if SE.OPT_SPEICHER not in optionen:
        return befund
    befund["keine_liste"] = int(not isinstance(liste, (list, tuple)))
    kennungen = set()
    for roh in liste if isinstance(liste, (list, tuple)) else ():
        t = E.speicher_aus_liste(roh, len(kennungen) + 1)  # gezaehlt werden die uebernommenen
        if t is None:
            befund["ohne_ladestand"] += 1
        elif t.kennung in kennungen:
            befund["doppelt"] += 1
        else:
            kennungen.add(t.kennung)
            befund["schon_da" if untereintrag(entry, kennung=t.kennung) is not None else "speicher"] += 1
            _anlegen(hass, entry, t)
    hass.config_entries.async_update_entry(entry, options={k: v for k, v in optionen.items() if k != SE.OPT_SPEICHER})
    return befund


def zugang(entry: Any) -> Dict[str, Any]:
    """Der Zugang der Box mit den Schluesseln der Optionen (wie const.elli_zugang sie liest): ab 1.4 aus dem Teil Wallbox, sonst aus den
    Optionen."""
    if traegt_zugang(entry):
        teil = E.box_zugang(E.haushalt_aus_eintrag(None, (getattr(entry, "subentries", None) or {}).values()))
        return {o: teil[t] for o, t in ZUGANG_DER_OPTIONEN if t in teil}
    optionen = getattr(entry, "options", None) or {}
    return {o: optionen[o] for o, _ in ZUGANG_DER_OPTIONEN if o in optionen}


def nach_1_4(hass: Any, entry: Any) -> Dict[str, int]:
    """Die Migration 1.3 -> 1.4 ohne die Version selbst (die setzt async_migrate_entry): der Zugang der Box aus den Optionen in den
    Untereintrag der Wallbox, erst dorthin, dann aus den Optionen. Ohne Zugang in den Optionen oder ohne Wallbox aendert sich nichts. Ein
    leerer Wert zieht nicht mit; was im Untereintrag schon steht, ueberschreibt der aus den Optionen nicht. Adresse und Benutzer ohne
    Rand, das Passwort, wie es ist (der Optionsdialog kuerzte es nie). Gibt zurueck, was geschah (nur Zahlen, nie ein Wert)."""
    optionen = dict(getattr(entry, "options", None) or {})
    zugang_alt = {t: optionen[o] for o, t in ZUGANG_DER_OPTIONEN if o in optionen}  # mit den Schluesseln des Teils
    box = next(((sid, u) for sid, u in (entry.subentries or {}).items() if u.subentry_type == E.WALLBOX), None)
    if not zugang_alt or box is None:
        return {"gezogen": 0, "ohne_wallbox": int(bool(zugang_alt) and box is None)}
    _sid, u = box
    daten = dict(u.data)
    gezogen = 0
    for k, wert in zugang_alt.items():
        if isinstance(wert, str) and wert.strip() and not str(daten.get(k) or "").strip():
            daten[k] = wert if k == E.BOX_PASSWORT else wert.strip()
            gezogen += 1
    if daten != dict(u.data):
        hass.config_entries.async_update_subentry(entry, u, data=daten)
    hass.config_entries.async_update_entry(entry, options={k: v for k, v in optionen.items() if k not in dict(ZUGANG_DER_OPTIONEN)})
    return {"gezogen": gezogen, "ohne_wallbox": 0}


def geraete_der_einrichtung(entry: Any) -> Tuple[E.Teil, ...]:
    """Die Geraete der Einrichtung (ihre Untereintraege, in ihrer Reihenfolge) als Teile."""
    return E.haushalt_aus_eintrag(None, (getattr(entry, "subentries", None) or {}).values()).von(E.GERAET)


def haushalt(entry: Any) -> Optional[E.Haushalt]:
    """Der Haushalt aus dem Eintrag ab 1.2, ohne die Geraete (die meldet FOXdev dem Ausfuehrer, wie bisher: wer keine gemeldet hat, darf
    keine Dose); vor der Migration None (dann der Bestand)."""
    if not ist_1_2(entry):
        return None
    h = E.haushalt_aus_eintrag(getattr(entry, "data", None), (getattr(entry, "subentries", None) or {}).values())
    return E.mit_geraeten(h, ())


def zusammenfassung(entry: Any) -> Dict[str, Any]:
    """Fuers Lesesystem (Attribut eintrag): die Version des Eintrags und wie viele Untereintraege es je Art gibt (ohne Daten)."""
    je_art: Dict[str, int] = {}
    for u in (getattr(entry, "subentries", None) or {}).values():
        je_art[u.subentry_type] = je_art.get(u.subentry_type, 0) + 1
    return {"version": f"{getattr(entry, 'version', 1)}.{getattr(entry, 'minor_version', 1)}", "untereintraege": dict(sorted(je_art.items()))}


def untereintrag(entry: Any, *, art: Optional[str] = None, kennung: Optional[str] = None) -> Optional[str]:
    """Die ID des ersten Untereintrags dieser Art und/oder Kennung (unique_id), sonst None."""
    for sid, u in (getattr(entry, "subentries", None) or {}).items():
        if (art is None or u.subentry_type == art) and (kennung is None or u.unique_id == kennung):
            return sid
    return None


def _anlegen(hass: Any, entry: Any, t: E.Teil) -> str:
    sid = untereintrag(entry, kennung=t.kennung)
    if sid is None:
        u = ConfigSubentry(data=MappingProxyType(dict(t.daten)), subentry_type=t.art, title=t.titel, unique_id=t.kennung)
        hass.config_entries.async_add_subentry(entry, u)
        sid = u.subentry_id
    return sid


def umhaengen(hass: Any, entry: Any, geraet_id: str, sid: str, kennungen: Optional[set] = None) -> int:
    """Haengt ein Geraet dieses Eintrags samt seinen Entitaeten an den Untereintrag sid: erst die Entitaeten, dann das Geraet; mit
    kennungen bekommt das Geraet diese statt seiner bisherigen. Gibt die Zahl der umgehaengten Entitaeten zurueck."""
    ent_reg, dev_reg = er.async_get(hass), dr.async_get(hass)
    n = 0
    for e in er.async_entries_for_device(ent_reg, geraet_id, include_disabled_entities=True):
        if e.config_entry_id == entry.entry_id and e.config_subentry_id != sid:
            ent_reg.async_update_entity(e.entity_id, config_entry_id=entry.entry_id, config_subentry_id=sid)
            n += 1
    geraet = dev_reg.async_get(geraet_id)
    if geraet is None:
        return n
    aenderung: Dict[str, Any] = {}
    if getattr(geraet, "config_subentry_id", None) != sid:
        aenderung["new_config_subentry_id"] = sid
    if kennungen is not None and set(geraet.identifiers) != set(kennungen):
        aenderung["new_identifiers"] = set(kennungen)
    if aenderung:
        dev_reg.async_update_device(geraet_id, **aenderung)
    return n


def _geraet(hass: Any, entry: Any, kennung: tuple) -> Optional[Any]:
    """Das Geraet dieses Eintrags mit der Kennung, sonst None. HA 2026.10 kuendigt async_get_device ab (Kennungen sind nur noch je
    Eintrag eindeutig); ohne den Ersatz (aeltere Fassungen) die alte Suche."""
    register = dr.async_get(hass)
    suche = getattr(register, "async_get_device_by_identifier", None)
    geraet = suche(kennung, entry.entry_id) if suche is not None else register.async_get_device(identifiers={kennung})
    return geraet if geraet is not None and getattr(geraet, "config_entry_id", None) == entry.entry_id else None


def nach_1_2(hass: Any, entry: Any) -> Dict[str, int]:
    """Die Migration 1.1 -> 1.2 ohne die Version selbst (die setzt async_migrate_entry, wenn das hier durchlief). Gibt zurueck, was
    geschah."""
    h = bestand.haushalt()
    daten = {**dict(getattr(entry, "data", None) or {}), **E.eintrag_daten(h)}
    if daten != dict(getattr(entry, "data", None) or {}):
        hass.config_entries.async_update_entry(entry, data=daten)
    vorher = len(getattr(entry, "subentries", None) or {})
    for t in E.untereintraege(h):
        _anlegen(hass, entry, t)
    umgehaengt = 0
    for teil, art in GERAETE_DER_TEILE:
        sid = untereintrag(entry, art=art)
        geraet = _geraet(hass, entry, teile.kennung(entry.entry_id, teil))
        if sid is not None and geraet is not None:
            umgehaengt += umhaengen(hass, entry, geraet.id, sid)
    return {"untereintraege": len(entry.subentries) - vorher, "entitaeten": umgehaengt}


def geraete_abgleichen(hass: Any, entry: Any, soll: Iterable[E.Teil]) -> Dict[str, int]:
    """Die Untereintraege der Geraete folgen FOXdevs Geraeteliste (soll: ihre Teile, wie der Ausfuehrer sie gemeldet bekam): neue
    kommen dazu, geaenderte bekommen Titel und Daten, nicht mehr genannte bleiben (zaehlen als "ohne_liste"); danach haengt jedes Geraet
    "FOXdev <Name>" mit der alten Kennung (die Dose darin) samt Entitaeten an seinen Untereintrag und bekommt die Kennung ohne Dose. Gibt
    zurueck, was geschah."""
    vorhanden = [E.Teil(u.subentry_type, u.unique_id, u.title, dict(u.data)) for u in (entry.subentries or {}).values()
                 if u.subentry_type == E.GERAET and isinstance(u.unique_id, str) and u.unique_id]
    dazu, aendern, weg = E.geraete_abgleich(vorhanden, soll)
    for t in dazu:
        _anlegen(hass, entry, t)
    for t in aendern:
        sid = untereintrag(entry, art=E.GERAET, kennung=t.kennung)
        hass.config_entries.async_update_subentry(entry, entry.subentries[sid], title=t.titel, data=dict(t.daten))
    # weg: bleibt (siehe oben); nur gezaehlt
    return {"dazu": len(dazu), "aendern": len(aendern), "ohne_liste": len(weg), "umgehaengt": geraete_umhaengen(hass, entry)}


def geraete_umhaengen(hass: Any, entry: Any) -> int:
    """Haengt jedes Geraet "FOXdev <Name>" mit der alten Kennung (die Dose darin) samt Entitaeten an den Untereintrag seines Geraets und
    gibt ihm die Kennung ohne Dose (teile.haushaltsgeraet_teil); ein Geraet, das die neue Kennung schon hat, bleibt. Die alte Kennung
    nennt den Schluessel des Geraets (seit Stufe 4e aus der Kennung des Untereintrags; bei jedem bisherigen Geraet die Dose, an der es
    angelegt wurde), nicht die Dose von heute. Gibt zurueck, wie viele umgehaengt wurden."""
    umgehaengt = 0
    for sid, u in entry.subentries.items():
        schluessel = E.geraet_schluessel(u.unique_id, u.data) if u.subentry_type == E.GERAET else None
        if not schluessel:
            continue
        neu = teile.kennung(entry.entry_id, teile.HAUSHALTSGERAET + sid)
        alt = _geraet(hass, entry, teile.kennung(entry.entry_id, teile.haushaltsgeraet(schluessel)))
        if alt is not None and _geraet(hass, entry, neu) is None:
            umhaengen(hass, entry, alt.id, sid, kennungen={neu})
            umgehaengt += 1
    return umgehaengt


def nach_1_3(hass: Any, entry: Any, soll: Optional[Iterable[E.Teil]]) -> Dict[str, int]:
    """Die Migration 1.2 -> 1.3 ohne die Version selbst (die setzt async_migrate_entry, wenn das hier durchlief): die Untereintraege der
    Geraete folgen ein letztes Mal FOXdevs Liste (soll: ihre Teile, wie FOXdev sie dem Ausfuehrer meldet), auch im Weglassen: einen
    Untereintrag, den die Liste nicht nennt, entfernt HA samt Geraet und Entitaeten. soll None (keine gespeicherte Liste): die
    Untereintraege bleiben, wie sie sind; nur die alten Kennungen werden umgehaengt. Gibt zurueck, was geschah."""
    if soll is None:
        return {"dazu": 0, "aendern": 0, "entfernt": 0, "umgehaengt": geraete_umhaengen(hass, entry), "ohne_liste": 1}
    soll = tuple(soll)
    befund = geraete_abgleichen(hass, entry, soll)
    gewollt = {t.kennung for t in soll if t.art == E.GERAET}
    entfernt = 0
    for sid, u in list(entry.subentries.items()):
        if u.subentry_type == E.GERAET and u.unique_id not in gewollt:
            hass.config_entries.async_remove_subentry(entry, sid)
            entfernt += 1
    return {"dazu": befund["dazu"], "aendern": befund["aendern"], "entfernt": entfernt, "umgehaengt": befund["umgehaengt"],
            "ohne_liste": 0}
