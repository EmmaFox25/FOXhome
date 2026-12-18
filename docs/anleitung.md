# FOXhome in einem neuen Haushalt einrichten

Diese Anleitung führt vom Einbau bis zum Dashboard. Die Dialoge gibt es auf Deutsch und Englisch, die Karten nur auf Deutsch. Was die
Fassung noch nicht kann (andere Wallboxen als über OCPP, andere Tracker), steht im [README](../README.md).

## 1. Was vorher in Home Assistant da sein sollte

Nichts davon ist Pflicht für den Anfang. Es richtet sich danach, was FOXhome tun soll:

- **Netz:** die Leistung am Netzzähler in W (+ Bezug, − Einspeisung); wahlweise die drei Phasen und die Zählerstände von Bezug und
  Einspeisung in kWh.
- **Solarprognose:** nur der Heimatort von Home Assistant (Einstellungen → System → Allgemein); die Flächen kommen in Abschnitt 5 dazu.
- **Hausspeicher:** je Speicher sein Ladestand in %; wo es sie gibt, auch Kapazität, Boden, Obergrenze, Lade- und Entladeleistung,
  die Leistung eigener Module und die Nennleistung der Abgabe.
- **Haushaltsgeräte:** je Waschmaschine, Trockner oder Spülmaschine eine schaltbare Steckdose (`switch`) mit Leistungsmesser
  (`sensor` in W oder kW). Die Maschine muss nach einer Stromunterbrechung von selbst weiterlaufen: FOXdev startet sie, indem es die
  Steckdose einschaltet.
- **Wärmepumpe oder Heizung:** ein Schalter (`switch`, Steckdose oder Relais), der sie ein- und ausschaltet. Ein Leistungsmesser ist
  frei; mit ihm lernt FOXdev, wie viel sie braucht. Für den Betrieb mit dem Überschuss braucht es den Netzzähler (oben unter Netz).
- **Wallbox:** die OCPP-Integration mit der Box (die Box meldet sich per OCPP direkt bei Home Assistant) und ein Schalter-Helfer
  (`input_boolean`), an dem FOXhome zeigt, ob Laden frei ist.
- **Auto:** die Wallbox (FOXcar lädt nur über sie) und ein Sensor mit dem Ladestand des Autos in %, etwa aus der Home-Assistant-App
  im Auto. Für das Fahrtenbuch ein Tracker im Auto, der Ort, Zündung und km-Zähler als Attribute meldet (`latitude`, `longitude`,
  `ignition`, `odometer` in Metern), und ein Kalender, in den FOXhome die Fahrten einträgt.
- **Meldungen:** die Companion-App auf dem Handy; FOXhome braucht den Namen ihres notify-Dienstes.
- **Für die Karte, wahlweise:** eine Wetter-Entität, die Außentemperatur, die Person, deren Anwesenheit die Karte zeigt, und je ein
  Zahl-Helfer (`input_number`) für Arbeitspreis (€/kWh) und Grundpreis.

## 2. Einbau

Über den Marketplace (seit Home Assistant 2026.11 eingebaut): mit dem Link im [README](../README.md) oder unter Einstellungen >
Marketplace > „Add from link“ mit der Adresse des Repositorys. Home Assistant braucht dafür eine Verbindung zu GitHub; ein kostenloses
Konto genügt. FOXhome herunterladen und Home Assistant neu starten; Updates erscheinen danach unter Einstellungen > Updates.
Ohne Marketplace: „Code“ > „Download ZIP“, den Ordner `custom_components/foxhome` nach `/config/custom_components/` kopieren und neu
starten. Ein Update geht genauso: den Ordner ersetzen, neu starten.

## 3. FOXhome anlegen

Einstellungen > Geräte & Dienste > „Integration hinzufügen“ > FOXhome. Der erste Dialog hat keine Felder. FOXhome beginnt mit einem
leeren Haushalt und schaltet nur, was in den nächsten Schritten eingetragen wird.

## 4. Was es im Haus einmal gibt

Am Eintrag FOXhome: Menü ⋮ > „Neu konfigurieren“. Alle Felder sind frei:

- **Handys:** die notify-Dienste, etwa `mobile_app_<name>` (mit `notify.` davor geht auch). Das erste bekommt die Meldungen von
  Auto, Wallbox und PV-Rechnung; die Fertigmeldungen von FOXdev gehen an alle.
- **Pfad des Dashboards,** etwa `/foxhome-dashboard`: Die Meldungen verlinken seine Ansichten (FOXcar, FOXdev).
- **Netz:** Netzleistung (in W oder kW, + Bezug, − Einspeisung), die drei Phasen, Zählerstand Bezug und Einspeisung. Zählt der
  Zähler andersherum (nachts im Minus), schaltet man gleich darunter „Netzleistung umdrehen“ ein: FOXhome dreht dann das Vorzeichen
  der Netzleistung und ihrer Phasen um, für die Karten und für die Haus- und Speicherrechnung.
- **Wetter, Außentemperatur, Anwesenheit:** für die Karte.
- **Arbeitspreis und Grundpreis:** für den Verlauf.
- **Ladeziel der Speicher in %:** bis wohin die Haus- und Speicherrechnung das Laden rechnet; leer gilt 100 %.

Gibt es Speicher, braucht es die Netzleistung. Nach dem Speichern lädt FOXhome neu.

## 5. Die Teile

Am Eintrag FOXhome stehen die Knöpfe, mit denen man Teile hinzufügt. Ändern geht am Teil mit „Neu konfigurieren“, entfernen mit Home
Assistants eigenem Entfernen. Ein Gerät von FOXhome, zu dem kein Teil mehr gehört, lässt sich auf seiner Geräteseite löschen; solange es
zu einem Teil gehört, lehnt FOXhome das ab.

- **Speicher hinzufügen** (höchstens vier): Name und Ladestand sind Pflicht, der Rest ist frei. Bei Kapazität, Boden, Obergrenze und
  Nennleistung geht statt einer Entität auch eine Zahl; ohne Boden gelten 10 %, ohne Obergrenze 100 %. Der Ladestand kennzeichnet den
  Speicher und lässt sich später nicht ändern.
- **Wallbox hinzufügen** (höchstens eine): die Kennung der Ladestation in der OCPP-Integration (charge point id), ihre Schalter und
  Sensoren und der Schalter-Helfer der Ladefreigabe. Hat die Box eine eigene Schnittstelle im Netz, können Adresse und Anmeldung dazu;
  das Passwort steht nie im Formular. Daraus entsteht das Gerät „FOXcar Box“.
- **Auto hinzufügen** (höchstens eins, erst nach der Wallbox): Pflicht sind Name, Modell und der Ladestand aus der App im Auto. Jede
  andere Quelle ist frei; ohne sie fehlt nur, was aus ihr kommt: ohne Tracker kein Fahrtenbuch, ohne Kalender keine Fahrten im
  Kalender. Daraus entsteht das Gerät „FOXcar“.
- **Solarfläche hinzufügen** (je Fläche mit Modulen, beliebig viele): Name, Leistung in kWp, Neigung (0 flach, 90 senkrecht) und
  Ausrichtung in Grad (0 Süden, −90 Osten, 90 Westen, 180 Norden) sind Pflicht. Frei ist das Fenster, in dem Sonne auf die Fläche fällt
  (ab und bis, in Stunden Ortszeit), etwa wenn Bäume oder Nachbarhäuser sie morgens verschatten. Die Prognose rechnet mit allen Flächen
  zusammen, am Heimatort mit den Wetterdaten von Open-Meteo; ohne Fläche bleibt sie aus und ihre Sensoren sind nicht verfügbar. Nach
  einer Änderung beginnt das Lernen der Prognose von vorn.
- **Gerät hinzufügen** (je Haushaltsgerät): Name, Klasse (Waschmaschine, Trockner, Spülmaschine oder Wärmepumpe / Heizung), die
  Steckdose und ihr Leistungsmesser (bei Wärmepumpe oder Heizung frei). Die Klasse bestimmt, wann FOXdev das Gerät startet und woran es
  das Ende erkennt. Zieht die Maschine an eine andere
  Steckdose um, ändert man Steckdose und Leistungsmesser mit „Neu konfigurieren“; was FOXdev über das Gerät gelernt hat, bleibt beim
  Gerät. Daraus entsteht das Gerät „FOXdev <Name>“.

## 6. FOXdev einschalten

FOXdev beginnt im Handbetrieb: Der Hauptschalter am Gerät FOXdev ist aus, alle Steckdosen bleiben an, FOXdev regelt nichts und meldet
trotzdem. Mit dem Hauptschalter an gilt:

- Automatisch läuft eine Maschine nur nach einer Programmwahl (auf der Seite FOXdev der Karte). Danach startet FOXdev sie, wenn der
  Strom günstig ist, zu einem Termin („fertig um“), sofort oder mit der Sonne am nächsten Tag.
- Der Trockner läuft sofort.
- Ist eine Maschine fertig, schaltet FOXdev ihre Steckdose aus und meldet es an alle Handys: „<Name> ist fertig!“, mit Programm
  und Dauer, wenn eins gewählt war.

Wer FOXdev wieder ausschaltet, bekommt alle Steckdosen eingeschaltet zurück.

Eine Wärmepumpe oder Heizung plant FOXdev nicht nach Programmen. Sie hat am Gerät die Auswahl „Betrieb“ mit Aus, An und Überschuss,
auf der Seite FOXdev dieselben drei Knöpfe:

- **Aus** und **An** gelten sofort, auch im Handbetrieb. Wer sie am Schalter selbst ein- oder ausschaltet, wählt damit An oder Aus.
  Neu angelegt steht sie, wie ihr Schalter steht (läuft sie, auf An, sonst auf Aus): das Anlegen schaltet nichts.
- **Überschuss:** FOXdev schaltet sie ein, wenn 5 Minuten lang mehr ins Netz geht, als sie braucht. Der Speicher lädt so zuerst, denn
  ins Netz geht erst, was er nicht nimmt. Zieht sie 5 Minuten lang Strom aus dem Netz oder dem Speicher, schaltet FOXdev sie aus. Einmal
  an, läuft sie mindestens 30 Minuten; einmal aus, pausiert sie mindestens 15 Minuten. Im Handbetrieb bleibt sie, wie sie ist.
- Was sie braucht, lernt FOXdev aus ihrem Leistungsmesser (ohne ihn und bis dahin gelten 1,5 kW). Bedarf, die beiden Wartezeiten,
  Mindestlaufzeit und Mindestpause lassen sich am Gerät ändern.

## 7. Dashboard

Seit 0.22.0 legt FOXhome das Dashboard selbst an: Sobald FOXhome eingerichtet ist und Home Assistant läuft (nach einem Update nach dem
Neustart), steht „FOXhome“ in der Seitenleiste, unter dem Pfad des Dashboards aus „Neu konfigurieren“ (ohne ihn `foxhome-dashboard`),
mit den fünf Ansichten der Vorlage. Es gehört dann dem Haushalt wie jedes andere: ändern, umbenennen oder löschen unter Einstellungen >
Dashboards. FOXhome legt es nur einmal an, ein gelöschtes bleibt gelöscht. Trägt schon ein Dashboard FOXhome-Karten oder ist der Pfad
belegt, legt FOXhome keins an und ändert nichts; das Log nennt den Grund.

Von Hand geht es mit der Vorlage `dashboard/vorlage.yaml` (fünf Ansichten mit je einer FOXhome-Karte). Anlegen: Einstellungen >
Dashboards > „Dashboard hinzufügen“ > „Neues Dashboard von Grund auf“, Pfad `foxhome-dashboard` (bei einem anderen Pfad in der Vorlage
bei jeder Karte `dashboard` anpassen). Dann im Dashboard „Bearbeiten“ > Menü > „Raw-Konfigurationseditor“, den Inhalt durch die Vorlage
ersetzen und speichern. Zeilen mit `#` vor dem Schlüssel sind wahlweise: Raute weg, Wert eintragen. Eigene Logos und Bilder kommen nach
`/config/www/foxhome`, die Karte findet sie mit `logo_basis: /local/foxhome/`.

## 8. Externe Dienste

FOXhome fragt Open-Meteo nach der Solarprognose (Kennung „FOXhome-Prognose“, nur mit eingerichteten Flächen) und Nominatim von
OpenStreetMap nach Adressen für das Fahrtenbuch (Kennung „FOXhome-Fahrtenbuch“, nur mit Auto). Mit eingetragenem Zugang spricht es
mit der Wallbox im eigenen Netz. Andere Adressen im Netz ruft die Integration nicht auf.

## 9. Entfernen

Einstellungen > Geräte & Dienste > FOXhome > Menü ⋮ > „Löschen“. FOXhome entfernt dabei seine Ablage in `/config/.storage` (die Dateien
`foxhome*.db` und die Speicher `foxhome.*`), andere Dateien bleiben unberührt. Das Dashboard und die Helfer bleiben stehen.
