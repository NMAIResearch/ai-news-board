"""The generated board carries the shared portfolio header, typography, colours and theme choice."""
import re
import unittest

import board_page
from page_parts import NODE, ROOT, in_browser, render_page


# The main site's base palette, from portfolio.css at the site's commit 093dedf (lines 2 and 3).
SITE_LIGHT = {"--bg": "#fff", "--surface": "#fff", "--raised": "#f7fafc", "--text": "#2d3748", "--muted": "#4a5568",
              "--line": "#e2e8f0", "--accent": "#2b6cb0", "--heading": "#1a365d"}
SITE_DARK = {"--bg": "#0f141d", "--surface": "#161d2b", "--raised": "#161d2b", "--text": "#e8edf4", "--muted": "#a0aec0",
             "--line": "#2a3444", "--accent": "#63b3ed", "--heading": "#e2e8f0"}
# The one colour the board adds to the site's: amber for "speaks for itself or sells something" and "read with care".
WARM_LIGHT, WARM_DARK = "#8a4b08", "#f0b26b"


def luminance(colour):
    digits = colour.lstrip("#")
    digits = "".join(c * 2 for c in digits) if len(digits) == 3 else digits
    parts = [int(digits[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    parts = [v / 12.92 if v <= .03928 else ((v + .055) / 1.055) ** 2.4 for v in parts]
    return .2126 * parts[0] + .7152 * parts[1] + .0722 * parts[2]


def contrast(one, two):
    light, dark = sorted((luminance(one), luminance(two)), reverse=True)
    return (light + .05) / (dark + .05)


class LandingAlignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = render_page()
        cls.style = cls.page.split("<style>", 1)[1].split("</style>", 1)[0]
        cls.palettes = re.findall(r":root(?:\[data-theme=\"dark\"\]|:not\(\[data-theme=\"light\"\]\))?\{(color-scheme:[^}]*)\}", cls.style)

    def test_shared_header_appears_once_before_the_board(self):
        self.assertEqual(self.page.count('<header class="site-header">'), 1)
        body = self.page.split("<body", 1)[1]
        self.assertLess(body.index('<header class="site-header">'), body.index('<main class="board">'))
        header = body.split('<header class="site-header">', 1)[1].split("</header>", 1)[0]
        # The main site's brand link and its five vault links (redesign 90a8270, 18 October 2026), in the header itself.
        for href in ("https://nmairesearch.com/",
                     "https://nmairesearch.com/research.html",
                     "https://nmairesearch.com/software-vault/",
                     "https://nmairesearch.com/game-vault/",
                     "https://nmairesearch.com/music-vault/",
                     "https://nmairesearch.com/video-vault/"):
            self.assertIn(f'href="{href}"', header)

    def test_one_style_sheet_and_no_style_in_an_element(self):
        self.assertEqual(self.page.count("<style"), 1)
        self.assertIsNone(re.search(r"<[^>]*\sstyle=", self.page.split("</head>", 1)[1]))
        self.assertIn('--sans:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif', self.style)

    def test_nothing_is_loaded_from_outside_but_the_sites_own_logo(self):
        self.assertIsNone(re.search(r"<script[^>]*\ssrc=|<link[^>]*rel=\"?stylesheet|@import|@font-face|<img|<iframe", self.page))
        loaded = set(re.findall(r"url\(([^)]*)\)", self.style))
        self.assertEqual(loaded, {f"https://nmairesearch.com/brand/header-nmai-research-{t}.svg" for t in ("light", "dark")})

    def test_theme_colours_match_the_main_site(self):
        # The board takes the main site's palette and one amber. Any new or changed colour fails.
        self.assertEqual(len(self.palettes), 3)
        light, dark, system_dark = self.palettes
        for token, value in SITE_LIGHT.items():
            self.assertIn(f"{token}:{value};", light + ";")
        for token, value in SITE_DARK.items():
            for palette in (dark, system_dark):
                self.assertIn(f"{token}:{value};", palette + ";")
        self.assertEqual(dark, system_dark)
        colours = set(re.findall(r"#[0-9a-fA-F]{3,8}\b(?![^{}]*\{)|rgba?\([^)]*\)", self.style))
        self.assertEqual(colours, {*SITE_LIGHT.values(), *SITE_DARK.values(), WARM_LIGHT, WARM_DARK, "#000"})   # black: a mask

    def test_every_text_colour_can_be_read_on_every_ground(self):
        for palette, warm in ((SITE_LIGHT, WARM_LIGHT), (SITE_DARK, WARM_DARK)):
            for ground in ("--bg", "--surface", "--raised"):
                for ink in (*(palette[k] for k in ("--text", "--muted", "--accent", "--heading")), warm):
                    self.assertGreaterEqual(contrast(ink, palette[ground]), 4.5, (ink, ground))
            self.assertGreaterEqual(contrast(palette["--bg"], palette["--heading"]), 4.5)       # a pressed button

    def test_logo_uses_both_assets_and_keeps_its_name_as_a_link(self):
        self.assertIn(':root[data-theme="dark"] .brand', self.style)
        self.assertIn(':root:not([data-theme="light"]) .brand', self.style)
        self.assertIn("@media(forced-colors:active)", self.style)
        self.assertIn("width:211px;", self.style)
        self.assertIn("height:36px;", self.style)
        self.assertIn('<a class="brand" href="https://nmairesearch.com/">NMAI Research</a>', self.page)

    def test_the_mark_of_a_source_is_told_apart_without_its_colour(self):
        shapes = {}
        for tier in board_page.CLASS_WORD:
            rules = [body for names, body in re.findall(r"([^{}]+)\{([^{}]*)\}", self.style) if f".k{tier}::before" in [name.strip() for name in names.split(",")]]
            shapes[tier] = tuple(sorted(d for body in rules for d in body.split(";") if d.split(":")[0] in ("border-radius", "box-shadow", "clip-path", "transform")))
        self.assertEqual(len(set(shapes.values())), len(shapes), shapes)
        self.assertEqual(len(set(board_page.CLASS_WORD.values())), 5)

    def test_motion_only_for_those_who_have_not_asked_for_less(self):
        moving = [m.start() for m in re.finditer(r"transition:|animation:|scroll-behavior:", self.style)]
        allowed = self.style.index("@media(prefers-reduced-motion:no-preference)")
        self.assertTrue(moving)
        for at in moving:
            self.assertGreater(at, allowed)
            self.assertLess(at, self.style.index("}}", allowed))


@unittest.skipUnless(NODE, "Node.js is required to run the theme script")
class ThemeChoiceTests(unittest.TestCase):
    def test_stored_theme_wins_and_system_dark_is_the_fallback(self):
        for stored, dark, want in ((None, False, "light"), (None, True, "dark"), ("light", True, "light"), ("dark", False, "dark"), ("odd", False, "light")):
            with self.subTest(stored=stored, dark=dark):
                self.assertEqual(in_browser(render_page(), 'return root.getAttribute("data-theme")', stored=stored, dark=dark), want)

    def test_a_theme_is_stored_only_when_the_visitor_presses_the_button(self):
        seen = in_browser(render_page(), """
const b = id('themeToggle'), look = () => [saved['nmai-theme'] ?? null, root.getAttribute('data-theme'), b.textContent, b.getAttribute('aria-label'), b.hidden];
const out = [look()]; b.click(); out.push(look()); b.click(); out.push(look()); return out;""")
        self.assertEqual(seen, [[None, "light", "Dark theme", "Switch to dark theme", False],
                                ["dark", "dark", "Light theme", "Switch to light theme", False],
                                ["light", "light", "Dark theme", "Switch to dark theme", False]])

    def test_the_page_works_where_nothing_can_be_stored(self):
        self.assertEqual(in_browser(render_page(), "id('themeToggle').click(); return root.getAttribute('data-theme')", noStorage=True), "dark")


class BrokenAddressTests(unittest.TestCase):
    def test_the_page_for_broken_addresses_works_at_any_depth(self):
        """A copy of the main site's 404.html. It is shown at whatever address was wrong, so no address in it may be relative."""
        page = (ROOT / "404.html").read_text(encoding="utf-8")
        addresses = re.findall(r'\s(?:href|src)="([^"]*)"', page)
        self.assertGreater(len(addresses), 5)
        for address in addresses:
            self.assertRegex(address, r"^(/(?!/)|#|https://nmairesearch\.com/)")


if __name__ == "__main__":
    unittest.main()
