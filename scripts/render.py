"""Dalal Panchang (Financial Astrology Desk) - render v0.8: site/site.json + data/levels.json -> site/index.html.
Self-contained page: tabs, filters and column views run on a small script; without the script every section shows in order.
v0.5 (2026-12-16): new header and one design system; tab navigation (no jumps); working label and horizon filters;
Year 2 / Year 3 / Years 4-5 views; plain-words drivers and a display-only lean for Nifty 50 and Bank Nifty;
key levels (pivots, Gann Square of Nine, typical range) with a levels journal. No scoring rule changed.
v0.9 (2026-12-16): Market tab (Dariya features) from render_market.py, kept apart from the astro calls.
v0.8 (2026-12-16): What to watch summary (week, month, year, with planet events), Refresh now link, run guide. Display only."""
import json, os, html, re, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s = json.load(open(os.path.join(ROOT, "site", "site.json")))
LVF = os.path.join(ROOT, "data", "levels.json")
LV = json.load(open(LVF)) if os.path.exists(LVF) else None
M, R, HZ = s["meta"], s["rows"], s["horizons"]
X = s.get("extra", {}); J = s["journal"]
E = lambda x: html.escape(str(x), quote=True)
HK = list(HZ.keys()); SHORT = [h for h in ["tomorrow", "thisweek", "week", "thismonth", "month", "12m"] if h in HZ]
slug = lambda n: "d-" + re.sub(r"[^a-z0-9]+", "-", n.lower())
ss = lambda n: re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")
short = lambda n: "Bank Nifty" if n == "Nifty Bank" else n.replace("Nifty ", "").replace(" Index", "")

def fd(d):
    if not d: return ""
    x = dt.date.fromisoformat(d); return f"{x.day} {x.strftime('%b %Y')}"
def fds(d):
    x = dt.date.fromisoformat(d); return f"{x.day} {x.strftime('%b')}"
def num(x, d=2, suf=""):
    return "" if x is None else f"{x:,.{d}f}{suf}"
def chip(lbl):
    cls = {"Bullish": "bu", "Bearish": "be", "Neutral": "ne", "Stay away": "st", "No price view": "np"}.get(lbl, "ne")
    return f'<span class="chip {cls}">{E(lbl)}</span>'
def lean(score, bias):
    if bias != "Neutral": return ""
    if score >= 0.3: return '<span class="lean up">leans up</span>'
    if score <= -0.3: return '<span class="lean dn">leans down</span>'
    return '<span class="lean">flat</span>'
def table(head, rows, cls=""):
    return (f'<div class="tw"><table class="{cls}"><thead><tr>' + "".join(f"<th>{h}</th>" for h in head)
            + "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>")
def trig(t):
    return f'{fd(t["date"])}: {E(t["text"])}' if t else '<span class="mut">none in the window</span>'
def pcx(x): return "none yet" if x is None else f"{x}%"

# ------------------------------------------------------------------ matrix with filters
def fixtag(h):
    m = HZ[h]
    if h == "tomorrow" or not m.get("fixed_on"): return ""
    return f'<small class="fx">fixed {fds(m["fixed_on"])}</small>'

def sofar(c):
    x = c.get("since")
    return f'So far {x["pct"]:+.2f}%, {x["excess"]:+.2f} points against Nifty 50 (to {fd(x["asof"])})' if x else ""

def span(h):
    a, b = HZ[h]["from"], HZ[h]["to"]
    if a[5:] == "01-01" and b[5:] == "12-31": return a[:4] if a[:4] == b[:4] else f"{a[:4]} to {b[:4]}"
    if a[5:] == "01-01" and b[5:] == "01-31" or (a[8:] == "01" and a[:7] == b[:7] and int(b[8:]) >= 28): return dt.date.fromisoformat(a).strftime("%B %Y")
    return fds(a) if a == b else f"{fds(a)} to {fds(b)}"
def matrix(names, label):
    hb = "".join(f'<button type="button" data-k="h" data-v="{h}">{E(HZ[h]["label"])}</button>' for h in HK)
    fb = "".join(f'<button type="button" data-k="f" data-v="{l}">{l}</button>' for l in ("Bullish", "Bearish", "Neutral", "Stay away"))
    ctl = ('<div class="ctl"><div class="seg" role="group" aria-label="Columns"><span>Columns</span>'
           '<button type="button" data-k="view" data-v="both" class="on">Side by side</button>'
           '<button type="button" data-k="view" data-v="a">Astro only</button>'
           '<button type="button" data-k="view" data-v="b">Astro + price</button></div>'
           f'<div class="seg" role="group" aria-label="Horizon"><span>Horizon</span><button type="button" data-k="h" data-v="all" class="on">All</button>{hb}</div>'
           f'<div class="seg" role="group" aria-label="Call"><span>Call</span><button type="button" data-k="f" data-v="all" class="on">All</button>{fb}</div>'
           '<p class="count mut small" aria-live="polite"></p></div>')
    head = "".join(f'<th class="h" data-h="{h}">{E(HZ[h]["label"])}<small>{span(h)}</small>{fixtag(h)}</th>' for h in HK)
    body = ""
    for n in names:
        cells = ""
        for h in HK:
            c = R[n]["horizons"][h]
            pl = '<small>price-led</small>' if c["why"] == "price-led" else ""
            cells += (f'<td class="c" data-h="{h}" data-a="{E(c["astro"])}" data-b="{E(c["conf"])}">'
                      f'<span class="a"><i>A</i>{chip(c["astro"])}</span><span class="b"><i>P</i>{chip(c["conf"])}{pl}</span></td>')
        body += f'<tr><th scope="row"><a href="#stocks/{ss(n)}" title="Stocks in {E(short(n))}">{E(short(n))}</a> <a class="dl" href="#{slug(n)}">details</a></th>{cells}</tr>'
    return (f'<div class="mx" data-view="both" data-h="all" data-f="all">{ctl}'
            f'<div class="tw"><table class="grid"><thead><tr><th>{label}</th>{head}</tr></thead><tbody>{body}</tbody></table></div>'
            '<p class="empty mut" hidden></p></div>')

# ------------------------------------------------------------------ overview
def both(lbl, h): return [n for n in R if R[n]["horizons"][h]["astro"] == lbl and R[n]["horizons"][h]["conf"] == lbl]
sh = lambda L: ", ".join(short(n) for n in L) or "none"
up = sorted(set(both("Bullish", "week")) | set(both("Bullish", "month")))
dn = sorted(set(both("Bearish", "week")) | set(both("Bearish", "month")))
board = []
for n in R:
    for h in SHORT:
        c = R[n]["horizons"][h]
        if c["astro"] in ("Bullish", "Bearish") and c["conf"] == c["astro"]: board.append((h, n, c))
board.sort(key=lambda x: (SHORT.index(x[0]), -abs(x[2]["score"])))
mk = M.get("market", {}); br = mk.get("breadth", {}); vx = mk.get("vix", {}); nf = M["nifty"]
figs = (f'<div><b>{num(nf["close"])}</b><span>Nifty 50, {fd(M["data_date"])}</span></div>'
        f'<div><b>{num(nf["perf"].get("1D"), 2, "%")}</b><span>Nifty 50 one day</span></div>'
        + (f'<div><b>{br.get("advances")} / {br.get("declines")}</b><span>Advances / declines</span></div>' if br else "")
        + (f'<div><b>{num(vx.get("close"))}</b><span>India VIX</span></div>' if vx else "")
        + f'<div><b>{len(board)}</b><span>Calls where both columns agree (12 months or less)</span></div>')
FXI = s["extra"].get("fixed") or {}
def _nx(k): return fd(FXI["next"][k]) if FXI.get("next", {}).get(k) else "n/a"
sched = (f'<p class="mut small"><b>Refresh dates.</b> Tomorrow refreshes after every close. Next week is fixed after the week\'s last trading day '
         f'(next: {_nx("week")}), next month after the month\'s last trading day (next: {_nx("month")}), and the year calls after December\'s last trading day '
         f'(next: {_nx("year")}). This week, This month and This year hold the period now running until it closes; Next week, Next month and Next year are the whole period after it.</p>')
stale = (f'<p class="note warn"><b>Data is stale.</b> The newest NSE close here is {fd(M["data_date"])}, but the last trading day was {fd(M["expected_data_date"])}.</p>' if M["stale"] else "")
lead = (f'<b>{E(sh(up))}</b>: chart and price agree on up over the next week or month.' if up
        else "No sector has chart and price agreeing on up over the next week or month.")
if dn: lead += f' <b>{E(sh(dn))}</b>: both agree on down.'

W = {n: R[n]["horizons"]["week"] for n in R}
def nw_row(n):
    c = W[n]; f = c["top"][0][0] if c["top"] else "no strong factor"
    pv = f'price {c["pstate"]} ({c["P"]:+g})' if c["P"] is not None else "no price view"
    vol = c["vol"]["label"] if c["vol"] else "n/a"
    return (f'<tr><td><a href="#{slug(n)}">{E(short(n))}</a></td><td>{chip(c["astro"])} {chip(c["conf"])}</td>'
            f'<td>{E(f)}; {E(pv)}; turnover {E(vol)}</td><td>{trig(c["trigger"])}</td></tr>')
groups = [("Both columns up", [n for n, c in W.items() if c["astro"] == "Bullish" and c["conf"] == "Bullish"], lambda n: -W[n]["score"]),
          ("Chart up, price not yet confirming", [n for n, c in W.items() if c["astro"] == "Bullish" and c["conf"] == "Neutral"], lambda n: -W[n]["score"]),
          ("Price up, chart neutral", [n for n, c in W.items() if c["conf"] == "Bullish" and c["astro"] == "Neutral"], lambda n: -(W[n]["P"] or 0)),
          ("Weak or stay away", [n for n, c in W.items() if c["astro"] == "Bearish" or c["conf"] in ("Bearish", "Stay away")], lambda n: W[n]["score"])]
nextweek = "".join(f'<div class="card"><h3>{E(t)} <span class="mut">{len(L)}</span></h3>'
                   + (table(["Index", "Astro / confirmed", "Why", "Next trigger"], [nw_row(n) for n in sorted(L, key=k)], "stack") if L else '<p class="mut">None this week.</p>')
                   + "</div>" for t, L, k in groups)
ch = s.get("changes")
if ch is None: changes = '<p class="mut">No earlier build to compare with yet.</p>'
elif not ch["items"]: changes = f'<p class="mut">No label changed since {fd(ch["vs"])}.</p>'
else:
    changes = (f'<p class="mut small">Compared with the build of {fd(ch["vs"])}.</p>' + table(["Index", "Horizon", "Column", "Was", "Now"],
               [f'<tr><td>{E(short(c["name"]))}</td><td>{E(HZ[c["h"]]["label"])}</td><td>{"Astro only" if c["col"] == "astro" else "Astro + price"}</td><td>{chip(c["old"])}</td><td>{chip(c["new"])}</td></tr>' for c in ch["items"]], "stack"))

# ------------------------------------------------------------------ Nifty 50 and Bank Nifty
def why_short(r):
    out = [f'<li><b>{E(w["p"])} {w["v"]:+.2f}</b> <span class="mut">in {E(w["sign"])}: {E(w["state"])}</span></li>' for w in r.get("reasons", [])]
    return f'<ul class="drv">{"".join(out)}</ul>' if out else E(", ".join(f"{p} {v:+.2f}" for p, v in r["drivers"]))

def wtable(rows, fmt):
    out = []
    for r in rows:
        ecl = f'<small>{E("; ".join(r["eclipse"]))}</small>' if r["eclipse"] else ""
        out.append(f'<tr><td>{fmt(r)}</td><td>{chip(r["bias"])}{lean(r["score"], r["bias"])}</td><td>{chip(r["conf"])}<small>{E(r["why"])}</small></td>'
                   f'<td><b>{r["score"]:+.2f}</b><small>+{r["pos"]:.2f} / −{r["neg"]:.2f}</small></td><td>{why_short(r)}{ecl}</td></tr>')
    return table(["Window", "Astro only", "Astro + price", "Score", "What drives it"], out, "stack")

def dstr(t): return f' ({t["delta"]:+.2f})' if t.get("delta") else ""
def lv_block(n):
    if not LV: return '<p class="mut">Key levels are added by the daily run.</p>'
    cur = LV["current"][n]; cols = ""
    for h in ("tomorrow", "week", "month"):
        L = cur[h]; c = L["close"]; pv = L["pivots"]
        rows = "".join(f'<tr class="{"pp" if k == "P" else ""}"><td>{k}</td><td>{num(v, 0)}</td><td class="mut">{(v / c - 1) * 100:+.1f}%</td></tr>' for k, v in pv.items())
        sq = "".join(f'<tr><td>{E(x["label"])}</td><td>{num(x["v"], 0)}</td><td class="mut">{(x["v"] / c - 1) * 100:+.1f}%</td></tr>' for x in L["sq9"])
        gd = "".join(f'<li>{fd(g["date"])}: {g["days"]} days from {E(g["anchor"])} ({fd(g["anchor_date"])}){" · small edge in test" if g["days"] in (120, 180) else ""}</li>' for g in L["gann_dates"]) or '<li class="mut">none in this window</li>'
        tg = "".join(f'<li>{fd(t["date"])}: {E(t["text"])}{dstr(t)}</li>' for t in L["triggers"]) or '<li class="mut">none in this window</li>'
        base = ("the session of " + fd(L["base_to"])) if h == "tomorrow" else ("sessions " + fds(L["base_from"]) + " to " + fds(L["base_to"]))
        cols += (f'<div class="card lv"><h4>{E(L["label"])}</h4><p class="mut small">{fd(L["from"])} to {fd(L["to"])}. Built from {base}: high {num(L["high"], 0)}, low {num(L["low"], 0)}, close {num(c, 0)}.</p>'
                 f'<p class="rng"><span>Typical range</span><b>{num(L["range"][0], 0)} to {num(L["range"][1], 0)}</b><small>ATR(14) {num(L["atr14"], 0)}</small></p>'
                 f'<table class="lvt"><thead><tr><th>Pivot</th><th>Level</th><th>From close</th></tr></thead><tbody>{rows}</tbody></table>'
                 f'<table class="lvt"><thead><tr><th>Gann Sq. of 9</th><th>Level</th><th>From close</th></tr></thead><tbody>{sq}</tbody></table>'
                 f'<p class="small"><b>Gann time dates</b></p><ul class="small tight">{gd}</ul><p class="small"><b>Astro triggers</b> <span class="mut">(score change)</span></p><ul class="small tight">{tg}</ul></div>')
    bt, fw = LV["backtest"][n], LV["forward"][n]
    beh = table(["Window", "Stayed inside S1 to R1", "Inside S2 to R2", "Inside typical range", "Touched pivot", "Closed above pivot", "Touched ±45° Sq. of 9", "Windows"],
                [f'<tr><td>{E(HZ[h]["label"])}</td><td>{pcx(bt[h]["in_r1s1"])}</td><td>{pcx(bt[h]["in_r2s2"])}</td><td>{pcx(bt[h]["in_range"])}</td><td>{pcx(bt[h]["touched_p"])}</td><td>{pcx(bt[h]["close_above_p"])}</td><td>{pcx(bt[h]["sq45"])}</td><td>{bt[h]["n"]}</td></tr>' for h in ("tomorrow", "week", "month")], "stack")
    nres = sum(fw[h]["n"] for h in fw)
    return (f'<div class="lvg">{cols}</div><h4 style="margin-top:16px">How these levels have behaved, {fd(LV["bt_from"])} to {fd(LV["data_date"])}</h4>{beh}'
            '<p class="mut small">The same rules run on stored NSE history, windows not overlapping. Read it as how wide each band usually is. The ±45° Square of Nine levels sit close to the close, '
            f'so price touches them almost every time and they say little on their own. The forward journal for these levels starts today; {nres} window(s) resolved so far.</p>')

def idx_section(n, intro):
    d = X.get("idx", {}).get(n)
    if not d: return ""
    pa = d["price"]; pf = pa["perf"]; c = pa["close"]
    def dist(m): return f'{num(m, 0)} <span class="mut">({(c / m - 1) * 100:+.1f}%)</span>' if m else "n/a"
    yrs = {}
    for r in d["monthly"]: yrs.setdefault(r["from"][:4], []).append(r)
    mon = ""
    for i, (y, v) in enumerate(sorted(yrs.items())):
        cnt = ", ".join(f'{sum(r["bias"] == b for r in v)} {b}' for b in ("Bullish", "Bearish", "Stay away", "Neutral"))
        mon += (f'<details{" open" if i == 0 else ""}><summary><b>{y}</b> <span class="mut">{cnt} months</span></summary>'
                + wtable(v, lambda r: dt.date.fromisoformat(r["from"]).strftime("%b %Y")) + "</details>")
    key_ = "bank_delta" if n == "Nifty Bank" else "nifty_delta"
    lim = (dt.date.fromisoformat(M["run_date"]) + dt.timedelta(days=365)).isoformat()
    key = sorted([e for e in X.get("impacts", []) if e.get(key_) and e["date"] <= lim], key=lambda e: -abs(e[key_]))[:8]
    keyl = "".join(f'<li><b>{fd(e["date"])}</b>: {E(e["text"])}, score {e[key_]:+.2f}</li>' for e in sorted(key, key=lambda e: e["date"])) or "<li>none</li>"
    hz = table(["Horizon", "Price state", "Components"], [f'<tr><td>{h}</td><td>{E(v["state"])} ({v["P"]:+g})</td><td>{E("; ".join(f"{k} {x:+g}" for k, x in v["components"]))}</td></tr>' for h, v in pa["horizons"].items()], "stack")
    w0 = d["daily"][0]
    whyfull = "".join(f'<li><b>{E(w["p"])} {w["v"]:+.2f}</b>: in {E(w["sign"])}, {E(w["state"])}, planet score {w["planet"]:+.2f}. It {E(w["role"])}.</li>' for w in w0.get("reasons", []))
    return f'''<section class="idx" id="ix-{slug(n)}"><h2>{E(short(n))}</h2>
<div class="figs"><div><b>{num(c)}</b><span>Close, {fd(pa["asof"])}</span></div><div><b>{num(pf.get("1D"), 2, "%")}</b><span>One day</span></div>
<div><b>{num(pf.get("1M"), 2, "%")}</b><span>One month</span></div><div><b>{num(pf.get("1Y"), 2, "%")}</b><span>One year</span></div>
<div><b>{chip(w0["bias"])}{lean(w0["score"], w0["bias"])}</b><span>Astro, {fd(w0["from"])}</span></div><div><b>{chip(w0["conf"])}</b><span>Astro + price, {fd(w0["from"])}</span></div></div>
<p class="small">20DMA {dist(pa["ma20"])} · 50DMA {dist(pa["ma50"])} · 200DMA {dist(pa["ma200"])} · TRL {num(pa["trl"], 0)} · 52-week high {num(pf.get("hi52"), 0)} ({fd(pf.get("hi52_date"))}), low {num(pf.get("lo52"), 0)} ({fd(pf.get("lo52_date"))}) · P/E {num(pa.get("pe"))}</p>
<div class="card explain"><h3>Reading the drivers</h3><p>{intro}</p>
<p>Each driver is one planet's net pull on the score. For {fd(w0["from"])}:</p><ul>{whyfull}</ul>
<p class="mut small">A call needs a score of +0.6 or more (Bullish) or −0.6 or less (Bearish), the same rule as every sector. "Leans up" or "leans down" marks a Neutral score of ±0.3 or more; it helps reading and is not scored.</p></div>
<h3>Key levels</h3>{lv_block(n)}
<h3>Next 10 trading days</h3>{wtable(d["daily"], lambda r: dt.date.fromisoformat(r["from"]).strftime("%a %d %b"))}
<h3>Week by week</h3><p class="mut small">Fixed {fd(d.get("weekly_fixed_on"))}; refreshed after each week's last trading day.</p>{wtable(d["weekly"], lambda r: fds(r["from"]) + " to " + fds(r["to"]))}
<h3>Month by month to December 2030</h3><p class="mut small">Fixed {fd(d.get("monthly_fixed_on"))}; refreshed after each month's last trading day.</p>{mon}
<div class="cols"><div><h3>Dates that move it most in the next 12 months</h3><ul>{keyl}</ul></div>
<div><h3>Price state behind the confirmed column</h3>{hz}</div></div></section>'''

rul_bank = " and ".join(f"{k} {v:g}" for k, v in X.get("idx", {}).get("Nifty Bank", {}).get("rulers", {}).items())
nifty_intro = ("Nifty 50's astro score is the average of the 20 sector scores (Bank Nifty included). Planets that help some sectors and hurt others cancel out in the average, "
               "so Nifty 50 sits near zero and shows Neutral far more often than any single sector. That is the rule working as written, not missing data.")
bank_intro = f"Bank Nifty's rulers are {E(rul_bank)}, so its score moves only with those two planets: their sign, retrograde, combustion and the aspects they receive."
idx_html = idx_section("Nifty 50", nifty_intro) + idx_section("Nifty Bank", bank_intro)

# ------------------------------------------------------------------ detail
def evidence(c):
    if c["pcomp"] is None: return "No price view beyond a year."
    return f'Price score {c["P"]:+g} ({c["pstate"]}): ' + E("; ".join(f"{k} {v:+g}" for k, v in c["pcomp"])) + "."
def volev(c, p):
    if c["vol"] is None or not p: return "n/a"
    v = c["vol"]; ud = f'; up/down volume {c["updown"]:.2f}x' if c["updown"] is not None else ""
    return f'Turnover {num(p["turnover_cr"], 0)} cr vs 20-day average {num(p["turnover_20d_avg"], 0)} cr = {num(v["ratio"])}x ({E(v["label"])}){ud}. Evidence only, no weight.'
def detail(n):
    r = R[n]; p = r.get("price"); rows = []
    for h in HK:
        c = r["horizons"][h]
        facs = "; ".join(f'{E(k)} {v:+.2f}' for k, v in c["top"]) or "none above zero"
        cav = "".join(f"<li>{E(x)}</li>" for x in c["caveats"]) or "<li>none</li>"
        sf = sofar(c); sf = f"<small>{E(sf)}</small>" if sf else ""
        rows.append(f'<tr><td>{E(HZ[h]["label"])}<small>{fd(c["from"])} to {fd(c["to"])}</small>{fixtag(h)}{sf}</td><td>{chip(c["astro"])}<small>score {c["score"]:+.2f}</small></td>'
                    f'<td>{chip(c["conf"])}<small>{E(c["why"])}</small></td><td>{trig(c["trigger"])}</td>'
                    f'<td class="w"><b>Astro:</b> {facs}<br><b>Price:</b> {evidence(c)}<br><b>Volume:</b> {volev(c, p)}<ul class="cav">{cav}</ul></td></tr>')
    pf = p["perf"] if p else {}
    perf = " · ".join(f'{k} {num(pf.get(k), 2, "%") or "blank"}' for k in ("1D", "1W", "1M", "3M", "6M", "1Y", "2Y")) if p else "No price data"
    meta = (f'Close {num(p["close"])} on {fd(p["asof"])} · P/E {num(p["pe"])} · 52-week high {num(pf.get("hi52"))}, low {num(pf.get("lo52"))}'
            + (" · about one year of history" if p.get("short_history") else "")) if p else ""
    gl = "; ".join(f'{fd(g["date"])} ({g["days"]}d from {g["anchor"]}{", small edge in test" if g["days"] in (120, 180) else ""})' for g in s["gann"] if g["name"] == n) or "none in the next 200 days"
    wk = r["horizons"]["week"]
    return (f'<details id="{slug(n)}"><summary><b>{E(short(n))}</b> <span class="mut">{E(r["kind"])} · next week</span> {chip(wk["astro"])} {chip(wk["conf"])}</summary>'
            f'<div class="dbody"><p class="mut small">{meta}<br>Returns: {perf}<br>Gann dates: {gl}</p>'
            + table(["Horizon", "Astro only", "Astro + price", "Next trigger", "Evidence and caveats"], rows, "stack det") + "</div></details>")

# ------------------------------------------------------------------ board, stocks
board_rows = [f'<tr><td>{E(HZ[h]["label"])}</td><td><a href="#{slug(n)}">{E(short(n))}</a></td><td>{chip(c["conf"])}</td><td>{fd(c["from"])} to {fd(c["to"])}</td><td>{trig(c["trigger"])}</td><td>{E(c["vol"]["label"] if c["vol"] else "")}</td><td class="small">{E("; ".join(c["caveats"]) or "none")}</td></tr>' for h, n, c in board] \
    or ['<tr><td colspan="7">No index has both columns agreeing today.</td></tr>']
ST = X.get("stocks")
if ST and ST.get("rows"):
    stocks = (f'<p class="mut">Built {fd(ST["date"])} from NSE data for sectors where both columns agree next week. Paper trading only.</p>'
              + table(["Stock", "Sector call", "Close", "Trend", "Entry zone", "Invalidation", "Review", "Notes"],
                      [f'<tr><td><b>{E(r["symbol"])}</b><small>{E(short(r["sector"]))}</small></td><td>{chip(r["call"])}</td><td>{num(r["close"])}</td><td>{E(r["trend"])}</td><td>{E(r["entry"])}</td><td>{E(r["invalid"])}</td><td>{fd(r["review"])}</td><td class="small">{E("; ".join(r["notes"]) or "none")}</td></tr>' for r in ST["rows"]], "stack"))
else:
    stocks = ('<p>The stock list starts on the fifth daily run, as in the plan, and then refreshes every Friday. It covers the largest stocks in each sector where both columns agree next week, '
              'with entry zone, invalidation level, review date and a corporate-action check.</p>')

# ------------------------------------------------------------------ v0.7 stock board: every stock in NSE's constituent lists, by sector
ss = lambda n: re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")
SB = X.get("stockboard")
ORDER = [n for n in s["sectors"]] + [n for n in s["themes"]]
def pctc(x):
    if x is None: return '<td data-v="">blank</td>'
    return f'<td data-v="{x}" class="{"up" if x > 0 else ("dn" if x < 0 else "")}">{x:+.2f}%</td>'
def vsma(c, m):
    return pctc(round((c / m - 1) * 100, 2) if m else None)
def agree(call, st):
    if call in ("Bullish", "Bearish") and st in ("up", "down"):
        return "Agrees" if (call == "Bullish") == (st == "up") else "Against"
    return "No signal"
if SB and SB.get("stocks"):
    stk = SB["stocks"]
    cnt = {n: sum(1 for v in stk.values() if n in v["idx"]) for n in ORDER}
    inds = sorted({v["industry"] for v in stk.values() if v["industry"]})
    opts = "".join(f'<option value="{ss(n)}">{E(short(n))} ({cnt[n]})</option>' for n in ORDER if cnt.get(n))
    iopts = "".join(f'<option value="{ss(i)}">{E(i)}</option>' for i in inds)
    cards = ""
    for n in ORDER:
        if not cnt.get(n): continue
        w, m_ = R[n]["horizons"].get("thisweek") or R[n]["horizons"]["week"], R[n]["horizons"]["week"]
        cards += (f'<div class="sc card" data-for="{ss(n)}" data-call="{E(w["conf"])}" hidden><b>{E(short(n))}</b> · {cnt[n]} stocks · '
                  f'this week <span class="cc">{chip(w["conf"])}</span> <span class="mut small">astro only</span> {chip(w["astro"])} · next week {chip(m_["conf"])} '
                  f'· <a href="#{slug(n)}">sector details</a></div>')
    trs = []
    for sym, v in sorted(stk.items()):
        idxs = [n for n in ORDER if n in v["idx"]]
        prim = idxs[0] if idxs else None
        call = (R[prim]["horizons"].get("thisweek") or R[prim]["horizons"]["week"])["conf"] if prim else None
        wk = v.get("week") or {}; st = wk.get("state")
        hi = v.get("hi52"); fh = round((v["close"] / hi - 1) * 100, 2) if hi else None
        trs.append(f'<tr data-idx="{" ".join(ss(n) for n in idxs)}" data-ind="{ss(v["industry"])}" data-t="{st or ""}" data-q="{E((sym + " " + v["name"]).lower())}" data-w="{st or ""}">'
                   f'<th scope="row"><b>{E(sym)}</b><small>{E(v["name"])}</small><small class="mut">{E(", ".join(short(n) for n in idxs) or v["industry"])}</small></th>'
                   f'<td data-v="{v["close"]}">{num(v["close"])}</td>{pctc(v["chg"]["1D"])}{pctc(v["chg"]["1W"])}{pctc(v["chg"]["1M"])}{pctc(v["chg"]["3M"])}'
                   f'{vsma(v["close"], v.get("ma50"))}{vsma(v["close"], v.get("ma200"))}{pctc(fh)}'
                   f'<td data-v="{v.get("vratio") or ""}">{num(v.get("vratio"), 2, "×") or "blank"}</td>'
                   f'<td data-v="{wk.get("P", "")}">{E(st or "short history")}{f"<small>P {wk[chr(80)]:+g}</small>" if wk else ""}</td>'
                   f'<td class="call" data-def="{E(call or "")}">{chip(call) if call else "<span class=mut>no sector index</span>"}</td>'
                   f'<td class="ag">{agree(call, st) if call else ""}</td></tr>')
    heads = ["Stock", "Close", "1D", "1W", "1M", "3M", "vs 50DMA", "vs 200DMA", "From 52w high", "Volume vs 20d", "Week trend", "Sector call this week", "Stock vs sector"]
    th = "".join(f'<th data-sort="{i}" role="button" tabindex="0">{h}</th>' for i, h in enumerate(heads))
    board = (f'<p class="mut small">{SB["n"]} stocks from NSE\'s official index constituent lists, prices from NSE\'s equity end-of-day file of {fd(SB["date"])}. '
             'A stock takes its sector\'s astro call; it has no chart of its own. "Stock vs sector" compares the stock\'s own week trend (the same price score P the sectors use) '
             'with the sector\'s next-week Astro + price call. Research for paper trading only, not a recommendation.</p>'
             f'<div class="sb" data-sec="all" data-ind="all" data-t="all"><div class="ctl sbc">'
             f'<label>Sector or theme <select data-k="sec"><option value="all">All stocks ({SB["n"]})</option>{opts}</select></label>'
             f'<label>NSE industry <select data-k="ind"><option value="all">All</option>{iopts}</select></label>'
             '<label>Week trend <select data-k="t"><option value="all">All</option><option value="up">Up</option><option value="mixed">Mixed</option><option value="down">Down</option></select></label>'
             '<label>Find <input type="search" data-k="q" placeholder="Symbol or name"></label><p class="count mut small" aria-live="polite"></p></div>'
             f'{cards}<div class="tw"><table class="grid sbt"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div></div>')
    if SB.get("missing"): board += f'<p class="mut small">No price today for: {E(", ".join(SB["missing"][:40]))}{" and more" if len(SB["missing"]) > 40 else ""}.</p>'
else:
    board = '<p>The stock board fills after the first GitHub run that downloads NSE\'s constituent lists and a year of equity end-of-day files.</p>'

# ------------------------------------------------------------------ calendar
KN = {"ingress": "Sign change", "station": "Station", "combustion": "Combustion", "eclipse": "Eclipse"}
def imp_row(e):
    fl = "".join(f"<li>{E(f)}</li>" for f in e.get("flips", []))
    sect = ", ".join(f'{short(x["name"])} {x["delta"]:+.2f}' for x in e.get("sectors", [])[:6])
    nb = f'{e["nifty_delta"]:+.2f} / {e["bank_delta"]:+.2f}' if e.get("nifty_delta") not in (None, 0) or e.get("bank_delta") not in (None, 0) else ""
    return (f'<tr><td>{fd(e["date"])}</td><td>{E(KN.get(e["kind"], e["kind"]))}</td><td><b>{E(e["text"])}</b><br>{E(e["effect"])}'
            + (f'<small>Score change: {E(sect)}</small>' if sect else "") + (f'<ul class="cav">{fl}</ul>' if fl else "") + f'</td><td>{nb}</td></tr>')
years = {}
for e in X.get("impacts", []): years.setdefault(e["date"][:4], []).append(e)
cal = "".join(f'<details{" open" if i == 0 else ""}><summary><b>{y}</b> <span class="mut">{len(v)} events</span></summary>'
              + table(["Date", "Type", "Event and expected effect", "Nifty / Bank"], [imp_row(e) for e in v], "stack") + "</details>" for i, (y, v) in enumerate(sorted(years.items())))
gann_rows = [f'<tr><td>{fd(g["date"])}</td><td>Gann {g["days"]}-day</td><td>{E(short(g["name"]))}: {g["days"]} days from {E(g["anchor"])} on {fd(g["anchor_date"])}</td><td>{E(g.get("status") or "")}{"" if g["name"] == "Nifty 50" else " (tested on Nifty 50 only)"}</td></tr>'
             for g in s["gann"] if g["name"] in ("Nifty 50", "Nifty Bank") or g["days"] in (120, 180)]
snap = [f'<tr><td>{E(k)}</td><td>{E(v["sign"])} {v["deg"]:.1f}°</td><td>{"retrograde" if v["retro"] else ""}{" combust" if v["combust"] else ""}</td><td>{v["score"]:+.2f}</td></tr>' for k, v in s["snapshot"].items()]

# ------------------------------------------------------------------ journal
A = J["all"]
def pct(h, n): return f"{h}/{n} ({h / n * 100:.0f}%)" if n else "none yet"
fac = [f'<tr><td>{E(k)}</td><td>{v["n"]}</td><td>{pct(v["hits"], v["n"])}</td><td>50%</td><td>untested</td></tr>' for k, v in A["factors"].items()] or ['<tr><td colspan="5">No call window has closed yet.</td></tr>']
byh = [f'<tr><td>{E(HZ[h]["label"])}</td><td>{J["by_h"][h]["resolved"]}</td><td>{pct(J["by_h"][h]["astro_hits"], J["by_h"][h]["astro_dir"])}</td><td>{pct(J["by_h"][h]["conf_hits"], J["by_h"][h]["conf_dir"])}</td><td>{J["by_h"][h]["brier"] if J["by_h"][h]["brier"] is not None else "none yet"}</td></tr>' for h in SHORT]
jidx = [f'<tr><td>{E(short(n))}</td><td>{E(HZ[h]["label"])}</td><td>{d[h]["resolved"]}</td><td>{pct(d[h]["astro_hits"], d[h]["astro_dir"])}</td><td>{pct(d[h]["conf_hits"], d[h]["conf_dir"])}</td></tr>'
        for n, d in J.get("idx", {}).items() for h in ("tomorrow", "week", "month")]
if LV:
    lvj = [f'<tr><td>{E(short(n))}</td><td>{E(HZ[h]["label"])}</td><td>{v["n"]}</td><td>{pcx(v["in_r1s1"])}</td><td>{pcx(v["in_r2s2"])}</td><td>{pcx(v["in_range"])}</td><td>{pcx(v["close_above_p"])}</td></tr>'
           for n, hs in LV["forward"].items() for h, v in hs.items()]
    recent = [f'<tr><td>{fd(x["run"])}</td><td>{E(short(x["name"]))}</td><td>{E(HZ[x["h"]]["label"])}<small>{fd(x["from"])} to {fd(x["to"])}</small></td><td>{E(x["outcome"]["text"])}</td></tr>' for x in reversed(LV["history"][-20:])] \
        or ['<tr><td colspan="4">The first level windows close after the next trading day.</td></tr>']
    lvjournal = (table(["Index", "Window", "Resolved", "Inside S1 to R1", "Inside S2 to R2", "Inside typical range", "Closed above pivot"], lvj, "stack")
                 + "<h3>Latest level outcomes</h3>" + table(["Set on", "Index", "Window", "What price did"], recent, "stack"))
else: lvjournal = '<p class="mut">Starts with the next daily run.</p>'
ES = X.get("eventstudy")
def esr(lbl, v):
    def c(x): return f'{x["rate"]}% of {x["n"]} (p {x["p"]})' if x["n"] else "none"
    return f'<tr><td>{E(lbl)}</td><td>{c(v["5"] if "5" in v else v[5])}</td><td>{c(v["20"] if "20" in v else v[20])}</td></tr>'
es_html = ((f'<p>Tested on NSE history {fd(ES["from"])} to {fd(ES["to"])}: {ES["events_tested"]} past events. A hit is the index then beating (or lagging) Nifty 50 over the next 5 or 20 trading days, as the calendar predicts. Baseline 50%.</p>'
            + table(["Group", "5 trading days", "20 trading days"], [esr("All events", ES["overall"])] + [esr(k.capitalize(), v) for k, v in ES["by_kind"].items()] + [esr(p, v) for p, v in ES["by_planet"].items()], "stack")
            + '<p class="mut small">Two years of data, sector indices that move together and overlapping windows make these p-values too optimistic, and testing many groups throws up a few low ones by chance. A group counts only if it also holds up in the forward journal.</p>')
           if ES else "<p>Not run yet.</p>")
# ---- v1.0: next 3 months of planet events (data/calendar3m.json) and the planetary event backtest
C3F = os.path.join(ROOT, "data", "calendar3m.json")
C3 = json.load(open(C3F)) if os.path.exists(C3F) else None
def _ev_note(k):
    if not C3 or not k: return '<span class="mut">Not tested</span>'
    r = C3["evidence"]["nifty50"].get(k)
    if not r: return '<span class="mut">Not tested</span>'
    if k == "solar_eclipse": return '<b>Watch the 5 sessions after.</b> Nifty 50 fell after 8 of 10 (avg −1.87% over 5 sessions); not significant after correcting for many tests'
    d5 = r["d5"]; return f'Tested, no edge (Nifty 50 5-session {d5[0]:+.2f}% vs {C3["evidence"]["baseline"]["d5"]:+.2f}% baseline, p {d5[1]})'
KIND3 = {"ingress": "Sign change", "station_retrograde": "Station", "station_direct": "Station", "new_moon": "Moon", "full_moon": "Moon",
         "solar_eclipse": "Eclipse", "lunar_eclipse": "Eclipse", "conjunction": "Conjunction", "square": "Aspect", "opposition": "Aspect"}
if C3:
    def _exp(x):
        """v1.1: Dalal Panchang's call for a lore sector that morning, and the event's own push on its score."""
        if not x: return '<span class="mut">no desk rule for this sector</span>'
        pu = x["push"]; arrow = (f' <span class="up">&#9650;{pu:+.2f}</span>' if pu >= 0.05 else f' <span class="dn">&#9660;{pu:+.2f}</span>' if pu <= -0.05 else ' <span class="mut">event: no push</span>')
        return chip(x["label"]) + f' <span class="mut">{x["score"]:+.2f}</span>' + arrow + (f' <span class="mut">({E(x["why"])})</span>' if x.get("why") else "")
    def _expcell(e):
        X_ = e.get("expect") or {}
        return "".join(f'<div style="margin-bottom:4px"><b>{E(n)}</b> {_exp(X_.get(n))}</div>' for n in e["lore"]) + \
            f'<div class="mut">Dalal Panchang call, {fd(e.get("expect_sky"))} 09:15 sky</div>'
    c3rows = [f'<tr class="t{e["tier"]}"><td>{fd(e["date"])}<br><span class="small">{e["ist"][11:]} IST</span></td><td>{E(e["text"])}<div class="small mut">{KIND3.get(e["kind"], "")}, tier {e["tier"]}</div></td>'
              f'<td>{E(e["pos"])}<div class="small mut">{E(e["nak"])}</div></td><td class="small">{_expcell(e)}</td>'
              f'<td>{fd(e["first_session"])}<div class="small mut">{E(e["timing"])}</div></td><td class="small">{_ev_note(e.get("evidence"))}</td></tr>' for e in C3["events"]]
    hm = C3.get("holiday_years_missing") or []
    # v1.1: past events, last 3 months, with the NSE close-to-close move after each (blank until the sessions are in)
    def _mv(m):
        if not m or m.get("d1") is None: return '<td class="mut">Not yet</td><td class="mut">Not yet</td>'
        f = lambda x: '<span class="mut">Not yet</span>' if x is None else f'<span class="{"up" if x > 0 else "dn" if x < 0 else ""}">{x:+.2f}%</span>'
        return f'<td>{f(m["d1"])}</td><td>{f(m["d5"])}</td>'
    def _secmv(e):
        f = lambda x: '<span class="mut">not yet</span>' if x is None else f'<span class="{"up" if x > 0 else "dn" if x < 0 else ""}">{x:+.2f}%</span>'
        X_ = e.get("expect") or {}; out = []
        for n in e["lore"]:
            m = (e.get("sector_move") or {}).get(n); x = X_.get(n)
            mv = f'{f(m["d1"])} / {f(m["d5"])}' if m and m.get("d1") is not None else '<span class="mut">no NSE data yet</span>'
            hv = ""
            if x and x["label"] in ("Bullish", "Bearish"):
                h = x.get("hit_d5")
                hv = ' <span class="mut">5-session check: not yet</span>' if h is None else (f' <b class="up">&#10003; held</b> <span class="mut">({x["rel_d5"]:+.2f} vs Nifty 50)</span>' if h else f' <b class="dn">&#10007; failed</b> <span class="mut">({x["rel_d5"]:+.2f} vs Nifty 50)</span>')
            elif x: hv = ' <span class="mut">not scored</span>'
            out.append(f'<div style="margin-bottom:6px"><b>{E(n)}</b> {_exp(x)}<br>moved {mv}{hv}</div>')
        return "".join(out) + f'<div class="mut">Call from the {fd(e.get("expect_sky"))} 09:15 sky; moves over 1 / 5 sessions from the {fd(e.get("measure_from"))} session</div>'
    H3 = C3.get("history", [])
    _v = C3.get("validation") or {}
    _valline = (f'<b>So far: {_v["hits_d5"]} of {_v["scored_d5"]} Bullish or Bearish calls on linked sectors held over 5 sessions ({100 * _v["hits_d5"] / _v["scored_d5"]:.0f}%; a coin flip is 50%).</b> ' if _v.get("scored_d5") else "")
    hrows = [f'<tr class="t{e["tier"]}"><td>{fd(e["date"])}<br><span class="small">{e["ist"][11:]} IST</span></td><td>{E(e["text"])}<div class="small mut">{KIND3.get(e["kind"], "")}, tier {e["tier"]}</div></td>'
             f'<td>{E(e["pos"])}<div class="small mut">{E(e["nak"])}</div></td><td class="small">{_secmv(e)}</td><td>{fd(e["first_session"])}<div class="small mut">{E(e["timing"])}</div></td>'
             + _mv(e.get("move", {}).get("nifty_50")) + _mv(e.get("move", {}).get("nifty_bank")) + '</tr>' for e in H3]
    hist3 = ((f'<p class="mut small">{len(H3)} events from {fd(C3.get("history_from"))} up to {E(C3.get("asof", ""))} IST, newest first, kept for later study. '
              f'{_valline}Each sector shows Dalal Panchang&#39;s expected call, its own index move over 1 and 5 sessions, and whether the call held: Bullish holds if the sector beat Nifty 50 over 5 sessions, Bearish if it lagged (the journal&#39;s rule); Neutral and Stay away are not scored. The move is the index close-to-close change from the close before the first session whose 09:15 sky holds the event (for an event during market hours, the next session): 1 session is that session, 5 sessions runs to the fifth. '
              'Closes are NSE end-of-day index values. "Not yet" means those sessions have not happened. One event says little; use these with the backtest above, not alone.</p>'
              + '<details><summary><b>Show the past 3 months</b></summary>'
              + table(["IST", "Event", "Position", "Sector links: expected and actual", "First NSE session", "Nifty 50, 1 session", "Nifty 50, 5 sessions", "Bank Nifty, 1 session", "Bank Nifty, 5 sessions"], hrows, "stack") + '</details>')
             if H3 else '<p class="mut">Fills from the next refresh.</p>')
    cal3 = (f'<p class="mut small">{len(C3["events"])} events from {E(C3.get("asof") or C3["from"])} IST for {C3["days"]} days. Rebuilt on every daily run and every Saturday morning, so it always runs 3 months ahead. {E(C3["settings"])}. Positions are sidereal. Tier is traditional emphasis, not measured impact: tier 1 is eclipses, stations of Mars and slower planets, slow-planet sign changes and node conjunctions with the Sun, Mars, Jupiter or Saturn. A station is a window of days, not a minute. Sector links are traditional lore: the lore names the sectors but gives no direction. The expected call beside each is Dalal Panchang&#39;s own rule (unchanged v0.1 scoring) for that sector on the first 09:15 IST sky after the event, with the push this event alone gives its score (&#9650; up, &#9660; down). Untested until the journal supports it. The last column is the planetary event backtest (Nifty 50, Dec 2021 to Dec 2026).'
            + (f' First NSE session uses weekends only for {", ".join(hm)}: NSE has not published that holiday list yet.' if hm else '') + '</p>'
            + table(["IST", "Event", "Position", "Sector links: Dalal Panchang's expected call", "First NSE session", "Backtest"], c3rows, "stack"))
    EVB = C3["evidence"]; bl = EVB["baseline"]
    def _c(x): return f'{x[0]:+.2f}% <span class="mut">(p {x[1]})</span>'
    bt_rows = [f'<tr><td>{E(r["label"])}</td><td>{r["n"]}</td><td>{_c(r["d1"])}</td><td>{_c(r["d5"])}</td><td>{_c(r["d20"])}</td></tr>' for r in EVB["nifty50"].values()]
    bt_html = (f'<p>Nifty 50 average return after each event type, Dec 2021 to Dec 2026, against the average day: {bl["d1"]:+.2f}% over 1 session, {bl["d5"]:+.2f}% over 5, {bl["d20"]:+.2f}% over 20. '
               f'Of {EVB["summary"]["tests"]:,} tests across Nifty 50 and the sectors, {EVB["summary"]["p_below_05"]} had p below 0.05, against about {EVB["summary"]["expected_by_chance"]} expected by chance, and none survives a false-discovery correction (lowest q {EVB["summary"]["lowest_q"]}).</p>'
               + table(["Event", "Cases", "1 session", "5 sessions", "20 sessions"], bt_rows, "stack")
               + f'<p class="small">{E(EVB["notes"]["solar_eclipse"])}</p><p class="small">Sectors, 5 sessions after a solar eclipse: '
               + "; ".join(f'{E(x[0].replace("Nifty ", ""))} {x[1]:+.1f}% (p {x[2]})' for x in EVB["solar_sectors"])
               + f'.</p><p class="small">{E(EVB["notes"]["mercury_retrograde_period"])} {E(EVB["notes"]["waxing_moon"])}</p>'
               + '<p class="mut small">Source: the planetary event backtest (16 Dec 2026), ETF closes as index proxies. Display only: no scoring rule changed.</p>')
    nxt = [e for e in C3["events"] if e["kind"] == "solar_eclipse"]
else:
    cal3 = '<p class="mut">Starts with the next daily run.</p>'; hist3 = ''; bt_html = '<p class="mut">Starts with the next daily run.</p>'; nxt = []
ev = ["<tr><td>Nakshatra grades</td><td>Zero weight. No edge in your backtest (p = 0.88).</td></tr>",
      "<tr><td>Mercury retrograde</td><td>Zero weight. No edge, twice: your first backtest (p 0.94) and the planetary event backtest (p 0.73).</td></tr>",
      "<tr><td>Solar eclipse</td><td>Watch flag for the 5 sessions after, not a Bearish call: Nifty 50 fell after 8 of 10 (avg −1.87%, p 0.001), but it does not survive the correction for 1,216 tests.</td></tr>",
      "<tr><td>Lunar eclipse, new and full moon, Sankranti, Mars and slow-planet sign changes, Venus, Mars, Jupiter and Saturn stations</td><td>No edge in the planetary event backtest. Calendar context only.</td></tr>",
      "<tr><td>Gann calendar-day counts from a turn (45 to 360 days)</td><td>Small edge on Nifty 50, 2021 to 2026: 12.3% of dates had a turn within 2 trading days against 8.7% for shifted dates (p 0.03); 19.6% vs 16.4% with smaller turns (p 0.01). Most of it comes from the 120 and 180-day counts. Six rule families were tested, so this may still be luck. Display only.</td></tr>",
      "<tr><td>Gann 90-day reversal</td><td>Did not repeat: 42% against 47% on any day. The earlier 58.4% against 45% is withdrawn.</td></tr>",
      "<tr><td>Gann trading-day counts, seasonal dates, confluence</td><td>No edge in the same test (p 0.35 to 0.98).</td></tr>",
      "<tr><td>Gann anniversaries (1, 2, 3 years)</td><td>Not proven: 13.3% vs 8.7% (p 0.16).</td></tr>",
      "<tr><td>Gann Square of Nine levels</td><td>Untested. Formula checked against your Gann guide: (√P ± 2θ/360)².</td></tr>",
      "<tr><td>Dignity, combustion, retrograde, conjunction, aspects, eclipses</td><td>Untested until the journal supports them.</td></tr>",
      "<tr><td>Theme rulers, Nifty 50 rulers, years 2 to 5</td><td>Untested, provisional.</td></tr>",
      "<tr><td>Turnover confirmation, pivots</td><td>Untested, evidence only.</td></tr>"]

# ------------------------------------------------------------------ page
sectors = [n for n in R if R[n]["kind"] == "sector"]; themes = [n for n in R if R[n]["kind"] == "theme"]
TABS = [("overview", "Overview"), ("indices", "Nifty & Bank Nifty"), ("sectors", "Sectors"), ("themes", "Themes"), ("board", "Trade board"),
        ("stocks", "Stocks"), ("detail", "Detail"), ("calendar", "Calendar"), ("journal", "Journal"), ("method", "Method")]
import sys as _sys; _sys.path.insert(0, os.path.dirname(__file__))
import render_market
MK_HTML, MK_CSS, MK_JS, MK = render_market.build()
if MK_HTML: TABS.insert(6, ("market", "Market"))
import render_news   # v1.2: News tab (the Dandaneeti features)
NW_HTML, NW_CSS, NW_JS = render_news.build()
if NW_HTML: TABS.insert([k for k, _ in TABS].index("market") + 1 if MK_HTML else 6, ("news", "News"))
nav = "".join(f'<a href="#{k}" data-tab="{k}">{E(v)}</a>' for k, v in TABS)
desc = ("Dalal Panchang: a daily-refreshed dashboard of astrology-based bias calls for NSE sector and theme indices, Nifty 50 and Bank Nifty, "
        "each beside a version confirmed by NSE price and turnover, with key levels, triggers, a calendar to 2030, a forecast journal and validation notes.")

CSS = """
:root{color-scheme:light dark;--bg:light-dark(#f4f3f0,#121417);--pan:light-dark(#fff,#1b1e23);--pan2:light-dark(#f8f7f4,#20242a);--ink:light-dark(#16181c,#e8e9ec);
--mut:light-dark(#61656d,#9aa0aa);--rule:light-dark(#e1dfda,#2c3038);--acc:light-dark(#9a4d0b,#f0a65a);--bu:light-dark(#14713f,#3fbf7a);--be:light-dark(#b3261e,#f06a5f);
--st:light-dark(#8a6100,#e0b44a);--r:10px}
:root:not([data-theme=light]){}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark}}
*{box-sizing:border-box;min-width:0}
html{scroll-padding-top:120px;-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;overflow-x:clip}
a{color:inherit;text-decoration-color:var(--rule);text-underline-offset:3px}a:hover{text-decoration-color:var(--acc)}
h2{font-size:22px;line-height:1.2;margin:0 0 12px;letter-spacing:-.01em}h3{font-size:16px;margin:26px 0 10px}h4{font-size:15px;margin:0 0 6px}
p{max-width:76ch;margin:0 0 10px}ul{padding-left:20px;margin:0 0 10px}li{margin-bottom:4px}
small{display:block;font-size:12px;color:var(--mut);font-weight:400;margin-top:2px}
.mut{color:var(--mut)}.small{font-size:13px}
.wrap{max-width:1280px;margin:0 auto;padding:0 max(16px,3vw)}
header.top{position:sticky;top:0;z-index:10;background:var(--bg);border-bottom:1px solid var(--rule)}
.brand{display:flex;align-items:baseline;gap:6px 12px;flex-wrap:wrap;padding:12px 0 6px}
.brand b{font-size:22px;letter-spacing:-.02em}.brand b span{color:var(--acc)}.brand .mut{font-size:12.5px}
nav.tabs{display:flex;gap:4px;overflow-x:auto;scrollbar-width:none;padding-bottom:8px}nav.tabs::-webkit-scrollbar{display:none}
nav.tabs a{flex:none;text-decoration:none;font-size:14px;padding:7px 12px;border-radius:999px;color:var(--mut);white-space:nowrap}
nav.tabs a:hover{color:var(--ink);background:var(--pan)}nav.tabs a.on{background:var(--ink);color:var(--bg)}
main{padding:22px max(16px,3vw) 60px}
.view{margin-bottom:44px}.js .view{display:none;margin:0}.js .view.on{display:block;animation:fade .16s ease}
@keyframes fade{from{opacity:.5}to{opacity:1}}
@media (prefers-reduced-motion:reduce){.js .view.on{animation:none}}
.note{background:var(--pan);border:1px solid var(--rule);border-left:3px solid var(--acc);border-radius:var(--r);padding:10px 14px;max-width:none;font-size:13.5px}
.warn{border-left-color:var(--be);font-size:15px}
.lead{font-size:18px;line-height:1.45;max-width:70ch;margin:18px 0 6px}
.figs{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:16px 0}
.figs>div{background:var(--pan);border:1px solid var(--rule);border-radius:var(--r);padding:12px 14px}
.figs b{display:block;font-size:21px;line-height:1.25;font-variant-numeric:tabular-nums}.figs span{font-size:12.5px;color:var(--mut)}
.figs b .chip{font-size:13px}
.card{background:var(--pan);border:1px solid var(--rule);border-radius:var(--r);padding:14px 16px;margin:12px 0}
.card h3{margin-top:0}.card>.tw{border:0;border-top:1px solid var(--rule);border-radius:0 0 var(--r) var(--r);margin:0 -16px -14px}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:0 28px}
.tw{overflow-x:auto;background:var(--pan);border:1px solid var(--rule);border-radius:var(--r)}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th,td{padding:8px 12px;text-align:left;vertical-align:top;border-bottom:1px solid var(--rule)}
tbody tr:last-child>*{border-bottom:0}
thead th{font-size:12.5px;font-weight:600;color:var(--mut);background:var(--pan2)}
.sbc label{display:inline-flex;gap:6px;align-items:center;font-size:13px;margin:0 12px 8px 0}
.sbc select,.sbc input{font:inherit;font-size:13px;padding:4px 6px;border:1px solid var(--rule);border-radius:6px;background:var(--pan);color:inherit}
.sbt td.up{color:var(--bu)} .sbt td.dn{color:var(--be)} .sbt th[data-sort]{cursor:pointer;white-space:nowrap} td span.up{color:var(--bu)} td span.dn{color:var(--be)}
.sbt th[data-dir=a]::after{content:" ▲"} .sbt th[data-dir=d]::after{content:" ▼"}
.sbt tbody th small{display:block;font-weight:400}
.sc{margin:8px 0} a.dl{font-size:11px;color:var(--mut);margin-left:4px} small.fx{display:block;color:var(--mut);font-weight:400}
.btn{display:inline-block;padding:6px 12px;border-radius:var(--r);background:var(--acc);color:#fff;font-weight:600;text-decoration:none;margin-right:8px}
h4{margin:12px 0 4px;font-size:14px}
.chip{display:inline-block;min-width:74px;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:600;text-align:center;border:1px solid transparent;white-space:nowrap;line-height:1.5}
.chip.bu{background:color-mix(in srgb,var(--bu) 16%,transparent);color:var(--bu);border-color:color-mix(in srgb,var(--bu) 40%,transparent)}
.chip.be{background:color-mix(in srgb,var(--be) 14%,transparent);color:var(--be);border-color:color-mix(in srgb,var(--be) 40%,transparent)}
.chip.ne{color:var(--mut);border-color:var(--rule)}
.chip.st{color:var(--st);border:1px dashed color-mix(in srgb,var(--st) 70%,transparent);background:repeating-linear-gradient(135deg,transparent 0 4px,color-mix(in srgb,var(--st) 12%,transparent) 4px 7px)}
.chip.np{color:var(--mut);border:1px dotted var(--rule)}
.lean{display:block;font-size:11.5px;font-weight:500;color:var(--mut);margin-top:3px}.lean.up{color:var(--bu)}.lean.dn{color:var(--be)}
.ctl{display:flex;flex-direction:column;gap:8px;margin:4px 0 12px}
.seg{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.seg span{font-size:12px;color:var(--mut);width:66px;flex:none}
.seg button{font:inherit;font-size:13px;padding:6px 12px;border-radius:999px;border:1px solid var(--rule);background:var(--pan);color:var(--ink);cursor:pointer;min-height:34px}
.seg button:hover{border-color:var(--mut)}.seg button.on{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.seg button:focus-visible,nav.tabs a:focus-visible,summary:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.count{margin:0}
.grid th.h{text-align:center;white-space:nowrap;border-left:1px solid var(--rule)}
.grid td.c{text-align:center;white-space:nowrap;border-left:1px solid var(--rule)}
.grid td.c>span{display:flex;align-items:center;justify-content:center;gap:5px;margin:3px 0;flex-wrap:wrap}
.grid td.c i{font-style:normal;font-size:10px;color:var(--mut);width:9px}
.grid td.c small{flex-basis:100%;margin:0}
.grid th[scope=row]{white-space:nowrap;font-weight:600;font-size:14px;color:var(--ink);background:var(--pan);position:sticky;left:0;z-index:1;border-right:1px solid var(--rule)}
.mx[data-view=a] .grid .b,.mx[data-view=b] .grid .a{display:none}
.mx[data-view=a] .grid i,.mx[data-view=b] .grid i{display:none}
.grid td.c.dim>span{opacity:.15}.grid [data-hide]{display:none}
.idx+.idx{border-top:1px solid var(--rule);padding-top:26px;margin-top:30px}
.explain ul{font-size:14px}
ul.drv{list-style:none;padding:0;margin:0;font-size:13px}ul.drv li{margin:0 0 3px}
.lvg{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:12px}
.lv{margin:0}.lv table{margin:6px 0 10px;border:1px solid var(--rule)}
.lvt td,.lvt th{padding:4px 10px;font-size:13px}.lvt tr.pp td{font-weight:700;background:var(--pan2)}
.rng{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 10px;background:var(--pan2);border-radius:8px;padding:8px 10px;margin:6px 0}
.rng span{font-size:12px;color:var(--mut)}.rng b{font-size:16px}.rng small{margin:0}
ul.tight{margin:0 0 8px}ul.tight li{margin:0 0 2px}
details{background:var(--pan);border:1px solid var(--rule);border-radius:var(--r);margin:8px 0}
summary{padding:11px 14px;cursor:pointer;list-style:none}summary::-webkit-details-marker{display:none}
summary::before{content:"\\25B8";display:inline-block;width:16px;color:var(--mut);transition:transform .15s}details[open]>summary::before{transform:rotate(90deg)}
details>.tw{border:0;border-top:1px solid var(--rule);border-radius:0 0 var(--r) var(--r)}
.dbody{padding:0 14px 14px}.dbody .tw{margin-top:6px}
.det td{font-size:13.5px}.det td.w{width:44%}
ul.cav{margin:6px 0 0;padding-left:16px;font-size:12.5px;color:var(--mut)}
.legend{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:center;font-size:13px;margin:6px 0 12px}
@media(max-width:700px){
 body{font-size:14.5px}h2{font-size:20px}.seg span{width:100%}
 .stack thead{display:none}.stack tr{display:grid;gap:2px;padding:10px 12px;border-bottom:1px solid var(--rule)}.stack tbody tr:last-child{border:0}
 .stack td{border:0;padding:2px 0}.det td.w{width:auto}
}
"""
JS = r"""
(function(){
document.documentElement.classList.add('js');
var tabs=[].slice.call(document.querySelectorAll('nav.tabs a')),views=[].slice.call(document.querySelectorAll('.view'));
function show(id,keep){
  var v=document.getElementById(id); if(!v||!v.classList.contains('view')) v=views[0];
  views.forEach(function(x){x.classList.toggle('on',x===v)});
  tabs.forEach(function(a){var on=a.dataset.tab===v.id;a.classList.toggle('on',on);
    if(on){var n=a.parentNode;n.scrollLeft=a.offsetLeft-(n.clientWidth-a.offsetWidth)/2}});
  if(!keep) window.scrollTo(0,0);
}
function route(h,push){
  h=(h||'').replace('#','');
  if(h.indexOf('stocks/')===0){var sb=document.querySelector('.sb');show('stocks');
    if(sb){var sel=sb.querySelector('select[data-k=sec]');sel.value=h.slice(7);if(sel.value!==h.slice(7))sel.value='all';sb.dataset.sec=sel.value;sbApply(sb)}
    if(push){try{history.replaceState(null,'','#'+h)}catch(e){}} return}
  var t=h?document.getElementById(h):null;
  if(t&&!t.classList.contains('view')){
    var v=t.closest('.view'); show(v?v.id:'overview',true);
    if(t.tagName==='DETAILS') t.open=true;
    requestAnimationFrame(function(){t.scrollIntoView({block:'start'})});
  } else show(h||'overview');
  if(push){try{history.replaceState(null,'','#'+(h||'overview'))}catch(e){}}
}
document.addEventListener('click',function(e){
  var a=e.target.closest('a[href^="#"]');
  if(a){e.preventDefault();route(a.getAttribute('href'),true);return}
  var b=e.target.closest('.mx .seg button');
  if(b){var m=b.closest('.mx');m.dataset[b.dataset.k]=b.dataset.v;
    [].forEach.call(b.parentNode.querySelectorAll('button'),function(x){x.classList.toggle('on',x===b)});apply(m)}
});
function apply(m){
  var view=m.dataset.view,h=m.dataset.h,f=m.dataset.f,shown=0,rows=m.querySelectorAll('tbody tr');
  [].forEach.call(m.querySelectorAll('th[data-h],td[data-h]'),function(c){
    if(h!=='all'&&c.dataset.h!==h)c.setAttribute('data-hide','');else c.removeAttribute('data-hide')});
  [].forEach.call(rows,function(r){
    var any=false;
    [].forEach.call(r.querySelectorAll('td.c'),function(c){
      var ok=f==='all'||(view==='a'?c.dataset.a===f:view==='b'?c.dataset.b===f:(c.dataset.a===f||c.dataset.b===f));
      c.classList.toggle('dim',!ok);
      if(ok&&(h==='all'||c.dataset.h===h))any=true});
    r.hidden=!any; if(any)shown++});
  var e=m.querySelector('.empty');
  m.querySelector('.count').textContent=shown+' of '+rows.length+' shown';
  if(!shown){e.hidden=false;e.textContent=(view==='b'&&['year2','year3','years4_5'].indexOf(h)>=0)?
    'Year 2 onward has no price view, so the Astro + price column is empty there. Switch Columns to Astro only or Side by side.':'No index has that call in this view.'}
  else e.hidden=true;
}
[].forEach.call(document.querySelectorAll('.mx'),apply);
function sbApply(sb){
  var sec=sb.dataset.sec,ind=sb.dataset.ind,t=sb.dataset.t,q=(sb.dataset.q||'').toLowerCase(),n=0,rows=sb.querySelectorAll('tbody tr'),card=null;
  [].forEach.call(sb.querySelectorAll('.sc'),function(c){var on=c.dataset.for===sec;c.hidden=!on;if(on)card=c});
  var cc=card?card.querySelector('.cc').innerHTML:null,call=card?card.dataset.call:null;
  [].forEach.call(rows,function(r){
    var ok=(sec==='all'||(' '+r.dataset.idx+' ').indexOf(' '+sec+' ')>=0)&&(ind==='all'||r.dataset.ind===ind)&&(t==='all'||r.dataset.t===t)&&(!q||r.dataset.q.indexOf(q)>=0);
    r.hidden=!ok;if(!ok)return;n++;
    var c=r.querySelector('td.call'),a=r.querySelector('td.ag'),cl=call||c.dataset.def,w=r.dataset.w;
    if(!c.dataset.html)c.dataset.html=c.innerHTML;
    c.innerHTML=cc||c.dataset.html;
    a.textContent=(cl==='Bullish'||cl==='Bearish')&&(w==='up'||w==='down')?(((cl==='Bullish')===(w==='up'))?'Agrees':'Against'):(cl?'No signal':'')});
  sb.querySelector('.count').textContent=n+' of '+rows.length+' stocks shown';
}
[].forEach.call(document.querySelectorAll('.sb'),function(sb){
  sb.addEventListener('change',function(e){var k=e.target.dataset.k;if(!k)return;sb.dataset[k]=e.target.value;sbApply(sb);
    if(k==='sec'){try{history.replaceState(null,'','#'+(e.target.value==='all'?'stocks':'stocks/'+e.target.value))}catch(x){}}});
  sb.addEventListener('input',function(e){if(e.target.dataset.k==='q'){sb.dataset.q=e.target.value;sbApply(sb)}});
  sb.querySelector('thead').addEventListener('click',function(e){var th=e.target.closest('th[data-sort]');if(!th)return;
    var i=+th.dataset.sort,dir=th.dataset.dir==='d'?'a':'d',tb=sb.querySelector('tbody'),rs=[].slice.call(tb.rows);
    [].forEach.call(th.parentNode.children,function(x){delete x.dataset.dir});th.dataset.dir=dir;
    rs.sort(function(a,b){var x=a.cells[i],y=b.cells[i];var u=x.dataset.v,v=y.dataset.v;
      if(i===0){u=x.textContent;v=y.textContent;return dir==='a'?u.localeCompare(v):v.localeCompare(u)}
      u=u===''||u===undefined?-1e18:+u;v=v===''||v===undefined?-1e18:+v;return dir==='a'?u-v:v-u});
    rs.forEach(function(r){tb.appendChild(r)})});
  sbApply(sb)});
window.addEventListener('hashchange',function(){route(location.hash)});
route(location.hash);
})();
"""

# ---- v0.8: "What to watch" summary (display only; built from the calls and the event list already computed, no new scoring)
REPO_URL = "https://github.com/pattammadhukiran/fa-desk"
RUN_URL = REPO_URL + "/actions/workflows/daily.yml"
IMP = X.get("impacts", [])
def _top_reason(c):
    t = c.get("top") or []
    return t[0][0] if t else ""
def _wl(h, sign):
    out = []
    for n in R:
        c = R[n]["horizons"].get(h)
        if not c or c.get("astro") is None: continue
        lab = c.get("conf") or c["astro"]
        if lab == "Stay away": continue
        if sign > 0 and (c["astro"] == "Bullish" or lab == "Bullish"): out.append((n, c, lab))
        if sign < 0 and (c["astro"] == "Bearish" or lab == "Bearish"): out.append((n, c, lab))
    want = "Bullish" if sign > 0 else "Bearish"
    def bucket(x):  # 0 astro and price agree, 1 astro only, 2 price only
        c, lab = x[1], x[2]
        return 0 if (c["astro"] == want and lab == want) else 1 if c["astro"] == want else 2
    out.sort(key=lambda x: (bucket(x), -sign * x[1]["score"]))
    return out
def _li(n, c, lab):
    tag = ' <span class="mut">(theme)</span>' if R[n].get("kind") == "theme" else ""
    agree = "astro and price agree" if c.get("conf") == c["astro"] else (f'astro {c["astro"]}, after price {lab}')
    r = _top_reason(c)
    return (f'<li><a href="#stocks/{ss(n)}"><b>{E(short(n))}</b></a>{tag} {chip(lab)} '
            f'<span class="mut">astro score {c["score"]:+.2f}, {E(agree)}{"; main factor: " + E(r) if r else ""}</span></li>')
def _events(h, cap):
    hz = HZ.get(h) or {}
    a, b = hz.get("from"), hz.get("to")
    if not a: return []
    ev = [e for e in IMP if a <= e["date"] <= b]
    if h == "12m":  # a year: the slow planets, eclipses and Mars stations set the tone; the fast ingresses are in the Calendar tab
        ev = [e for e in ev if e["planet"] in ("Jupiter", "Saturn", "Rahu", "Ketu") or e["kind"] == "eclipse" or (e["planet"] == "Mars" and e["kind"] == "station")]
    if len(ev) > cap:  # keep the ones that move a label, then eclipses and stations, then the rest by date
        rank = lambda e: (0 if e.get("flips") else 1 if e.get("kind") in ("eclipse", "station") else 2)
        ev = sorted(sorted(ev, key=rank)[:cap], key=lambda e: e["date"])
    return ev
def _ev_li(e):
    fl = ("; changes " + E(", ".join(e["flips"]))) if e.get("flips") else ""
    sol = " Backtest: watch the 5 sessions after (Nifty 50 fell after 8 of 10 solar eclipses; not a Bearish call)." if e.get("kind") == "eclipse" and e.get("type") == "solar" else ""
    return f'<li><b>{fd(e["date"])}</b> {E(e["text"])}. <span class="mut">{E(e.get("effect", ""))}{fl}{sol}</span></li>'
def _block(h, title, cap_list, cap_ev):
    hz = HZ.get(h)
    if not hz: return ""
    up, dn = _wl(h, 1)[:cap_list], _wl(h, -1)[:cap_list]
    sa = [n for n in R if R[n]["horizons"].get(h, {}).get("conf") == "Stay away"]
    ev = _events(h, cap_ev)
    # most common main factor among all calls in this window (a fact about the scores, not a forecast)
    cnt = {}
    for n in R:
        c = R[n]["horizons"].get(h)
        if c and _top_reason(c): cnt[_top_reason(c)] = cnt.get(_top_reason(c), 0) + 1
    common = sorted(cnt.items(), key=lambda x: -x[1])[:2]
    cm = "; ".join(f"{E(k)} ({v} of {len(R)})" for k, v in common)
    fx = f' fixed {fd(hz["fixed_on"])}' if hz.get("fixed_on") else ""
    return (f'<div class="card"><h3>{E(title)} <span class="mut">{fd(hz["from"])} to {fd(hz["to"])},{fx}</span></h3>'
            + (f'<p class="small"><b>Most common main factor:</b> {cm}.</p>' if cm else "")
            + '<div class="cols"><div><h4>Strongest up</h4>' + (f'<ul class="small">{"".join(_li(*x) for x in up)}</ul>' if up else '<p class="mut small">No sector or theme leans up.</p>')
            + '<h4>Weakest</h4>' + (f'<ul class="small">{"".join(_li(*x) for x in dn)}</ul>' if dn else '<p class="mut small">No sector or theme leans down.</p>')
            + (f'<p class="small"><b>Stay away:</b> {E(sh(sa))}</p>' if sa else "")
            + '</div><div><h4>Planet events in this window</h4>' + ('<p class="mut small">For a year: Jupiter, Saturn, Rahu and Ketu, eclipses and Mars stations. Every event is in the Calendar tab.</p>' if h == "12m" else "")
            + (f'<ul class="small">{"".join(_ev_li(e) for e in ev)}</ul>' if ev else '<p class="mut small">No sign change, station or eclipse in this window.</p>')
            + '</div></div></div>')
watch = ('<h2 style="margin-top:28px">What to watch</h2>'
         '<p class="mut small">Built only from the calls and the planet events on this page: sectors and themes where astro and price agree come first, then astro-only, then price-only calls. '
         'Untested research signals, not trade recommendations.</p>'
         + _block("thisweek", "This week", 5, 6) + _block("week", "Next week", 5, 6) + _block("thismonth", "This month", 5, 8)
         + _block("month", "Next month", 5, 8) + _block("12m", "Next year", 6, 10))
refresh = (f'<p class="small"><a class="btn" href="{RUN_URL}" target="_blank" rel="noopener">Refresh now on GitHub</a> '
           '<span class="mut">Opens the refresh job on GitHub. Sign in as the repo owner, press Run workflow, leave the date blank for today. '
           'The GitHub page updates about 10 minutes later. Full guide: DEBUG.md in the repo, and the Method tab.</span></p>')

page = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Dalal Panchang</title>
<meta name="claude:search" content="{E(desc)}">
<style>{CSS}{MK_CSS}{NW_CSS}</style></head><body>
<header class="top"><div class="wrap">
<div class="brand"><b>Dalal <span>Panchang</span></b><span class="mut">NSE sector and index bias: astro, price, market and news · data to {fd(M["data_date"])} · calls from {fd(M["first_trading_day"])}</span></div>
<nav class="tabs" aria-label="Sections">{nav}</nav></div></header>
<main>
<div class="wrap" style="padding:0">

<section class="view" id="overview">
<p class="note">Research signals for study and paper trading only. This is not investment advice and nothing here is a trade recommendation: the desk stays in paper mode until the forecast journal shows a factor beating its baseline. Astro calls are untested.</p>
{stale}{refresh if M["stale"] else ""}
<p class="lead">{lead}</p>
<p class="mut small">Built {fd(M["run_date"])}. Engine v{E(M["version"])}, sidereal Lahiri, {E(M["node"])} node. Beyond a year there is no price view, so Year 2 to Years 4-5 are astro only and untested.</p>
<div class="figs">{figs}</div>
{sched}
{refresh}
{watch}
<h2 style="margin-top:28px">Sectors to watch next week</h2><p class="mut small">{fd(HZ["week"]["from"])} to {fd(HZ["week"]["to"])}, fixed on {fd(HZ["week"].get("fixed_on") or M["run_date"])}. Groups come from the next-week column only.</p>
{nextweek}
<h2 style="margin-top:28px">What changed since yesterday</h2>{changes}
</section>

<section class="view" id="indices">
{idx_html}
</section>

<section class="view" id="sectors">
<h2>All horizons: sectors</h2>
<p class="mut small">A is the astro-only call, P the call after NSE price and volume confirmation. Pick a horizon to see one column, or a call to keep only matching sectors. Tap a sector for its evidence.</p>
<div class="legend">{chip("Bullish")}{chip("Bearish")}{chip("Neutral")}{chip("Stay away")}{chip("No price view")}<span class="mut">price-led: astro Neutral, price strong enough to set the call</span></div>
{matrix(sectors, "Sector")}
</section>

<section class="view" id="themes">
<h2>All horizons: themes</h2>
<p class="mut small">Theme rulers are provisional: they blend the sector maps of the stocks each theme holds. Treat them as untested even against the sector calls.</p>
{matrix(themes, "Theme")}
</section>

<section class="view" id="board">
<h2>Trade board, paper mode</h2>
<p class="mut small">Calls of a year or less where both columns agree. A watchlist for paper trading and study, not recommendations.</p>
{table(["Horizon", "Index", "Call", "Window", "Next trigger", "Turnover", "Caveats"], board_rows, "stack")}
</section>

<section class="view" id="stocks"><h2>Stocks by sector</h2>{board}<h3 style="margin-top:28px">Shortlist (from the original plan)</h3>{stocks}</section>

{MK_HTML}
{NW_HTML}

<section class="view" id="detail">
<h2>Sector and theme detail</h2>
<p class="mut small">Every call with its window, next trigger, price evidence, volume evidence and caveats.</p>
{"".join(detail(n) for n in sectors + themes)}
</section>

<section class="view" id="calendar">
<h2>Next 3 months, with exact times</h2>
{cal3}
<h3>Historical events</h3>
{hist3}
<h2>Calendar to December 2030</h2>
<p class="mut small">Every sign change, station, combustion change and eclipse to 31 Dec 2030, with what it does under the desk's rules. The effect compares the day before with the same sky where only that planet has moved. Label changes assume nothing else changes. All effects are untested until the journal supports them.</p>
{cal}
<h3>Gann dates, next 200 days</h3>
<p class="mut small">45, 90, 120 and 180 calendar days from the 12-month closing high and low: every count for Nifty 50 and Bank Nifty, 120 and 180 days for other indices. Status is from the Gann time-rule test on Nifty 50 (2021 to 2026), where a hit was a turn within 2 trading days; about 10% of days are that close to a turn by chance. The test anchored on swing turns, these dates anchor on the 12-month high and low. Display only, never part of a score.</p>
{table(["Date", "Type", "Event", "Status"], gann_rows, "stack")}
<h3>Planets at 09:15 IST on {fd(M["first_trading_day"])}</h3>
{table(["Planet", "Position", "State", "Score"], snap, "stack")}
</section>

<section class="view" id="journal">
<h2>Forecast journal</h2>
<p class="mut small">Updated by every daily run. Each run stores every call; when a window closes, the outcome is the index return over the window minus the Nifty 50 return (Nifty 50 itself is scored on its own direction). Logging started {fd(J["first_day"])}; {J["days_logged"]} day(s) logged, {A["resolved"]} outcome(s) resolved.</p>
<div class="cols"><div><h3>Hit rate and Brier score by horizon</h3>{table(["Horizon", "Resolved", "Astro hits", "Confirmed hits", "Brier (baseline 0.25)"], byh, "stack")}</div>
<div><h3>Hit rate per factor</h3>{table(["Factor", "Calls", "Hit rate", "Baseline", "Status"], fac, "stack")}</div></div>
<h3>Nifty 50 and Bank Nifty calls</h3>{table(["Index", "Horizon", "Resolved", "Astro hits", "Confirmed hits"], jidx, "stack")}
<h3>Key levels journal</h3>
<p class="mut small">Each run saves the Nifty 50 and Bank Nifty levels for the next day, week and month. When the window closes, the journal records its high, low and close, which levels price touched, and whether it stayed inside S1 to R1, S2 to R2 and the typical range.</p>
{lvjournal}
<p class="mut small">A factor hits when the direction it pushed the score matches the sign of the excess return. Brier uses p = 0.5 + 0.5·tanh(score/2); always guessing 50% scores 0.25, lower is better.</p>
</section>

<section class="view" id="method">
<h2>Method and validation</h2>
<div class="cols"><div>
<h3>Astro score (unchanged from v0.1)</h3>
<ul><li>Dignity: exalted +2, own sign +1.5, friend's sign +0.75, enemy's sign −0.75, debilitated −2.</li>
<li>Combust −1.5. Retrograde −0.5 for Mars, Jupiter, Venus and Saturn.</li>
<li>Within 10° of a malefic −0.75. Sign aspects: Jupiter +0.5, Saturn −0.5, Mars −0.25.</li>
<li>Index score is the ruler-weighted sum, averaged over the window. Bullish from +0.6, Bearish from −0.6.</li>
<li>Stay away when both weighted sides reach 0.8, or an eclipse in a short window falls within 8° of a ruler weighted 0.4 or more.</li></ul>
<h3>Confirmation rule (unchanged from v0.1)</h3>
<ul><li>Price score P per horizon from 20/50/200-day averages, the TRL line, up/down volume and strength against Nifty 50. P ≥ 1 is up, P ≤ −1 is down.</li>
<li>Astro and price agree: keep the call. Astro against the trend: Stay away. Price mixed: Neutral. Astro Neutral and |P| ≥ 2: price-led call.</li>
<li>Next year uses the year price state. Year 2 onward has no price view.</li></ul>
<h3>When calls are refreshed (v0.7)</h3>
<ul><li>Tomorrow: after every trading day's close.</li>
<li>Next week (Monday to Friday): fixed after the close of the week's last trading day, usually Friday, and kept all week.</li>
<li>Next month (calendar month): fixed after the close of the month's last trading day.</li>
<li>Next year, Year 2, Year 3 and Years 4-5 (calendar years): fixed after the close of December's last trading day.</li>
<li>The price part uses data up to the fixing day. The journal logs each fixed call once and scores it when its window ends; week, month and year records from before 17 Dec 2026 were overlapping rolling windows and are left out of the hit rates.</li>
<li>This week, This month and This year (v0.8) cover the period that holds the next trading day, from that day to the period's end. Each is fixed when the period before it closes and kept until it closes itself, so on Monday 21 Dec This week is still 21 to 24 Dec.</li><li>Next week, Next month and Next year are the whole period after that. On Wednesday 16 Dec: This week 17 to 18 Dec, Next week 21 to 24 Dec, This month the rest of December, Next month January 2027, Next year 2027, Year 2 2028, Year 3 2029, Years 4-5 2030 to 2031. After Friday 18 Dec's close: This week 21 to 24 Dec, Next week 28 Dec to 1 Jan.</li>
<li>Turnover against its 20-day average is evidence and a caveat only, with no weight.</li></ul>
<h3>If a refresh didn't run (v0.8)</h3>
<ul><li>The refresh runs on GitHub at 8:20 PM IST on weekdays and tries again at 10:00 PM IST. The header shows the newest NSE close on the page.</li>
<li>To run it by hand, use Refresh now on the Overview tab, or open Actions, then Dalal Panchang daily refresh, then Run workflow. For a missed day, type its date as YYYY-MM-DD.</li>
<li>To see why a run failed, open Actions, click the red run, open the refresh job and the step with the red mark. The last lines say what failed.</li>
<li>NSE file not published yet: a yellow warning, not a failure. NSE posts late on some days; the 10:00 PM try picks it up.</li>
<li>Every run writes a DAILY line to changelog.txt: a holiday, a missing NSE file, or FAILED with the step that stopped. A failed run never overwrites the last good page.</li>
<li>Check NSE download runs the download alone, without saving anything, to test whether NSE can be reached.</li></ul>
<h3>Key levels (new in v0.5, display and journal only)</h3>
<ul><li>Classic pivots from the high, low and close of the last session (next day), the week just closed (next week) and the month just closed (next month). Week and month levels are fixed on the same dates as the calls.</li>
<li>Gann Square of Nine: (√close ± k)², k = 0.25, 0.5, 1 and 2 for 45°, 90°, 180° and 360°.</li>
<li>Typical range: close ± ATR(14) × √(trading days in the window). Recent volatility, not a forecast.</li>
<li>Levels never change a call.</li></ul>
</div><div>
<h3>What the evidence supports</h3>
{table(["Factor", "Status"], ev, "stack")}
<h3>Planetary event backtest</h3>
{bt_html}
<h3>Event study</h3>{es_html}
<h3>Known limits</h3>
<ul><li>Rahu and Ketu use the mean node, as the spec says (switched from the true node on 17 Dec 2026). The two differ by up to about 1.5°.</li>
<li>2-year returns are blank: stored NSE history starts 16 Dec 2024. Chemicals and Railways PSU have about one year of history.</li>
<li>NSE holidays come from official NSE circulars. The 2027 list isn't published yet.</li>
<li>The page is rebuilt with its data embedded each run; it does not fetch live prices.</li></ul>
</div></div>
<p class="mut small">Data: official NSE Bhavcopy files, fetched on GitHub each evening. Ephemeris: Swiss Ephemeris (Moshier), positions at 09:15 IST. Changelog: changelog.txt in the desk folder.</p>
</section>
</div>
</main>
<script>{JS}</script>
<script>{MK_JS}</script><script>{NW_JS}</script>
</body></html>'''
open(os.path.join(ROOT, "site", "index.html"), "w").write(page)
print("wrote site/index.html", len(page))
