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
        self.assertIn(".exec-strip{grid-template-columns:1fr!important;order:1}", self.page)

    def test_the_method_keeps_the_plain_words_and_the_owner_note_without_the_tiers(self):
        self.assertIn("method", self.held["owner-note"])
        self.assertNotIn("tierui", self.held["owner-note"])
        self.assertEqual(self.page.count("It does not say what is true."), 1)

    def test_the_page_links_its_code_and_keeps_its_disclosure(self):
        box = self.page.split('class="freshness-strip"', 1)[1].split("</details>", 1)[0]
        for words in ("AI disclosure:", "News feed", "Page built", f'href="{build.CODE_URL}"',
                      f'href="{build.CODE_URL}#for-the-maintainer"'):
            self.assertIn(words, box)
        self.assertIn("## For the maintainer", (Path(build.HERE) / "README.md").read_text(encoding="utf-8"))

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


if __name__ == "__main__":
    unittest.main()
