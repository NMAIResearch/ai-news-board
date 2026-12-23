"""A failed quote source must not wipe prices the board already had. No network is used."""
import contextlib
import datetime as dt
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import fetch_market as market


def broken(*_args, **_kwargs):
    raise RuntimeError("source down")


class PartialPullTests(unittest.TestCase):
    def pull(self, folder, *, index_ok=True, share_ok=True, price=10.0):
        root = Path(folder)
        (root / "tickers.json").write_text(json.dumps({
            "strip": {"indices": [{"key": "spx", "fred": "SP500", "label": "S&P 500", "dp": 0}],
                      "equities": ["TEST"]}, "entities": {}}))
        good = {"value": price, "change_pct": 1.0, "asof": "2026-12-22"}
        with patch.object(market, "keys", return_value={"FRED_API_KEY": "x", "FINNHUB_API_KEY": "x"}), \
                patch.object(market, "DATA", root), patch.object(market, "OUT", root / "market.json"), \
                patch.object(market, "HISTORY", root / "history.json"), \
                patch.object(market, "TICKER_MAP", root / "tickers.json"), \
                patch.object(market, "fred_last", side_effect=(lambda *a: dict(good)) if index_ok else broken), \
                patch.object(market, "finnhub_quote", side_effect=(lambda *a: dict(good)) if share_ok else broken), \
                patch.object(market.time, "sleep"), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            market.main()
        return (json.loads((root / "market.json").read_text()),
                json.loads((root / "history.json").read_text()))

    def test_a_failed_index_is_carried_forward_and_marked(self):
        with tempfile.TemporaryDirectory() as folder:
            self.pull(folder)
            data, _ = self.pull(folder, index_ok=False, price=11.0)
        self.assertEqual(data["indices"]["spx"]["value"], 10.0)
        self.assertTrue(data["indices"]["spx"]["stale"])
        self.assertEqual(data["equities"]["TEST"]["value"], 11.0)
        self.assertNotIn("stale", data["equities"]["TEST"])

    def test_a_bad_second_run_keeps_the_good_prices_of_the_day(self):
        with tempfile.TemporaryDirectory() as folder:
            self.pull(folder)
            data, history = self.pull(folder, share_ok=False)
        self.assertTrue(data["equities"]["TEST"]["stale"])
        self.assertEqual(history, {dt.datetime.now(dt.timezone.utc).date().isoformat(): {"TEST": 10.0}})


if __name__ == "__main__":
    unittest.main()
