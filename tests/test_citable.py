"""Tests for citable. Run: python -m unittest discover -s tests -v"""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "skills", "citable", "scripts", "citable.py")
FIX = os.path.join(HERE, "fixtures")
sys.path.insert(0, os.path.dirname(SCRIPT))

import citable  # noqa: E402


def ids(result):
    return {f["id"] for f in result["findings"]}


class RobotsDirectiveTests(unittest.TestCase):
    def test_whole_tokens_only(self):
        # max-image-preview:none only limits image previews (#4).
        self.assertEqual(citable.blocking_directives("index, follow, max-image-preview:none"), [])
        self.assertEqual(citable.blocking_directives("max-snippet:-1, max-video-preview:-1"), [])
        self.assertEqual(citable.blocking_directives("none"), ["none"])
        self.assertEqual(citable.blocking_directives("noindex,follow"), ["noindex"])
        self.assertEqual(citable.blocking_directives("max-snippet: 0"), ["max-snippet:0"])

    def test_x_robots_tag_bot_prefix(self):
        self.assertEqual(citable.blocking_directives("", "", "googlebot: noindex, nosnippet"), ["noindex", "nosnippet"])
        self.assertEqual(citable.blocking_directives("", "", "googlebot: max-image-preview:none"), [])


class RobotsTests(unittest.TestCase):
    def test_specific_group_overrides_star(self):
        r = citable.Robots("User-agent: *\nDisallow: /\n\nUser-agent: OAI-SearchBot\nAllow: /\n")
        self.assertTrue(r.allowed("OAI-SearchBot"))
        self.assertFalse(r.allowed("PerplexityBot"))

    def test_grouped_agents_share_rules(self):
        r = citable.Robots("User-agent: GPTBot\nUser-agent: CCBot\nDisallow: /\n")
        self.assertFalse(r.allowed("GPTBot"))
        self.assertFalse(r.allowed("CCBot"))
        self.assertTrue(r.allowed("OAI-SearchBot"))

    def test_exact_token_not_substring(self):
        # A rule for Applebot must not capture Applebot-Extended (and vice versa).
        r = citable.Robots("User-agent: Applebot-Extended\nDisallow: /\n")
        self.assertTrue(r.allowed("Applebot"))
        self.assertFalse(r.allowed("Applebot-Extended"))

    def test_longest_match_and_allow_tie(self):
        r = citable.Robots("User-agent: *\nDisallow: /docs/\nAllow: /docs/public/\n")
        self.assertFalse(r.allowed("X", "/docs/private"))
        self.assertTrue(r.allowed("X", "/docs/public/page"))
        r2 = citable.Robots("User-agent: *\nDisallow: /a\nAllow: /a\n")
        self.assertTrue(r2.allowed("X", "/a"))

    def test_wildcards(self):
        r = citable.Robots("User-agent: *\nDisallow: /*.pdf$\n")
        self.assertFalse(r.allowed("X", "/files/report.pdf"))
        self.assertTrue(r.allowed("X", "/files/report.pdf?x=1"))

    def test_empty_disallow_allows_all(self):
        r = citable.Robots("User-agent: *\nDisallow:\n")
        self.assertTrue(r.allowed("X", "/"))

    def test_missing_robots_allows(self):
        self.assertTrue(citable.Robots(None).allowed("GPTBot"))

    def test_other_records_do_not_split_groups(self):
        # Crawl-delay between two user-agent lines must not start a new group (#3).
        r = citable.Robots("User-agent: OAI-SearchBot\nCrawl-delay: 5\nUser-agent: PerplexityBot\nDisallow: /\n")
        self.assertFalse(r.allowed("OAI-SearchBot"))
        self.assertFalse(r.allowed("PerplexityBot"))
        r2 = citable.Robots("User-agent: GPTBot\nCrawl-delay: 10\nDisallow: /\n\nUser-agent: *\nAllow: /\n")
        self.assertFalse(r2.allowed("GPTBot"))
        self.assertTrue(r2.allowed("ClaudeBot"))

    def test_byte_order_mark(self):
        # A UTF-8 BOM before the first User-agent line must not drop that group (#5).
        r = citable.Robots("\ufeffUser-agent: OAI-SearchBot\nDisallow: /\n")
        self.assertFalse(r.allowed("OAI-SearchBot"))
        self.assertTrue(r.allowed("PerplexityBot"))

    def test_sitemap_and_comments(self):
        r = citable.Robots("# hi\nUser-agent: * # all\nDisallow: /x # private\nSitemap: https://e.com/s.xml\n")
        self.assertEqual(r.sitemaps, ["https://e.com/s.xml"])
        self.assertFalse(r.allowed("X", "/x"))


class ParserTests(unittest.TestCase):
    def test_extracts_structure(self):
        html = ("<html lang=en><head><title>T | B</title><meta name=description content=d>"
                "<script type='application/ld+json'>{\"@type\":\"Organization\",\"name\":\"B\"}</script>"
                "<script>var x='<p>not text</p>'</script></head><body><h1>Hello</h1><p>One two three"
                "<h2>Next?</h2><p>Para</p><img src=a><img src=b alt=''></body></html>")
        p = citable.parse_page("/", html)
        self.assertEqual(p.title, "T | B")
        self.assertEqual(p.lang, "en")
        self.assertEqual([h for h in p.headings], [(1, "Hello"), (2, "Next?")])
        self.assertIn(("p", "One two three"), p.blocks)
        self.assertNotIn("not text", p.text)
        self.assertIn("organization", p.types)
        self.assertEqual(p.images_no_alt, 1)

    def test_invalid_jsonld_counted(self):
        p = citable.parse_page("/", "<script type='application/ld+json'>{bad json</script>")
        self.assertEqual(p.jsonld_errors, 1)

    def test_self_closing_skip_tags_do_not_hide_content(self):
        # A self-closing <svg/> has no end tag, so it must not swallow the rest of the page (#6).
        body = "<p>%s</p>" % ("word " * 200)

        def words(tag):
            return len(citable.parse_page("/", "<div id=root>%s%s</div>" % (tag, body)).text.split())

        self.assertEqual(words(""), 200)
        for tag in ("<svg class='logo' />", "<iframe src=a />", "<script src=a.js />",
                    "<script type='application/ld+json' />", "<svg><svg/></svg>"):
            with self.subTest(tag=tag):
                self.assertEqual(words(tag), 200)


class CrawlerRegistryTests(unittest.TestCase):
    def findings(self, token):
        src = citable.Source()
        src.robots = citable.Robots("User-agent: %s\nDisallow: /\n" % token)
        return {f.id: f.detail for f in citable.run_rules(src)[0]}

    def test_search_and_user_agents_raise_blocked_finding(self):
        for token in ("Amzn-SearchBot", "Amzn-User", "Meta-WebIndexer", "MistralAI-Index"):
            with self.subTest(token=token):
                found = self.findings(token)
                self.assertIn(token, found.get("ACC001", ""))
                self.assertNotIn("ACC003", found)

    def test_training_agents_are_info_only(self):
        for token in ("Amazonbot", "MistralAI-Training"):
            with self.subTest(token=token):
                found = self.findings(token)
                self.assertIn(token, found.get("ACC003", ""))
                self.assertNotIn("ACC001", found)


class FixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bad, _ = citable.audit(os.path.join(FIX, "bad-site"))
        cls.good, _ = citable.audit(os.path.join(FIX, "good-site"), base_url="https://northwind.example")

    def test_bad_site_is_gated(self):
        s = self.bad["summary"]
        self.assertLessEqual(s["score"], citable.GATE_CAP)
        self.assertEqual(s["grade"], "F")
        self.assertIn("ACC001", s["capped_by"])
        self.assertIn("ACC004", s["capped_by"])

    def test_bad_site_findings(self):
        expected = {"ACC001", "ACC003", "ACC004", "ACC005", "ACC007", "ENT001", "STR003", "CON002",
                    "STR001", "STR002", "ENT006", "ENT007"}
        self.assertTrue(expected <= ids(self.bad), expected - ids(self.bad))

    def test_blocked_bots_reported(self):
        blocked = {b["token"] for b in self.bad["bots"] if not b["allowed"]}
        self.assertEqual(blocked, {"OAI-SearchBot", "PerplexityBot", "GPTBot"})

    def test_good_site_scores_high(self):
        self.assertGreaterEqual(self.good["summary"]["score"], 90)
        self.assertIsNone(self.good["summary"]["capped_by"])
        self.assertEqual(self.good["brand"], "Northwind Solar")

    def test_training_block_is_info_only(self):
        f = [x for x in self.good["findings"] if x["id"] == "ACC003"]
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["severity"], "info")

    def test_good_site_has_no_scored_findings(self):
        scored = [f["id"] for f in self.good["findings"] if f["severity"] != "info"]
        self.assertEqual(scored, [])


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True)

    def test_json_output(self):
        r = self.run_cli("audit", os.path.join(FIX, "good-site"), "--format", "json")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data["tool"], "citable")

    def test_fail_under(self):
        r = self.run_cli(os.path.join(FIX, "bad-site"), "--fail-under", "70")
        self.assertEqual(r.returncode, 1)
        self.assertIn("citable score", r.stderr)

    def test_llms(self):
        r = self.run_cli("llms", os.path.join(FIX, "good-site"), "--base-url", "https://northwind.example")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("# Northwind Solar"))
        self.assertIn("](https://northwind.example/blog/solar-payback/)", r.stdout)

    def test_markdown(self):
        r = self.run_cli("audit", os.path.join(FIX, "bad-site"), "--format", "md")
        self.assertIn("**Score:", r.stdout)
        self.assertIn("| OAI-SearchBot | OpenAI | search | **blocked** |", r.stdout)

    def test_bots(self):
        r = self.run_cli("bots")
        self.assertIn("Claude-SearchBot", r.stdout)


class UrlKeyTests(unittest.TestCase):
    def test_homepage_spellings_match(self):
        keys = {citable._url_key(u) for u in (
            "https://example.com", "https://example.com/", "https://example.com/index.html",
            "http://example.com/", "https://WWW.Example.com/#top", "https://example.com:443/",
            "https://example.com/index.php",
        )}
        self.assertEqual(len(keys), 1, keys)

    def test_distinct_pages_stay_distinct(self):
        self.assertNotEqual(citable._url_key("https://example.com/"), citable._url_key("https://example.com/about"))
        self.assertNotEqual(citable._url_key("https://example.com/?page=2"), citable._url_key("https://example.com/"))
        self.assertNotEqual(citable._url_key("https://example.com:8080/"), citable._url_key("https://example.com/"))
        self.assertEqual(citable._url_key("https://example.com/about/"), citable._url_key("https://example.com/about"))

    def test_same_site(self):
        self.assertTrue(citable._same_site("https://www.example.com/x", "example.com"))
        self.assertTrue(citable._same_site("http://example.com/x", "example.com"))
        self.assertFalse(citable._same_site("https://other.com/x", "example.com"))
        self.assertFalse(citable._same_site("mailto:hi@example.com", "example.com"))


class LiveCrawlTests(unittest.TestCase):
    """Crawls the good fixture over HTTP to check every page is scanned exactly once."""

    @classmethod
    def setUpClass(cls):
        import http.server
        import shutil
        import tempfile
        import threading

        os.environ["no_proxy"] = os.environ["NO_PROXY"] = "127.0.0.1,localhost"
        cls.tmp = tempfile.mkdtemp()
        shutil.copytree(os.path.join(FIX, "good-site"), cls.tmp, dirs_exist_ok=True)

        root = cls.tmp

        class Handler(http.server.SimpleHTTPRequestHandler):
            def __init__(self, *a, **kw):
                super().__init__(*a, directory=root, **kw)

            def do_GET(self):
                if self.path == "/start":  # a redirect to the homepage
                    self.send_response(301)
                    self.send_header("Location", "/")
                    self.end_headers()
                    return
                super().do_GET()

            def log_message(self, *a):
                pass

        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = "http://127.0.0.1:%d" % cls.server.server_address[1]
        sitemap = os.path.join(cls.tmp, "sitemap.xml")
        with open(sitemap, encoding="utf-8") as fh:
            text = fh.read().replace("https://northwind.example", cls.base)
        with open(sitemap, "w", encoding="utf-8") as fh:
            fh.write(text)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        import shutil

        cls.server.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def check(self, start):
        result, _ = citable.audit(start, max_pages=25)
        urls = [p["url"] for p in result["pages"]]
        self.assertEqual(result["pages_scanned"], 3, urls)
        self.assertEqual(len({citable._url_key(u) for u in urls}), 3, urls)
        self.assertNotIn("STR008", {f["id"] for f in result["findings"]})

    def test_start_without_trailing_slash(self):
        self.check(self.base)

    def test_start_with_trailing_slash(self):
        self.check(self.base + "/")

    def test_start_with_index_file(self):
        self.check(self.base + "/index.html")

    def test_start_through_redirect(self):
        self.check(self.base + "/start")


if __name__ == "__main__":
    unittest.main()
