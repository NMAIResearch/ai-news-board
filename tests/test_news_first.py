"""The news comes first: what stands before the first headline, and what folds on a phone."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

import build
from test_landing_alignment import render_page

VOID = {"input", "br", "meta", "img", "link", "hr"}


class Ancestors(HTMLParser):
    """The ids and classes of every element that holds a wanted one."""
    def __init__(self, page):
        super().__init__()
        self.open, self.holders = [], {}
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        names = (dict(attrs).get("class") or "").split() + [dict(attrs).get("id") or ""]
        above = {name for _, held in self.open for name in held}
        for name in names:
            self.holders.setdefault(name, above)
        if tag not in VOID:
            self.open.append((tag, names))

    def handle_endtag(self, tag):
        while self.open and self.open.pop()[0] != tag:
            pass


def run_script(script, runner):
    out = subprocess.run(["node", "-e", runner.replace("SCRIPT", script)], capture_output=True, text=True,
                         check=True, timeout=10)
    return json.loads(out.stdout)


class NewsFirstTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = render_page()
        cls.held = Ancestors(cls.page).holders

    def test_search_stays_in_view_and_every_filter_folds(self):
        self.assertNotIn("filters", self.held["q"])
        for name in ("count", "conflictonly", "tiertoggle", "btn-digest", "btn-audit", "f-topic", "f-tier",
                     "filter-chip"):
            self.assertIn("filters", self.held[name], name)
        for panel in re.findall(r"<details[^>]*data-wide-open[^>]*>", self.page):
            self.assertNotRegex(panel, r"\sopen\b")
        self.assertEqual(len(re.findall(r"<details[^>]*data-wide-open", self.page)), 2)

    def test_only_the_note_on_the_labels_stands_between_the_heading_and_the_news(self):
        between = self.page.split(">Latest</h2>", 1)[1].split('<article class="card"', 1)[0]
        self.assertIn("The labels about numbers are made by machine.", between)
        self.assertEqual(between.count("<p"), 2)    # the note, and the hidden 'No items match'
        self.assertGreater(self.page.index('<details id="method"'), self.page.index('class="feedgrid"'))
        self.assertIn('<a href="#method">', between)

    def test_on_a_phone_the_summary_cards_stand_right_after_the_news_for_eye_and_keyboard(self):
        # Written twice, and the styles show one: an order set by styles alone leaves the keyboard behind.
        above, after = (m.start() for m in re.finditer('<div class="exec-strip ', self.page))
        self.assertLess(above, self.page.index(">Latest</h2>"))
        self.assertIn('<article class="card"', self.page[self.page.index(">Latest</h2>"):after])
        self.assertLess(after, self.page.index(">Anchored examples "))
        self.assertNotIn('<article class="card"', self.page[after:self.page.index(">Anchored examples ")])
        self.assertNotRegex(self.page, r"\.(exec-strip|main)[^{}]*\{[^}]*\border:")
        self.assertIn("\n.exec-strip.after-news{display:none!important}", self.page)
        narrow = self.page.split("@media(max-width:850px){", 1)[1].split("\n", 1)[0]
        self.assertIn(".exec-strip.above-news{display:none!important}.exec-strip.after-news{display:grid!important;"
                      "margin-top:22px!important}",
                      narrow)
        cards = [self.page[start:].split(end, 1)[0].count('<div class="exec-card"')
                 for start, end in ((above, ">Latest</h2>"), (after, ">Anchored examples "))]
        self.assertGreater(cards[0], 0)
        self.assertEqual(*cards)

    def test_the_release_panel_and_the_readme_name_a_copy_in_plain_words(self):
        words = "for example as a smaller or repackaged copy for other hardware."
        readme = re.sub(r"\s+", " ", (Path(build.HERE) / "README.md").read_text(encoding="utf-8"))
        for text in (self.page, readme):
            self.assertIn("one model can appear more than once, " + words, text.lower())
            self.assertNotIn("GGUF or FP8", text)

    def test_the_method_keeps_the_plain_words_and_the_owner_note_without_the_tiers(self):
        self.assertIn("method", self.held["owner-note"])
        self.assertNotIn("tierui", self.held["owner-note"])
        self.assertEqual(self.page.count("It does not say what is true."), 1)

    def test_the_method_says_each_limit_once(self):
        method = self.page.split('<details id="method"', 1)[1].split('<table', 1)[0]
        self.assertEqual(method.count("It does not grade the story or its publisher."), 1)
        for repeat in ("not a trust score", "not a truth or quality verdict", "Claim tiers are withheld",
                       "A numeric claim tier appears", "shows where a claim is weak"):
            self.assertNotIn(repeat, method)
        self.assertIn("Research Protocol intake", method)
        self.assertIn("article-linked primaries", method)

    def test_on_a_phone_the_harness_link_and_the_word_latest_make_room_for_the_news(self):
        phone = self.page.split("@media(max-width:620px){body{", 1)[1].split("\n", 1)[0]
        self.assertIn(".nav-bar-row .harness-jump{display:none}.below-news .harness-jump{display:inline-flex}",
                      phone)
        self.assertIn(".latest-head{position:absolute;", phone)
        self.assertIn("\n.below-news .harness-jump{display:none}", self.page)
        beside, below = (m.start() for m in re.finditer('<a class="harness-jump"', self.page))
        news = self.page.index('class="feedgrid"')
        self.assertLess(beside, news)
        self.assertGreater(below, news)

    def test_the_disclosure_claims_no_review_of_a_page_made_each_day(self):
        self.assertIn("AI disclosure: AI models helped to make this page. The author directs the work.", build.ABOUT_HTML)
        self.assertNotIn("by the author", build.ABOUT_HTML)
        self.assertNotIn("the maker is", self.page)

    def test_the_page_links_its_code_and_keeps_its_disclosure(self):
        box = self.page.split('class="freshness-strip"', 1)[1].split("</details>", 1)[0]
        for words in ("AI disclosure:", "News feed", "Page built", f'href="{build.CODE_URL}"',
                      f'href="{build.CODE_URL}#for-the-maintainer"'):
            self.assertIn(words, box)
        self.assertIn("## For the maintainer", (Path(build.HERE) / "README.md").read_text(encoding="utf-8"))

    def test_the_tab_has_the_name_of_the_page_title(self):
        tab = re.search(r'data-target="tab-radar">([^<]+)<', self.page).group(1).strip()
        self.assertEqual(tab, "Sovereign Watch")
        self.assertIn(tab, re.search(r"<title>(.*?)</title>", self.page).group(1))

    def test_every_tier_box_says_what_the_tier_is(self):
        for tier in re.findall(r'class="f-tier" value="(\d)"', self.page):
            self.assertIn(f"</span>Tier {tier}: {build.SOURCE_TIER[int(tier)]}</label>", self.page)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required to run the page's scripts")
    def test_the_panels_open_on_a_wide_window_only(self):
        script = re.search(r"<script>(.*?)</script>", build.WIDE_OPEN_SCRIPT, re.S).group(1)
        self.assertIn(script, self.page)
        seen = run_script(script, """
const seen = [];
for (const matches of [false, true]) {
  const panel = {}; let change; const wide = {matches, addEventListener: (_, f) => { change = f; }};
  const window = {matchMedia: () => wide}, document = {querySelectorAll: () => [panel]};
  SCRIPT
  seen.push(panel.open); wide.matches = !matches; change(); seen.push(panel.open);
}
process.stdout.write(JSON.stringify(seen));""")
        self.assertEqual(seen, [False, True, True, False])


class RadarFilterTests(unittest.TestCase):
    ALERTS = [("European Union", "1"), ("United States", "4"), ("United States", "5"),
              ("United Kingdom", "unassessed"), ("European Union", "5")]

    def test_the_state_of_the_last_sweep_stays_in_view(self):
        page = render_page()
        banner = page.split("Global AI Regulatory Radar</h3>", 1)[1].split("<details", 1)[0]
        self.assertRegex(banner, r"Last sweep: \d{4}-\d\d-\d\d \d\d:\d\d UTC; status: \w+")
        self.assertIn("Machine output is not a legal finding.", banner)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required to run the page's scripts")
    def test_priority_and_region_buttons_work_together(self):
        page = render_page()
        script = re.search(r"\(function\(\)\{\s*var box=document.getElementById\('radar-filter'\);.*?\}\)\(\);",
                           page, re.S).group()
        chips = [(m[0], m[1], "active" in m[2]) for m in (
            (a, b, c) for c, a, b in re.findall(
                r'<button type="button" class="(radar-chip[^"]*)" data-radar="(\w+)" data-values="([^"]*)"', page))]
        seen = run_script(script, """
const node = attrs => { const names = new Set(attrs.on ? ['active'] : []); let click; return {style: {},
  getAttribute: k => attrs[k] ?? null, setAttribute: (k, v) => { attrs[k] = v; }, press: () => click(),
  addEventListener: (_, f) => { click = f; },
  classList: {contains: n => names.has(n), toggle: (n, on) => { on ? names.add(n) : names.delete(n); }}}; };
const cards = ALERTS.map(([jur, pri]) => node({'data-jur': jur, 'data-pri': pri}));
const chips = CHIPS.map(([kind, values, on]) => node({'data-radar': kind, 'data-values': values, on}));
const count = {}, box = {hidden: true, querySelectorAll: () => chips};
const document = {getElementById: id => id === 'radar-count' ? count : box, querySelectorAll: () => cards};
SCRIPT
const shown = () => cards.flatMap((c, i) => c.style.display === 'none' ? [] : [i]);
const press = (kind, values) => { chips.find(c => c.getAttribute('data-radar') === kind &&
  c.getAttribute('data-values') === values).press(); return shown(); };
process.stdout.write(JSON.stringify([box.hidden, shown(), count.textContent, press('jur', 'European Union'),
  press('pri', '5'), press('jur', ''), press('pri', 'unassessed'), press('pri', '')]));"""
                          .replace("ALERTS", json.dumps(self.ALERTS)).replace("CHIPS", json.dumps(chips)))
        self.assertEqual(seen, [False, [0, 1, 3], "3 of 5 documents shown", [0], [4], [2, 4], [3], [0, 1, 2, 3, 4]])

    def test_the_radar_opens_with_the_documents_nobody_assessed(self):
        label, values = build.RADAR_PRIORITIES[0]
        self.assertIn("unassessed", values.split())
        self.assertIn("not assessed", label)

    def test_every_document_is_reached_by_a_button(self):
        page = render_page()
        reached = {v for _, values in build.RADAR_PRIORITIES for v in values.split()}
        self.assertLessEqual(set(re.findall(r'class="radar-card" data-pri="(\w+)"', page)), reached)


if __name__ == "__main__":
    unittest.main()
