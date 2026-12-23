"""Dates on the page stay true after midnight, and every rule record carries its own."""
import datetime as dt
import json
from pathlib import Path
import re
import unittest

import build
from test_landing_alignment import render_page


def alert(day, **changes):
    return dict({"alert_schema_version": 2, "id": f"alert_{day}", "url": "https://rules.example/a",
                 "timestamp": f"{day}T18:00:20+00:00", "source": "Example register",
                 "jurisdiction": "Exampleland", "title": f"Notice of {day}", "summary": "Text.",
                 "source_queue_priority": 2, "substantive_priority": 3, "reviewed": False,
                 "is_operator_duty_shift": False, "evaluation_method": "local-model",
                 "model": "example-model"}, **changes)


class DayHeadingTests(unittest.TestCase):
    def heading(self, day, today=dt.date(2027, 1, 3)):
        return build.day_heading(dt.datetime.combine(day, dt.time(9), dt.timezone.utc), today)

    def test_headings_are_plain_dates(self):
        self.assertEqual(self.heading(dt.date(2027, 1, 3)), "3 January 2027")
        self.assertEqual(self.heading(dt.date(2027, 1, 2)), "2 January 2027")
        self.assertEqual(self.heading(dt.date(2026, 12, 30)), "28 December 2026 to 1 January 2027")
        self.assertEqual(self.heading(dt.date(2026, 12, 10)), "4 to 27 December 2026")
        self.assertEqual(self.heading(dt.date(2026, 12, 3)), "Before 4 December 2026")
        self.assertEqual(self.heading(dt.date(2026, 12, 10), dt.date(2026, 12, 20)),
                         "20 November to 13 December 2026")

    def test_every_card_date_lies_inside_its_heading(self):
        today = dt.date(2026, 12, 23)
        for back in range(2, 31):
            first, last = (6, 2) if back < 7 else (30, 7)
            self.assertEqual(self.heading(today - dt.timedelta(days=back), today), build.day_words(
                today - dt.timedelta(days=first), today - dt.timedelta(days=last)))


class RadarDateTests(unittest.TestCase):
    def test_a_changed_document_shows_its_newest_record_and_folds_the_older(self):
        tab = build.sovereign_radar_tab(
            [alert("2026-11-07"), alert("2026-11-17", substantive_priority=2),
             alert("2026-10-01", url="https://rules.example/b", evaluation_method="unassessed",
                   substantive_priority=None, model=None)], {})
        self.assertIn("<strong>2</strong> documents, 3 records", tab)
        shown, folded = tab.split("Earlier versions of this record (1)", 1)
        self.assertIn("Assessed 17 November 2026", shown)
        self.assertNotIn("7 November 2026", shown.replace("17 November 2026", ""))
        self.assertIn("Assessed 7 November 2026", folded)
        self.assertIn("Recorded 1 October 2026", folded)

    def test_every_record_on_the_page_has_a_date_and_none_is_lost(self):
        page = render_page()
        alerts = json.loads((Path(build.HERE) / "data" / "regulatory_alerts.json").read_text())
        self.assertEqual(page.count('class="radar-card"'), len(alerts))
        self.assertEqual(len(re.findall(r'class="radar-date"[^>]*>&middot; (?:Assessed|Recorded) \d', page)),
                         len(alerts))

    def test_the_badge_names_no_hour(self):
        tab = build.sovereign_radar_tab([alert("2026-11-07")], {"last_run": "2026-12-22T18:00:20+00:00"})
        self.assertIn("Daily pass</span>", tab)
        self.assertNotIn("06:00", tab)
        self.assertIn("2026-12-22T18:00:20", tab)


if __name__ == "__main__":
    unittest.main()
