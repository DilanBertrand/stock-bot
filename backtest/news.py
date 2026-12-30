"""How the news wrote about each company, day by day, from GDELT's free archive. `probe` tries three companies first."""
import gzip, json, re, sys, time, urllib.error, urllib.parse, urllib.request

def ask(query, mode, start, end):
    url = "https://api.gdeltproject.org/api/v2/doc/doc?" + urllib.parse.urlencode({"query": query, "mode": mode, "format": "json", "startdatetime": start, "enddatetime": end})
    for wait in (6, 20, 60):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "stock-bot-scan/1.0"}), timeout=90) as a:
                text = a.read().decode("utf-8", "replace")
            return json.loads(text)
        except Exception as e:
            last = f"{type(e).__name__} {str(e)[:80]} {locals().get('text', '')[:120]!r}"
    return last

if sys.argv[1] == "probe":
    for q in ('"Apple" (shares OR earnings) sourcelang:english', '"Micron Technology" sourcelang:english', '"Nucor" sourcelang:english'):
        for mode in ("timelinetone", "timelinevolraw"):
            t = time.time(); r = ask(q, mode, "20150301000000", "20261201000000")
            d = r["timeline"][0]["data"] if isinstance(r, dict) and r.get("timeline") else r
            print(q, mode, round(time.time() - t), "s", (len(d), d[:2], d[-1:]) if isinstance(d, list) else d, flush=True)
