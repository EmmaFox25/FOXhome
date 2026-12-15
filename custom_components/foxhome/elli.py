"""FOXhome, Baustein 3b uebernommen: die lokale Schnittstelle der Box (Elli), schreibend (Teil 5 der Uebernahme von FOXcar,
04.12.2026), seit 06.12.2026 lesend fuer die Zugangsprobe (box_zugang.py) und seit S3 des Plans zum Abschalten von FOXcore (06.12.2026)
lesend fuer den Kern (box_eigen.py liest die Phase nach jeder Auffrischung selbst).

Nachgebaut nach FOXcores elli_client.py und dem Phasenweg in ha_foxwallbox.py (Stand 6fb9aec): Anmeldung am Service-Zugang (das Token
kommt im Antwort-Header Authorization und geht ohne "Bearer" zurueck), dann PUT auf den Zustand des Phasenrelais. HTTP 422 gilt als
angenommen (die Box legt das Relais waehrend einer laufenden Umschaltung trotzdem um), 401 heisst Token abgelaufen: genau ein
Wiederholversuch mit frischer Anmeldung; eine Ablehnung (400/403) oder eine Transportstoerung wird nicht wiederholt. Das Token lebt bis
zu seinem Ablauf (exp im JWT) weniger 45 s, hoechstens 626 s (laengstes gemessenes Tokenleben 666 s samt Streuung 5 s, weniger 45 s),
ohne lesbares exp 600 s; gemessen mit der monotonen Uhr. Frist je Anfrage 8 s.

Gelesen wird die Phase (`phase_lesen`: GET auf denselben Endpunkt wie FOXcores Abfrage) fuer den Kern nach jeder Auffrischung der Box
(box_eigen.py, wie FOXcore bei jeder Auffrischung) und fuer die Zugangsprobe (einmal je Laden von FOXhome, dazu einmal mit demselben
Token zum Messen, ob die Box zwei Anmeldungen haelt). Bis S3 las FOXhome die Phase an FOXcores Phasenwahl (select.foxwallbox_phasenwahl);
ohne FOXcore bliebe sie dort leer.

Eine Anfrage zur Zeit (Sperre je Schnittstelle): Lesen und Stellen teilen sich das Token, so meldet sich FOXhome nie zweimal zugleich an
(die Box haelt FOXcores Anmeldung und eine weitere; ob auch eine dritte, ist nicht gemessen). `abgelaufen` zaehlt die Antworten 401 auf
Lesen und Stellen: ein Token, das vor seiner Zeit endet, hat eine andere Anmeldung verdraengt (die Zugangsprobe liest daran ab, ob die Box
zwei Anmeldungen haelt, auch wenn das Lesen fuer den Kern sich dazwischen neu angemeldet hat).

Sitzung: HAs gemeinsame (async_get_clientsession). FOXcore nimmt eine eigene, damit sein abgeschalteter Pruefkontext (die Box hat ein
selbst signiertes Zertifikat) nie in der gemeinsamen landet. In aiohttp gehoert der Pruefkontext zum Schluessel einer gehaltenen
Verbindung (ConnectionKey): eine Verbindung mit ihm dient keiner anderen Anfrage. Dazu sendet FOXhome "Connection: close", die
Verbindung wird gar nicht gehalten. Das Manifest bleibt ohne Abhaengigkeiten und Pakete (aiohttp bringt HA mit).

Adresse, Benutzer und Passwort traegt der Betreiber in den Einstellungen ein. Anmeldung und Token stehen nie in einem Beleg, im Protokoll,
an einem Sensor oder in der Diagnose; Fehlertexte nennen nur die Art des Fehlers.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import ssl
import time
from typing import Any, Callable, Optional

import aiohttp
from homeassistant.helpers.aiohttp_client import async_get_clientsession

_LOGGER = logging.getLogger(__name__)

HTTP_TIMEOUT_S = 8.0
PHASEN = ("onePhase", "threePhase", "automatic")
ANMELDEN = "/api/v2/jwt/login"
PHASE = "/api/v2/system/relais-switch/state"
TOKEN_VORLAUF_S = 45.0
TOKEN_HOECHSTENS_S = 666.0 + 5.0 - 45.0
TOKEN_SONST_S = 600.0


class ElliFehler(Exception):
    """Anmeldung oder Verbindung gescheitert; der Text nennt nie Anmeldung, Token oder Adresse."""


def ablauf(token: Any) -> Optional[float]:
    """Der Ablauf (exp, Unix-Sekunden) aus einem JWT, gelesen, nicht geprueft; None ohne lesbares exp."""
    try:
        teil = str(token).split(".")[1]
        teil += "=" * (-len(teil) % 4)
        wert = json.loads(base64.urlsafe_b64decode(teil.encode("ascii"))).get("exp")
    except Exception:  # noqa: BLE001 - kein JWT, kein JSON, kein exp
        return None
    if isinstance(wert, bool) or not isinstance(wert, (int, float)):
        return None
    return float(wert)


def pruefkontext() -> ssl.SSLContext:
    """Wie FOXcores build_ssl_context: TLS ohne Zertifikats- und Namenspruefung (die Box hat ein selbst signiertes Zertifikat)."""
    kontext = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    kontext.check_hostname = False
    kontext.verify_mode = ssl.CERT_NONE
    return kontext


class ElliSchnittstelle:
    """Stellt die Phase der Box (onePhase, threePhase, automatic). `phase_setzen` wirft nie und sagt, ob die Box angenommen hat."""

    def __init__(self, hass: Any, adresse: Any, benutzer: Any, passwort: Any, uhr: Callable[[], float] = time.monotonic,
                 wanduhr: Callable[[], float] = time.time) -> None:
        self.hass = hass
        self._adresse = str(adresse or "").strip()
        self._benutzer = str(benutzer or "")
        self._passwort = str(passwort or "")
        self._uhr = uhr
        self._wanduhr = wanduhr
        self._token: Optional[str] = None
        self._token_bis = 0.0
        self._kontext: Optional[ssl.SSLContext] = None
        self._sperre = asyncio.Lock()  # eine Anfrage zur Zeit (Kopf der Datei)
        self.anmeldungen = 0
        self.abgelaufen = 0  # Antworten 401 auf Lesen und Stellen
        self.letzter_fehler: Optional[str] = None

    def __repr__(self) -> str:  # nie die Anmeldung
        return f"ElliSchnittstelle(eingetragen={self.eingetragen})"

    @property
    def eingetragen(self) -> bool:
        return bool(self._adresse and self._benutzer and self._passwort)

    def _pruefkontext(self) -> ssl.SSLContext:
        if self._kontext is None:
            self._kontext = pruefkontext()
        return self._kontext

    async def _token_holen(self, neu: bool) -> str:
        jetzt = self._uhr()
        if neu:
            self._token = None
        if self._token and jetzt < self._token_bis:
            return self._token
        if not self.eingetragen:
            raise ElliFehler("Adresse oder Anmeldung der Box fehlt")
        self.anmeldungen += 1
        try:
            async with async_get_clientsession(self.hass).post(
                f"https://{self._adresse}{ANMELDEN}", data={"user": self._benutzer, "pass": self._passwort},
                headers={"Connection": "close"}, timeout=aiohttp.ClientTimeout(total=HTTP_TIMEOUT_S), ssl=self._pruefkontext(),
            ) as antwort:
                if antwort.status == 401:
                    raise ElliFehler("Box lehnt die Anmeldung ab")
                if antwort.status >= 400:
                    raise ElliFehler(f"Anmeldung fehlgeschlagen (HTTP {antwort.status})")
                token = antwort.headers.get("Authorization") or antwort.headers.get("authorization")
        except ElliFehler:
            raise
        except Exception as err:  # noqa: BLE001 - Netz, Zeitablauf, TLS: nur die Art, nie Adresse oder Anmeldung
            raise ElliFehler(f"Box nicht erreichbar ({type(err).__name__})") from None
        if not token:
            raise ElliFehler("Box lieferte kein Token")
        exp = ablauf(token)
        rest = None if exp is None else exp - self._wanduhr()
        fenster = min(rest - TOKEN_VORLAUF_S, TOKEN_HOECHSTENS_S) if rest is not None and rest > TOKEN_VORLAUF_S else TOKEN_SONST_S
        self._token, self._token_bis = str(token), jetzt + fenster
        return self._token

    async def _schreiben(self, token: str, wert: str) -> str:
        """Ein PUT: "ok" (auch 422), "abgelaufen" (401), sonst der Fehler ("HTTP 400", die Art der Stoerung)."""
        try:
            async with async_get_clientsession(self.hass).put(
                f"https://{self._adresse}{PHASE}", json={"value": wert}, headers={"Authorization": token, "Connection": "close"},
                timeout=aiohttp.ClientTimeout(total=HTTP_TIMEOUT_S), ssl=self._pruefkontext(),
            ) as antwort:
                if antwort.status == 422:
                    return "ok"
                if antwort.status == 401:
                    self.abgelaufen += 1
                    return "abgelaufen"
                if antwort.status >= 400:
                    return f"HTTP {antwort.status}"
                return "ok"
        except Exception as err:  # noqa: BLE001
            return type(err).__name__

    async def phase_setzen(self, wert: str) -> bool:
        """Die Phase stellen; True, wenn die Box angenommen hat (HTTP 2xx oder 422). Ein Wiederholversuch nur nach 401. Wartet, bis
        eine laufende Lesung fertig ist (eine Anfrage zur Zeit)."""
        async with self._sperre:
            return await self._phase_setzen(wert)

    async def _phase_setzen(self, wert: str) -> bool:
        if wert not in PHASEN:
            self.letzter_fehler = "ungueltiger Phasenwert"
            return False
        for versuch in (1, 2):
            try:
                token = await self._token_holen(neu=versuch == 2)
            except ElliFehler as err:
                self.letzter_fehler = str(err)
                _LOGGER.warning("FOXhome Box: Anmeldung fuer den Phasenwechsel auf %s fehlgeschlagen: %s", wert, err)
                return False
            ergebnis = await self._schreiben(token, wert)
            if ergebnis == "ok":
                self.letzter_fehler = None
                return True
            if ergebnis != "abgelaufen" or versuch == 2:
                self.letzter_fehler = "Token abgelaufen" if ergebnis == "abgelaufen" else ergebnis
                _LOGGER.warning("FOXhome Box hat den Phasenwechsel auf %s NICHT angenommen (%s)", wert, self.letzter_fehler)
                return False
        return False

    async def phase_lesen(self, neu_anmelden: bool = True) -> Optional[dict]:
        """Den Zustand des Phasenrelais lesen (GET, wie FOXcores Abfrage): value, currentState, mode und limitationReason, oder None
        (der Grund in letzter_fehler). Wirft nie; ein Wiederholversuch nur nach 401. Mit neu_anmelden=False nur mit dem gehaltenen
        Token, ohne Anmeldung und ohne Wiederholung: Die Zugangsprobe misst damit, ob die Box zwei Anmeldungen zugleich haelt. Wartet,
        bis ein laufender Phasenwechsel fertig ist (eine Anfrage zur Zeit)."""
        async with self._sperre:
            return await self._phase_lesen(neu_anmelden)

    async def _phase_lesen(self, neu_anmelden: bool) -> Optional[dict]:
        for versuch in (1, 2):
            if not neu_anmelden:
                if not self._token or self._uhr() >= self._token_bis:
                    self.letzter_fehler = "kein gueltiges Token"
                    return None
                token = self._token
            else:
                try:
                    token = await self._token_holen(neu=versuch == 2)
                except ElliFehler as err:
                    self.letzter_fehler = str(err)
                    return None
            ergebnis, zustand = await self._lesen(token)
            if ergebnis == "ok":
                self.letzter_fehler = None
                return zustand
            if not neu_anmelden or ergebnis != "abgelaufen" or versuch == 2:
                self.letzter_fehler = "Token abgelaufen" if ergebnis == "abgelaufen" else ergebnis
                return None
        return None

    async def _lesen(self, token: str) -> tuple:
        """Ein GET: ("ok", Zustand), ("abgelaufen", None) bei 401, sonst (Fehler, None), der Fehler nur mit seiner Art."""
        try:
            async with async_get_clientsession(self.hass).get(
                f"https://{self._adresse}{PHASE}", headers={"Connection": "close", "Authorization": token},
                timeout=aiohttp.ClientTimeout(total=HTTP_TIMEOUT_S), ssl=self._pruefkontext(),
            ) as antwort:
                if antwort.status == 401:
                    self.abgelaufen += 1
                    return "abgelaufen", None
                if antwort.status >= 400:
                    return f"Phase nicht lesbar (HTTP {antwort.status})", None
                text = await antwort.text()
        except Exception as err:  # noqa: BLE001 - Netz, Zeitablauf, TLS: nur die Art
            return f"Box nicht erreichbar ({type(err).__name__})", None
        try:
            daten = json.loads(text)
        except ValueError:
            return "Antwort nicht lesbar", None
        if not isinstance(daten, dict):
            return "Antwort ohne Zustand", None
        return "ok", {k: daten.get(k) for k in ("value", "currentState", "mode", "limitationReason")}
