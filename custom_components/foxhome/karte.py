"""Die Karte liefert FOXhome selbst aus (seit Stufe 5a der Gliederung, 12.12.2026; docs/gliederung_plan_2026-12-08.md, Abschnitt 5,
Punkt 1). Bis dahin kopierte der Betreiber `foxhome-karten.js` von Hand nach /config/www/foxhome und trug sie als Ressource ein.

Einmal je Lauf von HA meldet die erste Einrichtung des Eintrags an (Merker in hass.data, je Schritt):
  - einen statischen Pfad STATIC_URL auf den Ordner frontend/ der Integration, mit HAs langen Cache-Zeiten (31 Tage);
  - den Lader unter der festen Adresse LADER_URL: eine Ansicht ohne Anmeldung (wie /local) und ohne Cache. Er antwortet mit einer
    Zeile JavaScript, die die Karte unter STATIC_URL mit ihrer Pruefsumme nachlaedt (?v=, die ersten STELLEN Zeichen von sha256).
    Die Pruefsumme rechnet er aus der Datei, wie sie gerade liegt, gemerkt je mtime und Groesse. Ein neuer Kartenstand braucht so
    keinen Neustart von HA oder FOXhome, nur ein Neuladen der Seite. Der Lader liegt unter /api/: HAs Service Worker (Frontend
    20260930.5) holt /api/ und /auth/ immer aus dem Netz, alles andere zuerst aus seinem Speicher (stale-while-revalidate); ein Lader
    dort braechte einen neuen Kartenstand erst beim zweiten Neuladen. Die Karte selbst darf aus dem Speicher kommen, ihre Adresse
    wechselt mit jedem Stand;
  - den Lader als Zusatzmodul des Frontends (frontend.add_extra_js_url): HA laedt ihn auf jeder Seite, fuer alle Dashboards, und
    Fehler beim Laden fangen HAs Seiten selbst ab (eine Zeile in der Konsole des Browsers).
Scheitert der Pfad oder der Lader (etwa ohne HTTP), unterbleibt der Rest, und das Log warnt. Scheitert das Zusatzmodul (etwa ohne
Frontend), warnt das Log ebenso, Pfad und Lader bleiben. Die Einrichtung geht in jedem Fall weiter: FOXhome steuert auch ohne Karte.
Fehlt die Datei der Karte, antwortet der Lader mit einer Zeile, die das in der Konsole meldet, und das Log warnt.
Seit Stufe 5b meldet anmelden zuerst die Websocket-Frage der Karte an (foxhome/teile, teileliste.py), unabhaengig von Pfad und Lader;
scheitert das, warnt das Log, und die Karte liest wie bisher das Attribut des Lesesystems.
Entfernt der Betreiber FOXhome, nimmt async_remove_entry das Zusatzmodul heraus (abmelden). Pfad und Lader lassen sich in HA nicht
abmelden, sie bleiben bis zum naechsten Neustart, ohne eine Seite, die sie laedt.
Bilder und die Musik-Bibliothek liegen bis Stufe 5e weiter unter /local/foxhome/ (Konfiguration logo_basis der Karte).
HAs Module (http, frontend, aiohttp) laedt die Datei erst beim Anmelden: die Pruefungen laufen ohne HA (tests/_ha_attrappe.py).
"""

from __future__ import annotations

import hashlib
import logging
import os
from typing import Any, Dict, Optional, Tuple

from . import teileliste

_LOGGER = logging.getLogger(__name__)

ORDNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
DATEI = "foxhome-karten.js"
STATIC_URL = "/foxhome_karte"
LADER_URL = "/api/foxhome/karte_lader.js"  # unter /api/: HAs Service Worker holt das immer aus dem Netz (siehe oben)
STELLEN = 12
MERKER = "foxhome_karte"  # hass.data: was in diesem Lauf von HA schon angemeldet ist ("befehl", "pfad", "lader", "modul")

_STAND: Dict[str, Tuple[Tuple[int, int], str]] = {}  # Pfad -> ((mtime_ns, Groesse), Pruefsumme)


def stand(pfad: str) -> str:
    """Die Pruefsumme der Karte, wie sie gerade liegt (im Executor); neu gerechnet, sobald sich mtime oder Groesse aendern."""
    st = os.stat(pfad)
    schluessel = (st.st_mtime_ns, st.st_size)
    gemerkt = _STAND.get(pfad)
    if gemerkt is None or gemerkt[0] != schluessel:
        with open(pfad, "rb") as f:
            gemerkt = (schluessel, hashlib.sha256(f.read()).hexdigest()[:STELLEN])
        _STAND[pfad] = gemerkt
    return gemerkt[1]


def lader_text(pruefsumme: Optional[str], fehler: Optional[str] = None) -> str:
    """Die Antwort des Laders: die Karte mit ihrer Pruefsumme laden oder, ohne Datei, das in der Konsole melden."""
    if pruefsumme is None:
        return 'console.error("FOXhome: die Karte fehlt (%s)");\n' % (fehler or "?")
    return 'import "%s/%s?v=%s";\n' % (STATIC_URL, DATEI, pruefsumme)


async def lader_antwort(hass: Any, pfad: str, antwort: Any) -> Any:
    """Was der Lader schickt (antwort ist aiohttps web.Response): JavaScript, ohne Cache, immer 200."""
    try:
        pruefsumme, fehler = await hass.async_add_executor_job(stand, pfad), None
    except OSError as err:
        pruefsumme, fehler = None, type(err).__name__
        _LOGGER.warning("FOXhome: die Datei der Karte fehlt (%s: %s); der Lader meldet es im Browser", fehler, err)
    return antwort(text=lader_text(pruefsumme, fehler), content_type="text/javascript", headers={"Cache-Control": "no-cache"})


def _lader(hass: Any, pfad: str) -> Any:
    from aiohttp import web
    from homeassistant.components.http import HomeAssistantView

    class KartenLader(HomeAssistantView):
        url = LADER_URL
        name = "foxhome:karte_lader"
        requires_auth = False

        async def get(self, request: Any) -> Any:  # noqa: ARG002 - die Anfrage traegt nichts, was der Lader braucht
            return await lader_antwort(hass, pfad, web.Response)

    return KartenLader()


async def anmelden(hass: Any) -> None:
    """Die Teileliste (seit Stufe 5b), Pfad, Lader und Zusatzmodul, je einmal je Lauf von HA; die Einrichtung geht in jedem Fall weiter."""
    merker = hass.data.setdefault(MERKER, {"befehl": False, "pfad": False, "lader": False, "modul": False})
    if not merker.get("befehl"):
        try:
            from homeassistant.components import websocket_api

            websocket_api.async_register_command(hass, teileliste.befehl())
            merker["befehl"] = True
        except Exception as err:  # noqa: BLE001 - ohne Teileliste liest die Karte wie bisher das Attribut des Lesesystems
            _LOGGER.warning("FOXhome: die Teileliste der Karte (%s) ist nicht angemeldet (%s: %s)", teileliste.BEFEHL, type(err).__name__,
                            err)
    try:
        if not merker["pfad"]:
            from homeassistant.components.http import StaticPathConfig

            await hass.http.async_register_static_paths([StaticPathConfig(STATIC_URL, ORDNER, cache_headers=True)])
            merker["pfad"] = True
        if not merker["lader"]:
            hass.http.register_view(_lader(hass, os.path.join(ORDNER, DATEI)))
            merker["lader"] = True
    except Exception as err:  # noqa: BLE001 - ohne HTTP keine Karte, FOXhome steuert trotzdem
        _LOGGER.warning("FOXhome: die Karte wird nicht ausgeliefert, Pfad oder Lader nicht angemeldet (%s: %s)", type(err).__name__, err)
        return
    if not merker["modul"]:
        try:
            from homeassistant.components import frontend

            frontend.add_extra_js_url(hass, LADER_URL)
        except Exception as err:  # noqa: BLE001 - ohne Frontend keine Seite, die den Lader laedt
            _LOGGER.warning("FOXhome: die Karte ist nicht als Zusatzmodul angemeldet (%s: %s)", type(err).__name__, err)
            return
        merker["modul"] = True


def abmelden(hass: Any) -> None:
    """Beim Entfernen: das Zusatzmodul heraus (Pfad und Lader bleiben bis zum Neustart; eine neue Einrichtung meldet es wieder an)."""
    merker = hass.data.get(MERKER) or {}
    if not merker.get("modul"):
        return
    try:
        from homeassistant.components import frontend

        frontend.remove_extra_js_url(hass, LADER_URL)
    except Exception as err:  # noqa: BLE001 - beim Entfernen nur melden
        _LOGGER.warning("FOXhome: die Karte ist nicht als Zusatzmodul abgemeldet (%s: %s)", type(err).__name__, err)
        return
    merker["modul"] = False
