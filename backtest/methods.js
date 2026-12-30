// The second test, as fixed in PLAN.md. Run: FEATURES=/tmp/feat.json node backtest/test.js && node backtest/methods.js /tmp/feat.json
const fs = require('fs'), zlib = require('zlib'), path = require('path'), D = __dirname;
const raw = JSON.parse(zlib.gunzipSync(Buffer.concat(fs.readdirSync(D).filter(f => f.startsWith('prices.part.')).sort().map(f => fs.readFileSync(path.join(D, f)))))), F = JSON.parse(fs.readFileSync(process.argv[2]));
const P = {}; for (const t in raw) P[t] = { d: raw[t].rows.map(x => `${x[0].slice(0, 4)}-${x[0].slice(4, 6)}-${x[0].slice(6)}`), a: raw[t].rows.map(x => x[2]) };
const at = (p, day) => { let lo = 0, hi = p.d.length - 1; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (p.d[m] <= day) lo = m; else hi = m - 1; } return lo; }, price = (t, day) => P[t].a[at(P[t], day)];
const months = F.filter(m => m.a < '2026-10-05'), T = months.map(m => m.a);
const rank = (l, get, up = true) => { const v = l.map(f => [f.t, get(f)]).filter(x => x[1] !== null && x[1] !== undefined && Number.isFinite(x[1])).sort((a, b) => up ? a[1] - b[1] : b[1] - a[1]), o = {}; v.forEach(([t], i) => { o[t] = i / (v.length - 1); }); return o; };
// ---- news, as fixed in PLAN.md
const part = f => fs.existsSync(path.join(D, f)) ? JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(D, f)))) : {}, reports = part('earnings.json.gz'), heads = part('headlines.json.gz'), heads2 = part('headlines2.json.gz'), DAY = 864e5;
function reaction(t, day) {
  const l = reports[t], p = P[t]; if (!l) return null;
  for (let i = l.length - 1; i >= 0; i--) { const d = l[i].slice(0, 10); if (d >= day) continue; if (Date.parse(day) - Date.parse(d) > 100 * DAY) return null;
    let z = at(p, d); const from = p.d[z] === d ? z - 1 : z, to = p.d[z] === d ? z + 2 : z + 3; if (from < 0 || !p.d[to] || p.d[to] > day) continue; const m = (x, a, b) => price(x, b) / price(x, a) - 1; return m(t, p.d[from], p.d[to]) - m('SPY', p.d[from], p.d[to]); }
  return null;
}
function tone(t, day) { const l = [...heads[t] || [], ...heads2[t] || []]; if (!l.length) return null; const from = new Date(Date.parse(day) - 90 * DAY).toISOString().slice(0, 10); let n = 0, g = 0, b = 0; for (const x of l) if (x[0] > from && x[0] <= day) { n += x[1]; g += x[2]; b += x[3]; } return n >= 5 ? (g - b) / n : null; }
const mean = (...r) => t => r.some(x => x[t] === undefined) ? undefined : r.reduce((a, x) => a + x[t], 0) / r.length;
function scores(l, day) {
  const mom = rank(l, f => f.rm), low = rank(l, f => f.vol, false), roa = rank(l, f => f.roa), roe = rank(l, f => f.roe), ey = rank(l, f => f.ey), ev = rank(l, f => f.ev > 0 ? 1 / f.ev : null);
  const quality = mean(roa, roe), cheap = t => ey[t] === undefined ? undefined : ev[t] === undefined ? ey[t] : (ey[t] + ev[t]) / 2, Q = rank(l, f => quality(f.t)), C = rank(l, f => cheap(f.t));
  const re = rank(l, f => reaction(f.t, day)), to = rank(l, f => tone(f.t, day)), news = t => { const v = [re[t], to[t]].filter(x => x !== undefined); return v.length ? v.reduce((a, b) => a + b, 0) / v.length : .5; };
  const five = n => t => { const m = mean(mom, low, Q, C)(t); return m === undefined ? undefined : (4 * m + n(t)) / 5; }; seen.push([day, l.length, Object.keys(re).length, Object.keys(to).length]);
  return { mixnews: five(news), mixreact: five(t => re[t] ?? .5), mixheads: five(t => to[t] ?? .5), strong: t => mom[t], calm: t => low[t], quality, cheap, fair: mean(roa, ey), mix: mean(mom, low, Q, C) };
}
const NAMES = ['strong', 'calm', 'quality', 'cheap', 'fair', 'mix', 'mixnews', 'mixreact', 'mixheads'], seen = [];
const picks = months.map(m => { const s = scores(m.l, m.day), o = {}; for (const k of NAMES) { const n = {}; o[k] = []; for (const f of m.l.map(f => ({ ...f, s: s[k](f.t) })).filter(f => f.s !== undefined).sort((a, b) => b.s - a.s)) if (o[k].length < 10 && (n[f.sec] = (n[f.sec] || 0) + 1) <= 2) o[k].push(f.t); } return o; });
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
for (const m of seen.filter((_, i) => i % 24 === 0)) console.log('companies, with a reaction, with headlines', ...m);
const steps = c => c.slice(1).map((v, i) => v / c[i] - 1), yearly = c => (c.at(-1) / c[0]) ** (12 / (c.length - 1)) - 1, fall = c => { let p = 0, d = 0; for (const v of c) { p = Math.max(p, v); d = Math.min(d, v / p - 1); } return d; };
const info = (c, base) => { const x = steps(c), y = steps(base), d = x.map((v, i) => v - y[i]), m = d.reduce((a, b) => a + b, 0) / d.length, s = Math.sqrt(d.reduce((a, b) => a + (b - m) ** 2, 0) / (d.length - 1)); return m / s * Math.sqrt(12); };
const show = (span, keys) => { const S = SPAN[span], eq = curve('equal', S), sp = curve('spy', S); console.log(`\n${span} ${T[S[0]]} to ${T[S[1]]}`); for (const k of [...keys, 'equal', 'spy']) { const c = curve(k, S); console.log(k.padEnd(8), 'yearly', (yearly(c) * 100).toFixed(1), 'worst fall', (fall(c) * 100).toFixed(0), k === 'equal' ? '' : 'IR vs equal ' + info(c, eq).toFixed(2), k === 'spy' ? '' : 'IR vs S&P ' + info(c, sp).toFixed(2), /^mix./.test(k) ? 'IR vs mix ' + info(c, curve('mix', S)).toFixed(2) : ''); } };
if (process.argv[3] !== 'open') { show('choose', NAMES); process.exit(); }  // the later years stay closed until the choice is made
for (const s of ['choose', 'check', 'first', 'second', 'all']) show(s, NAMES);
module.exports = { run, picks, T, SPAN, price, months, P, NAMES, yearly };
for (const money of [100, 1000, 10000]) for (const k of [...NAMES, 'spy']) { const S = SPAN.check, rs = (k === 'spy' ? [0] : [0, 1, 2, 3, 4, 5]).map(o => run(k === 'spy' ? () => ['SPY'] : i => picks[i][k], ...S, k === 'spy' ? 1e9 : 6, o, money, 1.5)); console.log('$' + money, k, 'ends with', Math.round(rs.reduce((a, r) => a + r.worth.at(-1), 0) / rs.length), 'trades', (rs.reduce((a, r) => a + r.trades, 0) / rs.length).toFixed(0)); }
