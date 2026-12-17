"""
Dalal Panchang - news.py v1.2 (2026-12-17). The Dandaneeti collector, folded into the daily GitHub run.
Collects from free, keyless sources only (config/news_sources.json): RSS feeds, GDELT's DOC API and FRED's keyless CSV.
Rules kept from Madhu's Dandaneeti CLAUDE.md:
- no paid services, no API keys; the app never calls an AI service (deep analysis is Madhu's own Claude Code /analyze);
- respect sites: robots.txt is checked before each fetch, one request at a time with a pause, a clear User-Agent;
- store only headline, link, date and a snippet of at most 300 characters; never full article text;
- be honest about data: a source that fails is marked failed (or stale, if older items are kept), never filled in;
- no NSE site scraping here (prices come from the separate NSE end-of-day files, approved earlier).
Output: data/news/YYYY-MM-DD.json (items first seen that IST day), data/news/latest.json (last keep_days days, deduped and
tagged; older day files are kept, never deleted), data/news/status.json (per-source result), data/macro.json (FRED series).
Usage: python scripts/news.py            (fetch, then rebuild latest.json)
       python scripts/news.py --rebuild  (no network; rebuild latest.json from the day files)
"""
import sys, os, json, re, time, html, datetime as dt, difflib, urllib.request, urllib.parse, urllib.robotparser, logging
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
log = logging.getLogger("news")
CFG = json.load(open(P("config", "news_sources.json")))
UA = CFG["user_agent"]; DELAY = CFG.get("delay_seconds", 1.5)
HOST_DELAY = CFG.get("host_delay_seconds", {})   # sites that ask for a slower pace, e.g. GDELT: one request per 5 s
SNIP = 300

# ---------------------------------------------------------------- fetching
_robots, _last = {}, {}
def allowed(url):
    u = urllib.parse.urlsplit(url); base = f"{u.scheme}://{u.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=15) as r: rp.parse(r.read().decode("utf-8", "replace").splitlines())
        except urllib.error.HTTPError as e:   # same reading as Python's own RobotFileParser: 401/403 = keep out, other errors = no rules
            rp.parse(["User-agent: *", "Disallow: /"] if e.code in (401, 403) else [])
        except Exception: rp.parse([])   # robots.txt unreachable: treat as no rules, the fetch itself may still fail
        _robots[base] = rp
    return _robots[base].can_fetch(UA, url)

def get(url):
    host = urllib.parse.urlsplit(url).netloc
    wait = HOST_DELAY.get(host, DELAY) - (time.time() - _last.get(host, 0))
    if wait > 0: time.sleep(wait)
    _last[host] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=25) as r: return r.read()

# ---------------------------------------------------------------- parsing
TAG = re.compile(r"<[^>]+>")
def clean(s):
    s = html.unescape(TAG.sub(" ", s or "")); s = re.sub(r"\s+", " ", s).strip()
    return s
def snippet(s):
    s = clean(s)
    return s if len(s) <= SNIP else s[:SNIP - 1].rsplit(" ", 1)[0] + "…"
def when(s):
    if not s: return None
    s = s.strip()
    for f in (lambda x: parsedate_to_datetime(x), lambda x: dt.datetime.fromisoformat(x.replace("Z", "+00:00")),
              lambda x: dt.datetime.strptime(x, "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)):
        try:
            t = f(s)
            if t.tzinfo is None: t = t.replace(tzinfo=dt.timezone.utc)
            return t.astimezone(IST).strftime("%Y-%m-%d %H:%M")
        except Exception: pass
    return None

def local(tag): return tag.rsplit("}", 1)[-1].lower()
def parse_feed(raw):
    """RSS 2.0, RSS 1.0 (RDF) and Atom. Returns [{title, link, published, snippet}]."""
    root = ET.fromstring(raw)
    out = []
    for el in root.iter():
        if local(el.tag) not in ("item", "entry"): continue
        d = {}
        for c in el:
            k = local(c.tag)
            if k == "title": d["title"] = clean(c.text)
            elif k == "link":
                href = c.get("href")
                if href and c.get("rel", "alternate") == "alternate": d["link"] = href.strip()
                elif c.text and c.text.strip(): d.setdefault("link", c.text.strip())
            elif k in ("pubdate", "published", "updated", "date") and "published" not in d: d["published"] = when(c.text)
            elif k in ("description", "summary", "content", "encoded") and "snippet" not in d: d["snippet"] = snippet(c.text)
        if d.get("title") and d.get("link", "").startswith("http"): out.append(d)
    return out

def parse_gdelt(raw):
    j = json.loads(raw.decode("utf-8", "replace") or "{}")
    return [{"title": clean(a.get("title")), "link": a.get("url"), "published": when(a.get("seendate")), "snippet": "",
             "domain": a.get("domain")} for a in j.get("articles", []) if a.get("title") and str(a.get("url", "")).startswith("http")]

def parse_fred(raw):
    rows = raw.decode("utf-8", "replace").strip().splitlines()[1:]
    pts = []
    for r in rows:
        d, _, v = r.partition(",")
        try: pts.append([d.strip(), float(v)])
        except ValueError: pass   # FRED writes "." for a missing day: skipped, never filled
    return pts

# ---------------------------------------------------------------- tagging and dedupe
MAP = json.load(open(P("config", "news_map.json")))
def _rx(words): return re.compile(r"(?<![\w&])(" + "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True)) + r")(?![\w&])", re.I)
RX_S = {k: _rx(v) for k, v in MAP["sectors"].items()}
RX_M = {k: _rx(v) for k, v in MAP["macro"].items()}
TONE = json.load(open(P("config", "news_tone.json")))
RX_POS, RX_NEG = _rx(TONE["positive"]), _rx(TONE["negative"])
NEG_BEFORE = re.compile(r"\b(not|no|never|without|fails? to|failed to|unlikely to)\b(\W+\w+){0,2}\W*$", re.I)
def tone(text):
    """Headline tone from the word list: Positive, Negative, Mixed (equal counts) or Unclear (no tone words).
    A tone word within 3 words after a negation is skipped, not flipped."""
    hits = {"pos": [], "neg": []}
    for key, rx in (("pos", RX_POS), ("neg", RX_NEG)):
        for m in rx.finditer(text):
            if NEG_BEFORE.search(text[:m.start()]): continue
            hits[key].append(m.group(0).lower())
    p, n = len(hits["pos"]), len(hits["neg"])
    b = "Positive" if p > n else "Negative" if n > p else "Mixed" if p else "Unclear"
    return b, sorted(set(hits["pos"])), sorted(set(hits["neg"]))
def tag(item):
    t = item["title"] + " " + item.get("snippet", "")
    item["sectors"] = [k for k, r in RX_S.items() if r.search(t)]
    item["themes"] = [k for k, r in RX_M.items() if r.search(t)]
    item["bias"], item["bias_pos"], item["bias_neg"] = tone(t)
    return item

def norm(t): return re.sub(r"[^a-z0-9 ]", "", t.lower()).strip()
def dedupe(items, ratio=0.9):
    """Same link, or titles at least 90% alike: keep the earliest, list the other sources on it."""
    out, seen = [], {}
    for it in sorted(items, key=lambda x: (x.get("published") or "9999", x["source"])):
        if it["link"] in seen: continue
        n = norm(it["title"]); dup = None
        for o in out[-400:]:
            if difflib.SequenceMatcher(None, n, o["_n"]).ratio() >= ratio: dup = o; break
        if dup:
            if it["source"] not in dup["also"] and it["source"] != dup["source"]: dup["also"].append(it["source"])
            seen[it["link"]] = 1; continue
        it = {**it, "_n": n, "also": list(it.get("also", []))}; out.append(it); seen[it["link"]] = 1
    for o in out: o.pop("_n", None)
    return out

# ---------------------------------------------------------------- run
def fetch_all(now):
    status, items = [], []
    today = now.strftime("%Y-%m-%d %H:%M")
    def one(sid, name, url, parse, kind, region):
        st = {"id": sid, "name": name, "kind": kind, "region": region, "checked": today, "ok": False, "items": 0, "error": ""}
        try:
            if not allowed(url): st["error"] = "robots.txt does not allow this address"; status.append(st); return
            got = parse(get(url))
            for g in got: items.append({**g, "source": name, "source_id": sid, "kind": kind, "region": region})
            st.update(ok=True, items=len(got))
        except Exception as e: st["error"] = f"{type(e).__name__}: {str(e)[:120]}"
        status.append(st); log.info("%s: %s", sid, "ok %d" % st["items"] if st["ok"] else st["error"])
    for s in CFG["rss"]: one(s["id"], s["name"], s["url"], parse_feed, s["kind"], s["region"])
    # GDELT pause (v1.2.1, Madhu's yes on 17 Dec 2026): if every GDELT query is refused with HTTP 429 in one run,
    # GDELT is paused from then on. To try it again, delete data/news/gdelt_paused.json.
    pause = P("data", "news", "gdelt_paused.json")
    if os.path.exists(pause):
        why = json.load(open(pause))
        for g in CFG["gdelt"]:
            status.append({"id": g["id"], "name": g["name"], "kind": "gdelt", "region": "Global", "checked": today, "ok": False, "items": 0,
                           "error": "paused since %s: GDELT refused every query (HTTP 429)" % why.get("since", "?")})
    else:
        for g in CFG["gdelt"]:
            q = urllib.parse.urlencode({"query": g["query"], "mode": "artlist", "format": "json", "maxrecords": 50, "timespan": "1d", "sort": "datedesc"})
            one(g["id"], g["name"], "https://api.gdeltproject.org/api/v2/doc/doc?" + q, parse_gdelt, "gdelt", "Global")
        gd = [x for x in status if x["kind"] == "gdelt"]
        if gd and all("429" in x["error"] for x in gd):
            json.dump({"since": today, "reason": "every GDELT query refused with HTTP 429 in one run"}, open(pause, "w"), indent=1)
            log.info("gdelt: all queries refused, pausing GDELT (delete data/news/gdelt_paused.json to retry)")
    macro = {"checked": today, "series": []}
    for f in CFG["fred"]:
        url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + f["id"]
        st = {"id": "fred_" + f["id"], "name": "FRED " + f["id"], "kind": "fred", "region": "Global", "checked": today, "ok": False, "items": 0, "error": ""}
        try:
            if not allowed(url): raise RuntimeError("robots.txt does not allow this address")
            pts = parse_fred(get(url))[-400:]
            st.update(ok=bool(pts), items=len(pts), error="" if pts else "no observations in file")
            macro["series"].append({**f, "points": pts})
        except Exception as e:
            st["error"] = f"{type(e).__name__}: {str(e)[:120]}"; macro["series"].append({**f, "points": None})
        status.append(st)
    return status, items, macro

def rebuild(now):
    keep = CFG.get("keep_days", 14); lo = (now - dt.timedelta(days=keep)).strftime("%Y-%m-%d")
    allit = []
    for fn in sorted(os.listdir(P("data", "news"))):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", fn): continue
        if fn[:10] < lo: continue   # older day files stay on disk for later study; only the page window is limited
        allit += json.load(open(P("data", "news", fn)))
    allit = [tag(dict(i)) for i in allit]
    out = dedupe(allit)
    out.sort(key=lambda x: x.get("published") or x.get("first_seen") or "", reverse=True)
    json.dump({"built": now.strftime("%Y-%m-%d %H:%M"), "keep_days": keep, "count": len(out), "items": out},
              open(P("data", "news", "latest.json"), "w"), indent=0, ensure_ascii=False)
    return out

def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    now = dt.datetime.now(IST); os.makedirs(P("data", "news"), exist_ok=True)
    if "--rebuild" not in sys.argv:
        status, items, macro = fetch_all(now)
        day = P("data", "news", now.strftime("%Y-%m-%d") + ".json")
        old = json.load(open(day)) if os.path.exists(day) else []
        # items already stored in any kept day file are not stored again
        known = set()
        for fn in os.listdir(P("data", "news")):
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", fn): known |= {i["link"] for i in json.load(open(P("data", "news", fn)))}
        new = []
        for i in items:
            if i["link"] in known: continue
            known.add(i["link"]); new.append({k: i.get(k) for k in ("title", "link", "published", "snippet", "source", "source_id", "kind", "region", "domain") if i.get(k) is not None} | {"first_seen": now.strftime("%Y-%m-%d %H:%M")})
        json.dump(old + new, open(day, "w"), indent=0, ensure_ascii=False)
        prev = {s["id"]: s for s in json.load(open(P("data", "news", "status.json")))["sources"]} if os.path.exists(P("data", "news", "status.json")) else {}
        for s in status:
            s["last_ok"] = s["checked"] if s["ok"] else (prev.get(s["id"], {}).get("last_ok"))
            s["new"] = sum(1 for i in new if i["source_id"] == s["id"])
        json.dump({"checked": now.strftime("%Y-%m-%d %H:%M"), "sources": status}, open(P("data", "news", "status.json"), "w"), indent=1)
        # macro: keep the last good series for a source that failed today, marked by its own last date (shown as stale)
        mf = P("data", "macro.json")
        if os.path.exists(mf):
            pm = {s["id"]: s for s in json.load(open(mf))["series"]}
            for s in macro["series"]:
                if s["points"] is None and pm.get(s["id"], {}).get("points"): s["points"] = pm[s["id"]]["points"]; s["kept_from_earlier_run"] = True
        json.dump(macro, open(mf, "w"), indent=0)
        ok = sum(s["ok"] for s in status)
        log.info("news: %d of %d sources ok, %d new items", ok, len(status), len(new))
    out = rebuild(now)
    log.info("news: latest.json has %d items", len(out))
    return 0

if __name__ == "__main__": sys.exit(main())
