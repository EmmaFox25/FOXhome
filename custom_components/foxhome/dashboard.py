"""FOXhome legt das Dashboard eines neuen Haushalts selbst an (seit 0.22.0, 17.12.2026; der Kern kern/dashboard.py sagt, was und wann).

Bis 0.21.1 kopierte der Betreiber dashboard/vorlage.yaml von Hand in HAs Raw-Konfigurationseditor. Jetzt prueft FOXhome einmal, wenn HA
gestartet ist (einrichten am Ende von async_setup_entry, einmal je Lauf von HA, nach den Starts der Schatten), und legt hoechstens
einmal an:

  1. Nennt FOXhomes Speicher (SPEICHER) schon einen Ausgang, bleibt alles, wie es ist.
  2. Jedes Dashboard, das HA kennt, liest FOXhome einmal (nur lesend). Traegt eins FOXhome-Karten, legt es keins an (vorhanden).
  3. Der Pfad aus dem Haupteintrag (ohne ihn foxhome-dashboard): taugt er nicht, legt es keins an (ungueltig); gibt es ihn schon, als
     Dashboard oder als andere Seite, ebenso (belegt). HA selbst lehnt einen vergebenen Pfad auch ab.
  4. Sonst legt es das Dashboard "FOXhome" in HAs eigener Liste der Dashboards an (wie HA seine Karte "Map": async_create_item der
     Liste, dann async_save der neuen, leeren Konfiguration mit kern/dashboard.vorlage). Es steht danach in der Seitenleiste und unter
     Einstellungen > Dashboards wie ein von Hand angelegtes: aendern, umbenennen und loeschen wie jedes andere.
Die Ausgaenge vorhanden, ungueltig, belegt und angelegt merkt sich FOXhome (danach prueft es nie wieder); ohne Weg (kein_weg) und nach
einem Fehler prueft es beim naechsten Start von HA noch einmal, das Log sagt es mit einer Warnung. Entfernt der Betreiber FOXhome, geht
der Speicher mit (aufraeumen.SPEICHER); das Dashboard bleibt stehen wie die Helfer.

HAs Liste der Dashboards (DashboardsCollection) legt HA nicht in hass.data ab. FOXhome findet sie ueber den Websocket-Befehl, mit dem
HAs Seite die Liste holt (lovelace/dashboards/list): HA traegt ihn als gebundene Methode des Websocket-Teils der Liste ein, und der
haelt die Liste (storage_collection). Gleich in HA 2026.10.4 und 2026.12.2 (beide gelesen). Findet FOXhome sie so nicht oder ist sie
keine DashboardsCollection, legt es nichts an (kein_weg); die Vorlage bleibt der Weg von Hand.
HAs Module laedt die Datei erst beim Pruefen: die Pruefungen laufen ohne HA (tests/_ha_attrappe.py, tests/test_dashboard_anlegen.py).
"""

from __future__ import annotations

import inspect
import logging
from datetime import datetime, timezone
from typing import Any, Optional

from .const import DOMAIN, VERSION
from .kern import dashboard as D
from .kern import einrichtung as E

_LOGGER = logging.getLogger(__name__)

MERKER = "foxhome_dashboard"  # hass.data: einmal je Lauf von HA
SPEICHER = "foxhome.dashboard"  # FOXhomes Speicher in .storage: der Ausgang, einmal je Haushalt (aufraeumen.SPEICHER nimmt ihn mit)
SPEICHER_VERSION = 1
WS_DOMAIN = "websocket_api"  # HAs hass.data-Schluessel der Websocket-Befehle (websocket_api.const.DOMAIN)
BEFEHL_LISTE = "lovelace/dashboards/list"
STANDARD = "lovelace"  # so heisst das Standard-Dashboard, wenn es FOXhome-Karten traegt (HA fuehrt es unter None)


def einrichten(hass: Any, entry: Any) -> None:
    """Aus async_setup_entry: einmal je Lauf von HA die Pruefung vormerken, wenn HA gestartet ist (laeuft HA schon, sofort). Den Pfad
    nimmt sie aus dem Haupteintrag, wie er beim Start steht. Das Entladen meldet sie ab; lief sie noch nicht (Neuladen vor dem Start),
    merkt das naechste Einrichten sie neu vor. Scheitert das Vormerken, warnt das Log, und die Einrichtung geht weiter."""
    if hass.data.get(MERKER):
        return
    hass.data[MERKER] = True
    pfad = (getattr(entry, "data", None) or {}).get(E.HAUPT_DASHBOARD)
    try:
        from homeassistant.helpers.start import async_at_started

        gelaufen = False

        async def _gestartet(_hass: Any) -> None:
            nonlocal gelaufen
            gelaufen = True
            # Entfernt oder deaktiviert der Betreiber FOXhome, bevor HA gestartet ist, legt es nichts mehr an
            if not [e for e in hass.config_entries.async_entries(DOMAIN) if getattr(e, "disabled_by", None) is None]:
                return
            await pruefen(hass, pfad)

        abmelden = async_at_started(hass, _gestartet)

        def _entladen() -> None:
            abmelden()
            if not gelaufen:
                hass.data.pop(MERKER, None)

        entry.async_on_unload(_entladen)
    except Exception as err:  # noqa: BLE001 - ohne Dashboard steuert FOXhome trotzdem
        _LOGGER.warning("FOXhome: das Dashboard wird nicht geprueft (%s: %s)", type(err).__name__, err)


async def pruefen(hass: Any, haupt_pfad: Any) -> str:
    """Prueft einmal und legt hoechstens einmal an (Kopf der Datei). Gibt den Ausgang zurueck: einen aus kern/dashboard.AUSGAENGE
    ausser "anlegen", dazu "angelegt" und "fehler"."""
    try:
        from homeassistant.helpers.storage import Store

        speicher = Store(hass, SPEICHER_VERSION, SPEICHER)
        gemerkt = await speicher.async_load()
        if gemerkt:
            return D.ERLEDIGT
        daten = _lovelace(hass)
        if daten is None:
            _LOGGER.warning("FOXhome: kein Dashboard angelegt, HAs Dashboards sind nicht erreichbar; die Vorlage dashboard/vorlage.yaml "
                            "bleibt der Weg von Hand")
            return D.KEIN_WEG
        vorhanden = await _mit_karten(daten.dashboards)
        ziel = D.ziel(haupt_pfad)
        belegt = ziel is not None and (ziel in daten.dashboards or _seite(hass, ziel))
        sammlung = _sammlung(hass)
        ausgang = D.entscheiden(gemerkt, ziel, vorhanden, belegt, sammlung is not None)
        if ausgang == D.KEIN_WEG:
            _LOGGER.warning("FOXhome: kein Dashboard angelegt, HAs Liste der Dashboards ist nicht erreichbar; die Vorlage "
                            "dashboard/vorlage.yaml bleibt der Weg von Hand")
            return ausgang
        if ausgang == D.ANLEGEN:
            await _anlegen(sammlung, daten.dashboards, ziel)
            ausgang = "angelegt"
            _LOGGER.info("FOXhome: das Dashboard %s ist angelegt (/%s, fuenf Ansichten); es gehoert jetzt dem Haushalt wie jedes andere",
                         D.TITEL, ziel)
        elif ausgang == D.VORHANDEN:
            _LOGGER.info("FOXhome: kein Dashboard angelegt, FOXhome-Karten stehen schon in /%s", vorhanden)
        elif ausgang == D.BELEGT:
            _LOGGER.info("FOXhome: kein Dashboard angelegt, den Pfad /%s gibt es schon", ziel)
        elif ausgang == D.UNGUELTIG:
            _LOGGER.info("FOXhome: kein Dashboard angelegt, der Pfad des Dashboards im Haupteintrag taugt nicht dafuer (%r)", haupt_pfad)
        if ausgang in D.MERKEN:
            await speicher.async_save({"ausgang": ausgang, "pfad": vorhanden if ausgang == D.VORHANDEN else ziel,
                                       "um": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fassung": VERSION})
        return ausgang
    except Exception as err:  # noqa: BLE001 - ohne Dashboard steuert FOXhome trotzdem; der naechste Start prueft noch einmal
        _LOGGER.warning("FOXhome: das Dashboard ist nicht angelegt (%s: %s); die Vorlage dashboard/vorlage.yaml bleibt der Weg von Hand",
                        type(err).__name__, err)
        return "fehler"


def _lovelace(hass: Any) -> Any:
    """HAs Lovelace-Daten (LOVELACE_DATA) mit dem Woerterbuch der Dashboards, sonst None."""
    try:
        from homeassistant.components.lovelace.const import LOVELACE_DATA
    except Exception:  # noqa: BLE001 - eine andere Fassung von HA: kein Weg
        return None
    daten = hass.data.get(LOVELACE_DATA)
    return daten if isinstance(getattr(daten, "dashboards", None), dict) else None


async def _mit_karten(dashboards: dict) -> Optional[str]:
    """Der Pfad des ersten Dashboards, das FOXhome-Karten traegt (das Standard-Dashboard heisst STANDARD), sonst None. Nur lesend; ein
    Dashboard ohne Konfiguration (HAs ConfigNotFound) oder eines, das sich nicht lesen laesst, zaehlt als ohne."""
    for pfad, dashboard in list(dashboards.items()):
        try:
            konfig = await dashboard.async_load(False)
        except Exception:  # noqa: BLE001 - leer, YAML kaputt oder Wiederherstellungsmodus: ohne FOXhome-Karten
            continue
        if D.mit_karten(konfig):
            return pfad or STANDARD
    return None


def _seite(hass: Any, pfad: str) -> bool:
    """Ob HA unter dem Pfad schon eine Seite fuehrt (ein Panel: Dashboard, Karte, Energie, eine andere Integration)."""
    from homeassistant.components import frontend

    return bool(frontend.async_panel_exists(hass, pfad))


def _sammlung(hass: Any) -> Any:
    """HAs Liste der Dashboards ueber ihren Websocket-Befehl (Kopf der Datei), sonst None."""
    try:
        from homeassistant.components.lovelace.dashboard import DashboardsCollection
    except Exception:  # noqa: BLE001 - eine andere Fassung von HA: kein Weg
        return None
    befehle = hass.data.get(WS_DOMAIN)
    eintrag = befehle.get(BEFEHL_LISTE) if isinstance(befehle, dict) else None
    handler = eintrag[0] if isinstance(eintrag, tuple) and eintrag else None
    if handler is None:
        return None
    try:
        handler = inspect.unwrap(handler)  # nur Adminrechte vor der Methode (admin_only), sonst die Methode selbst
    except ValueError:
        return None
    sammlung = getattr(getattr(handler, "__self__", None), "storage_collection", None)
    return sammlung if isinstance(sammlung, DashboardsCollection) else None


async def _anlegen(sammlung: Any, dashboards: dict, ziel: str) -> None:
    """Das Dashboard in HAs Liste und seine Konfiguration. HA traegt es beim Anlegen in seine Dashboards ein (der Zuhoerer der Liste,
    vor dem Ende von async_create_item); die Konfiguration schreibt FOXhome nur in ein leeres (ConfigNotFound)."""
    from homeassistant.components.lovelace.const import ConfigNotFound

    await sammlung.async_create_item({"url_path": ziel, "title": D.TITEL, "icon": D.ICON, "show_in_sidebar": True,
                                      "require_admin": False, "mode": "storage"})
    neu = dashboards.get(ziel)
    if neu is None:
        raise RuntimeError(f"HA fuehrt /{ziel} nach dem Anlegen nicht")
    try:
        await neu.async_load(False)
    except ConfigNotFound:
        await neu.async_save(D.vorlage(ziel))
        return
    raise RuntimeError(f"/{ziel} hatte nach dem Anlegen schon eine Konfiguration, FOXhome laesst sie stehen")
