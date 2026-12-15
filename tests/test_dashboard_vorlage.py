"""Pruefungen fuer die Dashboard-Vorlage neuer Haushalte (Stufe 5e der Gliederung, 12.12.2026; docs/gliederung_plan_2026-12-08.md,
Abschnitt 5, Punkte 6 und 7): dashboard/vorlage.yaml. Ohne YAML-Leser (die Pruefumgebung hat keinen): die Pruefungen lesen die Zeilen
der Datei, wie sie geschrieben ist, und vergleichen sie mit der Karte (frontend/foxhome-karten.js).

  DV01  Aufbau: fuenf Ansichten uebersicht, foxsun, foxcar, foxdev und haus, je als panel mit einer Karte
  DV02  Karten: jede Karte ist eine, die foxhome-karten.js anmeldet; die fuenf Seitenkarten je genau einmal
  DV03  Schluessel: jeder Schluessel einer Karte (gesetzt oder als Kommentar angeboten) ist einer, den die Karte liest; jede Karte
        nennt dashboard mit demselben Pfad, die Modulkarten ansicht: seite
  DV04  neutral: keine persoenlichen Woerter (mit dem privaten Teil des Riegels, wo es ihn gibt), keine Adresse im Netz, keine Personen oder Tracker, kein Pfad
        unter /local/ ausser in Kommentaren
  DV05  die Schluessel von Stufe 5e (logo_basis, anlage_bild, auto_icon, auto_titel, rueckblick_ab, verlauf_ab, preis, preis_verlauf,
        box_licht) stehen nur als Kommentar da: ohne sie gelten die neutralen Vorgaben der Karte
  DV06  README.md und die Anleitung (docs/anleitung.md) nennen die Vorlage; im privaten Repo auch das README des oeffentlichen
        (oeffentlich/README.md, draussen README.md; seit Stufe 6d)

Aufruf (vom Repo aus):
    /opt/homebrew/bin/python3.14 -I -B tests/test_dashboard_vorlage.py
"""

from __future__ import annotations

import os
import re
import sys

HIER = os.path.dirname(os.path.abspath(__file__))
WURZEL = os.path.dirname(HIER)
VORLAGE = os.path.join(WURZEL, "dashboard", "vorlage.yaml")
KARTE = os.path.join(WURZEL, "custom_components", "foxhome", "frontend", "foxhome-karten.js")
README = os.path.join(WURZEL, "README.md")
ANLEITUNG = os.path.join(WURZEL, "docs", "anleitung.md")
README_OEFFENTLICH = os.path.join(WURZEL, "oeffentlich", "README.md")  # nur im privaten Repo (draussen ist es README.md)

# Die persoenlichen Woerter prueft der private Teil des Riegels (werkzeuge/ausfuhr/privat.py mit privat_merkmale.json, nur im privaten
# Repo; bis Stufe 6c standen hier Pruefsummen einzelner Woerter). Ohne ihn (oeffentliches Repo) prueft DV04 den Rest.
sys.path.insert(0, os.path.join(WURZEL, "werkzeuge", "ausfuhr"))
try:
    import privat  # noqa: E402
    MERKMALE = privat.Merkmale.laden()
except ImportError:
    MERKMALE = None
SEITEN = {"uebersicht": "foxhome-uebersicht-card", "foxsun": "foxhome-sun-card", "foxcar": "foxhome-car-card",
          "foxdev": "foxhome-dev-card", "haus": "foxhome-haus-card"}
NEU_5E = ["logo_basis", "anlage_bild", "auto_icon", "auto_titel", "rueckblick_ab", "verlauf_ab", "preis", "preis_verlauf", "box_licht"]

ZAHL = 0
FEHLER = []


def check(name: str, bedingung: bool, detail: str = "") -> None:
    """Wie in den anderen Suiten: still, wenn es stimmt; sonst eine Zeile FEHLER (die zaehlen die Mutationsproben)."""
    global ZAHL
    ZAHL += 1
    if not bedingung:
        FEHLER.append(name)
        print("FEHLER", name, str(detail)[:1500])


with open(VORLAGE, encoding="utf-8") as f:
    zeilen = f.read().split("\n")
with open(KARTE, encoding="utf-8") as f:
    karte = f.read()
with open(README, encoding="utf-8") as f:
    readme = f.read()
with open(ANLEITUNG, encoding="utf-8") as f:
    anleitung = f.read()
if os.path.exists(README_OEFFENTLICH):
    with open(README_OEFFENTLICH, encoding="utf-8") as f:
        readme_oeffentlich = f.read()
else:
    readme_oeffentlich = readme

# Die Ansichten und ihre Karten aus den Zeilen: eine Ansicht beginnt mit "  - title:", eine Karte mit "      - type:"; Schluessel der
# Karte stehen mit acht Leerzeichen davor, gesetzt ("key: wert") oder angeboten ("# key: wert", ohne weiteren Abstand nach der Raute).
ansichten = []
for z in zeilen:
    if re.match(r"  - title: ", z):
        ansichten.append({"karten": [], "path": None, "type": None})
    elif ansichten and re.match(r"    (path|type): ", z):
        k, v = z.strip().split(": ", 1)
        ansichten[-1][k] = v
    elif ansichten and re.match(r"      - type: ", z):
        ansichten[-1]["karten"].append({"type": z.split(": ", 1)[1].strip(), "gesetzt": {}, "angeboten": []})
    elif ansichten and ansichten[-1]["karten"]:
        m = re.match(r" {8}([a-z_]+): ?(.*)$", z)
        if m:
            ansichten[-1]["karten"][-1]["gesetzt"][m.group(1)] = m.group(2).split("  #")[0].strip()
        m = re.match(r" {8}# ([a-z_]+):", z)
        if m:
            ansichten[-1]["karten"][-1]["angeboten"].append(m.group(1))

# DV01
pfade = [a["path"] for a in ansichten]
check("DV01 Aufbau: fuenf Ansichten uebersicht, foxsun, foxcar, foxdev und haus, je als panel mit einer Karte",
      pfade == list(SEITEN) and all(a["type"] == "panel" and len(a["karten"]) == 1 for a in ansichten),
      str([(a["path"], a["type"], len(a["karten"])) for a in ansichten]))

# DV02
angemeldet = set(re.findall(r'\["(foxhome-[a-z-]+-card)", Foxhome[A-Za-z]+Card,', karte))
karten = [k for a in ansichten for k in a["karten"]]
typen = [k["type"] for k in karten]
check("DV02 Karten: jede Karte ist eine, die foxhome-karten.js anmeldet; die fuenf Seitenkarten je genau einmal",
      len(angemeldet) >= 5 and all(t.startswith("custom:") and t[7:] in angemeldet for t in typen)
      and all(typen.count("custom:" + n) == 1 for n in SEITEN.values())
      and [a["karten"][0]["type"] for a in ansichten] == ["custom:" + n for n in SEITEN.values()],
      f"{typen} | angemeldet {sorted(angemeldet)}")

# DV03
gelesen = set(re.findall(r"(?:\b|_)config\.([a-z_]+)", karte))
schluessel = sorted({s for k in karten for s in list(k["gesetzt"]) + k["angeboten"]})
fremd = [s for s in schluessel if s not in gelesen]
dash = {k["gesetzt"].get("dashboard") for k in karten}
module = [k for k in karten if k["type"] != "custom:foxhome-uebersicht-card"]
check("DV03 Schluessel: jeder Schluessel einer Karte (gesetzt oder als Kommentar angeboten) ist einer, den die Karte liest; jede Karte "
      "nennt dashboard mit demselben Pfad, die Modulkarten ansicht: seite",
      not fremd and len(schluessel) >= 15 and dash == {"foxhome-dashboard"} and all(k["gesetzt"].get("ansicht") == "seite" for k in module),
      f"fremd {fremd} | dashboard {dash} | ansicht {[k['gesetzt'].get('ansicht') for k in module]}")

# DV04
woerter = {w.lower() for z in zeilen for w in re.findall(r"[A-Za-zÄÖÜäöüß]+", z)}
treffer = sorted({a for z in zeilen for _, _, a in MERKMALE.treffer(z)}) if MERKMALE else []
code = [z.split("#")[0] for z in zeilen]
check("DV04 neutral: keine persoenlichen Woerter (mit dem privaten Teil des Riegels, wo es ihn gibt), keine Adresse im Netz, keine Personen oder Tracker, kein Pfad "
      "unter /local/ ausser in Kommentaren",
      not treffer and (MERKMALE is not None or not os.path.exists(os.path.join(WURZEL, "werkzeuge", "ausfuhr", "privat.py")))
      and not any(re.search(r"\b\d{1,3}(?:\.\d{1,3}){3}\b|https?://", z) for z in zeilen)
      and not any(re.search(r"\b(person|device_tracker|zone)\.", z) for z in zeilen)
      and not any("/local/" in z for z in code) and len(woerter) > 100,
      f"Treffer des privaten Teils: {treffer}")

# DV05
gesetzt = sorted({s for k in karten for s in k["gesetzt"]})
angeboten = {s for k in karten for s in k["angeboten"]}
check("DV05 die Schluessel von Stufe 5e (logo_basis, anlage_bild, auto_icon, auto_titel, rueckblick_ab, verlauf_ab, preis, preis_verlauf, "
      "box_licht) stehen nur als Kommentar da: ohne sie gelten die neutralen Vorgaben der Karte",
      all(s in angeboten for s in NEU_5E) and not any(s in gesetzt for s in NEU_5E),
      f"gesetzt {gesetzt} | fehlen {[s for s in NEU_5E if s not in angeboten]}")

# DV06
check("DV06 README.md und die Anleitung nennen die Vorlage, im privaten Repo auch das README des oeffentlichen",
      all("dashboard/vorlage.yaml" in t for t in (readme, anleitung, readme_oeffentlich)))

print(f"{ZAHL - len(FEHLER)} von {ZAHL} bestanden")
sys.exit(1 if FEHLER else 0)
