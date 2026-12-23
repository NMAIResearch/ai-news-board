"""What the number labels tell a visitor, and who made them."""
import unittest

import build
from test_landing_alignment import render_page


def card(**changes):
    item = {"headline": "Example", "denominator_stated": "N", "entity": "", "sources": [
        {"name": "press.example", "url": "https://press.example/a",
         "source_type": "trade-press", "source_tier": 3}]}
    item.update(changes)
    return build.item_card(item, {})


class FigureLabelWordingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = render_page()

    def test_one_sentence_above_the_cards_says_who_made_the_labels(self):
        note = ('The labels about numbers are made by machine. No person has checked them, '
                'unless a card says "human checked".')
        self.assertEqual(self.page.count(note), 1)
        latest = self.page.index(">Latest</h2>")
        self.assertLess(latest, self.page.index(note))
        self.assertLess(self.page.index(note), self.page.index('<article class="card"', latest))

    def test_no_comparison_is_not_shown_in_red(self):
        colour, words = build.DENOM["n"]
        self.assertEqual(words, "Numbers: nothing to compare them with")
        self.assertNotIn(colour, {build.TIER[5][0], build.TIER[4][0]})

    def test_an_unknown_label_is_not_turned_into_a_finding(self):
        self.assertIn("Numbers: not assessed", card(denominator_stated="something else"))

    def test_an_example_does_not_call_its_own_label_unassessed(self):
        shown = card(_example=True)
        self.assertIn("label set when the example was chosen", shown)
        self.assertNotIn("assessed", shown.split("Source relationship")[0])
        examples = self.page.split(">Anchored examples ", 1)[1].split('<details class="secondary">')[0]
        self.assertEqual(examples.count(">label set when the example was chosen</span>"),
                         examples.count('<article class="card"'))

    def test_the_drawer_explains_why_count_and_label_can_disagree(self):
        words = "the two can disagree"
        shown = card(evidence_method="local-model")
        self.assertIn(words, shown)
        self.assertIn("comes from an AI model that read the sentences itself", shown)
        self.assertIn(">label: AI model</span>", shown)
        self.assertNotIn("local model", shown)
        self.assertNotIn(words, card(evidence_method="rule"))


if __name__ == "__main__":
    unittest.main()
