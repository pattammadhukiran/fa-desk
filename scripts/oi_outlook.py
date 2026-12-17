"""
Dalal Panchang - oi_outlook.py v1.5 (2026-12-17), calc oi-outlook-1.0. An options-OI reading for each underlying: a lean
(Bullish lean, Bearish lean, Range-bound) and an OI range, from the official NSE F&O bhavcopy only. Used by oi_monitor.py.

The reading uses the conventional writer view of Indian option OI: large put OI below spot is read as support, large call OI
above as resistance. OI does not show who bought and who sold, so this is a positioning reading, not a forecast; the page shows
its own track record next to it.

For one underlying on one session, on the watched expiry (the nearest expiry with at least `min_dte` days left; otherwise the next):
  Range: support = strike with the most put OI at or below the forward, resistance = strike with the most call OI at or above
    it, both within the wide band (walls_in "wide"; else the strike range). Second walls are the next-largest strikes on each side.
  Score, each part -1, 0 or +1 (a part with no data counts 0 and says so):
    skew   S = (P - C)/(P + C) in the wide band: +1 if S >= skew_at, -1 if S <= -skew_at.
    flow   today's OI added in the near band, (dP - dC)/(P + C): +1 if >= flow_at, -1 if <= -flow_at.
    walls  support and resistance strikes against `lookback` sessions earlier, same expiry: +1 for each that moved up,
           -1 for each that moved down, then capped to -1..+1.
    With relative true (the default from v1.5) skew and flow are judged against the same expiry's own last 20 sessions instead
    of fixed levels: +1 at z >= z_at, -1 at z <= -z_at, 0 with under 10 sessions of history. Fixed levels leaned bearish on
    about half of all stocks on 16 Dec 2026, because many stock chains carry more calls than puts as a matter of course.
  Total >= lean_at: Bullish lean. Total <= -lean_at: Bearish lean. Otherwise Range-bound.
Track record (rebuilt each run from the sessions on file): for every earlier session with a next session, whether the next close
(and the close `hold_sessions` later) stayed inside that day's range, and for Bullish and Bearish leans whether the close
`hold_sessions` later was on the side of the lean, against the share of all readings that went up.
"""
import os, sys, json, statistics as st, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
CALC = "oi-outlook-1.0"   # v1.5

def pick_expiry(sday, d, min_dte):
    from oi_monitor import chain
    exps = sorted({x for (x, _, _) in sday["c"] if x > d})
    for x in exps:
        if (dt.date.fromisoformat(x) - dt.date.fromisoformat(d)).days >= min_dte: return x
    return exps[0] if exps else None

def walls(k, F, rng):
    from oi_monitor import chain
    put = sorted([(v["PE"][0], K) for K, v in k.items() if "PE" in v and K <= F and abs(K / F - 1) <= rng / 100 and v["PE"][0] > 0], reverse=True)
    cal = sorted([(v["CE"][0], K) for K, v in k.items() if "CE" in v and K >= F and abs(K / F - 1) <= rng / 100 and v["CE"][0] > 0], reverse=True)
    return put[:2], cal[:2]

def reading(days, D, i, sym, kind, cfg):
    """outlook for sym on session D[i] from the loaded days; None when there is no chain."""
    from oi_monitor import chain, forward
    Oc = cfg["outlook"]; d = D[i]; s = days[d][0].get(sym)
    if not s: return None
    x = pick_expiry(s, d, Oc["min_dte"])
    if not x: return None
    k = chain(s, x); F, _ = forward(k, s["spot"])
    if not F: return None
    near, wide, rng = cfg["band_near_pct"][kind], cfg["band_wide_pct"][kind], cfg["strike_range_pct"][kind]
    pw, cw = walls(k, F, wide if Oc.get("walls_in") == "wide" else rng)
    if not pw or not cw: return None
    def band(lim, t, j): return sum(v[t][j] for K, v in k.items() if t in v and abs(K / F - 1) <= lim / 100)
    P_w, C_w = band(wide, "PE", 0), band(wide, "CE", 0)
    S = (P_w - C_w) / (P_w + C_w) if P_w + C_w else None
    P_n, C_n = band(near, "PE", 0), band(near, "CE", 0)
    flow = (band(near, "PE", 1) - band(near, "CE", 1)) / (P_n + C_n) if P_n + C_n else None
    zS = zf = None
    if Oc.get("relative"):
        hs, hf = [], []
        for jj in range(max(0, i - 20), i):
            sp = days[D[jj]][0].get(sym)
            if not sp: continue
            kp = chain(sp, x)
            if not kp: continue
            Fp, _ = forward(kp, sp["spot"])
            if not Fp: continue
            def bb(lim, t, q): return sum(v[t][q] for K, v in kp.items() if t in v and abs(K / Fp - 1) <= lim / 100)
            a, b = bb(wide, "PE", 0), bb(wide, "CE", 0)
            if a + b: hs.append((a - b) / (a + b))
            a2, b2 = bb(near, "PE", 0), bb(near, "CE", 0)
            if a2 + b2: hf.append((bb(near, "PE", 1) - bb(near, "CE", 1)) / (a2 + b2))
        if S is not None and len(hs) >= 10 and st.pstdev(hs) > 0: zS = (S - st.mean(hs)) / st.pstdev(hs)
        if flow is not None and len(hf) >= 10 and st.pstdev(hf) > 0: zf = (flow - st.mean(hf)) / st.pstdev(hf)
    parts, why = {}, []
    if Oc.get("relative"):
        parts["skew"] = 0 if zS is None else 1 if zS >= Oc["z_at"] else -1 if zS <= -Oc["z_at"] else 0
        parts["flow"] = 0 if zf is None else 1 if zf >= Oc["z_at"] else -1 if zf <= -Oc["z_at"] else 0
        za = Oc["z_at"]
        why.append("skew: under 10 sessions of history" if zS is None else
                   ("more put-heavy than usual" if zS >= za else "more call-heavy than usual" if zS <= -za else "skew about usual")
                   + f" (S {S:+.2f}, {zS:+.1f} sd vs this expiry's last sessions)")
        why.append("today's additions: under 10 sessions of history" if zf is None else
                   ("puts added more than usual near spot" if zf >= za else "calls added more than usual near spot" if zf <= -za else "near-spot additions about usual")
                   + f" ({100 * flow:+.1f}% of near OI, {zf:+.1f} sd)")
    elif S is None: parts["skew"] = 0; why.append("skew: no data")
    else:
        parts["skew"] = 1 if S >= Oc["skew_at"] else -1 if S <= -Oc["skew_at"] else 0
        why.append(f"skew {S:+.2f} ({'put-heavy' if parts['skew'] > 0 else 'call-heavy' if parts['skew'] < 0 else 'balanced'})")
    if Oc.get("relative"): pass
    elif flow is None: parts["flow"] = 0; why.append("today's flow: no data")
    elif True:
        parts["flow"] = 1 if flow >= Oc["flow_at"] else -1 if flow <= -Oc["flow_at"] else 0
        why.append(f"near spot today {'puts' if flow > 0 else 'calls'} added more ({100 * flow:+.1f}% of near OI)" if parts["flow"] else f"near-spot additions even ({100 * flow:+.1f}%)")
    j = i - Oc["lookback"]; parts["walls"] = 0; prev = None
    if j >= 0 and days[D[j]][0].get(sym):
        sp = days[D[j]][0][sym]; kp = chain(sp, x)
        Fp, _ = forward(kp, sp["spot"]) if kp else (None, False)
        if Fp:
            ppw, pcw = walls(kp, Fp, wide if Oc.get("walls_in") == "wide" else rng)
            if ppw and pcw:
                prev = (ppw[0][1], pcw[0][1])
                mv = (pw[0][1] > prev[0]) - (pw[0][1] < prev[0]) + (cw[0][1] > prev[1]) - (cw[0][1] < prev[1])
                parts["walls"] = max(-1, min(1, mv))
                why.append(f"support {prev[0]:,.0f} -> {pw[0][1]:,.0f}, resistance {prev[1]:,.0f} -> {cw[0][1]:,.0f} over {Oc['lookback']} sessions")
    if prev is None: why.append(f"walls: no {Oc['lookback']}-session history for this expiry")
    tot = sum(parts.values())
    lab = "Bullish lean" if tot >= Oc["lean_at"] else "Bearish lean" if tot <= -Oc["lean_at"] else "Range-bound"
    return {"date": d, "expiry": x, "spot": s["spot"], "forward": round(F, 2), "label": lab, "score": tot, "parts": parts,
            "support": pw[0][1], "support_oi": round(pw[0][0]), "support2": pw[1][1] if len(pw) > 1 else None,
            "resistance": cw[0][1], "resistance_oi": round(cw[0][0]), "resistance2": cw[1][1] if len(cw) > 1 else None,
            "skew": None if S is None else round(S, 4), "flow_pct": None if flow is None else round(100 * flow, 2), "why": why}

def run(days, D, today_syms, kinds, cfg):
    """today's reading per underlying and the track record over the sessions on file."""
    Oc = cfg["outlook"]; h = Oc["hold_sessions"]; last = len(D) - 1
    now = {s: r for s in today_syms if (r := reading(days, D, last, s, kinds[s], cfg))}
    tr = {"index": [], "stock": []}
    for i in range(Oc["lookback"], last):
        for s in today_syms:
            r = reading(days, D, i, s, kinds[s], cfg)
            if not r: continue
            nx = days[D[i + 1]][0].get(s); nh = days[D[min(i + h, last)]][0].get(s) if i + h <= last else None
            if not nx or not nx["spot"]: continue
            rec = {"sym": s, "date": D[i], "label": r["label"], "spot": r["spot"], "lo": r["support"], "hi": r["resistance"],
                   "c1": nx["spot"], "ch": nh["spot"] if nh else None}
            tr[kinds[s]].append(rec)
    def summary(R):
        if not R: return None
        inside1 = [r["lo"] <= r["c1"] <= r["hi"] for r in R]
        Rh = [r for r in R if r["ch"] is not None]
        insideh = [r["lo"] <= r["ch"] <= r["hi"] for r in Rh]
        up = [r["ch"] > r["spot"] for r in Rh]
        out = {"readings": len(R), "sessions": len({r["date"] for r in R}), "first": min(r["date"] for r in R), "last": max(r["date"] for r in R),
               "inside_next_pct": round(100 * sum(inside1) / len(inside1), 1),
               "inside_h_pct": round(100 * sum(insideh) / len(insideh), 1) if insideh else None, "h_readings": len(Rh),
               "base_up_pct": round(100 * sum(up) / len(up), 1) if up else None, "leans": {}}
        for lab, want in (("Bullish lean", True), ("Bearish lean", False)):
            L = [r for r in Rh if r["label"] == lab]
            out["leans"][lab] = {"n": len(L), "right_pct": round(100 * sum((r["ch"] > r["spot"]) == want for r in L) / len(L), 1) if L else None}
        rb = [r for r in Rh if r["label"] == "Range-bound"]
        out["leans"]["Range-bound"] = {"n": len(rb), "inside_pct": round(100 * sum(r["lo"] <= r["ch"] <= r["hi"] for r in rb) / len(rb), 1) if rb else None}
        return out
    track = {k: summary(v) for k, v in tr.items()}
    track["by_symbol"] = {}
    for s in ("NIFTY", "BANKNIFTY"):
        R = [r for r in tr["index"] if r["sym"] == s]
        if R: track["by_symbol"][s] = summary(R)
    return now, track
