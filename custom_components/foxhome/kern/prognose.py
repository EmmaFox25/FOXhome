# FOXhome, Baustein 6b Stufe 1 (02.12.2026): FOXsun, FOXcores Solarprognose, als Kern (ohne HA, ohne Netz).
#
# Eigene Quelle seit Stufe 2 der Gliederung (09.12.2026, docs/gliederung_plan_2026-12-08.md, 7). Entstanden Wort fuer Wort aus FOXcore
# custom_components/foxcore/ha_forecast.py (Commit 6fb9aec) mit werkzeuge/prognose_port.py. Abweichungen von damals sind im Text mit
# "FOXhome:" markiert. Das Werkzeug und die Gegenprobe gegen FOXcores Code (werkzeuge/prognose_gegenprobe.py) sind in Rente, zuletzt im
# Commit 1267de7. Die Datei wird jetzt direkt gepflegt.
"""Native Home Assistant solar forecast helpers for FOXcore."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import logging
import math
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

# FOXhome: kein aiohttp und kein homeassistant im Kern (Regel BAU); asyncio und time fallen mit Abruf, Entdopplung, Mindestalter
# und Cache, die draussen stehen (takt, _open_meteo_snapshot, _plan_runde). Die Typnamen aus HA bleiben als Any stehen, damit jede
# Zeile darunter bleibt: hass ist die Anbindung (config.time_zone, states.get, states.async_all("sensor") - genau das, was diese
# Datei an HA liest), entry ein Objekt mit options wie der ConfigEntry, State ein Zustand mit entity_id, state und attributes.
# dataclass und Sequence brauchen die Eingaenge am Dateiende (PlanRunde) und takt.
HomeAssistant = Any
ConfigEntry = Any
State = Any

_LOGGER = logging.getLogger(__name__)

# Aufgabe #241: die Prognose-Sensoren fuer heute und morgen (der
# forecast_solar-Integration) standen hier bis 21.08.2026 als letzter
# Rueckfall. Auf dieser Box ist jene Integration nachweislich falsch
# parametriert (inverter_size 800 W bei gemessenen Spitzen bis 1432 W,
# damping_morning -1.0 ausserhalb des vorgesehenen Bereichs 0..1), und der
# Rueckfall hat ihre Zahl VIER Mal in zwoelf Tagen still als FOXcore-Prognose
# ausgegeben - am 16.08. 3,97 kWh statt der real erzeugten 11,50 kWh, also
# 65 % daneben, ohne jedes Warnsignal nach aussen. Eine fremde Prognose ist
# kein tauglicher Ersatz fuer die eigene; bei einem Open-Meteo-Ausfall bleibt
# jetzt der letzte ECHTE Wert stehen und forecast["ok"] geht auf False
# (siehe async_forecast/_api_error_snapshot).
_TODAY_IDS = (
    "sensor.solcast_pv_forecast_prognose_heute",
    "sensor.solcast_pv_forecast_forecast_today",
)
_TOMORROW_IDS = (
    "sensor.solcast_pv_forecast_prognose_morgen",
    "sensor.solcast_pv_forecast_forecast_tomorrow",
)
_PEAK_TODAY_IDS = (
    "sensor.solcast_pv_forecast_prognose_spitzenleistung_heute",
    "sensor.solcast_pv_forecast_peak_forecast_today",
)
_PEAK_TOMORROW_IDS = (
    "sensor.solcast_pv_forecast_prognose_spitzenleistung_morgen",
    "sensor.solcast_pv_forecast_peak_forecast_tomorrow",
)
_POWER_NOW_IDS = (
    "sensor.solcast_pv_forecast_aktuelle_leistung",
    "sensor.solcast_pv_forecast_power_now",
)
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
CONF_SOLAR_FORECAST = "solar_forecast"
SERVICE_SET_SOLAR_FORECAST = "set_solar_forecast"

# Aufgabe #241: Mindestalter einer Antwort, bevor dieselbe URL erneut geholt
# wird. Der Coordinator tickt weiter alle 900 s (DEFAULT_FORECAST_INTERVAL) -
# er versorgt auch die Sensoren, ein traegerer Tick wuerde die Kachel traege
# machen, ohne mehr zu sparen als dieser Cache. Gemessen aendert Open-Meteo
# sein Ergebnis rund 19 Mal am Tag, und die Wechsel liegen fast alle auf
# halben Stunden - 30 Minuten Mindestalter laesst also nichts unter den
# Tisch fallen, halbiert aber die Abrufe. Zusammen mit der URL-Entdopplung
# unten: vorher 4 Flaechen x 96 Ticks = 384 Abrufe am Tag, jetzt
# 3 verschiedene URLs x 48 Zyklen = rund 144.
OPEN_METEO_MIN_FETCH_INTERVAL = 1800.0

# --- #276: Anzeige-Totband der Tagesprognose -------------------------------
#
# ANLASS (25.08.2026): die Anzeige wechselte an einem Tag von 5 auf 8, 10 und wieder 8 kWh;
# damit laesst sich der Tag (Auto anstecken, Waschmaschine, Spuelmaschine) schlecht planen.
#
# GEMESSEN (Recorder, 15.-25.08.2026, 208 Punkte des Morgen-Sensors):
# 6,9 echte Wertaenderungen pro Tag, mittlere Tagesspanne 2,20 kWh = rund
# 29 % des Tageswerts. Die Aenderungen kommen im 150-210-Minuten-Takt der
# WETTERMODELLLAEUFE, nicht von FOXcore - langsamer abzurufen daempft also
# nichts, es macht die Zahl nur aelter.
#
# WARUM EIN TOTBAND UND KEIN TIEFPASS: Ein gleitender Mittelwert verzoegert
# JEDE Aenderung, auch die echte. Ein Totband haelt den alten Wert nur, bis
# die Aenderung gross genug ist, und uebernimmt dann SOFORT die volle
# Aenderung ohne Nachlauf. Beim echten Wetterumschwung am 25.08.
# (6,17 -> 2,54 kWh) reisst es beim ersten Schritt und die Zahl ist sofort
# richtig.
#
# WARUM ABSOLUT UND NICHT PROZENTUAL: durchgerechnet auf den echten neun
# Zieltagen. 0,5 kWh absolut halbiert die sichtbaren Aenderungen (6,9 -> 3,7
# pro Tag) OHNE messbaren Genauigkeitsverlust (mittlerer Fehler des
# Abendwerts 1,02 -> 0,89 kWh). Ein relatives Band von 20 % verschlechtert
# ihn dagegen messbar auf 1,41 kWh - an einem 12-kWh-Tag sind 20 % ein Band
# von 2,4 kWh, und genau dort sind die echten Wetteraenderungen gross.
FORECAST_DISPLAY_DEADBAND_KWH = 0.5


class HomeAssistantSolarForecast:
    """Build FOXcore forecast payloads from existing Home Assistant entities."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        # FOXhome: ohne session - der Abruf steht draussen (takt bekommt die Antworten)
        *,
        plan: bool = False,
        # (ist_quelle entfiel am 26.09.2026 - Begruendung im Rumpf, direkt unter self._plan)
        lernfaktor_lesen: Any = None,
        takt_s: float | None = None,
    ) -> None:
        self._hass = hass
        self._entry = entry
        # FOXhome: self._session entfaellt mit dem Abruf
        # --- #296: dieselbe Klasse, zweite Instanz (die PLAN-Prognose) ------
        #
        # `plan=True` macht aus dieser Instanz eine reine ANZEIGE-Quelle. Sie
        # rechnet mit der Plan-Flaechengruppe (plan_forecast_config, am
        # Dateiende) und faehrt einen eigenen, langsameren Takt.
        #
        # nur_anzeige ist BEWUSST oeffentlich und bewusst so benannt: es ist
        # der Riegel, an dem solar_window.pruefe_entscheidungsquelle eine
        # Plan-Quelle erkennt und den Aufruf abweist. Wer das Attribut
        # umbenennt, macht den Riegel stumpf - tests/test_prognose_plan.py
        # bindet beide Seiten gegeneinander, damit das auffaellt.
        self.nur_anzeige: bool = bool(plan)
        self._plan = bool(plan)
        # KEIN VERWEIS MEHR AUF DIE ECHTE INSTANZ (26.09.2026, Weg A): bis
        # dahin las der Plan seine Ist-Spalte aus deren last_forecast - einem
        # ANDEREN Abruf (Takt 900 s, Cache 1800 s), und die Differenz trug rund
        # 83 % der Zeit einen Modelllaufwechsel mit. Jetzt rechnet der Plan die
        # Heute-Spalte in SEINER Runde selbst (_async_plan_runde, Dateiende).
        # Die echte Instanz ist von hier aus damit auch lesend nicht erreichbar;
        # der alte Einbahnweg plan <- echt ist kein Weg mehr, sondern keiner.
        # Optionaler Leser fuer den Lernfaktor (FOXdure berechnet ihn, siehe
        # ha_foxdure.py:10298). Nur Anzeige, NIE in die Planzahl gerechnet -
        # siehe plan_zusammenfassung.
        self._lernfaktor_lesen = lernfaktor_lesen
        # Der Takt, mit dem diese Instanz gefahren WIRD, zum Mitveroeffentlichen.
        # Bewusst von aussen hereingegeben und nicht hier als Konstante gelesen:
        # der Aufrufer baut damit im selben Atemzug den Coordinator, die
        # angezeigte Zahl kann also nicht von der tatsaechlichen Taktung
        # abweichen. Eine zweite Quelle fuer dieselbe Angabe waere genau die
        # Sorte Drift, die dieses Projekt schon mehrfach bezahlt hat.
        self._takt_s = takt_s
        # Cached "forecast" sub-dict (hourly/daily kWh curve) from the most
        # recent update - lets other FOXcore modules (e.g. FOXdure's dynamic
        # storage charging) read "expected solar kWh in the next N hours"
        # without re-fetching or duplicating the Open-Meteo/HA-entity logic,
        # mirroring how FoxcoreDynergieData.last_summary is reused elsewhere.
        self.last_forecast: dict[str, Any] = {}
        # FOXhome: hier stand der Antwort-Cache (_response_cache, #241: rohe Open-Meteo-Antworten je URL mit der monotonen Uhr des
        # Abrufs und dem lokalen Datum; je Instanz, ein Neustart faengt leer an). Abruf, Entdopplung, Mindestalter und Cache stehen
        # draussen; takt bekommt die Antworten.
        # Aufgabe #276: die zuletzt ANGEZEIGTE Tagesprognose je Datum. Nur
        # fuer die Darstellung - last_forecast oben bleibt immer der frische
        # Wert, aus dem der Regelweg liest. Aufbau: Datum -> Tages-Dict.
        self._display_days: dict[str, dict[str, Any]] = {}
        # FOXhome: hier standen _letzte_antwort_mono (die monotone Uhr der aeltesten benutzten Antwort, #296), antwort_alter_s()
        # und invalidate_cache(). Alle drei gehoeren zum Cache und stehen draussen; was die Plan-Runde davon braucht (das Alter der
        # aeltesten Antwort je Seite), bringt sie als Messung mit (PlanRunde am Dateiende).

    def takt(self, antworten: Sequence[Any], jetzt: datetime) -> dict[str, Any]:
        """Return the FOXcore forecast data shape without using the app API.

        FOXhome: an der Stelle von async_forecast, ohne Abruf. `antworten` traegt je Flaeche der Einstellung (in ihrer Reihenfolge,
        nach dem Filter in _open_meteo_snapshot; abrufe() am Dateiende nennt sie mit ihrer Adresse) die Antwort von Open-Meteo oder die
        Ausnahme ihres Abrufs. `jetzt` ist die Zeit des Takts mit Zone (FOXcore: datetime.now). Wer die Antworten holt, entdoppelt und
        zwischenspeichert, steht draussen (Vorbild _async_cached_json: Mindestalter OPEN_METEO_MIN_FETCH_INTERVAL, das lokale Datum im
        Schluessel). Ohne Open-Meteo (nicht eingerichtet oder eine andere Quelle) bleibt `antworten` leer.
        """
        # #296: DER WEG, DER last_forecast SCHREIBT, IST FUER DEN PLAN
        # VERSCHLOSSEN. last_forecast ist die Zahl, aus der jeder Regelweg
        # liest (solar_window.parse_solar_forecast, history_collector) - eine
        # Plan-Instanz, die diese Methode faehrt, wuerde sie mit Planzahlen
        # fuellen. Deshalb hier ein Abbruch und kein stilles Umschalten: ein
        # falsch verdrahteter Coordinator soll beim ersten Tick auffallen,
        # nicht in einer Entscheidung.
        if self._plan:
            raise RuntimeError(
                "FOXhome: async_forecast auf einer PLAN-Instanz aufgerufen. Der Plan ist reine "
                "Anzeige und faehrt async_plan_forecast; diese Methode schreibt last_forecast, "
                "aus dem FOXdure/FOXplugs ihre Entscheidungen holen."
            )
        config = _forecast_config(self._entry)
        # Nur ein ECHTER Abruf (bzw. der Entitaeten-Pfad, wo er die eigentliche
        # Quelle ist) darf last_forecast ersetzen - siehe unten.
        trusted = True
        if config.get("configured") and config.get("source") == "open_meteo":
            try:
                snapshot = {"solar_forecast": self._open_meteo_snapshot(config, antworten, jetzt)}  # FOXhome: ohne Abruf
            except Exception as err:  # noqa: BLE001
                _LOGGER.warning("FOXhome Open-Meteo forecast failed, keeping last known values: %s", err)
                snapshot = {"solar_forecast": self._api_error_snapshot(config, err)}
                trusted = False
        else:
            snapshot = {"solar_forecast": self._snapshot(jetzt)}  # FOXhome: die Zeit des Takts von aussen
        new_forecast = snapshot["solar_forecast"].get("forecast") or {}
        if trusted and new_forecast.get("ok"):
            # Only replace the cache on a genuinely usable fetch - a
            # transient failure (Open-Meteo unreachable, or no HA solar
            # entities configured either) must not overwrite a real cached
            # forecast with an empty/zero one, or a caller reading "expected
            # solar kWh" (e.g. FOXdure's dynamic storage charging) would see
            # "0 kWh expected" instead of "forecast currently unavailable"
            # and could approve grid charging a real forecast would block.
            #
            # Aufgabe #241: `trusted` kam dazu, weil "ok" allein zu wenig
            # prueft. Der alte Fehlerpfad fiel auf eine FREMDE Integration
            # zurueck, die natuerlich "ok" lieferte - deren Zahl landete
            # damit auch im Cache, den FOXdure und FOXevvc lesen.
            self.last_forecast = new_forecast
        # #276: Das Anzeige-Totband wird ERST HIER angewandt, NACH dem Setzen
        # von last_forecast. Das ist die tragende Trennung dieser Aufgabe:
        # der Regelweg (FOXdure-Reserve, Autarkie-Gate, FOXevvc-Solarfenster,
        # FOXplugs-Fensterwahl) liest die frische Kurve aus last_forecast und
        # merkt vom Totband nichts. Gedaempft wird ausschliesslich, was der
        # Betreiber SIEHT.
        if trusted and new_forecast.get("ok"):
            snapshot["solar_forecast"]["forecast"] = self._apply_display_deadband(new_forecast)
        return snapshot

    def _apply_display_deadband(self, forecast: dict[str, Any]) -> dict[str, Any]:
        """Haelt die angezeigte Tagesprognose ruhig (#276).

        Uebernommen wird das GANZE Tages-Dict oder gar keines - nie nur die
        Kopfzahl. Sonst zeigte die Kachel eine Summe, die nicht zu ihren
        eigenen Stundenbalken passt, und eine Zahl, die ihrer Aufgliederung
        widerspricht, ist schlimmer als eine, die springt.
        """
        days = forecast.get("days")
        if not isinstance(days, list) or not days:
            return forecast
        display_days: list[dict[str, Any]] = []
        for fresh in days:
            if not isinstance(fresh, dict):
                display_days.append(fresh)
                continue
            key = str(fresh.get("date") or "")
            if not key:
                display_days.append(fresh)
                continue
            held = self._display_days.get(key)
            if should_adopt_forecast_day(held, fresh):
                adopted = dict(fresh)
                # Zeitpunkt der Uebernahme mitfuehren: die Kachel kann damit
                # sagen "Stand HH:MM", statt eine gehaltene Zahl als frisch
                # auszugeben. Eine gedaempfte Zahl OHNE diesen Hinweis waere
                # genau die Sorte stiller Beschoenigung, die dieses Projekt
                # sonst ueberall vermeidet.
                adopted["display_adopted_at"] = forecast.get("fetched_at")
                self._display_days[key] = adopted
            display_days.append(self._display_days[key])
        # Alte Tage aufraeumen, damit der Halte-Speicher nicht mitwaechst.
        current = {str(day.get("date") or "") for day in days if isinstance(day, dict)}
        for stale in [k for k in self._display_days if k not in current]:
            self._display_days.pop(stale, None)
        shown = dict(forecast)
        shown["days"] = display_days
        shown["today"] = display_days[0] if display_days else None
        shown["tomorrow"] = display_days[1] if len(display_days) > 1 else None
        shown["day_after_tomorrow"] = display_days[2] if len(display_days) > 2 else None
        shown["in_three_days"] = display_days[3] if len(display_days) > 3 else None
        shown["total_kwh"] = round(
            sum(float((day or {}).get("energy_kwh") or 0.0) for day in display_days if isinstance(day, dict)), 3
        )
        return shown

    def _open_meteo_snapshot(self, config: dict[str, Any], antworten: Sequence[Any], jetzt: datetime) -> dict[str, Any]:
        tz = _timezone(self._hass)
        now = _jetzt_in(jetzt, tz)  # FOXhome: die Zeit des Takts von aussen (FOXcore: datetime.now(tz))
        # Aufgabe #241: Flaechen mit identischem (tilt, azimuth) teilen sich
        # eine zeichengleiche URL - auf dieser Box "Hauswand" und "Garten",
        # beide 90/0. Bisher wurde dieselbe Antwort millisekundenversetzt ein
        # zweites Mal geholt (96 von 384 Abrufen am Tag). Jetzt ein Abruf je
        # verschiedener URL; die Reihenfolge der Ergebnisse bleibt bewusst die
        # der Konfiguration, weil die Karte die Flaechen-Segmente ihrer Farbe
        # nach in genau dieser Reihenfolge zeichnet.
        surfaces = [
            surface
            for surface in config.get("surfaces") or []
            if float(surface.get("installed_kwp") or 0.0) > 0
        ]
        urls = [_open_meteo_url(config, surface) for surface in surfaces]
        # FOXhome: hier holte FOXcore je verschiedener URL eine Antwort (_async_cached_json, in der Reihenfolge der Flaechen) und
        # merkte sich die Uhr der aeltesten (_letzte_antwort_mono). Beides steht draussen: antworten[i] gehoert zu surfaces[i]. Eine
        # Ausnahme dort ist ein fehlgeschlagener Abruf; geworfen wird die erste in der Reihenfolge der Flaechen, wie in FOXcore der
        # erste fehlgeschlagene Abruf (_antworten_je_flaeche am Dateiende, mit FOXcores Pruefung auf eine JSON-Struktur).
        responses = _antworten_je_flaeche(antworten, len(surfaces))
        surface_results = [
            _summarize_open_meteo(response, url, config, surface)
            for response, url, surface in zip(responses, urls, surfaces)
        ]

        forecast = _merge_surface_forecasts(surface_results, config, now.isoformat())
        return {
            "config": _public_forecast_config(config),
            "forecast": forecast,
            "forecast_history": {},
            "actual_yesterday": {},
            "actual_today": {},
        }

    # FOXhome: hier stand _async_cached_json (Abruf mit Cache: Mindestalter OPEN_METEO_MIN_FETCH_INTERVAL, das lokale Datum im
    # Schluessel, damit eine um 23:45 geholte Antwort um 00:05 nicht den gestrigen Tag als heute ausweist). Er steht draussen.

    def _api_error_snapshot(self, config: dict[str, Any], err: Exception) -> dict[str, Any]:
        """Keep the last real forecast visible, but mark it as not ok.

        Aufgabe #241: frueher sprang die Prognose bei einem Open-Meteo-Fehler
        auf den Wert einer fremden Integration - unangekuendigt, mit ok=True,
        und in den Cache hinein, den FOXdure und FOXevvc lesen. Jetzt bleiben
        die letzten echten Zahlen stehen (sonst saehe ein Verbraucher "0 kWh
        erwartet" statt "Prognose gerade nicht verfuegbar"), aber ok geht auf
        False - damit meldet binary_sensor.foxcore_solar_forecast_ok den
        Ausfall von selbst -, und api_error/stale sagen, WAS los ist und wie
        alt der Wert ist (fetched_at bleibt bewusst der Zeitpunkt des letzten
        echten Abrufs).
        """
        forecast: dict[str, Any] = dict(self.last_forecast or {})
        forecast["ok"] = False
        forecast["stale"] = bool(self.last_forecast)
        forecast["api_error"] = str(err)
        if not self.last_forecast:
            forecast.setdefault("source", "open-meteo")
            forecast.setdefault("timezone", config.get("timezone") or "Europe/Berlin")
        public_config = _public_forecast_config(config)
        public_config["api_error"] = str(err)
        return {
            "config": public_config,
            "forecast": forecast,
            "forecast_history": {},
            "actual_yesterday": {},
            "actual_today": {},
        }

    def _snapshot(self, jetzt: datetime) -> dict[str, Any]:  # FOXhome: die Zeit des Takts von aussen
        tz = _timezone(self._hass)
        now = _jetzt_in(jetzt, tz)  # FOXhome: FOXcore datetime.now(tz)
        today_date = now.date().isoformat()
        tomorrow_date_iso = (now.date() + timedelta(days=1)).isoformat()

        today_state = _first_state(self._hass, _TODAY_IDS) or _find_state(self._hass, ("solcast", "heute"))
        tomorrow_state = _first_state(self._hass, _TOMORROW_IDS) or _find_state(
            self._hass,
            ("solcast", "morgen"),
        )
        peak_today_state = _first_state(self._hass, _PEAK_TODAY_IDS)
        peak_tomorrow_state = _first_state(self._hass, _PEAK_TOMORROW_IDS)
        power_now_state = _first_state(self._hass, _POWER_NOW_IDS)

        today_hours = _hours_from_state(today_state, tz)
        tomorrow_hours = _hours_from_state(tomorrow_state, tz)
        today = _day_payload(today_state, peak_today_state, today_date, today_hours)
        tomorrow = _day_payload(tomorrow_state, peak_tomorrow_state, tomorrow_date_iso, tomorrow_hours)
        days = [day for day in (today, tomorrow) if day is not None]
        hours = [hour for day in days for hour in day.get("hours", [])]
        ok = bool(days)

        forecast = {
            "ok": ok,
            "source": _source(today_state, tomorrow_state),
            "fetched_at": now.isoformat(),
            "timezone": str(self._hass.config.time_zone or "UTC"),
            "hours": hours,
            "days": days,
            "today": today,
            "tomorrow": tomorrow,
            "total_kwh": round(sum(float(day.get("energy_kwh") or 0.0) for day in days), 3),
        }
        if power_now_state is not None:
            forecast["power_now_w"] = _round(_number(power_now_state.state), 1)
            forecast["power_now_entity"] = power_now_state.entity_id

        return {
            "config": {
                "configured": ok,
                "source": forecast["source"],
                "timezone": forecast["timezone"],
            },
            "forecast": forecast,
            "forecast_history": {},
            "actual_yesterday": {},
            "actual_today": {},
        }

    # ------------------------------------------------------------------
    # #296: DIE PLAN-PROGNOSE - reine Anzeige
    # ------------------------------------------------------------------
    def plan_takt(self, eingang: "PlanRunde") -> dict[str, Any]:  # FOXhome: statt async_plan_forecast, ohne Abruf (PlanRunde)
        """Die Plan-Prognose als eigener Datenblock unter `solar_forecast_plan`.

        VIER UNTERSCHIEDE ZU async_forecast, und jeder hat seinen Grund:

        1. Sie schreibt `last_forecast` NICHT. Das ist der tragende Riegel
           dieser Aufgabe: `last_forecast` ist das Attribut, aus dem jeder
           Entscheidungsweg seine Zahl holt (solar_window.parse_solar_forecast
           fuer FOXdure und FOXplugs, history_collector fuer die
           Prognosegenauigkeit und damit den Lernfaktor). Eine Plan-Instanz
           laesst es ihr Leben lang LEER - selbst wenn jemand sie kuenftig
           faelschlich einem Regelmodul in die Hand gibt, findet das dort
           "keine Prognosedaten" und nicht eine falsche Zahl. Die Richtung ist
           die sichere: keine Daten heisst "Prognose unbekannt", und darauf
           reagiert jedes Modul mit Zurueckhaltung.
        2. Sie bekommt KEIN Anzeige-Totband (#276), auch ihre Heute-Spalte
           nicht (dieselbe Runde, _async_plan_runde). Gruende: plan_zusammenfassung.
        3. Sie faellt NICHT auf den Entitaetenpfad (_snapshot) zurueck. Jener
           liest fremde Solcast-/forecast_solar-Sensoren; die kennen die
           Plan-Flaechen nicht und wuerden die Prognose der HEUTIGEN Anlage
           als "Plan" ausgeben. Ohne brauchbare Plan-Konfiguration ist die
           Antwort "Plan aus", nicht eine fremde Zahl.
        4. Sie legt ihr Ergebnis unter einem EIGENEN Schluessel ab
           (`solar_forecast_plan`). sensor.py's _forecast_day() gräbt fest
           unter "solar_forecast" - der Plan ist von dort aus nicht
           erreichbar, auch nicht versehentlich.
        """
        if not self._plan:
            raise RuntimeError(
                "FOXhome: async_plan_forecast auf der ECHTEN Prognose-Instanz aufgerufen. "
                "Der Plan braucht seine eigene Instanz (plan=True) mit eigenem Cache."
            )
        config = plan_forecast_config(self._entry)
        if not config.get("configured"):
            return {
                CONF_SOLAR_FORECAST_PLAN: _plan_snapshot(
                    config, plan_aus_zusammenfassung(config, takt_s=self._takt_s)
                )
            }
        if config.get("source") != "open_meteo":
            return {
                CONF_SOLAR_FORECAST_PLAN: _plan_snapshot(
                    config,
                    plan_aus_zusammenfassung(config, grund="Plan rechnet nur mit Open-Meteo.", takt_s=self._takt_s),
                )
            }
        try:
            runde = _plan_runde(self, config, self._heute_config(), eingang)  # FOXhome: die Runde ohne Abruf
        except Exception as err:  # noqa: BLE001 - eine Anzeige darf nie den Tick reissen
            _LOGGER.warning("FOXhome Plan-Prognose fehlgeschlagen: %s", err)
            return {
                CONF_SOLAR_FORECAST_PLAN: _plan_snapshot(
                    config,
                    plan_aus_zusammenfassung(
                        config, grund="Open-Meteo nicht erreichbar: %s" % (err,), takt_s=self._takt_s
                    ),
                    api_error=str(err),
                )
            }
        forecast = runde["plan"] if isinstance(runde.get("plan"), dict) else {}
        # Der Stempel wandert MIT DER ZAHL, nicht nur an die Entitaet: wer
        # einen dieser Bloecke irgendwo weiterreicht, traegt die Auflage mit.
        #
        # AUF JEDEN TEILBLOCK, NICHT NUR AUF DEN KOPF - das war ein gemessener
        # Fehler dieser Lieferung (Gegenpruefung 26.09.2026). Der Kopf trug den
        # Merker, die darunterliegenden Bloecke nicht; gemessen gingen 11 von 12
        # Bloecken des Plan-Datenblocks durch solar_window.parse_solar_forecast
        # GLATT HINDURCH - forecast["days"][i], forecast["today"],
        # forecast["surfaces"][i] und die veroeffentlichte Reihe
        # summary["plan_stunden"][i]. Jeder von ihnen traegt eine eigene
        # "hours"-Liste und damit genau die Form, die jene Funktion annimmt.
        # Der Merker gehoert deshalb an die Form ("ein Block mit Stundenkurve").
        forecast = _plan_merker_setzen(forecast)
        # Die Heute-Spalte (26.09.2026) ist eine ANZEIGE-Zahl dieser Instanz: derselbe Merker.
        ist_forecast = _plan_merker_setzen(runde["heute"] or {})
        summary = plan_zusammenfassung(
            forecast,
            ist_forecast,
            config,
            self._lernfaktor(),
            takt_s=self._takt_s,
            # Beide Alter aus DERSELBEN Runde, zur selben Gelegenheit gemessen
            # (_async_plan_runde) - ihr Abstand ist die Kontrolle, nicht der Beleg.
            plan_antwort_alter_s=runde["plan_alter_s"],
            ist_antwort_alter_s=runde["heute_alter_s"],
            ist_grund=runde["heute_grund"],
            runde_abrufe=runde["abrufe"],
            runde_dauer_s=runde["dauer_s"],
        )
        snapshot = _plan_snapshot(config, summary)
        snapshot["forecast"] = forecast
        snapshot["heute_forecast"] = ist_forecast
        return {CONF_SOLAR_FORECAST_PLAN: snapshot}

    def _heute_config(self) -> dict[str, Any]:
        """Die HEUTIGEN Flaechen fuer die Heute-Spalte - nur Konfiguration, keine Zahl.

        Bis zum 26.09.2026 stand hier `_ist_forecast` und las last_forecast der
        ECHTEN Instanz, also einen anderen Abruf. Jetzt kommt nur noch die
        Einstellung, aus genau dem Eintrag und durch genau den Normalisierer,
        den plan_forecast_config fuer ist_installiert_wp ohnehin benutzt -
        gerechnet wird sie in der Plan-Runde (_async_plan_runde, Dateiende).
        Kein Zugriff auf eine andere Instanz, nichts wird geschrieben.
        """
        return _forecast_config(self._entry)


    def _lernfaktor(self) -> dict[str, Any]:
        """Der gemessene Lernfaktor, falls ein Leser verdrahtet ist - NUR Anzeige."""
        if self._lernfaktor_lesen is None:
            return {}
        try:
            roh = self._lernfaktor_lesen()
        except Exception:  # noqa: BLE001 - eine Anzeige darf nie den Tick reissen
            _LOGGER.debug("FOXhome Plan-Prognose: Lernfaktor nicht lesbar", exc_info=True)
            return {}
        return dict(roh) if isinstance(roh, dict) else {}


def should_adopt_forecast_day(
    held: dict[str, Any] | None,
    fresh: dict[str, Any] | None,
    deadband_kwh: float = FORECAST_DISPLAY_DEADBAND_KWH,
) -> bool:
    """Soll die ANGEZEIGTE Tagesprognose auf den frischen Wert wechseln? (#276)

    Rein und ohne Zustand, damit die Regel testbar bleibt. Der Aufrufer haelt
    das zuletzt uebernommene Tages-Dict je Datum.

    Uebernommen wird, wenn
      - noch nichts gehalten wird,
      - der frische Wert ein ANDERES Datum traegt (Tageswechsel - ein
        mitgeschleppter Wert des Vortages waere sonst der Bezugspunkt fuer
        den neuen Tag),
      - eine der beiden Zahlen unbrauchbar ist (dann ist Halten keine
        Verbesserung, sondern Verschleierung),
      - oder die Aenderung mindestens `deadband_kwh` betraegt.

    Bewusst >= und nicht >: bei genau 0,5 kWh Unterschied ist die Aenderung
    gross genug, um sie zu zeigen.
    """
    if not fresh:
        return False
    if not held:
        return True
    if str(held.get("date") or "") != str(fresh.get("date") or ""):
        return True
    held_kwh = _number(held.get("energy_kwh"))
    fresh_kwh = _number(fresh.get("energy_kwh"))
    if held_kwh is None or fresh_kwh is None:
        return True
    return abs(fresh_kwh - held_kwh) >= deadband_kwh


def _timezone(hass: HomeAssistant) -> ZoneInfo:
    try:
        return ZoneInfo(str(hass.config.time_zone or "UTC"))
    except Exception:  # noqa: BLE001
        _LOGGER.debug("Invalid HA timezone %s, falling back to UTC", hass.config.time_zone)
        return ZoneInfo("UTC")


def _forecast_config(entry: ConfigEntry) -> dict[str, Any]:
    raw = entry.options.get(CONF_SOLAR_FORECAST)
    config = raw if isinstance(raw, dict) else {}
    surfaces = []
    for index, item in enumerate(config.get("surfaces") if isinstance(config.get("surfaces"), list) else []):
        if not isinstance(item, dict):
            continue
        installed_kwp = _number(item.get("installed_kwp"))
        if installed_kwp is None:
            installed_wp = _number(item.get("installed_wp"))
            installed_kwp = installed_wp / 1000 if installed_wp is not None else None
        if installed_kwp is None or installed_kwp <= 0:
            continue
        surfaces.append(
            {
                "id": str(item.get("id") or f"surface_{index + 1}"),
                "name": str(item.get("name") or f"PV {index + 1}"),
                "installed_kwp": round(installed_kwp, 4),
                "installed_wp": round(installed_kwp * 1000),
                "tilt": _number(item.get("tilt")) if _number(item.get("tilt")) is not None else 35.0,
                "azimuth": _number(item.get("azimuth")) if _number(item.get("azimuth")) is not None else 0.0,
                # Optional real-world shading window (local hour-of-day) - a
                # surface partially shaded by the building itself (e.g. a
                # facade-mounted module the house's own wall blocks after a
                # certain hour) produces nothing outside this window
                # regardless of what the pure tilt/azimuth irradiance
                # calculation predicts (see _summarize_open_meteo). None
                # means unrestricted on that side - most surfaces have no
                # such shading and shouldn't need to set either field.
                "sun_start_hour": _number(item.get("sun_start_hour")),
                "sun_end_hour": _number(item.get("sun_end_hour")),
                # Purely cosmetic (chart segment color) - never read by any
                # calculation, so no None-vs-0 gotcha here; an empty string
                # just means the frontend picks a palette default.
                "color": str(item.get("color") or "").strip(),
            }
        )
    performance_preset = str(config.get("performance_preset") or "standard")
    preset_factor = {"conservative": 0.75, "standard": 0.82, "good": 0.88}.get(performance_preset, 0.82)
    performance_factor_raw = _number(config.get("performance_factor"))
    # `or` would treat an explicit 0.0 (a legitimate, if unusual, "no PV
    # yield" setting) as falsy and silently substitute the preset default.
    performance_factor = performance_factor_raw if performance_factor_raw is not None else preset_factor
    # FOXhome: der Standort geht auf 0,01 Grad gerundet weiter - an Open-Meteo, in die Anzeige und in den Plan (Plan Baustein 6,
    # Frage 2, angenommen am 02.12.2026). Die eine entschiedene Abweichung; FOXcore schickt sechs Stellen.
    latitude = _auf_001_grad(_number(config.get("latitude")))
    longitude = _auf_001_grad(_number(config.get("longitude")))
    return {
        "source": str(config.get("source") or "open_meteo"),
        "enabled": bool(config.get("enabled", True)),
        "configured": bool(config.get("enabled", True)) and latitude is not None and longitude is not None and bool(surfaces),
        "location_query": str(config.get("location_query") or ""),
        "location_name": str(config.get("location_name") or ""),
        "latitude": latitude,
        "longitude": longitude,
        "timezone": str(config.get("timezone") or "Europe/Berlin"),
        "performance_preset": performance_preset,
        "performance_factor": performance_factor,
        "surfaces": surfaces,
    }


def normalize_forecast_service_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Normalize service data before it is stored in the config entry options."""
    source = str(payload.get("source") or "open_meteo").replace("-", "_")
    surfaces = payload.get("surfaces") if isinstance(payload.get("surfaces"), list) else []
    performance_factor_raw = _number(payload.get("performance_factor"))
    return {
        "source": "open_meteo" if source in {"open_meteo", "openmeteo"} else source,
        "enabled": bool(payload.get("enabled", True)),
        "location_query": str(payload.get("location_query") or ""),
        "location_name": str(payload.get("location_name") or ""),
        "latitude": _number(payload.get("latitude")),
        "longitude": _number(payload.get("longitude")),
        "timezone": str(payload.get("timezone") or "Europe/Berlin"),
        "performance_preset": str(payload.get("performance_preset") or "standard"),
        # See _forecast_config's identical guard - `or 0.82` would silently
        # discard an explicit 0.0.
        "performance_factor": performance_factor_raw if performance_factor_raw is not None else 0.82,
        "surfaces": [surface for surface in surfaces if isinstance(surface, dict)],
    }


def _public_forecast_config(config: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in config.items()
        if key in {
            "source",
            "enabled",
            "configured",
            "location_query",
            "location_name",
            "latitude",
            "longitude",
            "timezone",
            "performance_preset",
            "performance_factor",
            "surfaces",
        }
    }


def _open_meteo_url(config: dict[str, Any], surface: dict[str, Any]) -> str:
    # `or 35` would treat a legitimate flat-mounted surface (tilt=0.0,
    # already resolved by _forecast_config) as falsy and silently send 35°
    # to Open-Meteo instead - same class of bug this file already guards
    # against for performance_factor above.
    tilt = _number(surface.get("tilt"))
    params = {
        "latitude": config.get("latitude"),
        "longitude": config.get("longitude"),
        # Aufgabe #241: hier standen frueher zusaetzlich shortwave_radiation,
        # cloud_cover und temperature_2m. Drei von vier abgerufenen Groessen
        # wurden nie gelesen - sie suggerierten beim Lesen des Codes, dass
        # Wolken und Temperatur einfliessen, und genau dieser Eindruck wurde
        # zu Recht als geraten bemaengelt. (Wolken stecken ohnehin
        # in global_tilted_irradiance drin: derselbe Standort liefert bei
        # 100 % Bewoelkung 26-118 W/m2, wolkenfrei 92-652 W/m2.)
        # diffuse_radiation ist NEU und wird wirklich gebraucht - es traegt
        # den weichen Fensterrand in _summarize_open_meteo.
        "hourly": "global_tilted_irradiance,diffuse_radiation",
        "timezone": config.get("timezone") or "auto",
        # Vier Tage: heute, morgen, uebermorgen, ueberuebermorgen. Kostet
        # KEINEN zusaetzlichen Abruf - es sind nur mehr Zeilen in derselben
        # Antwort, und abgerufen wird ohnehin einmal je Flaeche.
        #
        # Bewusst nicht mehr: Open-Meteo gaebe bis zu 16 Tage her, aber eine
        # Solarprognose hat brauchbare Guete fuer etwa zwei bis drei Tage.
        # Danach naehert sich die Wolkenvorhersage dem langjaehrigen Mittel -
        # die Zahl saehe genauso praezise aus und waere geraten. Tag 3 und 4
        # sind schon Ausblick, nicht Planungsgrundlage; der Fehlbetrag in
        # FOXevvc braucht ohnehin nie mehr als rund 36 Stunden Vorlauf.
        "forecast_days": 4,
        "tilt": round(tilt, 1) if tilt is not None else 35.0,
        "azimuth": round(float(surface.get("azimuth") or 0), 1),
    }
    return f"{OPEN_METEO_URL}?{urlencode(params)}"


# FOXhome: hier stand _async_get_json, der Abruf selbst (aiohttp, 15 s, Accept: application/json). Er steht draussen, mit FOXcores
# Wortlaut der Fehler: "Open-Meteo HTTP <status>: <die ersten 160 Zeichen der Antwort>" ab Status 400, "Open-Meteo nicht erreichbar:
# <Fehler>" bei Netz- und Zeitfehlern; was davon als Ausnahme kommt, reicht der Abruf als Antwort herein. Die Pruefung "Open-Meteo
# lieferte keine JSON-Struktur" steht im Kern (_antworten_je_flaeche am Dateiende), damit jede Antwort sie durchlaeuft.


def _shade_factor(hour_index: int, sun_start_hour: float | None, sun_end_hour: float | None) -> float:
    """Wie viel DIREKTES Licht die Flaeche in dieser Stunde noch sieht.

    Aufgabe #241: bis 21.08.2026 war das eine harte Stufe - ausserhalb des
    konfigurierten Fensters wurde der Ertrag auf 0 gesetzt, unabhaengig von
    der Einstrahlung. Real erzeugt die Anlage aber auch vor 8 und ab 18 Uhr
    weiter (gemessen 0,12 bis 0,70 kWh am Tag, das sind 3,7 bis 8,9 Prozent
    des Tagesertrags), und ein Hausschatten wandert, er schaltet nicht.

    Die ZAHLEN des Betreibers bleiben unangetastet (er hat sie am 16.08.
    bewusst nachjustiert) - nur die Mechanik am Rand wird weich:
      * ganz im Fenster            -> 1.0 (unveraendert)
      * erste und letzte Fensterstunde -> 0.5, der Schatten wandert im Mittel
        zur Stundenmitte durch
      * ausserhalb                 -> 0.0 direktes Licht; der diffuse Anteil
        bleibt (siehe _window_irradiance), denn der Himmel leuchtet auch im
        Schatten
      * gar kein Fenster gesetzt   -> 1.0 ueberall, wie bisher
    """
    if sun_start_hour is None and sun_end_hour is None:
        return 1.0
    if sun_start_hour is not None and hour_index < sun_start_hour:
        return 0.0
    if sun_end_hour is not None and hour_index >= sun_end_hour:
        return 0.0
    if sun_start_hour is not None and hour_index < sun_start_hour + 1:
        return 0.5
    if sun_end_hour is not None and hour_index >= sun_end_hour - 1:
        return 0.5
    return 1.0


def _window_irradiance(
    gti_w_m2: float,
    diffuse_horizontal_w_m2: float | None,
    sky_view_factor: float,
    shade_factor: float,
) -> float:
    """Split the tilted irradiance into direct/diffuse and shade only the direct part.

    Open-Meteo liefert die Diffusstrahlung auf die WAAGERECHTE; auf eine
    geneigte Flaeche faellt davon nur der Himmelsausschnitt, den sie sieht -
    (1 + cos(Neigung)) / 2 unter der ueblichen Annahme eines gleichmaessig
    hellen Himmels. Fuer eine senkrechte Wand ist das die Haelfte.

    Ohne diffuse_radiation (aeltere Antwort, Feld fehlt) faellt die Funktion
    exakt auf das alte Verhalten zurueck: volle Einstrahlung im Fenster,
    nichts ausserhalb. Lieber die alte harte Stufe als eine erfundene Zahl.
    """
    if shade_factor >= 1.0:
        return gti_w_m2
    if diffuse_horizontal_w_m2 is None:
        return gti_w_m2 if shade_factor > 0.0 else 0.0
    # min(): die Diffusstrahlung kann rechnerisch nicht groesser sein als die
    # Gesamtstrahlung auf dieselbe Flaeche - bei sehr flachem Sonnenstand auf
    # eine Wand liegen beide Modelle sonst leicht auseinander.
    diffuse_tilted = min(gti_w_m2, max(0.0, diffuse_horizontal_w_m2) * sky_view_factor)
    direct_tilted = max(0.0, gti_w_m2 - diffuse_tilted)
    return diffuse_tilted + shade_factor * direct_tilted


def _summarize_open_meteo(
    response: dict[str, Any],
    url: str,
    config: dict[str, Any],
    surface: dict[str, Any],
) -> dict[str, Any]:
    hourly = response.get("hourly") if isinstance(response.get("hourly"), dict) else {}
    times = hourly.get("time") if isinstance(hourly.get("time"), list) else []
    irradiance = hourly.get("global_tilted_irradiance") if isinstance(hourly.get("global_tilted_irradiance"), list) else []
    diffuse = hourly.get("diffuse_radiation") if isinstance(hourly.get("diffuse_radiation"), list) else []
    tilt = _number(surface.get("tilt"))
    sky_view_factor = (1.0 + math.cos(math.radians(tilt if tilt is not None else 35.0))) / 2.0
    installed_kwp = float(surface.get("installed_kwp") or 0)
    performance_factor_raw = _number(config.get("performance_factor"))
    # See _forecast_config's identical guard - `or 0.82` would silently
    # discard an explicit 0.0.
    performance_factor = performance_factor_raw if performance_factor_raw is not None else 0.82
    # Real-world shading window (see _forecast_config) - None on either side
    # means unrestricted on that side, i.e. the historical "no window set"
    # behaviour (irradiance alone decides).
    sun_start_hour = _number(surface.get("sun_start_hour"))
    sun_end_hour = _number(surface.get("sun_end_hour"))
    by_day: dict[str, dict[str, Any]] = {}
    hours: list[dict[str, Any]] = []
    for index in range(len(times)):
        if index >= len(irradiance):
            break
        # Open-Meteo stempelt Strahlungsmittel auf das ENDE der gemittelten
        # Stunde ("preceding hour mean"). Am 10.09.2026 nachgemessen, senkrechte
        # Suedwand (FOXhome: Ort und Zeit des Sonnenuntergangs weggelassen - beide
        # verraten den Standort): der Wert bei T20:00 war 11,8 W/m2, obwohl die
        # Sonne vor 20:00 unterging und der Momentanwert 0,0 betrug. Und
        # AVG[08:00] = 22,7 trifft mean(INST 07:00, INST 08:00) = 21,95,
        # nicht mean(INST 08:00, INST 09:00) = 104,9. Ueber den Tag:
        # mittlerer Betrag 13,0 W/m2 rueckwaerts gegen 34,5 vorwaerts.
        #
        # Der BEGINN des Intervalls ist damit der VORHERGEHENDE Zeitstempel
        # der Reihe. Bewusst nicht "timestamp minus eine Stunde": die Reihe
        # fuehrt die Zeitumstellung selbst, eine eigene Subtraktion muesste
        # sie nachbauen - und der 25.10.2026 ist von hier aus nicht testbar
        # (Open-Meteo gibt nur ein Fenster um heute frei).
        #
        # Der allererste Eintrag hat keinen Vorgaenger. Er gehoert in den Tag
        # DAVOR und faellt unten durch den leeren `day` heraus - genau
        # richtig, denn sonst entstuende ein Tageseimer fuer gestern und
        # days[0] waere nicht mehr "heute".
        #
        # Bis zum 10.09.2026 wurde der Stempel als Intervall-ANFANG gelesen.
        # Die Tagessumme blieb davon unberuehrt (eine verschobene Reihe hat
        # dieselbe Summe) - deshalb hat die Treffsicherheitsmessung ueber 60
        # Tage (12,1 % mittlerer Fehlbetrag) den Fehler nicht sehen koennen.
        # Verschoben war der ZEITVERLAUF, und daran haengen die Slotwahl von
        # FOXplugs, "Voll um" und "Ueberschuss ab".
        beginn = str(times[index - 1]) if index else ""
        day = beginn.split("T", 1)[0]
        if not day:
            continue
        hour_label = beginn.split("T", 1)[1][:2] if "T" in beginn else ""
        try:
            hour_index = int(hour_label)
        except ValueError:
            hour_index = 0
        # A surface partially shaded by the building itself (e.g. a
        # facade-mounted module the house's own wall blocks after a certain
        # hour) sees less than the pure tilt/azimuth irradiance calculation
        # predicts - that model has no notion of a real obstruction in the
        # way. Seit #241 daempft das Fenster nur noch den DIREKTEN Anteil,
        # weich am Rand statt als Stufe (siehe _shade_factor).
        watt_m2 = _window_irradiance(
            max(0.0, _number(irradiance[index]) or 0.0),
            _number(diffuse[index]) if index < len(diffuse) else None,
            sky_view_factor,
            _shade_factor(hour_index, sun_start_hour, sun_end_hour),
        )
        forecast_power_w = watt_m2 * installed_kwp * performance_factor
        forecast_energy_kwh = forecast_power_w / 1000
        hours.append(
            {
                "time": beginn,
                "date": day,
                "hour": hour_index,
                "label": f"{hour_index:02d}",
                "energy_kwh": round(forecast_energy_kwh, 3),
                "power_w": round(forecast_power_w),
                "irradiation_kwh_m2": round(watt_m2 / 1000, 3),
            }
        )
        bucket = by_day.setdefault(day, {"date": day, "energy_kwh": 0.0, "peak_power_w": 0.0, "hours": 0})
        bucket["energy_kwh"] += forecast_energy_kwh
        bucket["peak_power_w"] = max(float(bucket["peak_power_w"]), forecast_power_w)
        bucket["hours"] += 1
    days = [
        {
            **item,
            "energy_kwh": round(float(item["energy_kwh"]), 3),
            "peak_power_w": round(float(item["peak_power_w"])),
        }
        for _, item in sorted(by_day.items())
    ]
    return {
        "ok": True,
        "source": "open-meteo",
        "surface": dict(surface),
        "url": url,
        "timezone": response.get("timezone") or config.get("timezone"),
        "utc_offset_seconds": response.get("utc_offset_seconds"),
        "hourly_units": response.get("hourly_units") if isinstance(response.get("hourly_units"), dict) else {},
        "hours": hours,
        "days": days,
    }


def _merge_surface_forecasts(surface_results: list[dict[str, Any]], config: dict[str, Any], fetched_at: str) -> dict[str, Any]:
    by_day: dict[str, dict[str, Any]] = {}
    by_hour: dict[str, dict[str, Any]] = {}
    for result in surface_results:
        for hour in result.get("hours") or []:
            if not isinstance(hour, dict):
                continue
            time_key = str(hour.get("time") or "")
            if not time_key:
                continue
            bucket = by_hour.setdefault(
                time_key,
                {
                    "time": time_key,
                    "date": str(hour.get("date") or ""),
                    "hour": int(hour.get("hour") or 0),
                    "label": str(hour.get("label") or f"{int(hour.get('hour') or 0):02d}"),
                    "energy_kwh": 0.0,
                    "power_w": 0.0,
                    "irradiation_kwh_m2": 0.0,
                },
            )
            bucket["energy_kwh"] += float(hour.get("energy_kwh") or 0.0)
            bucket["power_w"] += float(hour.get("power_w") or 0.0)
            bucket["irradiation_kwh_m2"] = max(float(bucket["irradiation_kwh_m2"]), float(hour.get("irradiation_kwh_m2") or 0.0))
        for day in result.get("days") or []:
            if not isinstance(day, dict):
                continue
            date = str(day.get("date") or "")
            if not date:
                continue
            bucket = by_day.setdefault(date, {"date": date, "energy_kwh": 0.0})
            bucket["energy_kwh"] += float(day.get("energy_kwh") or 0.0)
    # Peak power must come from the combined hourly curve, not the sum of each
    # surface's own peak hour — surfaces with different orientations/tilts
    # reach their individual maximum at different hours of the day.
    peak_by_date: dict[str, float] = {}
    for hour in by_hour.values():
        date = str(hour["date"])
        peak_by_date[date] = max(peak_by_date.get(date, 0.0), float(hour["power_w"]))
    hours = [
        {
            **hour,
            "energy_kwh": round(float(hour["energy_kwh"]), 3),
            "power_w": round(float(hour["power_w"])),
            "irradiation_kwh_m2": round(float(hour["irradiation_kwh_m2"]), 3),
        }
        for _, hour in sorted(by_hour.items())
    ]
    days = [
        {
            **day,
            "energy_kwh": round(float(day["energy_kwh"]), 3),
            "peak_power_w": round(peak_by_date.get(day["date"], 0.0)),
            # Match the shape of the native-HA-entity fallback (_day_payload)
            # so sensor.py's attrs_fn (and the dashboard card's hourly bar
            # chart) see a real per-hour list here, not just a count.
            "hours": [hour for hour in hours if hour.get("date") == day["date"]],
            # Per-surface breakdown for THIS day only, for the dashboard
            # card's optional per-surface chart coloring - kept minimal
            # (hour + energy_kwh only, not the full hour dict) to stay well
            # under the recorder's attribute-size limit (see
            # feedback_foxcore_price_now_points_bounds). Single-surface
            # installs still get this (a one-entry list), harmless either
            # way - the frontend only switches to segmented bars once more
            # than one surface actually contributed non-zero energy.
            "surfaces": [
                {
                    "id": str((result.get("surface") or {}).get("id") or ""),
                    "name": str((result.get("surface") or {}).get("name") or ""),
                    "color": str((result.get("surface") or {}).get("color") or ""),
                    "hours": [
                        {"hour": hour.get("hour"), "energy_kwh": round(float(hour.get("energy_kwh") or 0.0), 3)}
                        for hour in (result.get("hours") or [])
                        if hour.get("date") == day["date"]
                    ],
                }
                for result in surface_results
            ],
        }
        for _, day in sorted(by_day.items())
    ]
    return {
        "ok": bool(days),
        "source": "open-meteo",
        "fetched_at": fetched_at,
        "timezone": config.get("timezone") or "Europe/Berlin",
        "surface_count": len(surface_results),
        "surfaces": surface_results,
        "hours": hours,
        "days": days,
        "today": days[0] if days else None,
        "tomorrow": days[1] if len(days) > 1 else None,
        # days[2]/days[3] lagen bisher namenlos in der Liste - abgerufen,
        # aber nirgends erreichbar. Der Alt-Pfad fuer HA-Entitaeten
        # (_snapshot) kann nur heute/morgen liefern, dort bleiben beide
        # schlicht None und die zugehoerigen Sensoren leer.
        "day_after_tomorrow": days[2] if len(days) > 2 else None,
        "in_three_days": days[3] if len(days) > 3 else None,
        "total_kwh": round(sum(float(day.get("energy_kwh") or 0.0) for day in days), 3),
    }


def _first_state(hass: HomeAssistant, entity_ids: Iterable[str]) -> State | None:
    for entity_id in entity_ids:
        state = hass.states.get(entity_id)
        if _usable_state(state):
            return state
    return None


def _find_state(hass: HomeAssistant, tokens: tuple[str, ...]) -> State | None:
    for state in hass.states.async_all("sensor"):
        if state.entity_id.startswith("sensor.foxcore_") or not _usable_state(state):
            continue
        haystack = f"{state.entity_id} {state.attributes.get('friendly_name', '')}".lower()
        if all(token in haystack for token in tokens):
            return state
    return None


def _usable_state(state: State | None) -> bool:
    if state is None:
        return False
    return str(state.state).strip().lower() not in {"", "unknown", "unavailable", "none", "null"}


def _source(*states: State | None) -> str:
    for state in states:
        if state is None:
            continue
        if "solcast" in state.entity_id:
            return "homeassistant_solcast"
        if "energy_production" in state.entity_id:
            return "homeassistant_solar_forecast"
    return "homeassistant"


def _number(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    try:
        text = str(value).strip().replace(",", ".")
        if text.lower() in {"", "unknown", "unavailable", "none", "null"}:
            return None
        return float(text)
    except (TypeError, ValueError):
        return None


def _round(value: Any, digits: int = 3) -> float | None:
    number = _number(value)
    return None if number is None else round(number, digits)


def _parse_datetime(value: Any, tz: ZoneInfo) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=tz)
    return parsed.astimezone(tz)


def _hours_from_state(state: State | None, tz: ZoneInfo) -> list[dict[str, Any]]:
    if state is None:
        return []
    raw = state.attributes.get("detailedHourly") or state.attributes.get("detailedForecast") or state.attributes.get("hours")
    if not isinstance(raw, list):
        return []
    buckets: dict[tuple[str, int], dict[str, Any]] = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        start = _parse_datetime(item.get("period_start") or item.get("time") or item.get("datetime"), tz)
        if start is None:
            hour_number = _number(item.get("hour"))
            date = str(item.get("date") or "").strip()
            if hour_number is None or not date:
                continue
            hour = max(0, min(23, int(hour_number)))
            time_text = f"{date}T{hour:02d}:00:00"
        else:
            date = start.date().isoformat()
            hour = start.hour
            time_text = start.isoformat()
        energy = _number(
            item.get("pv_estimate")
            if item.get("pv_estimate") is not None
            else item.get("energy_kwh")
            if item.get("energy_kwh") is not None
            else item.get("energy")
            if item.get("energy") is not None
            else item.get("generated_kwh")
        )
        if energy is None:
            continue
        key = (date, hour)
        bucket = buckets.setdefault(
            key,
            {
                "time": time_text,
                "date": date,
                "hour": hour,
                "label": f"{hour:02d}",
                "energy_kwh": 0.0,
                "power_w": 0.0,
            },
        )
        bucket["energy_kwh"] += max(0.0, energy)
    result: list[dict[str, Any]] = []
    for item in sorted(buckets.values(), key=lambda row: (row["date"], row["hour"])):
        energy = round(float(item["energy_kwh"]), 3)
        result.append(
            {
                **item,
                "energy_kwh": energy,
                "power_w": round(energy * 1000),
            }
        )
    return result


def _day_payload(
    state: State | None,
    peak_state: State | None,
    date: str,
    hours: list[dict[str, Any]],
) -> dict[str, Any] | None:
    if state is None:
        return None
    energy = _round(state.state, 3)
    if energy is None:
        return None
    attrs = state.attributes
    peak = _round(peak_state.state if peak_state is not None else attrs.get("peak_power_w"), 1)
    payload: dict[str, Any] = {
        "date": date,
        "energy_kwh": energy,
        "hours": [hour for hour in hours if hour.get("date") == date],
        "source_entity": state.entity_id,
    }
    if peak is not None:
        payload["peak_power_w"] = peak
    if "estimate10" in attrs:
        payload["estimate10_kwh"] = _round(attrs.get("estimate10"), 3)
    if "estimate90" in attrs:
        payload["estimate90_kwh"] = _round(attrs.get("estimate90"), 3)
    return payload


# Lernfenster und Riegel fuer die Leistungskorrektur (Punkt 5, Stufe A).
# 14 Tage wie beim gelernten VERBRAUCHSprofil - dieselbe Zahl mit Absicht,
# nicht zufaellig dieselbe (DEFAULT_CONSUMPTION_PROFILE_LOOKBACK_DAYS).
LERN_FENSTER_TAGE = 14
LERN_MINDESTTAGE = 7
# Eine Korrektur ausserhalb dieser Grenzen ist kein Lernerfolg, sondern ein
# Hinweis auf einen Fehler woanders (falsche kWp, tote Strings, ein Fenster,
# das im Winter nicht mehr passt). Sie wird dann GEMELDET, nicht angewandt.
LERN_UNTERGRENZE = 0.70
LERN_OBERGRENZE = 1.30


def _ortszeit(wann: datetime, zeitzone: str) -> datetime:
    """Ortszeit ohne homeassistant.util.dt.

    dt_util ist in dieser Datei nicht importiert, und ein Import ganz oben
    verschoebe die drei Anker, die auf :636, :655 und :677 zeigen. ZoneInfo
    liegt ohnehin schon an (Zeile 13).
    """
    try:
        return wann.astimezone(ZoneInfo(zeitzone))
    except Exception:  # noqa: BLE001 - eine unbekannte Zone darf nicht das Lernen killen
        return wann


def lerne_leistungskorrektur(
    tage: list[dict[str, Any]],
    gueltig_ab: datetime | None,
    now: datetime,
    *,
    fenster_tage: int = LERN_FENSTER_TAGE,
    mindesttage: int = LERN_MINDESTTAGE,
    zeitzone: str = "Europe/Berlin",
) -> dict[str, Any]:
    """Wie weit liegt die Prognose neben der Wirklichkeit? - NUR ANZEIGE.

    ENTSCHEIDUNG 10.09.2026: erst anzeigen. Diese
    Funktion aendert NICHTS an der Prognose. Sie rechnet aus, welcher
    Leistungsfaktor die letzten Tage getroffen haette, und laesst den
    Betreiber zwei Wochen zusehen, wohin die Zahl laeuft. Ein Regler, der
    still wirkt, bevor jemand ihn verstanden hat, ist in diesem Haus
    ausdruecklich nicht erwuenscht.

    DER STICHTAG IST DER KERN DIESER FUNKTION
    `gueltig_ab` ist die letzte Aenderung der PROGNOSE-Einstellung, seit
    11.09.2026 ein eigener Stempel (prognose_stichtag, am Dateiende).
    Tage DAVOR werden verworfen. Ohne das mittelte die Korrektur ueber eine
    Einstellungsaenderung hinweg und wuerde die alte Einstellung noch Wochen
    lang mitschleppen: am 10.09.2026 wurden binnen zwei Stunden der
    Stundenversatz behoben (13:11) UND vier Schattenfenster samt
    Leistungsfaktor neu gesetzt (14:42). Die 20 Tage davor sagen ueber die
    neue Einstellung NICHTS - sie ergaeben 0,949, gemessen an einer Prognose,
    die es nicht mehr gibt.

    Die Buchfuehrung selbst ist nicht neu: `solar_forecast_daily` fuehrt seit
    dem 21.08.2026 Prognose und Wirklichkeit je Tag, gefuellt von
    history_collector.py:563-583. Gerechnet hat daraus bis heute niemand
    etwas.

    Rueckgabe - `korrektur` ist None, solange zu wenige Tage vorliegen:
      korrektur          Wirklichkeit / Prognose ueber das Fenster
      vorschlag_faktor   was `performance_factor` waere - NICHT gesetzt
      tage / prognose_kwh / wirklich_kwh   worauf die Zahl ruht
      gilt_ab            der Stichtag, ab dem gezaehlt wurde
      im_rahmen          liegt die Korrektur zwischen 0,70 und 1,30?
      wirkt              IMMER False, solange der Betreiber nicht freigibt
    """
    raus: dict[str, Any] = {
        "korrektur": None, "vorschlag_faktor": None, "tage": 0,
        "prognose_kwh": 0.0, "wirklich_kwh": 0.0,
        "gilt_ab": gueltig_ab.isoformat() if gueltig_ab else None,
        "im_rahmen": None, "wirkt": False,
    }
    grenze = (now - timedelta(days=fenster_tage)).date()
    brauchbar = []
    for zeile in tage or []:
        if not isinstance(zeile, dict):
            continue
        p = _number(zeile.get("forecast_kwh"))
        w = _number(zeile.get("actual_kwh"))
        if p is None or w is None or p <= 0.0:
            continue
        try:
            tag = datetime.fromisoformat(str(zeile.get("date"))).date()
        except (TypeError, ValueError):
            continue
        if tag < grenze:
            continue
        # Der Stichtag zaehlt TAGESWEISE: ein Tag, an dem mitten drin
        # umgestellt wurde, ist zur Haelfte alt und zur Haelfte neu - er
        # faellt ganz heraus, nicht halb hinein.
        if gueltig_ab is not None and tag <= _ortszeit(gueltig_ab, zeitzone).date():
            continue
        brauchbar.append((p, w))

    raus["tage"] = len(brauchbar)
    if len(brauchbar) < mindesttage:
        return raus
    sp = sum(p for p, _w in brauchbar)
    sw = sum(w for _p, w in brauchbar)
    if sp <= 0.0:
        return raus
    k = sw / sp
    raus["prognose_kwh"] = round(sp, 2)
    raus["wirklich_kwh"] = round(sw, 2)
    raus["korrektur"] = round(k, 3)
    raus["im_rahmen"] = bool(LERN_UNTERGRENZE <= k <= LERN_OBERGRENZE)
    return raus


# ----------------------------------------------------------------------
# DER STICHTAG DES LERNFAKTORS - ein eigener Stempel (11.09.2026)
#
# Bis zum 11.09.2026 zaehlte lerne_leistungskorrektur ab entry.modified_at.
# Den setzt Home Assistant aber bei JEDER Aenderung am FOXcore-Eintrag, und in
# diesen einen Eintrag schreiben 24 Stellen aus allen Modulen: jeder Schalter,
# jede Zahl, jede Auswahl von FOXdure, FOXplugs, FOXevvc, Dynergie und Wallbox.
# Jede Einstellung irgendwo haette den Lernfaktor wieder auf null gesetzt;
# gemeint war nur die Prognose-Einstellung (docs/befund_foxplugs_2026-09-10.md,
# Befund F). Repariert ab 11.09.2026.
#
# Jetzt fuehrt der Prognose-Dienst seinen eigenen Stempel. Nur er setzt ihn,
# und nur, wenn sich die Einstellung WIRKLICH aendert.
PROGNOSE_STICHTAG_OPTION = "solar_forecast_geaendert_at"


def prognose_stichtag_fortschreiben(
    alte_options: dict[str, Any] | None, neue_options: dict[str, Any], now: datetime
) -> dict[str, Any]:
    """Die Optionen, die foxcore.set_solar_forecast wirklich schreibt.

    Der Dienst setzt die normalisierte Prognose-Einstellung wie bisher per
    options[CONF_SOLAR_FORECAST] = normalize(...) - die Bauform, die der Riegel
    D18 (tests/test_dienstschemata.py) als die sicherste fuehrt und die er
    erkennt. Erst beim Schreiben vergleicht diese Funktion mit dem ALTEN
    Eintrag: hat sich die Prognose-Einstellung geaendert, rueckt der Stichtag
    vor. Wer dieselben Werte noch einmal speichert, laesst ihn stehen - sonst
    kostete jeder Druck auf "Speichern" im Setup die gesammelten Tage.
    """
    neu = dict(neue_options or {})
    if (alte_options or {}).get(CONF_SOLAR_FORECAST) != neu.get(CONF_SOLAR_FORECAST):
        neu[PROGNOSE_STICHTAG_OPTION] = now.isoformat()
    return neu


def prognose_stichtag(options: dict[str, Any] | None, ersatz: datetime | None) -> datetime | None:
    """Ab wann der Lernfaktor zaehlt: der eigene Stempel, sonst `ersatz`.

    Der Aufrufer gibt entry.modified_at als Ersatz. Der liegt nie VOR der
    letzten Prognose-Aenderung (die hat den Eintrag ja selbst geaendert),
    sondern hoechstens danach. Im schlimmsten Fall zaehlen also weniger
    Tage - nie Tage einer alten Einstellung. Ein unlesbarer Stempel faellt
    aus demselben Grund auf den Ersatz zurueck, nicht auf "kein Stichtag".
    """
    roh = (options or {}).get(PROGNOSE_STICHTAG_OPTION)
    if isinstance(roh, str) and roh:
        try:
            wann = datetime.fromisoformat(roh)
        except ValueError:
            return ersatz
        return wann if wann.tzinfo else wann.replace(tzinfo=timezone.utc)
    return ersatz


# FOXhome: hier stand prognose_stichtag_nachtragen(hass, entry). Es schrieb einmal beim Start den Stichtag aus entry.modified_at in den
# Eintrag (hass.config_entries.async_update_entry) - ein Schreiben in HA, das nicht in den Kern gehoert. FOXhome uebernimmt den Stempel
# mit den Einstellungen einmal aus FOXcore (Plan Baustein 6, Frage 3); fehlt er dort, gilt prognose_stichtag mit dem Ersatz.


# ======================================================================
# #296 - DIE PLAN-PROGNOSE ("was braechte die geplante Erweiterung")
#
# ANLASS (25.09.2026): schon jetzt je Tag sehen, was die Erweiterung braechte, als eigene Anzeige;
# mehr Zeitraum braucht es nicht, die 4 Tage reichen - also keine zweite
# Datenquelle, kein typisches Wetterjahr, dieselben vier Tage wie die echte
# Prognose.
#
# DIE HAERTESTE AUFLAGE DES AUFTRAGS: die Planzahl darf KEINE Entscheidung
# beeinflussen - nicht FOXdures Speicherladen, nicht die
# Ueberschussrechnung, nicht FOXevvc, nicht die Wallbox. Sie ist reine
# Anzeige. Das ist an vier Stellen verriegelt, und keine davon ist ein
# Kommentar:
#
#   R1  Die Plan-Instanz schreibt `last_forecast` NIE (async_forecast bricht
#       auf einer Plan-Instanz ab, async_plan_forecast schreibt es nicht).
#       `last_forecast` ist das EINE Attribut, aus dem jeder Regelweg seine
#       Zahl holt. Es bleibt leer, und "leer" heisst ueberall im Projekt
#       "keine Prognosedaten" - nicht "0 kWh erwartet".
#   R2  solar_window.pruefe_entscheidungsquelle weist eine Quelle mit
#       nur_anzeige=True ab, und parse_solar_forecast ist die EINZIGE Tuer,
#       durch die FOXdure und FOXplugs an die Stundenkurve kommen. Der Riegel
#       sitzt damit da, wo die Entscheidung ihre Zahl HOLT, nicht da, wo man
#       sie vermutet.
#   R3  Der Plan liegt unter einem eigenen Datenschluessel
#       (CONF_SOLAR_FORECAST_PLAN) an einem eigenen Coordinator.
#       sensor.py's _forecast_day() graebt fest unter "solar_forecast" - der
#       Plan ist von dort aus nicht erreichbar.
#   R4  Kein Plan-Melder traegt device_class ENERGY mit state_class TOTAL.
#       Genau dieses Paar ist es, was eine Entitaet im
#       HA-Energie-Dashboard als Solarquelle auswaehlbar macht; ohne es
#       kann die Planzahl dort nicht in eine Bilanz geraten.
#
# UND KEINE RICHTUNG ZWISCHEN DEN BEIDEN INSTANZEN (seit 26.09.2026). Bis
# dahin gab es genau eine erlaubte: der Plan las die ROHE Kurve der echten
# Prognose fuer seine Ist-Spalte. Das war ein ANDERER Abruf (echte Prognose:
# Takt 900 s, Antwort-Cache 1800 s; Plan: Takt 3600 s) - abgeleitet rund 83 %
# der Zeit stammten Plan und Ist aus verschiedenen Open-Meteo-Abrufen, und die
# Differenz "Plan gegen heute" trug dann einen Modelllaufwechsel mit.
# Entscheidung fuer Weg A: die Plan-Instanz rechnet die Heute-Spalte in
# IHRER EIGENEN Abrufrunde mit (_async_plan_runde, unten). Seitdem liest der
# Plan von der echten Instanz gar nichts mehr - er haelt nicht einmal einen
# Verweis auf sie -, und die echte liest den Plan weiterhin nie. Den
# Lernfaktor liest er ueber lernfaktor_lesen aus FOXdure, nur zur Anzeige.
# Den Antwort-Cache der echten Instanz teilt der Plan NICHT (Abweichung vom
# Auftragspunkt 3 der Erstlieferung): ein geteilter Cache machte die FRISCHE
# der echten Prognose davon abhaengig, wann der Plan zuletzt geholt hat.
# ======================================================================

CONF_SOLAR_FORECAST_PLAN = "solar_forecast_plan"
SERVICE_SET_SOLAR_FORECAST_PLAN = "set_solar_forecast_plan"

# Der Schluessel, an dem ein Block mit Stundenkurve zu erkennen ist - dieselbe
# Bedingung, auf die solar_window.parse_solar_forecast prueft. Bewusst EIN Name
# an EINER Stelle: der Merker muss genau dort sitzen, wo jene Funktion zugreift.
PLAN_KURVEN_SCHLUESSEL = "hours"

# Was die Ist-Spalte des Plans seit dem 26.09.2026 IST - als Wert an jedem
# Plan-Block (summary["ist_quelle"]), damit die Anzeige es nicht aus dem
# Feldnamen raten muss: "die heutigen Flaechen, in derselben Abrufrunde wie der
# Plan gerechnet". Begruendung und Bauform: _async_plan_runde.
PLAN_HEUTE_QUELLE = "gleicher_abruf"


def _plan_merker_setzen(knoten: Any) -> Any:
    """Setzt `nur_anzeige`/`plan` auf JEDEN Teilblock, der eine Stundenkurve traegt.

    DIE FRAGE, DIE DAS BEANTWORTET: `pruefe_entscheidungsquelle` hat zwei
    Pruefungen, und die zweite ist die auf den Merker IN DER NUTZLAST - fuer den
    Fall, dass ein Block irgendwo weitergereicht wird und in einem Objekt landet,
    das selbst nicht als Plan gilt. Diese Pruefung ist nur so weit wirksam, wie
    der Merker auch an dem Block steht, der tatsaechlich weiterreist.

    GEMESSEN (Gegenpruefung 26.09.2026): mit dem Merker nur am Kopf gingen 11 von
    12 Bloecken des Plan-Datenblocks durch parse_solar_forecast hindurch, darunter
    die veroeffentlichte Reihe plan_stunden[i] (31,05 kWh gegen 12,01 kWh der
    echten Quelle in derselben Fixtur) und die Flaechenkurven forecast.surfaces[i].

    WARUM AN DER FORM UND NICHT AN EINER NAMENSLISTE: eine Liste von Schluesseln
    ("days", "today", "surfaces", "plan_stunden") waere beim naechsten Umbau der
    Struktur unvollstaendig, ohne dass etwas rot wird - genau die Bauform, aus
    der dieser Befund entstanden ist. Die Bedingung hier ist dieselbe, auf die
    der Riegel prueft: ein dict mit einer Liste unter "hours".

    Arbeitet auf KOPIEN und veraendert die hereingegebene Struktur nicht: die
    rohen Antworten liegen im Antwort-Cache, und ein Merker, der dort hineinsickert,
    waere ein Merker in einem Cache, den die naechste Rechnung wieder liest.
    """
    if isinstance(knoten, dict):
        kopie = {schluessel: _plan_merker_setzen(wert) for schluessel, wert in knoten.items()}
        if isinstance(knoten.get(PLAN_KURVEN_SCHLUESSEL), list):
            kopie["nur_anzeige"] = True
            kopie["plan"] = True
        return kopie
    if isinstance(knoten, list):
        return [_plan_merker_setzen(eintrag) for eintrag in knoten]
    return knoten


def plan_bloecke_mit_kurve(knoten: Any, pfad: str = "") -> list[tuple[str, dict[str, Any]]]:
    """Jeder Teilblock unter `knoten`, der eine Stundenkurve traegt, mit seinem Pfad.

    Fuer die Zusicherung, die den BEFUND festhaelt und nicht nur seinen Anlassfall:
    tests/test_prognose_plan.py laeuft damit den ganzen veroeffentlichten Block ab
    und verlangt, dass parse_solar_forecast JEDEN dieser Bloecke abweist. Waechst
    die Struktur um eine Ebene, waechst die Zusicherung mit - sie zaehlt nicht
    Namen, sie sucht die Form.
    """
    treffer: list[tuple[str, dict[str, Any]]] = []
    if isinstance(knoten, dict):
        if isinstance(knoten.get(PLAN_KURVEN_SCHLUESSEL), list) and knoten[PLAN_KURVEN_SCHLUESSEL]:
            treffer.append((pfad or ".", knoten))
        for schluessel, wert in knoten.items():
            treffer.extend(plan_bloecke_mit_kurve(wert, "%s.%s" % (pfad, schluessel)))
    elif isinstance(knoten, list):
        for index, eintrag in enumerate(knoten):
            treffer.extend(plan_bloecke_mit_kurve(eintrag, "%s[%d]" % (pfad, index)))
    return treffer
# Eigener Stichtag-Stempel, aus demselben Grund wie PROGNOSE_STICHTAG_OPTION
# oben: in den EINEN Config-Entry schreiben 24 Stellen aus allen Modulen.
PLAN_STICHTAG_OPTION = "solar_forecast_plan_geaendert_at"

# Wie weit duerfen die beiden ANTWORTEN auseinanderliegen, damit die Differenz
# als reiner Flaecheneffekt gelten darf?
#
# HIER STAND 1800.0 UND DAS WAR EIN GEMESSENER FEHLER (Gegenpruefung
# 26.09.2026). Die alte Begruendung lautete, 1800 s = OPEN_METEO_MIN_FETCH_
# INTERVAL sei "genau das Fenster, innerhalb dessen beide Seiten dieselbe
# Antwort gesehen haben KOENNTEN". Zwei Dinge daran waren falsch:
#
#   1. Gemessen wurde nicht das Alter der Antworten, sondern der Abstand der
#      TICKS (forecast["fetched_at"]). Der ist strukturell kleiner als der
#      laengere der beiden Takte und lag damit IMMER unter der Schwelle -
#      vergleichbar konnte im Normalbetrieb nicht False werden. Begruendung und
#      Messung stehen an HomeAssistantSolarForecast.antwort_alter_s().
#   2. Eine Schwelle, die GLEICH dem Cache-Fenster ist, kann eine bis zum Rand
#      dieses Fensters veraltete Antwort per Konstruktion nicht sehen. Genau
#      dieser Fall wurde gefahren: Ist-Antwort 1700 s alt, vergleichbar True,
#      84 % Fehler in der angezeigten Differenz.
#
# JETZT: gemessen wird der Abstand der beiden Antworten (antwort_versatz_s), und
# die Schwelle ist DEUTLICH KLEINER als das Cache-Fenster. 300 s ist gewaehlt,
# weil zwei Seiten, die beide frisch geholt haben, Sekunden auseinanderliegen
# (plus HTTP-Laufzeit) - ein Abstand von Minuten entsteht nur, wenn eine Seite
# aus dem Cache bedient wird, und dann duerfen die beiden Seiten einen
# Modelllaufwechsel zwischen sich haben.
#
# WAS DIESE ZAHL NICHT KANN, und das steht ausdruecklich hier: sie BEWEIST
# keinen gemeinsamen Modelllauf. Open-Meteo nennt seinen Lauf in der Antwort
# nicht; ein Zeitabstand ist ein Indiz, kein Beleg. Deshalb sagt die Karte im
# bejahenden Fall den GEMESSENEN Abstand und nicht mehr "die Differenz kommt
# allein von den Flaechen" als Tatsache.
PLAN_VERGLEICH_MAX_VERSATZ_S = 300.0


class _PlanEintrag:
    """Ein Eintrag-Doppel, das `_forecast_config` die PLANGRUPPE vorlegt.

    WARUM SO UND NICHT MIT EINER ZWEITEN NORMALISIERUNG: `_forecast_config`
    ist die Stelle, die wp->kwp rechnet, Flaechen ohne Leistung verwirft,
    tilt/azimuth vorbelegt und `configured` entscheidet. Eine zweite Fassung
    davon fuer den Plan waere genau die Doppelung, an der die beiden Zahlen
    irgendwann auseinanderlaufen - und dann waere der Vergleich, um den es in
    dieser Aufgabe geht, wertlos. Der Plan geht deshalb durch DENSELBEN
    Normalisierer; vorgelegt bekommt er nur andere Flaechen.
    """

    def __init__(self, options: dict[str, Any]) -> None:
        self.options = options


def plan_forecast_config(entry: ConfigEntry) -> dict[str, Any]:
    """Die aufgeloeste PLAN-Konfiguration: echte Einstellung, andere Flaechen.

    EIN PLAN DARF SICH NUR IN DEN FLAECHEN UNTERSCHEIDEN. Sonst vergleicht der
    Betreiber zwei Dinge zugleich und weiss am Ende nicht, ob die Differenz von
    den neuen Modulen kommt oder von einem anderen Leistungsfaktor. Aus der
    Plangruppe kommen deshalb GENAU ZWEI Dinge:

      * `surfaces` - der Gegenstand der Aufgabe.
      * `enabled`  - der eigene Schalter. Begruendung fuer die Ausnahme: ohne
        ihn liesse sich der Plan nur durch Loeschen seiner Flaechen
        abschalten, und genau dieser Ersatzweg ("Feld leeren statt loeschen")
        ist der gemessene Fehler des echten Setups, den die Plan-Seite nicht
        erben darf.

    Alles andere - Standort, Zeitzone, Quelle, performance_factor/-preset -
    kommt aus der ECHTEN Gruppe, auch wenn in der Plangruppe etwas anderes
    stuende. Der Dienst nimmt diese Felder gar nicht erst an; dieser Vorrang
    hier ist der zweite Riegel dagegen (etwa gegen eine von Hand editierte
    .storage-Datei).

    UND-VERKNUEPFUNG von `enabled`: ist die ECHTE Prognose aus, ist auch der
    Plan aus. Er ist ein Vergleich gegen sie; ohne sie gibt es nichts zu
    vergleichen, und der Standort, aus dem der Plan rechnet, kommt ohnehin von
    dort. Die Richtung ist die erlaubte (echt -> plan).
    """
    echt_raw = entry.options.get(CONF_SOLAR_FORECAST) if hasattr(entry, "options") else None
    echt_raw = dict(echt_raw) if isinstance(echt_raw, dict) else {}
    plan_raw = entry.options.get(CONF_SOLAR_FORECAST_PLAN) if hasattr(entry, "options") else None
    plan_raw = plan_raw if isinstance(plan_raw, dict) else {}
    plan_flaechen = plan_raw.get("surfaces") if isinstance(plan_raw.get("surfaces"), list) else []
    zusammen = dict(echt_raw)
    zusammen["surfaces"] = plan_flaechen
    zusammen["enabled"] = bool(plan_raw.get("enabled", True)) and bool(echt_raw.get("enabled", True))
    config = _forecast_config(_PlanEintrag({CONF_SOLAR_FORECAST: zusammen}))
    config["plan"] = True
    config["nur_anzeige"] = True
    # Der Stichtag der PLAN-Einstellung (nicht der der echten).
    config["plan_geaendert_at"] = str((entry.options or {}).get(PLAN_STICHTAG_OPTION) or "")
    # Der Fingerabdruck der GESPEICHERTEN Plan-Flaechen. Die Karte schickt ihn
    # beim Speichern zurueck; stimmt er nicht, war ihr Formular aus einem
    # anderen Stand gebaut - siehe plan_flaechen_stempel.
    config["basis_stempel"] = plan_flaechen_stempel(plan_flaechen)
    # Was die echte Anlage heute hat - damit die Anzeige "3400 -> 9400 Wp"
    # sagen kann, ohne zwei Sensoren zusammenrechnen zu muessen.
    config["ist_installiert_wp"] = _summe_wp(_forecast_config(entry).get("surfaces"))
    config["installiert_wp"] = _summe_wp(config.get("surfaces"))
    return config


def _summe_wp(surfaces: Any) -> float:
    summe = 0.0
    for item in surfaces if isinstance(surfaces, list) else []:
        if not isinstance(item, dict):
            continue
        wp = _number(item.get("installed_wp"))
        if wp is None:
            kwp = _number(item.get("installed_kwp"))
            wp = kwp * 1000 if kwp is not None else None
        if wp is not None:
            summe += wp
    return round(summe, 1)


def plan_flaechen_stempel(surfaces: Any) -> str:
    """Ein Fingerabdruck der gespeicherten Plan-Flaechen - die URSACHE, an der
    "der Bediener will weniger" von "das Formular ist unvollstaendig geladen"
    zu trennen ist.

    DER GEMESSENE FEHLER, DEN DAS VERMEIDET (25.09.2026, echtes Setup): im
    Solar-Setup gibt es keinen Loeschknopf. Wer eine Flaeche entfernen will,
    leert ihr Wp-Feld - und laeuft in den Riegel #237: "Abgebrochen: Backend
    kennt 4 Flaechen, das Formular nur 3. Seite neu laden." Der Riegel ist
    absichtlich gebaut (ein Laptop zeigte 2 von 4 Flaechen), aber er
    entscheidet am ZAEHLERSTAND - und der ist bei "gewollt entfernt" und bei
    "halb geladen" derselbe. Sein Rat "Seite neu laden" holt den geloeschten
    Wert zurueck.
    #
    ZAEHLEN KANN DIESE FRAGE NICHT BEANTWORTEN, DIE HERKUNFT SCHON: ein
    Formular, das aus dem JETZT gespeicherten Stand gebaut wurde, schickt
    dessen Stempel mit. Passt er, ist eine kuerzere Liste eine Entfernung -
    auch eine auf null (dann greift der Mindestlaengen-Riegel des Dienstes,
    nicht dieser). Passt er nicht, war das Formular aus einem anderen Stand
    gebaut und wird abgewiesen, egal wie viele Flaechen drinstehen. Auch eine
    LAENGERE Liste aus einem alten Stand faellt damit auf - der Zaehlerstand
    haette sie durchgelassen.
    #
    Bewusst lesbar und ohne hashlib: der Stempel steht als Attribut an der
    Entitaet, und wer dort "3|plan_1=2500@90.0/0.0;..." liest, sieht sofort,
    worauf er sich bezieht. Ein Hash haette nur verschleiert.
    """
    teile: list[str] = []
    for index, item in enumerate(surfaces if isinstance(surfaces, list) else []):
        if not isinstance(item, dict):
            continue
        wp = _number(item.get("installed_wp"))
        if wp is None:
            kwp = _number(item.get("installed_kwp"))
            wp = kwp * 1000 if kwp is not None else None
        teile.append(
            "%s=%s@%s/%s"
            % (
                str(item.get("id") or "surface_%d" % (index + 1)),
                "-" if wp is None else round(float(wp)),
                _number(item.get("tilt")),
                _number(item.get("azimuth")),
            )
        )
    return "%d|%s" % (len(teile), ";".join(teile))


def _plan_snapshot(
    config: dict[str, Any], summary: dict[str, Any], api_error: str | None = None
) -> dict[str, Any]:
    """Die Huelle des Plan-Datenblocks. `forecast` traegt der Aufrufer nach."""
    public = _public_forecast_config(config)
    for key in ("plan", "nur_anzeige", "plan_geaendert_at", "basis_stempel", "installiert_wp", "ist_installiert_wp"):
        if key in config:
            public[key] = config[key]
    if api_error:
        public["api_error"] = api_error
    return {"config": public, "forecast": {}, "summary": summary}


def plan_aus_zusammenfassung(
    config: dict[str, Any], grund: str = "", *, takt_s: float | None = None
) -> dict[str, Any]:
    """Der Plan ist AUS - und die Anzeige sagt, warum.

    VORBELEGUNG IST "AUS", ausdruecklich (Auftragspunkt 7). Die drei Flaechen
    des Betreibers stehen NICHT im Code: eine Voreinstellung im Quelltext
    wuerde bei jeder Installation eine Planung behaupten, die niemand
    eingegeben hat, und bei der naechsten Aenderung waere nicht mehr zu sehen,
    ob eine Zahl aus den Optionen oder aus dem Code kommt. Die Flaechen kommen
    per Dienstaufruf in die Optionen - der fertige Aufruf steht im
    Abgabebericht.
    """
    if not grund:
        if not (config.get("surfaces") or []):
            grund = "Kein Plan hinterlegt: ohne Solarflaeche rechnet der Plan nicht."  # bis 0.22.2 nannte er FOXcores Dienst
        elif not config.get("enabled"):
            grund = "Plan ist abgeschaltet (enabled=false)."
        else:
            grund = "Standort der echten Prognose fehlt - der Plan rechnet mit demselben Standort."
    return {
        "plan_aktiv": False,
        "grund": grund,
        "nur_anzeige": True,
        "wirkt_auf_entscheidungen": False,
        "installiert_wp": config.get("installiert_wp"),
        "ist_installiert_wp": config.get("ist_installiert_wp"),
        "tage": [],
        "plan_stunden": [],
        "plan_kwh_summe": None,
        "ist_kwh_summe": None,
        "differenz_kwh_summe": None,
        "differenz_prozent_summe": None,
        "plan_abgerufen_at": None,
        "ist_abgerufen_at": None,
        "vergleichbar": False,
        # Dieselben Feldnamen wie im aktiven Block - P100 haelt das fest, damit
        # die Karte keinen Sonderfall braucht. Alle drei sind None und nicht 0:
        # "Plan aus" heisst, dass es keinen Abstand zu messen GIBT, und eine
        # erfundene 0 waere hier die Aussage "beide aus derselben Runde".
        "antwort_versatz_s": None,
        "plan_antwort_alter_s": None,
        "ist_antwort_alter_s": None,
        "versatz_s": None,
        # Die Bedeutung der Ist-Spalte haengt nicht daran, ob der Plan laeuft -
        # sie steht deshalb auch hier (P100: dieselben Feldnamen). Die Runde
        # selbst gab es nicht: Abrufe und Dauer sind None, nicht 0.
        "ist_quelle": PLAN_HEUTE_QUELLE,
        "ist_grund": "",
        "runde_abrufe": None,
        "runde_dauer_s": None,
        "lernfaktor": {"korrektur": None, "wirkt": False, "in_planzahl_gerechnet": False},
        "takt_s": takt_s,
        "totband_kwh": 0.0,
    }


def _flaechen_tagessummen(day: dict[str, Any]) -> list[dict[str, Any]]:
    """Je Flaeche die Tagessumme - aus genau der Aufgliederung, die
    _merge_surface_forecasts schon baut (day["surfaces"][i]["hours"]).

    Nicht aus den Einzel-Flaechenergebnissen daneben gerechnet: die Tagessumme
    einer Flaeche MUSS die Summe genau der Stunden sein, die in der Tagessumme
    des Plans stehen, sonst addieren sich die Flaechen nicht auf die
    Gesamtzahl - und eine Aufgliederung, die ihrer eigenen Summe
    widerspricht, ist schlimmer als keine.
    """
    raus: list[dict[str, Any]] = []
    for surface in day.get("surfaces") or []:
        if not isinstance(surface, dict):
            continue
        summe = 0.0
        for hour in surface.get("hours") or []:
            if isinstance(hour, dict):
                summe += float(_number(hour.get("energy_kwh")) or 0.0)
        raus.append(
            {
                "id": str(surface.get("id") or ""),
                "name": str(surface.get("name") or ""),
                "color": str(surface.get("color") or ""),
                "kwh": round(summe, 3),
            }
        )
    return raus


def plan_zusammenfassung(
    plan_forecast: dict[str, Any],
    ist_forecast: dict[str, Any],
    config: dict[str, Any],
    lernfaktor: dict[str, Any] | None = None,
    *,
    takt_s: float | None = None,
    plan_antwort_alter_s: float | None = None,
    ist_antwort_alter_s: float | None = None,
    ist_grund: str = "",
    runde_abrufe: int | None = None,
    runde_dauer_s: float | None = None,
) -> dict[str, Any]:
    """Der Anzeigeblock des Plans - PAUSCHAL veroeffentlicht, nicht aufgezaehlt.

    WARUM PAUSCHAL, und das ist eine teuer gelernte Lehre: fuer FOXdure und
    FOXwallbox wird der summary-Block als Ganzes zum Attribut gemacht, fuer
    FOXevvc waren die Namen von Hand aufgezaehlt - und 14 von 52 Namen
    erreichten deshalb nie ein State-Objekt, ohne Fehler, ohne Log
    (sensor.py:1300-1320 traegt die Begruendung). Dieser Block wird deshalb
    komplett durchgereicht; wer hier ein Feld hinzufuegt, hat es damit an der
    Entitaet, ohne eine zweite Liste nachzuziehen.

    DAS ANZEIGE-TOTBAND (#276) BEKOMMT DER PLAN NICHT. Zwei Gruende:
      * Das Totband hat seinen Anlass darin, dass der Betreiber SEINEN TAG an
        der Zahl plant (Auto anstecken, Waschmaschine fuellen).
        Die Planzahl beantwortet eine Bauentscheidung, die er bewusst ansieht -
        sie zittert ihn nicht an.
      * Und der Vergleich zerbraeche daran: die Ist-Spalte ist ebenfalls
        ungedaempft (seit 26.09.2026 die Heute-Spalte aus derselben Runde,
        siehe unten). Eine gedaempfte Plan-Zahl minus eine ungedaempfte
        Ist-Zahl waere eine Differenz, die weder den Flaechen noch dem Wetter
        zuzuschreiben ist - genau die Sorte Zahl, die in diesem Projekt schon
        zweimal eine Fehldiagnose getragen hat. Der Plan fuehrt
        "totband_kwh": 0.0 mit, damit die Karte es sagen kann.

    DIE IST-SPALTE HEISST SEIT DEM 26.09.2026 "HEUTE, GLEICHER ABRUF"
    (ist_quelle = PLAN_HEUTE_QUELLE). Bis dahin war `ist_forecast` die rohe
    Kurve der ECHTEN Prognose - ein anderer Abruf. Jetzt ist es das, was die
    heutigen Flaechen in DERSELBEN Abrufrunde liefern, aus der auch
    `plan_forecast` stammt (_async_plan_runde). Die Feldnamen ist_* sind
    geblieben, die Bedeutung nicht - `ist_quelle` sagt sie, damit niemand sie
    aus dem Namen raten muss. `ist_grund` nennt, warum die Spalte leer ist,
    wenn sie es ist; dann gibt es auch keine Differenz (None, nicht 0).
    `runde_abrufe`/`runde_dauer_s` beschreiben die Runde: wie viele
    verschiedene URLs sie holte und wie lange sie vom ersten Abruf bis zum
    Ende der Rechnung brauchte.

    DER LERNFAKTOR steht GETRENNT (Auftragspunkt 5). Er ist NICHT in
    plan_kwh gerechnet - waere er es, waere die Planzahl mit der echten
    Prognose nicht mehr vergleichbar, denn die rechnet ihn ebenfalls nicht ein
    (wirkt=False, Entscheidung 10.09.2026: erst anzeigen). Was hier
    steht, ist die Multiplikation als eigener, eigens benannter Posten.
    """
    plan_tage = [day for day in (plan_forecast.get("days") or []) if isinstance(day, dict)]
    ist_nach_datum = {
        str(day.get("date") or ""): day
        for day in (ist_forecast.get("days") or [])
        if isinstance(day, dict)
    }
    tage: list[dict[str, Any]] = []
    for day in plan_tage:
        datum = str(day.get("date") or "")
        plan_kwh = _round(day.get("energy_kwh"), 3)
        ist_day = ist_nach_datum.get(datum)
        ist_kwh = _round((ist_day or {}).get("energy_kwh"), 3) if isinstance(ist_day, dict) else None
        differenz = None if (plan_kwh is None or ist_kwh is None) else round(plan_kwh - ist_kwh, 3)
        # Prozent nur, wenn es einen Bezug GIBT. Ohne Ist-Wert oder bei 0 kWh
        # Ist gibt es keinen Prozentwert - "unendlich" waere eine Zahl, die
        # nach einer Aussage aussieht.
        prozent = (
            round(100.0 * differenz / ist_kwh, 1)
            if (differenz is not None and ist_kwh not in (None, 0.0))
            else None
        )
        tage.append(
            {
                "date": datum,
                "plan_kwh": plan_kwh,
                "ist_kwh": ist_kwh,
                "differenz_kwh": differenz,
                "differenz_prozent": prozent,
                "plan_peak_w": _round(day.get("peak_power_w"), 1),
                "ist_peak_w": _round((ist_day or {}).get("peak_power_w"), 1) if isinstance(ist_day, dict) else None,
                "flaechen_kwh": _flaechen_tagessummen(day),
            }
        )
    # Ein fehlender Tageswert macht die SUMME unbekannt - er wird nicht als 0
    # verbucht. "Keine Daten" ist nicht "0 kWh", und eine Summe, die einen
    # fehlenden Tag stillschweigend ueberspringt, sieht genauso aus wie eine
    # vollstaendige.
    plan_summe = (
        round(sum(float(t["plan_kwh"]) for t in tage), 3)
        if tage and all(t["plan_kwh"] is not None for t in tage)
        else None
    )
    _ist_werte = [t["ist_kwh"] for t in tage if t["ist_kwh"] is not None]
    ist_summe = round(sum(float(v) for v in _ist_werte), 3) if _ist_werte else None
    # Die Summendifferenz nur, wenn fuer JEDEN Plantag auch ein Ist-Tag
    # vorliegt. Sonst waere sie die Differenz zwischen vier Plan- und zwei
    # Ist-Tagen - zwei echte Zahlen, eine falsche Differenz.
    vollstaendig = bool(tage) and len(_ist_werte) == len(tage)
    differenz_summe = (
        round(plan_summe - ist_summe, 3)
        if (vollstaendig and plan_summe is not None and ist_summe is not None)
        else None
    )
    prozent_summe = (
        round(100.0 * differenz_summe / ist_summe, 1)
        if (differenz_summe is not None and ist_summe not in (None, 0.0))
        else None
    )
    plan_geholt = str(plan_forecast.get("fetched_at") or "") or None
    ist_geholt = str(ist_forecast.get("fetched_at") or "") or None
    versatz = _versatz_sekunden(plan_geholt, ist_geholt)
    # DER ABSTAND DER BEIDEN ANTWORTEN, und er ist NICHT der Abstand der Ticks.
    # Beide Alter sind zur selben Gelegenheit gemessen (in _async_plan_runde,
    # nach beiden Rechnungen), also ist ihre Differenz der zeitliche Abstand der
    # aeltesten Antwort jeder Seite - ohne dass dafuer absolute Zeitstempel
    # noetig waeren. Begruendung, Messung und die Grenze dieser Zahl:
    # HomeAssistantSolarForecast.antwort_alter_s() und PLAN_VERGLEICH_MAX_VERSATZ_S.
    antwort_versatz = (
        round(abs(float(plan_antwort_alter_s) - float(ist_antwort_alter_s)), 1)
        if (plan_antwort_alter_s is not None and ist_antwort_alter_s is not None)
        else None
    )
    korrektur = _number((lernfaktor or {}).get("korrektur"))
    return {
        "plan_aktiv": True,
        "grund": "",
        # Die Auflage reist MIT der Zahl. Wer diesen Block liest, liest auch,
        # dass er nichts entscheiden darf.
        "nur_anzeige": True,
        "wirkt_auf_entscheidungen": False,
        "installiert_wp": config.get("installiert_wp"),
        "ist_installiert_wp": config.get("ist_installiert_wp"),
        # Die aufgeloesten Plan-Flaechen stehen NICHT hier, sondern im
        # config-Teil desselben Attributblocks (dort seedet sich das Formular
        # der Karte zurueck). Zwei Fassungen derselben Liste koennten
        # auseinanderlaufen; die Anzeige liest surfaces aus config.
        "tage": tage,
        # Die Stundenreihen der vier Tage, in genau der Form, die
        # _merge_surface_forecasts liefert (days[i] mit "hours" und
        # "surfaces") - damit die Karte ihren bestehenden Balkenzeichner ohne
        # Umbau darauf setzen kann. GROSSE REIHE: steht in sensor.py's
        # _unrecorded_attributes, der Recorder sieht sie nicht.
        "plan_stunden": plan_tage,
        "plan_kwh_summe": plan_summe,
        "ist_kwh_summe": ist_summe,
        "differenz_kwh_summe": differenz_summe,
        "differenz_prozent_summe": prozent_summe,
        "plan_abgerufen_at": plan_geholt,
        "ist_abgerufen_at": ist_geholt,
        # Liegen die beiden ANTWORTEN nah genug beieinander, dass die Differenz
        # als Flaecheneffekt gelesen werden darf? Gemessen am Abstand der
        # Antworten, NICHT am Abstand der Ticks - der alte Riegel tat Letzteres
        # und konnte deshalb nicht False werden (siehe antwort_alter_s()).
        # SEIT 26.09.2026 IST DAS STRUKTURELL WAHR: beide Spalten kommen aus
        # einer Runde (_async_plan_runde). Die Messung bleibt trotzdem stehen -
        # als KONTROLLE, die beim Betreiber 0,0 s zeigt (seine Hauswand-Sued-URL
        # ist die erste der Runde fuer beide Seiten); eine Aenderung, die die
        # Heute-Spalte wieder aus einem anderen Abruf holt, faellt hier auf.
        # Fehlt eine Seite, gibt es keinen Abstand: vergleichbar False.
        # Weiterhin ein Indiz und kein Beweis: Open-Meteo nennt seinen
        # Modelllauf nicht, und auch die Abrufe EINER Runde liegen Sekunden
        # auseinander (runde_dauer_s).
        "vergleichbar": bool(
            antwort_versatz is not None and antwort_versatz <= PLAN_VERGLEICH_MAX_VERSATZ_S
        ),
        "antwort_versatz_s": antwort_versatz,
        "plan_antwort_alter_s": (
            None if plan_antwort_alter_s is None else round(float(plan_antwort_alter_s), 1)
        ),
        "ist_antwort_alter_s": (
            None if ist_antwort_alter_s is None else round(float(ist_antwort_alter_s), 1)
        ),
        # Was die Ist-Spalte IST (siehe Docstring) - und warum sie leer ist, wenn
        # sie es ist. Den Grund setzt _async_plan_runde nur fuer eine fehlende Seite.
        "ist_quelle": PLAN_HEUTE_QUELLE,
        "ist_grund": str(ist_grund or ""),
        "runde_abrufe": runde_abrufe,
        "runde_dauer_s": None if runde_dauer_s is None else round(float(runde_dauer_s), 1),
        # Der Abstand der TICKS bleibt stehen - er beantwortet eine andere,
        # ebenfalls nuetzliche Frage ("wie frisch sind die beiden Rechnungen"),
        # und die Karte zeigt die zwei Uhrzeiten. Er traegt nur nicht mehr die
        # Aussage ueber die Vergleichbarkeit.
        "versatz_s": versatz,
        "lernfaktor": {
            "korrektur": korrektur,
            "tage": (lernfaktor or {}).get("tage"),
            "im_rahmen": (lernfaktor or {}).get("im_rahmen"),
            # Zweimal dasselbe mit Absicht: `wirkt` ist der Stand der echten
            # Prognose (hart False), `in_planzahl_gerechnet` die Aussage
            # UEBER DIESEN BLOCK. Wer nur eines liest, liest keine Halbwahrheit.
            "wirkt": bool((lernfaktor or {}).get("wirkt", False)),
            "in_planzahl_gerechnet": False,
            "quelle": "FOXhome: Lernfaktor der eigenen Prognose",  # bis 0.22.2 FOXcores Sensor, den es nicht mehr gibt
            # Die Multiplikation als EIGENER Posten, je Tag. Nie in plan_kwh.
            "plan_kwh_mit_lernfaktor": (
                {
                    str(t["date"]): round(float(t["plan_kwh"]) * korrektur, 3)
                    for t in tage
                    if t["plan_kwh"] is not None
                }
                if korrektur is not None
                else {}
            ),
        },
        "takt_s": takt_s,
        # Der Plan bekommt KEIN Anzeige-Totband - siehe Docstring.
        "totband_kwh": 0.0,
    }


def _versatz_sekunden(einer: str | None, anderer: str | None) -> float | None:
    if not einer or not anderer:
        return None
    try:
        a = datetime.fromisoformat(einer)
        b = datetime.fromisoformat(anderer)
    except ValueError:
        return None
    if (a.tzinfo is None) != (b.tzinfo is None):
        return None
    # "+ 0.0" macht aus einer gerundeten -0.0 eine 0.0: seit dem 26.09.2026
    # liegen Plan- und Heute-Stempel Mikrosekunden auseinander, und "-0.0" am
    # Melder saehe nach einer Richtung aus, die es nicht gibt.
    return round((a - b).total_seconds(), 1) + 0.0


def _plan_runde(
    quelle: "HomeAssistantSolarForecast",
    plan_config: dict[str, Any],
    heute_config: dict[str, Any],
    eingang: "PlanRunde",  # FOXhome: die Antworten und Messungen der Runde (PlanRunde am Dateiende); FOXcore: _async_plan_runde
) -> dict[str, Any]:
    """EINE Abrufrunde fuer BEIDE Spalten des Plans (Weg A, 26.09.2026).

    DER BEFUND, DEN DAS BEHEBT (Schlusspruefung 25./26.09., Stand 49cae02): die
    Ist-Spalte kam aus last_forecast der ECHTEN Instanz. Die tickt alle 900 s,
    holt hoechstens alle 1800 s neu; der Plan tickt alle 3600 s. Abgeleitet
    stammten Plan und Ist rund 83 % der Zeit aus VERSCHIEDENEN Open-Meteo-
    Abrufen - und genau die Differenz "Plan gegen heute", fuer die es die
    Anzeige gibt, trug dann einen Modelllaufwechsel mit. `vergleichbar` sagte
    das seit 49cae02 ehrlich; die Zahl selbst blieb schief.

    DIE BAUFORM, gleich der des geeichten Szenario-Rechners
    (prognose_rechner.py --gegen-ist):
      1. Der Antwort-Cache DIESER Plan-Instanz wird geleert - die Runde faengt
         leer an. Im Regelbetrieb kostet das nichts (Takt 3600 s > Cache
         1800 s, jeder Tick holte ohnehin alles neu); ausserhalb des Takts
         (update_entity, zweiter Refresh) holt die Runde neu, statt eine
         Antwort aus einer FRUEHEREN Runde mit einer frischen zu mischen.
      2. Die Plan-Flaechen laufen durch _async_open_meteo_snapshot - denselben
         Weg wie die echte Prognose und der Rechner.
      3. Die HEUTIGEN Flaechen (heute_config = _forecast_config(entry)) laufen
         durch DENSELBEN Weg auf DERSELBEN Instanz. Eine URL, die beide Seiten
         brauchen (beim Betreiber 90/0: Hauswand Sued und Hauswand/Garten),
         liegt dann schon im Cache und wird NICHT noch einmal geholt - gleiche
         URLs sind innerhalb der Runde entdoppelt, und beide Seiten sehen
         dieselbe Antwort, byte-gleich dasselbe Objekt.
    Kein neuer Rechenweg: summarize/merge sind die der echten Prognose, die
    Flaechen-Normalisierung ist _forecast_config. Nichts davon schreibt
    last_forecast (R1) - auch die Heute-Spalte nicht.

    WAS DIE HEUTE-SPALTE DAMIT IST, und das gehoert ausgesprochen: nicht mehr
    "was die echte Prognose meldet", sondern "was die heutigen Flaechen in
    derselben Abrufrunde liefern". Ihre Tagessummen koennen von der Zahl der
    echten Prognose leicht abweichen - anderer Abruf (deren eigener Takt), und
    deren ANGEZEIGTE Zahl laeuft zusaetzlich durch das Totband #276 -, und das
    ist gewollt: verglichen wird Flaeche gegen Flaeche im selben Wetter.

    DER PREIS, gemessen am 26.09.2026 mit den Flaechen des Betreibers: 5
    verschiedene URLs je Runde statt 3 (Plan 90/0, 30/0, 90/-90; heute
    zusaetzlich 21/0 und 0/90 - die 90/0 teilen sich beide Seiten), also +2
    Abrufe je Plan-Tick, +48 am Tag.

    FEHLER: faellt eine PLAN-URL aus, wird die Ausnahme durchgereicht (der
    Aufrufer meldet "Plan aus" mit Grund, wie bisher). Faellt nur eine
    HEUTE-URL aus oder gibt es keine brauchbaren heutigen Flaechen, bleibt der
    Plan stehen und die Heute-Spalte LEER (None), mit Grund in "heute_grund" -
    und damit gibt es auch keine Differenz und keinen Antwortabstand.

    Die Alter werden NACH beiden Rechnungen zur selben Gelegenheit gemessen:
    je Seite die aelteste benutzte Antwort, aus den Uhren des Antwort-Caches
    (dieselbe Messung wie antwort_alter_s()). Ihr Abstand ist die Kontrolle.
    """
    if not (getattr(quelle, "_plan", False) and getattr(quelle, "nur_anzeige", False)):
        raise RuntimeError(
            "FOXhome: _async_plan_runde auf einer Instanz ohne Plan-Merker aufgerufen. Sie leert den "
            "Antwort-Cache der Instanz - auf der ECHTEN Prognose waere das ein Eingriff in deren Frische."
        )
    # FOXhome: start = time.monotonic() und quelle._response_cache.clear() - die Runde mit leerem Cache, ihre Abrufe und ihre Uhren
    # stehen draussen. Was sie gemessen hat, bringt eingang mit (plan_alter_s, heute_alter_s, abrufe, dauer_s).
    plan_roh = quelle._open_meteo_snapshot(plan_config, eingang.plan_antworten, eingang.plan_jetzt)
    heute_forecast: dict[str, Any] | None = None
    heute_gerechnet = False  # FOXhome: an der Stelle von heute_mono, gesetzt genau dort, wo FOXcore heute_mono setzte
    heute_grund = ""
    if not heute_config.get("configured"):
        heute_grund = (
            "Die heutigen Flaechen sind nicht vollstaendig eingerichtet (Standort oder Leistung fehlt) - "
            "ohne sie gibt es keine Heute-Spalte und keine Differenz."
        )
    elif heute_config.get("source") != "open_meteo":
        heute_grund = "Die heutige Prognose rechnet nicht mit Open-Meteo - die Heute-Spalte gibt es nur dort."
    else:
        try:
            heute_roh = quelle._open_meteo_snapshot(heute_config, eingang.heute_antworten, eingang.heute_jetzt)
        except Exception as err:  # noqa: BLE001 - eine Anzeige darf nie den Tick reissen
            _LOGGER.warning("FOXhome Plan-Prognose: Heute-Spalte fehlgeschlagen: %s", err)
            heute_grund = "Open-Meteo lieferte in dieser Runde fuer die heutigen Flaechen nichts: %s" % (err,)
        else:
            roh = heute_roh.get("forecast")
            heute_forecast = roh if isinstance(roh, dict) else {}
            heute_gerechnet = True
    # FOXhome: jetzt = time.monotonic() und _letzte_antwort_mono der Instanz (nur fuer antwort_alter_s) stehen draussen. Die Alter
    # misst die Runde dort wie FOXcore: nach beiden Rechnungen, je Seite die aelteste benutzte Antwort; gerundet wird hier.
    plan_forecast = plan_roh.get("forecast")
    return {
        "plan": plan_forecast if isinstance(plan_forecast, dict) else {},
        "heute": heute_forecast,
        "plan_alter_s": None if eingang.plan_alter_s is None else round(eingang.plan_alter_s, 1),
        "heute_alter_s": None if (not heute_gerechnet or eingang.heute_alter_s is None) else round(eingang.heute_alter_s, 1),
        "heute_grund": heute_grund,
        # FOXhome: wie viele verschiedene URLs die Runde geholt hat (FOXcore: len(quelle._response_cache), der oben geleert wurde).
        "abrufe": eingang.abrufe,
        "dauer_s": None if eingang.dauer_s is None else round(eingang.dauer_s, 1),
    }


def normalize_plan_service_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Was foxcore.set_solar_forecast_plan in die Optionen schreibt.

    NUR ZWEI FELDER, und das ist die Zusage aus plan_forecast_config: ein Plan
    unterscheidet sich ausschliesslich in den Flaechen. Ein Standort, eine
    Zeitzone oder ein eigener performance_factor werden hier gar nicht erst
    angenommen - sie koennten sonst in den Optionen stehen und beim Lesen
    ignoriert werden, und ein gespeicherter Wert, den niemand liest, ist die
    Sorte Falle, die man erst nach Monaten findet.

    `basis_stempel` wird ABSICHTLICH nicht mitgespeichert: er ist eine Aussage
    ueber den Stand, gegen den der Aufrufer gearbeitet hat, kein Teil der
    Einstellung. Gepruefte Ware, nicht gelagerte.
    """
    surfaces = payload.get("surfaces") if isinstance(payload.get("surfaces"), list) else []
    return {
        "enabled": bool(payload.get("enabled", True)),
        "surfaces": [surface for surface in surfaces if isinstance(surface, dict)],
    }


def plan_stichtag_fortschreiben(
    alte_options: dict[str, Any] | None, neue_options: dict[str, Any], now: datetime
) -> dict[str, Any]:
    """Wie prognose_stichtag_fortschreiben, aber fuer die PLAN-Gruppe.

    Eigener Stempel aus demselben Grund, aus dem die echte Prognose seit dem
    11.09.2026 einen hat: in den EINEN Config-Entry schreiben 24 Stellen aus
    allen Modulen. Der Plan-Stempel sagt, seit wann DIESER Plan so aussieht -
    die Anzeige kann damit "geplant seit ..." sagen, statt eine Zahl ohne
    Herkunft zu zeigen. Wer dieselben Werte noch einmal speichert, laesst ihn
    stehen.
    """
    neu = dict(neue_options or {})
    if (alte_options or {}).get(CONF_SOLAR_FORECAST_PLAN) != neu.get(CONF_SOLAR_FORECAST_PLAN):
        neu[PLAN_STICHTAG_OPTION] = now.isoformat()
    return neu


def plan_stempel_pruefen(options: dict[str, Any] | None, basis_stempel: Any) -> str:
    """Passt der mitgeschickte Stempel zum gespeicherten Stand? "" = ja.

    Rueckgabe ist der ABWEISUNGSGRUND, damit der Aufrufer ihn woertlich in den
    Fehler schreiben kann - eine Abweisung, die nicht sagt, WAS sie gesehen
    hat, schickt den Bediener auf die Suche.

    Kein Stempel mitgeschickt heisst "geprueft nicht" und wird DURCHGELASSEN:
    ein Dienstaufruf aus einer Automation oder aus der Entwicklerwerkzeugleiste
    hat kein Formular, gegen das er sich stempeln koennte. Die Karte MUSS ihn
    schicken (Naht, im Bericht beschrieben) - sie ist die Stelle, an der ein
    halb geladenes Formular entsteht.
    """
    if basis_stempel is None or str(basis_stempel).strip() == "":
        return ""
    plan_raw = (options or {}).get(CONF_SOLAR_FORECAST_PLAN)
    gespeichert = plan_flaechen_stempel(
        (plan_raw or {}).get("surfaces") if isinstance(plan_raw, dict) else []
    )
    if str(basis_stempel).strip() == gespeichert:
        return ""
    return (
        "Abgewiesen: dieses Formular wurde gegen einen anderen Stand gebaut. "
        "Mitgeschickt '%s', gespeichert ist '%s'. Nichts wurde geaendert - Seite neu laden "
        "und die Aenderung wiederholen." % (str(basis_stempel).strip(), gespeichert)
    )


def plan_flaechen_pruefen(surfaces: Any) -> str:
    """Darf diese Flaechenliste gespeichert werden? "" = ja, sonst der Grund.

    DER RIEGEL, DER BEIM ECHTEN DIENST FEHLT (Auftragspunkt 2): dort steht
    `vol.Required("surfaces")` OHNE Mindestlaenge. Ein Aufruf mit surfaces: []
    loescht damit stillschweigend alle Flaechen, die Prognose steht danach auf
    "nicht konfiguriert", und nichts meldet etwas.

    WARUM ABWEISEN UND NICHT ALS "PLAN AUS" DEUTEN - die Entscheidung gehoert
    ausgeschrieben: eine leere Liste ist MEHRDEUTIG. Sie entsteht auch, wenn ein
    Formular nichts geladen hat oder ein Aufrufer ein Feld vergisst. "Aus" ist
    dagegen eine Entscheidung und bekommt ein eigenes Wort: enabled=false. Das
    laesst die Flaechen stehen, die Anzeige sagt "Plan aus", und ein Klick
    bringt den Plan zurueck - waehrend eine geloeschte Liste weg ist.

    Eigene Funktion und nicht nur ein Schema-Eintrag, damit die Regel PRUEFBAR
    ist: ein vol.Length(min=1) laesst sich nur durch einen Aufruf gegen das
    Schema messen, diese Funktion durch einen Aufruf gegen sich selbst. Das
    Schema traegt die Mindestlaenge trotzdem (zwei Riegel, einer im Rahmen des
    Dienstes, einer im Rumpf).
    """
    if not isinstance(surfaces, list) or not surfaces:
        return (
            "set_solar_forecast_plan braucht mindestens eine Flaeche. Den Plan abschalten geht mit "
            "enabled: false - dann bleiben die Flaechen erhalten und die Anzeige sagt 'Plan aus'."
        )
    brauchbar = [
        item
        for item in surfaces
        if isinstance(item, dict)
        and (
            (_number(item.get("installed_wp")) or 0.0) > 0.0
            or (_number(item.get("installed_kwp")) or 0.0) > 0.0
        )
    ]
    if not brauchbar:
        return (
            "Abgewiesen: keine der %d uebergebenen Flaechen traegt eine Leistung (installed_wp oder "
            "installed_kwp). Eine Flaeche ohne Leistung faellt in der Rechnung heraus - gespeichert "
            "waere der Plan damit still leer." % (len(surfaces),)
        )
    return ""


# ======================================================================
# FOXhome (Baustein 6b): DIE EINGAENGE DES KERNS
#
# In FOXcore holte diese Datei ihre Antworten selbst (aiohttp, Cache je Instanz) und las die Uhr selbst (datetime.now,
# time.monotonic). Im Kern kommt beides von aussen: die Antworten je Flaeche, die Zeit des Takts und fuer die Plan-Runde ihre
# Messungen. Rechnung und Reihenfolge darueber sind FOXcores.
# ======================================================================
def _auf_001_grad(wert: float | None) -> float | None:
    """FOXhome: der Standort auf 0,01 Grad (rund 1 km), wie PV-Rechnung und PV-Jahresprognose (Plan Baustein 6, Frage 2)."""
    return None if wert is None else round(wert, 2)


def _jetzt_in(jetzt: datetime, tz: ZoneInfo) -> datetime:
    """FOXhome: die Zeit des Takts in der Zone von HA - an der Stelle von datetime.now(tz). Ohne Zone waere sie mehrdeutig."""
    if not isinstance(jetzt, datetime) or jetzt.tzinfo is None:
        raise ValueError("FOXhome: die Zeit des Takts braucht Datum, Uhrzeit und Zone")
    return jetzt.astimezone(tz)


def _antworten_je_flaeche(antworten: Sequence[Any], anzahl: int) -> list[dict[str, Any]]:
    """FOXhome: die Antworten je Flaeche, wie FOXcores Abruf sie lieferte.

    Wirft die erste Ausnahme in der Reihenfolge der Flaechen (FOXcore holte in dieser Reihenfolge und brach beim ersten Fehler ab)
    und, wie _async_get_json, "Open-Meteo lieferte keine JSON-Struktur" fuer eine Antwort, die kein dict ist. Passt die Zahl nicht
    zu den Flaechen, ist der Aufruf falsch - auch das wirft, und takt zeigt es wie einen Abruffehler (api_error).
    """
    liste = list(antworten)
    if len(liste) != anzahl:
        raise ValueError("FOXhome: %d Antworten fuer %d Flaechen" % (len(liste), anzahl))
    for antwort in liste:
        if isinstance(antwort, BaseException):
            raise antwort
        if not isinstance(antwort, dict):
            raise RuntimeError("Open-Meteo lieferte keine JSON-Struktur")
    return liste


def abrufe(config: dict[str, Any]) -> list[tuple[dict[str, Any], str]]:
    """FOXhome: welche Flaeche welche Adresse braucht, in der Reihenfolge, in der takt die Antworten erwartet.

    Die erste Haelfte von FOXcores _async_open_meteo_snapshot (Filter der Flaechen, _open_meteo_url), fuer den Abruf draussen. Er
    holt jede verschiedene Adresse einmal (FOXcore: Entdopplung #241) und reicht je Flaeche die Antwort herein. Die Adresse traegt
    den Standort (auf 0,01 Grad) - nie ausgeben oder ablegen.
    """
    surfaces = [
        surface
        for surface in config.get("surfaces") or []
        if float(surface.get("installed_kwp") or 0.0) > 0
    ]
    return [(surface, _open_meteo_url(config, surface)) for surface in surfaces]


@dataclass(frozen=True)
class PlanRunde:
    """FOXhome: eine Abrufrunde der Plan-Instanz, wie FOXcores _async_plan_runde sie fuhr - von aussen gemessen.

    plan_antworten / heute_antworten: je Flaeche die Antwort oder die Ausnahme ihres Abrufs (abrufe() mit plan_forecast_config bzw.
        _forecast_config); die Runde faengt mit leerem Cache an, eine Adresse, die beide Seiten brauchen, holt sie einmal.
    plan_jetzt / heute_jetzt: die Zeit, zu der die jeweilige Seite gerechnet wurde (FOXcore: datetime.now je Seite).
    plan_alter_s / heute_alter_s: nach beiden Rechnungen gemessen, je Seite das Alter der aeltesten benutzten Antwort.
    abrufe: wie viele verschiedene Adressen die Runde geholt hat; dauer_s: vom ersten Abruf bis zum Ende der Rechnung.
    """

    plan_antworten: Sequence[Any] = ()
    plan_jetzt: datetime | None = None
    heute_antworten: Sequence[Any] = ()
    heute_jetzt: datetime | None = None
    plan_alter_s: float | None = None
    heute_alter_s: float | None = None
    abrufe: int | None = None
    dauer_s: float | None = None
