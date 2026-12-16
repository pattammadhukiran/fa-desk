"""
Financial Astrology Desk - event study v0.4 (2026-12-16)
Tests the calendar's "expected effect" on stored NSE history. For each past sign change, station
(Mercury excluded: zero weight) and combustion change, the isolated score change per index
(same method as the calendar) predicts a direction. Outcome: index return minus Nifty 50 return
from the last close before the event to the close 5 and 20 trading days later.
A hit is a predicted rise followed by outperformance, or a predicted fall by underperformance.
Baseline 50%. Two-sided binomial p-value. Overlapping windows and few events: read as a first look only.
Usage: /home/user/venv/bin/python scripts/eventstudy.py data/eventstudy.json
"""
import sys, os, json, math, glob, re, datetime as dt
sys.path.insert(0, os.path.dirname(__file__))
import engine as E, extras as X, price
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def slug(n): return re.sub(r"[^a-z0-9]+", "_", n.lower()).strip("_")

def binom_p(k, n):
    if n == 0: return None
    lg = lambda i: math.lgamma(n+1) - math.lgamma(i+1) - math.lgamma(n-i+1) + n*math.log(0.5)
    pk = [math.exp(lg(i)) for i in range(n+1)]
    obs = pk[k]; return round(min(1.0, sum(p for p in pk if p <= obs * (1 + 1e-9))), 4)

def main():
    out = sys.argv[1]
    S = {}
    for f in glob.glob(os.path.join(ROOT, "data", "*.csv")):
        rows = price.load(f); S[os.path.basename(f)[:-4]] = ([r["date"] for r in rows], [r["close"] for r in rows])
    bd, bc = S["nifty_50"]
    start = dt.date.fromisoformat(bd[0]) + dt.timedelta(days=1); last = dt.date.fromisoformat(bd[-1])
    evs = [e for e in E.events(start, (last - start).days) if e["planet"] != "Moon" and not (e["planet"] == "Mercury" and e["kind"] == "station")]
    rec = []
    for e in evs:
        d, b, a, p, ps0, ps1, hits = X.event_impact(e)
        for h in hits:
            if abs(h["delta"]) < 0.1: continue
            k = slug(h["name"])
            if k not in S: continue
            dates, cl = S[k]
            i0 = max((i for i, x in enumerate(dates) if x < e["date"]), default=None)
            if i0 is None: continue
            j0 = bd.index(dates[i0]) if dates[i0] in bd else None
            if j0 is None: continue
            for n in (5, 20):
                if i0 + n >= len(dates) or j0 + n >= len(bd): continue
                exr = (cl[i0+n]/cl[i0] - 1) - (bc[j0+n]/bc[j0] - 1)
                rec.append({"date": e["date"], "group": f'{p} {e["kind"]}', "planet": p, "kind": e["kind"], "name": h["name"],
                            "delta": h["delta"], "n": n, "excess": round(exr*100, 3), "hit": (h["delta"] > 0) == (exr > 0)})
    def agg(sel):
        r = [x for x in rec if sel(x)]; k = sum(x["hit"] for x in r)
        up = [x["excess"] for x in r if x["delta"] > 0]; dn = [x["excess"] for x in r if x["delta"] < 0]
        return {"n": len(r), "events": len({x["date"]+x["group"] for x in r}), "hits": k, "rate": round(k/len(r)*100, 1) if r else None, "p": binom_p(k, len(r)),
                "avg_up": round(sum(up)/len(up), 2) if up else None, "avg_down": round(sum(dn)/len(dn), 2) if dn else None}
    res = {"from": bd[0], "to": bd[-1], "events_tested": len(evs), "method": __doc__.strip(),
           "overall": {n: agg(lambda x, n=n: x["n"] == n) for n in (5, 20)},
           "by_kind": {k: {n: agg(lambda x, k=k, n=n: x["kind"] == k and x["n"] == n) for n in (5, 20)} for k in ("ingress", "station", "combustion")},
           "by_planet": {p: {n: agg(lambda x, p=p, n=n: x["planet"] == p and x["n"] == n) for n in (5, 20)} for p in ("Sun", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu")}}
    json.dump(res, open(out, "w"), indent=0)
    print(json.dumps(res["overall"]), json.dumps(res["by_kind"]), sep="\n")
    for p, v in res["by_planet"].items(): print(p, v[5], v[20])

if __name__ == "__main__": main()
