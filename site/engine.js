// Scoring engine. Pure functions, shared by the page and the tests.
const Engine = (() => {
  const num = v => { if (v === null || v === undefined || v === '' || v === 'None' || v === '-' || v === 'NA') return null; const n = Number(v); return Number.isFinite(n) ? n : null; };
  const pos = v => (v !== null && v > 0 ? v : null);
  // Straight line from lo (0 points) to hi (100 points). lo may be larger than hi.
  const line = (v, lo, hi) => v === null ? null : Math.max(0, Math.min(100, (v - lo) / (hi - lo) * 100));
  const mean = parts => { let s = 0, w = 0; for (const [v, k] of parts) if (v !== null) { s += v * k; w += k; } return w ? s / w : null; };
  const median = a => { const b = a.filter(v => v !== null).sort((x, y) => x - y); if (!b.length) return null; const m = b.length >> 1; return b.length % 2 ? b[m] : (b[m - 1] + b[m]) / 2; };
  // What counts as dear, cheap or a good return differs by market. The Turkish values come from scan/tr/market.json.
  let tune = { dear: 60, cheap: 10, bankReturn: [0, .18], inflation: 0 };
  const use = t => { if (t) tune = { ...tune, ...t }; };
  const real = v => v === null || !tune.inflation ? v : (1 + v) / (1 + tune.inflation) - 1;
  const lender = f => /FINANC/i.test(f.sec || '');
  // Oil and gas profits come in booms. How far one has just jumped: 0 up to 50% more than a year ago, 1 from 150% more
  const boom = f => !f.fund && /^Oil & Gas/.test(f.ind || '') && f.eg !== null ? line(f.eg, .5, 1.5) / 100 : 0;
  const RULES = 3;  // goes up when the scoring itself changes, so that a new rule is not shown as news about a company
  const WEIGHTS = { value: 25, quality: 25, growth: 20, trend: 20, analysts: 10 };

  // Close on or before a date that many days before the newest bar. bars: [[yyyy-mm-dd, adjusted close]], newest first.
  function closeAgo(bars, days) {
    if (!bars || !bars.length) return null;
    const want = Date.parse(bars[0][0]) - days * 864e5;
    const hit = bars.find(b => Date.parse(b[0]) <= want);
    return hit && want - Date.parse(hit[0]) < 21 * 864e5 ? hit[1] : null;
  }
  const change = (a, b) => (a && b ? a / b - 1 : null);
  function volatility(bars) {
    const c = (bars || []).slice(0, 53).map(b => b[1]); if (c.length < 20) return null;
    const r = []; for (let i = 0; i + 1 < c.length; i++) r.push(Math.log(c[i] / c[i + 1]));
    const m = r.reduce((a, b) => a + b, 0) / r.length;
    return Math.sqrt(r.reduce((a, b) => a + (b - m) ** 2, 0) / (r.length - 1) * 52);
  }
  // ov: company overview or null (funds). bars: weekly. spy: weekly bars for the S&P 500 fund.
  function facts(t, ov, bars, price, spy) {
    const o = ov || {}, g = k => num(o[k]);
    const last = bars && bars.length ? bars[0][1] : null, px = price || last;
    // 12 month return leaving out the latest month, the usual momentum measure
    const mom = b => change(closeAgo(b, 28), closeAgo(b, 364)), half = b => change(b && b.length ? b[0][1] : null, closeAgo(b, 182));
    const avg = n => bars && bars.length >= n ? bars.slice(0, n).reduce((a, b) => a + b[1], 0) / n : null;
    const wk = (bars || []).slice(0, 53).map(b => b[1]);
    const rel = f => { const a = f(bars), b = f(spy); return a === null || b === null ? null : a - b; };
    return {
      t, n: o.Name || t, sec: o.Sector || null, ind: o.Industry || null, fund: !ov, px,
      cap: g('MarketCapitalization'), pe: g('ForwardPE'), tpe: g('TrailingPE'), eps: g('DilutedEPSTTM'), ev: g('EVToEBITDA'), ps: g('PriceToSalesRatioTTM'), peg: g('PEGRatio'),
      roe: g('ReturnOnEquityTTM'), roa: g('ReturnOnAssetsTTM'), om: g('OperatingMarginTTM'), nm: g('ProfitMargin'), bv: g('BookValue'),
      rg: g('QuarterlyRevenueGrowthYOY'), eg: g('QuarterlyEarningsGrowthYOY'),
      ma50: g('50DayMovingAverage') || avg(10), ma200: g('200DayMovingAverage') || avg(40),
      hi: g('52WeekHigh') || (wk.length ? Math.max(...wk) : null), lo: g('52WeekLow') || (wk.length ? Math.min(...wk) : null),
      tgt: g('AnalystTargetPrice'), an: ['StrongBuy', 'Buy', 'Hold', 'Sell', 'StrongSell'].map(k => g('AnalystRating' + k) || 0),
      mix: g('AnalystMix'), beta: g('Beta'), dy: g('DividendYield'), q: o.LatestQuarter || null,
      r12: change(last, closeAgo(bars, 364)), rm: rel(mom), rh: rel(half), vol: volatility(bars),
    };
  }
  // Middle value of each price ratio, by sector, from a list of facts.
  function medians(list) {
    const by = {}, pick = l => ({ pe: median(l.map(f => pos(f.pe))), ev: median(l.map(f => pos(f.ev))), ps: median(l.map(f => pos(f.ps))), n: l.length });
    for (const f of list) if (f.sec) (by[f.sec] ||= []).push(f);
    const out = { ALL: pick(list), studied: list.filter(f => f.st).length };
    for (const s in by) if (by[s].length >= 4) out[s] = pick(by[s]);
    return out;
  }
  function score(f, med) {
    const m = (med && (med[f.sec] || med.ALL)) || {}, bank = lender(f), grew = v => bank ? real(v) : v;
    const versus = (v, mid) => v === null || !mid ? null : v <= 0 ? 0 : line(Math.log(v / mid), Math.log(2), Math.log(.5));
    const p = {};
    const lossMaking = f.eps !== null && f.eps <= 0;
    const pe = pos(f.pe);
    p.value = f.fund ? null : mean([
      [pe === null ? (lossMaking ? 0 : null) : versus(pe, m.pe), 30], [pe === null ? null : line(Math.log(pe), Math.log(tune.dear), Math.log(tune.cheap)), 30],
      [bank ? null : versus(f.ev, m.ev), 20], [bank ? null : versus(f.ps, m.ps), 10], [pos(f.peg) === null ? null : line(f.peg, 4, .8), 10]]);
    // Return on equity means nothing when buybacks have pushed book value below zero
    const roe = f.bv !== null && f.bv <= 0 ? null : f.roe;
    p.quality = f.fund ? null : mean([[bank ? line(roe, ...tune.bankReturn) : line(roe, 0, .3), 30], [bank ? null : line(f.roa, 0, .15), 25], [line(f.om, 0, bank ? .45 : .35), 25], [line(f.nm, 0, .25), 20]]);
    p.growth = f.fund ? null : mean([[line(grew(f.rg), -.05, .25), 60], [line(grew(f.eg), -.2, .4), 40]]);
    p.trend = mean([[line(change(f.px, f.ma200), -.2, .2), 35], [line(change(f.ma50, f.ma200), -.1, .1), 20], [line(f.rm, -.3, .4), 30], [line(f.rh, -.2, .25), 15]]);
    const na = f.an.reduce((a, b) => a + b, 0), up = f.fund ? null : change(f.tgt, f.px);
    const mix = f.mix ? f.mix : na >= 3 ? f.an.reduce((a, b, i) => a + b * (5 - i), 0) / na : null;
    p.analysts = f.fund ? null : mean([[line(real(up), -.1, .3), 60], [line(mix, 3, 4.6), 40]]);
    // After a boom, looking cheap and growing fast says little about the years ahead: the points above average fade
    const hot = boom(f), calm = v => v === null || v <= 50 ? v : v - (v - 50) * hot, eased = hot > 0 && (p.value > 50 || p.growth > 50);
    p.value = calm(p.value); p.growth = calm(p.growth);
    const total = mean(Object.keys(WEIGHTS).map(k => [p[k], WEIGHTS[k]]));
    const covered = Object.keys(WEIGHTS).reduce((a, k) => a + (p[k] === null ? 0 : WEIGHTS[k]), 0);
    let r, note = null;
    if (f.fund) r = p.trend === null ? 'No data' : p.trend >= 60 ? 'Uptrend' : p.trend >= 35 ? 'Sideways' : 'Downtrend';
    else if (total === null || covered < 60) r = 'No data';
    else {
      r = total >= 70 ? 'Strong buy' : total >= 60 ? 'Buy' : total >= 42 ? 'Hold' : total >= 32 ? 'Reduce' : 'Sell';
      if (total >= 60 && p.trend !== null && p.trend < 30) { r = 'Hold'; note = 'The business scores well enough to buy, but the price is still falling. Wait for it to steady.'; }
      else if (r === 'Strong buy' && f.vol !== null && f.vol > .45) { r = 'Buy'; note = 'High scores, but held at Buy because the price swings so much.'; }
      else if (total >= 60 && p.value !== null && p.value < 15) { r = 'Hold'; note = 'Scores well overall, but the price already looks stretched.'; }
    }
    const own = f.st && f.px ? judged(f) : null;
    const risk = f.vol === null ? null : f.vol > .45 ? 'High' : f.vol > .27 ? 'Medium' : 'Low';
    return { parts: p, total, rating: r, note, up, mix, risk, eased, auto: !f.fund && !own, ...own };
  }
  const pct = (v, d = 0) => (v > 0 ? '+' : '') + (v * 100).toFixed(d) + '%';
  function reasons(f, s, med) {
    const good = [], bad = [], m = (med && (med[f.sec] || med.ALL)) || {}, add = (ok, text) => (ok ? good : bad).push(text);
    if (!f.fund) {
      if (f.eps !== null && f.eps <= 0) bad.push('It lost money over the last 12 months.');
      if (pos(f.pe) && m.pe) { const r = f.pe / m.pe; if (r < .85) add(1, `Costs ${f.pe.toFixed(1)} times expected earnings, below the ${m.pe.toFixed(1)} typical for its sector.`); else if (r > 1.2) add(0, `Costs ${f.pe.toFixed(1)} times expected earnings, above the ${m.pe.toFixed(1)} typical for its sector.`); }
      if (f.rg !== null && !(tune.inflation && lender(f) && f.rg > 0 && real(f.rg) < 0)) { if (f.rg >= .1) add(1, `Sales grew ${pct(f.rg).slice(1)} from the same quarter a year ago.`); else if (f.rg <= -.005) add(0, `Sales fell ${pct(Math.abs(f.rg)).replace('+', '')} from the same quarter a year ago.`); else if (f.rg < .03) add(0, `Sales are flat compared with a year ago.`); }
      else if (f.rg !== null) add(0, `Sales grew ${pct(f.rg).slice(1)}, less than inflation.`);
      if (s.eased) bad.push('Profit has just jumped, and oil and gas booms often fade. So its low price and fast growth count for less in the score.');
      else if (f.eg > 2 && pos(f.pe) && f.pe < tune.dear / 5) bad.push('Profit has jumped so fast that it may be near a peak. A low price against earnings can mislead then.');
      if (f.eg !== null && f.eg < -.1) add(0, `Profit per share fell ${(Math.abs(f.eg) * 100).toFixed(0)}% from the same quarter a year ago.`);
      if (f.nm !== null) { if (f.nm >= .2) add(1, `Keeps ${(f.nm * 100).toFixed(0)} cents of every sales dollar as profit.`); else if (f.nm >= 0 && f.nm < .05) add(0, `Thin profits: ${(f.nm * 100).toFixed(1)} cents per sales dollar.`); }
      if (s.up !== null) { if (real(s.up) >= .12) add(1, `Analysts' average target is ${pct(s.up)} above today's price.`.replace('+', '')); else if (s.up < 0) add(0, `Already trades above analysts' average target.`); }
    }
    const d = change(f.px, f.ma200);
    if (d !== null) { if (d > .02) add(1, `Trades ${(d * 100).toFixed(0)}% above its 200 day average, so the long trend is up.`); else if (d < -.02) add(0, `Trades ${(-d * 100).toFixed(0)}% below its 200 day average, so the long trend is down.`); }
    if (f.rm !== null) { if (f.rm > .1) add(1, 'Has clearly beaten the S&P 500 over the past year.'); else if (f.rm < -.1) add(0, 'Has clearly lagged the S&P 500 over the past year.'); }
    if (s.risk === 'High') bad.push(`Swings a lot: a typical year moves it about ${(f.vol * 100).toFixed(0)}% either way.`);
    return { good, bad };
  }
  // The one thing most likely to go wrong, in plain words. Most serious first, then what usually hurts its line of business.
  const TYPICAL = { Energy: 'Its profit depends on oil and gas prices, which can fall quickly.', 'Financial Services': 'A recession or a sharp change in interest rates could cut its profit.', Technology: 'A rival product or a pullback in tech spending could slow it down.', Healthcare: 'A failed product, a lost patent or new price rules could hurt it.', 'Consumer Cyclical': 'People cut this kind of spending first when money is tight.', 'Consumer Defensive': 'Rising costs or shoppers switching to cheaper brands could squeeze it.', Industrials: 'Orders tend to drop when the economy slows.', 'Basic Materials': 'Its profit depends on raw material prices, which can fall quickly.', Utilities: 'Higher interest rates make its debt cost more and its dividend look less attractive.', 'Real Estate': 'Higher interest rates make its debt cost more and its buildings worth less.', 'Communication Services': 'Advertisers and subscribers can leave quickly when the economy slows.' };
  function danger(f, s, med) {
    if (f.st) return f.st.x;
    const m = (med && (med[f.sec] || med.ALL)) || {}, n = v => Math.abs(v * 100).toFixed(0) + '%';
    if (f.fund) return s.risk === 'High' ? `It swings a lot: about ${n(f.vol)} in a typical year.` : 'It falls when the market it follows falls.';
    if (f.eps !== null && f.eps <= 0) return 'It is losing money, so it may need to borrow or sell more shares.';
    if (f.eg > 2 && pos(f.pe) && f.pe < tune.dear / 5) return 'Profit has jumped so fast that it may be near a peak. If it drops back, the price could too.';
    if (s.risk === 'High') return `It swings about ${n(f.vol)} in a typical year, so sharp drops are normal for it.`;
    if (f.eg !== null && f.eg < -.1) return `Profit per share fell ${n(f.eg)} from a year ago. If that goes on, the price could follow.`;
    if (f.rg !== null && f.rg <= -.005) return `Sales are ${n(f.rg) === '0%' ? 'slightly' : n(f.rg)} lower than a year ago. If that goes on, profit could follow.`;
    if (s.up !== null && s.up < 0) return "It already trades above analysts' average target, so good news may be priced in.";
    if (pos(f.pe) && m.pe && f.pe / m.pe > 1.2) return 'It costs more than similar companies, so one weak quarter could hit the price hard.';
    if (f.px && f.ma200 && f.px < f.ma200 * .98) return 'The price has been falling, and it may not be done.';
    if (f.nm !== null && f.nm < .05) return 'Profits are thin, so a small rise in costs could wipe them out.';
    return TYPICAL[f.sec] || 'A weak market would likely pull it down too.';
  }
  // ---- a company that has been studied (scan/studies) is judged by its study. st: { g: [business, results, safety, how sure], c: the price in a bad, middle and good case, v: the view, x: the main risk }
  // The same yardstick for every company: 30% business, 20% results, 35% price, 15% safety. Only the price part moves between studies.
  const STEPS = { study: [35, 45, 66, 78], rules: [32, 42, 60, 70] };
  function judged(f) {
    const [business, results, safety, sure] = f.st.g, [bad, middle, good] = f.st.c, gain = (bad + 2 * middle + good) / 4 / f.px - 1, left = real(gain), price = line(left, -.2, .4);
    const total = Math.round(3 * business + 2 * results + .35 * price + 1.5 * safety), [weak, hold, buy, strong] = STEPS.study;
    let rating = total >= strong && left >= .15 ? 'Strong buy' : total >= buy && left >= .08 ? 'Buy' : total >= hold ? 'Hold' : total >= weak ? 'Reduce' : 'Sell', note = null;
    if (total >= buy && left < .08) note = 'It is a good company, but the price leaves too little to gain.';
    if (safety <= 2 && total >= buy && left >= .08) { rating = 'Hold'; note = 'It would score as a buy, but a serious problem is still open.'; }
    else if (sure < 2 && total >= buy && left >= .08) { rating = 'Hold'; note = 'It would score as a buy, but too little is known about it.'; }
    return { total, rating, note, study: { gain, grades: { business: business * 10, results: results * 10, price, safety: safety * 10 } } };
  }
  // What to do with a position. weight: share of the portfolio, 0 to 1, or null when unknown.
  function action(rating, weight) {
    const big = weight !== null && weight > .2, w = weight === null ? '' : Math.round(weight * 100) + '%';
    if (rating === 'Sell') return { act: 'Sell', why: 'Weak on most measures.' };
    if (rating === 'Reduce') return { act: 'Trim', why: 'More against it than for it.' };
    if (rating === 'Strong buy' || rating === 'Buy') return big ? { act: 'Hold', why: `Rated ${rating.toLowerCase()}, but already ${w} of your portfolio.` } : { act: 'Buy more', why: 'Scores well and there is room for more.' };
    if (rating === 'Hold') return weight !== null && weight > .25 ? { act: 'Trim', why: `Fine to own, but ${w} of your portfolio is a lot in one stock.` } : { act: 'Hold', why: 'No strong reason to buy or sell.' };
    if (rating === 'Downtrend') return { act: 'Review', why: 'This fund is in a downtrend.' };
    if (rating === 'Uptrend' || rating === 'Sideways') return { act: 'Hold', why: `Price trend only: ${rating.toLowerCase()}.` };
    return { act: 'Review', why: 'Not enough data to rate it.' };
  }
  // Facts plus a year of weekly closes, oldest first, for the small charts
  const pack = (f, bars) => ({ ...f, h: (bars || []).slice(0, 53).map(b => Number(b[1].toPrecision(5))).reverse() });
  return { RULES, use, pack, facts, medians, score, reasons, danger, action, closeAgo, WEIGHTS, STEPS, num };
})();
if (typeof module === 'object') module.exports = Engine;
