"""Die Teileliste fuer die Karte (Stufe 5b der Gliederung, 12.12.2026; docs/gliederung_plan_2026-12-08.md, Abschnitt 5, Punkt 2): die
Websocket-Frage foxhome/teile. Bis dahin kannte die Karte FOXhomes Entitaeten nur unter ihren festen entity_ids und las den Katalog am
Sensor des Lesesystems; benannte jemand eine Entitaet um, fand sie sie nicht mehr.

Die Antwort nennt:
  ids             je fester entity_id einer Entitaet von FOXhome (wie teile.einordnen sie setzt) die aktuelle, aufgeloest in HAs Registry
                  ueber die unique_id; eine Entitaet ohne Eintrag in der Registry fehlt;
  katalog, prognose_tage, dienste, bedienung
                  wie die gleichnamigen Attribute am Sensor des Lesesystems, FOXhomes eigene Entitaeten darin schon aufgeloest; fremde
                  (Netzzaehler, Wetter, Box) und die Vorgaenger bleiben, wie sie in der Einrichtung stehen;
  teile           seit Stufe 5d je Art eines Teils (sonne, speicher, auto, wallbox, geraet) die Zahl im Haushalt, mit dem FOXhome
                  arbeitet; die Karte zeigt danach ihre Seiten (FOXsun mit Sonne oder Speicher, FOXcar mit Auto oder Wallbox, FOXdev
                  mit mindestens einem Geraet);
  auto            seit Stufe 5e, was die Karte vom Teil Auto aus der Einrichtung braucht: name und modell (Texte, leer ohne) und
                  quellen, die Entitaeten, die FOXhome am Auto nur liest (Rolle -> entity_id wie in kern/einrichtung.AUTO_GELESEN,
                  dazu kalender, das Fahrtenbuch); ohne Teil Auto leer. So kommen Name, Modell, App, Tracker und Kalender nicht
                  mehr aus festen Kennungen in der Karte;
  seit            seit Stufe 5e, wann der Eintrag angelegt wurde (ISO, sonst null): der Anfang der Verlaeufe, wenn das Dashboard
                  keinen nennt;
  geraete         seit Stufe 4e, drittem Teil (16.12.2026), je Geraet sein Schluessel (FOXdevs device_key, aus der Kennung des Teils)
                  und die Dose, die FOXdev heute schaltet; die Karte findet daran den Zaehler der Dose (Verbrauch heute), auch wenn das
                  Geraet im Dialog auf eine andere Dose umgezogen ist (sein Schluessel bleibt);
  format          die Fassung der Antwort (1; teile, auto, seit und geraete kamen ohne neue Fassung dazu, eine Karte ohne sie zeigt alle
                  Seiten, nimmt Name, Modell und Quellen aus ihrer Konfiguration und den Zaehler der Dose aus dem Schluessel).
Die Karte fragt einmal je Seite. Bis die Antwort da ist oder wenn die Frage scheitert, liest sie wie bisher das Attribut.
Ohne geladenen Eintrag antwortet FOXhome mit dem Fehler not_loaded. Die Frage braucht eine angemeldete Verbindung (HAs Vorgabe), wie
jede andere der Karte. Angemeldet wird sie einmal je Lauf von HA (karte.anmelden).
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from . import bestand, teile
from .const import DOMAIN
from .kern import einrichtung as E
from .katalog import als_liste, bedienung, dienste, dienste_geraete, prognose_tage

BEFEHL = "foxhome/teile"
FORMAT = 1


def ids(hass: Any, entry_id: str) -> Dict[str, str]:
    """Je fester entity_id die aktuelle (Registry, ueber die unique_id); eine ohne Eintrag in der Registry fehlt."""
    from homeassistant.helpers import entity_registry as er

    register = er.async_get(hass)
    aus: Dict[str, str] = {}
    for uid, fest in sorted(teile.feste_ids(entry_id).items()):
        ist = register.async_get_entity_id(fest.split(".", 1)[0], DOMAIN, uid)
        if isinstance(ist, str) and ist:
            aus[fest] = ist
    return aus


def teile_zahlen(entry: Any) -> Dict[str, int]:
    """Stufe 5d: je Art eines Teils (kern/einrichtung.ARTEN) wie viele der Haushalt hat, mit dem FOXhome arbeitet: der seines Ausfuehrers
    (bei der Einrichtung der des Eintrags, die Geraete aus FOXdevs Liste), ohne Ausfuehrer der Bestand."""
    h = bestand.von(getattr(getattr(entry, "runtime_data", None), "ausfuehrer", None))
    return {art: len(h.von(art)) for art in E.ARTEN}


def auto_angaben(entry: Any) -> Dict[str, Any]:
    """Stufe 5e: Name, Modell und die gelesenen Quellen des Autos im Haushalt, mit dem FOXhome arbeitet (wie teile_zahlen); nur Texte
    zaehlen, Name und Modell ohne Rand. Ohne Teil Auto ein leeres Woerterbuch."""
    h = bestand.von(getattr(getattr(entry, "runtime_data", None), "ausfuehrer", None))
    if h.eins(E.AUTO) is None:
        return {}
    d = E.daten(h, E.AUTO)

    def text(schluessel: str) -> str:
        wert = d.get(schluessel)
        return wert.strip() if isinstance(wert, str) else ""

    rollen = (*E.AUTO_GELESEN, E.AUTO_KALENDER)
    quellen = {r: d[r].strip() for r in rollen if isinstance(d.get(r), str) and d[r].strip()}
    return {"name": text(E.AUTO_NAME), "modell": text(E.AUTO_MODELL), "quellen": quellen}


def geraete_dosen(entry: Any) -> Dict[str, str]:
    """Stufe 4e, dritter Teil (16.12.2026, Ablage je Geraet): je Geraet im Haushalt, mit dem FOXhome arbeitet (wie teile_zahlen), sein
    Schluessel (FOXdevs device_key, aus der Kennung des Teils; bei bisherigen Geraeten die Dose von damals) und die Dose von heute, ohne
    Rand. Ein Geraet ohne Dose oder ohne Schluessel fehlt."""
    h = bestand.von(getattr(getattr(entry, "runtime_data", None), "ausfuehrer", None))
    aus: Dict[str, str] = {}
    for t in h.von(E.GERAET):
        dose = t.daten.get(E.GERAET_DOSE)
        schluessel = E.geraet_schluessel(t.kennung, t.daten)
        if isinstance(dose, str) and dose.strip() and schluessel:
            aus[schluessel] = dose.strip()
    return aus


def seit(entry: Any) -> Optional[str]:
    """Stufe 5e: wann der Eintrag angelegt wurde (HAs created_at, ISO), ohne Angabe None."""
    wann = getattr(entry, "created_at", None)
    return wann.isoformat() if hasattr(wann, "isoformat") else None


def antwort(hass: Any, entry: Any) -> Dict[str, Any]:
    """Die Antwort auf foxhome/teile fuer einen geladenen Eintrag."""
    m = ids(hass, entry.entry_id)

    def auf(eid: Any) -> Any:
        return m.get(eid, eid) if isinstance(eid, str) else eid

    return {
        "format": FORMAT,
        "ids": m,
        "katalog": [{**g, "entity_id": auf(g.get("entity_id"))} for g in als_liste(entry.runtime_data.katalog)],
        "prognose_tage": [auf(x) for x in prognose_tage()],
        "dienste": {**dienste(), **dienste_geraete()},
        "bedienung": {k: {**v, "entity_id": auf(v.get("entity_id"))} for k, v in bedienung().items()},
        "teile": teile_zahlen(entry),
        "auto": auto_angaben(entry),
        "seit": seit(entry),
        "geraete": geraete_dosen(entry),
    }


def geladen(hass: Any) -> Optional[Any]:
    """Der geladene Eintrag von FOXhome (HA nimmt runtime_data beim Entladen weg), sonst None."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        zustand = getattr(getattr(entry, "state", None), "value", None)
        if getattr(entry, "runtime_data", None) is not None and zustand in (None, "loaded"):
            return entry
    return None


def befehl() -> Any:
    """Der Websocket-Befehl foxhome/teile (HAs Module erst hier: die Pruefungen laufen ohne HA)."""
    from homeassistant.components import websocket_api
    from homeassistant.core import callback

    @websocket_api.websocket_command({"type": BEFEHL})
    @callback
    def teile_abfragen(hass: Any, connection: Any, msg: Dict[str, Any]) -> None:
        entry = geladen(hass)
        if entry is None:
            connection.send_error(msg["id"], "not_loaded", "FOXhome ist nicht geladen")
            return
        connection.send_result(msg["id"], antwort(hass, entry))

    return teile_abfragen
