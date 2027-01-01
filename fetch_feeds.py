#!/usr/bin/env python3
"""
AI News Board - fetch_feeds.py (stdlib only).

Pulls AI-news RSS/Atom feeds and auto-tags ONLY the automatable fields: source_type
and source_tier from the domain, and the entity if a known
vendor is named in the headline. It deliberately does NOT set denominator_stated: that is
the call, left to label_items.py over the article spans, or to a human. Every fetched item
is written with reviewed=false and denominator "?" until then. That is "automate the
plumbing, not the call" in code.

⛔ claim_type is RETIRED (2026-07-31). Still written here as a dead field so old stores
carry across; nothing reads it and build.py does not render it. Do not revive it.

Run:  python3 fetch_feeds.py     # writes feed_items.json, then re-run build.py
Edit FEEDS below to change sources. Network required; a feed that fails is skipped.
"""
import html, json, os, re, sys, urllib.error, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

from url_identity import canonical_url

# ↻ [2026-07-30] Drop feed items older than this at intake. Low-volume feeds
# return posts from months back, so the board was carrying items dated January and May 2026
# among the current ones; day grouping made them visible.
# ⚠️ An item with an UNPARSEABLE date is KEPT, not dropped. Dropping on a parse failure
# would silently discard current items from any feed whose date format is not handled.
# ↻ Resolved same day, archive.py now exists: the intake cutoff STAYS. Items are captured
# while fresh and the archive keeps them permanently after, so the revisit view is not
# starved. The only items lost are ones already older than the cutoff when first seen, which
# are the stale feed artefacts this was added to remove.
MAX_AGE_DAYS = int(os.environ.get("FEED_MAX_AGE_DAYS", "30"))
# ⚠️ The cutoff is PER SOURCE TYPE because news and regulation decay at different rates.
# A single 30-day rule deleted the tier-1 feeds the same day they were added: NIST had 10 AI
# items and every one was over 30 days old, Ofgem's was from 2024. A trade-press story is
# stale in a month; a Federal Register policy statement or a NIST framework is not.
MAX_AGE_BY_TYPE = {"primary-record": 180, "independent": 120,
                   "independent-analyst": 90, "tool-vendor": 90, "press-office": 30}

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "feed_items.json")
TIER_MAP = os.path.join(HERE, "tier_map.json")

# ⚠️ The per-feed cap in main() is POSITIONAL: the first `per_feed` survivors in feed order,
# and feed order is recency, not materiality. A publisher posting more than `per_feed` AI items
# a day loses everything below the top of the file whatever it is, and cap drops are silent:
# they reach neither the board nor archive.py.
# `prioritise` reorders WITHIN the cap so headlines naming a materially significant event are
# taken before the rest. The cap itself is unchanged, so downstream cost is unchanged.
# ⛔ This is topic-agnostic event matching, not motive selection and not a quality judgement.
# It changes WHICH items survive a cap, never how any item is labelled, rated or tiered.
PRIORITY_TERMS = re.compile(
    r"\b(acquir\w*|acquisition|merger|takeover|buyout|buys?|"
    r"lawsuit|sues?|sued|subpoena\w*|indict\w*|injunction|antitrust|settlement|"
    r"fine[sd]?|penalt\w+|sanction\w*|bans?|banned|recall\w*|"
    r"breach\w*|hacked?|exploit\w*|vulnerabilit\w+|outage|"
    r"valuation|ipo|layoffs?|shutdown|shuts?|discontinu\w+|deprecat\w+)\b",
    re.I)


def prioritise(rows):
    """Stable reorder so materially significant headlines survive the per-feed cap.

    Preserves relative order within each group, so a priority item never jumps ahead of an
    earlier priority item and non-matching items keep their feed order behind them.
    """
    hits, rest = [], []
    for r in rows:
        (hits if PRIORITY_TERMS.search(r[0] or "") else rest).append(r)
    return hits + rest

# (url, needs_ai_filter). Trade-press feeds are already AI-scoped by the publisher's own
# category, so they pass through. Regulator and agency feeds are general-purpose and must be
# filtered, or the board fills with advisory-committee notices. The filter does for a primary
# feed what the publisher's category tag does for trade press; it is topic scope, not motive
# selection, and every source stays tiered by who it is.
FEEDS = [
    # trade press, AI sections (tier 3)
    ("https://techcrunch.com/category/artificial-intelligence/feed/", False),
    # ⛔ venturebeat.com REMOVED 2026-07-30: its AI feed serves nothing under 30 days old.
    # All 7 items it returned were dated May 2026 or January 2026, and it was the sole
    # source of the stale January items on the board. Re-add if the feed starts moving.
    ("https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", False),
    ("https://arstechnica.com/ai/feed/", False),
    # trade press, cybersecurity feeds screened by AI_TERMS (tier 3)
    ("https://www.bleepingcomputer.com/feed/", True),
    ("https://krebsonsecurity.com/feed/", True),
    # vendor-own (tier 5)
    ("https://deepmind.google/blog/rss.xml", False),
    # aggregator (tier 3)
    ("https://hnrss.org/newest?q=AI+OR+LLM+OR+OpenAI+OR+Anthropic&points=150", False),
    # ↻ [2026-07-30] primary record (tier 1). Added because the board scored ZERO tier-1 and
    # zero tier-2 sources on 2026-07-30 (30 items at tier 3, 6 at tier 5): a scale whose green
    # end is "regulator, primary record, adversarial process" had an empty green end.
    ("https://www.federalregister.gov/api/v1/documents.rss?conditions%5Bterm%5D=artificial+intelligence", True),
    ("https://www.ftc.gov/feeds/press-release.xml", True),
    ("https://www.sec.gov/news/pressreleases.rss", True),
    ("https://www.gov.uk/search/news-and-communications.atom?organisations%5B%5D=competition-and-markets-authority", True),
    ("https://www.gov.uk/search/news-and-communications.atom?organisations%5B%5D=ofgem", True),
    ("https://www.nist.gov/news-events/news/rss.xml", True),
    # ↻ [2026-07-31] tier 2 (research institute / academia). The feed list contained no
    # source classified in that tier before these entries were added.
    ("https://cset.georgetown.edu/feed/", True),
    ("https://ainowinstitute.org/feed", False),
    ("https://bair.berkeley.edu/blog/feed.xml", False),
    ("https://epochai.substack.com/feed", False),
    ("https://www.csail.mit.edu/rss.xml", True),
    # ↻ [2026-07-31] tier 5, MIT's press office, deliberately NOT the same source as CSAIL
    ("https://news.mit.edu/rss/topic/artificial-intelligence2", False),
    # ↻ [2026-07-31] tier 3, an independent analyst (listed as tier 4 until 23 December 2026)
    ("https://semianalysis.com/feed/", True),
    # ↻ [2026-07-31] tier 4 (tool or data vendor)
    ("https://www.finops.org/feed/", True),
]

# Checked 2026-07-30, do NOT re-add without re-testing: hai.stanford.edu (malformed XML),
# epoch.ai/rss.xml (404), ico.org.uk/rss/news-and-blogs (404),
# adalovelaceinstitute.org/feed (parses to 0 items).

AI_TERMS = re.compile(
    r"\b(a\.?i\.?|artificial intelligence|machine learning|algorithm\w*|"
    r"large language model|LLM|chatbot|generative|OpenAI|Anthropic|DeepMind|"
    r"Nvidia|data cent(?:re|er)|compute|semiconductor|chip\w*|automat\w*)\b",
    re.I)

# domain fragment -> source_type. A lab's own blog about AI is the party selling
# the topic (vendor-own); a regulator/court/agency is a primary record.
DOMAIN_TYPE = [
    ("sec.gov", "primary-record"), ("ftc.gov", "primary-record"),
    ("courtlistener.com", "primary-record"), ("regulations.gov", "primary-record"),
    ("europa.eu", "primary-record"), ("uspto.gov", "primary-record"),
    ("openai.com", "vendor-own"), ("anthropic.com", "vendor-own"),
    ("deepmind.google", "vendor-own"), ("blog.google", "vendor-own"),
    ("ai.googleblog.com", "vendor-own"), ("microsoft.com", "vendor-own"),
    ("about.fb.com", "vendor-own"), ("meta.com", "vendor-own"),
    ("techcrunch.com", "trade-press"), ("venturebeat.com", "trade-press"),
    ("theverge.com", "trade-press"), ("arstechnica.com", "trade-press"),
    ("bleepingcomputer.com", "trade-press"), ("krebsonsecurity.com", "trade-press"),
    ("wired.com", "trade-press"), ("reuters.com", "trade-press"),
    ("bloomberg.com", "trade-press"), ("ft.com", "trade-press"),
    ("news.ycombinator.com", "aggregator"), ("ycombinator.com", "aggregator"),
    ("reddit.com", "aggregator"), ("news.google.com", "aggregator"),
    ("federalregister.gov", "primary-record"), ("gov.uk", "primary-record"),
    ("nist.gov", "primary-record"), ("arxiv.org", "independent"),
    # tier 2, research institutes and academic labs (credibility-aligned)
    ("cset.georgetown.edu", "independent"), ("ainowinstitute.org", "independent"),
    ("bair.berkeley.edu", "independent"), ("csail.mit.edu", "independent"),
    # "a data-first research nonprofit" by its own page, epoch.ai/about, read 23 December 2026
    ("epoch.ai", "independent"), ("epochai.substack.com", "independent"),
    # tier 5, an institution's PRESS OFFICE, kept separate from its research
    ("news.mit.edu", "press-office"),
    # tier 3, as the table in tier_map.json says
    ("semianalysis.com", "independent-analyst"),
    # tier 4, sells data, research access or tooling on the topics it reports
    ("finops.org", "tool-vendor"),
    # a project publishing its own policy is a vendor-own claim, not trade press
    ("openjdk.org", "vendor-own"),
]
def load_type_tiers(path=TIER_MAP):
    """Source-class defaults from the public, contestable registry."""
    with open(path, encoding="utf-8") as f:
        source_types = json.load(f)["source_types"]
    return {name: int(spec["tier"]) for name, spec in source_types.items()}


TYPE_TIER = load_type_tiers()
VENDORS = ["OpenAI", "Anthropic", "Google DeepMind", "DeepMind", "Google",
           "Microsoft", "Meta", "Nvidia", "Amazon", "Salesforce", "Snap",
           "xAI", "Apple", "Mistral", "Cohere", "Perplexity"]

# A named principal IS the company for motive purposes: a Zuckerberg forecast about
# personal AI agents is a Meta claim, whatever masthead relays it. Headline-only text
# often names the person and never the firm, which is why 19 of 36 items in the
# 2026-07-30 feed resolved to no entity at all.
PRINCIPALS = [
    ("Zuckerberg", "Meta"), ("Altman", "OpenAI"), ("Amodei", "Anthropic"),
    ("Huang", "Nvidia"), ("Musk", "xAI"), ("Pichai", "Google"),
    ("Hassabis", "Google DeepMind"), ("Nadella", "Microsoft"),
    ("Jassy", "Amazon"), ("Tim Cook", "Apple"), ("Benioff", "Salesforce"),
    ("LeCun", "Meta"), ("Sutskever", "OpenAI"),
]

MONTH_NAME = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|"
    r"Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
HUMAN_PUBLICATION_DATE = re.compile(
    rf"\b({MONTH_NAME}\s+\d{{1,2}},\s+\d{{4}})\b", re.I)
JSON_PUBLICATION_DATE = re.compile(
    r'["\']datePublished["\']\s*:\s*["\']([^"\']+)["\']', re.I)
META_TAG = re.compile(r"<meta\b[^>]*>", re.I)
META_ATTR = re.compile(r"([:\w-]+)\s*=\s*[\"']([^\"']*)[\"']", re.I)
URL_PUBLICATION_DATE = (
    re.compile(r"/(\d{4})/(\d{1,2})/(\d{1,2})(?:/|$)"),
    re.compile(rf"/(\d{{4}})/({MONTH_NAME})/(\d{{1,2}})(?:/|$)", re.I),
)
TITLE_YEAR = re.compile(r"\((\d{4})\)\s*$")


def normalise_publication_date(value):
    """Return a page publication date as YYYY-MM-DD, or blank if it is not a date."""
    value = html.unescape((value or "").strip())
    if not value:
        return ""
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        pass
    for fmt in ("%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    return ""


def publication_date_from_html(raw):
    """Extract the article's publication date, never its modified timestamp.

    Structured metadata is preferred. OpenAI and Anthropic currently omit it from these
    newsroom pages, so the fallback takes the human-readable date nearest the first h1.
    Restricting that fallback to the heading region avoids dates mentioned in the article.
    """
    m = JSON_PUBLICATION_DATE.search(raw or "")
    if m:
        date = normalise_publication_date(m.group(1))
        if date:
            return date

    for tag in META_TAG.findall(raw or ""):
        attrs = {k.lower(): v for k, v in META_ATTR.findall(tag)}
        key = (attrs.get("property") or attrs.get("name") or
               attrs.get("itemprop") or "").lower()
        if key in {"article:published_time", "datepublished", "publishdate"}:
            date = normalise_publication_date(attrs.get("content", ""))
            if date:
                return date

    heading = re.search(r"<h1\b", raw or "", re.I)
    if not heading:
        return ""
    start = max(0, heading.start() - 1800)
    end = min(len(raw), heading.start() + 1800)
    matches = list(HUMAN_PUBLICATION_DATE.finditer(raw[start:end]))
    if not matches:
        return ""
    nearest = min(matches, key=lambda hit: abs(start + hit.start() - heading.start()))
    return normalise_publication_date(nearest.group(1))


def publication_date_from_url(url):
    """Extract a date from an explicit YYYY/MM/DD or YYYY/Mon/DD URL path."""
    try:
        parsed = urllib.parse.urlsplit(url or "")
        _ = parsed.port
        path = parsed.path
    except ValueError:
        return ""
    for index, pattern in enumerate(URL_PUBLICATION_DATE):
        match = pattern.search(path)
        if not match:
            continue
        try:
            if index == 0:
                value = datetime(int(match.group(1)), int(match.group(2)),
                                 int(match.group(3)))
            else:
                month = datetime.strptime(match.group(2)[:3], "%b").month
                value = datetime(int(match.group(1)), month, int(match.group(3)))
            return value.date().isoformat()
        except ValueError:
            continue
    return ""


def publication_date_from_title(title, now):
    """Return the YYYY-12-31T23:59:59Z end-of-year bound for a trailing '(YYYY)' headline year.

    Only past years (1900 <= year < now.year) qualify; current or future years and
    non-trailing years are ignored. Used on Hacker News only to drop clearly old links
    when no HTML or URL path date was found, never to fabricate a displayed publication date.
    """
    match = TITLE_YEAR.search(title or "")
    if not match:
        return ""
    year = int(match.group(1))
    if 1900 <= year < now.year:
        return f"{year}-12-31T23:59:59Z"
    return ""


def is_hnrss_feed(url):
    """True only when the feed URL's parsed hostname is hnrss.org."""
    try:
        return (urllib.parse.urlsplit(url or "").hostname or "").lower() == "hnrss.org"
    except ValueError:
        return False


def publication_date_of_url(url):
    """Fetch one article page and return its publication date, if exposed."""
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (NMAI Research board)"})
    with urllib.request.urlopen(req, timeout=20) as response:
        raw = response.read().decode(
            response.headers.get_content_charset() or "utf-8", "replace")
    return publication_date_from_html(raw)


def source_type(url):
    try:
        parsed = urllib.parse.urlsplit(url or "")
        _ = parsed.port
        scheme = (parsed.scheme or "").lower()
        host = (parsed.hostname or "").lower().rstrip(".")
    except ValueError:
        return "other"
    if scheme not in ("http", "https") or not host:
        return "other"
    for dom, t in DOMAIN_TYPE:
        dom_lower = dom.lower()
        if host == dom_lower or host.endswith("." + dom_lower):
            return t
    return "other"   # unknown domain: do not assert 'trade press'; the unreviewed flag covers it


def entity_of(title):
    """The entity the claim is ABOUT, best-effort from the headline.

    Picks the name appearing EARLIEST IN THE TEXT, not first in VENDORS. Headlines lead with
    their subject, so position beats list order: "Salesforce rolls out X as it battles
    Microsoft and Google" returned Google under list order, because Google sits above
    Salesforce in VENDORS.

    ⚠️ Still a heuristic, and it will be wrong on headlines that open with the object
    ("Nvidia chips power Meta's new cluster"). Items stay flagged unreviewed; a human pass
    is what settles the entity.
    """
    hits = []
    for v in VENDORS:
        m = re.search(r"\b" + re.escape(v) + r"\b", title, re.I)
        if m:
            hits.append((m.start(), -len(v), v))
    for person, firm in PRINCIPALS:
        m = re.search(r"\b" + re.escape(person) + r"\b", title, re.I)
        if m:
            hits.append((m.start(), -len(person), firm))
    if not hits:
        return ""
    # Tie on position: prefer the longer match, so "Google DeepMind" beats "Google".
    return min(hits)[2]


def item_date(s):
    """Feed date -> aware datetime, or None if it does not parse."""
    s = (s or "").strip()
    if not s:
        return None
    try:                                    # RFC 822: "Wed, 29 Jul 2026 18:25:00 +0000"
        d = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        d = None
    if d is None:
        try:                                # ISO 8601: "2026-07-29T18:25:00Z"
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            d = None
    if d is None:
        # Date-only variants. parsedate_to_datetime rejects "Tue, 19 May 2026" (no time),
        # which let a 2-month-old item through the cutoff on the first test.
        for fmt in ("%a, %d %b %Y", "%d %b %Y", "%Y-%m-%d"):
            try:
                d = datetime.strptime(s[:len("Tue, 19 May 2026")].strip(), fmt)
                break
            except ValueError:
                continue
    if d is None:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def too_old(s, now, stype="other"):
    d = item_date(s)
    if d is None:                     # unparseable date: keep, never drop on a parse failure
        return False
    return (now - d) > timedelta(days=MAX_AGE_BY_TYPE.get(stype, MAX_AGE_DAYS))


def domain(url):
    m = re.match(r"https?://([^/]+)/?", url or "")
    return m.group(1).replace("www.", "") if m else (url or "")


def clean_title(s):
    """Decode entities ONCE at intake, so the store holds real characters.

    Publishers escape titles in the feed body, so an apostrophe arrives as &#8217; and a
    quote as &quot;. build.py runs html.escape over every field it renders, which turns
    that leading & into &amp; and prints the entity to the reader verbatim. Escaping is
    right; escaping something already escaped is the bug.

    Fixed at intake rather than in build.py's esc(), because esc() is applied to every
    string on the page and unescaping there would corrupt any text meant to show an
    entity literally. fetch_vendor_news.py already did this, so the two intake paths now
    agree. Seen 2026-08-07 on "Jony Ive&#8217;s first OpenAI gadget".
    """
    return html.unescape((s or "").strip())


def parse(xmlbytes):
    out, root = [], ET.fromstring(xmlbytes)
    items = list(root.iter("item"))
    if items:                                   # RSS
        for it in items:
            out.append((clean_title(it.findtext("title")),
                        (it.findtext("link") or "").strip(),
                        (it.findtext("pubDate") or "").strip()))
    else:                                       # Atom
        ns = "{http://www.w3.org/2005/Atom}"
        for e in root.iter(ns + "entry"):
            links = e.findall(ns + "link")
            href = ""
            for el in links:
                rel = (el.get("rel") or "").strip().lower()
                cand = (el.get("href") or "").strip()
                if rel in ("", "alternate") and cand:
                    href = cand
                    break
            if not href:
                for el in links:
                    rel = (el.get("rel") or "").strip().lower()
                    cand = (el.get("href") or "").strip()
                    if rel != "self" and cand:
                        href = cand
                        break
            updated = (e.findtext(ns + "updated") or "").strip()
            published = (e.findtext(ns + "published") or "").strip()
            out.append((clean_title(e.findtext(ns + "title")),
                        href,
                        updated or published))
    return out


def main():
    # ↻ [2026-08-27] 6 → 9. A single trade-press feed can carry more than 6 fresh AI items in a
    # day, so at 6 the priority reordering displaced material items rather than adding them.
    # At 9 both fit. Cost is downstream and roughly linear: extract_spans fetches every selected
    # article and label_items runs the local model per item.
    per_feed, collected, dropped_old, dropped_dup, dropped_403 = 9, [], 0, 0, 0
    successful_sources = 0
    seen_urls = set()
    now = datetime.now(timezone.utc)
    for f, needs_filter in FEEDS:
        try:
            req = urllib.request.Request(
                f, headers={"User-Agent": "Mozilla/5.0 (NMAI Research board)"})
            raw = urllib.request.urlopen(req, timeout=20).read()
            rows = parse(raw)
            if needs_filter:
                # Filter BEFORE truncating, or a general feed's first 6 items crowd out the
                # AI ones further down.
                rows = [r for r in rows if AI_TERMS.search(r[0] or "")]
            fresh = [r for r in rows
                     if not too_old(r[2], now, source_type(r[1] or f))]
            dropped_old += len(rows) - len(fresh)
            # Reorder before either branch truncates at per_feed. See PRIORITY_TERMS above.
            fresh = prioritise(fresh)

            # HN's RSS pubDate is when somebody submitted the link, not when the linked
            # article was published. Prefer the article's own date before applying the
            # cutoff and displaying it. When no HTML or URL date is found, drop links whose
            # trailing (YYYY) title year is already past the cutoff or whose target returns
            # HTTP 403; otherwise keep the feed date rather than silently dropping the item.
            if is_hnrss_feed(f):
                dated = []
                for title, link, feed_date in fresh:
                    if link and canonical_url(link) in seen_urls:
                        dropped_dup += 1
                        continue
                    stype = source_type(link or f)
                    url_date = publication_date_from_url(link) if link else ""
                    page_date = url_date
                    blocked_403 = False
                    if link:
                        try:
                            page_date = publication_date_of_url(link) or url_date
                        except urllib.error.HTTPError as e:
                            blocked_403 = (e.code == 403)
                            print(f"  no page date for {domain(link)}: {e}", file=sys.stderr)
                        except Exception as e:
                            print(f"  no page date for {domain(link)}: {e}", file=sys.stderr)
                    if not page_date:
                        title_bound = publication_date_from_title(title, now)
                        if title_bound and too_old(title_bound, now, stype):
                            dropped_old += 1
                            print(
                                f"  dropped old HN item by title year ({title_bound[:4]}): {domain(link or f)}",
                                file=sys.stderr,
                            )
                            continue
                        if blocked_403:
                            dropped_403 += 1
                            print(
                                f"  dropped HN item after HTTP 403 with no URL date: {domain(link)}",
                                file=sys.stderr,
                            )
                            continue
                    effective_date = page_date or feed_date
                    if too_old(effective_date, now, stype):
                        dropped_old += 1
                        continue
                    dated.append((title, link, effective_date))
                    if len(dated) == per_feed:
                        break
                rows = dated
            else:
                selected = []
                for r in fresh:
                    if r[1] and canonical_url(r[1]) in seen_urls:
                        dropped_dup += 1
                        continue
                    selected.append(r)
                    if len(selected) == per_feed:
                        break
                rows = selected
            successful_sources += 1
        except Exception as e:
            print(f"skip {domain(f)}: {e}", file=sys.stderr)
            continue
        for title, link, date in rows:
            if not title:
                continue
            if link:
                c_url = canonical_url(link)
                if c_url in seen_urls:
                    dropped_dup += 1
                    continue
                seen_urls.add(c_url)
            st = source_type(link or f)
            collected.append({
                # ⛔ Do NOT fall back to the domain. The entity answers "who is the claim
                # about", the source chip already answers "who published it". Conflating
                # them put outlet names into the most-covered-entity table and silently
                # told the reader that TechCrunch was the claimant.
                "entity": entity_of(title),
                "headline": title,
                "date": date[:16] if date else "",
                "topic": "",
                # ⛔ Not "announced". That is a judgement about the rhetorical form of the
                # claim and nobody has made it yet. A board that flags unearned assertion
                # must not open by asserting a claim_type it has not checked.
                "claim_type": "unclassified",
                "denominator_stated": "?",
                "reviewed": False,
                "sources": [{"name": domain(link or f), "url": link,
                             "source_type": st, "source_tier": TYPE_TIER.get(st, 3)}],
            })
    if not successful_sources:
        raise SystemExit("No feeds fetched successfully; keeping the existing feed")
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"fetched": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
                   "items": collected}, fh, indent=1)
    print(f"written: {OUT}  ({len(collected)} items"
          + (f", {dropped_old} dropped older than {MAX_AGE_DAYS}d" if dropped_old else "")
          + (f", {dropped_403} HN items dropped on HTTP 403 without date" if dropped_403 else "")
          + (f", {dropped_dup} duplicate URLs dropped" if dropped_dup else "")
          + "). Now run: python3 build.py")


if __name__ == "__main__":
    main()
