"""One-off probe (v0.9 build): checks which NSE end-of-day sources the GitHub runner can read. Prints heads only."""
import sys, io, zipfile, http.client, urllib.request, json, datetime as dt
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
d = dt.date.fromisoformat(sys.argv[1])
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://www.nseindia.com/"}), timeout=30) as r:
            return r.status, r.read()
    except Exception as e: return str(e), b""
b=b""
if 0: s, b = get(f"https://nsearchives.nseindia.com/content/nsccl/fao_participant_oi_{d:%d%m%Y}.csv")
print("== participant OI", s, len(b)); print(b.decode("utf-8", "replace")[:1500])
s, b = get(f"https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{d:%Y%m%d}_F_0000.csv.zip")
print("== FO bhavcopy", s, len(b))
if b:
    z = zipfile.ZipFile(io.BytesIO(b)); t = z.read(z.namelist()[0]).decode("utf-8", "replace").splitlines()
    print(z.namelist(), len(t)); print(t[0])
    n = [l for l in t if ",NIFTY," in l]
    print("NIFTY rows", len(n)); [print(l) for l in n[:3]]
    f = [l for l in t if ",IDF," in l and ",NIFTY," in l]; [print(l) for l in f[:2]]
    exp = sorted({l.split(",")[8] for l in n}); print("expiries", exp[:6])
# FII/DII cash: same request as Dariya (HTTP/1.1, homepage first for cookies, then the API). No retries beyond this.
def h11(host, path, cookie=""):
    global _h; _h = host
    c = http.client.HTTPSConnection(host, timeout=30)
    hd = {"User-Agent": UA, "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9", "Referer": f"https://{_h}/reports/fii-dii"}
    if cookie: hd["Cookie"] = cookie
    c.request("GET", path, headers=hd); r = c.getresponse(); body = r.read()
    return r.status, r.getheader("Location"), r.msg.get_all("Set-Cookie") or [], body
for host in ("www.nseindia.in",):
    st, loc, sc, body = h11(host, "/")
    print("== home", host, st, loc, len(sc), "cookies", len(body))
    ck = "; ".join(x.split(";")[0] for x in sc)
    st2, loc2, sc2, body2 = h11(host, "/api/fiidiiTradeReact", ck)
    print("== fiidiiTradeReact", st2, loc2, len(body2)); print(body2[:800])
