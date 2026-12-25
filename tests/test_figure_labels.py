"""What the number labels tell a visitor, and who made them."""
import unittest

import board_page
from page_parts import item, news_row, place, render_page, stored, text


def numbers(**changes):
    """The line about the numbers in the fold of a made-up item."""
    return text(news_row(item(**changes)).split("<dt>Numbers</dt>", 1)[1].split("</dd>", 1)[0])


class FigureLabelWordingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = render_page()

    def test_one_sentence_above_the_news_says_who_made_the_labels(self):
        note = 'The labels are made by machine. No person has checked them, unless the details say "human checked".'
        self.assertEqual(self.page.count(note), 1)
        self.assertLess(self.page.index('id="news"'), self.page.index(note))
        self.assertLess(self.page.index(note), self.page.index('<li class="n"'))

    def test_every_machine_label_says_again_that_no_person_checked_it(self):
        rows = place(self.page, "news").split('<li class="n"')[1:]
        machine = [it for it in stored("feed_items.json")["items"] if it["evidence_method"] in ("rule", "local-model")
                   and it.get("label_source") != "human" and not it.get("review_stale")]
        self.assertEqual(sum("no person has checked it" in row for row in rows), len(machine))
        self.assertIn("Human checked.", numbers(label_source="human", evidence_method="local-model"))
        self.assertNotIn("no person", numbers(label_source="human", evidence_method="local-model"))

    def test_no_comparison_is_not_shown_as_false(self):
        self.assertEqual(board_page.NUMBERS["n"], "The article gives nothing to compare its numbers with, such as a total or an earlier figure.")
        fold = news_row(item()).split('<div class="fold">', 1)[1]
        self.assertNotIn('class="sign"', fold)

    def test_an_unknown_label_is_not_turned_into_a_finding(self):
        self.assertTrue(numbers(denominator_stated="something else").startswith("Not assessed."))

    def test_an_example_does_not_call_its_own_label_unassessed(self):
        self.assertEqual(numbers(_example=True), "The article gives nothing to compare its numbers with, such as a total or an earlier figure. The label was set when the example was chosen.")
        examples = self.page.split('id="examples"', 1)[1].split('id="archive"', 1)[0]
        self.assertEqual(examples.count("The label was set when the example was chosen."), len(stored("items.json")["items"]))
        self.assertEqual(examples.count('<li class="find"'), len(stored("items.json")["items"]))

    def test_the_fold_explains_why_count_and_label_can_disagree(self):
        words = "the two can disagree"
        read = {"label_evidence": "model read all 4 figure-sentence(s); 1 of 4 figure-sentence(s) matched a base cue", "evidence_coverage": {"seen": 4, "total": 4}}
        shown = numbers(evidence_method="local-model", **read)
        self.assertIn(words, shown)
        self.assertIn("An AI model set this label; no person has checked it. It read all 4 sentences with a number in them.", shown)
        self.assertIn("found words of comparison in 1 of them", shown)
        self.assertNotIn("local model", shown)
        self.assertNotIn(words, numbers(evidence_method="rule", label_evidence="all 4 figure-sentence(s) state a base"))


if __name__ == "__main__":
    unittest.main()
