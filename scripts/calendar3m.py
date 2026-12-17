"""
Dalal Panchang - calendar3m.py v1.0 (2026-12-17). Planet events for the next 3 months, with exact IST times.
Adapted from Madhu's planetary event calendar (financial-astrology channel, scripts/event_calendar.py, 16 Dec 2026).
pyswisseph, Moshier ephemeris, geocentric, sidereal Lahiri, mean node (same settings as engine.py).
Events: sidereal sign changes (Sun to Saturn, Rahu, Ketu), retrograde and direct stations (Mercury to Pluto), new and full
moons, solar and lunar eclipses (with India visibility), conjunctions (Sun to Pluto, Rahu, Ketu) and squares and oppositions
among Mars to Pluto. Tropical sign changes are left out: Dalal Panchang is sidereal.
Each event carries the traditional NSE sector links (lore, untested) and, where the planetary event backtest covered that
event type, its Nifty 50 result from config/event_evidence.json. Display only: nothing here feeds a score.
Usage: python scripts/calendar3m.py [YYYY-MM-DD] [out.json]
v1.1 (2026-12-17): also keeps the last 3 months of events as history, with the Nifty 50 and Bank Nifty move after each.
"""
import sys, os, json, math, datetime as dt
import swisseph as swe
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
FL = swe.FLG_MOSEPH | swe.FLG_SPEED
swe.set_sid_mode(swe.SIDM_LAHIRI)
SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
SA = ["Mesha", "Vrishabha", "Mithuna", "Karka", "Simha", "Kanya", "Tula", "Vrishchika", "Dhanu", "Makara", "Kumbha", "Meena"]
NAKS = ["Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra", "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni",
        "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha", "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha",
        "Shravana", "Dhanishta", "Shatabhisha", "Purva Bhadrapada", "Uttara Bhadrapada", "Revati"]
B = {"Sun": swe.SUN, "Moon": swe.MOON, "Mercury": swe.MERCURY, "Venus": swe.VENUS, "Mars": swe.MARS, "Jupiter": swe.JUPITER,
     "Saturn": swe.SATURN, "Uranus": swe.URANUS, "Neptune": swe.NEPTUNE, "Pluto": swe.PLUTO, "Rahu": swe.MEAN_NODE}
# Traditional sector lore, as in Madhu's calendar. Untested.
PL = {"Sun": ["PSE", "CPSE", "Energy"], "Moon": ["FMCG", "Chemicals"], "Mercury": ["IT", "Media", "Financial Services"],
      "Venus": ["Auto", "Consumer Durables", "FMCG"], "Mars": ["Metal", "Realty", "India Defence", "Infrastructure"],
      "Jupiter": ["Bank", "PSU Bank", "Financial Services"], "Saturn": ["Oil & Gas", "Infrastructure", "Metal", "Commodities"],
      "Rahu": ["IT", "Pharma"], "Ketu": ["Pharma", "Healthcare", "IT"], "Uranus": ["IT", "India Defence"], "Neptune": ["Oil & Gas", "Pharma"],
      "Pluto": ["Bank", "Metal", "Financial Services"]}
SG = {0: ["Metal", "India Defence"], 1: ["FMCG", "Bank"], 2: ["IT", "Media"], 3: ["FMCG", "Realty"], 4: ["PSE"], 5: ["Pharma", "Healthcare"],
      6: ["Auto", "Consumer Durables"], 7: ["Chemicals", "Financial Services"], 8: ["Bank", "PSU Bank"], 9: ["Infrastructure", "Metal"],
      10: ["IT", "PSE"], 11: ["Pharma", "Oil & Gas"]}
SLOW = {"Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"}

def jd_of(t): u = t.astimezone(dt.timezone.utc); return swe.julday(u.year, u.month, u.day, u.hour + u.minute / 60 + u.second / 3600)
def from_jd(jd):
    y, m, d, h = swe.revjul(jd)
    return (dt.datetime(y, m, d, tzinfo=dt.timezone.utc) + dt.timedelta(hours=h)).astimezone(IST)
def lon(b, jd, sid=True):
    f = FL | (swe.FLG_SIDEREAL if sid else 0)
    if b == "Ketu": r, _ = swe.calc_ut(jd, swe.MEAN_NODE, f); return (r[0] + 180) % 360, r[3]
    r, _ = swe.calc_ut(jd, B[b], f); return r[0], r[3]
def wrap(x): return (x + 180) % 360 - 180
def bisect(f, a, b, it=50):
    fa = f(a)
    for _ in range(it):
        m = (a + b) / 2; fm = f(m)
        if (fa <= 0) == (fm <= 0): a, fa = m, fm
        else: b = m
    return (a + b) / 2
def scan(s, e, step, g, on):
    t, gp = s, g(s)
    while t < e:
        t2 = min(t + step, e); g2 = g(t2)
        if (gp <= 0) != (g2 <= 0) and abs(gp - g2) < 90: on(t, t2)
        t, gp = t2, g2
def fdeg(l):
    m = int(math.floor(l * 60 + 1e-9)) % 21600; s = m // 1800; m -= s * 1800
    return f"{m // 60}°{m % 60:02d}' {SIGNS[s]}"

def tier(k, b1, b2):
    if k in ("solar_eclipse", "lunar_eclipse"): return 1
    if k.startswith("station") and b1 in SLOW: return 1
    if k == "ingress" and b1 in {"Mars", "Jupiter", "Saturn", "Rahu", "Ketu"}: return 1
    if k == "conjunction" and {b1, b2} & {"Rahu", "Ketu"} and {b1, b2} & {"Sun", "Jupiter", "Saturn", "Mars"}: return 1
    if k.startswith("station") or k in ("new_moon", "full_moon", "square", "opposition"): return 2
    if k == "ingress" and b1 == "Sun": return 2
    if k == "conjunction" and ("Sun" in (b1, b2) or {b1, b2} & {"Rahu", "Ketu"}): return 2
    return 3

def evkey(k, b1):
    if k in ("solar_eclipse", "lunar_eclipse", "new_moon", "full_moon"): return k
    if k == "station_retrograde":
        return {"Mercury": "mercury_rx", "Venus": "venus_mars_rx", "Mars": "venus_mars_rx", "Jupiter": "jup_sat_rx", "Saturn": "jup_sat_rx"}.get(b1)
    if k == "station_direct" and b1 == "Mercury": return "mercury_d"
    if k == "ingress": return {"Sun": "sankranti", "Mars": "mars_ingress", "Jupiter": "slow_ingress", "Saturn": "slow_ingress",
                               "Rahu": "slow_ingress", "Ketu": "slow_ingress"}.get(b1)
    return None

def first_session(t, hol):
    m = t.hour * 60 + t.minute; d = t.date()
    if t.weekday() >= 5 or m > 15 * 60 + 30 or d.isoformat() in hol: d += dt.timedelta(days=1)
    while d.weekday() >= 5 or d.isoformat() in hol: d += dt.timedelta(days=1)
    timing = "weekend" if t.weekday() >= 5 else "market holiday" if t.date().isoformat() in hol else \
             "before open" if m < 9 * 60 + 15 else "during session" if m <= 15 * 60 + 30 else "after close"
    return d.isoformat(), timing

def build(start, days=91):
    hol = json.load(open(P("config", "holidays.json"))).get("holidays", {})
    evd = json.load(open(P("config", "event_evidence.json")))
    E = {r["key"]: r for r in evd["nifty50"]}
    s = jd_of(dt.datetime.combine(start, dt.time(0, 0), IST)); e = s + days
    out = []
    def add(k, jd, b1, b2, text, secs, probe=0.0, **extra):
        t = from_jd(jd); ls = lon(b1 if b1 != "Moon" or k not in ("new_moon", "full_moon") else "Moon", jd + probe)[0]
        fs, tm = first_session(t, hol); key = evkey(k, b1)
        out.append({"jd": jd, "ist": t.strftime("%Y-%m-%d %H:%M"), "date": t.date().isoformat(), "kind": k, "b1": b1, "b2": b2, "text": text,
                    "pos": fdeg(ls), "nak": NAKS[int(ls // (360 / 27))], "tier": tier(k, b1, b2),
                    "lore": list(dict.fromkeys(secs)), "first_session": fs, "timing": tm, "evidence": key, **extra})
    # sign changes (sidereal)
    for b in ["Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Rahu", "Ketu"]:
        t = s
        while t < e:
            t2 = min(t + 0.25, e); s1, s2 = int(lon(b, t)[0] // 30), int(lon(b, t2)[0] // 30)
            if s1 != s2:
                bound = s2 * 30 if (s2 - s1) % 12 == 1 else s1 * 30
                jd = bisect(lambda x: wrap(lon(b, x)[0] - bound), t, t2)
                rx = lon(b, jd)[1] < 0 and b not in ("Rahu", "Ketu")
                add("ingress", jd, b, "", f"{b} enters {SIGNS[s2]} ({SA[s2]})" + (" while retrograde" if rx else "") + (", Sankranti" if b == "Sun" else ""),
                    PL[b] + SG[s2], probe=1 / 1440, sign_from=SIGNS[s1], sign_to=SIGNS[s2])
            t = t2
    # stations
    for b in ["Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]:
        spd = lambda x, b=b: lon(b, x, False)[1]  # speed in ecliptic of date, as ephemerides define a station
        def on(a, c, b=b, spd=spd):
            jd = bisect(spd, a, c); rx = spd(c) < 0
            add("station_retrograde" if rx else "station_direct", jd, b, "", f"{b} turns {'retrograde' if rx else 'direct'}", PL[b])
        scan(s, e, 0.5, spd, on)
    # lunations
    el = lambda x: wrap(lon("Moon", x, False)[0] - lon("Sun", x, False)[0])
    ef = lambda x: wrap(lon("Moon", x, False)[0] - lon("Sun", x, False)[0] - 180)
    def lun(k, g, name):
        def on(a, c):
            jd = bisect(g, a, c); add(k, jd, "Moon", "Sun", name, PL["Moon"] + SG[int(lon("Moon", jd)[0] // 30)])
        return on
    scan(s, e, 0.25, el, lun("new_moon", el, "New moon (Amavasya)"))
    scan(s, e, 0.25, ef, lun("full_moon", ef, "Full moon (Purnima)"))
    # eclipses
    delhi = (77.209, 28.6139, 216)
    t = s
    while True:
        r, tr = swe.sol_eclipse_when_glob(t, swe.FLG_MOSEPH, 0)
        if tr[0] > e: break
        typ = "total" if r & swe.ECL_TOTAL else "annular" if r & swe.ECL_ANNULAR else "hybrid" if r & swe.ECL_ANNULAR_TOTAL else "partial"
        _, tl, _ = swe.sol_eclipse_when_loc(tr[0] - 1, delhi, swe.FLG_MOSEPH, 0)
        vis = abs(tl[0] - tr[0]) < 1 and tl[0] > 0
        add("solar_eclipse", tr[0], "Sun", "Rahu", f"Solar eclipse ({typ}), {'visible' if vis else 'not visible'} from India",
            PL["Sun"] + PL["Rahu"] + SG[int(lon("Sun", tr[0])[0] // 30)], eclipse_type=typ, visible_india=vis)
        t = tr[0] + 20
    t = s
    while True:
        r, tr = swe.lun_eclipse_when(t, swe.FLG_MOSEPH, 0)
        if tr[0] > e: break
        typ = "total" if r & swe.ECL_TOTAL else "partial" if r & swe.ECL_PARTIAL else "penumbral"
        alt = swe.azalt(tr[0], swe.ECL2HOR, delhi, 0, 10, swe.calc_ut(tr[0], swe.MOON, swe.FLG_MOSEPH)[0][:3])[1]
        add("lunar_eclipse", tr[0], "Moon", "Ketu", f"Lunar eclipse ({typ}), Moon {'above' if alt > 0 else 'below'} the horizon in India",
            PL["Moon"] + PL["Ketu"] + SG[int(lon("Moon", tr[0])[0] // 30)], eclipse_type=typ, visible_india=alt > 0)
        t = tr[0] + 20
    # conjunctions and hard aspects (tropical difference equals sidereal difference)
    cb = ["Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", "Rahu", "Ketu"]
    for i, a in enumerate(cb):
        for b in cb[i + 1:]:
            if {a, b} == {"Rahu", "Ketu"}: continue
            g = lambda x, a=a, b=b: wrap(lon(a, x)[0] - lon(b, x)[0])
            def on(x1, x2, a=a, b=b, g=g):
                jd = bisect(g, x1, x2); note = ""
                if "Sun" in (a, b) and {"Mercury", "Venus"} & {a, b}:
                    o = ({a, b} - {"Sun"}).pop(); note = " (superior)" if lon(o, jd)[1] > 0 else " (inferior)"
                if {"Rahu", "Ketu"} & {a, b}: note += ", node conjunction"
                add("conjunction", jd, a, b, f"{a} conjunct {b}{note}", PL[a] + PL[b])
            scan(s, e, 0.25, g, on)
    hard = ["Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]
    for i, a in enumerate(hard):
        for b in hard[i + 1:]:
            for ang, nm in ((90, "square"), (-90, "square"), (180, "opposition")):
                g = lambda x, a=a, b=b, ang=ang: wrap(lon(a, x)[0] - lon(b, x)[0] - ang)
                scan(s, e, 0.5, g, lambda x1, x2, a=a, b=b, g=g, nm=nm: add(nm, bisect(g, x1, x2), a, b, f"{a} {nm} {b}", PL[a] + PL[b]))
    lo = dt.datetime.combine(start, dt.time(0, 0), IST).strftime("%Y-%m-%d %H:%M")
    hi = (dt.datetime.combine(start, dt.time(0, 0), IST) + dt.timedelta(days=days)).strftime("%Y-%m-%d %H:%M")
    out = sorted((r for r in out if lo <= r["ist"] < hi), key=lambda r: r["ist"])
    yrs = sorted({r["first_session"][:4] for r in out})
    known = {h[:4] for h in hol}
    return {"from": start.isoformat(), "days": days, "settings": "pyswisseph Moshier, sidereal Lahiri, mean node, geocentric, times in IST",
            "holiday_years_missing": [y for y in yrs if y not in known], "events": out,
            "evidence": {"baseline": evd["baseline"], "summary": evd["summary"], "nifty50": E, "solar_sectors": evd["solar_eclipse_sectors_5d"], "notes": evd["notes"]}}

SECF = {"Healthcare": "nifty_healthcare_index"}   # v1.1: lore name -> data/<file>.csv where the slug differs
def sec_file(n): return SECF.get(n) or "nifty_" + "_".join("".join(c if c.isalnum() else " " for c in n.lower()).split())

def _closes(name, cache={}):
    if name not in cache:
        f = P("data", name + ".csv")
        rows = [l.split(",") for l in open(f).read().split("\n")[1:] if l.strip()] if os.path.exists(f) else []
        cache[name] = ([r[0] for r in rows], [float(r[4]) for r in rows])
    return cache[name]

def move(name, first):
    """Index close-to-close move from the close before the first NSE session on or after `first`. None where not in yet."""
    D, C = _closes(name)
    i = next((k for k, x in enumerate(D) if x >= first), None)
    r = {"session": None, "d1": None, "d5": None}
    if i is not None and i > 0:
        r["session"] = D[i]; r["d1"] = round(100 * (C[i] / C[i - 1] - 1), 2)
        if i + 4 < len(C): r["d5"] = round(100 * (C[i + 4] / C[i - 1] - 1), 2)
    return r if D else None

def reaction(events):
    """v1.1: Nifty 50, Bank Nifty and each traditional sector's move after every past event, from NSE closes in data/*.csv."""
    for ev in events:
        # moves start at the first session whose 09:15 sky already holds the event (the same sky the expected call uses);
        # for an event during market hours that is the next session, so call and outcome line up.
        st = max(ev["first_session"], ev.get("expect_sky") or ev["first_session"]); ev["measure_from"] = st
        ev["move"] = {n: move(n, st) for n in ("nifty_50", "nifty_bank")}
        ev["sector_move"] = {n: move(sec_file(n), st) for n in ev["lore"]}

# ---- v1.1: what Dalal Panchang's own (unchanged v0.1) rules expect for each lore sector right after the event
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as EN, extras as EX
def expect(ev):
    """The lore names sectors but no direction. The direction here is Dalal Panchang's own rule set: the 09:15 IST sky before the
    event against the same sky with only the event's planets moved to the first 09:15 after it (as extras.event_impact does).
    label = the desk's own call for that sector in the full 09:15 sky of that morning; push = score change from the event alone. Eclipses follow the
    desk's eclipse rule (a main ruler, weight 0.4 or more, within 8 degrees of the eclipse point: Stay away)."""
    t = dt.datetime.strptime(ev["ist"], "%Y-%m-%d %H:%M")
    da = t.date() if (t.hour, t.minute) < (9, 15) else t.date() + dt.timedelta(days=1)
    b = EN.pos_on(da - dt.timedelta(days=1)); a0 = EN.pos_on(da)
    a = {k: dict(v) for k, v in b.items()}
    # lunations carry no desk rule; for everything else the event's own planets move (stations: the stationing planet)
    movers = [] if ev["kind"] in ("new_moon", "full_moon") else [x for x in (ev["b1"], ev["b2"]) if x in a and x != "Moon"]
    if ev["kind"].startswith("station"): movers = [ev["b1"]] if ev["b1"] in a else []
    for x in movers:
        a[x] = dict(a0[x])
        if x in ("Rahu", "Ketu"): a["Rahu"], a["Ketu"] = dict(a0["Rahu"]), dict(a0["Ketu"])
    ecl = None
    if ev["kind"] in ("solar_eclipse", "lunar_eclipse"): ecl = lon(ev["b1"], ev["jd"])[0]
    res = {}
    for n in ev["lore"]:
        w = EN.ALL.get("Nifty " + n) or EN.ALL.get("Nifty " + n + " Index")
        if not w: res[n] = None; continue
        s0 = EX.day_score(w, b); s1 = EX.day_score(w, a); sf = EX.day_score(w, a0)
        lab = EN.classify(sf[0], sf[1], sf[2], False); why = ""   # the desk's own call that morning, full sky
        if ecl is not None:
            for pl, wt in w.items():
                if wt >= 0.4 and min(EN.sep(a0[pl]["lon"], ecl), EN.sep(a0[pl]["lon"], (ecl + 180) % 360)) <= 8:
                    lab = "Stay away"; why = f"eclipse within 8 deg of {pl}"
        res[n] = {"label": lab, "score": round(sf[0], 2), "push": round(s1[0] - s0[0], 2), "why": why}
    ev["expect"] = res; ev["expect_sky"] = da.isoformat(); ev["movers"] = movers

def verdict(ev):
    """Bullish = sector beats Nifty 50, Bearish = lags it (the journal's rule). Neutral and Stay away are not scored."""
    n = (ev.get("move") or {}).get("nifty_50") or {}
    for k, x in (ev.get("expect") or {}).items():
        m = (ev.get("sector_move") or {}).get(k)
        if not x or not m: continue
        for h in ("d1", "d5"):
            if m.get(h) is None or n.get(h) is None or x["label"] not in ("Bullish", "Bearish"): x["hit_" + h] = None; continue
            rel = m[h] - n[h]; x["rel_" + h] = round(rel, 2)
            x["hit_" + h] = (rel > 0) if x["label"] == "Bullish" else (rel < 0)

def run(asof, back=92, ahead=91):
    """v1.1: one build from `back` days before to `ahead` days after `asof` (IST datetime); events before asof are history."""
    d0 = asof.date()
    R = build(d0 - dt.timedelta(days=back), back + ahead)
    now = asof.strftime("%Y-%m-%d %H:%M")
    hist = [e for e in R["events"] if e["ist"] < now]
    R["events"] = [e for e in R["events"] if e["ist"] >= now]
    for ev in R["events"] + hist: expect(ev)
    reaction(hist)
    for ev in hist: verdict(ev)
    sc = [x["hit_d5"] for ev in hist for x in ev["expect"].values() if x and x.get("hit_d5") is not None]
    R["validation"] = {"scored_d5": len(sc), "hits_d5": sum(sc)}
    for ev in R["events"] + hist: ev.pop("jd", None)
    R.update({"from": d0.isoformat(), "days": ahead, "asof": now, "history_from": (d0 - dt.timedelta(days=back)).isoformat(),
              "history": hist[::-1]})
    return R

if __name__ == "__main__":
    # v1.1: the window is anchored on the IST clock at run time, so a weekday, weekend or late run always shows the next 3 months.
    # An optional YYYY-MM-DD argument pins the anchor to 09:15 IST that day (for tests).
    if len(sys.argv) > 1 and sys.argv[1]: asof = dt.datetime.combine(dt.date.fromisoformat(sys.argv[1]), dt.time(9, 15), IST)
    else: asof = dt.datetime.now(IST).replace(second=0, microsecond=0)
    out = sys.argv[2] if len(sys.argv) > 2 else P("data", "calendar3m.json")
    R = run(asof); json.dump(R, open(out, "w"), indent=0)
    print("calendar3m:", len(R["events"]), "upcoming and", len(R["history"]), "past events, as of", R["asof"], "->", out)
