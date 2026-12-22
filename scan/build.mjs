// Turns work/raw.json into site/data.json, the only file the app reads.
import { readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
const Engine = createRequire(import.meta.url)('../site/engine.js');
const raw = JSON.parse(readFileSync('work/raw.json')), spy = raw.weekly.SPY, funds = new Set(raw.funds);
const short = v => typeof v === 'number' && !Number.isInteger(v) ? Number(v.toPrecision(5)) : v;
const rows = [], skipped = [];
for (const [t, bars] of Object.entries(raw.weekly)) {
  const c = raw.companies[t], fund = funds.has(t);
  const last = raw.daily[t]?.[0]?.[0] || bars[0][0];
  if (Date.parse(raw.daily.SPY[0][0]) - Date.parse(last) > 7 * 864e5) { skipped.push(t); continue; }  // no longer trades under this ticker
  if (!fund && !c) { skipped.push(t); continue; }  // a stock without figures must not be scored as a fund
  const day = raw.daily[t] || [], f = Engine.facts(t, fund ? null : c, bars, day[0]?.[1], spy);
  if (fund) Object.assign(f, { n: c?.Name || t, ma50: c?.['50DayMovingAverage'] || f.ma50, ma200: c?.['200DayMovingAverage'] || f.ma200 });
  const row = Engine.pack(f, bars);
  for (const k in row) if (k !== 'px' && k !== 'h') row[k] = short(row[k]);
  row.cp = day[1] ? short(day[0][1] / day[1][1] - 1) : null; row.day = day[0]?.[0] || bars[0][0];
  row.end = bars[0][0];
  rows.push(row);
}
rows.sort((a, b) => a.t < b.t ? -1 : 1);
if (rows.filter(f => !f.fund).length < 300) throw new Error('Too few companies to publish');
writeFileSync('site/data.json', JSON.stringify({ at: raw.at, figures: raw.figures_at, rows }));
console.log(`${rows.length} rows, skipped ${skipped.length}: ${skipped.join(' ')}`);
const med = Engine.medians(rows.filter(f => !f.fund)), count = {};
const top = rows.filter(f => !f.fund).map(f => [f, Engine.score(f, med)]).sort((a, b) => b[1].total - a[1].total);
for (const [, s] of top) count[s.rating] = (count[s.rating] || 0) + 1;
console.log(count); for (const [f, s] of [...top.slice(0, 15), ...top.slice(-5)]) console.log(f.t, Math.round(s.total), s.rating, JSON.stringify(Object.values(s.parts).map(v => v === null ? null : Math.round(v))), f.px, f.pe, f.rg, f.roe, f.dy);
const empty = {}; for (const f of rows.filter(f => !f.fund)) for (const k in f) if (f[k] === null) empty[k] = (empty[k] || 0) + 1;
console.log('missing figures', empty);
