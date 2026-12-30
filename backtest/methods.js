// The second test, as fixed in PLAN.md. Run: FEATURES=/tmp/feat.json node backtest/test.js && node backtest/methods.js /tmp/feat.json
const fs = require('fs'), zlib = require('zlib'), path = require('path'), D = __dirname;
const raw = JSON.parse(zlib.gunzipSync(Buffer.concat(fs.readdirSync(D).filter(f => f.startsWith('prices.part.')).sort().map(f => fs.readFileSync(path.join(D, f)))))), F = JSON.parse(fs.readFileSync(process.argv[2]));
const P = {}; for (const t in raw) P[t] = { d: raw[t].rows.map(x => `${x[0].slice(0, 4)}-${x[0].slice(4, 6)}-${x[0].slice(6)}`), a: raw[t].rows.map(x => x[2]) };
const at = (p, day) => { let lo = 0, hi = p.d.length - 1; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (p.d[m] <= day) lo = m; else hi = m - 1; } return lo; }, price = (t, day) => P[t].a[at(P[t], day)];
const months = F.filter(m => m.a < '2026-10-05'), T = months.map(m => m.a);
const rank = (l, get, up = true) => { const v = l.map(f => [f.t, get(f)]).filter(x => x[1] !== null && x[1] !== undefined && Number.isFinite(x[1])).sort((a, b) => up ? a[1] - b[1] : b[1] - a[1]), o = {}; v.forEach(([t], i) => { o[t] = i / (v.length - 1); }); return o; };
const mean = (...r) => t => r.some(x => x[t] === undefined) ? undefined : r.reduce((a, x) => a + x[t], 0) / r.length;
function scores(l) {
  const mom = rank(l, f => f.rm), low = rank(l, f => f.vol, false), roa = rank(l, f => f.roa), roe = rank(l, f => f.roe), ey = rank(l, f => f.ey), ev = rank(l, f => f.ev > 0 ? 1 / f.ev : null);
  const quality = mean(roa, roe), cheap = t => ey[t] === undefined ? undefined : ev[t] === undefined ? ey[t] : (ey[t] + ev[t]) / 2, Q = rank(l, f => quality(f.t)), C = rank(l, f => cheap(f.t));
  return { strong: t => mom[t], calm: t => low[t], quality, cheap, fair: mean(roa, ey), mix: mean(mom, low, Q, C) };
}
const NAMES = ['strong', 'calm', 'quality', 'cheap', 'fair', 'mix'];
const picks = months.map(m => { const s = scores(m.l), o = {}; for (const k of NAMES) { const n = {}; o[k] = []; for (const f of m.l.map(f => ({ ...f, s: s[k](f.t) })).filter(f => f.s !== undefined).sort((a, b) => b.s - a.s)) if (o[k].length < 10 && (n[f.sec] = (n[f.sec] || 0) + 1) <= 2) o[k].push(f.t); } return o; });
// One portfolio with real holdings: at each renewal only the stocks that left are sold, and their money is shared by the new ones
function run(pick, start, end, every, offset, money = 1e9, fee = 0) {
  let cash = money, own = {}, worth = [], trades = 0; const val = i => cash + Object.entries(own).reduce((a, [t, n]) => a + n * price(t, T[i]), 0);
  for (let i = start; i <= end; i++) {
    if (i < end && (i === start || (i - start) % every === offset)) {
      const want = pick(i), out = Object.keys(own).filter(t => !want.includes(t)); for (const t of out) { cash += Math.max(0, own[t] * price(t, T[i]) - fee); delete own[t]; trades++; }
      const add = want.filter(t => !own[t]); if (add.length) { const each = cash / add.length; for (const t of add) { if (each > fee) own[t] = (each - fee) / price(t, T[i]); trades++; } cash = 0; }
    }
    worth.push(val(i));
  }
  return { worth, trades };
}
const idx = d => { const i = T.findIndex(x => x >= d); return i < 0 ? T.length - 1 : i; };
const SPAN = { choose: [0, idx('2019')], check: [idx('2019'), T.length - 1], first: [idx('2019'), idx('2023')], second: [idx('2023'), T.length - 1], all: [0, T.length - 1] };
const avg = runs => runs[0].map((_, i) => runs.reduce((a, r) => a + r[i], 0) / runs.length);
const curve = (k, [a, b]) => k === 'spy' ? run(() => ['SPY'], a, b, 1e9, 0).worth : k === 'equal' ? [1e9, ...months.slice(a, b).map((m, j) => m.l.reduce((s, f) => s + price(f.t, T[a + j + 1]) / price(f.t, T[a + j]), 0) / m.l.length)].map((s => v => s = v === 1e9 ? v : s * v)(1)) : avg([0, 1, 2, 3, 4, 5].map(o => run(i => picks[i][k], a, b, 6, o).worth));
const steps = c => c.slice(1).map((v, i) => v / c[i] - 1), yearly = c => (c.at(-1) / c[0]) ** (12 / (c.length - 1)) - 1, fall = c => { let p = 0, d = 0; for (const v of c) { p = Math.max(p, v); d = Math.min(d, v / p - 1); } return d; };
const info = (c, base) => { const x = steps(c), y = steps(base), d = x.map((v, i) => v - y[i]), m = d.reduce((a, b) => a + b, 0) / d.length, s = Math.sqrt(d.reduce((a, b) => a + (b - m) ** 2, 0) / (d.length - 1)); return m / s * Math.sqrt(12); };
const show = (span, keys) => { const S = SPAN[span], eq = curve('equal', S), sp = curve('spy', S); console.log(`\n${span} ${T[S[0]]} to ${T[S[1]]}`); for (const k of [...keys, 'equal', 'spy']) { const c = curve(k, S); console.log(k.padEnd(8), 'yearly', (yearly(c) * 100).toFixed(1), 'worst fall', (fall(c) * 100).toFixed(0), k === 'equal' ? '' : 'IR vs equal ' + info(c, eq).toFixed(2), k === 'spy' ? '' : 'IR vs S&P ' + info(c, sp).toFixed(2)); } };
if (process.argv[3] !== 'open') { show('choose', NAMES); process.exit(); }  // the later years stay closed until the choice is made
for (const s of ['choose', 'check', 'first', 'second', 'all']) show(s, NAMES);
module.exports = { run, picks, T, SPAN, price, months, P, NAMES, yearly };
for (const money of [100, 1000, 10000]) for (const k of [...NAMES, 'spy']) { const S = SPAN.check, rs = (k === 'spy' ? [0] : [0, 1, 2, 3, 4, 5]).map(o => run(k === 'spy' ? () => ['SPY'] : i => picks[i][k], ...S, k === 'spy' ? 1e9 : 6, o, money, 1.5)); console.log('$' + money, k, 'ends with', Math.round(rs.reduce((a, r) => a + r.worth.at(-1), 0) / rs.length), 'trades', (rs.reduce((a, r) => a + r.trades, 0) / rs.length).toFixed(0)); }
