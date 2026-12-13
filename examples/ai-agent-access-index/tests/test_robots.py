import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_access import robots as rb  # noqa: E402
from ai_access.fingerprints import classify_response, detect_vendors  # noqa: E402

SAMPLE = """
# comment
User-agent: *
Disallow: /cart
Allow: /

User-agent: GPTBot
User-agent: CCBot
Disallow: /

User-agent: ClaudeBot
Disallow: /search
Allow: /search/help$

User-agent: Google-Extended
Disallow: /
Allow: /public/

User-agent: PerplexityBot
Disallow:

Sitemap: https://example.com/sitemap.xml
Content-Signal: search=yes, ai-train=no
"""


class RobotsTest(unittest.TestCase):
    def setUp(self):
        self.r = rb.parse(SAMPLE)

    def test_named_full_block(self):
        self.assertEqual(self.r.status("GPTBot")["state"], "blocked")
        self.assertEqual(self.r.status("ccbot")["state"], "blocked")  # case-insensitive, shared group

    def test_partial(self):
        s = self.r.status("ClaudeBot")
        self.assertEqual((s["state"], s["source"]), ("partial", "named"))
        self.assertFalse(self.r.can_fetch("ClaudeBot", "/search?q=x"))
        self.assertTrue(self.r.can_fetch("ClaudeBot", "/search/help"))

    def test_root_blocked_with_allow_exception(self):
        self.assertEqual(self.r.status("Google-Extended")["state"], "blocked")
        self.assertTrue(self.r.can_fetch("Google-Extended", "/public/page"))

    def test_empty_disallow_allows(self):
        self.assertEqual(self.r.status("PerplexityBot")["state"], "allowed")

    def test_wildcard_fallback(self):
        s = self.r.status("Claude-User")
        self.assertEqual((s["state"], s["source"]), ("allowed", "wildcard"))

    def test_no_robots(self):
        self.assertEqual(rb.parse("").status("GPTBot"), {"state": "allowed", "source": "none", "rules": 0})

    def test_wildcards_and_anchor(self):
        rules = [("disallow", "/*.pdf$"), ("allow", "/")]
        self.assertFalse(rb.is_allowed(rules, "/files/a.pdf"))
        self.assertTrue(rb.is_allowed(rules, "/files/a.pdf?x=1"))

    def test_sitemaps_and_signals(self):
        self.assertEqual(self.r.sitemaps, ["https://example.com/sitemap.xml"])
        self.assertEqual(self.r.content_signals, ["search=yes, ai-train=no"])

    def test_group_split_after_rules(self):
        r = rb.parse("User-agent: a\nDisallow: /\nUser-agent: b\nDisallow: /x\n")
        self.assertEqual(r.status("a")["state"], "blocked")
        self.assertEqual(r.status("b")["state"], "partial")


class FingerprintTest(unittest.TestCase):
    def test_cloudflare_challenge(self):
        v = detect_vendors({"Server": "cloudflare", "cf-mitigated": "challenge"}, ["__cf_bm"], "<title>Just a moment...</title>")
        self.assertIn("Cloudflare", v["bot"])
        self.assertEqual(classify_response(403, "<title>Just a moment...</title>", 5), "challenge")

    def test_akamai_cookie(self):
        v = detect_vendors({"Server": "AkamaiGHost"}, ["_abck", "bm_sz"], "")
        self.assertEqual(v["bot"], ["Akamai"])

    def test_edge_only(self):
        v = detect_vendors({"x-amz-cf-id": "abc"}, [], "<html>hello</html>")
        self.assertEqual((v["edge"], v["bot"]), (["AWS"], []))

    def test_outcomes(self):
        self.assertEqual(classify_response(200, "<p>x</p>", 500), "ok")
        self.assertEqual(classify_response(403, "denied", 3), "blocked")
        self.assertEqual(classify_response(None, "", 0, "Timeout"), "error")
        self.assertEqual(classify_response(200, "<div id=root></div>", 3), "empty")
        # a large real page that embeds a vendor script is not a challenge
        self.assertEqual(classify_response(200, "<script src='https://js.datadome.co/tags.js'></script>" + "<p>word</p>" * 10, 900), "ok")


if __name__ == "__main__":
    unittest.main()
