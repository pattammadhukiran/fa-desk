"""
Dalal Panchang - fetch_nse.py v0.6 (2026-12-16). Price source for the independent GitHub run, approved by Madhu on 16 Dec 2026.
Downloads NSE's official end-of-day files from nsearchives.nseindia.com (no login, no key):
  - Index bhavcopy  content/indices/ind_close_all_DDMMYYYY.csv : open, high, low, close, change %, volume,
    turnover (Rs cr) and P/E for every NSE index, India VIX included. Appended to data/<slug>.csv by date.
  - Equity bhavcopy products/content/sec_bhavdata_full_DDMMYYYY.csv : advances and declines (series EQ, BE, BZ),
    close vs previous close. Display only; if it is missing, breadth is left blank.
Writes raw/daily/<date>.json with breadth and VIX (52-week high and low from data/vix/india_vix.csv).
Nothing is estimated: a missing value stays blank.
Exit codes: 0 done, 2 holiday or weekend (nothing to do), 3 file not published yet, 4 download blocked or failed.
Usage: python scripts/fetch_nse.py YYYY-MM-DD [--backfill-vix]
"""
import sys, os, csv, io, json, re, time, datetime as dt, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept": "text/csv,text/plain,*/*", "Referer": "https://www.nseindia.com/"}
HEAD = ["date", "open", "high", "low", "close", "volume", "turnover_cr", "pe", "pct_change"]
slug = lambda n: re.sub(r"[^a-z0-9]+", "_", n.lower()).strip("_")

def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read().decode("utf-8-sig", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            last = e
        except Exception as e:
            last = e
        time.sleep(3 * (i + 1))
    raise RuntimeError(f"download failed: {url}: {last}")

def num(x):
    x = (x or "").strip().replace(",", "")
    if x in ("", "-", "NA", "N.A."): return ""
    try: return float(x)
    except ValueError: return ""

def col(row, *keys):
    for k, v in row.items():
        kk = re.sub(r"\s+", " ", (k or "").strip().lower())
        if any(kk.startswith(t) for t in keys): return v
    return ""

def index_rows(d):
    t = get(f"https://nsearchives.nseindia.com/content/indices/ind_close_all_{d:%d%m%Y}.csv")
    if t is None: return None
    out = {}
    for r in csv.DictReader(io.StringIO(t)):
        name = (col(r, "index name") or "").strip()
        if not name: continue
        out[slug(name)] = {"name": name, "date": d.isoformat(), "open": num(col(r, "open index")), "high": num(col(r, "high index")),
                           "low": num(col(r, "low index")), "close": num(col(r, "closing index")), "volume": (lambda v: int(v) if v != "" else "")(num(col(r, "volume"))),
                           "turnover_cr": num(col(r, "turnover")), "pe": num(col(r, "p/e")), "pct_change": num(col(r, "change(%)", "change (%)"))}
    return out

def upsert(path, row):
    rows = {}
    if os.path.exists(path):
        for r in csv.DictReader(open(path)): rows[r["date"]] = r
    rows[row["date"]] = {k: row.get(k, "") for k in HEAD}
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(HEAD)
        for k in sorted(rows): w.writerow([rows[k].get(h, "") for h in HEAD])

def breadth(d):
    t = get(f"https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_{d:%d%m%Y}.csv")
    if t is None: return {}
    a = dn = u = 0
    for r in csv.DictReader(io.StringIO(t)):
        r = {k.strip(): (v or "").strip() for k, v in r.items() if k}
        if r.get("SERIES") not in ("EQ", "BE", "BZ"): continue
        c, p = num(r.get("CLOSE_PRICE")), num(r.get("PREV_CLOSE"))
        if c == "" or p == "": continue
        if c > p: a += 1
        elif c < p: dn += 1
        else: u += 1
    if not a + dn: return {}
    return {"source": "NSE equity bhavcopy (series EQ, BE, BZ)", "total_stocks": a + dn + u, "advances": a, "declines": dn,
            "unchanged": u, "ad_ratio": round(a / dn, 2) if dn else None}

def holidays():
    f = P("config", "holidays.json")
    return set(json.load(open(f))["holidays"]) if os.path.exists(f) else set()

def desk_names():
    src = open(P("scripts", "engine.py")).read()
    return re.findall(r'"(Nifty [^"]+)":\{', src[src.index("SECTORS = {"):src.index("ALL = ")]) + ["Nifty 50"]

def backfill(end, slugs, days=760):
    """v0.7: load history for indices with a short or missing file (new themes) and for India VIX."""
    d = end; got = 0
    while d > end - dt.timedelta(days=days):
        d -= dt.timedelta(days=1)
        if d.weekday() >= 5: continue
        try: rows = index_rows(d)
        except Exception as e: print("skip", d, e); continue
        if not rows: continue
        for s in slugs:
            if s in rows and rows[s]["close"] != "":
                upsert(P("data", "vix", "india_vix.csv") if s == "india_vix" else P("data", s + ".csv"), rows[s])
        got += 1; time.sleep(0.3)
    print("backfilled", got, "days for", ", ".join(slugs))

def backfill_vix(end):
    d = end; got = 0
    while d > end - dt.timedelta(days=370):
        d -= dt.timedelta(days=1)
        if d.weekday() >= 5: continue
        rows = index_rows(d)
        if rows and "india_vix" in rows: upsert(P("data", "vix", "india_vix.csv"), rows["india_vix"]); got += 1
        time.sleep(0.4)
    print("VIX backfill rows", got)

def main():
    d = dt.date.fromisoformat(sys.argv[1])
    if d.weekday() >= 5 or d.isoformat() in holidays():
        print("weekend or NSE holiday", d); sys.exit(2)
    try:
        rows = index_rows(d)
    except Exception as e:
        print(e); sys.exit(4)
    if rows is None:
        print("index file not published yet for", d); sys.exit(3)
    tracked = [f[:-4] for f in os.listdir(P("data")) if f.endswith(".csv")]
    os.makedirs(P("data", "vix"), exist_ok=True)
    done, missing = [], []
    for s in tracked:
        if s in rows and rows[s]["close"] != "": upsert(P("data", s + ".csv"), rows[s]); done.append(s)
        else: missing.append(s)
    os.makedirs(P("data", "vix"), exist_ok=True)
    if "india_vix" in rows: upsert(P("data", "vix", "india_vix.csv"), rows["india_vix"])
    short = []
    bff = P("data", "backfilled.json"); done_bf = set(json.load(open(bff))) if os.path.exists(bff) else set()
    for n in desk_names():
        fp = P("data", slug(n) + ".csv")
        if slug(n) in done_bf: continue   # history already loaded once; a young index simply has a short file
        if not os.path.exists(fp) or sum(1 for _ in open(fp)) < 400:
            short.append(slug(n))   # v0.8: backfill even when today's file lacks the name (it may appear only in some files)
            if slug(n) not in rows: print("not in today's NSE index file:", n)
            if slug(n) in rows and rows[slug(n)]["close"] != "": upsert(fp, rows[slug(n)])
    vf0 = P("data", "vix", "india_vix.csv")
    if "--backfill-vix" in sys.argv or not os.path.exists(vf0) or sum(1 for _ in open(vf0)) < 200: short.append("india_vix")
    if short:
        backfill(d, short, 760 if any(s != "india_vix" for s in short) else 380)
        json.dump(sorted(done_bf | set(short)), open(bff, "w"))
    missing = [m for m in missing if m not in short]
    vix = {}
    vf = P("data", "vix", "india_vix.csv")
    if "india_vix" in rows and os.path.exists(vf):
        hist = [r for r in csv.DictReader(open(vf)) if r["date"] > (d - dt.timedelta(days=365)).isoformat() and r["close"]]
        v = rows["india_vix"]
        vix = {"source": "NSE index bhavcopy", "close": v["close"], "pct_change": v["pct_change"],
               "high_52w": max(float(r["high"] or r["close"]) for r in hist) if len(hist) > 200 else None,
               "low_52w": min(float(r["low"] or r["close"]) for r in hist) if len(hist) > 200 else None}
    try: br = breadth(d)
    except Exception as e: br = {}; print("breadth unavailable:", e)
    os.makedirs(P("raw", "daily"), exist_ok=True)
    json.dump({"date": d.isoformat(), "breadth": br, "vix": vix, "source": "nsearchives.nseindia.com end-of-day files",
               "missing": missing}, open(P("raw", "daily", d.isoformat() + ".json"), "w"), indent=1)
    print(f"{d}: updated {len(done)} indices; missing {missing or 'none'}; breadth {'ok' if br else 'blank'}; VIX {vix.get('close', 'blank')}")

if __name__ == "__main__": main()
