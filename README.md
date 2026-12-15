# FOXhome

FOXhome ist eine Integration für Home Assistant. Sie führt Netz, Sonne, Hausspeicher, Wallbox und Haushaltsgeräte eines Haushalts
zusammen: Sie rechnet Haus- und Speicherzahlen, startet Waschmaschine, Trockner und Spülmaschine, wenn der Strom günstig ist, meldet,
wenn ein Gerät fertig ist, und bringt eigene Karten für das Dashboard mit.

*English:* FOXhome is a custom integration for Home Assistant that brings together grid, solar, home batteries, a wallbox and household
appliances. The setup dialogs are available in German and English; the dashboard cards and this documentation are in German.

## Die Teile

- **FOXsun:** Netz, Sonne, Haus und Speicher: Hausverbrauch, Speicherwerte, der Verlauf in Viertelstunden und die Solarprognose.
- **FOXcar** und **FOXcar Box:** Auto und Wallbox: Ladestand, Laden nach Freigabe, Meldungen und Fahrtenbuch.
- **FOXdev:** Haushaltsgeräte an schaltbaren Steckdosen mit Leistungsmesser: Programme, Start nach Sonne, Termin oder sofort, die
  Meldung, wenn ein Gerät fertig ist. Jedes Gerät wird ein eigenes Gerät „FOXdev <Name>“ in Home Assistant.
- **Karten:** fünf Seiten (Übersicht, FOXsun, FOXcar, FOXdev, Haus). FOXhome liefert sie selbst aus, eine Ressource braucht es nicht.

## Was diese Fassung noch nicht kann

- **Andere Wallboxen.** Die Wallbox muss per OCPP direkt an Home Assistant hängen.
- **Andere Tracker.** Das Fahrtenbuch liest Ort, Zündung und km-Zähler als Attribute des Trackers im Auto (`latitude`, `longitude`,
  `ignition`, `odometer`); ein Tracker, der sie anders meldet, führt kein Fahrtenbuch.

## Voraussetzungen

- Home Assistant 2026.12 oder neuer.
- Für FOXsun: ein Netzzähler mit der Leistung in W (+ Bezug, − Einspeisung); für die Speicherzahlen je Speicher mindestens sein
  Ladestand in %.
- Für FOXdev: je Gerät eine schaltbare Steckdose mit Leistungsmesser. Die Maschine muss nach einer Stromunterbrechung von selbst
  weiterlaufen, denn FOXdev startet sie, indem es die Steckdose einschaltet.
- Für die Wallbox: die OCPP-Integration mit der Box und ein Schalter-Helfer für die Ladefreigabe.
- Für FOXcar: die Wallbox und ein Sensor mit dem Ladestand des Autos in %; für das Fahrtenbuch ein Tracker im Auto und ein Kalender.
- Für Meldungen: die Companion-App auf dem Handy.

## Einbau

Dieses Repository ist privat, und der Marketplace (früher HACS) installiert nur aus öffentlichen. Darum von Hand: angemeldet mit dem
eingeladenen Konto auf GitHub „Code“ > „Download ZIP“, daraus den Ordner `custom_components/foxhome` nach `/config/custom_components/`
kopieren und Home Assistant neu starten. Ein Update geht genauso: den Ordner ersetzen und neu starten. Wäre das Repository öffentlich,
ginge es auch über den Marketplace (Menü ⋮ > „Benutzerdefinierte Repositories“, Typ „Integration“); dafür liegt `hacs.json` bei.

Dann: Einstellungen > Geräte & Dienste > „Integration hinzufügen“ > FOXhome. Wie es weitergeht, steht in der
[Anleitung](docs/anleitung.md).

## Dashboard

`dashboard/vorlage.yaml` ist die Vorlage für das Dashboard: fünf Ansichten mit je einer FOXhome-Karte, alles Persönliche (Logos,
Bilder, Titel, Preise) als Kommentar zum Ausfüllen. Wie man sie anlegt, steht oben in der Datei.

## Was FOXhome speichert und wohin es sich verbindet

- FOXhome legt seine Ablage in `/config/.storage` an: SQLite-Dateien `foxhome*.db` und Speicher `foxhome.*`. Wer FOXhome in Home
  Assistant entfernt, entfernt auch sie; andere Dateien bleiben unberührt.
- **Open-Meteo** für die Solarprognose, mit der Kennung „FOXhome-Prognose“ und nur mit eingerichteten Flächen.
- **Nominatim** von OpenStreetMap für die Adressen im Fahrtenbuch, mit der Kennung „FOXhome-Fahrtenbuch“ und nur mit Auto.
- Die Wallbox im eigenen Netz, wenn ihr Zugang eingetragen ist.

Andere Adressen im Netz ruft die Integration nicht auf.

## Prüfen

Die Prüfungen laufen ohne Home Assistant, mit Python 3.14. Sie rechnen mit einem erfundenen Haushalt; Kommentare im Code
verweisen teils auf Pläne und Befunde unter `docs/`, die nicht in diesem Repository liegen. Maßgeblich sind der Code und die
Prüfungen.

```
python3.14 -I tests/run_all.py
```

`werkzeuge/riegel.py` sucht in Dateien nach Adressen, Koordinaten, Schlüsseln und anderem, das nicht in ein öffentliches Repository
gehört:

```
python3.14 -I werkzeuge/riegel.py custom_components dashboard docs tests
```

## Lizenz

MIT, siehe [LICENSE](LICENSE).
