'use strict';
// Deutsch: Es gibt bewusst KEINE Methodenwahl. Euler + CG sind im Backend fest verdrahtet.
const seite = Number(document.body.dataset.seite || 1);
const q = x => document.getElementById(x);
const liveHeights = [0.5, 1.0, 1.5];
const liveColors = {'0.5': '#247bb9', '1.0': '#e28a34', '1.5': '#087d79'};
let timer = null, busy = false, running = false, studyTimer = null, latestStudy = [];
let lastStatus = null;
const technikHinweise = {
  heat: 'Heatmap: Farben kennzeichnen die Feldwerte (wie im Kursbeispiel imshow; hier geometrisch passend als pcolormesh).',
  heat_glyph: 'Heatmap + Glyphen: Pfeile geben Richtung und Stärke der aus u und v berechneten Geschwindigkeit an.',
  heat_kontur: 'Heatmap + Konturen: Linien verbinden Orte mit gleichem Druck beziehungsweise gleicher Wirbelstärke.',
  kontur: 'Konturflächen: die Farbbereiche und Niveaulinien beruhen auf dem berechneten Druckfeld.',
  strom: 'Stromlinien: momentane Strömungsrichtung aus dem berechneten Geschwindigkeitsfeld.',
  strom_farbe: 'Farbige Stromlinien: die Linienfarbe zeigt den Geschwindigkeitsbetrag.',
  strom_start: 'Stromlinien mit Startpunkten: orange Punkte zeigen die gewählten Ausgangspositionen.',
  strom_glyph: 'Stromlinien + Glyphen: Linien und Pfeile veranschaulichen dieselben berechneten Geschwindigkeitsdaten.',
  glyph: 'Farbige Glyphen: Pfeile zeigen Geschwindigkeit und Richtung ohne Stromlinien.',
  wand: 'Wandschubspannung: die farbigen Linien entlang der Kanalwände bleiben erhalten.',
  profil: 'Druckprofil: eine Liniengrafik über der Kanallängsrichtung, kein zweidimensionales Feld.'
};
const fmt = (n, d = 6) => n === null || n === undefined ? '–' : typeof n === 'boolean' ? (n ? 'Ja' : 'Nein') : Number(n).toLocaleString('de-DE', {maximumFractionDigits: d});
const hKey = h => Number(h).toFixed(1);
async function api(url, body = null) {
  const opt = body === null ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)};
  const response = await fetch(url, opt);
  const data = await response.json();
  if (!response.ok) throw new Error(data.fehler || 'Unbekannter Fehler');
  return data;
}

const statFields = [
  ['Mittlere Geschwindigkeit', 'mittlere_geschwindigkeit'],
  ['Mittlerer Druck', 'mittlerer_druck'],
  ['Druckresiduum', 'druckresiduum']
];


function svgSeriesChart(id, series, xLabel, tickValues = null) {
  const node = q(id);
  if (!node) return;
  const validSeries = series.map(s => ({...s, points: (s.points || []).filter(p => Number.isFinite(p[0]) && Number.isFinite(p[1]))})).filter(s => s.points.length);
  const all = validSeries.flatMap(s => s.points);
  if (!all.length) {
    node.innerHTML = '<text x="450" y="130" text-anchor="middle" fill="#728da0" font-size="16">Noch keine Messwerte</text>';
    return;
  }
  let minx = Math.min(...all.map(a => a[0])), maxx = Math.max(...all.map(a => a[0]));
  let miny = Math.min(...all.map(a => a[1])), maxy = Math.max(...all.map(a => a[1]));
  if (maxx - minx < 1e-12) {minx = 0; maxx = Math.max(0.5, maxx);}
  if (maxy - miny < 1e-10) {
    const e = Math.max(Math.abs(miny) * .07, .001);
    miny -= e; maxy += e;
  } else {
    const margin = (maxy - miny) * .09;
    miny -= margin; maxy += margin;
  }
  const X = x => 72 + (x - minx) / (maxx - minx) * 745;
  const Y = y => 214 - (y - miny) / (maxy - miny) * 158;
  let svg = '<rect x="72" y="48" width="745" height="166" fill="#f4f9fd" rx="4"/>';
  for (let i = 0; i <= 4; i++) {
    const y = 48 + i * 41.5;
    const val = maxy - (maxy - miny) * i / 4;
    svg += `<line x1="72" y1="${y}" x2="817" y2="${y}" stroke="#dce9f2"/><text x="62" y="${y + 5}" text-anchor="end" fill="#607b91" font-size="12">${fmt(val, 3)}</text>`;
  }
  const xTicks = tickValues && tickValues.length ? tickValues : [...new Set(all.map(a => a[0]))];
  for (const xv of xTicks) {
    const x = X(xv);
    svg += `<line x1="${x}" y1="48" x2="${x}" y2="214" stroke="#dce9f2"/><text x="${x}" y="234" text-anchor="middle" fill="#607b91" font-size="12">t = ${fmt(xv, 0)}</text>`;
  }
  validSeries.forEach((s, idx) => {
    const color = s.color || ['#247bb9', '#e28a34', '#087d79'][idx % 3];
    const poly = s.points.map(a => `${X(a[0]).toFixed(1)},${Y(a[1]).toFixed(1)}`).join(' ');
    svg += `<line x1="${130 + idx * 210}" y1="22" x2="${160 + idx * 210}" y2="22" stroke="${color}" stroke-width="4"/><text x="${170 + idx * 210}" y="27" font-size="13" fill="#284b67">${s.label}</text>`;
    if (s.points.length > 1) svg += `<polyline fill="none" stroke="${color}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" points="${poly}"/>`;
    for (const a of s.points) {
      svg += `<circle cx="${X(a[0])}" cy="${Y(a[1])}" r="4.7" fill="${color}"><title>${s.label}; t = ${fmt(a[0], 3)}; ${fmt(a[1], 7)}</title></circle>`;
    }
  });
  svg += `<text x="445" y="260" text-anchor="middle" font-size="14" fill="#284b67">${xLabel}</text>`;
  node.innerHTML = svg;
}

function liveCurves(status) {
  const key = q('metric').value;
  const series = liveHeights.map(h => ({
    label: `h = ${fmt(h, 1)}`,
    color: liveColors[hKey(h)],
    points: (status.historien[hKey(h)] || []).map(v => [v.t, v[key]])
  }));
  svgSeriesChart('zeit-kurve', series, 'Simulationszeit t');
}

function statHtmlForHeight(h, d) {
  const cards = statFields.map(([label, key]) => {
    const bad = (key === 'alle_druckschritte_konvergiert' && !d[key]) || (key === 'druckresiduum' && d[key] > .001);
    return `<div class="stat ${bad ? 'warn' : ''}"><span>${label}</span><strong>${fmt(d[key], 7)}</strong></div>`;
  }).join('');
  return `<section class="stat-group"><div class="stat-group-head">h = ${fmt(h, 1)}</div><div class="stat-grid">${cards}</div></section>`;
}

function display(status) {
  lastStatus = status;
  q('clock').textContent = 't = ' + fmt(status.t, 3);
  q('stats').innerHTML = liveHeights.map(h => statHtmlForHeight(h, status.werte[hKey(h)])).join('');
  liveCurves(status);
  const counts = liveHeights.map(h => (status.historien[hKey(h)] || []).length);
  q('curve-note').textContent = `${counts.join(' / ')} gespeicherte Zwischenstände für h = 0,5 / 1,0 / 1,5 · gemeinsame Zeit t=${fmt(status.t, 3)} · Drucktoleranz ε = 0,001`;
  const mode = q('visual-mode').value;
  q('technik-hinweis').textContent = technikHinweise[mode] || '';
  q('diagramm').src = `/api/diagramm/${seite}?modus=${encodeURIComponent(mode)}&stand=${status.zeit_schritte}`;
}

async function update() {
  if (busy || !running) return;
  busy = true;
  try {
    const r = await api('/api/step', {schritte: 6});
    display(r);
  } catch (err) {
    stop();
    alert(err.message);
  } finally {
    busy = false;
  }
}
function stop() {running = false; if (timer) clearInterval(timer); timer = null; q('start').disabled = false; q('pause').disabled = true;}
q('start').onclick = () => {if (running) return; running = true; q('start').disabled = true; q('pause').disabled = false; update(); timer = setInterval(update, 520);};
q('pause').onclick = stop;
q('reset').onclick = async () => {stop(); try {display(await api('/api/reset', {}));} catch (err) {alert(err.message);}};
q('metric').onchange = () => api('/api/status').then(display).catch(err => alert(err.message));
q('visual-mode').onchange = () => {if (lastStatus) display(lastStatus);};
q('height-metric').onchange = matrixChart;

const heights = [0.5, 1, 1.5], times = [5, 10, 20];

const mainColumns = [
  ['mittlere_geschwindigkeit', 'Mittlere Geschwindigkeit'],
  ['maximale_geschwindigkeit', 'Maximale Geschwindigkeit'],
  ['mittlerer_druck', 'Mittlerer Druck (Auslassreferenz p = 0)'],
  ['rueckstroemungsflaeche', 'Rückströmungsfläche (uₓ < 0)'],
  ['maximale_wirbelstaerke', 'Maximale Wirbelstärke'],
  ['volumenstrom_einlass', 'Volumenstrom am Einlass'],
  ['volumenstrom_auslass', 'Volumenstrom am Auslass']
];


const controlColumns = [
  ['druckiterationen_gesamt', 'Druckiterationen gesamt (kumuliert)'],
  ['druckresiduum', 'Druckresiduum (letzter Schritt)'],
  ['relative_massenbilanzabweichung', 'Relative Massenbilanzabweichung']
];

function resultFor(h, t) {return latestStudy.find(r => r.h === h && Math.abs(r.t - t) < 1e-6);}
function matrixChart() {
 const key = q('height-metric').value;
 const series = heights.map(h => ({
   label: `h = ${fmt(h, 1)}`,
   color: liveColors[hKey(h)],
   points: times.map(t => resultFor(h, t)).filter(r => r && Number.isFinite(Number(r[key]))).map(r => [r.t, Number(r[key])])
 }));
 svgSeriesChart('hoehen-kurve', series, 'Simulationszeit t', times);
}
function renderStudy(job) {
 const completed = job.ergebnisse || []; latestStudy = completed;
 const done = job.status === 'fertig';
 q('study-progress').value = Math.round((job.fortschritt || 0) * 100);
 const pct = fmt((job.fortschritt || 0) * 100, 1);
 q('study-message').textContent = `${job.nachricht || job.status || 'Noch nicht gestartet'} · ${completed.length}/9 Messpunkte · ${fmt(job.laufzeit_s || 0, 1)} Sekunden · ${pct} %`;
 const slotState = (h, t) => {
   if (job.status !== 'laeuft' || job.aktuell_h !== h) return 'Wartet';
   if (Number(job.aktuell_t) >= t) return 'Wird gespeichert';
   const previous = times.findIndex(v => v === t);
   if (previous === 0 || Number(job.aktuell_t) >= times[previous - 1]) return '↻ t = ' + fmt(job.aktuell_t, 2);
   return 'Wartet';
 };
 const c = (r, key, h, t) => {
   if (!r) return `<td class="pending-cell">${slotState(h, t)}</td>`;
   const bad = (key === 'druckresiduum' && r[key] > .001) || (key === 'alle_druckschritte_konvergiert' && !r[key]) || (key === 'nicht_konvergierte_druckschritte' && r[key] > 0);
   return `<td class="${bad ? 'bad' : ''}">${fmt(r[key], 7)}</td>`;
 };
 let table = '<tr class="matrix-group"><td colspan="10">STATUS UND ZEITPUNKTE</td></tr>';
 table += '<tr><td>Rechenstatus / Zeitpunkt</td>';
 for (const h of heights) for (const t of times) {
   const r = resultFor(h, t);
   table += r ? `<td class="${r.alle_druckschritte_konvergiert ? 'ready-cell' : 'bad'}">${r.alle_druckschritte_konvergiert ? '✓ Fertig' : '⚠ Prüfen'} · ${fmt(t, 0)}</td>` : `<td class="pending-cell">${slotState(h, t)}</td>`;
 }
 table += '</tr>';
 for (const [title, cols] of [['STRÖMUNG UND GEOMETRIE', mainColumns], ['NUMERISCHE KONTROLLE', controlColumns]]) {
   table += `<tr class="matrix-group"><td colspan="10">${title}</td></tr>`;
   for (const [k, label] of cols) {
     table += `<tr><td>${label}</td>`;
     for (const h of heights) for (const t of times) table += c(resultFor(h, t), k, h, t);
     table += '</tr>';
   }
 }
 q('study-body').innerHTML = table;
 q('study-download').disabled = !done; q('study-run').disabled = job.status === 'laeuft'; q('study-stop').disabled = job.status !== 'laeuft';
 matrixChart();
 if (job.status !== 'laeuft' && studyTimer) {clearInterval(studyTimer); studyTimer = null;}
}
async function pollStudy() {try {renderStudy(await api('/api/hoehen/status'));} catch (e) {q('study-message').textContent = e.message;}}
q('study-run').onclick = async () => {try {await api('/api/hoehen/start', {}); await pollStudy(); if (studyTimer) clearInterval(studyTimer); studyTimer = setInterval(pollStudy, 650);} catch (e) {alert(e.message);}};
q('study-stop').onclick = () => api('/api/hoehen/stop', {}).then(pollStudy).catch(e => alert(e.message));
q('study-download').onclick = () => {window.location.href = '/api/hoehen/csv';};
api('/api/status').then(display).catch(e => alert(e.message));
pollStudy();
