"""Der gemeinsame Laeufer der Suiten: faehrt jede tests/test_*.py im eigenen Prozess und zaehlt zusammen (seit Stufe 6c der
Gliederung; benutzt von tests/run_all.py, im oeffentlichen Repo mit der Liste der oeffentlichen Suiten).

Gruen heisst: jede erwartete Suite lief, jede mit Exit-Code 0, und zusammen mindestens der Boden. Eine abgestuerzte Suite bringt ihre
Zusicherungen gar nicht erst ein, ihre Zaehlzeile allein saehe dann wie Bestehen aus; deshalb zaehlen die erwarteten Suiten und der
Boden mit. Jede Suite gibt am Ende "<gruen> von <alle> bestanden" aus und endet mit Exit-Code 0 nur, wenn alles stimmt.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from typing import List, Optional

HIER = os.path.dirname(os.path.abspath(__file__))


def main(erwartet: List[str], mindest: int, python: Optional[str] = None) -> int:
    python = python or sys.executable
    gefunden = sorted(n for n in os.listdir(HIER) if n.startswith("test_") and n.endswith(".py"))
    fehlend = sorted(set(erwartet) - set(gefunden))
    neu = sorted(set(gefunden) - set(erwartet))
    summe, gruen, ok = 0, 0, True
    for name in gefunden:
        r = subprocess.run([python, "-I", "-B", os.path.join(HIER, name)], capture_output=True, text=True)
        m = re.search(r"(\d+) von (\d+) bestanden", r.stdout)
        if m is None or r.returncode != 0:
            ok = False
            print(f"ROT  {name}: Exit {r.returncode}, {m.group(0) if m else 'keine Zaehlzeile'}")
            for zeile in (r.stdout + r.stderr).strip().splitlines()[-12:]:
                print(f"     {zeile}")
        else:
            print(f"GRUEN {name}: {m.group(0)}")
        if m:
            gruen += int(m.group(1))
            summe += int(m.group(2))
    if fehlend:
        ok = False
        print(f"ROT  erwartete Suiten fehlen: {', '.join(fehlend)}")
    if neu:
        print(f"HINWEIS neue Suiten, noch nicht in der Liste der erwarteten: {', '.join(neu)}")
    if summe < mindest:
        ok = False
    print(f"{gruen} von {summe} Zusicherungen in {len(gefunden)} Suiten; Boden {mindest}, Abstand {summe - mindest}")
    print("GESAMT: " + ("gruen" if ok and gruen == summe else "ROT"))
    return 0 if ok and gruen == summe else 1
