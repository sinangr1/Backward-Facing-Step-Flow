
'use strict';
// Deutsch: Es gibt bewusst KEINE Methodenwahl. Euler + CG sind im Backend fest verdrahtet.
const seite = Number(document.body.dataset.seite || 1);
const q = x => document.getElementById(x);
const liveHeights = [0.5, 1.0, 1.5];
const liveColors = {'0.5': '#247bb9', '1.0': '#e28a34', '1.5': '#087d79'};
let timer = null, busy = false, running = false, studyTimer = null, latestStudy = [];
let lastStatus = null, latestStudyPoint = null;
const technikHinweise = {
  heat: 'Heatmap: Farben kennzeichnen die Feldwerte (wie im Kursbeispiel imshow; hier geometrisch passend als pcolormesh).',
  heat_glyph: 'Heatmap + Glyphen: Pfeile geben Richtung und Stärke der aus u und v berechneten Geschwindigkeit an.',
  heat_kontur: 'Heatmap + Konturen: Linien verbinden Orte mit gleichem Druck beziehungsweise gleicher Wirbelstärke.',
  kontur: 'Konturflächen: die Farbbereiche und Niveaulinien beruhen auf dem berechneten Druckfeld.',
  strom: 'Stromlinien: Strömungsrichtung. Soweit bestimmbar, zeigt der orange Pfeil die Rückströmungslänge Lᵣ und der rote Punkt das geschätzte Wirbelzentrum.',
  strom_farbe: 'Farbige Stromlinien: Linienfarbe zeigt die Geschwindigkeit; die orange Markierung Lᵣ und der rote Punkt kennzeichnen Rückströmungslänge und Wirbelzentrum.',
  strom_start: 'Stromlinien mit Startpunkten: orange Punkte zeigen Ausgangspunkte, ein orangefarbener Doppelpfeil die Rückströmungslänge Lᵣ und ein roter Punkt das Wirbelzentrum.',
  strom_glyph: 'Stromlinien + Glyphen: Linien und Pfeile veranschaulichen dieselben berechneten Geschwindigkeitsdaten.',
  glyph: 'Farbige Glyphen: Pfeile zeigen Geschwindigkeit und Richtung ohne Stromlinien.',
  wand: 'Wandschubspannung: die farbigen Linien entlang der Kanalwände bleiben erhalten.',
  profil: 'Druckprofil: eine Liniengrafik über der Kanallängsrichtung, kein zweidimensionales Feld.'
};
const fmt = (n, d = 6) => n === null || n === undefined ? '–' : typeof n === 'boolean' ? (n ? 'Ja' : 'Nein') : Number(n).toLocaleString('de-DE', {maximumFractionDigits: d});
const fmtDivergenz = n => n === null || n === undefined ? '–' :
  Number(n) !== 0 && Math.abs(Number(n)) < 1e-7
    ? Number(n).toExponential(2).replace('.', ',')
    : fmt(n, 8);
const fmtMetric = (n, key) => (key === 'maximale_divergenz_vor_cg' || key === 'maximale_divergenz')
  ? fmtDivergenz(n) : fmt(n, 7);
// Die Auswertung liefert weiterhin zwei getrennte Zahlen (CSV und Zeitkurven).
// In Statistik-Karten und Parameterstudie werden sie kompakt als (x, y) angezeigt.
const fmtWirbelzentrum = d => {
  if (!d || d.wirbelzentrum_x === null || d.wirbelzentrum_x === undefined ||
      d.wirbelzentrum_y === null || d.wirbelzentrum_y === undefined ||
      !Number.isFinite(Number(d.wirbelzentrum_x)) ||
      !Number.isFinite(Number(d.wirbelzentrum_y))) return '–';
  return `(${fmt(d.wirbelzentrum_x, 2)}; ${fmt(d.wirbelzentrum_y, 2)})`;
};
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
  ['Mittlerer Betrag |F| (vorläufige x-Geschwindigkeit)', 'mittlerer_betrag_F'],
  ['Mittlerer Betrag |G| (vorläufige y-Geschwindigkeit)', 'mittlerer_betrag_G'],
  ['Rückströmungsfläche (uₓ < 0)', 'rueckstroemungsflaeche'],
  ['Rückströmungslänge Lᵣ', 'rueckstroemungslaenge'],
  ['Wirbelzentrum (x, y) – Schätzwert', 'wirbelzentrum'],
  ['Max. |div(F,G)| vor CG', 'maximale_divergenz_vor_cg'],
  ['Max. |div(u,v)| nach Korrektur', 'maximale_divergenz'],
  ['CG-Iterationen (letzter Zeitschritt)',
   'druckiterationen_letzter_schritt'],
  ['CG-Iterationen gesamt',
   'druckiterationen_gesamt'],
  ['Druckresiduum (∞-Norm, letzter Schritt)',
   'druckresiduum'],
  ['Alle Druckschritte konvergiert?',
   'alle_druckschritte_konvergiert']
];


function svgSeriesChart(id, series, xLabel, tickValues = null, metricOverride = null) {
  const node = q(id);
  if (!node) return;

  const esc = value => String(value).replace(/[&<>"']/g, ch => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[ch]);

  const validSeries = series.map(s => ({
    ...s,
    points: (s.points || []).filter(p => Number.isFinite(p[0]) && Number.isFinite(p[1]))
  })).filter(s => s.points.length);

  const all = validSeries.flatMap(s => s.points);
  if (!all.length) {
    node.innerHTML = '<text x="450" y="130" text-anchor="middle" fill="#728da0" font-size="16">Noch keine Messwerte</text>';
    return;
  }

  const selection = q(id === 'hoehen-kurve' ? 'height-metric' : 'metric');
  const metric = metricOverride !== null ? metricOverride : (selection ? selection.value : '');
  const residual = metric === 'druckresiduum';
  const iterations = [
    'druckiterationen_letzter_schritt',
    'druckiterationen_gesamt',
    'zeit_schritte',
    'nicht_konvergierte_druckschritte'
  ].includes(metric);

  const tolerance = 1e-3;

  const safeFloor = (value, step) => Math.floor(value / step + 1e-9) * step;
  const safeCeil = (value, step) => Math.ceil(value / step - 1e-9) * step;

  const niceStep = raw => {
    if (!(raw > 0) || !Number.isFinite(raw)) return 1;
    const power = 10 ** Math.floor(Math.log10(raw));
    const ratio = raw / power;
    return (ratio <= 1 ? 1 : ratio <= 2 ? 2 : ratio <= 2.5 ? 2.5 : ratio <= 5 ? 5 : 10) * power;
  };

  const decimalsForStep = (step, max = 10) => {
    for (let digits = 0; digits <= max; digits++) {
      const scaled = step * 10 ** digits;
      if (Math.abs(scaled - Math.round(scaled)) < 1e-7) return digits;
    }
    return max;
  };

  const fmtFixed = (value, digits) => {
    return Number(value).toLocaleString('de-DE', {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits
    });
  };

  const bounds = {left: 104, right: 817, top: 48, bottom: 214};
  const values = all.map(p => p[1]);

  let minx = Math.min(...all.map(p => p[0]));
  let maxx = Math.max(...all.map(p => p[0]));
  if (maxx <= minx) {
    minx = Math.min(0, minx);
    maxx = Math.max(minx + 1, maxx);
  }

  let miny, maxy, yStep;
  const rawMin = Math.min(...values);
  const rawMax = Math.max(...values);

  if (iterations) {
    yStep = Math.max(1, niceStep(Math.max(1, rawMax) / 5));
    miny = 0;
    maxy = 5 * yStep;
    if (rawMax > maxy) maxy = Math.ceil(rawMax / yStep) * yStep;
  } else if (residual) {
    const low = Math.max(0, Math.min(rawMin, tolerance));
    const high = Math.max(rawMax, tolerance);
    const span = Math.max(high - low, high * 0.06, 1e-12);
    yStep = niceStep(span / 4);
    miny = Math.max(0, safeFloor(low - yStep * 0.2, yStep));
    maxy = safeCeil(high + yStep * 0.2, yStep);
  } else {
    const span = Math.max(rawMax - rawMin, Math.abs(rawMax) * 0.06, 1e-12);
    yStep = niceStep(span / 4);
    miny = safeFloor(rawMin - yStep * 0.2, yStep);
    maxy = safeCeil(rawMax + yStep * 0.2, yStep);
  }

  if (maxy <= miny) maxy = miny + 5 * yStep;

  const X = x => bounds.left + (x - minx) / (maxx - minx) * (bounds.right - bounds.left);
  const Y = y => bounds.bottom - (y - miny) / (maxy - miny) * (bounds.bottom - bounds.top);

  const residualTickDigits = Math.max(4, decimalsForStep(yStep, 8));
  const normalDigits = decimalsForStep(yStep, 10);

  const valueLabel = value => {
    if (residual) return fmtFixed(value, 7);
    // Bisherige Darstellung der vorläufigen Geschwindigkeiten beibehalten.
    if (metric === 'mittlerer_betrag_F' || metric === 'mittlerer_betrag_G') {
      return fmtFixed(value, 6);
    }
    // Sehr kleine Divergenzen nicht fälschlich als exakt null darstellen.
    if (metric === 'maximale_divergenz_vor_cg' || metric === 'maximale_divergenz') {
      return value !== 0 && Math.abs(value) < 1e-7
        ? Number(value).toExponential(2).replace('.', ',')
        : fmt(value, 8);
    }
    if (iterations) return fmt(Math.round(value), 0);
    return fmt(value, Math.min(10, Math.max(3, normalDigits + 2)));
  };

  const tickLabel = value => {
    if (residual) return fmtFixed(value, residualTickDigits);  // örn: 0,0007
    if (iterations) return fmt(Math.round(value), 0);
    return fmt(value, normalDigits);
  };

  let svg = `<rect x="${bounds.left}" y="${bounds.top}" width="${bounds.right - bounds.left}" height="${bounds.bottom - bounds.top}" fill="#f4f9fd" rx="4"/>`;

  const yTickCount = Math.round((maxy - miny) / yStep);
  for (let i = 0; i <= yTickCount; i++) {
    const value = miny + i * yStep;
    const y = Y(value);
    svg += `<line x1="${bounds.left}" y1="${y}" x2="${bounds.right}" y2="${y}" stroke="#dce9f2"/>`;
    svg += `<text x="${bounds.left - 12}" y="${y + 4}" text-anchor="end" fill="#607b91" font-size="12">${tickLabel(value)}</text>`;
  }

  let xTicks;
  if (tickValues && tickValues.length) {
    xTicks = [...new Set(tickValues)].filter(x => x >= minx && x <= maxx).sort((a, b) => a - b);
  } else {
    const step = niceStep((maxx - minx) / 5);
    const first = Math.ceil(minx / step - 1e-9) * step;
    xTicks = [];
    for (let i = 0; i <= 12; i++) {
      const x = first + i * step;
      if (x > maxx + step * 1e-8) break;
      xTicks.push(x);
    }
  }
  if (!xTicks.length) xTicks = [minx, maxx];

  const xGap = xTicks.length > 1 ? Math.min(...xTicks.slice(1).map((x, i) => x - xTicks[i])) : 1;
  const xDigits = decimalsForStep(xGap, 6);

  for (const xValue of xTicks) {
    const x = X(xValue);
    svg += `<line x1="${x}" y1="${bounds.top}" x2="${x}" y2="${bounds.bottom}" stroke="#dce9f2"/>`;
    svg += `<text x="${x}" y="234" text-anchor="middle" fill="#607b91" font-size="12">t = ${fmt(xValue, xDigits)}</text>`;
  }

  let toleranceTag = null;
  if (residual && tolerance >= miny && tolerance <= maxy) {
    const y = Y(tolerance);
    svg += `<line x1="${bounds.left}" y1="${y}" x2="${bounds.right}" y2="${y}" stroke="#b65353" stroke-width="1.7" stroke-dasharray="6 4"/>`;
    const tagY = y < bounds.top + 15 ? y + 16 : y - 6;
    svg += `<rect x="${bounds.right - 90}" y="${tagY - 12}" width="85" height="16" rx="2" fill="#f4f9fd" fill-opacity="0.94"/>`;
    svg += `<text x="${bounds.right - 7}" y="${tagY}" text-anchor="end" fill="#a04444" font-size="11" font-weight="600">ε = 0,001</text>`;
    toleranceTag = {left: bounds.right - 90, right: bounds.right - 5, top: tagY - 12, bottom: tagY + 4};
  }

  const markers = [];
  validSeries.forEach((s, idx) => {
    const color = s.color || ['#247bb9', '#e28a34', '#087d79'][idx % 3];
    const poly = s.points.map(p => `${X(p[0]).toFixed(2)},${Y(p[1]).toFixed(2)}`).join(' ');

    svg += `<line x1="${130 + idx * 210}" y1="22" x2="${160 + idx * 210}" y2="22" stroke="${color}" stroke-width="4"/>`;
    svg += `<text x="${170 + idx * 210}" y="27" font-size="13" fill="#284b67">${esc(s.label)}</text>`;

    if (s.points.length > 1) {
      svg += `<polyline fill="none" stroke="${color}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" points="${poly}"/>`;
    }

    for (const p of s.points) {
      // Beim Druckresiduum die CG-Iterationen des zugehörigen
      // (letzten) Zeitschritts zusätzlich am Messpunkt anzeigen.
      // Dies sind NICHT die kumulierten Iterationen seit t = 0.
      const cgCount = p[2] !== null && p[2] !== undefined && Number.isFinite(Number(p[2]))
        ? Number(p[2]) : null;
      const hasCgCount = residual && cgCount !== null;
      const label = hasCgCount
        ? `${valueLabel(p[1])} · ${fmt(cgCount, 0)} Iter.`
        : valueLabel(p[1]);
      const tooltip = hasCgCount
        ? `${s.label}; t = ${fmt(p[0], 6)}; Druckresiduum: ${valueLabel(p[1])}; CG-Iterationen (letzter Zeitschritt): ${fmt(cgCount, 0)}`
        : `${s.label}; t = ${fmt(p[0], 6)}; ${label}`;
      const x = X(p[0]);
      const y = Y(p[1]);
      markers.push({x, y, color, label, idx});
      svg += `<circle cx="${x}" cy="${y}" r="4.7" fill="${color}"><title>${esc(tooltip)}</title></circle>`;
    }
  });

  const annotations = id === 'hoehen-kurve' || markers.length <= 12
    ? markers
    : validSeries.map((_, idx) => markers.filter(p => p.idx === idx).slice(-1)[0]).filter(Boolean);

  const placed = toleranceTag ? [toleranceTag] : [];
  const candidates = [
    [10, -11, 'start'], [10, 19, 'start'], [-10, -11, 'end'], [-10, 19, 'end'],
    [0, -13, 'middle'], [0, 21, 'middle'], [12, -26, 'start'], [12, 34, 'start'],
    [-12, -26, 'end'], [-12, 34, 'end'], [12, -39, 'start'], [-12, 47, 'end']
  ];

  for (const point of annotations) {
    const textWidth = point.label.length * 6.7 + 4;
    let best = null;

    for (const [dx, dy, anchor] of candidates) {
      const tx = point.x + dx;
      const ty = point.y + dy;
      const left = anchor === 'start' ? tx : anchor === 'end' ? tx - textWidth : tx - textWidth / 2;
      const box = {left, right: left + textWidth, top: ty - 12, bottom: ty + 3};

      let score = Math.hypot(dx, dy) * 0.5;
      if (box.left < bounds.left + 4) score += 2000 + (bounds.left + 4 - box.left) * 30;
      if (box.right > bounds.right - 4) score += 2000 + (box.right - bounds.right + 4) * 30;
      if (box.top < bounds.top + 1) score += 2000 + (bounds.top + 1 - box.top) * 30;
      if (box.bottom > bounds.bottom - 1) score += 2000 + (box.bottom - bounds.bottom + 1) * 30;

      for (const prev of placed) {
        const overlapX = Math.max(0, Math.min(box.right, prev.right) - Math.max(box.left, prev.left));
        const overlapY = Math.max(0, Math.min(box.bottom, prev.bottom) - Math.max(box.top, prev.top));
        if (overlapX && overlapY) score += 350 + overlapX * overlapY;
      }

      for (const other of markers) {
        if (other === point) continue;
        if (other.x >= box.left - 5 && other.x <= box.right + 5 &&
            other.y >= box.top - 5 && other.y <= box.bottom + 5) {
          score += 150;
        }
      }

      if (!best || score < best.score) best = {tx, ty, anchor, box, score};
    }

    placed.push(best.box);

    if (Math.abs(best.ty - point.y) > 25) {
      const endX = Math.min(best.box.right, Math.max(best.box.left, point.x));
      const endY = best.ty > point.y ? best.box.top : best.box.bottom;
      svg += `<line x1="${point.x}" y1="${point.y}" x2="${endX}" y2="${endY}" stroke="${point.color}" stroke-opacity="0.5" stroke-width="1"/>`;
    }

    svg += `<rect x="${best.box.left - 2}" y="${best.box.top}" width="${textWidth + 4}" height="15" rx="2" fill="#f4f9fd" fill-opacity="0.94"/>`;
    svg += `<text x="${best.tx}" y="${best.ty}" text-anchor="${best.anchor}" font-size="11" font-weight="600" fill="${point.color}">${esc(point.label)}</text>`;
  }

  svg += `<text x="445" y="260" text-anchor="middle" font-size="14" fill="#284b67">${esc(xLabel)}</text>`;
  node.innerHTML = svg;
}

function liveCurves(status) {
  const key = q('metric').value;
  const series = liveHeights.map(h => ({
    label: `h = ${fmt(h, 1)}`,
    color: liveColors[hKey(h)],
    points: (key === 'druck_am_punkt'
      ? (status.punkt_historien?.[hKey(h)] || []).map(v => ({t: v.t, wert: v.p}))
      : (status.historien[hKey(h)] || []).map(v => ({
          t: v.t, wert: v[key],
          count: key === 'druckresiduum' ? v.druckiterationen_letzter_schritt : null
        })))
      .filter(v => v.wert !== null && v.wert !== undefined)
      .map(v => [v.t, v.wert, v.count ?? null])
  }));
  svgSeriesChart('zeit-kurve', series, 'Simulationszeit t');
}

function statHtmlForHeight(h, d) {
  const cards = statFields.map(([label, key]) => {
    const bad = (key === 'alle_druckschritte_konvergiert' && !d[key]) || (key === 'druckresiduum' && d[key] > .001);
    const value = key === 'wirbelzentrum' ? fmtWirbelzentrum(d) : fmtMetric(d[key], key);
    return `<div class="stat ${bad ? 'warn' : ''}"><span>${label}</span><strong>${value}</strong></div>`;
  }).join('');
  return `<section class="stat-group"><div class="stat-group-head">h = ${fmt(h, 1)}</div><div class="stat-grid">${cards}</div></section>`;
}

function punktVergleich(status) {
  const box = q('punkt-werte');
  if (!box) return;
  const data = status.punkt_werte || {};
  const pos = status.punkt_position;
  if (!pos) {
    box.innerHTML = '<div class="punkt-card">Die Punktmess-API ist noch nicht installiert. Bitte Python-Patch ausführen.</div>';
    return;
  }
  if (!q('probe-x').dataset.initialisiert) {
    q('probe-x').value = pos.x;
    q('probe-y').value = pos.y;
    q('probe-x').dataset.initialisiert = 'ja';
  }
  const punkte = [
    ['Druck p*', 'p_star'],
    ['u / U_ref', 'u'],
    ['v / U_ref', 'v'],
    ['|u| / U_ref', 'speed'],
    ['Wirbelstärke ω*', 'omega']
  ];
  box.innerHTML = liveHeights.map(h => {
    const d = data[hKey(h)];
    const title = `h = ${fmt(h,1)}`;
    if (!d) return `<div class="punkt-card"><b>${title}</b><strong>–</strong></div>`;
    const loc = `Gitterzentrum (${fmt(d.x,2)}; ${fmt(d.y,2)})`;
    if (d.status !== 'ok') {
      return `<div class="punkt-card"><b>${title}</b><strong>Hindernis</strong>` +
        `<small>${loc}</small><small>t = ${fmt(d.t,3)}</small></div>`;
    }
    const values = punkte.map(([label,key],idx) =>
      idx === 0 ? `<strong>${fmt(d[key],7)}</strong>` :
      `<div class="punkt-werte-row"><span>${label}</span><b>${fmt(d[key],7)}</b></div>`
    ).join('');
    return `<div class="punkt-card"><b>${title}</b>${values}` +
      `<small>${loc}</small><small>t = ${fmt(d.t,3)}</small></div>`;
  }).join('');
  q('punkt-hinweis').textContent =
    `Gewählter Punkt: x=${fmt(pos.x,2)}, y=${fmt(pos.y,2)} · Druck p*=p/(ρ U_ref²). ` +
    'u und v sind korrigierte Geschwindigkeiten; alle Punktwerte stammen aus dem nächsten Zellzentrum. ' +
    'Innerhalb der Stufe werden keine Messwerte erfunden. Nach neuer Punktwahl startet die Punktkurve neu.';
}

// PUNKTMENUE_6_MESSGROESSEN_2026
// Nur sechs vom Nutzer gewuenschte Messgroessen oben; die untere LIVE-DIAGNOSTIK bleibt unveraendert.
// Lokale Messwerte kommen aus der gewa(e)hlten Fluidzelle, globale aus dem ganzen Feld.
function punktMetrikenSynchronisieren() {
  const select = q('punkt-metric');
  if (!select) return;

  const erlaubt = ['u', 'v', 'speed', 'p', 'gesamt:rueckstroemungslaenge',
                   'gesamt:rueckstroemungsflaeche', 'stromlinien', 'omega', 'F', 'G'];

  erlaubt.push(
    'div_vor_cg',
    'div_nach_korrektur'
);

erlaubt.push(
    'gesamt:druckresiduum',
    'gesamt:druckiterationen_letzter_schritt',
    'gesamt:druckiterationen_gesamt'
);



  const vorher = erlaubt.includes(select.value) ? select.value : 'speed';

  select.innerHTML = `
    <option value="u">Korrigierte Geschwindigkeit u (x)</option>
    <option value="v">Korrigierte Geschwindigkeit v (y)</option>
    <option value="speed">Geschwindigkeit |u|</option>
    <option value="p">Druck</option>
    <option value="gesamt:rueckstroemungslaenge">Rückströmungslänge</option>
    <option value="gesamt:rueckstroemungsflaeche">Rückströmungsfläche</option>
    <option value="stromlinien">Stromlinien</option>
    <option value="omega">Wirbelstärke</option>
  `;

  const fgGruppe = Array.from(
    select.querySelectorAll('optgroup')
).find(g => g.label.includes('Impulsgleichungen')) || select;

if (!select.querySelector('option[value="F"]')) {
    fgGruppe.appendChild(
        new Option('Zwischengeschwindigkeit F (x)', 'F')
    );
}

if (!select.querySelector('option[value="G"]')) {
    fgGruppe.appendChild(
        new Option('Zwischengeschwindigkeit G (y)', 'G')
    );
}



const divGruppe = document.createElement('optgroup');
divGruppe.label = 'Divergenz · Messpunkt';

divGruppe.appendChild(
    new Option(
        'Divergenz vor CG (F, G)',
        'div_vor_cg'
    )
);

divGruppe.appendChild(
    new Option(
        'Divergenz nach Korrektur (u, v)',
        'div_nach_korrektur'
    )
);

select.appendChild(divGruppe);

const cgGruppe = document.createElement('optgroup');
cgGruppe.label = 'CG-Verfahren · Gesamtfeld';

cgGruppe.appendChild(
    new Option(
        'Druckresiduum',
        'gesamt:druckresiduum'
    )
);

cgGruppe.appendChild(
    new Option(
        'CG-Iterationen (letzter Zeitschritt)',
        'gesamt:druckiterationen_letzter_schritt'
    )
);

cgGruppe.appendChild(
    new Option(
        'CG-Iterationen gesamt (kumuliert)',
        'gesamt:druckiterationen_gesamt'
    )
);

select.appendChild(cgGruppe);
  select.value = vorher;

  // Die Beschriftung soll auch fuer raeumliche und Gesamtfeldgroessen stimmen.
  const label = select.closest('label');
  if (label) {
    for (const child of label.childNodes) {
      if (child.nodeType === 3 && child.textContent.trim()) {
        child.textContent = 'Messgröße (Punkt / Gesamtfeld) ';
        break;
      }
    }
  }

  const info = document.querySelector('.punkt-mehr');
  if (info) info.textContent =
    'Geschwindigkeit, Druck und Wirbelstärke stammen aus dem gewählten Zellzentrum. ' +
    'Rückströmungslänge, Rückströmungsfläche, Druckresiduum und CG-Iterationen gelten für das gesamte Strömungsfeld. ' +
    'Stromlinien zeigen die räumliche Strömung und sind keine Punkt-Zeitkurve.';
}

function punktCurves(status) {
  const select = q('punkt-metric');
  const svg = q('punkt-kurve');
  if (!select || !svg) return;

  const auswahl = select.value;
  const note = q('punkt-kurven-hinweis');
  const position = status.punkt_position || {};

  // Stromlinien koennen nicht als einzelne Zahl am Punkt gegen die Zeit
  // gezeichnet werden: hier wird deshalb die echte Feldvisualisierung gezeigt.
  // Das Bild stammt aus derselben vorhandenen API wie die Stromlinien-Seite 3.
  let bild = q('punkt-stromlinien-bild');
  if (auswahl === 'stromlinien') {
    if (!bild) {
      bild = document.createElement('img');
      bild.id = 'punkt-stromlinien-bild';
      bild.alt = 'Stromlinien des gesamten Strömungsfeldes für die drei Stufenhöhen';
      bild.style.display = 'block';
      bild.style.width = '100%';
      bild.style.height = 'auto';
      bild.style.borderRadius = '8px';
      svg.parentNode.appendChild(bild);
    }
    svg.style.display = 'none';
    bild.style.display = 'block';
    const stand = Number.isFinite(Number(status.zeit_schritte))
      ? Math.max(0, Math.trunc(Number(status.zeit_schritte))) : 0;
    const url = `/api/diagramm/3?modus=strom&stand=${stand}`;
    if (bild.getAttribute('src') !== url) bild.src = url;
    if (note) note.textContent =
      `Stromlinien im gesamten Kanal bei t = ${fmt(status.t, 3)} für h = 0,5 / 1,0 / 1,5. ` +
      `Gewählter Messpunkt: x=${fmt(position.x, 2)}, y=${fmt(position.y, 2)}. ` +
      'Die Stromlinien sind keine lokale skalare Messgröße und stellen keine Zeitkurve dar.';
    return;
  }

  // Bei allen anderen sechs Optionen dieselbe bestehende SVG-Zeitkurve benutzen.
  svg.style.display = 'block';
  if (bild) bild.style.display = 'none';

  const istGesamt = auswahl.startsWith('gesamt:');
  const key = istGesamt ? auswahl.slice('gesamt:'.length) : auswahl;
  const daten = istGesamt ? (status.historien || {}) : (status.punkt_historien || {});
  const series = liveHeights.map(h => ({
    label: `h = ${fmt(h, 1)}`,
    color: liveColors[hKey(h)],
    points: (daten[hKey(h)] || [])
      .filter(v => v[key] !== null && v[key] !== undefined && Number.isFinite(Number(v[key])))
      .map(v => [
    Number(v.t),
    Number(v[key]),
    key === 'druckresiduum'
        ? v.druckiterationen_letzter_schritt
        : null
])
  }));

  svgSeriesChart('punkt-kurve', series, 'Simulationszeit t', null, key);
  if (!note) return;
  const zaehler = series.map(s => s.points.length).join(' / ');
  if (istGesamt) {
    note.textContent =
      `Gesamtfeld: ${select.selectedOptions[0]?.textContent?.trim() || key}. ` +
      `${zaehler} Messwerte für h = 0,5 / 1,0 / 1,5. ` +
      'Diese Messgröße bezieht sich auf das gesamte Strömungsgebiet beziehungsweise das gesamte Druckgleichungssystem, ' +
      'nicht auf den gewählten Punkt. Die untere LIVE-DIAGNOSTIK bleibt unverändert.';
  } else {
    note.textContent =
      `Messposition x=${fmt(position.x, 2)}, y=${fmt(position.y, 2)} · ` +
      `${zaehler} lokale Messwerte für h = 0,5 / 1,0 / 1,5. ` +
      'Bei Hinderniszellen gibt es keinen Fluid-Messwert. ' +
      'Nach einer neuen Punktwahl beginnt die lokale Messreihe erneut.';
  }
}

async function punktSetzen() {
  const xRaw = q('probe-x').value.trim().replace(',', '.');
  const yRaw = q('probe-y').value.trim().replace(',', '.');
  if (!xRaw || !yRaw) {alert('Bitte x und y eingeben.'); return;}
  const x = Number(xRaw), y = Number(yRaw);
  if (!Number.isFinite(x) || !Number.isFinite(y) || x < 0 || x > 10 || y < 0 || y > 2) {
    alert('Ungültige Position: 0 ≤ x ≤ 10 und 0 ≤ y ≤ 2.'); return;
  }
  try {
    const status = await api('/api/druckpunkt', {x,y});
    q('probe-x').value = x;
    q('probe-y').value = y;
    display(status);
    matrixChart();
  } catch (e) {alert(e.message);}
}
q('probe-apply').onclick = punktSetzen;
for (const id of ['probe-x','probe-y']) {
  q(id).addEventListener('keydown', e => {if (e.key === 'Enter') punktSetzen();});
}

function display(status) {
  lastStatus = status;
  q('clock').textContent = 't = ' + fmt(status.t, 3);
  q('stats').innerHTML = liveHeights.map(h => statHtmlForHeight(h, status.werte[hKey(h)])).join('');
  liveCurves(status);
  punktVergleich(status);
  punktCurves(status);
  const counts = liveHeights.map(h => (status.historien[hKey(h)] || []).length);
  q('curve-note').textContent = q('metric').value === 'druck_am_punkt'
    ? `Druck am ausgewählten Punkt (p/(ρ U_ref²)) · x=${fmt(status.punkt_position?.x)}, y=${fmt(status.punkt_position?.y)} · die Kurve wird bei einer neuen Punktwahl zurückgesetzt.`
    : `${counts.join(' / ')} gespeicherte Zwischenstände für h = 0,5 / 1,0 / 1,5 · gemeinsame Zeit t=${fmt(status.t, 3)} · Drucktoleranz ε = 0,001`;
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
q('punkt-metric').onchange = () => {if (lastStatus) punktCurves(lastStatus);};
q('visual-mode').onchange = () => {if (lastStatus) display(lastStatus);};
q('height-metric').onchange = matrixChart;

const heights = [0.5, 1, 1.5], times = [5, 10, 20];

const mainColumns = [
  ['mittlere_geschwindigkeit', 'Mittlere Geschwindigkeit'],
  ['maximale_geschwindigkeit', 'Maximale Geschwindigkeit'],
  ['mittlerer_druck', 'Mittlerer Druck (Auslassreferenz p = 0)'],
  ['druck_am_punkt', 'Druck am Studienpunkt p/(ρ U_ref²)'],
  ['mittlerer_betrag_F', 'Mittlerer Betrag |F| (vorläufige x-Geschwindigkeit)'],
  ['mittlerer_betrag_G', 'Mittlerer Betrag |G| (vorläufige y-Geschwindigkeit)'],
  ['maximale_divergenz_vor_cg', 'Max. absolute Divergenz vor CG (F, G)'],
  ['maximale_divergenz', 'Max. absolute Divergenz nach Korrektur (u, v)'],
  ['rueckstroemungsflaeche', 'Rückströmungsfläche (uₓ < 0)'],
  ['maximale_wirbelstaerke', 'Maximale Wirbelstärke'],
  ['rueckstroemungslaenge', 'Rückströmungslänge Lᵣ (Stufenkante → Wiederanlagerung)'],
  ['wirbelzentrum', 'Wirbelzentrum (x, y) – Schätzwert'],
  ['volumenstrom_einlass', 'Volumenstrom am Einlass'],
  ['volumenstrom_auslass', 'Volumenstrom am Auslass']
];


const controlColumns = [
  ['zeit_schritte', 'Zeitschritte'],
  ['druckiterationen_letzter_schritt',
   'CG-Iterationen (letzter Zeitschritt)'],
  ['druckiterationen_gesamt',
   'CG-Iterationen gesamt (kumuliert)'],
  ['druckresiduum',
   'Druckresiduum (∞-Norm, letzter Schritt)'],
  ['alle_druckschritte_konvergiert',
   'Alle Druckschritte konvergiert?'],
  ['nicht_konvergierte_druckschritte',
   'Nicht konvergierte Druckschritte'],
  ['relative_massenbilanzabweichung',
   'Relative Massenbilanzabweichung']
];

function resultFor(h, t) {return latestStudy.find(r => r.h === h && Math.abs(r.t - t) < 1e-6);}
function matrixChart() {
 const key = q('height-metric').value;
 const note = q('punkt-study-hinweis');
 const selected = lastStatus?.punkt_position;
 const stored = latestStudyPoint;
 const probeSelected = key === 'druck_am_punkt';
 const mismatch = probeSelected && stored && selected &&
   (Math.abs(stored.x - selected.x) > 1e-9 || Math.abs(stored.y - selected.y) > 1e-9);
 if (note) note.textContent = !probeSelected ? '' : !stored
   ? 'Für den Druck am Punkt bitte zuerst die 9 Messpunkte berechnen.'
   : mismatch ? `Die Parameterstudie gehört noch zu x=${fmt(stored.x,2)}, y=${fmt(stored.y,2)}. Bitte mit dem neu gewählten Punkt erneut berechnen.`
   : `Druck der Parameterstudie am festen Punkt x=${fmt(stored.x,2)}, y=${fmt(stored.y,2)} (p/(ρ U_ref²)).`;
 const series = heights.map(h => ({
   label: `h = ${fmt(h, 1)}`,
   color: liveColors[hKey(h)],
   points: (mismatch ? [] : times.map(t => resultFor(h, t)))
     .filter(r => r && r[key] !== null && r[key] !== undefined && Number.isFinite(Number(r[key])))
     .map(r => [r.t, Number(r[key]), key === 'druckresiduum' ? r.druckiterationen_letzter_schritt : null])
 }));
 svgSeriesChart('hoehen-kurve', series, 'Simulationszeit t', times);
}
function renderStudy(job) {
 const completed = job.ergebnisse || []; latestStudy = completed; latestStudyPoint = job.punkt || null;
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
   const value = key === 'wirbelzentrum' ? fmtWirbelzentrum(r) : fmtMetric(r[key], key);
   return `<td class="${bad ? 'bad' : ''}">${value}</td>`;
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
// Nur auf Seite 3 (Stromlinien) ist Lᵣ zu Beginn die wichtigste Messgröße.
// Alle bisherigen auswählbaren Messgrößen bleiben erhalten.
if (seite === 3) {
  q('metric').value = 'rueckstroemungslaenge';
  q('height-metric').value = 'rueckstroemungslaenge';
}
if (seite === 2 || seite === 6) {
  q('metric').value = 'druck_am_punkt';
  q('height-metric').value = 'druck_am_punkt';
}
punktMetrikenSynchronisieren();
api('/api/status').then(display).catch(e => alert(e.message));
pollStudy();
