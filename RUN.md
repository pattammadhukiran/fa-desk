# Dalal Panchang - daily run (v0.6, updated 2026-12-16)
From v0.6 the calculation runs on GitHub by itself (.github/workflows/daily.yml -> scripts/daily.py) in repo
pattammadhukiran/fa-desk, Monday to Friday 20:20 IST, retry 22:00 IST, prices from NSE's official end-of-day files.
The Claude routine below only mirrors the result. If it stops, the GitHub page keeps updating.

## Claude routine (Mon-Fri, 22:15 IST or later). Unattended: no yes counts.
1. add_repo(pattammadhukiran/fa-desk, access push); clone --depth 1 to /home/claude/fa-desk, or git pull if present.
2. Let TODAY = today's date in IST. If TODAY is a weekend or in config/holidays.json, post one line and stop.
3. Check: python3 -c "import json;print(json.load(open('site/site.json'))['meta']['data_date'])" in the clone.
   If it is not TODAY: read the last DAILY entry in changelog.txt and the latest workflow run
   (gh api repos/pattammadhukiran/fa-desk/actions/runs?per_page=1), post one line saying the GitHub run did not
   finish and why, and stop. Never compute or fill in figures yourself.
4. Copy the clone's index.html to /home/user/fa-site/index.html; get_artifact(1e6625ad-455f-4c02-83cb-37ff30a4b38c)
   for the version; publish_files(slug, base_version, files=[{as:"index.html", path:"/home/user/fa-site/index.html"}],
   label "Daily TODAY").
5. Post site/brief.txt from the clone as the daily brief, with the page link
   https://claude.ai/artifact/4kinMieBEYhf7dRAcwMxF5 and one line saying it is research for paper trading.
6. Copy the clone's data/, journal/, site/site.json and changelog.txt back to /mnt/project-files/fa-desk so the
   folder stays in step. Do not edit any script or scoring rule.

## Older manual run (v0.5, kept for reference; use only if Madhu asks to run the desk inside Claude)
# Financial Astrology Desk - daily run (v0.4, updated 2026-12-16)
Schedule: Monday to Friday, 20:20 IST. Unattended run: nobody answers questions, no yes counts.
Folder: /mnt/project-files/fa-desk (scripts/, data/, raw/, journal/, site/, config/, changelog.txt).
Outputs: Claude page "Sector bias table", artifact slug 1e6625ad-455f-4c02-83cb-37ff30a4b38c (same link every day),
and GitHub Pages copy in repo pattammadhukiran/fa-desk (https://pattammadhukiran.github.io/fa-desk/).
Everything here is research for paper trading. Never call a signal a trade recommendation.

## Hard rules
- Every price figure comes from the NSE India connector (Nseindia_MCP). Never estimate or fill a gap; leave it blank.
- Never edit scoring in scripts/engine.py (constants, planet_score, SECTORS/THEMES weights, classify), price.py
  thresholds, or combine() in build.py. If something looks wrong, say so in the brief as a question for Madhu.
- If any step from 3 to 6 fails: publish nothing, keep the last good page, append a changelog entry saying what
  failed, and post a short message saying what failed.
- Let TODAY = today's date in IST (YYYY-MM-DD).

## Steps
1. Setup: python3 -m venv /home/user/venv && /home/user/venv/bin/pip install -q -U pip setuptools wheel pyswisseph
   (PY = /home/user/venv/bin/python).
2. Trading-day check:
   - If TODAY is in config/holidays.json "holidays": changelog line "TODAY NSE holiday, no run", post one line, stop.
   - Call get_cache_status. If TODAY's EOD is not in the cache yet, wait 20 minutes and check once more. Still missing:
     changelog line "no NSE data for TODAY (holiday or late publish)", post one line saying the page keeps
     the last close, stop.
   - Holiday list upkeep: if config/holidays.json has no entries for next calendar year and TODAY is after 1 Dec,
     web-search "NSE trading holidays <next year> circular" and read only official PDFs on nsearchives.nseindia.com.
     If the official equity list is found, add its weekday holidays (date: occasion exactly as written) and its
     circular number to "sources", and note it in the changelog. Never use third-party holiday lists.
3. Pull data (connector only):
   - For Nifty 50 and every index that has a file in data/ (file name = index name lowercased, non-alphanumerics
     replaced by _; e.g. nifty_oil_gas.csv = "Nifty Oil & Gas", nifty_healthcare_index.csv = "Nifty Healthcare Index",
     nifty_50.csv = "Nifty 50"): call get_index_history(index, months=12). Large outputs are saved automatically to
     /tmp/claude-tool-results/<session>/toolu_*.json; copy each saved file into raw/hist/TODAY/. If an output came
     back inline instead of saved, call it again with months=13 so it is saved.
     Then run: python3 scripts/ingest.py raw/hist/TODAY   (merges by date into data/*.csv).
   - get_market_breadth(TODAY) and get_index_history("India VIX", months=12): write raw/daily/TODAY.json with the
     same keys as raw/daily/2026-12-15.json (date, breadth{source,total_stocks,advances,declines,unchanged,ad_ratio},
     vix{source,close,pct_change,high_52w,low_52w}), values copied exactly from the outputs.
4. Compute:
   PY scripts/engine.py TODAY data/astro.json
   PY scripts/extras.py TODAY data/extras.json
   On Fridays only: PY scripts/eventstudy.py data/eventstudy.json
   Stock layer (step 5) when due.
   python3 scripts/build.py TODAY --expected TODAY
   python3 scripts/levels.py TODAY      (v0.5: Nifty 50 and Bank Nifty key levels; saves journal/levels/TODAY.json,
                                         resolves closed level windows, appends level lines to site/brief.txt)
   python3 scripts/render.py
   build.py stores today's calls in journal/calls/TODAY.json and scores every call whose window has ended into
   journal/outcomes.json automatically (sectors and themes against Nifty 50; Nifty 50 on its own direction).
   Check: python3 -c "import json;print(json.load(open('site/site.json'))['meta']['data_date'])" must print TODAY.
   Spot check: get_index_performance("Nifty IT", TODAY) 1W/1M/3M/6M/1Y must equal rows["Nifty IT"].price.perf in
   site/site.json. A mismatch is a failure.
5. Stock layer, due when journal/calls has 5 or more files, on the 5th logged day and then every Friday:
   - Sectors: indices whose next-week call is Bullish or Bearish in BOTH columns (site/site.json rows[..].horizons.week
     astro == conf), at most 4, strongest astro score first.
   - Constituents: config/constituents.json {"<index>": ["SYM", ...], "_source": ..., "_date": ...}. If a sector is
     missing or the list is older than 35 days, fetch the official NSE Indices constituent CSV from niftyindices.com
     (IndexConstituent/ind_<name>list.csv) and store symbols. If that site can't be reached, skip that sector and say
     "constituent list unavailable" in the brief. Use at most 12 symbols per sector.
   - For each symbol: moving_average(sym,20), moving_average(sym,50), moving_average(sym,200),
     get_52_week_high_low(sym), get_volume_analysis(sym,20), get_corporate_actions(sym, TODAY-365, TODAY).
     Write raw/stocks/TODAY.json in the shape documented at the top of scripts/stocks.py, copying values exactly.
     review = that sector's week "to" date. Then: python3 scripts/stocks.py raw/stocks/TODAY.json data/stocks.json
     (build.py and render.py read data/stocks.json, so run them after this).
6. Publish (only if 3 to 5 succeeded):
   - Copy site/index.html to /home/user/fa-site/index.html. get_artifact(slug) for version, then
     publish_files(slug, base_version=<version>, files=[{as:"index.html", path:"/home/user/fa-site/index.html"}],
     label "Daily TODAY").
   - GitHub: add_repo(pattammadhukiran/fa-desk, access push); clone --depth 1 to /home/claude/fa-desk (or reuse);
     copy site/index.html to its root; commit "Daily refresh TODAY" (author Claude <noreply@anthropic.com>);
     git -c push.negotiate=true push origin main. If the push fails, say so in the brief; the Claude page still counts.
7. Changelog: append to changelog.txt
   "DAILY TODAY (data to <data_date>)": every label change from site/site.json "changes".items
   (index, horizon, Astro only / Astro + price, old -> new), stale or missing data, holiday-list changes,
   stock-layer status, errors. Version stays v0.4 unless scripts changed.
8. Brief: post site/brief.txt as the daily brief (it already lists top 3 both-Bullish and both-Bearish, Stay away moves,
   astro triggers and label-flip alerts within 7 days, and on Fridays the weekly journal report). Add the page link
   https://claude.ai/artifact/4kinMieBEYhf7dRAcwMxF5 and one line saying it is research for paper trading.
