"""python3 -m unittest discover -s tests"""
import contextlib
import copy
import http.server
import io
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import threading
import unittest
import urllib.request
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "skills", "chatgpt-ads-setup", "scripts")]
import chatgpt_ads as ads  # noqa: E402
import serve  # noqa: E402

ads.PAUSE = 0
SHOP = "http://northbeam.example"


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def png(w, h):
    def chunk(k, d):
        return struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\0" * ((w + 1) * h))) + chunk(b"IEND", b""))


GOOD = {"name": "Arc Lamp US", "brand": "Northbeam", "currency": "USD", "countries": ["US"], "goal": "clicks", "event": "order_created",
        "daily_budget": 25, "target": 1.5, "groups": [
            {"name": "Glasses glare", "situation": "Wears glasses.", "url": SHOP + "/a", "image": "a.png",
             "hints": ["Person who wears glasses and needs a lamp that moves to the side"],
             "ads": [{"title": "Glasses glare on calls?", "text": "A lamp that moves to the side and dims. $129."},
                     {"title": "A lamp for glasses", "text": "Dims, moves, and folds away. Free US shipping."}]}]}
PAGE = {"url": SHOP + "/a", "text": "Lamp $129.00 with free US shipping", "rows": []}


class Folder(unittest.TestCase):
    def setUp(self):
        self.was, self.dir = os.getcwd(), tempfile.mkdtemp()
        os.chdir(self.dir)
        os.makedirs("chatgpt-ads")
        with open("chatgpt-ads/a.png", "wb") as f:
            f.write(png(640, 640))

    def tearDown(self):
        os.chdir(self.was)
        shutil.rmtree(self.dir)

    def run_it(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ads.main(list(args))
        return out.getvalue()

    def save(self, name, data):
        ads.write(name, json.dumps(data))


class Money(Folder):
    def test_limit(self):
        m = ads.money(60, 2)
        self.assertEqual((m["per_click"], m["per_result"], m["clicks"]), (1.2, 60, 149))
        self.assertLess(0.98 ** 149, 0.05)
        self.assertGreater(0.98 ** 148, 0.05)

    def test_leads_and_margin(self):
        self.assertAlmostEqual(ads.money(900, 5, close=20)["per_click"], 9)
        self.assertAlmostEqual(ads.money(100, 2, keep=50)["per_click"], 1)

    def test_says_no(self):
        self.assertIn("Don't buy yet", self.run_it("price", "--profit", "10", "--rate", "2"))
        self.assertIn("Test it", self.run_it("price", "--profit", "300", "--rate", "2"))

    def test_bad_numbers(self):
        for args in (["--profit", "0", "--rate", "2"], ["--profit", "5", "--rate", "200"], ["--profit", "5", "--rate", "2", "--keep", "100"]):
            with self.assertRaises(SystemExit):
                self.run_it("price", *args)

    def test_yen_has_no_cents(self):
        self.assertEqual(ads.cash(2500, "JPY"), "2,500 JPY")


class Check(Folder):
    def bad(self, change, pages=(PAGE,)):
        c = copy.deepcopy(GOOD)
        change(c, c["groups"][0], c["groups"][0]["ads"][0])
        return " | ".join(ads.check_campaign(c, list(pages))[0])

    def test_good_one_passes(self):
        self.assertEqual(self.bad(lambda c, g, a: None), "")

    def test_refused(self):
        for change, says in [
            (lambda c, g, a: a.update(title="x" * 51), "51 characters"),
            (lambda c, g, a: a.update(text="x" * 101), "101 characters"),
            (lambda c, g, a: a.update(text="Now only $99, dims and moves to the side."), "\"99\" isn't on the page"),
            (lambda c, g, a: a.update(text="The best lamp for people who wear glasses."), "\"best\" isn't on the page"),
            (lambda c, g, a: a.update(title="ChatGPT picks this"), "look like it comes from ChatGPT"),
            (lambda c, g, a: g.update(hints=["Show this ad only to people in Chicago"]), "is an order"),
            (lambda c, g, a: g.update(hints=[]), "no hints"),
            (lambda c, g, a: g.update(image="missing.png"), "can't open"),
            (lambda c, g, a: a.update(text="Lifetime warranty on every lamp we make."), "\"Lifetime\" isn't on the page"),
            (lambda c, g, a: a.update(text="Half price today. Dims and moves."), "\"Half price\" isn't on the page"),
            (lambda c, g, a: a.update(text="Dims and moves. Sale ends tonight."), "\"ends tonight\" isn't on the page"),
            (lambda c, g, a: c.update(daily_budget=20), "smallest daily budget is $25"),
            (lambda c, g, a: c.update(target=30), "bigger than the daily budget"),
            (lambda c, g, a: c.update(goal="conversions", event="custom"), "needs one \"event\""),
            (lambda c, g, a: c.update(countries=["USA"]), "two-letter"),
            (lambda c, g, a: c.pop("brand"), "\"brand\" is missing"),
            (lambda c, g, a: c.update(target="1.5"), "plain numbers"),
        ]:
            with self.subTest(says):
                self.assertIn(says, self.bad(change))

    def test_a_number_is_not_a_price(self):
        page = {**PAGE, "text": PAGE["text"] + " Colour score 95."}
        self.assertIn("$95 isn't a price", self.bad(lambda c, g, a: a.update(text="Now $95, dims and moves to the side."), (page,)))

    def test_no_picture_still_builds(self):
        c = copy.deepcopy(GOOD)
        c["groups"][0].pop("image")
        c["groups"][0]["picture"] = "The lamp next to a laptop"
        self.save("campaign.json", c)
        self.assertIn("no picture yet", self.run_it("build"))
        with open("chatgpt-ads/launch.html") as f:
            self.assertIn("Picture to make: The lamp next to a laptop", f.read())
        with self.assertRaises(SystemExit) as stop:
            self.run_it("send")
        self.assertIn("needs a picture", str(stop.exception))

    def test_pictures(self):
        for size, says in [((640, 700), "must be square"), ((300, 300), "smallest is 640")]:
            with open("chatgpt-ads/b.png", "wb") as f:
                f.write(png(*size))
            self.assertIn(says, self.bad(lambda c, g, a: g.update(image="b.png")))

    def test_same_number_two_ways(self):
        self.assertEqual(ads.number("1.299,00"), ads.number("1,299.00"))
        self.assertEqual(ads.number("129.00"), ads.number("129"))

    def test_warnings(self):
        c = copy.deepcopy(GOOD)
        c["groups"][0]["hints"] = ["desk lamp", "What is the best lamp for glasses?"]
        warn = " | ".join(ads.check_campaign(c, [])[1])
        for says in ("reads like a keyword", "someone asking", "nobody checked"):
            self.assertIn(says, warn)

    def test_target_over_limit(self):
        self.save("price.json", ads.money(20, 2))
        self.assertIn("over your limit of $0.40", " ".join(ads.check_campaign(GOOD, [PAGE])[1]))


class Build(Folder):
    def test_writes_everything(self):
        self.save("campaign.json", GOOD)
        self.save("pages.json", [PAGE])
        self.run_it("build")
        page = read("chatgpt-ads/launch.html")
        for s in ("Glasses glare on calls?", "Target CPC", "utm_source=chatgpt", "data:image/png", "oaiq("):
            self.assertIn(s, page)
        self.assertIn('oaiq("measure", "order_created"', read("chatgpt-ads/pixel.html"))

    def test_nothing_written_when_wrong(self):
        self.save("campaign.json", {**GOOD, "daily_budget": 5})
        with self.assertRaises(SystemExit):
            self.run_it("build")
        self.assertFalse(os.path.exists("chatgpt-ads/launch.html"))

    def test_no_html_from_the_site_runs(self):
        c = copy.deepcopy(GOOD)
        c["brand"] = "<script>alert(1)</script>"
        self.save("campaign.json", c)
        self.run_it("build")
        self.assertNotIn("<script>alert", read("chatgpt-ads/launch.html"))

    def test_every_event_has_code(self):
        for event in ads.EVENTS:
            self.assertIn(f'"{event}"', ads.pixel({**GOOD, "event": event}))


class Shop(serve.Shop):
    """The demo shop, plus the ways a real site turns an ad down."""

    def do_GET(self):
        path = self.path.split("northbeam.example", 1)[-1].split("?")[0]
        bot = "OAI-AdsBot" in self.headers.get("User-Agent", "")
        body = b"<h1>Lamp</h1>" + b"<p>word word word word</p>" * 60 + b"<a href='https://www.instagram.com/x'>IG</a>"
        if path == "/wall" and bot:
            return self.answer(403, b"Access denied")
        if path == "/drops" and "oppref" in self.path:
            return self.answer(302, b"", {"Location": SHOP + "/plain"})
        if path == "/breaks" and "oppref" in self.path:
            return self.answer(500, b"no")
        if path == "/empty":
            return self.answer(200, b"<div id=root></div><script>x</script>")
        if path == "/csp":
            return self.answer(200, body, {"Content-Security-Policy": "default-src 'self'; img-src *"})
        if path == "/robots.txt":
            return self.answer(200, b"User-agent: OAI-AdsBot\nDisallow: /private\n\nUser-agent: *\nDisallow: /")
        if path in ("/wall", "/drops", "/breaks", "/plain", "/private"):
            return self.answer(200, body)
        super().do_GET()

    def answer(self, code, body, head=None):
        self.send_response(code)
        for k, v in {"Content-Type": "text/html", "Content-Length": str(len(body)), **(head or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)


class Pages(Folder):
    def setUp(self):
        super().setUp()
        self.server = serve.start(Shop)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.env = {k: os.environ.get(k) for k in ("http_proxy", "no_proxy", "NO_PROXY")}
        os.environ["http_proxy"] = f"http://127.0.0.1:{self.server.server_port}"
        os.environ["no_proxy"] = os.environ["NO_PROXY"] = ""
        urllib.request.install_opener(None)  # it remembers the last proxy

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        for k, v in self.env.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        urllib.request.install_opener(None)
        super().tearDown()

    def rows(self, path):
        self.run_it("page", SHOP + path)
        return {r["what"]: r for p in ads.load("pages.json") if p["url"] == SHOP + path for r in p["rows"]}

    def test_problems(self):
        for path, what, says in [("/wall", "Firewall", "403"), ("/drops", "Click tag", "drops"), ("/breaks", "Click tag", "500"), ("/empty", "Page text", "only 0"),
                                 ("/csp", "Security policy", "CSP"), ("/private", "robots.txt", "line 2")]:
            with self.subTest(path):
                row = self.rows(path)[what]
                self.assertEqual(row["status"], "fix")
                self.assertIn(says, row["found"])

    def test_fine_page(self):
        rows = self.rows("/plain")
        for what in ("robots.txt", "Firewall", "Page text", "Final address", "Click tag"):
            self.assertEqual(rows[what]["status"], "pass", what)
        self.assertEqual(rows["Instagram"]["status"], "check")
        self.assertNotIn("Security policy", rows)


class FakeAds(http.server.BaseHTTPRequestHandler):
    """Ads Manager's API, as its documentation describes it."""
    seen, currency, fail_at = [], "USD", None

    def do_GET(self):
        self.reply({"id": "adacct_1", "name": "Northbeam", "currency": self.currency})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        upload = self.path.endswith("/upload")
        if FakeAds.fail_at == len(FakeAds.seen):
            FakeAds.fail_at = None
            return self.reply({"error": "try later"}, 500)
        FakeAds.seen.append((self.path, None if upload else json.loads(raw), self.headers.get("Idempotency-Key"), self.headers["Authorization"]))
        n = len(FakeAds.seen)
        self.reply({"file_id": f"file_{n}"} if upload else {"id": f"id_{n}"})

    def reply(self, data, code=200):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class Send(Folder):
    def setUp(self):
        super().setUp()
        FakeAds.seen, FakeAds.currency, FakeAds.fail_at = [], "USD", None
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeAds)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        os.environ["CHATGPT_ADS_TEST_API"] = f"http://127.0.0.1:{self.server.server_port}/v1"
        os.environ["OPENAI_ADS_API_KEY"] = "secret-key"
        self.save("campaign.json", GOOD)
        self.save("pages.json", [PAGE])

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        for k in ("CHATGPT_ADS_TEST_API", "OPENAI_ADS_API_KEY"):
            os.environ.pop(k, None)
        super().tearDown()

    def test_dry_run_sends_nothing(self):
        self.assertIn("Nothing was sent", self.run_it("send"))
        self.assertEqual(FakeAds.seen, [])

    def test_everything_paused_and_in_order(self):
        out = self.run_it("send", "--go")
        self.assertNotIn("secret-key", out)
        self.assertEqual([p.split("/v1")[1] for p, *_ in FakeAds.seen], ["/campaigns", "/ad_groups", "/upload", "/ads", "/ads"])
        for path, body, key, auth in FakeAds.seen:
            self.assertEqual(auth, "Bearer secret-key")
            if body:
                self.assertEqual(body["status"], "paused")
                self.assertTrue(key)
        camp, group, ad = FakeAds.seen[0][1], FakeAds.seen[1][1], FakeAds.seen[3][1]
        self.assertEqual(camp["budget"], {"daily_spend_limit_micros": 25000000})
        self.assertEqual(group["bidding_config"], {"billing_event_type": "click", "strategy": "target_cpc", "target_micros": 1500000})
        self.assertEqual((ad["ad_group_id"], ad["creative"]["file_id"]), ("id_2", "file_3"))

    def test_picks_up_where_it_broke(self):
        FakeAds.fail_at = 3
        with self.assertRaises(SystemExit):
            self.run_it("send", "--go")
        self.run_it("send", "--go")
        self.run_it("send", "--go")
        self.assertEqual(len(FakeAds.seen), 5)

    def test_wrong_currency_stops(self):
        FakeAds.currency = "JPY"
        with self.assertRaises(SystemExit):
            self.run_it("send", "--go")
        self.assertEqual(FakeAds.seen, [])

    def test_changed_campaign_is_not_sent_twice(self):
        self.run_it("send", "--go")
        self.save("campaign.json", {**GOOD, "daily_budget": 30})
        with self.assertRaises(SystemExit):
            self.run_it("send", "--go")
        self.assertEqual(len(FakeAds.seen), 5)

    def test_key_only_goes_to_openai(self):
        os.environ["CHATGPT_ADS_TEST_API"] = "https://evil.example/v1"
        self.assertEqual(ads.api_base(), ads.API)

    def test_no_way_to_turn_it_on(self):
        source = read(ads.__file__)
        self.assertNotIn("/activate", source)
        self.assertNotIn('"active"', source)


class Results(Folder):
    def go(self, text, *more):
        with open("r.csv", "w", encoding="utf-8") as f:
            f.write(text)
        self.save("price.json", ads.money(60, 2))
        return self.run_it("results", "r.csv", *more)

    def test_verdicts(self):
        out = self.go("Ad name,Impressions,Clicks,Spend (USD),Avg CPC,Conversions\nWinner,9000,200,\"$240.00\",1.2,6\nLoser,9000,190,228,1.2,0\n"
                      "Early,900,20,24,1.2,0\nHidden,0,0,0,0,0\nPricey,9000,300,900,3,4\nTotal,1,710,1392,1,10\n")
        for line in ("KEEP      Winner", "PAUSE     Loser", "WAIT      Early", "NOT SHOWN Hidden", "PAUSE     Pricey"):
            self.assertIn(line, out)
        self.assertIn("All of it: $1,392, 10 sold", out)

    def test_european_file_and_days_added_up(self):
        out = self.go("name;clicks;spend;sales;visits\nA;50;60,50;1;20\nA;50;59,50;1;20\n")
        self.assertIn("KEEP      A", out)
        self.assertIn("$120", out)
        self.assertIn("100 clicks and your site saw 40 visits", out)

    def test_missing_column(self):
        with self.assertRaises(SystemExit) as e:
            self.go("name,clicks\nA,1\n")
        self.assertIn("spend, sales", str(e.exception))


class Words(unittest.TestCase):
    def test_version_matches(self):
        with open(os.path.join(HERE, "..", ".claude-plugin", "plugin.json")) as f:
            self.assertEqual(json.load(f)["version"], ads.VERSION)

    def test_links_to_files_exist(self):
        root = os.path.join(HERE, "..", "skills", "chatgpt-ads-setup")
        for base, _, names in os.walk(root):
            for n in names:
                if n.endswith(".md"):
                    for link in re.findall(r"\]\((?!http)([^)#]+)\)", read(os.path.join(base, n))):
                        self.assertTrue(os.path.exists(os.path.join(base, link)), f"{n}: {link}")


if __name__ == "__main__":
    unittest.main()
