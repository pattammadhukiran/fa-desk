# /analyze - Dalal Panchang deep analysis (First Principles Analysis)

Run this in your own Claude Code session inside the fa-desk repo. The website never calls an AI service; this command
is the only place deep analysis happens. Argument: a headline link from the News tab, or a topic in plain words.

## Steps
1. Read `data/news/latest.json` and pick the headlines about the topic (match on title, sectors and themes).
2. Open the original articles yourself and confirm what they report. Use official sources for numbers wherever possible
   (RBI, SEBI, PIB, the Fed, FRED). NSE's official MCP servers may be used here only to quote the few figures a Fact
   needs; do not store NSE data from them.
3. Write `data/analysis/YYYY-MM-DD-short-slug.json` in this shape:
```json
{
  "id": "2026-12-17-short-slug",
  "title": "Plain title of the event",
  "event_date": "2026-12-17",
  "analysed": "2026-12-17 21:30",
  "analyst": "Claude Code /analyze, run by Madhu",
  "summary": "Two or three plain sentences.",
  "facts": [{"text": "A reported number or a thing true by structure.", "source": "https://..."}],
  "speculations": [{"text": "Reasoning or opinion.", "who": "Who holds it", "why_wrong": "Why it could be wrong"}],
  "no_idea": ["What could not be confirmed, or has not happened yet."],
  "impact": [{"market": "India", "sector": "Bank", "bias": "Positive", "mechanism": "How it would pass through", "horizon": "weeks"}],
  "scenarios": [{"name": "Base", "if": "condition", "then": "likely effect"}],
  "watch": ["Data release or level to watch, with its date"],
  "related_headlines": ["https://link-from-latest.json"]
}
```
   `bias` is one of Positive, Negative, Mixed, Unclear. Sector names follow config/news_map.json.
4. Run `python scripts/analysis_check.py data/analysis/<file>.json`. Fix every FAIL. A Fact without a source URL is not a
   Fact: move it to Speculations or No idea. Never move a speculation into Facts.
5. Commit the file and push. The next daily or Saturday run (or Refresh now) puts it on the News tab.

## Never
- Buy or sell orders, position sizes, price targets or stop-losses. Output is bias, scenarios, mechanisms and what to watch.
- Invented numbers, tickers or URLs. If you could not confirm it, it goes under No idea.
- Full article text. Quote at most a short phrase and link the source.

Research signals for study only, not investment advice.
