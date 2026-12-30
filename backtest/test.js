// What the scoring rules would have picked each month, using only what was known on that day. Run: node backtest/test.js
const fs = require('fs'), zlib = require('zlib'), path = require('path'), D = __dirname, root = path.join(D, '..');
const join = k => JSON.parse(zlib.gunzipSync(Buffer.concat(fs.readdirSync(D).filter(f => f.startsWith(k + '.part.')).sort().map(f => fs.readFileSync(path.join(D, f))))));
const src = fs.readFileSync(path.join(root, 'site/engine.js'), 'utf8'), engine = s => { const m = { exports: {} }; new Function('module', s)(m); return m.exports; };
const jumpAll = src.replace("!f.fund && /^Oil & Gas/.test(f.ind || '') && f.eg !== null", '!f.fund && !lender(f) && f.eg !== null'); if (jumpAll === src) throw 'rule not found';
const OLD = engine(src), JUMP = engine(jumpAll);
const DAY = 864e5, ms = d => Date.parse(d), iso = t => new Date(t).toISOString().slice(0, 10), span = r => (ms(r[1]) - ms(r[0])) / DAY;
const universe = JSON.parse(fs.readFileSync(path.join(D, 'universe.json'))), prices = join('prices'), facts = join('facts');
const now = Object.fromEntries(JSON.parse(fs.readFileSync(path.join(D, 'sectors.json'))).rows.map(f => [f.t, f]));
// ---- sectors in Yahoo's words
function sector(sic) {
  const n = Number(sic), i = (a, b) => n >= a && n <= b;
  if (i(1300, 1399) || i(2900, 2999) || i(4610, 4619) || i(5171, 5172)) return ['Energy', 'Oil & Gas']; if (i(1200, 1299)) return ['Energy', 'Coal'];
  if (i(4900, 4999)) return ['Utilities', '']; if (n === 6798 || i(6500, 6599)) return ['Real Estate', '']; if (i(6000, 6799)) return ['Financial Services', ''];
  if (i(2833, 2836) || i(3841, 3851) || i(8000, 8099) || n === 5122 || n === 5047 || n === 3826 || n === 6324 || n === 8731) return ['Healthcare', ''];
  if (i(3570, 3579) || i(3660, 3679) || i(7370, 7379) || i(3820, 3829)) return ['Technology', '']; if (i(4800, 4899) || i(2700, 2799) || i(7800, 7999)) return ['Communication Services', ''];
  if (i(2000, 2199) || i(5400, 5499) || i(2840, 2844) || i(5140, 5159) || n === 5331 || n === 5912) return ['Consumer Defensive', ''];
  if (i(1000, 1499) || i(2600, 2699) || i(2800, 2899) || i(3300, 3399)) return ['Basic Materials', ''];
  if (i(5200, 5999) || i(3710, 3716) || i(2300, 2399) || i(3100, 3199) || i(7000, 7099) || i(3630, 3651) || i(1520, 1531) || i(3940, 3949)) return ['Consumer Cyclical', '']; return ['Industrials', ''];
}
const words = s => new Set((s || '').toLowerCase().replace(/[^a-z0-9 ]/g, ' ').split(/\s+/).filter(w => w.length > 2 && !/^(the|inc|corp|corporation|company|companies|group|holdings|holding|plc|ltd|international|industries|class|new)$/.test(w)));
const alike = (a, b) => { const x = words(a), y = words(b); if (!x.size) return true; const z = [...y].join(''); return [...x].some(w => y.has(w) || z.includes(w)) || [...y].some(w => [...x].join('').includes(w)); };
// ---- company reports as known on a day
const prep = {};
for (const t in facts) { prep[t] = {}; for (const k in facts[t].facts) prep[t][k] = Object.entries(facts[t].facts[k]).filter(([tag]) => !/^(NoninterestIncome|PremiumsEarnedNet)$/.test(tag)).map(([, rows]) => rows); }
const known = (rows, day) => { const out = []; for (const [a, b, v] of rows) { let hit = null; for (const q of v) if (q[0] < day) hit = q; if (hit) out.push([a, b, hit[1], hit[0]]); } return out; };
const near = (a, b, n = 8) => Math.abs(ms(a) - ms(b)) <= n * DAY, back = (d, days) => iso(ms(d) - days * DAY);
function flow(sets, day) {  // {ttm, q, qa, end}: twelve months, latest quarter, the same quarter a year before
  let best = null;
  for (const rows of sets) {
    const l = known(rows, day).filter(r => r[0]), end = l.reduce((m, r) => r[1] > m && span(r) < 390 ? r[1] : m, ''); if (!end || ms(day) - ms(end) > 200 * DAY || best && best.end >= end && best.ttm !== null) continue;
    const quarter = e => { const q = l.find(r => near(r[1], e) && span(r) > 75 && span(r) < 105); if (q) return q[2]; const y = l.find(r => near(r[1], e) && span(r) > 340 && span(r) < 390), n = y && l.find(r => near(r[0], y[0]) && span(r) > 250 && span(r) < 290); return n ? y[2] - n[2] : null; };
    const year = l.find(r => r[1] === end && span(r) > 340); let ttm = year ? year[2] : null;
    if (ttm === null) {
      const ytd = l.filter(r => r[1] === end && span(r) < 300).sort((a, b) => span(b) - span(a))[0];
      if (ytd) { const y = l.find(r => near(r[1], back(ytd[0], 1)) && span(r) > 340 && span(r) < 390), p = y && l.find(r => near(r[0], y[0]) && Math.abs(span(r) - span(ytd)) < 12); if (p) ttm = y[2] + ytd[2] - p[2]; }
      if (ttm === null) { const q = [0, 91, 182, 273].map(n => quarter(back(end, n))); if (q.every(v => v !== null)) ttm = q[0] + q[1] + q[2] + q[3]; }
    }
    const x = { end, ttm, q: quarter(end), qa: quarter(back(end, 365)) }; if (!best || x.ttm !== null && (best.ttm === null || end > best.end)) best = x;
  }
  return best || { ttm: null, q: null, qa: null };
}
function stock(sets, day) { let best = null; for (const rows of sets) for (const r of known(rows, day)) if (ms(day) - ms(r[1]) < 200 * DAY && (!best || r[1] > best[1])) best = r; return best; }
// ---- prices
const P = {}; for (const t in prices) { const r = prices[t].rows; P[t] = { d: r.map(x => `${x[0].slice(0, 4)}-${x[0].slice(4, 6)}-${x[0].slice(6)}`), c: r.map(x => x[1]), a: r.map(x => x[2]), s: prices[t].splits }; }
const at = (p, day) => { let lo = 0, hi = p.d.length - 1; if (p.d[0] > day) return -1; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (p.d[m] <= day) lo = m; else hi = m - 1; } return lo; };
const adj = (p, day) => { const i = at(p, day); return i < 0 ? null : p.a[i]; }, over = (a, b) => a && b ? a / b - 1 : null;
const pace = (p, day) => { const y = back(day, 364); if (p.d[0] > y) return {}; return { rm: over(adj(p, back(day, 28)), adj(p, y)), rh: over(adj(p, day), adj(p, back(day, 182))) }; };
function vol(p, day) { const c = []; for (let k = 0; k < 53; k++) { const v = adj(p, back(day, 7 * k)); if (v === null) break; c.push(v); } if (c.length < 20) return null; const r = c.slice(1).map((v, i) => Math.log(c[i] / v)), m = r.reduce((a, b) => a + b, 0) / r.length; return Math.sqrt(r.reduce((a, b) => a + (b - m) ** 2, 0) / (r.length - 1) * 52); }
const odd = {}, SPY = P.SPY;
function look(u, day) {
  const t = u.last.replace('.', '-'), p = P[t], f = facts[t]; if (!p) return 'price'; const i = at(p, day); if (i < 200 || ms(day) - ms(p.d[i]) > 7 * DAY) return 'price'; if (!f) return 'report';
  if (/^BRK/.test(t)) return 'class'; const k = prep[t], ni = flow(k.ni, day); if (ni.ttm === null) return 'report';
  const rev = flow(k.rev, day), op = flow(k.op, day), da = flow(k.da, day), eps = flow(k.eps, day), eq = stock(k.equity, day), as = stock(k.assets, day), de = stock(k.debt, day), dn = stock(k.debtnow, day), ca = stock(k.cash, day);
  let sh = null; for (const rows of k.shares) { const l = known(rows, day).filter(r => span(r) < 390 && ms(day) - ms(r[1]) < 200 * DAY).sort((a, b) => b[1] < a[1] ? -1 : b[1] > a[1] ? 1 : span(a) - span(b)); if (l[0] && l[0][2] > 0) { sh = l[0]; break; } }
  if (!sh) {  // no share count in the report: profit divided by profit per share gives it
    const all = k.ni.map(rows => known(rows, day)); for (const rows of k.eps) { const l = known(rows, day).filter(r => span(r) < 390 && Math.abs(r[2]) >= .1 && ms(day) - ms(r[1]) < 200 * DAY).sort((a, b) => b[1] < a[1] ? -1 : b[1] > a[1] ? 1 : span(a) - span(b)); if (!l[0]) continue; for (const x of all) { const r = x.find(r => r[0] === l[0][0] && r[1] === l[0][1]); if (r && r[2] / l[0][2] > 0) { sh = [l[0][0], l[0][1], r[2] / l[0][2], l[0][3]]; break; } } if (sh) break; }
  }
  if (!sh) return 'report'; let n = sh[2];
  // The share count against profit divided by profit per share, both for the very same months: some reports give shares in thousands
  const same = sets => { for (const rows of sets) { const r = known(rows, day).find(r => r[0] === sh[0] && r[1] === sh[1]); if (r) return r[2]; } return null; }, e1 = same(k.eps), n1 = same(k.ni);
  if (Math.abs(e1) >= .1 && n1) { const e = n1 / e1, off = e / n; if (off > 2.5 || off < .4) { if (e <= 0) return 'shares'; odd[t] = (odd[t] || 0) + 1; n = e; } }
  for (const [d, v] of p.s) if (d <= day && d > sh[3]) n *= v;  // splits after the report that are already in the price of this day
  let raw = p.c[i]; for (const [d, v] of p.s) if (d > day) raw *= v;
  const cap = raw * n, r = rev.ttm > 0 ? rev.ttm : null, ebitda = op.ttm !== null && da.ttm !== null ? op.ttm + da.ttm : null, mean = m => p.c.slice(i - m + 1, i + 1).reduce((a, b) => a + b, 0) / m, me = pace(p, day), spy = pace(SPY, day), [sec, ind] = now[t]?.sec ? [now[t].sec, now[t].ind] : sector(f.sic);
  if (!(cap > 5e8)) { odd[t] = (odd[t] || 0) + 1; return 'shares'; }
  return { t, n: f.name, sec, ind, fund: false, px: p.c[i], cap, pe: ni.ttm > 0 ? cap / ni.ttm : null, eps: ni.ttm, ev: ebitda > 0 ? (cap + (de?.[2] || 0) + (dn?.[2] || 0) - (ca?.[2] || 0)) / ebitda : null, ps: r ? cap / r : null, peg: null,
    roe: eq && eq[2] > 0 ? ni.ttm / eq[2] : null, bv: eq ? eq[2] : null, roa: as ? ni.ttm / as[2] : null, om: r && op.ttm !== null ? op.ttm / r : null, nm: r ? ni.ttm / r : null, rg: rev.q > 0 && rev.qa > 0 ? rev.q / rev.qa - 1 : null, eg: ni.q !== null && ni.qa > 0 ? ni.q / ni.qa - 1 : null,
    ma50: mean(50), ma200: mean(200), tgt: null, an: [0, 0, 0, 0, 0], mix: null, rm: me.rm != null ? me.rm - spy.rm : null, rh: me.rh != null ? me.rh - spy.rh : null, vol: vol(p, day) };
}
const feats = [], RULES = { old: [OLD, () => true], new: [JUMP, x => !(x.f.vol > .45) && x.s.parts.trend >= 40], jump: [JUMP, () => true], calm: [OLD, x => !(x.f.vol > .45)], rising: [OLD, x => x.s.parts.trend >= 40] };
const top = l => { const n = {}, o = []; for (const x of l) if (o.length < 10 && (n[x.f.sec] = (n[x.f.sec] || 0) + 1) <= 2) o.push(x); return o; };
const ret = (t, a, b) => { const p = P[t], i = at(p, a); return p.a[at(p, b)] / p.a[i] - 1; };  // a stock that stops trading keeps its last price
const LATER = Number(process.env.LATER || 0), months = SPY.d.filter((d, i) => i + 1 < SPY.d.length && d.slice(0, 7) !== SPY.d[i + 1].slice(0, 7) && d >= '2010-12-31').map(d => SPY.d[at(SPY, d) + LATER]).filter(Boolean), next = d => SPY.d[at(SPY, d) + 1], log = [], cover = {};
if (process.argv[2]) { for (const x of process.argv.slice(2)) { const [t, day] = x.split('@'), f = look(universe.find(u => u.last === t), day); console.log(x, typeof f === 'string' ? f : JSON.stringify({ cap: f.cap / 1e9, ni: f.eps / 1e9, pe: f.pe, ps: f.ps, ev: f.ev, roe: f.roe, roa: f.roa, om: f.om, nm: f.nm, rg: f.rg, eg: f.eg, rm: f.rm, vol: f.vol, sec: f.sec }, (k, v) => typeof v === 'number' ? Number(v.toPrecision(4)) : v)); } process.exit(); }
months.forEach((day, m) => {
  if (!months[m + 1]) return; const a = next(day), b = next(months[m + 1]) || SPY.d.at(-1), c = months[m + 3] ? next(months[m + 3]) : null, seen = new Set(), l = [], y = cover[day.slice(0, 4)] ||= { all: 0, ok: 0 };
  for (const u of universe) if (u.start <= day && (!u.end || u.end > day)) { y.all++; const t = u.last.replace('.', '-'); if (seen.has(t)) continue; seen.add(t); if (facts[t] && u.why !== 'member' && !alike(u.name, [facts[t].name, ...facts[t].former].join(' '))) { y.name = (y.name || 0) + 1; continue; } const f = look(u, day); if (typeof f === 'string') { y[f] = (y[f] || 0) + 1; continue; } y.ok++; l.push(f); }
  if (process.env.FEATURES) feats.push({ day, a, l: l.map(f => ({ t: f.t, sec: f.sec, rm: f.rm ?? null, vol: f.vol, roa: f.roa, roe: f.roe, ey: f.eps / f.cap, ev: f.ev, neg: f.eps <= 0 })) });
  const med = OLD.medians(l), row = { day, a, b, spy: ret('SPY', a, b), all: l.reduce((s, f) => s + ret(f.t, a, b), 0) / l.length, picks: {} };
  for (const k in RULES) { const [E, ok] = RULES[k], o = top(l.map(f => ({ f, s: E.score(f, med) })).filter(x => /uy$/.test(x.s.rating) && ok(x)).sort((x, z) => z.s.total - x.s.total)); row[k] = o.length ? o.reduce((s, x) => s + ret(x.f.t, a, b), 0) / o.length : 0; row.picks[k] = o.map(x => ({ t: x.f.t, total: x.s.total, pe: x.f.pe, eg: x.f.eg, rg: x.f.rg, vol: x.f.vol, trend: x.s.parts.trend, r1: ret(x.f.t, a, b), r3: c ? ret(x.f.t, a, c) : null, s3: c ? ret('SPY', a, c) : null })); }
  log.push(row);
});
fs.writeFileSync(process.env.OUT || path.join(D, 'result.json'), JSON.stringify({ cover, odd, log }));
if (process.env.FEATURES) fs.writeFileSync(process.env.FEATURES, JSON.stringify(feats));
