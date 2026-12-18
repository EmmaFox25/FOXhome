"""Die Kartenprobe ohne Browser (tests/karte_probe/rechnen.mjs) als Suite: Mit node im PATH laeuft sie und bringt ihre Pruefungen
ein, ohne node meldet die Suite das und zaehlt 0. Darum rechnet der Boden der Laeufer nicht mit ihr; hier gilt ein eigener.

    python3.14 -I tests/test_karte_probe.py
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
PROBE = os.path.join(HIER, "karte_probe", "rechnen.mjs")
MINDEST = 50  # Pruefungen der Probe am 18.12.2026 (0.22.1 KP15 Vorzeichen des Netzzaehlers; 0.21.1 KP13 Trockner und waescheDa; 0.21.0, KP14 Ueberschussgeraete; 0.20.5 KP13 Waesche); weniger heisst, dass Pruefungen verloren gingen


def main() -> int:
    node = shutil.which("node")
    if not node:
        print("Kartenprobe uebersprungen: kein node im PATH (Node 18 oder neuer, ohne Pakete)")
        print("0 von 0 bestanden")
        return 0
    r = subprocess.run([node, PROBE], capture_output=True, text=True, timeout=300)
    m = re.search(r"(\d+) von (\d+) bestanden", r.stdout)
    zu_wenig = bool(m) and int(m.group(2)) < MINDEST
    if zu_wenig:
        print(f"FEHLER: die Probe zaehlt {m.group(2)} Pruefungen, erwartet wenigstens {MINDEST}")
    sys.stdout.write(r.stdout)
    if r.returncode != 0 and r.stderr.strip():
        sys.stdout.write(r.stderr[-3000:])
    return 0 if r.returncode == 0 and m and not zu_wenig else 1


if __name__ == "__main__":
    sys.exit(main())
