"""
Dalal Panchang - daily.py v0.6 (2026-12-16), v0.9.2 early-run date rule (2026-12-17). One command for the whole end-of-day run, used by GitHub Actions
(.github/workflows/daily.yml) so the desk runs on its own, without Claude.
Steps: trading-day check -> fetch_nse.py (official NSE end-of-day files) -> engine.py -> extras.py ->
eventstudy.py (Fridays) -> build.py -> levels.py -> render.py -> checks -> index.html at the repo root -> changelog.
Scoring is untouched: this file only calls the existing scripts in order.
Exit codes: 0 done or nothing to do, 3 NSE file not published yet (the workflow retries later), 1 failure.
Usage: python scripts/daily.py [YYYY-MM-DD]
"""
import sys, os, json, glob, shutil, subprocess, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
PY = sys.executable

def run(*args):
    print("+", " ".join(args), flush=True)
    return subprocess.run([PY, *args], cwd=ROOT).returncode

def log(text):
    with open(P("changelog.txt"), "a") as fh: fh.write("\n" + text.rstrip() + "\n")

def main():
    hol = json.load(open(P("config", "holidays.json"))).get("holidays", {})
    if len(sys.argv) > 1 and sys.argv[1]:
        today = sys.argv[1]
    else:
        # v0.9.2: no date given. Before 6 PM IST today's NSE file can't exist yet (GitHub sometimes runs the evening
        # schedule hours late), so use the last trading day before today. If that day is done, the run exits quietly.
        now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)
        d0 = now.date()
        if now.hour < 18:
            d0 -= dt.timedelta(days=1)
            while d0.weekday() >= 5 or d0.isoformat() in hol: d0 -= dt.timedelta(days=1)
        today = d0.isoformat()
    d = dt.date.fromisoformat(today)
    if os.environ.get("CAL_ONLY") == "1":
        # v1.1: weekend refresh. Rebuild only the 3-month planet calendar (anchored on the IST clock) and the page; no NSE data needed.
        if run("scripts/news.py") != 0: log("NEWS: weekend news collection failed; the page keeps the last headlines.")   # v1.2
        if run("scripts/calendar3m.py") != 0 or run("scripts/render.py") != 0:
            log("CALENDAR: weekend refresh FAILED. Page keeps the last good calendar."); return 1
        shutil.copy(P("site", "index.html"), P("index.html")); print("weekend calendar refresh done"); return 0
    if d.weekday() >= 5: print("weekend, nothing to do"); return 0
    if today in hol:
        if f"DAILY {today}" not in open(P("changelog.txt")).read(): log(f"DAILY {today}: NSE holiday ({hol[today] if isinstance(hol, dict) else ''}), no run.")
        return 0
    try:
        if os.environ.get("FORCE") != "1" and json.load(open(P("site", "site.json")))["meta"].get("data_date") == today and os.path.exists(P("journal", "calls", today + ".json")):
            print("already done for", today); return 0
    except Exception: pass
    rc = run("scripts/fetch_nse.py", today)
    if rc == 2: return 0
    if rc == 3:
        print("NSE file not published yet")
        if os.environ.get("LAST_TRY") == "1": log(f"DAILY {today}: no NSE end-of-day file by the last try (holiday or late publish). Page keeps the last close.")
        return 3
    if rc != 0:
        log(f"DAILY {today}: FAILED, NSE download blocked or failed (exit {rc}). Page keeps the last good run."); return 1
    vf = P("data", "vix", "india_vix.csv")
    if not os.path.exists(vf) or sum(1 for _ in open(vf)) < 200:
        run("scripts/fetch_nse.py", today, "--backfill-vix")
    notes = []
    cf = P("config", "constituents.json")
    age = (d - dt.date.fromisoformat(json.load(open(cf)).get("_date", "2000-01-01"))).days if os.path.exists(cf) else 999
    if os.path.exists(cf) and "Nifty 500" not in json.load(open(cf)).get("broad", {}): age = 999  # v1.0: fetch the Nifty 500 list once
    if age > 30 and run("scripts/constituents.py") != 0: notes.append("constituent lists could not be refreshed; the last good copy is kept")
    if os.path.exists(cf):
        if run("scripts/stockdata.py", today) != 0: notes.append("stock board not updated today (NSE equity file unavailable); the last board is kept")
    if not os.path.exists(P("config", "market_off")):   # v0.9 Market tab; create config/market_off to switch it off
        if run("scripts/fetch_market.py", today) != 0: notes.append("market tab sources (F&O, participant OI, FII/DII) not fully updated")
        if run("scripts/market.py", today) != 0: notes.append("market tab not rebuilt today; the last one is kept")
        if not os.path.exists(P("config", "oi_monitor_off")) and run("scripts/oi_monitor.py", today) != 0: notes.append("OI monitor not rebuilt today; the last one is kept")  # v1.4
    if run("scripts/news.py") != 0: notes.append("news and macro data not collected today; the last headlines are kept")  # v1.2 Dandaneeti
    if run("scripts/calendar3m.py") != 0: notes.append("3-month planet calendar not rebuilt today; the last one is kept")  # v1.0
    steps = [("scripts/engine.py", today, "data/astro.json"), ("scripts/extras.py", today, "data/extras.json")]
    if d.weekday() == 4: steps.append(("scripts/eventstudy.py", "data/eventstudy.json"))
    steps += [("scripts/build.py", today, "--expected", today), ("scripts/levels.py", today), ("scripts/render.py",)]
    for s in steps:
        if run(*s) != 0:
            log(f"DAILY {today}: FAILED at {s[0]}. Page keeps the last good run."); return 1
    site = json.load(open(P("site", "site.json")))
    dd = site["meta"].get("data_date")
    if dd != today:
        log(f"DAILY {today}: FAILED, site data date is {dd}, expected {today}. Page keeps the last good run."); return 1
    shutil.copy(P("site", "index.html"), P("index.html"))
    raw = json.load(open(P("raw", "daily", today + ".json")))
    lines = [f"DAILY {today} (data to {dd}) - GitHub run, prices from NSE end-of-day files"]
    items = (site.get("changes") or {}).get("items", [])
    for c in items:
        lines.append(f"- {c['name']}, {c['h']}, {'Astro only' if c['col'] == 'astro' else 'Astro + price'}: {c['old']} -> {c['new']}")
    if not items: lines.append("- No label changes.")
    if raw.get("missing"): lines.append("- Missing from today's NSE file (left blank): " + ", ".join(raw["missing"]))
    for x in notes: lines.append("- " + x[0].upper() + x[1:] + ".")
    if not raw.get("breadth"): lines.append("- Breadth unavailable today (left blank).")
    if not (raw.get("vix") or {}).get("close"): lines.append("- India VIX unavailable today (left blank).")
    log("\n".join(lines))
    print("\n".join(lines))
    return 0

if __name__ == "__main__": sys.exit(main())
