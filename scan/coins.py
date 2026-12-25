"""Crypto: a year of weekly prices, what each coin is worth in total, and its logo. Prices of the moment come straight to the
phone from Binance, day and night, so this only has to run now and then. Writes work/coins.json."""
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.argv = sys.argv[:1]  # scan.py reads the market from the command line
from scan import WORK, circle, icon_at

COINS = json.loads((Path(__file__).parent / "coins.json").read_text())
PATH, LOGOS = WORK / "coins.json", WORK / "coin-logos"


def ask(url):
    request = urllib.request.Request(url, headers={"User-Agent": "stock-bot-scan/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as r:
        return json.loads(r.read())


def short(v):
    return float(f"{float(v):.5g}")


def day(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d")


def weeks(pair):
    """Every week since the coin was listed, oldest first: [start, close]. And the worst fall between two of them."""
    try:
        got = ask(f"https://data-api.binance.vision/api/v3/klines?symbol={pair}&interval=1w&limit=1000")
    except Exception as error:
        print(f"{pair}: {type(error).__name__} {str(error)[:80]}")
        return None
    line, top, worst = [[day(k[0]), short(k[4])] for k in got], None, [0, "", ""]
    for at, price in line:
        if not top or price > top[1]:
            top = [at, price]
        if 1 - price / top[1] > worst[0]:
            worst = [round(1 - price / top[1], 4), top[0], at]
    return line, worst


def main():
    WORK.mkdir(exist_ok=True)
    old = json.loads(PATH.read_text()) if PATH.exists() else {}
    if time.time() * 1000 - old.get("at", 0) < 50 * 60e3:
        return print("coins: less than an hour old, kept")
    coins = old.get("coins", {})
    with ThreadPoolExecutor(6) as pool:
        lines = dict(zip([*COINS, "USDT"], pool.map(weeks, [*(f"{t}USDT" for t in COINS), "USDTTRY"])))
    for t, got in lines.items():
        if t != "USDT" and got and got[0]:
            line, worst = got
            coins.setdefault(t, {}).update({"h": [p for _, p in line[-53:]], "end": line[-1][0], "first": line[0][0], "fall": worst})
    if lines["USDT"]:
        old["lira"] = [[at, p] for at, p in lines["USDT"][0][-53:]]
    try:
        ids = {v[0]: t for t, v in COINS.items()}
        found = ask("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&per_page=250&ids=" + ",".join(ids))
        LOGOS.mkdir(exist_ok=True)
        for c in found:
            t = ids[c["id"]]
            coins.setdefault(t, {}).update({"cap": c["market_cap"], "rank": c["market_cap_rank"], "sup": c["circulating_supply"], "max": c["max_supply"],
                                            "ath": [c["ath"], (c["ath_date"] or "")[:10]]})
            if not (LOGOS / f"c-{t}.png").exists():
                icon = icon_at(c["image"])
                if icon:
                    circle(icon, LOGOS / f"c-{t}.png")
        print(f"coin figures: {len(found)} of {len(COINS)}, missing {[t for i, t in ids.items() if i not in {c['id'] for c in found}]}")
    except Exception as error:
        print(f"coin figures: {type(error).__name__} {str(error)[:100]}")
    old.update({"at": int(time.time() * 1000), "coins": {t: v for t, v in coins.items() if t in COINS}})
    PATH.write_text(json.dumps(old, separators=(",", ":")))
    print(f"coins: {sum(bool(v) for t, v in lines.items() if t in COINS)} of {len(COINS)} with prices, {len(list(LOGOS.glob('*.png')) if LOGOS.exists() else [])} logos")


if __name__ == "__main__":
    main()
