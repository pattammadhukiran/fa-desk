"""
Financial Astrology Desk - stock layer v0.4 (2026-12-16). Provisional, untested rules (logged in changelog.txt).
Input: raw/stocks/<date>.json written by the daily run, values copied verbatim from NSE connector outputs:
 {"date": "...", "sectors": {"<index>": {"call": "Bullish|Bearish", "review": "YYYY-MM-DD",
   "stocks": {"SYM": {"ma20": n, "ma50": n, "ma200": n, "w52": <get_52_week_high_low JSON>,
                      "vol": <get_volume_analysis(20) JSON>, "ca": <get_corporate_actions JSON for last 365 days>}}}}}
Rules per stock (sector call Bullish; Bearish is the mirror):
 - trend: "with sector" if close > 50DMA (Bearish: close < 50DMA), else "against sector" (no entry zone).
 - entry zone: between 20DMA and close when close is above 20DMA; otherwise "wait for a close above 20DMA (x)".
 - invalidation: a daily close below the 50DMA (Bearish: above it).
 - review date: end of the sector's next-week window.
 - notes: within 5% of the 52-week high or low, last volume vs 20-day average, volume spike days,
   any single-day move over 10% in the last 5 days (checked against corporate actions), split/bonus in the last year.
Usage: python3 scripts/stocks.py raw/stocks/<date>.json data/stocks.json
"""
import json, sys

def main():
    src, out = sys.argv[1], sys.argv[2]
    d = json.load(open(src)); rows = []
    for sec, S in d["sectors"].items():
        bull = S["call"] == "Bullish"
        for sym, x in S["stocks"].items():
            w = x["w52"]; c = w["last_close"]; m20, m50, m200 = x.get("ma20"), x.get("ma50"), x.get("ma200")
            notes = []
            if m50 is None:
                rows.append({"symbol": sym, "sector": sec, "call": S["call"], "close": c, "trend": "no 50DMA", "entry": "n/a", "invalid": "n/a", "review": S["review"], "notes": ["moving averages missing"]}); continue
            withs = (c > m50) if bull else (c < m50)
            trend = ("with sector" if withs else "against sector") + (f", {'above' if c > m200 else 'below'} 200DMA" if m200 else "")
            if not withs: entry = "none (trend against the sector call)"
            elif (bull and c >= m20) or (not bull and c <= m20): entry = f"{min(m20, c):,.2f} to {max(m20, c):,.2f}"
            else: entry = f"wait for a close {'above' if bull else 'below'} 20DMA ({m20:,.2f})"
            invalid = f"daily close {'below' if bull else 'above'} 50DMA ({m50:,.2f})"
            if w.get("from_52w_high_pct") is not None and w["from_52w_high_pct"] > -5: notes.append(f'within 5% of 52-week high ({w["52w_high"]:,.2f})')
            if w.get("from_52w_low_pct") is not None and w["from_52w_low_pct"] < 5: notes.append(f'within 5% of 52-week low ({w["52w_low"]:,.2f})')
            v = x.get("vol") or {}
            if v.get("last_vs_avg_pct") is not None: notes.append(f'volume {v["last_vs_avg_pct"]:+.0f}% vs 20-day average')
            if v.get("volume_spike_days"): notes.append(f'{v["volume_spike_days"]} volume spike day(s) in 20')
            ca = (x.get("ca") or {}).get("actions", [])
            big = [r for r in v.get("recent_5_days", []) if abs(r.get("pct_change", 0)) > 10]
            for r in big:
                m = [a for a in ca if a["exDate"] == r["date"]]
                notes.append(f'{r["pct_change"]:+.1f}% on {r["date"]}' + (f' is a corporate action ({m[0]["purpose"]})' if m else " (no corporate action on that date)"))
            sb = [a for a in ca if a["actionType"] in ("SPLIT", "BONUS")]
            if sb: notes.append("split/bonus in last year: " + ", ".join(f'{a["actionType"].lower()} {a["exDate"]}' for a in sb) + "; 52-week range may be distorted")
            if (x.get("ca") or {}).get("error"): notes.append("corporate action check failed")
            rows.append({"symbol": sym, "sector": sec, "call": S["call"], "close": c, "ma20": m20, "ma50": m50, "ma200": m200, "trend": trend,
                         "entry": entry, "invalid": invalid, "review": S["review"], "notes": notes})
    rows.sort(key=lambda r: (r["sector"], r["trend"].startswith("against"), r["symbol"]))
    json.dump({"date": d["date"], "rows": rows}, open(out, "w"), indent=0); print(len(rows), "stocks")

if __name__ == "__main__": main()
