"""
Financial Astrology Desk - price/volume confirmation v0.2 (2026-12-16)
Indicator maths and the price score P per horizon are copied unchanged from price_engine.py v0.1.
v0.2 additions (changelog.txt): turnover vs its 20-day average (evidence + caveat only, no weight),
period returns and 52-week high/low computed from stored NSE history with the same base-date rule
as get_index_performance, swing anchors for Gann dates.
"""
import csv, math, os, datetime as dt

def load(path):
    rows = []
    for r in csv.DictReader(open(path)):
        f = lambda k: float(r[k]) if r.get(k) not in ("", None, "None") else math.nan
        rows.append({"date": r["date"], "close": f("close"), "high": f("high"), "low": f("low"),
                     "vol": f("volume") if f("volume") > 0 else math.nan, "turn": f("turnover_cr"), "pe": f("pe"), "pct": f("pct_change")})
    rows.sort(key=lambda x: x["date"]); return rows

def sma(x,n):
    o=[math.nan]*len(x)
    for i in range(n-1,len(x)): o[i]=sum(x[i-n+1:i+1])/n
    return o
def ema(x,n):
    o=[math.nan]*len(x);k=2/(n+1);p=None
    for i,v in enumerate(x):
        if math.isnan(v): continue
        p=v if p is None else p+k*(v-p); o[i]=p
    return o
def wma(x,n):
    o=[math.nan]*len(x);w=list(range(1,n+1));s=sum(w)
    for i in range(n-1,len(x)):
        seg=x[i-n+1:i+1]
        if any(math.isnan(v) for v in seg): continue
        o[i]=sum(a*b for a,b in zip(seg,w))/s
    return o
def rsi(c,n):
    o=[math.nan]*len(c);g=l=0.0
    for i in range(1,len(c)):
        ch=c[i]-c[i-1];gg,ll=max(ch,0),max(-ch,0)
        if i<=n:
            g+=gg;l+=ll
            if i==n: g/=n;l/=n;o[i]=100-100/(1+g/l) if l else 100
        else:
            g=(g*(n-1)+gg)/n;l=(l*(n-1)+ll)/n;o[i]=100-100/(1+g/l) if l else 100
    return o
def trl(c):
    r=rsi(c,45);e=ema(r,15);w=wma(r,105)
    return [a-b-50 if not(math.isnan(a) or math.isnan(b)) else math.nan for a,b in zip(e,w)]
def updown_vol(c,v,n):
    up=dn=0.0
    for i in range(len(c)-n,len(c)):
        if math.isnan(v[i]): continue
        if c[i]>c[i-1]: up+=v[i]
        elif c[i]<c[i-1]: dn+=v[i]
    return up/dn if dn else math.inf
def ret(c,n): return c[-1]/c[-1-n]-1
def sgn(x,b=0.0): return 1 if x>b else (-1 if x<-b else 0)
def nz(x): return None if x is None or (isinstance(x,float) and (math.isnan(x) or math.isinf(x))) else round(x,4)

def minus_months(d, m):
    y, mo = d.year, d.month - m
    while mo <= 0: mo += 12; y -= 1
    day = min(d.day, [31,29 if y%4==0 and (y%100 or y%400==0) else 28,31,30,31,30,31,31,30,31,30,31][mo-1])
    return dt.date(y, mo, day)

def period_returns(rows):
    """Same rule as get_index_performance: base = last trading day on or before the period start."""
    last = dt.date.fromisoformat(rows[-1]["date"]); c = rows[-1]["close"]; first = rows[0]["date"]
    starts = {"1W": last - dt.timedelta(days=7), "1M": minus_months(last,1), "3M": minus_months(last,3),
              "6M": minus_months(last,6), "1Y": minus_months(last,12), "2Y": minus_months(last,24)}
    out = {"1D": nz(rows[-1]["pct"])}
    for k, s in starts.items():
        cand = [r for r in rows if r["date"] <= s.isoformat()]
        # only valid if the stored history actually covers the base date (no gap before it)
        if not cand or s.isoformat() < first or (dt.date.fromisoformat(s.isoformat()) - dt.date.fromisoformat(cand[-1]["date"])).days > 5:
            out[k] = None; continue
        out[k] = round((c / cand[-1]["close"] - 1) * 100, 2)
        out[k + "_base"] = cand[-1]["date"]
    win = [r for r in rows if r["date"] >= minus_months(last,12).isoformat()]
    hi = max(win, key=lambda r: r["high"] if not math.isnan(r["high"]) else r["close"])
    lo = min(win, key=lambda r: r["low"] if not math.isnan(r["low"]) else r["close"])
    hv = hi["high"] if not math.isnan(hi["high"]) else hi["close"]; lv = lo["low"] if not math.isnan(lo["low"]) else lo["close"]
    out.update({"hi52":hv,"hi52_date":hi["date"],"lo52":lv,"lo52_date":lo["date"],
                "pct_below_hi":round((c/hv-1)*100,2),"pct_above_lo":round((c/lv-1)*100,2)})
    return out

def analyse(rows, bench):
    dates=[r["date"] for r in rows];close=[r["close"] for r in rows];vol=[r["vol"] for r in rows]
    bm=dict(bench);bc=[bm.get(d,math.nan) for d in dates]
    t=trl(close);m20,m50,m200=sma(close,20),sma(close,50),sma(close,200);c=close[-1]
    def rs(n):
        if len(close)<=n or math.isnan(bc[-1]) or math.isnan(bc[-1-n]): return 0.0
        return ret(close,n)-(bc[-1]/bc[-1-n]-1)
    def vp(n):
        r=updown_vol(close,vol,n); return (0.5 if r>1.2 else (-0.5 if r<1/1.2 else 0.0)),r
    turn=[r["turn"] for r in rows]
    prev20=[x for x in turn[-21:-1] if not math.isnan(x)]
    tratio = turn[-1]/(sum(prev20)/len(prev20)) if prev20 and not math.isnan(turn[-1]) else math.nan
    out={"asof":dates[-1],"close":c,"pe":nz(rows[-1]["pe"]),"turnover_cr":nz(turn[-1]),"turnover_20d_avg":nz(sum(prev20)/len(prev20) if prev20 else math.nan),
         "turnover_ratio":nz(tratio),"ma20":nz(m20[-1]),"ma50":nz(m50[-1]),"ma200":nz(m200[-1]),"trl":nz(t[-1]),
         "trl_dir_1":sgn(t[-1]-t[-2]),"trl_dir_5":sgn(t[-1]-t[-6]),"trl_dir_20":sgn(t[-1]-t[-21]),"bars":len(close),
         "perf":period_returns(rows)}
    H={}
    a,r=vp(5);H["day"]=([("close vs 20DMA",sgn(c-m20[-1])),("TRL 1-bar",out["trl_dir_1"]),("up/down vol 5d",a),("RS 5d",0.5*sgn(rs(5),0.002))],r,rs(5))
    a,r=vp(10);H["week"]=([("close vs 20DMA",sgn(c-m20[-1])),("TRL 5-bar",out["trl_dir_5"]),("up/down vol 10d",a),("RS 10d",0.5*sgn(rs(10),0.005))],r,rs(10))
    a,r=vp(20);H["month"]=([("close vs 50DMA",sgn(c-m50[-1])),("TRL 20-bar",out["trl_dir_20"]),("50DMA slope",0.5*sgn(m50[-1]-m50[-11])),("up/down vol 20d",a),("RS 1m",0.5*sgn(rs(21),0.01))],r,rs(21))
    a,r=vp(63)
    ok200 = not math.isnan(m200[-1]) and not math.isnan(m200[-21])
    comp=[("close vs 200DMA",sgn(c-m200[-1]) if ok200 else 0),("200DMA slope",sgn(m200[-1]-m200[-21]) if ok200 else 0),("RS 6m",0.5*sgn(rs(126),0.02)),("up/down vol 3m",a)]
    H["year"]=(comp,r,rs(126))
    out["horizons"]={}
    for h,(comp,ud,rsv) in H.items():
        P=sum(v for _,v in comp)
        out["horizons"][h]={"P":P,"state":"up" if P>=1 else ("down" if P<=-1 else "mixed"),
                            "components":[[k,v] for k,v in comp],"updown_vol":nz(ud),"rs":nz(rsv)}
    if not ok200: out["horizons"]["year"]["note"]="200DMA needs 220 bars; history too short, those parts count 0"
    return out

def swings(rows):
    """Gann anchors: 12-month closing high and low (dates)."""
    last=dt.date.fromisoformat(rows[-1]["date"]);win=[r for r in rows if r["date"]>=minus_months(last,12).isoformat()]
    hi=max(win,key=lambda r:r["close"]);lo=min(win,key=lambda r:r["close"])
    return [{"kind":"12m closing high","date":hi["date"],"close":hi["close"]},{"kind":"12m closing low","date":lo["date"],"close":lo["close"]}]
