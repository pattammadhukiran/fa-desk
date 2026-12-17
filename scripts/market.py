"""
Dalal Panchang - market.py v0.9 (2026-12-16). The Market tab (Dariya features): regime score, breadth, Nifty vs Bank Nifty,
scanner inputs, options summary, FII/DII cash and participant positioning. Kept apart from the astro calls: nothing here
feeds engine.py, build.py or any astro or price label.
Rules: STEP2_TECHNICAL_BUILD_PLAN.md section 4, weights from STEP1 section 6, normalisation and missing-data handling as in
Dariya's notes. Where the spec gives no threshold, the value chosen here is listed in INTERP and shown on the page.
Every input is official NSE end-of-day data already on file. A missing input is excluded, never zero-filled, and the
score is rescaled over the weight that remains.
Output: data/market.json, journal/market/regime.csv (one row per session, kept).
Usage: python scripts/market.py YYYY-MM-DD
"""
import sys, os, csv, json, math, glob, statistics as st, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
CALC_VERSION = "dd-regime-1.0"
WEIGHTS = {"trend": 30, "breadth": 25, "volatility": 20, "momentum": 15, "institutional": 10}
INTERP = [
    "A moving average is rising when today's value is above its value 5 sessions earlier.",
    "Trend: close above both averages but not both rising, or below both but not both falling, scores 0 on the first rule.",
    "Breadth: the A/D ratio bands are >1.2, 1.0 to 1.2, 0.8 to 1.0 (exclusive of 1.0) and <0.8. Breadth is over the stocks Dalal Panchang tracks (members of its 46 NSE indices), not all of NSE.",
    "Percent above 50-DMA, the cumulative A/D line and the index are compared with 5 sessions earlier.",
    "India VIX is falling or stable when its 5-session change is +3% or less, and rising sharply at +15% or more.",
    "Realised volatility is the 20-session standard deviation of Nifty 50 daily log returns, annualised. Stable or declining: at most 5% above its value 5 sessions earlier; rising sharply: 25% or more above.",
    "New lows are new 52-week closing lows among tracked stocks (lookback up to 250 sessions, at least 230). Declining: the last 5 sessions' count is below the 5 before; rising sharply: at least double and 10 more.",
    "Sector relative strength is the median 3-month (63-session) return of the 20 NSE sector indices minus the Nifty 500 return. Improving means higher than 5 sessions earlier.",
    "Bank Nifty relative strength is the 63-session change in Bank Nifty divided by Nifty 50.",
    "Institutional: the cash rules need the session's FII and DII net; the 3-of-5 rule needs all of the last 5 sessions. The -2 futures rule is read as FII index futures net short and shorts building (net falling).",
    "Component points are scaled as weight x (points - min) / (max - min) over the rules that have data; the total is divided by the weight that has data.",
]

def rd(f):
    if not os.path.exists(f): return {}
    out = {}
    for r in csv.DictReader(open(f)):
        try: out[r["date"]] = {k: (float(r[k]) if r.get(k) not in (None, "") else None) for k in ("open", "high", "low", "close", "turnover_cr")}
        except ValueError: pass
    return {d: v for d, v in out.items() if v["close"] is not None}

def sma(a, t, n):
    if t + 1 < n or any(x is None for x in a[t - n + 1:t + 1]): return None
    return sum(a[t - n + 1:t + 1]) / n

def ret(a, t, n):
    if t - n < 0 or a[t] is None or a[t - n] in (None, 0): return None
    return a[t] / a[t - n] - 1

def ema_list(a, n):
    k, out, e = 2 / (n + 1), [], None
    for x in a:
        e = x if e is None else x * k + e * (1 - k); out.append(e)
    return out

def adx(h, l, c, n=14):
    if len(c) < 3 * n: return None
    tr, pdm, ndm = [], [], []
    for i in range(1, len(c)):
        up, dn = h[i] - h[i - 1], l[i - 1] - l[i]
        pdm.append(up if up > dn and up > 0 else 0); ndm.append(dn if dn > up and dn > 0 else 0)
        tr.append(max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])))
    def wild(x):
        s = sum(x[:n]); out = [s]
        for v in x[n:]: s = s - s / n + v; out.append(s)
        return out
    TR, PD, ND = wild(tr), wild(pdm), wild(ndm)
    dx = [100 * abs(p - q) / (p + q) if p + q else 0 for p, q in ((100 * a / b, 100 * c_ / b) for a, b, c_ in zip(PD, TR, ND))]
    a_ = sum(dx[:n]) / n
    for v in dx[n:]: a_ = (a_ * (n - 1) + v) / n
    return round(a_, 1)

def rsi(c, n=14):
    if len(c) <= n: return None
    g = [max(c[i] - c[i - 1], 0) for i in range(1, len(c))]; l = [max(c[i - 1] - c[i], 0) for i in range(1, len(c))]
    ag, al = sum(g[:n]) / n, sum(l[:n]) / n
    for x, y in zip(g[n:], l[n:]): ag = (ag * (n - 1) + x) / n; al = (al * (n - 1) + y) / n
    return round(100 - 100 / (1 + ag / al), 1) if al else 100.0

def rule(name, pts, lo, hi, raw, thr, expl, ok=True):
    return {"rule": name, "points": pts if ok else None, "min": lo, "max": hi, "raw": raw, "threshold": thr, "explanation": expl, "available": ok}

def component(key, rules, core_ok=True):
    av = [r for r in rules if r["available"]]
    if not core_ok or not av:
        return {"component": key, "weight": WEIGHTS[key], "available": False, "rules": rules, "points": None, "contribution": None,
                "explanation": "Insufficient data: excluded, and the score is rescaled over the other components."}
    pts, lo, hi = sum(r["points"] for r in av), sum(r["min"] for r in av), sum(r["max"] for r in av)
    return {"component": key, "weight": WEIGHTS[key], "available": True, "rules": rules, "points": pts, "min": lo, "max": hi,
            "contribution": round(WEIGHTS[key] * (pts - lo) / (hi - lo), 2)}

def regime(score):
    f = math.floor(score)
    return "Risk-On" if f >= 70 else "Neutral" if f >= 45 else "Risk-Off"

def total(comps):
    w = sum(c["weight"] for c in comps if c["available"])
    if not w: return None, None
    s = max(0.0, min(100.0, sum(c["contribution"] for c in comps if c["available"]) / w * 100))
    return round(s, 2), regime(s)

# ---------------------------------------------------------------------------------------------------------------- main
def main():
    asof = sys.argv[1]
    import stockdata
    from engine import SECTORS, THEMES
    cons = json.load(open(P("config", "constituents.json")))
    N50, BNK, N500 = rd(P("data", "nifty_50.csv")), rd(P("data", "nifty_bank.csv")), rd(P("data", "nifty_500.csv"))
    VIX = rd(P("data", "vix", "india_vix.csv"))
    dates = sorted(d for d in N50 if d <= asof)
    if not dates or dates[-1] != asof: raise SystemExit(f"Nifty 50 has no close for {asof}")
    T = len(dates) - 1
    col = lambda S, k="close": [S.get(d, {}).get(k) for d in dates]
    n50c, bkc, n5c, vxc = col(N50), col(BNK), col(N500), col(VIX)

    # ---- stocks (split-adjusted closes from NSE's equity bhavcopy)
    S0 = stockdata.series(); G = stockdata.gap_days(S0)
    S = {s: stockdata.adjust(r, G) for s, r in S0.items()}
    edates = sorted({x["date"] for r in S.values() for x in r if x["date"] <= asof})
    eidx = {d: i for i, d in enumerate(edates)}; E = len(edates)
    mat = {}
    for s, rows in S.items():
        if rows and rows[0].get("series") not in ("EQ", "BE", "BZ"): continue
        a = {k: [None] * E for k in ("close", "high", "low", "open", "qty", "to", "dl", "pc")}
        for x in rows:
            i = eidx.get(x["date"])
            if i is None: continue
            for k, src in (("close", "close"), ("high", "high"), ("low", "low"), ("open", "open"), ("qty", "qty"), ("to", "turnover_lacs"), ("dl", "deliv_per"), ("pc", "prev_close")):
                v = x.get(src); a[k][i] = v if v != "" else None
        mat[s] = a
    U = list(mat)

    def bday(i, UU=None):
        if i < 1: return None
        adv = dec = unc = 0; upv = dnv = 0.0; a20 = a50 = a200 = n20 = n50_ = n200 = 0; nh = nl = 0; nhl = 0
        for s in (UU or U):
            c = mat[s]["close"]
            if c[i] is None or c[i - 1] is None: continue
            to = mat[s]["to"][i] or 0
            if c[i] > c[i - 1]: adv += 1; upv += to
            elif c[i] < c[i - 1]: dec += 1; dnv += to
            else: unc += 1
            for n, key in ((20, "20"), (50, "50"), (200, "200")):
                m = sma(c, i, n)
                if m is None: continue
                if key == "20": n20 += 1; a20 += c[i] > m
                elif key == "50": n50_ += 1; a50 += c[i] > m
                else: n200 += 1; a200 += c[i] > m
            prior = [x for x in c[max(0, i - 250):i] if x is not None]
            if len(prior) >= 230:
                nhl += 1; nh += c[i] > max(prior); nl += c[i] < min(prior)
        if not adv + dec: return None
        return {"date": edates[i], "adv": adv, "dec": dec, "unch": unc, "adr": round(adv / dec, 3) if dec else None,
                "pct20": round(100 * a20 / n20, 1) if n20 else None, "pct50": round(100 * a50 / n50_, 1) if n50_ else None,
                "pct200": round(100 * a200 / n200, 1) if n200 else None, "new_highs": nh if nhl else None, "new_lows": nl if nhl else None,
                "up_vol_cr": round(upv / 100, 1), "down_vol_cr": round(dnv / 100, 1), "n": adv + dec + unc}
    HB = 70
    BR = [b for b in (bday(i) for i in range(max(1, E - HB), E)) if b]
    cum = 0
    for b in BR: cum += b["adv"] - b["dec"]; b["adl"] = cum
    brd = {b["date"]: b for b in BR}
    def ad10(L):  # v1.0: 10-session average of advances minus declines (display only)
        for k, b in enumerate(L): b["ad10"] = round(sum(x["adv"] - x["dec"] for x in L[k - 9:k + 1]) / 10, 1) if k >= 9 else None
    ad10(BR)
    # v1.0: the same breadth over the official Nifty 500 list (display only; the regime score keeps the tracked universe)
    U5 = [s for s in cons.get("broad", {}).get("Nifty 500", []) if s in mat]
    BR5 = []
    if len(U5) >= 400:
        BR5 = [b for b in (bday(i, U5) for i in range(max(1, E - HB), E)) if b]; cum = 0
        for b in BR5: cum += b["adv"] - b["dec"]; b["adl"] = cum
        ad10(BR5)
    # v1.0: breadth by NSE industry label for the latest session (Nifty 500 list when present, else the tracked universe)
    def ind_breadth(UU):
        i = E - 1; G2 = {}
        for s in UU:
            c = mat[s]["close"]
            if c[i] is None or c[i - 1] is None: continue
            g = G2.setdefault(cons["stocks"].get(s, {}).get("industry") or "Unlabelled", {"n": 0, "adv": 0, "dec": 0, "chg": [], "a20": [0, 0], "a50": [0, 0], "a200": [0, 0], "nh": 0, "nl": 0, "nhl": 0})
            g["n"] += 1; g["adv"] += c[i] > c[i - 1]; g["dec"] += c[i] < c[i - 1]; g["chg"].append(100 * (c[i] / c[i - 1] - 1))
            for k in (20, 50, 200):
                m = sma(c, i, k)
                if m is not None: g[f"a{k}"][0] += c[i] > m; g[f"a{k}"][1] += 1
            prior = [x for x in c[max(0, i - 250):i] if x is not None]
            if len(prior) >= 230: g["nhl"] += 1; g["nh"] += c[i] > max(prior); g["nl"] += c[i] < min(prior)
        pct = lambda a: round(100 * a[0] / a[1], 1) if a[1] else None
        return sorted(({"industry": k, "n": g["n"], "adv": g["adv"], "dec": g["dec"], "chg": round(st.mean(g["chg"]), 2),
                        "p20": pct(g["a20"]), "p50": pct(g["a50"]), "p200": pct(g["a200"]),
                        "nh": g["nh"] if g["nhl"] else None, "nl": g["nl"] if g["nhl"] else None} for k, g in G2.items()),
                      key=lambda r: -(r["p50"] if r["p50"] is not None else -1))

    # ---- sector indices
    sec_names = [n for n in SECTORS if n != "Nifty 50"]
    def ser(name):
        f = P("data", __import__("re").sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") + ".csv")
        return col(rd(f))
    secs = {}
    for name in list(SECTORS) + list(THEMES):
        if name in ("Nifty 50",): continue
        c = ser(name)
        def rs(t, n):
            a, b = ret(c, t, n), ret(n5c, t, n)
            return None if a is None or b is None else round(100 * (a - b), 2)
        mem = [m for m in cons["indices"].get(name, []) if m in mat]
        def mb(i):
            ok = [m for m in mem if sma(mat[m]["close"], i, 50) is not None]
            return round(100 * sum(mat[m]["close"][i] > sma(mat[m]["close"], i, 50) for m in ok) / len(ok), 1) if ok else None
        adv = sum(1 for m in mem if mat[m]["close"][E - 1] and mat[m]["close"][E - 2] and mat[m]["close"][E - 1] > mat[m]["close"][E - 2])
        dec = sum(1 for m in mem if mat[m]["close"][E - 1] and mat[m]["close"][E - 2] and mat[m]["close"][E - 1] < mat[m]["close"][E - 2])
        secs[name] = {"kind": "sector" if name in SECTORS else "theme", "close": c[T], "pct": round(100 * ret(c, T, 1), 2) if ret(c, T, 1) is not None else None,
                      "rs1m": rs(T, 21), "rs3m": rs(T, 63), "rs3m_5ago": rs(T - 5, 63), "rs6m": rs(T, 126),
                      "members": len(mem), "pct50": mb(E - 1), "pct50_5ago": mb(E - 6), "adv": adv, "dec": dec,
                      "turnover_cr": (rd(P("data", __import__("re").sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") + ".csv")).get(asof) or {}).get("turnover_cr")}
    def sec_median(t):
        v = []
        for name in sec_names:
            c = ser(name); a, b = ret(c, t, 63), ret(n5c, t, 63)
            if a is not None and b is not None: v.append(100 * (a - b))
        return round(st.median(v), 2) if len(v) >= 10 else None

    # ---- realised vol
    def rv(t):
        if t < 21: return None
        lr = [math.log(n50c[i] / n50c[i - 1]) for i in range(t - 19, t + 1)]
        return st.pstdev(lr) * math.sqrt(252) * 100

    # ---- cash flows and participant OI
    cash = (json.load(open(P("data", "market", "fii_dii_cash.json"))) if os.path.exists(P("data", "market", "fii_dii_cash.json")) else {"days": {}}).get("days", {})
    bf = P("data", "market", "fii_dii_backfill.csv")
    if os.path.exists(bf):
        for r in csv.DictReader(open(bf)):
            d = r["date"]; k = "FII" if r["category"].upper().startswith("FII") else "DII"
            if d in cash and cash[d].get("source", "").startswith("NSE"): continue
            cash.setdefault(d, {"source": "backfill CSV in the repo", "status": "as entered"})[k] = {"buy": float(r["buy"] or 0), "sell": float(r["sell"] or 0), "net": float(r["net"])}
    cash = {d: v for d, v in cash.items() if "FII" in v and "DII" in v and d <= asof}
    poi = (json.load(open(P("data", "market", "participant_oi.json"))) if os.path.exists(P("data", "market", "participant_oi.json")) else {"days": {}})["days"]
    pdates = sorted(d for d in poi if d <= asof)
    def fii_fut(d):
        x = poi.get(d, {}).get("FII"); return None if not x else x["Future Index Long"] - x["Future Index Short"]

    # ---- score for one instrument on session t (index into dates)
    def score(t, close):
        d = dates[t]; b = brd.get(d); i5 = t - 5
        c = close[t]; m50, m200, m50p, m200p = sma(close, t, 50), sma(close, t, 200), sma(close, i5, 50), sma(close, i5, 200)
        r20, r50 = ret(close, t, 20), ret(close, t, 50)
        R = []
        if None in (c, m50, m200, m50p, m200p):
            R.append(rule("Close vs 50-DMA and 200-DMA", None, -18, 18, None, "", "Not enough history.", False))
        else:
            up50, up200 = m50 > m50p, m200 > m200p
            if c > m50 and c > m200 and up50 and up200: p, e = 18, "Close is above a rising 50-DMA and a rising 200-DMA."
            elif c > m50 and c < m200: p, e = 6, "Close is above the 50-DMA but below the 200-DMA."
            elif c < m50 and c < m200 and not up50 and not up200: p, e = -18, "Close is below a falling 50-DMA and a falling 200-DMA."
            else: p, e = 0, "Close and the averages are mixed (" + ("above" if c > m50 else "below") + " 50-DMA, " + ("above" if c > m200 else "below") + " 200-DMA, 50-DMA " + ("rising" if up50 else "falling") + ", 200-DMA " + ("rising" if up200 else "falling") + ")."
            R.append(rule("Close vs 50-DMA and 200-DMA", p, -18, 18, {"close": round(c, 2), "dma50": round(m50, 2), "dma200": round(m200, 2), "dma50_rising": up50, "dma200_rising": up200}, "above both, both rising: +18", e))
        if r20 is None or r50 is None: R.append(rule("20-day vs 50-day return", None, -6, 6, None, "", "Not enough history.", False))
        else:
            p = 6 if r20 > 0 and r20 > r50 else -6 if r20 < 0 and r20 < r50 else 0
            R.append(rule("20-day vs 50-day return", p, -6, 6, {"r20": round(100 * r20, 2), "r50": round(100 * r50, 2)}, "20-day > 0 and > 50-day: +6",
                          f"20-day return {100 * r20:+.2f}% against 50-day {100 * r50:+.2f}%."))
        trend = component("trend", R)
        # breadth (market-wide)
        b5 = brd.get(dates[i5]) if i5 >= 0 else None
        R = []
        if not b or b["adr"] is None: R.append(rule("Advance-decline ratio", None, -10, 10, None, "", "No breadth for this session.", False))
        else:
            a = b["adr"]; p = 10 if a > 1.2 else 5 if a >= 1.0 else -10 if a < 0.8 else -5
            R.append(rule("Advance-decline ratio", p, -10, 10, a, ">1.2: +10, 1.0-1.2: +5, 0.8-1.0: -5, <0.8: -10", f"{b['adv']} advances, {b['dec']} declines (ratio {a:.2f})."))
        if not b or not b5 or b["pct50"] is None or b5["pct50"] is None: R.append(rule("% above 50-DMA, 5 sessions", None, -10, 10, None, "", "Not enough breadth history.", False))
        else:
            p = 10 if b["pct50"] > b5["pct50"] else -10 if b["pct50"] < b5["pct50"] else 0
            R.append(rule("% above 50-DMA, 5 sessions", p, -10, 10, {"now": b["pct50"], "five_ago": b5["pct50"]}, "rising: +10, falling: -10", f"{b['pct50']}% above the 50-DMA, against {b5['pct50']}% five sessions ago."))
        if not b or not b5: R.append(rule("A/D line vs index", None, -5, 5, None, "", "Not enough breadth history.", False))
        else:
            iu = close[t] > close[i5]; au = b["adl"] > b5["adl"]
            p = 5 if iu and au else -5 if iu and not au else 0
            R.append(rule("A/D line vs index", p, -5, 5, {"adl_change": b["adl"] - b5["adl"], "index_change_pct": round(100 * (close[t] / close[i5] - 1), 2)}, "line up with index up: +5; line down with index up: -5",
                          f"Over 5 sessions the A/D line moved {b['adl'] - b5['adl']:+d} while the index moved {100 * (close[t] / close[i5] - 1):+.2f}%." + ("" if iu else " The index fell, so this rule scores 0.")))
        breadth = component("breadth", R)
        # volatility (market-wide)
        R = []
        v, v5 = vxc[t], vxc[i5] if i5 >= 0 else None
        if v is None or v5 is None: R.append(rule("India VIX, 5 sessions", None, -10, 10, None, "", "No VIX history.", False))
        else:
            ch = 100 * (v / v5 - 1); p = 10 if ch <= 3 else -10 if ch >= 15 else 0
            R.append(rule("India VIX, 5 sessions", p, -10, 10, {"vix": v, "change_5d_pct": round(ch, 2)}, "<= +3%: +10; >= +15%: -10", f"India VIX {v:.2f}, {ch:+.1f}% over 5 sessions."))
        a, b_ = rv(t), rv(i5)
        if a is None or b_ is None: R.append(rule("Realised volatility", None, -5, 5, None, "", "Not enough history.", False))
        else:
            r_ = a / b_; p = 5 if r_ <= 1.05 else -5 if r_ >= 1.25 else 0
            R.append(rule("Realised volatility", p, -5, 5, {"rv20": round(a, 2), "rv20_5ago": round(b_, 2)}, "<= 1.05x: +5; >= 1.25x: -5", f"20-session realised volatility {a:.1f}% against {b_:.1f}% five sessions ago."))
        lows = [brd.get(dates[k], {}).get("new_lows") for k in range(t - 9, t + 1)] if t >= 9 else [None]
        if any(x is None for x in lows): R.append(rule("New 52-week lows", None, -5, 5, None, "", "Not enough history for 52-week lows.", False))
        else:
            now, prev = sum(lows[5:]), sum(lows[:5])
            p = 5 if now < prev else -5 if now >= 2 * prev and now >= prev + 10 else 0
            R.append(rule("New 52-week lows", p, -5, 5, {"last5": now, "prior5": prev}, "fewer: +5; at least double and 10 more: -5", f"{now} new lows in the last 5 sessions against {prev} in the 5 before."))
        vol = component("volatility", R)
        # momentum
        R = []
        m, m5 = sec_median(t), sec_median(i5)
        if m is None or m5 is None: R.append(rule("Sector relative strength", None, 0, 8, None, "", "Not enough sector history.", False))
        else:
            p = 8 if m > 0 and m > m5 else 0
            R.append(rule("Sector relative strength", p, 0, 8, {"median_rs3m": m, "five_ago": m5}, "median > 0 and improving: +8", f"Median sector 3-month return vs Nifty 500 is {m:+.2f} points ({m5:+.2f} five sessions ago)."))
        bn = None if t < 63 or None in (bkc[t], bkc[t - 63], n50c[t - 63]) else (bkc[t] / n50c[t]) / (bkc[t - 63] / n50c[t - 63]) - 1
        if bn is None: R.append(rule("Bank Nifty vs Nifty 50", None, 0, 4, None, "", "Not enough history.", False))
        else: R.append(rule("Bank Nifty vs Nifty 50", 4 if bn > 0 else 0, 0, 4, round(100 * bn, 2), "> 0 over 63 sessions: +4", f"Bank Nifty {'outperformed' if bn > 0 else 'underperformed'} Nifty 50 by {abs(100 * bn):.2f}% over 63 sessions."))
        if not b or not b5 or b["pct50"] is None or b5["pct50"] is None: R.append(rule("% above 50-DMA expanding", None, 0, 3, None, "", "Not enough breadth history.", False))
        else: R.append(rule("% above 50-DMA expanding", 3 if b["pct50"] > b5["pct50"] else 0, 0, 3, {"now": b["pct50"], "five_ago": b5["pct50"]}, "expanding: +3", "Expanding." if b["pct50"] > b5["pct50"] else "Not expanding."))
        mom = component("momentum", R)
        # institutional
        R = []; core = d in cash
        if core:
            n = cash[d]["FII"]["net"] + cash[d]["DII"]["net"]
            R.append(rule("FII + DII net cash", 5 if n > 0 else -5 if n < 0 else 0, -5, 5, round(n, 2), "> 0: +5; < 0: -5", f"FII {cash[d]['FII']['net']:+,.0f} cr, DII {cash[d]['DII']['net']:+,.0f} cr, combined {n:+,.0f} cr ({cash[d].get('source', '')})."))
        else: R.append(rule("FII + DII net cash", None, -5, 5, None, "", "No FII/DII figure for this session.", False))
        last5 = dates[t - 4:t + 1]
        if all(x in cash for x in last5):
            pos = sum(1 for x in last5 if cash[x]["FII"]["net"] + cash[x]["DII"]["net"] > 0); neg = sum(1 for x in last5 if cash[x]["FII"]["net"] + cash[x]["DII"]["net"] < 0)
            R.append(rule("Net flow, last 5 sessions", 3 if pos >= 3 else -3 if neg >= 3 else 0, -3, 3, {"positive": pos, "negative": neg}, "3 of 5 positive: +3; 3 of 5 negative: -3", f"{pos} positive and {neg} negative sessions out of 5."))
        else: R.append(rule("Net flow, last 5 sessions", None, -3, 3, None, "", f"Needs FII/DII figures for all of the last 5 sessions; {sum(x in cash for x in last5)} on file.", False))
        pi = pdates.index(d) if d in pdates else -1
        if pi >= 1:
            fn, fp = fii_fut(d), fii_fut(pdates[pi - 1])
            p = 2 if fn > 0 and fn > fp else -2 if fn < 0 and fn < fp else 0
            R.append(rule("FII index futures net", p, -2, 2, {"net": fn, "previous": fp}, "net long and rising: +2; net short and shorts building: -2", f"FII index futures net {fn:+,.0f} contracts, {fn - fp:+,.0f} on the day."))
        else: R.append(rule("FII index futures net", None, -2, 2, None, "", "No participant OI for this session.", False))
        inst = component("institutional", R, core_ok=core)
        comps = [trend, breadth, vol, mom, inst]
        s, lab = total(comps)
        return {"date": d, "score": s, "regime": lab, "components": comps,
                "missing": [c["component"] for c in comps if not c["available"]], "calc_version": CALC_VERSION}

    out = {"calc_version": CALC_VERSION, "asof": asof, "interpretations": INTERP, "weights": WEIGHTS, "built": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    hist = {"Nifty 50": [], "Nifty Bank": []}
    for t in range(max(210, T - 59), T + 1):
        for nm, cl in (("Nifty 50", n50c), ("Nifty Bank", bkc)):
            r = score(t, cl); hist[nm].append({"date": r["date"], "score": r["score"], "regime": r["regime"], "missing": r["missing"]})
    out["score"] = {"Nifty 50": score(T, n50c), "Nifty Bank": score(T, bkc)}
    out["regime_history"] = hist

    # ---- index panel
    def ipanel(S, cl):
        hs, ls, cs = [S[d]["high"] for d in dates], [S[d]["low"] for d in dates], cl
        ok = all(x is not None for x in hs[-60:] + ls[-60:])
        return {"close": cl[T], "open": S[asof]["open"], "high": S[asof]["high"], "low": S[asof]["low"], "turnover_cr": S[asof]["turnover_cr"],
                "pct": round(100 * ret(cl, T, 1), 2), "dma20": sma(cl, T, 20), "dma50": sma(cl, T, 50), "dma200": sma(cl, T, 200),
                "r20": ret(cl, T, 20), "r50": ret(cl, T, 50), "r100": ret(cl, T, 100),
                "adx14": adx(hs[-150:], ls[-150:], cs[-150:]) if ok else None,
                "rs3m_vs_n500": None if ret(cl, T, 63) is None or ret(n5c, T, 63) is None else round(100 * (ret(cl, T, 63) - ret(n5c, T, 63)), 2),
                "high52": max(x for x in cl[-250:] if x), "low52": min(x for x in cl[-250:] if x),
                "prev": {"high": S[dates[T - 1]]["high"], "low": S[dates[T - 1]]["low"], "close": cl[T - 1]},
                "series": [[dates[k], cl[k], sma(cl, k, 50), sma(cl, k, 200)] for k in range(T - 119, T + 1)]}
    out["indices"] = {"Nifty 50": ipanel(N50, n50c), "Nifty Bank": ipanel(BNK, bkc)}
    out["indices"]["ratio"] = [[dates[k], round(bkc[k] / n50c[k], 4)] for k in range(T - 119, T + 1) if bkc[k] and n50c[k]]
    v20 = [x for x in vxc[T - 249:T + 1] if x is not None]
    out["vix"] = {"close": vxc[T], "change_5d": ret(vxc, T, 5), "change_20d": ret(vxc, T, 20), "pct_1y": round(100 * sum(x <= vxc[T] for x in v20) / len(v20), 1) if vxc[T] and len(v20) > 200 else None,
                  "rv20": rv(T)}
    out["breadth"] = BR[-60:]
    out["breadth_universe"] = len(U)
    out["breadth500"] = BR5[-60:]
    out["breadth500_universe"] = len(U5) if BR5 else 0
    out["industry_breadth"] = {"universe": "Nifty 500" if BR5 else "tracked", "date": edates[E - 1], "rows": ind_breadth(U5 if BR5 else U)}
    out["gap_days"] = sorted(G)
    out["sectors"] = secs
    out["sector_median_rs3m"] = sec_median(T)

    # ---- alerts (latest session)
    A = []; b = brd.get(asof); b5 = brd.get(dates[T - 5])
    def alert(kind, sev, vals, expl, act): A.append({"type": kind, "severity": sev, "values": vals, "explanation": expl, "action": act})
    up = n50c[T] > n50c[T - 1]
    if b and up and b["adr"] is not None and b["adr"] < 1: alert("Nifty up, breadth down", "Medium", {"nifty_pct": out["indices"]["Nifty 50"]["pct"], "adr": b["adr"]}, "Nifty 50 rose while more tracked stocks fell than rose.", "Review")
    if asof in cash and up and cash[asof]["FII"]["net"] + cash[asof]["DII"]["net"] < 0: alert("Nifty up, net cash outflow", "Medium", {"combined_net_cr": round(cash[asof]["FII"]["net"] + cash[asof]["DII"]["net"], 1)}, "Nifty 50 rose while FII + DII net cash flow was negative.", "Review")
    if asof in cash and asof in pdates and pdates.index(asof) >= 1 and cash[asof]["FII"]["net"] < 0 and fii_fut(asof) > fii_fut(pdates[pdates.index(asof) - 1]):
        alert("FII cash selling, futures longs rising", "Low", {"fii_cash_net_cr": cash[asof]["FII"]["net"], "fii_fut_net_change": fii_fut(asof) - fii_fut(pdates[pdates.index(asof) - 1])}, "FIIs sold in cash while adding to index futures net long.", "Review")
    r5n, r5b = ret(n50c, T, 5), ret(bkc, T, 5)
    if r5n is not None and r5b is not None and r5n > 0 and r5b < 0: alert("Bank Nifty weak, Nifty strong", "Medium", {"nifty_5d_pct": round(100 * r5n, 2), "bank_5d_pct": round(100 * r5b, 2)}, "Over 5 sessions Nifty 50 rose while Bank Nifty fell.", "Review")
    if n50c[T] >= max(n50c[T - 249:T + 1]) and b and b5 and b["pct50"] is not None and b5["pct50"] is not None and b["pct50"] < b5["pct50"]:
        alert("New high, breadth deteriorating", "High", {"pct50": b["pct50"], "pct50_5ago": b5["pct50"]}, "Nifty 50 closed at a 250-session high while fewer stocks sit above their 50-DMA than 5 sessions ago.", "Reduce risk")
    to = [N50[d]["turnover_cr"] for d in dates[T - 20:T]]
    if not up and N50[asof]["turnover_cr"] and all(to) and N50[asof]["turnover_cr"] > 1.2 * sum(to) / 20: alert("Volume rising in a decline", "Medium", {"turnover_cr": N50[asof]["turnover_cr"], "avg20_cr": round(sum(to) / 20, 1)}, "Nifty 50 fell on turnover more than 20% above its 20-session average.", "Review")
    if vxc[T] and vxc[T - 1] and up and vxc[T] / vxc[T - 1] - 1 >= 0.05: alert("VIX up sharply with price up", "Medium", {"vix_pct": round(100 * (vxc[T] / vxc[T - 1] - 1), 2)}, "India VIX rose 5% or more on a day Nifty 50 rose.", "Avoid fresh entries")
    def top5(t):
        v = []
        for name in sec_names:
            c = ser(name); a_, b2 = ret(c, t, 21), ret(n5c, t, 21)
            if a_ is not None and b2 is not None: v.append((a_ - b2, name))
        return [n for _, n in sorted(v, reverse=True)[:5]]
    t5, t5p = top5(T), top5(T - 5)
    if len(set(t5) & set(t5p)) <= 2: alert("Sector leadership rotated", "Low", {"top5_now": t5, "top5_5ago": t5p}, f"Only {len(set(t5) & set(t5p))} of the 5 strongest sectors (1-month vs Nifty 500) were also top 5 five sessions ago.", "Review")
    out["alerts"] = A
    out["alert_thresholds"] = "Interpretations: breadth down = A/D ratio below 1; new high = 250-session closing high; volume = turnover above 1.2x the 20-session average; VIX sharp = +5% on the day; rotation = 2 or fewer of the top 5 sectors unchanged over 5 sessions."

    # ---- flows
    out["cash"] = [{"date": d, "fii": cash[d]["FII"], "dii": cash[d]["DII"], "source": cash[d].get("source"), "status": cash[d].get("status")} for d in sorted(cash)[-60:]]
    out["participant_oi"] = [{"date": d, **{k: poi[d][k] for k in ("FII", "DII", "Pro", "Client", "TOTAL") if k in poi[d]}} for d in pdates[-25:]]

    # ---- scanner rows
    n5r = lambda n: ret(n5c, T, n)
    secmap = {}
    for name in sorted(sec_names, key=lambda n: len(cons["indices"].get(n, [])) or 999):
        for m in cons["indices"].get(name, []): secmap.setdefault(m, name)
    rows = []
    for s in U:
        a = mat[s]; c = a["close"]; i = E - 1
        if c[i] is None or edates[i] != asof: continue
        hist = [x for x in c if x is not None]
        if len(hist) < 60: continue
        q20 = [x for x in a["qty"][i - 20:i] if x is not None]; t20 = [x for x in a["to"][i - 19:i + 1] if x is not None]
        d20 = [x for x in a["dl"][i - 19:i + 1] if x is not None]
        m20, m50, m200 = sma(c, i, 20), sma(c, i, 50), sma(c, i, 200)
        m50p, m200p = sma(c, i - 5, 50), sma(c, i - 5, 200)
        h20 = [x for x in a["high"][i - 20:i] if x is not None]; l20 = [x for x in a["low"][i - 20:i] if x is not None]
        r63, r126 = ret(c, i, 63), ret(c, i, 126)
        e12, e26 = ema_list(hist, 12), ema_list(hist, 26); macd = [x - y for x, y in zip(e12, e26)]; sig = ema_list(macd, 9)
        p250 = [x for x in c[max(0, i - 250):i] if x is not None]
        brk = bool(h20) and c[i] > max(h20)
        pull = m50 is not None and c[i] > m50 and a["low"][i] is not None and any(m and a["low"][i] <= m * 1.01 and c[i] >= m for m in (m20, m50))
        cons_ = bool(h20 and l20) and (max(h20) - min(l20)) / c[i] <= 0.08 and c[i] >= 0.97 * max(h20) and not brk
        sec = secmap.get(s); sc = secs.get(sec) if sec else None
        sok = None if not sc or sc["rs3m"] is None or sc["pct50"] is None or sc["pct50_5ago"] is None else (sc["rs3m"] > 0 and sc["pct50"] > sc["pct50_5ago"])
        info = cons["stocks"].get(s, {})
        rows.append({"s": s, "n": info.get("name", s), "sec": sec or info.get("industry", ""), "c": round(c[i], 2),
                     "p": None if c[i - 1] is None else round(100 * (c[i] / c[i - 1] - 1), 2),
                     "vr": round(a["qty"][i] / (sum(q20) / len(q20)), 2) if len(q20) >= 15 and a["qty"][i] else None,
                     "adv": round(sum(t20) / len(t20) / 100, 2) if len(t20) >= 15 else None,
                     "rs3": None if r63 is None or n5r(63) is None else round(100 * (r63 - n5r(63)), 2),
                     "rs6": None if r126 is None or n5r(126) is None else round(100 * (r126 - n5r(126)), 2),
                     "m20": m20 and round(m20, 2), "m50": m50 and round(m50, 2), "m200": m200 and round(m200, 2),
                     "u50": None if m50 is None or m50p is None else m50 > m50p, "u200": None if m200 is None or m200p is None else m200 > m200p,
                     "ext": None if not m50 else round(100 * (c[i] / m50 - 1), 2),
                     "brk": brk, "pull": bool(pull), "cons": bool(cons_), "secok": sok,
                     "dl": a["dl"][i], "dl20": round(sum(d20) / len(d20), 1) if len(d20) >= 10 else None,
                     "rsi": rsi(hist[-120:]), "macd": round(macd[-1] - sig[-1], 3),
                     "h52": round(max(p250 + [c[i]]), 2) if len(p250) >= 230 else None, "l52": round(min(p250 + [c[i]]), 2) if len(p250) >= 230 else None,
                     "h20": round(max(h20), 2) if h20 else None, "l20": round(min(l20), 2) if l20 else None,
                     "ph": a["high"][i - 1], "pl": a["low"][i - 1], "pc": c[i - 1],
                     "gap": None if not a["open"][i] or not c[i - 1] else round(100 * (a["open"][i] / c[i - 1] - 1), 2)})
    out["stocks"] = rows

    # ---- options
    out["options"] = options(asof)
    out["sources"] = {"index": "NSE index bhavcopy (ind_close_all)", "equity": "NSE equity bhavcopy (sec_bhavdata_full), split-adjusted",
                      "fo": "NSE F&O bhavcopy (UDiFF)", "participant_oi": "NSE participant-wise OI (fao_participant_oi)",
                      "cash": "NSE FII/DII report (nseindia.in), one session a day; history builds from 16 Dec 2026"}
    json.dump(out, open(P("data", "market.json"), "w"), separators=(",", ":"), default=lambda x: None)
    os.makedirs(P("journal", "market"), exist_ok=True)
    jf = P("journal", "market", "regime.csv"); old = {}
    if os.path.exists(jf): old = {(r["date"], r["instrument"]): r for r in csv.DictReader(open(jf))}
    for nm in ("Nifty 50", "Nifty Bank"):
        sc = out["score"][nm]
        old[(asof, nm)] = {"date": asof, "instrument": nm, "score": sc["score"], "regime": sc["regime"], "missing": " ".join(sc["missing"]), "calc_version": CALC_VERSION}
    with open(jf, "w", newline="") as fh:
        w = csv.DictWriter(fh, ["date", "instrument", "score", "regime", "missing", "calc_version"]); w.writeheader()
        for k in sorted(old): w.writerow(old[k])
    for nm in ("Nifty 50", "Nifty Bank"):
        sc = out["score"][nm]; print(nm, sc["score"], sc["regime"], "missing:", sc["missing"] or "none")
    print("alerts:", [a["type"] for a in A]); print("scanner rows:", len(rows), "breadth universe:", len(U))

# ---------------------------------------------------------------------------------------------------------------- options
def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def npdf(x): return math.exp(-x * x / 2) / math.sqrt(2 * math.pi)
def b76(F, K, T, v, cp):
    if T <= 0 or v <= 0: return None
    d1 = (math.log(F / K) + v * v * T / 2) / (v * math.sqrt(T)); d2 = d1 - v * math.sqrt(T)
    return F * ncdf(d1) - K * ncdf(d2) if cp == "CE" else K * ncdf(-d2) - F * ncdf(-d1)
def iv(price, F, K, T, cp):
    intr = max(0.0, F - K) if cp == "CE" else max(0.0, K - F)
    if price is None or T <= 0 or price <= intr + 0.05: return None
    lo, hi = 0.005, 3.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if b76(F, K, T, mid, cp) > price: hi = mid
        else: lo = mid
    return (lo + hi) / 2
def greeks(F, K, T, v, cp, price):
    d1 = (math.log(F / K) + v * v * T / 2) / (v * math.sqrt(T)); d2 = d1 - v * math.sqrt(T)
    return {"delta": round(ncdf(d1) if cp == "CE" else ncdf(d1) - 1, 3), "gamma": round(npdf(d1) / (F * v * math.sqrt(T)), 6),
            "theta": round(-F * npdf(d1) * v / (2 * math.sqrt(T)) / 365, 2), "vega": round(F * npdf(d1) * math.sqrt(T) / 100, 2),
            "rho": round(-T * price / 100, 3)}

def chain_day(f, date):
    R = {}
    for r in csv.DictReader(open(f)):
        R.setdefault(r["TckrSymb"], []).append(r)
    out = {}
    for sym, rows in R.items():
        lot = lambda r: float(r["NewBrdLotQty"] or 1) or 1
        futs = sorted([r for r in rows if r["FinInstrmTp"] == "IDF"], key=lambda r: r["XpryDt"])
        opts = [r for r in rows if r["FinInstrmTp"] == "IDO" and r["XpryDt"] > date]
        exps = sorted({r["XpryDt"] for r in opts})
        if not exps: continue
        spot = float(opts[0]["UndrlygPric"]) if opts[0]["UndrlygPric"] else None
        allc = sum(float(r["OpnIntrst"] or 0) / lot(r) for r in opts if r["OptnTp"] == "CE"); allp = sum(float(r["OpnIntrst"] or 0) / lot(r) for r in opts if r["OptnTp"] == "PE")
        E_ = []
        for x in exps:
            k = {}
            for r in opts:
                if r["XpryDt"] != x: continue
                kk = float(r["StrkPric"]); L = lot(r)
                k.setdefault(kk, {})[r["OptnTp"]] = {"close": float(r["ClsPric"] or 0) or None, "settle": float(r["SttlmPric"] or 0) or None,
                    "oi": round(float(r["OpnIntrst"] or 0) / L), "doi": round(float(r["ChngInOpnIntrst"] or 0) / L), "vol": float(r["TtlTradgVol"] or 0)}
            both = {K: v for K, v in k.items() if "CE" in v and "PE" in v and v["CE"]["settle"] and v["PE"]["settle"]}
            if not both or not spot: continue
            Kp = min(both, key=lambda K: abs(K - spot)); fwd = Kp + both[Kp]["CE"]["settle"] - both[Kp]["PE"]["settle"]
            Ka = min(both, key=lambda K: abs(K - fwd))
            days = (dt.date.fromisoformat(x) - dt.date.fromisoformat(date)).days; T_ = days / 365
            ivs = [iv(both[Ka][cp]["settle"], fwd, Ka, T_, cp) for cp in ("CE", "PE")] if days > 0 else [None, None]
            ivs = [v for v in ivs if v]; atm = round(100 * sum(ivs) / len(ivs), 2) if ivs else None
            co = sum(v.get("CE", {}).get("oi", 0) for v in k.values()); po = sum(v.get("PE", {}).get("oi", 0) for v in k.values())
            Ks = sorted(k)
            pain = min(Ks, key=lambda S: sum(v.get("CE", {}).get("oi", 0) * max(0, S - K) + v.get("PE", {}).get("oi", 0) * max(0, K - S) for K, v in k.items()))
            mc = max(Ks, key=lambda K: k[K].get("CE", {}).get("oi", 0)); mp = max(Ks, key=lambda K: k[K].get("PE", {}).get("oi", 0))
            E_.append({"expiry": x, "dte": days, "forward": round(fwd, 2), "atm": Ka, "atm_iv": atm, "pcr": round(po / co, 3) if co else None,
                       "call_oi": co, "put_oi": po, "max_pain": pain, "max_call_oi": mc, "max_put_oi": mp, "strikes": k})
        out[sym] = {"spot": spot, "pcr_all": round(allp / allc, 3) if allc else None, "expiries": E_,
                    "futures": [{"expiry": r["XpryDt"], "close": float(r["ClsPric"] or 0), "oi": round(float(r["OpnIntrst"] or 0) / lot(r)), "doi": round(float(r["ChngInOpnIntrst"] or 0) / lot(r))} for r in futs[:3]]}
    return out

def options(asof):
    files = sorted(glob.glob(P("data", "market", "fo", "*.csv")))
    files = [f for f in files if os.path.basename(f)[:10] <= asof]
    if not files: return None
    hist = {"NIFTY": [], "BANKNIFTY": []}; last = None
    for f in files:
        d = os.path.basename(f)[:10]; ch = chain_day(f, d)
        for sym in hist:
            if sym in ch and ch[sym]["expiries"]:
                e = ch[sym]["expiries"][0]
                hist[sym].append({"date": d, "expiry": e["expiry"], "atm_iv": e["atm_iv"], "pcr": e["pcr"], "pcr_all": ch[sym]["pcr_all"], "max_pain": e["max_pain"],
                                  "max_call_oi": e["max_call_oi"], "max_put_oi": e["max_put_oi"], "spot": ch[sym]["spot"]})
        last = (d, ch)
    d, ch = last
    out = {"date": d, "history": hist, "note": "End-of-day only. The nearest expiry shown is the first one after the session (an expiry-day chain is skipped). IV and Greeks are backed out of NSE settlement prices with Black-76 on the put-call-parity forward, interest rate taken as zero; only strikes that traded get an IV.", "symbols": {}}
    for sym, v in ch.items():
        ivh = [h["atm_iv"] for h in hist[sym] if h["atm_iv"]]
        exps = []
        for e in v["expiries"][:4]:
            T_ = e["dte"] / 365; rows = []
            for K in sorted(e["strikes"]):
                if abs(K / e["forward"] - 1) > 0.06: continue
                row = {"k": K}
                for cp in ("CE", "PE"):
                    x = e["strikes"][K].get(cp)
                    if not x: continue
                    g = None
                    if x["vol"] > 0 and e["dte"] > 0:
                        sv = iv(x["settle"], e["forward"], K, T_, cp)
                        if sv: g = {"iv": round(100 * sv, 2), **greeks(e["forward"], K, T_, sv, cp, x["settle"])}
                    row[cp] = {**x, **({"g": g} if g else {})}
                rows.append(row)
            exps.append({k: e[k] for k in e if k != "strikes"} | {"chain": rows})
        cur = v["expiries"][0]["atm_iv"] if v["expiries"] else None
        out["symbols"][sym] = {"spot": v["spot"], "pcr_all": v["pcr_all"], "futures": v["futures"], "expiries": exps,
                               "iv_rank": None if cur is None or len(ivh) < 10 else round(100 * sum(x <= cur for x in ivh) / len(ivh), 1), "iv_sessions": len(ivh),
                               "expiry_list": [e["expiry"] for e in v["expiries"]]}
    return out

if __name__ == "__main__": main()
