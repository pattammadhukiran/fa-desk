"""
Financial Astrology Desk - key levels v0.5 (2026-12-16). NEW, provisional, display and journal only: no effect on any bias call.
For Nifty 50 and Nifty Bank, for the next day, next week and next month windows (the desk's own windows from site/site.json):
  - Classic floor pivots P, R1-R3, S1-S3 from the high, low and close of the matching look-back:
    day = last session, week = last 5 sessions, month = last 21 sessions (the desk's windows are rolling, so the look-back is too).
  - Gann Square of Nine price levels from the last close: (sqrt(close) +/- k)^2, k = 0.25 (45 deg), 0.5 (90), 1 (180), 2 (360).
  - Typical range: last close +/- ATR(14) x sqrt(trading days in the window). Recent volatility, not a forecast.
  - Gann time dates and astro trigger dates that fall inside the window.
Journal: every run saves journal/levels/<run_date>.json. When a window has closed in NSE data, the outcome records the window's
high, low and close, which levels were touched, and whether price stayed inside S1-R1, S2-R2 and the typical range.
A backtest of the same rules on stored NSE history is shown beside the forward journal.
Usage: python scripts/levels.py <run_date>   (after build.py, before render.py)
"""
import sys, os, json, csv, glob, math, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
IDX = {"Nifty 50": "nifty_50.csv", "Nifty Bank": "nifty_bank.csv"}
LOOK = {"tomorrow": 1, "week": 5, "month": 21}
SQ = [(0.25, "45°"), (0.5, "90°"), (1, "180°"), (2, "360°")]

def load(f):
    return [{"date": r["date"], **{k: float(r[k]) for k in ("open", "high", "low", "close")}} for r in csv.DictReader(open(P("data", f)))]

def pivots(h, l, c):
    p = (h + l + c) / 3
    return {"R3": h + 2*(p - l), "R2": p + (h - l), "R1": 2*p - l, "P": p, "S1": 2*p - h, "S2": p - (h - l), "S3": l - 2*(h - p)}

def sq9(c):
    r = math.sqrt(c); out = []
    for k, lbl in SQ:
        out.append({"label": f"+{lbl}", "v": (r + k) ** 2}); out.append({"label": f"−{lbl}", "v": (r - k) ** 2})
    return sorted(out, key=lambda x: -x["v"])

def atr(rows, n=14):
    tr = [max(r["high"] - r["low"], abs(r["high"] - p["close"]), abs(r["low"] - p["close"])) for p, r in zip(rows[:-1], rows[1:])]
    return sum(tr[-n:]) / n

def levels(rows, look, ndays):
    lb = rows[-look:]; h = max(r["high"] for r in lb); l = min(r["low"] for r in lb); c = rows[-1]["close"]; a = atr(rows)
    rng = a * math.sqrt(ndays)
    return {"base_from": lb[0]["date"], "base_to": lb[-1]["date"], "high": h, "low": l, "close": c, "atr14": a,
            "pivots": pivots(h, l, c), "sq9": sq9(c), "range": [c - rng, c + rng]}

def outcome(L, win):
    hi = max(r["high"] for r in win); lo = min(r["low"] for r in win); cl = win[-1]["close"]; pv = L["pivots"]
    touched = [k for k, v in pv.items() if lo <= v <= hi] + [s["label"] for s in L["sq9"] if lo <= s["v"] <= hi]
    inside = lambda a, b: lo >= a and hi <= b
    up = [k for k in ("R1", "R2", "R3") if hi >= pv[k]]; dn = [k for k in ("S1", "S2", "S3") if lo <= pv[k]]
    parts = [f"High {hi:,.0f}" + (f" went through {up[-1]}" if up else " stayed below R1"),
             f"low {lo:,.0f}" + (f" went through {dn[-1]}" if dn else " held above S1"),
             f"closed {cl:,.0f}, {'above' if cl >= pv['P'] else 'below'} the pivot"]
    return {"high": hi, "low": lo, "close": cl, "days": len(win), "touched": touched,
            "in_r1s1": inside(pv["S1"], pv["R1"]), "in_r2s2": inside(pv["S2"], pv["R2"]), "in_range": inside(*L["range"]),
            "touched_p": lo <= pv["P"] <= hi, "close_above_p": cl >= pv["P"], "sq45": any(s["label"] in ("+45°", "−45°") and lo <= s["v"] <= hi for s in L["sq9"]),
            "text": "; ".join(parts) + "."}

def stats(outs):
    n = len(outs)
    f = lambda k: round(100 * sum(1 for o in outs if o[k]) / n) if n else None
    return {"n": n, "in_r1s1": f("in_r1s1"), "in_r2s2": f("in_r2s2"), "in_range": f("in_range"), "touched_p": f("touched_p"),
            "sq45": f("sq45"), "close_above_p": f("close_above_p")}

def backtest(rows, look):
    outs = []; step = look
    for i in range(max(look, 15), len(rows) - look + 1, step):
        L = levels(rows[:i], look, look); outs.append(outcome(L, rows[i:i + look]))
    return stats(outs)

def main():
    run = sys.argv[1]
    s = json.load(open(P("site", "site.json"))); HZ = s["horizons"]; data_date = s["meta"]["data_date"]
    hol = set(json.load(open(P("config", "holidays.json")))["holidays"]) if os.path.exists(P("config", "holidays.json")) else set()
    def tdays(a, b):
        d = dt.date.fromisoformat(a); e = dt.date.fromisoformat(b); n = 0
        while d <= e:
            n += d.weekday() < 5 and d.isoformat() not in hol; d += dt.timedelta(days=1)
        return max(n, 1)
    data = {n: [r for r in load(f) if r["date"] <= data_date] for n, f in IDX.items()}
    imp = s.get("extra", {}).get("impacts", [])
    cur = {}
    for n, rows in data.items():
        cur[n] = {}
        for h, look in LOOK.items():
            w = HZ[h]; L = levels(rows, look, tdays(w["from"], w["to"]))
            L.update({"from": w["from"], "to": w["to"], "label": w["label"]})
            L["gann_dates"] = [g for g in s["gann"] if g["name"] == n and w["from"] <= g["date"] <= w["to"]]
            key = "nifty_delta" if n == "Nifty 50" else "bank_delta"
            L["triggers"] = [{"date": e["date"], "text": e["text"], "delta": e[key]} for e in imp
                             if w["from"] <= e["date"] <= w["to"] and (e.get(key) or e["kind"] == "eclipse")][:6]
            cur[n][h] = L
    json.dump({"run": run, "data_date": data_date, "levels": cur}, open(P("journal", "levels", run + ".json"), "w"), indent=0)
    # resolve every saved record whose window has closed in the data
    hist = []
    for f in sorted(glob.glob(P("journal", "levels", "*.json"))):
        rec = json.load(open(f))
        for n, hs in rec["levels"].items():
            for h, L in hs.items():
                item = {"run": rec["run"], "name": n, "h": h, "from": L["from"], "to": L["to"], "P": L["pivots"]["P"]}
                if L["to"] <= data_date:
                    win = [r for r in data[n] if L["from"] <= r["date"] <= L["to"]]
                    if win: item["outcome"] = outcome(L, win)
                hist.append(item)
    fwd = {n: {h: stats([x["outcome"] for x in hist if x["name"] == n and x["h"] == h and "outcome" in x]) for h in LOOK} for n in IDX}
    bt = {n: {h: backtest(data[n], look) for h, look in LOOK.items()} for n in IDX}
    json.dump({"run": run, "data_date": data_date, "current": cur, "history": [x for x in hist if "outcome" in x][-60:],
               "forward": fwd, "backtest": bt, "bt_from": data["Nifty 50"][0]["date"]}, open(P("data", "levels.json"), "w"), indent=0)
    # brief lines
    bl = []
    for n in IDX:
        L = cur[n]["tomorrow"]; pv = L["pivots"]
        bl.append(f'{n} next day: pivot {pv["P"]:,.0f}, R1 {pv["R1"]:,.0f}, S1 {pv["S1"]:,.0f}, typical range {L["range"][0]:,.0f} to {L["range"][1]:,.0f}')
    done = [x for x in hist if "outcome" in x and x["to"] == data_date]
    for x in done: bl.append(f'{x["name"]} {x["h"]} levels from {x["run"]}: {x["outcome"]["text"]}')
    bf = P("site", "brief.txt")
    if os.path.exists(bf): open(bf, "a").write("\n".join(bl) + "\n")
    print("\n".join(bl))
    print("backtest", json.dumps(bt))

if __name__ == "__main__": main()
