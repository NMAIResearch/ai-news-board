"""Company names that are also everyday words must not be found in everyday sentences."""
import unittest

import resolve_entity as names


class EverydayWordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = names.load(names.REG)

    def test_an_everyday_sentence_names_no_company(self):
        for text in ("A meta-analysis found that home cooks who cook for 30 sec can snap a photo.",
                     "Meta-analysis of 40 trials", "Cook the rice first"):
            self.assertEqual(names.mentions_of(text, self.registry), [], text)
            self.assertEqual(names.find_in(text, self.registry), [], text)

    def test_the_companies_themselves_are_still_found(self):
        text = "Meta, Snap and Apple's Tim Cook answered the SEC. Meta’s lawyers did too."
        self.assertEqual({m["name"]: m["count"] for m in names.mentions_of(text, self.registry)},
                         {"Meta": 2, "Snap": 1, "Apple": 2, "SEC": 1})
        self.assertEqual(names.resolve({"headline": "Meta opens its model"}, {}, self.registry),
                         ("Meta", "headline"))

    def test_a_share_button_is_not_a_mention(self):
        buttons = "Share this news article on:\n\nX\n\nFacebook\n\nLinkedIn\n\nShare on Facebook\nPrint"
        self.assertEqual(names.mentions_of(buttons, self.registry), [])
        self.assertEqual(names.mentions_of("The post on Facebook drew replies.", self.registry),
                         [{"name": "Meta", "count": 1}])

    def test_other_names_are_found_in_any_spelling(self):
        self.assertEqual(names.mentions_of("openai and NVIDIA", self.registry),
                         [{"name": "OpenAI", "count": 1}, {"name": "Nvidia", "count": 1}])


if __name__ == "__main__":
    unittest.main()
