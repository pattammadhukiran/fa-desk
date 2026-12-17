"""
Financial Astrology Desk - astro engine v0.2 (2026-12-16)
Built on astro_engine.py v0.1. The per-planet scoring, sector weights, bias
thresholds and Stay-away rules are unchanged from v0.1 (see changelog.txt).
v0.2 additions, all logged in changelog.txt:
  - 7 horizons: tomorrow, week, month, 12 months, year 2, year 3, years 4-5
  - node choice is a setting (NODE = "true" | "mean"); default "mean" from v0.9.1 (17 Dec 2026, Madhu), was "true" in v0.1
  - theme ruler maps (provisional, untested)
  - event list (ingress, station, combustion, eclipse), next trigger per call, caveats
Sidereal Lahiri, Moshier ephemeris, positions at 09:15 IST.
"""
import datetime as dt, json, os, sys
import swisseph as swe

NODE = os.environ.get("FA_NODE", "mean")      # "mean" (default from v0.9.1, approved by Madhu 17 Dec 2026) or "true" (v0.1)
swe.set_sid_mode(swe.SIDM_LAHIRI)
FLAGS = swe.FLG_SIDEREAL | swe.FLG_SPEED | swe.FLG_MOSEPH
PLANETS = {"Sun": swe.SUN, "Moon": swe.MOON, "Mars": swe.MARS, "Mercury": swe.MERCURY,
           "Jupiter": swe.JUPITER, "Venus": swe.VENUS, "Saturn": swe.SATURN,
           "Rahu": swe.MEAN_NODE if NODE == "mean" else swe.TRUE_NODE}
SIGNS = ["Aries","Taurus","Gemini","Cancer","Leo","Virgo","Libra","Scorpio","Sagittarius","Capricorn","Aquarius","Pisces"]
SIGN_LORD = ["Mars","Venus","Mercury","Moon","Sun","Mercury","Venus","Mars","Jupiter","Saturn","Saturn","Jupiter"]
EXALT = {"Sun":0,"Moon":1,"Mars":9,"Mercury":5,"Jupiter":3,"Venus":11,"Saturn":6,"Rahu":1,"Ketu":7}
OWN = {"Sun":[4],"Moon":[3],"Mars":[0,7],"Mercury":[2,5],"Jupiter":[8,11],"Venus":[1,6],"Saturn":[9,10],"Rahu":[10],"Ketu":[7]}
FRIENDS = {"Sun":["Moon","Mars","Jupiter"],"Moon":["Sun","Mercury"],"Mars":["Sun","Moon","Jupiter"],"Mercury":["Sun","Venus"],
           "Jupiter":["Sun","Moon","Mars"],"Venus":["Mercury","Saturn"],"Saturn":["Mercury","Venus"],"Rahu":["Mercury","Venus"],
           "Ketu":["Sun","Moon","Jupiter"]}
ENEMIES = {"Sun":["Venus","Saturn"],"Moon":[],"Mars":["Mercury"],"Mercury":["Moon"],"Jupiter":["Mercury","Venus"],
           "Venus":["Sun","Moon"],"Saturn":["Sun","Moon","Mars"],"Rahu":["Sun","Moon","Mars"],"Ketu":["Mercury"]}
COMBUST_ORB = {"Moon":(12,12),"Mars":(17,17),"Mercury":(14,12),"Jupiter":(11,11),"Venus":(10,8),"Saturn":(15,15)}
MALEFICS = ["Saturn","Mars","Rahu","Ketu"]

# v0.1 sector rulers, unchanged. Key = NSE index name as the connector returns it.
SECTORS = {
 "Nifty Bank":{"Jupiter":.6,"Venus":.4}, "Nifty PSU Bank":{"Jupiter":.5,"Sun":.3,"Saturn":.2},
 "Nifty Private Bank":{"Jupiter":.5,"Venus":.3,"Mercury":.2}, "Nifty Financial Services":{"Jupiter":.5,"Mercury":.3,"Venus":.2},
 "Nifty Capital Markets":{"Mercury":.5,"Jupiter":.3,"Rahu":.2}, "Nifty IT":{"Mercury":.6,"Rahu":.4},
 "Nifty Media":{"Venus":.4,"Mercury":.4,"Rahu":.2}, "Nifty Auto":{"Venus":.5,"Mars":.3,"Saturn":.2},
 "Nifty FMCG":{"Moon":.5,"Venus":.3,"Mercury":.2}, "Nifty Consumer Durables":{"Venus":.6,"Mercury":.2,"Moon":.2},
 "Nifty Pharma":{"Ketu":.4,"Sun":.3,"Moon":.3}, "Nifty Healthcare Index":{"Sun":.4,"Jupiter":.3,"Ketu":.3},
 "Nifty Metal":{"Mars":.5,"Saturn":.3,"Sun":.2}, "Nifty Energy":{"Sun":.5,"Saturn":.3,"Mars":.2},
 "Nifty Oil & Gas":{"Saturn":.5,"Mars":.3,"Rahu":.2}, "Nifty Realty":{"Mars":.5,"Venus":.3,"Saturn":.2},
 "Nifty Infrastructure":{"Saturn":.5,"Mars":.5}, "Nifty PSE":{"Sun":.6,"Saturn":.4},
 "Nifty India Defence":{"Mars":.6,"Sun":.2,"Saturn":.2}, "Nifty Chemicals":{"Rahu":.5,"Saturn":.3,"Mars":.2},
}
# v0.2 addition: theme rulers. Provisional, untested; built by blending the v0.1 sector maps.
THEMES = {
 "Nifty India Consumption":{"Moon":.4,"Venus":.4,"Mercury":.2}, "Nifty CPSE":{"Sun":.6,"Saturn":.4},
 "Nifty Commodities":{"Saturn":.4,"Mars":.4,"Sun":.2}, "Nifty India Digital":{"Mercury":.6,"Rahu":.4},
 "Nifty Mobility":{"Venus":.5,"Mars":.3,"Mercury":.2}, "Nifty Housing":{"Mars":.4,"Venus":.3,"Saturn":.3},
 "Nifty India Manufacturing":{"Saturn":.4,"Mars":.4,"Mercury":.2}, "Nifty India Railways PSU":{"Saturn":.5,"Sun":.3,"Mars":.2},
 "Nifty India Tourism":{"Venus":.4,"Jupiter":.3,"Moon":.3},
 # v0.7 (2026-12-16) additions approved by Madhu: provisional, untested, built from the v0.1 sector maps.
 "Nifty Capital Goods":{"Mars":.5,"Saturn":.3,"Sun":.2}, "Nifty Power":{"Sun":.5,"Saturn":.3,"Mars":.2},
 "Nifty Cement":{"Saturn":.5,"Mars":.3,"Moon":.2}, "Nifty Construction":{"Saturn":.5,"Mars":.3,"Venus":.2},
 "Nifty Telecommunications":{"Mercury":.5,"Rahu":.3,"Moon":.2}, "Nifty Insurance":{"Jupiter":.5,"Moon":.3,"Saturn":.2},
 "Nifty NBFC":{"Jupiter":.5,"Mercury":.3,"Venus":.2}, "Nifty Housing Finance":{"Jupiter":.4,"Mars":.3,"Venus":.3},
 "Nifty Hospitals":{"Sun":.4,"Jupiter":.3,"Ketu":.3}, "Nifty Retail":{"Moon":.4,"Venus":.4,"Mercury":.2},
 "Nifty Rural":{"Moon":.5,"Venus":.3,"Saturn":.2}, "Nifty MNC":{"Rahu":.5,"Venus":.3,"Mercury":.2},
 "Nifty EV & New Age Automotive":{"Venus":.4,"Mars":.3,"Rahu":.3}, "Nifty Transportation & Logistics":{"Saturn":.4,"Mercury":.3,"Mars":.3},
 "Nifty India Internet":{"Mercury":.5,"Rahu":.5}, "Nifty Sugar & Ethanol":{"Moon":.4,"Venus":.3,"Saturn":.3},
 "Nifty Services Sector":{"Mercury":.5,"Jupiter":.3,"Venus":.2},
}
ALL = {**SECTORS, **THEMES}
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
# v0.7 (2026-12-16, approved by Madhu): calendar windows, fixed on set dates (see scripts/fixed.py).
# name: sampling step in days (unchanged from v0.1-v0.6)
# v0.8: "this" horizons = the period that holds the next trading day (kept until it closes); "next" = the period after it
HORIZONS = {"tomorrow":1, "thisweek":1, "week":1, "thismonth":1, "month":1, "thisyear":7, "12m":7, "year2":14, "year3":14, "years4_5":21}
HLABEL = {"tomorrow":"Tomorrow","thisweek":"This week","thismonth":"This month","thisyear":"This year","week":"Next week","month":"Next month","12m":"Next year",
          "year2":"Year 2","year3":"Year 3","years4_5":"Years 4-5"}

def calendar_window(h, d1):
    """Calendar window that contains the next trading day d1 (week: Mon-Fri, month: calendar month,
    12m: calendar year, year2/year3: the following calendar years, years4_5: the two years after)."""
    if h == "tomorrow": return d1, d1
    if h == "week":
        mon = d1 - dt.timedelta(days=d1.weekday()); return mon, mon + dt.timedelta(days=4)
    if h == "month":
        nm = dt.date(d1.year + (d1.month == 12), d1.month % 12 + 1, 1); return dt.date(d1.year, d1.month, 1), nm - dt.timedelta(days=1)
    y = d1.year + {"12m": 0, "year2": 1, "year3": 2, "years4_5": 3}[h]
    return dt.date(y, 1, 1), dt.date(y + (1 if h == "years4_5" else 0), 12, 31)
def target_window(h, asof):
    """v0.8 (Madhu, 16 Dec 2026). d1 = next trading day.
    thisweek / thismonth / thisyear: from d1 to the end of the week, month or year that holds d1 (kept until it closes).
    week / month / 12m: the whole week, month or year after that. year2, year3: the years after; years4_5: the two after year3."""
    d1 = next_weekday(asof)
    if h == "tomorrow": return d1, d1
    mon = d1 - dt.timedelta(days=d1.weekday())
    if h == "thisweek": return d1, mon + dt.timedelta(days=4)
    if h == "week": return mon + dt.timedelta(days=7), mon + dt.timedelta(days=11)
    nm = dt.date(d1.year + (d1.month == 12), d1.month % 12 + 1, 1)
    if h == "thismonth": return d1, nm - dt.timedelta(days=1)
    if h == "month":
        nn = dt.date(nm.year + (nm.month == 12), nm.month % 12 + 1, 1); return nm, nn - dt.timedelta(days=1)
    if h == "thisyear": return d1, dt.date(d1.year, 12, 31)
    y = d1.year + {"12m": 1, "year2": 2, "year3": 3, "years4_5": 4}[h]
    return dt.date(y, 1, 1), dt.date(y + (1 if h == "years4_5" else 0), 12, 31)
SLOW = {"Jupiter","Saturn","Rahu","Ketu"}

def jd_of(d): u = d.astimezone(dt.timezone.utc); return swe.julday(u.year,u.month,u.day,u.hour+u.minute/60.0)
def jd_to_date(jd): y,m,d,_ = swe.revjul(jd); return dt.date(y,m,d)
def ist_date(jd): return jd_to_date(jd + 5.5/24)  # v1.0: eclipse moments are dated in IST, not UTC
def sep(a,b): d = abs(a-b)%360; return min(d,360-d)

def positions(jd):
    out = {}
    for n,pid in PLANETS.items():
        xx,_ = swe.calc_ut(jd,pid,FLAGS); out[n] = {"lon":xx[0]%360,"speed":xx[3]}
    out["Ketu"] = {"lon":(out["Rahu"]["lon"]+180)%360,"speed":out["Rahu"]["speed"]}
    for v in out.values(): v["sign"] = int(v["lon"]//30)
    return out

_cache = {}
def pos_on(d):
    if d not in _cache: _cache[d] = positions(jd_of(dt.datetime(d.year,d.month,d.day,9,15,tzinfo=IST)))
    return _cache[d]

def is_combust(p,pos):
    if p not in COMBUST_ORB: return False
    me = pos[p]; orb = COMBUST_ORB[p][1 if me["speed"]<0 else 0]
    return sep(me["lon"],pos["Sun"]["lon"]) <= orb

def planet_score(p,pos):
    """Unchanged from v0.1."""
    me = pos[p]; s = me["sign"]; f = []
    if EXALT.get(p) == s: f.append((f"exalted in {SIGNS[s]}",2.0,"dignity"))
    elif EXALT.get(p) is not None and (EXALT[p]+6)%12 == s: f.append((f"debilitated in {SIGNS[s]}",-2.0,"dignity"))
    elif s in OWN.get(p,[]): f.append((f"own sign {SIGNS[s]}",1.5,"dignity"))
    else:
        lord = SIGN_LORD[s]
        if lord in FRIENDS[p]: f.append((f"friend's sign {SIGNS[s]}",0.75,"dignity"))
        elif lord in ENEMIES[p]: f.append((f"enemy's sign {SIGNS[s]}",-0.75,"dignity"))
    if is_combust(p,pos): f.append(("combust",-1.5,"combustion"))
    if p in ("Mars","Jupiter","Venus","Saturn") and me["speed"]<0: f.append(("retrograde",-0.5,"retrograde"))
    if p not in ("Rahu","Ketu"):
        for m in MALEFICS:
            if m != p and pos[m]["sign"] == s and sep(me["lon"],pos[m]["lon"]) <= 10: f.append((f"conjunct {m}",-0.75,"malefic conjunction"))
    h = lambda frm: (s-pos[frm]["sign"])%12+1
    if p != "Jupiter" and h("Jupiter") in (1,5,7,9): f.append(("Jupiter aspect/conjunction",0.5,"Jupiter aspect"))
    if p != "Saturn" and h("Saturn") in (3,7,10): f.append(("Saturn aspect",-0.5,"Saturn aspect"))
    if p != "Mars" and h("Mars") in (4,7,8): f.append(("Mars aspect",-0.25,"Mars aspect"))
    return sum(v for _,v,_ in f), f

def eclipses(sjd,ejd):
    out = []
    for kind,fn,body in (("solar",swe.sol_eclipse_when_glob,swe.SUN),("lunar",swe.lun_eclipse_when,swe.MOON)):
        t = sjd
        while True:
            _,tret = fn(t,swe.FLG_MOSEPH)
            if tret[0] > ejd: break
            out.append((kind,tret[0],swe.calc_ut(tret[0],body,FLAGS)[0][0])); t = tret[0]+10
    return sorted(out,key=lambda x:x[1])

def classify(net,pp,npart,hit):
    """Unchanged from v0.1."""
    if hit: return "Stay away"
    if net >= 0.6: return "Bullish"
    if net <= -0.6: return "Bearish"
    if pp >= 0.8 and npart >= 0.8: return "Stay away"
    return "Neutral"

_HOL = None
def holidays():
    """v0.4: NSE weekday holidays from config/holidays.json (official circulars only)."""
    global _HOL
    if _HOL is None:
        f = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "holidays.json")
        _HOL = set(json.load(open(f))["holidays"]) if os.path.exists(f) else set()
    return _HOL

def next_weekday(d):
    """Next NSE trading day: skips weekends and listed holidays (name kept from v0.1)."""
    d += dt.timedelta(days=1)
    while d.weekday() >= 5 or d.isoformat() in holidays(): d += dt.timedelta(days=1)
    return d

def events(start, days):
    """Ingress, station and combustion changes for Sun..Saturn, Rahu/Ketu (Moon ingress kept separately)."""
    ev = []; prev = pos_on(start)
    for i in range(1, days+1):
        d = start + dt.timedelta(days=i); cur = pos_on(d)
        for p in ["Sun","Moon","Mars","Mercury","Jupiter","Venus","Saturn","Rahu","Ketu"]:
            if cur[p]["sign"] != prev[p]["sign"]:
                ev.append({"date":d.isoformat(),"planet":p,"kind":"ingress","text":f"{p} enters {SIGNS[cur[p]['sign']]}"})
            if p in ("Mars","Mercury","Jupiter","Venus","Saturn") and (cur[p]["speed"]<0) != (prev[p]["speed"]<0):
                ev.append({"date":d.isoformat(),"planet":p,"kind":"station",
                           "text":f"{p} turns {'retrograde' if cur[p]['speed']<0 else 'direct'}"
                                  + (" (zero weight for Mercury)" if p=="Mercury" else "")})
            if p in COMBUST_ORB and p != "Moon" and is_combust(p,cur) != is_combust(p,prev):
                ev.append({"date":d.isoformat(),"planet":p,"kind":"combustion",
                           "text":f"{p} {'becomes combust' if is_combust(p,cur) else 'leaves combustion'}"})
        prev = cur
    return ev

def run(asof):
    d1 = next_weekday(asof)
    span = (target_window("years4_5", asof)[1] - d1).days + 7
    ecl = eclipses(jd_of(dt.datetime(d1.year,d1.month,d1.day,tzinfo=IST)), jd_of(dt.datetime(d1.year,d1.month,d1.day,tzinfo=IST))+span)
    ecl_list = [{"date":ist_date(j).isoformat(),"kind":"eclipse","planet":"Sun" if t=="solar" else "Moon",
                 "text":f"{t.capitalize()} eclipse in {SIGNS[int(l//30)]} {l%30:.1f} deg","lon":round(l,2),"type":t} for t,j,l in ecl]
    ev = events(d1 - dt.timedelta(days=1), span)
    res = {"asof":asof.isoformat(),"first_trading_day":d1.isoformat(),"ayanamsa":"Lahiri","node":NODE,
           "ephemeris":"Swiss Ephemeris (Moshier), positions at 09:15 IST","horizons":{},
           "eclipses":ecl_list,"events":[e for e in ev if e["planet"]!="Moon"],"moon_ingress":[e for e in ev if e["planet"]=="Moon"][:12]}
    for h,step in HORIZONS.items():
        start, end = target_window(h, asof)
        dates = [start + dt.timedelta(days=i) for i in range(0,(end-start).days+1,step)]
        if h == "tomorrow": dates = [d1]
        if h in ("week", "thisweek"):
            dates = [d for d in dates if d.weekday()<5 and d.isoformat() not in holidays()] or [d1]
            start, end = dates[0], dates[-1]
        ecl_in = [e for e in ecl if start <= ist_date(e[1]) <= end]
        hres = {"label":HLABEL[h],"from":start.isoformat(),"to":end.isoformat(),"samples":len(dates),"calls":{}}
        for name,w in ALL.items():
            nets=[];pps=[];nps=[];tally={};cats={}
            for d in dates:
                pos = pos_on(d); net=pp=npart=0.0
                for p,wt in w.items():
                    sc,facts = planet_score(p,pos)
                    for txt,v,cat in facts:
                        c = wt*v
                        if c>0: pp+=c
                        else: npart+=-c
                        tally[f"{p}: {txt}"] = tally.get(f"{p}: {txt}",0)+c
                        cats[cat] = cats.get(cat,0)+c
                    net += wt*sc
                nets.append(net);pps.append(pp);nps.append(npart)
            n=len(dates); net=sum(nets)/n; pp=sum(pps)/n; npart=sum(nps)/n
            hit=[]
            if h in ("tomorrow","week","month"):
                for t,j,l in ecl_in:
                    pos = pos_on(ist_date(j))
                    for p,wt in w.items():
                        if wt>=0.4 and min(sep(pos[p]["lon"],l),sep(pos[p]["lon"],(l+180)%360))<=8:
                            hit.append(f"{t} eclipse {ist_date(j)} on {p}")
            label = classify(net,pp,npart,bool(hit))
            rulers = set(w)
            # next trigger: first ruler event (or eclipse) after the window opens
            pool = [e for e in ev if e["planet"] in rulers and e["date"] > start.isoformat()
                    and (e["planet"]!="Moon" or h=="tomorrow")]
            if h in ("12m","year2","year3","years4_5"):
                slow = [e for e in pool if e["planet"] in SLOW]
                pool = slow or pool
            pool += [e for e in ecl_list if e["date"] > start.isoformat()]
            pool.sort(key=lambda e:e["date"])
            nxt = pool[0] if pool else None
            in_window = [e for e in ev if e["planet"] in rulers and e["planet"]!="Moon" and start.isoformat()<=e["date"]<=end.isoformat()]
            cav = []
            if abs(net) < 0.6 and abs(abs(net)-0.6) <= 0.15: cav.append(f"Score {net:+.2f} sits just inside Neutral; a small shift would flip it.")
            elif abs(net) >= 0.6 and abs(net)-0.6 <= 0.15: cav.append(f"Score {net:+.2f} is only just past the 0.6 line.")
            if pp>=0.8 and npart>=0.8: cav.append("Strong positive and negative factors cancel each other.")
            if hit: cav.append("Eclipse lands on a main ruler: " + "; ".join(hit) + ".")
            if "Moon" in rulers and w["Moon"]>=0.3 and h=="tomorrow": cav.append("Moon carries weight here, so the call changes every two to three days.")
            if "Mercury" in rulers and any(e["planet"]=="Mercury" and e["kind"]=="station" for e in in_window):
                cav.append("Mercury stations in this window; Mercury retrograde has zero weight (your backtest p = 0.94).")
            if len(in_window) >= 3 and h in ("week","month"): cav.append(f"{len(in_window)} ruler events inside the window, so the average hides swings.")
            if name in THEMES: cav.append("Theme ruler map is new in v0.2 and untested.")
            if h in ("12m","year2","year3","years4_5"): cav.append("Long-range astro call: untested, and it cannot be scored for a long time.")
            if h in ("year2","year3","years4_5"): cav.append(("True" if NODE=="true" else "Mean")+" node used; true and mean node differ by up to about 1.5 deg, which can move Rahu/Ketu ingress dates.")
            top = sorted(tally.items(),key=lambda kv:-abs(kv[1]))[:5]
            hres["calls"][name] = {"bias":label,"score":round(net,2),"positive":round(pp,2),"negative":round(npart,2),
                "rulers":w,"eclipse_hits":hit,"top_factors":[[k,round(v/n,2)] for k,v in top],
                "factor_cats":{k:round(v/n,3) for k,v in cats.items()},
                "next_trigger":nxt,"events_in_window":len(in_window),"caveats":cav}
        res["horizons"][h] = hres
    p0 = pos_on(d1)
    res["snapshot"] = {k:{"sign":SIGNS[v["sign"]],"deg":round(v["lon"]%30,2),"retro":v["speed"]<0 and k not in ("Rahu","Ketu"),
                          "combust":is_combust(k,p0),"score":round(planet_score(k,p0)[0],2)} for k,v in p0.items()}
    return res

if __name__ == "__main__":
    asof = dt.date.fromisoformat(sys.argv[1]); out = sys.argv[2]
    json.dump(run(asof), open(out,"w"), indent=1, default=str); print("wrote", out)
