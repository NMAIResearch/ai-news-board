"""A few captured words are not a read article: no finding may rest on them."""
import unittest

import build
import label_items as labels
from board_checks import (MIN_ARTICLE_CHARS, BoardIntegrityError, has_readable_article,
                          unreadable_reason, validate_board)


def record(chars, spans=()):
    return {"fetch": "ok", "n_chars": chars, "spans": list(spans), "links_scope": "article",
            "content_hash": "body", "evidence_hash": "spans"}


def item(**changes):
    return dict({"headline": "Teaser only", "denominator_stated": "n/a", "entity": "",
                 "evidence_method": "rule", "evidence_coverage": {"seen": 0, "total": 0},
                 "content_hash": "body", "evidence_hash": "spans", "topics": [],
                 "sources": [{"name": "press.example", "url": "https://press.example/a",
                              "source_type": "trade-press", "source_tier": 3}]}, **changes)


class ShortTextTests(unittest.TestCase):
    def test_a_77_character_teaser_settles_nothing(self):
        value, reason, settled = labels.tier1_denominator(record(77))
        self.assertIsNone(value)
        self.assertFalse(settled)
        self.assertIn("too little text was read: 77 characters", reason)

    def test_the_floor_is_the_same_on_both_sides(self):
        self.assertFalse(has_readable_article(record(MIN_ARTICLE_CHARS - 1)))
        self.assertTrue(has_readable_article(record(MIN_ARTICLE_CHARS)))
        self.assertEqual(labels.tier1_denominator(record(MIN_ARTICLE_CHARS))[0], "n/a")

    def test_the_build_refuses_a_label_that_rests_on_a_teaser(self):
        tiers = {"trade-press": {"tier": 3}}
        spans = {"https://press.example/a": record(77)}
        with self.assertRaisesRegex(BoardIntegrityError, "rests on 77 characters"):
            validate_board([item()], spans, {}, {}, tiers)
        spans = {"https://press.example/a": record(800)}
        self.assertEqual(validate_board([item()], spans, {}, {}, tiers), 1)

    def test_the_card_says_that_too_little_was_read(self):
        marked = item()
        labels.mark_unreadable(marked, record(77))
        card = build.item_card(marked, {}, spans={"https://press.example/a": record(77)})
        self.assertIn("Numbers: not assessed, too little text was read", card)
        self.assertNotIn("none found", card)
        self.assertIn("Links not checked", card)
        self.assertNotIn("No cited source found", card)

    def test_links_are_called_unchecked_unless_the_article_itself_was_searched(self):
        for rec, checked in ((record(800), True), (dict(record(800), links_scope="main"), False),
                             (dict(record(800), fetch="http-403"), False)):
            card = build.item_card(item(), {}, spans={"https://press.example/a": rec})
            self.assertEqual("No cited source found" in card, checked)
            self.assertEqual("Links not checked" in card, not checked)

    def test_the_reason_for_unchecked_links_agrees_with_the_drawer_beneath_it(self):
        for rec, reason, drawer in (
                (None, "no copy of the article is stored.", "no stored article"),
                (dict(record(800), fetch="http-403"), "the article was not fetched.", "article not fetched (http-403)"),
                (dict(record(0), fetch="timeout"), "the article was not fetched.", "article not fetched (timeout)"),
                (record(77), "too little of the article was read.", "too little text was read: 77 characters")):
            with self.subTest(reason=drawer):
                self.assertEqual(build.links_unchecked(rec), reason)
                self.assertIn(drawer, unreadable_reason(rec))


if __name__ == "__main__":
    unittest.main()
