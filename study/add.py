"""Checks a batch of studies and files it: python study/add.py us batch.txt [YYYY-MM-DD]. Any problem stops that company, never silently.
@TICKER b9 r8 s7 k3 e20x17 e24.3x23 e24.3x30     grades, then the bad, middle and good case (e profit, s sales, b book value, c cash earned, a share, times a multiple)
V the view    W what it does    G its own forecast    N y1 what happened (y Yahoo, g Google, s the results release)    X Risk: why    U what makes it better    D what makes it worse"""
import glob, json, re, sys
from datetime import datetime, timezone
from pathlib import Path
market, batch = sys.argv[1], sys.argv[2]
TR = market == "tr"
d = {}
for f in glob.glob(f"study/out/{market}-*.json"): d.update(json.load(open(f)))
home = Path(f"scan/studies/{market}.json"); home.parent.mkdir(exist_ok=True)
done = json.loads(home.read_text()) if home.exists() else {}


def known(x):
    """Every number in the material, in the ways a sentence may write it"""
    out, text = set(), []
    def put(v):
        for k in (1, 1e3, 1e6, 1e9, 1e12, .01):
            a = abs(v) / k
            for digits in (0, 1, 2): out.add(round(a, digits))
    def walk(v):
        if isinstance(v, bool) or v is None: return
        if isinstance(v, (int, float)): put(v)
        elif isinstance(v, str): text.append(v)
        elif isinstance(v, dict): [walk(a) for a in v.values()]
        elif isinstance(v, list): [walk(a) for a in v]
    walk({k: v for k, v in x.items() if k not in ("t",)})
    q = list(x.get("q", {}).values()); cq = list(x.get("cq", {}).values()); y = list(x.get("y", {}).values())
    for a, b in ([(q[0], q[4])] if len(q) > 4 else []) + ([(cq[0], cq[4])] if len(cq) > 4 else []) + list(zip(y, y[1:])):
        for m, n in zip(a, b):
            if m is not None and n: put(m / n - 1); put(m / n)
    i, px = x["i"], x["i"]["currentPrice"]
    for a in ("fiftyTwoWeekHigh", "fiftyTwoWeekLow", "targetMeanPrice"):
        if i[a] and px: put(px / i[a] - 1); put(i[a] / px - 1)
    if i["totalDebt"] and i["ebitda"]: put(i["totalDebt"] / i["ebitda"])
    if i["totalDebt"] and i["totalCash"]: put(i["totalDebt"] - i["totalCash"])
    for k in ("0y", "+1y"):
        e = x.get("est", {}).get(k)
        if e and e[0]: put(px / e[0])
    e = x.get("est", {}); 
    if e.get("0y") and e.get("+1y") and e["0y"][0] and e["+1y"][0]: put(e["+1y"][0] / e["0y"][0] - 1)
    for s in text:
        for m in re.findall(r"\d[\d,.]*", s):
            m = m.rstrip(".,")
            for form in {m.replace(",", ""), m.replace(".", "").replace(",", ".")}:
                try: put(float(form))
                except ValueError: pass
    return out


def numbers(s):
    for m in re.findall(r"(?<![A-Za-z\d-])\d[\d,.]*", s):
        m = m.rstrip(".,"); m = m.replace(".", "").replace(",", ".") if TR else m.replace(",", "")
        yield float(m)


items, bad = [], 0
for line in Path(batch).read_text().splitlines():
    if line.startswith("@"): items.append([line[1:].split(), []])
    elif line.strip(): items[-1][1].append((line[0], line[2:].strip()))
for head, body in items:
    t, wrong = head[0], []
    x = d.get(t)
    if not x: print(t, "no material"); bad += 1; continue
    g = {m[0]: float(m[1:]) for m in head[1:] if m[0] in "brsk" and "x" not in m}
    cases = [[m[0], *map(float, m[1:].split("x"))] for m in head[1:] if "x" in m]
    px = x["i"]["currentPrice"]
    values = [round(a * b, 4) for _, a, b in cases]
    if set(g) != set("brsk") or not all(0 <= v <= 10 for v in g.values()): wrong.append("grades")
    if len(cases) != 3 or not values[0] < values[1] < values[2]: wrong.append(f"cases {values}")
    elif not .05 < values[0] / px < 1.1 or not .4 < values[1] / px < 2 or not .8 < values[2] / px < 4: wrong.append(f"cases {values} against {px}")
    one, seen = {k: [v for c, v in body if c == k] for k in "VWGNXUD"}, known(x)
    for k in "VWXUD":
        if not one[k]: wrong.append(f"no {k}")
    news = []
    for n in one["N"]:
        ref, text = n.split(" ", 1)
        if ref == "s": src = [x["sec"]["day"], "", "SEC", x["sec"]["url"]] if x.get("sec", {}).get("url") else None
        else:
            l = x.get({"y": "yn", "g": "gn"}[ref[0]], []); src = l[int(ref[1:])] if int(ref[1:]) < len(l) else None
        if not src: wrong.append(f"news {ref}"); continue
        news.append([src[0], text, src[2], src[3].split("?utm")[0].split("&utm")[0]])
    if not news and g.get("k", 0) > 1: wrong.append("no news but not marked thin")
    for c, text in body:
        if re.search("[\u2013\u2014]|->", text): wrong.append(f"dash: {text[:50]}")
        free = {round(v, 2) for v in values} | {round(v) for v in values} | {abs(a[k]) for a in cases for k in (1, 2)}
        for v in numbers(text):
            if v <= 12 and v == int(v) or 2020 <= v <= 2045 or v in seen or v in free: continue
            wrong.append(f"number {v:g} is not in the material: {text[:70]}")
    if wrong: bad += 1; print(t, "NOT FILED:", "; ".join(wrong)); continue
    q, cq, i, sec = list(x.get("q", {}).items()), x.get("cq", {}), x["i"], x.get("sec") or {}
    ago = q[4][1] if len(q) > 4 else [None] * 5
    f = {"q": q[0][0], "cur": i["financialCurrency"], "s": q[0][1][0], "s0": ago[0], "p": q[0][1][3], "p0": ago[3], "c": (cq.get(q[0][0]) or [None])[0], "day": sec.get("day"), "u": sec.get("url")} if q else {}
    m = i.get("mostRecentQuarter")
    if m: f["m"] = datetime.fromtimestamp(m, timezone.utc).date().isoformat() if isinstance(m, (int, float)) else str(m)[:10]   # the newest quarter known on the day of writing
    if done.get(t, {}).get("f", {}).get("m") == f.get("m") and f.get("m"): f["a"] = 1   # read again and still no newer figures: due.py stops asking
    done[t] = {"d": sys.argv[3] if len(sys.argv) > 3 else x["at"], "px": px, "g": [g["b"], g["r"], g["s"], int(g["k"])], "c": cases, "v": one["V"][0], "w": one["W"][0], "h": (one["G"] or [None])[0], "n": sorted(news, reverse=True), "x": [a.split(": ", 1) for a in one["X"]], "up": one["U"][0], "dn": one["D"][0], "f": f}
home.write_text("{\n" + ",\n".join(f"{json.dumps(t)}:{json.dumps(done[t], ensure_ascii=False, separators=(',', ':'))}" for t in sorted(done)) + "\n}\n")
print(len(items) - bad, "filed,", bad, "not,", len(done), "in all")
line = lambda v, a, b: max(0, min(100, (v - a) / (b - a) * 100))
for head, _ in items:
    if head[0] in done:
        s = done[head[0]]; b, r, sf, k = s["g"]; v = [a * m for _, a, m in s["c"]]; u = (v[0] + 2 * v[1] + v[2]) / 4 / s["px"] - 1
        ru = (1 + u) / 1.3008 - 1 if TR else u
        tot = 3 * b + 2 * r + .35 * line(ru, -.2, .4) + 1.5 * sf
        w = "Strong buy" if tot >= 78 and ru >= .15 else "Buy" if tot >= 66 and ru >= .08 else "Hold" if tot >= 45 else "Reduce" if tot >= 35 else "Sell"
        if (sf <= 2 or k < 2) and w in ("Buy", "Strong buy"): w = "Hold*"
        print(f"{head[0]:6} {tot:3.0f} {w:10} gain {u:+.0%}  {[round(a) if a > 20 else round(a, 1) for a in v]} px {s['px']}")
