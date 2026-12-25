"""The model list shows listings, all of them, never calls the newest one a frontier model and gives no grade."""
import re
import unittest

import board_page
from page_parts import build_page, place, render_page, stored, text


class ReleaseListingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = render_page()
        cls.rows = stored("releases.json")["releases"]
        cls.models = place(cls.page, "models")

    def test_every_listing_behind_the_total_is_on_the_page(self):
        self.assertEqual(self.models.count("<tr><td>"), len(self.rows))
        self.assertIn(f"<b>{len(self.rows)} listings</b>", self.models)
        self.assertIn(f'<a href="#models">Models <span data-n="{len(self.rows)}">{len(self.rows)}</span></a>', self.page)
        cells = re.findall(r'<tr><td>([^<]*)</td><td>([^<]*)</td><td><a href="([^"]*)"[^>]*>([^<]*)</a></td><td>(.*?)</td></tr>', self.models)
        self.assertEqual([c[2] for c in cells], [board_page.esc(r["url"]) for r in self.rows])
        for (_, maker, _, name, weights), row in zip(cells, self.rows):
            self.assertEqual(maker, board_page.esc(row["lab"]))
            self.assertTrue(board_page.esc(row["model"]).endswith(name))
            self.assertEqual(text(weights), "API only" if row["evidence"] == "closed" else "open weights")

    def test_the_name_loses_only_its_own_maker(self):
        for model, lab, want in (("OpenAI: GPT-6", "OpenAI", "GPT-6"), ("Nex AGI: Nex-IC", "Nex Agi", "Nex-IC"), ("OpenAI: GPT-6", "Azure", "OpenAI: GPT-6"), ("GPT-6", "", "GPT-6")):
            self.assertEqual(board_page.model_name({"model": model, "lab": lab}), want)

    def test_open_weights_lead_to_where_the_listing_says_they_lie(self):
        said = {"evidence": "open-weights", "evidence_note": "weights published at huggingface.co/tencent/Hy4.1-flash; downloadable and hashable"}
        self.assertIn('href="https://huggingface.co/tencent/Hy4.1-flash"', board_page.weights(said))
        self.assertEqual(board_page.weights({"evidence": "open-weights", "evidence_note": "weights on Hugging Face"}), "open weights")
        self.assertEqual(board_page.weights({"evidence": "closed"}), "API only")

    def test_listings_are_not_called_models_or_frontier_and_get_no_grade(self):
        self.assertNotIn("Frontier release", self.page)
        self.assertIsNone(re.search(r"\d+ models</(?:strong|b)>", self.page))
        for words in ("One model can appear more than once", "Neither is a grade.", "not the maker's announcement", "No benchmark scores, by choice."):
            self.assertIn(words, text(self.models))
        open_ones = sum(r["evidence"] != "closed" for r in self.rows)
        self.assertNotRegex(text(self.models), rf"\b{open_ones} (?:open|with open)")       # the two totals are not comparable

    def test_sound_and_film_stay_apart_and_an_empty_list_still_shows_its_gap(self):
        more = place(self.page, "more")
        for row in stored("releases.json").get("av_releases") or []:         # the table itself holds its own rows only: see above
            self.assertIn(f'href="{board_page.esc(row["url"])}"', more)
        base = {"generated": "2026-12-24 18:21 UTC", "releases": []}
        without = build_page(files={"releases.json": base})
        self.assertIn("Not available today.", without.split('id="sound"', 1)[1].split("</summary>", 1)[0])
        silent = build_page(files={"releases.json": dict(base, av_releases=[], av_window_days=180, av_no_route=[{"maker": "M", "note": "no list", "checked": "2026-11-08"}])})
        self.assertIn("No repository of a watched organisation has a release date inside this window.", silent)
        self.assertIn("Watched, but without a public list that needs no login or key (1)", silent)


if __name__ == "__main__":
    unittest.main()
