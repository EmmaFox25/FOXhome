# FOXhome, Baustein 5a Stufe 1 (02.12.2026): die Viertelstunden-Arithmetik der Sonne fuer den Kern.
#
# Eigene Quelle seit Stufe 2 der Gliederung (09.12.2026, docs/gliederung_plan_2026-12-08.md, 7). Entstanden Wort fuer Wort aus FOXcore
# custom_components/foxcore/solar_window.py (Commit 6fb9aec) mit werkzeuge/geraete_port.py. Abweichungen von damals sind im Text mit
# "FOXhome:" markiert. Das Werkzeug und die Gegenprobe gegen FOXcores Code (werkzeuge/geraete_gegenprobe.py) sind in Rente, zuletzt im
# Commit 1267de7. Die Datei wird jetzt direkt gepflegt.
"""Viertelstunden-Arithmetik fuer "erwartete direkte Solardeckung".

Absichtlich ein eigenes, winziges Modul statt einer Funktion in ha_foxdure.py:
ha_foxplugs.py wird in tests/test_foxplugs_step.py ohne Home Assistant geladen
(nur `homeassistant.util.dt` ist gestubbt). Ein Import von ha_foxdure.py haette
die halbe Integration in diesen Test gezogen, ein zweiter Parser waere
Doppelarbeit gewesen - also liegt der Auswerter hier, wo beide Seiten ihn
importieren koennen, ohne mehr als dt_util mitzubringen.

Die Leitregel, nach der hier gerechnet wird (15.08.2026: Lastverschiebung nur gegen Einspeisung):
tagsueber in der Sonne laufen ist der
NORMALFALL - direkt ins Geraet, kein Speicher-Umweg, kein Verlust. Der
Speicher-Umweg kostet gemessen rund ein Achtel der verschobenen Energie.

Ueberall gilt dieselbe Unterscheidung wie in ha_foxdure.py's
_solar_forecast_hourly_kwh_by_start: **"keine Prognosedaten" ist nicht "0,0 kWh
erwartet"**. Fehlende Daten geben None zurueck, nie 0.0. Wer das verwechselt,
laesst die Waesche liegen, weil er glaubt, es komme sicher keine Sonne.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from . import geraete_uhr as dt_util  # FOXhome: HAs dt_util ohne HA (kern/geraete_uhr.py)

SLOT_MINUTES = 15
SLOT_HOURS = SLOT_MINUTES / 60.0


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


def parse_solar_forecast(forecast_data: Any) -> tuple[dict[datetime, float], frozenset[str]]:
    """Die Stundenkurve der Prognose als ({stunde_utc: kwh}, {abgedeckte Tage}).

    Der zweite Rueckgabewert ist der Grund, warum diese Funktion existiert und
    nicht nur die Karte: manche Prognosequellen liefern ausschliesslich
    TAGSTUNDEN. Ohne die Liste der abgedeckten Kalendertage waere eine fehlende
    22-Uhr-Stunde nicht von "Prognose reicht nicht so weit" zu unterscheiden -
    und die Nachtregel, die genau auf dunklen Bloecken greift, liefe nie an,
    weil ihre Bloecke als "keine Daten" gaelten.

    Die Tage sind LOKALE Kalendertage (das "date"-Feld der Stundeneintraege,
    das ha_forecast.py in lokaler Zeit bildet) - dieselbe Groesse, gegen die
    slot_solar_kwh spaeter prueft.

    DIESE FUNKTION IST DIE EINZIGE TUER zur Stundenkurve - alles andere in
    diesem Modul nimmt die schon geparste Karte. Deshalb sitzt hier der Riegel
    gegen die Plan-Prognose (#296): pruefe_entscheidungsquelle am Dateiende.
    """
    pruefe_entscheidungsquelle(forecast_data)
    last_forecast = getattr(forecast_data, "last_forecast", None) or {}
    hour_entries = last_forecast.get("hours")
    if not isinstance(hour_entries, list) or not hour_entries:
        return {}, frozenset()
    by_start: dict[datetime, float] = {}
    days: set[str] = set()
    for entry in hour_entries:
        if not isinstance(entry, dict):
            continue
        start = dt_util.parse_datetime(str(entry.get("time") or ""))
        if start is None:
            continue
        energy = _number(entry.get("energy_kwh"))
        if energy is None:
            continue
        start_utc = dt_util.as_utc(start)
        by_start[start_utc] = energy
        day = str(entry.get("date") or "").strip()
        days.add(day or dt_util.as_local(start_utc).date().isoformat())
    return by_start, frozenset(days)


def solar_forecast_hourly_kwh_by_start(forecast_data: Any) -> dict[datetime, float]:
    """Nur die Stundenkarte - der Aufruf, den ha_foxdure.py seit jeher macht.

    Ohne Prognosedaten kommt ein LEERES dict zurueck (unterscheidbar von einem
    echten 0.0-Eintrag); wer "keine Daten" von "wirklich keine Sonne erwartet"
    trennen muss, prueft auf das Fehlen der Stunde in diesem dict.

    (Wortgleich aus ha_foxdure.py hierher gezogen, damit es nur eine Quelle
    gibt - ha_foxdure.py importiert die Funktion jetzt von hier.)
    """
    return parse_solar_forecast(forecast_data)[0]


def hour_solar_kwh(
    solar_kwh_by_hour_utc: dict[datetime, float],
    forecast_days_local: frozenset[str] | set[str] | None,
    moment_utc: datetime,
) -> float | None:
    """Erwartete Erzeugung in der GANZEN Stunde, in der `moment_utc` liegt.

    Die Rohform, aus der slot_solar_kwh seine Viertelstunde schneidet - eigene
    Funktion seit #255, weil die Reserve-Bemessung stundenweise laeuft (die
    Prognose ist stuendlich, eine Solarphase ist Stunden lang) und ein
    "Slotwert mal vier" nur eine Ruecktransformation waere.

    Fehlt die Stunde, liegt sie aber an einem Tag, fuer den es ueberhaupt eine
    Prognose gibt, dann sind das echte 0,0 kWh (Nachtstunde, die die Quelle gar
    nicht erst auffuehrt) - nicht "unbekannt". Nur ausserhalb der
    prognostizierten Tage gibt es None.
    """
    if not solar_kwh_by_hour_utc:
        return None
    moment_utc = dt_util.as_utc(moment_utc)
    hour_start = moment_utc.replace(minute=0, second=0, microsecond=0)
    hourly = solar_kwh_by_hour_utc.get(hour_start)
    if hourly is None:
        local_date = dt_util.as_local(moment_utc).date().isoformat()
        if forecast_days_local and local_date in forecast_days_local:
            return 0.0
        # Kein Prognosetag - siehe Modul-Docstring, das ist "keine Daten".
        return None
    return max(0.0, float(hourly))


def slot_solar_kwh(
    solar_kwh_by_hour_utc: dict[datetime, float],
    forecast_days_local: frozenset[str] | set[str] | None,
    slot_start_utc: datetime,
) -> float | None:
    """Erwartete Erzeugung in EINEM Viertelstunden-Slot, oder None ohne Daten.

    Die Prognose ist stuendlich, die Fensterwahl arbeitet in 15-Minuten-Slots.
    Hier wird die Stunde GLEICHMAESSIG GEVIERTELT, nicht interpoliert. Grund:
    ein Stundenwert der Prognose ist ein Stundenmittel; Vierteln ist dessen
    erwartungstreue Zerlegung, waehrend eine Interpolation zwischen zwei
    Stunden eine Kurvenform erfindet, die in den Daten gar nicht steht. Fuer
    die Wahl eines 1-2-stuendigen Blocks innerhalb eines 4-6-Stunden-Fensters
    mittelt sich der Unterschied ohnehin weg - der Fehler traefe nur die
    Rampenstunden bei Sonnenauf- und -untergang, und genau dort will man keine
    erfundene Spitze.

    Offene Betreiberfrage aus der Aufgabenbeschreibung: falls sich das je als
    zu grob erweist, ist DIESE Funktion die einzige Stelle, die zu aendern ist.

    Fehlt die Stunde, liegt der Slot aber an einem Tag, fuer den es ueberhaupt
    eine Prognose gibt, dann sind das echte 0,0 kWh (Nachtstunde, die die
    Quelle gar nicht erst auffuehrt) - nicht "unbekannt". Nur ausserhalb der
    prognostizierten Tage gibt es None.
    """
    hourly = hour_solar_kwh(solar_kwh_by_hour_utc, forecast_days_local, slot_start_utc)
    if hourly is None:
        return None
    return hourly * (SLOT_MINUTES / 60.0)


def house_rate_kw(
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None,
    moment_utc: datetime,
) -> float | None:
    """Erwartete Hausleistung in kW zu diesem Zeitpunkt, oder None ohne Daten.

    Quelle ist FOXdures gelerntes Stundenprofil hourly_consumption_profile_kw
    (24 Werte, indiziert nach LOKALER Stunde - deshalb wird hier nach lokal
    umgerechnet, nicht nach UTC). Fehlt der Stundenwert, greift der flache
    Tagesdurchschnitt; fehlt auch der, gibt es None.
    """
    local_hour = dt_util.as_local(moment_utc).hour
    rate_kw: float | None = None
    if isinstance(house_profile_kw, list) and len(house_profile_kw) == 24:
        rate_kw = _number(house_profile_kw[local_hour])
    if rate_kw is None:
        rate_kw = _number(fallback_house_kw)
    if rate_kw is None:
        return None
    return max(0.0, rate_kw)


def slot_house_kwh(
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None,
    slot_start_utc: datetime,
) -> float | None:
    """Erwarteter Hausverbrauch (ohne das geplante Geraet) in einem Slot.

    Quelle ist FOXdures gelerntes Stundenprofil hourly_consumption_profile_kw
    (24 Werte, indiziert nach LOKALER Stunde - deshalb wird hier nach lokal
    umgerechnet, nicht nach UTC). Fehlt der Stundenwert, greift der flache
    Tagesdurchschnitt; fehlt auch der, gibt es None - dann ist "direkte
    Deckung" schlicht nicht berechenbar und der Aufrufer muss auf sein
    bekanntes Verhalten zurueckfallen, statt Deckung zu behaupten.

    Warum ueberhaupt abgezogen wird: eine Stunde mit 1,5 kWh Prognose und
    1,4 kWh Hauslast ist KEINE gute Deckung - sie hat 0,1 kWh uebrig. Ohne
    diesen Abzug wuerde die Fensterwahl den Mittag mit der hoechsten Erzeugung
    waehlen statt den Block mit dem meisten wirklich freien Strom.

    Bekannte, bewusst in Kauf genommene Schieflage: das gelernte Profil ist aus
    der Hausbilanz gerechnet und enthaelt damit auch die frueheren Laeufe DIESES
    Geraets. Der Abzug ist dadurch eher zu gross, die geschaetzte Deckung eher
    zu klein - die Fehlerrichtung, die man haben will (nie zu viel Deckung
    behaupten).
    """
    rate_kw = house_rate_kw(house_profile_kw, fallback_house_kw, slot_start_utc)
    if rate_kw is None:
        return None
    return rate_kw * SLOT_HOURS


def slot_direct_solar_kwh(
    solar_kwh_by_hour_utc: dict[datetime, float],
    forecast_days_local: frozenset[str] | set[str] | None,
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None,
    slot_start_utc: datetime,
) -> float | None:
    """Frei verfuegbare Solarenergie in einem Slot: Erzeugung minus Hauslast.

    None, sobald eine der beiden Seiten fuer diesen Slot unbekannt ist. Genau
    diese None sind es, die weiter oben einen Kandidatenblock zerreissen -
    dieselbe Rolle, die in _select_cheapest_contiguous_block eine Luecke in der
    Preisreihe hatte.
    """
    solar = slot_solar_kwh(solar_kwh_by_hour_utc, forecast_days_local, slot_start_utc)
    if solar is None:
        return None
    house = slot_house_kwh(house_profile_kw, fallback_house_kw, slot_start_utc)
    if house is None:
        return None
    return max(0.0, solar - house)


def next_daylight_surplus_kwh(
    solar_kwh_by_hour_utc: dict[datetime, float],
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None,
    after_utc: datetime,
) -> tuple[float | None, str | None]:
    """Der BRUTTO-Ueberschuss des naechsten Sonnentags nach `after_utc`, in kWh,
    plus dessen lokales Datum.

    "Brutto" heisst: Summe ueber die Stunden von max(0, Prognose - Hauslast).
    Das ist die Energie, die an diesem Tag IRGENDWOHIN muss - in den Speicher
    oder ins Netz. Bewusst NICHT FOXdures day_balance.tomorrow.surplus_kwh: das
    ist eine TAGESBILANZ (Tagessolar minus Tageshaus) und steht auf genau den
    Tagen auf 0, an denen tatsaechlich am meisten eingespeist wurde. Gemessen
    am 12.08.2026: 9,44 kWh Solar gegen rund 10 kWh Hausverbrauch - Tagesbilanz
    also 0 - und trotzdem 2,25 kWh eingespeist, weil die Sonne mittags kommt
    und der Verbrauch ueber den ganzen Tag laeuft. Mit der Tagesbilanz waere die
    Ueberlaufbedingung praktisch nie erfuellt gewesen.

    "Naechster Sonnentag" ist der lokale Kalendertag der ersten Prognosestunde
    nach `after_utc` mit einer Erzeugung ueber 0 - das braucht keine
    Sonnenaufgangstabelle und funktioniert im Winter genauso wie im Sommer.

    Gibt (None, None) zurueck, wenn die Prognose gar nicht so weit reicht -
    "keine Daten", nicht "kein Ueberschuss".
    """
    if not solar_kwh_by_hour_utc:
        return None, None
    after_utc = dt_util.as_utc(after_utc)
    daylight = [
        hour_start
        for hour_start, energy in solar_kwh_by_hour_utc.items()
        if hour_start >= after_utc and float(energy) > 0.0
    ]
    if not daylight:
        return None, None
    day_local = dt_util.as_local(min(daylight)).date()
    day_iso = day_local.isoformat()
    total = 0.0
    seen = False
    for hour_start, energy in solar_kwh_by_hour_utc.items():
        if dt_util.as_local(hour_start).date() != day_local:
            continue
        if hour_start < after_utc:
            # Nur was NOCH kommt. Ohne diese Grenze zaehlte ein Block, der
            # nachmittags endet, die laengst erzeugte und laengst verbrauchte
            # Mittagsenergie desselben Tages als "Nachfuellung von morgen" mit -
            # und begruendete einen Lauf aus dem Speicher mit Strom, den es
            # nicht mehr gibt. Genau Fall 3 der Rangfolge, den die Nachtregel
            # verhindern soll.
            continue
        rate_kw = house_rate_kw(house_profile_kw, fallback_house_kw, hour_start)
        if rate_kw is None:
            # Ohne Hauslast ist der Ueberschuss dieser Stunde nicht bestimmbar.
            # Ueberspringen wuerde ihn stillschweigend als 0 werten - lieber
            # den ganzen Tag als "keine Daten" melden.
            return None, day_iso
        seen = True
        # Die Prognosestunde ist eine volle Stunde: kW mal 1 h = kWh.
        total += max(0.0, float(energy) - rate_kw)
    if not seen:
        return None, day_iso
    return round(total, 3), day_iso


def projected_solar_fed_spill_kwh(
    solar_kwh_by_hour_utc: dict[datetime, float],
    forecast_days_local: frozenset[str] | set[str] | None,
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None,
    now: datetime,
    *,
    stored_above_floor_kwh: float,
    cap_kwh: float,
    horizon_hours: float,
) -> float | None:
    """Wie viele kWh die SOLARSPEICHER im Horizont abregeln muessten, weil sie
    voll sind - die Zahl, an der Aufgabe #187 die naechtliche Umlagerung
    aufhaengt.

    Schreitet die Prognose stundenweise ab und fuehrt EINEN Fuellstand mit:
    jede Stunde kommt die erwartete Erzeugung hinzu und geht die erwartete
    Hauslast ab. Was ueber `cap_kwh` hinausginge, ist der Ueberlauf - Energie,
    die es an dem Tag gibt, fuer die aber kein Platz mehr ist. Genau der Fall,
    den der SF2400 Pro am 11.08.2026 zwischen 12 und 13 Uhr vorgefuehrt hat:
    98 % SOC, Module abgeregelt, waehrend unten noch Sonne stand.

    Bewusst NICHT `_project_solar_fed_ac_coverage_kwh` aus ha_foxdure.py: die
    Projektion KLEMMT ihren Fuellstand an derselben Decke ab und wirft damit
    genau die Groesse weg, die hier gebraucht wird. Sie beantwortet ausserdem
    eine andere Frage ("traegt die Reserve ueber den Horizont") und laeuft in
    Viertelstunden - eine Aufloesung, die die Prognose gar nicht hergibt
    (stuendliche Quelle, gemessener MAE 0,303 kWh je Stunde, systematischer
    Versatz von rund 1,24 h). Geteilt sind die BAUSTEINE, `hour_solar_kwh` und
    `house_rate_kw` - dieselben, aus denen auch next_solar_relief_start rechnet.

    `stored_above_floor_kwh`/`cap_kwh` sind beide gegen denselben Boden
    gerechnet (die Entladereserve je Geraet), sonst waere die Decke keine.

    Der Fuellstand faellt in den Nachtstunden mit der Hauslast - der Lauf
    unterstellt also, dass die SOLARSPEICHER die Nacht tragen, wie heute. Wenn
    die Umlagerung laeuft, traegt in der ersten Nachthaelfte der AC-Speicher,
    die Solarspeicher bleiben voller und der Ueberlauf faellt GROESSER aus.
    Die Zahl ist damit die untere, vorsichtige Kante - und sie ist nicht
    zirkulaer: sie schaltet die Regel nie ein, weil die Regel schon laeuft.

    None heisst "keine Prognosedaten" (Modul-Docstring) oder "Hauslast fuer
    eine beruehrte Stunde unbekannt" - nie 0,0, denn ein stilles 0 hiesse
    "kein Platzbedarf" und wuerde die Regel stumm abschalten.
    """
    if not solar_kwh_by_hour_utc or cap_kwh <= 0:
        return None
    now = dt_util.as_utc(now)
    hour_cursor = now.replace(minute=0, second=0, microsecond=0)
    running = max(0.0, min(float(stored_above_floor_kwh), float(cap_kwh)))
    spill = 0.0
    seen = False
    for index in range(max(1, int(horizon_hours) + 1)):
        hour_start = hour_cursor + timedelta(hours=index)
        solar_kwh = hour_solar_kwh(solar_kwh_by_hour_utc, forecast_days_local, hour_start)
        if solar_kwh is None:
            # Ende der Prognose - weiter reicht der sichtbare Horizont nicht.
            break
        rate_kw = house_rate_kw(house_profile_kw, fallback_house_kw, hour_start)
        if rate_kw is None:
            return None
        seen = True
        # Die Prognosestunde ist eine volle Stunde: kW mal 1 h = kWh.
        raw = running + solar_kwh - rate_kw
        if raw > cap_kwh:
            spill += raw - cap_kwh
        running = min(max(0.0, raw), cap_kwh)
    if not seen:
        return None
    return round(spill, 3)


def next_solar_relief_start(
    solar_kwh_by_hour_utc: dict[datetime, float],
    forecast_days_local: frozenset[str] | set[str] | None,
    house_profile_kw: list[Any] | None,
    fallback_house_kw: float | None,
    now: datetime,
    *,
    relief_engaged: bool,
    engage_factor: float,
    release_factor: float,
    sustain_hours: int,
    horizon_hours: float,
) -> datetime | None:
    """Beginn der naechsten SOLARPHASE, die das Haus wieder traegt - oder None.

    Aufgabe #255 A): das Mass, nach dem sich die Haushaltsreserve bemisst.
    Vorher war es der naechste guenstigere Preisslot
    (_hours_until_reserve_relief in ha_foxdure.py, mit #255 entfallen); der
    Betreiber hat am 21.08.2026 entschieden, dass die Reserve tragen muss,
    bis die eigene Prognose wieder liefert.

    "Traegt das Haus" heisst hier: die erwartete Erzeugung einer Stunde
    erreicht die erwartete Hauslast derselben Stunde. Das ist der Moment, in
    dem der Speicher aufhoert, sich zu leeren - genau die Groesse, die eine
    Reserve ueberbruecken muss. Bewusst NICHT "die Sonne scheint ueberhaupt":
    eine Stunde mit 18 W Prognose gegen 300 W Hauslast entlastet nichts.

    Zwei Lehren aus dem abgeloesten Preis-Pendant sind woertlich uebernommen,
    beide waren dort belegte Fehler:

    * Es wird NICHT einfach die naechste helle Stunde genommen, sondern eine,
      die `sustain_hours` Stunden am Stueck haelt (oder bis ans Ende der
      Prognose reicht). Ohne diese Bedingung machte drueben eine einzelne
      billige Viertelstunde mitten in einer teuren Strecke die Reserve klein;
      hier waere es eine einzelne helle Stunde in einem trueben Tag.
    * Die laufende Stunde darf selbst die Phase sein (dann liegt der
      Rueckgabewert in der Vergangenheit und der Aufrufer rechnet 0 Stunden
      Ueberbrueckung). Genau deshalb greift die Sustain-Bedingung AUCH auf sie:
      "die Sonne traegt jetzt, aber in einer Stunde nicht mehr" ist keine
      Entlastung, sondern der Vorabend. Drueben hat exakt dieser Fall vor
      einer Preisspitze die Reserveanforderung auf null gesetzt.

    Der Rueckfallabstand (Hausregel, siehe die Konstanten SOLAR_RELIEF_* in
    ha_foxdure.py) steckt in `relief_engaged`: laeuft die Phase schon, reicht
    `release_factor` mal Hauslast, um sie zu halten; um eine neue Phase
    anzuerkennen, braucht es `engage_factor` mal Hauslast. Der Zustand kommt
    als Parameter herein und nicht aus einem Modulglobal, damit die Funktion
    rein und testbar bleibt - dasselbe Muster wie beim Raum-Schutz der
    Solarspeicher.

    Der Halte-Faktor gilt AUSSCHLIESSLICH fuer die laufende Phase, also fuer
    die ununterbrochene Strecke ab der aktuellen Stunde. Sobald sie einmal
    reisst, wird jede weitere Stunde streng bewertet. Sonst wuerde die Frage
    "traegt die Sonne gerade?" die Bewertung einer Phase siebzehn Stunden
    spaeter mitverschieben - gemessen an der echten Prognose des 21./22.08.
    haette der Zielpunkt allein dadurch zwischen 10 und 11 Uhr gewechselt.
    Eine Stunde, die schon am grosszuegigen Faktor scheitert, scheitert am
    strengen erst recht - die Strecke muss deshalb nicht neu bewertet werden.

    None heisst "innerhalb des Horizonts kommt keine solche Phase" - im
    Winter mit reiner Fassaden-PV kann das ueber Tage gelten. Der Aufrufer
    behandelt das wie "keine Daten" und laesst die Reservepruefung ruhen,
    statt eine Zahl zu erfinden. Ebenfalls None, sobald die Hauslast fuer eine
    beruehrte Stunde unbekannt ist: ohne sie ist "traegt das Haus" nicht
    entscheidbar, und ein stilles 0 waere eine Behauptung.
    """
    now = dt_util.as_utc(now)
    hour_cursor = now.replace(minute=0, second=0, microsecond=0)
    in_running_phase = bool(relief_engaged)
    carries: list[tuple[datetime, bool]] = []
    for index in range(max(1, int(horizon_hours) + 1)):
        hour_start = hour_cursor + timedelta(hours=index)
        solar_kwh = hour_solar_kwh(solar_kwh_by_hour_utc, forecast_days_local, hour_start)
        if solar_kwh is None:
            # Ende der Prognose - der sichtbare Horizont hoert hier auf.
            break
        rate_kw = house_rate_kw(house_profile_kw, fallback_house_kw, hour_start)
        if rate_kw is None:
            return None
        # Die Prognosestunde ist eine volle Stunde: kW mal 1 h = kWh.
        factor = release_factor if in_running_phase else engage_factor
        carrying = solar_kwh > 0.0 and solar_kwh >= rate_kw * factor
        if not carrying:
            in_running_phase = False
        carries.append((hour_start, carrying))
    if not carries:
        return None
    total = len(carries)
    needed = max(1, int(sustain_hours))
    for index, (hour_start, carrying) in enumerate(carries):
        if not carrying:
            continue
        run = 1
        cursor = index + 1
        while cursor < total and run < needed and carries[cursor][1]:
            run += 1
            cursor += 1
        # `cursor >= total` ist die "oder bis ans Ende der Prognose"-Klausel:
        # eine Phase, die in den Datenrand laeuft, gilt als bestaetigt statt
        # als zu kurz - sonst waere der letzte Prognosetag strukturell dunkel.
        if run >= needed or cursor >= total:
            return hour_start
    return None


def ceil_to_slot(moment: datetime) -> datetime:
    """Auf die naechste Viertelstunden-Grenze aufrunden (>= moment).

    Nie abrunden: ein rueckdatierter Blockstart ist kein Schoenheitsfehler,
    sondern eine Uhr - der Anlauf-Waechter im "running"-Zweig liest
    scheduled_start_utc als Startzeit und hat am 13.08.2026 eine Spuelmaschine
    nach 43 s abgeschnitten, weil der Block bereits neun Minuten lief.
    """
    moment = dt_util.as_utc(moment)
    remainder = (moment.minute % SLOT_MINUTES) * 60 + moment.second
    if remainder == 0 and moment.microsecond == 0:
        return moment
    return (moment - timedelta(minutes=moment.minute % SLOT_MINUTES)).replace(
        second=0, microsecond=0
    ) + timedelta(minutes=SLOT_MINUTES)


# ======================================================================
# #296 - DER RIEGEL GEGEN DIE PLAN-PROGNOSE
#
# Seit dem 25.09.2026 gibt es eine ZWEITE Prognose-Instanz: den Plan des
# Betreibers fuer die geplante PV-Erweiterung (ha_forecast.py, Abschnitt
# "#296"). Sie rechnet mit 9400 Wp statt 3400 und liefert damit rund die
# doppelte Zahl. Sie ist REINE ANZEIGE - die haerteste Auflage des Auftrags.
#
# WARUM DER RIEGEL HIER SITZT UND NICHT IN ha_forecast.py: weil hier die
# Entscheidung ihre Zahl HOLT. parse_solar_forecast ist die einzige Tuer, durch
# die FOXdure (Speicherladen, Reserve, Ueberschuss) und FOXplugs (Fensterwahl)
# an die Stundenkurve kommen - nachgemessen an den Aufrufstellen
# ha_foxdure.py:6464 und ha_foxplugs.py:3259/2570. Ein Riegel an der
# Prognose-Klasse haette nur gesagt "der Plan weiss, dass er Plan ist"; dieser
# hier sagt "die Entscheidung nimmt ihn nicht an".
#
# UND ER IST DER ZWEITE VON ZWEI, nicht der einzige: die Plan-Instanz schreibt
# `last_forecast` ueberhaupt nicht (ha_forecast.async_plan_forecast). Ohne
# diesen Riegel hier fiele der Plan also schon "nur" auf "keine Prognosedaten"
# zurueck - richtig, aber still. Eine falsch verdrahtete Quelle soll LAUT
# auffallen, und zwar auf dem Weg, auf dem sie gefaehrlich waere.
#
# WAS EIN ABBRUCH HIER BEWIRKT, bewusst gewaehlt: der FOXdure-Tick reisst, der
# Coordinator meldet den Fehlschlag, und FOXdure entscheidet NICHTS. Das ist
# die richtige Richtung - keine Entscheidung ist besser als eine, die auf der
# doppelten Solarzahl beruht (sie wuerde eine Netzladung ablehnen, die
# eigentlich nötig ist, und den Speicher leer in die Nacht schicken).
# ======================================================================

# Der Attributname, an dem eine Anzeige-Quelle zu erkennen ist. Er steht auf
# der anderen Seite in ha_forecast.HomeAssistantSolarForecast.__init__;
# tests/test_prognose_plan.py bindet beide Seiten gegeneinander, damit ein
# Umbenennen hier oder dort nicht still den Riegel entschaerft.
NUR_ANZEIGE_ATTR = "nur_anzeige"


class NurAnzeigeQuelle(RuntimeError):
    """Einer Entscheidung wurde eine Anzeige-Quelle (Plan-Prognose) vorgelegt."""


def pruefe_entscheidungsquelle(forecast_data: Any) -> None:
    """Wirft NurAnzeigeQuelle, wenn `forecast_data` eine Plan-Quelle ist.

    Zwei Pruefungen, und die zweite ist nicht die erste noch einmal:
      * das Attribut an der INSTANZ (nur_anzeige) - so ist die Plan-Instanz
        markiert;
      * der Merker IN DER NUTZLAST (last_forecast["nur_anzeige"] / ["plan"]) -
        so ist eine Zahl markiert, die ueber einen Umweg in ein Objekt geraten
        ist, das selbst nicht als Plan gilt (etwa eine Attrappe, die den
        Plan-Block als last_forecast gesetzt bekommt, oder ein kuenftiger
        Zwischenspeicher, der Blöcke durchreicht).
    """
    if getattr(forecast_data, NUR_ANZEIGE_ATTR, False):
        raise NurAnzeigeQuelle(
            "FOXhome: eine Entscheidung hat die PLAN-Prognose als Quelle bekommen. Der Plan ist "
            "reine Anzeige und rechnet mit den geplanten Flaechen, "
            "nicht mit den gebauten. Richtig ist die echte Instanz (plan=False)."
        )
    letzte = getattr(forecast_data, "last_forecast", None)
    if isinstance(letzte, dict) and (letzte.get(NUR_ANZEIGE_ATTR) or letzte.get("plan")):
        raise NurAnzeigeQuelle(
            "FOXhome: die Kurve dieser Quelle traegt den Plan-Merker. Eine Planzahl darf in keine "
            "Entscheidung geraten."
        )
