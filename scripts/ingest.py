"""ingest.py v0.2: parse persisted NSE MCP get_index_history outputs into data/<slug>.csv.
Every figure comes from the NSE India MCP (Bhavcopy) tool output files; nothing is estimated.
Usage: python ingest.py <raw_dir> [<raw_dir> ...]
Rows are merged by date (later files win), so daily fetches simply extend the history."""
import json, sys, os, glob, csv, re
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
def slug(name): return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
def parse(path):
    try:
        d = json.load(open(path))
        t = d[0]["text"] if isinstance(d, list) else d
        j = json.loads(t) if isinstance(t, str) else t
        if "data" in j and "index" in j: return j
    except Exception:
        return None
def main(dirs):
    os.makedirs(DATA, exist_ok=True)
    series = {}
    files = []
    for d in dirs: files += glob.glob(os.path.join(d, "*.json"))
    for f in sorted(files, key=os.path.getmtime):
        j = parse(f)
        if not j: continue
        s = series.setdefault(j["index"], {})
        for r in j["data"]:
            s[r["date"]] = r
    # merge with existing csv
    for name, rows in series.items():
        p = os.path.join(DATA, slug(name) + ".csv")
        if os.path.exists(p):
            for r in csv.DictReader(open(p)):
                rows.setdefault(r["date"], {k: (float(v) if v not in ("", None) and k != "date" else v) for k, v in r.items()})
        with open(p, "w", newline="") as fh:
            w = csv.writer(fh); w.writerow(["date","open","high","low","close","volume","turnover_cr","pe","pct_change"])
            for dt in sorted(rows):
                r = rows[dt]
                w.writerow([dt, r.get("open",""), r.get("high",""), r.get("low",""), r["close"], r.get("volume",""),
                            r.get("turnoverCr", r.get("turnover_cr","")), r.get("pe",""), r.get("pctChange", r.get("pct_change",""))])
        print(f"{name}: {len(rows)} rows, {min(rows)} .. {max(rows)}")
if __name__ == "__main__":
    main(sys.argv[1:] or [os.path.join(BASE, "raw", "hist")])
