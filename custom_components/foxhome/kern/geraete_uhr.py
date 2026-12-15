"""FOXhome, Baustein 5a: HAs dt_util ohne HA, fuer den Kern der Geraete (kern/geraete.py, kern/geraete_sonne.py).

FOXplugs rechnet mit `homeassistant.util.dt` (as_local 19-mal, as_utc 23-mal, parse_datetime 4-mal, utc_from_timestamp 8-mal,
utcnow 5-mal). Der Kern darf HA nicht importieren (Regel BAU), also steht hier dasselbe Verhalten: Vorlage ist
homeassistant/util/dt.py aus HA 2026.10.4 (venv der PV-Jahresprognose; die Anlage hat 2026.11.3, die Funktionen sind dort gleich),
die Standardzone ist Europe/Berlin wie auf der Anlage (HA setzt sie beim Start mit set_default_time_zone).

Wortgleich mit HA: UTC, DEFAULT_TIME_ZONE, utcnow, now, as_utc, as_local, utc_from_timestamp, start_of_local_day, as_timestamp,
DATETIME_RE und der Rueckfall von parse_datetime. Nachgebaut ist nur das, was HA aus einer Fremdbibliothek holt: ciso8601 (C), das
parse_datetime zuerst fragt. `_wie_ciso8601` liest dieselbe Teilmenge von ISO 8601 wie ciso8601 2.3.3 (Datum erweitert oder
Grundform, Woche, Ordinaltag, "JJJJ-MM", Trenner T/t/Leerzeichen, 24:00, Bruchteile mit Punkt oder Komma, Zone Z/z/+hh/+hhmm/+hh:mm)
und wirft ValueError, wo ciso8601 wirft - dann greift HAs eigener Rueckfall (DATETIME_RE), genau wie in HA. Einziger Unterschied:
eine Zone ungleich UTC ist hier datetime.timezone statt ciso8601.FixedOffset (gleicher Versatz, gleiche isoformat-Ausgabe, gleicher
Vergleich). Belegt mit werkzeuge/geraete_uhr_probe.py gegen das echte HA (ciso8601 2.3.3), die Faelle stehen in
tests/geraete_faelle/uhr_2026-12-02.json.gz und werden in tests/test_geraete.py nachgerechnet.

Pruefstaende stellen die Uhr, indem sie `utcnow` dieses Moduls ersetzen (so tun es FOXcores Pruefungen mit dt_util.utcnow).
"""

from __future__ import annotations

from contextlib import suppress
import datetime as dt
from functools import partial
import re
from typing import Any
import zoneinfo

DATE_STR_FORMAT = "%Y-%m-%d"
UTC = dt.UTC
DEFAULT_TIME_ZONE: dt.tzinfo = zoneinfo.ZoneInfo("Europe/Berlin")

# Copyright (c) Django Software Foundation and individual contributors.
# All rights reserved.
# https://github.com/django/django/blob/main/LICENSE
DATETIME_RE = re.compile(
    r"(?P<year>\d{4})-(?P<month>\d{1,2})-(?P<day>\d{1,2})"
    r"[T ](?P<hour>\d{1,2}):(?P<minute>\d{1,2})"
    r"(?::(?P<second>\d{1,2})(?:\.(?P<microsecond>\d{1,6})\d{0,6})?)?"
    r"(?P<tzinfo>Z|[+-]\d{2}(?::?\d{2})?)?$"
)

# We use a partial here since it is implemented in native code
# and avoids the global lookup of UTC
utcnow = partial(dt.datetime.now, UTC)
utcnow.__doc__ = "Get now in UTC time."


def now(time_zone: dt.tzinfo | None = None) -> dt.datetime:
    """Get now in specified time zone."""
    return dt.datetime.now(time_zone or DEFAULT_TIME_ZONE)


def as_utc(dattim: dt.datetime) -> dt.datetime:
    """Return a datetime as UTC time.

    Assumes datetime without tzinfo to be in the DEFAULT_TIME_ZONE.
    """
    if dattim.tzinfo == UTC:
        return dattim
    if dattim.tzinfo is None:
        dattim = dattim.replace(tzinfo=DEFAULT_TIME_ZONE)

    return dattim.astimezone(UTC)


def as_timestamp(dt_value: dt.datetime | str) -> float:
    """Convert a date/time into a unix time (seconds since 1970)."""
    parsed_dt: dt.datetime | None
    if isinstance(dt_value, dt.datetime):
        parsed_dt = dt_value
    else:
        parsed_dt = parse_datetime(str(dt_value))
    if parsed_dt is None:
        raise ValueError("not a valid date/time.")
    return parsed_dt.timestamp()


def as_local(dattim: dt.datetime) -> dt.datetime:
    """Convert a UTC datetime object to local time zone."""
    if dattim.tzinfo == DEFAULT_TIME_ZONE:
        return dattim
    if dattim.tzinfo is None:
        dattim = dattim.replace(tzinfo=DEFAULT_TIME_ZONE)

    return dattim.astimezone(DEFAULT_TIME_ZONE)


# We use a partial here to improve performance by avoiding the global lookup
# of UTC and the function call overhead.
utc_from_timestamp = partial(dt.datetime.fromtimestamp, tz=UTC)
"""Return a UTC time from a timestamp."""


def start_of_local_day(dt_or_d: dt.date | dt.datetime | None = None) -> dt.datetime:
    """Return local datetime object of start of day from date or datetime."""
    if dt_or_d is None:
        date: dt.date = now().date()
    elif isinstance(dt_or_d, dt.datetime):
        date = dt_or_d.date()
    else:
        date = dt_or_d

    return dt.datetime.combine(date, dt.time(), tzinfo=DEFAULT_TIME_ZONE)


def parse_datetime(dt_str: str, *, raise_on_error: bool = False) -> dt.datetime | None:
    """Parse a string and return a datetime.datetime.

    This function supports time zone offsets. When the input contains one,
    the output uses a timezone with a fixed offset from UTC.
    Raises ValueError if the input is well formatted but not a valid datetime.

    If the input isn't well formatted, returns None if raise_on_error is False
    or raises ValueError if it's True.
    """
    # First try if the string can be parsed by the fast ciso8601 library
    # (FOXhome: dieselbe Teilmenge in reinem Python, _wie_ciso8601)
    with suppress(ValueError, IndexError):
        return _wie_ciso8601(dt_str)

    # ciso8601 failed to parse the string, fall back to regex
    if not (match := DATETIME_RE.match(dt_str)):
        if raise_on_error:
            raise ValueError
        return None
    kws: dict[str, Any] = match.groupdict()
    if kws["microsecond"]:
        kws["microsecond"] = kws["microsecond"].ljust(6, "0")
    tzinfo_str = kws.pop("tzinfo")

    tzinfo: dt.tzinfo | None = None
    if tzinfo_str == "Z":
        tzinfo = UTC
    elif tzinfo_str is not None:
        offset_mins = int(tzinfo_str[-2:]) if len(tzinfo_str) > 3 else 0
        offset_hours = int(tzinfo_str[1:3])
        offset = dt.timedelta(hours=offset_hours, minutes=offset_mins)
        if tzinfo_str[0] == "-":
            offset = -offset
        tzinfo = dt.timezone(offset)
    kws = {k: int(v) for k, v in kws.items() if v is not None}
    kws["tzinfo"] = tzinfo
    return dt.datetime(**kws)


# ----------------------------------------------------------------------------------------------------------------------------
# ciso8601 2.3.3 in reinem Python (FOXhome). Wirft ValueError, wo ciso8601 wirft; parse_datetime faengt das wie bei HA ab.
# ----------------------------------------------------------------------------------------------------------------------------
_ZIFFERN = frozenset("0123456789")
_DATUM_ZEIT_TRENNER = frozenset("Tt ")


class _Leser:
    __slots__ = ("text", "pos")

    def __init__(self, text: str) -> None:
        self.text = text
        self.pos = 0

    def zeichen(self) -> str:
        return self.text[self.pos] if self.pos < len(self.text) else ""

    def zahl(self, stellen: int) -> int:
        teil = self.text[self.pos:self.pos + stellen]
        if len(teil) != stellen or any(z not in _ZIFFERN for z in teil):
            raise ValueError("ciso8601: %d Ziffern erwartet" % stellen)
        self.pos += stellen
        return int(teil)

    def trenner(self, erlaubt: str) -> None:
        if self.zeichen() == "" or self.zeichen() not in erlaubt:
            raise ValueError("ciso8601: Trenner erwartet")
        self.pos += 1


def _wie_ciso8601(dt_str: str) -> dt.datetime:
    """ciso8601.parse_datetime nachgebaut (Grammatik und Grenzen am echten ciso8601 2.3.3 gemessen, geraete_uhr_probe.py)."""
    if not isinstance(dt_str, str):
        raise TypeError("argument must be str")
    les = _Leser(dt_str)
    jahr = les.zahl(4)
    monat = tag = 1
    woche: int | None = None
    ordinal: int | None = None
    wochentag = 0
    erweitert = False
    if les.zeichen() == "-":
        les.pos += 1
        erweitert = True
        if les.zeichen() == "W":
            les.pos += 1
            woche = les.zahl(2)
            wochentag = 1
            if les.zeichen() not in ("", *_DATUM_ZEIT_TRENNER):
                les.trenner("-")
                wochentag = les.zahl(1)
        else:
            monat = les.zahl(2)
            if les.zeichen() == "-":
                les.pos += 1
                tag = les.zahl(2)
            elif les.zeichen() in _ZIFFERN:
                ordinal = monat * 10 + les.zahl(1)
    elif les.zeichen() == "W":
        les.pos += 1
        woche = les.zahl(2)
        wochentag = 1
        if les.zeichen() not in ("", *_DATUM_ZEIT_TRENNER):
            wochentag = les.zahl(1)
    else:
        monat = les.zahl(2)
        if les.zeichen() in _ZIFFERN and les.text[les.pos + 1:les.pos + 2] in _ZIFFERN and (
                les.text[les.pos + 2:les.pos + 3] == "" or les.text[les.pos + 2:les.pos + 3] not in _ZIFFERN):
            tag = les.zahl(2)
        elif les.zeichen() in _ZIFFERN:
            ordinal = monat * 10 + les.zahl(1)
        else:
            raise ValueError("ciso8601: JJJJMM ist kein Datum")
    stunde = minute = sekunde = mikro = 0
    zone: dt.tzinfo | None = None
    mitternacht_danach = False
    if les.zeichen() != "":
        les.trenner("Tt ")
        stunde = les.zahl(2)
        if les.zeichen() not in ("", "Z", "z", "+", "-"):
            if erweitert:
                les.trenner(":")
            minute = les.zahl(2)
            if les.zeichen() not in ("", "Z", "z", "+", "-"):
                if erweitert:
                    les.trenner(":")
                sekunde = les.zahl(2)
                if les.zeichen() in (".", ","):
                    les.pos += 1
                    ziffern = 0
                    while les.zeichen() in _ZIFFERN and les.zeichen() != "":
                        if ziffern < 6:
                            mikro = mikro * 10 + int(les.zeichen())
                        ziffern += 1
                        les.pos += 1
                    if ziffern == 0:
                        raise ValueError("ciso8601: Bruchteil ohne Ziffer")
                    mikro *= 10 ** max(0, 6 - ziffern)
        if stunde == 24 and minute == 0 and sekunde == 0 and mikro == 0:
            stunde = 0
            mitternacht_danach = True
        if les.zeichen() in ("Z", "z"):
            les.pos += 1
            zone = UTC
        elif les.zeichen() in ("+", "-"):
            vorzeichen = 1 if les.zeichen() == "+" else -1
            les.pos += 1
            zone_h = les.zahl(2)
            zone_m = 0
            if les.zeichen() != "":
                if les.zeichen() == ":":
                    les.pos += 1
                zone_m = les.zahl(2)
            if zone_h > 23 or zone_m > 59:
                raise ValueError("ciso8601: Zone ausserhalb")
            versatz = vorzeichen * (zone_h * 60 + zone_m)
            zone = UTC if versatz == 0 else dt.timezone(dt.timedelta(minutes=versatz))
    if les.zeichen() != "":
        raise ValueError("ciso8601: Rest nach dem Ende")
    if woche is not None:
        datum = dt.date.fromisocalendar(jahr, woche, wochentag)
    elif ordinal is not None:
        if ordinal < 1 or ordinal > (366 if (jahr % 4 == 0 and (jahr % 100 != 0 or jahr % 400 == 0)) else 365):
            raise ValueError("ciso8601: Ordinaltag ausserhalb")
        datum = dt.date(jahr, 1, 1) + dt.timedelta(days=ordinal - 1)
    else:
        datum = dt.date(jahr, monat, tag)
    wert = dt.datetime(datum.year, datum.month, datum.day, stunde, minute, sekunde, mikro, tzinfo=zone)
    if mitternacht_danach:
        wert += dt.timedelta(days=1)
    return wert
