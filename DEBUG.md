# DaamDasha: when a refresh doesn't run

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
