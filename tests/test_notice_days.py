"""The day an office published a notice and the day the board found it are two days, and each says which it is."""
import datetime as dt
import re
import unittest

import board_page
import build
from page_parts import build_page, context, place, render_page, stored, text
from test_page_dates import alert

EU = "https://office.example/news/a"


def health(*entries):
    """entries: (address, date as the feed writes it, kind of feed)."""
    return {"document_states": {str(i): {"item": {"url": url, "publication_date": day}, "target": {"format": kind}} for i, (url, day, kind) in enumerate(entries)}}


class OfficeDayTests(unittest.TestCase):
    def test_the_feed_of_the_office_gives_the_day_and_an_atom_feed_only_the_last_change(self):
        days = build.office_days([], health((EU, "Wed, 02 Dec 2026 08:58:00 +0000", "rss"), ("https://b.example/", "2026-12-14T18:11:24+00:00", "atom"),
                                            ("https://c.example/", "2026-12-16", "json_fedreg")))
        self.assertEqual(days, {EU: ("published", dt.date(2026, 12, 2)), "https://b.example/": ("updated", dt.date(2026, 12, 14)),
                                "https://c.example/": ("published", dt.date(2026, 12, 16))})

    def test_the_federal_register_writes_the_day_into_the_address(self):
        url = "https://www.federalregister.gov/documents/2026/12/23/2026-26205/a-title"
        self.assertEqual(build.office_days([{"url": url}], {}), {url: ("published", dt.date(2026, 12, 23))})
        for other in ("https://www.federalregister.gov.evil.example/documents/2026/12/23/2026-1/x", "https://news.example/documents/2026/12/23/2026-1/x",
                      "https://www.nist.gov/news-events/news/2026/12/a-title", "https://www.federalregister.gov/documents/2026/13/45/2026-1/x", None):
            self.assertEqual(build.office_days([{"url": other}], {}), {}, other)

    def test_no_day_is_ever_guessed(self):
        url = "https://www.federalregister.gov/documents/2026/12/23/2026-26205/a-title"
        self.assertEqual(build.office_days([{"url": url}], health((url, "2026-12-22", "json_fedreg"))), {})          # two days that differ give none
        for nothing in ("", "soon", None):
            self.assertEqual(build.office_days([], health((EU, nothing, "rss"))), {})
        self.assertEqual(build.office_days([], {}), {})


class NoticeDayTests(unittest.TestCase):
    @staticmethod
    def said(record, earlier=(), own=None):
        return board_page.notice_days(record, list(earlier), context(days={record["url"]: own} if own else {}))

    def test_both_days_with_their_words_in_the_order_they_came(self):
        self.assertEqual(self.said(alert("2026-12-24"), own=("published", dt.date(2026, 12, 2))), "published 2 December, found 24 December")
        self.assertEqual(self.said(alert("2026-12-15"), own=("updated", dt.date(2026, 12, 14))), "updated 14 December, found 15 December")
        self.assertEqual(self.said(alert("2026-12-19"), own=("published", dt.date(2026, 12, 21))), "found 19 December, published 21 December")
        self.assertEqual(self.said(alert("2026-11-17"), own=("published", dt.date(2024, 2, 15))), "published 15 February 2024, found 17 November")
        self.assertEqual(self.said(alert("2026-12-24")), "found 24 December")

    def test_a_document_was_found_with_its_first_record(self):
        records = [alert("2026-11-17"), alert("2026-11-12"), alert("2026-11-07")]
        self.assertEqual(self.said(records[0], records[1:], ("published", dt.date(2026, 11, 3))), "published 3 November, found 7 November, newer record 17 November")

    def test_a_record_without_a_day_says_so(self):
        self.assertEqual(self.said(alert("2026-12-24", timestamp="")), "found on a day that was not recorded")

    def test_every_day_of_finding_on_the_page_says_that_it_is_one(self):
        page = render_page()
        documents = build.newest_per_document(stored("data/regulatory_alerts.json"))
        lines = [row.split("<summary>", 1)[1].split("</summary>", 1)[0] for row in place(page, "rules").split('<li class="r"')[1:]]
        self.assertEqual(sum(bool(re.search(r"found \d+ \w+|found on a day that was not recorded", line)) for line in lines), len(documents))
        for head in re.findall(r"<h3>.*?</h3>", place(page, "rules")):
            self.assertRegex(head, r"^<h3><span>Found(?: or renewed)?</span> \d|^<h3>Date not stated")
        beside = page.split('<aside class="side"', 1)[1].split("New models", 1)[0]
        for line in re.findall(r"</a><span>(.*?)</span></li>", beside):
            self.assertRegex(text(line), r"found \d+ \w+")
        self.assertRegex(text(page.split('<p class="today">', 1)[1].split("</p>", 1)[0]), r"(notices? from (?:a )?governments?) found$")
        intro = text(place(page, "rules"))
        self.assertIn('"Published" is the day that the office itself gives', intro)
        self.assertIn('"Found" is the day the board made its record.', intro)

    def test_the_day_reaches_the_page_from_the_store(self):
        page = build_page(files={"regulatory_alerts.json": [alert("2026-12-24", url=EU, title="Ban on AI apps")],
                                 "surveillance_store.json": health((EU, "Wed, 02 Dec 2026 08:58:00 +0000", "rss"))})
        year = " 2026" if dt.datetime.now(dt.timezone.utc).year != 2026 else ""
        self.assertEqual(page.count(f"published 2 December{year}, found 24 December{year}"), 2)  # beside the news and under Rules


if __name__ == "__main__":
    unittest.main()
