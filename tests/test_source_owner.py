"""The owner of an item's source: recorded beside the source, never a tier."""
import contextlib
import html
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.parse

import article_evidence as evidence
import build
from article_evidence import claim_relative_tier, source_ownership

ROOT = Path(__file__).resolve().parent.parent
STAKES = {
    "publisher_owner": {"outlet.example": "Outlet Owner"},
    "platform_owner": {"platform.example": {"platform": "Platform", "owner": "Platform Owner"}},
    "owner_holder": {"Outlet Owner": "Holding Company"},
    "owner_deals": {
        "Outlet Owner": [{"with": ["Model Maker"], "note": "content partnership with Model Maker",
                          "claims": ["C1"]}],
        "Platform Owner": [{"with": ["Model Maker"], "note": "cloud agreement with Model Maker",
                            "claims": ["C2"]}],
    },
    "stakes": {},
}
NO_OWNER = {"kind": None, "owner": None, "holder": None, "platform": None, "author": None,
            "deals": [], "checked": False}


def item(url, **source):
    return {"headline": "Example", "sources": [dict(url=url, source_tier=3, **source)]}


class SourceOwnerTests(unittest.TestCase):
    def test_outlet_item_shows_its_owner(self):
        own = source_ownership(item("https://www.outlet.example/story"), STAKES)
        self.assertEqual((own["kind"], own["owner"], own["holder"]),
                         ("publisher", "Outlet Owner", "Holding Company"))
        self.assertIsNone(own["platform"])
        self.assertIsNone(own["author"])
        self.assertEqual([d["note"] for d in own["deals"]], ["content partnership with Model Maker"])

    def test_platform_item_shows_platform_owner_and_author_apart(self):
        own = source_ownership(item("https://platform.example/someone/1"), STAKES)
        self.assertEqual((own["kind"], own["platform"], own["owner"], own["author"]),
                         ("platform", "Platform", "Platform Owner", "not recorded"))
        named = source_ownership(item("https://platform.example/someone/1", author="A. Writer"),
                                 STAKES)
        self.assertEqual((named["owner"], named["author"]), ("Platform Owner", "A. Writer"))

    def test_platform_item_keeps_its_claim_tier_as_at_the_head(self):
        # Even when the platform's owner is the subject, a platform's owner sets no tier.
        it = item("https://platform.example/someone/1")
        head = {"publisher_owner": STAKES["publisher_owner"], "stakes": {}}
        for entity in ("Platform Owner", "Model Maker"):
            with self.subTest(entity=entity):
                self.assertEqual(claim_relative_tier(it, entity, STAKES),
                                 claim_relative_tier(it, entity, head))
                self.assertEqual(claim_relative_tier(it, entity, STAKES)[:2], (None, "unresolved"))

    def test_deal_note_sets_no_tier(self):
        it = item("https://outlet.example/story")
        without = dict(STAKES, owner_deals={}, owner_holder={})
        self.assertEqual(claim_relative_tier(it, "Model Maker", STAKES),
                         claim_relative_tier(it, "Model Maker", without))
        self.assertEqual(claim_relative_tier(it, "Model Maker", STAKES)[:2], (None, "unresolved"))

    def test_domain_without_recorded_owner_shows_none(self):
        self.assertEqual(source_ownership(item("https://unlisted.example/story"), STAKES), NO_OWNER)
        self.assertEqual(source_ownership(item("https://outlet.example/story"), {}), NO_OWNER)

    def test_evidence_record_carries_the_owner_beside_an_unchanged_tier(self):
        url = "https://outlet.example/story"
        items = [dict(item(url), entity="Model Maker")]
        records = {evidence.FEED: {"items": items}, evidence.SPANS: {}, evidence.TEXTS: {},
                   evidence.STAKES: STAKES}
        with (tempfile.TemporaryDirectory() as directory,
              patch.object(evidence, "load", side_effect=lambda p, default=None: records[p]),
              patch.object(evidence, "OUT", str(Path(directory) / "evidence.json"))):
            record = evidence.compute()[url]
        self.assertEqual(record["ownership"]["owner"], "Outlet Owner")
        self.assertEqual((record["claim_tier"], record["claim_relationship"]), (None, "unresolved"))

    def test_board_stake_map_keeps_platforms_apart_from_publishers(self):
        stakes = json.loads((ROOT / "stake_map.json").read_text(encoding="utf-8"))
        platforms, publishers = stakes.get("platform_owner", {}), stakes.get("publisher_owner", {})
        self.assertFalse(set(platforms) & set(publishers))
        owners = (set(publishers.values()) | {p["owner"] for p in platforms.values()}
                  | set(stakes.get("owner_holder", {}).values()))
        self.assertLessEqual(set(stakes.get("owner_deals", {})), owners)
        for deals in stakes.get("owner_deals", {}).values():
            for deal in deals:
                self.assertTrue(deal["note"] and deal["with"] and deal["claims"])

    def test_every_deal_carries_a_public_source_for_each_claim(self):
        stakes = json.loads((ROOT / "stake_map.json").read_text(encoding="utf-8"))
        for deals in stakes.get("owner_deals", {}).values():
            for deal in deals:
                with self.subTest(note=deal.get("note")):
                    sources = deal.get("sources") or []
                    self.assertEqual(len(sources), len(deal["claims"]))
                    for url in sources:
                        self.assertTrue(url.startswith("https://") and len(url) > len("https://"))

    def test_owner_checked_names_only_domains_with_a_recorded_owner(self):
        stakes = json.loads((ROOT / "stake_map.json").read_text(encoding="utf-8"))
        owned = set(stakes.get("publisher_owner", {})) | set(stakes.get("platform_owner", {}))
        self.assertTrue(stakes.get("owner_checked"))
        self.assertLessEqual(set(stakes["owner_checked"]), owned)

    def test_record_says_whether_the_owner_rests_on_the_owner_check(self):
        checked = dict(STAKES, owner_checked=["outlet.example"])
        self.assertTrue(source_ownership(item("https://news.outlet.example/story"), checked)["checked"])
        self.assertFalse(source_ownership(item("https://platform.example/someone/1"), checked)["checked"])
        self.assertFalse(source_ownership(item("https://outlet.example/story"), STAKES)["checked"])


class OwnerLineTests(unittest.TestCase):
    def test_outlet_line_names_owner_holder_and_deals(self):
        line = build.owner_line(source_ownership(item("https://outlet.example/story"), STAKES))
        self.assertIn('class="owner-line"', line)
        self.assertIn("Owner: Outlet Owner (parent: Holding Company).", line)
        self.assertIn("Deal of Outlet Owner (owner): content partnership with Model Maker.", line)

    def test_platform_line_keeps_owner_and_author_apart(self):
        line = build.owner_line(source_ownership(item("https://platform.example/someone/1"), STAKES))
        self.assertIn("Platform: Platform, owned by Platform Owner. Author: not recorded.", line)

    def test_owner_name_ending_in_a_full_stop_gets_no_second_one(self):
        platform = dict(NO_OWNER, kind="platform", platform="Platform", owner="Owner Inc.",
                        author="not recorded")
        outlet = dict(NO_OWNER, kind="publisher", owner="Owner Inc.")
        self.assertIn("owned by Owner Inc. Author: not recorded.", build.owner_line(platform))
        self.assertIn("Owner: Owner Inc.</div>", build.owner_line(outlet))
        for line in (build.owner_line(platform), build.owner_line(outlet)):
            self.assertNotIn("..", line)

    def test_no_recorded_owner_gives_no_line(self):
        self.assertEqual(build.owner_line(NO_OWNER), "")
        self.assertEqual(build.owner_line(None), "")

    def test_card_differs_only_by_the_owner_line(self):
        url = "https://outlet.example/story"
        it = dict(item(url), entity="Model Maker", denominator_stated="?")
        it["sources"][0].update(name="Outlet", source_type="trade-press")
        record = {"claim_tier": None, "tier_basis": "no recorded claim relationship"}
        own = source_ownership(it, STAKES)
        with_owner = build.item_card(it, {}, ev={url: dict(record, ownership=own)})
        without = build.item_card(it, {}, ev={url: record})
        self.assertEqual(with_owner.count('class="owner-line"'), 1)
        self.assertNotIn('class="owner-line"', without)
        self.assertIn("claim relationship unresolved: no recorded claim relationship", with_owner)
        self.assertEqual(with_owner.replace(build.owner_line(own), ""), without)

    def test_the_owner_explanation_stands_outside_the_key(self):
        self.assertNotIn("owner line", build.legend())
        self.assertIn("No card on this feed shows who owns its source.", build.owner_note(build.owner_counts([])))


# A deal is shown under the party that made it, the owner or its holder.
PARTY_STAKES = {
    "publisher_owner": {"own-deals.example": "Deal Owner", "both-deals.example": "Owner With Deals"},
    "platform_owner": {"held-platform.example": {"platform": "Held Platform", "owner": "Held Owner"}},
    "owner_holder": {"Held Owner": "Deal Holder", "Owner With Deals": "Holder With Deals"},
    "owner_deals": {
        "Deal Holder": [{"with": ["Model Maker"], "note": "compute agreement with Model Maker (May 2026)",
                         "claims": ["C3"]}],
        "Deal Owner": [{"with": ["Model Maker"], "note": "content licence with Model Maker (June 2025)",
                        "claims": ["C4"]},
                       {"with": ["Device Maker"],
                        "note": "news partnership with Device Maker (November 2026)", "claims": ["C5"]}],
        "Owner With Deals": [{"with": ["Model Maker"],
                              "note": "content licence with Model Maker (June 2025)", "claims": ["C6"]}],
        "Holder With Deals": [{"with": ["Chip Maker"], "note": "cloud agreement with Chip Maker (May 2026)",
                               "claims": ["C7"]}],
    },
    "stakes": {},
}
# The three display fixtures: each source, and its whole owner line, word for word.
PARTY_LINES = {
    # A platform whose owner has a holder with a deal, and no deal of its own.
    "https://held-platform.example/someone/1": (
        "Platform: Held Platform, owned by Held Owner (parent: Deal Holder). Author: not recorded. "
        "Deal of Deal Holder (parent): compute agreement with Model Maker (May 2026)."),
    # An owner with deals of its own.
    "https://own-deals.example/story": (
        "Owner: Deal Owner. Deals of Deal Owner (owner): content licence with Model Maker (June 2025); "
        "news partnership with Device Maker (November 2026)."),
    # An owner and its holder, both with deals.
    "https://both-deals.example/story": (
        "Owner: Owner With Deals (parent: Holder With Deals). Deal of Owner With Deals (owner): "
        "content licence with Model Maker (June 2025). Deal of Holder With Deals (parent): "
        "cloud agreement with Chip Maker (May 2026)."),
}


def line_html(text):
    return (f'<div class="owner-line" style="font-size:12px;color:{build.SLATE};margin:2px 0 4px">'
            f'{text}</div>')


def card_item(url):
    it = dict(item(url), entity="Model Maker", denominator_stated="?")
    it["sources"][0].update(name="Source", source_type="trade-press")
    return it


class DealPartyTests(unittest.TestCase):
    def test_each_deal_in_the_record_names_the_party_that_made_it(self):
        parties = [[d["party"] for d in source_ownership(item(url), PARTY_STAKES)["deals"]]
                   for url in PARTY_LINES]
        self.assertEqual(parties, [["Deal Holder"], ["Deal Owner", "Deal Owner"],
                                   ["Owner With Deals", "Holder With Deals"]])
        deal = source_ownership(item("https://held-platform.example/someone/1"), PARTY_STAKES)["deals"][0]
        self.assertEqual(deal, dict(PARTY_STAKES["owner_deals"]["Deal Holder"][0], party="Deal Holder"))

    def test_whole_owner_line_word_for_word_in_both_builds(self):
        for url, text in PARTY_LINES.items():
            it = card_item(url)
            own = source_ownership(it, PARTY_STAKES)
            self.assertEqual(build.owner_line(own), line_html(text))
            record = {"claim_tier": None, "tier_basis": "no recorded claim relationship", "ownership": own}
            for plain in (False, True):
                with self.subTest(url=url, plain=plain):
                    card = build.item_card(it, {}, plain=plain, ev={url: record})
                    self.assertEqual(card.count('class="owner-line"'), 1)
                    self.assertIn(line_html(text), card)

    def test_a_holders_deal_is_never_under_the_owners_name(self):
        line = build.owner_line(source_ownership(item("https://held-platform.example/x"), PARTY_STAKES))
        self.assertIn("Deal of Deal Holder (parent):", line)
        self.assertNotRegex(line, "Deals? of Held Owner")
        self.assertNotIn("Owner's deals", line)

    def test_a_deal_with_no_recorded_party_is_not_shown(self):
        own = dict(NO_OWNER, kind="publisher", owner="Deal Owner",
                   deals=[{"with": ["Model Maker"], "note": "unattributed deal", "claims": ["C9"]}])
        self.assertEqual(build.owner_line(own), line_html("Owner: Deal Owner."))


    def test_identical_shared_deal_is_preserved_for_both_parties_in_both_modes(self):
        party, parent = "Owner With Deals", "Holder With Deals"
        shared = {"with": ["Model Maker"], "note": "joint programme announced by both", "claims": ["C8"],
                  "sources": ["https://party.example/announcement"]}
        stakes = dict(PARTY_STAKES, owner_deals={party: [shared, dict(shared)], parent: [shared]})
        url = "https://both-deals.example/story"
        own = source_ownership(item(url), stakes)
        self.assertEqual(own["deals"], [dict(shared, party=party), dict(shared, party=parent)])
        case = card_item(url)
        record = {"claim_tier": None, "tier_basis": "no recorded claim relationship", "ownership": own}
        expected = line_html(
            "Owner: Owner With Deals (parent: Holder With Deals). "
            "Deal of Owner With Deals (owner): joint programme announced by both. "
            "Deal of Holder With Deals (parent): joint programme announced by both.")
        for plain in (False, True):
            with self.subTest(plain=plain):
                self.assertIn(expected, build.item_card(case, {}, plain=plain, ev={url: record}))

    def test_github_lines_word_for_word_with_the_boards_own_records(self):
        stakes = json.loads((ROOT / "stake_map.json").read_text(encoding="utf-8"))
        said = ("GitHub announced Anthropic's, Google's and OpenAI's models for GitHub Copilot (October 2024). "
                "Deal of Microsoft (owner): strategic partnership with Anthropic (November 2025).")
        for url, name in (("https://github.com/someone/project", "GitHub"),
                          ("https://geohot.github.io/blog/story.html", "GitHub Pages")):
            line = build.owner_line(source_ownership(item(url), stakes))
            self.assertEqual(html.unescape(line), html.unescape(line_html(
                f"Platform: {name}, owned by Microsoft. Author: not recorded. {said}")))
        # One deal is a deal, with an announcement before it or without.
        self.assertIn("Deal of SpaceX (parent): cloud services agreement with Anthropic for compute (May 2026).",
                      build.owner_line(source_ownership(item("https://twitter.com/a/status/1"), stakes)))

    def test_githubs_announcement_shows_on_githubs_platforms_only(self):
        stakes = json.loads((ROOT / "stake_map.json").read_text(encoding="utf-8"))
        stakes["platform_owner"]["other-platform.example"] = {"platform": "Another Platform", "owner": "Microsoft"}
        for url, shown in (("https://github.com/someone/project", True), ("https://geohot.github.io/blog/story.html", True),
                           ("https://www.microsoft.com/en-us/story", False), ("https://blogs.microsoft.com/story", False),
                           ("https://other-platform.example/post", False)):
            with self.subTest(url=url):
                line = build.owner_line(source_ownership(item(url), stakes))
                self.assertEqual("GitHub announced" in line, shown)
                self.assertIn("Deal of Microsoft (owner): strategic partnership with Anthropic (November 2025).", line)
        for wrong in ([], "GitHub", [None], None):
            entry = dict(stakes["owner_deals"]["Microsoft"][0], platforms=wrong)
            self.assertFalse(evidence.recorded_owner_deal(entry, "Microsoft", labelled=False), wrong)

    def test_every_recorded_deal_is_shown_under_the_right_name(self):
        """Over the real records: no entry is dropped, an announcement names its announcer, and an entry's platforms are
        platforms of the party it is recorded under. Broken copies show that the check sees each fault."""
        stakes = json.loads((ROOT / "stake_map.json").read_text(encoding="utf-8"))
        platforms = stakes["platform_owner"].values()
        names = {*stakes["publisher_owner"].values(), *stakes["owner_holder"], *stakes["owner_holder"].values(),
                 *stakes["owner_deals"], *stakes["entity_domains"], *stakes["aliases"],
                 *(p[key] for p in platforms for key in ("platform", "owner"))}

        def faults(deals):
            out = []
            for party, entries in deals.items():
                for entry in entries:
                    note = entry["note"]
                    if not evidence.recorded_owner_deal(entry, party, labelled=False):
                        out.append((party, note, "dropped"))
                    other = any(note.startswith(name + " ") for name in names - {party})
                    if (other or " announced " in f" {note} ") and "announced_by" not in entry:
                        out.append((party, note, "no announcer"))
                    if not set(entry.get("platforms", [])) <= {p["platform"] for p in platforms if p["owner"] == party}:
                        out.append((party, note, "not its platform"))
            return out

        self.assertGreater(sum(map(len, stakes["owner_deals"].values())), 0)
        self.assertEqual(faults(stakes["owner_deals"]), [])
        said = next(d for d in stakes["owner_deals"]["Microsoft"] if "announced_by" in d)
        plain = {k: v for k, v in said.items() if k not in ("announced_by", "platforms")}
        for entry, fault in ((plain, "no announcer"), (dict(plain, note="GitHub offers new models (June 2026)"), "no announcer"),
                             (dict(said, note="GitHub presented new models (June 2026)"), "dropped"),
                             (dict(said, platforms=["X"]), "not its platform")):
            with self.subTest(note=entry["note"], fault=fault):
                self.assertEqual([f[2] for f in faults({"Microsoft": [entry]})], [fault])

    def test_an_item_without_an_address_has_no_owner(self):
        for url in (None, ""):
            self.assertEqual(source_ownership(item(url), STAKES), NO_OWNER)
            self.assertEqual(claim_relative_tier(item(url), "Model Maker", STAKES)[1], "unresolved")

    def test_an_announcement_is_never_listed_as_a_deal(self):
        entry = {"with": ["Model Maker"], "announced_by": "Platform Maker",
                 "note": "Platform Maker announced a new tool (May 2026)", "claims": ["C8"]}
        deal = {"with": ["Model Maker"], "note": "partnership with Model Maker (June 2026)", "claims": ["C9"]}
        second = dict(deal, note="licence with Model Maker (July 2026)")

        def line(*entries):
            own = {"owner": "Deal Owner", "kind": "publisher", "deals": [dict(e, party="Deal Owner") for e in entries]}
            return build.owner_line(own)

        said = "Owner: Deal Owner. Platform Maker announced a new tool (May 2026)."
        self.assertEqual(line(entry), line_html(said))
        self.assertEqual(line(deal, entry), line_html(
            said + " Deal of Deal Owner (owner): partnership with Model Maker (June 2026)."))
        self.assertEqual(line(entry, deal, second), line_html(
            said + " Deals of Deal Owner (owner): partnership with Model Maker (June 2026); "
                   "licence with Model Maker (July 2026)."))
        # A name that does not open the sentence, or is no name, shows nothing rather than a wrong subject.
        for wrong in ("Another Maker", "", None, ["Platform Maker"]):
            self.assertEqual(line(dict(entry, announced_by=wrong)), line_html("Owner: Deal Owner."))

    def test_malformed_or_crossed_party_and_claim_entries_do_not_render(self):
        party, parent = "Owner With Deals", "Holder With Deals"
        valid = {"with": ["Model Maker"], "note": "bound parent announcement", "claims": ["C8"],
                 "sources": ["https://party.example/announcement"]}
        malformed = [None, dict(valid, note=True), dict(valid, claims="C8"),
                     dict(valid, claims=["C8", "C9"]), dict(valid, sources="https://party.example/announcement"),
                     dict(valid, party=parent, note="crossed party")]
        stakes = dict(PARTY_STAKES, owner_deals={party: malformed, parent: [valid]})
        own = source_ownership(item("https://both-deals.example/story"), stakes)
        self.assertEqual(own["deals"], [dict(valid, party=parent)])
        records = own["deals"] + [None, dict(valid, party="Third Party"), dict(valid, party=party, claims="C8")]
        self.assertEqual(build.owner_line(dict(own, deals=records)),
                         line_html("Owner: Owner With Deals (parent: Holder With Deals). "
                                   "Deal of Holder With Deals (parent): bound parent announcement."))


def board_evidence():
    """The evidence step on the board's own feed and stake map, written to a scratch file."""
    with (tempfile.TemporaryDirectory() as directory,
          patch.object(evidence, "OUT", str(Path(directory) / "evidence.json"))):
        return evidence.compute()


def render_page(plain, records):
    """build.main() on the board's own data, with `records` as its evidence."""
    real = build.load_json

    def load_json(path):
        return records if Path(path).name == "article_evidence.json" else real(path)

    argv = ["build.py", "--plain"] if plain else ["build.py"]
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "index.html"
        with (patch.object(build, "OUT", str(output)), patch("sys.argv", argv),
              patch.object(build, "load_json", side_effect=load_json),
              contextlib.redirect_stdout(io.StringIO())):
            build.main()
        return output.read_text(encoding="utf-8")


def page_items():
    """The board's cards: its anchored examples and its feed."""
    return [it for name in ("items.json", "feed_items.json")
            for it in json.loads((ROOT / name).read_text(encoding="utf-8"))["items"]]


def card_url(it):
    return next((s.get("url", "") for s in it["sources"] if s.get("url")), "")


class OwnerNoteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = board_evidence()
        cls.pages = {plain: render_page(plain, cls.records) for plain in (False, True)}

    def test_both_builds_keep_the_owner_lines_and_show_the_explanation(self):
        owned = sum(1 for it in page_items()
                    if ((self.records.get(card_url(it)) or {}).get("ownership") or {}).get("owner"))
        for plain, page in self.pages.items():
            with self.subTest(plain=plain):
                self.assertEqual(page.count('class="owner-line"'), owned)
                self.assertEqual(page.count('class="owner-note"'), 1)
                note = page.split('class="owner-note"', 1)[1].split("</div>", 1)[0]
                self.assertNotIn("tierui", note)
                # After the feed's heading, so outside the key's panel, which the plain build
                # drops and the tier toggle hides.
                self.assertGreater(page.index('class="owner-note"'), page.index(">Latest</h2>"))

    def test_note_counts_match_an_independent_count(self):
        stakes = json.loads((ROOT / "stake_map.json").read_text(encoding="utf-8"))
        items = json.loads((ROOT / "feed_items.json").read_text(encoding="utf-8"))["items"]
        want = independent_counts(items, self.records, stakes)
        self.assertEqual(build.owner_counts([self.records.get(card_url(it)) for it in items]), want)
        for plain, page in self.pages.items():
            with self.subTest(plain=plain):
                self.assertIn(build.owner_note(want), page)
                latest = page[page.index(">Latest</h2>"):page.index("Anchored examples")]
                self.assertEqual(latest.count('class="owner-line"'), want["lines"])


def independent_counts(items, records, stakes):
    """The note's counts by another route: the owner maps read by domain."""
    checked = set(stakes.get("owner_checked", []))
    tables = (stakes.get("platform_owner", {}), stakes.get("publisher_owner", {}))
    counts = dict.fromkeys(("lines", "registry"), 0)
    for it in items:
        rec = records.get(card_url(it))
        net = urllib.parse.urlsplit(card_url(it)).netloc.replace("www.", "").lower()
        found = [d for table in tables for d in table if net == d or net.endswith("." + d)]
        if not rec or not found:
            continue
        counts["lines"] += 1
        counts["registry"] += not any(d in checked for d in found)
    return counts


def note_html(text):
    return (f'<div class="owner-note" style="font-size:12px;color:{build.SLATE};margin:0 0 12px">'
            f'{text}</div>')


def counted(owner=None, kind="publisher", checked=False, tier=None, basis="not recorded"):
    own = dict(NO_OWNER, kind=kind if owner else None, owner=owner, checked=checked)
    return {"claim_tier": tier, "tier_basis": basis, "ownership": own}


class OwnerCountTests(unittest.TestCase):
    def test_counts_from_the_records_of_the_cards(self):
        records = [
            None,
            counted(),
            counted("Vendor", tier=5, basis="publisher is the subject (Vendor)"),
            counted("Checked Outlet", checked=True,
                    basis="no recorded claim relationship between Checked Outlet and Model Maker"),
            counted("Checked Outlet", checked=True, tier=5,
                    basis="publisher is the subject (Checked Outlet)"),
            counted("Platform Owner", kind="platform", checked=True),
        ]
        self.assertEqual(build.owner_counts(records),
                         {"lines": 4, "registry": 1})

    def test_note_word_for_word(self):
        self.assertEqual(build.owner_note({"lines": 42, "registry": 15}), note_html(
            "42 of these cards say who owns the source and, where there is a record, that owner's deals with "
            "AI companies. When an outlet reports on its own owner, the board grades the story as that owner's "
            "own claim. For 27 of them the owner was checked on 1 December 2026, for the other 15 it comes "
            "from the board's older records."))

    def test_single_card_and_summary_variants(self):
        for lines, registry, first, last in (
            (1, 0, "1 of these cards says who owns the source", "The owner was checked on 1 December 2026."),
            (1, 1, "1 of these cards says who owns the source", "The owner comes from the board's older records."),
            (2, 0, "2 of these cards say who owns the source", "The owners were checked on 1 December 2026."),
            (2, 2, "2 of these cards say who owns the source", "The owners come from the board's older records."),
            (2, 1, "2 of these cards say who owns the source",
             "For 1 of them the owner was checked on 1 December 2026, for the other one it comes from the board's older records."),
        ):
            with self.subTest(lines=lines, registry=registry):
                note = html.unescape(build.owner_note({"lines": lines, "registry": registry}))
                self.assertIn(">" + first, note)
                self.assertIn("own claim. " + last + "</div>", note)

    def test_a_day_with_no_owner_line_reads_zero(self):
        self.assertEqual(build.owner_note(build.owner_counts([])),
                         note_html("No card on this feed shows who owns its source."))


if __name__ == "__main__":
    unittest.main()
