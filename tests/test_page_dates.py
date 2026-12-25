"""Dates on the page stay true after midnight, and every rule record carries its own."""
import datetime as dt
import re
import unittest

import board_page
import build
from page_parts import build_page, item, place, render_page, rules, stored, text


def alert(day, **changes):
    return dict({"alert_schema_version": 2, "id": f"alert_{day}", "url": "https://rules.example/a",
                 "timestamp": f"{day}T18:00:20+00:00", "source": "Example register",
                 "jurisdiction": "Exampleland", "title": f"Notice of {day}", "summary": "Text.",
                 "source_queue_priority": 2, "substantive_priority": 3, "reviewed": False,
                 "is_operator_duty_shift": False, "evaluation_method": "local-model",
                 "model": "example-model"}, **changes)


class DayHeadingTests(unittest.TestCase):
    def test_headings_are_plain_dates_and_name_another_year(self):
        days = [dt.date(2027, 1, 3), dt.date(2027, 1, 2), dt.date(2026, 12, 30), None]
        shown = board_page.by_day([(day, "<li>x</li>") for day in days], dt.date(2027, 1, 3))
        self.assertEqual(re.findall(r"<h3>([^<]*)</h3>", shown), ["3 January", "2 January", "30 December 2026", "Date not stated"])

    def test_a_day_stands_once_and_holds_exactly_its_rows(self):
        items = stored("feed_items.json")["items"]
        page = place(render_page(), "news")
        seen = {}
        for day in page.split('<section class="day"')[1:]:
            seen[text(re.search(r"<h3>.*?</h3>", day).group())] = day.split("</section>", 1)[0].count('<li class="n"')
        want = {}
        for it in items:
            d = build.parse_date(it.get("date", ""))
            name = board_page.day_words(d, year=d.year != dt.datetime.now(dt.timezone.utc).year) if d.year > 1 else "Date not stated"
            want[name] = want.get(name, 0) + 1
        self.assertEqual(seen, want)
        self.assertEqual(sum(seen.values()), len(items))

    def test_no_word_that_is_wrong_after_midnight(self):
        # Words of the page itself; headlines and notices may say them.
        for line in re.findall(r'<h3>[^<]*</h3>|<p class="(?:today|state)">.*?</p>', render_page()):
            self.assertNotRegex(line, r"(?i)\btoday\b(?!\")|yesterday|just now|\bago\b")

    def test_the_line_of_the_day_counts_the_rows_below_it(self):
        page = render_page()
        run = stored("feed_items.json")["fetched"][:10]
        line = text(page.split('<p class="today">', 1)[1].split("</p>", 1)[0])
        day = board_page.day_words(dt.date.fromisoformat(run), year=False)
        news = sum(build.parse_date(it.get("date", "")).date().isoformat() == run for it in stored("feed_items.json")["items"])
        models = sum(r["date"] == run for r in stored("releases.json")["releases"])
        newest = [a for a, _ in build.newest_per_document(stored("data/regulatory_alerts.json"))]
        notices = sum(a["timestamp"][:10] == run for a in newest)
        said = lambda n, one, many: f"{n} {one if n == 1 else many}" if n else f"no {many}"
        self.assertEqual(line.replace(" ,", ","), f"{day}: {said(news, 'news item', 'news items')}, {said(models, 'new model listing', 'new model listings')}, "
                         f"{said(notices, 'notice from a government found', 'notices from governments found')}")

    def test_a_day_without_news_says_so_and_links_nowhere(self):
        page = build_page(files={"feed_items.json": {"fetched": "2026-12-24 18:20 UTC", "items": [item(date="2026-12-20", evidence_method="unassessed", denominator_stated="?")]},
                                 "releases.json": {"generated": "2026-12-24 18:21 UTC", "releases": []}, "regulatory_alerts.json": [alert("2026-12-01")]})
        line = page.split('<p class="today">', 1)[1].split("</p>", 1)[0]
        self.assertEqual(text(line), "24 December: no news items, no new model listings, no notices from governments found")
        self.assertNotIn("<a", line)
        self.assertIn('id="d-2026-12-20"', page)

    def test_two_weeks_stand_open_and_the_rest_is_counted(self):
        dates = ["2026-12-24", "2026-12-11", "2026-12-10", "2025-11-02", ""]
        items = [item(date=d, headline=f"H{i}", evidence_method="unassessed", denominator_stated="?",
                      sources=[{"name": "p", "url": f"https://press.example/{i}", "source_type": "trade-press", "source_tier": 3}]) for i, d in enumerate(dates)]
        news = place(build_page(files={"feed_items.json": {"fetched": "2026-12-24 18:20 UTC", "items": items}}), "news")
        before, after = news.split('<details class="older">', 1)
        self.assertEqual((before.count('<li class="n"'), after.count('<li class="n"')), (2, 3))
        self.assertIn("<summary>3 older items, back to 2 November 2025</summary>", after)


class RadarDateTests(unittest.TestCase):
    def test_a_changed_document_shows_its_newest_record_and_folds_the_older(self):
        shown = rules([alert("2026-11-07"), alert("2026-11-17", substantive_priority=2),
                       alert("2026-10-01", url="https://rules.example/b", evaluation_method="unassessed", substantive_priority=None, model=None)])
        self.assertIn("2 documents, 3 records", shown)
        newest, folded = shown.split("Earlier versions of this record (1)", 1)
        self.assertIn("Assessed 17 November 2026", newest)
        self.assertNotIn("7 November 2026", newest.replace("17 November 2026", ""))
        self.assertIn("Assessed 7 November 2026", folded)
        self.assertIn("Notice of 2026-11-07", folded)                     # another title stays with its record
        self.assertIn("Recorded 1 October 2026", folded)

    def test_every_record_on_the_page_has_a_date_and_none_is_lost(self):
        page, alerts = place(render_page(), "rules"), stored("data/regulatory_alerts.json")
        self.assertEqual(len(re.findall(r"<dt>Record</dt><dd>(?:Assessed|Recorded) \d+ \w+ \d{4}\.", page)), len(alerts))
        self.assertEqual(page.count('<li class="r"'), len(build.newest_per_document(alerts)))
        self.assertEqual(sum(map(int, re.findall(r"Earlier versions of this record \((\d+)\)", page))) + page.count('<li class="r"'), len(alerts))

    def test_newest_first_and_each_under_its_own_day(self):
        page = place(render_page(), "rules")
        year = dt.datetime.now(dt.timezone.utc).year
        heads = [dt.datetime.strptime(h if re.search(r"\d{4}$", h) else f"{h} {year}", "%d %B %Y") for h in re.findall(r"<h3><span>Found(?: or renewed)?</span> ([^<]*)</h3>", page)]
        self.assertTrue(heads)
        self.assertEqual(heads, sorted(heads, reverse=True))
        self.assertEqual(len(heads), len(set(heads)))

    def test_the_time_of_the_sweep_is_the_stored_one(self):
        shown = rules([alert("2026-11-07")], {"last_run": "2026-12-22T18:00:20.5+00:00"})
        self.assertIn("Last sweep: 2026-12-22 18:00 UTC", shown)
        self.assertNotIn("06:00", shown)

    def test_a_record_without_a_day_says_so(self):
        self.assertIn("Date not stated", rules([alert("2026-11-07", timestamp="")]))


if __name__ == "__main__":
    unittest.main()
