#!/usr/bin/env python3
"""
AI News Board - build.py (stdlib only, no dependencies).
NMAI Research.

Reads items.json and renders a static index.html. Source class, a resolved claim
relationship, figure-base evidence, citation links and typed research-context links are separate
fields. An automatic anchor is withheld when the topic evidence ties.

⛔ claim_type is RETIRED (2026-07-31). Not rendered. Do not revive it: see line ~373.

Run:  python3 build.py   ->   writes index.html next to items.json
"""
import datetime, json, os, html, re, urllib.parse
from article_evidence import recorded_owner_deal
from watch_panel import load_watch, watch_fragment, calendar_ics

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "items.json")
OUT = os.path.join(HERE, "index.html")

# house palette (bound to CSS variables for dynamic Dark/Light switching)
NAVY = "var(--heading)"
SLATE = "var(--text-muted)"
BODY = "var(--text)"
ALT = "var(--bg)"
LINE = "var(--border)"
PAPER = "var(--bg-card)"
SHADOW = "var(--shadow)"

# Shared portfolio typography and header, matching the landing page (portfolio.css).
# Colours stay in the theme variables above; this block changes type, header and corners only.
LANDING_ALIGNMENT_CSS = """<style id="landing-alignment">
:root,html[data-theme="light"]{color-scheme:light;--bg:#fff;--surface:#fff;--raised:#f7fafc;--text:#2d3748;--muted:#4a5568;--line:#e2e8f0;--accent:#2b6cb0;--heading:#1a365d;--tag:#f7fafc;--sans:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;--mono:var(--sans);--glass:rgba(247,250,252,.8);--shadow:0 1px 2px rgba(16,34,64,.05),0 12px 28px -16px rgba(16,34,64,.28);--ease:cubic-bezier(.2,.7,.2,1);--bg-card:var(--surface);--bg-hover:var(--raised);--border:var(--line);--border-bright:#a0aec0;--text-muted:var(--muted);--text-dim:var(--muted);--pill-bg:var(--raised);--pill-fg:var(--heading)}
:root[data-theme="dark"],html[data-theme="dark"]{color-scheme:dark;--bg:#0f141d;--surface:#161d2b;--raised:#161d2b;--text:#e8edf4;--muted:#a0aec0;--line:#2a3444;--accent:#63b3ed;--heading:#e2e8f0;--tag:#161d2b;--glass:rgba(22,29,43,.74);--shadow:0 1px 2px rgba(0,0,0,.35),0 14px 30px -16px rgba(0,0,0,.8);--bg-card:var(--surface);--bg-hover:#1e293b;--border:var(--line);--border-bright:#4a5568;--text-muted:var(--muted);--text-dim:var(--muted);--pill-bg:#1e293b;--pill-fg:#f1f5f9}
@media(prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;--bg:#0f141d;--surface:#161d2b;--raised:#161d2b;--text:#e8edf4;--muted:#a0aec0;--line:#2a3444;--accent:#63b3ed;--heading:#e2e8f0;--tag:#161d2b;--glass:rgba(22,29,43,.74);--shadow:0 1px 2px rgba(0,0,0,.35),0 14px 30px -16px rgba(0,0,0,.8);--bg-card:var(--surface);--bg-hover:#1e293b;--border:var(--line);--border-bright:#4a5568;--text-muted:var(--muted);--text-dim:var(--muted);--pill-bg:#1e293b;--pill-fg:#f1f5f9}}
*{box-sizing:border-box}html{scroll-padding-top:1.5rem}body{margin:0;background:var(--bg);color:var(--text);font:17px/1.65 var(--sans)}
a{color:var(--accent);text-underline-offset:.22em;text-decoration-thickness:1px}a:hover{text-decoration-thickness:2px}
button,input,select{font:inherit;color:var(--text)}button,select{cursor:pointer}
:focus-visible{outline:3px solid var(--accent);outline-offset:4px}
::selection{background:var(--heading);color:var(--bg)}
h1,h2,h3,h4{color:var(--heading);line-height:1.3;letter-spacing:-.025em}
.site-header{max-width:1200px;margin:0 auto;padding:24px 28px;display:flex;align-items:center;justify-content:space-between;gap:24px;border-bottom:1px solid var(--line)}
.brand{display:block;width:211px;height:36px;background:url(https://nmairesearch.com/brand/header-nmai-research-light.svg) left center/contain no-repeat;color:transparent;overflow:hidden;white-space:nowrap;text-indent:100%;font-size:1rem;font-weight:750;text-decoration:none}:root[data-theme="dark"] .brand{background-image:url(https://nmairesearch.com/brand/header-nmai-research-dark.svg)}@media(prefers-color-scheme:dark){:root:not([data-theme="light"]) .brand{background-image:url(https://nmairesearch.com/brand/header-nmai-research-dark.svg)}}@media(forced-colors:active){.brand{background:none;color:LinkText;text-indent:0;width:auto;height:auto}}
.brand-subtitle{font-size:.8rem;color:var(--muted);margin-top:2px}
.site-nav{display:flex;gap:25px;flex-wrap:wrap}
.site-nav a{font-size:.9rem;color:var(--muted);text-decoration:none;padding:7px 0}
.site-nav a:hover{color:var(--accent)}
.site-nav a[aria-current]{color:var(--accent);border-bottom:2px solid var(--accent)}
.theme-toggle-btn{background:var(--surface)!important;border:1px solid var(--line)!important;border-radius:8px!important;padding:.55rem .85rem!important;font-family:var(--sans)!important;font-size:.8rem!important;font-weight:500;min-height:44px;white-space:nowrap;color:var(--text)!important;display:inline-flex;align-items:center;gap:6px}
.theme-toggle-btn:hover{border-color:var(--accent)!important;color:var(--accent)!important}
.wrap{max-width:1200px!important;margin:0 auto!important;padding:0 28px 64px!important}
.header-bar{position:static!important;display:block!important;margin:0!important;padding:48px 0 28px!important;max-width:850px;border-bottom:0!important;background:transparent!important;-webkit-backdrop-filter:none!important;backdrop-filter:none!important}
.eyebrow,.header-kicker{font-family:var(--sans)!important;font-size:.76rem!important;letter-spacing:.12em!important;text-transform:uppercase;color:var(--accent)!important;margin:0 0 16px!important;font-weight:650!important}
.eyebrow::before,.header-kicker::before,.dayhead::before{content:"";display:inline-block;width:20px;height:1px;margin:0 10px 0 0;background:currentColor;vertical-align:.3em;opacity:.7}
.header-title{font-size:clamp(2.2rem,5vw,3.6rem)!important;line-height:1.12!important;letter-spacing:-.045em!important;font-weight:660!important;margin:0 0 20px!important;color:var(--heading)!important}
.header-copy{font-size:1.12rem!important;line-height:1.7!important;color:var(--muted)!important;max-width:66ch;margin:0!important}
.freshness-strip{background:var(--raised)!important;border:1px solid var(--line)!important;border-radius:10px!important;padding:10px 16px!important;margin:0 0 18px!important;font-size:.82rem!important;gap:6px 0!important}
.nav-bar-row{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px 20px;margin:16px 0 28px;padding-bottom:18px;border-bottom:1px solid var(--line)}
.nav-tab-bar{display:inline-flex;flex-wrap:wrap;gap:6px!important;margin:0!important;padding:5px!important;border:1px solid var(--line)!important;border-radius:10px!important;background:var(--raised)!important}
.nav-tab-btn{padding:8px 14px!important;border-radius:7px!important;font-family:var(--sans)!important;font-size:.88rem!important;font-weight:650!important;letter-spacing:-.01em!important;text-transform:none!important;color:var(--muted)!important}
.nav-tab-btn:hover{background:var(--surface)!important;color:var(--heading)!important}
.nav-tab-btn.active{background:var(--heading)!important;color:var(--bg)!important}
.tab-badge{padding:1px 7px!important;border-radius:999px!important;font-size:.74rem!important;font-weight:650!important;background:var(--surface);color:var(--heading);border:1px solid var(--line)}
.nav-tab-btn.active .tab-badge{background:rgba(128,128,128,.22)!important;color:var(--bg)!important;border-color:transparent}
.harness-jump{display:inline-flex;align-items:center;gap:6px;font-size:.88rem;font-weight:600;color:var(--accent);text-decoration:none;padding:6px 10px;border-radius:8px;border:1px solid var(--line);background:var(--surface)}
.below-news .harness-jump{display:none}
.harness-jump:hover{border-color:var(--accent);box-shadow:var(--shadow)}
.harness-jump::after{content:"\\2193";font-size:.85em}
.layout{display:grid;grid-template-columns:236px minmax(0,1fr) 276px!important;gap:24px!important;align-items:start}
.side{background:var(--raised);border:1px solid var(--line);border-top:3px solid var(--accent);border-radius:12px;padding:18px;position:sticky;top:24px;max-height:calc(100vh - 48px);overflow-y:auto}
.rail{position:sticky;top:24px;max-height:calc(100vh - 48px);overflow-y:auto}
.search{padding:.6rem .8rem!important;border:1px solid var(--line)!important;background:var(--surface)!important;border-radius:8px!important;font-family:var(--sans)!important;font-size:.88rem!important;margin-bottom:14px!important}
.view-toggle{background:var(--surface)!important;border:1px solid var(--line);padding:3px!important;border-radius:8px!important;margin-bottom:16px!important}
.vmode-btn{border-radius:6px!important;font-family:var(--sans)!important;font-size:.8rem!important}
.filter-chip,.radar-chip{padding:5px 10px!important;border-radius:7px!important;font-family:var(--sans)!important;font-size:.78rem!important;font-weight:600!important;border:1px solid var(--line)!important;background:var(--surface)!important;color:var(--muted)!important}
.filter-chip:hover,.radar-chip:hover{border-color:var(--accent)!important;color:var(--accent)!important}
.filter-chip.active,.radar-chip.active{background:var(--heading)!important;color:var(--bg)!important;border-color:var(--heading)!important}
.fgroup h4{font-size:.74rem!important;letter-spacing:.1em!important;text-transform:uppercase;color:var(--accent)!important;font-weight:650!important;margin:0 0 8px!important}
.tierbtn{padding:.55rem .85rem!important;border:1px solid var(--line)!important;background:var(--surface)!important;color:var(--heading)!important;border-radius:8px!important;font-family:var(--sans)!important;font-size:.82rem!important;font-weight:600}
.tierbtn:hover{border-color:var(--accent)!important;color:var(--accent)!important}
.exec-strip{gap:16px!important;margin:0 0 22px!important}
.exec-strip.after-news{display:none!important}
.freshness-strip summary,.filters>summary{cursor:pointer;color:var(--heading);font-weight:600}
.freshness-strip summary>span{font-weight:400}.about-word{color:var(--accent)}
.freshness-strip[open] .about-word{display:none}
.about-dates{display:flex;flex-wrap:wrap;gap:4px 0;margin-top:6px}.about-page{color:var(--muted);margin-top:6px}
.filters>summary{font-size:.88rem;min-height:32px}.filters .count{font-weight:400;font-size:.78rem;margin:0 0 0 6px}
.filter-body{margin-top:10px}
.exec-card{border:1px solid var(--line)!important;border-top:3px solid var(--accent)!important;border-radius:12px!important;padding:16px 18px!important;background:var(--surface)!important;box-shadow:none!important;transition:box-shadow .25s var(--ease),transform .25s var(--ease)}
.exec-card:hover{box-shadow:var(--shadow)!important;transform:translateY(-2px)}
.feedgrid{display:flex!important;flex-direction:column;gap:14px;border-top:0!important}
.feedgrid .card{margin:0!important;background:var(--surface)!important;border:1px solid var(--line)!important;border-top:3px solid var(--accent)!important;border-radius:12px!important;padding:20px 22px!important;color:var(--text)!important;box-shadow:none!important;transition:border-color .2s var(--ease),box-shadow .3s var(--ease),transform .3s var(--ease)!important}
.feedgrid .card:hover{background:var(--surface)!important;border-color:color-mix(in srgb,var(--accent) 45%,var(--line))!important;box-shadow:var(--shadow)!important;transform:translateY(-2px)}
.card-headline{font-size:1.12rem!important;font-weight:650!important;letter-spacing:-.015em;line-height:1.35!important;margin:4px 0 10px!important}
.dayhead{margin:24px 0 4px!important;padding:0 0 8px!important;border-bottom:1px solid var(--line)!important;color:var(--accent)!important;font-family:var(--sans)!important;font-size:.76rem!important;font-weight:650!important;letter-spacing:.12em!important;text-transform:uppercase}
.rail-container{border:1px solid var(--line)!important;border-top:3px solid var(--accent)!important;border-radius:12px!important;background:var(--surface)!important;box-shadow:none!important}
.rail-nav{background:var(--raised)!important;border-bottom:1px solid var(--line)!important;padding:4px!important;gap:4px!important}
.rail-nav-btn{border-radius:7px!important;font-family:var(--sans)!important;font-size:.76rem!important;font-weight:650!important}
.railcard,.tierui,.method,.govconflict,.aiwatch,.watch-row{border:1px solid var(--line)!important;border-radius:12px!important;background:var(--surface)!important;box-shadow:none!important}
.reference-notice{padding:14px 18px!important;border:1px solid var(--line);border-left:3px solid var(--accent)!important;border-radius:10px;background:var(--raised)!important;color:var(--muted)!important;font-size:.88rem!important}
.radar-grid{grid-template-columns:repeat(auto-fill,minmax(min(100%,460px),1fr))!important;gap:18px!important}
.radar-card{border:1px solid var(--line)!important;border-top:3px solid var(--accent)!important;border-radius:12px!important;padding:18px 20px!important;background:var(--surface)!important;box-shadow:none!important;margin-bottom:0!important}
.harness-section{margin-top:56px;padding-top:44px;border-top:1px solid var(--line)}
.harness-section section{max-width:none!important}
a,button,.btn{transition:color .18s var(--ease),background-color .18s var(--ease),border-color .18s var(--ease),box-shadow .25s var(--ease),transform .25s var(--ease)}
@media(prefers-reduced-motion:reduce){a,button,.btn,.card,.exec-card,.radar-card{transition:none!important}.card:hover,.exec-card:hover,.radar-card:hover{transform:none!important}}
@media(max-width:1100px){.layout{grid-template-columns:220px minmax(0,1fr)!important}.rail{position:static;grid-column:1/-1;max-height:none;overflow:visible;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}}
@media(max-width:850px){.site-header{flex-wrap:wrap;gap:15px}.site-nav{order:3;width:100%;gap:4px 25px}.theme-toggle-btn{margin-left:auto}.layout{grid-template-columns:1fr!important}.side,.rail{position:static;max-height:none;overflow:visible}.side{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.side .search,.side .filters,.side .railcard{grid-column:1/-1}.exec-strip{grid-template-columns:1fr!important}.exec-strip.above-news{display:none!important}.exec-strip.after-news{display:grid!important;margin-top:22px!important}}
@media(max-width:620px){body{font-size:16px}.site-header{padding:14px 20px 8px;gap:6px 15px}.wrap{padding:0 20px 48px!important}.header-bar{padding:12px 0 8px!important}.header-kicker{display:none}.header-title{font-size:1.3rem!important;margin:0 0 6px!important}.header-copy{font-size:.9rem!important;line-height:1.45!important}.freshness-strip{margin:0 0 8px!important;padding:6px 12px!important;line-height:1.45;font-size:.76rem!important}.nav-bar-row{margin:8px 0 10px;padding-bottom:0;border-bottom:0}.nav-bar-row .harness-jump{display:none}.below-news .harness-jump{display:inline-flex}.latest-head{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}.freshness-strip:not([open]) .age{display:none}.freshness-strip:not([open]) summary>span{margin-right:8px!important}.layout{gap:8px!important}.side{padding:0;border:0;background:none;gap:0}.side .search{margin-bottom:8px!important}.machine-label-note{line-height:1.45;margin:0 0 4px!important}.dayhead{margin:6px 0 0!important;padding:0 0 4px!important}.feedgrid{gap:12px!important}.feedgrid .card{padding:14px 18px!important}.theme-toggle-btn{font-size:.72rem!important;padding:.45rem .7rem!important;min-height:38px}.site-nav{gap:2px 20px}.site-nav a{font-size:.85rem}.nav-vault{display:none}.side{grid-template-columns:1fr!important}.rail{display:block}.nav-tab-bar{width:100%}.nav-tab-btn{flex:1 1 auto;justify-content:center;padding:8px 7px!important;gap:5px;font-size:.82rem!important}.radar-grid{grid-template-columns:1fr!important}.govconflict table,.tierui table,.aiwatch table{display:block;overflow-x:auto;max-width:100%}}
@media(max-width:380px){.brand{width:176px;height:30px}.site-header{padding:14px 16px 8px}.wrap{padding:0 16px 48px!important}.nav-tab-btn{padding:8px 5px!important;gap:4px}}
</style>"""

SITE_HEADER_HTML = """<header class="site-header"><div><a class="brand" href="https://nmairesearch.com/">NMAI Research</a>
<div class="brand-subtitle">Independent AI research</div></div>
<nav aria-label="Main navigation" class="site-nav"><a href="https://nmairesearch.com/research.html">Research<span class="nav-vault"> Vault</span></a><a href="https://nmairesearch.com/software-vault/">Software<span class="nav-vault"> Vault</span></a><a href="https://nmairesearch.com/game-vault/">Game<span class="nav-vault"> Vault</span></a><a href="https://nmairesearch.com/music-vault/">Music<span class="nav-vault"> Vault</span></a><a href="https://nmairesearch.com/video-vault/">Video<span class="nav-vault"> Vault</span></a></nav>
<button id="themeToggle" class="theme-toggle-btn" type="button" title="Toggle Light/Dark Theme"><span id="themeIcon">◑</span> <span id="themeLabel">THEME: LIGHT</span></button></header>
"""

# Follow the system colour scheme when no theme has been chosen, as the landing page does.
THEME_INIT_NEW = ("if (t) { document.documentElement.setAttribute('data-theme', t); } "
                  "else if (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches) "
                  "{ document.documentElement.setAttribute('data-theme', 'dark'); }")

# Panels marked data-wide-open are closed as written. A window wider than a phone or a small
# tablet opens them. It runs right behind the panels, before the news is drawn.
WIDE_OPEN_SCRIPT = """<script>
(function(){
  var wide = window.matchMedia('(min-width:851px)');
  var panels = document.querySelectorAll('details[data-wide-open]');
  function fit(){ panels.forEach(function(d){ d.open = wide.matches; }); }
  fit();
  if(wide.addEventListener) wide.addEventListener('change', fit);
})();
</script>"""

# distance tier (canonical house scale, from the Source Incentive Map + working
# tracker): 1 = LEAST incentive to shade the claim ... 5 = the party selling the
# thing the claim is about. Claim-relative. It allocates verification effort; it is
# not a trust or quality score.
TIER = {
    1: ("#2f7d4f", "Primary record / regulator / adversarial process (least incentive)"),
    2: ("#6ba368", "Research institute or academia (credibility-aligned)"),
    3: ("#c7a53b", "Analyst house or trade press (sells reports, access or clicks)"),
    4: ("#cc7a33", "Tool or data vendor (product benefits from the framing)"),
    5: ("#b23b2e", "Party selling the thing the claim is about (own topic)"),
}
# Plain-English labels. "denominator" is the analytical term and stays in the method panel; a
# card should read without it. ⛔ "n" stays grey: red reads as "false", and it only says that
# a reader has nothing to hold the numbers against.
DENOM = {"y": ("#2f7d4f", "Numbers: compared with something"),
         "partial": ("#cc7a33", "Numbers: some compared with something"),
         "n": ("#64748b", "Numbers: nothing to compare them with"),
         "n/a": ("#64748b", "Numbers: none found in the text"),
         "?": ("#64748b", "Numbers: not assessed")}
# One sentence above the news cards keeps the front page's promise for all of them.
METHOD_LINK = '<a href="#method">How the cards work</a>'
MACHINE_LABEL_NOTE = (f'<p class="machine-label-note" style="font-size:13px;color:{BODY};margin:0 0 12px">'
                      f'The labels about numbers are made by machine. No person has checked them, '
                      f'unless a card says "human checked". {METHOD_LINK}.</p>')
# The code and the notes on how it is run, for the reader who wants to check or reuse it.
CODE_URL = "https://github.com/NMAIResearch/ai-news-board"
ABOUT_HTML = (f'<div class="about-page">AI disclosure: AI models helped to make this page. The author directs the '
              f'work. Machine and human evidence methods are identified per card.<br><a href="{CODE_URL}">Code and data</a> &middot; '
              f'<a href="{CODE_URL}#for-the-maintainer">How it is run</a></div>')
# The method in plain words. It stands in both rendering modes.
METHOD_HTML = (f'<div style="font-weight:600;color:{NAVY};margin:12px 0 4px">The cards under Latest</div>'
               f'<p style="font-size:14px;color:{BODY};margin:0 0 10px">The newest stories come first, from '
               f'feeds chosen for this board. The mark with the publisher\'s name says what kind of source it is. '
               f'That is read from the web address. It does not grade the story or its '
               f'publisher. The claim itself gets a tier only where the board\'s records show how the '
               f'publisher is linked to the company in the story. '
               f'A link to related research appears only when one topic fits best. The board shows '
               f'things that can make a claim weaker, such as a number with nothing to compare it with. '
               f'It does not say what is true.</p>')
SOURCE_TIER = {
    1: "primary record",
    2: "research or academic source",
    3: "trade press, independent analyst, aggregator or unclassified publisher",
    4: "tool or data vendor",
    5: "vendor publication or press office",
}
from topic_matcher import load_registry, match_item
from board_checks import (
    TOO_LITTLE_TEXT,
    evaluated_alert_priority,
    has_readable_article,
    has_valid_alert_evaluation,
    validate_board,
    validate_harnesses,
    validate_regulatory_alerts,
)
from url_identity import canonical_url
from text_version import latest_text
from sovereign_intake import coverage_text, source_health_text, run_health_text, public_url


esc = lambda s: html.escape(str(s), quote=True)


def load_json(path):
    """Read one JSON input and close its file before rendering."""
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def bar(counts):
    """Stacked distribution across MANY sources. Page level only.

    ⛔ Not for a single item: with one source it renders as one block at 100% width, which
    tells the reader nothing. Items use tier_scale().
    """
    total = sum(counts.values()) or 1
    segs = []
    for t in sorted(counts):
        if counts[t] == 0:
            continue
        pct = 100.0 * counts[t] / total
        segs.append(f'<span title="source-class tier {t}: {esc(SOURCE_TIER[t])} '
                    f'({counts[t]})" '
                    f'style="display:inline-block;height:12px;width:{pct:.1f}%;'
                    f'background:{TIER[t][0]}"></span>')
    return ('<span style="display:inline-block;width:100%;border-radius:3px;'
            'overflow:hidden;line-height:0">' + "".join(segs) + "</span>")

def load_market():
    """data/market.json + ticker_map.json, or ({}, {}) if fetch_market.py has not run.

    The board must build without them: market data is an enhancement, and a missing or
    stale quote file should degrade the page quietly rather than break the build.
    """
    mk = tmap = {}
    mk_path = os.path.join(HERE, "data", "market.json")
    tm_path = os.path.join(HERE, "ticker_map.json")
    if os.path.isfile(mk_path):
        mk = load_json(mk_path)
    if os.path.isfile(tm_path):
        tmap = load_json(tm_path).get("entities", {})
    return mk, tmap


def money(v, dp=2, prefix=""):
    return f"{prefix}{v:,.{dp}f}"


def market_chip(entity, mk, tmap):
    """The market context chip for one item's entity.

    States the move and the window, and stops. It does NOT assert that the item caused the
    move, and it is not rendered as a verdict on the claim: a tier-5 source can be right
    while the stock falls. A privately held entity gets an explicit "no listed security"
    rather than nothing, because the absence of a market check is itself informative under
    the announced-vs-delivered lens.
    """
    ent = tmap.get(entity or "")
    if not ent:
        return ""
    if not ent.get("ticker"):
        # Three distinct states, and collapsing them would misreport the gap. "No listed
        # security" is a fact about the company; "not covered" is a limit of THIS data
        # tier, which serves US and OTC ADR listings only. SMIC being invisible here says
        # nothing about SMIC, and the label has to make that clear.
        if ent.get("uncovered"):
            return (f'<span title="{esc(ent["uncovered"])}" style="display:inline-block;'
                    f'padding:2px 8px;margin-left:6px;border-radius:4px;font-size:11px;'
                    f'color:{SLATE};background:var(--bg-card);border:1px dashed {TIER[3][0]}">'
                    f'listed, not covered here</span>')
        why = esc(ent.get("private", "no listed security"))
        return (f'<span title="{why}" style="display:inline-block;padding:2px 8px;'
                f'margin-left:6px;border-radius:4px;font-size:11px;color:{SLATE};'
                f'background:var(--bg-card);border:1px dashed {SLATE}">no listed security</span>')
    sym = ent["ticker"]
    q = (mk.get("equities") or {}).get(sym)
    if not q:
        return ""
    dp_ = q.get("change_pct")
    col = SLATE if dp_ is None else (TIER[5][0] if dp_ < 0 else DENOM["y"][0])
    arrow = "" if dp_ is None else (f"{dp_:+.2f}%")
    stale = " &middot; previous close carried forward" if q.get("stale") else ""
    note = esc(ent.get("note", ""))
    title = (f"{sym} {money(q['value'])} as of {q.get('asof','')}"
             f"{'; ' + note if note else ''}. Market context only: no causal link to this "
             f"item is asserted.")
    return (f'<span class="mktchip" data-mkt="{esc(sym)}" title="{esc(title)}" '
            f'data-mkt-note="{note}" '
            f'style="display:inline-block;padding:2px 8px;margin-left:6px;border-radius:4px;'
            f'font-size:11px;color:#fff;background:{col}">{esc(sym)} '
            f'<span class="mktval">{money(q["value"])}</span> '
            f'<span class="mktpct">{arrow}</span>'
            f'<span class="mktcarried">{stale}</span></span>')


def _asof_rule(mk):
    """THE RULE: no cell displays under a date it does not have.

    Measured 2026-07-31, the strip stamped one date over four vintages. Brent read 27 Jul,
    the US indices 30 Jul, the Nikkei and 29 of 34 equities 31 Jul, and the footer said
    "indices close 2026-07-30" because it read the S&P's date and applied it to everything.
    A four-day-old oil price under a date that is not its own is a vintage error, and this
    board flags vintage errors in other people's work.

    So: the freshest date in the payload is the reference, every cell carries its OWN date,
    and any cell behind the reference is marked in visible text rather than in a tooltip.

    ⛔ Do not "fix" this by showing only the oldest date, or by hiding the stale cells. The
    spread is real and per-source: FRED is a trading day behind by design, Finnhub is live,
    and a market closed on a given day has no later price. Reporting the spread is correct;
    flattening it is what caused the error.
    """
    dates = [q.get("asof") for q in (mk.get("indices") or {}).values() if q.get("asof")]
    dates += [q.get("asof") for q in (mk.get("equities") or {}).values() if q.get("asof")]
    return max(dates) if dates else ""


def _vintage(q, ref):
    """Visible mark for a cell older than the freshest cell in the same strip."""
    a = q.get("asof") or ""
    older = bool(a and ref and a < ref)
    title = f"This cell is from {a}, the strip's freshest data is {ref}." if older else ""
    return (f'<span class="mktvintage" style="color:{SLATE};font-size:10px" '
            f'title="{esc(title)}">{esc(" " + a[5:]) if older else ""}</span>')


def _carried(q):
    """The visible mark of a price that could not be renewed. Empty for a fresh one, so the
    page's script can fill it later."""
    return (f'<span class="mktcarried" style="color:{SLATE};font-size:10px">'
            f'{" &middot; previous close carried forward" if q.get("stale") else ""}</span>')


def market_strip(mk):
    """The header strip. Indices are a trading day behind and say so."""
    if not mk or not (mk.get("indices") or mk.get("equities")):
        return ""
    ref = _asof_rule(mk)
    cells = []
    for key, q in (mk.get("indices") or {}).items():
        pct = q.get("change_pct")
        col = SLATE if pct is None else (TIER[5][0] if pct < 0 else DENOM["y"][0])
        cells.append(
            f'<span data-mkt-idx="{esc(key)}" data-dp="{q.get("dp", 2)}" '
            f'data-prefix="{esc(q.get("prefix", ""))}" '
            f'style="display:inline-block;margin:0 18px 0 0;white-space:nowrap">'
            f'<span style="color:{SLATE};font-size:11px">{esc(q["label"])}</span> '
            f'<span class="mktval" style="color:{BODY};font-weight:600">'
            f'{money(q["value"], q.get("dp", 2), q.get("prefix", ""))}</span> '
            f'<span class="mktpct" style="color:{col}">'
            f'{"" if pct is None else f"{pct:+.2f}%"}</span>{_vintage(q, ref)}{_carried(q)}</span>')
    for sym in (mk.get("strip_equities") or []):
        q = (mk.get("equities") or {}).get(sym)
        if not q:
            continue
        pct = q.get("change_pct")
        col = SLATE if pct is None else (TIER[5][0] if pct < 0 else DENOM["y"][0])
        cells.append(
            f'<span data-mkt="{esc(sym)}" style="display:inline-block;margin:0 18px 0 0;'
            f'white-space:nowrap"><span style="color:{SLATE};font-size:11px">{esc(sym)}</span> '
            f'<span class="mktval" style="color:{BODY};font-weight:600">'
            f'{money(q["value"])}</span> '
            f'<span class="mktpct" style="color:{col}">'
            f'{"" if pct is None else f"{pct:+.2f}%"}</span>{_vintage(q, ref)}{_carried(q)}</span>')

    asof = esc(ref)
    return (
        f'<section id="mktstrip" style="border:1px solid {LINE};border-radius:8px;'
        f'padding:9px 14px;margin:0 0 14px;background:{PAPER};overflow-x:auto;font-size:13px">'
        f'<div style="margin-bottom:3px">{"".join(cells)}</div>'
        f'<div style="font-size:11px;color:{SLATE}">'
        f'Freshest data <span id="mktidxasof">{asof}</span>. A small date after a cell means '
        f'that cell is older: FRED indices run a trading day behind, and a market closed on a '
        f'given day has no later price. Each percentage is the move since that series own '
        f'previous observation, so a gap in the series is a longer window than a day. '
        f'Context for the announced-vs-delivered lens, not a market call and not investment '
        f'advice. <span id="mktupd"></span></div>'
        # Collapsed by default: the disclosure ran as long as the price strip it qualifies.
        # It stays one click away, never removed.
        f'<details style="font-size:11px;color:{SLATE};margin-top:4px">'
        f'<summary style="cursor:pointer;color:{NAVY}">Coverage limit: this is a US-listed '
        f'view of AI hardware, not the market for it</summary>'
        f'<div style="margin-top:6px;line-height:1.5">'
        f'The quote source serves US and OTC ADR listings only, so the reachable China names '
        f'are platform and cloud companies, not the domestic chipmakers. SMIC, Hua Hong, '
        f'Cambricon, Samsung and SK Hynix cannot be shown here. OTC ADRs are thinly traded '
        f'and can lag their home listing.<br>'
        f'<strong>What that hides:</strong> the Shanghai STAR Market listings are where the '
        f'domestic AI-chip complex is being repriced, and none of them are reachable at this '
        f'data tier. Moore Threads closed its 5 December 2025 debut up about 425 per cent '
        f'(offer 114.28 yuan, close 600.50), and MetaX opened up about 693 per cent on 17 '
        f'December. Neither is a small move and neither can appear above. The absence is a '
        f'limit of this data tier, not evidence that nothing is happening.'
        f'</div></details></section>')


def links_unchecked(rec):
    """Why the article's links were not looked at, or "" when they were.

    article_evidence.py reads links only from a marked article element. Without one, or
    without a read article, "no cited source found" would report a search nobody made. The
    reasons agree with board_checks.unreadable_reason, which the card's drawer shows.
    """
    if rec is None:
        return "no copy of the article is stored."
    if rec.get("fetch") != "ok":
        return "the article was not fetched."
    if not has_readable_article(rec):
        return "too little of the article was read."
    if rec.get("links_scope") != "article":
        return ("the page does not mark which part is the article, so its links could belong "
                "to other stories.")
    return ""


def chain_block(chain, unchecked=""):
    """Citation edges between board items, or an explicit statement that none was found.

    ⛔ The label is "cites", never "restates". The evidence is that one article LINKS TO
    another; whether it restates it is unknown and is not the board's to assert.
    ⛔ Absence is stated, not implied: a paywalled or link-averse outlet produces no edge
    whether or not it is reporting someone else's claim, so an empty chain is not evidence
    of independent reporting.

    The rail takes the colour of the OTHER item's tier, so colour still means one thing.
    """
    cites = chain.get("cites") or []
    cited = chain.get("cited_by") or []
    if unchecked and not cites and not cited:
        return (f'<div style="margin:10px 0 2px;font-size:12px;color:{SLATE}">'
                f'Links not checked: {esc(unchecked)}</div>')
    if not cites and not cited:
        return (f'<div style="margin:10px 0 2px;font-size:12px;color:{SLATE}" '
                f'title="Absence of a link is not evidence of first-hand reporting.">'
                f'No cited source found.</div>')
    rows = []
    if cites:
        c = cites[0]
        col = TIER[c["tier"]][0]
        more = f' <span style="color:{SLATE}">+{len(cites)-1} more</span>' if len(cites) > 1 else ""
        rows.append(
            f'<div style="border-left:3px solid {col};padding:6px 0 6px 10px;margin:10px 0">'
            f'<div style="font-size:11px;color:{SLATE};letter-spacing:.04em;'
            f'text-transform:uppercase">Cites a tier {c["tier"]} source</div>'
            f'<a href="{esc(c["url"])}" target="_blank" rel="noopener noreferrer" '
            f'style="font-size:13px;color:{NAVY};text-decoration:none">'
            f'{esc(c["entity"] or c["name"])} &middot; {esc(c["headline"][:96])} &rarr;</a>{more}</div>')
    if cited:
        tset = sorted({x["tier"] for x in cited})
        col = TIER[tset[0]][0]
        who = ", ".join(dict.fromkeys(x["name"] for x in cited))
        tlabel = " and ".join(f"tier {t}" for t in tset)
        rows.append(
            f'<div style="border-left:3px solid {col};padding:6px 0 6px 10px;margin:10px 0">'
            f'<div style="font-size:11px;color:{SLATE};letter-spacing:.04em;'
            f'text-transform:uppercase">Cited by {len(cited)} {esc(tlabel)} '
            f'report{"s" if len(cited) != 1 else ""}</div>'
            f'<div style="font-size:13px;color:{BODY}">{esc(who)}</div></div>')
    return "".join(rows)


def primary_kind(url):
    net = urllib.parse.urlsplit(url).netloc.lower().removeprefix("www.")
    if net == "arxiv.org":
        return "arXiv paper"
    if net == "doi.org":
        return "DOI record"
    if net.endswith(".gov") or net.endswith(".gov.uk") or "europa.eu" in net:
        return "official record"
    return "primary source"


def primary_label(url):
    parts = urllib.parse.urlsplit(url)
    host = parts.netloc.lower().removeprefix("www.")
    path = parts.path.strip("/")
    if host == "arxiv.org":
        identifier = re.sub(r"^(?:abs|html|pdf)/", "", path).removesuffix(".pdf")
        return f"arXiv {identifier}"
    if host == "doi.org":
        return f"DOI {path}"
    shown = f"{host}/{path}".rstrip("/")
    return shown if len(shown) <= 78 else shown[:75] + "..."


def article_primary_sources(items, evidence, limit=16):
    """Return deduplicated primary links extracted from current board articles."""
    by_identity = {
        canonical_url(article_url): record
        for article_url, record in (evidence or {}).items()
        if isinstance(record, dict)
    }
    rows = []
    seen = set()
    for item in items:
        article_url = next(
            (source.get("url", "") for source in item.get("sources", []) if source.get("url")),
            "",
        )
        record = (evidence or {}).get(article_url) or by_identity.get(canonical_url(article_url), {})
        if not article_url or not record.get("fetched"):
            continue
        for source_url in record.get("primary_link_examples", []):
            parsed = urllib.parse.urlsplit(source_url)
            identity = canonical_url(source_url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc or identity in seen:
                continue
            seen.add(identity)
            rows.append({
                "url": source_url,
                "label": primary_label(source_url),
                "kind": primary_kind(source_url),
                "article_url": article_url,
                "article_headline": record.get("headline") or item.get("headline", ""),
            })
            if len(rows) >= limit:
                return rows
    return rows


def registry_conflicts(item, tier_registry, organisations):
    """Match existing disclosures to the recorded subject or a registered publisher domain."""
    disclosed = {row["entity"]: row["basis"] for row in tier_registry.get("entities", [])
                 if row.get("coi") and not row.get("self")}
    names = {item.get("entity", "")}
    for source in item.get("sources", []):
        try:
            host = (urllib.parse.urlparse(source.get("url", "")).hostname or "").lower()
        except ValueError:
            continue
        for domain, name in organisations.get("site_org", {}).items():
            if host == domain or host.endswith("." + domain):
                names.add(name)
    return [f"Registry disclosure for {name}: {disclosed[name]}" for name in sorted(names) if name in disclosed]


def owner_line(own):
    """The source's recorded owner, under its chips: a note beside the source, never a tier.

    An outlet or a self-published site shows its owner and any recorded parent.
    A platform keeps its owner and the post's author apart. Deal notes appear under
    the recorded party. An announcement (`announced_by`) stands before them in a sentence
    of its own, never as a deal of the owner. A source without a recorded owner gets no line.
    """
    if not own or not own.get("owner"):
        return ""
    who = esc(own["owner"]) + (f' (parent: {esc(own["holder"])})' if own.get("holder") else "")
    stop = "" if who.endswith(".") else "."
    if own.get("kind") == "platform":
        text = (f'Platform: {esc(own.get("platform") or "")}, owned by {who}{stop} '
                f'Author: {esc(own.get("author") or "not recorded")}.')
    else:
        text = f"Owner: {who}{stop}"
    entries = own.get("deals")
    if not isinstance(entries, list):
        entries = []
    parties = ((own["owner"], "owner"), (own.get("holder"), "parent"))
    for party, role in parties:
        if role == "parent" and party == own["owner"]:
            continue
        shown = [deal for deal in entries if recorded_owner_deal(deal, party, labelled=True)]
        announced = [deal for deal in shown if "announced_by" in deal]
        text += "".join(f' {esc(deal["note"])}.' for deal in announced)
        deals = [esc(deal["note"]) for deal in shown if "announced_by" not in deal]
        if deals:
            word = "Deal" if len(deals) == 1 else "Deals"
            text += f" {word} of {esc(party)} ({role}): {'; '.join(deals)}."
    return (f'<div class="owner-line" style="font-size:12px;color:{SLATE};margin:2px 0 4px">'
            f'{text}</div>')


def source_url(it):
    """The address of an item's source: its card links it, and its evidence record is keyed by it."""
    return next((s.get("url", "") for s in it["sources"] if s.get("url")), "")


def owner_counts(records):
    """The owner note's counts, from the evidence records of the cards under Latest.

    lines: cards with an owner line. registry: those whose owner is not in `owner_checked`,
    so comes from the board's earlier registry.
    """
    counts = {"lines": 0, "registry": 0}
    for rec in records:
        own = (rec or {}).get("ownership") or {}
        if not own.get("owner"):
            continue
        counts["lines"] += 1
        counts["registry"] += not own.get("checked")
    return counts


def owner_note(counts):
    """What the owner lines under Latest say and where they come from, for a visitor, in either rendering mode."""
    start = f'<div class="owner-note" style="font-size:12px;color:{SLATE};margin:0 0 12px">'
    total, registry = counts["lines"], counts["registry"]
    if not total:
        return start + "No card on this feed shows who owns its source.</div>"

    say = "1 of these cards says" if total == 1 else f"{total} of these cards say"
    if 0 < registry < total:
        rest = "the other one" if registry == 1 else f"the other {registry}"
        origin = (f"For {total - registry} of them the owner was checked on 1 December 2026, "
                  f"for {rest} it comes from the board's older records.")
    elif registry:
        origin = f"The {'owner comes' if total == 1 else 'owners come'} from the board's older records."
    else:
        origin = f"The {'owner was' if total == 1 else 'owners were'} checked on 1 December 2026."
    return (f"{start}{say} who owns the source and, where there is a record, that owner's deals with "
            f"AI companies. When an outlet reports on its own owner, the board grades the story as "
            f"that owner's own claim. {origin}</div>")


def item_card(it, registry, plain=False, mk=None, tmap=None, ev=None, spans=None):
    tiers = {}
    chips = []
    for s in it["sources"]:
        t = int(s["source_tier"])
        tiers[t] = tiers.get(t, 0) + 1
        source_type = s.get("source_type", "other").replace("-", " ")
        if plain:
            chips.append(f'<span class="tierchip" style="display:inline-block;font-size:12px;'
                         f'padding:2px 8px;margin:2px 4px 2px 0;border-radius:10px;color:{BODY};'
                         f'background:var(--bg-card);border:1px solid {LINE}">{esc(s["name"])} · '
                         f'{esc(source_type)}</span>')
            continue
        col = TIER[t][0]
        chips.append(f'<span class="tierchip" style="display:inline-block;font-size:12px;'
                     f'padding:2px 8px;margin:2px 4px 2px 0;border-radius:10px;color:#fff;background:{col}" '
                     f'title="source-class tier {t}: {esc(SOURCE_TIER[t])}">{esc(s["name"])} · '
                     f'{esc(source_type)}</span>')
    # link the headline to its primary source when one exists (curated items have
    # no url, so they stay plain text rather than becoming a dead link)
    src_url = source_url(it)
    headline_html = esc(it["headline"])
    if src_url:
        headline_html = (f'<a href="{esc(src_url)}" target="_blank" rel="noopener noreferrer" '
                         f'style="color:{NAVY};text-decoration:none">{esc(it["headline"])}</a>')
    d = it["denominator_stated"].strip().lower()
    dcol, dlabel = DENOM.get(d, DENOM["?"])
    # ⛔ claim_type RETIRED 2026-07-31, his call. Not rendered. Measured on 38 items with two
    # readers at full coverage: kappa 0.52 on headlines, 0.56 given the article opening plus
    # figure spans. Article context did not fix it, and there is no ground truth to score
    # against, so the board cannot publish it as a label. The stored values and the
    # crosscheck fields are kept as the record of why.
    method = it.get("evidence_method", "unassessed")
    coverage = it.get("evidence_coverage") or {}
    why = it.get("label_evidence", "")
    if d == "?" and why.startswith(TOO_LITTLE_TEXT):
        dlabel += f", {TOO_LITTLE_TEXT}"
    if it.get("_example"):
        method_label, method_col = "label set when the example was chosen", SLATE
    elif it.get("label_source") == "human":
        method_label, method_col = "human checked", TIER[2][0]
    elif it.get("review_stale"):
        method_label, method_col = "review stale", TIER[4][0]
    elif method == "rule":
        method_label, method_col = "label: fixed rule", SLATE
    elif method == "local-model":
        method_label, method_col = "label: AI model", SLATE
    else:
        method_label, method_col = "", SLATE    # the label itself says "not assessed"
    flag = "" if not method_label else (f'<span style="display:inline-block;padding:2px 8px;margin-left:6px;'
            f'border-radius:4px;font-size:11px;color:#fff;background:{method_col}">'
            f'{esc(method_label)}</span>')
    # Track record (second axis, from sources.md via apply_ratings.py). Only a caution is shown, because
    # it gives its reason. A good rating stays in the data: no reader could check a mark made from it.
    rmark = ""
    if it.get("rating") == "caution":
        note = it.get("rating_note", "known recurring error to check")
        rmark = (f'<span title="{esc(note)}" style="display:inline-block;padding:2px 8px;'
                 f'margin-left:6px;border-radius:4px;font-size:11px;color:#fff;'
                 f'background:{TIER[4][0]}">track record: caution</span>')
    # ⛔ The reader cross-check chip was removed 2026-07-31 with the headline-reader tooling.
    # It reported disagreement between local models reading a HEADLINE, over claim_type,
    # which is retired. Provenance now travels on the label itself: evidence_method,
    # evidence_coverage and label_evidence identify what settled the field.
    # Do not reinstate reader agreement as a quality signal. A shared error between readers
    # of one model family is indistinguishable from agreement.
    xchip = ""
    # No source URL means a curated reference card, which has no citation trail to report.
    # Saying "no cited source found" there states an absence about a thing never checked.
    # Header: the subject organisation, else the publisher's own topic tag, else the date
    # alone. "entity not identified" read as a fault; no subject is a property of the piece.
    if it.get("entity"):
        subject_html = esc(it["entity"])
    elif it.get("publisher_topic"):
        subject_html = (f'<span title="the publisher\'s own tag, not an assessment">'
                        f'{esc(it["publisher_topic"])}</span>')
    else:
        subject_html = ""
    date_html = esc(fmt_date(it.get("date", "")))
    heading_meta = " &middot; ".join(x for x in (subject_html, date_html) if x)
    ments = [m["name"] for m in (it.get("mentions") or [])][:4]
    mentions_html = ("" if not ments or it.get("entity") else
                     f'<div style="font-size:12px;color:{SLATE};margin-top:6px">'
                     f'Mentions {esc(" &middot; ".join(ments))}</div>'.replace("&amp;middot;", "&middot;"))
    evrec = (ev or {}).get(src_url) or {}
    owner_html = owner_line(evrec.get("ownership"))
    chain_html = "" if (plain or not src_url) else chain_block(
        evrec.get("chain", {}), "" if spans is None else links_unchecked(spans.get(src_url)))
    mchip = market_chip(it.get("entity", ""), mk or {}, tmap or {})
    anchor_rows = []
    anchor_match = it.get("_anchor_match")
    if anchor_match:
        evidence = anchor_match.get("evidence", [{}])[0]
        for a in anchor_match.get("anchors", []):
            anchor_rows.append(
                f'<div style="margin:4px 0"><strong>Possible research context, '
                f'{esc(a.get("kind", "source"))}.</strong> '
                f'<a href="{esc(a["url"])}" target="_blank" rel="noopener noreferrer" '
                f'style="color:{NAVY}">{esc(a["label"])}</a> '
                f'{esc(a.get("note", ""))}<div style="font-size:11px;color:{SLATE}">'
                f'Matched {esc(evidence.get("match", ""))} in {esc(evidence.get("basis", ""))}.'
                f'</div></div>')
    elif it.get("topic") in registry and it.get("reviewed", True):
        for a in registry[it["topic"]].get("anchors", []):
            anchor_rows.append(
                f'<div style="margin:4px 0"><strong>Research context, '
                f'{esc(a.get("kind", "source"))}.</strong> '
                f'<a href="{esc(a["url"])}" target="_blank" rel="noopener noreferrer" '
                f'style="color:{NAVY}">{esc(a["label"])}</a> '
                f'{esc(a.get("note", ""))}</div>')
    for u in evrec.get("primary_link_examples", [])[:3]:
        anchor_rows.append(
            f'<div style="margin:4px 0"><strong>Article-linked {esc(primary_kind(u))}.</strong> '
            f'<a href="{esc(u)}" target="_blank" rel="noopener noreferrer" '
            f'style="color:{NAVY}">{esc(primary_label(u))}</a> '
            f'<span style="color:{SLATE}">The link is checkable; its presence alone does not '
            f'establish that it supports the headline.</span></div>')
    anchor_html = (f'<div style="margin-top:10px;padding:10px 12px;background:{ALT};'
                   f'border-left:3px solid {NAVY};font-size:12px;color:{BODY}">'
                   + "".join(anchor_rows) + '</div>') if anchor_rows else ""
    # disclosed-conflict flag: an INDEPENDENT facet from the tier. It marks a
    # checkable structural stake (a source that regulates, buys from, or owns the
    # subject of the claim), never an imputation of motive from party. Per-source
    # note, plus an optional item-level one.
    cnotes = []
    if it.get("conflict"):
        cnotes.append(it["conflict"])
    cnotes += [f'{s.get("name","")}: {s["conflict"]}' for s in it["sources"] if s.get("conflict")]
    cnotes += it.get("_registry_conflicts", [])
    conflict_html = ""
    if cnotes:
        lines = "".join(f'<div style="margin:2px 0">{esc(n)}</div>' for n in cnotes)
        conflict_html = (
            f'<div style="margin-top:8px;padding:8px 12px;background:var(--warn-bg);'
            f'border-left:3px solid {TIER[5][0]};font-size:12px;color:{BODY}">'
            f'<strong style="color:{TIER[5][0]}">Disclosed conflict.</strong> Structural stake, '
            f'not an accusation. {lines}</div>')

    # data-* for client-side search + filters (used by the sidebar JS)
    srcnames = " ".join(s.get("name", "") for s in it["sources"])
    blob = f'{it["entity"]} {it["headline"]} {srcnames} {" ".join(cnotes)}'.lower()
    tierlist = " ".join(str(x) for x in sorted(tiers))
    conflict_attr = ' data-conflict="1"' if cnotes else ""
    topics = it.get("topics") or ([it["topic"]] if it.get("topic") else [])
    data = (f'data-search="{esc(blob)}" data-topics="{esc(" ".join(topics))}" '
            f'data-tiers="{esc(tierlist)}"{conflict_attr}')
    claim_tier = evrec.get("claim_tier")
    relationship = (f'claim tier {claim_tier}: {evrec.get("tier_basis", "")}' if claim_tier
                    else f'claim relationship unresolved: {evrec.get("tier_basis", "not assessed")}' )
    topic_evidence = []
    for cand in it.get("_topic_candidates", []):
        hits = ", ".join(f'{e.get("match")} ({e.get("basis")})' for e in cand.get("evidence", [])[:3])
        topic_evidence.append(f'{cand.get("label")}: {hits}')
    if it.get("_example"):
        numbers_note = "the label was set when the example was chosen."
    else:
        numbers_note = f'{esc(why or "not assessed")}.'
        if coverage.get("total"):
            numbers_note += (f' Coverage {esc(coverage.get("seen", 0))}/{esc(coverage["total"])} '
                             f'figure-sentences.')
        if method == "local-model":
            numbers_note += (" A word search counted the sentences that matched. The label above comes "
                             "from an AI model that read the sentences itself, so the two can disagree.")
    provenance = (
        f'<details class="evidence-drawer" style="font-size:11px;color:{SLATE};margin-top:10px;padding-top:6px;border-top:1px dashed {LINE}">'
        f'<summary style="cursor:pointer;color:{NAVY};font-weight:600">Evidence and provenance &middot; inspect</summary>'
        f'<div style="margin-top:6px;line-height:1.4"><strong>Numbers:</strong> {numbers_note}'
        f'</div><div style="margin-top:3px"><strong>Source relationship:</strong> {esc(relationship)}.</div>'
        + (f'<div style="margin-top:3px"><strong>Topics:</strong> {esc("; ".join(topic_evidence))}</div>' if topic_evidence else "")
        + (f'<div style="margin-top:3px"><strong>Anchor:</strong> Withheld because multiple candidates tied.</div>'
           if it.get("_anchor_ambiguous") else "")
        + chain_html + '</details>')
    return f"""
    <article class="card" {data} style="border:1px solid {LINE};border-radius:10px;padding:16px 18px;
      margin:0 0 16px;background:{PAPER};box-shadow:{SHADOW};transition:box-shadow .15s ease">
      <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;font-size:12px;color:{SLATE};margin-bottom:6px">
        <span>{heading_meta}</span>
      </div>
      <div class="card-headline" style="font-size:16.5px;font-weight:600;color:{NAVY};line-height:1.4;margin:4px 0 8px">{headline_html}</div>
      <div style="margin:8px 0 6px">{''.join(chips)}</div>{owner_html}{mentions_html}
      <div style="display:flex;align-items:center;flex-wrap:wrap;gap:4px;font-size:12px;margin-top:6px">
        <span style="display:inline-block;padding:2px 8px;border-radius:4px;
              color:#fff;background:{dcol};font-weight:500">{esc(dlabel)}</span>{rmark}{flag}{xchip}{mchip}
      </div>
      {conflict_html}
      {anchor_html}
      {provenance}
    </article>"""


def freshness(built, fetched, mk, reg, releases=None, about=""):
    """Show daily input timestamps separately from the page build timestamp.

    The date of the news is the line that stays in view. The other dates, and `about`, fold
    under it on a phone, so that the first headline comes within the first screen.

    The retained reg argument is for caller compatibility. Curated reference dates belong
    to the historical panels and are never evidence that daily intake ran.
    """
    import datetime as _dt
    now = _dt.datetime.now(_dt.timezone.utc)

    # ⛔ Never compute a relative age here. Baked into static HTML it freezes: `now` and
    # the build time are the same instant, so every page shipped "(just now)" permanently
    # (caught 2026-07-30, 14h stale on the live site). Emit ISO, let the browser compute
    # the age at read time. JS off = absolute time, no age, which is true.
    def iso(ts):
        if not ts:
            return None
        for fmt in ("%Y-%m-%d %H:%M UTC", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d"):
            try:
                d = _dt.datetime.strptime(ts.strip(), fmt)
                if d.tzinfo is None:
                    d = d.replace(tzinfo=_dt.timezone.utc)
                # A date-only value carries no time, so mark it: reporting midnight in
                # hours claims a precision the source never had.
                return d.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") + (
                    "|dateonly" if fmt == "%Y-%m-%d" else "")
            except ValueError:
                continue
        return None

    parts = []
    for label, ts in (("News feed", fetched),
                      ("Model releases", (releases or {}).get("generated", "")),
                      ("Market quotes", (mk or {}).get("generated", "")),
                      ("Page built", built)):
        if not ts:
            parts.append(f'<span style="margin-right:16px">{esc(label)}: '
                         f'<strong>date unavailable</strong></span>')
            continue
        a = iso(ts)
        if not a:
            parts.append(f'<span style="margin-right:16px">{esc(label)}: '
                         f'<strong>date unavailable</strong></span>')
            continue
        # Only the ISO date/time separator, not every T: a blanket replace turns
        # "06:32 UTC" into "06:32 U C".
        shown = re.sub(r"(?<=\d)T(?=\d)", " ", ts).replace("+00:00", "")
        age = (f' <span class="age" data-ts="{esc(a)}" style="color:{SLATE}"></span>'
               if a else "")
        parts.append(f'<span style="margin-right:16px;white-space:nowrap">'
                     f'<span style="color:{SLATE}">{esc(label)}</span> '
                     f'<strong style="color:{BODY}">{esc(shown)}</strong>{age}</span>')
    if not parts:
        return ""
    return (f'<details class="freshness-strip" data-wide-open style="font-size:12px;margin:0 0 14px;'
            f'padding:7px 12px;border:1px solid {LINE};border-radius:6px;background:{PAPER}">'
            f'<summary>{parts[0]} <span class="about-word">About this page</span></summary>'
            f'<div class="about-dates">{"".join(parts[1:])}</div>{about}</details>')


def reference_notice(label, date):
    """Label a manually maintained snapshot without asserting current verification."""
    import datetime as _dt
    date = str(date or "")
    try:
        _dt.date.fromisoformat(date)
    except ValueError:
        stamp = "date unavailable"
    else:
        stamp = (f'{esc(date)} <span class="age" '
                 f'data-ts="{esc(date)}T00:00:00Z|dateonly"></span>')
    return (f'<p class="reference-notice"><strong>{esc(label)}: historical snapshot.</strong> '
            f'Recorded {stamp}. Not refreshed by the daily news pipeline; '
            f'current status is unverified.</p>')


def deflation_panel(reg):
    """The deflation register: claims where a checkable figure came back different.

    This is CONTENT, not another explainer. The tier map explains the colour scale and the
    neutrality panel explains the method; this shows the method applied to named cases. It
    is the one thing here that states an outcome rather than a flag, so every row carries
    the corrected figure and where it came from, and rows arrive only via an explicit
    publication mark on the private register.

    ⛔ The claim side describes WHERE A FIGURE CIRCULATES. It is not an attribution and must
    not be formatted as one. Naming individual creators would make this a list of people
    being corrected; the register grades the number. The checkable weight therefore sits
    entirely on the corrected side, which is what the publication gate in make_registers.py
    tests. Do not add a channel, a title or a URL to the claim side.
    """
    rows = (reg or {}).get("deflations") or []
    if not rows:
        return ""
    trs = []
    for r in rows:
        tier = r.get("tier")
        dot = ""
        if tier and int(tier) in TIER:
            dot = (f'<span title="register tier {esc(tier)}: {esc(TIER[int(tier)][1])}" '
                   f'style="display:inline-block;width:9px;height:9px;border-radius:2px;'
                   f'background:{TIER[int(tier)][0]};margin-right:5px"></span>')
        mult = esc(r.get("multiple", ""))
        trs.append(
            f'<div style="padding:9px 0;border-bottom:1px solid {LINE}">'
            f'<div style="font-size:13px;color:{BODY}">{dot}<strong>{esc(r.get("claim",""))}</strong></div>'
            f'<div style="font-size:12px;color:{SLATE};margin-top:2px" '
            f'title="Where the figure circulates, described by genre and register tier. '
            f'Not an attribution to a named person.">'
            f'circulating via {esc(r.get("source",""))}</div>'
            f'<div style="font-size:12.5px;color:{BODY};margin-top:4px">'
            f'<strong>Correction:</strong> {esc(r.get("corrected",""))}'
            f'{f" <span style=\'color:{TIER[5][0]};font-weight:600\'>({mult})</span>" if mult else ""}</div>'
            f'<div style="font-size:12px;color:{SLATE};margin-top:2px">{esc(r.get("error",""))}</div>'
            f'</div>')
    return (
        f'<details class="railcard"><summary style="color:{NAVY};font-weight:600;'
        f'font-size:15px;cursor:pointer">Deflation register '
        f'<span style="font-weight:400;color:{SLATE};font-size:12px">({len(trs)})</span>'
        f'</summary>'
        f'<div style="font-size:12px;color:{SLATE};margin:6px 0">'
        f'Claims where the checkable figure came back different, with the correction and '
        f'where it came from. <strong>This register grades the number, not the person.</strong> '
        f'A figure taken from video or press is described by genre and register tier rather '
        f'than named, so the claim line says where it circulates and is not an attribution; '
        f'the checkable weight sits on the corrected line, which is what a reader should '
        f'test. The dot is the tier carried by the public register row. '
        f'Being wrong once is not a verdict on a source.</div>'
        f'{"".join(trs)}</details>')


def legend():
    rows = "".join(
        f'<div style="display:flex;align-items:center;font-size:12px;color:{BODY};margin:2px 0">'
        f'<span style="display:inline-block;width:14px;height:14px;border-radius:3px;'
        f'background:{TIER[t][0]};margin-right:8px"></span>Tier {t}: '
        f'{esc(lbl)}</div>' for t, lbl in SOURCE_TIER.items())
    return (f'<div style="border:1px solid {LINE};border-radius:8px;padding:12px 14px;'
            f'margin:0 0 18px;background:{PAPER}"><div style="font-weight:600;color:{NAVY};'
            f'margin-bottom:6px">Source-class key</div>{rows}</div>')


def gov_conflict_panel(gc):
    """Render the disclosed-conflict panel for government-on-AI (data in gov_conflict.json).
    Flag, not narrate: a sourced, claim-relative structural conflict, not an accusation."""
    if not gc:
        return ""
    hats = "".join(
        f'<div style="margin:4px 0"><strong style="color:{NAVY}">{esc(h["hat"])}.</strong> {esc(h["detail"])}</div>'
        for h in gc.get("hats", []))
    rows = "".join(
        f'<tr><td style="padding:4px 10px;border-bottom:1px solid {LINE}">{esc(r["company"])}</td>'
        f'<td style="padding:4px 10px;border-bottom:1px solid {LINE};font-size:12px">{esc(r["position"])}</td>'
        f'<td style="padding:4px 10px;border-bottom:1px solid {LINE};text-align:center;font-size:12px">{esc(r["status"])}</td>'
        f'<td style="padding:4px 10px;border-bottom:1px solid {LINE};font-size:12px;color:{SLATE}">{esc(r["layer"])}</td></tr>'
        for r in gc.get("roster", []))
    sep = "".join(f'<li style="margin:2px 0">{esc(s)}</li>' for s in gc.get("separate", []))
    return (
        f'<details class="govconflict" style="border:1px solid {LINE};'
        f'border-radius:8px;padding:12px 16px;margin:0 0 18px;background:{PAPER}">'
        f'<summary style="font-weight:600;color:{NAVY};cursor:pointer">{esc(gc.get("title",""))}</summary>'
        f'<div style="font-size:13px;color:{BODY};margin-top:10px">{esc(gc.get("intro",""))}</div>'
        f'<div style="font-size:13px;margin:10px 0">{hats}</div>'
        f'<div style="font-size:12px;color:{SLATE};margin:6px 0 8px">{esc(gc.get("roster_note",""))}</div>'
        f'<table style="border-collapse:collapse;width:100%;font-size:13px">'
        f'<thead><tr><th style="text-align:left;padding:4px 10px;color:{SLATE}">Company</th>'
        f'<th style="text-align:left;padding:4px 10px;color:{SLATE}">Government position</th>'
        f'<th style="padding:4px 10px;color:{SLATE}">Status</th>'
        f'<th style="text-align:left;padding:4px 10px;color:{SLATE}">Stack layer</th></tr></thead>'
        f'<tbody>{rows}</tbody></table>'
        f'<div style="font-size:12px;color:{BODY};margin-top:10px"><strong>Kept separate (not equity):</strong>'
        f'<ul style="margin:4px 0 0 18px;padding:0">{sep}</ul></div>'
        f'<div style="font-size:11px;color:{SLATE};margin-top:10px">Sources: {esc(gc.get("sources",""))}</div>'
        f'<div style="font-size:11px;color:{SLATE};margin-top:6px"><strong>Conflict of interest:</strong> '
        f'{esc(gc.get("coi",""))}</div></details>')


def ai_watch_panel(reg):
    """AI Watch: a historical resolution calendar and gauge readings, curated
    public rows extracted from the maintainer's working tracker. Each gauge carries its
    recorded as-of date; rendering the page does not refresh its evidence."""
    if not reg:
        return ""
    def anchor_bit(a):
        if not a:
            return ""
        return (f'<div style="font-size:11px;margin-top:3px"><a href="https://doi.org/{esc(a["doi"])}" '
                f'style="color:{NAVY}">Related research: {esc(a["label"])} (DOI)</a></div>')
    rows = "".join(
        f'<tr><td style="padding:6px 10px;border-bottom:1px solid {LINE};white-space:nowrap;'
        f'vertical-align:top;font-weight:600;color:{NAVY}">{esc(r["label"])}</td>'
        f'<td style="padding:6px 10px;border-bottom:1px solid {LINE}">{esc(r["question"])}'
        f'<div style="font-size:12px;color:{SLATE};margin-top:2px">Settles on: {esc(r["settles"])}</div>'
        f'{anchor_bit(r.get("anchor"))}</td></tr>'
        for r in reg.get("rows", []))
    gauges = "".join(
        f'<div style="border:1px solid {LINE};border-radius:6px;padding:8px 12px;margin:6px 0;background:{ALT}">'
        f'<div style="font-weight:600;color:{NAVY}">{esc(g["name"])} '
        f'<span style="font-weight:400;color:{SLATE};font-size:11px">(as of {esc(g.get("as_of",""))})</span></div>'
        f'<div style="font-size:13px;margin-top:3px">{esc(g["reading"])}</div>'
        f'<div style="font-size:12px;color:{SLATE};margin-top:3px">Watch: {esc(g["watch"])}</div>'
        + (f'<div style="font-size:12px;color:{SLATE};margin-top:3px">{esc(g["context"])}</div>' if g.get("context") else "")
        + '</div>'
        for g in reg.get("gauges", []))
    gauge_block = (f'<div style="font-weight:600;color:{NAVY};font-size:13px;margin:12px 0 4px">'
                   f'Historical gauge readings</div>{gauges}') if gauges else ""
    return (
        f'<details class="aiwatch" style="border:1px solid {LINE};border-radius:8px;'
        f'padding:12px 16px;margin:0 0 18px;background:{PAPER}">'
        f'<summary style="font-weight:600;color:{NAVY};cursor:pointer">{esc(reg.get("title","AI Watch"))}</summary>'
        f'<div style="font-size:13px;color:{BODY};margin:10px 0">{esc(reg.get("intro",""))}</div>'
        f'<div style="font-weight:600;color:{NAVY};font-size:13px;margin:8px 0 4px">Resolution calendar</div>'
        f'<table style="border-collapse:collapse;width:100%;font-size:13px"><tbody>{rows}</tbody></table>'
        f'{gauge_block}'
        f'<div style="font-size:11px;color:{SLATE};margin-top:10px">{esc(reg.get("provenance",""))} '
        f'{esc(reg.get("note",""))}</div></details>')


def parse_date(s):
    """Best-effort parse of the mixed feed date formats (RFC-822, ISO, YYYY-MM, YYYY)
    to a sortable aware datetime. Undated sinks to the bottom."""
    from email.utils import parsedate_tz
    from datetime import datetime, timezone
    s = (s or "").strip()
    floor = datetime.min.replace(tzinfo=timezone.utc)
    if not s:
        return floor
    # ISO first: handles 2024-08-22 and 2026-07-10T09:59
    try:
        d = datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    # RFC-822 / feed dates, lenient (accepts date-only "Sat, 11 Jul 2026")
    t = parsedate_tz(s)
    if t is not None:
        try:
            return datetime(*t[:6], tzinfo=timezone.utc)
        except (TypeError, ValueError):
            pass
    # RFC-822 with weekday (feeds use date-only "Sat, 11 Jul 2026"), partial ISO, year-only
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S", "%a, %d %b %Y",
                "%d %b %Y", "%Y-%m", "%Y", "%b %Y"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return floor


def fmt_date(s):
    """Uniform display date; falls back to the original string if unparseable."""
    from datetime import datetime, timezone
    d = parse_date(s)
    if d == datetime.min.replace(tzinfo=timezone.utc):
        return s or ""
    return d.strftime("%d %b %Y")


def day_words(first, last=None):
    """'22 December 2026', or '16 to 20 December 2026' for a span of days."""
    last = last or first
    end = f"{last.day} {last:%B %Y}"
    if first == last:
        return end
    if (first.year, first.month) == (last.year, last.month):
        return f"{first.day} to {end}"
    if first.year == last.year:
        return f"{first.day} {first:%B} to {end}"
    return f"{first.day} {first:%B %Y} to {end}"


def day_heading(d, today):
    """Coarse buckets, NOT one heading per day, and always plain dates.

    ⛔ Never "Today" or "Yesterday": the words are fixed in the page when it is built, and
    from midnight on they are wrong.

    A per-day heading spans the full grid width, so a day with one item leaves the rest of
    the row empty. On 2026-07-30 that produced 14 headings for 36 items (2.6 items per day)
    and the middle column read as mostly whitespace. Four buckets keep the chronology
    legible and let cards fill their rows; each card already carries its own exact date.
    """
    from datetime import timedelta
    delta = (today - d.date()).days
    if delta <= 1:
        return day_words(d.date())
    if delta < 7:
        return day_words(today - timedelta(days=6), today - timedelta(days=2))
    if delta < 31:
        return day_words(today - timedelta(days=30), today - timedelta(days=7))
    return "Before " + day_words(today - timedelta(days=30))


def group_by_day(items, registry, plain, mk, tmap, ev=None, spans=None):
    """Render items under day headings. Items are already sorted newest first.

    Undated items render under "Date not stated" at the end rather than being dropped or
    silently sorted to one end of the list.
    """
    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).date()
    floor = datetime.min.replace(tzinfo=timezone.utc)
    out, current = [], object()
    for it in items:
        d = parse_date(it.get("date", ""))
        head = "Date not stated" if d == floor else day_heading(d, today)
        if head != current:
            out.append(
                f'<div class="dayhead" style="font-size:12px;font-weight:600;color:{SLATE};'
                f'text-transform:uppercase;letter-spacing:.04em;margin:18px 0 8px;'
                f'padding-bottom:4px;border-bottom:1px solid {LINE}">{esc(head)}</div>')
            current = head
        out.append(item_card(it, registry, plain, mk, tmap, ev, spans))
    return (f'<p id="feed-empty" role="status" hidden>No items match these filters.</p>'
            f'<div class="feedgrid">{"".join(out)}</div>')


def alert_day(alert):
    """The day the board made this record, in words. It is not the date of the document."""
    try:
        return day_words(datetime.date.fromisoformat(str(alert.get("timestamp", ""))[:10]))
    except ValueError:
        return ""


def newest_per_document(alerts):
    """[(newest record, [its earlier versions])], newest document first.

    A changed document gets a new record and the old one stays in the bank. Side by side
    the two look equally current, so the page shows the newest and folds the rest.
    """
    groups = {}
    for alert in sorted(alerts, key=lambda a: str(a.get("timestamp", "")), reverse=True):
        groups.setdefault(alert.get("url") or id(alert), []).append(alert)
    return [(versions[0], versions[1:]) for versions in groups.values()]


# The radar's buttons: (label, the data-pri values it shows). The first is on when the page opens.
# It holds the records that nobody has assessed: they may matter, so only priority 5 waits.
RADAR_PRIORITIES = (("1 to 4 and not assessed", "1 2 3 4 unassessed"), ("1 and 2", "1 2"), ("5", "5"),
                    ("Not assessed", "unassessed"), ("All", ""))


def radar_filter(newest):
    """Buttons for priority and region. Without the script every record shows and no button does."""
    def chips(kind, options):
        return "".join(
            f'<button type="button" class="radar-chip{" active" if i == 0 else ""}" '
            f'data-radar="{kind}" data-values="{esc(values)}" aria-pressed="{"true" if i == 0 else "false"}">'
            f'{esc(label)}</button>' for i, (label, values) in enumerate(options))
    regions = sorted({a.get("jurisdiction") for a in newest if a.get("jurisdiction")})
    row = 'style="display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin:0 0 8px;font-size:13px"'
    return (
        f'<div id="radar-filter" hidden>'
        f'<div {row} role="group" aria-label="Priority"><span>Priority, 1 is the highest:</span>'
        f'{chips("pri", RADAR_PRIORITIES)}</div>'
        f'<div {row} role="group" aria-label="Region"><span>Region:</span>'
        f'{chips("jur", [("All", "")] + [(r, r) for r in regions])}</div>'
        f'<p id="radar-count" role="status" style="font-size:13px;margin:0 0 14px"></p></div>')


def sovereign_radar_tab(alerts=None, health=None):
    reg_alerts_path = os.path.join(HERE, "data", "regulatory_alerts.json")

    if alerts is None:
        alerts = []
        if os.path.isfile(reg_alerts_path):
            alerts = load_json(reg_alerts_path)

    if alerts:
        validate_regulatory_alerts(alerts)

    def record_card(a, earlier_html=""):
        method = a.get("evaluation_method")
        priority = evaluated_alert_priority(a)
        withdrawal = a.get("assessment_withdrawal")
        if withdrawal:
            badge_bg, badge_lbl = "#64748b", "Assessment withdrawn"
            priority_key = "unassessed"
        elif method == "legacy-unassessed":
            badge_bg, badge_lbl = "#64748b", "Legacy unassessed"
            priority_key = "unassessed"
        elif priority is None:
            badge_bg, badge_lbl = "#64748b", "Unassessed"
            priority_key = "unassessed"
        else:
            badge_bg = {1: "#b23b2e", 2: "#cc7a33", 3: "#c7a53b", 4: "#4a5568"}.get(priority, "#64748b")
            if method == "human":
                suffix = "human-reviewed"
            elif method == "administrative-noise-rule":
                suffix = "deterministic rule"
            else:
                suffix = "evaluated candidate"
            badge_lbl = f"P{priority} {suffix}"
            priority_key = priority

        if method == "legacy-unassessed":
            duty_text = "Legacy duty field unassessed"
            duty_style = f"color:#64748b;background:{ALT}"
        elif not has_valid_alert_evaluation(a):
            duty_text = "Duty unassessed"
            duty_style = f"color:#64748b;background:{ALT}"
        elif a.get("is_operator_duty_shift"):
            duty_text = "Possible duty shift, unverified"
            duty_style = "font-weight:600;color:#fff;background:#2f7d4f"
        else:
            duty_text = "No evaluated duty flag"
            duty_style = f"color:#64748b;background:{ALT}"
        duty_badge = (
            f'<span style="display:inline-block;padding:2px 7px;border-radius:4px;'
            f'font-size:11px;{duty_style};margin-left:6px">{duty_text}</span>'
        )

        model = a.get("model")
        method_text = f"{method}: {model}" if model else method
        if method == "local-model" and a.get("assessment_version") not in (3, 4):
            method_text += "; historical snippet assessment, full source not captured"
        if a.get("reviewed") is True:
            review_text = "human-reviewed"
        elif a.get("reviewed") is False:
            review_text = "not human-reviewed"
        else:
            review_text = "human review state not recorded"
        queue_text = f"Source queue: {a.get('source_queue_priority')} (processing order only)"
        legacy_text = ""
        if method == "legacy-unassessed":
            legacy_text = (
                f'<div style="font-size:11px;color:{SLATE};margin-top:4px">'
                f'Legacy raw priority: P{esc(a.get("legacy_raw_priority"))}. '
                f'Evaluation provenance was not stored.</div>'
            )
        withdrawal_html = (f'<div style="margin-top:6px"><strong>Withdrawn:</strong> {esc(withdrawal["reason"])}</div>' if withdrawal else "")
        capture_url = a.get("source_capture_url", "")
        capture_html = (f'<div><a href="{esc(capture_url)}" rel="noopener" target="_blank">Captured source</a></div>'
                        if public_url(capture_url) else "")
        method_html = (
            f'<div style="font-size:11px;color:{SLATE};margin-top:7px">'
            f'Method: {esc(method_text)}. Status: {esc(review_text)}. {esc(queue_text)}.</div>'
            f'<div style="font-size:11px;color:{SLATE};overflow-wrap:anywhere">{esc(coverage_text(a))}</div>'
            f'{capture_html}{legacy_text}{withdrawal_html}'
        )

        stat_ref = a.get("statutory_reference")
        stat_ref_html = f'<div style="font-size:12px;margin:6px 0;font-family:monospace;background:{ALT};padding:3px 8px;border-radius:4px;border:1px solid {LINE};color:{NAVY}"><strong>Statutory basis:</strong> {esc(stat_ref)}</div>' if stat_ref else ""

        action_trigger = a.get("actionable_trigger") if not withdrawal else None
        trigger_html = f'<div style="font-size:12px;color:{SLATE};margin-top:6px;padding-top:6px;border-top:1px dashed {LINE}"><strong>Actionable trigger:</strong> {esc(action_trigger)}</div>' if action_trigger else ""

        dur_html = f'<span style="font-size:11px;color:#94a3b8;margin-left:auto">{a.get("eval_duration_sec", 0)}s</span>' if a.get("eval_duration_sec") else ""

        day = alert_day(a)
        day_text = (f'{"Assessed" if has_valid_alert_evaluation(a) else "Recorded"} {day}'
                    if day else "Date of the record not stated")

        return (
            f'<div class="radar-card" data-pri="{priority_key}" data-jur="{esc(a.get("jurisdiction",""))}" style="border:1px solid {LINE};border-radius:8px;padding:14px 16px;background:{PAPER};margin-bottom:14px;box-shadow:{SHADOW}">'
            f'<div style="display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:8px">'
            f'<span style="display:inline-block;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:600;color:#fff;background:{badge_bg}">{badge_lbl}</span>'
            f'{duty_badge}'
            f'<span style="font-size:12px;font-weight:600;color:{NAVY};margin-left:6px">{esc(a.get("jurisdiction","Global"))}</span>'
            f'<span style="font-size:12px;color:{SLATE}">&middot; {esc(a.get("source","Gazette"))}</span>'
            f'<span class="radar-date" style="font-size:12px;color:{SLATE}">&middot; {esc(day_text)}</span>'
            f'{dur_html}'
            f'</div>'
            f'<a href="{esc(a.get("url","#"))}" target="_blank" rel="noopener" style="font-size:15px;font-weight:600;color:{NAVY};text-decoration:none;display:block;margin-bottom:6px">{esc(a.get("title",""))} &#x2197;</a>'
            f'{stat_ref_html}'
            f'<div style="font-size:13px;color:{BODY};line-height:1.5">{"Preserved withdrawn assessment: " if withdrawal else ""}{esc(a.get("summary_finding", a.get("summary","")))}</div>'
            f'{method_html}'
            f'{trigger_html}'
            f'{earlier_html}'
            f'</div>'
        )

    documents = newest_per_document(alerts)
    cards = []
    for newest, earlier in documents:
        folded = ""
        if earlier:
            folded = (
                f'<details class="radar-earlier" style="font-size:12px;margin-top:10px">'
                f'<summary style="cursor:pointer;color:{NAVY}">Earlier versions of this record '
                f'({len(earlier)})</summary><div style="margin-top:10px">'
                + "".join(record_card(a) for a in earlier) + '</div></details>')
        cards.append(record_card(newest, folded))

    if health is None:
        state_path = os.path.join(HERE, "data", "surveillance_store.json")
        if os.path.isfile(state_path):
            with open(state_path, encoding="utf-8") as handle:
                health = json.load(handle)
        else:
            health = {}
    health_text = run_health_text(health)
    # The time and the state of the last sweep stay in view. The full report folds under them.
    last_sweep = re.sub(r"T(\d\d:\d\d):[\d.]+\+00:00", r" \1 UTC", health_text.split(". ", 1)[0])
    health_text += " " + source_health_text(health)
    summary_banner = (
        f'<div style="border:1px solid var(--border);border-left:4px solid var(--accent);border-radius:8px;padding:14px 18px;margin-bottom:20px;background:{PAPER};box-shadow:{SHADOW}">'
        f'<div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px">'
        f'<div><h3 style="margin:0 0 4px;font-size:17px;color:{NAVY}">Sovereign Watch: Global AI Regulatory Radar</h3>'
        f'<div style="font-size:14px;color:{BODY}">Notices from government bodies, read by machine for new AI rules. '
        f'Machine output is not a legal finding. {esc(last_sweep)}.</div>'
        f'<details style="font-size:13px;color:{SLATE};margin-top:8px"><summary style="cursor:pointer;color:{NAVY}">'
        f'How to read the records, and what the last sweep left out</summary>'
        f'<div style="margin-top:8px">Local jurisdiction-pack changes are monitored privately and do not enter this public bank. Source queue order, evaluated priority and human review are displayed separately. Older assessment priorities classify instrument type; versions 3 and 4 also require AI relevance. Version 4 records identify extracted text or passages only, with passages read and left; omitted text is unassessed. Not evaluated documents are listed by reason and are checked again.</div><div style="margin-top:8px;font-size:13px">{esc(health_text)}</div></details></div>'
        f'<div style="display:flex;gap:8px;font-size:12px">'
        f'<span style="padding:4px 8px;background:var(--pill-bg);border-radius:4px;color:var(--pill-fg)"><strong>{len(documents)}</strong> documents, {len(alerts)} records</span>'
        f'<span style="padding:4px 8px;background:var(--ok-bg);border-radius:4px;color:var(--ok-fg)">Daily pass</span>'
        f'</div></div></div>'
    )

    if not alerts:
        return summary_banner + f'<div style="padding:20px;background:{PAPER};border-radius:8px;border:1px solid {LINE}">No active sovereign radar alerts banked.</div>'
    return summary_banner + radar_filter([a for a, _ in documents]) + f'<div class="radar-grid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(480px,1fr));gap:16px">{"".join(cards)}</div>'


def harnesses_tab(data=None):
    """Render source-separated harness references without inventing one ranking."""
    path = os.path.join(HERE, "harnesses.json")
    if data is None:
        data = load_json(path) if os.path.isfile(path) else {}
    if not data:
        return (
            f'<div style="padding:20px;background:{PAPER};border-radius:8px;'
            f'border:1px solid {LINE}">No harness landscape sources banked.</div>'
        )
    validate_harnesses(data)
    colours = {
        "usage-ranking": "#2563eb",
        "multi-source-catalogue": "#15803d",
        "curated-catalogue": "#7c3aed",
        "controlled-benchmark": "#b45309",
    }
    cards = []
    for entry in data["sources"]:
        colour = colours[entry["source_kind"]]
        cards.append(
            f'<div style="border:1px solid {LINE};border-top:3px solid {colour};'
            f'border-radius:12px;padding:18px 20px;background:{PAPER};box-shadow:none">'
            f'<div style="display:flex;align-items:center;gap:9px;flex-wrap:wrap">'
            f'<a href="{esc(entry["url"])}" target="_blank" rel="noopener" '
            f'style="font-size:15px;font-weight:700;color:{NAVY};text-decoration:none">'
            f'{esc(entry["name"])} &#x2197;</a>'
            f'<span style="font-size:10px;padding:2px 7px;border-radius:4px;color:#fff;'
            f'background:{colour}">{esc(entry["status_label"])}</span></div>'
            f'<div style="font-size:13px;color:{BODY};margin-top:8px;line-height:1.5">'
            f'{esc(entry["observed_signal"])}</div>'
            f'<div style="font-size:12px;color:{SLATE};margin-top:7px;line-height:1.5">'
            f'Limit: {esc(entry["boundary"])}</div></div>'
        )
    references = "".join(
        f'<div style="padding:9px 0;border-bottom:1px solid {LINE}">'
        f'<a href="{esc(reference["url"])}" target="_blank" rel="noopener" '
        f'style="font-size:13px;font-weight:700;color:{NAVY};text-decoration:none">'
        f'{esc(reference["name"])} &#x2197;</a>'
        f'<span style="font-size:10px;color:{SLATE};margin-left:7px">'
        f'{esc(reference["role"])}</span>'
        f'<div style="font-size:12px;color:{BODY};margin-top:4px;line-height:1.45">'
        f'{esc(reference["boundary"])}</div></div>'
        for reference in data["method_references"]
    )
    project = data["project_status"]
    project_source = project["source"]
    return (
        f'<section style="max-width:1200px">'
        f'<div style="border:1px solid {LINE};border-top:3px solid var(--accent);'
        f'border-radius:12px;padding:20px 22px;margin-bottom:18px;background:{PAPER};'
        f'box-shadow:none"><h2 style="margin:0 0 5px;color:{NAVY};font-size:19px">'
        f'{esc(data["title"])}</h2><div style="font-size:13px;color:{BODY};line-height:1.55">'
        f'{esc(data["scope"])}</div><div style="font-size:12px;color:{SLATE};margin-top:8px">'
        f'{esc(data["method"]["order"])}</div>'
        f'<div style="font-size:12px;color:{SLATE};margin-top:5px">'
        f'{esc(data["method"]["limits"])}</div>'
        f'<div style="font-size:12px;color:{SLATE};margin-top:8px">'
        f'Sources checked {esc(data["checked_date"])} &middot; '
        f'{len(data["sources"])} public source types</div></div>'
        f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));'
        f'gap:16px">{"".join(cards)}</div>'
        f'<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,280px),1fr));'
        f'gap:16px;margin-top:18px">'
        f'<div style="border:1px solid {LINE};border-radius:12px;padding:16px 18px;'
        f'background:{PAPER}"><div style="font-size:14px;font-weight:700;color:{NAVY}">'
        f'Benchmark method references</div>{references}</div>'
        f'<details style="border:1px solid {LINE};border-radius:12px;padding:16px 18px;'
        f'background:{PAPER}"><summary style="font-size:14px;font-weight:700;color:{NAVY};'
        f'cursor:pointer">{esc(project["title"])}</summary>'
        f'<div style="font-size:12px;color:{BODY};margin-top:9px;line-height:1.5">'
        f'{esc(project["summary"])}</div>'
        f'<div style="font-size:12px;color:{SLATE};margin-top:7px;line-height:1.5">'
        f'{esc(project["boundary"])}</div>'
        f'<div style="font-size:11px;color:{SLATE};margin-top:8px">'
        f'<a href="{esc(project_source["url"])}" target="_blank" rel="noopener" '
        f'style="color:{NAVY}">Snapshot evidence at {esc(project_source["commit"][:12])}</a>'
        f' &middot; {esc(project_source["evidence_date"])}</div></details></div>'
        f'<div style="font-size:12px;color:{SLATE};margin-top:14px;border-top:1px solid '
        f'{LINE};padding-top:10px">Conflict of interest: an OpenAI model implemented this '
        f'presentation, and Codex appears in the covered harness sources. The board therefore '
        f'displays each source and limit without supplying an OpenAI-authored winner.</div></section>'
    )


def main():
    watch_data = load_watch(os.path.join(HERE, "watch_calendar.json"))
    watch_html = watch_fragment(watch_data)
    watch_ics = calendar_ics(watch_data)
    import argparse
    ap = argparse.ArgumentParser(description="Render the AI News Board.")
    ap.add_argument("--plain", action="store_true",
                    help="turn source-class tiers OFF: no tier colours, bars, key or "
                         "tier map. Sources shown plain. The other axes (denominator, track "
                         "record, citation chain, anchors) are unaffected.")
    plain = ap.parse_args().plain

    import datetime as _dt
    built = _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    data = load_json(SRC)
    mk, tmap = load_market()
    if mk:
        mk["strip_equities"] = load_json(os.path.join(HERE, "ticker_map.json"))["strip"]["equities"]
    registry = load_registry()
    reviewed = [dict(it, reviewed=it.get("reviewed", True), _example=True) for it in data["items"]]
    for it in reviewed:
        it["topics"] = [it["topic"]] if it.get("topic") else []

    # Method disclosures and the contestable tier registry.
    neutrality_html = tiermap_html = ""
    tm_path = os.path.join(HERE, "tier_map.json")
    tm = load_json(tm_path) if os.path.isfile(tm_path) else {}
    if tm and not plain:
        contest = tm.get("contest", {})
        disclosures = [
            "Research Protocol intake may carry source_class_tier as routing metadata only. It cannot accept, reject or prioritise a claim.",
            "A story can have more than one topic.",
            "ArXiv, DOI and official links found in an article are typed as article-linked primaries. A link is not treated as proof that the document supports the headline.",
        ]
        dl = "".join(f'<li style="margin:3px 0">{esc(x)}</li>' for x in disclosures)
        neutrality_html = (
            f'<section style="border:1px solid {LINE};border-radius:8px;padding:12px 16px;'
            f'margin:0 0 18px;background:{PAPER};box-shadow:{SHADOW}"><div style="font-weight:600;color:{NAVY};'
            f'margin-bottom:4px">Method and limits</div>'
            f'<ul style="margin:4px 0 0 18px;padding:0;font-size:13px;color:{BODY}">{dl}</ul>'
            f'<div style="font-size:12px;color:{SLATE};margin-top:8px">Conflict of interest: '
            f'an Anthropic model helped build the original method and tiers. An OpenAI model '
            f'implemented the current source-class split, label provenance and anchor rules. '
            f'OpenAI and Anthropic are subjects on the board. Neither model is an independent '
            f'auditor of work from its own lab.</div></section>')
        erows = "".join(
            f'<tr><td style="padding:4px 10px;border-bottom:1px solid {LINE};vertical-align:top">'
            f'<span style="display:inline-block;width:12px;height:12px;border-radius:2px;'
            f'background:{TIER[int(e["tier"])][0]};margin-right:6px"></span>{esc(e["entity"])}'
            f'{" (conflict disclosed)" if e.get("coi") else ""}</td>'
            f'<td style="padding:4px 10px;border-bottom:1px solid {LINE};text-align:center">{esc(e["tier"])}</td>'
            f'<td style="padding:4px 10px;border-bottom:1px solid {LINE};font-size:12px;color:{SLATE}">{esc(e["basis"])}</td></tr>'
            for e in tm.get("entities", []))
        srows = "".join(
            f'<tr><td style="padding:4px 10px;border-bottom:1px solid {LINE}">'
            f'{esc(spec["label"])}</td><td style="padding:4px 10px;border-bottom:1px solid '
            f'{LINE};text-align:center">{esc(spec["tier"])}</td><td style="padding:4px 10px;'
            f'border-bottom:1px solid {LINE};font-size:12px;color:{SLATE}">'
            f'{esc(spec["basis"])}</td></tr>'
            for spec in tm.get("source_types", {}).values())
        contest_line = (f'Contest any cell: email <a href="mailto:{esc(contest.get("email",""))}" '
                        f'style="color:{NAVY}">{esc(contest.get("email",""))}</a> or fork '
                        f'<code>tier_map.json</code>. {esc(contest.get("how",""))}')
        tiermap_html = (
            f'<details style="border:1px solid {LINE};border-radius:8px;padding:10px 14px;'
            f'margin:0 0 18px;background:{PAPER}"><summary style="font-weight:600;color:{NAVY};'
            f'cursor:pointer">Tier registries: every class with its basis</summary>'
            f'<div style="font-size:12px;color:{SLATE};margin:6px 0 8px">{contest_line}</div>'
            f'<div style="font-size:13px;font-weight:600;color:{NAVY};margin:8px 0 4px">'
            f'Source classes</div>'
            f'<table style="border-collapse:collapse;width:100%;font-size:13px">'
            f'<thead><tr><th style="text-align:left;padding:4px 10px;color:{SLATE}">Class</th>'
            f'<th style="padding:4px 10px;color:{SLATE}">Tier</th>'
            f'<th style="text-align:left;padding:4px 10px;color:{SLATE}">Observable basis</th></tr></thead>'
            f'<tbody>{srows}</tbody></table>'
            f'<div style="font-size:13px;font-weight:600;color:{NAVY};margin:12px 0 4px">'
            f'Claim-relationship examples</div>'
            f'<table style="border-collapse:collapse;width:100%;font-size:13px">'
            f'<thead><tr><th style="text-align:left;padding:4px 10px;color:{SLATE}">Entity</th>'
            f'<th style="padding:4px 10px;color:{SLATE}">Tier</th>'
            f'<th style="text-align:left;padding:4px 10px;color:{SLATE}">Observable basis</th></tr></thead>'
            f'<tbody>{erows}</tbody></table></details>')

    # merge the live feed if fetch_feeds.py has produced it
    # Citation chains and the per-article evidence counts.
    ev_path = os.path.join(HERE, "article_evidence.json")
    ev = load_json(ev_path) if os.path.isfile(ev_path) else {}
    # Figure sentences and publisher tags are the checkable evidence for topic candidates.
    sp_path = os.path.join(HERE, "article_spans.json")
    _spans = load_json(sp_path) if os.path.isfile(sp_path) else {}
    feed_path = os.path.join(HERE, "feed_items.json")
    incoming = []
    fetched = ""
    if os.path.isfile(feed_path):
        feed = load_json(feed_path)
        fetched = feed.get("fetched", "")
        incoming = [dict(it, reviewed=it.get("reviewed", False)) for it in feed.get("items", [])]
        for it in incoming:
            if it.get("reviewed") and it.get("topic"):
                it["topics"] = [it["topic"]]
                continue
            match = match_item(it, _spans, registry)
            it["topics"] = [c["topic"] for c in match["topics"]]
            it["_topic_candidates"] = match["topics"]
            it["_anchor_match"] = match["anchor"]
            it["_anchor_ambiguous"] = match["ambiguous"]

        # freshest first: order the live feed by parsed date, newest at the top
        incoming.sort(key=lambda it: parse_date(it.get("date", "")), reverse=True)

    reviewed.sort(key=lambda it: parse_date(it.get("date", "")), reverse=True)
    items = reviewed + incoming
    validate_board(items, _spans, ev, registry, tm.get("source_types", {}))
    organisations = load_json(os.path.join(HERE, "org_registry.json"))
    for item in items:
        item["_registry_conflicts"] = registry_conflicts(item, tm, organisations)

    primary_sources = article_primary_sources(items, ev)
    source_rows = []
    for source in primary_sources:
        search_blob = (
            f'{source["label"]} {source["kind"]} {source["article_headline"]}'.lower()
        )
        source_rows.append(
            f'<div class="scholarrow" data-search="{esc(search_blob)}" '
            f'style="padding:8px 0;border-bottom:1px solid {LINE}">'
            f'<span style="display:inline-block;font-size:10px;padding:1px 7px;border-radius:4px;'
            f'color:#fff;background:{TIER[2][0]};margin-right:6px">'
            f'{esc(source["kind"])}</span>'
            f'<a href="{esc(source["url"])}" target="_blank" rel="noopener noreferrer" '
            f'style="color:{NAVY};font-weight:600;font-size:13px;text-decoration:none">'
            f'{esc(source["label"])} &#x2197;</a>'
            f'<div style="font-size:11px;color:{SLATE};margin-top:3px">Linked from: '
            f'<a href="{esc(source["article_url"])}" target="_blank" '
            f'rel="noopener noreferrer" style="color:{SLATE}">'
            f'{esc(source["article_headline"])}</a></div></div>'
        )

    # Model releases: models that reached OpenRouter or the Hugging Face API in the last 60 days.
    # ⛔ Do not make the open vs API-only split the headline. The two sides are not collected
    # the same way (OpenRouter in full, Hugging Face a fixed org list capped at 5 repos each),
    # so the totals are not comparable. See fetch_releases.py.
    # ⛔ Do not grade an API-only model as a lesser release. It is shipped and serving traffic.
    # Whether the weights are published is an attribute of the row, nothing more.
    # ⛔ Never add benchmark scores here. That is a leaderboard, and a percentage with no
    # stated denominator is the defect this board flags elsewhere.
    rel_path = os.path.join(HERE, "releases.json")
    rd = {"releases": [], "counts": {}, "window_days": 60, "disclosure": ""}
    rrows = []
    if os.path.isfile(rel_path):
        rd = load_json(rel_path)
        for r in rd.get("releases", []):
            closed = r.get("evidence") == "closed"
            # ⛔ Keep this badge neutral. Motive-tier colours here read as a grade.
            badge_col = SLATE
            badge = "API only" if closed else "open weights"
            rrows.append(
                f'<div class="scholarrow" data-search="{esc((r.get("id","") + " " + r.get("lab","")).lower())}" '
                f'style="padding:7px 0;border-bottom:1px solid {LINE}">'
                f'<div style="font-size:11px;color:{SLATE}">{esc(r.get("date",""))} '
                f'&middot; {esc(r.get("lab",""))}'
                f'<span title="{esc(r.get("evidence_note",""))}" style="display:inline-block;'
                f'font-size:10px;padding:1px 6px;margin-left:6px;border-radius:4px;color:#fff;'
                f'background:{badge_col}">{badge}</span></div>'
                f'<a href="{esc(r.get("url",""))}" style="color:{NAVY};font-weight:600;'
                f'font-size:13px;text-decoration:none">{esc(r.get("model",""))}</a></div>')

    # Ten rows stand open and the rest are one click away, so the total is never a number the
    # reader cannot follow. ⛔ Rows are LISTINGS, not models: repackaged copies of one model
    # are rows of their own here, so never call the total a number of models.
    release_rows_html = "".join(rrows[:10])
    if len(rrows) > 10:
        release_rows_html += (
            f'<details style="font-size:12px;margin-top:8px"><summary style="cursor:pointer;color:{NAVY}">'
            f'Show the other {len(rrows) - 10}</summary>{"".join(rrows[10:])}</details>')

    # Upcoming & announced models: pre-release milestones, restricted previews and target dates
    up_path = os.path.join(HERE, "upcoming_models.json")
    upcoming_html = ""
    up_data = {"upcoming": [], "disclosure": ""}
    up_rows = []
    if os.path.isfile(up_path):
        up_data = load_json(up_path)
        import datetime as _dt
        _today = _dt.date.today()
        for u in up_data.get("upcoming", []):
            st = u.get("status", "announced")
            # Lens 7: date the data, not the upload. An announcement carried forward
            # unchecked is not a live target, so make the decay visible.
            _lv = u.get("last_verified") or u.get("announced_date") or ""
            _stale_days = None
            try:
                _stale_days = (_today - _dt.date.fromisoformat(_lv)).days
            except (TypeError, ValueError):
                _stale_days = None
            _stale = _stale_days is not None and _stale_days > 90
            if st == "target_delayed":
                badge_bg = "#b91c1c"
            elif st == "access_restricted":
                badge_bg = "#d97706"
            elif st == "in_training":
                badge_bg = "#4b5563"
            else:
                badge_bg = SLATE
            up_rows.append(
                f'<div class="scholarrow" data-search="{esc((u.get("model","") + " " + u.get("lab","")).lower())}" '
                f'style="padding:7px 0;border-bottom:1px solid {LINE}">'
                f'<div style="font-size:11px;color:{SLATE}">{esc(u.get("announced_date",""))} '
                f'&middot; {esc(u.get("lab",""))}'
                f'<span title="{esc(u.get("notes",""))}" style="display:inline-block;'
                f'font-size:10px;padding:1px 6px;margin-left:6px;border-radius:4px;color:#fff;'
                f'background:{badge_bg}">{esc(u.get("status_label", st))}</span>'
                + (f'<span title="last verified {esc(_lv)}, {_stale_days} days ago" '
                   f'style="display:inline-block;font-size:10px;padding:1px 6px;margin-left:4px;'
                   f'border-radius:4px;color:#fff;background:#7c2d12">STALE {_stale_days}d</span>'
                   if _stale else "")
                + '</div>'
                f'<a href="{esc(u.get("url",""))}" target="_blank" rel="noopener" style="color:{NAVY};font-weight:600;'
                f'font-size:13px;text-decoration:none">{esc(u.get("model",""))}</a>'
                f'<div style="font-size:11px;color:{SLATE};margin-top:2px">Target: {esc(u.get("target_window",""))}'
                f'<span style="color:{SLATE};opacity:.75"> &middot; verified {esc(_lv)}</span></div>'
                f'</div>')
        if up_rows:
            upcoming_html = (
                f'<details style="border:1px solid {LINE};border-left:4px solid {TIER[3][0]};'
                f'border-radius:8px;padding:12px 16px;margin:0 0 12px;background:{PAPER}">'
                f'<summary style="color:{NAVY};font-size:15px;font-weight:600;cursor:pointer">'
                f'Upcoming &amp; Announced <span style="font-weight:400;color:{SLATE};font-size:12px">'
                f'({len(up_rows)})</span></summary>'
                f'<div style="font-size:13px;color:{SLATE};margin:6px 0 8px">'
                f'Historical pre-release commitments. These records are not part of the daily '
                f'release refresh; their current status has not been rechecked.</div>'
                + "".join(up_rows)
                + f'<details style="font-size:11px;color:{SLATE};margin-top:8px">'
                f'<summary style="cursor:pointer;color:{NAVY}">Tracking announced vs delivered</summary>'
                f'<div style="margin-top:6px;line-height:1.5">'
                f'{esc(up_data.get("disclosure",""))}</div></details></details>')

    # Search and market signals: Google Trends, Google News clusters and market anomalies.
    trend_path = os.path.join(HERE, "data", "trend_alerts.json")
    t_rows = []
    crit_drops = []
    if os.path.isfile(trend_path):
        td_data = load_json(trend_path)
        msig = td_data.get("market_signals", {})
        crit_drops = msig.get("critical_drops", [])
        surges = msig.get("breakouts", []) + msig.get("surges", [])
        for d in crit_drops[:3]:
            t_rows.append(
                f'<div class="scholarrow" style="padding:6px 0;border-bottom:1px solid {LINE}">'
                f'<span style="display:inline-block;font-size:10px;padding:1px 6px;border-radius:4px;color:#fff;background:#b91c1c;margin-right:6px">Drop {d["change_pct"]:+.1f}%</span>'
                f'<strong style="color:{NAVY};font-size:13px">{esc(d["ticker"])}</strong> '
                f'<span style="color:{SLATE};font-size:11px">(${d.get("price",0):.2f})</span>'
                f'</div>')
        for s in surges[:3]:
            t_rows.append(
                f'<div class="scholarrow" style="padding:6px 0;border-bottom:1px solid {LINE}">'
                f'<span style="display:inline-block;font-size:10px;padding:1px 6px;border-radius:4px;color:#fff;background:#15803d;margin-right:6px">Rally {s["change_pct"]:+.1f}%</span>'
                f'<strong style="color:{NAVY};font-size:13px">{esc(s["ticker"])}</strong> '
                f'<span style="color:{SLATE};font-size:11px">(${s.get("price",0):.2f})</span>'
                f'</div>')
        for signal in td_data.get("search_trend_matches", [])[:3]:
            categories = ", ".join(signal.get("categories", []))
            t_rows.append(
                f'<div class="scholarrow" data-search="{esc(categories.lower())}" '
                f'style="padding:7px 0;border-bottom:1px solid {LINE}">'
                f'<div style="font-size:11px;color:{SLATE}">'
                f'<span style="display:inline-block;font-size:10px;padding:1px 6px;'
                f'border-radius:4px;color:#fff;background:#2563eb;margin-right:4px">'
                f'Google Trends {esc(signal.get("geo", ""))}</span>'
                f'{esc(signal.get("traffic", "traffic not stated"))}</div>'
                f'<div style="font-size:12px;font-weight:600;color:{NAVY};margin-top:3px">'
                f'{esc(signal.get("query", ""))}</div>'
                f'<div style="font-size:11px;color:{SLATE};margin-top:2px">'
                f'{esc(categories)}</div></div>'
            )
        for dom in td_data.get("targeted_domain_signals", []):
            cat_name = dom.get("category", "")
            cat_col = dom.get("color", NAVY)
            for art in dom.get("articles", [])[:1]:
                t_rows.append(
                    f'<div class="scholarrow" data-search="{esc(cat_name.lower())}" style="padding:7px 0;border-bottom:1px solid {LINE}">'
                    f'<div style="font-size:11px;color:{SLATE}"><span style="display:inline-block;font-size:10px;padding:1px 6px;border-radius:4px;color:#fff;background:{cat_col};margin-right:4px">{esc(cat_name)}</span> {esc(art.get("pub_date",""))}</div>'
                    f'<a href="{esc(art.get("url",""))}" target="_blank" rel="noopener" style="color:{NAVY};font-weight:600;font-size:12px;text-decoration:none;display:block;margin-top:2px">{esc(art.get("title",""))}</a>'
                    f'<div style="font-size:11px;color:{SLATE}">{esc(art.get("source",""))}</div>'
                    f'</div>')

    # Audio and video releases: the engines the Releases pane above cannot see.
    # ⛔ These rows never join the Releases pane and these counts are never summed with it.
    # Two routes, two windows: that pane is OpenRouter plus a 13-organisation Hugging Face
    # list over 60 days, this one an 11-maker list over its own window. See fetch_releases.py.
    # ⚠️ The tab is built only when releases.json carries an `av_releases` key, so a file
    # written before that key existed shows the three-pane rail unchanged. An empty list
    # still shows the window and the no-route makers rather than hiding the gap.
    av_rows_data = rd.get("av_releases")
    av_c = rd.get("av_counts", {}) or {}
    av_rows_html = []
    av_nav_btn = ""
    av_pane_html = ""
    if av_rows_data is not None:
        for r in av_rows_data:
            av_kind = r.get("kind", "")
            # ⚠️ These two colours mark modality, not quality. The neutral-badge rule in the
            # releases block is about grading a release; audio and video are not ranks.
            kind_col = "#4338ca" if av_kind == "video" else "#0f766e"
            folded = r.get("folded", 0)
            if r.get("kind_from") == "pipeline":
                src_short = "tag"
                src_title = "kind decided by the maker's own pipeline declaration"
            else:
                src_short = "name"
                src_title = "kind decided by a word in the repository's own name"
            av_rows_html.append(
                f'<div class="scholarrow" data-search="{esc((r.get("model","") + " " + r.get("lab","") + " " + av_kind).lower())}" '
                f'style="padding:7px 0;border-bottom:1px solid {LINE}">'
                f'<div style="font-size:11px;color:{SLATE}">'
                # ⚠️ The date is repository creation, which can sit either side of a public
                # release. The disclosure says so for the section; the row's own source
                # sentence says it again here, where the date is read.
                f'<span title="{esc(r.get("source",""))}">{esc(r.get("date",""))}</span> '
                f'&middot; {esc(r.get("lab",""))}'
                f'<span title="{esc(src_title)}" style="display:inline-block;'
                f'font-size:10px;padding:1px 6px;margin-left:6px;border-radius:4px;color:#fff;'
                f'background:{kind_col}">{esc(av_kind)}</span>'
                f'<span title="{esc(src_title)}" style="display:inline-block;font-size:10px;'
                f'padding:1px 5px;margin-left:4px;border-radius:4px;border:1px solid {LINE};'
                f'color:{SLATE}">{src_short}</span>'
                + (f'<span title="packaging or pretrained-base copies of this same release, '
                   f'folded into this row rather than listed again" style="display:inline-block;'
                   f'font-size:10px;padding:1px 5px;margin-left:4px;border-radius:4px;'
                   f'border:1px solid {LINE};color:{SLATE}">+{folded} folded</span>'
                   if folded else "")
                + '</div>'
                f'<a href="{esc(r.get("url",""))}" target="_blank" rel="noopener" '
                f'title="{esc(r.get("evidence_note",""))}" '
                f'style="color:{NAVY};font-weight:600;font-size:13px;text-decoration:none">'
                f'{esc(r.get("model",""))}</a></div>')
        av_nr = rd.get("av_no_route") or []
        av_nr_html = ""
        if av_nr:
            av_nr_html = (
                f'<div style="margin-top:10px;border-top:1px solid {LINE};padding-top:8px">'
                f'<div style="font-size:10px;font-weight:700;text-transform:uppercase;'
                f'letter-spacing:.05em;color:{SLATE};margin-bottom:4px">Watched, no keyless '
                f'route ({len(av_nr)})</div>'
                + "".join(
                    f'<div style="font-size:11px;color:{SLATE};padding:3px 0;line-height:1.4">'
                    f'<strong style="color:{NAVY}">{esc(x.get("maker",""))}</strong>: '
                    f'{esc(x.get("note",""))} <span style="opacity:.75">(checked '
                    f'{esc(x.get("checked",""))})</span></div>' for x in av_nr)
                + '</div>')
        av_nav_btn = (
            f'<button class="rail-nav-btn" data-rail-target="pane-av" style="flex:1;'
            f'padding:8px 2px;border:none;background:transparent;color:{SLATE};'
            f'border-radius:6px;font-size:11px;font-weight:600;cursor:pointer;'
            f'line-height:1.25">Audio &amp; video ({len(av_rows_data)})</button>')
        av_pane_html = (
            f'<div id="pane-av" class="rail-pane" style="display:none;padding:12px 14px;'
            f'max-height:calc(100vh - 120px);overflow-y:auto">'
            f'<div style="font-size:12px;color:{SLATE};margin-bottom:8px">'
            f'<strong>{av_c.get("total", len(av_rows_data))} audio and video releases</strong> '
            f'in the last {rd.get("av_window_days", "")} days, {av_c.get("audio", 0)} audio and '
            f'{av_c.get("video", 0)} video, from {av_c.get("labs", 0)} of '
            f'{av_c.get("orgs_watched", 0)} organisations watched. '
            f'{av_c.get("folded", 0)} packaging or pretrained-base copies were folded into '
            f'these rows.</div>'
            + ("".join(av_rows_html) if av_rows_html else
               f'<div style="font-size:12px;color:{SLATE}">No repository of a watched '
               f'organisation has a release date inside this window.</div>')
            + av_nr_html
            + f'<details style="font-size:11px;color:{SLATE};margin-top:10px">'
            f'<summary style="cursor:pointer;color:{NAVY}">Sourcing &amp; method limits</summary>'
            f'<div style="margin-top:6px;line-height:1.4">'
            f'{esc(rd.get("av_disclosure",""))}</div></details>'
            f'</div>')

    # Unified Segmented Right Rail
    rail_tabbed_html = (
        f'<div class="rail-container" style="border:1px solid {LINE};border-radius:10px;background:{PAPER};box-shadow:{SHADOW};overflow:hidden">'
        f'<div class="rail-nav" style="display:flex;background:{ALT};border-bottom:1px solid {LINE};padding:4px;gap:4px">'
        f'<button class="rail-nav-btn active" data-rail-target="pane-releases" style="flex:1;padding:8px 2px;border:none;background:{PAPER};color:{NAVY};border-radius:6px;font-size:11px;font-weight:600;cursor:pointer;box-shadow:0 1px 2px rgba(0,0,0,0.06)">Releases ({len(rrows)})</button>'
        + av_nav_btn
        + f'<button class="rail-nav-btn" data-rail-target="pane-trends" style="flex:1;padding:8px 2px;border:none;background:transparent;color:{SLATE};border-radius:6px;font-size:11px;font-weight:600;cursor:pointer">Search &amp; market ({len(t_rows)})</button>'
        f'<button class="rail-nav-btn" data-rail-target="pane-sources" style="flex:1;padding:8px 2px;border:none;background:transparent;color:{SLATE};border-radius:6px;font-size:11px;font-weight:600;cursor:pointer">Sources ({len(primary_sources)})</button>'
        f'</div>'
        f'<div id="pane-releases" class="rail-pane active" style="display:block;padding:12px 14px;max-height:calc(100vh - 120px);overflow-y:auto">'
        f'<div style="font-size:12px;color:{SLATE};margin-bottom:8px"><strong>{len(rrows)} listings</strong> in the last {rd.get("window_days", 60)} days, newest first. One model can appear more than once, for example as a smaller or repackaged copy for other hardware.</div>'
        + release_rows_html
        + f'<details style="font-size:11px;color:{SLATE};margin-top:10px">'
        f'<summary style="cursor:pointer;color:{NAVY}">Sourcing &amp; method limits</summary>'
        f'<div style="margin-top:6px;line-height:1.4">{esc(rd.get("disclosure",""))}</div></details>'
        f'</div>'
        + av_pane_html
        + f'<div id="pane-trends" class="rail-pane" style="display:none;padding:12px 14px;max-height:calc(100vh - 120px);overflow-y:auto">'
        f'<div style="font-size:12px;color:{SLATE};margin-bottom:8px">Google Trends search spikes, Google News research-topic clusters and symmetrical market anomalies.</div>'
        + "".join(t_rows)
        + f'<details style="font-size:11px;color:{SLATE};margin-top:10px">'
        f'<summary style="cursor:pointer;color:{NAVY}">Streams &amp; methodology</summary>'
        f'<div style="margin-top:6px;line-height:1.4">Google Trends RSS is checked for US and GB mass-market searches against the published seven-topic taxonomy. Google News Search RSS supplies topic clusters. Market rows use the thresholds recorded in trend_monitor.py. A signal is a lead, not evidence that a claim is true.</div></details>'
        f'</div>'
        f'<div id="pane-sources" class="rail-pane" style="display:none;padding:12px 14px;max-height:calc(100vh - 120px);overflow-y:auto">'
        f'<div style="font-size:12px;color:{SLATE};margin-bottom:8px">Primary documents extracted from current article links. A link is checkable, but its presence does not establish that it supports the article headline.</div>'
        + "".join(source_rows)
        + f'</div>'
        f'</div>'
    )

    # Executive strip contains observed rows only. Missing inputs omit a card.
    exec_cards = []
    rel_first = (rd.get("releases") or [None])[0]
    if rel_first:
        exec_cards.append(
            f'<div class="exec-card" style="border:1px solid {LINE};border-left:4px solid {NAVY};border-radius:8px;padding:10px 14px;background:{PAPER};box-shadow:{SHADOW}">'
            f'<div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:{SLATE};margin-bottom:3px">Newest model listing</div>'
            f'<div style="font-size:13px;font-weight:600;color:{NAVY};line-height:1.3">'
            f'{esc(rel_first.get("model", ""))} <span style="font-size:11px;font-weight:400;color:{SLATE}">'
            f'({esc(rel_first.get("lab", ""))} &middot; {esc(rel_first.get("date", ""))})'
            f'</span></div></div>'
        )
    primary_first = primary_sources[0] if primary_sources else None
    if primary_first:
        shown_title = primary_first["label"]
        exec_cards.append(
            f'<div class="exec-card" style="border:1px solid {LINE};border-left:4px solid {TIER[2][0]};border-radius:8px;padding:10px 14px;background:{PAPER};box-shadow:{SHADOW}">'
            f'<div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:{SLATE};margin-bottom:3px">Article-linked primary</div>'
            f'<div style="font-size:13px;font-weight:600;line-height:1.3"><a href="{esc(primary_first["url"])}" target="_blank" rel="noopener" style="color:{NAVY};text-decoration:none">{esc(shown_title)} &#x2197;</a></div></div>'
        )
    if crit_drops:
        drop = crit_drops[0]
        exec_cards.append(
            f'<div class="exec-card" style="border:1px solid {LINE};border-left:4px solid #b91c1c;border-radius:8px;padding:10px 14px;background:{PAPER};box-shadow:{SHADOW}">'
            f'<div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:{SLATE};margin-bottom:3px">Market anomaly</div>'
            f'<div style="font-size:13px;font-weight:600;color:{NAVY};line-height:1.3">'
            f'{esc(drop.get("ticker", ""))} {drop.get("change_pct", 0):+.1f}% as of '
            f'{esc(drop.get("asof", "date not stated"))}</div></div>'
        )
    # It stands above the news, and on a phone right after it: the styles show one of the two. An
    # order set by styles alone would leave the keyboard and a screen reader in the old order.
    above_news, after_news = (
        f'<div class="exec-strip {place}" style="display:grid;grid-template-columns:'
        f'repeat({max(1, len(exec_cards))},1fr);gap:12px;margin:0 0 20px">'
        f'{"".join(exec_cards)}</div>' if exec_cards else ""
        for place in ("above-news", "after-news")
    )

    # board-level aggregates (over everything)
    all_tiers, entity_counts = {}, {}
    for it in items:
        # Unidentified entities are not an entity. Counting "" here would print a blank
        # row in the most-covered table; counting the domain (the old fetch_feeds
        # fallback) printed outlet names as if they were the claimant.
        if it.get("entity"):
            entity_counts[it["entity"]] = entity_counts.get(it["entity"], 0) + 1
        for s in it["sources"]:
            t = int(s["source_tier"])
            all_tiers[t] = all_tiers.get(t, 0) + 1

    movers = "".join(
        f'<tr><td style="padding:4px 10px;border-bottom:1px solid {LINE}">{esc(e)}</td>'
        f'<td style="padding:4px 10px;border-bottom:1px solid {LINE};text-align:right">{n}</td></tr>'
        for e, n in sorted(entity_counts.items(), key=lambda kv: -kv[1]))

    # freshest news leads; curated anchored examples (seed, some pre-2026) sit below.
    owner_note_html = owner_note(owner_counts([ev.get(source_url(it)) for it in incoming]))
    feed_block = ""
    if incoming:
        feed_block = (
            f'<h2 class="latest-head" style="color:{NAVY};font-size:18px;margin:0 0 4px">Latest</h2>'
            + MACHINE_LABEL_NOTE
            + group_by_day(incoming, registry, plain, mk, tmap, ev, _spans))
    # Collapsed: reference material sitting in a news position. It is nine static cards
    # under a live feed, so it opens on demand rather than lengthening every scroll.
    seed_block = (
        f'<details style="margin:28px 0 0"><summary style="color:{NAVY};font-size:18px;'
        f'font-weight:600;cursor:pointer">Anchored examples '
        f'<span style="font-weight:400;color:{SLATE};font-size:13px">'
        f'({len(reviewed)})</span></summary>'
        f'<div style="color:{SLATE};font-size:13px;margin:6px 0 12px">'
        f'Curated claims each carried against a published base rate, kept for reference. '
        f'Newest first, spanning Aug 2024 to Apr 2026. These are fixed exhibits, not news, '
        f'so they sit outside the staleness cutoffs that drop old items from the feed. '
        f'Read them as dated claims rather than current ones.</div>'
        f'<div class="feedgrid">'
        + "".join(item_card(it, registry, plain, mk, tmap, ev) for it in reviewed)
        + '</div></details>')
    cards = feed_block + after_news + seed_block

    # Source-tier UI is optional: --plain drops the key, registry and source bar.
    legend_html = "" if plain else legend()
    plain_note = ("" if not plain else
        f'<div style="border:1px solid {LINE};border-radius:8px;padding:10px 14px;'
        f'margin:0 0 18px;background:{PAPER};font-size:13px;color:{BODY}">'
        f'<strong style="color:{NAVY}">Source-class tiering is off.</strong> Sources are shown '
        f'without incentive colouring. Figures, track-record and anchor flags are '
        f'unchanged.</div>')
    sourcemix_html = ("" if plain else
        f'<div style="border:1px solid {LINE};border-radius:8px;padding:12px 14px;margin:0 0 18px;background:{PAPER};box-shadow:{SHADOW}">'
        f'<div style="font-weight:600;color:{NAVY};margin-bottom:6px">Source mix across all items</div>'
        f'{bar(all_tiers)}'
        f'<table style="border-collapse:collapse;font-size:13px;margin-top:12px;width:100%">'
        f'<thead><tr><th style="text-align:left;padding:4px 10px;color:{SLATE}">Most-covered entity</th>'
        f'<th style="text-align:right;padding:4px 10px;color:{SLATE}">Items</th></tr></thead>'
        f'<tbody>{movers}</tbody></table></div>')

    # Method stands under the news in one closed panel, and the line above the news links to it.
    # The plain words and the owner note stay when the source tiers are switched off.
    registry_html = "" if plain else (
        f'<div class="tierui" style="border:0!important;margin-top:12px">'
        f'{legend_html}{neutrality_html}{tiermap_html}{sourcemix_html}</div>')
    about_html = (
        f'<details id="method" class="method" style="border:1px solid {LINE};border-radius:8px;'
        f'padding:10px 14px;margin:28px 0 18px;background:{PAPER}">'
        f'<summary style="font-weight:600;color:{NAVY};cursor:pointer">Method</summary>'
        f'{METHOD_HTML}{owner_note_html if incoming else ""}{registry_html}</details>')

    # disclosed-conflict panel: the US government's three hats on AI (gov_conflict.json).
    # Shown in both modes: conflict disclosure is independent of source classification.
    gc_path = os.path.join(HERE, "gov_conflict.json")
    govconflict_html = ""
    gc_data = {}
    gc_date = None
    if os.path.isfile(gc_path):
        gc_data = load_json(gc_path)
        gc_match = re.search(r"\bVerified (\d{4}-\d{2}-\d{2})\.", str(gc_data.get("sources", "")))
        gc_date = gc_match.group(1) if gc_match else None
        govconflict_html = gov_conflict_panel(gc_data)

    # Historical resolution calendar and gauge readings (registers.json)
    reg_path = os.path.join(HERE, "registers.json")
    ai_watch_html = deflation_html = ""
    if os.path.isfile(reg_path):
        _reg = load_json(reg_path)
        ai_watch_html = ai_watch_panel(_reg)
        deflation_html = deflation_panel(_reg)

    # ---- sidebar controls: search + topic/tier filters + live tier toggle ----
    topic_counts, tiers_present = {}, set()
    for it in items:
        topics = it.get("topics") or []
        if not topics:
            topic_counts[""] = topic_counts.get("", 0) + 1
        for tp in topics:
            topic_counts[tp] = topic_counts.get(tp, 0) + 1
        for s in it["sources"]:
            tiers_present.add(int(s["source_tier"]))
    topic_labels = {k: v["label"] for k, v in registry.items()} | {"": "Untagged"}
    topic_boxes = "".join(
        f'<label><input type="checkbox" class="f-topic" value="{esc(k)}" checked> '
        f'{esc(topic_labels.get(k, k or "Untagged"))} '
        f'<span style="color:{SLATE}">({topic_counts[k]})</span></label>'
        for k in topic_labels if k in topic_counts)
    tier_boxes = "".join(
        f'<label><input type="checkbox" class="f-tier" value="{t}" checked> '
        f'<span style="display:inline-block;width:10px;height:10px;border-radius:2px;'
        f'background:{TIER[t][0]};margin-right:4px"></span>Tier {t}: {esc(SOURCE_TIER[t])}</label>'
        for t in sorted(tiers_present))
    btn_label = "Show source tiers" if plain else "Hide source tiers"
    # Model releases and the primary-paper panel live in the RIGHT RAIL (.rail), level with
    # the top of the feed, his call 2026-08-14. Two prior arrangements were both wrong and
    # both are recorded so neither gets retried:
    #   (a) folded into the collapsed panel BELOW the whole feed. Behind a click and past a
    #       full scroll of cards, so nobody reached them.
    #   (b) stacked full-width ABOVE {cards}. Read without a click, but pushed the first news
    #       card ~2,400px down, about two and a half screens on a 1080p display.
    # A rail fixes both: visible without a click, level with the first card, costs the feed
    # no vertical space. Both render as <details open>. Method stays collapsed in the main
    # column because it is reference, not news.
    # ⛔ Do not move either panel back into the main column in either direction.
    # ⚠️ The ids and classes below are the JS contract (#q, .f-topic, .f-tier, #conflictonly,
    # #tiertoggle, #count). Renaming any of them silently breaks filtering.
    # Controls live in the left column, in <aside class="side">. Search stays in view; the rest
    # folds, closed as written and opened on a wide window by WIDE_OPEN_SCRIPT.
    category_chips_html = (
        f'<div class="filter-chips" style="display:flex;flex-wrap:wrap;gap:5px;margin:8px 0 14px">'
        f'<button class="filter-chip active" data-chip="all">All</button>'
        f'<button class="filter-chip" data-chip="models">Models</button>'
        f'<button class="filter-chip" data-chip="hardware">Grid &amp; Hardware</button>'
        f'<button class="filter-chip" data-chip="regulation">Regulation</button>'
        f'<button class="filter-chip" data-chip="labour">Labour &amp; Cost</button>'
        f'</div>'
    )

    view_toggle_html = (
        f'<div class="view-toggle" style="display:flex;background:var(--bg-card);padding:3px;border-radius:6px;margin-bottom:14px">'
        f'<button id="btn-digest" class="vmode-btn active" style="flex:1;padding:6px;border:none;border-radius:4px;font-size:11px;font-weight:600;cursor:pointer;background:{PAPER};color:{NAVY};box-shadow:0 1px 2px rgba(0,0,0,0.08)">Casual Digest</button>'
        f'<button id="btn-audit" class="vmode-btn" style="flex:1;padding:6px;border:none;border-radius:4px;font-size:11px;font-weight:600;cursor:pointer;background:transparent;color:{SLATE}">Full Audit</button>'
        f'</div>'
    )

    sidebar_html = (
        f'<input id="q" class="search" type="search" aria-label="Search the news" placeholder="Search feed and sources...">'
        f'<details class="filters" data-wide-open><summary>Filter the news '
        f'<span id="count" class="count"></span></summary><div class="filter-body">'
        f'{view_toggle_html}'
        f'<div class="fgroup"><h4>Domain Quick Filters</h4>{category_chips_html}</div>'
        f'<div class="fgroup"><h4>Topics</h4>{topic_boxes}</div>'
        f'<div class="fgroup tierui"><h4>Source-class tier</h4>{tier_boxes}</div>'
        f'<div class="fgroup"><label><input type="checkbox" id="conflictonly"> '
        f'Disclosed conflict only</label></div>'
        f'<button id="tiertoggle" class="tierbtn">{btn_label}</button>'
        f'</div></details>')

    style_block = f"""<style>
  :root {{
    --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  }}
  html[data-theme="light"] {{
    --bg: #fff;
    --bg-card: #fff;
    --bg-hover: #f7fafc;
    --border: #e2e8f0;
    --border-bright: #a0aec0;
    --heading: #1a365d;
    --text: #2d3748;
    --text-muted: #4a5568;
    --text-dim: #4a5568;
    --accent: #2b6cb0;
    --shadow: 0 1px 2px rgba(26,54,93,.06), 0 1px 8px rgba(26,54,93,.04);
    --pill-bg: #f7fafc;
    --pill-fg: #1a365d;
    --warn-bg: #fffaf0;
    --alert-bg: #fee2e2;
    --alert-fg: #991b1b;
    --ok-bg: #ecfdf5;
    --ok-fg: #065f46;
  }}
  html[data-theme="dark"] {{
    --bg: #0f141d;
    --bg-card: #161d2b;
    --bg-hover: #1e293b;
    --border: #2a3444;
    --border-bright: #4a5568;
    --heading: #e2e8f0;
    --text: #e8edf4;
    --text-muted: #a0aec0;
    --text-dim: #a0aec0;
    --accent: #63b3ed;
    --shadow: 0 1px 3px rgba(0,0,0,0.5);
    --pill-bg: #1e293b;
    --pill-fg: #f1f5f9;
    --warn-bg: rgba(245,158,11,0.12);
    --alert-bg: rgba(220,38,38,0.18);
    --alert-fg: #fca5a5;
    --ok-bg: rgba(52,211,153,0.15);
    --ok-fg: #6ee7b7;
  }}
  body{{margin:0;background:var(--bg);color:var(--text);font-family:Arial,Helvetica,sans-serif;line-height:1.5;transition:background .15s, color .15s}}
  .wrap{{max-width:1680px;margin:0 auto;padding:0 20px 60px}}
  .header-bar{{position:sticky;top:0;z-index:50;display:grid;grid-template-columns:minmax(280px,1fr) auto;align-items:center;gap:20px;margin:0 -20px 14px;padding:11px 20px;border-bottom:1px solid var(--border);background:color-mix(in srgb,var(--bg) 94%,transparent);backdrop-filter:blur(14px)}}
  .header-kicker{{font-family:var(--mono);font-size:10px;font-weight:700;letter-spacing:.09em;color:var(--accent);text-transform:uppercase}}
  .header-title{{color:var(--heading);margin:2px 0 0;font-size:20px;line-height:1.15}}
  .header-copy{{color:var(--text-muted);font-size:12px;max-width:780px;margin-top:4px}}
  .header-actions{{display:flex;align-items:center;gap:8px}}
  .freshness-strip span{{white-space:normal!important}}
  .reference-notice{{padding:12px 16px;border-left:3px solid var(--accent);background:var(--bg-card);color:var(--text-muted);font-size:13px}}
  .layout > *, .card, .rail-container{{min-width:0;overflow-wrap:anywhere}}
  .theme-toggle-btn{{font-family:var(--mono);font-size:10px;padding:6px 9px;border-radius:2px;border:1px solid var(--border-bright);background:var(--bg-card);color:var(--text);cursor:pointer;display:inline-flex;align-items:center;gap:5px}}
  .theme-toggle-btn:hover{{border-color:var(--accent);color:var(--accent)}}
  .nav-tab-bar{{display:flex;flex-wrap:wrap;gap:2px;margin:14px 0 24px;padding:3px;width:fit-content;max-width:100%;border:1px solid var(--border);background:var(--bg-card)}}
  .nav-tab-btn{{display:inline-flex;align-items:center;gap:7px;padding:7px 11px;border-radius:2px;font-family:var(--mono);font-size:10.5px;font-weight:650;letter-spacing:.03em;text-transform:uppercase;cursor:pointer;border:0;background:transparent;color:var(--text-muted);transition:all .15s ease}}
  .nav-tab-btn:hover{{background:var(--bg-hover);border-color:var(--border-bright)}}
  .nav-tab-btn.active{{background:var(--heading);color:var(--bg);box-shadow:none}}
  .tab-badge{{display:inline-block;padding:1px 5px;border-radius:2px;font-size:9.5px;font-weight:700;background:var(--border);color:var(--heading)}}
  .nav-tab-btn.active .tab-badge{{background:rgba(255,255,255,.25);color:#fff}}
  .radar-badge{{background:var(--alert-bg);color:var(--alert-fg)}}
  .nav-tab-btn.active .radar-badge{{background:#dc2626;color:#fff}}
  .tab-pane{{display:none}}
  .tab-pane.active{{display:block}}
  .layout{{display:grid;grid-template-columns:260px minmax(0,1fr) 300px;gap:22px;align-items:start}}
  .side,.rail{{position:sticky;top:72px;max-height:calc(100vh - 88px);overflow-y:auto}}
  .main{{min-width:0}}
  .feedgrid{{display:block;border-top:2px solid var(--heading)}}
  .feedgrid .card{{margin:0!important;height:auto!important;box-sizing:border-box;background:transparent!important;border:0!important;border-bottom:1px solid var(--border)!important;border-radius:0!important;padding:18px 0!important;color:var(--text)!important;box-shadow:none!important}}
  .feedgrid .card:hover{{background:linear-gradient(90deg,transparent,var(--bg-hover),transparent)!important;box-shadow:none!important}}
  .card-headline a{{color:var(--heading)!important}}
  .card-headline a:hover{{color:var(--accent)!important}}
  .dayhead{{margin:26px 0 0;padding:0 0 8px;border-bottom:2px solid var(--heading);color:var(--heading);font-family:var(--mono);font-size:12px;text-transform:uppercase}}
  .secondary{{margin-top:28px;border-top:1px solid var(--border);padding-top:14px}}
  .railcard{{border:1px solid var(--border)!important;border-radius:2px!important;padding:12px 14px;margin:0 0 14px;background:var(--bg-card)!important;box-shadow:none!important;color:var(--text)!important}}
  .rail details{{border-radius:2px!important;box-shadow:none!important}}
  .search{{width:100%;padding:8px 10px;border:1px solid var(--border);background:var(--bg-card);color:var(--text);border-radius:2px;font-family:var(--mono);font-size:11px;margin-bottom:12px;box-sizing:border-box}}
  .filter-chip{{padding:4px 8px;border-radius:2px;font-family:var(--mono);font-size:10px;font-weight:600;border:1px solid var(--border-bright);background:var(--bg-card);color:var(--text-muted);cursor:pointer;transition:all .15s ease}}
  .filter-chip:hover{{background:var(--bg-hover);border-color:var(--border-bright)}}
  .filter-chip.active{{background:var(--heading);color:var(--bg);border-color:var(--heading)}}
  .fgroup{{margin-bottom:16px;font-size:13px}}
  .fgroup h4{{margin:0 0 6px;color:var(--heading);font-size:11px;text-transform:uppercase;letter-spacing:.05em}}
  .fgroup label{{display:block;margin:4px 0;cursor:pointer;color:var(--text)}}
  .tierbtn{{width:100%;padding:8px;border:1px solid var(--border-bright);background:var(--bg-card);color:var(--heading);border-radius:2px;cursor:pointer;font-family:var(--mono);font-size:10.5px}}
  .tierbtn:hover{{background:var(--bg-hover)}}
  .count{{font-size:12px;color:var(--text-muted);margin-top:12px}}
  body.mode-digest .evidence-drawer{{display:none}}
  body.mode-audit .evidence-drawer{{display:block!important}}
  body.plainmode .tierui{{display:none!important}}
  body.plainmode .tierchip{{background:var(--bg-card)!important;color:{BODY}!important;border:1px solid {LINE}!important}}
  .view-toggle,.vmode-btn{{border-radius:2px!important}}
  @media(max-width:1240px){{.layout{{grid-template-columns:240px minmax(0,1fr)}}.rail{{position:static;grid-column:1/-1;max-height:none;overflow:visible;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}}}}
  @media(max-width:900px){{.layout{{grid-template-columns:1fr}}.side,.rail{{position:static;max-height:none;overflow:visible}}.side{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}}.side .search,.side .view-toggle,.side .railcard{{grid-column:1/-1}}.exec-strip{{grid-template-columns:1fr!important}}}}
  @media(max-width:620px){{.header-bar{{grid-template-columns:1fr}}.header-actions{{justify-content:flex-start}}.rail{{display:block}}.nav-tab-bar{{width:100%}}.nav-tab-btn{{flex:1;justify-content:center}}}}
</style>"""

    style_block += "<style>" + '\n.watch-view{max-width:960px;margin:0 auto;font-size:15px;line-height:1.6}\n.watch-view h2,.watch-view h3,.watch-record h4{color:var(--heading)}\n.watch-view a,.watch-archive a{color:var(--heading);text-underline-offset:3px}\n.watch-government{border-left:3px solid var(--heading);padding:1px 20px;margin:20px 0 30px;background:var(--bg-card)}\n.watch-record{border-top:1px solid var(--border);padding:4px 0}\n.watch-record p{margin:6px 0}\n.watch-meta,.watch-date,.watch-status{font-size:12px;color:var(--text-muted)}\n.watch-row{border:1px solid var(--border);border-radius:5px;margin:10px 0;padding:12px 16px;background:var(--bg-card)}\n.watch-row summary{cursor:pointer;display:grid;grid-template-columns:1fr auto;gap:2px 12px}\n.watch-row summary strong{color:var(--heading);font-size:15px;grid-column:1}\n.watch-date{grid-column:1/-1}\n.watch-status{grid-column:2;grid-row:2}\n.watch-row dt{font-weight:650;margin-top:10px}\n.watch-row dd{margin:2px 0 0}\n.watch-sources{font-size:12px;padding-left:18px;overflow-wrap:anywhere}\n.watch-jump{background:none;border:0;padding:0;color:var(--heading);font:inherit;text-align:left;text-decoration:underline;cursor:pointer}\n.watch-jump:focus-visible,.watch-row summary:focus-visible,.watch-archive summary:focus-visible{outline:2px solid var(--heading);outline-offset:4px}\n.watch-archive{max-width:960px;margin:36px auto 0;padding-top:18px;border-top:1px solid var(--border)}\n.watch-archive>summary{font-weight:600;color:var(--heading);cursor:pointer}\n.watch-archive table{display:block;overflow-x:auto;max-width:100%}\n@media(max-width:620px){.watch-government{padding:1px 12px}.watch-row summary{grid-template-columns:1fr}.watch-status{grid-column:1;grid-row:3}.watch-row{padding:10px 12px}}\n' + "</style>"

    script_block = """<script>
(function(){
  var tabBtns = document.querySelectorAll('.nav-tab-btn');
  var tabPanes = document.querySelectorAll('.tab-pane');
  document.querySelectorAll('[data-watch-jump]').forEach(function(link){
    link.addEventListener('click', function(){
      var button = document.querySelector('.nav-tab-btn[data-target="tab-reference"]');
      if(button){ button.click(); button.focus(); }
    });
  });
  document.querySelectorAll('a[href="#method"]').forEach(function(link){
    link.addEventListener('click', function(){
      document.getElementById('method').open = true;
    });
  });
  tabBtns.forEach(function(btn){
    btn.addEventListener('click', function(){
      var targetId = btn.getAttribute('data-target');
      tabBtns.forEach(function(b){ b.classList.remove('active'); });
      tabPanes.forEach(function(p){ p.classList.remove('active'); p.style.display = 'none'; });
      btn.classList.add('active');
      var activePane = document.getElementById(targetId);
      if (activePane) {
        activePane.classList.add('active');
        activePane.style.display = 'block';
      }
    });
  });
})();

(function(){
  var btnDigest = document.getElementById('btn-digest');
  var btnAudit = document.getElementById('btn-audit');
  if (btnDigest && btnAudit) {
    document.body.classList.add('mode-digest');
    btnDigest.addEventListener('click', function(){
      document.body.classList.remove('mode-audit');
      document.body.classList.add('mode-digest');
      btnDigest.classList.add('active');
      btnDigest.style.background = 'var(--bg-card)';
      btnDigest.style.color = 'var(--heading)';
      btnDigest.style.boxShadow = '0 1px 2px rgba(0,0,0,0.08)';
      btnAudit.classList.remove('active');
      btnAudit.style.background = 'transparent';
      btnAudit.style.color = 'var(--text-muted)';
      btnAudit.style.boxShadow = 'none';
    });
    btnAudit.addEventListener('click', function(){
      document.body.classList.remove('mode-digest');
      document.body.classList.add('mode-audit');
      btnAudit.classList.add('active');
      btnAudit.style.background = 'var(--bg-card)';
      btnAudit.style.color = 'var(--heading)';
      btnAudit.style.boxShadow = '0 1px 2px rgba(0,0,0,0.08)';
      btnDigest.classList.remove('active');
      btnDigest.style.background = 'transparent';
      btnDigest.style.color = 'var(--text-muted)';
      btnDigest.style.boxShadow = 'none';
    });
  }

  // Right Rail Tab Switching
  document.querySelectorAll('.rail-nav-btn').forEach(function(btn){
    btn.addEventListener('click', function(){
      var target = btn.getAttribute('data-rail-target');
      document.querySelectorAll('.rail-nav-btn').forEach(function(b){
        b.classList.remove('active');
        b.style.background = 'transparent';
        b.style.color = 'var(--text-muted)';
        b.style.boxShadow = 'none';
      });
      document.querySelectorAll('.rail-pane').forEach(function(p){
        p.classList.remove('active');
        p.style.display = 'none';
      });
      btn.classList.add('active');
      btn.style.background = 'var(--bg-card)';
      btn.style.color = 'var(--heading)';
      btn.style.boxShadow = '0 1px 2px rgba(0,0,0,0.06)';
      var pane = document.getElementById(target);
      if (pane) {
        pane.classList.add('active');
        pane.style.display = 'block';
      }
    });
  });
})();

(function(){
  var box=document.getElementById('radar-filter');
  if(!box)return;
  // Earlier versions lie inside the card of their document and go with it.
  var cards=[].slice.call(document.querySelectorAll('.radar-grid > .radar-card'));
  var chips=[].slice.call(box.querySelectorAll('.radar-chip'));
  var pick={pri:'',jur:''};
  function apply(){
    var shown=0;
    cards.forEach(function(c){
      var ok=(!pick.pri||pick.pri.split(' ').indexOf(c.getAttribute('data-pri'))>-1)&&
             (!pick.jur||c.getAttribute('data-jur')===pick.jur);
      c.style.display=ok?'':'none'; if(ok)shown++;
    });
    document.getElementById('radar-count').textContent=shown+' of '+cards.length+' documents shown';
  }
  function press(chip){
    var kind=chip.getAttribute('data-radar');
    pick[kind]=chip.getAttribute('data-values');
    chips.forEach(function(c){
      if(c.getAttribute('data-radar')!==kind)return;
      c.classList.toggle('active',c===chip);
      c.setAttribute('aria-pressed',c===chip?'true':'false');
    });
    apply();
  }
  chips.forEach(function(chip){chip.addEventListener('click',function(){press(chip);});});
  box.hidden=false;
  chips.filter(function(c){return c.classList.contains('active');}).forEach(press);
})();

(function(){
  var q=document.getElementById('q');
  var tb=[].slice.call(document.querySelectorAll('.f-topic'));
  var tr=[].slice.call(document.querySelectorAll('.f-tier'));
  var cards=[].slice.call(document.querySelectorAll('.card'));
  var sch=[].slice.call(document.querySelectorAll('.scholarrow'));
  var cnt=document.getElementById('count');
  var cf=document.getElementById('conflictonly');
  var chips=[].slice.call(document.querySelectorAll('.filter-chip'));
  var domains={models:['models'],hardware:['power_demand','energy_forecast','chips'],
               regulation:['regulation'],labour:['work_automation','code_automation','cost']};
  function vals(a){return a.filter(function(b){return b.checked}).map(function(b){return b.value})}
  function apply(){
    var term=(q.value||'').toLowerCase().trim();
    var tp=vals(tb), ti=vals(tr), shown=0;
    var conly=cf&&cf.checked;
    cards.forEach(function(c){
      var okS=!term||(c.getAttribute('data-search')||'').indexOf(term)>-1;
      var ctp=(c.getAttribute('data-topics')||'').split(' ').filter(Boolean);
      if(!ctp.length)ctp=[''];
      var okT=ctp.some(function(x){return tp.indexOf(x)>-1});
      var cts=(c.getAttribute('data-tiers')||'').split(' ').filter(Boolean);
      var okTi=cts.some(function(x){return ti.indexOf(x)>-1});
      var okC=!conly||c.getAttribute('data-conflict')==='1';
      var v=okS&&okT&&okTi&&okC;
      c.style.display=v?'':'none'; if(v)shown++;
    });
    sch.forEach(function(e){
      var okS=!term||(e.getAttribute('data-search')||'').indexOf(term)>-1;
      e.style.display=okS?'':'none';
    });
    if(cnt)cnt.textContent=shown+' of '+cards.length+' items';
    var empty=document.getElementById('feed-empty');
    if(empty)empty.hidden=shown!==0;
    document.querySelectorAll('.dayhead').forEach(function(heading){
      var next=heading.nextElementSibling, visible=false;
      while(next&&!next.classList.contains('dayhead')){
        if(next.classList.contains('card')&&next.style.display!=='none')visible=true;
        next=next.nextElementSibling;
      }
      heading.hidden=!visible;
    });
  }
  if(q){
    q.addEventListener('input',apply);
    tb.forEach(function(b){b.addEventListener('change',function(){
      chips.forEach(function(c){c.classList.remove('active');});
      apply();
    })});
    tr.forEach(function(b){b.addEventListener('change',apply)});
    if(cf)cf.addEventListener('change',apply);
  }
  var tt=document.getElementById('tiertoggle');
  if(tt){
    tt.addEventListener('click',function(){
      var off=document.body.classList.toggle('plainmode');
      tt.textContent=off?'Show source tiers':'Hide source tiers';
    });
  }

  // Domains use the same topic identifiers as the sidebar counts.
  chips.forEach(function(chip){
    chip.addEventListener('click', function(){
      var cat = chip.getAttribute('data-chip');
      chips.forEach(function(c){ c.classList.remove('active'); });
      chip.classList.add('active');
      
      var selected=domains[cat]||[];
      tb.forEach(function(b){b.checked=cat==='all'||selected.indexOf(b.value)>-1;});
      if(q)q.value='';
      apply();
    });
  });

  apply();
})();

(function () {
  var NEG = "__NEG__", POS = "__POS__", MUTED = "__MUTED__";
  function vintage(el, q, ref) {
    var a = q.asof || "", marker = el.querySelector(".mktvintage");
    if (marker) {
      var older = a && ref && a < ref;
      marker.textContent = older ? " " + a.slice(5) : "";
      marker.setAttribute("title", older
        ? "This cell is from " + a + ", the strip's freshest data is " + ref + "." : "");
    }
    var carried = el.querySelector(".mktcarried");
    if (carried) carried.textContent = q.stale ? " · previous close carried forward" : "";
  }
  function paint(mk) {
    var eq = mk.equities || {}, idx = mk.indices || {};
    var dates = Object.keys(idx).map(function (k) { return idx[k].asof; })
      .concat(Object.keys(eq).map(function (k) { return eq[k].asof; })).filter(Boolean).sort();
    var ref = dates.length ? dates[dates.length - 1] : "";
    var ia = document.getElementById("mktidxasof");
    if (ia) ia.textContent = ref;
    document.querySelectorAll("[data-mkt-idx]").forEach(function (el) {
      var q = idx[el.getAttribute("data-mkt-idx")];
      if (!q) return;
      var dp = parseInt(el.getAttribute("data-dp") || "2", 10);
      var v = el.querySelector(".mktval"), p = el.querySelector(".mktpct");
      if (v) v.textContent = (el.getAttribute("data-prefix") || "") +
        q.value.toLocaleString(undefined,
          {minimumFractionDigits: dp, maximumFractionDigits: dp});
      if (p) {
        p.textContent = (q.change_pct === null || q.change_pct === undefined)
          ? "" : (q.change_pct >= 0 ? "+" : "") + q.change_pct.toFixed(2) + "%";
        p.style.color = (q.change_pct === null || q.change_pct === undefined)
          ? MUTED : (q.change_pct < 0 ? NEG : POS);
      }
      vintage(el, q, ref);
    });

    document.querySelectorAll("[data-mkt]").forEach(function (el) {
      var q = eq[el.getAttribute("data-mkt")];
      if (!q) return;
      var v = el.querySelector(".mktval"), p = el.querySelector(".mktpct");
      var price = q.value.toLocaleString(undefined,
        {minimumFractionDigits: 2, maximumFractionDigits: 2});
      if (v) v.textContent = price;
      if (p) {
        p.textContent = (q.change_pct === null || q.change_pct === undefined)
          ? "" : (q.change_pct >= 0 ? "+" : "") + q.change_pct.toFixed(2) + "%";
        var tone = (q.change_pct === null || q.change_pct === undefined)
          ? MUTED : (q.change_pct < 0 ? NEG : POS);
        if (el.classList.contains("mktchip")) el.style.background = tone;
        else p.style.color = tone;
      }
      vintage(el, q, ref);
      if (el.classList.contains("mktchip")) {
        var note = el.getAttribute("data-mkt-note") || "";
        el.setAttribute("title", el.getAttribute("data-mkt") + " " + price + " as of " +
          (q.asof || "") + (note ? "; " + note : "") +
          ". Market context only: no causal link to this item is asserted.");
      }
    });
  }
  function tick() {
    fetch("data/market.json", {cache: "no-store"})
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (mk) { if (mk) paint(mk); })
      .catch(function () { });
  }
  if (document.getElementById("mktstrip")) { tick(); setInterval(tick, 60000); }
})();
(function(){
  function label(ms, dateOnly){
    var h = ms / 3600000;
    if (dateOnly) {
      var d = Math.floor(h / 24);
      return d <= 0 ? "today" : d + "d ago";
    }
    if (h < 0) return "";
    if (h < 1) return Math.max(1, Math.round(h * 60)) + "m ago";
    if (h < 48) return Math.floor(h) + "h ago";
    return Math.floor(h / 24) + "d ago";
  }
  function paintAges(){
    var now = Date.now();
    [].slice.call(document.querySelectorAll(".age")).forEach(function(el){
      var raw = el.getAttribute("data-ts") || "";
      var dateOnly = raw.indexOf("|dateonly") > -1;
      var t = Date.parse(raw.replace("|dateonly", ""));
      if (isNaN(t)) { el.textContent = ""; return; }
      var s = label(now - t, dateOnly);
      el.textContent = s ? "(" + s + ")" : "";
    });
  }
  paintAges();
  setInterval(paintAges, 60000);
})();
</script>"""
    # The refresh paints with the same colours as the build. ⛔ An unknown colour is ignored
    # by the browser without a word, so an unfilled placeholder leaves the old colour standing.
    for mark, colour in (("__NEG__", TIER[5][0]), ("__POS__", DENOM["y"][0]), ("__MUTED__", SLATE)):
        script_block = script_block.replace(mark, colour)
    script_block += """
<script>
(function(){
  var html = document.documentElement;
  var btn = document.getElementById('themeToggle');
  var lbl = document.getElementById('themeLabel');
  var ico = document.getElementById('themeIcon');
  function apply(theme, chosen){
    html.setAttribute('data-theme', theme);
    if(chosen){ try { localStorage.setItem('nmai-theme', theme); } catch(e){} }
    if(lbl && ico){
      if(theme === 'dark'){ lbl.textContent = 'THEME: DARK'; ico.textContent = '◐'; }
      else { lbl.textContent = 'THEME: LIGHT'; ico.textContent = '◑'; }
    }
  }
  var curr = html.getAttribute('data-theme') || 'light';
  apply(curr);
  if(btn){
    btn.addEventListener('click', function(){
      var now = html.getAttribute('data-theme') || 'light';
      apply(now === 'dark' ? 'light' : 'dark', true);
    });
  }
})();
</script>"""

    regulatory_path = os.path.join(HERE, "data", "regulatory_alerts.json")
    regulatory_alerts = []
    if os.path.isfile(regulatory_path):
        regulatory_alerts = load_json(regulatory_path)
        validate_regulatory_alerts(regulatory_alerts)
    harness_path = os.path.join(HERE, "harnesses.json")
    harness_data = load_json(harness_path)
    validate_harnesses(harness_data)
    # It stands beside the tabs, and on a phone below the news: the styles show one of the two.
    harness_jump = (f'<a class="harness-jump" href="#tab-harnesses">Harness landscape '
                    f'<span class="tab-badge">{len(harness_data["sources"])}</span></a>')

    doc = f"""<!doctype html><html lang="en-GB" data-theme="light"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI News Board, Sovereign Watch and Harness Landscape</title>
<meta name="description" content="AI news with the kind of each source, new AI rules and notices from governments, new models and sources on AI coding tools. Updated daily, with a short plain text version.">
<link rel="canonical" href="https://nmairesearch.com/ai-news-board/">
<link rel="alternate" type="text/plain" href="latest.txt" title="The newest items as plain text">
<script>
(function(){{
  try {{
    var t = localStorage.getItem('nmai-theme');
    {THEME_INIT_NEW}
  }} catch(e){{}}
}})();
</script>{style_block}{LANDING_ALIGNMENT_CSS}</head>
<body class="{'plainmode' if plain else ''}">{SITE_HEADER_HTML}<div class="wrap">
  <div class="header-bar">
    <div>
      <div class="header-kicker">Live evidence monitor</div>
      <h1 class="header-title">AI News Board &amp; Sovereign Watch</h1>
      <div class="header-copy">
        AI news, new AI rules and notices from governments, search and market signals, and sources on AI coding tools. Each part says what it cannot show. The newest items are also here <a href="latest.txt" style="color:inherit">as plain text</a>.
      </div>
    </div>
  </div>
  {freshness(built, fetched, mk, _reg if os.path.isfile(reg_path) else {}, rd, ABOUT_HTML)}

  <div class="nav-bar-row">
    <div class="nav-tab-bar">
      <button class="nav-tab-btn active" data-target="tab-news">News <span class="tab-badge">{len(items)}</span></button>
      <button class="nav-tab-btn" data-target="tab-radar">Sovereign Watch <span class="tab-badge radar-badge">{len(newest_per_document(regulatory_alerts))}</span></button>
      <button class="nav-tab-btn" data-target="tab-reference">Watch</button>
    </div>
    {harness_jump}
  </div>

  <div id="tab-news" class="tab-pane active" style="display:block">
    <div class="layout">
      <aside class="side">
        {sidebar_html}
      </aside>
      {WIDE_OPEN_SCRIPT}
      <main class="main">
        {above_news}
        {plain_note}
        {cards}
        {about_html}
        <p class="below-news">{harness_jump}</p>
        <p><button class="watch-jump" data-watch-jump>Watch: upcoming evidence, financing and government interests</button></p>
        <details class="secondary">
          <summary style="color:{NAVY};font-weight:600;cursor:pointer">Market quotes</summary>
          <div style="margin-top:12px">{market_strip(mk)}</div>
        </details>
        <div style="font-size:12px;color:{SLATE};margin-top:24px;border-top:1px solid {LINE};padding-top:14px">
          Conflict of interest: an Anthropic model helped build the original method and tiers. An OpenAI model later changed the matching, tier and provenance infrastructure. OpenAI is a subject on this board, so that work is a direct conflict and is disclosed rather than treated as an independent check. Anthropic and OpenAI remain subjects under the same published rules. Independent analysis, not investment advice.<br><br>
          Corrections welcome on any judgement here, and they are marked in place with their reason:
          <a href="mailto:NMAIResearch@proton.me" style="color:{NAVY}">NMAIResearch@proton.me</a>
        </div>
      </main>
      <aside class="rail">
        {rail_tabbed_html}
      </aside>
    </div>
  </div>

  <div id="tab-radar" class="tab-pane" style="display:none">
    {sovereign_radar_tab(regulatory_alerts)}
  </div>

  <div id="tab-reference" class="tab-pane" style="display:none">
    {watch_html}
    <details class="watch-archive"><summary>Dated archive: earlier roster, gauges and announced models</summary>
    <p>The original evidence is retained here. These entries have not been reverified as current; archived wording is not a present conclusion. The active monitoring questions above remain open.</p>
    {reference_notice("Registers", _reg.get("generated") if os.path.isfile(reg_path) else None)}
    {deflation_html}
    {ai_watch_html}
    {reference_notice("Announced models", up_data.get("updated_at"))}
    {upcoming_html}
    {reference_notice("Government relationships", gc_date)}
    {govconflict_html}
    </details>
  </div>

  <section id="tab-harnesses" class="harness-section">
    {reference_notice("Harness sources", harness_data.get("checked_date"))}
    {harnesses_tab(harness_data)}
  </section>
</div>
{script_block}
</body></html>"""
    doc = "\n".join(line.rstrip() for line in doc.splitlines())
    from pathlib import Path
    # made before any file is written, so that a fault here leaves the old page and the old text as they are
    latest = latest_text(items, rd.get("releases", []), [newest for newest, _ in newest_per_document(regulatory_alerts)], built,
                         parse_date, None if plain else {kind: spec["label"] for kind, spec in tm.get("source_types", {}).items()})
    Path(OUT).with_name("AI_OUTLOOK.ics").write_bytes(watch_ics)
    Path(OUT).with_name("latest.txt").write_text(latest, encoding="utf-8")
    with open(OUT, "w", encoding="utf-8") as handle:
        handle.write(doc)
    mode = "plain (source tier OFF)" if plain else "source-tiered"
    print(f"written: {OUT}  ({len(items)} items, {len(entity_counts)} entities, {mode})")


if __name__ == "__main__":
    main()
