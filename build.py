#!/usr/bin/env python3
"""
AI News Board - build.py (stdlib only, no dependencies).
NMAI Research.

Reads the data files, checks them and writes index.html, latest.txt and AI_OUTLOOK.ics. The page itself is made by
board_page.py with board_words.py, board_page.css and board_page.js. Source class, a resolved claim relationship, figure-base
evidence, citation links and typed research-context links are separate fields. An automatic anchor is withheld when the topic
evidence ties.

⛔ claim_type is RETIRED (2026-07-31). Not rendered. Do not revive it. Measured on 38 items with two readers at full coverage:
kappa 0.52 on headlines, 0.56 given the article opening plus figure spans. Article context did not fix it, and there is no
ground truth to score against, so the board cannot publish it as a label. The stored values and the crosscheck fields are kept
as the record of why.

Run:  python3 build.py            ->  writes index.html next to items.json
      python3 build.py --plain    ->  the same page without source classes, into the same file
"""
import argparse
import datetime
import html
import json
import os
from pathlib import Path
import re
import sys
import urllib.parse

from article_evidence import recorded_owner_deal
from board_checks import (
    evaluated_alert_priority,
    has_readable_article,
    has_valid_alert_evaluation,
    report_missing_stores,
    validate_board,
    validate_harnesses,
    validate_regulatory_alerts,
)
import board_page
from sovereign_intake import public_url, run_health_text, source_health_text   # with recorded_owner_deal: the page asks this module
from text_version import latest_text
from topic_matcher import load_registry, match_item
from url_identity import canonical_url
from watch_panel import calendar_ics, load_watch, watch_fragment

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "items.json")
OUT = os.path.join(HERE, "index.html")

esc = lambda s: html.escape(str(s), quote=True)


def load_json(path):
    """Read one JSON input and close its file before rendering."""
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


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


def companies_of(item, organisations):
    """The recorded subject of an item, and the company on whose own site it stands. A name that only occurs in the headline does
    not count, and neither does a site that merely ends like a company's."""
    names = {item.get("entity", "")}
    for source in item.get("sources", []):
        try:
            host = (urllib.parse.urlparse(source.get("url", "")).hostname or "").lower()
        except ValueError:
            continue
        for domain, name in organisations.get("site_org", {}).items():
            if host == domain or host.endswith("." + domain):
                names.add(name)
    return sorted(names - {""})


# The Federal Register writes the day of publication into the address of a document.
REGISTER_DAY = re.compile(r"https://www\.federalregister\.gov/documents/(\d{4})/(\d{2})/(\d{2})/")


def office_days(alerts, health):
    """{address: (word, day)} for each notice whose own office gives a day: in its feed, or in an address of the Federal Register.
    An Atom feed gives the day of the last change, so its word is "updated". ⛔ Never a guess: two days that differ give none."""
    found = {}
    for state in (health.get("document_states") or {}).values():
        entry, target = state.get("item") or {}, state.get("target") or {}
        day = parse_date(entry.get("publication_date") or "")
        if entry.get("url") and day.year > 1:
            found.setdefault(entry["url"], set()).add(("updated" if target.get("format") == "atom" else "published", day.date()))
    for alert in alerts:
        written = REGISTER_DAY.match(str(alert.get("url", "")))
        if written:
            try:
                found.setdefault(alert["url"], set()).add(("published", datetime.date(*map(int, written.groups()))))
            except ValueError:
                continue
    return {url: next(iter(days)) for url, days in found.items() if len(days) == 1}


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


def newest_per_document(alerts):
    """[(newest record, [its earlier versions])], newest document first.

    A changed document gets a new record and the old one stays in the bank. Side by side
    the two look equally current, so the page shows the newest and folds the rest.
    """
    groups = {}
    for alert in sorted(alerts, key=lambda a: str(a.get("timestamp", "")), reverse=True):
        groups.setdefault(alert.get("url") or id(alert), []).append(alert)
    return [(versions[0], versions[1:]) for versions in groups.values()]


def read_optional(*parts, default=None):
    """A data file that the board can do without."""
    path = os.path.join(HERE, *parts)
    return load_json(path) if os.path.isfile(path) else ({} if default is None else default)


def read_papers():
    """Read optional papers.json without letting a truncated or malformed file stop the build."""
    path = os.path.join(HERE, "papers.json")
    if not os.path.isfile(path):
        return {}
    try:
        data = load_json(path)
    except (OSError, ValueError) as exc:
        return {"_load_error": f"{type(exc).__name__}: {exc}"}
    return data if isinstance(data, dict) else {"_load_error": "papers store is not an object"}


def matched_feed(feed, spans, registry):
    """The live feed with its topics and research anchors, newest first."""
    incoming = [dict(it, reviewed=it.get("reviewed", False)) for it in feed.get("items", [])]
    for it in incoming:
        if it.get("reviewed") and it.get("topic"):
            it["topics"] = [it["topic"]]
            continue
        match = match_item(it, spans, registry)
        it["topics"] = [c["topic"] for c in match["topics"]]
        it["_topic_candidates"] = match["topics"]
        it["_anchor_match"] = match["anchor"]
        it["_anchor_ambiguous"] = match["ambiguous"]
    incoming.sort(key=lambda it: parse_date(it.get("date", "")), reverse=True)
    return incoming


def main():
    watch_data = load_watch(os.path.join(HERE, "watch_calendar.json"))
    ap = argparse.ArgumentParser(description="Render the AI News Board.")
    ap.add_argument("--plain", action="store_true",
                    help="turn source classes OFF: no marks, class filter or key. The kind of a source stays as a word. The other "
                         "axes (numbers, track record, research links) are unaffected.")
    plain = ap.parse_args().plain

    built_at = datetime.datetime.now(datetime.timezone.utc)
    built = built_at.strftime("%Y-%m-%d %H:%M UTC")
    mk, tmap = load_market()
    if mk:
        mk["strip_equities"] = load_json(os.path.join(HERE, "ticker_map.json"))["strip"]["equities"]
    registry = load_registry()
    tm = read_optional("tier_map.json")
    kinds = tm.get("source_types", {})
    reviewed = [dict(it, reviewed=it.get("reviewed", True), _example=True) for it in load_json(SRC)["items"]]
    for it in reviewed:
        it["topics"] = [it["topic"]] if it.get("topic") else []
    reviewed.sort(key=lambda it: parse_date(it.get("date", "")), reverse=True)
    ev, spans, feed = read_optional("article_evidence.json"), read_optional("article_spans.json"), read_optional("feed_items.json")
    incoming = matched_feed(feed, spans, registry)
    items = reviewed + incoming
    validate_board(items, spans, ev, registry, kinds)
    organisations = load_json(os.path.join(HERE, "org_registry.json"))
    for item in items:
        item["_companies"] = companies_of(item, organisations)

    alerts = read_optional("data", "regulatory_alerts.json", default=[])
    if alerts:
        validate_regulatory_alerts(alerts)
    documents = newest_per_document(alerts)
    health = read_optional("data", "surveillance_store.json")
    harnesses = read_optional("harnesses.json")
    if harnesses:                       # missing is said on the page and by the gate; broken still stops the build
        validate_harnesses(harnesses)
    releases, government = read_optional("releases.json"), read_optional("gov_conflict.json")
    checked = re.search(r"\bVerified (\d{4}-\d{2}-\d{2})\.", str(government.get("sources", "")))

    # Everything is made before any file is written, so that a fault leaves the old page, text and calendar as they are.
    doc = board_page.page({
        "build": sys.modules[__name__], "plain": plain, "built": built, "today": built_at.date(), "fetched": feed.get("fetched", ""),
        "items": items, "incoming": incoming, "reviewed": reviewed, "registry": registry, "tier_map": tm, "kinds": kinds,
        "ev": ev, "spans": spans, "mk": mk, "tmap": tmap, "documents": documents, "records": len(alerts),
        "priority": evaluated_alert_priority, "valid": has_valid_alert_evaluation,
        "health": health, "days": office_days(alerts, health), "releases": releases, "papers": read_papers(),
        "owner_note": board_page.owner_note(owner_counts([ev.get(source_url(it)) for it in incoming])),
        "primary": article_primary_sources(items, ev), "trends": read_optional("data", "trend_alerts.json"),
        "harnesses": harnesses, "registers": read_optional("registers.json"), "upcoming": read_optional("upcoming_models.json"),
        "government": government, "government_date": checked.group(1) if checked else None,
        "watch_html": watch_fragment(watch_data), "watch_date": watch_data["checked_at"],
    })
    latest = latest_text(items, releases.get("releases", []), [newest for newest, _ in documents], built,
                         parse_date, None if plain else {kind: spec["label"] for kind, spec in kinds.items()})
    calendar = calendar_ics(watch_data)
    Path(OUT).with_name("AI_OUTLOOK.ics").write_bytes(calendar)
    Path(OUT).with_name("latest.txt").write_text(latest, encoding="utf-8")
    Path(OUT).write_text(doc, encoding="utf-8")
    print(f"written: {OUT}  ({len(items)} items, {len(doc.encode('utf-8')) // 1000} KB, {'without source classes' if plain else 'with source classes'})")
    report_missing_stores(HERE)


if __name__ == "__main__":
    main()
