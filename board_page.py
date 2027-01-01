"""The page of the AI News Board: what a line shows and what stands in its fold.

build.py reads and checks the data and hands it over as one context; this module turns it into HTML. board_words.py says the
stored phrases in plain words. board_page.css and board_page.js are put into the page by page(), so index.html stands alone.
No style is written into an element. Standard library only.

One kind of row serves the whole page. The line says what is new. The fold behind it says how solid it is, and holds every
fact and caveat that has no place in the line. (On the page itself the fold is called "the details".)

Rules that hold for every part:
⛔ Never "Today", "Yesterday" or an age in the HTML. The words are fixed when the page is built and wrong from midnight on.
   The script works an age out when the page is read; without it the plain date stands, which is true.
⛔ At most two accents: the site's blue, and one amber for "speaks for itself or sells something" and "read with care".
   A mark is a shape and a word, never a colour alone.
⛔ No label of a model without the words that no person has checked it. claim_type is retired and is not shown; neither is
   agreement between readers of one model family, which cannot be told from a shared error.
⛔ The ids and classes that board_page.js reads (q, count, topic, conflictonly, feed-empty, radar-count, found, said, main, n, r, find,
   shelf, f-kind, data-t, data-k, data-c, data-p, data-j, data-mkt, data-ts) are its contract. Renaming one silently breaks the finding.
⛔ One spoken result: only #said is a status. Every other count is for the eye.
⛔ A day on which the board found something never stands without the word "found".
"""
import datetime as dt
import html
from pathlib import Path
import re

import board_words as words
import fetch_papers

HERE = Path(__file__).resolve().parent
PAGE = "https://nmairesearch.com/ai-news-board/"
CODE_URL = "https://github.com/NMAIResearch/ai-news-board"
LICENCE_URL = "https://creativecommons.org/licenses/by/4.0/"
OPEN_DAYS = 14          # news of this many days stands open, the rest is one click away
BESIDE = 6              # rows in each list beside the news

# The mark of a source: its word by kind. Its shape and colour come from the class, 1 to 5, in board_page.css.
KIND_WORD = {"primary-record": "official record", "independent": "research", "trade-press": "press",
             "independent-analyst": "analyst", "aggregator": "aggregator", "other": "not classified",
             "tool-vendor": "tool or data seller", "vendor-own": "company itself", "press-office": "press office"}
CLASS_WORD = {1: "Official record", 2: "Research", 3: "Press", 4: "Tool or data seller", 5: "Company itself or press office"}
# The canonical house scale: 1 has the least reason to shade a claim, 5 sells the thing the claim is about. It says where to
# check first. ⛔ It is no score of trust, truth or quality.
CLASS_SAYS = {1: "Primary records, regulators and court files. They have the least reason to shade a claim.",
              2: "Research institutes and universities. They live from being believed.",
              3: "Trade press, independent analysts, aggregators and publishers not classified yet. They sell reports, access or clicks.",
              4: "Sellers of tools or data. Their product gains from the way a claim is framed.",
              5: "Companies on their own topic, and press offices. They sell or speak for the thing that the claim is about."}
FILTER_WORD = CLASS_WORD | {3: "Press, analysts, not classified"}         # a filter names everything that it holds
NUMBERS = {"y": "The article gives something to compare its numbers with, such as a total or an earlier figure.",
           "partial": "The article gives something to compare some of its numbers with, not all.",
           "n": "The article gives nothing to compare its numbers with, such as a total or an earlier figure.",
           "n/a": "No numbers found in the article.", "?": "Not assessed."}
PRIORITY = {1: "priority 1, the highest", 2: "priority 2", 3: "priority 3", 4: "priority 4", 5: "priority 5, the lowest"}
# The five topic buttons and the topics of topic_registry.json they stand for.
TOPICS = (("All", ""), ("Models", "models"), ("Power and chips", "power_demand energy_forecast chips"), ("Law and policy", "regulation"),
          ("Work and cost", "work_automation code_automation cost"))
# The buttons of the rules: (label, the data-p values it shows). The first is on when the page opens. It holds the records that
# nobody has assessed: they may matter, so only priority 5 waits.
RADAR_PRIORITIES = (("1 to 4 and not assessed", "1 2 3 4 unassessed"), ("1 and 2", "1 2"), ("5", "5"),
                    ("Not assessed", "unassessed"), ("All", ""))
# A share, a multiple or a sum in a headline. Names with digits (GPT-6, OS3) and years do not count.
FIGURE = re.compile(r"(?<![\w.-])(?:[$£€]\s?\d[\d,.]*|\d[\d,.]*\s?(?:%|(?:per ?cent|x|times|million|billion|trillion|bn|tn)\b))", re.I)
# A title that speaks of AI, by its own words or by the name of a model.
ABOUT_AI = re.compile(r"\bA\.?I\b|\b(?i:artificial intelligence|super ?intelligence|machine learning|deep ?fakes?|chatbots?)\b"
                      r"|\b(?:ChatGPT|GPT-\d|Claude|Gemini (?:\d|AI)|Llama \d|Copilot|Grok|DeepSeek|Qwen)")

esc = lambda text: html.escape(str(text), quote=True)


WEB = re.compile(r"https?://[^\s\x00-\x20\x7f/?#][^\s\x00-\x1f\x7f]*", re.I)


def link(url, text):
    """A link to another site. ⛔ Only an http or https address becomes one. Anything else, and an empty one, stays plain text: an
    address from a feed may hold a script, and an empty one would lead back to this page."""
    url = str(url or "").strip()
    return f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">{text}</a>' if WEB.fullmatch(url) else str(text)


def small(text):
    return f"<small>{text}</small>" if text else ""


def moment(stamp):
    """A stored time stamp as an aware datetime, or None."""
    for form in ("%Y-%m-%d %H:%M UTC", "%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d"):
        try:
            when = dt.datetime.strptime(str(stamp or "").strip(), form)
            return when if when.tzinfo else when.replace(tzinfo=dt.timezone.utc)
        except ValueError:
            continue
    return None


def day_words(day, year=True):
    return f"{day.day} {day:%B %Y}" if year else f"{day.day} {day:%B}"


def date_words(stamp, year=True):
    """'22 December 2026' for a stored date, or the stored text when it is no date."""
    t = moment(stamp)
    return day_words(t, year) if t else esc(stamp or "")


def timed(t, text):
    """A time that the script watches: when it is older than a day and a half, the empty place says so in words."""
    return f'<span data-ts="{t:%Y-%m-%dT%H:%M:%SZ}">{text}<span class="stale"></span></span>'


def when(stamp):
    t = moment(stamp)
    return timed(t, f"{day_words(t, year=False)}, {t:%H:%M} UTC") if t else "date unavailable"


def looked_at(parts):
    """When each part was last looked at, each with its own time. ⛔ Never one time over several parts, and never the build time
    or a register's date in their place. Parts of one day share its name, so the line stays short."""
    stamps = [(name, moment(stamp)) for name, stamp in parts]
    if all(t for _, t in stamps) and len({t.date() for _, t in stamps}) == 1:
        each = ", ".join(timed(t, f"{name} {t:%H:%M}") for name, t in stamps)
        return f"Last looked at on {day_words(stamps[0][1], year=False)}: {each} UTC"
    return "Last looked at: " + ", ".join(f"{name} {when(stamp)}" for name, stamp in parts)


def snapshot(label, date):
    """A kept record says what day it is from, how long ago that is, and that nobody has looked since."""
    t = moment(date)
    day = f'{day_words(t)}<span data-age="{t:%Y-%m-%d}"></span>' if t else "date unavailable"
    return (f'<p class="note"><b>{esc(label)}: historical snapshot.</b> Recorded {day}. '
            f"Not refreshed by the daily news pipeline; current status is unverified.</p>")


def terms(pairs):
    """The list in a fold. A pair without content is left out."""
    return "<dl>" + "".join(f"<dt>{name}</dt><dd>{body}</dd>" for name, body in pairs if body) + "</dl>"


def more(title, body):
    return f'<details class="plain"><summary>{title}</summary>{body}</details>'


def scroll(name, body):
    """A table that may be wider than its place: the keyboard reaches it, and its name is read out."""
    return f'<div class="scroll" tabindex="0" role="region" aria-label="{esc(name)}">{body}</div>'


def table(name, heads, rows):
    head = "".join(f'<th scope="col">{h}</th>' for h in heads)
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return scroll(name, f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>")


# ---- news

def mark(source, plain=False):
    """What kind of source it is. With --plain the word stands without its class."""
    kind = source.get("source_type", "other")
    word = esc(KIND_WORD.get(kind, kind.replace("-", " ")))
    return f'<span class="kind">{word}</span>' if plain else f'<span class="k k{int(source["source_tier"])}">{word}</span>'


def owner_words(own, recorded_deal):
    """Owner, parent and deals of a source: a note beside the source, never a tier. A platform keeps its owner and the post's
    author apart. A deal stands under the party that made it. An announcement stands in a sentence of its own and is never
    called a deal of the owner. A source without a recorded owner gets no line."""
    if not own or not own.get("owner"):
        return ""
    who = esc(own["owner"]) + (f' (parent: {esc(own["holder"])})' if own.get("holder") else "")
    stop = "" if who.endswith(".") else "."
    text = f"{who}{stop}"
    if own.get("kind") == "platform":
        text = f'Platform: {esc(own.get("platform") or "")}, owned by {who}{stop} Author: {esc(own.get("author") or "not recorded")}.'
    entries = own.get("deals") if isinstance(own.get("deals"), list) else []
    for party, role in ((own["owner"], "owner"), (own.get("holder"), "parent")):
        if role == "parent" and party == own["owner"]:
            continue
        shown = [deal for deal in entries if recorded_deal(deal, party, labelled=True)]
        text += "".join(f' {esc(deal["note"])}.' for deal in shown if "announced_by" in deal)
        deals = [esc(deal["note"]) for deal in shown if "announced_by" not in deal]
        if deals:
            text += f' {"Deal" if len(deals) == 1 else "Deals"} of {esc(party)} ({role}): {"; ".join(deals)}.'
    return text


def owner_note(counts):
    """How many items name an owner and where the owners come from. counts is build.owner_counts of the live feed."""
    total, registry = counts["lines"], counts["registry"]
    if not total:
        return "No item of this feed shows who owns its source."
    say = "1 of these items says" if total == 1 else f"{total} of these items say"
    if 0 < registry < total:
        rest = "the other one" if registry == 1 else f"the other {registry}"
        origin = (f"For {total - registry} of them the owner was checked on 1 December 2026, "
                  f"for {rest} it comes from the board's older records.")
    elif registry:
        origin = f"The {'owner comes' if total == 1 else 'owners come'} from the board's older records."
    else:
        origin = f"The {'owner was' if total == 1 else 'owners were'} checked on 1 December 2026."
    return (f"{say} who owns the source and, where there is a record, that owner's deals with AI companies. When an outlet "
            f"reports on its own owner, the board grades the story as that owner's own claim. {origin}")


def quote_cells(quote, name=""):
    """Price and move of one quote. The script finds the parts again: b, .pct, time and i.
    ⛔ No price stands under a date that is not its own (measured on 31 July 2026: one date stood over four vintages)."""
    pct, value = quote.get("change_pct"), quote.get("value")
    price = "no price today" if value is None else f'{esc(quote.get("prefix", ""))}{value:,.{quote.get("dp", 2)}f}'
    return f'{name}<b>{price}</b> <span class="pct">{"" if pct is None or value is None else f"{pct:+.2f}%"}</span>'


def in_dollars(quote):
    """A share price with its currency. The source of prices serves listings in the United States only, so it is always the dollar."""
    return {"prefix": "$", "dp": 2} | quote


CARRIED = " (previous close carried forward)"


def price_words(entity, mk, tmap):
    """Share price of the company a story is about, or why there is none. ⛔ It states the move and stops: it never says that
    the story caused it. "Not on a stock exchange" is a fact about the company and "not covered" a limit of the price source,
    so the two stay apart."""
    ent = tmap.get(entity or "")
    if not ent:
        return ""
    if not ent.get("ticker"):
        if ent.get("uncovered"):
            return f'Listed, but not covered here: {esc(words.no_price(ent["uncovered"]))}.'
        return "Not on a stock exchange" + (f': {esc(words.unlisted(ent["private"]))}.' if ent.get("private") else ".")
    quote = (mk.get("equities") or {}).get(ent["ticker"])
    if not quote:
        return ""
    quote = in_dollars(quote)
    note = f' {esc(words.upper_first(ent["note"]))}.' if ent.get("note") else ""
    return (f'<span data-mkt="e:{esc(ent["ticker"])}" data-dp="{quote["dp"]}" data-pre="{esc(quote["prefix"])}">{quote_cells(quote, esc(ent["ticker"]) + " ")} on '
            f'<time>{date_words(quote.get("asof"))}</time><i>{CARRIED if quote.get("stale") else ""}</i></span>.{note} '
            + small("For context only: the board does not say that this story moved the price."))


def story_links(chain, unchecked):
    """Links from one story on the board to another. ⛔ It says "cites", never "restates": that one article links to another is
    all that is known. ⛔ A missing link is stated and never read as first-hand reporting."""
    cites, cited = chain.get("cites") or [], chain.get("cited_by") or []
    if not cites and not cited:
        if unchecked:
            return f"Not checked: {esc(unchecked)}"
        return "No link to another story on this board found. " + small("That is no proof of first-hand reporting.")
    out = []
    if cites:
        first, others = cites[0], f" +{len(cites) - 1} more" if len(cites) > 1 else ""
        out.append(f'<p>Cites a source of class {first["tier"]}: '
                   + link(first["url"], f'{esc(first["entity"] or first["name"])}, {esc(first["headline"])}') + f"{others}</p>")
    if cited:
        tiers = " and ".join(f"class {t}" for t in sorted({x["tier"] for x in cited}))
        names = esc(", ".join(dict.fromkeys(x["name"] for x in cited)))
        out.append(f'<p>Cited by {len(cited)} {"report" if len(cited) == 1 else "reports"} of {tiers}: {names}</p>')
    return "".join(out)


def conflict_notes(it):
    """A checkable stake of a source in its subject, noted by hand on the item or on the source. Never an accusation of a motive."""
    notes = [it["conflict"]] if it.get("conflict") else []
    return notes + [f'{s.get("name", "")}: {s["conflict"]}' for s in it["sources"] if s.get("conflict")]


def disclosed(it):
    """Whether the filter "With a disclosed conflict" holds the item: the board's own link to the company, or a stake noted by hand."""
    return bool(words.board_link(it.get("_companies", [])) or conflict_notes(it))


def further_sign(it, rec):
    """At most one, and only when it changes how the headline is read. A good track record is not shown: no reader could check a
    mark made from it. A caution is, because it gives its reason."""
    if it.get("rating") == "caution":
        return "track record: caution"
    own_house = {"vendor-own", "press-office"} & {s.get("source_type") for s in it["sources"]}
    if rec.get("claim_tier") == 5 and not own_house:
        return "reports on its owner"
    if it["denominator_stated"].strip().lower() == "n" and FIGURE.search(it["headline"]):
        return "a number with nothing to compare it with"
    return ""


def numbers_words(it):
    """The label about the numbers, who set it and what it rests on. An unknown label is never turned into a finding."""
    label = NUMBERS.get(it["denominator_stated"].strip().lower(), NUMBERS["?"])
    text = " ".join(filter(None, (label, words.labelled_by(it))))
    if not it.get("_example"):
        text += " " + small(esc(words.label_evidence(it)))
    if it.get("rating") == "caution":
        text += f'<p>Track record: caution. {esc(it.get("rating_note", "known recurring error to check"))}</p>'
    return text


def research_words(it, registry):
    """Related research from the topic registry. It is withheld when several pieces fit equally well."""
    found = it.get("_anchor_match")
    if it.get("_anchor_ambiguous"):
        return "Several pieces of related research fit equally well, so none is shown."
    entry = lambda a, kind: f'<p>{kind} ({esc(a.get("kind", "source"))}): {link(a["url"], esc(a["label"]))} {esc(a.get("note", ""))}'
    if found:
        first = found.get("evidence", [{}])[0]
        why = small(f'Found through "{esc(first.get("match", ""))}" {esc(words.WHERE.get(first.get("basis"), first.get("basis", "")))}.')
        return "".join(f'{entry(a, "Possibly related research")} {why}</p>' for a in found.get("anchors", []))
    if it.get("topic") in registry and it.get("reviewed", True):
        return "".join(f'{entry(a, "Related research")}</p>' for a in registry[it["topic"]].get("anchors", []))
    return ""


def news_fold(it, ctx, rec):
    build, url, plain = ctx["build"], ctx["build"].source_url(it), ctx["plain"]
    kinds = ctx["kinds"]

    def source(s):
        spec = kinds.get(s.get("source_type"), {})
        label = f'{esc(s["name"])}, {esc(spec.get("label", s.get("source_type", "other")))}.'
        return label if plain else f'{label} Class {int(s["source_tier"])} of 5{": " + esc(spec["basis"]) if spec.get("basis") else ""}.'

    notes = conflict_notes(it)
    conflict = "A stake, not an accusation. " + " ".join(esc(n.rstrip(".")) + "." for n in notes) if notes else ""
    own = words.board_link(it.get("_companies", []))
    also = [m["name"] for m in it.get("mentions") or [] if m["name"] != it.get("entity")] if it.get("entity") else []
    primary = "".join(f"<p>The article links to this {esc(build.primary_kind(u))}: {link(u, esc(build.primary_label(u)))}</p>"
                      for u in rec.get("primary_link_examples", [])[:3])
    primary += small("Anyone can follow the link. That it is there does not show that it supports the headline.") if primary else ""
    topics = "; ".join(
        f'{c.get("label")} (' + ", ".join(f'"{e.get("match")}" {words.WHERE.get(e.get("basis"), e.get("basis"))}' for e in c.get("evidence", [])[:3]) + ")"
        for c in it.get("_topic_candidates", []))
    tag = f'{esc(it["publisher_topic"])} ' + small("(the publisher's own tag, not an assessment)") if it.get("publisher_topic") else ""
    # Without an address there is no trail to report: "none found" would speak of a search that nobody made.
    trail = "" if plain or not url else story_links(rec.get("chain", {}), "" if ctx["spans"] is None else build.links_unchecked(ctx["spans"].get(url)))
    return terms([("Source", " ".join(source(s) for s in it["sources"])),
                  ("Owner", owner_words(rec.get("ownership"), build.recorded_owner_deal)),
                  ("Numbers", numbers_words(it)), ("Also named", esc(", ".join(also))),
                  ("Board's own link", own and f"<span data-s>{esc(own)}</span>"), ("Conflict", conflict),
                  ("Interest of the subject", esc(words.interest(it.get("entity", ""), ctx["tier_map"]))),
                  ("Share price", price_words(it.get("entity", ""), ctx["mk"], ctx["tmap"])),
                  ("Primary source", primary), ("Research", research_words(it, ctx["registry"])),
                  ("Publisher and subject", esc(words.speaks(rec, it["sources"][0].get("source_type", "")))), ("Publisher's tag", tag), ("Topics", esc(topics)),
                  ("Links to stories here", trail)])


def news_row(it, ctx):
    url = ctx["build"].source_url(it)
    rec = (ctx["ev"] or {}).get(url) or {}
    title = link(url, esc(it["headline"])) if url else esc(it["headline"])
    line = [f'{mark(s, ctx["plain"])} {esc(s["name"])}' for s in it["sources"]]
    if it.get("entity"):
        line.append(f'about {esc(it["entity"])}')
    elif it.get("mentions"):
        line.append("mentions " + esc(", ".join(m["name"] for m in it["mentions"][:4])))
    if it.get("_example"):
        line.append(esc(ctx["build"].fmt_date(it.get("date", ""))))
    sign = further_sign(it, rec)
    if sign:
        line.append(f'<span class="sign">{sign}</span>')
    topics = it.get("topics") or ([it["topic"]] if it.get("topic") else [])
    classes = " ".join(str(t) for t in sorted({int(s["source_tier"]) for s in it["sources"]}))
    dot = '<span class="dot"></span>'
    return (f'<li class="{"find" if it.get("_example") else "n"}" data-t="{esc(" ".join(topics))}" data-k="{classes}"{" data-c" if disclosed(it) else ""}>'
            f'<h4 class="hl">{title}</h4><details class="row"><summary><span>{dot.join(line)}</span></summary>'
            f'<div class="fold">{news_fold(it, ctx, rec)}</div></details></li>')


def by_day(rows, today, anchors=False, lead=None):
    """[(date or None, html)] in the order given: the day stands once, beside its rows. ⛔ Plain dates only. lead(day) is a word in
    front of the day where it is not the day of the things themselves."""
    out, current = [], object()
    for day, row in rows:
        if day != current:
            if out:
                out.append("</ol></section>")
            name = day_words(day, year=day.year != today.year) if day else "Date not stated"
            anchor = f' id="d-{day:%Y-%m-%d}"' if day and anchors else ""
            word = f"<span>{lead(day)}</span> " if lead and day else ""
            out.append(f'<section class="day"{anchor}><h3>{word}{name}</h3><ol class="rows">')
            current = day
        out.append(row)
    return "".join(out) + ("</ol></section>" if out else "")


def news_place(ctx):
    build, floor = ctx["build"], dt.datetime.min.replace(tzinfo=dt.timezone.utc)
    rows = []
    for it in ctx["incoming"]:
        d = build.parse_date(it.get("date", ""))
        rows.append((None if d == floor else d.date(), news_row(it, ctx)))
    edge = max((d for d, _ in rows if d), default=ctx["today"]) - dt.timedelta(days=OPEN_DAYS - 1)
    first, rest = [r for r in rows if r[0] and r[0] >= edge], [r for r in rows if not (r[0] and r[0] >= edge)]
    if not first:                       # a feed without a single day must not hide behind the fold
        first, rest = rest, []
    dated = [d for d, _ in rest if d]
    older = "" if not rest else (
        f'<details class="older"><summary>{len(rest)} older {"item" if len(rest) == 1 else "items"}{", back to " + day_words(min(dated)) if dated else ""}'
        f"</summary>{by_day(rest, ctx['today'], anchors=True)}</details>")
    counts, labels = {}, {k: v["label"] for k, v in ctx["registry"].items()} | {"none": "No topic found"}
    for it in ctx["incoming"]:
        for t in it.get("topics") or ["none"]:
            counts[t] = counts.get(t, 0) + 1
    buttons = "".join(f'<button type="button" data-topics="{t}" aria-pressed="{"true" if not t else "false"}">{esc(w)}</button>' for w, t in TOPICS)
    kinds = [] if ctx["plain"] else sorted({int(s["source_tier"]) for it in ctx["incoming"] for s in it["sources"]})
    boxes = "".join(f'<label><input type="checkbox" class="f-kind" value="{k}" checked><span class="k k{k}">{FILTER_WORD[k]}</span></label>' for k in kinds)
    choices = "".join(f'<option value="{esc(k)}">{esc(labels[k])} ({counts[k]})</option>' for k in labels if k in counts)
    off = ('<p class="note"><b>Source-class tiering is off.</b> Sources are shown without their class. Figures, track-record and '
           "anchor flags are unchanged.</p>" if ctx["plain"] else "")
    scale = "" if ctx["plain"] else " A source has a class: from 1, an official record, to 5, a company or a press office with its own news."
    return f"""<section class="place" id="news" aria-label="News"><span id="tab-news"></span><h2 class="sr">News</h2>
<div class="pick js-only" role="group" aria-label="Topic">{buttons}
<details class="more"><summary>More filters</summary><div class="sieve">{boxes}
<label><input type="checkbox" id="conflictonly">With a disclosed conflict</label>
<label>One topic only <select id="topic"><option value="">all</option>{choices}</select></label></div></details>
<p id="count" class="count"></p></div>
<p class="note">Open a line to see how solid it is. The labels are made by machine. No person has checked them, unless the details say "human checked".{scale}</p>{off}
<div class="cols"><div class="feed"><p id="feed-empty" class="empty"{" hidden" if rows else ""}>{"No items match these filters." if rows else "No news items: the feed is empty or not available today."}</p>
{by_day(first, ctx["today"], anchors=True)}{older}</div>
{beside(ctx)}</div></section>"""


ARXIV_ACK = fetch_papers.ACKNOWLEDGEMENT


def papers_state(ctx):
    """Return (status, items, data) for the arXiv papers list.

    status is one of 'ok', 'empty', 'error', 'stale', 'future', 'missing', 'corrupt' or 'invalid'.
    Validates full store shape, UTC run timestamps, same-run post-midnight crossover (papers at or
    after feed), and refuses to display an older, unverified, corrupted or future-dated list.
    """
    data = ctx.get("papers")
    if data is None or data == {}:
        return "missing", [], {}
    if not isinstance(data, dict) or "_load_error" in data:
        return "corrupt", [], {}
    if fetch_papers.validate_papers_data(data):
        return "invalid", [], {}

    p_time = fetch_papers.parse_utc_stamp(data.get("fetched"))
    f_time = fetch_papers.parse_utc_stamp(ctx.get("fetched"))
    built_raw = ctx.get("built")
    built_time = fetch_papers.parse_utc_stamp(built_raw) if built_raw else dt.datetime.now(dt.timezone.utc)
    if built_time is not None and p_time > built_time + dt.timedelta(minutes=fetch_papers.MAX_FUTURE_SKEW_MINUTES):
        return "future", [], data

    if data.get("status") == "error":
        if f_time is not None and p_time.date() < f_time.date():
            return "stale", [], data
        return "error", [], data

    if f_time is None:
        return "stale", [], data
    if (p_time - f_time) > dt.timedelta(hours=24):
        return "future", [], data
    if p_time.date() < f_time.date():
        return "stale", [], data

    items = data.get("items") or []
    if not items:
        return "empty", [], data
    return "ok", items, data


def _is_historical_snapshot(p_time, f_time, ctx):
    """True when both papers and feed share an older UTC date than the build timestamp."""
    if p_time is None or f_time is None:
        return False
    built_raw = ctx.get("built")
    built_time = fetch_papers.parse_utc_stamp(built_raw) if built_raw else dt.datetime.now(dt.timezone.utc)
    return built_time is not None and p_time.date() < built_time.date() and f_time.date() < built_time.date()


def papers_rule_sentence(data=None):
    """Plain-language selection rule, always shown even when empty or unavailable."""
    raw_cats = (data or {}).get("categories")
    cats = raw_cats if isinstance(raw_cats, list) and raw_cats and all(isinstance(c, str) and c.strip() for c in raw_cats) else list(fetch_papers.CATEGORIES)
    raw_limit = (data or {}).get("limit")
    limit = raw_limit if type(raw_limit) is int and 1 <= raw_limit <= fetch_papers.MAX_ALLOWED_LIMIT else fetch_papers.MAX_RESULTS
    cat_words = " or ".join(esc(c) for c in cats) if len(cats) <= 2 else ", ".join(esc(c) for c in cats)
    return (
        f"Up to {limit} newest submissions in arXiv {cat_words} (including cross-lists), "
        f"ordered newest first by submission date. No AI model selects, ranks or summarises these papers; "
        f"arXiv posts no announcements on Fridays, Saturdays or holidays."
    )


def papers_status_sentence(status, data, ctx):
    """Dated plain-words status line; avoids static 'today' wording and marks historical snapshots."""
    p_time = fetch_papers.parse_utc_stamp((data or {}).get("fetched"))
    f_time = fetch_papers.parse_utc_stamp(ctx.get("fetched"))
    p_when = timed(p_time, f"{day_words(p_time)}, {p_time:%H:%M} UTC") if p_time else ""
    snapshot = _is_historical_snapshot(p_time, f_time, ctx)
    if status == "ok":
        if snapshot and p_when:
            return f"Snapshot list fetched {p_when} (matching the {day_words(f_time)} feed)."
        return f"List fetched {p_when}." if p_when else "List date unavailable."
    if status == "empty":
        if snapshot and p_when:
            return f"No new AI papers were returned by arXiv (snapshot checked {p_when}, matching the {day_words(f_time)} feed)."
        return f"No new AI papers were returned by arXiv (checked {p_when})." if p_when else "No new AI papers were returned by arXiv."
    if status == "error":
        return (
            f"The list of new AI papers from arXiv could not be fetched ({p_when}). An older list is not shown in its place."
            if p_when else "The list of new AI papers from arXiv could not be fetched. An older list is not shown in its place."
        )
    if status == "stale":
        if f_time and p_time:
            return (
                f"The list of new AI papers from arXiv could not be fetched for {day_words(f_time)} "
                f"(the stored list is from {day_words(p_time)} and is not shown in its place)."
            )
        return "The list of new AI papers from arXiv could not be verified against a current feed date and is not shown."
    if status == "future":
        for_when = f"for {day_words(f_time)}" if f_time else "for this run"
        if p_when:
            return (
                f"The list of new AI papers from arXiv could not be verified {for_when} "
                f"(stored timestamp {p_when} lies in the future and is not shown)."
            )
        return f"The list of new AI papers from arXiv could not be verified {for_when}. An older list is not shown in its place."
    if status in {"corrupt", "invalid"}:
        for_when = f"for {day_words(f_time)}" if f_time else "for this run"
        return (
            f"The list of new AI papers from arXiv could not be fetched or verified {for_when} "
            "(stored data was unreadable or invalid and is not shown)."
        )
    for_when = f"for {day_words(f_time)}" if f_time else "for this run"
    return f"The list of new AI papers from arXiv could not be fetched {for_when}. An older list is not shown in its place."


def paper_link(paper):
    """Render a paper title linked only to a strictly validated canonical HTTPS arXiv abstract URL."""
    safe_url = fetch_papers.canonical_abstract_url(paper.get("url", ""))
    return link(safe_url, esc(paper.get("title", "")))


def beside(ctx):
    """The newest rules, models and arXiv papers next to the news, in the order of their places."""
    dot = '<span class="dot"></span>'
    chosen = [(a, earlier) for a, earlier in ctx["documents"] for p in [ctx["priority"](a)]
              if p in (1, 2) or (p != 5 and ABOUT_AI.search(str(a.get("title", ""))))][:BESIDE]
    rules = "".join(f'<li>{link(a.get("url"), esc(a.get("title", "")))}<span>{esc(a.get("jurisdiction", "Global"))}{dot}'
                    f'{rank(a, ctx).split(",")[0]}{dot}{notice_days(a, earlier, ctx)}</span></li>' for a, earlier in chosen)
    judges = "a machine or a person" if any(a.get("evaluation_method") == "human" for a, _ in chosen) else "a machine"
    models = "".join(f'<li>{link(r.get("url", ""), esc(model_name(r)))}<span>{esc(r.get("lab", ""))}{dot}'
                     f'{"API only" if r.get("evidence") == "closed" else "open weights"}{dot}{date_words(r.get("date"), year=False)}</span></li>'
                     for r in ctx["releases"].get("releases", [])[:BESIDE])
    why = (f'<p class="why">Only what {judges} gave priority 1 or 2, and titles that speak of AI unless they were judged the lowest. '
           'Everything else stands under <a href="#rules">Rules</a>.</p>')
    parts = [f'<section><h3>{head} <a href="#{place}">All {total}</a></h3><ul>{rows}</ul>{note}</section>' for head, place, total, rows, note in (
        ("New rules and notices", "rules", len(ctx["documents"]), rules, why),
        ("New models", "models", f'{len(ctx["releases"].get("releases", []))} listings', models, "")) if rows]

    p_status, p_items, p_data = papers_state(ctx)
    rule_text = papers_rule_sentence(p_data)
    status_text = papers_status_sentence(p_status, p_data, ctx)
    ack = esc(p_data.get("acknowledgement") or ARXIV_ACK) if isinstance(p_data.get("acknowledgement"), str) and p_data.get("acknowledgement").strip() else ARXIV_ACK
    if p_status == "ok":
        paper_rows = "".join(
            f'<li>{paper_link(p)}<span>'
            + dot.join(filter(None, (
                esc(p.get("authors", "")),
                esc(p.get("primary_category", "")),
                f'submitted {date_words(p.get("published"))}' if p.get("published") else "",
            )))
            + "</span></li>"
            for p in p_items
        )
        parts.append(
            f'<section><h3>New AI papers <a href="#papers">All {len(p_items)}</a></h3>'
            f'<ul>{paper_rows}</ul><p class="why">{rule_text} {status_text} {ack}</p></section>'
        )
    else:
        parts.append(
            f'<section><h3>New AI papers <a href="#papers">Details</a></h3>'
            f'<p class="why">{status_text} {rule_text} {ack}</p></section>'
        )
    return f'<aside class="side" aria-label="Newest rules, models and papers">{"".join(parts)}</aside>' if parts else ""


# ---- rules

def found_on(alert, year=True):
    """The day the board made this record, in words. It is not the date of the document."""
    try:
        return day_words(dt.date.fromisoformat(str(alert.get("timestamp", ""))[:10]), year)
    except ValueError:
        return "on a day that was not recorded"


def notice_days(alert, earlier, ctx):
    """'published 2 December, found 24 December': the office's own day where it gives one, and the day the board found the document.
    ⛔ A day of finding never stands without that word. A document with an earlier record was found with the first of them."""
    day = lambda t: day_words(t, year=t.year != ctx["today"].year)
    here, first = moment(alert.get("timestamp")), moment((earlier or [alert])[-1].get("timestamp"))
    word, own = ctx["days"].get(alert.get("url"), ("", None))
    parts = [(own, f"{word} {day(own)}")] if own else []
    parts.append((first.date(), f"found {day(first)}") if first else (dt.date.max, "found on a day that was not recorded"))
    if earlier and here:
        parts.append((here.date(), f"newer record {day(here)}"))
    return ", ".join(said for _, said in sorted(parts, key=lambda part: part[0]))


def rank(alert, ctx):
    """How much a notice matters, in the words of a line. A withdrawn assessment is not the same as none."""
    priority = ctx["priority"](alert)
    return PRIORITY[priority] if priority else "assessment withdrawn" if alert.get("assessment_withdrawal") else "not assessed"


def summary_of(alert):
    return str(alert.get("summary_finding", alert.get("summary", "")) or "").strip()


def first_line(alert, judged):
    """What a notice is about in one line: the first sentence of the stored summary, for an assessed document only."""
    if alert.get("assessment_withdrawal"):
        return "The assessment of this document was withdrawn."
    if not judged:
        return ""
    if not summary_of(alert):
        return ""
    sentence = re.split(r"(?<=[a-z0-9)\]])\.\s+(?=[A-Z])", summary_of(alert), maxsplit=1)[0].rstrip(".") + "."
    return sentence if len(sentence) <= 230 else sentence[:226].rsplit(" ", 1)[0] + " ..."


def rule_fold(alert, ctx, line=""):
    """One record of a notice. What only a machine judged says so here again. ⛔ The queue is an order of work and never stands for
    a priority; a withdrawn assessment keeps its words and loses its priority and its advice."""
    build, method = ctx["build"], alert.get("evaluation_method")
    withdrawn, valid = alert.get("assessment_withdrawal"), ctx["valid"](alert)
    summary, advice = summary_of(alert), None if withdrawn else alert.get("actionable_trigger")
    duty = ("legacy" if method == "legacy-unassessed" else "none" if not valid else "yes" if alert.get("is_operator_duty_shift")
            else "no-human" if method == "human" else "no")
    said = "" if summary == line else ("Kept from the withdrawn assessment: " if withdrawn else "") + esc(summary)
    if advice and str(advice).strip().lower() in ("none", "none.", "n/a"):
        advice = None
    capture = alert.get("source_capture_url", "")
    took = f' Read in {esc(alert["eval_duration_sec"])} seconds.' if alert.get("eval_duration_sec") else ""
    source = f' {link(capture, "Captured source")}.' if build.public_url(capture) else ""
    check = words.to_check(alert)
    return terms([("What it says", said), ("Withdrawn", withdrawn and "Assessment withdrawn. " + esc(withdrawn["reason"])),
                  ("New duty?", words.DUTY[duty]), ("Law named", esc(alert.get("statutory_reference") or "")),
                  ("Advice" if method == "human" else "Machine's advice", advice and esc(advice)),
                  ("Judged by", esc(words.judged_by(alert, ctx["priority"](alert)))),
                  ("Record", f'{"Assessed" if valid else "Recorded"} {found_on(alert)}.{took}{source}'),
                  ("What was read", check and f'{esc(words.what_was_read(alert))} <span class="hash">{esc(check)}</span>')])


def rule_row(alert, earlier, ctx):
    priority, dot = ctx["priority"](alert), '<span class="dot"></span>'
    line = first_line(alert, ctx["valid"](alert))

    def older(a):
        other = "" if (a.get("title"), a.get("url")) == (alert.get("title"), alert.get("url")) else f': {link(a.get("url"), esc(a.get("title", "")))}'
        return f'<p><b>Record of {found_on(a)}</b>, {rank(a, ctx)}{other}</p>{rule_fold(a, ctx)}'

    folded = more(f"Earlier versions of this record ({len(earlier)})", "".join(older(a) for a in earlier)) if earlier else ""
    return (f'<li class="r" data-p="{priority or "unassessed"}" data-j="{esc(alert.get("jurisdiction", ""))}">'
            f'<h4 class="hl">{link(alert.get("url"), esc(alert.get("title", "")))}</h4>{f"<p class=one>{esc(line)}</p>" if line else ""}'
            f'<details class="row"><summary><span><span class="p p{priority or 0}">{rank(alert, ctx)}</span>{dot}{esc(alert.get("jurisdiction", "Global"))}'
            f'{dot}{esc(alert.get("source", "Gazette"))}{dot}{notice_days(alert, earlier, ctx)}</span></summary><div class="fold">{rule_fold(alert, ctx, line)}{folded}</div></details></li>')


def rules_place(ctx):
    build, documents = ctx["build"], ctx["documents"]
    report = words.health(build.run_health_text(ctx["health"]))
    rows, renewed = [], set()
    for alert, earlier in documents:
        stamp = moment(alert.get("timestamp")) or build.parse_date(str(alert.get("timestamp", "")))
        rows.append((stamp.date() if stamp.year > 1 else None, rule_row(alert, earlier, ctx)))
        if earlier:
            renewed.add(rows[-1][0])
    regions = sorted({a.get("jurisdiction") for a, _ in documents if a.get("jurisdiction")})
    chip = lambda kind, options: "".join(
        f'<button type="button" data-radar="{kind}" data-values="{esc(v)}" aria-pressed="{"true" if i == 0 else "false"}">{esc(w)}</button>'
        for i, (w, v) in enumerate(options))
    picks = "".join(f'<div class="pick" role="group" aria-label="{word}"><span class="lab">{word}</span>{chip(kind, options)}</div>' for kind, word, options in (
        ("pri", "Priority", RADAR_PRIORITIES), ("jur", "Region", [("All", "")] + [(r, r) for r in regions])))
    how = f"""<div class="fold">
<p>Priority says how much a document matters for watching AI rules: 1 is a duty about AI that binds now, 2 a proposal that matters, 3 a development in practice, 4 background, 5 lies outside. Assessments from before the third version of the method only said what kind of document it is.</p>
<p>The order in which documents are read, the priority and a reading by a person are three separate things, and the details of each notice name them apart. Since the fourth version of the method a record says how many passages were read and how many were left; omitted text is unassessed. Documents that could not be assessed are counted by reason below and are checked again.</p>
<p>"Published" is the day that the office itself gives, in its feed or in the address of the document; "updated" stands where its feed gives only the day of the last change. "Found" is the day the board made its record. Where an office gives no day, or two that differ, only "found" stands. {len(documents)} documents, {ctx["records"]} records: a changed document shows its newest record, with the earlier ones in its details. Changes in the local collections of laws are watched in private and are not listed here.</p>
<p>{esc(report)} {esc(words.health(build.source_health_text(ctx["health"])))}</p></div>"""
    return f"""<section class="place" id="rules" aria-label="Rules"><span id="tab-radar"></span>
<h2>Sovereign Watch: new AI rules and notices from governments</h2>
<p class="intro">Notices from government bodies, read by machine for new AI rules. Machine output is not a legal finding: the priority, the summary and the duty of a record are a machine's guess, unless its details say "human-reviewed". Priority 1 matters most for AI rules, 5 the least. {esc(report.split(". ", 1)[0])}.</p>
{more("How to read the records, and what the last sweep left out", how)}
<div class="js-only" id="radar-filter">{picks}<p id="radar-count" class="count"></p></div>
<p id="radar-empty" class="empty"{" hidden" if rows else ""}>{"No documents match these filters." if rows else "The list of notices is not available today."}</p>
{by_day(rows, ctx["today"], lead=lambda day: "Found or renewed" if day in renewed else "Found")}</section>"""


# ---- models
# ⛔ A row is a listing, not a model: repackaged copies of one model are rows of their own, so the total is never a number of models.
# ⛔ The split into open weights and API only is never a headline: OpenRouter is taken in full, Hugging Face is a fixed list of
#    makers, so the two totals cannot be compared. Neither word is a grade.
# ⛔ No benchmark scores: that would be a ranking, with percentages of an unstated whole.

def model_name(row):
    """The name without the maker in front of it, which has a column of its own."""
    name, maker = str(row.get("model", "")), str(row.get("lab", ""))
    return name[len(maker) + 2:] if maker and name.lower().startswith(maker.lower() + ": ") else name


def weights(row):
    """Open weights link to where the listing says they lie."""
    if row.get("evidence") == "closed":
        return "API only"
    where = re.search(r"huggingface\.co/([\w.-]+/[\w.-]+)", row.get("evidence_note") or "")
    return link("https://huggingface.co/" + where[1], "open weights") if where else "open weights"


def models_place(ctx):
    data = ctx["releases"]
    rows = "".join(f'<tr><td>{date_words(r.get("date"), year=False)}</td><td>{esc(r.get("lab", ""))}</td><td>{link(r.get("url", ""), esc(model_name(r)))}</td>'
                   f"<td>{weights(r)}</td></tr>" for r in data.get("releases", []))
    head = "".join(f'<th scope="col">{h}</th>' for h in ("Date", "Maker", "Model", "Weights"))
    total = len(data.get("releases", []))
    listed = scroll("New models", f'<table class="models"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>') if rows else ""
    limits = more("Where the list comes from, and what it cannot show", f'<div class="fold"><p>{esc(data["disclosure"])}</p></div>') if data.get("disclosure") else ""
    return f"""<section class="place" id="models" aria-label="Models">
<h2>New models</h2>
<p class="intro"><b>{total} listings</b> in the last {data.get("window_days", 60)} days, newest first. One model can appear more than once, for example as a smaller or repackaged copy for other hardware. The date is the day it reached the list, not the maker's announcement. "Open weights" can be downloaded and checked; "API only" means it can only be used over the internet, with no file to inspect. Neither is a grade.</p>
<p id="models-empty" class="empty"{" hidden" if rows else ""}>{"No models match this search." if rows else "The list of models is not available today."}</p>
{listed}{limits}</section>"""


# ---- more

def shelf(anchor, title, about, body, old=""):
    """A closed fold with a line on what is inside. old is an address that others may still link to. ⛔ The summary is a button: no
    link and no heading in it. The heading stands behind it, for whoever moves by headings."""
    spot = f'<span id="{old}"></span>' if old else ""
    return (f'<details class="shelf" id="{anchor}"><summary><span class="name">{esc(title)}</span><span>{about}</span></summary>'
            f'<div class="inside"><h3 class="sr">{esc(title)}</h3>{spot}{body}</div></details>')


def not_today(anchor, title, old=""):
    """The place of a shelf whose file is missing or empty. ⛔ Never silently: the page says it here, and the evening's gate names the
    file (board_checks.report_missing_stores)."""
    return shelf(anchor, title, "Not available today.", "<p>The data behind this part are missing today. This says nothing about the subject itself.</p>", old)


def market_shelf(mk):
    """Prices of the day. ⛔ The newest date is the reference, and a price that is older says so in words: indices from FRED run a
    trading day behind. Do not flatten that by showing one date or by hiding the older ones."""
    if not mk or not (mk.get("indices") or mk.get("equities")):
        return not_today("market", "Market quotes")
    quotes = [("i:" + k, q["label"], q) for k, q in (mk.get("indices") or {}).items()]
    quotes += [("e:" + s, s, in_dollars(mk["equities"][s])) for s in (mk.get("strip_equities") or []) if (mk.get("equities") or {}).get(s)]
    newest = max((q.get("asof") or "" for part in ("indices", "equities") for q in (mk.get(part) or {}).values()), default="")
    t = moment(mk.get("generated"))
    seen = timed(t, f'<span id="mktseen">{day_words(t, year=False)}, {t:%H:%M} UTC</span>') if t else "a time that was not recorded"
    late = lambda q: f'from {moment(q["asof"]):%-d %b}' if moment(q.get("asof")) and q["asof"] < newest else ""
    cells = "".join(f'<li class="find" data-mkt="{esc(key)}" data-dp="{q.get("dp", 2)}" data-pre="{esc(q.get("prefix", ""))}">{quote_cells(q, esc(name) + " ")} '
                    f'<i>{late(q)}{CARRIED if q.get("stale") else ""}</i></li>' for key, name, q in quotes)
    return shelf("market", "Market quotes", f"Shares of AI companies and a few indices. Looked at {seen}.", f"""<ul class="quotes" id="mktstrip">{cells}</ul>
<p class="dim">Freshest data: <span id="mktasof">{date_words(newest)}</span>. A small date after a price means that it is older: FRED indices run a trading day behind, and a market closed on a given day has no later price. Shares are in US dollars. Each percentage is the move since that series' own previous observation, so a gap in the series is a longer window than a day. Context for the announced-vs-delivered lens, not a market call and not investment advice.</p>
<h4>Coverage limit: this is a US-listed view of AI hardware, not the market for it</h4>
<p>The quote source serves US and OTC ADR listings only, so the reachable China names are platform and cloud companies, not the domestic chipmakers. SMIC, Hua Hong, Cambricon, Samsung and SK Hynix cannot be shown here. OTC ADRs are thinly traded and can lag their home listing.</p>
<p><b>What that hides:</b> the Shanghai STAR Market listings are where the domestic AI-chip complex is being repriced, and none of them are reachable at this data tier. Moore Threads closed its 5 December 2025 debut up about 425 per cent (offer 114.28 yuan, close 600.50), and MetaX opened up about 693 per cent on 17 December. Neither is a small move and neither can appear above. The absence is a limit of this data tier, not evidence that nothing is happening.</p>""")


def sound_shelf(data):
    """Audio and video releases. ⛔ They never join the table of models and are never added to its total: other makers, other
    window. An empty list still shows the window and the makers without a route, so the gap is not hidden."""
    rows, counts = data.get("av_releases"), data.get("av_counts") or {}
    if rows is None:
        return not_today("sound", "Sound and film models")
    kind = lambda r: ("The maker itself declares it as " if r.get("kind_from") == "pipeline" else "A word in its name says that it is ") + esc(r.get("kind", "")) + "."
    copies = lambda n: f" {n} packaging or pretrained-base {'copy' if n == 1 else 'copies'} of the same release {'is' if n == 1 else 'are'} folded into this row." if n else ""
    listed = "".join(f'<li class="find">{link(r.get("url", ""), esc(r.get("model", "")))} <span class="dim">{esc(r.get("lab", ""))}, {date_words(r.get("date"))}. {kind(r)} '
                     f'{esc(words.upper_first(r.get("evidence_note", "")))}. {esc(r.get("source", ""))}.{copies(r.get("folded", 0))}</span></li>' for r in rows)
    silent = data.get("av_no_route") or []
    watched = "" if not silent else f'<h4>Watched, but without a public list that needs no login or key ({len(silent)})</h4><ul class="list">' + "".join(
        f'<li><b>{esc(x.get("maker", ""))}</b>: {esc(x.get("note", ""))} <span class="dim">(checked {date_words(x.get("checked"))})</span></li>' for x in silent) + "</ul>"
    return shelf("sound", "Sound and film models", f'{counts.get("total", len(rows))} releases in the last {data.get("av_window_days", "")} days.', f"""<p>{counts.get("audio", 0)} audio and {counts.get("video", 0)} video, from {counts.get("labs", 0)} of {counts.get("orgs_watched", 0)} organisations watched. {counts.get("folded", 0)} packaging or pretrained-base copies were folded into these rows.</p>
<ul class="list">{listed or "<li>No repository of a watched organisation has a release date inside this window.</li>"}</ul>{watched}
<h4>Where the list comes from, and what it cannot show</h4><p>{esc(words.table_words(data.get("av_disclosure", "")))}</p>""")


def harness_shelf(data):
    """Sources on tools for AI coding, each with its limit. ⛔ No ranking of the board's own."""
    if not data:
        return not_today("harnesses", "AI coding tools (harness landscape)", "tab-harnesses")
    cards = "".join(f'<li class="find">{link(e["url"], esc(e["name"]))} <span class="dim">{esc(e["status_label"])}</span><br>{esc(e["observed_signal"])}<br><span class="dim">Limit: {esc(e["boundary"])}</span></li>' for e in data["sources"])
    refs = "".join(f'<li class="find">{link(r["url"], esc(r["name"]))} <span class="dim">{esc(r["role"])}</span><br>{esc(r["boundary"])}</li>' for r in data["method_references"])
    project, source = data["project_status"], data["project_status"]["source"]
    return shelf("harnesses", "AI coding tools (harness landscape)", f'{len(data["sources"])} public sources on the tools that run AI models for coding work.', f"""{snapshot("Harness sources", data.get("checked_date"))}
<h4>{esc(data["title"])}</h4><p>{esc(data["scope"])}</p><p class="dim">{esc(data["method"]["order"])} {esc(data["method"]["limits"])} Sources checked {date_words(data["checked_date"])}; {len(data["sources"])} public source types.</p>
<ul class="list">{cards}</ul><h4>Benchmark method references</h4><ul class="list">{refs}</ul>
<h4>{esc(project["title"])}</h4><p>{esc(project["summary"])}</p><p class="dim">{esc(project["boundary"])} {link(source["url"], "Snapshot evidence at " + esc(source["commit"][:12]))}, {date_words(source["evidence_date"])}.</p>
<p class="dim">Conflict of interest: an OpenAI model made the first form of this presentation and an Anthropic model its present one; both companies make such tools, and Codex, an OpenAI tool, appears in the covered harness sources. The board therefore displays each source and limit and names no winner of its own.</p>""", "tab-harnesses")


def papers_shelf(ctx):
    """Searchable arXiv new AI papers shelf under More."""
    status, items, data = papers_state(ctx)
    rule_text = papers_rule_sentence(data)
    status_text = papers_status_sentence(status, data, ctx)
    ack = esc(data.get("acknowledgement") or ARXIV_ACK) if isinstance(data.get("acknowledgement"), str) and data.get("acknowledgement").strip() else ARXIV_ACK
    p_time = fetch_papers.parse_utc_stamp((data or {}).get("fetched"))
    f_time = fetch_papers.parse_utc_stamp(ctx.get("fetched"))
    fetched_label = timed(p_time, f"{day_words(p_time)}, {p_time:%H:%M} UTC") if p_time else ""

    if status != "ok":
        if status == "empty":
            summary = f"No papers returned. Checked {fetched_label}." if fetched_label else "No papers returned."
        elif status == "error" and fetched_label:
            summary = f"Could not be fetched ({fetched_label})."
        elif status == "future" and f_time:
            summary = f"Could not be verified for {day_words(f_time)}."
        elif f_time:
            summary = f"Could not be fetched for {day_words(f_time)}."
        else:
            summary = "Could not be fetched."
        return shelf(
            "papers",
            "New AI papers (arXiv)",
            summary,
            f'<p>{status_text}</p><p class="dim">{rule_text}</p><p class="dim">{ack}</p>',
        )

    dot = '<span class="dot"></span>'
    rows = "".join(
        f'<li class="find">{paper_link(p)} '
        f'<span class="dim">'
        + dot.join(filter(None, (
            esc(p.get("authors", "")),
            esc(", ".join(p.get("categories") or ([p["primary_category"]] if p.get("primary_category") else []))),
            f'submitted {date_words(p.get("published"))}' if p.get("published") else "",
        )))
        + "</span></li>"
        for p in items
    )
    snapshot = _is_historical_snapshot(p_time, f_time, ctx)
    if snapshot:
        summary = (
            f"{len(items)} papers in cs.AI or cs.LG (snapshot). Fetched {fetched_label}."
            if fetched_label else f"{len(items)} papers in cs.AI or cs.LG (snapshot)."
        )
    else:
        summary = (
            f"{len(items)} newest papers in cs.AI or cs.LG. Fetched {fetched_label}."
            if fetched_label else f"{len(items)} newest papers in cs.AI or cs.LG."
        )
    return shelf(
        "papers",
        "New AI papers (arXiv)",
        summary,
        f'<p>{rule_text} {status_text}</p><ul class="list">{rows}</ul><p class="dim">{ack}</p>',
    )


def documents_shelf(sources):
    if not sources:
        return shelf("sources", "Documents the news links to", "None today.", "<p>No article of today's news links to a paper, a record or a filing that the board could read.</p>")
    rows = "".join(f'<li class="find">{link(s["url"], esc(s["label"]))} <span class="dim">{esc(s["kind"])}. Linked from: {link(s["article_url"], esc(s["article_headline"]))}</span></li>' for s in sources)
    return shelf("sources", "Documents the news links to", f'{len(sources)} {"paper, record or filing" if len(sources) == 1 else "papers, records and filings"}.', f'<p>Primary documents extracted from current article links. A link is checkable, but its presence does not establish that it supports the article headline.</p><ul class="list">{rows}</ul>')


def signals_shelf(data):
    if not data:
        return not_today("signals", "Search and market signals")
    market, rows = data.get("market_signals", {}), []
    for word, group in (("fell", market.get("critical_drops", [])), ("rose", market.get("breakouts", []) + market.get("surges", []))):
        rows += [f'<li class="find"><b>{esc(d["ticker"])}</b> {word} by {abs(d["change_pct"]):.1f}% (${d.get("price", 0):.2f}{", " + date_words(d["asof"]) if d.get("asof") else ""})</li>' for d in group[:3]]
    for s in data.get("search_trend_matches", [])[:3]:
        rows.append(f'<li class="find"><b>{esc(s.get("query", ""))}</b> <span class="dim">Google Trends {esc(s.get("geo", ""))}, {esc(s.get("traffic", "traffic not stated"))}. {esc(", ".join(s.get("categories", [])))}</span></li>')
    for group in data.get("targeted_domain_signals", []):
        rows += [f'<li class="find">{link(a.get("url", ""), esc(a.get("title", "")))} <span class="dim">{esc(group.get("category", ""))}, {esc(a.get("source", ""))}, {esc(a.get("pub_date", ""))}</span></li>' for a in group.get("articles", [])[:1]]
    return shelf("signals", "Search and market signals", f'{len(rows)} {"lead" if len(rows) == 1 else "leads"} from search and prices.', f"""<p>Google Trends search spikes, Google News research-topic clusters and symmetrical market anomalies.</p><ul class="list">{"".join(rows)}</ul>
<p class="dim">Google Trends RSS is checked for US and GB mass-market searches against the published seven-topic taxonomy. Google News Search RSS supplies topic clusters. Market rows use the thresholds recorded in trend_monitor.py. A signal is a lead, not evidence that a claim is true.</p>""")


def examples_shelf(ctx):
    if not ctx["reviewed"]:
        return not_today("examples", "Worked examples")
    days = sorted(d for it in ctx["reviewed"] for d in [ctx["build"].parse_date(it.get("date", ""))] if d.year > 1)
    span = f", spanning {days[0]:%B %Y} to {days[-1]:%B %Y}" if days else ""
    rows = "".join(news_row(it, ctx) for it in ctx["reviewed"])
    return shelf("examples", "Worked examples", f'{len(ctx["reviewed"])} known claims, each held against a published base rate.', f'<p>Curated claims each carried against a published base rate, kept for reference. Newest first{span}. These are fixed exhibits, not news, so they sit outside the staleness cutoffs that drop old items from the feed. Read them as dated claims rather than current ones.</p><ol class="rows">{rows}</ol>')


def deflation_part(reg):
    """Claims whose figure came back different. ⛔ The claim side says WHERE A FIGURE CIRCULATES and is no attribution: never add a
    channel, a title, an address or a person to it. The register grades the number, not people."""
    rows = "".join(f'<li class="find"><b>{esc(r.get("claim", ""))}</b> <span class="dim">circulating via {esc(r.get("source", ""))}{f", register tier {esc(r["tier"])} of 5" if r.get("tier") else ""}</span><br>'
                   f'Correction: {esc(r.get("corrected", ""))}{f" <b>({esc(r["multiple"])})</b>" if r.get("multiple") else ""}<br><span class="dim">{esc(r.get("error", ""))}</span></li>' for r in reg["deflations"])
    return more(f'Corrected figures: the deflation register ({len(reg["deflations"])})', f'<p>Claims where the checkable figure came back different, with the correction and where it came from. <b>This register grades the number, not the person.</b> A figure taken from video or press is described by genre and register tier rather than named, so the claim line says where it circulates and is not an attribution; the checkable weight sits on the corrected line, which is what a reader should test. Being wrong once is not a verdict on a source.</p><ul class="list">{rows}</ul>')


def calendar_part(reg):
    paper = lambda a: f'<br>{link("https://doi.org/" + a["doi"], "Related research: " + esc(a["label"]) + " (DOI)")}' if a else ""
    rows = "".join(f'<li class="find"><b>{esc(r["label"])}</b> {esc(r["question"])}<br><span class="dim">Settles on: {esc(r["settles"])}</span>{paper(r.get("anchor"))}</li>' for r in reg["rows"])
    gauges = "".join(f'<li class="find"><b>{esc(g["name"])}</b> <span class="dim">(as of {esc(g.get("as_of", ""))})</span><br>{esc(g["reading"])}<br><span class="dim">Watch: {esc(g["watch"])} {esc(g.get("context", ""))}</span></li>' for g in reg.get("gauges", []))
    old = f'<h4>Historical gauge readings</h4><ul class="list">{gauges}</ul>' if gauges else ""
    return more(esc(reg.get("title", "AI Watch")), f'<p>{esc(reg.get("intro", ""))}</p><h4>Resolution calendar</h4><ul class="list">{rows}</ul>{old}<p class="dim">{esc(reg.get("provenance", ""))} {esc(reg.get("note", ""))}</p>')


def upcoming_part(upcoming, today):
    """Announced models. An announcement carried forward unchecked is no live target, so one older than 90 days says so."""
    rows = ""
    for u in upcoming["upcoming"]:
        checked = u.get("last_verified") or u.get("announced_date") or ""
        t = moment(checked)
        old = (today - t.date()).days if t else 0
        stale = f' <span class="sign">Stale: last verified {old} days before this page was built.</span>' if old > 90 else ""
        rows += (f'<li class="find">{link(u.get("url", ""), esc(u.get("model", "")))} <span class="dim">{esc(u.get("lab", ""))}, announced {date_words(u.get("announced_date"))}, {esc(u.get("status_label", u.get("status", "announced")))}</span><br>'
                 f'Target: {esc(u.get("target_window", ""))} <span class="dim">Verified {date_words(checked)}.</span>{stale}<br><span class="dim">{esc(u.get("notes", ""))}</span></li>')
    return more(f'Upcoming and announced ({len(upcoming["upcoming"])})', f'<p>Historical pre-release commitments. These records are not part of the daily release refresh; their current status has not been rechecked.</p><ul class="list">{rows}</ul><p class="dim">Tracking announced vs delivered: {esc(upcoming.get("disclosure", ""))}</p>')


def government_part(gov):
    """Government stakes in AI firms. ⛔ Flag, not narrate: a sourced structural conflict, not an accusation."""
    hats = "".join(f'<p><b>{esc(h["hat"])}.</b> {esc(h["detail"])}</p>' for h in gov.get("hats", []))
    roster = table("Government positions in AI companies", ("Company", "Government position", "Status", "Stack layer"), [[esc(r[k]) for k in ("company", "position", "status", "layer")] for r in gov.get("roster", [])])
    apart = "".join(f"<li>{esc(s)}</li>" for s in gov.get("separate", []))
    return more(esc(gov.get("title", "")), f'<p>{esc(words.table_words(gov.get("intro", "")))}</p>{hats}<p class="dim">{esc(gov.get("roster_note", ""))}</p>{roster}<h4>Kept separate (not equity)</h4><ul>{apart}</ul><p class="dim">Sources: {esc(gov.get("sources", ""))}</p><p class="dim">Conflict of interest: {esc(words.table_words(gov.get("coi", "")))}</p>')


def archive_shelf(ctx):
    reg, upcoming, gov = ctx["registers"] or {}, ctx["upcoming"] or {}, ctx["government"] or {}
    gone = lambda what: f'<p class="note"><b>{what}: not available today.</b> The data behind this part are missing.</p>'
    parts = ["<p>The original evidence is retained here. These entries have not been reverified as current; archived wording is not a present conclusion. The active monitoring questions in the watch calendar remain open.</p>",
             snapshot("Registers", reg.get("generated")) if reg else gone("Registers"),
             deflation_part(reg) if reg.get("deflations") else "", calendar_part(reg) if reg.get("rows") else "",
             snapshot("Announced models", upcoming.get("updated_at")) if upcoming else gone("Announced models"),
             upcoming_part(upcoming, ctx["today"]) if upcoming.get("upcoming") else "",
             snapshot("Government relationships", ctx["government_date"]) if gov else gone("Government relationships"), government_part(gov) if gov else ""]
    return shelf("archive", "Dated archive", "Corrected claims, earlier calendar, announced models and government stakes, each with its date.", "".join(parts))


def more_place(ctx):
    watch = shelf("watch", "Watch calendar", f'Dates and open questions to check, also as a calendar file. Updated by hand on {date_words(ctx["watch_date"])}.',
                  "\n" + ctx["watch_html"] + "\n", "tab-reference")
    return f"""<section class="place" id="more" aria-label="More"><h2>More</h2>
{watch}{market_shelf(ctx["mk"])}{sound_shelf(ctx["releases"])}{papers_shelf(ctx)}{documents_shelf(ctx["primary"])}{signals_shelf(ctx["trends"])}{harness_shelf(ctx["harnesses"])}{examples_shelf(ctx)}{archive_shelf(ctx)}</section>"""


# ---- top, foot and the whole

def today_line(ctx):
    """The day of the last run in one line, counted from the same rows that stand below."""
    build = ctx["build"]
    news = [build.parse_date(it.get("date", "")).date() for it in ctx["incoming"]]
    models = [moment(r.get("date")).date() for r in ctx["releases"].get("releases", []) if moment(r.get("date"))]
    notices = [str(a.get("timestamp", ""))[:10] for a, _ in ctx["documents"]]
    run = moment(ctx["fetched"])
    known = [d for d in (*news, *models, *(moment(n).date() for n in notices if moment(n))) if d.year > 1]
    day = run.date() if run else max(known, default=ctx["today"])
    count = lambda n, one, many, where: f'<a href="{where}">{n} {one if n == 1 else many}</a>' if n else f"no {many}"
    n = news.count(day)
    parts = [count(n, "news item", "news items", f"#d-{day:%Y-%m-%d}"), count(models.count(day), "new model listing", "new model listings", "#models"),
             count(notices.count(f"{day:%Y-%m-%d}"), "notice from a government found", "notices from governments found", "#rules")]
    return f"<strong>{day_words(day, year=False)}:</strong> " + ", ".join(parts)


def key_of_marks(ctx):
    """The five classes and what they rest on."""
    tm = ctx["tier_map"]
    contest, mail = tm.get("contest", {}), tm.get("contest", {}).get("email", "")
    keys = "".join(f'<li><span class="k k{t}">{CLASS_WORD[t]}</span><span>Class {t}. {CLASS_SAYS[t]}</span></li>' for t in sorted(CLASS_WORD))
    mix, covered, rows = {}, {}, words.firms(tm)
    for it in ctx["incoming"]:                                    # the live news only, and a firm once, as the table below has it
        if it.get("entity"):
            name = rows[it["entity"]]["entity"] if it["entity"] in rows and "(" not in rows[it["entity"]]["entity"] else it["entity"]
            covered[name] = covered.get(name, 0) + 1
        for s in it["sources"]:
            mix[int(s["source_tier"])] = mix.get(int(s["source_tier"]), 0) + 1
    entities = [[esc(e["entity"]) + (" (conflict disclosed)" if e.get("coi") else ""), esc(e["tier"]), esc(words.table_words(e["basis"]))] for e in tm.get("entities", [])]
    news = len(ctx["incoming"])
    basis = f"""<p>Contest any cell: email <a href="mailto:{esc(mail)}">{esc(mail)}</a>, or propose a change to <a href="{CODE_URL}/blob/main/tier_map.json">tier_map.json on GitHub</a>. {esc(contest.get("how", ""))}</p>
{table("Source classes", ("Class", "Tier", "Observable basis"), [[esc(s["label"]), esc(s["tier"]), esc(s["basis"])] for s in tm.get("source_types", {}).values()])}<h3>Who stands in which class when it speaks about its own business</h3><p>A class counts for claims about what a firm sells. On facts that have nothing to do with that, its class is lower. This holds for every firm alike.</p>{table("Firms and offices with their class", ("Entity", "Tier", "Observable basis"), entities)}
<h3>Sources of the {news} news items</h3><p>{", ".join(f"class {t}: {n}" for t, n in sorted(mix.items())) or "none"}.</p>
<h3>Whom the {news} news items are about</h3><p>{", ".join(f"{esc(e)} {n}" for e, n in sorted(covered.items(), key=lambda kv: -kv[1])) or "no company was recorded"}. The others have no single subject.</p>"""
    return f"""<h3>The five marks</h3><ul class="keys">{keys}</ul>
<p>Class 1 has the least to gain from a claim, class 5 speaks about itself. Amber marks a source that speaks for itself or sells something on its topic. Blue marks official records and research. The grey ring is press, which sells reports, access or clicks. A line carries one more sign at most: when the track record of the source asks for caution, when an outlet reports on its owner, or when a share, a multiple or a sum in the headline has nothing to compare it with in the article.</p>
{more("Every source class with its basis, and the mix on this page", basis)}"""


def method(ctx):
    owners = f'<h3>Who owns the source</h3><p>{esc(ctx["owner_note"])}</p>' if ctx["incoming"] else ""
    return f"""<details class="method" id="method"><summary>How it works, and what it cannot show</summary><div><h2 class="sr">How it works, and what it cannot show</h2>
<p>The newest stories come first, from feeds chosen for this board. The word in front of the publisher's name says what kind of source it is. That is read from the web address. It does not grade the story or its publisher. The claim itself gets a class only where the board's records show how the publisher is linked to the company in the story. A link to related research appears only when one topic fits best. The board shows things that can make a claim weaker, such as a number with nothing to compare it with. It does not say what is true. Each part says what it cannot show.</p>
{owners}
<h3>Local AI models in the daily run</h3>
<p>Two local AI models run in the daily process (checked on 30 December 2026). Both run on the board's own computer, not at a company's service. No hosted AI model is asked anything in the daily run. From hosted AI services, the run reads only public lists of models on OpenRouter and Hugging Face.</p>
<p>In the news refresh, Google's gemma4:12b decides whether an article says what its numbers are compared with (all, some or none). Fixed rules first settle articles with no numbers and articles where every sentence with a number matches words of comparison. Readable articles left unsettled that fit the input limit go to gemma4:12b. It reads the headline, the opening of the article and every extracted sentence with a number in it. If it fails or gives no usable answer, the item stays not assessed. Source classes, subject companies, owners and related research are set by fixed rules or hand-kept records, not by a model.</p>
<p>In the daily Sovereign Watch sweep, Alibaba's qwen4:35b-a3b-q4_K_M reads newly captured or changed notices from governments (the extracted text, or for long documents the opening and passages around words about AI). For each notice it gives a priority from 1 to 5, a short summary, any law named in the text and a suggested next step. It also flags whether the notice appears to set a new binding AI duty, and must supply a verbatim quote that stands in the text it read. If the model fails or a check rejects its answer, the notice stays not assessed. Each notice's details name the model that judged it, where one was recorded.</p>
<p>No person checks these labels before they appear, unless the details say "human checked" for a news item or "human-reviewed" for a notice. A machine label cannot show whether a claim or a figure is true, or whether the model read the text rightly. On a news item, it judges only the extracted sentences with numbers, using the headline and opening for context, not figures missed or the rest of the article. On a government notice, it is not a legal finding, and for a long document it cannot cover passages that were left out.</p>
<h3>Method and limits</h3><ul><li>The class of a source never accepts, rejects or ranks a claim.</li><li>A story can have more than one topic.</li><li>Links to arXiv, to a DOI and to official pages that stand in an article are listed as primary sources the article links to. A link is not treated as proof that the document supports the headline.</li></ul>
{"" if ctx["plain"] else key_of_marks(ctx)}</div></details>"""


DISCLOSURE = ("AI disclosure: AI models helped to make this page. The author directs the work. Machine and human evidence methods are "
              "identified for each item.")
CONFLICT = ("Conflict of interest: An Anthropic model made this page and its wording, and helped to build the original method and tiers. An OpenAI "
            "model later changed the matching, the tiers and the record of sources. A Google model read a draft of this page before it went live. "
            "A Google model also made the arXiv new-papers panel, and an OpenAI model reviewed it. "
            "All three companies are subjects on this board, so this is a direct conflict for each of them. It is disclosed, and none of them is "
            "an independent check on its own company. All three stand under the same published rules as every other subject. Independent "
            "analysis, not investment advice.")


def foot(ctx):
    mail, dot = ctx["tier_map"].get("contest", {}).get("email", ""), '<span class="dot"></span>'
    contact = f'<a href="mailto:{esc(mail)}">{esc(mail)}</a>' if mail else '<a href="https://nmairesearch.com/feedback/">feedback</a>'
    return f"""<footer class="foot">{method(ctx)}
<p>{DISCLOSURE}</p>
<p>{CONFLICT}</p>
<p>Corrections welcome on any judgement here, and they are marked in place with their reason: {contact}</p>
<p><a href="{CODE_URL}">Code and data</a>{dot}<a href="{CODE_URL}#for-the-maintainer">How it is run</a>{dot}<a href="latest.txt">The newest items as plain text</a>{dot}Licence: <a href="{LICENCE_URL}" rel="license">CC BY 4.0</a>, with credit to NMAI Research; headlines and titles belong to their publishers and are not covered{dot}Page built {esc(ctx["built"])}</p></footer>"""


# The main site's header (index.html and site-header.css of nmairesearch.github.io), without its language links.
HEADER = """<header class="site-header"><div><a class="brand" href="https://nmairesearch.com/">NMAI Research</a>
<div class="brand-subtitle">Independent AI research</div></div>
<nav aria-label="Main navigation" class="site-nav"><a href="https://nmairesearch.com/research.html">Research<span class="nav-vault"> Vault</span></a><a href="https://nmairesearch.com/software-vault/">Software<span class="nav-vault"> Vault</span></a><a href="https://nmairesearch.com/game-vault/">Game<span class="nav-vault"> Vault</span></a><a href="https://nmairesearch.com/music-vault/">Music<span class="nav-vault"> Vault</span></a><a href="https://nmairesearch.com/video-vault/">Video<span class="nav-vault"> Vault</span></a></nav>
<button id="themeToggle" class="theme-toggle-btn" type="button" hidden>Theme</button></header>"""

# Runs before the first paint: the theme (a stored choice first, then the system's), and which place to show. An address inside a
# place is found by board_page.js. boardAges() runs right behind the line of times: words that came later would push the page down.
FIRST = """(function(){var d=document.documentElement,t=null,h=location.hash.slice(1);d.classList.add('js');
try{t=localStorage.getItem('nmai-theme');}catch(e){}
if(t!=='dark'&&t!=='light'){t=window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light';}
d.setAttribute('data-theme',t);d.setAttribute('data-place',/^(rules|models|more)$/.test(h)?h:'news');})();
function boardAges(){var all=document.querySelectorAll('[data-ts]'),i,hours,note;for(i=0;i<all.length;i++){
note=all[i].querySelector('.stale');hours=(Date.now()-Date.parse(all[i].getAttribute('data-ts')))/36e5;
note.textContent=hours>36?' (not renewed for '+(hours<48?'over a day':Math.floor(hours/24)+' days')+')':'';}}"""


def page(ctx):
    numbers = (("news", "News", len(ctx["incoming"])), ("rules", "Rules", len(ctx["documents"])),
               ("models", "Models", len(ctx["releases"].get("releases", []))), ("more", "More", ""))
    places = "".join(f'<a href="#{key}">{word} <span data-n="{n}">{n}</span></a>' for key, word, n in numbers)
    elsewhere = "".join(f'<a href="#{key}" hidden></a> ' for key, _, _ in numbers)
    css, js = ((HERE / name).read_text(encoding="utf-8") for name in ("board_page.css", "board_page.js"))
    css = re.sub(r"\n+", "\n", re.sub(r"/\*.*?\*/", "", css, flags=re.S)).strip()
    dot = '<span class="dot"></span>'
    seen = looked_at((("news", ctx["fetched"]), ("rules", ctx["health"].get("last_run")), ("models", ctx["releases"].get("generated"))))
    text = f"""<!doctype html><html lang="en-GB"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI News Board, Sovereign Watch and Harness Landscape</title>
<meta name="description" content="AI news with the kind of each source, new AI rules and notices from governments, new models and sources on AI coding tools. Updated daily, with a short plain text version.">
<link rel="canonical" href="{PAGE}">
<link rel="alternate" type="text/plain" href="latest.txt" title="The newest items as plain text">
<script>{FIRST}</script>
<style>{css}</style></head>
<body class="{"plainmode" if ctx["plain"] else ""}"><a class="skip-link" href="#main">Skip to the content</a>
{HEADER}
<main class="board"><div class="head"><h1>AI News Board &amp; Sovereign Watch</h1>
<p class="lede">AI news, new rules from governments (the Sovereign Watch) and new models, renewed daily, and behind every line how solid it is.</p>
<p class="today">{today_line(ctx)}</p>
<p class="state">{seen}{dot}<a href="latest.txt">Plain text</a>{dot}<a href="#method">How it works</a></p><script>boardAges();</script></div>
<div class="bar"><nav class="places" aria-label="Places on this page">{places}</nav><input id="q" class="search js-only" type="search" aria-label="Search news, rules and models" placeholder="Search the board"></div>
<p class="found js-only" id="found" hidden><b id="found-here"></b> <button type="button" id="found-all" hidden></button> <span id="found-else"></span> {elsewhere}</p>
<p id="said" class="sr" role="status"></p><p class="sr">Links to other sites open in a new tab.</p>
<div id="main" tabindex="-1">
{news_place(ctx)}
{rules_place(ctx)}
{models_place(ctx)}
{more_place(ctx)}
</div>
{foot(ctx)}</main>
<script>{js.strip()}</script>
</body></html>"""
    return "\n".join(line.rstrip() for line in text.splitlines())
