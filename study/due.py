"""Which studies need writing again: python study/due.py us|tr [how many]. Reads the live figures. The most urgent come first."""
import json, sys, urllib.request
from datetime import date
from pathlib import Path
market = sys.argv[1]; most = int(sys.argv[2]) if len(sys.argv) > 2 else 60
rows = json.load(urllib.request.urlopen(f"https://dilanbertrand.github.io/stock-bot/{'tr/' if market == 'tr' else ''}data.json"))["rows"]
done = json.loads(Path(f"scan/studies/{market}.json").read_text())
order = Path("study/order-tr.txt" if market == "tr" else "study/order.txt").read_text().split()
place = {t: i for i, t in enumerate(order)}
due = []
for r in rows:
    t = r["t"]
    if r.get("fund") or t == "ANT": continue
    s = done.get(t)
    if not s: due.append((0, place.get(t, 999), t, "not studied")); continue
    age = (date.today() - date.fromisoformat(s["d"])).days
    read = s["f"].get("m") or s["f"].get("q") or s["d"]          # the newest quarter known when it was written
    if age >= 14 and s["f"].get("q") and not s["f"].get("a"): read = s["f"]["q"]          # its figures sometimes reach Yahoo days later: then read them once more
    moved = r["px"] / s["px"] - 1 if r.get("px") and s.get("px") else 0
    if r.get("q") and (date.fromisoformat(r["q"]) - date.fromisoformat(read)).days > 20: due.append((1, place.get(t, 999), t, f"new results, quarter to {r['q']}"))
    elif abs(moved) > .25: due.append((2, place.get(t, 999), t, f"price moved {moved:+.0%}"))
    elif age > 120: due.append((3, place.get(t, 999), t, f"{age} days old"))
due.sort()
print(len(due), "due")
for _, _, t, why in due[:most]: print(t, why)
print("ask:", market, ",".join(d[2] for d in due[:most]))
