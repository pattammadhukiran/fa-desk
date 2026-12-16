"""
Financial Astrology Desk - extras v0.3 (2026-12-16)
1. Calendar impact: for each ingress/station/combustion/eclipse to 2030-12-31, the change it makes
   to each sector's astro score under the unchanged v0.1 rules: the day-before sky versus the same sky
   with only the event planet moved to the event day, so the Moon and other planets do not blur the effect.
2. Nifty 50 and Nifty Bank detail: daily (10 trading days), weekly (13 weeks) and monthly (to Dec 2030) astro bias.
   Nifty Bank uses its v0.1 rulers. Nifty 50 (NEW, provisional) = equal-weight average of the 20 v0.1 sector scores (Nifty Bank included; label corrected in v0.5).
Usage: /home/user/venv/bin/python scripts/extras.py <run_date> data/extras.json
"""
import sys, os, json, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
import engine as E
END = dt.date(2030, 12, 31)

def day_score(w, pos):
    net = pp = npart = 0.0; contrib = {}
    for p, wt in w.items():
        sc, facts = E.planet_score(p, pos)
        for txt, v, cat in facts:
            c = wt * v
            if c > 0: pp += c
            else: npart += -c
        net += wt * sc; contrib[p] = contrib.get(p, 0) + wt * sc
    return net, pp, npart, contrib

def nifty_day(pos):
    n = len(E.SECTORS); net = pp = npart = 0.0; contrib = {}
    for w in E.SECTORS.values():
        a, b, c, d = day_score(w, pos); net += a/n; pp += b/n; npart += c/n
        for k, v in d.items(): contrib[k] = contrib.get(k, 0) + v/n
    return net, pp, npart, contrib

def window(fn, dates, ecl, rulers=None, short=True):
    nets = pps = nps = 0.0; con = {}
    for d in dates:
        a, b, c, k = fn(E.pos_on(d)); nets += a; pps += b; nps += c
        for p, v in k.items(): con[p] = con.get(p, 0) + v
    n = len(dates); net, pp, npart = nets/n, pps/n, nps/n
    hit = []
    if short and rulers:
        for t, j, l in ecl:
            jd = E.jd_to_date(j)
            if dates[0] <= jd <= dates[-1]:
                pos = E.pos_on(jd)
                for p, wt in rulers.items():
                    if wt >= 0.4 and min(E.sep(pos[p]["lon"], l), E.sep(pos[p]["lon"], (l+180) % 360)) <= 8:
                        hit.append(f"{t} eclipse {jd} on {p}")
    drivers = sorted(((p, v/n) for p, v in con.items()), key=lambda x: -abs(x[1]))[:3]
    # v0.5: plain-words reason for each driver (planet state on the window's middle day; display only)
    mid = E.pos_on(dates[len(dates)//2]); why = []
    for p, v in drivers:
        sc, facts = E.planet_score(p, mid)
        state = "; ".join(f"{t} {x:+g}" for t, x, _ in facts) or "no dignity or aspect factor"
        if rulers: role = f"weight {rulers.get(p, 0):g} in Bank Nifty"
        else:
            rs = [k.replace("Nifty ", "").replace(" Index", "") for k, w in E.SECTORS.items() if p in w]
            role = f"rules part of {len(rs)} of {len(E.SECTORS)} sectors ({', '.join(rs)})"
        why.append({"p": p, "v": round(v, 2), "planet": round(sc, 2), "sign": E.SIGNS[mid[p]["sign"]], "state": state, "role": role})
    return {"from": dates[0].isoformat(), "to": dates[-1].isoformat(), "score": round(net, 2), "pos": round(pp, 2), "neg": round(npart, 2),
            "bias": E.classify(net, pp, npart, bool(hit)), "drivers": [[p, round(v, 2)] for p, v in drivers], "reasons": why, "eclipse": hit}

def event_impact(e):
    """Isolated effect of one event on every index (unchanged v0.1 rules)."""
    d = dt.date.fromisoformat(e["date"]); b, a0 = E.pos_on(d - dt.timedelta(days=1)), E.pos_on(d)
    p = e["planet"]
    # isolate the event: day-before sky with only this planet (and its node pair) moved to the event day
    a = {k: dict(v) for k, v in b.items()}; a[p] = dict(a0[p])
    if p in ("Rahu", "Ketu"): a["Rahu"], a["Ketu"] = dict(a0["Rahu"]), dict(a0["Ketu"])
    ps0, ps1 = E.planet_score(p, b)[0], E.planet_score(p, a)[0]
    hits = []
    for name, w in E.ALL.items():
        if p not in w: continue
        s0 = day_score(w, b); s1 = day_score(w, a)
        l0 = E.classify(s0[0], s0[1], s0[2], False); l1 = E.classify(s1[0], s1[1], s1[2], False)
        dlt = s1[0] - s0[0]
        if abs(dlt) >= 0.1 or l0 != l1:
            hits.append({"name": name, "w": w[p], "before": round(s0[0], 2), "after": round(s1[0], 2), "delta": round(dlt, 2), "l0": l0, "l1": l1})
    hits.sort(key=lambda h: -abs(h["delta"]))
    return d, b, a, p, ps0, ps1, hits

def main():
    run = dt.date.fromisoformat(sys.argv[1]); out = sys.argv[2]
    d1 = E.next_weekday(run)
    j0 = E.jd_of(dt.datetime(d1.year, d1.month, d1.day, tzinfo=E.IST))
    ecl = E.eclipses(j0, j0 + (END - d1).days + 1)
    evs = [e for e in E.events(d1 - dt.timedelta(days=1), (END - d1).days + 1) if e["planet"] != "Moon"]
    # ---- 1. impact per event
    impacts = []
    for e in evs:
        d, b, a, p, ps0, ps1, hits = event_impact(e)
        n0, n1 = nifty_day(b)[0], nifty_day(a)[0]; k0, k1 = day_score(E.SECTORS["Nifty Bank"], b)[0], day_score(E.SECTORS["Nifty Bank"], a)[0]
        up = [h["name"] for h in hits if h["delta"] > 0]; dn = [h["name"] for h in hits if h["delta"] < 0]
        if p == "Mercury" and e["kind"] == "station": eff = "Mercury retrograde carries zero weight (no edge in your backtest, p = 0.94); no score change."
        elif not hits: eff = f"{p}'s score is unchanged under the rules ({ps0:+.2f}); no sector shifts."
        else:
            eff = f"{p} score {ps0:+.2f} to {ps1:+.2f}. " + (f"Lifts {', '.join(x.replace('Nifty ','') for x in up[:5])}. " if up else "") + \
                  (f"Weighs on {', '.join(x.replace('Nifty ','') for x in dn[:5])}." if dn else "")
        flips = [f'{h["name"].replace("Nifty ","")}: {h["l0"]} to {h["l1"]}' for h in hits if h["l0"] != h["l1"]]
        impacts.append({**e, "planet_before": round(ps0, 2), "planet_after": round(ps1, 2), "effect": eff.strip(), "sectors": hits[:8],
                        "flips": flips, "nifty_delta": round(n1 - n0, 2), "bank_delta": round(k1 - k0, 2)})
    for t, j, l in ecl:
        d = E.jd_to_date(j); pos = E.pos_on(d); hit = []
        for name, w in E.ALL.items():
            for p, wt in w.items():
                if wt >= 0.4 and min(E.sep(pos[p]["lon"], l), E.sep(pos[p]["lon"], (l+180) % 360)) <= 8:
                    hit.append(f"{name.replace('Nifty ','')} ({p})")
        txt = f"{t.capitalize()} eclipse in {E.SIGNS[int(l//30)]} {l%30:.1f} deg"
        eff = ("Falls within 8 degrees of a main ruler of " + ", ".join(hit) + ": those indices go to Stay away for any day, week or month window containing this date."
               if hit else "No main ruler within 8 degrees: no Stay away from this eclipse.")
        impacts.append({"date": d.isoformat(), "planet": "Sun" if t == "solar" else "Moon", "kind": "eclipse", "text": txt, "effect": eff,
                        "sectors": [], "flips": [], "eclipse_hits": hit, "nifty_delta": None, "bank_delta": None})
    impacts.sort(key=lambda x: x["date"])
    # ---- 2. Nifty and Bank detail
    bankw = E.SECTORS["Nifty Bank"]
    fns = {"Nifty 50": (nifty_day, None), "Nifty Bank": (lambda pos: day_score(bankw, pos), bankw)}
    tdays = []; d = d1
    while len(tdays) < 10: tdays.append(d); d = E.next_weekday(d)
    wk0 = run - dt.timedelta(days=run.weekday()) + dt.timedelta(days=7)   # v0.8: from the next Mon-Fri week
    weeks = [[x for x in (wk0 + dt.timedelta(days=7*i + k) for k in range(5)) if x >= d1 and x.isoformat() not in E.holidays()] for i in range(13)]
    months = []; m = dt.date(run.year + (run.month == 12), run.month % 12 + 1, 1)   # v0.8: from the next calendar month
    while m <= END:
        nm = dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1)
        ds = [x for x in (m + dt.timedelta(days=i) for i in range(0, (nm - m).days, 2)) if x >= d1]
        if ds: months.append(ds)
        m = nm
    idx = {}
    for name, (fn, rul) in fns.items():
        idx[name] = {"daily": [window(fn, [x], ecl, rul) for x in tdays],
                     "weekly": [window(fn, w, ecl, rul) for w in weeks if w],
                     "monthly": [window(fn, ms, ecl, rul) for ms in months],
                     "rulers": rul or {"(equal-weight average of the 20 sector scores)": 1}}
    json.dump({"run": run.isoformat(), "first_trading_day": d1.isoformat(), "end": END.isoformat(),
               "impacts": impacts, "index": idx}, open(out, "w"), indent=0, default=str)
    print("events", len(impacts), "months", len(months))

if __name__ == "__main__": main()
