"""
Dalal Panchang - render_news.py v1.2 (2026-12-17). HTML for the News tab (the Dandaneeti features), from
data/news/latest.json, data/news/status.json, data/macro.json and the checked FPA write-ups in data/analysis/.
Display only: nothing here feeds an astro score or the market regime.
"""
import json, os, html, datetime as dt
import analysis_check
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = lambda x: html.escape(str(x), quote=True)
DISC = ("Research signals for study and paper trading only, not investment advice. Headlines are what each source reported; "
        "Dalal Panchang has not checked them. Tags say a headline mentions a topic, not that it moves the market.")
SHOW_DAYS = 3; SHOW_MAX = 600

def _j(*a):
    f = os.path.join(ROOT, *a)
    return json.load(open(f)) if os.path.exists(f) else None
def _link(u, text):
    u = str(u or "")
    return f'<a href="{E(u)}" rel="noopener nofollow" target="_blank">{text}</a>' if u.startswith(("http://", "https://")) else text
def _fd(s):
    try: return dt.datetime.strptime(s[:16], "%Y-%m-%d %H:%M").strftime("%d %b, %H:%M")
    except Exception: return E(s or "date not given")

def _macro(M):
    if not M: return '<p class="mut">Starts with the next run.</p>'
    now = dt.datetime.strptime(M["checked"][:10], "%Y-%m-%d").date(); rows = []
    for s in M["series"]:
        p = s.get("points")
        if not p:
            rows.append(f'<tr><td>{E(s["name"])}<div class="small mut">FRED {E(s["id"])}</div></td><td colspan="4"><span class="chip be">Missing</span> <span class="mut">FRED did not answer and no earlier copy is kept.</span></td></tr>'); continue
        d, v = p[-1]; age = (now - dt.date.fromisoformat(d)).days
        def ch(days):
            tgt = (dt.date.fromisoformat(d) - dt.timedelta(days=days)).isoformat()
            old = [x for x in p if x[0] <= tgt]
            if not old: return '<span class="mut">no data</span>'
            c = v - old[-1][1]
            return f'<span class="{"up" if c > 0 else "dn" if c < 0 else ""}">{c:+,.2f}</span>'
        badge = (f'<span class="chip st">Stale</span> <span class="small mut">last value {age} days old</span>' if age > s.get("stale_days", 7)
                 else '<span class="chip bu">Current</span>') + (' <span class="small mut">(kept from an earlier run; FRED did not answer today)</span>' if s.get("kept_from_earlier_run") else "")
        rows.append(f'<tr><td>{_link("https://fred.stlouisfed.org/series/" + s["id"], E(s["name"]))}<div class="small mut">FRED {E(s["id"])}</div></td>'
                    f'<td><b>{v:,.2f}</b> {E(s.get("unit", ""))}</td><td>{dt.date.fromisoformat(d).strftime("%d %b %Y")}</td><td>{ch(7)} / {ch(30)}</td><td>{badge}</td></tr>')
    return ('<p class="mut small">Free daily series from FRED (Federal Reserve Bank of St. Louis), read as published. FRED skips holidays; a gap stays a gap. '
            f'Checked {_fd(M["checked"])} IST.</p><div class="tw"><table class="stack"><thead><tr><th>Series</th><th>Last value</th><th>As of</th><th>Change, 1 week / 1 month</th><th>Status</th></tr></thead><tbody>'
            + "".join(rows) + '</tbody></table></div>')

def _status(S):
    if not S: return '<p class="mut">Starts with the next run.</p>'
    rows = []
    for s in S["sources"]:
        if s["ok"]: b = '<span class="chip bu">OK</span>'
        elif s.get("last_ok"): b = f'<span class="chip st">Stale</span> <span class="small mut">last worked {_fd(s["last_ok"])}</span>'
        else: b = '<span class="chip be">Failed</span>'
        rows.append(f'<tr><td>{E(s["name"])}<div class="small mut">{E(s["kind"])}, {E(s["region"])}</div></td><td>{b}</td><td>{s["items"]}</td><td>{s.get("new", 0)}</td>'
                    f'<td class="small mut">{E(s["error"]) or "–"}</td></tr>')
    ok = sum(s["ok"] for s in S["sources"])
    return (f'<p class="mut small">{ok} of {len(S["sources"])} sources answered on the run of {_fd(S["checked"])} IST. A failed source stays failed on the page; '
            'nothing is filled in for it. robots.txt is checked before every fetch.</p>'
            '<div class="tw"><table class="stack"><thead><tr><th>Source</th><th>Status</th><th>Items in feed</th><th>New</th><th>Problem</th></tr></thead><tbody>'
            + "".join(rows) + '</tbody></table></div>')

def _fpa(a):
    SRC = '<span class="small">source</span>'
    facts = "".join(f'<li>{E(f["text"])} {_link(f["source"], SRC)}</li>' for f in a["facts"]) or '<li class="mut">none</li>'
    spec = "".join(f'<li>{E(s["text"])}<div class="small mut">Held by {E(s["who"])}. Could be wrong because {E(s["why_wrong"])}</div></li>' for s in a["speculations"]) or '<li class="mut">none</li>'
    noi = "".join(f'<li>{E(x)}</li>' for x in a["no_idea"]) or '<li class="mut">none</li>'
    cls = {"Positive": "bu", "Negative": "be", "Mixed": "st", "Unclear": "np"}
    imp = "".join(f'<tr><td>{E(m.get("market", ""))}</td><td>{E(m.get("sector", ""))}</td><td><span class="chip {cls[m["bias"]]}">{E(m["bias"])}</span></td>'
                  f'<td>{E(m["mechanism"])}</td><td>{E(m.get("horizon", ""))}</td></tr>' for m in a["impact"])
    scen = "".join(f'<li><b>{E(s.get("name", ""))}:</b> if {E(s.get("if", ""))}, then {E(s.get("then", ""))}</li>' for s in a.get("scenarios", []))
    watch = "".join(f'<li>{E(w)}</li>' for w in a["watch"])
    return (f'<details class="card fpa"><summary><b>{E(a["title"])}</b> <span class="mut small">event {E(a["event_date"])}, analysed {E(a["analysed"])}</span></summary>'
            f'<p>{E(a.get("summary", ""))}</p><div class="fpa3"><div><h4>Facts</h4><ul>{facts}</ul></div><div><h4>Speculations</h4><ul>{spec}</ul></div>'
            f'<div><h4>No idea</h4><ul>{noi}</ul></div></div>'
            + (f'<h4>Likely impact</h4><div class="tw"><table class="stack"><thead><tr><th>Market</th><th>Sector</th><th>Bias</th><th>Mechanism</th><th>Horizon</th></tr></thead><tbody>{imp}</tbody></table></div>' if imp else "")
            + (f'<h4>Scenarios</h4><ul>{scen}</ul>' if scen else "") + (f'<h4>What to watch</h4><ul>{watch}</ul>' if watch else "")
            + f'<p class="small mut">{E(a.get("analyst", ""))}. Bias, scenarios and mechanisms only.</p></details>')

def build():
    L = _j("data", "news", "latest.json"); S = _j("data", "news", "status.json"); M = _j("data", "macro.json")
    if not (L or S or M): return "", "", ""
    good, bad = analysis_check.load_valid()
    good.sort(key=lambda x: (x[1].get("event_date", ""), x[1].get("analysed", "")), reverse=True)
    fpa = ("".join(_fpa(a) for _, a, _ in good) if good else
           '<p class="mut">No write-ups yet. Run <code>/analyze</code> in your own Claude Code session on a headline below; the write-up appears here after the next run.</p>')
    if bad: fpa += f'<p class="small mut">{len(bad)} write-up file(s) held back because they failed the FPA check: {E(", ".join(b[0] for b in bad))}. Run scripts/analysis_check.py to see why.</p>'
    items = (L or {}).get("items", [])
    if items:
        top = max((i.get("published") or i.get("first_seen") or "") for i in items)[:10]
        lo = (dt.date.fromisoformat(top) - dt.timedelta(days=SHOW_DAYS - 1)).isoformat() if top else ""
        shown = [i for i in items if (i.get("published") or i.get("first_seen") or "") >= lo][:SHOW_MAX]
    else: shown = []
    secs = sorted({s for i in shown for s in i.get("sectors", [])}); ths = sorted({t for i in shown for t in i.get("themes", [])})
    regs = sorted({i.get("region", "") for i in shown if i.get("region")})
    opt = lambda xs: "".join(f'<option value="{E(x)}">{E(x)}</option>' for x in xs)
    li = []
    for i in shown:
        tags = [f'<span class="ntag">{E(s)}</span>' for s in i.get("sectors", [])] + [f'<span class="ntag th">{E(t)}</span>' for t in i.get("themes", [])]
        b = i.get("bias", "Unclear"); why = ("positive words: " + ", ".join(i.get("bias_pos", [])) if i.get("bias_pos") else "") + ("; " if i.get("bias_pos") and i.get("bias_neg") else "") + ("negative words: " + ", ".join(i.get("bias_neg", [])) if i.get("bias_neg") else "")
        tags = [f'<span class="nb nb-{b.lower()}" title="{E(why or "no tone words")}">{b}</span>'] + tags
        also = f' <span class="mut">also {E(", ".join(i["also"]))}</span>' if i.get("also") else ""
        when = i.get("published")
        li.append(f'<li class="nitem" data-s="{E("|".join(i.get("sectors", [])))}" data-t="{E("|".join(i.get("themes", [])))}" data-r="{E(i.get("region", ""))}" data-b="{E(i.get("bias", "Unclear"))}">'
                  f'<div class="small mut">{_fd(when) if when else "time not given, first seen " + _fd(i.get("first_seen"))} · {E(i["source"])}{also}</div>'
                  f'<div>{_link(i["link"], E(i["title"]))}</div>' + (f'<div class="small mut">{E(i["snippet"])}</div>' if i.get("snippet") else "")
                  + f'<div>{"".join(tags)}</div>' + (f'<div class="small mut">{E(why)}</div>' if why else "") + '</li>')
    # sector tone tally over the headlines shown (rule logged in changelog v1.3)
    tally = {}
    for i in shown:
        for sct in i.get("sectors", []):
            c = tally.setdefault(sct, {"Positive": 0, "Negative": 0, "Mixed": 0, "Unclear": 0}); c[i.get("bias", "Unclear")] += 1
    def sector_tone(c):
        p, n = c["Positive"], c["Negative"]
        if p + n < 3: return "Unclear", "fewer than 3 headlines with a positive or negative tone"
        if p >= 2 * n: return "Positive", f"{p} positive against {n} negative"
        if n >= 2 * p: return "Negative", f"{n} negative against {p} positive"
        return "Mixed", f"{p} positive and {n} negative"
    trs = []
    for sct, c in sorted(tally.items(), key=lambda kv: -sum(kv[1].values())):
        b, why = sector_tone(c)
        trs.append(f'<tr><td>{E(sct)}</td><td>{sum(c.values())}</td><td>{c["Positive"]}</td><td>{c["Negative"]}</td><td>{c["Mixed"]}</td><td>{c["Unclear"]}</td>'
                   f'<td><span class="nb nb-{b.lower()}">{b}</span> <span class="small mut">{E(why)}</span></td></tr>')
    biastab = ('<p class="mut small">Tone of the headline wording only, from a fixed financial word list (config/news_tone.json): each headline is Positive or Negative '
               'when it has more words of that kind, Mixed when the counts are equal, Unclear when it has none. A word right after "not", "no" or similar is skipped. '
               'A sector is Positive when it has at least 3 toned headlines and twice as many positive as negative, Negative the other way round, otherwise Mixed; '
               'with fewer than 3 it is Unclear. This is not an analysis and not a call, it misses context such as "inflation to surge", and it is kept separate from the astro score. '
               'Hover over a headline&#39;s label, or read the line under it, to see the words that set it.</p>'
               '<div class="tw"><table><thead><tr><th>Sector</th><th>Headlines</th><th>Positive</th><th>Negative</th><th>Mixed</th><th>Unclear</th><th>News tone, last 3 days</th></tr></thead>'
               f'<tbody>{"".join(trs) or "<tr><td colspan=7 class=mut>No tagged headlines yet.</td></tr>"}</tbody></table></div>')
    heads = (f'<p class="mut small">{len(shown)} headlines from the last {SHOW_DAYS} days ({(L or {}).get("count", 0)} kept over {(L or {}).get("keep_days", 14)} days in data/news). '
             'Each is the source&#39;s own headline, link, time and a short snippet (at most 300 characters); open the link for the article. '
             'Near-identical headlines from several sources are shown once, with the others listed.</p>'
             f'<div class="nfil"><label>Sector <select id="nf-s"><option value="">All</option>{opt(secs)}</select></label>'
             f'<label>Theme <select id="nf-t"><option value="">All</option>{opt(ths)}</select></label>'
             '<label>Bias <select id="nf-b"><option value="">All</option><option>Positive</option><option>Negative</option><option>Mixed</option><option>Unclear</option></select></label>'
             f'<label>Region <select id="nf-r"><option value="">All</option>{opt(regs)}</select></label>'
             '<label>Search <input id="nf-q" type="search" placeholder="word in headline"></label> <span id="nf-n" class="small mut"></span></div>'
             f'<ul class="nlist">{"".join(li) or "<li class=mut>No headlines yet.</li>"}</ul>')
    H = ('<section class="view" id="news"><h2>News and events</h2>'
         f'<p class="small"><b>{E(DISC)}</b></p>'
         '<p class="mut small">The Dandaneeti features: free sources only (RSS, GDELT, FRED), collected by the daily run and every Saturday morning. '
         'Deep analysis is written in your own Claude Code session with /analyze and shown below in the First Principles layout: Facts with a source, '
         'Speculations with who holds them and why they could be wrong, and what is not known.</p>'
         f'<h3>Analysed events</h3>{fpa}<h3>Macro data</h3>{_macro(M)}<h3>News bias by sector</h3>{biastab}<h3>Headlines</h3>{heads}<h3>Sources</h3>{_status(S)}</section>')
    CSS = (".nfil{display:flex;flex-wrap:wrap;gap:8px 14px;margin:8px 0}.nfil label{font-size:13px;color:var(--mut)}.nfil select,.nfil input{margin-left:4px}"
           ".nlist{list-style:none;padding:0;margin:0}.nitem{padding:8px 0;border-bottom:1px solid var(--rule)}.nitem a{font-weight:500}"
           ".nb{display:inline-block;font-size:11px;font-weight:600;border-radius:9px;padding:0 7px;margin:3px 4px 0 0;border:1px solid var(--rule)}.nb-positive{color:var(--bu)}.nb-negative{color:var(--be)}.nb-mixed{color:var(--st)}.nb-unclear{color:var(--mut)}"
           ".ntag{display:inline-block;font-size:11px;border:1px solid var(--rule);border-radius:9px;padding:0 6px;margin:3px 4px 0 0}.ntag.th{color:var(--mut)}"
           ".fpa3{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}.fpa h4{margin:8px 0 4px}.fpa summary{cursor:pointer}")
    JS = ("(function(){var s=document.getElementById('nf-s');if(!s)return;var t=document.getElementById('nf-t'),r=document.getElementById('nf-r'),bb=document.getElementById('nf-b'),q=document.getElementById('nf-q'),n=document.getElementById('nf-n');"
          "var L=[].slice.call(document.querySelectorAll('.nitem'));function f(){var a=s.value,b=t.value,g=bb.value,c=r.value,d=q.value.toLowerCase(),k=0;"
          "L.forEach(function(e){var ok=(!a||e.dataset.s.split('|').indexOf(a)>=0)&&(!b||e.dataset.t.split('|').indexOf(b)>=0)&&(!c||e.dataset.r===c)&&(!g||e.dataset.b===g)&&(!d||e.textContent.toLowerCase().indexOf(d)>=0);"
          "e.style.display=ok?'':'none';if(ok)k++});n.textContent=k+' shown'}[s,t,r,bb].forEach(function(e){e.addEventListener('change',f)});q.addEventListener('input',f);f()})();")
    return H, CSS, JS
