"""Plain words for stored phrases: the same meaning, no caveat softened, and nothing lost when a phrase is new."""
import re
import unittest

import board_words as words
import build
from label_items import tier1_denominator
from page_parts import render_page, stored, text
from sovereign_intake import run_health_text

PROGRAM = re.compile(r"figure-sentence|base cue|\bchars\b|regex|denominator|claim relationship|claim tier|tier \d on|Registry disclosure|data tier\b(?!, not)|"
                     r"model schema|source ranges|processing order|evaluated candidate|end-exclusive|legacy raw|duty shift|not evaluated;")


class PlainWordsTests(unittest.TestCase):
    def test_every_phrase_of_todays_labels_has_plain_words(self):
        for it in stored("feed_items.json")["items"]:
            said = words.label_evidence(it)
            self.assertIsNone(PROGRAM.search(said), said)

    def test_what_was_not_assessed_says_so_whatever_the_reason(self):
        for phrase in ("model review failed; denominator remains unassessed", "model returned an invalid denominator label", "no stored article",
                       "model review skipped; regex did not settle every figure-sentence", "article not fetched (timeout)", "empty article text; assessment unavailable",
                       "complete figure evidence needs 99999 prompt characters, above the 60000-character review budget",
                       "too little text was read: 77 characters, and the board asks for at least 500"):
            said = words.label_evidence({"label_evidence": phrase})
            self.assertRegex(said, "(?i)unassessed|too little text was read|no copy|could not be fetched|is empty|none was read")
            self.assertIsNone(PROGRAM.search(said), said)

    def test_the_numbers_in_a_phrase_arrive_unchanged(self):
        say = lambda phrase, **more: words.label_evidence({"label_evidence": phrase, **more})
        for total, matched, read, found in ((1, 0, "the one sentence", "no words of comparison"), (1, 1, "the one sentence", "found words of comparison"), (2, 0, "both sentences", "in neither of them"),
                                            (2, 1, "both sentences", "in 1 of them"), (2, 2, "both sentences", "in both of them"), (7, 3, "all 7 sentences", "in 3 of them"),
                                            (7, 0, "all 7 sentences", "in none of them"), (7, 7, "all 7 sentences", "in all of them")):
            said = say(f"model read all {total} figure-sentence(s); {matched} of {total} figure-sentence(s) matched a base cue", evidence_coverage={"seen": total, "total": total})
            self.assertIn(read, said)
            self.assertIn(found, said)
        self.assertIn("2,385 characters", say("no figure in 2385 chars of article text"))
        self.assertIn("The article has 4 sentences with a number in them.", say("article not fetched (timeout)", evidence_coverage={"seen": 0, "total": 4}))

    def test_an_answer_that_failed_is_told_in_one_true_sentence(self):
        """A model that answered with a wrong label did read, so nothing here may say that it did not."""
        for phrase, begins in (("model returned an invalid denominator label", "The AI model answered with a label that does not exist, so "),
                               ("model review failed; denominator remains unassessed", "The AI model gave no answer that could be used, so "),
                               ("model review skipped; regex did not settle every figure-sentence", "No AI model read the article, ")):
            for total, what in ((0, "the article's numbers stay"), (1, "the article's one sentence with a number in it stays"), (4, "the article's 4 sentences with a number in them stay")):
                said = words.label_evidence({"label_evidence": phrase, "evidence_coverage": {"seen": 0, "total": total}})
                self.assertTrue(said.startswith(begins) and said.endswith(f"{what} unassessed."), said)
                self.assertEqual(said.count("."), 1, said)
                self.assertNotRegex(said, "not read|were read|was read")

    def test_the_words_fit_what_the_labelling_program_writes(self):
        rec = lambda cues, chars=900: {"fetch": "ok", "n_chars": chars, "spans": [{"base_cue": c} for c in cues]}
        for record in (rec([]), rec([True]), rec([True, True]), rec([True, False]), rec([], 77), rec([], 0), None, {"fetch": "http-403"}):
            phrase = tier1_denominator(record)[1]
            if re.match(r"\d+ of \d+", phrase):
                phrase = f"model read all 2 figure-sentence(s); {phrase}"
            said = words.label_evidence({"label_evidence": phrase})
            self.assertNotEqual(said.rstrip("."), phrase, phrase)
            self.assertIsNone(PROGRAM.search(said), said)

    def test_a_new_phrase_is_shown_as_it_is_stored(self):
        self.assertEqual(words.label_evidence({"label_evidence": "a phrase nobody knows yet"}), "A phrase nobody knows yet.")
        self.assertEqual(words.speaks({"tier_basis": "a new relationship", "claim_tier": 3}), "The claim counts as class 3 of 5: a new relationship.")
        self.assertEqual(words.speaks({"tier_basis": "a new gap"}), "Not known: a new gap, so the claim itself gets no class.")
        self.assertIn("because a new failure.", words.judged_by({"evaluation_method": "unassessed", "assessment_error": "a new failure", "reviewed": False}, None))
        self.assertEqual(words.health("A new count: 3."), "A new count: 3.")

    def test_who_speaks_stays_open_where_no_link_is_recorded(self):
        for basis in ("publisher relationship to subject not recorded", "no recorded claim relationship between A, LLC and the subject", "no recorded claim relationship between A and B"):
            said = words.speaks({"tier_basis": basis})
            self.assertTrue(said.startswith("Not known: the board has no record of "), said)
            self.assertIn("the claim itself gets no class", said)
        self.assertIn("class 5 of 5", words.speaks({"tier_basis": "publisher is the subject (OpenAI)", "claim_tier": 5}))
        self.assertIn("The owner, A, holds a recorded stake in B. The claim counts as class 4 of 5.", words.speaks({"tier_basis": "publisher owner A holds a recorded stake in B", "claim_tier": 4}))

    def test_a_press_office_speaks_for_its_house_and_the_claim_stays_without_a_class(self):
        said = words.speaks({"tier_basis": "publisher relationship to subject not recorded"}, "press-office")
        self.assertIn("An institution writes here about its own work or its own people.", said)
        self.assertIn("the claim itself gets no class", said)
        self.assertIn("class 5 of 5", words.speaks({"tier_basis": "publisher is the subject (X)", "claim_tier": 5}, "press-office"))

    def test_the_interest_of_a_firm_is_said_for_every_firm_of_class_5_alike(self):
        table = stored("tier_map.json")
        firms = words.firms(table)
        for name in ("Anthropic", "OpenAI", "Google", "Google DeepMind", "Meta", "Microsoft", "Nvidia", "Amazon", "Salesforce", "Snap"):
            said = words.interest(name, table)
            self.assertEqual(said, f'{name}: {firms[name]["basis"].split(";")[0]}. Where it speaks about this itself, its word counts as class 5 of 5.')
            self.assertNotRegex(said, "lower|unrelated|accusation")                       # no firm gets a softer sentence than another
        for name in ("Reuters", "NIST", "", "NMAI Research"):
            self.assertEqual(words.interest(name, table), "")

    def test_the_boards_own_link_names_every_company_whose_model_had_a_part(self):
        for name, part in (("Anthropic", "made this page"), ("OpenAI", "changed the matching"), ("Google", "read a draft of this page"), ("Google DeepMind", "read a draft of this page")):
            said = words.board_link([name])
            self.assertTrue(said.startswith("A model of this company helped to make this board. "), said)
            self.assertIn(part, said)
        self.assertEqual(words.board_link(["Google", "Google DeepMind"]).count("draft"), 1)
        for names in ([], ["Meta"], ["Nvidia", "Microsoft"]):
            self.assertEqual(words.board_link(names), "")

    def test_words_of_the_tables_only_their_authors_know(self):
        self.assertEqual(words.table_words("sells models; tier 5 on x. Claim-relative: lower on unrelated facts"), "sells models; tier 5 on x.")
        self.assertIn("funder bias", words.table_words("WATCH: funder prior"))
        self.assertIn("not neutral here", words.table_words("Non-neutral on this node; carried as reported."))
        self.assertEqual(words.table_words("anything else"), "anything else")

    def test_a_priority_names_its_judge_and_what_no_person_did(self):
        base = {"evaluation_method": "local-model", "model": "m", "reviewed": False, "assessment_version": 4, "source_queue_priority": 1}
        self.assertEqual(words.judged_by(base, 2), "An AI model gave it priority 2. The model: m. No person has reviewed it. Its place in the reading queue, 1, only set the order of work.")
        self.assertIn("It saw only a snippet", words.judged_by(dict(base, assessment_version=None), 2))
        self.assertIn("A fixed rule gave it priority 5.", words.judged_by(dict(base, evaluation_method="administrative-noise-rule", model=None), 5))
        self.assertIn("A person gave it priority 1. The model: m. Human-reviewed.", words.judged_by(dict(base, evaluation_method="human", reviewed=True), 1))
        gone = words.judged_by(dict(base, assessment_withdrawal={"reason": "r", "date": "d"}), None)
        self.assertIn("withdrawn", gone)
        self.assertNotIn("gave it priority", gone)
        failed = words.judged_by(dict(base, evaluation_method="unassessed", assessment_error="no AI keyword match; not evaluated"), None)
        self.assertTrue(failed.startswith("Nobody: unassessed, because no word about AI was found in it, so no AI model read it. The model in use then: m."), failed)

    def test_no_reason_of_todays_records_speaks_like_a_program(self):
        for record in stored("data/regulatory_alerts.json"):
            for said in (words.judged_by(record, build.evaluated_alert_priority(record)), words.what_was_read(record)):
                self.assertIsNone(PROGRAM.search(said), said)

    def test_the_sweep_report_keeps_every_number_and_its_state(self):
        report = run_health_text(stored("data/surveillance_store.json"))
        said = words.health(report)
        numbers = lambda t: re.findall(r"\d+", re.sub(r"T\d\d:\d\d:[\d.]+\+00:00|\d{4}-\d\d-\d\d \d\d:\d\d UTC|\d{4}-\d\d-\d\d", "", t))
        self.assertEqual(numbers(said), numbers(report))
        self.assertEqual(re.search(r"status: \w+", said).group(), re.search(r"status: \w+", report).group())
        for part in ("Passages read:", "is unassessed"):
            self.assertIn(part, said)
        self.assertIsNone(PROGRAM.search(said), said)

    def test_no_fold_of_the_page_speaks_like_a_program(self):
        page = render_page()
        # The lines that are the board's own. Titles, tags, laws, summaries and advice bring the words of others.
        folds = re.findall(r"<dt>(Board's own link|Publisher and subject|Links to stories here|New duty\?|Judged by|Record|What was read)</dt><dd>(.*?)</dd>", page.split('id="models"', 1)[0], re.S)
        self.assertTrue(folds)
        self.assertEqual(sorted({hit for _, said in folds for hit in PROGRAM.findall(text(said))}), [])


if __name__ == "__main__":
    unittest.main()
