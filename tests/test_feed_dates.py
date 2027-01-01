"""Regression tests for article publication dates used by the news-board intake."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import fetch_feeds
import fetch_vendor_news


class PublicationDateParsingTests(unittest.TestCase):
    def test_openai_date_before_heading(self):
        raw = """
        <div data-article-hero-copy-region="meta"><p>March 5, 2026</p></div>
        <h1>Introducing GPT-5.4</h1>
        """
        self.assertEqual(fetch_feeds.publication_date_from_html(raw), "2026-03-05")

    def test_anthropic_date_after_heading(self):
        raw = """
        <h1>Improving safeguards</h1><div class="body-3 agate">Aug 7, 2026</div>
        """
        self.assertEqual(fetch_feeds.publication_date_from_html(raw), "2026-08-07")

    def test_structured_publication_date_beats_nearby_date(self):
        raw = """
        <meta property="article:published_time" content="2026-07-31T09:15:00Z">
        <p>March 5, 2026</p><h1>Example</h1>
        """
        self.assertEqual(fetch_feeds.publication_date_from_html(raw), "2026-07-31")

    def test_month_name_url_date(self):
        url = "https://simonwillison.net/2026/Aug/7/openai-timeline/"
        self.assertEqual(fetch_feeds.publication_date_from_url(url), "2026-08-07")


class VendorFreshnessTests(unittest.TestCase):
    def test_sitemap_lastmod_does_not_become_publication_date(self):
        now = datetime.now(timezone.utc)
        current = (now - timedelta(days=1)).date()
        old = (now - timedelta(days=120)).date()
        sitemap_date = now.isoformat().replace("+00:00", "Z")
        current_human = current.strftime("%B %d, %Y").replace(" 0", " ")
        old_human = old.strftime("%B %d, %Y").replace(" 0", " ")
        old_url = "https://openai.com/index/old-post/"
        current_url = "https://openai.com/index/current-post/"
        sitemap = f"""
        <urlset>
          <url><loc>{old_url}</loc><lastmod>{sitemap_date}</lastmod></url>
          <url><loc>{current_url}</loc><lastmod>{sitemap_date}</lastmod></url>
        </urlset>
        """
        pages = {
            old_url: f"<title>Old post</title><p>{old_human}</p><h1>Old post</h1>",
            current_url: (f"<title>Current post</title><p>{current_human}</p>"
                          "<h1>Current post</h1>"),
        }

        with tempfile.TemporaryDirectory() as tmp:
            feed = Path(tmp, "feed_items.json")
            cache = Path(tmp, "vendor_titles.json")
            feed.write_text('{"items": []}', encoding="utf-8")

            def fake_get(url, timeout=25):
                return sitemap if url.endswith("sitemap.xml") else pages[url]

            patches = (
                mock.patch.object(fetch_vendor_news, "FEED", str(feed)),
                mock.patch.object(fetch_vendor_news, "TITLES", str(cache)),
                mock.patch.object(
                    fetch_vendor_news, "SITEMAPS",
                    [("OpenAI", "https://example.test/sitemap.xml", "/index/")]),
                mock.patch.object(fetch_vendor_news, "get", side_effect=fake_get),
                mock.patch.object(fetch_vendor_news.time, "sleep"),
                mock.patch.object(sys, "argv", ["fetch_vendor_news.py"]),
            )
            with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
                fetch_vendor_news.main()

            items = json.loads(feed.read_text(encoding="utf-8"))["items"]
            self.assertEqual([item["headline"] for item in items], ["Current post"])
            self.assertEqual(items[0]["date"], current.isoformat())
            self.assertNotEqual(items[0]["date"], now.date().isoformat())

            cached = json.loads(cache.read_text(encoding="utf-8"))
            self.assertIn("publication dates", cached["_purpose"])
            self.assertEqual(cached[old_url]["published"], old.isoformat())

    def test_vendor_canonical_deduplication(self):
        existing_url = "https://openai.com/index/current-post/?utm_source=feed"
        sitemap_url = "https://openai.com/index/current-post/"
        now = datetime.now(timezone.utc)
        current = (now - timedelta(days=1)).date()
        sitemap_date = now.isoformat().replace("+00:00", "Z")
        current_human = current.strftime("%B %d, %Y").replace(" 0", " ")
        sitemap = f"""
        <urlset>
          <url><loc>{sitemap_url}</loc><lastmod>{sitemap_date}</lastmod></url>
        </urlset>
        """
        page = f"<title>Current post</title><p>{current_human}</p><h1>Current post</h1>"

        with tempfile.TemporaryDirectory() as tmp:
            feed = Path(tmp, "feed_items.json")
            cache = Path(tmp, "vendor_titles.json")
            feed.write_text(json.dumps({
                "items": [{
                    "headline": "Existing",
                    "sources": [{"url": existing_url}],
                }]
            }), encoding="utf-8")

            def fake_get(url, timeout=25):
                return sitemap if url.endswith("sitemap.xml") else page

            patches = (
                mock.patch.object(fetch_vendor_news, "FEED", str(feed)),
                mock.patch.object(fetch_vendor_news, "TITLES", str(cache)),
                mock.patch.object(
                    fetch_vendor_news, "SITEMAPS",
                    [("OpenAI", "https://example.test/sitemap.xml", "/index/")]),
                mock.patch.object(fetch_vendor_news, "get", side_effect=fake_get),
                mock.patch.object(fetch_vendor_news.time, "sleep"),
                mock.patch.object(sys, "argv", ["fetch_vendor_news.py"]),
            )
            with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5]:
                fetch_vendor_news.main()

            items = json.loads(feed.read_text(encoding="utf-8"))["items"]
            self.assertEqual(len(items), 1)


class FeedDeduplicationTests(unittest.TestCase):
    def test_cross_feed_canonical_deduplication(self):
        feed_xml_1 = """<?xml version="1.0"?>
        <rss version="2.0"><channel>
          <item>
            <title>Direct Story</title>
            <link>https://techcrunch.com/2026/08/17/example-story/</link>
            <pubDate>Mon, 17 Aug 2026 12:00:00 +0000</pubDate>
          </item>
        </channel></rss>"""
        feed_xml_2 = """<?xml version="1.0"?>
        <rss version="2.0"><channel>
          <item>
            <title>Aggregated Story</title>
            <link>https://techcrunch.com/2026/08/17/example-story/?utm_source=hn</link>
            <pubDate>Mon, 17 Aug 2026 13:00:00 +0000</pubDate>
          </item>
        </channel></rss>"""

        with tempfile.TemporaryDirectory() as tmp:
            feed_path = Path(tmp, "feed_items.json")

            def fake_urlopen(req, timeout=20):
                url = req.full_url if hasattr(req, "full_url") else req
                content = feed_xml_1 if "feed1" in url else feed_xml_2
                m = mock.MagicMock()
                m.read.return_value = content.encode("utf-8")
                return m

            patches = (
                mock.patch.object(fetch_feeds, "OUT", str(feed_path)),
                mock.patch.object(fetch_feeds, "FEEDS", [
                    ("https://example.test/feed1.xml", False),
                    ("https://example.test/feed2.xml", False),
                ]),
                mock.patch.object(fetch_feeds.urllib.request, "urlopen", side_effect=fake_urlopen),
            )
            # Keep these fixed-date feed fixtures inside the intake window.
            with patches[0], patches[1], patches[2], \
                 mock.patch.object(fetch_feeds, "datetime", wraps=datetime) as clock:
                clock.now.return_value = datetime(2026, 8, 18, tzinfo=timezone.utc)
                fetch_feeds.main()

            items = json.loads(feed_path.read_text(encoding="utf-8"))["items"]
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["headline"], "Direct Story")


class HnrssDateGuardTests(unittest.TestCase):
    NOW = datetime(2027, 1, 1, 18, 0, tzinfo=timezone.utc)
    FEED_DATE = "Fri, 01 Jan 2027 12:00:00 +0000"
    HNRSS_URL = "https://hnrss.org/newest?q=AI&points=150"

    def _run_feed(self, feed_url, rss_items, page_behaviour, *, now=None):
        body = "".join(
            f"<item><title>{title}</title><link>{link}</link><pubDate>{pub}</pubDate></item>"
            for title, link, pub in rss_items
        )
        rss = f'<?xml version="1.0"?><rss version="2.0"><channel>{body}</channel></rss>'.encode("utf-8")

        def fake_urlopen(req, timeout=20):
            m = mock.MagicMock()
            m.read.return_value = rss
            return m

        stdout = io.StringIO()
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            feed_path = Path(tmp, "feed_items.json")
            with mock.patch.object(fetch_feeds, "OUT", str(feed_path)), \
                    mock.patch.object(fetch_feeds, "FEEDS", [(feed_url, False)]), \
                    mock.patch.object(fetch_feeds.urllib.request, "urlopen", side_effect=fake_urlopen), \
                    mock.patch.object(fetch_feeds, "publication_date_of_url", side_effect=page_behaviour), \
                    mock.patch.object(fetch_feeds, "datetime", wraps=datetime) as clock, \
                    contextlib.redirect_stdout(stdout), \
                    contextlib.redirect_stderr(stderr):
                clock.now.return_value = self.NOW if now is None else now
                fetch_feeds.main()
            items = json.loads(feed_path.read_text(encoding="utf-8"))["items"]
        return items, stdout.getvalue(), stderr.getvalue()

    def test_publication_date_from_title_bounds(self):
        self.assertEqual(fetch_feeds.publication_date_from_title("Classic AI Paper (2024)", self.NOW), "2024-12-31T23:59:59Z")
        self.assertEqual(fetch_feeds.publication_date_from_title("Old note (2024)   ", self.NOW), "2024-12-31T23:59:59Z")
        self.assertEqual(fetch_feeds.publication_date_from_title("Recent note (2026)", self.NOW), "2026-12-31T23:59:59Z")
        self.assertEqual(fetch_feeds.publication_date_from_title("Current year (2027)", self.NOW), "")
        self.assertEqual(fetch_feeds.publication_date_from_title("Future year (2099)", self.NOW), "")
        self.assertEqual(fetch_feeds.publication_date_from_title("Before range (1899)", self.NOW), "")
        self.assertEqual(fetch_feeds.publication_date_from_title("The 2024 benchmark update", self.NOW), "")
        self.assertEqual(fetch_feeds.publication_date_from_title("Report (2024) revisited", self.NOW), "")
        self.assertEqual(fetch_feeds.publication_date_from_title("", self.NOW), "")

    def test_url_date_uses_path_only_and_handles_malformed_urls(self):
        self.assertEqual(fetch_feeds.publication_date_from_url("https://example.test/2026/12/31?utm=1"), "2026-12-31")
        self.assertEqual(fetch_feeds.publication_date_from_url("https://example.test/2026/12/31#top"), "2026-12-31")
        self.assertEqual(fetch_feeds.publication_date_from_url("https://example.test/2026/12/31/story/"), "2026-12-31")
        self.assertEqual(fetch_feeds.publication_date_from_url("https://example.test/article?ref=/2026/12/31"), "")
        self.assertEqual(fetch_feeds.publication_date_from_url("https://example.test/article#/2026/12/31"), "")
        self.assertEqual(fetch_feeds.publication_date_from_url("https://[oops/2026/12/31"), "")
        self.assertEqual(fetch_feeds.publication_date_from_url("https://example.test:bad/2026/12/31"), "")

        def page_403(url):
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)

        items, _, _ = self._run_feed(
            self.HNRSS_URL,
            [
                ("Path Date With Query", "https://example.test/2026/12/31?utm=1", self.FEED_DATE),
                ("Path Date With Fragment", "https://example.test/2026/12/31#top", self.FEED_DATE),
                ("Path Date With Slash", "https://example.test/2026/12/31/story/", self.FEED_DATE),
                ("Query Only Date", "https://example.test/article?ref=/2026/12/31", self.FEED_DATE),
                ("Fragment Only Date", "https://example.test/article#/2026/12/31", self.FEED_DATE),
            ],
            page_403,
        )
        self.assertEqual(
            [it["headline"] for it in items],
            ["Path Date With Query", "Path Date With Fragment", "Path Date With Slash"],
        )
        for it in items:
            self.assertEqual(it["date"], "2026-12-31")

    def test_title_year_end_of_year_cutoff_boundaries(self):
        def page_timeout(_url):
            raise TimeoutError("timed out")

        # Default 30-day class: still eligible at 2027-01-30T18:00:00Z, dropped at 2027-01-31T00:00:00Z.
        jan30_feed = "Sat, 30 Jan 2027 12:00:00 +0000"
        items_kept, _, _ = self._run_feed(
            self.HNRSS_URL,
            [("Late December AI Note (2026)", "https://example.test/note", jan30_feed)],
            page_timeout,
            now=datetime(2027, 1, 30, 18, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(len(items_kept), 1)
        self.assertEqual(items_kept[0]["date"], jan30_feed[:16])

        jan31_feed = "Sun, 31 Jan 2027 00:00:00 +0000"
        items_dropped, _, stderr_dropped = self._run_feed(
            self.HNRSS_URL,
            [("Late December AI Note (2026)", "https://example.test/note", jan31_feed)],
            page_timeout,
            now=datetime(2027, 1, 31, 0, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(items_dropped, [])
        self.assertIn("dropped old HN item by title year (2026)", stderr_dropped)

        # Longer source class (independent, 120 days): eligible on 2027-04-30T18:00Z, dropped on 2027-05-01T00:00Z.
        apr30_feed = "Fri, 30 Apr 2027 12:00:00 +0000"
        indep_kept, _, _ = self._run_feed(
            self.HNRSS_URL,
            [("Research Essay (2026)", "https://bair.berkeley.edu/blog/essay/", apr30_feed)],
            page_timeout,
            now=datetime(2027, 4, 30, 18, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(len(indep_kept), 1)
        self.assertEqual(indep_kept[0]["date"], apr30_feed[:16])

        may01_feed = "Sat, 01 May 2027 00:00:00 +0000"
        indep_dropped, _, _ = self._run_feed(
            self.HNRSS_URL,
            [("Research Essay (2026)", "https://bair.berkeley.edu/blog/essay/", may01_feed)],
            page_timeout,
            now=datetime(2027, 5, 1, 0, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(indep_dropped, [])

    def test_hnrss_trailing_old_year_dropped_on_403_and_non_403(self):
        def page_403(url):
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)

        def page_timeout(url):
            raise TimeoutError("timed out")

        for label, behaviour in (("http-403", page_403), ("timeout", page_timeout), ("blank-html", lambda _u: "")):
            with self.subTest(case=label):
                items, _, stderr = self._run_feed(
                    self.HNRSS_URL,
                    [("Resurfaced LLM Essay (2024)", "https://example.test/essay", self.FEED_DATE)],
                    behaviour,
                )
                self.assertEqual(items, [])
                self.assertIn("dropped old HN item by title year (2024)", stderr)

    def test_hnrss_recent_2026_and_current_or_future_years_keep_feed_date(self):
        def page_timeout(_url):
            raise TimeoutError("timed out")

        items, _, _ = self._run_feed(
            self.HNRSS_URL,
            [
                ("Late December AI Note (2026)", "https://example.test/recent-2026", self.FEED_DATE),
                ("New Year AI Launch (2027)", "https://example.test/current-2027", self.FEED_DATE),
                ("Long Horizon AI Spec (2099)", "https://example.test/future-2099", self.FEED_DATE),
            ],
            page_timeout,
        )
        self.assertEqual(
            [it["headline"] for it in items],
            [
                "Late December AI Note (2026)",
                "New Year AI Launch (2027)",
                "Long Horizon AI Spec (2099)",
            ],
        )
        for it in items:
            self.assertEqual(it["date"], self.FEED_DATE[:16])
            self.assertNotEqual(it["date"], "2026-12-31")

    def test_hnrss_http_403_drops_without_url_date_and_uses_url_date_when_present(self):
        def page_403(url):
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)

        items, stdout, stderr = self._run_feed(
            self.HNRSS_URL,
            [
                ("Paywalled AI Story Without Date", "https://example.test/articles/opaque-slug", self.FEED_DATE),
                ("Fresh Dated AI Story", "https://example.test/2026/12/31/fresh-story/", self.FEED_DATE),
                ("Old Dated AI Story", "https://example.test/2024/05/01/old-story/", self.FEED_DATE),
            ],
            page_403,
        )
        self.assertEqual([it["headline"] for it in items], ["Fresh Dated AI Story"])
        self.assertEqual(items[0]["date"], "2026-12-31")
        self.assertIn("dropped HN item after HTTP 403 with no URL date", stderr)
        self.assertIn("1 HN items dropped on HTTP 403 without date", stdout)

    def test_non_hnrss_feed_is_unchanged(self):
        def fail_if_called(url):
            raise AssertionError(f"should not fetch page for non-hnrss feed: {url}")

        for feed_url in (
            "https://techcrunch.com/category/artificial-intelligence/feed/",
            "https://example.test/feed.xml?source=hnrss.org",
        ):
            with self.subTest(feed=feed_url):
                items, _, _ = self._run_feed(
                    feed_url,
                    [("Retrospective on AI Chips (2024)", "https://techcrunch.com/retro-chips/", self.FEED_DATE)],
                    fail_if_called,
                )
                self.assertEqual(len(items), 1)
                self.assertEqual(items[0]["headline"], "Retrospective on AI Chips (2024)")
                self.assertEqual(items[0]["date"], self.FEED_DATE[:16])


if __name__ == "__main__":
    unittest.main()
