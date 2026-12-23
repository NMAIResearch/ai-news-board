"""An organisation has one class: the address list and the public table have to agree."""
import json
from pathlib import Path
import unittest

import fetch_feeds

ROOT = Path(fetch_feeds.HERE)


class SourceClassTests(unittest.TestCase):
    def test_epoch_ai_has_the_tier_the_public_table_gives_it(self):
        table = json.loads((ROOT / "tier_map.json").read_text(encoding="utf-8"))
        stated = next(row["tier"] for row in table["entities"] if row["entity"] == "Epoch AI")
        for url in ("https://epoch.ai/data", "https://epochai.substack.com/p/example"):
            kind = fetch_feeds.source_type(url)
            self.assertEqual(kind, "independent")
            self.assertEqual(fetch_feeds.TYPE_TIER[kind], stated)

    def test_semianalysis_has_the_class_and_tier_the_public_table_gives_it(self):
        table = json.loads((ROOT / "tier_map.json").read_text(encoding="utf-8"))
        row = next(row for row in table["entities"] if row["entity"] == "SemiAnalysis")
        for url in ("https://semianalysis.com/2026/12/example/", "https://newsletter.semianalysis.com/p/example"):
            kind = fetch_feeds.source_type(url)
            self.assertEqual(kind, "independent-analyst")
            self.assertEqual(fetch_feeds.TYPE_TIER[kind], row["tier"])
            self.assertTrue(row["basis"].startswith(table["source_types"][kind]["label"]))
            self.assertEqual(fetch_feeds.MAX_AGE_BY_TYPE[kind], 90)

    def test_no_address_is_listed_under_two_classes(self):
        seen = {}
        for domain, kind in fetch_feeds.DOMAIN_TYPE:
            self.assertEqual(seen.setdefault(domain, kind), kind, domain)


if __name__ == "__main__":
    unittest.main()
