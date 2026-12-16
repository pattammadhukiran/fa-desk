"""
DaamDasha - stockdata.py v0.7 (2026-12-16). Stock board for every stock in the NSE constituent lists (config/constituents.json).
Prices: NSE's official equity bhavcopy (sec_bhavdata_full_DDMMYYYY.csv), one file per trading day, kept filtered to tracked
symbols in raw/eq/<date>.csv (last 400 days). Split and bonus adjustment: when NSE's PREV_CLOSE on a day differs from the
previous day's close by more than 2 %, earlier prices are scaled by PREV_CLOSE / previous close (volume the other way).
Each stock gets the existing price score P (scripts/price.py, unchanged) for the week and month horizons, display only:
a stock takes its sector's astro call; it has no chart of its own. Nothing is estimated: a missing value stays blank.
Usage: python scripts/stockdata.py YYYY-MM-DD [--backfill]
"""
import sys, os, csv, io, json, math, time, glob, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
import price
from fetch_nse import get, num
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
COLS = ["symbol", "series", "prev_close", "open", "high", "low", "close", "qty", "turnover_lacs", "deliv_per"]
SRC = {"symbol": "SYMBOL", "series": "SERIES", "prev_close": "PREV_CLOSE", "open": "OPEN_PRICE", "high": "HIGH_PRICE", "low": "LOW_PRICE",
       "close": "CLOSE_PRICE", "qty": "TTL_TRD_QNTY", "turnover_lacs": "TURNOVER_LACS", "deliv_per": "DELIV_PER"}

def hol():
    return set(json.load(open(P("config", "holidays.json")))["holidays"])

def save_day(d, syms):
    f = P("raw", "eq", d.isoformat() + ".csv")
    if os.path.exists(f): return True
    t = get(f"https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{d:%d%m%Y}.csv")
    if t is None: return False
    out = {}
    for r in csv.DictReader(io.StringIO(t)):
        r = {(k or "").strip(): (v or "").strip() for k, v in r.items()}
        s = r.get("SYMBOL")
        if s in syms and r.get("SERIES") in ("EQ", "BE", "BZ") and s not in out:
            out[s] = [r.get(SRC[c], "") for c in COLS]
    os.makedirs(P("raw", "eq"), exist_ok=True)
    with open(f, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(COLS); [w.writerow(v) for v in out.values()]
    return True

def series():
    files = sorted(glob.glob(P("raw", "eq", "*.csv")))
    for f in files[:-400]: os.remove(f)
    S = {}
    for f in files[-400:]:
        d = os.path.basename(f)[:10]
        for r in csv.DictReader(open(f)):
            S.setdefault(r["symbol"], []).append({"date": d, **{k: num(r[k]) for k in COLS[2:]}, "series": r["series"]})
    return S

def adjust(rows):
    rows = [dict(r) for r in rows]
    for i in range(len(rows) - 1, 0, -1):
        pc, c0 = rows[i]["prev_close"], rows[i - 1]["close"]
        if pc == "" or c0 in ("", 0): continue
        f = pc / c0
        if abs(f - 1) > 0.02:
            for r in rows[:i]:
                for k in ("open", "high", "low", "close", "prev_close"):
                    if r[k] != "": r[k] *= f
                if r["qty"] != "": r["qty"] /= f
    return rows

def chg(c, n): return round((c[-1] / c[-1 - n] - 1) * 100, 2) if len(c) > n and c[-1 - n] else None

def main():
    d = dt.date.fromisoformat(sys.argv[1])
    con = json.load(open(P("config", "constituents.json")))
    syms = set(con["stocks"])
    if not save_day(d, syms): print("equity file not available for", d); sys.exit(3)
    have = len(glob.glob(P("raw", "eq", "*.csv")))
    if "--backfill" in sys.argv or have < 230:
        H = hol(); x = d; got = 0
        while x > d - dt.timedelta(days=380):
            x -= dt.timedelta(days=1)
            if x.weekday() >= 5 or x.isoformat() in H or os.path.exists(P("raw", "eq", x.isoformat() + ".csv")): continue
            try:
                if save_day(x, syms): got += 1
            except Exception as e: print("skip", x, e)
            time.sleep(0.3)
        print("backfilled", got, "days")
    S = series()
    bench = [(r["date"], r["close"]) for r in price.load(P("data", "nifty_50.csv"))]
    memb = {}
    for idx, lst in con["indices"].items():
        for s in lst: memb.setdefault(s, []).append(idx)
    out = {}; missing = []
    for s, info in con["stocks"].items():
        rows = S.get(s)
        if not rows or rows[-1]["date"] != d.isoformat(): missing.append(s); continue
        rows = adjust(rows)
        cl = [r["close"] for r in rows]
        e = {"name": info.get("name", ""), "industry": info.get("industry", ""), "idx": memb.get(s, []), "series": rows[-1]["series"],
             "close": round(cl[-1], 2), "chg": {k: chg(cl, n) for k, n in (("1D", 1), ("1W", 5), ("1M", 21), ("3M", 63), ("1Y", 250))},
             "deliv": rows[-1]["deliv_per"] or None, "bars": len(rows)}
        yr = rows[-250:]
        hs = [r["high"] for r in yr if r["high"] != ""]; ls = [r["low"] for r in yr if r["low"] != ""]
        if hs: e["hi52"], e["lo52"] = round(max(hs), 2), round(min(ls), 2)
        q = [r["qty"] for r in rows[-21:-1] if r["qty"] not in ("", 0)]
        e["vratio"] = round(rows[-1]["qty"] / (sum(q) / len(q)), 2) if q and rows[-1]["qty"] != "" else None
        if len(rows) >= 30:
            pr = [{"date": r["date"], "close": r["close"], "high": r["high"], "low": r["low"], "vol": r["qty"] or math.nan,
                   "turn": (r["turnover_lacs"] / 100) if r["turnover_lacs"] != "" else math.nan, "pe": math.nan, "pct": math.nan} for r in rows]
            a = price.analyse(pr, bench)
            e.update({"ma20": a["ma20"], "ma50": a["ma50"], "ma200": a["ma200"],
                      "week": {"P": a["horizons"]["week"]["P"], "state": a["horizons"]["week"]["state"]},
                      "month": {"P": a["horizons"]["month"]["P"], "state": a["horizons"]["month"]["state"]}})
        out[s] = e
    json.dump({"date": d.isoformat(), "source": "NSE equity bhavcopy (sec_bhavdata_full), constituents from NSE Indices lists of " + con.get("_date", ""),
               "n": len(out), "missing": missing, "stocks": out}, open(P("data", "stockboard.json"), "w"), separators=(",", ":"))
    print(f"stock board {d}: {len(out)} stocks, {len(missing)} without a price today")

if __name__ == "__main__": main()
