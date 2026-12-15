# FOXhome, Baustein 5a Stufe 1 (02.12.2026): die Ablage der Geraete (SQLite), ausserhalb des Kerns.
#
# Eigene Quelle seit Stufe 2 der Gliederung (09.12.2026, docs/gliederung_plan_2026-12-08.md, 7). Entstanden Wort fuer Wort aus FOXcore
# custom_components/foxcore/foxplugs_store.py (Commit 6fb9aec) mit werkzeuge/geraete_port.py. Abweichungen von damals sind im Text mit
# "FOXhome:" markiert. Das Werkzeug und die Gegenprobe gegen FOXcores Code (werkzeuge/geraete_gegenprobe.py) sind in Rente, zuletzt im
# Commit 1267de7. Die Datei wird jetzt direkt gepflegt.
"""Per-device state tracking for FOXplugs price-scheduled controllable loads.

Each configured Shelly-controlled appliance moves through a state machine
(see _step_device in ha_foxplugs.py): calibrating_standby -> calibrating_learning
-> idle -> armed -> scheduled -> running -> back to idle. Every field this
state machine needs to remember between ticks (standby baseline wattage,
learned cycle durations, dwell/cycle timers, the currently-scheduled price
block) lives in one row per device_key, mirroring foxdure_store.py's
per-device table - but exposed through a single generic get/set pair rather
than ~15 individual getter/setter methods, since almost every field here is
written together as one atomic state transition each tick (unlike FOXdure's
independent hysteresis flags, which are read/written from unrelated call
sites and benefit from being named methods).
"""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path
from typing import Any

# FOXhome: ohne homeassistant - die Ablage bekommt den Pfad ihrer Datei (siehe __init__).

DB_FILENAME = "foxhome_geraete.db"  # FOXhome: eine eigene Datei; FOXcores foxcore_foxplugs_state.db liest FOXhome erst zur Uebernahme, nur lesend

# Every FoxcoreFoxplugsStore(hass) call site constructs its own instance
# against the same on-disk file. Each individual method here is already a
# single atomic INSERT...ON CONFLICT DO UPDATE (or a plain SELECT), so the
# SQL layer itself is safe by construction - but ha_foxplugs.py's _tick()
# reads a device's full row (get_device_state), computes a partial update
# over a span that includes a BLOCKING switch.turn_on/off dispatch, and only
# then writes it back (set_device_state) - a manual-override dashboard click
# (async_set_foxplugs_device_override -> set_manual_override) landing in that
# window would have its change silently reverted by the tick's write of its
# now-stale snapshot (_step_device does echo manual_override back into its
# result dict, e.g. clearing it after consuming "run_now"). A process-wide
# RLock, held by _tick for each device's full read-to-write span (see
# ha_foxplugs.py) and by every store method here, closes that race the same
# way evvc_trip_store.py's _STATE_LOCK does for FOXevvc.
_STATE_LOCK = threading.RLock()

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS foxplugs_device_state (
    device_key TEXT PRIMARY KEY,
    state TEXT NOT NULL DEFAULT 'calibrating_standby',
    manual_override TEXT,
    standby_baseline_w REAL,
    standby_tracking_started_at REAL,
    standby_min_w REAL,
    standby_max_w REAL,
    cycles_logged_json TEXT NOT NULL DEFAULT '[]',
    learned_duration_minutes REAL,
    learned_slots INTEGER,
    dwell_started_at REAL,
    dwell_peak_power_w REAL,
    cycle_started_at REAL,
    below_baseline_since REAL,
    scheduled_start_utc TEXT,
    scheduled_end_utc TEXT,
    last_cycle_started_at REAL,
    last_cycle_ended_at REAL,
    last_cycle_duration_s REAL,
    updated_at_utc TEXT,
    arm_requested_at REAL,
    device_enabled INTEGER,
    allow_battery_supply INTEGER,
    pump_runs_completed_today INTEGER,
    pump_runs_reset_date TEXT
)
"""

# Umbau Programmwahl, Stufe 1 (Betreiberfreigabe 02.09.2026). Bis heute lernt
# FOXplugs EINEN Wert je Geraet - und der mischt Programme, die um Faktor 6,4
# auseinanderliegen (Trockner 2: 123,3 min Buegeltrocken gegen 19,2 min
# Zeitprogramm 20, gemessen aus den Rohzustaenden). Diese Tabelle nimmt das
# Gelernte je Programm auf.
#
# SCHLUESSEL ist (device_key, programm_id) mit der stabilen Kennung aus
# docs/programmstamm.csv (wm1-01, tr2-05, ...), NICHT dem Anzeigenamen und
# NICHT der Waehlerstellung.
#
# Gegen den NAMEN spricht, was der Dashboard-Chat am 02.09.2026 gezeigt hat:
# die heutigen Namen sind TRANSLITERATIONEN - "Buntwaesche 40",
# "Spuelen/Schleudern". Irgendwann repariert die jemand auf richtige Umlaute,
# und dann braeche jede gespeicherte Zeile. Nicht die Blende aendert sich,
# sondern unsere Abschrift davon.
#
# Gegen die WAEHLERSTELLUNG spricht dreierlei:
#   - 15 der 31 Zeilen haben ueberhaupt keine Stellungsnummer; Siemens und Neff
#     haben keinen nummerierten Waehler (fotografisch belegt im Programmstamm).
#   - die Nummern 1-4 kommen bei Waschmaschine 1 UND beim Trockner vor, waeren
#     also geraeteuebergreifend mehrdeutig.
#   - Trockner-Stellung 8 traegt DREI Zeilen (Zeitprogramm 10/20/30). Ein dict
#     ueber (geraet, stellung) haette zwei davon still verschluckt - und waere
#     dabei bei genau 29 Schluesseln gelandet, der Zahl aus dem urspruenglichen
#     Zuschnitt. Der Verlust haette wie Erfuellung ausgesehen.
# Festlegung des Betreibers vom 02.09.2026, docs/programmstamm.csv ist die
# Quelle; Namenseindeutigkeit je Geraet ist dort zugesichert.
#
# ACHTUNG fuer Stufe 2: learned_duration_minutes heisst hier ABSICHTLICH wie in
# der Geraetetabelle, damit derselbe Rechenweg beide fuellen kann. Wer eine
# Programmzeile spaeter in die Geraetezeile hineinmischt, muss wissen, dass die
# Laufzeitklammer (ha_foxplugs.py:2178) genau dieses Feld liest - ein
# VORGABEWERT darf dort niemals landen (Bauauflage, umbau_programmwahl_
# bestandsaufnahme.md). Deshalb hat diese Tabelle bewusst KEINE Spalte fuer
# vorgabe_min: der Vorgabewert ist statische Tabellendatei, kein Zustand, und
# eine Spalte dafuer waere eine zweite Wahrheit neben programmstamm.csv.
_CREATE_PROGRAM_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS foxplugs_program_state (
    device_key TEXT NOT NULL,
    programm_id TEXT NOT NULL,
    cycles_logged_json TEXT NOT NULL DEFAULT '[]',
    learned_duration_minutes REAL,
    learned_slots INTEGER,
    updated_at_utc TEXT,
    PRIMARY KEY (device_key, programm_id)
)
"""


class FoxcoreFoxplugsStore:
    """Thin synchronous SQLite wrapper - always call through hass.async_add_executor_job."""

    def __init__(self, pfad: Any) -> None:  # FOXhome: der Pfad der Datei statt hass (FOXcore: hass.config.path(".storage", DB_FILENAME))
        self._path = Path(pfad)

    def _connect(self) -> sqlite3.Connection:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._path)
        conn.execute(_CREATE_TABLE_SQL)
        # Zweite Tabelle im selben _connect, wie history_store.py seine drei
        # fuehrt. Sie hat keine ALTER-Kette, weil sie neu ist - jede kuenftige
        # Spalte gehoert unten zu add_column_if_missing, mit eigener Begruendung.
        conn.execute(_CREATE_PROGRAM_TABLE_SQL)
        # Stufe 1 legte die Spalte als "programm" an und meinte den
        # ANZEIGENAMEN; seit 2c82107 traegt der Programmstamm stabile
        # Kennungen und die Spalte heisst entsprechend.
        #
        # Der Wechsel ist gratis, weil die Tabelle NIE beschrieben wurde:
        # set_program_state hat bis heute keinen Aufrufer, das Lernen je
        # Programm ist Stufe 2. Aber "nie beschrieben" wird hier GEPRUEFT und
        # nicht angenommen. Stuenden Zeilen darin, truegen sie Namen, und ein
        # stilles Umbenennen der Spalte machte aus Namen Kennungen, die keine
        # sind - jede Zuordnung waere still falsch statt sichtbar kaputt.
        _prog_spalten = {
            row[1] for row in conn.execute("PRAGMA table_info(foxplugs_program_state)").fetchall()
        }
        if "programm" in _prog_spalten and "programm_id" not in _prog_spalten:
            _vorhanden = conn.execute("SELECT count(*) FROM foxplugs_program_state").fetchone()[0]
            if _vorhanden:
                raise sqlite3.IntegrityError(
                    "foxplugs_program_state traegt %d Zeile(n) unter der alten Spalte"
                    " 'programm' (Anzeigename). Die Umbenennung auf 'programm_id'"
                    " wuerde sie still zu Kennungen erklaeren, die sie nicht sind."
                    " Diese Zeilen muessen ueber den Programmstamm zugeordnet oder"
                    " mit reset_foxplugs_learning verworfen werden." % _vorhanden
                )
            conn.execute(
                "ALTER TABLE foxplugs_program_state RENAME COLUMN programm TO programm_id"
            )
        existing_columns = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}

        def add_column_if_missing(column: str, ddl: str) -> None:
            if column in existing_columns:
                return
            try:
                conn.execute(ddl)
            except sqlite3.OperationalError as err:
                # FOXplugs reads each configured device serially inside one
                # _tick() call (plain hass.states.get() lookups, no concurrent
                # per-device HTTP polling like ha_zendure_native.py), so this
                # race shouldn't actually occur here - kept only for
                # consistency with foxdure_store.py's defensive pattern in
                # case a future change parallelizes device handling.
                if "duplicate column name" not in str(err):
                    raise

        # Added after the first version of this table shipped - tracks when
        # the "Laden" dashboard button turned the Shelly on itself, so the
        # idle-state arm-wait (and its timeout) can be resumed across ticks.
        add_column_if_missing("arm_requested_at", "ALTER TABLE foxplugs_device_state ADD COLUMN arm_requested_at REAL")
        # Per-device master gate ("darf FOXplugs dieses Gerät überhaupt
        # steuern") - replaces the old household-wide foxplugs_active
        # dashboard toggle (that config setting still exists as a defense-
        # in-depth e-stop, just without a prominent button anymore) with a
        # per-device equivalent. NULL means "never touched" -> treated as
        # enabled (True) so existing devices aren't silently disabled the
        # first time this column appears.
        add_column_if_missing("device_enabled", "ALTER TABLE foxplugs_device_state ADD COLUMN device_enabled INTEGER")
        # Per-device opt-out of FOXdure's grid-protection correction (see
        # ha_foxdure.py's reconstructed_demand_w adjustment): NULL/False
        # (default) means a running device's own draw is excluded from the
        # demand signal that triggers battery discharge, so a price-scheduled
        # appliance run actually pulls from the grid instead of quietly being
        # covered by stored battery energy. True means the user has
        # deliberately chosen to let solar/battery help power this device too.
        add_column_if_missing(
            "allow_battery_supply", "ALTER TABLE foxplugs_device_state ADD COLUMN allow_battery_supply INTEGER"
        )
        # Seit Stufe 3b (11.12.2026) ungenutzt: die Pumpe ist weg, nichts schreibt die zwei Spalten mehr. Sie bleiben,
        # damit alte und neue Ablagen dieselben Spalten tragen.
        # Pump profile's daily-runs quota (see ha_foxplugs.py's pump-specific
        # idle/armed/running branches) - plain tick-loop bookkeeping fields,
        # read/written the same generic way as cycle_started_at etc. via
        # get_device_state/set_device_state, no dedicated get/set methods
        # needed since nothing outside the tick loop touches them directly.
        add_column_if_missing(
            "pump_runs_completed_today", "ALTER TABLE foxplugs_device_state ADD COLUMN pump_runs_completed_today INTEGER"
        )
        add_column_if_missing(
            "pump_runs_reset_date", "ALTER TABLE foxplugs_device_state ADD COLUMN pump_runs_reset_date TEXT"
        )
        # When FOXplugs actually switched the socket on for THIS run. The
        # start-up watchdog used to measure its grace period from
        # scheduled_start_utc, i.e. from the PLANNED block start - and the
        # block search was allowed to pick a block that had begun up to 15
        # minutes ago. On 2026-08-13 that left the dishwasher 38 of its 600
        # grace seconds and cut it after 43. The watchdog now reads this
        # column instead, so the clock always starts when the appliance
        # actually got power.
        add_column_if_missing("powered_at", "ALTER TABLE foxplugs_device_state ADD COLUMN powered_at REAL")
        # Failed-start bookkeeping. A start that never produced a cycle used
        # to drop the device back to "idle", destroying the only thing that
        # mattered - "this machine is loaded and its program is pressed" -
        # after which nobody re-planned it (2 h 39 min of silence on
        # 2026-08-13). It now returns to "armed" and retries, bounded by
        # these two columns. The timestamp also drives a time decay, so
        # failures scattered over weeks never accumulate into a permanent
        # block.
        add_column_if_missing(
            "failed_start_count", "ALTER TABLE foxplugs_device_state ADD COLUMN failed_start_count INTEGER"
        )
        add_column_if_missing(
            "last_failed_start_at", "ALTER TABLE foxplugs_device_state ADD COLUMN last_failed_start_at REAL"
        )
        # When the device entered "armed" (loaded and released by a human).
        # Not read yet - it is the anchor the per-profile deadlines will need
        # ("a loaded dryer must start within a few hours"), and recording it
        # from the start means those deadlines work for devices that were
        # already armed when that code ships.
        add_column_if_missing("armed_at", "ALTER TABLE foxplugs_device_state ADD COLUMN armed_at REAL")
        # #188: WARUM dieser Block gewaehlt wurde ("solar_block",
        # "night_shift_pays_off", "night_no_overflow", ...) und wie viel
        # direkte Solardeckung dabei erwartet wurde. Bewusst persistiert und
        # nicht nur als Tick-Telemetrie: die Notiz entsteht in genau EINEM Tick
        # (dem, der plant), danach laeuft das Geraet zwei Stunden im Zustand
        # "scheduled" - ohne Spalte waere die Begruendung 20 Sekunden nach der
        # Entscheidung verschwunden und die Abnahme ("Nachweis live: Attribut
        # scheduled_start_utc und plan_note der Geraetezeile") gar nicht
        # durchfuehrbar.
        add_column_if_missing("plan_note", "ALTER TABLE foxplugs_device_state ADD COLUMN plan_note TEXT")
        add_column_if_missing(
            "plan_solar_kwh", "ALTER TABLE foxplugs_device_state ADD COLUMN plan_solar_kwh REAL"
        )
        # #188: gemessene statt geschaetzter Laufenergie. Die Nachtregel muss
        # wissen, wie viel Reserve ein Nachtlauf ausgibt; FOXplugs lernte
        # bisher nur die DAUER eines Laufs, nie seine Energie. Die ersten
        # beiden Spalten sind der laufende Zaehler (Wh, plus Zeitstempel des
        # letzten Messwerts, aus dem sich der Abstand ergibt), die dritte der
        # daraus gleitend gelernte Wert. Zaehler und Lauf werden ueber
        # powered_at zusammengehalten - siehe _accumulate_cycle_energy.
        add_column_if_missing(
            "cycle_energy_wh", "ALTER TABLE foxplugs_device_state ADD COLUMN cycle_energy_wh REAL"
        )
        add_column_if_missing(
            "energy_sample_at", "ALTER TABLE foxplugs_device_state ADD COLUMN energy_sample_at REAL"
        )
        add_column_if_missing(
            "learned_cycle_kwh", "ALTER TABLE foxplugs_device_state ADD COLUMN learned_cycle_kwh REAL"
        )
        # #192: die ANLAUFSPITZE, dieselbe Bauform wie die Laufenergie eine
        # Zeile darueber - ein fluechtiger Zaehler fuer den laufenden Lauf und
        # ein dauerhafter Lernwert. Gebraucht wird sie fuer die Frage, ob die
        # Speicherflotte einen geplanten Lauf ueberhaupt tragen kann: die
        # gemessenen Spitzen (Spuelmaschine 2323 W, Waschmaschine 2177 W)
        # liegen ueber dem, was die Flotte ohne den AC-Speicher abgeben kann.
        # dwell_peak_power_w daneben ist ausdruecklich NICHT dasselbe - das ist
        # der fluechtige Zwischenwert der Verweilmessung und wird nach jedem
        # Zyklus geleert.
        # learned_peak_power_w ist ein MAXIMUM ueber die Laeufe, kein
        # gleitender Mittelwert (Begruendung in _credit_cycle_energy).
        add_column_if_missing(
            "cycle_peak_power_w", "ALTER TABLE foxplugs_device_state ADD COLUMN cycle_peak_power_w REAL"
        )
        add_column_if_missing(
            "learned_peak_power_w", "ALTER TABLE foxplugs_device_state ADD COLUMN learned_peak_power_w REAL"
        )
        # Umbau Programmwahl, Stufe 2: WELCHES Programm gerade gewaehlt ist,
        # als stabile Kennung aus docs/programmstamm.csv (wm1-01, tr2-05, ...).
        # Ohne diese Spalte kann nichts je Programm gelernt werden - zur
        # Laufzeit weiss FOXplugs sonst nur, DASS etwas laeuft.
        #
        # selected_program_at ist kein Schmuck, sondern traegt zwei Regeln:
        #   - der Verfall nach PROGRAM_SELECTION_TTL_HOURS, damit eine Vorwahl
        #     am Abend fuer den naechsten Morgen noch traegt, eine vergessene
        #     aber nicht ewig steht.
        #   - die Anzeige "gewaehlt vor 5 Minuten" in der Geraetekachel.
        # Beide Felder werden nach jedem gutgeschriebenen Zyklus geleert.
        # Begruendung dafuer steht bei PROGRAM_SELECTION_TTL_HOURS in
        # ha_foxplugs.py: ein FALSCH einsortierter Lauf ist unsichtbar, ein
        # fehlender nicht.
        add_column_if_missing(
            "selected_program_id", "ALTER TABLE foxplugs_device_state ADD COLUMN selected_program_id TEXT"
        )
        add_column_if_missing(
            "selected_program_at", "ALTER TABLE foxplugs_device_state ADD COLUMN selected_program_at REAL"
        )
        # Was ZULETZT gewaehlt war - ueberlebt den Lauf und den Verfall.
        # Auf Wunsch des Dashboard-Chats, mit einer Begruendung, die ich nicht
        # hatte: auf einem Wandtablett ist "wie letztes Mal" der haeufigste
        # Fall, und die Karte kann ihn ohne diese Spalte nicht liefern. Im
        # Browser abgelegt stuende er auf jedem der fuenf Tabletts anders und
        # waere nach dem Neuladen weg.
        #
        # Er ist ausdruecklich KEIN zweiter Traeger fuer die Wahl: nichts liest
        # ihn zurueck, weder Planung noch Lernen. Er fuellt ein Feld vor, das
        # ein Mensch bestaetigt. Deshalb ueberlebt er auch das Zuruecksetzen -
        # anders als manual_override, das eine SCHALTHANDLUNG ausloesen kann,
        # kann ein Vorschlag nichts falsch einsortieren.
        add_column_if_missing(
            "last_selected_program_id",
            "ALTER TABLE foxplugs_device_state ADD COLUMN last_selected_program_id TEXT",
        )
        # Wie oft ein Lauf als zu kurz verworfen wurde. Betreiberentscheidung
        # 02.09.2026 ("kleiner 10 verwerfen") - und der Zaehler gehoert dazu,
        # weil sonst ein Programm, dessen echte Laeufe unter der Grenze liegen,
        # NIE fertig lernt und niemand erfaehrt warum.
        add_column_if_missing(
            "discarded_short_cycles",
            "ALTER TABLE foxplugs_device_state ADD COLUMN discarded_short_cycles INTEGER",
        )
        # Laeufe, die lang genug waren, aber ohne gueltige Programmwahl liefen -
        # es wurde also NICHTS je Programm gelernt. Betreiberabsprache
        # 03.09.2026: der Haushalt waehlt kuenftig vor jedem Lauf das Programm.
        # Damit haengt das Lernen an einem Menschen, und ein Vergessen ist der
        # neue stille Ausfall: die Maschine laeuft, alles sieht richtig aus, und
        # die Programmzeile bekommt nichts. Der Zaehler macht es sichtbar,
        # genauso wie discarded_short_cycles das Verwerfen sichtbar macht.
        add_column_if_missing(
            "runs_without_program",
            "ALTER TABLE foxplugs_device_state ADD COLUMN runs_without_program INTEGER",
        )
        add_column_if_missing(
            "last_run_without_program_at",
            "ALTER TABLE foxplugs_device_state ADD COLUMN last_run_without_program_at REAL",
        )
        _befehlsspalten_nachziehen(_sperrspalte_nachziehen(conn)); _sperrfensterspalten_nachziehen(conn); _laufspalten_nachziehen(conn); _nachlaufspalten_nachziehen(conn); _einschaltspalten_nachziehen(conn); _sonne_morgen_spalte_nachziehen(conn); _stufe1_spalten_nachziehen(conn); _pausenspalten_nachziehen(conn); _kettenspalten_nachziehen(conn); _gleichlaufspalten_nachziehen(conn); _programmliste_nachziehen(conn); _hauptschalterspalten_nachziehen(conn); _endespalten_nachziehen(conn); _knitterspalten_nachziehen(conn); _nullwattspalten_nachziehen(conn); return _handlaufspalten_nachziehen(_programmspalten_nachziehen(conn))  # 1b-2/2b/15.09./19.09./Stufe 4/Regel P 27.09./Stufe 3 29.09./Hauptschalter 01.10./Ende sofort 19.10./Knitterschutz-Zeichen 30.10.: Dateiende

    def get_device_state(self, device_key: str) -> dict[str, Any] | None:
        """Return this device's full persisted row as a dict, or None if never seen."""
        with _STATE_LOCK:
            conn = self._connect()
            try:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT * FROM foxplugs_device_state WHERE device_key = ?",
                    (device_key,),
                ).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def all_device_keys(self) -> list[str]:
        """Alle device_keys, fuer die ueberhaupt eine Zeile existiert.

        Aufgabe #245, Schritt 2: bis zum 21.08.2026 gab es keinen Weg, den
        Inhalt der Tabelle gegen die konfigurierte Geraeteliste zu halten -
        remove_device existierte, wurde aber nirgends aufgerufen, und
        entfernte Geraete hinterliessen ihre Zeile fuer immer. Gemessen am
        selben Tag: vier von fuenf Zeilen waren Waisen.
        """
        with _STATE_LOCK:
            conn = self._connect()
            try:
                return [
                    str(row[0])
                    for row in conn.execute("SELECT device_key FROM foxplugs_device_state")
                ]
            finally:
                conn.close()

    def set_device_state(self, device_key: str, **fields: Any) -> None:
        """Upsert - only the columns passed in `fields` are touched.

        SQLite's ON CONFLICT ... DO UPDATE SET needs one `col = excluded.col`
        clause per column that should actually change - built dynamically
        from whatever keys the caller passed, so a partial update (e.g. just
        `manual_override`) never clobbers unrelated columns back to NULL/0.
        """
        if not fields:
            return
        columns = ["device_key", *fields.keys()]
        placeholders = ", ".join("?" for _ in columns)
        update_clause = ", ".join(f"{key} = excluded.{key}" for key in fields)
        with _STATE_LOCK:
            conn = self._connect()
            try:
                conn.execute(
                    f"""
                    INSERT INTO foxplugs_device_state({", ".join(columns)})
                    VALUES ({placeholders})
                    ON CONFLICT(device_key) DO UPDATE SET {update_clause}
                    """,
                    (device_key, *fields.values()),
                )
                conn.commit()
            finally:
                conn.close()

    def get_manual_override(self, device_key: str) -> str | None:
        with _STATE_LOCK:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT manual_override FROM foxplugs_device_state WHERE device_key = ?",
                    (device_key,),
                ).fetchone()
                return row[0] if row else None
            finally:
                conn.close()

    def set_manual_override(self, device_key: str, value: str | None) -> None:
        with _STATE_LOCK:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO foxplugs_device_state(device_key, manual_override)
                    VALUES (?, ?)
                    ON CONFLICT(device_key) DO UPDATE SET manual_override = excluded.manual_override
                    """,
                    (device_key, value),
                )
                conn.commit()
            finally:
                conn.close()

    def get_device_enabled(self, device_key: str) -> bool:
        """Whether FOXplugs is allowed to control this device at all - the
        per-device master gate. Defaults to True (never-seen-before device,
        or an existing device from before this column existed)."""
        with _STATE_LOCK:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT device_enabled FROM foxplugs_device_state WHERE device_key = ?",
                    (device_key,),
                ).fetchone()
                return True if row is None or row[0] is None else bool(row[0])
            finally:
                conn.close()

    def set_device_enabled(self, device_key: str, value: bool) -> None:
        with _STATE_LOCK:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO foxplugs_device_state(device_key, device_enabled)
                    VALUES (?, ?)
                    ON CONFLICT(device_key) DO UPDATE SET device_enabled = excluded.device_enabled
                    """,
                    (device_key, 1 if value else 0),
                )
                conn.commit()
            finally:
                conn.close()

    def get_allow_battery_supply(self, device_key: str) -> bool:
        """Whether this device is exempted from FOXdure's grid-protection
        correction. Defaults to False (protected/grid-only) - a never-seen
        device keeps the safer default rather than silently allowing battery
        discharge to cover it."""
        with _STATE_LOCK:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT allow_battery_supply FROM foxplugs_device_state WHERE device_key = ?",
                    (device_key,),
                ).fetchone()
                return False if row is None or row[0] is None else bool(row[0])
            finally:
                conn.close()

    def set_allow_battery_supply(self, device_key: str, value: bool) -> None:
        with _STATE_LOCK:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO foxplugs_device_state(device_key, allow_battery_supply)
                    VALUES (?, ?)
                    ON CONFLICT(device_key) DO UPDATE SET allow_battery_supply = excluded.allow_battery_supply
                    """,
                    (device_key, 1 if value else 0),
                )
                conn.commit()
            finally:
                conn.close()

    def set_selected_program(
        self, device_key: str, programm_id: str | None, now_ts: float | None
    ) -> None:
        """Welches Programm der Bediener gerade gewaehlt hat, oder None zum Leeren.

        Der Zeitstempel kommt vom AUFRUFER und wird hier nicht gebildet - wie
        ueberall in dieser Ablage. Sie kennt keine Uhr, sonst waere sie in
        Tests nicht mehr stellbar.

        programm_id=None leert beide Felder in einem Zug. Das ist der Weg fuer
        "Handlauf": kein Programm gewaehlt heisst, es wird nichts gelernt
        (Festlegung des Betreibers).
        """
        with _STATE_LOCK:
            conn = self._connect()
            try:
                if programm_id:
                    # last_selected_program_id wird NUR beim Setzen
                    # mitgeschrieben, nie beim Leeren - sonst waere er nach dem
                    # ersten Lauf wieder leer und damit nutzlos.
                    conn.execute(
                        """
                        INSERT INTO foxplugs_device_state(
                            device_key, selected_program_id, selected_program_at,
                            last_selected_program_id)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(device_key) DO UPDATE SET
                            selected_program_id = excluded.selected_program_id,
                            selected_program_at = excluded.selected_program_at,
                            last_selected_program_id = excluded.last_selected_program_id
                        """,
                        (device_key, programm_id, now_ts, programm_id),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO foxplugs_device_state(
                            device_key, selected_program_id, selected_program_at)
                        VALUES (?, NULL, NULL)
                        ON CONFLICT(device_key) DO UPDATE SET
                            selected_program_id = NULL,
                            selected_program_at = NULL
                        """,
                        (device_key,),
                    )
                conn.commit()
            finally:
                conn.close()

    # --- Programmablage (Umbau Stufe 1) ------------------------------------

    def get_program_state(self, device_key: str, programm_id: str) -> dict[str, Any] | None:
        """Die Zeile eines Programms, oder None wenn es noch keine gibt."""
        with _STATE_LOCK:
            conn = self._connect()
            try:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT * FROM foxplugs_program_state WHERE device_key = ? AND programm_id = ?",
                    (device_key, programm_id),
                ).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def set_program_state(self, device_key: str, programm_id: str, **fields: Any) -> None:
        """Upsert je Programm - dieselbe Bauform wie set_device_state.

        Auch hier gilt: Spaltennamen werden interpoliert, Werte parametrisiert.
        Ein Tippfehler im Feldnamen sprengt das Statement mit OperationalError,
        er wird nicht still verschluckt.
        """
        if not fields:
            return
        columns = ["device_key", "programm_id", *fields.keys()]
        placeholders = ", ".join("?" for _ in columns)
        update_clause = ", ".join(f"{key} = excluded.{key}" for key in fields)
        with _STATE_LOCK:
            conn = self._connect()
            try:
                conn.execute(
                    f"""
                    INSERT INTO foxplugs_program_state({", ".join(columns)})
                    VALUES ({placeholders})
                    ON CONFLICT(device_key, programm_id) DO UPDATE SET {update_clause}
                    """,
                    (device_key, programm_id, *fields.values()),
                )
                conn.commit()
            finally:
                conn.close()

    def all_program_states(self, device_key: str) -> dict[str, dict[str, Any]]:
        """Alle Programmzeilen dieses Geraets, in EINER Abfrage, nach Kennung.

        Anlass 04.09.2026: die gelernten Dauern je Programm standen in dieser
        Tabelle und in KEINER Anzeige. Um zu sehen, ob eine Gutschrift gebucht
        wurde, musste der Operator die Datei auf der Box mit sqlite3 oeffnen -
        an einem Abend zweimal. Berechnet, gespeichert, unsichtbar; im Projekt
        an diesem Abend der sechste Fall derselben Form.

        Bewusst EINE Abfrage statt all_program_ids() plus je ein
        get_program_state(): der Tick ruft das je Geraet einmal, und neun
        Programme des Waschmaschinenstamms waeren neun Abfragen pro Geraet und
        Takt statt einer.
        """
        with _STATE_LOCK:
            conn = self._connect()
            try:
                conn.row_factory = sqlite3.Row
                return {
                    str(row["programm_id"]): dict(row)
                    for row in conn.execute(
                        "SELECT * FROM foxplugs_program_state WHERE device_key = ?",
                        (device_key,),
                    )
                }
            finally:
                conn.close()

    def all_program_ids(self, device_key: str) -> list[str]:
        """Kennungen, fuer die dieses Geraet ueberhaupt eine Zeile hat.

        Bis Stufe 2 steht, ist das IMMER leer - es schreibt noch niemand. Genau
        deshalb gibt es die Methode schon jetzt: sie macht die Leere sichtbar,
        statt sie zu verschweigen.
        """
        with _STATE_LOCK:
            conn = self._connect()
            try:
                return [
                    str(row[0])
                    for row in conn.execute(
                        "SELECT programm_id FROM foxplugs_program_state WHERE device_key = ? ORDER BY programm_id",
                        (device_key,),
                    )
                ]
            finally:
                conn.close()

    def reset_program(self, device_key: str, programm_id: str) -> int:
        """Das Gelernte EINES Programms wegwerfen. Gibt die Zahl der Zeilen zurueck.

        Der Rueckgabewert ist kein Schmuck: bis Stufe 2 steht, gibt es keine
        Programmzeilen, und dieser Aufruf loescht dann 0. Ohne die Zahl waere
        ein wirkungsloser Aufruf von einem wirksamen nicht zu unterscheiden -
        und der Aufrufer haette keinen Anlass, im Protokoll nachzusehen.
        """
        with _STATE_LOCK:
            conn = self._connect()
            try:
                cur = conn.execute(
                    "DELETE FROM foxplugs_program_state WHERE device_key = ? AND programm_id = ?",
                    (device_key, programm_id),
                )
                conn.commit()
                return int(cur.rowcount or 0)
            finally:
                conn.close()

    def reset_device_learning(self, device_key: str) -> dict[str, int]:
        """ALLES Gelernte eines Geraets wegwerfen und die Kalibrierung neu beginnen.

        Bis heute ging Nachlernen nur ueber das Loeschen der ganzen Zeile: ein
        Geraet aus foxplugs_devices nehmen, den Waisenlauf abwarten, wieder
        eintragen. Der Grund ist strukturell - learned_duration_minutes entsteht
        an genau einer Stelle (ha_foxplugs.py:1256), im selben update, das
        state="idle" setzt, und calibrating_standby wird NIRGENDS zugewiesen; er
        entsteht nur als Vorgabe fuer eine fehlende Zeile. Gemessen 02.09.2026:
        Trockner 2 steht auf 76,87 min, einem Wert, den keiner seiner fuenf
        Kalibrierlaeufe beschreibt.

        Geleert werden die sechs dauerhaften Lernwerte, alle fluechtigen Zaehler
        des laufenden Zyklus und die Planungsnotizen. NICHT geleert werden
        device_enabled, allow_battery_supply und die Pumpenquote - das ist
        Konfiguration und Betriebsbuchhaltung, kein Gelerntes.

        manual_override WIRD geleert, und das ist eine bewusste Ausnahme von der
        Regel "nur Gelerntes anfassen": ha_foxplugs.py:1407 fuehrt "run_now"
        schon im Zweig calibrating_learning aus. Ein stehengebliebener Befehl
        wuerde also nach dem Zuruecksetzen die Dose einschalten, sobald das
        Geraet die Standby-Messung hinter sich hat - eine Schalthandlung, die
        niemand angefordert hat. Ein wartender Befehl ist kein Zustand, den man
        ueber ein "wirf alles weg" hinwegrettet.

        Der Aufrufer muss vorher pruefen, dass das Geraet NICHT laeuft - siehe
        reset_verweigerungsgrund in ha_foxplugs.py. Diese Methode prueft es nicht
        selbst: sie ist die Ablage, nicht die Entscheidung.
        """
        felder = {
            # die sechs dauerhaften Lernwerte
            "standby_baseline_w": None,
            "cycles_logged_json": "[]",
            "learned_duration_minutes": None,
            "learned_slots": None,
            "learned_cycle_kwh": None,
            "learned_peak_power_w": None,
            # Standby-Messung
            "standby_tracking_started_at": None,
            "standby_min_w": None,
            "standby_max_w": None,
            # laufender Zyklus
            "cycle_started_at": None,
            "below_baseline_since": None,
            "cycle_energy_wh": None,
            "energy_sample_at": None,
            "cycle_peak_power_w": None,
            "dwell_started_at": None,
            "dwell_peak_power_w": None, "handlauf_seit": None, "handlauf_ruhe_seit": None, "sperre_ruhe_seit": None, "sperre_fenster": None, "sperre_wahl_at": None, "lauf_arbeit_s": None, "lauf_arbeit_at": None, "lauf_gutschrift_bis": None, "ruhe_stoss_seit": None, "ruhe_band_seit": None, "einschalten_offen_seit": None, "einschalten_versuche": None, "ende_gemeldet_um": None, "umladefrist_aus_at": None, "lauf_pausen_json": None, "ruhe_aus_seit": None, "lauf_gesehen_at": None, "lauf_beobachtet_ab": None, "pause_kurz_s": None, "pause_kurz_band_w": None, "schluss_aus_json": None, **{k: None for k, _t in _ENDESPALTEN_GERAET_1910}, **{k: None for k, _t in _KNITTERSPALTEN_3010}, **{k: None for k, _t in _NULLWATTSPALTEN_0611}, **{k: None for k, _t in _KETTENSPALTEN_2809}, **{k: None for k, _t in _GLEICHLAUFSPALTEN_2909},
            "powered_at": None,
            # Planung und Freigabe
            "scheduled_start_utc": None,
            "scheduled_end_utc": None,
            "arm_requested_at": None,
            "armed_at": None,
            "plan_note": None,
            "plan_solar_kwh": None,
            "failed_start_count": None,
            "last_failed_start_at": None,
            # letzter Lauf
            "last_cycle_started_at": None,
            "last_cycle_ended_at": None,
            "last_cycle_duration_s": None,
            # siehe Docstring
            "manual_override": None, "betriebsart": None, "termin_fertig_um": None, "sonne_morgen_tag": None,
            # Dieselbe Begruendung wie beim Uebersteuerungsbefehl: die
            # Programmwahl ist ein wartender Bedienerwunsch, kein Gelerntes.
            # Bliebe sie stehen, waere der erste Lauf der NEUEN Kalibrierung
            # unter einem Programm einsortiert, das der Bediener vor dem
            # Zuruecksetzen gemeint hatte.
            "selected_program_id": None,
            "selected_program_at": None,
            "state": "calibrating_standby",
        }
        spalten = ", ".join(f"{k} = ?" for k in felder)
        with _STATE_LOCK:
            conn = self._connect()
            try:
                geraet = conn.execute(
                    f"UPDATE foxplugs_device_state SET {spalten} WHERE device_key = ?",
                    (*felder.values(), device_key),
                )
                programme = conn.execute(
                    "DELETE FROM foxplugs_program_state WHERE device_key = ?",
                    (device_key,),
                )
                conn.commit()
                return {
                    "geraetezeilen": int(geraet.rowcount or 0),
                    "programmzeilen": int(programme.rowcount or 0),
                }
            finally:
                conn.close()

    def remove_device(self, device_key: str) -> None:
        """Drop a device's row entirely - used when a device is removed from foxplugs_devices."""
        with _STATE_LOCK:
            conn = self._connect()
            try:
                conn.execute("DELETE FROM foxplugs_device_state WHERE device_key = ?", (device_key,))
                # Die Programmzeilen gehen mit, auf DERSELBEN Verbindung und vor
                # demselben commit - sonst ueberleben sie das Entfernen des
                # Geraets und sind beim Wiedereinhaengen sofort wieder scharf,
                # unter einer Geraetezeile, die frisch in calibrating_standby
                # steht. Das waere kein Verlust, sondern die Auferstehung
                # veralteter Kalibrierung.
                #
                # Bewusst KEIN eigener Waisenlauf fuer Programme: remove_device
                # wird ausschliesslich aus orphan_device_keys gerufen und erbt
                # damit dessen Schutz "eine leere Geraeteliste loescht nichts".
                # Ein zweiter Waisenlauf ueber die Programmnamen haette diesen
                # Schutz nicht - ein Tippfehler in einem device_key liesse jedes
                # Nachschlagen leer zurueckfallen, und ALLE Programmzeilen
                # dieses Geraets gaelten als Waisen.
                conn.execute("DELETE FROM foxplugs_program_state WHERE device_key = ?", (device_key,))
                conn.commit()
            finally:
                conn.close()

    # --- die Sperre je Geraet (Stufe 1b-2, Baustufe 3) ----------------------

    def get_sperre_aktiv(self, device_key: str) -> bool:
        """Ist die Sperre dieses Geraets scharf? Vorgabe False.

        Anders als device_enabled faellt eine unbekannte oder alte Zeile auf FALSE
        zurueck, nicht auf True: eine Zeile aus der Zeit vor dieser Spalte, ein
        frisches Geraet und eine Datenbank, die die Spalte nicht kennt, verhalten
        sich wie bis 6abd5ea. Scharf wird die Sperre nur, wenn jemand sie
        ausdruecklich scharf schaltet (Stufe 2b, Betreiber).
        """
        with _STATE_LOCK:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT sperre_aktiv FROM foxplugs_device_state WHERE device_key = ?",
                    (device_key,),
                ).fetchone()
                return False if row is None or row[0] is None else bool(row[0])
            finally:
                conn.close()

    def set_sperre_aktiv(self, device_key: str, value: bool) -> None:
        """Die Sperre je Geraet scharf schalten oder loesen (Wartungsdienst set_foxplugs_sperre).

        Eine Einstellung des Betreibers, kein Gelerntes: reset_device_learning
        laesst sie deshalb ausdruecklich stehen - ein Zuruecksetzen der
        Kalibrierung darf ein scharf geschaltetes Geraet nicht still entsperren.
        """
        with _STATE_LOCK:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO foxplugs_device_state(device_key, sperre_aktiv)
                    VALUES (?, ?)
                    ON CONFLICT(device_key) DO UPDATE SET sperre_aktiv = excluded.sperre_aktiv
                    """,
                    (device_key, 1 if value else 0),
                )
                conn.commit()
            finally:
                conn.close()

    # --- die Programmliste (Stufe 4, Betreiberentscheidungen 16.09.2026) ------
    # Regeln, Begruendung und Grenzen stehen am Dateiende (PROGRAMMLISTE) und in ha_foxplugs.py (Dateiende, Stufe 4).
    # Die Ablage entscheidet hier nichts: ob eine Aenderung erlaubt ist, prueft programm_pflegen unter _STATE_LOCK.

    def programmliste_lesen(self) -> list[dict[str, Any]]:
        """Die Programmliste aller Geraete, nach Reihenfolge, wie sie in der Ablage steht. Seit Stufe 3c der einzige Weg:
        befuellt wird nichts mehr, ein neuer Haushalt startet leer."""
        with _STATE_LOCK:
            conn = self._connect()
            try:
                return _programmliste_zeilen(conn)
            finally:
                conn.close()

    def programm_anlegen(
        self, device_key: str, name: str, stellung: str | None, dauer_min_von: float | None, dauer_min_bis: float | None
    ) -> str:
        """Ein neues Programm ans Ende der Liste dieses Geraets, quelle "betreiber". Gibt die NEUE Kennung zurueck.

        Die Kennung wird nie wiederverwendet: die Nummer kommt aus dem Zaehler in foxplugs_meta, der nur waechst,
        und liegt ueber jeder Nummer, die in Liste, Lernzeilen oder Geraetezeilen (Wahl, zuletzt gewaehlt) steht.
        """
        with _STATE_LOCK:
            conn = self._connect()
            try:
                programm_id = _neue_programm_id(conn, device_key)
                reihenfolge = int(conn.execute("SELECT COALESCE(MAX(reihenfolge), 0) FROM foxplugs_programme").fetchone()[0]) + 1
                conn.execute(
                    "INSERT INTO foxplugs_programme(device_key, programm_id, reihenfolge, name, stellung, dauer_min_von,"
                    " dauer_min_bis, ausgeblendet, quelle) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 'betreiber')",
                    (device_key, programm_id, reihenfolge, name, stellung, dauer_min_von, dauer_min_bis),
                )
                conn.commit()
                return programm_id
            finally:
                conn.close()

    def programm_setzen(self, device_key: str, programm_id: str, **felder: Any) -> int:
        """Felder EINER Zeile der Programmliste setzen. Gibt die Zahl der getroffenen Zeilen zurueck (0 = gibt es nicht).

        Nur die Spalten aus PROGRAMMLISTE_SETZBAR - die Namen werden in das SQL eingesetzt, deshalb eine feste
        Liste statt "was der Aufrufer schickt". Kennung, Geraet und Reihenfolge sind nicht setzbar: die Kennung ist
        die Adresse der gelernten Werte, ein Umbenennen aendert nur den Namen.
        """
        fremd = sorted(set(felder) - set(PROGRAMMLISTE_SETZBAR))
        if fremd:
            raise ValueError("nicht setzbare Spalte(n) der Programmliste: %s" % ", ".join(fremd))
        if not felder:
            return 0
        spalten = ", ".join(f"{k} = ?" for k in felder)
        with _STATE_LOCK:
            conn = self._connect()
            try:
                cur = conn.execute(
                    f"UPDATE foxplugs_programme SET {spalten} WHERE device_key = ? AND programm_id = ?",
                    (*felder.values(), device_key, programm_id),
                )
                conn.commit()
                return int(cur.rowcount or 0)
            finally:
                conn.close()

    def programm_loeschen(self, device_key: str, programm_id: str) -> dict[str, int]:
        """Ein Programm ENDGUELTIG loeschen - samt seiner gelernten Werte, in EINER Transaktion.

        Dazu faellt die Kennung aus der Geraetezeile, wo sie nur noch als Vorschlag (last_selected_program_id)
        oder als verfallene Wahl steht - sonst schlaege die Karte ein Programm vor, das es nicht mehr gibt. Ob die
        Wahl GUELTIG ist oder ein Lauf mit dem Programm laeuft, prueft der Aufrufer vorher (programm_pflegen): diese
        Methode loescht auch eine gueltige Wahl, wenn man sie laesst.
        """
        with _STATE_LOCK:
            conn = self._connect()
            try:
                liste = conn.execute(
                    "DELETE FROM foxplugs_programme WHERE device_key = ? AND programm_id = ?", (device_key, programm_id)
                )
                gelernt = conn.execute(
                    "DELETE FROM foxplugs_program_state WHERE device_key = ? AND programm_id = ?", (device_key, programm_id)
                )
                zuletzt = conn.execute(
                    "UPDATE foxplugs_device_state SET last_selected_program_id = NULL"
                    " WHERE device_key = ? AND last_selected_program_id = ?", (device_key, programm_id)
                )
                wahl = conn.execute(
                    "UPDATE foxplugs_device_state SET selected_program_id = NULL, selected_program_at = NULL"
                    " WHERE device_key = ? AND selected_program_id = ?", (device_key, programm_id)
                )
                conn.commit()
                return {
                    "listenzeilen": int(liste.rowcount or 0),
                    "programmzeilen": int(gelernt.rowcount or 0),
                    "zuletzt_gewaehlt": int(zuletzt.rowcount or 0),
                    "wahl": int(wahl.rowcount or 0),
                }
            finally:
                conn.close()


# ----------------------------------------------------------------------
# Stufe 1a der Programmwahl-Bedienung (11.09.2026): Energie und Spitze JE
# PROGRAMM. Die Programmtabelle lernte bis hierhin nur die Dauer; Energie und
# Spitze standen nur in der Geraetezeile, gemittelt ueber alle Programme.
# Gelesen werden die neuen Spalten erst mit den Lastprofilen (Bauplan,
# docs/bauplan_foxplugs_bedienung_2026-09-11.md).
#
# Eigene Nachzieh-Funktion statt add_column_if_missing: jene prueft nur die
# Geraetetabelle. Aufgerufen am Ende von _connect, damit die Zeilen darueber
# stehen bleiben (sieben Verweise zeigen in diese Datei).
_PROGRAMMSPALTEN_1A = (
    ("energies_logged_json", "TEXT"),
    ("learned_cycle_kwh", "REAL"),
    ("learned_peak_power_w", "REAL"),
    ("last_run_at", "REAL"),
)


def _programmspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_program_state)").fetchall()}
    for spalte, typ in _PROGRAMMSPALTEN_1A:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_program_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# Stufe 1b, Entwurf A (11.09.2026): der Handlauf-Merker der Geraetezeile
# (ha_foxplugs.py handlauf_fortschreiben). Zwei Zeitstempel, nur im Zustand idle
# beschrieben. NULL heisst "kein Handlauf bekannt"; eine Zeile aus der Zeit vor
# den Spalten verhaelt sich also wie bisher. Eigene Nachzieh-Funktion wie
# _programmspalten_nachziehen, aufgerufen am Ende von _connect, damit die Zeilen
# darueber stehen bleiben.
_HANDLAUFSPALTEN_1B = (
    ("handlauf_seit", "REAL"),
    ("handlauf_ruhe_seit", "REAL"),
)


def _handlaufspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _HANDLAUFSPALTEN_1B:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# Stufe 1b-2, Baustufe 1 (11.09.2026): die Betriebsart eines Auftrags
# (ha_foxplugs.py befehl_felder, betriebsart_nach_takt). betriebsart ist
# automatik|termin|jetzt|hand, termin_fertig_um ein Zeitstempel (Termin "fertig um").
# Geschrieben vom Dienst foxplugs_befehl, geleert vom Takt, sobald der Auftrag endet.
# NULL heisst "kein Auftrag des Dienstes"; eine Zeile aus der Zeit vor den Spalten
# verhaelt sich wie bisher. Eigene Nachzieh-Funktion nach dem Muster von
# _handlaufspalten_nachziehen, aufgerufen in _connect auf derselben Zeile wie jene,
# damit darueber keine Zeile wandert.
_BEFEHLSSPALTEN_1B2 = (
    ("betriebsart", "TEXT"),
    ("termin_fertig_um", "REAL"),
)


def _befehlsspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _BEFEHLSSPALTEN_1B2:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# Stufe 1b-2, Baustufe 3 (12.09.2026): die Sperre JE GERAET (ha_foxplugs.py
# sperre_takt). NULL heisst aus, und aus ist die Vorgabe - gebaut und geprueft in
# dieser Stufe, scharf geschaltet erst in Stufe 2b, je Geraet, durch den Betreiber
# (Wartungsdienst foxcore.set_foxplugs_sperre). Deshalb eine eigene Spalte und
# keine Einstellung: sie gilt je Geraet, nicht fuer FOXplugs als Ganzes.
#
# Sie steht in der GERAETEtabelle neben device_enabled, wird aber von
# reset_device_learning NICHT geleert (siehe set_sperre_aktiv): sie ist eine
# Entscheidung des Betreibers, kein gelernter Wert.
_SPERRSPALTE_1B2 = (
    ("sperre_aktiv", "INTEGER"),
)


def _sperrspalte_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _SPERRSPALTE_1B2:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# Stufe 2b (12.09.2026): die drei Merkspalten der scharfen Sperre, geschrieben
# allein von ha_foxplugs.sperre_nach_takt.
#   sperre_ruhe_seit  traegt den Ruhebeginn ueber das Ende des Handlauf-Merkers
#                     hinaus (SPERRE_RUHE_MINUTEN) - die Gnadenfrist, mit der die
#                     Sperre eine stromarme Programmphase nicht abschneidet.
#   sperre_fenster    die Phase des Stromfensters: gesehen | aus | verbraucht.
#   sperre_wahl_at    die Programmwahl, zu der diese Phase gehoert. Eine neue Wahl
#                     entwertet die Phase damit ohne Loeschzeile.
# NULL heisst "nichts bekannt"; eine Zeile aus der Zeit davor verhaelt sich wie
# bisher. Geschrieben wird nur im Zustand idle und nur bei scharfer Sperre.
# Eigener Name, nicht _SPERRSPALTE_1B2 erweitern: die Spalte von 1b-2 ist eine
# Betreibereinstellung, diese drei sind Taktbuchhaltung.
_SPERRFENSTERSPALTEN_2B = (
    ("sperre_ruhe_seit", "REAL"),
    ("sperre_fenster", "TEXT"),
    ("sperre_wahl_at", "REAL"),
)


def _sperrfensterspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _SPERRFENSTERSPALTEN_2B:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# Nacharbeit 15.09.2026, Neufassung 16.09.2026 (entschieden: ein Lauf gilt, bis die Programmdauer um ist; ha_foxplugs.py
# Dateiende): drei Felder des LAUFENDEN Laufs, beschrieben vom Takt (handlauf_fortschreiben in idle, lauf_nach_takt in running
# und calibrating_learning) und geleert, sobald kein Lauf mehr da ist (lauf_spalten_nach_takt).
#   lauf_arbeit_s        geleistete Arbeit seit dem Merker in Sekunden: die Zeit, die die Maschine AB DER
#                        LAUFSCHWELLE (40 W) gezogen hat, nicht zusammenhaengend. NULL heisst "noch keine";
#                        0 heisst "eine Lesung, aber noch keine Dauer". Mit ihr gilt die Mindestdauer, ab
#                        LAUF_WIEDER_SEKUNDEN macht sie ein gemerktes Gutschriftende wieder auf.
#   lauf_arbeit_at       Zeitpunkt der letzten Lesung dieses Laufs - der Bezugspunkt, gegen den die naechste
#                        Arbeitslesung ihre Luecke misst (gedeckelt, wie beim Energiezaehler).
#                        Neufassung 16.09.2026 - bis dahin trug ein Zeitstempel die Strecke ueber dem BAND; sie
#                        verlor drei echte Eroeffnungen der zehn Messtage (ha_foxplugs.py, WARUM NICHT MEHR).
#   lauf_gutschrift_bis  das Ende nach der alten Regel, gemerkt, solange nur die Mindestdauer den Lauf haelt. Die
#                        Gutschrift endet dort, wenn keine echte Wiederaufnahme folgt.
# NULL heisst "kein Beleg / nichts gemerkt"; eine Zeile aus der Zeit davor verhaelt sich wie ohne Beleg, also nach der
# alten Regel. Eigene Nachzieh-Funktion nach dem Muster darueber, aufgerufen in _connect auf derselben Zeile.
_LAUFSPALTEN_1509 = (
    ("lauf_arbeit_s", "REAL"),
    ("lauf_arbeit_at", "REAL"),
    ("lauf_gutschrift_bis", "REAL"),
)


def _laufspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _LAUFSPALTEN_1509:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# Entscheidung 19.09.2026 (fertig heisst aus, ha_foxplugs.py Dateiende, nachlauf_ruhe): zwei
# Felder der RUHEUHR des laufenden Laufs, beschrieben vom Takt nur fuer die Profile in PROFILE_NACHLAUF_STOESSE (heute dryer)
# und geleert, sobald kein Lauf mehr da ist (lauf_spalten_nach_takt), beim Verlassen von idle (handlauf_nach_takt) und mit dem
# Zuruecksetzen (reset_device_learning). Geteilt zwischen dem Handlauf-Merker in idle und der Zyklusverfolgung in running
# und calibrating_learning, wie lauf_arbeit_s - es gibt je Takt nur EINE Ruheuhr.
#   ruhe_stoss_seit  Beginn der offenen Auslenkung ueber dem Band, die die Ruheuhr (noch) nicht zurueckstellt - ein
#                    Knitterschutz-Stoss. NULL: die letzte Lesung lag im Band, oder es laeuft keine Ruhe.
#   ruhe_band_seit   Beginn der Strecke im Band, in der die letzte Lesung liegt; ein Ende gilt erst NACHLAUF_BAND_MIN_S
#                    danach. NULL: in einer Auslenkung, keine Ruhe - oder eine Zeile von davor (dann gilt der Ruhebeginn).
# Fuer alle anderen Profile bleiben beide NULL; ihre Zeilen aendern sich nicht. Eigene Nachzieh-Funktion nach dem Muster
# darueber, aufgerufen in _connect auf derselben Zeile.
_NACHLAUFSPALTEN_1909 = (
    ("ruhe_stoss_seit", "REAL"),
    ("ruhe_band_seit", "REAL"),
)


def _nachlaufspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _NACHLAUFSPALTEN_1909:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# PROGRAMMLISTE (Stufe 4, Entscheidungen 16.09.2026): die Programmliste in FOXplugs pflegbar, die Konstante
# nur noch Erstbefuellung (docs/bauplan_foxplugs_bedienung_2026-09-11.md, Stufe 4). Seit Stufe 3c der Gliederung
# (11.12.2026) gibt es weder die Konstante noch die Erstbefuellung: die Liste steht nur hier, ein neuer Haushalt startet leer.
#
# ZWEI NEUE TABELLEN, keine neue Spalte in den beiden alten:
#   foxplugs_programme  die Liste selbst: je (device_key, programm_id) Name, Waehlerstellung, Nenndauer von-bis,
#                       ausgeblendet, quelle ("stamm" aus der Erstbefuellung bis 3c, "betreiber" nach Anlegen/Aendern) und die
#                       Reihenfolge der Blende. Dazu zwei Felder fuer "Dauer geaendert, waehrend ein Lauf mit dem Programm
#                       laeuft" (lauf_dauer_min_bis, lauf_wahl_at) - Regel in ha_foxplugs.py, programm_nenndauer_fuer_lauf.
#   foxplugs_meta       Schluessel/Wert: der Zaehler fuer neue Kennungen (in Ablagen von vor 3c auch der Merker der
#                       Erstbefuellung, "programmliste_befuellt"; gelesen wird er nicht mehr).
# foxplugs_program_state bleibt, wie es ist: dort stehen die GELERNTEN Werte, unter derselben Kennung. Die Befuellung
# fasst sie nicht an - die gelernten Zeilen der Anlage bleiben also ihren Programmen zugeordnet, ohne Umschluesselung.
# Loeschen nimmt beides zusammen weg (programm_loeschen); reset_device_learning und reset_program leeren weiter nur das
# Gelernte, die Liste bleibt stehen. remove_device (Waisenpflege) laesst die Liste ebenfalls stehen: sie ist
# Konfiguration, und ein wieder eingetragenes Geraet bekaeme sonst keine Programme - nichts legt sie neu an.
#
# BIS 3c EIN MERKER und nicht "Tabelle leer": ein Betreiber, der alle Programme eines Geraets loeschte, haette sonst beim
# naechsten Start die Konstante zurueckbekommen. Seit 3c gibt es nichts mehr, das zurueckkommen koennte: leer bleibt leer.
#
# DIE KENNUNG. Die Nummer einer neuen Kennung kommt aus foxplugs_meta (PROGRAMMLISTE_NAECHSTE_NUMMER) und liegt ueber
# jeder Nummer, die irgendwo in der Ablage steht - Liste, Lernzeilen, Wahl und "zuletzt gewaehlt" -, der Zaehler waechst
# nur. Geloeschte Kennungen kommen damit nie wieder, auch nicht bei einem anderen Geraet: die Nenndauer wird an einigen
# Stellen allein ueber die Kennung nachgeschlagen (sperre_nenndauer_min), die Kennung ist also im GANZEN Haus eindeutig.
# Das Praefix ist das haeufigste der Kennungen dieses Geraets (wm1, wm2, tr2, sp), sonst "p".
# ----------------------------------------------------------------------
PROGRAMMLISTE_NAECHSTE_NUMMER = "programmliste_naechste_nummer"
PROGRAMMLISTE_SETZBAR = (
    "name", "stellung", "dauer_min_von", "dauer_min_bis", "ausgeblendet", "quelle", "lauf_dauer_min_bis", "lauf_wahl_at",
)

_CREATE_PROGRAMMLISTE_SQL = """
CREATE TABLE IF NOT EXISTS foxplugs_programme (
    device_key TEXT NOT NULL,
    programm_id TEXT NOT NULL,
    reihenfolge INTEGER NOT NULL,
    name TEXT NOT NULL,
    stellung TEXT,
    dauer_min_von REAL,
    dauer_min_bis REAL,
    ausgeblendet INTEGER NOT NULL DEFAULT 0,
    quelle TEXT NOT NULL,
    lauf_dauer_min_bis REAL,
    lauf_wahl_at REAL,
    PRIMARY KEY (device_key, programm_id)
)
"""

_CREATE_META_SQL = """
CREATE TABLE IF NOT EXISTS foxplugs_meta (
    schluessel TEXT PRIMARY KEY,
    wert TEXT
)
"""


def _programmliste_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    """Die beiden Tabellen der Programmliste anlegen, falls sie fehlen. Aufgerufen in _connect (D25)."""
    conn.execute(_CREATE_PROGRAMMLISTE_SQL)
    conn.execute(_CREATE_META_SQL)
    return conn


def _programmliste_zeilen(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    conn.row_factory = sqlite3.Row
    return [dict(z) for z in conn.execute("SELECT * FROM foxplugs_programme ORDER BY reihenfolge, device_key, programm_id")]


def _programm_nummer(programm_id: Any) -> int:
    """Die Nummer hinter dem letzten Bindestrich einer Kennung (wm1-08 -> 8), sonst 0."""
    _praefix, strich, nummer = str(programm_id or "").rpartition("-")
    return int(nummer) if strich and nummer.isdigit() else 0


def _belegte_kennungen(conn: sqlite3.Connection) -> set[str]:
    """Jede Kennung, die irgendwo in der Ablage steht - Liste, Lernzeilen, Wahl, zuletzt gewaehlt."""
    belegt = {str(z[0]) for z in conn.execute("SELECT programm_id FROM foxplugs_programme")}
    belegt |= {str(z[0]) for z in conn.execute("SELECT programm_id FROM foxplugs_program_state")}
    for wahl, zuletzt in conn.execute("SELECT selected_program_id, last_selected_program_id FROM foxplugs_device_state"):
        belegt |= {str(k) for k in (wahl, zuletzt) if k}
    return belegt


def _nummer_merken(conn: sqlite3.Connection, naechste: int) -> None:
    conn.execute(
        "INSERT INTO foxplugs_meta(schluessel, wert) VALUES (?, ?) ON CONFLICT(schluessel) DO UPDATE SET wert = excluded.wert",
        (PROGRAMMLISTE_NAECHSTE_NUMMER, str(int(naechste))),
    )


def _neue_programm_id(conn: sqlite3.Connection, device_key: str) -> str:
    """Die naechste, nie vergebene Kennung fuer dieses Geraet - und der Zaehler dahinter. OHNE commit."""
    belegt = _belegte_kennungen(conn)
    roh = conn.execute("SELECT wert FROM foxplugs_meta WHERE schluessel = ?", (PROGRAMMLISTE_NAECHSTE_NUMMER,)).fetchone()
    gemerkt = int(roh[0]) if roh is not None and str(roh[0]).isdigit() else 0
    naechste = max(gemerkt, 1 + max((_programm_nummer(k) for k in belegt), default=0))
    eigene = [str(z[0]) for z in conn.execute(
        "SELECT programm_id FROM foxplugs_programme WHERE device_key = ? UNION ALL"
        " SELECT programm_id FROM foxplugs_program_state WHERE device_key = ?", (device_key, device_key))]
    praefixe = [k.rpartition("-")[0] for k in eigene if _programm_nummer(k) and k.rpartition("-")[0]]
    praefix = max(sorted(set(praefixe)), key=praefixe.count) if praefixe else "p"
    namen = {str(z[0]).casefold() for z in conn.execute("SELECT name FROM foxplugs_programme WHERE device_key = ?", (device_key,))}
    while f"{praefix}-{naechste:02d}" in belegt or f"{praefix}-{naechste:02d}".casefold() in namen:
        naechste += 1
    _nummer_merken(conn, naechste + 1)
    return f"{praefix}-{naechste:02d}"


# ----------------------------------------------------------------------
# 26.09.2026 (ha_foxplugs.py Dateiende, "DAS EINSCHALTEN ZUM LAUF WIRD NACHGESEHEN"): zwei Felder fuer ein Einschalten, das
# FOXplugs zum Laufbeginn geschickt (oder an eine unerreichbare Dose NICHT geschickt) hat und das noch kein Takt als AN
# gelesen hat.
#   einschalten_offen_seit  seit wann es offen ist. NULL: nichts offen - dann ist jedes Aus in running ein Hand-Aus.
#   einschalten_versuche    wie viele turn_on dafuer hinausgingen (0: die Dose war unerreichbar).
# NULL ist die konservative Lesart und darum die Vorgabe: eine Zeile aus der Zeit davor, auch eine, die gerade in running
# steht, verhaelt sich genau wie bisher (ihr Aus bleibt ein Hand-Aus, nie ueberstimmt). Geleert vom Takt, sobald die Dose
# AN meldet oder der Lauf running verlaesst, und mit dem Zuruecksetzen (reset_device_learning). Eigene Nachzieh-Funktion
# nach dem Muster darueber, aufgerufen in _connect auf derselben Zeile.
_EINSCHALTSPALTEN_2609 = (
    ("einschalten_offen_seit", "REAL"),
    ("einschalten_versuche", "INTEGER"),
)


def _einschaltspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _EINSCHALTSPALTEN_2609:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# 26.09.2026 (ha_foxplugs.py Dateiende, "DER AUFTRAG SONNE MORGEN"): der Zieltag des Auftrags "Sonne morgen", TEXT
# JJJJ-MM-TT in Ortszeit. Geschrieben vom Dienst foxplugs_befehl zusammen mit betriebsart sonne_morgen, gelesen nur
# zusammen mit ihr, geleert vom Takt, sobald der Auftrag endet (betriebsart_nach_takt), und mit dem Zuruecksetzen
# (reset_device_learning). NULL ist das bisherige Verhalten: eine Zeile aus der Zeit davor traegt keinen solchen
# Auftrag und plant wie bisher. Eigene Nachzieh-Funktion nach dem Muster darueber, aufgerufen in _connect auf derselben
# Zeile. Belegt an einer Kopie der echten Ablage vom 26.09.2026 (tests/test_foxplugs_step.py, "26.09. Sonne morgen").
_SONNE_MORGEN_SPALTEN_2609 = (
    ("sonne_morgen_tag", "TEXT"),
)


def _sonne_morgen_spalte_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _SONNE_MORGEN_SPALTEN_2609:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# 27.09.2026, Waschen -> Trocknen Stufe 1 (ha_foxplugs.py Dateiende, docs/bauplan_waschen_trocknen_2026-09-27.md): zwei Felder.
#   ende_gemeldet_um    1a - das ECHTE Ende (Ruhebeginn), das FOXplugs frueh als "Ende erkannt" gemeldet hat
#                       (foxcore_foxplugs_ende_erkannt). Gesetzt im Takt der Meldung, geleert bei der Ruecknahme und mit dem
#                       Laufende; die Fertigmeldung liest daraus frueh_gemeldet. NULL: nichts frueh gemeldet.
#   umladefrist_aus_at  1b - wann die Dose nach der Umladefrist still ausging (kein Fehlstart). Traegt den Hinweis der Lage;
#                       geleert, sobald das Geraet idle verlaesst. NULL: kein solches Aus.
# NULL ist das bisherige Verhalten; eine Zeile aus der Zeit davor verhaelt sich genau wie vor dem 27.09. Geleert auch mit dem
# Zuruecksetzen (reset_device_learning). Eigene Nachzieh-Funktion nach dem Muster darueber, aufgerufen in _connect auf
# derselben Zeile.
_STUFE1_SPALTEN_2709 = (
    ("ende_gemeldet_um", "REAL"),
    ("umladefrist_aus_at", "REAL"),
)


def _stufe1_spalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _STUFE1_SPALTEN_2709:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# 27.09.2026 abends, REGEL P "fertig = aus" (ha_foxplugs.py Dateiende, Block REGEL P; Betreiberentscheide E1/E2). Zwei Gruppen.
#
# GERAETEZEILE - je Lauf (geleert, sobald kein Lauf mehr da ist: lauf_spalten_nach_takt, handlauf_nach_takt, nachlauf_leeren):
#   lauf_pausen_json     die inneren Pausen DIESES Laufs ab ENDE_PAUSE_MERK_MIN, JSON [[Ende ab Laufbeginn s, Laenge s], ...].
#   ruhe_aus_seit        die erste Lesung "Geraet aus" (<= GERAET_AUS_W) in der laufenden Ruhe - die Selbstabschaltung.
#   lauf_gesehen_at      der letzte Takt dieses Laufs mit Schalter AN und Lesung (Beobachtungsriegel).
#   lauf_beobachtet_ab   ab wann nach einer Beobachtungsluecke wieder gezaehlt wird (Beobachtungsriegel).
# GERAETEZEILE - je Geraet (geleert nur mit dem Zuruecksetzen, reset_device_learning):
#   pause_kurz_s         die laengste KURZE innere Pause (unter der Haltezeit) aller gutgeschriebenen Laeufe, monoton.
#   pause_kurz_band_w    die Bandkante, an der sie gemessen ist; verschiebt sie sich, gilt der Wert nicht (Kaltstart).
#   schluss_aus_json     die Selbstabschaltung nach dem Ende, gemessen an angenommenen Laeufen, JSON [s, ...] (letzte fuenf).
# PROGRAMMZEILE (foxplugs_program_state; geht mit reset_program und reset_device_learning, weil die Zeile geht):
#   pausen_logged_json   die inneren Pausen der gemessenen Laeufe, JSON [[Ende ab Laufbeginn s, Laenge s], ...] - ein
#                        Eintrag faellt nur, wenn ein anderer ihn fuer jeden Boden ueberdeckt (monotones Maximum).
#   pausen_n             wie viele Laeufe gemessen sind (0/NULL: Kaltstart).
#   pause_band_w         die Bandkante (Grundlast + 5 W), an der gemessen wurde.
#   pause_grund          warum ein Kaltstartlauf das Programm NICHT gemessen gemacht hat ("schlussphase_still"), sonst NULL.
# NULL ist das Verhalten davor: eine Zeile aus der Zeit vor den Spalten ist ungemessen und faehrt den Kaltstart - also genau die
# Regel vom Stand 6eb9a2d. Eigene Nachzieh-Funktion nach dem Muster darueber, aufgerufen in _connect auf derselben Zeile.
_PAUSENSPALTEN_GERAET_2709 = (
    ("lauf_pausen_json", "TEXT"),
    ("ruhe_aus_seit", "REAL"),
    ("lauf_gesehen_at", "REAL"),
    ("lauf_beobachtet_ab", "REAL"),
    ("pause_kurz_s", "REAL"),
    ("pause_kurz_band_w", "REAL"),
    ("schluss_aus_json", "TEXT"),
)
_PAUSENSPALTEN_PROGRAMM_2709 = (
    ("pausen_logged_json", "TEXT"),
    ("pausen_n", "INTEGER"),
    ("pause_band_w", "REAL"),
    ("pause_grund", "TEXT"),
)


def _pausenspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    for tabelle, spalten in (("foxplugs_device_state", _PAUSENSPALTEN_GERAET_2709),
                             ("foxplugs_program_state", _PAUSENSPALTEN_PROGRAMM_2709)):
        vorhanden = {row[1] for row in conn.execute(f"PRAGMA table_info({tabelle})").fetchall()}
        for spalte, typ in spalten:
            if spalte in vorhanden:
                continue
            try:
                conn.execute(f"ALTER TABLE {tabelle} ADD COLUMN {spalte} {typ}")
            except sqlite3.OperationalError as err:
                if "duplicate column name" not in str(err):
                    raise
    return conn


# ----------------------------------------------------------------------
# 19.10.2026, "ENDE SOFORT" (ha_foxplugs.py Block "19.10.2026 ENDE SOFORT"; docs/ende_sofort_spezifikation_2026-10-19.md). Eine
# EIGENE Gruppe neben der von Regel P darueber, damit deren sieben Geraete- und vier Programmspalten bleiben, wie sie sind.
# GERAETEZEILE - je Lauf (geleert wie die Beobachtung von Regel P, ha_foxplugs.py LAUF_BEOBACHTUNG_SPALTEN):
#   zeichen_seit        der erste Takt einer ununterbrochenen Folge von Lesungen <= S (das Endzeichen des Geraets)
#   tief_seit           Beginn der laufenden Strecke <= S + 1 W (Tiefphase)
#   tief_offen_s        die laengste Tiefphase seit der letzten, die Arbeit beendet hat - offen: zaehlt nur, wenn noch Arbeit kommt
#   lauf_tief_s         die laengste Tiefphase dieses Laufs, nach der Arbeit kam (IM Programm)
#   lauf_letzte_w       die letzte Lesung dieses Laufs
#   zeichen_arbeit_at   der letzte Takt mit einer Lesung ab der Laufschwelle AUSSERHALB einer Ruhe
#   luecke_zuletzt_at   die letzte Beobachtungsluecke (Takt ohne Lesung, Dose an ohne Leistung, mehr als 30 s seit der vorigen Lesung)
# GERAETEZEILE - je Geraet (geleert nur mit dem Zuruecksetzen, reset_device_learning):
#   bereit_json         die Lesung im Endtakt der letzten fuenf Gutschriften, nur mit Dose AN und nur in (GERAET_AUS_W, Bandkante],
#                       JSON [W, ...] - die Bereitschaft des Geraets nach dem Programm
#   tief_s              die laengste Tiefphase IM Programm aller Laeufe, monoton, an ihrer Kante
#   tief_kante_w        die Kante S + 1 W, an der tief_s gemessen ist; verschiebt sie sich um mehr als 0,5 W, beginnt das Lernen neu
# NULL ist das Verhalten davor: kein Zeichen, das Ende wie am Stand 8a596c4. Eigene Nachzieh-Funktion nach dem Muster darueber,
# aufgerufen in _connect auf derselben Zeile. Der alte Code schreibt und liest die Spalten nicht (Rueckweg: sie bleiben stehen).
# NACHTRAG (Entscheidung 19.10.2026, Frage 2): docs/nachtrag_endezeichen_2026-10-19.py schreibt die drei
# Geraetespalten EINMALIG aus dem Recorder (bereit_json aus dem Endtakt der letzten fuenf Fertigmeldungen, tief_s aus washdata,
# tief_kante_w = S + 1 W) - nur in ruhende Geraete und nur, wo alle drei noch NULL sind; Trockenlauf zuerst, gegen eine Kopie.
# Ohne Nachtrag lernt die Integration sie selbst (Spuelmaschine ab dem zweiten, Waschmaschinen und Trockner ab dem fuenften Lauf).
# reset_device_learning leert alle zehn Spalten - danach den Nachtrag erneut fahren (Spezifikation 3).
_ENDESPALTEN_GERAET_1910 = (
    ("zeichen_seit", "REAL"),
    ("tief_seit", "REAL"),
    ("tief_offen_s", "REAL"),
    ("lauf_tief_s", "REAL"),
    ("lauf_letzte_w", "REAL"),
    ("zeichen_arbeit_at", "REAL"),
    ("luecke_zuletzt_at", "REAL"),
    ("bereit_json", "TEXT"),
    ("tief_s", "REAL"),
    ("tief_kante_w", "REAL"),
)


def _endespalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _ENDESPALTEN_GERAET_1910:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# 30.10.2026, KNITTERSCHUTZ-ZEICHEN (ha_foxplugs.py Block "30.10.2026 KNITTERSCHUTZ-ZEICHEN"; docs/knitterzeichen_2026-10-30.md).
# Eine eigene Gruppe neben der von Ende sofort, damit deren zehn Spalten bleiben, wie sie sind.
# GERAETEZEILE - je Lauf (geleert wie die Beobachtung von Regel P, ha_foxplugs.py LAUF_BEOBACHTUNG_SPALTEN):
#   knitter_stoss_at    der letzte Takt dieser Ruhe mit einer Lesung ab der Laufschwelle, die nachlauf_ruhe als Knitterschutz-
#                       Stoss geduldet hat (Rolle in PROFILE_NACHLAUF_STOESSE) - NULL, sobald die Ruhe bricht oder neu beginnt
# NULL ist das Verhalten davor: kein Knitterschutz-Zeichen, das Ende wie am Stand 2c4c378. Der alte Code schreibt und liest die
# Spalte nicht (Rueckweg: sie bleibt stehen). reset_device_learning leert sie mit.
_KNITTERSPALTEN_3010 = (
    ("knitter_stoss_at", "REAL"),
)


def _knitterspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _KNITTERSPALTEN_3010:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# 06.11.2026, NULLWATT (ha_foxplugs.py Block "06.11.2026 - NULLWATT"; docs/nullwatt_2026-11-06.md). Seit 06.11.:
# eine Dose, die laenger als 15 Minuten 0 W zieht, darf aus. Eine eigene Gruppe, damit die bisherigen bleiben, wie sie sind.
# GERAETEZEILE - je Lauf (geleert wie die Beobachtung von Regel P, ha_foxplugs.py LAUF_BEOBACHTUNG_SPALTEN):
#   nullwatt_seit       seit wann die Lesung am Stueck hoechstens 0,5 W liest (NULL: sie liest gerade mehr)
#   nullwatt_arbeit_wh  die Energie seit der vorigen solchen Ruhe (oder dem Laufbeginn) - eingefroren, solange die Ruhe haelt
#   nullwatt_at         der letzte Takt dieses Laufs mit Lesung (misst die Luecke)
# NULL ist das Verhalten davor: keine Nullwatt-Regel, das Ende wie am Stand 0ec4aed. Der alte Code schreibt und liest die Spalten
# nicht (Rueckweg: sie bleiben stehen). reset_device_learning leert sie mit.
_NULLWATTSPALTEN_0611 = (
    ("nullwatt_seit", "REAL"),
    ("nullwatt_arbeit_wh", "REAL"),
    ("nullwatt_at", "REAL"),
)


def _nullwattspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _NULLWATTSPALTEN_0611:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# 28.09.2026, Waschen -> Trocknen STUFE 2 (ha_foxplugs.py Dateiende, Block STUFE 2).
# GERAETEZEILE der WASCHMASCHINE - der Wunsch "danach trocknen", eine Ladung je Maschine:
#   trocknen_programm   Trocknerprogramm (Kennung); bleibt nach dem Ende als "zuletzt" stehen
#   trocknen_geraet     der Trockner (device_key), aus dem Programm aufgeloest
#   trocknen_status     gewuenscht | nass | umladen | verfallen, NULL: kein Wunsch
#   trocknen_seit       wann gewuenscht            trocknen_nass_seit   das erkannte Waschende (Reihenfolge der Schlange)
#   trocknen_strom_um   wann der Trockner fuer diese Ladung Strom bekam (Umladefrist ab da)
#   trocknen_ende_um    wann die Ladung verfiel (Hinweis "nass seit", FERTIG_ANZEIGE_MINUTEN lang)
#   trocknen_gemeldet   die letzte Mitteilung dieser Kette (art) - jede genau einmal
#   trocknen_wartet_seit seit wann sie in der Schlange wartet: das Waschende ERKANNT (Takt) bzw. nachtraeglich gewuenscht - nur
#                       fuer den Riegel nach einem Hand-Aus (Gegenprobe 28.09.2026 zu 2823a16, ha_foxplugs.py Dateiende)
# GERAETEZEILE des TROCKNERS:
#   kette_ladung        die Waschmaschine, fuer deren Ladung Umladefrist oder Lauf gerade sind
#   kette_nachlauf_seit Umladefrist nach einem Trocknerende mit angelassener Dose (Knitterschutz moeglich)
#   kette_stoss_seit    Beginn einer Arbeitslesung in dieser Umladefrist, die noch ein Knitterschutz-Stoss sein kann
#   kette_hand_aus_um   wann ein MENSCH die Dose ausgeschaltet hat (Hand-Aus, Abbrechen): bis sie wieder an ist, bekommt eine
#                       Ladung, die davor schon wartete, keinen Strom von selbst (Urteil 28.09.2026 F3, ha_foxplugs.py Dateiende)
# NULL ist das Verhalten davor: ohne Wunsch keine Kette. Geleert auch vom Zuruecksetzen (reset_device_learning). Eigene
# Nachzieh-Funktion nach dem Muster darueber, aufgerufen in _connect auf derselben Zeile.
_KETTENSPALTEN_2809 = (
    ("trocknen_programm", "TEXT"),
    ("trocknen_geraet", "TEXT"),
    ("trocknen_status", "TEXT"),
    ("trocknen_seit", "REAL"),
    ("trocknen_nass_seit", "REAL"),
    ("trocknen_strom_um", "REAL"),
    ("trocknen_ende_um", "REAL"),
    ("trocknen_gemeldet", "TEXT"),
    ("kette_ladung", "TEXT"),
    ("kette_nachlauf_seit", "REAL"),
    ("kette_stoss_seit", "REAL"),
    ("kette_hand_aus_um", "REAL"),  # Urteil 28.09.2026 F3
    ("trocknen_wartet_seit", "REAL"),  # Gegenprobe 28.09.2026 zu 2823a16
)


def _kettenspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _KETTENSPALTEN_2809:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# 29.09.2026, Waschen -> Trocknen STUFE 3 - der Gleichlauf (ha_foxplugs.py Dateiende, Block STUFE 3; 28.09.2026: schaltet sich selbst frei).
# GERAETEZEILE (die Maschine, die gehalten wird, und jede mit Laden-Schnitt):
#   laden_schnitt_at        wann der Laden-Schnitt die Dose nahm (idle -> armed). armed_at bleibt, was es ist (Fenster, Frist);
#                           dieser Stempel gehoert nur der Pausenmessung und der Kappe, geleert nach der Messung bzw. am Ende
#   fortsetz_json           GEMESSENE Eigenschaft: [[Pause s, Anlauf s oder null, Schnitt], ...] der letzten Schnitte - ob die
#                           Maschine nach einer Laden-Pause ihr Programm fortsetzt (ein Lernwert: das Zuruecksetzen leert ihn)
#   gleichlauf_status       nicht_frei | wartet | geplant | nachgefuehrt | aus, NULL: kein Gleichlauf
#   gleichlauf_grund        warum nicht frei bzw. warum aus
#   gleichlauf_seit         Beginn des Halts           gleichlauf_geprueft_um  Stempel der Aufloesung vor der Schleife (B2)
#   gleichlauf_vor          die Ladung vor ihr (Waschmaschine oder Trockner)
#   gleichlauf_kappe_um     spaetester Start nach der belegten Pause (A1) - ueberlebt Wunsch weg, bis armed/scheduled endet
#   gleichlauf_halt_bis     Ende des Halts (Kappe oder letzter Start heute minus Reserve)
#   gleichlauf_trockner_start  Laufbeleg des Trockners   gleichlauf_ziel_um  Laufbeleg + kuerzester Trocknerlauf
#   gleichlauf_start_um     der EINMAL gerechnete Start (nach der Nachfuehrung: jetzt)
# NULL ist Stufe 2. Eigene Nachzieh-Funktion nach dem Muster darueber, aufgerufen in _connect auf derselben Zeile.
_GLEICHLAUFSPALTEN_2909 = (
    ("laden_schnitt_at", "REAL"),
    ("fortsetz_json", "TEXT"),
    ("gleichlauf_status", "TEXT"),
    ("gleichlauf_grund", "TEXT"),
    ("gleichlauf_seit", "REAL"),
    ("gleichlauf_geprueft_um", "REAL"),
    ("gleichlauf_vor", "TEXT"),
    ("gleichlauf_kappe_um", "REAL"),
    ("gleichlauf_halt_bis", "REAL"),
    ("gleichlauf_trockner_start", "REAL"),
    ("gleichlauf_ziel_um", "REAL"),
    ("gleichlauf_start_um", "REAL"),
)


def _gleichlaufspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _GLEICHLAUFSPALTEN_2909:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


# ----------------------------------------------------------------------
# 01.10.2026, der FOXplugs-HAUPTSCHALTER (ha_foxplugs.py Dateiende, Block HAUPTSCHALTER; docs/foxplugs_hauptschalter_2026-10-01.md).
# GERAETEZEILE eines Programmgeraets:
#   hs_aus_seit           wann der Takt die Zeile in den Handbetrieb genommen hat (AUS-Uebergang); NULL: FOXplugs ein
#   hs_einschalten_offen  wann das EINE Einschalten beim Ausschalten faellig wurde; NULL, sobald die Dose AN las oder es geschah
#   hs_uebernahme_at      wann FOXplugs wieder EIN ging (Uebernahme); NULL, sobald sicher nichts mehr laeuft
#   hs_uebernahme_min     R der Uebernahme: so lange muss die Dose am Stueck ruhig sein, bevor die Sperre wieder abschaltet
#   hs_ruhe_seit          Beginn der Ruhe am Stueck (Lesung unter der Merkerschwelle oder bestaetigt aus, kein Lauf)
#   hs_ruhe_gesehen_at    die letzte ruhige Lesung - eine Luecke danach (Neustart) beginnt die Ruhe neu
# NULL ist das Verhalten davor. META (foxplugs_meta): hauptschalter_aus_seit (ISO), nur fuer die Lage (handbetrieb_seit).
# Eigene Nachzieh-Funktion nach dem Muster darueber, aufgerufen in _connect auf derselben Zeile.
_HAUPTSCHALTERSPALTEN_0110 = (
    ("hs_aus_seit", "REAL"),
    ("hs_einschalten_offen", "REAL"),
    ("hs_uebernahme_at", "REAL"),
    ("hs_uebernahme_min", "REAL"),
    ("hs_ruhe_seit", "REAL"),
    ("hs_ruhe_gesehen_at", "REAL"),
)


def _hauptschalterspalten_nachziehen(conn: sqlite3.Connection) -> sqlite3.Connection:
    vorhanden = {row[1] for row in conn.execute("PRAGMA table_info(foxplugs_device_state)").fetchall()}
    for spalte, typ in _HAUPTSCHALTERSPALTEN_0110:
        if spalte in vorhanden:
            continue
        try:
            conn.execute(f"ALTER TABLE foxplugs_device_state ADD COLUMN {spalte} {typ}")
        except sqlite3.OperationalError as err:
            if "duplicate column name" not in str(err):
                raise
    return conn


def meta_lesen(store: FoxcoreFoxplugsStore, schluessel: str) -> str | None:
    """Ein Wert aus foxplugs_meta, oder None."""
    with _STATE_LOCK:
        conn = store._connect()
        try:
            zeile = conn.execute("SELECT wert FROM foxplugs_meta WHERE schluessel = ?", (schluessel,)).fetchone()
            return None if zeile is None or zeile[0] is None else str(zeile[0])
        finally:
            conn.close()


def meta_setzen(store: FoxcoreFoxplugsStore, schluessel: str, wert: str | None) -> None:
    """Einen Wert in foxplugs_meta setzen; None loescht ihn."""
    with _STATE_LOCK:
        conn = store._connect()
        try:
            if wert is None:
                conn.execute("DELETE FROM foxplugs_meta WHERE schluessel = ?", (schluessel,))
            else:
                conn.execute(
                    "INSERT INTO foxplugs_meta(schluessel, wert) VALUES (?, ?) ON CONFLICT(schluessel) DO UPDATE SET wert = excluded.wert",
                    (schluessel, wert),
                )
            conn.commit()
        finally:
            conn.close()


# ----------------------------------------------------------------------------------------------------------------------------
# FOXhome (Baustein 5a): der Kern importiert nichts ausserhalb von kern/ und liest foxplugs_meta deshalb ueber die Ablage selbst
# (store.meta_lesen / store.meta_setzen, kern/geraete.py). Der Riegel ist derselbe fuer Ablage, Takt und Dienste: die Anbindung
# reicht RIEGEL in den Kern (in FOXcore importierte ha_foxplugs.py _STATE_LOCK von hier).
FoxcoreFoxplugsStore.meta_lesen = meta_lesen
FoxcoreFoxplugsStore.meta_setzen = meta_setzen
RIEGEL = _STATE_LOCK
