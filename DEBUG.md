# Dalal Panchang: when a refresh doesn't run

The page refreshes on GitHub at 8:20 PM IST, Monday to Friday, with a second try at 10:00 PM IST.
The header of the page shows the newest NSE close it holds ("data to ...").

## Run it by hand
1. Open https://github.com/pattammadhukiran/fa-desk/actions/workflows/daily.yml (or press **Refresh now on GitHub** on the Overview tab).
2. Sign in as the repo owner and press **Run workflow**.
3. Leave the date blank for today. For a missed day, type it as YYYY-MM-DD.
4. The run takes about 5 to 10 minutes. The GitHub page updates a minute or two after it turns green.

## Find out why a run failed
1. Open the **Actions** tab and click the run with the red mark.
2. Open the **refresh** job and the step with the red mark (usually "Run the desk").
3. The last lines of the log say what stopped. Each step of the desk prints a line starting with "+", so the last "+" line is the step that failed.

## What the messages mean
| What you see | Meaning | What to do |
|---|---|---|
| Yellow warning "NSE file not published yet" | NSE hadn't posted the day's file. Not a failure. | Nothing. The 10:00 PM try picks it up. If both tries miss, run it by hand next morning with that date. |
| "weekend, nothing to do" or an NSE holiday line | No trading that day. | Nothing. |
| "already done for <date>" | That day's data is already on the page. | Nothing. |
| FAILED, NSE download blocked or failed | NSE didn't answer. | Run **Check NSE download (no commit)** to test the download alone, then rerun the refresh. |
| FAILED at <script> | One step of the desk stopped. | Open the log at that step; the error is in the last lines. |
| FAILED, site data date is X, expected Y | The page built but with an old date. | Rerun with the date; if it repeats, the NSE file for that day is missing. |

## Where the record is
- `changelog.txt` gets a DAILY line for every run: done (with label changes), holiday, missing NSE file, or FAILED with the step.
- A failed run never overwrites the last good page.
- `site/site.json` holds `data_date`, the newest NSE close used.

## Market tab (v0.9, the Dariya features) and how to undo it
The Market tab is built by `scripts/fetch_market.py` (NSE F&O bhavcopy, participant-wise OI, FII/DII report, Nifty 500)
and `scripts/market.py` (regime score, breadth, scanner inputs, options). It never feeds the astro calls. If either step
fails, the run carries on, the changelog says "market tab not rebuilt today", and the last Market tab is kept.

Three ways back, from lightest to fullest:
1. **Hide the Market tab only.** In the repo, add an empty file `config/market_off` (Add file > Create new file, commit to main).
   The next run skips the Market steps and the page is built as before. Delete the file to bring it back.
2. **Look at the old page.** The v0.8b page as it was before this change is kept at `backup/index-v0.8b.html`
   (on the site: https://pattammadhukiran.github.io/fa-desk/backup/index-v0.8b.html).
3. **Restore the code.** Branch `backup-v0.8b` holds the whole repo as it was before the change (commit 8f185b8).
   To restore the scripts but keep every day's data and journal since, run from a clone:
   `git checkout backup-v0.8b -- scripts .github/workflows/daily.yml && git rm -r --cached -q scripts/fetch_market.py scripts/market.py scripts/render_market.py; git commit -m "Restore v0.8b scripts" && git push`
   or ask Claude in Dalal Panchang to do it.

## OI monitor (v1.4)
- Hide it: add an empty file `config/oi_monitor_off`. The Options sub-tab then shows only the option chain as before.
- Restore the code before v1.4: branch `backup-v1.3` holds the repo as it was (`git checkout backup-v1.3 -- scripts && git rm --cached -q scripts/oi_monitor.py && git commit -m "Restore v1.3 scripts" && git push`).
- Stocks missing on the page: look for `F&O` lines in the run log; a day whose NSE file failed is left out, never zero.
- Thresholds: config/oi_monitor.json.
- Outlook (v1.5): rules in config/oi_monitor.json > outlook; code in scripts/oi_outlook.py. If it fails, the OI monitor still writes and the page says the outlook was not worked out. Code before v1.5: branch `backup-v1.4`.
