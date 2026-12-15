# FOXhome, Baustein 6c Stufe 1 (03.12.2026): FOXcores Flottensummen ueber die Speicher (fuer die Bilanz).
#
# Eigene Quelle seit Stufe 2 der Gliederung (09.12.2026, docs/gliederung_plan_2026-12-08.md, 7). Entstanden Wort fuer Wort aus FOXcore
# custom_components/foxcore/fleet_math.py (Commit 6fb9aec) mit werkzeuge/haus_speicher_port.py, ganz, ohne eine Aenderung. Abweichungen
# von damals sind im Text mit "FOXhome:" markiert. Das Werkzeug und die Gegenprobe gegen FOXcores Code
# (werkzeuge/haus_speicher_gegenprobe.py) sind in Rente, zuletzt im Commit 1267de7. Die Datei wird jetzt direkt gepflegt.
"""Die eine Rechenstelle fuer Flottensummen ueber die Speichergeraete.

Bis zum 27.08.2026 (Sanierungsplan Stufe 2d) stand dieselbe Rechnung zweimal
im Code - in ha_live.py fuer den 2-Sekunden-Livekanal und in sensor.py als
Rueckfall derselben Entitaet (storage_soc). Die beiden Fassungen waren
auseinandergelaufen:

    ha_live      mischt beide Geraetegruppen (kapazitaetsgewichtet UND
                 einfach gemittelt), wenn beide belegt sind
    sensor.py    hatte diesen Zweig nicht und warf die Geraete mit
                 unbekannter Kapazitaet still weg

Der Mischzweig ist in ha_live.py zweimal ausdruecklich begruendet: ein Geraet
mit momentan unbekannter Kapazitaet darf nicht aus der Hauszahl verschwinden,
nur weil ein ANDERES Geraet in diesem Tick eine bekannte hat.

WIE ERREICHBAR IST DER FALL? "SOC bekannt, Kapazitaet unbekannt" entsteht
real: soc_percent kommt aus properties.electricLevel, battery_capacity_kwh
aus packData (zendure_client.py) - ein Report mit properties, aber leerem
packData erzeugt genau diese Mischlage, und der Reading-Zustand wird
ungemischt ersetzt. Der Fall trifft ha_live also wirklich; dort wurde
allerdings schon richtig gerechnet. Der falsche Zweig in sensor.py ist ein
RUECKFALL, der nur greift, wenn der Livekanal gar keinen SOC liefert - er
war damit latent, nicht scharf. Diese Zusammenlegung korrigiert deshalb
keine Zahl, die heute auf dem Dashboard steht; sie verhindert, dass die
beiden Fassungen weiter auseinanderlaufen.

WAS HIER BEWUSST NICHT DRINSTEHT:

- Die GERAETEAUSWAHL. sensor.py filtert auf control_capable, zugewiesen und
  nicht versteckt; ha_live nimmt die Liste, wie sie kommt. Das ist eine
  bewusste Unterscheidung, kein Zwilling - jeder Aufrufer waehlt selbst und
  reicht die fertige Liste herein.
- Die RUNDUNG. Sie gehoert an die Anzeige. Beide Aufrufer runden ohnehin
  noch einmal; rundete dieses Modul mit, entstuende eine Doppelrundung, die
  sich um 0,01 kWh vom direkten Weg unterscheiden kann.

Ohne jeden homeassistant-Import - wie tariff.py und solar_window.py. Das ist
kein Stil, sondern Voraussetzung: nur so laesst sich das Modul in
tests/test_fleet_math.py ohne die HA-Attrappe laden.
"""

from __future__ import annotations

from typing import Any


def number(value: Any) -> float | None:
    """Zahl aus einem Geraetefeld lesen, oder None.

    Ein bool ist KEINE Zahl. Das ist die strengere der beiden Familien, die
    im Repo existieren (die andere macht True zu 1.0), und fuer eine
    Energiesumme die richtige: ein Schalter ist keine Kilowattstunde. Der
    Vergleich `number == number` am Ende faengt NaN ab - float("nan") laesst
    sich sonst widerspruchslos aufaddieren und macht die ganze Summe zu NaN.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if value == value else None
    try:
        text = str(value).strip().replace(",", ".")
        if text.lower() in {"", "unknown", "unavailable", "none", "null"}:
            return None
        parsed = float(text)
    except (TypeError, ValueError):
        return None
    return parsed if parsed == parsed else None


def sum_devices(devices: list[dict[str, Any]], *keys: str) -> float | None:
    """Summiert je Geraet den ERSTEN Schluessel, der eine Zahl hergibt.

    Gibt None zurueck, wenn kein einziges Geraet einen Wert hatte - "keine
    Daten" ist etwas anderes als "null Kilowattstunden". Ungerundet.
    """
    total = 0.0
    found = False
    for device in devices:
        for key in keys:
            value = number(device.get(key))
            if value is not None:
                total += value
                found = True
                break
    return total if found else None


def weighted_soc(devices: list[dict[str, Any]]) -> float | None:
    """Kapazitaetsgewichteter Flotten-SOC, ungerundet.

    Geraete ohne bekannte Kapazitaet fallen auf ein einfaches Mittel zurueck.
    Sind BEIDE Gruppen belegt, werden sie gemischt: die kapazitaetsgewichtete
    Gruppe zaehlt als EIN Datenpunkt (ihr eigener gewichteter Schnitt) und
    steht gleichberechtigt neben dem SOC jedes Geraets mit unbekannter
    Kapazitaet. Es gibt keine Zahl, mit der man die zweite Gruppe gewichten
    koennte - sie deshalb ganz wegzulassen waere aber schlechter, denn dann
    verschwindet ein real vorhandener Speicher aus der Hauszahl.
    """
    weighted = 0.0
    capacity_sum = 0.0
    simple: list[float] = []
    for device in devices:
        soc = number(device.get("soc_percent"))
        if soc is None:
            continue
        capacity = number(device.get("battery_capacity_kwh"))
        if capacity is not None and capacity > 0:
            weighted += soc * capacity
            capacity_sum += capacity
        else:
            simple.append(soc)
    if capacity_sum > 0 and simple:
        combined = [weighted / capacity_sum, *simple]
        return sum(combined) / len(combined)
    if capacity_sum > 0:
        return weighted / capacity_sum
    return sum(simple) / len(simple) if simple else None
