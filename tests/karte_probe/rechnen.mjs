// Oeffentliche Probe der Karte ohne Browser: reine Rechenfunktionen aus foxhome-karten.js mit erfundenen Werten.
// Aufruf (vom Repo aus): node tests/karte_probe/rechnen.mjs [Pfad zur Karte]   (Node 18 oder neuer, ohne Pakete)
// Die Karte laedt hier mit drei Attrappen (window, HTMLElement, customElements); gezeichnet wird nichts.
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

globalThis.window = globalThis;
globalThis.HTMLElement = class {};
globalThis.customElements = { get() { return undefined; }, define() {} };

const hier = path.dirname(fileURLToPath(import.meta.url));
const karte = process.argv[2] || path.join(hier, "..", "..", "custom_components", "foxhome", "frontend", "foxhome-karten.js");
const K = await import(pathToFileURL(path.resolve(karte)).href);

let zahl = 0;
const fehler = [];
const check = (name, ok, detail = "") => {
  zahl += 1;
  if (!ok) fehler.push(`FEHLER: ${name}${detail === "" ? "" : "  [" + detail + "]"}`);
};
const gleich = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const nah = (a, b) => typeof a === "number" && Math.abs(a - b) < 1e-9;
const zeige = (x) => JSON.stringify(x);

// KP01 Zahlen aus Zustaenden
const rz = ["12.5", " 7 ", 0, "0", "unavailable", "unknown", "", "None", true, null, undefined, "abc", "1e3"].map((x) => K.rohZahl(x));
check("KP01 rohZahl: Text und Zahl, Leerraum, 0; unavailable/unknown/leer/None, Wahrheitswert, null, Text ohne Zahl nichts",
  gleich(rz, [12.5, 7, 0, 0, null, null, null, null, null, null, null, null, 1000]), zeige(rz));

// KP02 Leistung und Dauer als Text
const lt = [null, 0, 999.4, 999.6, 1000, 1500, -2300, 12345].map((w) => K.leistung(w));
check("KP02 leistung: W bis unter 1000, sonst kW mit einer Stelle und Komma; ohne Wert der Strich",
  gleich(lt, ["–", "0 W", "999 W", "1000 W", "1,0 kW", "1,5 kW", "-2,3 kW", "12,3 kW"]), zeige(lt));
const dt = [null, NaN, 0, 45, 59.4, 59.6, 125, 600].map((m) => K.dauerText(m));
check("KP02 dauerText: Minuten gerundet, ab 60 Stunden und zweistellige Minuten",
  gleich(dt, ["–", "–", "0 min", "45 min", "59 min", "1 h 00 min", "2 h 05 min", "10 h 00 min"]), zeige(dt));

// KP03 Mitte (Median) und Helligkeit
const mt = [[3, 1, 2], [4, 1, 3, 2], [], null, [1, "2", NaN, 3], [5]].map((w) => K.mitte(w));
check("KP03 mitte: ungerade die mittlere, gerade der Schnitt der beiden, nur endliche Zahlen", gleich(mt, [2, 2.5, null, null, 2, 5]), zeige(mt));
const hl = [255, 1, 0, -5, "128", "unavailable", 300].map((b) => K.helligkeit(b));
check("KP03 helligkeit: 0..255 auf 1..100 %, aus und ungueltig nichts", gleich(hl, [100, 1, null, null, 50, null, 100]), zeige(hl));

// KP04 Kalenderwoche nach ISO 8601
const kw = [[2026, 1, 1], [2026, 12, 31], [2027, 1, 1], [2027, 1, 4], [2024, 12, 30], [2021, 1, 3]].map(([j, m, t]) => K.kalenderwoche(j, m, t));
check("KP04 kalenderwoche: Jahreswechsel nach ISO (2026 hat 53 Wochen)", gleich(kw, [1, 53, 53, 1, 1, 53]), zeige(kw));

// KP05 Wallbox aus dem Hausverbrauch, Tagesbilanz
const ow = [[5000, 3000], [2000, 3000], [5000, 0], [5000, null], [null, 1]].map(([w, a]) => K.ohneWallbox(w, a));
check("KP05 ohneWallbox: Haus ohne Auto, nie unter 0", gleich(ow, [2000, 0, 5000, 5000, null]), zeige(ow));
const tb = K.tagesbilanz([2, 3, null, 1], [1, 0.5, 4, null], [1, 0, 0, 0]);
check("KP05 tagesbilanz: nur Stunden mit Haus und Netz, Wallbox abgezogen, Eigenanteil", gleich(tb, { stunden: 2, verbraucht: 4, netz: 0.5, eigen: 3.5, anteil: 0.875 }), zeige(tb));
check("KP05 tagesbilanz ohne eine volle Stunde: nichts", K.tagesbilanz([null], [1]) === null);
const tn = [K.tagesbilanz([1], [2]), K.tagesbilanz([0], [0])];
check("KP05 tagesbilanz: mehr Netz als Verbrauch gibt Eigenanteil 0; ohne Verbrauch kein Anteil",
  gleich(tn, [{ stunden: 1, verbraucht: 1, netz: 2, eigen: 0, anteil: 0 }, { stunden: 1, verbraucht: 0, netz: 0, eigen: 0, anteil: null }])
  && tn[1].anteil === null, zeige(tn) + " anteil " + String(tn[1] && tn[1].anteil));

// KP06 Preise
const ps = [[30.123, 25.5], [27.08, 27.08], [], [NaN, "x"], [27.084, 27.076]].map((p) => K.preisSpanne(p));
check("KP06 preisSpanne: von bis in ct mit zwei Stellen, gleiche einmal", gleich(ps, ["25,50–30,12 ct", "27,08 ct", null, null, "27,08 ct"]), zeige(ps));
const pr = { zeilen: [{ start: 0, ende: 10, wert: 30 }], laufend: false, monate: [{ start: 20, ende: 100, wert: 25 }], jetzt: 27 };
const pa = [5, 10, 50, 15, 200, NaN].map((t) => K.preisAn(pr, t));
check("KP06 preisAn: Stundenpreis, sonst Monatspreis, vor dem ersten Monat dessen Preis, danach der von jetzt",
  gleich(pa, [30, 25, 25, 25, 27, null]), zeige(pa));
const ko = K.kostenMitPreis([{ wert: 2, start: 5 }, { wert: null, start: 6 }, { wert: 1, start: 50 }], pr);
check("KP06 kostenMitPreis: kWh mal ct durch 100, Luecken zaehlen nicht", nah(ko, 0.85), zeige(ko));
check("KP06 kostenMitPreis mit laufender Menge zum Preis von jetzt", nah(K.kostenMitPreis([{ wert: 2, start: 5 }], pr, 1), 0.87));
check("KP06 kostenMitPreis ohne Preise nichts", K.kostenMitPreis([{ wert: 2, start: 5 }], null) === null);

// KP07 Reichweite
const rw = [[200, 50, 80], [200, 0, 80], [200, 50, 0.5], [200, 50, 101], [0, 50, 80]].map(([k, s, z]) => K.reichweiteAmZiel(k, s, z));
check("KP07 reichweiteAmZiel: Reichweite auf das Ladeziel hochgerechnet, ungueltige Eingaben nichts", gleich(rw, [320, null, null, null, null]), zeige(rw));
const rk = [{ state: "250000", attributes: { unit_of_measurement: "m" } }, { state: "100", attributes: { unit_of_measurement: "mi" } },
  { state: "310", attributes: { unit_of_measurement: "km" } }, { state: "0", attributes: { unit_of_measurement: "km" } },
  { state: "5", attributes: { unit_of_measurement: "ft" } }, null].map((z) => K.reichweiteKm(z));
check("KP07 reichweiteKm: m, km und mi in km; 0, fremde Einheit und kein Zustand nichts",
  rk[0] === 250 && nah(rk[1], 160.9344) && rk[2] === 310 && rk[3] === null && rk[4] === null && rk[5] === null, zeige(rk));

// KP08 Ladestufen einer Wallbox
const ls = K.ladestufen(1380, 11000);
check("KP08 ladestufen 1,4 bis 11 kW: 6 bis 16 A einphasig, dann dreiphasig bis zur Grenze",
  ls.length === 22 && gleich(ls[0], { w: 1380, a: 6, p: 1 }) && gleich(ls[10], { w: 3680, a: 16, p: 1 })
  && gleich(ls[11], { w: 4140, a: 6, p: 3 }) && gleich(ls[21], { w: 11000, a: 16, p: 3 }), zeige([ls.length, ls[0], ls[21]]));
const ls2 = K.ladestufen(1380, 3680);
check("KP08 ladestufen bis 3,7 kW: nur einphasig", ls2.length === 11 && ls2.every((s) => s.p === 1), zeige(ls2.length));
check("KP08 ladestufen ohne gueltige Grenzen: keine", gleich(K.ladestufen(0, 100), []) && gleich(K.ladestufen(1380, 1380), []));

// KP09 Fahrtenbuch: Strecke des Merkzettels und Faktor am EU-Wert
const kf = [1.03, 0.9, 1.2, 0.89, 1.21, "1.03", true, null, undefined, NaN, Infinity].map((x) => K.kmFaktor(x));
check("KP09 kmFaktor: nur Zahlen von 0,9 bis 1,2 (die Raender gelten)", gleich(kf, [1.03, 0.9, 1.2, null, null, null, null, null, null, null, null]), zeige(kf));
const mk = [{ kg0: "5100", kg1: "5104.5" }, { kg0: 5105, kg1: 5104 }, null, { kg0: -1, kg1: 2 }, { kg0: 5100 }, { kg0: 5100, kg1: 5100 }].map((m) => K.merkzettelKm(m));
check("KP09 merkzettelKm: Strecke aus den Tracker-km des Merkzettels, rueckwaerts und unvollstaendig nichts",
  gleich(mk, [4.5, null, null, null, null, 0]), zeige(mk));
const me = [[{ kg0: 5100, kg1: 5104 }, 1.03], [{ kg0: 5100, kg1: 5104 }, 1.5], [{ kg0: 5100, kg1: 5104 }, null], [null, 1.03]]
  .map(([m, f]) => K.merkzettelKmEu(m, f));
check("KP09 merkzettelKmEu: Tracker-km mal Faktor; ohne gueltigen Faktor die Tracker-km", nah(me[0], 4.12) && me[1] === 4 && me[2] === 4 && me[3] === null, zeige(me));

// KP10 Abfuhrtermine und Drucker
const aw = [{ inTagen: 0, datum: "2026-12-16" }, { inTagen: 1, datum: "2026-12-17" }, { inTagen: 3, datum: "2026-12-19" }, { inTagen: 9, datum: "2026-12-25" }]
  .map((t) => K.abholWort(t));
check("KP10 abholWort: heute, morgen, in der Woche der Tag, danach Tag und Datum", gleich(aw, ["heute", "morgen", "Sa", "Fr 25.12."]), zeige(aw));
const dw = [null, {}, { status: "running", fortschritt: "42.4" }, { status: "pause", fortschritt: 7 }, { status: "finish" }, { status: "running" }, { status: "neu" }]
  .map((d) => K.druckWort(d));
check("KP10 druckWort: Zustand als Wort, beim Drucken mit Fortschritt, Unbekanntes wie geliefert",
  gleich(dw, ["aus", "aus", "druckt · 42 %", "pausiert · 7 %", "fertig", "druckt", "neu"]), zeige(dw));

// KP11 Energiefluss
const fw = K.flussWege({ sonne_w: 3000, speicher_w: 0, netz_w: -500, haus_w: 2500, wallbox_w: 0 });
check("KP11 flussWege: Sonne deckt das Haus, Ueberschuss ins Netz",
  fw.mischung === "sonne" && gleich(fw.sonne, { richtung: "vor", farbe: "sonne" }) && gleich(fw.netz, { richtung: "zurueck", farbe: "sonne" })
  && gleich(fw.haus, { richtung: "vor", farbe: "sonne" }) && fw.auto === null && fw.anlage_w === 3000, zeige(fw));
const fn = K.flussWege({ sonne_w: 0, speicher_w: 0, netz_w: 15, haus_w: 400, wallbox_w: null });
check("KP11 flussWege: nachts ohne Anlage, kleine Netzwerte gelten als 0", fn.mischung === "netz" && fn.netz === null && fn.anlage === null
  && gleich(fn.haus, { richtung: "vor", farbe: "netz" }), zeige(fn));
const fs = K.flussWege({ sonne_w: 0, speicher_w: 800, netz_w: 1200, haus_w: 2000, wallbox_w: 0 });
check("KP11 flussWege: Speicher entlaedt, das Netz liefert mehr, also Netzfarbe im Haus", fs.mischung === "speicher" && fs.haus.farbe === "netz", zeige(fs));

// KP12 Teileliste: die Dose eines Geraets (Antwort von FOXhome ueber die Verbindung)
const antwort = { format: 1, ids: { "sensor.alt": "sensor.neu" }, geraete: { "switch.dose_a": "switch.dose_b", "geraet_1": " switch.dose_c ", "switch.leer": "  " } };
let fragen = 0;
const hass = { entities: {}, connection: { sendMessagePromise: async (m) => { fragen += 1; return m && m.type === K.TEILE_BEFEHL ? antwort : null; }, addEventListener() {} } };
const vorher = K.geraetDose(hass, "switch.dose_a");
await new Promise((r) => setTimeout(r, 0));
const nachher = ["switch.dose_a", "geraet_1", "switch.leer", "switch.fremd"].map((k) => K.geraetDose(hass, k));
check("KP12 geraetDose: vor der Antwort der Schluessel selbst, danach die Dose (ohne Rand); leer oder unbekannt der Schluessel",
  vorher === "switch.dose_a" && gleich(nachher, ["switch.dose_b", "switch.dose_c", "switch.leer", "switch.fremd"]) && fragen === 1, zeige([vorher, nachher, fragen]));
check("KP12 teilId: aus ids die aktuelle, sonst die feste", K.teilId(hass, "sensor.alt") === "sensor.neu" && K.teilId(hass, "sensor.x") === "sensor.x");
hass.entities = { neu: true };
K.geraetDose(hass, "switch.dose_a");
await new Promise((r) => setTimeout(r, 0));
check("KP12 neue Entitaeten in HA: FOXhome wird noch einmal gefragt, die Antwort bleibt nutzbar", fragen === 2 && K.geraetDose(hass, "geraet_1") === "switch.dose_c", zeige(fragen));
check("KP12 geraetDose ohne Verbindung: der Schluessel", K.geraetDose({}, "switch.dose_a") === "switch.dose_a" && K.geraetDose(null, "k") === "k");
const kaputt = { entities: {}, connection: { sendMessagePromise: async () => ({ format: 2, ids: {}, geraete: { k: "switch.z" } }), addEventListener() {} } };
K.geraetDose(kaputt, "k");
await new Promise((r) => setTimeout(r, 0));
check("KP12 eine Antwort in fremdem Format gilt nicht", K.geraetDose(kaputt, "k") === "k" && K.teileliste(kaputt) === null);

// waehrend einer offenen Frage keine zweite; nach der Antwort fragen geaenderte Entitaeten noch einmal
let loesen = null, fragen2 = 0;
const hass2 = { entities: {}, connection: { sendMessagePromise: () => { fragen2 += 1; return new Promise((r) => { loesen = () => r(antwort); }); }, addEventListener() {} } };
K.geraetDose(hass2, "switch.dose_a");
await new Promise((r) => setTimeout(r, 0));
hass2.entities = { anders: true };
const waehrend = K.geraetDose(hass2, "switch.dose_a");
await new Promise((r) => setTimeout(r, 0));
const fragenWaehrend = fragen2;
if (loesen) loesen();
await new Promise((r) => setTimeout(r, 0));
const danach = K.geraetDose(hass2, "switch.dose_a");
await new Promise((r) => setTimeout(r, 0));
check("KP12 waehrend einer offenen Frage keine zweite; nach der Antwort fragen geaenderte Entitaeten noch einmal",
  waehrend === "switch.dose_a" && fragenWaehrend === 1 && danach === "switch.dose_b" && fragen2 === 2, zeige([waehrend, fragenWaehrend, danach, fragen2]));

// KP13 Waesche: der Ablauf Waschen -> Umladen -> Trocknen aus der Lage von FOXdev (seit 0.20.5)
const Z13 = "Europe/Berlin", J13 = new Date("2026-12-17T09:00:00Z");
const liste13 = [
  { kennung: "wm_a", name: "Waschmaschine A", profil: "washer", zustand: "laeuft", restzeit_min: 41.6 },
  { kennung: "wm_b", name: "Waschmaschine B", profil: "washer", zustand: "geplant", restzeit_min: null },
  { kennung: "tr", name: "Trockner", profil: "dryer", zustand: "startet" },
  { kennung: "sp", name: "Spuelmaschine", profil: "dishwasher", zustand: "aus" },
];
const roh13 = {
  wm_a: { lage: { ende_erwartet: "2026-12-17T09:42:00Z", trocknen: { status: "gewuenscht", programm_name: "Zeit 60", trockner_key: "tr", trockner_name: "Trockner" } } },
  wm_b: { lage: { start_geplant: "2026-12-17T11:30:00Z", dauer_min: 95, trocknen: { status: "gewuenscht", programm_id: "p7", trockner_key: "tr" } } },
  tr: { lage: { umladen_bis: "2026-12-17T10:00:00Z", ende_erwartet: "2026-12-17T09:55:00Z" } },
  sp: { lage: { trocknen: { status: "gewuenscht" } } },
};
const ab13 = K.waescheAblauf(liste13, roh13);
check("KP13 waescheAblauf: je Waschmaschine mit Wunsch ein Eintrag, die Spuelmaschine nicht; laufend mit Ende und Restzeit, geplant Start plus Dauer",
  gleich(ab13.map((a) => [a.wm, a.status, a.schritt, a.programm, a.trocknerName, a.waschen.laeuft, a.waschen.start, a.waschen.ende, a.waschen.rest]),
    [["wm_a", "gewuenscht", "waschen", "Zeit 60", "Trockner", true, null, Date.parse("2026-12-17T09:42:00Z"), 41.6],
      ["wm_b", "gewuenscht", "waschen", "p7", "Trockner", false, Date.parse("2026-12-17T11:30:00Z"), Date.parse("2026-12-17T13:05:00Z"), null]]), zeige(ab13));
const tx13 = (a) => K.ablaufTexte(a, Z13, J13).map((s) => `${s.titel}: ${s.zeile} [${s.lage}]`);
check("KP13 ablaufTexte gewuenscht: laufend die Restzeit, geplant der Start; Umladen um das Waschende; Trocknen danach (das Programm steht seit 0.21.1 darunter)",
  gleich(ab13.map(tx13), [["Waschen: noch 42 min [jetzt]", "Umladen: ca. 10:42 [offen]", "Trocknen: danach [offen]"],
    ["Waschen: Start 12:30 [jetzt]", "Umladen: ca. 14:05 [offen]", "Trocknen: danach [offen]"]]), zeige(ab13.map(tx13)));
const mitStatus = (felder) => K.waescheAblauf([liste13[0], liste13[2]], { ...roh13, wm_a: { lage: { trocknen: { programm_name: "Zeit 60", trockner_key: "tr",
  trockner_name: "Trockner", nass_seit: "2026-12-17T08:40:00Z", ...felder } } } })[0];
const nass13 = mitStatus({ status: "nass", platz: 2 }), um13 = mitStatus({ status: "umladen", strom_bis: "2026-12-17T10:00:00Z" }), weg13 = mitStatus({ status: "verfallen" });
check("KP13 nass: gewaschen um 09:40, der Trockner ist frei, wenn er fertig ist (10:55), Platz 2",
  gleich(tx13(nass13), ["Waschen: fertig 09:40 [erledigt]", "Umladen: Trockner frei ca. 10:55 · Platz 2 [jetzt]", "Trocknen: danach [offen]"]), zeige(tx13(nass13)));
check("KP13 umladen: jetzt, mit dem Ende der Frist; verfallen: verpasst, Trocknen nicht gestartet; das Programm bleibt am Eintrag",
  gleich(tx13(um13)[1], "Umladen: jetzt, bis 11:00 [achtung]") && um13.schritt === "umladen" && gleich(tx13(weg13)[1], "Umladen: verpasst, Trockner wieder aus [verpasst]")
    && gleich(tx13(weg13)[2], "Trocknen: nicht gestartet [offen]") && [nass13, um13, weg13].every((a) => a.programm === "Zeit 60")
    && gleich(tx13(mitStatus({ status: "nass" }))[1], "Umladen: Trockner frei ca. 10:55 [jetzt]")
    && gleich(K.ablaufTexte({ ...nass13, umladen: { ...nass13.umladen, trocknerFrei: null } }, Z13, J13)[1].zeile, "wartet auf den Trockner · Platz 2"),
  zeige([tx13(um13), tx13(weg13)]));
const morgen13 = K.waescheAblauf([liste13[1]], { wm_b: { lage: { start_geplant: "2026-12-18T05:00:00Z", trocknen: { status: "gewuenscht", trockner_key: "tr" } } } })[0];
check("KP13 geplant fuer morgen: Start morgen, ohne Dauer kein Waschende, ohne Programm keins (die Kachel sagt \"Trocknerprogramm offen\")",
  gleich(tx13(morgen13), ["Waschen: Start morgen 06:00 [jetzt]", "Umladen: nach dem Waschen [offen]", "Trocknen: danach [offen]"]) && morgen13.trocknerName === "tr"
    && morgen13.programm === "",
  zeige(tx13(morgen13)));
const fremd13 = K.waescheAblauf(liste13, { wm_a: { lage: { trocknen: { status: "irgendwas" } } }, wm_b: { lage: { trocknen: null } }, tr: roh13.tr });
check("KP13 ohne gueltigen Wunsch kein Eintrag; leere Eingaben geben eine leere Liste",
  fremd13.length === 0 && gleich(K.waescheAblauf(null, null), []) && gleich(K.waescheAblauf(liste13, { tr: roh13.tr }), []) && gleich(K.KETTE_STUFEN, ["gewuenscht", "nass", "umladen", "verfallen"]),
  zeige(fremd13));
const mu13 = K.mitUmladen(liste13, roh13);
check("KP13 mitUmladen: der Trockner, der startet und eine Umladefrist hat, heisst umladen; die anderen bleiben dieselben, die Liste unberuehrt",
  gleich(mu13.map((g) => g.zustand), ["laeuft", "geplant", "umladen", "aus"]) && mu13[0] === liste13[0] && liste13[2].zustand === "startet", zeige(mu13.map((g) => g.zustand)));
check("KP13 mitUmladen: ohne Frist bleibt startet; ohne Liste eine leere",
  K.mitUmladen(liste13, { tr: { lage: {} } })[2].zustand === "startet" && gleich(K.mitUmladen(null, null), []) && K.mitUmladen(liste13, null)[2].zustand === "startet");
// Seit 0.21.1 (Betreiber 17.12.2026: das Programm fuer den Trockner auch sehen, wenn die Waschmaschine fertig ist): je Trockner, der
// trocknet, ein Eintrag vor denen der Waschmaschinen, mit seinem Programm und der Restzeit; einer mit Umladefrist trocknet nicht, und
// heisst eine Ladung fuer ihn noch "umladen", steht er nur bei ihr. waescheDa: Waschmaschine und Trockner.
const tr13 = (zustand, lage, liste = [liste13[0], { ...liste13[2], zustand, restzeit_min: lage.restzeit_min }], wm = roh13.wm_a) =>
  K.waescheAblauf(liste, { wm_a: wm, tr: { lage } });
const laeuft13 = tr13("laeuft", { programm_name: "Schranktrocken", restzeit_min: 46.6, ende_erwartet: "2026-12-17T09:47:00Z" });
check("KP13 Trockner trocknet: sein Eintrag zuerst, mit Programm und Restzeit; Waschen und Umladen erledigt",
  gleich(laeuft13.map((a) => [a.status, a.wm, a.trockner, a.trocknerName, a.programm, a.schritt]), [["trocknet", "", "tr", "Trockner", "Schranktrocken", "trocknen"],
    ["gewuenscht", "wm_a", "tr", "Trockner", "Zeit 60", "waschen"]])
    && gleich(tx13(laeuft13[0]), ["Waschen: fertig [erledigt]", "Umladen: erledigt [erledigt]", "Trocknen: noch 47 min [jetzt]"])
    && laeuft13[0].trocknen.ende === Date.parse("2026-12-17T09:47:00Z"), zeige(laeuft13.map(tx13)));
const ohneRest13 = tr13("laeuft", {})[0], startet13 = tr13("startet", { programm_name: "Zeit 60" })[0];
const umladenFuer13 = tr13("laeuft", { programm_name: "Zeit 60" }, undefined, { lage: { trocknen: { status: "umladen", trockner_key: "tr", programm_name: "Zeit 60" } } });
check("KP13 Trockner: ohne Restzeit laeuft, ohne Frist startend startet; mit Frist (umladen) und fuer die Ladung, die noch umladen heisst, kein eigener Eintrag",
  gleich(tx13(ohneRest13)[2], "Trocknen: läuft [jetzt]") && ohneRest13.programm === "" && gleich(tx13(startet13)[2], "Trocknen: startet [jetzt]")
    && tr13("startet", { umladen_bis: "2026-12-17T10:00:00Z" }).every((a) => a.status !== "trocknet")
    && K.waescheAblauf(K.mitUmladen(liste13, roh13), roh13).every((a) => a.status !== "trocknet")
    && gleich(umladenFuer13.map((a) => a.status), ["umladen"])
    && tr13("aus", {}).every((a) => a.status !== "trocknet") && tr13("fertig", {}).every((a) => a.status !== "trocknet"),
  zeige([tx13(ohneRest13), tx13(startet13), umladenFuer13.map((a) => a.status)]));
check("KP13 waescheDa: nur mit Waschmaschine und Trockner",
  K.waescheDa(liste13) === true && K.waescheDa(liste13.filter((g) => g.profil !== "dryer")) === false
    && K.waescheDa(liste13.filter((g) => g.profil !== "washer")) === false && K.waescheDa(null) === false && K.waescheDa([null, "x"]) === false);

// KP14 Ueberschussgeraete: die Liste am Status von FOXdev, die Lage an der Auswahl, die Zeile in Ortszeit (seit 0.21.0)
const K14 = [{ art: "geraete", entity_id: "sensor.fd_status", attribut: "devices", schluessel: "device_key" }];
const SEL = (state, a = {}) => ({ state, attributes: { options: ["aus", "an", "ueberschuss"], ...a } });
const H14 = (sel, liste) => ({ states: { "sensor.fd_status": { state: "Aktiv", attributes: { ueberschuss: liste } }, ...sel } });
const L14 = [{ device_key: "wp", name: "Waermepumpe", auswahl: "select.fd_wp_betrieb", dose: "switch.wp" },
  { device_key: "hz", name: "Heizstab", auswahl: "select.fd_hz_betrieb", dose: "switch.hz" },
  { device_key: "weg", name: "Ohne Auswahl", auswahl: "select.fd_weg", dose: "switch.weg" }, "kaputt", { name: "ohne", auswahl: "light.x" }];
const g14 = K.ueberschussGeraete(H14({
  "select.fd_wp_betrieb": SEL("ueberschuss", { ist_an: true, grund: "mindestlauf", text: "Mindestlauf bis", bis: "2026-12-17T10:05:00+00:00",
    an_seit: "2026-12-17T09:35:00+00:00", bedarf_w: 1500 }),
  "select.fd_hz_betrieb": SEL("unavailable"),
}, L14), K14);
check("KP14 ueberschussGeraete: je Eintrag mit bekannter Auswahl eines; Wahl, ob an, Grund, Ende und Start als Zeit, Bedarf; nicht verfuegbar ohne Wahl",
  gleich(g14.map((g) => [g.kennung, g.name, g.auswahl, g.wahl, g.istAn, g.grund, g.bis, g.anSeit, g.bedarf]),
    [["wp", "Waermepumpe", "select.fd_wp_betrieb", "ueberschuss", true, "mindestlauf", Date.parse("2026-12-17T10:05:00Z"), Date.parse("2026-12-17T09:35:00Z"), 1500],
      ["hz", "Heizstab", "select.fd_hz_betrieb", null, null, "", null, null, null]]), zeige(g14));
check("KP14 ueberschussGeraete: ohne Katalog, ohne Status, ohne Liste oder ohne hass eine leere Liste",
  gleich(K.ueberschussGeraete(H14({}, L14), null), []) && gleich(K.ueberschussGeraete({ states: {} }, K14), [])
    && gleich(K.ueberschussGeraete(H14({}, "x"), K14), []) && gleich(K.ueberschussGeraete(null, K14), []));
const Z14 = "Europe/Berlin";
const zeile = (state, a) => K.ueberschussZeile(K.ueberschussGeraete(H14({ "select.fd_wp_betrieb": SEL(state, a) }, L14.slice(0, 1)), K14)[0], Z14);
const zeilen14 = [
  zeile("ueberschuss", { ist_an: true, grund: "mindestlauf", text: "Mindestlauf bis", bis: "2026-12-17T10:05:00Z", an_seit: "2026-12-17T09:35:00Z" }),
  zeile("ueberschuss", { ist_an: false, grund: "pause", text: "Pause bis", bis: "2026-12-17T10:20:00Z" }),
  zeile("ueberschuss", { ist_an: false, grund: "zu_wenig", text: "wartet auf Überschuss", bedarf_w: 1500 }),
  zeile("ueberschuss", { ist_an: false, grund: "zu_wenig", text: "wartet auf Überschuss", bedarf_w: 800 }),
  zeile("an", { ist_an: true, grund: "wahl_an", text: "An gewählt", an_seit: "2026-12-17T08:00:00Z" }),
  zeile("aus", { ist_an: false, grund: "wahl_aus", text: "Aus gewählt" }),
  zeile("ueberschuss", { ist_an: false, grund: "handbetrieb", text: "FOXdev im Handbetrieb" }),
  zeile("ueberschuss", { ist_an: null, grund: "nicht_erreichbar", text: "Schalter nicht erreichbar" }),
  zeile("unavailable", {}),
  zeile("an", { ist_an: true, grund: "wartet_auf_schalter", text: "wartet auf den Schalter" }),
  zeile("unknown", { ist_an: null, grund: "nicht_erreichbar", text: "Schalter nicht erreichbar" }),
];
check("KP14 ueberschussZeile: laeuft seit (Ortszeit), Mindestlauf und Pause mit Ende, das Warten mit dem Bedarf, die Wahl ohne Grund, sonst der Text; "
  + "ein neues Geraet ohne Wahl, dessen Schalter nicht erreichbar ist, sagt das",
  gleich(zeilen14, ["läuft seit 10:35 · Mindestlauf bis 11:05", "aus · Pause bis 11:20", "aus · wartet auf 1,5 kW Überschuss", "aus · wartet auf 800 W Überschuss",
    "läuft seit 09:00", "aus", "aus · FOXdev im Handbetrieb", "Schalter nicht erreichbar", "nicht verfügbar", "läuft · wartet auf den Schalter",
    "Schalter nicht erreichbar"])
    && gleich(K.UEBERSCHUSS_WAHLEN.map(([w]) => w), ["aus", "an", "ueberschuss"]), zeige(zeilen14));

// KP15 Seit 0.22.1: das Vorzeichen des Netzzaehlers (im Katalog umgedreht, der Schalter der Einrichtung)
const gU = { einheit: "W", umgedreht: true }, gP = { einheit: "W", einheit_ohne_angabe: "W", umgedreht: true };
const v15 = [K.zahl("500", { unit_of_measurement: "W" }, gU), K.zahl("-1.2", { unit_of_measurement: "kW" }, gU),
  K.zahl("0", { unit_of_measurement: "W" }, gU), K.zahl("unavailable", {}, gU), K.zahl("300", {}, gP),
  K.zahl("500", { unit_of_measurement: "W" }, { einheit: "W" }), K.zahl("500", { unit_of_measurement: "W" }, { einheit: "W", umgedreht: false }),
  K.zahl("5", { unit_of_measurement: "VA" }, gU)];
check("KP15 zahl mit umgedreht: das Vorzeichen andersherum nach der Umrechnung (kW zu W), eine Null bleibt 0 (nicht -0), ohne Wert und mit "
  + "unbekannter Einheit nichts; ohne den Schalter wie immer",
  gleich(v15, [-500, 1200, 0, null, -300, 500, 500, null]) && !Object.is(v15[2], -0), zeige(v15));
const kat15 = [{ name: "netz_w", entity_id: "sensor.probe_netz", art: "zahl", einheit: "W", umgedreht: true },
  { name: "haus_w", entity_id: "sensor.probe_haus", art: "zahl", einheit: "W" }];
const w15 = K.messwerte({ states: { "sensor.probe_netz": { state: "-750", attributes: { unit_of_measurement: "W" } },
  "sensor.probe_haus": { state: "400", attributes: { unit_of_measurement: "W" } } } }, kat15);
check("KP15 messwerte: die Karte liest den umgedrehten Netzzaehler wie FOXhome (Einspeisung wird Bezug), andere Groessen nicht",
  w15.netz_w === 750 && w15.haus_w === 400, zeige(w15));

for (const f of fehler) console.log(f);
console.log(`${zahl - fehler.length} von ${zahl} bestanden`);
process.exitCode = fehler.length ? 1 : 0;
