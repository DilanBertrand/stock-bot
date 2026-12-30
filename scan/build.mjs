// Turns work/raw.json into site/data.json, the only file the app reads.
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { createRequire } from 'node:module';
const Engine = createRequire(import.meta.url)('../site/engine.js');
// node scan/build.mjs      the US market, into site/
// node scan/build.mjs tr   the Turkish market, into site/tr/, with its page written in Turkish. Build it first: the US build stamps site/index.html, which both start from.
const TR = process.argv[2] === 'tr', WORK = TR ? 'work/tr' : 'work', SITE = TR ? 'site/tr' : 'site', LISTS = TR ? 'scan/tr' : 'scan';
const LEAD = TR ? 'XU100' : 'SPY', BENCH = TR ? 'XU100' : '^GSPC', ZONE = TR ? 'Europe/Istanbul' : 'America/New_York';
const MARKETS = TR ? [['XU100', 'BIST 100', 'XU100'], ['XU030', 'BIST 30', 'XU030'], ['XBANK', 'BIST Banka', 'XBANK']] : [['^GSPC', 'S&P 500', 'SPY'], ['^DJI', 'Dow', 'DIA'], ['^IXIC', 'Nasdaq', 'QQQ']];
const parse = text => JSON.parse(TR ? text.replace(/"([A-Z0-9]+)\.IS"/g, '"$1"') : text);  // Yahoo's THYAO.IS is THYAO in the app
const read = f => { try { return parse(readFileSync(f, 'utf8')); } catch { return null; } };
const tune = TR ? JSON.parse(readFileSync('scan/tr/market.json')) : undefined;
if (TR) { for (const k of ['about', 'source', 'inflation_month']) delete tune[k]; Engine.use(tune); mkdirSync(SITE, { recursive: true }); }
const raw = parse(readFileSync(`${WORK}/raw.json`, 'utf8')), falls = read(`${WORK}/falls.json`) || {}, funds = new Set(raw.funds);
// A Turkish share split that Yahoo did not record: prices from before it no longer compare
if (TR) for (const [t, { cut }] of Object.entries(falls)) if (cut) {
  for (const list of [raw.weekly, raw.daily]) if (list[t]) list[t] = list[t].filter((b, i) => !i || b[0] >= cut);
  for (const k of ['52WeekHigh', '52WeekLow', '50DayMovingAverage', '200DayMovingAverage']) if (raw.companies[t]) delete raw.companies[t][k];  // Yahoo's still mix both sides of the split
}
// Yahoo mixes old prices from another scale into a few Turkish funds. A fund there can't move by half between two closes, so everything before such a jump goes
if (TR) for (const t of funds) for (const list of [raw.weekly, raw.daily]) {
  const at = (list[t] || []).findIndex((b, i, l) => i && Math.abs(l[i - 1][1] / b[1] - 1) > .5); if (at > 0) list[t] = list[t].slice(0, at);
}
const spy = raw.weekly[LEAD];
const short = v => typeof v === 'number' && !Number.isInteger(v) ? Number(v.toPrecision(5)) : v;
const rows = [], skipped = [];
// This week's move: from the last close before Monday
const monday = (d => { d.setUTCDate(d.getUTCDate() - (d.getUTCDay() + 6) % 7); return d.toISOString().slice(0, 10); })(new Date(raw.daily[LEAD][0][0]));
const [news, insiders, owners, reports, moves] = ['news', 'insiders', 'owners', 'reports-3', 'moves'].map(name => read(`${WORK}/${name}.json`) || {});
for (const [t, bars] of Object.entries(raw.weekly)) {
  const c = raw.companies[t], fund = funds.has(t);
  const last = raw.daily[t]?.[0]?.[0] || bars[0][0];
  if (Date.parse(raw.daily[LEAD][0][0]) - Date.parse(last) > 7 * 864e5) { skipped.push(t); continue; }  // no longer trades under this ticker
  if (!fund && !c) { skipped.push(t); continue; }  // a stock without figures must not be scored as a fund
  const day = raw.daily[t] || [], f = Engine.facts(t, fund ? null : c, bars, day[0]?.[1], spy);
  if (fund) Object.assign(f, { n: c?.Name || t, ma50: c?.['50DayMovingAverage'] || f.ma50, ma200: c?.['200DayMovingAverage'] || f.ma200 });
  const row = Engine.pack(f, bars);
  for (const k in row) if (k !== 'px' && k !== 'h') row[k] = short(row[k]);
  row.cp = day[1] ? short(day[0][1] / day[1][1] - 1) : null; row.day = day[0]?.[0] || bars[0][0];
  row.end = bars[0][0];
  const before = bars.find(b => b[0] < monday); if (before && day[0]?.[0] >= monday) row.wk = short(day[0][1] / before[1] - 1);
  // Above the highest price of the past year, as it stood when the company figures were last read (before the market opened)
  if (c?.['52WeekHigh'] && day[0]?.[1] > c['52WeekHigh'] && raw.weekly[t].every(b => b[1] <= day[0][1])) row.nh = 1;
  const buys = (insiders[t]?.buys || []).filter(b => Date.now() - Date.parse(b[0]) < 90 * 864e5 && /director|officer|chief|president|counsel|chair/i.test(b[2]));  // the company's own people, not trusts
  if (!fund && c.AnalystTargetLow && c.AnalystTargetHigh && c.Analysts >= 3) Object.assign(row, { tl: c.AnalystTargetLow, th: c.AnalystTargetHigh, tn: c.Analysts });
  if (c?.Earnings?.length) { row.eh = c.Earnings; if (c.Foreign) row.ef = 1; }
  if (news[t]?.n && Date.now() - news[t].at < 26 * 36e5) Object.assign(row, { nn: news[t].n, np: news[t].pace || news[t].n });
  if (buys.length) row.ib = { n: new Set(buys.map(b => b[1])).size, v: buys.reduce((a, b) => a + b[3], 0), l: buys.slice(0, 6) };
  if (falls[t]?.worst) row.wf = falls[t].worst[0];  // the rest is in deep/, loaded with the stock
  if (!fund && c.Debt !== undefined) row.db = [c.Debt, c.Cash, c.Ebitda];
  if (c?.Foreign) row.fx = 1;
  if (c?.Short?.[0]) row.sh = [c.Short[0], c.Short[2] ? short(c.Short[1] / c.Short[2] - 1) : null, c.Short[3] ? new Date(c.Short[3] * 1000).toISOString().slice(0, 10) : null];
  if (falls[t]?.usual) row.nd = falls[t].usual;
  if (c?.Bosses?.length) row.bo = c.Bosses.join(' and ');
  if (c?.NextEarnings) { row.er = c.NextEarnings * 1000; row.ee = c.EarningsEstimated; }
  rows.push(row);
}
rows.sort((a, b) => a.t < b.t ? -1 : 1);
// ---- the studies: what the list and the score need goes in the row, the text in deep/. A share split since then changes the prices in it
const studies = read(`scan/studies/${TR ? 'tr' : 'us'}.json`) || {}, split = t => (falls[t]?.splits || falls[t]?.boss?.splits || []).filter(([d]) => d > studies[t].d).reduce((a, [, v]) => a * v, 1);
for (const f of rows) if (studies[f.t] && !f.fund) { const s = studies[f.t], k = split(f.t); f.st = { d: s.d, g: s.g, c: s.c.map(([, a, b]) => short(a * b / k)), v: s.v, x: s.x[0][1] ? `${s.x[0][0]}. ${s.x[0][1][0].toLocaleUpperCase(TR ? 'tr' : 'en')}${s.x[0][1].slice(1)}` : s.x[0][0] }; if (k !== 1) f.st.k = k; if (f.q && Date.parse(f.q) - Date.parse(s.f?.m || s.f?.q || s.d) > 20 * 864e5) f.st.o = 1; }  // o: a newer quarter is out than the study has read
if (rows.filter(f => !f.fund).length < (TR ? 100 : 300)) throw new Error('Too few companies to publish');
// ---- rivals: by hand from rivals.txt, otherwise the companies of the same industry closest in size
const hand = JSON.parse(readFileSync(`${LISTS}/bosses.json`));
const rivals = {}, known = new Map(rows.filter(f => !f.fund).map(f => [f.t, f]));
for (const line of readFileSync(`${LISTS}/rivals.txt`, 'utf8').split('\n')) {
  if (!line.trim() || line[0] === '#') continue;
  const [one, rest] = line.includes(':') ? line.split(':') : [null, line], names = rest.trim().split(/\s+/);
  if (one) rivals[one] = names; else for (const t of names) rivals[t] ||= names.filter(x => x !== t);
}
for (const f of known.values()) {
  const near = [...known.values()].filter(x => x !== f && f.ind && x.ind === f.ind && x.cap && f.cap && x.t !== 'GOOG').sort((a, b) => Math.abs(Math.log(a.cap / f.cap)) - Math.abs(Math.log(b.cap / f.cap))).map(x => x.t);
  const l = (rivals[f.t] || near).filter(t => known.has(t)).slice(0, 4); if (l.length) f.rv = l;
}
const med = Engine.medians(rows.filter(f => !f.fund));
const mark = f => { const s = Engine.score(f, med); return [s.rating, s.total === null ? null : Math.round(s.total), ...(f.st ? ['study'] : [])]; };

// ---- the last ratings of an earlier day, so the app can say what changed
const HISTORY = `${WORK}/ratings.json`, days = read(HISTORY) || {};
const ny = new Date(new Date(raw.at).toLocaleDateString('en-CA', { timeZone: ZONE }));
while ([0, 6].includes(ny.getUTCDay())) ny.setUTCDate(ny.getUTCDate() - 1);  // a weekend scan belongs to Friday
const today = ny.toISOString().slice(0, 10);
days[today] = { ...Object.fromEntries(rows.map(f => [f.t, mark(f)])), $: Engine.RULES };
const first = (f, day) => day && !!f.st !== (day[f.t]?.[2] === 'study');  // its first study: a new way of judging, not news
const newRule = (f, day) => first(f, day) || day && (day.$ || 1) < Engine.RULES && Engine.score(f, med).eased;  // the scoring changed since then, not the company
let since = Object.keys(days).filter(d => d < today).sort().at(-1), before = days[since];
if (!before) {  // nothing saved yet: rate the previous session's prices with the same company figures
  const back = (t, bars) => [[bars[0][0], raw.daily[t]?.[1]?.[1] ?? bars[0][1]], ...bars.slice(1)], spyBack = back(LEAD, spy);
  since = raw.daily[LEAD][1][0];
  before = Object.fromEntries(rows.map(f => {
    const c = raw.companies[f.t], bars = back(f.t, raw.weekly[f.t]), old = Engine.facts(f.t, f.fund ? null : c, bars, bars[0][1], spyBack);
    return [f.t, mark({ ...old, ma50: f.ma50, ma200: f.ma200, st: f.st })];
  }));
}
for (const f of rows) if (before[f.t] && !newRule(f, days[since])) f.was = before[f.t].slice(0, 2);
// The score at the end of last week, so the app can show the biggest jumps. Without a saved one, last week's price is rated with today's company figures.
const friday = Object.keys(days).filter(d => d < monday).sort().at(-1), close = (t, list) => (raw.daily[t] || []).find(b => b[0] < monday)?.[1] ?? list.find(b => b[0] < monday)?.[1];
for (const f of rows) if (!f.fund) {
  if (friday) { if (days[friday][f.t] && !newRule(f, days[friday])) f.lw = days[friday][f.t].slice(0, 2); continue; }
  const list = raw.weekly[f.t], px = close(f.t, list), spyPx = close(LEAD, spy); if (!px || !spyPx) continue;
  const old = Engine.facts(f.t, raw.companies[f.t], [[list[0][0], px], ...list.slice(1)], px, [[spy[0][0], spyPx], ...spy.slice(1)]), scale = px / f.px;
  for (const k of ['pe', 'tpe', 'ev', 'ps', 'peg']) if (old[k]) old[k] *= scale;
  const was = mark({ ...old, ma50: f.ma50, ma200: f.ma200, st: f.st }); f.lw = [was[0], was[1], 1];
}
writeFileSync(HISTORY, JSON.stringify(Object.fromEntries(Object.entries(days).sort().slice(-10))));
// ---- score history: one real score a day, after a few weeks worked out from past prices so the chart does not start empty
const past = [read(`${WORK}/history.json`), read(`${WORK}/published.json`)].filter(h => h?.days?.length).sort((a, b) => b.days.length - a.days.length)[0];
const history = past || { est: [], days: [], s: {} };
if (!past) {  // week by week: that week's price and trend, with today's company figures scaled to that price
  const weeks = [8, 7, 6, 5, 4, 3, 2, 1].filter(k => Engine.closeAgo(spy.slice(k), 364) !== null); history.est = weeks.map(k => spy[k][0]);
  for (const f of rows) if (!f.fund) {
    const bars = raw.weekly[f.t];
    history.s[f.t] = [weeks.map(k => {
      const b = bars.slice(k); if (b.length < 40 || b[0][0] !== spy[k][0]) return null;
      const c = { ...raw.companies[f.t] }, shift = b[0][1] / f.px; for (const x of ['ForwardPE', 'TrailingPE', 'EVToEBITDA', 'PriceToSalesRatioTTM', 'PEGRatio']) if (c[x]) c[x] *= shift;
      delete c['50DayMovingAverage']; delete c['200DayMovingAverage'];
      return mark(Engine.facts(f.t, c, b, b[0][1], spy.slice(k)))[1];
    }), []];
  }
}
if (history.days.at(-1) !== today) { history.days.push(today); for (const t in history.s) history.s[t][1].push(null); }
for (const f of rows) if (f.st && !(history.k ||= {})[f.t]) { history.k[f.t] = 1; history.s[f.t] = [history.est.map(() => null), history.days.map(() => null)]; }  // scores from before the first study don't compare
for (const f of rows) if (!f.fund) { const s = history.s[f.t] ||= [history.est.map(() => null), history.days.map(() => null)]; s[1][history.days.length - 1] = mark(f)[1]; }
if (history.days.length > 180) { history.days.shift(); for (const t in history.s) history.s[t][1].shift(); }
if (history.days.length > 60 && history.est.length) { history.est = []; for (const t in history.s) history.s[t][0] = []; }  // enough real days now
for (const f of [`${WORK}/history.json`, `${SITE}/history.json`]) writeFileSync(f, JSON.stringify(history));

// ---- headlines, one small file for each ticker so the app only loads the one it shows
mkdirSync(`${SITE}/news`, { recursive: true });
for (const [t, n] of Object.entries(news)) writeFileSync(`${SITE}/news/${t}.json`, JSON.stringify({ at: n.at, items: n.items.filter(i => Date.now() - Date.parse(i.d) < 30 * 864e5) }));

// ---- past crashes and owners, also one small file for each stock
mkdirSync(`${SITE}/deep`, { recursive: true });
for (const f of rows) if (!f.fund) writeFileSync(`${SITE}/deep/${f.t}.json`, JSON.stringify({ falls: { ...falls[f.t], usual: undefined }, market: falls[BENCH]?.named, owners: owners[f.t], reports: reports[f.t]?.past, moves: moves[f.t], hopes: raw.companies[f.t]?.Forecast, told: f.bo?.includes(hand[f.t]?.[0]) ? hand[f.t][2] : undefined, since: falls[BENCH]?.at?.[falls[f.t]?.boss?.[0]], now: raw.indexes?.[BENCH]?.[0]?.[1], study: f.st ? studies[f.t] : undefined }));

// ---- funds: the fee and what it is go in the list, what is inside in its own file
const about = JSON.parse(readFileSync(TR ? 'scan/tr/funds.json' : 'scan/funds.json')), inside = read(`${WORK}/funds.json`) || {};
for (const f of rows) if (f.fund && about[f.t]) {
  const a = about[f.t], i = inside[f.t] || {}; f.fg = a[0]; if (!TR) f.fn = a[1]; if (typeof i.fee === 'number') f.fe = i.fee;
  writeFileSync(`${SITE}/deep/${f.t}.json`, JSON.stringify({ fund: { ...i, read: undefined, what: TR ? a[1] : a[2], ...(['Bonds', 'Gold and Bitcoin', 'Altın ve döviz', 'Faiz'].includes(a[0]) ? { none: true, in: undefined, top: undefined } : {}) } }));
}

// ---- minute by minute, for the 1 minute, 1 day and 1 week charts as [times, closes, opens, highs, lows, shares traded]. The first time is in minutes since 1970, the others count from the one before
mkdirSync(`${SITE}/live`, { recursive: true });
const packed = l => l && [l.map((p, i) => i ? p[0] - l[i - 1][0] : p[0]), ...[1, 2, 3, 4, 5].filter(k => l[0].length > k).map(k => l.map(p => p[k]))], minutes = read(`${WORK}/live.json`) || {};
// The day starts from the same close as the percentage beside the price, which leaves out a dividend paid that morning
const closeBefore = t => { const b = raw.daily[t], d = minutes[t].d; return d && b?.[1] && b[0][0] === new Date(d.at(-1)[0] * 6e4).toISOString().slice(0, 10) ? b[1][1] : minutes[t].prev; };
// The candles of the past year's weeks, newest first like the closes: [open, high, low, shares traded]. This week's comes from the last five days, which are never a day old
const weeks = read(`${WORK}/candles.json`) || {};
const candles = t => raw.weekly[t].slice(0, 53).map(([day], i) => {
  const now = i ? [] : (minutes[t].w || []).filter(p => p.length > 5 && new Date(p[0] * 6e4).toISOString().slice(0, 10) >= monday && day >= monday);
  return now.length ? [now[0][2], Math.max(...now.map(p => p[3])), Math.min(...now.map(p => p[4])), now.reduce((n, p) => n + p[5], 0)] : weeks[t]?.[day] || null;
});
for (const f of rows) if (minutes[f.t]) writeFileSync(`${SITE}/live/${f.t}.json`, JSON.stringify({ prev: closeBefore(f.t), d: packed(minutes[f.t].d), w: packed(minutes[f.t].w), y: candles(f.t) }));

// ---- crypto, a section of its own. The weekly prices are in dollars, `lira` holds the dollar's price in lira for the same weeks
const coins = existsSync('work/coins.json') && JSON.parse(readFileSync('work/coins.json')), told = JSON.parse(readFileSync('scan/coins.json'));
if (coins) {
  writeFileSync(`${SITE}/coins.json`, JSON.stringify({ at: coins.at, lira: TR ? coins.lira : undefined, coins: Object.entries(told).filter(([t]) => coins.coins[t]?.h).map(([t, [, n, en, tr]]) => ({ t, n, what: TR ? tr : en, lg: existsSync(`work/coin-logos/c-${t}.png`) ? 1 : undefined, ...coins.coins[t] })) }));
  mkdirSync(`${SITE}/logos`, { recursive: true }); if (existsSync('work/coin-logos')) cpSync('work/coin-logos', `${SITE}/logos`, { recursive: true });
}

const LOGOS = `${WORK}/logos-4`;
// ---- logos, already small and grey. A row says whether it has one, so the app never asks for a missing picture.
const drawn = new Set((existsSync(LOGOS) ? readdirSync(LOGOS) : []).filter(f => f.endsWith('.png')).map(f => { const name = f.replace(/\.IS\.png$/, '.png'); mkdirSync(`${SITE}/logos`, { recursive: true }); cpSync(`${LOGOS}/${f}`, `${SITE}/logos/${name}`); return name; }));
for (const f of rows) if (drawn.has(f.t + '.png')) f.lg = 1;

// The market itself: level, move since the close before, and three months of closes, oldest first
const market = MARKETS.filter(([k]) => raw.indexes?.[k]?.length > 1)
  .map(([k, name, fund]) => { const b = raw.indexes[k]; return { name, fund, px: b[0][1], cp: b[0][1] / b[1][1] - 1, wk: b[0][0] >= monday ? b[0][1] / b.find(x => x[0] < monday)[1] - 1 : null, day: b[0][0], h: b.map(x => Math.round(x[1])).reverse() }; });
// Stamp the page with its version, so an open or saved copy can tell that a newer one is out
let page = readFileSync('site/index.html', 'utf8'), engine = readFileSync('site/engine.js', 'utf8');
if (TR) { const { turkish, turkishEngine } = await import('./tr/text.mjs'); page = turkish(page, raw.shown); engine = turkishEngine(engine); writeFileSync('site/tr/engine.js', engine); }
const version = createHash('sha256').update(page).update(engine).digest('hex').slice(0, 12);
writeFileSync(`${SITE}/index.html`, page.replaceAll('__VERSION__', version));
writeFileSync(`${SITE}/data.json`, JSON.stringify({ version, at: raw.at, figures: raw.figures_at, since, monday, market, tune, fx: raw.fx, ipos: read(`${WORK}/ipos.json`) || [], rows }));
console.log(`week from ${monday}: ${rows.filter(f => f.wk !== undefined).length} moves, new highs ${rows.filter(f => f.nh).map(f => f.t).join(' ')}, insiders ${rows.filter(f => f.ib).length}`);
console.log('biggest score moves this week', rows.filter(f => f.lw).map(f => [f.t, f.lw[1], mark(f)[1]]).sort((a, b) => Math.abs(b[2] - b[1]) - Math.abs(a[2] - a[1])).slice(0, 12).map(x => x.join(' ')).join(', '));
console.log(`ratings changed since ${since}: ${rows.filter(f => f.was && f.was[0] !== days[today][f.t][0]).length}`);
console.log(`${rows.length} rows, skipped ${skipped.length}: ${skipped.join(' ')}`);
const count = {};
const top = rows.filter(f => !f.fund).map(f => [f, Engine.score(f, med)]).sort((a, b) => b[1].total - a[1].total);
for (const [, s] of top) count[s.rating] = (count[s.rating] || 0) + 1;
console.log(count); for (const [f, s] of [...top.slice(0, 15), ...top.slice(-5)]) console.log(f.t, Math.round(s.total), s.rating, JSON.stringify(Object.values(s.parts).map(v => v === null ? null : Math.round(v))), f.px, f.pe, f.rg, f.roe, f.dy);
const empty = {}; for (const f of rows.filter(f => !f.fund)) for (const k in f) if (f[k] === null) empty[k] = (empty[k] || 0) + 1;
console.log('missing figures', empty);
