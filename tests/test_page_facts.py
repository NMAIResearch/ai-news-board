"""Nothing that the stores know about an item is missing from its line or its fold, and a page stands when a store does not."""
import html
import re
import unittest

import board_page
import board_words
import build
from page_parts import NODE, build_page, in_browser, item, place, render_page, stored, text

READ = lambda value: re.sub(r"\s+", " ", str(value)).strip()


class EveryFactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = render_page()

    def test_every_news_item_keeps_every_stored_fact(self):
        evidence, tickers, prices = stored("article_evidence.json"), stored("ticker_map.json")["entities"], stored("data/market.json")
        rows = {html.unescape(re.search(r'<h4 class="hl"><a href="([^"]*)"', row).group(1)): row for row in place(self.page, "news").split('<li class="n"')[1:]}
        items = stored("feed_items.json")["items"]
        self.assertEqual(set(rows), {build.source_url(it) for it in items})
        for it in items:
            url, row = build.source_url(it), rows[build.source_url(it)]
            by_hand = it.get("label_source") == "human" or it.get("review_stale")
            line, fold = (text(part) for part in row.split("</summary>", 1))
            rec = evidence.get(url) or {}
            own = rec.get("ownership") or {}
            with self.subTest(headline=it["headline"]):
                self.assertIn(READ(it["headline"]), line)
                for source in it["sources"]:
                    self.assertIn(source["name"], line)
                    self.assertIn(board_page.KIND_WORD.get(source["source_type"], source["source_type"].replace("-", " ")), line)
                    self.assertIn(f'Class {source["source_tier"]} of 5', fold)
                if it["entity"]:
                    self.assertIn("about " + it["entity"], line)
                else:
                    for mention in (it.get("mentions") or [])[:4]:
                        self.assertIn(mention["name"], line)
                self.assertIn(board_page.NUMBERS.get(it["denominator_stated"].lower(), "Not assessed."), fold)
                self.assertEqual("An AI model set this label" in fold, it["evidence_method"] == "local-model" and not by_hand)
                self.assertEqual("A fixed rule set this label" in fold, it["evidence_method"] == "rule" and not by_hand)
                for fact in (own.get("owner"), own.get("holder"), it.get("publisher_topic")):
                    self.assertIn(READ(fact or ""), fold)
                for deal in own.get("deals", []):
                    self.assertIn(READ(deal["note"]), fold)
                for address in rec.get("primary_link_examples", [])[:3]:
                    self.assertIn(f'href="{board_page.esc(address)}"', row)
                ticker = (tickers.get(it["entity"]) or {}).get("ticker")
                if ticker in prices.get("equities", {}):
                    self.assertIn(f'{ticker} ${prices["equities"][ticker]["value"]:,.2f}', fold)
                    self.assertIn(READ(tickers[it["entity"]].get("note", ""))[1:], fold)
                elif it["entity"] in tickers and not ticker:
                    self.assertRegex(fold, "Not on a stock exchange|Listed, but not covered here")
                self.assertIn("Publisher and subject", fold)
                if it["entity"]:
                    for mention in it.get("mentions") or []:
                        self.assertIn(mention["name"], line + fold)
                trail = text(row.split("<dt>Links to stories here</dt>", 1)[1].split("</dd>", 1)[0])
                self.assertRegex(trail, r"^(Not checked: \w|Cites a source of class \d: |Cited by \d|No link to another story on this board found\. "
                                        r"That is no proof of first-hand reporting\.)")

    def test_every_notice_keeps_every_stored_fact(self):
        rows = place(self.page, "rules").split('<li class="r"')[1:]
        documents = build.newest_per_document(stored("data/regulatory_alerts.json"))
        self.assertEqual(len(rows), len(documents))
        for row, (newest, earlier) in zip(rows, documents):
            line, fold = (text(part) for part in row.split("</summary>", 1))
            with self.subTest(title=newest["title"]):
                for fact in (newest["title"], newest["jurisdiction"], newest["source"]):
                    self.assertIn(READ(fact), line)
                self.assertIn(f'href="{board_page.esc(newest["url"])}"', row)
                parts = re.split(r"Earlier versions of this record \(\d+\)", fold)
                self.assertEqual(len(parts), 2 if earlier else 1)
                for records, part in zip(([newest], earlier), (line + parts[0], parts[-1])):
                    for record in records:
                        summary = READ(record.get("summary_finding", record.get("summary", "")))
                        judged = build.has_valid_alert_evaluation(record)
                        withdrawn = record.get("assessment_withdrawal")
                        self.assertIn(summary, part)
                        for fact in (record.get("statutory_reference"), record.get("source_sha256"), record.get("model"), (withdrawn or {}).get("reason"),
                                     (record.get("assessment_coverage") or {}).get("selected_text_sha256"), board_page.found_on(record)):
                            if fact and (fact != record.get("source_sha256") or record.get("assessment_coverage")):
                                self.assertIn(READ(fact), part)
                        advice = record.get("actionable_trigger")
                        if advice and advice.strip().lower() not in ("none", "none.", "n/a") and not withdrawn:
                            self.assertIn(READ(advice), part)
                        self.assertIn("Possibly a new duty" if judged and record["is_operator_duty_shift"] else "New duty?", part)
                        self.assertIn(f'reading queue, {record["source_queue_priority"]},', part)
                        if record.get("legacy_raw_priority"):
                            self.assertIn(f'Its raw priority was {record["legacy_raw_priority"]}.', part)

    def test_the_other_shelves_keep_their_entries(self):
        more = text(place(self.page, "more"))
        reg, upcoming, government = stored("registers.json"), stored("upcoming_models.json"), stored("gov_conflict.json")
        facts = [r[k] for r in reg["deflations"] for k in ("claim", "source", "corrected", "error") if r.get(k)]
        facts += [r[k] for r in reg["rows"] for k in ("label", "question", "settles")] + [g[k] for g in reg["gauges"] for k in ("name", "reading", "watch")]
        facts += [reg["intro"], reg["provenance"], reg["note"], upcoming["disclosure"]] + [u[k] for u in upcoming["upcoming"] for k in ("model", "lab", "target_window", "notes", "status_label")]
        facts += [government[k] for k in ("title", "intro", "roster_note", "sources", "coi")] + government["separate"]
        facts += [r[k] for r in government["roster"] for k in ("company", "position", "status", "layer")] + [h[k] for h in government["hats"] for k in ("hat", "detail")]
        releases, harnesses = stored("releases.json"), stored("harnesses.json")
        facts += [releases.get("av_disclosure", "")] + [r[k] for r in releases.get("av_releases") or [] for k in ("model", "lab", "kind", "source")] + [r[k] for r in releases.get("av_no_route") or [] for k in ("maker", "note")]
        facts += [harnesses["title"], harnesses["scope"], *harnesses["method"].values()] + [e[k] for e in harnesses["sources"] for k in ("name", "status_label", "observed_signal", "boundary")]
        facts += [r[k] for r in harnesses["method_references"] for k in ("name", "role", "boundary")] + [harnesses["project_status"][k] for k in ("title", "summary", "boundary")]
        for fact in facts:
            self.assertIn(READ(board_words.table_words(fact)), more)

    def test_the_registry_of_classes_is_open_to_everyone(self):
        method, table = text(self.page.split('id="method"', 1)[1]), stored("tier_map.json")
        for entry in table["entities"]:
            self.assertIn(READ(entry["entity"]), method)
            self.assertIn(READ(board_words.table_words(entry["basis"])), method)
        self.assertEqual(method.count("On facts that have nothing to do with that, its class is lower. This holds for every firm alike."), 1)
        self.assertNotIn("Claim-relative: lower on unrelated facts", method)              # a general rule is no favour to one firm
        for spec in table["source_types"].values():
            self.assertIn(READ(f'{spec["label"]} {spec["tier"]} {spec["basis"]}'), method)
        self.assertIn(table["contest"]["how"], method)


class PageStandsTests(unittest.TestCase):
    """A missing or empty store thins the page. It never breaks it and never shows a blank where a sentence belongs."""

    def test_optional_stores_may_be_missing(self):
        for name in ("feed_items.json", "releases.json", "regulatory_alerts.json", "surveillance_store.json", "market.json", "trend_alerts.json",
                     "registers.json", "upcoming_models.json", "gov_conflict.json", "article_evidence.json"):
            with self.subTest(missing=name):
                page = build_page(files={name: None})
                for part in ("news", "rules", "models", "more"):
                    self.assertTrue(place(page, part))
                self.assertNotIn("None", text(page.split('<div class="bar">', 1)[0]))
                self.assertNotIn(">undefined<", page)

    def test_a_feed_that_failed_says_so(self):
        page = build_page(files={"feed_items.json": None})
        self.assertIn("No news items: the feed is empty or not available today.", place(page, "news"))
        self.assertIn("news date unavailable", text(page.split('<p class="state">', 1)[1].split("</p>", 1)[0]))
        self.assertNotIn('id="feed-empty" class="empty" hidden', page)
        thin = build_page(files={"feed_items.json": None, "regulatory_alerts.json": None,
                                 "releases.json": {"generated": "2026-11-05 18:21 UTC", "releases": [{"date": "2026-11-04", "model": "M", "lab": "L", "url": "https://x.example/m", "evidence": "closed"}]}})
        # No run, so the newest day that is known, never an empty day of today.
        self.assertEqual(text(thin.split('<p class="today">', 1)[1].split("</p>", 1)[0]), "4 November: no news items, 1 new model listing , no notices from governments found")
        self.assertIn("The list of notices is not available today.", build_page(files={"regulatory_alerts.json": None}))
        self.assertIn("The list of models is not available today.", build_page(files={"releases.json": None}))

    def test_words_from_outside_cannot_become_markup(self):
        bad = '<script>alert(1)</script>"\'&<b onclick=x>'
        it = item(headline=bad, entity=bad, publisher_topic=bad, mentions=[{"name": bad}], label_evidence=bad, evidence_method="unassessed", denominator_stated="?", date="2026-12-24",
                  sources=[{"name": bad, "url": 'https://press.example/a?x="><script>', "source_type": "trade-press", "source_tier": 3}])
        release = {"lab": bad, "model": bad, "date": bad, "url": 'https://x.example/"><script>', "evidence": bad, "evidence_note": bad}
        clean, page = render_page(), build_page(files={"feed_items.json": {"fetched": "2026-12-24 18:20 UTC", "items": [it]},
                                                        "releases.json": {"generated": bad, "releases": [release], "disclosure": bad}})
        self.assertEqual(page.count("<script"), clean.count("<script"))
        self.assertNotIn("onclick=x>", page.replace("&lt;b onclick=x&gt;", ""))
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)

    def test_a_very_long_headline_stays_whole(self):
        long = "Word " * 120 + "x" * 400
        page = build_page(files={"feed_items.json": {"fetched": "2026-12-24 18:20 UTC", "items": [
            item(headline=long, evidence_method="unassessed", denominator_stated="?", date="2026-12-24")]}})
        self.assertIn(READ(long), text(place(page, "news")))
        self.assertIn("overflow-wrap:break-word", page.split("</style>", 1)[0])

    @unittest.skipUnless(NODE, "Node.js is required to run the page's scripts")
    def test_the_script_runs_on_the_thinnest_page(self):
        bare = dict.fromkeys(("feed_items.json", "releases.json", "regulatory_alerts.json", "surveillance_store.json", "market.json", "trend_alerts.json",
                              "registers.json", "upcoming_models.json", "gov_conflict.json", "article_evidence.json"))
        self.assertEqual(in_browser(build_page(files=bare), "type('x'); type(''); return [root.getAttribute('data-place'), id('radar-count').textContent];"),
                         ["news", "0 of 0 documents shown"])


if __name__ == "__main__":
    unittest.main()
