"""FOXhome uebernimmt (Baustein 1 und 2 der Auto-Logik): die einzige Stelle, an der FOXhome einen Dienst ruft.

Vorschlag vom 30.11.2026, angenommen (8 Entitaeten statt 21 Helfern und 8 Vorlagen; die Zwischenwerte haelt
FOXhome selbst). Seit 25.11. darf FOXhome fuers Auto selbst handeln; fuer alles
andere gilt Regel V13 weiter (kein Dienstaufruf). Darum ruft nur dieses Modul Dienste und nur die Liste `ERLAUBT`; bis Stufe 2d der
Gliederung, Schritt 8 (10.12.2026) nur, wenn in den Einstellungen von FOXhome die Uebernahme des Bausteins eingeschaltet war (Standard
bis Stufe 2d aus, dann an; seit Schritt 8 gibt es die Schalter nicht mehr, immer uebernommen):

- uebernommen: die Meldungen ans Handy (notify); bis Stufe 5c2b (12.12.2026) auch das Ausschalten des Auto-Waechters (input_boolean),
  wenn das Auto heimkommt, seit 5c1 eine Einstellung von FOXcar, die FOXhome im Prozess setzt (foxcar_einstellungen.py). Was die
  Automationen heute in Helfer schreiben, bleibt in FOXhome (eigener Speicher) und zeigt sich an den FOXcar-Entitaeten.
- ausgeschaltet (bis Stufe 2d, Schritt 8): nichts. Bis Schritt 5 (09.12.2026) schrieb FOXhome dann seinen letzten Stand einmal in
  die alten Helfer zurueck (input_number/input_text/input_datetime); der Rueckweg geht seitdem ueber die Sicherung.

`tests/test_lesen.py` prueft am Quelltext, dass ausser hier nirgends ein Dienst gerufen wird und dass `ERLAUBT` nichts
anderes enthaelt; `tests/test_uebernahme.py` prueft den Betrieb.

Seit 03.12.2026 (Vorbereitung der Uebernahme von Baustein 6, docs/uebernahme_baustein6_vorbereitung_2026-12-03.md) meldet nur dieses
Modul auch Dienste an: die zwei lesenden Dienste mit Antwort aus `LESENDE_DIENSTE` (Zutritte, Prognose-Rueckblick), mit FOXcores Namen
und Schema, nur mit der Uebernahme von 6a-6d. Sie schalten nichts und rufen keinen Dienst; ihre Rumpfe stehen in `quellen_dienste.py`,
`tests/test_uebernahme_quellen.py` prueft sie.

Seit Teil 0 der Uebernahme von FOXcar (03.12.2026, docs/uebernahme_foxcar_3_4_vorbereitung_2026-12-03.md, Entscheidungen des Betreibers
vom selben Tag): ein Schalter "FOXcar uebernehmen" fuer Baustein 1 und 2 zusammen (bis Stufe 2d, Schritt 8 `foxcar_uebernommen`, bis
Stufe 2d mit Uebergang von den beiden alten Schaltern; seit Schritt 8, Teil 8d-C, liest ihn niemand mehr), und `ERLAUBT` nennt je Zeile
Dienst und Ziel (die Entitaet, bei notify den Namen des Dienstes). `rufen` verweigert ein Ziel, das nicht in der Zeile steht, mehrere
Ziele und einen Aufruf ohne Ziel; es laesst einen Aufruf aus (gezaehlt, kein Fehler), wenn das Ziel in HA fehlt oder nicht verfuegbar
ist, bei notify, wenn der Dienst nicht angemeldet ist.

Seit Teil 1 (Baustein 4b PV-Rechnung, 03.12.2026, Plan dort): die Meldungen in HA der zwei Automationen der PV-Rechnung,
`persistent_notification.create` und `.dismiss`, je mit deren festen Kennungen als Ziel. Ziel ist hier die Kennung (`notification_id`),
eine Entitaet gibt es nicht; "verfuegbar" heisst: der Dienst ist angemeldet. Die Monatsmeldung traegt den Monat in der Kennung
(foxhome_pv_rechnung_JJJJ-MM wie die Automation): ihre Zeile nennt dieses Muster, und nur eine Kennung genau dieser Form gilt als dieses Ziel.

Seit Teil 2 (Baustein 4a Fahrtenbuch, 03.12.2026, Plan dort): was die 6 laufenden Automationen des Fahrtenbuchs in HA schreiben, die
FOXhome uebernommen selbst schreibt (fahrtenbuch_eigen.py): Termine im Kalender des Autos (create_event), die Meldung mit der
Kennung fahrtenbuch_ohne_ende und bis Stufe 5c2a der Parkplatz in den zwei input_number (Entscheidung 8; seitdem in FOXhomes
Speicher, helfer_schreiben fiel mit 5c2b weg); bis Stufe 2d, Schritt 5 bei der Rueckgabe auch die 5 Merkzettel (input_text), die FOXhome
uebernommen im eigenen Speicher haelt.

Seit Teil 3 (Baustein 3a Laden steuern, 04.12.2026, Plan dort): was die 3 Automationen des Ladens schalten und setzen, die FOXhome
uebernommen selbst schalten und setzen laesst (laden_eigen.py): die Frage ans Handy (dieselbe Zeile wie fuer 1 und 2), bis Stufe 5c2b
den Lademodus (input_select) und das Ausschalten der zwei einmaligen Abfahrten (seit 5c1 Einstellungen von FOXcar, im Prozess gesetzt)
und bis Zug B die Box ueber FOXcores FOXwallbox
(Freigabe an und aus, Sollwert); bis Stufe 2d, Schritt 5 bei der Rueckgabe auch die 3 Merker, die FOXhome uebernommen im eigenen
Speicher haelt (die Frage gestellt ist ein input_boolean: an oder aus). Der Schalter "stellt nicht" der FOXwallbox steht nicht in `ERLAUBT`. Ein Teil des Ladens ruft wie eine
Automation einen Dienst nach dem anderen und wartet je auf HA (`rufen_warten`), mit eigenem Kontext: an ihm erkennt FOXhome die eigenen
Wechsel (etwa des Lademodus, der dann keine Wahl ist).

Seit Teil 5 (Baustein 3b Box stellen, 04.12.2026, Plan dort, Abschnitte "V13 und die Dienststelle" und "Stellbuch und Belege"): die Box
selbst (ocpp-Ladeprofil, Laden und Verfuegbarkeit der Box, die Anzeige der Freigabe), nur fuer den Teil 3b (`teil`) und nur bei offener
Verriegelung: der zweite Riegel steht hier, unmittelbar vor dem Aufruf, seit Stufe 2d, Schritt 5 der einzige (die Verriegelung setzt die
Integration; seit Stufe 2d zu nur nach dem Entladen, bis dahin offen nur mit dem Schalter "Box stellen uebernehmen", Zug A und FOXcores
"stellt nicht" an). Ein anderer Teil darf die Box nicht rufen, 3b nur die Box und die Meldung ans Handy (bis Stufe 2d, Schritt 4 auch
FOXcores Sollwert und Not-Aus als Spiegel). `ausfuehren` ruft blockierend mit Frist (15 s wie FOXcore) und
gibt den wahren Ausgang zurueck (angenommen, Zeitablauf, Fehler; verweigert, verriegelt oder ausgelassen ohne Aufruf); `beleg` feuert
foxhome_wallbox_stellbefehl Feld fuer Feld wie FOXcores foxcore_wallbox_stellbefehl und schreibt das Stellbuch (stellbuch.py), die
einzige gefeuerte Stelle von FOXhome neben den drei der Geraete; `phase_setzen` stellt die Phase ueber die lokale Schnittstelle der Box
(elli.py), mit derselben Verriegelung. Die Zaehler stehen je Teil (`je_teil`: ausgefuehrt, verweigert, verriegelt, fehler, ausgelassen).

Seit Baustein 5 (Uebernahme von FOXplugs, 05.12.2026, Plan docs/uebernahme_foxplugs_vorbereitung_2026-12-04.md; seit 04.12. darf FOXhome schalten),
nur mit dem eigenen Schalter "Geraete uebernehmen": fuer den Teil 5a die vier Dosen von FOXdev an und aus und die
Startfehler-Meldung in HA (Kennung foxplugs_start_failed_<Dose> wie FOXplugs; bis Stufe 2d nur bei offenem Schalt-Riegel, FOXplugs meldete
foxplugs_dry_run genau true); fuer den Teil 5b, was die 10 Automationen von FOXplugs rufen: notify an die Handys und tts.speak (Ziel und
Tablets aus HAs Einrichtung der Automationen; in `ERLAUBT` stehen dafuer Platzhalter, welche Dienste und Entitaeten gelten, sagt
`meldeziele`, das die Integration aus der Einrichtung setzt) und FOXhomes eigener Befehlsdienst foxhome.foxplugs_befehl (an der Stelle
von FOXcores, Ziel ist das Geraet); bis Stufe 2d, Schritt 5 auch die Rueckgabe der 4 Merker, nur bei offenem Melde-Riegel (alle 10
Automationen aus). Den Riegel je Teil setzt die Integration (`riegel_geraete`, ohne Eintrag zu), er gilt hier unmittelbar vor dem Aufruf:
seit Stufe 2d uebernommen offen, ausgeschaltet ohne Eintrag (bis Schritt 5 stand fuer 5b dann der Melde-Riegel der Rueckgabe da); ein Teil
5a oder 5b ruft nur seine Zeilen, kein anderer Teil ruft sie.
Dazu meldet nur dieses Modul die sieben Dienste von FOXplugs unter foxhome an (`geraete_dienste_anmelden`, nur diese Namen, mit Antwort
genau die vier wie bei FOXcore).

Seit Stufe 5c2b der Gliederung (12.12.2026) meldet es dazu den Dienst des Autos an (`auto_dienste_anmelden`, nur ladestand_setzen, ohne
Antwort, nur mit dem Auto): die Berichtigung des Ladestands von Hand. Er schaltet nichts in HA und ruft keinen Dienst.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import re
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from homeassistant.core import Context, HomeAssistant, SupportsResponse

from .anlage_werte import wert
from . import bestand
from .const import DOMAIN, RUECKFALL_ZIEL, RUECKFALL_ZIEL_GRENZEN, RUECKFALL_ZIEL_STANDARD
from .kern import einrichtung as E

_LOGGER = logging.getLogger(__name__)

# Seit Stufe 4b der Gliederung (11.12.2026) stehen die entity_ids der Anlage in bestand.py (der Haushalt bis 4c); die Namen hier
# bleiben fuer die, die sie lesen.
HANDY_DIENST = bestand.HANDY
# Teil 1 (4b): die Kennungen der Meldungen in HA, wie die zwei Automationen der PV-Rechnung sie setzen. Die Monatsmeldung heisst
# foxhome_pv_rechnung_<Monat>; ihr Ziel in ERLAUBT ist das Muster PV_MONATSMELDUNG, auf das nur eine Kennung genau dieser Form fuehrt.
PV_FEHLER_MONAT = wert("PV_FEHLER_MONAT", "foxhome_pv_rechnung_fehler")
PV_FEHLER_AUSBLICK = wert("PV_FEHLER_AUSBLICK", "foxhome_pv_ausblick_fehler")
PV_MONATSMELDUNG = wert("PV_MONATSMELDUNG", "foxhome_pv_rechnung_JJJJ-MM")
_PV_MONATSKENNUNG = re.compile(re.escape(PV_MONATSMELDUNG[:-len("JJJJ-MM")]) + "[0-9]{4}-[0-9]{2}")
# Teil 2 (4a): die Ziele des Fahrtenbuchs, wie die 6 Automationen sie setzen (der Kalender, die Kennung der Meldung)
FAHRTENBUCH_KALENDER = bestand.AUTO.get(E.AUTO_KALENDER)
FAHRTENBUCH_MELDUNG = bestand.AUTO.get(E.AUTO_MELDUNG)
# Teil 5 (3b): die Box, wie FOXcores FOXwallbox sie stellte (ocpp-Geraet, Laden und Verfuegbarkeit, die Anzeige der Freigabe). Nur der
# Teil 3b darf sie rufen. Bis Stufe 2d der Gliederung (Schritt 4, 09.12.2026) auch FOXcores Not-Aus-Dienst und Schieber als Spiegel.
BOX_GERAET = bestand.WALLBOX.get(E.BOX_GERAET)
BOX_LADEN = bestand.WALLBOX.get(E.BOX_LADEN)
BOX_VERFUEGBAR = bestand.WALLBOX.get(E.BOX_VERFUEGBAR)
BOX_FREIGABE = bestand.WALLBOX.get(E.BOX_FREIGABE)
TEIL_ZUG_A = "zug_a"  # Baustein 1, 2, 3a, 4a, 4b (Zug A)
TEIL_BOX = "3b"
STELLBEFEHL = "foxhome_wallbox_stellbefehl"  # das Ereignis je Beleg, Feld fuer Feld wie FOXcores foxcore_wallbox_stellbefehl
BELEGE_MAX = 5
ZAEHLER = ("ausgefuehrt", "verweigert", "verriegelt", "fehler", "ausgelassen")
EIGEN_S = 60.0  # so lange erkennt der Schatten der Box einen eigenen Aufruf von 3b an seinem Kontext
# Baustein 5 (05.12.2026): die 4 Merker der Sperrbildschirme und die Kennung der Meldung "liess sich nicht starten", wie FOXplugs und die
# 10 Automationen sie setzen. Die Merker schreibt die Dienststelle seit Stufe 2d, Schritt 5 nicht mehr (bis dahin bei der Rueckgabe);
# FOXhome haelt sie im eigenen Speicher. Handys und Sprachdienst stehen nicht im Repo (HAs Einrichtung der Automationen): ihre Zeilen
# tragen Platzhalter, die kein Dienst und keine Entitaet sein koennen. Die Dosen (FOXdevs Geraeteliste, device_key = die Dose) standen
# hier bis Stufe 4b, dritter Teil (GERAETE_DOSEN); seitdem meldet FOXdev seine Liste dem Ausfuehrer (geraete_setzen).
GERAETE_MERKER = wert("GERAETE_MERKER", ())
GERAETE_MELDUNG = E.MELDUNG_STARTFEHLER  # + device_key: FOXplugs' Fehlstart- und Einschaltfehler-Meldung (dieselbe Kennung)
GERAETE_HANDY = E.PLATZHALTER_HANDY  # ein Handy aus der Einrichtung der 10 Automationen (meldeziele "handys")
GERAETE_SPRACHDIENST = E.PLATZHALTER_SPRACHDIENST  # der Sprachdienst der Ansage (meldeziele "sprachdienste", "tablets")
TEIL_5A = "5a"  # Baustein 5a uebernommen: die Dosen schalten, die Startfehler-Meldung
TEIL_5B = "5b"  # Baustein 5b uebernommen: die Meldungen der 10 Automationen und FOXhomes Befehlsdienst
# Die Zeilen, die zu keinem Teil gehoeren: die Meldungen in HA der PV-Rechnung (Teil 1, 4b), mit den Kennungen der zwei Automationen
ZUSAETZLICH = frozenset({
    ("persistent_notification", "create", PV_FEHLER_MONAT),
    ("persistent_notification", "create", PV_MONATSMELDUNG),
    ("persistent_notification", "create", PV_FEHLER_AUSBLICK),
    ("persistent_notification", "dismiss", PV_FEHLER_AUSBLICK),
})
# Je Zeile (Domain, Dienst, Ziel); das Ziel ist die Entitaet, bei notify der Name des Dienstes (Teil 0, 03.12.2026), bei
# persistent_notification die Kennung der Meldung (Teil 1), bei ocpp das Geraet, bei FOXhomes Befehlsdienst die Dose. Seit Stufe 4b der
# Gliederung (11.12.2026) rechnet das Modell die Liste aus den Teilen des Haushalts (kern/einrichtung.freigaben, der Haushalt aus
# bestand.py) und den Zeilen oben; bis dahin stand sie hier Zeile fuer Zeile, mit denselben 39 Zeilen: die Meldung ans Handy und das
# Ausschalten des Auto-Waechters (Baustein 1 und 2; die Meldung ans Handy ist auch die der PV-Rechnung und von 3a und 3b), Kalender,
# Meldung und Parkplatz des Fahrtenbuchs (4a), seit 11.12.2026 der Versatz des Trackers (km-Abgleich am EU-Wert), Lademodus und
# Abfahrten aus (3a), die Box (3b; nur 3b ruft sie, ZIELE_3B: die Box und das Handy), die Dosen (5a) und die Meldungen und der
# Befehlsdienst der Geraete (5b; nur ihr Teil ruft sie, und er nur sie). Bis Stufe 2d, Schritt 5 standen hier auch die Helfer der
# Rueckgabe. Seit 4b, drittem Teil, kennt der Bestand keine Geraete: FREIGABEN (21 Zeilen) ist, was ein Ausfuehrer darf, bevor FOXdev
# ihm seine Geraeteliste meldet (Ausfuehrer.geraete_setzen); mit den vier Geraeten der Anlage sind es wieder die 39 Zeilen
# (ERLAUBT_5A und ERLAUBT_5B gibt es nur noch am Ausfuehrer, freigaben.nur_5a und nur_5b). tests/test_lesen.py prueft Zeile fuer Zeile.
# Seit Stufe 5c2b (12.12.2026) gibt das Auto nur noch Kalender und Meldung frei (Waechter, Parkplatz, Versatz, Lademodus und Abfahrten
# fuehrt FOXhome selbst): 14 Zeilen ohne Geraete, 32 mit den vier der Anlage.
FREIGABEN = E.freigaben(bestand.haushalt(), ZUSAETZLICH)
ERLAUBT = FREIGABEN.erlaubt
BOX_ZIELE = FREIGABEN.box_ziele
ZIELE_3B = FREIGABEN.ziele_3b  # was der Teil 3b rufen darf: die Box und die Meldung ans Handy (bis Schritt 4 auch den Spiegel)
# Schluessel, mit denen HA weitere Ziele waehlt (Geraet, Bereich, Etage, Label); bei notify waehlt `target` andere Empfaenger
WEITERE_ZIELE = ("device_id", "area_id", "floor_id", "label_id")
NICHT_VERFUEGBAR = "unavailable"
AUFRUF_FRIST_S = 15.0  # Teil 5: wie FOXcore (kern/box.py AUFRUF_FRIST_S)


def rueckfall_ziel(optionen) -> int:
    """Teil 3 (3a): die Einstellung "Rueckfall-Ziel" in ganzen Prozent (RUECKFALL_ZIEL_GRENZEN); fehlt sie oder passt sie nicht, 80.
    Der Kern liest sie als Rolle rueckfall_ziel statt FOXevvcs Ziel (bis Stufe 2d, Schritt 8 las der Schatten ohne FOXcar weiter
    FOXevvcs Zahl wie HA)."""
    wert = (optionen or {}).get(RUECKFALL_ZIEL)
    if isinstance(wert, bool):
        return RUECKFALL_ZIEL_STANDARD
    try:
        ziel = int(round(float(wert)))
    except (TypeError, ValueError):
        return RUECKFALL_ZIEL_STANDARD
    return ziel if RUECKFALL_ZIEL_GRENZEN[0] <= ziel <= RUECKFALL_ZIEL_GRENZEN[1] else RUECKFALL_ZIEL_STANDARD


class Ausfuehrer:
    """Ruft die erlaubten Dienste, zaehlt sie und merkt sich den letzten Fehler (ein Fehler stoert Home Assistant nicht)."""

    def __init__(self, hass: HomeAssistant, haushalt: Optional[E.Haushalt] = None) -> None:
        self.hass = hass
        # Stufe 4b: was dieser Ausfuehrer rufen darf (kern/einrichtung.Freigaben), aus seinem Haushalt (ohne Angabe der Bestand der
        # Anlage, bestand.py) und den Zeilen der PV-Rechnung (ZUSAETZLICH); die Geraete meldet FOXdev (geraete_setzen)
        self.haushalt: E.Haushalt = bestand.oder(haushalt)
        self.freigaben: E.Freigaben = E.freigaben(self.haushalt, ZUSAETZLICH)
        self.ausgefuehrt = 0
        self.fehler: Optional[str] = None
        self.letzter: Optional[dict] = None
        self.verweigert = 0
        self.ausgelassen = 0  # Ziel fehlt oder ist nicht verfuegbar, notify-Dienst nicht angemeldet: nicht gerufen, kein Fehler
        self.letzter_ausgelassen: Optional[dict] = None
        # Teil 5 (3b): die Verriegelung der Box (None: offen, sonst der Grund), die lokale Schnittstelle der Box (elli.py) und das
        # Stellbuch setzt die Integration; ohne Verriegelung ist sie zu. Die Zaehler je Teil; verriegelt zaehlt auch insgesamt.
        self.verriegelung: Optional[Callable[[], Optional[str]]] = None
        self.elli: Any = None
        self.stellbuch: Any = None
        self.verriegelt = 0
        self.je_teil: Dict[str, Dict[str, int]] = {t: {k: 0 for k in ZAEHLER} for t in (TEIL_ZUG_A, TEIL_BOX, TEIL_5A, TEIL_5B)}
        # Baustein 5: die Riegel der Geraete je Teil (TEIL_5A: Schalt-Riegel, TEIL_5B: Melde-Riegel; je None: offen, sonst der Grund),
        # ohne Eintrag zu; und was die Einrichtung der 10 Automationen fuer die Platzhalter nennt ({"handys": Namen der notify-Dienste,
        # "sprachdienste": tts-Entitaeten, "tablets": media_player}). Beides setzt die Integration.
        self.riegel_geraete: Dict[str, Callable[[], Optional[str]]] = {}
        self.meldeziele: Optional[Callable[[], Dict[str, Any]]] = None
        self.belege: List[Dict[str, Any]] = []  # die juengsten Belege von FOXhome (BELEGE_MAX), neueste zuletzt
        self._eigene: Dict[str, float] = {}  # Kontext -> Zeit der eigenen Aufrufe von 3b (der Schatten der Box erkennt sie daran)

    def geraete_setzen(self, geraete: Iterable[E.Teil]) -> None:
        """Stufe 4b, dritter Teil: die Geraete aus FOXdevs Geraeteliste (beim Start und nach jeder Aenderung, geraete_eigen.py) statt
        der bisherigen; die Freigaben folgen (je Dose die Zeilen von 5a und 5b). Bevor FOXdev meldet, darf der Ausfuehrer keine Dose."""
        self.haushalt = E.mit_geraeten(self.haushalt, geraete)
        self.freigaben = E.freigaben(self.haushalt, ZUSAETZLICH)

    def _zaehlen(self, teil: str, art: str) -> None:
        self.je_teil.setdefault(teil, {k: 0 for k in ZAEHLER})[art] += 1

    def rufen(self, domain: str, dienst: str, daten: Dict[str, Any], teil: str = TEIL_ZUG_A) -> bool:
        """Ruft einen Dienst aus `ERLAUBT` fuer genau ein Ziel; gibt zurueck, ob er gerufen wird. Verweigert (Fehler, kein Aufruf):
        Dienst oder Ziel nicht in `ERLAUBT`, mehrere Ziele, ohne Ziel, die Box ausser fuer 3b. Verriegelt (kein Aufruf): 3b bei
        geschlossener Verriegelung, 5a und 5b bei geschlossenem Riegel. Ausgelassen (gezaehlt, kein Fehler): das Ziel fehlt in HA oder
        ist nicht verfuegbar, bei notify, persistent_notification, ocpp und foxhome ist der Dienst nicht angemeldet (bis Stufe 2d,
        Schritt 4 auch foxcore)."""
        if not self._pruefen(domain, dienst, daten, teil):
            return False
        if teil == TEIL_ZUG_A:
            self.hass.async_create_task(self._rufen(domain, dienst, dict(daten)))
        else:  # Teil 5: die Meldung der Wache von 3b, gezaehlt bei 3b (bis Stufe 2d, Schritt 5 auch die Rueckgabe der Merker von 5b)
            self.hass.async_create_task(self._rufen(domain, dienst, dict(daten), teil=teil))
        return True

    async def rufen_warten(self, domain: str, dienst: str, daten: Dict[str, Any], kontext: Any = None) -> bool:
        """Teil 3 (3a): wie `rufen`, wartet aber, bis HA den Dienst ausgefuehrt hat (wie der Schritt einer Automation), und ruft mit dem
        Kontext des Aufrufers. Gibt zurueck, ob gerufen wurde und HA ohne Fehler zurueckkam."""
        if not self._pruefen(domain, dienst, daten):
            return False
        return await self._rufen(domain, dienst, dict(daten), kontext)

    async def ausfuehren(self, domain: str, dienst: str, daten: Dict[str, Any], teil: str = TEIL_BOX) -> str:
        """Teil 5 (3b): ein Aufruf an die Box oder den Spiegel, blockierend mit Frist (AUFRUF_FRIST_S wie FOXcore) und eigenem Kontext.
        Zurueck kommt der wahre Ausgang wie im Kern der Box: "ok", "zeitablauf", "fehler:<Typ>: <Meldung>"; ohne Aufruf "verweigert: ...",
        "verriegelt: ..." oder "ausgelassen: ...". "ok" heisst: HA kam ohne Fehler zurueck, nicht, dass die Box gehorcht hat."""
        grund = self._hindernis(domain, dienst, daten, teil)
        if grund is not None:
            return grund
        kontext = Context()
        jetzt = time.monotonic()
        self._eigene = {k: t for k, t in self._eigene.items() if jetzt - t < EIGEN_S}
        self._eigene[kontext.id] = jetzt
        ausgang: List[str] = []
        if await self._rufen(domain, dienst, dict(daten), kontext, teil=teil, frist=AUFRUF_FRIST_S, ausgang=ausgang):
            return "ok"
        return ausgang[0] if ausgang else "fehler:Unbekannt: ohne Ausgang"

    def ist_eigen(self, kontext_id: Any) -> bool:
        """Teil 5 (3b): kam dieser Aufruf von 3b selbst (sein Kontext)?"""
        t = self._eigene.get(kontext_id) if kontext_id is not None else None
        return t is not None and time.monotonic() - t < EIGEN_S

    def _pruefen(self, domain: str, dienst: str, daten: Dict[str, Any], teil: str = TEIL_ZUG_A) -> bool:
        """Darf und kann der Aufruf geschehen? Verweigert, verriegelt und ausgelassen wie bei `rufen` beschrieben (gezaehlt)."""
        return self._hindernis(domain, dienst, daten, teil) is None

    def _hindernis(self, domain: str, dienst: str, daten: Dict[str, Any], teil: str) -> Optional[str]:
        """None, wenn der Aufruf geschehen darf und kann; sonst warum nicht ("verweigert: ...", "verriegelt: ...", "ausgelassen: ...")."""
        # Baustein 5b: ein Handy aus der Einrichtung der 10 Automationen steht in ERLAUBT als Platzhalter (sein Dienstname nicht)
        nachschlagen = GERAETE_HANDY if (teil == TEIL_5B and domain == "notify") else dienst
        frei = self.freigaben
        ziele = {z for d, s, z in frei.erlaubt if (d, s) == (domain, nachschlagen)}
        if not ziele:
            return self._verweigern(f"nicht erlaubt: {domain}.{dienst}", teil)
        if any(k in daten for k in WEITERE_ZIELE) or (domain == "notify" and "target" in daten):
            return self._verweigern(f"mehrere Ziele: {domain}.{dienst}", teil)
        if domain == "notify":
            ziel = dienst
        elif domain == "persistent_notification":
            # Teil 1 (4b): das Ziel ist die Kennung der Meldung; mit entity_id wuerde HA nichts davon tun, also auch FOXhome nicht
            if "entity_id" in daten:
                return self._verweigern(f"nicht erlaubt: {domain}.{dienst} mit entity_id", teil)
            kennung = daten.get("notification_id")
            if not isinstance(kennung, str) or not kennung:
                return self._verweigern(f"ohne Ziel: {domain}.{dienst}", teil)
            ziel = PV_MONATSMELDUNG if _PV_MONATSKENNUNG.fullmatch(kennung) else kennung
        elif domain == "ocpp":
            # Teil 5 (3b): das Ziel ist das ocpp-Geraet (devid) wie bei FOXcore; eine Entitaet waehlt hier nichts
            if {"entity_id"} & set(daten):
                return self._verweigern(f"nicht erlaubt: {domain}.{dienst} mit entity_id", teil)
            ziel = daten.get("devid")
            if not isinstance(ziel, str) or not ziel:
                return self._verweigern(f"ohne Ziel: {domain}.{dienst}", teil)
        elif domain == "foxhome":
            # Baustein 5b: FOXhomes eigener Befehlsdienst der Geraete; das Ziel ist das Geraet (device_key: sein Schluessel, bis Stufe 4e,
            # drittem Teil, die Dose) wie bei FOXcores Dienst, eine Entitaet waehlt hier nichts
            if "entity_id" in daten:
                return self._verweigern(f"nicht erlaubt: {domain}.{dienst} mit entity_id", teil)
            ziel = daten.get("device_key")
            if not isinstance(ziel, str) or not ziel:
                return self._verweigern(f"ohne Ziel: {domain}.{dienst}", teil)
        else:
            eid = daten.get("entity_id")
            if isinstance(eid, (list, tuple, set, frozenset)):
                if len(eid) > 1:
                    return self._verweigern(f"mehrere Ziele: {domain}.{dienst}", teil)
                eid = next(iter(eid), None)
            if not isinstance(eid, str) or not eid.strip():
                return self._verweigern(f"ohne Ziel: {domain}.{dienst}", teil)
            if "," in eid:
                return self._verweigern(f"mehrere Ziele: {domain}.{dienst}", teil)
            ziel = eid.strip()
        zeilenziel = ziel
        if teil == TEIL_5B and domain in ("notify", "tts"):
            # Baustein 5b: das Handy bzw. der Sprachdienst (und die Tablets der Ansage) nur aus der Einrichtung der 10 Automationen
            zeilenziel = self._meldeziel(domain, ziel, daten)
            if zeilenziel is None:
                return self._verweigern(f"nicht erlaubt: {domain}.{dienst} -> {ziel} (nicht in der Einrichtung der Geraete)", teil)
        if zeilenziel not in ziele:
            return self._verweigern(f"nicht erlaubt: {domain}.{dienst} -> {ziel}", teil)
        zeile = (domain, nachschlagen, zeilenziel)
        if teil in (TEIL_5A, TEIL_5B):
            if zeile not in (frei.nur_5a if teil == TEIL_5A else frei.nur_5b):
                return self._verweigern(f"nicht erlaubt: {domain}.{dienst} -> {ziel} (nicht {teil})", teil)
        elif zeile in frei.nur_5a or zeile in frei.nur_5b:
            return self._verweigern(f"nicht erlaubt: {domain}.{dienst} -> {ziel} (nur {TEIL_5A if zeile in frei.nur_5a else TEIL_5B})",
                                    teil)
        if teil != TEIL_BOX and ziel in frei.box_ziele:
            return self._verweigern(f"nicht erlaubt: {domain}.{dienst} -> {ziel} (nur 3b)", teil)
        if teil == TEIL_BOX and ziel not in frei.ziele_3b:
            return self._verweigern(f"nicht erlaubt: {domain}.{dienst} -> {ziel} (nicht 3b)", teil)
        if teil == TEIL_BOX and domain != "notify":
            # Teil 5: der zweite Riegel, unmittelbar vor dem Aufruf (seit Stufe 2d, Schritt 5 der einzige; der erste stand vor jedem Schritt)
            zu = self._verriegelt_weil()
            if zu is not None:
                self.verriegelt += 1
                self._zaehlen(teil, "verriegelt")
                _LOGGER.info("FOXhome Uebernahme: %s.%s fuer %s verriegelt (%s)", domain, dienst, ziel, zu)
                return f"verriegelt: {zu}"
        if teil in (TEIL_5A, TEIL_5B):
            # Baustein 5: der Riegel des Teils unmittelbar vor dem Aufruf (seit Stufe 2d uebernommen offen; ohne Eintrag zu)
            zu = self._geraete_riegel_weil(teil)
            if zu is not None:
                self.verriegelt += 1
                self._zaehlen(teil, "verriegelt")
                _LOGGER.info("FOXhome Uebernahme: %s.%s fuer %s verriegelt (%s)", domain, dienst, ziel, zu)
                return f"verriegelt: {zu}"
        grund = self._nicht_da(domain, dienst, ziel)
        if grund is not None:
            self.ausgelassen += 1
            self._zaehlen(teil, "ausgelassen")
            self.letzter_ausgelassen = {"zeit": datetime.now(timezone.utc).isoformat(), "dienst": f"{domain}.{dienst}", "ziel": ziel,
                                        "grund": grund}
            _LOGGER.debug("FOXhome Uebernahme: %s.%s fuer %s ausgelassen (%s)", domain, dienst, ziel, grund)
            return f"ausgelassen: {grund}"
        return None

    def _verriegelt_weil(self) -> Optional[str]:
        """Teil 5: warum die Box zu ist (None: offen). Ohne Verriegelung ist sie zu; eine, die wirft, auch."""
        if self.verriegelung is None:
            return "Box stellen uebernehmen ist aus"
        try:
            return self.verriegelung()
        except Exception as err:  # noqa: BLE001 - im Zweifel zu
            return f"Verriegelung nicht lesbar ({type(err).__name__})"

    def _geraete_riegel_weil(self, teil: str) -> Optional[str]:
        """Baustein 5: warum der Teil 5a bzw. 5b zu ist (None: offen). Ohne Eintrag ist er zu, einer, der wirft, auch. Seit Stufe 2d
        setzt die Integration uebernommen beide offen (bis dahin Schalt- und Melde-Riegel), ausgeschaltet keinen (bis Schritt 5 stand
        fuer 5b dann der Melde-Riegel der Rueckgabe da)."""
        riegel = self.riegel_geraete.get(teil)
        if riegel is None:
            return "Geraete uebernehmen ist aus"
        try:
            return riegel()
        except Exception as err:  # noqa: BLE001 - im Zweifel zu
            return f"Riegel nicht lesbar ({type(err).__name__})"

    def _meldeziel(self, domain: str, ziel: str, daten: Dict[str, Any]) -> Optional[str]:
        """Baustein 5b: der Platzhalter in ERLAUBT fuer ein Handy (notify) bzw. den Sprachdienst (tts) aus der Einrichtung der 10
        Automationen; None, wenn das Ziel (bei tts auch ein Tablet der Ansage) nicht dazu gehoert oder die Einrichtung fehlt."""
        try:
            bekannt = (self.meldeziele() if self.meldeziele is not None else None) or {}
        except Exception:  # noqa: BLE001 - im Zweifel nicht
            return None
        if domain == "notify":
            return GERAETE_HANDY if ziel in (bekannt.get("handys") or ()) else None
        tablets = daten.get("media_player_entity_id")
        tablets = [tablets] if isinstance(tablets, str) else tablets
        if not isinstance(tablets, (list, tuple)) or not tablets:
            return None
        if not all(isinstance(t, str) and t in (bekannt.get("tablets") or ()) for t in tablets):
            return None
        return GERAETE_SPRACHDIENST if ziel in (bekannt.get("sprachdienste") or ()) else None

    def _verweigern(self, text: str, teil: str = TEIL_ZUG_A) -> str:
        self.verweigert += 1
        self.fehler = text
        self._zaehlen(teil, "verweigert")
        _LOGGER.warning("FOXhome Uebernahme: %s", self.fehler)
        return f"verweigert: {text}"

    def _nicht_da(self, domain: str, dienst: str, ziel: str) -> Optional[str]:
        """Warum der Aufruf ins Leere ginge (HA laesst ein nicht verfuegbares Ziel still aus und wirft bei einem fehlenden Dienst). Bei
        notify und persistent_notification (Teil 1), ocpp (Teil 5) und foxhome (Baustein 5b) gibt es keine Entitaet: verfuegbar heisst,
        der Dienst ist angemeldet (bis Stufe 2d, Schritt 4 auch FOXcores Not-Aus-Dienst)."""
        # Teil 5 (3b): das Geraet der Box; Baustein 5b: FOXhomes Befehlsdienst der Geraete
        ohne_entitaet = domain in ("ocpp", "foxhome")
        if domain in ("notify", "persistent_notification"):
            ohne_entitaet = True
        if ohne_entitaet:
            return None if self.hass.services.has_service(domain, dienst) else "Dienst nicht angemeldet"
        zustand = self.hass.states.get(ziel)
        if zustand is None:
            return "fehlt"
        if zustand.state == NICHT_VERFUEGBAR:
            return "nicht verfuegbar"
        return None

    async def _rufen(self, domain: str, dienst: str, daten: Dict[str, Any], kontext: Any = None, *, teil: str = TEIL_ZUG_A,
                     frist: Optional[float] = None, ausgang: Optional[List[str]] = None) -> bool:
        """Der eine Dienstaufruf (blocking); mit Kontext nur, wenn der Aufrufer einen mitgibt (Teil 3). Teil 5 (3b): mit Frist (wie
        FOXcore: jeder TimeoutError unter der Frist ist ein Zeitablauf), gezaehlt je Teil; geht er schief, legt er den Ausgang wie im Kern
        der Box ("zeitablauf" oder "fehler:<Typ>: <Meldung>") in `ausgang` ab, wenn der Aufrufer eine Liste mitgibt."""
        try:
            async with (contextlib.nullcontext() if frist is None else asyncio.timeout(frist)):
                await self.hass.services.async_call(domain, dienst, daten, blocking=True, **({} if kontext is None else {"context": kontext}))
        except Exception as err:  # noqa: BLE001 - ein Fehler beim Rufen darf Home Assistant nicht stoeren
            self._zaehlen(teil, "fehler")
            zeitablauf = frist is not None and isinstance(err, TimeoutError)
            if ausgang is not None:
                ausgang.append("zeitablauf" if zeitablauf else f"fehler:{type(err).__name__}: {err}")
            self.fehler = f"{domain}.{dienst}: {type(err).__name__}: {err}"
            if zeitablauf:
                self.fehler = f"{domain}.{dienst}: Zeitablauf nach {frist:g} s"
            _LOGGER.warning("FOXhome Uebernahme: %s", self.fehler)
            return False
        self.ausgefuehrt += 1
        self._zaehlen(teil, "ausgefuehrt")
        self.letzter = {"zeit": datetime.now(timezone.utc).isoformat(), "dienst": f"{domain}.{dienst}"}
        return True

    async def phase_setzen(self, wert: str, teil: str = TEIL_BOX) -> str:
        """Teil 5 (3b): die Phase ueber die lokale Schnittstelle der Box (wie FOXcore, zwei Versuche). Nur fuer 3b und nur bei offener
        Verriegelung (derselbe zweite Riegel). Zurueck: "ok" angenommen, "nein" nicht angenommen, "fehler:..." ohne Schnittstelle oder
        bei einem Fehler, "verweigert: ..." oder "verriegelt: ..." ohne Aufruf. Die Anmeldung steht nirgends."""
        if teil != TEIL_BOX:
            return self._verweigern(f"nicht erlaubt: Phase der Box fuer {teil} (nur 3b)", teil)
        zu = self._verriegelt_weil()
        if zu is not None:
            self.verriegelt += 1
            self._zaehlen(teil, "verriegelt")
            return f"verriegelt: {zu}"
        if self.elli is None:
            self._zaehlen(teil, "fehler")
            return "fehler:ElliFehlt: Adresse und Anmeldung der Box sind nicht eingetragen"
        try:
            angenommen = bool(await self.elli.phase_setzen(wert))
        except Exception as err:  # noqa: BLE001 - die Schnittstelle der Box darf Home Assistant nicht stoeren
            self._zaehlen(teil, "fehler")
            return f"fehler:{type(err).__name__}"
        self._zaehlen(teil, "ausgefuehrt" if angenommen else "fehler")
        return "ok" if angenommen else "nein"

    async def beleg(self, belege: List[Dict[str, Any]]) -> None:
        """Teil 5 (3b): je Beleg das Ereignis foxhome_wallbox_stellbefehl (Feld fuer Feld wie FOXcores foxcore_wallbox_stellbefehl, mit
        FOXhome als Absender), eine Zeile im Protokoll wie bei FOXcore und eine im Stellbuch. Wirft nie: der Beleg darf den Stellweg nicht
        reissen. Die einzige Stelle, an der FOXhome ein Ereignis feuert (neben den drei der Geraete an ihrer Anbindung)."""
        for b in belege:
            daten = dict(b)
            self.belege = (self.belege + [daten])[-BELEGE_MAX:]
            try:
                self.hass.bus.async_fire(STELLBEFEHL, daten)
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("FOXhome Stellbefehl nicht gefeuert: %s", type(err).__name__)
            text = ("FOXhome Wallbox-Stellbefehl: %s ueber %s -> %s (Quelle %s%s)"
                    % (daten.get("wunsch_laden") or daten.get("wunsch_phase") or "-", daten.get("weg"), daten.get("ergebnis"),
                       daten.get("quelle"), ", %s" % daten.get("grund") if daten.get("grund") else ""))
            if daten.get("ergebnis") in ("fehlgeschlagen", "verriegelt"):
                _LOGGER.warning(text)
            else:
                _LOGGER.info(text)
            if self.stellbuch is not None:
                try:
                    await self.hass.async_add_executor_job(self.stellbuch.schreiben, daten)
                except Exception as err:  # noqa: BLE001
                    _LOGGER.warning("FOXhome Stellbuch nicht geschrieben: %s", type(err).__name__)

    def melden(self, daten: Dict[str, Any], teil: str = TEIL_ZUG_A) -> bool:
        # Stufe 4c, dritter Teil: an das Handy des Haupteintrags (ohne Handy verweigert: nicht in den Freigaben)
        return self.rufen("notify", E.handy(self.haushalt), daten, teil)

    def meldung_zeigen(self, titel: Any, text: Any, kennung: str) -> bool:
        """Teil 1 (4b): eine Meldung in HA (persistent_notification.create) mit einer Kennung aus `ERLAUBT`."""
        return self.rufen("persistent_notification", "create", {"title": titel, "message": text, "notification_id": kennung})

    def meldung_weg(self, kennung: str) -> bool:
        """Teil 1 (4b): eine Meldung in HA wegnehmen (persistent_notification.dismiss)."""
        return self.rufen("persistent_notification", "dismiss", {"notification_id": kennung})

    # Bis Stufe 5c2b (12.12.2026) standen hier ausschalten (input_boolean.turn_off: der Auto-Waechter, bis 5c1) und helfer_schreiben
    # (input_number.set_value: Parkplatz und Versatz des Trackers, bis 5c2a; bis Stufe 2d, Schritt 5 auch Texte, Zeiten und an oder aus
    # fuer die Rueckgabe). Seit 5c2b nennt der Untereintrag des Autos keinen dieser Helfer mehr, also gibt es auch kein Ziel dafuer.


# Baustein 6: die lesenden Dienste (nur mit Antwort, nur diese Namen, nur mit der Uebernahme von 6a-6d angemeldet).
LESENDE_DIENSTE = frozenset({"get_access_log", "get_solar_forecast_history"})


def lesende_dienste_anmelden(hass: HomeAssistant, dienste: Dict[str, Tuple[Any, Any]]) -> Callable[[], None]:
    """Meldet die lesenden Dienste an (Name -> (Rumpf, Schema)) und gibt das Abmelden zurueck. Ein fremder Name meldet nichts an."""
    fremd = sorted(set(dienste) - LESENDE_DIENSTE)
    if fremd:
        raise ValueError(f"FOXhome meldet nur lesende Dienste an, nicht: {fremd}")
    for name, (rumpf, schema) in dienste.items():
        hass.services.async_register(DOMAIN, name, rumpf, schema=schema, supports_response=SupportsResponse.ONLY)

    def abmelden() -> None:
        for name in dienste:
            hass.services.async_remove(DOMAIN, name)

    return abmelden


# Baustein 5 (05.12.2026): die sieben Dienste von FOXplugs unter foxhome, mit FOXcores Namen und Schema, nur mit dem Schalter "Geraete
# uebernehmen" angemeldet; mit Antwort (OPTIONAL, auch ohne response_variable rufbar) genau die vier, die FOXcore mit Antwort meldet.
GERAETE_DIENSTE = frozenset({"set_foxplugs", "set_foxplugs_device_override", "reset_foxplugs_learning", "set_foxplugs_program",
                             "foxplugs_befehl", "set_foxplugs_sperre", "foxplugs_programm", "foxdev_voreinstellungen"})
GERAETE_MIT_ANTWORT = frozenset({"reset_foxplugs_learning", "foxplugs_befehl", "set_foxplugs_sperre", "foxplugs_programm",
                                 "foxdev_voreinstellungen"})  # Stufe 3e: der achte Dienst, mit Antwort


def geraete_dienste_anmelden(hass: HomeAssistant, dienste: Dict[str, Tuple[Any, Any]]) -> Callable[[], None]:
    """Baustein 5: meldet die Dienste der Geraete an (Name -> (Rumpf, Schema)) und gibt das Abmelden zurueck. Ein fremder Name meldet
    nichts an."""
    fremd = sorted(set(dienste) - GERAETE_DIENSTE)
    if fremd:
        raise ValueError(f"FOXhome meldet als Dienste der Geraete nur die acht von FOXdev an, nicht: {fremd}")
    for name, (rumpf, schema) in dienste.items():
        antwort = SupportsResponse.OPTIONAL if name in GERAETE_MIT_ANTWORT else SupportsResponse.NONE
        hass.services.async_register(DOMAIN, name, rumpf, schema=schema, supports_response=antwort)

    def abmelden_geraete() -> None:
        for name in dienste:
            hass.services.async_remove(DOMAIN, name)

    return abmelden_geraete


# Stufe 5c2b der Gliederung (12.12.2026): der Dienst des Autos, ohne Antwort, nur mit dem Auto angemeldet. Er schaltet nichts in HA: Er
# berichtigt FOXhomes eigenen Ladestand von Hand (schatten.auto_dienste, Schatten.ladestand_setzen).
AUTO_DIENSTE = frozenset({"ladestand_setzen"})


def auto_dienste_anmelden(hass: HomeAssistant, dienste: Dict[str, Tuple[Any, Any]]) -> Callable[[], None]:
    """Stufe 5c2b: meldet den Dienst des Autos an (Name -> (Rumpf, Schema)) und gibt das Abmelden zurueck. Ein fremder Name meldet nichts
    an."""
    fremd = sorted(set(dienste) - AUTO_DIENSTE)
    if fremd:
        raise ValueError(f"FOXhome meldet als Dienst des Autos nur ladestand_setzen an, nicht: {fremd}")
    for name, (rumpf, schema) in dienste.items():
        hass.services.async_register(DOMAIN, name, rumpf, schema=schema, supports_response=SupportsResponse.NONE)

    def abmelden_auto() -> None:
        for name in dienste:
            hass.services.async_remove(DOMAIN, name)

    return abmelden_auto
