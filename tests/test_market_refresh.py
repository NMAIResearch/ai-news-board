"""Prices keep their own dates, on the built page and when the page renews them while it is open."""
import re
import unittest

import board_page
from page_parts import NODE, build_page, in_browser, item, news_row, text

BUILT = {"generated": "2026-11-02T18:00:00+00:00",
         "indices": {"spx": {"label": "Index", "value": 5000, "change_pct": 0.1, "asof": "2026-11-02"},
                     "other": {"label": "Other", "value": 100, "change_pct": 0.1, "asof": "2026-11-02"}},
         "equities": {"TEST": {"value": 100, "change_pct": 1, "asof": "2026-11-02"}, "ABSENT": {"value": 7, "change_pct": 1, "asof": "2026-11-02"}}}
TICKERS = {"entities": {"Example": {"ticker": "TEST", "note": "context note"}}, "strip": {"equities": ["TEST", "ABSENT"]}}


@unittest.skipUnless(NODE, "Node.js is required to execute client refresh tests")
class MarketRefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        story = item(entity="Example", evidence_method="unassessed", denominator_stated="?", date="2026-11-02")
        cls.page = build_page(files={"market.json": BUILT, "ticker_map.json": TICKERS, "feed_items.json": {"fetched": "2026-11-02 18:20 UTC", "items": [story]}})

    def payload(self, index_date="2026-11-03", equity_date="2026-11-04", stale=False, **test):
        return {"indices": {"spx": {"value": 6000, "change_pct": 0.5, "asof": index_date}},
                "equities": {"TEST": {"value": 1110, "change_pct": 10, "asof": equity_date, "stale": stale} | test}}

    def renewed(self, *payloads):
        """What stands on the page after each renewal: the strip and the price in the fold."""
        return in_browser(self.page, """
const look = () => ({newest: id('mktasof').textContent, asked: [...asked], every: timers.map(t => t.ms).includes(60000),
  cells: Object.fromEntries(all('[data-mkt]').map(e => [(e.closest('.fold') ? 'fold ' : '') + e.getAttribute('data-mkt'), e.textContent.replace(/\\s+/g, ' ').trim()]))});
const out = [look()]; for (let i = 1; i < %d; i++) { timers.find(t => t.ms === 60000).f(); await rest(); await rest(); out.push(look()); } return out;""" % len(payloads),
                          market=list(payloads))

    def test_newer_share_sets_the_reference_and_the_older_index_says_its_date(self):
        now = self.renewed(self.payload())[0]
        self.assertEqual(now["newest"], "4 November 2026")
        self.assertEqual(now["cells"]["i:spx"], "Index 6,000.00 +0.50% from 3 Nov")
        self.assertEqual(now["cells"]["e:TEST"], "TEST $1,110.00 +10.00%")
        self.assertEqual(now["cells"]["e:ABSENT"], "ABSENT $7.00 +1.00%")
        self.assertEqual(now["asked"], ["data/market.json"])
        self.assertTrue(now["every"])

    def test_newer_other_index_sets_the_reference_without_the_first(self):
        payload = self.payload()
        payload["indices"] = {"other": {"value": 7000, "change_pct": -3, "asof": "2026-11-05"}}
        now = self.renewed(payload)[0]
        self.assertEqual(now["newest"], "5 November 2026")
        self.assertEqual(now["cells"]["i:other"], "Other 7,000.00 -3.00%")
        self.assertIn("from 4 Nov", now["cells"]["e:TEST"])

    def test_the_next_renewal_clears_old_dates_and_the_carried_forward_state(self):
        old, new = self.renewed(self.payload(stale=True), self.payload(index_date="2026-11-05", equity_date="2026-11-05"))
        self.assertIn("previous close carried forward", old["cells"]["fold e:TEST"])
        self.assertIn("previous close carried forward", old["cells"]["e:TEST"])
        self.assertEqual(new["newest"], "5 November 2026")
        self.assertEqual(new["cells"]["i:spx"], "Index 6,000.00 +0.50%")
        self.assertEqual(new["cells"]["fold e:TEST"], "TEST $1,110.00 +10.00% on 5 November 2026")

    def test_missing_dates_and_a_failed_answer_invent_no_freshness(self):
        unavailable, unchanged = self.renewed(self.payload(index_date="", equity_date=""), None)
        self.assertEqual(unavailable["newest"], "")
        self.assertNotIn("from", unavailable["cells"]["i:spx"])
        self.assertEqual(unavailable["cells"], unchanged["cells"])

    def test_the_sign_turns_with_the_move_and_an_unknown_move_shows_none(self):
        down, up, unknown = self.renewed(self.payload(change_pct=-4.72), self.payload(), self.payload(change_pct=None))
        for where in ("e:TEST", "fold e:TEST"):
            self.assertIn("-4.72%", down["cells"][where])
            self.assertIn("+10.00%", up["cells"][where])
            self.assertNotIn("%", unknown["cells"][where])

    def test_an_empty_answer_leaves_the_last_price_and_breaks_nothing(self):
        broken, good = self.renewed(self.payload(value=None), self.payload())
        self.assertEqual(broken["cells"]["e:TEST"], "TEST $100.00 +1.00%")
        self.assertEqual(broken["cells"]["i:spx"], "Index 6,000.00 +0.50% from 3 Nov")          # the others go on
        self.assertEqual(good["cells"]["e:TEST"], "TEST $1,110.00 +10.00%")

    def test_the_time_of_the_quotes_moves_with_them(self):
        seen = in_browser(self.page, "return [id('mktseen').textContent, id('mktseen').parentElement.getAttribute('data-ts')];",
                          market=[dict(self.payload(), generated="2026-11-04T21:31:07+00:00")])
        self.assertEqual(seen, ["4 November, 21:31 UTC", "2026-11-04T21:31:07.000Z"])

    def test_the_context_stays_beside_a_renewed_price(self):
        fold = text(self.page.split("<dt>Share price</dt>", 1)[1].split("</dd>", 1)[0])
        self.assertEqual(fold, "TEST $100.00 +1.00% on 2 November 2026 . Context note. For context only: the board does not say that this story moved the price.")


class MarketMarkerTests(unittest.TestCase):
    QUOTE = {"value": 100, "asof": "2026-11-03", "change_pct": 1, "label": "Example index"}

    def test_the_strip_stands_when_only_shares_or_only_indices_are_there(self):
        shares = board_page.market_shelf({"indices": {}, "equities": {"TEST": self.QUOTE}, "strip_equities": ["TEST"]})
        self.assertIn('data-mkt="e:TEST"', shares)
        self.assertIn('data-mkt="i:spx"', board_page.market_shelf({"indices": {"spx": self.QUOTE}}))
        for nothing in ({"indices": {}, "equities": {}}, {}):
            self.assertIn("Not available today.", board_page.market_shelf(nothing))

    def test_a_price_carried_forward_says_so_and_has_room_for_the_words_when_it_is_fresh(self):
        for stale in (False, True):
            quote = dict(self.QUOTE, stale=stale)
            strip = board_page.market_shelf({"indices": {"spx": quote}})
            fold = board_page.price_words("Example", {"equities": {"TEST": quote}}, TICKERS["entities"])
            for shown in (strip, fold):
                self.assertEqual("previous close carried forward" in shown, stale)
                self.assertRegex(shown, r"<i>[^<]*</i>")

    def test_a_share_names_its_currency_and_an_empty_quote_no_price(self):
        self.assertIn("<b>$100.00</b>", board_page.price_words("Example", {"equities": {"TEST": self.QUOTE}}, TICKERS["entities"]))
        for quote in (dict(self.QUOTE, value=None), {"value": None}):
            self.assertIn("no price today", board_page.price_words("Example", {"equities": {"TEST": quote}}, TICKERS["entities"]))
            self.assertIn("no price today", board_page.market_shelf({"equities": {"TEST": quote}, "strip_equities": ["TEST"]}))

    def test_only_an_older_price_names_its_date_in_the_strip(self):
        for date, said in (("2026-11-03", "from 3 Nov"), ("2026-11-04", ""), ("", "")):
            strip = board_page.market_shelf({"indices": {"spx": dict(self.QUOTE, asof=date), "new": dict(self.QUOTE, asof="2026-11-04")}})
            self.assertEqual(re.search(r'data-mkt="i:spx".*?<i>([^<]*)</i>', strip).group(1), said)

    def test_no_listing_and_no_coverage_are_two_different_things(self):
        said = lambda ent: text(board_page.price_words("Example", {}, {"Example": ent}))
        self.assertEqual(said({"ticker": None, "private": "privately held"}), "Not on a stock exchange: privately held.")
        # A remark without source and date does not stand beside a fact.
        self.assertEqual(said({"ticker": None, "private": "privately held; IPO window reported slipped to 2027"}), "Not on a stock exchange: privately held.")
        self.assertEqual(said({"ticker": None}), "Not on a stock exchange.")
        self.assertEqual(said({"ticker": None, "uncovered": "listed in Hong Kong and Shanghai; not reachable on this data tier"}),
                         "Listed, but not covered here: listed in Hong Kong and Shanghai; the board's source of prices does not reach it.")
        self.assertEqual(said({"ticker": "GONE"}), "")
        self.assertNotIn("Share price", news_row(item()))


if __name__ == "__main__":
    unittest.main()
