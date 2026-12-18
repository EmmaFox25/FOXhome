// FOXhome Karten 0.11.3 - das neue Dashboard, anzeigend; die Geraete von FOXdev bedient es ueber FOXplugs, im Haus Licht,
// Heizung, Schloesser, Rolllaeden, den Saugroboter und die Schalter mit dem Label "Hausschalter", in FOXcar Start, Pause,
// Ladeleistung, Ladeziel und Ladung beenden der Wallbox ueber FOXcore; im Haus zum Ansehen Kameras (seit 0.11.2 live), 3D-Drucker
// und die Ereignisse an den Tueren (Betreiber 25.10. bis 03.11.2026, Regelwerk V13, V14).
//
// Fuenf Karten: <foxhome-uebersicht-card> traegt die Uebersicht, eine Kopfleiste fuer alle und darunter die vier Bereiche als
// Spalten mit ihren Kernfakten (26.10.: Uhr, Wetter und Knopfreihe nur einmal; auf der Uebersicht nur die
// Kernfakten, Details auf der jeweiligen Seite). Vier Spalten nebeneinander, wo Platz ist, sonst
// zwei mal zwei, am Handy eine (26.10.).
// <foxhome-sun-card>, <foxhome-car-card>, <foxhome-dev-card> und <foxhome-haus-card> sind die
// Seiten mit allen Details und dieselben Karten als Spalten (`ansicht: spalte`, setzt die Uebersicht). Die Kopfleiste traegt
// oben Logo, Uhr mit Datum, Wetter, Muellkalender und zur Bahnzeit die S1, darunter die Leiste zum Umschalten zwischen
// Uebersicht, FOXsun, FOXcar, FOXdev und Haus (26.10.: oben Logo, Uhr, Datum, Wetter, Muellkalender und Bahn,
// dann die Seitenwahl und die Bereiche ohne Logo): Auf den Tablets sind Seitenleiste und Kopfzeile von
// HA ausgeblendet; darum schaltet die Karte selbst um (25.10.).
//
// Die Karten lesen die Quellen live aus hass.states, ueber den Katalog am Sensor des Lesesystems (sensor.foxhome_lesesystem,
// Attribut "katalog"): dieselbe Zuordnung, mit der FOXhome aufnimmt (Regel H12). Die Leseregeln sind dieselben wie in
// kern/lesen.py: "unknown", "unavailable" und Leeres werden "–", nie 0; Einheiten werden umgerechnet. Ausnahme: Muell und Bahn
// in der Kopfleiste und das Haus liest die Karte direkt, das Haus aus HAs Verzeichnissen (Stockwerke, Bereiche, Geraete,
// Entitaeten); FOXhome zeichnet sie nicht auf (26.10.: die Karte liest sie direkt; der Katalog braeuchte einen Neustart, und im
// Ruhefenster gibt es keinen). Ebenso seit 0.18.37 die Leistung je String im Energiefluss: die Sensoren nennt die Konfiguration
// (strings), nicht der Katalog (stringsWerte). Seit 0.18.69 folgt die Karte drei weiteren Angaben am Sensor des Lesesystems, fuer die
// Uebernahme von Baustein 6 (Vorbereitung 03.12.2026): dem Vorgaenger je Katalogeintrag in Statistik und Verlauf, den vier Prognosetagen
// (prognose_tage) und den zwei lesenden Diensten (dienste); fehlen sie oder zeigen sie auf FOXcore, bleibt alles wie bisher (Abschnitt
// UEBERNAHME VON BAUSTEIN 6). Seit 0.18.72 folgt sie fuer Zug B einer vierten Angabe dort, der Bedienung der Box (bedienung), und nimmt
// den Status der Box wie das Lesesystem vom Vorgaenger, solange FOXhomes Box zu ist (Abschnitt UEBERNAHME VON 3b). Seit 0.18.73 folgt
// der Befehl der Seite FOXdev fuer Baustein 5 einer fuenften Angabe dort (dienste.geraete_befehl), und das Geraete-Popup nennt nach der
// Uebernahme FOXdev statt FOXplugs (Abschnitt UEBERNAHME VON BAUSTEIN 5). Seit 0.18.74 folgt ebenso die Programmpflege der Seite FOXdev
// der Angabe dienste.geraete_programm (Abschnitt PROGRAMMPFLEGE). Seit 0.18.75 (S5 des Plans zum Abschalten von FOXcore, 06.12.2026)
// nimmt sie einen Nachfolger im Katalog fuer auto_soc nicht als Wert der Wallbox (Abschnitt S5 DES PLANS ZUM ABSCHALTEN VON FOXCORE),
// und nach der Uebernahme von Baustein 1 fragen Ladestand-Kurve, Toepfe und Ladungen Verlauf und Statistik von FOXhomes Zaehlern mit
// den Vorlagen von HA als Vorgaenger (zeitreiheMit, reiheMit; deren Verlauf und Statistik enden mit Zug A am 06.12. um 03:00).
//
// Verlaeufe fuer Tag, Woche, Monat und Jahr kommen aus der Langzeitstatistik des Recorders (recorder/statistics_during_period,
// dieselbe Leseabfrage wie HAs Statistik-Karte). Leistungen zaehlen als Summe ihrer vollen Stunden; nichts wird hochgerechnet,
// auch nicht im Jahr (ein Tagesmittel mal 24 wuerde angebrochene Tage aufblaehen). Zaehler zaehlen als Aenderung je Stunde
// oder Tag; ein Ruecksprung wird ausgelassen und genannt. Die Wechsel der Wallbox heute kommen aus dem Verlauf
// (history/history_during_period), seit 0.8.18 auch die Reichweite zum letzten echten Ladestand. Seit 0.9.1 liest FOXdev die
// Einstellungen des Energie-Dashboards (energy/get_prefs) und die Statistik der Zaehler der Dosen seit Mitternacht. Alles ist Lesen.
//
// Knoepfe gibt es fuer die Anzeige, Seite und Zeitraum (25.10.: nur Anzeige), und seit 0.7.0 fuer die Geraete
// von FOXdev: ein Tipp auf ein Geraet im Bild oeffnet sein Popup mit den Befehlen von FOXplugs (26.10.; Regel V13 so
// geaendert). Gerufen wird dort nur foxcore.foxplugs_befehl, seit 0.18.73 nach der Uebernahme von FOXplugs foxhome.foxplugs_befehl
// (Abschnitte GERAETE-POPUP und UEBERNAHME VON BAUSTEIN 5). Seit 0.8.0 oeffnen auch die Felder im
// Haus-Bild ein Popup (26.10.): Lichter einzeln aus, die
// Heizung wie in der Zentrale, Schloesser verriegeln, offene Fenster und Tueren anzeigen (Abschnitt HAUS-POPUP). Seit 0.8.5
// schaltet das Haus die Schalter mit dem Label Hausschalter (den Fernseher), seit 0.8.6 direkt am Feld. Seit 0.8.7 stellt
// FOXcar ueber FOXcore im Fenster die Ladeleistung, seit 0.8.8 startet und pausiert es dort das Laden, seit 0.8.9 beendet es die
// Ladung zum Abstecken, beides nur durch Halten; die Freigabe zeigt es seit 0.8.13 nicht mehr; seit 0.8.17 stellt es im Fenster
// das Ladeziel, damals FOXevvcs Ziel-SOC; seit 0.18.78 (Stufe 2d) laufen Box und Ladestand nur noch ueber FOXhome (Abschnitte FELDER,
// DIE SCHALTEN und LADELEISTUNG). Seit 0.9.0 ist die Seite Haus gebaut wie die
// Wand der Zentrale: die Gruppen im Hausbild, darunter die Raeume als Knoepfe, Licht an und aus (01.11.).
// Seit 0.9.1 auch FOXdev: die Geraete als Kacheln
// im Bild, darunter Plan und Verbrauch heute (02.11.: wie die Zentrale, dazu FOXplugs ein/aus);
// den Hauptschalter von FOXplugs (switch.turn_on, switch.turn_off nur durch Halten) gab es dort bis 0.18.5
// (05.11.). Seit 0.18.38 steht ein Rechner (Konfiguration rechner) in seinem
// Raum: Einschalten und Hard-Reset (nur nach einer Rueckfrage) ueber seine Skripte, Auto-Aus ueber seinen Helfer, kein Ausschalten
// (Abschnitt HAUS-POPUP). Seit 0.18.74 pflegt die Seite FOXdev die Programme der Geraete (05.12.):
// der Knopf "Programme pflegen" in der Kachel Plan oeffnet die Pflege, gerufen wird dort nur foxhome.foxplugs_programm (vor der
// Uebernahme von FOXplugs foxcore.foxplugs_programm, bis 0.18.77 als Rueckfall; Abschnitt PROGRAMMPFLEGE). Sonst ruft keine Karte einen Dienst.
// Zu den Modulseiten fuehrt nur die Leiste, die Spaltentitel sind kein Knopf
// (26.10.). Teile ohne Datenquelle (beim Auto Klima, Tueren, Reifen,
// Navigation, V2H; Kosten) fehlen mit Absicht (B03); die Reichweite kommt seit 0.8.11 aus der App im Auto (seit 0.8.18 auch aus ihrem Verlauf, seit 0.11.1 ohne beides aus Tibber), der Ladestand seit 0.8.17 aus der Schaetzung des Wallbox-Chats. Logos und Bilder sind eigene (26.10.): im Kopf die Querlogos mit dem Text neben
// der Bildmarke, gross wie im Entwurf, in den Bildkacheln seine Hintergrundbilder.

// Seit 0.19.0 (Stufe 6d) dieselbe Version wie die Integration (manifest.json, const.VERSION; tests/test_karte_auslieferung.py KA09).
export const VERSION = "0.22.2";
const STATUS_ENTITY = "sensor.foxhome_lesesystem";
const FEHLT = new Set(["", "unknown", "unavailable", "none", "None"]);
const UMRECHNUNG = { W: { W: 1, kW: 1000 }, kWh: { kWh: 1, Wh: 0.001 }, "%": { "%": 1 }, A: { A: 1 }, V: { V: 1 }, "°C": { "°C": 1 } };
const ZEHN_MINUTEN_MS = 10 * 60 * 1000;
// Die Woerter von FOXplugs (ha_foxplugs.py, ZUSTAND_WORTE), damit die neue Karte dasselbe sagt wie die alte.
export const ZUSTAND_WORTE = {
  aus: "AUS", an: "AN", geladen: "GELADEN", wartet: "WARTET", geplant: "GEPLANT", startet: "STARTET", laeuft: "LÄUFT",
  fertig: "FERTIG", fehler: "FEHLER", lernt: "LERNT", inaktiv: "INAKTIV", offline: "OFFLINE",
  // Seit 0.20.5 nur in der Karte (mitUmladen): der Trockner, der in der Umladefrist auf die Waesche wartet, statt "startet".
  umladen: "UMLADEN",
};
export const WALLBOX_WORTE = {
  Available: "Frei", Preparing: "Angesteckt", Charging: "Lädt", SuspendedEV: "Auto pausiert", SuspendedEVSE: "Box pausiert",
  Finishing: "Ladung beendet", Reserved: "Reserviert", Unavailable: "Nicht verfügbar", Faulted: "Störung",
};
const WALLBOX_LANG = {
  Available: "Kein Auto angesteckt", Preparing: "Angesteckt, ohne Freigabe", Charging: "Lädt", SuspendedEV: "Auto pausiert",
  SuspendedEVSE: "Box pausiert", Finishing: "Ladung beendet", Reserved: "Reserviert", Unavailable: "Nicht verfügbar", Faulted: "Störung",
};
// Die Zustandswoerter der Box (die Groesse foxwallbox_status des Katalogs, seit Stufe 2d, Schritt 9 FOXhomes sensor.foxcar_box), ohne
// Umlaute geschrieben, wie sie die Schnittstelle des Wallbox-Chats vom 29.10.2026 mit Start und Pause festlegte. "Unbekannt" und
// Woerter von vorher, die hier fehlen (etwa "Wartet auf Freigabe"), zeigt die Karte mit dem Wort von OCPP. Bis Stufe 3f nannte dieser
// Kommentar FOXcores sensor.foxwallbox_status als Quelle.
export const FOX_WORTE = {
  Frei: "Frei", Angesteckt: "Angesteckt", Bereit: "Bereit", Startet: "Startet", Laedt: "Lädt", Pausiert: "Pausiert",
  "Fahrzeug pausiert": "Auto pausiert", Beendet: "Beendet", "Not-Aus": "Not-Aus", Stoerung: "Störung", "Nicht verfuegbar": "Nicht verfügbar",
};
const FOX_LANG = {
  Frei: "Kein Auto angesteckt", Angesteckt: "Angesteckt", Bereit: "Bereit, wartet auf Start", Startet: "Startet", Laedt: "Lädt",
  Pausiert: "Pausiert", "Fahrzeug pausiert": "Auto pausiert", Beendet: "Ladung beendet", "Not-Aus": "Not-Aus", Stoerung: "Störung",
  "Nicht verfuegbar": "Nicht verfügbar",
};
// Was der Strom an der Box gerade tut (seit 0.18.45; Wallbox-Chat 23.11., Regel: bei geringer Last an der Box nicht
// "laedt" anzeigen): der Helfer des Wallbox-Chats
// mit laedt, heizt, nebenverbrauch, startet oder aus. Ob das Auto laedt, meldet es selbst ueber Tibber; heizt ist der Rest ab 1 kW, nebenverbrauch darunter, startet ein
// neuer Strom, bis Tibber neu meldet (hoechstens 2 min). vom_auto sagt, ob Tibbers Meldung frisch ist (unter 5 min); sonst schaetzt HA
// nach Leistung und Vorklima-Fenster. Die Kennungen kann die Kartenkonfiguration ersetzen (ladeart: {...}).
// Seit 0.18.84 (Stufe 5c3 der Gliederung, 12.12.2026) FOXhomes Sensor (seit Zug A am 06.12. rechnet FOXhome die Ladeart), ueber die
// Teileliste; ob das Auto frisch meldete, ist sein Attribut vom_auto. Bis 0.18.83 las die Karte beides unter den Kennungen der Helfer.
export const AUTO_LADEART = { art: "sensor.foxcar_ladeart" };
// Seit 0.18.46 sagt FOXcar zu heizt "Klimatisiert" (24.11.: im Sommer kuehlt es eher); das Wort des Helfers bleibt heizt.
export const LADEART_WORTE = { laedt: "Lädt", heizt: "Klimatisiert", nebenverbrauch: "Nebenverbrauch", startet: "Startet …" };
const LADEART_KLEIN = { laedt: "lädt", heizt: "klimatisiert", nebenverbrauch: "Nebenverbrauch", startet: "startet …" };
const istLadeart = (x) => typeof x === "string" && Object.prototype.hasOwnProperty.call(LADEART_WORTE, x);
// Ladeart und Meldung des Autos in die Werte (w.ladeart, w.ladeart_vom_auto), direkt aus hass.states; ohne den Sensor oder ohne eines
// seiner Woerter null, ohne Wahrheitswert in vom_auto null.
export function mitLadeart(w, hass, config) {
  const ids = { ...teileIds(hass, AUTO_LADEART), ...((config && config.ladeart) || {}) };
  const a = (ids.art && hass && hass.states ? hass.states[ids.art] : null) || null, v = a && a.attributes ? a.attributes.vom_auto : undefined;
  w.ladeart = a && (istLadeart(a.state) || a.state === "aus") ? a.state : null;
  w.ladeart_vom_auto = typeof v === "boolean" ? v : null;
  return w;
}
// Die Ladeart, wo FOXcore "Laedt" meldet (ohne eines seiner Woerter: wo OCPP "Charging" meldet), sonst null: bei aus, ohne den Helfer
// und in jedem anderen Zustand der Box bleibt alles wie bisher.
export const ladeart = (w) => {
  const strom = FOX_WORTE[w.foxwallbox_status] ? w.foxwallbox_status === "Laedt" : w.wallbox_status === "Charging";
  return strom && istLadeart(w.ladeart) ? w.ladeart : null;
};
// Was die Wallbox gerade tut, in einem Wort: FOXcores Zustand, wo es eines seiner Woerter ist, sonst das Wort von OCPP; fliesst Strom,
// seit 0.18.45 die Ladeart.
export const wallboxWort = (w) => (ladeart(w) ? LADEART_WORTE[ladeart(w)] : FOX_WORTE[w.foxwallbox_status] || WALLBOX_WORTE[w.wallbox_status] || w.wallbox_status || null);
const ANGESTECKT = new Set(["Preparing", "Charging", "SuspendedEV", "SuspendedEVSE", "Finishing"]);
// Ob kein Auto angesteckt ist (seit 0.18.16, 09.11.: der Knopf Beenden bleibt als Notloesung und
// erscheint nur, wenn ein Auto steckt): FOXcores Wort "Frei", ohne eines seiner Woerter OCPPs
// "Available", wie die Kopfzeile "Kein Auto angesteckt". Unbekannt (kein Wort, nicht erreichbar) heisst nicht "kein Auto".
export const keinAuto = (w) => (FOX_WORTE[w.foxwallbox_status] ? w.foxwallbox_status === "Frei" : w.wallbox_status === "Available");
// Ob sicher ein Auto an der Box steckt (seit 0.18.64, fuer das Ladeziel im grossen Wert): FOXcores Wort sagt es (Angesteckt, Bereit,
// Startet, Laedt, Pausiert, Fahrzeug pausiert, Beendet), ohne eines seiner Woerter OCPP (ANGESTECKT). Anders als bei keinAuto heisst
// unbekannt hier nein: Frei, Not-Aus, Stoerung, nicht verfuegbar, kein Wort.
const FOX_STECKT = new Set(["Angesteckt", "Bereit", "Startet", "Laedt", "Pausiert", "Fahrzeug pausiert", "Beendet"]);
export const autoSteckt = (w) => (FOX_WORTE[w.foxwallbox_status] ? FOX_STECKT.has(w.foxwallbox_status) : ANGESTECKT.has(w.wallbox_status));
// Die Gruende fuer ein Ladeende nach OCPP 1.6 (StopTransaction.reason), auf Deutsch (Regel B08: Texte deutsch).
export const STOPP_WORTE = {
  EVDisconnected: "Auto abgesteckt", Local: "an der Box beendet", Remote: "per Fernbefehl beendet", EmergencyStop: "Not-Aus",
  PowerLoss: "Stromausfall", Reboot: "Box neu gestartet", HardReset: "Box neu gestartet", SoftReset: "Box neu gestartet",
  UnlockCommand: "entriegelt", DeAuthorized: "nicht freigegeben", EnergyLimitReached: "Energiegrenze erreicht", Other: "anderer Grund",
};
// Die Wetterlagen von HA (weather.*), mit Symbol und deutschem Wort.
export const WETTER = {
  "clear-night": ["mond", "Klar"], cloudy: ["wolke", "Bewölkt"], exceptional: ["gewitter", "Unwetter"], fog: ["nebel", "Nebel"],
  hail: ["regen", "Hagel"], lightning: ["gewitter", "Gewitter"], "lightning-rainy": ["gewitter", "Gewitter"],
  partlycloudy: ["teils", "Teils bewölkt"], pouring: ["regen", "Starkregen"], rainy: ["regen", "Regen"], snowy: ["schnee", "Schnee"],
  "snowy-rainy": ["schnee", "Schneeregen"], sunny: ["sonne", "Sonnig"], windy: ["wind", "Windig"], "windy-variant": ["wind", "Windig"],
};
// person.* meldet "home", "not_home" oder den Namen einer Zone (auf der Anlage auch "Zuhause" als eigene Zone).
const ORT = { home: "Zuhause", not_home: "unterwegs" };
const PROFIL_SYMBOL = { washer: "waschmaschine", dryer: "trockner", dishwasher: "spuelmaschine" };
const WOCHENTAG = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
const WOCHE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
const MONATE = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"];
// Die PV-Rechnung der Anlage (seit 0.18.22): wie der Monat mit der geplanten PV-Anlage gelaufen waere, je Viertelstunde, jede Nacht fuer
// den laufenden Monat und am 1. fuer den Vormonat (MQTT, bleibt ueber Neustarts). PV_PLAN: Attribut monate (die letzten 10, der neueste
// zuerst), je Monat realistisch und bestfall; PV_SPEICHER: der virtuelle Speicher je Tag (min, max, Stand am Ende) des neuesten Monats.
// Seit 0.18.84 (Stufe 5c3) FOXsuns eigene Sensoren (seit Zug A rechnet FOXhome die PV-Rechnung, Baustein 4b), ueber die Teileliste; bis
// 0.18.83 las die Karte sie unter den Kennungen der drei MQTT-Sensoren von davor (Abschnitt UEBERNAHME). Die Konfiguration geht vor.
export const PV_PLAN = "sensor.foxsun_pv_rechnung";
export const PV_SPEICHER = "sensor.foxsun_pv_rechnung_speicher";
export const PV_AUSBLICK = "sensor.foxsun_pv_ausblick";
const MONATE_LANG = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"];
export const ZEITRAEUME = ["tag", "woche", "monat", "jahr"];
const ZEITRAUM_WORT = { tag: "Tag", woche: "Woche", monat: "Monat", jahr: "Jahr" };
// Die Seiten der Leiste: Kennung, Wort, Symbol, Pfad der Ansicht im Dashboard (dashboard/foxhome-dashboard.json).
// Seit 0.17.0 dazu FOXmusic (05.11.: sechs Knoepfe oben), seit 0.18.0 FOXcook.
export const SEITEN = [["uebersicht", "Übersicht", "raster", "uebersicht"], ["sun", "FOXsun", "sonne", "foxsun"], ["car", "FOXcar", "auto", "foxcar"],
  ["dev", "FOXdev", "steckdose", "foxdev"], ["haus", "Haus", "haus", "haus"], ["musik", "FOXmusic", "musik", "foxmusic"],
  ["cook", "FOXcook", "kochen", "foxcook"]];
// Ersatzfarben, falls eine Dachflaeche der Prognose keine eigene Farbe traegt.
const FLAECHENFARBEN = ["#73ff00", "#f1f500", "#8400db", "#a30000"];

// --- Lesen (gleiche Regeln wie kern/lesen.py) ---------------------------------------------------------------------------
export function rohZahl(x) {
  if (x === null || x === undefined || typeof x === "boolean") return null;
  const s = String(x).trim();
  if (FEHLT.has(s)) return null;
  const v = Number(s);
  return Number.isFinite(v) ? v : null;
}

export function zahl(zustand, attribute, g) {
  const v = rohZahl(zustand);
  if (v === null) return null;
  if (!g.einheit) return vorzeichen(v, g);
  const einheit = (attribute && attribute.unit_of_measurement) || g.einheit_ohne_angabe || null;
  const faktor = einheit ? (UMRECHNUNG[g.einheit] || {})[einheit] : undefined;
  return faktor === undefined ? null : vorzeichen(v * faktor, g);
}

// Seit 0.22.1 wie kern/lesen._vorzeichen: zaehlt die Quelle andersherum (im Katalog umgedreht, der Netzzaehler mit dem Schalter der
// Einrichtung), dreht die Karte das Vorzeichen um; eine Null bleibt 0.
function vorzeichen(v, g) {
  return g && g.umgedreht === true && v !== 0 ? -v : v;
}

export function text(x) {
  if (typeof x === "boolean") return x ? "an" : "aus";
  if (x === null || x === undefined) return null;
  return FEHLT.has(String(x).trim()) ? null : String(x);
}

function pfad(eintrag, p) {
  let wert = eintrag;
  for (const teil of p.split(".")) {
    if (wert === null || typeof wert !== "object") return null;
    wert = wert[teil];
  }
  return wert === undefined ? null : wert;
}

export function messwerte(hass, katalog) {
  const werte = {};
  for (const g of katalog) {
    // Von 0.18.72 bis 0.18.77 galt fuer den Status der Box bei geschlossener Box FOXhomes der Vorgaenger (FOXcore stellte dann, NAMEN_3B);
    // seit 0.18.78 (Stufe 2d der Gliederung) zaehlt nur die Entitaet aus dem Katalog.
    const st = hass.states[g.entity_id];
    const zustand = st ? st.state : null;
    const attribute = st ? st.attributes || {} : {};
    if (g.art === "zahl") werte[g.name] = zahl(zustand, attribute, g);
    else if (g.art === "text") werte[g.name] = text(zustand);
    else if (g.art === "geraete") {
      werte[`${g.name}.status`] = text(zustand);
      const liste = attribute[g.attribut];
      if (!Array.isArray(liste)) continue;
      for (const eintrag of liste) {
        if (!eintrag || typeof eintrag !== "object") continue;
        const kennung = eintrag[g.schluessel];
        if (!kennung) continue;
        for (const [kurz, p, art] of g.felder) {
          const roh = pfad(eintrag, p);
          werte[`${g.name}.${kennung}.${kurz}`] = art === "zahl" ? rohZahl(roh) : text(roh);
        }
      }
    }
  }
  return werte;
}

export function geraete(werte, wurzel = "geraete") {
  const liste = [];
  const gesehen = new Set();
  for (const name of Object.keys(werte)) {
    if (!name.startsWith(wurzel + ".") || name === `${wurzel}.status`) continue;
    const rest = name.slice(wurzel.length + 1);
    const kennung = rest.slice(0, rest.lastIndexOf("."));
    if (gesehen.has(kennung)) continue;
    gesehen.add(kennung);
    const feld = (f) => werte[`${wurzel}.${kennung}.${f}`];
    liste.push({
      kennung, name: feld("name"), profil: feld("profil"), zustand: feld("zustand"), programm: feld("programm"),
      leistung_w: feld("leistung_w"), dose: feld("dose"), restzeit_min: feld("restzeit_min"), fortschritt: feld("fortschritt"),
    });
  }
  return liste;
}

// Die Geraeteliste der Quelle, wie sie ist, fuer die Modulseite (Lernwerte, Programme). Entitaet, Attribut und Schluessel
// kommen aus dem Katalog; was FOXhome davon aufnimmt, sagen nur dessen Felder.
export function rohGeraete(hass, katalog) {
  const g = katalog.find((x) => x.art === "geraete");
  const st = g && hass.states[g.entity_id];
  const liste = st && st.attributes && st.attributes[g.attribut];
  const aus = {};
  if (!Array.isArray(liste)) return aus;
  for (const e of liste) if (e && typeof e === "object" && e[g.schluessel]) aus[e[g.schluessel]] = e;
  return aus;
}

// Der Ablauf Waschen -> Umladen -> Trocknen (seit 0.20.5, Betreiber 17.12.2026: wer zu Hause waescht, soll sehen, ob und wann die
// Waesche in den Trockner gehoert). Je Waschmaschine mit einem Wunsch der Kette (lage.trocknen, die Kette seit 28.09.) ein Eintrag, alles
// aus der Lage von FOXdev: gewuenscht (sie waescht noch oder ist geplant), nass (fertig, der Trockner laeuft noch), umladen (der Trockner
// hat Strom fuer diese Ladung) und verfallen (die Umladefrist ist um, der Trockner wieder aus). Laeuft der Trockner mit der Ladung an,
// ist der Wunsch verbraucht und der Eintrag weg; ab da zeigt der Trockner seinen Lauf selbst. Gerechnet wird nur das Waschende eines
// geplanten Laufs (Start plus Dauer), sonst gilt ende_erwartet.
// Seit 0.21.1 (Betreiber 17.12.2026: das Programm fuer den Trockner auch sehen, wenn die Waschmaschine fertig ist) dazu je Trockner, der
// trocknet, ein Eintrag mit dem Status "trocknet", vor denen der Waschmaschinen: mit dem Anlaufen ist der Wunsch verbraucht, und die
// Ladung steht so weiter in der Kachel, mit dem Programm des Trockners (lage.programm_name), bis er fertig ist. Welche Waschmaschine sie
// hatte, sagt FOXdev dann nicht mehr (kette_ladung ist mit dem Verbrauch leer, kern/geraete.py); der Eintrag nennt nur den Trockner.
// Ein Trockner mit Umladefrist (startet mit umladen_bis, in der Karte "umladen", mitUmladen) trocknet nicht; heisst die Ladung fuer ihn
// noch "umladen" (der Takt dazwischen), steht er nur bei ihr.
export const KETTE_STUFEN = ["gewuenscht", "nass", "umladen", "verfallen"];
export function waescheAblauf(liste, roh) {
  const alle = (Array.isArray(liste) ? liste : []).filter((g) => g && typeof g === "object");
  const r = roh && typeof roh === "object" ? roh : {};
  const lageVon = (k) => {
    const e = k ? r[k] : null;
    return e && typeof e === "object" && e.lage && typeof e.lage === "object" ? e.lage : {};
  };
  const nameVon = (k) => {
    const g = alle.find((x) => x.kennung === k);
    return text(g && g.name) || text(k) || "";
  };
  const aus = [];
  for (const g of alle) {
    if (g.profil !== "washer") continue;
    const lage = lageVon(g.kennung);
    const t = lage.trocknen && typeof lage.trocknen === "object" ? lage.trocknen : null;
    const status = t ? String(t.status || "") : "";
    if (!KETTE_STUFEN.includes(status)) continue;
    const tk = text(t.trockner_key);
    const start = ms(lage.start_geplant), dauer = rohZahl(lage.dauer_min);
    const ende = ms(lage.ende_erwartet) !== null ? ms(lage.ende_erwartet) : start !== null && dauer !== null ? start + dauer * 60000 : null;
    aus.push({
      wm: g.kennung, wmName: nameVon(g.kennung), trockner: tk, trocknerName: text(t.trockner_name) || (tk ? nameVon(tk) : ""),
      programm: text(t.programm_name) || text(t.programm_id) || "", status, schritt: status === "gewuenscht" ? "waschen" : "umladen",
      waschen: { zustand: text(g.zustand) || "", laeuft: g.zustand === "laeuft" || g.zustand === "startet", start, ende,
        rest: rohZahl(g.restzeit_min) !== null ? rohZahl(g.restzeit_min) : rohZahl(lage.restzeit_min) },
      umladen: { bis: ms(t.strom_bis), nassSeit: ms(t.nass_seit), platz: rohZahl(t.platz),
        trocknerFrei: status === "nass" && tk ? ms(lageVon(tk).ende_erwartet) : null },
      trocknen: null,
    });
  }
  const trocknen = [];
  for (const g of alle) {
    if (g.profil !== "dryer") continue;
    const lage = lageVon(g.kennung);
    const laeuft = g.zustand === "laeuft" || (g.zustand === "startet" && ms(lage.umladen_bis) === null);
    if (!laeuft || aus.some((a) => a.trockner === g.kennung && a.status === "umladen")) continue;
    trocknen.push({
      wm: "", wmName: "", trockner: g.kennung, trocknerName: nameVon(g.kennung), programm: text(lage.programm_name) || text(g.programm) || "",
      status: "trocknet", schritt: "trocknen", waschen: { zustand: "", laeuft: false, start: null, ende: null, rest: null },
      umladen: { bis: null, nassSeit: null, platz: null, trocknerFrei: null },
      trocknen: { zustand: text(g.zustand) || "", rest: rohZahl(g.restzeit_min) !== null ? rohZahl(g.restzeit_min) : rohZahl(lage.restzeit_min),
        ende: ms(lage.ende_erwartet) },
    });
  }
  return trocknen.concat(aus);
}

// Gibt es Waschmaschine und Trockner (seit 0.21.1)? Dann steht die Kachel Waesche immer da, ohne Ablauf mit "nichts zu trocknen";
// sonst nur mit einem Ablauf. An den Profilen, wie waescheAblauf.
export function waescheDa(liste) {
  const alle = (Array.isArray(liste) ? liste : []).filter((g) => g && typeof g === "object");
  return alle.some((g) => g.profil === "washer") && alle.some((g) => g.profil === "dryer");
}

// Die drei Schritte eines Ablaufs (waescheAblauf) als Woerter fuer die Kachel Waesche: je Schritt Titel, Zeile und Lage (erledigt,
// jetzt, achtung, verpasst, offen). jetzt ist das Datum, gegen das startText "heute" und "morgen" waehlt. Knapp, jede Zeit einmal: das
// Waschende steht beim Umladen, der Trockner im Titel des Ablaufs. Das Programm steht seit 0.21.1 in einer eigenen Zeile unter den
// Schritten (es ist am Trockner einzustellen; im blassen Schritt Trocknen war es leicht zu uebersehen), der Schritt sagt nur "danach",
// nach verpasster Frist "nicht gestartet"; trocknet der Trockner (Status trocknet), sind Waschen und Umladen erledigt, und beim
// Trocknen steht die Restzeit.
export function ablaufTexte(a, zone, jetzt) {
  const w = (a && a.waschen) || {}, u = (a && a.umladen) || {};
  const da = (x) => x !== null && x !== undefined;
  const uhr = (x) => startText(zone, x, jetzt);
  const status = a ? a.status : "";
  if (status === "trocknet") {
    const tr = (a && a.trocknen) || {};
    return [{ titel: "Waschen", zeile: "fertig", lage: "erledigt" }, { titel: "Umladen", zeile: "erledigt", lage: "erledigt" },
      { titel: "Trocknen", zeile: da(tr.rest) ? `noch ${dauerText(tr.rest)}` : tr.zustand === "startet" ? "startet" : "läuft", lage: "jetzt" }];
  }
  let waschen;
  if (status !== "gewuenscht") waschen = da(u.nassSeit) ? `fertig ${uhr(u.nassSeit)}` : "fertig";
  else if (w.laeuft) waschen = da(w.rest) ? `noch ${dauerText(w.rest)}` : w.zustand === "startet" ? "startet" : "läuft";
  else if (da(w.start)) waschen = `Start ${uhr(w.start)}`;
  else waschen = (ZUSTAND_WORTE[w.zustand] || w.zustand || "wartet").toLowerCase();
  const umladen = status === "gewuenscht" ? (da(w.ende) ? `ca. ${uhr(w.ende)}` : "nach dem Waschen")
    : status === "umladen" ? (da(u.bis) ? `jetzt, bis ${uhr(u.bis)}` : "jetzt")
    : status === "nass" ? [da(u.trocknerFrei) ? `Trockner frei ca. ${uhr(u.trocknerFrei)}` : "wartet auf den Trockner", u.platz > 1 ? `Platz ${u.platz}` : ""].filter(Boolean).join(" · ")
    : "verpasst, Trockner wieder aus";
  const trocknen = status === "verfallen" ? "nicht gestartet" : "danach";
  const lagen = status === "gewuenscht" ? ["jetzt", "offen", "offen"] : status === "umladen" ? ["erledigt", "achtung", "offen"]
    : status === "nass" ? ["erledigt", "jetzt", "offen"] : ["erledigt", "verpasst", "offen"];
  return [{ titel: "Waschen", zeile: waschen, lage: lagen[0] }, { titel: "Umladen", zeile: umladen, lage: lagen[1] },
    { titel: "Trocknen", zeile: trocknen, lage: lagen[2] }];
}

// Ein Trockner, der in der Umladefrist auf die Waesche wartet (Dose an, kein Laufbeginn: Stufe startet, dazu lage.umladen_bis), heisst in
// der Karte seit 0.20.5 "umladen" statt "startet": er laeuft nicht, er wartet auf einen Menschen. Bis dahin zeigten Bild und Kachel
// "startet" mit Leistung, die Seite eine Laufkarte. Rein; sonst bleibt die Liste, wie sie ist.
export function mitUmladen(liste, roh) {
  const r = roh && typeof roh === "object" ? roh : {};
  return (Array.isArray(liste) ? liste : []).map((g) => {
    const e = g && typeof g === "object" ? r[g.kennung] : null;
    const lage = e && typeof e === "object" && e.lage && typeof e.lage === "object" ? e.lage : {};
    return g && g.zustand === "startet" && ms(lage.umladen_bis) !== null ? { ...g, zustand: "umladen" } : g;
  });
}

// Die Ueberschussgeraete von FOXdev (seit 0.21.0; Betreiber 17.12.2026: eine Waermepumpe oder Heizung an einer Dose, von Hand an oder aus,
// oder an, sobald genug eingespeist wird). Der Status von FOXdev nennt sie im Attribut ueberschuss (Schluessel, Name, Auswahl, Dose); was
// gilt, steht an der Auswahl (select, ueberschuss_eigen.py): ihr Zustand ist die Wahl, die Attribute sagen ist_an, grund, text, bis,
// bedarf_w und an_seit. Eine Auswahl, die HA nicht kennt, faellt weg; eine ohne gueltige Wahl (nicht verfuegbar) bleibt, ohne Wahl.
export const UEBERSCHUSS_WAHLEN = [["aus", "Aus"], ["an", "An"], ["ueberschuss", "Überschuss"]];
export function ueberschussGeraete(hass, katalog) {
  const states = hass && hass.states && typeof hass.states === "object" ? hass.states : {};
  const g = Array.isArray(katalog) ? katalog.find((x) => x && x.art === "geraete") : null;
  const st = g ? states[g.entity_id] : null;
  const liste = st && st.attributes && Array.isArray(st.attributes.ueberschuss) ? st.attributes.ueberschuss : [];
  const aus = [];
  for (const e of liste) {
    const id = e && typeof e === "object" ? text(e.auswahl) : null;
    const sel = id && id.startsWith("select.") ? states[id] : null;
    if (!sel || aus.some((x) => x.auswahl === id)) continue;
    const a = sel.attributes && typeof sel.attributes === "object" ? sel.attributes : {};
    const optionen = Array.isArray(a.options) ? a.options.map(String) : UEBERSCHUSS_WAHLEN.map(([w]) => w);
    const wahl = UEBERSCHUSS_WAHLEN.some(([w]) => w === sel.state) && optionen.includes(sel.state) ? sel.state : null;
    aus.push({ kennung: text(e.device_key) || id, name: text(e.name) || text(e.device_key) || id, auswahl: id, wahl, optionen,
      istAn: a.ist_an === true ? true : a.ist_an === false ? false : null, grund: text(a.grund) || "", satz: text(a.text) || "",
      bis: ms(a.bis), anSeit: ms(a.an_seit), bedarf: rohZahl(a.bedarf_w) });
  }
  return aus;
}

// Die Zeile unter dem Namen: ob es laeuft (seit wann, in der Ortszeit der Anlage) und warum. Die Wahl An oder Aus braucht keinen Grund (der
// gedrueckte Knopf sagt sie); Mindestlauf und Pause mit ihrem Ende, das Warten mit dem Bedarf, sonst der Text von FOXdev. Ein neues Geraet
// hat bis zum ersten Blick auf seinen Schalter keine Wahl; ist der nicht erreichbar, sagt die Zeile das.
export function ueberschussZeile(g, zone) {
  if (g && g.grund === "nicht_erreichbar") return "Schalter nicht erreichbar";
  if (!g || !g.wahl) return "nicht verfügbar";
  if (g.istAn === null) return "Schalter nicht erreichbar";
  const uhr = (x) => zeitText(zone, x, false);
  const zustand = g.istAn ? (g.anSeit !== null ? `läuft seit ${uhr(g.anSeit)}` : "läuft") : "aus";
  const eigen = {
    wahl_an: "", wahl_aus: "",
    mindestlauf: g.bis !== null ? `Mindestlauf bis ${uhr(g.bis)}` : "Mindestlauf",
    pause: g.bis !== null ? `Pause bis ${uhr(g.bis)}` : "Pause",
    zu_wenig: g.bedarf !== null && g.bedarf > 0 ? `wartet auf ${leistung(g.bedarf)} Überschuss` : "wartet auf Überschuss",
  };
  const satz = Object.prototype.hasOwnProperty.call(eigen, g.grund) ? eigen[g.grund] : g.satz;
  return satz ? `${zustand} · ${satz}` : zustand;
}

// Eine Tagesprognose der Quelle mit Stunden und Dachflaechen (FOXcore: Attribute "hours" und "surfaces"). Nur Anzeige.
export function prognose(hass, katalog, name) {
  const g = katalog.find((x) => x.name === name);
  const st = g && hass.states[g.entity_id];
  return prognoseAus(st && st.attributes);
}
export function prognoseAus(attribute) {
  const a = attribute || {};
  const jeStundeAus = (liste) => {
    const werte = new Array(24).fill(null);
    for (const h of Array.isArray(liste) ? liste : []) {
      const s = rohZahl(h && h.hour);
      if (s !== null && s >= 0 && s < 24) werte[s] = rohZahl(h.energy_kwh);
    }
    return werte;
  };
  const flaechen = (Array.isArray(a.surfaces) ? a.surfaces : []).filter((f) => f && typeof f === "object").map((f, i) => ({
    name: text(f.name) || `Fläche ${i + 1}`,
    farbe: /^#[0-9a-fA-F]{3,8}$/.test(String(f.color || "")) ? f.color : FLAECHENFARBEN[i % FLAECHENFARBEN.length],
    werte: jeStundeAus(f.hours),
  }));
  return { stunden: jeStundeAus(a.hours), flaechen, spitze_w: rohZahl(a.peak_power_w) };
}

// --- Zeit (echte Zeitpunkte, Ortszeit ueber die Zone der Anlage; sommerzeitfest) ----------------------------------------
// Ein Formatierer je Zone, nicht je Aufruf: ein Jahr hat bis 8.760 Stunden je Reihe, und jeder neue Formatierer kostet.
const FORMATIERER = new Map();
function zeitteile(zone, t) {
  let format = FORMATIERER.get(zone || "");
  if (!format) {
    format = new Intl.DateTimeFormat("en-GB", {
      timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric", second: "numeric",
    });
    FORMATIERER.set(zone || "", format);
  }
  const teile = {};
  for (const p of format.formatToParts(t)) if (p.type !== "literal") teile[p.type] = Number(p.value);
  return teile;
}

const wochentag = (p) => new Date(Date.UTC(p.year, p.month - 1, p.day)).getUTCDay();

// Die Formatierer der Kopfleiste (seit 0.11.3): einmal je Zone und Art statt bei jedem Zeichnen; drei neue je Zeichnen kosteten
// im Pruefstand ein Sechstel der Zeit der Haus-Karte (Profil 03.11.).
const UHR_FORMATE = new Map();
function uhrFormat(zone, o) {
  const schluessel = `${zone || ""}|${JSON.stringify(o)}`;
  let f = UHR_FORMATE.get(schluessel);
  if (!f) {
    f = new Intl.DateTimeFormat("de-DE", { timeZone: zone, ...o });
    UHR_FORMATE.set(schluessel, f);
  }
  return f;
}

// Wie oft eine Karte nach Meldungen von HA hoechstens neu zeichnet (seit 0.11.3, 03.11., fuer das Wandtablet):
// zeichnen_takt_ms der Kartenkonfiguration, sonst ZEICHNEN_TAKT_MS; 0 = jede Meldung, wie bis 0.11.2; was keine
// Zahl ist, gilt als nicht gesetzt.
export const ZEICHNEN_TAKT_MS = 500;
export function zeichnenTaktMs(config) {
  const roh = config ? config.zeichnen_takt_ms : undefined;
  if (roh === undefined || roh === null || roh === "") return ZEICHNEN_TAKT_MS;
  const ms = Number(roh);
  if (!Number.isFinite(ms)) return ZEICHNEN_TAKT_MS;
  return ms > 0 ? Math.round(ms) : 0;
}

// Mitternacht eines Ortstages als echter Zeitpunkt; dreimal nachgestellt, damit auch der Tag der Zeitumstellung stimmt.
// Tag oder Monat duerfen ueberlaufen (Tag 0 = letzter Tag des Vormonats), wie bei Date.UTC.
export function lokaleMitternacht(zone, jahr, monat, tag) {
  const ziel = Date.UTC(jahr, monat - 1, tag);
  let t = ziel;
  for (let i = 0; i < 3; i++) {
    const q = zeitteile(zone, new Date(t));
    t += ziel - Date.UTC(q.year, q.month - 1, q.day, q.hour, q.minute, q.second);
  }
  return new Date(t);
}

export function mitternacht(zone, jetzt, tageZurueck = 0) {
  const p = zeitteile(zone, jetzt);
  return lokaleMitternacht(zone, p.year, p.month, p.day - tageZurueck);
}

const tagesschluessel = (zone, t) => {
  const p = zeitteile(zone, t);
  return `${p.year}-${p.month}-${p.day}`;
};

// Die Faecher eines Zeitraums: Anfang, Zahl, Beschriftung und welches Fach ein Zeitpunkt trifft, alles in Ortszeit.
// Tag = Stunden von heute, Woche = Montag bis Sonntag, Monat = Tage des Monats, Jahr = Monate des Jahres.
export function faecher(zone, jetzt, zeitraum) {
  const p = zeitteile(zone, jetzt);
  if (zeitraum === "woche") {
    const zurueck = (wochentag(p) + 6) % 7;
    const tage = Array.from({ length: 7 }, (_, i) => zeitteile(zone, lokaleMitternacht(zone, p.year, p.month, p.day - zurueck + i)));
    const schluessel = tage.map((q) => `${q.year}-${q.month}-${q.day}`);
    return {
      zeitraum, anfang: lokaleMitternacht(zone, p.year, p.month, p.day - zurueck), n: 7, jetzt: zurueck, marken: WOCHE,
      titel: tage.map((q, i) => `${WOCHE[i]} ${zwei(q.day)}.${zwei(q.month)}.`),
      fach: (t) => schluessel.indexOf(tagesschluessel(zone, new Date(t))), wort: "diese Woche",
    };
  }
  if (zeitraum === "monat") {
    const n = new Date(Date.UTC(p.year, p.month, 0)).getUTCDate();
    return {
      zeitraum, anfang: lokaleMitternacht(zone, p.year, p.month, 1), n, jetzt: p.day - 1,
      marken: Array.from({ length: n }, (_, i) => (i === 0 || (i + 1) % 5 === 0 ? String(i + 1) : "")),
      titel: Array.from({ length: n }, (_, i) => `${zwei(i + 1)}.${zwei(p.month)}.`),
      fach: (t) => {
        const q = zeitteile(zone, new Date(t));
        return q.year === p.year && q.month === p.month ? q.day - 1 : -1;
      },
      wort: `im ${MONATE_LANG[p.month - 1]}`,
    };
  }
  if (zeitraum === "jahr") {
    return {
      zeitraum, anfang: lokaleMitternacht(zone, p.year, 1, 1), n: 12, jetzt: p.month - 1, marken: MONATE,
      titel: MONATE_LANG.map((m) => `${m} ${p.year}`),
      fach: (t) => {
        const q = zeitteile(zone, new Date(t));
        return q.year === p.year ? q.month - 1 : -1;
      },
      wort: String(p.year),
    };
  }
  const heute = `${p.year}-${p.month}-${p.day}`;
  return {
    zeitraum: "tag", anfang: lokaleMitternacht(zone, p.year, p.month, p.day), n: 24, jetzt: p.hour,
    marken: Array.from({ length: 24 }, (_, h) => (h % 6 === 0 ? zwei(h) : "")), titel: Array.from({ length: 24 }, (_, h) => `${zwei(h)} Uhr`),
    fach: (t) => {
      const q = zeitteile(zone, new Date(t));
      return `${q.year}-${q.month}-${q.day}` === heute ? q.hour : -1;
    },
    wort: "heute",
  };
}

// --- RUECKBLICK (seit 0.15.0) ---------------------------------------------------------------------------------------------
// Seit 04.11. auch fruehere Zeitraeume (FOXcar-Seite an der Wand, etwa bei den Kosten).
// Ein Zeitraum (Tag, Woche, Monat, Jahr) versatz Schritte vor dem jetzigen (0 = der jetzige);
// zurueck geht es bis RUECKBLICK_AB (die Wallbox zaehlt seit Oktober 2026, das Fahrtenbuch seit dem 03.11.). Seit 0.15.1 zaehlt FOXcar
// auch erst ab RUECKBLICK_AB (04.11.):
// am 16.08. lud die Wallbox 0,5 kWh zum Test in ein fremdes Auto. Die Statistik in HA bleibt, wie sie ist
// (die Energie floss im Haus wirklich), FOXcar laesst nur die Zeilen davor weg (_zaehlerZeitraum).
// Seit 0.18.86 (Stufe 5e) ohne festen Tag (bis 0.18.85 RUECKBLICK_AB, der 01.10.2026 des Betreibers): rueckblick_ab in der Konfiguration,
// sonst der Tag der Einrichtung von FOXhome (_rueckblickAb).
const JETZT_WORT = { tag: "heute", woche: "diese Woche", monat: "dieser Monat", jahr: "dieses Jahr" };
// Seit 0.18.35 blaettert FOXsun (15.11.: Tag, Woche, Monat und Jahr vor und zurueck, dazu ein Kalender; ebenso bei der Prognose).
// Die Statistik von Haus und Sonne beginnt am 01.07.2026 (Recorder der Anlage, Konfiguration verlauf_ab). Die Prognose
// steht fuer heute bis in 3 Tagen in FOXcores Sensoren (Stunden und Dachflaechen); rueckwaerts je Stunde und Dachflaeche im Verlauf von
// HA, solange er Zustaende aufhebt (10 Tage), und als Tageszahl in FOXcores eigener Datenbank (foxcore.get_solar_forecast_history: je
// Tag die Morgenprognose, der erste Wert ab 06:00, seit 21.08.2026; FOXcore hebt die Werte laenger
// als 10 Tage in seiner Datenbank auf). Seit 0.18.69 kommen die vier Sensoren aus prognose_tage am Sensor des Lesesystems und der Dienst aus
// dienste (Abschnitt UEBERNAHME VON BAUSTEIN 6). Seit 0.18.78 (Stufe 2d) sind FOXhomes Sensoren (FOXsun) und die Domain foxhome der
// Rueckfall, bis dahin waren es FOXcores.
// Seit 0.18.86 (Stufe 5e) ohne festen Tag (bis 0.18.85 FOXSUN_AB, der 01.07.2026 des Betreibers): verlauf_ab in der Konfiguration, sonst
// der Tag der Einrichtung von FOXhome (_verlaufAb).
export const PROGNOSE_TAGE = ["sensor.foxsun_prognose_heute", "sensor.foxsun_prognose_morgen", "sensor.foxsun_prognose_uebermorgen",
  "sensor.foxsun_prognose_in_3_tagen"];
export const PROGNOSE_ZURUECK = 9;
// Die laufende Stunde (seit 0.18.35): 5-Minuten-Mittel und Zaehlerstand hoechstens alle 5 Minuten neu gefragt.
const FUENF_MINUTEN_MS = 5 * 60000;

// Seit 0.18.35: der Verbrauch je Stunde geteilt wie die Tagesbilanz (tagesbilanz) und dann je Fach summiert: das Haus ohne das Auto,
// davon aus dem Netz, was bezogen wurde (ohne das Auto, hoechstens so viel, wie das Haus brauchte), der Rest aus der Anlage (Sonne und
// Speicher). Eine Stunde ohne Netzwert bleibt ungeteilt (offen). Die Zeilen sind {start, kwh} je Stunde; die laufende Stunde ist eine
// Zeile mehr mit ihrem Anfang.
export function verbrauchTeilung(f, haus, netz, wallbox) {
  const jeStart = (zeilen) => { const m = new Map(); for (const z of zeilen || []) if (z && z.kwh !== null && z.kwh !== undefined) m.set(z.start, (m.get(z.start) || 0) + z.kwh); return m; };
  const h = jeStart(haus), n = jeStart(netz), w = jeStart(wallbox);
  const anlage = new Array(f.n).fill(null), bezug = new Array(f.n).fill(null), offen = new Array(f.n).fill(null);
  const plus = (a, i, x) => { a[i] = (a[i] || 0) + x; };
  for (const [start, kwh] of h) {
    const i = f.fach(start);
    if (i < 0 || i >= f.n) continue;
    const a = w.has(start) ? w.get(start) : null;
    const hh = ohneWallbox(kwh, a);
    if (!n.has(start)) { plus(offen, i, hh); continue; }
    const nn = Math.min(hh, ohneWallbox(n.get(start), a));
    plus(bezug, i, nn);
    plus(anlage, i, hh - nn);
  }
  return { anlage, netz: bezug, offen };
}
// Ein Datum "JJJJ-MM-TT" plus n Tage (reine Kalenderrechnung, ohne Zone).
export function tagPlus(datum, n) {
  const [j, m, d] = String(datum).split("-").map(Number);
  const x = new Date(Date.UTC(j, m - 1, d + n));
  return `${x.getUTCFullYear()}-${String(x.getUTCMonth() + 1).padStart(2, "0")}-${String(x.getUTCDate()).padStart(2, "0")}`;
}
// Wie viele Zeitraeume (Tag, Woche, Monat, Jahr) liegt ein Datum vor heute (0: im jetzigen).
export function zeitraeumeZurueck(zeitraum, datum, heute) {
  const [dj, dm] = String(datum).split("-").map(Number), [hj, hm] = String(heute).split("-").map(Number);
  const tage = (a, b) => Math.round((Date.UTC(...b.split("-").map((x, i) => Number(x) - (i === 1 ? 1 : 0))) - Date.UTC(...a.split("-").map((x, i) => Number(x) - (i === 1 ? 1 : 0)))) / 86400000);
  const montag = (x) => { const [j, m, d] = x.split("-").map(Number); return tagPlus(x, -((new Date(Date.UTC(j, m - 1, d)).getUTCDay() + 6) % 7)); };
  if (zeitraum === "woche") return Math.round(tage(montag(datum), montag(heute)) / 7);
  if (zeitraum === "monat") return (hj - dj) * 12 + (hm - dm);
  if (zeitraum === "jahr") return hj - dj;
  return tage(datum, heute);
}

// Die Kalenderwoche nach ISO 8601 (Montag zuerst, Woche 1 enthaelt den 4. Januar).
export function kalenderwoche(jahr, monat, tag) {
  const d = new Date(Date.UTC(jahr, monat - 1, tag));
  d.setUTCDate(d.getUTCDate() + 3 - ((d.getUTCDay() + 6) % 7));
  const jan4 = new Date(Date.UTC(d.getUTCFullYear(), 0, 4));
  return 1 + Math.round(((d - jan4) / 86400000 - 3 + ((jan4.getUTCDay() + 6) % 7)) / 7);
}

// Die Faecher eines Zeitraums im Rueckblick: wie faecher(), dazu ende (Anfang des naechsten), versatz, name und spanne fuer die
// Zeitleiste. Ein vergangener Zeitraum ist ganz vorbei (jetzt = n, keine Saeule ist "jetzt").
export function zeitraumFaecher(zone, jetzt, zeitraum, versatz = 0) {
  const z = ZEITRAEUME.includes(zeitraum) ? zeitraum : "tag";
  const v = Math.max(0, Math.floor(Number(versatz) || 0));
  const p = zeitteile(zone, jetzt);
  const mittag = (j, m, t) => new Date(lokaleMitternacht(zone, j, m, t).getTime() + 12 * 3600000);
  const bezug = v === 0 ? jetzt : z === "tag" ? mittag(p.year, p.month, p.day - v) : z === "woche" ? mittag(p.year, p.month, p.day - 7 * v)
    : z === "monat" ? mittag(p.year, p.month - v, 15) : mittag(p.year - v, 6, 15);
  const f = faecher(zone, bezug, z);
  const q = zeitteile(zone, new Date(f.anfang.getTime() + 12 * 3600000));
  const ende = z === "tag" ? lokaleMitternacht(zone, q.year, q.month, q.day + 1) : z === "woche" ? lokaleMitternacht(zone, q.year, q.month, q.day + 7)
    : z === "monat" ? lokaleMitternacht(zone, q.year, q.month + 1, 1) : lokaleMitternacht(zone, q.year + 1, 1, 1);
  const l = zeitteile(zone, new Date(ende.getTime() - 12 * 3600000));
  const datum = (x) => `${zwei(x.day)}.${zwei(x.month)}.`;
  const tag = `${WOCHENTAG[wochentag(q)]} ${datum(q)}`;
  let name, spanne;
  if (z === "tag") {
    name = v === 0 ? "heute" : v === 1 ? "gestern" : tag;
    spanne = v <= 1 ? tag : q.year !== p.year ? String(q.year) : "";
  } else if (z === "woche") {
    name = v === 0 ? "diese Woche" : v === 1 ? "letzte Woche" : `KW ${kalenderwoche(q.year, q.month, q.day)}`;
    spanne = `${q.month === l.month ? `${zwei(q.day)}.` : datum(q)}–${datum(l)}${l.year !== p.year ? l.year : ""}`;
  } else if (z === "monat") {
    name = `${MONATE_LANG[q.month - 1]}${q.year !== p.year ? ` ${q.year}` : ""}`;
    spanne = v === 0 ? "dieser Monat" : v === 1 ? "letzter Monat" : "";
  } else {
    name = String(q.year);
    spanne = v === 0 ? "dieses Jahr" : v === 1 ? "letztes Jahr" : "";
  }
  return { ...f, ende, versatz: v, jetzt: v === 0 ? f.jetzt : f.n, name, spanne };
}

// Ladungen aus der Stundenstatistik des Zaehlers, wenn der genaue Verlauf nicht reicht (HA haelt ihn rund 10 Tage): Stunden mit
// mehr als schwelle kWh hintereinander sind eine Ladung, ihre kWh die Summe, Anfang und Ende auf die volle Stunde. Eine Stunde ohne
// Laden trennt (eine lange Pause in der Ladung zaehlt so doppelt; dafuer steht "auf die Stunde" dabei).
export function ladungenAusStunden(zeilen, schwelle = 0.05) {
  const aus = [];
  let lauf = null;
  for (const z of [...zeilen].sort((a, b) => a.start - b.start)) {
    if (z.wert === null || z.wert <= schwelle) {
      lauf = null;
      continue;
    }
    if (lauf && z.start <= lauf.ende) {
      lauf.ende = z.start + 3600000;
      lauf.kwh += z.wert;
      continue;
    }
    aus.push((lauf = { start: z.start, ende: z.start + 3600000, kwh: z.wert, stunden: true }));
  }
  return aus;
}

// Werte in Faecher summieren; ein Fach ohne einen einzigen Wert bleibt leer (null), nie 0.
export function aufFaecher(zeilen, f, faktor = 1) {
  const aus = new Array(f.n).fill(null);
  for (const z of zeilen) {
    if (z.wert === null) continue;
    const i = f.fach(z.start);
    if (i < 0 || i >= f.n) continue;
    aus[i] = (aus[i] || 0) + z.wert * faktor;
  }
  return aus;
}

// Werte nach Ortsstunde 0..23; am Tag der Zeitumstellung fallen die beiden Stunden "02" zusammen.
export function jeStunde(zeilen, zone, faktor = 1) {
  const aus = new Array(24).fill(null);
  for (const z of zeilen) {
    if (z.wert === null) continue;
    const h = zeitteile(zone, new Date(z.start)).hour;
    aus[h] = (aus[h] || 0) + z.wert * faktor;
  }
  return aus;
}

// --- Verlauf aus der Langzeitstatistik und dem Verlauf ---------------------------------------------------------------------
const ms = (x) => (typeof x === "number" ? (x < 1e11 ? x * 1000 : x) : Number.isFinite(Date.parse(x)) ? Date.parse(x) : null);

// Eine Reihe aus der Antwort von recorder/statistics_during_period: [{start, wert, sprung}]. Ein Zaehlerruecksprung (negative
// Aenderung) wird null und als Sprung markiert; ein fehlender Wert bleibt null, ist aber kein Sprung.
export function reihe(antwort, id, art) {
  const zeilen = (antwort && id && antwort[id]) || [];
  return zeilen.map((z) => {
    const roh = rohZahl(z[art]);
    const sprung = art === "change" && roh !== null && roh < 0;
    return { start: ms(z.start), wert: sprung ? null : roh, sprung };
  }).filter((z) => z.start !== null);
}

// --- UEBERNAHME VON BAUSTEIN 6 (seit 0.18.69) ------------------------------------------------------------------------------
// Vorbereitung der Uebernahme von 6a bis 6d (03.12.2026, docs/uebernahme_baustein6_vorbereitung_2026-12-03.md, Punkte 6 und 7; der
// Plan von Baustein 6 auf das Ja des Betreibers vom 02.12.). Mit der Uebernahme zeigen der Hausverbrauch und die Prognose auf FOXhomes
// eigene Sensoren und die zwei lesenden Dienste auf FOXhome; FOXcore rechnet bis zur ESA weiter. Die Karte folgt dafuer drei Angaben am
// Sensor des Lesesystems: dem Vorgaenger je Katalogeintrag (sonst ""), den vier Prognosetagen (prognose_tage) und den Diensten (dienste).
// Fehlen sie oder zeigen sie auf FOXcore, bleibt alles wie bisher. Die Statistik und der Verlauf eines neuen Sensors beginnen erst am
// Uebernahmetag; davor liest die Karte die des Vorgaengers, damit der Rueckblick lueckenlos bleibt (seine Statistik wird nie geloescht).

// --- TEILELISTE (Stufe 5b der Gliederung, 12.12.2026) -------------------------------------------------------------------------------
// FOXhome nennt der Karte auf die Websocket-Frage foxhome/teile je fester entity_id seiner Entitaeten die aktuelle (aus HAs Registry,
// ueber die unique_id), dazu Katalog, Prognosetage, Dienste und Bedienung wie am Sensor des Lesesystems, FOXhomes eigene Entitaeten darin
// schon aufgeloest (custom_components/foxhome/teileliste.py). So findet die Karte auch umbenannte Entitaeten. Sie fragt einmal je
// Verbindung zu HA (hass.connection) und neu, sobald HA die Registry aendert (hass.entities ist dann ein neues Objekt) oder die Verbindung
// neu steht (nach einem Neustart von HA). Bis die Antwort da ist, ohne Verbindung (der Pruefstand) und wenn die Frage scheitert (FOXhome
// vor 5b: unknown_command; beim Start von HA: not_loaded) gilt wie bis 5b: die Attribute am Sensor des Lesesystems und die festen IDs.
// Mit einem anderen Sensor des Lesesystems in der Konfiguration (status) liest die Karte nur dessen Attribute.
export const TEILE_BEFEHL = "foxhome/teile";
const TEILE_JE_VERBINDUNG = new WeakMap();

function teileGueltig(a) {
  return !!a && typeof a === "object" && a.format === 1 && !!a.ids && typeof a.ids === "object" && !Array.isArray(a.ids);
}

// Die Antwort auf foxhome/teile fuer diese Verbindung, sonst null; stellt die Frage, wenn sie faellig ist (die Antwort gilt ab dem naechsten
// Zeichnen, HA meldet mehrmals je Sekunde).
export function teileliste(hass) {
  const v = hass && hass.connection;
  if (!v || typeof v !== "object" || typeof v.sendMessagePromise !== "function") return null;
  let e = TEILE_JE_VERBINDUNG.get(v);
  if (!e) {
    e = { antwort: null, fragt: false, neu: true, entities: undefined, nr: 0 };
    TEILE_JE_VERBINDUNG.set(v, e);
    if (typeof v.addEventListener === "function") v.addEventListener("ready", () => { e.neu = true; });
  }
  if (!e.fragt && (e.neu || (hass.entities && hass.entities !== e.entities))) {
    e.neu = false;
    e.fragt = true;
    e.entities = hass.entities;
    const nr = ++e.nr;
    Promise.resolve().then(() => v.sendMessagePromise({ type: TEILE_BEFEHL }))
      .then((a) => { if (nr === e.nr) e.antwort = teileGueltig(a) ? a : null; }, () => { if (nr === e.nr) e.antwort = null; })
      .then(() => { e.fragt = false; });
  }
  return e.antwort;
}

// Die aktuelle entity_id zu einer festen (ohne Antwort oder ohne Eintrag darin die feste selbst).
export function teilId(hass, fest) {
  const a = teileliste(hass);
  const ist = a && typeof fest === "string" && Object.prototype.hasOwnProperty.call(a.ids, fest) ? a.ids[fest] : null;
  return typeof ist === "string" && ist !== "" ? ist : fest;
}

// Eine Tabelle {Schluessel: feste entity_id} mit den aktuellen (ohne Antwort dieselbe Tabelle).
export function teileIds(hass, tabelle) {
  if (!teileliste(hass)) return tabelle;
  return Object.fromEntries(Object.entries(tabelle).map(([k, v]) => [k, teilId(hass, v)]));
}

// Seit 0.18.86 (Stufe 5e): Name, Modell und die gelesenen Quellen des Autos aus der Teileliste (auto, seit FOXhome Stufe 5e1; nur Texte,
// ohne Rand), ohne Antwort oder ohne auto null.
export function autoAngaben(hass) {
  const a = teileliste(hass);
  const x = a && a.auto && typeof a.auto === "object" && !Array.isArray(a.auto) ? a.auto : null;
  if (!x) return null;
  const text = (v) => (typeof v === "string" ? v.trim() : "");
  const q = x.quellen && typeof x.quellen === "object" && !Array.isArray(x.quellen) ? x.quellen : {};
  return { name: text(x.name), modell: text(x.modell), quellen: Object.fromEntries(Object.entries(q).map(([k, v]) => [k, text(v)]).filter(([, v]) => v)) };
}

// Eine Tabelle {Schluessel der Karte: Rolle im Teil Auto} mit den Kennungen der Quellen (nur die, die es gibt).
export function autoQuellen(hass, tafel) {
  const q = (autoAngaben(hass) || {}).quellen || {};
  return Object.fromEntries(Object.entries(tafel).filter(([, r]) => q[r]).map(([k, r]) => [k, q[r]]));
}

// Wann FOXhome eingerichtet wurde (seit in der Teileliste, Stufe 5e1), in ms; ohne Antwort oder Angabe null.
export function teileSeit(hass) {
  const a = teileliste(hass);
  return a && typeof a.seit === "string" ? ms(a.seit) : null;
}

// Seit 0.20.2 (FOXhome Stufe 4e, dritter Teil, 16.12.2026): die Dose eines Geraets aus der Teileliste (geraete: Schluessel -> Dose, die
// FOXdev heute schaltet; nur Texte, ohne Rand). Ein Geraet, das im Dialog auf eine andere Dose umzog, behaelt seinen Schluessel (bis dahin
// war der Schluessel die Dose); ohne Antwort, ohne Angabe oder bei Unsinn der Schluessel selbst, wie bisher.
export function geraetDose(hass, kennung) {
  const a = teileliste(hass), g = a && a.geraete;
  const d = g && typeof g[kennung] === "string" ? g[kennung].trim() : "";
  return d || kennung;
}

// Der Sensor des Lesesystems: aus der Konfiguration (status), sonst FOXhomes, auch umbenannt.
export function statusIdVon(hass, cfg) {
  return (cfg && cfg.status) || teilId(hass, STATUS_ENTITY);
}

// Die Antwort, wenn die Karte FOXhomes Lesesystem liest (sonst null: ein anderes in der Konfiguration hat seine eigenen Attribute).
function teileFuer(hass, statusId) {
  const a = teileliste(hass);
  return a && (statusId === STATUS_ENTITY || statusId === teilId(hass, STATUS_ENTITY)) ? a : null;
}

// Der Katalog aus der Teileliste, sonst (und bis zur Antwort) das Attribut katalog am Sensor des Lesesystems. Nur mit dem Sensor des
// Lesesystems: ohne ihn (etwa abgeschaltet) hat die Karte wie bis 5b keinen Katalog, ihr Zeichnen liest dann seinen Zustand nicht.
export function katalogVon(hass, statusId, status) {
  const a = status ? teileFuer(hass, statusId) : null;
  if (a && Array.isArray(a.katalog)) return a.katalog;
  return status && status.attributes && status.attributes.katalog;
}

// Die vier Prognosetage (heute bis in 3 Tagen) aus prognose_tage der Teileliste (seit 5b) oder am Sensor des Lesesystems; gueltig nur als
// Liste aus vier nicht leeren Texten, sonst FOXhomes Sensoren (PROGNOSE_TAGE, mit Teileliste aufgeloest; bis 0.18.77 FOXcores).
const vierTexte = (t) => Array.isArray(t) && t.length === PROGNOSE_TAGE.length && t.every((x) => typeof x === "string" && x.trim() !== "");
export function prognoseTage(hass, statusId = STATUS_ENTITY) {
  const a = teileFuer(hass, statusId);
  if (a && vierTexte(a.prognose_tage)) return a.prognose_tage;
  const s = hass && hass.states ? hass.states[statusId] : null;
  const t = s && s.attributes ? s.attributes.prognose_tage : null;
  return vierTexte(t) ? t : (a ? PROGNOSE_TAGE.map((id) => teilId(hass, id)) : PROGNOSE_TAGE);
}

// Die zwei lesenden Dienste der Karte (mit Antwort, ohne Wirkung): der Rueckblick der Prognose auf der Seite FOXsun und die Ausweis-Scans
// in "Heute an den Tueren". Bis zur Uebernahme FOXcores, danach FOXhomes, mit demselben Namen und Schema; seit 0.18.78 (Stufe 2d) nur
// noch FOXhomes.
export const LESENDE_DIENSTE = { prognoseverlauf: { domain: "foxhome", dienst: "get_solar_forecast_history" },
  zutritte: { domain: "foxhome", dienst: "get_access_log" } };
const LESENDE_DOMAINS = ["foxhome"];
// Domain und Name eines lesenden Dienstes aus dienste am Sensor des Lesesystems ({schluessel: {domain, dienst}}). Gueltig nur mit der
// Domain foxhome (bis 0.18.77 auch foxcore) und einem Namen aus Kleinbuchstaben, Ziffern und "_" wie bei HA; sonst der Rueckfall. So
// ruft die Karte auch mit einer verdorbenen Angabe nie einen Dienst einer anderen Domain.
export function lesenderDienst(hass, schluessel, rueckfall, statusId = STATUS_ENTITY) {
  const a = teileFuer(hass, statusId);
  const s = hass && hass.states ? hass.states[statusId] : null;
  const d = (a && a.dienste && typeof a.dienste === "object" ? a.dienste[schluessel] : null)  // seit 5b zuerst aus der Teileliste
    || (s && s.attributes && s.attributes.dienste ? s.attributes.dienste[schluessel] : null);
  return d && LESENDE_DOMAINS.includes(d.domain) && typeof d.dienst === "string" && /^[a-z0-9_]+$/.test(d.dienst) ? d : rueckfall;
}

// Die Reihe einer Entitaet mit ihrem Vorgaenger: je Startzeit der Wert der Entitaet, wo sie eine Zeile mit Wert oder einen Sprung hat,
// sonst der des Vorgaengers (auch dessen Sprung). Vor dem Uebernahmetag zaehlen so FOXcores Zeilen, ab dann FOXhomes. Ohne Vorgaenger genau
// reihe(); mit ihm nach der Zeit sortiert, die juengste zuletzt wie bei HA (darauf baut die laufende Stunde).
export function reiheMit(antwort, id, vorgaenger, art) {
  const eigen = reihe(antwort, id, art);
  if (!vorgaenger) return eigen;
  const jeStart = new Map(reihe(antwort, vorgaenger, art).map((z) => [z.start, z]));
  for (const z of eigen) if (z.wert !== null || z.sprung || !jeStart.has(z.start)) jeStart.set(z.start, z);
  return [...jeStart.values()].sort((a, b) => a.start - b.start);
}

// --- UEBERNAHME VON 3b (0.18.72) UND S5 (06.12.2026), BIS 0.18.77 ---------------------------------------------------------------------
// Bis 0.18.77 entschied die Karte ueber den Vorgaenger im Katalog, wer die Box bedient (boxBedienung, boxStelltFoxhome mit BOX_BEDIENUNG)
// und ob auto_soc ein Wert der Wallbox ist (katalogNachfolger); bei geschlossener Box FOXhomes galt FOXcores Status (NAMEN_3B). Seit
// 0.18.78 (Stufe 2d der Gliederung, docs/gliederung_plan_2026-12-08.md) bedient sie immer FOXhomes Entitaeten (WALLBOX_FOX), auto_soc
// ist FOXhomes Ladestand und nie ein Wert der Wallbox. Der Vorgaenger im Katalog dient nur noch dem Rueckblick (reiheMit, zeitreiheMit).

// --- UEBERNAHME VON BAUSTEIN 5 (seit 0.18.73) -------------------------------------------------------------------------------------
// Vorbereitung der Uebernahme von FOXplugs (05.12.2026; docs/uebernahme_foxplugs_vorbereitung_2026-12-04.md, Punkt 5: "Die Karte wird
// vorher eingespielt und aendert nichts, solange" der Schalter aus ist). Mit "Geraete uebernehmen" zeigt im Katalog des Lesesystems der
// Eintrag geraete auf FOXhomes eigenen Status (sensor.foxdev_status, dieselben Attribute wie sensor.foxplugs_status) mit FOXplugs' Status
// als Vorgaenger, und dienste nennt fuer den Befehl der Seite FOXdev (geraete_befehl) die Domain foxhome mit demselben Namen
// (katalog.py, DIENSTE_GERAETE). Die Lage las die Karte schon immer ueber den Katalog; neu folgt ihr der Befehl, und das Popup nennt
// FOXdev und dessen Hauptschalter. Seit 0.18.78 (Stufe 2d) gilt nur noch FOXhome: Rueckfall ist foxhome, das Popup nennt immer FOXdev
// (bis 0.18.77 geraeteQuelle: FOXplugs, solange der Katalog keinen Vorgaenger nannte).
export const GERAETE_BEFEHL = { domain: "foxhome", dienst: "foxplugs_befehl" };
// Domain und Name des Befehls, ein schreibender Dienst. Von 0.18.73 bis 0.18.77 aus dienste.geraete_befehl am Sensor des Lesesystems
// (nur die Domain wechselte, foxcore oder foxhome, der Name blieb foxplugs_befehl). Seit 0.18.78 (Stufe 2d) gilt nur noch foxhome, also
// immer GERAETE_BEFEHL, was die Angabe auch sagt. So geht ein Befehl nie an einen anderen Dienst.
export function geraeteBefehl() {
  return GERAETE_BEFEHL;
}

// Seit 0.18.74 die Programmpflege der Seite FOXdev (Abschnitt PROGRAMMPFLEGE): ihr Dienst, nach denselben Regeln wie der Befehl. Bis
// 0.18.77 aus dienste.geraete_programm am Sensor des Lesesystems (foxcore oder foxhome), seit 0.18.78 (Stufe 2d) immer GERAETE_PROGRAMM.
export const GERAETE_PROGRAMM = { domain: "foxhome", dienst: "foxplugs_programm" };
export function geraeteProgramm() {
  return GERAETE_PROGRAMM;
}

// Die Geraete der Pflege in der Reihenfolge der Quelle: die Liste am Sensor, den der Katalog fuer geraete nennt (vor der Uebernahme
// FOXplugs', danach FOXhomes), ohne Eintraege ohne Schluessel. Je Geraet sein Schluessel (device_key) und der Eintrag, wie er ist.
// Bis Stufe 3f liess die Karte dazu die Dauerlaeufer weg (DAUERLAEUFER, wie FOXPLUGS_CONTINUOUS_PROFILES, auch ohne Profil); seit
// Stufe 3b kennt FOXdev nur die drei Klassen (Waschmaschine, Trockner, Spuelmaschine) und meldet kein anderes Geraet.
export function pflegeGeraete(hass, katalog) {
  const g = Array.isArray(katalog) ? katalog.find((x) => x && x.art === "geraete") : null;
  const st = g && hass && hass.states ? hass.states[g.entity_id] : null;
  const liste = st && st.attributes ? st.attributes[g.attribut] : null;
  return (Array.isArray(liste) ? liste : [])
    .filter((e) => e && typeof e === "object" && e[g.schluessel])
    .map((e) => ({ key: String(e[g.schluessel]), geraet: e }));
}

// Eine eingegebene Dauer der Pflege: leer heisst null (keine Nenndauer, nie 0); eine Dezimalzahl, mit Komma oder Punkt, ihr Wert; alles
// andere undefined, dann schickt die Pflege nichts. NaN ginge sonst als null hinaus und leerte die Nenndauer still.
export function pflegeZahl(eingabe) {
  const t = String(eingabe === null || eingabe === undefined ? "" : eingabe).trim().replace(",", ".");
  if (!t) return null;
  return /^[+-]?(\d+(\.\d*)?|\.\d+)$/.test(t) ? Number(t) : undefined;
}

// "155–165 min", bei gleichen gerundeten Enden "210 min"; ohne beide Enden leer (die Schreibweise der Zentrale).
function spanneMin(von, bis) {
  if (von === null || bis === null) return "";
  return Math.round(von) === Math.round(bis) ? `${Math.round(bis)} min` : `${Math.round(von)}–${Math.round(bis)} min`;
}

// E3 wie in der Zentrale: der Vorschlag nur ohne Nenndauer und nur mit gelaufenen Laeufen; die Zahlen von der Lage (vorschlag_min_von,
// vorschlag_min_bis), nicht aus gelernt_min nachgerechnet; eine Null oder ein halber Vorschlag ist keiner. Ohne Vorschlag der Grund.
export function pflegeVorschlag(p) {
  const nenn = spanneMin(rohZahl(p && p.dauer_min_von), rohZahl(p && p.dauer_min_bis));
  const laeufe = rohZahl(p && p.gelernte_zyklen), von = rohZahl(p && p.vorschlag_min_von), bis = rohZahl(p && p.vorschlag_min_bis);
  if (nenn) return { spanne: "", grund: "Nenndauer gesetzt – kein Vorschlag" };
  if (!(laeufe > 0)) return { spanne: "", grund: "noch nicht gemessen – kein Vorschlag" };
  if (!(von > 0 && bis > 0)) return { spanne: "", grund: "kein Vorschlag aus den gemessenen Läufen" };
  return { spanne: spanneMin(von, bis), grund: "" };
}

// Seit 0.18.5: was ein Zaehler seit der juengsten Zeile der Statistik gezaehlt hat, in kWh (die Zeilen mit state, dem Stand am Ende
// der Zeile; st der Zustand des Zaehlers in HA, in kWh oder Wh). null ohne Bezug, ohne lesbaren Zaehler, bei einer anderen Einheit und
// wenn der Zaehler unter dem Stand steht (ein Ruecksprung zaehlt nicht).
export function zaehlerSeit(antwort, id, st) {
  const zeilen = ((antwort && id && antwort[id]) || []).map((z) => ({ start: ms(z.start), stand: rohZahl(z.state) }))
    .filter((z) => z.start !== null && z.stand !== null);
  if (!zeilen.length || !st) return null;
  const jung = zeilen.reduce((a, z) => (z.start > a.start ? z : a));
  const e = st.attributes && st.attributes.unit_of_measurement;
  const faktor = e === "Wh" ? 0.001 : e === "kWh" || !e ? 1 : null;
  const jetzt = rohZahl(st.state);
  if (faktor === null || jetzt === null) return null;
  const plus = Math.round((jetzt * faktor - jung.stand) * 1000) / 1000;
  return plus >= 0 ? plus : null;
}

// Die Wechsel einer Entitaet aus history/history_during_period (knappe Form "s"/"lu"/"lc" oder volle Form). Der erste
// Eintrag ist der Stand zu Beginn; liegt sein Zeitpunkt vor dem Beginn oder genau darauf (so liefert HA ihn), ist er mit
// `vorher` markiert.
export function wechsel(antwort, id, beginn) {
  const aus = [];
  let zuletzt;
  for (const z of (antwort && antwort[id]) || []) {
    if (!z || typeof z !== "object") continue;
    const zustand = text(z.s !== undefined ? z.s : z.state);
    const zeit = ms(z.lc !== undefined ? z.lc : z.lu !== undefined ? z.lu : z.last_changed || z.last_updated);
    if (zeit === null) continue;
    if (!aus.length || zustand !== zuletzt) aus.push({ ts: zeit, zustand, vorher: zeit <= beginn });
    zuletzt = zustand;
  }
  return aus;
}

const summe = (werte) => {
  const da = werte.filter((v) => v !== null && v !== undefined);
  return da.length ? da.reduce((a, b) => a + b, 0) : null;
};

// Seit 0.18.11 das Haus ohne das Auto (08.11.: live und in den Tageswerten).
// FOXcores Hausverbrauch ist die Bilanz am Zaehler und enthaelt die Wallbox; ohne sie bleibt,
// was das Haus selbst braucht, nie unter 0. Die Box meldet ihre Leistung alle 15 s, der Zaehler oefter: beim Anlaufen einer Ladung
// steht das Auto bis zur ersten Meldung noch im Haus (am Ende fiel die Leistung am 08.11. mit der Ladung auf 0). Ohne Wert oder ohne
// Laden der Wallbox bleibt der Wert, wie er ist, ohne Wert null. Dieselbe Rechnung fuer kWh je Fach (ohneWallboxReihe).
export function ohneWallbox(wert, wallbox) {
  if (wert === null || wert === undefined) return null;
  return wallbox > 0 ? Math.max(0, wert - wallbox) : wert;
}
export const ohneWallboxReihe = (werte, wallbox) => werte.map((x, i) => ohneWallbox(x, wallbox ? wallbox[i] : null));

// Die Tagesbilanz der Uebersicht FOXsun (seit 0.8.14) aus den Faechern von Hausverbrauch und Netzbezug (kWh je Stunde): eine Stunde
// zaehlt nur, wenn beide Reihen dort einen Wert haben, damit alle Zahlen aus denselben Stunden stammen. Gerundet in Hundertsteln,
// wie die Karte sie zeigt (so auch die Kacheln Verbrauch und Energie der Seite): Verbrauch und Netz je fuer sich, Sonne und Speicher
// ist ihre Differenz, so addieren sich die drei gezeigten Zahlen. Laedt der Speicher aus dem Netz, steht dieser Strom im Netz, und Sonne und Speicher wird nicht negativ. Ohne eine
// gemeinsame Stunde null.
// Seit 0.18.11 ohne das Auto (wallbox: die kWh der Wallbox je Stunde, sonst null): je Stunde zieht sie es vom Verbrauch ab, und das
// Auto nimmt zuerst den Netzstrom dieser Stunde, das Haus nur, was darueber bezogen wurde (am 08.11. um 01:52 gab der Speicher
// 534 W, so viel, wie das Haus allein brauchte; das Auto lud aus dem Netz). Gezaehlt wird je Stunde, nicht ueber den Tag: lud das
// Auto mittags aus der Sonne, bleibt der Netzstrom der Nacht beim Haus. Eine Stunde ohne Wert der Wallbox zaehlt wie bisher.
export function tagesbilanz(haus, netz, wallbox = null) {
  let verbraucht = 0, bezug = 0, stunden = 0;
  haus.forEach((h, i) => {
    const n = netz[i];
    if (h === null || h === undefined || n === null || n === undefined) return;
    const a = wallbox ? wallbox[i] : null;
    verbraucht += ohneWallbox(h, a);
    bezug += ohneWallbox(n, a);
    stunden += 1;
  });
  if (!stunden) return null;
  const zv = Math.round(verbraucht * 100), zn = Math.round(bezug * 100), ze = Math.max(0, zv - zn);
  return { stunden, verbraucht: zv / 100, netz: zn / 100, eigen: ze / 100, anteil: zv > 0 ? ze / zv : null };
}

// --- Zeigen ---------------------------------------------------------------------------------------------------------------
const STRICH = "–";
const komma = (x, stellen) => x.toFixed(stellen).replace(".", ",");
// Die Zahlen der Tagesbilanz als Text und ihre Breite in em (seit 0.8.16 fuer die Schrift in _zahlen: Ziffer 0,6, Komma 0,3, dazu
// "kWh" 1,0); seit 0.18.33 auch fuer die Lage des kleinen Flusses im Bild der Uebersicht (--em am .heldfluss, CSS .heldfluss).
const zahlenTexte = (werte) => werte.map((wert) => (wert === null || wert === undefined ? STRICH : komma(wert, 2)));
const zahlenEm = (texte) => texte.reduce((s, t) => s + [...t].reduce((x, z) => x + (z === "," ? 0.3 : 0.6), 0) + 1, 0);
export function leistung(w) {
  if (w === null || w === undefined) return STRICH;
  return Math.abs(w) >= 1000 ? `${komma(w / 1000, 1)} kW` : `${Math.round(w)} W`;
}
export const kwh = (v, stellen = 1) => (v === null || v === undefined ? STRICH : `${komma(v, stellen)} kWh`);
export const prozent = (v) => (v === null || v === undefined ? STRICH : `${Math.round(v)} %`);
const grad = (v) => (v === null || v === undefined ? STRICH : `${komma(v, 1)} °C`);
const zwei = (h) => String(h).padStart(2, "0");
const betrag = (x) => (x === null || x === undefined ? null : Math.abs(x));
const schutz = (s) => String(s === null || s === undefined ? STRICH : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export function dauerText(minuten) {
  if (minuten === null || minuten === undefined || !Number.isFinite(minuten)) return STRICH;
  const m = Math.round(minuten);
  return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${zwei(m % 60)} min`;
}
// Ein Zeitpunkt in Ortszeit: "Fr 23.10. 16:17" oder nur "16:17".
export function zeitText(zone, wert, mitTag = true) {
  const t = ms(wert);
  if (t === null) return STRICH;
  const p = zeitteile(zone, new Date(t));
  const uhr = `${zwei(p.hour)}:${zwei(p.minute)}`;
  return mitTag ? `${WOCHENTAG[wochentag(p)]} ${zwei(p.day)}.${zwei(p.month)}. ${uhr}` : uhr;
}

// Eigene Strichsymbole (24er Raster), damit die Karte ueberall gleich aussieht und nichts nachladen muss.
const WOLKE = '<path d="M7.2 14.5h9.6a3.9 3.9 0 0 0 .6-7.75A5.4 5.4 0 0 0 6.9 6.4a4.05 4.05 0 0 0 .3 8.1z"/>';
const KASTEN = '<rect x="4" y="2.5" width="16" height="19" rx="2.5"/>';
const ICON = {
  sonne: '<circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/>',
  mond: '<path d="M19.5 14.6A7.8 7.8 0 1 1 9.4 4.5a6.2 6.2 0 0 0 10.1 10.1z"/>',
  wolke: '<path d="M7.2 18.5h9.6a4.1 4.1 0 0 0 .6-8.15A5.6 5.6 0 0 0 6.7 9.8a4.35 4.35 0 0 0 .5 8.7z"/>',
  regen: `${WOLKE}<path d="M8.5 17.5l-1 2.5M12.5 17.5l-1 2.5M16.5 17.5l-1 2.5"/>`,
  schnee: `${WOLKE}<path d="M8.5 18.5h.01M12 20.5h.01M15.5 18.5h.01"/>`,
  gewitter: `${WOLKE}<path d="M12.5 15l-2 3.5h3l-2 3.5"/>`,
  nebel: '<path d="M4 9h16M6 13h12M4 17h16"/>',
  teils: '<path d="M8 2.5V4M2.5 8H4M4.1 4.1l1 1M11.9 4.1l-1 1M5.3 10.6a3 3 0 0 1 5-3.2"/><path d="M8.5 19.5h8.7a3.6 3.6 0 0 0 .5-7.15A4.9 4.9 0 0 0 8.2 12a3.8 3.8 0 0 0 .3 7.5z"/>',
  wind: '<path d="M3 8.5h10.5a2.75 2.75 0 1 0-2.6-3.6M3 12.5h15a3 3 0 1 1-2.85 3.9M3 16.5h7"/>',
  netz: '<path d="M8 21.5L12 2.5l4 19M5.5 7.5h13M7 12h10M9.6 12l4.9 5.5M14.4 12l-4.9 5.5M6.5 7.5L5 10M17.5 7.5L19 10"/>',
  haus: '<path d="M3 11.2L12 3.8l9 7.4"/><path d="M5.5 9.5V20h13V9.5"/><path d="M10 20v-5.5h4V20"/>',
  akku: '<rect x="7" y="4.5" width="10" height="17" rx="2.2"/><path d="M10 2.5h4M9.5 16.5h5M9.5 13h5"/>',
  auto: '<path d="M4.5 16.5v-4l1.9-4.6a2 2 0 0 1 1.85-1.25h7.5a2 2 0 0 1 1.85 1.25l1.9 4.6v4"/><path d="M3.5 12.5h17M4.5 16.5h15"/><circle cx="7.8" cy="16.8" r="1.7"/><circle cx="16.2" cy="16.8" r="1.7"/>',
  ladesaeule: '<rect x="4.5" y="3" width="9" height="18" rx="2"/><path d="M7 6.5h4V10H7zM13.5 9.5h2a2 2 0 0 1 2 2v5a1.5 1.5 0 0 0 3 0v-7l-2-2.5M9.5 13L8 15.5h3L9.5 18"/>',
  stecker: '<path d="M9 2.5v5M15 2.5v5M6.5 7.5h11v3.5a5.5 5.5 0 0 1-11 0zM12 16.5v5"/>',
  blitz: '<path d="M13.5 2.5L5.5 13.5h6l-1 8 8.5-11.5h-6z"/>',
  schloss: '<rect x="5" y="10.5" width="14" height="10.5" rx="2.2"/><path d="M8 10.5V7.8a4 4 0 0 1 8 0v2.7"/>',
  schloss_offen: '<rect x="5" y="10.5" width="14" height="10.5" rx="2.2"/><path d="M8 10.5V7.8a4 4 0 0 1 7.6-1.7"/>',
  person: '<circle cx="12" cy="8" r="3.8"/><path d="M4.5 20.5a7.5 7.5 0 0 1 15 0"/>',
  funk: '<path d="M12 20.5h.01M8.6 16.8a4.8 4.8 0 0 1 6.8 0M5.6 13.6a9 9 0 0 1 12.8 0M2.6 10.4a13.2 13.2 0 0 1 18.8 0"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6h.01"/>',
  flagge: '<path d="M5.5 21V3.5M5.5 4h11.5l-2.4 4.2 2.4 4.3H5.5"/>',
  zaehler: '<rect x="4" y="3.5" width="16" height="17" rx="2.5"/><path d="M7.5 8h9M7.5 12h4"/><circle cx="15.5" cy="15.5" r="1.6"/>',
  welle: '<path d="M2.5 12c1.6-5 3.2-5 4.75 0s3.15 5 4.75 0 3.15-5 4.75 0 3.15 5 4.75 0"/>',
  verlauf: '<path d="M4 3.5v17h16.5M8 16.5v-4M12 16.5V8.5M16 16.5v-6"/>',
  ring: '<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5a8.5 8.5 0 0 1 8.5 8.5"/><circle cx="12" cy="12" r="3.5"/>',
  steckdose: '<rect x="3.5" y="3.5" width="17" height="17" rx="4"/><circle cx="12" cy="12" r="5.5"/><path d="M9.8 12h.01M14.2 12h.01"/>',
  fernseher: '<rect x="2.5" y="4" width="19" height="12.5" rx="2"/><path d="M8.5 20.5h7M12 16.5v4"/>',
  thermometer: '<path d="M14 14.8V5a2 2 0 0 0-4 0v9.8a4 4 0 1 0 4 0z"/><path d="M12 9v7"/>',
  raster: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/>',
  uhr: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  muell: '<path d="M4.5 6.5h15M9.5 6.5V4h5v2.5M6.5 6.5l1 13.5h9l1-13.5M10 10.5v6M14 10.5v6"/>',
  musik: '<path d="M9 17.5V5.6l10-2.1v12"/><circle cx="6.5" cy="17.5" r="2.5"/><circle cx="16.5" cy="15.5" r="2.5"/>',
  zug: '<rect x="5.5" y="3" width="13" height="14" rx="3"/><path d="M5.5 10.5h13M9 14h.01M15 14h.01M8 21l1.8-4M16 21l-1.8-4"/>',
  liste: '<path d="M8.5 6.5h11M8.5 12h11M8.5 17.5h11M4.5 6.5h.01M4.5 12h.01M4.5 17.5h.01"/>',
  waschmaschine: `${KASTEN}<path d="M4 7h16M7 4.8h.01M9.5 4.8h.01"/><circle cx="12" cy="14" r="4.5"/><path d="M9.3 14.6c1-.8 2-.8 2.9 0s1.9.8 2.6 0"/>`,
  trockner: `${KASTEN}<path d="M4 7h16M7 4.8h.01M15.5 4.8h1.5"/><circle cx="12" cy="14" r="4.5"/><path d="M10.6 12.2c.9.6.9 1.6 0 2.2s-.9 1.6 0 2.2M13.4 12.2c.9.6.9 1.6 0 2.2s-.9 1.6 0 2.2"/>`,
  spuelmaschine: `${KASTEN}<path d="M4 7.5h16M7 5h4M15 5h2M8 12.5h8M8 16.5h8"/>`,
  licht: '<path d="M9.5 17.5h5M10.3 20.5h3.4"/><path d="M12 3.2a5.9 5.9 0 0 0-3.5 10.6c.7.5 1 1.2 1 2V16.5h5v-.7c0-.8.3-1.5 1-2A5.9 5.9 0 0 0 12 3.2z"/>',
  flamme: '<path d="M12 21c-3.4 0-5.8-2.3-5.8-5.4 0-2.9 2-4.8 3.4-6.9.4 1.5 1.3 2.6 2.3 3-.2-3 .9-6 3.4-8 .2 3.3 2.5 5.4 2.5 9.3 0 4.5-2.4 8-5.8 8z"/>',
  fenster: '<rect x="4.5" y="3.5" width="15" height="17" rx="1.5"/><path d="M12 3.5v17M4.5 12h15"/>',
  tuer: '<path d="M6.5 20.5V4.8c0-.7.6-1.3 1.3-1.3h8.4c.7 0 1.3.6 1.3 1.3v15.7M4 20.5h16"/><path d="M14.3 12.3h.4"/>',
  rollladen: '<rect x="4" y="3.5" width="16" height="17" rx="1.5"/><path d="M4 7.6h16M4 11.6h16M4 15.6h16"/>',
  luefter: '<circle cx="12" cy="12" r="1.9"/><path d="M10.9 10.4C9.8 7.8 10.2 3.7 13.1 3.4c2.6-.3 3.1 2.8 1.4 4.5-.9.9-1.5 1.7-1.8 2.7"/><path transform="rotate(120 12 12)" d="M10.9 10.4C9.8 7.8 10.2 3.7 13.1 3.4c2.6-.3 3.1 2.8 1.4 4.5-.9.9-1.5 1.7-1.8 2.7"/><path transform="rotate(240 12 12)" d="M10.9 10.4C9.8 7.8 10.2 3.7 13.1 3.4c2.6-.3 3.1 2.8 1.4 4.5-.9.9-1.5 1.7-1.8 2.7"/>',
  tropfen: '<path d="M12 3.5c3 3.9 5.6 7 5.6 10.3a5.6 5.6 0 0 1-11.2 0C6.4 10.5 9 7.4 12 3.5z"/>',
  robo: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="2.6"/><path d="M8.2 6.4l1.3 2M15.8 6.4l-1.3 2"/>',
  bewegung: '<circle cx="13.5" cy="4.8" r="1.8"/><path d="M9.5 21l2.3-6-2.6-2.4.9-4.1 3.5 2.3 2.7.5M8.8 9.6l-2.3 3M13.6 15.2l2.6 5.8"/>',
  start: '<path d="M8 5.2v13.6L18.6 12z"/>',
  pause: '<path d="M8.5 5.5v13M15.5 5.5v13"/>',
  kreuz: '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
  kamera: '<rect x="3" y="6.5" width="13" height="11" rx="2"/><path d="M16 10.5l5-3v9l-5-3"/>',
  // Seit 0.18.57 fuer das Klingel-Popup.
  glocke: '<path d="M6 16.5h12l-1.6-2.3v-4a4.4 4.4 0 0 0-8.8 0v4z"/><path d="M10.3 19a1.8 1.8 0 0 0 3.4 0"/>',
  drucker: '<rect x="4" y="3.5" width="16" height="17" rx="2"/><path d="M4 8h16M9.5 11h5l-1 2.5h-3zM12 13.5v2M8 17.5h8"/>',
  // Ein Rechner als Turm (seit 0.18.38).
  rechner: '<rect x="6.5" y="2.5" width="11" height="19" rx="2"/><path d="M9.5 6.5h5M9.5 9.5h5"/><circle cx="12" cy="16" r="1.7"/>',
  zurueck: '<path d="M14.5 5.5 8 12l6.5 6.5"/>',
  vor: '<path d="M9.5 5.5 16 12l-6.5 6.5"/>',
  kalender: '<rect x="4" y="5.5" width="16" height="14.5" rx="2.2"/><path d="M4 10h16M8.5 3.5v4M15.5 3.5v4"/>',
  ausweis: '<rect x="3.5" y="6" width="17" height="12" rx="2"/><circle cx="8.5" cy="11" r="1.8"/><path d="M6 15.5c.6-1.2 1.5-1.8 2.5-1.8s1.9.6 2.5 1.8M13.5 10h4M13.5 13h3"/>',
  // FOXmusic (seit 0.17.0)
  vorher: '<path d="M6.5 5.5v13"/><path d="M18 6.2l-8.6 5.8 8.6 5.8z"/>',
  naechster: '<path d="M17.5 5.5v13"/><path d="M6 6.2l8.6 5.8L6 17.8z"/>',
  lupe: '<circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l5.5 5.5"/>',
  herz: '<path d="M12 20s-7.5-4.6-7.5-10.2A4.2 4.2 0 0 1 12 7.3a4.2 4.2 0 0 1 7.5 2.5C19.5 15.4 12 20 12 20z"/>',
  radio: '<rect x="3.5" y="8" width="17" height="12" rx="2"/><path d="M7 8l9-4.5"/><circle cx="15.5" cy="14" r="2.5"/><path d="M6.8 12.5h4M6.8 15.5h4"/>',
  laut: '<path d="M4.5 9.5h3.5l4.5-4v13l-4.5-4H4.5z"/><path d="M16 9.2a4 4 0 0 1 0 5.6M18.6 6.6a7.6 7.6 0 0 1 0 10.8"/>',
  minus: '<path d="M6.5 12h11"/>',
  plus: '<path d="M12 6.5v11M6.5 12h11"/>',
  // Der Standort des Autos (seit 0.18.8): eine Nadel.
  ort: '<path d="M12 21s-6.2-5.4-6.2-10.6a6.2 6.2 0 0 1 12.4 0C18.2 15.6 12 21 12 21z"/><circle cx="12" cy="10.4" r="2.3"/>',
  // FOXcook (seit 0.18.0)
  tibber_t: '<path d="M6.5 6.5h11M12 6.5v12"/>',
  kochen: '<path d="M6 13.5h12v4.5a2.5 2.5 0 0 1-2.5 2.5h-7A2.5 2.5 0 0 1 6 18z"/><path d="M4 13.5h16M9 10.5c0-1.2 1-1.4 1-2.6M12.5 10.5c0-1.2 1-1.4 1-2.6M16 10.5c0-1.2 1-1.4 1-2.6"/>',
};
// Icons aus HA (ha-icon) statt der eigenen Zeichen (seit 0.18.27, Quelle des Ladestands): das Logo von Home Assistant (mdi, in HA immer da,
// wo es ha-icon gibt) fuer die HA-App im Auto, das von Tibber aus einem Iconpaket (custom-brand-icons, Praefix phu); ohne sie das eigene
// Haus und ein T. Seit 0.18.86 (Stufe 5e) dazu das Zeichen des Autos aus der Konfiguration (auto_icon, autoSymbol): ic() nimmt dann
// "ha:<praefix>:<name>|<eigenes Zeichen>". Das Icon eines Pakets zeichnet HA erst, wenn das Paket angemeldet ist (window.customIcons,
// frueher window.customIconsets; es laedt neben der Karte); bis dahin steht das eigene Zeichen da, mit dem naechsten Zeichnen kommt es.
// Bis 0.18.85 stand hier die Marke des Autos des Betreibers fest.
const HA_ICON = { quelle_app: ["mdi:home-assistant", "haus"], quelle_tibber: ["phu:tibber", "tibber_t"] };
const ICON_FORM = /^[a-z0-9_-]+:[a-z0-9_-]+$/;
const iconPaket = (praefix) => typeof window !== "undefined" && (praefix === "mdi"
  ? typeof customElements !== "undefined" && Boolean(customElements.get("ha-icon"))
  : Boolean((window.customIcons && window.customIcons[praefix]) || (window.customIconsets && window.customIconsets[praefix])));
const ic = (name, klasse = "") => {
  const k = `ic${klasse ? " " + klasse : ""}`;
  const ha = typeof name === "string" && name.startsWith("ha:") ? name.slice(3).split("|") : null;
  const marke = ha ? [ha[0], ha[1] || "auto"] : HA_ICON[name];
  if (marke && ICON_FORM.test(marke[0]) && iconPaket(marke[0].split(":")[0])) return `<ha-icon class="${k}" icon="${marke[0]}" aria-hidden="true"></ha-icon>`;
  return `<svg class="${k}" viewBox="0 0 24 24" aria-hidden="true">${ICON[marke ? marke[1] : name] || ICON.info}</svg>`;
};
// Das Zeichen des Autos (seit 0.18.86): ein Icon aus HA, das die Konfiguration nennt (auto_icon, etwa "mdi:car-electric" oder das eines
// Iconpakets), sonst das eigene Auto. autoIcon gibt das Icon (gueltig: praefix:name aus Kleinbuchstaben, Ziffern, "_" und "-") oder null.
export function autoIcon(config) {
  const i = config && typeof config.auto_icon === "string" ? config.auto_icon.trim() : "";
  return ICON_FORM.test(i) ? i : null;
}
export function autoSymbol(config) {
  const i = autoIcon(config);
  return i ? `ha:${i}|auto` : "auto";
}

function netterSchritt(x) {
  for (const s of [0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10, 20, 25, 50, 100, 200, 250, 500]) if (s >= x) return s;
  return 10 ** Math.ceil(Math.log10(x));
}

// Saeulenbild in HTML (die Schrift bleibt lesbar, wie breit die Kachel auch ist). Moegliche Reihen je Fach: "werte" vorn,
// "zweite" daneben (z. B. Einspeisung neben Bezug), "hinten" als eine Reihe dahinter oder "stapel" als gestapelte Teile
// dahinter (z. B. die Prognose je Dachflaeche hinter dem Erzeugten). Fehlende Werte bleiben leer, nie 0.
function saeulen({ werte, zweite = null, hinten = null, stapel = null, marken, titel = null, jetzt = -1, hoehe = 90, fehlt = null, stapelVorn = false }) {
  const alle = [];
  werte.forEach((v, i) => {
    for (const x of [v, zweite ? zweite[i] : null, hinten ? hinten[i] : null]) if (x !== null && x !== undefined) alle.push(x);
    if (stapel && stapel.some((t) => t.werte[i] !== null && t.werte[i] !== undefined)) alle.push(stapel.reduce((s, t) => s + (t.werte[i] || 0), 0));
  });
  if (!alle.length) return `<div class="leer">${schutz(fehlt || "noch kein Verlauf")}</div>`;
  const groesste = Math.max(...alle, 0);
  const schritt = netterSchritt(groesste > 0 ? groesste / 3 : 0.1);
  const deckel = schritt * Math.max(1, Math.ceil(groesste / schritt - 1e-9));
  const stufen = [];
  for (let i = 0; i * schritt <= deckel + 1e-9; i++) stufen.push(i * schritt);
  const stellen = schritt < 0.1 ? 2 : schritt < 1 ? (Math.abs(schritt * 10 - Math.round(schritt * 10)) < 1e-9 ? 1 : 2) : 0;
  const lage = (v) => `${((v / deckel) * 100).toFixed(2)}%`;
  const y = stufen.map((v) => `<span style="bottom:${lage(v)}">${komma(v, stellen)}</span>`).join("");
  const gitter = stufen.map((v) => `<i style="bottom:${lage(v)}"></i>`).join("");
  const hoch = (v) => (v === null || v === undefined ? "0%" : lage(Math.max(0, v)));
  const s = werte.map((v, i) => {
    let dahinter = hinten ? `<b class="hinten" style="height:${hoch(hinten[i])}"></b>` : "";
    if (stapel) {
      let unten = 0;
      const oben = stapelVorn ? stapel.reduce((l, t, k) => (t.werte[i] > 0 ? k : l), -1) : -1;
      stapel.forEach((t, k) => {
        const x = t.werte[i];
        if (x === null || x === undefined || x <= 0) return;
        dahinter += `<b class="teil${k === oben ? " oben" : ""}" style="bottom:${lage(unten)};height:${lage(x)};background:${t.farbe}"></b>`;
        unten += x;
      });
    }
    const daneben = zweite ? `<b class="zweite" style="height:${hoch(zweite[i])}"></b>` : "";
    const klasse = `s${i === jetzt ? " jetzt" : ""}${v === null || v === undefined ? " fehlt" : ""}${hinten || (stapel && !stapelVorn) ? " doppelt" : ""}${stapelVorn ? " stapelvorn" : ""}${zweite ? " paar" : ""}`;
    const teile = stapelVorn ? stapel.filter((x) => x.werte[i] !== null && x.werte[i] !== undefined).map((x) => `${x.name} ${kwh(x.werte[i], 2)}`).join(", ") : "";
    const ueber = titel && titel[i] ? ` title="${schutz(titel[i])}: ${schutz(kwh(v, 2))}${teile ? ` (${schutz(teile)})` : ""}${zweite ? ` / ${schutz(kwh(zweite[i], 2))}` : ""}"` : "";
    return `<div class="${klasse}"${ueber}>${dahinter}${stapelVorn ? "" : `<b class="vorn" style="height:${hoch(v)}"></b>`}${daneben}</div>`;
  }).join("");
  const x = marken.map((m) => `<span>${m ? schutz(m) : ""}</span>`).join("");
  return `<div class="dia" style="--h:${hoehe}px"><div class="y">${y}</div><div class="feld"><div class="gitter">${gitter}</div>
    <div class="reihe">${s}</div></div><div></div><div class="x">${x}</div></div>${fehlt ? `<div class="leer klein">${schutz(fehlt)}</div>` : ""}`;
}

// Kopfzeile, Anzeige ohne Aufnahme (26.10.: Logo, Uhr, Datum, Wetter, Muellkalender, Bahn). Muell und
// Bahn liest die Karte selbst aus hass.states, FOXhome zeichnet sie nicht auf. Seit 0.18.85 (Stufe 5d) sind beide
// Zusaetze und stehen nur, wenn die Konfiguration sie nennt: muell als Liste [Entitaet, Wort, Farbe] je Tonne, bahn als Sensor der
// Abfahrten, dazu wahlweise bahn_zeit, ein Schalter: die Bahn steht dann nur, solange er an ist.
// Das FOXhome-Querlogo des Betreibers fuer die Kopfzeile (26.10.; Original in FOXcore/logos/FOXhome_quer.png).
const KOPF_LOGO = "FOXhome.webp";

const ortsdatum = (zone, t) => { const q = zeitteile(zone, t); return `${q.year}-${zwei(q.month)}-${zwei(q.day)}`; };
const tageZwischen = (a, b) => Math.round((Date.UTC(...b.split("-").map((x, i) => Number(x) - (i === 1 ? 1 : 0)))
  - Date.UTC(...a.split("-").map((x, i) => Number(x) - (i === 1 ? 1 : 0)))) / 86400000);

// Tag und Uhrzeit eines Zeitpunkts in Ortszeit, als Paar: heute ["", "16:17"], morgen ["morgen", "16:17"], spaeter mit dem
// Wochentag ["Mi", "16:17"]. Gezaehlt wird der Kalendertag der Anlage, nicht der Abstand in Stunden (wie _foxplugsTag der
// Zentrale: 23:50 heute und 00:10 morgen sind zwei Tage).
export function tagUndUhr(zone, wert, jetzt) {
  const tage = tageZwischen(ortsdatum(zone, jetzt), ortsdatum(zone, new Date(wert)));
  const uhr = zeitText(zone, wert, false);
  if (tage <= 0) return ["", uhr];
  if (tage === 1) return ["morgen", uhr];
  return [WOCHENTAG[new Date(Date.UTC(...ortsdatum(zone, new Date(wert)).split("-").map((x, i) => Number(x) - (i === 1 ? 1 : 0)))).getUTCDay()], uhr];
}

// Startzeit eines geplanten Geraets in Ortszeit: heute nur die Uhrzeit, morgen mit "morgen", spaeter mit dem Wochentag.
export function startText(zone, start, jetzt) {
  return tagUndUhr(zone, start, jetzt).filter(Boolean).join(" ");
}

// Wann ein Messwert entstand, in Ortszeit: heute nur die Uhrzeit, gestern mit "gestern", frueher mit Wochentag und Datum.
export function messzeitText(zone, wert, jetzt) {
  const t = ms(wert);
  if (t === null) return null;
  const tage = tageZwischen(ortsdatum(zone, new Date(t)), ortsdatum(zone, jetzt));
  const uhr = zeitText(zone, t, false);
  return tage <= 0 ? uhr : tage === 1 ? `gestern ${uhr}` : zeitText(zone, t, true);
}

// Die naechste Abholung je Tonne ab heute (Ortsdatum), frueheste zuerst. Die Termine stehen als Attribute "JJJJ-MM-TT". Seit 0.18.85
// nur die Tonnen der Liste (muell der Konfiguration); ohne Liste keine.
export function muellTermine(hass, zone, jetzt, liste) {
  const heute = ortsdatum(zone, jetzt);
  const aus = [];
  for (const eintrag of Array.isArray(liste) ? liste : []) {
    if (!Array.isArray(eintrag)) continue;
    const [id, wort, farbe] = eintrag;
    const z = hass && hass.states && hass.states[id];
    if (!z || !z.attributes) continue;
    const tage = Object.keys(z.attributes).filter((k) => /^\d{4}-\d{2}-\d{2}$/.test(k) && k >= heute).sort();
    if (tage.length) aus.push({ id, wort, farbe, datum: tage[0], inTagen: tageZwischen(heute, tage[0]) });
  }
  return aus.sort((a, b) => a.datum.localeCompare(b.datum));
}

export function abholWort(t) {
  if (t.inTagen === 0) return "heute";
  if (t.inTagen === 1) return "morgen";
  const [j, m, d] = t.datum.split("-").map(Number);
  const tag = WOCHENTAG[new Date(Date.UTC(j, m - 1, d)).getUTCDay()];
  return t.inTagen < 7 ? tag : `${tag} ${zwei(d)}.${zwei(m)}.`;
}

// Die naechsten Abfahrten aus dem DB Infoscreen, ohne die schon gefahrenen (eine Minute Kulanz).
export function bahnAbfahrten(hass, jetzt, id) {
  const z = hass && hass.states && hass.states[id];
  const liste = z && z.attributes && Array.isArray(z.attributes.next_departures) ? z.attributes.next_departures : [];
  const ab = jetzt.getTime() - 60000;
  return liste.filter((a) => a && (rohZahl(a.departure_timestamp) === null || rohZahl(a.departure_timestamp) * 1000 >= ab)).map((a) => ({
    zug: String(a.train || "").replace(/^S\s+/, ""), zeit: text(a.departure_current) || text(a.scheduledDeparture) || STRICH,
    spaet: rohZahl(a.delayDeparture ?? a.delay) || 0, faellt: Boolean(a.is_cancelled || a.isCancelled), ziel: text(a.destination) || "",
  }));
}

// Energiefluss seit 0.18.31 (14.11.: links oben Solar, oben in der Mitte die Anlage, Mitte links Netz, rechts das Haus
// und darunter das Auto, die Kabel bewegt wie beim Laden in FOXcar). Die Anlage ist Wechselrichter und Speicher in einem; was sie abgibt, ist Solar
// plus Speicher (positiv: ins Haus, negativ: sie laedt aus dem Netz). Seit 0.18.34 ist das Haus der Knoten in der Mitte, das Auto steht
// rechts daneben (15.11.: das Haus als Knotenpunkt in der Mitte, das Auto an seiner
// bisherigen Stelle; alles laeuft ueber das Haus, und die Ansicht wird kompakter):
// zwei Reihen statt drei, der Verteilpunkt entfaellt. Im Haus treffen Anlage, Netz und Auto zusammen; sein Kasten
// zeigt den Verbrauch ohne die Wallbox. Auf jedem Kabel, das Strom fuehrt, laeuft ein Licht wie das Lauflicht im Ladebalken von FOXcar
// in Flussrichtung (seit 0.18.36 im Kabel selbst, .kabel.an::after);
// seine Farbe sagt, woher der Strom kommt (14.11.: gelb fuer Sonne direkt, gruen fuer Sonne und Akku, blau fuer Akku allein,
// rot fuer das Netz):
// gelb nur Sonne, gruen Sonne und Speicher, blau nur Speicher, rot das Netz. Das Kabel von Solar zur Anlage ist immer gelb; was die Anlage
// abgibt, hat die Farbe ihrer Mischung (ein Anteil unter 5 % zaehlt nicht mit, so flackert sie nicht); Haus, Auto und die Einspeisung
// bekommen die Farbe dessen, was gerade ueberwiegt (Netzbezug gegen die Abgabe der Anlage). Ohne Wert oder bei 0 ruht ein Kabel.
// Kleine Netzleistungen ruhen (seit 0.18.62, 27.11.; vorher zeigte der Fluss etwa 1 W Einspeisung).
// Wie FOXcore (Bezug erst ueber 20 W, Einspeisung erst unter -20 W, dazwischen "ausgeglichen"): bis
// NETZ_RUHE_W in beide Richtungen ruht das Kabel des Netzes, ohne Farbe und ohne Bezug oder Einspeisung, im Fluss, im kleinen Fluss und im
// Feld Netz der Spalte FOXsun; die Zahl bleibt stehen. Gerechnet wird damit nur die Anzeige, Verlaeufe und Zaehler bleiben, wie sie sind.
export const NETZ_RUHE_W = 20;
export const netzRuhig = (w) => (typeof w === "number" && Number.isFinite(w) && Math.abs(w) <= NETZ_RUHE_W ? 0 : w);
export function flussWege(w) {
  const z = (x) => (typeof x === "number" && Number.isFinite(x) ? x : null);
  const sonne = z(w.sonne_w), speicher = z(w.speicher_w), netz = z(netzRuhig(w.netz_w)), auto = z(w.wallbox_w);
  const haus = z(ohneWallbox(w.haus_w, w.wallbox_w));
  const anlage = sonne === null && speicher === null ? null : (sonne || 0) + (speicher || 0);
  const ausSpeicher = speicher !== null && speicher > 0 ? speicher : 0;
  const mischung = anlage === null || anlage <= 0 ? "netz" : ausSpeicher < 0.05 * anlage ? "sonne" : anlage - ausSpeicher < 0.05 * anlage ? "speicher" : "gemischt";
  const ausNetz = netz !== null && netz > 0 ? netz : 0, ausAnlage = anlage !== null && anlage > 0 ? anlage : 0;
  const verbraucher = ausNetz > ausAnlage ? "netz" : mischung;
  const weg = (wert, vor, zurueck) => (wert === null || wert === 0 ? null : wert > 0 ? { richtung: "vor", farbe: vor }
    : zurueck ? { richtung: "zurueck", farbe: zurueck } : null);
  return { sonne: weg(sonne, "sonne", null), anlage: weg(anlage, mischung, "netz"), netz: weg(netz, "netz", mischung),
    haus: weg(haus, verbraucher, null), auto: weg(auto, verbraucher, null), anlage_w: anlage, mischung };
}
// Die Leistung je String (seit 0.18.37, 15.11.: was jeder String gerade erzeugt).
// Welche Sensoren zu welchem String gehoeren, steht in der Konfiguration der
// Karte, nicht im Code (strings: je name, farbe und sensoren): seit 07.12.2026 je Zendure-Geraet seine ganze Solarleistung (bis dahin
// die vier Eingaenge; der 800 Pro meldet kleine Leistung nicht je Eingang), mit der GoodWe ESA nur ihre Strings. Gelesen wird direkt
// aus hass.states, nicht ueber den Katalog (wie Muell und Bahn; der Entwurf sagte es so). Ein String ist die
// Summe seiner Sensoren in W (kW wird umgerechnet, ohne Einheit gilt W); meldet einer nichts Gueltiges oder fehlt er, steht der Strich,
// keine Teilsumme. Die Farbe ist die der Flaeche in der Prognose (aus der Konfiguration; ohne gueltige die Ersatzfarbe der Flaechen).
export function stringsWerte(hass, liste) {
  if (!Array.isArray(liste)) return [];
  return liste.filter((s) => s && typeof s === "object" && Array.isArray(s.sensoren) && s.sensoren.length).map((s, i) => {
    let w = 0;
    for (const id of s.sensoren) {
      const st = hass && hass.states ? hass.states[id] : null;
      const v = st ? zahl(st.state, st.attributes, { einheit: "W", einheit_ohne_angabe: "W" }) : null;
      if (v === null) { w = null; break; }
      w += v;
    }
    return { name: text(s.name) || `String ${i + 1}`, farbe: /^#[0-9a-fA-F]{3,8}$/.test(String(s.farbe || "")) ? s.farbe : FLAECHENFARBEN[i % FLAECHENFARBEN.length], w };
  });
}
// Seit 0.18.86 (Stufe 5e) nennt fk, was aus der Konfiguration kommt (_flussArt): das Bild der Anlage (anlage, sonst ein gezeichneter
// Kasten) und das Zeichen des Autos (auto, autoSymbol).
function fluss(w, strings = [], fk = {}) {
  const wege = flussWege(w);
  const anlage = (fk && fk.anlage) || "", autoZeichen = (fk && fk.auto) || "auto";
  const kabel = (name, teil, art) => { const x = wege[name];
    return `<i class="kabel ${art} k-${teil}${x ? ` an ${x.richtung} f-${x.farbe}` : " ruht"}" data-kabel="${name}" data-richtung="${x ? x.richtung : "ruht"}"></i>`; };
  const nr = netzRuhig(w.netz_w);
  const netzKlasse = nr > 0 ? "rot" : nr < 0 ? "gruen" : "";
  const netzWort = nr > 0 ? "Bezug" : nr < 0 ? "Einspeisung" : typeof w.netz_w === "number" && Number.isFinite(w.netz_w) ? "ausgeglichen" : "";
  const speicherWort = w.speicher_w > 0 ? `gibt ${leistung(w.speicher_w)}` : w.speicher_w < 0 ? `lädt ${leistung(-w.speicher_w)}` : w.speicher_w === 0 ? "ruht" : "";
  const inhalt = w.speicher_inhalt_kwh === null || w.speicher_inhalt_kwh === undefined ? STRICH : komma(w.speicher_inhalt_kwh, 2);
  const socDa = typeof w.speicher_soc === "number" && Number.isFinite(w.speicher_soc);
  const soc = socDa ? Math.max(0, Math.min(100, w.speicher_soc)) : 0;
  const kasten = (name, symbol, titel, wert, neben = "", klasse = "") =>
    `<div class="knoten ${name}">${ic(symbol)}<div><small>${schutz(titel)}</small><b class="${klasse}">${schutz(wert)}</b>${neben ? `<em>${schutz(neben)}</em>` : ""}</div></div>`;
  const laedt = w.wallbox_w > 0, art = ladeart(w);
  const a = wege.anlage_w;
  // Die Lichter laufen seit 0.18.36 im Kabel selbst (CSS .kabel.an::after, Richtung an der Klasse vor/zurueck), wie das Lauflicht im
  // Ladebalken von FOXcar; bis 0.18.35 waren es drei Striche als SVG-Pfade ueber dem Feld.
  // Der Speicher seit 0.18.62 als Ring mit dem Ladestand, daneben was er tut und der Inhalt; der Kasten endet nach seinem Inhalt (27.11.: vorher
  // ueberwog er das Bild; gebaut ist die zweite von zwei Varianten). Bis 0.18.61 reichte er von der Anlage bis zum rechten Rand,
  // mit der Prozentzahl gross, dem Zustand daneben, einem Balken und dem Inhalt. Der Bogen fehlt, solange kein Ladestand da ist oder er 0
  // ist (mit runden Enden zeichnete ein leerer Bogen einen Punkt); der Umfang des Rings ist 2 * PI * 20 = 125,66.
  return `<div class="flussfeld">
    ${kabel("sonne", "sonne", "h")}${kabel("anlage", "anlage", "v")}${kabel("netz", "netz", "h")}${kabel("auto", "auto", "h")}
    <div class="geraet${anlage ? " bild" : ""}" title="Anlage"${anlage ? ` style="--anlage:url('${schutz(anlage)}')"` : ""}></div>
    ${strings.length ? `<div class="knoten sonne mit-strings">${ic("sonne")}<div><small>Solar</small><b class="akzent">${schutz(leistung(w.sonne_w))}</b><span class="strings">${strings.map((s) => `<i style="--f: ${s.farbe}">${schutz(s.name)} <b>${schutz(leistung(s.w))}</b></i>`).join("")}</span></div></div>`
      : kasten("sonne", "sonne", "Solar", leistung(w.sonne_w), "", "akzent")}
    <div class="knoten anlage ring"><svg class="socring" viewBox="0 0 48 48" role="img" aria-label="Ladestand ${schutz(prozent(w.speicher_soc))}"><circle class="sgrund" cx="24" cy="24" r="20"/>${socDa && soc > 0 ? `<circle class="sbogen" cx="24" cy="24" r="20" stroke-dasharray="${(soc / 100 * 125.66).toFixed(1)} 125.66" transform="rotate(-90 24 24)"/>` : ""}<text x="24" y="28.5" text-anchor="middle">${socDa ? `${Math.round(w.speicher_soc)}<tspan dx="1" class="spro">%</tspan>` : STRICH}</text></svg><div><small>Speicher</small><b class="blau">${schutz(speicherWort || STRICH)}</b><em>${schutz(`${inhalt} / ${kwh(w.speicher_kapazitaet_kwh, 1)}`)}</em></div></div>
    ${kasten("netz", "netz", "Netz", leistung(betrag(w.netz_w)), netzWort, netzKlasse)}
    ${kasten("haus", "haus", "Haus", leistung(ohneWallbox(w.haus_w, w.wallbox_w)), "", "akzent")}
    ${kasten("auto", autoZeichen, "Auto", laedt ? leistung(w.wallbox_w) : wallboxWort(w) || STRICH, laedt ? wallboxWort(w) || "lädt" : "", !laedt ? "" : art === null || art === "laedt" ? "gruen" : art === "heizt" ? "orange" : "")}
    ${a !== null && a !== 0 ? `<span class="flusspille f-${wege.mischung}">${schutz(leistung(Math.abs(a)))}</span>` : ""}
  </div>`;
}

function ring(teile, mitte, wort) {
  const gesamt = teile.reduce((s, t) => s + t.n, 0);
  const r = 34;
  const umfang = 2 * Math.PI * r;
  let versatz = 0;
  const boegen = teile.filter((t) => t.n > 0).map((t) => {
    const laenge = (t.n / gesamt) * umfang;
    const bogen = `<circle r="${r}" class="bogen ${t.klasse}" stroke-dasharray="${laenge.toFixed(2)} ${(umfang - laenge).toFixed(2)}" stroke-dashoffset="${(-versatz).toFixed(2)}"/>`;
    versatz += laenge;
    return bogen;
  }).join("");
  return `<svg class="ring" viewBox="-45 -45 90 90" role="img" aria-label="Gerätestatus"><circle r="${r}" class="grund"/>${boegen}
    <text class="ringzahl" y="5" text-anchor="middle">${schutz(mitte)}</text><text class="ringwort" y="19" text-anchor="middle">${schutz(wort)}</text></svg>`;
}

// Neu zeichnen, ohne zu ersetzen: der neue Inhalt wird gegen den stehenden abgeglichen. Gleiche Knoten bleiben dieselben
// Objekte (Karte, Kopfbild, Leiste, Kacheln, Leitungen), nur Texte und Attribute wechseln; nur wo sich die Bauart aendert,
// kommt ein neuer Knoten. Bis 0.3.1 ersetzte jeder neue Wert den ganzen Baum, und die Seite schob beim Anschauen nach oben
// (25.10.2026; FOXcore hatte
// denselben Befund vom Handy). Jede neue ha-card laesst ausserdem card-mod das Theme von vorn anlegen.
export function abgleichen(stehend, neu) {
  const alte = [...stehend.childNodes];
  const neue = [...neu.childNodes];
  neue.forEach((n, i) => {
    const a = alte[i];
    if (!a) stehend.appendChild(n);
    else if (a.nodeType !== n.nodeType || a.nodeName !== n.nodeName) stehend.replaceChild(n, a);
    else if (a.nodeType === Node.ELEMENT_NODE) {
      for (const { name } of [...a.attributes]) if (!n.hasAttribute(name)) a.removeAttribute(name);
      for (const { name, value } of n.attributes) if (a.getAttribute(name) !== value) a.setAttribute(name, value);
      // Was data-eigen traegt, fuellt die Karte selbst (seit 0.11.2 das Livebild im Fenster Kameras): sein Inhalt bleibt stehen.
      if (!a.hasAttribute("data-eigen")) abgleichen(a, n);
    } else if (a.nodeValue !== n.nodeValue) a.nodeValue = n.nodeValue;
  });
  for (const a of alte.slice(neue.length)) stehend.removeChild(a);
}

// Das Wandtablet (seit 0.8.3, 26.10.: zwei mal zwei, dafuer groesser): alles waechst (CSS zoom), die Seiten und Popups
// mit; die Karte ist dann innen schmaler als 1180 px, und die Uebersicht steht zwei mal zwei.
// Erkannt seit 0.8.4 am Vollbild-Zusatz der Startadresse (?wp_enabled=true, den WallPanel liest), nicht mehr an der Groesse
// des Bildschirms: 0.8.3 wartete auf 1800 x 1100 px, das Tablet hat zwar 1920 x 1200 Bildpunkte, Android rechnet aber mit
// rund 1,14 je px, und der Browser sieht rund 1680 x 1050 (vermessen am Bild vom 27.10.).
// Der Zoom fuellt den Bildschirm: innen bleibt WAND_FLAECHE, darin passt die Uebersicht auch mit der Bahn ohne Rollen
// (1920 x 1200 ergibt 1,6, 1680 x 1050 ergibt 1,4). Reicht der Bildschirm dafuer nicht (Zoom unter 1: kleines Tablet,
// hochkant), bleibt die gewohnte Ansicht. Handy und Mac haben den Zusatz nicht und bleiben, wie sie sind. Geprueft wird bei
// jedem Zeichnen (HA meldet sich alle paar Sekunden, die Uhr alle 20 s): ein gedrehtes Tablet stellt sich binnen Sekunden um.
export const WAND_FLAECHE = { breite: 1200, hoehe: 750 };
export function wandZoom(suche, breite, hoehe) {
  if (new URLSearchParams(String(suche || "")).get("wp_enabled") !== "true") return 0;
  const z = Math.floor(Math.min(breite / WAND_FLAECHE.breite, hoehe / WAND_FLAECHE.hoehe) * 1000 + 1e-9) / 1000;
  return z >= 1 ? z : 0;
}
// Woher die Karte Adresse und Fenster nimmt; der Pruefstand stellt hier das Wandtablet nach (im Rahmen der Mutationen ist die
// Adresse leer).
export const wandQuelle = {
  suche: () => (typeof location === "undefined" ? "" : location.search),
  breite: () => (typeof innerWidth === "number" ? innerWidth : 0),
  hoehe: () => (typeof innerHeight === "number" ? innerHeight : 0),
};
export function wandTablet() {
  return wandZoom(wandQuelle.suche(), wandQuelle.breite(), wandQuelle.hoehe());
}
// Die Wand aus zwei iPads (seit 0.14.0, 04.11.: zwei iPads hochkant nebeneinander statt eines grossen Tablets,
// die Bereiche nach Thema geteilt): jedes iPad
// zeigt eine Haelfte, links FOXsun und FOXcar, rechts FOXdev und Haus, je mit seiner Haelfte der Kopfleiste und nur seinen Seiten
// in der Seitenwahl. Erkannt an der Konfiguration (wand: links | rechts), nicht an der Adresse: die HA-App oeffnet im Kiosk-Modus
// nur ein Dashboard, ohne Zusatz. Hochkant sieht ein iPad 810 x 1080 px; innen bleibt WAND_HAELFTE, der Zoom ist dort 1,35 (am
// XXL-Tablet 1,4; das iPad hat feinere Punkte, ein Entwurfs-Pixel wird dort 2,4 % groesser). Unter Zoom 1 (Handy, kleines
// Fenster) bleibt die Haelfte ohne Zoom.
// In der zweiten Fassung des Entwurfs (04.11.: die kleinere Variante, ohne Scrollen):
// die Seite eines Bereichs steht ueber beide iPads, links ihr erster, rechts ihr zweiter Teil (_teile). Beide iPads wechseln
// zusammen: die Seite der Wand steht im Helfer WAND_HELFER (JSON mit Seite und Sekunden), den beide lesen und schreiben. Die
// Seitenwahl ist eine Leiste ueber beide iPads: links Uebersicht, FOXsun und FOXcar, rechts FOXdev und Haus.
export const WAND_HAELFTE = { breite: 600, hoehe: 800 };
// Seit 0.18.85 (Stufe 5d) ohne die Zusaetze: FOXmusic und FOXcook stehen an der Wand nur, wenn seiten sie nennt.
export const WAND_SEITEN = { links: ["uebersicht", "sun", "car"], rechts: ["dev", "haus"] };
// Seit 0.18.85 (Stufe 5d; Abschnitt 5, Punkte 4 und 5 der Gliederung): die Seiten der Leiste und die Bereiche der Uebersicht. FOXmusic
// und FOXcook sind Zusaetze (SEITEN_ZUSATZ) und stehen nur, wenn die Konfiguration sie in seiten nennt; seiten legt auch die
// Reihenfolge der Leiste fest (unbekannte Kennungen fallen weg). Ohne seiten die Grundseiten, an der Wand die ihrer Haelfte.
export const SEITEN_ZUSATZ = ["musik", "cook"];
export function seitenWahl(config) {
  if (config && Array.isArray(config.seiten)) return [...new Set(config.seiten.filter((id) => SEITEN.some(([s]) => s === id)))];
  const h = wandHaelfte(config);
  return (h ? WAND_SEITEN[h] : SEITEN.map(([id]) => id)).filter((id) => !SEITEN_ZUSATZ.includes(id));
}
// Seiten nach Teilen: Nennt FOXhomes Teileliste die Teile (teile, seit Stufe 5d), steht FOXsun nur mit Sonne oder Speicher, FOXcar nur
// mit Auto oder Wallbox und FOXdev nur mit mindestens einem Geraet; Uebersicht, Haus und die Zusaetze immer. Ohne Antwort, ohne teile
// oder ohne Zahl fuer eine Art gilt die Seite als da (wie bis 0.18.84).
export const SEITEN_TEILE = { sun: ["sonne", "speicher"], car: ["auto", "wallbox"], dev: ["geraet"] };
export function seiteDa(hass, id) {
  const a = teileliste(hass);
  const zahl = a && a.teile && typeof a.teile === "object" ? a.teile : null;
  if (!zahl || !SEITEN_TEILE[id]) return true;
  return SEITEN_TEILE[id].some((art) => { const n = Number(zahl[art]); return !Number.isFinite(n) || n > 0; });
}
export const WAND_HELFER = "input_text.foxhome_wand";
// Ansichten einer Seite an der Wand (seit 0.18.29, Feld a im Helfer): auf FOXsun der ganze PV-Plan ueber beide iPads (_planWand).
export const WAND_ANSICHTEN = { sun: ["plan"] };
// Die Groesse einer Seite an der Wand: so gross wie moeglich, hoechstens wie die Uebersicht (1,35), aber so, dass beide Haelften
// ohne Rollen passen (_einpassen); kleiner als 0,6 wird nichts.
export const WAND_SKALA = { min: 0.6, max: 1.35 };
// Seit 0.18.3 (05.11.: an der Wand kleiner, ohne Kopfzeile und Symbol von FOXcook):
// FOXcook steht an der Wand hoechstens in wand_skala_koch (Vorgabe
// WAND_SKALA_KOCH, etwa 15 % kleiner als die anderen Seiten). FOXcook bekommt so rund 704 px Breite und nimmt seine breite Ansicht (ab
// 650 px). Ein Wert ausserhalb von WAND_SKALA zaehlt nicht. Die Kopfzeile von FOXcook blendet FOXcook selbst aus (FOXcook-Chat).
export const WAND_SKALA_KOCH = 1.15;
export function wandSkalaMax(config, teil) {
  if (teil !== "cook") return WAND_SKALA.max;
  const roh = Number(config && config.wand_skala_koch);
  return Number.isFinite(roh) && roh >= WAND_SKALA.min && roh <= WAND_SKALA.max ? roh : WAND_SKALA_KOCH;
}
// Beruehren haelt eine offene Seite offen: der Stand im Helfer wird dabei hoechstens alle 15 s erneuert.
export const WAND_FRISCH_MS = 15000;
const WAND_LOGO = { sun: ["FOXsun.webp", "FOXsun"], car: ["FOXcar.webp", "FOXcar"], dev: ["FOXdev.webp", "FOXdev"], musik: ["FOXmusic.webp", "FOXmusic"],
  cook: ["FOXcook.webp", "FOXcook"] };
// Der Stand der Wand aus dem Helfer ({"s": Seite, "t": Sekunden}): leer, kaputt oder eine unbekannte Seite heisst Uebersicht; eine
// Seite, die laenger als rueckkehr ms nicht erneuert wurde, ebenfalls (abgelaufen). Seit 0.18.0 darf rueckkehr eine Funktion der Seite
// sein (FOXcook bleibt laenger offen).
export function wandStand(roh, jetztMs, rueckkehr) {
  let j = null;
  try {
    j = roh ? JSON.parse(String(roh)) : null;
  } catch (_) {
    j = null;
  }
  const gilt = Boolean(j && typeof j === "object" && SEITEN.some(([id]) => id === j.s));
  const t = gilt && Number.isFinite(Number(j.t)) ? Number(j.t) * 1000 : 0;
  const s = gilt ? j.s : "uebersicht";
  const grenze = typeof rueckkehr === "function" ? rueckkehr(s) : rueckkehr;
  const abgelaufen = s !== "uebersicht" && grenze > 0 && jetztMs - t > grenze;
  // Seit dem seit 0.15.0 dazu der Zeitraum des Rueckblicks (z, v), damit beide iPads denselben zeigen.
  const z = gilt && !abgelaufen && ZEITRAEUME.includes(j.z) ? j.z : null;
  const v = z && Number.isFinite(Number(j.v)) ? Math.max(0, Math.min(240, Math.floor(Number(j.v)))) : 0;
  // Seit 0.18.29 dazu eine Ansicht der Seite (a, nur aus WAND_ANSICHTEN), damit beide iPads dieselbe zeigen; abgelaufen faellt sie mit.
  const a = gilt && !abgelaufen && (WAND_ANSICHTEN[s] || []).includes(j.a) ? j.a : null;
  return { s: abgelaufen ? "uebersicht" : s, t, abgelaufen, z, v, a };
}
// Die Zeilen des Fahrtenbuchs, gekuerzt auf max (seit 0.18.21): oben die laufende und die wartende Fahrt, dann ganze Tage (im Monat
// und im Jahr ganze Zeilen), solange sie passen; passt nicht einmal der erste Tag ganz, sein Anfang. Eine Kopfzeile steht nie allein
// am Ende. Jede Zeile ist { art: "live" | "kopf" | "fahrt", gruppe, titel, html }.
export function fahrtenKuerzen(zeilen, max) {
  if (zeilen.length <= max) return zeilen;
  const live = zeilen.filter((z) => z.art === "live").slice(0, max);
  const gruppen = [];
  for (const z of zeilen) {
    if (z.art === "live") continue;
    const g = gruppen[gruppen.length - 1];
    if (g && g.k === z.gruppe) g.z.push(z);
    else gruppen.push({ k: z.gruppe, z: [z] });
  }
  let aus = [...live];
  for (const g of gruppen) {
    if (aus.length + g.z.length > max) break;
    aus = aus.concat(g.z);
  }
  if (aus.length === live.length && gruppen.length) aus = aus.concat(gruppen[0].z.slice(0, max - live.length));
  while (aus.length && aus[aus.length - 1].art === "kopf") aus = aus.slice(0, -1);
  return aus;
}
export function wandHaelfte(config) {
  const h = config && config.wand;
  return h === "links" || h === "rechts" ? h : "";
}
export function haelftenZoom(breite, hoehe) {
  const z = Math.floor(Math.min(breite / WAND_HAELFTE.breite, hoehe / WAND_HAELFTE.hoehe) * 1000 + 1e-9) / 1000;
  return z < 1 ? 0 : z;
}
// Klasse und Zoom fuer die oberste Karte und die Popups (karte: die Karte selbst oder die, die das Popup oeffnete). In der Haelfte
// traegt die Karte dazu die Hoehe des Bildschirms im eigenen Mass (--wand-hoehe), damit die Uebersicht ihn bis unten fuellt.
function wandMerkmale(karte) {
  const cfg = (karte && karte._config) || {};
  const h = wandHaelfte(cfg);
  if (h) {
    const z = haelftenZoom(wandQuelle.breite(), wandQuelle.hoehe());
    const hoehe = Math.floor(wandQuelle.hoehe() / (z || 1));
    // Dazu seit 0.14.1 die Breite im eigenen Mass (--wand-breite): WebKit (die HA-App auf dem iPad) misst einen Container unter dem
    // Zoom sonst mit der vergroesserten Breite, 810 statt 600 px, und die Regeln fuer schmale Flaechen greifen nicht (siehe
    // ha-card.fh.haelfte.wand).
    const breite = Math.floor(wandQuelle.breite() / (z || 1));
    return { klasse: ` haelfte haelfte-${h}${z ? " wand" : ""}`, stil: ` style="${z ? `--wand-zoom: ${z}; --wand-breite: ${breite}px; ` : ""}--wand-hoehe: ${hoehe}px"`, zoom: z };
  }
  const z = wandTablet();
  return z ? { klasse: " wand", stil: ` style="--wand-zoom: ${z}"`, zoom: z } : { klasse: "", stil: "", zoom: 0 };
}
// Nach rueckkehr_s ohne Beruehrung zeigt die Wand wieder die Uebersicht. Wie popup_zeitlimit_s: Vorgabe 120 s, 0 und weniger heisst aus.
export function rueckkehrMs(config) {
  const roh = config ? config.rueckkehr_s : undefined;
  if (roh === undefined || roh === null || roh === "") return 120000;
  const s = Number(roh);
  if (!Number.isFinite(s)) return 120000;
  return s > 0 ? Math.round(s * 1000) : 0;
}
// Auf FOXcook erst nach rueckkehr_koch_s (seit 0.18.0; Vorgabe 4 h, 0 und weniger heisst nie): Kochen dauert, und die Timer von FOXcook
// klingeln nur, solange es offen ist. Beruehrungen in FOXcook zaehlen mit (foxhome-beruehrt).
export function rueckkehrKochMs(config) {
  const roh = config ? config.rueckkehr_koch_s : undefined;
  if (roh === undefined || roh === null || roh === "") return 14400000;
  const s = Number(roh);
  if (!Number.isFinite(s)) return 14400000;
  return s > 0 ? Math.round(s * 1000) : 0;
}

const STIL = `
:host { display: block; }
ha-card.fh { display: block; container: fh / inline-size; }
ha-card.fh.wand { zoom: var(--wand-zoom); }
.fh { --tief: #040915; --rand: rgba(96, 150, 255, .17); --text: #f1f5fb; --leise: #8d9fbc; --akzent: #ff9424; --hell: #ffc463;
      --gruen: #39d98a; --rot: #ff5b4d; --blau: #2ab8ff; --gelb: #ffd166; --an: #ff9424; --orange: #ff9424;
      --glanz: color-mix(in srgb, var(--akzent) 45%, transparent);
      position: relative; color: var(--text); box-sizing: border-box; max-width: 1680px; margin: 0 auto;
      background: none; border: 0; border-radius: 0; box-shadow: none; padding: 0;
      font-family: "Inter", "SF Pro Display", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; -webkit-font-smoothing: antialiased; }
.rahmen { position: relative; overflow: hidden; border-radius: 22px; padding: 14px; box-sizing: border-box;
          background: radial-gradient(120% 60% at 0% 0%, color-mix(in srgb, var(--akzent) 10%, #0c1832) 0%, var(--tief) 60%), var(--tief);
          border: 1px solid color-mix(in srgb, var(--akzent) 40%, transparent);
          box-shadow: 0 0 0 1px rgba(0,0,0,.35), 0 0 28px color-mix(in srgb, var(--akzent) 18%, transparent), inset 0 1px 0 rgba(255,255,255,.05); }
.fh.sun { --akzent: #ff9424; --hell: #ffc463; }
.fh.car { --akzent: #ff5a36; --hell: #ff9d80; }
.fh.dev { --akzent: #22c7ff; --hell: #8be4ff; }
.fh.haus { --akzent: #b48cff; --hell: #dccbff; }
.fh.tuer { --akzent: #4ade80; --hell: #bbf7d0; }
/* Die Haustuer (seit 0.18.61): oben Name und die Wahl live / letztes Klingeln, darunter das Bild 4:3 ueber die ganze Breite. */
.fh.tuer .tuer { border-radius: 18px; overflow: hidden; border: 1px solid color-mix(in srgb, var(--akzent) 32%, var(--rand));
  background: linear-gradient(160deg, #12203f, #060c19); }
.tuerkopf { display: flex; align-items: center; gap: 10px; padding: 10px 12px; }
.tuerkopf > .ic { width: 22px; height: 22px; color: var(--hell); flex: none; }
.tuername { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.tuerkopf b { font-size: 1.05rem; font-weight: 750; }
.tuerkopf small { color: var(--leise); font-size: .75rem; }
.tuerwahl { flex: none; display: flex; gap: 6px; }
.tuerwahl button { min-height: 40px; padding: 0 12px; border-radius: 12px; border: 1px solid rgba(96,150,255,.22); background: rgba(10,20,40,.72);
  font-size: .8rem; font-weight: 650; }
.tuerwahl button[aria-pressed="true"] { border-color: color-mix(in srgb, var(--akzent) 75%, transparent);
  background: color-mix(in srgb, var(--akzent) 16%, rgba(10,20,40,.72)); box-shadow: 0 0 12px color-mix(in srgb, var(--akzent) 28%, transparent); }
.tuerbild { position: relative; aspect-ratio: 4 / 3; background: #05080f; }
.tuerbild > img, .tuerbild > .tuerlive { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; display: block; }
.tuerkein, .tuerlive > .pkeinbild { position: absolute; inset: 0; display: grid; place-items: center; color: var(--leise); font-size: .85rem; }
.fh.musik { --akzent: #ff4fa3; --hell: #ffaad3; }
.fh.cook { --akzent: #5fd068; --hell: #b9f2bf; }
.modulkopf .titel.gross { padding: 4px 4px 2px; gap: 12px; }
.modulkopf .titel.gross .ic { width: 38px; height: 38px; }
.modulkopf .titel.gross b { font-size: 2rem; }
.modulkopf .titel.gross span { font-size: .86rem; }
.held .unter.warnung { color: var(--rot); font-weight: 650; }
.ic.heizt, .ic.an { color: var(--an); } .ic.leuchtet { color: var(--gelb); } .ic.offen { color: var(--rot); }
.eckwert { position: absolute; top: 14px; right: 14px; z-index: 1; display: flex; align-items: center; gap: 7px; padding: 6px 10px 6px 8px; border-radius: 12px;
           background: rgba(6,12,26,.72); border: 1px solid var(--rand); backdrop-filter: blur(4px); }
.eckwert .ic { width: 18px; height: 18px; color: var(--hell); }
.eckwert .ic.online { color: var(--gruen); } .eckwert .ic.offline { color: var(--rot); }
.eckwert b { display: block; font-size: .9rem; line-height: 1.15; white-space: nowrap; }
.eckwert span { display: block; color: var(--leise); font-size: .62rem; }
.zeile.offen b, .zeile.offen .ic { color: var(--rot); }
/* Laden und Ladeziel im Bild der Seite FOXcar (seit 0.15.0): unter den Kacheln, mit dunklem, unscharfem Grund wie sie. */
.autodetails { position: relative; display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 1fr); gap: 8px; margin-top: 10px; }
.autodetails.ohneziel { grid-template-columns: minmax(0, 1fr); }
.adfeld { min-width: 0; padding: 10px 12px; border-radius: 14px; border: 1px solid rgba(96,150,255,.14); background: rgba(5,11,24,.66); backdrop-filter: blur(4px); }
.adfeld.an { border-color: color-mix(in srgb, var(--gruen) 55%, transparent); }
.adfeld.warm { border-color: color-mix(in srgb, var(--orange) 55%, transparent); }
.adkopf { display: flex; align-items: center; gap: 8px; min-width: 0; }
.adkopf .ic { width: 18px; height: 18px; color: var(--hell); flex: none; }
.adkopf b { font-size: .9rem; font-weight: 700; }
.adkopf .zustand { margin-top: 0; }
.adkopf small { margin-left: auto; color: var(--leise); font-size: .7rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.adfeld .minis { margin-top: 8px; gap: 6px; }
.adfeld .mini { padding: 7px 8px; }
.adfeld .mini b { font-size: .95rem; }
.adfuss { display: block; margin-top: 6px; color: var(--leise); font-size: .72rem; }
/* Seit der letzten Ladung und wie lange es noch reicht (seit 0.15.3), klein unter den Kacheln des Feldes Laden. */
.adreicht { display: flex; flex-wrap: wrap; gap: 3px 14px; margin-top: 7px; color: var(--leise); font-size: .72rem; }
.adreicht b { color: var(--text); font-weight: 650; }
.adgross { margin-top: 8px; font-size: 1.9rem; font-weight: 800; line-height: 1; }
/* Bedienen im Feld (seit 0.15.0): Halte-Knoepfe wie am Feld, − und + wie im Fenster, gaengige Ladeziele. */
.adreihe { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; }
.adknopf { position: relative; overflow: hidden; isolation: isolate; display: inline-flex; align-items: center; gap: 6px; padding: 7px 11px; border-radius: 10px;
           border: 1px solid var(--rand); background: rgba(255,255,255,.04); font-size: .8rem; font-weight: 650; color: var(--text); }
.adknopf .ic { width: 16px; height: 16px; color: var(--akzent); }
.adknopf.halten { touch-action: none; user-select: none; -webkit-user-select: none; }
.adknopf.halten::after { content: ""; position: absolute; inset: 0 100% 0 0; z-index: -1; background: color-mix(in srgb, var(--akzent) 45%, transparent); }
.adknopf.halten.haelt::after { animation: fuellen var(--halten, 1000ms) linear forwards; }
.adknopf.halten.voll { border-color: var(--hell); }
.adknopf.sendet, .adstell.sendet { animation: puls 1.2s ease-in-out infinite; }
.adknopf.still { opacity: .5; }
.adphasen { margin-left: auto; color: var(--leise); font-size: .72rem; white-space: nowrap; }
.adstell { display: inline-flex; align-items: center; gap: 6px; margin-left: auto; padding: 3px; border-radius: 11px; border: 1px solid var(--rand); background: rgba(255,255,255,.03); }
.adphasen + .adstell { margin-left: 0; }
.adstell button { width: 30px; height: 30px; border-radius: 8px; border: 1px solid var(--rand); background: rgba(255,255,255,.05); font-size: 1.05rem; font-weight: 700; color: var(--text); }
.adstell button:disabled { opacity: .3; cursor: default; }
.adstell b { min-width: 62px; text-align: center; font-size: .9rem; font-weight: 750; white-space: nowrap; }
.adstell.wunsch b { color: var(--hell); }
.adstell.gross { display: flex; margin: 8px 0 0; justify-content: space-between; }
.adstell.gross b { min-width: 0; font-size: 1.35rem; font-weight: 800; }
.adschnell { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 4px; margin-top: 6px; }
.adschnell button { padding: 4px 0; border-radius: 8px; border: 1px solid var(--rand); background: rgba(255,255,255,.03); font-size: .72rem; font-weight: 650; color: var(--leise); }
.adschnell button[aria-pressed="true"] { color: var(--text); border-color: color-mix(in srgb, var(--akzent) 70%, transparent); background: color-mix(in srgb, var(--akzent) 20%, transparent); }
.adfeld .feldtext { margin: 6px 0 0; color: var(--hell); font-size: .74rem; }
@container fh (max-width: 440px) { .autodetails { grid-template-columns: minmax(0, 1fr); } .adfeld .minis.vier { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
/* Seite Haus wie die Wand der Zentrale (seit 0.9.0): im Hausbild statt der kleinen Felder die Gruppen als Kacheln, darunter je
   Stockwerk eine Reihe Raeume, alles Knoepfe. Jede Gruppe hat ihre Farbe (--g) wie in der Zentrale; rot, wenn etwas offen steht.
   Die Kacheln liegen wie die Felder halb ueber dem Bild, darum mit dunklem, unscharfem Grund. */
.held .gruppenreihe { position: relative; display: grid; grid-template-columns: repeat(auto-fit, minmax(104px, 1fr)); gap: 8px; margin-top: 12px; }
/* Kurze Worte am Handy (seit 0.11.0): "Drucker", "66 %", "Person" statt "3D-Drucker", "druckt · 66 %", "Person erkannt". */
.gruppe .wkurz { display: none; }
/* Seit 0.18.52 in der Spalte (Office) mit fuenf und mehr Kacheln die kurzen Woerter wie am Handy: eingepasst ist die Spalte dort breiter als 600
   Punkte, und lange Werte wurden abgeschnitten ("zur Abfahrt ·…"). */
.fh.spalte .gruppenreihe.viele .gruppe .wlang { display: none; } .fh.spalte .gruppenreihe.viele .gruppe .wkurz { display: inline; }
.gruppe { position: relative; display: flex; flex-direction: column; align-items: center; gap: 2px; min-width: 0; padding: 10px 6px 9px;
  border-radius: 14px; border: 1px solid rgba(96,150,255,.14); background: rgba(5,11,24,.66); backdrop-filter: blur(4px); --g: var(--akzent); }
.gruppe.g-licht { --g: #ffb02e; } .gruppe.g-heizung { --g: #ff7a45; } .gruppe.g-offen { --g: #2ab8ff; } .gruppe.g-schloss { --g: #4ade80; }
.gruppe.g-rollladen { --g: #4aa3ff; } .gruppe.g-luefter { --g: #2dd4bf; } .gruppe.g-robo { --g: #ff9640; } .gruppe.g-schalter { --g: #22d3ee; }
.gruppe.g-kamera { --g: #a78bfa; } .gruppe.g-drucker { --g: #f472b6; }
/* FOXdev (seit 0.9.1): ein Geraet blau, beim Laufen gruen, geplant gelb, fertig hellblau. */
.gruppe.g-geraet { --g: #22c7ff; } .gruppe.g-geraet.an { --g: var(--gruen); } .gruppe.g-geraet.geplant { --g: var(--gelb); }
.gruppe.g-geraet.fertig { --g: var(--blau); }
/* FOXcar (seit 0.12.0): Laden gruen, Ladestand blau, Ladeziel gelb, Wallbox tuerkis; unten in der Kachel Wallbox ihr Licht. */
.gruppe.g-laden { --g: var(--gruen); } .gruppe.g-ladestand { --g: var(--blau); } .gruppe.g-ladeziel { --g: var(--gelb); } .gruppe.g-wallbox { --g: #22d3ee; }
.gruppe.g-laden.geplant { --g: var(--gelb); } .gruppenreihe.raumreihe { grid-template-columns: repeat(4, minmax(0, 1fr)); } .gruppe.g-vorklima { --g: #fb923c; } .gruppe.g-vorklima.an { --g: var(--gruen); } .gruppe.g-vorklima.geplant { --g: var(--gelb); }
.held .gruppenreihe.sechs { grid-template-columns: repeat(auto-fit, minmax(88px, 1fr)); }
.gruppe .balken.glicht { position: absolute; left: 10px; right: 10px; bottom: 5px; height: 3px; margin: 0; max-width: none; }
.gruppe.rot { --g: var(--rot); }
.gruppe .gsymbol { display: grid; place-items: center; width: 44px; height: 44px; border-radius: 13px; margin-bottom: 3px; color: var(--g);
  border: 1px solid color-mix(in srgb, var(--g) 55%, transparent); background: color-mix(in srgb, var(--g) 12%, transparent); }
.gruppe .gsymbol .ic { width: 24px; height: 24px; }
.gruppe b { max-width: 100%; font-size: .92rem; font-weight: 750; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.gruppe small { max-width: 100%; color: var(--leise); font-size: .72rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.gruppe.an, .gruppe.rot, .gruppe.geplant, .gruppe.fertig { border-color: color-mix(in srgb, var(--g) 60%, transparent); box-shadow: 0 0 16px color-mix(in srgb, var(--g) 22%, transparent); }
.gruppe.an .gsymbol, .gruppe.rot .gsymbol, .gruppe.geplant .gsymbol, .gruppe.fertig .gsymbol { box-shadow: 0 0 14px color-mix(in srgb, var(--g) 40%, transparent); }
.gruppe.an small, .gruppe.rot small, .gruppe.geplant small, .gruppe.fertig small { color: var(--g); }
/* Seit 0.18.45: heizt das Auto an der Box, die Kachel Laden orange statt gruen (Ladeart). */
.gruppe.g-laden.warm { --g: var(--orange); border-color: color-mix(in srgb, var(--g) 60%, transparent); box-shadow: 0 0 16px color-mix(in srgb, var(--g) 22%, transparent); }
.gruppe.g-laden.warm .gsymbol { box-shadow: 0 0 14px color-mix(in srgb, var(--g) 40%, transparent); }
.gruppe.g-laden.warm small { color: var(--g); }
/* Seit 0.18.67: der Auto-Waechter ist an, das Feld Standort orange. */
.gruppe.g-standort.wacht { --g: var(--orange); border-color: color-mix(in srgb, var(--g) 60%, transparent); box-shadow: 0 0 16px color-mix(in srgb, var(--g) 22%, transparent); }
.gruppe.g-standort.wacht .gsymbol { box-shadow: 0 0 14px color-mix(in srgb, var(--g) 40%, transparent); }
.gruppe.g-standort.wacht small { color: var(--g); }
@container fh (max-width: 600px) { .gruppe.g-laden.warm .gsymbol { box-shadow: none; } }
/* Der Fortschritt eines laufenden Geraets unten in seiner Kachel (seit 0.9.1). */
.gfort { position: absolute; left: 10px; right: 10px; bottom: 5px; height: 3px; border-radius: 2px; overflow: hidden; background: rgba(255,255,255,.1); }
.gfort i { display: block; height: 100%; background: var(--g); }
.gruppe.mitfort { padding-bottom: 14px; }
/* Der Fernseher als Kachel (seit 0.9.0) haelt wie vorher sein Feld: an fuellt er sich beim Halten, solange der Befehl laeuft, pulsiert er. */
.gruppe.halten { overflow: hidden; isolation: isolate; touch-action: none; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; }
.gruppe.halten::after { content: ""; position: absolute; inset: 0 100% 0 0; z-index: -1; background: color-mix(in srgb, var(--g) 45%, transparent); }
.gruppe.halten.haelt::after { animation: fuellen var(--halten, 1000ms) linear forwards; }
.gruppe.halten.voll { border-color: var(--hell); }
.gruppe.sendet { animation: puls 1.2s ease-in-out infinite; }
/* Die Leiste Heizung in der Kachel Raum (seit 0.18.60, heizung_direkt): wie eine Kachel, quer ueber die Reihe. */
.gruppenreihe.raumreihe.drei { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.raumheizung { position: relative; display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; margin-top: 8px; padding: 10px 12px; border-radius: 14px;
  border: 1px solid rgba(96,150,255,.14); background: rgba(5,11,24,.66); backdrop-filter: blur(4px); --g: #ff7a45; }
.raumheizung.heizt { border-color: color-mix(in srgb, var(--g) 60%, transparent); box-shadow: 0 0 16px color-mix(in srgb, var(--g) 22%, transparent); }
.raumheizung.sendet { animation: puls 1.2s ease-in-out infinite; }
.raumheizung .gsymbol { flex: none; display: grid; place-items: center; width: 44px; height: 44px; border-radius: 13px; color: var(--g);
  border: 1px solid color-mix(in srgb, var(--g) 55%, transparent); background: color-mix(in srgb, var(--g) 12%, transparent); }
.raumheizung.heizt .gsymbol { box-shadow: 0 0 14px color-mix(in srgb, var(--g) 40%, transparent); }
.raumheizung .gsymbol .ic { width: 24px; height: 24px; }
.raumheizung .rhname { flex: 1 1 110px; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.raumheizung .rhname b { font-size: .92rem; font-weight: 750; }
.raumheizung .rhname small { color: var(--leise); font-size: .72rem; white-space: nowrap; }
.raumheizung.heizt .rhname small { color: var(--g); }
.raumheizung .rhsoll { flex: none; display: flex; align-items: center; gap: 8px; }
.raumheizung .rhsoll span { color: var(--leise); font-size: .72rem; }
.raumheizung .rhsoll b { min-width: 70px; text-align: center; font-size: 1.05rem; font-weight: 750; font-variant-numeric: tabular-nums; }
.raumheizung.wunsch .rhsoll b { color: var(--g); }
.rhknopf { min-width: 44px; min-height: 44px; padding: 0 14px; border-radius: 12px; border: 1px solid rgba(96,150,255,.22); background: rgba(10,20,40,.72);
  font-size: .85rem; font-weight: 650; }
.rhsoll .rhknopf { width: 44px; padding: 0; border-radius: 50%; font-size: 1.25rem; }
.rhmodi { flex: 1 1 150px; display: flex; gap: 6px; }
.rhmodi .rhknopf { flex: 1 1 0; }
.rhknopf[aria-pressed="true"] { border-color: color-mix(in srgb, var(--g) 75%, transparent); background: color-mix(in srgb, var(--g) 14%, rgba(10,20,40,.72));
  box-shadow: 0 0 12px color-mix(in srgb, var(--g) 30%, transparent); }
/* Der grosse Fluss in der Spalte FOXsun (seit 0.18.60, fluss_gross): unter den Zahlen ueber die ganze Breite, so hoch wie an der Wand. */
.heldgross { position: relative; z-index: 1; margin-top: 12px; }
.fh.spalte .held > .heldgross { margin-top: auto; padding-top: 12px; }
/* Hochkant ist ohne FOXcar unten Platz (die Uebersicht wird hoechstens 1,3-fach): dort ist der Fluss 300 px hoch statt 220. */
@media (orientation: portrait) { .heldgross .flussfeld { height: 300px; } }
.plakette { position: absolute; top: 6px; right: 6px; min-width: 20px; height: 20px; padding: 0 6px; box-sizing: border-box; border-radius: 10px;
  display: grid; place-items: center; font-style: normal; font-size: .7rem; font-weight: 800; color: #0b1222; background: var(--g, var(--akzent)); }
/* Am Handy vier Kacheln je Zeile, ohne Rahmen ums Symbol, damit das Bild nicht hoeher wird als die anderen. */
@container fh (max-width: 600px) {
  .held .gruppenreihe { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 5px; margin-top: 10px; }
  .gruppe { padding: 6px 2px 5px; border-radius: 11px; gap: 1px; }
  .gruppe .gsymbol { width: auto; height: auto; margin: 0 0 2px; border: 0; background: none; }
  .gruppe.an .gsymbol, .gruppe.rot .gsymbol { box-shadow: none; }
  .gruppe .gsymbol .ic { width: 20px; height: 20px; }
  .gruppe b { font-size: .68rem; }
  .gruppe small { font-size: .6rem; }
  .gruppe .wlang { display: none; } .gruppe .wkurz { display: inline; }
  .held .gruppenreihe.viele { grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 4px; }
  .held .gruppenreihe.viele .gruppe { padding-left: 1px; padding-right: 1px; }
  .held .gruppenreihe.viele .gruppe b { font-size: .58rem; letter-spacing: -.02em; }
  .held .gruppenreihe.viele .gruppe small { font-size: .56rem; }
  .held .gruppenreihe.viele.sechs { grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 3px; }
  .plakette { top: 3px; right: 3px; min-width: 15px; height: 15px; padding: 0 4px; font-size: .58rem; }
}
/* Der Name des Stockwerks links neben seinen Raeumen (am Handy darueber): so passt die Seite am Wandtablet auf einen Bildschirm,
   auch mit der Bahn im Kopf. */
.stockwerk { display: grid; grid-template-columns: 100px minmax(0, 1fr); align-items: center; gap: 8px; margin-top: 10px; }
.abschnitt.stock { min-width: 0; margin: 0 2px; font-size: .66rem; letter-spacing: .04em; }
@container fh (max-width: 600px) { .stockwerk { grid-template-columns: minmax(0, 1fr); gap: 6px; } }
.raumreihe { display: grid; grid-template-columns: repeat(auto-fill, minmax(112px, 1fr)); gap: 8px; }
/* FOXcar (seit 0.12.0): Kosten je Zeitraum, die Ladungen der letzten 7 Tage und die Kurve des Ladestands unter dem Bild. */
.kosten { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.kosten1 { min-width: 0; padding: 8px 10px; border-radius: 12px; border: 1px solid var(--rand); background: rgba(255,255,255,.025); }
.kosten1 small, .kosten1 span { display: block; color: var(--leise); font-size: .7rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kosten1 b { display: block; margin: 2px 0 1px; font-size: 1.25rem; font-weight: 800; white-space: nowrap; }
.kosten1 span.kzusatz { white-space: normal; overflow: visible; }
.kostenzeile { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin-top: 12px; color: var(--leise); font-size: .76rem; }
.ladungen { display: grid; gap: 6px; container: ladungen / inline-size; }
.ladung { display: flex; align-items: center; gap: 10px; min-width: 0; padding: 6px 10px; border-radius: 12px; border: 1px solid var(--rand); background: rgba(255,255,255,.02); }
.ladung.an { border-color: color-mix(in srgb, var(--gruen) 55%, transparent); }
.ladung > div { flex: 1 1 auto; min-width: 0; }
.ladung b { display: block; font-size: .84rem; font-weight: 650; white-space: nowrap; }
.ladung small { display: block; color: var(--leise); font-size: .72rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ladung.an > div small { color: var(--gruen); }
.ladung > span { flex: none; text-align: right; }
/* Seit 0.18.46 (Verbrauch): die Klimatisierung orange in einer Zeile darunter, nur Klimatisierung orange rechts, die Summe als letzte Zeile. */
.ladung { flex-wrap: wrap; row-gap: 0; }
.ladung .lklima { flex: 1 0 100%; display: flex; align-items: baseline; justify-content: flex-end; gap: 6px; margin: -1px 0 0; color: var(--orange); }
.ladung .lklima .ic { width: 12px; height: 12px; align-self: center; }
.ladung .lklima small, .ladung .lklima b { color: var(--orange); font-size: .72rem; }
.ladung > span.warm b, .ladung > span.warm small { color: var(--orange); }
.ladung.summe { background: rgba(255,255,255,.055); }
.ladung.summe > div b, .ladung.summe > span b { font-weight: 800; }
.fzahlen span.warm, .fzahlen span.warm b { color: var(--orange); border-color: color-mix(in srgb, var(--orange) 45%, transparent); }
/* Breit genug, steht jede Ladung in einer Zeile: Tag, von-bis und Dauer, kWh, Euro. */
@container ladungen (min-width: 400px) {
  .ladungen { gap: 4px; }
  .ladung { padding: 5px 10px; border-radius: 10px; }
  .ladung > div, .ladung > span { display: flex; align-items: baseline; gap: 10px; }
  .ladung > div b { flex: none; width: 74px; }
  .ladung > span small { min-width: 54px; }
  .ladung .lklima { gap: 10px; }
  .ladung .lklima small:last-child { min-width: 54px; text-align: right; }
}
/* Fahrtenbuch (seit 0.13.0): gross der Verbrauch, daneben die Fahrten wie die Ladungen; unter 10 km blass. */
.fbuch { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; }
.fgross .grosswert { font-size: 2.6rem; line-height: 1; }
.fgross .grosswert small { font-size: .82rem; }
.fahrten { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 330px), 1fr)); gap: 6px; container: fahrten / inline-size; }
.fahrt { display: flex; align-items: center; gap: 10px; min-width: 0; padding: 6px 10px; border-radius: 12px; border: 1px solid var(--rand); background: rgba(255,255,255,.02); }
.fahrt.an { border-color: color-mix(in srgb, var(--gruen) 55%, transparent); }
.fahrt > div { flex: 1 1 auto; min-width: 0; }
.fahrt b { display: block; font-size: .84rem; font-weight: 650; white-space: nowrap; }
.fahrt small { display: block; color: var(--leise); font-size: .72rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fahrt > span { flex: none; text-align: right; }
.fahrt.kurz > span small { opacity: .6; }
/* Seit 0.18.46: die Standklimatisierung (aus dem Akku im Stand) als eigene Zeile, orange. */
.fahrt.standklima { border-color: color-mix(in srgb, var(--orange) 35%, transparent); }
.fahrt.standklima > span b { color: var(--orange); }
.fahrt.standklima small .ic { display: inline-block; width: 12px; height: 12px; vertical-align: -2px; margin-right: 4px; color: var(--orange); }
.fahrt.standverbrauch small .ic { display: inline-block; width: 12px; height: 12px; vertical-align: -2px; margin-right: 4px; color: var(--leise); }
/* Der Rueckblick (seit 0.15.0): die Leiste mit Zeitraum und Blaettern, das Fahrtenbuch mit Kopf und Tagen. */
.rueckleiste { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; margin: 0 0 10px; padding: 8px 10px; border-radius: 14px;
              border: 1px solid var(--rand); background: rgba(8,16,34,.55); }
.rueckleiste .reiter { margin-left: 0; }
.blaettern { display: flex; align-items: center; gap: 8px; margin-left: auto; }
.blaettern button { width: 36px; height: 36px; display: grid; place-items: center; border-radius: 10px; border: 1px solid var(--rand);
                    background: rgba(255,255,255,.03); color: var(--text); }
.blaettern button:disabled { opacity: .3; cursor: default; }
.blaettern .ic { width: 18px; height: 18px; }
.zeitname { min-width: 120px; text-align: center; }
.zeitname b { display: block; font-size: .95rem; font-weight: 700; white-space: nowrap; }
.zeitname small { display: block; color: var(--leise); font-size: .7rem; white-space: nowrap; }
.jetztknopf { padding: 7px 11px; border-radius: 10px; font-size: .74rem; font-weight: 650; color: var(--akzent);
              border: 1px solid color-mix(in srgb, var(--akzent) 55%, transparent); }
.fkopf { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 8px 16px; }
.fkopf .grosswert { font-size: 2.4rem; line-height: 1; }
.fkopf .grosswert small { font-size: .8rem; }
.fzahlen { display: flex; flex-wrap: wrap; gap: 6px; padding-bottom: 2px; }
.fzahlen span { padding: 4px 9px; border-radius: 9px; border: 1px solid var(--rand); background: rgba(255,255,255,.025); font-size: .74rem;
                color: var(--leise); white-space: nowrap; }
.fzahlen span b { color: var(--text); font-weight: 650; }
/* Verbrauch ab Wallbox (seit 0.18.20): unter der Zahl klein "ab Wallbox"; unter 50 km mit "≈" und blass, auch je 100 km der Kosten. */
.fkopf .grosswert small.ab { display: block; margin: 4px 0 0; font-size: .74rem; font-weight: 650; color: var(--leise); }
.grosswert .ca { font-size: .6em; margin-right: 4px; }
.grosswert.grob, .kosten1.grob b { opacity: .72; }
.ftage { display: grid; gap: 6px; margin-top: 12px; container: ftage / inline-size; }
/* Wo Platz ist, steht eine Fahrt in einer Zeile wie die Ladungen (an der Wand passen so mehr Fahrten bei groesserer Schrift). */
@container ftage (min-width: 400px) {
  .ftage { gap: 4px; }
  .ftage .fahrt { padding: 5px 10px; border-radius: 10px; }
  .ftage .fahrt > div, .ftage .fahrt > span { display: flex; align-items: baseline; gap: 10px; }
  .ftage .fahrt:not(.live) > div b { flex: none; width: 96px; }
  .ftage .fahrt > span small { min-width: 104px; }
}
/* Die Zeilen der Kachel PV-Plan (seit 0.18.29): der Titel so breit wie er ist. Die 96 px der Fahrten schoben "Haus wegen Auto" und "Auto an
   der Wallbox" in ihren Untertext, sobald .ftage breiter als 400 px war (am Mac und an der Wand). */
.plan .ftage .fahrt:not(.live) > div b { width: auto; }
.ftagkopf { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; margin: 6px 2px 0; font-size: .8rem; }
.ftagkopf:first-child { margin-top: 0; }
.ftagkopf b { font-weight: 700; white-space: nowrap; }
.ftagkopf span { color: var(--leise); font-size: .72rem; text-align: right; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fmehr { display: flex; align-items: center; justify-content: center; gap: 10px; width: 100%; margin-top: 8px; padding: 7px 12px; border-radius: 12px;
         border: 1px solid color-mix(in srgb, var(--akzent) 50%, transparent); background: rgba(255,255,255,.03); color: var(--text); font: inherit;
         cursor: pointer; text-align: left; }
.fmehr .ic { flex: none; width: 18px; height: 18px; color: var(--akzent); transform: rotate(-90deg); }
.fmehr.auf .ic { transform: rotate(90deg); }
.fmehr span { min-width: 0; }
.fmehr b { display: block; font-size: .84rem; font-weight: 700; white-space: nowrap; }
.fmehr small { display: block; color: var(--leise); font-size: .72rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ftage.rollt { max-height: var(--fb-hoehe); overflow-y: auto; overscroll-behavior: contain; }
.planfelder { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 140px), 1fr)); gap: 8px; margin-top: 12px; }
/* Der PV-Plan an der Wand (seit 0.18.29): kurz in der Luecke neben Morgen (_planKurz), der Knopf unten; der ganze Plan ueber beide iPads
   (_planWand) mit zwei Feldern je Reihe, darunter "zurueck zu FOXsun". */
.plankurz { display: flex; flex-direction: column; border-color: color-mix(in srgb, var(--akzent) 45%, var(--rand)); }
.plankurz .grosswert { margin-top: 4px; }
.plankurz .pkzeile { font-size: .76rem; color: var(--leise); margin-top: 6px; line-height: 1.35; }
.plankurz .pkzeile b { color: var(--text); font-weight: 700; }
.plankurz .pkknopf { margin-top: auto; padding: 8px 10px; border-radius: 12px; border: 1px solid color-mix(in srgb, var(--akzent) 50%, transparent);
  background: rgba(255, 255, 255, .03); color: var(--text); font: inherit; font-size: .8rem; font-weight: 700; text-align: center; cursor: pointer; }
.plan.planwand .planfelder { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.pzurueck { display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; padding: 9px 12px; border-radius: 12px;
  border: 1px solid color-mix(in srgb, var(--akzent) 50%, transparent); background: rgba(255, 255, 255, .03); color: var(--text); font: inherit;
  font-size: .86rem; font-weight: 700; cursor: pointer; }
.plantabelle { display: grid; grid-template-columns: minmax(0, 1fr) auto auto; gap: 5px 16px; max-width: 460px; margin-top: 12px; align-items: baseline; }
.plantabelle.eins { grid-template-columns: minmax(0, 1fr) auto; }
.plantabelle .k { color: var(--leise); font-size: .72rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.plantabelle b { font-size: .9rem; font-weight: 750; text-align: right; white-space: nowrap; }
.planteil { margin-top: 14px; }
.plantitel { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; font-size: .8rem; font-weight: 700; }
.plantitel span { color: var(--leise); font-size: .72rem; font-weight: 600; white-space: nowrap; }
.planbalken { display: flex; gap: 2px; height: 14px; margin-top: 6px; border-radius: 7px; overflow: hidden; background: rgba(255,255,255,.06); }
.planbalken i { display: block; min-width: 3px; }
.planlegende { display: flex; flex-wrap: wrap; gap: 4px 12px; margin-top: 6px; color: var(--leise); font-size: .72rem; }
.planlegende span { display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }
.planlegende i { display: inline-block; width: 9px; height: 9px; border-radius: 3px; }
.planlegende b { color: var(--text); font-weight: 650; }
.planspeicher svg { display: block; width: 100%; height: 72px; margin-top: 6px; border-bottom: 1px solid var(--rand); }
.planachse { display: flex; justify-content: space-between; gap: 8px; margin-top: 3px; color: var(--leise); font-size: .66rem; }
.planerkl { margin-top: 2px; color: var(--leise); font-size: .66rem; }
/* Seit 0.18.30 der groessere Speicher: Beschriftung der gestrichelten Grenzen rechts an der Kurve, drei Felder, Tabelle je Monat. */
.planspeicher.gross { position: relative; }
.planskala { position: absolute; top: 6px; right: 0; height: 72px; width: 0; pointer-events: none; }
.planskala span { position: absolute; right: 4px; transform: translateY(-50%); padding: 0 4px; border-radius: 4px; background: rgba(4, 9, 21, .72);
  color: var(--leise); font-size: .62rem; white-space: nowrap; }
.planskala span:first-child { color: #22d3ee; transform: none; }
.plan .planfelder.drei { grid-template-columns: repeat(auto-fit, minmax(min(100%, 150px), 1fr)); }
.plantitel.klein { margin-top: 12px; font-size: .74rem; }
.plangroessen { display: grid; grid-template-columns: minmax(80px, 1fr) auto auto; gap: 4px 18px; max-width: 520px; margin-top: 6px; align-items: baseline; }
.plangroessen .k { color: var(--leise); font-size: .72rem; }
@container fh (max-width: 520px) { .plangroessen { gap: 6px 12px; } .plangroessen b small { display: block; margin: 0; } }
.plangroessen b { font-size: .88rem; font-weight: 750; text-align: right; white-space: nowrap; }
.plangroessen b small { margin-left: 5px; color: var(--leise); font-size: .72rem; font-weight: 600; }
.plangroessen .summe { padding-top: 4px; border-top: 1px solid var(--rand); color: var(--text); font-weight: 800; }
.planmarken { position: relative; height: 14px; margin-top: 3px; color: var(--leise); font-size: .66rem; }
.planmarken span { position: absolute; transform: translateX(-50%); white-space: nowrap; }
/* Der Ausblick im PV-Plan (seit 0.18.40): die Kurve gestrichelt wie eine Schaetzung, die Groesse des Speichers oben rechts, darunter je Tag
   ein Feld mit gestricheltem Rand, so breit wie sein Tag in der Kurve; schmal (Handy) zwei Felder je Reihe. Kurz an der Wand eine Zeile
   ueber dem Knopf. */
.planausblick .ausblickkurve { position: relative; }
.planausblick .ausblickkurve svg { height: 56px; }
.askala { position: absolute; top: 6px; right: 4px; transform: translateY(-50%); padding: 0 4px; border-radius: 4px; background: rgba(4, 9, 21, .72);
  color: var(--leise); font-size: .62rem; font-weight: 600; }
.atage { display: grid; grid-template-columns: repeat(var(--atage, 4), minmax(0, 1fr)); gap: 6px; margin-top: 6px; }
.atag { min-width: 0; padding: 6px 8px; border-radius: 10px; border: 1px dashed color-mix(in srgb, var(--gruen) 35%, var(--rand)); }
.atag small, .atag span { display: block; color: var(--leise); font-size: .68rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.atag b { display: block; margin: 1px 0; font-size: 1.02rem; font-weight: 800; white-space: nowrap; }
.asumme { margin-top: 8px; font-size: .76rem; color: var(--leise); line-height: 1.4; }
.asumme b { color: var(--text); font-weight: 750; }
@container fh (max-width: 520px) { .atage { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
.plankurz .pkaus { margin-top: 6px; padding-top: 6px; border-top: 1px dashed var(--rand); font-size: .72rem; color: var(--leise); line-height: 1.35; }
.plankurz .pkaus b { color: var(--text); font-weight: 700; }
@container fh (min-width: 900px) { .fbuch { grid-template-columns: minmax(200px, 260px) minmax(0, 1fr); align-items: start; } }
.dia.kurve .feld svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
.dia.kurve .linie { fill: none; stroke: var(--gruen); stroke-width: 2; vector-effect: non-scaling-stroke; stroke-linejoin: round; }
.dia.kurve .flaeche { fill: color-mix(in srgb, var(--gruen) 14%, transparent); stroke: none; }
.kpunkt { position: absolute; width: 8px; height: 8px; margin: -4px 0 0 -4px; border-radius: 50%; box-shadow: 0 0 0 2px #0b1630; }
.kpunkt.app { background: var(--blau); } .kpunkt.tibber { background: var(--gelb); }
.kziel { position: absolute; left: 0; right: 0; height: 0; border-top: 1px dashed rgba(255,255,255,.45); }
.kziel span { position: absolute; right: 0; bottom: 2px; color: var(--leise); font-size: .6rem; }
.dia .x.frei { position: relative; display: block; height: 1.2em; }
.dia .x.frei span { position: absolute; flex: none; width: auto; transform: translateX(-50%); }
/* FOXdev (seit 0.9.1): Plan und Verbrauch heute unter dem Bild. */
.planliste, .verbrauchliste { display: grid; gap: 8px; margin-top: 4px; }
/* Seit 0.18.74 rechts im Kopf der Kachel Plan der Knopf zur Programmpflege, fingergross; der Kopf bricht dafuer nicht um (der Titel
   kuerzt mit "…"). Am Wandtablet waere eine eigene Reihe zu hoch: die Seite stand mit allen vier Geraeten im Plan bei 1027 von 1050 px. */
.kkopf:has(> .pflegeknopf) { flex-wrap: nowrap; }
.pflegeknopf { flex: none; display: inline-flex; align-items: center; gap: 6px; min-height: 44px; padding: 6px 12px; border-radius: 12px;
  box-sizing: border-box; font-size: .8rem; font-weight: 700; color: var(--text); white-space: nowrap;
  border: 1px solid color-mix(in srgb, var(--akzent) 50%, transparent); background: rgba(255, 255, 255, .03); }
.pflegeknopf .ic { width: 18px; height: 18px; color: var(--akzent); }
/* Was laeuft (seit 0.18.9), wie die Karten der Zentrale: zwei nebeneinander, eine allein ueber die ganze Breite, am Handy untereinander. */
.laufkarten { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-bottom: 12px; }
.laufkarten.eins { grid-template-columns: minmax(0, 1fr); }
@container fh (max-width: 600px) { .laufkarten { grid-template-columns: minmax(0, 1fr); gap: 8px; } }
/* Am Wandtablet in der Spalte neben Plan und Verbrauch: kompakt, ohne Symbol, das Wort rechts in der Kopfzeile, zu zweit nebeneinander. So passen
   bis zu vier Geraete in zwei Reihen ohne Rollen (untereinander war die Seite mit drei 1418 von 1050 px hoch, kompakt mit eigener
   Zeile fuer das Wort 1073). */
.laufspalte { min-width: 0; }
.laufspalte .laufkarten { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-bottom: 0; }
.laufspalte .laufkarten.eins { grid-template-columns: minmax(0, 1fr); }
.laufspalte .laufkarte { gap: 1px; padding: 8px 10px; grid-template-columns: minmax(0, 1fr) auto;
  grid-template-areas: "kopf wort" "rest rest" "prog prog" "balken balken" "fuss fuss"; }
.laufspalte .laufkarte .lkopf { grid-area: kopf; }
.laufspalte .laufkarte .lwort { grid-area: wort; align-self: center; margin-left: 6px; }
.laufspalte .laufkarte .lrest { grid-area: rest; }
.laufspalte .laufkarte .lprog { grid-area: prog; }
.laufspalte .laufkarte .lbalken { grid-area: balken; }
.laufspalte .laufkarte .lfuss { grid-area: fuss; }
.laufspalte .laufkarte .lkopf { gap: 8px; margin-bottom: 2px; }
.laufspalte .laufkarte .lic { display: none; }
.laufspalte .laufkarte .lkopf b { font-size: .85rem; }
.laufspalte .laufkarte .lwort { font-size: .6rem; }
.laufspalte .laufkarte .lrest { font-size: 1.05rem; }
.laufspalte .laufkarte .lprog { font-size: .74rem; }
.laufspalte .laufkarte .lbalken { height: 5px; margin-top: 5px; }
.laufspalte .laufkarte .lfuss { font-size: .66rem; }
.laufkarte { display: grid; gap: 3px; min-width: 0; padding: 14px 16px 12px; }
.laufkarte .lkopf { display: flex; align-items: center; gap: 12px; min-width: 0; margin-bottom: 4px; }
.laufkarte .lic { flex: none; display: grid; place-items: center; width: 34px; height: 34px; border-radius: 10px; border: 1px solid color-mix(in srgb, var(--akzent) 55%, transparent); color: var(--akzent); }
.laufkarte .lic .ic { width: 20px; height: 20px; }
.laufkarte .lkopf b, .laufkarte .lprog, .laufkarte .lrest { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.laufkarte .lkopf b { font-size: 1rem; }
.laufkarte .lwort { font-size: .7rem; font-weight: 800; letter-spacing: .08em; color: var(--akzent); }
.laufkarte .lrest { font-size: 1.4rem; font-weight: 800; line-height: 1.15; color: var(--akzent); }
.laufkarte .lprog { font-size: .82rem; font-weight: 600; color: var(--text); }
.laufkarte .lbalken { height: 6px; margin-top: 8px; border-radius: 3px; background: rgba(255,255,255,.08); overflow: hidden; }
.laufkarte .lbalken i { display: block; height: 100%; border-radius: 3px; background: var(--akzent); box-shadow: 0 0 10px color-mix(in srgb, var(--akzent) 60%, transparent); }
.laufkarte .lfuss { display: flex; justify-content: space-between; gap: 8px; font-size: .74rem; color: var(--leise); }
.laufkarte .lfuss span { white-space: nowrap; }
/* Die Kachel Waesche (seit 0.20.5): je Ablauf drei Schritte nebeneinander, der von jetzt in der Farbe seiner Lage, erledigte blau wie
   fertig, offene blass. Die Zeile unter dem Schritt bricht um, statt abgeschnitten zu werden. Seit 0.21.1 neben der Tafel, halb so
   breit wie das Raster: wie knapp sie steht, sagt ihre eigene Breite (Container wk), nicht die der Seite. Bis 460 px ohne die Symbole
   der Schritte (am rechten iPad ist sie rund 290 px breit), bis 240 px untereinander. Unter den Schritten das Programm des Trockners,
   so deutlich wie der Text. */
.waeschekachel { container: wk / inline-size; min-width: 0; }
.ablaeufe { display: grid; gap: 8px; }
.ablauf { display: grid; gap: 6px; width: 100%; min-width: 0; padding: 8px 10px; border-radius: 12px; border: 1px solid var(--rand);
  background: rgba(255,255,255,.03); color: inherit; font: inherit; text-align: left; cursor: pointer; }
.ablauf .atitel { font-size: .78rem; font-weight: 700; color: var(--leise); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.aschritte { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; margin: 0; padding: 0; list-style: none; }
.aschritt { --g: var(--leise); display: flex; align-items: center; gap: 8px; min-width: 0; padding: 6px 8px; border-radius: 10px;
  border: 1px solid transparent; opacity: .55; }
.aschritt > div { min-width: 0; }
.aschritt b { display: block; font-size: .86rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.aschritt small { display: block; font-size: .72rem; line-height: 1.3; color: var(--leise); }
.aschritt .apunkt { flex: none; display: grid; place-items: center; width: 30px; height: 30px; border-radius: 9px;
  border: 1px solid color-mix(in srgb, var(--g) 55%, transparent); color: var(--g); }
.aschritt .apunkt .ic { width: 18px; height: 18px; }
.aschritt.erledigt { --g: var(--blau); opacity: .8; }
.aschritt.jetzt { --g: var(--gruen); }
.aschritt.achtung { --g: var(--gelb); }
.aschritt.verpasst { --g: var(--rot); }
.aschritt.jetzt, .aschritt.achtung, .aschritt.verpasst { opacity: 1; border-color: color-mix(in srgb, var(--g) 55%, transparent);
  box-shadow: 0 0 14px color-mix(in srgb, var(--g) 22%, transparent); }
.aschritt.jetzt small, .aschritt.achtung small, .aschritt.verpasst small { color: var(--g); font-weight: 650; }
.ablauf .aprog { font-size: .78rem; line-height: 1.3; color: var(--leise); }
.ablauf .aprog b { color: var(--text); font-weight: 700; }
@container wk (max-width: 460px) {
  .ablauf { padding: 6px 8px; gap: 4px; }
  .aschritte { gap: 4px; }
  .aschritt { padding: 4px 6px; }
  .aschritt .apunkt { display: none; }
}
/* Neben der Tafel am rechten iPad ist die Kachel rund 280 px breit: dort passte "Trocknen" nicht mehr in seinen Schritt (Pruefstand
   fehler/uebersicht@1280, 17.12.2026). Bis 320 px darum enger und die Namen der Schritte etwas kleiner. */
@container wk (max-width: 320px) {
  .ablauf { padding: 5px 6px; }
  .aschritte { gap: 3px; }
  .aschritt { padding: 3px 4px; }
  .aschritt b { font-size: .8rem; }
}
@container wk (max-width: 240px) { .aschritte { grid-template-columns: minmax(0, 1fr); } }
/* Am Wandtablet steht die Kachel knapp in der ersten Spalte (seit 0.20.5; in voller Groesse war sie dort 225 bis 246 px hoch, die Seite
   mit einer Laufkarte darunter 1099 und 1120 von 1050 px; Pruefstand heute/seite@1680 Wand, 17.12.2026): ohne Kopf, die Ablaeufe ohne
   Rahmen, die Schritte ohne Symbol. */
.laufspalte .waeschekachel { margin-bottom: 8px; padding: 8px 10px; }
.laufspalte .waeschekachel > .kkopf { display: none; }
.laufspalte .ablauf { padding: 0; gap: 4px; border: 0; background: none; }
.laufspalte .aschritte { gap: 4px; }
.laufspalte .aschritt { padding: 4px 6px; }
.laufspalte .aschritt .apunkt { display: none; }
/* Die Kachel Ueberschuss (seit 0.21.0): je Geraet eine Leiste wie die Heizung in der Kachel Raum; die Zeile bricht um, statt abgeschnitten
   zu werden, die drei Knoepfe gehen bei wenig Platz unter den Namen. */
.ueberschusskachel { margin-bottom: 12px; }
.uegeraet .rhname small { white-space: normal; line-height: 1.3; }
.uegeraet .rhmodi { flex: 1 1 230px; }
.uegeraet .rhmodi .rhknopf { flex: 1 1 auto; padding: 0 6px; }
.laufspalte .ueberschusskachel { margin-bottom: 8px; padding: 8px 10px; }
/* Seit 0.18.79 bricht die Zeile um (10.12.2026, am rechten iPad; die
   geplante Spuelmaschine stand als schmale Spalte "S...", "1h ...", der Grund Wort fuer Wort untereinander, daneben breit "Start
   morgen 08:00 · fertig morgen 08:59"). Mit der Tafel steht der Plan in der rechten Haelfte der Wand neben dem Verbrauch, gut 350 px
   breit, und die Zeit stand fest neben dem Text; der bekam 0 px. Jetzt behaelt der Text neben dem Symbol mindestens 9rem, und reicht
   der Platz dann nicht fuer die Zeit, rutscht sie in eine eigene Zeile darunter, rechtsbuendig. Wo alles in eine Zeile passt, bleibt
   es, wie es war. */
.planzeile { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 10px; min-width: 0; padding: 8px 10px; border-radius: 12px; border: 1px solid var(--rand); background: rgba(255,255,255,.03); }
.planzeile.an { border-color: color-mix(in srgb, var(--gruen) 55%, transparent); }
.planzeile > div { flex: 1 1 9rem; min-width: 0; }
.planzeile b, .planzeile small { display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.planzeile small { color: var(--leise); font-size: .72rem; }
.planzeile small.grund { color: var(--gelb); white-space: normal; }
.planzeile > span { flex: none; margin-left: auto; font-size: .8rem; font-weight: 650; text-align: right; }
/* Ab drei Eintraegen (seit 0.9.2) zwei Spalten, die Zeiten unter dem Namen, alles etwas enger: so passt die Seite am Wandtablet
   auch mit allen vier Geraeten im Plan auf den Bildschirm. Wo Plan und Verbrauch untereinander stehen (am Handy), bleibt es eine
   Spalte. */
@container fh (min-width: 640px) {
  .planliste.zweispaltig { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
  .planliste.zweispaltig .planzeile { flex-wrap: wrap; align-content: flex-start; row-gap: 1px; padding: 5px 10px; line-height: 1.15; }
  .planliste.zweispaltig .planzeile b { font-size: .86rem; }
  .planliste.zweispaltig .planzeile small { font-size: .68rem; }
  .planliste.zweispaltig .planzeile > span { flex: 1 1 100%; padding-left: 32px; text-align: left; font-size: .72rem; }
}
.verbrauchzeile { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 10px; align-items: center; font-size: .84rem; }
.verbrauchzeile > span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.verbrauchzeile > b { font-variant-numeric: tabular-nums; }
.verbrauchzeile > i { grid-column: 1 / -1; height: 6px; border-radius: 3px; overflow: hidden; background: rgba(255,255,255,.06); }
.verbrauchzeile > i em { display: block; height: 100%; border-radius: 3px; background: linear-gradient(90deg, #22c7ff, #8be4ff); }
/* Am Handy: die Geraete zu dritt (die Namen sind laenger als im Haus), im Plan die Zeiten unter dem Namen. */
@container fh (max-width: 600px) {
  .fh.dev .held .gruppenreihe { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .fh.dev .held .gruppenreihe { gap: 4px; }
  .fh.dev .held .gruppe { padding-left: 1px; padding-right: 1px; }
  .fh.dev .held .gruppe b { font-size: .61rem; letter-spacing: -.02em; }
  .fh.dev .held .gruppe.mitfort { padding-bottom: 10px; }
  .fh.dev .held .gfort { bottom: 4px; left: 6px; right: 6px; }
}
/* Am schmalen Handy (bis 400 px Kartenbreite) die Namen noch etwas kleiner, damit "Waschmaschine 2" ganz bleibt. */
@container fh (max-width: 400px) {
  .fh.dev .held .gruppe b { font-size: .58rem; }
  .planzeile { flex-wrap: wrap; row-gap: 2px; }
  .planzeile > span { flex: 1 1 100%; padding-left: 32px; text-align: left; font-size: .76rem; }
}
@container fh (max-width: 600px) { .raumreihe { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; } }
.raumknopf { position: relative; display: flex; flex-direction: column; align-items: center; gap: 1px; min-width: 0; padding: 6px 5px 5px;
  border-radius: 14px; border: 1px solid var(--rand); background: linear-gradient(180deg, rgba(16,30,60,.7), rgba(9,18,38,.8)); --g: var(--gelb); }
.raumknopf .rsymbol { display: grid; place-items: center; width: 30px; height: 30px; border-radius: 10px; margin-bottom: 1px; color: var(--leise);
  border: 1px solid var(--rand); background: rgba(255,255,255,.03); }
.raumknopf .rsymbol .ic { width: 20px; height: 20px; }
.raumknopf b { max-width: 100%; font-size: .8rem; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.raumknopf small { max-width: 100%; min-height: 1.25em; color: var(--leise); font-size: .68rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.raumknopf.an { border-color: color-mix(in srgb, var(--gelb) 55%, transparent); }
.raumknopf.an .rsymbol { color: var(--gelb); border-color: color-mix(in srgb, var(--gelb) 50%, transparent); background: color-mix(in srgb, var(--gelb) 10%, transparent); }
.raumknopf.rot { border-color: color-mix(in srgb, var(--rot) 65%, transparent); }
.raumknopf .rflamme { position: absolute; top: 6px; left: 7px; } .raumknopf .rflamme .ic { width: 15px; height: 15px; }
/* Die schmale Spalte (vier nebeneinander, ~300 px): kleinere Schrift in Grosswert und Statusreihe, engere Raumzeilen. */
/* Hoehere Spezifitaet als die Grundregeln, die weiter unten stehen: die gleiche Spezifitaet verlöre gegen sie. */
@container fh (max-width: 360px) {
  .fh .held .gross { font-size: 2.3rem; }
  /* Seit 0.8.18 steht die Reichweite auch zur Schaetzung da: so bleibt auch "≈100 % 452 km" vor der Ecke "online". */
  .fh .held .gross .weite { font-size: 1.1rem; margin-left: 8px; }
  .fh .held .gross.mitziel { column-gap: 8px; }
  .fh .held .gross .paar .zu { font-size: 1.1rem; }
  .held .statusreihe { gap: 2px; grid-template-columns: repeat(4, minmax(0, auto)); }
  .held .statusreihe.fuenf { grid-template-columns: repeat(5, minmax(0, auto)); }
  .held .statusreihe > div, .held .statusreihe > button { padding: 6px 0 5px; }
  .held .statusreihe .ic { width: 20px; height: 20px; margin-bottom: 3px; }
  .held .statusreihe b { font-size: .66rem; letter-spacing: -.01em; }
  .held .statusreihe span { font-size: .6rem; letter-spacing: -.02em; }
}
.ic { width: 22px; height: 22px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; flex: none; }
/* Ein Symbol aus einem Iconpaket (ha-icon, etwa die Marke des Autos) ist gefuellt, ohne Strich, und so gross wie sein Platz. */
ha-icon.ic { --mdc-icon-size: 100%; display: inline-flex; align-items: center; justify-content: center; fill: currentColor; stroke: none; }
button { font: inherit; color: inherit; background: none; border: 0; margin: 0; padding: 0; cursor: pointer; -webkit-tap-highlight-color: transparent; }
button:focus-visible { outline: 2px solid var(--akzent); outline-offset: 2px; }
.kopfleiste { margin: 0 0 12px; }
/* Luft ueber der Kopfzeile (seit 0.8.2, 26.10.): im Vollbild (WallPanel) faellt die Kopfleiste von HA weg, und die Kopfzeile stiess oben an den Rand. */
.fh > .kopfleiste:first-child, .fh > .einpassen > .kopfleiste:first-child { margin-top: 16px; }
@container fh (max-width: 640px) { .fh > .kopfleiste:first-child, .fh > .einpassen > .kopfleiste:first-child { margin-top: 8px; } }
.kopf { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 30px; padding: 2px 8px 12px; }
.kopf > * { flex: none; min-width: 0; }
.kopf .hauslogo { display: block; height: 72px; width: auto; max-width: 100%; object-fit: contain; object-position: left center;
                  filter: drop-shadow(0 0 14px rgba(255,148,36,.45)); }
.muell, .bahn { display: flex; align-items: center; gap: 10px; max-width: 100%; }
.muell .ic, .bahn .ic { width: 28px; height: 28px; color: #c3d2ee; }
.muell > div, .bahn > div { min-width: 0; }
.muell b, .bahn b { display: block; font-size: .98rem; font-weight: 650; white-space: nowrap; }
.muell span, .bahn span { display: block; color: var(--leise); font-size: .72rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.muell i { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin: 0 5px 0 2px; vertical-align: 1px; }
/* Seit 0.18.57 der Kopf im Raumtablett (module): Logo links, die Uhr in der Mitte, das Wetter ganz rechts; Muell und Bahn darunter ueber die
   ganze Breite, der Muell in einer Zeile mit dem naechsten Termin groesser und fett. Die beiden aeusseren Spalten sind gleich breit, so steht
   die Uhr in der Mitte, was auch immer Logo und Wetter brauchen. */
.kopf.raumkopf { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr); align-items: center; gap: 12px 18px; }
.kopf.raumkopf > .hauslogo { grid-area: 1 / 1; justify-self: start; }
.kopf.raumkopf > .uhr { grid-area: 1 / 2; justify-self: center; text-align: center; }
.kopf.raumkopf > .wetter { grid-area: 1 / 3; justify-self: end; }
.kopf.raumkopf > :is(.muell, .bahn, .zeichen) { grid-column: 1 / -1; }
.muell.einzeilig > div { display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 18px; }
.muell.einzeilig b { font-size: 1.3rem; font-weight: 750; }
.muell.einzeilig span { display: inline; font-size: .92rem; color: var(--leise); }
.bahn em { font-style: normal; font-weight: 700; }
.bahn em.gelb { color: var(--gelb); } .bahn em.rot { color: var(--rot); }
.bahn .meldung { color: var(--gelb); max-width: 260px; }
@container fh (max-width: 640px) { .kopf { gap: 8px 18px; padding: 0 4px 10px; } .kopf .hauslogo { height: 56px; } }
/* Die Kopfzeile im Rahmen wie die Kacheln (26.10.), in der Farbe der Seite. */
.kopf.rahmen { padding: 12px 18px; margin-bottom: 12px; }
@container fh (max-width: 640px) { .kopf.rahmen { padding: 10px 12px; } }
.modulkopf { margin: 0 2px 12px; }
.modulkopf .titel { display: flex; align-items: center; gap: 9px; width: 100%; padding: 2px 2px 0; text-align: left; min-width: 0; }
.modulkopf .titel .ic { width: 22px; height: 22px; color: var(--akzent); }
.modulkopf .titel b { font-size: 1.15rem; font-weight: 750; letter-spacing: .01em; flex: none; }
.modulkopf .titel span { color: var(--leise); font-size: .74rem; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
/* Seit 0.8.15 steht das Logo eines Bereichs auf seiner Seite in der Kopfleiste, mit dem Schein in dessen Farbe wie vorher im
   grossen Logoblock darunter. */
.fh.seite:is(.sun, .car, .dev) .kopf .hauslogo { filter: drop-shadow(0 0 14px var(--glanz)); }
.uhr b { display: block; font-size: 2rem; font-weight: 300; letter-spacing: .03em; line-height: 1; }
.uhr span { display: block; color: var(--leise); font-size: .74rem; margin-top: 4px; }
.wetter { display: grid; grid-template-columns: auto auto; align-items: center; column-gap: 8px; }
.wetter .ic { width: 32px; height: 32px; grid-row: span 2; color: #c3d2ee; }
.wetter b { color: var(--hell); font-weight: 650; font-size: 1rem; line-height: 1.1; }
.wetter span { color: var(--leise); font-size: .72rem; }
.zeichen { font-size: .76rem; color: var(--gelb); border: 1px solid rgba(255,209,102,.45); border-radius: 10px; padding: 3px 8px; }
.leiste { display: flex; gap: 6px; padding: 5px; border-radius: 14px; background: rgba(8,16,34,.72); border: 1px solid var(--rand);
          overflow-x: auto; scrollbar-width: none; }
.leiste::-webkit-scrollbar { display: none; }
.leiste button { flex: 1 0 auto; display: flex; align-items: center; justify-content: center; gap: 8px; padding: 9px 14px; border-radius: 10px;
                 color: var(--leise); font-size: .82rem; font-weight: 600; border: 1px solid transparent; white-space: nowrap; }
.leiste button .ic { width: 18px; height: 18px; }
.leiste button:hover { color: var(--text); background: rgba(255,255,255,.04); }
.leiste button.an { color: var(--text); border-color: color-mix(in srgb, var(--akzent) 80%, transparent);
                    background: linear-gradient(180deg, color-mix(in srgb, var(--akzent) 22%, transparent), color-mix(in srgb, var(--akzent) 6%, transparent));
                    box-shadow: 0 0 16px color-mix(in srgb, var(--akzent) 30%, transparent), inset 0 1px 0 rgba(255,255,255,.08); }
.leiste button.an .ic { color: var(--akzent); }
@container fh (max-width: 440px) { .leiste button { padding: 8px 8px; gap: 5px; font-size: .72rem; } .leiste button .ic { width: 16px; height: 16px; } }
/* Am Handy passen fuenf Namen nicht nebeneinander: die nicht gewaehlten Seiten zeigen nur ihr Symbol (Name im aria-label). */
@container fh (max-width: 440px) { .leiste button:not(.an) span { display: none; } .leiste button:not(.an) { flex: 1 1 0; } }
.reiter { display: inline-flex; gap: 2px; padding: 3px; border-radius: 10px; background: rgba(8,16,34,.72); border: 1px solid var(--rand); margin-left: auto; }
.reiter button { padding: 4px 10px; border-radius: 7px; font-size: .72rem; color: var(--leise); font-weight: 600; }
.reiter button:hover { color: var(--text); }
.reiter button.an { color: var(--text); background: color-mix(in srgb, var(--akzent) 26%, transparent); box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--akzent) 70%, transparent); }
.held { position: relative; isolation: isolate; border-radius: 18px; overflow: hidden; min-height: var(--held-hoehe, 244px); padding: 14px; box-sizing: border-box;
        margin-bottom: 10px; border: 1px solid color-mix(in srgb, var(--akzent) 32%, var(--rand));
        background: radial-gradient(80% 120% at 88% 30%, color-mix(in srgb, var(--akzent) 28%, transparent), transparent 65%),
          linear-gradient(160deg, #12203f, #060c19); }
/* Das Bild steht rechts in voller Hoehe und laeuft nach links weich aus: in breiten Kacheln (Modulseite) ohne Kante, in schmalen
   (Handy) ragt es links ueber den Rand und wird dort abgeschnitten. */
.held::before { content: ""; position: absolute; top: 0; right: 0; bottom: 0; aspect-ratio: 16 / 9; z-index: -2;
                background: var(--bild, none) right center / cover no-repeat;
                -webkit-mask-image: linear-gradient(90deg, transparent, #000 40%); mask-image: linear-gradient(90deg, transparent, #000 40%); }
.held::after { content: ""; position: absolute; inset: 0; z-index: -1;
               background: linear-gradient(90deg, rgba(5,10,22,.97) 0%, rgba(5,10,22,.9) 36%, rgba(5,10,22,.4) 64%, rgba(5,10,22,.08) 100%); }
.held .links { position: relative; max-width: 66%; }
.fh.seite .held .links { max-width: 58%; }
/* Die Karte im Bild der Seite FOXcar (seit 0.18.19, _heldKarte): hinter den Zahlen und vor dem Foto, 55 % deckend (Entwurf B). Links ab
   330 px eingeblendet (davor stehen die Zahlen), rechts 400 px vor dem Rand ausgeblendet, bevor das Auto im Foto beginnt (das Foto ist
   16:9 so hoch wie das Bild, rund 526 px breit); hoechstens rund 1100 px breit, die Mitte 50 px links der Mitte des Bildes. Unten vor den
   Kacheln aus. Die Kacheln dunkel wie HAs Rasterkarte (ha-map.ts, forced-dark). Sie liegt ueber dem Verlauf des Bildes (::after) und
   unter allem, was danach kommt; Tippen geht durch. Unter 1100 px Breite bliebe kaum Karte: aus, und ihre Bilder laden dann nicht
   (loading=lazy). Im Bild zum Bau am 11.11. lief sie bei 1280 px noch ueber das Auto. */
.held .heldkarte { position: absolute; inset: 0; z-index: 0; pointer-events: none; overflow: hidden; }
.held .heldkarte[hidden] { display: none; }
.heldkarte .kbild { position: absolute; inset: 0; opacity: .55;
  -webkit-mask-image: linear-gradient(90deg, transparent max(330px, calc(50% - 600px)), #000 max(460px, calc(50% - 470px)), #000 min(calc(100% - 560px), calc(50% + 370px)), transparent min(calc(100% - 400px), calc(50% + 500px)));
  mask-image: linear-gradient(90deg, transparent max(330px, calc(50% - 600px)), #000 max(460px, calc(50% - 470px)), #000 min(calc(100% - 560px), calc(50% + 370px)), transparent min(calc(100% - 400px), calc(50% + 500px))); }
.heldkarte .kbild2 { position: absolute; inset: 0;
  -webkit-mask-image: linear-gradient(180deg, #000 100px, transparent 148px); mask-image: linear-gradient(180deg, #000 100px, transparent 148px); }
.heldkarte .kmitte { position: absolute; left: calc(50% - 50px); top: 64px; width: 0; height: 0; }
.heldkarte .kkacheln img { position: absolute; width: 256px; height: 256px; max-width: none;
  filter: invert(.9) hue-rotate(170deg) brightness(1.5) contrast(1.2) saturate(.3); }
.heldkarte .kmarke { position: absolute; width: 40px; height: 40px; margin: -20px 0 0 -20px; border-radius: 50%; box-shadow: 0 2px 10px rgba(0, 0, 0, .6); }
.heldkarte .kmarke.leer { background: radial-gradient(circle, #c9966a 0 6px, #141a26 7px); }
.heldkarte .kquelle { position: absolute; top: 124px; right: max(566px, calc(50% - 364px)); font-size: .58rem; color: var(--leise); white-space: nowrap; opacity: .85; }
@container fh (max-width: 1099px) { .held .heldkarte { display: none; } }
/* An der Wand aus zwei iPads (seit 0.18.29, Entwurf 13.11.): das Bild ist 600 px breit und reicht bis unten. Die Karte steht oben rechts
   neben dem Ladestand, die Mitte 165 px vor dem rechten Rand und 92 px unter dem oberen, weich auslaufend (Ellipse 175 x 108 px, ueber den
   Kacheln aus), 60 % deckend; "© OpenStreetMap" klein oben rechts in der Ecke. In der unsichtbaren Haelfte des anderen iPads aus (sie liegt
   ueber dem Bild und misst nichts mit), damit das rechte iPad keine Kacheln laedt. */
.fh.teil .held .heldkarte { display: block; }
.fh.teil .held .heldkarte[hidden], .fh.teil .teilseite.aus .held .heldkarte { display: none; }
.fh.teil .heldkarte .kbild { opacity: .6;
  -webkit-mask-image: radial-gradient(ellipse 175px 108px at calc(100% - 165px) 92px, #000 50%, transparent 100%);
  mask-image: radial-gradient(ellipse 175px 108px at calc(100% - 165px) 92px, #000 50%, transparent 100%); }
.fh.teil .heldkarte .kbild2 { -webkit-mask-image: none; mask-image: none; }
.fh.teil .heldkarte .kmitte { left: calc(100% - 165px); top: 92px; }
.fh.teil .heldkarte .kquelle { top: 12px; right: 18px; }
/* Seit 0.18.32 (15.11.: auch in der Uebersicht, leicht durchsichtig):
   in der Uebersicht, sobald eine
   Spalte 520 px breit ist (an der Wand und am Mac mit zwei mal zwei): FOXcar mit der Karte, FOXsun mit dem Energiefluss klein (nur
   Zeichen, Kabel und Lichter; die Werte stehen in den Feldern), 90 % deckend. Schmaler (Handy) bleibt beides aus, die Bilder der Karte
   laden dann nicht (loading=lazy).
   Seit 0.18.33 (15.11.: die Karte deckender, Karte und Fluss hoeher und weiter zur Mitte):
   die Karte 75 % deckend (bis 0.18.32 60 %, im ersten Entwurf 85 %), weich auslaufend in einer Ellipse von
   190 x 110 px, die unter Felder und km-Anzeige reichen darf. Ihre Mitte steht auf 40 % der Hoehe (bis 0.18.32 auf halber) und so weit
   links, dass das Auto gleich rechts neben der km-Anzeige steht: die Anzeige beginnt hinter dem Balken bei 283 px und ist rund 5,8 rem
   breit (gemessen 15.11. am Mac: 283 bis 376 px), die Mitte 28 px hinter ihrem Anfang plus 6,5 rem, so beginnt das Logo des Autos (40 px)
   rund 20 px hinter ihr, auch mit der kleineren Schrift der iPads (dort rund 74 %, das rem mit ihr). Hoechstens bis zur Mitte des
   Bildes (am Mac mit 1720 px). Die Quelle steht unten rechts. */
@container fh (min-width: 520px) { .fh.spalte .held .heldkarte, .fh.spalte .heldfluss { display: block; } }
.fh.spalte .held .heldkarte[hidden] { display: none; }
.fh.spalte .heldkarte .kbild { opacity: .75;
  -webkit-mask-image: radial-gradient(ellipse 190px 110px at max(calc(311px + 6.5rem), 50%) 40%, #000 50%, transparent 100%);
  mask-image: radial-gradient(ellipse 190px 110px at max(calc(311px + 6.5rem), 50%) 40%, #000 50%, transparent 100%); }
.fh.spalte .heldkarte .kbild2 { -webkit-mask-image: none; mask-image: none; }
.fh.spalte .heldkarte .kmitte { left: max(calc(311px + 6.5rem), 50%); top: 40%; }
.fh.spalte .heldkarte .kquelle { top: auto; bottom: 5px; right: 14px; }
/* Der kleine Fluss liegt seit 0.18.33 ueber den Feldern rechts neben den Zahlen (bis 0.18.32 rechts unten neben den Feldern und unter den
   Zahlen; gewuenscht: hoeher und weiter zur Mitte). Hoch: im Band von 16 px unter dem oberen bis 96 px ueber dem unteren
   Rand (darunter die Felder), seit 0.18.34 mit zwei Reihen hoechstens 120 px (bis 0.18.33 176) und oben im Band (hoechstens 14 px unter
   seinem Anfang). Links: ab der Mitte (52 %), mindestens aber 18 px hinter dem Ende der
   Zahlen; wo sie enden, rechnet --zende wie ihre Schrift (dieselbe Formel wie .zahlen .gross) mal ihrer Breite in em (--em, gesetzt in
   _prognoseHeld mit zahlenEm wie in _zahlen), dazu der Rand links (14 px) und die zwei Abstaende zwischen den Zahlen. Rechts bleiben
   8 px, hoechstens 168 px breit (--fb).
   Sind die Zahlen breit (am Wandbildschirm, im Pruefstand gefunden), wird der Fluss schmal, und das Zeichen der Anlage oben in seiner
   Mitte (20 px breit) kaeme unter das Logo des Bereichs (oben rechts: 12 px vom Rand, rund 52 px breit, bis 38 px herunter). Dann rueckt
   der Inhalt 28 px tiefer (padding-top; Prozente rechnen dort in der Breite, wie bei left und width). Die Grenze: die Mitte des Flusses
   mehr als 76 px vor dem rechten Rand (10 px halbes Zeichen, 2 px Luft, 64 px Logo mit Rand); am Mac mit 1280 px bleibt er oben. */
.heldfluss { display: none; position: absolute; z-index: 0; opacity: .9; pointer-events: none; box-sizing: border-box;
  --zende: calc(14px + clamp(1.3rem, calc((94.8cqi - 30px) / var(--em, 9.3) * .95), 2.7rem) * var(--em, 9.3) + 2 * clamp(8px, 2.6cqi, 18px));
  --fl: max(52%, calc(var(--zende) + 18px)); --fb: min(168px, calc(100% - 8px - var(--fl))); --band: calc(100% - 16px - 96px);
  left: var(--fl); width: var(--fb);
  top: calc(16px + min(14px, (var(--band) - min(120px, var(--band))) / 2)); height: min(120px, var(--band));
  padding-top: clamp(0px, calc((var(--fl) + var(--fb) / 2 + 76px - 100%) * 1000), 28px); }
.heldfluss .flussfeld { height: 100%; min-height: 0; }
.heldfluss .knoten { padding: 4px; gap: 0; border-radius: 50%; background: rgba(8, 18, 40, .72); }
.heldfluss .knoten > div, .heldfluss .knoten.anlage, .heldfluss .flusspille { display: none; }
.heldfluss .knoten .ic { width: 18px; height: 18px; }
.heldfluss .geraet { width: 24px; height: 32px; }
.heldfluss .knoten.haus { box-shadow: 0 0 0 2px rgba(42, 184, 255, .14), 0 0 10px rgba(42, 184, 255, .45); }
.heldfluss .kabel.h.an { height: 2px; margin-top: -1px; }
.heldfluss .kabel.v.an { width: 2px; margin-left: -1px; }
.heldfluss .kabel.v.an { width: 2px; margin-left: -1px; }
.heldfluss .licht .strich, .heldfluss .licht .kopf { stroke-width: 1.5; }
.heldfluss .licht .schein { stroke-width: 3; }
.held .gross { font-size: 2.7rem; font-weight: 800; line-height: 1.05; margin-top: 8px; text-shadow: 0 0 26px var(--glanz); white-space: nowrap; }
.held .gross small { font-size: 1.05rem; font-weight: 650; margin-left: 4px; }
.held .gross .weite { font-size: 1.25rem; font-weight: 700; margin-left: 14px; }
.held .gross .ca { font-size: .6em; font-weight: 700; color: var(--leise); margin-right: 3px; text-shadow: none; }
/* Ladeziel und Reichweite am Ziel (seit 0.18.10) gelb neben Ladestand und Reichweite, der Pfeil leise. Passt die Zeile nicht, steht
   die Reichweite in einer zweiten Zeile, ohne Einzug. */
.held .gross.mitziel { display: flex; flex-wrap: wrap; align-items: baseline; column-gap: 14px; white-space: normal; }
.held .gross.mitziel > span { white-space: nowrap; }
.held .gross.mitziel .weite { margin-left: 0; }
.held .gross .zu { color: var(--gelb); }
.held .gross .zu i { font-style: normal; color: var(--leise); }
.held .gross .paar .zu { font-size: 1.25rem; font-weight: 700; }
/* In den Spalten der Uebersicht waechst das Bild nicht (alle Bilder gleich hoch, die Wand ohne Rollen): rechts neben der Zahl oben das
   Ziel, darunter die Reichweiten, beide zusammen so hoch wie die Zahl. */
.fh.spalte .held .gross.mitziel { display: grid; grid-template-columns: auto auto; grid-template-areas: "zahl ziel" "zahl weite";
  justify-content: start; align-items: end; column-gap: 7px; row-gap: 0; }
.fh.spalte .held .gross.mitziel .paar { display: contents; }
.fh.spalte .held .gross.mitziel .zahl { grid-area: zahl; }
.fh.spalte .held .gross.mitziel .ziel { grid-area: ziel; }
.fh.spalte .held .gross.mitziel .weite { grid-area: weite; }
.fh.spalte .held .gross.mitziel .ziel, .fh.spalte .held .gross.mitziel .weite { font-size: 1rem; line-height: 1.15; }
/* Ist die Spalte dafuer zu schmal (bis 340 px: die Uebersicht am Mac zu viert, Handys unter 375 px), zeigt die Ecke daneben nur das
   Funksymbol in seiner Farbe; mit Text laege sie ueber der Reichweite (gemessen 08.11. bei 303 px Kartenbreite). */
@container fh (max-width: 340px) { .fh.spalte .held:has(> .links > .gross.mitziel) > .eckwert > div { display: none; } }
.held .gross.fehlt { color: var(--leise); text-shadow: none; }
.held .unter { color: var(--leise); font-size: .8rem; margin-top: 4px; }
.held .unter .lsquelle { display: inline-flex; vertical-align: -3px; margin-left: 6px; color: var(--leise); --mdc-icon-size: 15px; }
.held .unter .lsquelle .ic { width: 15px; height: 15px; }
/* Alle Bilder gleich hoch (Betreiber 26.10.), je Ansicht: die Spalten der Uebersicht 244 px, die Seiten 296 px (dort traegt
   FOXsun die Prognose-Saeulen, am Handy und mit gestoerter Statistik bis 292 px). Der Titel im Bild bricht nicht um, der Untertitel kuerzt mit "…". */
.fh.seite { --held-hoehe: 296px; }
.held .kkopf { flex-wrap: nowrap; }
.datum { position: absolute; top: 14px; right: 14px; text-align: center; background: rgba(6,12,26,.72); border: 1px solid var(--rand);
         border-radius: 10px; padding: 5px 12px; font-size: .72rem; color: var(--leise); backdrop-filter: blur(6px); }
.datum b { display: block; color: var(--text); font-size: .8rem; }
@container fh (max-width: 440px) { .datum { display: none; } .held .links, .fh.seite .held .links { max-width: 80%; } }
.kachel { background: linear-gradient(180deg, rgba(16,30,60,.78), rgba(9,18,38,.86)); border: 1px solid var(--rand); border-radius: 16px;
          padding: 12px; min-width: 0; position: relative; box-sizing: border-box; box-shadow: inset 0 1px 0 rgba(255,255,255,.04); }
.kachel.aktiv { border-color: color-mix(in srgb, var(--an) 75%, transparent); box-shadow: 0 0 16px color-mix(in srgb, var(--an) 26%, transparent); }
.kkopf { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 10px; min-width: 0; }
.kic { flex: none; width: 36px; height: 36px; display: grid; place-items: center; border-radius: 11px; color: var(--akzent);
       background: color-mix(in srgb, var(--akzent) 12%, transparent); border: 1px solid color-mix(in srgb, var(--akzent) 48%, transparent);
       box-shadow: 0 0 14px color-mix(in srgb, var(--akzent) 24%, transparent); }
.kic .ic { width: 20px; height: 20px; }
.ktitel { min-width: 0; flex: 1 1 auto; }
.ktitel b { display: block; font-size: 1.04rem; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ktitel small { display: block; color: var(--leise); font-size: .75rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kkopf .pille, .kkopf > .zustand { margin-left: auto; margin-top: 0; }
.pille { font-size: .72rem; color: var(--leise); border: 1px solid var(--rand); border-radius: 999px; padding: 3px 10px; white-space: nowrap; background: rgba(255,255,255,.03); }
.pille.kmstand b { color: var(--text); font-weight: 650; }
.punkt { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: var(--gruen); box-shadow: 0 0 8px var(--gruen); margin-right: 6px; vertical-align: 1px; }
.punkt.aus { background: #66748c; box-shadow: none; }
.punkt.warn { background: var(--gelb); box-shadow: 0 0 8px var(--gelb); }
.punkt.rot { background: var(--rot); box-shadow: 0 0 8px var(--rot); }
.punkt.puls { animation: puls 1.6s ease-in-out infinite; }
.ktitel .ohnemeldung { color: var(--orange); }
.ktitel .omschmal { display: none; }
@container fh (max-width: 480px) { .ktitel .ombreit { display: none; } .ktitel .omschmal { display: inline; } }
@keyframes puls { 50% { opacity: .35; } }
@keyframes fuellen { to { inset: 0 0 0 0; } }
.balken { height: 7px; border-radius: 4px; background: rgba(255,255,255,.09); margin-top: 10px; overflow: hidden; max-width: 260px; }
/* Seit 0.18.15 der km-Stand neben dem Balken (Uebersicht): die Reihe ist so hoch wie der Balken, der Text ragt darueber hinaus. */
.balkenreihe { display: flex; align-items: center; gap: 8px; height: 7px; margin-top: 10px; }
.balkenreihe > .balken { flex: 1 1 auto; margin-top: 0; min-width: 60px; }
.kmneben { flex: none; font-size: .74rem; color: var(--leise); white-space: nowrap; line-height: 1; }
.kmneben b { color: var(--text); font-weight: 650; }
.balken > div { height: 100%; background: linear-gradient(90deg, #22c55e, var(--gruen)); box-shadow: 0 0 10px rgba(57,217,138,.6); }
/* Seit 0.8.12 das Licht der Wallbox im Balken unter dem Ladestand, wie die LED-Leiste der Elli (balkenLicht). */
.balken[data-leiste] { position: relative; }
.balken[data-leiste]::after { content: ""; position: absolute; top: 0; bottom: 0; left: 0; width: 100%; border-radius: inherit; }
.balken[data-leiste="laedt"]::after { width: 35%; background: linear-gradient(90deg, transparent, var(--gruen) 60%, #eafff4 85%, transparent); animation: lauflicht 1.8s linear infinite; }
.balken[data-leiste="pause"]::after, .balken[data-leiste="stoerung"]::after { left: 42%; width: 16%; animation: puls 1.6s ease-in-out infinite; }
.balken[data-leiste="pause"]::after { background: var(--gruen); }
.balken[data-leiste="stoerung"]::after { background: var(--orange); }
.balken[data-leiste="startet"]::after { background: rgba(255, 255, 255, .8); }
.balken[data-leiste="update"]::after { background: var(--gelb); animation: puls 1.6s ease-in-out infinite; }
@keyframes lauflicht { from { transform: translateX(-100%); } to { transform: translateX(286%); } }
@media (prefers-reduced-motion: reduce) {
  .balken[data-leiste]::after { animation: none; }
  .balken[data-leiste="laedt"]::after { width: 100%; transform: none; background: var(--gruen); opacity: .55; }
}
/* Seit 0.8.14 die Tagesbilanz in der Uebersicht FOXsun, seit 0.8.16 als drei gleich grosse Zahlen nebeneinander (Prognose, Netz,
   Sonne/Speicher; _zahlen), darunter je ihr Name, dann eine Zeile mit dem Balken, gruen Sonne und Speicher, rot das Netz, und
   "verbraucht". Untereinander ist kein Platz (alle Bilder gleich hoch, das Wandtablet mit der Bahn ohne Rollen), darum nehmen die
   Zahlen die ganze Breite, auch ueber das Foto. In vier Spalten brechen die Namen um; dort wachsen alle Bilder gleich. */
.held .zahlen { display: flex; gap: 0 clamp(8px, 2.6cqi, 18px); margin-top: 8px; }
.held .zahlen .zahl { flex: 0 1 auto; }
.fh .held .zahlen .gross { margin-top: 0; font-size: clamp(1.3rem, calc((94.8cqi - 30px) / var(--em, 9.3) * .95), 2.7rem); }
.fh .held .zahlen .gross small { font-size: .39em; margin-left: .12em; }
.held .zahlen .zahl > span { display: block; margin-top: 2px; color: var(--leise); font-size: .72rem; line-height: 15px; }
.held .zahlen .zahl > span > span { white-space: nowrap; }
.held .zahlen i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 5px; vertical-align: 1px; }
.held .zahlen i.eigen { background: var(--gruen); }
.held .zahlen i.netz { background: var(--rot); }
.fh.sun.spalte .held .links:has(> .zahlen) { max-width: none; }
.held .bilanz { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 10px; margin-top: 3px; font-size: .7rem; line-height: 14px; color: var(--leise); }
.held .bilanz .balken { display: flex; flex: 1 1 40px; min-width: 40px; max-width: 140px; margin-top: 0; }
.held .bilanz .balken > .netz { background: var(--rot); box-shadow: 0 0 10px color-mix(in srgb, var(--rot) 55%, transparent); }
.held .bilanz span { white-space: nowrap; }
/* Am Handy (eine Spalte, alle Bilder gleich hoch) passen Untertitel mit "morgen" und Bilanz nur ueber die ganze Breite in je eine
   Zeile; so auch in vier Spalten der Untertitel (gemessen 31.10., auch mit "morgen 12,3 kWh"). */
@container fh (max-width: 440px) { .fh.sun.spalte .held .links { max-width: none; } }
.balken + .minis, .grosswert + .minis { margin-top: 10px; }
.dia { display: grid; grid-template-columns: 26px minmax(0, 1fr); grid-template-rows: var(--h) auto; column-gap: 5px; row-gap: 3px; margin-top: 10px; }
.dia .y { position: relative; }
.dia .y span { position: absolute; right: 0; transform: translateY(50%); font-size: .62rem; color: var(--leise); }
.dia .feld { position: relative; }
.dia .gitter i { position: absolute; left: 0; right: 0; height: 1px; background: rgba(255,255,255,.07); }
.dia .reihe { position: absolute; inset: 0; display: flex; align-items: flex-end; gap: 2px; }
.dia .s { flex: 1; height: 100%; position: relative; min-width: 0; }
.dia .s b { position: absolute; bottom: 0; left: 8%; right: 8%; border-radius: 2px 2px 0 0; }
.dia .s b.vorn { background: linear-gradient(180deg, var(--hell), var(--akzent)); box-shadow: 0 0 6px var(--glanz); }
.dia .s.doppelt b.vorn { left: 30%; right: 30%; }
.dia .s b.hinten { background: color-mix(in srgb, var(--hell) 16%, transparent); border: 1px solid color-mix(in srgb, var(--hell) 50%, transparent); border-bottom: 0; }
.dia .s b.teil { border-radius: 0; opacity: .62; }
/* Seit 0.18.35 der Verbrauch als Stapel vorn (aus der Anlage gruen, aus dem Netz rot), deckend; der oberste Teil rund. Darueber in der
   Kachel das Blaettern (wie im Rueckblick von FOXcar, kleiner) und die beiden Summen. */
.dia .s.stapelvorn b.teil { opacity: 1; }
.dia .s.stapelvorn b.teil.oben { border-radius: 2px 2px 0 0; }
.kachel .blaettern { margin: 4px 0 2px; gap: 6px; }
.kachel .blaettern button { width: 32px; height: 32px; }
.kachel .blaettern .zeitname { min-width: 0; flex: 1 1 auto; }
.kachel .blaettern .kalknopf { margin-left: 2px; }
.kachel .blaettern .jetztknopf { width: auto; height: 32px; padding: 0 10px; }
.kachel .anteile { display: flex; flex-wrap: wrap; gap: 2px 12px; }
.kachel .anteile i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 5px; vertical-align: 1px; }
.dia .s.paar b.vorn { left: 6%; right: 52%; }
.dia .s.paar b.zweite { left: 52%; right: 6%; background: linear-gradient(180deg, #a8f5cd, var(--gruen)); box-shadow: 0 0 6px rgba(57,217,138,.5); }
.dia .s.jetzt::after { content: ""; position: absolute; left: 50%; top: 0; bottom: 0; border-left: 1px dashed rgba(255,255,255,.55); }
.dia .x { display: flex; gap: 2px; }
.dia .x span { flex: 1; width: 0; display: flex; justify-content: center; font-size: .62rem; color: var(--leise); white-space: nowrap; }
.legende-zeile { display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: .7rem; color: var(--leise); margin-top: 6px; }
.legende-zeile i { display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
.leer { color: var(--leise); font-size: .78rem; padding: 18px 0; text-align: center; }
.leer.klein { padding: 4px 0 0; font-size: .7rem; text-align: left; }
.raster { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; }
@container fh (min-width: 640px) {
  .raster.zwei, .raster.drei { grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr); }
  .raster.zwei > .breit, .raster.drei > .breit { grid-column: 1 / -1; }
  .raster.zwei > .hoch, .raster.drei > .hoch { grid-row: span 2; }
}
/* Seit 0.18.39 auf der Seite FOXsun in drei Spalten die Prognose oben rechts neben dem Verbrauch; Energie und Speicher setzt das Raster
   darunter (20.11.: die Zeile schlanker). Bis
   0.18.38 standen Verbrauch und Prognose uebereinander (je 267 px bei 1728 px Fenster) und gaben die Hoehe vor; Energie (126 px) und
   Speicher (183 px) daneben waren halb leer. Jetzt ist die untere Reihe so hoch, wie der Speicher braucht: 460 statt 544 px. In zwei
   Spalten, am Handy und an der Wand (zwei Spalten, rechts Verbrauch neben Energie) bleibt die Folge wie bisher. */
@container fh (min-width: 1100px) {
  .raster.drei { grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr) minmax(0, 1fr); }
  .raster.drei > .prognosekachel { grid-column: 3; grid-row: 1; }
}
.abschnitt { font-size: .78rem; color: var(--leise); text-transform: uppercase; letter-spacing: .1em; margin: 16px 2px 8px; font-weight: 700; }
.unterraster { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; }
.unterraster > div { min-width: 0; }
.unterraster h3 { margin: 0 0 2px; font-size: .78rem; color: var(--leise); font-weight: 600; letter-spacing: .03em; }
/* Energiefluss seit 0.18.31, seit 0.18.34 in zwei Reihen (oben 25 %, unten 75 %; 15.11.: das Haus als Knotenpunkt in der Mitte):
   oben Solar links, die Anlage in der Mitte mit ihrem Speicher rechts
   daneben; unten Netz links, das Haus in der Mitte als Knoten (blau umrandet wie bis 0.18.33 der Verteilpunkt), das Auto rechts. Die
   Kabel sind Streifen unter den Kaesten (gestrichelt ohne Strom, getoent mit Strom); darin laufen die Lichter (seit 0.18.36 wie das Lauflicht von FOXcar),
   in Flussrichtung und in der Farbe der Herkunft: gelb nur Sonne, gruen Sonne und Speicher, blau nur Speicher, rot Netz. Am Mac fuellt
   das Feld die Kachel (zwei Reihen hoch), an der Wand ist es 220 px hoch (bis 0.18.33 300), am Handy 260 px (bis 0.18.33 340). */
.flussfeld { position: relative; height: 220px; }
.flusskachel { display: flex; flex-direction: column; }
.flusskachel > .flussfeld { flex: 1 1 auto; height: auto; min-height: 220px; }
.kabel { position: absolute; z-index: 0; display: block; border-radius: 2px; }
.kabel.h { height: 2px; margin-top: -1px; }
.kabel.v { width: 2px; margin-left: -1px; }
.kabel.h.ruht { background: repeating-linear-gradient(90deg, rgba(110,150,210,.32) 0 4px, transparent 4px 10px); }
.kabel.v.ruht { background: repeating-linear-gradient(180deg, rgba(110,150,210,.32) 0 4px, transparent 4px 10px); }
.k-sonne { left: 10%; width: 40%; top: 25%; }
.k-anlage { left: 50%; top: 25%; height: 50%; }
.k-netz { left: 10%; width: 40%; top: 75%; }
.k-auto { left: 50%; width: 40%; top: 75%; }
.kabel.h.an { height: 4px; margin-top: -2px; }
.kabel.v.an { width: 4px; margin-left: -2px; }
/* Die Lichter seit 0.18.36 wie das Lauflicht im Ladebalken von FOXcar (15.11.):
   ein weicher Verlauf im Kabel (durchsichtig, die Farbe der Herkunft, ein fast weisser
   Kopf, durchsichtig), 35 % so lang wie das Kabel, das Kabel schneidet ihn ab. Waagerecht dieselben Bilder wie FOXcar (lauflicht, 1,8 s),
   senkrecht lauflicht-v (2,1 s); gegen die Richtung (zurueck) gespiegelt und rueckwaerts. Bis 0.18.35 waren es drei Striche als SVG-Pfade
   ueber dem Feld (Schein, Strich, weisser Kopf): in der verzerrten Flaeche stufig, senkrecht dicker als waagerecht. */
.kabel.an { overflow: hidden; }
.kabel.an.f-sonne { --licht: var(--gelb); --kopf: #fff4d6; background: rgba(255,209,102,.24); box-shadow: 0 0 8px rgba(255,209,102,.32); }
.kabel.an.f-gemischt { --licht: var(--gruen); --kopf: #eafff4; background: rgba(57,217,138,.24); box-shadow: 0 0 8px rgba(57,217,138,.32); }
.kabel.an.f-speicher { --licht: var(--blau); --kopf: #e4f6ff; background: rgba(42,184,255,.24); box-shadow: 0 0 8px rgba(42,184,255,.32); }
.kabel.an.f-netz { --licht: var(--rot); --kopf: #ffe6e2; background: rgba(255,91,77,.24); box-shadow: 0 0 8px rgba(255,91,77,.32); }
.kabel.an::after { content: ""; position: absolute; border-radius: inherit; animation-timing-function: linear; animation-iteration-count: infinite; }
.kabel.h.an::after { top: 0; bottom: 0; left: 0; width: 35%; animation-name: lauflicht; animation-duration: 1.8s;
  background: linear-gradient(90deg, transparent, var(--licht) 60%, var(--kopf) 85%, transparent); }
.kabel.h.an.zurueck::after { background: linear-gradient(270deg, transparent, var(--licht) 60%, var(--kopf) 85%, transparent); animation-direction: reverse; }
.kabel.v.an::after { left: 0; right: 0; top: 0; height: 35%; animation-name: lauflicht-v; animation-duration: 2.1s;
  background: linear-gradient(180deg, transparent, var(--licht) 60%, var(--kopf) 85%, transparent); }
.kabel.v.an.zurueck::after { background: linear-gradient(0deg, transparent, var(--licht) 60%, var(--kopf) 85%, transparent); animation-direction: reverse; }
@keyframes lauflicht-v { from { transform: translateY(-100%); } to { transform: translateY(286%); } }
@media (prefers-reduced-motion: reduce) { .kabel.an::after { animation: none; display: none; } }
.knoten { position: absolute; z-index: 1; display: flex; align-items: center; gap: 8px; padding: 7px 10px; box-sizing: border-box; white-space: nowrap;
          background: #0a1630; border: 1px solid rgba(70,150,255,.32); border-radius: 12px; box-shadow: 0 0 16px rgba(30,130,255,.16); }
.knoten .ic { width: 24px; height: 24px; color: var(--hell); }
.knoten > div { min-width: 0; }
.knoten small { display: block; color: var(--leise); font-size: .68rem; letter-spacing: .02em; }
.knoten b { display: block; font-size: 1.02rem; font-weight: 750; }
.knoten em { display: block; font-style: normal; color: var(--leise); font-size: .68rem; white-space: normal; }
.knoten.sonne { left: 1%; top: 25%; transform: translateY(-50%); }
/* Die Strings (seit 0.18.37) unter der Leistung im Kasten Solar: je Zeile ein Punkt in der Farbe der Flaeche, der Name und die Leistung. */
.knoten .strings { display: block; margin-top: 3px; }
.knoten .strings i { display: block; font-style: normal; font-size: .68rem; line-height: 1.4; color: var(--leise); white-space: nowrap; }
.knoten .strings i b { display: inline; font-size: .68rem; font-weight: 650; color: var(--text); }
.knoten .strings i::before { content: ""; display: inline-block; width: 7px; height: 7px; margin-right: 5px; border-radius: 50%; background: var(--f);
  box-shadow: 0 0 6px var(--f); }
.knoten.netz { left: 1%; top: 75%; transform: translateY(-50%); }
.knoten.haus { left: 50%; top: 75%; transform: translate(-50%, -50%); border-color: rgba(42,184,255,.62);
               box-shadow: 0 0 0 3px rgba(42,184,255,.10), 0 0 18px rgba(42,184,255,.38); }
.knoten.auto { right: 1%; top: 75%; transform: translateY(-50%); }
/* Der Speicher seit 0.18.62 als Ring mit dem Ladestand (27.11.: vorher ueberwog er das Bild), der Kasten so breit wie sein
   Inhalt; bis 0.18.61 reichte er bis zum rechten Rand (right: 1%), mit der Prozentzahl in 1,3rem, dem Zustand als Marke und einem Balken. */
.knoten.anlage { left: calc(50% + 34px); top: 25%; transform: translateY(-50%); padding: 6px 12px 6px 6px; gap: 9px; }
.knoten.anlage > div { flex: 0 1 auto; }
.knoten.anlage b { font-size: .95rem; line-height: 1.2; }
.socring { flex: none; width: 50px; height: 50px; overflow: visible; }
.socring .sgrund { fill: rgba(8,18,40,.55); stroke: rgba(255,255,255,.1); stroke-width: 5; }
.socring .sbogen { fill: none; stroke: var(--blau); stroke-width: 5; stroke-linecap: round; filter: drop-shadow(0 0 4px rgba(42,184,255,.65)); }
.socring text { fill: var(--blau); font-size: 14px; font-weight: 800; font-family: inherit; }
.socring .spro { font-size: 8px; font-weight: 700; }
b.akzent { color: var(--hell); }
b.rot { color: var(--rot); }
b.gruen { color: var(--gruen); }
b.orange { color: var(--orange); }
b.blau { color: var(--blau); }
/* Die Anlage im Energiefluss, hochkant: seit 0.18.86 (Stufe 5e) ein Bild nur aus der Konfiguration (anlage_bild, Klasse bild, mit dem
   blauen Schein), sonst ein gezeichneter Kasten wie bis 0.18.35 (heller Korpus mit Anzeige). Von 0.18.36 bis 0.18.85 stand das Bild der
   Anlage des Betreibers fest in der Karte. */
.geraet { position: absolute; left: 50%; top: 25%; z-index: 1; width: 56px; height: 75px; transform: translate(-50%, -50%); }
.geraet.bild { background: var(--anlage) center / contain no-repeat; filter: drop-shadow(0 0 12px rgba(60,170,255,.45)); }
.geraet:not(.bild) { border-radius: 10px; background: linear-gradient(180deg, #f6f8fc, #aeb9ca);
  box-shadow: 0 0 22px rgba(60,170,255,.5), inset 0 -8px 12px rgba(0,0,0,.18); }
.geraet:not(.bild)::before { content: ""; position: absolute; left: 20%; right: 20%; top: 14%; height: 6px; border-radius: 3px; background: #15233d; }
.geraet:not(.bild)::after { content: ""; position: absolute; left: 32%; right: 32%; top: calc(14% + 2px); height: 2px; border-radius: 1px; background: #2ad1ff;
  box-shadow: 0 0 6px #2ad1ff; }
.heldfluss .geraet:not(.bild) { border-radius: 5px; } .heldfluss .geraet:not(.bild)::before { height: 3px; }
.heldfluss .geraet:not(.bild)::after { top: calc(14% + 1px); height: 1px; }
/* Schmal (Handy): kleinere Kaesten und ein hoeheres Feld, damit die Kabel sichtbar bleiben; an der Wand und am Mac gilt das nicht. Seit
   0.18.34 stehen Netz, Haus und Auto hier hochkant (Zeichen ueber dem Text): in einer Reihe stiessen sie sonst bei 375 px aneinander. */
@container fh (max-width: 440px) {
  .flussfeld, .flusskachel > .flussfeld { min-height: 260px; }
  .knoten.netz, .knoten.haus, .knoten.auto { flex-direction: column; gap: 3px; padding: 6px 7px; text-align: center; }
  .knoten { padding: 6px 8px; gap: 6px; }
  .knoten .ic { width: 20px; height: 20px; }
  .knoten b { font-size: .92rem; }
  /* seit 0.18.62 der Speicher hier hochkant (Ring ueber dem Text, ohne das Wort Speicher), sonst laeuft er bei 375 px ueber den Rand */
  .knoten.anlage { left: calc(50% + 28px); right: 1%; padding: 6px; gap: 3px; flex-direction: column; text-align: center; }
  .knoten.anlage small { display: none; }
  .knoten.anlage b { font-size: .8rem; }
  .knoten.anlage b, .knoten.anlage em { white-space: nowrap; }
  .socring { width: 38px; height: 38px; }
  .geraet { width: 45px; height: 60px; } /* seit 0.18.36 das Bild der Anlage hier kleiner, sonst stoesst der Speicher daran */
  /* seit 0.18.37 mit Strings auch Solar hochkant, sonst deckt der Kasten die Anlage; die Zeilen der Strings bleiben linksbuendig */
  .knoten.sonne.mit-strings { flex-direction: column; gap: 3px; padding: 6px 7px; text-align: center; }
  .knoten.sonne.mit-strings .strings i { text-align: left; }
}
.flusspille { position: absolute; left: 50%; top: 50%; z-index: 2; transform: translate(-50%, -50%); font-size: .72rem; font-weight: 650; white-space: nowrap;
              color: #c4ecff; background: #08223d; border: 1px solid rgba(42,184,255,.6); border-radius: 999px; padding: 2px 9px; box-shadow: 0 0 10px rgba(42,184,255,.35); }
.flusspille.f-sonne { color: #ffe9b3; background: #2a220a; border-color: rgba(255,209,102,.6); box-shadow: 0 0 10px rgba(255,209,102,.3); }
.flusspille.f-gemischt { color: #c9f7df; background: #0b2a1d; border-color: rgba(57,217,138,.6); box-shadow: 0 0 10px rgba(57,217,138,.3); }
.flusspille.f-netz { color: #ffd2cd; background: #2d0f0c; border-color: rgba(255,91,77,.6); box-shadow: 0 0 10px rgba(255,91,77,.3); }
.minis { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.minis.vier { grid-template-columns: repeat(4, minmax(0, 1fr)); }
/* Seit 0.18.46: unter "Diese Ladung" (nur Laden) die Klimatisierung dieser Ladung, orange. */
.mklima { display: flex; align-items: center; justify-content: flex-end; gap: 6px; margin: 6px 2px 0; font-size: .74rem; font-weight: 650; color: var(--orange); }
.mklima .ic { width: 13px; height: 13px; }
.mini { border: 1px solid var(--rand); border-radius: 12px; padding: 8px 9px; background: rgba(255,255,255,.025); min-width: 0; }
.mini small { display: block; color: var(--leise); font-size: .68rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mini b { display: block; font-size: 1rem; font-weight: 750; margin-top: 3px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mini b small.einheit { display: inline; font-size: .68em; font-weight: 600; color: var(--leise); }
@container fh (max-width: 440px) { .minis { gap: 6px; } .minis.vier { grid-template-columns: repeat(2, minmax(0, 1fr)); } .mini { padding: 7px 7px; }
  .mini b { font-size: .88rem; } .knoten em { font-size: .64rem; } }
.grosswert { font-size: 1.7rem; font-weight: 800; line-height: 1.1; }
.grosswert.fehlt { color: var(--leise); }
.grosswert small { font-size: .9rem; font-weight: 600; margin-left: 3px; }
.grosswert + .fuss { margin-top: 2px; }
.zweiwerte { display: flex; flex-wrap: wrap; gap: 4px 16px; }
.zweiwerte .grosswert { font-size: 1.35rem; }
.zweiwerte span { display: block; color: var(--leise); font-size: .68rem; }
.fuss { color: var(--leise); font-size: .72rem; margin-top: 8px; }
.statusreihe { position: relative; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; margin-top: 14px; max-width: 72%; }
/* Das Haus mit Hausschaltern: fuenf Felder, dafuer etwas breiter. */
.statusreihe.fuenf { grid-template-columns: repeat(5, minmax(0, 1fr)); max-width: 86%; }
/* FOXcar mit fuenf Feldern (seit 0.8.17): die Spalten nach ihrem Inhalt; gleich breit schnitte "zum Abstecken" schon am Handy
   mit 430 px ab. */
.fh.car .held .statusreihe.fuenf { grid-template-columns: repeat(5, minmax(0, auto)); }
/* Der einzelne Hausschalter (seit 0.8.6): an haelt man das Feld zum Ausschalten, es fuellt sich wie der Knopf im Popup; solange
   der Befehl laeuft, pulsiert es. */
.statusreihe > button.halten { position: relative; overflow: hidden; isolation: isolate; touch-action: none; user-select: none; -webkit-user-select: none;
  -webkit-touch-callout: none; }
.statusreihe > button.halten::after { content: ""; position: absolute; inset: 0 100% 0 0; z-index: -1; background: color-mix(in srgb, var(--akzent) 45%, transparent); }
.statusreihe > button.halten.haelt::after { animation: fuellen var(--halten, 1000ms) linear forwards; }
.statusreihe > button.halten.voll { border-color: var(--hell); }
.statusreihe > button.sendet { animation: puls 1.2s ease-in-out infinite; }
/* Der Hinweis eines Felds in FOXcar (seit 0.8.9): kurz ueber der Reihe und ganz zu lesen, etwa dass eine Pause die Ladung offen
   laesst. Er liegt ueber dem Bild und schiebt nichts. */
.statusreihe > .feldtext { position: absolute; left: 0; right: 0; bottom: calc(100% + 6px); z-index: 2; margin: 0; padding: 7px 10px;
  border-radius: 11px; font-size: .74rem; line-height: 1.35; color: var(--text); background: rgba(5,11,24,.9);
  border: 1px solid color-mix(in srgb, var(--akzent) 45%, transparent); backdrop-filter: blur(4px); }
@container fh (max-width: 440px) { .statusreihe, .statusreihe.fuenf { max-width: none; } }
.statusreihe > div, .statusreihe > button { text-align: center; min-width: 0; padding: 7px 2px 6px; border-radius: 11px; background: rgba(5,11,24,.62); border: 1px solid rgba(96,150,255,.12); backdrop-filter: blur(4px); }
.statusreihe .ic { display: block; margin: 0 auto 4px; width: 24px; height: 24px; color: var(--leise); }
.statusreihe .an .ic { color: var(--gruen); filter: drop-shadow(0 0 6px var(--gruen)); }
/* Seit 0.18.45: heizt das Auto an der Box, das Feld Laden orange statt gruen (Ladeart). */
.statusreihe .warm .ic { color: var(--orange); filter: drop-shadow(0 0 6px var(--orange)); }
.statusreihe .rot .ic { color: var(--rot); filter: drop-shadow(0 0 6px var(--rot)); }
.statusreihe b { display: block; font-size: .74rem; font-weight: 650; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.statusreihe span { display: block; color: var(--leise); font-size: .68rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.liste { display: flex; flex-direction: column; gap: 6px; }
.zeile { display: flex; align-items: center; gap: 10px; padding: 8px 10px; border: 1px solid var(--rand); border-radius: 12px; background: rgba(255,255,255,.02); min-width: 0; }
.zeile .ic { width: 20px; height: 20px; color: var(--hell); }
.zeile span { color: var(--leise); font-size: .8rem; white-space: nowrap; }
.zeile b { margin-left: auto; font-size: .86rem; font-weight: 650; text-align: right; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.zeitleiste { list-style: none; margin: 4px 0 0 6px; padding: 0 0 0 16px; border-left: 2px solid var(--rand); display: flex; flex-direction: column; gap: 9px; }
.zeitleiste li { position: relative; font-size: .82rem; display: flex; flex-wrap: wrap; gap: 2px 10px; align-items: baseline; }
.zeitleiste li::before { content: ""; position: absolute; left: -22px; top: .35em; width: 10px; height: 10px; border-radius: 50%; background: var(--akzent); box-shadow: 0 0 8px var(--glanz); }
.zeitleiste li.vorher::before { background: #3a4a66; box-shadow: none; }
.zeitleiste time { color: var(--leise); font-variant-numeric: tabular-nums; min-width: 42px; }
.zeitleiste span { color: var(--leise); font-size: .72rem; }
.statusreihe .geplant .ic { color: var(--gelb); }
.statusreihe .fertig .ic { color: var(--blau); filter: drop-shadow(0 0 6px var(--blau)); }
/* Die Geraete im FOXdev-Bild sind Knoepfe (seit 0.7.0, ein Tipp oeffnet das Geraete-Popup); sie sehen aus wie die anderen
   Felder. Der Name bricht in der schmalen Spalte auf zwei Zeilen um, statt die Ziffer abzuschneiden ("Waschma-schine 2"). */
.statusreihe > button { display: flex; flex-direction: column; align-items: center; justify-content: flex-start; width: 100%; cursor: pointer;
                        transition: border-color .15s, background .15s; }
.statusreihe > button > b, .statusreihe > button > span { align-self: stretch; }
/* Vier gleich breite Felder, auch in der schmalen Spalte (dort richten sich die anderen Bilder nach ihrem Inhalt): die Namen
   brechen gleichmaessig um, und die Symbole stehen auf einer Hoehe. */
.fh.dev .held .statusreihe { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.statusreihe > button:hover { border-color: color-mix(in srgb, var(--akzent) 70%, transparent); }
.statusreihe > button:active { background: color-mix(in srgb, var(--akzent) 20%, rgba(5,11,24,.62)); }
.fh.dev .statusreihe > button span { white-space: normal; overflow-wrap: anywhere; hyphens: auto; -webkit-hyphens: auto; line-height: 1.2;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
/* Die Anzeigetafel (seit 0.18.76, Abschnitt vor FoxhomeDevCard). A an der Wand rechts neben der Zahl, frei ueber dem Foto (Betreiber
   08.12.: "ohne den rahmen, so das die bubbles frei schweben", dazu "Helle Texte"): unter dem Logo wie das Eckfeld beim Haus, 330 px
   breit, die Reihe der Karte damit rund 310 px und in ihrer schmalen Form (unter 460 px, auch in WebKit unter Zoom 1,35). Hell machen
   ihre Texte die Farbe aus HAs Thema (--secondary-text-color) und was sie erben (Schrift, Schatten). Die Zahlen bleiben links davon. */
.fh.spalte .held > .tafelplatz { position: absolute; top: 46px; right: 12px; z-index: 1; width: 330px; box-sizing: border-box; padding: 9px 10px 7px;
  --secondary-text-color: #f1f5ff; font-weight: 650; text-shadow: 0 1px 2px rgba(0,0,0,.95), 0 0 8px rgba(0,0,0,.9), 0 0 16px rgba(0,0,0,.7); }
.fh.spalte .held:has(> .tafelplatz) > .links { max-width: calc(100% - 344px); }
.fh.spalte .held:has(> .tafelplatz) .kkopf { padding-right: 0; }
/* Die Felder darunter nur mit dem Namen (Betreiber 08.12.), so deutlich wie sonst der Zustand. */
.statusreihe > button.nurname span { color: var(--text); font-size: .74rem; font-weight: 650; }
/* B: die Kachel auf der Seite FOXdev, bis 0.21.0 ueber die ganze Breite des Rasters, seit 0.21.1 in der Reihe mit der Waesche (links
   sie, rechts die Tafel, je halb so breit; allein ueber die ganze Breite; am Handy untereinander). */
.tafelreihe { grid-column: 1 / -1; display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; min-width: 0; }
@container fh (min-width: 560px) { .tafelreihe { grid-template-columns: repeat(2, minmax(0, 1fr)); } .tafelreihe > :only-child { grid-column: 1 / -1; } }
.tafelkachel { min-width: 0; }
.tafelkachel .tafelplatz { max-width: 560px; margin: 6px auto 0; }
/* Am rechten iPad mit Waesche und Tafel (seit 0.21.1, _teile): Plan neben Verbrauch auch unter 640 px, darunter die Reihe. */
.raster.zwei.paar { grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr); }
.spalten { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; align-items: stretch; }
@container fh (min-width: 640px) { .spalten { grid-template-columns: repeat(2, minmax(0, 1fr)); } .einpassen .spalten > :last-child:nth-child(odd) { grid-column: 1 / -1; } }
/* Seit 0.18.32 vier Spalten erst ab 2200 px (bis 0.18.31 ab 1180 px; 15.11.: am Mac groesser):
   darunter zwei mal zwei, jede Spalte ab rund 1060 px Breite der Uebersicht mindestens 520 px breit,
   so haben Karte und Energiefluss im Bild Platz (am Mac mit 1280 px: rund 620 px je Bild). Am Handy eine Spalte, ohne beides. */
@container fh (min-width: 2200px) { .spalten { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
.einpassen.hoch .spalten { grid-template-columns: minmax(0, 1fr); }
ha-card.fh.wand .spalten { grid-template-columns: repeat(2, minmax(0, 1fr)); }
/* Die Wand aus zwei iPads (seit 0.14.0): je iPad eine Haelfte. Die Uebersicht steht einspaltig, ihre zwei Bereiche untereinander
   fuellen den Bildschirm bis unten (--wand-hoehe); die Kopfzeilen beider Haelften sind gleich hoch (links das Logo mit 56 px, weil
   die Haelfte innen schmaler als 640 px ist, dazu 2 x 10 px Abstand und 2 x 1 px Rand), damit die Seitenwahl auf beiden iPads auf
   einer Linie steht. */
ha-card.fh.haelfte .spalten { grid-template-columns: minmax(0, 1fr); }
ha-card.fh.uebersicht.haelfte.wand, ha-card.fh.uebersicht.wandseite { display: flex; flex-direction: column; height: var(--wand-hoehe); box-sizing: border-box; }
ha-card.fh.uebersicht.haelfte.wand > .spalten { flex: 1 1 0; min-height: 0; grid-template-rows: repeat(2, minmax(0, 1fr)); padding-bottom: 12px; }
.fh.haelfte .kopf { min-height: 78px; }
.fh.haelfte-rechts .kopf { flex-wrap: nowrap; }
.fh.haelfte-rechts .kopf > :is(.muell, .bahn) { flex: 1 1 0; }
/* Musik an der Wand (seit 0.16.0): ein Knopf fester Breite am Ende der Kopfzeile jedes iPads, damit beide gleich hoch bleiben. */
.kopf .musik { flex: none; margin-left: auto; width: 84px; display: inline-flex; align-items: center; justify-content: center; gap: 6px; padding: 8px 6px;
  border-radius: 12px; border: 1px solid var(--rand); background: rgba(255,255,255,.04); color: var(--text); font-size: .78rem; font-weight: 650; white-space: nowrap; }
.kopf .musik .ic { width: 18px; height: 18px; color: var(--akzent); flex: none; }
.kopf .musik span { overflow: hidden; text-overflow: ellipsis; }
.kopf .musik.verbindet { animation: puls 1.2s ease-in-out infinite; }
.kopf .musik.spielt { border-color: color-mix(in srgb, var(--gruen) 60%, transparent); }
.kopf .musik.spielt .ic { color: var(--gruen); }
.kopf .musik.fehler { opacity: .55; }
/* Verbunden, aber noch ohne Ton (seit 0.16.1, Selbststart ohne Freigabe durch iOS): gelb, bis ein Tipp ihn freigibt. */
.kopf .musik.stumm { border-color: color-mix(in srgb, var(--gelb) 60%, transparent); }
.kopf .musik.stumm .ic { color: var(--gelb); }
/* Feste Breite an der Wand (seit 0.14.1, 04.11.: rechts stand die Leiste des Muellkalenders anders hoch als links):
   WebKit, in dem die HA-App zeichnet, wertet
   einen Container unter dem Zoom mit der vergroesserten Breite aus (810 statt 600 px), ausser seine Breite ist fest. So griffen
   auf den iPads die Regeln fuer schmale Flaechen nicht: links war das Logo 72 statt 56 px hoch und die Kopfzeile 98 statt 78 px,
   die Seitenwahl stand links tiefer, und die Seiten wurden auf beiden iPads verschieden gross. Chrome rechnet richtig. Darum
   tragen die Wandkarte und ihre Bereiche in der Uebersicht die Breite aus der Bildschirmbreite (--wand-breite, wandMerkmale);
   ohne sie bleibt es bei auto. */
ha-card.fh.haelfte.wand { width: var(--wand-breite); }
ha-card.fh.spalte { width: var(--wand-breite, auto); }
/* Die Seite eines Bereichs ueber beide iPads: unter der Kopfleiste der Inhalt in eigenem Mass (sein zoom hebt den der Wand auf,
   gemessen wird so in Bildpunkten), darin die Skala, die _einpassen setzt. Die Haelfte des anderen iPads steht unsichtbar und
   nicht bedienbar daneben und misst nur mit, damit beide iPads dieselbe Groesse waehlen. */
.wandinhalt { position: relative; flex: 1 1 0; min-height: 0; overflow: hidden; margin-bottom: 16px; }
.wandinhalt > .skala { position: absolute; top: 0; left: 0; width: calc(100% / var(--skala, 1)); transform: scale(var(--skala, 1)); transform-origin: 0 0; }
.fh.teil { position: relative; }
.teilseite.aus { position: absolute; top: 0; left: 0; right: 0; visibility: hidden; pointer-events: none; }
/* Jede Haelfte fuellt den Platz unter der Kopfleiste (--wand-platz setzt _einpassen): der Rahmen reicht auf beiden iPads bis unten,
   und ein Bild oben in der Haelfte waechst mit, statt Platz frei zu lassen. */
.fh.teil .teilseite { display: flex; flex-direction: column; min-height: var(--wand-platz, auto); box-sizing: border-box; }
.fh.teil .teilseite > .rahmen { flex: 1 1 auto; display: flex; flex-direction: column; }
.fh.teil .teilseite > .rahmen > .held:first-child { flex: 1 1 auto; }
.spalten > * { display: block; min-width: 0; }
.fh.spalte { height: 100%; }
/* In der Uebersicht ist das Bild die Kachel: es traegt den Rahmen in der Farbe des Bereichs, oben rechts klein das Logo; der
   Titel im Bild laesst ihm Platz, sein Symbolkasten entfaellt (das Logo sagt, welcher Bereich es ist). */
.fh.spalte .held { height: 100%; margin-bottom: 0; border-color: color-mix(in srgb, var(--akzent) 55%, transparent);
                   box-shadow: 0 0 0 1px rgba(0,0,0,.35), 0 0 24px color-mix(in srgb, var(--akzent) 18%, transparent); }
.heldlogo { position: absolute; top: 14px; right: 12px; z-index: 1; height: 24px; width: auto; filter: drop-shadow(0 2px 8px rgba(0,0,0,.65)); }
.fh.spalte .held .kkopf { padding-right: 80px; }
.fh.spalte .held .kic { display: none; }
.fh.spalte .held .eckwert { top: 46px; right: 12px; }
/* Auf schmalen Modulseiten (Handy) liefe der Untertitel unter die Ecke (FOXcar seit 0.8.9 "online"; gemessen 30.10. bei 375 px
   Breite: 31 px darunter). Der Kopf haelt dort Abstand. */
@container fh (max-width: 440px) { .fh.seite .held:has(> .eckwert) .kkopf { padding-right: 44px; } }
/* Die Felder stehen in der Uebersicht in allen vier Bildern auf derselben Grundlinie, so tief wie bei FOXcar (26.10.).
   FOXcar fuellt sein Bild bis dorthin und bleibt, wo es war: in der schmalen
   Spalte (vier nebeneinander, Handy) 36 px ueber dem unteren Rand, bei zwei mal zwei 20 px; die anderen ruecken hinunter. */
.fh.spalte .held { display: flex; flex-direction: column; }
.fh.spalte .held > .links { margin-bottom: 14px; }
.fh.spalte .held > .statusreihe { margin-top: auto; margin-bottom: 5px; }
@container fh (max-width: 360px) { .fh.spalte .held > .statusreihe { margin-bottom: 21px; } }
.geraeteraster { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
@container fh (min-width: 900px) { .geraeteraster { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
.gkachel { border: 1px solid var(--rand); border-radius: 14px; padding: 10px 8px; text-align: center; background: rgba(255,255,255,.025); min-width: 0; }
.gkachel .ic { width: 30px; height: 30px; color: var(--an); display: block; margin: 2px auto 0; }
.gkachel b { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; font-size: .84rem; line-height: 1.2;
             min-height: 2.4em; margin-top: 6px; hyphens: auto; }
.gkachel small { display: block; color: var(--leise); font-size: .72rem; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.gkachel.aktiv { border-color: color-mix(in srgb, var(--an) 75%, transparent); box-shadow: 0 0 16px color-mix(in srgb, var(--an) 30%, transparent);
                 background: linear-gradient(180deg, color-mix(in srgb, var(--an) 18%, transparent), rgba(255,255,255,.02)); }
.gkachel .balken { margin: 8px auto 0; }
.geraetseite { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 10px; }
.geraetseite .kic { color: var(--an); border-color: color-mix(in srgb, var(--an) 48%, transparent); background: color-mix(in srgb, var(--an) 12%, transparent); }
.lernwerte { display: grid; grid-template-columns: repeat(auto-fit, minmax(118px, 1fr)); gap: 6px; margin-top: 10px; }
.programme { list-style: none; margin: 10px 0 0; padding: 0; display: flex; flex-direction: column; gap: 5px; font-size: .76rem; }
.programme li { display: grid; grid-template-columns: minmax(0, 1fr); gap: 1px; color: var(--leise); min-width: 0; }
.programme li b { color: var(--text); font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.programme li span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; font-size: .72rem; }
.zustand { display: inline-block; font-weight: 800; font-size: .66rem; border-radius: 7px; padding: 2px 7px; margin-top: 6px; letter-spacing: .05em;
           background: rgba(255,255,255,.08); color: var(--leise); }
.zustand.laeuft { background: rgba(57,217,138,.18); color: #7ff0b6; box-shadow: 0 0 10px rgba(57,217,138,.25); }
.zustand.warm { background: rgba(255,148,36,.18); color: #ffc27a; box-shadow: 0 0 10px rgba(255,148,36,.25); }
.zustand.fertig { background: rgba(42,184,255,.2); color: #9fdcff; }
.zustand.wartet, .zustand.geplant, .zustand.geladen, .zustand.startet, .zustand.an, .zustand.lernt { background: rgba(255,209,102,.16); color: var(--gelb); }
.zustand.fehler, .zustand.offline { background: rgba(255,91,77,.22); color: #ffa79c; }
.ringfeld { display: flex; align-items: center; gap: 14px; }
svg.ring { width: 118px; height: 118px; flex: none; }
svg.ring .grund { fill: none; stroke: rgba(255,255,255,.07); stroke-width: 11; }
svg.ring .bogen { fill: none; stroke-width: 11; transform: rotate(-90deg); }
svg.ring .bogen.laeuft { stroke: var(--gruen); }
svg.ring .bogen.warten { stroke: var(--gelb); }
svg.ring .bogen.fertig { stroke: var(--blau); }
svg.ring .bogen.aus { stroke: #3a4a66; }
svg.ring .bogen.stoerung { stroke: var(--rot); }
svg.ring .ringzahl { fill: var(--text); font-size: 21px; font-weight: 800; }
svg.ring .ringwort { fill: var(--leise); font-size: 7.5px; text-transform: uppercase; letter-spacing: .1em; }
.legende { list-style: none; margin: 0; padding: 0; font-size: .8rem; flex: 1; min-width: 0; }
.legende li { display: flex; align-items: center; gap: 8px; padding: 3px 0; color: var(--leise); }
.legende li b { margin-left: auto; color: var(--text); }
.legende li i { width: 9px; height: 9px; border-radius: 50%; flex: none; }
.hinweis { color: var(--gelb); padding: 8px 0; }
/* FOXmusic (seit 0.17.0): links was laeuft, rechts die Auswahl; am Handy untereinander, breit nebeneinander. */
.mseite { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
@container fh (min-width: 900px) { .mseite { grid-template-columns: minmax(300px, 2fr) minmax(0, 3fr); align-items: start; } }
.mjetzt { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
.mjetzt > .kkopf { margin-bottom: 0; }
.mcover { flex: none; align-self: center; width: clamp(120px, calc(var(--wand-platz, 650px) - 330px), 300px); aspect-ratio: 1; border-radius: 16px; overflow: hidden;
  display: grid; place-items: center; color: var(--hell); background: linear-gradient(140deg, color-mix(in srgb, var(--akzent) 55%, #1b1030), #120a24);
  box-shadow: 0 10px 34px color-mix(in srgb, var(--akzent) 26%, transparent); }
.mcover img, .mbild img { display: block; width: 100%; height: 100%; object-fit: cover; }
.mcover .ic { width: 38%; height: 38%; opacity: .8; }
.minfo { display: grid; gap: 3px; min-width: 0; text-align: center; }
.minfo b { font-size: 1.45rem; font-weight: 800; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.minfo small { color: var(--leise); font-size: .88rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.minfo small + small { font-size: .74rem; }
.mfort { height: 6px; border-radius: 3px; background: rgba(255,255,255,.08); overflow: hidden; }
.mfort i { display: block; height: 100%; border-radius: 3px; background: linear-gradient(90deg, var(--akzent), var(--hell)); }
@keyframes mfort { to { width: 100%; } }
.mzeit { display: flex; justify-content: space-between; margin-top: -6px; color: var(--leise); font-size: .72rem; font-variant-numeric: tabular-nums; }
.mknopf { display: flex; align-items: center; justify-content: center; gap: 6px; min-height: 42px; padding: 8px 10px; border-radius: 12px; box-sizing: border-box;
  font-size: .84rem; font-weight: 650; line-height: 1.2; color: var(--text); border: 1px solid color-mix(in srgb, var(--akzent) 60%, transparent);
  background: linear-gradient(180deg, color-mix(in srgb, var(--akzent) 18%, transparent), color-mix(in srgb, var(--akzent) 6%, transparent)); }
.mknopf.zweit { border-color: var(--rand); background: rgba(255,255,255,.04); }
.mknopf[aria-pressed="true"] { border-color: var(--akzent); box-shadow: 0 0 14px var(--glanz); }
.mknopf[disabled] { opacity: .45; }
.mknopf .ic { width: 18px; height: 18px; flex: none; }
.mknopf.rund { flex: none; width: 52px; height: 52px; padding: 0; border-radius: 50%; }
.mknopf.rund.gross { width: 68px; height: 68px; }
.mknopf.rund .ic { width: 24px; height: 24px; }
.mknopf.rund.gross .ic { width: 30px; height: 30px; }
.mknopf.sendet, .mkachel.sendet { animation: puls 1.2s ease-in-out infinite; }
.mknopf.gesperrt, .mkachel.gesperrt { opacity: .45; }
.mbedien { display: flex; align-items: center; justify-content: center; gap: 20px; }
.mlaut { display: flex; align-items: center; gap: 10px; }
.mlaut > .ic { flex: none; width: 22px; height: 22px; color: var(--leise); }
.mlaut .mknopf.rund { width: 44px; height: 44px; }
.mlaut .mknopf.rund .ic { width: 20px; height: 20px; }
.mbalken { flex: 1 1 auto; height: 8px; border-radius: 4px; background: rgba(255,255,255,.08); overflow: hidden; }
.mbalken i { display: block; height: 100%; border-radius: 4px; background: var(--akzent); }
.mlaut b { flex: none; min-width: 48px; text-align: right; font-size: .95rem; font-variant-numeric: tabular-nums; }
.mwohin { display: flex; align-items: center; gap: 10px; margin-top: auto; }
.mwohin > span { flex: none; color: var(--leise); font-size: .78rem; font-weight: 650; }
.mreihe { display: flex; gap: 6px; min-width: 0; }
.mwohin .mreihe { flex: 1 1 auto; }
.mreihe .mknopf { flex: 1 1 0; min-width: 0; padding-left: 4px; padding-right: 4px; }
.mreihe .mknopf span { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mreiter .mknopf[aria-pressed="true"] .ic { color: var(--hell); }
.mauswahl { display: flex; flex-direction: column; gap: 10px; min-width: 0; min-height: 0; }
.msuchfeld { display: flex; align-items: center; gap: 8px; min-height: 48px; padding: 0 6px 0 12px; border-radius: 12px; box-sizing: border-box;
  border: 1px solid color-mix(in srgb, var(--akzent) 60%, transparent); background: rgba(255,255,255,.04); }
.msuchfeld[hidden] { display: none; }
.msuchfeld > .ic { flex: none; width: 20px; height: 20px; color: var(--leise); }
.msuche { flex: 1 1 auto; min-width: 0; height: 44px; padding: 0; border: 0; outline: none; background: none; color: var(--text); font: inherit;
  font-size: 1rem; -webkit-appearance: none; appearance: none; }
.msuche::placeholder { color: var(--leise); }
.msuche::-webkit-search-cancel-button, .msuche::-webkit-search-decoration { -webkit-appearance: none; display: none; }
.mleeren { flex: none; width: 36px; height: 36px; display: grid; place-items: center; border-radius: 10px; color: var(--leise); border: 1px solid var(--rand);
  background: rgba(255,255,255,.03); }
.mleeren .ic { width: 18px; height: 18px; }
.mliste { display: grid; gap: 8px; align-content: start; min-height: 0; }
.mtitel { margin: 4px 0 -2px; color: var(--leise); font-size: .68rem; font-weight: 750; letter-spacing: .07em; text-transform: uppercase; }
.mkacheln { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
@container fh (max-width: 420px) { .mkacheln { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
.mkachel { display: grid; gap: 5px; align-content: start; min-width: 0; padding: 6px; border-radius: 12px; text-align: left; color: var(--text);
  border: 1px solid var(--rand); background: rgba(255,255,255,.03); }
.mbild { display: grid; place-items: center; width: 100%; aspect-ratio: 1; border-radius: 9px; overflow: hidden; color: var(--hell);
  background: linear-gradient(140deg, color-mix(in srgb, var(--akzent) 45%, #1b1030), #120a24); }
.mbild.rund { border-radius: 50%; }
.mbild .ic { width: 36%; height: 36%; opacity: .75; }
.mkachel b { font-size: .78rem; font-weight: 650; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mkachel small { margin-top: -3px; min-height: 1.2em; color: var(--leise); font-size: .64rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mkachel.laeuft { border-color: var(--gruen); box-shadow: 0 0 12px rgba(57,217,138,.3); }
.mkachel.laeuft small { color: #7ff0b6; }
/* An der Wand: links die eigene Hoehe (das Bild waechst mit dem Platz), rechts genau der Platz; die Kacheln rollen in sich. So passt
   die Seite immer ohne Verkleinern, und neue Listen veraendern keine Groesse (kein neues Einpassen). */
.fh.musik.teil .teilseite.rechts { height: var(--wand-platz, auto); }
.fh.musik.teil .teilseite > .rahmen > .mjetzt { flex: 1 1 auto; }
.fh.musik.teil .teilseite > .rahmen > .mauswahl { flex: 1 1 0; }
.fh.musik.teil .mliste { flex: 1 1 0; overflow-y: auto; overscroll-behavior: contain; -webkit-overflow-scrolling: touch; }
/* FOXcook (seit 0.18.0): das Kochbuch im iframe, ohne Polster im Rahmen; als Seite so hoch wie der Bildschirm unter der Kopfleiste,
   an der Wand so hoch wie der Platz (die Haelfte steht fest, der Inhalt rollt in FOXcook). */
.fh.cook > .rahmen { padding: 0; }
.cookrahmen { display: block; width: 100%; height: max(520px, calc(100dvh - 220px)); border: 0; border-radius: 20px; background: #0b1222; }
.cookleer { display: grid; place-items: center; min-height: 240px; color: var(--leise); font-size: .9rem; }
.fh.cook.teil .teilseite { height: var(--wand-platz, auto); }
.fh.cook.teil .teilseite > .rahmen { padding: 0; overflow: hidden; }
.fh.cook.teil .cookrahmen { height: 100%; }
`;

// Das Haus aus HAs eigenen Verzeichnissen, so wie das Frontend sie fuehrt (hass.floors, areas, devices, entities): je Stockwerk
// seine Raeume, je Raum, was dort misst, leuchtet, heizt und offen steht (26.10., als eigene Seite Haus).
// Eine Entitaet gehoert zu ihrem eigenen Bereich, sonst zu dem
// ihres Geraets. Verborgene und solche mit Kategorie (Einstellung, Diagnose) zaehlen nicht, so wird der Akku eines Tablets nie
// zur Raumtemperatur. Bereiche ohne Stockwerk (Personen, Strom, Schluessel) gehoeren nicht zum Haus. Gezaehlt wird, gerechnet
// nicht: misst ein Raum zweimal, stehen beide Werte da, kein Mittel.
const OFFEN_ARTEN = new Set(["window", "door", "garage_door", "opening"]);
// Ein Licht mit diesem Label in HA zaehlt nicht als Licht des Hauses (26.10., etwa das Licht eines 3D-Druckers):
// eine Eigenschaft, die in HA am Licht steht, keine Liste in der Karte.
export const KEIN_HAUSLICHT = "kein_hauslicht";
// Schloesser mit dem Label "Kein Hausschloss" fehlen in FOXhome wie Lichter mit "Kein Hauslicht" (seit 0.8.3, 26.10.).
// Ob eines zurueckkommt, entscheidet das Label in HA, nicht die Karte.
export const KEIN_HAUSSCHLOSS = "kein_hausschloss";
// Ein Bereich mit dem Label "Kein Hausraum" ist kein Raum des Hauses (seit 0.18.6, 05.11.: etwa ein Eingang, dessen Schloss schon bei den Schloessern steht).
// Er fehlt wie ein Bereich ohne Stockwerk: seine Fuehler, Lichter,
// Fenster, Heizungen und Saugroboter zaehlen im Haus nicht. Schloesser, Kameras und Hausschalter nennen ihn weiter als ihren Ort,
// sie stehen in eigenen Gruppen. Das Label steht in HA am Bereich, nicht in der Karte.
export const KEIN_HAUSRAUM = "kein_hausraum";
// Schalter mit dem Label "Hausschalter" gehoeren zum Haus und lassen sich dort schalten (seit 0.8.5, 27.10., etwa der Fernseher).
// Anders als die
// beiden Labels oben holt dieses einen herein: ohne das Label bleibt ein Schalter draussen.
export const HAUSSCHALTER = "hausschalter";
// Ein Rechner (seit 0.18.38, 15.11., wie auf den anderen Dashboards; Grundsatz dort: kein direkter Aus-Schalter fuer den PC ohne Rueckfrage,
// Hard-Reset immer mit Sicherheitsabfrage; 16.11.). Welche Steckdose
// ein Rechner ist und welche Helfer zu ihm gehoeren, steht in der Konfiguration der Karte, nicht im Code: rechner, je Eintrag schalter
// (switch.*, sein Hausschalter), dazu laeuft (binary_sensor.*: der Rechner laeuft), einschalten und neustart (script.*), automatik
// (input_boolean.*: Auto-Aus), schwelle und wartezeit (Zahlen, nur zum Anzeigen), automation (automation.*: ob Auto-Aus wirkt) und
// name. Ein Eintrag ohne gueltigen schalter zaehlt nicht; eine Kennung der falschen Art faellt weg, als stuende sie nicht da.
export function rechnerListe(config) {
  const liste = config && Array.isArray(config.rechner) ? config.rechner : [];
  const art = (id, vor) => (typeof id === "string" && id.startsWith(vor) && id.length > vor.length ? id : "");
  return liste.filter((r) => r && typeof r === "object" && art(r.schalter, "switch.")).map((r) => ({ name: text(r.name) || "", schalter: r.schalter,
    laeuft: art(r.laeuft, "binary_sensor."), einschalten: art(r.einschalten, "script."), neustart: art(r.neustart, "script."),
    automatik: art(r.automatik, "input_boolean."), schwelle: art(r.schwelle, ""), wartezeit: art(r.wartezeit, ""), automation: art(r.automation, "automation.") }));
}
export function rechnerZu(config, id) {
  return rechnerListe(config).find((r) => r.schalter === id) || null;
}
// Ein Saugroboter mit dem Label "Robo-Befehle" bekommt die Befehle (seit 0.10.1, 02.11.; vorher kamen die Befehle nicht
// an): Start, Pause, Zur Station und die Raeume gehen an ihn, angezeigt wird der Saugroboter im Raum
// mit Akku, Saugkraft und Modus. Beim X11 traegt es der Matter-Zugang (ein eigenes vacuum-Geraet): ueber Ecovacs lehnte der X11 Raumbefehle
// ab ("rcp not support", 02.11.), ueber Matter startet die Zentrale ihre Raeume. Er selbst steht nicht im Haus.
export const ROBO_BEFEHLE = "robo_befehle";
// Ein Luefter mit dem Label "Lüfter" (seit 0.18.60, 26.11.;
// die Kennung des Labels ist lufter, so bildet HA sie aus dem Namen wie zutritt_haustur aus "Zutritt Haustür"): im Raum
// die Auswahl seines Modus (input_select.* oder select.*: je Option ein Knopf in der Reihe der Entitaet, keine Option steht im Code) und,
// was er gerade tut (light.*, ein Dimmer, dessen Helligkeit die Drehzahl ist, oder fan.* mit percentage). Beide tragen das Label und stehen
// im Raum, je Raum ein Luefter; ohne Auswahl keiner. Wie in der Zentrale (luefter_modus und luefter_ist): "Auto" sagt nicht, ob er laeuft.
export const LUEFTER = "lufter";
// Schloesser in der Kachel Raum (seit 0.18.61, 26.11., fuer ein Tablet im Flur):
// schloesser in der
// Konfiguration, je entity (lock.*), name (sonst der aus HA) und kontakt (binary_sensor der Tuer, dann "· Tür zu" oder "· Tür offen"). Ein
// Schloss braucht dafuer keinen Raum in HA (Wohnungstuer und Gartentuer haben keinen). Bedient wird im Fenster des Schlosses wie im Fenster
// Schloesser: Verriegeln mit einem Tipp, Aufschliessen und Oeffnen durch Halten.
export function raumSchloesser(config, hass) {
  const liste = config && Array.isArray(config.schloesser) ? config.schloesser : [];
  const st = (id) => (id && hass && hass.states ? hass.states[id] : null);
  return liste.filter((x) => x && typeof x.entity === "string" && x.entity.startsWith("lock.")).map((x) => {
    const s = st(x.entity), k = typeof x.kontakt === "string" ? st(x.kontakt) : null;
    const zustand = s ? String(s.state) : "unavailable";
    const tuer = k && !FEHLT.has(String(k.state)) ? (k.state === "on" ? "offen" : "zu") : "";
    const wort = FEHLT.has(zustand) ? "nicht erreichbar" : SCHLOSS_WORTE[zustand] || zustand;
    return { id: x.entity, name: text(x.name) || (s && s.attributes && s.attributes.friendly_name) || x.entity, zustand, zu: zustand === "locked",
      tuerOffen: tuer === "offen", wert: tuer ? `${wort} · Tür ${tuer}` : wort };
  });
}
// Traegt ein Hausschalter in HA das Fernseher-Symbol, steht dort ein Fernseher, sonst eine Steckdose.
const FERNSEHER_SYMBOLE = new Set(["mdi:television", "mdi:television-classic", "mdi:tv"]);
const BEWEGUNG_ARTEN = new Set(["motion", "occupancy", "presence"]);
export const KLIMA_WORTE = { heating: "heizt", preheating: "heizt vor", cooling: "kühlt", drying: "trocknet", fan: "lüftet", idle: "bereit", off: "aus", defrosting: "taut ab" };
export const SCHLOSS_WORTE = { locked: "verriegelt", unlocked: "entriegelt", open: "offen", opening: "öffnet", locking: "verriegelt gerade", unlocking: "entriegelt gerade", jammed: "klemmt" };
// Fuer die Liste aller Schloesser auch, was HA ohne Verbindung meldet.
const SCHLOSS_ZUSTAND = { ...SCHLOSS_WORTE, unavailable: "nicht erreichbar", unknown: "unbekannt" };
// Kurz fuer die Statusreihe auf dem Bild, wo vier Felder in die schmale Spalte passen muessen.
const SCHLOSS_KURZ = { locked: "zu", unlocked: "offen", open: "offen", opening: "öffnet", locking: "schließt", unlocking: "öffnet", jammed: "klemmt" };
export const FREIGABE_WORTE = { on: "an", off: "aus", unavailable: "nicht erreichbar", unknown: "unbekannt" };
export const ROBO_WORTE = { docked: "angedockt", cleaning: "saugt", returning: "fährt zurück", paused: "pausiert", idle: "bereit", error: "Fehler" };

// Der Akku eines Geraets, wo er nicht am Saugroboter selbst steht (seit 0.10.0): der X11 meldet ihn als eigenen Sensor am
// selben Geraet (gelesen 02.11.). Der erste Sensor des Geraets mit device_class battery und einer Zahl; auch
// einer mit Kategorie (Diagnose), denn gelesen wird nur sein Wert.
function akkuAmGeraet(hass, geraet) {
  if (!geraet) return null;
  for (const e of Object.values(hass.entities || {})) {
    if (!e || e.device_id !== geraet || !String(e.entity_id).startsWith("sensor.")) continue;
    const s = hass.states[e.entity_id];
    const z = s && (s.attributes || {}).device_class === "battery" ? rohZahl(s.state) : null;
    if (z !== null) return z;
  }
  return null;
}

// Wohin die Befehle eines Saugroboters gehen (seit 0.10.1): an den Saugroboter mit dem Label "Robo-Befehle", sonst an ihn selbst;
// was der Befehlsweg kann, sagen sein supported_features und sein Zustand.
export function roboBefehlsweg(hass, robo) {
  for (const e of Object.values(hass.entities || {})) {
    if (!e || !String(e.entity_id).startsWith("vacuum.") || !(e.labels || []).includes(ROBO_BEFEHLE)) continue;
    const s = hass.states[e.entity_id];
    if (s) return { id: e.entity_id, merkmale: rohZahl((s.attributes || {}).supported_features) || 0, zustand: s.state };
  }
  return { id: robo.id, merkmale: robo.merkmale, zustand: robo.zustand };
}

// Der Modus eines Saugroboters (seit 0.10.1, 02.11.; Saugen, Saugen und Wischen, Wischen nach
// Saugen): das Select an seinem Geraet, dessen Optionen "vacuum" enthalten (beim X11 das Select des Reinigungsmodus), die Optionen in der
// Reihe der Zentrale, unbekannte danach.
export const MODUS_ROBO_WORTE = { vacuum: "Saugen", vacuum_and_mop: "Saugen + Wischen", mop_after_vacuum: "Wischen nach Saugen", mop: "Wischen" };
const MODUS_ROBO_REIHE = Object.keys(MODUS_ROBO_WORTE);
export function roboModus(hass, geraet) {
  if (!geraet) return null;
  for (const e of Object.values(hass.entities || {})) {
    if (!e || e.device_id !== geraet || !String(e.entity_id).startsWith("select.")) continue;
    const s = hass.states[e.entity_id];
    const optionen = s && Array.isArray((s.attributes || {}).options) ? s.attributes.options.map(String) : [];
    if (!(optionen.includes("vacuum") && optionen.length > 1)) continue;
    const platz = (o) => (MODUS_ROBO_REIHE.includes(o) ? MODUS_ROBO_REIHE.indexOf(o) : MODUS_ROBO_REIHE.length);
    return { id: e.entity_id, wert: s.state, da: !FEHLT.has(String(s.state)), optionen: [...optionen].sort((x, y) => platz(x) - platz(y)) };
  }
  return null;
}

// Die Werte eines Raums aus seinen Fuehlern (seit 0.15.2, 04.11.: der Median statt eines einzelnen Fuehlers).
// Ein zusammengefasster Fuehler traegt die Liste entity_id seiner
// Quellen (HAs Helfer Min/Max, eine Sensorgruppe). Hat ein Raum einen, steht nur er da (mehrere: alle zusammengefassten), die
// uebrigen Fuehler des Raums fallen weg, seine Quellen wie ein Bodenfuehler. Ohne ihn bleiben alle Fuehler des Raums, wie bis 0.15.1.
export function raumWerte(fuehler) {
  const sammler = fuehler.filter((f) => Array.isArray(f.quellen) && f.quellen.length > 1);
  return (sammler.length ? sammler : fuehler).map((f) => f.wert);
}
// Der mittlere Wert einer Liste (Median; bei gerader Zahl das Mittel der beiden mittleren), ohne Zahl null. Seit 0.18.51 fuer die Feuchte
// eines Raums (24.11.: nur der mittlere Feuchtewert; in einem Raum standen vier Fuehler nebeneinander).
export function mitte(werte) {
  const z = (werte || []).filter((x) => typeof x === "number" && Number.isFinite(x)).sort((a, b) => a - b);
  if (!z.length) return null;
  const m = Math.floor(z.length / 2);
  return z.length % 2 ? z[m] : (z[m - 1] + z[m]) / 2;
}

// Der Luefter eines Raums (seit 0.18.60, Regeln bei LUEFTER): die Auswahl mit Wert und Optionen, dazu was er gerade tut (lauf: null ohne
// zweite Entitaet; nicht erreichbar "–", aus "steht", an "läuft 45 %" aus Helligkeit/255 oder percentage, 1 bis 100, ohne Zahl "läuft").
export function luefterAus(modus, ist) {
  if (!modus) return [];
  const s = modus.s, roh = s ? String(s.state ?? "") : "";
  const da = Boolean(s) && !FEHLT.has(roh);
  const optionen = s && Array.isArray((s.attributes || {}).options) ? s.attributes.options.map(String) : [];
  let lauf = null;
  if (ist) {
    const z = ist.s ? String(ist.s.state) : "";
    if (!ist.s || FEHLT.has(z)) lauf = { text: STRICH, an: false, da: false };
    else if (z !== "on") lauf = { text: "steht", an: false, da: true };
    else {
      const a = ist.s.attributes || {}, anteil = rohZahl(a.percentage);
      const p = helligkeit(a.brightness) ?? (anteil !== null && anteil > 0 ? Math.max(1, Math.min(100, Math.round(anteil))) : null);
      lauf = { text: p === null ? "läuft" : `läuft ${p} %`, an: true, da: true };
    }
  }
  return [{ id: modus.id, art: modus.id.split(".")[0], wert: da ? roh : "", da, optionen, ist: ist ? ist.id : null, lauf }];
}
// Was die Kachel Raum vom Luefter sagt: der Modus und was er tut ("Auto · steht").
export const luefterText = (l) => (l.da ? `${l.wert}${l.lauf ? ` · ${l.lauf.text}` : ""}` : "nicht erreichbar");

// Der Name eines Lichts ohne den Namen seines Geraets (seit 0.18.70). HA 2026.12 stellt bei manchen Entitaeten den Geraetenamen vor
// den eigenen Namen: Seit dem Neustart am 04.12.2026 um 06:52 hiessen sieben Lichter an zweikanaligen Relais so
// ("2032_Bad_SY_Licht_Spiegel Spiegel" statt "Spiegel"; 04.12., nach einem Update).
// Wie HAs eigene Oberflaeche zeigt die Karte dann nur den eigenen Teil: vorne der Geraetename (gross/klein gleich), danach " - ",
// ": " oder " ", der Rest nicht leer. Sonst bleibt der Name, wie HA ihn meldet.
export function ohneGeraet(name, geraet) {
  const voll = String(name ?? ""), vorne = geraet ? String(geraet.name_by_user || geraet.name || "").trim() : "";
  if (!vorne || voll.slice(0, vorne.length).toLowerCase() !== vorne.toLowerCase()) return voll;
  for (const trenner of [" - ", ": ", " "]) {
    if (voll.slice(vorne.length, vorne.length + trenner.length) !== trenner) continue;
    const rest = voll.slice(vorne.length + trenner.length).trim();
    if (rest) return rest;
  }
  return voll;
}

export function hausRaeume(hass) {
  const stockwerke = hass.floors || {};
  const geraete = hass.devices || {};
  const raeume = {};
  const fuehler = {};
  for (const a of Object.values(hass.areas || {})) {
    if (!a || !stockwerke[a.floor_id] || (a.labels || []).includes(KEIN_HAUSRAUM)) continue;
    raeume[a.area_id] = { id: a.area_id, name: a.name || a.area_id, stockwerk: a.floor_id, symbol: a.icon || null, temperaturen: [], feuchten: [],
      lichter: [], rolllaeden: [], heizungen: [], oeffnungen: [], bewegung: [], wasser: [], schloesser: [], robos: [], schalter: [], luefter: [], vomThermostat: false };
    fuehler[a.area_id] = { temperaturen: [], feuchten: [] };
  }
  for (const e of Object.values(hass.entities || {}).sort((x, y) => String(x.entity_id).localeCompare(String(y.entity_id)))) {
    if (!e || e.hidden || e.entity_category) continue;
    const raum = raeume[e.area_id || (geraete[e.device_id] || {}).area_id];
    const s = hass.states[e.entity_id];
    if (!raum || !s) continue;
    const a = s.attributes || {};
    const name = a.friendly_name || e.entity_id;
    const da = !FEHLT.has(String(s.state));
    const bereich = e.entity_id.split(".")[0];
    const art = a.device_class;
    const alsLuefter = (e.labels || []).includes(LUEFTER);
    if (alsLuefter && (bereich === "input_select" || bereich === "select")) {
      if (!fuehler[raum.id].luefterModus) fuehler[raum.id].luefterModus = { id: e.entity_id, s };
    } else if (alsLuefter && (bereich === "light" || bereich === "fan")) {
      if (!fuehler[raum.id].luefterIst) fuehler[raum.id].luefterIst = { id: e.entity_id, s };
    } else if (bereich === "sensor" && art === "temperature") {
      const t = zahl(s.state, a, { einheit: "°C" });
      if (t !== null) fuehler[raum.id].temperaturen.push({ wert: t, quellen: a.entity_id });
    } else if (bereich === "sensor" && art === "humidity") {
      const h = zahl(s.state, a, { einheit: "%" });
      if (h !== null) fuehler[raum.id].feuchten.push({ wert: h, quellen: a.entity_id });
    } else if (bereich === "light" && da && !(e.labels || []).includes(KEIN_HAUSLICHT)) {
      raum.lichter.push({ id: e.entity_id, name: ohneGeraet(name, geraete[e.device_id]), an: s.state === "on",
        hell: s.state === "on" ? helligkeit(a.brightness) : null });
    } else if (bereich === "cover" && da) raum.rolllaeden.push({ id: e.entity_id, name: kurzName(name, raum.name), zustand: s.state, position: rohZahl(a.current_position),
      merkmale: rohZahl(a.supported_features) || 0 });
    else if (bereich === "climate" && da) {
      // Fuer das Haus-Popup auch, was das Thermostat bedienen laesst: Modi, Schritt, Grenzen und supported_features.
      raum.heizungen.push({ id: e.entity_id, name, modus: s.state, aktion: a.hvac_action || null, ist: rohZahl(a.current_temperature),
        soll: rohZahl(a.temperature), unten: rohZahl(a.target_temp_low), oben: rohZahl(a.target_temp_high),
        modi: Array.isArray(a.hvac_modes) ? a.hvac_modes.map(String) : [], schritt: rohZahl(a.target_temp_step), min: rohZahl(a.min_temp),
        max: rohZahl(a.max_temp), merkmale: rohZahl(a.supported_features) || 0 });
    } else if (bereich === "binary_sensor" && OFFEN_ARTEN.has(art)) raum.oeffnungen.push({ id: e.entity_id, name, art, offen: s.state === "on", da, seit: s.last_changed || null });
    else if (bereich === "binary_sensor" && BEWEGUNG_ARTEN.has(art)) { if (s.state === "on") raum.bewegung.push(name); }
    else if (bereich === "binary_sensor" && art === "moisture") { if (s.state === "on") raum.wasser.push(name); }
    else if (bereich === "lock" && !(e.labels || []).includes(KEIN_HAUSSCHLOSS)) raum.schloesser.push({ id: e.entity_id, name, zustand: s.state });
    else if (bereich === "vacuum" && !(e.labels || []).includes(ROBO_BEFEHLE)) raum.robos.push({ id: e.entity_id, name, zustand: s.state, akku: rohZahl(a.battery_level) ?? akkuAmGeraet(hass, e.device_id),
      merkmale: rohZahl(a.supported_features) || 0, kraft: a.fan_speed ?? null, kraefte: Array.isArray(a.fan_speed_list) ? a.fan_speed_list.map(String) : [],
      geraet: e.device_id || null });
  }
  // Die Hausschalter mit Raum, so wie das Popup sie liest (Name, Zustand, Leistung).
  for (const x of alleSchalter(hass)) if (raeume[x.raumId]) raeume[x.raumId].schalter.push(x);
  // Ein Raum ohne eigenen Fuehler zeigt, was sein Thermostat misst (seit 0.9.0; am 01.11. stand beim Esszimmer "kein Fühler",
  // obwohl sein Thermostat 22,6 °C meldete). Gemessen ist auch das, gerechnet wird nichts; ein eigener Fuehler geht vor.
  for (const r of Object.values(raeume)) {
    r.temperaturen = raumWerte(fuehler[r.id].temperaturen);
    r.feuchten = raumWerte(fuehler[r.id].feuchten);
    r.luefter = luefterAus(fuehler[r.id].luefterModus, fuehler[r.id].luefterIst);
  }
  for (const r of Object.values(raeume)) {
    if (r.temperaturen.length) continue;
    r.temperaturen = r.heizungen.map((h) => h.ist).filter((t) => t !== null);
    r.vomThermostat = r.temperaturen.length > 0;
  }
  const etwas = (r) => ["temperaturen", "feuchten", "lichter", "rolllaeden", "heizungen", "oeffnungen", "schloesser", "robos", "schalter", "luefter"].some((k) => r[k].length);
  return Object.values(stockwerke)
    .sort((x, y) => (rohZahl(x.level) ?? 0) - (rohZahl(y.level) ?? 0))
    .map((f) => ({ id: f.floor_id, name: f.name || f.floor_id,
      raeume: Object.values(raeume).filter((r) => r.stockwerk === f.floor_id && etwas(r)).sort((x, y) => x.name.localeCompare(y.name, "de")) }))
    .filter((f) => f.raeume.length);
}

const heizt = (h) => h.aktion === "heating" || h.aktion === "preheating";

// Helligkeit in Prozent (HA meldet 0-255), nur wo das Licht eine meldet; eine Steckdose hat keine, und 0 % waere dort falsch.
export function helligkeit(roh) {
  const b = rohZahl(roh);
  return b === null || b <= 0 ? null : Math.max(1, Math.min(100, Math.round((b / 255) * 100)));
}

// Ein Rollladen ist zu bei Stellung 0 (oder ohne Stellung, wenn HA "closed" meldet); alles andere zaehlt als offen.
export const rollladenZu = (r) => (r.position !== null ? r.position === 0 : r.zustand === "closed");

// Was das ganze Haus gerade zeigt: Lichter an (und wo), was offen steht, die Schloesser, wer heizt, der Saugroboter.
export function hausLage(stockwerke) {
  const raeume = stockwerke.flatMap((f) => f.raeume);
  const je = (feld, wahl = () => true) => raeume.flatMap((r) => r[feld].filter(wahl).map((x) => ({ raum: r.name, ...x })));
  return {
    raeume: raeume.length,
    lichterAlle: je("lichter").length,
    rolllaeden: je("rolllaeden"),
    lichter: je("lichter", (l) => l.an).length,
    lichtRaeume: raeume.filter((r) => r.lichter.some((l) => l.an)).map((r) => r.name),
    offen: je("oeffnungen", (o) => o.offen),
    schloesser: je("schloesser"),
    heizen: je("heizungen", heizt).length,
    heizungen: je("heizungen"),
    robos: je("robos"),
    wasser: raeume.flatMap((r) => r.wasser.map((name) => ({ raum: r.name, name }))),
  };
}

// Alle Schloesser, die HA fuehrt, nicht nur die in einem Raum mit Stockwerk (26.10.;
// am 26.10. hatte nur eines von acht einen Raum). Verborgene und solche mit Kategorie zaehlen nicht, wie im Haus: ein Schloss, das
// nicht erscheinen soll, verbirgt man in HA. Zuerst die mit Raum, in der Reihenfolge der Stockwerke und Raeume, dann die ohne,
// je nach Name. oeffnen: das Schloss kann die Tuer oeffnen (supported_features, Bit 1 OPEN).
// Das Ziel eines Seitenwechsels mit dem Zusatz der jetzigen Adresse, wie HA es bei seinen eigenen Reitern haelt. Am Wandtablet
// steht dort ?wp_enabled=true: WallPanel liest es bei jedem Wechsel neu und schaltete ohne den Zusatz ab, Seitenleiste und
// Kopfleiste von HA kaemen zurueck (Betreiber 26.10.). Ohne Zusatz (Handy, Browser) bleibt das Ziel, wie es ist.
export function seitenZiel(pfad, zusatz) {
  const z = String(zusatz || "");
  return z.length > 1 && z.startsWith("?") ? `${pfad}${z}` : pfad;
}

export function alleSchloesser(hass) {
  const stockwerke = hass.floors || {}, bereiche = hass.areas || {}, geraete = hass.devices || {};
  const aus = [];
  for (const e of Object.values(hass.entities || {})) {
    if (!e || e.hidden || e.entity_category || !String(e.entity_id).startsWith("lock.") || (e.labels || []).includes(KEIN_HAUSSCHLOSS)) continue;
    const s = hass.states[e.entity_id];
    if (!s) continue;
    const a = s.attributes || {};
    const bereich = bereiche[e.area_id || (geraete[e.device_id] || {}).area_id] || null;
    const stock = bereich ? stockwerke[bereich.floor_id] : null;
    aus.push({ id: e.entity_id, name: a.friendly_name || e.entity_id, zustand: s.state, raum: bereich ? bereich.name || bereich.area_id : "",
      ebene: stock ? rohZahl(stock.level) ?? 0 : 99, oeffnen: Boolean((rohZahl(a.supported_features) || 0) & 1) });
  }
  return aus.sort((x, y) => x.ebene - y.ebene || x.raum.localeCompare(y.raum, "de") || x.name.localeCompare(y.name, "de") || x.id.localeCompare(y.id));
}

// Kameras im Haus (seit 0.11.0, Haus Stufe 3; 01.11., zum Ansehen): die mit dem Label "Hauskamera".
// Wie beim Hausschalter holt das Label herein; ohne es bleibt eine Kamera draussen (auch die Tablets haben Kameras). Dazu die
// Melder an ihrem Geraet (binary_sensor mit device_class occupancy oder motion), an oder aus und seit wann. Frigate nennt sie
// englisch ("Eingang Person occupancy"); die Karte sagt das Ding auf Deutsch, der Sammelmelder "All" fehlt.
export const HAUSKAMERA = "hauskamera";
const MELDER_ARTEN = new Set(["occupancy", "motion"]);
const MELDER_WORTE = { person: "Person", car: "Fahrzeug", motorcycle: "Motorrad", bicycle: "Fahrrad", dog: "Tier", cat: "Tier", bird: "Vogel", motion: "Bewegung" };
export const KAMERA_WORTE = { recording: "nimmt auf", streaming: "live", idle: "bereit" };
function melderName(name, kamera) {
  const voll = String(name || ""), k = String(kamera || "");
  const rest = (k && voll.toLowerCase().startsWith(`${k.toLowerCase()} `) ? voll.slice(k.length + 1) : voll).replace(/\s+occupancy$/i, "").trim();
  if (/^all$/i.test(rest)) return null;
  return MELDER_WORTE[rest.toLowerCase()] || rest;
}
export function hausKameras(hass) {
  const bereiche = hass.areas || {}, geraete = hass.devices || {}, eintraege = Object.values(hass.entities || {});
  const aus = [];
  for (const e of eintraege) {
    if (!e || !String(e.entity_id).startsWith("camera.") || !(e.labels || []).includes(HAUSKAMERA)) continue;
    const s = hass.states[e.entity_id];
    if (!s) continue;
    const a = s.attributes || {};
    const name = a.friendly_name || e.entity_id;
    const bereich = bereiche[e.area_id || (geraete[e.device_id] || {}).area_id] || null;
    const melder = [];
    for (const m of eintraege) {
      if (!m || !e.device_id || m.device_id !== e.device_id || m.hidden || !String(m.entity_id).startsWith("binary_sensor.")) continue;
      const ms_ = hass.states[m.entity_id];
      const wort = ms_ && MELDER_ARTEN.has((ms_.attributes || {}).device_class) ? melderName(ms_.attributes.friendly_name || m.entity_id, name) : null;
      if (wort && !melder.some((x) => x.name === wort)) melder.push({ id: m.entity_id, name: wort, an: ms_.state === "on", seit: ms_.last_changed || null });
    }
    aus.push({ id: e.entity_id, name, raum: bereich ? bereich.name || bereich.area_id : "", zustand: s.state, bild: a.entity_picture || null, melder });
  }
  return aus.sort((x, y) => x.name.localeCompare(y.name, "de"));
}

// Der 3D-Drucker (seit 0.11.0, 01.11., zum Ansehen): jedes Geraet mit einem Sensor print_progress
// (die Kennung der Bambu-Lab-Integration), seine Werte nach ihren Kennungen (translation_key), die Kamera am selben Geraet.
const DRUCK_WERTE = { print_status: "status", print_progress: "fortschritt", remaining_time: "rest", end_time: "ende", start_time: "start",
  current_layer: "schicht", total_layers: "schichten", subtask_name: "aufgabe", printer_name: "druckername", nozzle_temp: "duese", bed_temp: "bett",
  chamber_temp: "kammer" };
export const DRUCK_WORTE = { running: "druckt", pause: "pausiert", finish: "fertig", idle: "bereit", failed: "Fehler", prepare: "bereitet vor",
  slicing: "bereitet vor", offline: "aus", unavailable: "aus" };
export function hausDrucker(hass) {
  const eintraege = Object.values(hass.entities || {});
  const geraete = [...new Set(eintraege.filter((e) => e && e.translation_key === "print_progress" && e.device_id).map((e) => e.device_id))];
  return geraete.map((g) => {
    const geraet = (hass.devices || {})[g] || {};
    const d = { geraet: g, name: geraet.name_by_user || "", modell: geraet.model || "", kamera: null, bild: null, restEinheit: null };
    for (const e of eintraege) {
      if (!e || e.device_id !== g) continue;
      const s = hass.states[e.entity_id];
      if (!s) continue;
      const feld = DRUCK_WERTE[e.translation_key];
      if (feld) {
        d[feld] = FEHLT.has(String(s.state)) ? null : s.state;
        if (feld === "rest") d.restEinheit = (s.attributes || {}).unit_of_measurement || null;
      } else if (String(e.entity_id).startsWith("camera.")) d.kamera = { id: e.entity_id, bild: (s.attributes || {}).entity_picture || null };
      else if (e.translation_key === "cover_image") d.bild = (s.attributes || {}).entity_picture || null;
    }
    d.name = geraet.name_by_user || d.druckername || "";
    return d;
  });
}
// Die Restzeit in Minuten, wie der Sensor sie meldet (Bambu: Stunden).
export function druckRestMin(d) {
  const r = rohZahl(d && d.rest);
  if (r === null) return null;
  return d.restEinheit === "h" ? r * 60 : d.restEinheit === "s" ? r / 60 : r;
}
// Ein Wort lang und, wo es eins gibt, kurz fuer das Handy (seit 0.11.0); welches zu sehen ist, entscheidet die Breite.
const zweiWorte = (lang, kurz) => (kurz ? `<span class="wlang">${schutz(lang)}</span><span class="wkurz">${schutz(kurz)}</span>` : schutz(lang));
export function druckWort(d) {
  if (!d || !d.status) return "aus";
  const p = rohZahl(d.fortschritt);
  return ["running", "pause"].includes(d.status) && p !== null ? `${DRUCK_WORTE[d.status]} · ${komma(p, 0)} %` : DRUCK_WORTE[d.status] || d.status;
}

// Die Namen des Betreibers in HA tragen vorn Nummer, Raum und Kuerzel ("2056_Wohnzimmer_SY_Fernseher"); im Haus steht das Geraet
// ("Fernseher"). Ist der Raum der des Schalters, faellt er weg. Seit 0.9.0 bleibt ein anderer Ort im Namen stehen, ohne Nummer und
// Kuerzel ("2082_Terrasse_SY_Strom" im Garten: "Terrasse Strom"); bis dahin blieb der Name dann, wie er war. Ein Name ohne
// diesen Aufbau bleibt.
export function kurzName(name, raum) {
  const voll = String(name || "");
  const m = voll.match(/^\d+_(.+)$/);
  if (!m) return voll;
  const r = String(raum || "").trim().replace(/\s+/g, "_");
  if (r && m[1].toLowerCase().startsWith(`${r.toLowerCase()}_`)) {
    const rest = m[1].slice(r.length + 1).replace(/^[A-Z]{2}_/, "").replace(/_/g, " ").trim();
    return rest || voll;
  }
  const ort = m[1].match(/^(.+)_[A-Z]{2}_(.+)$/);
  return ort ? `${ort[1]} ${ort[2]}`.replace(/_/g, " ").trim() : voll;
}

// Alle Schalter mit dem Label "Hausschalter", wie die Schloesser auch die ohne Raum; Verborgene und solche mit Kategorie zaehlen
// nicht, und nur switch.*, auch wenn das Label an etwas anderem steht. Die Leistung kommt vom Fuehler mit device_class power am
// selben Geraet (der erste nach Kennung), wo es einen gibt.
export function alleSchalter(hass) {
  const stockwerke = hass.floors || {}, bereiche = hass.areas || {}, geraete = hass.devices || {};
  const eintraege = Object.values(hass.entities || {}).filter(Boolean);
  const aus = [];
  for (const e of eintraege) {
    if (e.hidden || e.entity_category || !String(e.entity_id).startsWith("switch.") || !(e.labels || []).includes(HAUSSCHALTER)) continue;
    const s = hass.states[e.entity_id];
    if (!s) continue;
    const a = s.attributes || {};
    const raumId = e.area_id || (geraete[e.device_id] || {}).area_id || null;
    const bereich = bereiche[raumId] || null;
    const stock = bereich ? stockwerke[bereich.floor_id] : null;
    const raum = bereich ? bereich.name || bereich.area_id : "";
    const fuehler = e.device_id ? eintraege.filter((x) => x.device_id === e.device_id && !x.hidden && String(x.entity_id).startsWith("sensor.")
      && ((hass.states[x.entity_id] || {}).attributes || {}).device_class === "power").map((x) => x.entity_id).sort()[0] : undefined;
    const f = fuehler ? hass.states[fuehler] : null;
    aus.push({ id: e.entity_id, name: kurzName(a.friendly_name || e.entity_id, raum), raum, raumId: bereich ? raumId : null, zustand: s.state,
      watt: f ? zahl(f.state, f.attributes, { einheit: "W" }) : null, ebene: stock ? rohZahl(stock.level) ?? 0 : 99,
      symbol: FERNSEHER_SYMBOLE.has(e.icon || a.icon) ? "fernseher" : "steckdose" });
  }
  return aus.sort((x, y) => x.ebene - y.ebene || x.raum.localeCompare(y.raum, "de") || x.name.localeCompare(y.name, "de") || x.id.localeCompare(y.id));
}

// Im Haus-Bild steht seit 0.9.0 nur ein Hausschalter mit dem Fernseher-Symbol; die anderen stehen in ihrem Raum (01.11.).
// So bleibt das Feld Fernseher ein Knopf, auch wenn weitere Hausschalter dazukommen.
export function bildSchalter(hass) {
  return alleSchalter(hass).filter((x) => x.symbol === "fernseher");
}

// Seit 0.18.49 die Geraete einer Ansicht ohne das Label "Hausschalter" (Konfiguration geraete; im Office Bildschirm und Laptop, die in
// HA das Label "Steckdosen" tragen): dort zaehlen sie wie Hausschalter in ihrem Raum (Name, Zustand, Leistung), sonst nirgends. So
// aendert sich an den Labels in HA nichts. Nur Schalter (switch.*), die HA meldet.
export function schalterMitGeraeten(hass, config) {
  const haus = alleSchalter(hass);
  const ids = config && Array.isArray(config.geraete) ? config.geraete : [];
  const bereiche = hass.areas || {}, geraete = hass.devices || {}, eintraege = Object.values(hass.entities || {}).filter(Boolean);
  const zusatz = [];
  for (const id of ids) {
    if (!String(id).startsWith("switch.") || haus.some((x) => x.id === id) || zusatz.some((x) => x.id === id)) continue;
    const s = hass.states[id];
    if (!s) continue;
    const e = (hass.entities || {})[id] || {};
    const raumId = e.area_id || (geraete[e.device_id] || {}).area_id || null;
    const bereich = bereiche[raumId] || null;
    const raum = bereich ? bereich.name || bereich.area_id : "";
    const fuehler = e.device_id ? eintraege.filter((x) => x.device_id === e.device_id && !x.hidden && String(x.entity_id).startsWith("sensor.")
      && ((hass.states[x.entity_id] || {}).attributes || {}).device_class === "power").map((x) => x.entity_id).sort()[0] : undefined;
    const f = fuehler ? hass.states[fuehler] : null;
    zusatz.push({ id, name: kurzName((s.attributes || {}).friendly_name || id, raum), raum, raumId: bereich ? raumId : null, zustand: s.state,
      watt: f ? zahl(f.state, f.attributes, { einheit: "W" }) : null, ebene: 99, symbol: "steckdose" });
  }
  return [...haus, ...zusatz];
}

// Ein Schalter in einem Wort: an (mit der Leistung, wo das Geraet sie misst), aus, oder was HA sonst meldet.
export function schalterWort(x) {
  if (x.zustand === "on") return x.watt !== null ? `an · ${leistung(x.watt)}` : "an";
  if (x.zustand === "off") return "aus";
  return FEHLT.has(String(x.zustand)) ? "nicht erreichbar" : String(x.zustand);
}

// Solltemperatur: ein Wert, oder bei Heizen-und-Kuehlen der Bereich von unten bis oben (22,0–25,0 °C).
export function sollText(h) {
  if (h.soll !== null) return grad(h.soll);
  if (h.unten !== null || h.oben !== null) return `${h.unten === null ? STRICH : komma(h.unten, 1)}–${grad(h.oben)}`;
  return STRICH;
}

// --- KLINGEL (seit 0.18.57) -------------------------------------------------------------------------------------------------------
// Seit 25.11. auch in FOXhome (ein Raumtablet und beide Wand-iPads). Wie das Klingel-Popup der Zentrale
// (dashboard587, seit 26.09.: auf allen Tablets das Bild der Haustuer, ein Knopf oeffnet Haustuer und Wohnungstuer;
// lange druecken, beide Tueren sofort und gleichzeitig, immer). Je Karte
// (klingel:), ohne den Block aendert sich nichts:
//   klingel:
//     aktiv: input_boolean.klingel_popup          # on = Popup offen (eine Automation haelt ihn etwa 2 min an)
//     kamera: camera.haustuer                     # das Livebild (webrtc-camera wie im Fenster Kameras, sonst ein Standbild)
//     name: Haustür                                 # der Kopf, Vorgabe "Haustür"
//     tueren:                                       # gerufen wird lock.<dienst>, alle zugleich
//       - { entity: lock.haustuer, dienst: unlock, name: Haustür }
//       - { entity: lock.wohnungstuer, dienst: open, name: Wohnungstür }
// Die Regeln wie dort: genau ein Popup je Seite; Wirt ist die erste eingehaengte Karte mit klingel: und hass (eine Spalte der Uebersicht
// zaehlt nicht, sie hat den Block nur geerbt). Auf bei on, zu bei allem anderen. X und Escape schliessen fuer diese Phase (aktiv mit dem
// last_changed des on); ein neues Klingeln (neues last_changed, die Automation schaltet dafuer kurz aus und wieder an) oeffnet wieder. Keine
// Popup-Uhr. Es liegt ueber jedem anderen Popup von FOXhome (z-index 1001), schliesst keins und steht nicht in POPUPS: ein Popup, das sich
// darunter oeffnet (an der Wand "Wann laden?" von selbst), schliesst es nicht. "Türen öffnen" loest nur durch Halten aus (mitHalten,
// POPUP_ZEITEN.halten_ms). dienst ist unlock oder open; ohne ihn entscheidet die Eigenschaft des Schlosses (kann es oeffnen,
// supported_features & 1: open, sonst unlock); anderes geht nicht hinaus, die Zeile der Tuer sagt warum. Ohne Verbindung zu HA geht nichts
// hinaus. Ein Fehler in diesem Weg legt die Karte nicht still.
const KLINGEL_DIENSTE = ["unlock", "open"];
const klingelMerk = new WeakMap();
export function klingelKonfig(roh) {
  if (!roh || typeof roh !== "object" || Array.isArray(roh)) return null;
  if (klingelMerk.has(roh)) return klingelMerk.get(roh);
  let cfg = null;
  if (typeof roh.aktiv === "string" && roh.aktiv.includes(".")) {
    const tueren = (Array.isArray(roh.tueren) ? roh.tueren : []).filter((x) => x && typeof x === "object" && !Array.isArray(x)).map((x) => {
      const entity = typeof x.entity === "string" ? x.entity : "";
      const dienst = x.dienst === undefined || x.dienst === null || x.dienst === "" ? null : String(x.dienst);
      const fehler = !entity.startsWith("lock.") ? `„${entity || "?"}“ ist kein Schloss – nicht gesendet`
        : dienst !== null && !KLINGEL_DIENSTE.includes(dienst) ? `Dienst „${dienst}“ ist nicht erlaubt (nur unlock oder open) – nicht gesendet` : "";
      return { entity, dienst, name: typeof x.name === "string" && x.name ? x.name : entity || "Tür", fehler };
    });
    cfg = { aktiv: roh.aktiv, kamera: typeof roh.kamera === "string" && roh.kamera ? roh.kamera : null,
      name: typeof roh.name === "string" && roh.name ? roh.name : "Haustür", tueren };
  }
  klingelMerk.set(roh, cfg);
  return cfg;
}
// Der Dienst einer Tuer beim Druecken: der eingetragene, sonst nach der Eigenschaft des Schlosses; mit Fehler keiner.
function klingelDienst(tuer, hass) {
  if (tuer.fehler) return null;
  if (tuer.dienst) return tuer.dienst;
  const s = hass && hass.states ? hass.states[tuer.entity] : null;
  return s && s.attributes && Number(s.attributes.supported_features) & 1 ? "open" : "unlock";
}
// Die Zentrale je Seite: wer sich gemeldet hat, das offene Popup und die Phase, die das X geschlossen hat.
export const KLINGEL = {
  karten: new Set(),
  popup: null,
  weg: null,
  melden(karte) {
    const c = karte._config;
    const will = Boolean(karte.isConnected && c && klingelKonfig(c.klingel) && c.ansicht !== "spalte" && c.ansicht !== "teil");
    if (will) this.karten.add(karte);
    else this.karten.delete(karte);
    this.pruefen();
  },
  wirt() {
    for (const k of this.karten) if (k.isConnected && k._hass && k._hass.states && klingelKonfig(k._config && k._config.klingel)) return k;
    return null;
  },
  pruefen() {
    const k = this.wirt();
    if (!k) {
      this.schliessen();
      return;
    }
    const cfg = klingelKonfig(k._config.klingel), s = k._hass.states[cfg.aktiv];
    const phase = s && s.state === "on" ? `${cfg.aktiv}|${s.last_changed || ""}` : null;
    if (!phase) {
      this.weg = null;
      this.schliessen();
      return;
    }
    if (this.weg === phase) {
      this.schliessen();
      return;
    }
    if (this.popup && this.popup.isConnected) {
      Object.assign(this.popup, { _karte: k, _klingel: cfg, _phase: phase });
      this.popup.aktualisieren();
      return;
    }
    this.popup = FoxhomeKlingelPopup.zeigen(k, cfg, phase);
  },
  schliessen() {
    const p = this.popup;
    this.popup = null;
    if (p && p.isConnected) p.remove();
  },
};
function klingelMelden(karte) {
  try {
    if (!karte._config || (!karte._config.klingel && !KLINGEL.karten.has(karte))) return;
    KLINGEL.melden(karte);
  } catch (f) {
    console.error("[foxhome] Klingel-Popup:", f);
  }
}

class FoxhomeKarte extends HTMLElement {
  setConfig(config) {
    this._config = config || {};
    klingelMelden(this);
  }

  // Nach einer Meldung von HA hoechstens alle zeichnen_takt_ms neu (seit 0.11.3). HA meldet rund 13 Werte je Sekunde (Recorder
  // 03.11. 09:30), meist Leistungen, und bis 0.11.2 zeichnete jede Karte jede neu; das Wandtablet kam dabei nicht mit.
  set hass(hass) {
    // Von 0.18.68 bis 0.18.83 las die Karte hier FOXhomes Werte unter den alten Kennungen (Abschnitt UEBERNAHME); seit 0.18.84 direkt.
    this._hass = hass;
    // Die Klingel hoert jeden Stand, ohne den Takt des Zeichnens (Abschnitt KLINGEL).
    klingelMelden(this);
    this._planen(zeichnenTaktMs(this._config));
  }

  connectedCallback() {
    // Die Uhr in der Kopfleiste: alle 20 s neu zeichnen, auch wenn sich sonst nichts aendert. Beim Einhaengen sofort, damit
    // die Uebersicht ihre Spalten erst dann versorgt, wenn sie im Dokument stehen.
    if (!this._uhrTakt && typeof setInterval === "function") this._uhrTakt = setInterval(() => this._planen(), 20000);
    if (this._hass) this._planen();
    klingelMelden(this);
  }

  // Geht die Karte (anderer Bereich, Ansicht gewechselt), geht ihr Popup mit, ohne einen Befehl.
  disconnectedCallback() {
    if (this._uhrTakt) clearInterval(this._uhrTakt);
    this._uhrTakt = null;
    if (this._planUhr) clearTimeout(this._planUhr);
    this._planUhr = null;
    if (this._geplant === "uhr") this._geplant = false;
    if (this._popup) this._popup.schliessen();
    this._popup = null;
    if (this._lfPopup) { const p = this._lfPopup; this._lfPopup = null; p.schliessen(); }
    klingelMelden(this);
  }

  // Neu zeichnen im naechsten Bild. Mit takt (nur nach Meldungen von HA): nicht vor takt ms nach dem letzten Zeichnen, dann einmal
  // mit dem neuesten Stand. Eigene Anlaesse (Uhr, Tipp, Antwort eines Verlaufs, Einhaengen) rufen ohne takt und zeichnen sofort,
  // auch wenn schon eine spaetere Zeichnung wartet.
  _planen(takt = 0) {
    const frei = takt > 0 && this._gezeichnet ? this._gezeichnet + takt - Date.now() : 0;
    if (frei > 0) {
      if (this._geplant) return;
      this._geplant = "uhr";
      this._planUhr = setTimeout(() => {
        this._planUhr = null;
        this._geplant = false;
        this._planen();
      }, frei);
      return;
    }
    if (this._geplant === "uhr") {
      clearTimeout(this._planUhr);
      this._planUhr = null;
      this._geplant = false;
    }
    if (this._geplant) return;
    this._geplant = "bild";
    const zeichnen = () => {
      this._geplant = false;
      this._gezeichnet = Date.now();
      this._zeichnen();
    };
    if (typeof requestAnimationFrame === "function") requestAnimationFrame(zeichnen);
    else zeichnen();
  }

  getCardSize() {
    return 12;
  }

  getGridOptions() {
    return { columns: 12, rows: "auto" };
  }

  // Wo Logos, Bilder (bild_<teil>.jpg) und die Musik-Bibliothek liegen: seit 0.18.86 (Stufe 5e) nur aus der Konfiguration (logo_basis);
  // ohne sie zeigt die Karte keine Bilder und Logos (bis 0.18.85 /local/foxhome/ des Betreibers als Vorgabe).
  get _basis() {
    const b = this._config && this._config.logo_basis;
    return typeof b === "string" ? b.trim() : "";
  }

  // Seit 0.18.86 (Stufe 5e): ab wann FOXcar zurueckblaettert und zaehlt (rueckblick_ab) und ab wann FOXsun Verlaeufe zeigt (verlauf_ab), je
  // aus der Konfiguration, sonst der Tag, an dem FOXhome eingerichtet wurde (seit in der Teileliste), sonst offen (0). Bis 0.18.85 galten
  // die Tage des Betreibers als Vorgabe (RUECKBLICK_AB, FOXSUN_AB).
  get _rueckblickAb() {
    return ms(this._config && this._config.rueckblick_ab) || teileSeit(this._hass) || 0;
  }

  get _verlaufAb() {
    return ms(this._config && this._config.verlauf_ab) || teileSeit(this._hass) || 0;
  }

  // Seit 0.18.86 (Stufe 5e): die Quellen des Autos aus der Teileliste (auto.quellen, autoQuellen), die Konfiguration geht vor (auto,
  // standort, fahrtenbuch). Bis 0.18.85 standen die Kennungen des Betreibers in AUTO_APP, AUTO_STANDORT und AUTO_FAHRTENBUCH.
  _appIds() {
    return { ...autoQuellen(this._hass, AUTO_QUELLEN_APP), ...((this._config && this._config.auto) || {}) };
  }

  _standortIds() {
    return { ...AUTO_STANDORT, ...autoQuellen(this._hass, AUTO_QUELLEN_STANDORT), ...((this._config && this._config.standort) || {}) };
  }

  _fahrtenbuchIds() {
    return { ...teileIds(this._hass, AUTO_FAHRTENBUCH), ...autoQuellen(this._hass, AUTO_QUELLEN_FAHRTENBUCH),
      ...((this._config && this._config.fahrtenbuch) || {}) };
  }

  // Seit 0.18.86 (Stufe 5e): Name und Modell des Autos aus der Einrichtung (Teileliste, auto). Der Titel im Bild von FOXcar aus der
  // Konfiguration (auto_titel), sonst das Modell, sonst der Name, sonst "Auto"; bis 0.18.85 stand das Auto des Betreibers fest in der Karte.
  get _autoTitel() {
    const t = this._config && typeof this._config.auto_titel === "string" ? this._config.auto_titel.trim() : "";
    const a = autoAngaben(this._hass) || {};
    return t || a.modell || a.name || "Auto";
  }

  get _autoName() {
    return (autoAngaben(this._hass) || {}).name || "Auto";
  }

  // Seit 0.18.86 (Stufe 5e): der Name der Person mit der Rolle anwesenheit im Katalog (friendly_name, nur bei person.*), sonst "".
  _personName() {
    const statusId = statusIdVon(this._hass, this._config);
    const kat = katalogVon(this._hass, statusId, this._hass && this._hass.states ? this._hass.states[statusId] : null);
    const id = Array.isArray(kat) ? (this._paare(kat, ["anwesenheit"])[0] || [])[1] : null;
    const z = typeof id === "string" && id.startsWith("person.") && this._hass && this._hass.states ? this._hass.states[id] : null;
    const n = z && z.attributes ? z.attributes.friendly_name : null;
    return typeof n === "string" ? n.trim() : "";
  }

  // Seit 0.18.86 (Stufe 5e): was fluss() aus der Konfiguration braucht, das Bild der Anlage (anlage_bild) und das Zeichen des Autos.
  get _flussArt() {
    const b = this._config && typeof this._config.anlage_bild === "string" ? this._config.anlage_bild.trim() : "";
    return { anlage: b, auto: autoSymbol(this._config) };
  }

  // Seit 0.18.86 (Stufe 5e): was die LEDs der Box zeigen (box_licht: {laedt, pause, startet, update, stoerung}), nur aus der Konfiguration;
  // ohne sie fehlt die Zeile Licht im Fenster Wallbox. Bis 0.18.85 standen hier die Bedeutungen an der Box des Betreibers (LICHT_WORTE).
  get _boxLicht() {
    const b = this._config && this._config.box_licht;
    return b && typeof b === "object" && !Array.isArray(b) ? b : null;
  }

  // Seit 0.18.86 (Stufe 5e): die nutzbare Akkugroesse von FOXcar in kWh (AKKU_NETTO, ueber die Teileliste), ohne Wert null.
  get _akkuNetto() {
    const z = this._hass && this._hass.states ? this._hass.states[teilId(this._hass, AKKU_NETTO)] : null;
    return z ? rohZahl(z.state) : null;
  }

  get _zone() {
    return (this._hass && this._hass.config && this._hass.config.time_zone) || undefined;
  }

  // Zwei Ansichten: "spalte" in der Uebersicht (Logo und Kernfakten, ohne Kopfleiste) und sonst die Modulseite (Kopfleiste,
  // Logo, alle Details). Die Uebersicht selbst ist eine eigene Karte, die die vier Spalten traegt.
  get _istSpalte() {
    return Boolean(this._config && this._config.ansicht === "spalte");
  }

  get _istSeite() {
    return !this._istSpalte;
  }

  // Die Seite eines Bereichs an der Wand aus zwei iPads (seit 0.14.0): die Wandkarte (Uebersicht mit wand) traegt Kopfleiste und
  // Seitenwahl, die Modulkarte zeichnet nur den Inhalt ihrer Seite, geteilt in zwei Haelften (_teile). Sichtbar ist die Haelfte
  // ihres iPads (wand), die andere misst unsichtbar mit.
  get _istTeil() {
    return Boolean(this._config && this._config.ansicht === "teil");
  }

  // Ohne eigene Teilung steht alles links.
  _teile(w, katalog, uhr) {
    return { links: this._inhalt(w, katalog, uhr), rechts: "" };
  }

  get _aktiveSeite() {
    return this._istSeite ? this.teil : "uebersicht";
  }

  // Die Module lesen ueber den Katalog von FOXhome und sagen ohne ihn, dass er fehlt, statt Zahlen zu erfinden.
  get _brauchtKatalog() {
    return true;
  }

  get _zeitraum() {
    if (this._gewaehlt) return this._gewaehlt;
    const vorgabe = this._config && this._config.zeitraum;
    return ZEITRAEUME.includes(vorgabe) ? vorgabe : this.standardZeitraum;
  }

  // Seit 0.18.35: wie viele Zeitraeume zurueck (0: der jetzige) und welcher Tag der Prognose (0 heute, 1 morgen, negativ vergangen).
  get _versatz() {
    const v = Number(this._versatzLokal);
    return Number.isFinite(v) && v > 0 ? Math.floor(v) : 0;
  }

  get _prognoseTag() {
    const n = Number(this._prognoseTagLokal);
    return Number.isFinite(n) ? n : 1;
  }

  _kalenderOeffnen(ziel, knopf) {
    const uhr = this._uhr(), heute = ortsdatum(this._zone, uhr.datum);
    if (ziel === "prognose") {
      const gew = tagPlus(heute, this._prognoseTag);
      const zurueck = this._prognoseVerlauf(uhr).zurueck;
      this._popup = FoxhomeKalenderPopup.oeffnen(this, knopf, { _ziel: ziel, _zeitraum: "tag", _ab: tagPlus(heute, -zurueck), _bis: tagPlus(heute, PROGNOSE_TAGE.length - 1),
        _gewaehlt: gew, _monat: gew.slice(0, 7), _titel: "Prognose: Tag wählen", _unter: `bis 3 Tage voraus; je Stunde und Dachfläche ${PROGNOSE_ZURUECK + 1} Tage zurück` });
      return;
    }
    const z = this._zeitraum, f = zeitraumFaecher(this._zone, uhr.datum, z, this._versatz);
    const gew = ortsdatum(this._zone, new Date(f.anfang.getTime() + 12 * 3600000));
    const ab = ortsdatum(this._zone, new Date(this._verlaufAb));
    this._popup = FoxhomeKalenderPopup.oeffnen(this, knopf, { _ziel: ziel, _zeitraum: z, _ab: ab, _bis: heute, _gewaehlt: gew, _monat: gew.slice(0, 7),
      _titel: { tag: "Tag wählen", woche: "Woche wählen", monat: "Monat wählen", jahr: "Jahr wählen" }[z], _unter: "Verbrauch, Energie und Verläufe" });
  }

  _kalenderWahl(ziel, datum) {
    const heute = ortsdatum(this._zone, this._uhr().datum);
    if (ziel === "prognose") this._prognoseTagLokal = Math.max(-this._prognoseVerlauf(this._uhr()).zurueck, Math.min(PROGNOSE_TAGE.length - 1, -zeitraeumeZurueck("tag", datum, heute)));
    else this._versatzLokal = Math.max(0, zeitraeumeZurueck(this._zeitraum, datum, heute));
    this._planen();
  }

  // Der Pfad des Dashboards fuer die Leiste: aus der Konfiguration, sonst der erste Teil der Adresse.
  get _dashboardPfad() {
    const vorgabe = this._config && this._config.dashboard;
    if (vorgabe) return `/${String(vorgabe).replace(/^\/+|\/+$/g, "")}`;
    const erster = (typeof location !== "undefined" ? location.pathname : "/").split("/").filter(Boolean)[0];
    return `/${erster || "foxhome-dashboard"}`;
  }

  _uhr() {
    const zone = this._zone;
    const datum = this._config && this._config.jetzt ? new Date(this._config.jetzt) : new Date();
    const format = (o) => uhrFormat(zone, o);
    const t = {};
    for (const p of format({ weekday: "short", day: "numeric", month: "long", year: "numeric" }).formatToParts(datum)) t[p.type] = p.value;
    return {
      datum, stunde: zeitteile(zone, datum).hour,
      zeit: format({ hour: "2-digit", minute: "2-digit" }).format(datum),
      tag: `${t.weekday} ${t.day}. ${t.month} ${t.year}`,
      kurz: format({ weekday: "short", day: "2-digit", month: "2-digit", year: "numeric" }).format(datum).replace(",", ""),
    };
  }

  // Die Knoepfe der Karten: Zeitraum (zeichnet neu), Seite (wechselt die Ansicht des Dashboards) und Geraet (oeffnet das
  // Geraete-Popup von FOXdev). Keiner von ihnen ruft einen Dienst; geschaltet wird erst im Popup.
  _klick(ereignis) {
    const knopf = ereignis.target && ereignis.target.closest ? ereignis.target.closest("button[data-anzeige]") : null;
    if (!knopf) return;
    const { anzeige, wert } = knopf.dataset;
    if (anzeige === "zeitraum" && ZEITRAEUME.includes(wert)) {
      this._gewaehlt = wert;
      this._versatzLokal = 0;
      this._planen();
    } else if (anzeige === "versatz") {
      this._versatzLokal = Math.max(0, Math.floor(Number(wert) || 0));
      this._planen();
    } else if (anzeige === "prognosetag") {
      const tag = Math.min(PROGNOSE_TAGE.length - 1, Math.round(Number(wert) || 0));
      this._prognoseTagLokal = tag >= -PROGNOSE_ZURUECK ? tag : Math.max(-this._prognoseVerlauf(this._uhr()).zurueck, tag);
      this._planen();
    } else if (anzeige === "kalender") {
      this._kalenderOeffnen(wert, knopf);
    } else if (anzeige === "seite") {
      const seite = SEITEN.find((s) => s[0] === wert);
      if (seite && wert !== this._aktiveSeite) this._navigieren(`${this._dashboardPfad}/${seite[3]}`);
    } else if (anzeige === "geraet" && wert) {
      this._geraetOeffnen(wert, knopf);
    } else if (anzeige === "haus" && wert) {
      this._hausOeffnen(wert, knopf);
    } else if (anzeige === "raumgeraet" && wert) {
      this._raumGeraet(wert, knopf);
    } else if (anzeige === "raumheizung" && wert) {
      this._raumHeizung(wert, knopf);
    } else if (anzeige === "auto" && wert) {
      this._autoOeffnen(wert, knopf);
    }
  }

  _geraetOeffnen() {}

  _hausOeffnen() {}

  _raumGeraet() {}

  _raumHeizung() {}

  _autoOeffnen() {}

  // Wie HAs eigenes navigate(): Adresse setzen und dem Frontend den Wechsel melden. Der Zusatz der Adresse geht mit (seitenZiel).
  _navigieren(ziel) {
    history.pushState(null, "", seitenZiel(ziel, typeof location !== "undefined" ? location.search : ""));
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  // Liest einen Verlauf, hoechstens alle 10 Minuten neu (und sofort, wenn sich die Anfrage aendert, also um Mitternacht
  // oder beim Wechsel des Zeitraums). Bis die Antwort da ist, zeigt die Karte den letzten Stand; die Antwort zeichnet neu.
  // behalten (seit 0.12.0, fuer Reihen mit eigener Zeitachse wie die Kurve des Ladestands): auch bei geaenderter Anfrage den
  // letzten Stand zeigen, bis die neue Antwort da ist.
  _verlauf(schluessel, anfrage, behalten = false, frisch = ZEHN_MINUTEN_MS) {
    this._verlaeufe_ = this._verlaeufe_ || {};
    const alt = this._verlaeufe_[schluessel];
    const kennung = JSON.stringify(anfrage);
    const jetzt = Date.now();
    if (alt && alt.kennung === kennung && (alt.laeuft || jetzt - alt.zeit < frisch)) return alt;
    const neu = { kennung, zeit: jetzt, laeuft: true, daten: alt && (alt.kennung === kennung || behalten) ? alt.daten : null, fehler: null };
    this._verlaeufe_[schluessel] = neu;
    if (!this._hass || typeof this._hass.callWS !== "function") {
      Object.assign(neu, { laeuft: false, fehler: "keine Leseverbindung" });
      return neu;
    }
    Promise.resolve()
      .then(() => this._hass.callWS(anfrage))
      .then((daten) => { neu.daten = daten; }, (f) => { neu.fehler = String((f && f.message) || f); })
      .finally(() => { neu.laeuft = false; this._planen(); });
    return neu;
  }

  // Liest ueber HAs REST-Schnittstelle mit GET (seit 0.13.0: die Termine des Fahrtenbuchs), wie ein Verlauf hoechstens alle frisch ms
  // (sonst 10 Minuten) neu und sofort, wenn sich der Pfad aendert; bis die neue Antwort da ist, bleibt die alte stehen.
  _apiLesen(schluessel, pfad, frisch = ZEHN_MINUTEN_MS) {
    this._api_ = this._api_ || {};
    const alt = this._api_[schluessel], jetzt = Date.now();
    if (alt && alt.pfad === pfad && (alt.laeuft || jetzt - alt.zeit < frisch)) return alt;
    const neu = { pfad, zeit: jetzt, laeuft: true, daten: alt ? alt.daten : null, fehler: null };
    this._api_[schluessel] = neu;
    if (!this._hass || typeof this._hass.callApi !== "function") {
      Object.assign(neu, { laeuft: false, fehler: "keine Leseverbindung" });
      return neu;
    }
    Promise.resolve()
      .then(() => this._hass.callApi("GET", pfad))
      .then((daten) => { neu.daten = daten; }, (f) => { neu.fehler = String((f && (f.message || f.body || f)) || "nicht lesbar"); })
      .finally(() => { neu.laeuft = false; this._planen(); });
    return neu;
  }

  // Ein lesender Dienst mit Antwort (seit 0.11.0: foxcore.get_access_log fuer die Schloss-Ereignisse, ohne Wirkung), eine Minute
  // zwischengespeichert; danach zeichnet die Karte neu. Seit 0.18.69 nehmen die zwei Leser der Uebernahme von Baustein 6 (Prognose-Rueckblick,
  // Ausweis-Scans) Domain und Namen aus dienste und tragen beide im Schluessel: wechselt die Domain, fragt die Karte sofort neu und zeigt
  // keine Antwort des anderen Dienstes.
  _dienstLesen(schluessel, domain, dienst, daten, frisch = 60000) {
    this._dienste_ = this._dienste_ || {};
    const alt = this._dienste_[schluessel], jetzt = Date.now();
    if (alt && (alt.laeuft || jetzt - alt.zeit < frisch)) return alt;
    const neu = { zeit: jetzt, laeuft: true, daten: alt ? alt.daten : null, fehler: null };
    this._dienste_[schluessel] = neu;
    if (!this._hass || typeof this._hass.callService !== "function") {
      Object.assign(neu, { laeuft: false, fehler: "keine Verbindung" });
      return neu;
    }
    Promise.resolve()
      .then(() => this._hass.callService(domain, dienst, daten, undefined, false, true))
      .then((r) => { neu.daten = r && typeof r === "object" && "response" in r ? r.response : r; }, (f) => { neu.fehler = String((f && f.message) || f); })
      .finally(() => { neu.laeuft = false; this._planen(); });
    return neu;
  }

  // Je Name [Name, Kennung, Vorgaenger]; seit 0.18.69 mit dem Vorgaenger des Katalogeintrags (leer oder ohne: keiner), Abschnitt
  // UEBERNAHME VON BAUSTEIN 6.
  _paare(katalog, namen) {
    return namen.map((name) => {
      const g = katalog.find((x) => x.name === name) || {};
      return [name, g.entity_id, g.vorgaenger];
    }).filter(([, id]) => id);
  }

  _statistik(schluessel, katalog, namen, art, start, periode, ende = null, typen = null, frisch = ZEHN_MINUTEN_MS) {
    const paare = this._paare(katalog, namen);
    if (!paare.length) return { paare, daten: null, fehler: "nicht im Katalog" };
    // Seit 0.18.69 in einer Frage mit den Vorgaengern (03.12.2026: die Statistik eines neuen Sensors beginnt am Uebernahmetag). Die
    // Kennungen stehen auch im Schluessel des Zwischenspeichers: Uebernahme und Rueckweg haben je ihren Eintrag, keiner ueberschreibt den
    // anderen.
    const kennungen = paare.flatMap(([, id, vorgaenger]) => (vorgaenger ? [id, vorgaenger] : [id]));
    const anfrage = {
      type: "recorder/statistics_during_period", start_time: start.toISOString(), statistic_ids: kennungen, period: periode,
      types: typen || [art], units: art === "mean" ? { power: "W" } : { energy: "kWh" },
    };
    // Seit dem seit 0.15.0 mit Ende (der Rueckblick fragt vergangene Zeitraeume).
    if (ende) anfrage.end_time = ende.toISOString();
    return { paare, ...this._verlauf(`${schluessel}|${kennungen.join(",")}`, anfrage, false, frisch) };
  }

  // Verlaeufe fuer einen Zeitraum: Leistungen aus Stundenmitteln (kWh = Summe der vollen Stunden), Zaehler aus der Aenderung
  // je Stunde (Tag) oder je Tag (sonst). Liefert je Name die Werte je Fach und ihre Summe, dazu die letzte volle Stunde.
  // Seit 0.18.35 auch vergangene Zeitraeume (versatz, mit Ende) und im jetzigen die laufende Stunde (15.11.: schneller als stuendlich, moeglichst live):
  // zu den Stundenmitteln die 5-Minuten-Mittel seit der juengsten vollen Stunde (HA rechnet sie alle 5 Minuten), zu den Zaehlern, was sie
  // seit dem Stand ihrer juengsten Stunde gezaehlt haben (zaehlerSeit, live mit jedem neuen Zaehlerstand). Beides in eigenen Fragen,
  // hoechstens alle 5 Minuten neu; die Fragen der vollen Stunden bleiben, wie sie waren. stunden haelt je Name die Stunden in kWh (die
  // laufende als eine Zeile mehr), fuer die Teilung des Verbrauchs je Stunde (verbrauchTeilung); bis5 das Ende der juengsten 5 Minuten.
  _verlaeufe(katalog, uhr, mittel, zaehler, zeitraum = this._zeitraum, versatz = 0) {
    const f = versatz > 0 ? zeitraumFaecher(this._zone, uhr.datum, zeitraum, versatz) : faecher(this._zone, uhr.datum, zeitraum);
    const aus = { f, zeitraum, versatz, reihen: {}, stunden: {}, fehler: null, bisTs: null, bis5: null, live: false, laedt: false, spruenge: 0 };
    const lade = (namen, art, periode) => {
      if (!namen.length) return;
      const st = this._statistik(`${art}:${periode}:${zeitraum}${versatz > 0 ? `:${versatz}` : ""}:${namen.join(",")}`, katalog, namen, art, f.anfang, periode, versatz > 0 ? f.ende : null);
      if (st.fehler) aus.fehler = "Verlauf nicht lesbar";
      if (art === "mean" && !st.daten && !st.fehler) aus.laedt = true;
      // Seit 0.18.69 je Startzeit zusammengefuehrt mit dem Vorgaenger (reiheMit): der Rueckblick vor dem Uebernahmetag bleibt lueckenlos.
      for (const [name, id, vorgaenger] of st.paare) {
        const zeilen = reiheMit(st.daten, id, vorgaenger, art);
        if (art === "change") aus.spruenge += zeilen.filter((z) => z.sprung && f.fach(z.start) >= 0).length;
        if (art === "mean") for (const z of zeilen) if (z.wert !== null) aus.bisTs = Math.max(aus.bisTs || 0, z.start + 3600000);
        const werte = aufFaecher(zeilen, f, art === "mean" ? 0.001 : 1);
        aus.reihen[name] = { werte, summe: summe(werte) };
        if (periode === "hour") aus.stunden[name] = zeilen.filter((z) => z.wert !== null).map((z) => ({ start: z.start, kwh: z.wert * (art === "mean" ? 0.001 : 1) }));
      }
    };
    lade(mittel, "mean", "hour");
    lade(zaehler, "change", zeitraum === "tag" ? "hour" : "day");
    if (versatz === 0 && !aus.fehler) this._laufendeStunde(katalog, uhr, mittel, zaehler, aus);
    return aus;
  }

  _reihe(v, name) {
    return v.reihen[name] || { werte: new Array(v.f.n).fill(null), summe: null };
  }

  // Die laufende Stunde (seit 0.18.35) in ihr Fach: die Leistungen aus den 5-Minuten-Mitteln seit dem Ende der juengsten vollen Stunde,
  // die Zaehler aus ihrem Stand jetzt gegen den am Ende ihrer juengsten Stunde. Ohne Antwort oder ohne Stand bleibt es bei den vollen Stunden.
  _laufendeStunde(katalog, uhr, mittel, zaehler, aus) {
    const f = aus.f, jetzt = uhr.datum.getTime(), stunde0 = Math.floor(jetzt / 3600000) * 3600000;
    const plusFach = (name, ts, kwh) => {
      const i = f.fach(ts);
      if (!aus.reihen[name] || i < 0 || i >= f.n || !(kwh > 0)) return;
      aus.reihen[name].werte[i] = (aus.reihen[name].werte[i] || 0) + kwh;
      aus.reihen[name].summe = summe(aus.reihen[name].werte);
      (aus.stunden[name] = aus.stunden[name] || []).push({ start: ts, kwh });
      aus.live = true;
    };
    // Erst wenn die vollen Stunden da sind (sonst fragte die Karte die 5 Minuten ab dem Anfang des Zeitraums, beim Jahr umsonst und gross);
    // hat der Zeitraum noch keine volle Stunde (kurz nach Mitternacht), ab seinem Anfang.
    const ab = aus.bisTs ? Math.max(aus.bisTs, f.anfang.getTime()) : jetzt - f.anfang.getTime() <= 2 * 3600000 ? f.anfang.getTime() : null;
    if (mittel.length && !aus.laedt && ab !== null && jetzt - ab >= FUENF_MINUTEN_MS) {
      const st = this._statistik(`mean:5minute:${mittel.join(",")}`, katalog, mittel, "mean", new Date(ab), "5minute", null, null, FUENF_MINUTEN_MS);
      // Seit 0.18.69 auch hier mit dem Vorgaenger (reiheMit): am Uebernahmetag rechnet HA die 5 Minuten des neuen Sensors erst ab seinem Start.
      for (const [name, id, vorgaenger] of st.paare) {
        const zeilen = reiheMit(st.daten, id, vorgaenger, "mean").filter((z) => z.wert !== null && z.start >= ab && z.start + 300000 <= jetzt);
        if (!zeilen.length) continue;
        // Je Stunde: kurz nach der vollen Stunde rechnet HA deren Mittel noch, dann reichen die 5 Minuten in die Stunde davor zurueck.
        const jeStunde = new Map();
        for (const z of zeilen) { const h = Math.floor(z.start / 3600000) * 3600000; jeStunde.set(h, (jeStunde.get(h) || 0) + z.wert * (5 / 60) * 0.001); }
        for (const [h, x] of jeStunde) plusFach(name, h, x);
        aus.bis5 = Math.max(aus.bis5 || 0, zeilen[zeilen.length - 1].start + 300000);
      }
    }
    if (zaehler.length) {
      const st = this._statistik(`stand:${zaehler.join(",")}`, katalog, zaehler, "change", new Date(stunde0 - 3 * 3600000), "hour", null, ["state"], FUENF_MINUTEN_MS);
      for (const [name, id] of st.paare) {
        const zeilen = ((st.daten && st.daten[id]) || []).map((z) => ms(z.start)).filter((x) => x !== null);
        if (!zeilen.length) continue;
        const plus = zaehlerSeit(st.daten, id, this._hass && this._hass.states[id]);
        if (plus !== null) plusFach(name, Math.max(...zeilen) + 3600000, plus);
      }
    }
  }

  _historie(katalog, namen, start) {
    const paare = this._paare(katalog, namen);
    if (!paare.length) return { paare, daten: null, fehler: "nicht im Katalog" };
    const anfrage = {
      type: "history/history_during_period", start_time: start.toISOString(), entity_ids: paare.map(([, id]) => id),
      minimal_response: true, no_attributes: true, significant_changes_only: false,
    };
    return { paare, ...this._verlauf(`historie:${anfrage.entity_ids.join(",")}`, anfrage) };
  }

  // Katalog und Messwerte wie beim Zeichnen, fuer die Fenster der Karte (seit 0.12.0); ohne Katalog beide null.
  _lesestand() {
    const statusId = statusIdVon(this._hass, this._config);
    const status = this._hass && this._hass.states[statusId];
    const katalog = katalogVon(this._hass, statusId, status);
    return Array.isArray(katalog) ? { katalog, w: mitLadeart(messwerte(this._hass, katalog), this._hass, this._config) } : { katalog: null, w: null };
  }

  _zeichnen() {
    if (!this._hass) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ereignis) => this._klick(ereignis));
    }
    const statusId = statusIdVon(this._hass, this._config);
    const status = this._hass.states[statusId];
    const katalog = katalogVon(this._hass, statusId, status);
    const w = Array.isArray(katalog) ? mitLadeart(messwerte(this._hass, katalog), this._hass, this._config) : null;
    const html = `<style>${STIL}</style>${this._karte({ w, katalog, uhr: this._uhr(), status, statusId })}`;
    if (html !== this._letztes) {
      const vorlage = document.createElement("template");
      vorlage.innerHTML = html;
      abgleichen(this.shadowRoot, vorlage.content);
      this._letztes = html;
    }
    this._weiterreichen();
  }

  // Eine Modulkarte: als Seite mit Kopfleiste, darunter im Rahmen Logo und Inhalt; als Spalte der Uebersicht nur das Bild,
  // ohne Ueberschrift und ohne Rahmen, klein mit dem Logo (26.10.; sonst stand alles doppelt).
  // Die Klasse
  // foxcore-card nimmt die Karte aus dem Rahmen aus, den das Theme FOXcore per card-mod um jede andere ha-card legt.
  _karte({ w, katalog, uhr, status, statusId }) {
    const hinweis = `<div class="hinweis">FOXhome liest noch nicht: ${schutz(statusId)} fehlt oder hat keinen Katalog.</div>`;
    const fehlt = !w && this._brauchtKatalog;
    if (this._istSpalte) {
      return `<ha-card class="fh foxcore-card ${this.teil} spalte" lang="de">${fehlt ? this._held(hinweis) : this._kern(w, katalog, uhr)}</ha-card>`;
    }
    if (this._istTeil) {
      const eigen = wandHaelfte(this._config) || "links";
      const teile = fehlt ? { links: hinweis, rechts: "" } : this._teile(w, katalog, uhr);
      const haelfte = (h) => (h === eigen ? `<div class="teilseite ${h}"><div class="rahmen">${teile[h]}</div></div>`
        : `<div class="teilseite ${h} aus" aria-hidden="true" inert><div class="rahmen">${teile[h]}</div></div>`);
      return `<ha-card class="fh foxcore-card ${this.teil} seite teil" lang="de">${haelfte("links")}${haelfte("rechts")}</ha-card>`;
    }
    const wand = wandMerkmale(this);
    return `<ha-card class="fh foxcore-card ${this.teil} seite${wand.klasse}"${wand.stil} lang="de">${this._kopfleiste(uhr, w, status)}
      <div class="rahmen">${this._modulkopf()}${fehlt ? hinweis : this._inhalt(w, katalog, uhr)}</div></ha-card>`;
  }

  // Das offene Popup der Karte zeichnet mit jedem neuen Stand neu: es zeigt immer die Lage von jetzt.
  _weiterreichen() {
    if (this._popup && this._popup.isConnected) this._popup.aktualisieren();
  }

  // Das Logo links in der Kopfleiste (seit 0.8.15, 30.10.: auf den Unterseiten das Logo der Seite statt des FOXhome-Logos,
  // das spart Flaeche): auf der Seite
  // eines Bereichs dessen Logo, in der Uebersicht und im Haus das von FOXhome. Datei und Name fuer alt.
  get _kopfLogo() {
    return this.logo && this.logo !== KOPF_LOGO ? [this.logo, this.titel] : [KOPF_LOGO, "FOXhome"];
  }

  // Die Kopfleiste, einmal je Seite (Betreiber 26.10.: in der Uebersicht stoerte, dass jede Spalte Uhr, Wetter und Knopfreihe
  // trug): oben Logo (_kopfLogo), Uhr mit Datum, Wetter, Muell und zur Bahnzeit die Bahn, darunter die Seitenwahl.
  _kopfleiste(uhr, w, status) {
    let wetter = "";
    if (w && (w.wetter !== undefined || w.aussen_c !== undefined)) {
      const [symbol, wort] = WETTER[w.wetter] || ["wolke", w.wetter || STRICH];
      wetter = `<div class="wetter">${ic(symbol)}<b>${schutz(grad(w.aussen_c))}</b><span>${schutz(wort)}</span></div>`;
    }
    const zeichen = w && status.state === "Fehler" ? `<span class="zeichen" title="${schutz(status.attributes.fehler)}">Aufnahme gestört</span>` : "";
    const [datei, name] = this._kopfLogo;
    const logo = datei && this._basis ? `<img class="hauslogo" src="${schutz(this._basis)}${datei}?v=${VERSION}" alt="${schutz(name)}">` : "";
    const zeit = `<div class="uhr"><b>${schutz(uhr.zeit)}</b><span>${schutz(uhr.tag)}</span></div>`;
    // An der Wand aus zwei iPads traegt jedes seine Haelfte: links Logo (auf FOXsun und FOXcar deren Logo), Uhr und Wetter, rechts
    // Muell, Bahn und das Zeichen in einer Zeile, ohne Logo: so sind beide Kopfzeilen gleich hoch, die Seitenwahl steht auf beiden
    // iPads auf einer Linie, und an der Wand steht nur ein Logo. Welche Seite rechts offen ist, zeigt die Seitenwahl.
    const h = wandHaelfte(this._config);
    // Seit 0.18.57 im Raumtablett (module, nicht an der Wand; 25.11.):
    // Logo links, die Uhr in der Mitte, das Wetter ganz rechts,
    // darunter der Muell in einer Zeile. Alle anderen Kopfleisten wie bisher.
    const raum = !h && Array.isArray(this._config && this._config.module) && this._config.module.length > 0;
    const inhalt = h === "links" ? `${logo}${zeit}${wetter}${this._musikKnopf()}`
      : h === "rechts" ? `${this._muell(uhr)}${this._bahn(uhr)}${zeichen}${this._musikKnopf()}`
      : raum ? `${logo}${zeit}${wetter}${this._muell(uhr, true)}${this._bahn(uhr)}${zeichen}`
      : `${logo}${zeit}${wetter}
      ${this._muell(uhr)}${this._bahn(uhr)}${zeichen}`;
    return `<header class="kopfleiste"><div class="kopf rahmen${raum ? " raumkopf" : ""}">${inhalt}</div>${this._config && this._config.seitenwahl === false ? "" : this._leiste()}</header>`;
  }

  // Der Musik-Knopf der Wand (seit 0.16.0); die Uebersicht an der Wand traegt ihn, alle anderen Karten nicht.
  _musikKnopf() {
    return "";
  }

  _muell(uhr, einzeilig = false) {
    const termine = muellTermine(this._hass, this._zone, uhr.datum, this._config && this._config.muell);
    if (!termine.length) return "";
    const [erste, ...weitere] = termine;
    const punkt = (t) => `<i style="background:${t.farbe}"></i>`;
    // Seit 0.18.57 im Raumtablett in einer Zeile, der naechste Termin groesser und fett (Abschnitt _kopfleiste).
    if (einzeilig) return `<div class="muell einzeilig">${ic("muell")}<div><b>${punkt(erste)}${schutz(erste.wort)} ${schutz(abholWort(erste))}</b>${weitere.map((x) =>
      `<span>${punkt(x)}${schutz(x.wort)} ${schutz(abholWort(x))}</span>`).join("")}</div></div>`;
    return `<div class="muell">${ic("muell")}<div><b>${punkt(erste)}${schutz(erste.wort)} ${schutz(abholWort(erste))}</b>
      <span>${weitere.map((t) => `${punkt(t)}${schutz(t.wort)} ${schutz(abholWort(t))}`).join(" · ")}</span></div></div>`;
  }

  // Seit 0.18.85 (Stufe 5d) nur mit bahn (Sensor der Abfahrten), mit bahn_zeit nur, solange dieser Schalter an ist.
  _bahn(uhr) {
    const id = this._config && typeof this._config.bahn === "string" ? this._config.bahn : "";
    if (!id) return "";
    const zeitId = this._config.bahn_zeit;
    if (zeitId) {
      const schalter = this._hass.states[zeitId];
      if (!schalter || schalter.state !== "on") return "";
    }
    const abfahrten = bahnAbfahrten(this._hass, uhr.datum, id);
    if (!abfahrten.length) return "";
    const zeit = (a) => (a.faellt ? `<em class="rot">${schutz(a.zeit)} fällt aus</em>` : `${schutz(a.zeit)}${a.spaet > 0 ? ` <em class="${a.spaet >= 5 ? "rot" : "gelb"}">+${a.spaet}</em>` : ""}`);
    const [erste, ...weitere] = abfahrten;
    const ziel = erste.ziel.includes("-") ? erste.ziel.slice(erste.ziel.lastIndexOf("-") + 1) : erste.ziel;
    const meldung = ((this._hass.states[id].attributes.station_messages || [])[0] || {}).text;
    return `<div class="bahn">${ic("zug")}<div><b>${schutz(erste.zug)} ${zeit(erste)}</b>
      <span>${weitere.slice(0, 2).map(zeit).join(" · ")}${ziel ? ` · nach ${schutz(ziel)}` : ""}</span>${meldung ? `<span class="meldung">${schutz(meldung)}</span>` : ""}</div></div>`;
  }

  // Den grossen Logoblock mit dem Spruch unter der Seitenwahl gibt es seit 0.8.15 nicht mehr: das Logo steht in der Kopfleiste
  // (_kopfLogo), der Inhalt rueckt hoch. In der Uebersicht steht nur das Bild, klein mit dem Logo (_held); das Haus behaelt
  // seinen Titel.
  _modulkopf() {
    return "";
  }

  _leiste() {
    const aktiv = this._aktiveSeite;
    const ids = seitenWahl(this._config);
    // Seit 0.18.85: die eigene Seite steht immer in der Leiste (FOXmusic oder FOXcook auch ohne seiten, eine Seite auch ohne ihre
    // Teile), ausser an der Wand: dort zeigt jede Haelfte nur ihre Seiten.
    if (!wandHaelfte(this._config) && SEITEN.some(([s]) => s === aktiv) && !ids.includes(aktiv)) ids.push(aktiv);
    const seiten = ids.filter((id) => id === aktiv || seiteDa(this._hass, id)).map((id) => SEITEN.find(([s]) => s === id));
    return `<nav class="leiste" aria-label="Seiten">${seiten.map(([id, wort, symbol]) =>
      `<button type="button" data-anzeige="seite" data-wert="${id}" aria-label="${wort}" class="${id === aktiv ? "an" : ""}"${id === aktiv ? ' aria-current="page"' : ""}>${ic(id === "car" ? autoSymbol(this._config) : symbol)}<span>${wort}</span></button>`).join("")}</nav>`;
  }

  _reiter() {
    const z = this._zeitraum;
    return `<div class="reiter" role="group" aria-label="Zeitraum">${ZEITRAEUME.map((w) =>
      `<button type="button" data-anzeige="zeitraum" data-wert="${w}" class="${w === z ? "an" : ""}" aria-pressed="${w === z}">${ZEITRAUM_WORT[w]}</button>`).join("")}</div>`;
  }

  // Das Bild einer Kachel. In der Uebersicht traegt es oben rechts klein das Logo des Bereichs, ein eigenes Feld (die
  // Aussentemperatur beim Haus) steht darunter.
  // Seit 0.18.19 steht davor, was hinter allem liegt (hinten: die Karte im Bild von FOXcar).
  _held(inhalt, rechts = "", unten = "", hinten = "") {
    const bild = (this._config && this._config.bild) || (this._basis ? `${this._basis}bild_${this.teil}.jpg?v=${VERSION}` : "");
    const ecke = (this._istSpalte && this.logo && this._basis ? `<img class="heldlogo" src="${schutz(this._basis)}${this.logo}?v=${VERSION}" alt="${this.titel}">` : "") + rechts;
    return `<div class="held"${bild ? ` style="--bild:url('${schutz(bild)}')"` : ""}>${hinten}<div class="links">${inhalt}</div>${ecke}${unten}</div>`;
  }

  _kopf(symbol, titel, unter = "", rechts = "") {
    return `<div class="kkopf"><span class="kic">${ic(symbol)}</span><div class="ktitel"><b>${schutz(titel)}</b>${unter ? `<small>${unter}</small>` : ""}</div>${rechts}</div>`;
  }

  // Ein kleiner Wertkasten; die Einheit steht kleiner, damit auch "1285,89 kWh" in eine schmale Spalte passt.
  _mini(name, wert, klasse = "") {
    const t = String(wert === null || wert === undefined ? STRICH : wert);
    const m = t.match(/^(.*?)( (?:kWh|kW|W|%|A|min|°C))$/);
    const inhalt = m ? `${schutz(m[1])}<small class="einheit">${schutz(m[2])}</small>` : schutz(t);
    return `<div class="mini"><small>${schutz(name)}</small><b class="${klasse}" title="${schutz(t)}">${inhalt}</b></div>`;
  }

  _grosswert(wert, einheit, stellen) {
    const fehlt = wert === null || wert === undefined;
    return `<div class="grosswert${fehlt ? " fehlt" : ""}">${fehlt ? STRICH : komma(wert, stellen)}<small>${einheit}</small></div>`;
  }

  _legende(eintraege) {
    return `<div class="legende-zeile">${eintraege.map(([farbe, wort, rand]) =>
      `<span><i style="background:${farbe}${rand ? ";border:1px solid var(--hell)" : ""}"></i>${schutz(wort)}</span>`).join("")}</div>`;
  }

  _bis(v) {
    // Seit 0.18.35 mit der laufenden Stunde: bis zu den juengsten 5 Minuten (die Zaehler stehen live darin).
    if (v.bis5) return `bis ${zeitText(this._zone, v.bis5, v.zeitraum !== "tag")} Uhr`;
    return v.bisTs ? `volle Stunden bis ${zeitText(this._zone, v.bisTs, v.zeitraum !== "tag")} Uhr` : "noch keine volle Stunde";
  }

  _spruenge(n) {
    return n === 1 ? "ein Zählersprung ausgelassen" : `${n} Zählersprünge ausgelassen`;
  }
}

// --- HALTEN (seit 0.8.2 im Haus-Popup, seit 0.8.6 auch am Hausschalter im Haus-Bild) -----------------------------------------
// Ein Knopf mit data-halten loest nur durch Halten aus, wie "Türen öffnen" an der Klingel der Zentrale (die Regeln stehen im
// Abschnitt HAUS-POPUP). Popup und Haus-Karte teilen sich diese Mechanik. Was nach dem Halten geschieht, sagt jede selbst
// (_haltEnde), ebenso, wo ein Hinweis steht (_hinweisSetzen) und ob gerade gesperrt ist (_gesperrt). data-wert nennt, woran
// gehalten wird: am Ende muss derselbe Knopf mit demselben Befehl und Wert noch da sein.
const mitHalten = (Basis) => class extends Basis {
  constructor() {
    super();
    this._haltFertig = () => this._haltAbgelaufen();
    this._seiteVerborgen = () => this._haltAbbrechen();
  }

  // Einmal je Schattenbaum.
  _haltAnmelden(r) {
    // Aufschliessen und Oeffnen haben keinen click-Weg: ein Knopf mit data-halten hat kein data-aktion, und ein Klick, ein
    // Doppeltipp oder Enter tun nichts. Ausgeloest wird nur durch Halten (Zeiger oder Leertaste).
    r.addEventListener("pointerdown", (e) => this._zeigerAn(e));
    r.addEventListener("pointermove", (e) => this._zeigerBewegt(e));
    r.addEventListener("pointerup", (e) => this._zeigerAus(e));
    r.addEventListener("pointercancel", (e) => this._zeigerAus(e));
    r.addEventListener("lostpointercapture", (e) => this._zeigerAus(e));
    r.addEventListener("pointerleave", (e) => { if (this._halt && !this._halt.gefangen && e.target === this._halt.knopf) this._haltAbbrechen(); }, true);
    r.addEventListener("contextmenu", (e) => { if (e.target.closest && e.target.closest("[data-halten]")) e.preventDefault(); });
    r.addEventListener("keydown", (e) => this._tasteAn(e));
    r.addEventListener("keyup", (e) => this._tasteAus(e));
    r.addEventListener("focusout", (e) => { if (this._halt && e.target === this._halt.knopf) this._haltAbbrechen(); });
  }

  _haltAbmelden() {
    if (this._halt) this._haltRaeumen(this._halt);
    this._halt = null;
    this._druck = null;
    this._druckTaste = false;
  }

  // Der Klick, den das Loslassen eines Halte-Knopfs nach sich zieht, tut nichts, auch wenn an der Stelle inzwischen ein anderer
  // Knopf steht: nach dem Aufschliessen steht dort Verriegeln, nach dem Ausschalten am Feld Einschalten; das Loslassen loeste
  // es sonst gleich wieder aus.
  _klickGeschluckt() {
    if (performance.now() < (this._klickBis || 0)) {
      this._klickBis = 0;
      return true;
    }
    return false;
  }

  // Steht unter dem Finger nicht mehr der Knopf, der gedrueckt wurde (ein neuer Zustand hat ihn ersetzt oder weggenommen),
  // bricht das Halten ab: ausgeloest wird nur, was die ganze Zeit zu sehen war. Nach jedem Zeichnen.
  _haltPruefen() {
    const h = this._halt;
    if (h && !(h.knopf.isConnected && h.knopf.dataset.halten === h.befehl && h.knopf.dataset.wert === h.schloss)) this._haltAbbrechen();
  }

  // Die echte Zeit eines Eingabe-Ereignisses; NaN, wenn der Browser keine brauchbare liefert (dann zaehlt nur der Puls).
  _zeitVon(e) {
    const t = Number(e && e.timeStamp), jetzt = performance.now();
    return Number.isFinite(t) && t >= 0 && t <= jetzt + 5 && t > jetzt - 60000 ? t : NaN;
  }

  _zeigerAn(e) {
    // Ein zweiter Finger, wo auch immer, waehrend der erste haelt: Abbruch.
    if (this._halt) {
      this._haltAbbrechen();
      return;
    }
    // Ein neuer erster Finger: jedes fruehere Druecken ist vorbei.
    if (e.isPrimary) this._druck = null;
    const knopf = e.target && e.target.closest ? e.target.closest("button[data-halten]") : null;
    if (!knopf || !e.isPrimary || (e.pointerType === "mouse" && e.button !== 0)) return;
    this._druck = e.pointerId;
    if (this._gesperrt("alles")) return;
    this._haltStarten({ art: "zeiger", knopf, id: e.pointerId, x: e.clientX, y: e.clientY, gefangen: false }, e);
    try {
      knopf.setPointerCapture(e.pointerId);
      if (this._halt) this._halt.gefangen = knopf.hasPointerCapture(e.pointerId);
    } catch (_) {
      // Ohne Fang bricht pointerleave ab.
    }
  }

  _zeigerBewegt(e) {
    const h = this._halt;
    if (h && h.art === "zeiger" && h.id === e.pointerId && Math.hypot(e.clientX - h.x, e.clientY - h.y) > HALTEN_WISCH_PX) this._haltAbbrechen();
  }

  _zeigerAus(e) {
    // Das Loslassen eines Halte-Knopfs: der Klick, der ihm folgt, geht ins Leere (_klick).
    if (e.pointerId === this._druck && e.type !== "lostpointercapture") {
      this._druck = null;
      this._klickBis = performance.now() + HALTEN_KLICK_MS;
    }
    const h = this._halt;
    if (!h || h.art !== "zeiger" || h.id !== e.pointerId) return;
    if (e.type === "pointerup" && this._langGenug(h, e)) {
      this._haltEnde(h);
      return;
    }
    this._haltAbbrechen();
    if (e.type === "pointerup") this._zuKurz(h);
  }

  // Zu kurz gehalten: der Hinweis, wie es geht. Eine Karte mit eigenen Worten sagt ihn selbst (FOXcar seit 0.8.9).
  _zuKurz(h) {
    this._hinweisSetzen(`${HALTEN_WORTE[h.befehl] || h.befehl}: gedrückt halten, bis der Knopf voll ist.`);
  }

  // Das Loslassen mit seiner echten Zeit: mindestens halten_ms nach dem Aufsetzen?
  _langGenug(h, e) {
    const t = this._zeitVon(e);
    return Number.isFinite(t) && t - h.start >= POPUP_ZEITEN.halten_ms;
  }

  _tasteAn(e) {
    const knopf = e.target && e.target.closest ? e.target.closest("button[data-halten]") : null;
    const leer = e.key === " " || e.code === "Space";
    if (leer && !e.repeat) this._druckTaste = Boolean(knopf);
    if (!knopf) return;
    if (e.key === "Enter") {
      e.preventDefault();
      return;
    }
    if (!leer) return;
    e.preventDefault();
    if (e.repeat || this._halt || this._gesperrt("alles")) return;
    this._haltStarten({ art: "taste", knopf }, e);
  }

  // Die Leertaste loest einen Knopf beim Loslassen aus: nach einem Halte-Knopf nie, auch nicht den, der jetzt den Fokus hat.
  _tasteAus(e) {
    if (e.key !== " " && e.code !== "Space") return;
    const knopf = e.target && e.target.closest ? e.target.closest("button[data-halten]") : null;
    if (knopf || this._druckTaste) e.preventDefault();
    this._druckTaste = false;
    const h = this._halt;
    if (!h || h.art !== "taste") return;
    if (this._langGenug(h, e)) this._haltEnde(h);
    else this._haltAbbrechen();
  }

  // Aufsetzen: die Uhr des Haltens beginnt bei der echten Zeit des Drucks.
  _haltStarten(h, e) {
    const t = this._zeitVon(e);
    Object.assign(h, { befehl: h.knopf.dataset.halten, schloss: h.knopf.dataset.wert, start: Number.isFinite(t) ? t : performance.now(), ruhigSeit: -Infinity, voll: false });
    h.puls = h.start;
    this._halt = h;
    h.timer = setTimeout(this._haltFertig, HALTEN_PULS_MS);
    document.addEventListener("visibilitychange", this._seiteVerborgen);
    window.addEventListener("pagehide", this._seiteVerborgen);
    this._zeichnen();
  }

  _haltRaeumen(h) {
    clearTimeout(h.timer);
    h.timer = null;
    document.removeEventListener("visibilitychange", this._seiteVerborgen);
    window.removeEventListener("pagehide", this._seiteVerborgen);
  }

  _haltAbbrechen() {
    const h = this._halt;
    if (!h) return;
    this._halt = null;
    this._haltRaeumen(h);
    this._zeichnen();
  }

  // Der Puls: loest nach halten_ms aus, waehrend der Finger noch liegt, aber erst, wenn seit dem Ende des letzten Staus (eine
  // Luecke ueber HALTEN_STAU_MS: die Seite war beschaeftigt, ein Loslassen kann noch unterwegs sein) ruhe_ms vergangen sind.
  _haltAbgelaufen() {
    const h = this._halt;
    if (!h) return;
    h.timer = null;
    const jetzt = performance.now();
    if (jetzt - h.puls > HALTEN_STAU_MS) h.ruhigSeit = jetzt;
    h.puls = jetzt;
    const voll = jetzt - h.start >= POPUP_ZEITEN.halten_ms;
    if (voll && jetzt - h.ruhigSeit >= POPUP_ZEITEN.ruhe_ms) {
      this._haltEnde(h);
      return;
    }
    if (voll && !h.voll) {
      h.voll = true;
      this._zeichnen();
    }
    h.timer = setTimeout(this._haltFertig, HALTEN_PULS_MS);
  }
};

// --- FELDER, DIE SCHALTEN (seit 0.8.6 im Haus, seit 0.8.7 in FOXcar) -----------------------------------------------------------
// Ein Feld im Bild einer Karte, das selbst schaltet: Halten ueber mitHalten, ein Hinweis kurz an der Stelle des Worts und der Weg
// hinaus mit Verbindungspruefung. Was ein Tipp und ein Halten tun, sagt jede Karte selbst (_hausOeffnen bzw. _autoOeffnen und
// _haltEnde).
const mitFeldern = (Basis) => class extends mitHalten(Basis) {
  // Beim ersten Zeichnen entsteht der Schattenbaum; dort hoert das Halten am Feld mit.
  _zeichnen() {
    const neu = !this.shadowRoot;
    super._zeichnen();
    if (neu && this.shadowRoot) this._haltAnmelden(this.shadowRoot);
    this._haltPruefen();
  }

  disconnectedCallback() {
    this._haltAbmelden();
    clearTimeout(this._feldUhr);
    super.disconnectedCallback();
  }

  // Der Klick nach dem Loslassen des Felds geht ins Leere: nach dem Ausschalten steht dort Einschalten.
  _klick(e) {
    if (this._klickGeschluckt()) return;
    super._klick(e);
  }

  // Am Feld gibt es keine Sperrzeit: es ist kein Fenster, das gerade aufging.
  _gesperrt() {
    return false;
  }

  // Der Weg hinaus vom Feld, mit genau dem Dienst, den die Karte nennt. Ohne Verbindung geht nichts hinaus (wie im Popup);
  // solange ein Befehl laeuft, kein zweiter.
  async _feldRufen(domain, dienst, daten) {
    const hass = this._hass;
    if (!hass || typeof hass.callService !== "function" || this._sendet) return;
    const getrennt = hass.connected === false;
    if (getrennt) {
      this._hinweisSetzen("keine Verbindung zu Home Assistant – nicht gesendet", daten.entity_id);
      return;
    }
    this._sendet = daten.entity_id;
    this._zeichnen();
    try {
      await hass.callService(domain, dienst, daten);
    } catch (f) {
      this._hinweisSetzen(`abgelehnt: ${String((f && (f.message || f.error || f)) || "")}`, daten.entity_id);
    } finally {
      this._sendet = null;
      this._zeichnen();
    }
  }

  // Ein Hinweis am Feld steht kurz an der Stelle des Worts: "halten" nach einem kurzen Druck (nur, wo das Feld gerade ein
  // Halte-Knopf ist), "getrennt" ohne Verbindung, "abgelehnt", wenn HA den Befehl abweist. wo (seit 0.8.9) nennt die Entitaet des
  // Felds, wenn eine Karte mehr als ein Halte-Feld hat (FOXcar: Start und Beenden); ohne wo gilt der Hinweis an jedem.
  _hinweisSetzen(t, wo = null) {
    this._feldHinweis = t ? { text: String(t), bis: Date.now() + POPUP_ZEITEN.feldhinweis_ms, wo } : null;
    clearTimeout(this._feldUhr);
    if (t) this._feldUhr = setTimeout(() => this._zeichnen(), POPUP_ZEITEN.feldhinweis_ms + 20);
    this._zeichnen();
  }

  _feldWort(haltenGilt, wo = null) {
    const h = this._feldHinweis;
    if (!h || Date.now() > h.bis || (h.wo && wo && h.wo !== wo)) return "";
    if (h.text.includes("gedrückt halten")) return haltenGilt ? "halten" : "";
    return h.text.startsWith("keine Verbindung") ? "getrennt" : h.text.startsWith("abgelehnt") ? "abgelehnt" : "";
  }

  // Der ganze Text des Hinweises, solange er gilt (FOXcar zeigt ihn seit 0.8.9 ueber der Reihe).
  _feldText() {
    const h = this._feldHinweis;
    return h && Date.now() <= h.bis ? h.text : "";
  }
};

// Die Verlaeufe von FOXsun: Seite und Bild fragen dieselben Reihen (eine Anfrage je Zeitraum); seit 0.18.11 auch die Stundenmittel
// der Wallbox, damit Verbrauch und Tagesbilanz ohne das Auto zaehlen (ohneWallbox). Am 08.11. stimmten sie in den drei Ladestunden
// bis auf 0,03 kWh mit dem Zaehler der Wallbox ueberein (9,77 zu 9,76, 10,79 zu 10,79, 1,44 zu 1,47 kWh).
const SONNE_MITTEL = ["haus_w", "sonne_w", "wallbox_w"], SONNE_ZAEHLER = ["netz_bezug_kwh", "netz_einspeisung_kwh"];

class FoxhomeSunCard extends FoxhomeKarte {
  get teil() { return "sun"; }
  get titel() { return "FOXsun"; }
  get logo() { return "FOXsun.webp"; }
  get standardZeitraum() { return "tag"; }

  _inhalt(w, katalog, uhr) {
    const t = this._stuecke(w, katalog, uhr);
    return `${t.held}<div class="raster drei">${t.fluss}${t.verbrauch}${t.energie}${t.morgen}${t.speicher}
      ${t.verlauf}${t.netz}${t.plan}</div>`;
  }

  // An der Wand aus zwei iPads (seit 0.14.0): links was jetzt ist (Prognose, Energiefluss, Speicher, Netz), rechts die
  // Zeitraeume (Verbrauch, Energie, Morgen, Verlauf). Seit 0.18.29 (13.11.)
  // rechts neben Morgen die kurze Kachel PV-Plan (_planKurz, in der Luecke des Rasters, die Seite
  // bleibt so gross); ihr Knopf zeigt den ganzen Plan ueber beide iPads (Ansicht "plan", _planWand). Ohne Sensor wie bisher.
  _teile(w, katalog, uhr) {
    if (this._wandAnsicht === "plan") {
      const plan = this._planWand(uhr);
      if (plan) return plan;
    }
    const t = this._stuecke(w, katalog, uhr);
    return { links: `${t.held}<div class="raster drei">${t.fluss}${t.speicher}${t.netz}</div>`,
      rechts: `<div class="raster drei">${t.verbrauch}${t.energie}${t.morgen}${this._planKurz(uhr)}${t.verlauf}</div>` };
  }

  _stuecke(w, katalog, uhr) {
    const v = this._verlaeufe(katalog, uhr, SONNE_MITTEL, SONNE_ZAEHLER, this._zeitraum, this._versatz);
    const held = this._prognoseHeld(w, katalog, uhr);
    const flussKachel = `<div class="kachel hoch flusskachel">${this._kopf("blitz", "Energiefluss", "Live")}${fluss(w, stringsWerte(this._hass, this._config && this._config.strings), this._flussArt)}</div>`;
    const netz = `<div class="kachel breit">${this._kopf("welle", "Netz", "je Phase und Zählerstand")}
        <div class="minis">${this._mini("L1", leistung(w.netz_l1_w))}${this._mini("L2", leistung(w.netz_l2_w))}${this._mini("L3", leistung(w.netz_l3_w))}</div>
        <div class="fuss">Zählerstand Bezug ${schutz(kwh(w.netz_bezug_kwh, 1))} · Einspeisung ${schutz(kwh(w.netz_einspeisung_kwh, 1))}</div></div>`;
    return { held, fluss: flussKachel, verbrauch: this._verbrauchKachel(v, uhr, katalog), energie: this._energieKachel(v), morgen: this._morgenKachel(w, katalog, uhr),
      speicher: this._speicherKachel(w), verlauf: this._verlaufKachel(v), netz, plan: this._planKachel(uhr) };
  }

  // Die PV-Rechnung (seit 0.18.22, 12. und 13.11.: Vergleichszahlen, die nicht mit der Meldung verschwinden,
  // eine realistische Simulation zum Verbrauch mit einem virtuellen Speicher): der neueste Monat aus PV_PLAN, vorn die realistische Rechnung, der beste Fall
  // zum Vergleich. Oben die Ersparnis, Netz und Sonnenanteile beider Rechnungen, wohin die Sonne gegangen waere und der virtuelle Speicher
  // je Tag; hinter "Details zeigen" Auto, Speicher, Abfahrten und die frueheren Monate. Gerechnet, kein Messwert: so steht es in
  // Untertitel und Fuss. Auf der Seite; an der Wand seit 0.18.29 kurz (_planKurz) und als Ansicht ueber beide iPads (_planWand). Seit
  // 0.18.30 unter dem Speicher, ob sich ein groesserer lohnt (groesse, an der Wand groesseWand). Ohne Sensor keine Kachel.
  // Seit 0.18.40 zwischen Speicher und Groesse der Ausblick auf die naechsten Tage (_planAusblick).
  _planKachel(uhr) {
    const p = this._planStuecke(uhr, Boolean(this._planOffen));
    return p ? `<div class="kachel breit plan">${this._kopf("sonne", "PV-Plan", schutz(p.unter))}${p.gross}<div class="planfelder">${p.felder}</div>${p.wege}${p.speicher}${p.ausblick}${p.groesse}${p.details}${p.knopf}<div class="fuss">${schutz(p.fuss)}</div></div>` : "";
  }

  // Der Sensor der PV-Rechnung und seine Monate (der neueste zuerst), nur die mit gueltiger Monatsangabe.
  _planMonate() {
    const st = this._hass && this._hass.states[(this._config && this._config.pv_plan) || teilId(this._hass, PV_PLAN)];
    const monate = st && st.attributes && Array.isArray(st.attributes.monate) ? st.attributes.monate.filter((m) => m && /^\d{4}-\d{2}$/.test(String(m.monat))) : [];
    return { st, monate };
  }

  // Die Teile der Kachel PV-Plan (seit 0.18.29 einzeln, damit die Wand sie auf zwei iPads verteilen kann); offen heisst mit den Details.
  _planStuecke(uhr, offen) {
    const { st, monate } = this._planMonate();
    if (!monate.length) return null;
    const zone = this._zone, m = monate[0];
    const ob = (x) => (x && typeof x === "object" ? x : null);
    const r = ob(m.realistisch), b = ob(m.bestfall), haupt = r || m;
    const z = (x) => (typeof x === "number" && Number.isFinite(x) ? x : null);
    const kw = (x) => (z(x) === null ? STRICH : x === 0 ? "0 kWh" : kwh(x, Math.abs(x) < 10 ? 1 : 0));
    // Seit 0.18.30 der Netzbezug der jetzigen Anlage aus netz_vergleich, wogegen die Rechnung des Wallbox-Chats ihre Ersparnis rechnet
    // (ersparnis_eur = (netz_vergleich - netz_plan) x Preis des Monats, seit 29.11. auch als preis_eur; vor dem Fahrtenbuch mit dem Auto der Vorlage-Woche, das sonst im Netz fehlt);
    // ohne ihn netz_heute wie bis 0.18.29.
    const netzJetzt = (x) => (z(x.netz_vergleich) !== null ? x.netz_vergleich : x.netz_heute);
    const name = (x) => { const [j, mo] = String(x.monat).split("-").map(Number); return `${MONATE_LANG[mo - 1]} ${j}`; };
    const bis = Date.parse(m.bis), stand = Date.parse(m.gerechnet || st.attributes.stand), mo = Number(String(m.monat).slice(5, 7));
    const unter = m.teilmonat && Number.isFinite(bis) ? `gerechnet · ${MONATE_LANG[mo - 1]} bis ${tagText(zone, bis, uhr.datum)} ${zeitText(zone, bis, false)}` : `gerechnet · ${name(m)}`;
    const gross = `<div class="fkopf"><div class="grosswert">${schutz(euro(z(haupt.ersparnis_eur)))}<small>weniger Netzstrom</small><small class="ab">${schutz(r
      ? `realistisch${b && z(b.ersparnis_eur) !== null ? ` · bester Fall ${euro(b.ersparnis_eur)}` : ""}` : "bester Fall")}</small></div></div>`;
    // Vergleich: realistisch und bester Fall nebeneinander (ohne realistisch nur der beste Fall aus den alten Feldern)
    const spalten = r ? [r, b || m] : [m];
    const reihe = (wort, f) => `<span class="k">${schutz(wort)}</span>${spalten.map((x) => `<b>${schutz(f(x))}</b>`).join("")}`;
    const kopf = `<span></span>${(r ? ["realistisch", "bester Fall"] : ["bester Fall"]).map((x) => `<span class="k">${x}</span>`).join("")}`;
    const ende = (x) => (z(x.auto_ende_kwh) === null ? STRICH : x.auto_ende_kwh < 0 ? kw(-x.auto_ende_kwh) : `+${kw(x.auto_ende_kwh)}`);
    // Seit 0.18.25 Anlagenstrom in kWh statt Sonne in % (13.11.; der Name sagt, dass der Speicher mitzaehlt):
    // was direkt von der Anlage oder ueber
    // den Speicher kam (der nur Strom der Anlage laedt), aus den Fluessen; im alten Format ohne Fluesse der Anteil mal dem Bedarf.
    const anlage = (x, wer, mon = m) => {
      const f = ob(x.fluesse);
      if (f && (z(f[`pv_${wer}`]) !== null || z(f[`sp_${wer}`]) !== null)) return (z(f[`pv_${wer}`]) || 0) + (z(f[`sp_${wer}`]) || 0);
      return z(x[`${wer}_sonne`]) === null || z(mon[wer]) === null ? null : (x[`${wer}_sonne`] * mon[wer]) / 100;
    };
    const flus = (k) => (x) => kw(ob(x.fluesse) ? x.fluesse[k] : null);
    // Seit 0.18.26 die Vergleiche als Felder statt als Tabelle (13.11.),
    // dazu der Verbrauch wie im Energie-Dashboard (Haus ohne Auto und die gemessene Wallbox) und beim Netz "jetzige Anlage" statt
    // "gemessen": gross die Rechnung vorn (realistisch), darunter der beste Fall. Die
    // Tabelle realistisch neben bestem Fall steht nur noch in den Details.
    const best = r ? b || m : null;
    const feld = (klein, gross, ...zeilen) => `<div class="kosten1"><small>${schutz(klein)}</small><b>${schutz(gross)}</b>${zeilen.filter(Boolean).map((t) => `<span>${schutz(t)}</span>`).join("")}</div>`;
    const bf = (f) => (best ? `bester Fall ${f(best)}` : "");
    const autoWb = z(m.wallbox) !== null ? m.wallbox : z(m.auto);
    const ganz = (x) => (z(x) === null ? STRICH : komma(x, 0));
    const felder = [feld("Netz mit Plan", kw(haupt.netz_plan), `jetzige Anlage ${kw(netzJetzt(m))}`, bf((x) => kw(x.netz_plan))),
      feld("Haus aus Anlagenstrom", kw(anlage(haupt, "haus")), `von ${kw(m.haus)}`, bf((x) => kw(anlage(x, "haus")))),
      feld("Auto aus Anlagenstrom", kw(anlage(haupt, "auto")), `von ${kw(m.auto)} Bedarf`, bf((x) => kw(anlage(x, "auto")))),
      feld("Verbrauch", kw(z(m.haus) !== null && autoWb !== null ? m.haus + autoWb : null), `Haus ${ganz(m.haus)} + Auto ${ganz(autoWb)}`, z(m.wallbox) !== null ? "Auto gemessen" : "Auto gerechnet")].join("");
    const reihen = [];
    if (offen) reihen.push(reihe("Haus direkt von der Anlage", flus("pv_haus")), reihe("Haus über den Speicher", flus("sp_haus")), reihe("Auto direkt von der Anlage", flus("pv_auto")),
      reihe("Auto über den Speicher", flus("sp_auto")), reihe("Netz ins Auto", flus("netz_auto")), reihe("Auto am Ende unter 80 %", ende), reihe("eingespeist", (x) => kw(ob(x.fluesse) ? x.fluesse.einspeisung : null)),
      reihe("Speicherzyklen", (x) => (z(x.zyklen) === null ? STRICH : komma(x.zyklen, 1))),
      reihe("Abfahrten ohne Netzstrom", (x) => (z(x.abfahrten_ohne_netz) === null ? STRICH : `${x.abfahrten_ohne_netz} von ${z(x.abfahrten) === null ? STRICH : x.abfahrten}`)));
    const tabelle = offen ? `<div class="plantabelle${r ? "" : " eins"}">${kopf}${reihen.join("")}</div>` : "";
    // Wohin die Sonne gegangen waere (realistisch)
    const fl = ob(haupt.fluesse);
    let wege = "";
    if (fl) {
      const teile = [["pv_haus", "Haus", "var(--gelb)"], ["pv_speicher", "Speicher", "var(--gruen)"], ["pv_auto", "Auto", "#22d3ee"], ["einspeisung", "eingespeist", "var(--leise)"],
        ["abgeregelt", "abgeregelt", "var(--rot)"]].map(([k, wort, farbe]) => ({ wort, farbe, w: z(fl[k]) || 0 }));
      const summe = teile.reduce((a, t) => a + t.w, 0);
      if (summe > 0) wege = `<div class="planteil"><div class="plantitel">Wohin die Sonne gegangen wäre<span>${schutz(kw(summe))}</span></div>
        <div class="planbalken">${teile.filter((t) => t.w > 0).map((t) => `<i style="flex: ${t.w.toFixed(2)} 1 0; background: ${t.farbe}"></i>`).join("")}</div>
        <div class="planlegende">${teile.map((t) => `<span><i style="background: ${t.farbe}"></i>${schutz(t.wort)} <b>${schutz(kw(t.w))}</b></span>`).join("")}</div></div>`;
    }
    // Der virtuelle Speicher je Tag: Balken vom tiefsten zum hoechsten Stand, Strich der Stand um Mitternacht (realistisch)
    const sp = this._hass.states[(this._config && this._config.pv_speicher) || teilId(this._hass, PV_SPEICHER)];
    const spa = sp && sp.attributes;
    const tage = spa && spa.monat === m.monat && Array.isArray(spa.tage) ? spa.tage.filter((t) => t && Array.isArray(r ? t.real : t.best)) : [];
    const kap = z(spa && spa.kapazitaet_kwh) || z(m.speicher_kwh) || 16;
    let speicher = "";
    // Seit 0.18.24 als Kurve (13.11.: als Kurve verstaendlicher):
    // der Fuellstand am Ende jeder Stunde (stunden_real, im alten Format stunden_best) in festen 60-min-
    // Schritten ab "ab" (UTC, so stimmt es ueber die Zeitumstellung), Mitternacht in Ortszeit als feine Linie, jeder dritte Tag beschriftet;
    // darunter, an wie vielen Tagen er voll war und leer lief (aus den Tageswerten, die je Viertelstunde gerechnet sind). Ohne Stundenwerte
    // die Tagesbalken wie bis 0.18.23.
    const stunden = spa && spa.monat === m.monat && Array.isArray(r ? spa.stunden_real : spa.stunden_best) ? (r ? spa.stunden_real : spa.stunden_best) : null;
    const ab = spa ? Date.parse(spa.ab) : NaN, H = 3600000;
    // Seit 0.18.30 (14.11.: groessere Speicher zum Vergleich; Rechnung des Wallbox-Chats seit 14.11. 17:20): zum Vergleich der groessere
    // Speicher aus stunden_gross (heute 24 kWh, realistisch, dieselben Stunden), blau ueber der Kurve; die Achse reicht dann bis zu seiner
    // Groesse, gestrichelt beide Grenzen.
    const gr = spa && ob(spa.stunden_gross) && Array.isArray(spa.stunden_gross.real) && z(spa.stunden_gross.kwh) > kap && stunden && spa.stunden_gross.real.length === stunden.length
      ? spa.stunden_gross : null;
    const gm = Array.isArray(m.groessen) ? m.groessen.filter((g) => g && z(g.kwh) !== null).sort((p, q) => p.kwh - q.kwh) : [];
    if (stunden && stunden.length > 1 && Number.isFinite(ab) && (z(spa.schritt_min) === null || spa.schritt_min === 60)) {
      const oben = gr ? gr.kwh : kap;
      const n = stunden.length, yk = (v, g = kap) => (50 - (Math.max(0, Math.min(g, z(v) || 0)) / oben) * 50).toFixed(2);
      const pkt = stunden.map((v, i) => `${(i + 0.5).toFixed(1)},${yk(v)}`);
      const pktG = gr ? gr.real.map((v, i) => `${(i + 0.5).toFixed(1)},${yk(v, gr.kwh)}`) : [];
      const yKap = (50 - (kap / oben) * 50).toFixed(2);
      const eg = gr ? gm.find((g) => g.kwh === gr.kwh) : null;
      const grenzen = [];
      for (let t = mitternacht(zone, new Date(ab), -1).getTime(); t < ab + n * H; t = mitternacht(zone, new Date(t), -1).getTime()) grenzen.push((t - ab) / H);
      const anfang = [0, ...grenzen], ende = [...grenzen, n];
      const marken = anfang.map((a, k) => (k % 3 ? "" : `<span style="left: ${(((a + ende[k]) / 2 / n) * 100).toFixed(2)}%">${zwei(zeitteile(zone, new Date(ab + a * H)).day)}.</span>`)).join("");
      const voll = tage.filter((t) => (r ? t.real : t.best)[1] >= kap - 0.1).length, leer = tage.filter((t) => (r ? t.real : t.best)[0] <= 0.1).length;
      const tagWort = (k) => (k === 1 ? "Tag" : "Tagen");
      const erkl = gr
        ? `So voll wären sie gewesen: grün ${komma(kap, 0)} kWh, blau ${komma(gr.kwh, 0)} kWh, gestrichelt jeweils voll${tage.length ? ` · ${komma(kap, 0)} kWh voll an ${voll} von ${tage.length} Tagen, leer an ${leer}` : ""}${eg && z(eg.tage_voll) !== null ? ` · ${komma(gr.kwh, 0)} kWh voll an ${eg.tage_voll}${z(eg.tage_leer) !== null ? `, leer an ${eg.tage_leer}` : ""}` : ""}`
        : `So voll wäre er gewesen, oben gestrichelt: voll${tage.length ? ` · voll an ${voll} von ${tage.length} Tagen · leer gelaufen an ${leer} ${tagWort(leer)}` : ""}`;
      const linie = (y, farbe) => `<line x1="0" y1="${y}" x2="${n}" y2="${y}" stroke="${farbe}" stroke-width="1" stroke-dasharray="3 3" vector-effect="non-scaling-stroke"/>`;
      speicher = `<div class="planteil"><div class="plantitel">Virtueller Speicher<span>${schutz(gr ? `${komma(kap, 0)} kWh netto · Vergleich ${komma(gr.kwh, 0)} kWh` : `${komma(kap, 0)} kWh netto`)}</span></div>
        <div class="planspeicher kurve${gr ? " gross" : ""}"><svg viewBox="0 0 ${n} 50" preserveAspectRatio="none" aria-hidden="true">${gr ? `${linie("0.6", "#22d3ee")}${linie(yKap, "var(--leise)")}` : linie("0.6", "var(--leise)")}${grenzen.map((g) => `<line x1="${g}" y1="0" x2="${g}" y2="50" stroke="var(--rand)" stroke-width="1" vector-effect="non-scaling-stroke"/>`).join("")}<path d="M0.5,50 L${pkt.join(" L")} L${(n - 0.5).toFixed(1)},50 Z" fill="var(--gruen)" opacity=".28"/><path d="M${pkt.join(" L")}" fill="none" stroke="var(--gruen)" stroke-width="1.6" vector-effect="non-scaling-stroke"/>${gr ? `<path d="M${pktG.join(" L")}" fill="none" stroke="#22d3ee" stroke-width="1.4" vector-effect="non-scaling-stroke"/>` : ""}</svg>
        ${gr ? `<div class="planskala"><span style="top: 0%">${schutz(`${komma(gr.kwh, 0)} kWh`)}</span><span style="top: ${(yKap * 2).toFixed(1)}%">${schutz(`${komma(kap, 0)} kWh`)}</span></div>` : ""}<div class="planmarken">${marken}</div></div>
        <div class="planerkl">${schutz(erkl)}</div></div>`;
    } else if (tage.length) {
      const n = tage.length, y = (v) => (50 - (Math.max(0, Math.min(kap, z(v) || 0)) / kap) * 50).toFixed(2);
      const saeule = (t, i) => { const [lo, hi, en] = r ? t.real : t.best, x = i * 10 + 1.5;
        return `<rect x="${x}" y="${y(hi)}" width="7" height="${Math.max(0.8, y(lo) - y(hi)).toFixed(2)}" rx="1" fill="var(--gruen)" opacity=".55"/><rect x="${x}" y="${(y(en) - 0.7).toFixed(2)}" width="7" height="1.4" fill="var(--text)"/>`; };
      const tag = (t) => { const [, mm, dd] = String(t.tag).split("-"); return `${dd}.${mm}.`; };
      speicher = `<div class="planteil"><div class="plantitel">Virtueller Speicher<span>${schutz(`${komma(kap, 0)} kWh netto`)}</span></div>
        <div class="planspeicher"><svg viewBox="0 0 ${n * 10} 50" preserveAspectRatio="none" aria-hidden="true"><line x1="0" y1="0.4" x2="${n * 10}" y2="0.4" stroke="var(--leise)" stroke-width=".6" stroke-dasharray="2 2"/>${tage.map(saeule).join("")}</svg>
        <div class="planachse"><span>${schutz(tag(tage[0]))}</span><span>${schutz(tag(tage[n - 1]))}</span></div><div class="planerkl">Balken: tiefster bis höchster Stand am Tag · Strich: Stand um Mitternacht</div></div></div>`;
    }
    // Seit 0.18.30 die Groessen aus der Rechnung des Wallbox-Chats (groessen je Monat, realistisch, darunter bestfall): oben drei Felder des
    // Monats (die geplante Groesse mit ihrem Netzbezug, die groesseren mit dem, was sie mehr sparen, gegen_16_eur), darunter je Monat, was die
    // groesseren mehr gespart haetten, und die Summe ueber alle gerechneten Monate. Nichts hochgerechnet: die Summe nennt ihren Zeitraum.
    let groesse = "", groesseWand = "";
    if (gm.length > 1) {
      const basis = gm.find((g) => g.kwh === kap) || gm[0], mehr = gm.filter((g) => g !== basis);
      const best = (g) => ob(g && g.bestfall);
      const plus = (x) => (z(x) === null ? STRICH : `${x > 0 ? "+" : ""}${euro(x)}`);
      const tz = (g) => { if (z(g.tage_voll) === null) return ""; const alle = z(m.tage_gesamt), k = alle !== null ? alle : g.tage_voll;
        return `voll an ${g.tage_voll}${alle !== null ? ` von ${alle}` : ""} ${k === 1 ? "Tag" : "Tagen"}`; };
      const felderG = gm.map((g) => (g === basis
        ? feld(`${komma(g.kwh, 0)} kWh · geplant`, euro(z(g.ersparnis_eur)), `gespart · Netz ${kw(g.netz_plan)}`, tz(g))
        : feld(`${komma(g.kwh, 0)} kWh`, plus(g.gegen_16_eur), `mehr gespart · Netz ${kw(g.netz_plan)}`, [best(g) ? `bester Fall ${plus(best(g).gegen_16_eur)}` : "", tz(g)].filter(Boolean).join(" · ")))).join("");
      const tm = (iso) => { const d = Date.parse(iso); if (!Number.isFinite(d)) return ""; const x = zeitteile(zone, new Date(d)); return `${zwei(x.day)}.${zwei(x.month)}.`; };
      const monatWort = (x) => { const [, mo2] = String(x.monat).split("-").map(Number); const v = Date.parse(x.von);
        const ab2 = Number.isFinite(v) && zeitteile(zone, new Date(v)).day > 1 ? ` ab ${tm(x.von)}` : "";
        const bis2 = x.teilmonat && x.bis ? ` bis ${tm(new Date(Date.parse(x.bis) - 1).toISOString())}` : "";
        return `${MONATE_LANG[mo2 - 1]}${ab2}${bis2}`; };
      const gs = (x) => (Array.isArray(x && x.groessen) ? x.groessen : []);
      const mitG = monate.filter((x) => gs(x).some((g) => g && mehr.some((k) => k.kwh === g.kwh)));
      const wert = (x, k, mitBest) => { const e = gs(x).find((g) => g && g.kwh === k.kwh); return e ? (mitBest ? best(e) && best(e).gegen_16_eur : e.gegen_16_eur) : null; };
      const summe = (k, mitBest) => mitG.reduce((a, x) => a + (z(wert(x, k, mitBest)) || 0), 0);
      const ohneEuro = (x) => plus(x).replace(/\s*€$/, "");
      const zelle = (x, k) => `<b>${schutz(plus(z(wert(x, k, false))))}${z(wert(x, k, true)) !== null ? `<small>${schutz(`(${ohneEuro(wert(x, k, true))})`)}</small>` : ""}</b>`;
      const kopfG = `<span></span>${mehr.map((k) => `<span class="k">${schutz(`${komma(k.kwh, 0)} kWh`)}</span>`).join("")}`;
      const reihenG = mitG.map((x) => `<span class="k">${schutz(monatWort(x))}</span>${mehr.map((k) => zelle(x, k)).join("")}`).join("");
      const von0 = mitG.length ? mitG[mitG.length - 1].von : null, bis0 = mitG.length && mitG[0].bis ? new Date(Date.parse(mitG[0].bis) - 1).toISOString() : null;
      const sumZeile = mitG.length > 1 ? `<span class="k summe">${schutz(`zusammen${von0 && bis0 ? ` ${tm(von0)}–${tm(bis0)}` : ""}`)}</span>${mehr.map((k) => `<b class="summe">${schutz(plus(summe(k, false)))}<small>${schutz(`(${ohneEuro(summe(k, true))})`)}</small></b>`).join("")}` : "";
      const vorlage = monate.find((x) => x.auto_quelle === "vorlage_woche" && x.auto_vorlage);
      const woche = vorlage ? String(vorlage.auto_vorlage).split("/").map((d) => tm(`${d}T12:00:00Z`)) : null;
      const ersatz = mitG.reduce((a, x) => a + (z(x.prognose_ersatz_tage) || 0), 0);
      const hinweis = [vorlage && woche ? `Monate vor dem Fahrtenbuch mit den Fahrten der Woche ${woche[0].slice(3) === woche[1].slice(3) ? woche[0].slice(0, 3) : woche[0]}–${woche[1]}` : "",
        ersatz > 0 ? `an ${ersatz} ${ersatz === 1 ? "Tag" : "Tagen"} ohne gespeicherte Vorabend-Prognose (dort zählt die gerechnete Erzeugung)` : "",
        mitG.length > 1 ? "im Sommer regelte die heutige Anlage bei vollem Akku ab, die Erzeugung liegt dort eher zu tief" : ""].filter(Boolean).join(" · ");
      const tabelleG = mitG.length ? `<div class="plantitel klein">Mehr gespart als mit ${schutz(`${komma(basis.kwh, 0)} kWh`)}<span>realistisch, in Klammern bester Fall</span></div>
        <div class="plangroessen">${kopfG}${reihenG}${sumZeile}</div>` : "";
      const hinweisG = hinweis ? `<div class="planerkl">${schutz(hinweis)}</div>` : "";
      groesse = `<div class="planteil plangross"><div class="plantitel">Lohnt sich ein größerer Speicher?<span>${schutz(monatWort(m))}</span></div>
        <div class="planfelder drei">${felderG}</div>${tabelleG}${hinweisG}</div>`;
      // An der Wand ohne die drei Felder (ihre Werte stehen in der ersten Zeile der Tabelle), damit der ganze Plan nicht zu klein wird.
      groesseWand = tabelleG ? `<div class="planteil plangross"><div class="plantitel">Lohnt sich ein größerer Speicher?<span>${schutz(monatWort(m))}</span></div>${tabelleG}${hinweisG}</div>` : groesse;
    }
    const zeile = (titel, links, wert, rechts = "") => `<div class="fahrt"><div><b>${schutz(titel)}</b><small>${schutz(links)}</small></div><span><b>${schutz(wert)}</b>${rechts ? `<small>${schutz(rechts)}</small>` : ""}</span></div>`;
    const leidet = [r, b].filter(Boolean).map((x) => z(x.haus_netz_wegen_auto)).filter((x) => x !== null);
    // Seit dem Nachtrag des Wallbox-Chats (13.11. 08:02, Open-Meteo vom Betreiber freigegeben) der Anteil jeder geplanten Flaeche an der
    // Erzeugung, groesster zuerst; der Name ohne die Belegung in Klammern ("Hauswand Ost (11x500)" heisst "Hauswand Ost").
    const anteile = ob(m.flaechen_anteil) ? Object.entries(m.flaechen_anteil).filter(([, v]) => z(v) !== null && v > 0).sort((x, y) => y[1] - x[1]) : [];
    const FARBEN = ["var(--gelb)", "var(--orange)", "#22d3ee", "var(--gruen)", "#a78bfa", "#f472b6"];
    const flaechen = anteile.length ? `<div class="planteil"><div class="plantitel">Erzeugung je Fläche<span>${schutz(m.erzeugung_quelle === "einstrahlung" ? "aus der Einstrahlung" : "geplant")}</span></div>
        <div class="planbalken">${anteile.map(([, v], i) => `<i style="flex: ${v.toFixed(2)} 1 0; background: ${FARBEN[i % FARBEN.length]}"></i>`).join("")}</div>
        <div class="planlegende">${anteile.map(([n, v], i) => `<span><i style="background: ${FARBEN[i % FARBEN.length]}"></i>${schutz(String(n).replace(/\s*\(.*\)\s*$/, ""))} <b>${schutz(prozent(v))}</b></span>`).join("")}</div></div>` : "";
    const zeilen = offen ? `<div class="ftage">${[
      leidet.length ? zeile("Haus wegen Auto", "aus dem Netz geholt", leidet.every((x) => x === 0) ? "0 kWh" : kw(Math.max(...leidet)), leidet.every((x) => x === 0) ? "das Haus litt nicht" : "") : "",
      zeile("Auto an der Wallbox", `gemessen geladen ${kw(m.wallbox)}`, kw(m.auto), "gerechnet"),
      zeile("Sonnenstunden", `${z(m.sonnenstunden_zuhause) === null ? STRICH : komma(m.sonnenstunden_zuhause, 0)} davon mit dem Auto zu Hause`, z(m.sonnenstunden) === null ? STRICH : String(m.sonnenstunden)),
      zeile("Fahrten", z(m.km) === null ? STRICH : `${komma(m.km, 0)} km`, z(m.fahrten) === null ? STRICH : String(m.fahrten)),
      ...monate.slice(1).map((x) => { const xr = ob(x.realistisch) || x; const v = Date.parse(x.von), ab3 = Number.isFinite(v) && zeitteile(zone, new Date(v)).day > 1;
        const tag = ab3 ? zeitteile(zone, new Date(v)) : null;
        return zeile(`${name(x)}${tag ? ` ab ${zwei(tag.day)}.${zwei(tag.month)}.` : ""}`, `Netz ${kw(xr.netz_plan)} statt ${kw(netzJetzt(x))} · Auto ${kw(anlage(xr, "auto", x))} Anlagenstrom`, euro(z(xr.ersparnis_eur)), x.teilmonat ? "Teilmonat" : ""); }),
    ].join("")}</div>` : "";
    const details = offen ? `${tabelle}${flaechen}${zeilen}` : "";
    const knopf = `<button type="button" class="fmehr${offen ? " auf" : ""}" data-anzeige="plan" data-wert="${offen ? "zu" : "auf"}" aria-expanded="${offen}">${ic("zurueck")}<span><b>${offen ? "weniger zeigen" : "Details zeigen"}</b><small>${schutz(offen ? "nur das Wichtigste" : `Auto, Speicher, Abfahrten${monate.length > 1 ? ", frühere Monate" : ""}`)}</small></span></button>`;
    const ohne = z(m.tage_ohne_plan) > 0 ? ` · ${m.tage_ohne_plan} ${m.tage_ohne_plan === 1 ? "Tag" : "Tage"} ohne Planwert` : "";
    const schritt = z(m.schritt_min) ? ` · je ${m.schritt_min === 15 ? "Viertelstunde" : `${m.schritt_min} min`}` : "";
    // Seit 0.18.65 der Preis aus der Rechnung (preis_eur je Monat, Wallbox-Chat 29.11.), fehlt er, der von jetzt; sind es mehrere, ihre Spanne.
    const preiseM = [m, ...monate.slice(1)].map((x) => z(x.preis_eur)).filter((x) => x !== null && x > 0).map((x) => x * 100);
    const ps = preisSpanne(preiseM.length ? preiseM : [preisJetzt(this._hass, this._config)]);
    const ersparnis = ps === null ? "Ersparnis zum Arbeitspreis" : ps.includes("–") ? `Ersparnis mit dem Preis des Monats (${ps} je kWh)` : `Ersparnis bei ${ps} je kWh`;
    const fuss = `Gerechnet für die geplante Anlage, kein Messwert · Anlagenstrom: direkt oder über den Speicher${schritt}${Number.isFinite(stand) ? ` · Stand ${messzeitText(zone, stand, uhr.datum)}` : ""}${ohne}`
      + (offen ? " · Realistisch: Die Steuerung kennt nur die Prognose vom Vorabend und den üblichen Verbrauch. Bester Fall: Sie kennt Verbrauch und Fahrten im Voraus."
        + " Fehlt dem Auto am Monatsende Strom bis 80 %, zählt er als Netzstrom. " + ersparnis + ", ohne Einspeisevergütung. "
        + (m.erzeugung_quelle === "einstrahlung" ? "Erzeugung: der Verlauf aus der Einstrahlung je Fläche (Open-Meteo), die Tagesmenge an der heutigen Anlage festgemacht."
          : `Erzeugung: die heutige Anlage, hochgerechnet mit dem Solar-Plan${m.erzeugung_quelle === "hochgerechnet" ? " (Open-Meteo war nicht erreichbar)" : ""}.`) : "");
    const aus = this._planAusblick(uhr, kap);
    return { unter, gross, felder, wege, speicher, ausblick: aus ? aus.html : "", ausblickWand: aus ? aus.wand : "", aus, groesse, groesseWand, tabelle,
      flaechen, zeilen, details, knopf, fuss, m, r, b, haupt, kw, netzJetzt };
  }

  // Der Ausblick auf die naechsten Tage (seit 0.18.40; 21.11.: der PV-Plan rechnet die vier Prognosetage mit):
  // aus PV_AUSBLICK (Rechnung des
  // Wallbox-Chats, stuendlich um :25) der virtuelle Speicher je Stunde gestrichelt, eine Schaetzung und nicht gerechnet wie der Monat;
  // darunter je Tag die Erzeugung der Plan-Anlage, der Netzbezug mit Plan und das Auto am Abend, dann die Summe gegen die jetzige Anlage.
  // netz_heute steht bewusst nicht je Tag: am Plan-Tag wird das Auto nicht nachgeladen, netz_heute enthaelt aber die Wallbox der Fahrten;
  // in der Summe gleicht auto_offen das aus (zaehlt wie am Monatsende als Netz). An der Wand (ganzer Plan) ohne Kurve und Erklaerung: mit
  // beiden wurde der Plan auf beiden iPads 17 % kleiner, so 10 % (Entwurf 21.11.). Beginnt der Ausblick vor heute, steht nur "veraltet"
  // mit dem Stand (nachts bis zur Rechnung um :25 gewollt); ist er vorbei oder fehlt er, nichts.
  _planAusblick(uhr, kap) {
    const st = this._hass && this._hass.states[(this._config && this._config.pv_ausblick) || teilId(this._hass, PV_AUSBLICK)];
    const a = st && st.attributes;
    const z = (x) => (typeof x === "number" && Number.isFinite(x) ? x : null);
    const tage = a && Array.isArray(a.tage) ? a.tage.filter((t) => t && /^\d{4}-\d{2}-\d{2}$/.test(String(t.datum))) : [];
    const bis = a ? Date.parse(a.bis) : NaN, zone = this._zone;
    if (!tage.length || !Number.isFinite(bis) || bis <= uhr.datum.getTime()) return null;
    const heute = ortsdatum(zone, uhr.datum), stand = Date.parse(a.gerechnet);
    const standText = Number.isFinite(stand) ? `Stand ${messzeitText(zone, stand, uhr.datum)}` : "";
    if (tage[0].datum < heute) {
      const alt = `<div class="planteil planausblick alt"><div class="plantitel">Ausblick · Schätzung<span>${schutz(["veraltet", standText].filter(Boolean).join(" · "))}</span></div></div>`;
      return { html: alt, wand: alt, tage: 0, ersparnis: null };
    }
    const s = a.summe && typeof a.summe === "object" ? a.summe : {};
    const kw = (x) => (z(x) === null ? STRICH : x === 0 ? "0 kWh" : kwh(x, Math.abs(x) < 10 ? 1 : 0));
    const gr = z(a.speicher_kwh) || kap || 16;
    const kurzDatum = (d) => { const [, mo, tg] = String(d).split("-"); return `${tg}.${mo}.`; };
    const spanne = (x, y) => (String(x).slice(0, 7) === String(y).slice(0, 7) ? `${kurzDatum(x).slice(0, 3)}–${kurzDatum(y)}` : `${kurzDatum(x)}–${kurzDatum(y)}`);
    const tagWort = (d) => { const [j, mo, tg] = d.split("-").map(Number); return d === heute ? "heute" : `${WOCHENTAG[new Date(Date.UTC(j, mo - 1, tg)).getUTCDay()]} ${zwei(tg)}.${zwei(mo)}.`; };
    // Die Kurve wie die des Monats: der Stand am Ende jeder Stunde in festen 60-min-Schritten ab "ab" (UTC), Mitternacht in Ortszeit als feine
    // Linie (ein Tag der Zeitumstellung hat 23 oder 25 Stunden), oben gestrichelt voll mit der Groesse.
    const stunden = Array.isArray(a.stunden_real) ? a.stunden_real : null, ab = Date.parse(a.ab), H = 3600000;
    let kurve = "";
    if (stunden && stunden.length > 1 && Number.isFinite(ab) && (z(a.schritt_min) === null || a.schritt_min === 60)) {
      const n = stunden.length, y = (v) => (50 - (Math.max(0, Math.min(gr, z(v) || 0)) / gr) * 50).toFixed(2);
      const pkt = stunden.map((v, i) => `${(i + 0.5).toFixed(1)},${y(v)}`);
      const grenzen = [];
      for (let t = mitternacht(zone, new Date(ab), -1).getTime(); t < ab + n * H; t = mitternacht(zone, new Date(t), -1).getTime()) grenzen.push((t - ab) / H);
      kurve = `<div class="planspeicher ausblickkurve"><svg viewBox="0 0 ${n} 50" preserveAspectRatio="none" aria-hidden="true"><line x1="0" y1="0.6" x2="${n}" y2="0.6" stroke="var(--leise)" stroke-width="1" stroke-dasharray="3 3" vector-effect="non-scaling-stroke"/>${grenzen.map((g) => `<line x1="${g}" y1="0" x2="${g}" y2="50" stroke="var(--rand)" stroke-width="1" vector-effect="non-scaling-stroke"/>`).join("")}<path d="M0.5,50 L${pkt.join(" L")} L${(n - 0.5).toFixed(1)},50 Z" fill="var(--gruen)" opacity=".16"/><path d="M${pkt.join(" L")}" fill="none" stroke="var(--gruen)" stroke-width="1.6" stroke-dasharray="5 3" vector-effect="non-scaling-stroke"/></svg><span class="askala">${schutz(`${komma(gr, 0)} kWh`)}</span></div>`;
    }
    const felder = tage.map((t) => {
      const auto = z(t.auto_prozent), fahrten = z(t.fahrten);
      return `<div class="atag"><small>${schutz(tagWort(t.datum))}</small><b>${schutz(kw(t.pv))}</b><span>${schutz(`Netz ${kw(t.netz)}`)}</span><span>${schutz(`Auto ${auto === null ? STRICH : prozent(auto)}${fahrten ? ` · ${fahrten} ${fahrten === 1 ? "Fahrt" : "Fahrten"}` : ""}`)}</span></div>`;
    }).join("");
    const zeitraum = spanne(tage[0].datum, tage[tage.length - 1].datum);
    const summe = `<div class="asumme">Zusammen <b>${schutz(kw(s.pv))}</b> von der Anlage · Netz mit Plan <b>${schutz(kw(s.netz_plan))}</b> statt etwa ${schutz(kw(s.netz_heute))}${z(s.auto_offen) > 0 ? `, darin ${schutz(kw(s.auto_offen))}, die dem Auto am Ende fehlen` : ""} · etwa <b>${schutz(euro(z(s.ersparnis_eur)))}</b> weniger${z(s.ersparnis_eur_best) !== null ? ` (bester Fall ${schutz(euro(s.ersparnis_eur_best))})` : ""}</div>`;
    const lf = z(a.lernfaktor), vorlage = String(a.auto_vorlage || "").split("/");
    const voll = z(s.tage_voll), leer = z(s.tage_leer), startAuto = a.start && typeof a.start === "object" ? z(a.start.auto_prozent) : null;
    const anzahl = (k, wort) => (k === 0 ? `nie ${wort}` : `an ${k} ${k === 1 ? "Tag" : "Tagen"} ${wort}`);
    // Seit S5 (06.12.2026) ohne "FOXcores": seit Baustein 6 rechnet FOXhome die Prognose selbst (pv_quellen.py liest sie dann von FOXhome).
    const erkl = [`Schätzung: ${a.pv_quelle === "prognose_mit_lernfaktor" && lf !== null ? `Prognose × ${komma(lf, 2)}` : "Prognose"}, Haus wie die 14 Tage davor${vorlage.length === 2 && vorlage[1] ? `, Fahrten wie ${spanne(vorlage[0], vorlage[1])}` : ""}`,
      voll !== null && leer !== null ? `Speicher ${anzahl(voll, "voll")}, ${anzahl(leer, "leer")}` : "",
      z(s.auto_prozent) !== null && startAuto !== null ? `Auto am Ende ${prozent(s.auto_prozent)} statt ${prozent(startAuto)}` : ""].filter(Boolean).join(" · ");
    const titel = `<div class="plantitel">Ausblick · Schätzung<span>${schutz([zeitraum, standText].filter(Boolean).join(" · "))}</span></div>`;
    const atage = `<div class="atage" style="--atage: ${tage.length}">${felder}</div>`;
    return { html: `<div class="planteil planausblick">${titel}${kurve}${atage}${summe}<div class="planerkl">${schutz(erkl)}</div></div>`,
      wand: `<div class="planteil planausblick">${titel}${atage}${summe}</div>`, tage: tage.length, ersparnis: z(s.ersparnis_eur) };
  }

  // Kurz an der Wand (seit 0.18.29): die Ersparnis der Rechnung vorn, daneben der beste Fall, Netz mit Plan gegen die jetzige Anlage und
  // der Knopf zum ganzen Plan. Im alten Format ohne realistische Rechnung der beste Fall. Seit 0.18.40 darueber eine Zeile zum Ausblick.
  _planKurz(uhr) {
    const p = this._planStuecke(uhr, false);
    if (!p) return "";
    const { m, r, b, haupt, kw, netzJetzt } = p;
    const zahl = (x) => typeof x === "number" && Number.isFinite(x);
    const mo = Number(String(m.monat).slice(5, 7));
    const vergleich = r ? `realistisch${b && zahl(b.ersparnis_eur) ? ` · bester Fall <b>${schutz(euro(b.ersparnis_eur))}</b>` : ""}` : "bester Fall";
    return `<div class="kachel plankurz">${this._kopf("sonne", "PV-Plan", schutz(`${MONATE_LANG[mo - 1]} · gerechnet`))}
      <div class="grosswert">${schutz(euro(zahl(haupt.ersparnis_eur) ? haupt.ersparnis_eur : null))}<small>weniger Netzstrom</small></div>
      <div class="pkzeile">${vergleich}<br>Netz mit Plan <b>${schutz(kw(haupt.netz_plan))}</b> statt ${schutz(kw(netzJetzt(m)))}</div>
      ${p.aus && p.aus.tage > 0 && p.aus.ersparnis !== null ? `<div class="pkaus">Ausblick ${p.aus.tage} Tage · etwa <b>${schutz(euro(p.aus.ersparnis))}</b> weniger</div>` : ""}
      <button type="button" class="pkknopf" data-anzeige="planwand" data-wert="auf">Ganzen Plan zeigen</button></div>`;
  }

  // Der ganze Plan ueber beide iPads (seit 0.18.29, Ansicht "plan"): links die Ersparnis, die Felder (zwei je Reihe), wohin die Sonne
  // gegangen waere, die Flaechen und die Zeilen, darunter "zurueck zu FOXsun"; rechts der virtuelle Speicher, die Tabelle und der Fuss mit
  // den Annahmen. Alles offen, ohne "Details zeigen". Ohne Sensor null, dann zeigt die Wand FOXsun. Seit 0.18.40 rechts unter dem Speicher
  // der Ausblick ohne Kurve (ausblickWand).
  _planWand(uhr) {
    const p = this._planStuecke(uhr, true);
    if (!p) return null;
    const zurueck = '<button type="button" class="pzurueck" data-anzeige="planwand" data-wert="zu">‹ zurück zu FOXsun</button>';
    return { links: `<div class="raster"><div class="kachel breit plan planwand">${this._kopf("sonne", "PV-Plan", schutz(p.unter))}${p.gross}<div class="planfelder">${p.felder}</div>${p.wege}${p.flaechen}${p.zeilen}</div>${zurueck}</div>`,
      rechts: `<div class="raster"><div class="kachel breit plan planwand">${this._kopf("sonne", "PV-Plan", "Speicher und Details")}${p.speicher}${p.ausblickWand}${p.groesseWand}${p.tabelle}<div class="fuss">${schutz(p.fuss)}</div></div></div>` };
  }

  _klick(ereignis) {
    const knopf = ereignis.target && ereignis.target.closest ? ereignis.target.closest('button[data-anzeige="plan"]') : null;
    if (knopf) {
      this._planOffen = knopf.dataset.wert === "auf";
      this._planen();
      return;
    }
    // Seit 0.18.29 an der Wand: der ganze Plan ueber beide iPads und zurueck, ueber den Helfer der Wand (die Uebersichtskarte schreibt ihn).
    const wand = ereignis.target && ereignis.target.closest ? ereignis.target.closest('button[data-anzeige="planwand"]') : null;
    if (wand) {
      if (!wandHaelfte(this._config)) return;
      const a = wand.dataset.wert === "auf" ? "plan" : "";
      this._wandAnsicht = a;
      this.dispatchEvent(new CustomEvent("foxhome-wandansicht", { detail: { a }, bubbles: true, composed: true }));
      this._planen();
      return;
    }
    super._klick(ereignis);
  }

  // Kernfakten fuer die Uebersicht: was die Sonne heute bringt, und auf demselben Bild die vier Werte von jetzt mit Symbol wie
  // bei FOXcar, der Speicher mit Ladestand und dem, was er gerade tut (26.10.).
  // Fluss, Verlaeufe und Speicherinhalt stehen auf der Seite. Seit 0.8.14 die Tagesbilanz (_bilanz), seit 0.8.16 als drei
  // gleich grosse Zahlen (_zahlen).
  _kern(w, katalog, uhr) {
    const nr = netzRuhig(w.netz_w);
    const netzWort = nr > 0 ? "Bezug" : nr < 0 ? "Einspeisung" : typeof w.netz_w === "number" && Number.isFinite(w.netz_w) ? "ausgeglichen" : "Netz";
    const speicher = w.speicher_w > 0 ? `gibt ${leistung(w.speicher_w)}` : w.speicher_w < 0 ? `lädt ${leistung(-w.speicher_w)}` : w.speicher_w === 0 ? "ruht" : "Speicher";
    const felder = [
      { feld: "sonne", klasse: w.sonne_w > 0 ? "an" : "", symbol: "sonne", wert: leistung(w.sonne_w), wort: "Sonne" },
      { feld: "haus", klasse: "", symbol: "haus", wert: leistung(ohneWallbox(w.haus_w, w.wallbox_w)), wort: "Haus" },
      { feld: "netz", klasse: nr > 0 ? "rot" : nr < 0 ? "an" : "", symbol: "netz", wert: leistung(betrag(w.netz_w)), wort: netzWort },
      { feld: "speicher", klasse: w.speicher_w < 0 ? "an" : "", symbol: "akku", wert: prozent(w.speicher_soc), wort: speicher },
    ].map((x) => `<div class="${x.klasse}" data-feld="${x.feld}">${ic(x.symbol)}<b>${schutz(x.wert)}</b><span>${schutz(x.wort)}</span></div>`).join("");
    // Seit 0.18.60 mit fluss_gross (26.11., fuer ein Raumtablet): der Fluss der Seite
    // mit seinen Werten statt der vier Felder (er zeigt dieselben) und ohne den kleinen Fluss im Bild.
    if (this._config && this._config.fluss_gross) {
      return this._prognoseHeld(w, katalog, uhr, false, `<div class="heldgross">${fluss(w, stringsWerte(this._hass, this._config.strings), this._flussArt)}</div>`, true);
    }
    return this._prognoseHeld(w, katalog, uhr, false, `<div class="statusreihe">${felder}</div>`);
  }

  _prognoseBild(p, werte, jetzt, hoehe, fehlt) {
    const stunden = Array.from({ length: 16 }, (_, i) => i + 6);
    const stapel = p.flaechen.length ? p.flaechen.map((fl) => ({ farbe: fl.farbe, werte: stunden.map((h) => fl.werte[h]) })) : null;
    const bild = saeulen({
      werte: stunden.map((h) => werte[h]), stapel, hinten: stapel ? null : stunden.map((h) => p.stunden[h]),
      marken: stunden.map((h) => (h % 3 === 0 ? zwei(h) : "")), titel: stunden.map((h) => `${zwei(h)} Uhr`), jetzt, hoehe, fehlt,
    });
    const legende = stapel
      ? this._legende([...p.flaechen.map((fl) => [fl.farbe, fl.name]), ...(werte.some((x) => x !== null) ? [["var(--akzent)", "erzeugt"]] : [])])
      : this._legende([["color-mix(in srgb, var(--hell) 30%, transparent)", "Prognose", true], ["var(--akzent)", "erzeugt"]]);
    return bild + legende;
  }

  _prognoseHeld(w, katalog, uhr, mitBild = true, unten = "", ohneKlein = false) {
    const heute = this._verlaeufe(katalog, uhr, SONNE_MITTEL, SONNE_ZAEHLER, "tag");
    const sonne = this._reihe(heute, "sonne_w");
    const p = prognose(this._hass, katalog, "prognose_heute_kwh");
    const fehlt = w.prognose_heute_kwh === null;
    const erzeugt = `erzeugt ${schutz(kwh(sonne.summe, 2))}`, morgen = `morgen ${schutz(kwh(w.prognose_morgen_kwh, 1))}`;
    const datum = this._istSpalte ? "" : `<div class="datum"><b>Heute</b>${schutz(uhr.kurz)}</div>`;
    // In der Uebersicht seit 0.8.14 die Tagesbilanz (_bilanz); "morgen" rueckt dafuer in den Untertitel. Seit 0.8.16 stehen
    // Prognose, Netz und Sonne/Speicher als drei gleich grosse Zahlen nebeneinander, darunter ihr Name, unter der Prognose
    // "erzeugt", darunter der Balken mit "verbraucht" (31.10.: Netzbezug und Sonne so gross wie die Zahl der Prognose).
    // Ohne volle
    // Stunde oder ohne lesbare Statistik bleibt die Prognose allein, mit "verbraucht –" oder der Meldung.
    const b = mitBild ? null : this._bilanz(heute);
    if (b && b.werte && !heute.fehler) return this._held(`${this._kopf("sonne", "Solar-Prognose", `heute geplant · ${morgen}`)}
      ${this._zahlen([[fehlt ? null : w.prognose_heute_kwh, `erzeugt <span>${schutz(kwh(sonne.summe, 2))}</span>`],
        [b.werte.netz, '<i class="netz"></i>Netz'], [b.werte.eigen, '<i class="eigen"></i>Sonne/<wbr>Speicher']])}
      ${b.leiste}`, datum, unten, this._istSpalte && !ohneKlein
        ? `<div class="heldfluss" aria-hidden="true" style="--em:${zahlenEm(zahlenTexte([fehlt ? null : w.prognose_heute_kwh, b.werte.netz, b.werte.eigen])).toFixed(2)}">${fluss(w, [], this._flussArt)}</div>` : "");
    const bild = mitBild ? this._prognoseBild(p, sonne.werte, uhr.stunde - 6, 78, heute.fehler)
      : heute.fehler ? `<div class="leer klein">${schutz(heute.fehler)}</div>` : "";
    return this._held(`${this._kopf("sonne", "Solar-Prognose", b ? `heute geplant · ${morgen}` : "heute geplant")}
      <div class="gross${fehlt ? " fehlt" : ""}">${fehlt ? STRICH : komma(w.prognose_heute_kwh, 2)}<small>kWh</small></div>
      <div class="unter">${b ? `${erzeugt}${b.zeile}` : `${erzeugt} · ${morgen}`}</div>
      ${bild}`, datum, unten, this._istSpalte && !ohneKlein
        ? `<div class="heldfluss" aria-hidden="true" style="--em:${zahlenEm(zahlenTexte([fehlt ? null : w.prognose_heute_kwh])).toFixed(2)}">${fluss(w, [], this._flussArt)}</div>` : "");
  }

  // Drei gleich grosse Zahlen nebeneinander (seit 0.8.16), je mit ihrem Namen darunter. Die Schrift ist hoechstens so gross wie
  // bisher die Prognose (2,7rem) und richtet sich nach der Breite der Karte und der Zahlen in em (Ziffer 0,6, Komma 0,3, dazu
  // "kWh" 1,0; gemessen 31.10.: 3,04 em fuer "5,72 kWh", 3,61 fuer "12,34 kWh"), damit sie auch mit "12,34" nebeneinander passen.
  _zahlen(eintraege) {
    const texte = zahlenTexte(eintraege.map(([wert]) => wert));
    const em = zahlenEm(texte);
    return `<div class="zahlen" style="--em:${em.toFixed(2)}">${eintraege.map(([, name], i) =>
      `<div class="zahl"><div class="gross${texte[i] === STRICH ? " fehlt" : ""}">${texte[i]}<small>kWh</small></div><span>${name}</span></div>`).join("")}</div>`;
  }

  // Die Tagesbilanz, nur in der Uebersicht (seit 0.8.14, 30.10.: Verbrauch, Netzbezug und was Sonne und Speicher deckten):
  // werte
  // sind Verbrauch, Netz und Sonne und Speicher (tagesbilanz), leiste die Zeile unter den drei Zahlen (seit 0.8.16), der Balken gruen
  // der Anteil aus Sonne und Speicher, rot der aus dem Netz, daneben "verbraucht". Gezaehlt sind die vollen Stunden wie bei
  // "erzeugt"; bis 0.18.10 zaehlte das Auto mit, seit 0.18.11 zaehlt sie ohne die Wallbox (tagesbilanz). Ohne Netzzaehler im Katalog
  // fehlt sie; ohne eine volle Stunde mit beiden Werten steht unter der Prognose "verbraucht –" (zeile).
  _bilanz(heute) {
    if (!heute.reihen.haus_w || !heute.reihen.netz_bezug_kwh) return { zeile: "", leiste: "" };
    const b = tagesbilanz(heute.reihen.haus_w.werte, heute.reihen.netz_bezug_kwh.werte, heute.reihen.wallbox_w ? heute.reihen.wallbox_w.werte : null);
    if (!b) return { zeile: ` · verbraucht ${STRICH}`, leiste: "" };
    const gruen = b.anteil === null ? 0 : b.anteil * 100, rot = b.anteil === null ? 0 : 100 - gruen;
    return { werte: b,
      leiste: `<div class="bilanz"><div class="balken"><div class="eigen" style="width:${gruen.toFixed(1)}%"></div><div class="netz" style="width:${rot.toFixed(1)}%"></div></div>`
        + `<span>verbraucht ${schutz(kwh(b.verbraucht, 2))}</span></div>` };
  }

  // Seit 0.18.11 das Haus ohne das Auto, je Fach (ohneWallboxReihe).
  _zeitWort(v) {
    return v.versatz ? v.f.name : v.f.wort;
  }

  // Seit 0.18.35 blaettern im Zeitraum (wie der Rueckblick von FOXcar), der Kalender und zurueck zu jetzt; Verbrauch, Energie und Verlaeufe
  // zeigen denselben Zeitraum. Zurueck bis zum Anfang der Statistik (FOXSUN_AB).
  _blaettern(v, uhr) {
    const n = v.versatz || 0, f = v.f;
    const ab = this._verlaufAb;
    const geht = zeitraumFaecher(this._zone, uhr.datum, v.zeitraum, n + 1).ende.getTime() > ab;
    const jetzt = n ? null : zeitraumFaecher(this._zone, uhr.datum, v.zeitraum, 0);
    const name = n ? f.name : jetzt.name, spanne = n ? f.spanne : jetzt.spanne;
    return `<div class="blaettern"><button type="button" data-anzeige="versatz" data-wert="${n + 1}" aria-label="früher"${geht ? "" : " disabled"}>${ic("zurueck")}</button>
      <div class="zeitname"><b>${schutz(name)}</b>${spanne ? `<small>${schutz(spanne)}</small>` : ""}</div>
      <button type="button" data-anzeige="versatz" data-wert="${Math.max(0, n - 1)}" aria-label="später"${n > 0 ? "" : " disabled"}>${ic("vor")}</button>
      <button type="button" class="kalknopf" data-anzeige="kalender" data-wert="verbrauch" aria-label="Kalender">${ic("kalender")}</button>
      ${n > 0 ? `<button type="button" class="jetztknopf" data-anzeige="versatz" data-wert="0" aria-label="${schutz(JETZT_WORT[v.zeitraum])}">${v.zeitraum === "tag" ? "heute" : "jetzt"}</button>` : ""}</div>`;
  }

  // Seit 0.18.11 das Haus ohne das Auto. Seit 0.18.35 geteilt in aus der Anlage (Sonne und Speicher, gruen) und aus dem Netz (rot)
  // (15.11.: wieder getrennt nach Anlagenstrom und Netz),
  // je Stunde wie die Tagesbilanz (verbrauchTeilung) und dann je Fach; fuer Woche, Monat und Jahr fragt die Karte
  // dafuer den Netzbezug zusaetzlich je Stunde. Ohne Stunden des Hauses wie bis 0.18.34 je Fach ohne Teilung.
  _verbrauchKachel(v, uhr, katalog) {
    const wb = v.reihen.wallbox_w ? v.reihen.wallbox_w.werte : null;
    let netzStunden = v.stunden.netz_bezug_kwh || [];
    if (v.zeitraum !== "tag") {
      const st = this._statistik(`change:hour:teilung:${v.zeitraum}:${v.versatz}`, katalog || [], ["netz_bezug_kwh"], "change", v.f.anfang, "hour", v.versatz > 0 ? v.f.ende : null);
      const voll = st.paare.length ? reihe(st.daten, st.paare[0][1], "change").filter((z) => z.wert !== null).map((z) => ({ start: z.start, kwh: z.wert })) : [];
      netzStunden = [...voll, ...netzStunden];
    }
    const t = verbrauchTeilung(v.f, v.stunden.haus_w, netzStunden, v.stunden.wallbox_w);
    const mitStunden = (v.stunden.haus_w || []).length > 0;
    const werte = mitStunden ? t.anlage.map((a, i) => (a === null && t.netz[i] === null && t.offen[i] === null ? null : (a || 0) + (t.netz[i] || 0) + (t.offen[i] || 0)))
      : ohneWallboxReihe(this._reihe(v, "haus_w").werte, wb);
    const anlage = mitStunden ? t.anlage : werte.map(() => null), netz = mitStunden ? t.netz : werte.map(() => null), offen = mitStunden ? t.offen : werte;
    const stapel = [{ farbe: "var(--gruen)", name: "Anlage", werte: anlage }, { farbe: "var(--rot)", name: "Netz", werte: netz },
      { farbe: "color-mix(in srgb, var(--hell) 45%, transparent)", name: "ohne Teilung", werte: offen }];
    const sa = summe(anlage), sn = summe(netz);
    const anteile = sa === null && sn === null ? "" : `<span><i style="background:var(--gruen)"></i>aus der Anlage ${schutz(kwh(sa, 2))}</span><span><i style="background:var(--rot)"></i>aus dem Netz ${schutz(kwh(sn, 2))}</span>`;
    const bis = v.versatz ? "" : this._bis(v);
    return `<div class="kachel">${this._kopf("verlauf", "Verbrauch", `Haus · ${this._zeitWort(v)}`, this._reiter())}
      ${this._blaettern(v, uhr)}
      ${this._grosswert(summe(werte), "kWh", 2)}<div class="fuss anteile">${anteile}${bis ? `<span>${bis}</span>` : ""}</div>
      ${saeulen({ werte, stapel, stapelVorn: true, marken: v.f.marken, titel: v.f.titel, jetzt: v.f.jetzt, hoehe: 70, fehlt: v.fehler })}
      ${this._legende([["var(--gruen)", "aus der Anlage"], ["var(--rot)", "aus dem Netz"], ...(offen.some((x) => x !== null) ? [["color-mix(in srgb, var(--hell) 45%, transparent)", "ohne Teilung"]] : [])])}</div>`;
  }

  _energieKachel(v) {
    return `<div class="kachel">${this._kopf("zaehler", "Energie", `aus dem Zähler · ${this._zeitWort(v)}`)}
      <div class="minis">${this._mini("Netzbezug", kwh(this._reihe(v, "netz_bezug_kwh").summe, 2))}${this._mini("Einspeisung", kwh(this._reihe(v, "netz_einspeisung_kwh").summe, 2))}${this._mini("Sonne", kwh(this._reihe(v, "sonne_w").summe, 2), "akzent")}</div>
      ${v.spruenge ? `<div class="fuss">${this._spruenge(v.spruenge)}</div>` : ""}</div>`;
  }

  // Seit 0.18.35 die Prognose fuer jeden Tag vom ersten in FOXcores Datenbank bis in 3 Tagen (Vorgabe: morgen). Heute bis in 3 Tagen aus
  // FOXcores Sensoren; vergangene Tage als Zahl FOXcores Morgenprognose (erster Wert ab 06:00), je Stunde und Dachflaeche aus dem Verlauf
  // von "heute" ab 06:00 (dieselbe Prognose; nur so weit HA Zustaende aufhebt). Bis heute daneben, was erzeugt wurde (Statistik).
  _prognoseVerlauf(uhr) {
    const heute = ortsdatum(this._zone, uhr.datum);
    // FOXcore schreibt den Verlauf zweimal am Tag (Morgenprognose, Ertrag): hoechstens alle 10 Minuten neu gefragt. Seit 0.18.69 Domain und
    // Name aus dienste (03.12.2026, Uebernahme von Baustein 6: FOXhome bietet denselben Dienst mit FOXcores Schema und dem uebernommenen
    // Bestand), beide im Schluessel; ohne Angabe wie bisher foxcore.get_solar_forecast_history.
    const quelle = lesenderDienst(this._hass, "prognoseverlauf", LESENDE_DIENSTE.prognoseverlauf, statusIdVon(this._hass, this._config));
    const r = this._dienstLesen(`prognoseverlauf:${quelle.domain}.${quelle.dienst}`, quelle.domain, quelle.dienst,
      { start_date: ortsdatum(this._zone, new Date(this._verlaufAb)), end_date: heute }, ZEHN_MINUTEN_MS);
    const tage = r.daten && Array.isArray(r.daten.days) ? r.daten.days.filter((d) => d && typeof d.date === "string") : [];
    const erster = tage.reduce((a, d) => (a === null || d.date < a ? d.date : a), null);
    return { tage, erster, zurueck: Math.max(PROGNOSE_ZURUECK, erster ? zeitraeumeZurueck("tag", erster, heute) : 0) };
  }

  // Seit 0.18.69 (03.12.2026, Uebernahme von Baustein 6): heute und morgen weiter ueber den Katalog, die Tage danach aus prognose_tage
  // (Rueckfall PROGNOSE_TAGE); vergangene Tage fragen den Verlauf mit dem Sensor von "heute" und seinem Vorgaenger und nehmen die Zeile
  // des Sensors, sonst die des Vorgaengers (vor dem Uebernahmetag hat nur er Zustaende).
  _prognoseTagDaten(katalog, uhr, n) {
    const tage = prognoseTage(this._hass, statusIdVon(this._hass, this._config));
    if (n >= 0) {
      const name = ["prognose_heute_kwh", "prognose_morgen_kwh"][n];
      const g = name ? katalog.find((x) => x.name === name) : null;
      const st = this._hass && this._hass.states[(g && g.entity_id) || tage[n]];
      return { p: prognoseAus(st && st.attributes), kwh: st ? rohZahl(st.state) : null, fehler: null };
    }
    const g = katalog.find((x) => x.name === "prognose_heute_kwh"), id = (g && g.entity_id) || teilId(this._hass, PROGNOSE_TAGE[0]);
    const vorgaenger = g && g.vorgaenger;
    const f = zeitraumFaecher(this._zone, uhr.datum, "tag", -n), datum = ortsdatum(this._zone, new Date(f.anfang.getTime() + 12 * 3600000));
    const fox = this._prognoseVerlauf(uhr).tage.find((d) => d.date === datum) || null;
    let z = null, fehler = null;
    if (-n <= PROGNOSE_ZURUECK + 1) {
      const kennungen = vorgaenger ? [id, vorgaenger] : [id];
      const antwort = this._verlauf(`prognose:${datum}|${kennungen.join(",")}`, { type: "history/history_during_period", start_time: new Date(f.anfang.getTime() + 6 * 3600000).toISOString(),
        end_time: new Date(f.anfang.getTime() + 12 * 3600000).toISOString(), entity_ids: kennungen, minimal_response: false, no_attributes: false, significant_changes_only: false });
      const zeileVon = (k) => (antwort.daten && Array.isArray(antwort.daten[k]) ? antwort.daten[k] : []).find((e) => e && e.a && e.a.date === datum) || null;
      z = zeileVon(id) || zeileVon(vorgaenger);
      if (antwort.fehler) fehler = "Prognose nicht lesbar";
    }
    const kwhFox = fox ? rohZahl(fox.forecast_kwh) : null;
    return { p: prognoseAus(z ? z.a : null), kwh: kwhFox !== null ? kwhFox : z ? (rohZahl(z.a.energy_kwh) ?? rohZahl(z.s)) : null, morgen: kwhFox !== null, fehler };
  }

  _morgenKachel(w, katalog, uhr) {
    const n = this._prognoseTag, d = this._prognoseTagDaten(katalog, uhr, n);
    const tagF = zeitraumFaecher(this._zone, uhr.datum, "tag", Math.max(0, -n));
    const heute = ortsdatum(this._zone, uhr.datum), datum = tagPlus(heute, n);
    const [j, m, t] = datum.split("-").map(Number), wt = WOCHENTAG[new Date(Date.UTC(j, m - 1, t)).getUTCDay()];
    const kurz = `${wt} ${String(t).padStart(2, "0")}.${String(m).padStart(2, "0")}.`;
    const name = { 0: "heute", 1: "morgen", 2: "übermorgen", "-1": "gestern" }[n] || kurz;
    const erzeugt = n <= 0 ? this._reihe(this._verlaeufe(katalog, uhr, ["sonne_w"], [], "tag", -n), "sonne_w") : null;
    const werte = erzeugt ? erzeugt.werte : new Array(24).fill(null);
    // FOXcores Verlauf erst, wenn er gebraucht wird (ein vergangener Tag oder weiter zurueck als der Verlauf von HA): die Seite baut alle
    // Kacheln, auch an dem iPad, das die Prognose nicht zeigt.
    const zurueck = n <= -PROGNOSE_ZURUECK ? this._prognoseVerlauf(uhr).zurueck : PROGNOSE_ZURUECK;
    const ohneStunden = n < 0 && !d.p.flaechen.length && !d.p.stunden.some((x) => x !== null);
    const fuss = n <= 0 ? `erzeugt ${schutz(kwh(erzeugt.summe, 2))}${n < 0 ? ` · ${d.morgen ? "Morgenprognose (ab 06:00)" : "Prognose ab 06:00"}${ohneStunden && d.kwh !== null ? ", je Stunde nur 10 Tage zurück" : ""}` : ""}`
      : d.p.spitze_w === null ? "ohne Spitzenwert" : `Spitze ${schutz(leistung(d.p.spitze_w))}`;
    const nav = `<div class="blaettern"><button type="button" data-anzeige="prognosetag" data-wert="${n - 1}" aria-label="früher"${n > -zurueck ? "" : " disabled"}>${ic("zurueck")}</button>
      <div class="zeitname"><b>${schutz(name)}</b><small>${schutz(name === kurz ? (n < 0 ? "Prognose und erzeugt" : "Prognose") : kurz)}</small></div>
      <button type="button" data-anzeige="prognosetag" data-wert="${n + 1}" aria-label="später"${n < PROGNOSE_TAGE.length - 1 ? "" : " disabled"}>${ic("vor")}</button>
      <button type="button" class="kalknopf" data-anzeige="kalender" data-wert="prognose" aria-label="Kalender">${ic("kalender")}</button>
      ${n !== 1 ? '<button type="button" class="jetztknopf" data-anzeige="prognosetag" data-wert="1">morgen</button>' : ""}</div>`;
    const leer = !d.p.flaechen.length && !d.p.stunden.some((x) => x !== null) && !(n <= 0 && werte.some((x) => x !== null));
    return `<div class="kachel prognosekachel">${this._kopf("sonne", "Prognose", "je Stunde und Dachfläche")}${nav}
      ${this._grosswert(d.kwh, "kWh", 2)}<div class="fuss">${fuss}</div>
      ${this._prognoseBild(d.p, werte, n === 0 ? uhr.stunde - 6 : -1, 70, leer ? (d.fehler || (n < 0 ? "keine Prognose und kein Ertrag" : "keine Prognose")) : null)}</div>`;
  }

  _speicherKachel(w) {
    const wort = w.speicher_w > 0 ? "gibt ab" : w.speicher_w < 0 ? "lädt" : w.speicher_w === 0 ? "ruht" : "ohne Wert";
    const soc = w.speicher_soc;
    return `<div class="kachel">${this._kopf("akku", "Speicher", wort)}
      ${this._grosswert(soc, "%", 0)}
      <div class="balken"><div style="width:${soc === null ? 0 : Math.max(0, Math.min(100, soc))}%"></div></div>
      <div class="minis">${this._mini("Inhalt", kwh(w.speicher_inhalt_kwh, 2))}${this._mini("Kapazität", kwh(w.speicher_kapazitaet_kwh, 1))}${this._mini("Leistung", leistung(betrag(w.speicher_w)), "blau")}</div></div>`;
  }

  _verlaufKachel(v) {
    const sonne = this._reihe(v, "sonne_w");
    const bezug = this._reihe(v, "netz_bezug_kwh");
    const einspeisung = this._reihe(v, "netz_einspeisung_kwh");
    const bild = (werte, zweite = null) => saeulen({ werte, zweite, marken: v.f.marken, titel: v.f.titel, jetzt: v.f.jetzt, hoehe: 84, fehlt: v.fehler });
    return `<div class="kachel breit">${this._kopf("verlauf", "Verläufe", `Sonne und Netz · ${this._zeitWort(v)}`, this._reiter())}
      <div class="unterraster">
        <div class="verlauf-sonne"><h3>Sonne erzeugt</h3>${this._grosswert(sonne.summe, "kWh", 2)}${bild(sonne.werte)}</div>
        <div class="verlauf-netz"><h3>Netz</h3><div class="zweiwerte"><div><span>Bezug</span>${this._grosswert(bezug.summe, "kWh", 2)}</div>
          <div><span>Einspeisung</span>${this._grosswert(einspeisung.summe, "kWh", 2)}</div></div>
          ${bild(bezug.werte, einspeisung.werte)}${this._legende([["var(--akzent)", "Bezug"], ["var(--gruen)", "Einspeisung"]])}</div>
      </div>${v.spruenge ? `<div class="fuss">${this._spruenge(v.spruenge)}</div>` : ""}</div>`;
  }
}

// Die Wallbox (seit 0.8.7, damals ueber FOXcore; 27.10.: die Ladeleistung im Fenster in 1-A-Stufen, angezeigt in kW).
// Seit 0.8.8 startet und pausiert FOXcar das Laden
// ueber den Schalter der Box (damals FOXcores switch.foxwallbox_laden, heute FOXhomes switch.foxcar_laden), nur durch Halten; die Freigabe folgt dem Stecker und wird nur angezeigt (29.10.).
// Seit 0.8.9
// beendet es die Ladung ueber den Knopf der Box, damit sich das Kabel abziehen laesst (30.10., statt der Anzeige online).
// Seit 0.8.13 zeigt FOXcar die Freigabe nicht mehr, sie folgt nur dem Kabel (30.10.).
// FOXhome schaltet nie die ocpp-Integration direkt, sondern ueber eigene Entitaeten: dort stehen Stellbuch, Not-Aus und die Umrechnung
// in den Befehl an die Box. Bis 0.18.71 waren das FOXcores, von 0.18.72 bis 0.18.77 FOXhomes, solange FOXhome die Box stellte
// (boxBedienung), seit 0.18.78 (Stufe 2d) immer FOXhomes. Die Kennungen kann die Kartenkonfiguration ersetzen (wallbox: {...}), auch mit
// einem Ziel-SOC zum Einstellen (ziel; bis 0.18.77 FOXevvcs number.foxcore_foxevvc_ziel_soc als Vorgabe).
// Wie FOXplugs einen Auftrag fuehrt (lage.betriebsart), mit den Woertern seiner Knoepfe.
const BETRIEBSART_WORTE = { automatik: "Automatik", termin: "Termin", jetzt: "Jetzt" };
// Seit 0.18.54 das Ziel im Auto (autoziel; 25.11.: das Auto beendet das Laden selbst, die Pause am Ziel ist seither aus):
// Gibt es
// den Sensor, ist sein Wert das Ladeziel, nur zum Ansehen; FOXcar stellt den Ziel-SOC dann nicht mehr (bis 0.18.77 FOXevvcs). Ohne den
// Sensor der einstellbare Ziel-SOC aus der Konfiguration (wallbox.ziel), sonst keiner.
// Seit 0.18.56 sensor.auto_ladeziel statt des Soll-Ladezustands des Autos (Wallbox-Chat 25.11. ~17:50: das Ziel im Auto, meldet Tibber
// nichts sein letzter Wert, sonst FOXevvcs Ziel-SOC; damit rechnet HA seit 17:46 Restzeit, "erreicht um" und Ladeplan).
// Seit 0.18.84 (Stufe 5c3) ist autoziel FOXhomes Ladeziel (seit Zug A rechnet FOXhome es); bis 0.18.83 die Kennung der Vorlage davor.
export const WALLBOX_FOX = { laden: "switch.foxcar_laden", leistung: "number.foxcar_ladeleistung", notaus: "switch.foxcar_not_aus",
  beenden: "button.foxcar_ladung_beenden", autoziel: "sensor.foxcar_ladeziel" };

// Die HA-App im Infotainment des Autos (seit 0.8.11, 30.10.): Ladestand in Prozent und Reichweite (die App meldet Meter). Sie meldet nur, solange das Auto an
// ist und die App laeuft, danach bleibt der letzte Wert stehen. Die Kennungen kann die Kartenkonfiguration ersetzen (auto: {...}).
// Seit 0.18.86 (Stufe 5e) die Werte der App im Auto aus den Quellen des Teils Auto (Teileliste, auto.quellen: app, app_reichweite); die
// Konfiguration geht vor (auto: {akku, reichweite}). Bis 0.18.85 standen hier die Sensoren des Betreibers (AUTO_APP).
export const AUTO_QUELLEN_APP = { akku: "app", reichweite: "app_reichweite" };

// Das Auto in Tibber (seit 0.11.1, 02.11.; nach der Messung beim Laden nur Ersatz, _tibberReichweite): das Geraet mit
// einem Sensor range_remaining (die Reichweite, in Metern) und einem storage_state_of_charge (der Ladestand in ganzen Prozent,
// abgeschnitten), Kennungen der Integration tibber, die das Auto seit 02.11. 14:39 fuehrt. Beide kommen im selben Abruf,
// waehrend der Fahrt alle 8 bis 10 min, im Stand einer etwa 4 min nach der Ankunft, beim Laden 1 1/4 bis 25 min nach Start oder
// Pause und dazwischen selten; Stufe 3 am 02.11. (22:23 bis 22:39) zeigte Tibber bis mindestens 22:50 gar nicht. Danach bleibt
// der letzte stehen, auch wenn das Auto schlaeft (Mitschrift und Messreihe des Wallbox-Chats 02.11.). Ohne ein solches Geraet null.
export function autoTibber(hass) {
  const eintraege = Object.values((hass && hass.entities) || {});
  for (const rw of eintraege) {
    if (!rw || rw.translation_key !== "range_remaining" || !rw.device_id) continue;
    const soc = eintraege.find((e) => e && e.translation_key === "storage_state_of_charge" && e.device_id === rw.device_id);
    if (soc) return { reichweite: rw.entity_id, akku: soc.entity_id };
  }
  return null;
}

// Der geschaetzte Ladestand (seit 0.8.17, 31.10.: immer ein Wert, beim Laden geschaetzt, dazu das Ladeziel und eine geschaetzte Zeit):
// Helfer des Wallbox-Chats in HA. Die Schaetzung ist der letzte echte
// Wert der App (der Anker) plus die seither an der Box geladenen kWh mal Punkte je kWh (31.10. zweimal bei 11 kW geeicht); ohne
// Ladung ist sie der Anker. Die Zeit dieses Werts fuehrt ein eigener Helfer, denn last_changed beginnt bei jedem HA-Neustart neu.
// Restzeit und Uhrzeit beziehen sich auf FOXevvcs Ziel-SOC und sind leer, wenn nicht geladen wird oder das Ziel erreicht ist. Seit dem
// 23.11. abends rechnet die Schaetzung auf der Skala des Displays (Weg A des Wallbox-Chats, Ziel + 1):
// Anker aus der App plus Versatz, aus Tibber plus 0,5, voll 100, nach der Vorklimatisierung der gekappte Wert der Schaetzung.
// Wer ihn setzte, steht in quelle (seit 0.18.44, ANKER_QUELLEN). Die Kennungen kann die Kartenkonfiguration ersetzen (schaetzung: {...}).
// Seit 0.18.84 (Stufe 5c3 der Gliederung, 12.12.2026) FOXhomes Sensoren, ueber die Teileliste (_schaetzungIds): Anker, seine Zeit, wer ihn
// setzte, der Versatz mit seiner Zeit und die Punkte je kWh sind Attribute des Ladestands (ladestandAttribute). Bis 0.18.83 las die Karte
// sie unter den Kennungen der Helfer und Vorlagen des Wallbox-Chats (Abschnitt UEBERNAHME).
export const AUTO_SCHAETZUNG = { ladestand: "sensor.foxcar_ladestand", restzeit: "sensor.foxcar_restladezeit", fertig: "sensor.foxcar_ladeziel_erreicht" };
// Die Woerter im Helfer der Quelle: die HA-App im Auto, Tibber, Tibber meldete 100 %, das Ende der Vorklimatisierung, seit 0.18.55 der
// Eichpunkt (Wallbox-Chat 25.11. 10:12, automation.<auto>_eichpunkt_beim_selbststopp): Hoert das Auto selbst auf zu laden, setzt HA die
// Schaetzung auf das Ziel im Auto. Beendet das Auto die Ladung selbst,
// ist das eingestellte Ziel erreicht (ein Eichpunkt). Mit jedem dieser Woerter rechnet die Schaetzung auf
// der Skala des Displays, auch fuer die Punkte der App in der Kurve (appPunkteAufDisplay).
// Seit 0.18.84 dazu hand: von Hand gesetzt (FOXhomes Dienst foxhome.ladestand_setzen seit Stufe 5c2b, Prozent auf der Skala des Displays).
export const ANKER_QUELLEN = ["app", "tibber", "voll", "vorklima", "eichpunkt", "hand"];
// Tibbers Ladestand auf der Skala des Displays (seit 0.18.55): einen halben Punkt mehr (Tibber schneidet ab), hoechstens 100; steht er auf dem
// Ziel im Auto, wie er ist (Wallbox-Chat 25.11.: "Steht Tibber auf dem Ziel im Auto, gilt jetzt T statt T + 0,5"). ziel null: ohne Ziel im Auto.
export function tibberAufSkala(t, ziel = null) {
  return ziel !== null && ziel !== undefined && Math.abs(t - ziel) < 0.5 ? t : Math.min(t + 0.5, 100);
}
// Der Ladestand wie im Display des Autos (0.18.42 und 0.18.43; 23.11.: Tibber und das Display zeigten andere Werte als die HA-App):
// "Display NN %" hinter der Herkunft, aus dem Sensor des Wallbox-Chats (die Schaetzung plus
// der Versatz, abgerundet). Seit 0.18.44 rechnet die Schaetzung selbst auf der Skala des Displays (Weg A, seit 23.11. 19:59):
// "Display NN %" war gleich der grossen Zahl und
// entfiel, die Karte liest den Sensor nicht mehr. Der Versatz (Display minus App, bei kaltem Akku 3 bis 5 Punkte, vom Wallbox-Chat bei
// jedem frischen Paar aus Tibber und App neu gemessen) bleibt: Mit ihm rechnet die Karte Werte der App auf die Skala des Displays um
// (Reichweite, Punkte der Kurve), und das Fenster Ladestand zeigt die Schaetzung auch auf der Skala der App.
// Seit 0.18.84 (Stufe 5c3) meldet FOXhome den Versatz und seine Zeit am Ladestand (ladestandAttribute); bis 0.18.83 standen sie hier als
// AUTO_ANZEIGE unter den Kennungen der Helfer des Wallbox-Chats.

// Die Knoepfe im Fenster Ladeziel (seit 0.8.17), daneben geht es mit -/+ in Schritten des Reglers.
const ZIEL_SCHNELL = [60, 70, 80, 90, 100];
// Im Feld der Wand (seit 0.15.0) eine Reihe: dort ist das Feld Ladeziel schmal.
const ZIEL_SCHNELL_FELD = [70, 80, 90, 100];

// OCPP-Sensoren der Wallbox, die nicht im Katalog von FOXhome stehen (seit 0.8.12): der Stand eines Firmware-Updates. Die
// Kennungen kann die Kartenkonfiguration ersetzen (ocpp: {...}).
export const WALLBOX_OCPP = { firmware: "sensor.charger_status_firmware" };

// Was die LED-Leiste der Wallbox gerade zeigt, fuer den Balken unter dem Ladestand (seit 0.8.12, 30.10.; Elli Charger 2, Benutzerhandbuch v1.2.1,
// Kap. 3): laedt (gruenes Lauflicht von links nach rechts, an der Box vom Haus zum Auto), pause (die Mitte blinkt gruen),
// startet (weiss), update (blinkt gelb), stoerung (die Mitte blinkt orange); sonst kein Licht. FOXcores Wort geht vor; ohne eines
// nur die eindeutigen Woerter von OCPP (SuspendedEVSE heisst auch "voll" oder "wartet", belegt 28.10.).
const LEISTE_FOX = { Laedt: "laedt", Pausiert: "pause", "Fahrzeug pausiert": "pause", Startet: "startet", Stoerung: "stoerung" };
const LEISTE_OCPP = { Charging: "laedt", Faulted: "stoerung" };
// Das Licht in Worten, fuer das Fenster Wallbox (seit 0.12.0).
// Was die LEDs der Box zeigen, steht seit 0.18.86 (Stufe 5e) nur in der Konfiguration (box_licht, _boxLicht); bis 0.18.85 hier die
// Bedeutungen an der Box des Betreibers (LICHT_WORTE).
export function balkenLicht(w, firmware) {
  if (firmware === "Downloading" || firmware === "Installing") return "update";
  return FOX_WORTE[w.foxwallbox_status] ? LEISTE_FOX[w.foxwallbox_status] || "" : LEISTE_OCPP[w.wallbox_status] || "";
}

// Der Ladestand, wie die Karte ihn zeigt (seit 0.8.19, 31.10.): abgerundet
// wie im Auto (31.10. um 16:45: die App meldete 79,95 %, das Auto zeigte 79). So steht das Ladeziel erst da, wenn es erreicht ist;
// am 31.10. stand bei 89,9 % "≈90 %" mit "noch 0 min", und die Box lud noch bis 90,1 %.
export const ladestandZahl = (soc) => Math.floor(soc + 1e-9);

// Reichweite in km aus einem Entfernungssensor: Meter, Kilometer oder Meilen; eine andere Einheit wird nicht geraten.
export function reichweiteKm(z) {
  const x = z ? rohZahl(z.state) : null;
  if (x === null || x <= 0) return null;
  const e = (z.attributes || {}).unit_of_measurement;
  return e === "m" ? x / 1000 : e === "km" ? x : e === "mi" ? x * 1.609344 : null;
}

// Die Reichweite am Ladeziel (seit 0.18.10, 08.11.: neben dem Ladestand das Ziel, etwa 55% > 80% und 220 km > xxx km):
// die Reichweite, wie sie im Bild steht, mit ihren km
// je Prozent aufs Ziel hochgerechnet, km / Ladestand * Ziel. Die km je Prozent sind die, die das Auto gerade selbst schaetzt (vom
// 31.10. bis 07.11. zwischen 4,8 und 3,8, mit der Kaelte fallend). So rechnet die Karte die Reichweite schon beim Laden hoch
// (_reichweiteZurSchaetzung); ist das Ziel erreicht, steht dort dieselbe Zahl, bis das Auto einen neuen Wert meldet. Probe an neun
// Ladeabschnitten vom 31.10. bis 07.11. (Verlauf der App): in fuenf hoechstens 3 km neben dem, was das Auto danach meldete, am weitesten
// 16 km zu wenig (02.11. abends) und 15 km zu viel (ueber Nacht 05./06.11.); die Zahl des Autos selbst springt bei gleichem Ladestand um
// 10 bis 36 km. Nicht ueber den 30-Tage-Verbrauch: das Fahrtenbuch zaehlt erst seit dem 03.11., und er braeuchte die Akkugroesse. Ohne
// Reichweite oder Ladestand und mit einem Ziel ausserhalb 1 bis 100 % null.
export function reichweiteAmZiel(km, soc, ziel) {
  if (!(km > 0) || !(soc > 0) || !(ziel >= 1) || ziel > 100) return null;
  return (km * ziel) / soc;
}

// Ob ein Ladestand der Anker der Schaetzung ist (seit 0.18.12, _reichweiteZurSchaetzung): Die Helfer des Wallbox-Chats setzen den Anker
// genau auf den Wert ihrer Quelle, automation.<auto>_anker_fur_ladestand_schatzung auf den der App, automation.<auto>_tibber_ladestand_als_
// ruckfall_anker auf Tibbers plus 0,5, hoechstens 100 (gelesen am 09.11.). Darum genuegt ein Hundertstel Spiel. Ohne beide Zahlen nein.
export const passtZumAnker = (soc, anker) => soc !== null && soc !== undefined && anker !== null && anker !== undefined && Math.abs(soc - anker) < 0.01;

// --- LADUNGEN, KOSTEN UND LADESTAND-VERLAUF (seit 0.12.0) -----------------------------------------------------------------------
// Seit 03.11. zeigt die Seite FOXcar dazu die Ladungen der Woche (je Ladung wann, wie viele kWh, wie lange,
// was es kostete), den Ladestand-Verlauf (die Kurve des Ladestands ueber den Tag, beim Laden und beim Fahren) und
// die Kosten (geladene kWh mal Arbeitspreis, fuer heute, Woche und Monat).
// Gerechnet wird mit dem festen Arbeitspreis aus HA, jede kWh der Wallbox: heute laedt das Auto nur aus dem Netz. Laedt es
// spaeter ueber Speicher oder Sonne, zaehlt dieser Anteil nicht (03.11.: dieser Strom kostet nichts).
// Seit 0.18.86 (Stufe 5e) ohne Vorgabe (bis 0.18.85 AUTO_PREIS, der Helfer des Betreibers): der feste Preis aus der Konfiguration (preis).
// Seit 0.18.65 der Preis je Stunde (29.11.: mit dem jeweils gueltigen Preis, auch ueber einen Preiswechsel): der Verlauf des Arbeitspreises als
// Langzeitstatistik (Stundenmittel, seit 29.11.2026 16 Uhr), angelegt vom Wallbox-Chat; der Sensor folgt AUTO_PREIS. Ohne ihn rechnet
// alles wie bis 0.18.64 mit dem Preis von jetzt.
// Seit 0.18.86 (Stufe 5e) nur aus der Konfiguration (preis_verlauf; bis 0.18.85 PREIS_VERLAUF, der Sensor des Betreibers).

// Der Preis von jetzt in ct/kWh: der Sensor des Verlaufs (preis_verlauf), sonst der feste Preis (preis), je aus der Konfiguration; null
// ohne beide.
export function preisJetzt(hass, config) {
  const lies = (id) => {
    if (typeof id !== "string" || !id) return null;
    const st = hass && hass.states && hass.states[id], p = st ? rohZahl(st.state) : null;
    return p !== null && p > 0 ? p : null;
  };
  const p = lies(config && config.preis_verlauf);
  return p !== null ? p : lies(config && config.preis);
}

// Die Zeilen eines Preisverlaufs aus recorder/statistics_during_period (mean), aufsteigend, mit Ende: [{start, ende, wert}] in ct/kWh.
export function preisZeilen(antwort, id) {
  return ((antwort && id && antwort[id]) || []).map((z) => ({ start: ms(z.start), ende: ms(z.end), wert: rohZahl(z.mean) }))
    .filter((z) => z.start !== null && z.ende !== null && z.wert !== null && z.wert > 0).sort((a, b) => a.start - b.start);
}

// Der Preis zur Zeit t in ct/kWh (pr: {zeilen, monate, jetzt, laufend}): die Zeile, in der t liegt; nach der juengsten Zeile eines laufenden
// Zeitraums (die laufende Stunde) der Preis von jetzt; sonst der Monat, in dem t liegt; vor dem ersten Monat der erste bekannte Preis (davor
// gab es keine Aufzeichnung); sonst der von jetzt. null ohne jeden Preis.
export function preisAn(pr, t) {
  if (!pr || !Number.isFinite(t)) return null;
  const genau = pr.zeilen.find((z) => z.start <= t && t < z.ende);
  if (genau) return genau.wert;
  if (pr.laufend && (!pr.zeilen.length || t >= pr.zeilen[pr.zeilen.length - 1].ende)) return pr.jetzt;
  const monat = pr.monate.find((z) => z.start <= t && t < z.ende);
  if (monat) return monat.wert;
  if (pr.monate.length && t < pr.monate[0].start) return pr.monate[0].wert;
  return pr.jetzt;
}

// Die Kosten von Zaehlerzeilen ({start, wert} in kWh, je Stunde oder je Tag) mit dem Preis ihrer Zeit, in Euro; plus (was seit der
// juengsten Zeile dazukam) zum Preis von jetzt. null, wenn ein Preis fehlt.
export function kostenMitPreis(zeilen, pr, plus = 0) {
  let eur = 0;
  for (const z of zeilen) {
    if (z.wert === null || z.wert === undefined) continue;
    const p = preisAn(pr, z.start);
    if (p === null) return null;
    eur += (z.wert * p) / 100;
  }
  if (plus > 0) {
    if (!pr || pr.jetzt === null) return null;
    eur += (plus * pr.jetzt) / 100;
  }
  return eur;
}

// Der Preis einer Ladung von a bis b in ct/kWh: die Stunden der Box, die die Ladung beruehren, nach kWh gewogen (mit plus die laufende
// Stunde zum Preis von jetzt); ohne kWh der Preis bei a.
export function preisGewogen(zeilen, pr, a, b, plus = 0) {
  let k = 0, e = 0;
  for (const z of zeilen) {
    if (z.wert === null || z.wert === undefined || z.wert <= 0 || z.start + 3600000 <= a || z.start >= b) continue;
    const p = preisAn(pr, z.start);
    if (p === null) return null;
    k += z.wert;
    e += z.wert * p;
  }
  if (plus > 0 && pr && pr.jetzt !== null) {
    k += plus;
    e += plus * pr.jetzt;
  }
  return k > 0 ? e / k : preisAn(pr, a);
}

// Der Preis je Fach (Monat: je Tag, Jahr: je Monat), nach kWh gewogen; plus zaehlt im jetzigen Fach zum Preis von jetzt. null ohne kWh.
export function preisJeFach(zeilen, f, pr, plus = 0) {
  const k = new Array(f.n).fill(0), e = new Array(f.n).fill(0);
  for (const z of zeilen) {
    if (z.wert === null || z.wert === undefined || z.wert <= 0) continue;
    const i = f.fach(z.start), p = preisAn(pr, z.start);
    if (i < 0 || i >= f.n || p === null) continue;
    k[i] += z.wert;
    e[i] += z.wert * p;
  }
  if (plus > 0 && f.jetzt >= 0 && f.jetzt < f.n && pr && pr.jetzt !== null) {
    k[f.jetzt] += plus;
    e[f.jetzt] += plus * pr.jetzt;
  }
  return k.map((x, i) => (x > 0 ? e[i] / x : null));
}

// Preise als Text, auf zwei Stellen: "30,00 ct" oder "30,00–31,50 ct"; null ohne Preis.
export function preisSpanne(preise) {
  const p = preise.filter((x) => typeof x === "number" && Number.isFinite(x)).map((x) => Math.round(x * 100) / 100);
  if (!p.length) return null;
  const lo = Math.min(...p), hi = Math.max(...p);
  return lo === hi ? `${komma(lo, 2)} ct` : `${komma(lo, 2)}–${komma(hi, 2)} ct`;
}
export const euro = (x) => (x === null || x === undefined || !Number.isFinite(x) ? STRICH : `${komma(x, 2)} €`);
// Seit 0.18.46 die Toepfe des Wallbox-Chats (Punkt 2 "Heizen erfassen", 23.11.): jede kWh der Box geht in den Topf ihrer Ladeart
// (Heizen als eigener Topf; was wirklich zum Laden gehoert, zaehlt als Laden; Altes nachgetragen). FOXcar liest Klimatisierung (den
// Topf heizen) und Nebenverbrauch; Laden ist die Box minus beide, so stimmt es auch vor den Toepfen (da war alles Laden). Gezeigt wird
// "Klimatisierung" statt "Heizen" (24.11.: im Sommer kuehlt es eher);
// die Kennungen bleiben die des Wallbox-Chats. Die Konfiguration ersetzt sie (toepfe: {...}).
// Seit 0.18.59: dazu die Berichtigungsliste (berichtigungen, Format im Abschnitt berichtigungen).
// Seit 0.18.84 (Stufe 5c3) FOXhomes Zaehler (seit Zug A am 06.12.), ueber die Teileliste; die Vorlagen von davor bleiben ihre Vorgaenger in
// Statistik und Verlauf (TOEPFE_VORGAENGER, ihre Statistik wird nie geloescht). Die Liste der Berichtigungen bleibt der Helfer des Wallbox-Chats.
// Seit 0.18.86 (Stufe 5e) Berichtigungen und Vorgaenger nur aus der Konfiguration (toepfe: {berichtigungen}, toepfe_vorgaenger: {heizen,
// neben}); bis 0.18.85 standen hier die Kennungen des Betreibers (TOEPFE_VORGAENGER).
export const AUTO_TOEPFE = { heizen: "sensor.foxcar_strom_klimatisierung", neben: "sensor.foxcar_strom_nebenverbrauch" };
// Die Berichtigungen des Wallbox-Chats (Seit 0.18.59; Format vom 25.11. 23:01): attributes.options, options[0] der Kopf "Zeit;von;nach;kWh;
// Grund", danach je Option "Zeit;von;nach;kWh;Grund" (Zeit ISO 8601 mit Zone, von und nach laden, heizen oder neben, kWh groesser 0 mit Punkt).
// Zur Zeit gingen kWh vom Topf von in den Topf nach; die Box aendert sich nie. Eine Option ohne gueltige Zeit (der Kopf) oder mit falschem Feld
// zaehlt nicht. Aufsteigend nach Zeit.
const TOPF_NAMEN = ["laden", "heizen", "neben"];
export function berichtigungen(hass, id) {
  const s = id && hass && hass.states ? hass.states[id] : null;
  const optionen = s && s.attributes && Array.isArray(s.attributes.options) ? s.attributes.options : [];
  const aus = [];
  for (const o of optionen) {
    const f = String(o).split(";").map((x) => x.trim());
    if (f.length < 4 || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(f[0])) continue;
    const ts = Date.parse(f[0]), kwh = Number(f[3]);
    if (!Number.isFinite(ts) || !TOPF_NAMEN.includes(f[1]) || !TOPF_NAMEN.includes(f[2]) || f[1] === f[2] || !(kwh > 0)) continue;
    aus.push({ ts, von: f[1], nach: f[2], kwh, grund: f.slice(4).join(";") });
  }
  return aus.sort((a, b) => a.ts - b.ts);
}
// Was die Berichtigungen einem Topf in [von, bis) geben: nach plus, von minus; mit stunde zaehlt die Stunde, in der eine liegt (Statistik).
// Auf Wattstunden gerundet. Ein eigener Summand neben topfZuwachs, nie in die Reihe geschrieben (dort hiesse ein Rueckgang Neubeginn, seit
// 0.18.63 einer unter 90 % des Vorwerts, ein kleinerer zaehlte negativ).
export function berichtigung(liste, topf, von, bis, stunde = false) {
  let s = 0;
  for (const b of liste || []) {
    const t = stunde ? Math.floor(b.ts / STUNDE_MS) * STUNDE_MS : b.ts;
    if (t < von || t >= bis) continue;
    if (b.nach === topf) s += b.kwh;
    if (b.von === topf) s -= b.kwh;
  }
  return Math.round(s * 1000) / 1000;
}
const mitBerichtigung = (wert, b) => Math.max(0, Math.round((wert + b) * 1000) / 1000);
// Was ein Zaehler (Reihe {ts, v}, aufsteigend) in [von, bis) zulegte: ein Wert ohne Zahl zaehlt nicht, ein Rueckgang (Neubeginn) mit
// seinem Wert. Auf Wattstunden gerundet.
// Seit 0.18.63 ist ein Rueckgang erst unter 90 % des Vorwerts ein Neubeginn (NEUBEGINN_UNTER), ein kleinerer zaehlt als Differenz, also
// negativ, wie in HAs Statistik (Wallbox-Chat 28.11.): beim Neustart am
// 27.11. um 07:05, mitten in der Klimatisierung am Kabel, stellte HA den Topf auf den Stand vom Beginn des Herunterfahrens zurueck (8,067 auf
// 8,023 kWh), die naechste Buchung holte die 0,044 nach. Bis 0.18.62 zaehlte der Rueckgang mit seinem Wert, die Ladung bekam 8,90 kWh
// Klimatisierung statt 2,65. Ueber das Fenster bleibt so der echte Zuwachs.
export const NEUBEGINN_UNTER = 0.9;
export function topfZuwachs(reihe, von, bis) {
  let vor = null, s = 0;
  for (const { ts, v } of reihe || []) {
    if (v === null) continue;
    if (ts >= bis) break;
    if (ts >= von && vor !== null) s += v < NEUBEGINN_UNTER * vor ? v : v - vor;
    vor = v;
  }
  return Math.round(s * 1000) / 1000;
}
// Dasselbe aus den Stundenzeilen der Statistik ({start, wert}): die Zeilen, die in [von, bis) beginnen.
export const stundenZuwachs = (zeilen, von, bis) => Math.round((zeilen || []).reduce((s, z) => (z.wert !== null && z.start >= von && z.start < bis ? s + z.wert : s), 0) * 1000) / 1000;
// Je Ladung (aufsteigend nach Beginn) die Toepfe vom Beginn (vorlauf davor, 5 min) bis zum Beginn der naechsten, die letzte bis jetzt: so
// gehoert ein spaeter Nachtrag zur Ladung davor (am 23.11. um 23:17 gebucht fuer die Ladung 17:23–19:41). laden = kWh der Box minus beide,
// nie unter 0.
export function mitToepfen(liste, zuwachs, vorlauf = 5 * 60000) {
  return liste.map((l, i) => {
    const von = l.start - vorlauf, bis = i + 1 < liste.length ? liste[i + 1].start - vorlauf : Infinity;
    const heizen = zuwachs.heizen ? zuwachs.heizen(von, bis) : 0, neben = zuwachs.neben ? zuwachs.neben(von, bis) : 0;
    return { ...l, heizen, neben, laden: Math.max(0, l.kwh - heizen - neben) };
  });
}

// Was die Box tut, kurz fuer die Kachel Laden: das Wort der Kopfzeile (wallboxWort), ohne Auto "kein Auto", sonst klein, wo es kein
// Hauptwort ist ("bereit", aber "Box pausiert").
const LADEN_KLEIN = { Frei: "kein Auto", Angesteckt: "angesteckt", Bereit: "bereit", Startet: "startet", Lädt: "lädt", Pausiert: "pausiert",
  Beendet: "beendet", "Ladung beendet": "beendet", Reserviert: "reserviert", "Nicht verfügbar": "nicht verfügbar",
  Klimatisiert: "klimatisiert", Nebenverbrauch: "Nebenverbrauch", "Startet …": "startet …" };
const ladenKurz = (w) => { const wort = wallboxWort(w); return wort ? LADEN_KLEIN[wort] || wort : STRICH; };
// Am Handy steht die Kachel schmal (vier je Reihe): dort die langen Woerter kurz, das Fenster sagt, wer pausiert.
const LADEN_HANDY = { "Auto pausiert": "pausiert", "Box pausiert": "pausiert", "nicht verfügbar": "offline" };

// Eine Zeitreihe aus history/history_during_period (knappe oder volle Form): [{ ts, v }], v die Zahl oder null (unavailable,
// unknown), in der Reihenfolge von HA.
export function zeitreihe(antwort, id) {
  const aus = [];
  for (const z of (antwort && antwort[id]) || []) {
    if (!z || typeof z !== "object") continue;
    const ts = ms(z.lc !== undefined ? z.lc : z.lu !== undefined ? z.lu : z.last_changed || z.last_updated);
    if (ts !== null) aus.push({ ts, v: rohZahl(z.s !== undefined ? z.s : z.state) });
  }
  return aus;
}

// Die Zeitreihe einer Entitaet mit ihrem Vorgaenger (seit 06.12.2026, nach der Uebernahme von Zug A: die Kurve des Ladestands und die
// Toepfe): vor dem ersten Wert der Entitaet die Werte des Vorgaengers, ab dann ihre. Ohne Vorgaenger genau zeitreihe().
export function zeitreiheMit(antwort, id, vorgaenger) {
  const eigen = zeitreihe(antwort, id);
  if (!vorgaenger) return eigen;
  const ab = eigen.length ? eigen[0].ts : Infinity;
  return [...zeitreihe(antwort, vorgaenger).filter((p) => p.ts < ab), ...eigen];
}

// Die Ladungen aus dem Sitzungszaehler der Wallbox (wallbox_sitzung_kwh: steigt beim Laden etwa jede Minute und springt zu Beginn
// der naechsten Ladung zurueck auf 0; gelesen 28.10. bis 03.11.: sieben Ladungen in 582 Werten). Eine Ladung beginnt mit dem
// ersten Anstieg nach einem Ruecksprung und endet mit ihrem letzten; ihre kWh sind ihr hoechster Wert. Ein Wert ohne Zahl
// (unavailable beim Neustart) trennt nichts. Steht schon der erste Wert der Reihe ueber 0, lief die Ladung schon: ohneAnfang. Die
// letzte ist offen, solange kein Ruecksprung nach ihr kam (die Sitzung der Box), und laeuft, wenn die Box dabei laedt. Die Dauer
// ist die Zeit im Zustand Charging (wallbox_status) von 5 min vor dem ersten bis zum letzten Anstieg, beim Laden bis jetzt: am
// 29.10. lud die Box zwischen 19:09 und 07:18 nur 125 min, dazwischen pausierte sie. Ohne den Zustand keine Dauer.
// Seit 0.18.58 der Anlauf beim Einstecken (25.11.: eine Ladung erschien am Vortag; der Wallbox-Chat fand den Anlauf: beim Einstecken lief die Box 13 s an,
// 0,019 kWh, geladen wurde erst am Morgen). Abschnitte trennt eine Pause von mehr als pause_ms ohne Anstieg; die Anzeige beginnt (ab) mit dem ersten Abschnitt, der
// mindestens kwh bringt, und die Dauer zaehlt ab dort. Kommt keiner (nur der Anlauf), ab = start. start bleibt der erste Anstieg: er setzt das
// Fenster der Toepfe (die kWh des Anlaufs bleiben in derselben Ladung, als Nebenverbrauch) und die 7 Tage.
export const ANLAUF = { kwh: 0.05, pause_ms: 10 * 60000 };
export function anlaufEnde(anstiege, anlauf = ANLAUF) {
  let beginn = null, summe = 0, vor = null;
  for (const { ts, d } of anstiege) {
    if (vor === null || ts - vor > anlauf.pause_ms) {
      beginn = ts;
      summe = 0;
    }
    summe += d;
    vor = ts;
    if (summe >= anlauf.kwh - 1e-9) return beginn;
  }
  return anstiege.length ? anstiege[0].ts : null;
}
// Seit 0.18.63 laeuft eine Ladung ueber einen Neustart von HA hinweg weiter (Wallbox-Chat 28.11., derselbe Neustart wie bei topfZuwachs:
// der Sitzungszaehler ging um 07:05:35 von 2,205 ueber unavailable um 07:06:25 auf 0,023, die Box lud weiter, dieselbe Transaktion; bis
// 0.18.62 zwei Zeilen, die zweite mit 8,90 kWh Klimatisierung): springt der Zaehler direkt nach einem Wert ohne Zahl zurueck und meldet die
// Box vor der Luecke und danach Charging (liefertWeiter: der Zustand beim letzten Wert davor und beim ersten danach, ist dieser selbst ohne
// Wert, der naechste), kommen die neuen Werte auf den Stand vor der Luecke. Der steht als davor an der Ladung ("Diese Ladung" zaehlt ihn
// mit). Ohne Charging danach wie bisher: am 25. und 26.11. sprang der Zaehler nach einem Neustart zurueck, ohne dass die Box danach lud.
const zustandBei = (status, ts) => {
  let z = null;
  for (const s of status) {
    if (s.ts > ts) break;
    z = s.zustand;
  }
  return z;
};
export function liefertWeiter(status, vor, nach) {
  if (zustandBei(status, vor) !== "Charging") return false;
  const z = zustandBei(status, nach), n = z ? null : status.find((s) => s.ts > nach && s.zustand);
  return (z || (n && n.zustand)) === "Charging";
}
export function ladungen(kwh, status, jetzt, laedt = false, anlauf = ANLAUF) {
  const aus = [];
  let hoch = null, lauf = null, davor = 0, luecke = false, vorTs = null;
  for (const { ts, v } of kwh) {
    if (v === null) {
      if (hoch !== null) luecke = true;
      continue;
    }
    const nachLuecke = luecke, vor = vorTs;
    luecke = false;
    vorTs = ts;
    if (hoch !== null && v < hoch - 0.01 && nachLuecke && lauf && liefertWeiter(status, vor, ts)) {
      davor = lauf.kwh;
      lauf.davor = davor;
      hoch = 0;
    } else if (hoch === null || v < hoch - 0.01) {
      const erster = hoch === null;
      hoch = v;
      davor = 0;
      lauf = v > 0.01 ? { start: ts, ende: ts, kwh: v, ohneAnfang: erster, anstiege: [{ ts, d: v }] } : null;
      if (lauf) aus.push(lauf);
      continue;
    }
    if (v <= hoch + 1e-9) continue;
    if (!lauf) aus.push((lauf = { start: ts, ende: ts, kwh: v, ohneAnfang: false, anstiege: [] }));
    lauf.anstiege.push({ ts, d: v - hoch });
    Object.assign(lauf, { ende: ts, kwh: davor + v });
    hoch = v;
  }
  for (const l of aus) {
    l.ab = anlaufEnde(l.anstiege, anlauf);
    delete l.anstiege;
    l.offen = l === lauf;
    l.laeuft = laedt && l.offen;
    const von = l.ab - 5 * 60000, bis = l.laeuft ? jetzt : l.ende;
    let zeit = 0;
    status.forEach((s, i) => {
      if (s.zustand !== "Charging") return;
      const a = Math.max(s.ts, von), e = Math.min(i + 1 < status.length ? status[i + 1].ts : jetzt, bis);
      if (e > a) zeit += e - a;
    });
    l.dauerMin = status.length ? zeit / 60000 : null;
  }
  return aus;
}

// Ein Tag in Ortszeit fuer eine Liste: "heute", "gestern", sonst Wochentag und Datum ("Fr 30.10.").
export function tagText(zone, wert, jetzt) {
  const t = ms(wert);
  if (t === null) return STRICH;
  const tage = tageZwischen(ortsdatum(zone, new Date(t)), ortsdatum(zone, jetzt));
  if (tage <= 0) return "heute";
  if (tage === 1) return "gestern";
  const p = zeitteile(zone, new Date(t));
  return `${WOCHENTAG[wochentag(p)]} ${zwei(p.day)}.${zwei(p.month)}.`;
}

// --- MUSIK AN DER WAND (seit 0.16.0) -------------------------------------------------------------------------------------------
// Seit 04.11. Musik auf den beiden iPads der Wand; der Web-Player von Music Assistant (Sendspin) lief am Test synchron, aber nur
// mit offenem Safari. Jedes iPad ist ein Sendspin-Spieler von Music
// Assistant (sendspin-js 5.0.0, Apache-2.0, als sendspin.js neben dieser Datei; geladen, sobald die Wand steht, verbunden erst nach
// einem Tipp am Geraet selbst, so will es iOS). Zwei Wege:
// - im Hausnetz (die Seite ueber http): direkt an den Sendspin-Server von Music Assistant, Port 8927. Am 05.11. vom Mac aus geprueft,
//   MA 2.10.9 verbindet.
// - ueber die Fernverbindung (https, so laden die iPads am 05.11.): ueber HAs Ingress des Add-ons, mit einer Ingress-Sitzung wie HA sie
//   fuer Add-on-Seiten holt. Ungeprueft; geht es nicht, sagt der Knopf das.
// Seit 0.16.1 (05.11.: ein Selbststart, damit die iPads nach dem Neuladen ohne Tipp spielen):
// ein Geraet, an dem ein Tipp einmal verbunden hat, verbindet nach jedem Neuladen selbst und nach einem Fehlschlag alle
// wieder_ms neu. Gemerkt im Speicher des Geraets (localStorage), je Haelfte; musik_selbststart in der Konfiguration geht vor (false aus,
// true an). Den Ton gibt iOS ohne Tipp nur frei, wenn die App Audio ohne Benutzeraktion abspielen darf (HA-App 2026.10.3: Debuggen,
// Entwicklerbereich, WKWebView-Medienwiedergabe, Audio abwaehlen); sonst gibt ihn die erste Beruehrung am iPad frei, und bis dahin zeigt
// der Knopf gelb "Ton an".
// Seit 0.18.7 (06.11.; das rechte iPad hatte seit dem Dunkelwerden am 05.11. um 21:30 keine
// Musik mehr, und erst ein Tipp haette sie zurueckgebracht): ueber die Fernverbindung haelt FOXhome die Ingress-Sitzung wie HA. Der
// Supervisor laesst eine Sitzung 15 min nach der letzten Bestaetigung verfallen, und unter iOS ruht der Takt der Bestaetigung, solange die
// Seite verborgen ist. Bis 0.18.6 verschluckte FOXhome die Ablehnung, und sendspin-js versuchte es endlos mit der alten Sitzung. Jetzt:
// - lehnt der Supervisor die Bestaetigung ab, gleich eine neue Sitzung (sitzung_ms ist der Takt, wie HA jede Minute);
// - wird die Seite wieder sichtbar, gleich bestaetigen, und ohne Verbindung gleich neu verbinden;
// - steht ein Spieler nach einem Abbruch abbruch_ms lang ohne Verbindung, verbindet ihn ein Waechter neu, mit neuer Sitzung.
export const MUSIK = { addon: "d5369777_music_assistant", port: 8927, modul: "sendspin.js", grenze_ms: 10000, wieder_ms: 60000, sitzung_ms: 60000, abbruch_ms: 30000 };
// Die Ereignisse, in denen WebKit einen Tipp sieht und den Ton freigibt (touchend und click sicher, pointerup und keydown dazu).
export const MUSIK_FREIGABE = ["pointerup", "touchend", "click", "keydown"];

// Was der Knopf zeigt (kurz, feste Breite) und was er ansagt (lang): aus, verbindet, bereit, spielt, fehler; seit 0.16.1 auch verbunden
// ohne Ton (ton false), dann "Ton an".
export function musikText(stand) {
  const z = (stand && stand.zustand) || "aus";
  if (z === "verbindet") return "…";
  if (z === "fehler") return "aus";
  if (z === "bereit") return stand.ton === false ? "Ton an" : stand.spielt ? "spielt" : "bereit";
  return "Ton an";
}
export function musikLang(stand) {
  const z = (stand && stand.zustand) || "aus";
  if (z === "verbindet") return "Musik verbindet";
  if (z === "fehler") return `Musik aus: ${(stand && stand.grund) || "nicht erreichbar"}`;
  if (z === "bereit") {
    const titel = [stand.titel, stand.kuenstler].filter(Boolean).join(" – ");
    if (stand.ton === false) return `Musik ${stand.spielt ? `spielt${titel ? `: ${titel}` : ""}` : "verbunden"}, an diesem iPad noch ohne Ton (tippen: Ton an)`;
    return stand.spielt ? `Musik spielt${titel ? `: ${titel}` : ""} (tippen: Pause)` : `Musik bereit${titel ? `: ${titel}` : ""} (tippen: weiter)`;
  }
  return "Musik: tippen, um den Ton an diesem iPad einzuschalten";
}

// Selbststart (seit 0.16.1): gemerkt je Haelfte im Speicher des Geraets, nach dem ersten Tipp, der verband. Als gemerkt gilt auch ein
// Geraet, auf dem sendspin-js schon einen Spieler angelegt hat (unter 0.16.0 nach einem Tipp auf "Ton an"): die Bibliothek legt dabei
// ihren Schluessel "sendspin-identity-sk" an. Gefragt wird nur nach dem Namen, nie nach dem Wert. So verbinden die beiden iPads, an
// denen am 05.11. unter 0.16.0 getippt wurde, ohne neuen Tipp. Ohne Speicher (privater Modus, gesperrt) eben ohne Selbststart.
export const MUSIK_MERKEN = "foxhome_musik_selbst_";
export const SENDSPIN_KENNUNG = "sendspin-identity-sk";
function speicherHat(speicher, name) {
  const n = Number(speicher.length) || 0;
  for (let i = 0; i < n; i++) if (speicher.key(i) === name) return true;
  return false;
}
export function musikGemerkt(speicher, haelfte) {
  try {
    return Boolean(speicher && haelfte && (speicher.getItem(MUSIK_MERKEN + haelfte) === "1" || speicherHat(speicher, SENDSPIN_KENNUNG)));
  } catch (_f) {
    return false;
  }
}
export function musikMerken(speicher, haelfte) {
  try {
    if (speicher && haelfte) speicher.setItem(MUSIK_MERKEN + haelfte, "1");
  } catch (_f) {
    // nicht gemerkt; der naechste Tipp versucht es wieder
  }
}

// --- NACHLADEN (seit 0.18.4) ---------------------------------------------------------------------------------------------------
// Seit 05.11.: die gefahrenen kWh nachladen,
// alles seit der letzten Ladung (Halte-Knopf im Feld Laden und im
// Fenster Laden). HA rechnet (Wallbox-Chat, 05.11. 20:45): sensor.auto_nachladen_kwh (kWh seit der letzten Ladung, bis
// 13.11. am Akku, seit 13.11. 09:06 aus der Wallbox; 0 heisst nichts) und sensor.<auto>_nachladen_ziel (der Ladestand nach der letzten
// Ladung, ganze Prozent). Ein Druck auf
// input_button.<auto>_nachladen setzt FOXevvcs Ziel-SOC darauf und startet die Ladung, wenn eine offen ist und Laden aus steht; ohne
// Ladung nur das Ziel. FOXhome zeigt den Knopf nur, wenn es etwas nachzuladen gibt (null sonst). Ein Knopf, der noch nie gedrueckt
// wurde, meldet unknown; das zaehlt als da, nur unavailable nicht.
// Seit 0.18.23 mit dem Preis (13.11., nachdem der Wallbox-Chat den Wert auf die kWh aus der Wallbox umgestellt
// hatte; 10 kWh am Auto sind 12 kWh aus der Box): die kWh mal dem Arbeitspreis
// (preisCt, die Karte gibt AUTO_PREIS mit), aus den ungerundeten kWh; ohne Preis wie bisher.
// Seit 0.18.84 (Stufe 5c3) FOXhomes Sensor (die kWh) mit dem Ziel als Attribut (ziel), ueber die Teileliste; bis 0.18.83 die Kennungen der
// zwei Vorlagen davor.
export const AUTO_NACHLADEN = { knopf: "button.foxcar_nachladen", kwh: "sensor.foxcar_nachladen" };
export function nachladenStand(hass, ids = AUTO_NACHLADEN, preisCt = null, auto = null) {
  const st = (id) => (hass && hass.states && hass.states[id]) || null;
  const knopf = einstellungId(hass, ids.knopf), k = st(knopf), kwh = st(teilId(hass, ids.kwh));
  const zielWert = kwh && kwh.attributes ? rohZahl(kwh.attributes.ziel) : null;  // seit 0.18.84 ein Attribut von FOXhomes Sensor
  // Seit 0.18.54 mit dem Ziel im Auto (auto: {ziel, soc, k, frei}): HA gibt beim Druck frei (seit 25.11. 17:46 nur noch das, FOXevvcs
  // Ziel-SOC setzt es nicht mehr), das Auto laedt bis zu seinem Ziel. Deshalb nur mit angestecktem Auto, das nicht laedt (frei), unter dem Ziel; die kWh bis dorthin wie HAs
  // Restzeit ((Ziel - Ladestand) / Punkte je kWh), ohne Punkte je kWh ohne kWh und Euro.
  if (auto) {
    const z = zielWert;
    if (!k || k.state === "unavailable" || z === null || !(z > 0) || !auto.frei || auto.ziel === null || auto.soc === null || !(auto.soc < auto.ziel - 0.5)) return null;
    const p = Math.round(auto.ziel), e = auto.k > 0 ? (auto.ziel - auto.soc) / auto.k : null;
    const geld = e !== null && typeof preisCt === "number" && preisCt > 0 ? (e * preisCt) / 100 : null;
    return { knopf, kwh: e, ziel: p, euro: geld, wort: `Nachladen${e === null ? "" : ` · +${komma(e, 1)} kWh`}${geld === null ? "" : ` · ${euro(geld)}`} bis ${p} %` };
  }
  if (!k || k.state === "unavailable" || !kwh || zielWert === null) return null;
  const e = rohZahl(kwh.state), z = zielWert;
  if (e === null || !(e > 0) || z === null || !(z > 0) || z > 100) return null;
  const p = Math.round(z);
  const geld = typeof preisCt === "number" && preisCt > 0 ? (e * preisCt) / 100 : null;
  return { knopf, kwh: e, ziel: p, euro: geld, wort: `Nachladen · +${komma(e, 1)} kWh${geld === null ? "" : ` · ${euro(geld)}`} bis ${p} %` };
}

// --- REICHT NOCH (seit 0.15.3) -------------------------------------------------------------------------------------------------
// Seit 04.11., mit 20 % Reserve. Gewuenscht beim Laden in FOXcar: "Seit
// letzter Ladung: 2 Tage · 76 km · 16,2 kWh" und "Reicht noch ≈ 3 Tage (bis 20 %)", als ungefaehr gekennzeichnet, ohne Empfehlung nach
// dem Strompreis. Gebaut auf "bitte alles entweferen, prüfen lassen und einspielen". HA rechnet alle 10 min
// (automation.<auto>_reicht_noch_bis_zur_reserve), FOXhome liest nur: die Tage bis zur Reserve, die Reserve und seit wann gezaehlt wird
// (internes JSON des Rechners: {ab, s, km, kwh, n}, ab mit Offset). -1 heisst unbekannt.
// Seit 0.18.84 (Stufe 5c3) FOXhomes Sensor "reicht noch" (die Tage), seit wann gezaehlt wird als sein Attribut seit_ladung (Woerterbuch), ueber
// die Teileliste; bis 0.18.83 die Kennungen des Helfers und des Merkzettels davor (internes JSON im Zustand).
export const AUTO_REICHT = { tage: "sensor.foxcar_reicht_noch", reserve: "number.foxcar_reserve" };

// --- UEBERNAHME (0.18.68 bis 0.18.83) -------------------------------------------------------------------------------------------
// Von 0.18.68 bis 0.18.83 uebersetzte die Karte FOXhomes Entitaeten des Autos auf die alten Kennungen der Helfer und Vorlagen des
// Wallbox-Chats (uebernahmeAnsicht), der Rest der Karte blieb, wie er war; ein Baustein galt als uebernommen, sobald FOXhomes Entitaet dafuer da war
// (uebernommen, Tabelle UEBERNAHME). Seit 0.18.84 (Stufe 5c3 der Gliederung, 12.12.2026; F6, 08.12.) liest die Karte
// FOXhomes Entitaeten direkt, ueber die Teileliste, und was FOXhome als Attribut fuehrt (Anker, Quelle, Versatz und Punkte je kWh am
// Ladestand, vom_auto an der Ladeart, seit_ladung an "reicht noch", Abfahrt und Fenster der Vorklimatisierung, das Ziel des Nachladens,
// die Merkzettel an der Fahrt) aus den Attributen. Die alten Kennungen bleiben nur, wo sie Vorgaenger in Statistik und Verlauf sind.

// Ein Merkzettel aus sensor.foxcar_fahrt als Text wie im alten input_text: leer "", ein Woerterbuch als JSON, ein Text bleibt Text.
export function merkzettelText(wert) {
  if (wert === null || wert === undefined) return "";
  return typeof wert === "string" ? wert : JSON.stringify(wert);
}

// Was FOXhome am Ladestand meldet (seit 0.18.84; sensor.py, FoxcarLadestand): Anker, Versatz und Punkte je kWh als Zahl (sonst null), die
// Zeiten von Anker und Versatz in ms (ISO, sonst null), wer den Anker setzte (quelle: das Wort, von: eines der ANKER_QUELLEN, sonst null),
// ob es den Sensor gibt (da) und seine letzte Aenderung (geaendert, fuer einen Anker ohne Zeit). Bis 0.18.83 kam das aus den Helfern des
// Wallbox-Chats, wer den Anker setzte seit 0.18.44 (23.11.; _quelleAusHelfer).
export function ladestandAttribute(hass, id) {
  const s = (id && hass && hass.states && hass.states[id]) || null, a = (s && s.attributes) || {};
  const q = typeof a.quelle === "string" ? a.quelle : "";
  return { da: Boolean(s), anker: rohZahl(a.anker), ankerUm: ms(a.anker_zeit), quelle: q, von: ANKER_QUELLEN.includes(q) ? q : null,
    versatz: rohZahl(a.versatz), versatzUm: ms(a.versatz_zeit), punkte: rohZahl(a.punkte_je_kwh), geaendert: s ? ms(s.last_changed) : null };
}

// Seit wann gezaehlt wird und wie lange es noch reicht (null, wenn HA keins von beiden fuehrt). Unter 0 heisst unbekannt (null).
export function reichtStand(hass, ids = AUTO_REICHT) {
  const st = (id) => (hass && hass.states && hass.states[id]) || null;
  const wert = (x) => { const v = rohZahl(x); return v === null || v < 0 ? null : v; };
  let seit = null;
  const tage = st(teilId(hass, ids.tage)), reserve = st(einstellungId(hass, ids.reserve));
  // Seit 0.18.84 das Attribut seit_ladung von FOXhomes Sensor (ein Woerterbuch); ein Text wie bis 0.18.83 als JSON.
  let j = tage && tage.attributes ? tage.attributes.seit_ladung : null;
  if (typeof j === "string") {
    try {
      j = FEHLT.has(j) ? null : JSON.parse(j);
    } catch (_f) {
      j = null;
    }
  }
  const ab = j && typeof j === "object" && j.ab ? ms(j.ab) : null;
  if (ab !== null) seit = { ab, km: wert(j.km), kwh: wert(j.kwh), n: wert(j.n), q: j.q === "ladung" || j.q === "beginn" ? j.q : null };
  if (!seit && !tage) return null;
  return { seit, tage: tage ? wert(tage.state) : null, reserve: reserve ? wert(reserve.state) : null };
}

// Wofuer "seit" steht: "ladung" (seit der letzten Ladung) oder "beginn" (seit der ersten Fahrt im Fahrtenbuch, solange keine Ladung im
// Fenster des Rechners liegt). Meldet der Rechner es (q), gilt das. Sonst entscheidet das Fahrtenbuch: beginnt mehr als eine Minute vor
// ab noch eine Fahrt, lag dazwischen eine Ladung, sonst zaehlt es ab der ersten Fahrt. Ohne Fahrtenbuch null.
export function reichtGrund(seit, fahrtBeginne) {
  if (!seit) return null;
  if (seit.q) return seit.q;
  if (!Array.isArray(fahrtBeginne)) return null;
  return fahrtBeginne.some((b) => b < seit.ab - 60000) ? "ladung" : "beginn";
}

// Wie lange es her ist, abgerundet: "unter 1 h", "19 h", "1 Tag", "2 Tage".
export function seitDauerText(dauerMs) {
  if (dauerMs === null || dauerMs === undefined || !Number.isFinite(dauerMs) || dauerMs < 0) return STRICH;
  const h = dauerMs / 3600000;
  if (h < 1) return "unter 1 h";
  if (h < 24) return `${Math.floor(h)} h`;
  const t = Math.floor(h / 24);
  return t === 1 ? "1 Tag" : `${t} Tage`;
}

// Wie lange es noch reicht, ungefaehr: "≈ 3 Tage", "≈ 1 Tag", "unter 1 Tag", "über 99 Tage"; ohne Wert der Strich.
export function reichtText(tage) {
  if (tage === null || tage === undefined || !Number.isFinite(tage)) return STRICH;
  if (tage < 0.5) return "unter 1 Tag";
  if (tage > 99.5) return "über 99 Tage";
  const n = Math.round(tage);
  return n === 1 ? "≈ 1 Tag" : `≈ ${n} Tage`;
}

// --- FAHRTENBUCH (seit 0.13.0) ------------------------------------------------------------------------------------------------
// Seit 03.11., gebaut vom Wallbox-Chat, nach dessen Vorschlag:
// gross der Verbrauch der letzten 30 Tage, die Einzelfahrten kleiner.
// Das Fahrtenbuch legt je Fahrt einen Termin im Kalender des Autos an (nur HA-Bordmittel, CarPlay-Meldungen vom
// iPhone). FOXhome liest nur: die Termine ueber HAs Kalender-Schnittstelle und zwei Merkzettel fuer eine Fahrt, die gerade laeuft
// oder auf ihren km-Stand wartet (internes Format des Wallbox-Chats, kann sich aendern). Geschrieben wird nichts.
// Seit 0.18.84 (Stufe 5c3) sind die zwei Merkzettel die Attribute laufend und wartet an FOXhomes sensor.foxcar_fahrt (seit Zug A fuehrt
// FOXhome das Fahrtenbuch, Baustein 4a), ueber die Teileliste; bis 0.18.83 las die Karte sie unter den Kennungen der zwei input_text.
// Seit 0.18.86 (Stufe 5e) der Kalender aus den Quellen des Teils Auto (Teileliste, auto.quellen.kalender; bis 0.18.85 fest
// eingetragen), die Konfiguration geht vor (fahrtenbuch: {kalender}).
export const AUTO_FAHRTENBUCH = { fahrt: "sensor.foxcar_fahrt" };
export const AUTO_QUELLEN_FAHRTENBUCH = { kalender: "kalender" };

// --- STANDORT DES AUTOS (seit 0.18.8) ----------------------------------------------------------------------------------------
// Seit 06.11. (fuenfte Kachel im Bild der Seite, die Karte hinter einem Tipp): wo das Auto steht, auf einer Karte.
// Die Quelle ist EIN Eintrag (tracker, in der
// Konfiguration unter standort:), damit der Wechsel auf den Tracker im Auto nur ein Tausch ist. Bis 0.18.12 war das der Parkplatz
// device_tracker.<auto>_parkplatz (Vorlage des Wallbox-Chats): gesetzt am Ende jeder Fahrt, wenn das iPhone die Verbindung zum Auto
// trennt, also nicht live, und wer ohne das iPhone des Betreibers faehrt, laesst ihn stehen; seither ist er der Ersatz. Dazu der Merkzettel der
// letzten Fahrt (input_text, JSON {o, e, s}: Ort, Ende, Ladestand; internes Format des Wallbox-Chats). Gezeigt werden Ort und Zeit,
// die Lage selbst nur auf der Karte: keine Koordinaten in Text, Titel oder Ansage.
// Seit 0.18.13 zuerst der Tracker im Auto (Wallbox-Chat 09.11.: der FTC920 sendet ueber Traccar seit 17:25, ein eigenes Geraet;
// zum Vergleich mit dem km-Stand des Autos):
// sein Ort, ob er faehrt (faehrt, binary_sensor der Bewegung) und wie schnell (tempo, km/h), und sein km-Stand (km, mit einer
// Nachkommastelle aus seinem odometer; am 09.11. um 17:55 496,0 wie am Tacho, die EU-Daten 485, sie hinken 30 bis 100 min nach). Er
// meldet beim Fahren etwa alle 5 min oder 100 m, im Stand einmal je Stunde, und trennt nach jeder Meldung: binary_sensor.<auto>_tracker_
// status sagt darum nichts ueber einen Ausfall und wird nicht gelesen. Meldet er nichts (unknown, unavailable, fehlt), gilt der Parkplatz.
// Seit 0.18.15 dazu die Zuendung (Wallbox-Chat 09.11.: binary_sensor.<auto>_tracker_zundung aus dem Attribut ignition des Trackers; die
// 12-V-Dose hat nur bei eingeschaltetem Auto Strom, "an" heisst also: das Auto ist an; "an" kommt bis etwa 1 min nach dem Einschalten,
// "aus" sofort; 09.11.). Seit dem 10.11.
// hat die Dose Dauerstrom, der Tracker bleibt verbunden und meldet die Zuendung nach Sekunden; "an" gilt ab 13,4 V (Wallbox-Chat).
// Seit 0.18.17 dazu die Spannungen (10.11.):
// bord, die 12-V-Spannung des Autos (im Stand die Batterie, gemessen 12,7 bis 12,8 V, beim Fahren die
// Ladespannung, 14,7 bis 14,8 V), und akku, der Pufferakku des Trackers (170 mAh, voll etwa 4,0 bis 4,1 V).
// Seit 0.18.67 der Auto-Waechter (Wallbox-Chat 29.11. 23:05 auf Wunsch des Betreibers, das Auto beim Aufbereiter): solange der Schalter an
// ist, meldet HA ans Handy, wenn das Auto eingeschaltet wird, faehrt und wieder ausgeht; zu Hause schaltet er sich selbst aus. FOXcar zeigt
// ihn im Feld Standort (orange "Waechter an") und schaltet ihn im Fenster Standort: an mit einem Tipp, aus durch Halten. Konfiguration: waechter.
// Seit 0.18.83 (Stufe 5c2a der Gliederung, 12.12.2026) sind km-Stand und Parkplatz FOXhomes eigene Entitaeten am Geraet FOXcar (das
// Fahrtenbuch haelt Versatz und Parkplatz selbst); gelesen ueber standortId, ohne sie die Vorlagen des Wallbox-Chats (STANDORT_VORGAENGER).
// Seit 0.18.84 (Stufe 5c3) ohne diesen Rueckfall (teilId), und der Merkzettel der letzten Fahrt ist das Attribut parkplatz von FOXhomes
// sensor.foxcar_fahrt (merkzettel nennt die Fahrt); bis 0.18.83 las die Karte ihn unter der Kennung des input_text.
export const AUTO_WAECHTER = { schalter: "switch.foxcar_waechter" };
// Seit 0.18.86 (Stufe 5e) nur noch FOXhomes eigene (km-Stand, Parkplatz, die Fahrt mit dem Merkzettel); Tracker, Bewegung, Tempo, Zuendung
// und Bordspannung kommen aus den Quellen des Teils Auto (Teileliste, auto.quellen; AUTO_QUELLEN_STANDORT), die Batterie des Trackers (akku)
// nur aus der Konfiguration; standort: in der Konfiguration geht vor. Bis 0.18.85 standen hier die Kennungen des Betreibers.
export const AUTO_STANDORT = { km: "sensor.foxcar_km_stand", parkplatz: "device_tracker.foxcar_parkplatz", merkzettel: "sensor.foxcar_fahrt" };
export const AUTO_QUELLEN_STANDORT = { tracker: "tracker", faehrt: "bewegung", tempo: "tempo", zuendung: "zuendung", bord: "bordspannung" };
// Die Vorklimatisierung mit Hausstrom (seit 0.18.41; Fenster und Freigabe der Box rechnet der Wallbox-Chat seit 23.11.): zwei Zeiten wie
// die zwei Abfahrtszeiten im Auto, je an/aus, Uhrzeit und Wochentage (1 = Mo bis 7 = So, leer = einmal), dazu der Vorlauf. Der Merker
// des Wallbox-Chats (input_text.<auto>_vorklima_merker) ist intern, die Karte liest ihn nicht.
// Seit 0.18.84 (Stufe 5c3) der Zustand aus FOXhomes sensor.foxcar_vorklima (status), Abfahrt und Fenster als seine Attribute (abfahrt, fenster);
// bis 0.18.83 las die Karte sie unter den Kennungen der drei Vorlagen davor.
export const AUTO_VORKLIMA = { an: ["switch.foxcar_vorklima_1", "switch.foxcar_vorklima_2"],
  zeit: ["time.foxcar_vorklima_1_zeit", "time.foxcar_vorklima_2_zeit"], tage: ["text.foxcar_vorklima_1_tage", "text.foxcar_vorklima_2_tage"],
  vorlauf: "number.foxcar_vorlauf", status: "sensor.foxcar_vorklima" };
// Der Ladeplan (seit 0.18.48; Wallbox-Chat 24.11.: beim Anstecken die Frage "Wann laden?" als Push ans iPhone des Betreibers, die Antwort im
// Lademodus offen, sofort, abfahrt oder nicht; offen heisst unbeantwortet und wirkt wie nicht; der Start fuer "Zur Abfahrt" aus Abfahrt,
// Vorlauf, 20 min Puffer und Ladedauer). FOXhome zeigt den Plan und schickt nur die Wahl des Betreibers: ein input_select.select_option, nur auf
// seinen Tipp. Auch als Popup auf den Tablets; es schliesst sich,
// sobald auf einem anderen Geraet gewaehlt ist, spaetestens nach 30
// Minuten. Die Kennungen kann die Kartenkonfiguration ersetzen (ladeplan: {...}).
// Seit 0.18.84 (Stufe 5c3) der Start aus FOXhomes Sensor, ueber die Teileliste; bis 0.18.83 unter der Kennung der Vorlage davor.
export const AUTO_LADEPLAN = { modus: "select.foxcar_lademodus", start: "sensor.foxcar_ladeplan_start" };

// Stufe 5c1 (12.12.2026): Die Einstellungen des Autos (Abfahrten, Vorlauf, Lademodus, Nachladen, Waechter, Reserve) sind FOXhomes eigene
// Entitaeten am Geraet FOXcar; die Tabellen oben nennen sie mit ihrer festen ID. Gelesen und geschrieben wird die ueber die Teileliste
// aufgeloeste (einstellungId). Den Dienst waehlt die Domaene der Entitaet (einstellungDienst). In 0.18.82 und 0.18.83 nahm die Karte den
// Helfer von vor 5c1, wenn es FOXhomes Entitaet in HA nicht gab (EINSTELLUNG_VORGAENGER); seit 0.18.84 (Stufe 5c3: seit der Migration auf
// 1.7 in Stufe 5c2b wirken die Helfer nicht mehr) nicht mehr, und einstellungDienst kennt nur noch FOXhomes Domaenen.
export function einstellungId(hass, id) {
  return id ? teilId(hass, id) : id;
}

// Stufe 5c2a (12.12.2026): km-Stand und Parkplatz des Autos sind FOXhomes Entitaeten, gelesen unter der Kennung aus der Teileliste (teilId).
// In 0.18.83 nahm die Karte die Vorlage des Wallbox-Chats, wenn es sie in HA nicht gab (STANDORT_VORGAENGER, standortId); seit 0.18.84 nicht mehr.

// [Domaene, Dienst, Daten] fuer eine Einstellung nach der Domaene ihrer Entitaet: art "an", "aus" (switch), "zahl" (number, wert), "zeit"
// (time, "HH:MM:SS"), "text" (text, wert), "wahl" (select, Option) oder "druck" (button); null fuer eine andere Domaene oder Art.
export function einstellungDienst(id, art, wert) {
  const d = String(id || "").split(".")[0], e = { entity_id: id };
  if ((art === "an" || art === "aus") && d === "switch") return [d, art === "an" ? "turn_on" : "turn_off", e];
  if (art === "zahl" && d === "number") return [d, "set_value", { ...e, value: wert }];
  if (art === "zeit" && d === "time") return [d, "set_value", { ...e, time: wert }];
  if (art === "text" && d === "text") return [d, "set_value", { ...e, value: wert }];
  if (art === "wahl" && d === "select") return [d, "select_option", { ...e, option: wert }];
  if (art === "druck" && d === "button") return [d, "press", e];
  return null;
}
export const LADEPLAN_WAHL = [{ modus: "sofort", wort: "Sofort", symbol: "ladesaeule" }, { modus: "abfahrt", wort: "Zur Abfahrt", symbol: "uhr" },
  { modus: "nicht", wort: "Gar nicht", symbol: "pause" }];
// So lange nach dem Anstecken steht das Fenster "Wann laden?" hoechstens.
export const LADEFRAGE_MS = 30 * 60000;
// Was FOXcore meldet, solange die Box kurz weg ist (gemessen 22.–24.11.: alle paar Stunden rund 30 s, danach beginnen die Zeitstempel der
// Box neu): dann weiss FOXhome nicht, ob ein Auto steckt, und laesst das Fenster, wie es ist.
const BOX_WEG = new Set(["Nicht verfuegbar", "Unbekannt", "unavailable", "unknown"]);
// Seit wann dieses Geraet die Frage zu einer Transaktion der Box sieht und ob es hier geschlossen wurde: im Speicher des Browsers, damit
// ein Neuladen des iPads die 30 min nicht neu beginnt. Die Transaktion bleibt, solange das Auto steckt, auch ueber die Aussetzer.
const LADEFRAGE_SPEICHER = "foxhome-ladefrage";
export function ladefrageLesen() {
  try {
    const x = JSON.parse(window.localStorage.getItem(LADEFRAGE_SPEICHER) || "null");
    return x && typeof x.tx === "string" && Number.isFinite(x.seit) ? { tx: x.tx, seit: x.seit, zu: x.zu === true } : null;
  } catch (f) {
    return null;
  }
}
export function ladefrageSchreiben(x) {
  try {
    if (x) window.localStorage.setItem(LADEFRAGE_SPEICHER, JSON.stringify(x));
    else window.localStorage.removeItem(LADEFRAGE_SPEICHER);
  } catch (f) {
    // Ohne Speicher (privates Fenster): dann nur im Speicher der Karte.
  }
}
const VORKLIMA_WORT = { aus: "aus", geplant: "geplant", wartet: "wartet", nicht_angesteckt: "nicht angesteckt", laeuft: "läuft", von_hand: "von Hand" };
const VORKLIMA_CHIP = { geplant: "geplant", wartet: "wartet", nicht_angesteckt: "fehler", laeuft: "laeuft", von_hand: "an" };
const VORKLIMA_LANG = {
  wartet: "Die Box ist für die Vorklimatisierung noch nicht frei, zum Beispiel weil gerade von Hand geladen wird.",
  nicht_angesteckt: "Das Auto ist nicht angesteckt: es klimatisiert dann aus dem Akku. Zum Klimatisieren mit Hausstrom vor der Abfahrt anstecken.",
  laeuft: "Die Box ist frei, das Auto klimatisiert mit Strom aus dem Haus.",
  von_hand: "Du hast in FOXcar eingegriffen (Start, Pause oder Nachladen); am Ende pausiert die Box deshalb nicht.",
};
const WOCHE_KURZ = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];
// Die Wochentage als Text: Laeufe ab drei Tagen mit Strich ("Mo–Fr"), sonst einzeln; alle sieben "jeden Tag", keiner "einmal".
export function vorklimaTage(ziffern) {
  const tage = [...new Set(String(ziffern || "").replace(/[^1-7]/g, "").split(""))].map(Number).sort((a, b) => a - b);
  if (!tage.length) return "einmal, danach aus";
  if (tage.length === 7) return "jeden Tag";
  const teile = [];
  for (let i = 0; i < tage.length;) {
    let j = i;
    while (j + 1 < tage.length && tage[j + 1] === tage[j] + 1) j++;
    if (j - i >= 2) teile.push(`${WOCHE_KURZ[tage[i] - 1]}–${WOCHE_KURZ[tage[j] - 1]}`);
    else for (let n = i; n <= j; n++) teile.push(WOCHE_KURZ[tage[n] - 1]);
    i = j + 1;
  }
  return `jede Woche ${teile.join(", ")}`;
}
// "faehrt" gilt nur mit einer Meldung in den letzten 3 min, sonst heisst es ohne Tempo "unterwegs": So steht nach einem Funkloch kein
// altes Tempo da. Seit 0.18.15 3 statt 15 min (Wallbox-Chat 09.11. nach der ersten Fahrt: mit Zuendung kommt alle 1 bis 5 s ein Punkt).
export const TRACKER_FAHRT_MS = 3 * 60000;

// Wo das Auto steht: die Quelle (tracker; meldet er nichts, parkplatz), der Ort (Zuhause, der Name einer Zone oder geparkt, beim
// Tracker in Bewegung unterwegs), seit wann (das Ende der letzten Fahrt aus dem Merkzettel, ohne ihn die letzte Aenderung der Quelle,
// die nach jedem Neustart von HA neu beginnt) und der Ladestand beim Abstellen. Seit 0.18.13 dazu vom Tracker, ob er faehrt (mit einer
// Meldung in TRACKER_FAHRT_MS), sein Tempo (gerundet, nur beim Fahren), die Zeit seiner letzten Meldung (stand) und der km-Stand (km,
// in jeder Quelle, wenn der Sensor eine Zahl hat). null ohne Tracker und Parkplatz; eine Quelle ohne Wert (unknown, unavailable) hat
// keinen Ort. Auf der Anlage gibt es neben home eine Zone "Zuhause".
export function standortLesen(hass, ids = AUTO_STANDORT, jetzt = Date.now()) {
  const st = (id) => (id && hass && hass.states && hass.states[id]) || null;
  const idPark = teilId(hass, ids.parkplatz);  // seit 0.18.83 FOXhomes, seit 0.18.84 ohne Rueckfall auf die Vorlage
  const live = st(ids.tracker), ersatz = st(idPark);
  const tracker = live && !FEHLT.has(String(live.state)) ? live : null;
  const t = tracker || ersatz || live;
  if (!t) return null;
  const quelle = tracker || !ersatz ? "tracker" : "parkplatz";
  const id = quelle === "tracker" ? ids.tracker : idPark, km = reichweiteKm(st(teilId(hass, ids.km)));
  const zustand = String(t.state);
  const zs = quelle === "tracker" ? st(ids.zuendung) : null, zw = zs ? String(zs.state) : "";
  const zuendung = zw === "on" ? true : zw === "off" ? false : null, zuendungUm = zuendung === null ? null : ms(zs.last_changed);
  if (FEHLT.has(zustand)) return { id, quelle, ort: null, kurz: null, um: null, soc: null, faehrt: false, tempo: null, stand: null, km, zuendung, zuendungUm };
  // Seit 0.18.84 (Stufe 5c3) das Attribut parkplatz von FOXhomes sensor.foxcar_fahrt (Woerterbuch, leer None); ein Text wie bis 0.18.83 als JSON.
  const m = ids.merkzettel ? st(teilId(hass, ids.merkzettel)) : null;
  let mz = m && m.attributes ? m.attributes.parkplatz : null;
  if (typeof mz === "string") {
    try {
      mz = FEHLT.has(mz) ? null : JSON.parse(mz);
    } catch (_f) {
      mz = null;
    }
  }
  if (!mz || typeof mz !== "object" || Array.isArray(mz)) mz = null;
  const ende = mz ? ms(mz.e) : null;
  // -1 heisst im Merkzettel wie ueberall im Fahrtenbuch unbekannt (seit 0.18.15, 09.11.).
  const soc = mz && typeof mz.s === "number" && Number.isFinite(mz.s) && mz.s >= 0 ? mz.s : null;
  const bewegt = quelle === "tracker" && String((st(ids.faehrt) || {}).state) === "on";
  const stand = quelle === "tracker" ? Math.max(ms(t.last_reported) || 0, ms(t.last_updated) || 0) || null : null;
  const faehrt = bewegt && stand !== null && jetzt - stand < TRACKER_FAHRT_MS && zuendung !== false;
  const v = faehrt ? rohZahl((st(ids.tempo) || {}).state) : null;
  // Seit 0.18.15 (09.11.): ausserhalb einer Zone im Stand der Ort aus dem Merkzettel ("Strasse Hausnummer, Ort" vom iPhone, geschrieben bei
  // "Zuendung aus"; "unbekannter Ort", wenn das iPhone nicht frisch oder weit weg war), kurz nur die Strasse. Nur wenn die Fahrt endete,
  // nachdem die Quelle in ihren Zustand kam (eine Minute Spiel): Sonst ist es der Ort einer frueheren Fahrt, etwa "Zuhause", waehrend
  // das Auto laengst woanders ist. Nach einem Neustart von HA beginnt last_changed neu, dann bis zur naechsten Fahrt "geparkt".
  const frisch = ende !== null && ende >= (ms(t.last_changed) || 0) - 60000;
  const strasse = frisch && typeof mz.o === "string" && mz.o.trim() && mz.o.trim() !== "unbekannter Ort" ? mz.o.trim() : null;
  const ort = zustand === "home" || zustand === "Zuhause" ? "Zuhause" : zustand === "not_home" ? (bewegt ? "unterwegs" : strasse || "geparkt") : zustand;
  const kurz = zustand === "not_home" && !bewegt && strasse ? strasse.split(",")[0].trim() || strasse : ort;
  return { id, quelle, ort, kurz, um: ende !== null ? ende : ms(t.last_changed), soc, faehrt, tempo: v !== null && v >= 0 ? Math.round(v) : null, stand, km,
    zuendung, zuendungUm };
}

// Was Kopfzeile und Kachel vom Auto sagen (seit 0.18.15): faehrt es, "fährt · 48 km/h"; steht es mit Zuendung, "<Ort> · Zündung an";
// sonst der kurze Ort (die Zone, ausserhalb die Strasse vom Abstellen, sonst geparkt oder unterwegs).
export function standortText(s) {
  if (s.faehrt) return s.tempo !== null ? `fährt · ${s.tempo} km/h` : "fährt";
  const ort = s.kurz || s.ort;
  return s.zuendung ? `${ort || "Auto"} · Zündung an` : ort;
}

// Das Bild des Autos auf der Karte im Fenster Standort (seit 0.18.18, 10.11.: das Logo der Marke statt der Anfangsbuchstaben).
// HAs Karte zeigt ein Geraet mit
// entity_picture als Bild statt der Anfangsbuchstaben (zwei Buchstaben fuer den Tracker), wie bei Personen das Profilbild. FOXhome gibt nur seiner
// Karte das Logo der Marke aus dem Iconpaket (bis 0.18.85 fest in HA_ICON, seit 0.18.86 auto_icon), kupfern auf dunklem Kreis; HA selbst bleibt, wie es ist. markerBild baut
// das Bild aus dem Pfad des Pakets, ohne Pfad keins.
export function markerBild(pfad, viewBox = "0 0 24 24") {
  if (typeof pfad !== "string" || !pfad) return null;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 36"><circle cx="18" cy="18" r="18" fill="#141a26"/>`
    + `<svg x="7" y="7" width="22" height="22" viewBox="${viewBox || "0 0 24 24"}"><path fill="#c9966a" d="${pfad}"/></svg></svg>`;
  return `data:image/svg+xml,${encodeURIComponent(svg)}`;
}
// Das Logo aus dem Paket, je Icon einmal gefragt (seit 0.18.86 das Icon aus der Konfiguration, auto_icon; ohne es kein Bild, bis 0.18.85 die
// Marke des Betreibers): bild undefined heisst noch nicht (das Paket meldet sich erst neben der Karte an, dann fragt das naechste Zeichnen),
// null noch unterwegs; danach() zeichnet neu, sobald es da ist. Kommt kein Pfad oder ein Fehler, fragt die Karte fruehestens nach einer
// Minute wieder.
const MARKER_BILDER = new Map();
function markeMarker(icon, danach) {
  if (typeof icon !== "string" || !ICON_FORM.test(icon)) return null;
  let e = MARKER_BILDER.get(icon);
  if (!e) {
    e = { bild: undefined, wieder: 0 };
    MARKER_BILDER.set(icon, e);
  }
  if (e.bild !== undefined) return e.bild;
  if (Date.now() < e.wieder) return null;
  const [praefix, name] = icon.split(":");
  const w = typeof window !== "undefined" ? window : {};
  const paket = (w.customIcons && w.customIcons[praefix]) || null, alt = w.customIconsets ? w.customIconsets[praefix] : null;
  const frage = paket && typeof paket.getIcon === "function" ? paket.getIcon(name) : typeof alt === "function" ? alt(name) : null;
  if (!frage) return null;
  e.bild = null;
  const spaeter = () => { e.bild = undefined; e.wieder = Date.now() + 60000; };
  Promise.resolve(frage).then((x) => {
    const bild = markerBild(x && x.path, x && x.viewBox);
    if (!bild) return spaeter();
    e.bild = bild;
    if (danach) danach();
  }, spaeter);
  return null;
}
// Fuer den Pruefstand: die gemerkten Logos vergessen, damit die Karte ein anderes Paket fragt.
export function markerVergessen() {
  MARKER_BILDER.clear();
}
// Zustaende mit dem Bild fuer die Karte, als Kopie: HAs Zustaende und die anderen Geraete bleiben, wie sie sind.
export function mitMarker(states, id, bild) {
  if (!bild || !states || !id || !states[id]) return states;
  const z = states[id];
  return { ...states, [id]: { ...z, attributes: { ...(z.attributes || {}), entity_picture: bild } } };
}

// Die Karte im Bild der Seite FOXcar (seit 0.18.19, _heldKarte): Kacheln zu 256 px auf Zoomstufe 16 wie die Karte im Fenster. Die Mitte
// des Ausschnitts steht 50 px links der Mitte des Bildes, 64 px unter seinem oberen Rand; Kacheln liegen von 600 px links bis 600 px
// rechts der Mitte (so weit reicht die Karte hoechstens, siehe CSS .kbild) und von 64 px darueber bis 84 px darunter (dort ist sie
// ausgeblendet). Das Auto darf 120 px seitlich und 36 px nach oben oder unten von der Mitte wandern, dann rueckt der Ausschnitt nach.
export const HELDKARTE = { zoom: 16, kachel: 256, links: 600, rechts: 600, oben: 64, unten: 84, ruhe_x: 120, ruhe_y: 36 };
// Im Bild der Uebersicht (seit 0.18.32, sobald die Spalte 520 px breit ist: an der Wand und am Mac). Seit 0.18.33 deckender, hoeher und
// weiter zur Mitte (CSS .fh.spalte .heldkarte): Kacheln bis 200 px links und rechts und 120 px ueber und unter der Mitte (die Ellipse ist
// 190 x 110 px), hoechstens sechs; das Auto darf 90 px seitlich und 40 px nach oben oder unten wandern, dann rueckt der Ausschnitt nach.
export const HELDKARTE_SPALTE = { zoom: 16, kachel: 256, links: 200, rechts: 200, oben: 120, unten: 120, ruhe_x: 90, ruhe_y: 40 };
// An der Wand aus zwei iPads (seit 0.18.29): sichtbar ist eine Ellipse von 175 x 108 px um die Mitte (oben endet das Bild 92 px darueber),
// also Kacheln bis 180 px seitlich, 96 px darueber und 112 px darunter (hoechstens sechs); das Auto darf 90 px seitlich und 40 px nach oben
// oder unten wandern, dann rueckt der Ausschnitt nach.
export const HELDKARTE_WAND = { zoom: 16, kachel: 256, links: 180, rechts: 180, oben: 96, unten: 112, ruhe_x: 90, ruhe_y: 40 };
// Wo ein Ort auf der Weltkarte einer Zoomstufe liegt, in Bildpunkten (Web-Mercator wie OpenStreetMap); ausserhalb null.
export function weltPunkt(lat, lon, zoom) {
  if (![lat, lon, zoom].every((v) => typeof v === "number" && Number.isFinite(v)) || Math.abs(lat) > 85.0511 || Math.abs(lon) > 180) return null;
  const n = 256 * 2 ** zoom, phi = (lat * Math.PI) / 180;
  return { x: ((lon + 180) / 360) * n, y: ((1 - Math.log(Math.tan(phi) + 1 / Math.cos(phi)) / Math.PI) / 2) * n };
}
// Der Ausschnitt: die Mitte (die alte, solange das Auto nah genug ist), die Kacheln mit ihrer Lage zur Mitte und die Lage des Autos.
export function heldKarteLage(lat, lon, mitte, g = HELDKARTE) {
  const p = weltPunkt(lat, lon, g.zoom);
  if (!p) return null;
  const m = mitte && Math.abs(p.x - mitte.x) <= g.ruhe_x && Math.abs(p.y - mitte.y) <= g.ruhe_y ? mitte : { x: p.x, y: p.y };
  const k = g.kachel, n = 2 ** g.zoom, kacheln = [];
  for (let ty = Math.floor((m.y - g.oben) / k); ty <= Math.floor((m.y + g.unten) / k); ty++) {
    if (ty < 0 || ty >= n) continue;
    for (let tx = Math.floor((m.x - g.links) / k); tx <= Math.floor((m.x + g.rechts) / k); tx++)
      kacheln.push({ x: ((tx % n) + n) % n, y: ty, links: Math.round(tx * k - m.x), oben: Math.round(ty * k - m.y) });
  }
  return { mitte: m, kacheln, marke: { links: Math.round(p.x - m.x), oben: Math.round(p.y - m.y) } };
}
// Eine Kachel aus HAs Kachelzugang (Frontend 20261028.4, base-layer.ts: RASTER_TILE_URL), mit dem Schluessel aus map_tiles/access_token.
export function kachelAdresse(zoom, x, y, schluessel) {
  return `/api/map_tiles/raster/${zoom}/${x}/${y}.png?token=${encodeURIComponent(schluessel)}`;
}

// Die Karte im Fenster Standort: HAs eigene Karten-Karte (hui-map-card) mit dem Tracker, dunkel, auf Strassenhoehe, ohne Spur.
export const standortKarte = (id) => ({ type: "map", entities: [{ entity: id }], default_zoom: 16, theme_mode: "dark", hours_to_show: 0 });

// Eine Fahrt aus einem Termin (Format fmt=1 des Wallbox-Chats, 03.11.): die letzte Zeile der Beschreibung beginnt mit "Daten: ",
// danach Schluessel=Wert durch ";" getrennt, Punkt als Dezimaltrenner; -1 heisst unbekannt, kwh und verbrauch leer auch.
// Unbekannte Schluessel zaehlen nicht, neue kommen nur hinten dazu. kWh und Verbrauch stehen fertig in der Zeile und werden nicht
// nachgerechnet (Wallbox-Chat: "Dann passt die Anzeige zum Termintext, auch wenn sich der Akkuwert später ändert"). Der Zielort
// steht im Termin (location), der Startort in der Zeile "Start: <Ort>, HH:MM Uhr". Ohne Daten-Zeile keine Fahrt. Seit 0.18.20 auch
// k0 und k1, der km-Stand am Beginn und am Ende (ganze km), fuer das Jahr ab der Uebernahme (Abschnitt VERBRAUCH AB WALLBOX).
export function fahrt(termin) {
  const zeilen = String((termin && termin.description) || "").split("\n").map((z) => z.trim());
  const daten = [...zeilen].reverse().find((z) => z.startsWith("Daten: "));
  if (!daten) return null;
  const w = {};
  for (const teil of daten.slice(7).split(";")) {
    const i = teil.indexOf("=");
    if (i > 0) w[teil.slice(0, i).trim()] = teil.slice(i + 1).trim();
  }
  const zahl = (x) => { const v = x === undefined || x === "" ? NaN : Number(x); return Number.isFinite(v) && v !== -1 ? v : null; };
  const beginn = ms(w.b);
  if (beginn === null) return null;
  const start = zeilen.find((z) => z.startsWith("Start: "));
  const ziel = zeilen.find((z) => z.startsWith("Ziel: "));
  const ort = (z) => (z ? z.slice(z.indexOf(": ") + 2).replace(/,\s*\d{1,2}:\d{2}\s*Uhr$/, "").trim() || null : null);
  return { beginn, ende: ms(w.e), km: zahl(w.km), kmGenau: zahl(w.km_genau), kwh: zahl(w.kwh), verbrauch: zahl(w.verbrauch), s0: zahl(w.s0),
    s1: zahl(w.s1), k0: zahl(w.k0), k1: zahl(w.k1), von: ort(start), nach: (termin.location && String(termin.location).trim()) || ort(ziel),
    art: String(w.art || "fahrt").toLowerCase(), aktiv: zahl(w.aktiv_min) };
}
// Seit 0.18.46 die Art eines Eintrags (Wallbox-Chat 24.11.: art hinten in der Daten-Zeile, bei Fahrten fehlt es; FOXhome bestaetigte das
// Format): Fahrt (ohne art oder art=fahrt) oder Standklimatisierung (Heizen oder Kuehlen aus dem Akku im Stand, ein eigener Eintrag; die
// Fahrt danach beginnt mit dessen Ladestand am Ende), angekuendigt als art=standheizen, fuer "Klimatisierung" auch
// art=standklima. Andere Arten zeigt FOXcar nicht.
export const istFahrt = (x) => Boolean(x) && x.art === "fahrt";
export const istStandklima = (x) => Boolean(x) && (x.art === "standklima" || x.art === "standheizen");
// Seit 0.18.47 der Standverbrauch (Wallbox-Chat 24.11.: jede Standzeit zwischen zwei Fahrten ohne Klimatisierung, art=standverbrauch).
// In die Kosten geht er ein, denn er wird wieder nachgeladen: er zaehlt in
// "ab Wallbox" mit (wie jeder Verlust im Stand) und ist kein Messpunkt; eine eigene Zeile erst ab STANDVERBRAUCH_AB_KWH (unter 5 kWh
// nicht noetig; Konfiguration standverbrauch_ab_kwh).
export const istStandverbrauch = (x) => Boolean(x) && x.art === "standverbrauch";
export const istStandzeit = (x) => istStandklima(x) || istStandverbrauch(x);
export const STANDVERBRAUCH_AB_KWH = 5;
// Die Standklimatisierung ganz zwischen zwei Zeitpunkten: Punkte, in kWh der Box (wie korr bei ab Wallbox: Punkte durch punkte_je_kwh),
// kWh aus dem Akku (wie im Termin), Anzahl.
export function standklimaBox(eintraege, von, bis, punkteJeKwh) {
  let punkte = 0, kwhAkku = 0, n = 0;
  for (const x of eintraege || []) {
    if (!istStandklima(x) || x.ende === null || x.beginn < von || x.ende > bis || x.s0 === null || x.s1 === null || !(x.s0 > x.s1)) continue;
    punkte += x.s0 - x.s1;
    kwhAkku += x.kwh || 0;
    n++;
  }
  return { punkte, box: punkte / punkteJeKwh, kwhAkku, n };
}

// Die genauen km einer Fahrt (seit 0.18.14; Wallbox-Chat 09.11.: in der Daten-Zeile hinten km_genau, die Strecke vom Tracker in km mit
// Punkt, leer bei Fahrten ohne Tracker; k0, k1 und km bleiben ganze km): km_genau, wenn die
// Zeile ihn hat, sonst km. Bei Kurzstrecken machen ganze km bis zu 20 % aus.
export const fahrtKm = (f) => (f.kmGenau !== null && f.kmGenau !== undefined ? f.kmGenau : f.km);

// Die Strecke einer beendeten Fahrt im Merkzettel (seit 0.18.14): der km-Stand des Trackers am Ende minus am Beginn (kg1 - kg0, mit
// Nachkomma; Wallbox-Chat 09.11.); ohne beide oder rueckwaerts null. Der Merkzettel wartet dann nur noch auf den Ladestand.
export function merkzettelKm(m) {
  const a = m ? rohZahl(m.kg0) : null, b = m ? rohZahl(m.kg1) : null;
  return a !== null && b !== null && a >= 0 && b >= a ? b - a : null;
}

// Seit 0.20.2 (16.12.2026, Betreiber: „Ja kann auf eu werte gestellt werden“) rechnet FOXhome die Strecke einer Fahrt am EU-Wert: Tracker-km
// mal dem Faktor, den es aus den EU-Werten im Stand lernt (Attribut km_faktor an FOXcar Fahrt; kern/fahrtenbuch.km_faktor, 0,9 bis 1,2).
// Die wartende Fahrt zeigt ihre Strecke ebenso, damit die Zahl nicht springt, wenn sie ins Fahrtenbuch kommt. Nur eine Zahl in den
// Grenzen gilt (wie im Kern); sonst, und solange FOXhome noch keinen Faktor kennt, die km des Trackers wie bisher.
export const KM_FAKTOR_GRENZEN = [0.9, 1.2];
export function kmFaktor(x) {
  return Number.isFinite(x) && x >= KM_FAKTOR_GRENZEN[0] && x <= KM_FAKTOR_GRENZEN[1] ? x : null;
}
export function merkzettelKmEu(m, faktor) {
  const km = merkzettelKm(m), f = kmFaktor(faktor);
  return km === null || f === null ? km : km * f;
}

// Der Verbrauch der letzten 30 Tage (Wallbox-Chat, 03.11.): Summe kWh durch Summe km mal 100, nicht das Mittel der Einzelwerte,
// damit Kurzstrecken nicht so viel zaehlen wie lange Fahrten; nur Fahrten mit km > 0 und kWh > 0, in beiden Summen. Je Fahrt liegt
// der Wert grob daneben (ganze km, der Ladestand springt bis 0,2 Punkte, Tibber schneidet ab: bei 5 km bis 40 %, bei 40 km 5 %),
// ueber viele Fahrten heben sich die Fehler weitgehend auf. Seit 0.18.14 mit den genauen km, wo es sie gibt (fahrtKm); km ist dann
// keine ganze Zahl mehr.
export function verbrauch30(fahrten) {
  const gilt = fahrten.filter((f) => fahrtKm(f) !== null && fahrtKm(f) > 0 && f.kwh !== null && f.kwh > 0);
  const km = gilt.reduce((a, f) => a + fahrtKm(f), 0), kwh = gilt.reduce((a, f) => a + f.kwh, 0);
  return { fahrten: gilt.length, alle: fahrten.length, km, kwh, wert: km > 0 ? (kwh / km) * 100 : null };
}

// Ein Merkzettel des Fahrtenbuchs: seit 0.18.84 (Stufe 5c3) ein Attribut von FOXhomes sensor.foxcar_fahrt (Woerterbuch, leer None), bis 0.18.83
// JSON im Zustand eines input_text; ein Text wird weiter als JSON gelesen. Leer, unknown, kein JSON oder ohne Beginn (b) heisst keiner.
export function merkzettel(wert) {
  let j = wert;
  if (typeof j === "string") {
    if (!j || FEHLT.has(j)) return null;
    try {
      j = JSON.parse(j);
    } catch (_) {
      return null;
    }
  }
  return j && typeof j === "object" && !Array.isArray(j) && ms(j.b) !== null ? j : null;
}

// --- VERBRAUCH AB WALLBOX (seit 0.18.20) --------------------------------------------------------------------------------------
// Seit 11.11. gross im Fahrtenbuch der Verbrauch ab Wallbox, also der Strom aus
// der Box je gefahrenem km mit Ladeverlust und Stand, der aus dem Akku (verbrauch30) nur klein als "davon Fahrt"; "je 100 km" der Kosten
// ebenso; oben die km aller Fahrten; nur Gemessenes; das Jahr 2026 nach einer
// eigenen Rechnung (das Auto kam am 28.10. voll, mit hoechstens 20 bis 30 km;
// ab 20 km eine Zahl, unter 50 km mit "≈" und blass, darunter ein Strich).
// Gerechnet wird kWh durch km: was der Zaehler der Wallbox zwischen zwei Messpunkten zaehlte, dazu der Ladestand am ersten minus am
// zweiten Punkt in kWh der Box (Punkte durch punkte_je_kwh), geteilt durch die km der Fahrten dazwischen. Die Punkte liegen an Fahrten,
// nur dort misst das Fahrtenbuch den Ladestand: an der Grenze eines Zeitraums das Ende der letzten Fahrt davor (grenzPunkt). Zwei
// Zeitraeume nebeneinander teilen sich ihren Punkt, ihre Summen gehen ohne Rest auf. Am Ende des laufenden Zeitraums gilt der Anker
// (der letzte echte Ladestand, AUTO_SCHAETZUNG), wenn er juenger ist als die letzte Fahrt und als die letzte Aenderung des Zaehlers
// und keine Fahrt laeuft oder wartet; sonst der letzte Punkt an einer Fahrt.
// punkte_je_kwh fest 1,152 (88,7 % von der Box in den Akku; im November gemessen 87 bis 90 %), nicht der Helfer des Wallbox-Chats
// (input_number.<auto>_punkte_je_kwh): Der folgt der letzten Ladeleistung und verschoebe vergangene Wochen nachtraeglich (Wallbox-Chat
// 11.11.: die Woche 09.–15.11. nach einer einphasigen Ladung von 32,8 auf 31,7). uebernahme: der erste Punkt im Jahr, in dem das Auto
// kam (Tag, Ladestand, km-Stand, Zaehler ab Mitternacht des Tages); die km des Jahres sind dann der km-Stand am Ende minus der bei der
// Uebernahme. null schaltet sie ab. Die Konfiguration ersetzt die Werte (ab_wallbox: {...}).
// Seit 0.18.86 (Stufe 5e) ohne die Werte des Betreibers (bis 0.18.85 punkte_je_kwh 1,152 und seine Uebernahme): punkte_je_kwh aus der
// Konfiguration, sonst aus der Akkugroesse von FOXcar (AKKU_NETTO: 100 Punkte je Akku, mal LADEVERLUST fuer den Weg von der Box in den
// Akku), ohne beides null (dann rechnet ab Wallbox nicht); uebernahme nur aus der Konfiguration.
export const AUTO_AB_WALLBOX = { punkte_je_kwh: null, ab_km: 20, grob_km: 50, uebernahme: null };
export const AKKU_NETTO = "number.foxcar_akku_netto";
export const LADEVERLUST = 0.9;
const STUNDE_MS = 3600000;

export function abWallboxKonfig(config, akkuNetto = null) {
  const k = { ...AUTO_AB_WALLBOX, ...((config && config.ab_wallbox) || {}) };
  const p = rohZahl(k.punkte_je_kwh), a = rohZahl(akkuNetto);
  return { ...k, punkte_je_kwh: p !== null && p > 0 ? p : a !== null && a > 0 ? (100 / a) * LADEVERLUST : null, ab_km: rohZahl(k.ab_km) ?? AUTO_AB_WALLBOX.ab_km,
    grob_km: rohZahl(k.grob_km) ?? AUTO_AB_WALLBOX.grob_km };
}

// Der Messpunkt an einer Zeitgrenze t (ms): das Ende der letzten Fahrt, die vor t beginnt, mit ihrem Ladestand dort; ohne ihn (oder
// ohne Ende) der Beginn der naechsten mit dem Ladestand dort; ohne Fahrt vor t der Beginn der ersten (erste). fahrten aufsteigend nach
// Beginn. Dazu der km-Stand am Punkt (k1 am Ende, k0 am Beginn), die Fahrt dort, die davor und die danach (fuer zaehlerMarke). null
// ohne Messwert.
export function grenzPunkt(fahrten, t) {
  let i = -1;
  while (i + 1 < fahrten.length && fahrten[i + 1].beginn < t) i++;
  const punkt = (j, amEnde) => {
    const x = fahrten[j], km = amEnde ? x.k1 : x.k0;
    return { ts: amEnde ? x.ende : x.beginn, soc: amEnde ? x.s1 : x.s0, km: km === undefined ? null : km, fahrt: x, vor: fahrten[j - 1] || null,
      nach: fahrten[j + 1] || null, amEnde, erste: i < 0 };
  };
  if (i >= 0 && fahrten[i].s1 !== null && fahrten[i].ende !== null) return punkt(i, true);
  return i + 1 < fahrten.length && fahrten[i + 1].s0 !== null ? punkt(i + 1, false) : null;
}

// Der Punkt der Uebernahme (AUTO_AB_WALLBOX.uebernahme) in Ortszeit, mit fester Marke fuer den Zaehler (Mitternacht des Tages);
// null ohne Tag im Format JJJJ-MM-TT oder ohne Ladestand.
export function uebernahmePunkt(u, zone) {
  const m = u && /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(u.tag || ""));
  const soc = m ? rohZahl(u.soc) : null;
  if (soc === null) return null;
  const ts = lokaleMitternacht(zone, Number(m[1]), Number(m[2]), Number(m[3])).getTime();
  return { ts, soc, km: rohZahl(u.km), marke: ts, uebernahme: true };
}

// Die Punkte eines Zeitraums [t0, t1): a an der Grenze t0 (oder die Uebernahme), b der Anker (jetzt, wenn er gilt) oder die Grenze t1;
// am offenen Ende des laufenden Zeitraums ohne beides der Beginn der juengsten Fahrt (deren Ladestand am Ende fehlt), die dann nicht
// mitzaehlt. km: die km der Fahrten im Zeitraum vor b, mit der Uebernahme der km-Stand an b minus ihrer. drin: alle Fahrten im Zeitraum.
export function abWallboxPunkte(fahrten, t0, t1, { jetzt = null, uebernahme = null, offen = false } = {}) {
  const drin = fahrten.filter((x) => x.beginn >= t0 && x.beginn < t1);
  let b = jetzt || grenzPunkt(fahrten, t1);
  if (!b && offen) {
    let i = -1;
    while (i + 1 < fahrten.length && fahrten[i + 1].beginn < t1) i++;
    const x = fahrten[i];
    if (x && x.s0 !== null) b = { ts: x.beginn, soc: x.s0, km: x.k0 === undefined ? null : x.k0, fahrt: x, vor: fahrten[i - 1] || null, nach: null, amEnde: false };
  }
  const a = uebernahme || grenzPunkt(fahrten, t0);
  const km = uebernahme ? (b && b.km !== null && uebernahme.km !== null ? b.km - uebernahme.km : null)
    : drin.filter((x) => !b || x.beginn < b.ts).reduce((s, x) => s + (fahrtKm(x) || 0), 0);
  return { drin, a, b, km };
}

// Die volle Stunde, an der der Zaehler der Wallbox so stand wie am Messpunkt p, aus der Stundenstatistik (Laden und Fahren schliessen
// sich aus). z: stunden (Map Beginn der Stunde -> kWh, null ein Sprung), jung (Ende der juengsten Zeile), seit (letzte Aenderung des
// Zaehlers in HA). In einer Stunde ohne Zaehlen deren Anfang; liegt in der Fahrt am Punkt eine volle Stunde, diese; sonst sagt der
// Ladestand, ob in der Stunde vor oder nach der Fahrt geladen wurde: mehr als ein Punkt mehr seit der Fahrt davor heisst davor, also das
// Ende der Stunde, sonst ihr Anfang; ohne die Fahrt davor umgekehrt nach der Fahrt danach. Am 11.11. an allen Grenzen vom 03. bis 11.11.
// gleich dem vollen Verlauf. In der laufenden Stunde (noch ohne Zeile) ihr Anfang, wenn der Zaehler seither nicht zaehlte, "jetzt",
// wenn er nur vor dem Punkt zaehlte. Der Anker ist "jetzt", die Uebernahme hat ihre Marke. null, wenn nichts entscheidet.
export function zaehlerMarke(p, z) {
  if (p.marke !== undefined) return p.marke;
  if (p.jetzt) return "jetzt";
  const h = Math.floor(p.ts / STUNDE_MS) * STUNDE_MS;
  if (h >= z.jung) {
    if (h !== z.jung || z.seit === null || z.seit === undefined) return null;
    return z.seit < h ? h : z.seit <= p.ts ? "jetzt" : null;
  }
  const c = z.stunden.get(h);
  if (c === undefined || c === null) return null;
  if (Math.abs(c) < 0.005) return h;
  const x = p.fahrt, voll = Math.floor(x.beginn / STUNDE_MS) * STUNDE_MS + STUNDE_MS;
  if (x.ende !== null && voll <= x.ende) return voll;
  const vor = p.vor && p.vor.s1 !== null && x.s0 !== null ? x.s0 - p.vor.s1 > 1 : null;
  if (vor !== null) return vor ? h + STUNDE_MS : h;
  const nach = p.nach && p.nach.s0 !== null && x.s1 !== null ? p.nach.s0 - x.s1 > 1 : null;
  return nach === null ? null : nach ? h : h + STUNDE_MS;
}

// Was der Zaehler der Wallbox von der vollen Stunde m0 bis m1 zaehlte: die Stunden aus z.stunden, soweit gelesen (z.gelesen: Liste von
// [von, bis)), dazwischen die ganzen Ortstage [z.t1, z.t2) aus z.tage (Map Beginn -> kWh). Eine Stunde oder ein Tag ohne Zeile zaehlt 0
// (HA lief nicht, die naechste Zeile traegt es nach). null, wenn eine Stunde nicht gelesen ist, ein Sprung darin liegt oder m1 vor m0.
export function zaehlerSumme(m0, m1, z) {
  if (!(m1 >= m0)) return null;
  const mitTagen = Boolean(z.tage) && z.t1 !== null && z.t2 !== null && m0 <= z.t1 && z.t1 < z.t2 && z.t2 <= m1;
  let s = 0;
  const stunden = (von, bis) => {
    for (let h = von; h < bis; h += STUNDE_MS) {
      const c = z.stunden.get(h);
      if (c === null || !z.gelesen.some(([a, b]) => h >= a && h < b)) return false;
      s += c || 0;
    }
    return true;
  };
  if (!stunden(m0, mitTagen ? z.t1 : m1)) return null;
  if (mitTagen) {
    for (const [t, c] of z.tage) {
      if (t < z.t1 || t >= z.t2) continue;
      if (c === null) return null;
      s += c || 0;
    }
    if (!stunden(z.t2, m1)) return null;
  }
  return s;
}

// Der Verbrauch ab Wallbox aus den Punkten (abWallboxPunkte) und den Zeilen des Zaehlers (z wie bei zaehlerMarke und zaehlerSumme, dazu
// plus: was der Zaehler seit der juengsten Zeile zaehlte): geladen (kWh), korr (Ladestand am Anfang minus am Ende, in kWh der Box),
// energie = geladen + korr, wert in kWh/100 km. null, wenn eine Marke, die Summe oder das Plus fehlt.
export function abWallboxWert(p, z, punkteJeKwh) {
  const ma = zaehlerMarke(p.a, z), mb = zaehlerMarke(p.b, z);
  if (ma === null || mb === null) return null;
  const [t0, p0] = ma === "jetzt" ? [z.jung, z.plus] : [ma, 0], [t1, p1] = mb === "jetzt" ? [z.jung, z.plus] : [mb, 0];
  if (p0 === null || p1 === null || p0 === undefined || p1 === undefined) return null;
  const summe = zaehlerSumme(t0, t1, z);
  if (summe === null) return null;
  const geladen = summe + p1 - p0, korr = (p.a.soc - p.b.soc) / punkteJeKwh, energie = geladen + korr;
  return { geladen, korr, energie, wert: p.km > 0 ? (energie / p.km) * 100 : null, ma, mb };
}

// Die km einer Reihe von Fahrten zum Zeigen: die Summe der bekannten, gerundet; ohne eine bekannte "? km".
export function kmText(fahrten) {
  const da = fahrten.filter((x) => fahrtKm(x) !== null);
  return da.length ? `${Math.round(da.reduce((s, x) => s + fahrtKm(x), 0))} km` : "? km";
}

// Die Kurve des Ladestands: die Schaetzung als Linie (ein Wert gilt bis zum naechsten, wie HA ihn haelt; ein Wert ohne Zahl ist
// eine Luecke), darunter leicht gefuellt; die echten Werte von App und Tibber als Punkte, das Ladeziel gestrichelt. von und bis
// in ms, Werte in Prozent. Die Linie zeichnet ein SVG ohne festes Seitenverhaeltnis, Punkte und Beschriftung stehen als HTML
// darueber, damit sie rund und lesbar bleiben. Exportiert (seit 0.18.43) fuer die Pruefung der Luecken im Pruefstand.
export function ladestandKurve({ linie, app = [], tibber = [], von, bis, ziel = null, zone, hoehe = 110 }) {
  const x = (t) => ((Math.min(Math.max(t, von), bis) - von) / (bis - von)) * 1000;
  const y = (v) => 100 - Math.min(Math.max(v, 0), 100);
  // Ein Stueck endet am Zeitpunkt des Werts ohne Zahl, der es beendet, nicht an seinem letzten Wert; nur ein offenes Stueck reicht
  // bis jetzt (seit 0.18.43; 23.11.: im Bild fehlte die Linie von 07:34 bis 10:42, obwohl HA
  // 70,2 % hielt, denn beim Neuladen der Vorlage stand um 10:42:23 nur einen Augenblick unavailable).
  // Eine echte Luecke bleibt eine, ab ihrem Beginn.
  const stuecke = [];
  let jetzt = null;
  for (const p of linie) {
    if (p.ts > bis) break;
    if (p.v === null) {
      if (jetzt) jetzt.ende = x(p.ts);
      jetzt = null;
      continue;
    }
    if (!jetzt) stuecke.push((jetzt = []));
    jetzt.push([x(p.ts), y(p.v)]);
  }
  const pfade = stuecke.map((s) => {
    const ende = s.ende === undefined ? 1000 : s.ende;
    const d = s.map(([px, py], j) => (j ? `H${px.toFixed(1)}V${py.toFixed(1)}` : `M${px.toFixed(1)} ${py.toFixed(1)}`)).join("") + `H${ende.toFixed(1)}`;
    return `<path class="flaeche" d="${d}V100H${s[0][0].toFixed(1)}Z"/><path class="linie" d="${d}"/>`;
  }).join("");
  const punkte = (liste, art) => liste.filter((p) => p.v !== null && p.v > 0 && p.ts >= von && p.ts <= bis)
    .map((p) => `<i class="kpunkt ${art}" style="left:${(x(p.ts) / 10).toFixed(2)}%;top:${y(p.v).toFixed(2)}%" title="${schutz(`${art === "app" ? "App" : "Tibber"} ${zeitText(zone, p.ts, false)}: ${komma(p.plus ? p.roh : p.v, 1)} %${p.plus ? ` plus ${komma(p.plus, 1)} Versatz` : ""}`)}"></i>`).join("");
  const stufen = [0, 25, 50, 75, 100];
  const marken = [];
  for (let t = Math.ceil(von / 3600000) * 3600000; t <= bis; t += 3600000) {
    const h = zeitteile(zone, new Date(t)).hour;
    if (h % 6 === 0) marken.push(`<span style="left:${(x(t) / 10).toFixed(2)}%">${zwei(h)}</span>`);
  }
  const zl = ziel !== null && ziel > 0 && ziel <= 100 ? `<i class="kziel" style="top:${y(ziel).toFixed(2)}%"><span>Ziel ${Math.round(ziel)} %</span></i>` : "";
  return `<div class="dia kurve" style="--h:${hoehe}px"><div class="y">${stufen.map((v) => `<span style="bottom:${v}%">${v}</span>`).join("")}</div>
    <div class="feld"><div class="gitter">${stufen.map((v) => `<i style="bottom:${v}%"></i>`).join("")}</div>
      <svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true">${pfade}</svg>${zl}${punkte(app, "app")}${punkte(tibber, "tibber")}</div>
    <div></div><div class="x frei">${marken.join("")}</div></div>`;
}

// Die Punkte der App in der Kurve auf der Skala des Displays (seit 0.18.44; 23.11.):
// je Punkt plus der Versatz, der zu seiner Zeit galt (bis 5 s danach: die Helfer setzen Anker und Versatz im selben
// Lauf, Millisekunden nach dem Wert der App). Nur solange die Schaetzung auf der Skala des Displays rechnete, der Helfer der Quelle also
// eines seiner Woerter trug (seit 23.11. 19:59); davor lag auch die Linie auf der Skala der App. app, versatz: zeitreihe, quelle: wechsel.
// roh behaelt den Wert der App, plus den Versatz.
export function appPunkteAufDisplay(app, versatz, quelle) {
  const bei = (reihe, t) => { let w = null; for (const p of reihe) { if (p.ts > t) break; w = p; } return w; };
  const zahlen = versatz.filter((p) => p.v !== null);
  return app.map((p) => {
    const q = bei(quelle, p.ts + 5000), v = bei(zahlen, p.ts + 5000);
    const plus = p.v !== null && q && ANKER_QUELLEN.includes(q.zustand) && v ? v.v : 0;
    return plus ? { ...p, v: p.v + plus, roh: p.v, plus } : p;
  });
}

// Die Stufen der Ladeleistung: ganze Ampere von 6 bis 16 je Phase. Die Box rechnet Watt mit 230 V in Ampere um und pausiert unter
// 6 A (gemessen 29.10.2026: einphasig laedt 1380 W, 1370 W nicht, 1310 W auch nicht). FOXcores Boden ist seit dem Umbau genau
// 1-phasig 6 A, 1380 W, in jeder Phasenwahl; daraus kommen die Watt je Ampere und Phase (min/6 = 230 W), dreiphasig das
// Dreifache, gedeckelt an FOXcores Deckel (11 000 W, das Maximum der Box): 1-phasig 1,38-3,68 kW, 3-phasig 4,14-11 kW. Es gelten
// immer alle (29.10.: auch die kleinen Stufen): Die Phase legt der Handwert fest, bis
// 3680 W einphasig, ab 4140 W dreiphasig, in jeder Stellung der Phasenwahl. Die zeigt nur, wie die Box gerade steht, und FOXcore
// stellt sie selbst um (Wallbox-Chat, 29.10.: ein Handwert von 1310 W stellte die Box auf einphasig); ein Fenster nur mit den
// Stufen dieser Phase saesse darin fest.
export function ladestufen(min, max) {
  if (!(min > 0) || !(max > min)) return [];
  const proA = min / 6;
  const ampere = [6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16];
  const eine = ampere.map((a) => ({ w: Math.round(proA * a), a, p: 1 })).filter((s) => s.w <= max);
  const drei = [];
  for (const a of ampere) {
    const w = Math.min(Math.round(3 * proA * a), max);
    if (3 * proA * 6 <= max && (!drei.length || w > drei[drei.length - 1].w)) drei.push({ w, a, p: 3 });
  }
  return [...eine, ...drei];
}

class FoxhomeCarCard extends mitFeldern(FoxhomeKarte) {
  get teil() { return "car"; }
  get titel() { return "FOXcar"; }
  get logo() { return "FOXcar.webp"; }
  get standardZeitraum() { return "woche"; }

  // Seit 0.18.45: laedt bleibt, ob die Box Strom gibt (OCPP, fuer Ladungen und Kosten); zeigt, ob das Bild "lädt" sagt: nur, wenn
  // auch das Auto laedt (ladeart), ohne die Ladeart wie bisher. art ist die Ladeart (heizt, nebenverbrauch, startet) oder null.
  _lage(w) {
    const status = w.wallbox_status;
    const laedt = status === "Charging", art = ladeart(w), zeigt = laedt && (art === null || art === "laedt");
    const erreichbar = status !== null && status !== undefined && status !== "Unavailable";
    return { status, laedt, zeigt, art, erreichbar, punkt: zeigt ? "puls" : status === "Faulted" ? "rot" : erreichbar ? "" : "aus" };
  }

  // Kernfakten fuer die Uebersicht: nur das Bild, der Ladevorgang liegt darauf (26.10.).
  _kern(w) {
    return this._autoHeld(w, Boolean(this._config && this._config.auto_gruppen));
  }

  // Die Box, direkt aus HAs Zustaenden (nicht ueber den Katalog von FOXhome): Start und Pause, Ladung beenden, Not-Aus, eingestellte
  // Ladeleistung mit ihren Grenzen und das Ladeziel. Bis 0.18.71 FOXcores Wallbox, ab 0.18.72 FOXhomes Entitaeten, solange FOXhome die Box
  // stellte (boxBedienung), seit 0.18.78 (Stufe 2d) immer FOXhomes (WALLBOX_FOX); die Kartenkonfiguration (wallbox) geht weiter vor.
  // Bis 0.18.77 dazu die Freigabe (seit 0.8.13 ungelesen) und, mit vonWallbox (S5), wann FOXcores Wallbox den Ladestand mass.
  _fox() {
    const ids = { ...teileIds(this._hass, WALLBOX_FOX), ...((this._config && this._config.wallbox) || {}) };  // seit 5b auch umbenannt
    const st = (id) => (id && this._hass && this._hass.states[id]) || null;
    const ld = st(ids.laden), na = st(ids.notaus), l = st(ids.leistung), be = st(ids.beenden);
    const zl = st(ids.ziel), za = (zl && zl.attributes) || {}, az = ids.autoziel ? st(ids.autoziel) : null;
    const a = (l && l.attributes) || {};
    return {
      laden: ld ? { id: ids.laden, zustand: ld.state } : null,
      // Ladung beenden (seit 0.8.9): ein Knopf, verfuegbar nur mit offener Ladung, auch bei Not-Aus. Sein Zustand ist die Zeit des
      // letzten Drucks oder unknown; nur unavailable heisst, es gibt nichts zu beenden.
      beenden: be ? { id: ids.beenden, zustand: be.state } : null,
      notaus: Boolean(na) && na.state === "on",
      leistung: l ? { id: ids.leistung, w: rohZahl(l.state), min: rohZahl(a.min), max: rohZahl(a.max) } : null,
      // Ein einstellbarer Ziel-SOC mit Grenzen und Schritt des Reglers, seit 0.18.78 (Stufe 2d) nur aus der Kartenkonfiguration
      // (wallbox.ziel; von 0.8.17 bis 0.18.77 FOXevvcs, den FOXcore als Option speicherte). Seit 0.18.54 mit dem Ziel im Auto (autoziel):
      // dann ist es das Ladeziel, nur zum Ansehen (auto), der eingestellte Ziel-SOC daneben (evvc).
      ziel: az ? { id: ids.autoziel, wert: rohZahl(az.state), min: null, max: null, schritt: null, auto: true, evvc: zl ? rohZahl(zl.state) : null }
        : zl ? { id: ids.ziel, wert: rohZahl(zl.state), min: rohZahl(za.min), max: rohZahl(za.max), schritt: rohZahl(za.step) } : null,
    };
  }

  // Das Licht der Wallbox im Balken unter dem Ladestand (seit 0.8.12, balkenLicht), mit dem Firmwarestand von OCPP fuers Update.
  _wallboxLicht(w) {
    const ids = { ...WALLBOX_OCPP, ...((this._config && this._config.ocpp) || {}) };
    const fw = this._hass && this._hass.states[ids.firmware];
    return balkenLicht(w, fw ? fw.state : null);
  }

  // Der Ladestand im Bild. Seit 0.8.17 die Schaetzung (AUTO_SCHAETZUNG), damit immer eine Zahl dasteht: liegt sie 0,1 Punkte
  // oder mehr ueber dem Anker, ist sie geschaetzt, mit der Zeit des letzten echten Werts. Den Wert der App zieht sie nicht vor:
  // beim Laden bleibt dessen letzte Zahl stehen (31.10.: die von 15:11, waehrend die Box lud). Die Reichweite steht seit 0.8.18
  // immer daneben (31.10., _reichweiteZurSchaetzung): seit
  // 0.18.12 die der Quelle, die den Anker gesetzt hat, sonst wie bisher die der App, die zum Anker aus dem Verlauf oder die von
  // Tibber; geschaetzt waechst sie mit dem Ladestand. Ohne Schaetzung seit 0.18.78 (Stufe 2d) der Wert der App im Auto (frisch nur
  // waehrend der Fahrt) mit seiner Zeit und der Reichweite; eine 0 der App zaehlt nicht. Von 0.8.11 bis 0.18.77 trat der Wert aus
  // FOXcore (die Wallbox, frisch nur beim Laden) dagegen an, der juengere galt.
  // Seit 0.18.44 sagt bei der Schaetzung der Helfer des Wallbox-Chats, wer den Anker setzte (von), und die Reichweite rechnet je Quelle
  // auf ihrer Skala (_reichweiteNachQuelle).
  _ladestand(w, f, ohneKm = false) {
    const ids = this._appIds();
    const sz = this._schaetzungIds();
    const st = (id) => (this._hass && this._hass.states[id]) || null;
    const sch = st(sz.ladestand), la = ladestandAttribute(this._hass, sz.ladestand);
    const s = sch ? rohZahl(sch.state) : null, anker = la.anker;
    if (s !== null) {
      // Wer den Anker setzte (seit 0.18.44; seit 0.18.84 das Attribut quelle an FOXhomes Ladestand, ohne eines der ANKER_QUELLEN null), und
      // der Versatz zwischen App und Display. Nach der Vorklimatisierung ist der Anker kein echter Wert, sondern der gekappte der
      // Schaetzung: dann geschaetzt, die Zeit bleibt die des letzten echten. Ohne Wort wie bis 0.18.43: das Logo nach _ankerQuelle, die
      // Reichweite nach _reichweiteZurSchaetzung. Von Hand gesetzt (hand, seit 0.18.84) ohne Logo.
      const vs = this._anzeigeVersatz(), von = la.von;
      const geschaetzt = anker === null || s - anker >= 0.1 - 1e-9 || von === "vorklima";
      // Die Zeit des Ankers (anker_zeit), ohne sie die letzte Aenderung des Sensors.
      const um = la.ankerUm !== null && la.ankerUm > 0 ? la.ankerUm : anker === null ? null : la.geaendert;
      // Seit 0.18.48 ohne Reichweite fuer das Fenster "Wann laden?" (ohneKm): sie fragt Verlauf und Fahrtenbuch.
      if (ohneKm) return { soc: s, um, km: null, geschaetzt, quelle: null, von };
      return { soc: s, um, km: this._reichweiteZurSchaetzung(s, anker, geschaetzt, um, ids, von, vs.wert), geschaetzt,
        quelle: von === null ? this._ankerQuelle(anker, ids) : von === "voll" ? "tibber" : von === "vorklima" || von === "hand" ? null : von, von };
    }
    const ak = st(ids.akku);
    const a = ak ? rohZahl(ak.state) : null;
    const app = a !== null && a > 0 ? { soc: a, um: ms(ak.last_updated), km: reichweiteKm(st(ids.reichweite)) } : null;
    // Bis 0.18.77 trat hier der Ladestand von FOXcores Wallbox gegen die App an (f.vonWallbox, seit S5 am 06.12. nie mehr wahr).
    return app ? { ...app, quelle: "app" } : { soc: null, um: null, km: null };
  }

  // Der Versatz zwischen App und Display (seit 0.18.44; seit 0.18.84 das Attribut versatz an FOXhomes Ladestand, bis 0.18.83 ein Helfer):
  // wert in Punkten, ohne Zahl 0 (dann rechnet alles wie vor der Display-Skala), da: ob er eine Zahl hat, um: wann er gemessen wurde.
  _anzeigeVersatz() {
    const la = ladestandAttribute(this._hass, this._schaetzungIds().ladestand), x = la.versatz;
    return { wert: x === null ? 0 : x, da: x !== null, um: la.versatzUm !== null && la.versatzUm > 0 ? la.versatzUm : null };
  }

  // FOXhomes Sensoren der Schaetzung (AUTO_SCHAETZUNG) ueber die Teileliste; schaetzung in der Konfiguration geht vor (seit 0.18.84).
  _schaetzungIds() {
    return { ...teileIds(this._hass, AUTO_SCHAETZUNG), ...((this._config && this._config.schaetzung) || {}) };
  }

  // Wer den Anker gesetzt hat (seit 0.18.27, fuer das Logo neben der Zeit): in HA setzen ihn nur die HA-App im Auto (ihr Wert, Automation
  // "<auto>: Anker für Ladestand-Schätzung") und Tibber als Rueckfall (sein Wert plus 0,5, hoechstens 100); erkannt am Wert wie die
  // Reichweite seit 0.18.12 (passtZumAnker), zuerst die App, seit 0.18.28 auch an der Form des Werts. Sonst null (kein Logo). Den EU
  // Data Act nimmt keine Automation fuer den Anker.
  _ankerQuelle(anker, ids) {
    const st = (id) => (id && this._hass && this._hass.states[id]) || null;
    const ak = st(ids.akku), a = ak ? rohZahl(ak.state) : null;
    if (a !== null && a > 0 && passtZumAnker(a, anker)) return "app";
    const t = autoTibber(this._hass), ta = t ? st(t.akku) : null, tsoc = ta ? rohZahl(ta.state) : null;
    // Seit 0.18.55 auf dem Ziel im Auto ohne den halben Punkt (tibberAufSkala).
    if (tsoc !== null && tsoc >= 0 && tsoc <= 100 && passtZumAnker(tibberAufSkala(tsoc, this._autoZiel()), anker)) return "tibber";
    // Seit 0.18.28 auch, wenn die App schlaeft (13.11.; die App meldete seit
    // 12:48 unavailable, der Anker von 12:45 kam von ihr, und kein Logo stand da): Tibber setzt nur ganze Prozent plus 0,5 oder 100,
    // die App ihre Zahl mit Nachkommastellen. Ein Anker, der nicht so aussieht, kann nur von der App stammen.
    if (anker === null || anker === undefined) return null;
    const halb = Math.abs(anker - Math.floor(anker) - 0.5) < 0.005 || anker >= 100 - 0.005;
    return halb ? null : "app";
  }

  // Die Reichweite zur Schaetzung. Seit 0.18.12 die der Quelle, die den Anker gesetzt hat (09.11.: die Reichweite passte nicht zum Ladestand).
  // Erkennbar ist sie an ihrem Ladestand,
  // er ist der Anker (passtZumAnker): zuerst die App, dann Tibber (_tibber). Passt keine, wie bis 0.18.11 die App: ihre jetzige Zahl,
  // sonst die zum Anker aus dem Verlauf (_ankerReichweite), bis dessen erste Antwort da ist keine; ohne beide Tibber. Umgerechnet wird
  // immer mit dem Ladestand der eigenen Quelle auf den im Bild, mit ihren km je Prozent (am 31.10. 4,4 bis 4,5), nie mit dem einer
  // anderen. So kam der Fehler: Am 08.11. um 03:09:41 setzte Tibber den Anker auf 79,5 %, die App hielt noch 216 km bei 54,67 % vom
  // 07.11., und die Karte zeigte diese 216 km zu den 79,5 %; Tibber meldete 317 km bei 79 %. An der Uhrzeit der Werte laesst sich die
  // Quelle nicht erkennen: Nach dem Neustart von HA am 09.11. um 06:51 trugen alle diese Zeit, auch die Zahl der App vom 07.11.
  // Tibber geht nicht vor (02.11.: beim Laden waren die Werte der App besser): um
  // 22:50 meldete die App 360 km bei 79,99 %, Tibber stand noch bei 347 km und 76 % von 21:58. Den EU Data Act nimmt die Karte nicht,
  // er hinkt 30 bis 100 min nach. Mit einem Wort im Helfer der Quelle (seit 0.18.44, von) rechnet _reichweiteNachQuelle, hier nur ohne.
  _reichweiteZurSchaetzung(s, anker, geschaetzt, um, ids, von = null, versatz = 0) {
    const st = (id) => (id && this._hass && this._hass.states[id]) || null;
    const zu = (km, eigen) => (eigen !== null && eigen > 0 ? (km * s) / eigen : null);
    const ak = st(ids.akku), a = ak ? rohZahl(ak.state) : null;
    const app = { km: reichweiteKm(st(ids.reichweite)), soc: a !== null && a > 0 ? a : null };
    const tib = this._tibber();
    if (von !== null) return this._reichweiteNachQuelle(s, von, versatz, app, ak, tib, ids, um);
    if (app.km !== null && passtZumAnker(app.soc, anker)) return zu(app.km, app.soc);
    if (tib && passtZumAnker(tib.soc, anker)) return zu(tib.km, tib.soc);
    if (app.km !== null && app.soc !== null) return zu(app.km, app.soc);
    const alt = this._ankerReichweite(ids.reichweite, um);
    if (alt === undefined) return null;
    if (alt !== null) return zu(alt, anker);
    if (!tib) return null;
    return tib.soc !== null ? zu(tib.km, tib.soc) : geschaetzt ? null : tib.km;
  }

  // Die Reichweite nach dem Helfer (seit 0.18.44; 23.11.):
  // jede Quelle mit ihrem eigenen Ladestand auf ihrer eigenen Skala. Tibber (auch voll) wie die Schaetzung auf der
  // des Displays, km mal Schaetzung durch Tibbers Ladestand plus 0,5. Die App auf ihrer: km mal (Schaetzung minus Versatz) durch ihren
  // Ladestand, sonst stuenden bei kaltem Akku rund 2 % zu viele km da (23.11. etwa 325 statt der 318 von Tibber und Auto); schlaeft sie,
  // ihre Zahlen zur Zeit des Ankers aus dem Verlauf (_ankerApp), bis zur Antwort keine. Nach der Vorklimatisierung gehoert der Anker keiner
  // Quelle: dann die juengere. Fehlt die gemeinte, die andere. So kam der Fehler am 23.11.: Um 19:40:57 setzte die Vorklimatisierung den
  // Anker auf 76,8 %, seine Zeit blieb bei 17:32, die Karte nahm die Reichweite der App von 17:32 (266 km bei 65,95 %) als die zu 76,8 %
  // und zeigte 266 statt 310 km; Tibber meldete seit 18:34 318 km bei 80 %.
  // Seit 0.18.55 auch der Eichpunkt: wie Tibber und voll zuerst Tibber mit seinem Ladestand (am Ziel im Auto ohne den halben Punkt), sonst
  // die App auf ihrer Skala.
  _reichweiteNachQuelle(s, von, versatz, app, ak, tib, ids, um) {
    const t = tib && tib.soc !== null ? { km: tib.km, soc: tib.soc, minus: 0, um: tib.um } : null;
    let p = app.km !== null && app.soc !== null ? { km: app.km, soc: app.soc, minus: versatz, um: ak ? ms(ak.last_updated) : null } : null;
    if (!p && (von === "app" || von === "vorklima" || !t)) {
      const alt = this._ankerApp(ids, um);
      if (alt === undefined && (von === "app" || von === "vorklima")) return null;
      if (alt) p = { ...alt, minus: versatz };
    }
    const juenger = p && t ? (p.um !== null && (t.um === null || p.um > t.um) ? p : t) : p || t;
    const q = von === "app" ? p || t : von === "vorklima" ? juenger : t || p;
    return q ? (q.km * (s - q.minus)) / q.soc : null;
  }

  // Tibbers Reichweite mit seinem Ladestand (seit 0.11.1, autoTibber; bis 0.18.11 _tibberReichweite): Beide kommen im selben Abruf.
  // Sein Ladestand zaehlt einen halben Punkt mehr, hoechstens 100, wie beim Rueckfall-Anker des Wallbox-Chats (Tibber schneidet ab, am
  // 02.11. um 19:01 66 bei der App 66,54). Ohne Zahl von Tibber null, ohne seinen Ladestand mit soc null: Dann gilt seine Zahl ohne
  // Laden, wie sie ist, geschaetzt keine.
  _tibber() {
    const st = (id) => (id && this._hass && this._hass.states[id]) || null;
    const t = autoTibber(this._hass);
    const km = t ? reichweiteKm(st(t.reichweite)) : null;
    if (km === null) return null;
    const ta = st(t.akku), tsoc = ta ? rohZahl(ta.state) : null;
    // Seit 0.18.44 auch wann (fuer die juengere Quelle nach der Vorklimatisierung): das Juengere von Reichweite und Ladestand.
    const wann = [ms(st(t.reichweite).last_updated), ta ? ms(ta.last_updated) : null].filter((x) => x !== null);
    // Seit 0.18.55 auf dem Ziel im Auto ohne den halben Punkt (tibberAufSkala, wie der Anker des Wallbox-Chats).
    return { km, um: wann.length ? Math.max(...wann) : null, soc: tsoc !== null && tsoc >= 0 && tsoc <= 100 ? tibberAufSkala(tsoc, this._autoZiel()) : null };
  }

  // Die Reichweite zum letzten echten Ladestand (seit 0.8.18), wenn die App gerade keine meldet (am 31.10. ab 16:54 aus): die
  // letzte Zahl aus dem Verlauf von HA bis 5 s nach der Zeit des Ankers (die App meldet Ladestand und Reichweite zusammen, am
  // 31.10. die Reichweite 0,3 ms nach dem Ladestand), mit ihrer Einheit (die App wechselte am 31.10. um 15:05 von m auf km).
  // Gefragt wird ab einer Minute davor. Seit 0.18.12 zaehlt nur, was danach kam: Den Stand zu Beginn gibt HA mit der Zeit des Beginns
  // heraus, und das waere die alte Zahl der App, wie am 09.11. die 216 km vom 07.11. (eine Millisekunde Spiel fuer die Rundung der
  // Zeit). Bis die erste Antwort da ist, steht keine Reichweite da (seit 0.11.1 offen, undefined, damit Tibber nicht vorher
  // einspringt); liegt der Anker weiter zurueck, als HA den Verlauf haelt (10 Tage), gibt es keine.
  _ankerReichweite(rid, ankerMs) {
    if (!rid || ankerMs === null || ankerMs === undefined) return null;
    const von = ankerMs - 60000, bis = ankerMs + 5000;
    const anfrage = { type: "history/history_during_period", start_time: new Date(von).toISOString(),
      end_time: new Date(bis).toISOString(), entity_ids: [rid], minimal_response: false, no_attributes: false, significant_changes_only: false };
    const v = this._verlauf(`reichweite:${rid}`, anfrage);
    let km = null;
    for (const z of (v.daten && v.daten[rid]) || []) {
      if (!z || typeof z !== "object") continue;
      const t = ms(z.lu !== undefined ? z.lu : z.last_updated);
      if (t === null || !(t >= von + 1)) continue;
      const k = reichweiteKm({ state: z.s !== undefined ? z.s : z.state, attributes: z.a !== undefined ? z.a : z.attributes });
      if (k !== null) km = k;
    }
    return km === null && v.laeuft && !v.daten ? undefined : km;
  }

  // Ladestand und Reichweite der App zur Zeit des Ankers aus dem Verlauf (seit 0.18.44, _reichweiteNachQuelle): wie _ankerReichweite
  // das Letzte bis 5 s nach der Zeit des Ankers, gefragt ab einer Minute davor, nur was danach kam; beides muss da sein. Bis die erste
  // Antwort da ist undefined, ohne Werte null. um ist die Zeit des Ladestands.
  _ankerApp(ids, ankerMs) {
    if (!ids.akku || !ids.reichweite || ankerMs === null || ankerMs === undefined) return null;
    const von = ankerMs - 60000, bis = ankerMs + 5000;
    const anfrage = { type: "history/history_during_period", start_time: new Date(von).toISOString(), end_time: new Date(bis).toISOString(),
      entity_ids: [ids.akku, ids.reichweite], minimal_response: false, no_attributes: false, significant_changes_only: false };
    const v = this._verlauf(`ankerapp:${ids.akku},${ids.reichweite}`, anfrage);
    if (v.laeuft && !v.daten) return undefined;
    const zeilen = (id) => ((v.daten && v.daten[id]) || []).filter((z) => z && typeof z === "object")
      .map((z) => ({ t: ms(z.lu !== undefined ? z.lu : z.last_updated), z })).filter((x) => x.t !== null && x.t >= von + 1);
    let km = null, soc = null, um = null;
    for (const { z } of zeilen(ids.reichweite)) {
      const r = reichweiteKm({ state: z.s !== undefined ? z.s : z.state, attributes: z.a !== undefined ? z.a : z.attributes });
      if (r !== null) km = r;
    }
    for (const { t: zt, z } of zeilen(ids.akku)) {
      const x = rohZahl(z.s !== undefined ? z.s : z.state);
      if (x !== null && x > 0) { soc = x; um = zt; }
    }
    return km !== null && soc !== null ? { km, soc, um } : null;
  }

  // Wann das Ladeziel erreicht ist (seit 0.8.17), nur beim Laden: die Uhrzeit aus der Schaetzung, heute "um 04:42", morgen
  // "morgen 00:10", spaeter mit dem Wochentag, dazu die Restzeit; ohne Uhrzeit nichts. Unter einer Minute heisst die Restzeit seit
  // 0.8.19 "unter 1 min": Der Sensor rundet eine halbe Minute auf 0, und "noch 0 min" stand da, waehrend die Box noch lud (31.10.).
  // Das Ziel im Auto (seit 0.18.55 fuer Tibbers Skala, tibberAufSkala), null ohne den Sensor oder ohne Zahl.
  _autoZiel() {
    const z = this._fox().ziel;
    return z && z.auto && z.wert !== null ? z.wert : null;
  }

  _zielFertig() {
    // Seit 0.18.56 auch bei anderem FOXevvc-Ziel: HA rechnet Restzeit und Uhrzeit seit 25.11. 17:46 mit sensor.<auto>_ladeziel, dem Ladeziel
    // dieser Karte (0.18.54 und 0.18.55 nur, solange FOXevvcs Ziel-SOC gleich dem Ziel im Auto war). Ohne Zahl im Ziel nichts.
    const zf = this._fox().ziel;
    if (zf && zf.auto && zf.wert === null) return null;
    const sz = this._schaetzungIds();
    const st = (id) => (this._hass && this._hass.states[id]) || null;
    const u = st(sz.fertig), r = st(sz.restzeit);
    const t = u ? ms(u.state) : null, rest = r ? rohZahl(r.state) : null;
    if (t === null) return null;
    const [tag, uhr] = tagUndUhr(this._zone, t, this._uhr().datum);
    return { wann: tag ? `${tag} ${uhr}` : `um ${uhr}`, rest: rest === null ? null : rest < 1 ? "unter 1 min" : dauerText(rest) };
  }

  _stufen(f = this._fox()) {
    return f.leistung ? ladestufen(f.leistung.min, f.leistung.max) : [];
  }

  // Ein Tipp aufs Feld: Laden oeffnet das Fenster Ladeleistung, Ziel seit 0.8.17 das Fenster Ladeziel (das Oeffnen ruft keinen
  // Dienst); Start, Pause und Beenden loesen nur durch Halten aus, ein Tipp sagt das nur. Seit 0.12.0 oeffnen die Kacheln der
  // Seite ihr Fenster: Laden (mit Start und Pause, Ladeleistung und Beenden), Ladestand, Ladeziel und Wallbox.
  _autoOeffnen(wert, knopf) {
    const f = this._fox();
    if (wert === "leistung" && f.leistung) this._popup = FoxhomeAutoPopup.oeffnen(this, knopf, {});
    else if (wert === "ladeziel" && f.ziel && f.ziel.wert !== null) this._popup = FoxhomeAutoPopup.oeffnen(this, knopf, { _was: "ziel" });
    else if (["laden", "ladestand", "wallbox"].includes(wert)) this._popup = FoxhomeAutoPopup.oeffnen(this, knopf, { _was: wert });
    else if (wert === "standort" && this._standortLage().s) this._popup = FoxhomeAutoPopup.oeffnen(this, knopf, { _was: "standort" });
    else if (wert === "vorklima" && this._vorklima()) this._popup = FoxhomeAutoPopup.oeffnen(this, knopf, { _was: "vorklima" });
    else if (wert === "start" && knopf && knopf.dataset.halten) this._autoTipp("start", knopf.dataset.halten);
    else if (wert === "beenden" && knopf && knopf.dataset.halten) this._autoTipp("beenden", knopf.dataset.halten);
    else if (wert === "nachladen" && knopf && knopf.dataset.halten) this._autoTipp("nachladen", knopf.dataset.halten);
  }

  // Ein zu kurzer Druck auf Start oder Beenden sagt dasselbe wie ein Tipp.
  _zuKurz(h) {
    if (h.schloss === "start" || h.schloss === "beenden" || h.schloss === "nachladen") this._autoTipp(h.schloss, h.befehl);
    else super._zuKurz(h);
  }

  _autoTipp(wert, befehl) {
    const t = this._autoTippText(wert, befehl);
    if (t) this._hinweisSetzen(t.text, t.wo);
  }

  // Was ein Tipp sagt, ganz zu lesen ueber der Reihe (seit 0.8.9): wie man ausloest und, bei Pause und Beenden, was danach mit
  // der Ladung ist. Am 30.10. blieb nach einer Pause das Kabel fest (Wallbox-Chat); eine Pause laesst die Ladung offen. Im Fenster
  // Laden (seit 0.12.0) heisst es "der Knopf" statt "das Feld".
  _autoTippText(wert, befehl, was = "das Feld") {
    const f = this._fox();
    if (wert === "beenden" && f.beenden) {
      return { text: `Ladung beenden: gedrückt halten, bis ${was} voll ist. Danach lädt die Box erst nach dem nächsten Einstecken wieder.`, wo: f.beenden.id };
    }
    if (wert === "start" && f.laden) {
      return { text: befehl === "turn_off"
        ? `Pause: gedrückt halten, bis ${was} voll ist.${f.beenden ? " Die Ladung bleibt dabei offen; zum Abstecken „Beenden“ halten." : ""}`
        : `Start: gedrückt halten, bis ${was} voll ist.`, wo: f.laden.id };
    }
    const n = wert === "nachladen" ? this._nachladen() : null;
    if (n) return { text: `Nachladen: gedrückt halten, bis ${was} voll ist.`, wo: n.knopf };
    const wa = wert === "waechter" ? this._waechter() : null;
    if (wa) return { text: `Auto-Wächter ausschalten: gedrückt halten, bis ${was} voll ist.`, wo: wa.id };
    return null;
  }

  _haltEnde(h) {
    this._halt = null;
    this._haltRaeumen(h);
    this._autoGehalten(h, (domain, dienst, daten) => this._feldRufen(domain, dienst, daten), (t, wo) => this._hinweisSetzen(t, wo));
  }

  // Gehalten an Beenden (seit 0.8.9): genau ein button.press an den Knopf der Box (FOXhomes), nur, solange er verfuegbar ist (eine Ladung
  // offen); ein Not-Aus sperrt ihn nicht, Beenden ist ein Stopp. Gehalten an Start: geschaltet wird, was der gehaltene Knopf
  // zeigte (aus: turn_on, an: turn_off), und nur, wenn es am Zustand von jetzt passt und kein Not-Aus sperrt. Am Feld wie im
  // Fenster Laden (seit 0.12.0): rufen und hinweis sind der Weg hinaus und der Hinweis dessen, an dem gehalten wurde.
  _autoGehalten(h, rufen, hinweis) {
    // Seit 0.18.67 der Auto-Waechter: Halten schaltet ihn aus, genau ein input_boolean.turn_off, nur wenn er an ist.
    if (h.schloss === "waechter") {
      const wa = this._waechter();
      if (!wa || wa.unbekannt || !wa.an || h.befehl !== "turn_off") {
        hinweis(wa && !wa.unbekannt ? "Auto-Wächter: ist schon aus – nicht gesendet" : "Auto-Wächter: nicht erreichbar – nicht gesendet", wa ? wa.id : null);
        return;
      }
      rufen(...einstellungDienst(wa.id, "aus"));
      return;
    }
    const f = this._fox(), ld = f.laden, be = f.beenden;
    // Nachladen (seit 0.18.4): genau ein input_button.press, nicht bei Not-Aus und nur, solange HA etwas nachzuladen meldet. Ohne offene
    // Ladung setzt HA nur das Ziel; das sagt der Hinweis vor dem Senden (eine Ablehnung ersetzt ihn).
    if (h.schloss === "nachladen") {
      const n = this._nachladen();
      if (!n || f.notaus) {
        const mitAuto = f.ziel && f.ziel.auto, offen = ld && (ld.zustand === "on" || ld.zustand === "off");
        const warum = mitAuto && !offen ? "kein Auto angesteckt" : mitAuto && ld.zustand === "on" ? "lädt schon" : "nichts nachzuladen";
        hinweis(n ? "Nachladen: Not-Aus – nicht gesendet" : `Nachladen: ${warum} – nicht gesendet`, n ? n.knopf : null);
        return;
      }
      if (!(ld && (ld.zustand === "on" || ld.zustand === "off"))) hinweis(`Ziel ${n.ziel} % gesetzt – Start nach dem Einstecken`, n.knopf);
      rufen(...einstellungDienst(n.knopf, "druck"));
      return;
    }
    if (h.schloss === "beenden") {
      if (!(be && be.zustand !== "unavailable" && h.befehl === "press")) {
        hinweis(be ? "Ladung beenden: keine Ladung offen – nicht gesendet" : "Ladung beenden meldet HA nicht.", be ? be.id : null);
        return;
      }
      rufen("button", "press", { entity_id: be.id });
      return;
    }
    const passt = Boolean(ld) && !f.notaus && h.schloss === "start"
      && (h.befehl === "turn_on" ? ld.zustand === "off" : h.befehl === "turn_off" && ld.zustand === "on");
    if (!passt) {
      hinweis(ld ? `Start/Pause: ${f.notaus ? "Not-Aus" : FREIGABE_WORTE[ld.zustand] || ld.zustand} – nicht gesendet` : "Start/Pause meldet HA nicht.", ld ? ld.id : null);
      return;
    }
    rufen("switch", h.befehl, { entity_id: ld.id });
  }

  // Start und Pause (seit 0.8.8): der Schalter der Box (seit 0.18.78 immer FOXhomes, bis 0.18.71 FOXcores), ein Halte-Knopf in beide
  // Richtungen (aus: Halten startet, nach einer Pause geht es weiter; an: Halten pausiert, die Box laedt dann mit 0 W). Schaltbar nur,
  // solange er an oder aus meldet (ohne offene Ladung ist er nicht verfuegbar) und kein Not-Aus steht. Ladung beenden ist ein Halte-Knopf
  // nur, solange der Knopf der Box
  // verfuegbar ist. halten ist der Befehl, den ein Halten an Start schickt (null: keiner), aktion sein Wort; seit 0.12.0 fuers
  // Feld und fuers Fenster Laden.
  _autoSchalter(w, f = this._fox()) {
    const ld = f.laden, be = f.beenden;
    const halten = ld && !f.notaus && (ld.zustand === "on" || ld.zustand === "off") ? (ld.zustand === "on" ? "turn_off" : "turn_on") : null;
    const aktion = halten === "turn_off" ? "Pause" : w.foxwallbox_status === "Pausiert" ? "Weiter" : "Start";
    const beendbar = Boolean(be) && be.zustand !== "unavailable";
    return { ld, be, halten, aktion, beendbar };
  }

  // mitGruppen (seit 0.12.0, die Seite): statt der Felder die Kacheln wie in der Zentrale (_autoGruppen), ohne "online" in der
  // Ecke, das steht dann in der Kachel Wallbox. Die Uebersicht behaelt die Felder.
  _autoHeld(w, mitGruppen = false, katalog = null) {
    const { zeigt: laedt, art, erreichbar, punkt } = this._lage(w);
    // Seit 0.18.45: heizt das Auto, fliesst wenig oder startet der Strom erst, steht das statt "lädt" da (nebenArt), ohne Gruen.
    const nebenArt = art && art !== "laedt" ? art : null;
    const ort = ORT[w.anwesenheit] || w.anwesenheit, person = ort ? this._personName() : "";
    const strom = w.wallbox_strom_a === null || w.wallbox_strom_a === undefined ? null : `${komma(w.wallbox_strom_a, 1)} A`;
    const f = this._fox(), ld = f.laden;
    const ls = this._ladestand(w, f), soc = ls.soc, licht = this._wallboxLicht(w);
    const wort = wallboxWort(w);
    // Das Wort im Feld Start ist der Zustand der Box (aus dem Katalog, ohne ihn das Wort von OCPP). Ohne den Schalter fehlt das Feld.
    const { halten, aktion, beendbar } = this._autoSchalter(w, f);
    const h = halten && this._halt && this._halt.schloss === "start" ? this._halt : null;
    const start = ld
      ? { feld: "start", name: "Start und Pause", knopf: Boolean(halten), an: ld.zustand === "on" && !f.notaus, rot: f.notaus,
        symbol: halten === "turn_off" ? "pause" : "start", wort: (halten && this._feldWort(true, ld.id)) || aktion,
        wert: f.notaus ? "Not-Aus" : w.foxwallbox_status === "Frei" ? "kein Auto" : wort || FREIGABE_WORTE[ld.zustand] || STRICH,
        zusatz: `${halten ? " halten" : ""}${h ? " haelt" : ""}${h && h.voll ? " voll" : ""}${this._sendet === ld.id ? " sendet" : ""}`,
        extra: halten ? ` data-halten="${halten}" style="--halten:${POPUP_ZEITEN.halten_ms}ms"` : "",
        hilfe: halten ? `zum ${halten === "turn_off" ? "Pausieren" : aktion === "Weiter" ? "Weiterladen" : "Starten"} gedrückt halten` : "" }
      : null;
    // Ein Feld Freigabe gibt es seit 0.8.13 nicht mehr (Betreiber 30.10. ueber den Wallbox-Chat): die Freigabe folgt nur dem Kabel
    // und blieb nach "Beenden" an, bis es abgezogen war (gemessen 30.10.: Beenden 16:53:25, Kabel ab 16:56:01, Freigabe aus
    // 16:56:27). Einen Not-Aus zeigen das Feld Start und die Kopfzeile.
    // Ladung beenden (seit 0.8.9): der Knopf der Box, damit sich das Kabel abziehen laesst; eine Pause laesst die Ladung offen. Ein
    // Halte-Knopf nur, solange er verfuegbar ist (eine Ladung offen, auch bei Not-Aus), sonst ein Strich; danach laedt die Box erst
    // nach dem naechsten Einstecken wieder. Er steht, wo bisher "Wallbox online" stand; das steht dann klein oben rechts im Bild,
    // wie die Aussentemperatur beim Haus. Ohne den Knopf (FOXcore vor dem 30.10.) bleibt das Bild wie in 0.8.8. Seit 0.18.16 ohne
    // angestecktes Auto kein Feld Beenden (keinAuto), die Reihe hat dann vier; steckt eines ohne offene Ladung, wie bisher ein Strich.
    const be = f.beenden;
    const hb = beendbar && this._halt && this._halt.schloss === "beenden" ? this._halt : null;
    const beenden = be && !keinAuto(w)
      ? { feld: "beenden", name: "Ladung beenden", knopf: beendbar, symbol: "stecker", wert: beendbar ? "Beenden" : STRICH,
        wort: beendbar ? this._feldWort(true, be.id) || "zum Abstecken" : "Beenden",
        zusatz: `${beendbar ? " halten" : ""}${hb ? " haelt" : ""}${hb && hb.voll ? " voll" : ""}${this._sendet === be.id ? " sendet" : ""}`,
        extra: beendbar ? ` data-halten="press" style="--halten:${POPUP_ZEITEN.halten_ms}ms"` : "",
        hilfe: beendbar ? "zum Beenden gedrückt halten, danach lädt die Box erst nach dem nächsten Einstecken wieder" : "" }
      : null;
    // Das Funksymbol traegt seit 0.8.10 den Zustand, gruen online, rot offline (30.10.; rot wirkte wie eine Stoerung);
    // bis dahin hatte es die Farbe von FOXcar.
    const online = be ? `<div class="eckwert">${ic("funk", erreichbar ? "online" : "offline")}<div><b>${erreichbar ? "online" : "offline"}</b><span>Wallbox</span></div></div>` : "";
    // Das Ladeziel (seit 0.8.17; seit 0.18.54 das Ziel im Auto, sonst ein einstellbarer Ziel-SOC aus der Konfiguration, bis 0.18.77
    // FOXevvcs): ein Tipp oeffnet das Fenster Ladeziel. Darunter beim Laden, wann es erreicht
    // ist (_zielFertig); liegt der Ladestand schon dort, "erreicht".
    const zi = f.ziel, fertig = this._zielFertig();
    const erreicht = Boolean(zi) && soc !== null && zi.wert !== null && ladestandZahl(soc) >= Math.round(zi.wert);
    // Im grossen Wert daneben (seit 0.18.10, reichweiteAmZiel): das Ladeziel und die Reichweite dort, gelb, solange der Ladestand
    // darunter liegt, nicht nur beim Laden; erreicht wie bisher ohne. Seit 0.18.64 nur, wenn ein Auto an der Box steckt (autoSteckt;
    // 29.11., ohne Auto ergibt die Anzeige wenig Sinn); die Kachel und das Feld Ladeziel bleiben.
    const zielZahl = zi && zi.wert !== null && soc !== null && !erreicht && zi.wert <= 100 && autoSteckt(w) ? Math.round(zi.wert) : null;
    const zielKm = zielZahl === null ? null : reichweiteAmZiel(ls.km, soc, zielZahl);
    const ziel = zi
      ? { feld: "ziel", ziel: "ladeziel", name: "Ladeziel", knopf: zi.wert !== null, popup: true, an: false, symbol: "flagge",
        wert: zi.wert === null ? STRICH : `${Math.round(zi.wert)} %`,
        wort: fertig ? fertig.wann : erreicht ? "erreicht" : "Ladeziel",
        hilfe: `${zi.auto ? "Ladeziel im Auto" : "Ladeziel einstellen"}${fertig ? `, erreicht ${fertig.wann}${fertig.rest ? `, noch ${fertig.rest}` : ""}` : ""}` }
      : null;
    // Der Ladevorgang liegt mit auf dem Bild: beim Laden Leistung und Strom (gemessen an der Wallbox, also was beim Auto ankommt),
    // dazu diese Ladung, Start und Pause, Freigabe und Beenden (ohne den Knopf der Box: Wallbox); wo die Person (Rolle anwesenheit) ist, steht im
    // Untertitel. Das Feld Laden oeffnet seit 0.8.7 das Fenster Ladeleistung. Ein Hinweis steht kurz ueber der Reihe.
    const reihe = [
      { feld: "laden", ziel: "leistung", name: "Laden", knopf: Boolean(f.leistung), popup: true, an: laedt, warm: nebenArt === "heizt", symbol: "ladesaeule",
        wert: laedt || nebenArt ? leistung(w.wallbox_w) : "inaktiv", wort: laedt && strom ? strom : nebenArt ? LADEART_KLEIN[nebenArt] : "Laden",
        hilfe: f.leistung ? `Ladeleistung einstellen, eingestellt ${leistung(f.leistung.w)}` : "" },
      { feld: "ladung", an: false, symbol: "zaehler", wert: kwh(w.wallbox_sitzung_kwh, 1), wort: "Ladung" },
      ziel,
      start,
      be ? beenden : { feld: "wallbox", an: erreichbar, symbol: "funk", wort: "Wallbox", wert: erreichbar ? "online" : "offline" },
    ].filter(Boolean);
    const tipp = this._feldText();
    const felder = reihe.map((x) => x.knopf
      ? `<button type="button" class="${`${x.an ? "an" : ""}${x.warm ? " warm" : ""}${x.rot ? " rot" : ""}${x.zusatz || ""}`.trim()}" data-anzeige="auto" data-wert="${x.ziel || x.feld}" data-feld="${x.feld}"${x.extra || ""}${x.popup ? ' aria-haspopup="dialog"' : ""}
        aria-label="${schutz(`${x.name}: ${x.wert}${x.hilfe ? ` – ${x.hilfe}` : ""}`)}">${ic(x.symbol)}<b>${schutz(x.wert)}</b><span>${schutz(x.wort)}</span></button>`
      : `<div class="${`${x.an ? "an" : ""}${x.warm ? " warm" : ""}${x.rot ? " rot" : ""}`.trim()}" data-feld="${x.feld}">${ic(x.symbol)}<b>${schutz(x.wert)}</b><span>${schutz(x.wort)}</span></div>`).join("");
    // Der Ladestand mit der Zeit, zu der er gemessen wurde (_ladestand): von FOXcore der letzte gueltige Wert der Box (eine 0 zaehlt
    // nicht), aus der App im Auto der der letzten Fahrt, dann daneben deren Reichweite; ohne beide ist er unbekannt.
    const um = soc === null ? null : messzeitText(this._zone, ls.um, this._uhr().datum);
    // Beim Laden steht darunter seit 0.8.18 statt der Zeit die Restdauer bis zum Ladeziel (31.10.);
    // beides zusammen braeche in vier Spalten und auf der
    // Seite am Handy um (gemessen im Entwurf). Die Uhrzeit steht im Feld Ziel.
    const rest = soc !== null && fertig && fertig.rest ? fertig.rest : null;
    const herkunft = soc === null ? "Ladestand unbekannt" : rest ? `${ls.geschaetzt ? "geschätzt" : "Ladestand"} · noch ${rest}`
      : ls.geschaetzt ? (um ? `geschätzt seit ${um}` : "Ladestand geschätzt") : um ? `Ladestand · ${um}` : "Ladestand des Autos";
    // Die Kopfzeile sagt seit 0.8.13 "Kein Auto angesteckt" statt "Wallbox Frei", damit "frei" nicht wie "freigegeben" klingt
    // (30.10.); die uebrigen Zustaende bleiben "Wallbox ...".
    // Seit 0.18.45: heizt das Auto, "Auto heizt" (seit 0.18.46 "Auto klimatisiert"), fliesst wenig, "Nebenverbrauch" (das Auto
    // klimatisiert nicht und laedt nicht).
    const kopf = wort === "Frei" ? "Kein Auto angesteckt" : nebenArt === "heizt" ? "Auto klimatisiert" : nebenArt === "nebenverbrauch" ? "Nebenverbrauch"
      : `Wallbox ${wort || "nicht erreichbar"}`;
    // Seit 0.18.15 nach dem Status der Box, wo das Auto ist (09.11.: die Zone, die Fahrt oder der Parkplatz mit Strasse):
    // faehrt es, das Tempo; steht es mit Zuendung, dazu "Zündung an". Das Auto steht vorn, sonst schnitte die Zeile am Handy
    // und in der Spalte am Mac gerade den Ort ab (Entwurf 09.11.: "Kein Auto angesteckt · M..."). Ohne Standort wie bisher, wo die Person ist.
    const auto = this._standortLage().s, autoText = auto && auto.kurz ? standortText(auto) : null;
    // Seit 0.18.45: Sagt die Ladeart laedt oder heizt, ohne dass das Auto frisch gemeldet hat, steht das dahinter, statt des Orts (an der
    // Box ist das Auto zu Hause). Schmal (Container bis 480 px) kurz, "Lädt · ohne Meldung", sonst schnitte die Zeile am Handy ab (gemessen im Entwurf).
    const ohneMeldung = (art === "laedt" || art === "heizt") && w.ladeart_vom_auto === false;
    const unter = ohneMeldung ? `<span class="punkt ${punkt}"></span><span class="ombreit">${schutz(kopf)} · <span class="ohnemeldung">ohne Meldung vom Auto</span></span><span class="omschmal">${
      art === "heizt" ? "Klima" : "Lädt"} · <span class="ohnemeldung">ohne Meldung</span></span>`
      : autoText ? `<span class="punkt ${punkt}"></span>${schutz(autoText)} · ${schutz(kopf)}`
      : `<span class="punkt ${punkt}"></span>${schutz(kopf)}${ort ? ` · ${person ? `${schutz(person)} ` : ""}${schutz(ort)}` : ""}`;
    // Mit dem Ladeziel (seit 0.18.10) stehen Ladestand und Ziel als ein Paar, Reichweite und Reichweite am Ziel als das andere ("283 →
    // ≈363 km", die Einheit einmal). Auf der Seite rutscht das zweite darunter, wenn die Zeile nicht passt; in den Spalten der Uebersicht
    // stehen Ziel und Reichweiten rechts neben der Zahl uebereinander, so hoch wie sie, damit das Bild nicht waechst.
    const pfeil = "<i>→</i> ";
    // Seit 0.18.45: Das Lauflicht unter dem Ladestand nur, wenn das Auto laedt; beim Start weiss wie die Box, heizt es oder fliesst
    // wenig, keines. Die Kachel Wallbox zeigt weiter das Licht der Box.
    const balkenL = nebenArt ? (nebenArt === "startet" ? "startet" : "") : licht;
    const zahl = `${soc !== null && ls.geschaetzt ? '<span class="ca" title="geschätzt">≈</span>' : ""}${soc === null ? STRICH : ladestandZahl(soc)}<small>%</small>`;
    const weite = soc !== null && ls.km !== null ? `<span class="weite">${Math.round(ls.km)}${zielKm === null ? " km"
      : `<span class="zu" title="Reichweite am Ladeziel, hochgerechnet"> ${pfeil}<span class="ca">≈</span>${Math.round(zielKm)} km</span>`}</span>` : "";
    return this._held(`${this._kopf(autoSymbol(this._config), this._autoTitel, unter)}
      <div class="gross${soc === null ? " fehlt" : ""}${zielZahl === null ? "" : " mitziel"}">${zielZahl === null ? zahl
        : `<span class="paar"><span class="zahl">${zahl}</span><span class="zu ziel" title="Ladeziel"> ${pfeil}${zielZahl} %</span></span>`}${weite}</div>
      <div class="unter">${schutz(herkunft)}${soc !== null && ls.quelle ? `<span class="lsquelle" data-quelle="${ls.quelle}" title="${ls.quelle === "app" ? "aus der HA-App im Auto" : ls.quelle === "eichpunkt" ? "Eichpunkt: das Auto hat an seinem Ziel aufgehört" : "von Tibber"}">${ic(ls.quelle === "eichpunkt" ? "flagge" : `quelle_${ls.quelle}`)}</span>` : ""}</div>
      ${this._balkenReihe(`<div class="balken"${balkenL ? ` data-leiste="${balkenL}"` : ""}><div style="width:${soc === null ? 0 : Math.max(0, Math.min(100, soc))}%"></div></div>`, mitGruppen)}`, mitGruppen ? "" : online,
      mitGruppen ? this._autoGruppen(w, { laedt, nebenArt, erreichbar, f, ls, fertig, erreicht, licht }) + (wandHaelfte(this._config) ? this._autoDetails(w, katalog, { laedt, nebenArt, f, fertig, erreicht }) : "")
        : `<div class="statusreihe${reihe.length > 4 ? " fuenf" : ""}">${felder}${tipp ? `<p class="feldtext" role="status">${schutz(tipp)}</p>` : ""}</div>`,
      mitGruppen || this._istSpalte ? this._heldKarte() : "");
  }

  // Die Kacheln im Bild der Seite wie in der Zentrale (seit 0.12.0; 03.11., mit Start/Pause, Ladeleistung, Ladeziel und Ladung beenden):
  // Laden, Ladestand, Ladeziel und
  // Wallbox, jede oeffnet ihr Fenster. Bedient wird wie bisher, nur im Fenster: Start und Pause, Ladeleistung und Beenden im Fenster
  // Laden, das Ladeziel in seinem. Die Kachel Wallbox traegt unten das Licht der Box wie der Balken unter dem Ladestand.
  _autoGruppen(w, { laedt, nebenArt = null, erreichbar, f, ls, fertig, erreicht, licht }) {
    const soc = ls.soc, zi = f.ziel;
    const stand = soc === null ? "unbekannt" : `${ls.geschaetzt ? "≈" : ""}${ladestandZahl(soc)} %`;
    const stoerung = w.foxwallbox_status === "Stoerung" || w.wallbox_status === "Faulted";
    // Seit 0.18.48 der Ladeplan: steckt das Auto und laedt es nicht, sagt die Kachel, was geplant ist (offen und zur Abfahrt gelb).
    const lp = this._ladeplan(), lpz = lp && lp.steckt === true && !f.notaus && !laedt && !nebenArt && this._ladeplanKurz(lp, false) !== null ? lp : null;
    const gruppen = [
      { art: "laden", symbol: "ladesaeule", name: "Laden", an: laedt, warm: !f.notaus && nebenArt === "heizt", rot: f.notaus, geplant: Boolean(lpz) && lpz.modus !== "nicht",
        wert: f.notaus ? "Not-Aus" : laedt ? leistung(w.wallbox_w) : nebenArt ? `${LADEART_KLEIN[nebenArt]} · ${leistung(w.wallbox_w)}` : lpz ? this._ladeplanKurz(lpz, false) : ladenKurz(w),
        wertKurz: f.notaus || laedt ? "" : nebenArt ? (nebenArt === "nebenverbrauch" ? leistung(w.wallbox_w) : nebenArt === "startet" ? "startet" : "Klima")
          : lpz ? this._ladeplanKurz(lpz, true) : LADEN_HANDY[ladenKurz(w)] || "" },
      { art: "ladestand", symbol: "akku", name: "Ladestand", wert: `${stand}${soc !== null && ls.km !== null ? ` · ${Math.round(ls.km)} km` : ""}`, wertKurz: stand },
      zi ? { art: "ladeziel", symbol: "flagge", name: "Ladeziel", knopf: zi.wert !== null,
        wert: zi.wert === null ? STRICH : `${Math.round(zi.wert)} %${fertig ? ` · ${fertig.wann}` : erreicht ? " · erreicht" : ""}`, wertKurz: zi.wert === null ? "" : `${Math.round(zi.wert)} %` } : null,
      { art: "wallbox", symbol: "funk", name: "Wallbox", an: erreichbar && !stoerung, rot: !erreichbar || stoerung,
        wert: !erreichbar ? "offline" : stoerung ? "Störung" : "online", licht },
      this._standortGruppe(),
      this._vorklimaGruppe(),
    ].filter(Boolean);
    // Seit 0.18.41 mit der Vorklimatisierung zu sechst: am Handy kurze Namen (Akku, Ziel, Ort, Klima); im Entwurf schnitt die Reihe sonst
    // "Lades…", "Stand…" und "Vorkli…" ab. Zu fuenft wie bisher.
    const kurz = gruppen.length > 5 ? { ladestand: "Akku", ladeziel: "Ziel", standort: "Ort", vorklima: "Klima" } : {};
    const kacheln = gruppen.map((g) => {
      const klasse = `gruppe g-${g.art}${g.an ? " an" : ""}${g.warm ? " warm" : ""}${g.rot ? " rot" : ""}${g.geplant ? " geplant" : ""}${g.wacht ? " wacht" : ""}${g.licht ? " mitfort" : ""}`;
      const innen = `<span class="gsymbol">${ic(g.symbol)}</span><b>${zweiWorte(g.name, kurz[g.art])}</b><small>${zweiWorte(g.wert, g.wertKurz)}</small>${g.licht
        ? `<span class="balken glicht" data-leiste="${g.licht}"></span>` : ""}`;
      return g.knopf === false ? `<div class="${klasse}" data-feld="${g.art}">${innen}</div>`
        : `<button type="button" class="${klasse}" data-anzeige="auto" data-wert="${g.art}" aria-haspopup="dialog" aria-label="${schutz(`${g.name}: ${g.wert}`)}">${innen}</button>`;
    });
    // Seit 0.18.8 mit dem Standort zu fuenft: am Handy dann alle in einer Reihe (viele), sonst wuerde das Bild hoeher als die anderen.
    return `<div class="gruppenreihe${kacheln.length > 5 ? " viele sechs" : kacheln.length > 4 ? " viele" : ""}">${kacheln.join("")}</div>`;
  }

  // Die Vorklimatisierung (seit 0.18.41): die zwei Zeiten, der Vorlauf, die naechste Abfahrt und der Zustand aus HA. Ohne den Zustand
  // (HA ohne die Helfer des Wallbox-Chats) null, dann fehlen Kachel und Fenster.
  _vorklima() {
    const ids = { ...teileIds(this._hass, AUTO_VORKLIMA), ...((this._config && this._config.vorklima) || {}) };
    const st = (id) => (id && this._hass && this._hass.states[id]) || null;
    const zustand = st(ids.status), za = (zustand && zustand.attributes) || {};
    if (!zustand) return null;
    const ein = (id) => einstellungId(this._hass, id);
    const zeiten = [0, 1].map((i) => {
      const idAn = ein(ids.an[i]), idZeit = ein(ids.zeit[i]), idTage = ein(ids.tage[i]);
      const an = st(idAn), z = st(idZeit), tg = st(idTage);
      if (!an || !z) return null;
      const hm = /^(\d{1,2}):(\d{2})/.exec(String(z.state));
      return { nr: i + 1, idAn, idZeit, idTage: tg ? idTage : null, an: an.state === "on",
        h: hm ? Number(hm[1]) : null, m: hm ? Number(hm[2]) : null, tage: tg ? String(tg.state || "").replace(/[^1-7]/g, "") : "" };
    }).filter(Boolean);
    // Seit 0.18.84 Abfahrt und Fenster als Attribute von FOXhomes Sensor (bis 0.18.83 unter den Kennungen der Vorlagen).
    const idVorlauf = ein(ids.vorlauf), vl = st(idVorlauf), va = (vl && vl.attributes) || {};
    return { status: String(zustand.state), abfahrt: za.abfahrt ? ms(za.abfahrt) : null, fenster: za.fenster === true, zeiten,
      vorlauf: vl ? { id: idVorlauf, wert: rohZahl(vl.state), min: rohZahl(va.min), max: rohZahl(va.max), schritt: rohZahl(va.step) } : null };
  }

  // Der Ladeplan (seit 0.18.48): die gewaehlte Antwort (modus), der Start fuer "Zur Abfahrt", ob ein Auto steckt (true, false oder null,
  // solange die Box kurz weg ist), ob die Frage offen ist (offen und ein Auto steckt) und die Transaktion der Box. "Zur Abfahrt" nur mit
  // einer Abfahrt in der Zukunft (abfahrt, sonst null). Ohne den Helfer des Wallbox-Chats null: dann bleibt alles wie bisher.
  _ladeplan() {
    const ids = { ...teileIds(this._hass, AUTO_LADEPLAN), ...((this._config && this._config.ladeplan) || {}) };
    const st = (id) => (id && this._hass && this._hass.states[id]) || null;
    const idModus = einstellungId(this._hass, ids.modus), m = st(idModus);
    if (!m || BOX_WEG.has(m.state)) return null;
    const jetzt = this._uhr().datum.getTime(), v = this._vorklima();
    const s = st(ids.start), start = s ? ms(s.state) : null;
    const { w } = this._lesestand();
    const fw = w ? w.foxwallbox_status : null;
    const steckt = !w || fw === null || fw === undefined || BOX_WEG.has(fw) ? null : !keinAuto(w);
    const tx = w && w.wallbox_transaktion !== null && w.wallbox_transaktion !== undefined && !["0", "unavailable", "unknown", ""].includes(String(w.wallbox_transaktion))
      ? String(w.wallbox_transaktion) : null;
    const modus = String(m.state);
    return { id: idModus, modus, optionen: Array.isArray(m.attributes && m.attributes.options) ? m.attributes.options : [],
      abfahrt: v && v.abfahrt !== null && v.abfahrt > jetzt ? v.abfahrt : null, start, steckt, offen: modus === "offen" && steckt === true, transaktion: tx };
  }

  // Der Plan in der Kachel Laden (lang) und am Handy (kurz); null, wo die Kachel bleibt wie bisher (sofort: dort laedt es oder pausiert
  // am Ziel). Ohne Start (nichts zu laden oder keine Abfahrt) nur "zur Abfahrt".
  _ladeplanKurz(lp, kurz) {
    const uhr = lp.start !== null ? zeitText(this._zone, lp.start, false) : null;
    if (lp.modus === "offen") return kurz ? "Frage" : "Frage offen";
    if (lp.modus === "abfahrt") return kurz ? uhr || "Abfahrt" : uhr ? `zur Abfahrt · ${uhr}` : "zur Abfahrt";
    if (lp.modus === "nicht") return kurz ? "nicht" : "gar nicht";
    return null;
  }

  // Die naechste Abfahrt als "heute 07:15", "morgen 07:15" oder "Di 07:15".
  _vorklimaWann(t) {
    if (t === null || t === undefined) return null;
    const [tag, uhr] = tagUndUhr(this._zone, t, this._uhr().datum);
    return `${tag || "heute"} ${uhr}`;
  }

  // Die Kachel Vorklima (seit 0.18.41; 23.11.; nach der Regel "Kachel zeigt wenig" nur die naechste Abfahrt, alles andere im Fenster):
  // laeuft gruen, "nicht angesteckt" rot (das Auto heizt dann aus dem Akku), geplant, wartet und von Hand gelb; ohne Zeit "aus".
  _vorklimaGruppe() {
    const v = this._vorklima();
    if (!v) return null;
    const wann = this._vorklimaWann(v.abfahrt), uhr = v.abfahrt === null ? null : zeitText(this._zone, v.abfahrt, false);
    const wort = VORKLIMA_WORT[v.status] || v.status;
    return { art: "vorklima", symbol: "thermometer", name: "Vorklima", an: v.status === "laeuft", rot: v.status === "nicht_angesteckt",
      geplant: ["geplant", "wartet", "von_hand"].includes(v.status), wert: v.status === "geplant" && wann ? wann : uhr && v.status !== "aus" ? `${wort} · ${uhr}` : wort,
      wertKurz: v.status === "nicht_angesteckt" ? "anstecken" : uhr && v.status !== "aus" ? uhr : wort };
  }

  // Der Standort (seit 0.18.8): die Quelle aus AUTO_STANDORT, standort: in der Konfiguration geht vor. Der Merkzettel gehoert zu den
  // Fahrten des Autos: ein anderer Tracker als der des Autos (Teileliste) und der Parkplatz liest ihn nur, wenn die Konfiguration ihn nennt.
  // "Jetzt" ist die Uhr der Karte (seit 0.18.13, fuer TRACKER_FAHRT_MS). Als der Parkplatz zaehlt seit 0.18.84 FOXhomes, auch umbenannt
  // (bis 0.18.83 auch die Vorlage von vor 0.18.83).
  _standortLage() {
    const eigen = (this._config && this._config.standort) || {};
    const ids = this._standortIds();
    const auto = [autoQuellen(this._hass, AUTO_QUELLEN_STANDORT).tracker, AUTO_STANDORT.parkplatz, teilId(this._hass, AUTO_STANDORT.parkplatz)]
      .filter(Boolean);
    if (eigen.tracker && !auto.includes(eigen.tracker) && !("merkzettel" in eigen)) ids.merkzettel = null;
    return { ids, s: standortLesen(this._hass, ids, this._uhr().datum.getTime()) };
  }

  // Die Karte im Bild der Seite (seit 0.18.19, 11.11.: zwischen den Ladewerten und dem Foto, leicht durchsichtig, 55 %):
  // hinter den Zahlen und vor dem Foto ein Ausschnitt um das Auto, darauf das Logo der Marke (markeMarker; ohne
  // Paket ein Punkt). Nur Bilder aus HAs Kachelzugang, keine bedienbare Karte: die iPads der Wand haben wenig Speicher, und die Karte im
  // Fenster gibt es schon. Der Ort kommt von derselben Quelle wie im Fenster (_standortLage), der Schluessel fuer die Kacheln ueber HAs
  // Leseverbindung (map_tiles/access_token, ueber _verlauf hoechstens alle 10 min neu; HA wechselt ihn alle 30 min und laesst zwei
  // gelten). Die Karte im Fenster zeichnet HA aus Vektorkacheln mit eigener Palette; hier liegen HAs Rasterkacheln mit HAs dunklem Filter,
  // dieselbe Gegend in etwas anderen Farben. Ohne Ort und ohne Schluessel steht nur der leere Platz, damit der Baum des Bildes gleich
  // gebaut bleibt. An der Wand aus zwei iPads seit 0.18.29 oben rechts neben dem Ladestand (13.11.), mit kleinerem Ausschnitt
  // (HELDKARTE_WAND, CSS .fh.teil .heldkarte). Seit 0.18.32 auch im Bild der Uebersicht, sobald die Spalte 520 px breit ist
  // (HELDKARTE_SPALTE, CSS .fh.spalte .heldkarte), seit 0.18.33 dort deckender, hoeher und weiter zur Mitte.
  _heldKarte() {
    const leer = '<div class="heldkarte" aria-hidden="true" hidden></div>';
    const { s } = this._standortLage();
    const z = s && this._hass ? this._hass.states[s.id] : null;
    const a = (z && z.attributes) || {};
    const lage = heldKarteLage(a.latitude, a.longitude, this._heldMitte, this._istTeil ? HELDKARTE_WAND : this._istSpalte ? HELDKARTE_SPALTE : HELDKARTE);
    if (!lage) return leer;
    const antwort = this._verlauf("kartenschluessel", { type: "map_tiles/access_token" });
    const schluessel = antwort.daten && typeof antwort.daten.token === "string" ? antwort.daten.token : "";
    if (!schluessel) return leer;
    this._heldMitte = lage.mitte;
    const bild = markeMarker(autoIcon(this._config), () => this._planen());
    const ort = (x) => `left:${x.links}px;top:${x.oben}px`;
    const kacheln = lage.kacheln.map((k) => `<img src="${schutz(kachelAdresse(HELDKARTE.zoom, k.x, k.y, schluessel))}" alt="" loading="lazy" decoding="async" draggable="false" style="${ort(k)}">`).join("");
    const marke = bild ? `<img class="kmarke" src="${schutz(bild)}" alt="" draggable="false" style="${ort(lage.marke)}">` : `<span class="kmarke leer" style="${ort(lage.marke)}"></span>`;
    return `<div class="heldkarte" aria-hidden="true"><div class="kbild"><div class="kbild2"><div class="kmitte"><div class="kkacheln">${kacheln}</div>${marke}</div></div></div><span class="kquelle">© OpenStreetMap</span></div>`;
  }

  // Die Kachel Standort: nur der Ort (seit wann steht im Fenster; zu fuenft ist die Kachel bei 620 px Kartenbreite rund 110 px
  // breit); ohne Ort "unbekannt" und kein Knopf; ohne Tracker und Parkplatz keine Kachel. Seit 0.18.13 faehrt der Tracker: dann
  // "faehrt · 48 km/h" (schmal nur das Tempo), hell wie eine laufende Ladung.
  _standortGruppe() {
    const g = this._standortGruppeOhneWaechter();
    const wa = g ? this._waechter() : null;
    return wa && wa.an ? { ...g, wacht: true, knopf: true, wert: `Wächter an · ${g.wert}`, wertKurz: "Wächter" } : g;
  }

  _standortGruppeOhneWaechter() {
    const { s } = this._standortLage();
    if (!s) return null;
    if (s.faehrt) return { art: "standort", symbol: "ort", name: "Standort", an: true, knopf: true,
      wert: s.tempo !== null ? `fährt · ${s.tempo} km/h` : "fährt", wertKurz: s.tempo !== null ? `${s.tempo} km/h` : "" };
    if (s.zuendung && s.ort !== null) return { art: "standort", symbol: "ort", name: "Standort", an: true, knopf: true, wert: standortText(s), wertKurz: "Zündung an" };
    return { art: "standort", symbol: "ort", name: "Standort", knopf: s.ort !== null, wert: s.kurz || s.ort || "unbekannt" };
  }

  // Der Auto-Waechter (seit 0.18.67): der Schalter aus HA; ohne ihn null (dann bleibt alles wie bisher), ohne an/aus "nicht erreichbar".
  _waechter() {
    const ids = { ...AUTO_WAECHTER, ...((this._config && this._config.waechter) || {}) };
    const id = einstellungId(this._hass, ids.schalter), z = id && this._hass ? this._hass.states[id] : null;
    if (!z) return null;
    const bekannt = z.state === "on" || z.state === "off";
    return { id, an: z.state === "on", unbekannt: !bekannt, seit: bekannt ? ms(z.last_changed) : null };
  }

  // Der km-Stand in der Uebersicht (seit 0.18.15, 09.11.):
  // rechts neben dem Balken, der dafuer kuerzer wird; die Reihe bleibt so hoch wie der Balken, das Bild waechst nicht. Ein
  // Kasten unter "online · Wallbox" lag im Entwurf in schmalen Spalten ueber der Reichweite am Ziel. Ohne Zahl wie bisher.
  _balkenReihe(balken, mitGruppen) {
    const { s } = this._standortLage();
    if (mitGruppen || !s || s.km === null) return balken;
    return `<div class="balkenreihe">${balken}<span class="kmneben">km-Stand <b>${schutz(komma(s.km, 1))}</b></span></div>`;
  }

  // Der km-Stand des Trackers oben in der Kachel Fahrtenbuch (seit 0.18.13, 09.11., zum Vergleich mit dem Auto):
  // mit einer Nachkommastelle wie der Sensor, die Zeit der letzten Meldung im Titel.
  // Ohne Zahl nichts.
  _kmPille() {
    const { s } = this._standortLage();
    if (!s || s.km === null) return "";
    const stand = s.stand === null ? null : messzeitText(this._zone, s.stand, this._uhr().datum);
    return `<span class="pille kmstand" title="${schutz(`km-Stand des Trackers${stand ? `, Stand ${stand}` : ""}`)}">km-Stand <b>${schutz(`${komma(s.km, 1)} km`)}</b></span>`;
  }

  // Laden und Ladeziel im Bild der Seite (seit 0.15.0, 04.11.):
  // unter den Kacheln, was die Fenster
  // Laden und Ladeziel zeigen: Zustand, Leistung, Strom, diese Ladung und Ladezeit, die eingestellte Ladeleistung, das Ladeziel und
  // wann es erreicht ist. Nur an der Wand aus zwei iPads, wo das Bild bis unten reicht: auf Handy und Mac bleiben alle vier Bilder
  // gleich hoch (30.10.). Bedienbar wie das Fenster (04.11.):
  // Start/Pause und Beenden nur durch Halten (_autoGehalten wie am Feld), die Ladeleistung in
  // Ampere-Stufen und das Ladeziel mit − und + und gaengigen Werten, gesendet eine Sekunde nach dem letzten Tipp (_stellSchritt).
  _autoDetails(w, katalog, { laedt, nebenArt = null, f, fertig, erreicht }) {
    const { status } = this._lage(w);
    const neueste = katalog ? this._ladungenDaten(w, katalog, this._uhr()).liste[0] : null;
    const diese = neueste && neueste.offen && ANGESTECKT.has(status) ? neueste : null;
    const l = f.leistung, stufen = this._stufen(f), lw = this._stellWunsch("leistung", f), lwert = lw !== null ? lw : l ? l.w : null;
    const stufe = l && lwert !== null ? stufen.find((x) => Math.abs(x.w - lwert) < 0.5) : null;
    const sch = this._autoSchalter(w, f);
    const halt = (art) => (this._halt && this._halt.schloss === art ? this._halt : null);
    const halteKnopf = (wert, befehl, symbol, wort, id) => {
      const h = halt(wert);
      return `<button type="button" class="adknopf halten${h ? " haelt" : ""}${h && h.voll ? " voll" : ""}${this._sendet === id ? " sendet" : ""}" data-anzeige="auto" data-wert="${wert}"
        data-halten="${befehl}" style="--halten:${POPUP_ZEITEN.halten_ms}ms" aria-label="${schutz(`${wort}: gedrückt halten`)}">${ic(symbol)}<span>${schutz(this._feldWort(true, id) || wort)}</span></button>`;
    };
    const still = (symbol, wort) => `<span class="adknopf still" aria-disabled="true">${ic(symbol)}<span>${schutz(wort)}</span></span>`;
    const start = !f.laden ? "" : sch.halten ? halteKnopf("start", sch.halten, sch.halten === "turn_off" ? "pause" : "start", sch.aktion, f.laden.id)
      : still("start", f.notaus ? "Not-Aus" : w.foxwallbox_status === "Frei" ? "kein Auto" : "Start");
    // Seit 0.18.16 ohne angestecktes Auto kein Knopf Beenden (keinAuto).
    const beenden = !f.beenden || keinAuto(w) ? "" : sch.beendbar ? halteKnopf("beenden", "press", "stecker", "Beenden", f.beenden.id) : still("stecker", "Beenden");
    const stell = (art, wert, text, aus) => `<button type="button" data-anzeige="stellen" data-wert="${art}:${wert}" aria-label="${schutz(text)}"${aus ? " disabled" : ""}>${wert > 0 ? "+" : "−"}</button>`;
    const leistungStell = l ? `<div class="adstell${lw !== null ? " wunsch" : ""}${this._sendet === l.id ? " sendet" : ""}" data-stell="leistung">
      ${stell("leistung", -1, "eine Ampere-Stufe weniger", stufen.length && lwert !== null && lwert <= stufen[0].w + 0.5)}<b>${schutz(leistung(lwert))}</b>
      ${stell("leistung", 1, "eine Ampere-Stufe mehr", stufen.length && lwert !== null && lwert >= stufen[stufen.length - 1].w - 0.5)}</div>` : "";
    const tipp = this._feldText(), tippZeile = tipp ? `<p class="feldtext adtipp" role="status">${schutz(tipp)}</p>` : "";
    const phasen = stufe ? `<small class="adphasen">${stufe.p}-phasig, ${stufe.a} A</small>` : "";
    const bedienung = start || beenden || leistungStell ? `<div class="adreihe">${start}${beenden}${phasen}${leistungStell}</div>` : "";
    // Das Wort wie in der Kachel Laden darueber ("kein Auto" statt "Frei", seit 0.8.13), beim Laden das von FOXcore.
    const zustand = f.notaus ? "Not-Aus" : laedt ? FOX_WORTE[w.foxwallbox_status] || WALLBOX_WORTE[status] || "lädt" : ladenKurz(w);
    // Seit der letzten Ladung und wie lange es noch reicht (seit 0.15.3), klein unter den Kacheln.
    const rn = this._reicht(this._uhr());
    const reicht = rn ? `<div class="adreicht" data-feld="details-reicht"><span><b>${schutz(rn.kopf)}</b> ${schutz(rn.werte)}</span>
      <span><b>Reicht noch</b> ${schutz(rn.reicht)}${rn.bis ? ` (${schutz(rn.bis)})` : ""}</span></div>` : "";
    // Nachladen (seit 0.18.4): ein Halte-Knopf unter "Seit letzter Ladung", nur wenn HA etwas nachzuladen meldet; bei Not-Aus still.
    const n = this._nachladen();
    const nachladen = !n ? "" : `<div class="adreihe adnach">${f.notaus ? still("ladesaeule", "Nachladen")
      : halteKnopf("nachladen", "press", "ladesaeule", n.wort, n.knopf)}</div>`;
    const laden = `<div class="adfeld adladen${laedt ? " an" : nebenArt === "heizt" ? " warm" : ""}" data-feld="details-laden">
      <div class="adkopf">${ic("ladesaeule")}<b>Laden</b><span class="zustand${laedt ? " laeuft" : f.notaus ? " fehler" : nebenArt === "heizt" ? " warm" : ""}">${schutz(zustand)}</span>
        <small>${schutz(diese ? `diese Ladung seit ${zeitText(this._zone, diese.ab ?? diese.start, false)}` : "")}</small></div>
      ${this._ladevorgangMinis(w, diese && diese.dauerMin !== null && diese.dauerMin !== undefined ? dauerText(diese.dauerMin) : STRICH, diese)}
      ${reicht}${nachladen}${bedienung}${tippZeile}</div>`;
    const zi = f.ziel, zw = this._stellWunsch("ziel", f), zwert = zw !== null ? zw : zi ? zi.wert : null;
    const [zUnten, zOben] = zi ? [zi.min !== null && zi.min !== undefined ? zi.min : 1, zi.max !== null && zi.max !== undefined ? zi.max : 100] : [1, 100];
    const zielStell = zi && zi.wert !== null && zi.auto ? `<div class="adgross">${schutz(`${Math.round(zi.wert)} %`)}</div>`
      : zi && zi.wert !== null ? `<div class="adstell gross${zw !== null ? " wunsch" : ""}${this._sendet === zi.id ? " sendet" : ""}" data-stell="ziel">
      ${stell("ziel", -1, "ein Prozent weniger", zwert !== null && zwert <= zUnten)}<b>${schutz(`${Math.round(zwert)} %`)}</b>${stell("ziel", 1, "ein Prozent mehr", zwert !== null && zwert >= zOben)}</div>
      <div class="adschnell">${ZIEL_SCHNELL_FELD.filter((x) => x >= zUnten && x <= zOben).map((x) => `<button type="button" data-anzeige="stellen" data-wert="ziel:=${x}"
        aria-pressed="${zwert !== null && Math.round(zwert) === x}">${x}</button>`).join("")}</div>` : "";
    // Wann es erreicht ist und wie lange noch, untereinander: das Feld ist schmal.
    const wann = fertig ? `erreicht ${fertig.wann}${fertig.rest ? `\nnoch ${fertig.rest}` : ""}` : erreicht ? "erreicht" : laedt ? "" : "lädt gerade nicht";
    const ziel = zi ? `<div class="adfeld adziel" data-feld="details-ziel"><div class="adkopf">${ic("flagge")}<b>Ladeziel</b>${zi.auto ? "<small>im Auto</small>" : ""}</div>
      ${zielStell || `<div class="adgross">${STRICH}</div>`}${wann ? `<small class="adfuss">${schutz(wann).replace("\n", "<br>")}</small>` : ""}</div>` : "";
    return `<div class="autodetails${ziel ? "" : " ohneziel"}">${laden}${ziel}</div>`;
  }

  // Ein Schritt an der Ladeleistung (eine Ampere-Stufe) oder am Ladeziel (ein Schritt des Reglers, "=80" genau dorthin) im Feld der
  // Wand (seit 0.15.0): der Wunsch steht sofort da und geht POPUP_ZEITEN.soll_ms nach dem letzten Tipp als ein number.set_value
  // hinaus, nur in den Grenzen und nur, wenn er sich vom Eingestellten unterscheidet; er gilt, bis HA ihn meldet, hoechstens 10 s.
  _stellSchritt(art, wert) {
    const f = this._fox();
    this._stellen = this._stellen || {};
    this._stellUhren = this._stellUhren || {};
    if (art === "leistung") {
      if (!f.leistung || ![1, -1].includes(Number(wert))) return;
      const stufen = this._stufen(f), wunsch = this._stellWunsch("leistung", f), von = wunsch !== null ? wunsch : f.leistung.w;
      if (von === null) return;
      const ziel = Number(wert) > 0 ? stufen.find((x) => x.w > von + 0.5) : [...stufen].reverse().find((x) => x.w < von - 0.5);
      if (!ziel) return;
      this._stellen.leistung = { w: ziel.w, gesendet: false };
    } else if (art === "ziel") {
      const z = f.ziel;
      if (!z || z.wert === null || z.auto) return;
      const unten = z.min !== null && z.min !== undefined ? z.min : 1, oben = z.max !== null && z.max !== undefined ? z.max : 100, schritt = z.schritt > 0 ? z.schritt : 1;
      const wunsch = this._stellWunsch("ziel", f), von = wunsch !== null ? wunsch : z.wert;
      const genau = String(wert).startsWith("=");
      const roh = genau ? Number(String(wert).slice(1)) : [1, -1].includes(Number(wert)) ? von + Number(wert) * schritt : NaN;
      if (!Number.isFinite(roh)) return;
      const neu = Math.min(oben, Math.max(unten, Math.round(roh / schritt) * schritt));
      if (!genau && neu === von) return;
      this._stellen.ziel = { w: neu, gesendet: false };
    } else return;
    clearTimeout(this._stellUhren[art]);
    this._stellUhren[art] = setTimeout(() => this._stellSenden(art), POPUP_ZEITEN.soll_ms);
    this._zeichnen();
  }

  _stellSenden(art) {
    const f = this._fox(), w = this._stellen && this._stellen[art], e = art === "leistung" ? f.leistung : f.ziel;
    if (!w || !e || e.auto) return;
    const jetzt = art === "leistung" ? e.w : e.wert;
    const gilt = art !== "leistung" || this._stufen(f).some((x) => Math.abs(x.w - w.w) < 0.5);
    if (!gilt || (jetzt !== null && Math.abs(jetzt - w.w) < 0.5)) {
      this._stellen[art] = null;
      if (!gilt) this._hinweisSetzen(`Ladeleistung: ${leistung(w.w)} ist keine Stufe mehr – nicht gesendet`, e.id);
      this._zeichnen();
      return;
    }
    Object.assign(w, { gesendet: true, bis: Date.now() + 10000 });
    this._feldRufen("number", "set_value", { entity_id: e.id, value: w.w });
  }

  _stellWunsch(art, f = this._fox()) {
    const w = this._stellen && this._stellen[art];
    if (!w) return null;
    const e = art === "leistung" ? f.leistung : f.ziel, jetzt = e ? (art === "leistung" ? e.w : e.wert) : null;
    if (w.gesendet && ((jetzt !== null && Math.abs(jetzt - w.w) < 0.5) || Date.now() > w.bis)) {
      this._stellen[art] = null;
      return null;
    }
    return w.w;
  }

  // Leistung, Strom und kWh dieser Ladung (bis 0.11.3 die Kachel Ladevorgang, seit 0.12.0 im Fenster Laden), dazu die Dauer. Seit
  // 0.18.46 zaehlt "Diese Ladung" nur das Laden: die Box minus Klimatisierung und Nebenverbrauch dieser Ladung (diese aus _ladungenDaten,
  // mitToepfen); wurde klimatisiert, steht darunter orange "dazu Klimatisierung". Ohne die Toepfe wie bisher alles der Box.
  // Seit 0.18.63 nach einem Neustart von HA mitten in der Ladung (ladungen, davor): der Zaehler der Box beginnt dann neu, "Diese Ladung"
  // zaehlt den Stand vor dem Neustart mit. Nur solange der Zaehler seitdem nicht zuruecksprang: der Verlauf ist bis zu 10 min alt, und eine
  // neue Sitzung bekaeme sonst den Stand der alten.
  _ladevorgangMinis(w, dauer = null, diese = null) {
    const klima = diese && diese.heizen >= 0.005 ? diese.heizen : 0, neben = diese && diese.neben ? diese.neben : 0;
    const live = w.wallbox_sitzung_kwh, davor = diese && diese.davor && live >= diese.kwh - diese.davor - 0.01 ? diese.davor : 0;
    const box = live === null || live === undefined ? null : live + davor, geladen = box === null ? null : Math.max(0, box - klima - neben);
    return `<div class="minis${dauer !== null ? " vier" : ""}">${this._mini("Leistung", leistung(w.wallbox_w), "akzent")}${this._mini("Strom", w.wallbox_strom_a === null ? STRICH : `${komma(w.wallbox_strom_a, 1)} A`)}${this._mini("Diese Ladung", kwh(geladen, 2))}${dauer !== null ? this._mini("Ladezeit", dauer) : ""}</div>${klima ? `<p class="mklima">${ic("thermometer")}${schutz(`dazu Klimatisierung ${kwh(klima, 2)}`)}</p>` : ""}`;
  }

  // Die Seite FOXcar wie die Zentrale (seit 0.12.0): im Bild die Kacheln, darunter die Ladungen der letzten 7 Tage (in der breiten
  // Spalte, dort je Ladung eine Zeile), die Kosten (heute, Woche, Monat, dazu die kWh im Zeitraum) und die Kurve des Ladestands.
  // Ladevorgang, Wallbox heute und Wallbox-Status stehen seitdem in den Fenstern Laden und Wallbox.
  _inhalt(w, katalog, uhr) {
    const t = this._stuecke(w, katalog, uhr);
    return `${t.held}${t.leiste}<div class="raster drei auto">${t.kosten}${t.ladungen}${t.ladestand}${t.fahrten}</div>`;
  }

  // An der Wand aus zwei iPads (seit 0.14.0): links das Bild mit den Kacheln und die Ladungen, rechts Kosten, Ladestand und
  // Fahrtenbuch.
  _teile(w, katalog, uhr) {
    const t = this._stuecke(w, katalog, uhr);
    // Seit 0.15.0 rechts die Leiste des Rueckblicks mit Kosten und Fahrtenbuch; die Kurve des Ladestands steht an der Wand nicht
    // (Handy und Mac zeigen sie): mit ihr waere die Seite kleiner als der Start.
    return { links: `${t.held}<div class="raster">${t.ladungen}</div>`, rechts: `${t.leiste}<div class="raster">${t.kosten}${t.fahrten}</div>` };
  }

  _stuecke(w, katalog, uhr) {
    const f = this._zeitraumF(uhr), fb = this._fahrtenImZeitraum(uhr, f);
    if (fb) fb.ab = this._abWallbox(katalog, uhr, f, fb);
    return { held: this._autoHeld(w, true, katalog), leiste: this._rueckleiste(uhr), ladungen: this._ladungenKachel(w, katalog, uhr, f),
      kosten: this._kostenKachel(katalog, uhr, f, fb), ladestand: this._ladestandKachel(w, uhr), fahrten: this._fahrtenbuchKachel(uhr, f, fb) };
  }

  // --- Rueckblick (seit 0.15.0, Abschnitt RUECKBLICK oben) ----------------------------------------------------------------------
  // Ein Zeitraum fuer die ganze Seite: die Zeitleiste waehlt Tag, Woche, Monat oder Jahr und blaettert mit ‹ und › zurueck und vor;
  // Kosten, Ladungen und Fahrtenbuch folgen ihm, der Ladestand bleibt bei den letzten 24 Stunden (er gehoert zu "jetzt", wie das
  // Bild). An der Wand aus zwei iPads kommt der Zeitraum aus dem Helfer der Wand (die Uebersichtskarte reicht ihn als _wandZeit
  // herein), damit beide iPads dasselbe zeigen und dieselbe Groesse waehlen.
  // An der Wand gilt nur der Zeitraum aus dem Helfer, ohne ihn die Vorgabe: ein eigener Stand des iPads, das getippt hat, blieb
  // sonst stehen, wenn der Helfer zurueckgesetzt wird, und die beiden iPads zeigten Verschiedenes (gefunden im Pruefstand 04.11.).
  get _zeitraum() {
    if (this._wandZeit && ZEITRAEUME.includes(this._wandZeit.z)) return this._wandZeit.z;
    if (wandHaelfte(this._config)) return ZEITRAEUME.includes(this._config.zeitraum) ? this._config.zeitraum : this.standardZeitraum;
    return super._zeitraum;
  }

  get _versatz() {
    if (this._wandZeit) return this._wandZeit.v || 0;
    if (wandHaelfte(this._config)) return 0;
    const v = Number(this._versatzLokal !== undefined ? this._versatzLokal : this._config && this._config.versatz);
    return Number.isFinite(v) && v > 0 ? Math.floor(v) : 0;
  }

  _zeitraumF(uhr, versatz = this._versatz) {
    return zeitraumFaecher(this._zone, uhr.datum, this._zeitraum, versatz);
  }

  _klick(ereignis) {
    const knopf = ereignis.target && ereignis.target.closest ? ereignis.target.closest("button[data-anzeige]") : null;
    const art = knopf ? knopf.dataset.anzeige : "";
    if (art === "stellen") {
      if (knopf.disabled || this._klickGeschluckt()) return;
      const [was, wert] = String(knopf.dataset.wert).split(":");
      this._stellSchritt(was, wert);
      return;
    }
    if (art === "zeitraum" || art === "versatz") {
      if (knopf.disabled) return;
      const z = art === "zeitraum" ? knopf.dataset.wert : this._zeitraum;
      const v = art === "zeitraum" ? 0 : Math.max(0, Math.floor(Number(knopf.dataset.wert) || 0));
      if (!ZEITRAEUME.includes(z)) return;
      if (wandHaelfte(this._config)) {
        this._wandZeit = { z, v };
        this.dispatchEvent(new CustomEvent("foxhome-rueckblick", { detail: { z, v }, bubbles: true, composed: true }));
      } else {
        this._gewaehlt = z;
        this._versatzLokal = v;
      }
      this._planen();
      return;
    }
    if (art === "fahrten") {
      const auf = knopf.dataset.wert === "alle";
      if (auf && wandHaelfte(this._config)) {
        const liste = this.shadowRoot && this.shadowRoot.querySelector(".ftage");
        this._fahrtenHoehe = liste ? liste.offsetHeight : 0;
      }
      this._fahrtenAlle = auf ? `${this._zeitraum}:${this._versatz}` : null;
      this._planen();
      if (!auf && typeof requestAnimationFrame === "function") requestAnimationFrame(() => {
        const k = this.shadowRoot && this.shadowRoot.querySelector(".fmehr");
        if (k && k.scrollIntoView) k.scrollIntoView({ block: "nearest" });
      });
      return;
    }
    super._klick(ereignis);
  }

  _rueckleiste(uhr) {
    const f = this._zeitraumF(uhr), v = this._versatz;
    const ab = this._rueckblickAb;
    const geht = this._zeitraumF(uhr, v + 1).ende.getTime() > ab;
    return `<div class="rueckleiste" role="group" aria-label="Rückblick">${this._reiter()}
      <div class="blaettern"><button type="button" data-anzeige="versatz" data-wert="${v + 1}" aria-label="früher"${geht ? "" : " disabled"}>${ic("zurueck")}</button>
        <div class="zeitname"><b>${schutz(f.name)}</b>${f.spanne ? `<small>${schutz(f.spanne)}</small>` : ""}</div>
        <button type="button" data-anzeige="versatz" data-wert="${Math.max(0, v - 1)}" aria-label="später"${v > 0 ? "" : " disabled"}>${ic("vor")}</button></div>
      ${v > 0 ? `<button type="button" class="jetztknopf" data-anzeige="versatz" data-wert="0">${schutz(JETZT_WORT[this._zeitraum])}</button>` : ""}</div>`;
  }

  // Der Zaehler der Wallbox im Zeitraum: Tag und Woche aus Stunden (fuer die Ladungen), Monat und Jahr aus Tagen; je Fach summiert.
  // Seit 0.18.5 (05.11.: live statt stuendlich) zaehlt
  // im laufenden Zeitraum der Zaehler von jetzt mit: zur Statistik (volle Stunden) kommt, was er seit dem Ende ihrer juengsten Zeile
  // zaehlte (zaehlerSeit), ins jetzige Fach. Die Box meldet beim Laden etwa jede Minute. Dafuer fragt die Karte dort auch den Stand
  // (state) und eine Stunde vor dem Anfang mit, damit auch die erste Stunde eines Zeitraums einen Bezug hat (die Zeile davor faellt aus
  // den Faechern). Gerechnet wird gegen die Zeile, die die Karte gerade hat: Auch eine bis zu 10 min alte Antwort ergibt die richtige
  // Summe; nur kurz nach einer vollen Stunde liegt deren Rest im jetzigen Fach statt im vorigen. live sagt, ob es gelang.
  _zaehlerZeitraum(katalog, f) {
    const periode = f.zeitraum === "tag" || f.zeitraum === "woche" ? "hour" : "day";
    const live = f.versatz === 0;
    const st = live
      ? this._statistik(`rb:${periode}:${f.anfang.getTime()}:${f.ende.getTime()}:live`, katalog || [], ["wallbox_zaehler_kwh"], "change",
        new Date(f.anfang.getTime() - 3600000), periode, f.ende, ["change", "state"])
      : this._statistik(`rb:${periode}:${f.anfang.getTime()}:${f.ende.getTime()}`, katalog || [], ["wallbox_zaehler_kwh"], "change", f.anfang, periode, f.ende);
    const ab = this._rueckblickAb;
    const zeilen = st.paare.length ? reihe(st.daten, st.paare[0][1], "change").filter((z) => f.fach(z.start) >= 0 && z.start >= ab) : [];
    const werte = aufFaecher(zeilen, f, 1);
    const id = st.paare.length ? st.paare[0][1] : null;
    const plus = live && id && st.daten ? zaehlerSeit(st.daten, id, this._hass && this._hass.states[id]) : null;
    if (plus !== null && plus > 0 && f.jetzt >= 0 && f.jetzt < werte.length) werte[f.jetzt] = (werte[f.jetzt] || 0) + plus;
    return { zeilen, werte, summe: summe(werte), fehler: st.fehler, liest: !st.daten && !st.fehler, spruenge: zeilen.filter((z) => z.sprung).length,
      live: plus !== null, plus: plus !== null && plus > 0 && f.jetzt >= 0 && f.jetzt < werte.length ? plus : 0 };
  }

  // Die Kosten (seit 0.12.0, 03.11.: geladene kWh mal Arbeitspreis, fuer heute, Woche und Monat): die Aenderung des Zaehlers
  // der Wallbox aus der Langzeitstatistik (volle Stunden) mal dem festen Arbeitspreis. Seit 0.15.0 im Zeitraum des Rueckblicks: der
  // Zeitraum, der davor und je 100 km, darunter seine Saeulen. Je 100 km seit 0.18.20 der Verbrauch ab Wallbox im selben Zeitraum mal
  // Arbeitspreis (Abschnitt VERBRAUCH AB WALLBOX; bis 0.18.19 der aus dem Akku, ohne Ladeverlust und Stand), unter grob_km mit "≈"
  // und blass, unter ab_km ein Strich. Darunter die kWh je 100 km und "ab Wallbox" in zwei Zeilen: "30,9 kWh/100 km ab Wallbox" in
  // einer Zeile passte nur an der Wand ganz ins Feld (bei 1280 px 153 von 118 px, am XXL von 109 px), "25,7 kWh" passt auch am Handy.
  _kostenKachel(katalog, uhr, f, fb) {
    const fv = this._zeitraumF(uhr, f.versatz + 1);
    const a = this._zaehlerZeitraum(katalog, f), b = this._zaehlerZeitraum(katalog, fv);
    // Seit 0.18.65 jede Stunde (Monat und Jahr jeder Tag) mit dem Preis, der in ihr galt, was seit der juengsten Zeile dazukam mit dem von
    // jetzt (_preise, kostenMitPreis). Solange der Preisverlauf gelesen wird, ein Strich.
    const periode = (g) => (g.zeitraum === "tag" || g.zeitraum === "woche" ? "hour" : "day");
    const pa = this._preise(f.anfang, f.ende, periode(f), f.versatz === 0), pb = this._preise(fv.anfang, fv.ende, periode(fv), false);
    const kosten = (z, pr) => (z.summe === null || z.summe === undefined || pr.liest ? null : kostenMitPreis(z.zeilen, pr, z.plus));
    const ka = kosten(a, pa), kb = kosten(b, pb);
    // Die Preise im Zeitraum als Text (jede Zeile bis jetzt, im laufenden auch der von jetzt): im Kopf die des gewaehlten Zeitraums, im Feld
    // des Zeitraums davor seine, wenn sie anders sind ("zu 30,00 ct").
    const bisJetzt = (g) => Math.min(g.ende.getTime(), uhr.datum.getTime()) - 1;
    const spanne = (z, pr, g, live) => (pr.liest ? null : preisSpanne([...z.zeilen.map((x) => preisAn(pr, x.start)), ...(live ? [pr.jetzt] : []),
      ...(z.zeilen.length || live ? [] : [preisAn(pr, bisJetzt(g))])]));
    const sa = spanne(a, pa, f, f.versatz === 0), sb = spanne(b, pb, fv, false);
    const ab = fb ? fb.ab : null, mit = Boolean(ab) && ab.zustand === "wert", grob = mit && ab.grob;
    // Seit 0.18.47 je 100 km wieder mit allem, was geladen werden muss (wertMit: Fahren, Klimatisierung, Standzeiten; 24.11.:
    // auch Standzeiten kosten Geld); 0.18.46 rechnete hier ohne Klimatisierung. Gross im Fahrtenbuch bleibt ohne (A).
    // Seit 0.18.65 mit dem mittleren Preis des Zeitraums (Kosten durch kWh), ohne kWh mit dem Preis an seinem Ende.
    const mittel = ka !== null && a.summe > 0 ? (ka * 100) / a.summe : pa.liest ? null : preisAn(pa, bisJetzt(f));
    const je100 = mit && mittel !== null ? (ab.wertMit * mittel) / 100 : null;
    const unter = !ab || ab.zustand === "keine" ? "ohne Fahrt" : mit ? `${komma(ab.wertMit, 1)} kWh` : ab.zustand === "kurz"
      ? `unter ${abWallboxKonfig(this._config).ab_km} km` : ab.zustand === "liest" ? "wird gelesen …" : "ohne Wert";
    const feld = (wort, haupt, unter, blass = false, zusatz = "") => `<div class="kosten1${blass ? " grob" : ""}"><small>${schutz(wort)}</small><b>${schutz(haupt)}</b><span>${schutz(unter)}</span>${zusatz ? `<span class="kzusatz">${schutz(zusatz)}</span>` : ""}</div>`;
    const felder = feld(f.name, euro(ka), kwh(a.summe, 1)) + feld(fv.name, euro(kb), kwh(b.summe, 1), false, sb && sb !== sa ? `zu ${sb}` : "")
      + feld("je 100 km", `${grob ? "≈ " : ""}${euro(je100)}`, unter, grob, mit ? "ab Wallbox" : "");
    const stunden = f.zeitraum === "tag" || f.zeitraum === "woche";
    const bis = f.versatz === 0 && stunden && a.zeilen.length ? Math.max(...a.zeilen.map((z) => z.start)) + 3600000 : null;
    // Seit 0.18.5 "bis jetzt", wenn der Zaehler von jetzt mitzaehlt; sonst wie bisher die vollen Stunden (Tag und Woche).
    const fuss = `Zähler der Wallbox${a.live ? ", bis jetzt" : bis !== null ? `, volle Stunden bis ${zeitText(this._zone, bis, false)} Uhr` : ""}`
      + (pa.fehler ? " · Preisverlauf nicht lesbar, gerechnet mit dem Preis von jetzt" : "");
    const fehlt = a.fehler ? "Verlauf nicht lesbar" : a.liest ? "wird gelesen …" : a.spruenge ? this._spruenge(a.spruenge) : null;
    const kopf = sa !== null ? `${sa} je kWh${sa.includes("–") ? "" : ", fest"}` : pa.liest ? "Preise werden gelesen …" : "ohne Arbeitspreis";
    return `<div class="kachel">${this._kopf("zaehler", "Kosten", schutz(kopf))}
      <div class="kosten">${felder}</div>
      ${saeulen({ werte: a.werte, marken: f.marken, titel: f.titel, jetzt: f.jetzt, hoehe: 64, fehlt })}
      <div class="fuss">${schutz(fuss)}</div></div>`;
  }

  // Die Ladungen (seit 0.12.0, 03.11.: wann, wie viele kWh, wie lange, was es kostete): je Ladung der Tag, von und
  // bis, die Dauer, kWh und Euro, eine, die gerade laedt, "bis jetzt". Seit 0.15.0 im Zeitraum des Rueckblicks: heute und diese Woche
  // genau aus dem Verlauf (ladungen), fruehere Tage und Wochen auf die Stunde aus der Statistik (ladungenAusStunden), im Monat die
  // Tage mit Ladung, im Jahr die Monate. An der Wand hoechstens vier Zeilen, sonst acht, dann die Zahl aller.
  // Seit 0.18.46 heisst die Kachel "Verbrauch" (Wallbox-Chat 23.11., Punkt 2 "Heizen erfassen"; "ab Wallbox" ohne Heizen gross,
  // mit "Klimatisierung" statt "Heizen"): je Zeile rechts das Laden in kWh und Euro;
  // wurde dabei klimatisiert, darunter orange "Klimatisierung" mit kWh und Euro; nur Klimatisierung (etwa die Vorklimatisierung am Kabel,
  // eine eigene Sitzung der Box) steht orange rechts. Unten "zusammen" (ab zwei Zeilen oder mit Klimatisierung), der Nebenverbrauch klein
  // im Fuss. Die laufende Woche je Ladung (die Toepfe vom Beginn bis zur naechsten, mitToepfen), fruehere Tage und Wochen auf die Stunde
  // aus der Statistik, Monat und Jahr je Tag oder Monat (die Box minus die Toepfe am selben Fach).
  _ladungenKachel(w, katalog, uhr, f) {
    // Seit 0.18.65 jede Zeile mit ihrem Preis p: eine Ladung mit dem ihrer Stunden (nach kWh gewogen, preisGewogen), im Monat und Jahr der
    // Tag oder Monat mit dem seiner Tage (preisJeFach); "zusammen" und der Nebenverbrauch sind die Summen der Euro.
    const eur = (x, p) => (p === null || p === undefined || x === null || x === undefined ? null : (x * p) / 100);
    const max = wandHaelfte(this._config) ? 4 : 8;
    const zone = this._zone, zeit = (t) => zeitText(zone, t, false);
    let posten = [], fehler = null, liest = false, wort = ["Sitzung", "Sitzungen"], zusatz = "";
    if (f.zeitraum === "tag" || f.zeitraum === "woche") {
      if (f.versatz === 0) {
        const d = this._ladungenDaten(w, katalog, uhr);
        fehler = d.fehler;
        liest = !d.daten && !d.fehler;
        posten = d.liste.filter((l) => (l.laeuft ? uhr.datum.getTime() : l.ende) >= f.anfang.getTime());
        // Die Stunden der Box, so weit der Verlauf zurueckreicht (sieben Tage), und ihre Preise; die laufende Stunde zum Preis von jetzt. Ohne
        // Preisverlauf gilt ueberall der Preis von jetzt, dann fragt die Karte nichts davon.
        const anfang = mitternacht(this._zone, uhr.datum, 7), pr = this._preise(anfang, null, "hour", true), mitVerlauf = pr.verlauf && !pr.fehler;
        const zs = mitVerlauf ? this._zaehlerStunden(katalog, anfang) : { zeilen: [], liest: false, fehler: null };
        const plus = mitVerlauf && posten.some((l) => l.laeuft) ? this._zaehlerZeitraum(katalog, f).plus : 0;
        fehler = fehler || zs.fehler;
        liest = liest || zs.liest || pr.liest;
        posten = posten.map((l) => ({ ...l, p: preisGewogen(zs.zeilen, pr, l.start, l.laeuft ? uhr.datum.getTime() : l.ende, l.laeuft ? plus : 0) }));
      } else {
        const a = this._zaehlerZeitraum(katalog, f), tz = this._toepfeZeitraum(f);
        fehler = a.fehler || tz.fehler;
        liest = a.liest || tz.liest;
        posten = mitToepfen(ladungenAusStunden(a.zeilen), { heizen: (x, y) => mitBerichtigung(stundenZuwachs(tz.heizen, x, y), berichtigung(tz.berichtigungen, "heizen", x, y, true)),
          neben: (x, y) => mitBerichtigung(stundenZuwachs(tz.neben, x, y), berichtigung(tz.berichtigungen, "neben", x, y, true)) }, 0).reverse();
        const pr = this._preise(f.anfang, f.ende, "hour", false);
        liest = liest || pr.liest;
        posten = posten.map((l) => ({ ...l, p: preisGewogen(a.zeilen, pr, l.start, l.ende) }));
        zusatz = "auf die Stunde aus der Statistik";
      }
      posten = posten.map((l) => {
        const von = l.stunden ? `${zeit(l.start).slice(0, 2)}–${zeit(l.ende).slice(0, 2)} Uhr` : `${zeit(l.ab ?? l.start)}–${l.laeuft ? "jetzt" : zeit(l.ende)}`;
        const dauer = !l.stunden && l.dauerMin !== null && l.dauerMin !== undefined ? ` · ${dauerText(l.dauerMin)}` : "";
        return { ...l, titel: tagText(zone, l.ab ?? l.start, uhr.datum), unter: `${von}${dauer}`, stellen: l.stunden ? 1 : 2, ca: Boolean(l.stunden) };
      });
    } else {
      const a = this._zaehlerZeitraum(katalog, f), tz = this._toepfeZeitraum(f);
      fehler = a.fehler || tz.fehler;
      liest = a.liest || tz.liest;
      wort = f.zeitraum === "monat" ? ["Tag", "Tage"] : ["Monat", "Monate"];
      const pr = this._preise(f.anfang, f.ende, "day", f.versatz === 0), pf = preisJeFach(a.zeilen, f, pr, a.plus);
      liest = liest || pr.liest;
      const titel = (i) => {
        if (f.zeitraum === "jahr") return MONATE_LANG[i];
        const q = zeitteile(zone, new Date(f.anfang.getTime() + (i + 0.5) * 86400000));
        return `${WOCHENTAG[wochentag(q)]} ${zwei(q.day)}.${zwei(q.month)}.`;
      };
      posten = a.werte.map((wert, i) => ({ i, wert })).filter((x) => x.wert !== null && x.wert > 0.05).reverse().map(({ i, wert }) => {
        const heizen = mitBerichtigung(tz.werte.heizen[i] || 0, tz.korr.heizen[i] || 0), neben = mitBerichtigung(tz.werte.neben[i] || 0, tz.korr.neben[i] || 0);
        return { start: i, kwh: wert, heizen, neben, laden: Math.max(0, wert - heizen - neben), titel: titel(i), unter: "", stellen: 1, ca: false, p: pf[i] };
      });
    }
    // Seit 0.18.49 ohne Zeile, was nur Nebenverbrauch ist (Wallbox-Chat 24.11.: Box-Strom bei Ladeart aus geht nach 5 min in den
    // Nebenverbrauch, eine Sitzung kann nur daraus bestehen; Regel: nicht anzeigen, aber mitrechnen): er zaehlt im Fuss.
    posten = posten.map((l) => ({ ...l, eurLaden: eur(l.laden, l.p), eurHeizen: eur(l.heizen, l.p), eurNeben: eur(l.neben || 0, l.p) }));
    const sumEur = (liste, k) => liste.reduce((x, l) => (x === null || l[k] === null ? null : x + l[k]), 0);
    const nebenAlle = posten.reduce((x, l) => x + (l.neben || 0), 0), nebenEur = sumEur(posten, "eurNeben");
    posten = posten.filter((l) => !((l.laden || 0) < 0.005 && (l.heizen || 0) < 0.005));
    const anzahl = posten.length;
    const s = (k) => posten.reduce((x, l) => x + (l[k] || 0), 0);
    const zeile = (l, summe = false) => {
      const nurKlima = l.laden < 0.005 && l.heizen >= 0.005, mitKlima = l.laden >= 0.005 && l.heizen >= 0.005;
      const zahl = (x) => `${l.ca ? "≈ " : ""}${kwh(x, l.stellen)}`;
      const rechts = nurKlima ? `<span class="warm"><b>${schutz(zahl(l.heizen))}</b><small>${schutz(`Klimatisierung · ${euro(l.eurHeizen)}`)}</small></span>`
        : `<span><b>${schutz(zahl(l.laden))}</b><small>${schutz(`${mitKlima ? "Laden · " : ""}${euro(l.eurLaden)}`)}</small></span>`;
      const klima = mitKlima ? `<p class="lklima">${ic("thermometer")}<small>Klimatisierung</small><b>${schutz(zahl(l.heizen))}</b><small>${schutz(euro(l.eurHeizen))}</small></p>` : "";
      return `<div class="ladung${l.laeuft ? " an" : ""}${summe ? " summe" : ""}"${summe ? "" : ` data-ladung="${l.start}"`}><div><b>${schutz(l.titel)}</b>${l.unter ? `<small>${schutz(l.unter)}</small>` : ""}</div>${rechts}${klima}</div>`;
    };
    const zeilen = posten.slice(0, max).map((l) => zeile(l));
    const sum = { titel: "zusammen", unter: `${anzahl} ${anzahl === 1 ? wort[0] : wort[1]}`, laden: s("laden"), heizen: s("heizen"), stellen: 1, ca: posten.some((l) => l.ca),
      eurLaden: sumEur(posten, "eurLaden"), eurHeizen: sumEur(posten, "eurHeizen") };
    if (anzahl > 1 || sum.heizen >= 0.005) zeilen.push(zeile(sum, true));
    const inhalt = fehler ? `<div class="leer">Verlauf nicht lesbar</div>` : liest ? `<div class="leer">wird gelesen …</div>`
      : anzahl ? `<div class="ladungen">${zeilen.join("")}</div>` : `<div class="leer">in diesem Zeitraum keine Ladung</div>`;
    const neben = nebenAlle;
    const nb = this._toepfe().berichtigungen.filter((b) => b.ts >= f.anfang.getTime() && b.ts < f.ende.getTime()).length;
    const fuss = anzahl || neben >= 0.005 ? [anzahl > max ? `die letzten ${max} von ${anzahl}` : "", neben >= 0.005 ? `Nebenverbrauch ${kwh(neben, 2)}, ${euro(nebenEur)}`.replace(/ (?=kWh|€)/g, "\u00a0") : "", zusatz,
      nb ? `${nb} ${nb === 1 ? "Buchung" : "Buchungen"} berichtigt` : ""].filter(Boolean).join(" · ") : "";
    return `<div class="kachel">${this._kopf("liste", "Verbrauch", schutz(f.name))}${inhalt}${fuss ? `<div class="fuss">${schutz(fuss)}</div>` : ""}</div>`;
  }

  // Die Fahrten im Zeitraum (Abschnitt FAHRTENBUCH): die Termine ueber HAs Kalender-Schnittstelle, je Zeitraum eine Anfrage, im
  // jetzigen bis Mitternacht morgen, gelesen alle 10 Minuten. Aendert sich ein Merkzettel (eine Fahrt beginnt, endet oder hat ihren
  // km-Stand), sofort und danach zwei Minuten lang alle 30 s. Die Merkzettel zaehlen nur im jetzigen Zeitraum. Ohne Kalender null.
  // Seit 0.18.20 fuer die Messpunkte des Verbrauchs ab Wallbox eine Woche davor und bei vergangenen Zeitraeumen eine danach (hoechstens
  // bis Mitternacht morgen); alle: alle gelesenen Fahrten, aufsteigend. Liegt in der Woche davor keine Fahrt, fragt die Karte einmal bis
  // zum Beginn des Rueckblicks zurueck (vollstaendig, sobald die Fahrt davor oder der Beginn sicher ist).
  // Nachladen (seit 0.18.4): was HA nachzuladen meldet; nachladen in der Konfiguration nennt andere Helfer.
  _nachladen() {
    const f = this._fox(), z = f.ziel;
    let auto = null;
    if (z && z.auto) {
      const sz = this._schaetzungIds();
      const s = (this._hass && this._hass.states[sz.ladestand]) || null;
      // Seit 0.18.84 die Punkte je kWh als Attribut von FOXhomes Ladestand (bis 0.18.83 ein Helfer).
      auto = { ziel: z.wert, soc: s ? rohZahl(s.state) : null, k: ladestandAttribute(this._hass, sz.ladestand).punkte, frei: Boolean(f.laden) && f.laden.zustand === "off" };
    }
    return nachladenStand(this._hass, { ...AUTO_NACHLADEN, ...((this._config && this._config.nachladen) || {}) }, this._preisCt(), auto);
  }

  // Seit der letzten Ladung und wie lange es noch reicht (seit 0.15.3), fertig als Text: kopf ("Seit letzter Ladung", "Seit
  // Aufzeichnungsbeginn" oder, solange das Fahrtenbuch nicht gelesen ist, "Seit Di 03.11. 16:36"), wann, werte (Dauer · km · kWh),
  // reicht ("≈ 3 Tage") und bis ("bis 20 %"). null ohne die Helfer des Rechners. Fuer den Grund liest die Karte das Fahrtenbuch vom
  // Beginn des Rueckblicks bis ab (wie die Fahrten, hoechstens alle 10 Minuten und neu, wenn ab sich aendert).
  _reicht(uhr) {
    const r = reichtStand(this._hass, { ...AUTO_REICHT, ...((this._config && this._config.reicht) || {}) });
    if (!r) return null;
    let grund = r.seit ? r.seit.q : null;
    if (r.seit && !grund) {
      const kalender = this._fahrtenbuchIds().kalender;
      if (this._hass.states[kalender]) {
        const von = new Date(this._rueckblickAb), bis = new Date(r.seit.ab + 60000);
        const v = this._apiLesen(`reicht:${kalender}`, `calendars/${kalender}?start=${encodeURIComponent(von.toISOString())}&end=${encodeURIComponent(bis.toISOString())}`);
        if (Array.isArray(v.daten)) grund = reichtGrund(r.seit, v.daten.map((t) => ms(t && t.start && (t.start.dateTime || t.start.date))).filter((x) => x !== null));
      }
    }
    const s = r.seit;
    const kopf = !s ? "Seit letzter Ladung" : grund === "ladung" ? "Seit letzter Ladung" : grund === "beginn" ? "Seit Aufzeichnungsbeginn" : `Seit ${zeitText(this._zone, s.ab)}`;
    const werte = s ? [seitDauerText(uhr.datum.getTime() - s.ab), s.km !== null ? `${Math.round(s.km)} km` : null, s.kwh !== null ? `${komma(s.kwh, 1)} kWh` : null]
      .filter(Boolean).join(" · ") : STRICH;
    return { kopf, wann: s ? zeitText(this._zone, s.ab) : STRICH, werte, reicht: reichtText(r.tage), bis: r.reserve !== null ? `bis ${Math.round(r.reserve)} %` : "", grund };
  }

  _fahrtenImZeitraum(uhr, f) {
    const ids = this._fahrtenbuchIds();
    const st = (id) => (this._hass && this._hass.states[id]) || null;
    if (!st(ids.kalender)) return null;
    // Seit 0.18.84 die Merkzettel als Attribute der Fahrt (AUTO_FAHRTENBUCH); die Marke wechselt mit ihrem Inhalt.
    const fz = ids.fahrt ? st(ids.fahrt) : null, fa = (fz && fz.attributes) || {};
    const marke = fz ? `${merkzettelText(fa.laufend)}|${merkzettelText(fa.wartet)}` : "|";
    if (this._fahrtMarke !== undefined && this._fahrtMarke !== marke) {
      this._fahrtWechsel = Date.now();
      for (const [k, alt] of Object.entries(this._api_ || {})) if (k.startsWith(`fahrten:${ids.kalender}`) && !alt.laeuft) alt.zeit = 0;
    }
    this._fahrtMarke = marke;
    const frisch = Date.now() - (this._fahrtWechsel || 0) < 120000 ? 30000 : ZEHN_MINUTEN_MS;
    const t0 = f.anfang.getTime(), t1 = f.ende.getTime(), morgen = mitternacht(this._zone, uhr.datum, -1).getTime(), woche = 7 * 86400000;
    const ab = this._rueckblickAb;
    const von = Math.max(ab, t0 - woche), bis = f.versatz === 0 ? Math.max(t1, morgen) : Math.min(t1 + woche, morgen);
    const pfad = (a, b) => `calendars/${ids.kalender}?start=${encodeURIComponent(new Date(a).toISOString())}&end=${encodeURIComponent(new Date(b).toISOString())}`;
    const v = this._apiLesen(`fahrten:${ids.kalender}:${f.zeitraum}:${t0}`, pfad(von, bis), frisch);
    const nachBeginn = new Map();
    const dazu = (daten) => { for (const x of (Array.isArray(daten) ? daten : []).map(fahrt)) if (x && !nachBeginn.has(x.beginn)) nachBeginn.set(x.beginn, x); };
    dazu(v.daten);
    let vollstaendig = von <= ab || [...nachBeginn.keys()].some((b) => b < t0), vorher = null;
    if (Array.isArray(v.daten) && !vollstaendig) {
      vorher = this._apiLesen(`fahrtenvor:${ids.kalender}:${t0}`, pfad(ab, von));
      dazu(vorher.daten);
      vollstaendig = Array.isArray(vorher.daten);
    }
    // Seit 0.18.46: alle (fuer die Messpunkte) mit Fahrten und Standklimatisierung, im Zeitraum getrennt (fahrten, stand).
    const alle = [...nachBeginn.values()].filter((x) => istFahrt(x) || istStandzeit(x)).sort((x, y) => x.beginn - y.beginn);
    const punkte = alle.filter((x) => !istStandverbrauch(x));
    const drin = alle.filter((x) => x.beginn >= t0 && x.beginn < t1).reverse();
    const fahrten = drin.filter(istFahrt), stand = drin.filter(istStandzeit);
    return { v, vorher, alle, punkte, vollstaendig, fahrten, stand, sum: verbrauch30(fahrten), lf: f.versatz === 0 ? merkzettel(fa.laufend) : null,
      wt: f.versatz === 0 ? merkzettel(fa.wartet) : null, faktor: kmFaktor(fa.km_faktor) };
  }

  // Der Verbrauch ab Wallbox im Zeitraum (Abschnitt VERBRAUCH AB WALLBOX), fuer Fahrtenbuch und Kosten: zustand "wert" (dazu wert, grob,
  // geladen, korr, energie), "keine" (keine Fahrt), "kurz" (unter ab_km), "ohne" (mit grund), "liest" oder "fehler"; dazu die Punkte,
  // km und drin. Die Stunden des Zaehlers fragt die Karte nur um die beiden Punkte, dazwischen ganze Tage; liegen die keine zehn Tage
  // auseinander, alle Stunden in einer Anfrage. Gefragt wird mit Stand (state) fuer das, was der Zaehler seit der juengsten Zeile zaehlte
  // (zaehlerSeit, wie bei den Kosten), am laufenden Tag bis Mitternacht, damit die Anfrage nur taeglich wechselt. Die Zeit des Ankers
  // kommt aus seinem Helfer (timestamp), nie aus last_changed: das beginnt nach jedem Neustart von HA neu.
  _abWallbox(katalog, uhr, f, fb) {
    const leer = (zustand) => ({ zustand, drin: fb.fahrten, km: null, a: null, b: null });
    if ((fb.v && fb.v.fehler) || (fb.vorher && fb.vorher.fehler)) return leer("fehler");
    if (!Array.isArray(fb.v.daten) || !fb.vollstaendig) return leer("liest");
    const k = abWallboxKonfig(this._config, this._akkuNetto), zone = this._zone, jetzt = uhr.datum.getTime(), t0 = f.anfang.getTime(), t1 = f.ende.getTime();
    const st = (id) => (id && this._hass && this._hass.states[id]) || null;
    const zid = (this._paare(katalog || [], ["wallbox_zaehler_kwh"])[0] || [])[1] || null;
    const zst = st(zid), seit = zst ? ms(zst.last_changed) : null;
    const sz = this._schaetzungIds();
    const so = this._standortIds();
    // Seit 0.18.84 Anker und seine Zeit als Attribute von FOXhomes Ladestand (bis 0.18.83 zwei Helfer).
    const la = ladestandAttribute(this._hass, sz.ladestand), anker = la.anker;
    const ankerTs = la.ankerUm !== null && la.ankerUm > 0 ? la.ankerUm : null;
    const letzte = fb.punkte.reduce((m, x) => Math.max(m, x.ende !== null ? x.ende : x.beginn), -Infinity);
    const mitJetzt = f.versatz === 0 && !fb.lf && !fb.wt && anker !== null && anker > 0 && anker <= 100 && ankerTs !== null && ankerTs > letzte
      && seit !== null && ankerTs > seit;
    const ue = f.zeitraum === "jahr" ? uebernahmePunkt(k.uebernahme, zone) : null;
    const p = abWallboxPunkte(fb.punkte, t0, t1, { jetzt: mitJetzt ? { ts: ankerTs, soc: anker, km: reichweiteKm(st(teilId(this._hass, so.km))), jetzt: true } : null,
      uebernahme: ue && ue.ts >= t0 && ue.ts < t1 ? ue : null, offen: t1 > jetzt });
    const aus = (zustand, mehr = {}) => ({ zustand, ...p, ...mehr });
    if (!p.drin.some(istFahrt)) return aus("keine");
    if (k.punkte_je_kwh === null) return aus("ohne", { grund: "ohne Akkugröße" });
    if (p.km === null) return aus("ohne", { grund: "ohne km-Stand" });
    if (p.km < k.ab_km) return aus("kurz");
    if (!p.a || !p.b || !(p.b.ts > p.a.ts)) return aus("ohne", { grund: "ohne Ladestand an einer Grenze" });
    if (!zid) return aus("ohne", { grund: "ohne Zähler" });
    const tag0 = (t) => mitternacht(zone, new Date(t)).getTime(), tag1 = (t) => mitternacht(zone, new Date(t), -1).getTime();
    const fenster = (q) => (q.marke !== undefined ? null : q.jetzt ? [tag0(jetzt) - STUNDE_MS, tag1(jetzt)] : [tag0(q.fahrt.beginn) - STUNDE_MS, tag1(q.ts) + STUNDE_MS]);
    const d1 = p.a.marke !== undefined ? p.a.marke : tag1(p.a.ts), d2 = p.b.jetzt ? tag0(jetzt) : tag0(p.b.fahrt.beginn);
    const getrennt = d2 - d1 > 10 * 86400000;
    const fe = [fenster(p.a), fenster(p.b)].filter(Boolean);
    const gelesen = getrennt ? fe : [[Math.min(d1, ...fe.map((w) => w[0])), Math.max(...fe.map((w) => w[1]))]];
    const frage = (w, periode, typen) => this._statistik(`abwb:${periode}:${w[0]}:${w[1]}`, katalog, ["wallbox_zaehler_kwh"], "change", new Date(w[0]), periode,
      new Date(w[1]), typen);
    const stundenA = gelesen.map((w) => frage(w, "hour", ["change", "state"])), tageA = getrennt ? frage([d1, d2], "day", ["change"]) : null;
    const antworten = [...stundenA, ...(tageA ? [tageA] : [])];
    if (antworten.some((x) => x.fehler)) return aus("fehler");
    if (antworten.some((x) => !x.daten)) return aus("liest");
    const stunden = new Map();
    for (const x of stundenA) for (const r of reihe(x.daten, zid, "change")) stunden.set(r.start, r.wert);
    const jung = stunden.size ? Math.max(...stunden.keys()) + STUNDE_MS : -Infinity;
    let plus = zaehlerSeit(stundenA[stundenA.length - 1].daten, zid, zst);
    if (plus === null && seit !== null && seit <= jung) plus = 0;
    const z = { stunden, gelesen, tage: tageA ? new Map(reihe(tageA.daten, zid, "change").map((r) => [r.start, r.wert])) : null,
      t1: getrennt ? d1 : null, t2: getrennt ? d2 : null, jung, seit, plus };
    const w = abWallboxWert(p, z, k.punkte_je_kwh);
    // Liegt ein Punkt in der laufenden Stunde und zaehlte der Zaehler danach (eine Ladung gleich nach der Fahrt), steht die Zahl erst
    // mit der Zeile dieser Stunde fest.
    const offen = [p.a, p.b].some((q) => q.marke === undefined && !q.jetzt && Math.floor(q.ts / STUNDE_MS) * STUNDE_MS >= jung);
    if (!w || w.wert === null) return aus("ohne", { grund: offen ? "folgt zur vollen Stunde" : "ohne Zählerstand an einer Grenze" });
    // Seit 0.18.46 (24.11.: ohne Heizen gross): die Toepfe Klimatisierung und Nebenverbrauch zwischen denselben Marken wie der
    // Zaehler (Stunden um die Punkte, dazwischen Tage, mit dem Stand seit der juengsten Zeile), dazu die Standklimatisierung zwischen den
    // beiden Punkten in kWh der Box (standklimaBox, wie korr). wert ohne alle drei, energieMit und wertMit wie bis 0.18.45.
    const tp = this._toepfe(), tkat = [["heizen", tp.heizen], ["neben", tp.neben]].filter(([, id]) => id)
      .map(([name, entity_id]) => ({ name, entity_id, vorgaenger: tp.vor[name] }));
    const topf = { heizen: 0, neben: 0 };
    if (tkat.length) {
      const tfrage = (q, periode, typen) => this._statistik(`abwbt:${periode}:${q[0]}:${q[1]}`, tkat, tkat.map((x) => x.name), "change", new Date(q[0]), periode, new Date(q[1]), typen);
      const tStunden = gelesen.map((q) => tfrage(q, "hour", ["change", "state"])), tTage = getrennt ? tfrage([d1, d2], "day", ["change"]) : null;
      const ta = [...tStunden, ...(tTage ? [tTage] : [])];
      if (ta.some((x) => x.fehler)) return aus("fehler");
      if (ta.some((x) => !x.daten)) return aus("liest");
      for (const { name, entity_id: id, vorgaenger } of tkat) {
        const stunden = new Map();
        for (const x of tStunden) for (const r of reiheMit(x.daten, id, vorgaenger, "change")) stunden.set(r.start, r.wert);
        const q = zaehlerSeit(tStunden[tStunden.length - 1].daten, id, st(id)) || 0;
        const zt = { stunden, gelesen, tage: tTage ? new Map(reiheMit(tTage.daten, id, vorgaenger, "change").map((r) => [r.start, r.wert])) : null,
          t1: z.t1, t2: z.t2 };
        const [a0, q0] = w.ma === "jetzt" ? [z.jung, q] : [w.ma, 0], [a1, q1] = w.mb === "jetzt" ? [z.jung, q] : [w.mb, 0];
        const sm = zaehlerSumme(a0, a1, zt);
        // Seit 0.18.59 die Berichtigungen zwischen denselben Marken; an der Marke "jetzt" bis jetzt (auch was nach der juengsten Zeile liegt).
        const b0 = w.ma === "jetzt" ? Infinity : a0, b1 = w.mb === "jetzt" ? Infinity : a1;
        topf[name] = sm === null ? 0 : mitBerichtigung(sm + q1 - q0, berichtigung(tp.berichtigungen, name, b0, b1, true));
      }
    }
    const sk = standklimaBox(fb.punkte, p.a.ts, p.b.ts, k.punkte_je_kwh);
    const energie = w.energie - topf.heizen - topf.neben - sk.box;
    return aus("wert", { ...w, energieMit: w.energie, wertMit: w.wert, heizen: topf.heizen, neben: topf.neben, stand: sk, heizenAlle: topf.heizen + sk.box, energie,
      wert: p.km > 0 ? (energie / p.km) * 100 : null, grob: p.km < k.grob_km });
  }

  // Der Fuss zum Verbrauch ab Wallbox: die Rohwerte zum Nachrechnen (geladen, was davon noch im Akku ist oder dazu aus ihm kam, der
  // Ladestand an beiden Punkten), im laufenden Zeitraum ohne Anker bis zum letzten Punkt; mit der Uebernahme ihr Tag und die km nach dem
  // km-Stand; beginnt das Fahrtenbuch erst im Zeitraum, seit wann; unter grob_km der Hinweis des Entwurfs.
  _abFuss(ab, f, uhr) {
    if (!ab || ab.zustand === "keine") return "";
    const k = abWallboxKonfig(this._config), zone = this._zone;
    if (ab.zustand === "liest") return "ab Wallbox wird gelesen …";
    if (ab.zustand === "fehler") return "ab Wallbox: Verlauf nicht lesbar";
    if (ab.zustand === "kurz") return `ab Wallbox erst ab ${k.ab_km} km`;
    if (ab.zustand === "ohne") return `ab Wallbox ${ab.grund}`;
    const zahl = (x) => (Math.abs(x - Math.round(x)) < 1e-9 ? String(Math.round(x)) : komma(x, 1));
    const tag = (t) => { const q = zeitteile(zone, new Date(t)); return `${zwei(q.day)}.${zwei(q.month)}.`; };
    const gleich = Math.abs(ab.korr) < 0.05;
    const akku = gleich ? `Akku gleich (${zahl(ab.a.soc)} %)` : `${ab.korr < 0 ? `davon ${komma(-ab.korr, 1)} kWh noch im` : `dazu ${komma(ab.korr, 1)} kWh aus dem`} Akku (${zahl(ab.a.soc)} → ${zahl(ab.b.soc)} %)`;
    const ue = ab.a.uebernahme ? ` seit der Übernahme am ${tag(ab.a.ts)} mit ${zahl(ab.a.soc)} %${ab.a.km !== null ? ` und etwa ${zahl(ab.a.km)} km` : ""}` : "";
    const bis = f.versatz === 0 && !ab.b.jetzt ? ` bis ${tagText(zone, ab.b.ts, uhr.datum)} ${zeitText(zone, ab.b.ts, false)}` : "";
    // Seit 0.18.46: geladen ohne Klimatisierung und Nebenverbrauch (beide genannt), die Standklimatisierung in Punkten und kWh der Box.
    const ohne = [ab.heizen >= 0.05 ? `Klimatisierung ${komma(ab.heizen, 1)} kWh` : "", ab.neben >= 0.005 ? `Nebenverbrauch ${komma(ab.neben, 2)} kWh` : ""].filter(Boolean);
    const teile = [`ab Wallbox${ab.heizenAlle >= 0.05 ? " ohne Klimatisierung" : ""}${ue}${bis}: ${komma(Math.max(0, ab.geladen - (ab.heizen || 0) - (ab.neben || 0)), 1)} kWh geladen${ohne.length ? ` (${ohne.join(" und ")} nicht gezählt)` : ""}, ${akku}${ab.a.uebernahme ? `, ${Math.round(ab.km)} km nach dem km-Stand` : ""}`];
    if (ab.stand && ab.stand.n) teile.push(`Standklimatisierung ${komma(ab.stand.punkte, 1)} Punkte = ${komma(ab.stand.box, 1)} kWh nicht gezählt`);
    if (ab.a.erste && !ab.a.uebernahme && ab.a.ts > f.anfang.getTime()) teile.push(`erst seit ${tag(ab.a.ts)} ${zeitText(zone, ab.a.ts, false)}, dem Beginn des Fahrtenbuchs`);
    if (ab.grob) teile.push(`≈ unter ${k.grob_km} km nur grob: Die Nacht seit der letzten Fahrt zählt mit`, `unter ${k.ab_km} km ein Strich`);
    return teile.join(" · ");
  }

  // Das Fahrtenbuch (seit 0.13.0, 03.11.; seit 0.15.0 neu aufgebaut, 04.11.):
  // oben der Verbrauch im Zeitraum des Rueckblicks mit km, Fahrten, kWh und was
  // der Fahrstrom gekostet hat; darunter an Tag und Woche die Fahrten nach Tagen, je Tag eine Kopfzeile mit Summe, im Monat je Tag
  // eine Zeile, im Jahr je Monat eine. Oben eine Fahrt, die gerade laeuft oder auf ihren km-Stand wartet. Unter 10 km steht der
  // Verbrauch mit "≈" und blass. An der Wand hoechstens sechs Zeilen, sonst 16. Ohne Kalender keine Kachel. Seit 0.18.14 die Strecke
  // einer Fahrt mit dem Tracker mit einer Nachkommastelle wie im Titel des Termins ("4,5 km"); die Summen aus den genauen km, gezeigt in
  // ganzen km; der Verbrauch je Fahrt bleibt die Zahl aus der Daten-Zeile, damit er zum Termintext passt. Kennt der Merkzettel einer
  // wartenden Fahrt ihre Strecke vom Tracker (merkzettelKm), steht sie gleich da, mit "Ladestand folgt".
  // Seit 0.18.20 oben gross der Verbrauch ab Wallbox (Abschnitt VERBRAUCH AB WALLBOX), darunter klein "ab Wallbox"; unter grob_km mit
  // "≈" und blass, unter ab_km ein Strich; daneben klein "davon Fahrt" (der aus dem Akku, verbrauch30), die km aller Fahrten (bis 0.18.19
  // nur die mit kWh), die Fahrten und die kWh ab Wallbox; der Fahrstrom in Euro faellt weg (er rechnete ab Akku, die Kosten stehen in
  // der Kachel Kosten). Im Fuss die Rohwerte zum Nachrechnen (_abFuss). Fahrten, Tage und Monate zeigen weiter den Verbrauch aus dem
  // Akku, mit "Fahrt" davor: den Strom aus der Wallbox kann man keiner einzelnen Fahrt zuordnen. Die km der Tage und Monate auch aus
  // allen Fahrten.
  // Seit 0.18.21 zum Aufklappen (12.11.): gekuerzt wird auf ganze Tage
  // (fahrtenKuerzen), darunter steht statt des Hinweises im Fuss ein Knopf (_fahrtenKnopf); ein Tipp zeigt alle Zeilen des Zeitraums,
  // bis "weniger zeigen" oder ein anderer Zeitraum. An der Wand bleibt die Kachel so hoch wie zugeklappt, die Liste rollt darin:
  // _einpassen waehlte sonst eine kleinere Skala, und das andere iPad, das diese Haelfte unsichtbar mitmisst, eine andere.
  _fahrtenbuchKachel(uhr, f, fb) {
    if (!fb) return "";
    const zone = this._zone, zeit = (t) => zeitText(zone, t, false);
    const strecke = (a, b) => [a, b].filter(Boolean).join(" → ") || STRICH;
    const verbrauch = (wert) => `Fahrt ${wert === null ? STRICH : komma(wert, 1)} kWh/100 km`;
    const wand = Boolean(wandHaelfte(this._config)), max = wand ? 6 : 16;
    const zeilen = [];
    if (fb.lf) zeilen.push({ art: "live", html: `<div class="fahrt an live" data-fahrt="laeuft"><div><b>${schutz(`läuft seit ${zeit(ms(fb.lf.b))}`)}</b><small>${schutz(`ab ${fb.lf.o0 || STRICH}`)}</small></div><span><b>…</b></span></div>` });
    const wtKm = fb.wt ? merkzettelKmEu(fb.wt, fb.faktor) : null;
    if (fb.wt) zeilen.push({ art: "live", html: `<div class="fahrt live" data-fahrt="wartet"><div><b>${schutz(`${tagText(zone, ms(fb.wt.b), uhr.datum)} ${zeit(ms(fb.wt.b))}${ms(fb.wt.e) !== null ? `–${zeit(ms(fb.wt.e))}` : ""}`)}</b><small>${schutz(strecke(fb.wt.o0, fb.wt.o1))}</small></div>
      <span><b>${wtKm === null ? "? km" : schutz(`${komma(wtKm, 1)} km`)}</b><small>${wtKm === null ? "km folgt" : "Ladestand folgt"}</small></span></div>` });
    const gruppen = new Map();
    // Seit 0.18.46 mit der Standklimatisierung (Wallbox-Chat 24.11.): eine eigene Zeile
    // (Zeit, Ort, kWh aus dem Akku, Ladestand, Dauer), orange, nicht als Fahrt gezaehlt; im Monat und Jahr klein bei den Fahrten. Der Strom
    // zaehlt als Verbrauch, nicht als neue Kosten (bezahlt beim Laden).
    const svAb = rohZahl(this._config && this._config.standverbrauch_ab_kwh) ?? STANDVERBRAUCH_AB_KWH;
    const zeigen = (fb.stand || []).filter((x) => !istStandverbrauch(x) || (x.kwh || 0) >= svAb);
    for (const x of [...fb.fahrten, ...zeigen].sort((a, b) => b.beginn - a.beginn)) {
      const p = zeitteile(zone, new Date(x.beginn));
      const k = f.zeitraum === "jahr" ? `${p.year}-${p.month}` : `${p.year}-${p.month}-${p.day}`;
      if (!gruppen.has(k)) gruppen.set(k, { start: x.beginn, monat: p.month, fahrten: [], stand: [], alle: [] });
      const g = gruppen.get(k);
      g.alle.push(x);
      (istStandzeit(x) ? g.stand : g.fahrten).push(x);
    }
    const klimaKwh = (liste) => liste.reduce((s, x) => s + (x.kwh || 0), 0);
    for (const [gruppe, g] of gruppen) {
      const t = verbrauch30(g.fahrten);
      const titel = f.zeitraum === "jahr" ? MONATE_LANG[g.monat - 1] : tagText(zone, g.start, uhr.datum);
      const anzahl = g.fahrten.length ? `${g.fahrten.length} ${g.fahrten.length === 1 ? "Fahrt" : "Fahrten"}` : "";
      const gk = g.stand.filter(istStandklima), gv = g.stand.filter(istStandverbrauch);
      const klima = [gk.length ? `Standklimatisierung ${komma(klimaKwh(gk), 1)} kWh` : "", gv.length ? `Standverbrauch ${komma(klimaKwh(gv), 1)} kWh` : ""].filter(Boolean).join(" · ");
      const km = kmText(g.fahrten);
      if (f.zeitraum === "monat" || f.zeitraum === "jahr") {
        zeilen.push({ art: "fahrt", gruppe, titel, html: `<div class="fahrt"><div><b>${schutz(titel)}</b><small>${schutz([anzahl, klima].filter(Boolean).join(" · "))}</small></div><span><b>${schutz(g.fahrten.length ? km : STRICH)}</b><small>${schutz(verbrauch(t.wert))}</small></span></div>` });
        continue;
      }
      zeilen.push({ art: "kopf", gruppe, titel, html: `<div class="ftagkopf"><b>${schutz(titel)}</b><span>${schutz(g.fahrten.length ? `${anzahl} · ${km} · ${verbrauch(t.wert)}` : klima)}</span></div>` });
      for (const x of g.alle) {
        if (istStandzeit(x)) {
          // Die Dauer steht schon in der Uhrzeit; dazu nur, wenn die Standzeit ueber Mitternacht geht, und wie lange das Auto an war,
          // wenn das kuerzer war (die Abkuehlung seit dem Abstellen steckt dann mit im Eintrag).
          const sv = istStandverbrauch(x), dauerMin = x.ende !== null ? (x.ende - x.beginn) / 60000 : null;
          const tag = (ts) => { const q = zeitteile(zone, new Date(ts)); return `${q.year}-${q.month}-${q.day}`; };
          const ueberNacht = x.ende !== null && tag(x.ende) !== tag(x.beginn);
          const aktiv = !sv && x.aktiv !== null && x.aktiv !== undefined && dauerMin !== null && Math.abs(x.aktiv - dauerMin) >= 1 ? `aktiv ${Math.round(x.aktiv)} min` : "";
          const dauer = [ueberNacht ? dauerText(dauerMin) : "", aktiv].filter(Boolean).join(", ");
          const stand = x.s0 !== null && x.s1 !== null ? `${komma(x.s0, 1)} → ${komma(x.s1, 1)} %` : "";
          zeilen.push({ art: "fahrt", gruppe, titel, html: `<div class="fahrt ${sv ? "standverbrauch" : "standklima"}" data-fahrt="${x.beginn}"><div><b>${schutz(`${zeit(x.beginn)}${x.ende !== null ? `–${zeit(x.ende)}` : ""}`)}</b><small>${ic(sv ? "uhr" : "thermometer")}${schutz(`${sv ? "Standverbrauch" : "Standklimatisierung"}${x.nach ? ` · ${x.nach}` : ""}`)}</small></div>
            <span><b>${schutz(x.kwh === null ? STRICH : `${komma(x.kwh, 1)} kWh`)}</b><small>${schutz([stand, dauer].filter(Boolean).join(" · "))}</small></span></div>` });
          continue;
        }
        const kurz = fahrtKm(x) !== null && fahrtKm(x) < 10;
        const wert = x.verbrauch === null ? STRICH : `${kurz ? "≈" : ""}${komma(x.verbrauch, 1)}`;
        zeilen.push({ art: "fahrt", gruppe, titel, html: `<div class="fahrt${kurz ? " kurz" : ""}" data-fahrt="${x.beginn}"><div><b>${schutz(`${zeit(x.beginn)}${x.ende !== null ? `–${zeit(x.ende)}` : ""}`)}</b><small>${schutz(strecke(x.von, x.nach))}</small></div>
          <span><b>${schutz(x.kmGenau !== null ? `${komma(x.kmGenau, 1)} km` : x.km === null ? "? km" : `${x.km} km`)}</b><small>${schutz(`Fahrt ${wert} kWh/100 km`)}</small></span></div>` });
      }
    }
    // Aufgeklappt gilt nur fuer den Zeitraum, in dem getippt wurde; ein anderer (auch einer, den an der Wand das andere iPad waehlt)
    // klappt zu, und zurueck bleibt es zu.
    const schluessel = `${f.zeitraum}:${f.versatz}`;
    if (this._fahrtenAlle && this._fahrtenAlle !== schluessel) this._fahrtenAlle = null;
    const kurz = fahrtenKuerzen(zeilen, max), offen = this._fahrtenAlle === schluessel;
    const sichtbar = offen ? zeilen : kurz;
    const weg = zeilen.filter((z) => z.art === "fahrt").length - kurz.filter((z) => z.art === "fahrt").length;
    const rollt = offen && wand && this._fahrtenHoehe > 0;
    const s = fb.sum, ab = fb.ab || { zustand: "liest", km: null }, mit = ab.zustand === "wert", grob = mit && ab.grob;
    const kmOben = ab.km !== null && ab.km !== undefined ? ab.km : fb.fahrten.reduce((x, y) => x + (fahrtKm(y) || 0), 0);
    const gross = `<div class="grosswert${mit ? "" : " fehlt"}${grob ? " grob" : ""}">${grob ? '<span class="ca">≈</span>' : ""}${mit ? schutz(komma(ab.wert, 1)) : STRICH}<small>kWh/100 km</small><small class="ab">${mit && ab.heizenAlle >= 0.05 ? "ab Wallbox ohne Klimatisierung" : "ab Wallbox"}</small></div>`;
    const zahlen = [s.wert !== null ? `<span>${mit ? "davon " : ""}Fahrt <b>${schutz(komma(s.wert, 1))}</b></span>` : "", `<span><b>${schutz(`${Math.round(kmOben)} km`)}</b></span>`,
      `<span><b>${s.alle}</b> ${s.alle === 1 ? "Fahrt" : "Fahrten"}</span>`, mit ? `<span><b>${schutz(komma(ab.energieMit, 1))}</b> kWh</span>` : "",
      mit && ab.heizenAlle >= 0.05 ? `<span class="warm">davon Klimatisierung <b>${schutz(komma(ab.heizenAlle, 1))}</b></span>` : ""].join("");
    const inhalt = fb.v.fehler ? `<div class="leer">Fahrtenbuch nicht lesbar</div>` : !fb.v.daten ? `<div class="leer">wird gelesen …</div>`
      : `<div class="fkopf">${gross}<div class="fzahlen">${zahlen}</div></div>
        ${sichtbar.length ? `<div class="ftage${rollt ? " rollt" : ""}"${rollt ? ` style="--fb-hoehe: ${Math.round(this._fahrtenHoehe)}px"` : ""}>${sichtbar.map((z) => z.html).join("")}</div>${weg > 0 ? this._fahrtenKnopf(f, zeilen, kurz, weg, offen) : ""}`
          : `<div class="leer">in diesem Zeitraum keine Fahrt</div>`}`;
    const fuss = [fb.v.fehler || !fb.v.daten ? "" : this._abFuss(fb.ab, f, uhr),
      fb.fahrten.some((x) => fahrtKm(x) !== null && fahrtKm(x) < 10) && (f.zeitraum === "tag" || f.zeitraum === "woche") ? "≈ unter 10 km: dort nur grob" : ""].filter(Boolean).join(" · ");
    return `<div class="kachel breit">${this._kopf(autoSymbol(this._config), "Fahrtenbuch", `Verbrauch ${schutz(f.name)}`, this._kmPille())}${inhalt}${fuss ? `<div class="fuss">${schutz(fuss)}</div>` : ""}</div>`;
  }


  // Der Knopf unter der Liste (seit 0.18.21, 12.11.,
  // weil im Zeitraum Woche die Fahrten vom Montag verloren schienen; der Hinweis "10 weitere Zeilen hier nicht gezeigt" stand
  // nur im Fuss): zu "N weitere Fahrten zeigen" mit den Tagen, die fehlen; auf "weniger zeigen". Im Monat sind es Tage, im Jahr Monate.
  _fahrtenKnopf(f, zeilen, kurz, weg, offen) {
    const [eins, mehr, art] = f.zeitraum === "monat" ? ["weiteren Tag", "weitere Tage", "Tage"] : f.zeitraum === "jahr" ? ["weiteren Monat", "weitere Monate", "Monate"]
      : ["weitere Fahrt", "weitere Fahrten", "Fahrten"];
    if (offen) return `<button type="button" class="fmehr auf" data-anzeige="fahrten" data-wert="weniger" aria-expanded="true">${ic("zurueck")}<span><b>weniger zeigen</b><small>${schutz(`nur die neuesten ${art}`)}</small></span></button>`;
    const gezeigt = new Set(kurz);
    const titel = [...new Set(zeilen.filter((z) => z.art === "fahrt" && !gezeigt.has(z)).map((z) => z.titel))].reverse();
    const wann = titel.length === 1 ? titel[0] : titel.length === 2 ? `${titel[0]} und ${titel[1]}` : `${titel[0]} bis ${titel[titel.length - 1]}`;
    return `<button type="button" class="fmehr" data-anzeige="fahrten" data-wert="alle" aria-expanded="false">${ic("zurueck")}<span><b>${schutz(`${weg} ${weg === 1 ? eins : mehr} zeigen`)}</b><small>${schutz(wann)}</small></span></button>`;
  }

  // Die Toepfe (seit 0.18.46, AUTO_TOEPFE): je Kennung nur, wenn HA sie kennt; ohne sie ist alles Laden.
  // Seit 06.12.2026: Ist Baustein 1 uebernommen, sind es FOXhomes Zaehler (UEBERNAHME.klimatisierung, .nebenverbrauch) mit den Vorlagen von
  // HA als Vorgaenger (vor; sonst ""). Die Vorlagen sind seit der Uebernahme von Zug A (06.12. 03:00) weg, ihre Statistik und ihr Verlauf
  // enden dort (gemessen am 06.12.: der Nebenverbrauch der Ladung am Nachmittag, 0,036 kWh, stand nur bei FOXhome). Die Statistik je Fach mit
  // reiheMit (FOXhomes Zeile, wo es eine gibt), der Verlauf mit zeitreiheMit. Beide Zaehler laufen gleich: FOXhomes begannen am 01.12. mit
  // den Staenden der Vorlagen, die Tage bis zum 05.12. gleich.
  _toepfe() {
    // Seit 0.18.84 (Stufe 5c3) immer FOXhomes Zaehler (AUTO_TOEPFE, ueber die Teileliste) mit den Vorlagen als Vorgaenger (TOEPFE_VORGAENGER;
    // toepfe_vorgaenger in der Konfiguration geht vor); bis 0.18.83 nur, solange Baustein 1 als uebernommen galt.
    const t = { ...teileIds(this._hass, AUTO_TOEPFE), ...((this._config && this._config.toepfe) || {}) };
    const vor = { ...((this._config && this._config.toepfe_vorgaenger) || {}) };
    const da = (id) => (id && this._hass && this._hass.states[id] ? id : null);
    const h = da(t.heizen), n = da(t.neben);
    return { heizen: h, neben: n, vor: { heizen: h ? vor.heizen || "" : "", neben: n ? vor.neben || "" : "" },
      berichtigungen: berichtigungen(this._hass, t.berichtigungen) };
  }

  // Die Toepfe im Zeitraum aus der Statistik (change): an Tag und Woche je Stunde, in Monat und Jahr je Tag; werte je Fach wie der Zaehler.
  _toepfeZeitraum(f) {
    const tp = this._toepfe(), kat = [["heizen", tp.heizen], ["neben", tp.neben]].filter(([, id]) => id)
      .map(([name, entity_id]) => ({ name, entity_id, vorgaenger: tp.vor[name] }));
    const aus = { heizen: [], neben: [], werte: { heizen: new Array(f.n).fill(null), neben: new Array(f.n).fill(null) }, liest: false, fehler: null,
      berichtigungen: tp.berichtigungen, korr: { heizen: new Array(f.n).fill(0), neben: new Array(f.n).fill(0) } };
    // Seit 0.18.59: die Berichtigungen je Fach (das Fach, in dem sie liegen).
    for (const b of tp.berichtigungen) {
      const i = f.fach(b.ts);
      if (i < 0 || b.ts >= f.ende.getTime()) continue;
      for (const name of ["heizen", "neben"]) aus.korr[name][i] = Math.round((aus.korr[name][i] + berichtigung([b], name, -Infinity, Infinity)) * 1000) / 1000;
    }
    if (!kat.length) return aus;
    const periode = f.zeitraum === "tag" || f.zeitraum === "woche" ? "hour" : "day";
    const st = this._statistik(`rbt:${periode}:${f.anfang.getTime()}:${f.ende.getTime()}`, kat, kat.map((k) => k.name), "change", f.anfang, periode, f.ende);
    Object.assign(aus, { liest: !st.daten && !st.fehler, fehler: st.fehler });
    for (const [name, id, vorgaenger] of st.paare) {
      aus[name] = reiheMit(st.daten, id, vorgaenger, "change").filter((z) => f.fach(z.start) >= 0);
      aus.werte[name] = aufFaecher(aus[name], f, 1);
    }
    return aus;
  }

  _preisCt() {
    const id = this._config && this._config.preis;
    const st = this._hass && this._hass.states[id];
    const p = st ? rohZahl(st.state) : null;
    return p !== null && p > 0 ? p : null;
  }

  // Seit 0.18.65 der Preisverlauf (PREIS_VERLAUF, in der Konfiguration preis_verlauf) von anfang bis ende (ohne ende bis jetzt): je Stunde
  // oder je Tag wie der Zaehler der Wallbox, dazu je Monat seit dem Beginn des Rueckblicks (fuer Luecken und die Zeit vor der
  // Aufzeichnung) und der Preis von jetzt (preisJetzt). Ohne den Sensor und wenn die Statistik nicht lesbar ist, gilt ueberall der Preis
  // von jetzt wie bis 0.18.64; fehler sagt es dann.
  _preise(anfang, ende, periode, laufend) {
    const id = this._config && this._config.preis_verlauf;
    const jetzt = preisJetzt(this._hass, this._config);
    const aus = { jetzt, zeilen: [], monate: [], laufend: true, liest: false, fehler: null, verlauf: false };
    if (!(this._hass && this._hass.states && this._hass.states[id])) return aus;
    const kat = [{ name: "preis", entity_id: id }];
    const ab = this._rueckblickAb;
    const z = this._statistik(`preis:${periode}:${anfang.getTime()}:${ende ? ende.getTime() : ""}`, kat, ["preis"], "mean", anfang, periode, ende);
    const m = this._statistik(`preis:month:${ab}`, kat, ["preis"], "mean", new Date(ab), "month");
    if (z.fehler || m.fehler) return { ...aus, fehler: z.fehler || m.fehler, verlauf: true };
    return { jetzt, zeilen: preisZeilen(z.daten, id), monate: preisZeilen(m.daten, id), laufend, liest: !z.daten || !m.daten, fehler: null, verlauf: true };
  }

  // Seit 0.18.65 der Zaehler der Wallbox je Stunde seit anfang bis jetzt (fuer den Preis der Ladungen der laufenden Woche).
  _zaehlerStunden(katalog, anfang) {
    const st = this._statistik(`wbst:hour:${anfang.getTime()}`, katalog || [], ["wallbox_zaehler_kwh"], "change", anfang, "hour");
    return { zeilen: st.paare.length ? reihe(st.daten, st.paare[0][1], "change") : [], liest: !st.daten && !st.fehler, fehler: st.fehler };
  }

  // Die Kurve des Ladestands der letzten 24 Stunden (seit 0.12.0, 03.11.: ueber den Tag, beim Laden und beim Fahren):
  // die Schaetzung aus dem Verlauf, bis jetzt mit ihrem Wert von jetzt; die echten Werte der App und von Tibber als
  // Punkte; das Ladeziel gestrichelt. Gefragt wird ab der vollen Stunde, damit die Anfrage nur stuendlich wechselt.
  _ladestandKachel(w, uhr) {
    const sz = this._schaetzungIds();
    const app = this._appIds();
    const tib = autoTibber(this._hass);
    const bis = uhr.datum.getTime(), von = bis - 24 * 3600000;
    // Seit 0.18.44 dazu Versatz und Quelle des Ankers, wenn es sie gibt (appPunkteAufDisplay).
    // Seit 06.12.2026 (die Schaetzung fehlte im Verlauf): Ist Baustein 1 uebernommen,
    // kommt die Linie aus dem Verlauf von FOXhomes Ladestand (fh, UEBERNAHME.ladestand). Die Vorlage von HA ist seit der Uebernahme von Zug A
    // (06.12. 03:00) aus, ihr Verlauf endet dort mit unavailable; bis dahin zeichnete die Kurve nur ihn, danach allein den Wert von jetzt, einen
    // Punkt ohne Linie. Vor dem ersten Wert in FOXhomes Verlauf bleibt der alte. Versatz und Quelle des Ankers gelten dann, wie FOXhome sie
    // jetzt meldet (die Ansicht nennt sie unter den alten Kennungen; ihre Helfer schreibt seit Zug A niemand mehr), ohne ihren Verlauf.
    // Seit 0.18.84 (Stufe 5c3) nur FOXhomes Ladestand (sz.ladestand): Der Verlauf der Vorlage endete am 06.12., die 24 Stunden reichen nicht
    // mehr dorthin. Versatz und Quelle gelten, wie FOXhome sie jetzt am Ladestand meldet (ladestandAttribute, ohne ihren Verlauf).
    const ids = [sz.ladestand, app.akku, tib ? tib.akku : null].filter(Boolean);
    const anfrage = { type: "history/history_during_period", start_time: new Date(Math.floor(von / 3600000) * 3600000).toISOString(), entity_ids: ids,
      minimal_response: true, no_attributes: true, significant_changes_only: false };
    const v = this._verlauf(`ladestand:${ids.join(",")}`, anfrage, true);
    const st = this._hass.states[sz.ladestand];
    const linie = [...zeitreihe(v.daten, sz.ladestand), ...(st ? [{ ts: bis, v: rohZahl(st.state) }] : [])];
    const zi = this._fox().ziel;
    const la = ladestandAttribute(this._hass, sz.ladestand);
    const versatz = st && la.versatz !== null ? [{ ts: 0, v: la.versatz }] : [];
    const quelle = st && text(la.quelle) !== null ? [{ ts: 0, zustand: text(la.quelle), vorher: true }] : [];
    const punkte = { app: appPunkteAufDisplay(zeitreihe(v.daten, app.akku), versatz, quelle),
      tibber: tib ? zeitreihe(v.daten, tib.akku) : [] };
    const mitVersatz = punkte.app.some((p) => p.plus && p.ts >= von);
    const leer = ![...linie, ...punkte.app, ...punkte.tibber].some((p) => p.v !== null && p.v > 0 && p.ts >= von);
    const inhalt = v.fehler ? `<div class="leer">Verlauf nicht lesbar</div>` : !v.daten ? `<div class="leer">wird gelesen …</div>`
      : leer ? `<div class="leer">kein Ladestand in den letzten 24 Stunden</div>`
        : ladestandKurve({ linie, ...punkte, von, bis, ziel: zi ? zi.wert : null, zone: this._zone });
    return `<div class="kachel">${this._kopf("verlauf", "Ladestand", "letzte 24 Stunden")}${inhalt}
      ${this._legende([["var(--gruen)", "geschätzt"], ["var(--blau)", mitVersatz ? "App plus Versatz" : "App im Auto"], ...(tib ? [["var(--gelb)", "Tibber"]] : [])])}</div>`;
  }

  // Die Ladungen der letzten 7 Tage (heute und die sechs davor), neueste zuerst (ladungen). Gefragt wird ab Mitternacht vor 7
  // Tagen, damit eine Ladung vom Abend davor ihren Anfang hat; eine, die da schon lief, beginnt fuer ladungen am Anfang der Frage und
  // faellt so heraus. Die Anfrage wechselt nur um Mitternacht.
  _ladungenDaten(w, katalog, uhr) {
    const paare = this._paare(katalog || [], ["wallbox_sitzung_kwh", "wallbox_status"]);
    const kid = (paare.find(([n]) => n === "wallbox_sitzung_kwh") || [])[1], sid = (paare.find(([n]) => n === "wallbox_status") || [])[1];
    if (!kid) return { fehler: "nicht im Katalog", daten: null, liste: [] };
    const ab = mitternacht(this._zone, uhr.datum, 6).getTime(), frage = mitternacht(this._zone, uhr.datum, 7);
    // Seit 0.18.46 im selben Verlauf die Toepfe (_toepfe, nur die, die es gibt), je Ladung mitToepfen.
    const tp = this._toepfe();
    const anfrage = { type: "history/history_during_period", start_time: frage.toISOString(),
      entity_ids: [kid, sid, tp.heizen, tp.vor.heizen, tp.neben, tp.vor.neben].filter(Boolean),
      minimal_response: true, no_attributes: true, significant_changes_only: false };
    const v = this._verlauf(`ladungen:${anfrage.entity_ids.join(",")}`, anfrage, true);
    const roh = v.daten ? ladungen(zeitreihe(v.daten, kid), sid ? wechsel(v.daten, sid, frage.getTime()) : [], uhr.datum.getTime(), this._lage(w).laedt) : [];
    const h = tp.heizen && v.daten ? zeitreiheMit(v.daten, tp.heizen, tp.vor.heizen) : null;
    const n = tp.neben && v.daten ? zeitreiheMit(v.daten, tp.neben, tp.vor.neben) : null;
    const tb = tp.berichtigungen;
    const alle = mitToepfen(roh, { heizen: h && ((a, b) => mitBerichtigung(topfZuwachs(h, a, b), berichtigung(tb, "heizen", a, b))),
      neben: n && ((a, b) => mitBerichtigung(topfZuwachs(n, a, b), berichtigung(tb, "neben", a, b))) });
    return { fehler: v.fehler, daten: v.daten, liste: alle.filter((l) => l.start >= ab).reverse() };
  }

  // Was die Box meldet (bis 0.11.3 die Kachel Wallbox-Status, seit 0.12.0 im Fenster Wallbox), dazu ihr Licht. Die Zeile des Status heisst
  // seit 0.18.78 (Stufe 2d) immer FOXhome, mit dem Wort aus dem Status des Katalogs (seit S5 am 06.12.2026, wenn FOXhome die Box stellte;
  // sonst bis 0.18.77 FOXcore, dafuer kam der Katalog mit).
  _wallboxZeilen(w) {
    const { status } = this._lage(w);
    const transaktion = w.wallbox_transaktion === null ? STRICH : w.wallbox_transaktion === "0" ? "keine" : `Nr. ${w.wallbox_transaktion}`;
    const anschluss = status === null || status === undefined ? STRICH : ANGESTECKT.has(status) ? "verbunden" : "getrennt";
    const zeile = (symbol, name, wert) => `<div class="pzeile2">${ic(symbol)}<div><b>${schutz(name)}</b></div><span class="pwort">${schutz(wert)}</span></div>`;
    return [zeile("stecker", "Ladeanschluss", anschluss), zeile("blitz", "Transaktion", transaktion),
      zeile("flagge", "Letztes Ende", STOPP_WORTE[w.wallbox_stoppgrund] || w.wallbox_stoppgrund || STRICH),
      zeile("info", "FOXhome", FOX_WORTE[w.foxwallbox_status] || w.foxwallbox_status || STRICH),
      zeile("zaehler", "Zählerstand", kwh(w.wallbox_zaehler_kwh, 2)),
      ...(this._boxLicht ? [zeile("licht", "Licht", this._boxLicht[this._wallboxLicht(w)] || "aus")] : [])].join("");
  }

  // Was die Wallbox heute gemacht hat: jeder Wechsel von Status und Freigabe seit Mitternacht, aus dem Verlauf (bis 0.11.3 die
  // Kachel Wallbox heute, seit 0.12.0 im Fenster Wallbox).
  _heuteListe(katalog, uhr) {
    const beginn = mitternacht(this._zone, uhr.datum);
    const h = this._historie(katalog || [], ["wallbox_status", "wallbox_freigabe"], beginn);
    const eintraege = [];
    for (const [name, id] of h.paare) {
      for (const e of wechsel(h.daten, id, beginn.getTime())) {
        // Ohne Zustand (unavailable, etwa waehrend eines HA-Neustarts) heisst es "nicht verfuegbar", nicht "–".
        const wort = name === "wallbox_status"
          ? `Wallbox ${WALLBOX_WORTE[e.zustand] || e.zustand || "nicht verfügbar"}`
          : `Freigabe ${e.zustand === "on" ? "an" : e.zustand === "off" ? "aus" : e.zustand || "nicht verfügbar"}`;
        eintraege.push({ ts: Math.max(e.ts, beginn.getTime()), wort, vorher: e.vorher });
      }
    }
    eintraege.sort((a, b) => a.ts - b.ts);
    const zeilen = eintraege.slice(-12).map((e) =>
      `<li class="${e.vorher ? "vorher" : ""}"><time>${schutz(zeitText(this._zone, e.ts, false))}</time><b>${schutz(e.wort)}</b>${e.vorher ? "<span>Stand um Mitternacht</span>" : ""}</li>`).join("");
    const inhalt = h.fehler ? `<div class="leer">Verlauf nicht lesbar</div>`
      : !h.daten ? `<div class="leer">wird gelesen …</div>`
        : zeilen ? `<ul class="zeitleiste">${zeilen}</ul>` : `<div class="leer">heute noch kein Wechsel</div>`;
    return `${inhalt}${eintraege.length > 12 ? `<div class="fuss">die letzten 12 von ${eintraege.length}</div>` : ""}`;
  }

  // Woher der Ladestand kommt (seit 0.12.0, Fenster Ladestand; 03.11.: App, Schaetzung oder Tibber):
  // je Quelle ihr Wert, ihre Reichweite und wann er kam; im Bild steht, was _ladestand nimmt.
  _ladestandQuellen(w, f = this._fox()) {
    const sz = this._schaetzungIds();
    const app = this._appIds();
    const st = (id) => (id && this._hass && this._hass.states[id]) || null;
    const ls = w ? this._ladestand(w, f) : { soc: null };
    const im = ls.geschaetzt !== undefined ? "schaetzung" : ls.soc === null ? null : "app";
    const zahl = (z) => (z ? rohZahl(z.state) : null);
    const sch = st(sz.ladestand), ankerWert = ladestandAttribute(this._hass, sz.ladestand).anker, ak = st(app.akku), tib = autoTibber(this._hass);
    const ta = tib ? st(tib.akku) : null;
    const quellen = [];
    // Mit einer Zahl nimmt _ladestand die Schaetzung, ls.um ist dann die Zeit ihres Ankers.
    // Seit 0.18.44 mit dem, der den Anker setzte (ls.von); nach der Vorklimatisierung ist er kein echter Wert, die Zeit ist die des letzten.
    const umText = messzeitText(this._zone, ls.um, this._uhr().datum) || STRICH;
    // Seit 0.18.55 der Eichpunkt, und Tibber ohne den halben Punkt, wenn er auf dem Ziel im Auto stand: Dann setzte HA den Anker auf Tibbers
    // ganze Zahl, sonst auf eine mit ,5; am Anker erkannt, so passt der Text zur Zahl davor, auch wenn Tibber oder das Ziel sich danach aendern.
    const ankerGanz = ankerWert !== null && Math.abs(ankerWert - Math.round(ankerWert)) < 0.005;
    const vonText = { app: " (App plus Versatz)", tibber: ankerGanz ? " (Tibber)" : " (Tibber plus 0,5)", voll: " (Tibber: voll)",
      eichpunkt: " (Auto am Ziel, Eichpunkt)", hand: " (von Hand gesetzt)" }[ls.von] || "";
    if (sch) quellen.push({ art: "schaetzung", name: "Schätzung", wert: zahl(sch), km: ls.geschaetzt !== undefined ? ls.km : null,
      wann: zahl(sch) === null ? "meldet gerade nichts" : ankerWert === null ? "ohne echten Wert" : ls.von === "vorklima"
        ? `ab ${komma(ankerWert, 1)} % nach dem Vorklimatisieren (echter Wert zuletzt ${umText}), mit den kWh der Wallbox`
        : `ab ${komma(ankerWert, 1)} % von ${umText}${vonText}, mit den kWh der Wallbox` });
    // Seit 0.18.44 die Schaetzung auf der Skala der App (minus Versatz), zum Vergleich mit der Zeile der App; nur auf der Skala des
    // Displays (der Helfer der Quelle traegt ein Wort) und mit Versatz.
    const vs = this._anzeigeVersatz();
    if (sch && zahl(sch) !== null && vs.da && ls.von) quellen.push({ art: "appskala", name: "Auf der App-Skala", wert: zahl(sch) - vs.wert, km: null,
      wann: `Schätzung minus ${komma(vs.wert, 1)} Punkte Versatz${vs.um !== null ? ` von ${messzeitText(this._zone, vs.um, this._uhr().datum)}` : ""}` });
    // Bis 0.18.76 stand hier die Zeile "FOXhome rechnet mit" (der Schatten von Baustein 1, seit 0.18.66). Seit der Uebernahme am 06.12.
    // sagte sie nur noch "übernommen". Mit Stufe 2b der Gliederung (0.18.77) ist sie weg, mit Stufe 2c auch der Sensor.
    quellen.push({ art: "app", name: "App im Auto", wert: zahl(ak) !== null && zahl(ak) > 0 ? zahl(ak) : null, km: reichweiteKm(st(app.reichweite)),
      wann: ak && zahl(ak) !== null && zahl(ak) > 0 ? messzeitText(this._zone, ms(ak.last_updated), this._uhr().datum) : "meldet gerade nichts" });
    if (tib) quellen.push({ art: "tibber", name: "Tibber", wert: zahl(ta), km: reichweiteKm(st(tib.reichweite)),
      wann: ta && zahl(ta) !== null ? messzeitText(this._zone, ms(ta.last_changed || ta.last_updated), this._uhr().datum) : "meldet nichts" });
    // Seit S5 (06.12.2026) ohne Wert: nur FOXcores Wallbox meldete einen Ladestand (bis 0.18.77 f.vonWallbox), FOXhomes Ladestand im
    // Katalog ist die Schaetzung. Die Zeile bleibt, wie sie seither aussieht.
    if (w) quellen.push({ art: "wallbox", name: "Wallbox", wert: null, km: null, wann: "nur beim Laden" });
    return { ls, im, quellen };
  }
}

// Die Anzeigetafel (seit 0.18.76; die Spur LED-Anzeigetafel am 08.12.: die Tafel als HA-Karte,
// auch an der Wand; Platz A und B neben dem Alles-aus, das Auto bleibt draussen;
// ohne Rahmen mit hellen Texten, die Schalter darunter nur mit dem Geraetenamen):
// die Karte der LED-Spur (custom:anzeigetafel-karte, Ressource /local/anzeigetafel/, Quelle led-streifen/ha/), eingebettet wie
// in ihrer Uebergabe (rahmen: false, hass bei jedem Zeichnen), ohne das Auto und ohne sein Logo (marke: false).
// A: an der Wand in der Uebersicht im Bild von FOXdev rechts neben der grossen Zahl, frei ueber dem Foto, schmal, mit hellen Texten und
// ohne Hinweise zur Tafel (licht: false); die Felder darunter tragen dann nur den Namen (der Zustand steht in der Tafel, im Popup und auf
// der Seite). B: auf der Seite FOXdev (an der Wand rechts) eine eigene Kachel unter dem Verbrauch, mit Namen und Hinweisen.
// Das Auto laesst die Karte erst mit ihrer Einstellung zeigen weg (Wunsch an die LED-Spur, 08.12.). Bis sie sich mit version 2 meldet,
// zeichnet FOXhome keine Tafel, und alles bleibt wie bis 0.18.75.
export const TAFEL_ELEMENT = "anzeigetafel-karte";
export const TAFEL_PLAETZE = [0, 1, 2, 3];
export const tafelQuelle = { klasse: () => (typeof customElements === "undefined" ? undefined : customElements.get(TAFEL_ELEMENT)) };
export function tafelBereit() {
  const k = tafelQuelle.klasse();
  return Boolean(k) && Number(k.version) >= 2;
}
export const tafelKonfig = (art) => ({ rahmen: false, marke: false, titel: "", zeigen: TAFEL_PLAETZE.slice(), ...(art === "start" ? { licht: false } : {}) });

class FoxhomeDevCard extends mitFeldern(FoxhomeKarte) {
  get teil() { return "dev"; }
  get titel() { return "FOXdev"; }
  get logo() { return "FOXdev.webp"; }
  get standardZeitraum() { return "tag"; }

  // Kommt die Karte der Tafel erst nach FOXhome an (HA laedt die Ressourcen ohne feste Reihenfolge), zeichnet FOXdev einmal neu.
  connectedCallback() {
    super.connectedCallback();
    if (this._tafelWartet || typeof customElements === "undefined" || !customElements.whenDefined) return;
    this._tafelWartet = true;
    customElements.whenDefined(TAFEL_ELEMENT).then(() => { if (this.isConnected) this._planen(); });
  }

  _zeichnen() {
    super._zeichnen();
    this._tafelEinsetzen();
  }

  // Die Tafel in ihre Plaetze (data-tafel, vom Neuzeichnen verschont mit data-eigen): einmal gebaut und eingestellt, danach nur noch mit
  // hass versorgt, wie die Livebilder. Ein Platz, den es nicht mehr gibt, nimmt seine Tafel mit.
  _tafelEinsetzen() {
    if (!this.isConnected) return;
    const alt = this._tafeln || {};
    this._tafeln = {};
    const zaehler = {};
    for (const p of this.shadowRoot ? this.shadowRoot.querySelectorAll("[data-tafel]") : []) {
      const art = p.getAttribute("data-tafel");
      zaehler[art] = (zaehler[art] || 0) + 1;
      const schluessel = `${art}:${zaehler[art]}`;
      let el = alt[schluessel];
      if (!el) {
        el = document.createElement(TAFEL_ELEMENT);
        try {
          el.setConfig(tafelKonfig(art));
        } catch (f) {
          continue;
        }
      }
      el.hass = this._hass;
      if (p.firstElementChild !== el) p.replaceChildren(el);
      this._tafeln[schluessel] = el;
    }
    for (const [schluessel, el] of Object.entries(alt)) if (!this._tafeln[schluessel]) el.remove();
  }

  _zaehlung(liste) {
    const zaehle = (bedingung) => liste.filter(bedingung).length;
    const laufen = zaehle((g) => g.zustand === "laeuft" || g.zustand === "startet");
    const warten = zaehle((g) => ["wartet", "geplant", "geladen", "an", "lernt", "umladen"].includes(g.zustand));
    const fertig = zaehle((g) => g.zustand === "fertig");
    const stoerung = zaehle((g) => g.zustand === "fehler" || g.zustand === "offline");
    return { laufen, warten, fertig, stoerung, aus: liste.length - laufen - warten - fertig - stoerung };
  }

  // Auf dem Bild stehen alle Geraete, je eines in einem Feld wie bei den anderen Kacheln, an festen Plaetzen in der Reihenfolge
  // von FOXplugs (26.10.);
  // jedes Feld ist der Knopf zu seinem Popup. Gross steht, was das Geraet tut: beim Laufen die Restzeit
  // und darunter die Leistung ("wie lange es läuft und was es an Strom brauch"), geplant die Startzeit (lage.start_geplant, so
  // wie die Quelle sie fuehrt), sonst das Wort von FOXplugs; darunter der Name. Hausverbrauch und Aussentemperatur stehen nicht
  // auf diesem Bild. Ab fuenf Geraeten bekaeme die Reihe eine zweite Zeile (heute sind es vier).
  // Seit 0.9.1 traegt das Bild auf der Seite statt der Felder die Geraete als Kacheln (mitKacheln), bis 0.18.5 dazu den Hauptschalter
  // von FOXplugs; die Uebersicht behaelt die Felder.
  _geraeteHeld(w, liste, katalog, uhr, mitKacheln = false) {
    const roh = Array.isArray(katalog) ? rohGeraete(this._hass, katalog) : {};
    liste = mitUmladen(liste, roh);
    const { laufen, warten, fertig, stoerung } = this._zaehlung(liste);
    const plugs = w["geraete.status"];
    const laufend = liste.filter((g) => g.zustand === "laeuft" || g.zustand === "startet");
    // Seit 0.20.5: wartet ein Trockner auf die Waesche, steht das gross da, wenn nichts laeuft, und darunter zuerst, woher und mit
    // welchem Programm (waescheAblauf). Der wartende Trockner zaehlt nicht mehr als "laeuft".
    const umladen = waescheAblauf(liste, roh).filter((a) => a.status === "umladen");
    const umladenSatz = umladen.map((a) => [`Wäsche aus ${a.wmName} in ${a.trocknerName || "den Trockner"}`, a.programm].filter(Boolean).join(" · ")).join(" · ");
    const gedeckt = new Set(umladen.map((a) => a.trockner));
    const nochWarten = warten - liste.filter((g) => g.zustand === "umladen" && gedeckt.has(g.kennung)).length;
    const gross = laufen === 1 ? "1 läuft" : laufen > 1 ? `${laufen} laufen` : umladen.length ? "umladen" : liste.length ? "alle aus" : STRICH;
    // Laeuft genau eines, steht unter der Zahl sein Name mit dem Programm; laufen mehrere, ihre Namen in der Reihenfolge der
    // Felder, denn dort steht statt des Namens die Leistung.
    const neben = laufend.length === 1 ? [laufend[0].name || laufend[0].kennung, laufend[0].programm].filter(Boolean).join(" · ")
      : laufend.length > 1 ? laufend.map((g) => g.name || g.kennung).join(" · ")
      : [fertig ? `${fertig} fertig` : "", nochWarten ? `${nochWarten} ${nochWarten === 1 ? "wartet" : "warten"}` : "", stoerung ? `${stoerung} gestört` : ""].filter(Boolean).join(" · ");
    const unter = (laufen ? [neben, umladenSatz] : [umladenSatz, neben]).filter(Boolean).join(" · ");
    // Seit 0.18.76 an der Wand rechts neben der Zahl die Anzeigetafel (Abschnitt vor dieser Klasse); die Felder tragen dann nur den Namen.
    const tafel = !mitKacheln && this._istSpalte && Boolean(this._config && this._config.wand) && tafelBereit();
    const felder = liste.map((g) => {
      const name = g.name || g.kennung;
      const start = ms(((roh[g.kennung] || {}).lage || {}).start_geplant);
      const f = laufend.includes(g)
        ? { klasse: "an", wort: leistung(g.leistung_w),
          wert: g.restzeit_min !== null && g.restzeit_min !== undefined ? `${Math.round(g.restzeit_min)} min` : g.zustand === "startet" ? "startet" : "läuft" }
        : start !== null && g.zustand !== "fertig" ? { klasse: "geplant", wert: startText(this._zone, start, uhr.datum), wort: name }
        : { klasse: { fertig: "fertig", fehler: "rot", offline: "rot", umladen: "geplant" }[g.zustand] || "", wert: (ZUSTAND_WORTE[g.zustand] || g.zustand || STRICH).toLowerCase(), wort: name };
      const klasse = [f.klasse, tafel ? "nurname" : ""].filter(Boolean).join(" ");
      const inhalt = tafel ? `<span>${schutz(name)}</span>` : `<b>${schutz(f.wert)}</b><span>${schutz(f.wort)}</span>`;
      return `<button type="button" class="${klasse}" data-anzeige="geraet" data-wert="${schutz(g.kennung)}" data-feld="${schutz(g.kennung)}" title="${schutz(name)}"
        aria-label="${schutz(`${name}: ${f.wert}`)}" aria-haspopup="dialog">${ic(PROFIL_SYMBOL[g.profil] || "steckdose")}${inhalt}</button>`;
    }).join("") || `<div data-feld="nichts">${ic("steckdose")}<b>keine</b><span>Geräte</span></div>`;
    return this._held(`${this._kopf("steckdose", "Geräte", `<span class="punkt ${plugs === "Aktiv" ? "" : "aus"}"></span>FOXplugs ${schutz(plugs || STRICH)}`)}
      <div class="gross">${schutz(gross)}</div><div class="unter">${schutz(unter || `${liste.length} Geräte gemeldet`)}</div>`,
      tafel ? `<div class="tafelplatz" data-tafel="start" data-eigen></div>` : "",
      mitKacheln ? this._geraeteReihe(w, liste, roh, uhr) : `<div class="statusreihe">${felder}</div>`);
  }

  // Ein Tipp auf ein Geraet im Bild oeffnet sein Popup (Abschnitt GERAETE-POPUP). Das Oeffnen ruft keinen Dienst.
  _geraetOeffnen(kennung, knopf) {
    this._popup = FoxhomeGeraetPopup.oeffnen(this, knopf, { _kennung: kennung });
  }

  // Seit 0.18.74 der Knopf "Programme pflegen" in der Kachel Plan: er oeffnet die Programmpflege (Abschnitt PROGRAMMPFLEGE). Auch das
  // Oeffnen ruft keinen Dienst. Seit 0.21.0 die Knoepfe der Ueberschussgeraete: sie waehlen sofort (_ueberschussWahl).
  _klick(ereignis) {
    const knopf = ereignis.target && ereignis.target.closest
      ? ereignis.target.closest('button[data-anzeige="programme"], button[data-anzeige="ueberschuss"]') : null;
    if (!knopf) {
      super._klick(ereignis);
      return;
    }
    if (this._klickGeschluckt()) return;
    if (knopf.dataset.anzeige === "ueberschuss") this._ueberschussWahl(knopf.dataset.wert || "");
    else this._popup = FoxhomePflegePopup.oeffnen(this, knopf);
  }

  // Ein Tipp auf einen Knopf eines Ueberschussgeraets: die Wahl sofort an seine Auswahl (select.select_option), wie ein Modus der Heizung in
  // der Kachel Raum. Nur eine Wahl, die die Auswahl anbietet und die nicht schon gilt, und nur, solange kein anderer Befehl laeuft
  // (_feldRufen); was gilt, liest es am Zustand von jetzt, nicht am gezeichneten Knopf.
  _ueberschussWahl(wert) {
    const i = wert.lastIndexOf("|");
    const id = i > 0 ? wert.slice(0, i) : "", wahl = wert.slice(i + 1);
    const statusId = statusIdVon(this._hass, this._config);
    const katalog = this._hass ? katalogVon(this._hass, statusId, this._hass.states[statusId]) : null;
    const g = ueberschussGeraete(this._hass, katalog).find((x) => x.auswahl === id);
    if (!g || !g.wahl || g.wahl === wahl || !g.optionen.includes(wahl) || !UEBERSCHUSS_WAHLEN.some(([x]) => x === wahl)) return;
    this._feldRufen("select", "select_option", { entity_id: id, option: wahl });
  }

  // Kernfakten fuer die Uebersicht: nur das Bild mit den laufenden und den geplanten Geraeten (26.10.).
  // Alle Geraete, Ring und Lernwerte stehen auf der Seite.
  _kern(w, katalog, uhr) {
    return this._geraeteHeld(w, geraete(w), katalog, uhr);
  }

  // Die Seite FOXdev wie die Geraete der Zentrale (seit 0.9.1, 02.11.: wie die Zentrale, dazu FOXplugs ein/aus, Plan und Verbrauch heute):
  // im Bild
  // die Geraete als Kacheln (bis 0.18.5 dazu der Hauptschalter von FOXplugs), darunter der Plan und der Verbrauch von heute. Die
  // doppelte Geraeteliste, der Statusring und die Lernwerte fielen dafuer weg. Seit 0.18.9 unter dem Bild, was laeuft, je Geraet eine
  // Karte wie in der Zentrale (_laeuftKarten). Am Wandtablet stehen die Karten als erste von drei Spalten neben Plan und Verbrauch:
  // unter dem Bild waere die Seite dort hoeher als der Bildschirm (im Pruefstand mit einem laufenden Geraet 1253 von 1050 px).
  // Seit 0.18.76 unter dem Verbrauch die Anzeigetafel (_tafelKachel), ueber die ganze Breite des Rasters.
  // Seit 0.20.5 steht am Wandtablet auch die Waesche in dieser Spalte, ueber dem, was laeuft (unter dem Bild ueber die ganze Breite war
  // die Seite dort 1245 von 1050 px hoch), seit 0.21.0 nach ihr die Ueberschussgeraete. Sonst steht die Waesche seit 0.21.1 (Betreiber
  // 17.12.2026, B) links neben der Tafel (_tafelReihe) und immer. Am Wandtablet bleibt sie in der Spalte und steht nur mit einem Ablauf
  // (waescheWand, _stuecke): allein unter Plan und Verbrauch, mit "nichts zu trocknen", war die Seite dort 1197 von 1050 px hoch, mit
  // Ablauf bis 1273 (Pruefstand tag/seite@1680 Wand und heute/seite@1680 Wand, 17.12.2026). Die Tafel steht dort allein ueber die ganze
  // Breite, wie bis 0.21.0.
  _inhalt(w, katalog, uhr) {
    const t = this._stuecke(w, katalog, uhr);
    if (wandTablet() > 0) {
      const waesche = t.waescheWand, reihe = this._tafelReihe({ ...t, waesche: "" });
      if (t.laeuft || waesche || t.ueberschuss) {
        return `${t.held}<div class="raster drei"><div class="laufspalte">${waesche}${t.ueberschuss}${t.laeuft}</div>${t.plan}${t.verbrauch}${reihe}</div>`;
      }
      return `${t.held}<div class="raster zwei">${t.plan}${t.verbrauch}${reihe}</div>`;
    }
    return `${t.held}${t.ueberschuss}${t.laeuft}<div class="raster zwei">${t.plan}${t.verbrauch}${this._tafelReihe(t)}</div>`;
  }

  // An der Wand aus zwei iPads (seit 0.14.0): links das Bild mit den Geraeten (seit 0.18.9 darunter, was laeuft), rechts Plan und
  // Verbrauch heute, seit 0.18.76 darunter die Anzeigetafel, seit 0.21.1 links neben ihr die Waesche (bis dahin links unter dem Bild).
  // Mit beiden steht rechts ein Paar ueber dem anderen (Klasse paar): Plan neben Verbrauch, darunter Waesche neben Tafel, so wie bis
  // 0.21.0 Plan neben Verbrauch ueber der Tafel. Ohne paar rutschte der Verbrauch unter den Plan: die halbe Tafel ist niedriger als die
  // ganze, die Seite passt dann schon in 1,35, und dort ist die Haelfte schmaler als die 640 px fuer zwei Spalten (Pruefstand
  // fehler/uebersicht@1280, 17.12.2026).
  _teile(w, katalog, uhr) {
    const t = this._stuecke(w, katalog, uhr);
    return { links: `${t.held}${t.ueberschuss}${t.laeuft}`,
      rechts: `<div class="raster zwei${t.waesche && t.tafel ? " paar" : ""}">${t.plan}${t.verbrauch}${this._tafelReihe(t)}</div>` };
  }

  // Die Reihe unter Plan und Verbrauch (seit 0.21.1; Betreiber 17.12.2026: die Planung der Waesche "neben der Anzeigetafel", B): links die
  // Waesche, rechts die Tafel, je halb so breit wie das Raster, am Handy untereinander. Fehlt eine, steht die andere allein ueber die
  // ganze Breite; ohne beide keine Reihe.
  _tafelReihe(t) {
    return t.waesche || t.tafel ? `<div class="tafelreihe">${t.waesche}${t.tafel}</div>` : "";
  }

  _stuecke(w, katalog, uhr) {
    const roh = rohGeraete(this._hass, katalog);
    const liste = mitUmladen(geraete(w), roh), ablaeufe = waescheAblauf(liste, roh);
    // Am Wandtablet (_inhalt) die Waesche ohne die Eintraege der Trockner, die trocknen: ihre Laufkarte steht dort in derselben Spalte, mit
    // Programm und Restzeit (mit beiden war die Seite 1153 und 1154 von 1050 px hoch, Pruefstand heute/seite@1680 Wand, 17.12.2026). Ohne
    // einen anderen Ablauf steht sie dort nicht.
    const wand = wandTablet() > 0 ? ablaeufe.filter((a) => a.status !== "trocknet") : [];
    return { held: this._geraeteHeld(w, liste, katalog, uhr, true), waesche: this._waescheKachel(liste, ablaeufe, uhr),
      waescheWand: wand.length ? this._waescheKachel(liste, wand, uhr) : "",
      ueberschuss: this._ueberschussKachel(katalog), laeuft: this._laeuftKarten(liste, roh, uhr),
      plan: this._planKachel(liste, roh, uhr), verbrauch: this._verbrauchKachel(liste, uhr), tafel: this._tafelKachel() };
  }

  // Die Ueberschussgeraete (seit 0.21.0, ueberschussGeraete): je Geraet eine Leiste wie die Heizung in der Kachel Raum (Symbol, Name, die
  // Zeile, die Knoepfe Aus, An und Ueberschuss, der der Wahl von jetzt gedrueckt). Ein Tipp waehlt sofort (_ueberschussWahl); ein
  // abgelehnter Befehl steht kurz an der Stelle der Zeile. Ohne Ueberschussgeraet keine Kachel.
  _ueberschussKachel(katalog) {
    const liste = ueberschussGeraete(this._hass, katalog);
    if (!liste.length) return "";
    const h = this._feldHinweis && Date.now() <= this._feldHinweis.bis ? this._feldHinweis : null;
    const zeilen = liste.map((g) => {
      const knoepfe = g.wahl ? UEBERSCHUSS_WAHLEN.filter(([x]) => g.optionen.includes(x)).map(([x, wort]) => `<button type="button" class="rhknopf"`
        + ` data-anzeige="ueberschuss" data-wert="${schutz(`${g.auswahl}|${x}`)}" aria-pressed="${x === g.wahl}">${schutz(wort)}</button>`).join("") : "";
      const zeile = h && h.wo === g.auswahl ? h.text : ueberschussZeile(g, this._zone);
      return `<div class="raumheizung uegeraet${g.istAn ? " heizt" : ""}${this._sendet === g.auswahl ? " sendet" : ""}" data-ueberschuss="${schutz(g.kennung)}">`
        + `<span class="gsymbol">${ic("flamme")}</span><div class="rhname"><b>${schutz(g.name)}</b><small>${schutz(zeile)}</small></div>`
        + (knoepfe ? `<div class="rhmodi" role="group" aria-label="${schutz(`${g.name}: Betrieb`)}">${knoepfe}</div>` : "") + "</div>";
    });
    const laufen = liste.filter((g) => g.istAn).length;
    const unter = laufen === 0 ? "an, wenn genug eingespeist wird" : laufen === 1 ? "1 läuft" : `${laufen} laufen`;
    return `<div class="kachel ueberschusskachel">${this._kopf("flamme", "Überschuss", unter)}${zeilen.join("")}</div>`;
  }

  // Die Waesche (seit 0.20.5, Betreiber 17.12.2026): je Waschmaschine mit dem Wunsch "danach trocknen" der Ablauf Waschen -> Umladen ->
  // Trocknen (waescheAblauf, ablaufTexte), der Schritt von jetzt hervorgehoben; umladen gelb wie geplant, verpasst rot. Seit 0.21.1
  // (Betreiber 17.12.2026, B) links neben der Tafel (_tafelReihe) und immer, wo es Waschmaschine und Trockner gibt (waescheDa): ohne
  // Ablauf mit "nichts zu trocknen" (am Wandtablet nur mit Ablauf, in der ersten Spalte: _stuecke, _inhalt). Unter den Schritten das Programm des Trockners, auch nach dem Waschen, und solange er trocknet, im
  // Eintrag des Trockners. Ein Tipp auf einen Ablauf oeffnet das Popup der Waschmaschine, beim Eintrag eines Trockners seines.
  _waescheKachel(liste, ablaeufe, uhr) {
    if (!ablaeufe.length && !waescheDa(liste)) return "";
    const symbole = ["waschmaschine", "vor", "trockner"];
    const zeilen = ablaeufe.map((a) => {
      const schritte = ablaufTexte(a, this._zone, uhr.datum).map((s, i) => `<li class="aschritt ${s.lage}" data-schritt="${i + 1}">`
        + `<span class="apunkt">${ic(symbole[i])}</span><div><b>${schutz(s.titel)}</b><small>${schutz(s.zeile)}</small></div></li>`).join("");
      const titel = [a.wmName, a.trocknerName].filter(Boolean).join(" → ");
      const geraet = a.wm || a.trockner;
      const programm = a.programm ? `<span class="aprog">Trocknerprogramm: <b>${schutz(a.programm)}</b></span>`
        : a.status === "trocknet" ? "" : `<span class="aprog">Trocknerprogramm offen</span>`;
      return `<button type="button" class="ablauf ${schutz(a.status)}" data-anzeige="geraet" data-wert="${schutz(geraet)}" data-ablauf="${schutz(geraet)}"`
        + ` aria-haspopup="dialog" aria-label="${schutz(`${titel}: ${a.status === "umladen" ? "jetzt umladen" : a.schritt}`)}">`
        + `<span class="atitel">${schutz(titel)}</span><ol class="aschritte">${schritte}</ol>${programm}</button>`;
    });
    const inhalt = zeilen.length ? `<div class="ablaeufe">${zeilen.join("")}</div>` : `<div class="leer">nichts zu trocknen</div>`;
    return `<div class="kachel waeschekachel">${this._kopf("trockner", "Wäsche", "Waschen → Umladen → Trocknen")}${inhalt}</div>`;
  }

  // B der Anzeigetafel (seit 0.18.76, Abschnitt vor dieser Klasse): eine Kachel mit Namen und Hinweisen zur Tafel; ohne ihre Karte mit
  // version 2 keine. Seit 0.21.1 rechts neben der Waesche (_tafelReihe).
  _tafelKachel() {
    if (!tafelBereit()) return "";
    return `<div class="kachel tafelkachel">${this._kopf("ring", "Anzeigetafel", "wie im Esszimmer")}<div class="tafelplatz" data-tafel="seite" data-eigen></div></div>`;
  }

  // Was laeuft, wie in der Zentrale (seit 0.18.9, 06.11.: wie weit die Geraete sind und wie lange es noch dauert):
  // je Geraet,
  // das laeuft oder startet, eine Karte mit Name, dem Wort von FOXplugs, gross der Restzeit, dem Programm, einem Balken mit "% fertig"
  // und "Ende ca.". Alles von FOXplugs (lage: restzeit_min, fortschritt_prozent, ende_erwartet, sonst fertig_um), nichts gerechnet.
  // Ohne laufendes Geraet keine Karte; im Plan stehen laufende Geraete seitdem nicht mehr.
  _laeuftKarten(liste, roh, uhr) {
    const zone = this._zone;
    const karten = liste.map((g) => {
      if (!(g.zustand === "laeuft" || g.zustand === "startet")) return "";
      const lage = (roh[g.kennung] || {}).lage || {};
      const rest = rohZahl(lage.restzeit_min), anteil = rohZahl(lage.fortschritt_prozent);
      const ende = ms(lage.ende_erwartet) !== null ? ms(lage.ende_erwartet) : ms(lage.fertig_um);
      const p = anteil === null ? null : Math.max(0, Math.min(100, anteil));
      // Das Wort zum Zustand, der die Karte macht (laeuft, startet), nicht zustand_text: so sagt die Karte nie etwas anderes als das Bild.
      const wort = ZUSTAND_WORTE[g.zustand] || text(lage.zustand_text) || STRICH;
      const restText = rest !== null ? `Restzeit ${dauerText(rest)}` : g.zustand === "startet" ? "startet" : "läuft";
      return `<div class="kachel laufkarte" data-lauf="${schutz(g.kennung)}"><div class="lkopf"><span class="lic">${ic(PROFIL_SYMBOL[g.profil] || "steckdose")}</span>`
        + `<b>${schutz(g.name || g.kennung)}</b></div><div class="lwort">${schutz(wort)}</div><div class="lrest">${schutz(restText)}</div>`
        + `<div class="lprog">${schutz(text(lage.programm_name) || g.programm || STRICH)}</div><div class="lbalken"><i style="width:${p === null ? 0 : p}%"></i></div>`
        + `<div class="lfuss"><span>${p === null ? "" : `${Math.round(p)} % fertig`}</span><span>${ende !== null ? `Ende ca. ${schutz(startText(zone, ende, uhr.datum))}` : ""}</span></div></div>`;
    }).filter(Boolean);
    return karten.length ? `<div class="laufkarten${karten.length === 1 ? " eins" : ""}">${karten.join("")}</div>` : "";
  }

  // Die Geraete als Kacheln wie in der Zentrale: Symbol, Name, was es tut (laeuft: Restzeit und Leistung, darunter der Fortschritt;
  // geplant: der Start; sonst das Wort von FOXplugs). Ein Tipp oeffnet das Geraete-Popup wie das Feld. Den Hauptschalter von FOXplugs
  // (seit 0.9.1) gibt es hier seit 0.18.6 nicht mehr (05.11.).
  _geraeteReihe(w, liste, roh, uhr) {
    const kacheln = liste.map((g) => {
      const name = g.name || g.kennung;
      const lage = (roh[g.kennung] || {}).lage || {};
      const start = ms(lage.start_geplant);
      const laeuft = g.zustand === "laeuft" || g.zustand === "startet";
      // Kurz wie die Felder der Uebersicht ("25 min · 1,9 kW", "morgen 11:00"), damit es auch am Handy ganz zu lesen ist.
      const rest = g.restzeit_min !== null && g.restzeit_min !== undefined ? dauerText(g.restzeit_min) : g.zustand === "startet" ? "startet" : "läuft";
      const bis = g.zustand === "umladen" ? ms(lage.umladen_bis) : null;
      const wert = laeuft ? `${rest} · ${leistung(g.leistung_w)}` : start !== null && g.zustand !== "fertig" ? startText(this._zone, start, uhr.datum)
        : bis !== null ? `umladen bis ${zeitText(this._zone, bis, false)}` : (ZUSTAND_WORTE[g.zustand] || g.zustand || STRICH).toLowerCase();
      const art = laeuft ? " an" : g.zustand === "fertig" ? " fertig" : start !== null || ["wartet", "geplant", "geladen", "umladen"].includes(g.zustand) ? " geplant"
        : ["fehler", "offline"].includes(g.zustand) ? " rot" : "";
      const fort = laeuft && g.fortschritt !== null && g.fortschritt !== undefined
        ? `<span class="gfort"><i style="width:${Math.max(0, Math.min(100, g.fortschritt))}%"></i></span>` : "";
      return `<button type="button" class="gruppe g-geraet${art}${fort ? " mitfort" : ""}" data-anzeige="geraet" data-wert="${schutz(g.kennung)}" data-feld="${schutz(g.kennung)}" aria-haspopup="dialog"
        aria-label="${schutz(`${name}: ${wert}`)}"><span class="gsymbol">${ic(PROFIL_SYMBOL[g.profil] || "steckdose")}</span><b>${schutz(name)}</b><small>${schutz(wert)}</small>${fort}</button>`;
    });
    return `<div class="gruppenreihe">${kacheln.join("")}</div>`;
  }

  // Der Plan (seit 0.9.1, 02.11.): je Geraet, das laeuft, wartet oder geplant ist, was FOXplugs vorhat - Programm,
  // Betriebsart, Start oder seit wann es laeuft, das erwartete Ende und warum es wartet. Die Zeiten sind die von FOXplugs. Ab drei
  // Eintraegen steht er seit 0.9.2 zweispaltig (02.11.): einspaltig war die Seite am
  // Wandtablet mit drei Eintraegen 1085 px hoch, mit vier 1204 px, bei 1050 px Bildschirm.
  // Seit 0.18.74 traegt ihr Kopf rechts den Knopf "Programme pflegen" (Abschnitt PROGRAMMPFLEGE), den einen Platz der Pflege: das Programm
  // und seine Dauer sind, womit FOXplugs plant. Nur wenn es ein Geraet gibt (bis Stufe 3f eins, das kein Dauerlaeufer ist).
  _planKachel(liste, roh, uhr) {
    const zone = this._zone;
    const pflege = Object.values(roh).some((d) => d)
      ? `<button type="button" class="pflegeknopf" data-anzeige="programme" aria-haspopup="dialog" title="Programme der Geräte pflegen: ändern, neu, aus- und einblenden, löschen">${ic("liste")}<span>Programme pflegen</span></button>`
      : "";
    const zeilen = liste.map((g) => {
      const lage = (roh[g.kennung] || {}).lage || {};
      const laeuft = g.zustand === "laeuft" || g.zustand === "startet";
      const start = ms(lage.start_geplant), seit = ms(lage.laeuft_seit);
      const ende = ms(lage.ende_erwartet) !== null ? ms(lage.ende_erwartet) : ms(lage.fertig_um);
      // Seit 0.18.9 steht, was laeuft, in seiner Karte unter dem Bild (_laeuftKarten), nicht mehr hier.
      if (laeuft || (start === null && !["wartet", "geplant", "geladen"].includes(g.zustand))) return "";
      const was = [lage.programm_name || g.programm, BETRIEBSART_WORTE[lage.betriebsart]].filter(Boolean).join(" · ");
      const wann = [laeuft ? (seit !== null ? `läuft seit ${zeitText(zone, seit, false)}` : "läuft") : start !== null ? `Start ${startText(zone, start, uhr.datum)}`
        : lage.stufe_text || (ZUSTAND_WORTE[g.zustand] || "").toLowerCase(), ende !== null ? `fertig ${startText(zone, ende, uhr.datum)}` : ""].filter(Boolean).join(" · ");
      return `<div class="planzeile${laeuft ? " an" : ""}" data-plan="${schutz(g.kennung)}">${ic(PROFIL_SYMBOL[g.profil] || "steckdose", laeuft ? "an" : "")}
        <div><b>${schutz(g.name || g.kennung)}</b><small>${schutz(was || STRICH)}</small>${lage.grund_text ? `<small class="grund">${schutz(lage.grund_text)}</small>` : ""}</div>
        <span>${schutz(wann)}</span></div>`;
    }).filter(Boolean);
    return `<div class="kachel">${this._kopf("uhr", "Plan", "was wann startet", pflege)}${zeilen.length
      ? `<div class="planliste${zeilen.length >= 3 ? " zweispaltig" : ""}">${zeilen.join("")}</div>` : `<div class="leer">${liste.some((g) => g.zustand === "laeuft" || g.zustand === "startet") ? "Sonst ist nichts geplant." : "Nichts geplant, kein Gerät läuft."}</div>`}</div>`;
  }

  // Verbrauch heute je Geraet (seit 0.9.1, 02.11.): der Zaehler, den HAs Energie-Dashboard fuer die Dose
  // des Geraets fuehrt (device_consumption; dieselbe Dose wie device_key von FOXplugs, erkannt am Geraet in HAs Verzeichnis), seine
  // Aenderung seit Mitternacht aus der Langzeitstatistik, in vollen Stunden. Gezaehlt wird, gerechnet nicht. Seit 0.20.2 die Dose aus
  // FOXhomes Teileliste (geraetDose): nach einem Umzug im Dialog die neue, nicht mehr der Schluessel des Geraets.
  _verbrauchKachel(liste, uhr) {
    const prefs = this._verlauf("energie_prefs", { type: "energy/get_prefs" });
    const geraete = (this._hass && this._hass.entities) || {};
    const zaehlerVon = (kennung) => {
      const dose = geraete[kennung];
      const eintraege = (prefs.daten && Array.isArray(prefs.daten.device_consumption)) ? prefs.daten.device_consumption : [];
      const e = dose && dose.device_id ? eintraege.find((x) => x && geraete[x.stat_consumption] && geraete[x.stat_consumption].device_id === dose.device_id) : null;
      return e ? e.stat_consumption : null;
    };
    const paare = liste.map((g) => [g, zaehlerVon(geraetDose(this._hass, g.kennung))]);
    const ids = paare.map(([, z]) => z).filter(Boolean);
    const beginn = mitternacht(this._zone, uhr.datum);
    const v = ids.length ? this._verlauf(`geraete_heute:${ids.join(",")}`, { type: "recorder/statistics_during_period", start_time: beginn.toISOString(),
      statistic_ids: ids, period: "hour", types: ["change"], units: { energy: "kWh" } }) : { daten: null, fehler: null };
    const kwhVon = (z) => (v.daten && Array.isArray(v.daten[z]) ? v.daten[z].reduce((s, p) => s + (rohZahl(p && p.change) || 0), 0) : null);
    const werte = paare.map(([g, z]) => ({ g, menge: z ? kwhVon(z) : null, ohne: !z }));
    const summe = werte.reduce((s, x) => s + (x.menge || 0), 0);
    // Der Balken folgt der Zahl, die in der Zeile steht (seit 0.9.3, 02.11.): live stand bei der Spuelmaschine
    // 0,00 kWh mit einem Balken zu 21 % (0,000211 kWh, gerechnet gegen mindestens 1 Wh). Gerundet wird wie in kwh().
    const gezeigt = (m) => (m ? Number(m.toFixed(2)) : 0);
    const hoechst = Math.max(0.01, ...werte.map((x) => gezeigt(x.menge)));
    const zeilen = werte.map(({ g, menge, ohne }) => `<div class="verbrauchzeile" data-verbrauch="${schutz(g.kennung)}"><span>${schutz(g.name || g.kennung)}</span>
      <b>${ohne ? "kein Zähler" : menge === null ? STRICH : schutz(kwh(menge, 2))}</b><i><em style="width:${Math.round((gezeigt(menge) / hoechst) * 100)}%"></em></i></div>`).join("");
    const stand = prefs.fehler || v.fehler ? `<div class="fuss">Verbrauch nicht lesbar</div>` : !prefs.daten || (ids.length && !v.daten) ? `<div class="fuss">wird gelesen …</div>` : "";
    return `<div class="kachel">${this._kopf("blitz", "Verbrauch heute", `seit Mitternacht · ${schutz(kwh(summe, 2))}`)}<div class="verbrauchliste">${zeilen}</div>${stand}</div>`;
  }
}

class FoxhomeHausCard extends mitFeldern(FoxhomeKarte) {
  get teil() { return "haus"; }
  get titel() { return "Haus"; }
  get spruch() { return "Alle Räume auf einen Blick."; }
  // In der Uebersicht klein das FOXhome-Logo (26.10.); auf der Seite
  // bleibt der Titel, sonst stuende das Logo dort zweimal (Kopfzeile und Seite).
  get logo() { return "FOXhome.webp"; }
  get standardZeitraum() { return "tag"; }
  // Das Haus liest HAs Verzeichnisse und Zustaende direkt, nicht ueber den Katalog von FOXhome.
  get _brauchtKatalog() { return false; }

  // Ein Soll der Leiste Heizung, das noch nicht hinaus ist, geht mit der Karte (seit 0.18.60).
  disconnectedCallback() {
    clearTimeout(this._heizUhr);
    super.disconnectedCallback();
  }

  _haus() {
    const stockwerke = hausRaeume(this._hass);
    return { stockwerke, lage: hausLage(stockwerke), schloesser: alleSchloesser(this._hass), schalter: bildSchalter(this._hass) };
  }

  // Ein Tipp auf ein Feld im Haus-Bild oeffnet sein Popup (Abschnitt HAUS-POPUP). Das Oeffnen ruft keinen Dienst, der etwas
  // schaltet; seit 0.11.0 liest das Fenster Schloesser die Ausweis-Scans ueber foxcore.get_access_log (ohne Wirkung; seit 0.18.69 die
  // Domain aus dienste, foxcore oder foxhome). Ein einzelner
  // Hausschalter schaltet seit 0.8.6 am Feld selbst, ohne Popup (27.10.: ein Tipp schaltet ein, Halten schaltet aus).
  // Seit 0.9.0 oeffnen auch die Gruppen und die Raeume der Seite ihr Fenster; ein Raum kommt als "raum:<Bereich>".
  _hausOeffnen(art, knopf) {
    if (art.startsWith("raum:")) {
      this._popup = FoxhomeHausPopup.oeffnen(this, knopf, { _art: "raum", _raum: art.slice(5) });
      return;
    }
    const liste = art === "schalter" ? bildSchalter(this._hass) : [];
    if (liste.length === 1) {
      this._feldTipp(liste[0]);
      return;
    }
    if (HAUS_ARTEN[art]) this._popup = FoxhomeHausPopup.oeffnen(this, knopf, { _art: art });
  }

  // Ein Tipp aufs Feld des einzelnen Hausschalters, am Zustand von jetzt: aus -> einschalten; an -> nur der Hinweis, denn aus
  // geht nur durch Halten; nicht erreichbar -> nichts.
  // Ein Tipp auf ein Geraet der Kachel Raum (seit 0.18.53): Licht und Schalter schalten, Rollladen und
  // Heizung oeffnen ein Popup mit ihrer Steuerung.
  // Licht und Schalter des Raums: aus ein Tipp an; an schaltet ein Schalter nur gehalten aus (aus: true kommt aus _haltEnde), ein Licht
  // seit 0.20.4 mit einem Tipp; am Zustand von jetzt und nur solche, die der Raum zeigt; der Rechner, die
  // Heizung und der Rollladen oeffnen ein Fenster nur mit ihrer Steuerung (einzeln).
  _raumGeraet(wert, knopf, aus = false) {
    const i = String(wert).indexOf(":"), art = String(wert).slice(0, i), id = String(wert).slice(i + 1);
    const raumId = this._config && this._config.raum ? String(this._config.raum) : "";
    const r = hausRaeume(this._hass).flatMap((f) => f.raeume).find((x) => x.id === raumId || x.name === raumId) || null;
    if (!r || !id) return;
    if (art === "licht") {
      const l = r.lichter.find((x) => x.id === id), s = this._hass.states[id];
      if (!l || !s || !["on", "off"].includes(s.state)) return;
      // Seit 0.20.4 (17.12.2026) schaltet ein Tipp ein Licht um, auch aus, ohne Halten (siehe _raumHeld); gehalten (aus) nur aus, nie ein.
      // Ein zweiter Tipp aufs selbe Licht binnen POPUP_ZEITEN.sperre_ms geht ins Leere (wie im Fenster): ein Doppeltipp schaltet nicht hin
      // und gleich zurueck.
      const sperre = this._lichtSperre || (this._lichtSperre = {}), jetzt = Date.now();
      if (jetzt < (sperre[id] || 0) || (aus && s.state !== "on")) return;
      sperre[id] = jetzt + POPUP_ZEITEN.sperre_ms;
      this._feldRufen("light", s.state === "on" ? "turn_off" : "turn_on", { entity_id: id });
      return;
    }
    if (art === "schalter") {
      const extra = (this._config && Array.isArray(this._config.geraete) && this._config.geraete) || [];
      const x = schalterMitGeraeten(this._hass, this._config).find((y) => y.id === id && (y.raumId === r.id || extra.includes(y.id)));
      if (!x || rechnerZu(this._config, id) || !["on", "off"].includes(x.zustand)) return;
      if (aus) { if (x.zustand === "on") this._feldRufen("switch", "turn_off", { entity_id: id }); }
      else if (x.zustand === "off") this._feldRufen("switch", "turn_on", { entity_id: id });
      else this._hinweisSetzen(`${HALTEN_WORTE.turn_off}: gedrückt halten, bis das Feld voll ist.`, id);
      return;
    }
    if (!aus && ["rechner", "heizung", "rollladen", "luefter", "schloss"].includes(art)) this._popup = FoxhomeHausPopup.oeffnen(this, knopf, { _art: "einzeln", _einzeln: { art, id } });
  }

  _feldTipp(x) {
    if (x.zustand === "off") this._schalten("turn_on", x);
    else if (x.zustand === "on") this._hinweisSetzen(`${HALTEN_WORTE.turn_off}: gedrückt halten, bis das Feld voll ist.`);
  }

  // Gehalten am Feld: aus, wenn es jetzt genau einen Hausschalter gibt und er an ist.
  _haltEnde(h) {
    this._halt = null;
    this._haltRaeumen(h);
    // Seit 0.18.53 auch die Kachel Raum: gehalten an einem Licht oder Schalter, das an ist, aus.
    if (/^(licht|schalter):/.test(String(h.schloss || ""))) {
      if (h.befehl === "turn_off") this._raumGeraet(h.schloss, null, true);
      return;
    }
    const liste = bildSchalter(this._hass);
    const x = liste.length === 1 ? liste[0] : null;
    if (h.befehl !== "turn_off" || !x || x.zustand !== "on") {
      this._hinweisSetzen(x ? `${x.name}: ${schalterWort(x)} – Ausschalten nicht gesendet` : "Diesen Schalter meldet HA nicht.");
      return;
    }
    this._schalten("turn_off", x);
  }

  // Der Weg hinaus vom Feld: nur switch.turn_on und switch.turn_off an den Hausschalter.
  _schalten(dienst, x) {
    return this._feldRufen("switch", dienst, { entity_id: x.id });
  }

  // Kurze Woerter, damit die Statusreihe auch in der schmalen Spalte (vier nebeneinander) nicht abschneidet. Jedes Feld ist der
  // Knopf zu seinem Popup (seit 0.8.0). Seit 0.8.5 kommen die Hausschalter als fuenftes Feld dazu: einer mit seinem Namen
  // ("Fernseher"), mehrere als "Schalter" mit der Zahl, die an sind; ohne Hausschalter bleibt es bei vier Feldern. Seit 0.8.6
  // schaltet das Feld eines einzelnen selbst: aus ein Tipp, an ein Halte-Knopf (data-halten), der sich beim Halten fuellt.
  // Seit 0.9.0 traegt das Bild auf der Seite Haus statt der kleinen Felder die Gruppen wie in der Zentrale (mitGruppen); die
  // Uebersicht behaelt die Felder.
  _hausHeld({ stockwerke, lage, schloesser, schalter }, w, mitGruppen = false) {
    const offen = lage.offen.length;
    const fenster = lage.offen.filter((o) => o.art === "window").length;
    const offenWort = !offen ? "nichts" : fenster === offen ? `${offen} Fenster` : !fenster ? `${offen} ${offen === 1 ? "Tür" : "Türen"}` : `${offen} offen`;
    // Alle Schloesser, die HA fuehrt (seit 0.8.2); gezaehlt werden die erreichbaren, ein nicht erreichbares steht nur im Popup.
    const erreichbar = schloesser.filter((x) => !FEHLT.has(String(x.zustand)));
    const schloss = erreichbar.length === 1 ? erreichbar[0] : null;
    const zu = erreichbar.filter((x) => x.zustand === "locked").length;
    const felder = [
      { feld: "licht", klasse: lage.lichter ? "an" : "", symbol: "licht", wort: "Licht", wert: lage.lichter ? `${lage.lichter} an` : "alle aus" },
      { feld: "offen", klasse: offen ? "rot" : "", symbol: "fenster", wort: "Offen", wert: offenWort },
      { feld: "schloss", klasse: erreichbar.length && zu === erreichbar.length ? "an" : erreichbar.length ? "rot" : "",
        symbol: zu === erreichbar.length ? "schloss" : "schloss_offen", wort: erreichbar.length > 1 ? "Schlösser" : "Schloss",
        wert: schloss ? SCHLOSS_KURZ[schloss.zustand] || schloss.zustand || STRICH : erreichbar.length ? `${zu} von ${erreichbar.length} zu` : STRICH },
      { feld: "heizung", klasse: lage.heizen ? "an" : "", symbol: "flamme", wort: "Heizung", wert: lage.heizungen.length ? (lage.heizen ? `${lage.heizen} heizen` : "keiner heizt") : STRICH },
    ];
    if (schalter.length) {
      const einer = schalter.length === 1 ? schalter[0] : null;
      const da = schalter.filter((x) => !FEHLT.has(String(x.zustand)));
      const an = da.filter((x) => x.zustand === "on").length;
      const halten = Boolean(einer) && einer.zustand === "on";
      const h = halten && this._halt && this._halt.schloss === "schalter" ? this._halt : null;
      felder.push({ feld: "schalter", symbol: einer ? einer.symbol : "steckdose", name: einer ? einer.name : "Schalter",
        klasse: `${an ? "an" : ""}${halten ? ` halten${h ? " haelt" : ""}${h && h.voll ? " voll" : ""}` : ""}${einer && this._sendet === einer.id ? " sendet" : ""}`.trim(),
        wort: (einer && this._feldWort(einer.zustand === "on")) || (einer ? einer.name : "Schalter"),
        wert: einer ? (FEHLT.has(String(einer.zustand)) ? STRICH : schalterWort(einer)) : da.length ? `${an} von ${da.length} an` : STRICH,
        direkt: Boolean(einer), extra: halten ? ` data-halten="turn_off" style="--halten:${POPUP_ZEITEN.halten_ms}ms"` : "",
        hilfe: halten ? "zum Ausschalten gedrückt halten" : einer && einer.zustand === "off" ? "tippen zum Einschalten" : "" });
    }
    const knoepfe = felder.map((x) => `<button type="button" class="${x.klasse}" data-anzeige="haus" data-wert="${x.feld}" data-feld="${x.feld}"${x.extra || ""}${x.direkt ? "" : ' aria-haspopup="dialog"'}
        aria-label="${schutz(`${x.name || x.wort}: ${x.wert}${x.hilfe ? ` – ${x.hilfe}` : ""}`)}">${ic(x.symbol)}<b>${schutz(x.wert)}</b><span>${schutz(x.wort)}</span></button>`).join("");
    const wo = lage.lichtRaeume.length ? `Licht: ${lage.lichtRaeume.join(", ")}` : "kein Licht an";
    const warnung = lage.wasser.length ? `<div class="unter warnung">Wasser gemeldet: ${schutz(lage.wasser.map((x) => x.raum).join(", "))}</div>` : "";
    // Oben rechts die Aussentemperatur (26.10.),
    // derselbe Fuehler wie in der Kopfzeile, ueber den Katalog von FOXhome.
    const aussen = w && w.aussen_c !== null && w.aussen_c !== undefined
      ? `<div class="eckwert">${ic("thermometer")}<div><b>${schutz(grad(w.aussen_c))}</b><span>Außen</span></div></div>` : "";
    const reihe = mitGruppen ? this._gruppenReihe({ lage, schloesser }, felder.find((x) => x.feld === "schalter") || null)
      : `<div class="statusreihe${felder.length > 4 ? " fuenf" : ""}">${knoepfe}</div>`;
    return this._held(`${this._kopf("haus", "Haus", `${lage.raeume} Räume`)}
      <div class="gross">${lage.lichter}<small>${lage.lichter === 1 ? "Licht an" : "Lichter an"}</small></div>
      <div class="unter">${schutz(wo)}</div>${warnung}`, aussen, reihe);
  }

  // Kernfakten fuer die Uebersicht: nur das Bild mit dem Hausstatus (26.10.).
  // Die Raeume stehen auf der Seite Haus.
  _kern(w) {
    const raum = this._config && this._config.raum;
    return raum ? this._raumHeld(String(raum)) : this._hausHeld(this._haus(), w);
  }

  // Ein Raum als Kachel (seit 0.18.49, Office im Buero, nur mit den Geraeten des Raums): oben der Name
  // und die Feuchte, gross die Lichter, die an sind, rechts die Temperatur des Raums; darunter je Geraet eine Kachel: Lichter, Schalter
  // (Hausschalter im Raum und geraete aus der Konfiguration, ein Rechner mit seinem Zustand), Heizung, Rollladen, Fenster. Ein Tipp
  // oeffnet das Fenster des Raums mit allen Knoepfen, wie im Haus.
  _raumHeld(raumId) {
    const r = hausRaeume(this._hass).flatMap((f) => f.raeume).find((x) => x.id === raumId || x.name === raumId) || null;
    if (!r) return this._held(`${this._kopf("haus", raumId, "HA meldet diesen Raum nicht")}`);
    const st = (id) => (id && this._hass && this._hass.states[id]) || null;
    const extra = (this._config && Array.isArray(this._config.geraete) && this._config.geraete) || [];
    // Seit 0.18.53 traegt jedes Geraet sein Ziel: Licht und Schalter schalten am Feld, Rechner, Heizung und Rollladen oeffnen ihr Fenster.
    const geraete = r.lichter.map((l) => ({ art: "licht", symbol: "licht", name: l.name, an: l.an, wert: l.an ? (l.hell ? `an · ${l.hell} %` : "an") : "aus",
      ziel: `licht:${l.id}`, id: l.id, direkt: true }));
    for (const x of schalterMitGeraeten(this._hass, this._config).filter((y) => y.raumId === r.id || extra.includes(y.id))) {
      const rc = rechnerZu(this._config, x.id), lauf = rc ? st(rc.laeuft) : null;
      const wert = FEHLT.has(String(x.zustand)) ? "nicht erreichbar" : x.zustand === "off" ? "aus" : rc ? (lauf && lauf.state === "on" ? "läuft" : "an") : schalterWort(x);
      geraete.push({ art: "schalter", symbol: rc ? "rechner" : x.symbol, name: rc ? rc.name || x.name : x.name, an: x.zustand === "on", wert,
        ziel: `${rc ? "rechner" : "schalter"}:${x.id}`, id: x.id, direkt: !rc });
    }
    // Seit 0.18.60 mit heizung_direkt (26.11., fuer ein Raumtablet):
    // ein Thermostat mit einem Soll steht als Leiste unter den Kacheln, Soll -/+ und Modi am Feld; die
    // anderen bleiben Kachel.
    const leiste = this._config && this._config.heizung_direkt ? r.heizungen.filter((h) => Boolean(h.merkmale & 1) && h.soll !== null) : [];
    for (const h of r.heizungen.filter((x) => !leiste.includes(x))) geraete.push({ art: "heizung", symbol: "flamme", name: "Heizung", an: heizt(h), wert: `${heizt(h) ? "heizt" : h.modus === "off" ? "aus" : "an"} · ${sollText(h)}`,
      ziel: `heizung:${h.id}`, id: h.id });
    for (const l of r.luefter) geraete.push({ art: "luefter", symbol: "luefter", name: "Lüfter", an: Boolean(l.lauf && l.lauf.an), wert: luefterText(l),
      ziel: `luefter:${l.id}`, id: l.id });
    for (const x of r.rolllaeden) geraete.push({ art: "rollladen", symbol: "rollladen", name: rollKachel(x.name, r.name, r.rolllaeden.length), wert: rollladenZu(x) ? "zu" : x.position !== null && x.position < 100 ? `${x.position} % offen` : "offen",
      ziel: `rollladen:${x.id}`, id: x.id });
    for (const x of raumSchloesser(this._config, this._hass)) geraete.push({ art: "schloss", symbol: x.zu ? "schloss" : "schloss_offen", name: x.name,
      an: x.zu, rot: x.tuerOffen, wert: x.wert, ziel: `schloss:${x.id}`, id: x.id });
    // Seit 0.18.52 ohne Fenster und Tueren (wer im Raum sitzt, sieht ein offenes Fenster selbst); im Fenster
    // des Raums stehen sie weiter.
    const an = r.lichter.filter((l) => l.an);
    const temp = r.temperaturen.length ? `${r.temperaturen.map((x) => komma(x, 1)).join(" · ")} °C` : "";
    const feuchte = r.feuchten.length ? `${komma(mitte(r.feuchten), 0)} % Feuchte` : "";
    const knoepfe = geraete.map((g) => {
      // Was an ist, schaltet nur durch Halten aus (seit 0.18.53, wie bei den anderen Knoepfen);
      // beim Halten fuellt sich die Kachel, ein kurzer Tipp zeigt "halten". Seit 0.20.4 (17.12.2026, auf Wunsch des Betreibers) nicht
      // ein Licht: das ist schnell wieder an, ein Tipp schaltet es aus; Schalter, also Geraete, halten weiter.
      const halten = g.direkt && g.an && g.art !== "licht", h = halten && this._halt && this._halt.schloss === g.ziel ? this._halt : null;
      const wort = (halten && this._feldWort(true, g.id)) || g.wert;
      return `<button type="button" class="gruppe g-${g.art}${g.an ? " an" : ""}${g.rot ? " rot" : ""}${halten ? " halten" : ""}${h ? " haelt" : ""}${h && h.voll ? " voll" : ""}${this._sendet === g.id ? " sendet" : ""}" data-anzeige="raumgeraet" data-wert="${schutz(g.ziel)}"${halten ? ` data-halten="turn_off" style="--halten:${POPUP_ZEITEN.halten_ms}ms"` : ""}
      ${g.direkt ? `aria-pressed="${Boolean(g.an)}"` : 'aria-haspopup="dialog"'} aria-label="${schutz(`${g.name}: ${g.wert}${halten ? " – zum Ausschalten gedrückt halten" : g.direkt ? (g.an ? " – tippen zum Ausschalten" : " – tippen zum Einschalten") : ""}`)}"><span class="gsymbol">${ic(g.symbol)}</span><b>${schutz(g.name)}</b><small>${schutz(wort)}</small></button>`;
    });
    const eck = temp ? `<div class="eckwert">${ic("thermometer")}<div><b>${schutz(temp)}</b><span>Raum</span></div></div>` : "";
    return this._held(`${this._kopf("haus", r.name, feuchte || `${geraete.length} Geräte`)}
      <div class="gross">${an.length}<small>${an.length === 1 ? "Licht an" : "Lichter an"}</small></div>
      <div class="unter">${schutz(an.length ? `an: ${an.map((l) => l.name).join(", ")}` : "kein Licht an")}</div>`, eck,
      `<div class="gruppenreihe raumreihe${[3, 5, 6].includes(knoepfe.length) ? " drei" : ""}">${knoepfe.join("")}</div>${leiste.map((h) => this._heizLeiste(h)).join("")}`);
  }

  // Die Heizung als Leiste in der Kachel Raum (seit 0.18.60, heizung_direkt): Zustand und Raumtemperatur, das Soll mit -/+ (der Wunsch steht
  // sofort da und geht POPUP_ZEITEN.soll_ms nach dem letzten Tipp hinaus, wie im Fenster) und die Modi des Thermostats (sichtbareModi).
  _heizLeiste(h) {
    const w = this._heizWunsch(h);
    const soll = w ? w.temperature : h.soll;
    const wort = KLIMA_WORTE[h.aktion] || MODUS_WORTE[h.modus] || h.modus || "";
    const knopf = (wert, text, mehr = "") => `<button type="button" class="rhknopf" data-anzeige="raumheizung" data-wert="${schutz(wert)}"${mehr}>${text}</button>`;
    const modi = sichtbareModi(h.modi, h.modus).map((m) => knopf(`modus|${h.id}|${m}`, schutz(MODUS_WORTE[m] || m), ` aria-pressed="${m === h.modus}"`)).join("");
    return `<div class="raumheizung${heizt(h) ? " heizt" : ""}${this._sendet === h.id ? " sendet" : ""}${w ? " wunsch" : ""}" data-heizung="${schutz(h.id)}">
      <span class="gsymbol">${ic("flamme")}</span><div class="rhname"><b>Heizung</b><small>${schutz(`${wort} · ${grad(h.ist)}`)}</small></div>
      <div class="rhsoll"><span>Soll</span>${knopf(`soll|${h.id}|-1`, "−", ' aria-label="Heizung kälter"')}<b>${schutz(grad(soll))}</b>${knopf(`soll|${h.id}|1`, "+", ' aria-label="Heizung wärmer"')}</div>
      ${modi ? `<div class="rhmodi">${modi}</div>` : ""}</div>`;
  }

  // Ein Tipp in der Leiste (seit 0.18.60): ein Modus sofort (climate.set_hvac_mode, nur einer, den das Thermostat anbietet und der nicht schon
  // gilt); Soll -/+ als Wunsch im Schritt und zwischen den Grenzen des Thermostats, eine Sekunde nach dem letzten Tipp ein climate.set_temperature.
  _raumHeizung(wert) {
    const [art, id, x] = String(wert).split("|");
    const raumId = this._config && this._config.raum ? String(this._config.raum) : "";
    const r = hausRaeume(this._hass).flatMap((f) => f.raeume).find((y) => y.id === raumId || y.name === raumId) || null;
    const h = r && this._config.heizung_direkt ? r.heizungen.find((y) => y.id === id) : null;
    if (!h) return;
    if (art === "modus") {
      if (h.modi.includes(x) && h.modus !== x) this._feldRufen("climate", "set_hvac_mode", { entity_id: id, hvac_mode: x });
      return;
    }
    const richtung = Number(x);
    if (art !== "soll" || ![1, -1].includes(richtung) || h.soll === null) return;
    const schritt = h.schritt > 0 ? h.schritt : 0.5;
    const w = this._heizWunsch(h);
    const alt = w ? w.temperature : h.soll;
    const neu = Math.min(h.max ?? Infinity, Math.max(h.min ?? -Infinity, Math.round((alt + richtung * schritt) / schritt) * schritt));
    if (Math.round(neu * 10) / 10 === alt) return;
    this._heizWuensche = { ...(this._heizWuensche || {}), [id]: { temperature: Math.round(neu * 10) / 10, gesendet: false } };
    clearTimeout(this._heizUhr);
    this._heizUhr = setTimeout(() => this._heizSenden(id), POPUP_ZEITEN.soll_ms);
    this._zeichnen();
  }

  // Der Wunsch geht hinaus, sobald kein anderer Befehl laeuft; er steht, bis HA ihn meldet, hoechstens 10 s danach.
  _heizSenden(id) {
    const w = this._heizWuensche && this._heizWuensche[id];
    if (!w || w.gesendet) return;
    if (this._sendet) {
      this._heizUhr = setTimeout(() => this._heizSenden(id), 500);
      return;
    }
    Object.assign(w, { gesendet: true, bis: Date.now() + 10000 });
    this._feldRufen("climate", "set_temperature", { entity_id: id, temperature: w.temperature });
    setTimeout(() => this._zeichnen(), 10050);
  }

  _heizWunsch(h) {
    const w = this._heizWuensche && this._heizWuensche[h.id];
    if (!w) return null;
    if (w.gesendet && (w.temperature === h.soll || Date.now() > w.bis)) {
      delete this._heizWuensche[h.id];
      return null;
    }
    return w;
  }

  // Die Seite Haus wie die Wand der Zentrale (seit 0.9.0, 01.11.):
  // im Bild die Gruppen, darunter
  // je Stockwerk eine Reihe Raeume, alles Knoepfe; was dahinter steht, zeigt ein Fenster. Die langen Raumkacheln, die Listen
  // Heizung und Tueren und der Titel der Seite fielen dafuer weg: so passt die Seite am Wandtablet auf einen Bildschirm.
  _inhalt(w) {
    const t = this._stuecke(w);
    return `${t.held}${t.raeume}`;
  }

  // An der Wand aus zwei iPads (seit 0.14.0): links das Bild mit den Gruppen, rechts die Raeume je Stockwerk.
  _teile(w) {
    const t = this._stuecke(w);
    return { links: t.held, rechts: t.raeume };
  }

  _stuecke(w) {
    const haus = this._haus();
    return { held: this._hausHeld(haus, w, true), raeume: this._raumReihe(haus) };
  }

  // Die Gruppen wie in der Zentrale: Symbol, Name, ein Wort zum Stand und oben rechts eine Zahl. Gezaehlt wird, gerechnet nicht
  // (kein Mittel der Temperaturen). Rolllaeden und Saugroboter nur, wo HA welche meldet. Der Fernseher (tv: das Feld aus
  // _hausHeld) bleibt, was er als Feld war: aus ein Tipp, an ein Halte-Knopf, bei mehreren Fernsehern ein Fenster.
  _gruppenReihe({ lage, schloesser }, tv) {
    const offen = lage.offen.length;
    const erreichbar = schloesser.filter((x) => !FEHLT.has(String(x.zustand)));
    const zu = erreichbar.filter((x) => x.zustand === "locked").length;
    const roll = lage.rolllaeden.length, rollZu = lage.rolllaeden.filter(rollladenZu).length;
    const robo = lage.robos[0] || null;
    const kameras = hausKameras(this._hass), drucker = hausDrucker(this._hass)[0] || null;
    const melderAn = kameras.flatMap((k) => k.melder.filter((m) => m.an));
    const erkannt = melderAn.find((m) => m.name === "Person") || melderAn[0] || null;
    const gruppen = [
      { art: "licht", symbol: "licht", name: "Licht", an: lage.lichter > 0, zahl: lage.lichter || "", wert: lage.lichter ? `${lage.lichter} an` : "alle aus" },
      { art: "heizung", symbol: "flamme", name: "Heizung", an: lage.heizen > 0, zahl: lage.heizen || "",
        wert: lage.heizungen.length ? (lage.heizen ? `${lage.heizen} ${lage.heizen === 1 ? "heizt" : "heizen"}` : "keiner heizt") : STRICH },
      { art: "offen", symbol: "fenster", name: "Fenster", rot: offen > 0, zahl: offen || "", wert: offen ? `${offen} offen` : "alles zu" },
      { art: "schloss", symbol: zu === erreichbar.length ? "schloss" : "schloss_offen", name: erreichbar.length === 1 ? "Schloss" : "Schlösser",
        an: erreichbar.length > 0 && zu === erreichbar.length, rot: zu < erreichbar.length, zahl: zu < erreichbar.length ? erreichbar.length - zu : "",
        wert: erreichbar.length ? `${zu} von ${erreichbar.length} zu` : STRICH },
      roll ? { art: "rollladen", symbol: "rollladen", name: "Rollläden", zahl: "",
        wert: rollZu === roll ? "alle zu" : !rollZu ? "alle offen" : `${roll - rollZu} offen` } : null,
      robo ? { art: "robo", symbol: "robo", name: "Robo", an: robo.zustand === "cleaning", zahl: "", wert: ROBO_WORTE[robo.zustand] || robo.zustand } : null,
      kameras.length ? { art: "kamera", symbol: "kamera", name: kameras.length === 1 ? "Kamera" : "Kameras", an: Boolean(erkannt), zahl: "",
        wert: erkannt ? `${erkannt.name} erkannt` : "ruhig", wertKurz: erkannt ? erkannt.name : "" } : null,
      drucker ? { art: "drucker", symbol: "drucker", name: "3D-Drucker", nameKurz: "Drucker", an: drucker.status === "running", zahl: "",
        wert: druckWort(drucker), wertKurz: ["running", "pause"].includes(drucker.status) && rohZahl(drucker.fortschritt) !== null ? `${komma(rohZahl(drucker.fortschritt), 0)} %` : "" } : null,
    ].filter(Boolean);
    const knoepfe = gruppen.map((g) => `<button type="button" class="gruppe g-${g.art}${g.an ? " an" : ""}${g.rot ? " rot" : ""}" data-anzeige="haus" data-wert="${g.art}"
      aria-haspopup="dialog" aria-label="${schutz(`${g.name}: ${g.wert}`)}"><span class="gsymbol">${ic(g.symbol)}</span><b>${zweiWorte(g.name, g.nameKurz)}</b><small>${zweiWorte(g.wert, g.wertKurz)}</small>${g.zahl !== ""
        ? `<i class="plakette">${schutz(String(g.zahl))}</i>` : ""}</button>`);
    if (tv) {
      knoepfe.push(`<button type="button" class="gruppe g-schalter ${tv.klasse}" data-anzeige="haus" data-wert="schalter" data-feld="schalter"${tv.extra || ""}${tv.direkt ? "" : ' aria-haspopup="dialog"'}
        aria-label="${schutz(`${tv.name || tv.wort}: ${tv.wert}${tv.hilfe ? ` – ${tv.hilfe}` : ""}`)}"><span class="gsymbol">${ic(tv.symbol)}</span><b>${schutz(tv.wort)}</b><small>${schutz(tv.wert)}</small></button>`);
    }
    // Mehr als acht Gruppen (seit 0.11.0 mit Kameras und 3D-Drucker) stehen am Handy zu fuenf je Reihe: so bleibt es bei zwei Reihen
    // und das Bild so hoch wie auf den anderen Seiten (26.10.).
    return `<div class="gruppenreihe${knoepfe.length > 8 ? " viele" : ""}">${knoepfe.join("")}</div>`;
  }

  // Je Stockwerk eine Reihe Raeume, in HAs Reihenfolge der Stockwerke und nach Namen; der Name des Stockwerks steht links
  // daneben (am Handy darueber), so bleibt die Seite am Wandtablet auf einem Bildschirm.
  _raumReihe({ stockwerke }) {
    return stockwerke.map((f) => `<div class="stockwerk"><div class="abschnitt stock">${schutz(f.name)}</div>
      <div class="raumreihe">${f.raeume.map((r) => this._raumKnopf(r)).join("")}</div></div>`).join("") || `<div class="leer">HA kennt keine Räume mit Stockwerk.</div>`;
  }

  // Ein Raum als Knopf: das Symbol des Bereichs aus HA, Name, Temperatur und Feuchte; oben rechts, wie viel dort an ist (Licht und
  // Hausschalter), oben links eine Flamme, wenn er heizt; rot umrandet, wenn etwas offen steht oder Wasser gemeldet ist.
  _raumKnopf(r) {
    const an = r.lichter.filter((l) => l.an).length + r.schalter.filter((x) => x.zustand === "on").length;
    const rot = r.oeffnungen.some((o) => o.offen) || r.wasser.length > 0;
    const werte = [r.temperaturen.length ? `${r.temperaturen.map((t) => komma(t, 1)).join(" · ")} °C` : "",
      r.feuchten.length ? `${komma(mitte(r.feuchten), 0)} %` : ""].filter(Boolean).join(" · ");
    // Ein Symbol von HA (mdi immer, ein Paket wie phu nur, wenn es angemeldet ist), sonst das eigene Haus.
    const symbol = r.symbol && (String(r.symbol).startsWith("mdi:") || iconPaket(String(r.symbol).split(":")[0]))
      ? `<ha-icon class="ic" icon="${schutz(r.symbol)}" aria-hidden="true"></ha-icon>` : ic("haus");
    return `<button type="button" class="raumknopf${an ? " an" : ""}${rot ? " rot" : ""}" data-anzeige="haus" data-wert="raum:${schutz(r.id)}" data-raum="${schutz(r.id)}"
      aria-haspopup="dialog" aria-label="${schutz(`${r.name}${werte ? `: ${werte}` : ""}${an ? `, ${an} an` : ""}`)}"><span class="rsymbol">${symbol}</span>
      <b>${schutz(r.name)}</b><small>${schutz(werte)}</small>${an ? `<i class="plakette">${an}</i>` : ""}${r.heizungen.some(heizt) ? `<i class="rflamme">${ic("flamme", "heizt")}</i>` : ""}</button>`;
  }
}

// Rollladen-Stellung: alle gleich als ein Wort (offen, zu, 40 %), sonst je Rollladen.
export function rolllaedenText(liste) {
  const wort = (r) => (r.position === 100 ? "offen" : r.position === 0 ? "zu" : r.position !== null ? `${komma(r.position, 0)} %`
    : r.zustand === "open" ? "offen" : r.zustand === "closed" ? "zu" : r.zustand);
  const woerter = liste.map(wort);
  return woerter.every((x) => x === woerter[0]) ? woerter[0] : woerter.join(" · ");
}

// --- GERAETE-POPUP (seit 0.7.0, das erste Schalten in FOXhome) ---------------------------------------------------------------
// Seit 26.10.2026: alle Geraete in FOXdev, ein Tipp oeffnet ihr Popup mit den fuenf Befehlen von FOXplugs wie in der Zentrale;
// FOXhome bringt keine eigene Logik dazu. Regel V13 ist damit geaendert: die Geraete von FOXdev
// bedient FOXhome ueber FOXplugs, alles andere bleibt Anzeige. Gebaut nach den Regeln des Geraete-Popups der Zentrale
// (foxcore-dashboard-card.js ab _foxplugsBefehlsreihe), nicht mit ihrem Code:
//   - FUENF FESTE PLAETZE aus lage.befehle_liste, in der Reihenfolge und mit der Aufschrift von FOXplugs. Ein abgelehnter Befehl
//     bleibt blass an seinem Platz (sonst rueckten die anderen nach, und der zweite Druck traefe einen anderen Knopf; Betreiber
//     11.09.: "lieber getrennt"); ein Tipp nennt den Grund von FOXplugs und schickt nichts. Ob ein Befehl erlaubt ist,
//     entscheidet der Tipp an der Lage von jetzt, nicht ein Merkmal am gezeichneten Knopf.
//   - Programm waehlen und Termin oeffnen ihre Liste im Popup, die anderen schicken ihren Befehl. Gerufen wird nur
//     foxcore.foxplugs_befehl (seit 0.18.73 nach der Uebernahme foxhome.foxplugs_befehl, geraeteBefehl) mit device_key und befehl,
//     dazu programm (die Kennung) oder fertig_um (ein Vorschlag der Lage,
//     unveraendert). Ausgeblendete Programme stehen nicht in der Liste. Gepflegt wird hier nie (Betreiber 16.09.: wo gewaehlt wird,
//     wird nie bearbeitet): seit 0.18.74 pflegt der Knopf "Programme pflegen" in der Kachel Plan der Seite die Programme, auch die
//     ausgeblendeten (Abschnitt PROGRAMMPFLEGE); bis dahin blieb die Pflege in der Zentrale.
//   - NACH DER PROGRAMMWAHL fragt das Popup, was die Zentrale fragt: an einer Waschmaschine mit Trockner "Danach trocknen?"
//     (Betreiber 27.09.: immer, vorbelegt mit der letzten Trocknerwahl, ohne Antwort Nein) und ab 16 Uhr Ortszeit der Anlage
//     "Heute Nacht oder morgen in der Sonne?" (29.09.: nur "Morgen in der Sonne" schickt sonne_morgen, ohne
//     Programm). Beide stehen in einer Tafel, jeder Teil nimmt genau eine Antwort. Ob gefragt wird, sagt die Antwort des
//     Dienstes auf die Wahl (return_response, die Lage nach einem sofortigen Takt), ohne sie die Lage des Sensors. Unbeantwortet
//     geht die Tafel nach 60 s zu und schickt nichts: Automatik, kein Trocknen.
//   - Ist FOXplugs aus (Handbetrieb, Betreiber 01.10.), gibt es keinen Befehl, nur den Grund.
//   - DOPPELTIPP: nach jedem Flaechenwechsel nimmt das Popup 600 ms nichts an, und der erste Tipp an derselben Stelle binnen 3 s
//     geht ins Leere (Sperrzeit und Tippstelle der Zentrale, Urteile vom 28.09. und 30.09.: dort traf der zweite Tipp eines
//     Doppeltipps einen Befehl). Eine Teilantwort in der Tafel sperrt den anderen Teil nicht, nur den Hintergrund.
//   - Lehnt der Dienst ab (er wirft), steht "abgelehnt: ..." im Popup, 90 s lang.
//   - Nach 60 s ohne Beruehrung schliesst es ohne Befehl (wie popup_zeitlimit_s der Zentrale, je Karte einstellbar, 0 = aus).
// Es haengt am document.body, nicht im Schattenbaum der Karte: so liegt es sicher ueber der ganzen Seite, was auch immer ein
// Vorfahr der Karte (Ansicht, Theme, card-mod) an Lage einfaengt. Mit jedem neuen Stand der Karte zeichnet es neu.
// soll_ms (seit 0.8.0): so lange sammelt das Haus-Popup die Tipps auf Soll -/+, bevor es einen Wert schickt.
// halten_ms, ruhe_ms (seit 0.8.2): so lange haelt man Aufschliessen und Oeffnen, und so lange muss die Seite danach ruhig sein
// (wie HALTEN_MS und RUHE_MS der Klingel in der Zentrale).
// rueckfrage_ms (seit 0.18.38): so lange steht die Rueckfrage zum Hard-Reset eines Rechners, dann schliesst sie ohne Befehl; seit 0.18.74
// ebenso die Rueckfrage beim Loeschen eines Programms.
export const POPUP_ZEITEN = { sperre_ms: 600, tippstelle_ms: 3000, frage_ms: 60000, hinweis_ms: 90000, soll_ms: 1000, halten_ms: 1000, ruhe_ms: 200,
  feldhinweis_ms: 3000, rueckfrage_ms: 15000, hand_ms: 10000 };
const POPUPS = ["foxhome-geraet-popup", "foxhome-haus-popup", "foxhome-auto-popup", "foxhome-kalender-popup", "foxhome-pflege-popup"];
// = SONNE_MORGEN_ABEND_STUNDE in ha_foxplugs.py: ab dieser Stunde meint sonne_morgen den naechsten Tag.
const SONNE_MORGEN_ABEND_STUNDE = 16;
// Gruende, aus denen ein Geraet nie Automatik hat: dort setzt die Wahl keinen Auftrag, und die Nacht-Frage entfaellt.
const NIE_AUTOMATIK = ["immer_sofort", "nur_jetzt", "kein_programmgeraet"];
const BEFEHL_SYMBOL = { programm_waehlen: "liste", automatik: "sonne", termin: "uhr", jetzt: "start", abbrechen: "kreuz" };
const BEDIENUNG = ["pointerdown", "touchstart", "wheel", "keydown"];
// An der Wand halten seit 0.17.0 auch Eingaben eine Seite offen: Tippen auf der Tastatur des iPads in der Suche von FOXmusic.
// Seit 0.18.0 dazu Beruehrungen in FOXcook, die dessen Karte aus dem iframe meldet (foxhome-beruehrt).
const WAND_BERUEHRUNG = [...BEDIENUNG, "input", "foxhome-beruehrt"];
// Seit der Uebernahme (0.18.73) gilt FOXhomes Hauptschalter (switch.foxdev_hauptschalter), seit 0.18.78 (Stufe 2d) nur noch er; bis
// 0.18.77 nannte der Text je nach geraeteQuelle auch FOXplugs' Ein/Aus, der seit der Uebernahme nur noch im Trockenlauf wirkt.
const HANDBETRIEB = "FOXdev ist aus – Handbetrieb: FOXdev plant und schaltet nichts. Gerät von Hand ein- und ausschalten und an der "
  + "Maschine starten. Wieder einschalten mit „FOXdev Hauptschalter“.";
const TROCKNEN_WARTET = "Danach trocknen geht erst, wenn die vorige Ladung im Trockner ist (oder bei ihr „nicht trocknen“).";

// FOXplugs aus = Handbetrieb. Dieselbe Lesung wie die Zentrale (_foxplugsHauptLage): nur ein ausdrueckliches foxplugs_aktiv
// false zaehlt, ein fehlender oder unbekannter Sensor nicht.
export function handbetrieb(st) {
  const a = st && st.attributes && typeof st.attributes === "object" ? st.attributes : {};
  return Boolean(st) && !["unavailable", "unknown"].includes(String(st.state)) && a.foxplugs_aktiv === false;
}

// Ab 16 Uhr in der Ortszeit der Anlage (hass.config.time_zone), nie in der des Browsers. Ohne Zone, oder mit einer, die der
// Browser nicht kennt, ist es nie abends: dann wird nicht gefragt.
export function abends(zone, jetzt) {
  if (!zone) return false;
  try {
    return zeitteile(zone, jetzt).hour >= SONNE_MORGEN_ABEND_STUNDE;
  } catch (_) {
    return false;
  }
}

// VOR dem Senden: kann die Wahl die Nacht-Frage bekommen? Nicht an Geraeten ohne Automatik (der Trockner laeuft immer sofort).
export function nachtMoeglich(lage, zone, jetzt) {
  const gruende = lage && lage.befehle_gruende && typeof lage.befehle_gruende === "object" ? lage.befehle_gruende : null;
  return abends(zone, jetzt) && Boolean(gruende) && !NIE_AUTOMATIK.includes(String(gruende.automatik || ""));
}

// NACH dem Senden: hat die Wahl den Automatik-Auftrag gesetzt, und laeuft die Maschine noch nicht? Nur dann nimmt der Dienst
// sonne_morgen an.
export function nachtFragen(lage) {
  const gruende = lage && lage.befehle_gruende && typeof lage.befehle_gruende === "object" ? lage.befehle_gruende : {};
  return Boolean(lage) && lage.betriebsart === "automatik" && gruende.automatik === "auftrag_laeuft";
}

// Nennspanne und Gemessenes eines Programms wie im Programmdialog der Zentrale: "75–87 min · gemessen 85 min · 5 Läufe". Eine
// fehlende Zahl bleibt weg, nie 0 (rohZahl, nicht Number: Number(null) ist 0).
export function programmDauer(p) {
  const von = rohZahl(p && p.dauer_min_von), bis = rohZahl(p && p.dauer_min_bis);
  const nenn = von !== null && bis !== null ? (Math.round(von) === Math.round(bis) ? `${Math.round(bis)} min` : `${Math.round(von)}–${Math.round(bis)} min`) : "";
  const gemessen = rohZahl(p && p.gelernt_min), laeufe = rohZahl(p && p.gelernte_zyklen);
  const gem = gemessen !== null && gemessen > 0 && laeufe !== null && laeufe > 0 ? `gemessen ${Math.round(gemessen)} min · ${laeufe} ${laeufe === 1 ? "Lauf" : "Läufe"}` : "";
  return [nenn, gem].filter(Boolean).join(" · ");
}

// Wie popup_zeitlimit_s der Zentrale: Vorgabe 60 s, 0 und weniger heisst aus.
export function popupZeitlimitMs(config) {
  const roh = config ? config.popup_zeitlimit_s : undefined;
  if (roh === undefined || roh === null || roh === "") return 60000;
  const s = Number(roh);
  if (!Number.isFinite(s)) return 60000;
  return s > 0 ? Math.round(s * 1000) : 0;
}

const POPUP_STIL = `
:host { position: fixed; inset: 0; z-index: 1000; display: block; }
.fh.wurzel { position: fixed; inset: 0; max-width: none; margin: 0; display: flex; align-items: center; justify-content: center;
             padding: 12px; box-sizing: border-box; }
.schleier { position: absolute; inset: 0; background: rgba(2,6,14,.68); -webkit-backdrop-filter: blur(3px); backdrop-filter: blur(3px); }
.fenster { position: relative; container: fh / inline-size; width: min(560px, 100%); max-height: 100%; overflow-y: auto;
           overscroll-behavior: contain; display: flex; flex-direction: column; gap: 12px; padding: 16px; }
.fenster:focus { outline: none; }
.fh.wurzel.wand > .fenster { zoom: var(--wand-zoom); }
/* An der Wand aus zwei iPads (seit 0.14.1) mit fester Breite aus der Bildschirmbreite, abzueglich der 2 x 12 px Rand der Wurzel im
   Mass des Fensters: WebKit misst ein Fenster unter dem Zoom sonst vergroessert (siehe ha-card.fh.haelfte.wand). */
.fh.wurzel.haelfte.wand > .fenster { width: min(560px, calc(var(--wand-breite) - 24px / var(--wand-zoom))); }
.fh.wurzel.haelfte.wand > .fenster.breit { width: min(860px, calc(var(--wand-breite) - 24px / var(--wand-zoom))); }
.fh.wurzel.haelfte.wand > .fenster.breit.sehr { width: min(1120px, calc(var(--wand-breite) - 24px / var(--wand-zoom))); }
.pliste.eins { grid-template-columns: minmax(0, 1fr); }
.pkopf { display: flex; align-items: center; gap: 10px; min-width: 0; }
.pkopf .ktitel b { font-size: 1.15rem; }
.pkopf .zustand { margin: 0 0 0 auto; flex: none; }
.pzu { flex: none; width: 40px; height: 40px; display: grid; place-items: center; border-radius: 12px; color: var(--leise);
       border: 1px solid var(--rand); background: rgba(255,255,255,.03); }
.pzu .ic { width: 20px; height: 20px; }
.fenster .balken { max-width: none; margin-top: 0; }
.pzeilen { display: grid; gap: 6px; font-size: .8rem; color: var(--leise); line-height: 1.35; }
.pzeile.kette { display: flex; align-items: center; justify-content: space-between; gap: 8px; color: var(--text); }
.befehle { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 8px; }
.befehle.eins { grid-template-columns: minmax(0, 1fr); }
@container fh (max-width: 440px) { .befehle { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
.pknopf { display: flex; align-items: center; justify-content: center; gap: 6px; min-height: 44px; padding: 8px 10px; border-radius: 12px;
          box-sizing: border-box; font-size: .84rem; font-weight: 650; line-height: 1.2; text-align: center; color: var(--text);
          border: 1px solid color-mix(in srgb, var(--akzent) 60%, transparent);
          background: linear-gradient(180deg, color-mix(in srgb, var(--akzent) 18%, transparent), color-mix(in srgb, var(--akzent) 6%, transparent)); }
.befehle .pknopf { flex-direction: column; min-height: 66px; padding: 8px 4px; font-size: .76rem; }
.pknopf.zweit { border-color: var(--rand); background: rgba(255,255,255,.04); }
.pknopf.klein { flex: none; min-height: 36px; padding: 6px 10px; font-size: .74rem; }
.pknopf.still { color: var(--leise); border-color: var(--rand); background: rgba(255,255,255,.025); }
.pknopf.still .ic { opacity: .6; }
.pknopf.laeuft { border-color: var(--gruen); box-shadow: 0 0 12px rgba(57,217,138,.35); }
.pknopf.laeuft .ic { color: var(--gruen); }
.pknopf.sendet { animation: puls 1.2s ease-in-out infinite; }
.pknopf[aria-pressed="true"], .prog[aria-pressed="true"] { border-color: var(--akzent); box-shadow: 0 0 14px var(--glanz); }
.pknopf[aria-disabled="true"], .prog[aria-disabled="true"] { opacity: .5; cursor: default; }
[data-beantwortet] { cursor: default; }
[data-beantwortet]:not([aria-pressed="true"]) { opacity: .45; }
.pliste { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 8px; }
.pliste.zeiten { grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); }
.prog { display: grid; gap: 2px; align-content: center; min-height: 48px; padding: 9px 12px; border-radius: 12px; text-align: left;
        box-sizing: border-box; min-width: 0; border: 1px solid var(--rand); background: rgba(255,255,255,.035); }
.prog b { font-size: .88rem; font-weight: 650; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.prog small { color: var(--leise); font-size: .72rem; min-height: 1.1em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.prog.an { border-color: color-mix(in srgb, var(--akzent) 75%, transparent); background: color-mix(in srgb, var(--akzent) 14%, transparent); }
.preihe { display: flex; flex-wrap: wrap; gap: 8px; justify-content: flex-end; }
.preihe .pknopf { flex: 1 1 140px; }
.pfrage { display: grid; gap: 8px; }
.pfrage + .pfrage { border-top: 1px solid var(--rand); padding-top: 12px; }
.pfrage > b { font-size: 1rem; }
.pfrage > small { color: var(--leise); font-size: .78rem; }
.phinweis { color: var(--gelb); font-size: .8rem; line-height: 1.35; padding: 8px 10px; border-radius: 10px;
            background: rgba(255,209,102,.08); border: 1px solid rgba(255,209,102,.3); }
.phinweis.leise { color: var(--leise); background: none; border-color: var(--rand); }
/* Die Programmpflege (seit 0.18.74, Abschnitt PROGRAMMPFLEGE): das Fenster steht oben (kommt ein Hinweis oder waechst eine Liste, rueckt
   kein Knopf; die Tastatur des iPads verdeckt die Felder nicht). Jede Flaeche hat oben dasselbe Raster mit festen Plaetzen, breit
   a b c d / e, schmal a b / c d / e, jede Zeile mindestens 44 px hoch; was eine Flaeche an einem Platz nicht nutzt, fuellt ein stiller
   Kasten (i). So beginnt die Liste unter dem Raster eines Programms, und die Rueckfrage legt ihr Loeschen unter das Raster. */
.fh.wurzel.pflege { align-items: flex-start; }
.pgrid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); grid-template-rows: repeat(2, minmax(44px, auto)); gap: 8px;
  grid-template-areas: "a b c d" "e e e e"; }
.pgrid.liste { grid-template-areas: "a b i i" "e e e e"; }
.pgrid.formular, .pgrid.frage { grid-template-areas: "a i i i" "e e e e"; }
@container fh (max-width: 440px) {
  .pgrid { grid-template-columns: repeat(2, minmax(0, 1fr)); grid-template-rows: repeat(3, minmax(44px, auto)); grid-template-areas: "a b" "c d" "e e"; }
  .pgrid.liste { grid-template-areas: "a b" "i i" "e e"; }
  .pgrid.formular { grid-template-rows: repeat(2, minmax(44px, auto)); grid-template-areas: "a i" "e e"; }
  .pgrid.frage { grid-template-areas: "a i" "e e" "e e"; }
}
.pgrid > [data-platz="a"] { grid-area: a; }
.pgrid > [data-platz="b"] { grid-area: b; }
.pgrid > [data-platz="c"] { grid-area: c; }
.pgrid > [data-platz="d"] { grid-area: d; }
.pgrid > [data-platz="e"] { grid-area: e; }
.pgrid > [data-platz="i"] { grid-area: i; }
.pgrid > * { min-width: 0; }
.pstill { display: flex; align-items: center; justify-content: center; min-height: 44px; padding: 8px 10px; border-radius: 12px; box-sizing: border-box;
  text-align: center; font-size: .78rem; line-height: 1.3; color: var(--leise); border: 1px dashed var(--rand); overflow-wrap: anywhere; }
.pstill.leer { border-color: transparent; }
.pstill.pmeldung { display: grid; grid-template-columns: minmax(0, 1fr); justify-items: start; align-items: center; text-align: left; }
.pstill.pmeldung > span { grid-area: 1 / 1; }
.pstill.pmeldung > .ph { font-size: .8rem; }
.pstill.pmeldung > .weg { visibility: hidden; }
.pstill.pmeldung.phinweis { border-style: solid; }
.pstill.ptitel { color: var(--text); font-weight: 650; border-style: solid; background: rgba(255,255,255,.025); }
.pknopf.gefahr { border-color: color-mix(in srgb, var(--rot) 65%, transparent);
  background: linear-gradient(180deg, color-mix(in srgb, var(--rot) 22%, transparent), color-mix(in srgb, var(--rot) 8%, transparent)); }
.pknopf.gefahr .ic { color: var(--rot); }
button.pzeile2 { width: 100%; text-align: left; color: var(--text); }
.pzeile2.pwahl > .ic:last-child { width: 18px; height: 18px; }
.pzeile2.pwahl.aus b { color: var(--leise); font-style: italic; }
.pmarke { flex: none; padding: 2px 8px; border-radius: 999px; font-size: .68rem; color: var(--leise); border: 1px solid var(--rand); white-space: nowrap; }
.pfelder { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.pfeld { display: grid; gap: 4px; min-width: 0; font-size: .74rem; color: var(--leise); }
.pfeld input { width: 100%; min-width: 0; min-height: 44px; box-sizing: border-box; padding: 8px 10px; border-radius: 10px; outline: none;
  border: 1px solid color-mix(in srgb, var(--akzent) 45%, var(--rand)); background: rgba(2, 8, 18, .6); color: var(--text); font: inherit;
  font-size: max(16px, 1rem); font-weight: 650; }
.pfeld input:focus { border-color: var(--akzent); box-shadow: 0 0 10px var(--glanz); }
.pja { display: grid; margin-top: 12px; }
.phinweis.gut { color: var(--gruen); background: rgba(57, 217, 138, .08); border-color: rgba(57, 217, 138, .32); }
/* Haus-Popup (seit 0.8.0): je Licht, Fenster, Schloss und Thermostat eine Zeile, die Heizung mit Soll -/+ und Modi. */
.pliste.zeilen { grid-template-columns: minmax(0, 1fr); gap: 6px; }
.pzeile2 { display: flex; align-items: center; gap: 10px; min-width: 0; min-height: 44px; padding: 6px 10px; border-radius: 12px;
           box-sizing: border-box; border: 1px solid var(--rand); background: rgba(255,255,255,.03); }
.pzeile2 > div { flex: 1 1 auto; min-width: 0; }
.pzeile2 b { display: block; font-size: .9rem; font-weight: 650; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pzeile2 small { display: block; color: var(--leise); font-size: .72rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pzeile2 .ic { width: 22px; height: 22px; color: var(--leise); }
.pzeile2 .pwort { flex: none; color: var(--leise); font-size: .8rem; text-align: right; }
.pzeile2 .pwort b { display: inline; font-size: .9rem; color: var(--text); }
.pzeile2.an .pwort { color: var(--text); }
.pzeile2.rot .pwort { color: var(--rot); }
/* Das Fenster Vorklimatisierung (seit 0.18.41): je Zeit ein Kasten mit Schalter, Name und Wiederholung, rechts die Uhrzeit, darunter die
   Wochentage; ein Tipp auf die Uhrzeit zeigt Stunden und Minuten zum Antippen. */
.vkzeiten { display: grid; gap: 8px; }
.vkzeit { display: grid; gap: 8px; padding: 10px; border-radius: 14px; border: 1px solid var(--rand); background: rgba(255,255,255,.03); }
.vkzeit.an { border-color: color-mix(in srgb, #fb923c 55%, var(--rand)); background: color-mix(in srgb, #fb923c 7%, transparent); }
.vkkopf { display: flex; align-items: center; gap: 10px; min-width: 0; }
.vkkopf > div { flex: 1 1 auto; min-width: 0; }
.vkkopf b { display: block; font-size: .95rem; font-weight: 700; }
.vkkopf small { display: block; color: var(--leise); font-size: .74rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.vkzeit.an .vkkopf small { color: #fdba74; }
.vkschalter { flex: none; position: relative; width: 50px; height: 30px; padding: 0; border-radius: 15px; border: 1px solid var(--rand); background: rgba(255,255,255,.08); }
.vkschalter i { position: absolute; top: 3px; left: 3px; width: 22px; height: 22px; border-radius: 50%; background: var(--leise); transition: left .15s; }
.vkschalter[aria-checked="true"] { border-color: #fb923c; background: color-mix(in srgb, #fb923c 45%, transparent); }
/* Der Ladeplan (seit 0.18.48): drei Knoepfe nebeneinander, der gewaehlte gelb; im Fenster "Wann laden?" untereinander und groesser. */
.lpblock { display: grid; gap: 8px; margin-bottom: 12px; }
.lpkopf { color: var(--leise); font-size: .78rem; }
.lpreihe { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.lpwahl { display: grid; justify-items: center; align-content: start; gap: 3px; padding: 10px 6px; border-radius: 14px; border: 1px solid var(--rand);
          background: rgba(255,255,255,.04); color: var(--text); font: inherit; text-align: center; cursor: pointer; }
.lpwahl .ic { width: 22px; height: 22px; color: var(--leise); }
.lpwahl b { font-size: .92rem; font-weight: 700; }
.lpwahl small { color: var(--leise); font-size: .72rem; line-height: 1.25; }
.lpwahl[aria-pressed="true"] { border-color: var(--gelb, #ffd166); background: color-mix(in srgb, var(--gelb, #ffd166) 14%, transparent); }
.lpwahl[aria-pressed="true"] .ic, .lpwahl[aria-pressed="true"] small { color: var(--gelb, #ffd166); }
.lpwahl.sendet { opacity: .7; }
.lpwahl:disabled { opacity: .45; cursor: default; }
.lpblock.gross .lpreihe { grid-template-columns: 1fr; gap: 10px; }
.lpblock.gross .lpwahl { grid-template-columns: auto 1fr; justify-items: start; align-items: center; column-gap: 16px; row-gap: 2px; padding: 16px 18px; text-align: left; }
.lpblock.gross .lpwahl .ic { grid-row: span 2; width: 30px; height: 30px; }
.lpblock.gross .lpwahl b { font-size: 1.2rem; }
.lpblock.gross .lpwahl small { font-size: .88rem; }
.vkschalter[aria-checked="true"] i { left: 23px; background: #fff; }
.vkschalter.sendet { animation: puls 1.2s ease-in-out infinite; }
.vkuhr { flex: none; min-width: 96px; min-height: 44px; padding: 6px 12px; border-radius: 12px; font: inherit; font-size: 1.35rem; font-weight: 800;
  font-variant-numeric: tabular-nums; color: var(--text); border: 1px solid var(--rand); background: rgba(255,255,255,.04); }
.vkuhr.offen { border-color: var(--akzent); box-shadow: 0 0 14px var(--glanz); }
.vkzeit.wunsch .vkuhr { color: var(--gelb); }
.vktage { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 4px; }
.vktag, .vkraster button { min-height: 36px; padding: 0; border-radius: 10px; font: inherit; font-size: .78rem; font-weight: 700; color: var(--leise);
  border: 1px solid var(--rand); background: rgba(255,255,255,.03); }
.vktag[aria-pressed="true"], .vkraster button[aria-pressed="true"] { color: var(--text); border-color: #fb923c; background: color-mix(in srgb, #fb923c 22%, transparent); }
.vkwahl { display: grid; gap: 6px; padding-top: 6px; border-top: 1px dashed var(--rand); }
.vkwahl small { color: var(--leise); font-size: .7rem; }
.vkraster { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 4px; }
.psoll span small { display: block; margin-top: 1px; color: var(--leise); font-size: .72rem; }
.pzeile2.aus { opacity: .55; }
/* Ein Rechner im Raum (seit 0.18.38): Zustand und Knoepfe, darunter Auto-Aus, in einem Rahmen; Hard-Reset leise rot, die Rueckfrage
   rot umrandet an derselben Stelle. */
.prechner { display: grid; padding: 2px 4px; border-radius: 14px; border: 1px solid var(--rand); background: rgba(255,255,255,.03); }
.prechner.an { border-color: color-mix(in srgb, var(--an) 50%, transparent); }
.prechner > .pzeile2 { flex-wrap: wrap; gap: 6px 10px; border: 0; background: none; padding: 6px; }
.prechner > .pzeile2 .pknoepfe { margin-left: auto; }
.prechner > .plicht.pauto { border: 0; border-top: 1px solid var(--rand); border-radius: 0; background: none; padding: 6px; }
.plicht.pauto.an .pschalter { background: color-mix(in srgb, var(--an) 65%, transparent); border-color: var(--an); }
.plicht.pauto.an .pschalter::after { left: 19px; background: #fff; }
.prechner .pruht { display: block; color: var(--leise); font-size: .72rem; padding: 0 6px 8px 38px; }
.prechner.frage { padding: 12px; border-color: color-mix(in srgb, var(--rot) 60%, transparent); background: rgba(255, 91, 77, .05); }
.pknopf.warn { color: #ffb3ab; border-color: color-mix(in srgb, var(--rot) 50%, transparent); background: rgba(255, 91, 77, .07); }
.pknopf.gefahr { border-color: var(--rot); background: linear-gradient(180deg, rgba(255, 91, 77, .32), rgba(255, 91, 77, .14)); }
.fenster.breit { width: min(860px, 100%); }
/* Licht (seit 0.9.0): vier Raumkarten nebeneinander, wo Platz ist. */
.fenster.breit.sehr { width: min(1120px, 100%); }
/* Raum, Soll und Modi fliessen nebeneinander, wo Platz ist (Tablet quer: eine Zeile je Thermostat), sonst untereinander. */
.pheizung { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 18px; padding: 10px; border-radius: 14px; border: 1px solid var(--rand);
            background: rgba(255,255,255,.025); }
.pheizung > .pzeile2 { flex: 1 1 250px; padding: 0; min-height: 0; border: 0; background: none; }
.pheizung.heizt, .pheizung.laeuft { border-color: color-mix(in srgb, var(--an) 55%, transparent); }
.pheizung.sendet { animation: puls 1.2s ease-in-out infinite; }
.pregler { flex: 0 1 auto; min-width: 0; display: flex; flex-wrap: wrap; gap: 8px 18px; }
.psoll { display: flex; align-items: center; gap: 8px; }
.psoll span { color: var(--leise); font-size: .76rem; min-width: 40px; }
.psoll b { font-size: 1rem; min-width: 70px; text-align: center; font-variant-numeric: tabular-nums; }
.psoll.wunsch b { color: var(--hell); }
.pknopf.rund { flex: none; width: 44px; height: 44px; min-height: 44px; padding: 0; border-radius: 50%; font-size: 1.25rem; }
.pmodi { flex: 1 1 200px; display: flex; flex-wrap: wrap; gap: 6px; }
.pmodi .pknopf { flex: 1 1 auto; min-width: 76px; }
.pmodi.schnell { flex-wrap: nowrap; }
.pmodi.schnell .pknopf { flex: 1 1 0; min-width: 0; padding-left: 0; padding-right: 0; }
/* Schloesser (seit 0.8.2): Knoepfe einer Zeile nebeneinander; Aufschliessen und Oeffnen fuellen beim Halten einen Balken. */
.pknoepfe { flex: none; display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 6px; }
/* Wo Name, Zustand und Knoepfe nicht in eine Zeile passen (am Handy), gehen die Knoepfe rechtsbuendig in eine zweite. */
.pzeile2[data-schloss] { flex-wrap: wrap; gap: 6px 10px; }
.pzeile2[data-schloss] .pknoepfe { margin-left: auto; }
.pzeile2.sendet { animation: puls 1.2s ease-in-out infinite; }
.pknopf.halten { position: relative; overflow: hidden; isolation: isolate; touch-action: none; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; }
.pknopf.halten::after { content: ""; position: absolute; inset: 0 100% 0 0; z-index: -1; background: color-mix(in srgb, var(--akzent) 55%, transparent); }
.pknopf.halten.haelt::after { animation: fuellen var(--halten, 1000ms) linear forwards; }
.pknopf.halten.voll { border-color: var(--hell); }
/* Seit 0.18.67 der Auto-Waechter im Fenster Standort: an orange; der Knopf rechts in der Zeile. */
.pzeile2[data-standort="waechter"] .pknopf { flex: none; }
.pzeile2.wacht { border-color: color-mix(in srgb, var(--orange) 55%, transparent); background: color-mix(in srgb, var(--orange) 8%, transparent); }
.pzeile2.wacht .ic { color: var(--orange); }
.pzeile2.wacht small { color: var(--orange); }
.pzeile2.wacht .pknopf .ic { color: inherit; }
/* Rolllaeden (seit 0.10.0): Name und Stellung oben, darunter Auf, Stopp und Zu gleich breit; Zu fuellt beim Halten einen Balken.
   Der Saugroboter: Zustand und Akku, Start, Pause und Zur Station nebeneinander, darunter Saugkraft und Raeume. */
.prollladen { flex-wrap: wrap; gap: 6px 10px; }
.prollladen > div { flex-basis: 0; }
.praeume.roll { grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); }
.prollladen .pknoepfe { flex: 1 1 100%; flex-wrap: nowrap; }
.prollladen .pknoepfe .pknopf { flex: 1 1 0; min-width: 0; }
.prollladen.faehrt { border-color: color-mix(in srgb, var(--akzent) 55%, transparent); }
.prollladen.faehrt .pwort { color: var(--hell); }
.praum > .preihe .pknopf { flex: 1 1 0; }
.befehle.drei { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.probo { display: grid; gap: 12px; }
/* Kameras, 3D-Drucker und Schloss-Ereignisse (seit 0.11.0): Bilder in Kacheln (seit 0.11.2 die Kameras live), darunter die Melder;
   der Drucker mit Bild, Fortschritt und Werten; heute an den Tueren als kurze Liste mit Uhrzeit. */
.plive { display: block; width: 100%; aspect-ratio: 16 / 9; overflow: hidden; border-radius: 10px; background: #0A0D12; }
.plive > * { display: block; width: 100%; height: 100%; }
/* Die Karte im Fenster Standort (seit 0.18.8): feste Hoehe, HAs Karte fuellt sie (layout grid). */
.pkarte { display: block; width: 100%; height: 300px; overflow: hidden; border-radius: 12px; background: #0A0D12; margin-bottom: 10px; }
.pkarte > * { display: block; width: 100%; height: 100%; }
.pkarte .pkeinbild { aspect-ratio: auto; display: grid; place-content: center; justify-items: center; gap: 12px; color: var(--leise); text-align: center; }
.pkameras { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 10px; }
.pkamera { display: grid; gap: 6px; min-width: 0; padding: 8px; border-radius: 14px; border: 1px solid var(--rand); background: rgba(255,255,255,.025); }
.pkamera img, .pkeinbild, .pdbild img { display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: cover; border-radius: 10px; background: rgba(255,255,255,.05); }
.pkeinbild { display: grid; place-items: center; width: 100%; aspect-ratio: 16 / 9; border-radius: 10px; color: var(--leise); font-size: .8rem; background: rgba(255,255,255,.05); }
.pkamera header { display: flex; align-items: baseline; gap: 8px; min-width: 0; }
.pkamera header b { font-size: .9rem; } .pkamera header small { color: var(--leise); font-size: .72rem; }
.pmelder { display: flex; flex-wrap: wrap; gap: 6px; }
.pmelder span { padding: 3px 9px; border-radius: 999px; font-size: .72rem; color: var(--leise); border: 1px solid var(--rand); }
.pmelder span.an { color: var(--text); border-color: color-mix(in srgb, var(--gelb) 60%, transparent); background: color-mix(in srgb, var(--gelb) 12%, transparent); }
.pdrucker { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; align-items: start; }
.pdteil { display: grid; gap: 10px; min-width: 0; }
.pfort { height: 8px; border-radius: 4px; background: rgba(255,255,255,.08); overflow: hidden; }
.pfort i { display: block; height: 100%; border-radius: 4px; background: linear-gradient(90deg, #f472b6, #fbcfe8); }
.pwerte { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 4px 14px; font-size: .84rem; }
.pwerte span { color: var(--leise); } .pwerte b { font-weight: 650; font-variant-numeric: tabular-nums; }
.pheute { margin-top: 4px; }
.pereignisse { display: grid; gap: 4px; }
.pereignis { display: flex; align-items: center; gap: 8px; min-width: 0; font-size: .82rem; }
.pereignis > span { flex: none; width: 42px; color: var(--leise); font-variant-numeric: tabular-nums; }
.pereignis .ic { flex: none; width: 18px; height: 18px; color: var(--leise); }
.pereignis b { min-width: 0; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pereignis.rot b { color: var(--rot); }
/* Licht wie in der Zentrale (seit 0.9.0): je Raum eine Karte, je Licht ein Schalter mit Schieber; "Alle" je Raum, "Alles aus" oben. */
.praeume { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 10px; align-items: start; }
.praum { display: grid; gap: 6px; min-width: 0; padding: 10px; border-radius: 14px; border: 1px solid var(--rand); background: rgba(255,255,255,.025); }
.praum.an { border-color: color-mix(in srgb, var(--gelb) 45%, transparent); }
.praum > header { display: flex; align-items: center; gap: 8px; min-width: 0; min-height: 36px; }
.praum > header .ic { width: 18px; height: 18px; color: var(--leise); }
.praum > header > b { flex: 1 1 auto; min-width: 0; font-size: .9rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pzaehler { flex: none; color: var(--leise); font-size: .72rem; }
.pzaehler b { color: var(--text); }
.pzeilen2 { display: grid; gap: 6px; }
/* Seit 0.18.70 darf eine Zeile schmaler sein als ihr Name (min-width: 0): vorher schob ein langer Name (min-content) die Schalter und
   den Knopf Alle in den Raum daneben (04.12., Lichtnamen mit Geraetenamen seit HA 2026.12). Jetzt kuerzt die Zeile den Namen mit "...".
   Chrome und WebKit brauchen nur das; eine Spaltengrenze am Raum aenderte in beiden nichts (gemessen am Pruefstand). */
.plicht { display: flex; align-items: center; gap: 10px; width: 100%; min-width: 0; min-height: 44px; padding: 6px 10px;
  border-radius: 12px; box-sizing: border-box; text-align: left; border: 1px solid var(--rand); background: rgba(255,255,255,.03); }
.plicht > span { flex: 1 1 auto; min-width: 0; }
.plicht b { display: block; font-size: .88rem; font-weight: 650; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.plicht small { display: block; color: var(--leise); font-size: .72rem; }
.plicht .ic { width: 22px; height: 22px; color: var(--leise); }
.plicht.an { border-color: color-mix(in srgb, var(--gelb) 55%, transparent); background: color-mix(in srgb, var(--gelb) 8%, transparent); }
.plicht.sendet { animation: puls 1.2s ease-in-out infinite; }
.pschalter { flex: none; position: relative; width: 40px; height: 24px; border-radius: 12px; box-sizing: border-box; background: rgba(255,255,255,.1);
  border: 1px solid var(--rand); }
.pschalter::after { content: ""; position: absolute; top: 3px; left: 3px; width: 16px; height: 16px; border-radius: 50%; background: var(--leise); }
.plicht.an .pschalter { background: color-mix(in srgb, var(--gelb) 65%, transparent); border-color: var(--gelb); }
.plicht.an .pschalter::after { left: 19px; background: #fff; }
/* Seit 0.18.35 der Kalender von FOXsun. */
.kmonat { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 2px 0 10px; }
.kmonat b { font-size: 1rem; font-weight: 700; }
.kmonat button { width: 40px; height: 40px; display: grid; place-items: center; border-radius: 10px; border: 1px solid var(--rand);
  background: rgba(255,255,255,.04); color: var(--text); }
.kmonat button:disabled { opacity: .3; }
.kmonat .ic { width: 18px; height: 18px; }
.kraster { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 4px; }
.kraster .kwt { text-align: center; font-size: .68rem; color: var(--leise); padding: 2px 0 4px; }
.kraster button { height: 40px; border-radius: 10px; border: 1px solid transparent; background: rgba(255,255,255,.04); color: var(--text);
  font-size: .9rem; font-weight: 600; }
.kraster button.andere { opacity: .45; }
.kraster button.heute { border-color: color-mix(in srgb, var(--akzent) 70%, transparent); }
.kraster button.gewaehlt { background: color-mix(in srgb, var(--akzent) 32%, transparent); color: #fff; }
.kraster button:disabled { opacity: .16; }
.kgrob { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }
.kgrob button { height: 48px; border-radius: 10px; border: 1px solid transparent; background: rgba(255,255,255,.04); color: var(--text);
  font-size: .9rem; font-weight: 600; }
.kgrob button.gewaehlt { background: color-mix(in srgb, var(--akzent) 32%, transparent); color: #fff; }
.kgrob button:disabled { opacity: .16; }
`;

// Die Grundlage aller Popups: haengt am document.body, Sperrzeit und Tippstelle gegen den Doppeltipp, Zeitlimit, Escape,
// Hintergrund und X, Hinweis mit Frist und der Weg hinaus (_rufen). Was ein Popup zeigt und tut, sagt seine Art: _teile und
// _aktion.
class FoxhomePopup extends HTMLElement {
  get _anfang() {
    return "liste";
  }

  // Oeffnet ein Popup dieser Art. Es gibt hoechstens eines auf der Seite; ein neues ersetzt das alte, welcher Art auch immer.
  static oeffnen(karte, ausloeser, felder = {}) {
    for (const alt of document.querySelectorAll(POPUPS.join(", "))) alt.schliessen();
    const p = document.createElement(this.NAME);
    Object.assign(p, felder, { _karte: karte, _ausloeser: ausloeser || null });
    document.body.appendChild(p);
    return p;
  }

  connectedCallback() {
    if (this.shadowRoot) return;
    this.attachShadow({ mode: "open" });
    this._stufe = this._anfang;
    this._sperren = {};
    this._uhren = {};
    this.shadowRoot.addEventListener("click", (e) => this._klick(e));
    // Jede Beruehrung irgendwo zaehlt als Bedienung und stellt die Uhr neu, wie bei der Popup-Uhr der Zentrale.
    this._bedienung = () => this._uhr("zeitlimit", this._zeitlimitMs(), () => this.schliessen());
    for (const art of BEDIENUNG) window.addEventListener(art, this._bedienung, { capture: true, passive: true });
    this._taste = (e) => { if (e.key === "Escape") this.schliessen(); };
    window.addEventListener("keydown", this._taste);
    // Der Tipp, der es oeffnete, kann der erste eines Doppeltipps sein: der zweite traefe sonst, was jetzt dort liegt.
    this._sperre("alles");
    this._tippstelleMerken(this._ausloeser);
    this._bedienung();
    this._zeichnen();
    // Der Fokus geht ins Fenster (Tastatur und Vorleser sind dort), ohne einen Knopf zu markieren.
    const fenster = this.shadowRoot.querySelector(".fenster");
    if (fenster) fenster.focus({ preventScroll: true });
  }

  disconnectedCallback() {
    for (const art of BEDIENUNG) window.removeEventListener(art, this._bedienung, { capture: true });
    window.removeEventListener("keydown", this._taste);
    for (const u of Object.values(this._uhren || {})) clearTimeout(u);
    this._uhren = {};
    this._frage = null;
  }

  // Schliesst ohne einen Befehl; der Fokus geht zurueck auf das Feld, das es geoeffnet hat.
  schliessen() {
    const zurueck = this._ausloeser;
    this.remove();
    if (zurueck && zurueck.isConnected && typeof zurueck.focus === "function") zurueck.focus({ preventScroll: true });
  }

  aktualisieren() {
    this._zeichnen();
  }

  // Wie lange ohne Beruehrung, bis es zugeht (popup_zeitlimit_s der Karte); seit 0.18.48 kann eine Unterart eine eigene Frist haben.
  _zeitlimitMs() {
    return popupZeitlimitMs(this._karte && this._karte._config);
  }

  _uhr(name, dauer, wenn) {
    clearTimeout(this._uhren[name]);
    delete this._uhren[name];
    if (dauer > 0) this._uhren[name] = setTimeout(() => { delete this._uhren[name]; wenn(); }, dauer);
  }

  get _hass() {
    return this._karte ? this._karte._hass : null;
  }

  _sperre(teil) {
    this._sperren[teil] = Date.now() + POPUP_ZEITEN.sperre_ms;
    // Nach der Sperrzeit einmal neu zeichnen: blasse Knoepfe werden wieder hell.
    this._uhr(`sperre_${teil}`, POPUP_ZEITEN.sperre_ms + 20, () => this._zeichnen());
  }

  _gesperrt(teil) {
    return Date.now() < (this._sperren[teil] || 0);
  }

  // Die Tippstelle: wo der Tipp lag, der zuletzt die Flaeche gewechselt hat. Der erste Tipp an derselben Stelle binnen 3 s geht
  // ins Leere; wer nachtippt, weil er den ersten fuer verloren haelt, traefe sonst, was jetzt dort liegt.
  _tippstelleMerken(el) {
    const r = el && typeof el.getBoundingClientRect === "function" ? el.getBoundingClientRect() : null;
    this._tippstelle = r && r.width > 0 && r.height > 0 ? { l: r.left, t: r.top, r: r.right, b: r.bottom, bis: Date.now() + POPUP_ZEITEN.tippstelle_ms } : null;
  }

  _tippstelleSchluckt(e) {
    const s = this._tippstelle;
    if (!s || Date.now() > s.bis) {
      this._tippstelle = null;
      return false;
    }
    // Tastatur und el.click() haben keine Stelle (detail 0); sie zaehlen immer.
    if (!(e.detail > 0) || e.clientX < s.l || e.clientX > s.r || e.clientY < s.t || e.clientY > s.b) return false;
    this._tippstelle = null;
    return true;
  }

  _klick(e) {
    if (this._tippstelleSchluckt(e)) return;
    const ziel = e.target && e.target.closest ? e.target.closest("[data-aktion]") : null;
    if (!ziel) return;
    const aktion = ziel.dataset.aktion, wert = ziel.dataset.wert || "";
    if (aktion === "schliessen") {
      // Das X schliesst immer; der Hintergrund nicht in einer Sperrzeit, dort landet der zweite Tipp eines Doppeltipps.
      if (ziel.classList.contains("schleier") && (this._gesperrt("alles") || this._gesperrt("hintergrund"))) return;
      this.schliessen();
      return;
    }
    if (this._gesperrt("alles")) return;
    this._aktion(aktion, wert, ziel);
  }

  _wechsel(stufe, ausloeser) {
    this._tippstelleMerken(ausloeser);
    this._stufe = stufe;
    this._sperre("alles");
    this._zeichnen();
  }

  // Der einzige Weg hinaus: ein Dienst von HA, gerufen von einer Unterart mit genau ihren Diensten. Ohne Verbindung geht nichts
  // hinaus: das Frontend legte den Befehl sonst in eine Warteschlange und schickte ihn spaeter, wenn niemand mehr davorsteht (so
  // die Klingel der Zentrale). Der Dienst wirft bei jeder Ablehnung; der Grund steht dann im Popup. mitAntwort fragt die Antwort
  // ab (return_response); merken markiert den Knopf, solange der Aufruf laeuft.
  async _rufen(domain, dienst, daten, { mitAntwort = false, hinweisLassen = false, merken = "" } = {}) {
    const hass = this._hass;
    if (!hass || typeof hass.callService !== "function") return { ok: false, antwort: null };
    if (hass.connected === false) {
      this._hinweisSetzen("keine Verbindung zu Home Assistant – nicht gesendet");
      return { ok: false, antwort: null };
    }
    if (!hinweisLassen) this._hinweisSetzen("");
    this._sendet = merken;
    this._zeichnen();
    try {
      const ergebnis = mitAntwort ? await hass.callService(domain, dienst, daten, undefined, true, true)
        : await hass.callService(domain, dienst, daten);
      const antwort = ergebnis && typeof ergebnis === "object" && ergebnis.response && typeof ergebnis.response === "object" ? ergebnis.response : null;
      return { ok: true, antwort };
    } catch (f) {
      const t = String((f && (f.message || f.error || f)) || "abgelehnt");
      this._hinweisSetzen(`abgelehnt: ${t.replace(/^.*abgelehnt:\s*/, "")}`);
      return { ok: false, antwort: null };
    } finally {
      if (this._sendet === merken) this._sendet = null;
      this._zeichnen();
    }
  }

  _hinweisSetzen(t) {
    this._hinweis = t ? { text: t, zeit: Date.now() } : null;
    this._uhr("hinweis", t ? POPUP_ZEITEN.hinweis_ms + 20 : 0, () => this._zeichnen());
    this._zeichnen();
  }

  _hinweisText() {
    const h = this._hinweis;
    if (h && Date.now() - h.zeit > POPUP_ZEITEN.hinweis_ms) this._hinweis = null;
    return this._hinweis ? this._hinweis.text : "";
  }

  // Das Popup: oben Symbol, Name, was gerade gilt, und das X; darunter der Inhalt der Art (_teile) und ein Hinweis.
  _zeichnen() {
    if (!this.shadowRoot || !this.isConnected || !this._karte) return;
    const t = this._teile();
    const hinweis = this._hinweisText();
    const wand = wandMerkmale(this._karte);
    const html = `<style>${STIL}${POPUP_STIL}</style><div class="fh ${t.teil} wurzel${wand.klasse}"${wand.stil} lang="de"><div class="schleier" data-aktion="schliessen"></div>
      <div class="fenster rahmen${t.breit ? ` breit${t.breit === "sehr" ? " sehr" : ""}` : ""}" role="dialog" aria-modal="true" tabindex="-1" aria-label="${schutz(t.label)}" data-stufe="${schutz(this._stufe)}">
        <div class="pkopf"><span class="kic">${ic(t.symbol)}</span>
          <div class="ktitel"><b>${schutz(t.name)}</b>${t.unter ? `<small>${schutz(t.unter)}</small>` : ""}</div>
          ${t.chip ? `<span class="zustand ${schutz(t.chip.klasse)}">${schutz(t.chip.wort)}</span>` : ""}
          <button type="button" class="pzu" data-aktion="schliessen" aria-label="Schließen" title="Schließen">${ic("kreuz")}</button></div>
        ${t.inhalt}${hinweis ? `<div class="phinweis" role="status">${schutz(hinweis)}</div>` : ""}</div></div>`;
    if (html === this._letztes) return;
    const vorlage = document.createElement("template");
    vorlage.innerHTML = html;
    abgleichen(this.shadowRoot, vorlage.content);
    this._letztes = html;
  }
}

// Das Geraete-Popup von FOXdev (0.7.0), Regeln im Abschnitt GERAETE-POPUP oben.
class FoxhomeGeraetPopup extends FoxhomePopup {
  static get NAME() {
    return "foxhome-geraet-popup";
  }

  get _anfang() {
    return "geraet";
  }

  // Das Geraet, wie FOXplugs es meldet, ueber den Katalog von FOXhome (dieselbe Zuordnung wie die Karte), dazu sein Sensor.
  _stand() {
    const hass = this._hass;
    const statusId = statusIdVon(hass, this._karte && this._karte._config);
    const status = hass && hass.states[statusId];
    const katalog = katalogVon(hass, statusId, status);
    const g = Array.isArray(katalog) ? katalog.find((x) => x.art === "geraete") : null;
    const st = g ? hass.states[g.entity_id] : null;
    const geraet = Array.isArray(katalog) ? rohGeraete(hass, katalog)[this._kennung] || null : null;
    const lage = geraet && geraet.lage && typeof geraet.lage === "object" ? geraet.lage : {};
    return { st, geraet, lage, hand: handbetrieb(st), quelle: "FOXdev", statusId };
  }

  // Ist der Befehl JETZT erlaubt? Das sagt die Lage von FOXplugs (befehle_liste), nicht der gezeichnete Knopf.
  _eintrag(befehl) {
    const { lage, hand, quelle } = this._stand();
    const e = (Array.isArray(lage.befehle_liste) ? lage.befehle_liste : []).find((x) => x && x.befehl === befehl) || null;
    const grund = hand ? HANDBETRIEB : text(e && e.grund_text) || `${quelle} bietet diesen Befehl gerade nicht an.`;
    return { erlaubt: !hand && Boolean(e) && e.erlaubt === true, grund };
  }

  _aktion(aktion, wert, ziel) {
    if (aktion === "befehl") this._befehl(wert, ziel);
    else if (aktion === "zurueck") this._wechsel("geraet", ziel);
    else if (aktion === "programm") this._programm(wert, ziel);
    else if (aktion === "termin") this._termin(wert, ziel);
    else if (aktion === "nicht_trocknen") this._nichtTrocknen(ziel);
    else if (aktion === "hand") this._hinweisSetzen(this._eintrag("").grund);
    else if (["nacht", "morgen", "trocknen_ja", "trocknen_nein", "trocknen_andere"].includes(aktion)) this._tafel(aktion, wert, ziel);
  }

  _befehl(befehl, ziel) {
    const { erlaubt, grund } = this._eintrag(befehl);
    if (!erlaubt) {
      this._hinweisSetzen(grund);
      return;
    }
    if (befehl === "programm_waehlen") this._wechsel("programme", ziel);
    else if (befehl === "termin") this._wechsel("termin", ziel);
    else {
      this._tippstelleMerken(ziel);
      this._sperre("alles");
      this._senden(befehl);
    }
  }

  // Die Programmwahl. Ist eine Rueckfrage moeglich (Trocknen, abends die Nacht), wartet die Tafel blass auf die Antwort des
  // Dienstes und entscheidet dann, was sie fragt; sonst geht es mit der Wahl zurueck zum Geraet.
  async _programm(id, ziel) {
    const { erlaubt, grund } = this._eintrag("programm_waehlen");
    if (!erlaubt) {
      this._hinweisSetzen(grund);
      return;
    }
    const { lage, geraet } = this._stand();
    // Gefragt wird nur nach einer echten Wahl, nie nach "Wahl löschen".
    const nacht = Boolean(id) && nachtMoeglich(lage, this._karte._zone, this._karte._uhr().datum);
    const trocknen = Boolean(id) && Boolean(lage.trocknen_trockner && typeof lage.trocknen_trockner === "object");
    let frage = null;
    if (nacht || trocknen) {
      const p = (Array.isArray(geraet && geraet.programme) ? geraet.programme : []).find((x) => x && String(x.id) === id);
      frage = { programm: id, programmName: text(p && p.name) || id, phase: "wartet", nacht: nacht ? "offen" : "", trocknen, trocknenAntwort: "", liste: false, lage };
      this._frage = frage;
      this._frageFrist();
      this._wechsel("frage", ziel);
    } else {
      this._wechsel("geraet", ziel);
    }
    const ergebnis = await this._senden("programm_waehlen", { programm: id }, Boolean(frage));
    if (!frage || this._frage !== frage || !this.isConnected) return;
    const neu = !ergebnis.ok ? null
      : ergebnis.antwort && ergebnis.antwort.lage && typeof ergebnis.antwort.lage === "object" ? ergebnis.antwort.lage : this._stand().lage;
    if (!neu) {
      this._frageZu();
      return;
    }
    const nachtJa = Boolean(frage.nacht) && nachtFragen(neu);
    const trocknenJa = frage.trocknen && neu.trocknen_frage === true;
    if (frage.trocknen && !trocknenJa && neu.trocknen_grund === "vorige_ladung_wartet") this._hinweisSetzen(TROCKNEN_WARTET);
    if (!nachtJa && !trocknenJa) {
      this._frageZu();
      return;
    }
    Object.assign(frage, { phase: "bereit", nacht: nachtJa ? "offen" : "", trocknen: trocknenJa, lage: neu,
      liste: trocknenJa && !(neu.trocknen_vorschlag && neu.trocknen_vorschlag.programm_id) });
    this._frageFrist();
    this._zeichnen();
  }

  // Die Frist der Tafel (60 s wie in der Zentrale): ab dem Oeffnen, neu mit der Antwort des Dienstes, nach jeder Teilantwort und
  // nach "anderes". Laeuft sie ab, geht die Tafel zu, ohne Befehl.
  _frageFrist() {
    this._uhr("frage", POPUP_ZEITEN.frage_ms, () => this._frageZu());
  }

  // Die Tafel geht zu, ohne Befehl (unbeantwortet heisst: Automatik, kein Trocknen), und es geht zurueck zum Geraet.
  _frageZu(ausloeser) {
    this._uhr("frage", 0);
    this._frage = null;
    if (this._stufe === "frage") this._wechsel("geraet", ausloeser);
  }

  // Eine Antwort in der Tafel. Jeder Teil nimmt genau eine; ein beantworteter Teil nimmt nichts mehr an (dort landet der zweite
  // Tipp eines Doppeltipps) und sperrt den anderen nicht (Urteil der Zentrale vom 30.09.: sonst ging die zweite Antwort still
  // verloren), nur fuer die Sperrzeit den Hintergrund.
  _tafel(aktion, wert, ziel) {
    const frage = this._frage;
    if (!frage || this._stufe !== "frage" || frage.phase !== "bereit") return;
    if (aktion === "nacht" || aktion === "morgen") {
      if (frage.nacht !== "offen") return;
      frage.nacht = aktion;
      this._weiter(ziel);
      if (aktion === "morgen") this._senden("sonne_morgen", undefined, false, true);
      return;
    }
    if (!frage.trocknen || frage.trocknenAntwort || this._gesperrt("trocknen")) return;
    if (aktion === "trocknen_andere") {
      if (frage.liste) return;
      frage.liste = true;
      // Die Liste liegt, wo eben Nein und anderes lagen: nur dieser Teil wird gesperrt.
      this._tippstelleMerken(ziel);
      this._sperre("trocknen");
      this._frageFrist();
      this._zeichnen();
    } else if (aktion === "trocknen_nein") {
      frage.trocknenAntwort = "nein";
      this._weiter(ziel);
    } else if (aktion === "trocknen_ja" && wert) {
      frage.trocknenAntwort = wert;
      this._weiter(ziel);
      this._senden("trocknen", { programm: wert }, false, true);
    }
  }

  _weiter(ziel) {
    const f = this._frage;
    if (f.nacht !== "offen" && (!f.trocknen || f.trocknenAntwort)) {
      this._frageZu(ziel);
      return;
    }
    this._sperre("hintergrund");
    this._frageFrist();
    this._zeichnen();
  }

  _termin(iso, ziel) {
    const { erlaubt, grund } = this._eintrag("termin");
    if (!erlaubt) {
      this._hinweisSetzen(grund);
      return;
    }
    if (!iso) return;
    this._wechsel("geraet", ziel);
    this._senden("termin", { fertig_um: iso });
  }

  _nichtTrocknen(ziel) {
    if (this._stand().hand) {
      this._hinweisSetzen(this._eintrag("").grund);
      return;
    }
    this._tippstelleMerken(ziel);
    this._sperre("alles");
    this._senden("nicht_trocknen");
  }

  // Der Weg hinaus fuer die Geraete: foxcore.foxplugs_befehl, seit 0.18.73 nach der Uebernahme foxhome.foxplugs_befehl (geraeteBefehl,
  // dieselben Daten und dieselbe Antwort), immer mit dem Schluessel dieses Geraets.
  async _senden(befehl, felder, mitAntwort = false, hinweisLassen = false) {
    if (!this._kennung) return { ok: false, antwort: null };
    const daten = { device_key: this._kennung, befehl, ...(felder || {}) };
    const { domain, dienst } = geraeteBefehl(this._hass, this._stand().statusId);
    return this._rufen(domain, dienst, daten, { mitAntwort, hinweisLassen, merken: befehl });
  }

  // Kopf und Inhalt: das Geraet mit seinem Zustand und, je nach Flaeche, die Plaetze, die Programme, die Termine oder die Tafel.
  _teile() {
    const stand = this._stand();
    const { geraet, lage, quelle } = stand;
    const name = (geraet && text(geraet.name)) || this._kennung;
    let unter = "", inhalt;
    if (!geraet) inhalt = `<div class="phinweis leise">${quelle} meldet dieses Gerät gerade nicht.</div>`;
    else if (this._stufe === "programme") { unter = "Programm wählen"; inhalt = this._programmeHtml(geraet, lage); }
    else if (this._stufe === "termin") { unter = "Termin: fertig um"; inhalt = this._terminHtml(lage); }
    else if (this._stufe === "frage" && this._frage) { unter = `${this._frage.programmName} gewählt`; inhalt = this._frageHtml(this._frage); }
    else { unter = text(lage.stufe_text) || ""; inhalt = this._geraetHtml(stand); }
    const zustand = String(lage.zustand || "");
    const wort = text(lage.zustand_text) || ZUSTAND_WORTE[zustand] || zustand.toUpperCase();
    return { teil: "dev", name, unter, label: `${name} – ${quelle}`, symbol: PROFIL_SYMBOL[geraet && geraet.profile] || "steckdose",
      chip: wort ? { klasse: zustand, wort } : null, inhalt };
  }

  // Das Geraet: was es tut (Leistung, Dose, Programm, Restzeit oder Start), was FOXplugs dazu sagt, die Kette zum Trockner und
  // die fuenf Plaetze.
  _geraetHtml({ geraet, lage, hand, quelle }) {
    const k = this._karte, zone = k._zone, jetzt = k._uhr().datum;
    const rest = rohZahl(lage.restzeit_min);
    const zeit = rest !== null ? ["Restzeit", `${Math.round(rest)} min`]
      : ms(lage.start_geplant) !== null ? ["Start", startText(zone, lage.start_geplant, jetzt)]
      : ms(lage.ende_erwartet) !== null ? ["Ende ca.", startText(zone, lage.ende_erwartet, jetzt)] : ["Restzeit", STRICH];
    const minis = `<div class="minis vier">${k._mini("Leistung", leistung(rohZahl(geraet.current_power_w)), "akzent")}${k._mini("Dose", text(geraet.is_on) || STRICH)}`
      + `${k._mini("Programm", text(lage.programm_name) || STRICH)}${k._mini(zeit[0], zeit[1])}</div>`;
    const anteil = rohZahl(lage.fortschritt_prozent);
    const balken = anteil !== null ? `<div class="balken"><div style="width:${Math.max(0, Math.min(100, anteil))}%"></div></div>` : "";
    const zeilen = [text(lage.grund_text), text(lage.sperre_strom_text), ms(lage.frist_bis) !== null ? `Wartefrist bis ${startText(zone, lage.frist_bis, jetzt)}` : ""]
      .filter(Boolean).map((t) => `<div class="pzeile">${schutz(t)}</div>`);
    // Die Kette zum Trockner (Betreiber 27.09.): an der Waschmaschine ihr Wunsch mit [nicht trocknen], am Trockner jede Ladung.
    const t = lage.trocknen && typeof lage.trocknen === "object" && lage.trocknen.status ? lage.trocknen : null;
    if (t) {
      const platz = rohZahl(t.platz);
      const satz = [text(t.status_text), String(t.status) === "nass" && platz > 0 ? `Platz ${platz}` : ""].filter(Boolean).join(" · ") || "danach trocknen";
      zeilen.push(`<div class="pzeile kette" data-kette-status="${schutz(t.status)}"><span>${schutz(satz)}</span>`
        + `${hand ? "" : `<button type="button" class="pknopf zweit klein" data-aktion="nicht_trocknen">nicht trocknen</button>`}</div>`);
    }
    const ladungen = (Array.isArray(lage.ladungen) ? lage.ladungen : []).filter((l) => l && typeof l === "object");
    for (const l of ladungen) {
      const status = String(l.status || "");
      const wann = status === "umladen" && l.strom_bis ? `Strom bis ${startText(zone, l.strom_bis, jetzt)}`
        : status === "nass" ? (l.nass_seit ? `wartet, nass seit ${startText(zone, l.nass_seit, jetzt)}` : "wartet") : "";
      const was = `${text(l.name) || text(l.device_key) || ""}: ${text(l.programm_name) || text(l.programm_id) || ""}`;
      zeilen.push(`<div class="pzeile kette" data-kette-status="${schutz(status)}"><span>${schutz([was, wann].filter(Boolean).join(" – "))}</span></div>`);
    }
    if (ms(lage.umladen_bis) !== null && !ladungen.some((l) => String(l.status || "") === "umladen")) {
      const fuer = lage.umladen_fuer && lage.umladen_fuer.name ? String(lage.umladen_fuer.name) : "bis dahin starten";
      zeilen.push(`<div class="pzeile kette" data-kette-status="umladen"><span>${schutz(`Strom bis ${startText(zone, lage.umladen_bis, jetzt)} – ${fuer}`)}</span></div>`);
    }
    const plaetze = (Array.isArray(lage.befehle_liste) ? lage.befehle_liste : []).filter((e) => e && typeof e === "object" && e.befehl);
    let befehle;
    if (hand) {
      befehle = `<div class="befehle eins"><button type="button" class="pknopf still" data-aktion="hand" aria-disabled="true">${ic("info")}<span>Handbetrieb – ${quelle} aus</span></button></div>`;
    } else if (!plaetze.length) {
      // Ohne befehle_liste bietet FOXhome nichts an: nichts anbieten ist sicherer als etwas, das niemand geprueft hat.
      befehle = `<div class="phinweis leise">${quelle} bietet für dieses Gerät keine Befehle an.</div>`;
    } else {
      befehle = `<div class="befehle">${plaetze.map((e) => {
        const an = e.befehl === lage.betriebsart;
        const frei = e.erlaubt === true;
        const titel = [text(e.text) || e.befehl, frei ? "" : text(e.grund_text), an ? "läuft" : ""].filter(Boolean).join(" – ");
        return `<button type="button" class="pknopf${an ? " laeuft" : ""}${frei ? "" : " still"}${this._sendet === e.befehl ? " sendet" : ""}" data-aktion="befehl"`
          + ` data-wert="${schutz(e.befehl)}" title="${schutz(titel)}"${frei ? "" : ' aria-disabled="true"'}>${ic(BEFEHL_SYMBOL[e.befehl] || "info")}<span>${schutz(text(e.text) || e.befehl)}</span></button>`;
      }).join("")}</div>`;
    }
    return `${minis}${balken}${zeilen.length ? `<div class="pzeilen">${zeilen.join("")}</div>` : ""}${befehle}`;
  }

  // Die Programmliste in der Reihenfolge von FOXplugs, ohne die ausgeblendeten (Betreiber 16.09.: nicht waehlbar) und ohne
  // Eintraege ohne Kennung (ihre leere Kennung hiesse "Wahl löschen"). Das gewaehlte ist hervorgehoben, das zuletzt gewaehlte
  // traegt "zuletzt".
  _programmeHtml(geraet, lage) {
    const alle = (Array.isArray(geraet.programme) ? geraet.programme : []).filter((p) => p && typeof p === "object");
    const programme = alle.filter((p) => p.ausgeblendet !== true && String(p.id || ""));
    const zuletzt = String(geraet.zuletzt_gewaehlt || "");
    const zeilen = programme.map((p) => {
      const id = String(p.id);
      const name = [text(p.name) || id, p.stellung ? `(${p.stellung})` : ""].filter(Boolean).join(" ");
      const gewaehlt = id === String(lage.programm_id || "");
      const dauer = programmDauer(p);
      const marke = !gewaehlt && zuletzt === id ? (dauer ? " · zuletzt" : "zuletzt") : "";
      return `<button type="button" class="prog${gewaehlt ? " an" : ""}" data-aktion="programm" data-wert="${schutz(id)}" aria-pressed="${gewaehlt}" title="${schutz(name)}">`
        + `<b>${schutz(name)}</b><small>${schutz(dauer + marke)}</small></button>`;
    }).join("");
    const leer = alle.length ? "Alle Programme dieses Geräts sind ausgeblendet." : "Für dieses Gerät sind keine Programme hinterlegt.";
    // "Wahl löschen" nur, wenn es etwas zu loeschen gibt: derselbe Befehl mit leerem Programm.
    const loeschen = lage.programm_id ? `<button type="button" class="pknopf zweit" data-aktion="programm" data-wert="">Wahl löschen</button>` : "";
    return `${zeilen ? `<div class="pliste">${zeilen}</div>` : `<div class="phinweis leise">${leer}</div>`}
      <div class="preihe">${loeschen}<button type="button" class="pknopf zweit" data-aktion="zurueck">Zurück</button></div>`;
  }

  // Die Termine, die FOXplugs fuer haltbar haelt, mit Tag: die Vorschlaege reichen 24 h voraus, "22:00" heute und "11:00" morgen
  // staenden sonst ununterscheidbar nebeneinander (Gegenpruefung der Zentrale, 12.09.).
  _terminHtml(lage) {
    const zone = this._karte._zone, jetzt = this._karte._uhr().datum;
    const vorschlaege = (Array.isArray(lage.termin_vorschlaege) ? lage.termin_vorschlaege : []).filter((iso) => typeof iso === "string" && ms(iso) !== null);
    const zeilen = vorschlaege.map((iso) => {
      const [tag, uhr] = tagUndUhr(zone, iso, jetzt);
      return `<button type="button" class="pknopf" data-aktion="termin" data-wert="${schutz(iso)}" title="${schutz(`fertig ${tag ? `${tag} ` : ""}um ${uhr}`)}">`
        + `${schutz([tag, uhr].filter(Boolean).join(" "))}</button>`;
    }).join("");
    const frueh = ms(lage.fruehester_termin) !== null ? startText(zone, lage.fruehester_termin, jetzt) : "";
    return `${zeilen ? `<div class="pliste zeiten">${zeilen}</div>` : `<div class="phinweis leise">kein haltbarer Termin${frueh ? ` – frühestens ${schutz(frueh)}` : ""}</div>`}
      <div class="preihe"><button type="button" class="pknopf zweit" data-aktion="zurueck">Zurück</button></div>`;
  }

  // Die Tafel nach der Programmwahl, Wortlaut wie in der Zentrale. Oben die Nacht-Frage, darunter "Danach trocknen?" (erst wann
  // gewaschen wird, dann was danach kommt). Ein beantworteter Teil zeigt seine Antwort, die anderen Knoepfe blass.
  _frageHtml(frage) {
    const lage = frage.lage || {};
    // Solange die Antwort des Dienstes fehlt und in der Sperrzeit sind die Knoepfe blass und nehmen nichts an.
    const blass = frage.phase !== "bereit" || this._gesperrt("alles") ? ' aria-disabled="true"' : "";
    const teile = [];
    if (frage.nacht) {
      const attr = (wann) => (frage.nacht === "offen" ? blass : ` data-beantwortet${frage.nacht === wann ? ' aria-pressed="true"' : ""}`);
      teile.push(`<div class="pfrage" data-teil="nacht"><b>Heute Nacht oder morgen in der Sonne?</b><small>Heute Nacht: die Automatik plant wie bisher.</small>
        <div class="preihe"><button type="button" class="pknopf" data-aktion="nacht"${attr("nacht")}>Heute Nacht</button>`
        + `<button type="button" class="pknopf" data-aktion="morgen"${attr("morgen")}>Morgen in der Sonne</button></div></div>`);
    }
    if (frage.trocknen) {
      const trockner = lage.trocknen_trockner && lage.trocknen_trockner.name ? String(lage.trocknen_trockner.name) : "der Trockner";
      const vorschlag = lage.trocknen_vorschlag && lage.trocknen_vorschlag.programm_id ? lage.trocknen_vorschlag : null;
      const programme = (Array.isArray(lage.trocknen_programme) ? lage.trocknen_programme : []).filter((p) => p && p.id);
      const tblass = blass || (this._gesperrt("trocknen") ? ' aria-disabled="true"' : "");
      const attr = (wahl) => (frage.trocknenAntwort ? ` data-beantwortet${frage.trocknenAntwort === wahl ? ' aria-pressed="true"' : ""}` : tblass);
      let inhalt;
      if (frage.liste || !vorschlag) {
        const zeilen = programme.map((p) => {
          const id = String(p.id);
          const zuletzt = Boolean(vorschlag) && String(vorschlag.programm_id) === id;
          return `<button type="button" class="prog${zuletzt ? " an" : ""}" data-aktion="trocknen_ja" data-wert="${schutz(id)}"${attr(id)}>`
            + `<b>${schutz(text(p.name) || id)}</b><small>${zuletzt ? "zuletzt" : ""}</small></button>`;
        }).join("");
        inhalt = `${zeilen ? `<div class="pliste">${zeilen}</div>` : `<div class="phinweis leise">${schutz(trockner)} hat keine wählbaren Programme.</div>`}
          <div class="preihe"><button type="button" class="pknopf zweit" data-aktion="trocknen_nein"${attr("nein")}>Nein</button></div>`;
      } else {
        const id = String(vorschlag.programm_id);
        inhalt = `<div class="pliste eins"><button type="button" class="prog an" data-aktion="trocknen_ja" data-wert="${schutz(id)}"${attr(id)}>`
          + `<b>${schutz(`Ja – ${text(vorschlag.programm_name) || id}`)}</b><small>zuletzt</small></button></div>
          <div class="preihe"><button type="button" class="pknopf zweit" data-aktion="trocknen_nein"${attr("nein")}>Nein</button>`
          + `<button type="button" class="pknopf zweit" data-aktion="trocknen_andere"${attr("andere")}>anderes</button></div>`;
      }
      teile.push(`<div class="pfrage" data-teil="trocknen"><b>Danach trocknen?</b><small>${schutz(`Ist die Wäsche fertig, bekommt ${trockner} Strom.`)}</small>${inhalt}</div>`);
    }
    return teile.join("");
  }
}

// --- PROGRAMMPFLEGE (seit 0.18.74) -------------------------------------------------------------------------------------------
// Seit 05.12.2026 nach der Uebernahme von FOXplugs mit eigener Bedienung in FOXdev.
// Dieselben Aktionen und Entscheidungen wie im FOXplugs-Reiter der Zentrale (16.09.2026):
//   E1 "Alles, auch loeschen": Name, Waehlerstellung und Nenndauer (von-bis) aendern, anlegen, aus- und wieder einblenden (die
//      gelernten Werte bleiben), endgueltig loeschen samt gelernter Werte.
//   E2 "Nur im FOXplugs-Reiter": wo gewaehlt wird, wird nie bearbeitet. Geraete-Popup, Kacheln im Bild, Uebersicht und jede andere
//      Flaeche bieten nie Bearbeiten an. Die Pflege hat genau eine Stelle: der Knopf "Programme pflegen" im Kopf der Kachel Plan der
//      Seite FOXdev oeffnet dieses Popup. Dort, weil Programme und Nenndauer das sind, womit FOXplugs plant, und weil an der Wand kein
//      eigener Streifen mehr auf die Seite passt (gemessen 1027 von 1050 px mit vier geplanten Geraeten).
//   E3 "Gemessene Dauer vorschlagen": ein Programm ohne Nenndauer, das schon gelaufen ist, bekommt die gemessene Dauer zum
//      Uebernehmen (dauer_uebernehmen; die Zahlen aus vorschlag_min_von und vorschlag_min_bis der Lage, pflegeVorschlag).
//   E4 Keine erfundenen Startwerte: das Formular fuer ein neues Programm ist leer.
// Gerufen wird nur foxcore.foxplugs_programm, nach der Uebernahme von FOXplugs foxhome.foxplugs_programm (geraeteProgramm): device_key
// und aktion (anlegen | aendern | ausblenden | einblenden | loeschen | dauer_uebernehmen), programm_id ausser bei anlegen, bei anlegen
// und aendern dazu name, stellung, dauer_min_von, dauer_min_bis. Anlegen schickt nur, was ausgefuellt ist; aendern alle vier Felder,
// eine geleerte Stellung oder Dauer als null, den Namen immer als Text (wie die Zentrale: danach steht da, was im Formular stand).
// Gefragt wird mit Antwort (return_response, beide Dienste OPTIONAL): so trennt der Hinweis "angenommen" von "unverändert".
// WAS DIE KARTE NICHT ENTSCHEIDET (wie die Zentrale): ob eine Aktion gerade erlaubt ist (etwa waehrend eines Laufs), ob ein Name passt,
// ob von <= bis. Das prueft der Dienst und lehnt mit deutschem Satz ab; der steht dann als Hinweis da (_rufen). Die Karte prueft nur,
// ob eine eingegebene Dauer eine Zahl ist (pflegeZahl; sonst geht nichts hinaus, nie NaN); null, leer und fehlend sind keine Null.
// Jedes Geraet, das FOXdev meldet, bekommt die Pflege (bis Stufe 3f keins mit Dauerlaeufer-Profil). Die Programme kommen aus der Lage der Seite
// (Katalog geraete, devices[].programme) samt den ausgeblendeten, die hier mit "ausgeblendet" stehen; Programme ohne Kennung lassen
// sich nicht pflegen und stehen nicht darin.
// FLAECHEN: Geraete -> Programme eines Geraets -> ein Programm -> Formular (Aendern, Neu) oder Rueckfrage (Loeschen). Nach jeder
// angenommenen Aktion geht es zur Liste des Geraets, der Hinweis im Platz e (90 s, POPUP_ZEITEN.hinweis_ms: das Wandtablett wird nie
// neu geladen); nach einer Ablehnung bleibt die Flaeche (das Getippte bleibt stehen), eine abgelehnte Loeschung kehrt zum Programm
// zurueck. Ein Tipp, der die Flaeche wechselt, nimmt den Hinweis der vorigen mit.
// WANDSCHUTZ (Fehltipps der Zentrale an der Wand: ein Doppeltipp auf "Löschen" loeschte und schickte mit dem zweiten Tipp
// dauer_uebernehmen fuer ein anderes Programm; nach einer Antwort und nach dem Drehen traf der naechste Tipp, was dann dort lag):
//   - Jede Flaeche hat oben dasselbe Raster mit festen Plaetzen (breit a b c d / e, schmal a b / c d / e, Stil .pgrid); a ist immer
//     der Weg zurueck. Ein neuer Stand, ein Hinweis oder die Antwort des Dienstes verschiebt keinen Knopf: der Hinweis steht im Platz e
//     oder unter dem Raster, und e wird nicht niedriger, solange die Flaeche steht (auch nicht, wenn der Hinweis verfaellt); der
//     Vorschlag hat seinen Platz auch ohne Vorschlag (ein stiller Kasten mit dem Grund, letzte Zeile des Rasters, darunter kein Knopf);
//     aendert sich "ausgeblendet", waehrend ein Programm offen ist, behaelt Platz c Wort und Aktion vom Oeffnen (nie der Gegenknopf;
//     der Dienst antwortet dann "unveraendert"), die Zeilen darunter sagen "inzwischen"; die Rueckfrage behaelt ihren Satz.
//   - Nach einem Tipp liegt an seiner Stelle kein Knopf, der einen Dienst ruft oder die Rueckfrage oeffnet: die Programme der Liste
//     beginnen unter dem Raster eines Programms; nach einer angenommenen Aktion liegt in der Liste dort ein stiller Kasten oder der
//     Weg zurueck; das Formular hat ueber Aendern und Neu einen stillen Kasten (Speichern steht unter den Feldern); die Rueckfrage hat
//     dort, wo eben Loeschen lag, einen stillen Kasten.
//   - Geloescht wird erst mit der Rueckfrage. Ihr "Löschen" steht unter dem Raster, weit weg von dem "Löschen", das sie oeffnete;
//     Abbrechen liegt auf a. In der Sperrzeit stehen beide blass und nehmen nichts an, der erste Tipp an derselben Stelle binnen 3 s
//     geht ins Leere (Tippstelle), nach rueckfrage_ms schliesst sie ohne Befehl.
//   - Solange ein Aufruf laeuft, nimmt die Pflege keinen Tipp an (nur das X).
//   - Nach dem Drehen (die Breite aendert sich) nimmt sie tippstelle_ms nichts an: alles liegt dann woanders (Grenze 7 der Zentrale,
//     dort nicht gebaut).
// Was das nicht abdeckt: die Zeilen der Listen sind Wege (sie oeffnen ein Programm oder ein Geraet, rufen nichts) und ruecken, wenn
// sich die Liste anderswo aendert; ein Programm nennt sich im Kopf.
const PFLEGE_ERGEBNIS = {
  anlegen: (n) => `„${n}“ angelegt`,
  aendern: (n, gleich) => (gleich ? `„${n}“ – nichts geändert` : `„${n}“ gespeichert`),
  ausblenden: (n, gleich) => (gleich ? `„${n}“ war schon ausgeblendet` : `„${n}“ ausgeblendet – nicht mehr wählbar, die gelernten Werte bleiben`),
  einblenden: (n, gleich) => (gleich ? `„${n}“ war schon eingeblendet` : `„${n}“ eingeblendet – wieder wählbar`),
  dauer_uebernehmen: (n, gleich) => (gleich ? `„${n}“ – die Nenndauer war schon so` : `„${n}“ – gemessene Dauer als Nenndauer übernommen`),
  loeschen: (n) => `„${n}“ gelöscht, samt gelernter Werte`,
};
const wortVon = (w) => String(w === null || w === undefined ? "" : w).trim();

class FoxhomePflegePopup extends FoxhomePopup {
  static get NAME() {
    return "foxhome-pflege-popup";
  }

  get _anfang() {
    return "geraete";
  }

  constructor() {
    super();
    // Das offene Geraet und Programm; aus und name, wie das Programm beim Oeffnen war; gelernt, wie es beim Oeffnen der Rueckfrage war.
    this._pflege = { geraet: "", programm: "", aus: false, name: "", gelernt: "" };
    // Der Entwurf des Formulars (id leer: neu); das Getippte steht hier, nicht nur im Feld.
    this._formular = null;
    this._feldNeu = false;
    // Die Hinweise der offenen Flaeche (Platz e, _meldung).
    this._platzE = [];
  }

  connectedCallback() {
    const neu = !this.shadowRoot;
    super.connectedCallback();
    if (!neu || this._drehen) return;
    this.shadowRoot.addEventListener("input", (e) => this._eingabe(e));
    this._breite = wandQuelle.breite();
    this._drehen = () => this._gedreht();
    window.addEventListener("resize", this._drehen);
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    if (this._drehen) window.removeEventListener("resize", this._drehen);
    this._drehen = null;
  }

  // Nach dem Drehen liegt alles woanders: tippstelle_ms lang nimmt die Pflege nichts an, und die Tippstelle gilt nicht mehr. Nur die
  // Breite zaehlt, die Tastatur eines Tablets aendert die Hoehe.
  _gedreht() {
    const b = wandQuelle.breite();
    if (b === this._breite) return;
    this._breite = b;
    this._tippstelle = null;
    this._gedrehtBis = Date.now() + POPUP_ZEITEN.tippstelle_ms;
    this._uhr("gedreht", POPUP_ZEITEN.tippstelle_ms + 20, () => this._zeichnen());
    this._zeichnen();
  }

  // Nimmt die Pflege gerade nichts an (Sperrzeit nach einem Flaechenwechsel, nach dem Drehen)?
  _ruht() {
    return this._gesperrt("alles") || Date.now() < (this._gedrehtBis || 0);
  }

  _eingabe(e) {
    const el = e && e.target;
    const feld = el && el.dataset ? el.dataset.pflegeFeld : "";
    if (feld && this._formular && this._stufe === "formular") this._formular[feld] = el.value;
  }

  _statusId() {
    return statusIdVon(this._hass, this._karte && this._karte._config);
  }

  // Die Geraete mit Pflege, das offene Geraet, seine Programme mit Kennung (Reihenfolge der Lage) und das offene Programm.
  _stand() {
    const statusId = this._statusId();
    const st = this._hass && this._hass.states ? this._hass.states[statusId] : null;
    const kat = katalogVon(this._hass, statusId, st);
    const katalog = Array.isArray(kat) ? kat : null;
    const geraete = pflegeGeraete(this._hass, katalog);
    const g = geraete.find((x) => x.key === this._pflege.geraet) || null;
    const programme = (g && Array.isArray(g.geraet.programme) ? g.geraet.programme : []).filter((p) => p && typeof p === "object" && wortVon(p.id));
    const programm = programme.find((p) => String(p.id) === this._pflege.programm) || null;
    return { quelle: "FOXdev", geraete, g, programme, programm };
  }

  _aktion(aktion, wert, ziel) {
    // Solange ein Aufruf laeuft und nach dem Drehen nimmt die Pflege nichts an (das X schliesst immer, es kommt nicht hierher).
    if (this._sendet || this._ruht()) return;
    if (aktion === "geraet" && wert) {
      this._pflege = { geraet: wert, programm: "", aus: false, name: "", gelernt: "" };
      this._flaeche("liste", ziel);
    } else if (aktion === "programm" && wert) {
      if (!this._stand().programme.some((p) => String(p.id) === wert)) return;
      this._pflege.programm = wert;
      this._flaeche("programm", ziel);
    } else if (aktion === "zurueck") {
      const s = this._stufe;
      this._flaeche(s === "liste" ? "geraete" : s === "formular" && this._formular && this._formular.id ? "programm" : "liste", ziel);
    } else if (aktion === "abbrechen") {
      this._flaeche("programm", ziel);
    } else if (aktion === "neu") {
      this._formular = { id: "", name: "", stellung: "", von: "", bis: "" };
      this._feldNeu = true;
      this._flaeche("formular", ziel);
    } else if (aktion === "aendern") {
      const p = this._stand().programm;
      if (!p) return;
      this._formular = { id: String(p.id), name: wortVon(p.name), stellung: wortVon(p.stellung), von: wortVon(p.dauer_min_von), bis: wortVon(p.dauer_min_bis) };
      this._feldNeu = true;
      this._flaeche("formular", ziel);
    } else if (aktion === "speichern") {
      this._speichern(ziel);
    } else if (aktion === "ausblenden" || aktion === "einblenden" || aktion === "vorschlag") {
      this._programmAktion(aktion === "vorschlag" ? "dauer_uebernehmen" : aktion, ziel);
    } else if (aktion === "loeschen") {
      this._fragen(ziel);
    } else if (aktion === "loeschen_ja") {
      this._loeschen(ziel);
    }
  }

  // Ein Flaechenwechsel auf Tipp (Sperrzeit und Tippstelle wie ueberall, _wechsel); der Hinweis gehoert zur vorigen Flaeche. Ein
  // Programm merkt sich beim Oeffnen, ob es ausgeblendet ist, und seinen Namen (fuer die Rueckfrage, falls es inzwischen verschwindet).
  _flaeche(stufe, ziel) {
    this._hinweis = null;
    this._platzE = [];
    this._uhr("hinweis", 0);
    if (stufe !== "loeschen") this._uhr("rueckfrage", 0);
    if (stufe === "programm") this._programmMerken();
    this._wechsel(stufe, ziel);
  }

  _programmMerken() {
    const p = this._stand().programm;
    if (p) Object.assign(this._pflege, { aus: p.ausgeblendet === true, name: text(p.name) || String(p.id) });
  }

  // Der Weg hinaus: geraeteProgramm (foxcore oder foxhome, immer foxplugs_programm), immer mit dem Schluessel des offenen Geraets und mit
  // Antwort. Die Stelle des Tipps kommt mit zurueck: wechselt mit der Antwort die Flaeche, gilt sie dort neu.
  async _senden(aktion, felder, ziel, merken) {
    const key = this._pflege.geraet;
    if (!key) return null;
    this._tippstelleMerken(ziel);
    const stelle = this._tippstelle;
    this._sperre("alles");
    const { domain, dienst } = geraeteProgramm(this._hass, this._statusId());
    const e = await this._rufen(domain, dienst, { device_key: key, aktion, ...felder }, { mitAntwort: true, merken });
    return this.isConnected ? { ...e, stelle } : null;
  }

  // Angenommen (auch unveraendert): zur Liste des Geraets, mit dem Hinweis; an der Stelle des Tipps nimmt sie den ersten Tipp binnen 3 s
  // nicht an. Abgelehnt: nichts, der Grund steht schon da (_rufen).
  _nachAntwort(e, aktion, name) {
    if (!e || !e.ok) return false;
    const gleich = Boolean(e.antwort && e.antwort.grund === "unveraendert");
    this._formular = null;
    this._pflege = { ...this._pflege, programm: "" };
    this._uhr("rueckfrage", 0);
    this._stufe = "liste";
    this._platzE = [];
    this._tippstelle = e.stelle ? { ...e.stelle, bis: Date.now() + POPUP_ZEITEN.tippstelle_ms } : null;
    this._sperre("alles");
    this._hinweisSetzen(`${gleich ? "unverändert" : "angenommen"}: ${PFLEGE_ERGEBNIS[aktion](name, gleich)}`);
    return true;
  }

  async _programmAktion(aktion, ziel) {
    const p = this._stand().programm;
    if (!p) return;
    const e = await this._senden(aktion, { programm_id: String(p.id) }, ziel, aktion === "dauer_uebernehmen" ? "vorschlag" : aktion);
    this._nachAntwort(e, aktion, text(p.name) || String(p.id));
  }

  // Speichern: anlegen schickt nur, was ausgefuellt ist; aendern alle vier Felder (eine geleerte Stellung oder Dauer als null, den Namen
  // als Text: einen leeren lehnt der Dienst mit Satz ab). Ist eine Dauer keine Zahl, geht nichts hinaus.
  async _speichern(ziel) {
    const f = this._formular;
    if (!f) return;
    const von = pflegeZahl(f.von), bis = pflegeZahl(f.bis);
    if (von === undefined || bis === undefined) {
      const welches = von === undefined ? "von" : "bis";
      this._hinweisSetzen(`Nenndauer ${welches}: „${wortVon(f[welches])}“ ist keine Zahl – nichts gesendet.`);
      return;
    }
    let felder;
    if (f.id) {
      felder = { programm_id: f.id, name: wortVon(f.name), stellung: wortVon(f.stellung) || null, dauer_min_von: von, dauer_min_bis: bis };
    } else {
      felder = {};
      if (wortVon(f.name)) felder.name = wortVon(f.name);
      if (wortVon(f.stellung)) felder.stellung = wortVon(f.stellung);
      if (von !== null) felder.dauer_min_von = von;
      if (bis !== null) felder.dauer_min_bis = bis;
    }
    const aktion = f.id ? "aendern" : "anlegen";
    const e = await this._senden(aktion, felder, ziel, "speichern");
    this._nachAntwort(e, aktion, wortVon(f.name) || this._pflege.name || f.id);
  }

  // Loeschen, erster Schritt: nur die Rueckfrage, kein Befehl. Sie schliesst nach rueckfrage_ms von selbst, zurueck zum Programm, mit
  // Sperrzeit: was dann dort liegt, nimmt den ersten Tipp nicht an.
  _fragen(ziel) {
    const p = this._stand().programm;
    if (!p) return;
    const a = this._angaben(p);
    this._pflege.gelernt = a.gelaufen ? a.gemessen : "";
    this._flaeche("loeschen", ziel);
    this._uhr("rueckfrage", POPUP_ZEITEN.rueckfrage_ms, () => {
      if (this._stufe !== "loeschen" || this._sendet) return;
      this._tippstelle = null;
      this._stufe = "programm";
      this._programmMerken();
      this._sperre("alles");
      this._zeichnen();
    });
  }

  // Loeschen, zweiter Schritt ("Löschen" in der Rueckfrage): mit der Kennung, die beim Oeffnen galt; ob es das Programm noch gibt, sagt
  // der Dienst. Abgelehnt geht es zurueck zum Programm, der Grund steht als Hinweis da.
  async _loeschen(ziel) {
    if (this._stufe !== "loeschen" || !this._pflege.programm) return;
    this._uhr("rueckfrage", 0);
    const name = this._pflege.name || this._pflege.programm;
    const e = await this._senden("loeschen", { programm_id: this._pflege.programm }, ziel, "loeschen_ja");
    if (!e || this._nachAntwort(e, "loeschen", name) || this._stufe !== "loeschen") return;
    this._stufe = "programm";
    this._programmMerken();
    this._tippstelle = e.stelle ? { ...e.stelle, bis: Date.now() + POPUP_ZEITEN.tippstelle_ms } : null;
    this._sperre("alles");
    this._zeichnen();
  }

  // Der Hinweis steht in der Pflege an festen Plaetzen (_teile), nicht unten im Fenster.
  _hinweisText() {
    return "";
  }

  // Nach dem Zeichnen: ein eben geoeffnetes Formular bekommt die Werte des Entwurfs (Felder tragen kein value-Attribut, ein Neuzeichnen
  // laesst das Getippte stehen).
  _zeichnen() {
    super._zeichnen();
    if (!this._feldNeu || this._stufe !== "formular" || !this.shadowRoot) return;
    const felder = this.shadowRoot.querySelectorAll("input[data-pflege-feld]");
    if (!felder.length) return;
    this._feldNeu = false;
    for (const el of felder) el.value = (this._formular && this._formular[el.dataset.pflegeFeld]) || "";
  }

  // Ein Platz im Raster: ein Knopf oder ein stiller Kasten.
  _knopf(platz, aktion, wort, { symbol = "", titel = "", klasse = "", blass = false, wert = "" } = {}) {
    return `<button type="button" class="pknopf${klasse ? ` ${klasse}` : ""}${this._sendet === aktion ? " sendet" : ""}" data-platz="${platz}" data-aktion="${aktion}"`
      + `${wert ? ` data-wert="${schutz(wert)}"` : ""}${titel ? ` title="${schutz(titel)}"` : ""}${blass ? ' aria-disabled="true"' : ""}>`
      + `${symbol ? ic(symbol) : ""}<span>${schutz(wort)}</span></button>`;
  }

  _still(platz, wort = "", klasse = "") {
    return `<div class="pstill${klasse ? ` ${klasse}` : ""}" data-platz="${platz}">${schutz(wort)}</div>`;
  }

  _hinweisArt(h) {
    return /^angenommen:/.test(h) ? " gut" : /^unverändert:/.test(h) ? " leise" : "";
  }

  // Platz e der Liste und des Formulars: der Hinweis, sonst ein ruhiger Satz; immer derselbe Kasten. Darin liegen der ruhige Satz und
  // jeder Hinweis dieser Flaeche uebereinander, nur der geltende sichtbar: so wird e nicht niedriger, wenn ein Hinweis verfaellt oder ein
  // kuerzerer kommt, und was darunter liegt (die Programme, im Formular Felder und Speichern), rueckt nicht nach oben.
  _meldung(hinweis, ruhe) {
    const zeigt = hinweis || ruhe;
    const saetze = [ruhe, ...this._platzE.filter((t) => t !== ruhe)];
    if (hinweis && !saetze.includes(hinweis)) saetze.push(hinweis);
    return `<div class="pstill pmeldung${hinweis ? ` phinweis${this._hinweisArt(hinweis)}` : ""}" data-platz="e" role="status">`
      + saetze.map((t) => `<span class="${t === ruhe ? "pruhe" : "ph"}${t === zeigt ? "" : ' weg" aria-hidden="true'}">${schutz(t)}</span>`).join("") + "</div>";
  }

  // Jeder Hinweis bleibt fuer Platz e gemerkt, bis die Flaeche wechselt (_flaeche, _nachAntwort); hoechstens sechs.
  _hinweisSetzen(t) {
    if (t && !this._platzE.includes(t)) this._platzE = [...this._platzE, t].slice(-6);
    super._hinweisSetzen(t);
  }

  _hinweisHtml(hinweis) {
    return hinweis ? `<div class="phinweis${this._hinweisArt(hinweis)}" role="status">${schutz(hinweis)}</div>` : "";
  }

  // Was ueber ein Programm bekannt ist, wie in der Zentrale: Stellung, Nenndauer, die Messung nur mit ihrer Laufzahl (eine Minutenzahl
  // ohne Laeufe hat keine Herkunft).
  _angaben(p) {
    const nenn = spanneMin(rohZahl(p.dauer_min_von), rohZahl(p.dauer_min_bis));
    const laeufe = Math.round(rohZahl(p.gelernte_zyklen) || 0), gemessen = rohZahl(p.gelernt_min);
    const lauf = laeufe > 0 ? `${laeufe} ${laeufe === 1 ? "Lauf" : "Läufe"}` : "";
    return { stellung: wortVon(p.stellung) ? `Stellung ${wortVon(p.stellung)}` : "ohne Stellung", nenn: nenn ? `Nenndauer ${nenn}` : "ohne Nenndauer",
      gemessen: !lauf ? "noch nicht gemessen" : gemessen > 0 ? `gemessen ${Math.round(gemessen)} min · ${lauf}` : lauf, gelaufen: laeufe > 0 };
  }

  _programmName(p) {
    return [text(p.name) || String(p.id), wortVon(p.stellung) ? `(${wortVon(p.stellung)})` : ""].filter(Boolean).join(" ");
  }

  // Kopf und Inhalt je Flaeche.
  _teile() {
    const s = this._stand();
    const hinweis = super._hinweisText();
    if (this._stufe === "geraete") {
      return { teil: "dev pflege", name: "Programme pflegen", unter: "Gerät wählen", label: `Programme pflegen – ${s.quelle}`, symbol: "liste",
        chip: null, inhalt: this._geraeteHtml(s, hinweis) };
    }
    const name = s.g ? text(s.g.geraet.name) || s.g.key : this._pflege.geraet;
    const kopf = { teil: "dev pflege", name, label: `${name} – Programme pflegen`, symbol: (s.g && PROFIL_SYMBOL[s.g.geraet.profile]) || "steckdose", chip: null };
    if (!s.g) return { ...kopf, unter: "Programme pflegen", inhalt: this._ohneHtml(`${s.quelle} meldet dieses Gerät gerade nicht.`, hinweis) };
    if (this._stufe === "programm") {
      const p = s.programm;
      if (!p) return { ...kopf, unter: this._pflege.name, inhalt: this._ohneHtml("Dieses Programm gibt es nicht mehr.", hinweis) };
      return { ...kopf, unter: this._programmName(p), chip: p.ausgeblendet === true ? { klasse: "aus", wort: "AUSGEBLENDET" } : null,
        inhalt: this._programmHtml(p, hinweis) };
    }
    if (this._stufe === "formular") {
      const f = this._formular || {};
      return { ...kopf, unter: f.id ? `„${this._pflege.name || f.id}“ ändern` : "Neues Programm", inhalt: this._formularHtml(f, hinweis) };
    }
    if (this._stufe === "loeschen") {
      return { ...kopf, unter: `„${this._pflege.name || this._pflege.programm}“ löschen?`, inhalt: this._frageHtml(hinweis) };
    }
    return { ...kopf, unter: "Programme pflegen", inhalt: this._listeHtml(s, hinweis) };
  }

  // Die Geraete: je Geraet eine Zeile mit der Zahl seiner Programme (Zeilen sind Wege, sie rufen nichts).
  _geraeteHtml(s, hinweis) {
    const zeilen = s.geraete.map(({ key, geraet }) => {
      const programme = (Array.isArray(geraet.programme) ? geraet.programme : []).filter((p) => p && typeof p === "object" && wortVon(p.id));
      const aus = programme.filter((p) => p.ausgeblendet === true).length;
      const zahl = `${programme.length} ${programme.length === 1 ? "Programm" : "Programme"}${aus ? `, ${aus} ausgeblendet` : ""}`;
      return `<button type="button" class="pzeile2 pwahl" data-aktion="geraet" data-wert="${schutz(key)}">${ic(PROFIL_SYMBOL[geraet.profile] || "steckdose")}`
        + `<div><b>${schutz(text(geraet.name) || key)}</b><small>${schutz(zahl)}</small></div>${ic("vor")}</button>`;
    }).join("");
    return `${zeilen ? `<div class="pliste zeilen">${zeilen}</div>` : `<div class="phinweis leise">${schutz(`${s.quelle} meldet gerade kein Gerät mit Programmen.`)}</div>`}`
      + this._hinweisHtml(hinweis);
  }

  // Ohne Geraet oder ohne Programm: dasselbe Raster, nur der Weg zurueck.
  _ohneHtml(satz, hinweis) {
    return `<div class="pgrid">${this._knopf("a", "zurueck", "Zurück", { symbol: "zurueck" })}${this._still("b", "", "leer")}${this._still("c", "", "leer")}`
      + `${this._still("d", "", "leer")}${this._still("e", satz)}</div>${this._hinweisHtml(hinweis)}`;
  }

  // Die Programme eines Geraets, auch die ausgeblendeten; oben Zurueck, Neu, die Zahl und der Hinweis.
  _listeHtml(s, hinweis) {
    const aus = s.programme.filter((p) => p.ausgeblendet === true).length;
    const zahl = `${s.programme.length} ${s.programme.length === 1 ? "Programm" : "Programme"}${aus ? `, ${aus} ausgeblendet` : ""}`;
    const raster = `<div class="pgrid liste">${this._knopf("a", "zurueck", "Zurück", { symbol: "zurueck", titel: "zu den Geräten" })}`
      + `${this._knopf("b", "neu", "Neues Programm", { symbol: "plus", titel: "mit leerem Formular" })}${this._still("i", zahl, "ptitel")}`
      + `${this._meldung(hinweis, "Ein Programm antippen: ändern, aus- und einblenden, löschen.")}</div>`;
    const zeilen = s.programme.map((p) => {
      const a = this._angaben(p), v = pflegeVorschlag(p), ausgeblendet = p.ausgeblendet === true;
      const klein = [a.nenn, v.spanne ? `Vorschlag ${v.spanne}` : a.gemessen].join(" · ");
      return `<button type="button" class="pzeile2 pwahl${ausgeblendet ? " aus" : ""}" data-aktion="programm" data-wert="${schutz(String(p.id))}">`
        + `<div><b>${schutz(this._programmName(p))}</b><small>${schutz(klein)}</small></div>${ausgeblendet ? '<span class="pmarke">ausgeblendet</span>' : ""}${ic("vor")}</button>`;
    }).join("");
    return raster + (zeilen ? `<div class="pliste zeilen">${zeilen}</div>` : '<div class="phinweis leise">Für dieses Gerät sind keine Programme hinterlegt.</div>');
  }

  // Ein Programm: Zurueck, Aendern, Aus-/Einblenden, Loeschen und der Vorschlag an festen Plaetzen, darunter der Hinweis und was bekannt ist.
  // Platz c behaelt Wort und Aktion vom Oeffnen (nie der Gegenknopf unter dem Finger); ist es anderswo schon so, antwortet der Dienst
  // "unveraendert", und die Zeilen darunter sagen "inzwischen". Der Vorschlag wechselt nur im Platz e, der letzten Zeile des Rasters.
  _programmHtml(p, hinweis) {
    const aus = p.ausgeblendet === true, v = pflegeVorschlag(p), a = this._angaben(p), anders = aus !== this._pflege.aus;
    const c = this._pflege.aus ? this._knopf("c", "einblenden", "Einblenden", { titel: "wieder wählbar" })
      : this._knopf("c", "ausblenden", "Ausblenden", { titel: "nicht mehr wählbar – die gelernten Werte bleiben" });
    const e = v.spanne ? this._knopf("e", "vorschlag", `Gemessene Dauer übernehmen (${v.spanne})`, { symbol: "uhr", titel: "als Nenndauer setzen" })
      : this._still("e", v.grund);
    const zustand = aus ? `${anders ? "inzwischen " : ""}ausgeblendet: nicht wählbar, die gelernten Werte bleiben` : anders ? "inzwischen eingeblendet: wieder wählbar" : "";
    const zeilen = [a.stellung, a.nenn, a.gemessen, zustand].filter(Boolean);
    return `<div class="pgrid">${this._knopf("a", "zurueck", "Zurück", { symbol: "zurueck", titel: "zur Liste" })}`
      + `${this._knopf("b", "aendern", "Ändern", { titel: "Name, Stellung und Nenndauer" })}${c}`
      + `${this._knopf("d", "loeschen", "Löschen", { symbol: "muell", titel: "fragt vorher" })}${e}</div>${this._hinweisHtml(hinweis)}`
      + `<div class="pzeilen">${zeilen.map((z) => `<div class="pzeile">${schutz(z)}</div>`).join("")}</div>`;
  }

  // Das Formular: oben Zurueck, ein stiller Kasten (ueber Aendern und Neu) und der Hinweis; Speichern unter den Feldern. Die Felder
  // fuellt _zeichnen einmal aus dem Entwurf (E4: neu ist leer).
  _formularHtml(f, hinweis) {
    const feld = (teil, wort, extra) => `<label class="pfeld"><span>${wort}</span><input type="text" data-pflege-feld="${teil}" autocomplete="off"`
      + ` autocorrect="off" spellcheck="false"${extra}></label>`;
    return `<div class="pgrid formular">${this._knopf("a", "zurueck", "Zurück", { symbol: "zurueck", titel: "ohne zu speichern" })}`
      + `${this._still("i", f.id ? "Name, Stellung und Nenndauer ändern" : "Neues Programm: nur Ausgefülltes zählt", "ptitel")}`
      + `${this._meldung(hinweis, "Leer heißt: keine Angabe. Nenndauer in Minuten, von und bis.")}</div>`
      + `<div class="pfelder">${feld("name", "Name", ' autocapitalize="sentences"')}${feld("stellung", "Wählerstellung", "")}`
      + `${feld("von", "Nenndauer von (min)", ' inputmode="decimal"')}${feld("bis", "bis (min)", ' inputmode="decimal"')}</div>`
      + `<div class="pja">${this._knopf("s", "speichern", f.id ? "Speichern" : "Anlegen", { titel: f.id ? "Änderung speichern" : "Programm anlegen" })}</div>`;
  }

  // Die Rueckfrage: Abbrechen auf a, ein kurzer stiller Titel (der Name steht im Kopf) und der Satz im Raster (wo eben Loeschen lag, ist
  // es still), das Loeschen darunter; in der Sperrzeit beide blass. Name und Satz bleiben, wie sie beim Oeffnen waren (endet anderswo ein
  // Lauf, rueckt das Loeschen nicht).
  _frageHtml(hinweis) {
    const blass = this._ruht();
    const satz = `Löschen entfernt auch die gelernten Werte.${this._pflege.gelernt ? ` Gelernt: ${this._pflege.gelernt}.` : ""}`;
    return `<div class="pgrid frage">${this._knopf("a", "abbrechen", "Abbrechen", { symbol: "zurueck", klasse: "zweit", blass })}`
      + `${this._still("i", "Nicht umkehrbar", "ptitel")}${this._still("e", satz, "pmeldung")}</div>`
      + `<div class="pja">${this._knopf("s", "loeschen_ja", "Löschen", { symbol: "muell", klasse: "gefahr", blass, titel: "endgültig, samt gelernter Werte" })}</div>`
      + this._hinweisHtml(hinweis);
  }
}

// --- HAUS-POPUP (seit 0.8.0) ------------------------------------------------------------------------------------------------
// Seit 26.10.2026, nach dem Geraete-Popup: ein Tipp auf Heizung, Schloss, Licht oder Fenster/Tueren im Haus-Bild oeffnet ein Popup,
// die Heizung wie in der Zentrale, die Schloesser auch zum Zuschliessen. Jedes Feld im Haus-Bild oeffnet sein Popup:
//   - LICHT: seit 0.9.0 wie in der Zentrale alle Lichter nach Raeumen, je Raum eine Karte, jedes Licht ein Schalter: ein Tipp
//     schaltet es um (aus -> light.turn_on, an -> light.turn_off; 01.11.). Je Raum [Alle an] oder
//     [Alle aus] (ist dort eines an, gehen die aus, die an sind; sonst alle an), oben [Alles aus], solange eines an ist; je ein
//     Aufruf fuer alle. Der Schalter zeigt gleich, was werden soll, bis HA es meldet (hoechstens 5 s); ein zweiter Tipp aufs
//     selbe Licht in der Sperrzeit geht ins Leere. Feste Plaetze: es rueckt nichts nach. Lichter mit dem Label "Kein Hauslicht"
//     fehlen wie im Bild. Bis 0.8.19 standen nur die Lichter da, die an waren, je mit [Aus].
//   - RAUM (seit 0.9.0, Tipp auf einen Raum der Seite): seine Lichter als Schalter wie oben, seine Hausschalter, Thermostate und
//     Schloesser mit denselben Knoepfen wie in ihren Fenstern, seit 0.10.0 auch die Rolllaeden; Fenster und Tueren,
//     Saugroboter, Bewegung und Wasser nur zur Anzeige.
//   - ROLLLADEN (seit 0.10.0, Haus Stufe 2; 01./02.11.: Rolllaeden und Saugroboter bedienen, nicht die Rollladensteuerung):
//     nach Raeumen wie das Licht, je Rollladen [Auf] und [Stopp] auf Tipp, [Zu] nur durch Halten (cover.open_cover,
//     cover.stop_cover, cover.close_cover); je Raum mit mehreren und oben fuer das Haus [Alle auf] und [Alle zu] (Halten).
//   - ROBO (seit 0.10.0): Zustand und Akku, [Start], [Pause], [Zur Station] auf festen Plaetzen (vacuum.start, vacuum.pause,
//     vacuum.return_to_base), die Saugkraft (vacuum.set_fan_speed) und die Raeume aus HAs Raumzuordnung (vacuum.clean_area); seit
//     0.10.1 der Modus (select.select_option am Select des Geraets), und Start, Pause, Zur Station und die Raeume gehen an den
//     Saugroboter mit dem Label "Robo-Befehle", wo es einen gibt.
//   - OFFEN: die offenen Fenster und Tueren mit "seit"; nur Anzeige.
//   - SCHLOSS: alle Schloesser mit ihrem Zustand, seit 0.8.2 alle, die HA fuehrt (26.10.).
//     Ein entriegeltes hat [Verriegeln] (lock.lock, ein Tipp); ein
//     verriegeltes [Aufschließen] (lock.unlock), eines mit Tueroeffner (OPEN) [Öffnen] (lock.open). Aufschliessen und Oeffnen
//     loesen nur auf langes Druecken aus, wie "Türen öffnen" an der Klingel der Zentrale (dashboard587): etwa 1 s halten, der
//     Balken im Knopf fuellt sich; Loslassen vorher, ein Wisch, ein zweiter Finger, ein Abbruch durch den Browser, eine
//     verborgene Seite oder ein Knopf, der unter dem Finger verschwindet, brechen ab; ein Tippen, ein Doppeltipp und Enter tun
//     nichts, und das Loslassen danach loest keinen Klick aus (an der Stelle kann jetzt Verriegeln stehen). "1 s gehalten"
//     misst die echte Zeit des Loslassens (timeStamp), dazu ein Puls, der erst nach einer ruhigen Pause ausloest - so oeffnet
//     ein Tippen auch dann nichts, wenn das Tablett gerade beschaeftigt ist. Ein nicht erreichbares Schloss bekommt keinen
//     Knopf und keinen Befehl: HA wuerde den Aufruf still verwerfen und Erfolg melden (Zentrale, nachgelesen in
//     helpers/service.py).
//   - HEIZUNG: alle Thermostate mit Ist, Soll und was sie tun; Soll -/+ in den Schritten des Thermostats (target_temp_step,
//     zwischen min_temp und max_temp) und die Modi, die es anbietet (climate.set_temperature, climate.set_hvac_mode). Ob es einen
//     Sollwert oder einen Bereich fuehrt, sagt supported_features (Bit 1 bzw. 2) samt den Werten, so wie HAs eigene Ansicht es
//     liest; beim Bereich gehen beide Grenzen hinaus (Zentrale: nur eine Haelfte weist climate.set_temperature ab). Die Tipps auf
//     -/+ sammelt das Popup und schickt eine Sekunde nach dem letzten einen Wert: drei schnelle Tipps sind +1,5 °C in einem
//     Befehl, nicht dreimal +0,5 vom selben alten Wert.
//   - SCHALTER (seit 0.8.5, 27.10.: einschalten per Tipp, ausschalten per Halten):
//     die Schalter mit
//     dem Label "Hausschalter", je mit Zustand und Leistung. Ein ausgeschalteter hat [Einschalten] (switch.turn_on, ein Tipp),
//     ein eingeschalteter [Ausschalten] (switch.turn_off), das nur durch Halten ausloest wie Aufschliessen: ein versehentlicher
//     Tipp schneidet kein laufendes Bild ab. Ein nicht erreichbarer bekommt keinen Knopf. Seit 0.8.6 kommt dieses Popup nur noch
//     bei mehreren Hausschaltern: einen einzelnen schaltet das Feld im Haus-Bild selbst, mit denselben Regeln (27.10.: ein Tipp
//     schaltet ein, Halten schaltet aus).
//   - RECHNER (seit 0.18.38, Konfiguration rechner; Herkunft bei rechnerListe): im Fenster seines Raums steht statt der Zeile
//     seines Hausschalters ein Block. Zustand aus Steckdose und "laeuft": Steckdose aus -> "aus" und [Einschalten] (sein Skript,
//     ohne eines switch.turn_on); laeuft -> "läuft" mit Leistung und seit wann, [Hard-Reset]; Steckdose an, Rechner aus -> "aus",
//     darunter die Steckdose mit Leistung, [Hard-Reset]; Neustart-Skript laeuft -> "startet neu …" ohne Knopf; nicht erreichbar ->
//     kein Knopf. [Hard-Reset] schickt nichts: an seiner Stelle steht die Rueckfrage mit [Abbrechen] und [Ja, neu starten] (mit
//     Sperrzeit und Tippstelle wie beim Wechsel der Tafel, ein Doppeltipp trifft das Ja nicht), erst das Ja startet das
//     Neustart-Skript, nach rueckfrage_ms schliesst sie ohne Befehl. Ausschalten gibt es nicht, auch nicht durch
//     Halten: ein Aus ohne Rueckfrage wuergt ein laufendes Windows ab; die Steckdose schaltet nach dem Herunterfahren Auto-Aus ab.
//     Darunter Auto-Aus als Schalter (ein Tipp: input_boolean.turn_on bzw. turn_off), mit Schwelle und Wartezeit als Text; steht
//     die Automation dazu in HA aus, sagt es ein Satz darunter.
// Gerufen werden nur light.turn_on (seit 0.9.0), light.turn_off, lock.lock, lock.unlock, lock.open, climate.set_temperature,
// climate.set_hvac_mode, switch.turn_on und switch.turn_off, seit 0.10.0 dazu cover.open_cover, cover.stop_cover,
// cover.close_cover, vacuum.start, vacuum.pause, vacuum.return_to_base, vacuum.set_fan_speed, vacuum.clean_area und seit 0.10.1
// select.select_option (der Modus des Saugroboters), seit 0.18.38 script.turn_on (nur Einschalten und Neustart eines Rechners
// aus der Konfiguration) und input_boolean.turn_on/turn_off (sein Auto-Aus), mit der entity_id aus HAs Verzeichnis bzw. der
// Konfiguration. Gelesen wird seit 0.11.0
// foxcore.get_access_log (mit Antwort, ohne Wirkung) fuer "Heute an den Tueren", seit 0.18.69 nach der Uebernahme von Baustein 6
// foxhome.get_access_log (Domain aus dienste, nur foxcore oder foxhome). Ob ein Befehl passt, entscheidet der Tipp (beim Halten sein Ende) am Zustand von jetzt.
const HAUS_ARTEN = { licht: ["Licht", "licht"], offen: ["Fenster und Türen", "fenster"], schloss: ["Schlösser", "schloss"], heizung: ["Heizung", "flamme"],
  schalter: ["Schalter", "steckdose"], rollladen: ["Rollläden", "rollladen"], robo: ["Saugroboter", "robo"], kamera: ["Kameras", "kamera"],
  drucker: ["3D-Drucker", "drucker"] };
// "Heizen und Kuehlen" faellt weg, wo das Thermostat auch "Automatik" kann (seit 0.18.60, wie modi_aus der Zentrale, dort seit 30.08.:
// Heizen+Kuehlen ist dasselbe wie Automatik). Steht es gerade darin, bleibt der Knopf, sonst waere
// kein Modus markiert.
export function sichtbareModi(modi, jetzt) {
  const liste = Array.isArray(modi) ? modi : [];
  return liste.filter((m) => !(m === "heat_cool" && liste.includes("auto") && m !== jetzt));
}
const MODUS_WORTE = { heat: "Heizen", cool: "Kühlen", heat_cool: "Heizen und Kühlen", auto: "Automatik", off: "Aus", dry: "Trocknen", fan_only: "Lüften" };
// Welche Knoepfe ein Schloss in welchem Zustand bekommt. Was gerade laeuft ("verriegelt gerade", "öffnet"), nicht erreichbar
// oder unbekannt ist, bekommt keinen; ein klemmendes darf es in beide Richtungen noch einmal versuchen.
const VERRIEGELBAR = new Set(["unlocked", "open", "jammed"]);
const AUFSCHLIESSBAR = new Set(["locked", "jammed"]);
const OEFFENBAR = new Set(["locked", "unlocked"]);
const HALTEN_WORTE = { unlock: "Aufschließen", open: "Öffnen", turn_off: "Ausschalten", close_cover: "Zu" };
// Schloss-Ereignisse (seit 0.11.0): das Wort zum neuen Zustand; Kamerabilder alle zehn Sekunden neu.
const SCHLOSS_EREIGNIS = { locked: "verriegelt", unlocked: "entriegelt", open: "geöffnet", jammed: "klemmt" };
const KAMERA_TAKT_MS = 10000;
// Das Livebild im Fenster Kameras (seit 0.11.2, 03.11.: vorher ruckelte das Bild der Tuerkamera, die Gartenkamera fehlte):
// der Baustein webrtc-camera (AlexxIT WebRTC), wie ihn die Zentrale fuer Haustuer und Garten nimmt, mit der Kamera als entity,
// stumm und mit ihrer Bedienleiste. intersection 0, sonst trennt er unter 75 % Sichtbarkeit und verbindet neu (am Klingel-Tablett
// am 27.09. gemessen). Die Argus liefert seit 06.10. kein Standbild mehr (Frigate verarbeitet sie nicht), ihr Strom laeuft aber:
// die Zentrale zeigt ihn. Ohne den Baustein Standbilder wie bis 0.11.1.
const LIVE_ELEMENT = "webrtc-camera";
const LIVE_STIL = ":host{display:block;height:100%} ha-card{height:100%;border-radius:0;border:none;box-shadow:none;background:#0A0D12} "
  + ".player{background:#0A0D12} video{object-fit:cover} .mode{display:none}";
export const liveKonfig = (id) => ({ type: "custom:webrtc-camera", entity: id, mode: "webrtc,mse", muted: true, ui: true, digital_ptz: false,
  intersection: 0, style: LIVE_STIL });
const liveMoeglich = () => typeof customElements !== "undefined" && Boolean(customElements.get(LIVE_ELEMENT));
// Rolllaeden (seit 0.10.0): was einer kann (supported_features: OPEN 1, CLOSE 2, STOP 8) und wie er gerade faehrt.
const ROLL_AUF = 1, ROLL_ZU = 2, ROLL_STOPP = 8;
const ROLL_FAEHRT = { opening: "fährt auf", closing: "fährt zu" };
// Saugroboter (seit 0.10.0): START 8192, PAUSE 4, RETURN_HOME 16, FAN_SPEED 32 (VacuumEntityFeature); die Worte der Saugkraft
// wie in der Zentrale, unbekannte Stufen mit ihrem Namen aus HA.
const ROBO_START = 8192, ROBO_PAUSE = 4, ROBO_HEIM = 16, ROBO_KRAFT = 32;
// Eine fehlgeschlagene Lesung der Raumzuordnung gilt eine Minute, nicht zehn wie die Verlaeufe.
const ROBO_RAEUME_NEU_MS = 60000;
const KRAFT_WORTE = { quiet: "Leise", normal: "Standard", standard: "Standard", max: "Stark", max_plus: "Turbo" };
// Unter dem Raum sagt "Rollladen" nichts mehr (seit 0.10.0): der Name ohne das Wort und ohne den Raum vorn, so bleiben die
// Rolllaeden eines Raums auch in schmalen Karten zu unterscheiden ("Links", "Rechts", "Balkon"); bleibt nichts, heisst er Rollladen.
const ROLL_WORT = /\b(roll+aden|rollo)\b/gi;
function rollName(name, raum) {
  let n = String(name || "").replace(ROLL_WORT, " ").replace(/\s+/g, " ").trim();
  const r = String(raum || "").trim();
  if (r && (n.toLowerCase() === r.toLowerCase() || n.toLowerCase().startsWith(`${r.toLowerCase()} `))) n = n.slice(r.length).trim();
  return n || "Rollladen";
}
// Auf der Kachel Raum (seit 0.18.60) heisst ein Rollladen "Rollladen"; hat der Raum mehrere, steht sein Name aus dem Fenster dahinter
// ("Rollladen Balkon"), sonst stuende zweimal dasselbe da (26.11.).
function rollKachel(name, raum, anzahl) {
  if (anzahl < 2) return "Rollladen";
  const n = rollName(name, raum);
  return n === "Rollladen" ? n : `Rollladen ${n}`;
}
const kraftWort = (k) => KRAFT_WORTE[k] || `${String(k).charAt(0).toUpperCase()}${String(k).slice(1).replace(/_/g, " ")}`;
// Der Puls des Haltens, die groesste Luecke, die noch als "Seite frei" gilt, und der Wisch, der abbricht (Zentrale: PULS_MS,
// STAU_MS, WISCH_PX).
const HALTEN_PULS_MS = 25, HALTEN_STAU_MS = 80, HALTEN_WISCH_PX = 12, HALTEN_KLICK_MS = 600;

// "seit" in Ortszeit: heute nur die Uhrzeit, sonst mit dem Tag ("Sa 24.10. 20:30").
function seitText(zone, wert, jetzt) {
  return ortsdatum(zone, new Date(ms(wert))) === ortsdatum(zone, jetzt) ? zeitText(zone, wert, false) : zeitText(zone, wert);
}

class FoxhomeHausPopup extends mitHalten(FoxhomePopup) {
  static get NAME() {
    return "foxhome-haus-popup";
  }

  constructor() {
    super();
    this._wuensche = {};
  }

  connectedCallback() {
    const neu = !this.shadowRoot;
    super.connectedCallback();
    if (neu) this._haltAnmelden(this.shadowRoot);
  }

  disconnectedCallback() {
    this._haltAbmelden();
    this._live = {};
    super.disconnectedCallback();
  }

  _klick(e) {
    if (this._klickGeschluckt()) return;
    super._klick(e);
  }

  _zeichnen() {
    super._zeichnen();
    this._liveEinsetzen();
    this._haltPruefen();
  }

  // Die Livebilder im Fenster Kameras (seit 0.11.2): je Platz (data-live) ein Baustein, einmal gebaut und danach nur noch mit hass
  // versorgt. Das Neuzeichnen laesst ihn stehen (data-eigen), sonst verbaende er neu. Ein Platz, den es nicht mehr gibt, nimmt
  // seinen Baustein mit; Schliessen nimmt alle mit, dann endet der Strom. Seit 0.18.61 mit eigener Konfiguration fuer die Spalte Haustuer.
  _liveEinsetzen(konfig = liveKonfig) {
    if (!this.isConnected) return;
    const alt = this._live || {};
    this._live = {};
    for (const p of this.shadowRoot ? this.shadowRoot.querySelectorAll("[data-live]") : []) {
      const id = p.getAttribute("data-live");
      let el = alt[id];
      if (!el) {
        el = document.createElement(LIVE_ELEMENT);
        try {
          el.setConfig(konfig(id));
        } catch (f) {
          p.innerHTML = `<div class="pkeinbild">kein Livebild</div>`;
          continue;
        }
      }
      el.hass = this._hass;
      if (p.firstElementChild !== el) p.replaceChildren(el);
      this._live[id] = el;
    }
    for (const [id, el] of Object.entries(alt)) if (!this._live[id]) el.remove();
  }

  // Gehalten: der Befehl geht hinaus, wenn er am Zustand von jetzt passt; ein nicht erreichbares Schloss bekommt keinen. Beim
  // Ausschalten (seit 0.8.5) steht in h.schloss der Schalter: nur ein Hausschalter, der an ist.
  _haltEnde(h) {
    this._halt = null;
    this._haltRaeumen(h);
    if (h.befehl === "close_cover") {
      this._rollZu(h.schloss);
      return;
    }
    if (h.befehl === "turn_off") {
      const x = schalterMitGeraeten(this._hass, this._karte && this._karte._config).find((y) => y.id === h.schloss);
      if (x && rechnerZu(this._karte && this._karte._config, x.id)) {
        this._hinweisSetzen(`${x.name}: Ausschalten gibt es hier nicht – den Rechner selbst herunterfahren`);
        return;
      }
      if (!x || x.zustand !== "on") {
        this._hinweisSetzen(x ? `${x.name}: ${schalterWort(x)} – Ausschalten nicht gesendet` : "Diesen Schalter meldet HA nicht.");
        return;
      }
      this._rufen("switch", "turn_off", { entity_id: x.id }, { merken: x.id });
      return;
    }
    const s = alleSchloesser(this._hass).find((x) => x.id === h.schloss);
    const passt = Boolean(s) && (h.befehl === "unlock" ? AUFSCHLIESSBAR.has(s.zustand) : h.befehl === "open" && s.oeffnen && OEFFENBAR.has(s.zustand));
    if (!passt) {
      this._hinweisSetzen(s ? `${s.name}: ${SCHLOSS_ZUSTAND[s.zustand] || s.zustand || STRICH} – ${HALTEN_WORTE[h.befehl] || h.befehl} nicht gesendet` : "Dieses Schloss meldet HA nicht.");
      return;
    }
    this._rufen("lock", h.befehl, { entity_id: s.id }, { merken: s.id });
  }

  // Das Haus, wie die Haus-Karte es liest (hausRaeume): je Raum, was dort leuchtet, offen steht, schliesst und heizt. Jeder
  // Eintrag traegt Name und Bereich seines Raums (raum, raumId).
  _haus() {
    const raeume = hausRaeume(this._hass).flatMap((f) => f.raeume);
    const je = (feld) => raeume.flatMap((r) => r[feld].map((x) => ({ raum: r.name, raumId: r.id, ...x })));
    return { raeume, lichter: je("lichter"), oeffnungen: je("oeffnungen"), schloesser: alleSchloesser(this._hass), heizungen: je("heizungen"),
      rolllaeden: je("rolllaeden"), robos: je("robos"), luefter: je("luefter"), schalter: bildSchalter(this._hass) };
  }

  _teile() {
    const haus = this._haus();
    if (this._art === "raum") {
      const r = haus.raeume.find((x) => x.id === this._raum);
      const name = r ? r.name : "Raum";
      const { unter, inhalt } = r ? this._raumHtml(r, haus) : { unter: "", inhalt: `<div class="phinweis leise">Diesen Raum meldet HA nicht.</div>` };
      return { teil: "haus", name, unter, label: name, symbol: "haus", chip: null, inhalt, breit: false };
    }
    // Seit 0.18.53 ein einzelnes Geraet aus der Kachel Raum (Office): nur seine Steuerung, mit dem Raum im Untertitel.
    if (this._art === "einzeln") {
      const { art, id } = this._einzeln || {};
      const leer = '<div class="phinweis leise">Dieses Gerät meldet HA nicht.</div>';
      if (art === "heizung") {
        const h = haus.heizungen.find((x) => x.id === id);
        return { teil: "haus", name: "Heizung", unter: h ? h.raum : "", label: "Heizung", symbol: "flamme", chip: null,
          inhalt: h ? `<div class="pliste zeilen">${this._thermostatHtml(h)}</div>` : leer, breit: true };
      }
      if (art === "rollladen") {
        const x = haus.rolllaeden.find((y) => y.id === id);
        const halten = x && x.merkmale & ROLL_ZU && !rollladenZu(x);
        const titel = x ? rollKachel(x.name, x.raum, haus.rolllaeden.filter((y) => y.raumId === x.raumId).length) : "Rollladen";
        return { teil: "haus", name: titel, unter: x ? x.raum : "", label: titel, symbol: "rollladen", chip: null,
          inhalt: x ? `<div class="pliste zeilen">${this._rollladenZeile(x, x.raum)}</div>${halten ? '<div class="phinweis leise">Zu: den Knopf gedrückt halten, bis er voll ist.</div>' : ""}` : leer, breit: false };
      }
      if (art === "schloss") {
        const s = haus.schloesser.find((y) => y.id === id);
        const c = raumSchloesser(this._karte && this._karte._config, this._hass).find((y) => y.id === id);
        const titel = c ? c.name : s ? s.name : "Schloss";
        const halten = s && (AUFSCHLIESSBAR.has(s.zustand) || (s.oeffnen && OEFFENBAR.has(s.zustand)));
        return { teil: "haus", name: titel, unter: c ? c.wert : s ? s.raum || "" : "", label: titel, symbol: "schloss", chip: null,
          inhalt: s ? `<div class="pliste zeilen">${this._schlossZeile({ ...s, name: titel }, false)}</div>${halten ? '<div class="phinweis leise">Aufschließen und Öffnen: den Knopf gedrückt halten, bis er voll ist.</div>' : ""}` : leer,
          breit: false };
      }
      if (art === "luefter") {
        const l = haus.luefter.find((y) => y.id === id);
        return { teil: "haus", name: "Lüfter", unter: l ? l.raum : "", label: "Lüfter", symbol: "luefter", chip: null,
          inhalt: l ? `<div class="pliste zeilen">${this._luefterHtml(l)}</div>` : leer, breit: false };
      }
      const rc = art === "rechner" ? rechnerZu(this._karte && this._karte._config, id) : null;
      const x = rc ? schalterMitGeraeten(this._hass, this._karte && this._karte._config).find((y) => y.id === id) || null : null;
      return { teil: "haus", name: rc ? rc.name || (x && x.name) || "Rechner" : "Gerät", unter: x ? x.raum || "" : "", label: "Rechner", symbol: "rechner", chip: null,
        inhalt: rc && x ? `<div class="pliste zeilen">${this._rechnerHtml(rc, x)}</div>` : leer, breit: false };
    }
    // Ein einziger Hausschalter gibt dem Popup seinen Namen und sein Symbol ("Fernseher"), wie dem Feld im Bild.
    const einer = this._art === "schalter" && haus.schalter.length === 1 ? haus.schalter[0] : null;
    const [titel, symbol] = einer ? [einer.name, einer.symbol] : HAUS_ARTEN[this._art] || HAUS_ARTEN.licht;
    const { unter, inhalt } = this._art === "offen" ? this._offenHtml(haus.oeffnungen) : this._art === "schloss" ? this._schlossHtml(haus.schloesser)
      : this._art === "heizung" ? this._heizungHtml(haus.heizungen) : this._art === "schalter" ? this._schalterHtml(haus.schalter)
        : this._art === "rollladen" ? this._rollladenHtml(haus) : this._art === "robo" ? this._roboHtml(haus.robos)
          : this._art === "kamera" ? this._kameraHtml() : this._art === "drucker" ? this._druckerHtml() : this._lichtHtml(haus);
    // Heizung und Licht bekommen ein breiteres Fenster: dort stehen Raum, Soll und Modi bzw. die Raeume nebeneinander, wo Platz ist;
    // die Rolllaeden wie das Licht, der Saugroboter wie die Heizung (seit 0.10.0).
    return { teil: "haus", name: titel, unter, label: titel, symbol, chip: null, inhalt,
      breit: ["licht", "rollladen", "kamera"].includes(this._art) ? "sehr" : ["heizung", "robo", "drucker"].includes(this._art) };
  }

  _aktion(aktion, wert, ziel) {
    const [id, teil, richtung] = wert.split("|");
    if (aktion === "licht") this._lichtSchalten(id);
    else if (aktion === "licht_raum") this._lichtRaum(id);
    else if (aktion === "licht_alles") this._lichtAlles();
    else if (aktion === "verriegeln") this._verriegeln(id);
    else if (aktion === "soll") this._soll(id, teil, Number(richtung));
    else if (aktion === "modus") this._modus(id, teil);
    else if (aktion === "einschalten") this._einschalten(id);
    else if (aktion === "pc_ein") this._pcEin(id);
    else if (aktion === "pc_frage") this._pcFragen(id, ziel);
    else if (aktion === "pc_nein") this._pcFrageZu();
    else if (aktion === "pc_ja") this._pcNeustart(id);
    else if (aktion === "pc_auto") this._pcAuto(id);
    else if (aktion === "roll_auf") this._rollAuf(wert);
    else if (aktion === "roll_stopp") this._rollStopp(wert);
    else if (aktion === "robo") this._robo(id, teil);
    else if (aktion === "robo_kraft") this._roboKraft(id, teil);
    else if (aktion === "robo_raum") this._roboRaumWaehlen(id, teil);
    else if (aktion === "robo_raeume") this._roboRaeumeSaugen(id);
    else if (aktion === "robo_modus") this._roboModusSetzen(id, teil);
    else if (aktion === "luefter_modus") this._luefterModusSetzen(id, teil);
  }

  // Der Modus des Luefters auf Tipp (seit 0.18.60): select_option an seiner Auswahl (input_select oder select, die Domaene aus der Kennung),
  // nur eine Option, die sie fuehrt, nie die, die gilt, nie wenn sie nicht erreichbar ist (wie die Zentrale).
  _luefterModusSetzen(id, option) {
    const l = this._haus().luefter.find((y) => y.id === id);
    if (!l || !l.da || !l.optionen.includes(option) || l.wert === option || !["input_select", "select"].includes(l.art)) return;
    this._rufen(l.art, "select_option", { entity_id: l.id, option }, { merken: `${l.id}|modus` });
  }

  // Die Rolllaeden hinter einem Knopf (seit 0.10.0): einer (seine entity_id), die eines Raums (raum:<id>) oder alle.
  _rollZiele(wert) {
    const alle = this._haus().rolllaeden;
    return wert === "alle" ? alle : wert.startsWith("raum:") ? alle.filter((x) => x.raumId === wert.slice(5)) : alle.filter((x) => x.id === wert);
  }

  // Auf auf Tipp, am Zustand von jetzt: die Rolllaeden dahinter, die es koennen und nicht schon ganz offen sind, in einem Aufruf.
  _rollAuf(wert) {
    const ziele = this._rollZiele(wert).filter((x) => x.merkmale & ROLL_AUF && !(x.position === 100 && !ROLL_FAEHRT[x.zustand]));
    if (!ziele.length) {
      this._hinweisSetzen("schon offen – Auf nicht gesendet");
      return;
    }
    this._rufen("cover", "open_cover", { entity_id: ziele.length === 1 ? ziele[0].id : ziele.map((x) => x.id) }, { merken: wert.includes(".") ? wert : `auf:${wert}` });
  }

  _rollStopp(id) {
    const x = this._rollZiele(id)[0];
    if (!x || !(x.merkmale & ROLL_STOPP)) return;
    this._rufen("cover", "stop_cover", { entity_id: x.id }, { merken: x.id });
  }

  // Zu nur durch Halten (seit 0.10.0: auf Terrasse und Balkon kann jemand stehen): die Rolllaeden dahinter, die es koennen
  // und nicht schon zu sind, in einem Aufruf.
  _rollZu(wert) {
    const ziele = this._rollZiele(wert).filter((x) => x.merkmale & ROLL_ZU && !(rollladenZu(x) && !ROLL_FAEHRT[x.zustand]));
    if (!ziele.length) {
      this._hinweisSetzen("schon zu – Zu nicht gesendet");
      return;
    }
    this._rufen("cover", "close_cover", { entity_id: ziele.length === 1 ? ziele[0].id : ziele.map((x) => x.id) }, { merken: wert.includes(".") ? wert : `zu:${wert}` });
  }

  _roboVon(id) {
    return this._haus().robos.find((x) => x.id === id) || null;
  }

  // Was der Saugroboter jetzt darf (seit 0.10.0): Start, wenn er nicht saugt; Pause beim Saugen und Zurueckfahren; Zur Station,
  // wenn er nicht angedockt und nicht schon auf dem Weg ist; je nur, wenn er es laut supported_features kann.
  _roboDarf(x, was) {
    const weg = x ? roboBefehlsweg(this._hass, x) : null;
    if (!x || FEHLT.has(String(x.zustand)) || FEHLT.has(String(weg.zustand))) return false;
    if (was === "start") return Boolean(weg.merkmale & ROBO_START) && x.zustand !== "cleaning";
    if (was === "pause") return Boolean(weg.merkmale & ROBO_PAUSE) && ["cleaning", "returning"].includes(x.zustand);
    if (was === "heim") return Boolean(weg.merkmale & ROBO_HEIM) && !["docked", "returning"].includes(x.zustand);
    return false;
  }

  _robo(id, was) {
    const x = this._roboVon(id);
    if (!this._roboDarf(x, was)) {
      this._hinweisSetzen(x ? `${x.name}: ${ROBO_WORTE[x.zustand] || x.zustand} – nicht gesendet` : "Diesen Saugroboter meldet HA nicht.");
      return;
    }
    const weg = roboBefehlsweg(this._hass, x);
    this._rufen("vacuum", { start: "start", pause: "pause", heim: "return_to_base" }[was], { entity_id: weg.id }, { merken: `${id}|${was}` });
  }

  _roboKraft(id, kraft) {
    const x = this._roboVon(id);
    if (!x || !(x.merkmale & ROBO_KRAFT) || !x.kraefte.includes(kraft) || x.kraft === kraft) return;
    this._rufen("vacuum", "set_fan_speed", { entity_id: id, fan_speed: kraft }, { merken: `${id}|kraft` });
  }

  // Die Raeume, die HA dem Saugroboter zuordnet (seine Einstellungen in HA, options.vacuum.area_mapping, gelesen ueber
  // config/entity_registry/get), mit den Namen der Bereiche. Ohne Zuordnung oder ohne Lesung gibt es keine Raumwahl.
  _roboRaeume(x) {
    const weg = roboBefehlsweg(this._hass, x);
    const schluessel = `robo_raeume:${weg.id}`, anfrage = { type: "config/entity_registry/get", entity_id: weg.id };
    let v = this._karte._verlauf(schluessel, anfrage);
    if (v.fehler && Date.now() - v.zeit > ROBO_RAEUME_NEU_MS && this._karte._verlaeufe_) {
      delete this._karte._verlaeufe_[schluessel];
      v = this._karte._verlauf(schluessel, anfrage);
    }
    const zuordnung = (((v.daten || {}).options || {}).vacuum || {}).area_mapping || {};
    const bereiche = (this._hass && this._hass.areas) || {};
    return { laedt: Boolean(v.laeuft && !v.daten), fehler: Boolean(v.fehler), raeume: Object.keys(zuordnung).filter((id) => Array.isArray(zuordnung[id]) && zuordnung[id].length)
      .map((id) => ({ id, name: (bereiche[id] && bereiche[id].name) || id })).sort((a, b) => a.name.localeCompare(b.name, "de")) };
  }

  // Der Modus auf Tipp (seit 0.10.1): select.select_option am Select des Geraets, nur eine seiner Optionen und nicht die, die gilt.
  _roboModusSetzen(id, option) {
    const x = this._roboVon(id);
    const modus = x ? roboModus(this._hass, x.geraet) : null;
    if (!modus || !modus.da || !modus.optionen.includes(option) || modus.wert === option) return;
    this._rufen("select", "select_option", { entity_id: modus.id, option }, { merken: `${id}|modus` });
  }

  _roboRaumWaehlen(id, raum) {
    this._roboWahl = this._roboWahl || {};
    const wahl = new Set(this._roboWahl[id] || []);
    if (wahl.has(raum)) wahl.delete(raum);
    else wahl.add(raum);
    this._roboWahl[id] = wahl;
    this._zeichnen();
  }

  // Die gewaehlten Raeume in einem Aufruf (vacuum.clean_area mit den Bereichen aus HAs Raumzuordnung, wie das Skript "Raum" der
  // Zentrale); danach ist die Wahl leer.
  _roboRaeumeSaugen(id) {
    const x = this._roboVon(id);
    const bekannt = new Set(x ? this._roboRaeume(x).raeume.map((a) => a.id) : []);
    const raeume = [...((this._roboWahl || {})[id] || [])].filter((a) => bekannt.has(a));
    if (!raeume.length || !this._roboDarf(x, "start")) {
      this._hinweisSetzen(raeume.length ? `${x.name}: ${ROBO_WORTE[x.zustand] || x.zustand} – nicht gesendet` : "erst einen Raum antippen");
      return;
    }
    const weg = roboBefehlsweg(this._hass, x);
    this._rufen("vacuum", "clean_area", { entity_id: weg.id, cleaning_area_id: raeume }, { merken: `${id}|raeume` }).then((r) => {
      if (r.ok && this._roboWahl) delete this._roboWahl[id];
      this._zeichnen();
    });
  }

  // Einschalten auf Tipp, am Zustand von jetzt: nur ein Hausschalter, der aus ist.
  _einschalten(id) {
    const x = schalterMitGeraeten(this._hass, this._karte && this._karte._config).find((y) => y.id === id);
    if (!x || x.zustand !== "off") {
      this._hinweisSetzen(x ? `${x.name}: ${schalterWort(x)} – nichts einzuschalten` : "Diesen Schalter meldet HA nicht.");
      return;
    }
    this._rufen("switch", "turn_on", { entity_id: id }, { merken: id });
  }

  // Ein Licht, wie es gerade gilt: nach einem Tipp gleich so, wie es werden soll, bis HA es meldet (hoechstens 5 s).
  _lichtAn(l) {
    const w = this._lichtWunsch && this._lichtWunsch[l.id];
    if (!w) return l.an;
    if (w.an === l.an || Date.now() > w.bis) {
      delete this._lichtWunsch[l.id];
      return l.an;
    }
    return w.an;
  }

  // Ein Tipp auf ein Licht schaltet es um (seit 0.9.0 auch an, 01.11.): aus ->
  // light.turn_on, an -> light.turn_off, am Zustand von jetzt samt dem Wunsch des letzten Tipps. Ein zweiter Tipp aufs selbe
  // Licht binnen der Sperrzeit geht ins Leere: ein Doppeltipp schaltet nicht hin und gleich zurueck.
  _lichtSchalten(id) {
    const l = this._haus().lichter.find((x) => x.id === id);
    if (!l) {
      this._hinweisSetzen("Dieses Licht meldet HA nicht.");
      return;
    }
    if (Date.now() < ((this._lichtSperre || {})[id] || 0)) return;
    this._lichtSenden([l], !this._lichtAn(l), id);
  }

  // Ein Aufruf fuer alle genannten Lichter. Der Wunsch steht sofort da; lehnt HA ab, faellt er weg.
  _lichtSenden(lichter, an, merken) {
    const ids = lichter.map((l) => l.id);
    if (!ids.length) return;
    this._lichtWunsch = this._lichtWunsch || {};
    this._lichtSperre = this._lichtSperre || {};
    const jetzt = Date.now();
    for (const id of ids) {
      this._lichtWunsch[id] = { an, bis: jetzt + 5000 };
      this._lichtSperre[id] = jetzt + POPUP_ZEITEN.sperre_ms;
    }
    this._uhr("lichtwunsch", 5020, () => this._zeichnen());
    this._rufen("light", an ? "turn_on" : "turn_off", { entity_id: ids.length === 1 ? ids[0] : ids }, { merken }).then((r) => {
      if (!r.ok) for (const id of ids) delete this._lichtWunsch[id];
      this._zeichnen();
    });
  }

  // "Alle" eines Raums wie in der Zentrale: ist dort ein Licht an, gehen die aus, die an sind; sonst gehen alle an.
  _lichtRaum(raumId) {
    const im = this._haus().lichter.filter((l) => l.raumId === raumId);
    const an = im.filter((l) => this._lichtAn(l));
    this._lichtSenden(an.length ? an : im, !an.length, `raum:${raumId}`);
  }

  // "Alles aus" wie in der Zentrale: jedes Licht, das an ist, in einem Aufruf.
  _lichtAlles() {
    this._lichtSenden(this._haus().lichter.filter((l) => this._lichtAn(l)), false, "alles");
  }

  _verriegeln(id) {
    const s = alleSchloesser(this._hass).find((x) => x.id === id);
    if (!s || !VERRIEGELBAR.has(s.zustand)) {
      this._hinweisSetzen(s ? `${s.name}: ${SCHLOSS_ZUSTAND[s.zustand] || s.zustand || STRICH} – nichts zu verriegeln` : "Dieses Schloss meldet HA nicht.");
      return;
    }
    this._rufen("lock", "lock", { entity_id: id }, { merken: id });
  }

  _modus(id, modus) {
    const h = this._haus().heizungen.find((x) => x.id === id);
    // Nur ein Modus, den das Thermostat anbietet, und nur, wenn er nicht schon gilt.
    if (!h || !h.modi.includes(modus) || h.modus === modus) return;
    this._rufen("climate", "set_hvac_mode", { entity_id: id, hvac_mode: modus }, { merken: id });
  }

  // Soll -/+: der Tipp verstellt den Wunsch im Popup (sofort zu sehen); eine Sekunde nach dem letzten Tipp geht er als ein Aufruf
  // hinaus. Der Wert bleibt im Schritt des Thermostats und zwischen seinen Grenzen, die untere Grenze eines Bereichs nie ueber
  // der oberen.
  _soll(id, teil, richtung) {
    const h = this._haus().heizungen.find((x) => x.id === id);
    if (!h || !["temperature", "low", "high"].includes(teil) || ![1, -1].includes(richtung)) return;
    const schritt = h.schritt > 0 ? h.schritt : 0.5;
    const w = this._wunsch(h) || {};
    const tief = w.low ?? h.unten, hoch = w.high ?? h.oben;
    const alt = teil === "temperature" ? w.temperature ?? h.soll : teil === "low" ? tief : hoch;
    if (alt === null || alt === undefined) return;
    let neu = Math.round((alt + richtung * schritt) / schritt) * schritt;
    neu = Math.min(h.max ?? Infinity, Math.max(h.min ?? -Infinity, neu));
    if (teil === "low" && hoch !== null) neu = Math.min(neu, hoch);
    if (teil === "high" && tief !== null) neu = Math.max(neu, tief);
    this._wuensche[id] = { ...w, [teil]: Math.round(neu * 10) / 10, gesendet: false };
    this._uhr(`soll_${id}`, POPUP_ZEITEN.soll_ms, () => this._sollSenden(id));
    this._zeichnen();
  }

  _sollSenden(id) {
    const h = this._haus().heizungen.find((x) => x.id === id);
    const w = this._wuensche[id];
    if (!h || !w) return;
    const daten = { entity_id: id };
    if (w.temperature !== undefined) daten.temperature = w.temperature;
    else {
      daten.target_temp_low = w.low ?? h.unten;
      daten.target_temp_high = w.high ?? h.oben;
    }
    Object.assign(w, { gesendet: true, bis: Date.now() + 10000 });
    this._rufen("climate", "set_temperature", daten, { merken: id }).then((r) => {
      if (!r.ok && this._wuensche[id] === w) delete this._wuensche[id];
      this._zeichnen();
    });
  }

  // Der Wunsch eines Thermostats, solange er gilt: bis er gesendet ist und HA ihn meldet, hoechstens 10 s danach.
  _wunsch(h) {
    const w = this._wuensche[h.id];
    if (!w) return null;
    if (w.gesendet) {
      const da = (w.temperature === undefined || w.temperature === h.soll) && (w.low === undefined || w.low === h.unten) && (w.high === undefined || w.high === h.oben);
      if (da || Date.now() > w.bis) {
        delete this._wuensche[h.id];
        return null;
      }
    }
    return w;
  }

  // Ein Licht als Schalter wie in der Zentrale: Symbol, Name, an (mit Helligkeit) oder aus, rechts der Schieber.
  _lichtZeile(l) {
    const an = this._lichtAn(l);
    const hell = an && l.an ? l.hell : null;
    return `<button type="button" class="plicht${an ? " an" : ""}${this._sendet === l.id ? " sendet" : ""}" data-aktion="licht" data-wert="${schutz(l.id)}"
      data-licht="${schutz(l.id)}" aria-pressed="${an}" aria-label="${schutz(`${l.raum} ${l.name} ${an ? "ausschalten" : "einschalten"}`)}">${ic("licht", an ? "leuchtet" : "")}
      <span><b>${schutz(l.name)}</b><small>${an ? (hell !== null ? `an · ${hell} %` : "an") : "aus"}</small></span><i class="pschalter" aria-hidden="true"></i></button>`;
  }

  // Alle Lichter nach Raeumen wie in der Zentrale (seit 0.9.0; vorher nur die, die an waren, mit "Aus"): je Raum eine Karte mit
  // "Alle an"/"Alle aus", oben "Alles aus", solange eines an ist.
  _lichtHtml(haus) {
    const an = haus.lichter.filter((l) => this._lichtAn(l)).length;
    const karten = haus.raeume.filter((r) => r.lichter.length).map((r) => {
      const lichter = haus.lichter.filter((l) => l.raumId === r.id);
      const imAn = lichter.filter((l) => this._lichtAn(l)).length;
      const alle = lichter.length > 1 ? `<button type="button" class="pknopf zweit klein${this._sendet === `raum:${r.id}` ? " sendet" : ""}" data-aktion="licht_raum"
        data-wert="${schutz(r.id)}" aria-label="${schutz(`${r.name}: alle ${imAn ? "aus" : "an"}`)}">Alle ${imAn ? "aus" : "an"}</button>` : "";
      return `<section class="praum${imAn ? " an" : ""}" data-raum="${schutz(r.id)}"><header>${ic("haus")}<b>${schutz(r.name)}</b>
        <span class="pzaehler"><b>${imAn}</b> / ${lichter.length} an</span>${alle}</header><div class="pzeilen2">${lichter.map((l) => this._lichtZeile(l)).join("")}</div></section>`;
    }).join("");
    const alles = an ? `<div class="preihe"><button type="button" class="pknopf${this._sendet === "alles" ? " sendet" : ""}" data-aktion="licht_alles"
      aria-label="Alle Lichter ausschalten">${ic("licht")}Alles aus</button></div>` : "";
    const inhalt = haus.lichter.length ? `${alles}<div class="praeume">${karten}</div>` : `<div class="phinweis leise">HA meldet kein Licht.</div>`;
    return { unter: `${an ? `${an} an` : "alle aus"} · ${haus.lichter.length} gesamt`, inhalt };
  }

  // Ein Raum (seit 0.9.0): Lichter und Hausschalter zum Schalten, Heizung und Schloesser mit ihren Knoepfen wie in ihren eigenen
  // Fenstern, seit 0.10.0 auch die Rolllaeden; Fenster und Tueren, Bewegung und Wasser zum Ansehen. Den Saugroboter zeigt seit 0.18.6
  // nur sein eigenes Fenster (05.11.).
  _raumHtml(r, haus) {
    const lichter = haus.lichter.filter((l) => l.raumId === r.id);
    const cfgR = (this._karte && this._karte._config) || {};
    const extraR = Array.isArray(cfgR.geraete) && (cfgR.raum === r.id || cfgR.raum === r.name) ? cfgR.geraete : [];
    const schalter = schalterMitGeraeten(this._hass, cfgR).filter((x) => x.raumId === r.id || extraR.includes(x.id));
    const rechner = (x) => rechnerZu(this._karte && this._karte._config, x.id);
    const heizungen = haus.heizungen.filter((h) => h.raumId === r.id);
    const schloesser = haus.schloesser.filter((s) => r.schloesser.some((x) => x.id === s.id));
    const anzeige = [
      ...r.oeffnungen.map((o) => `<div class="pzeile2${o.offen ? " rot" : ""}" data-offen="${schutz(o.id)}">${ic(o.art === "window" ? "fenster" : "tuer", o.offen ? "offen" : "")}
        <div><b>${schutz(o.name)}</b></div><span class="pwort">${o.da ? (o.offen ? "offen" : "zu") : STRICH}</span></div>`),
      r.bewegung.length ? `<div class="pzeile2">${ic("bewegung")}<div><b>Bewegung</b></div><span class="pwort">gerade</span></div>` : "",
      r.wasser.length ? `<div class="pzeile2 rot">${ic("tropfen", "offen")}<div><b>Wasser</b><small>${schutz(r.wasser.join(", "))}</small></div><span class="pwort">gemeldet</span></div>` : "",
    ].join("");
    // Der Hinweis nennt nur, was in diesem Raum gerade gehalten werden muss.
    const halten = [schalter.some((x) => x.zustand === "on" && !rechner(x)) ? "Ausschalten" : "",
      schloesser.some((s) => AUFSCHLIESSBAR.has(s.zustand) || (s.oeffnen && OEFFENBAR.has(s.zustand))) ? "Aufschließen und Öffnen" : ""].filter(Boolean).join(", ");
    const rollZu = r.rolllaeden.some((x) => x.merkmale & ROLL_ZU && !rollladenZu(x)) ? "Zu" : "";
    const teile = [
      lichter.length ? `<div class="pzeilen2">${lichter.map((l) => this._lichtZeile(l)).join("")}</div>` : "",
      schalter.length ? `<div class="pliste zeilen">${schalter.map((x) => (rechner(x) ? this._rechnerHtml(rechner(x), x) : this._schalterZeile(x, false))).join("")}</div>` : "",
      heizungen.length ? `<div class="pliste zeilen">${heizungen.map((h) => this._thermostatHtml(h)).join("")}</div>` : "",
      r.luefter.length ? `<div class="pliste zeilen">${r.luefter.map((l) => this._luefterHtml(l)).join("")}</div>` : "",
      schloesser.length ? `<div class="pliste zeilen">${schloesser.map((s) => this._schlossZeile(s, false)).join("")}</div>` : "",
      r.rolllaeden.length ? `<div class="pliste zeilen">${r.rolllaeden.map((x) => this._rollladenZeile(x, r.name)).join("")}</div>` : "",
      anzeige ? `<div class="pliste zeilen">${anzeige}</div>` : "",
      halten || rollZu ? `<div class="phinweis leise">${[halten, rollZu].filter(Boolean).join(", ")}: den Knopf gedrückt halten, bis er voll ist.</div>` : "",
    ].join("");
    const werte = [r.temperaturen.length ? `${r.temperaturen.map((t) => komma(t, 1)).join(" · ")} °C${r.vomThermostat ? " am Thermostat" : ""}` : "kein Fühler",
      r.feuchten.length ? `${komma(mitte(r.feuchten), 0)} % Feuchte` : ""].filter(Boolean).join(" · ");
    return { unter: werte, inhalt: teile || `<div class="phinweis leise">In diesem Raum meldet HA nichts.</div>` };
  }

  // Ein Rechner in seinem Raum (seit 0.18.38, Regeln im Abschnitt HAUS-POPUP): Zustand und Knoepfe, darunter Auto-Aus; wird gerade
  // nach dem Hard-Reset gefragt, steht an derselben Stelle die Rueckfrage.
  _rechnerHtml(rc, x) {
    const s = (id) => (id && this._hass && this._hass.states[id]) || null;
    const laeuft = s(rc.laeuft), neu = s(rc.neustart), auto = s(rc.automatik), schwelle = s(rc.schwelle), warte = s(rc.wartezeit), automation = s(rc.automation);
    const name = rc.name || x.name, id = schutz(rc.schalter);
    if (this._pcFrage === rc.schalter) {
      return `<div class="prechner frage" data-rechner="${id}"><div class="pfrage"><b>${schutz(name)} hart neu starten?</b>
        <small>Die Steckdose geht kurz aus und wieder an. Windows fährt dabei nicht herunter: Was nicht gespeichert ist, geht verloren.</small>
        <div class="preihe"><button type="button" class="pknopf zweit" data-aktion="pc_nein" data-wert="${id}">Abbrechen</button>
        <button type="button" class="pknopf gefahr" data-aktion="pc_ja" data-wert="${id}">Ja, neu starten</button></div></div></div>`;
    }
    const ein = `<button type="button" class="pknopf klein" data-aktion="pc_ein" data-wert="${id}" aria-label="${schutz(`${name} einschalten`)}">Einschalten</button>`;
    const reset = rc.neustart ? `<button type="button" class="pknopf klein warn" data-aktion="pc_frage" data-wert="${id}"
      aria-label="${schutz(`${name} hart neu starten (mit Rückfrage)`)}">Hard-Reset</button>` : "";
    const watt = x.watt !== null ? ` · ${leistung(x.watt)}` : "";
    let wort, unter, knopf = "", klasse = "";
    if (FEHLT.has(String(x.zustand))) {
      wort = "nicht erreichbar"; unter = "Steckdose"; klasse = "aus";
    } else if (neu && neu.state === "on") {
      wort = "startet neu …"; unter = "Steckdose kurz aus"; klasse = "an";
    } else if (x.zustand === "off") {
      wort = "aus"; unter = "Steckdose aus"; knopf = ein;
    } else if (!laeuft || FEHLT.has(String(laeuft.state))) {
      wort = `an${watt}`; unter = "Steckdose an"; klasse = "an"; knopf = reset;
    } else if (laeuft.state === "on") {
      wort = `läuft${watt}`; klasse = "an"; knopf = reset;
      unter = ms(laeuft.last_changed) !== null ? `seit ${seitText(this._karte._zone, laeuft.last_changed, this._karte._uhr().datum)}` : "Steckdose an";
    } else {
      wort = "aus"; unter = `Steckdose an${watt}`; knopf = reset;
    }
    const zahlWort = (st) => {
      const v = st && !FEHLT.has(String(st.state)) ? Number(st.state) : NaN;
      const einheit = st && st.attributes && st.attributes.unit_of_measurement ? ` ${st.attributes.unit_of_measurement}` : "";
      return Number.isFinite(v) ? `${komma(v, Number.isInteger(v) ? 0 : 1)}${einheit}` : STRICH;
    };
    const regel = [schwelle ? `unter ${zahlWort(schwelle)}` : "", warte ? `für ${zahlWort(warte)}` : ""].filter(Boolean).join(" ");
    const autoAn = Boolean(auto) && auto.state === "on", autoDa = Boolean(auto) && ["on", "off"].includes(auto.state);
    const autoZeile = !rc.automatik ? "" : `<button type="button" class="plicht pauto${autoAn ? " an" : ""}${this._sendet === rc.automatik ? " sendet" : ""}"
      data-aktion="pc_auto" data-wert="${schutz(rc.automatik)}" aria-pressed="${autoAn}"${autoDa ? "" : ' aria-disabled="true"'}
      aria-label="${schutz(`Auto-Aus ${autoAn ? "ausschalten" : "einschalten"}`)}">${ic("steckdose", autoAn ? "an" : "")}<span><b>Auto-Aus</b>
      <small>${schutz(!autoDa ? "nicht erreichbar" : regel ? `nach dem Herunterfahren: ${regel}` : "nach dem Herunterfahren")}</small></span><i class="pschalter" aria-hidden="true"></i></button>`;
    const ruht = autoAn && automation && automation.state === "off" ? `<small class="pruht">Die Automation dazu ist in HA noch ausgeschaltet.</small>` : "";
    return `<div class="prechner${klasse === "an" ? " an" : ""}" data-rechner="${id}">
      <div class="pzeile2${klasse ? ` ${klasse}` : ""}${this._sendet === rc.schalter ? " sendet" : ""}">${ic("rechner", klasse === "an" ? "an" : "")}<div><b>${schutz(name)}</b><small>${schutz(unter)}</small></div>
      <span class="pwort">${schutz(wort)}</span>${knopf ? `<span class="pknoepfe">${knopf}</span>` : ""}</div>${autoZeile}${ruht}</div>`;
  }

  // Der Rechner zum Wert eines Knopfs, wie die Konfiguration ihn nennt, mit seinem Hausschalter von jetzt.
  _rechner(id) {
    const rc = rechnerZu(this._karte && this._karte._config, id);
    return { rc, x: rc ? schalterMitGeraeten(this._hass, this._karte && this._karte._config).find((y) => y.id === rc.schalter) || null : null };
  }

  // Einschalten am Zustand von jetzt: nur eine Steckdose, die aus ist; ueber das Skript des Rechners, ohne eines mit switch.turn_on.
  _pcEin(id) {
    const { rc, x } = this._rechner(id);
    if (!rc || !x || x.zustand !== "off") {
      this._hinweisSetzen(x ? `${rc.name || x.name}: ${schalterWort(x)} – nichts einzuschalten` : "Diesen Rechner meldet HA nicht.");
      return;
    }
    if (rc.einschalten) this._rufen("script", "turn_on", { entity_id: rc.einschalten }, { merken: rc.schalter });
    else this._rufen("switch", "turn_on", { entity_id: rc.schalter }, { merken: rc.schalter });
  }

  // Hard-Reset, erster Schritt: nur die Rueckfrage, kein Befehl; sie schliesst nach rueckfrage_ms von selbst. Wie beim Wechsel der
  // Tafel die Sperrzeit und die Tippstelle: das Ja liegt dort, wo eben Hard-Reset lag, und ein Doppeltipp traefe es sonst.
  _pcFragen(id, ziel) {
    const { rc, x } = this._rechner(id);
    if (!rc || !rc.neustart || !x) {
      this._hinweisSetzen("Diesen Rechner meldet HA nicht.");
      return;
    }
    this._tippstelleMerken(ziel);
    this._sperre("alles");
    this._pcFrage = rc.schalter;
    this._uhr("pcfrage", POPUP_ZEITEN.rueckfrage_ms, () => {
      this._pcFrage = null;
      this._zeichnen();
    });
    this._zeichnen();
  }

  _pcFrageZu() {
    this._pcFrage = null;
    this._uhr("pcfrage", 0);
    this._zeichnen();
  }

  // Hard-Reset, zweiter Schritt (das Ja): nur aus der offenen Rueckfrage, am Zustand von jetzt (Steckdose an, kein Neustart im Gang).
  _pcNeustart(id) {
    const offen = this._pcFrage === id;
    this._pcFrageZu();
    const { rc, x } = this._rechner(id);
    const neu = rc && rc.neustart ? this._hass.states[rc.neustart] : null;
    const grund = !offen ? "die Rückfrage ist abgelaufen" : !x ? "" : x.zustand !== "on" ? schalterWort(x) : neu && neu.state === "on" ? "startet schon neu" : "";
    if (!rc || !rc.neustart || !x || grund) {
      this._hinweisSetzen(x ? `${rc.name || x.name}: ${grund} – Hard-Reset nicht gesendet` : "Diesen Rechner meldet HA nicht.");
      return;
    }
    this._rufen("script", "turn_on", { entity_id: rc.neustart }, { merken: rc.schalter });
  }

  // Auto-Aus umschalten am Zustand von jetzt: an -> input_boolean.turn_off, aus -> input_boolean.turn_on, sonst nichts.
  _pcAuto(id) {
    const rc = rechnerListe(this._karte && this._karte._config).find((r) => r.automatik === id) || null;
    const st = rc && this._hass ? this._hass.states[id] : null;
    if (!st || !["on", "off"].includes(st.state)) {
      this._hinweisSetzen("Auto-Aus meldet HA gerade nicht – nichts gesendet");
      return;
    }
    this._rufen("input_boolean", st.state === "on" ? "turn_off" : "turn_on", { entity_id: id }, { merken: id });
  }

  // Ein Halte-Knopf wie Aufschliessen: der Balken fuellt sich in halten_ms, ausgeloest wird erst, wenn er voll ist.
  _haltKnopf(befehl, wert, text, label) {
    const h = this._halt && this._halt.schloss === wert && this._halt.befehl === befehl ? this._halt : null;
    return `<button type="button" class="pknopf klein halten${h ? " haelt" : ""}${h && h.voll ? " voll" : ""}" data-halten="${befehl}" data-wert="${schutz(wert)}"
      style="--halten:${POPUP_ZEITEN.halten_ms}ms" title="${schutz(`${text}: gedrückt halten`)}" aria-label="${schutz(label)}">${schutz(text)}</button>`;
  }

  // Ein Rollladen mit Stellung und Knoepfen (seit 0.10.0, Haus Stufe 2; 01./02.11.): Auf
  // und Stopp auf Tipp, Zu nur durch Halten. Was er laut supported_features nicht kann, bekommt keinen Knopf.
  _rollladenZeile(x, raum) {
    const faehrt = ROLL_FAEHRT[x.zustand];
    const knoepfe = [
      x.merkmale & ROLL_AUF ? `<button type="button" class="pknopf klein zweit" data-aktion="roll_auf" data-wert="${schutz(x.id)}" aria-label="${schutz(`${x.name} auf`)}">Auf</button>` : "",
      x.merkmale & ROLL_STOPP ? `<button type="button" class="pknopf klein zweit" data-aktion="roll_stopp" data-wert="${schutz(x.id)}" aria-label="${schutz(`${x.name} anhalten`)}">Stopp</button>` : "",
      x.merkmale & ROLL_ZU ? this._haltKnopf("close_cover", x.id, "Zu", `${x.name} zu (gedrückt halten)`) : "",
    ].join("");
    return `<div class="pzeile2 prollladen${rollladenZu(x) ? "" : " an"}${faehrt ? " faehrt" : ""}${this._sendet === x.id ? " sendet" : ""}" data-rollladen="${schutz(x.id)}">
      ${ic("rollladen")}<div><b>${schutz(rollName(x.name, raum))}</b></div><span class="pwort">${schutz(faehrt || rolllaedenText([x]))}</span>${knoepfe ? `<span class="pknoepfe">${knoepfe}</span>` : ""}</div>`;
  }

  // "Alle auf" (Tipp) und "Alle zu" (Halten) fuer einen Raum (raum:<id>) oder das ganze Haus (alle).
  _rollAlle(wert, liste, name) {
    return [liste.some((x) => x.merkmale & ROLL_AUF) ? `<button type="button" class="pknopf zweit klein${this._sendet === `auf:${wert}` ? " sendet" : ""}" data-aktion="roll_auf"
        data-wert="${schutz(wert)}" aria-label="${schutz(`${name}: alle auf`)}">Alle auf</button>` : "",
      liste.some((x) => x.merkmale & ROLL_ZU) ? this._haltKnopf("close_cover", wert, "Alle zu", `${name}: alle zu (gedrückt halten)`) : ""].join("");
  }

  // Die Rolllaeden nach Raeumen wie das Licht (seit 0.10.0): je Raum eine Karte, bei mehreren dazu "Alle auf"/"Alle zu",
  // oben dasselbe fuer das ganze Haus.
  _rollladenHtml(haus) {
    const liste = haus.rolllaeden;
    if (!liste.length) return { unter: "", inhalt: `<div class="phinweis leise">HA meldet keinen Rollladen.</div>` };
    const zu = liste.filter(rollladenZu).length;
    const karten = haus.raeume.filter((r) => r.rolllaeden.length).map((r) => {
      const im = liste.filter((x) => x.raumId === r.id);
      return `<section class="praum" data-raum="${schutz(r.id)}"><header>${ic("rollladen")}<b>${schutz(r.name)}</b>
        <span class="pzaehler"><b>${im.filter(rollladenZu).length}</b> / ${im.length} zu</span></header>
        <div class="pzeilen2">${im.map((x) => this._rollladenZeile(x, r.name)).join("")}</div>${im.length > 1 ? `<div class="preihe">${this._rollAlle(`raum:${r.id}`, im, r.name)}</div>` : ""}</section>`;
    }).join("");
    return { unter: `${zu} zu · ${liste.length - zu} offen`,
      inhalt: `<div class="preihe">${this._rollAlle("alle", liste, "Alle Rollläden")}</div><div class="praeume roll">${karten}</div>
        <div class="phinweis leise">Zu: den Knopf gedrückt halten, bis er voll ist.</div>` };
  }

  // Der Saugroboter (seit 0.10.0): Zustand und Akku, darunter Start, Pause und Zur Station auf festen Plaetzen (was gerade
  // nicht passt, ist blass), die Saugkraft aus seiner Liste und die Raeume aus HAs Raumzuordnung, mehrere auf einmal.
  _roboHtml(liste) {
    if (!liste.length) return { unter: "", inhalt: `<div class="phinweis leise">HA meldet keinen Saugroboter.</div>` };
    const x0 = liste[0];
    return { unter: liste.length === 1 ? `${ROBO_WORTE[x0.zustand] || x0.zustand}${x0.akku !== null ? ` · ${prozent(x0.akku)} Akku` : ""}` : "",
      inhalt: liste.map((x) => this._roboTeil(x)).join("") };
  }

  _roboTeil(x) {
    const wort = ROBO_WORTE[x.zustand] || (FEHLT.has(String(x.zustand)) ? "nicht erreichbar" : x.zustand);
    const befehl = (was, text, symbol) => `<button type="button" class="pknopf${this._sendet === `${x.id}|${was}` ? " sendet" : ""}" data-aktion="robo"
      data-wert="${schutz(`${x.id}|${was}`)}" aria-disabled="${!this._roboDarf(x, was)}" aria-label="${schutz(`${x.name}: ${text}`)}">${ic(symbol)}${text}</button>`;
    const kraft = x.merkmale & ROBO_KRAFT && x.kraefte.length ? `<div class="pfrage"><b>Saugkraft</b><div class="pmodi schnell">${x.kraefte.map((k) =>
      `<button type="button" class="pknopf zweit klein${this._sendet === `${x.id}|kraft` && k === x.kraft ? " sendet" : ""}" data-aktion="robo_kraft" data-wert="${schutz(`${x.id}|${k}`)}"
        aria-pressed="${k === x.kraft}">${schutz(kraftWort(k))}</button>`).join("")}</div></div>` : "";
    const modus = roboModus(this._hass, x.geraet);
    const modusTeil = modus && modus.da ? `<div class="pfrage"><b>Modus</b><div class="pmodi">${modus.optionen.map((o) =>
      `<button type="button" class="pknopf zweit klein${this._sendet === `${x.id}|modus` && o === modus.wert ? " sendet" : ""}" data-aktion="robo_modus" data-wert="${schutz(`${x.id}|${o}`)}"
        aria-pressed="${o === modus.wert}">${schutz(MODUS_ROBO_WORTE[o] || kraftWort(o))}</button>`).join("")}</div></div>` : "";
    const r = this._roboRaeume(x);
    const wahl = (this._roboWahl && this._roboWahl[x.id]) || new Set();
    const n = r.raeume.filter((a) => wahl.has(a.id)).length;
    const raeume = r.raeume.length ? `<div class="pfrage"><b>Räume</b><small>antippen, dann „Räume saugen“</small><div class="pmodi">${r.raeume.map((a) =>
      `<button type="button" class="pknopf zweit klein" data-aktion="robo_raum" data-wert="${schutz(`${x.id}|${a.id}`)}" aria-pressed="${wahl.has(a.id)}">${schutz(a.name)}</button>`).join("")}</div>
      <div class="preihe"><button type="button" class="pknopf${this._sendet === `${x.id}|raeume` ? " sendet" : ""}" data-aktion="robo_raeume" data-wert="${schutz(x.id)}"
        aria-disabled="${!(n && this._roboDarf(x, "start"))}">${ic("robo")}${n ? `${n} ${n === 1 ? "Raum" : "Räume"} saugen` : "Räume saugen"}</button></div></div>`
      : r.laedt ? `<div class="phinweis leise">Räume werden gelesen …</div>`
        : r.fehler ? `<div class="phinweis leise">Räume nicht lesbar: HA gab die Raumzuordnung des Saugroboters nicht heraus.</div>` : "";
    return `<div class="probo"><div class="pzeile2${x.zustand === "cleaning" ? " an" : ""}" data-robo="${schutz(x.id)}">${ic("robo")}
        <div><b>${schutz(x.name)}</b><small>${schutz(x.raum)}</small></div><span class="pwort"><b>${schutz(wort)}</b>${x.akku !== null ? ` · ${schutz(prozent(x.akku))} Akku` : ""}</span></div>
      <div class="befehle drei">${befehl("start", "Start", "start")}${befehl("pause", "Pause", "pause")}${befehl("heim", "Zur Station", "haus")}</div>${kraft}${modusTeil}${raeume}</div>`;
  }

  // Ein Kamerabild. Seit 0.11.2 fuer eine Kamera (id) das Livebild, wenn der Baustein geladen ist: ein Platz, den _liveEinsetzen
  // fuellt, seit 0.18.6 auch fuer die Kamera des Druckers. Sonst ein Standbild, alle KAMERA_TAKT_MS neu geholt, solange das Fenster
  // offen ist (seit 0.11.0, kein Strom).
  _kamerabild(bild, name, id) {
    if (id && liveMoeglich()) return `<div class="plive" data-live="${schutz(id)}" data-eigen></div>`;
    this._uhr("kamerabild", KAMERA_TAKT_MS, () => this._zeichnen());
    if (!bild) return `<div class="pkeinbild">kein Bild</div>`;
    const takt = Math.floor(Date.now() / KAMERA_TAKT_MS);
    return `<img src="${schutz(`${bild}${String(bild).includes("?") ? "&" : "?"}t=${takt}`)}" alt="${schutz(name)}">`;
  }

  // Die Kameras mit dem Label "Hauskamera" (seit 0.11.0): je ein Bild (seit 0.11.2 live), Name und Raum, darunter ihre Melder.
  _kameraHtml() {
    const zone = this._karte._zone, jetzt = this._karte._uhr().datum;
    const kameras = hausKameras(this._hass);
    const kacheln = kameras.map((k) => `<section class="pkamera" data-kamera="${schutz(k.id)}">${this._kamerabild(k.bild, k.name, k.id)}
      <header><b>${schutz(k.name)}</b><small>${schutz(k.raum || KAMERA_WORTE[k.zustand] || k.zustand)}</small></header>
      ${k.melder.length ? `<div class="pmelder">${k.melder.map((m) => `<span class="${m.an ? "an" : ""}">${schutz(m.name)}${m.an ? " jetzt"
        : ms(m.seit) !== null ? ` · ${schutz(seitText(zone, m.seit, jetzt))}` : ""}</span>`).join("")}</div>` : ""}</section>`).join("");
    return { unter: `${kameras.length} ${kameras.length === 1 ? "Kamera" : "Kameras"}`,
      inhalt: kameras.length ? `<div class="pkameras">${kacheln}</div>` : `<div class="phinweis leise">Keine Kamera trägt das Label Hauskamera.</div>` };
  }

  // Der 3D-Drucker (seit 0.11.0): Bild (seine Kamera, sonst das Titelbild), Stand, Aufgabe, Fortschritt, Schicht, Restzeit,
  // Ende und Temperaturen. Nur zum Ansehen. Seine Kamera steht seit 0.18.6 live da wie die Hauskameras, bis dahin ein Standbild alle
  // 10 s (05.11.: das Livebild des Druckers hing).
  _druckerHtml() {
    const zone = this._karte._zone;
    const d = hausDrucker(this._hass)[0];
    if (!d) return { unter: "", inhalt: `<div class="phinweis leise">HA meldet keinen 3D-Drucker.</div>` };
    const laeuft = ["running", "pause"].includes(d.status);
    const p = rohZahl(d.fortschritt), rest = druckRestMin(d);
    const grad_ = (x) => (rohZahl(x) !== null ? `${komma(rohZahl(x), 0)} °C` : null);
    const werte = [
      ["Fortschritt", laeuft && p !== null ? `${komma(p, 0)} %` : null],
      ["Schicht", laeuft && d.schicht && d.schichten ? `${d.schicht} von ${d.schichten}` : null],
      ["Noch", laeuft && rest !== null ? dauerText(rest) : null],
      ["Fertig um", laeuft && ms(d.ende) !== null ? zeitText(zone, d.ende, false) : null],
      ["Düse", grad_(d.duese)], ["Druckbett", grad_(d.bett)], ["Druckraum", grad_(d.kammer)],
    ].filter(([, v]) => v);
    const bild = this._kamerabild(d.kamera && d.kamera.bild ? d.kamera.bild : d.bild, d.name || "3D-Drucker", d.kamera ? d.kamera.id : null);
    const wort = druckWort(d);
    return { unter: `${wort}${laeuft && ms(d.ende) !== null ? ` · fertig ${zeitText(zone, d.ende, false)}` : ""}`,
      inhalt: `<div class="pdrucker"><div class="pdbild">${bild}</div><div class="pdteil">
        <div class="pzeile2${d.status === "running" ? " an" : ""}">${ic("drucker")}<div><b>${schutz(d.name || d.modell || "3D-Drucker")}</b>${d.aufgabe ? `<small>${schutz(d.aufgabe)}</small>` : ""}</div>
          <span class="pwort"><b>${schutz(DRUCK_WORTE[d.status] || d.status || "aus")}</b></span></div>
        ${laeuft && p !== null ? `<div class="pfort" role="progressbar" aria-valuenow="${komma(p, 0)}" aria-valuemin="0" aria-valuemax="100"><i style="width:${Math.max(0, Math.min(100, p))}%"></i></div>` : ""}
        ${werte.length ? `<div class="pwerte">${werte.map(([k, v]) => `<span>${schutz(k)}</span><b>${schutz(v)}</b>`).join("")}</div>` : ""}</div></div>` };
  }

  // Heute an den Tueren (seit 0.11.0, 01.11., zum Ansehen), wie in der Zentrale: die
  // Zustandswechsel der Schloesser seit Mitternacht aus dem Verlauf (verriegelt, entriegelt, geoeffnet, klemmt) und wer an einem
  // Leser war (foxcore.get_access_log, die tag_scanned-Ereignisse). Die neuesten acht. Seit 0.18.69 Domain und Name des Dienstes aus
  // dienste (03.12.2026, Uebernahme von Baustein 6: foxhome.get_access_log mit FOXcores Schema), beide im Schluessel; ohne Angabe wie bisher.
  _schlossEreignisseHtml(schloesser) {
    const k = this._karte, zone = k._zone, jetzt = k._uhr().datum;
    const beginn = mitternacht(zone, jetzt);
    const ids = schloesser.map((s) => s.id);
    const v = k._verlauf(`schloesser_heute:${ids.join(",")}`, { type: "history/history_during_period", start_time: beginn.toISOString(), entity_ids: ids,
      minimal_response: true, no_attributes: true, significant_changes_only: false });
    const quelle = lesenderDienst(k._hass, "zutritte", LESENDE_DIENSTE.zutritte, statusIdVon(k._hass, k._config));
    const z = k._dienstLesen(`zutritte:${quelle.domain}.${quelle.dienst}`, quelle.domain, quelle.dienst, { hours: 24, limit: 20 });
    const ereignisse = [];
    for (const s of schloesser) {
      let vor = null;
      for (const x of (v.daten && v.daten[s.id]) || []) {
        const t = ms(x.lu), wort = SCHLOSS_EREIGNIS[x.s];
        if (wort && vor !== null && x.s !== vor && t !== null && t >= beginn.getTime()) {
          ereignisse.push({ t, symbol: x.s === "locked" ? "schloss" : "schloss_offen", text: `${s.name} ${wort}`, rot: x.s === "jammed" });
        }
        if (!FEHLT.has(String(x.s))) vor = x.s;
      }
    }
    for (const e of (z.daten && Array.isArray(z.daten.events)) ? z.daten.events : []) {
      const t = ms(rohZahl(e && e.ts));
      if (t !== null && t >= beginn.getTime()) ereignisse.push({ t, symbol: "ausweis", text: `${String((e && e.name) || "").trim() || "Unbekannter Ausweis"} · ${String((e && e.reader) || "").trim() || "Leser"}` });
    }
    ereignisse.sort((x, y) => y.t - x.t);
    const liste = ereignisse.slice(0, 8);
    const stand = liste.length ? `<div class="pereignisse">${liste.map((e) => `<div class="pereignis${e.rot ? " rot" : ""}"><span>${schutz(zeitText(zone, e.t, false))}</span>
        ${ic(e.symbol)}<b>${schutz(e.text)}</b></div>`).join("")}</div>`
      : (v.laeuft && !v.daten) || (z.laeuft && !z.daten) ? `<div class="phinweis leise">wird gelesen …</div>`
        : v.fehler ? `<div class="phinweis leise">Verlauf nicht lesbar</div>` : `<div class="phinweis leise">Heute noch nichts an den Türen.</div>`;
    const ohneScans = z.fehler ? `<div class="phinweis leise">Ausweis-Scans nicht lesbar.</div>` : "";
    return `<div class="pfrage pheute"><b>Heute an den Türen</b>${stand}${ohneScans}</div>`;
  }

  _offenHtml(oeffnungen) {
    const zone = this._karte._zone, jetzt = this._karte._uhr().datum;
    const offen = oeffnungen.filter((o) => o.offen);
    const inhalt = offen.length ? `<div class="pliste zeilen">${offen.map((o) => `<div class="pzeile2 rot" data-offen="${schutz(o.id)}">
        ${ic(o.art === "window" ? "fenster" : "tuer", "offen")}<div><b>${schutz(o.name)}</b><small>${schutz(o.raum)}</small></div>
        <span class="pwort">offen${ms(o.seit) !== null ? ` seit ${schutz(seitText(zone, o.seit, jetzt))}` : ""}</span></div>`).join("")}</div>`
      : `<div class="phinweis leise">Alle Fenster und Türen sind zu.</div>`;
    return { unter: offen.length ? `${offen.length} offen` : "alles zu", inhalt };
  }

  // Alle Schloesser mit ihrem Zustand und den Knoepfen, die zu ihm passen: Verriegeln auf Tipp, Aufschliessen und Oeffnen auf
  // Halten (der Knopf fuellt sich in halten_ms). Ohne Raum steht die Kennung darunter, denn zwei Schloesser koennen gleich heissen.
  // Ein Schloss mit seinem Zustand und den Knoepfen, die zu ihm passen (im Fenster Schloesser und seit 0.9.0 in seinem Raum).
  _schlossZeile(s, mitRaum = true) {
    const halten = (befehl) => {
      const h = this._halt && this._halt.schloss === s.id && this._halt.befehl === befehl ? this._halt : null;
      return `<button type="button" class="pknopf klein halten${h ? " haelt" : ""}${h && h.voll ? " voll" : ""}" data-halten="${befehl}" data-wert="${schutz(s.id)}"
        style="--halten:${POPUP_ZEITEN.halten_ms}ms" title="${schutz(`${HALTEN_WORTE[befehl]}: gedrückt halten`)}"
        aria-label="${schutz(`${s.name} ${HALTEN_WORTE[befehl].toLowerCase()} (gedrückt halten)`)}">${HALTEN_WORTE[befehl]}</button>`;
    };
    const knoepfe = [
      VERRIEGELBAR.has(s.zustand) ? `<button type="button" class="pknopf klein" data-aktion="verriegeln" data-wert="${schutz(s.id)}" aria-label="${schutz(`${s.name} verriegeln`)}">Verriegeln</button>` : "",
      AUFSCHLIESSBAR.has(s.zustand) ? halten("unlock") : "",
      s.oeffnen && OEFFENBAR.has(s.zustand) ? halten("open") : "",
    ].join("");
    const klasse = s.zustand === "locked" ? "an" : FEHLT.has(String(s.zustand)) ? "aus" : VERRIEGELBAR.has(s.zustand) ? "rot" : "";
    return `<div class="pzeile2 ${klasse}${this._sendet === s.id ? " sendet" : ""}" data-schloss="${schutz(s.id)}">
      ${ic(s.zustand === "locked" ? "schloss" : "schloss_offen", VERRIEGELBAR.has(s.zustand) ? "offen" : "")}<div><b>${schutz(s.name)}</b>${mitRaum ? `<small>${schutz(s.raum || s.id)}</small>` : ""}</div>
      <span class="pwort">${schutz(SCHLOSS_ZUSTAND[s.zustand] || s.zustand || STRICH)}</span>${knoepfe ? `<span class="pknoepfe">${knoepfe}</span>` : ""}</div>`;
  }

  _schlossHtml(schloesser) {
    const erreichbar = schloesser.filter((s) => !FEHLT.has(String(s.zustand)));
    const zu = erreichbar.filter((s) => s.zustand === "locked").length;
    const zeilen = schloesser.map((s) => this._schlossZeile(s)).join("");
    const haltenDa = schloesser.some((s) => AUFSCHLIESSBAR.has(s.zustand) || (s.oeffnen && OEFFENBAR.has(s.zustand)));
    const inhalt = schloesser.length ? `<div class="pliste zeilen">${zeilen}</div>${haltenDa ? `<div class="phinweis leise">Aufschließen und Öffnen: den Knopf gedrückt halten, bis er voll ist.</div>` : ""}`
      : `<div class="phinweis leise">HA meldet kein Schloss.</div>`;
    return { unter: erreichbar.length ? `${zu} von ${erreichbar.length} verriegelt` : schloesser.length ? "keines erreichbar" : "",
      inhalt: `${inhalt}${schloesser.length ? this._schlossEreignisseHtml(schloesser) : ""}` };
  }

  // Die Hausschalter mit Zustand und Leistung: Einschalten auf Tipp, Ausschalten auf Halten (der Knopf fuellt sich in halten_ms).
  // Darunter der Raum, ohne Raum die Kennung.
  // Ein Hausschalter mit Zustand und Leistung: Einschalten auf Tipp, Ausschalten auf Halten (im Fenster Schalter und seit 0.9.0 in
  // seinem Raum).
  _schalterZeile(x, mitRaum = true) {
    const h = this._halt && this._halt.schloss === x.id && this._halt.befehl === "turn_off" ? this._halt : null;
    const knopf = x.zustand === "off"
      ? `<button type="button" class="pknopf klein" data-aktion="einschalten" data-wert="${schutz(x.id)}" aria-label="${schutz(`${x.name} einschalten`)}">Einschalten</button>`
      : x.zustand === "on" ? `<button type="button" class="pknopf klein halten${h ? " haelt" : ""}${h && h.voll ? " voll" : ""}" data-halten="turn_off" data-wert="${schutz(x.id)}"
          style="--halten:${POPUP_ZEITEN.halten_ms}ms" title="Ausschalten: gedrückt halten" aria-label="${schutz(`${x.name} ausschalten (gedrückt halten)`)}">Ausschalten</button>` : "";
    return `<div class="pzeile2 ${x.zustand === "on" ? "an" : FEHLT.has(String(x.zustand)) ? "aus" : ""}${this._sendet === x.id ? " sendet" : ""}" data-schalter="${schutz(x.id)}">
      ${ic(x.symbol, x.zustand === "on" ? "an" : "")}<div><b>${schutz(x.name)}</b>${mitRaum ? `<small>${schutz(x.raum || x.id)}</small>` : ""}</div>
      <span class="pwort">${schutz(schalterWort(x))}</span>${knopf ? `<span class="pknoepfe">${knopf}</span>` : ""}</div>`;
  }

  _schalterHtml(schalter) {
    const da = schalter.filter((x) => !FEHLT.has(String(x.zustand)));
    const an = da.filter((x) => x.zustand === "on").length;
    const zeilen = schalter.map((x) => this._schalterZeile(x)).join("");
    const inhalt = schalter.length ? `<div class="pliste zeilen">${zeilen}</div>${an ? `<div class="phinweis leise">Ausschalten: den Knopf gedrückt halten, bis er voll ist.</div>` : ""}`
      : `<div class="phinweis leise">Kein Schalter trägt das Label Hausschalter.</div>`;
    const unter = schalter.length === 1 ? schalterWort(schalter[0]) : da.length ? (an ? `${an} von ${da.length} an` : "alle aus") : schalter.length ? "keiner erreichbar" : "";
    return { unter, inhalt };
  }

  _heizungHtml(heizungen) {
    const heizen = heizungen.filter(heizt).length;
    const inhalt = heizungen.length ? `<div class="pliste zeilen">${heizungen.map((h) => this._thermostatHtml(h)).join("")}</div>`
      : `<div class="phinweis leise">HA meldet keine Heizung.</div>`;
    return { unter: heizungen.length ? (heizen ? `${heizen} heizen` : "keiner heizt") : "", inhalt };
  }

  // Der Luefter (seit 0.18.60, Regeln bei LUEFTER): oben der Modus und was er tut, darunter je Option ein Knopf wie die Modi der Heizung.
  _luefterHtml(l) {
    const an = Boolean(l.lauf && l.lauf.an);
    const knoepfe = l.optionen.map((o) => `<button type="button" class="pknopf zweit klein${this._sendet === `${l.id}|modus` && o === l.wert ? " sendet" : ""}"
      data-aktion="luefter_modus" data-wert="${schutz(`${l.id}|${o}`)}" aria-pressed="${l.da && o === l.wert}"${l.da ? "" : ' aria-disabled="true"'}>${schutz(o)}</button>`).join("");
    return `<div class="pheizung pluefter${an ? " laeuft" : ""}" data-luefter="${schutz(l.id)}">
      <div class="pzeile2">${ic("luefter", an ? "an" : "")}<div><b>Lüfter</b><small>${schutz(l.da ? `eingestellt ${l.wert}` : "nicht erreichbar")}</small></div>
        <span class="pwort">${schutz(l.lauf ? l.lauf.text : l.da ? l.wert : STRICH)}</span></div>${knoepfe ? `<div class="pmodi">${knoepfe}</div>` : ""}</div>`;
  }

  _thermostatHtml(h) {
    const w = this._wunsch(h);
    const einzel = Boolean(h.merkmale & 1) && h.soll !== null;
    const bereich = !einzel && Boolean(h.merkmale & 2) && h.unten !== null && h.oben !== null;
    const regler = (teil, wort, ist) => {
      const offen = Boolean(w) && w[teil] !== undefined;
      return `<div class="psoll${offen ? " wunsch" : ""}" data-soll="${teil}"><span>${wort}</span>
        <button type="button" class="pknopf zweit rund" data-aktion="soll" data-wert="${schutz(`${h.id}|${teil}|-1`)}" aria-label="${schutz(`${h.raum} ${wort} kälter`)}">−</button>
        <b>${schutz(grad(offen ? w[teil] : ist))}</b>
        <button type="button" class="pknopf zweit rund" data-aktion="soll" data-wert="${schutz(`${h.id}|${teil}|1`)}" aria-label="${schutz(`${h.raum} ${wort} wärmer`)}">+</button></div>`;
    };
    const soll = einzel ? regler("temperature", "Soll", h.soll) : bereich ? regler("low", "unten", h.unten) + regler("high", "oben", h.oben)
      : `<div class="psoll"><span>Soll</span><b>${STRICH}</b></div>`;
    const modi = sichtbareModi(h.modi, h.modus).map((m) => `<button type="button" class="pknopf zweit klein" data-aktion="modus" data-wert="${schutz(`${h.id}|${m}`)}"
      aria-pressed="${m === h.modus}">${schutz(MODUS_WORTE[m] || m)}</button>`).join("");
    return `<div class="pheizung${heizt(h) ? " heizt" : ""}${this._sendet === h.id ? " sendet" : ""}" data-heizung="${schutz(h.id)}">
      <div class="pzeile2">${ic("flamme", heizt(h) ? "heizt" : "")}<div><b>${schutz(h.raum)}</b><small>${schutz(h.name)}</small></div>
        <span class="pwort"><b>${schutz(grad(h.ist))}</b> ${schutz(KLIMA_WORTE[h.aktion] || h.aktion || MODUS_WORTE[h.modus] || h.modus || "")}</span></div>
      <div class="pregler">${soll}</div>${modi ? `<div class="pmodi">${modi}</div>` : ""}</div>`;
  }
}
// --- LADELEISTUNG (seit 0.8.7) -----------------------------------------------------------------------------------------------
// Seit 27.10. die Ladeleistung in 1-A-Stufen, angezeigt in kW, die Phasen waehlt die Box selbst; unter 4,1 kW erst nach
// der Messung. Die Messung kam am 29.10.; seit
// 0.8.8 gelten immer alle Stufen. Ein Tipp aufs Feld Laden im FOXcar-Bild oeffnet das Fenster: -/+ gehen eine
// Ampere-Stufe weiter (ladestufen), der Wunsch steht sofort da und geht eine Sekunde nach dem letzten Tipp als ein
// number.set_value hinaus, wie das Soll der Heizung. Ob er hinausgeht, entscheidet das Senden am Zustand von jetzt: nur eine
// Stufe, die gerade gilt, und nur, wenn sie sich vom Eingestellten unterscheidet.
// Seit 0.12.0 oeffnen die Kacheln der Seite FOXcar dieses Fenster auch als Laden (mit Start und Pause, Ladeleistung und Beenden,
// beide nur durch Halten wie die Felder der Uebersicht), Ladestand (woher die Zahl kommt) und Wallbox (was sie meldet und heute tat).
class FoxhomeAutoPopup extends mitHalten(FoxhomePopup) {
  static get NAME() {
    return "foxhome-auto-popup";
  }

  connectedCallback() {
    const neu = !this.shadowRoot;
    super.connectedCallback();
    if (neu) this._haltAnmelden(this.shadowRoot);
  }

  disconnectedCallback() {
    this._haltAbmelden();
    super.disconnectedCallback();
  }

  _klick(e) {
    if (this._klickGeschluckt()) return;
    super._klick(e);
  }

  _zeichnen() {
    super._zeichnen();
    this._karteEinsetzen();
    this._haltPruefen();
  }

  // Gehalten im Fenster Laden: dasselbe wie am Feld (_autoGehalten der Karte), der Weg hinaus und der Hinweis sind die des Fensters.
  _haltEnde(h) {
    this._halt = null;
    this._haltRaeumen(h);
    // Seit 0.20.2 der Ladestand von Hand (hand:<Prozent>, _handSetzen); alles andere wie am Feld.
    if (String(h.schloss).startsWith("hand:")) {
      this._handSetzen(h);
      return;
    }
    this._karte._autoGehalten(h, (domain, dienst, daten) => this._rufen(domain, dienst, daten, { merken: daten.entity_id }), (t) => this._hinweisSetzen(t));
  }

  _zuKurz(h) {
    if (String(h.schloss).startsWith("hand:")) {
      this._hinweisSetzen("Ladestand setzen: gedrückt halten, bis der Knopf voll ist.");
      return;
    }
    const t = this._karte._autoTippText(h.schloss, h.befehl, "der Knopf");
    if (t) this._hinweisSetzen(t.text);
    else super._zuKurz(h);
  }

  _teile() {
    if (this._was === "ziel") return this._zielTeile();
    if (this._was === "laden") return this._ladenTeile();
    if (this._was === "ladestand") return this._ladestandTeile();
    if (this._was === "wallbox") return this._wallboxTeile();
    if (this._was === "standort") return this._standortTeile();
    if (this._was === "vorklima") return this._vorklimaTeile();
    if (this._was === "ladefrage") return this._ladefrageTeile();
    const f = this._karte._fox(), l = f.leistung || { w: null };
    return { teil: "car", name: "Ladeleistung", unter: `eingestellt ${leistung(l.w)}`, label: "Ladeleistung", symbol: "ladesaeule", chip: null, inhalt: this._leistungHtml(f), breit: false };
  }

  // Die Ladeleistung mit − und + (seit 0.8.7, seit 0.12.0 auch im Fenster Laden).
  _leistungHtml(f) {
    const l = f.leistung || { w: null };
    const stufen = this._karte._stufen(f);
    const wunsch = this._wunschJetzt(f);
    const w = wunsch !== null ? wunsch : l.w;
    const stufe = stufen.find((s) => w !== null && Math.abs(s.w - w) < 0.5);
    const unten = stufen.length ? stufen[0].w : null;
    return `<div class="pliste"><div class="psoll${wunsch !== null ? " wunsch" : ""}" data-soll="leistung"><span>Ladeleistung</span>
        <button type="button" class="pknopf zweit rund" data-aktion="leistung" data-wert="-1" aria-label="eine Ampere-Stufe weniger"${unten !== null && w !== null && w <= unten + 0.5 ? " disabled" : ""}>−</button>
        <b>${schutz(leistung(w))}</b>
        <button type="button" class="pknopf zweit rund" data-aktion="leistung" data-wert="1" aria-label="eine Ampere-Stufe mehr"${stufen.length && w !== null && w >= stufen[stufen.length - 1].w - 0.5 ? " disabled" : ""}>+</button></div>
      <div class="phinweis leise">${stufe ? `${stufe.p}-phasig, ${stufe.a} A je Phase` : "zwischen den Ampere-Stufen"}</div></div>`;
  }

  // Das Fenster Laden (seit 0.12.0, 03.11.: Start/Pause (Halten), Ladeleistung mit − und +, Ladung beenden
  // (Halten) und diese Ladung mit kWh und Dauer): oben Leistung, Strom und kWh dieser Ladung, dazu wie lange die Box dabei
  // lud (ladungen; die Ladung der Box, solange das Auto steckt); darunter die Ladeleistung und die beiden Halte-Knoepfe.
  _ladenTeile() {
    const k = this._karte, f = k._fox(), { w, katalog } = k._lesestand(), uhr = k._uhr();
    if (!w) return { teil: "car", name: "Laden", unter: "", label: "Laden", symbol: "ladesaeule", chip: null, inhalt: `<div class="phinweis leise">FOXhome liest noch nicht.</div>`, breit: false };
    const { zeigt: laedt, art, status } = k._lage(w);
    const s = k._autoSchalter(w, f);
    const neueste = k._ladungenDaten(w, katalog, uhr).liste[0];
    const diese = neueste && neueste.offen && ANGESTECKT.has(status) ? neueste : null;
    const halt = (art) => (this._halt && this._halt.schloss === art ? this._halt : null);
    const zusatz = (h, id) => `${h ? " haelt" : ""}${h && h.voll ? " voll" : ""}${this._sendet === id ? " sendet" : ""}`;
    const still = (symbol, wort) => `<span class="pknopf still" aria-disabled="true">${ic(symbol)}${schutz(wort)}</span>`;
    const start = !s.ld ? "" : s.halten
      ? `<button type="button" class="pknopf halten${zusatz(halt("start"), s.ld.id)}" data-halten="${s.halten}" data-wert="start" style="--halten:${POPUP_ZEITEN.halten_ms}ms"
          aria-label="${schutz(`${s.aktion}: gedrückt halten`)}">${ic(s.halten === "turn_off" ? "pause" : "start")}${schutz(s.aktion)}</button>`
      : still("start", f.notaus ? "Not-Aus" : w.foxwallbox_status === "Frei" ? "kein Auto" : "Start");
    // Seit 0.18.16 ohne angestecktes Auto kein Knopf Beenden (keinAuto).
    const beenden = !s.be || keinAuto(w) ? "" : s.beendbar
      ? `<button type="button" class="pknopf halten${zusatz(halt("beenden"), s.be.id)}" data-halten="press" data-wert="beenden" style="--halten:${POPUP_ZEITEN.halten_ms}ms"
          aria-label="Ladung beenden: gedrückt halten">${ic("stecker")}Beenden</button>`
      : still("stecker", "Beenden");
    // Seit der letzten Ladung und wie lange es noch reicht (seit 0.15.3).
    const rn = k._reicht(uhr);
    const reicht = rn ? `<div class="pliste zeilen" data-reicht><div class="pzeile2" data-reicht="seit">${ic("verlauf")}<div><b>${schutz(rn.kopf)}</b>
      <small>${schutz(rn.grund === "ladung" || rn.grund === "beginn" ? `ab ${rn.wann}` : "gezählt von HA")}</small></div><span class="pwort"><b>${schutz(rn.werte)}</b></span></div>
      <div class="pzeile2" data-reicht="tage">${ic("auto")}<div><b>Reicht noch</b><small>${schutz([rn.bis, "geschätzt"].filter(Boolean).join(", "))}</small></div>
      <span class="pwort"><b>${schutz(rn.reicht)}</b></span></div></div>` : "";
    // Nachladen (seit 0.18.4) wie im Feld: ein Halte-Knopf, nur wenn HA etwas nachzuladen meldet; bei Not-Aus still.
    const n = k._nachladen();
    const nachladen = !n ? "" : `<div class="preihe">${f.notaus ? still("ladesaeule", "Nachladen")
      : `<button type="button" class="pknopf halten${zusatz(halt("nachladen"), n.knopf)}" data-halten="press" data-wert="nachladen" style="--halten:${POPUP_ZEITEN.halten_ms}ms"
          aria-label="${schutz(`${n.wort}: gedrückt halten`)}">${ic("ladesaeule")}${schutz(n.wort)}</button>`}</div>`;
    const inhalt = `${this._ladeplanHtml(false)}${k._ladevorgangMinis(w, diese && diese.dauerMin !== null ? dauerText(diese.dauerMin) : STRICH, diese)}
      ${reicht}${nachladen}${f.leistung ? this._leistungHtml(f) : ""}
      ${start || beenden ? `<div class="preihe">${start}${beenden}</div>` : ""}
      ${(art === "laedt" || art === "heizt") && w.ladeart_vom_auto === false ? `<div class="phinweis">Ohne Meldung vom Auto: Tibber meldet seit über 5 Minuten nichts. Ob das Auto ${art === "heizt" ? "klimatisiert" : "lädt"}, schätzt HA aus der Leistung und der Zeit der Vorklimatisierung.</div>` : ""}
      <div class="phinweis leise">Start, Pause und Beenden: den Knopf gedrückt halten, bis er voll ist. Eine Pause lässt die Ladung offen; nach Beenden lädt die Box erst nach dem nächsten Einstecken wieder.</div>`;
    return { teil: "car", name: "Laden", unter: diese ? `diese Ladung seit ${zeitText(k._zone, diese.ab ?? diese.start, false)}` : FOX_LANG[w.foxwallbox_status] || WALLBOX_LANG[status] || status || "Wallbox nicht erreichbar",
      label: "Laden", symbol: "ladesaeule", chip: { klasse: laedt ? "laeuft" : f.notaus ? "fehler" : art === "heizt" ? "warm" : "", wort: f.notaus ? "Not-Aus" : art ? LADEART_WORTE[art] : FOX_WORTE[w.foxwallbox_status] || WALLBOX_WORTE[status] || STRICH },
      inhalt, breit: false };
  }

  // Das Fenster Ladestand (seit 0.12.0): je Quelle ihr Wert, ihre Reichweite und wann er kam (_ladestandQuellen); die im Bild steht oben.
  _ladestandTeile() {
    const k = this._karte, f = k._fox(), { w } = k._lesestand();
    const { ls, im, quellen } = k._ladestandQuellen(w, f);
    const symbol = { schaetzung: "verlauf", appskala: "zaehler", app: "auto", tibber: "funk", wallbox: "ladesaeule" };
    const zeilen = [...quellen.filter((q) => q.art === im), ...quellen.filter((q) => q.art !== im)].map((q) => `<div class="pzeile2${q.art === im ? " an" : q.wert === null ? " aus" : ""}" data-quelle="${q.art}">
      ${ic(symbol[q.art], q.art === im ? "an" : "")}<div><b>${schutz(q.name)}${q.art === im ? " · im Bild" : ""}</b><small>${schutz(q.wann)}</small></div>
      <span class="pwort"><b>${schutz(q.wert === null ? STRICH : `${komma(q.wert, 1)} %`)}</b>${q.km !== null ? ` ${schutz(`${Math.round(q.km)} km`)}` : ""}</span></div>`).join("");
    const gross = ls.soc === null ? STRICH : `${ls.geschaetzt ? "≈" : ""}${ladestandZahl(ls.soc)} %${ls.km !== null && ls.km !== undefined ? ` · ${Math.round(ls.km)} km` : ""}`;
    const anzeige = quellen.some((q) => q.art === "appskala") ? '<div class="phinweis leise">Die Schätzung rechnet auf der Skala des Displays, wie Tibber. Die App im Auto zeigt bei kaltem Akku einige Punkte weniger: Auf ihrer Skala ist es die Schätzung minus den Versatz, neu gemessen bei jedem frischen Paar aus Tibber und App.</div>' : "";
    const inhalt = `<div class="pliste zeilen">${zeilen}</div>${im === "schaetzung" ? `<div class="phinweis leise">Die Schätzung nimmt den letzten echten Wert und rechnet mit den kWh der Wallbox weiter, bis wieder ein echter Wert kommt.</div>` : ""}${anzeige}${this._handHtml(ls)}`;
    return { teil: "car", name: "Ladestand", unter: gross, label: "Ladestand", symbol: "akku", chip: ls.geschaetzt ? { klasse: "an", wort: "geschätzt" } : null, inhalt, breit: false };
  }

  // Seit 0.20.2 (16.12.2026, Betreiber: „Ja bitte einbauen“) unten im Fenster Ladestand: den Ladestand von Hand setzen, nur wenn HA FOXhomes
  // Dienst foxhome.ladestand_setzen kennt (FOXhome meldet ihn nur mit dem Auto an; Prozent auf der Skala des Displays, wie die Schätzung
  // rechnet). − und + gehen einen Punkt weiter, vom Wunsch aus, sonst vom Ladestand im Bild (ladestandZahl); ohne ihn beginnt der erste Tipp
  // bei 50. Gesetzt wird nur durch Halten von „Setzen“: genau ein Aufruf mit dem Wert, der dabei zu sehen war (er steht im Knopf,
  // data-wert="hand:61"; ändert er sich unter dem Finger, bricht das Halten ab, _haltPruefen). Nach dem Setzen steht der Wert, bis der
  // Ladestand im Bild ihn zeigt, höchstens POPUP_ZEITEN.hand_ms; eine Ablehnung lässt den Wunsch stehen, der Grund steht im Hinweis.
  _handDienst() {
    const d = this._hass && this._hass.services;
    return Boolean(d && d.foxhome && d.foxhome.ladestand_setzen);
  }

  _handWert(ls) {
    const w = this._handWunsch, zahl = ls && ls.soc !== null && ls.soc !== undefined ? ladestandZahl(ls.soc) : null;
    if (w && w.gesendet && (zahl === w.v || Date.now() > w.bis)) this._handWunsch = null;
    return this._handWunsch ? this._handWunsch.v : zahl;
  }

  _handHtml(ls) {
    if (!this._handDienst()) return "";
    const v = this._handWert(ls), wunsch = Boolean(this._handWunsch);
    const h = this._halt && String(this._halt.schloss).startsWith("hand:") ? this._halt : null;
    const setzen = v === null ? `<span class="pknopf still" aria-disabled="true">${ic("akku")}Setzen</span>`
      : `<button type="button" class="pknopf halten${h ? " haelt" : ""}${h && h.voll ? " voll" : ""}${this._sendet === "hand" ? " sendet" : ""}" data-halten="press" data-wert="hand:${v}"
          style="--halten:${POPUP_ZEITEN.halten_ms}ms" aria-label="${schutz(`Ladestand auf ${v} % setzen: gedrückt halten`)}">${ic("akku")}Setzen</button>`;
    return `<div class="pliste" data-hand><div class="psoll${wunsch ? " wunsch" : ""}" data-soll="hand"><span>Von Hand</span>
        <button type="button" class="pknopf zweit rund" data-aktion="hand" data-wert="-1" aria-label="ein Punkt weniger"${v !== null && v <= 0 ? " disabled" : ""}>−</button>
        <b>${v === null ? STRICH : schutz(`${v} %`)}</b>
        <button type="button" class="pknopf zweit rund" data-aktion="hand" data-wert="1" aria-label="ein Punkt mehr"${v !== null && v >= 100 ? " disabled" : ""}>+</button></div>
      <div class="preihe">${setzen}</div></div>
      <div class="phinweis leise" data-hand-hinweis>Zeigt das Display im Auto etwas anderes, stell hier seinen Wert ein und halte „Setzen“, bis der Knopf voll ist. FOXhome rechnet dann von dort weiter.</div>`;
  }

  _handSchritt(wert) {
    const r = Number(wert);
    if (!this._handDienst() || ![1, -1].includes(r)) return;
    const k = this._karte, { ls } = k._ladestandQuellen(k._lesestand().w, k._fox());
    const von = this._handWert(ls);
    const neu = von === null ? 50 : Math.min(100, Math.max(0, von + r));
    if (neu === von) return;
    this._handWunsch = { v: neu, gesendet: false, bis: 0 };
    this._zeichnen();
  }

  async _handSetzen(h) {
    const v = Number(String(h.schloss).slice(5));
    if (h.befehl !== "press" || !Number.isInteger(v) || v < 0 || v > 100) return;
    if (!this._handDienst()) {
      this._hinweisSetzen("Ladestand setzen: FOXhome bietet das gerade nicht an – nicht gesendet");
      return;
    }
    const r = await this._rufen("foxhome", "ladestand_setzen", { prozent: v }, { merken: "hand" });
    if (!r.ok) return;
    this._handWunsch = { v, gesendet: true, bis: Date.now() + POPUP_ZEITEN.hand_ms };
    this._uhr("hand", POPUP_ZEITEN.hand_ms + 20, () => this._zeichnen());
    this._hinweisSetzen(`Ladestand auf ${v} % gesetzt`);
  }

  // Das Fenster Wallbox (seit 0.12.0, 03.11.: was die Wallbox heute gemacht hat): was die Box
  // meldet, ihr Licht und die Wechsel seit Mitternacht.
  _wallboxTeile() {
    const k = this._karte, { w, katalog } = k._lesestand(), uhr = k._uhr();
    if (!w) return { teil: "car", name: "Wallbox", unter: "", label: "Wallbox", symbol: "funk", chip: null, inhalt: `<div class="phinweis leise">FOXhome liest noch nicht.</div>`, breit: false };
    const { status, erreichbar } = k._lage(w);
    const inhalt = `<div class="pliste zeilen">${k._wallboxZeilen(w)}</div><div class="abschnitt">Heute</div>${k._heuteListe(katalog, uhr)}`;
    return { teil: "car", name: "Wallbox", unter: FOX_LANG[w.foxwallbox_status] || WALLBOX_LANG[status] || status || "nicht erreichbar", label: "Wallbox", symbol: "funk",
      chip: { klasse: erreichbar ? "laeuft" : "offline", wort: erreichbar ? "online" : "offline" }, inhalt, breit: false };
  }

  // Das Fenster Standort (seit 0.18.8): oben die Karte, darunter der Ort und seit wann, der Ladestand beim Abstellen und, beim
  // Parkplatz, dass es nicht live ist. Ohne HAs Kartenbausteine (oder wenn die Karte nicht gebaut werden konnte) ein Knopf, der HAs
  // eigenes Fenster des Trackers oeffnet; das zeigt ihn ebenfalls auf einer Karte. Seit 0.18.13 vom Tracker: faehrt er, "faehrt gerade"
  // mit dem Tempo und der Marke "faehrt", ohne Ladestand beim Abstellen; der km-Stand mit der Zeit seiner letzten Meldung; statt "nicht
  // live" die letzte Meldung und wie oft er meldet.
  _standortTeile() {
    const k = this._karte, { ids, s: gelesen } = k._standortLage();
    const s = gelesen || { id: ids.tracker, quelle: "tracker", ort: null, um: null, soc: null, faehrt: false, tempo: null, stand: null, km: null };
    const seit = s.um === null ? null : messzeitText(k._zone, s.um, k._uhr().datum);
    const stand = s.stand === null ? null : messzeitText(k._zone, s.stand, k._uhr().datum);
    const tempo = s.tempo !== null ? `${s.tempo} km/h` : STRICH;
    const parkplatz = s.quelle === "parkplatz";
    const bausteine = typeof window !== "undefined" && typeof window.loadCardHelpers === "function";
    const karte = bausteine && !this._karteFehler ? `<div class="pkarte" data-karte="${schutz(s.id)}" data-eigen></div>`
      : `<div class="pkarte"><div class="pkeinbild"><span>Karte nicht verfügbar${this._karteFehler ? ` (${schutz(this._karteFehler.slice(0, 80))})` : ""}</span>
        <button type="button" class="pknopf zweit" data-aktion="karte-ha">In HA zeigen</button></div></div>`;
    const wann = s.um === null ? "ohne Zeit" : `abgestellt ${zeitText(k._zone, s.um, true)}`;
    // Seit 0.18.17 die Spannungen des Trackers, je eine Zeile, wenn HA den Sensor kennt; ohne Wert (kurz, wenn Traccar einen Befehl
    // beantwortet) ein Strich. Die 12-V-Spannung mit einer, der Pufferakku mit zwei Nachkommastellen.
    const volt = (id) => { const z = id && k._hass ? k._hass.states[id] : null; return z ? { v: rohZahl(z.state) } : null; };
    const spannung = (art, name, klein, x, stellen) => (x ? `<div class="pzeile2" data-standort="${art}">${ic("akku")}<div><b>${name}</b><small>${klein}</small></div>
        <span class="pwort"><b>${x.v === null || x.v <= 0 ? STRICH : `${komma(x.v, stellen)} V`}</b></span></div>` : "");
    const spannungen = spannung("bord", "12-V-Batterie", "im Stand die Batterie, beim Fahren die Ladespannung", volt(ids.bord), 1)
      + spannung("trackerakku", "Tracker-Akku", "voll etwa 4,0–4,1 V", volt(ids.akku), 2);
    // Seit 0.18.67 der Auto-Waechter: an mit einem Tipp, aus durch Halten; ohne den Schalter keine Zeile.
    const wa = k._waechter();
    const haltW = this._halt && this._halt.schloss === "waechter" ? this._halt : null;
    const waechter = !wa ? "" : `<div class="pzeile2${wa.an ? " an wacht" : wa.unbekannt ? " aus" : ""}" data-standort="waechter">${ic("glocke", wa.an ? "an" : "")}
        <div><b>${wa.an ? "Auto-Wächter an" : "Auto-Wächter"}</b><small>${schutz(wa.unbekannt ? "nicht erreichbar" : wa.an
          ? `seit ${messzeitText(k._zone, wa.seit, k._uhr().datum) || STRICH}` : "meldet, wenn das Auto losfährt")}</small></div>
        ${wa.unbekannt ? "" : wa.an ? `<button type="button" class="pknopf klein zweit halten${haltW ? " haelt" : ""}${haltW && haltW.voll ? " voll" : ""}" data-anzeige="auto"
          data-wert="waechter" data-halten="turn_off" style="--halten:${POPUP_ZEITEN.halten_ms}ms" aria-label="Auto-Wächter ausschalten: gedrückt halten">${ic("kreuz")}<span>Ausschalten</span></button>`
          : `<button type="button" class="pknopf klein" data-aktion="waechter" data-wert="turn_on">${ic("glocke")}<span>Einschalten</span></button>`}</div>`;
    const zeilen = `<div class="pliste zeilen"><div class="pzeile2${s.ort ? " an" : " aus"}" data-standort="ort">${ic("ort", s.ort ? "an" : "")}
        <div><b>${schutz(s.ort || "Ort unbekannt")}</b><small>${schutz(s.faehrt ? "fährt gerade" : wann)}</small></div><span class="pwort"><b>${s.faehrt ? schutz(tempo) : seit ? `seit ${schutz(seit)}` : STRICH}</b></span></div>
      ${waechter}
      ${s.zuendung !== null ? `<div class="pzeile2${s.zuendung ? " an" : ""}" data-standort="zuendung">${ic("blitz", s.zuendung ? "an" : "")}<div><b>${s.zuendung ? "Zündung an" : "Zündung aus"}</b><small>vom Tracker</small></div>
        <span class="pwort"><b>${s.zuendungUm === null ? STRICH : `seit ${schutz(messzeitText(k._zone, s.zuendungUm, k._uhr().datum) || STRICH)}`}</b></span></div>` : ""}
      ${s.km !== null ? `<div class="pzeile2" data-standort="km">${ic("zaehler")}<div><b>km-Stand</b><small>${schutz(stand ? `Tracker · Stand ${stand}` : "Tracker")}</small></div>
        <span class="pwort"><b>${schutz(`${komma(s.km, 1)} km`)}</b></span></div>` : ""}
      ${spannungen}
      ${ids.merkzettel && !s.faehrt ? `<div class="pzeile2" data-standort="ladestand">${ic("akku")}<div><b>Ladestand beim Abstellen</b><small>aus dem Fahrtenbuch</small></div>
        <span class="pwort"><b>${s.soc === null ? STRICH : `${ladestandZahl(s.soc)} %`}</b></span></div>` : ""}</div>`;
    const hinweis = parkplatz ? '<div class="phinweis leise">Stand vom Ende der letzten Fahrt, nicht live.</div>'
      : `<div class="phinweis leise">${schutz(`${stand ? `Letzte Meldung des Trackers ${stand}. ` : ""}Er ist dauerhaft verbunden, mit Zündung meldet er alle paar Sekunden.`)}</div>`;
    return { teil: "car", name: "Standort", unter: s.faehrt ? `fährt${s.tempo !== null ? ` · ${tempo}` : ""}` : s.ort ? `${standortText(s)}${seit ? ` · seit ${seit}` : ""}` : "Ort unbekannt",
      label: "Standort", symbol: "ort", chip: parkplatz ? { klasse: "", wort: "letzte Fahrt" } : s.faehrt ? { klasse: "laeuft", wort: "fährt" } : null,
      inhalt: `${karte}${zeilen}${wa ? '<div class="phinweis leise">Der Auto-Wächter meldet ans Handy, wenn das Auto eingeschaltet wird, fährt und wieder ausgeht, mit Dauer und km. Ist das Auto wieder zu Hause, schaltet er sich selbst aus. Ausschalten: den Knopf gedrückt halten.</div>' : ""}${hinweis}`, breit: true };
  }

  // HAs Karte im Fenster (seit 0.18.8), gebaut ueber window.loadCardHelpers (setzt jedes Dashboard, ha-panel-lovelace.ts), einmal je
  // Fenster und vom Neuzeichnen verschont (data-eigen). Seit Frontend 2026 liest sie Zustaende, Sprache und Verbindung nicht aus hass,
  // sondern aus Kontexten, die HAs Wurzel <home-assistant> anbietet (Lit Context: ein Ereignis context-request, das nach oben laeuft;
  // gelesen im Frontend 20261028.4 von HA 2026.11.0, hui-map-card.ts und ha-map.ts). Das Fenster haengt am document.body neben dieser
  // Wurzel, dort kaeme keine Anfrage an. Darum reicht das Fenster jede Anfrage aus seinem Inneren an die Karte weiter, die es geoeffnet
  // hat und die im Baum von HA steht; dort beantworten sie dieselben Anbieter wie fuer jede andere Karte. hass bekommt sie dazu (aeltere
  // Fassungen lesen es noch). Scheitert der Bau, zeigt das Fenster den Knopf zu HAs eigenem Fenster.
  _karteEinsetzen() {
    const platz = this.isConnected && this.shadowRoot ? this.shadowRoot.querySelector("[data-karte]") : null;
    if (!platz) return;
    if (!this._kontextBruecke) {
      this._kontextBruecke = (e) => {
        const karte = this._karte;
        if (!karte || !karte.isConnected) return;
        e.stopPropagation();
        const weiter = new Event("context-request", { bubbles: true, composed: true });
        // Seit 0.18.18 sieht die Karte die Zustaende mit dem Logo der Marke am Geraet der Karte (mitMarker), bei jeder Meldung von HA neu.
        const callback = e.context === "states" && typeof e.callback === "function"
          ? (wert, abmelden) => e.callback(mitMarker(wert, this._karteId, markeMarker(autoIcon(this._karte && this._karte._config), () => this._zeichnen())), abmelden) : e.callback;
        Object.assign(weiter, { context: e.context, contextTarget: e.contextTarget || e.composedPath()[0], callback, subscribe: e.subscribe });
        karte.dispatchEvent(weiter);
      };
      this.shadowRoot.addEventListener("context-request", this._kontextBruecke);
    }
    const id = platz.getAttribute("data-karte");
    if (this._karteEl && this._karteId === id) {
      const bild = markeMarker(autoIcon(this._karte && this._karte._config), () => this._zeichnen());
      this._karteEl.hass = this._hass && bild ? { ...this._hass, states: mitMarker(this._hass.states, id, bild) } : this._hass;
      if (platz.firstElementChild !== this._karteEl) platz.replaceChildren(this._karteEl);
      return;
    }
    // Hoechstens ein Versuch je Fenster: scheitert er, zeigt das Fenster den Ersatz, und kein Neuzeichnen baut wieder.
    if (this._karteLaedt || this._karteVersucht) return;
    this._karteVersucht = true;
    this._karteLaedt = Promise.resolve()
      .then(() => window.loadCardHelpers())
      .then((h) => {
        const el = h.createCardElement(standortKarte(id));
        el.layout = "grid";
        this._karteEl = el;
        this._karteId = id;
      })
      .catch((f) => {
        this._karteFehler = String((f && f.message) || f || "Fehler");
      })
      .then(() => {
        this._karteLaedt = null;
        this._zeichnen();
      });
  }

  // Seit 0.18.67 der Auto-Waechter: Einschalten mit einem Tipp, genau ein input_boolean.turn_on, nur aus "aus"; aus geht nur durch Halten.
  _waechterAn(wert) {
    const wa = this._karte._waechter();
    if (!wa) return;
    if (wa.unbekannt || wa.an || wert !== "turn_on") {
      this._hinweisSetzen(wa.unbekannt ? "Auto-Wächter: nicht erreichbar – nicht gesendet" : "Auto-Wächter: ist schon an – nicht gesendet");
      return;
    }
    this._rufen(...einstellungDienst(wa.id, "an"), { merken: wa.id });
  }

  // Ohne Karte im Fenster: HAs eigenes Fenster des Trackers, angestossen von der Karte, die im Baum von HA steht; das hier schliesst.
  _karteHa() {
    const k = this._karte, { ids, s } = k._standortLage(), id = s ? s.id : ids.tracker;
    this.schliessen();
    k.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId: id }, bubbles: true, composed: true }));
  }

  _aktion(aktion, wert) {
    if (String(aktion).startsWith("vk-")) return this._vkAktion(aktion, wert);
    if (aktion === "lp-modus") return this._lpAktion(wert);
    if (aktion === "karte-ha") return this._karteHa();
    if (aktion === "waechter") return this._waechterAn(wert);
    if (aktion === "hand") return this._handSchritt(wert);
    if (aktion === "leistung") this._schritt(Number(wert));
    else if (aktion === "ziel") this._zielSchritt(wert);
  }

  // Eine Ampere-Stufe weiter, vom Wunsch aus, sonst vom Eingestellten; liegt das zwischen zwei Stufen, zur naechsten.
  _schritt(richtung) {
    const f = this._karte._fox();
    if (!f.leistung || ![1, -1].includes(richtung)) return;
    const stufen = this._karte._stufen(f);
    const wunsch = this._wunschJetzt(f);
    const von = wunsch !== null ? wunsch : f.leistung.w;
    if (von === null) return;
    const ziel = richtung > 0 ? stufen.find((s) => s.w > von + 0.5) : [...stufen].reverse().find((s) => s.w < von - 0.5);
    if (!ziel) return;
    this._wunsch = { w: ziel.w, gesendet: false };
    this._uhr("leistung", POPUP_ZEITEN.soll_ms, () => this._leistungSenden());
    this._zeichnen();
  }

  _leistungSenden() {
    const f = this._karte._fox(), w = this._wunsch;
    if (!w || !f.leistung) return;
    const gilt = this._karte._stufen(f).some((s) => Math.abs(s.w - w.w) < 0.5);
    if (!gilt || (f.leistung.w !== null && Math.abs(f.leistung.w - w.w) < 0.5)) {
      this._wunsch = null;
      if (!gilt) this._hinweisSetzen(`Ladeleistung: ${leistung(w.w)} ist keine Stufe mehr – nicht gesendet`);
      this._zeichnen();
      return;
    }
    Object.assign(w, { gesendet: true, bis: Date.now() + 10000 });
    this._rufen("number", "set_value", { entity_id: f.leistung.id, value: w.w }, { merken: f.leistung.id }).then((r) => {
      if (!r.ok && this._wunsch === w) this._wunsch = null;
      this._zeichnen();
    });
  }

  // Der Wunsch, solange er gilt: bis er gesendet ist und HA ihn meldet, hoechstens 10 s danach.
  _wunschJetzt(f) {
    const w = this._wunsch;
    if (!w) return null;
    if (w.gesendet && ((f.leistung && f.leistung.w !== null && Math.abs(f.leistung.w - w.w) < 0.5) || Date.now() > w.bis)) {
      this._wunsch = null;
      return null;
    }
    return w.w;
  }

  // Der Ladeplan (seit 0.18.48) oben im Fenster Laden und im Fenster "Wann laden?": drei Knoepfe, ein Tipp gilt sofort (wie im Push;
  // Start, Pause und Beenden bleiben Halten). "Zur Abfahrt" nur mit einer Abfahrt in der Zukunft, darunter der Start des Wallbox-Chats.
  // Nur solange ein Auto steckt.
  _ladeplanHtml(gross) {
    const k = this._karte, lp = k._ladeplan();
    if (!lp || lp.steckt !== true) return "";
    const f = k._fox(), ziel = f.ziel && f.ziel.wert !== null ? Math.round(f.ziel.wert) : null;
    const gewaehlt = this._lpGewaehlt(lp);
    const startUhr = lp.start !== null ? zeitText(k._zone, lp.start, false) : null;
    const unter = { sofort: ziel !== null ? `jetzt bis ${ziel} %` : "jetzt",
      abfahrt: lp.abfahrt === null ? "keine Abfahrt geplant" : `${k._vorklimaWann(lp.abfahrt)}${startUhr ? `, Start ${startUhr}` : ""}`,
      nicht: "nur klimatisieren" };
    const knoepfe = LADEPLAN_WAHL.map((x) => {
      const aus = (x.modus === "abfahrt" && lp.abfahrt === null) || (lp.optionen.length > 0 && !lp.optionen.includes(x.modus));
      return `<button type="button" class="lpwahl${this._sendet === lp.id && gewaehlt === x.modus ? " sendet" : ""}" data-aktion="lp-modus" data-wert="${x.modus}" aria-pressed="${gewaehlt === x.modus}"${aus ? " disabled" : ""}>${ic(x.symbol)}<b>${schutz(x.wort)}</b><small>${schutz(unter[x.modus])}</small></button>`;
    }).join("");
    const hinweis = lp.modus === "offen" && !gross ? '<div class="phinweis">Noch keine Antwort. Ohne Antwort lädt die Box nicht, sie gibt nur für die Klimatisierung frei.</div>' : "";
    return `<div class="lpblock${gross ? " gross" : ""}">${gross ? "" : '<small class="lpkopf">Wann laden?</small>'}<div class="lpreihe">${knoepfe}</div>${hinweis}</div>`;
  }

  // Das Fenster "Wann laden?" (seit 0.18.48): oeffnet sich an der Wand von selbst (_ladefrage der Uebersicht), oben der Ladestand mit Ziel,
  // darunter gross die drei Knoepfe.
  _ladefrageTeile() {
    const k = this._karte, f = k._fox(), { w } = k._lesestand();
    const ls = w ? k._ladestand(w, f, true) : { soc: null };
    const ziel = f.ziel && f.ziel.wert !== null ? Math.round(f.ziel.wert) : null;
    const stand = ls.soc === null ? "" : `${ls.geschaetzt ? "≈" : ""}${ladestandZahl(ls.soc)} %${ziel !== null ? ` → Ziel ${ziel} %` : ""}`;
    const inhalt = `${this._ladeplanHtml(true)}
      <div class="phinweis leise">Ohne Antwort lädt die Box nicht, sie gibt nur für die Klimatisierung frei. Die Antwort gilt sofort und überall; ändern geht jederzeit in FOXcar unter Laden. Das Fenster geht nach einer Antwort von selbst zu, spätestens 30 Minuten nach dem Anstecken.</div>`;
    return { teil: "car", name: "Wann laden?", unter: `${k._autoName} angesteckt${stand ? ` · ${stand}` : ""}`, label: "Wann laden?", symbol: "ladesaeule",
      chip: { klasse: "geplant", wort: "Frage offen" }, inhalt, breit: false };
  }

  // Was gewaehlt ist: der Wunsch, bis HA den neuen Modus meldet, hoechstens 10 s; sonst der Modus von HA.
  _lpGewaehlt(lp) {
    const w = this._lpWunsch;
    if (w && (lp.modus === w.modus || Date.now() > w.bis)) this._lpWunsch = null;
    return this._lpWunsch ? this._lpWunsch.modus : lp.modus;
  }

  // Ein Tipp: genau ein input_select.select_option an den Lademodus, nur fuer eine der drei Antworten, die gerade geht und nicht schon gilt.
  _lpAktion(wert) {
    const lp = this._karte._ladeplan();
    const x = LADEPLAN_WAHL.find((y) => y.modus === wert);
    if (!lp || lp.steckt !== true || !x || (wert === "abfahrt" && lp.abfahrt === null) || (lp.optionen.length > 0 && !lp.optionen.includes(wert))) return;
    if (this._lpGewaehlt(lp) === wert) return;
    const w = { modus: wert, bis: Date.now() + 10000 };
    this._lpWunsch = w;
    this._uhr("lpwunsch", 10020, () => this._zeichnen());
    this._rufen(...einstellungDienst(lp.id, "wahl", wert), { merken: lp.id }).then((r) => {
      if (!r.ok && this._lpWunsch === w) this._lpWunsch = null;
      this._zeichnen();
    });
  }

  // "Wann laden?" geht nicht nach einer Minute ohne Beruehrung zu, sondern zur Frist, die die Uebersicht mitgibt (30 min nach dem Anstecken).
  _zeitlimitMs() {
    return this._was === "ladefrage" && this._zeitlimitBis ? Math.max(1000, this._zeitlimitBis - Date.now()) : super._zeitlimitMs();
  }

  // Das Fenster Vorklimatisierung (seit 0.18.41, 23.11.: wie im Auto zwei Zeiten mit ihren Wiederholungen):
  // je Zeit an/aus, die Uhrzeit (ein
  // Tipp zeigt Stunden und Minuten zum Antippen) und die Wochentage; darunter der Vorlauf mit − und +, der Zustand und dass die gleiche
  // Zeit im Auto stehen muss. Uhrzeit, Tage und Vorlauf stehen sofort da und gehen eine Sekunde nach dem letzten Tipp hinaus, an/aus sofort.
  // Die Uhrzeit bewusst ohne Eingabefeld: das Fenster gleicht beim Neuzeichnen ab (abgleichen), ein natives
  // Feld verloere dabei Eingabe oder Stand; so geht sie mit zwei Tipps auch an der Wand. Nur auf einen Tipp geht etwas hinaus.
  _vorklimaTeile() {
    const k = this._karte, v = k._vorklima();
    if (!v) return { teil: "car", name: "Vorklimatisierung", unter: "", label: "Vorklimatisierung", symbol: "thermometer", chip: null,
      inhalt: '<div class="phinweis leise">HA kennt die Vorklimatisierung nicht.</div>', breit: false };
    this._vk = this._vk || {};
    const zeilen = v.zeiten.map((z) => {
      const w = this._vkWunsch(z), offen = this._vkWahl === z.nr;
      const hh = w.h === null ? "––" : zwei(w.h), mm = w.m === null ? "––" : zwei(w.m);
      const tage = WOCHE_KURZ.map((tg, i) => `<button type="button" class="vktag" data-aktion="vk-tag" data-wert="${z.nr}:${i + 1}" aria-pressed="${w.tage.includes(String(i + 1))}"${z.idTage ? "" : " disabled"}>${tg}</button>`).join("");
      const wahl = offen ? `<div class="vkwahl" data-vkwahl="${z.nr}"><small>Stunde</small><div class="vkraster">${Array.from({ length: 24 }, (_, h) => `<button type="button" data-aktion="vk-stunde" data-wert="${z.nr}:${h}" aria-pressed="${w.h === h}">${zwei(h)}</button>`).join("")}</div>
        <small>Minute</small><div class="vkraster">${Array.from({ length: 12 }, (_, i) => i * 5).map((m) => `<button type="button" data-aktion="vk-minute" data-wert="${z.nr}:${m}" aria-pressed="${w.m === m}">${zwei(m)}</button>`).join("")}</div></div>` : "";
      return `<div class="vkzeit${z.an ? " an" : ""}${w.wunsch ? " wunsch" : ""}" data-vk="${z.nr}">
        <div class="vkkopf"><button type="button" class="vkschalter${this._sendet === z.idAn ? " sendet" : ""}" data-aktion="vk-an" data-wert="${z.nr}" role="switch" aria-checked="${z.an}" aria-label="Zeit ${z.nr} ${z.an ? "ausschalten" : "einschalten"}"><i></i></button>
          <div><b>Zeit ${z.nr}</b><small>${schutz(z.an ? vorklimaTage(w.tage) : "aus")}</small></div>
          <button type="button" class="vkuhr${offen ? " offen" : ""}" data-aktion="vk-uhr" data-wert="${z.nr}" aria-expanded="${offen}" aria-label="Uhrzeit von Zeit ${z.nr} ändern">${hh}:${mm}</button></div>
        <div class="vktage">${tage}</div>${wahl}</div>`;
    }).join("");
    const vl = v.vorlauf, vw = this._vkVorlaufWunsch(vl), vwert = vw !== null ? vw : vl ? vl.wert : null;
    const frei = v.abfahrt !== null && vwert !== null ? zeitText(k._zone, v.abfahrt - vwert * 60000, false) : null;
    const unten = vl && vl.min !== null ? vl.min : 15, oben = vl && vl.max !== null ? vl.max : 120;
    const sm = vl && vl.schritt > 0 ? vl.schritt : 5, schrittWort = sm === 1 ? "eine Minute" : sm === 5 ? "fünf Minuten" : `${komma(sm, 0)} Minuten`;
    const vorlauf = vl ? `<div class="pliste"><div class="psoll${vw !== null ? " wunsch" : ""}" data-soll="vorlauf"><span>Box frei vor der Abfahrt${frei ? `<small>ab ${schutz(frei)}</small>` : ""}</span>
        <button type="button" class="pknopf zweit rund" data-aktion="vk-vorlauf" data-wert="-1" aria-label="${schrittWort} weniger"${vwert !== null && vwert <= unten ? " disabled" : ""}>−</button>
        <b>${schutz(vwert === null ? STRICH : `${Math.round(vwert)} min`)}</b>
        <button type="button" class="pknopf zweit rund" data-aktion="vk-vorlauf" data-wert="1" aria-label="${schrittWort} mehr"${vwert !== null && vwert >= oben ? " disabled" : ""}>+</button></div></div>` : "";
    const wann = k._vorklimaWann(v.abfahrt);
    const lang = VORKLIMA_LANG[v.status];
    const inhalt = `<div class="vkzeiten">${zeilen}</div>${vorlauf}
      ${lang ? `<div class="phinweis${v.status === "nicht_angesteckt" ? "" : " leise"}">${schutz(lang)}</div>` : ""}
      <div class="phinweis leise">Die gleiche Zeit muss im Auto stehen (Abfahrtszeit mit Klimatisierung). FOXhome kann die Zeiten im Auto weder lesen noch setzen; es gibt nur die Wallbox frei, damit der Strom aus dem Haus kommt.</div>`;
    return { teil: "car", name: "Vorklima", unter: wann ? `nächste Abfahrt ${wann}` : "keine Zeit an",
      label: "Vorklimatisierung", symbol: "thermometer", chip: v.status !== "aus" ? { klasse: VORKLIMA_CHIP[v.status] || "", wort: VORKLIMA_WORT[v.status] || v.status } : null, inhalt, breit: false };
  }

  // Was fuer eine Zeit gerade gilt: der Wunsch (Uhrzeit, Tage), bis HA ihn meldet, hoechstens 10 s nach dem Senden; sonst HAs Wert.
  _vkWunsch(z) {
    const w = (this._vk && this._vk[z.nr]) || {};
    const gilt = (feld, ha, gleich) => {
      const x = w[feld];
      if (!x) return { wert: ha, wunsch: false };
      if (x.gesendet && (gleich(x.wert, ha) || Date.now() > x.bis)) { delete w[feld]; return { wert: ha, wunsch: false }; }
      return { wert: x.wert, wunsch: true };
    };
    const zeit = gilt("zeit", { h: z.h, m: z.m }, (a, b) => a.h === b.h && a.m === b.m), tage = gilt("tage", z.tage, (a, b) => a === b);
    return { h: zeit.wert.h, m: zeit.wert.m, tage: tage.wert, wunsch: zeit.wunsch || tage.wunsch };
  }

  _vkAktion(aktion, wert) {
    const v = this._karte._vorklima();
    if (!v) return;
    this._vk = this._vk || {};
    if (aktion === "vk-vorlauf") return this._vkVorlaufSchritt(Number(wert), v.vorlauf);
    const [nrText, xText] = String(wert).split(":"), nr = Number(nrText), z = v.zeiten.find((x) => x.nr === nr);
    if (!z) return;
    if (aktion === "vk-an") return void this._rufen(...einstellungDienst(z.idAn, z.an ? "aus" : "an"), { merken: z.idAn });
    if (aktion === "vk-uhr") { this._vkWahl = this._vkWahl === nr ? null : nr; return this._zeichnen(); }
    const w = (this._vk[nr] = this._vk[nr] || {}), jetzt = this._vkWunsch(z), x = Number(xText);
    if (aktion === "vk-stunde" || aktion === "vk-minute") {
      const h = aktion === "vk-stunde" ? x : jetzt.h === null ? 0 : jetzt.h, m = aktion === "vk-minute" ? x : jetzt.m === null ? 0 : jetzt.m;
      if (!(Number.isInteger(h) && h >= 0 && h <= 23 && Number.isInteger(m) && m >= 0 && m <= 59)) return;
      w.zeit = { wert: { h, m }, gesendet: false };
      this._uhr(`vkzeit${nr}`, POPUP_ZEITEN.soll_ms, () => this._vkSenden(nr, "zeit"));
    } else if (aktion === "vk-tag" && z.idTage && Number.isInteger(x) && x >= 1 && x <= 7) {
      const d = String(x), neu = jetzt.tage.includes(d) ? jetzt.tage.split("").filter((c) => c !== d) : [...jetzt.tage.split(""), d];
      w.tage = { wert: [...new Set(neu)].sort().join(""), gesendet: false };
      this._uhr(`vktage${nr}`, POPUP_ZEITEN.soll_ms, () => this._vkSenden(nr, "tage"));
    } else return;
    this._zeichnen();
  }

  _vkSenden(nr, feld) {
    const v = this._karte._vorklima(), z = v && v.zeiten.find((x) => x.nr === nr), w = this._vk && this._vk[nr] && this._vk[nr][feld];
    if (!z || !w) return;
    const gleich = feld === "zeit" ? w.wert.h === z.h && w.wert.m === z.m : w.wert === z.tage;
    if (gleich) { delete this._vk[nr][feld]; this._zeichnen(); return; }
    Object.assign(w, { gesendet: true, bis: Date.now() + 10000 });
    const id = feld === "zeit" ? z.idZeit : z.idTage;
    const dienst = feld === "zeit" ? einstellungDienst(id, "zeit", `${zwei(w.wert.h)}:${zwei(w.wert.m)}:00`) : einstellungDienst(id, "text", w.wert);
    this._rufen(...dienst, { merken: id }).then((r) => {
      if (!r.ok && this._vk[nr] && this._vk[nr][feld] === w) delete this._vk[nr][feld];
      this._zeichnen();
    });
  }

  _vkVorlaufSchritt(richtung, vl) {
    if (!vl || vl.wert === null || ![1, -1].includes(richtung)) return;
    const schritt = vl.schritt > 0 ? vl.schritt : 5, unten = vl.min !== null ? vl.min : 15, oben = vl.max !== null ? vl.max : 120;
    const wunsch = this._vkVorlaufWunsch(vl), von = wunsch !== null ? wunsch : vl.wert;
    const neu = Math.min(oben, Math.max(unten, Math.round((von + richtung * schritt) / schritt) * schritt));
    if (neu === von) return;
    this._vkVorlauf = { v: neu, gesendet: false };
    this._uhr("vkvorlauf", POPUP_ZEITEN.soll_ms, () => this._vkVorlaufSenden());
    this._zeichnen();
  }

  _vkVorlaufSenden() {
    const v = this._karte._vorklima(), vl = v && v.vorlauf, w = this._vkVorlauf;
    if (!vl || !w) return;
    if (vl.wert !== null && Math.abs(vl.wert - w.v) < 0.5) { this._vkVorlauf = null; this._zeichnen(); return; }
    Object.assign(w, { gesendet: true, bis: Date.now() + 10000 });
    this._rufen(...einstellungDienst(vl.id, "zahl", w.v), { merken: vl.id }).then((r) => {
      if (!r.ok && this._vkVorlauf === w) this._vkVorlauf = null;
      this._zeichnen();
    });
  }

  _vkVorlaufWunsch(vl) {
    const w = this._vkVorlauf;
    if (!w) return null;
    if (w.gesendet && ((vl && vl.wert !== null && Math.abs(vl.wert - w.v) < 0.5) || Date.now() > w.bis)) { this._vkVorlauf = null; return null; }
    return w.v;
  }

  // Das Fenster Ladeziel (seit 0.8.17): -/+ gehen einen Schritt des Reglers weiter (1 %), die Knoepfe darunter setzen einen
  // gaengigen Wert. Der Wunsch steht sofort da und geht eine Sekunde nach dem letzten Tipp als ein number.set_value an FOXevvcs
  // Ziel-SOC hinaus, wie die Ladeleistung; nur in den Grenzen des Reglers und nur, wenn er sich vom Eingestellten unterscheidet.
  // Beim Laden steht darunter, wann das Ziel erreicht ist.
  _zielTeile() {
    const f = this._karte._fox(), z = f.ziel || { wert: null };
    // Seit 0.18.54 mit dem Ziel im Auto nur zum Ansehen: das Auto beendet das Laden dort selbst, FOXhome stellt nichts.
    if (z.auto) {
      const fertigA = this._karte._zielFertig(), proA = (x) => (x === null ? STRICH : `${Math.round(x)} %`);
      const inhaltA = `<div class="pliste"><div class="psoll" data-soll="ziel"><span>Ladeziel</span><b>${schutz(proA(z.wert))}</b></div>
        <div class="phinweis leise">Das Ziel stellst du im Auto ein. Dort beendet das Auto das Laden selbst, FOXhome pausiert nicht.</div>
        ${fertigA ? `<div class="phinweis leise">erreicht ${schutz(fertigA.wann)}${fertigA.rest ? `, noch ${schutz(fertigA.rest)}` : ""}</div>` : ""}</div>`;
      return { teil: "car", name: "Ladeziel", unter: "im Auto eingestellt", label: "Ladeziel", symbol: "flagge", chip: null, inhalt: inhaltA, breit: false };
    }
    const wunsch = this._zielWunschJetzt(f), [unten, oben] = this._zielGrenzen(z);
    const v = wunsch !== null ? wunsch : z.wert;
    const pro = (x) => (x === null ? STRICH : `${Math.round(x)} %`);
    const schnell = ZIEL_SCHNELL.filter((x) => x >= unten && x <= oben).map((x) => `<button type="button" class="pknopf zweit klein"
      data-aktion="ziel" data-wert="=${x}" aria-pressed="${v !== null && Math.round(v) === x}">${x} %</button>`).join("");
    const fertig = this._karte._zielFertig();
    const inhalt = `<div class="pliste"><div class="psoll${wunsch !== null ? " wunsch" : ""}" data-soll="ziel"><span>Ladeziel</span>
        <button type="button" class="pknopf zweit rund" data-aktion="ziel" data-wert="-1" aria-label="ein Prozent weniger"${v !== null && v <= unten ? " disabled" : ""}>−</button>
        <b>${schutz(pro(v))}</b>
        <button type="button" class="pknopf zweit rund" data-aktion="ziel" data-wert="1" aria-label="ein Prozent mehr"${v !== null && v >= oben ? " disabled" : ""}>+</button></div>
      <div class="pmodi schnell">${schnell}</div>
      ${fertig ? `<div class="phinweis leise">erreicht ${schutz(fertig.wann)}${fertig.rest ? `, noch ${schutz(fertig.rest)}` : ""}</div>` : ""}</div>`;
    return { teil: "car", name: "Ladeziel", unter: `eingestellt ${pro(z.wert)}`, label: "Ladeziel", symbol: "flagge", chip: null, inhalt, breit: false };
  }

  _zielGrenzen(z) {
    return [z && z.min !== null && z.min !== undefined ? z.min : 1, z && z.max !== null && z.max !== undefined ? z.max : 100];
  }

  // -1/1 einen Schritt weiter vom Wunsch aus, sonst vom Eingestellten; "=80" genau dorthin. Gerundet auf den Schritt, in den Grenzen.
  _zielSchritt(wert) {
    const f = this._karte._fox(), z = f.ziel;
    if (!z || z.wert === null || z.auto) return;
    const [unten, oben] = this._zielGrenzen(z), schritt = z.schritt > 0 ? z.schritt : 1;
    const wunsch = this._zielWunschJetzt(f), von = wunsch !== null ? wunsch : z.wert;
    const genau = String(wert).startsWith("=");
    const roh = genau ? Number(String(wert).slice(1)) : [1, -1].includes(Number(wert)) ? von + Number(wert) * schritt : NaN;
    if (!Number.isFinite(roh)) return;
    const neu = Math.min(oben, Math.max(unten, Math.round(roh / schritt) * schritt));
    if (!genau && neu === von) return;
    this._zielWunsch = { v: neu, gesendet: false };
    this._uhr("ziel", POPUP_ZEITEN.soll_ms, () => this._zielSenden());
    this._zeichnen();
  }

  _zielSenden() {
    const f = this._karte._fox(), w = this._zielWunsch, z = f.ziel;
    if (!w || !z || z.auto) return;
    const [unten, oben] = this._zielGrenzen(z);
    if (w.v < unten || w.v > oben || (z.wert !== null && Math.abs(z.wert - w.v) < 0.5)) {
      this._zielWunsch = null;
      this._zeichnen();
      return;
    }
    Object.assign(w, { gesendet: true, bis: Date.now() + 10000 });
    this._rufen("number", "set_value", { entity_id: z.id, value: w.v }, { merken: z.id }).then((r) => {
      if (!r.ok && this._zielWunsch === w) this._zielWunsch = null;
      this._zeichnen();
    });
  }

  // Der Wunsch, solange er gilt: bis er gesendet ist und HA ihn meldet, hoechstens 10 s danach.
  _zielWunschJetzt(f) {
    const w = this._zielWunsch;
    if (!w) return null;
    if (w.gesendet && ((f.ziel && f.ziel.wert !== null && Math.abs(f.ziel.wert - w.v) < 0.5) || Date.now() > w.bis)) {
      this._zielWunsch = null;
      return null;
    }
    return w.v;
  }
}
// Seit 0.18.35 der Kalender von FOXsun (15.11., auch fuer die Prognose).
// Ein Monat, Montag zuerst; ein Tipp auf einen Tag zeigt seinen Zeitraum
// (Tag, Woche) oder bei der Prognose diesen Tag; fuer Monat die zwoelf Monate eines Jahres, fuer Jahr die Jahre. Was es nicht gibt, ist
// blass und geht nicht.
class FoxhomeKalenderPopup extends FoxhomePopup {
  static get NAME() {
    return "foxhome-kalender-popup";
  }

  get _anfang() {
    return "monat";
  }

  _imGewaehlten(datum) {
    const g = this._gewaehlt;
    if (this._zeitraum === "woche") return zeitraeumeZurueck("woche", datum, g) === 0;
    if (this._zeitraum === "monat") return datum.slice(0, 7) === g.slice(0, 7);
    if (this._zeitraum === "jahr") return datum.slice(0, 4) === g.slice(0, 4);
    return datum === g;
  }

  // Monat und Jahr ohne Tagesgitter: die zwoelf Monate eines Jahres oder die Jahre, die es gibt. Der Tag dahinter liegt immer im
  // Bereich (die Mitte des Monats oder Jahres, sonst sein Rand).
  _teileGrob() {
    const k = this._karte, im = (d) => (d < this._ab ? this._ab : d > this._bis ? this._bis : d);
    let inhalt;
    if (this._zeitraum === "jahr") {
      const von = Number(this._ab.slice(0, 4)), bis = Number(this._bis.slice(0, 4)), jahre = [];
      for (let j = von; j <= bis; j++) jahre.push(j);
      inhalt = `<div class="kgrob">${jahre.map((j) => `<button type="button" data-aktion="tag" data-wert="${im(`${j}-06-15`)}"${String(j) === this._gewaehlt.slice(0, 4) ? ' class="gewaehlt"' : ""}>${j}</button>`).join("")}</div>`;
    } else {
      const j = Number(this._monat.slice(0, 4));
      const monate = Array.from({ length: 12 }, (_, i) => `${j}-${String(i + 1).padStart(2, "0")}`);
      inhalt = `<div class="kmonat"><button type="button" data-aktion="monat" data-wert="${j - 1}-01" aria-label="voriges Jahr"${String(j - 1) < this._ab.slice(0, 4) ? " disabled" : ""}>${ic("zurueck")}</button>
        <b>${j}</b><button type="button" data-aktion="monat" data-wert="${j + 1}-01" aria-label="nächstes Jahr"${String(j + 1) > this._bis.slice(0, 4) ? " disabled" : ""}>${ic("vor")}</button></div>
        <div class="kgrob">${monate.map((mm, i) => { const geht = mm >= this._ab.slice(0, 7) && mm <= this._bis.slice(0, 7);
          return `<button type="button" data-aktion="tag" data-wert="${im(`${mm}-15`)}"${mm === this._gewaehlt.slice(0, 7) ? ' class="gewaehlt"' : ""}${geht ? "" : " disabled"}>${schutz(MONATE_LANG[i])}</button>`; }).join("")}</div>`;
    }
    return { teil: k.teil, symbol: "kalender", name: this._titel, unter: this._unter, inhalt, label: this._titel };
  }

  _teile() {
    if (this._zeitraum === "monat" || this._zeitraum === "jahr") return this._teileGrob();
    const k = this._karte, [j, m] = this._monat.split("-").map(Number);
    const erster = `${this._monat}-01`, vorne = (new Date(Date.UTC(j, m - 1, 1)).getUTCDay() + 6) % 7;
    const heute = ortsdatum(k._zone, k._uhr().datum);
    const tage = Array.from({ length: 42 }, (_, i) => tagPlus(erster, i - vorne));
    const knoepfe = tage.map((d) => {
      const geht = d >= this._ab && d <= this._bis;
      const klasse = `${d.slice(0, 7) !== this._monat ? "andere" : ""}${d === heute ? " heute" : ""}${this._imGewaehlten(d) ? " gewaehlt" : ""}`.trim();
      return `<button type="button" data-aktion="tag" data-wert="${d}"${klasse ? ` class="${klasse}"` : ""}${geht ? "" : " disabled"}>${Number(d.slice(8))}</button>`;
    }).join("");
    const vor = tagPlus(erster, -1).slice(0, 7), nach = tagPlus(erster, 31 + 7).slice(0, 7);
    const inhalt = `<div class="kmonat"><button type="button" data-aktion="monat" data-wert="${vor}" aria-label="voriger Monat"${vor < this._ab.slice(0, 7) ? " disabled" : ""}>${ic("zurueck")}</button>
      <b>${schutz(MONATE_LANG[m - 1])} ${j}</b>
      <button type="button" data-aktion="monat" data-wert="${tagPlus(`${this._monat}-28`, 7).slice(0, 7)}" aria-label="nächster Monat"${tagPlus(`${this._monat}-28`, 7).slice(0, 7) > this._bis.slice(0, 7) ? " disabled" : ""}>${ic("vor")}</button></div>
      <div class="kraster">${["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"].map((w) => `<span class="kwt">${w}</span>`).join("")}${knoepfe}</div>`;
    void nach;
    return { teil: k.teil, symbol: "kalender", name: this._titel, unter: this._unter, inhalt, label: this._titel };
  }

  _aktion(aktion, wert) {
    if (aktion === "monat" && /^\d{4}-\d{2}$/.test(wert)) {
      // Im Monatsraster blaettert der Knopf ein Jahr (Wert JJJJ-01), im Tagesgitter einen Monat.
      this._monat = wert;
      this._zeichnen();
    } else if (aktion === "tag" && /^\d{4}-\d{2}-\d{2}$/.test(wert) && wert >= this._ab && wert <= this._bis) {
      this._karte._kalenderWahl(this._ziel, wert);
      this.schliessen();
    }
  }
}

// Das Klingel-Popup (seit 0.18.57), Regeln im Abschnitt KLINGEL. Oben das Livebild der Haustuer, darunter "Türen öffnen" (nur durch Halten)
// und je Tuer eine Zeile.
const KLINGEL_STIL = `
:host { z-index: 1001; }
.klbild { position: relative; width: 100%; aspect-ratio: 4 / 3; overflow: hidden; border-radius: 12px; background: #0A0D12; border: 1px solid var(--rand); }
.klbild > .plive, .klbild > img, .klbild > .pkeinbild { width: 100%; height: 100%; aspect-ratio: auto; border-radius: 0; object-fit: cover; }
.kloeffnen { min-height: 66px; font-size: 1.12rem; gap: 10px; }
.kloeffnen .ic { width: 24px; height: 24px; }
.kltueren { display: grid; gap: 4px; font-size: .8rem; color: var(--leise); }
.kltueren .rot { color: var(--rot); }`;
class FoxhomeKlingelPopup extends mitHalten(FoxhomePopup) {
  static get NAME() {
    return "foxhome-klingel-popup";
  }

  // Oeffnet es ueber allem, ohne ein anderes Popup zu schliessen.
  static zeigen(karte, klingel, phase) {
    const p = document.createElement(this.NAME);
    Object.assign(p, { _karte: karte, _ausloeser: null, _klingel: klingel, _phase: phase });
    document.body.appendChild(p);
    return p;
  }

  connectedCallback() {
    const neu = !this.shadowRoot;
    super.connectedCallback();
    if (neu) this._haltAnmelden(this.shadowRoot);
  }

  disconnectedCallback() {
    this._haltAbmelden();
    for (const el of Object.values(this._live || {})) el.remove();
    this._live = {};
    super.disconnectedCallback();
  }

  // Keine Popup-Uhr: es folgt dem Helfer (aktiv).
  _zeitlimitMs() {
    return 0;
  }

  // X und Escape schliessen fuer diese Phase.
  schliessen() {
    KLINGEL.weg = this._phase;
    if (KLINGEL.popup === this) KLINGEL.popup = null;
    super.schliessen();
  }

  // Neu gezeichnet wird nur, wenn sich am Helfer, an der Kamera, an den Schloessern oder an der Verbindung etwas aendert; das Livebild bekommt
  // jeden Stand.
  aktualisieren() {
    for (const el of Object.values(this._live || {})) el.hass = this._hass;
    const merk = this._merkmal();
    if (merk === this._merk) return;
    this._merk = merk;
    this._zeichnen();
  }

  _merkmal() {
    const h = this._hass, k = this._klingel || { tueren: [] };
    if (!h || !h.states) return "";
    return `${[k.aktiv, k.kamera, ...k.tueren.map((x) => x.entity)].map((id) => { const s = id ? h.states[id] : null; return s ? `${s.state}|${s.last_changed}` : "-"; })
      .join(";")}|${h.connected !== false}`;
  }

  _klick(e) {
    if (this._klickGeschluckt()) return;
    super._klick(e);
  }

  _zeichnen() {
    super._zeichnen();
    FoxhomeHausPopup.prototype._liveEinsetzen.call(this);
    this._haltPruefen();
  }

  _teile() {
    const k = this._klingel || { name: "Haustür", tueren: [] }, h = this._hass;
    const st = (id) => (id && h && h.states ? h.states[id] : null);
    const s = st(k.aktiv);
    const um = s && ms(s.last_changed) !== null && this._karte ? zeitText(this._karte._zone, s.last_changed, false) : "";
    const bild = !k.kamera ? `<div class="pkeinbild">Kein Kamerabild eingetragen</div>`
      : liveMoeglich() ? `<div class="plive" data-live="${schutz(k.kamera)}" data-eigen></div>` : this._standbild(st(k.kamera), k.name);
    const zeilen = k.tueren.map((x) => {
      const z = st(x.entity), wort = x.fehler || (z ? SCHLOSS_ZUSTAND[z.state] || z.state : "nicht erreichbar");
      return `<div${x.fehler ? ' class="rot"' : ""}>${schutz(x.name)}: ${schutz(wort)}</div>`;
    }).join("");
    const hl = this._halt && this._halt.befehl === "tueren" ? this._halt : null;
    const knopf = k.tueren.length ? `<button type="button" class="pknopf halten kloeffnen${hl ? " haelt" : ""}${hl && hl.voll ? " voll" : ""}${this._sendet === "tueren" ? " sendet" : ""}"
      data-halten="tueren" data-wert="klingel" style="--halten:${POPUP_ZEITEN.halten_ms}ms" aria-label="Türen öffnen: gedrückt halten">${ic("schloss_offen")}<span>Türen öffnen</span></button>
      <div class="phinweis leise">Gedrückt halten, bis der Knopf voll ist: ${schutz(k.tueren.map((x) => x.name).join(" und "))} gehen zugleich auf.</div>` : "";
    return { teil: "haus", name: k.name, unter: `Es hat geklingelt${um ? ` · ${um}` : ""}`, label: k.name, symbol: "glocke", chip: null,
      inhalt: `<style>${KLINGEL_STIL}</style><div class="klbild">${bild}</div>${knopf}${zeilen ? `<div class="kltueren">${zeilen}</div>` : ""}`, breit: false };
  }

  // Ohne den Baustein des Livebilds ein Standbild, alle KAMERA_TAKT_MS neu geholt, solange es offen ist (wie im Fenster Kameras).
  _standbild(kam, name) {
    this._uhr("kamerabild", KAMERA_TAKT_MS, () => this._zeichnen());
    const bild = kam && kam.attributes ? kam.attributes.entity_picture : null;
    if (!bild) return `<div class="pkeinbild">kein Bild</div>`;
    const takt = Math.floor(Date.now() / KAMERA_TAKT_MS);
    return `<img src="${schutz(`${bild}${String(bild).includes("?") ? "&" : "?"}t=${takt}`)}" alt="${schutz(name)}">`;
  }

  _zuKurz() {
    this._hinweisSetzen("Türen öffnen: gedrückt halten, bis der Knopf voll ist.");
  }

  _haltEnde(h) {
    this._halt = null;
    this._haltRaeumen(h);
    if (h.befehl === "tueren") this._tuerenOeffnen();
    else this._zeichnen();
  }

  // Alle Tueren zugleich; ohne Verbindung keine, eine mit Fehler nicht. Der Hinweis sagt, was hinausging und was nicht.
  async _tuerenOeffnen() {
    const k = this._klingel || { tueren: [] }, hass = this._hass;
    if (!hass || typeof hass.callService !== "function") return;
    if (hass.connected === false) {
      this._hinweisSetzen("keine Verbindung zu Home Assistant – nicht gesendet");
      return;
    }
    const teile = k.tueren.map((x) => ({ x, dienst: klingelDienst(x, hass) }));
    const nicht = teile.filter((y) => !y.dienst).map((y) => `${y.x.name}: ${y.x.fehler}`);
    const los = teile.filter((y) => y.dienst);
    if (!los.length) {
      this._hinweisSetzen(nicht.join(" · ") || "Keine Tür eingetragen – nichts gesendet");
      return;
    }
    this._sendet = "tueren";
    this._zeichnen();
    const antworten = await Promise.all(los.map(({ x, dienst }) => Promise.resolve().then(() => hass.callService("lock", dienst, { entity_id: x.entity }))
      .then(() => "", (f) => `${x.name}: abgelehnt (${String((f && (f.message || f.error || f)) || "abgelehnt")})`)));
    this._sendet = null;
    const gut = los.filter((y, i) => !antworten[i]).map((y) => y.x.name);
    this._hinweisSetzen([gut.length ? `${gut.join(" und ")}: gesendet` : "", ...nicht, ...antworten.filter(Boolean)].filter(Boolean).join(" · "));
  }
}
for (const k of [FoxhomeGeraetPopup, FoxhomeHausPopup, FoxhomeAutoPopup, FoxhomeKalenderPopup, FoxhomeKlingelPopup, FoxhomePflegePopup]) if (!customElements.get(k.NAME)) customElements.define(k.NAME, k);

// --- HAUSTUER (seit 0.18.61) ------------------------------------------------------------------------------------------------
// Die Haustuer als Spalte der Uebersicht (fuer ein Tablet im Flur, 26.11.):
// gross das Bild der Kamera aus klingel.kamera, live mit dem Baustein webrtc-camera (ohne seine Bedienleiste, intersection 0
// wie im Fenster Kameras), ohne ihn ein Standbild alle KAMERA_TAKT_MS; dazu das Bild vom letzten Klingeln (klingel.klingelbild, die Kamera,
// die das Bild der Klingel-Automation zeigt). Zwei Knoepfe waehlen live oder letztes Klingeln wie bisher der Umschalter Klingelbild; die
// Wahl gilt an diesem Geraet und geht nach TUER_ZURUECK_MS von selbst auf live zurueck. Nur mit module: tuer (MODULE_ZUSATZ), sonst nirgends.
const TUER_ZURUECK_MS = 120000;
const liveKonfigTuer = (id) => ({ ...liveKonfig(id), ui: false });
class FoxhomeTuerCard extends FoxhomeKarte {
  get teil() { return "tuer"; }
  get titel() { return "Haustür"; }
  get logo() { return ""; }
  get standardZeitraum() { return "tag"; }
  get _brauchtKatalog() { return false; }

  // Das Livebild wie im Fenster Kameras (ein Baustein je Platz, vom Neuzeichnen verschont), ohne Bedienleiste.
  _zeichnen() {
    super._zeichnen();
    FoxhomeHausPopup.prototype._liveEinsetzen.call(this, liveKonfigTuer);
  }

  disconnectedCallback() {
    for (const el of Object.values(this._live || {})) el.remove();
    this._live = {};
    clearTimeout(this._tuerUhr);
    clearTimeout(this._bildUhr);
    super.disconnectedCallback();
  }

  _klick(ereignis) {
    const knopf = ereignis.target && ereignis.target.closest ? ereignis.target.closest('button[data-anzeige="tuerbild"]') : null;
    if (!knopf) {
      super._klick(ereignis);
      return;
    }
    this._tuerLetztes = knopf.dataset.wert === "letztes";
    clearTimeout(this._tuerUhr);
    if (this._tuerLetztes) this._tuerUhr = setTimeout(() => { this._tuerLetztes = false; this._planen(); }, TUER_ZURUECK_MS);
    this._planen();
  }

  _kern() {
    const k = (this._config && this._config.klingel) || {};
    const name = text(k.name) || "Haustür";
    const st = (id) => (id && this._hass && this._hass.states ? this._hass.states[id] : null);
    const letztes = Boolean(this._tuerLetztes && k.klingelbild);
    const standbild = (kam, wort) => {
      clearTimeout(this._bildUhr);
      this._bildUhr = setTimeout(() => this._planen(), KAMERA_TAKT_MS);
      const p = kam && kam.attributes ? kam.attributes.entity_picture : null;
      if (!p) return '<div class="tuerkein">kein Bild</div>';
      const takt = Math.floor(Date.now() / KAMERA_TAKT_MS);
      return `<img src="${schutz(`${p}${String(p).includes("?") ? "&" : "?"}t=${takt}`)}" alt="${schutz(wort)}">`;
    };
    const bild = !k.kamera ? '<div class="tuerkein">Keine Kamera eingetragen (klingel.kamera)</div>'
      : letztes ? standbild(st(k.klingelbild), "letztes Klingeln")
        : liveMoeglich() ? `<div class="tuerlive" data-live="${schutz(k.kamera)}" data-eigen></div>` : standbild(st(k.kamera), name);
    const wahl = k.klingelbild ? `<div class="tuerwahl" role="group" aria-label="Bild">${[["live", "Live"], ["letztes", "Letztes Klingeln"]].map(([w, wort]) =>
      `<button type="button" data-anzeige="tuerbild" data-wert="${w}" aria-pressed="${(w === "letztes") === letztes}">${wort}</button>`).join("")}</div>` : "";
    return `<div class="tuer"><div class="tuerkopf">${ic("kamera")}<div class="tuername"><b>${schutz(name)}</b><small>${letztes ? "Bild vom letzten Klingeln" : "live"}</small></div>${wahl}</div>
      <div class="tuerbild">${bild}</div></div>`;
  }
}

// Bereiche, die nur mit module erscheinen (seit 0.18.61): nicht in der Uebersicht ohne module, nicht an der Wand.
const MODULE_ZUSATZ = [
  ["foxhome-tuer-card", FoxhomeTuerCard, "FOXhome: Haustür", "Das Bild der Haustür, live oder vom letzten Klingeln (Klingel-Tablett)"],
];

const MODULE = [
  ["foxhome-sun-card", FoxhomeSunCard, "FOXhome: FOXsun", "Energie, Sonne, Speicher (rein anzeigend)"],
  ["foxhome-car-card", FoxhomeCarCard, "FOXhome: FOXcar", "Auto und Wallbox (rein anzeigend)"],
  ["foxhome-dev-card", FoxhomeDevCard, "FOXhome: FOXdev", "Geräte mit Plan und Verbrauch heute; ein Tipp öffnet ihre Bedienung, „Programme pflegen“ in der Kachel Plan ihre Programme"],
  ["foxhome-haus-card", FoxhomeHausCard, "FOXhome: Haus", "Räume, Licht, Heizung, Türen und Fenster wie an der Wand; Licht, Heizung, Schlösser und Hausschalter bedienbar"],
];

// Die Uebersicht (26.10.: auf der Uebersicht nur die Kernfakten, Details auf der jeweiligen Seite):
// eine Kopfleiste fuer alle, darunter die vier Bereiche als Spalten mit ihren Kernfakten. Die Spalten sind
// die Modulkarten selbst in der Ansicht "spalte"; sie bekommen hier ihre Konfiguration und hass.
class FoxhomeUebersichtCard extends FoxhomeKarte {
  // Die offene Seite: in der Uebersicht immer sie selbst, an der Wand aus zwei iPads die Seite der Wand (_wandAktuell).
  get _aktiveSeite() { return wandHaelfte(this._config) ? this._wandAktuell().s : "uebersicht"; }

  // Das Logo der Kopfleiste: an der Wand auf der Seite eines Bereichs dessen Logo (links), sonst das von FOXhome.
  get _kopfLogo() { return WAND_LOGO[this._aktiveSeite] || [KOPF_LOGO, "FOXhome"]; }

  _karte({ w, uhr, status }) {
    const wand = wandMerkmale(this);
    const seite = this._aktiveSeite;
    if (seite !== "uebersicht") {
      // Die Seite eines Bereichs ueber beide iPads: die Kopfleiste wie in der Uebersicht, darunter die Haelfte dieser Seite in der
      // Groesse, die _einpassen gewaehlt hat.
      const name = `foxhome-${seite}-card`;
      // Die Seite traegt seit 0.15.0 die Farbe ihres Bereichs (04.11.: vorher wechselte die Farbe nur unten):
      // die
      // Kopfleiste mit Rahmen und gewaehltem Knopf wie auf dem Dashboard; der Start bleibt in der Farbe von FOXhome.
      return `<ha-card class="fh foxcore-card uebersicht wandseite ${seite}${wand.klasse}"${wand.stil} lang="de">${this._kopfleiste(uhr, w, status)}
      <div class="wandinhalt" style="zoom: ${wand.zoom ? (1 / wand.zoom).toFixed(6) : 1}"><div class="skala" style="--skala: ${this._skala || 1}${this._wandPlatz ? `; --wand-platz: ${this._wandPlatz}` : ""}"><${name}></${name}></div></div></ha-card>`;
    }
    // Seit 0.18.49 auf Wunsch eingepasst (einpassen: true, Office im Buero): Kopfleiste und Spalten in einem Rahmen, den _aufHoehe so
    // verkleinert, dass alles auf einen Bildschirm passt.
    const innen = `${this._kopfleiste(uhr, w, status)}
      <div class="spalten">${this._module.map(([name]) => `<${name}></${name}>`).join("")}</div>`;
    return `<ha-card class="fh foxcore-card uebersicht${wand.klasse}"${wand.stil} lang="de">${this._config && this._config.einpassen === true && !wandHaelfte(this._config)
      ? `<div class="einpassen${this._hochkant ? " hoch" : ""}"${this._hoehenZoom && this._hoehenZoom !== 1 ? ` style="zoom: ${this._hoehenZoom}"` : ""}>${innen}</div>` : innen}</ha-card>`;
  }

  get _wandId() {
    return (this._config && this._config.wand_helfer) || WAND_HELFER;
  }

  _jetztMs() {
    return this._config && this._config.jetzt ? Date.parse(this._config.jetzt) : Date.now();
  }

  // Der Stand der Wand: aus dem Helfer, den beide iPads lesen und schreiben (so wechseln sie zusammen). Den eigenen Tipp zeigt die
  // Karte sofort; er gilt, bis der Helfer etwas Neues meldet (den Tipp selbst oder den des anderen iPads). Ohne Helfer wechselt
  // jedes iPad fuer sich.
  _wandAktuell() {
    const st = this._hass && this._hass.states[this._wandId];
    const jetzt = this._jetztMs(), zurueck = (s) => (s === "cook" ? rueckkehrKochMs(this._config) : rueckkehrMs(this._config));
    const lokal = this._wandLokal;
    if (lokal && (!st || st.state === lokal.vorher)) return wandStand(JSON.stringify({ s: lokal.s, t: lokal.t / 1000, z: lokal.z, v: lokal.v, a: lokal.a }), jetzt, zurueck);
    return wandStand(st ? st.state : null, jetzt, zurueck);
  }

  // Schreibt den Stand der Wand: hier sofort, in den Helfer, wenn es ihn gibt (input_text.set_value).
  _wandSchreiben(seite, zeit = null) {
    const t = Math.floor(this._jetztMs() / 1000);
    const id = this._wandId;
    const st = this._hass && this._hass.states[id];
    this._wandLokal = { s: seite, t: t * 1000, vorher: st ? st.state : null };
    // Seit dem seit 0.15.0 mit dem Zeitraum des Rueckblicks, wenn einer gewaehlt ist (z, v).
    const zusatz = zeit && zeit.z ? { z: zeit.z, v: zeit.v || 0 } : {};
    // Seit 0.18.29 auch die Ansicht der Seite (a), wenn eine offen ist; ein Seitenknopf schreibt ohne sie.
    if (zeit && zeit.a) zusatz.a = zeit.a;
    Object.assign(this._wandLokal, zusatz);
    if (st && typeof this._hass.callService === "function") {
      Promise.resolve(this._hass.callService("input_text", "set_value", { entity_id: id, value: JSON.stringify({ s: seite, t, ...zusatz }) })).catch(() => {});
    }
  }

  // Nach rueckkehr_s ohne Beruehrung zeigt die Wand wieder die Uebersicht, und jedes iPad schreibt das in den Helfer. Einmal: danach
  // gilt sein eigener Stand (Uebersicht), bis der Helfer etwas Neues meldet.
  _wandAblauf() {
    if (!this._wandAktuell().abgelaufen) return;
    this._wandLokal = null;
    if (this._hass && this._hass.states[this._wandId]) this._wandSchreiben("uebersicht");
  }

  // Die Seitenwahl an der Wand wechselt beide iPads (ueber den Helfer) statt der Ansicht des Dashboards.
  _klick(ereignis) {
    const knopf = ereignis.target && ereignis.target.closest ? ereignis.target.closest("button[data-anzeige]") : null;
    if (knopf && knopf.dataset.anzeige === "musik" && this._musikAn) {
      this._musikTipp();
      return;
    }
    if (knopf && knopf.dataset.anzeige === "seite" && wandHaelfte(this._config)) {
      // Seit 0.18.29 fuehrt der Knopf der offenen Seite aus einer Ansicht (dem ganzen PV-Plan) zurueck auf die Seite.
      if (SEITEN.some(([id]) => id === knopf.dataset.wert) && (knopf.dataset.wert !== this._aktiveSeite || this._wandAktuell().a)) {
        this._wandSchreiben(knopf.dataset.wert);
        this._planen();
      }
      return;
    }
    super._klick(ereignis);
  }

  // Beruehren haelt eine offene Seite an der Wand offen: auf jedem der beiden iPads erneuert es den Stand (hoechstens alle 15 s).
  connectedCallback() {
    super.connectedCallback();
    if (wandHaelfte(this._config) && !this._wandBeruehrt && typeof window !== "undefined") {
      this._wandBeruehrt = () => {
        const a = this._wandAktuell();
        if (a.s !== "uebersicht" && this._jetztMs() - a.t >= WAND_FRISCH_MS) this._wandSchreiben(a.s, a);
      };
      for (const art of WAND_BERUEHRUNG) window.addEventListener(art, this._wandBeruehrt, { capture: true, passive: true });
    }
    // Ein Zeitraum aus dem Rueckblick einer Seite (seit 0.15.0) gilt fuer beide iPads: er geht mit der Seite in den Helfer.
    if (wandHaelfte(this._config) && !this._wandRueckblick) {
      this._wandRueckblick = (e) => {
        const a = this._wandAktuell();
        if (a.s === "uebersicht" || !e.detail || !ZEITRAEUME.includes(e.detail.z)) return;
        this._wandSchreiben(a.s, e.detail);
        this._planen();
      };
      this.addEventListener("foxhome-rueckblick", this._wandRueckblick);
    }
    // Eine Ansicht der Seite (seit 0.18.29, der ganze PV-Plan auf FOXsun) gilt fuer beide iPads: sie geht mit Seite und Zeitraum in den
    // Helfer; leer heisst zurueck auf die Seite.
    if (wandHaelfte(this._config) && !this._wandAnsichtHoerer) {
      this._wandAnsichtHoerer = (e) => {
        const a = this._wandAktuell();
        const neu = e.detail && typeof e.detail.a === "string" ? e.detail.a : "";
        if (a.s === "uebersicht" || (neu && !(WAND_ANSICHTEN[a.s] || []).includes(neu))) return;
        this._wandSchreiben(a.s, { z: a.z, v: a.v, a: neu });
        this._planen();
      };
      this.addEventListener("foxhome-wandansicht", this._wandAnsichtHoerer);
    }
    // Die erste Beruehrung am iPad gibt den Ton eines Spielers frei, der ohne Tipp verbunden hat (seit 0.16.1). Der Musik-Knopf gibt ihn
    // in seinem eigenen Tipp frei (_musikTipp), darum zaehlt eine Beruehrung auf ihm hier nicht.
    if (this._musikAn && !this._musikGeste && typeof window !== "undefined") {
      this._musikGeste = (e) => {
        const spieler = this._musik;
        if (!spieler || this._musikTon !== false) return;
        const pfad = e && typeof e.composedPath === "function" ? e.composedPath() : [];
        if (pfad.some((n) => n && n.dataset && n.dataset.anzeige === "musik")) return;
        this._musikFreigeben(spieler);
      };
      for (const art of MUSIK_FREIGABE) window.addEventListener(art, this._musikGeste, { capture: true, passive: true });
    }
    // Wird die Seite wieder sichtbar, schaut die Musik gleich nach Sitzung und Verbindung (seit 0.18.7, _musikWachen).
    if (this._musikAn && !this._musikSichtbar && typeof document !== "undefined") {
      this._musikSichtbar = () => {
        if (document.visibilityState !== "visible") return;
        this._musikWach = true;
        this._musikWachen();
      };
      document.addEventListener("visibilitychange", this._musikSichtbar);
    }
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    if (this._wandBeruehrt) for (const art of WAND_BERUEHRUNG) window.removeEventListener(art, this._wandBeruehrt, { capture: true });
    this._wandBeruehrt = null;
    if (this._wandRueckblick) this.removeEventListener("foxhome-rueckblick", this._wandRueckblick);
    this._wandRueckblick = null;
    if (this._wandRo) this._wandRo.disconnect();
    this._wandRo = null;
    this._wandBeobachtet = null;
    this._wandRoKarte = null;
    this._wandKarte = null;
    // Die Musik geht mit der Karte (seit 0.16.0), mit ihr seit 0.16.1 der naechste Selbststart und das Warten auf eine Beruehrung.
    if (this._musikSitzungTakt) clearInterval(this._musikSitzungTakt);
    this._musikSitzungTakt = null;
    this._musikSitzungWert = null;
    if (this._musikWieder) clearTimeout(this._musikWieder);
    this._musikWieder = null;
    // Seit 0.18.7 auch der Waechter und das Warten auf das Sichtbarwerden.
    if (this._musikWacheUhr) clearTimeout(this._musikWacheUhr);
    this._musikWacheUhr = null;
    if (this._musikSichtbar) document.removeEventListener("visibilitychange", this._musikSichtbar);
    this._musikSichtbar = null;
    this._musikWach = false;
    if (this._musikGeste) for (const art of MUSIK_FREIGABE) window.removeEventListener(art, this._musikGeste, { capture: true });
    this._musikGeste = null;
    if (this._musik) {
      try {
        this._musik.disconnect("user_request");
      } catch (_f) {
        // schon getrennt
      }
    }
    this._musik = null;
    this._musikVersuch = null;
    this._musikStand = null;
    this._musikTon = null;
    this._musikKontext = null;
  }

  // --- Musik an der Wand (seit 0.16.0) ---
  // Seit 0.18.85 (Stufe 5d) ein Zusatz: nur mit musik: true (bis dahin an, ausser mit musik: false).
  get _musikAn() {
    return Boolean(wandHaelfte(this._config)) && Boolean(this._config && this._config.musik === true);
  }

  // Selbststart (seit 0.16.1): musik_selbststart in der Konfiguration geht vor (false aus, true an), sonst gilt, was sich dieses Geraet
  // nach einem Tipp gemerkt hat, der verband.
  get _musikSelbstAn() {
    const c = this._config || {};
    if (c.musik_selbststart === true || c.musik_selbststart === false) return c.musik_selbststart;
    return musikGemerkt(this._musikSpeicher(), wandHaelfte(c));
  }

  // Der Speicher des Geraets (localStorage); musik_speicher in der Konfiguration (fuer den Pruefstand, jede Karte ihren eigenen).
  _musikSpeicher() {
    if (this._config && this._config.musik_speicher) return this._config.musik_speicher;
    try {
      return typeof localStorage !== "undefined" ? localStorage : null;
    } catch (_f) {
      return null;
    }
  }

  // Im Hausnetz (http) direkt, ueber die Fernverbindung (https) ueber HAs Ingress; musik_weg in der Konfiguration (fuer den Pruefstand).
  _musikWeg() {
    const w = this._config && this._config.musik_weg;
    if (w === "direkt" || w === "ingress") return w;
    return typeof location !== "undefined" && location.protocol === "https:" ? "ingress" : "direkt";
  }

  _musikKnopf() {
    if (!this._musikAn) return "";
    const s = { ...(this._musikStand || { zustand: "aus" }), ton: this._musikTon !== false };
    const klasse = `${s.zustand}${s.zustand === "bereit" ? (!s.ton ? " stumm" : s.spielt ? " spielt" : "") : ""}`;
    return `<button type="button" class="musik ${klasse}" data-anzeige="musik" data-wert="${s.zustand}" title="${schutz(musikLang(s))}"
      aria-label="${schutz(musikLang(s))}">${ic("musik")}<span>${schutz(musikText(s))}</span></button>`;
  }

  // Die Bibliothek frueh laden, noch ohne Verbindung: der Tipp muss unlock() als Erstes tun (iOS), ein import() davor braeche das. Ueber
  // die Fernverbindung dazu die Adresse des Ingress des Add-ons (supervisor/api, wie HA sie fuer seine Add-on-Seiten liest). Ist beides
  // da, verbindet der Selbststart (seit 0.16.1).
  _musikVorladen() {
    if (!this._musikAn || this._musikLaden) return;
    const url = (this._config && this._config.musik_modul) || (this._basis ? `${this._basis}${MUSIK.modul}?v=${VERSION}` : "");
    // Seit 0.18.86 (Stufe 5e) ohne musik_modul und logo_basis keine Bibliothek (bis 0.18.85 die unter /local/foxhome/ des Betreibers).
    if (!url) {
      this._musikLaden = Promise.resolve();
      this._musikModulFehler = "Bibliothek nicht eingestellt (musik_modul oder logo_basis)";
      return;
    }
    this._musikLaden = import(url).then((m) => {
      this._musikModul = m;
      this._musikSelbst();
    }, (f) => {
      this._musikModulFehler = String((f && f.message) || f);
    });
    if (this._musikWeg() === "ingress") this._musikIngressHolen();
  }

  // Die Adresse des Ingress: undefined, solange sie unterwegs ist, null ohne sie (dann holt der Selbststart sie nach wieder_ms neu).
  _musikIngressHolen() {
    if (!this._hass || typeof this._hass.callWS !== "function") return;
    this._musikIngress = undefined;
    Promise.resolve(this._hass.callWS({ type: "supervisor/api", endpoint: `/addons/${MUSIK.addon}/info`, method: "get" }))
      .then((i) => {
        this._musikIngress = i && i.ingress_url ? String(i.ingress_url) : null;
      }, () => {
        this._musikIngress = null;
      })
      .then(() => (this._musikIngress ? this._musikSelbst() : this._musikWiederPlanen()));
  }

  _musikSetzen(stand) {
    this._musikStand = { spielt: false, titel: null, kuenstler: null, grund: "", ...stand };
    this._planen();
  }

  // Was der Spieler meldet: verbunden, spielt die Gruppe, Titel und Kuenstler.
  _musikZustand(z) {
    const m = (z && z.serverState && z.serverState.metadata) || {};
    const verbunden = Boolean(this._musik && this._musik.isConnected);
    if (!verbunden && this._musikStand && this._musikStand.zustand === "fehler") return;
    this._musikSetzen({ zustand: verbunden ? "bereit" : "verbindet", spielt: Boolean(z && z.isPlaying), titel: m.title || null, kuenstler: m.artist || null });
    // Ein Abbruch meldet sich hier (sendspin-js 5.0.0 setzt nach dem Schliessen isPlaying zurueck und meldet das): den Waechter stellen.
    this._musikWache();
  }

  // Die Adresse des Sendspin-Servers: direkt an Port 8927 oder ueber den Ingress (null, solange er fehlt).
  _musikBasis(weg) {
    const port = (this._config && this._config.musik_port) || MUSIK.port;
    return weg === "direkt" ? `http://${location.hostname}:${port}`
      : this._musikIngress ? `${location.origin}${this._musikIngress.replace(/\/$/, "")}` : null;
  }

  // Ein neuer Spieler, noch ohne Ton (seit 0.16.1 gefuehrt in _musikTon: false, bis sein AudioContext laeuft).
  _musikNeu(M, basis) {
    const name = (this._config && this._config.musik_name) || `Wand ${wandHaelfte(this._config)}`;
    const spieler = new M.SendspinPlayer({ baseUrl: basis, clientName: name, productName: "FOXhome", onStateChange: (z) => this._musikZustand(z) });
    this._musik = spieler;
    this._musikTon = false;
    this._musikKontext = null;
    return spieler;
  }

  // Ein Tipp: ohne Verbindung verbinden (unlock() zuerst, ohne await davor), mit Verbindung Pause oder weiter fuer die Gruppe. Laeuft
  // schon ein Versuch (hoechstens grenze_ms), zaehlt der Tipp nicht. Zeigt der Knopf "…", weil die Bibliothek nach einem Abbruch selbst
  // neu verbindet, beginnt der Tipp einen neuen Versuch mit Grenze. Steht ein Spieler noch ohne Ton (Selbststart, seit 0.16.1), gibt der
  // Tipp zuerst den Ton frei, und solange der Spieler verbunden ist oder sein Versuch laeuft, tut er nichts weiter: ein Tipp auf
  // "Ton an" haelt die Gruppe nicht an.
  _musikTipp() {
    const da = this._musik, freigeben = Boolean(da && this._musikTon === false);
    if (freigeben) {
      this._musikFreigeben(da);
      if (this._musikVersuch === da || da.isConnected) return;
    }
    if (this._musikVersuch) return;
    const s = this._musikStand || { zustand: "aus" };
    if (this._musik && this._musik.isConnected) {
      try {
        this._musik.sendCommand(s.spielt ? "pause" : "play");
      } catch (_f) {
        // die Verbindung ging gerade; der naechste Stand sagt es
      }
      return;
    }
    const M = this._musikModul;
    if (!M || typeof M.SendspinPlayer !== "function") {
      this._musikSetzen({ zustand: "fehler", grund: this._musikModulFehler ? `nicht geladen (${this._musikModulFehler})` : "lädt noch, gleich noch einmal tippen" });
      return;
    }
    const weg = this._musikWeg();
    const basis = this._musikBasis(weg);
    if (!basis) {
      this._musikSetzen({ zustand: "fehler", grund: "über die Fernverbindung kein Ingress von Music Assistant" });
      return;
    }
    const spieler = this._musik || this._musikNeu(M, basis);
    if (!freigeben) this._musikFreigeben(spieler);
    this._musikStarten(spieler, weg, false);
  }

  // Ein Versuch, mit oder ohne Tipp: verbunden binnen grenze_ms, sonst aufgeben (seit 0.16.0); ueber die Fernverbindung zuerst die
  // Ingress-Sitzung. Die Verbindung wartet seit 0.16.1 nicht mehr auf unlock(): ohne Tipp kehrt es unter iOS womoeglich nie zurueck,
  // und bis 0.16.0 hing dann der Knopf ohne Grenze. Danach: nach einem Tipp merkt sich das Geraet den Selbststart, nach einem
  // Selbststart wird der Ton vorbereitet, und wer aufgab, versucht es (mit Selbststart) nach wieder_ms neu. Seit 0.18.7 auch ohne
  // aufzugeben (aufgeben false, beim Aufwachen der Seite und vom Waechter): Dann bleibt derselbe Spieler und damit sein freigegebener Ton,
  // die Bibliothek versucht es weiter, und danach stellt sich der Waechter wieder.
  _musikStarten(spieler, weg, selbst, aufgeben = true) {
    this._musikVersuch = spieler;
    this._musikSetzen({ zustand: "verbindet" });
    new Promise((fertig, scheitern) => {
      Promise.resolve(weg === "ingress" ? this._musikSitzung() : null).then(() => spieler.connect()).catch(scheitern);
      this._musikWarten(spieler, aufgeben).then(fertig);
    })
      .catch((f) => aufgeben && this._musikAufgeben(spieler, `nicht erreichbar (${f && f.message ? String(f.message).slice(0, 80) : "WebSocket-Fehler"})`))
      .then(() => {
        if (this._musikVersuch === spieler) this._musikVersuch = null;
        if (this._musik !== spieler) this._musikWiederPlanen();
        else if (!selbst) musikMerken(this._musikSpeicher(), wandHaelfte(this._config));
        else if (this._musikTon === false) this._musikVorbereiten(spieler);
        this._musikWache();
      });
  }

  // Neu verbinden, ohne aufzugeben (seit 0.18.7): derselbe Spieler, ueber die Fernverbindung mit neuer Ingress-Sitzung. connect() von
  // sendspin-js 5.0.0 bricht dabei den eigenen Takt der Bibliothek ab (1 s, 2 s, 4 s … hoechstens 15 s) und oeffnet sofort.
  _musikNeuVerbinden(spieler) {
    this._musikStarten(spieler, this._musikWeg(), true, false);
  }

  // Der Waechter (seit 0.18.7): steht ein Spieler ohne Verbindung und ohne laufenden Versuch, also nach einem Abbruch, verbindet er ihn nach
  // abbruch_ms neu. Bis 0.18.6 blieb das der Bibliothek ueberlassen, und die versuchte es mit einer verfallenen Sitzung endlos vergeblich.
  // Verbunden, ohne Spieler, waehrend eines Versuchs oder abgehaengt steht er still.
  _musikWache() {
    const spieler = this._musik;
    if (!spieler || spieler.isConnected || this._musikVersuch || !this.isConnected || !this._musikAn) {
      if (this._musikWacheUhr) clearTimeout(this._musikWacheUhr);
      this._musikWacheUhr = null;
      return;
    }
    if (this._musikWacheUhr) return;
    const ms = (this._config && this._config.musik_abbruch_ms) || MUSIK.abbruch_ms;
    this._musikWacheUhr = setTimeout(() => {
      this._musikWacheUhr = null;
      if (this._musik === spieler && !spieler.isConnected && !this._musikVersuch && this.isConnected) this._musikNeuVerbinden(spieler);
      else this._musikWache();
    }, ms);
  }

  // Die Seite ist wieder sichtbar (seit 0.18.7). Unter iOS ruhen alle Zeitgeber, solange sie verborgen ist, auch die Bestaetigung der
  // Ingress-Sitzung. Darum gleich: verbunden die Sitzung bestaetigen (abgelehnt: eine neue), ohne Verbindung denselben Spieler neu
  // verbinden, und hat der Knopf aufgegeben, gleich der naechste Selbststart statt erst nach wieder_ms. Steht die Verbindung zu HA noch
  // nicht (HA trennt sie, wenn die Seite lange verborgen war), wartet das bis zum naechsten Zeichnen, das kommt mit der neuen Verbindung.
  _musikWachen() {
    if (!this._musikWach || !this.isConnected || !this._musikAn) return;
    if (!this._hass || this._hass.connected === false) return;
    this._musikWach = false;
    const spieler = this._musik;
    if (spieler && this._musikVersuch) return;
    if (spieler && spieler.isConnected) return void this._musikSitzungPruefen();
    if (spieler) return this._musikNeuVerbinden(spieler);
    if (this._musikWieder) clearTimeout(this._musikWieder);
    this._musikWieder = null;
    this._musikSelbst();
  }

  // Selbststart (seit 0.16.1): ohne Tipp verbinden, sobald die Bibliothek geladen und der Weg bekannt ist (beim Einhaengen, nach jedem
  // Zeichnen, nach dem Laden), nach dem Aufgeben erst wieder nach wieder_ms. Nur fuer eine Karte im Dokument: eine, die HA schon
  // abgehaengt hat, verbaende sonst einen Spieler, den niemand mehr trennt.
  _musikSelbst() {
    if (this._musik || this._musikVersuch || this._musikWieder || !this.isConnected || !this._musikAn || !this._musikSelbstAn) return;
    const M = this._musikModul;
    if (!M || typeof M.SendspinPlayer !== "function") return;
    const weg = this._musikWeg();
    if (weg === "ingress" && this._musikIngress === null) return this._musikIngressHolen();
    const basis = this._musikBasis(weg);
    if (!basis) return;
    this._musikStarten(this._musikNeu(M, basis), weg, true);
  }

  _musikWiederPlanen() {
    if (this._musikWieder || !this._musikSelbstAn) return;
    const ms = (this._config && this._config.musik_wieder_ms) || MUSIK.wieder_ms;
    this._musikWieder = setTimeout(() => {
      this._musikWieder = null;
      this._musikSelbst();
    }, ms);
  }

  // Den Ton freigeben, in einem Tipp oder einer Beruehrung (iOS will es so): unlock() zuerst, dann das Audio-Element der Bibliothek.
  // sendspin-js 5.0.0 spielt es nur beim Anlegen des AudioContext und zu Beginn eines Streams; hat ein Selbststart den AudioContext
  // ohne Tipp angelegt, blieb es still, und unlock() startet es nicht noch einmal. scheduler.startAudioElement() ist nicht oeffentlich,
  // haelt aber mit sendspin.js hier fest (5.0.0); ohne Element (direkte Ausgabe) tut es nichts.
  _musikFreigeben(spieler) {
    let entsperrt;
    try {
      entsperrt = spieler.unlock();
    } catch (f) {
      entsperrt = Promise.reject(f);
    }
    Promise.resolve(entsperrt).catch(() => {});
    try {
      if (spieler.scheduler && typeof spieler.scheduler.startAudioElement === "function") spieler.scheduler.startAudioElement();
    } catch (_f) {
      // ohne Audio-Element; der AudioContext sagt, ob der Ton frei ist
    }
    this._musikTonBeobachten(spieler);
  }

  // Ohne Tipp (nach einem Selbststart): den Ton vorbereiten. iOS gibt ihn frei, wenn die App Audio ohne Benutzeraktion abspielen darf;
  // sonst bleibt der AudioContext angehalten, unlock() kehrt womoeglich nie zurueck, und die erste Beruehrung gibt ihn frei.
  _musikVorbereiten(spieler) {
    try {
      Promise.resolve(spieler.unlock()).catch(() => {});
    } catch (_f) {
      // der naechste Tipp versucht es
    }
    this._musikTonBeobachten(spieler);
  }

  // Ob der Ton frei ist, sagt der AudioContext der Bibliothek: running oder nicht (suspended, unter iOS auch interrupted, etwa bei einem
  // Anruf). Zeigt sie keinen, gilt der Ton als frei, wie bis 0.16.0.
  _musikTonBeobachten(spieler) {
    const planer = spieler.scheduler;
    const kontext = planer && typeof planer.getAudioContext === "function" ? planer.getAudioContext() : null;
    if (!kontext) return this._musikTonSetzen(spieler, true);
    if (kontext !== this._musikKontext) {
      this._musikKontext = kontext;
      if (typeof kontext.addEventListener === "function") kontext.addEventListener("statechange", () => this._musikTonSetzen(spieler, kontext.state === "running"));
    }
    return this._musikTonSetzen(spieler, kontext.state === "running");
  }

  _musikTonSetzen(spieler, frei) {
    if (this._musik !== spieler || this._musikTon === frei) return;
    this._musikTon = frei;
    this._planen();
  }

  // connect() von sendspin-js 5.0.0 kehrt erst mit offener Verbindung zurueck, scheitert bei einem Fehler (der WebSocket meldet nur
  // "error") und haengt, wenn keine Antwort kommt. Nach jedem Schliessen versucht die Bibliothek es endlos neu, bis disconnect()
  // (maxAttempts unbegrenzt; am 05.11. vom Mac aus an 8095 gesehen). Darum laeuft die Grenze neben connect(): steht binnen grenze_ms
  // keine Verbindung, gibt der Knopf auf. Als verbunden gilt erst, was bei zwei Blicken in Folge (250 ms Abstand) offen ist; an 8095
  // schloss MA die Verbindung gleich wieder.
  _musikWarten(spieler, aufgeben = true) {
    const grenze = (this._config && this._config.musik_grenze_ms) || MUSIK.grenze_ms, start = Date.now();
    let offen = 0;
    return new Promise((fertig) => {
      const pruefen = () => {
        if (this._musik !== spieler) return fertig();
        offen = spieler.isConnected ? offen + 1 : 0;
        if (offen >= 2) {
          this._musikSetzen({ ...this._musikStand, zustand: "bereit" });
          return fertig();
        }
        if (Date.now() - start >= grenze) {
          if (aufgeben) this._musikAufgeben(spieler, `nicht erreichbar (keine Verbindung binnen ${Math.round(grenze / 1000)} s)`);
          return fertig();
        }
        setTimeout(pruefen, 250);
      };
      // Der erste Blick erst nach dem Aufruf von connect(), wie bis 0.16.0: seit 0.16.1 kommt der nach der Ingress-Sitzung bzw. einem
      // Mikrotakt, und ein Blick davor saehe nie eine offene Verbindung.
      setTimeout(pruefen, 0);
    });
  }

  // Aufgeben: trennen (sonst versucht die Bibliothek es weiter), vergessen und "aus" zeigen; der naechste Tipp beginnt mit einem neuen
  // Spieler. Ging die Karte schon, hat disconnectedCallback den Spieler getrennt.
  _musikAufgeben(spieler, grund) {
    if (this._musik !== spieler) return;
    this._musik = null;
    try {
      spieler.disconnect("user_request");
    } catch (_f) {
      // schon getrennt
    }
    this._musikSetzen({ zustand: "fehler", grund });
  }

  // Die Ingress-Sitzung wie HA fuer Add-on-Seiten: holen, als Cookie fuer /api/hassio_ingress/ ablegen, jede Minute (sitzung_ms)
  // bestaetigen. Die Sitzung selbst steht nur hier im Speicher der Seite und im Cookie, nie in einer Meldung.
  _musikSitzung() {
    return Promise.resolve(this._hass.callWS({ type: "supervisor/api", endpoint: "/ingress/session", method: "post" })).then((r) => {
      const sitzung = r && r.session;
      if (!sitzung) throw new Error("keine Ingress-Sitzung");
      document.cookie = `ingress_session=${sitzung};path=/api/hassio_ingress/;SameSite=Strict${location.protocol === "https:" ? ";Secure" : ""}`;
      this._musikSitzungWert = sitzung;
      if (this._musikSitzungTakt) clearInterval(this._musikSitzungTakt);
      this._musikSitzungTakt = setInterval(() => this._musikSitzungPruefen(), (this._config && this._config.musik_sitzung_ms) || MUSIK.sitzung_ms);
    });
  }

  // Bestaetigen, im Takt und beim Aufwachen der Seite. Seit 0.18.7 wie HA (src/panels/app/ha-panel-app.ts, Core 2026.11.0: "The frontend
  // renews the ingress session when validation fails"): abgelehnt gleich eine neue, ausser ein Versuch hat inzwischen schon eine geholt.
  // Scheitert auch das (etwa ohne Verbindung zu HA), versucht es der naechste Takt.
  _musikSitzungPruefen() {
    const sitzung = this._musikSitzungWert;
    if (!sitzung || !this._hass || typeof this._hass.callWS !== "function") return Promise.resolve();
    return Promise.resolve()
      .then(() => this._hass.callWS({ type: "supervisor/api", endpoint: "/ingress/validate_session", method: "post", data: { session: sitzung } }))
      .catch(() => (this._musikSitzungWert === sitzung ? this._musikSitzung() : null))
      .catch(() => {});
  }

  _einpassenPlanen() {
    if (this._einpassenGeplant || typeof requestAnimationFrame !== "function") return;
    this._einpassenGeplant = true;
    requestAnimationFrame(() => {
      this._einpassenGeplant = false;
      this._einpassen();
    });
  }

  // Waehlt die Groesse der Seite an der Wand: die groesste zwischen WAND_SKALA.min und .max (seit 0.18.3 auf FOXcook wandSkalaMax),
  // bei der beide Haelften (die eigene und
  // die des anderen iPads, die unsichtbar mitlaeuft) ohne Rollen unter die Kopfleiste passen. Beide iPads messen dasselbe und waehlen
  // so dieselbe Groesse. Neu gewaehlt wird, wenn sich eine Haelfte oder der Platz in der Groesse aendert. Gemessen wird in
  // Bildpunkten (der Inhalt steht ohne den Zoom der Wand, die Skala ist ein transform).
  _einpassen() {
    const huelle = this.shadowRoot && this.shadowRoot.querySelector(".wandinhalt");
    const skala = huelle && huelle.querySelector(".skala");
    const karte = skala && skala.firstElementChild;
    if (!karte) return;
    if (!this._wandRo && typeof ResizeObserver === "function") this._wandRo = new ResizeObserver(() => this._einpassenPlanen());
    // Eine neue Seite (eine neue Modulkarte): die vorige geht aus der Beobachtung. Bis 0.15.1 hielt der ResizeObserver jede besuchte
    // Seite fest.
    if (this._wandRo && karte !== this._wandRoKarte) {
      this._wandRo.disconnect();
      this._wandBeobachtet = new WeakSet();
      this._wandRoKarte = karte;
    }
    const teile = karte.shadowRoot ? [...karte.shadowRoot.querySelectorAll(".teilseite")] : [];
    if (this._wandRo) {
      for (const el of [huelle, karte, ...teile]) {
        if (this._wandBeobachtet.has(el)) continue;
        this._wandBeobachtet.add(el);
        this._wandRo.observe(el);
      }
    }
    const platz = huelle.getBoundingClientRect().height;
    if (!teile.length || !(platz > 0)) return;
    // Die Haelften fuellen den Platz (min-height --wand-platz im Mass der Skala): passt der Inhalt, ist eine Haelfte genau so hoch
    // wie der Platz, sonst hoeher.
    const hoch = (z) => {
      skala.style.setProperty("--skala", String(z));
      skala.style.setProperty("--wand-platz", `${(platz / z).toFixed(1)}px`);
      return Math.max(...teile.map((t) => t.getBoundingClientRect().height));
    };
    const max = wandSkalaMax(this._config, karte.teil);
    let z = max;
    if (hoch(z) > platz + 0.5) {
      let unten = WAND_SKALA.min, oben = max;
      z = unten;
      for (let i = 0; i < 8; i++) {
        const mitte = (unten + oben) / 2;
        if (hoch(mitte) <= platz + 0.5) {
          z = mitte;
          unten = mitte;
        } else oben = mitte;
      }
    }
    z = Math.floor(z * 100 + 1e-9) / 100;
    this._wandPlatz = `${(platz / z).toFixed(1)}px`;
    skala.style.setProperty("--skala", String(z));
    skala.style.setProperty("--wand-platz", this._wandPlatz);
    this._skala = z;
    this._wandKarte = karte;
  }

  // Die Bereiche dieser Uebersicht: die ihrer Seiten (seitenWahl: ohne seiten alle vier, an der Wand aus zwei iPads die ihrer Haelfte;
  // Kennung wie in SEITEN). Seit 0.18.85 (Stufe 5d) nur die, deren Teile es gibt (seiteDa), auch mit module.
  get _module() {
    const h = wandHaelfte(this._config);
    const da = ([name]) => seiteDa(this._hass, name.replace(/^foxhome-|-card$/g, ""));
    // Seit 0.18.49 nur die Bereiche aus module, in dieser Reihenfolge (Office: haus, car, sun).
    const nur = !h && this._config && Array.isArray(this._config.module) ? this._config.module : null;
    if (nur) return nur.map((n) => [...MODULE, ...MODULE_ZUSATZ].find(([name]) => name === `foxhome-${n}-card`)).filter(Boolean).filter(da);
    const seiten = seitenWahl(this._config);
    return MODULE.filter(([name]) => seiten.includes(name.replace(/^foxhome-|-card$/g, ""))).filter(da);
  }

  _weiterreichen() {
    for (const k of this.shadowRoot.querySelectorAll(".spalten > *, .skala > *")) {
      if (typeof k.setConfig !== "function") continue;
      if (!k._config) k.setConfig({ ...this._config, ansicht: k.parentElement && k.parentElement.classList.contains("skala") ? "teil" : "spalte" });
      if (k._hass !== this._hass) k.hass = this._hass;
    }
    if (wandHaelfte(this._config)) {
      // Der Zeitraum des Rueckblicks aus dem Helfer an die Seite (seit 0.15.0), auf beiden iPads derselbe.
      const a = this._wandAktuell();
      // Seit 0.18.29 dazu die Ansicht der Seite (_wandAnsicht, leer ohne); eine neue passt wie ein neuer Zeitraum ein.
      const zeit = a.z ? { z: a.z, v: a.v } : null, kennung = `${zeit ? `${zeit.z}:${zeit.v}` : ""}${a.a ? `|${a.a}` : ""}`;
      let neuerZeitraum = false;
      for (const k of this.shadowRoot.querySelectorAll(".skala > *")) {
        if (k._wandZeitKennung === kennung) continue;
        k._wandZeit = zeit;
        k._wandAnsicht = a.a || "";
        k._wandZeitKennung = kennung;
        if (typeof k._planen === "function") k._planen();
        neuerZeitraum = true;
      }
      this._wandAblauf();
      // Eingepasst wird seit 0.15.2 nur fuer eine neue Seite oder einen neuen Zeitraum, sonst meldet der ResizeObserver, wenn eine Haelfte
      // oder der Platz die Groesse aendert. Bis 0.15.1 passte die Wand nach jedem Zeichnen neu ein, mit bis zu zehn Probegroessen. In WebKit
      // wuchs der Speicher dabei um rund 15 MB/s, bis iOS die Webansicht beendete und die App neu lud (04.11., Protokolle beider iPads).
      const modul = this.shadowRoot.querySelector(".skala > *");
      if (modul && (modul !== this._wandKarte || neuerZeitraum)) this._einpassenPlanen();
      this._musikVorladen();
      this._musikSelbst();
      // Seit 0.18.7: ein Aufwachen, das auf die Verbindung zu HA wartet, und der Waechter (auch fuer einen Abbruch ohne Meldung).
      this._musikWachen();
      this._musikWache();
    }
    this._aufHoehe();
    this._ladefrage();
  }

  // Passt die Uebersicht mit einpassen: true in die Hoehe des Bildschirms (seit 0.18.49, Office im Buero): der Rahmen wird hoechstens auf
  // die Haelfte verkleinert, nie vergroessert. Gemessen bei jedem Zeichnen und immer ohne Zoom, in voller Breite: verkleinert wird der
  // Rahmen breiter und sein Inhalt niedriger, gemessen im Zoom sprang der Wert sonst hin und her. Zoom ab und wieder an geschieht in
  // einem Schritt, ohne Bild dazwischen. Ein gedrehtes Tablet stellt sich so binnen Sekunden um.
  _aufHoehe() {
    if (!(this._config && this._config.einpassen === true) || wandHaelfte(this._config) || typeof innerHeight !== "number" || innerHeight <= 0) return;
    const r = this.shadowRoot && this.shadowRoot.querySelector(".einpassen");
    if (!r) return;
    // Seit 0.18.50 hochkant immer untereinander (ein Tablet hochkant zeigte zwei Kacheln
    // nebeneinander): hochkant ist es breiter als 640 Punkte, ab da stellt die Uebersicht sonst zwei Spalten.
    this._hochkant = wandQuelle.hoehe() > wandQuelle.breite();
    r.classList.toggle("hoch", this._hochkant);
    r.style.zoom = "";
    const platz = innerHeight - 16, natur = r.getBoundingClientRect().height;
    // Seit 0.18.52 auch groesser, hoechstens 1,3 (die anderen gewinnen dadurch Hoehe; hochkant war unten sonst Platz frei).
    let neu = natur > 0 ? Math.max(0.5, Math.min(1.3, Math.floor((platz / natur) * 100) / 100)) : 1;
    r.style.zoom = neu !== 1 ? String(neu) : "";
    // Verkleinert wird der Rahmen breiter; an einer Grenze der Breite kann er dabei hoeher werden (im Pruefstand am Handy 887 statt 884
    // von 900): dann in Schritten von 2 % nachlegen, hoechstens zwoelfmal.
    for (let i = 0; i < 12 && neu > 0.5 && r.getBoundingClientRect().height > platz; i++) {
      neu = Math.max(0.5, Math.round((neu - 0.02) * 100) / 100);
      r.style.zoom = String(neu);
    }
    this._hoehenZoom = neu;
  }

  // Das Fenster "Wann laden?" (seit 0.18.48): ein Popup auf den Tablets; es schliesst sich,
  // sobald auf einem anderen Geraet gewaehlt ist,
  // spaetestens nach 30 Minuten. An der Wand (ladefrage: false schaltet es ab, ladefrage: true auch anderswo) geht es von selbst auf,
  // solange die Frage offen ist, hoechstens LADEFRAGE_MS, seit dieses Geraet sie zu dieser Transaktion sieht. Eine Antwort von irgendwo,
  // das Abstecken und die 30 min schliessen es; das X (oder der Hintergrund) schliesst es hier bis zum naechsten Anstecken. Ist die Box
  // kurz weg, bleibt alles, wie es ist. Ein anderes offenes Fenster ersetzt es nicht, es wartet. Quelle ist eine FOXcar-Karte ohne
  // Zeichnen (_lfQuelle) mit der Konfiguration der Uebersicht, damit das Fenster an der Wand gross wird.
  _ladefrage() {
    const cfg = this._config || {};
    if (!(typeof cfg.ladefrage === "boolean" ? cfg.ladefrage : Boolean(wandHaelfte(cfg)))) return;
    const k = this._lfQuelle || (this._lfQuelle = document.createElement("foxhome-car-card"));
    k._config = cfg;
    k._hass = this._hass;
    const lp = k._ladeplan();
    if (!lp || lp.steckt === null) return;
    const offen = this._lfPopup && this._lfPopup.isConnected ? this._lfPopup : null;
    let m = this._lfMerk === undefined ? (this._lfMerk = ladefrageLesen()) : this._lfMerk;
    const merken = (x) => { m = x; this._lfMerk = x; ladefrageSchreiben(x); };
    if (this._lfPopup && !offen && m && !m.zu) merken({ ...m, zu: true });
    this._lfPopup = offen;
    const zu = () => { if (offen) { this._lfPopup = null; offen.schliessen(); } };
    if (!lp.steckt) {
      if (m) merken(null);
      zu();
      return;
    }
    const tx = lp.transaktion || "ohne", jetzt = this._uhr().datum.getTime();
    if (lp.offen && (!m || m.tx !== tx)) merken({ tx, seit: jetzt, zu: false });
    const rest = m && m.tx === tx ? LADEFRAGE_MS - (jetzt - m.seit) : 0;
    if (!(lp.offen && m && m.tx === tx && !m.zu && rest > 0)) return void zu();
    if (offen || document.querySelector(POPUPS.join(", "))) return;
    this._lfPopup = FoxhomeAutoPopup.oeffnen(k, null, { _was: "ladefrage", _zeitlimitBis: Date.now() + rest });
  }
}

// --- FOXmusic (seit 0.17.0) ----------------------------------------------------------------------------------------------
// Seit 05.11. FOXmusic, ein Mediaplayer zum Auswaehlen der Musik, als eigene Seite.
// Eine Seite wie die Bereiche: links, was laeuft (Bild, Titel, Fortschritt,
// Zurueck, Play/Pause, Weiter, Lautstaerke), rechts die Auswahl in vier Reitern (Zuletzt, Favoriten, Radio, Suche) als Kacheln; ein
// Tipp auf eine Kachel spielt sofort. An der Wand steht FOXmusic rechts in der Leiste nach FOXdev und Haus; in der Uebersicht hat es
// keine Spalte (die bleibt bei den vier Bereichen), dort zeigt der Musik-Knopf den Stand.
// Alles geht ueber HA: lesen mit music_assistant.get_library und .search (mit Antwort, ohne Wirkung), spielen mit
// music_assistant.play_media, steuern mit den Diensten des Mediaplayers. Gespielt wird auf der Gruppe von Music Assistant
// (musikZiele), nie auf einem Geraet, das hier fest steht.
export const FOXMUSIC = { je_art: 8, such_je_art: 6, such_pause_ms: 700, such_min: 2, such_merken: 4, laut_schritt: 0.05, laut_warten_ms: 600,
  laut_halten_ms: 4000, doppelt_ms: 1500, laden_max_ms: 90000 };
// Seit 0.18.1 die Ladesperre (05.11.: Music Assistant brauchte lange, die Musik lief versetzt).
// Ein Befehl, der Music Assistant laden laesst (eine Kachel, Zurueck, Play/Pause,
// Weiter), sperrt die anderen derselben Karte, bis HA antwortet, hoechstens laden_max_ms lang (musik_laden_max_ms in der Konfiguration).
// Music Assistant arbeitet die Befehle einer Gruppe nacheinander ab: am 05.11. wartete jeder weitere Tipp 30 s auf den haengenden davor
// (zwoelfmal "Timed out (30s) acquiring playback lock", Spotify drosselte) und lief dann ohne Sperre parallel. Die Lautstaerke sperrt
// nicht und wird nicht gesperrt. Die Sperre gilt je Karte, an der Wand also je iPad.
export const MUSIK_LADEN = ["zurueck", "spielen", "weiter"];
export function musikLaedt(kennung) {
  const k = String(kennung || "");
  return k.startsWith("spielen:") || MUSIK_LADEN.some((w) => k === `steuer:${w}`);
}
const MUSIK_TEXT = { laedt: "Music Assistant lädt … bitte warten.", noch: "Music Assistant lädt noch … bitte warten.",
  stumm: "Music Assistant antwortet nicht – noch einmal tippen." };
export const MUSIK_REITER = [["zuletzt", "Zuletzt", "uhr"], ["favoriten", "Favoriten", "herz"], ["radio", "Radio", "radio"], ["suche", "Suche", "lupe"]];
const MUSIK_ART = { playlist: "Playlist", album: "Album", track: "Titel", artist: "Künstler", radio: "Sender", podcast: "Podcast", audiobook: "Hörbuch" };
const MUSIK_ARTEN = { playlist: "Playlists", album: "Alben", track: "Titel", artist: "Künstler", radio: "Sender", podcast: "Podcasts", audiobook: "Hörbücher" };
const MUSIK_SYMBOL = { radio: "radio", artist: "person" };
// Was ein Reiter liest: je Art eine Liste aus der Bibliothek von Music Assistant (get_library), die Suche eine Antwort je Art.
export const MUSIK_LISTEN = {
  zuletzt: [["playlist", { order_by: "last_played_desc" }], ["album", { order_by: "last_played_desc" }]],
  favoriten: [["track", { favorite: true }], ["album", { favorite: true }], ["playlist", { favorite: true }], ["artist", { favorite: true }], ["radio", { favorite: true }]],
  radio: [["radio", { order_by: "name" }]],
};
const MUSIK_SUCHE = [["artists", "artist"], ["albums", "album"], ["tracks", "track"], ["playlists", "playlist"], ["radio", "radio"]];
const MUSIK_LEER = { zuletzt: "Noch nichts gespielt.", favoriten: "In Music Assistant ist nichts als Favorit markiert.",
  radio: "Keine Sender in der Bibliothek. Sender findet die Suche.", suche: "Nichts gefunden." };
const MUSIK_ZUSTAND = { playing: ["SPIELT", "laeuft"], paused: ["PAUSE", "wartet"], buffering: ["LÄDT", "wartet"], idle: ["BEREIT", ""], on: ["BEREIT", ""],
  off: ["AUS", ""] };

// Die Gruppe von Music Assistant und ihre Mitglieder: Music Assistant gibt jedem seiner Spieler in HA mass_player_type ("group" oder
// "player"; app_id wechselt mit der Quelle und taugt nicht). Gewaehlt wird musik_gruppe aus der Konfiguration, sonst die Gruppe mit
// den meisten Mitgliedern (gleich viele: die erste nach entity_id). Die Woerter der Mitglieder sind ihre Namen in HA ohne ein erstes
// Wort, das alle gemeinsam haben ("iPad Links" und "iPad Rechts" werden "Links" und "Rechts").
export function musikZiele(hass, config) {
  const states = (hass && hass.states) || {};
  const istGruppe = (s) => Boolean(s && s.attributes && s.attributes.mass_player_type === "group" && Array.isArray(s.attributes.group_members)
    && s.attributes.group_members.length > 0);
  const wahl = config && config.musik_gruppe;
  const g = wahl && istGruppe(states[wahl]) ? states[wahl]
    : Object.values(states).filter((s) => s && String(s.entity_id).startsWith("media_player.") && istGruppe(s))
      .sort((a, b) => b.attributes.group_members.length - a.attributes.group_members.length || (a.entity_id < b.entity_id ? -1 : 1))[0];
  if (!g) return { gruppe: null, name: "", mitglieder: [] };
  const ids = g.attributes.group_members.filter((id) => states[id]);
  const namen = ids.map((id) => String((states[id].attributes && states[id].attributes.friendly_name) || id));
  const erstes = namen.length > 1 ? namen[0].split(" ")[0] : "";
  const kurz = erstes && namen.every((n) => n.startsWith(`${erstes} `) && n.length > erstes.length + 1) ? namen.map((n) => n.slice(erstes.length + 1)) : namen;
  return { gruppe: g.entity_id, name: String((g.attributes && g.attributes.friendly_name) || g.entity_id),
    mitglieder: ids.map((id, i) => ({ id, wort: kurz[i] })) };
}

// Wie weit das Stueck ist (Sekunden): die gemeldete Position, solange es spielt plus die Zeit seit der Meldung, hoechstens die Dauer.
export function musikPosition(st, jetztMs) {
  const a = (st && st.attributes) || {};
  const dauer = rohZahl(a.media_duration), pos = rohZahl(a.media_position);
  if (dauer === null || !(dauer > 0) || pos === null) return null;
  const gemeldet = ms(a.media_position_updated_at);
  const seit = st.state === "playing" && gemeldet !== null ? Math.max(0, (jetztMs - gemeldet) / 1000) : 0;
  return { pos: Math.min(dauer, Math.max(0, pos + seit)), dauer };
}

export function musikZeit(sekunden) {
  const t = Math.max(0, Math.floor(sekunden));
  return `${Math.floor(t / 60)}:${zwei(t % 60)}`;
}

// Ein Bild nur, wenn die Seite es laden darf: relativ (HAs eigener Bildweg) und https immer, http nur auf einer http-Seite. Ueber die
// Fernverbindung (https) waeren die Bilder, die Music Assistant selbst im Hausnetz ueber http ausliefert, blockiert; dann steht das
// Symbol der Art da.
export function musikBild(url, seiteHttps) {
  const u = String(url || "");
  if (u.startsWith("/") && !u.startsWith("//")) return u;
  if (/^https:\/\//i.test(u)) return u;
  if (/^http:\/\//i.test(u)) return seiteHttps ? "" : u;
  return "";
}

// Die Eintraege einer Antwort von Music Assistant als Kacheln: uri, Art, Name, darunter Kuenstler (und Fassung) oder die Art, Bild.
export function musikEintraege(liste, art) {
  return (Array.isArray(liste) ? liste : []).filter((x) => x && x.uri && x.name).map((x) => {
    const a = String(x.media_type || art || "");
    const kuenstler = Array.isArray(x.artists) ? x.artists.map((k) => k && k.name).filter(Boolean).join(", ") : "";
    return { uri: String(x.uri), art: a, name: String(x.name), unter: [kuenstler, x.version ? String(x.version) : ""].filter(Boolean).join(" · ") || MUSIK_ART[a] || "",
      bild: x.image ? String(x.image) : "" };
  });
}

class FoxhomeMusikCard extends FoxhomeKarte {
  get teil() { return "musik"; }
  get titel() { return "FOXmusic"; }
  get spruch() { return "Musik im ganzen Haus."; }
  get logo() { return "FOXmusic.webp"; }
  get standardZeitraum() { return "tag"; }
  // FOXmusic liest die Spieler und die Bibliothek von Music Assistant ueber HA, nicht den Katalog von FOXhome.
  get _brauchtKatalog() { return false; }

  get _musikHttps() {
    return typeof location !== "undefined" && location.protocol === "https:";
  }

  get _musikJetztMs() {
    return this._config && this._config.jetzt ? Date.parse(this._config.jetzt) : Date.now();
  }

  get _musikReiter() {
    const vorgabe = this._config && this._config.musik_reiter;
    return this._musikReiterWahl || (MUSIK_REITER.some(([id]) => id === vorgabe) ? vorgabe : "zuletzt");
  }

  // Nach dem Zeichnen: einmal auf Eingaben hoeren (Suche) und auf Bilder, die nicht laden, das Suchfeld fuellen und eine neue Liste
  // nach oben rollen.
  _zeichnen() {
    super._zeichnen();
    if (!this.shadowRoot) return;
    if (!this._musikHoert) {
      this._musikHoert = true;
      this.shadowRoot.addEventListener("input", (e) => this._musikEingabe(e));
      this.shadowRoot.addEventListener("keydown", (e) => this._musikTaste(e));
      this.shadowRoot.addEventListener("error", (e) => this._musikBildFehlt(e), true);
    }
    this._musikSuchfeld();
  }

  // Ein Bild, das nicht laedt (kaputte Adresse, Music Assistant aus), steht danach als Symbol da und wird nicht bei jedem Zeichnen neu
  // versucht. Gemerkt werden hoechstens 200 Adressen.
  _musikBildFehlt(e) {
    const bild = e && e.target;
    if (!bild || bild.tagName !== "IMG") return;
    const url = bild.getAttribute("src") || "";
    if (!this._musikOhneBild || this._musikOhneBild.size >= 200) this._musikOhneBild = new Set();
    if (!url || this._musikOhneBild.has(url)) return;
    this._musikOhneBild.add(url);
    this._planen();
  }

  _musikBildVon(url) {
    const bild = musikBild(url, this._musikHttps);
    return bild && !(this._musikOhneBild && this._musikOhneBild.has(bild)) ? bild : "";
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    clearTimeout(this._musikSuchUhr);
    this._musikSuchUhr = null;
    // Seit 0.18.1 endet die Ladesperre mit der Karte: eine wieder eingehaengte Karte bleibt nicht gesperrt.
    this._musikEntsperren(this._musikLaedt);
    // Eine Lautstaerke, die noch auf ihre Sekunde wartet, geht jetzt hinaus (die Wand kehrt etwa zur Uebersicht zurueck).
    if (this._musikLautUhr) {
      clearTimeout(this._musikLautUhr);
      this._musikLautUhr = null;
      if (this._musikLautSenden) this._musikLautSenden();
    }
  }

  // An der Wand: links was laeuft, rechts die Auswahl. Die Auswahl des anderen iPads misst nur mit (sie ist so hoch wie der Platz) und
  // bleibt leer, damit das linke iPad weder Bibliothek noch Bilder liest.
  _teile() {
    const z = musikZiele(this._hass, this._config);
    const rechts = (wandHaelfte(this._config) || "links") === "rechts";
    return { links: this._musikJetzt(z), rechts: rechts ? this._musikAuswahl(z) : '<div class="mauswahl"></div>' };
  }

  // Eine Seite (Handy, Tablet): beides, der Hinweis nur einmal (unter der Auswahl).
  _inhalt() {
    const z = musikZiele(this._hass, this._config);
    return `<div class="mseite">${this._musikJetzt(z, false)}${this._musikAuswahl(z)}</div>`;
  }

  _musikZiel(z) {
    return z.gruppe;
  }

  // Links: die Gruppe mit ihrem Zustand, das Bild (HAs eigener Bildweg), Titel, Kuenstler und Album, der Fortschritt (der Balken laeuft
  // bis zum naechsten Zeichnen selbst weiter), Zurueck, Play/Pause und Weiter, die Lautstaerke.
  _musikJetzt(z, mitHinweis = true) {
    const hinweis = mitHinweis ? this._musikHinweisFeld() : "";
    if (!z.gruppe) {
      return `<div class="mjetzt">${this._kopf("musik", "Keine Gruppe", "", "")}
        <div class="hinweis">Music Assistant meldet in Home Assistant keine Gruppe mit Spielern.</div>${hinweis}</div>`;
    }
    const ziel = this._musikZiel(z), st = this._hass.states[ziel], a = (st && st.attributes) || {};
    const zustand = st ? st.state : "unavailable";
    const [wort, klasse] = MUSIK_ZUSTAND[zustand] || ["NICHT ERREICHBAR", "fehler"];
    const geht = Boolean(st) && !FEHLT.has(String(zustand));
    const unter = z.mitglieder.map((m) => m.wort).join(" und ");
    const titel = text(a.media_title), kuenstler = text(a.media_artist), album = text(a.media_album_name);
    const bild = this._musikBildVon(a.entity_picture_local || a.entity_picture);
    const p = musikPosition(st, this._musikJetztMs);
    let fort = "";
    if (p) {
      // Der Balken wird nur fuer eine neue Meldung von HA neu gesetzt; zwischen zwei Meldungen bleibt sein Stil derselbe, sonst liefe die
      // Animation bei jedem Zeichnen (HA meldet im Haus mehrmals je Sekunde) von vorn an.
      const schluessel = `${ziel}|${zustand}|${a.media_position_updated_at}|${a.media_position}|${a.media_duration}`;
      if (!this._musikFort || this._musikFort.schluessel !== schluessel) {
        const anteil = Math.round((p.pos / p.dauer) * 1000) / 10;
        const lauf = zustand === "playing" && p.dauer > p.pos ? `; animation: mfort ${Math.round(p.dauer - p.pos)}s linear forwards` : "";
        this._musikFort = { schluessel, stil: `width: ${anteil}%${lauf}` };
      }
      fort = `<div class="mfort"><i style="${this._musikFort.stil}"></i></div><div class="mzeit"><span>${musikZeit(p.pos)}</span><span>${musikZeit(p.dauer)}</span></div>`;
    }
    const spielt = zustand === "playing";
    const knopf = (wert, symbol, beschriftung, extra = "") => `<button type="button" class="mknopf rund${extra}${this._musikMarke(`steuer:${wert}`)}"
      data-anzeige="musik-steuer" data-wert="${wert}" aria-label="${beschriftung}"${this._musikZu(`steuer:${wert}`) ? ' aria-disabled="true"' : ""}${geht ? "" : " disabled"}>${ic(symbol)}</button>`;
    const laut = this._musikLautWert(ziel, st);
    const lautFeld = laut === null ? "" : `<div class="mlaut">${ic("laut")}${knopf("leiser", "minus", "Leiser")}
      <span class="mbalken"><i style="width: ${Math.round(laut * 100)}%"></i></span><b>${Math.round(laut * 100)} %</b>${knopf("lauter", "plus", "Lauter")}</div>`;
    return `<div class="mjetzt">${this._kopf("musik", z.name, schutz(unter), `<span class="zustand ${klasse}">${wort}</span>`)}
      <div class="mcover">${bild ? `<img src="${schutz(bild)}" alt="">` : ic("musik")}</div>
      <div class="minfo"><b>${schutz(titel || (geht ? "Nichts ausgewählt" : "Nicht erreichbar"))}</b>${kuenstler ? `<small>${schutz(kuenstler)}</small>` : ""}${album && album !== titel ? `<small>${schutz(album)}</small>` : ""}</div>
      ${fort}<div class="mbedien">${knopf("zurueck", "vorher", "Zurück")}${knopf("spielen", spielt ? "pause" : "start", spielt ? "Pause" : "Abspielen", " gross")}${knopf("weiter", "naechster", "Weiter")}</div>
      ${lautFeld}${hinweis}</div>`;
  }

  // Rechts: die vier Reiter, das Feld der Suche, darunter die Kacheln je Art. Das Feld fuellt die Karte selbst (data-eigen: Neuzeichnen
  // ersetzt es nie, die Tastatur bleibt offen) und steht immer an seinem Platz, ausserhalb der Suche verborgen: abgleichen geht nach
  // der Stelle, ein Feld, das erst mit der Suche dazukaeme, uebernaehme die Liste, die dort stand, mitsamt ihren Kacheln.
  _musikAuswahl(z) {
    const reiter = this._musikReiter;
    const tabs = `<div class="mreihe mreiter">${MUSIK_REITER.map(([id, wort, symbol]) => `<button type="button" class="mknopf${id === reiter ? "" : " zweit"}"
      data-anzeige="musik-reiter" data-wert="${id}" aria-pressed="${id === reiter}">${ic(symbol)}<span>${wort}</span></button>`).join("")}</div>`;
    const feld = `<div class="msuchfeld" data-eigen${reiter === "suche" ? "" : " hidden"}></div>`;
    const l = this._musikListen(reiter, z);
    const st = z.gruppe ? this._hass.states[this._musikZiel(z)] : null;
    const laeuft = st && st.state === "playing" && st.attributes ? String(st.attributes.media_content_id || "") : "";
    const daten = l.gruppen.length ? l.gruppen.map(([titel, eintraege]) => `<div class="mtitel">${titel}</div>
      <div class="mkacheln">${eintraege.map((e) => this._musikKachel(e, laeuft)).join("")}</div>`).join("") : "";
    const leer = l.fehler ? `<div class="hinweis">Music Assistant antwortet nicht: ${schutz(l.fehler)}</div>`
      : !daten ? `<div class="leer">${schutz(l.laeuft ? "lädt …" : l.leer || MUSIK_LEER[reiter])}</div>` : "";
    return `<div class="mauswahl">${tabs}${feld}<div class="mliste">${daten}${leer}</div>${this._musikHinweisFeld()}</div>`;
  }

  // Eine Kachel: Bild (sonst das Symbol der Art), Name, darunter Kuenstler oder Art; was gerade laeuft, steht gruen da.
  _musikKachel(e, laeuftUri) {
    const bild = this._musikBildVon(e.bild);
    const laeuft = Boolean(laeuftUri) && laeuftUri === e.uri;
    return `<button type="button" class="mkachel${laeuft ? " laeuft" : ""}${this._musikMarke(`spielen:${e.uri}`)}" data-anzeige="musik-spielen"
      data-wert="${schutz(e.uri)}" data-art="${schutz(e.art)}" aria-label="${schutz(`${e.name} spielen`)}"${this._musikZu(`spielen:${e.uri}`) ? ' aria-disabled="true"' : ""}><span class="mbild${e.art === "artist" ? " rund" : ""}">${bild
  ? `<img src="${schutz(bild)}" alt="" loading="lazy">` : ic(MUSIK_SYMBOL[e.art] || "musik")}</span><b>${schutz(e.name)}</b><small>${schutz(laeuft ? "läuft" : e.unter)}</small></button>`;
  }

  // Der Eintrag von Music Assistant in HA (die Dienste verlangen ihn): musik_eintrag aus der Konfiguration, sonst ueber das Geraet der
  // Gruppe (hass.devices fuehrt seine Eintraege).
  _musikEintrag(z) {
    const vorgabe = this._config && this._config.musik_eintrag;
    if (vorgabe) return String(vorgabe);
    const h = this._hass, e = h && h.entities && z.gruppe ? h.entities[z.gruppe] : null;
    const d = e && e.device_id && h.devices ? h.devices[e.device_id] : null;
    return (d && (d.primary_config_entry || (Array.isArray(d.config_entries) ? d.config_entries[0] : null))) || null;
  }

  _musikListen(reiter, z) {
    if (!z.gruppe) return { gruppen: [], laeuft: false, fehler: null, leer: "Keine Gruppe in Music Assistant." };
    const eintrag = this._musikEintrag(z);
    if (!eintrag) return { gruppen: [], laeuft: false, fehler: null, leer: "Music Assistant ist in Home Assistant nicht zu finden." };
    if (reiter === "suche") {
      const q = this._musikSuche || "";
      if (!q) return { gruppen: [], laeuft: false, fehler: null, leer: "Titel, Künstler, Album, Playlist oder Sender eingeben." };
      const r = this._musikLesen(`suche:${q}`, "search", { config_entry_id: eintrag, name: q, media_type: MUSIK_SUCHE.map(([, art]) => art), limit: FOXMUSIC.such_je_art });
      const d = r.daten && typeof r.daten === "object" ? r.daten : {};
      return { gruppen: MUSIK_SUCHE.map(([schluessel, art]) => [MUSIK_ARTEN[art], musikEintraege(d[schluessel], art)]).filter(([, e]) => e.length),
        laeuft: r.laeuft, fehler: r.daten ? null : r.fehler };
    }
    const listen = (MUSIK_LISTEN[reiter] || []).map(([art, extra]) => [art, this._musikLesen(`${reiter}:${art}`, "get_library",
      { config_entry_id: eintrag, media_type: art, limit: FOXMUSIC.je_art, ...extra })]);
    return { gruppen: listen.map(([art, r]) => [MUSIK_ARTEN[art], musikEintraege(r.daten && r.daten.items, art)]).filter(([, e]) => e.length),
      laeuft: listen.some(([, r]) => r.laeuft), fehler: listen.every(([, r]) => r.daten) ? null : listen.map(([, r]) => r.fehler).find(Boolean) || null };
  }

  // Liest ueber _dienstLesen (eine Minute zwischengespeichert). Von der Suche bleiben nur die letzten such_merken Anfragen.
  _musikLesen(schluessel, dienst, daten) {
    if (schluessel.startsWith("suche:") && this._dienste_) {
      const alte = Object.keys(this._dienste_).filter((k) => k.startsWith("musik:suche:") && k !== `musik:${schluessel}`);
      for (const k of alte.slice(0, Math.max(0, alte.length - (FOXMUSIC.such_merken - 1)))) delete this._dienste_[k];
    }
    return this._dienstLesen(`musik:${schluessel}`, "music_assistant", dienst, daten);
  }

  // Seit 0.18.1 steht waehrend der Ladesperre ihr Hinweis da, vor jedem anderen.
  _musikHinweisFeld() {
    const l = this._musikLaedt;
    if (l) return `<div class="hinweis laedt" role="status">${l.noch ? MUSIK_TEXT.noch : MUSIK_TEXT.laedt}</div>`;
    const h = this._musikHinweis;
    if (h && Date.now() - h.zeit > POPUP_ZEITEN.hinweis_ms) this._musikHinweis = null;
    return this._musikHinweis ? `<div class="hinweis" role="status">${schutz(this._musikHinweis.text)}</div>` : "";
  }

  _musikHinweisSetzen(t) {
    this._musikHinweis = t ? { text: t, zeit: Date.now() } : null;
    this._planen();
  }

  _klick(ereignis) {
    const knopf = ereignis.target && ereignis.target.closest ? ereignis.target.closest("button[data-anzeige]") : null;
    const anzeige = knopf ? knopf.dataset.anzeige || "" : "";
    if (!anzeige.startsWith("musik-")) {
      super._klick(ereignis);
      return;
    }
    const wert = knopf.dataset.wert || "";
    if (anzeige === "musik-reiter") {
      if (MUSIK_REITER.some(([id]) => id === wert) && wert !== this._musikReiter) {
        this._musikReiterWahl = wert;
        this._musikListeOben = true;
        this._planen();
      }
    } else if (anzeige === "musik-spielen") this._musikSpielen(wert, knopf.dataset.art || "");
    else if (anzeige === "musik-steuer") this._musikSteuern(wert);
    else if (anzeige === "musik-leeren") this._musikLeeren();
  }

  // Ein Tipp auf eine Kachel spielt sofort auf der Gruppe: Playlist, Album, Kuenstler und Sender ersetzen die Warteschlange, ein Titel
  // spielt jetzt. Derselbe Tipp binnen doppelt_ms (ein Doppeltipp) geht nicht noch einmal hinaus, seit 0.18.1 waehrend der Ladesperre
  // gar keiner.
  _musikSpielen(uri, art) {
    const z = musikZiele(this._hass, this._config), ziel = this._musikZiel(z);
    if (!ziel || !uri) return;
    if (this._musikWartet()) return;
    const jetzt = Date.now(), alt = this._musikZuletzt;
    if (alt && alt.uri === uri && jetzt - alt.zeit < FOXMUSIC.doppelt_ms) return;
    this._musikZuletzt = { uri, zeit: jetzt };
    this._musikSenden(`spielen:${uri}`, "music_assistant", "play_media",
      { entity_id: ziel, media_id: uri, ...(MUSIK_ART[art] ? { media_type: art } : {}), enqueue: art === "track" ? "play" : "replace" });
  }

  _musikSteuern(wert) {
    const z = musikZiele(this._hass, this._config), ziel = this._musikZiel(z);
    if (!ziel) return;
    if (wert === "leiser" || wert === "lauter") {
      this._musikLaut(ziel, wert === "lauter" ? 1 : -1);
      return;
    }
    const dienst = { zurueck: "media_previous_track", spielen: "media_play_pause", weiter: "media_next_track" }[wert];
    if (dienst && this._musikWartet()) return;
    if (dienst) this._musikSenden(`steuer:${wert}`, "media_player", dienst, { entity_id: ziel });
  }

  // Lautstaerke in Schritten von laut_schritt: jeder Tipp zeigt den neuen Wert sofort, gesendet wird laut_warten_ms nach dem letzten
  // (volume_set), und bis laut_halten_ms danach gilt der eigene Wert, bis HA ihn meldet.
  _musikLaut(ziel, richtung) {
    const basis = this._musikLautWert(ziel, this._hass.states[ziel]);
    if (basis === null) return;
    const neu = Math.max(0, Math.min(1, Math.round((basis + richtung * FOXMUSIC.laut_schritt) * 100) / 100));
    const warten = (this._config && this._config.musik_laut_warten_ms) || FOXMUSIC.laut_warten_ms;
    this._musikLautStand = { ziel, wert: neu, bis: Date.now() + warten + FOXMUSIC.laut_halten_ms };
    this._musikLautSenden = () => {
      this._musikLautSenden = null;
      this._musikSenden("steuer:laut", "media_player", "volume_set", { entity_id: ziel, volume_level: neu });
    };
    clearTimeout(this._musikLautUhr);
    this._musikLautUhr = setTimeout(() => {
      this._musikLautUhr = null;
      if (this._musikLautSenden) this._musikLautSenden();
    }, warten);
    this._planen();
  }

  _musikLautWert(ziel, st) {
    const l = this._musikLautStand;
    if (l && l.ziel === ziel && Date.now() < l.bis) return l.wert;
    return rohZahl(st && st.attributes ? st.attributes.volume_level : null);
  }

  // Der einzige Weg hinaus: ein Dienst von HA. Ohne Verbindung geht nichts (das Frontend schickte es sonst spaeter); eine Ablehnung
  // steht als Hinweis da. Seit 0.18.1 setzt ein Befehl, der laden laesst (musikLaedt), die Ladesperre; sie endet mit der Antwort von
  // HA, auch mit einer Ablehnung.
  _musikSenden(kennung, domain, dienst, daten) {
    const hass = this._hass;
    if (!hass || typeof hass.callService !== "function") return;
    if (hass.connected === false) return this._musikHinweisSetzen("keine Verbindung zu Home Assistant – nicht gesendet");
    this._musikSendet = kennung;
    this._musikHinweis = null;
    const sperre = musikLaedt(kennung) ? this._musikSperren(kennung) : null;
    Promise.resolve()
      .then(() => hass.callService(domain, dienst, daten))
      .catch((f) => { this._musikHinweis = { text: `abgelehnt: ${String((f && (f.message || f.error || f)) || "ohne Grund")}`, zeit: Date.now() }; })
      .finally(() => {
        if (this._musikSendet === kennung) this._musikSendet = null;
        if (sperre) this._musikEntsperren(sperre);
        this._planen();
      });
    this._planen();
  }

  // Die Ladesperre (seit 0.18.1) haelt hoechstens laden_max_ms. Danach sagt der Hinweis, dass Music Assistant nicht antwortet, und ein
  // neuer Tipp geht wieder hinaus; eine spaete Antwort aendert an einer neueren Sperre nichts.
  _musikSperren(kennung) {
    this._musikEntsperren(this._musikLaedt);
    const sperre = { kennung, noch: false };
    this._musikLaedt = sperre;
    const max = (this._config && this._config.musik_laden_max_ms) || FOXMUSIC.laden_max_ms;
    this._musikLadenUhr = setTimeout(() => {
      if (this._musikLaedt !== sperre) return;
      this._musikEntsperren(sperre);
      if (this._musikSendet === kennung) this._musikSendet = null;
      this._musikHinweisSetzen(MUSIK_TEXT.stumm);
    }, max);
    return sperre;
  }

  _musikEntsperren(sperre) {
    if (!sperre || this._musikLaedt !== sperre) return;
    clearTimeout(this._musikLadenUhr);
    this._musikLadenUhr = null;
    this._musikLaedt = null;
  }

  // Ein Tipp waehrend der Ladesperre geht nicht hinaus; der Hinweis sagt dann "lädt noch".
  _musikWartet() {
    const l = this._musikLaedt;
    if (!l) return false;
    l.noch = true;
    this._planen();
    return true;
  }

  // Wie ein Knopf oder eine Kachel aussieht: " sendet", solange sein Befehl unterwegs ist oder seine Ladesperre haelt, " gesperrt" (mit
  // aria-disabled), solange ein anderer laedt. Anklickbar bleibt er, damit der Hinweis "lädt noch" sagen kann.
  _musikMarke(kennung) {
    const l = this._musikLaedt;
    if (this._musikSendet === kennung || (l && l.kennung === kennung)) return " sendet";
    return this._musikZu(kennung) ? " gesperrt" : "";
  }

  _musikZu(kennung) {
    const l = this._musikLaedt;
    return Boolean(l && l.kennung !== kennung && musikLaedt(kennung));
  }

  // Die Suche: such_pause_ms nach dem letzten Zeichen (ab such_min Zeichen), mit Enter sofort; Enter schliesst die Tastatur, damit die
  // Treffer zu sehen sind.
  _musikEingabe(e) {
    const feld = e && e.target;
    if (!feld || !feld.classList || !feld.classList.contains("msuche")) return;
    this._musikText = feld.value;
    clearTimeout(this._musikSuchUhr);
    this._musikSuchUhr = setTimeout(() => {
      this._musikSuchUhr = null;
      this._musikSuchen();
    }, (this._config && this._config.musik_such_pause_ms) || FOXMUSIC.such_pause_ms);
  }

  _musikTaste(e) {
    const feld = e && e.target;
    if (!e || e.key !== "Enter" || !feld || !feld.classList || !feld.classList.contains("msuche")) return;
    e.preventDefault();
    clearTimeout(this._musikSuchUhr);
    this._musikSuchUhr = null;
    this._musikText = feld.value;
    this._musikSuchen();
    if (typeof feld.blur === "function") feld.blur();
  }

  _musikSuchen() {
    const q = String(this._musikText || "").trim();
    const neu = q.length >= FOXMUSIC.such_min ? q : "";
    if (neu === (this._musikSuche || "")) return;
    this._musikSuche = neu;
    this._musikListeOben = true;
    this._planen();
  }

  _musikLeeren() {
    clearTimeout(this._musikSuchUhr);
    this._musikSuchUhr = null;
    this._musikText = "";
    this._musikSuche = "";
    const feld = this.shadowRoot && this.shadowRoot.querySelector("input.msuche");
    if (feld) {
      feld.value = "";
      feld.focus({ preventScroll: true });
    }
    this._planen();
  }

  // Das Suchfeld legt die Karte einmal selbst an (data-eigen); es behaelt, was getippt ist, auch ueber einen Wechsel des Reiters.
  _musikSuchfeld() {
    const kasten = this.shadowRoot.querySelector(".msuchfeld[data-eigen]");
    if (kasten && !kasten.firstChild) {
      kasten.innerHTML = `${ic("lupe")}<input class="msuche" type="search" enterkeyhint="search" autocomplete="off" autocorrect="off" autocapitalize="off"
        spellcheck="false" placeholder="Titel, Künstler, Album, Playlist, Sender" aria-label="Musik suchen"><button type="button" class="mleeren"
        data-anzeige="musik-leeren" aria-label="Suche leeren">${ic("kreuz")}</button>`;
      kasten.querySelector("input").value = this._musikText || "";
    }
    if (this._musikListeOben) {
      this._musikListeOben = false;
      for (const l of this.shadowRoot.querySelectorAll(".mliste")) l.scrollTop = 0;
    }
  }
}

// --- FOXcook (seit 0.18.0) -----------------------------------------------------------------------------------------------
// Seit 05.11. FOXcook auf dem Dashboard (rechts nach FOXmusic, an der Wand je iPad ein eigenes FOXcook).
// FOXcook selbst
// bleibt, wie es ist (eigenes Repo, eigener Chat). FOXhome bettet seine Seite ein wie das Dashboard "dashboard-foxcook" und nimmt von
// dort die Adresse mit der Version (?v=): so zieht jede neue Version mit, und HA haelt /local sonst 31 Tage im Speicher des Geraets.
// FOXcook holt sich HA ueber window.parent wie dort (Einkaufsliste, Essensplan). Die unsichtbare Haelfte des anderen iPads bleibt leer.
export const FOXCOOK = { dashboard: "dashboard-foxcook", ersatz: "/local/foxcook/index.html", melden_ms: 2000 };
const COOK_BERUEHRUNG = ["pointerdown", "touchstart", "keydown", "wheel", "input"];

// Die Adresse aus der Konfiguration des Dashboards: die Strategie iframe (url) oder die erste Karte iframe einer Ansicht; sonst leer.
export function foxcookAdresse(cfg) {
  if (!cfg || typeof cfg !== "object") return "";
  if (cfg.strategy && typeof cfg.strategy.url === "string") return cfg.strategy.url;
  for (const v of Array.isArray(cfg.views) ? cfg.views : []) {
    for (const k of Array.isArray(v && v.cards) ? v.cards : []) if (k && k.type === "iframe" && typeof k.url === "string") return k.url;
  }
  return "";
}

// Seit 0.18.2 (05.11.: nicht dieselbe Anzeige auf beiden Tablets; zum Wandmodus, den der
// FOXcook-Chat baut): an der Wand bekommt FOXcook seine Haelfte in der Adresse, wand=links oder wand=rechts. Links wird
// gestoebert, rechts gekocht; die beiden iPads stimmen sich in FOXcook ueber einen Helfer ab. Ohne Wand bleibt die Adresse,
// wie sie ist. FOXcook bis 2.15 liest keine Parameter, dort schadet der Zusatz nicht. Ein wand= der Adresse wird ersetzt, ein Anker
// bleibt hinten.
export function foxcookWand(url, haelfte) {
  const u = String(url || "");
  if (!u || (haelfte !== "links" && haelfte !== "rechts")) return u;
  const [ohneAnker, ...anker] = u.split("#");
  const [pfad, ...suche] = ohneAnker.split("?");
  const p = new URLSearchParams(suche.join("?"));
  p.set("wand", haelfte);
  return `${pfad}?${p.toString()}${anker.length ? `#${anker.join("#")}` : ""}`;
}

class FoxhomeCookCard extends FoxhomeKarte {
  get teil() { return "cook"; }
  get titel() { return "FOXcook"; }
  get spruch() { return "Unser Kochbuch."; }
  get logo() { return "FOXcook.webp"; }
  get standardZeitraum() { return "tag"; }
  // FOXcook liest nichts aus dem Katalog von FOXhome.
  get _brauchtKatalog() { return false; }

  // Die Adresse, einmal je Karte festgelegt: ein offenes FOXcook laedt nie neu (ein laufender Timer ginge sonst verloren); eine neue
  // Version gilt beim naechsten Oeffnen. foxcook_url in der Konfiguration geht vor. Nur eine Adresse auf HA selbst (/…) gilt; ohne
  // Antwort des Dashboards die Seite ohne Version.
  _cookAdresse() {
    if (this._cookUrl) return this._cookUrl;
    const vorgabe = this._config && this._config.foxcook_url;
    if (vorgabe) return (this._cookUrl = String(vorgabe));
    const r = this._verlauf("foxcook", { type: "lovelace/config", url_path: (this._config && this._config.foxcook_dashboard) || FOXCOOK.dashboard });
    if (r.laeuft) return "";
    const url = foxcookAdresse(r.daten);
    this._cookUrl = url && url.startsWith("/") && !url.startsWith("//") ? url : FOXCOOK.ersatz;
    return this._cookUrl;
  }

  _cookFeld() {
    const url = this._cookAdresse();
    return url ? `<iframe class="cookrahmen" src="${schutz(foxcookWand(url, wandHaelfte(this._config)))}" title="FOXcook" allow="screen-wake-lock; autoplay; fullscreen"></iframe>`
      : '<div class="cookleer">FOXcook lädt …</div>';
  }

  _inhalt() {
    return this._cookFeld();
  }

  // An der Wand zeigt jedes iPad ein eigenes FOXcook in seiner Haelfte; die Haelfte des anderen bleibt leer (sie misst nur mit). Seit
  // 0.18.2 weiss FOXcook ueber wand= in der Adresse, welche Haelfte es ist.
  _teile() {
    const eigen = wandHaelfte(this._config) || "links";
    return { links: eigen === "links" ? this._cookFeld() : "", rechts: eigen === "rechts" ? this._cookFeld() : "" };
  }

  _zeichnen() {
    super._zeichnen();
    if (!this.shadowRoot) return;
    for (const f of this.shadowRoot.querySelectorAll("iframe.cookrahmen")) {
      if (f._foxhomeHaken) continue;
      f._foxhomeHaken = true;
      f.addEventListener("load", () => this._cookHaken(f));
      this._cookHaken(f);
    }
  }

  // Beruehrungen in FOXcook kommen nicht bis zum Fenster der Wand (eigenes Dokument). Die Karte hoert im iframe mit (gleiche Herkunft)
  // und meldet sie der Wand als "foxhome-beruehrt", hoechstens alle melden_ms: Kochen haelt die Seite so offen.
  _cookHaken(f) {
    let w = null;
    try {
      w = f.contentWindow;
      if (!w || !w.document || w.location.href === "about:blank" || w.__foxhomeGehoert) return;
    } catch (_f) {
      return;
    }
    w.__foxhomeGehoert = true;
    const melden = () => {
      const jetzt = Date.now();
      if (jetzt - (this._cookGemeldet || 0) < FOXCOOK.melden_ms) return;
      this._cookGemeldet = jetzt;
      window.dispatchEvent(new CustomEvent("foxhome-beruehrt"));
    };
    for (const art of COOK_BERUEHRUNG) w.addEventListener(art, melden, { capture: true, passive: true });
  }
}

const KARTEN = [...MODULE, ...MODULE_ZUSATZ,
  ["foxhome-musik-card", FoxhomeMusikCard, "FOXhome: FOXmusic", "Musik über Music Assistant: was läuft, Steuerung, Lautstärke und Auswahl mit Suche"],
  ["foxhome-cook-card", FoxhomeCookCard, "FOXhome: FOXcook", "Das Kochbuch FOXcook als Seite, eingebettet wie im Dashboard „FOXcook“"],
  ["foxhome-uebersicht-card", FoxhomeUebersichtCard, "FOXhome: Übersicht", "Kopfleiste und die vier Bereiche mit ihren Kernfakten; die Geräte bedienbar über FOXplugs"]];
for (const [name, klasse] of KARTEN) {
  if (!customElements.get(name)) customElements.define(name, klasse);
}
window.customCards = window.customCards || [];
for (const [type, , name, description] of KARTEN) {
  if (!window.customCards.some((k) => k.type === type)) window.customCards.push({ type, name, description });
}
