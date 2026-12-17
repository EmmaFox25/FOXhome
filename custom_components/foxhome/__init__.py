"""FOXhome: die Integration, ein Eintrag. Stand Stufe 3f der Gliederung (11.12.2026, docs/gliederung_plan_2026-12-08.md).

Begonnen hat sie rein lesend (25.10.2026: nur lesen, erfassen und auswerten; Automatiken erst, wenn die Anlage steht und laeuft;
Regeln V13 und V14). Seit der Uebernahme von FOXcore (Bausteine 1 bis 6, 30.11. bis 07.12.2026; FOXcore ist seit S8 am 07.12.2026 aus)
steuert sie selbst, jede Ausnahme von V13 mit dem Ja des Betreibers.

Was die Einrichtung (async_setup_entry) anlegt:
  - das Lesesystem: alle 5 s die Groessen aus dem Katalog (`katalog.py`, fest auf FOXhome, je mit FOXcores Entitaet als Vorgaenger
    fuer den Rueckblick der Karte), Viertelstunden und Statuswechsel in `/config/.storage/foxhome.db` (bis Stufe 4e
    `/config/foxhome.db`, von dort zieht die Datei beim ersten Laden um: kern/ablage.umziehen);
  - FOXcar ueber die Quellenweiche (`quellenweiche.py`): Ladestand-Schaetzung und Meldungen (Baustein 1 und 2, `schatten.py` und
    `schatten_meldungen.py`), Laden steuern (3a, `laden_eigen.py`), die Box (3b, `box_eigen.py`, nur mit der Ladestation in HA:
    box_eigen.ladestation_da), das Fahrtenbuch (4a, `fahrtenbuch_eigen.py`) und die PV-Rechnung (4b, `pv_eigen.py`);
  - Baustein 6: den eigenen Verlauf (6a, `schatten_verlauf.py`), die eigene Prognose (6b, `prognose_eigen.py`), Haus- und
    Speicherzahlen aus der Speicher-Einstellung des Dialogs (6c, `schatten_haus_speicher.py`, kern/speicher_eigenschaften.py) und die
    Zutritte mit zwei lesenden Diensten mit Antwort (6d, `quellen_dienste.py`);
  - FOXdev, die Geraete (Baustein 5, `geraete_eigen.py`): der Kern rechnet mit eigener Ablage, schaltet die Dosen und schickt die
    Meldungen der Geraete; dazu die acht Dienste unter foxhome. Ein neuer Haushalt startet im Handbetrieb ohne Geraete
    (geraete_eigen.VOREINSTELLUNG), die Prognose wartet dort auf ihre Flaechen, Haus und Speicher auf die Speicher-Einstellung;
  - die Geraete in HAs Registry (`teile.py`: die Zentrale, FOXsun, FOXcar, FOXcar Box, FOXdev und je Haushaltsgeraet "FOXdev <Name>").
Seit Stufe 4c (Eintragsversion 1.2, `migration.py`) steht der Haushalt im Eintrag: der Haupteintrag in seinen Daten, Auto, Wallbox und
die Geraete als Untereintraege mit ihren Geraeten in HA; die Freigaben des Ausfuehrers kommen von dort (die Geraete wie bisher von
FOXdev), die Leser nehmen ihre Rollen noch aus dem Bestand. Seit Stufe 4d, zweitem Teil (1.3), traegt die Einrichtung die Geraete:
Der Dialog "Geraet" legt sie an und aendert sie, und FOXdevs Liste folgt den Untereintraegen (vor dem ersten Takt von FOXdev).
Die Plattformen: sensor immer, switch, number, button und select nur fuer Box und Geraete (const.plattformen).
Seit Stufe 4e, erstem Teil (11.12.2026), liegt FOXhomes Ablage in HAs .storage, und entfernt der Betreiber FOXhome in HA, raeumt es sie
weg (async_remove_entry, aufraeumen.py); Fremdes bleibt.
Seit Stufe 5a (12.12.2026) liefert FOXhome die Karte selbst aus (`karte.py`: statischer Pfad, Lader mit fester Adresse, Zusatzmodul des
Frontends); bis dahin lag sie von Hand kopiert unter /config/www/foxhome.

Wie es dazu kam, steht im Plan und in den Berichten unter docs/: die Schatten (FOXhome rechnete neben FOXcore mit und verglich, vom
29.11. bis Stufe 2d, Schritt 8 am 10.12.2026), die Schalter der Uebernahme (bis Stufe 2d im Dialog, bis 3f in const.py), das
Zurueckgeben an HAs Helfer beim Ausschalten (bis Stufe 2d, Schritt 5); der vorige Kopf dieser Datei im Commit 2d13ea4. Was die
Schatten-Module heute selbst rechnen, bleibt unter ihrem alten Namen.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from importlib.util import find_spec

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store

from . import aufraeumen, bestand, box_zugang, dashboard, karte, migration, teile
from .box_eigen import EigeneBox, ladestation_da
from .const import DATEI, ELLI_ADRESSE, ELLI_BENUTZER, ELLI_PASSWORT, ORT, PLATTFORMEN, TAKT_S, elli_zugang, plattformen
from .elli import ElliSchnittstelle
from .fahrtenbuch_eigen import EigenesFahrtenbuch
from .foxcar_einstellungen import ERZEUGER as EINSTELLUNGEN, FoxcarEinstellungen
from .geraete_eigen import EigeneGeraete, EigeneMeldungen, liste_laden, projektion_aus, rumpfe
from .ueberschuss_eigen import Ueberschuss
from .katalog import katalog
from .laden_eigen import EigenesLaden
from .quellen_dienste import lesende_dienste
from .quellenweiche import Erzeuger2, Quellenweiche
from .kern.ablage import Ablage, umziehen
from .kern.erfassung import Erfasser
from .kern.lesen import ist_text, messwerte
from .kern import einrichtung as E
from .kern import speicher_eigenschaften as SE
from .schatten import Schatten, auto_dienste
from .schatten_haus_speicher import HausSpeicherSchatten
from .schatten_meldungen import MeldungenSchatten
from .prognose_eigen import EigenePrognose
from .schatten_verlauf import VerlaufSchatten
from .stellbuch import DATEI as STELLBUCH_DATEI, Stellbuch
from .uebernahme import (TEIL_5A, TEIL_5B, Ausfuehrer, auto_dienste_anmelden, geraete_dienste_anmelden, lesende_dienste_anmelden,
                         rueckfall_ziel)

# Die PV-Rechnung des Betreibers (pv_eigen.py mit pv_quellen.py, pv_bericht.py und kern/pv_rechnung.py) bleibt im privaten Repo
# (Stufe 6b der Gliederung): fehlt sie, fehlt nur sie (ohne ihre Sensoren und Meldungen).
if find_spec(f"{__package__}.pv_eigen") is not None:
    from .pv_eigen import EigenePvRechnung
else:
    EigenePvRechnung = None

_LOGGER = logging.getLogger(__name__)


class Lesesystem:
    """Liest den Katalog, gibt die Proben dem Erfasser und schreibt, was fertig ist."""

    def __init__(self, hass: HomeAssistant, ablage: Ablage, haushalt: E.Haushalt | None = None) -> None:
        self.hass = hass
        self.ablage = ablage
        # Seit Stufe 2d, Schritt 9 (10.12.2026) fest der Katalog mit FOXhomes Entitaeten (katalog.NACHFOLGER: Haus, Prognose, Box, Geraete,
        # Sonne, Speicher, Auto), je mit FOXcores als Vorgaenger fuer den Rueckblick der Karte. Bis dahin waehlten ihn uebernommen_6,
        # uebernommen_3b (die Box), uebernommen_5 (die Geraete) und ohne_foxcore (gueltige Speicher-Einstellung). Seit Stufe 4c, drittem
        # Teil, im Haushalt der Einrichtung (ohne Angabe der Bestand).
        self.katalog = katalog(haushalt)
        self.erfasser = Erfasser(ist_text(self.katalog))
        self.letzte_werte: dict = {}
        self.letzte_probe_ts: float | None = None
        self.letzte_viertelstunde_ts: int | None = None
        self.viertelstunden = 0
        self.ereignisse = 0
        self.fehler: str | None = None
        self.zuhoerer: list = []
        self.schatten: Schatten | None = None
        self.meldungen: MeldungenSchatten | None = None
        # 3a und 4a: FOXhomes eigenes Laden und Fahrtenbuch (laden_eigen.py, fahrtenbuch_eigen.py), seit Stufe 2d, Schritt 8 immer; bis
        # dahin hielten beide Felder die Schatten (uebernommen gaben sie an das eigene weiter, ausgeschaltet verglichen sie mit HA)
        self.laden: EigenesLaden | None = None
        # der Befund der Zugangsprobe der Box (box_zugang.py), Attribut box_zugang; seit Stufe 2d, Schritt 8 hier (bis dahin hielt ihn der
        # Box-Schatten, den es seitdem nicht mehr gibt)
        self.box_zugang: dict | None = None
        self.fahrtenbuch: EigenesFahrtenbuch | None = None
        self.einstellungen: FoxcarEinstellungen | None = None  # Stufe 5c1: die Einstellungen des Autos (nur mit dem Auto)
        self.pv: EigenePvRechnung | None = None  # 4b; bis Stufe 2d, Schritt 8 hielt das Feld den Schatten der PV-Rechnung
        # Baustein 5: 5a auch noch nicht bereit (fuer das Entladen) und 5b; bis Stufe 2d, Schritt 8 hielten beide Felder die Schatten
        # (der von 5a gab uebernommen an EigeneGeraete weiter, ausgeschaltet verglich der von 5b allein)
        self.geraete: EigeneGeraete | None = None
        self.geraete_meldungen: EigeneMeldungen | None = None
        self.verlauf: VerlaufSchatten | None = None
        self.prognose: EigenePrognose | None = None  # 6b; bis Stufe 2d, Schritt 8 hielt das Feld den Schatten der Prognose
        self.haus_speicher: HausSpeicherSchatten | None = None
        self.ausfuehrer: Ausfuehrer | None = None
        self.box_eigen: EigeneBox | None = None  # Teil 5 (3b): nur mit "Box stellen uebernehmen"
        self.geraete_eigen: EigeneGeraete | None = None  # Baustein 5: nur mit "Geraete uebernehmen" (und bereit)
        self.ueberschuss: Ueberschuss | None = None  # seit 0.21.0 die Ueberschussgeraete (Waermepumpe, Heizung), nur mit FOXdev
        self.zugang_pruefen = None  # Zugangsprobe der Box (box_zugang.py): nur mit eingetragenem Box-Zugang
        self.plattformen: list = list(PLATTFORMEN)
        self.eintrag: dict | None = None  # Stufe 4c: Version des Eintrags und Untereintraege je Art (migration.zusammenfassung)
        self._laeuft = False

    def zustaende(self) -> dict:
        aus = {}
        for g in self.katalog:
            # Nur die Entitaet aus dem Katalog. Bis Stufe 2d, Schritt 9 nahm das Lesesystem fuer den Status der Box den Vorgaenger auf,
            # solange FOXhomes Box fehlte oder nicht verfuegbar war (Teil 5, 3b: FOXcore stellte dann; FOXcores Status gibt es seit 07.12.
            # nicht mehr, fehlend und nicht verfuegbar sind beide kein Wert).
            zustand = self.hass.states.get(g.entity_id)
            aus[g.entity_id] = None if zustand is None else (zustand.state, dict(zustand.attributes))
        return aus

    async def takt(self, jetzt) -> None:
        # Haengt ein Schreibvorgang laenger als ein Takt, faellt der naechste Takt aus, statt sich zu ueberlappen.
        if self._laeuft:
            return
        self._laeuft = True
        try:
            await self._takt(jetzt)
        finally:
            self._laeuft = False

    async def _takt(self, jetzt) -> None:
        werte = messwerte(self.zustaende(), self.katalog)
        zeilen, ereignisse = self.erfasser.probe(jetzt.timestamp(), werte)
        erster = self.letzte_probe_ts is None
        fehler_vorher = self.fehler
        if zeilen or ereignisse:
            try:
                await self.hass.async_add_executor_job(self.ablage.schreibe, zeilen, ereignisse)
                self.fehler = None
            except Exception as err:  # noqa: BLE001 - ein Schreibfehler darf Home Assistant nicht stoeren
                self.fehler = f"{type(err).__name__}: {err}"
                _LOGGER.warning("FOXhome: Aufnahme nicht geschrieben (%s)", self.fehler)
        self.letzte_werte = werte
        self.letzte_probe_ts = jetzt.timestamp()
        if zeilen:
            self.viertelstunden += len({z.anfang_ts for z in zeilen})
            self.letzte_viertelstunde_ts = max(z.anfang_ts for z in zeilen)
        self.ereignisse += len(ereignisse)
        # Der Statussensor meldet sich nur beim ersten Takt, nach einer geschriebenen Viertelstunde und wenn sich der Fehler
        # aendert. Jede Meldung mit geaenderten Angaben ist ein Zustandswechsel und kostet eine Recorder-Zeile (Regel H18);
        # im 5-s-Takt waeren es rund 17.000 am Tag, so sind es rund 100.
        if erster or zeilen or self.fehler != fehler_vorher:
            for melden in list(self.zuhoerer):
                melden()

    async def abschluss(self) -> None:
        zeilen = self.erfasser.abschluss()
        if zeilen:
            await self.hass.async_add_executor_job(self.ablage.schreibe, zeilen, [])


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # Stufe 5a (12.12.2026): FOXhome liefert die Karte selbst aus (karte.py), einmal je Lauf von HA; scheitert es, geht es weiter
    await karte.anmelden(hass)
    # Stufe 4e, erster Teil (11.12.2026): die Ablage liegt in .storage; liegt sie noch im Konfigurationsordner, zieht sie vorher um
    alter_ort, pfad = hass.config.path(DATEI), hass.config.path(*ORT)
    try:
        umzug = await hass.async_add_executor_job(umziehen, alter_ort, pfad)
    except OSError as fehler:
        umzug, pfad = None, alter_ort
        _LOGGER.error("FOXhome: die Ablage zieht nicht nach .storage um (%s: %s), sie bleibt diesmal im Konfigurationsordner",
                      type(fehler).__name__, fehler)
    if umzug == "umgezogen":
        _LOGGER.info("FOXhome: die Ablage ist aus dem Konfigurationsordner nach .storage umgezogen")
    elif umzug == "beide":
        _LOGGER.warning("FOXhome: die Ablage liegt in .storage und noch einmal im Konfigurationsordner (%s); es gilt die in .storage, "
                        "die andere bleibt unberuehrt liegen", DATEI)
    ablage = Ablage(pfad)
    await hass.async_add_executor_job(ablage.anlegen)
    optionen = getattr(entry, "options", None) or {}
    # Stufe 4d, dritter Teil: der Zugang der Box ab 1.4 aus dem Teil Wallbox, sonst wie bisher aus den Optionen (gleiche Schluessel)
    zugang_daten = migration.zugang(entry)
    # Stufe 2d (09.12.2026): die Schalter der Uebernahme gelten als an (bis Stufe 3f const.uebernommen). Die Box gibt es mit der
    # Ladestation in HA, seit
    # Schritt 8 gleich, was unter "Box stellen uebernehmen" gespeichert ist (Teil 5, 3b; bis dahin schaltete ein gespeichertes false aus).
    # Baustein 6 (Verlauf, Prognose, Haus- und Speicherzahlen) seit Schritt 8 ebenso, gleich, was unter "Quellen uebernehmen" steht,
    # und FOXcar (1, 2, 3a, 4a und 4b), gleich, was unter "FOXcar uebernehmen" steht: die Einrichtung liest keinen der vier mehr.
    # Stufe 4c, dritter Teil (11.12.2026): Was FOXhome liest, steht im Haushalt der Einrichtung (ab 1.2 im Eintrag, sonst der Bestand).
    # FOXcar (Schatten, Fahrtenbuch, Laden, Meldungen) gibt es nur mit den Teilen Auto und Wallbox, die Box dazu nur mit der Ladestation
    # in HA; ein frischer Eintrag ohne Teile richtet beides nicht ein (Teile hinzufuegen kommt mit 4d).
    haushalt = bestand.oder(migration.haushalt(entry))
    auto_da = haushalt.eins(E.AUTO) is not None and haushalt.eins(E.WALLBOX) is not None
    box_an = auto_da and ladestation_da(hass, haushalt)
    # S5 des Plans zum Abschalten von FOXcore: die Speicher der Haus- und Speicherrechnung (seit Stufe 2d, Schritt 6 nur die Einstellung;
    # seit Stufe 4d, fuenftem Teil, ab 1.5 die Speicher aus ihren Teilen, Netzzaehler und Ladeziel weiter aus den Optionen)
    speicher_einstellung = SE.einstellung(migration.speicher_optionen(entry))
    # seit Stufe 2d, Schritt 9 der Katalog fest mit FOXhomes Entitaeten (bis dahin mit 6 und 5 an, der Box nach box_an und Sonne, Speicher
    # und Auto nach der gueltigen Einstellung)
    system = Lesesystem(hass, ablage, haushalt)
    system.ausfuehrer = Ausfuehrer(hass, haushalt=haushalt)  # Stufe 4c: ab 1.2 aus dem Eintrag, sonst der Bestand
    # Baustein 5, seit Stufe 2d (09.12.2026, Schritt 3) ohne Schalt- und Melde-Riegel: 5a und 5b sind offen (bis Schritt 8 nur mit
    # "Geraete uebernehmen"; ausgeschaltet blieben beide ohne Eintrag zu, bis Schritt 5 stand fuer 5b dann der Melde-Riegel da).
    system.ausfuehrer.riegel_geraete[TEIL_5A] = system.ausfuehrer.riegel_geraete[TEIL_5B] = lambda: None
    # Quellenweiche (Teil 0): Baustein 2 liest Ladestand, Ladeart, Punkte je kWh und Versatz im Prozess bei Baustein 1, spaet gebunden
    # wie prognose_quelle bei 6. Seit Stufe 2d, Schritt 8 (10.12.2026) gibt es die Weiche immer, und 1 und 2 sind immer uebernommen (bis
    # dahin nur mit "FOXcar uebernehmen"; ausgeschaltet keine Weiche, alle lasen HA). Teil 2: 4a liest Ladestand, Anker, Anker-Zeit und
    # Versatz bei Baustein 1, Baustein 1 die laufende Fahrt bei 4a.
    # Teil 3 (3a): 3a liest Ladestand und Punkte je kWh bei 1 und den Merkzettel seit der letzten Ladung bei 2 (ueber die Huelle Erzeuger2),
    # 1 und 2 lesen Ladeziel, Merker und Fenster der Vorklimatisierung bei 3a.
    erzeuger_2 = Erzeuger2(hass, lambda: system.meldungen, uhr=lambda: system.laden.uhr())
    weiche = Quellenweiche({"1": lambda: system.schatten, "2": lambda: erzeuger_2, "3a": lambda: system.laden,
                            "4a": lambda: system.fahrtenbuch})
    if box_an:
        # Teil 5 (3b): Status, Wunsch und Sollwert der Box liefert FOXhomes Box (box_eigen.Erzeuger3b) fuer 1, 2 und 3a
        weiche.dazu("3b", lambda: None if system.box_eigen is None else system.box_eigen.erzeuger)
    if auto_da:
        # Stufe 5c1 (12.12.2026): die Einstellungen des Autos als eigene Entitaeten am Geraet FOXcar (foxcar_einstellungen.py), mit ihrem
        # Speicher vor allen Lesern (2, 3a, 4a lesen sie im Prozess, Erzeuger 5c); ohne Speicher die Vorgaben (bis Stufe 5c2b einmal aus
        # den Helfern, die der Untereintrag des Autos nannte)
        system.einstellungen = FoxcarEinstellungen(hass)
        await system.einstellungen.vorbereiten()
        weiche.dazu(EINSTELLUNGEN, lambda: system.einstellungen)
        system.schatten = Schatten(hass, ausfuehrer=system.ausfuehrer, weiche=weiche)
    # Teil 2 (4a): das Fahrtenbuch entsteht (mit seinem Speicher) vor dem Anmelden von Baustein 1, der die laufende Fahrt dort liest;
    # angemeldet wird es an seiner alten Stelle (die Reihenfolge der Lauscher bleibt). Teil 3 (3a): ebenso Laden steuern (mit seinem
    # Speicher), vor dem Anmelden von 1 und 2, die dort lesen. Bis Stufe 2d, Schritt 8 (10.12.2026) entstanden hier die Schatten von 4a
    # und 3a, auch ohne FOXcar (dann verglichen sie mit HA); uebernommen gaben sie an das eigene Fahrtenbuch und Laden weiter. Seit
    # Schritt 8 gleich, was unter "FOXcar uebernehmen" gespeichert ist; bis dahin schaltete ein gespeichertes false aus.
    if auto_da:
        system.fahrtenbuch = EigenesFahrtenbuch(hass, system.ausfuehrer, weiche)
        await system.fahrtenbuch.vorbereiten()
        system.laden = EigenesLaden(hass, system.ausfuehrer, weiche, rueckfall_ziel=rueckfall_ziel(optionen))
        system.laden.einstellungen = lambda: system.einstellungen  # Stufe 5c1: Lademodus und Abfahrten im Prozess setzen
        await system.laden.vorbereiten()
    if box_an:
        # Teil 5 (3b): FOXhomes Box mit ihrem Speicher, vor dem Anmelden von 1, 2 und 3a (sie lesen dort). Seit Stufe 2d ohne Zug A und
        # ohne den Stand des Box-Schattens, seit Schritt 8 ganz ohne ihn (die Wache hoert selbst auf die Dienstaufrufe, box_eigen.py).
        system.box_eigen = EigeneBox(hass, system.ausfuehrer)
        # das Stellbuch vor dem Speicher der Box: sie liest dort den letzten Befehl Start/Pause fuer die erste Lesung (09.12.2026)
        system.ausfuehrer.stellbuch = Stellbuch(hass.config.path(".storage", STELLBUCH_DATEI))
        await system.box_eigen.vorbereiten()
        system.ausfuehrer.verriegelung = system.box_eigen.verriegelung
        if all(elli_zugang(zugang_daten)):  # ein leerer Benutzer gilt als "technician" wie bei FOXcore (06.12.2026)
            system.ausfuehrer.elli = ElliSchnittstelle(hass, *elli_zugang(zugang_daten))
        system.laden.box = lambda: system.box_eigen
        for abmelden in system.box_eigen.anmelden():
            entry.async_on_unload(abmelden)
    entry.async_on_unload(erzeuger_2.abmelden)
    entry.runtime_data = system
    entry.async_on_unload(async_track_time_interval(hass, system.takt, timedelta(seconds=TAKT_S)))
    if auto_da:
        for abmelden in system.schatten.anmelden():
            entry.async_on_unload(abmelden)
        # Stufe 5c1: die Uebernahme der Einstellungen beim Start von HA; 2, 3a und 4a warten ueber die Quellenweiche (wenn_bereit), bis
        # sie steht (mit eigenem Speicher steht sie schon beim Laden)
        for abmelden in system.einstellungen.anmelden():
            entry.async_on_unload(abmelden)
        system.meldungen = MeldungenSchatten(hass, ausfuehrer=system.ausfuehrer, weiche=weiche)
        system.meldungen.einstellungen = lambda: system.einstellungen  # Stufe 5c1: den Waechter im Prozess ausschalten
        for abmelden in system.meldungen.anmelden():
            entry.async_on_unload(abmelden)
        for abmelden in system.laden.anmelden():  # seit Teil 8d-C gibt es 3a und 4a immer (bis dahin nur mit "FOXcar uebernehmen")
            entry.async_on_unload(abmelden)
    # Zugangsprobe der Box (06.12.2026, box_zugang.py): Ist der Box-Zugang ganz oder zum Teil eingetragen, meldet sich FOXhome nach dem
    # Laden einmal lesend an der Box an (oder sagt, was fehlt); das Ergebnis steht im Attribut box_zugang, seit Stufe 2c (09.12.2026) am
    # Lesesystem (vorher am Box-Schatten, der es bis Schritt 8 von 2d weiter hielt). Mit der Box dieselbe Schnittstelle wie die
    # Dienststelle (ein Token). Die Aufgabe endet mit dem Entladen.
    if any(str(zugang_daten.get(k) or "").strip() for k in (ELLI_ADRESSE, ELLI_BENUTZER, ELLI_PASSWORT)):
        zugang = elli_zugang(zugang_daten)
        fehlend = box_zugang.fehlende_felder(*zugang)
        elli = system.ausfuehrer.elli if system.ausfuehrer.elli is not None else (None if fehlend else ElliSchnittstelle(hass, *zugang))
        def zugang_melden(stand: dict) -> None:
            system.box_zugang = dict(stand)
            for melden in list(system.zuhoerer):  # das Lesesystem zeigt den Befund (Stufe 2c)
                melden()

        system.zugang_pruefen = (lambda warten=asyncio.sleep: box_zugang.pruefen(hass, elli, fehlend, zugang_melden, warten,
                                                                                  haushalt=haushalt))
        entry.async_create_background_task(hass, system.zugang_pruefen(), "foxhome_box_zugang")
    if auto_da:
        for abmelden in system.fahrtenbuch.anmelden():
            entry.async_on_unload(abmelden)
    # Teil 1 (4b): FOXhome rechnet, schreibt und meldet die PV-Rechnung selbst (pv_eigen.py), mit FOXhomes Seite von Baustein 6; der
    # eigene Speicher steht vor den Sensoren bereit (nach einem Neustart sofort der letzte Stand). Bis Stufe 2d, Schritt 8 (10.12.2026)
    # entstand hier der Schatten der PV-Rechnung, der nur mit "FOXcar uebernehmen" an die eigene Rechnung weitergab (ohne verglich er mit
    # dem Skript) und sie nach dem Schalter "Quellen uebernehmen" mit oder ohne 6 lesen liess. Seit Schritt 8 gleich, was unter
    # "FOXcar uebernehmen" gespeichert ist; bis dahin schaltete ein gespeichertes false aus.
    if EigenePvRechnung is not None:  # Stufe 6b: nur mit der PV-Rechnung des Betreibers
        system.pv = EigenePvRechnung(hass, system.ausfuehrer)
        await system.pv.vorbereiten()
        for abmelden in system.pv.anmelden():
            entry.async_on_unload(abmelden)

    def eigene_prognose():
        """Baustein 6 uebernommen: FOXhomes eigene Prognose (6b) fuer Verlauf, Haus- und Speicherzahlen und (Baustein 5 uebernommen) die
        Geraete. Spaet gebunden: die Prognose entsteht erst nach dem Verlauf (die Reihenfolge der Einrichtung bleibt; bis Stufe 2d,
        Schritt 8 entstand an ihrer Stelle der Schatten der Prognose)."""
        return None if system.prognose is None else system.prognose.quelle()

    prognose_quelle = eigene_prognose
    eigen_5, meldungen_5 = None, None
    try:
        # Baustein 5: 5b (mit dem eigenen Speicher der Merker) und 5a (beim ersten Oeffnen Optionen und Ablage von FOXcore, einmal);
        # mit Baustein 6 die Eingaenge von FOXhome selbst (Prognose, Haus- und Speicherzahlen, Projektion; spaet gebunden). Seit Stufe
        # 2d, Schritt 8 immer, gleich, was unter "Geraete uebernehmen" gespeichert ist (bis dahin schaltete ein gespeichertes false aus,
        # und die Schatten von 5a und 5b verglichen mit FOXcore; der Log-Filter des Kerns der Geraete ging mit ihnen).
        meldungen_5 = EigeneMeldungen(hass, system.ausfuehrer, speicherladen_quelle=(
            lambda: projektion_aus(system.haus_speicher)))
        await meldungen_5.vorbereiten()
        eigen_5 = EigeneGeraete(hass, system.ausfuehrer, prognose_quelle=prognose_quelle, haus_speicher=lambda: system.haus_speicher,
                                meldungen=meldungen_5)
        await eigen_5.vorbereiten()
        if migration.traegt_geraete(entry):
            # Stufe 4d, zweiter Teil: FOXdevs Liste folgt den Geraeten der Einrichtung, vor dem ersten Takt
            befund = eigen_5.geraete_aus_einrichtung(migration.geraete_der_einrichtung(entry))
            if befund and any(befund.values()):
                _LOGGER.info("FOXhome: FOXdevs Liste folgt der Einrichtung (%s)", befund)
        meldungen_5.eigen = eigen_5
        eigen_5._nach_start.append(meldungen_5._bei_start)  # 5b beginnt nach dem ersten Takt von 5a (der Status steht dann)
        system.ausfuehrer.meldeziele = meldungen_5.meldeziele
    except Exception:  # noqa: BLE001 - die Geraete duerfen die Einrichtung (und die anderen Schatten) nicht mitnehmen
        _LOGGER.exception("FOXhome: die Uebernahme der Geraete startet nicht")
        eigen_5, meldungen_5 = None, None
    if eigen_5 is not None:
        try:
            for abmelden in eigen_5.anmelden():
                entry.async_on_unload(abmelden)
            system.geraete = eigen_5
        except Exception:  # noqa: BLE001 - die Geraete duerfen die Einrichtung (und die anderen Schatten) nicht mitnehmen
            _LOGGER.exception("FOXhome: die Geraete melden sich nicht an")
    if meldungen_5 is not None:
        try:
            for abmelden in meldungen_5.anmelden():
                entry.async_on_unload(abmelden)
            system.geraete_meldungen = meldungen_5
        except Exception:  # noqa: BLE001 - auch die Meldungen duerfen die Einrichtung nicht mitnehmen
            _LOGGER.exception("FOXhome: die Meldungen der Geraete melden sich nicht an")
    if eigen_5 is not None and eigen_5.bereit:
        # Baustein 5 uebernommen: die Entitaeten von FOXdev und die sieben Dienste von FOXplugs unter foxhome (V13-Ausnahme wie 6d)
        system.geraete_eigen = eigen_5
        entry.async_on_unload(geraete_dienste_anmelden(hass, rumpfe(eigen_5)))
        try:
            # seit 0.21.0: die Ueberschussgeraete (Klasse Waermepumpe / Heizung) schaltet FOXdev nach der Wahl (ueberschuss_eigen.py)
            ueberschuss = Ueberschuss(hass, system.ausfuehrer, eigen_5, katalog=lambda: system.katalog)
            await ueberschuss.vorbereiten()
            for abmelden in ueberschuss.anmelden():
                entry.async_on_unload(abmelden)
            system.ueberschuss = eigen_5.ueberschuss = ueberschuss
        except Exception:  # noqa: BLE001 - die Ueberschussgeraete duerfen FOXdev und die Einrichtung nicht mitnehmen
            _LOGGER.exception("FOXhome: die Ueberschussgeraete starten nicht")
    try:
        # Baustein 6 uebernommen: FOXhome fuehrt den Verlauf selbst (eigene Lesung um :10, einmal die Uebergabe aus FOXcores Datei),
        # mit FOXhomes eigener Prognose (6b, prognose_quelle). Seit Stufe 2d, Schritt 8 nur dieser Weg (bis dahin mit
        # uebernommen=system.uebernommen_6; ohne die Uebernahme verglich der Schatten des Verlaufs mit FOXcores Datei).
        # S5: auch die Zusammenfassung des Autos selbst (schatten_verlauf.auto_eigen); seit Stufe 2d, Schritt 9 immer (bis dahin nur mit
        # gueltiger Speicher-Einstellung, sonst aus FOXevvc in FOXcore, das es seit S8 nicht mehr gibt).
        verlauf = VerlaufSchatten(hass, prognose_quelle=prognose_quelle,
                                  eigenes_auto=True, haushalt=haushalt)
        for abmelden in verlauf.anmelden():
            entry.async_on_unload(abmelden)
        system.verlauf = verlauf
    except Exception:  # noqa: BLE001 - auch der Verlauf darf die Einrichtung nicht mitnehmen
        _LOGGER.exception("FOXhome: der Verlauf startet nicht")
    try:
        # Baustein 6 uebernommen: FOXhome holt und rechnet die Prognose selbst (prognose_eigen.py, sieben Sensoren sensor.foxsun_*). Bis
        # Stufe 2d, Schritt 8 (10.12.2026) legte sie der Schatten der Prognose an, der ohne die Uebernahme FOXcores Prognose nachrechnete.
        # Seit Stufe 6g mit den Flaechen der Einrichtung (Teile "Sonne"); ohne sie mit der gespeicherten Einstellung wie bisher.
        prognose = EigenePrognose(hass, flaechen=E.flaechen(haushalt))
        for abmelden in prognose.anmelden():
            entry.async_on_unload(abmelden)
        system.prognose = prognose
    except Exception:  # noqa: BLE001 - auch die eigene Prognose darf die Einrichtung nicht mitnehmen
        _LOGGER.exception("FOXhome: die eigene Prognose startet nicht")
    try:
        # Baustein 6: FOXhome rechnet Bilanz (sensor.foxsun_hausverbrauch, sensor.foxsun_netzeinspeisung) und zahlen() selbst, mit
        # FOXhomes Verlauf (6a) und FOXhomes eigener Prognose (6b, prognose_quelle); seit Stufe 2d, Schritt 8 ohne den Vergleich.
        haus_speicher = HausSpeicherSchatten(hass, prognose_quelle=prognose_quelle,
                                             speicher_einstellung=speicher_einstellung)
        for abmelden in haus_speicher.anmelden():
            entry.async_on_unload(abmelden)
        system.haus_speicher = haus_speicher
    except Exception:  # noqa: BLE001 - auch der Schatten der Haus- und Speicherzahlen darf die Einrichtung nicht mitnehmen
        _LOGGER.exception("FOXhome: der Schatten der Haus- und Speicherzahlen startet nicht")
    # Baustein 6: die zwei lesenden Dienste mit Antwort (Zutritte, Prognose-Rueckblick), wie FOXcores gleichnamige; seit Stufe 2d,
    # Schritt 8 immer (bis dahin nur mit "Quellen uebernehmen").
    entry.async_on_unload(lesende_dienste_anmelden(hass, lesende_dienste(hass)))
    if system.schatten is not None:
        # Stufe 5c2b (12.12.2026): die Berichtigung des Ladestands von Hand (foxhome.ladestand_setzen), nur mit dem Auto
        entry.async_on_unload(auto_dienste_anmelden(hass, auto_dienste(lambda: system.schatten)))
    if migration.ist_1_2(entry) and system.geraete_eigen is not None:
        # Stufe 4c: die Untereintraege der Geraete folgen FOXdevs Liste (nur mit geladener Liste), vor dem Zuhoerer der Einstellungen
        # (ein neuer Untereintrag laedt so nicht neu) und vor den Plattformen. Seit 4d, zweitem Teil, nur noch, solange der Eintrag 1.2
        # bleibt (die Migration auf 1.3 ging schief); ab 1.3 folgt die Liste der Einrichtung (oben), und hier haengen nur noch Geraete
        # mit der alten Kennung um (etwa nach einem Rueckweg mit einer Fassung vor 4c).
        try:
            if migration.traegt_geraete(entry):
                befund = {"umgehaengt": migration.geraete_umhaengen(hass, entry)}
            else:
                befund = migration.geraete_abgleichen(hass, entry, system.ausfuehrer.haushalt.von(E.GERAET))
            if any(befund.values()):
                _LOGGER.info("FOXhome: Untereintraege der Geraete abgeglichen (%s)", befund)
        except Exception:  # noqa: BLE001 - der Abgleich darf die Einrichtung nicht mitnehmen
            _LOGGER.exception("FOXhome: der Abgleich der Geraete mit ihren Untereintraegen ist gescheitert")
    teile.geraete_merken(entry)
    system.eintrag = migration.zusammenfassung(entry)  # Stufe 4c: fuers Lesesystem
    # Aendert sich die Einstellung der Uebernahme, laedt FOXhome neu: vorher speichern beide Schatten ihren Stand (Entladen).
    entry.async_on_unload(entry.add_update_listener(_einstellungen_geaendert))
    # Teil 5: switch, number, button und select nur mit "Box stellen uebernehmen"; Baustein 5: switch und number auch mit den Geraeten;
    # Stufe 5c1: mit dem Auto die sechs Plattformen seiner Einstellungen
    system.plattformen = plattformen(box_an, system.geraete_eigen is not None, auto=system.einstellungen is not None)
    # Stufe 1 der Gliederung (09.12.2026, teile.py): zuerst das Geraet der Zentrale, damit jedes andere Geraet gleich an ihr haengt
    teile.zentrale_anlegen(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, system.plattformen)
    # 0.22.0 (17.12.2026): ein neuer Haushalt bekommt sein Dashboard von FOXhome (dashboard.py), einmal, wenn HA gestartet ist; ein
    # vorhandenes bleibt unberuehrt, und scheitert es, geht es weiter. Zuletzt: die Pruefung laeuft nach den Starts der Schatten
    dashboard.einrichten(hass, entry)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Stufe 4c: 1.1 -> 1.2, Stufe 4d, zweiter Teil: 1.2 -> 1.3, dritter Teil: 1.3 -> 1.4, fuenfter Teil: 1.4 -> 1.5 und 1.5 -> 1.6
    (migration.py), nacheinander. Wirft ein Schritt, bleibt der Eintrag auf der Version davor und laedt wie bisher; der naechste Start
    versucht es wieder. Eine hoehere Hauptversion kennt diese Fassung nicht."""
    if entry.version > migration.VERSION:
        return False
    if entry.version == migration.VERSION and (entry.minor_version or 1) < migration.NEBENVERSION_HAUSHALT:
        try:
            befund = migration.nach_1_2(hass, entry)
        except Exception:  # noqa: BLE001 - lieber wie bisher laden als gar nicht; der naechste Start versucht es wieder
            _LOGGER.exception("FOXhome: die Migration auf 1.2 ist gescheitert, der Eintrag bleibt 1.1")
            return True
        hass.config_entries.async_update_entry(entry, minor_version=migration.NEBENVERSION_HAUSHALT)
        _LOGGER.info("FOXhome: Eintrag auf 1.2 migriert (%s)", befund)
    if entry.version == migration.VERSION and (entry.minor_version or 1) < migration.NEBENVERSION_GERAETE:
        try:
            befund = migration.nach_1_3(hass, entry, await liste_laden(hass))
        except Exception:  # noqa: BLE001 - lieber wie bisher laden als gar nicht; der naechste Start versucht es wieder
            _LOGGER.exception("FOXhome: die Migration auf 1.3 ist gescheitert, der Eintrag bleibt 1.2")
            return True
        hass.config_entries.async_update_entry(entry, minor_version=migration.NEBENVERSION_GERAETE)
        _LOGGER.info("FOXhome: Eintrag auf 1.3 migriert, die Einrichtung traegt die Geraete (%s)", befund)
    if entry.version == migration.VERSION and (entry.minor_version or 1) < migration.NEBENVERSION_WALLBOX:
        try:
            befund = migration.nach_1_4(hass, entry)
        except Exception:  # noqa: BLE001 - lieber wie bisher laden als gar nicht; der naechste Start versucht es wieder
            # ohne die Ausnahme selbst: sie koennte einen Wert des Zugangs nennen
            _LOGGER.error("FOXhome: die Migration auf 1.4 ist gescheitert, der Eintrag bleibt 1.3")
            return True
        hass.config_entries.async_update_entry(entry, minor_version=migration.NEBENVERSION_WALLBOX)
        _LOGGER.info("FOXhome: Eintrag auf 1.4 migriert, der Zugang der Box steht im Teil Wallbox (%s)", befund)
    if entry.version == migration.VERSION and (entry.minor_version or 1) < migration.NEBENVERSION_SPEICHER:
        try:
            befund = migration.nach_1_5(hass, entry)
        except Exception as fehler:  # noqa: BLE001 - lieber wie bisher laden als gar nicht; der naechste Start versucht es wieder
            # nur die Art der Ausnahme: ohne Wallbox steht ein Zugang der Box noch in den Optionen (nach_1_4), sie koennte ihn nennen
            _LOGGER.error("FOXhome: die Migration auf 1.5 ist gescheitert (%s), der Eintrag bleibt 1.4", type(fehler).__name__)
            return True
        hass.config_entries.async_update_entry(entry, minor_version=migration.NEBENVERSION_SPEICHER)
        _LOGGER.info("FOXhome: Eintrag auf 1.5 migriert, die Speicher sind Teile (%s)", befund)
    if entry.version == migration.VERSION and (entry.minor_version or 1) < migration.NEBENVERSION_NETZ:
        try:
            befund = migration.nach_1_6(hass, entry)
        except migration.NetzzaehlerUneins:
            _LOGGER.warning("FOXhome: die Migration auf 1.6 wartet, der Eintrag bleibt 1.5: Die Speicher-Einstellung (Konfigurieren, Speicher "
                            "einstellen) nennt einen anderen Netzzaehler als der Haupteintrag (Neu konfigurieren); sind beide gleich, zieht "
                            "er beim naechsten Laden um")
            return True
        except Exception as fehler:  # noqa: BLE001 - lieber wie bisher laden als gar nicht; der naechste Start versucht es wieder
            _LOGGER.error("FOXhome: die Migration auf 1.6 ist gescheitert (%s), der Eintrag bleibt 1.5", type(fehler).__name__)
            return True
        hass.config_entries.async_update_entry(entry, minor_version=migration.NEBENVERSION_NETZ)
        _LOGGER.info("FOXhome: Eintrag auf 1.6 migriert, Netzzaehler und Ladeziel der Speicher stehen im Haupteintrag (%s)", befund)
    if entry.version == migration.VERSION and (entry.minor_version or 1) < migration.NEBENVERSION_SAAT:
        # Stufe 5c2b (12.12.2026): die Saat-Rollen aus dem Untereintrag des Autos (FOXhome liest sie seit 5c1 und 5c2a nicht mehr)
        try:
            befund = migration.nach_1_7(hass, entry)
        except Exception as fehler:  # noqa: BLE001 - die Rollen liest keiner mehr: lieber 1.6 mit ihnen als gar nicht laden
            _LOGGER.error("FOXhome: die Migration auf 1.7 ist gescheitert (%s), der Eintrag bleibt 1.6", type(fehler).__name__)
            return True
        hass.config_entries.async_update_entry(entry, minor_version=migration.NEBENVERSION_SAAT)
        _LOGGER.info("FOXhome: Eintrag auf 1.7 migriert, die Saat-Rollen des Autos sind weg (%s)", befund)
    return True


async def _einstellungen_geaendert(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # Teil 5 (3b): seit Stufe 2d, Schritt 5 ohne Rueckgabe; bis dahin glich das Ausschalten von "Box stellen uebernehmen" oder Zug A
    # zuerst den Not-Aus der Box ab
    box = getattr(entry.runtime_data, "box_eigen", None)
    entladen = await hass.config_entries.async_unload_platforms(entry, getattr(entry.runtime_data, "plattformen", PLATTFORMEN))
    if entladen:
        await entry.runtime_data.abschluss()
        for schatten in (entry.runtime_data.schatten, entry.runtime_data.meldungen, entry.runtime_data.fahrtenbuch, entry.runtime_data.pv):
            if schatten is not None:
                await schatten.abschluss()
        if entry.runtime_data.laden is not None:  # Teil 3 (3a): uebernommen der Speicher der 3 Merker
            await entry.runtime_data.laden.abschluss()
        if entry.runtime_data.einstellungen is not None:  # Stufe 5c1: der Speicher der Einstellungen des Autos
            await entry.runtime_data.einstellungen.abschluss()
        if box is not None:  # Teil 5 (3b): nichts mehr stellen, der Speicher der Box
            await box.abschluss()
        for teil in (entry.runtime_data.geraete, entry.runtime_data.geraete_meldungen,  # Baustein 5: die Speicher von 5a und 5b
                     entry.runtime_data.ueberschuss):  # seit 0.21.0: der Speicher der Ueberschussgeraete
            if teil is not None:
                await teil.abschluss()
        teile.zentrale_vergessen(entry.entry_id)
    return entladen


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Stufe 4e, erster Teil (11.12.2026): Entfernt der Betreiber FOXhome in HA, raeumt es danach (HA hat schon entladen) seine Ablage
    weg: die Speicher ueber HAs Store, die Dateien in .storage und die Ablage am alten Ort (aufraeumen.py). Fremdes bleibt.
    Seit Stufe 5a (12.12.2026) zuerst die Karte als Zusatzmodul des Frontends heraus (karte.abmelden)."""
    karte.abmelden(hass)
    for schluessel in aufraeumen.SPEICHER:
        await Store(hass, 1, schluessel).async_remove()
    weg, fehler = await hass.async_add_executor_job(aufraeumen.wegraeumen, hass.config.path())
    if fehler:
        _LOGGER.warning("FOXhome entfernt: %d Dateien der Ablage nicht weggeraeumt (%s)", len(fehler), ", ".join(fehler))
    _LOGGER.info("FOXhome entfernt: Ablage weggeraeumt (%d Speicher, %d Dateien)", len(aufraeumen.SPEICHER), len(weg))


async def async_remove_config_entry_device(hass: HomeAssistant, entry: ConfigEntry, device_entry) -> bool:
    """16.12.2026: HA fragt, ehe es ein Geraet von FOXhome loescht (Knopf "Loeschen" am Geraet). Nur ein verwaistes, nur bei geladenem
    Eintrag (teile.loeschbar)."""
    return teile.loeschbar(hass, entry, device_entry)
