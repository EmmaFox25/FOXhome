"""Eine kleine Attrappe von Home Assistant: genau die Namen, die FOXhome in Stufe 1 benutzt, und nichts darueber hinaus.

Sie ersetzt keine Pruefung auf der Anlage (`ha core check` beim Einspielen). Sie erlaubt, den Weg vom Lesen bis zur Datei
ohne Home Assistant zu fahren. Fehlt hier ein Name, den der Code braucht, scheitert der Import sichtbar.
"""

from __future__ import annotations

import os
import sys
import types
from datetime import datetime, timezone


class Kontext:
    def __init__(self, id=None):
        self.id = id
        self.user_id = None
        self.parent_id = None


_KONTEXT_NR = [0]


class Context:
    """Wie HAs Context (seit Teil 3, 04.12.2026: FOXhome ruft das Laden mit eigenem Kontext): ohne Angabe eine neue Kennung."""

    def __init__(self, user_id=None, parent_id=None, id=None):
        if id is None:
            _KONTEXT_NR[0] += 1
            id = f"kontext{_KONTEXT_NR[0]}"
        self.id = id
        self.user_id = user_id
        self.parent_id = parent_id


class Zustand:
    """Ein Zustand wie in HA. `geaendert`/`gemeldet` in Sekunden; ohne Angabe 0 (1970), wie ein lange stehender Wert."""

    def __init__(self, state, attributes=None, geaendert=None, gemeldet=None, kontext=None):
        self.state = state
        self.attributes = dict(attributes or {})
        g = 0.0 if geaendert is None else float(geaendert)
        self.last_changed = datetime.fromtimestamp(g, tz=timezone.utc)
        self.last_updated = self.last_changed
        self.last_reported = datetime.fromtimestamp(max(g, float(gemeldet if gemeldet is not None else g)), tz=timezone.utc)
        self.context = Kontext(kontext)


class Ereignis:
    """Ein Ereignis wie in HA (state_changed, automation_triggered): Daten, Zeit, Kontext."""

    def __init__(self, data, zeit, kontext=None):
        self.data = data
        self.time_fired = datetime.fromtimestamp(float(zeit), tz=timezone.utc)
        self.context = Kontext(kontext)


class _Zustaende:
    def __init__(self):
        self.werte = {}

    def get(self, entity_id):
        # seit Stufe 6f wie HA (StateMachine.get): erst wie gegeben, dann klein geschrieben; ohne Kennung (None) wirft es dort
        # (AttributeError), hier auch: ein Leser, der eine leere Rolle nachschlaegt, stuerzt in der Pruefung wie in HA
        return self.werte.get(entity_id) or self.werte.get(entity_id.lower())


class _Konfig:
    def __init__(self, ordner):
        self.ordner = ordner

    def path(self, *teile):
        return os.path.join(self.ordner, *teile)


# Ein Eintrag mit den vier alten Schaltern der Uebernahme aus, wie ihn eine Fassung vor Stufe 3f hinterlassen kann. Die Integration liest
# sie seit Stufe 2d, Schritt 8 (10.12.2026) nicht mehr, der Dialog traegt sie seit 3f nicht mehr mit; die Pruefungen zeigen damit, dass
# ein gespeichertes false nichts abschaltet. Bis Stufe 3f hiess er VOR_2D (bis Stufe 2d: ein Eintrag, wie er vor 2d ohne Angabe war).
ALTE_SCHALTER = {"uebernahme_foxcar": False, "uebernahme_quellen": False, "uebernahme_box": False, "uebernahme_geraete": False}
# Seit Stufe 2d, Schritt 8 (10.12.2026) gibt es FOXhomes Box mit der Ladestation in HA (box_eigen.ladestation_da: der Ladeschalter der
# ocpp-Integration im Entitaetsregister), gleich, was unter "Box stellen uebernehmen" steht; bis dahin genuegten die alten Schalter fuer eine
# Einrichtung ohne Box. Pruefungen, die nicht von der Box handeln, richten FOXhome seitdem ohne Ladestation ein (ein Haushalt ohne
# Wallbox): hass.register_fehlt = set(OHNE_LADESTATION).
OHNE_LADESTATION = frozenset({"switch.probe_charger_charge_control"})


class Untereintrag:
    """Seit Stufe 4c der Gliederung (11.12.2026): wie HAs ConfigSubentry (Daten, Art, Titel, unique_id; die ID vergibt HA)."""

    _zaehler = 0

    def __init__(self, *, data, subentry_type, title, unique_id, subentry_id=None):
        Untereintrag._zaehler += 1
        self.data, self.subentry_type, self.title, self.unique_id = data, subentry_type, title, unique_id
        self.subentry_id = subentry_id or f"UNTER{Untereintrag._zaehler:021d}"


class Eintrag:
    def __init__(self, entry_id="eintrag1", options=None, disabled_by=None, source="user"):
        self.entry_id = entry_id
        self.disabled_by = disabled_by  # wie HAs ConfigEntry: None oder wer ihn deaktiviert hat (etwa "user")
        self.source = source  # wie HAs ConfigEntry: "ignore" ist ein ignorierter Fund (laedt nie)
        self.runtime_data = None
        self.beim_entladen = []
        self.options = dict(options or {})
        self.bei_aenderung = []
        self.hintergrund = []  # Namen der Hintergrundaufgaben (async_create_background_task)

    def async_on_unload(self, funktion):
        self.beim_entladen.append(funktion)

    def add_update_listener(self, funktion):
        self.bei_aenderung.append(funktion)
        return lambda: self.bei_aenderung.remove(funktion) if funktion in self.bei_aenderung else None

    def async_create_background_task(self, hass, ziel, name, eager_start=True):
        """Wie HAs ConfigEntry (endet mit dem Entladen); hier nur vermerkt (die Zugangsprobe der Box, box_zugang.py: die Pruefung
        ruft sie selbst mit einem Warten ohne Zeit auf). Die Koroutine wird geschlossen, ohne zu laufen."""
        self.hintergrund.append(name)
        ziel.close()


class _Dienste:
    """Zeichnet jeden Dienstaufruf auf. FOXhome darf in Stufe 1 keinen einzigen machen (Regel V13)."""

    def __init__(self):
        self.aufrufe = []
        # Seit Teil 0 der Uebernahme von FOXcar (03.12.2026) fragt der Ausfuehrer vor einer Meldung, ob es den Dienst gibt (wie HA:
        # nur angemeldete). Angemeldet sind hier die Meldedienste der Handys (notify.mobile_app_*, wie auf der Anlage) und was
        # angemeldet wird; eine Pruefung kann einen wegnehmen (abgemeldet). Seit Teil 1 (4b) auch persistent_notification (in HA
        # immer geladen).
        self.angemeldet = set()
        self.abgemeldet = set()
        self.handys = []  # seit Stufe 4d, fuenftem Teil, zweitem Abschnitt: die notify-Dienste, die async_services_for_domain nennt

    def has_service(self, domain, service):
        schluessel = (domain, service)
        if schluessel in self.abgemeldet:
            return False
        return (schluessel in self.angemeldet or (domain == "notify" and str(service).startswith("mobile_app_"))
                or domain == "persistent_notification")

    def async_services_for_domain(self, domain):
        """Seit Stufe 4d, fuenftem Teil, zweitem Abschnitt (11.12.2026): wie HA die Dienste einer Domaene (Name -> Dienst); hier die
        angemeldeten und fuer notify die in self.handys (der Haupteintrag-Dialog bietet sie zur Auswahl an), ohne die abgemeldeten."""
        namen = {s for d, s in self.angemeldet if d == domain} | (set(self.handys) if domain == "notify" else set())
        return {n: object() for n in sorted(namen) if (domain, n) not in self.abgemeldet}

    async def async_call(self, *argumente, **schluessel):
        self.aufrufe.append((argumente, schluessel))

    def call(self, *argumente, **schluessel):
        self.aufrufe.append((argumente, schluessel))

    def async_register(self, *argumente, **schluessel):
        self.aufrufe.append((("register",) + argumente, schluessel))
        self.angemeldet.add(tuple(argumente[:2]))
        self.abgemeldet.discard(tuple(argumente[:2]))

    def async_remove(self, *argumente, **schluessel):
        self.aufrufe.append((("remove",) + argumente, schluessel))
        self.angemeldet.discard(tuple(argumente[:2]))
        self.abgemeldet.add(tuple(argumente[:2]))

    def echte_aufrufe(self):
        """Die Aufrufe ohne An- und Abmelden von Diensten. Seit Stufe 2d, Schritt 8 der Gliederung (10.12.2026) sind die Geraete immer
        FOXhomes und melden beim Einrichten ihre acht Dienste an; Regel V13 meint Aufrufe, keine Anmeldungen."""
        return [a for a in self.aufrufe if not (a[0] and a[0][0] in ("register", "remove"))]


class _Bus:
    def __init__(self):
        self.hoerer = []
        self.gefeuert = []  # was FOXhome selbst feuern wollte (async_fire/fire) - darf leer bleiben (Regel V13)

    def async_listen(self, art, funktion):
        eintrag = (art, funktion)
        self.hoerer.append(eintrag)
        return lambda: self.hoerer.remove(eintrag)

    def feuern(self, art, ereignis):
        """Die Pruefung feuert (wie HA fuer andere Integrationen); FOXhome hoert zu."""
        for a, funktion in list(self.hoerer):
            if a == art:
                funktion(ereignis)

    def async_fire(self, art, daten=None, *argumente, **schluessel):
        self.gefeuert.append((art, daten))

    def fire(self, art, daten=None, *argumente, **schluessel):
        self.gefeuert.append((art, daten))


class CoreState:
    """Wie HAs CoreState (Teil 4, 04.12.2026): hass.state. Die Attrappe ist beim Anmelden "nicht gestartet" wie HA beim Hochfahren; eine
    Pruefung setzt running, um das Neuladen bei laufendem HA (Umschalten) nachzustellen."""
    not_running = "NOT_RUNNING"
    starting = "STARTING"
    running = "RUNNING"
    stopping = "STOPPING"
    final_write = "FINAL_WRITE"
    stopped = "STOPPED"


class _Http:
    """Seit Stufe 5a (12.12.2026): HAs HTTP fuer die Auslieferung der Karte (karte.py), nur mitgeschrieben. Wie HA lehnt es einen
    zweiten statischen Pfad unter derselben Adresse ab; fehler (eine Ausnahme) laesst das Anmelden scheitern."""

    def __init__(self):
        self.pfade = []
        self.ansichten = []
        self.fehler = None

    async def async_register_static_paths(self, konfigurationen):
        if self.fehler is not None:
            raise self.fehler
        for k in konfigurationen:
            if any(p.url_path == k.url_path for p in self.pfade):
                raise RuntimeError("Probe: Pfad %s schon angemeldet" % k.url_path)
            self.pfade.append(k)

    def register_view(self, ansicht):
        self.ansichten.append(ansicht)


class Hass:
    def __init__(self, ordner):
        self.state = CoreState.not_running
        self.services = _Dienste()
        self.states = _Zustaende()
        self.config = _Konfig(ordner)
        self.entitaeten = []
        self.config_entries = _Eintraege(self)
        self.bus = _Bus()
        self.data = {}
        self.http = _Http()  # seit Stufe 5a (12.12.2026): statische Pfade und Ansichten der Karte (karte.py)
        self.zusatzmodule = []  # seit Stufe 5a: was frontend.add_extra_js_url anmeldet (remove_extra_js_url nimmt heraus)
        self.ws_befehle = {}  # seit Stufe 5b: was websocket_api.async_register_command anmeldet (Name -> Handler)
        self.aufgaben = []  # Namen der Aufgaben, die async_create_task gestartet hat
        self.hintergrund = []  # Namen der Hintergrundaufgaben (async_create_background_task)

    def async_create_task(self, ziel, name=None, eager_start=True):
        """Wie HA (eager): die Aufgabe laeuft sofort; hier ohne Ereignisschleife bis zum Ende."""
        import asyncio

        self.aufgaben.append(name or getattr(ziel, "__name__", "aufgabe"))
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(ziel)
        return asyncio.ensure_future(ziel)

    def async_create_background_task(self, ziel, name, eager_start=True):
        """Wie HA eine Aufgabe, auf die async_block_till_done nicht wartet (die Lesung der Phase, box_eigen.py, S3); hier wie
        async_create_task, der Name eigens vermerkt."""
        import asyncio

        self.hintergrund.append(name)
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(ziel)
        return asyncio.ensure_future(ziel)

    async def async_add_executor_job(self, funktion, *argumente):
        return funktion(*argumente)


class _Eintraege:
    def __init__(self, hass):
        self._hass = hass
        self.weitergeleitet = []

    async def async_forward_entry_setups(self, entry, plattformen):
        self.weitergeleitet.extend(plattformen)
        import importlib

        def hinzufuegen(neue, config_subentry_id=None):
            """Wie HAs AddConfigEntryEntitiesCallback: seit Stufe 4c mit dem Untereintrag (hier je Entitaet vermerkt)."""
            neue = list(neue)
            self._hass.entitaeten.extend(neue)
            for e in neue:
                self.untereintrag_von[id(e)] = config_subentry_id

        self.untereintrag_von = getattr(self, "untereintrag_von", {})
        for plattform in plattformen:
            modul = importlib.import_module(f"custom_components.foxhome.{plattform}")
            await modul.async_setup_entry(self._hass, entry, hinzufuegen)

    async def async_unload_platforms(self, entry, plattformen):
        return True

    def async_entries(self, domain):
        """Eintraege anderer Integrationen (die Pruefung legt sie in hass.fremde_eintraege ab, etwa FOXcores)."""
        return list((getattr(self._hass, "fremde_eintraege", None) or {}).get(domain, []))

    async def async_reload(self, entry_id):
        self.neu_geladen = getattr(self, "neu_geladen", []) + [entry_id]
        return True

    # Seit Stufe 4d, zweitem Teil (11.12.2026): Untereintraege anlegen, aendern und entfernen wie HA 2026.10, ohne Zuhoerer und ohne
    # Geraete (das Entfernen samt Geraet und Entitaeten prueft werkzeuge/geraete_dialog_ha.py in HA). Bis dahin warf der Abgleich der
    # Geraete eines Eintrags 1.2 hier beim ersten Anlegen (die Einrichtung fing es ab).
    def async_add_subentry(self, entry, untereintrag):
        if untereintrag.unique_id is not None and any(
                u.subentry_type == untereintrag.subentry_type and u.unique_id == untereintrag.unique_id for u in entry.subentries.values()):
            raise ValueError("already_configured")
        entry.subentries[untereintrag.subentry_id] = untereintrag
        return True

    def async_update_subentry(self, entry, untereintrag, *, title=None, data=None, unique_id=None):
        geaendert = False
        for feld, wert in (("title", title), ("data", data), ("unique_id", unique_id)):
            if wert is not None and getattr(untereintrag, feld) != wert:
                setattr(untereintrag, feld, wert)
                geaendert = True
        return geaendert

    def async_update_entry(self, entry, **aenderung):
        """Wie HA, so weit FOXhome es braucht (die Nebenversion nach der Migration): die Felder des Eintrags, ohne Zuhoerer."""
        for feld, wert in aenderung.items():
            setattr(entry, feld, wert)
        return True

    def async_remove_subentry(self, entry, subentry_id):
        if subentry_id not in entry.subentries:
            raise KeyError(subentry_id)
        del entry.subentries[subentry_id]
        return True


TAKTE = []  # (hass, aktion, intervall), aufgezeichnet von async_track_time_interval
ZUSTANDSHOERER = []  # (entity_ids, aktion) von async_track_state_change_event
MELDEHOERER = []  # (entity_ids, aktion) von async_track_state_report_event (gemeldet, aber nicht gewechselt)
WECKER = []  # [zeitpunkt, aktion, aktiv] von async_track_point_in_utc_time
MINUTEN = []  # (aktion, sekunde) von async_track_utc_time_change
STARTS = []  # Aufrufe, die async_at_started fuer den Start von HA vormerkt
BEGINNT = []  # Aufrufe, die async_at_start fuer EVENT_HOMEASSISTANT_START vormerkt (Teil 4; die Pruefungen rufen sie, wo sie es brauchen)
SPEICHER = {}  # Schluessel -> Daten, was Store (homeassistant.helpers.storage) gespeichert hat
AUSSTEHEND = {}  # Schluessel -> Datenfunktion, was mit Verzoegerung gespeichert wuerde (async_delay_save)
SPAETER = []  # [verzoegerung, aktion, aktiv] von async_call_later
KOORDINATOREN = []  # jeder DataUpdateCoordinator (seit 6b uebernommen); den Takt treiben die Pruefungen selbst
ORTSZEITEN = []  # (aktion, stunde, minute, sekunde) von async_track_time_change (Ortszeit; seit Teil 1, 4b uebernommen)


def wechsel(hass, entity_id, neu, zeit):
    """Setzt einen Zustand und ruft die Hoerer wie HA (state_changed fuer genau diese Entitaet)."""
    alt = hass.states.werte.get(entity_id)
    hass.states.werte[entity_id] = neu
    ereignis = Ereignis({"entity_id": entity_id, "old_state": alt, "new_state": neu}, zeit, getattr(neu.context, "id", None))
    for ids, aktion in list(ZUSTANDSHOERER):
        if entity_id in ids:
            aktion(ereignis)


def melden(hass, entity_id, zeit):
    """Wie HA, wenn eine Entitaet denselben Zustand noch einmal schreibt: last_reported neu, Ereignis state_reported."""
    z = hass.states.werte[entity_id]
    vorher = z.last_reported
    z.last_reported = datetime.fromtimestamp(float(zeit), tz=timezone.utc)
    ereignis = Ereignis({"entity_id": entity_id, "new_state": z, "old_last_reported": vorher}, zeit, getattr(z.context, "id", None))
    for ids, aktion in list(MELDEHOERER):
        if entity_id in ids:
            aktion(ereignis)


def name_in_ha(entitaet):
    """Der Name, den HA zeigt (wie HAs legacy friendly name, helpers/entity_registry.py in 2026.10): mit Namen ohne Geraet
    (has_entity_name) "Geraet Name", ohne eigenen Namen das Geraet; sonst der eigene Name. Seit Stufe 1 der Gliederung (09.12.2026)
    stehen die Entitaeten von FOXhome an Geraeten; Namen aus der Uebersetzung kennt die Attrappe nicht (tests/test_teile.py liest sie)."""
    eigen = getattr(entitaet, "_attr_name", None)
    geraet = (getattr(entitaet, "_attr_device_info", None) or {}).get("name")
    if not getattr(entitaet, "_attr_has_entity_name", False) or geraet is None:
        return eigen
    return f"{geraet} {eigen}" if eigen else geraet


class _LeeresRegister:
    """Das Geraeteregister ohne fremde Geraete (hass.geraeteregister ersetzt es, etwa fuer die lesenden Dienste). Seit Stufe 1 der
    Gliederung (09.12.2026, teile.py) legt es wie HA Geraete an: async_get_or_create verlangt den Eintrag, je Kennung gibt es ein Geraet
    mit fester ID, ein zweiter Aufruf liefert dasselbe Geraet mit den neuen Angaben; alle stehen in hass.angelegte_geraete; async_get
    findet nur sie (fremde Geraete gibt es hier nicht)."""

    def __init__(self, hass=None):
        self._hass = hass

    def async_get(self, device_id):
        geraete = (self._hass.__dict__.get("angelegte_geraete") or {}) if self._hass is not None else {}
        return next((g for g in geraete.values() if g.id == device_id), None)

    def async_get_device_by_identifier(self, kennung, config_entry_id):
        """Seit Stufe 4d, zweitem Teil (Umhaengen bei jeder Einrichtung ab 1.3): wie HA 2026.10 das Geraet dieses Eintrags mit der
        Kennung unter den angelegten, sonst None."""
        geraete = (self._hass.__dict__.get("angelegte_geraete") or {}) if self._hass is not None else {}
        return next((g for g in geraete.values() if kennung in g.identifiers and g.config_entry_id == config_entry_id), None)

    def async_get_or_create(self, *, config_entry_id, identifiers, **angaben):
        if not config_entry_id:
            raise ValueError("ein Geraet braucht einen Eintrag")
        geraete = self._hass.__dict__.setdefault("angelegte_geraete", {}) if self._hass is not None else {}
        kennung = sorted(identifiers)[0]
        geraet = geraete.get(kennung)
        if geraet is None:
            geraet = types.SimpleNamespace(id="geraet_%d" % (len(geraete) + 1), config_entry_id=config_entry_id, identifiers=set(identifiers))
            geraete[kennung] = geraet
        geraet.__dict__.update(angaben)
        return geraet


def installieren() -> None:
    def modul(name, **inhalt):
        m = types.ModuleType(name)
        m.__dict__.update(inhalt)
        sys.modules[name] = m
        return m

    class SensorEntity:
        hass = None
        _attr_should_poll = True  # wie HA: ohne eigene Angabe fragt HA den Sensor alle 30 s ab

        @property
        def should_poll(self):
            return self._attr_should_poll

        def async_write_ha_state(self):
            self.geschrieben = getattr(self, "geschrieben", 0) + 1

        def async_on_remove(self, funktion):
            self.__dict__.setdefault("_beim_entfernen", []).append(funktion)

    class ConfigFlow:
        """Seit Stufe 4d, fuenftem Teil, zweitem Abschnitt (11.12.2026): so weit der Haupteintrag-Dialog (reconfigure) ihn braucht. Die
        Pruefung setzt eintrag (was _get_reconfigure_entry gibt), source und hass; ein Formular traegt sein Schema mit den Vorschlaegen."""

        eintrag = None
        source = "user"
        hass = None

        def __init_subclass__(cls, domain=None, **kwargs):
            super().__init_subclass__(**kwargs)
            cls.DOMAIN_ATTRAPPE = domain

        def _get_reconfigure_entry(self):
            if self.source != "reconfigure":
                raise ValueError(f"Source is {self.source}, expected reconfigure")
            return self.eintrag

        def add_suggested_values_to_schema(self, schema, vorschlag):
            return {"schema": schema, "vorschlag": dict(vorschlag or {})}

        def async_show_form(self, step_id, data_schema=None, **kwargs):
            return {"type": "form", "step_id": step_id, "data_schema": data_schema,
                    **{k: v for k, v in kwargs.items() if k in ("errors", "description_placeholders")}}

        def async_abort(self, *, reason, **kwargs):
            return {"type": "abort", "reason": reason}

    class OptionsFlow:
        config_entry = None

        def async_show_form(self, step_id, data_schema=None, **kwargs):
            # seit S5 (06.12.2026): Fehler und Platzhalter, wenn der Schritt sie angibt (Speicher-Einstellung)
            return {"type": "form", "step_id": step_id, "data_schema": data_schema,
                    **{k: v for k, v in kwargs.items() if k in ("errors", "description_placeholders")}}

        def async_create_entry(self, title=None, data=None, **kwargs):
            return {"type": "create_entry", "data": data}

    class ConfigSubentryFlow:
        """Seit Stufe 4d, zweitem Teil (11.12.2026): wie HAs ConfigSubentryFlow, so weit der Dialog "Geraet" ihn braucht. Die Pruefung
        setzt eintrag (was _get_entry gibt), source ("user" oder "reconfigure") und subentry_id (beim Aendern). Ein Formular traegt
        sein Schema mit den Vorschlaegen (add_suggested_values_to_schema), das Aendern haelt fest, was es aenderte."""

        eintrag = None
        source = "user"
        subentry_id = None

        def _get_entry(self):
            return self.eintrag

        def _get_reconfigure_subentry(self):
            if self.source != "reconfigure":
                raise ValueError(f"Source is {self.source}, expected reconfigure")
            return self.eintrag.subentries[self.subentry_id]

        def add_suggested_values_to_schema(self, schema, vorschlag):
            return {"schema": schema, "vorschlag": dict(vorschlag or {})}

        def async_show_form(self, step_id, data_schema=None, **kwargs):
            return {"type": "form", "step_id": step_id, "data_schema": data_schema,
                    **{k: v for k, v in kwargs.items() if k in ("errors", "description_placeholders")}}

        def async_create_entry(self, *, title=None, data, unique_id=None, **kwargs):
            if self.source != "user":
                raise ValueError(f"Source is {self.source}, expected user")
            return {"type": "create_entry", "title": title, "data": data, "unique_id": unique_id}

        def async_abort(self, *, reason, **kwargs):
            # seit Stufe 4d, fuenftem Teil: mit Platzhaltern, wenn der Abbruch sie angibt (Dialog "Speicher": zu_viele)
            return {"type": "abort", "reason": reason,
                    **{k: v for k, v in kwargs.items() if k == "description_placeholders"}}

        def async_update_and_abort(self, entry, subentry, *, title=None, data=None, **kwargs):
            self.geaendert = {"eintrag": entry, "untereintrag": subentry, "title": title, "data": data, **kwargs}
            return {"type": "abort", "reason": "reconfigure_successful"}

    class Store:
        def __init__(self, hass, version, key, **kwargs):
            self.version, self.key = version, key

        async def async_load(self):
            import copy

            return copy.deepcopy(SPEICHER.get(self.key))

        async def async_save(self, daten):
            import copy

            AUSSTEHEND.pop(self.key, None)
            SPEICHER[self.key] = copy.deepcopy(daten)

        async def async_remove(self):
            """Wie HA: die Daten weg, auch ein noch geplantes Schreiben (seit Stufe 4e, async_remove_entry)."""
            AUSSTEHEND.pop(self.key, None)
            SPEICHER.pop(self.key, None)

        def async_delay_save(self, daten_von, delay=0):
            """Wie HA: mit Verzoegerung erst spaeter (hier nie von selbst, das Entladen muss speichern); ohne sofort."""
            import copy

            if delay:
                AUSSTEHEND[self.key] = daten_von
            else:
                AUSSTEHEND.pop(self.key, None)
                SPEICHER[self.key] = copy.deepcopy(daten_von())

    class _Woerter:
        def __init__(self, **werte):
            self.__dict__.update(werte)

    def async_track_time_interval(hass, aktion, intervall):
        TAKTE.append((hass, aktion, intervall))
        return lambda: TAKTE.remove((hass, aktion, intervall))

    def async_track_state_change_event(hass, entity_ids, aktion):
        eintrag = (tuple(entity_ids), aktion)
        ZUSTANDSHOERER.append(eintrag)
        return lambda: ZUSTANDSHOERER.remove(eintrag)

    def async_track_state_report_event(hass, entity_ids, aktion):
        eintrag = (tuple(entity_ids), aktion)
        MELDEHOERER.append(eintrag)
        return lambda: MELDEHOERER.remove(eintrag)

    def async_track_point_in_utc_time(hass, aktion, zeitpunkt):
        eintrag = [zeitpunkt, aktion, True]
        WECKER.append(eintrag)

        def ab():
            eintrag[2] = False
        return ab

    def async_track_utc_time_change(hass, aktion, hour=None, minute=None, second=None, local=False):
        eintrag = (aktion, second)
        MINUTEN.append(eintrag)
        return lambda: MINUTEN.remove(eintrag)

    def async_track_time_change(hass, aktion, hour=None, minute=None, second=None):
        eintrag = (aktion, hour, minute, second)
        ORTSZEITEN.append(eintrag)
        return lambda: ORTSZEITEN.remove(eintrag) if eintrag in ORTSZEITEN else None

    def async_call_later(hass, verzoegerung, aktion):
        eintrag = [verzoegerung, aktion, True]
        SPAETER.append(eintrag)

        def ab():
            eintrag[2] = False
        return ab

    class UpdateFailed(Exception):
        pass

    class DataUpdateCoordinator:
        """Wie HAs DataUpdateCoordinator, ohne Zeitplan: async_refresh ruft update_method, merkt data und last_update_success und meldet
        den Lauschern (nach zwei Fehlschlaegen hintereinander nicht, wie HA). Den Takt treiben die Pruefungen (KOORDINATOREN)."""

        def __init__(self, hass, logger, *, config_entry=None, name, update_interval=None, update_method=None, **kwargs):
            self.hass, self.logger, self.name, self.config_entry = hass, logger, name, config_entry
            self.update_interval, self.update_method = update_interval, update_method
            self.data = None
            self.last_update_success = True
            self.letzter_fehler = None  # die Ausnahme des letzten Laufs, der warf (HA loggt ihren Text)
            self._listeners = {}
            self._nr = 0
            self.laeufe = 0
            self.angefragt = 0
            self.beendet = False
            self.entpreller = kwargs.get("request_refresh_debouncer")  # Baustein 5: nur vermerkt (hier frischt die Anfrage sofort auf)
            KOORDINATOREN.append(self)

        def async_add_listener(self, update_callback, context=None):
            self._nr += 1
            nr = self._nr
            self._listeners[nr] = update_callback
            return lambda: self._listeners.pop(nr, None)

        def async_update_listeners(self):
            for aktion in list(self._listeners.values()):
                aktion()

        async def async_refresh(self):
            if self.beendet:
                return
            vorher = self.last_update_success
            self.laeufe += 1
            try:
                self.data = await self.update_method()
            except Exception as err:  # noqa: BLE001 - wie HA: UpdateFailed und unerwartete Fehler machen den Lauf ungueltig
                self.last_update_success = False
                self.letzter_fehler = err
            else:
                self.last_update_success = True
            if not self.last_update_success and not vorher:
                return
            self.async_update_listeners()

        async def async_request_refresh(self):
            self.angefragt += 1
            await self.async_refresh()

        async def async_shutdown(self):
            self.beendet = True

    def async_get_clientsession(hass):
        return getattr(hass, "sitzung", None)

    def async_at_started(hass, aktion):
        STARTS.append(aktion)
        return lambda: STARTS.remove(aktion) if aktion in STARTS else None

    def async_at_start(hass, aktion):
        BEGINNT.append(aktion)
        return lambda: BEGINNT.remove(aktion) if aktion in BEGINNT else None

    class _Register:
        """Die Entitaeten-Registry, nur lesend: hass.register {(domain, plattform, unique_id): entity_id}, hass.register_aus
        (abgeschaltete entity_ids), hass.register_fehlt (entity_ids ohne Eintrag, etwa geloeschte Automationen: async_get gibt None wie
        HA, seit 08.12.2026; sonst hat jede entity_id einen Eintrag)."""

        def __init__(self, hass):
            self._hass = hass

        def async_get_entity_id(self, domain, plattform, unique_id):
            return (getattr(self._hass, "register", None) or {}).get((domain, plattform, unique_id))

        def async_remove(self, entity_id):
            """Wie HA (seit Stufe 2c, 09.12.2026): nimmt den Eintrag aus hass.register; einen, den es nicht gibt, uebergeht sie.
            hass.register_entfernt zaehlt jeden Aufruf mit."""
            register = getattr(self._hass, "register", None) or {}
            for schluessel in [k for k, v in register.items() if v == entity_id]:
                del register[schluessel]
            if getattr(self._hass, "register_entfernt", None) is None:
                self._hass.register_entfernt = []
            self._hass.register_entfernt.append(entity_id)

        def async_get(self, entity_id):
            if entity_id in (getattr(self._hass, "register_fehlt", None) or set()):
                return None
            aus = getattr(self._hass, "register_aus", None) or set()
            return types.SimpleNamespace(entity_id=entity_id, disabled_by="user" if entity_id in aus else None)

    modul("homeassistant")
    modul("homeassistant.core", HomeAssistant=Hass, callback=lambda f: f, SupportsResponse=_Woerter(NONE="none", OPTIONAL="optional", ONLY="only"))
    sys.modules["homeassistant.core"].Context = Context  # seit Teil 3 (3a)
    sys.modules["homeassistant.core"].CoreState = CoreState  # seit Teil 4

    class ServiceValidationError(Exception):
        pass

    modul("homeassistant.exceptions", ServiceValidationError=ServiceValidationError)
    modul("homeassistant.config_entries", ConfigEntry=Eintrag, ConfigFlow=ConfigFlow, OptionsFlow=OptionsFlow,
          ConfigSubentry=Untereintrag,  # Stufe 4c: migration.py legt Untereintraege an
          ConfigSubentryFlow=ConfigSubentryFlow)  # Stufe 4d, zweiter Teil: der Dialog "Geraet"
    sys.modules["homeassistant"].config_entries = sys.modules["homeassistant.config_entries"]
    modul("homeassistant.helpers")
    modul("homeassistant.helpers.event", async_track_time_interval=async_track_time_interval,
          async_track_state_change_event=async_track_state_change_event,
          async_track_state_report_event=async_track_state_report_event,
          async_track_point_in_utc_time=async_track_point_in_utc_time,
          async_track_utc_time_change=async_track_utc_time_change, async_call_later=async_call_later,
          async_track_time_change=async_track_time_change)
    # Seit Baustein 6b uebernommen: Koordinatoren, HAs gemeinsame Sitzung (hass.sitzung) und aiohttps Fehlerklasse
    modul("homeassistant.helpers.update_coordinator", DataUpdateCoordinator=DataUpdateCoordinator, UpdateFailed=UpdateFailed)
    modul("homeassistant.helpers.aiohttp_client", async_get_clientsession=async_get_clientsession)
    modul("aiohttp", ClientError=type("ClientError", (Exception,), {}))
    modul("homeassistant.helpers.start", async_at_started=async_at_started, async_at_start=async_at_start)
    modul("homeassistant.helpers.entity_registry", async_get=_Register)
    # Seit Baustein 6 (lesende Dienste): das Geraeteregister (hass.geraeteregister, sonst leer) und cv.string.
    modul("homeassistant.helpers.device_registry", async_get=lambda hass: getattr(hass, "geraeteregister", None) or _LeeresRegister(hass),
          # Seit Stufe 1 der Gliederung (09.12.2026): die Angaben zum Geraet einer Entitaet (bei HA ein TypedDict, also ein dict)
          DeviceInfo=dict, DeviceEntryType=_Woerter(SERVICE="service"))
    # Seit Stufe 1 der Gliederung (09.12.2026): die Klassen der Entitaeten wie bei HA (StrEnum, also gleich ihrem Text)
    modul("homeassistant.const", EntityCategory=_Woerter(CONFIG="config", DIAGNOSTIC="diagnostic"))
    sys.modules["homeassistant.helpers"].device_registry = sys.modules["homeassistant.helpers.device_registry"]
    modul("homeassistant.helpers.config_validation", string=str, boolean=bool)  # boolean seit Baustein 5 (05.12.2026)
    sys.modules["homeassistant.helpers"].config_validation = sys.modules["homeassistant.helpers.config_validation"]

    class Debouncer:
        """Seit Baustein 5 (05.12.2026, Geraete uebernommen): HAs Entpreller der Koordinatoren, nur mit seinen Angaben (die Attrappe frischt
        bei async_request_refresh sofort auf; das echte Entprellen pruefte werkzeuge/geraete_uebernahme_ha.py in HA, seit Stufe 2e der
        Gliederung in Rente, zuletzt im Commit 3e04fe3)."""

        def __init__(self, hass, logger, *, cooldown, immediate, function=None, background=False):
            self.hass, self.logger, self.cooldown, self.immediate, self.function = hass, logger, cooldown, immediate, function

    modul("homeassistant.helpers.debounce", Debouncer=Debouncer)
    sys.modules["homeassistant.helpers"].debounce = sys.modules["homeassistant.helpers.debounce"]
    sys.modules["homeassistant.helpers"].entity_registry = sys.modules["homeassistant.helpers.entity_registry"]
    modul("homeassistant.helpers.storage", Store=Store)
    modul("homeassistant.components")
    modul("homeassistant.components.sensor", SensorEntity=SensorEntity,
          SensorDeviceClass=_Woerter(BATTERY="battery", ENERGY="energy", DURATION="duration", TIMESTAMP="timestamp", POWER="power",
                                     DISTANCE="distance"),
          SensorStateClass=_Woerter(MEASUREMENT="measurement", TOTAL_INCREASING="total_increasing", TOTAL="total"))
    # seit S5 (06.12.2026): description (suggested_value) wie in voluptuous fuer die Felder der Speicher-Einstellung
    modul("voluptuous", Schema=lambda schema: schema, Required=lambda name, default=None, description=None: name,
          Optional=lambda name, default=None, description=None: name,
          All=lambda *pruefer: ("All",) + pruefer, Coerce=lambda typ: ("Coerce", typ), Range=lambda min=None, max=None: ("Range", min, max),
          # seit Baustein 5 (05.12.2026): die Schemata der sieben Dienste von FOXplugs unter foxhome
          In=lambda werte: ("In", tuple(werte)), Any=lambda *pruefer: ("Any",) + pruefer, Invalid=type("Invalid", (Exception,), {}))
    # Seit Teil 5 (3b, 04.12.2026): die vier Plattformen der Box (nur mit "Box stellen uebernehmen"), das Passwortfeld des Dialogs und
    # aiohttps Frist (elli.py). Die Entitaeten wie SensorEntity: schreiben zaehlt, available wie HA (ohne Angabe verfuegbar).
    class _Entitaet(SensorEntity):
        @property
        def available(self):
            return getattr(self, "_attr_available", True)

    class NumberEntity(_Entitaet):
        pass

    modul("homeassistant.components.switch", SwitchEntity=type("SwitchEntity", (_Entitaet,), {}))
    modul("homeassistant.components.number", NumberEntity=NumberEntity, NumberMode=_Woerter(AUTO="auto", BOX="box", SLIDER="slider"))
    modul("homeassistant.components.button", ButtonEntity=type("ButtonEntity", (_Entitaet,), {}))
    modul("homeassistant.components.select", SelectEntity=type("SelectEntity", (_Entitaet,), {}))
    # Stufe 5c1: die Zeiten und Texte der Einstellungen des Autos
    modul("homeassistant.components.time", TimeEntity=type("TimeEntity", (_Entitaet,), {}))
    modul("homeassistant.components.text", TextEntity=type("TextEntity", (_Entitaet,), {}),
          TextMode=_Woerter(TEXT="text", PASSWORD="password"))  # riegel: erlaubt (Wert einer Aufzaehlung von HA, kein Kennwort)

    # Stufe 5c2a: der Parkplatz des Autos. Wie HA (components/device_tracker/entity.py, 2026.10): Tracker sind ohne Angabe Diagnose, fragen
    # nicht ab, der Zustand kommt aus der Lage (die Attrappe kennt keine Zonen: mit Lage not_home), Lage und Genauigkeit als Attribute.
    class TrackerEntity(_Entitaet):
        _attr_entity_category = "diagnostic"
        _attr_should_poll = False
        _attr_latitude = None
        _attr_longitude = None
        _attr_location_accuracy = 0
        _attr_source_type = "gps"

        @property
        def latitude(self):
            return self._attr_latitude

        @property
        def longitude(self):
            return self._attr_longitude

        @property
        def location_accuracy(self):
            return self._attr_location_accuracy

        @property
        def source_type(self):
            return self._attr_source_type

        @property
        def state(self):
            return "not_home" if self.latitude is not None and self.longitude is not None else None

        @property
        def state_attributes(self):
            attr = {"in_zones": [], "source_type": self.source_type}
            if self.latitude is not None and self.longitude is not None:
                attr.update(latitude=self.latitude, longitude=self.longitude, gps_accuracy=self.location_accuracy)
            return attr

    modul("homeassistant.components.device_tracker", TrackerEntity=TrackerEntity, SourceType=_Woerter(GPS="gps", ROUTER="router"))

    class TextSelectorConfig:
        def __init__(self, **werte):
            self.__dict__.update(werte)

    class TextSelector:
        def __init__(self, konfig=None):
            self.konfig = konfig

    # Seit S5 (06.12.2026): die Auswahlen der Speicher-Einstellung (Entitaet, Zahl, Liste), wie das Passwortfeld nur mit ihrer Konfiguration
    def _auswahl(name):
        return type(name, (TextSelector,), {})

    modul("homeassistant.helpers.selector", TextSelector=TextSelector, TextSelectorConfig=TextSelectorConfig,
          TextSelectorType=_Woerter(TEXT="text", PASSWORD="password"),  # riegel: erlaubt (Wert einer Aufzaehlung von HA, kein Kennwort)
          EntitySelector=_auswahl("EntitySelector"), EntitySelectorConfig=TextSelectorConfig,
          NumberSelector=_auswahl("NumberSelector"), NumberSelectorConfig=TextSelectorConfig,
          NumberSelectorMode=_Woerter(BOX="box", SLIDER="slider"),
          SelectSelector=_auswahl("SelectSelector"), SelectSelectorConfig=TextSelectorConfig,
          SelectSelectorMode=_Woerter(LIST="list", DROPDOWN="dropdown"),
          BooleanSelector=_auswahl("BooleanSelector"))  # seit 0.22.1: der Schalter fuer das Vorzeichen des Netzzaehlers
    sys.modules["homeassistant.helpers"].selector = sys.modules["homeassistant.helpers.selector"]
    sys.modules["aiohttp"].ClientTimeout = lambda total=None, **weitere: ("ClientTimeout", total)
    # Seit Stufe 5a (12.12.2026): was karte.py beim Anmelden laedt. HomeAssistantView ohne HAs Huelle, StaticPathConfig wie HA (Adresse,
    # Ordner, Cache), die Zusatzmodule am hass der Attrappe; ohne_frontend (ein Merker am hass) laesst das Anmelden scheitern wie ohne
    # HAs Frontend (KeyError auf hass.data).
    class HomeAssistantView:
        url = None
        name = None
        requires_auth = True

    class StaticPathConfig:
        def __init__(self, url_path, path, cache_headers=True):
            self.url_path, self.path, self.cache_headers = url_path, path, cache_headers

    def add_extra_js_url(hass, url, es5=False):
        if getattr(hass, "ohne_frontend", False):
            raise KeyError("frontend_extra_module_url")
        hass.zusatzmodule.append(("es5" if es5 else "modul", url))

    def remove_extra_js_url(hass, url, es5=False):
        hass.zusatzmodule.remove(("es5" if es5 else "modul", url))

    class Response:
        def __init__(self, text=None, content_type=None, headers=None, status=200):
            self.text, self.content_type, self.headers, self.status = text, content_type, dict(headers or {}), status

    modul("homeassistant.components.http", HomeAssistantView=HomeAssistantView, StaticPathConfig=StaticPathConfig)
    modul("homeassistant.components.frontend", add_extra_js_url=add_extra_js_url, remove_extra_js_url=remove_extra_js_url)
    sys.modules["homeassistant.components"].http = sys.modules["homeassistant.components.http"]
    sys.modules["homeassistant.components"].frontend = sys.modules["homeassistant.components.frontend"]
    sys.modules["aiohttp"].web = types.SimpleNamespace(Response=Response)

    # Seit Stufe 5b (12.12.2026): HAs Websocket-Befehle fuer die Teileliste (teileliste.py). websocket_command merkt Name und Schema am
    # Handler wie HA (nur "type": kein Schema), async_register_command legt ihn in hass.ws_befehle ab; ohne_websocket (ein Merker am hass)
    # laesst das Anmelden scheitern.
    def websocket_command(schema):
        def dekorieren(f):
            f._ws_command = schema["type"]
            f._ws_schema = False if len(schema) == 1 else schema
            return f

        return dekorieren

    def async_register_command(hass, befehl_oder_handler, handler=None, schema=None):
        if getattr(hass, "ohne_websocket", False):
            raise KeyError("websocket_api")
        if isinstance(befehl_oder_handler, str):
            hass.ws_befehle[befehl_oder_handler] = handler
        else:
            hass.ws_befehle[befehl_oder_handler._ws_command] = befehl_oder_handler

    modul("homeassistant.components.websocket_api", websocket_command=websocket_command, async_register_command=async_register_command)
    sys.modules["homeassistant.components"].websocket_api = sys.modules["homeassistant.components.websocket_api"]
