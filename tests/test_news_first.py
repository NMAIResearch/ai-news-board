"""The news comes first: what stands before the first headline, what folds, and where everything else is found."""
from html.parser import HTMLParser
import re
import unittest

import board_page
import build
from page_parts import NODE, ROOT, build_page, in_browser, item, news_row, place, render_page, rules, stored, text
from test_page_dates import alert

VOID = {"input", "br", "meta", "img", "link", "hr"}


class Ancestors(HTMLParser):
    """The ids and classes of every element that holds a wanted one, and the ids in the order of the page."""
    def __init__(self, page):
        super().__init__()
        self.open, self.holders, self.ids = [], {}, []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        names = (attrs.get("class") or "").split() + [attrs.get("id") or ""]
        above = {name for _, held in self.open for name in held}
        for name in names:
            self.holders.setdefault(name, above)
        if attrs.get("id"):
            self.ids.append(attrs["id"])
        if tag not in VOID:
            self.open.append((tag, names))

    def handle_endtag(self, tag):
        while self.open and self.open.pop()[0] != tag:
            pass


class NewsFirstTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = render_page()
        cls.tree = Ancestors(cls.page)
        cls.held = cls.tree.holders

    def test_search_stays_in_view_and_every_filter_but_the_topics_folds(self):
        self.assertNotIn("more", self.held["q"])
        self.assertIn("bar", self.held["q"])
        for name in ("conflictonly", "topic", "f-kind"):
            self.assertIn("more", self.held[name], name)
        self.assertIn('<details class="more">', self.page)                        # closed as written
        self.assertEqual(re.findall(r'data-topics="[^"]*" aria-pressed="\w+">([^<]+)<', self.page),
                         ["All", "Models", "Power and chips", "Law and policy", "Work and cost"])
        places = re.findall(r'<a href="#\w+">(\w+) <span data-n', self.page)
        self.assertEqual(places, ["News", "Rules", "Models", "More"])

    def test_no_fold_stands_open_before_a_reader_opens_it(self):
        self.assertIsNone(re.search(r"<details[^>]*\sopen\b", self.page))

    def test_only_the_note_on_the_labels_stands_between_the_filters_and_the_news(self):
        news = place(self.page, "news")
        between = news.split("</details>", 1)[1].split('<li class="n"', 1)[0]
        self.assertIn("The labels are made by machine. No person has checked them, unless the details say \"human checked\".", between)
        self.assertEqual(between.count("<p"), 3)            # the count of the filters, the note, and the hidden "No items match"
        self.assertGreater(self.page.index('<details class="method" id="method">'), self.page.index('<li class="n"'))
        self.assertIn('<a href="#method">How it works</a>', self.page.split('<div class="bar">', 1)[0])

    def test_what_stands_beside_the_news_follows_it_for_eye_and_keyboard(self):
        # On a phone it lies below the news. An order set by styles alone would leave the keyboard behind.
        news = place(self.page, "news")
        self.assertGreater(news.index('<aside class="side"'), news.rindex('<li class="n"'))
        self.assertIsNone(re.search(r"[{;]\s*order:", self.page))

    def test_a_row_has_one_mark_and_at_most_one_more_sign(self):
        rows = place(self.page, "news").split('<li class="n"')[1:]
        self.assertEqual(len(rows), len(self.tree_items()))
        for row in rows:
            line = row.split("<summary>", 1)[1].split("</summary>", 1)[0]
            self.assertEqual(line.count('<span class="k k'), 1)
            self.assertLessEqual(line.count('class="sign"'), 1)
            self.assertNotRegex(line, r"[$£€%]")                                 # no price in the line

    @staticmethod
    def tree_items():
        return build.load_json(ROOT / "feed_items.json")["items"]

    def test_the_further_sign_comes_only_when_it_changes_the_headline(self):
        sign = lambda it, **rec: re.findall(r'class="sign">([^<]*)<', news_row(it, ev={"https://press.example/a": rec}))
        alone = "a number with nothing to compare it with"
        self.assertEqual(sign(item(headline="AI writes 90% of the code")), [alone])
        self.assertEqual(sign(item(headline="A chip that is 10x faster")), [alone])
        self.assertEqual(sign(item(headline="AI writes 90% of the code", denominator_stated="partial")), [])
        for name in ("GPT-6.2 arrives", "OS3 is here", "What 2026 brought", "Five things to know"):
            self.assertEqual(sign(item(headline=name)), [], name)
        self.assertEqual(sign(item(), claim_tier=5), ["reports on its owner"])
        own = item(sources=[{"name": "maker.example", "url": "https://press.example/a", "source_type": "vendor-own", "source_tier": 5}])
        self.assertEqual(sign(own, claim_tier=5), [])                            # the mark says it already
        self.assertEqual(sign(item(headline="AI writes 90% of the code", rating="caution"), claim_tier=5), ["track record: caution"])

    def test_the_models_and_the_readme_name_a_copy_in_plain_words(self):
        words = "for example as a smaller or repackaged copy for other hardware."
        readme = re.sub(r"\s+", " ", (ROOT / "README.md").read_text(encoding="utf-8"))
        for said in (self.page, readme):
            self.assertIn("one model can appear more than once, " + words, said.lower())
            self.assertNotIn("GGUF or FP8", said)

    def test_the_method_keeps_the_plain_words_and_the_owner_note_without_the_classes(self):
        for plain in (False, True):
            method = render_page(plain).split('id="method"', 1)[1]
            self.assertRegex(text(method), "Who owns the source (?:\\d+ of these items say|No item of this feed shows)")
            self.assertEqual(method.count("It does not say what is true."), 1)
            self.assertEqual("The five marks" in method, not plain)

    def test_the_method_says_each_limit_once(self):
        method = self.page.split('id="method"', 1)[1].split("<table", 1)[0]
        self.assertEqual(method.count("It does not grade the story or its publisher."), 1)
        self.assertEqual(self.page.count("Each part says what it cannot show."), 1)
        for repeat in ("not a trust score", "not a truth or quality verdict", "Claim tiers are withheld",
                       "A numeric claim tier appears", "shows where a claim is weak"):
            self.assertNotIn(repeat, method)
        self.assertIn("The class of a source never accepts, rejects or ranks a claim.", method)
        self.assertIn("A link is not treated as proof that the document supports the headline.", method)

    def test_the_disclosure_claims_no_review_of_a_page_made_each_day(self):
        said = ("AI disclosure: AI models helped to make this page. The author directs the work. Machine and human evidence methods are "
                "identified for each item.")
        self.assertEqual(self.page.count(said), 1)
        self.assertNotIn("by the author", said)
        self.assertNotIn("the maker is", self.page)

    def test_the_foot_links_the_code_and_keeps_disclosure_and_conflict_in_view(self):
        foot = self.page.split("</details>\n<p>AI disclosure:", 1)[1].split("</footer>", 1)[0]           # outside every fold
        for words in ("Page built", f'href="{board_page.CODE_URL}"', f'href="{board_page.CODE_URL}#for-the-maintainer"', "CC BY 4.0",
                      "Conflict of interest: An Anthropic model made this page and its wording, and helped to build the original method and tiers.",
                      "An OpenAI model later changed the matching, the tiers and the record of sources.", "A Google model read a draft of this page before it went live.",
                      "All three companies are subjects on this board, so this is a direct conflict for each of them.",
                      "none of them is an independent check on its own company", "Corrections welcome on any judgement here"):
            self.assertIn(words, foot)
        self.assertIn("## For the maintainer", (ROOT / "README.md").read_text(encoding="utf-8"))

    def test_the_rules_carry_the_name_of_the_page_title(self):
        heading = re.search(r"<h2>([^<:]+):", place(self.page, "rules")).group(1)
        self.assertEqual(heading, "Sovereign Watch")
        for where in ("title", "h1"):
            self.assertIn(heading, re.search(rf"<{where}>(.*?)</{where}>", self.page).group(1))

    def test_every_class_says_what_it_is(self):
        key = text(self.page.split("<h3>The five marks</h3>", 1)[1].split("</ul>", 1)[0])
        for tier, word in board_page.CLASS_WORD.items():
            self.assertIn(f"{word} Class {tier}. {board_page.CLASS_SAYS[tier]}", key)
        for tier, word in re.findall(r'class="f-kind" value="(\d)" checked><span class="k k\d">([^<]+)<', self.page):
            self.assertEqual(word, board_page.FILTER_WORD[int(tier)])
        self.assertIn("not classified", board_page.FILTER_WORD[3])                      # a filter names everything that it holds
        self.assertEqual(self.page.count("A source has a class: from 1, an official record, to 5, a company or a press office with its own news."), 1)
        self.assertEqual(self.page.count("Priority 1 matters most for AI rules, 5 the least."), 1)

    def test_beside_the_news_stand_only_notices_that_matter_and_the_line_says_the_rule(self):
        records = [alert(f"2026-11-{day:02}", url=f"https://rules.example/{day}", title=title, substantive_priority=priority,
                         **({} if priority else {"evaluation_method": "unassessed", "model": None}))
                   for day, title, priority in ((20, "A civil rights meeting", 4), (19, "A wage rule", 3), (18, "A duty that binds", 1),
                                                (17, "A proposal", 2), (16, "Deepfake detection", None), (15, "Holiday closing", None),
                                                (14, "AI in a survey form", 5), (13, "Guidelines on AI", 3), (12, "Using Claude at work", 4))]
        page = build_page(files={"regulatory_alerts.json": records})
        beside = page.split('<aside class="side"', 1)[1].split("</aside>", 1)[0].split("New models", 1)[0]
        self.assertEqual(re.findall(r'noreferrer">([^<]+)</a>', beside),
                         ["A duty that binds", "A proposal", "Deepfake detection", "Guidelines on AI", "Using Claude at work"])
        self.assertIn("Only what a machine gave priority 1 or 2, and titles that speak of AI unless they were judged the lowest.", beside)
        for record in records:
            self.assertIn(f">{record['title']}</a>", place(page, "rules"))

    def test_words_that_only_look_like_ai_do_not_count(self):
        for title in ("EU ban on AI 'nudification' apps", "Updated Super Intelligence Risk Management", "Use of ChatGPT in schools", "Gemini 4 in public offices"):
            self.assertTrue(board_page.ABOUT_AI.search(title), title)
        for title in ("Aid to the Republic of Haiti", "Gemini Trust Company", "Said the Chair", "Air quality", "claude monet exhibition"):
            self.assertIsNone(board_page.ABOUT_AI.search(title), title)


class AddressTests(unittest.TestCase):
    OLD = ("method", "tab-news", "tab-radar", "tab-reference", "tab-harnesses", "watch-upcoming")

    @classmethod
    def setUpClass(cls):
        cls.page = render_page()
        cls.ids = Ancestors(cls.page).ids

    def test_every_address_exists_once_the_old_ones_too(self):
        self.assertEqual(len(self.ids), len(set(self.ids)))
        for name in (*self.OLD, "news", "rules", "models", "more"):
            self.assertIn(name, self.ids)
        prices = stored("data/market.json")
        self.assertEqual("mktstrip" in self.ids, bool(prices.get("indices") or prices.get("equities")))        # no prices, no strip
        for target in re.findall(r'href="#([^"]+)"', re.sub(r"<script>.*?</script>", "", self.page, flags=re.S)):
            self.assertIn(target, self.ids)
        for name in ("latest.txt", "AI_OUTLOOK.ics", "watch_calendar.json"):
            self.assertIn(f'href="{name}"', self.page)
            self.assertTrue((ROOT / name).is_file())

    def test_without_the_script_everything_stands_in_the_page(self):
        style = self.page.split("<style>", 1)[1].split("</style>", 1)[0]
        for names, body in re.findall(r"([^{}]+)\{([^{}]*display:none[^{}]*)\}", style):
            for name in names.split(","):
                self.assertRegex(name.strip(), r"^(\[hidden\]|\.js |html:not\(\.js\) \.js-only|.*(::-webkit-details-marker|:empty|\.nav-vault|thead)|\.site-header|\.bar|\.pick|\.skip-link)", name)
        self.assertNotIn('class="js', self.page.split("<script>", 1)[0])
        for part in ("news", "rules", "models", "more"):
            self.assertRegex(self.page, rf'<section class="place" id="{part}" aria-label="\w+">')
        self.assertIn('class="pick js-only"', self.page)
        self.assertIn('class="search js-only"', self.page)
        self.assertIn('<div class="js-only" id="radar-filter">', self.page)

    def test_descriptions_for_machines_stay(self):
        head = self.page.split("</head>", 1)[0]
        for part in ('<link rel="canonical" href="https://nmairesearch.com/ai-news-board/">', '<link rel="alternate" type="text/plain" href="latest.txt"',
                     '<meta name="description" content="AI news with the kind of each source, new AI rules and notices from governments,', '<html lang="en-GB">'):
            self.assertIn(part, head)

    @unittest.skipUnless(NODE, "Node.js is required to run the page's scripts")
    def test_each_address_opens_its_place_and_every_fold_above_it(self):
        want = {"news": "news", "rules": "rules", "models": "models", "more": "more", "tab-radar": "rules", "tab-reference": "more", "tab-harnesses": "more",
                "watch-upcoming": "more", "archive": "more", "method": "news", "nowhere": "news", "%E0%A4%A": "news", "": "news"}
        for name, where in want.items():
            with self.subTest(address=name):
                seen = in_browser(self.page, f"""
const e = id({name!r}); const folds = []; for (let b = e; b; b = b.parentElement) if (b.tagName === 'DETAILS') folds.push(b.open);
return [root.getAttribute('data-place'), all('.places a').filter(a => a.hasAttribute('aria-current')).map(a => a.getAttribute('href')), folds.every(Boolean)];""", hash="#" + name)
                self.assertEqual(seen, [where, ["#" + where], True])

    @unittest.skipUnless(NODE, "Node.js is required to run the page's scripts")
    def test_the_bar_changes_the_place_and_the_address_and_the_way_back_works(self):
        seen = in_browser(self.page, """
const tab = n => all('.places a').find(a => a.getAttribute('href') === n), now = () => [root.getAttribute('data-place'), location.hash], out = [];
const e = tab('#rules').click(); out.push(now(), e.stopped); tab('#models').click(); out.push(now());
location.hash = '#rules'; listeners.popstate.forEach(f => f()); out.push(now()); return out;""")
        self.assertEqual(seen, [["rules", "#rules"], True, ["models", "#models"], ["rules", "#rules"]])


class RadarFilterTests(unittest.TestCase):
    ALERTS = [("European Union", 1), ("United States", 4), ("United States", 5), ("United Kingdom", None), ("European Union", 5)]

    @classmethod
    def setUpClass(cls):
        records = [alert(f"2026-11-{20 - i}", url=f"https://rules.example/{i}", title=f"Notice {i}", jurisdiction=where, substantive_priority=priority,
                         **({} if priority else {"evaluation_method": "unassessed", "model": None})) for i, (where, priority) in enumerate(cls.ALERTS)]
        cls.made_up = build_page(files={"regulatory_alerts.json": records})

    def test_the_state_of_the_last_sweep_stays_in_view(self):
        intro = place(render_page(), "rules").split("<details", 1)[0]
        self.assertRegex(intro, r"Last sweep: \d{4}-\d\d-\d\d \d\d:\d\d UTC; status: \w+")
        self.assertIn("Machine output is not a legal finding", intro)
        self.assertIn("status: incomplete", rules([], {"last_run_status": "complete"}).split("<details", 1)[0])

    @unittest.skipUnless(NODE, "Node.js is required to run the page's scripts")
    def test_priority_region_and_search_work_together(self):
        seen = in_browser(self.made_up, """
const rows = all('#rules .r'), now = () => rows.flatMap((r, i) => r.hidden ? [] : [i]), said = () => id('radar-count').textContent;
const press = (kind, values) => { all('[data-radar="' + kind + '"]').find(b => b.getAttribute('data-values') === values).click(); return now(); };
return [now(), said(), press('jur', 'European Union'), press('pri', '5'), press('jur', ''), press('pri', 'unassessed'), press('pri', ''),
  (type('notice 2'), now()), id('radar-empty').hidden, (type('nothing'), now()), id('radar-empty').hidden, shown('#rules .day').length, (type(''), now())];""")
        self.assertEqual(seen, [[0, 1, 3], "3 of 5 documents shown", [0], [4], [2, 4], [3], [0, 1, 2, 3, 4], [2], True, [], False, 0, [0, 1, 2, 3, 4]])

    def test_the_rules_open_with_the_documents_nobody_assessed(self):
        label, values = board_page.RADAR_PRIORITIES[0]
        self.assertIn("unassessed", values.split())
        self.assertIn("not assessed", label)
        self.assertIn(f'data-values="{values}" aria-pressed="true">{label}<', render_page())

    def test_every_document_is_reached_by_a_button(self):
        page = render_page()
        reached = {v for _, values in board_page.RADAR_PRIORITIES for v in values.split()}
        found = set(re.findall(r'<li class="r" data-p="(\w+)"', page))
        self.assertTrue(found)
        self.assertLessEqual(found, reached)


if __name__ == "__main__":
    unittest.main()
