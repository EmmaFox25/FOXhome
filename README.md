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
  Meldung, wenn ein Gerät fertig ist. Eine Wärmepumpe oder Heizung an einem Schalter geht von Hand an oder aus oder mit dem Überschuss.
  Jedes Gerät wird ein eigenes Gerät „FOXdev <Name>“ in Home Assistant.
- **Karten:** fünf Seiten (Übersicht, FOXsun, FOXcar, FOXdev, Haus). FOXhome liefert sie selbst aus, eine Ressource braucht es nicht.

## Was diese Fassung noch nicht kann

- **Andere Wallboxen.** Die Wallbox muss per OCPP direkt an Home Assistant hängen.
- **Andere Tracker.** Das Fahrtenbuch liest Ort, Zündung und km-Zähler als Attribute des Trackers im Auto (`latitude`, `longitude`,
  `ignition`, `odometer`); ein Tracker, der sie anders meldet, führt kein Fahrtenbuch.

## Voraussetzungen

- Home Assistant 2026.12 oder neuer.
- Für FOXsun: ein Netzzähler mit der Leistung in W oder kW (+ Bezug, − Einspeisung; zählt er andersherum, dreht der Schalter
  „Netzleistung umdrehen“ unter „Neu konfigurieren“ das Vorzeichen); für die Speicherzahlen je Speicher mindestens sein
  Ladestand in %.
- Für FOXdev: je Gerät eine schaltbare Steckdose mit Leistungsmesser. Die Maschine muss nach einer Stromunterbrechung von selbst
  weiterlaufen, denn FOXdev startet sie, indem es die Steckdose einschaltet. Für eine Wärmepumpe oder Heizung reicht ein Schalter
  (Steckdose oder Relais); für den Betrieb mit dem Überschuss braucht es den Netzzähler von FOXsun.
- Für die Wallbox: die OCPP-Integration mit der Box und ein Schalter-Helfer für die Ladefreigabe.
- Für FOXcar: die Wallbox und ein Sensor mit dem Ladestand des Autos in %; für das Fahrtenbuch ein Tracker im Auto und ein Kalender.
- Für Meldungen: die Companion-App auf dem Handy.

## Einbau

Über den Marketplace, der seit Home Assistant 2026.11 eingebaut ist. Am einfachsten mit diesem Link; er öffnet FOXhome im
Marketplace der eigenen Home Assistant:

[![FOXhome im Marketplace öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=EmmaFox25&repository=FOXhome&category=integration)

Oder von Hand: Einstellungen > Marketplace > „Add from link“ und die Adresse dieses Repositorys eintragen. Für Repositorys außerhalb
des Katalogs braucht Home Assistant eine Verbindung zu GitHub; ein kostenloses Konto genügt. Dann FOXhome herunterladen und Home
Assistant neu starten. Neue Fassungen erscheinen als Update unter Einstellungen > Updates; bei Repositorys außerhalb des Katalogs
fragt Home Assistant etwa alle zwei Tage nach.

Ohne Marketplace: „Code“ > „Download ZIP“, daraus den Ordner `custom_components/foxhome` nach `/config/custom_components/` kopieren
und Home Assistant neu starten. Ein Update geht genauso: den Ordner ersetzen und neu starten.

Dann: Einstellungen > Geräte & Dienste > „Integration hinzufügen“ > FOXhome. Wie es weitergeht, steht in der
[Anleitung](docs/anleitung.md).

## Dashboard

FOXhome legt das Dashboard „FOXhome“ selbst an, sobald es eingerichtet ist und Home Assistant läuft: fünf Ansichten mit je einer
FOXhome-Karte, einmal, und nur wenn es noch keins mit FOXhome-Karten gibt und der Pfad frei ist. Ein vorhandenes Dashboard ändert es
nie, ein gelöschtes legt es nicht wieder an. `dashboard/vorlage.yaml` ist dieselbe Vorlage zum Anlegen von Hand, alles Persönliche
(Logos, Bilder, Titel, Preise) als Kommentar zum Ausfüllen. Wie man sie anlegt, steht oben in der Datei.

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

Die Rechnungen der Karte (`custom_components/foxhome/frontend/foxhome-karten.js`) prüft eine eigene Probe mit erfundenen Werten,
ohne Browser und ohne Pakete; sie braucht Node 18 oder neuer. `tests/run_all.py` fährt sie mit, wenn `node` da ist, sonst meldet
die Suite sie als übersprungen.

```
node tests/karte_probe/rechnen.mjs
```

`werkzeuge/riegel.py` sucht in Dateien nach Adressen, Koordinaten, Schlüsseln und anderem, das nicht in ein öffentliches Repository
gehört. Ein PNG wie das Icon prüft er an seinem Aufbau: nur Bilddaten, kein Text, keine Metadaten.

```
python3.14 -I werkzeuge/riegel.py custom_components dashboard docs tests
```

## Lizenz

MIT, siehe [LICENSE](LICENSE).
