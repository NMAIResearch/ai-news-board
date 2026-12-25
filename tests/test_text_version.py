"""latest.txt: only new items, one line each, the same build as the page, and allowed in the daily publisher."""
import json
import pathlib
import re
import unittest

import build
import daily_publish
from text_version import LONGEST, address, latest_text, one_line

ROOT = pathlib.Path(__file__).resolve().parent.parent
BUILT = "2026-12-24 18:22 UTC"
KINDS = {"trade-press": "trade press"}


def item(headline, date, url="https://example.org/a", kind="trade-press"):
    return {"headline": headline, "date": date, "sources": [{"name": "example.org", "url": url, "source_type": kind}]}


def text(items=(), releases=(), notices=(), kinds=KINDS):
    return latest_text(list(items), list(releases), list(notices), BUILT, build.parse_date, kinds, lambda a: a.get("substantive_priority"))


def part(out, head):
    """The rows under one heading; a headline that repeats the heading's words does not count as one."""
    rows = re.split(r"\n\n(?=[A-Z]{3})", out)
    return [l for block in rows if block.startswith(head) for l in block.splitlines() if l.startswith("- ")]


class TextVersion(unittest.TestCase):
    def test_new_items_newest_first_and_old_or_undated_ones_left_out(self):
        out = text([item("Older", "Mon, 14 Dec 2026"), item("Newest", "2026-12-24"), item("Too old", "2026-11-30"), item("No date", ""),
                    item("Null date", None), item("First day", "2026-12-10"), item("Day before", "2026-12-09")])
        self.assertLess(out.index("| Newest |"), out.index("| Older |"))
        self.assertNotIn("Too old", out)
        self.assertNotIn("No date", out)
        self.assertNotIn("Null date", out)
        self.assertIn("| First day |", out)
        self.assertNotIn("Day before", out)
        self.assertIn("(3 items;", out)
        self.assertIn("- 2026-12-24 | Newest | example.org, trade press | https://example.org/a", out)

    def test_an_unknown_kind_of_source_is_named_as_such(self):
        self.assertIn("example.org, unclassified publisher |", text([item("A", "2026-12-24", kind="new-kind")]))

    def test_a_headline_cannot_break_its_line(self):
        out = text([item("One\n- 2026-12-24 | fake\u2028 line\x1b[2J", "2026-12-24")])
        self.assertEqual(sum(l.startswith("- 2026") for l in out.splitlines()), 1)
        self.assertEqual(one_line("a | b\r\n\u2029c"), "a / b c")
        self.assertEqual(len(one_line("x" * 5000)), LONGEST + len(" [...]"))

    def test_an_odd_address_still_leads_to_its_page(self):
        self.assertEqual(address("https://x.test/a|b c\n"), "https://x.test/a%7Cb%20c")
        self.assertIn("| https://x.test/a%7Cb", text([item("A", "2026-12-24", url="https://x.test/a|b")]))

    def test_plain_leaves_the_kinds_of_source_out(self):
        out = text([item("A", "2026-12-24")], kinds=None)
        self.assertIn("| A | example.org | https", out)
        self.assertNotIn("kind", out)

    def test_models_say_how_they_can_be_used(self):
        out = text(releases=[{"date": "2026-12-20", "model": "M1", "url": "https://x.test/1", "evidence": "closed"},
                             {"date": "2026-12-21", "model": "M2", "url": "https://x.test/2", "evidence": "open-weights"},
                             {"date": "2026-10-01", "model": "M3", "url": "https://x.test/3", "evidence": "closed"},
                             {"date": "2026-12-22", "model": "M4", "url": "https://x.test/4"},
                             {"date": None, "model": "M5", "url": "https://x.test/5", "evidence": "closed"}])
        self.assertIn("| M1 | API only |", out)
        self.assertIn("| M2 | open weights |", out)
        self.assertNotIn("M3", out)
        self.assertIn("| M4 | not stated |", out)
        self.assertNotIn("M5", out)

    def test_notices_of_the_lowest_priority_are_counted_not_listed(self):
        row = {"timestamp": "2026-12-23T18:12:00+00:00", "jurisdiction": "Testland", "source": "Office", "url": "https://x.test/n"}
        out = text(notices=[dict(row, title="Kept", substantive_priority=None), dict(row, title="High", substantive_priority=1),
                            dict(row, title="Low", substantive_priority=5),
                            dict(row, title="Old and low", substantive_priority=5, timestamp="2026-11-01T18:12:00+00:00")])
        self.assertIn("| Kept | Office | not assessed |", out)
        self.assertIn("| High | Office | priority 1 |", out)
        self.assertNotIn("| Low |", out)
        self.assertIn("1 of priority 5", out)

    def test_a_priority_counts_only_where_the_page_counts_it(self):
        good = next(a for a in json.loads((ROOT / "data/regulatory_alerts.json").read_text(encoding="utf-8"))
                    if build.evaluated_alert_priority(a) in (1, 2, 3, 4))
        good = dict(good, timestamp="2026-12-23T18:12:00+00:00", title="T")
        said = lambda a: part(latest_text([], [], [a], BUILT, build.parse_date, KINDS), "NOTICES FROM")[0]
        self.assertIn(f"| priority {good['substantive_priority']} |", said(good))
        self.assertIn("| not assessed |", said(dict(good, assessment_withdrawal={"reason": "wrong", "date": "2026-12-24"})))
        self.assertIn("| not assessed |", said(dict(good, model="")))

    def test_empty_lists_say_so(self):
        self.assertEqual(text().count("\n- none\n"), 3)

    def test_the_text_and_the_page_come_from_one_build(self):
        page, out = ((ROOT / n).read_text(encoding="utf-8") for n in ("index.html", "latest.txt"))
        stamp = re.search(r"^Built (\S+ \S+ UTC) ", out, re.M)[1]
        self.assertIn(stamp, page)
        self.assertIn('<a href="latest.txt"', page)
        load = lambda n: json.loads((ROOT / n).read_text(encoding="utf-8"))
        news = [s["url"] for n in ("items.json", "feed_items.json") for i in load(n)["items"] for s in i.get("sources") or []]
        for head, known in (("NEWS OF THE LAST", news), ("NEW AI MODELS", [r["url"] for r in load("releases.json")["releases"]]),
                            ("NOTICES FROM", [a["url"] for a in load("data/regulatory_alerts.json")])):
            rows, by_text = part(out, head), {address(u): u for u in known}
            said = re.search(rf"^{head}[^(]*\((\d+) ", out, re.M)[1]
            self.assertEqual(len([r for r in rows if r != "- none"]), int(said), head)
            for row in rows:
                if row != "- none":
                    link = row.rsplit(" | ", 1)[1]
                    self.assertIn(link, by_text, head)
                    self.assertIn(build.esc(by_text[link]), page, head)

    def test_the_daily_publisher_may_send_it(self):
        for patterns in (daily_publish.PRE_SWEEP_PATTERNS, daily_publish.PUBLISH_PATTERNS):
            self.assertEqual(daily_publish.require_allowed(["latest.txt"], patterns, "test"), ["latest.txt"])


if __name__ == "__main__":
    unittest.main()
