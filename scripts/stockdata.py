"""
Dalal Panchang - stockdata.py v0.7 (2026-12-16). Stock board for every stock in the NSE constituent lists (config/constituents.json).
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

def save_day(d, syms, merge=False):
    f = P("raw", "eq", d.isoformat() + ".csv")
    if os.path.exists(f) and not merge: return True
    t = get(f"https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{d:%d%m%Y}.csv")
    if t is None: return False
    out = {}
    for r in csv.DictReader(io.StringIO(t)):
        r = {(k or "").strip(): (v or "").strip() for k, v in r.items()}
        d1 = r.get("DATE1", "")
        if d1:  # v1.0: on a holiday NSE can serve the previous day's file under the new name; keep it only if its own date matches
            try:
                if dt.datetime.strptime(d1, "%d-%b-%Y").date() != d: print("file for", d, "is dated", d1, "- skipped"); return False
            except ValueError: pass
        s = r.get("SYMBOL")
        if s in syms and r.get("SERIES") in ("EQ", "BE", "BZ") and s not in out:
            out[s] = [r.get(SRC[c], "") for c in COLS]
    os.makedirs(P("raw", "eq"), exist_ok=True)
    if merge and os.path.exists(f):  # v1.0: add newly listed symbols to a day already on file; existing rows stay as they are
        old = list(csv.reader(open(f)))[1:]
        have = {r[0] for r in old}
        out = {**{r[0]: r for r in old}, **{k: v for k, v in out.items() if k not in have}}
    with open(f, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(COLS); [w.writerow(v) for v in out.values()]
    return True

def refill(syms):
    """v1.0: when a constituent list adds stocks Dalal Panchang has never priced, fetch their history once from the same NSE files.
    Symbols tried are kept in raw/eq_refilled.json so a stock that has no rows (suspended, renamed) is not retried every day."""
    seen = set()
    for f in glob.glob(P("raw", "eq", "*.csv")):
        seen |= {r[0] for r in list(csv.reader(open(f)))[1:]}
    st = P("raw", "eq_refilled.json"); tried = set(json.load(open(st))) if os.path.exists(st) else set()
    new = set(syms) - seen - tried
    if not new: return
    print("refilling history for", len(new), "new symbols:", sorted(new))
    n = 0
    for f in sorted(glob.glob(P("raw", "eq", "*.csv"))):
        try: n += save_day(dt.date.fromisoformat(os.path.basename(f)[:10]), new, merge=True)
        except Exception as e: print("refill skip", f, e)
        time.sleep(0.3)
    json.dump(sorted(tried | new), open(st, "w")); print("refilled", n, "days")

def series():
    files = sorted(glob.glob(P("raw", "eq", "*.csv")))
    for f in files[:-400]: os.remove(f)
    S = {}; last = None
    for f in files[-400:]:
        d = os.path.basename(f)[:10]
        body = open(f).read()
        if body == last: print("raw/eq", d, "repeats the previous file - ignored"); continue
        last = body
        for r in csv.DictReader(io.StringIO(body)):
            S.setdefault(r["symbol"], []).append({"date": d, **{k: num(r[k]) for k in COLS[2:]}, "series": r["series"]})
    return S

def gap_days(S, share=0.10):
    """v1.0: dates where more than `share` of stocks open with PREV_CLOSE off the previous file's close by >2 %.
    That pattern means a session is missing from raw/eq (a Sunday budget or Muhurat session), not a wave of splits,
    so adjust() must not scale prices on those dates."""
    n, j = {}, {}
    for rows in S.values():
        for i in range(1, len(rows)):
            d = rows[i]["date"]; n[d] = n.get(d, 0) + 1
            pc, c0 = rows[i]["prev_close"], rows[i - 1]["close"]
            if pc != "" and c0 not in ("", 0) and abs(pc / c0 - 1) > 0.02: j[d] = j.get(d, 0) + 1
    return {d for d, k in j.items() if k > share * n[d]}

def adjust(rows, gaps=()):
    rows = [dict(r) for r in rows]
    for i in range(len(rows) - 1, 0, -1):
        pc, c0 = rows[i]["prev_close"], rows[i - 1]["close"]
        if pc == "" or c0 in ("", 0) or rows[i]["date"] in gaps: continue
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
    refill(syms)
    for x in sorted(json.load(open(P("config", "holidays.json"))).get("special_sessions", {})):  # v1.0
        x = dt.date.fromisoformat(x)
        if d - dt.timedelta(days=380) < x < d and not os.path.exists(P("raw", "eq", x.isoformat() + ".csv")):
            try: print("special session", x, "saved" if save_day(x, syms) else "not available")
            except Exception as e: print("special session", x, e)
    S = series(); G = gap_days(S)
    if G: print("missing-session days, not split-adjusted:", sorted(G))
    bench = [(r["date"], r["close"]) for r in price.load(P("data", "nifty_50.csv"))]
    memb = {}
    for idx, lst in con["indices"].items():
        for s in lst: memb.setdefault(s, []).append(idx)
    out = {}; missing = []
    for s, info in con["stocks"].items():
        rows = S.get(s)
        if not rows or rows[-1]["date"] != d.isoformat(): missing.append(s); continue
        rows = adjust(rows, G)
        cl = [r["close"] for r in rows]
        e = {"name": info.get("name", ""), "industry": info.get("industry", ""), "idx": memb.get(s, []), "series": rows[-1]["series"],
             "close": round(cl[-1], 2), "chg": {k: chg(cl, n) for k, n in (("1D", 1), ("1W", 5), ("1M", 21), ("3M", 63), ("1Y", 250))},
             "deliv": rows[-1]["deliv_per"] or None, "bars": len(rows)}
        yr = [r for r in rows if r["date"] > (d - dt.timedelta(days=365)).isoformat()]  # v1.0: calendar 52 weeks, as NSE counts it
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
