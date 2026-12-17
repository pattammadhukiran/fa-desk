"""
Financial Astrology Desk - build v0.2 (2026-12-16)
Merges data/astro.json (engine.py) with NSE price history (data/*.csv via price.py) into site/site.json,
updates the forecast journal, scores matured calls, and writes the daily brief.
Usage: python3 scripts/build.py <run_date YYYY-MM-DD> [--expected YYYY-MM-DD]
Combination rule copied unchanged from combine.py v0.1.
"""
import json, os, sys, glob, math, re, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
import price
import fixed as FX
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
def slug(n): return re.sub(r"[^a-z0-9]+", "_", n.lower()).strip("_")
PRICE_H = {"tomorrow":"day","thisweek":"week","week":"week","thismonth":"month","month":"month","thisyear":"year","12m":"year"}   # year2+ -> no price view
SCORED_H = ["tomorrow","week","month","12m","thisweek","thismonth","thisyear"]   # v0.8: keep the first three in this order (index journal)

def combine(astro, pstate, P_):
    if astro == "Stay away": return "Stay away", "astro Stay away"
    if pstate is None: return "No price view", "beyond a year"
    d = {"up":"Bullish","down":"Bearish"}.get(pstate)
    if astro in ("Bullish","Bearish"):
        if d == astro: return astro, "astro and price agree"
        if d: return "Stay away", "astro against the price trend"
        return "Neutral", "price mixed"
    if abs(P_) >= 2 and d: return d, "price-led"
    return "Neutral", "neither side strong"

def vol_label(r):
    if r is None: return "n/a"
    return "strong" if r >= 1.2 else ("thin" if r <= 0.8 else "normal")

def prev_weekday(d):
    d -= dt.timedelta(days=1)
    while d.weekday() > 4: d -= dt.timedelta(days=1)
    return d

def main():
    run = dt.date.fromisoformat(sys.argv[1])
    expected = None
    if "--expected" in sys.argv: expected = dt.date.fromisoformat(sys.argv[sys.argv.index("--expected")+1])
    if expected is None:
        now = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30)))
        expected = run if (run.weekday() < 5 and now.date() == run and now.hour*60+now.minute >= 18*60+30) else prev_weekday(run)
    astro = json.load(open(P("data","astro.json")))
    bench_rows = price.load(P("data","nifty_50.csv")); bench = [(r["date"], r["close"]) for r in bench_rows]
    names = list(astro["horizons"]["tomorrow"]["calls"].keys())
    import importlib.util
    spec = importlib.util.spec_from_file_location("engine", P("scripts","engine.py"))
    sectors = set(); themes = set()
    src = open(P("scripts","engine.py")).read()
    th_block = src[src.index("THEMES = {"):src.index("ALL = ")]
    for n in names: (themes if f'"{n}"' in th_block else sectors).add(n)

    missing, prices = [], {}
    for n in names + ["Nifty 50"]:
        f = P("data", slug(n)+".csv")
        if not os.path.exists(f): missing.append(n); continue
        rows = price.load(f)
        prices[n] = {"a": price.analyse(rows, bench), "swings": price.swings(rows)}
        if len(rows) < 400: prices[n]["a"]["short_history"] = True
    data_date = max(p["a"]["asof"] for p in prices.values())
    stale_names = [n for n,p in prices.items() if p["a"]["asof"] < data_date]
    stale = dt.date.fromisoformat(data_date) < expected

    daily = sorted(glob.glob(P("raw","daily","*.json")))
    mkt = json.load(open(daily[-1])) if daily else {}

    # ---- rows
    rows = {}
    for n in names:
        pa = prices.get(n, {}).get("a")
        r = {"name": n, "kind": "theme" if n in themes else "sector", "horizons": {}}
        if pa:
            r["price"] = {k: pa[k] for k in ("asof","close","pe","turnover_cr","turnover_20d_avg","turnover_ratio","ma20","ma50","ma200","trl","perf","bars")}
            r["price"]["short_history"] = pa.get("short_history", False)
        for h, H in astro["horizons"].items():
            c = H["calls"][n]
            ph = PRICE_H.get(h); ps = pa["horizons"][ph] if (pa and ph) else None
            conf, why = combine(c["bias"], ps["state"] if ps else None, ps["P"] if ps else 0)
            cav = list(c["caveats"])
            vr = pa["turnover_ratio"] if pa else None; vl = vol_label(vr)
            if ps and conf in ("Bullish","Bearish") and vl == "thin": cav.append("Turnover thin (below 0.8x its 20-day average): weak confirmation")
            if ps and pa.get("short_history") and ph == "year": cav.append("Only about 1 year of NSE history: 200DMA parts count 0")
            if why == "price-led": cav.append("Price-led: astro was Neutral, the label comes from price alone")
            r["horizons"][h] = {"from": H["from"], "to": H["to"], "astro": c["bias"], "score": c["score"],
                "pos": c["positive"], "neg": c["negative"], "conf": conf, "why": why,
                "P": ps["P"] if ps else None, "pstate": ps["state"] if ps else None,
                "pcomp": ps["components"] if ps else None, "updown": ps["updown_vol"] if ps else None, "rs": ps["rs"] if ps else None,
                "vol": {"ratio": vr, "label": vl} if ps else None,
                "top": c["top_factors"], "cats": c["factor_cats"], "trigger": c["next_trigger"], "ecl": c["eclipse_hits"], "caveats": cav}
        rows[n] = r

    # ---- v0.7 fixed refresh dates (scripts/fixed.py): store the call on its fixing day, show the stored one in between
    fr = FX.load(); prevf0 = P("site","site.json")
    prev_site = json.load(open(prevf0)) if os.path.exists(prevf0) else None
    hz_meta = {h: {"label": H["label"], "from": H["from"], "to": H["to"]} for h, H in astro["horizons"].items()}
    nclose = prices["Nifty 50"]["a"]["close"]
    fixed_today = []
    for h in FX.FIXED_H:
        if FX.due(h, run) or h not in fr or fr[h].get("interim"):   # v0.8: first fix happens at once, no interim calls
            fr[h] = {"fixed_on": run.isoformat(), "data_date": data_date, "interim": False, "meta": hz_meta[h],
                     "rows": {n: r["horizons"][h] for n, r in rows.items()},
                     "close": {n: r["price"]["close"] for n, r in rows.items() if "price" in r}, "bench_close": nclose}
            fixed_today.append(h)
        F = fr.get(h)
        if not F: continue
        hz_meta[h] = {**F["meta"], "fixed_on": F["fixed_on"], "interim": F["interim"], "rule": FX.RULE[h]}
        started = data_date >= F["meta"]["from"]
        for n, r in rows.items():
            if n not in F["rows"]:   # index added after this horizon's last fixing date (v0.7 themes): no call until the next one
                e = dict(r["horizons"][h]); e.update({"astro": "Not fixed yet", "conf": "Not fixed yet", "why": "added after the last fixing date",
                    "from": F["meta"]["from"], "to": F["meta"]["to"], "caveats": ["Added on " + run.isoformat() + "; its first call is fixed on the next fixing date."]})
                e.pop("since", None); r["horizons"][h] = e; continue
            e = dict(F["rows"][n]); c0 = F["close"].get(n)
            if started and c0 and "price" in r and F.get("bench_close"):
                pct = (r["price"]["close"]/c0 - 1)*100; bp = (nclose/F["bench_close"] - 1)*100
                e["since"] = {"pct": round(pct, 2), "excess": round(pct - bp, 2), "asof": data_date}
            else: e.pop("since", None)
            r["horizons"][h] = e
    hz_meta["tomorrow"].update({"fixed_on": run.isoformat(), "interim": False, "rule": "fixed after every trading day"})

    # ---- calendar
    end = run + dt.timedelta(days=200)
    cal = [dict(e, kind=e["kind"]) for e in astro["events"] if e["date"] <= end.isoformat()]
    cal += [e for e in astro["eclipses"] if e["date"] <= (run+dt.timedelta(days=400)).isoformat()]
    # v1.0: Gann time-rule test on Nifty 50, 17 Dec 2021 to 16 Dec 2026, 24 turns (5% zigzag). Hit = a turn within 2 trading
    # days of the date; about 10% of days are that close to a turn by chance. Display only, never part of a score.
    GANN_STATUS = {45: "no clear edge (12.5% hit vs about 10% by chance)", 90: "no clear edge (13% vs about 10%); the 58.4% reversal result did not repeat",
                   120: "small edge (22%, 5 of 23, vs about 10%); small sample", 180: "small edge (23%, 5 of 22, vs about 10%); small sample"}
    gann = []
    for n, p in prices.items():
        for s in p["swings"]:
            a = dt.date.fromisoformat(s["date"])
            for k in (45, 90, 120, 180):  # v1.0: 120 added; statuses from the Gann time-rule test (17 Dec 2026)
                d = a + dt.timedelta(days=k)
                if run <= d <= end:
                    gann.append({"date": d.isoformat(), "name": n, "anchor": s["kind"], "anchor_date": s["date"], "days": k, "status": GANN_STATUS[k]})
    gann.sort(key=lambda g: (g["date"], g["name"]))

    ex = json.load(open(P("data","extras.json"))) if os.path.exists(P("data","extras.json")) else None
    # ---- journal: store today's calls
    os.makedirs(P("journal","calls"), exist_ok=True)
    jc = {"run": run.isoformat(), "data_date": data_date, "bench_close": prices["Nifty 50"]["a"]["close"], "calls": {}}
    for n, r in rows.items():
        if "price" not in r: continue
        jc["calls"][n] = {"close": r["price"]["close"], **{h: {k: r["horizons"][h][k] for k in ("from","to","astro","score","conf","cats")} for h in SCORED_H if h == "tomorrow" or h in fixed_today}}
    if ex and "Nifty 50" in prices:   # v0.4: Nifty 50 composite calls journalled too (outcome = absolute return)
        nx = ex["index"]["Nifty 50"]; H = prices["Nifty 50"]["a"]["horizons"]
        ent = {"close": prices["Nifty 50"]["a"]["close"]}
        for h, w, ph in (("tomorrow", nx["daily"][0], "day"), ("week", nx["weekly"][0], "week"), ("month", nx["monthly"][0], "month")):
            if h != "tomorrow" and h not in fixed_today: continue
            conf, _ = combine(w["bias"], H[ph]["state"], H[ph]["P"])
            ent[h] = {"from": w["from"], "to": w["to"], "astro": w["bias"], "score": w["score"], "conf": conf, "cats": {}}
        if False: ent["12m"] = {"from": nx["monthly"][0]["from"], "to": (dt.date.fromisoformat(nx["monthly"][0]["from"]) + dt.timedelta(days=364)).isoformat(),
                      "astro": "Neutral", "score": 0.0, "conf": "Neutral", "cats": {}, "skip": True}
        jc["calls"]["Nifty 50"] = ent
    json.dump(jc, open(P("journal","calls", run.isoformat()+".json"), "w"), indent=0)

    # ---- journal: score matured calls
    of = P("journal","outcomes.json"); outcomes = json.load(open(of)) if os.path.exists(of) else {}
    series = {n: {d: c for d, c in [(x["date"], x["close"]) for x in price.load(P("data", slug(n)+".csv"))]} for n in prices}
    def close_on_or_before(n, d):
        ks = [k for k in series[n] if k <= d]; return (max(ks), series[n][max(ks)]) if ks else (None, None)
    for f in sorted(glob.glob(P("journal","calls","*.json"))):
        j = json.load(open(f))
        for n, c in j["calls"].items():
            for h in SCORED_H:
                key = f'{j["run"]}|{n}|{h}'
                if h not in c: continue
                if key in outcomes or c[h].get("skip") or c[h]["to"] > data_date or n not in series: continue
                ed, ec = close_on_or_before(n, c[h]["to"]); _, bc = close_on_or_before("Nifty 50", c[h]["to"])
                if ed is None or ed <= j["data_date"]: continue
                exr = (ec/c["close"]-1) - (0 if n == "Nifty 50" else (bc/j["bench_close"]-1))
                outcomes[key] = {"run": j["run"], "name": n, "h": h, "end": ed, "excess_pct": round(exr*100, 3), "index_pct": round((ec/c["close"]-1)*100, 3),
                                 "astro": c[h]["astro"], "score": c[h]["score"], "conf": c[h]["conf"], "cats": c[h]["cats"]}
    json.dump(outcomes, open(of, "w"), indent=0)

    def stats(sel):
        # v0.7: week, month and year records before START were overlapping rolling windows; kept on file, left out of the stats
        o = [x for x in outcomes.values() if sel(x) and (x["h"] == "tomorrow" or x["run"] >= FX.START)]
        def hit(lbl, ex): return (lbl == "Bullish" and ex > 0) or (lbl == "Bearish" and ex < 0)
        da = [x for x in o if x["astro"] in ("Bullish","Bearish")]; dc = [x for x in o if x["conf"] in ("Bullish","Bearish")]
        cat = {}
        for x in o:
            if x["excess_pct"] == 0: continue
            for k, v in x["cats"].items():
                if v == 0: continue
                s = cat.setdefault(k, [0, 0]); s[1] += 1; s[0] += 1 if (v > 0) == (x["excess_pct"] > 0) else 0
        br = [((0.5+0.5*math.tanh(x["score"]/2)) - (1 if x["excess_pct"] > 0 else 0))**2 for x in o]
        return {"resolved": len(o), "astro_dir": len(da), "astro_hits": sum(hit(x["astro"], x["excess_pct"]) for x in da),
                "conf_dir": len(dc), "conf_hits": sum(hit(x["conf"], x["excess_pct"]) for x in dc),
                "factors": {k: {"n": v[1], "hits": v[0]} for k, v in sorted(cat.items())},
                "brier": round(sum(br)/len(br), 4) if br else None}
    journal_idx = {n: {h: stats(lambda x, h=h, n=n: x["h"] == h and x["name"] == n) for h in SCORED_H[:3]} for n in ("Nifty 50", "Nifty Bank")}
    journal = {"idx": journal_idx, "days_logged": len(glob.glob(P("journal","calls","*.json"))), "first_day": min(os.path.basename(f)[:10] for f in glob.glob(P("journal","calls","*.json"))),
               "all": stats(lambda x: x["name"] != "Nifty 50"), "by_h": {h: stats(lambda x, h=h: x["h"] == h and x["name"] != "Nifty 50") for h in SCORED_H},
               "recent": sorted(outcomes.values(), key=lambda x: (x["end"], x["name"]), reverse=True)[:40]}

    # ---- what changed
    prevf = P("site","site.json"); changes = None
    if os.path.exists(prevf):
        prev = json.load(open(prevf))
        if prev["meta"]["run_date"] != run.isoformat():
            changes = {"vs": prev["meta"]["run_date"], "items": []}
            for n, r in rows.items():
                pr = prev["rows"].get(n)
                if not pr: continue
                for h in r["horizons"]:
                    a, b = pr["horizons"].get(h), r["horizons"][h]
                    if not a: continue
                    for col in ("astro", "conf"):
                        if a[col] != b[col]: changes["items"].append({"name": n, "h": h, "col": col, "old": a[col], "new": b[col]})
        else:
            changes = prev.get("changes")

    # ---- Nifty 50 and Nifty Bank detail (extras.json from extras.py)
    idx = {}
    if ex:
        for n, d in ex["index"].items():
            pa = prices[n]["a"]; H = pa["horizons"]
            def st(h): return H[h] if h else None
            maps = {"daily": lambda i: "day", "weekly": lambda i: "week" if i < 4 else "month",
                    "monthly": lambda i: "month" if i == 0 else ("year" if i < 12 else None)}
            out = {"price": pa, "rulers": d["rulers"]}
            for g in ("daily", "weekly", "monthly"):
                rows_ = []
                for i, w in enumerate(d[g]):
                    ph = maps[g](i); ps = st(ph)
                    conf, why = combine(w["bias"], ps["state"] if ps else None, ps["P"] if ps else 0)
                    rows_.append({**w, "conf": conf, "why": why, "pstate": ps["state"] if ps else None, "P": ps["P"] if ps else None, "ph": ph})
                out[g] = rows_
            fi = fr.setdefault("idx", {}).setdefault(n, {})
            for g, h in (("weekly", "week"), ("monthly", "month")):
                if FX.due(h, run) or g not in fi or fi[g].get("interim") or fi[g].get("ver") != 8:   # v0.8 tables start at this week / month
                    fi[g] = {"fixed_on": run.isoformat(), "interim": False, "ver": 8, "rows": out[g]}
                else:
                    out[g] = [w for w in fi[g]["rows"] if w["to"] >= astro["first_trading_day"]] or out[g]
                out[g + "_fixed_on"] = fi[g]["fixed_on"]
            idx[n] = out
    esf = P("data","eventstudy.json")
    site_extra_es = json.load(open(esf)) if os.path.exists(esf) else None
    sf = P("data","stocks.json")
    site_extra_st = json.load(open(sf)) if os.path.exists(sf) else None
    sbf = P("data","stockboard.json")
    site_extra_sb = json.load(open(sbf)) if os.path.exists(sbf) else None
    site_extra = {"stockboard": site_extra_sb, "eventstudy": site_extra_es, "stocks": site_extra_st, "impacts": ex["impacts"] if ex else [], "idx": idx, "cal_end": ex["end"] if ex else None}

    FX.save(fr)
    site_extra["fixed"] = {"next": FX.next_dates(run), "today": fixed_today}
    site = {"extra": site_extra, "meta": {"version": "0.2", "run_date": run.isoformat(), "first_trading_day": astro["first_trading_day"],
                     "data_date": data_date, "expected_data_date": expected.isoformat(), "stale": stale, "stale_names": stale_names,
                     "missing": missing, "node": astro["node"], "ayanamsa": astro.get("ayanamsa"), "built_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"),
                     "nifty": prices["Nifty 50"]["a"], "market": mkt},
            "horizons": hz_meta,
            "rows": rows, "sectors": sorted(sectors), "themes": sorted(themes),
            "calendar": sorted(cal, key=lambda e: e["date"]), "gann": gann, "snapshot": astro["snapshot"],
            "journal": journal, "changes": changes}
    os.makedirs(P("site","archive"), exist_ok=True)
    json.dump(site, open(prevf, "w"), indent=0, default=str)
    json.dump(site, open(P("site","archive", run.isoformat()+".json"), "w"), default=str)

    # ---- brief
    def both(lbl, h):
        out = [(n, r["horizons"][h]) for n, r in rows.items() if r["horizons"][h]["astro"] == lbl and r["horizons"][h]["conf"] == lbl]
        return sorted(out, key=lambda x: -abs(x[1]["score"])*(abs(x[1]["P"] or 0)+1))[:3]
    L = [f"Financial Astrology Desk, {run.isoformat()} (NSE data to {data_date}){' - DATA IS STALE' if stale else ''}"]
    for h in fixed_today:
        L.append(f'{hz_meta[h]["label"]} calls fixed today for {hz_meta[h]["from"]} to {hz_meta[h]["to"]}; they stay as they are until the next fixing date.')
    for lbl in ("Bullish", "Bearish"):
        for h in ("week", "month"):
            b = both(lbl, h); L.append(f"Both columns {lbl}, {h}: " + (", ".join(n for n, _ in b) if b else "none"))
    if changes and changes.get("items"):
        sa = [c for c in changes["items"] if "Stay away" in (c["old"], c["new"])]
        L.append("Stay away moves: " + ("; ".join(f'{c["name"]} {c["h"]} {c["col"]}: {c["old"]} to {c["new"]}' for c in sa) if sa else "none"))
    wk = [e for e in astro["events"] if e["date"] <= (run+dt.timedelta(days=7)).isoformat()] + \
         [e for e in astro["eclipses"] if e["date"] <= (run+dt.timedelta(days=7)).isoformat()]
    L.append("Astro triggers in 7 days: " + ("; ".join(f'{e["date"]} {e["text"]}' for e in wk) if wk else "none"))
    gw = [g for g in gann if g["days"] in (120, 180) and g["name"] in ("Nifty 50", "Nifty Bank") and g["date"] <= (run+dt.timedelta(days=7)).isoformat()]
    if gw: L.append("Gann 120 and 180-day dates in 7 days: " + "; ".join(f'{g["date"]} {g["name"]} ({g["days"]}d)' for g in gw))
    if ex:
        al = [e for e in ex["impacts"] if e["date"] <= (run+dt.timedelta(days=7)).isoformat() and (e.get("flips") or e.get("eclipse_hits"))]
        for e in al:
            what = "; ".join(e["flips"][:6]) if e.get("flips") else "Stay away for " + ", ".join(e["eclipse_hits"][:6])
            L.append(f'Alert {e["date"]}: {e["text"]} flips {what} (other things equal)')
    if run.weekday() == 4:   # Friday journal report
        A = journal["all"]
        def pc(h, n): return f"{h}/{n} ({h/n*100:.0f}%)" if n else "none yet"
        L.append(f'Weekly journal: {journal["days_logged"]} days logged, {A["resolved"]} outcomes resolved. Astro hits {pc(A["astro_hits"], A["astro_dir"])}, '
                 f'confirmed hits {pc(A["conf_hits"], A["conf_dir"])} vs 50% baseline; Brier {A["brier"] if A["brier"] is not None else "n/a"} vs 0.25.')
        fac = sorted(A["factors"].items(), key=lambda kv: -kv[1]["n"])[:5]
        if fac: L.append("Factor hit rates: " + "; ".join(f'{k} {pc(v["hits"], v["n"])}' for k, v in fac))
        for n in ("Nifty 50", "Nifty Bank"):
            w = journal["idx"][n]["week"]; L.append(f'{n} weekly calls: astro {pc(w["astro_hits"], w["astro_dir"])}, confirmed {pc(w["conf_hits"], w["conf_dir"])}')
    if missing: L.append("Missing data: " + ", ".join(missing))
    open(P("site","brief.txt"), "w").write("\n".join(L) + "\n")
    print("\n".join(L)); print("stale" if stale else "fresh", data_date, "expected", expected)

if __name__ == "__main__": main()
