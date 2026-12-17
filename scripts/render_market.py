"""Dalal Panchang - render_market.py v0.9 (2026-12-16), v1.4 OI monitor block (2026-12-17). HTML for the Market tab (the Dariya features), from data/market.json.
Kept apart from the astro calls. Static tables are written here; the scanner, stock lookup, option chain, trade plan,
signal log and settings run on the page's script and save only in the browser (localStorage, prefix daamdasha.)."""
import json, os, html, math, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = lambda x: html.escape(str(x), quote=True)
COMPLY = "Research and education only. Market data may be delayed or revised. Use independent judgment, technical analysis, price action, and risk management."

def fd(d): return dt.date.fromisoformat(d).strftime("%d %b %Y")
def n(x, d=2, suf=""):
    return '<span class="mut">no data</span>' if x is None else f"{x:,.{d}f}{suf}"
def sg(x, d=2, suf=""):
    if x is None: return '<span class="mut">no data</span>'
    return f'<span class="{"up" if x > 0 else "dn" if x < 0 else ""}">{x:+,.{d}f}{suf}</span>'
def pc(x, d=2): return sg(None if x is None else 100 * x, d, "%")
def tbl(head, rows, cls="stack"):
    return (f'<div class="tw"><table class="{cls}"><thead><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>"
            + ("".join(rows) or f'<tr><td colspan="{len(head)}" class="mut">No data available for this date.</td></tr>') + "</tbody></table></div>")
def rchip(lab):
    return f'<span class="chip {"bu" if lab == "Risk-On" else "be" if lab == "Risk-Off" else "st" if lab == "Neutral" else "np"}">{E(lab or "No data")}</span>'

def line(series, cols, h=150, w=640, labels=None):
    """series: [[date, y1, y2...]]; draws each y column as a line on one scale. Colours come from CSS classes."""
    pts = [r for r in series if r[1] is not None]
    if len(pts) < 2: return '<p class="mut small">No data available for this chart.</p>'
    ys = [v for r in pts for v in r[1:] if v is not None]; lo, hi = min(ys), max(ys); sp = (hi - lo) or 1
    X = lambda i: 4 + i * (w - 8) / (len(pts) - 1); Y = lambda v: 6 + (h - 12) * (1 - (v - lo) / sp)
    paths = []
    for j in range(1, len(pts[0])):
        d = " ".join(f'{"M" if k == 0 or pts[k - 1][j] is None else "L"}{X(k):.1f},{Y(r[j]):.1f}' for k, r in enumerate(pts) if r[j] is not None)
        paths.append(f'<path class="{cols[j - 1]}" d="{d}"/>')
    lg = "".join(f'<span><i class="{c}"></i>{E(l)}</span>' for c, l in zip(cols, labels or []))
    return (f'<figure class="lc"><svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" role="img" aria-label="{E(", ".join(labels or []))}">{"".join(paths)}</svg>'
            f'<figcaption><span class="mut">{fd(pts[0][0])} to {fd(pts[-1][0])} · low {lo:,.2f}, high {hi:,.2f}</span>{lg}</figcaption></figure>')

def comp_block(sc):
    rows = []
    for c in sc["components"]:
        head = f'<b>{c["component"].capitalize()}</b> <span class="mut">weight {c["weight"]}</span>'
        if not c["available"]:
            rows.append(f'<tr><td>{head}</td><td colspan="3" class="mut">Insufficient data. {E(c["explanation"])}</td></tr>')
        for r in c["rules"]:
            raw = r["raw"]
            rawt = ", ".join(f"{k} {v}" for k, v in raw.items()) if isinstance(raw, dict) else ("" if raw is None else str(raw))
            pts = '<span class="mut">no data</span>' if not r["available"] else f'{r["points"]:+g} <span class="mut">of {r["min"]:+g} to {r["max"]:+g}</span>'
            rows.append(f'<tr><td>{head if c["available"] and r is c["rules"][0] else ""}<div class="small">{E(r["rule"])}</div></td><td>{pts}</td>'
                        f'<td class="small">{E(r["explanation"])}<span class="mut"> Raw: {E(rawt or "none")}. Rule: {E(r["threshold"] or "n/a")}.</span></td>'
                        + (f'<td>{c["points"]:+g} pts → {c["contribution"]:.1f} of {c["weight"]}</td></tr>' if r is c["rules"][-1] and c["available"] else '<td></td></tr>'))
    return tbl(["Component and rule", "Points", "Raw value, explanation", "Contribution"], rows, "stack mscore")

# ---------------------------------------------------------------- v1.4 OI monitor (data/market/oi_monitor.json, oi_monitor.py)
FLAB = {"CE": "Call", "PE": "Put"}
def profile_svg(e, flags):
    pr = e.get("profile") or []
    if not pr: return '<p class="mut small">No strike profile for this expiry.</p>'
    mx = max(max(r[1], r[3]) for r in pr) or 1; rh, w, mid = 12, 640, 320; half = 250
    fl = {(f["strike"], f["side"]) for f in flags}
    g = []
    for i, (K, co, cd, po, pd) in enumerate(pr):
        y = 4 + i * rh
        def bar(oi, d, side):
            L = half * oi / mx; A = half * max(d, 0) / mx
            x0 = mid + 34 if side == "CE" else mid - 34 - L
            s = f'<rect class="pf-{side}" x="{x0:.1f}" y="{y}" width="{L:.1f}" height="{rh - 3}"/>'
            if A > 0.3:
                xa = mid + 34 + L - A if side == "CE" else mid - 34 - L
                s += f'<rect class="pf-{side} pf-add" x="{xa:.1f}" y="{y}" width="{A:.1f}" height="{rh - 3}"/>'
            if (K, side) in fl:
                xm = (mid + 34 + L + 4) if side == "CE" else (mid - 34 - L - 10)
                s += f'<text class="pf-f" x="{xm:.1f}" y="{y + rh - 4}">◆</text>'
            return s
        atm = ' class="pf-atm"' if abs(K - e["forward"]) == min(abs(r[0] - e["forward"]) for r in pr) else ""
        g.append(bar(po, pd, "PE") + bar(co, cd, "CE") + f'<text{atm} x="{mid}" y="{y + rh - 4}" text-anchor="middle">{K:,.0f}</text>')
    h = 8 + len(pr) * rh
    return (f'<figure class="pf"><svg viewBox="0 0 {w} {h}" role="img" aria-label="Open interest by strike, puts left, calls right">{"".join(g)}</svg>'
            f'<figcaption><span><i class="pf-PE"></i>Put OI (left)</span><span><i class="pf-CE"></i>Call OI (right)</span>'
            f'<span>darker end: OI added today</span><span>◆ flagged strike</span><span class="mut">bold strike: nearest the forward {e["forward"]:,.2f}</span></figcaption></figure>')

def outlook_block(O):
    """v1.5: lean and OI range per underlying, with the reading's own track record."""
    R, T, Oc = O.get("outlook") or {}, O.get("track") or {}, O["config"].get("outlook", {})
    if not R: return '<h3>Outlook from open interest</h3><p class="mut">No outlook for this session (no data).</p>'
    def pc(x): return "n/a" if x is None else f"{x:.0f}%"
    def chip(l): return f'<span class="chip {"bu" if l == "Bullish lean" else "be" if l == "Bearish lean" else "st"}">{E(l)}</span>'
    def rng(r):
        s2 = f' <span class="mut">(next {r["support2"]:,.0f} / {r["resistance2"]:,.0f})</span>' if r.get("support2") and r.get("resistance2") else ""
        return f'{r["support"]:,.0f} to {r["resistance"]:,.0f}{s2}'
    def row(s, r):
        return (f'<tr><td><b>{E(s)}</b></td><td>{chip(r["label"])} <span class="mut">({r["score"]:+d})</span></td><td>{rng(r)}</td>'
                f'<td>{n(r["spot"])}</td><td>{fd(r["expiry"])}</td><td class="small">{E("; ".join(r["why"]))}</td></tr>')
    H = ["Underlying", "Lean (score)", "OI range: support to resistance", "Spot", "Expiry read", "Why"]
    order = {"NIFTY": 0, "BANKNIFTY": 1, "FINNIFTY": 2, "MIDCPNIFTY": 3}
    idx = sorted([(s, r) for s, r in R.items() if s in order], key=lambda x: order[x[0]])
    stk = sorted([(s, r) for s, r in R.items() if s not in order])
    def trk(t, who):
        if not t: return f"<li>{who}: no track record yet.</li>"
        L = t["leans"]; b, e, g = L["Bullish lean"], L["Bearish lean"], L["Range-bound"]
        return (f'<li>{who} ({t["readings"]} readings, {fd(t["first"])} to {fd(t["last"])}): the next close stayed inside the range {pc(t["inside_next_pct"])} of the time, '
                f'the close {Oc.get("hold_sessions", 3)} sessions later {pc(t["inside_h_pct"])}. Range-bound readings held inside {pc(g["inside_pct"])} (n={g["n"]}). '
                f'Bullish leans were right {pc(b["right_pct"])} (n={b["n"]}), Bearish leans {pc(e["right_pct"])} (n={e["n"]}), against {pc(t["base_up_pct"])} of all readings that went up.</li>')
    BS = T.get("by_symbol", {})
    out = (f'<h3>Outlook from open interest</h3>'
           f'<p class="mut small">A positioning reading, not a forecast. The range is the strike with the most put OI below the forward (support) to the strike with the most call OI above it (resistance). '
           f'The lean adds three parts, each −1, 0 or +1: skew and today\'s near-spot additions against what is usual for that expiry, and whether the two walls moved up or down over {Oc.get("lookback", 5)} sessions. '
           f'Score ≥ {Oc.get("lean_at", 2)} is a Bullish lean, ≤ −{Oc.get("lean_at", 2)} a Bearish lean, otherwise Range-bound. '
           f'<b>So far the ranges have held far more often than the leans have been right; the leans have done no better than a coin toss.</b></p>'
           + '<h4>Indices</h4>' + tbl(H, [row(s, r) for s, r in idx]))
    if stk:
        bu = [(s, r) for s, r in stk if r["label"] == "Bullish lean"]; be = [(s, r) for s, r in stk if r["label"] == "Bearish lean"]
        out += (f'<h4>F&amp;O stocks: {len(bu)} Bullish lean, {len(be)} Bearish lean, {len(stk) - len(bu) - len(be)} Range-bound</h4>'
                + tbl(H, [row(s, r) for s, r in bu + be])
                + f'<details><summary>All {len(stk)} stocks</summary>' + tbl(H, [row(s, r) for s, r in stk]) + '</details>')
    out += ('<details open><summary>Track record so far (rebuilt every run from the sessions on file)</summary><ul class="small">'
            + trk(BS.get("NIFTY"), "Nifty 50") + trk(BS.get("BANKNIFTY"), "Bank Nifty") + trk(T.get("index"), "All four indices") + trk(T.get("stock"), "F&amp;O stocks")
            + '</ul></details>')
    return out

def oi_block():
    f = os.path.join(ROOT, "data", "market", "oi_monitor.json")
    if os.path.exists(os.path.join(ROOT, "config", "oi_monitor_off")): return ""
    if not os.path.exists(f): return '<h3>OI skew and unusual strikes</h3><p class="mut">No OI monitor file yet; it is built in the evening run.</p>'
    O = json.load(open(f)); C = O["config"]; A, SK, BU = C["accumulation"], C["skew"], C["buildup"]
    U, FL = O["underlyings"], O["flags"]
    def lab(x): return '<span class="mut">no data</span>' if not x else f"<b>{E(x)}</b>"
    def zc(x): return '<span class="mut">n/a</span>' if x is None else (f"<b>{x:+.2f}</b>" if abs(x) >= SK["z_flag"] else f"{x:+.2f}")
    def srow(sym, e, kind):
        return (f'<tr><td><b>{E(sym)}</b></td><td>{fd(e["expiry"])} <span class="mut">({e["dte"]} d)</span></td><td>{n(e["forward"])}</td>'
                f'<td>{n(e["pcr"])}</td><td>{n(e["pcr_near"])}</td><td>{n(e["pcr_wide"])}</td><td>{sg(e["skew"], 3)} {lab(e["skew_label"])}</td>'
                f'<td>{sg(e["skew_d1"], 3)} / {sg(e["skew_d5"], 3)}</td><td>{zc(e["skew_z"])} <span class="mut">({e["skew_sessions"]})</span></td>'
                f'<td>{sg(e["put_centre_pct"], 2, "%")} / {sg(e["call_centre_pct"], 2, "%")}</td></tr>')
    sh = ["Underlying", "Expiry", "Forward", "PCR all", "PCR near", "PCR wide", "Skew S", "S change day / 5 sessions", "Skew z (sessions)", "Put / call OI centre vs forward"]
    idx = [(s, u) for s, u in U.items() if u["kind"] == "index"]
    order = {"NIFTY": 0, "BANKNIFTY": 1, "FINNIFTY": 2, "MIDCPNIFTY": 3}
    idx.sort(key=lambda x: order.get(x[0], 9))
    irows = [srow(s, e, "index") for s, u in idx for e in u["expiries"]]
    stk = [(s, u["expiries"][0]) for s, u in U.items() if u["kind"] == "stock" and u["expiries"]]
    def frow(x):
        then = f' <span class="mut">(was {x["oi_share_then_pct"]:.2f}%)</span>' if "oi_share_then_pct" in x else ""
        return (f'<tr><td><b>{E(x["symbol"])}</b></td><td>{fd(x["expiry"])}</td><td>{x["strike"]:,.2f}'.rstrip("0").rstrip(".") + f' <span class="mut">{sg(x["dist_pct"], 2, "%")}</span></td>'
                f'<td>{FLAB[x["side"]]}</td><td>{", ".join("<b>" + E(g) + "</b>" if "accumulation" in g or "Large" in g else E(g) for g in x.get("flags", [x["flag"]]))}</td>'
                f'<td>{x["oi"]:,}</td><td>{sg(x["doi"], 0)} <span class="mut">({x["share_pct"]:+.2f}% of side)</span></td>'
                f'<td>{zc(x["z"])} <span class="mut">({x["baseline_sessions"]})</span></td><td>{zc(x["chain_z"])}</td>'
                f'<td>{x["oi_share_pct"]:.2f}%{then}</td><td>{x["vol"]:,}</td></tr>')
    fh = ["Underlying", "Expiry", "Strike (vs forward)", "Side", "Flag", "OI", "OI change today", "z vs own history (sessions)", "z vs chain today", "Share of side OI", "Volume"]
    fi = [x for x in FL if x["kind"] == "index"]; fs = [x for x in FL if x["kind"] == "stock"]
    prof = ""
    for sym, lbl in (("NIFTY", "Nifty 50"), ("BANKNIFTY", "Bank Nifty")):
        u = U.get(sym)
        if not u or not u["expiries"]: prof += f'<p class="mut small">{lbl}: no strike profile (no data).</p>'; continue
        e = u["expiries"][0]
        prof += (f'<details{" open" if sym == "NIFTY" else ""}><summary>{lbl} open interest by strike, expiry {fd(e["expiry"])}, within ±{C["band_wide_pct"]["index"]:g}% of the forward</summary>'
                 + profile_svg(e, [x for x in fi if x["symbol"] == sym and x["expiry"] == e["expiry"]]) + "</details>")
    out = outlook_block(O) + (f'<h3>OI skew and unusual strikes</h3>'
           f'<p class="mut small">From the NSE F&amp;O bhavcopy of {fd(O["date"])} (last {len(O["sessions"])} sessions used, calc {E(O["calc"])}). '
           f'OI is in contracts. It shows how much is open at a strike, not who is long or short, so it is positioning, not a call. '
           + E(" ".join(O["missing"])) + '</p>' + prof
           + '<h4>Skew, indices</h4>' + tbl(sh, irows)
           + f'<h4>Flagged strikes, indices ({len(fi)})</h4>' + tbl(fh, [frow(x) for x in fi]))
    if not O.get("stock_file"):
        out += '<h4>F&amp;O stocks</h4><p class="mut">Stock options are missing for this session (no stock F&amp;O file on record), not zero.</p>'
    else:
        top = lambda rev: sorted([x for x in stk if x[1]["skew"] is not None], key=lambda x: x[1]["skew"], reverse=rev)[:10]
        shifts = sorted([x for x in stk if x[1]["skew_shift"]], key=lambda x: -abs(x[1]["skew_z"]))
        out += (f'<h4>Flagged strikes, F&amp;O stocks ({len(fs)})</h4>' + tbl(fh, [frow(x) for x in fs[:40]])
                + (f'<details><summary>All {len(fs)} stock flags</summary>' + tbl(fh, [frow(x) for x in fs[40:]]) + '</details>' if len(fs) > 40 else "")
                + f'<h4>Stock skew shifts (|z| ≥ {SK["z_flag"]:g}): {len(shifts)}</h4>' + tbl(sh, [srow(s, e, "stock") for s, e in shifts])
                + '<h4>Most put-heavy stocks (nearest expiry, wide band)</h4>' + tbl(sh, [srow(s, e, "stock") for s, e in top(True)])
                + '<h4>Most call-heavy stocks</h4>' + tbl(sh, [srow(s, e, "stock") for s, e in top(False)])
                + f'<details><summary>All {len(stk)} F&amp;O stocks</summary>' + tbl(sh, [srow(s, e, "stock") for s, e in sorted(stk)]) + '</details>')
    bi, bs = C["band_near_pct"], C["band_wide_pct"]
    def ks(v, suf="%"): return f'{v["index"]:g}{suf} (indices) / {v["stock"]:g}{suf} (stocks)'
    out += (f'<details><summary>How these are worked out (rules in force)</summary><ul class="small">'
            f'<li>Expiries: indices the nearest {C["expiries"]["index"]} after the session, stocks the nearest {C["expiries"]["stock"]}. Forward = strike nearest spot + call settle − put settle (put-call parity).</li>'
            f'<li>PCR all = put OI ÷ call OI over every strike. PCR near and wide use only strikes within ±{bi["index"]:g}% and ±{bs["index"]:g}% of the forward for indices, ±{bi["stock"]:g}% and ±{bs["stock"]:g}% for stocks.</li>'
            f'<li>Skew S = (put OI − call OI) ÷ (put OI + call OI) in the wide band, −1 to +1. Put-heavy at S ≥ {SK["label_at"]:.2f} (PCR ≥ {(1 + SK["label_at"]) / (1 - SK["label_at"]):.2f}), call-heavy at S ≤ −{SK["label_at"]:.2f}, else balanced. '
            f'Skew z compares today\'s S with the same expiry\'s last {SK["z_window"]} sessions (needs {SK["z_min_sessions"]}); |z| ≥ {SK["z_flag"]:g} is a skew shift (bold).</li>'
            f'<li>OI centre: OI-weighted average strike of puts and of calls within ±{C["strike_range_pct"]["index"]:g}% (indices) or ±{C["strike_range_pct"]["stock"]:g}% (stocks) of the forward, as % from the forward.</li>'
            f'<li>Each strike\'s OI change is taken as a share of that expiry\'s total OI on the same side (calls or puts), so the normal rise of every strike as expiry nears does not count. '
            f'z vs own history: that share against the same contract\'s last {A["window"]} sessions (needs {A["min_sessions"]}), robust z = (share − median) ÷ max(1.4826 × MAD, {A["scale_floor_pct"]:g} points). '
            f'z vs chain today: the OI change against the other strikes in range on the same side today, robust z with a floor of {A["scale_floor_pct"]:g}% of the side total.</li>'
            f'<li>Strong accumulation: both z ≥ {A["z_strong"]:g} and OI change ≥ {ks(A["share_strong_pct"])} of the side. Unusual accumulation: both z ≥ {A["z"]:g} and ≥ {ks(A["share_pct"])}. '
            f'Unusual unwinding: both z ≤ −{A["z"]:g} and ≤ −({ks(A["share_pct"])}). Under {A["min_sessions"]} sessions of history: only z vs chain ≥ {A["z_strong"]:g} and ≥ {ks(A["no_baseline_share_pct"])}, marked short history.</li>'
            f'<li>Steady build-up: OI rose on at least {BU["up_days"]} of the last {BU["sessions"]} sessions, the strike now holds ≥ {ks(BU["share_pct"])} of the side\'s OI, and that share is ≥ {ks(BU["growth"], "×")} what it was {BU["sessions"]} sessions ago (or the strike is new).</li>'
            f'<li>No strike is flagged when that expiry\'s calls (or puts) hold fewer than {A["min_side_oi"]:,} contracts in all: too thin to judge.</li>'
            f'<li>End-of-day only. A missing file leaves the day out; nothing is filled in. Thresholds live in config/oi_monitor.json.</li></ul></details>')
    return out

def build():
    f = os.path.join(ROOT, "data", "market.json")
    if os.path.exists(os.path.join(ROOT, "config", "market_off")) or not os.path.exists(f): return "", "", "", None
    M = json.load(open(f)); asof = M["asof"]
    S50, SBK = M["score"]["Nifty 50"], M["score"]["Nifty Bank"]
    I50, IBK = M["indices"]["Nifty 50"], M["indices"]["Nifty Bank"]; V = M["vix"]; B = M["breadth"][-1] if M["breadth"] else {}
    cash = M["cash"]; poi = M["participant_oi"]; O = M.get("options") or {}
    def scard(nm, sc):
        miss = ", ".join(sc["missing"]) or "none"
        return (f'<div><span>{E(nm)} regime</span><b>{"no data" if sc["score"] is None else math.floor(sc["score"])}<small>/100</small> {rchip(sc["regime"])}</b>'
                f'<span>Missing: {E(miss)}</span></div>')
    figs = (scard("Nifty 50", S50) + scard("Bank Nifty", SBK)
            + f'<div><span>India VIX</span><b>{n(V["close"])}</b><span>5-day {pc(V["change_5d"], 1)}, 1-year percentile {n(V["pct_1y"], 0)}</span></div>'
            + f'<div><span>Breadth, tracked stocks</span><b>{B.get("adv", "–")} / {B.get("dec", "–")}</b><span>A/D {n(B.get("adr"))}, above 50-DMA {n(B.get("pct50"), 1, "%")}</span></div>'
            + (f'<div><span>FII / DII cash, {fd(cash[-1]["date"])}</span><b>{sg(cash[-1]["fii"]["net"], 0)} / {sg(cash[-1]["dii"]["net"], 0)}</b><span>₹ crore net, provisional</span></div>' if cash else
               '<div><span>FII / DII cash</span><b class="mut">no data</b><span>Not on file yet</span></div>'))
    al = [f'<tr><td><b>{E(a["type"])}</b><div class="small mut">{E(a["severity"])} severity</div></td><td class="small">{E(a["explanation"])}<div class="mut">{E(", ".join(f"{k} {v}" for k, v in a["values"].items()))}</div></td><td>{E(a["action"])}</td></tr>' for a in M["alerts"]]
    rh = M["regime_history"]
    hist_rows = [f'<tr><td>{fd(a["date"])}</td><td>{n(a["score"], 1)} {rchip(a["regime"])}</td><td>{n(b["score"], 1)} {rchip(b["regime"])}</td><td class="small mut">{E(", ".join(a["missing"]) or "none")}</td></tr>'
                 for a, b in list(zip(rh["Nifty 50"], rh["Nifty Bank"]))[::-1][:15]]
    pulse = f'''<p class="note">{E(COMPLY)} Decision support, not signals. This tab never changes an astro call, and the astro calls never feed it.</p>
<p class="mut small">NSE close of {fd(asof)}. Calculation {E(M["calc_version"])}. Sources: {E("; ".join(M["sources"].values()))}.</p>
<div class="figs">{figs}</div>
<h3>Divergence alerts</h3>{tbl(["Alert", "What and values", "Suggested action"], al) if al else '<p class="mut">No alert fired on this session.</p>'}
<p class="mut small">{E(M["alert_thresholds"])} FII cash and futures alerts need the FII/DII figure for the session.</p>
<div class="cols"><div><h3>Nifty 50 score, rule by rule</h3>{comp_block(S50)}</div><div><h3>Bank Nifty score, rule by rule</h3>{comp_block(SBK)}</div></div>
<h3>Regime, last 15 sessions</h3>{tbl(["Session", "Nifty 50", "Bank Nifty", "Missing components"], hist_rows)}
<p class="mut small">Scores before 16 Dec 2026 have no FII/DII cash figures on file, so the institutional component is excluded and the score rescaled over 90. Logged each run in journal/market/regime.csv.</p>
<details><summary>How the score is built, and where the spec had to be interpreted</summary><div class="dbody">
<p class="small">Weights: trend 30, breadth 25, volatility and risk 20, momentum leadership 15, institutional 10 (STEP1 §6). Points per rule follow STEP2 §4. Each component is scaled as weight × (points − min) / (max − min); a component with no data is left out and the total is divided by the weight that has data. Bands: 70 and above Risk-On, 45 to 69 Neutral, below 45 Risk-Off. PCR, crude, US yields and FII futures ratios are context only, as the spec says.</p>
<ul class="small">{"".join(f"<li>{E(x)}</li>" for x in M["interpretations"])}</ul></div></details>'''

    def irow(lbl, a, b, f=n):
        return f"<tr><td>{lbl}</td><td>{f(a)}</td><td>{f(b)}</td></tr>"
    nb = tbl(["", "Nifty 50", "Bank Nifty"], [
        irow("Close", I50["close"], IBK["close"]), irow("Change", I50["pct"], IBK["pct"], lambda x: sg(x, 2, "%")),
        irow("Open / high / low", None, None, lambda x: "") .replace("<td></td><td></td>", f'<td>{n(I50["open"])} / {n(I50["high"])} / {n(I50["low"])}</td><td>{n(IBK["open"])} / {n(IBK["high"])} / {n(IBK["low"])}</td>'),
        irow("Turnover, ₹ cr", I50["turnover_cr"], IBK["turnover_cr"], lambda x: n(x, 0)),
        irow("20-DMA", I50["dma20"], IBK["dma20"]), irow("50-DMA", I50["dma50"], IBK["dma50"]), irow("200-DMA", I50["dma200"], IBK["dma200"]),
        irow("20-day return", I50["r20"], IBK["r20"], pc), irow("50-day return", I50["r50"], IBK["r50"], pc), irow("100-day return", I50["r100"], IBK["r100"], pc),
        irow("ADX(14)", I50["adx14"], IBK["adx14"], lambda x: n(x, 1)),
        irow("3-month RS vs Nifty 500, points", I50["rs3m_vs_n500"], IBK["rs3m_vs_n500"], lambda x: sg(x)),
        irow("Previous high / low / close", None, None, lambda x: "").replace("<td></td><td></td>", f'<td>{n(I50["prev"]["high"])} / {n(I50["prev"]["low"])} / {n(I50["prev"]["close"])}</td><td>{n(IBK["prev"]["high"])} / {n(IBK["prev"]["low"])} / {n(IBK["prev"]["close"])}</td>'),
        irow("250-session closing high / low", None, None, lambda x: "").replace("<td></td><td></td>", f'<td>{n(I50["high52"])} / {n(I50["low52"])}</td><td>{n(IBK["high52"])} / {n(IBK["low52"])}</td>'),
        irow("India VIX / realised vol (20)", None, None, lambda x: "").replace("<td></td><td></td>", f'<td colspan="2">{n(V["close"])} / {n(V["rv20"], 1, "%")}, VIX 20-day change {pc(V["change_20d"], 1)}</td>')], "stack")
    nvb = f'''<p class="mut small">NSE index bhavcopy, close of {fd(asof)}.</p>{nb}
<div class="cols"><div><h3>Nifty 50 with 50 and 200-DMA, 120 sessions</h3>{line(I50["series"], ["l1", "l2", "l3"], labels=["Close", "50-DMA", "200-DMA"])}</div>
<div><h3>Bank Nifty with 50 and 200-DMA</h3>{line(IBK["series"], ["l1", "l2", "l3"], labels=["Close", "50-DMA", "200-DMA"])}</div></div>
<h3>Bank Nifty ÷ Nifty 50</h3>{line(M["indices"]["ratio"], ["l1"], h=110, labels=["Ratio (rising: Bank Nifty stronger)"])}'''

    BR = M["breadth"]
    brow = [f'<tr><td>{fd(b["date"])}</td><td>{b["adv"]} / {b["dec"]} / {b["unch"]}</td><td>{n(b["adr"])}</td><td>{b["adl"]:+,}</td><td>{n(b["pct20"], 1)} / {n(b["pct50"], 1)} / {n(b["pct200"], 1)}</td>'
            f'<td>{"–" if b["new_highs"] is None else b["new_highs"]} / {"–" if b["new_lows"] is None else b["new_lows"]}</td><td>{n(b["up_vol_cr"], 0)} / {n(b["down_vol_cr"], 0)}</td></tr>' for b in BR[::-1][:20]]
    SE = M["sectors"]
    def srow(nm, x):
        heat = lambda v: "" if v is None else f' style="background:color-mix(in srgb,var({"--bu" if v > 0 else "--be"}) {min(40, abs(v) * 2.5):.0f}%,transparent)"'
        return (f'<tr><td><b>{E(nm.replace("Nifty ", ""))}</b><div class="small mut">{x["kind"]}, {x["members"]} tracked members</div></td><td{heat(x["rs1m"])}>{sg(x["rs1m"])}</td><td{heat(x["rs3m"])}>{sg(x["rs3m"])}'
                f'<div class="small mut">{"improving" if x["rs3m"] is not None and x["rs3m_5ago"] is not None and x["rs3m"] > x["rs3m_5ago"] else "not improving"}</div></td><td{heat(x["rs6m"])}>{sg(x["rs6m"])}</td>'
                f'<td>{n(x["pct50"], 0, "%")} <span class="mut small">({n(x["pct50_5ago"], 0, "%")} 5 sessions ago)</span></td><td>{x["adv"]} / {x["dec"]}</td><td>{sg(x["pct"], 2, "%")}</td></tr>')
    srt = sorted(SE.items(), key=lambda kv: -(kv[1]["rs3m"] if kv[1]["rs3m"] is not None else -1e9))
    sk = M["stocks"]
    def top(key, rev):
        L = sorted([r for r in sk if r[key] is not None and r["adv"] and r["adv"] >= 5], key=lambda r: r[key], reverse=rev)[:20]
        return ", ".join(f'{E(r["s"])} {r[key]:+.1f}' for r in L)
    nh = [r["s"] for r in sk if r["h52"] and r["c"] >= r["h52"]]; nl = [r["s"] for r in sk if r["l52"] and r["c"] <= r["l52"]]
    B5 = M.get("breadth500") or []; IB = M.get("industry_breadth") or {}
    def b5row(b): return (f'<tr><td>{fd(b["date"])}</td><td>{b["adv"]} / {b["dec"]} / {b["unch"]}</td><td>{n(b["adr"])}</td><td>{sg(b.get("ad10"), 1)}</td>'
                          f'<td>{n(b["pct20"], 1)} / {n(b["pct50"], 1)} / {n(b["pct200"], 1)}</td><td>{"–" if b["new_highs"] is None else b["new_highs"]} / {"–" if b["new_lows"] is None else b["new_lows"]}</td></tr>')
    irow = lambda r: (f'<tr><td>{E(r["industry"])}</td><td>{r["n"]}</td><td>{r["adv"]} / {r["dec"]}</td><td>{sg(r["chg"], 2, "%")}</td><td>{n(r["p20"], 0, "%")}</td>'
                      f'<td>{n(r["p50"], 0, "%")}</td><td>{n(r["p200"], 0, "%")}</td><td>{"–" if r["nh"] is None else r["nh"]} / {"–" if r["nl"] is None else r["nl"]}</td></tr>')
    if B5:
        b500 = (f'<h3>Nifty 500 breadth</h3><p class="mut small">The same counts over the official Nifty 500 list ({M["breadth500_universe"]} members priced). Display only: the regime score keeps the tracked universe. A/D 10-day is the average of advances minus declines over the last 10 sessions.</p>'
                + tbl(["Session", "Adv / dec / unch", "A/D ratio", "A/D 10-day", "% above 20 / 50 / 200-DMA", "New 52w highs / lows"], [b5row(b) for b in B5[::-1][:10]])
                + f'<div class="cols"><div><h3>Nifty 500 A/D line and 10-day average</h3>{line([[b["date"], b["adl"]] for b in B5], ["l1"], h=110, labels=["A/D line"])}{line([[b["date"], b["ad10"]] for b in B5 if b.get("ad10") is not None], ["l2"], h=90, labels=["A/D 10-day average"])}</div>'
                + f'<div><h3>% of Nifty 500 above 20, 50 and 200-DMA</h3>{line([[b["date"], b["pct20"], b["pct50"], b["pct200"]] for b in B5], ["l2", "l1", "l3"], h=110, labels=["above 20-DMA", "above 50-DMA", "above 200-DMA"])}</div></div>')
    else:
        b500 = '<p class="mut small">Nifty 500 breadth appears once the official Nifty 500 list has been downloaded on a daily run.</p>'
    if IB.get("rows"):
        b500 += (f'<h3>Breadth by industry, {fd(IB["date"])}</h3><p class="mut small">{"Nifty 500 members" if IB["universe"] == "Nifty 500" else "Tracked stocks"} grouped by NSE&#39;s industry label. Today is the average 1-day change of the members. New highs and lows are new 250-session closing highs and lows. Sorted by % above 50-DMA.</p>'
                 + tbl(["Industry", "Stocks", "Adv / dec", "Today", "> 20-DMA", "> 50-DMA", "> 200-DMA", "New highs / lows"], [irow(r) for r in IB["rows"]]))
    if M.get("gap_days"):
        b500 += f'<p class="mut small">Sessions missing from the stored NSE files before {", ".join(fd(x) for x in M["gap_days"])} (Sunday special sessions). Prices are not split-adjusted across those gaps.</p>'
    bas = f'''<p class="mut small">Breadth is over the {M["breadth_universe"]} stocks Dalal Panchang tracks (members of its 46 NSE indices), from NSE's equity bhavcopy, not all of NSE. Market-cap breadth is not built yet: the tracked list has no market-cap tags.</p>
{tbl(["Session", "Adv / dec / unch", "A/D ratio", "Cum. A/D line", "% above 20 / 50 / 200-DMA", "New 52w highs / lows", "Up / down turnover, ₹ cr"], brow)}
<div class="cols"><div><h3>Cumulative A/D line, 60 sessions</h3>{line([[b["date"], b["adl"]] for b in BR], ["l1"], h=110, labels=["A/D line"])}</div>
<div><h3>% of tracked stocks above 50 and 200-DMA</h3>{line([[b["date"], b["pct50"], b["pct200"]] for b in BR], ["l1", "l3"], h=110, labels=["above 50-DMA", "above 200-DMA"])}</div></div>
{b500}
<h3>Sector and theme strength vs Nifty 500 (percentage points)</h3>
<p class="mut small">Official NSE sector index returns minus Nifty 500 over 1, 3 and 6 months (21, 63, 126 sessions). Breadth columns use the tracked members. Sorted by 3-month strength. Median 3-month strength of the 20 sectors: {sg(M["sector_median_rs3m"])}.</p>
{tbl(["Index", "1 month", "3 months", "6 months", "Above 50-DMA", "Adv / dec today", "Today"], [srow(k, v) for k, v in srt])}
<h3>Strongest and weakest stocks, 6-month RS vs Nifty 500</h3><p class="small mut">Stocks averaging ₹5 cr a day or more.</p>
<p class="small"><b>Strongest 20:</b> {top("rs6", True)}</p><p class="small"><b>Weakest 20:</b> {top("rs6", False)}</p>
<p class="small"><b>New 52-week closing highs today ({len(nh)}):</b> {E(", ".join(nh) or "none")}</p><p class="small"><b>New 52-week closing lows today ({len(nl)}):</b> {E(", ".join(nl) or "none")}</p>'''

    # flows
    crow = [f'<tr><td>{fd(c["date"])}</td><td>{n(c["fii"]["buy"], 0)} / {n(c["fii"]["sell"], 0)}</td><td>{sg(c["fii"]["net"], 0)}</td><td>{n(c["dii"]["buy"], 0)} / {n(c["dii"]["sell"], 0)}</td><td>{sg(c["dii"]["net"], 0)}</td><td>{sg(c["fii"]["net"] + c["dii"]["net"], 0)}</td><td class="small mut">{E(c["source"])}, {E(c["status"])}</td></tr>' for c in cash[::-1]]
    def cumn(k):
        v = [c["fii"]["net"] + c["dii"]["net"] for c in cash[-k:]]
        return sg(sum(v), 0) + ("" if len(v) == k else f' <span class="mut small">({len(v)} of {k} sessions on file)</span>')
    prow = []
    for i, p in enumerate(poi[::-1][:15]):
        prev = poi[::-1][i + 1] if i + 1 < len(poi) else None
        net = lambda x, who: x[who]["Future Index Long"] - x[who]["Future Index Short"] if who in x else None
        def cell(who):
            a = net(p, who); b = net(prev, who) if prev else None
            return f'{sg(a, 0)}' + (f' <span class="small mut">({b and a - b:+,.0f})</span>' if b is not None and a is not None else "")
        f = p.get("FII", {}); t = p.get("TOTAL", {})
        prow.append(f'<tr><td>{fd(p["date"])}</td><td>{cell("FII")}</td><td>{cell("DII")}</td><td>{cell("Pro")}</td><td>{cell("Client")}</td>'
                    f'<td>{sg(f.get("Option Index Call Long", 0) - f.get("Option Index Call Short", 0), 0)} / {sg(f.get("Option Index Put Long", 0) - f.get("Option Index Put Short", 0), 0)}</td>'
                    f'<td>{n(t["Option Index Put Long"] / t["Option Index Call Long"] if t.get("Option Index Call Long") else None, 2)}</td>'
                    f'<td>{sg(f.get("Future Stock Long", 0) - f.get("Future Stock Short", 0), 0)}</td></tr>')
    flows = f'''<h3>FII / DII cash flows, ₹ crore</h3>
<p class="mut small">From NSE's daily FII/DII report, fetched on GitHub each evening (about 5:30 PM IST publish). NSE serves one session at a time, so the history starts on 16 Dec 2026 and grows each day; older days can be added as rows in data/market/fii_dii_backfill.csv in the repo, or entered under Settings here (saved in this browser only). Figures are provisional as NSE publishes them.</p>
<p class="small">Combined net: last session {cumn(1)}, 5 sessions {cumn(5)}, 20 sessions {cumn(20)}.</p>
{tbl(["Session", "FII buy / sell", "FII net", "DII buy / sell", "DII net", "FII + DII", "Source"], crow)}
<div id="mk-manual-flows"></div>
<h3>Participant-wise open interest (contracts)</h3>
<p class="mut small">NSE participant-wise OI file, end of day, about 6 months backfilled. Index futures net = long minus short, with the change on the day in brackets. PCR is all index options, put OI ÷ call OI (TOTAL row). Context, not part of the score except the FII index-futures rule.</p>
{tbl(["Session", "FII index fut net", "DII", "Pro", "Client", "FII index calls / puts net", "Index option PCR", "FII stock fut net"], prow)}'''

    # options (static part; the chain itself is drawn by the script)
    oh = ""
    if O:
        for sym, lbl in (("NIFTY", "Nifty 50"), ("BANKNIFTY", "Bank Nifty")):
            x = O["symbols"].get(sym)
            if not x: oh += f'<p class="mut">No {lbl} options in the F&O file.</p>'; continue
            e = x["expiries"][0]; fu = x["futures"][0] if x["futures"] else None
            fut = (", future " + n(fu["close"])) if fu else ""
            oh += (f'<div class="card"><h3>{lbl} options, nearest expiry {fd(e["expiry"])} ({e["dte"]} days)</h3><div class="figs">'
                   f'<div><span>Spot / forward</span><b>{n(x["spot"])}</b><span>forward {n(e["forward"])}{fut}</span></div>'
                   f'<div><span>ATM IV ({n(e["atm"], 0)} strike)</span><b>{n(e["atm_iv"], 1, "%")}</b><span>IV rank {n(x["iv_rank"], 0)} over {x["iv_sessions"]} sessions</span></div>'
                   f'<div><span>PCR (OI)</span><b>{n(e["pcr"])}</b><span>all expiries {n(x["pcr_all"])}</span></div>'
                   f'<div><span>Max pain</span><b>{n(e["max_pain"], 0)}</b><span>call wall {n(e["max_call_oi"], 0)}, put wall {n(e["max_put_oi"], 0)}</span></div></div>'
                   + tbl(["Expiry", "Days", "Forward", "ATM IV", "PCR", "Max pain", "Call OI wall", "Put OI wall"],
                         [f'<tr><td>{fd(y["expiry"])}</td><td>{y["dte"]}</td><td>{n(y["forward"])}</td><td>{n(y["atm_iv"], 1, "%")}</td><td>{n(y["pcr"])}</td><td>{n(y["max_pain"], 0)}</td><td>{n(y["max_call_oi"], 0)}</td><td>{n(y["max_put_oi"], 0)}</td></tr>' for y in x["expiries"]])
                   + "</div>")
            hh = O["history"].get(sym, [])
            oh += f'<details><summary>{lbl}: nearest-expiry history, {len(hh)} sessions</summary>' + tbl(["Session", "Expiry", "Spot", "ATM IV", "PCR", "Max pain", "Call / put wall"],
                [f'<tr><td>{fd(h["date"])}</td><td>{fd(h["expiry"])}</td><td>{n(h["spot"])}</td><td>{n(h["atm_iv"], 1, "%")}</td><td>{n(h["pcr"])}</td><td>{n(h["max_pain"], 0)}</td><td>{n(h["max_call_oi"], 0)} / {n(h["max_put_oi"], 0)}</td></tr>' for h in hh[::-1]]) + "</details>"
    exps = sorted({e for s in (O.get("symbols") or {}).values() for e in s.get("expiry_list", [])})
    opts = f'''<p class="mut small">{E(O.get("note", "No F&O file on record."))} F&O bhavcopy of {fd(O["date"]) if O else "n/a"}. Bid-ask spread and depth have no source here (end-of-day files only), so liquidity is shown as volume and OI. Strategy hints are not built: the spec names them but gives no rules.</p>
{oh}{oi_block()}<h3>Option chain</h3><div id="mk-chain" class="mk-chain"><p class="mut">The chain needs the page's script.</p></div>
<h3>Event calendar</h3><p class="small">Expiries from the F&O file: {E(", ".join(fd(x) for x in exps[:8]) or "none")}. RBI policy, earnings and macro dates have no data source here yet; planet events are in the Calendar tab.</p>'''
    data = {"asof": asof, "stocks": M["stocks"], "score": {k: {"score": v["score"], "regime": v["regime"], "components": [{"c": c["component"], "w": c["weight"], "a": c["available"], "ct": c["contribution"]} for c in v["components"]]} for k, v in M["score"].items()},
            "sess5": [h["date"] for h in M["regime_history"]["Nifty 50"][-5:]], "cash": cash, "chain": {k: {"spot": v["spot"], "expiries": v["expiries"]} for k, v in (O.get("symbols") or {}).items()}, "calc": M["calc_version"],
            "inst_rules": next(c for c in S50["components"] if c["component"] == "institutional")["rules"],
            "fut": [[p["date"], p["FII"]["Future Index Long"] - p["FII"]["Future Index Short"]] for p in poi if "FII" in p]}
    subnav = "".join(f'<button data-m="{k}"' + (' class="on"' if k == "pulse" else "") + f'>{v}</button>' for k, v in [("pulse", "Market pulse"), ("nvb", "Nifty vs Bank"), ("bas", "Breadth & strength"), ("flows", "Flows"), ("scan", "Swing scanner"), ("stock", "Stock analysis"), ("opt", "Options"), ("plan", "Trade plan"), ("log", "Signal log"), ("set", "Settings")])
    djson = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    body = f'''<section class="view" id="market">
<h2>Market <span class="mut small" style="font-weight:400">(regime, breadth, flows, options, scanner, plans)</span></h2>
<div class="seg msub" role="tablist">{subnav}</div>
<div class="mp" data-m="pulse">{pulse}</div>
<div class="mp" data-m="nvb"><h3>Nifty 50 vs Bank Nifty</h3>{nvb}</div>
<div class="mp" data-m="bas"><h3>Breadth and strength</h3>{bas}</div>
<div class="mp" data-m="flows">{flows}</div>
<div class="mp" data-m="scan"><h3>Swing scanner</h3><p class="mut small">A ranked shortlist, not a buy list. Filters follow STEP1 §7; thresholds are in Settings. Each filter shows pass, fail or no data; no data is not counted. Valid setup: every filter with data passes and a setup is present. Exclude: liquidity, trend or extension fails. Everything else: Watch. Bid-ask spread and depth have no source and are left out.</p><div id="mk-scan"><p class="mut">The scanner needs the page's script.</p></div></div>
<div class="mp" data-m="stock"><h3>Stock analysis</h3><div id="mk-stock"><p class="mut">Needs the page's script.</p></div></div>
<div class="mp" data-m="opt"><h3>Options dashboard</h3>{opts}</div>
<div class="mp" data-m="plan"><h3>Trade plan builder</h3><p class="mut small">For study and paper trading. Saved only in this browser. Position size = maximum ₹ loss ÷ (entry − stop); option lots = maximum ₹ loss ÷ premium risk per lot.</p><div id="mk-plan"></div></div>
<div class="mp" data-m="log"><h3>Signal log and trade journal</h3><p class="mut small">Your paper trades with the regime at entry. Saved only in this browser; export and import as CSV to move them to another device.</p><div id="mk-log"></div></div>
<div class="mp" data-m="set"><h3>Settings</h3><div id="mk-set"></div></div>
<p class="note small">{E(COMPLY)}</p>
<script type="application/json" id="mk-data">{djson}</script>
</section>'''
    return body, CSS, JS, M

CSS = """
.msub{margin:4px 0 16px}
.js .mp{display:none}.js .mp.on{display:block}
.up{color:var(--bu)}.dn{color:var(--be)}
.mscore td{font-size:13px}
figure.lc{margin:6px 0 14px;background:var(--pan);border:1px solid var(--rule);border-radius:var(--r);padding:8px}
figure.lc svg{width:100%;height:150px;display:block}figure.lc path{fill:none;stroke-width:1.6;vector-effect:non-scaling-stroke}
.l1{stroke:var(--ink)}.l2{stroke:var(--acc)}.l3{stroke:var(--bu)}
figcaption{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:12px;margin-top:4px}figcaption i{display:inline-block;width:12px;height:3px;margin-right:4px;vertical-align:middle}
figcaption i.l1{background:var(--ink)}figcaption i.l2{background:var(--acc)}figcaption i.l3{background:var(--bu)}
.mf{display:flex;flex-wrap:wrap;gap:8px 14px;margin:6px 0 10px;font-size:13px}.mf label{display:inline-flex;gap:6px;align-items:center}
.mf input,.mf select,.mf textarea{font:inherit;font-size:13px;padding:5px 7px;border:1px solid var(--rule);border-radius:6px;background:var(--pan);color:inherit;max-width:150px}
.mf textarea{max-width:100%;width:100%}
button.b2{font:inherit;font-size:13px;padding:6px 12px;border-radius:999px;border:1px solid var(--rule);background:var(--pan);color:var(--ink);cursor:pointer}
.ok{color:var(--bu)}.no{color:var(--be)}.na{color:var(--mut)}
.mtab td,.mtab th{padding:6px 8px;font-size:12.5px;white-space:nowrap}.mtab tr[data-s]{cursor:pointer}
.mk-chain td{font-size:12px;padding:4px 6px;text-align:right}.mk-chain tr.atm td{background:var(--pan2);font-weight:700}
figure.pf{margin:6px 0 14px;background:var(--pan);border:1px solid var(--rule);border-radius:var(--r);padding:8px}figure.pf svg{width:100%;height:auto;display:block}
.pf-CE{fill:var(--acc);opacity:.45}.pf-PE{fill:var(--ink);opacity:.3}.pf-add{opacity:.95}figure.pf text{font-size:9px;fill:var(--ink)}figure.pf text.pf-atm{font-weight:700}figure.pf text.pf-f{fill:var(--acc);font-size:9px}
figcaption i.pf-CE{background:var(--acc);opacity:.6}figcaption i.pf-PE{background:var(--ink);opacity:.4}
.mk-chain td.itm{background:color-mix(in srgb,var(--acc) 8%,transparent)}
"""

JS = r"""
(function(){
var el=document.getElementById('mk-data'); if(!el) return;
var D=JSON.parse(el.textContent), LS=window.localStorage;
function ld(k,d){try{return JSON.parse(LS.getItem('daamdasha.'+k))||d}catch(e){return d}}
function sv(k,v){try{LS.setItem('daamdasha.'+k,JSON.stringify(v))}catch(e){}}
var ST=ld('settings',{maxLoss:5000,minAdv:10,minDel:40,maxSector:25,ext:10});
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function f(x,d){return x==null||isNaN(x)?'<span class="na">–</span>':(+x).toLocaleString('en-IN',{minimumFractionDigits:d==null?2:d,maximumFractionDigits:d==null?2:d})}
function s(x,d){return x==null?'<span class="na">–</span>':'<span class="'+(x>0?'up':x<0?'dn':'')+'">'+(x>0?'+':'')+f(x,d)+'</span>'}
var subs=[].slice.call(document.querySelectorAll('.msub button')),pages=[].slice.call(document.querySelectorAll('.mp'));
function sub(m){subs.forEach(function(b){b.classList.toggle('on',b.dataset.m===m)});pages.forEach(function(p){p.classList.toggle('on',p.dataset.m===m)});sv('sub',m)}
subs.forEach(function(b){b.addEventListener('click',function(){sub(b.dataset.m)})}); sub(ld('sub','pulse'));
var REG={}; for(var k in D.score) REG[k]=D.score[k];
// ---- manual FII/DII flows (browser only) and the institutional rescore
function flows(){var m=ld('flows',{}),all={};D.cash.forEach(function(c){all[c.date]={fii:c.fii.net,dii:c.dii.net,src:'NSE'}});
  for(var d in m) if(!all[d]||m[d].override) all[d]={fii:+m[d].fii,dii:+m[d].dii,src:'entered here'}; return all}
function rescore(){
  var m=ld('flows',{}); if(!Object.keys(m).length) return null;
  var all=flows(),d=D.asof,days=Object.keys(all).filter(function(x){return x<=d}).sort(),out={};
  if(!all[d]) return null;
  var n=all[d].fii+all[d].dii,pts=n>0?5:n<0?-5:0,lo=-5,hi=5,l5=days.slice(-5);
  if(D.sess5.length===5&&D.sess5.every(function(x){return all[x]})){l5=D.sess5;var p=0,q=0;l5.forEach(function(x){var v=all[x].fii+all[x].dii;if(v>0)p++;else if(v<0)q++});pts+=p>=3?3:q>=3?-3:0;lo-=3;hi+=3}
  var fr=D.inst_rules.filter(function(r){return r.rule.indexOf('futures')>=0&&r.available})[0]; if(fr){pts+=fr.points;lo-=2;hi+=2}
  for(var nm in D.score){var c=D.score[nm].components,w=0,t=0;c.forEach(function(x){if(x.c==='institutional'){w+=10;t+=10*(pts-lo)/(hi-lo)}else if(x.a){w+=x.w;t+=x.ct}});
    var sc=Math.max(0,Math.min(100,t/w*100)),fl=Math.floor(sc);out[nm]={score:sc,regime:fl>=70?'Risk-On':fl>=45?'Neutral':'Risk-Off'}}
  return out}
var RS=rescore(); if(RS) REG=RS;
function regimeOf(nm){var r=REG[nm||'Nifty 50'];return r?r.regime:null}
// ---- settings
function settings(){var h='<div class="mf">'+[['maxLoss','Maximum ₹ loss per trade'],['minAdv','Minimum average daily traded value, ₹ cr'],['minDel','Minimum delivery %'],['maxSector','Maximum sector exposure, % of capital'],['ext','Maximum distance above 50-DMA, %']].map(function(x){return '<label>'+x[1]+' <input type="number" step="any" data-st="'+x[0]+'" value="'+esc(ST[x[0]])+'"></label>'}).join('')+'</div>';
  h+='<h3>FII / DII cash entries (this browser only)</h3><p class="mut small">For sessions NSE no longer serves. NSE figures win unless you tick override. When entries exist, the Market pulse rescored with them is shown under the scanner as the regime used. CSV columns: date,fii_net,dii_net (₹ crore).</p>'+
   '<div class="mf"><label>Date <input type="date" id="mf-d"></label><label>FII net <input type="number" step="any" id="mf-f"></label><label>DII net <input type="number" step="any" id="mf-i"></label><label><input type="checkbox" id="mf-o"> override NSE</label><button class="b2" id="mf-add">Save</button><label>Import CSV <input type="file" accept=".csv" id="mf-csv"></label><button class="b2" id="mf-x">Export CSV</button></div><div id="mf-list"></div>'+
   '<h3>Data and versions</h3><p class="small">Calculation '+esc(D.calc)+', NSE close of '+esc(D.asof)+'. Everything you enter on this tab stays in this browser (localStorage, keys starting daamdasha.). Clearing site data deletes it, so export your log and plans now and then.</p>';
  var box=document.getElementById('mk-set');box.innerHTML=h;
  box.addEventListener('change',function(e){var k=e.target.dataset.st;if(k){ST[k]=+e.target.value;sv('settings',ST);scan();plan()}});
  function list(){var m=ld('flows',{}),ks=Object.keys(m).sort().reverse();document.getElementById('mf-list').innerHTML=ks.length?'<div class="tw"><table class="mtab"><thead><tr><th>Date</th><th>FII</th><th>DII</th><th>Override</th><th></th></tr></thead><tbody>'+ks.map(function(d){return '<tr><td>'+d+'</td><td>'+s(+m[d].fii,0)+'</td><td>'+s(+m[d].dii,0)+'</td><td>'+(m[d].override?'yes':'no')+'</td><td><button class="b2" data-del="'+d+'">Delete</button></td></tr>'}).join('')+'</tbody></table></div>':'<p class="mut small">No entries.</p>'}
  list();
  box.addEventListener('click',function(e){var m=ld('flows',{});
    if(e.target.id==='mf-add'){var d=document.getElementById('mf-d').value,a=document.getElementById('mf-f').value,b=document.getElementById('mf-i').value;if(!d||a===''||b==='')return;m[d]={fii:+a,dii:+b,override:document.getElementById('mf-o').checked};sv('flows',m);list();RS=rescore();if(RS)REG=RS;scan()}
    if(e.target.dataset.del){delete m[e.target.dataset.del];sv('flows',m);list();RS=rescore();REG=RS||D.score;scan()}
    if(e.target.id==='mf-x'){dl('fii_dii_entries.csv','date,fii_net,dii_net\n'+Object.keys(m).sort().map(function(d){return d+','+m[d].fii+','+m[d].dii}).join('\n'))}});
  document.getElementById('mf-csv').addEventListener('change',function(e){var r=new FileReader();r.onload=function(){var m=ld('flows',{});r.result.split(/\r?\n/).slice(1).forEach(function(l){var c=l.split(',');if(/^\d{4}-\d\d-\d\d$/.test(c[0])&&c[1]!==''&&!isNaN(+c[1])&&!isNaN(+c[2]))m[c[0]]={fii:+c[1],dii:+c[2],override:false}});sv('flows',m);list();RS=rescore();if(RS)REG=RS;scan()};r.readAsText(e.target.files[0])});
}
function dl(name,text){var a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/csv'}));a.download=name;document.body.appendChild(a);a.click();a.remove()}
// ---- scanner
var SF={q:'',st:'all',sec:'all',sort:'rs6'};
function evalRow(r){var reg=regimeOf('Nifty 50');
  var F={liq:r.adv==null?null:r.adv>=ST.minAdv, trend:r.m50==null||r.m200==null||r.u50==null||r.u200==null?null:(r.c>r.m50&&r.c>r.m200&&r.u50&&r.u200),
    rs:r.rs3==null||r.rs6==null?null:(r.rs3>0&&r.rs6>0), sec:r.secok, vol:r.vr==null?null:r.vr>1, setup:(r.brk||r.pull||r.cons),
    del:r.dl==null?null:r.dl>=ST.minDel, reg:reg==null?null:reg!=='Risk-Off', ext:r.ext==null?null:r.ext<=ST.ext};
  var st=(F.liq===false||F.trend===false||F.ext===false)?'Exclude':(Object.keys(F).every(function(k){return F[k]!==false}))?'Valid setup':'Watch';
  return {F:F,st:st,setup:[r.brk?'Breakout':'',r.pull?'Pullback to MA':'',r.cons?'Consolidation near high':''].filter(Boolean).join(', ')||'none'}}
function ic(v){return v===true?'<span class="ok">✓</span>':v===false?'<span class="no">✗</span>':'<span class="na">–</span>'}
function scan(){var box=document.getElementById('mk-scan');if(!box)return;
  var secs={};D.stocks.forEach(function(r){secs[r.sec]=1});
  if(!box.dataset.init){box.dataset.init=1;box.innerHTML='<div class="mf"><label>Search <input id="sc-q" placeholder="symbol or name"></label><label>Status <select id="sc-st"><option value="all">All</option><option>Valid setup</option><option>Watch</option><option>Exclude</option></select></label><label>Sector <select id="sc-sec"><option value="all">All</option>'+Object.keys(secs).sort().map(function(x){return '<option>'+esc(x)+'</option>'}).join('')+'</select></label><label>Rank by <select id="sc-sort"><option value="rs6">6-month RS</option><option value="rs3">3-month RS</option><option value="vr">Volume vs average</option><option value="adv">Traded value</option><option value="p">Change today</option></select></label><button class="b2" id="sc-x">Export CSV</button></div><p class="small" id="sc-reg"></p><div class="tw"><table class="mtab"><thead><tr><th>Symbol</th><th>Sector</th><th>Close</th><th>Chg %</th><th>Vol ÷ 20d</th><th>RS 3m / 6m</th><th>50 / 200-DMA</th><th>Setup</th><th>Liq. ₹cr</th><th>Del %</th><th title="liquidity, trend, RS, sector, volume, setup, delivery, regime, extension">Filters L T R S V Su D Rg X</th><th>Status</th></tr></thead><tbody id="sc-b"></tbody></table></div><p class="small mut" id="sc-n"></p>';
    ['sc-q','sc-st','sc-sec','sc-sort'].forEach(function(id){var e=document.getElementById(id);e.addEventListener('input',function(){SF[id.slice(3)]=e.value;scan()})});
    document.getElementById('sc-x').addEventListener('click',function(){dl('daamdasha_scanner_'+D.asof+'.csv','symbol,company,sector,close,pct,vol_vs_avg,rs3m,rs6m,dma50,dma200,setup,adv_cr,delivery,status\n'+rows().map(function(r){var e=evalRow(r);return [r.s,'"'+r.n.replace(/"/g,'')+'"','"'+r.sec+'"',r.c,r.p,r.vr,r.rs3,r.rs6,r.m50,r.m200,'"'+e.setup+'"',r.adv,r.dl,e.st].join(',')}).join('\n'))});
    document.getElementById('sc-b').addEventListener('click',function(e){var tr=e.target.closest('tr[data-s]');if(tr){stock(tr.dataset.s);sub('stock')}});}
  var reg=regimeOf('Nifty 50');document.getElementById('sc-reg').innerHTML='Regime used for filter 8: Nifty 50 '+esc(reg||'no data')+(RS?' (rescored with your FII/DII entries)':'')+'. Valid setups need Risk-On or Neutral.';
  var R=rows();document.getElementById('sc-b').innerHTML=R.slice(0,300).map(function(r){var e=evalRow(r),F=e.F;
    return '<tr data-s="'+esc(r.s)+'"><td><b>'+esc(r.s)+'</b><br><span class="small mut">'+esc(r.n.slice(0,28))+'</span></td><td class="small">'+esc((r.sec||'').replace('Nifty ',''))+'</td><td>'+f(r.c)+'</td><td>'+s(r.p)+'</td><td>'+f(r.vr)+'</td><td>'+s(r.rs3,1)+' / '+s(r.rs6,1)+'</td><td>'+(r.m50?(r.c>r.m50?'above':'below')+(r.u50?' ↑':' ↓'):'–')+' / '+(r.m200?(r.c>r.m200?'above':'below')+(r.u200?' ↑':' ↓'):'–')+'</td><td class="small">'+esc(e.setup)+'</td><td>'+f(r.adv,1)+'</td><td>'+f(r.dl,1)+'</td><td>'+['liq','trend','rs','sec','vol','setup','del','reg','ext'].map(function(k){return ic(F[k])}).join(' ')+'</td><td>'+esc(e.st)+'</td></tr>'}).join('');
  document.getElementById('sc-n').textContent=R.length+' stocks match; '+Math.min(300,R.length)+' shown. Tap a row for its analysis.'}
function rows(){var q=SF.q.toLowerCase();return D.stocks.filter(function(r){return (!q||r.s.toLowerCase().indexOf(q)>=0||r.n.toLowerCase().indexOf(q)>=0)&&(SF.sec==='all'||r.sec===SF.sec)&&(SF.st==='all'||evalRow(r).st===SF.st)}).sort(function(a,b){var x=a[SF.sort],y=b[SF.sort];return (y==null?-1e18:y)-(x==null?-1e18:x)})}
// ---- stock analysis
function stock(sym){var box=document.getElementById('mk-stock');
  var opts=D.stocks.map(function(r){return '<option value="'+esc(r.s)+'">'+esc(r.n)+'</option>'}).join('');
  if(!box.dataset.init){box.dataset.init=1;box.innerHTML='<div class="mf"><label>Symbol <input list="mk-syms" id="sa-q" placeholder="e.g. RELIANCE"></label><datalist id="mk-syms">'+opts+'</datalist></div><div id="sa-b"></div>';
    document.getElementById('sa-q').addEventListener('change',function(e){stock(e.target.value.toUpperCase().trim())})}
  var r=D.stocks.filter(function(x){return x.s===sym})[0],b=document.getElementById('sa-b');
  if(!sym){b.innerHTML='<p class="mut">Pick a symbol, or tap a row in the scanner.</p>';return}
  if(!r){b.innerHTML='<p class="mut">No data available for '+esc(sym)+' on this date.</p>';return}
  document.getElementById('sa-q').value=sym;var e=evalRow(r);
  function row(a,v){return '<tr><td>'+a+'</td><td>'+v+'</td></tr>'}
  b.innerHTML='<h3>'+esc(r.n)+' ('+esc(r.s)+')</h3><p class="small mut">'+esc(r.sec)+'. NSE equity bhavcopy, close of '+esc(D.asof)+', split-adjusted. Scanner status: '+esc(e.st)+'.</p><div class="cols"><div class="tw"><table class="mtab"><tbody>'+
   row('Close, change',f(r.c)+' '+s(r.p)+'%')+row('Previous high / low / close',f(r.ph)+' / '+f(r.pl)+' / '+f(r.pc))+row('Gap at the open',s(r.gap)+'%')+row('20-day high / low',f(r.h20)+' / '+f(r.l20))+row('52-week high / low',f(r.h52)+' / '+f(r.l52))+
   row('20 / 50 / 200-DMA',f(r.m20)+' / '+f(r.m50)+' / '+f(r.m200))+row('MA alignment',r.m20&&r.m50&&r.m200?(r.m20>r.m50&&r.m50>r.m200?'20 > 50 > 200 (rising order)':r.m20<r.m50&&r.m50<r.m200?'20 < 50 < 200 (falling order)':'mixed'):'–')+row('Distance above 50-DMA',s(r.ext)+'%')+'</tbody></table></div><div class="tw"><table class="mtab"><tbody>'+
   row('RSI(14)',f(r.rsi,1))+row('MACD histogram (12, 26, 9)',s(r.macd,3))+row('RS vs Nifty 500, 3m / 6m',s(r.rs3,1)+' / '+s(r.rs6,1)+' pts')+row('Volume ÷ 20-day average',f(r.vr))+row('Average traded value, 20 days',f(r.adv,1)+' ₹ cr')+row('Delivery % today / 20-day avg',f(r.dl,1)+' / '+f(r.dl20,1))+row('Setup',esc(e.setup))+row('Sector confirmation',ic(r.secok))+'</tbody></table></div></div><p class="small mut">Candlestick patterns, support and resistance zones, VWAP and volume profile are not built: VWAP and volume profile need intraday data, which the end-of-day files do not have.</p><p><button class="b2" id="sa-plan">Start a trade plan for '+esc(r.s)+'</button></p>';
  document.getElementById('sa-plan').onclick=function(){sub('plan');var p=document.getElementById('tp-sym');if(p){p.value=r.s;document.getElementById('tp-entry').value=r.c;calc()}}}
// ---- trade plan builder
function calc(){var g=function(i){var v=document.getElementById(i);return v?v.value:''},en=+g('tp-entry'),sl=+g('tp-stop'),t1=+g('tp-t1'),t2=+g('tp-t2'),dir=g('tp-dir'),loss=+g('tp-loss')||ST.maxLoss,prem=+g('tp-prem');
  var risk=dir==='Short'?sl-en:en-sl,out=[];
  if(en&&sl&&risk>0){out.push('Risk per share ₹'+f(risk));out.push('Position size <b>'+Math.floor(loss/risk).toLocaleString('en-IN')+'</b> shares (₹'+f(Math.floor(loss/risk)*en,0)+' exposure)');
    if(t1)out.push('R:R to target 1 <b>'+f((dir==='Short'?en-t1:t1-en)/risk)+'</b>');if(t2)out.push('R:R to target 2 '+f((dir==='Short'?en-t2:t2-en)/risk))}
  else if(en&&sl) out.push('<span class="no">The stop is on the wrong side of the entry for a '+esc(dir)+' trade.</span>');
  if(prem>0) out.push('Option lots, at most <b>'+Math.floor(loss/prem)+'</b> (₹'+f(prem,0)+' premium risk per lot)');
  var r=D.stocks.filter(function(x){return x.s===g('tp-sym').toUpperCase()})[0];
  if(r){var e=evalRow(r);out.push('Liquidity check: '+(e.F.liq===null?'no data':e.F.liq?'passes ('+f(r.adv,1)+' ₹ cr a day)':'fails ('+f(r.adv,1)+' ₹ cr a day)'));out.push('Scanner status: '+esc(e.st))}
  var reg=regimeOf('Nifty 50');out.push('Regime now: Nifty 50 '+esc(reg||'no data')+' · '+(reg==='Risk-Off'&&dir==='Long'?'<span class="no">a long against a Risk-Off regime</span>':'compatible'));
  out.push('Maximum sector exposure in Settings: '+f(ST.maxSector,0)+'% of capital');
  var o=document.getElementById('tp-out');if(o)o.innerHTML='<ul class="small">'+out.map(function(x){return '<li>'+x+'</li>'}).join('')+'</ul>'}
function plan(){var box=document.getElementById('mk-plan');if(!box)return;
  if(!box.dataset.init){box.dataset.init=1;box.innerHTML='<div class="mf"><label>Symbol <input id="tp-sym" list="mk-syms2"></label><datalist id="mk-syms2">'+D.stocks.map(function(r){return '<option value="'+esc(r.s)+'">'}).join('')+'</datalist><label>Direction <select id="tp-dir"><option>Long</option><option>Short</option></select></label><label>Setup <input id="tp-setup" placeholder="breakout, pullback…"></label><label>Entry trigger <input id="tp-entry" type="number" step="any"></label><label>Stop-loss <input id="tp-stop" type="number" step="any"></label><label>Target 1 <input id="tp-t1" type="number" step="any"></label><label>Target 2 <input id="tp-t2" type="number" step="any"></label><label>Max ₹ loss <input id="tp-loss" type="number" step="any" placeholder="from Settings"></label><label>Option premium risk per lot ₹ <input id="tp-prem" type="number" step="any"></label><label style="flex-basis:100%">Notes <textarea id="tp-notes" rows="2"></textarea></label></div><div id="tp-out"></div><p><button class="b2" id="tp-save">Save plan</button> <button class="b2" id="tp-x">Export plans CSV</button></p><div id="tp-list"></div>';
    box.addEventListener('input',calc);
    box.addEventListener('click',function(e){var P=ld('plans',[]);
      if(e.target.id==='tp-save'){var g=function(i){return document.getElementById(i).value},en=+g('tp-entry'),sl=+g('tp-stop');if(!g('tp-sym')||!en||!sl)return;
        P.unshift({id:Date.now(),date:D.asof,symbol:g('tp-sym').toUpperCase(),direction:g('tp-dir'),setup:g('tp-setup'),entry:en,stop:sl,t1:+g('tp-t1')||null,t2:+g('tp-t2')||null,size:Math.floor((+g('tp-loss')||ST.maxLoss)/Math.abs(en-sl)),regime:regimeOf('Nifty 50'),status:'watchlist',notes:g('tp-notes'),calc:D.calc});sv('plans',P);plan()}
      if(e.target.dataset.pdel){sv('plans',P.filter(function(p){return String(p.id)!==e.target.dataset.pdel}));plan()}
      if(e.target.dataset.plog){var p=P.filter(function(p){return String(p.id)===e.target.dataset.plog})[0];if(p){var L=ld('log',[]);L.unshift({id:Date.now(),date:D.asof,symbol:p.symbol,direction:p.direction,entry:p.entry,stop:p.stop,target:p.t1,exit:null,regime:p.regime,setup:p.setup,lessons:''});sv('log',L);log();sub('log')}}
      if(e.target.id==='tp-x'){var c='date,symbol,direction,setup,entry,stop,t1,t2,size,regime,status,notes\n'+P.map(function(p){return [p.date,p.symbol,p.direction,'"'+(p.setup||'')+'"',p.entry,p.stop,p.t1,p.t2,p.size,p.regime,p.status,'"'+(p.notes||'').replace(/"/g,"'")+'"'].join(',')}).join('\n');dl('daamdasha_plans.csv',c)}})}
  var P=ld('plans',[]);document.getElementById('tp-list').innerHTML=P.length?'<div class="tw"><table class="mtab"><thead><tr><th>Saved</th><th>Symbol</th><th>Dir.</th><th>Entry / stop</th><th>T1 / T2</th><th>Size</th><th>Regime then</th><th></th></tr></thead><tbody>'+P.map(function(p){return '<tr><td>'+esc(p.date)+'</td><td>'+esc(p.symbol)+'</td><td>'+esc(p.direction)+'</td><td>'+f(p.entry)+' / '+f(p.stop)+'</td><td>'+f(p.t1)+' / '+f(p.t2)+'</td><td>'+esc(p.size)+'</td><td>'+esc(p.regime)+'</td><td><button class="b2" data-plog="'+p.id+'">Log as trade</button> <button class="b2" data-pdel="'+p.id+'">Delete</button></td></tr>'}).join('')+'</tbody></table></div>':'<p class="mut small">No saved plans.</p>';calc()}
// ---- signal log / journal
function log(){var box=document.getElementById('mk-log');if(!box)return;
  if(!box.dataset.init){box.dataset.init=1;box.innerHTML='<p><button class="b2" id="lg-x">Export CSV</button> <label class="small">Import CSV <input type="file" accept=".csv" id="lg-i"></label></p><div id="lg-b"></div><h3>Weekly review</h3><div id="lg-w"></div>';
    box.addEventListener('change',function(e){var id=e.target.dataset.id,k=e.target.dataset.k;if(id){var L=ld('log',[]);L.forEach(function(x){if(String(x.id)===id)x[k]=k==='lessons'?e.target.value:(e.target.value===''?null:+e.target.value)});sv('log',L);log()}});
    box.addEventListener('click',function(e){if(e.target.dataset.ldel){sv('log',ld('log',[]).filter(function(x){return String(x.id)!==e.target.dataset.ldel}));log()}
      if(e.target.id==='lg-x'){dl('daamdasha_journal.csv','date,symbol,direction,entry,stop,target,exit,pnl_per_share,regime,setup,lessons\n'+ld('log',[]).map(function(x){return [x.date,x.symbol,x.direction,x.entry,x.stop,x.target,x.exit,pnl(x),x.regime,'"'+(x.setup||'')+'"','"'+(x.lessons||'').replace(/"/g,"'")+'"'].join(',')}).join('\n'))}});
    document.getElementById('lg-i').addEventListener('change',function(e){var r=new FileReader();r.onload=function(){var L=ld('log',[]);r.result.split(/\r?\n/).slice(1).forEach(function(l,i){var c=l.match(/("[^"]*"|[^,]*)(,|$)/g).map(function(x){return x.replace(/,$/,'').replace(/^"|"$/g,'')});if(!/^\d{4}-\d\d-\d\d$/.test(c[0]))return;L.push({id:Date.now()+i,date:c[0],symbol:c[1],direction:c[2],entry:+c[3]||null,stop:+c[4]||null,target:+c[5]||null,exit:+c[6]||null,regime:c[8],setup:c[9],lessons:c[10]})});sv('log',L);log()};r.readAsText(e.target.files[0])})}
  var L=ld('log',[]);document.getElementById('lg-b').innerHTML=L.length?'<div class="tw"><table class="mtab"><thead><tr><th>Date</th><th>Symbol</th><th>Dir.</th><th>Entry / stop / target</th><th>Exit</th><th>P&amp;L per share</th><th>Regime at entry</th><th>Setup</th><th>Lessons</th><th></th></tr></thead><tbody>'+L.map(function(x){return '<tr><td>'+esc(x.date)+'</td><td>'+esc(x.symbol)+'</td><td>'+esc(x.direction)+'</td><td>'+f(x.entry)+' / '+f(x.stop)+' / '+f(x.target)+'</td><td><input type="number" step="any" style="width:90px" data-id="'+x.id+'" data-k="exit" value="'+(x.exit==null?'':x.exit)+'"></td><td>'+s(pnl(x))+'</td><td>'+esc(x.regime)+'</td><td>'+esc(x.setup)+'</td><td><input style="width:160px" data-id="'+x.id+'" data-k="lessons" value="'+esc(x.lessons)+'"></td><td><button class="b2" data-ldel="'+x.id+'">Delete</button></td></tr>'}).join('')+'</tbody></table></div>':'<p class="mut small">No trades logged. Save a trade plan and press Log as trade, or import a CSV.</p>';
  var by={};L.filter(function(x){return x.exit!=null}).forEach(function(x){var k=x.regime||'unknown';by[k]=by[k]||{n:0,w:0,r:0};by[k].n++;var p=pnl(x);if(p>0)by[k].w++;var rk=Math.abs(x.entry-x.stop);if(rk)by[k].r+=p/rk});
  document.getElementById('lg-w').innerHTML=Object.keys(by).length?'<div class="tw"><table class="mtab"><thead><tr><th>Regime at entry</th><th>Closed trades</th><th>Winners</th><th>Average R</th></tr></thead><tbody>'+Object.keys(by).map(function(k){return '<tr><td>'+esc(k)+'</td><td>'+by[k].n+'</td><td>'+by[k].w+'</td><td>'+f(by[k].r/by[k].n)+'</td></tr>'}).join('')+'</tbody></table></div>':'<p class="mut small">Close a trade (enter its exit) to see results by regime.</p>'}
function pnl(x){if(x.exit==null||x.entry==null)return null;return x.direction==='Short'?x.entry-x.exit:x.exit-x.entry}
// ---- option chain
function chain(){var box=document.getElementById('mk-chain');if(!box||!D.chain)return;var syms=Object.keys(D.chain).sort().reverse();if(!syms.length){box.innerHTML='<p class="mut">No F&amp;O file on record.</p>';return}
  box.innerHTML='<div class="mf"><label>Underlying <select id="oc-s">'+syms.map(function(x){return '<option>'+x+'</option>'}).join('')+'</select></label><label>Expiry <select id="oc-e"></select></label></div><div id="oc-t"></div>';
  function exps(){var x=D.chain[document.getElementById('oc-s').value];document.getElementById('oc-e').innerHTML=x.expiries.map(function(e,i){return '<option value="'+i+'">'+e.expiry+' ('+e.dte+' days)</option>'}).join('');draw()}
  function draw(){var x=D.chain[document.getElementById('oc-s').value],e=x.expiries[+document.getElementById('oc-e').value];if(!e)return;
    function side(o,k,cp){if(!o)return '<td colspan="7" class="na">–</td>';var g=o.g||{},itm=cp==='CE'?k<e.forward:k>e.forward,c=itm?' class="itm"':'';return '<td'+c+'>'+f(o.oi,0)+'</td><td'+c+'>'+s(o.doi,0)+'</td><td'+c+'>'+f(o.vol,0)+'</td><td'+c+'>'+f(o.close)+'</td><td'+c+'>'+f(g.iv,1)+'</td><td'+c+'>'+f(g.delta,2)+'</td><td'+c+'>'+f(g.theta,1)+'</td>'}
    document.getElementById('oc-t').innerHTML='<p class="small">Forward '+f(e.forward)+', ATM '+f(e.atm,0)+', ATM IV '+f(e.atm_iv,1)+'%, PCR '+f(e.pcr)+', max pain '+f(e.max_pain,0)+'. Shaded: in the money. OI and OI change in contracts. Gamma, vega and rho are in the CSV export.</p><div class="tw"><table class="mk-chain"><thead><tr><th colspan="7" style="text-align:center">Calls: OI, ΔOI, volume, close, IV, delta, theta/day</th><th>Strike</th><th colspan="7" style="text-align:center">Puts</th></tr></thead><tbody>'+e.chain.map(function(r){return '<tr'+(r.k===e.atm?' class="atm"':'')+'>'+side(r.CE,r.k,'CE')+'<td style="text-align:center"><b>'+f(r.k,0)+'</b></td>'+side(r.PE,r.k,'PE')+'</tr>'}).join('')+'</tbody></table></div><p><button class="b2" id="oc-x">Export chain CSV</button></p>';
    document.getElementById('oc-x').onclick=function(){var c='strike,type,oi,oi_change,volume,close,settle,iv,delta,gamma,theta,vega,rho\n';e.chain.forEach(function(r){['CE','PE'].forEach(function(cp){var o=r[cp];if(!o)return;var g=o.g||{};c+=[r.k,cp,o.oi,o.doi,o.vol,o.close,o.settle,g.iv,g.delta,g.gamma,g.theta,g.vega,g.rho].join(',')+'\n'})});dl('chain_'+document.getElementById('oc-s').value+'_'+e.expiry+'.csv',c)}}
  document.getElementById('oc-s').addEventListener('change',exps);document.getElementById('oc-e').addEventListener('change',draw);exps()}
settings();scan();stock('');plan();log();chain();
})();
"""
