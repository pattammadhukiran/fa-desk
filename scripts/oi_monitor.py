"""
Dalal Panchang - oi_monitor.py v1.4 (2026-12-17), calc oi-monitor-1.0. Options OI monitor for the Market tab's Options sub-tab:
open interest skew and unusual strike accumulation. Official NSE F&O bhavcopy only (end of day), nothing estimated.

Inputs (written by fetch_market.py):
  data/market/fo/<date>.csv         NIFTY and BANKNIFTY options and futures, all expiries.
  data/market/fo_stk/<date>.csv.gz  every other option underlying (F&O stocks, FINNIFTY, MIDCPNIFTY), nearest 2 expiries.
Thresholds: config/oi_monitor.json (copied into the output so the page shows the rules in force).
Output: data/market/oi_monitor.json

Definitions (contracts = NSE OI in shares / that day's lot size):
  Expiries watched: indices the nearest 2 after the session, stocks the nearest 1 (an expiry-day chain is skipped).
  Forward F: put-call parity at the strike nearest spot, F = K + CE settle - PE settle (spot if parity can't be formed).
  PCR (all) = put OI / call OI over every strike of the expiry.
  Band PCR = the same, only strikes with |K/F - 1| <= band (near and wide bands per kind).
  Skew S = (P - C) / (P + C) in the wide band, from -1 to +1. Put-heavy if S >= label_at, Call-heavy if S <= -label_at
    (label_at 0.20 = PCR 1.5 and 0.67), else Balanced. Day and 5-session change of S for the same expiry, and a z-score of S
    against the same expiry's own prior sessions (window z_window, needs z_min_sessions); |z| >= z_flag is a skew shift.
  OI centre: OI-weighted average strike of puts and of calls within the strike range, as % from F.
  Unusual accumulation (per strike and side, within the strike range): today's OI change dOI against the same contract's
    own prior daily changes (last `window` sessions, needs `min_sessions`): robust z = (dOI - median) / scale,
    scale = max(1.4826 x MAD, scale_floor_pct % of that expiry's same-side total OI, 1 contract).
    share = dOI as % of that expiry's same-side total OI today.
    Strong: z >= z_strong and share >= share_strong_pct. Share thresholds are set per kind (index, stock): a stock
    chain has far fewer strikes, so one strike's share of the side moves more. Unusual: z >= z and share >= share_pct.
    Unwinding: z <= -z and share <= -share_pct. Short history (fewer prior sessions): only share >= no_baseline_share_pct, marked.
  No strike is flagged when that expiry's side holds fewer than min_side_oi contracts in total (thin chain).
  Steady build-up: OI rose on at least up_days of the last `sessions` sessions, OI now >= growth x OI `sessions` sessions ago
    (or the strike was new), and OI now >= share_pct % of the side's total.
OI says how many contracts are open, not who is long or short; the page reads it as positioning, not a call.
Usage: python scripts/oi_monitor.py YYYY-MM-DD
"""
import sys, os, csv, gzip, json, glob, statistics as st, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
CALC = "oi-monitor-1.1"

def f_(x):
    try: return float(x)
    except (TypeError, ValueError): return None

def read_rows(path):
    op = gzip.open(path, "rt", newline="") if path.endswith(".gz") else open(path, newline="")
    with op as fh: return list(csv.DictReader(fh))

def load_day(date):
    """{sym: {"spot", "lot", "c": {(expiry, strike, type): (oi, doi, vol, settle)}}} in contracts, options only."""
    out, src = {}, []
    for path in (P("data", "market", "fo", date + ".csv"), P("data", "market", "fo_stk", date + ".csv.gz")):
        if not os.path.exists(path): continue
        src.append(os.path.basename(os.path.dirname(path)))
        for r in read_rows(path):
            if r.get("FinInstrmTp") not in ("IDO", "STO") or r.get("OptnTp") not in ("CE", "PE"): continue
            lot = f_(r.get("NewBrdLotQty")) or 1
            s = out.setdefault(r["TckrSymb"], {"spot": f_(r.get("UndrlygPric")), "lot": lot, "c": {}})
            s["c"][(r["XpryDt"], f_(r["StrkPric"]), r["OptnTp"])] = (
                (f_(r.get("OpnIntrst")) or 0) / lot, (f_(r.get("ChngInOpnIntrst")) or 0) / lot, f_(r.get("TtlTradgVol")) or 0, f_(r.get("SttlmPric")))
    return out, src

def dates_on_file(asof):
    d = {os.path.basename(f)[:10] for f in glob.glob(P("data", "market", "fo", "*.csv")) + glob.glob(P("data", "market", "fo_stk", "*.csv.gz"))}
    return sorted(x for x in d if x <= asof)

def chain(sday, expiry):
    """{strike: {"CE": (...), "PE": (...)}} for one expiry."""
    k = {}
    for (x, K, t), v in sday["c"].items():
        if x == expiry: k.setdefault(K, {})[t] = v
    return k

def forward(k, spot):
    both = [K for K, v in k.items() if "CE" in v and "PE" in v and v["CE"][3] and v["PE"][3]]
    if not both or not spot: return spot, False
    K = min(both, key=lambda K: abs(K - spot))
    return K + k[K]["CE"][3] - k[K]["PE"][3], True

def summ(k, F, band, rng):
    """skew figures for one expiry on one day."""
    def side(t, lim): return sum(v[t][0] for K, v in k.items() if t in v and abs(K / F - 1) <= lim / 100)
    C, Pt = sum(v["CE"][0] for v in k.values() if "CE" in v), sum(v["PE"][0] for v in k.values() if "PE" in v)
    cn, pn = side("CE", band[0]), side("PE", band[0]); cw, pw = side("CE", band[1]), side("PE", band[1])
    def centre(t):
        w = [(K, v[t][0]) for K, v in k.items() if t in v and abs(K / F - 1) <= rng / 100 and v[t][0] > 0]
        tot = sum(o for _, o in w)
        return round(100 * (sum(K * o for K, o in w) / tot / F - 1), 2) if tot else None
    S = (pw - cw) / (pw + cw) if pw + cw else None
    return {"call_oi": round(C), "put_oi": round(Pt), "pcr": round(Pt / C, 3) if C else None,
            "pcr_near": round(pn / cn, 3) if cn else None, "pcr_wide": round(pw / cw, 3) if cw else None,
            "skew": None if S is None else round(S, 4), "put_centre_pct": centre("PE"), "call_centre_pct": centre("CE")}

def robust(xs):
    m = st.median(xs); return m, st.median([abs(x - m) for x in xs])

def main():
    asof = sys.argv[1]
    cfg = json.load(open(P("config", "oi_monitor.json")))
    D = dates_on_file(asof)
    if not D: print("OI monitor: no F&O file on record"); return 1
    A, SK, BU = cfg["accumulation"], cfg["skew"], cfg["buildup"]
    keep = max(A["window"], SK["z_window"], BU["sessions"]) + 1
    D = D[-keep:]
    days = {}
    for d in D: days[d] = load_day(d)
    last = D[-1]; today, src = days[last]
    have_stk = "fo_stk" in src
    out = {"calc": CALC, "asof": asof, "date": last, "sessions": D, "config": {k: v for k, v in cfg.items() if not k.startswith("_")},
           "stock_file": have_stk, "underlyings": {}, "flags": [], "missing": []}
    if last != asof: out["missing"].append(f"No F&O file for {asof}; the latest on file is {last}.")
    if not have_stk: out["missing"].append(f"No stock F&O file for {last}: stocks, FINNIFTY and MIDCPNIFTY are missing (not zero).")
    prev = D[:-1]
    for sym, s in sorted(today.items()):
        kind = "index" if sym in cfg["index_symbols"] else "stock"
        band = (cfg["band_near_pct"][kind], cfg["band_wide_pct"][kind]); rng = cfg["strike_range_pct"][kind]
        exps = sorted({x for (x, _, _) in s["c"] if x > last})[: cfg["expiries"][kind]]
        U = {"kind": kind, "spot": s["spot"], "lot": s["lot"], "expiries": []}
        for x in exps:
            k = chain(s, x)
            F, par = forward(k, s["spot"])
            if not F: continue
            row = {"expiry": x, "dte": (dt.date.fromisoformat(x) - dt.date.fromisoformat(last)).days, "forward": round(F, 2), "parity": par,
                   **summ(k, F, band, rng)}
            # same expiry's own skew history
            hS = []
            for d in prev:
                sd = days[d][0].get(sym)
                if not sd: continue
                kd = chain(sd, x)
                if not kd: continue
                Fd, _ = forward(kd, sd["spot"])
                if Fd: hS.append((d, summ(kd, Fd, band, rng)["skew"]))
            hS = [(d, v) for d, v in hS if v is not None]
            S = row["skew"]
            row["skew_label"] = None if S is None else "Put-heavy" if S >= SK["label_at"] else "Call-heavy" if S <= -SK["label_at"] else "Balanced"
            row["skew_d1"] = None if S is None or not hS else round(S - hS[-1][1], 4)
            row["skew_d5"] = None if S is None or len(hS) < 5 else round(S - hS[-5][1], 4)
            zw = [v for _, v in hS[-SK["z_window"]:]]
            row["skew_sessions"] = len(zw)
            if S is not None and len(zw) >= SK["z_min_sessions"] and st.pstdev(zw) > 0:
                row["skew_z"] = round((S - st.mean(zw)) / st.pstdev(zw), 2)
            else: row["skew_z"] = None
            row["skew_shift"] = row["skew_z"] is not None and abs(row["skew_z"]) >= SK["z_flag"]
            # strike flags. Both tests compare shares of the side's total, so the normal rise of a contract as it nears expiry
            # (every strike adds OI) does not count as unusual; a strike must stand out against its own past AND against the chain today.
            def tots(dd):
                kd = chain(days[dd][0][sym], x); return kd, {t: sum(v[t][0] for v in kd.values() if t in v) for t in ("CE", "PE")}
            tot = {t: sum(v[t][0] for v in k.values() if t in v) for t in ("CE", "PE")}
            hist_days = [d for d in prev if sym in days[d][0]]
            HT = {d: tots(d) for d in hist_days}
            inr = [K for K in k if abs(K / F - 1) <= rng / 100]
            cz = {}
            for t in ("CE", "PE"):
                ds = [k[K][t][1] for K in inr if t in k[K]]
                if len(ds) >= 5 and tot[t]:
                    m, md = robust(ds); sc = max(1.4826 * md, A["scale_floor_pct"] / 100 * tot[t], 1)
                    cz[t] = (m, sc)
            for K in sorted(inr):
                for t in ("CE", "PE"):
                    if t not in k[K] or tot[t] < A["min_side_oi"]: continue   # thin chain: too few contracts to judge
                    oi, doi, vol, _ = k[K][t]
                    share = 100 * doi / tot[t]
                    h = []
                    for d in hist_days:
                        v = HT[d][0].get(K, {}).get(t); T = HT[d][1][t]
                        if v is not None and T: h.append(100 * v[1] / T)
                    h = h[-A["window"]:]
                    base = {"symbol": sym, "kind": kind, "expiry": x, "strike": K, "side": t, "oi": round(oi), "doi": round(doi),
                            "vol": round(vol), "share_pct": round(share, 2), "oi_share_pct": round(100 * oi / tot[t], 2),
                            "baseline_sessions": len(h), "spot": s["spot"], "dist_pct": round(100 * (K / F - 1), 2), "z": None, "chain_z": None}
                    if t in cz: base["chain_z"] = round((doi - cz[t][0]) / cz[t][1], 2)
                    if len(h) >= A["min_sessions"]:
                        med, mad = robust(h)
                        base.update({"median_share": round(med, 2), "z": round((share - med) / max(1.4826 * mad, A["scale_floor_pct"]), 2)})
                    z, c = base["z"], base["chain_z"]
                    lvl = None
                    if c is not None:
                        if z is not None:
                            lvl = ("Strong accumulation" if z >= A["z_strong"] and c >= A["z_strong"] and share >= A["share_strong_pct"][kind] else
                                   "Unusual accumulation" if z >= A["z"] and c >= A["z"] and share >= A["share_pct"][kind] else
                                   "Unusual unwinding" if z <= -A["z"] and c <= -A["z"] and share <= -A["share_pct"][kind] else None)
                        elif c >= A["z_strong"] and share >= A["no_baseline_share_pct"][kind]:
                            lvl = "Large addition, short history"
                    if lvl: out["flags"].append({**base, "flag": lvl})
                    # steady build-up: the strike's share of the side's OI keeps growing (consecutive sessions on file)
                    n = BU["sessions"]
                    if len(hist_days) >= n:
                        win = [HT[d][0].get(K, {}).get(t) for d in hist_days[-n:]]
                        ois = [0 if v is None else v[0] for v in win] + [oi]
                        T0 = HT[hist_days[-n]][1][t]
                        sh0 = 100 * ois[0] / T0 if T0 else 0; sh1 = 100 * oi / tot[t]
                        ups = sum(ois[i + 1] > ois[i] for i in range(n))
                        if ups >= BU["up_days"] and sh1 >= BU["share_pct"][kind] and (ois[0] == 0 or sh1 >= BU["growth"][kind] * sh0):
                            out["flags"].append({**base, "flag": "Steady build-up", "oi_then": round(ois[0]), "oi_share_then_pct": round(sh0, 2), "up_days": ups})
            if kind == "index":   # strike profile for the page's chart: strikes inside the wide band
                row["profile"] = [[K, round(k[K].get("CE", (0, 0))[0]), round(k[K].get("CE", (0, 0))[1]), round(k[K].get("PE", (0, 0))[0]), round(k[K].get("PE", (0, 0))[1])]
                                  for K in sorted(k) if abs(K / F - 1) <= band[1] / 100]
            U["expiries"].append(row)
        if U["expiries"]: out["underlyings"][sym] = U
    rank = {"Strong accumulation": 0, "Unusual accumulation": 1, "Large addition, short history": 2, "Steady build-up": 3, "Unusual unwinding": 4}
    merged = {}   # one row per strike and side; a strike can carry a one-day flag and steady build-up together
    for f in out["flags"]:
        key = (f["symbol"], f["expiry"], f["strike"], f["side"])
        if key not in merged: merged[key] = {**f, "flags": [f["flag"]]}
        else: merged[key].update({k: v for k, v in f.items() if k not in ("flag",)}); merged[key]["flags"].append(f["flag"])
    for f in merged.values():
        f["flags"].sort(key=lambda x: rank[x]); f["flag"] = f["flags"][0]
    out["flags"] = list(merged.values())
    out["flags"].sort(key=lambda f: (f["kind"] != "index", rank[f["flag"]], -(abs(f["z"]) if f.get("z") is not None else 0), -abs(f["share_pct"])))
    try:   # v1.5 outlook: lean and range per underlying, with its own track record over every session on file
        import oi_outlook
        Dall = dates_on_file(asof)
        for d in Dall:
            if d not in days: days[d] = load_day(d)
        kinds = {s: u["kind"] for s, u in out["underlyings"].items()}
        out["outlook"], out["track"] = oi_outlook.run(days, Dall, sorted(kinds), kinds, cfg)
        out["track_sessions"] = len(Dall)
    except Exception as ex:
        out["outlook"], out["track"] = {}, {}
        out["missing"].append(f"Outlook not worked out today ({type(ex).__name__}: {ex}).")
    json.dump(out, open(P("data", "market", "oi_monitor.json"), "w"), separators=(",", ":"))
    ni = sum(u["kind"] == "index" for u in out["underlyings"].values())
    print(f"OI monitor {last}: {ni} indices, {len(out['underlyings']) - ni} stocks, {len(out['flags'])} flags,",
          {k: sum(k in f['flags'] for f in out['flags']) for k in rank}, "missing:", out["missing"] or "none")
    from collections import Counter
    print("Outlook:", dict(Counter(r["label"] for r in out["outlook"].values())),
          {k: (r["label"], r["support"], r["resistance"]) for k, r in out["outlook"].items() if k in ("NIFTY", "BANKNIFTY")})
    return 0

if __name__ == "__main__": sys.exit(main())
