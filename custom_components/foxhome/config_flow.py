"""Einrichtung von FOXhome: ein Eintrag. Was gelesen wird, steht im Katalog.

Seit 30.11.2026 (Vorbereitung der Uebernahme) zwei Einstellungen: ob FOXhome die
Ladestand-Schaetzung (Baustein 1) und ob es Anzeige und Meldungen (Baustein 2) uebernimmt. Beide stehen auf aus; eingeschaltet
werden sie erst am Tag der Uebernahme, auf das Ja des Betreibers, im selben Zug mit dem Ausschalten der Automationen in HA.

Seit 03.12.2026 (docs/uebernahme_baustein6_vorbereitung_2026-12-03.md) eine dritte: ob FOXhome Verlauf, Prognose, Haus- und
Speicherzahlen und Zutritte uebernimmt (Baustein 6a-6d). Auch sie steht auf aus. FOXcore rechnet weiter; eingeschaltet zeigen
Katalog und Karte auf FOXhome, ausgeschaltet wieder auf FOXcore.

Seit 03.12.2026 (Teil 0 der Uebernahme von FOXcar, Entscheidung des Betreibers: ein Schalter fuer Zug A) steht statt der beiden
Schalter von Baustein 1 und 2 einer: "FOXcar uebernehmen". Fehlt er noch in den gespeicherten Einstellungen, zeigt der Dialog ihn
so, wie FOXhome ihn las (uebernahme.foxcar_uebernommen, bis Stufe 2d, Schritt 8: an, wenn einer der alten an war); gespeichert
werden nur die neuen.
Derselbe Schalter gilt seit Teil 1 (03.12.2026) auch fuer Baustein 4b und seit Teil 2 (03.12.2026) fuer 4a (Fahrtenbuch), seit Teil 3
(04.12.2026) fuer 3a (Laden steuern). Dazu seit Teil 3 eine Zahl: das Rueckfall-Ziel (Standard 80 %, 50 bis 100), das uebernommen
FOXevvcs Ziel als letzten Rueckfall des Ladeziels ersetzt (uebernahme.rueckfall_ziel).

Seit Teil 5 (04.12.2026, 3b Box stellen, Zug B) ein eigener Schalter "Box stellen uebernehmen" (Standard aus) und Adresse und Anmeldung
der lokalen Schnittstelle der Box (Elli), die der Betreiber selbst eintraegt. Das Passwort zeigt der Dialog nie (Passwortfeld ohne
Voreinstellung); bleibt es leer, gilt das gespeicherte. Die Anmeldung steht nie in einem Beleg, im Protokoll, an einem Sensor oder in
der Diagnose.

Seit Baustein 5 (05.12.2026, Uebernahme von FOXplugs, Plan docs/uebernahme_foxplugs_vorbereitung_2026-12-04.md) ein eigener Schalter
"Geraete uebernehmen (Baustein 5)" (Standard aus): eingeschaltet schaltet FOXhome die vier Dosen und schickt die Meldungen der Geraete
selbst (geraete_eigen.py). Auch er laedt FOXhome neu, wenn er sich aendert.

Seit S5 des Plans zum Abschalten von FOXcore (06.12.2026, docs/foxcore_abschalten_plan_2026-12-06.md, 1.4) die Speicher-Einstellung
(kern/speicher_eigenschaften.py): Mit dem Haken "Speicher einstellen" geht es nach dem ersten Schritt weiter zum Netzzaehler, zum Ladeziel
und zur Zahl der Speicher, dann je Speicher zu seinen Entitaeten (Ladestand Pflicht; Kapazitaet, Boden, Obergrenze und Nennleistung als
Entitaet oder Zahl, die Entitaet geht vor). Ohne den Haken bleibt die gespeicherte Speicher-Einstellung, wie sie ist (der Dialog ersetzt
alle Optionen, also traegt der erste Schritt sie mit). Eigene Module hat ein Speicher mit Sonne-Entitaet. Bis Stufe 2d, Schritt 6 stand
davor die Quelle ("foxcore", Vorgabe, oder "einstellung"; nur "einstellung" brauchte Netzzaehler und Speicher).

Seit Stufe 2d der Gliederung (09.12.2026, docs/gliederung_plan_2026-12-08.md) bietet der Dialog die vier Schalter der Uebernahme nicht
mehr an (seit Schritt 8, 10.12.2026, liest die Integration keinen mehr). Bis Stufe 3f (11.12.2026) schrieb er ihre gespeicherten
Schluessel unveraendert zurueck (fuer eine aeltere Fassung aus der Sicherung); seitdem nicht mehr, beim naechsten Speichern fallen sie
aus dem Eintrag. Es bleiben das Rueckfall-Ziel, Adresse und Anmeldung der Box und der Haken zur Speicher-Einstellung.

Seit Schritt 6 (09.12.2026) ist die Einstellung die einzige Quelle der Speicher: Der Schritt "speicher" fragt keine Quelle mehr, einen
gespeicherten Schluessel speicher_quelle traegt der Dialog unveraendert mit und legt keinen an. Leer (kein Netzzaehler, keine Speicher)
darf die Einstellung sein, dann rechnet FOXhome Haus und Speicher nicht; halb eingestellt nicht (Netzzaehler ohne Speicher oder Speicher
ohne Netzzaehler).

Seit Stufe 4d, zweitem Teil (11.12.2026, Eintragsversion 1.3, docs/gliederung_plan_2026-12-08.md), traegt die Einrichtung die Geraete:
Bei FOXhome steht "Geraet hinzufuegen" (der Dialog `GeraetDialog`, ein Untereintrag der Art "geraet"): Name, Klasse (die drei von
FOXdev), Steckdose und Leistungsmesser, geprueft im Kern (einrichtung.geraet_pruefen; ein Name oder eine Dose nur einmal). Aendern
geht mit HAs "Neu konfigurieren" am Geraet: Name, Klasse, Leistungsmesser und seit Stufe 4e, drittem Teil (16.12.2026), auch die
Dose. FOXdev lernt nach dem festen Schluessel des Geraets (in der Kennung des Untereintrags, einrichtung.geraet_schluessel), nicht nach
der Dose: Zieht ein Geraet um, bleiben Gelerntes, Programme, Verlauf und Entitaeten. Entfernen ist HAs eigenes Entfernen des
Untereintrags, HA nimmt das Geraet "FOXdev <Name>" und seine Entitaeten mit. Jede Aenderung laedt FOXhome neu (der Zuhoerer der
Einstellungen), und FOXdevs Liste folgt der Einrichtung. Solange der Eintrag nicht 1.3 ist (die Migration ging schief), bricht der
Dialog ab (nicht_bereit).

Seit Stufe 4d, fuenftem Teil, zweitem Abschnitt (11.12.2026), ist der Haupteintrag ein Dialog: HAs "Neu konfigurieren" am Eintrag
FOXhome aendert seine Daten (die Handys, den Pfad des Dashboards, was FOXhome im Haus genau einmal liest, und die Preise des Verlaufs;
alles frei), geprueft im Kern (einrichtung.haupt_pruefen, haupt_daten). Danach laedt FOXhome neu. Unter 1.2 steht der Haupteintrag nicht
im Eintrag, dann bricht der Dialog ab (nicht_bereit).

Seit dem dritten Abschnitt (11.12.2026, Eintragsversion 1.6) stehen Netzzaehler und Ladeziel der Speicher im Haupteintrag: "Neu
konfigurieren" zeigt ab 1.6 das Ladeziel (0 bis 100 %), und mit Speichern ist der Netzzaehler Pflicht (netz_fehlt). Der Optionsdialog
bietet ab 1.6 keinen Haken "Speicher einstellen" mehr; es bleibt das Rueckfall-Ziel. Bis 1.5 (etwa wenn die Migration wartet, weil
Optionen und Haupteintrag verschiedene Netzzaehler nennen) bleibt alles wie im zweiten Abschnitt.

Seit Stufe 4d, viertem Teil (11.12.2026; Weg 1: nur "Neu konfigurieren"), aendert HAs "Neu konfigurieren" am Auto Name,
Modell, die Quellen an Auto, Tracker und Handy und was FOXhome am Auto schaltet (alles Pflicht; einrichtung.auto_pruefen, auto_teil). Was
der Dialog nicht kennt (die Kennung der Meldung, die Helfer, Vorlagen und Merkzettel bis Stufe 5), bleibt. Danach laedt FOXhome neu (der
Zuhoerer der Einstellungen). "Auto hinzufuegen" zeigt HA fuer jede Art an; bis Stufe 6f brach der Schritt ab (schon_da, ohne Auto
anlegen_spaeter). Seit 6f (15.12.2026) legt er ein Auto an (einrichtung.auto_teil ohne gespeichertes Teil), hoechstens eins und nur mit
Wallbox (ohne sie laeuft FOXcar nicht); Pflicht sind seitdem nur Name, Modell und der Ladestand aus der App (einrichtung.AUTO_PFLICHT),
in beiden Schritten.

Seit Stufe 6g (15.12.2026) traegt die Einrichtung die Flaechen der Solarprognose: Bei FOXhome steht "Solarflaeche hinzufuegen" (der
Dialog `SonneDialog`, ein Untereintrag der Art "sonne" je Flaeche): Name, Leistung, Neigung, Ausrichtung und wahlweise das Fenster, in dem
Sonne auf die Flaeche faellt, geprueft im Kern (einrichtung.sonne_pruefen). Aendern geht mit HAs "Neu konfigurieren" an der Flaeche
(alles, die Kennung bleibt), entfernen mit HAs eigenem Entfernen. Jede Aenderung laedt FOXhome neu, dann rechnet die Prognose mit den
Flaechen (prognose_eigen.einstellung_aus_flaechen).
"""

from __future__ import annotations

import copy

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.selector import (BooleanSelector, EntitySelector, EntitySelectorConfig, NumberSelector, NumberSelectorConfig,
                                            NumberSelectorMode, SelectSelector, SelectSelectorConfig, SelectSelectorMode, TextSelector,
                                            TextSelectorConfig, TextSelectorType)

from . import migration
from .const import DOMAIN, ELLI_ADRESSE, ELLI_BENUTZER, ELLI_PASSWORT, RUECKFALL_ZIEL, RUECKFALL_ZIEL_GRENZEN
from .kern import einrichtung as E
from .kern import speicher_eigenschaften as SE
from .kern.geraete import KLASSEN
from .kern.ueberschuss import KLASSE as UEBERSCHUSS_KLASSE
from .uebernahme import rueckfall_ziel
from .verlauf_quellen import PREIS_ROLLEN

# Die Klassen des Dialogs "Geraet": die drei, die FOXdev plant, und seit 0.21.0 das Ueberschussgeraet (Waermepumpe, Heizung)
GERAETE_KLASSEN = [*KLASSEN, UEBERSCHUSS_KLASSE]

TEXTE = (ELLI_ADRESSE, ELLI_BENUTZER)  # Teil 5: Adresse und Benutzer der Box (Text, mit dem gespeicherten Stand voreingestellt)

# S5: die Speicher-Einstellung (Schluessel der Optionen in kern/speicher_eigenschaften.OPTIONEN)
SPEICHER_EINSTELLEN = "speicher_einstellen"   # der Haken im ersten Schritt (wird nicht gespeichert)
SPEICHER_ANZAHL = "speicher_anzahl"           # die Zahl der Speicher im Schritt "speicher" (wird nicht gespeichert)
# Je Speicher: die Felder nur als Entitaet, und die Felder als Entitaet oder Zahl (dann zwei Felder: <feld> und <feld>_zahl). Domaenen,
# Bereiche und Reihenfolge seit Stufe 4d, fuenftem Teil, aus kern/einrichtung (der Dialog "Speicher" prueft mit ihnen), hier dazu Schritt
# und Einheit des Zahlfelds
NUR_ENTITAET = dict(E.SPEICHER_NUR_ENTITAET)
ENTITAET_ODER_ZAHL = {
    # feld: (Domaenen der Entitaet, kleinste Zahl, groesste Zahl, Schritt, Einheit)
    feld: (*E.SPEICHER_ENTITAET_ODER_ZAHL[feld], schritt, einheit)
    for feld, schritt, einheit in (("kapazitaet", 0.01, "kWh"), ("boden", 1, "%"), ("obergrenze", 1, "%"), ("abgabe", 1, "W"))
}
REIHENFOLGE = E.SPEICHER_FELDER


def speicher_eintrag(eingabe) -> dict:
    """S5: ein Speicher aus der Eingabe eines Schritts "speicher_eintrag": je Feld die Entitaet, sonst (bei Kapazitaet, Boden, Obergrenze,
    Nennleistung) die Zahl; leere Felder fallen weg (dann gilt die Vorgabe des Kerns). Module traegt der Dialog nicht ein: Ein Speicher mit
    Sonne-Entitaet hat eigene (kern/speicher_eigenschaften.einstellung)."""
    eingabe = eingabe or {}
    eintrag: dict = {}
    for feld in REIHENFOLGE:
        entitaet = str(eingabe.get(feld) or "").strip()
        if entitaet:
            eintrag[feld] = entitaet
        elif feld in ENTITAET_ODER_ZAHL and eingabe.get(f"{feld}_zahl") not in (None, ""):
            eintrag[feld] = float(eingabe[f"{feld}_zahl"])
    return eintrag


def _vorschlag(wert) -> dict:
    """Ein Feld mit dem gespeicherten Stand vorschlagen (leer geraeumt faellt es weg, statt die Vorgabe zurueckzubringen)."""
    return {} if wert in (None, "") else {"description": {"suggested_value": wert}}


def speicher_schema(optionen, eingabe=None) -> dict:
    """S5: der Schritt "speicher" mit dem gespeicherten Stand (bis Stufe 2d, Schritt 6 zuerst die Quelle); nach einem Fehler mit der
    Eingabe (seit Stufe 3f; ein leerer Netzzaehler bleibt leer)."""
    o = optionen or {}
    liste = o.get(SE.OPT_SPEICHER) if isinstance(o.get(SE.OPT_SPEICHER), list) else []
    netz, ziel, anzahl = o.get(SE.OPT_NETZ), o.get(SE.OPT_LADEZIEL), min(len(liste), SE.MAX_SPEICHER)
    if eingabe is not None:
        netz, ziel, anzahl = eingabe.get(SE.OPT_NETZ), eingabe.get(SE.OPT_LADEZIEL), eingabe.get(SPEICHER_ANZAHL, anzahl)
    return {
        vol.Optional(SE.OPT_NETZ, **_vorschlag(netz)): EntitySelector(EntitySelectorConfig(domain="sensor")),
        vol.Required(SE.OPT_LADEZIEL, default=float(ziel) if isinstance(ziel, (int, float)) and not isinstance(ziel, bool)
                     else SE.VORGABE_LADEZIEL): NumberSelector(NumberSelectorConfig(
                         min=0, max=100, step=1, unit_of_measurement="%", mode=NumberSelectorMode.BOX)),
        vol.Required(SPEICHER_ANZAHL, default=anzahl): NumberSelector(NumberSelectorConfig(
            min=0, max=SE.MAX_SPEICHER, step=1, mode=NumberSelectorMode.BOX)),
    }


def speicher_netz_schema(optionen, eingabe=None) -> dict:
    """Stufe 4d, fuenfter Teil: der Schritt "speicher_netz" (ab 1.5) wie "speicher", ohne die Zahl der Speicher (die Speicher sind Teile)."""
    return {k: v for k, v in speicher_schema(optionen, eingabe).items() if k != SPEICHER_ANZAHL}


def speicher_eintrag_schema(alt) -> dict:
    """S5: der Schritt "speicher_eintrag" fuer einen Speicher, mit seinem gespeicherten Stand (Entitaet ins Entitaetsfeld, Zahl ins
    Zahlfeld)."""
    alt = alt if isinstance(alt, dict) else {}
    schema: dict = {}
    for feld in REIHENFOLGE:
        wert = alt.get(feld)
        zahl = wert if isinstance(wert, (int, float)) and not isinstance(wert, bool) else None
        entitaet = wert if isinstance(wert, str) else None
        if feld in NUR_ENTITAET:
            schluessel = (vol.Required(feld, **_vorschlag(entitaet)) if feld == "ladestand"
                          else vol.Optional(feld, **_vorschlag(entitaet)))
            schema[schluessel] = EntitySelector(EntitySelectorConfig(domain=list(NUR_ENTITAET[feld])))
            continue
        domaenen, kleinste, groesste, schritt, einheit = ENTITAET_ODER_ZAHL[feld]
        schema[vol.Optional(feld, **_vorschlag(entitaet))] = EntitySelector(EntitySelectorConfig(domain=list(domaenen)))
        schema[vol.Optional(f"{feld}_zahl", **_vorschlag(zahl))] = NumberSelector(NumberSelectorConfig(
            min=kleinste, max=groesste, step=schritt, unit_of_measurement=einheit, mode=NumberSelectorMode.BOX))
    return schema


# ------------------------------------------------------------------------------------------------------------------------------------
# Stufe 4d, fuenfter Teil, zweiter Abschnitt: der Haupteintrag als Dialog (HAs "Neu konfigurieren" am Eintrag)
# ------------------------------------------------------------------------------------------------------------------------------------
NICHT_HANDYS = frozenset({"notify", "send_message", "persistent_notification"})  # notify-Dienste, die kein Handy sind


def haupt_schema(handys, ladeziel: bool = False) -> vol.Schema:
    """Die Felder des Haupteintrags, alle frei: die Handys (Auswahl aus HAs notify-Diensten, ein anderer Name geht auch), der Pfad des
    Dashboards, je gelesene Rolle und je Preis des Verlaufs die Entitaet ihrer Domaene, seit 0.22.1 gleich unter der Netzleistung der
    Schalter fuer ihr Vorzeichen (E.NETZ_UMGEDREHT); mit ladeziel (ab Eintrag 1.6) zuletzt das Ladeziel der Speicher in %."""
    felder = {vol.Optional(E.HANDYS): SelectSelector(SelectSelectorConfig(options=list(handys), multiple=True, custom_value=True,
                                                                         mode=SelectSelectorMode.DROPDOWN)),
              vol.Optional(E.HAUPT_DASHBOARD): TextSelector(TextSelectorConfig())}
    for rolle, dom in {**E.HAUPT_GELESEN, **PREIS_ROLLEN}.items():
        felder[vol.Optional(rolle)] = EntitySelector(EntitySelectorConfig(domain=dom))
        if rolle == E.NETZ:
            felder[vol.Optional(E.NETZ_UMGEDREHT)] = BooleanSelector()
    if ladeziel:
        felder[vol.Optional(E.HAUPT_LADEZIEL)] = NumberSelector(NumberSelectorConfig(
            min=E.LADEZIEL_GRENZEN[0], max=E.LADEZIEL_GRENZEN[1], step=1, unit_of_measurement="%", mode=NumberSelectorMode.BOX))
    return vol.Schema(felder)


def _handys_zur_auswahl(hass, gespeichert) -> list:
    """Die Handys zur Auswahl: die gespeicherten (auch wenn HA ihren Dienst gerade nicht kennt), dann HAs notify-Dienste ohne die
    allgemeinen (NICHT_HANDYS), sortiert."""
    dienste = (hass.services.async_services_for_domain("notify") if hass is not None else None) or {}
    aus = [str(n) for n in (gespeichert or ())]
    return aus + sorted(n for n in dienste if n not in NICHT_HANDYS and n not in aus)


class FoxhomeConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    # Stufe 4c: 1.2, der Haushalt in den Daten und Untereintraegen (migration.py); Stufe 4d, zweiter Teil: 1.3, die Einrichtung traegt
    # die Geraete; dritter Teil: 1.4, der Zugang der Box steht im Teil Wallbox; fuenfter Teil: 1.5, die Speicher sind Teile. Eine alte
    # Fassung laedt eine hoehere Nebenversion weiter.
    MINOR_VERSION = migration.NEBENVERSION

    @classmethod
    @callback
    def async_get_supported_subentry_types(cls, config_entry):
        """Stufe 4d: die Teile, die der Betreiber in HA selbst anlegt und aendert (seit dem zweiten Teil die Geraete, seit dem dritten die
        Wallbox, seit dem fuenften die Speicher, seit dem vierten das Auto, nur zum Aendern; seit Stufe 6g die Flaechen der Prognose)."""
        return {E.GERAET: GeraetDialog, E.WALLBOX: WallboxDialog, E.SPEICHER: SpeicherDialog, E.AUTO: AutoDialog, E.SONNE: SonneDialog}

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is None:
            return self.async_show_form(step_id="user", data_schema=vol.Schema({}))
        return self.async_create_entry(title="FOXhome", data={})

    async def async_step_reconfigure(self, user_input=None):
        """Stufe 4d, fuenfter Teil, zweiter Abschnitt: den Haupteintrag aendern (alle Felder frei, ein leeres faellt weg; was der Dialog
        nicht kennt, bleibt). Aendert sich etwas, laedt FOXhome neu, einmal: das macht sein Zuhoerer der Einstellungen (wie bei den
        Teilen). HAs async_update_reload_and_abort nimmt der Dialog nicht: es laedt dazu selbst noch einmal und meldet ab HA 2026.12
        einen Fehler, wenn der Eintrag einen Zuhoerer hat. Unter 1.2 steht der Haupteintrag nicht im Eintrag: Abbruch nicht_bereit. Ab 1.6
        (dritter Abschnitt) dazu das Ladeziel der Speicher, und gibt es Speicher, braucht es den Netzzaehler; bis 1.5 stehen beide in den
        Optionen, der Dialog zaehlt dann keine Speicher."""
        entry = self._get_reconfigure_entry()
        if not migration.ist_1_2(entry):
            return self.async_abort(reason="nicht_bereit")
        netz_hier = migration.traegt_netz(entry)
        speicher = sum(u.subentry_type == E.SPEICHER for u in (entry.subentries or {}).values()) if netz_hier else 0
        fehler: dict = {}
        if user_input is not None:
            fehler = E.haupt_pruefen(user_input, PREIS_ROLLEN, speicher)
            if not fehler:
                self.hass.config_entries.async_update_entry(entry, data=E.haupt_daten(user_input, entry.data, tuple(PREIS_ROLLEN)))
                return self.async_abort(reason="reconfigure_successful")
        gespeichert = (entry.data or {}).get(E.HANDYS) or ()
        vorschlag = user_input if user_input is not None else dict(entry.data or {})  # HA nimmt davon nur die Felder des Schemas
        return self.async_show_form(step_id="reconfigure", data_schema=self.add_suggested_values_to_schema(
            haupt_schema(_handys_zur_auswahl(self.hass, gespeichert), netz_hier), vorschlag), errors=fehler)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return FoxhomeOptionsFlow()


class FoxhomeOptionsFlow(config_entries.OptionsFlow):
    """Rueckfall-Ziel, Zugang der Box (bis Eintrag 1.3) und Speicher (bis 1.5); aendert sich etwas, laedt FOXhome neu (die Schatten
    speichern vorher ihren Stand). Bis Stufe 2d auch die vier Schalter der Uebernahme, bis Stufe 3f trug er ihre gespeicherten Schluessel
    mit."""

    async def async_step_init(self, user_input=None):
        optionen = self.config_entry.options if self.config_entry is not None else None
        # Stufe 4d, dritter Teil: ab 1.4 steht der Zugang der Box im Teil Wallbox (Dialog "Wallbox"), hier nicht mehr
        mit_zugang = not migration.traegt_zugang(self.config_entry)
        if user_input is not None:
            daten = {}  # bis Stufe 3f zuerst die gespeicherten Schluessel der vier Schalter der Uebernahme
            # Teil 3: das Rueckfall-Ziel (fehlt es in der Eingabe, bleibt der gespeicherte Stand)
            daten[RUECKFALL_ZIEL] = rueckfall_ziel({RUECKFALL_ZIEL: user_input.get(RUECKFALL_ZIEL, rueckfall_ziel(optionen))})
            # Teil 5: Adresse und Benutzer der Box (fehlt eins in der Eingabe, bleibt der gespeicherte Stand); ein leeres Passwort laesst
            # das gespeicherte stehen
            for name in TEXTE if mit_zugang else ():
                daten[name] = str(user_input.get(name, (optionen or {}).get(name, "")) or "").strip()
            if mit_zugang:
                passwort = user_input.get(ELLI_PASSWORT)
                daten[ELLI_PASSWORT] = str(passwort) if passwort else str((optionen or {}).get(ELLI_PASSWORT) or "")
            # S5: die gespeicherte Speicher-Einstellung bleibt (der Dialog ersetzt alle Optionen); mit dem Haken geht es zu ihr weiter
            for name in SE.OPTIONEN:
                if name in (optionen or {}):
                    daten[name] = copy.deepcopy(optionen[name])
            if user_input.get(SPEICHER_EINSTELLEN) and not migration.traegt_netz(self.config_entry):
                self._daten = daten
                # Stufe 4d, fuenfter Teil: ab 1.5 nur Netzzaehler und Ladeziel (die Speicher sind Teile)
                if migration.traegt_speicher(self.config_entry):
                    return await self.async_step_speicher_netz()
                return await self.async_step_speicher()
            return self.async_create_entry(data=daten)
        schema = {vol.Required(RUECKFALL_ZIEL, default=rueckfall_ziel(optionen)): vol.All(
            vol.Coerce(int), vol.Range(min=RUECKFALL_ZIEL_GRENZEN[0], max=RUECKFALL_ZIEL_GRENZEN[1]))}
        # Teil 5: Adresse und Anmeldung der Box (bis Stufe 2d unter dem Schalter "Box stellen uebernehmen")
        for name in TEXTE if mit_zugang else ():
            schema[vol.Optional(name, default=str((optionen or {}).get(name) or ""))] = str
        if mit_zugang:
            schema[vol.Optional(ELLI_PASSWORT)] = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
        # S5: weiter zur Speicher-Einstellung (Netzzaehler, Ladeziel, Speicher); ab 1.6 stehen Netzzaehler und Ladeziel im Haupteintrag
        # (Neu konfigurieren, Stufe 4d, fuenfter Teil, dritter Abschnitt), hier bleibt das Rueckfall-Ziel
        if not migration.traegt_netz(self.config_entry):
            schema[vol.Optional(SPEICHER_EINSTELLEN, default=False)] = bool
        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema))

    async def async_step_speicher(self, user_input=None):
        """S5: Netzzaehler, Ladeziel und die Zahl der Speicher, leer (ohne Netzzaehler und ohne Speicher) oder vollstaendig. Bis Stufe 2d,
        Schritt 6 davor die Quelle (nur "einstellung" brauchte Netzzaehler und Speicher)."""
        daten = getattr(self, "_daten", None)
        if daten is None:
            return await self.async_step_init()
        fehler: dict = {}
        eingabe = None
        if user_input is not None:
            netz = str(user_input.get(SE.OPT_NETZ) or "").strip()
            anzahl = max(0, min(SE.MAX_SPEICHER, int(float(user_input.get(SPEICHER_ANZAHL) or 0))))
            if anzahl >= 1 and not netz:
                fehler[SE.OPT_NETZ] = "netz_fehlt"
            if netz and anzahl < 1:
                fehler[SPEICHER_ANZAHL] = "keine_speicher"
            if not fehler:
                self._alt_liste = list(daten.get(SE.OPT_SPEICHER) or []) if isinstance(daten.get(SE.OPT_SPEICHER), list) else []
                if netz:
                    daten[SE.OPT_NETZ] = netz
                else:
                    daten.pop(SE.OPT_NETZ, None)
                daten[SE.OPT_LADEZIEL] = float(user_input.get(SE.OPT_LADEZIEL, SE.VORGABE_LADEZIEL))
                self._anzahl, self._liste = anzahl, []
                if anzahl == 0:
                    daten[SE.OPT_SPEICHER] = []
                    return self.async_create_entry(data=daten)
                return await self.async_step_speicher_eintrag()
            # Seit Stufe 3f steht nach einem Fehler die Eingabe wieder im Formular; bis dahin kam der gespeicherte Stand zurueck und die
            # Eingabe war weg (HAs Oberflaeche legt das Formular je Schritt neu an; die HA-Probe werkzeuge/speicher_dialog_ha.py sah es)
            eingabe = {SE.OPT_NETZ: netz, SE.OPT_LADEZIEL: float(user_input.get(SE.OPT_LADEZIEL, SE.VORGABE_LADEZIEL)),
                       SPEICHER_ANZAHL: anzahl}
        return self.async_show_form(step_id="speicher", data_schema=vol.Schema(speicher_schema(daten, eingabe)), errors=fehler)

    async def async_step_speicher_netz(self, user_input=None):
        """Stufe 4d, fuenfter Teil: ab 1.5 Netzzaehler und Ladeziel; die Speicher sind Teile (Dialog "Speicher"). Wie bis 1.4 leer oder
        vollstaendig: mit Speichern braucht es den Netzzaehler, ohne Speicher bleibt er leer."""
        daten = getattr(self, "_daten", None)
        if daten is None:
            return await self.async_step_init()
        anzahl = sum(u.subentry_type == E.SPEICHER for u in (self.config_entry.subentries or {}).values())
        fehler: dict = {}
        eingabe = None
        if user_input is not None:
            netz = str(user_input.get(SE.OPT_NETZ) or "").strip()
            ziel = float(user_input.get(SE.OPT_LADEZIEL, SE.VORGABE_LADEZIEL))
            if anzahl and not netz:
                fehler[SE.OPT_NETZ] = "netz_fehlt"
            if netz and not anzahl:
                fehler[SE.OPT_NETZ] = "speicher_fehlen"
            if not fehler:
                if netz:
                    daten[SE.OPT_NETZ] = netz
                else:
                    daten.pop(SE.OPT_NETZ, None)
                daten[SE.OPT_LADEZIEL] = ziel
                daten.pop(SE.OPT_SPEICHER, None)  # ab 1.5 stehen die Speicher nie in den Optionen
                return self.async_create_entry(data=daten)
            eingabe = {SE.OPT_NETZ: netz, SE.OPT_LADEZIEL: ziel}
        return self.async_show_form(step_id="speicher_netz", data_schema=vol.Schema(speicher_netz_schema(daten, eingabe)), errors=fehler,
                                    description_placeholders={"speicher": str(anzahl)})

    async def async_step_speicher_eintrag(self, user_input=None):
        """S5: je Speicher seine Entitaeten (und Zahlen); nach dem letzten wird gespeichert."""
        daten = getattr(self, "_daten", None)
        if daten is None or not getattr(self, "_anzahl", 0):
            return await self.async_step_init()
        if user_input is not None:
            self._liste.append(speicher_eintrag(user_input))
            if len(self._liste) >= self._anzahl:
                daten[SE.OPT_SPEICHER] = list(self._liste)
                return self.async_create_entry(data=daten)
            return await self.async_step_speicher_eintrag()
        i = len(self._liste)
        alt = self._alt_liste[i] if i < len(self._alt_liste) else {}
        return self.async_show_form(step_id="speicher_eintrag", data_schema=vol.Schema(speicher_eintrag_schema(alt)),
                                    description_placeholders={"nummer": str(i + 1), "anzahl": str(self._anzahl)})


# ------------------------------------------------------------------------------------------------------------------------------------
# Stufe 4d, zweiter Teil: der Dialog "Geraet" (ein Untereintrag je Haushaltsgeraet, "FOXdev <Name>")
# ------------------------------------------------------------------------------------------------------------------------------------
def geraet_schema() -> vol.Schema:
    """Die Felder des Dialogs "Geraet": Name, Klasse, Steckdose, Leistungsmesser (seit 4e, drittem Teil, auch beim Aendern die Dose).
    Seit 0.21.0 ist der Leistungsmesser im Formular frei: Pflicht bleibt er fuer die drei Klassen, die FOXdev plant (geraet_pruefen)."""
    return vol.Schema({
        vol.Required(E.GERAET_NAME): TextSelector(TextSelectorConfig()),
        vol.Required(E.GERAET_KLASSE): SelectSelector(SelectSelectorConfig(options=list(GERAETE_KLASSEN),
                                                                           translation_key=E.GERAET_KLASSE,
                                                                           mode=SelectSelectorMode.DROPDOWN)),
        vol.Required(E.GERAET_DOSE): EntitySelector(EntitySelectorConfig(domain="switch")),
        vol.Optional(E.GERAET_LEISTUNG): EntitySelector(EntitySelectorConfig(domain="sensor")),
    })


def _geraete(entry, ausser=None) -> list:
    """Die Geraete der Einrichtung als Teile, ohne den Untereintrag `ausser`."""
    return [E.Teil(u.subentry_type, str(u.unique_id or ""), str(u.title or ""), dict(u.data))
            for sid, u in (entry.subentries or {}).items() if u.subentry_type == E.GERAET and sid != ausser]


class GeraetDialog(config_entries.ConfigSubentryFlow):
    """Ein Haushaltsgeraet anlegen (user) oder aendern (reconfigure); entfernen ist HAs eigenes (Kopf der Datei)."""

    async def async_step_user(self, user_input=None):
        entry = self._get_entry()
        if not migration.traegt_geraete(entry):
            return self.async_abort(reason="nicht_bereit")
        fehler: dict = {}
        if user_input is not None:
            fehler = E.geraet_pruefen(user_input, _geraete(entry), GERAETE_KLASSEN)
            if not fehler:
                # Stufe 4e: der Schluessel ist die Dose, ausser ein anderes Geraet traegt sie schon als seinen (es zog von ihr weg)
                t = E.geraet_teil(user_input, _geraete(entry))
                return self.async_create_entry(title=t.titel, data=dict(t.daten), unique_id=t.kennung)
        return self.async_show_form(step_id="user", data_schema=self.add_suggested_values_to_schema(geraet_schema(), user_input or {}),
                                    errors=fehler)

    async def async_step_reconfigure(self, user_input=None):
        entry, u = self._get_entry(), self._get_reconfigure_subentry()
        if not migration.traegt_geraete(entry):
            return self.async_abort(reason="nicht_bereit")
        fehler: dict = {}
        if user_input is not None:
            fehler = E.geraet_pruefen(user_input, _geraete(entry, ausser=u.subentry_id), GERAETE_KLASSEN)
            if not fehler:
                # Stufe 4e: nur Titel und Daten; die Kennung des Untereintrags (und mit ihr der Schluessel, nach dem FOXdev lernt)
                # bleibt, auch mit einer anderen Dose. Seit 0.21.0 faellt ein geleerter Leistungsmesser (Ueberschussgeraet) heraus.
                t = E.geraet_teil(user_input)
                daten = {**dict(u.data), **dict(t.daten)}
                if E.GERAET_LEISTUNG not in t.daten:
                    daten.pop(E.GERAET_LEISTUNG, None)
                return self.async_update_and_abort(entry, u, title=t.titel, data=daten)
        vorschlag = user_input if user_input is not None else {E.GERAET_NAME: u.title, E.GERAET_KLASSE: u.data.get(E.GERAET_KLASSE),
                                                               E.GERAET_DOSE: u.data.get(E.GERAET_DOSE),
                                                               E.GERAET_LEISTUNG: u.data.get(E.GERAET_LEISTUNG)}
        return self.async_show_form(step_id="reconfigure", data_schema=self.add_suggested_values_to_schema(geraet_schema(), vorschlag),
                                    errors=fehler)


# ------------------------------------------------------------------------------------------------------------------------------------
# Stufe 4d, dritter Teil: der Dialog "Wallbox" (hoechstens eine, das Geraet "FOXcar Box"); ihr Zugang steht im Teil
# ------------------------------------------------------------------------------------------------------------------------------------
GESPEICHERT, NICHT_GESPEICHERT = "••••••", "–"  # der Platzhalter {passwort} beim Aendern: ob eins gespeichert ist (nie das Passwort)


def wallbox_schema() -> vol.Schema:
    """Die Felder des Dialogs "Wallbox": die Kennung der Box in der OCPP-Integration, je Rolle die Entitaet (Pflicht nur, was FOXhome zum
    Stellen braucht), der Zugang der eigenen Schnittstelle der Box (das Passwort verdeckt)."""
    felder = {vol.Required(E.BOX_GERAET): TextSelector(TextSelectorConfig())}
    for rolle, dom in E.BOX_ROLLEN:
        felder[(vol.Required if rolle in E.BOX_PFLICHT else vol.Optional)(rolle)] = EntitySelector(EntitySelectorConfig(domain=dom))
    felder[vol.Optional(E.BOX_ADRESSE)] = TextSelector(TextSelectorConfig())
    felder[vol.Optional(E.BOX_BENUTZER)] = TextSelector(TextSelectorConfig())
    felder[vol.Optional(E.BOX_PASSWORT)] = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
    return vol.Schema(felder)


def _wallbox_vorschlag(daten) -> dict:
    """Was das Formular vorschlaegt: das Gespeicherte bzw. Eingegebene ohne die Art und nie das Passwort."""
    return {k: v for k, v in dict(daten or {}).items() if k not in (E.BOX_PASSWORT, E.BOX_ART)}


class WallboxDialog(config_entries.ConfigSubentryFlow):
    """Die Wallbox anlegen (user; es gibt hoechstens eine) oder aendern (reconfigure); entfernen ist HAs eigenes Entfernen des
    Untereintrags (HA nimmt das Geraet "FOXcar Box" und seine Entitaeten mit). Ein leeres Passwort laesst das gespeicherte stehen, eine
    leere Adresse nimmt den Zugang weg (kern/einrichtung.wallbox_teil)."""

    async def async_step_user(self, user_input=None):
        entry = self._get_entry()
        if not migration.traegt_zugang(entry):
            return self.async_abort(reason="nicht_bereit")
        if any(u.subentry_type == E.WALLBOX for u in (entry.subentries or {}).values()):
            return self.async_abort(reason="schon_da")
        fehler: dict = {}
        if user_input is not None:
            fehler = E.wallbox_pruefen(user_input)
            if not fehler:
                t = E.wallbox_teil(user_input)
                return self.async_create_entry(title=t.titel, data=dict(t.daten), unique_id=t.kennung)
        return self.async_show_form(step_id="user", data_schema=self.add_suggested_values_to_schema(
            wallbox_schema(), _wallbox_vorschlag(user_input or {})), errors=fehler)

    async def async_step_reconfigure(self, user_input=None):
        entry, u = self._get_entry(), self._get_reconfigure_subentry()
        if not migration.traegt_zugang(entry):
            return self.async_abort(reason="nicht_bereit")
        alt = E.Teil(u.subentry_type, str(u.unique_id or ""), str(u.title or ""), dict(u.data))
        fehler: dict = {}
        if user_input is not None:
            fehler = E.wallbox_pruefen(user_input, alt)
            if not fehler:
                t = E.wallbox_teil(user_input, alt)
                return self.async_update_and_abort(entry, u, title=t.titel, data=dict(t.daten))
        passwort = GESPEICHERT if str(alt.daten.get(E.BOX_PASSWORT) or "").strip() else NICHT_GESPEICHERT
        return self.async_show_form(step_id="reconfigure", data_schema=self.add_suggested_values_to_schema(
            wallbox_schema(), _wallbox_vorschlag(user_input if user_input is not None else alt.daten)), errors=fehler,
            description_placeholders={"passwort": passwort})


# ------------------------------------------------------------------------------------------------------------------------------------
# Stufe 4d, vierter Teil: das Auto als Dialog, nur "Neu konfigurieren" (Weg 1 des Betreibers, 11.12.2026); anlegen seit Stufe 6f
# ------------------------------------------------------------------------------------------------------------------------------------
def auto_schema() -> vol.Schema:
    """Die Felder des Dialogs "Auto": Name und Modell als Text, dann je Quelle und je Ziel die Entitaet ihrer Domaene (in der Reihenfolge
    von einrichtung.AUTO_FELDER). Pflicht seit Stufe 6f nur einrichtung.AUTO_PFLICHT (bis dahin alle), der Rest frei."""
    felder = {vol.Required(rolle): TextSelector(TextSelectorConfig()) for rolle in E.AUTO_TEXTE}
    for rolle, dom in E.AUTO_DIALOG:
        felder[(vol.Required if rolle in E.AUTO_PFLICHT else vol.Optional)(rolle)] = EntitySelector(EntitySelectorConfig(domain=dom))
    return vol.Schema(felder)


class AutoDialog(config_entries.ConfigSubentryFlow):
    """Das Auto anlegen (user, seit Stufe 6f) oder aendern (reconfigure): Name, Modell, Quellen und Ziele; beim Aendern bleibt, was der
    Dialog nicht kennt (kern/einrichtung.auto_teil). Hoechstens ein Auto (schon_da), und nur mit Wallbox (wallbox_fehlt): ohne sie laeuft
    FOXcar nicht (__init__.py). Bis 6f brach das Anlegen ab (anlegen_spaeter). Entfernen ist HAs eigenes Entfernen des Untereintrags (HA
    nimmt das Geraet FOXcar und seine Entitaeten mit)."""

    async def async_step_user(self, user_input=None):
        entry = self._get_entry()
        if not migration.ist_1_2(entry):
            return self.async_abort(reason="nicht_bereit")
        arten = [u.subentry_type for u in (entry.subentries or {}).values()]
        if E.AUTO in arten:
            return self.async_abort(reason="schon_da")
        if E.WALLBOX not in arten:
            return self.async_abort(reason="wallbox_fehlt")
        fehler: dict = {}
        if user_input is not None:
            fehler = E.auto_pruefen(user_input)
            if not fehler:
                t = E.auto_teil(user_input)
                return self.async_create_entry(title=t.titel, data=dict(t.daten), unique_id=t.kennung)
        return self.async_show_form(step_id="user", data_schema=self.add_suggested_values_to_schema(auto_schema(), user_input or {}),
                                    errors=fehler)

    async def async_step_reconfigure(self, user_input=None):
        entry, u = self._get_entry(), self._get_reconfigure_subentry()
        if not migration.ist_1_2(entry):
            return self.async_abort(reason="nicht_bereit")
        alt = E.Teil(u.subentry_type, str(u.unique_id or ""), str(u.title or ""), dict(u.data))
        fehler: dict = {}
        if user_input is not None:
            fehler = E.auto_pruefen(user_input)
            if not fehler:
                return self.async_update_and_abort(entry, u, data=dict(E.auto_teil(user_input, alt).daten))
        vorschlag = user_input if user_input is not None else {k: v for k, v in alt.daten.items() if k in E.AUTO_FELDER}
        return self.async_show_form(step_id="reconfigure", data_schema=self.add_suggested_values_to_schema(auto_schema(), vorschlag),
                                    errors=fehler)


# ------------------------------------------------------------------------------------------------------------------------------------
# Stufe 4d, fuenfter Teil: der Dialog "Speicher" (ein Untereintrag je Speicher, ohne eigenes Geraet; die Felder der Speicher-Einstellung)
# ------------------------------------------------------------------------------------------------------------------------------------
def speicher_teil_schema(neu: bool) -> vol.Schema:
    """Die Felder des Dialogs "Speicher": der Name, beim Anlegen der Ladestand (danach steht er fest: er ist die Kennung), dann die Felder
    der Speicher-Einstellung wie im Optionsdialog bis 1.4 (Entitaet oder Zahl in zwei Feldern), ohne Vorschlag."""
    felder = {vol.Required(E.SPEICHER_NAME): TextSelector(TextSelectorConfig())}
    for schluessel, auswahl in speicher_eintrag_schema({}).items():
        if neu or str(schluessel) != E.SPEICHER_LADESTAND:
            felder[schluessel] = auswahl
    return vol.Schema(felder)


def _speicher_vorschlag(titel, daten) -> dict:
    """Was das Formular beim Aendern vorschlaegt: der Titel als Name, je Feld die Entitaet ins Entitaetsfeld, die Zahl ins Zahlfeld (der
    Ladestand steht nicht im Formular)."""
    aus = {E.SPEICHER_NAME: titel}
    for feld in E.SPEICHER_FELDER[1:]:
        wert = (daten or {}).get(feld)
        if isinstance(wert, str) and wert:
            aus[feld] = wert
        elif feld in E.SPEICHER_ENTITAET_ODER_ZAHL and isinstance(wert, (int, float)) and not isinstance(wert, bool):
            aus[feld + E.SPEICHER_ZAHL] = wert
    return aus


def _speicher(entry, ausser=None) -> list:
    """Die Speicher der Einrichtung als Teile, ohne den Untereintrag `ausser`."""
    return [E.Teil(u.subentry_type, str(u.unique_id or ""), str(u.title or ""), dict(u.data))
            for sid, u in (entry.subentries or {}).items() if u.subentry_type == E.SPEICHER and sid != ausser]


class SpeicherDialog(config_entries.ConfigSubentryFlow):
    """Einen Speicher anlegen (user; hoechstens SE.MAX_SPEICHER, so viele rechnet die Einstellung) oder aendern (reconfigure; der Ladestand
    steht fest); entfernen ist HAs eigenes Entfernen des Untereintrags. Jede Aenderung laedt FOXhome neu (die Einstellung liest die
    Untereintraege, migration.speicher_optionen)."""

    async def async_step_user(self, user_input=None):
        entry = self._get_entry()
        if not migration.traegt_speicher(entry):
            return self.async_abort(reason="nicht_bereit")
        if len(_speicher(entry)) >= SE.MAX_SPEICHER:
            return self.async_abort(reason="zu_viele", description_placeholders={"hoechstens": str(SE.MAX_SPEICHER)})
        fehler: dict = {}
        if user_input is not None:
            fehler = E.speicher_pruefen(user_input, _speicher(entry))
            if not fehler:
                t = E.speicher_teil(user_input)
                return self.async_create_entry(title=t.titel, data=dict(t.daten), unique_id=t.kennung)
        return self.async_show_form(step_id="user", data_schema=self.add_suggested_values_to_schema(speicher_teil_schema(True),
                                                                                                 user_input or {}),
                                    errors=fehler, description_placeholders={"hoechstens": str(SE.MAX_SPEICHER)})

    async def async_step_reconfigure(self, user_input=None):
        entry, u = self._get_entry(), self._get_reconfigure_subentry()
        if not migration.traegt_speicher(entry):
            return self.async_abort(reason="nicht_bereit")
        alt = E.Teil(u.subentry_type, str(u.unique_id or ""), str(u.title or ""), dict(u.data))
        ladestand = alt.daten.get(E.SPEICHER_LADESTAND)
        fehler: dict = {}
        if user_input is not None:
            eingabe = {**user_input, E.SPEICHER_LADESTAND: ladestand}
            fehler = E.speicher_pruefen(eingabe, _speicher(entry, ausser=u.subentry_id))
            if E.SPEICHER_LADESTAND in fehler:  # der Ladestand steht nicht im Formular: sein Fehler gilt dem ganzen
                fehler["base"] = fehler.pop(E.SPEICHER_LADESTAND)
            if not fehler:
                t = E.speicher_teil(eingabe, alt)
                return self.async_update_and_abort(entry, u, title=t.titel, data=dict(t.daten))
        vorschlag = user_input if user_input is not None else _speicher_vorschlag(u.title, u.data)
        return self.async_show_form(step_id="reconfigure", data_schema=self.add_suggested_values_to_schema(speicher_teil_schema(False),
                                                                                                        vorschlag),
                                    errors=fehler, description_placeholders={"ladestand": str(ladestand)})


# ------------------------------------------------------------------------------------------------------------------------------------
# Stufe 6g: der Dialog "Sonne" (eine Flaeche der Solarprognose je Untereintrag, beliebig viele, ohne eigenes Geraet)
# ------------------------------------------------------------------------------------------------------------------------------------
# je Feld Schritt und Einheit des Zahlfelds (die Bereiche im Kern, einrichtung.SONNE_GRENZEN)
SONNE_ZAHLFELD = {E.SONNE_KWP: (0.01, "kWp"), E.SONNE_NEIGUNG: (1, "°"), E.SONNE_AUSRICHTUNG: (1, "°"), E.SONNE_AB: (0.5, "h"),
                  E.SONNE_BIS: (0.5, "h")}


def sonne_schema() -> vol.Schema:
    """Die Felder des Dialogs "Sonne": der Name, dann Leistung, Neigung und Ausrichtung (Pflicht) und das Fenster (frei), je eine Zahl in
    ihrem Bereich."""
    felder = {vol.Required(E.SONNE_NAME): TextSelector(TextSelectorConfig())}
    for feld in E.SONNE_FELDER:
        kleinste, groesste = E.SONNE_GRENZEN[feld]
        schritt, einheit = SONNE_ZAHLFELD[feld]
        felder[(vol.Required if feld in E.SONNE_PFLICHT else vol.Optional)(feld)] = NumberSelector(NumberSelectorConfig(
            min=kleinste, max=groesste, step=schritt, unit_of_measurement=einheit, mode=NumberSelectorMode.BOX))
    return vol.Schema(felder)


def _sonne(entry, ausser=None) -> list:
    """Die Flaechen der Einrichtung als Teile, ohne den Untereintrag `ausser`."""
    return [E.Teil(u.subentry_type, str(u.unique_id or ""), str(u.title or ""), dict(u.data))
            for sid, u in (entry.subentries or {}).items() if u.subentry_type == E.SONNE and sid != ausser]


def _sonne_vorschlag(titel, daten) -> dict:
    """Was das Formular beim Aendern vorschlaegt: der Titel als Name und jedes gespeicherte Feld."""
    return {E.SONNE_NAME: titel, **{feld: (daten or {})[feld] for feld in E.SONNE_FELDER if (daten or {}).get(feld) is not None}}


class SonneDialog(config_entries.ConfigSubentryFlow):
    """Eine Flaeche der Solarprognose anlegen (user) oder aendern (reconfigure; die Kennung bleibt); entfernen ist HAs eigenes Entfernen
    des Untereintrags. Jede Aenderung laedt FOXhome neu (der Zuhoerer der Einstellungen); danach rechnet die Prognose mit den Flaechen."""

    async def async_step_user(self, user_input=None):
        entry = self._get_entry()
        if not migration.ist_1_2(entry):
            return self.async_abort(reason="nicht_bereit")
        fehler: dict = {}
        if user_input is not None:
            fehler = E.sonne_pruefen(user_input, _sonne(entry))
            if not fehler:
                t = E.sonne_teil(user_input, _sonne(entry))
                return self.async_create_entry(title=t.titel, data=dict(t.daten), unique_id=t.kennung)
        return self.async_show_form(step_id="user", data_schema=self.add_suggested_values_to_schema(sonne_schema(), user_input or {}),
                                    errors=fehler)

    async def async_step_reconfigure(self, user_input=None):
        entry, u = self._get_entry(), self._get_reconfigure_subentry()
        if not migration.ist_1_2(entry):
            return self.async_abort(reason="nicht_bereit")
        alt = E.Teil(u.subentry_type, str(u.unique_id or ""), str(u.title or ""), dict(u.data))
        fehler: dict = {}
        if user_input is not None:
            fehler = E.sonne_pruefen(user_input, _sonne(entry, ausser=u.subentry_id))
            if not fehler:
                t = E.sonne_teil(user_input, alt=alt)
                return self.async_update_and_abort(entry, u, title=t.titel, data=dict(t.daten))
        vorschlag = user_input if user_input is not None else _sonne_vorschlag(u.title, u.data)
        return self.async_show_form(step_id="reconfigure", data_schema=self.add_suggested_values_to_schema(sonne_schema(), vorschlag),
                                    errors=fehler)
