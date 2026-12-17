"""Dalal Panchang v1.2 tests for the news pipeline: parsing, dedupe, tagging and the FPA check. Recorded fixtures only, no network.
Run: python -m unittest discover -s tests"""
import os, sys, json, unittest
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(H), "scripts"))
import news, analysis_check
F = lambda n: open(os.path.join(H, "fixtures", n), "rb").read()

class Parse(unittest.TestCase):
    def test_rss(self):
        r = news.parse_feed(F("rss.xml"))
        self.assertEqual(len(r), 2)                                   # the item with no link is dropped
        self.assertEqual(r[0]["published"], "2026-12-16 11:00")       # GMT -> IST
        self.assertEqual(r[0]["snippet"], "The Monetary Policy Committee voted to hold.")   # tags stripped
    def test_atom(self):
        r = news.parse_feed(F("atom.xml"))
        self.assertEqual(r[0]["link"], "https://example.org/fed"); self.assertEqual(r[0]["published"], "2026-12-17 00:30")
    def test_fred_gap_not_filled(self):
        self.assertEqual(news.parse_fred(F("fred.csv")), [["2026-12-14", 4.10], ["2026-12-16", 4.05]])
    def test_snippet_cap(self):
        s = news.snippet("word " * 200); self.assertLessEqual(len(s), 300)

class TagDedupe(unittest.TestCase):
    def test_tags(self):
        t = news.tag({"title": "RBI keeps repo rate unchanged; bank stocks steady", "snippet": ""})
        self.assertIn("Bank", t["sectors"]); self.assertIn("Rates and RBI", t["themes"])
        t = news.tag({"title": "Fedex earnings beat", "snippet": ""})   # whole words only: Fedex is not the Fed
        self.assertNotIn("Fed and global rates", t["themes"])
    def test_dedupe(self):
        a = {"title": "Crude oil slips as OPEC raises output", "link": "https://x/1", "published": "2026-12-16 10:00", "source": "A"}
        b = {"title": "Crude oil slips as OPEC raises output.", "link": "https://y/2", "published": "2026-12-16 11:00", "source": "B"}
        c = {"title": "Something else entirely", "link": "https://z/3", "published": "2026-12-16 12:00", "source": "C"}
        out = news.dedupe([b, a, c]); self.assertEqual(len(out), 2)
        self.assertEqual(out[0]["source"], "A"); self.assertEqual(out[0]["also"], ["B"])

GOOD = {"id": "x", "title": "t", "event_date": "2026-12-16", "analysed": "2026-12-16 21:00",
        "facts": [{"text": "Repo rate held at 6.5%.", "source": "https://www.rbi.org.in/x"}],
        "speculations": [{"text": "Cuts may come in February.", "who": "some economists", "why_wrong": "inflation could rise"}],
        "no_idea": ["The next MPC vote split."], "impact": [{"market": "India", "sector": "Bank", "bias": "Mixed", "mechanism": "margins vs credit growth", "horizon": "weeks"}],
        "watch": ["CPI on 12 Jan"]}
class FPA(unittest.TestCase):
    def test_good(self): self.assertEqual(analysis_check.check(GOOD), [])
    def test_fact_needs_source(self):
        a = json.loads(json.dumps(GOOD)); a["facts"][0]["source"] = ""
        self.assertTrue(any("no source URL" in e for e in analysis_check.check(a)))
    def test_no_trade_instructions(self):
        a = json.loads(json.dumps(GOOD)); a["watch"] = ["Buy the stock on dips with a stop-loss"]
        self.assertTrue(any("trade instruction" in e for e in analysis_check.check(a)))
    def test_sell_off_wording_allowed(self):
        a = json.loads(json.dumps(GOOD)); a["summary"] = "An FII sell-off hit short-term sentiment."
        self.assertEqual(analysis_check.check(a), [])

if __name__ == "__main__": unittest.main()


class ToneTest(unittest.TestCase):
    def test_tone(self):
        import news
        self.assertEqual(news.tone("Sensex surges as banks rally")[0], "Positive")
        self.assertEqual(news.tone("Infosys shares fall after weak guidance")[0], "Negative")
        self.assertEqual(news.tone("Metal stocks gain but auto falls")[0], "Mixed")
        self.assertEqual(news.tone("RBI to conduct VRR auction")[0], "Unclear")
        self.assertEqual(news.tone("Exports not weak this quarter")[0], "Unclear")
