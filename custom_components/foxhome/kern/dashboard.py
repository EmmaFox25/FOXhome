"""FOXhomes eigenes Dashboard (seit 0.22.0, 17.12.2026): was FOXhome beim ersten Start anlegt und wann, ohne HA (Regel BAU).

Bis 0.21.1 legte der Betreiber eines neuen Haushalts das Dashboard von Hand an: dashboard/vorlage.yaml in HAs Raw-Konfigurationseditor
(docs/anleitung.md, Abschnitt 7). Seit 0.22.0 legt FOXhome es einmal selbst an (dashboard.py, ueber HAs eigene Liste der Dashboards, so
wie HA seine Karte "Map" anlegt). Hier steht, was angelegt wird und wann:

  vorlage(pfad)     die fuenf Ansichten der Vorlage ohne ihre Kommentare: Uebersicht, FOXsun, FOXcar, FOXdev und Haus, je als panel mit
                    einer FOXhome-Karte, die den Pfad des Dashboards kennt (dashboard); die vier Seitenkarten mit ansicht: seite. Welche
                    Seiten die Leiste der Karten zeigt, richtet sich wie bei der Vorlage nach den Teilen der Einrichtung.
  ziel(pfad)        wohin: das erste Stueck des Pfads aus dem Haupteintrag (dort verlinken die Meldungen hin), ohne Pfad PFAD_VORGABE
                    (die Vorgabe der Meldungen und der Vorlage). None, wenn HA dort kein Dashboard anlegt (ohne Bindestrich) oder das
                    Stueck anderes als a-z, 0-9 und Bindestriche traegt.
  mit_karten(cfg)   ob eine Konfiguration eine FOXhome-Karte traegt, auch in Stapeln, Abschnitten und Rastern.
  entscheiden(...)  was zu tun ist (AUSGAENGE).

Ein vorhandenes Dashboard fasst FOXhome nie an. Es legt hoechstens einmal an: Der Ausgang steht danach in FOXhomes Speicher
(foxhome.dashboard, aufraeumen.SPEICHER) und geht erst mit dem Entfernen von FOXhome. Loescht der Betreiber das angelegte Dashboard,
bleibt es geloescht; traegt schon ein Dashboard FOXhome-Karten (auch unter einem anderen Pfad), legt FOXhome keins an.
"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple

PFAD_VORGABE = "foxhome-dashboard"  # wie bestand.DASHBOARD ohne "/" und wie dashboard/vorlage.yaml
TITEL = "FOXhome"  # der Name in der Seitenleiste
ICON = "mdi:home-lightning-bolt-outline"
KARTE = "custom:foxhome-"  # so beginnt der Typ jeder FOXhome-Karte (frontend/foxhome-karten.js)

# Die Ansichten wie in dashboard/vorlage.yaml: (path, Titel, Icon, Karte, mit ansicht: seite)
SEITEN: Tuple[Tuple[str, str, str, str, bool], ...] = (
    ("uebersicht", "Übersicht", "mdi:view-dashboard-outline", "foxhome-uebersicht-card", False),
    ("foxsun", "FOXsun", "mdi:solar-power", "foxhome-sun-card", True),
    ("foxcar", "FOXcar", "mdi:car-electric", "foxhome-car-card", True),
    ("foxdev", "FOXdev", "mdi:washing-machine", "foxhome-dev-card", True),
    ("haus", "Haus", "mdi:home-outline", "foxhome-haus-card", True),
)

# Die Ausgaenge von entscheiden (und von dashboard.pruefen: dazu "angelegt" und "fehler")
ERLEDIGT = "erledigt"      # FOXhomes Speicher nennt schon einen Ausgang: nichts mehr tun
VORHANDEN = "vorhanden"    # ein Dashboard traegt schon FOXhome-Karten
UNGUELTIG = "ungueltig"    # der Pfad des Haupteintrags taugt nicht fuer ein Dashboard
BELEGT = "belegt"          # den Pfad gibt es schon (ein Dashboard ohne FOXhome-Karten oder eine andere Seite)
KEIN_WEG = "kein_weg"      # HAs Liste der Dashboards ist nicht erreichbar (ohne Lovelace oder in einer anderen Fassung von HA)
ANLEGEN = "anlegen"
AUSGAENGE = (ERLEDIGT, VORHANDEN, UNGUELTIG, BELEGT, KEIN_WEG, ANLEGEN)
# Was FOXhome sich merkt (danach nie wieder): alles ausser KEIN_WEG und einem Fehler, die beim naechsten Start von HA noch einmal pruefen
MERKEN = (VORHANDEN, UNGUELTIG, BELEGT, "angelegt")

_STUECK = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)+")


def vorlage(pfad: str) -> Dict[str, Any]:
    """Die Konfiguration des Dashboards unter `pfad` (ohne "/"): die fuenf Ansichten von SEITEN, je als panel mit einer Karte."""
    ansichten = []
    for weg, titel, icon, karte, seite in SEITEN:
        k: Dict[str, Any] = {"type": f"custom:{karte}", "dashboard": pfad}
        if seite:
            k["ansicht"] = "seite"
        ansichten.append({"title": titel, "path": weg, "icon": icon, "type": "panel", "cards": [k]})
    return {"views": ansichten}


def ziel(pfad: Any) -> Optional[str]:
    """Wohin das Dashboard kommt: ohne Pfad im Haupteintrag PFAD_VORGABE; sonst sein erstes Stueck ("/mein-dashboard/foxcar" ->
    "mein-dashboard"); None, wenn HA es dort nicht anlegt (ohne Bindestrich) oder andere Zeichen als a-z, 0-9 und - darin stehen."""
    if pfad is None or pfad == "":
        return PFAD_VORGABE
    if not isinstance(pfad, str):
        return None
    stueck = pfad.strip().strip("/").split("/")[0]
    return stueck if _STUECK.fullmatch(stueck) else None


def mit_karten(konfig: Any, tiefe: int = 0) -> bool:
    """Ob die Konfiguration eines Dashboards irgendwo eine FOXhome-Karte traegt (ein "type", der mit KARTE beginnt)."""
    if tiefe > 64:  # eine Konfiguration aus JSON ist nie so tief; gegen Kreise in einem Objekt, das keins ist
        return False
    if isinstance(konfig, dict):
        art = konfig.get("type")
        if isinstance(art, str) and art.startswith(KARTE):
            return True
        return any(mit_karten(w, tiefe + 1) for w in konfig.values())
    if isinstance(konfig, (list, tuple)):
        return any(mit_karten(w, tiefe + 1) for w in konfig)
    return False


def entscheiden(gemerkt: Any, ziel_pfad: Optional[str], vorhanden: Optional[str], belegt: bool, weg: bool) -> str:
    """Was zu tun ist. gemerkt: der Ausgang in FOXhomes Speicher (leer: noch nie geprueft); ziel_pfad: aus ziel(); vorhanden: der Pfad
    eines Dashboards mit FOXhome-Karten (None: keins); belegt: ob es ziel_pfad schon gibt; weg: ob HAs Liste der Dashboards erreichbar
    ist. Die Reihenfolge: was gemerkt ist, gilt; ein Dashboard mit FOXhome-Karten genuegt; dann der Pfad; zuletzt der Weg."""
    if gemerkt:
        return ERLEDIGT
    if vorhanden is not None:
        return VORHANDEN
    if ziel_pfad is None:
        return UNGUELTIG
    if belegt:
        return BELEGT
    if not weg:
        return KEIN_WEG
    return ANLEGEN
