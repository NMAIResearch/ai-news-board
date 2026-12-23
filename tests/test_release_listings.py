"""The release list shows listings, all of them, and never calls the newest one a frontier model."""
import json
from pathlib import Path
import re
import unittest

import build
from test_landing_alignment import render_page


class ReleaseListingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = render_page()
        cls.rows = json.loads((Path(build.HERE) / "releases.json").read_text())["releases"]
        cls.pane = cls.page.split('id="pane-releases"', 1)[1].split('class="rail-pane"', 1)[0]

    def test_every_listing_behind_the_total_is_on_the_page(self):
        self.assertEqual(self.pane.count('class="scholarrow"'), len(self.rows))
        self.assertIn(f"<strong>{len(self.rows)} listings</strong>", self.pane)
        self.assertIn(f">Releases ({len(self.rows)})</button>", self.page)
        if len(self.rows) > 10:
            before = self.pane.split("Show the other", 1)[0]
            self.assertEqual(before.count('class="scholarrow"'), 10)
            self.assertIn(f"Show the other {len(self.rows) - 10}<", self.pane)

    def test_listings_are_not_called_models_or_frontier(self):
        self.assertNotIn("Frontier release", self.page)
        self.assertIsNone(re.search(r"\d+ models</strong>", self.page))
        self.assertIn("One model can appear more than once", self.pane)
        self.assertIn("Newest model listing", self.page)


if __name__ == "__main__":
    unittest.main()
