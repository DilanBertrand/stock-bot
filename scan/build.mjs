// Turns work/raw.json into site/data.json, the only file the app reads.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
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
  if (c?.NextEarnings) { row.er = c.NextEarnings * 1000; row.ee = c.EarningsEstimated; }
  rows.push(row);
}
rows.sort((a, b) => a.t < b.t ? -1 : 1);
if (rows.filter(f => !f.fund).length < 300) throw new Error('Too few companies to publish');
const med = Engine.medians(rows.filter(f => !f.fund));
const mark = f => { const s = Engine.score(f, med); return [s.rating, s.total === null ? null : Math.round(s.total)]; };

// ---- the last ratings of an earlier day, so the app can say what changed
const HISTORY = 'work/ratings.json', days = existsSync(HISTORY) ? JSON.parse(readFileSync(HISTORY)) : {};
const ny = new Date(new Date(raw.at).toLocaleDateString('en-CA', { timeZone: 'America/New_York' }));
while ([0, 6].includes(ny.getUTCDay())) ny.setUTCDate(ny.getUTCDate() - 1);  // a weekend scan belongs to Friday
const today = ny.toISOString().slice(0, 10);
days[today] = Object.fromEntries(rows.map(f => [f.t, mark(f)]));
let since = Object.keys(days).filter(d => d < today).sort().at(-1), before = days[since];
if (!before) {  // nothing saved yet: rate the previous session's prices with the same company figures
  const back = (t, bars) => [[bars[0][0], raw.daily[t]?.[1]?.[1] ?? bars[0][1]], ...bars.slice(1)], spyBack = back('SPY', spy);
  since = raw.daily.SPY[1][0];
  before = Object.fromEntries(rows.map(f => {
    const c = raw.companies[f.t], bars = back(f.t, raw.weekly[f.t]), old = Engine.facts(f.t, f.fund ? null : c, bars, bars[0][1], spyBack);
    return [f.t, mark({ ...old, ma50: f.ma50, ma200: f.ma200 })];
  }));
}
for (const f of rows) if (before[f.t]) f.was = before[f.t];
writeFileSync(HISTORY, JSON.stringify(Object.fromEntries(Object.entries(days).sort().slice(-10))));
// The market itself: level, move since the close before, and three months of closes, oldest first
const market = [['^GSPC', 'S&P 500', 'SPY'], ['^DJI', 'Dow', 'DIA'], ['^IXIC', 'Nasdaq', 'QQQ']].filter(([k]) => raw.indexes?.[k]?.length > 1)
  .map(([k, name, fund]) => { const b = raw.indexes[k]; return { name, fund, px: b[0][1], cp: b[0][1] / b[1][1] - 1, day: b[0][0], h: b.map(x => Math.round(x[1])).reverse() }; });
// Stamp the page with its version, so an open or saved copy can tell that a newer one is out
const page = readFileSync('site/index.html', 'utf8'), version = createHash('sha256').update(page).update(readFileSync('site/engine.js')).digest('hex').slice(0, 12);
writeFileSync('site/index.html', page.replaceAll('__VERSION__', version));
writeFileSync('site/data.json', JSON.stringify({ version, at: raw.at, figures: raw.figures_at, since, market, rows }));
console.log(`ratings changed since ${since}: ${rows.filter(f => f.was && f.was[0] !== days[today][f.t][0]).length}`);
console.log(`${rows.length} rows, skipped ${skipped.length}: ${skipped.join(' ')}`);
const count = {};
const top = rows.filter(f => !f.fund).map(f => [f, Engine.score(f, med)]).sort((a, b) => b[1].total - a[1].total);
for (const [, s] of top) count[s.rating] = (count[s.rating] || 0) + 1;
console.log(count); for (const [f, s] of [...top.slice(0, 15), ...top.slice(-5)]) console.log(f.t, Math.round(s.total), s.rating, JSON.stringify(Object.values(s.parts).map(v => v === null ? null : Math.round(v))), f.px, f.pe, f.rg, f.roe, f.dy);
const empty = {}; for (const f of rows.filter(f => !f.fund)) for (const k in f) if (f[k] === null) empty[k] = (empty[k] || 0) + 1;
console.log('missing figures', empty);
