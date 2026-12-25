"""Finding on the real page with its real script: topics, classes, conflicts and the search over every place."""
import unittest

import build
from page_parts import NODE, in_browser, place, render_page

DOMAINS = {"Models": {"models"}, "Power and chips": {"power_demand", "energy_forecast", "chips"}, "Law and policy": {"regulation"},
           "Work and cost": {"work_automation", "code_automation", "cost"}}


@unittest.skipUnless(NODE, "Node.js is required to run the filter script")
class NewsFilterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = render_page()
        cls.seen = in_browser(cls.page, """
const rows = all('#news .n'), now = () => rows.flatMap((r, i) => r.hidden ? [] : [i]), out = {}, older = one('.older') || {open: null};
const days = () => shown('#news .day').length, box = i => { id(i).checked = !id(i).checked; id(i).fire('change'); };
out.rows = rows.map(r => [r.getAttribute('data-t').split(' ').filter(Boolean), r.getAttribute('data-k'), r.hasAttribute('data-c')]);
out.older = rows.flatMap((r, i) => older.open !== null && older.contains(r) ? [i] : []);
out.start = [now(), id('count').textContent, older.open, days()];
out.topics = {}; for (const b of all('[data-topics]')) { b.click(); out.topics[b.textContent] = [now(), older.open, id('count').textContent, days()]; }
all('[data-topics]')[0].click(); out.back = [now(), older.open, id('count').textContent];
box('conflictonly'); out.conflicts = now(); box('conflictonly');
out.kinds = {}; for (const b of all('.f-kind')) { b.checked = false; b.fire('change'); out.kinds[b.value] = now(); b.checked = true; b.fire('change'); }
all('.f-kind').forEach(b => { b.checked = false; b.fire('change'); }); out.noKind = now(); all('.f-kind').forEach(b => { b.checked = true; b.fire('change'); });
id('topic').value = 'none'; id('topic').fire('change'); out.untagged = now(); id('topic').value = ''; id('topic').fire('change');
type('no such words anywhere'); out.empty = [now(), id('feed-empty').hidden, days(), all('.places span').map(x => x.textContent)];
type('OpenAI'); out.search = [now(), all('.places span').map(x => x.textContent), shown('#models tbody tr').length, shown('#more .find,#more .watch-row,#more .watch-record').length];
type(''); out.reset = [now(), all('.places span').map(x => x.textContent), older.open]; return out;""")
        cls.everyone = list(range(len(cls.seen["rows"])))

    def test_topic_buttons_show_exactly_the_items_of_their_topics(self):
        for name, topics in DOMAINS.items():
            expected = [i for i, (has, _, _) in enumerate(self.seen["rows"]) if topics & set(has)]
            shown, older_open, count, _ = self.seen["topics"][name]
            self.assertEqual(shown, expected, name)
            self.assertEqual(count, f"{len(expected)} of {len(self.everyone)} items")
            if self.seen["older"]:                                  # a hit in the older news must not hide in a closed fold
                self.assertEqual(older_open, bool(set(expected) & set(self.seen["older"])), name)
        self.assertEqual(self.seen["topics"]["All"][0], self.everyone)
        self.assertGreater(len(self.seen["topics"]["Power and chips"][0]), 0)
        self.assertGreater(len(self.seen["topics"]["Work and cost"][0]), 0)

    def test_the_page_opens_with_everything_and_comes_back_to_it(self):
        self.assertEqual(self.seen["start"][:2], [self.everyone, ""])
        self.assertEqual([self.seen["back"][0], self.seen["back"][2]], [self.everyone, ""])
        self.assertFalse(self.seen["start"][2] or self.seen["back"][1])
        self.assertEqual(self.seen["reset"][0], self.everyone)
        self.assertFalse(self.seen["reset"][2])

    def test_a_topic_means_the_stored_topic_not_a_word_in_the_text(self):
        untagged = [i for i, (has, _, _) in enumerate(self.seen["rows"]) if not has]
        self.assertEqual(self.seen["untagged"], untagged)
        for name in DOMAINS:
            self.assertFalse(set(untagged) & set(self.seen["topics"][name][0]))

    def test_classes_are_taken_away_one_by_one(self):
        self.assertEqual(self.seen["noKind"], [])
        for kind, shown in self.seen["kinds"].items():
            self.assertEqual(shown, [i for i, (_, k, _) in enumerate(self.seen["rows"]) if k != kind], kind)

    def test_empty_result_is_visible_and_empty_days_are_hidden(self):
        self.assertEqual(self.seen["empty"], [[], False, 0, ["0", "0", "0", "0"]])
        self.assertIn("No items match these filters.", self.page)
        self.assertIn('id="feed-empty" class="empty" hidden', self.page)

    def test_conflict_filter_uses_disclosures_and_restores_other_records(self):
        expected = [i for i, (_, _, conflict) in enumerate(self.seen["rows"]) if conflict]
        self.assertGreater(len(expected), 0)
        self.assertLess(len(expected), len(self.everyone))
        self.assertEqual(self.seen["conflicts"], expected)
        rows = place(self.page, "news").split('<li class="n"')[1:]
        self.assertEqual([i for i, row in enumerate(rows) if "<dt>Conflict</dt>" in row or "<dt>Board's own link</dt>" in row], expected)

    def test_the_search_counts_its_hits_in_every_place(self):
        rows, counts, models, more = self.seen["search"]
        self.assertEqual(int(counts[0]), len(rows))
        self.assertEqual(int(counts[2]), models)
        self.assertEqual(int(counts[3]), more)
        self.assertEqual(self.seen["reset"][1][:3], [str(len(self.everyone)), *self.seen["reset"][1][1:3]])

    def test_the_page_without_classes_still_finds(self):
        seen = in_browser(render_page(True), """const n = shown('#news .n').length; all('[data-topics]')[1].click(); return [n, shown('#news .n').length, all('.f-kind').length];""")
        self.assertEqual(seen, [len(self.everyone), len(self.seen["topics"]["Models"][0]), 0])


class CompanyTests(unittest.TestCase):
    def test_a_company_counts_only_as_recorded_subject_or_as_publisher(self):
        orgs = {'site_org': {'example.test': 'Example'}}
        for item in ({'entity': 'Example'}, {'sources': [{'url': 'https://example.test/post'}]},
                     {'sources': [{'url': 'https://news.example.test/post'}]}):
            self.assertEqual(build.companies_of(item, orgs), ['Example'])
        for item in ({'entity': ''}, {'headline': 'Example model'}, {'mentions': [{'name': 'Example'}]},
                     {'sources': [{'url': 'https://example.test.evil.test/post'}]},
                     {'sources': [{'url': 'https://evil-example.test/post'}]},
                     {'sources': [{'url': 'https://[invalid'}]}):
            self.assertEqual(build.companies_of(item, orgs), [])


if __name__ == '__main__':
    unittest.main()
