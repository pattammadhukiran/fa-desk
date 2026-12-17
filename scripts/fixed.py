"""
Dalal Panchang - fixed.py v0.7 (2026-12-16). When each horizon's call is fixed, approved by Madhu on 16 Dec 2026.
  tomorrow                       : every trading day's close (as before)
  week                           : close of the week's last trading day (usually Friday)  -> next Mon-Fri week
  month                          : close of the month's last trading day                 -> next calendar month
  12m, year2, year3, years4_5    : close of December's last trading day                  -> next calendar years
v0.8: the first calls for the next calendar periods were fixed on 16 Dec 2026 (no interim calls).\nBetween those dates the stored call (data/frozen.json) is shown unchanged. Nothing here changes how a call is scored.
"""
import os, json, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
FIXED_H = ["thisweek", "week", "thismonth", "month", "thisyear", "12m", "year2", "year3", "years4_5"]
RULE = {"thisweek": "fixed after the last trading day of the week before; kept until this week closes",
        "thismonth": "fixed after the last trading day of the month before; kept until this month closes",
        "thisyear": "fixed after the last trading day of the year before; kept until this year closes",
        "week": "fixed after the last trading day of each week", "month": "fixed after the last trading day of each month",
        "12m": "fixed after the last trading day of each year", "year2": "fixed after the last trading day of each year",
        "year3": "fixed after the last trading day of each year", "years4_5": "fixed after the last trading day of each year"}
START = "2026-12-16"   # first run under fixed dates; earlier week/month/12m journal records were rolling windows

def _hol():
    f = P("config", "holidays.json")
    return set(json.load(open(f))["holidays"]) if os.path.exists(f) else set()

def next_trading(d):
    hol = _hol(); d += dt.timedelta(days=1)
    while d.weekday() >= 5 or d.isoformat() in hol: d += dt.timedelta(days=1)
    return d

def due(h, run):
    """True when the trading day `run` is the day horizon h is fixed."""
    if isinstance(run, str): run = dt.date.fromisoformat(run)
    n = next_trading(run)
    if h == "tomorrow": return True
    if kind(h) == "week": return n.isocalendar()[:2] != run.isocalendar()[:2]
    if kind(h) == "month": return (n.year, n.month) != (run.year, run.month)
    return n.year != run.year

def kind(h):
    return "week" if h in ("week", "thisweek") else ("month" if h in ("month", "thismonth") else "year")

def load():
    f = P("data", "frozen.json")
    return json.load(open(f)) if os.path.exists(f) else {}

def save(fr):
    json.dump(fr, open(P("data", "frozen.json"), "w"), indent=0, default=str)

def next_dates(run):
    """Next fixing date for each kind after the trading day `run`."""
    if isinstance(run, str): run = dt.date.fromisoformat(run)
    out = {}; d = next_trading(run)
    for _ in range(400):
        for h in ("week", "month", "12m"):
            k = kind(h)
            if k not in out and due(h, d): out[k] = d.isoformat()
        if len(out) == 3: break
        d = next_trading(d)
    return out
