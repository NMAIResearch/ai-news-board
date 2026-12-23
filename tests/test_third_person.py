"""The board speaks in the third person: no "we" for NMAI Research in its own words."""
import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORDS = re.compile(r"(?<![\w.:|/&=-])(?:[Ww]e|[Oo]urs?|[Uu]s|[Oo]urselves)(?=(?:['’](?:re|ve|ll|d))?(?![\w-]))")
TEXTS = ("README.md", "CHANGELOG.md", "PIPELINE.md")
# Kept by hand. Headlines, notices and articles lie in other files and keep their own words.
DATA = ("harnesses.json", "org_registry.json", "registers.json", "stake_map.json", "tier_map.json",
        "topic_registry.json", "watch_calendar.json")
QUOTED = ("'we are AI-efficient'",)


def first_person(text):
    for quote in QUOTED:
        text = text.replace(quote, "")
    return [" ".join(text[max(0, m.start() - 60):m.end() + 40].split()) for m in WORDS.finditer(text)]


def strings(path):
    """Every text in a script, the parts of a longer text joined."""
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.value


class ThirdPersonTests(unittest.TestCase):
    def test_the_finder_knows_the_words_and_leaves_the_rest(self):
        for text in ("Feeds that we chose.", "Our records", "it refuses us, as known", "We've read it", "ours"):
            self.assertEqual(len(first_person(text)), 1, text)
        for text in ("the US and the U.S.", "git --ours", "example.org/us/our-work", "an 'we are AI-efficient' story",
                     "power use", "hours"):
            self.assertEqual(first_person(text), [], text)

    def test_the_texts_and_the_data_kept_by_hand(self):
        for name in TEXTS + DATA:
            with self.subTest(file=name):
                self.assertEqual(first_person((ROOT / name).read_text(encoding="utf-8")), [])

    def test_the_words_that_the_scripts_write(self):
        for path in sorted(ROOT.glob("*.py")):
            with self.subTest(file=path.name):
                self.assertEqual([hit for text in strings(path) for hit in first_person(text)], [])


if __name__ == "__main__":
    unittest.main()
