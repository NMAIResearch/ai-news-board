"""The search tells where it found something, a number is what one sees, and nobody is left behind: keyboard, screen reader, missing files."""
from html.parser import HTMLParser
import contextlib
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import board_checks
import board_page
import build
from page_parts import NODE, build_page, context, in_browser, item, news_row, place, render_page, stored, text
from test_page_dates import alert


def notices(*rows):
    return [alert(f"2026-12-{20 - i}", url=f"https://rules.example/{i}", title=title, substantive_priority=p, jurisdiction=where) for i, (title, p, where) in enumerate(rows)]


def board(**files):
    """A small board of made-up things, one of which each search finds in one place only."""
    news = [item(headline=h, date=d, evidence_method="unassessed", denominator_stated="?",
                 sources=[{"name": "press.example", "url": f"https://press.example/{i}", "source_type": "trade-press", "source_tier": 3}])
            for i, (h, d) in enumerate((("Alpha chip", "2026-12-24"), ("Beta model", "2026-12-24"), ("Alpha of old", "2026-10-01")))]
    base = {"feed_items.json": {"fetched": "2026-12-24 18:20 UTC", "items": news},
            "regulatory_alerts.json": notices(("Alpha rule", 5, "United States"), ("Gamma rule", 2, "European Union")),
            "releases.json": {"generated": "2026-12-24 18:21 UTC", "releases": [{"date": "2026-12-24", "model": "Beta 2", "lab": "Lab", "url": "https://m.example/", "evidence": "closed"}],
                              "av_releases": [{"model": "Deltasong", "lab": "Lab", "date": "2026-12-01", "url": "https://s.example/", "kind": "audio"}]}}
    return build_page(files=base | files)


@unittest.skipUnless(NODE, "Node.js is required to run the page's scripts")
class SearchTests(unittest.TestCase):
    STATE = "const now = () => [id('said').textContent, all('#found a').filter(a => !a.hidden).map(a => a.textContent), all('.places span').map(x => x.textContent)];"

    @classmethod
    def setUpClass(cls):
        cls.page = board()

    def test_nothing_here_says_so_and_where_it_is(self):
        said, links, counts = in_browser(self.page, self.STATE + "go('#more'); type('beta'); return now();")
        self.assertEqual(said, "\u201cbeta\u201d: nothing in More. Elsewhere: 1 in News, 1 in Models.")
        self.assertEqual(links, ["1 in News", "1 in Models"])
        self.assertEqual(counts, ["1", "0", "1", "0"])
        self.assertEqual(in_browser(self.page, self.STATE + "go('#more'); type('zzz'); return now()[0];"), "\u201czzz\u201d: nothing in More. Nothing in the other places.")
        self.assertEqual(in_browser(self.page, "go('#more'); type('beta'); return [shown('#more .shelf').length, id('found').hidden, (type(''), shown('#more .shelf').length === all('#more .shelf').length), id('found').hidden];"),
                         [0, False, True, True])

    def test_a_number_is_what_one_sees_and_the_buttons_say_what_they_hide(self):
        seen = in_browser(self.page, self.STATE + """
go('#rules'); type('alpha'); const before = [now(), shown('#rules .r').length, id('found-all').hidden, id('found-all').textContent];
id('found-all').click(); return [before, now(), shown('#rules .r').length, id('found-all').hidden];""")
        (before, visible, hidden, words), after, visible_after, hidden_after = seen
        self.assertEqual(before[2][:3], ["2", "0", "0"])                       # the rule of priority 5 waits behind its button
        self.assertEqual((visible, hidden, words), (0, False, "Show 1 more that the buttons hide"))
        self.assertIn("1 more hidden by the buttons.", before[0])
        self.assertEqual((after[2][:3], visible_after, hidden_after), (["2", "1", "0"], 1, True))

    def test_a_shelf_with_a_hit_opens_and_closes_again(self):
        seen = in_browser(self.page, """const sound = id('sound'), look = () => [sound.open, sound.hidden, id('watch').hidden];
const out = [look()]; type('deltasong'); out.push(look()); type(''); out.push(look()); sound.open = true; type('deltasong'); type(''); out.push(look()); return out;""")
        self.assertEqual(seen, [[False, False, False], [True, False, True], [False, False, False], [True, False, False]])

    def test_a_hit_in_the_older_news_opens_them(self):
        self.assertEqual(in_browser(self.page, "const o = one('.older'), a = o.open; type('of old'); const b = o.open; type(''); return [a, b, o.open];"), [False, True, False])

    def test_it_waits_a_moment_and_speaks_once(self):
        seen = in_browser(self.page, """letters('a'); letters('al'); letters('alpha'); const early = id('said').textContent, waits = waited();
return [early, waits, id('said').textContent.startsWith('\\u201calpha'), all('[role="status"]').length, id('said').getAttribute('role')];""")
        self.assertEqual(seen, ["", [200], True, 1, "status"])

    def test_a_search_from_far_down_comes_up_to_its_result(self):
        self.assertEqual(in_browser(self.page, "type('beta'); const near = moves.length; window.scrollY = 9000; document.querySelector('.head').getBoundingClientRect = () => ({bottom: -8700}); type('alpha'); return [near, moves];"),
                         [0, [300]])

    def test_another_place_tells_its_own_result(self):
        seen = in_browser(self.page, self.STATE + "type('beta'); const a = now()[0]; go('#models'); const b = now()[0]; go('#rules'); return [a, b, now()[0]];")
        self.assertEqual([s.split(".")[0] for s in seen], ["\u201cbeta\u201d: 1 in News", "\u201cbeta\u201d: 1 in Models", "\u201cbeta\u201d: nothing in Rules"])

    def test_a_filter_without_a_search_is_spoken_too(self):
        self.assertEqual(in_browser(self.page, "all('[data-topics]')[1].click(); return [id('said').textContent, id('found').hidden];"), ["0 of 3 items", True])


class Shape(HTMLParser):
    """Headings in their order, and what stands inside each summary."""
    def __init__(self, page):
        super().__init__()
        self.levels, self.inside, self.depth = [], [], 0
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        if re.fullmatch("h[1-6]", tag):
            self.levels.append(int(tag[1]))
        if self.depth and tag != "span":
            self.inside.append(tag)
        self.depth += tag == "summary"

    def handle_endtag(self, tag):
        self.depth -= tag == "summary"


class NobodyLeftBehindTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = render_page()
        cls.body = re.sub(r"<script>.*?</script>|<style>.*?</style>", "", cls.page, flags=re.S)

    def test_a_summary_is_a_button_and_holds_no_link_and_no_heading(self):
        inside = set(Shape(re.sub(r"<!-- generated-watch-start -->.*?<!-- generated-watch-end -->", "", self.body, flags=re.S)).inside)
        self.assertEqual(inside, set())
        shelf = place(self.page, "more").split('id="watch"', 1)[1].split('<details class="shelf"', 1)[0]
        self.assertIn('href="AI_OUTLOOK.ics"', shelf.split("</summary>", 1)[1])                    # the calendar file is reached inside

    def test_headings_go_down_one_step_at_a_time(self):
        levels = Shape(self.body).levels
        self.assertEqual(levels[0], 1)
        self.assertEqual(levels.count(1), 1)
        for before, after in zip(levels, levels[1:]):
            self.assertLessEqual(after, before + 1)

    def test_a_table_that_scrolls_can_be_reached_and_has_a_name(self):
        tables = self.body.count("<table")
        self.assertGreaterEqual(tables, 3)
        self.assertEqual(len(re.findall(r'<div class="scroll" tabindex="0" role="region" aria-label="[^"]+"><table', self.body)), tables)

    def test_new_tabs_are_announced_and_a_dot_is_not_read(self):
        self.assertIn('<p class="sr">Links to other sites open in a new tab.</p>', self.body)
        self.assertIn('.dot::before{content:"\\00b7";content:"\\00b7" / "";', self.page)
        self.assertNotIn("<u>", self.body)

    @unittest.skipUnless(NODE, "Node.js is required to run the page's scripts")
    def test_the_skip_link_leads_to_the_place_that_is_open(self):
        self.assertIn('<a class="skip-link" href="#main">', self.page)
        self.assertIn('<div id="main" tabindex="-1">\n<section class="place" id="news"', self.page)
        self.assertEqual(in_browser(self.page, "const e = one('.skip-link').click(); return [e.stopped, document.activeElement.id, root.getAttribute('data-place'), location.hash];", hash="#rules"),
                         [True, "main", "rules", "#rules"])

    def test_a_whole_place_with_the_focus_gets_no_frame(self):
        self.assertIn("#main:focus,.place:focus{outline:none}", self.page)
        self.assertIn(":focus-visible{outline:3px solid", self.page)

    @unittest.skipUnless(NODE, "Node.js is required to run the page's scripts")
    def test_the_focus_follows_a_jump(self):
        seen = in_browser(self.page, """
const at = () => { const e = document.activeElement; return [e.tagName, e.id || e.parentElement.id, e.getAttribute('tabindex')]; };
go('#method'); const a = at(); go('#rules'); const b = at(); go('#tab-harnesses'); const c = at(); go('#harnesses'); return [a, b, c, at()];""")
        self.assertEqual(seen, [["SUMMARY", "method", None], ["SECTION", "rules", "-1"], ["SPAN", "tab-harnesses", "-1"], ["SUMMARY", "harnesses", None]])


class AddressSafetyTests(unittest.TestCase):
    def test_only_http_and_https_become_links(self):
        for good in ("https://a.example/x?y=1&z=%20#p", "http://a.example", "HTTPS://A.example/"):
            self.assertIn(f'<a href="{board_page.esc(good)}"', board_page.link(good, "T"))
        for bad in ("javascript:alert(1)", " JavaScript:alert(1)", "java\nscript:alert(1)", "data:text/html,<script>1</script>", "file:///etc/passwd", "//a.example/x", "/x", "#",
                    "mailto:a@b.example", "https://", "https:///x", "https://a.example/a b", "https://a.example/\x00", "", " ", None):
            self.assertEqual(board_page.link(bad, "T"), "T", bad)

    def test_no_part_of_the_page_lets_another_address_through(self):
        bad = "javascript:alert(1)"
        feed = {"fetched": "2026-12-24 18:20 UTC", "items": [item(date="2026-12-24", evidence_method="unassessed", denominator_stated="?",
                sources=[{"name": "p", "url": bad, "source_type": "trade-press", "source_tier": 3}])]}
        page = build_page(files={"feed_items.json": feed, "article_evidence.json": {bad: {"source_tier": 3, "fetched": True, "primary_link_examples": [bad], "chain": {
                                     "cites": [{"tier": 3, "url": bad, "entity": "", "name": "n", "headline": "h"}]}}},
                                 "regulatory_alerts.json": [alert("2026-12-24", url=bad, source_capture_url=bad, title="AI rule")],
                                 "releases.json": {"generated": "", "releases": [{"model": "M", "lab": "L", "date": "2026-12-24", "url": bad}], "av_releases": [{"model": "S", "url": ""}]},
                                 "trend_alerts.json": {"targeted_domain_signals": [{"category": "c", "articles": [{"title": "t", "url": bad}]}]},
                                 "upcoming_models.json": {"upcoming": [{"model": "U", "url": "data:text/html,x"}]}})
        body = re.sub(r"<script>.*?</script>", "", page, flags=re.S)
        schemes = {re.split(r"[:#/]", h)[0] for h in re.findall(r'href="([^"]*)"', body)}
        self.assertLessEqual(schemes, {"https", "http", "mailto", "", "latest.txt", "AI_OUTLOOK.ics", "watch_calendar.json"})
        self.assertNotIn('href=""', body)
        for name in ("AI rule", ">M<", ">S ", ">U ", ">t "):
            self.assertIn(name, body)                                                              # the thing itself stays, as plain text


class MissingStoreTests(unittest.TestCase):
    PARTS = {"releases.json": "sound", "market.json": "market", "trend_alerts.json": "signals", "harnesses.json": "harnesses"}

    def test_a_shelf_without_its_file_says_so_in_view(self):
        for name, anchor in self.PARTS.items():
            for empty in (None, {}):
                with self.subTest(store=name, holds=empty):
                    summary = build_page(files={name: empty}).split(f'<details class="shelf" id="{anchor}">', 1)[1].split("</summary>", 1)[0]
                    self.assertIn("Not available today.", summary)

    def test_a_part_of_the_archive_without_its_file_says_so(self):
        for name, part in (("registers.json", "Registers"), ("upcoming_models.json", "Announced models"), ("gov_conflict.json", "Government relationships")):
            with self.subTest(store=name):
                self.assertIn(f"{part}: not available today.", text(build_page(files={name: None}).split('id="archive"', 1)[1]))
        if not board_checks.missing_stores(build.HERE):
            self.assertNotIn("not available today", text(render_page()).lower().replace("the feed is empty or not available today", ""))

    def test_the_evenings_gate_names_every_missing_store(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "data").mkdir()
            for name in board_checks.SHELF_STORES:
                (root / name).write_text('{"a": 1}', encoding="utf-8")
            self.assertEqual(board_checks.missing_stores(root), {})
            (root / "harnesses.json").unlink()
            (root / "data/market.json").write_text("{}", encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                board_checks.report_missing_stores(root)
            self.assertEqual(out.getvalue(), "NOT AVAILABLE TODAY: Market quotes (data/market.json); AI coding tools (harnesses.json)\n")
        self.assertNotRegex(out.getvalue(), r"(?m)^\s*!")                    # a line with ! at its start would stop the evening
        source = (Path(build.HERE) / "board_checks.py").read_text(encoding="utf-8").split("\ndef main():", 1)[1]
        self.assertIn("report_missing_stores(root)", source)
        self.assertIn("report_missing_stores(HERE)", (Path(build.HERE) / "build.py").read_text(encoding="utf-8"))

    def test_a_missing_style_or_script_stops_the_build_and_leaves_the_old_page(self):
        for name in ("board_page.css", "board_page.js"):
            with self.subTest(missing=name), tempfile.TemporaryDirectory() as folder:
                for other in {"board_page.css", "board_page.js"} - {name}:
                    (Path(folder) / other).write_text("x", encoding="utf-8")
                old = Path(folder) / "index.html"
                old.write_text("the old page", encoding="utf-8")
                with patch.object(board_page, "HERE", Path(folder)), patch.object(build, "OUT", str(old)), patch("sys.argv", ["build.py"]):
                    with self.assertRaises(FileNotFoundError):
                        build.main()
                self.assertEqual(old.read_text(encoding="utf-8"), "the old page")

    def test_a_broken_store_still_stops_the_build(self):
        with self.assertRaises(board_checks.BoardIntegrityError):
            build_page(files={"harnesses.json": {"schema_version": 99}})

    def test_empty_fields_break_nothing(self):
        self.assertEqual(board_page.weights({"evidence": "open-weights", "evidence_note": None}), "open weights")
        self.assertEqual(board_page.first_line({"summary": ""}, True), "")
        undated = build_page(files={"feed_items.json": {"fetched": "2026-12-24 18:20 UTC", "items": [item(date="", evidence_method="unassessed", denominator_stated="?")]}})
        self.assertNotIn('<details class="older">', undated)
        self.assertIn("Date not stated", place(undated, "news"))


class SameMeasureTests(unittest.TestCase):
    def fold(self, name, kind="trade-press", tier=3):
        it = item(entity=name, _companies=[name], sources=[{"name": "p", "url": "https://press.example/a", "source_type": kind, "source_tier": tier}])
        return news_row(it, tier_map=stored("tier_map.json"))

    def test_two_interests_stand_under_two_names(self):
        for name in ("Anthropic", "OpenAI", "Google", "Google DeepMind"):
            row = self.fold(name)
            self.assertIn("<dt>Board's own link</dt>", row)
            self.assertIn("<dt>Interest of the subject</dt>", row)
            self.assertIn(" data-c>", row)
        for name in ("Meta", "Nvidia", "Microsoft"):
            row = self.fold(name)
            self.assertNotIn("Board's own link", row)
            self.assertIn("<dt>Interest of the subject</dt>", row)
            self.assertNotIn(" data-c>", row)
        self.assertNotIn("Interest of the subject", self.fold("NIST"))

    def test_on_the_real_page_the_filter_holds_every_item_on_a_maker_and_no_other(self):
        organisations = stored("org_registry.json")
        rows = place(render_page(), "news").split('<li class="n"')[1:]
        by_url = {build.source_url(it): it for it in stored("feed_items.json")["items"]}
        for row in rows:
            it = by_url[re.search(r'<h4 class="hl"><a href="([^"]*)"', row).group(1).replace("&amp;", "&")]
            maker = bool({"Anthropic", "OpenAI", "Google", "Google DeepMind"} & set(build.companies_of(it, organisations)))
            self.assertEqual(" data-c>" in row.split("<h4", 1)[0], maker or bool(board_page.conflict_notes(it)), it["headline"])

    def test_the_counts_at_the_foot_are_those_of_the_live_news(self):
        items, method = stored("feed_items.json")["items"], text(render_page().split('id="method"', 1)[1])
        said = re.search(rf"Sources of the {len(items)} news items ((?:class \d: \d+(?:, )?)+)", method).group(1)
        self.assertEqual(sum(int(n) for n in re.findall(r": (\d+)", said)), sum(len(it["sources"]) for it in items))
        named = re.search(rf"Whom the {len(items)} news items are about (.*?)\. The others have no single subject\.", method).group(1)
        google = sum(it["entity"] in ("Google", "Google DeepMind") for it in items)
        self.assertEqual(re.findall(r"Google[^,]*?(\d+)", named), [str(google)] if google else [])
        self.assertEqual(sum(int(n) for n in re.findall(r" (\d+)(?:,|$)", named)), sum(bool(it["entity"]) for it in items))

    def test_a_withdrawn_assessment_is_not_called_unassessed(self):
        gone = alert("2026-12-20", assessment_withdrawal={"reason": "wrong", "date": "2026-12-21"}, title="AI rule")
        newer = alert("2026-12-22", title="AI rule")
        self.assertEqual(board_page.rank(gone, context()), "assessment withdrawn")
        page = build_page(files={"regulatory_alerts.json": [gone]})
        self.assertIn("assessment withdrawn", page.split('<aside class="side"', 1)[1].split("</aside>", 1)[0])
        self.assertIn("<b>Record of 20 December 2026</b>, assessment withdrawn", build_page(files={"regulatory_alerts.json": [gone, newer]}))

    def test_a_duty_not_found_is_as_unverified_as_one_that_was(self):
        page = build_page(files={"regulatory_alerts.json": [alert("2026-12-20")]})
        self.assertIn("The machine found no new duty for those who run AI systems. Unverified.", page)

    def test_the_examples_name_their_own_span(self):
        days = sorted(build.parse_date(it["date"]) for it in json.loads((Path(build.HERE) / "items.json").read_text())["items"])
        self.assertIn(f"spanning {days[0]:%B %Y} to {days[-1]:%B %Y}.", render_page())


if __name__ == "__main__":
    unittest.main()
