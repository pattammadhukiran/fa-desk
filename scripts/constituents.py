"""
Dalal Panchang - constituents.py v0.7 (2026-12-16). Official NSE index constituent lists for the stock layer.
Downloads each index's constituent CSV (Company Name, Industry, Symbol, Series, ISIN) published by NSE Indices,
plus the Nifty Total Market list (about 750 stocks with NSE's industry label), and writes config/constituents.json:
  {"_source": ..., "_date": ..., "indices": {"Nifty IT": ["TCS", ...]}, "stocks": {"TCS": {"name":..., "industry":..., "isin":...}},
   "missing": [...]}
A list that can't be downloaded keeps its last good copy; nothing is guessed. Refresh is monthly (NSE rebalances twice a year).
Usage: python scripts/constituents.py [--probe]
"""
import sys, os, csv, io, json, re, time, datetime as dt, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
      "Accept": "text/csv,text/plain,*/*", "Referer": "https://www.niftyindices.com/"}
HOSTS = ["https://nsearchives.nseindia.com/content/indices/", "https://www.niftyindices.com/IndexConstituent/"]
# file stems tried in order (NSE Indices naming is not uniform)
STEMS = {
    "Nifty 50": ["nifty50"], "Nifty Bank": ["niftybank"], "Nifty PSU Bank": ["niftypsubank"],
    "Nifty Private Bank": ["nifty_privatebank", "niftyprivatebank"], "Nifty Financial Services": ["niftyfinance", "niftyfinancialservices"],
    "Nifty Capital Markets": ["niftycapitalmarkets_", "niftycapitalmarkets"], "Nifty IT": ["niftyit"], "Nifty Media": ["niftymedia"],
    "Nifty Auto": ["niftyauto"], "Nifty FMCG": ["niftyfmcg"], "Nifty Consumer Durables": ["niftyconsumerdurables"],
    "Nifty Pharma": ["niftypharma"], "Nifty Healthcare Index": ["niftyhealthcare"], "Nifty Metal": ["niftymetal"],
    "Nifty Energy": ["niftyenergy"], "Nifty Oil & Gas": ["niftyoilgas", "niftyoil&gas", "niftyoilandgas"], "Nifty Realty": ["niftyrealty"],
    "Nifty Infrastructure": ["niftyinfra", "niftyinfrastructure"], "Nifty PSE": ["niftypse"],
    "Nifty India Defence": ["niftyindiadefence_", "niftyindiadefence"], "Nifty Chemicals": ["niftychemicals_", "niftychemicals"],
    "Nifty India Consumption": ["niftyconsumption", "niftyindiaconsumption"], "Nifty CPSE": ["niftycpse"],
    "Nifty Commodities": ["niftycommodities"], "Nifty India Digital": ["niftyindiadigital_", "niftyindiadigital"],
    "Nifty Mobility": ["niftymobility_", "niftymobility"], "Nifty Housing": ["niftyhousing_", "niftyhousing"],
    "Nifty India Manufacturing": ["niftyindiamanufacturing_", "niftyindiamanufacturing"],
    "Nifty India Railways PSU": ["niftyindiarailwayspsu_", "niftyindiarailwayspsu"],
    "Nifty India Tourism": ["niftyindiatourism_", "niftyindiatourism"],
    "Nifty Capital Goods": ["niftycapitalgoods_", "niftycapitalgoods"], "Nifty Power": ["niftypower_", "niftypower"],
    "Nifty Cement": ["niftycement_", "niftycement"], "Nifty Construction": ["niftyconstruction_", "niftyconstruction"],
    "Nifty Telecommunications": ["niftytelecommunications_", "niftytelecommunications", "niftytelecom_", "niftytelecom"],
    "Nifty Insurance": ["niftyinsurance_", "niftyinsurance"], "Nifty NBFC": ["niftynbfc_", "niftynbfc"],
    "Nifty Housing Finance": ["niftyhousingfinance_", "niftyhousingfinance"], "Nifty Hospitals": ["niftyhospitals_", "niftyhospitals"],
    "Nifty Retail": ["niftyretail_", "niftyretail"], "Nifty Rural": ["niftyrural_", "niftyrural"], "Nifty MNC": ["niftymnc", "niftymnc_"],
    "Nifty EV & New Age Automotive": ["niftyevnewageautomotive_", "niftyevandnewageautomotive_", "niftyev&newageautomotive_", "niftyevnewageautomotive", "niftyev_", "niftyevnewage_"],
    "Nifty Transportation & Logistics": ["niftytransportationlogistics_", "niftytransportationandlogistics_", "niftytransportation&logistics_", "niftytransportationlogistics", "niftytransportlogistics_", "niftytransport_"],
    "Nifty India Internet": ["niftyindiainternet_", "niftyindiainternet", "niftyinternet_"],
    "Nifty Sugar & Ethanol": ["niftysugarethanol_", "niftysugar&ethanol_", "niftysugarethanol"],
    "Nifty Services Sector": ["niftyservicessector", "niftyservice", "niftyservicessector_", "niftyservices"],
    "Nifty Total Market": ["niftytotalmarket_", "niftytotalmarket"], "Nifty 500": ["nifty500"],
}

def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            t = r.read().decode("utf-8-sig", "replace")
            return t if "Symbol" in t[:400] else None
    except Exception:
        return None

def fetch(name):
    for st in STEMS[name]:
        for h in HOSTS:
            url = f"{h}ind_{st}list.csv"; t = get(url)
            if t: return url, t
            time.sleep(0.3)
    return None, None

def parse(t):
    out = []
    for r in csv.DictReader(io.StringIO(t)):
        r = {(k or "").strip(): (v or "").strip() for k, v in r.items()}
        if r.get("Symbol"): out.append({"symbol": r["Symbol"], "name": r.get("Company Name", ""), "industry": r.get("Industry", ""),
                                        "series": r.get("Series", ""), "isin": r.get("ISIN Code", "")})
    return out

def main():
    probe = "--probe" in sys.argv
    cf = P("config", "constituents.json")
    old = json.load(open(cf)) if os.path.exists(cf) else {"indices": {}, "stocks": {}}
    res = {"_source": "Official NSE Indices constituent lists (ind_*list.csv)", "_date": dt.date.today().isoformat(),
           "indices": dict(old.get("indices", {})), "stocks": dict(old.get("stocks", {})), "urls": dict(old.get("urls", {})), "broad": dict(old.get("broad", {})), "missing": []}
    for name in STEMS:
        url, t = fetch(name)
        if not t:
            res["missing"].append(name); print("MISSING", name); continue
        rows = parse(t); res["urls"][name] = url
        if name not in ("Nifty Total Market", "Nifty 500"): res["indices"][name] = [r["symbol"] for r in rows]
        elif name == "Nifty 500": res["broad"][name] = [r["symbol"] for r in rows]  # v1.0: for Nifty 500 breadth
        for r in rows:
            s = res["stocks"].setdefault(r["symbol"], {}); s.update({k: r[k] for k in ("name", "industry", "isin") if r[k]})
        print(f"{name}: {len(rows)} from {url}")
    print("stocks", len(res["stocks"]), "missing", res["missing"])
    if not probe: json.dump(res, open(cf, "w"), indent=0)

if __name__ == "__main__": main()
