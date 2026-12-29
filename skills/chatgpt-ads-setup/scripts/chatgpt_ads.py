#!/usr/bin/env python3
"""chatgpt-ads-setup: get a ChatGPT ads campaign ready to launch.

  python3 chatgpt_ads.py page  mystore.com/lamp ...    can OpenAI's ad robot open and approve these pages?
  python3 chatgpt_ads.py price --profit 60 --rate 2    the most you can pay per click, and what a fair test costs
  python3 chatgpt_ads.py build                         check chatgpt-ads/campaign.json, write launch.html
  python3 chatgpt_ads.py send                          show what would be created in Ads Manager (sends nothing)
  python3 chatgpt_ads.py send --go                     create it there, everything PAUSED
  python3 chatgpt_ads.py results export.csv            which ads to keep, which to pause, which need more time

Standard library only. `page` reads public pages. `send --go` is the only command
that writes anywhere, and it can't turn an ad on. No telemetry.
"""
import argparse
import base64
import csv
import datetime
import hashlib
import html
import io
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zlib
from html.parser import HTMLParser

VERSION = "1.0.3"
OUT = "chatgpt-ads"
PAUSE = 0.5  # seconds between visits to the same site
API = "https://api.ads.openai.com/v1"
BROWSER = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
ADSBOT = "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-AdsBot/1.0; +https://openai.com/adsbot"

# Smallest daily budget by currency. help.openai.com/articles/20001210, read 28 Dec 2026.
MIN_DAILY = {
    "AED": 65, "AUD": 25, "BRL": 40, "CAD": 25, "CHF": 20, "CLP": 3750, "COP": 10000, "CZK": 350, "DKK": 110, "EUR": 15,
    "GBP": 15, "HUF": 5500, "IDR": 90000, "ILS": 60, "INR": 725, "JPY": 2500, "KRW": 25000, "KZT": 1375, "MXN": 150,
    "MYR": 35, "NGN": 3250, "NOK": 160, "NZD": 25, "PEN": 13, "PHP": 300, "PKR": 2100, "PLN": 65, "QAR": 60, "RON": 80,
    "SAR": 50, "SEK": 175, "SGD": 25, "THB": 205, "TWD": 360, "USD": 25, "VND": 120000, "ZAR": 83}
NO_CENTS = {"JPY", "KRW", "CLP", "VND"}
SIGN = {"USD": "$", "EUR": "€", "GBP": "£"}
TITLE = (3, 50, 16, 24)  # shortest, longest, and the range OpenAI recommends
TEXT = (1, 100, 32, 48)

# The events a campaign can aim at, and the data shape each one needs. developers.openai.com/ads/supported-events
EVENTS = {
    "order_created": ("contents", "someone pays"), "lead_created": ("customer_action", "a lead form is accepted"),
    "registration_completed": ("customer_action", "an account is created"),
    "appointment_scheduled": ("customer_action", "a call or visit is booked"),
    "trial_started": ("plan_enrollment", "a trial starts"), "subscription_created": ("plan_enrollment", "a plan is paid"),
    "checkout_started": ("contents", "checkout opens"), "items_added": ("contents", "something goes in the cart"),
    "contents_viewed": ("contents", "a product is viewed"), "page_viewed": ("contents", "a page is viewed")}

WALL = re.compile(r"verify you are (?:a )?human|access denied|just a moment\.\.\.|attention required|unusual traffic|"
                  r"are you a robot|cf-chl|enable javascript and cookies to continue", re.I)
CHATS = re.compile(r"^https?://(?:www\.)?(?:wa\.me|(?:api|chat)\.whatsapp\.com|t\.me|m\.me|discord\.gg)(?:/|$)", re.I)
INSTAGRAM = re.compile(r"^https?://(?:www\.)?(?:instagram\.com|instagr\.am|ig\.me)(?:/|$)", re.I)
STORES = re.compile(r"^https?://(?:apps\.apple\.com|itunes\.apple\.com|play\.google\.com)(?:/|$)", re.I)
MONEY = re.compile(r"(?:US\$|[$€£¥₹])\s?\d(?:[\d.,]*\d)?|\b\d(?:[\d.,]*\d)?\s?(?:€|£|USD\b|EUR\b|GBP\b)")
FACT = re.compile(r"\d(?:[\d.,]*\d)?")
BOAST = re.compile(r"\b(?:best|guaranteed?|leading|top[- ]rated|cheapest|fastest|award[- ]winning|number one|risk[- ]free|proven)\b|#\s?1\b", re.I)
FREE = re.compile(r"\bfree\b", re.I)
PRICE = re.compile(r"(?:[$€£¥]|\b(?:USD|EUR|GBP|CAD|AUD)\b)\s?(\d(?:[\d.,]*\d)?)|(\d(?:[\d.,]*\d)?)\s?(?:[€£]|\b(?:USD|EUR|GBP|CAD|AUD|dollars?|euros?|pounds?)\b)", re.I)
# Words that promise something. The page has to use the same one.
CLAIM = re.compile(r"\b(?:lifetime|warranty|warranties|refund\w*|money[- ]back|half (?:price|off)|on sale|discount\w*|(?:same|next)[- ]day|overnight|certified|clinically|approved|recommended by|(?:doctors?|dentists?|experts?|vets?) (?:\w+ )?recommend\w*|"
                   r"official|organic|handmade|unlimited|instant\w*|(?:ends?|today|tonight) (?:only|today|tonight|soon|tomorrow)|last chance|limited (?:time|offer|edition)|selling fast|almost gone|only \d+ left)\b", re.I)
ORDER = re.compile(r"^\s*(?:please\s+)?(?:show|target|display|only show|serve|exclude|don'?t show|do not show)\b|\bthis ad\b", re.I)
QUESTION = re.compile(r"\?\s*$|^(?:what|how|why|which|who|when|where|is|are|can|does|do)\b", re.I)
LIMITED = [  # openai.com/policies/ad-policies, updated 21 Dec 2026
    ("Not allowed", r"casino|betting|lottery|cannabis|\bthc\b|vape|vaping|nicotine|cigarette|tobacco|\bwine\b|\bbeer\b|vodka|whisk(?:e)?y|dating app|escort|detox|diet pill|elect(?:ion|oral)|vote for"),
    ("Needs OpenAI's approval first, US only", r"mortgage|personal loan|credit card|brokerage|insurance|supplement|dental|dentist|clinic|prescription|therap(?:y|ist)|lawyer|attorney|law firm|legal advice"),
]


# ------------------------------------------------------------------ reading pages

def fetch(url, ua, limit=4_000_000, timeout=20):
    """GET one public page. Never sends cookies or a login."""
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
                                               "Accept-Language": "en-US,en;q=0.9", "Accept-Encoding": "gzip, deflate"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw, status, final, head = r.read(limit), r.status, r.geturl(), r.headers
    except urllib.error.HTTPError as e:
        try:
            raw = e.read(limit)
        except Exception:
            raw = b""
        status, final, head = e.code, e.url or url, e.headers
    except Exception as e:
        return {"status": None, "error": f"{type(e).__name__}: {e}"[:160], "url": url, "body": "", "headers": {}}
    enc = (head.get("Content-Encoding") or "").lower()
    try:
        raw = zlib.decompressobj(31).decompress(raw) if "gzip" in enc else zlib.decompress(raw) if "deflate" in enc else raw
    except Exception:
        pass
    m = re.search(r"charset=([\w-]+)", head.get("Content-Type") or "")
    try:
        body = raw.decode(m.group(1) if m else "utf-8", errors="replace")
    except LookupError:
        body = raw.decode("utf-8", errors="replace")
    return {"status": status, "error": None, "url": final, "body": body, "headers": {k.lower(): v for k, v in head.items()}}


def robots_rule(text, bot, url):
    """(allowed, deciding line number) for one bot. Longest pattern wins, Allow wins a tie (RFC 9309)."""
    groups, agents, rules, seen = [], [], [], False
    for n, line in enumerate(text.splitlines(), 1):
        key, _, val = (s.strip() for s in line.split("#", 1)[0].partition(":"))
        key = key.lower()
        if key == "user-agent":
            if seen:
                groups.append((agents, rules))
                agents, rules, seen = [], [], False
            agents.append(val.lower())
        elif key in ("allow", "disallow") and agents:
            seen = True
            if val:
                rules.append((key == "allow", val, n))
    groups.append((agents, rules))
    who = bot.lower() if any(bot.lower() in a for a, _ in groups) else "*"
    parts = urllib.parse.urlsplit(url)
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    best = None
    for allow, pat, n in (r for a, rs in groups if who in a for r in rs):
        end = pat.endswith("$")
        rx = "".join(".*" if c == "*" else re.escape(c) for c in (pat[:-1] if end else pat)) + ("$" if end else "")
        if re.match(rx, path) and (best is None or (len(pat), allow) > best[0]):
            best = ((len(pat), allow), allow, n)
    return (True, None) if best is None else best[1:]


class Page(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg"}

    def __init__(self, body):
        super().__init__(convert_charrefs=True)
        self.parts, self.links, self.meta, self.icons, self.h1, self.title = [], [], {}, [], "", ""
        self._skip, self._in, self.password = 0, None, False
        try:
            self.feed(body)
            self.close()
        except Exception:
            pass
        self.text = re.sub(r"\s+", " ", "".join(self.parts)).strip()
        self.words = len(re.findall(r"\w+", self.text))
        self.h1, self.title = (re.sub(r"\s+", " ", s).strip() for s in (self.h1, self.title))

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag in self.SKIP:
            self._skip += 1
        self.parts.append(" ")
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "meta" and a.get("content"):
            self.meta.setdefault((a.get("property") or a.get("name") or "").lower(), a["content"])
        elif tag == "link" and "icon" in a.get("rel", "").lower():
            self.icons.append(a.get("href"))
        elif tag == "input" and a.get("type", "").lower() == "password":
            self.password = True
        elif (tag == "h1" and not self.h1) or (tag == "title" and not self.title and not self._skip):
            self._in = tag

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in self.SKIP:
            self._skip = max(0, self._skip - 1)

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self._skip = max(0, self._skip - 1)
        if tag == self._in:
            self._in = None
        self.parts.append(" ")

    def handle_data(self, data):
        if self._in == "title":
            self.title += data
        elif not self._skip:
            self.parts.append(data)
            if self._in == "h1":
                self.h1 += data


def host(url):
    h = (urllib.parse.urlsplit(url).hostname or "").lower()
    return h[4:] if h.startswith("www.") else h


def full(url):
    return url if re.match(r"https?://", url, re.I) else "https://" + url


def with_query(url, extra):
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit(p._replace(query="&".join(x for x in (p.query, extra) if x)))


def blocked_by_csp(headers):
    """Which of the pixel's addresses the page's security policy would refuse."""
    policy = headers.get("content-security-policy", "")
    rules = {}
    for part in policy.split(";"):
        bits = part.split()
        if bits:
            rules.setdefault(bits[0].lower(), [b.lower() for b in bits[1:]])
    out = []
    for name, needed in (("script-src", "bzrcdn.openai.com"), ("connect-src", "bzr.openai.com"), ("connect-src", "bzrcdn.openai.com"), ("img-src", "bzr.openai.com")):
        allowed = rules.get(name, rules.get("default-src"))
        if allowed is None:
            continue
        if not any(a in ("*", "https:") or a.split("://")[-1].strip("/") in (needed, "*.openai.com") for a in allowed):
            out.append(f"{name} https://{needed}")
    return out


def check_page(url, robots):
    """Every reason OpenAI's reviewer could turn this page down, one row each."""
    rows = []

    def add(what, status, found, fix=""):
        rows.append({"what": what, "status": status, "found": found, "fix": fix})

    seen = fetch(url, BROWSER)
    time.sleep(PAUSE)
    bot = fetch(url, ADSBOT)
    best = seen if seen["status"] and seen["status"] < 400 else bot
    page, final = Page(best["body"]), best["url"]
    out = {"url": url, "final": final, "title": page.title, "h1": page.h1, "text": page.text[:60000], "rows": rows,
           "price": (MONEY.search(page.text) or [None])[0], "image": urllib.parse.urljoin(final, page.meta["og:image"]) if page.meta.get("og:image") else None}

    if seen["status"] is None and bot["status"] is None:
        add("Page", "fix", seen["error"] or "no answer", "Check the address. If it opens in your browser, this computer has no network access.")
        return out

    rule = robots.get(urllib.parse.urlsplit(final)[1], "")
    ok, line = robots_rule(rule, "OAI-AdsBot", final)
    add("robots.txt", "pass" if ok else "fix", "OAI-AdsBot is allowed" if ok else f"line {line} blocks OAI-AdsBot",
        "" if ok else "Add two lines to robots.txt: \"User-agent: OAI-AdsBot\" and \"Allow: /\"")

    words = Page(bot["body"]).words
    wall = WALL.search(bot["body"][:60000]) if words < 250 else None
    if bot["status"] is None or bot["status"] >= 400 or wall:
        why = f"a visit with its name got {bot['status'] or 'no answer'}" + (f" (\"{wall.group(0)}\")" if wall else "")
        same = seen["status"] == bot["status"]
        add("Firewall", "fix" if not same or wall else "check", why + ("" if not same else ", and so did a normal browser"),
            "Allow OAI-AdsBot in your firewall (Cloudflare: Security > Bots). Its real addresses: https://openai.com/adsbot.json")
    else:
        add("Firewall", "pass", f"a visit with its name got the page ({bot['status']})")

    if words >= 80:
        add("Page text", "pass", f"{words} words before JavaScript runs")
    elif not wall:
        add("Page text", "fix", f"only {words} words before JavaScript runs", "Serve the headline, the price and the offer in the page's own HTML.")

    if STORES.match(final) or INSTAGRAM.match(final) or CHATS.match(final):
        add("Final address", "fix", f"it ends on {host(final)}", "OpenAI refuses app stores, Instagram and chat links. Send people to a page on your site.")
    elif "html" not in best["headers"].get("content-type", "text/html"):
        add("Final address", "fix", f"it's a {best['headers'].get('content-type')} file", "Send people to a normal web page.")
    elif host(final) != host(url):
        add("Final address", "check", f"it moves to {host(final)}", "Put the final address in the ad.")
    else:
        add("Final address", "pass", "it stays on your site")
    if page.password and page.words < 200:
        add("Login", "fix", "it asks for a password", "Use a page anyone can read.")

    time.sleep(PAUSE)
    click = fetch(with_query(url, "utm_source=chatgpt&oppref=test123"), BROWSER)
    if seen["status"] and seen["status"] < 400:
        if click["status"] is None or click["status"] >= 400:
            add("Click tag", "fix", f"with OpenAI's tag on the end, the page answers {click['status'] or 'nothing'}", "Let unknown URL parameters through. Every ad click carries one named oppref.")
        elif "oppref=test123" not in click["url"]:
            add("Click tag", "fix", "a redirect drops OpenAI's oppref tag", "Keep the query string when you redirect, or sales won't be counted.")
        else:
            add("Click tag", "pass", "the tag that counts sales stays on")

    refused = blocked_by_csp(best["headers"])
    has = "bzrcdn.openai.com" in best["body"] or "oaiq(" in best["body"]
    if refused:
        add("Security policy", "fix", "your security policy (CSP) blocks it", "Add to your CSP: " + "; ".join(refused))
    add("Tracking code", "pass" if has else "check", "OpenAI's pixel is there" if has else "OpenAI's pixel isn't in the HTML", "" if has else "Paste pixel.html before you spend. Skip this if a tag manager loads it.")

    insta = [l for l in page.links if INSTAGRAM.match(l)]
    if insta:
        add("Instagram", "check", f"it links to {insta[0][:60]}",
            "OpenAI's rule says ad pages \"may not link to Instagram\". It doesn't say if a footer icon counts. Take it off the ad's page to be safe.")
    if not page.icons:
        ico = fetch(urllib.parse.urljoin(final, "/favicon.ico"), BROWSER, limit=2000)
        if ico["status"] != 200:
            add("Site icon", "fix", "no favicon found", "Add one. It's part of your brand review.")
    if urllib.parse.urlsplit(final).path in ("", "/"):
        add("Home page", "check", "the ad would open your home page", "Send each ad to the page that sells exactly what it says.")
    return out


def load(name, default=None):
    try:
        with open(os.path.join(OUT, name), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except ValueError as e:
        sys.exit(f"{OUT}/{name} is not valid JSON: {e}")


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def write(name, text):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(text)


MARK = {"pass": "OK", "fix": "FIX", "check": "LOOK"}


def cmd_page(a):
    pages, robots = [], {}
    for url in dict.fromkeys(full(u) for u in a.urls):
        p = urllib.parse.urlsplit(url)
        if p.netloc not in robots:
            r = fetch(f"{p.scheme}://{p.netloc}/robots.txt", ADSBOT)
            robots[p.netloc] = r["body"] if r["status"] == 200 and "<html" not in r["body"][:500].lower() else ""
            www = p.netloc[4:] if p.netloc.startswith("www.") else "www." + p.netloc
            robots.setdefault(www, robots[p.netloc])
        got = check_page(url, robots)
        pages.append(got)
        print(f"\n{got['url']}")
        for r in got["rows"]:
            print(f"  {MARK[r['status']]:<5}{r['what']}: {r['found']}")
            if r["fix"] and r["status"] != "pass":
                print(f"       {r['fix']}")
    old = [q for q in load("pages.json", []) if q["url"] not in {g["url"] for g in pages}]
    write("pages.json", json.dumps(old + pages, indent=1, ensure_ascii=False))
    n = sum(r["status"] == "fix" for g in pages for r in g["rows"])
    print(f"\n{n} to fix before you pay for a click." if n else "\nNothing here stops an ad.")
    print("The robot's visit is a test with its name, not OpenAI itself. Your firewall log shows what really happens.")


# ------------------------------------------------------------------ money

def cash(x, cur):
    n = f"{x:,.0f}" if cur in NO_CENTS or (x >= 100 and abs(x - round(x)) < 0.005) else f"{x:,.2f}"
    return f"{SIGN[cur]}{n}" if cur in SIGN else f"{n} {cur}"


def money(profit, rate, close=100.0, keep=0.0, cur="USD", daily=None):
    """What one click may cost, and how many clicks prove an ad doesn't sell."""
    per_result = profit * close / 100 * (1 - keep / 100)
    limit = per_result * rate / 100
    clicks = math.ceil(math.log(0.05) / math.log(1 - rate / 100)) if rate < 100 else 1
    low = daily or MIN_DAILY.get(cur)
    cost = clicks * limit
    return {"currency": cur, "profit": profit, "rate": rate, "close": close, "keep": keep, "per_result": round(per_result, 4),
            "per_click": round(limit, 4), "clicks": clicks, "test_cost": round(cost, 2), "daily": low, "days": math.ceil(cost / low) if low else None}


def verdict(m):
    if m["currency"] != "USD":
        return "look", "The reported click prices are in US dollars. Compare your limit with what you pay on Google today."
    if m["per_click"] < 0.76:
        return "stop", "Every US test we found paid more than this for a click. Don't buy yet: advertise something that earns more, or fix the page first."
    if m["per_click"] < 3:
        return "tight", "Most US tests we found paid $3 or more for a click. You need cheap clicks or a page that sells better. Test small."
    return "go", "That covers the $3 a click that most US tests paid. Test it."


def cmd_price(a):
    for name, v, top in (("--profit", a.profit, None), ("--rate", a.rate, 100), ("--close", a.close, 100)):
        if v <= 0 or (top and v > top):
            sys.exit(f"{name} must be above 0" + (f" and at most {top}" if top else ""))
    if not 0 <= a.keep < 100:
        sys.exit("--keep must be from 0 to 99")
    cur = a.currency.upper()
    m = money(a.profit, a.rate, a.close, a.keep, cur, a.daily)
    m["verdict"], m["why"] = verdict(m)
    m["guess"] = a.guess
    if a.close < 100 and m["verdict"] != "stop":
        m["why"] += " Careful: in most tests by companies that sell to companies, the clicks came and good leads didn't."
    write("price.json", json.dumps(m, indent=1))
    per = "lead" if a.close < 100 else "sale"
    print(f"The most you can pay per click   {cash(m['per_click'], cur)}")
    print(f"The most you can pay per {per:<8}{cash(m['per_result'], cur)}")
    print(f"Clicks before you can judge it   {m['clicks']}")
    print(f"What that test costs             {cash(m['test_cost'], cur)} at your limit" + (f", {m['days']} days at {cash(m['daily'], cur)} a day" if m["days"] else ""))
    print("\n" + m["why"])
    print(f"{m['clicks']} clicks with no {per} means your {a.rate:g}% guess is almost surely too high.")


# ------------------------------------------------------------------ campaign.json

def picture(path):
    """(kind, width, height) of a PNG or JPEG, read from its header."""
    with open(path, "rb") as f:
        b = f.read(262144)
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "PNG", int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")
    if b[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(b):
            if b[i] != 0xFF:
                i += 1
                continue
            k = b[i + 1]
            if k in (0xFF, 0x01) or 0xD0 <= k <= 0xD8:
                i += 1 if k == 0xFF else 2
                continue
            if 0xC0 <= k <= 0xCF and k not in (0xC4, 0xC8, 0xCC):
                return "JPEG", int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big")
            i += 2 + int.from_bytes(b[i + 2:i + 4], "big")
        return "JPEG", 0, 0
    return None, 0, 0


def number(s):
    """1,299.00 and 1.299,00 are the same number."""
    s = s.strip(".,")
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", s):
        return float(re.sub(r"[.,]", "", s))
    m = re.fullmatch(r"(.*?)[.,](\d{1,2})", s)
    return float(re.sub(r"[.,]", "", m.group(1)) + "." + m.group(2)) if m else float(re.sub(r"[.,]", "", s))


def check_campaign(c, pages):
    """(errors, warnings). An error means OpenAI refuses it, or the ad says something the page doesn't."""
    bad, warn = [], []
    cur = str(c.get("currency", "")).upper()
    for key in ("name", "brand", "currency", "countries", "goal", "daily_budget", "target", "groups"):
        if not c.get(key):
            bad.append(f"campaign: \"{key}\" is missing")
    if bad:
        return bad, warn
    goal, daily, target = c["goal"], c["daily_budget"], c["target"]
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0 for x in (daily, target)):
        return ["campaign: daily_budget and target must be plain numbers above 0"], warn
    if goal not in ("clicks", "conversions"):
        bad.append("campaign: goal is \"clicks\" or \"conversions\"")
    if goal == "conversions" and c.get("event") not in EVENTS:
        bad.append("campaign: a conversions goal needs one \"event\": " + ", ".join(EVENTS))
    if not isinstance(c["countries"], list) or not all(re.fullmatch(r"[A-Z]{2}", str(x)) for x in c["countries"]):
        bad.append("campaign: countries is a list of two-letter codes, like [\"US\"]")
    if cur not in MIN_DAILY:
        warn.append(f"campaign: no known minimum budget for {cur}. Look it up in Ads Manager")
    elif daily < MIN_DAILY[cur]:
        bad.append(f"campaign: the smallest daily budget is {cash(MIN_DAILY[cur], cur)}, you wrote {cash(daily, cur)}")
    if target > daily:
        bad.append(f"campaign: the target ({cash(target, cur)}) is bigger than the daily budget ({cash(daily, cur)}). OpenAI refuses that")
    if c.get("end") and not re.fullmatch(r"\d{4}-\d\d-\d\d", str(c["end"])):
        bad.append("campaign: end is a date like 2027-01-31")

    said = {p["url"].rstrip("/"): p for p in pages}
    names, hints_seen, urls = set(), {}, set()
    for i, g in enumerate(c["groups"], 1):
        at = f"group {i}" + (f" ({g['name']})" if g.get("name") else "")
        if len(str(g.get("name", ""))) < 3:
            bad.append(f"{at}: needs a name of 3 letters or more")
        if str(g.get("name", "")).lower() in names:
            bad.append(f"{at}: two groups have this name")
        names.add(str(g.get("name", "")).lower())
        url = str(g.get("url", ""))
        if re.match(r"https?://(?:localhost|127\.0\.0\.1)(?::\d+)?(?:/|$)", url):
            warn.append(f"{at}: {url} is on your own computer, so nobody else can open it. Put the live address before you launch")
        elif not re.match(r"https?://[^/\s]+\.[^\s]+$", url) or len(url) > 2048:
            bad.append(f"{at}: url must be a full https address")
        urls.add(url)
        page = said.get(url.rstrip("/"))
        if page is None:
            warn.append(f"{at}: nobody checked {url or 'its page'} yet. Run: page {url}")
        elif any(r["status"] == "fix" for r in page["rows"]):
            warn.append(f"{at}: its page has something to fix first (" + "; ".join(r["found"] for r in page["rows"] if r["status"] == "fix") + ")")

        hints = g.get("hints") or []
        if not hints:
            bad.append(f"{at}: no hints. They are how ChatGPT knows when you fit")
        for h in hints:
            if ORDER.search(h):
                bad.append(f"{at}: \"{h}\" is an order. Hints can't target or exclude anyone. Describe the offer or the buyer")
            elif len(h.split()) < 4:
                warn.append(f"{at}: \"{h}\" reads like a keyword. Write the situation")
            elif QUESTION.search(h):
                warn.append(f"{at}: \"{h}\" is someone asking, not someone buying")
            if h.lower() in hints_seen and hints_seen[h.lower()] != i:
                warn.append(f"{at}: \"{h}\" is also in group {hints_seen[h.lower()]}")
            hints_seen.setdefault(h.lower(), i)

        img = g.get("image")
        if not img:
            warn.append(f"{at}: no picture yet. It needs a square one, 640 to 1200 pixels wide" + (f": {g['picture']}" if g.get("picture") else ". Write what it should show in \"picture\""))
        else:
            try:
                kind, w, h = picture(os.path.join(OUT, img))
                if not kind:
                    bad.append(f"{at}: {img} is not a PNG or JPEG")
                elif w != h:
                    bad.append(f"{at}: {img} is {w} x {h}. It must be square")
                elif w < 640:
                    bad.append(f"{at}: {img} is {w} pixels wide. The smallest is 640")
                elif w > 1200:
                    warn.append(f"{at}: {img} is {w} pixels wide. Bulk upload stops at 1200")
            except OSError:
                bad.append(f"{at}: can't open {OUT}/{img}")

        ads = g.get("ads") or []
        if len(ads) < 2:
            (warn if ads else bad).append(f"{at}: {'one ad' if ads else 'no ads'}. Write 3, each with its own reason to click")
        titles = set()
        for ad in ads:
            t, x = str(ad.get("title", "")), str(ad.get("text", ""))
            where = f"{at}, \"{t}\""
            for what, s, (lo, hi, a, b) in (("title", t, TITLE), ("text", x, TEXT)):
                if not lo <= len(s) <= hi:
                    bad.append(f"{where}: the {what} is {len(s)} characters. The limit is {lo} to {hi}")
                elif not a <= len(s) <= b + (6 if what == "title" else 12):
                    warn.append(f"{where}: the {what} is {len(s)} characters. OpenAI suggests {a} to {b}")
            if t.lower() in titles:
                bad.append(f"{where}: two ads in this group have the same title")
            titles.add(t.lower())
            both = f"{t} {x}"
            if "!" in both or re.search(r"\b[A-Z]{5,}\b", both):
                warn.append(f"{where}: drop the shouting")
            if re.search(r"chatgpt|openai", both, re.I):
                bad.append(f"{where}: an ad can't look like it comes from ChatGPT")
            if page:
                text = page["text"]
                have = {number(n) for n in FACT.findall(text)}
                for n in FACT.findall(both):
                    if number(n) not in have:
                        bad.append(f"{where}: \"{n}\" isn't on the page it opens")
                prices = {number(m[1] or m[2]) for m in PRICE.finditer(text)}
                for m in PRICE.finditer(both):
                    n = number(m[1] or m[2])
                    if n in have and n not in prices:
                        bad.append(f"{where}: {m.group(0).strip()} isn't a price on the page it opens. The page has that number for something else")
                for rx in (BOAST, FREE, CLAIM):
                    for m in rx.finditer(both):
                        if not re.search(re.escape(m.group(0)), text, re.I):
                            bad.append(f"{where}: \"{m.group(0)}\" isn't on the page it opens")
            for label, rx in LIMITED:
                m = re.search(rf"\b(?:{rx})", " ".join([both, *hints]), re.I)
                if m:
                    warn.append(f"{where}: \"{m.group(0)}\" may be a limited subject. {label}. Read openai.com/policies/ad-policies")
                    break
    if len(c["groups"]) > 1 and len(urls) == 1:
        warn.append("campaign: every group opens the same page. A page for each situation sells better")
    if goal == "clicks" and not c.get("event"):
        warn.append("campaign: no \"event\". Name the one you'll count, so the tracking code is ready before you spend")
    m = load("price.json")
    if m:
        top = m["per_click"] if goal == "clicks" else m["per_result"]
        if m["currency"] != cur:
            warn.append(f"campaign: your price check was in {m['currency']}, the campaign is in {cur}")
        elif target > top + 0.005:
            warn.append(f"campaign: the target {cash(target, cur)} is over your limit of {cash(top, cur)}. You lose money on every {'click' if goal == 'clicks' else 'sale'}")
    return bad, list(dict.fromkeys(warn))


def pixel(c):
    event = c.get("event") or "order_created"
    shape, when = EVENTS[event]
    cur = c["currency"].upper()
    data = {"type": shape}
    note = ""
    if event in ("order_created", "subscription_created", "checkout_started"):
        data.update({"amount": "PUT-THE-REAL-TOTAL-HERE", "currency": cur})
        note = "  // amount is a whole number in cents: 12900 means $129.00.\n" if cur == "USD" else "  // amount is a whole number in the smallest unit (cents): 12900 means 129.00.\n"
        if cur in NO_CENTS:
            note = "  // This currency has no cents: 12900 means 12,900.\n"
    if shape == "plan_enrollment":
        data["plan_id"] = "YOUR-PLAN-NAME"
    body = json.dumps(data, indent=2)
    return f"""<!-- 1. On every page, high up in <head>. Get YOUR-PIXEL-ID in Ads Manager > Conversions.
     If you ask for cookie consent, load this only after a yes. -->
<script>
  (function (w, d, s, u) {{
    if (w.oaiq) return;
    var q = function () {{ q.q.push(arguments); }};
    q.q = [];
    w.oaiq = q;
    var js = d.createElement(s);
    js.async = true;
    js.src = u;
    var f = d.getElementsByTagName(s)[0];
    f.parentNode.insertBefore(js, f);
  }})(window, document, "script", "https://bzrcdn.openai.com/sdk/oaiq.min.js");
  oaiq("init", {{ pixelId: "YOUR-PIXEL-ID" }});
</script>

<!-- 2. Only when {when}. Put it on the page people see right after, never on the button. -->
<script>
{note}  oaiq("measure", "{event}", {body.replace(chr(10), chr(10) + "  ")});
</script>
"""


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60]


def ad_url(c, g, k):
    """The address each ad opens, tagged so your own analytics can tell the ads apart."""
    have = urllib.parse.parse_qs(urllib.parse.urlsplit(g["url"]).query)
    tags = {"utm_source": "chatgpt", "utm_medium": "cpc", "utm_campaign": slug(c["name"]), "utm_content": f"{slug(g['name'])}-{k}"}
    return with_query(g["url"], urllib.parse.urlencode({a: b for a, b in tags.items() if a not in have}))


CSS = """
:root{color-scheme:light}*{box-sizing:border-box}body{margin:0;background:#fff;color:#14161f;font:18px/1.45 "SF Pro Text",-apple-system,BlinkMacSystemFont,Inter,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}
h1,h2,h3,b{font-family:"SF Pro Display",-apple-system,BlinkMacSystemFont,Inter,"Segoe UI",sans-serif;font-weight:600;letter-spacing:-.015em}h1{font-size:60px;line-height:1.05;margin:0}h2{font-size:38px;line-height:1.1;margin:0 0 24px}h3{font-size:30px;line-height:1.15;margin:0 0 8px}p{margin:0 0 12px;max-width:60ch}a{color:#2b3ae6}
.sky{background:linear-gradient(180deg,#344b9e 35%,#8f94bd 72%,#e6cfba);color:#fff;padding:64px 24px 72px}.sky>*{max-width:1040px;margin-left:auto;margin-right:auto}.sky>p{font-size:22px;margin-top:14px;margin-bottom:0;max-width:1040px}
.bot{padding:36px 0 0 36px}.bot svg{display:block;width:104px;margin-bottom:-9px;position:relative;transform:rotate(-4deg)}.hero{background:#fff;color:#14161f;display:grid;grid-template-columns:42% 1fr}.hero img{display:block;width:100%;height:100%;aspect-ratio:1;object-fit:cover}
.hero>div{padding:36px 40px;align-self:center}.hero i{font-style:normal;font-weight:600;color:#2b3ae6}.hero b{display:block;font-size:46px;line-height:1.08;margin:8px 0 12px}.hero span{font-size:23px}.nums{display:flex;flex-wrap:wrap;gap:12px 44px;margin:32px 0 0;padding:0;list-style:none}.nums b{display:block;font-size:34px;line-height:1.15}
main{max-width:1088px;margin:0 auto;padding:0 24px 96px}section{padding-top:88px}.sit{display:grid;grid-template-columns:42% 1fr;gap:44px;padding-top:64px}.sit>div{min-width:0}.sit img,.nopic{display:block;width:100%;aspect-ratio:1;object-fit:cover}.nopic{background:#eceeff;display:grid;place-items:center;padding:32px;text-align:center;font-weight:600}
.file{margin:10px 0 0}.ad{border-top:1px solid #d9dce8;padding:16px 0}.ad b{display:block;font-size:22px;line-height:1.25}.ad .foot{margin-top:10px}.foot{display:flex;gap:8px;flex-wrap:wrap}
button{font-family:inherit;font-size:16px;line-height:1;font-weight:600;white-space:nowrap;border:0;background:#eceeff;color:#14161f;padding:11px 14px;cursor:pointer}button:hover{background:#dcdfff}button:focus-visible,summary:focus-visible,a:focus-visible{outline:3px solid #2b3ae6;outline-offset:2px}.go{background:#2b3ae6;color:#fff}.go:hover{background:#1f2cc0}
details{border-top:1px solid #d9dce8;padding:14px 0}summary{cursor:pointer;font-weight:600}pre{background:#f4f5fc;padding:18px;margin:14px 0;overflow:auto;font:14px/1.55 ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere}
table{width:100%;border-collapse:collapse;margin:0}td{border-top:1px solid #d9dce8;padding:12px 12px 12px 0;overflow-wrap:anywhere}td:nth-child(2){font-weight:600}td:last-child{text-align:right;width:1%;padding-right:0}
ul,ol{padding-left:24px;margin:0}li{margin:10px 0;max-width:68ch}.fixes{list-style:none;padding:0}.fixes li{max-width:none;border-top:1px solid #d9dce8;padding:12px 0;margin:0;display:grid;grid-template-columns:72px 1fr}.tag{font-weight:600}.fix{color:#c3271b}.check{color:#2b3ae6}footer{margin-top:88px;border-top:1px solid #d9dce8;padding-top:20px;font-size:16px}
@media(max-width:700px){h1{font-size:42px}h2{font-size:31px}h3{font-size:27px}.sky{padding:40px 16px 48px}.sky>p{font-size:19px}.bot{padding:28px 0 0 20px}.bot svg{width:84px;margin-bottom:-7px}.hero,.sit{grid-template-columns:1fr}.sit{gap:20px}.hero>div{padding:24px 20px 28px}.hero b{font-size:36px}.hero span{font-size:20px}.nums{gap:14px 28px;margin-top:24px}.nums b{font-size:28px}main{padding:0 16px 72px}section{padding-top:64px}.sit{padding-top:52px}button{padding:14px 16px}td{padding-right:8px}.fixes li{grid-template-columns:60px 1fr}}
"""
BOT = ('<div class=bot><svg viewBox="1 1 16 16.2" aria-hidden=true><defs><linearGradient id=g x1=".2" x2=".75" y2="1"><stop stop-color="#ffa6dc"/><stop offset=".52" stop-color="#f05fb4"/>'
       '<stop offset="1" stop-color="#c02f86"/></linearGradient></defs><path fill="url(#g)" d="M4.4 2h9.2a3 3 0 0 1 3 3v5.6a3 3 0 0 1-3 3H9.2l-3.9 3.3v-3.3h-.9a3 3 0 0 1-3-3V5a3 3 0 0 1 3-3Z"/>'
       '<circle cx="6.4" cy="7.8" r="1.29" fill="#15131c"/><circle cx="11.6" cy="7.8" r="1.29" fill="#15131c"/></svg></div>')
COPY = """document.addEventListener('click',function(e){var b=e.target.closest('button[data-c]');if(!b)return;var t=b.dataset.c,d=function(){var o=b.textContent;b.textContent='Copied';setTimeout(function(){b.textContent=o},1200)};
if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(t).then(d)}else{var x=document.createElement('textarea');x.value=t;document.body.appendChild(x);x.select();document.execCommand('copy');x.remove();d()}});"""


def settings(c):
    cur = c["currency"].upper()
    conv = c["goal"] == "conversions"
    rows = [("Campaign name", c["name"]), ("Objective", "Conversions" if conv else "Clicks")]
    if conv:
        rows.append(("Conversion event", c["event"]))
    rows += [("Budget", f"Daily, {cash(c['daily_budget'], cur)}"), ("Locations", ", ".join(c["countries"])),
             ("Target CPA" if conv else "Target CPC", cash(c["target"], cur))]
    if c.get("end"):
        rows.append(("End date", f"{c['end']} (the last day doesn't run)"))
    return rows


def after(c, m):
    clicks = m["clicks"] if m else None
    per = "sale" if c.get("event") in (None, "order_created", "subscription_created") else "result"
    return [
        "Before launch: buy, book or sign up on your own site once. Check that it shows up in Ads Manager > Conversions.",
        "Day 1: ads need a yes from OpenAI first. If one says \"Not serving\", hold your mouse over it to see why.",
        "Day 2: look for clicks. The money you spent can show up 7 to 8 hours late, so $0 may not be $0.",
        "Day 3: open your own analytics and count the visits tagged utm_source=chatgpt. Far fewer than the clicks you paid for? Ask OpenAI about it.",
        "Every week: export the ads table and give it to your AI agent. Pause what it says, then write one new ad for each one you paused.",
        (f"Don't judge an ad before {clicks} clicks. Before that, having no {per} may just be bad luck." if clicks else "Don't judge an ad on a handful of clicks."),
        "Day 30: getting steady sales on Clicks? Make a NEW campaign with the Conversions goal. The goal can't be changed on the old one."
        if c["goal"] == "clicks" else "Day 30: move budget to the group with the cheapest sale. Raise it 20% at a time.",
    ]


def cmd_build(a):
    c = load("campaign.json")
    if c is None:
        sys.exit(f"No {OUT}/campaign.json yet. SKILL.md shows what goes in it.")
    pages, m = load("pages.json", []), load("price.json")
    bad, warn = check_campaign(c, pages)
    for x in bad:
        print("FIX   " + x)
    for x in warn:
        print("LOOK  " + x)
    if bad:
        sys.exit(f"\n{len(bad)} to fix. Nothing was written.")
    write("pixel.html", pixel(c))
    write("launch.html", to_html(c, pages, m, warn))
    write("launch.md", to_markdown(c, m))
    ads = sum(len(g["ads"]) for g in c["groups"])
    print(("\n" if warn else "") + f"Ready: {len(c['groups'])} situations, {ads} ads, every length and price checked.")
    print("I can't check what a sentence means. Read each ad next to its page before you launch.")
    print(f"Open {OUT}/launch.html")


def to_html(c, pages, m, warn):
    e = lambda s: html.escape(str(s), quote=True)
    cp = lambda s, label="Copy", go="": f"<button{go} data-c=\"{e(s)}\">{label}</button>"
    cur, groups = c["currency"].upper(), c["groups"]
    ads = sum(len(g["ads"]) for g in groups)

    def photo(g):
        img = g.get("image")
        if not img:
            return "<div class=nopic>Picture to make: " + e(g.get("picture") or "square, 640 to 1200 pixels wide") + "</div>"
        kind = "png" if img.lower().endswith("png") else "jpeg"
        return f"<img src=\"data:image/{kind};base64,{base64.b64encode(read_bytes(os.path.join(OUT, img))).decode()}\" alt=\"\">"

    nums = [(cash(c["daily_budget"], cur), "a day"), (ads, "ads")]
    if m and m["currency"] == cur:
        nums = [(cash(m["per_click"], cur), "max per click")] + nums
    top = groups[1 if len(groups) > 1 else 0]  # the second group, so the first picture isn't shown twice in a row
    first = top["ads"][0]
    h = [f"<header class=sky><h1>{e(c['brand'])} on ChatGPT</h1><p>Copy it into Ads Manager. Nothing is live yet.</p>{BOT}"
         f"<div class=hero>{photo(top)}<div><i>Sponsored</i><b>{e(first['title'])}</b><span>{e(first['text'])}</span>"
         "<ul class=nums>" + "".join(f"<li><b>{e(a)}</b>{e(b)}</li>" for a, b in nums) + "</ul></div></div></header><main>"]
    todo = [(r["status"], p["url"], r) for p in pages for r in p["rows"] if r["status"] != "pass" and p["url"].rstrip("/") in {g["url"].rstrip("/") for g in groups}]
    merged = {}
    for s, u, r in todo:
        merged.setdefault((s, r["what"], r["found"], r["fix"]), []).append(urllib.parse.urlsplit(u).path or "/")
    if merged or warn:
        h.append("<section><h2>Fix before you pay</h2><ul class=fixes>")
        for (s, what, found, fix), paths in sorted(merged.items(), key=lambda x: x[0][0] != "fix"):
            where = "every page" if len(paths) > 1 and len(paths) == len(pages) else ", ".join(paths)
            h.append(f"<li><span class='tag {s}'>{MARK[s].capitalize()}</span><span><b>{e(what)}, {e(where)}</b><br>{e(found[:1].upper() + found[1:])}. {e(fix)}</span></li>")
        h += [f"<li><span class='tag check'>Look</span><span>{e(w)}</span></li>" for w in warn if "something to fix first" not in w]
        h.append("</ul></section>")
    h.append("<section><h2>Your ads</h2><p>ChatGPT draws the final card itself, so it can look different there.</p></section>")
    for g in groups:
        file = f"<p class=file><a href=\"{e(g['image'])}\">Open the picture</a></p>" if g.get("image") else ""
        h.append(f"<div class=sit><div>{photo(g)}{file}</div><div><h3>{e(g['name'])}</h3><p>{e(g.get('situation', ''))}</p>")
        for k, ad in enumerate(g["ads"], 1):
            h.append(f"<div class=ad><b>{e(ad['title'])}</b>{e(ad['text'])}<div class=foot>{cp(ad['title'], 'Title')}{cp(ad['text'], 'Text')}{cp(ad_url(c, g, k), 'Link')}</div></div>")
        hints = "\n".join(g["hints"])
        h.append(f"<details><summary>Context hints</summary><pre>{e(hints)}</pre>{cp(hints, 'Copy the hints')}</details></div></div>")
    h.append("<section><h2>The settings</h2><p>Open <a href='https://ads.openai.com'>ads.openai.com</a>, then Create &gt; Create campaign.</p><table>"
             + "".join(f"<tr><td>{e(k)}</td><td>{e(v)}</td><td>{cp(v)}</td></tr>" for k, v in settings(c)) + "</table></section>")
    h.append(f"<section><h2>Count your sales</h2><p>Do this before you spend, or you'll never know which ad worked.</p>{cp(pixel(c), 'Copy the code', ' class=go')}"
             f"<details style='margin-top:20px'><summary>See the code</summary><pre>{e(pixel(c))}</pre></details></section>")
    if m:
        h.append(f"<section><h2>What a click is worth</h2><p>{'Partly a guess: ' if m.get('guess') else ''}{e(cash(m['profit'], m['currency']))} profit a sale, {m['rate']:g} in 100 visitors "
                 f"{'buy' if m['close'] == 100 else 'ask, ' + format(m['close'], 'g') + '% of them close'}. So a click is worth {e(cash(m['per_click'], m['currency']))} at most, and you need {m['clicks']} clicks to judge the page.</p><p>{e(m['why'])}</p></section>")
    h.append("<section><h2>Your first 30 days</h2><ol>" + "".join(f"<li>{e(x)}</li>" for x in after(c, m)) + "</ol></section>")
    h.append("<section><h2>The free spot</h2><p>You don't need an ad to be in ChatGPT. Open Business Hub in ChatGPT on the web, search for your company and claim it. It shows how often ChatGPT mentions you. It doesn't make ChatGPT pick you more.</p></section>")
    return ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><meta name=robots content=noindex>"
            f"<title>{e(c['brand'])}: ChatGPT ads</title><style>{CSS}</style>{''.join(h)}<footer>Made on {datetime.date.today():%d %B %Y} with chatgpt-ads-setup, "
            "free and open source by <a href='https://github.com/agentictray'>Traiano</a>. Not made by OpenAI. Nobody can promise you a sale.</footer></main>"
            f"<script>{COPY}</script></html>")


def to_markdown(c, m):
    out = [f"# {c['brand']} on ChatGPT", "", "Nothing is live. Copy this into ads.openai.com > Create > Create campaign.", "", "## Settings", ""]
    out += [f"- {k}: {v}" for k, v in settings(c)]
    for g in c["groups"]:
        out += ["", f"## {g['name']}", "", g.get("situation", ""), "", "Picture: " + (g.get("image") or "to make. " + (g.get("picture") or "Square, 640 to 1200 pixels wide")), "", "Hints:", ""] + [f"- {h}" for h in g["hints"]] + ["", "Ads:", ""]
        for k, ad in enumerate(g["ads"], 1):
            out += [f"{k}. **{ad['title']}** ({len(ad['title'])})", f"   {ad['text']} ({len(ad['text'])})", f"   {ad_url(c, g, k)}"]
    out += ["", "## First 30 days", ""] + [f"{i}. {x}" for i, x in enumerate(after(c, m), 1)]
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ Ads Manager

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # a redirect would carry the key to another address
        return None


def api_base():
    test = os.environ.get("CHATGPT_ADS_TEST_API", "")
    return test if re.fullmatch(r"http://127\.0\.0\.1:\d+/v1", test) else API


def call(method, path, key, body=None, idem=None, file=None):
    head = {"Authorization": f"Bearer {key}", "User-Agent": f"chatgpt-ads-setup/{VERSION}"}
    data = None
    if file:
        mark = uuid.uuid4().hex
        kind = "image/png" if file.lower().endswith("png") else "image/jpeg"
        data = (f"--{mark}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"ad.{kind[6:]}\"\r\nContent-Type: {kind}\r\n\r\n".encode()
                + read_bytes(file) + f"\r\n--{mark}--\r\n".encode())
        head["Content-Type"] = f"multipart/form-data; boundary={mark}"
    elif body is not None:
        data, head["Content-Type"] = json.dumps(body).encode(), "application/json"
    if idem:
        head["Idempotency-Key"] = idem
    req = urllib.request.Request(api_base() + path, data=data, headers=head, method=method)
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        said = e.read(2000).decode("utf-8", "replace").replace(key, "[key]")
        sys.exit(f"Ads Manager said no to {method} {path} ({e.code}): {said}\nWhat was already created is saved in {OUT}/sent.json and is paused. Fix it and run the same command again.")
    except (urllib.error.URLError, OSError, ValueError) as e:
        sys.exit(f"Couldn't reach Ads Manager: {e}. Run the same command again, it won't create anything twice.")


def micros(x):
    return int(round(x * 1_000_000))


def bodies(c):
    """The exact requests, in order. Everything is paused."""
    conv = c["goal"] == "conversions"
    camp = {"name": c["name"], "status": "paused", "bidding_type": c["goal"], "budget": {"daily_spend_limit_micros": micros(c["daily_budget"])},
            "targeting": {"locations": {"countries": c["countries"]}}}
    if c.get("event_setting_id"):
        camp["conversion_event_setting_ids"] = [c["event_setting_id"]]
    if c.get("end"):
        camp["end_time"] = int(datetime.datetime.strptime(c["end"], "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc).timestamp())
    groups = []
    for g in c["groups"]:
        body = {"name": g["name"], "status": "paused", "context_hints": g["hints"],
                "bidding_config": {"billing_event_type": "click", "strategy": "target_cpa" if conv else "target_cpc", "target_micros": micros(c["target"])}}
        ads = [{"name": f"{g['name']} {k}", "status": "paused",
                "creative": {"type": "chat_card", "title": ad["title"], "body": ad["text"], "target_url": ad_url(c, g, k)}} for k, ad in enumerate(g["ads"], 1)]
        groups.append((body, g.get("image"), ads))
    return camp, groups


def cmd_send(a):
    c = load("campaign.json")
    if c is None:
        sys.exit(f"No {OUT}/campaign.json yet.")
    bad, _ = check_campaign(c, load("pages.json", []))
    if bad:
        sys.exit("Run build first and fix what it says:\n" + "\n".join("  " + b for b in bad))
    bare = [g["name"] for g in c["groups"] if not g.get("image")]
    if bare:
        sys.exit("OpenAI needs a picture for every group. Still missing: " + ", ".join(bare))
    if any(re.match(r"https?://(?:localhost|127\.0\.0\.1)\b", g["url"]) for g in c["groups"]):
        sys.exit("Some ads open an address on your own computer. Put the live address in campaign.json first.")
    camp, groups = bodies(c)
    if c["goal"] == "conversions" and not c.get("event_setting_id"):
        sys.exit("A conversions campaign needs \"event_setting_id\" in campaign.json. It starts with ces_ and comes from Ads Manager > Conversions.")
    n = sum(len(x[2]) for x in groups)
    print(f"1 campaign, {len(groups)} ad groups, {n} ads. All paused. {cash(c['daily_budget'], c['currency'].upper())} a day once YOU turn it on.")
    if not a.go:
        print(json.dumps({"campaign": camp, "ad_groups": [{**g, "image": i, "ads": ads} for g, i, ads in groups]}, indent=1, ensure_ascii=False))
        print("\nNothing was sent. To create it, paused: send --go")
        return
    key = os.environ.get("OPENAI_ADS_API_KEY", "").strip()
    if not key:
        sys.exit("Set OPENAI_ADS_API_KEY first. You get it in Ads Manager > Settings > API keys. Don't paste it in the chat.")
    account = call("GET", "/ad_account", key)
    theirs = account.get("currency") or account.get("currency_code")
    if theirs and theirs.upper() != c["currency"].upper():
        sys.exit(f"The ad account bills in {theirs}, the campaign is in {c['currency']}. Change campaign.json so {c['daily_budget']} doesn't become the wrong amount.")
    print(f"Account: {account.get('name', 'your account')}")
    done = load("sent.json", {})
    mark = hashlib.sha256(json.dumps([str(account.get("id")), camp, groups], sort_keys=True).encode()).hexdigest()[:16]
    if done.get("mark") != mark:
        if done.get("campaign"):
            sys.exit(f"campaign.json changed since you sent it (campaign {done['campaign']}). Edit the ads in Ads Manager, or delete {OUT}/sent.json to make a second campaign.")
        done = {"mark": mark, "ids": {}}

    def make(tag, path, body=None, file=None):
        if tag not in done["ids"]:
            r = call("POST", path, key, body, None if file else f"{mark}-{tag}", file)
            got = r.get("file_id") if file else r.get("id")
            if not got:
                sys.exit(f"Ads Manager answered without an id for {tag}. Look in Ads Manager before you try again.")
            done["ids"][tag] = got
            write("sent.json", json.dumps(done, indent=1))
        return done["ids"][tag]

    done["campaign"] = make("campaign", "/campaigns", camp)
    files = {}
    for i, (g, img, ads) in enumerate(groups, 1):
        gid = make(f"group-{i}", "/ad_groups", {"campaign_id": done["campaign"], **g})
        files.setdefault(img, make(f"image-{hashlib.sha256(img.encode()).hexdigest()[:8]}", "/upload", file=os.path.join(OUT, img)))
        for k, ad in enumerate(ads, 1):
            make(f"ad-{i}-{k}", "/ads", {"ad_group_id": gid, **ad, "creative": {**ad["creative"], "file_id": files[img]}})
        print(f"  {g['name']}: {len(ads)} ads, paused")
    write("sent.json", json.dumps(done, indent=1))
    print("\nIt's in Ads Manager, paused. Check it there: ads.openai.com. Only you can turn it on.")


# ------------------------------------------------------------------ results

COLUMNS = {"name": r"^(?:ad ?name|ad ?title|ad|name)$", "group": r"ad ?group(?: ?name)?$", "shown": r"^impressions?$|^views$", "clicks": r"^clicks?$",
           "spend": r"^(?:amount )?(?:spend|spent|cost)\b(?!.*per)", "sales": r"^(?:conversions?|sales|orders|purchases|leads|signups?|results?)$",
           "visits": r"^(?:visits|sessions)$"}


def to_number(s):
    s = re.sub(r"[^\d.,]", "", s or "")
    return number(s) if re.search(r"\d", s) else 0.0


def chance(k, mean):
    """How likely k results or fewer are, if the ad really sells at your price (Poisson)."""
    term = total = math.exp(-mean)
    for i in range(1, int(k) + 1):
        term *= mean / i
        total += term
    return total


def judge(row, top, clicks_needed, cur="USD"):
    """keep, pause or wait. Pause only when luck is a poor excuse (under 5%)."""
    k, spend, clicks = row["sales"], row["spend"], row["clicks"]
    if not row["shown"] and not clicks:
        return "not shown", "ChatGPT hasn't shown it. Check its status, then its hints"
    if k and spend / k <= top:
        return "keep", "under your limit" + ("" if k >= 5 else ", but it's early")
    if chance(k, spend / top) < 0.05 and (k or clicks):
        return "pause", "no sale for what it cost" if not k else f"each sale costs {cash(spend / k, cur)}, your limit is {cash(top, cur)}"
    if not k and clicks >= clicks_needed:
        return "pause", f"{clicks:,.0f} clicks and no sale"
    return "wait", "too early to tell"


def cmd_results(a):
    m = load("price.json")
    top = a.max or (m and m["per_result"])
    if not top:
        sys.exit("What's the most you can pay for a sale? Run price first, or add --max 60")
    cur = m["currency"] if m else "USD"
    need = m["clicks"] if m else math.inf
    with open(a.file, encoding="utf-8-sig", newline="") as f:
        text = f.read()
    delim = max(",;\t", key=text.split("\n", 1)[0].count)
    table = list(csv.reader(io.StringIO(text), delimiter=delim))
    if len(table) < 2:
        sys.exit("That file has no rows.")
    at = {}
    for key, rx in COLUMNS.items():
        for i, name in enumerate(table[0]):
            if re.search(rx, re.sub(r"[_\s]+", " ", re.sub(r"\(.*?\)", "", name)).strip(), re.I):
                at.setdefault(key, i)
    missing = [k for k in ("name", "clicks", "spend", "sales") if k not in at]
    if missing:
        sys.exit(f"Can't find a column for: {', '.join(missing)}. The file has: {', '.join(table[0])}. Rename the columns to name, clicks, spend, sales.")
    rows = {}
    for line in table[1:]:
        if len(line) < len(table[0]) or not line[at["name"]].strip() or re.match(r"(?:grand )?totals?\b", line[at["name"]].strip(), re.I):
            continue
        label = (line[at["group"]].strip() + " / " if "group" in at else "") + line[at["name"]].strip()
        r = rows.setdefault(label, {"name": label, "shown": 0, "clicks": 0, "spend": 0, "sales": 0, "visits": 0})
        for k in ("shown", "clicks", "spend", "sales", "visits"):
            if k in at:
                r[k] += to_number(line[at[k]])
    if not rows:
        sys.exit("That file has no ads in it.")
    print(f"The most you can pay for a sale: {cash(top, cur)}\n")
    order = {"pause": 0, "not shown": 1, "wait": 2, "keep": 3}
    out = [(*judge(r, top, need, cur), r) for r in rows.values()]
    for what, why, r in sorted(out, key=lambda x: (order[x[0]], -x[2]["spend"])):
        print(f"{what.upper():<10}{r['name']}\n{'':<10}{cash(r['spend'], cur)}, {r['clicks']:,.0f} clicks, {r['sales']:g} sold. {why[0].upper() + why[1:]}")
    spend, sold, clicks, visits = (sum(r[k] for r in rows.values()) for k in ("spend", "sales", "clicks", "visits"))
    print(f"\nAll of it: {cash(spend, cur)}, {sold:g} sold" + (f", {cash(spend / sold, cur)} each." + (f" That's over your limit of {cash(top, cur)}." if spend / sold > top else "") if sold else "."))
    if "visits" in at and clicks and visits < clicks * 0.7:
        print(f"You paid for {clicks:,.0f} clicks and your site saw {visits:,.0f} visits. Ask OpenAI about the gap: ads-support@openai.com")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=VERSION)
    s = p.add_subparsers(dest="cmd", required=True)
    x = s.add_parser("page", help="can OpenAI's ad robot open and approve these pages?")
    x.add_argument("urls", nargs="+")
    x.set_defaults(run=cmd_page)
    x = s.add_parser("price", help="the most you can pay per click")
    x.add_argument("--profit", type=float, required=True, help="what you earn on one sale, after costs")
    x.add_argument("--rate", type=float, required=True, help="how many of 100 visitors buy (or become a lead)")
    x.add_argument("--close", type=float, default=100, help="if you sell to leads: how many of 100 leads buy")
    x.add_argument("--keep", type=float, default=0, help="the share of profit you want to keep, in percent")
    x.add_argument("--guess", action="store_true", help="these numbers are a guess: the launch page will say so")
    x.add_argument("--currency", default="USD")
    x.add_argument("--daily", type=float, help="your daily budget")
    x.set_defaults(run=cmd_price)
    x = s.add_parser("build", help="check campaign.json and write the launch page")
    x.set_defaults(run=cmd_build)
    x = s.add_parser("send", help="show, or with --go create, the paused campaign")
    x.add_argument("--go", action="store_true", help="really create it, paused")
    x.set_defaults(run=cmd_send)
    x = s.add_parser("results", help="keep, pause or wait, for each ad")
    x.add_argument("file")
    x.add_argument("--max", type=float, help="the most you can pay for one sale")
    x.set_defaults(run=cmd_results)
    a = p.parse_args(argv)
    a.run(a)


if __name__ == "__main__":
    main()
