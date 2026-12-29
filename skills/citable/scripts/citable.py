#!/usr/bin/env python3
# citable: GEO audit for AI answer engines.
# Apache License 2.0. Copyright (c) 2026 Athul Iyju Jacob. https://github.com/aijacob/citable
"""
citable checks whether AI answer engines (ChatGPT search, Perplexity, Claude,
Gemini, Google AI Overviews, Microsoft Copilot) can crawl, understand and cite
a website, then tells you exactly what to fix.

Zero dependencies. Python 3.10+. Works on a live URL, a built site folder
(dist/, out/, public/, _site/) or a single HTML file.

  python citable.py audit https://example.com
  python citable.py audit ./dist --base-url https://example.com --fail-under 75
  python citable.py audit https://example.com --probe-bots --format md --out report.md
  python citable.py llms ./dist --base-url https://example.com > llms.txt
  python citable.py bots
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html import unescape as html_unescape
from html.parser import HTMLParser

VERSION = "1.0.2"
HOMEPAGE = "https://github.com/aijacob/citable"
TOOL_UA = "Mozilla/5.0 (compatible; citable/%s; +%s)" % (VERSION, HOMEPAGE)
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# ---------------------------------------------------------------------------
# AI crawler registry
# purpose:
#   search   = builds the index that AI answers retrieve and cite from
#   user     = fetches a page live because a person asked about it
#   training = collects data for model training only
# Blocking "search" or "user" agents removes you from AI answers.
# Blocking "training" agents is a business choice and does not remove citations.
# ---------------------------------------------------------------------------
AI_BOTS = [
    {"token": "Googlebot", "operator": "Google", "purpose": "search",
     "powers": "Google Search, AI Overviews and AI Mode"},
    {"token": "Bingbot", "operator": "Microsoft", "purpose": "search",
     "powers": "Bing and Microsoft Copilot answers"},
    {"token": "OAI-SearchBot", "operator": "OpenAI", "purpose": "search",
     "powers": "ChatGPT search results and citations"},
    {"token": "ChatGPT-User", "operator": "OpenAI", "purpose": "user",
     "powers": "ChatGPT opening a page a user asked about"},
    {"token": "Claude-SearchBot", "operator": "Anthropic", "purpose": "search",
     "powers": "Claude web search index"},
    {"token": "Claude-User", "operator": "Anthropic", "purpose": "user",
     "powers": "Claude fetching a page a user asked about"},
    {"token": "PerplexityBot", "operator": "Perplexity", "purpose": "search",
     "powers": "Perplexity answers and citations"},
    {"token": "Perplexity-User", "operator": "Perplexity", "purpose": "user",
     "powers": "Perplexity fetching a page a user asked about"},
    {"token": "Applebot", "operator": "Apple", "purpose": "search",
     "powers": "Siri, Spotlight and Apple Intelligence answers"},
    {"token": "Amzn-SearchBot", "operator": "Amazon", "purpose": "search",
     "powers": "Search in Amazon products such as Alexa"},
    {"token": "Amzn-User", "operator": "Amazon", "purpose": "user",
     "powers": "Alexa fetching live information to answer a user's question"},
    {"token": "DuckAssistBot", "operator": "DuckDuckGo", "purpose": "search",
     "powers": "DuckAssist answers"},
    {"token": "Meta-WebIndexer", "operator": "Meta", "purpose": "search",
     "powers": "Meta AI search results and citations"},
    {"token": "MistralAI-Index", "operator": "Mistral", "purpose": "search",
     "powers": "Mistral search in Vibe"},
    {"token": "MistralAI-User", "operator": "Mistral", "purpose": "user",
     "powers": "Le Chat fetching a page a user asked about"},
    {"token": "Meta-ExternalFetcher", "operator": "Meta", "purpose": "user",
     "powers": "Meta AI fetching a link a user shared"},
    {"token": "GPTBot", "operator": "OpenAI", "purpose": "training",
     "powers": "OpenAI model training"},
    {"token": "ClaudeBot", "operator": "Anthropic", "purpose": "training",
     "powers": "Anthropic model training"},
    {"token": "Google-Extended", "operator": "Google", "purpose": "training",
     "powers": "Gemini training and grounding (does not affect Google Search or AI Overviews)"},
    {"token": "Applebot-Extended", "operator": "Apple", "purpose": "training",
     "powers": "Apple model training"},
    {"token": "Meta-ExternalAgent", "operator": "Meta", "purpose": "training",
     "powers": "Meta model training"},
    {"token": "CCBot", "operator": "Common Crawl", "purpose": "training",
     "powers": "Common Crawl open dataset used by many models"},
    {"token": "Bytespider", "operator": "ByteDance", "purpose": "training",
     "powers": "ByteDance model training"},
    {"token": "Amazonbot", "operator": "Amazon", "purpose": "training",
     "powers": "Amazon products and services, including AI model training"},
    {"token": "MistralAI-Training", "operator": "Mistral", "purpose": "training",
     "powers": "Mistral model training"},
]

# ---------------------------------------------------------------------------
# Rule canon. IDs are stable; see references/rules.md for the long form.
# ---------------------------------------------------------------------------
CATEGORIES = {
    "access": ("Crawler access", 0.30),
    "structure": ("Extractability", 0.25),
    "entity": ("Entity & trust", 0.25),
    "content": ("Citability", 0.20),
}
SEVERITY_ORDER = ["critical", "high", "medium", "low", "info"]
SEVERITY_WEIGHT = {"critical": 35, "high": 18, "medium": 9, "low": 4, "info": 0}
GATE_RULES = {"ACC001", "ACC002", "ACC004"}
GATE_CAP = 49

RULES = {
    "ACC001": ("access", "critical", "AI search crawlers are blocked in robots.txt",
               "Remove the Disallow for these user agents, or add an explicit 'Allow: /' group for them. "
               "Blocking search and user agents removes the site from AI answers."),
    "ACC002": ("access", "critical", "robots.txt blocks every crawler from the whole site",
               "Replace 'User-agent: * / Disallow: /' with targeted Disallow lines for private paths only."),
    "ACC003": ("access", "info", "AI training crawlers are blocked",
               "This is a business choice, not a visibility bug. It does not remove you from AI answers "
               "as long as search and user agents stay allowed."),
    "ACC004": ("access", "critical", "Page is an empty JavaScript shell to crawlers",
               "Most AI crawlers do not run JavaScript. Server-render or pre-render these pages "
               "(SSR, SSG, prerender.io, Astro, Next.js static export) so the HTML contains the content."),
    "ACC005": ("access", "high", "Page forbids indexing or snippet reuse",
               "Remove noindex, nosnippet or max-snippet:0 from the robots meta tag or X-Robots-Tag header "
               "on pages you want quoted."),
    "ACC006": ("access", "high", "CDN or firewall treats AI crawlers differently from browsers",
               "Your edge returned an error or challenge when the request identified as an AI agent. "
               "Check bot management rules in Cloudflare, Akamai, Vercel or your host and allow verified AI "
               "search agents. Spoofed agents can be blocked by design, so confirm in the CDN dashboard."),
    "ACC007": ("access", "medium", "No sitemap.xml found",
               "Publish /sitemap.xml listing every canonical URL with lastmod dates."),
    "ACC008": ("access", "low", "Sitemap is not declared in robots.txt",
               "Add 'Sitemap: https://yourdomain.com/sitemap.xml' to robots.txt."),
    "ACC009": ("access", "low", "No robots.txt found",
               "Publish a robots.txt that states your crawler policy explicitly and declares the sitemap."),
    "ACC010": ("access", "high", "Page returned an error status",
               "Fix or redirect URLs that return 4xx or 5xx. AI crawlers drop them from their index."),
    "ACC011": ("access", "low", "Missing canonical URL",
               "Add <link rel=\"canonical\" href=\"...\"> so engines consolidate signals on one URL."),
    "ACC012": ("access", "medium", "Canonical points to a different host",
               "Point the canonical at this site's own URL unless the content is intentionally syndicated."),
    "ACC013": ("access", "low", "No llms.txt",
               "Optional and emerging. Publish /llms.txt with a one-paragraph summary and links to your key "
               "pages. Run 'citable.py llms' to draft one. Low weight: adoption by engines is still limited."),
    "ACC014": ("access", "low", "llms.txt is malformed",
               "llms.txt should start with '# Name', then a '> summary' line, then markdown link lists."),
    "STR001": ("structure", "medium", "Page does not have exactly one H1",
               "Give every page one H1 that names the topic in plain words."),
    "STR002": ("structure", "low", "Heading levels skip",
               "Nest headings in order (H2 then H3). Engines use the outline to chunk the page."),
    "STR003": ("structure", "high", "Answer is buried below the opening",
               "Open with a 40 to 80 word paragraph that answers the page's main question directly. "
               "AI engines lift the first clear answer they find."),
    "STR004": ("structure", "medium", "Walls of text",
               "Split paragraphs over 150 words. One idea per paragraph is easier to quote."),
    "STR005": ("structure", "medium", "No question-shaped headings",
               "Phrase some H2 or H3 headings as the questions people actually ask, then answer right below."),
    "STR006": ("structure", "high", "Missing <title>",
               "Every page needs a specific, unique title under 65 characters."),
    "STR007": ("structure", "medium", "Missing meta description",
               "Write a 120 to 160 character description that states what the page answers."),
    "STR008": ("structure", "medium", "Duplicate titles across pages",
               "Make every title unique so engines can tell pages apart."),
    "STR009": ("structure", "low", "Long page with no lists or tables",
               "Use lists for steps and tables for comparisons. They are the most extractable formats."),
    "STR010": ("structure", "low", "Missing lang attribute",
               "Set <html lang=\"en\"> (or your language) so engines route content to the right market."),
    "STR011": ("structure", "low", "Images missing alt text",
               "Add descriptive alt text. Multimodal engines read it and it gives text-only crawlers context."),
    "STR012": ("structure", "low", "Content is not in paragraph markup",
               "Wrap body copy in <p> tags instead of bare <div> or <span> so text blocks are recognisable."),
    "ENT001": ("entity", "high", "No structured data on the site",
               "Add JSON-LD: Organization (or Person) on the homepage, Article on posts, Product or Service "
               "where relevant. See references/fix-recipes.md."),
    "ENT002": ("entity", "high", "Invalid JSON-LD",
               "Fix the JSON syntax. Invalid blocks are ignored entirely."),
    "ENT003": ("entity", "medium", "Homepage does not declare who you are",
               "Add an Organization, LocalBusiness or Person JSON-LD block with name, url, logo and sameAs."),
    "ENT004": ("entity", "low", "Entity has no sameAs links",
               "List your official profiles (LinkedIn, Wikipedia, Wikidata, Crunchbase, GitHub, social) in "
               "sameAs so engines can resolve you to one entity."),
    "ENT005": ("entity", "medium", "Article schema is missing author or dates",
               "Include author (with name and url), datePublished and dateModified in Article JSON-LD."),
    "ENT006": ("entity", "medium", "No visible author on content pages",
               "Show a byline linked to an author page. Engines weigh attributable expertise."),
    "ENT007": ("entity", "medium", "No dates on content pages",
               "Show a published or updated date and mirror it in <time datetime> and JSON-LD."),
    "ENT008": ("entity", "low", "Content looks stale",
               "Review and update pages older than 18 months, then bump dateModified honestly."),
    "ENT009": ("entity", "low", "Missing Open Graph tags",
               "Add og:title, og:description and og:image. Several AI surfaces use them for link cards."),
    "CON001": ("content", "medium", "Brand is not named in the homepage opening",
               "Say your name and what you are in the first two sentences: 'Acme is a ...'."),
    "CON002": ("content", "medium", "Hype-heavy copy",
               "Replace vague superlatives with specific, checkable claims (numbers, names, outcomes). "
               "Engines skip fluff and quote facts."),
    "CON003": ("content", "low", "Few concrete facts",
               "Add numbers, dates, prices, specs or named examples. Specific facts are what gets cited."),
    "CON004": ("content", "low", "No outbound source citations",
               "Link to primary sources for claims. Cited pages are more likely to be cited."),
    "CON005": ("content", "low", "No plain definition of what you are",
               "Add one sentence a model can lift verbatim: '<Brand> is a <category> that <does what> for <whom>.'"),
}

HYPE_WORDS = [
    "revolutionary", "revolutionize", "revolutionise", "cutting-edge", "cutting edge", "world-class",
    "best-in-class", "state-of-the-art", "game-changer", "game-changing", "next-generation", "next-gen",
    "seamless", "seamlessly", "unlock", "unleash", "elevate", "empower", "synergy", "synergies",
    "leverage", "disruptive", "holistic", "transformative", "unparalleled", "unmatched",
    "industry-leading", "groundbreaking", "supercharge", "turnkey", "one-stop", "innovative",
    "robust", "reimagine", "reimagined", "bespoke", "unrivalled", "unrivaled", "top-notch",
]
SOCIAL_HOSTS = ("facebook.com", "instagram.com", "twitter.com", "x.com", "linkedin.com", "youtube.com",
                "tiktok.com", "pinterest.com", "wa.me", "whatsapp.com", "t.me", "threads.net",
                "snapchat.com", "discord.gg", "discord.com", "reddit.com/submit", "api.whatsapp.com")
ARTICLE_TYPES = {"article", "blogposting", "newsarticle", "techarticle", "scholarlyarticle", "report",
                 "howto", "medicalwebpage"}
ENTITY_TYPES = {"organization", "corporation", "localbusiness", "person", "educationalorganization",
                "ngo", "onlinestore", "store", "restaurant", "professionalservice", "school",
                "collegeoruniversity", "medicalorganization", "sportsorganization"}
APP_ROOT_IDS = {"root", "app", "__next", "__nuxt", "___gatsby", "svelte", "q-app", "main-app"}
QUESTION_START = re.compile(
    r"^(how|what|why|when|where|which|who|whom|whose|can|could|does|do|did|is|are|should|will|would)\b",
    re.I)
WORD_RE = re.compile(r"\w+(?:['\u2019]\w+)?", re.UNICODE)
FACT_RE = re.compile(
    r"(?:[$\u20ac\u00a3\u20b9]\s?\d[\d,.]{0,30})"
    r"|(?:\b\d[\d,.]{0,30}\s?(?:%|percent|x\b|k\b|m\b|bn\b|million|billion|thousand|hours?|hrs?\b|days?|weeks?|"
    r"months?|years?|minutes?|mins?\b|seconds?|users?|customers?|clients?|students?|countries|cities|"
    r"projects?|aed|usd|eur|gbp|inr|kg|km|mb|gb|tb|ms\b|fps))"
    r"|(?:\b(?:19|20)\d{2}\b)", re.I)


# ---------------------------------------------------------------------------
# robots.txt (RFC 9309 semantics: exact product-token group match, fallback to
# '*', longest matching path wins, Allow wins ties, supports * and $)
# ---------------------------------------------------------------------------
class Robots:
    def __init__(self, text):
        if text and text.startswith("\ufeff"):
            text = text[1:]  # a UTF-8 byte order mark would hide the first User-agent line
        self.present = text is not None
        self.raw = text or ""
        self.groups = []  # list of (agents[list], rules[list of (allow, pattern)])
        self.sitemaps = []
        if text:
            self._parse(text)

    def _parse(self, text):
        agents, rules, last_agent = [], [], False
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line or ":" not in line:
                continue
            key, value = line.split(":", 1)
            key, value = key.strip().lower(), value.strip()
            if key == "user-agent":
                if not last_agent and agents:
                    self.groups.append((agents, rules))
                    agents, rules = [], []
                agents.append(value.split("/")[0].strip().lower())
                last_agent = True
            elif key in ("allow", "disallow"):
                last_agent = False
                if agents:
                    rules.append((key == "allow", value))
            elif key == "sitemap":
                self.sitemaps.append(value)
            # Other records (Crawl-delay, Host, ...) are ignored without ending the
            # user-agent run, so they never split a group (RFC 9309 section 2.2.4).
        if agents:
            self.groups.append((agents, rules))

    def group_for(self, token):
        t = token.lower()
        rules = [r for a, g in self.groups if t in a for r in g]
        if any(t in a for a, _ in self.groups):
            return rules, True
        return [r for a, g in self.groups if "*" in a for r in g], False

    def allowed(self, token, path="/"):
        if not self.present:
            return True
        rules, _ = self.group_for(token)
        best = None
        for allow, pattern in rules:
            if not pattern:
                continue
            if _robots_match(pattern, path):
                size = len(pattern)
                if best is None or size > best[0] or (size == best[0] and allow):
                    best = (size, allow)
        return True if best is None else best[1]


# Robots meta / X-Robots-Tag directives that stop indexing or snippet reuse.
# Compared as whole comma-separated tokens: "max-image-preview:none" only limits
# image previews, so a substring test for "none" was wrong.
_ROBOTS_VALUE_DIRECTIVES = {"max-snippet", "max-image-preview", "max-video-preview", "unavailable_after"}


def blocking_directives(*values):
    bad = []
    for value in values:
        for tok in (value or "").lower().split(","):
            tok = tok.replace(" ", "")
            if not tok:
                continue
            name, _, rest = tok.partition(":")
            if rest and name not in _ROBOTS_VALUE_DIRECTIVES:
                tok = rest  # X-Robots-Tag "googlebot: noindex" style prefix
                name, _, rest = tok.partition(":")
            if name in ("noindex", "nosnippet", "none") and not rest:
                hit = name
            elif name == "max-snippet" and rest == "0":
                hit = "max-snippet:0"
            else:
                continue
            if hit not in bad:
                bad.append(hit)
    return bad


_ROBOTS_CACHE = {}


def _robots_match(pattern, path):
    rx = _ROBOTS_CACHE.get(pattern)
    if rx is None:
        anchored = pattern.endswith("$")
        body = pattern[:-1] if anchored else pattern
        rx = re.compile("^" + "".join(".*" if c == "*" else re.escape(c) for c in body) + ("$" if anchored else ""))
        _ROBOTS_CACHE[pattern] = rx
    return rx.match(path) is not None


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
@dataclass
class Resp:
    status: int
    headers: dict
    body: str
    url: str
    error: str = ""


def _decode(raw, content_type):
    charset = "utf-8"
    m = re.search(r"charset=([\w-]+)", content_type or "", re.I)
    if m:
        charset = m.group(1)
    try:
        return raw.decode(charset, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


def fetch(url, ua=TOOL_UA, timeout=15, max_bytes=4_000_000):
    req = urllib.request.Request(url, headers={
        "User-Agent": ua,
        "Accept": "text/html,application/xhtml+xml,text/plain,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            headers = {k.lower(): v for k, v in r.headers.items()}
            return Resp(r.status, headers, _decode(r.read(max_bytes), headers.get("content-type")), r.geturl())
    except urllib.error.HTTPError as e:
        headers = {k.lower(): v for k, v in (e.headers or {}).items()}
        try:
            body = _decode(e.read(300_000), headers.get("content-type"))
        except Exception:
            body = ""
        return Resp(e.code, headers, body, url)
    except Exception as e:  # network, DNS, TLS, timeout
        return Resp(0, {}, "", url, error=str(e))


def _looks_like_html(text):
    head = (text or "")[:600].lower()
    return "<html" in head or "<!doctype html" in head or "<head" in head


# ---------------------------------------------------------------------------
# HTML parsing
# ---------------------------------------------------------------------------
@dataclass
class Page:
    loc: str
    status: int = 200
    headers: dict = field(default_factory=dict)
    lang: str = ""
    title: str = ""
    meta: dict = field(default_factory=dict)
    canonical: str = ""
    headings: list = field(default_factory=list)
    blocks: list = field(default_factory=list)
    li_count: int = 0
    table_count: int = 0
    images: int = 0
    images_no_alt: int = 0
    jsonld: list = field(default_factory=list)
    jsonld_errors: int = 0
    links: list = field(default_factory=list)  # (href, in_chrome)
    dates: list = field(default_factory=list)
    author_hint: bool = False
    text: str = ""
    words: int = 0
    html_len: int = 0
    script_count: int = 0
    app_root: bool = False
    is_home: bool = False

    @property
    def entities(self):
        out = []
        for block in self.jsonld:
            out.extend(_flatten_jsonld(block))
        return out

    @property
    def types(self):
        found = set()
        for e in self.entities:
            t = e.get("@type")
            for x in (t if isinstance(t, list) else [t]):
                if isinstance(x, str):
                    found.add(x.split("/")[-1].lower())
        return found

    @property
    def is_content(self):
        return (self.words >= 300 or bool(self.types & ARTICLE_TYPES)
                or self.meta.get("og:type", "").lower() == "article")


def _flatten_jsonld(node):
    out = []
    if isinstance(node, list):
        for n in node:
            out.extend(_flatten_jsonld(n))
    elif isinstance(node, dict):
        if "@graph" in node:
            out.extend(_flatten_jsonld(node["@graph"]))
        if "@type" in node:
            out.append(node)
    return out


CAPTURE = {"h1", "h2", "h3", "h4", "h5", "h6", "p"}
SKIP = {"script", "style", "noscript", "template", "svg", "iframe", "canvas", "object", "math"}
BLOCK = {"div", "section", "article", "ul", "ol", "li", "table", "header", "footer", "nav", "main",
         "aside", "blockquote", "figure", "form", "pre", "dl", "h1", "h2", "h3", "h4", "h5", "h6", "p"}
CHROME = {"nav", "footer"}


def _norm(s):
    return re.sub(r"\s+", " ", s).strip()


class _Parser(HTMLParser):
    def __init__(self, page):
        super().__init__(convert_charrefs=True)
        self.p = page
        self.skip = []
        self.in_title = False
        self.title_done = False
        self.caps = []
        self.jsonld_buf = None
        self.text = []
        self.chrome = 0
        self.anchor = None

    def _close_p(self):
        if self.caps and self.caps[-1][0] == "p":
            self._record(self.caps.pop())

    def _record(self, cap):
        tag, parts = cap
        text = _norm("".join(parts))
        if not text:
            return
        if tag == "p":
            self.p.blocks.append(("p", text))
        else:
            level = int(tag[1])
            self.p.headings.append((level, text))
            self.p.blocks.append(("h", level, text))

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.append(tag)
            return
        if tag == "script":
            if "ld+json" in a.get("type", "").lower():
                self.jsonld_buf = []
            else:
                self.p.script_count += 1
                self.skip.append(tag)
            return
        if tag in SKIP:
            self.skip.append(tag)
            return
        if tag in BLOCK:
            self._close_p()
        if tag == "html":
            self.p.lang = a.get("lang", "") or a.get("xml:lang", "")
        elif tag == "title" and not self.title_done:
            self.in_title = True
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or a.get("http-equiv") or a.get("itemprop") or "").lower()
            if key:
                content = a.get("content", "")
                if key == "robots" and key in self.p.meta:
                    self.p.meta[key] += "," + content
                else:
                    self.p.meta.setdefault(key, content)
                if key in ("article:published_time", "article:modified_time", "datepublished",
                           "datemodified", "date", "last-modified"):
                    self.p.dates.append(content)
                if key == "author":
                    self.p.author_hint = True
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel and not self.p.canonical:
                self.p.canonical = a.get("href", "")
            if "author" in rel:
                self.p.author_hint = True
        elif tag == "a":
            self.anchor = a.get("href", "")
            self.p.links.append((self.anchor, self.chrome > 0))
            if "author" in a.get("rel", "").lower():
                self.p.author_hint = True
        elif tag == "img":
            self.p.images += 1
            if "alt" not in a:
                self.p.images_no_alt += 1
        elif tag == "time":
            if a.get("datetime"):
                self.p.dates.append(a["datetime"])
        elif tag == "table":
            self.p.table_count += 1
        elif tag == "li":
            self.p.li_count += 1
        if tag in CHROME:
            self.chrome += 1
        if a.get("id", "").lower() in APP_ROOT_IDS:
            self.p.app_root = True
        marker = " ".join((a.get("class", ""), a.get("id", ""), a.get("itemprop", ""))).lower()
        if "author" in marker or "byline" in marker:
            self.p.author_hint = True
        if a.get("itemprop", "").lower() in ("datepublished", "datemodified") and (a.get("content") or a.get("datetime")):
            self.p.dates.append(a.get("content") or a.get("datetime"))
        if tag in CAPTURE:
            self.caps.append((tag, []))

    def handle_startendtag(self, tag, attrs):
        depth = len(self.skip)
        self.handle_starttag(tag, attrs)
        # No end tag will follow, so a self-closing <svg/>, <iframe/> or <script/> must not open a skip.
        del self.skip[depth:]
        if tag == "script":
            self.jsonld_buf = None
        if tag in CAPTURE:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
            return
        if tag == "script" and self.jsonld_buf is not None:
            raw = "".join(self.jsonld_buf).strip()
            self.jsonld_buf = None
            if raw:
                try:
                    self.p.jsonld.append(json.loads(raw))
                except ValueError:
                    self.p.jsonld_errors += 1
            return
        if tag == "title":
            if self.in_title:
                self.title_done = True
            self.in_title = False
        elif tag == "a":
            self.anchor = None
        if tag in CHROME and self.chrome:
            self.chrome -= 1
        if tag in CAPTURE:
            for i in range(len(self.caps) - 1, -1, -1):
                if self.caps[i][0] == tag:
                    while len(self.caps) > i:
                        self._record(self.caps.pop())
                    break
        elif tag in BLOCK:
            self._close_p()

    def handle_data(self, data):
        if self.jsonld_buf is not None:
            self.jsonld_buf.append(data)
            return
        if self.skip:
            return
        if self.in_title:
            self.p.title += data
            return
        self.text.append(data)
        for cap in self.caps:
            cap[1].append(data)

    def finish(self):
        self.close()
        while self.caps:
            self._record(self.caps.pop())
        self.p.title = _norm(self.p.title)
        self.p.text = _norm(" ".join(self.text))
        self.p.words = len(WORD_RE.findall(self.p.text))


def parse_page(loc, html, status=200, headers=None):
    page = Page(loc=loc, status=status, headers=headers or {}, html_len=len(html or ""))
    parser = _Parser(page)
    try:
        parser.feed(html or "")
    except Exception:
        pass
    parser.finish()
    return page


# ---------------------------------------------------------------------------
# Sources: directory, single file, live URL
# ---------------------------------------------------------------------------
IGNORE_DIRS = {"node_modules", ".git", ".svn", "vendor", "__pycache__", ".next", ".cache", ".venv"}


class Source:
    kind = "dir"
    label = ""
    base_url = ""
    robots = None
    root_files = {}
    pages = []
    probe = []
    notes = []


def _origin(url):
    u = urllib.parse.urlsplit(url)
    return "%s://%s" % (u.scheme, u.netloc)


_INDEX_FILE = re.compile(r"/(?:index|default)\.(?:html?|php|aspx?)$", re.I)
_DEFAULT_PORTS = {"http": 80, "https": 443}


def _site_host(url):
    """Host used to decide whether a URL belongs to the audited site: lowercased, without a leading www."""
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def _url_key(url):
    """One key per page, so the same page reached by different spellings is fetched once.

    Ignores the fragment, http vs https, letter case in the host, a leading www, default ports,
    a trailing slash, and an index file (/, /index.html and an empty path are the same page).
    """
    u = urllib.parse.urlsplit(url.strip())
    try:
        port = u.port
    except ValueError:
        port = None
    netloc = _site_host(url)
    if port and port != _DEFAULT_PORTS.get(u.scheme.lower()):
        netloc += ":%d" % port
    path = _INDEX_FILE.sub("/", u.path or "/")
    if len(path) > 1:
        path = path.rstrip("/") or "/"
    return (netloc, path, u.query)


def _same_site(url, host):
    return urllib.parse.urlsplit(url).scheme.lower() in ("http", "https") and _site_host(url) == host


def load_dir(root, base_url="", max_pages=200):
    src = Source()
    src.kind, src.label, src.base_url = "dir", root, base_url.rstrip("/")
    src.notes = []
    src.probe = []
    src.root_files = {}
    for name in ("robots.txt", "llms.txt", "sitemap.xml", "sitemap_index.xml"):
        path = os.path.join(root, name)
        if os.path.isfile(path):
            with open(path, encoding="utf-8", errors="replace") as fh:
                src.root_files[name] = fh.read()
    files = []
    for dirpath, dirnames, filenames in (os.walk(root) if max_pages else []):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORE_DIRS and not d.startswith("."))
        for fn in filenames:
            if fn.lower().endswith((".html", ".htm")):
                rel = os.path.relpath(os.path.join(dirpath, fn), root).replace(os.sep, "/")
                if rel.startswith("404") or rel.endswith("/404.html") or "/_" in "/" + rel:
                    continue
                files.append(rel)
    files.sort(key=lambda r: (0 if r in ("index.html", "index.htm") else 1, r.count("/"), r))
    if len(files) > max_pages:
        src.notes.append("Scanned %d of %d HTML files (raise --max-pages to scan more)." % (max_pages, len(files)))
        files = files[:max_pages]
    src.pages = []
    for i, rel in enumerate(files):
        with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as fh:
            html = fh.read()
        path = "/" + rel
        if path.endswith("/index.html") or path.endswith("/index.htm"):
            path = path.rsplit("/", 1)[0] + "/"
        loc = (src.base_url + path) if src.base_url else path
        page = parse_page(loc, html)
        page.is_home = (i == 0 and rel in ("index.html", "index.htm"))
        src.pages.append(page)
    if src.pages and not any(p.is_home for p in src.pages):
        src.pages[0].is_home = True
    src.robots = Robots(src.root_files.get("robots.txt"))
    return src


def load_file(path, base_url=""):
    src = load_dir(os.path.dirname(os.path.abspath(path)) or ".", base_url, max_pages=0)
    with open(path, encoding="utf-8", errors="replace") as fh:
        page = parse_page(base_url or os.path.basename(path), fh.read())
    page.is_home = True
    src.kind, src.label, src.pages, src.notes = "file", path, [page], []
    return src


def _sitemap_urls(text, host, depth=0, limit=500):
    urls = [html_unescape(u) for u in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text or "", re.I)]
    if "<sitemapindex" in (text or "").lower() and depth < 2:
        nested = []
        for sm in urls[:5]:
            r = fetch(sm)
            if r.status == 200:
                nested.extend(_sitemap_urls(r.body, host, depth + 1, limit))
            if len(nested) >= limit:
                break
        return nested[:limit]
    return [u for u in urls if _same_site(u, host)][:limit]


def load_url(url, max_pages=25, probe=False):
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    origin = _origin(url)
    src = Source()
    src.kind, src.label, src.base_url = "url", url, origin
    src.notes, src.probe, src.root_files = [], [], {}
    for name in ("robots.txt", "llms.txt"):
        r = fetch(origin + "/" + name)
        if r.status == 200 and r.body.strip() and not _looks_like_html(r.body):
            src.root_files[name] = r.body
    src.robots = Robots(src.root_files.get("robots.txt"))
    sitemap_text = None
    for sm in (src.robots.sitemaps or []) + [origin + "/sitemap.xml", origin + "/sitemap_index.xml"]:
        r = fetch(sm)
        if r.status == 200 and "<loc>" in r.body.lower():
            sitemap_text = r.body
            src.root_files["sitemap.xml"] = r.body
            break
    host = _site_host(url)
    queue = [url]
    pending_sitemap = None
    if sitemap_text:
        pending_sitemap = sitemap_text
    tried, scanned, src.pages = set(), set(), []
    i = 0
    while i < len(queue) and len(src.pages) < max_pages:
        target = queue[i].split("#")[0]
        i += 1
        key = _url_key(target)
        if key in tried:
            continue
        tried.add(key)
        r = fetch(target)
        if r.error:
            src.notes.append("Could not fetch %s: %s" % (target, r.error))
            continue
        final = (r.url or target).split("#")[0]
        if not src.pages and _site_host(final) != host:
            # The start URL redirected to another host (e.g. example.com -> example.co.uk): audit that site.
            host = _site_host(final)
            src.base_url = _origin(final)
        final_key = _url_key(final)
        if final_key in scanned or not _same_site(final, host):
            continue  # a redirect to a page already scanned, or off the site
        tried.add(final_key)
        ctype = r.headers.get("content-type", "")
        if r.status == 200 and ctype and "html" not in ctype.lower():
            continue
        page = parse_page(final, r.body, r.status, r.headers)
        page.is_home = (len(src.pages) == 0)
        src.pages.append(page)
        scanned.add(final_key)
        if pending_sitemap is not None:
            listed = _sitemap_urls(pending_sitemap, host)
            if listed:
                queue += listed
            else:
                src.notes.append("sitemap.xml lists no URLs on %s; crawled links instead." % host)
                sitemap_text = None
            pending_sitemap = None
        if not sitemap_text and len(queue) < max_pages * 4:
            for href, _ in page.links:
                absu = urllib.parse.urljoin(final, href).split("#")[0]
                if _same_site(absu, host) and not re.search(r"\.(pdf|jpe?g|png|gif|webp|svg|zip|mp4|css|js)$", absu, re.I):
                    queue.append(absu)
    if probe:
        src.probe = probe_bots(url)
    return src


CHALLENGE_MARKERS = ("cf-chl", "challenge-platform", "just a moment...", "attention required",
                     "captcha", "verify you are human", "access denied", "_incapsula_", "px-captcha")


def probe_bots(url):
    base = fetch(url, ua=BROWSER_UA)
    results = []
    for bot in AI_BOTS:
        ua = "Mozilla/5.0 (compatible; %s/1.0; +%s)" % (bot["token"], HOMEPAGE)
        r = fetch(url, ua=ua)
        low = r.body[:20000].lower()
        challenged = any(m in low for m in CHALLENGE_MARKERS) and not any(
            m in base.body[:20000].lower() for m in CHALLENGE_MARKERS)
        blocked = (200 <= base.status < 400) and (r.status in (401, 403, 406, 429, 451, 503, 0) or challenged)
        results.append({"token": bot["token"], "purpose": bot["purpose"], "status": r.status,
                        "baseline": base.status, "blocked": blocked, "challenged": challenged})
    return results


# ---------------------------------------------------------------------------
# Rules engine
# ---------------------------------------------------------------------------
@dataclass
class Finding:
    id: str
    category: str
    severity: str
    title: str
    detail: str
    fix: str
    pages: list = field(default_factory=list)
    scope: int = 0  # pages evaluated for page-level rules, 0 for site-level

    def as_dict(self):
        return {"id": self.id, "category": self.category, "severity": self.severity, "title": self.title,
                "detail": self.detail, "fix": self.fix, "pages": self.pages, "scope": self.scope}


def _finding(rule_id, detail, pages=None, scope=0, severity=None):
    cat, sev, title, fix = RULES[rule_id]
    return Finding(rule_id, cat, severity or sev, title, detail, fix, pages or [], scope)


def _path_of(loc):
    if loc.startswith("http"):
        u = urllib.parse.urlsplit(loc)
        return (u.path or "/") + (("?" + u.query) if u.query else "")
    return loc if loc.startswith("/") else "/" + loc


def _parse_date(value):
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", value or "")
    if not m:
        return None
    try:
        return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=timezone.utc)
    except ValueError:
        return None


def _brand(src):
    home = next((p for p in src.pages if p.is_home), src.pages[0] if src.pages else None)
    if not home:
        return ""
    if home.meta.get("og:site_name"):
        return home.meta["og:site_name"].strip()
    for e in home.entities:
        t = e.get("@type")
        tl = {x.lower() for x in (t if isinstance(t, list) else [t]) if isinstance(x, str)}
        if tl & (ENTITY_TYPES | {"website"}) and isinstance(e.get("name"), str):
            return e["name"].strip()
    generic = {"home", "homepage", "welcome", "index", "loading", "untitled", "official site", "official website"}
    parts = [x.strip() for x in re.split(r"\s+[|\u2013\u2014:\u00b7-]\s+", home.title) if x.strip()]
    parts = [x for x in parts if x.lower().strip(" .!") not in generic and not x.lower().startswith("loading")]
    if len(parts) > 1:
        return min(parts, key=len)
    return parts[0] if parts else ""


def _block_text(page, limit_words):
    out, count = [], 0
    for b in page.blocks:
        t = b[-1]
        out.append(t)
        count += len(WORD_RE.findall(t))
        if count >= limit_words:
            break
    return " ".join(out)


def run_rules(src):
    F = []
    pages = src.pages
    robots = src.robots or Robots(None)
    home = next((p for p in pages if p.is_home), pages[0] if pages else None)

    # ---- access: robots
    bot_rows = []
    for bot in AI_BOTS:
        ok = robots.allowed(bot["token"], "/")
        _, explicit = robots.group_for(bot["token"])
        bot_rows.append(dict(bot, allowed=ok, explicit=explicit))
    if robots.present and not robots.allowed("SomeRandomCrawler", "/") and all(
            not robots.group_for(b["token"])[1] for b in AI_BOTS):
        F.append(_finding("ACC002", "'User-agent: *' disallows '/'. Every crawler, AI or not, is shut out."))
    else:
        blocked = [b for b in bot_rows if not b["allowed"] and b["purpose"] in ("search", "user")]
        if blocked:
            F.append(_finding("ACC001", "Blocked from '/': " + ", ".join(
                "%s (%s)" % (b["token"], b["powers"]) for b in blocked) + "."))
    trained = [b["token"] for b in bot_rows if not b["allowed"] and b["purpose"] == "training"]
    if trained:
        F.append(_finding("ACC003", "Training-only agents blocked: " + ", ".join(trained) + "."))
    if not robots.present:
        F.append(_finding("ACC009", "No robots.txt at the site root. Crawlers default to allow-all, "
                                    "but you have no explicit policy and no sitemap declaration."))
    has_sitemap = "sitemap.xml" in src.root_files or "sitemap_index.xml" in src.root_files or bool(robots.sitemaps)
    if not has_sitemap:
        F.append(_finding("ACC007", "Neither /sitemap.xml nor a Sitemap line in robots.txt was found."))
    elif robots.present and not robots.sitemaps:
        F.append(_finding("ACC008", "A sitemap exists but robots.txt does not point to it."))
    llms = src.root_files.get("llms.txt")
    if llms is None:
        F.append(_finding("ACC013", "No /llms.txt at the site root."))
    else:
        lines = [l.strip() for l in llms.splitlines() if l.strip()]
        problems = []
        if not lines or not lines[0].startswith("# "):
            problems.append("first line is not a '# Name' heading")
        if not any(l.startswith(">") for l in lines[:6]):
            problems.append("no '> summary' blockquote near the top")
        if not re.search(r"\[[^\]]+\]\([^)]+\)", llms):
            problems.append("no markdown links to pages")
        if problems:
            F.append(_finding("ACC014", "llms.txt: " + "; ".join(problems) + "."))

    # ---- access: probe
    if src.probe:
        hit = [r for r in src.probe if r["blocked"] and r["purpose"] in ("search", "user")]
        if hit:
            F.append(_finding("ACC006", "Browser request got HTTP %s, but: %s." % (
                hit[0]["baseline"], ", ".join("%s got %s%s" % (r["token"], r["status"] or "no response",
                                                               " + challenge page" if r["challenged"] else "")
                                              for r in hit))))

    # ---- page-level
    n = len(pages)
    content = [p for p in pages if p.is_content]
    buckets = {k: [] for k in ("ACC004", "ACC005", "ACC010", "ACC011", "ACC012", "STR001", "STR002",
                               "STR003", "STR004", "STR005", "STR006", "STR007", "STR009", "STR010",
                               "STR011", "STR012", "ENT002", "ENT005", "ENT006", "ENT007", "ENT008",
                               "ENT009", "CON002", "CON003", "CON004")}
    notes = {k: [] for k in buckets}
    host = urllib.parse.urlsplit(src.base_url).netloc.lower() if src.base_url else ""
    now = datetime.now(timezone.utc)
    hype_hits_all = {}

    for p in pages:
        loc = p.loc
        # error status
        if p.status and (p.status >= 400):
            buckets["ACC010"].append(loc)
            notes["ACC010"].append("%s -> %s" % (loc, p.status))
            continue
        # JS shell
        if p.words < 60 and (p.app_root or p.script_count >= 3) and p.html_len > 500:
            buckets["ACC004"].append(loc)
            notes["ACC004"].append("%s: %d words of HTML text, %d scripts" % (loc, p.words, p.script_count))
        # robots meta / header
        bad = blocking_directives(p.meta.get("robots", ""), p.meta.get("googlebot", ""),
                                  p.headers.get("x-robots-tag", ""))
        if bad:
            buckets["ACC005"].append(loc)
            notes["ACC005"].append("%s: %s" % (loc, ", ".join(bad)))
        # canonical
        if not p.canonical:
            buckets["ACC011"].append(loc)
        elif host and p.canonical.startswith("http"):
            ch = urllib.parse.urlsplit(p.canonical).netloc.lower()
            if ch and ch.replace("www.", "") != host.replace("www.", ""):
                buckets["ACC012"].append(loc)
                notes["ACC012"].append("%s -> %s" % (loc, p.canonical))
        # title / description / lang
        if not p.title:
            buckets["STR006"].append(loc)
        if not p.meta.get("description", "").strip():
            buckets["STR007"].append(loc)
        if not p.lang:
            buckets["STR010"].append(loc)
        # headings
        h1 = sum(1 for lvl, _ in p.headings if lvl == 1)
        if h1 != 1 and p.words >= 60:
            buckets["STR001"].append(loc)
            notes["STR001"].append("%s: %d H1" % (loc, h1))
        prev = 0
        for lvl, _ in p.headings:
            if prev and lvl > prev + 1:
                buckets["STR002"].append(loc)
                notes["STR002"].append("%s: H%d jumps to H%d" % (loc, prev, lvl))
                break
            prev = lvl
        # images
        if p.images >= 3 and p.images_no_alt / float(p.images) > 0.25:
            buckets["STR011"].append(loc)
            notes["STR011"].append("%s: %d of %d images" % (loc, p.images_no_alt, p.images))
        # paragraphs markup
        paras = [b[1] for b in p.blocks if b[0] == "p"]
        if p.words >= 150 and not paras:
            buckets["STR012"].append(loc)
        # json-ld
        if p.jsonld_errors:
            buckets["ENT002"].append(loc)
            notes["ENT002"].append("%s: %d invalid block(s)" % (loc, p.jsonld_errors))
        if not p.meta.get("og:title") or not p.meta.get("og:description"):
            buckets["ENT009"].append(loc)
        # hype
        low = " " + p.text.lower() + " "
        hits = {}
        for w in HYPE_WORDS:
            c = len(re.findall(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", low))
            if c:
                hits[w] = c
        total_hype = sum(hits.values())
        if p.words >= 80 and total_hype >= 3 and total_hype * 1000.0 / max(p.words, 1) >= 4:
            buckets["CON002"].append(loc)
            top = sorted(hits.items(), key=lambda kv: -kv[1])[:5]
            notes["CON002"].append("%s: %s" % (loc, ", ".join("%s x%d" % kv for kv in top)))
            for k, v in hits.items():
                hype_hits_all[k] = hype_hits_all.get(k, 0) + v

        if not p.is_content:
            continue
        # ---- content-page rules
        first = None
        for b in p.blocks[:12]:
            if b[0] == "p" and len(WORD_RE.findall(b[1])) >= 12:
                first = b[1]
                break
        fw = len(WORD_RE.findall(first)) if first else 0
        if first is None or fw > 110:
            buckets["STR003"].append(loc)
            notes["STR003"].append("%s: %s" % (loc, "no substantial opening paragraph" if first is None
                                               else "opening paragraph is %d words" % fw))
        long_paras = [x for x in paras if len(WORD_RE.findall(x)) > 150]
        if long_paras:
            buckets["STR004"].append(loc)
            notes["STR004"].append("%s: %d paragraph(s) over 150 words" % (loc, len(long_paras)))
        subs = [t for lvl, t in p.headings if lvl in (2, 3)]
        if len(subs) >= 3 and not any(t.rstrip().endswith("?") or QUESTION_START.match(t) for t in subs):
            buckets["STR005"].append(loc)
        if p.words >= 600 and p.li_count < 3 and p.table_count == 0:
            buckets["STR009"].append(loc)
        types = p.types
        if types & ARTICLE_TYPES:
            for e in p.entities:
                t = e.get("@type")
                tl = {x.lower() for x in (t if isinstance(t, list) else [t]) if isinstance(x, str)}
                if tl & ARTICLE_TYPES:
                    missing = [k for k in ("author", "datePublished", "dateModified") if not e.get(k)]
                    if missing:
                        buckets["ENT005"].append(loc)
                        notes["ENT005"].append("%s: missing %s" % (loc, ", ".join(missing)))
                    break
        if not p.author_hint and not any(isinstance(e.get("author"), (dict, list, str)) for e in p.entities):
            if not p.is_home:
                buckets["ENT006"].append(loc)
        dates = [d for d in (_parse_date(x) for x in p.dates) if d]
        for e in p.entities:
            for k in ("dateModified", "datePublished"):
                d = _parse_date(e.get(k) if isinstance(e.get(k), str) else "")
                if d:
                    dates.append(d)
        if not dates and not p.is_home:
            buckets["ENT007"].append(loc)
        elif dates:
            newest = max(dates)
            age = (now - newest).days
            if age > 548:
                buckets["ENT008"].append(loc)
                notes["ENT008"].append("%s: last dated %s (%d months ago)" % (loc, newest.date(), age // 30))
        facts = len(FACT_RE.findall(p.text))
        if p.words >= 300 and facts * 1000.0 / p.words < 3:
            buckets["CON003"].append(loc)
            notes["CON003"].append("%s: %d concrete facts in %d words" % (loc, facts, p.words))
        outbound = 0
        for href, in_chrome in p.links:
            if in_chrome or not href.lower().startswith("http"):
                continue
            h = urllib.parse.urlsplit(href).netloc.lower()
            if host and h.replace("www.", "") == host.replace("www.", ""):
                continue
            if any(s in href.lower() for s in SOCIAL_HOSTS):
                continue
            outbound += 1
        if p.words >= 500 and outbound == 0 and not p.is_home:
            buckets["CON004"].append(loc)

    scope = {
        "STR003": len(content), "STR004": len(content), "STR005": len(content), "STR009": len(content),
        "ENT005": len(content), "ENT006": len([p for p in content if not p.is_home]),
        "ENT007": len([p for p in content if not p.is_home]), "ENT008": len(content),
        "CON003": len(content), "CON004": len([p for p in content if not p.is_home]),
    }
    for rid, locs in buckets.items():
        if not locs:
            continue
        sc = scope.get(rid, n) or n
        detail = "%d of %d page(s)." % (len(locs), sc)
        if notes[rid]:
            detail += " " + "; ".join(notes[rid][:4]) + (" ..." if len(notes[rid]) > 4 else "")
        sev = None
        if rid == "ACC005" and home and home.loc in locs:
            sev = "critical"
        if rid == "ACC004" and home and home.loc not in locs and len(locs) < sc / 2.0:
            sev = "high"
        F.append(_finding(rid, detail, locs, sc, severity=sev))

    # duplicate titles
    seen = {}
    for p in pages:
        if p.title:
            seen.setdefault(p.title.lower(), []).append(p.loc)
    dups = {t: l for t, l in seen.items() if len(l) > 1}
    if dups:
        locs = [x for l in dups.values() for x in l]
        F.append(_finding("STR008", "%d title(s) shared by multiple pages, e.g. '%s'." % (
            len(dups), list(dups.keys())[0][:60]), locs, n))

    # ---- entity: site level
    all_types = set()
    for p in pages:
        all_types |= p.types
    if pages and not any(p.jsonld for p in pages):
        F.append(_finding("ENT001", "None of the %d scanned page(s) carries JSON-LD." % n))
    if home:
        home_types = home.types
        if not (home_types & ENTITY_TYPES) and not any("organization" in t or "business" in t for t in home_types):
            F.append(_finding("ENT003", "Homepage JSON-LD types: %s." % (", ".join(sorted(home_types)) or "none")))
        entities = [e for e in home.entities if isinstance(e.get("@type"), (str, list))]
        org = [e for e in entities if {x.lower() for x in (e["@type"] if isinstance(e["@type"], list)
                                                            else [e["@type"]]) if isinstance(x, str)} & ENTITY_TYPES]
        if org and not any(e.get("sameAs") for e in org):
            F.append(_finding("ENT004", "The %s entity on the homepage has no sameAs." % org[0].get("@type")))

    # ---- content: homepage brand clarity
    brand = _brand(src)
    if home and home.words >= 40:
        opening = _block_text(home, 120)
        if brand and brand.lower() not in opening.lower():
            F.append(_finding("CON001", "Brand '%s' does not appear in the homepage's first ~120 words of "
                                        "headings and paragraphs." % brand))
        lead = _block_text(home, 250)
        definitional = re.search(
            r"\b(is|are)\s+(an?|the)\b|\bwe\s+(are|build|make|help|provide|offer)\b|\bhelps?\s+\w+", lead, re.I)
        if not definitional:
            F.append(_finding("CON005", "No sentence in the homepage opening says what the brand is or does."))

    F.sort(key=lambda f: (SEVERITY_ORDER.index(f.severity), f.id))
    return F, bot_rows, brand


def score(findings):
    cats = {k: 100.0 for k in CATEGORIES}
    for f in findings:
        w = SEVERITY_WEIGHT[f.severity]
        if not w:
            continue
        if f.scope:
            frac = min(1.0, len(f.pages) / float(f.scope))
            w = w * (0.35 + 0.65 * frac)
        cats[f.category] = max(0.0, cats[f.category] - w)
    overall = sum(cats[k] * CATEGORIES[k][1] for k in CATEGORIES)
    gates = sorted({f.id for f in findings if f.id in GATE_RULES and f.severity == "critical"})
    capped = gates or None
    if gates and overall > GATE_CAP:
        overall = GATE_CAP
    overall = int(round(overall))
    grade = "A" if overall >= 90 else "B" if overall >= 80 else "C" if overall >= 70 else "D" if overall >= 60 else "F"
    return {"score": overall, "grade": grade, "capped_by": capped,
            "categories": {k: int(round(v)) for k, v in cats.items()}}


# ---------------------------------------------------------------------------
# Reporters
# ---------------------------------------------------------------------------
GATE_LABEL = {"ACC001": "AI search crawlers are blocked", "ACC002": "the whole site is disallowed",
              "ACC004": "pages render empty without JavaScript"}


def _use_color(stream):
    if os.environ.get("NO_COLOR") or not hasattr(stream, "isatty") or not stream.isatty():
        return False
    if os.name == "nt":
        os.system("")  # enables ANSI on Windows 10+ consoles
    return True


def _c(text, code, on):
    return "\033[%sm%s\033[0m" % (code, text) if on else text


SEV_COLOR = {"critical": "1;31", "high": "31", "medium": "33", "low": "36", "info": "2"}


def report_text(result, color=False):
    s, out = result["summary"], []
    out.append(_c("citable %s" % VERSION, "1", color) + "  GEO audit for AI answer engines")
    out.append("Target: %s  (%d page%s scanned)" % (result["target"], result["pages_scanned"],
                                                    "" if result["pages_scanned"] == 1 else "s"))
    if result.get("brand"):
        out.append("Entity: %s" % result["brand"])
    out.append("")
    gcol = "32" if s["score"] >= 80 else "33" if s["score"] >= 60 else "31"
    line = "  SCORE  %s/100  grade %s" % (_c(str(s["score"]), "1;" + gcol, color), s["grade"])
    if s["capped_by"]:
        line += "   (gate: %s)" % "; ".join(GATE_LABEL[g] for g in s["capped_by"])
    out.append(line)
    out.append("")
    for k, (label, weight) in CATEGORIES.items():
        v = s["categories"][k]
        bar = "#" * (v // 10) + "-" * (10 - v // 10)
        out.append("  %-16s [%s] %3d   (weight %d%%)" % (label, bar, v, int(weight * 100)))
    out.append("")
    bots = result["bots"]
    open_ = [b["token"] for b in bots if b["allowed"] and b["purpose"] != "training"]
    shut = [b["token"] for b in bots if not b["allowed"] and b["purpose"] != "training"]
    tshut = [b["token"] for b in bots if not b["allowed"] and b["purpose"] == "training"]
    out.append("  AI answer crawlers: %d allowed, %d blocked%s" % (
        len(open_), len(shut), (" (" + ", ".join(shut) + ")") if shut else ""))
    if tshut:
        out.append("  Training-only crawlers blocked: " + ", ".join(tshut))
    if result.get("probe"):
        pb = [r["token"] for r in result["probe"] if r["blocked"]]
        out.append("  Edge probe: %s" % ("no differential blocking seen" if not pb else "blocked for " + ", ".join(pb)))
    out.append("")
    findings = result["findings"]
    if not findings:
        out.append("  No issues found. Ship it.")
    for sev in SEVERITY_ORDER:
        group = [f for f in findings if f["severity"] == sev]
        if not group:
            continue
        out.append(_c(sev.upper(), SEV_COLOR[sev], color))
        for f in group:
            out.append("  %s  %s" % (_c(f["id"], "1", color), f["title"]))
            out.append("          %s" % f["detail"])
            out.append("          Fix: %s" % f["fix"])
        out.append("")
    if result["notes"]:
        out.extend("  Note: " + n for n in result["notes"])
    out.append("Rules: %s/blob/main/skills/citable/references/rules.md" % HOMEPAGE)
    return "\n".join(out)


def report_md(result):
    s, out = result["summary"], []
    out.append("# citable report: %s" % result["target"])
    out.append("")
    cap = (" (gate: %s)" % "; ".join(GATE_LABEL[g] for g in s["capped_by"])) if s["capped_by"] else ""
    out.append("**Score: %d/100 (%s)**%s  " % (s["score"], s["grade"], cap))
    out.append("%d page(s) scanned%s. Generated by [citable](%s) %s on %s." % (
        result["pages_scanned"], (", entity: **%s**" % result["brand"]) if result.get("brand") else "",
        HOMEPAGE, VERSION, result["generated"][:10]))
    out.append("")
    out.append("| Category | Score | Weight |")
    out.append("|---|---:|---:|")
    for k, (label, weight) in CATEGORIES.items():
        out.append("| %s | %d | %d%% |" % (label, s["categories"][k], int(weight * 100)))
    out.append("")
    out.append("## AI crawler access")
    out.append("")
    out.append("| Agent | Operator | Purpose | robots.txt |%s" % (" Edge probe |" if result.get("probe") else ""))
    out.append("|---|---|---|---|%s" % ("---|" if result.get("probe") else ""))
    probe = {r["token"]: r for r in (result.get("probe") or [])}
    for b in result["bots"]:
        row = "| %s | %s | %s | %s |" % (b["token"], b["operator"], b["purpose"], "allowed" if b["allowed"] else "**blocked**")
        if probe:
            r = probe.get(b["token"])
            row += " %s |" % ("**blocked (%s)**" % r["status"] if r and r["blocked"] else (r["status"] if r else ""))
        out.append(row)
    out.append("")
    out.append("## Findings")
    out.append("")
    if not result["findings"]:
        out.append("No issues found.")
    for f in result["findings"]:
        out.append("### %s `%s` %s" % (f["severity"].upper(), f["id"], f["title"]))
        out.append("")
        out.append(f["detail"])
        out.append("")
        out.append("**Fix:** " + f["fix"])
        out.append("")
    for n in result["notes"]:
        out.append("> Note: " + n)
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# llms.txt generator
# ---------------------------------------------------------------------------
def build_llms(src, brand):
    home = next((p for p in src.pages if p.is_home), src.pages[0] if src.pages else None)
    summary = ""
    if home:
        summary = home.meta.get("description", "") or next((b[1] for b in home.blocks if b[0] == "p"
                                                            and len(WORD_RE.findall(b[1])) >= 8), "")
    lines = ["# %s" % (brand or (home.title if home else "Site")), ""]
    if summary:
        lines += ["> %s" % _norm(summary), ""]
    sections = {}
    for p in src.pages:
        if p.status >= 400 or p.is_home:
            continue
        path = _path_of(p.loc).strip("/")
        sec = path.split("/")[0] if "/" in path else "Pages"
        sec = sec.replace("-", " ").replace("_", " ").title() if sec != "Pages" else sec
        title = p.title or path or p.loc
        for sep in (" | ", " - ", " \u2013 ", " \u2014 "):
            if brand and title.endswith(sep + brand):
                title = title[: -len(sep + brand)]
        desc = p.meta.get("description", "").strip()
        sections.setdefault(sec, []).append("- [%s](%s)%s" % (title.strip(), p.loc, (": " + desc) if desc else ""))
    order = sorted(sections, key=lambda k: (k != "Pages", k))
    for sec in order:
        lines += ["## %s" % sec, ""] + sections[sec] + [""]
    if not src.base_url:
        lines += ["<!-- Pass --base-url https://yourdomain.com so these links are absolute. -->"]
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def load_target(target, base_url, max_pages, probe):
    if re.match(r"^https?://", target, re.I) or (not os.path.exists(target) and "." in target and "/" not in target[:1]):
        return load_url(target, max_pages=max_pages, probe=probe)
    if os.path.isdir(target):
        return load_dir(target, base_url, max_pages=max_pages)
    if os.path.isfile(target):
        return load_file(target, base_url)
    raise SystemExit("citable: target not found: %s" % target)


def audit(target, base_url="", max_pages=None, probe=False):
    is_url = bool(re.match(r"^https?://", target, re.I)) or not os.path.exists(target)
    mp = max_pages or (25 if is_url else 200)
    src = load_target(target, base_url, mp, probe)
    if not src.pages:
        raise SystemExit("citable: no HTML pages found at %s" % target)
    findings, bots, brand = run_rules(src)
    result = {
        "tool": "citable", "version": VERSION, "target": src.label, "kind": src.kind,
        "generated": datetime.now(timezone.utc).isoformat(), "brand": brand,
        "pages_scanned": len(src.pages), "summary": score(findings),
        "bots": [{k: b[k] for k in ("token", "operator", "purpose", "powers", "allowed", "explicit")} for b in bots],
        "probe": src.probe or None,
        "findings": [f.as_dict() for f in findings],
        "pages": [{"url": p.loc, "status": p.status, "title": p.title, "words": p.words,
                   "content": p.is_content, "schema": sorted(p.types)} for p in src.pages],
        "notes": src.notes,
    }
    return result, src


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] not in ("audit", "llms", "bots", "-h", "--help", "--version"):
        argv.insert(0, "audit")
    ap = argparse.ArgumentParser(prog="citable", description="GEO audit: can AI answer engines crawl, "
                                 "understand and cite this site?")
    ap.add_argument("--version", action="version", version="citable " + VERSION)
    sub = ap.add_subparsers(dest="cmd")
    a = sub.add_parser("audit", help="audit a URL, a built site folder or an HTML file")
    a.add_argument("target")
    a.add_argument("--base-url", default="", help="public origin for a local folder, e.g. https://example.com")
    a.add_argument("--max-pages", type=int, default=None, help="default 25 for URLs, 200 for folders")
    a.add_argument("--probe-bots", action="store_true", help="URL mode: request the homepage as each AI agent "
                                                             "to detect CDN/WAF blocking")
    a.add_argument("--format", choices=("text", "md", "json"), default="text")
    a.add_argument("--out", default="", help="write the report to this file")
    a.add_argument("--fail-under", type=int, default=None, help="exit 1 when the score is below this")
    a.add_argument("--no-color", action="store_true")
    l = sub.add_parser("llms", help="draft an llms.txt from the site's pages")
    l.add_argument("target")
    l.add_argument("--base-url", default="")
    l.add_argument("--max-pages", type=int, default=None)
    l.add_argument("--out", default="")
    sub.add_parser("bots", help="list the AI crawlers citable checks")
    args = ap.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except Exception:
            pass

    if args.cmd == "bots":
        print("%-22s %-13s %-9s %s" % ("AGENT", "OPERATOR", "PURPOSE", "POWERS"))
        for b in AI_BOTS:
            print("%-22s %-13s %-9s %s" % (b["token"], b["operator"], b["purpose"], b["powers"]))
        return 0
    if args.cmd == "llms":
        result, src = audit(args.target, args.base_url, args.max_pages)
        text = build_llms(src, result["brand"])
        if args.out:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(text)
            print("citable: wrote %s" % args.out, file=sys.stderr)
        else:
            print(text, end="")
        return 0
    if args.cmd != "audit":
        ap.print_help()
        return 2

    result, _ = audit(args.target, args.base_url, args.max_pages, args.probe_bots)
    if args.format == "json":
        text = json.dumps(result, indent=2)
    elif args.format == "md":
        text = report_md(result)
    else:
        text = report_text(result, color=(not args.no_color and not args.out and _use_color(sys.stdout)))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + ("" if text.endswith("\n") else "\n"))
    else:
        print(text)
    s = result["summary"]
    print("citable score: %d/100 (%s)" % (s["score"], s["grade"]), file=sys.stderr)
    if args.fail_under is not None and s["score"] < args.fail_under:
        print("citable: score %d is below --fail-under %d" % (s["score"], args.fail_under), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
