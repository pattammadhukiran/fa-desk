"""
Dalal Panchang - analysis_check.py v1.2 (2026-12-17). Checks the FPA write-ups in data/analysis/*.json that Madhu's own
Claude Code /analyze session saves (see .claude/commands/analyze.md). The page shows only files that pass.
FPA rules (from the Dandaneeti CLAUDE.md): every Fact has a source URL; Speculations say who holds them and why they could
be wrong; No idea lists what could not be confirmed or has not happened. No buy/sell orders, sizes or price targets.
Usage: python scripts/analysis_check.py [file ...]   (no files: checks every file in data/analysis)
"""
import sys, os, json, re, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIAS = {"Positive", "Negative", "Mixed", "Unclear"}
BANNED = re.compile(r"\b(buy|sell|accumulate|add)\s+(the\s+|more\s+)?(stock|stocks|shares|index|nifty|bank nifty|sector|on dips|calls?|puts?|futures)\b"
                    r"|\bgo (long|short)\b|\b(target price|price target|stop[- ]loss|position siz\w+|book profits?)\b", re.I)

def check(a):
    err = []
    for k in ("id", "title", "event_date", "analysed", "facts", "speculations", "no_idea", "impact", "watch"):
        if k not in a: err.append(f"missing field {k}")
    for i, f in enumerate(a.get("facts", [])):
        if not str(f.get("source", "")).startswith(("http://", "https://")): err.append(f"fact {i + 1} has no source URL, so it is not a fact")
        if not f.get("text"): err.append(f"fact {i + 1} is empty")
    for i, s in enumerate(a.get("speculations", [])):
        for k in ("text", "who", "why_wrong"):
            if not s.get(k): err.append(f"speculation {i + 1} is missing {k}")
    for i, m in enumerate(a.get("impact", [])):
        if m.get("bias") not in BIAS: err.append(f"impact {i + 1}: bias must be one of {sorted(BIAS)}")
        if not m.get("mechanism"): err.append(f"impact {i + 1} has no mechanism")
    text = json.dumps({k: v for k, v in a.items() if k not in ("facts",)}, ensure_ascii=False)
    m = BANNED.search(text)
    if m: err.append(f'trade instruction wording found ("{m.group(0)}"): output is bias, scenarios and what to watch only')
    return err

def load_valid():
    good, bad = [], []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "analysis", "*.json"))):
        try: a = json.load(open(f)); e = check(a)
        except Exception as x: a, e = {}, [f"not valid JSON: {x}"]
        (bad if e else good).append((os.path.basename(f), a, e))
    return good, bad

if __name__ == "__main__":
    files = sys.argv[1:] or sorted(glob.glob(os.path.join(ROOT, "data", "analysis", "*.json")))
    rc = 0
    for f in files:
        try: e = check(json.load(open(f)))
        except Exception as x: e = [f"not valid JSON: {x}"]
        print(("OK   " if not e else "FAIL ") + os.path.basename(f)); [print("   - " + x) for x in e]; rc |= bool(e)
    sys.exit(rc)
