"""One-off probe (v0.9 build): can the GitHub runner read NSE's FII/DII cash report the way Dariya does? Prints heads only."""
import http.client
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
def h11(host, path, cookie=""):
    c = http.client.HTTPSConnection(host, timeout=30)
    hd = {"User-Agent": UA, "Accept": "application/json, text/plain, */*", "Accept-Language": "en-US,en;q=0.9", "Referer": f"https://{host}/reports/fii-dii"}
    if cookie: hd["Cookie"] = cookie
    c.request("GET", path, headers=hd); r = c.getresponse(); body = r.read()
    return r.status, r.getheader("Location"), r.msg.get_all("Set-Cookie") or [], body
for host in ("www.nseindia.in", "www.nseindia.com"):
    st, loc, sc, body = h11(host, "/")
    print("== home", host, st, loc, "cookies", len(sc), "bytes", len(body))
    ck = "; ".join(x.split(";")[0] for x in sc)
    st2, loc2, sc2, body2 = h11(host, "/api/fiidiiTradeReact", ck)
    print("== fiidiiTradeReact", host, st2, loc2, len(body2)); print(body2[:600])
