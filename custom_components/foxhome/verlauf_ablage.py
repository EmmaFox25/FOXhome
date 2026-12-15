# FOXhome, Baustein 6a Stufe 1 (02.12.2026): die Ablage des Energieverlaufs (SQLite), ausserhalb des Kerns.
#
# Eigene Quelle seit Stufe 2 der Gliederung (09.12.2026, docs/gliederung_plan_2026-12-08.md, 7). Entstanden Wort fuer Wort aus FOXcore
# custom_components/foxcore/history_store.py (Commit 6fb9aec) mit werkzeuge/verlauf_port.py. Abweichungen von damals sind im Text mit
# "FOXhome:" markiert. Das Werkzeug und die Gegenprobe gegen FOXcores Code (werkzeuge/verlauf_gegenprobe.py) sind in Rente, zuletzt im
# Commit 1267de7. Die Datei wird jetzt direkt gepflegt.
"""Persistent 15-minute energy/price history for FOXcore.

Home Assistant's own recorder only keeps 5-minute short-term statistics for
about 10 days before purging them to hourly long-term statistics. That makes
slot-accurate ("how much did this quarter-hour actually cost") history
impossible beyond ~10 days back. This module keeps FOXcore's own append-only
SQLite table, independent of the recorder's retention window, so historic
cost breakdowns stay quarter-hour accurate indefinitely.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# FOXhome: ohne homeassistant - die Ablage bekommt den Pfad ihrer Datei (siehe __init__).

DB_FILENAME = "foxhome_verlauf.db"  # FOXhome: eine eigene Datei; FOXcores foxcore_history.db liest FOXhome erst zur Uebernahme, nur lesend
# FOXhome: FOXcores Dienstnamen (get_price_history, get_solar_forecast_history) fallen weg; Dienste stellt FOXhome erst mit der Uebernahme (Plan Baustein 6, Ersatz je Quelle).

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS energy_price_history (
    slot_start_utc TEXT PRIMARY KEY,
    grid_import_kwh REAL,
    grid_export_kwh REAL,
    solar_kwh REAL,
    battery_charge_kwh REAL,
    battery_discharge_kwh REAL,
    dynamic_price_ct_kwh REAL,
    fixed_price_ct_kwh REAL,
    ev_charged_kwh REAL,
    ev_delivered_kwh REAL,
    fixed_base_price_eur_month REAL,
    ev_grid_kwh REAL,
    ev_storage_kwh REAL
)
"""

_CREATE_CURSOR_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS meter_cursor (
    entity_id TEXT PRIMARY KEY,
    last_value_kwh REAL,
    last_seen_utc TEXT
)
"""

# Aufgabe #241: je Kalendertag GENAU EIN Prognosewert und EIN Istwert.
#
# Warum eine eigene Tabelle und nicht der Recorder: die Solarprognose wandert
# den ganzen Tag ueber (Open-Meteo ersetzt vergangene Stunden durch analysierte
# Werte, dazu neue Modelllaeufe) - gemessen an einem Tag um bis zu 7,4 kWh.
# Die Dashboard-Karte nahm als "Prognose jenes Tages" bisher das TAGESMITTEL
# des Sensors aus der Langzeitstatistik, also den Durchschnitt einer Zahl, die
# sich den ganzen Tag bewegt hat. Damit ist "wie gut war die Prognose" nicht
# beantwortbar. Festgehalten wird deshalb die MORGENPROGNOSE (erster Wert ab
# 06:00 Uhr Ortszeit - die Zahl, nach der man den Tag plant) und daneben der
# tatsaechliche Tagesertrag.
_CREATE_SOLAR_FORECAST_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS solar_forecast_daily (
    date TEXT PRIMARY KEY,
    forecast_kwh REAL,
    forecast_at_utc TEXT,
    actual_kwh REAL,
    actual_at_utc TEXT
)
"""


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


class FoxcoreHistoryStore:
    """Thin synchronous SQLite wrapper - always call through hass.async_add_executor_job."""

    def __init__(self, pfad: Any) -> None:  # FOXhome: der Pfad der Datei statt hass (FOXcore: hass.config.path(".storage", DB_FILENAME))
        self._path = Path(pfad)

    def _connect(self) -> sqlite3.Connection:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._path)
        # Zeilen kommen als sqlite3.Row, seit Sanierungsstufe 10: damit
        # laufen alle Lesestellen ueber SPALTENNAMEN statt ueber Positionen.
        # Die Tabelle ist ueber Monate um Spalten gewachsen (ev_storage_kwh
        # kam mit #286 dazu, ev_simulated mit #250); jede weitere Spalte in
        # der Mitte haette bei row[12]/row[13] stumm die falschen Zahlen
        # geliefert - und zwar in genau den Werten, die in die Amortisation
        # und ins Energie-Dashboard gehen. sqlite3.Row kostet nichts und
        # macht diese Drift bauartbedingt unmoeglich.
        conn.row_factory = sqlite3.Row
        conn.execute(_CREATE_TABLE_SQL)
        conn.execute(_CREATE_CURSOR_TABLE_SQL)
        conn.execute(_CREATE_SOLAR_FORECAST_TABLE_SQL)
        existing_columns = {row["name"] for row in conn.execute("PRAGMA table_info(energy_price_history)").fetchall()}

        def add_column_if_missing(column: str, ddl: str) -> None:
            if column in existing_columns:
                return
            try:
                conn.execute(ddl)
            except sqlite3.OperationalError as err:
                # Mirrors foxdure_store.py/foxplugs_store.py's guard - two
                # connections opened close together (e.g. history_collector's
                # periodic write racing a get_price_history service call) can
                # both see a brand-new column missing before either's ALTER
                # TABLE commits. Only the "column already exists" race is
                # expected/safe to ignore; anything else is a real schema
                # problem and must propagate.
                if "duplicate column name" not in str(err):
                    raise

        add_column_if_missing("ev_charged_kwh", "ALTER TABLE energy_price_history ADD COLUMN ev_charged_kwh REAL")
        add_column_if_missing("ev_delivered_kwh", "ALTER TABLE energy_price_history ADD COLUMN ev_delivered_kwh REAL")
        # Aufgabe #206: die Grundgebuehr je Slot mitschreiben, damit die
        # Kostenrechnung vergangener Zeitraeume die DAMALS gueltige Gebuehr
        # kennt statt der aktuell konfigurierten.
        add_column_if_missing(
            "fixed_base_price_eur_month",
            "ALTER TABLE energy_price_history ADD COLUMN fixed_base_price_eur_month REAL",
        )
        # #199/A4: NETZ-Anteil der Auto-Ladung je Slot (ev_charged_kwh bleibt
        # die AC-Gesamtaufnahme; Solar-Anteil = Differenz). Alt-Slots tragen
        # NULL = "nicht aufgezeichnet" - Konsumenten muessen NULL von 0
        # unterscheiden, wo es in Durchschnitte/Preise eingeht
        # (Number(null)-Falle aus #206).
        add_column_if_missing("ev_grid_kwh", "ALTER TABLE energy_price_history ADD COLUMN ev_grid_kwh REAL")
        # Aufgabe #286: die DRITTE Quelle der Auto-Ladung. Bis hierher fuehrte
        # der Haushalt drei Quellen (Netz / Solar direkt / ueber Speicher),
        # das Auto aber nur zwei - der Solaranteil war eine SUBTRAKTION
        # (ev_charged - ev_grid), und damit wurde alles, was nicht Netz war,
        # zu Sonne, auch was durch die Packs gelaufen ist. Betreiber-Fund
        # 26.08.2026: die Kachel wies 7,24 kWh "Aus Solar" aus an einem Tag,
        # an dem im ganzen Haushalt 5,83 kWh Sonne ankamen.
        #
        # WAEHRUNG: AC-SEITIG, dieselbe wie ev_charged_kwh und ev_grid_kwh -
        # was die Wallbox aufgenommen hat, nicht was im Auto ankam. Der
        # Grund ist die Summenzusage aus #250 ("Modell B ist eine
        # AUFTEILUNG, kein Zuschlag"): nur in einer gemeinsamen Waehrung
        # gilt Netz + Speicher + Sonne = ev_charged_kwh. Physikalisch macht
        # es hier ohnehin keinen Unterschied - der Ladeverlust faellt NACH
        # der Wallbox im Auto an, nicht im Speicher, also ist die AC-seitige
        # Aufnahme genau die Menge, die aus den Packs herauskommen musste
        # (dieselbe Groesse, mit der schon #270 rechnet).
        #
        # Alt-Slots tragen NULL = "nicht aufgeschluesselt", NICHT 0: 0 hiesse
        # "es kam nachweislich nichts aus dem Speicher", und genau diese
        # Behauptung war der Fehler. Konsumenten muessen NULL wieder von 0
        # unterscheiden (Number(null)-Falle aus #206).
        add_column_if_missing("ev_storage_kwh", "ALTER TABLE energy_price_history ADD COLUMN ev_storage_kwh REAL")
        # Aufgabe #250: 1 = die ev_*-kWh dieses Slots sind SIMULIERT, 0 = sie
        # stammen von einem echten Fahrzeug. Das Flag haengt am SLOT, nicht am
        # Gegenwartsmodus - ohne es wuerde der Wechsel auf ein echtes Auto die
        # gesamte Vergangenheit rueckwirkend umdeuten (die erfundenen
        # Sim-Kilowattstunden wuerden vom ECHTEN historischen Netzbezug
        # abgezogen und das Haus rechnete sich die Vergangenheit billig).
        #
        # FAIL-SAFE, gilt hier wie in der Karte: NULL zaehlt als SIMULIERT.
        # Eine unmigrierte oder von einem alten Collector geschriebene Zeile
        # darf niemals in die echte Abrechnung rutschen.
        #
        # Ein Slot kann nie gemischt sein: der Collector sieht je Slot genau
        # einen vehicle_mode, deshalb reicht ein Flag und es braucht keine
        # getrennten kWh-Spalten.
        if "ev_simulated" not in existing_columns:
            add_column_if_missing(
                "ev_simulated", "ALTER TABLE energy_price_history ADD COLUMN ev_simulated INTEGER"
            )
            # Einmalige Migration, beweisbar korrekt: im Real-Modus laesst
            # ha_evvc._snapshot die ev-Zaehler auf None stehen (nur der
            # simulated-Block setzt sie), also ist JEDER bereits
            # aufgezeichnete non-NULL-Wert sicher simuliert. Laeuft nur in
            # dem Moment, in dem die Spalte neu entsteht - danach schreibt
            # der Collector das Flag selbst mit.
            conn.execute(
                """
                UPDATE energy_price_history SET ev_simulated = 1
                WHERE ev_charged_kwh IS NOT NULL AND ev_simulated IS NULL
                """
            )
            conn.commit()
        return conn

    def get_meter_cursor(self, entity_id: str) -> tuple[float, datetime | None] | None:
        """Return (last cumulative meter value, when it was recorded) for an
        entity, or None if no cursor exists yet.

        H6, 2026-08-13: set_meter_cursor always wrote last_seen_utc, but this
        read side only ever returned last_value_kwh - the cursor's age never
        left the database. Because the cursor survives every restart in
        SQLite, an outage gap books its whole energy into one quarter-hour
        (measured: 4.4 kWh into the 05:45 row = 17.6 kW), poisoning the
        learned consumption profile for 14 days. Callers now get the
        timestamp too so they can skip deltas against a stale cursor. A
        missing/unparseable timestamp is returned as None - callers must
        treat that as stale, not as fresh.
        """
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT last_value_kwh, last_seen_utc FROM meter_cursor WHERE entity_id = ?",
                (entity_id,),
            ).fetchone()
            if not row or row["last_value_kwh"] is None:
                return None
            last_seen: datetime | None = None
            if row["last_seen_utc"]:
                try:
                    last_seen = datetime.fromisoformat(str(row["last_seen_utc"]))
                except ValueError:
                    last_seen = None
                else:
                    if last_seen.tzinfo is None:
                        # _iso() always writes an offset; a naive value would
                        # be hand-edited data - assume UTC rather than crash
                        # the aware/naive subtraction in the collector.
                        last_seen = last_seen.replace(tzinfo=timezone.utc)
            return (float(row["last_value_kwh"]), last_seen)
        finally:
            conn.close()

    def set_meter_cursor(self, entity_id: str, value_kwh: float, now: datetime) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO meter_cursor(entity_id, last_value_kwh, last_seen_utc)
                VALUES (?, ?, ?)
                ON CONFLICT(entity_id) DO UPDATE SET
                    last_value_kwh = excluded.last_value_kwh,
                    last_seen_utc = excluded.last_seen_utc
                """,
                (entity_id, value_kwh, _iso(now)),
            )
            conn.commit()
        finally:
            conn.close()

    def record_slot(
        self,
        slot_start: datetime,
        *,
        grid_import_kwh: float | None,
        grid_export_kwh: float | None,
        solar_kwh: float | None,
        battery_charge_kwh: float | None,
        battery_discharge_kwh: float | None,
        dynamic_price_ct_kwh: float | None = None,  # FOXhome: Vorgabe None - der Kern nennt keinen Preis (H03), die Preise kommen
        fixed_price_ct_kwh: float | None = None,  # FOXhome: als Beiwerte (verlauf_quellen.preisspalten); ohne sie bleiben die Zellen leer
        ev_charged_kwh: float | None = None,
        ev_delivered_kwh: float | None = None,
        fixed_base_price_eur_month: float | None = None,
        ev_grid_kwh: float | None = None,
        ev_storage_kwh: float | None = None,
        ev_simulated: int | None = None,
    ) -> None:
        """Insert (or replace) one completed quarter-hour slot."""
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO energy_price_history(
                    slot_start_utc, grid_import_kwh, grid_export_kwh, solar_kwh,
                    battery_charge_kwh, battery_discharge_kwh,
                    dynamic_price_ct_kwh, fixed_price_ct_kwh, ev_charged_kwh, ev_delivered_kwh,
                    fixed_base_price_eur_month, ev_grid_kwh, ev_storage_kwh, ev_simulated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(slot_start_utc) DO UPDATE SET
                    grid_import_kwh = excluded.grid_import_kwh,
                    grid_export_kwh = excluded.grid_export_kwh,
                    solar_kwh = excluded.solar_kwh,
                    battery_charge_kwh = excluded.battery_charge_kwh,
                    battery_discharge_kwh = excluded.battery_discharge_kwh,
                    dynamic_price_ct_kwh = excluded.dynamic_price_ct_kwh,
                    fixed_price_ct_kwh = excluded.fixed_price_ct_kwh,
                    ev_charged_kwh = excluded.ev_charged_kwh,
                    ev_delivered_kwh = excluded.ev_delivered_kwh,
                    fixed_base_price_eur_month = excluded.fixed_base_price_eur_month,
                    ev_grid_kwh = excluded.ev_grid_kwh,
                    ev_storage_kwh = excluded.ev_storage_kwh,
                    ev_simulated = excluded.ev_simulated
                """,
                (
                    _iso(slot_start),
                    grid_import_kwh,
                    grid_export_kwh,
                    solar_kwh,
                    battery_charge_kwh,
                    battery_discharge_kwh,
                    dynamic_price_ct_kwh,
                    fixed_price_ct_kwh,
                    ev_charged_kwh,
                    ev_delivered_kwh,
                    fixed_base_price_eur_month,
                    ev_grid_kwh,
                    ev_storage_kwh,
                    None if ev_simulated is None else int(ev_simulated),
                ),
            )
            conn.commit()
        finally:
            conn.close()

    def query_range(self, start: datetime, end: datetime) -> list[dict[str, Any]]:
        """Return all slots with slot_start_utc in [start, end), oldest first."""
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT slot_start_utc, grid_import_kwh, grid_export_kwh, solar_kwh,
                       battery_charge_kwh, battery_discharge_kwh,
                       dynamic_price_ct_kwh, fixed_price_ct_kwh, ev_charged_kwh, ev_delivered_kwh,
                       fixed_base_price_eur_month, ev_grid_kwh, ev_storage_kwh, ev_simulated
                FROM energy_price_history
                WHERE slot_start_utc >= ? AND slot_start_utc < ?
                ORDER BY slot_start_utc ASC
                """,
                (_iso(start), _iso(end)),
            ).fetchall()
        finally:
            conn.close()
        return [
            {
                "slot_start_utc": row["slot_start_utc"],
                "grid_import_kwh": row["grid_import_kwh"],
                "grid_export_kwh": row["grid_export_kwh"],
                "solar_kwh": row["solar_kwh"],
                "battery_charge_kwh": row["battery_charge_kwh"],
                "battery_discharge_kwh": row["battery_discharge_kwh"],
                "dynamic_price_ct_kwh": row["dynamic_price_ct_kwh"],
                "fixed_price_ct_kwh": row["fixed_price_ct_kwh"],
                "ev_charged_kwh": row["ev_charged_kwh"],
                "ev_delivered_kwh": row["ev_delivered_kwh"],
                "fixed_base_price_eur_month": row["fixed_base_price_eur_month"],
                "ev_grid_kwh": row["ev_grid_kwh"],
                # #286: NULL bleibt auch hier NULL - "nicht aufgeschluesselt"
                # ist etwas anderes als "null Kilowattstunden aus dem
                # Speicher", und nur die Konsumenten koennen entscheiden, wie
                # sie den unaufgeschluesselten Rest ausweisen.
                "ev_storage_kwh": row["ev_storage_kwh"],
                # #250: NULL bleibt NULL bis in die Karte - dort gilt dieselbe
                # Fail-Safe-Regel (NULL = simuliert). Bewusst NICHT hier auf 1
                # normalisiert: "nicht aufgezeichnet" und "aufgezeichnet als
                # simuliert" sind fuer eine Fussnote verschiedene Dinge.
                "ev_simulated": row["ev_simulated"],
            }
            for row in rows
        ]

    # ---- Aufgabe #241: Prognosegenauigkeit ------------------------------

    def record_forecast_morning(self, date: str, forecast_kwh: float, recorded_at: datetime) -> bool:
        """Store the morning forecast for ``date`` - only the FIRST one wins.

        Bewusst nicht ueberschreibbar: die Zahl soll die Morgenprognose sein
        (erster Wert ab 06:00 Uhr Ortszeit), nach der man den Tag plant. Ein
        spaeterer Tick darf sie nicht mit dem inzwischen halb gemessenen
        Mittagswert ersetzen, sonst waere sie wieder das, was die Karte heute
        aus dem Recorder zieht - ein wandernder Durchschnitt.

        Returns True when a value was actually written.
        """
        conn = self._connect()
        try:
            cursor = conn.execute(
                """
                INSERT INTO solar_forecast_daily(date, forecast_kwh, forecast_at_utc)
                VALUES (?, ?, ?)
                ON CONFLICT(date) DO UPDATE SET
                    forecast_kwh = excluded.forecast_kwh,
                    forecast_at_utc = excluded.forecast_at_utc
                WHERE solar_forecast_daily.forecast_kwh IS NULL
                """,
                (date, float(forecast_kwh), _iso(recorded_at)),
            )
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    def record_forecast_actual(self, date: str, actual_kwh: float, recorded_at: datetime) -> None:
        """Store (or correct) the measured daily yield for ``date``.

        Anders als die Morgenprognose darf der Istwert nachgezogen werden: er
        wird aus den Viertelstundenzeilen derselben Datenbank summiert, und
        eine Zeile kann nach einem Neustart noch nachkommen.
        """
        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO solar_forecast_daily(date, actual_kwh, actual_at_utc)
                VALUES (?, ?, ?)
                ON CONFLICT(date) DO UPDATE SET
                    actual_kwh = excluded.actual_kwh,
                    actual_at_utc = excluded.actual_at_utc
                """,
                (date, float(actual_kwh), _iso(recorded_at)),
            )
            conn.commit()
        finally:
            conn.close()

    def get_forecast_day(self, date: str) -> dict[str, Any] | None:
        """Return one solar_forecast_daily row, or None."""
        conn = self._connect()
        try:
            row = conn.execute(
                """
                SELECT date, forecast_kwh, forecast_at_utc, actual_kwh, actual_at_utc
                FROM solar_forecast_daily WHERE date = ?
                """,
                (date,),
            ).fetchone()
        finally:
            conn.close()
        if not row:
            return None
        return {
            "date": row["date"],
            "forecast_kwh": row["forecast_kwh"],
            "forecast_at_utc": row["forecast_at_utc"],
            "actual_kwh": row["actual_kwh"],
            "actual_at_utc": row["actual_at_utc"],
        }

    def query_forecast_days(self, start_date: str, end_date: str) -> list[dict[str, Any]]:
        """Return solar_forecast_daily rows with start_date <= date < end_date."""
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT date, forecast_kwh, forecast_at_utc, actual_kwh, actual_at_utc
                FROM solar_forecast_daily
                WHERE date >= ? AND date < ?
                ORDER BY date ASC
                """,
                (start_date, end_date),
            ).fetchall()
        finally:
            conn.close()
        return [
            {
                "date": row["date"],
                "forecast_kwh": row["forecast_kwh"],
                "forecast_at_utc": row["forecast_at_utc"],
                "actual_kwh": row["actual_kwh"],
                "actual_at_utc": row["actual_at_utc"],
            }
            for row in rows
        ]

    def forecast_dates_missing_actual(self, before_date: str, limit: int = 14) -> list[str]:
        """Dates that already have a morning forecast but no measured yield yet.

        Nur Tage VOR ``before_date`` (in aller Regel: vor heute) - der
        laufende Tag ist noch nicht fertig erzeugt. Selbstheilend gedacht:
        wer einen Tag lang aus war, bekommt die fehlenden Istwerte beim
        naechsten Durchlauf nachgetragen, statt sie fuer immer zu verlieren.
        """
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT date FROM solar_forecast_daily
                WHERE date < ? AND forecast_kwh IS NOT NULL AND actual_kwh IS NULL
                ORDER BY date DESC LIMIT ?
                """,
                (before_date, int(limit)),
            ).fetchall()
        finally:
            conn.close()
        return [str(row["date"]) for row in rows]

    def sum_solar_kwh(self, start: datetime, end: datetime) -> float | None:
        """Total recorded solar energy in [start, end), or None if nothing is recorded.

        None und 0.0 sind hier ausdruecklich verschieden (Number(null)-Falle
        aus #206): "keine Zeile aufgezeichnet" darf nicht als "an dem Tag kam
        nichts" in eine Genauigkeitsrechnung eingehen.
        """
        conn = self._connect()
        try:
            row = conn.execute(
                """
                SELECT SUM(solar_kwh) AS solar_sum, COUNT(solar_kwh) AS solar_count
                FROM energy_price_history
                WHERE slot_start_utc >= ? AND slot_start_utc < ?
                """,
                (_iso(start), _iso(end)),
            ).fetchone()
        finally:
            conn.close()
        if not row or row["solar_count"] in (None, 0) or row["solar_sum"] is None:
            return None
        return float(row["solar_sum"])

    def prune_older_than(self, cutoff: datetime) -> int:
        """Clear the ENERGY columns of slots older than cutoff, keep the prices.

        ev_simulated (#250) faellt mit den ev-kWh: ohne kWh sagt das Flag
        nichts mehr aus, und ein zurueckbleibendes 0 waere die einzige Zeile
        der Datenbank, die "echt" behauptet, ohne eine einzige Kilowattstunde
        zu tragen.

        Frueher ein DELETE ganzer Zeilen - das haette ab ~Aug 2028 genau die
        Tagespreise geloescht, die die Amortisationskachel (fester Stichtag
        01.08.2026, unbegrenzt wachsendes Fenster) braucht, und Aufgabe #206
        waere schleichend zurueckgekommen: geprunte Tage wuerden wieder zum
        jeweils aktuellen Preis nachbewertet. Preiszeilen sind winzig
        (~35k Zeilen/Jahr) und bleiben deshalb fuer immer stehen; nur die
        Energiespalten werden genullt. Returns the number of rows cleared.
        """
        conn = self._connect()
        try:
            cursor = conn.execute(
                """
                UPDATE energy_price_history SET
                    grid_import_kwh = NULL,
                    grid_export_kwh = NULL,
                    solar_kwh = NULL,
                    battery_charge_kwh = NULL,
                    battery_discharge_kwh = NULL,
                    ev_charged_kwh = NULL,
                    ev_delivered_kwh = NULL,
                    ev_grid_kwh = NULL,
                    ev_storage_kwh = NULL,
                    ev_simulated = NULL
                WHERE slot_start_utc < ?
                  AND (
                    grid_import_kwh IS NOT NULL
                    OR grid_export_kwh IS NOT NULL
                    OR solar_kwh IS NOT NULL
                    OR battery_charge_kwh IS NOT NULL
                    OR battery_discharge_kwh IS NOT NULL
                    OR ev_charged_kwh IS NOT NULL
                    OR ev_delivered_kwh IS NOT NULL
                    OR ev_grid_kwh IS NOT NULL
                    OR ev_storage_kwh IS NOT NULL
                    OR ev_simulated IS NOT NULL
                  )
                """,
                (_iso(cutoff),),
            )
            conn.commit()
            return cursor.rowcount
        finally:
            conn.close()
