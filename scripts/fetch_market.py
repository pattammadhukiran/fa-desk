"""
Dalal Panchang - fetch_market.py v0.9 (2026-12-16). Market tab sources (the Dariya features), all official NSE end-of-day data,
fetched on GitHub. Nothing is estimated: a file that is missing leaves its day blank.
  - FII/DII cash: www.nseindia.in/api/fiidiiTradeReact (NSE's daily FII/DII report, latest session only, no cookies needed
    from GitHub; nseindia.com refuses the runner and redirects the API to nseindia.in). Each run appends the session it
    returns to data/market/fii_dii_cash.json, so history builds up day by day. Rows in data/market/fii_dii_backfill.csv
    (date,category,buy,sell,net; category FII/FPI or DII) are merged in for days NSE no longer serves.
  - Participant-wise OI: nsearchives .../content/nsccl/fao_participant_oi_DDMMYYYY.csv. Backfilled about 6 months once,
    topped up each evening, into data/market/participant_oi.json (contracts).
  - F&O bhavcopy (UDiFF zip): nsearchives .../content/fo/BhavCopy_NSE_FO_0_0_0_YYYYMMDD_F_0000.csv.zip. Nifty and Bank Nifty
    options (IDO) and futures (IDF). The newest session's chain is kept in data/market/fo/<date>.csv (Nifty and Bank Nifty
    rows only, last 30 sessions) for the options summary history.
    v1.4: the same download also fills data/market/fo_stk/<date>.csv.gz (other underlyings, nearest 2 expiries) for oi_monitor.py.
  - Nifty 500 index history (for relative strength), from the index bhavcopy, through fetch_nse.backfill.
Never retries round a refusal: a 403 is recorded and the field stays missing.
Usage: python scripts/fetch_market.py YYYY-MM-DD
"""
import sys, os, io, csv, gzip, json, zipfile, time, datetime as dt, http.client, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(__file__))
from fetch_nse import UA as UAH, upsert, backfill
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
MD = P("data", "market"); os.makedirs(os.path.join(MD, "fo"), exist_ok=True); os.makedirs(os.path.join(MD, "fo_stk"), exist_ok=True)
UA = UAH["User-Agent"]

def hol():
    return set(json.load(open(P("config", "holidays.json")))["holidays"])

def sessions(end, n):
    h, d, out = hol(), end, []
    while len(out) < n:
        if d.weekday() < 5 and d.isoformat() not in h: out.append(d)
        d -= dt.timedelta(days=1)
    return out

def raw(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UAH), timeout=40) as r: return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        raise

def jload(f, d=None):
    return json.load(open(f)) if os.path.exists(f) else d

def jsave(f, o):
    json.dump(o, open(f, "w"), indent=0, sort_keys=True)

# ---------------------------------------------------------------- FII/DII cash
def fii_dii():
    f = os.path.join(MD, "fii_dii_cash.json"); db = jload(f, {"days": {}, "log": []})
    try:
        c = http.client.HTTPSConnection("www.nseindia.in", timeout=30)
        c.request("GET", "/api/fiidiiTradeReact", headers={"User-Agent": UA, "Accept": "application/json, text/plain, */*",
                  "Accept-Language": "en-US,en;q=0.9", "Referer": "https://www.nseindia.in/reports/fii-dii"})
        r = c.getresponse(); body = r.read()
        if r.status != 200: raise RuntimeError(f"NSE answered HTTP {r.status}")
        rows = json.loads(body)
        day = {}
        for x in rows:
            k = "FII" if x["category"].upper().startswith("FII") else "DII" if x["category"].upper().startswith("DII") else None
            if not k: continue
            d = dt.datetime.strptime(x["date"], "%d-%b-%Y").date().isoformat()
            day.setdefault(d, {})[k] = {"buy": float(x["buyValue"]), "sell": float(x["sellValue"]), "net": float(x["netValue"])}
        now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for d, v in day.items():
            if "FII" in v and "DII" in v:
                db["days"][d] = {**v, "source": "NSE FII/DII report (nseindia.in)", "status": "provisional", "fetched": now}
        db["log"] = (db.get("log", []) + [f"{now} ok {sorted(day)}"])[-30:]
        print("FII/DII cash:", {d: (v["FII"]["net"], v["DII"]["net"]) for d, v in day.items() if "FII" in v and "DII" in v})
    except Exception as e:
        db["log"] = (db.get("log", []) + [f"{dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} failed: {e}"])[-30:]
        print("FII/DII cash unavailable:", e)
    jsave(f, db)

# ---------------------------------------------------------------- participant OI
POI = ["Future Index Long", "Future Index Short", "Future Stock Long", "Future Stock Short", "Option Index Call Long",
       "Option Index Put Long", "Option Index Call Short", "Option Index Put Short", "Option Stock Call Long", "Option Stock Put Long",
       "Option Stock Call Short", "Option Stock Put Short", "Total Long Contracts", "Total Short Contracts"]

def participant_oi(d, n_back=130):
    f = os.path.join(MD, "participant_oi.json"); db = jload(f, {"days": {}, "missing": []})
    want = sessions(d, n_back)
    todo = [x for x in want if x.isoformat() not in db["days"] and x.isoformat() not in db["missing"]]
    for x in todo:
        try: b = raw(f"https://nsearchives.nseindia.com/content/nsccl/fao_participant_oi_{x:%d%m%Y}.csv")
        except Exception as e: print("participant OI", x, e); continue
        if b is None:
            if (d - x).days > 4: db["missing"].append(x.isoformat())
            continue
        lines = b.decode("utf-8", "replace").splitlines()
        hi = next(i for i, l in enumerate(lines) if l.lower().startswith("client type"))
        day = {}
        for r in csv.reader(lines[hi + 1:]):
            if len(r) < 15 or not r[0].strip(): continue
            day[r[0].strip()] = {POI[i]: float(r[i + 1].strip() or 0) for i in range(14)}
        if "FII" in day: db["days"][x.isoformat()] = day
        time.sleep(0.25)
    jsave(f, db); print("participant OI days:", len(db["days"]), "new", len(todo))

# ---------------------------------------------------------------- F&O bhavcopy
FOCOLS = ["TckrSymb", "FinInstrmTp", "XpryDt", "StrkPric", "OptnTp", "ClsPric", "SttlmPric", "UndrlygPric", "OpnIntrst",
          "ChngInOpnIntrst", "TtlTradgVol", "NewBrdLotQty", "PrvsClsgPric"]

def fo_day(x):
    """v1.4: one download fills both stores. fo/<date>.csv: NIFTY and BANKNIFTY, all expiries (option chain, regime).
    fo_stk/<date>.csv.gz: every other option underlying (F&O stocks, FINNIFTY, MIDCPNIFTY), its nearest 2 expiries after the
    session, rows with OI, OI change or volume only (OI monitor)."""
    out = os.path.join(MD, "fo", x.isoformat() + ".csv")
    out2 = os.path.join(MD, "fo_stk", x.isoformat() + ".csv.gz")
    if os.path.exists(out) and os.path.exists(out2): return True
    b = raw(f"https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{x:%Y%m%d}_F_0000.csv.zip")
    if b is None: return False
    z = zipfile.ZipFile(io.BytesIO(b)); t = z.read(z.namelist()[0]).decode("utf-8", "replace")
    allr = list(csv.DictReader(io.StringIO(t)))
    if not os.path.exists(out):
        rows = [r for r in allr if r.get("TckrSymb") in ("NIFTY", "BANKNIFTY") and r.get("FinInstrmTp") in ("IDO", "IDF")]
        with open(out, "w", newline="") as fh:
            w = csv.writer(fh); w.writerow(FOCOLS); [w.writerow([r.get(c, "") for c in FOCOLS]) for r in rows]
    if not os.path.exists(out2):
        opt = [r for r in allr if r.get("FinInstrmTp") in ("STO", "IDO") and r.get("TckrSymb") not in ("NIFTY", "BANKNIFTY")
               and (r.get("XpryDt") or "") > x.isoformat()]
        near = {}
        for r in opt: near.setdefault(r["TckrSymb"], set()).add(r["XpryDt"])
        near = {k: set(sorted(v)[:2]) for k, v in near.items()}
        def live(r):
            return any(float(r.get(c) or 0) != 0 for c in ("OpnIntrst", "ChngInOpnIntrst", "TtlTradgVol"))
        rows = [r for r in opt if r["XpryDt"] in near[r["TckrSymb"]] and live(r)]
        if not rows: raise RuntimeError(f"F&O file for {x} has no stock options")
        tmp = out2 + ".tmp"
        with gzip.open(tmp, "wt", newline="") as fh:
            w = csv.writer(fh); w.writerow(FOCOLS); [w.writerow([r.get(c, "") for c in FOCOLS]) for r in rows]
        os.replace(tmp, out2)
    return True

def fo(d, n_back=25):
    got = 0
    for x in sessions(d, n_back):
        try: got += fo_day(x)
        except Exception as e: print("F&O", x, e)
        time.sleep(0.25)
    for sub in ("fo", "fo_stk"):
        files = sorted(f for f in os.listdir(os.path.join(MD, sub)) if not f.endswith(".tmp"))
        for old in files[:-30]: os.remove(os.path.join(MD, sub, old))
    print("F&O sessions on file:", len(os.listdir(os.path.join(MD, "fo"))), "index,", len(os.listdir(os.path.join(MD, "fo_stk"))), "stock")

def main():
    d = dt.date.fromisoformat(sys.argv[1])
    fii_dii()
    participant_oi(d)
    fo(d)
    if not os.path.exists(P("data", "nifty_500.csv")) or sum(1 for _ in open(P("data", "nifty_500.csv"))) < 300:
        backfill(d + dt.timedelta(days=1), ["nifty_500"], 760)

if __name__ == "__main__": main()
