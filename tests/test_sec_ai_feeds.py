"""Offline tests for the cybersecurity feeds, HN 150 threshold, host matching and Atom parsing."""

import contextlib
import io
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import article_evidence
import board_checks
import fetch_feeds
from url_identity import canonical_url

ROOT = Path(__file__).resolve().parent.parent


class ConfiguredFeedsTests(unittest.TestCase):
    def test_security_feeds_and_hnrss_150_are_configured_and_register_is_held_out(self):
        feeds = dict(fetch_feeds.FEEDS)
        self.assertIn("https://www.bleepingcomputer.com/feed/", feeds)
        self.assertTrue(feeds["https://www.bleepingcomputer.com/feed/"])
        self.assertIn("https://krebsonsecurity.com/feed/", feeds)
        self.assertTrue(feeds["https://krebsonsecurity.com/feed/"])

        for url in feeds:
            self.assertNotIn("theregister.com", url)
        for dom, _ in fetch_feeds.DOMAIN_TYPE:
            self.assertNotEqual(dom.lower(), "theregister.com")

        hn_feeds = [url for url, _ in fetch_feeds.FEEDS if fetch_feeds.is_hnrss_feed(url)]
        self.assertEqual(
            hn_feeds,
            ["https://hnrss.org/newest?q=AI+OR+LLM+OR+OpenAI+OR+Anthropic&points=150"],
        )
        self.assertFalse(feeds[hn_feeds[0]])
        for url in hn_feeds:
            self.assertNotIn("points=50", url)


class SourceTypeHostnameTests(unittest.TestCase):
    def test_exact_subdomain_uppercase_and_legacy_googleblog_match(self):
        cases = (
            ("https://www.bleepingcomputer.com/news/security/example/", "trade-press", 3),
            ("HTTPS://WWW.BLEEPINGCOMPUTER.COM/news/security/example/", "trade-press", 3),
            ("https://bleepingcomputer.com/feed/", "trade-press", 3),
            ("https://bleepingcomputer.com./feed/", "trade-press", 3),
            ("https://krebsonsecurity.com/2026/12/example/", "trade-press", 3),
            ("https://blog.krebsonsecurity.com/2026/12/example/", "trade-press", 3),
            ("https://www.bleepingcomputer.com/news/openai.com-breach/", "trade-press", 3),
            ("https://ai.googleblog.com/2026/01/post.html", "vendor-own", 5),
        )
        for url, want_type, want_tier in cases:
            with self.subTest(url=url):
                stype = fetch_feeds.source_type(url)
                self.assertEqual(stype, want_type)
                self.assertEqual(fetch_feeds.TYPE_TIER[stype], want_tier)
                if want_type == "trade-press":
                    self.assertEqual(
                        fetch_feeds.MAX_AGE_BY_TYPE.get(stype, fetch_feeds.MAX_AGE_DAYS),
                        30,
                    )

    def test_lookalikes_path_mentions_malformed_and_non_http_urls_stay_other(self):
        negatives = (
            "https://notbleepingcomputer.com/story",
            "https://bleepingcomputer.com.evil.test/story",
            "https://notkrebsonsecurity.com/story",
            "https://krebsonsecurity.com.evil.test/story",
            "https://ai.googleblog.com.evil.test/post",
            "https://example.test/openai.com/story",
            "https://example.test/bleepingcomputer.com/story",
            "https://example.test/story?ref=bleepingcomputer.com&via=openai.com",
            "https://example.test/story#krebsonsecurity.com",
            "https://[oops/bleepingcomputer.com",
            "https://bleepingcomputer.com:bad/story",
            "bleepingcomputer.com/news/story",
            "mailto:editor@bleepingcomputer.com",
            "",
            None,
        )
        for url in negatives:
            with self.subTest(url=url):
                self.assertEqual(fetch_feeds.source_type(url), "other")


class AtomParsingTests(unittest.TestCase):
    NOW = datetime(2027, 1, 1, 19, 0, tzinfo=timezone.utc)

    def test_atom_trims_whitespace_prefers_alternate_and_blocks_self_only_fallback(self):
        atom_xml = b"""<?xml version="1.0" encoding="utf-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <title>Example Atom Feed</title>
          <entry>
            <title>Blank href &amp; updated&#8217;s fallback</title>
            <link rel="self" href="https://example.test/feed.atom"/>
            <link rel="alternate" href="   "/>
            <link rel=" ALTERNATE " href=" https://example.test/2026/12/31/story/?utm_source=feed "/>
            <updated>   </updated>
            <published> 2026-12-30T11:00:00+00:00 </published>
          </entry>
          <entry>
            <title>Self link only item</title>
            <link rel="self" href="https://example.test/feed.atom"/>
            <updated>2026-12-31T20:42:50Z</updated>
          </entry>
          <entry>
            <title>Missing rel and non-self fallback</title>
            <link rel="enclosure" href="https://example.test/report.pdf"/>
            <updated>2026-12-31T10:00:00Z</updated>
            <published>2026-12-01T10:00:00Z</published>
          </entry>
          <entry>
            <title>Default rel link item</title>
            <link href="https://example.test/default-rel"/>
            <published>2026-12-29T08:00:00Z</published>
          </entry>
        </feed>"""

        rows = fetch_feeds.parse(atom_xml)
        self.assertEqual(len(rows), 4)

        title_one, link_one, date_one = rows[0]
        self.assertEqual(title_one, "Blank href & updated\u2019s fallback")
        self.assertEqual(link_one, "https://example.test/2026/12/31/story/?utm_source=feed")
        self.assertEqual(canonical_url(link_one), "https://example.test/2026/12/31/story")
        self.assertEqual(date_one, "2026-12-30T11:00:00+00:00")
        self.assertEqual(
            fetch_feeds.item_date(date_one),
            datetime(2026, 12, 30, 11, 0, tzinfo=timezone.utc),
        )
        self.assertFalse(fetch_feeds.too_old(date_one, self.NOW, "trade-press"))

        # Self-only entry must not point the story at the feed URL.
        title_two, link_two, date_two = rows[1]
        self.assertEqual(title_two, "Self link only item")
        self.assertEqual(link_two, "")
        self.assertEqual(date_two, "2026-12-31T20:42:50Z")

        # Non-self fallback works when no alternate/default link is present; updated beats published.
        title_three, link_three, date_three = rows[2]
        self.assertEqual(title_three, "Missing rel and non-self fallback")
        self.assertEqual(link_three, "https://example.test/report.pdf")
        self.assertEqual(date_three, "2026-12-31T10:00:00Z")

        # Missing rel counts as alternate and falls back to published when updated is absent.
        title_four, link_four, date_four = rows[3]
        self.assertEqual(title_four, "Default rel link item")
        self.assertEqual(link_four, "https://example.test/default-rel")
        self.assertEqual(date_four, "2026-12-29T08:00:00Z")


class SecurityFeedsFilteringTests(unittest.TestCase):
    NOW = datetime(2027, 1, 1, 19, 0, tzinfo=timezone.utc)

    def _run_filtered_feed(self, feed_url, rss_xml):
        def fake_urlopen(_req, timeout=20):
            reply = mock.MagicMock()
            reply.read.return_value = rss_xml
            return reply

        with tempfile.TemporaryDirectory() as tmp:
            feed_path = Path(tmp, "feed_items.json")
            stdout = io.StringIO()
            with mock.patch.object(fetch_feeds, "OUT", str(feed_path)), \
                    mock.patch.object(fetch_feeds, "FEEDS", [(feed_url, True)]), \
                    mock.patch.object(fetch_feeds.urllib.request, "urlopen", side_effect=fake_urlopen), \
                    mock.patch.object(fetch_feeds, "datetime", wraps=datetime) as clock, \
                    contextlib.redirect_stdout(stdout):
                clock.now.return_value = self.NOW
                fetch_feeds.main()
            return json.loads(feed_path.read_text(encoding="utf-8"))["items"]

    def test_bleepingcomputer_filters_ai_positive_and_negative_headlines(self):
        rss_xml = b"""<?xml version="1.0" encoding="utf-8"?>
        <rss version="2.0"><channel>
          <item>
            <title>Virginia declares state of emergency over escalating AI cyberattacks</title>
            <link>https://www.bleepingcomputer.com/news/security/virginia-ai-cyberattacks/</link>
            <pubDate>Thu, 31 Dec 2026 15:56:54 -0500</pubDate>
          </item>
          <item>
            <title>Anthropic confirms failed cyberattacks amid Google AI breach</title>
            <link>https://www.bleepingcomputer.com/news/security/anthropic-google-ai-breach/</link>
            <pubDate>Thu, 31 Dec 2026 11:14:11 -0500</pubDate>
          </item>
          <item>
            <title>New Vim flaw allows Linux, macOS command execution when opening files</title>
            <link>https://www.bleepingcomputer.com/news/security/vim-flaw/</link>
            <pubDate>Thu, 31 Dec 2026 03:15:23 -0500</pubDate>
          </item>
          <item>
            <title>Vail Resorts data breach exposed personal info of 8.9 million guests</title>
            <link>https://www.bleepingcomputer.com/news/security/vail-resorts-breach/</link>
            <pubDate>Thu, 31 Dec 2026 10:49:47 -0500</pubDate>
          </item>
        </channel></rss>"""

        items = self._run_filtered_feed("https://www.bleepingcomputer.com/feed/", rss_xml)
        self.assertEqual(
            [item["headline"] for item in items],
            [
                "Anthropic confirms failed cyberattacks amid Google AI breach",
                "Virginia declares state of emergency over escalating AI cyberattacks",
            ],
        )
        self.assertEqual(items[0]["entity"], "Anthropic")
        for item in items:
            self.assertEqual(item["sources"][0]["name"], "bleepingcomputer.com")
            self.assertEqual(item["sources"][0]["source_type"], "trade-press")
            self.assertEqual(item["sources"][0]["source_tier"], 3)

    def test_krebsonsecurity_filters_ai_positive_and_negative_headlines(self):
        rss_xml = b"""<?xml version="1.0" encoding="utf-8"?>
        <rss version="2.0"><channel>
          <item>
            <title>AI Attack Tools are Making Margin Calls on Tech Debt</title>
            <link>https://krebsonsecurity.com/2026/12/ai-attack-tools-are-making-margin-calls-on-tech-debt/</link>
            <pubDate>Wed, 16 Dec 2026 03:00:29 +0000</pubDate>
          </item>
          <item>
            <title>Happy 17th Birthday to KrebsOnSecurity.com</title>
            <link>https://krebsonsecurity.com/2026/12/happy-17th-birthday-to-krebsonsecurity-com/</link>
            <pubDate>Tue, 29 Dec 2026 23:17:21 +0000</pubDate>
          </item>
          <item>
            <title>Microsoft Patches 1,300+ Flaws, Warns of Exchange Zero-Day</title>
            <link>https://krebsonsecurity.com/2026/12/microsoft-patches-1300-flaws/</link>
            <pubDate>Wed, 09 Dec 2026 00:42:14 +0000</pubDate>
          </item>
        </channel></rss>"""

        items = self._run_filtered_feed("https://krebsonsecurity.com/feed/", rss_xml)
        self.assertEqual(
            [item["headline"] for item in items],
            ["AI Attack Tools are Making Margin Calls on Tech Debt"],
        )
        self.assertEqual(items[0]["sources"][0]["name"], "krebsonsecurity.com")
        self.assertEqual(items[0]["sources"][0]["source_type"], "trade-press")
        self.assertEqual(items[0]["sources"][0]["source_tier"], 3)


class StakeMapAndBoardChecksTests(unittest.TestCase):
    def test_new_domains_stay_unlisted_in_stake_map_and_pass_board_checks(self):
        stakes = json.loads((ROOT / "stake_map.json").read_text(encoding="utf-8"))
        source_types = json.loads((ROOT / "tier_map.json").read_text(encoding="utf-8"))["source_types"]

        bc_item = {
            "headline": "BleepingComputer AI story",
            "sources": [{
                "name": "bleepingcomputer.com",
                "url": "https://www.bleepingcomputer.com/news/security/example/",
                "source_type": "trade-press",
                "source_tier": 3,
            }],
        }
        krebs_item = {
            "headline": "Krebs AI story",
            "sources": [{
                "name": "krebsonsecurity.com",
                "url": "https://krebsonsecurity.com/2026/12/example/",
                "source_type": "trade-press",
                "source_tier": 3,
            }],
        }

        for item in (bc_item, krebs_item):
            own = article_evidence.source_ownership(item, stakes)
            self.assertIsNone(own["kind"])
            self.assertIsNone(own["owner"])
            self.assertFalse(own["checked"])
            self.assertEqual(
                article_evidence.claim_relative_tier(item, "Anthropic", stakes)[:2],
                (None, "unresolved"),
            )

        self.assertEqual(
            board_checks.validate_board([bc_item, krebs_item], {}, {}, {}, source_types),
            2,
        )

        bad_item = {
            "headline": "Wrong tier Krebs item",
            "sources": [{
                "name": "krebsonsecurity.com",
                "url": "https://krebsonsecurity.com/2026/12/wrong-tier/",
                "source_type": "trade-press",
                "source_tier": 2,
            }],
        }
        with self.assertRaises(board_checks.BoardIntegrityError):
            board_checks.validate_board([bad_item], {}, {}, {}, source_types)


if __name__ == "__main__":
    unittest.main()
