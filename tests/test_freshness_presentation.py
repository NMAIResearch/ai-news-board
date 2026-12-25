"""Ensure daily builds cannot make retained historical material appear current, and a part that was not renewed says so."""
import re
import unittest

import board_page
from page_parts import NODE, build_page, in_browser, place, render_page


class FreshnessPresentationTests(unittest.TestCase):
    def test_each_part_carries_its_own_time_and_never_the_build_or_a_register_date(self):
        line = board_page.looked_at((("news", "2026-09-23 06:00 UTC"), ("rules", "2026-09-22T12:00:00.123+00:00"), ("models", "2026-09-21 07:00 UTC")))
        for expected in ("2026-09-23T06:00:00Z", "2026-09-22T12:00:00Z", "2026-09-21T07:00:00Z"):
            self.assertIn(f'data-ts="{expected}"', line)
        for words in ("news 23 September, 06:00 UTC", "rules 22 September, 12:00 UTC", "models 21 September, 07:00 UTC"):
            self.assertIn(words, re.sub(r"<[^>]*>", "", line).replace("news <", "news "))
        self.assertNotIn("just now", line)
        self.assertNotIn("ago", line)

    def test_the_page_takes_the_times_from_the_right_files(self):
        page = build_page(files={"feed_items.json": {"fetched": "2026-09-23 06:00 UTC", "items": []},
                                 "surveillance_store.json": {"last_run": "2026-09-22T12:00:00.5+00:00"},
                                 "releases.json": {"generated": "2026-09-21 07:00 UTC", "releases": []},
                                 "market.json": {"generated": "2026-09-20T05:00:00+00:00", "indices": {"x": {"label": "X", "value": 1, "asof": "2026-09-19"}}}})
        state = page.split('<p class="state">', 1)[1].split("</p>", 1)[0]
        self.assertEqual(re.findall(r'(\w+) <span data-ts="([^"]*)"', state),
                         [("news", "2026-09-23T06:00:00Z"), ("rules", "2026-09-22T12:00:00Z"), ("models", "2026-09-21T07:00:00Z")])
        self.assertIn('data-ts="2026-09-20T05:00:00Z"', place(page, "more"))

    def test_missing_and_malformed_dates_stay_unavailable(self):
        line = board_page.looked_at((("news", "not a date"), ("rules", None), ("models", "")))
        self.assertEqual(line.count("date unavailable"), 3)
        self.assertNotIn("not a date", line)
        self.assertNotIn("data-ts", line)

    def test_historical_date_is_explicit_and_its_age_is_worked_out_when_read(self):
        notice = board_page.snapshot("Registers", "2026-07-28")
        self.assertIn("historical snapshot", notice)
        self.assertIn('Recorded 28 July 2026<span data-age="2026-07-28"></span>.', notice)
        self.assertIn("Not refreshed by the daily news pipeline", notice)
        self.assertIn("current status is unverified", notice)

    def test_missing_reference_date_does_not_inherit_today(self):
        for date in [None, "", "2026-02-30", '<script>alert(1)</script>']:
            notice = board_page.snapshot("<input>", date)
            self.assertIn("date unavailable", notice)
            self.assertNotIn("data-age=", notice)
            self.assertNotIn("<script>", notice)
            self.assertIn("&lt;input&gt;", notice)

    def test_generated_page_separates_reference_material_from_daily_reading(self):
        page = render_page()
        daily, archive = page.split('id="archive"', 1)
        for words in ("the deflation register", "Upcoming and announced", "Historical gauge readings"):
            self.assertNotIn(words, daily)
            self.assertIn(words, archive)
        self.assertEqual(archive.count("historical snapshot."), 3)
        self.assertNotIn("Live gauges", page)

    @unittest.skipUnless(NODE, "Node.js is required to run the page's scripts")
    def test_a_part_that_was_not_renewed_says_so_in_words(self):
        page = build_page(files={"feed_items.json": {"fetched": "2026-12-20 18:20 UTC", "items": []},
                                 "surveillance_store.json": {"last_run": "2026-12-23T06:00:00.5+00:00"},
                                 "releases.json": {"generated": "2026-12-24 18:21 UTC", "releases": []}})
        said = lambda now: in_browser(page, """return [one('.state').querySelectorAll('.stale').map(x => x.textContent), all('[data-age]').map(x => x.textContent)];""", now=now)
        self.assertEqual(said("2026-12-24T18:30:00Z")[0], [" (not renewed for 4 days)", " (not renewed for over a day)", ""])
        ages = said("2099-01-01T00:00:00Z")[1]          # these dates stand in the real files and are renewed by hand
        self.assertTrue(ages and all(re.fullmatch(r", \d+ days ago", a) for a in ages))
        self.assertEqual(said("2026-12-21T05:00:00Z")[0][0], "")
        head, rest = page.split('<p class="state">', 1)[1].split("</p>", 1)
        self.assertTrue(rest.startswith("<script>boardAges();</script>"))          # before the first paint, so nothing jumps
        self.assertEqual(said("2027-01-24T18:21:00Z")[0], [" (not renewed for 35 days)", " (not renewed for 32 days)", " (not renewed for 31 days)"])


if __name__ == "__main__":
    unittest.main()
