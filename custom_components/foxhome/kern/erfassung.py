"""Die Aufnahme: aus den Proben eines Takts werden Viertelstunden-Zeilen und Ereignisse. Reine Funktionen, kein HA.

Was aufgenommen wird (Regelwerk V14: „ab da wird gefahren und geladen das können wir dann schon aufnehmen“):
- je Viertelstunde und Zahlengroesse: Mittel, kleinster, groesster und letzter Wert der Proben, dazu ihre Zahl. Der letzte
  Wert ist bei Zaehlerstaenden (kWh) der Stand am Ende der Viertelstunde; die Differenz zweier Staende ist die Energie.
- je Textgroesse (Status der Wallbox, Zustand eines Geraets, Anwesenheit) jeder Wechsel als Ereignis, mit altem und neuem
  Wert. Beim ersten Takt nach dem Start steht jeder Text einmal als Anfangszustand da.

Eine Viertelstunde ohne einen einzigen Wert einer Groesse wird trotzdem geschrieben, mit n = 0 und leeren Werten. Eine
Luecke soll man sehen (Memory `stilles-weglassen-braucht-ein-zeichen`).

Die Viertelstunden liegen auf dem UTC-Raster; in Europe/Berlin faellt es auf das Raster der Ortszeit (ganze Stunden Versatz).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Mapping, Optional, Tuple, Union

VIERTELSTUNDE_S = 900

Wert = Union[float, str, None]


@dataclass(frozen=True)
class Zeile:
    anfang_ts: int
    name: str
    n: int
    mittel: Optional[float] = None
    kleinster: Optional[float] = None
    groesster: Optional[float] = None
    letzter: Optional[float] = None
    text: Optional[str] = None


@dataclass(frozen=True)
class Ereignis:
    ts: float
    name: str
    alt: Optional[str]
    neu: Optional[str]
    art: str  # "anfang" oder "wechsel"


class _Eimer:
    __slots__ = ("summe", "n", "kleinster", "groesster", "letzter", "text")

    def __init__(self) -> None:
        self.summe, self.n = 0.0, 0
        self.kleinster: Optional[float] = None
        self.groesster: Optional[float] = None
        self.letzter: Optional[float] = None
        self.text: Optional[str] = None


_NIE = object()


class Erfasser:
    """Sammelt die Proben eines Takts. `probe` liefert die Zeilen fertiger Viertelstunden und die Ereignisse."""

    def __init__(self, ist_text: Callable[[str], bool] = lambda name: False) -> None:
        self._ist_text_name = ist_text
        self._anfang: Optional[int] = None
        self._eimer: Dict[str, _Eimer] = {}
        self._texte: Dict[str, object] = {}

    @property
    def offene_viertelstunde(self) -> Optional[int]:
        return self._anfang

    def probe(self, ts: float, werte: Mapping[str, Wert]) -> Tuple[List[Zeile], List[Ereignis]]:
        anfang = int(ts // VIERTELSTUNDE_S) * VIERTELSTUNDE_S
        zeilen: List[Zeile] = []
        if self._anfang is not None and anfang != self._anfang:
            zeilen = self._abschluss()
        self._anfang = anfang
        ereignisse: List[Ereignis] = []
        for name, wert in werte.items():
            eimer = self._eimer.setdefault(name, _Eimer())
            if self._ist_text(name, wert):
                alt = self._texte.get(name, _NIE)
                if alt is _NIE:
                    ereignisse.append(Ereignis(ts, name, None, wert, "anfang"))
                elif alt != wert:
                    ereignisse.append(Ereignis(ts, name, alt, wert, "wechsel"))  # type: ignore[arg-type]
                self._texte[name] = wert
                if wert is not None:
                    eimer.n += 1
                eimer.text = wert  # type: ignore[assignment]
            elif wert is not None:
                eimer.summe += wert  # type: ignore[operator]
                eimer.n += 1
                eimer.kleinster = wert if eimer.kleinster is None else min(eimer.kleinster, wert)  # type: ignore[type-var]
                eimer.groesster = wert if eimer.groesster is None else max(eimer.groesster, wert)  # type: ignore[type-var]
                eimer.letzter = wert  # type: ignore[assignment]
        return zeilen, ereignisse

    def abschluss(self) -> List[Zeile]:
        """Schliesst die offene Viertelstunde ab (beim Entladen der Integration)."""
        zeilen = self._abschluss()
        self._anfang = None
        return zeilen

    def _ist_text(self, name: str, wert: Wert) -> bool:
        return self._ist_text_name(name) or isinstance(wert, str)

    def _abschluss(self) -> List[Zeile]:
        if self._anfang is None:
            return []
        zeilen = []
        for name, e in sorted(self._eimer.items()):
            if self._ist_text_name(name) or e.text is not None:
                zeilen.append(Zeile(self._anfang, name, e.n, text=e.text))
            else:
                zeilen.append(Zeile(self._anfang, name, e.n,
                                    mittel=(e.summe / e.n) if e.n else None,
                                    kleinster=e.kleinster, groesster=e.groesster, letzter=e.letzter))
        self._eimer = {}
        return zeilen
