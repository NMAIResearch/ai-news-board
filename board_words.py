"""What the stores say, in the words a person would use.

The stored phrases stay as they are: they are the record, and other programs read them. This module says the same thing on
the page. A phrase that has no plain words yet is shown as it is stored, so a store that learns a new phrase loses nothing.
⛔ Plain words may not be softer than the stored ones: "unassessed", "unverified" and "no person" stay in every sentence.
Standard library only.
"""
import re


def number(digits):
    return f"{int(digits):,}"


def upper_first(text):
    """The first letter as a capital, and every other sign as it is: str.capitalize() would write 'hugging face'."""
    text = str(text)
    return text[:1].upper() + text[1:]


def say(table, text):
    """The first entry of a table that fits the whole text, or the text itself."""
    text = str(text or "").strip()
    for pattern, plain in table:
        found = re.fullmatch(pattern, text)
        if found:
            return plain(found) if callable(plain) else found.expand(plain)
    return text


# ---- numbers in a story: label_items.py and board_checks.unreadable_reason

def _read_all(found):
    total, matched = int(found[1]), int(found[2])
    read = {1: "It read the one sentence with a number in it.", 2: "It read both sentences with a number in them."}.get(
        total, f"It read all {total} sentences with a number in them.")
    if total == 1:
        search = f"A word search found {'words' if matched else 'no words'} of comparison there."
    else:
        share = {0: "neither" if total == 2 else "none", total: "both" if total == 2 else "all"}.get(matched, matched)
        search = f"A word search found words of comparison in {share} of them."
    return f"{read} {search} The label comes from the model, so the two can disagree."


def _sentences(total):
    """'the article's 4 sentences with a number in them', or without the count where none is stored."""
    if not total:
        return "the article's numbers", "stay"
    return ("the article's one sentence with a number in it", "stays") if total == 1 else (f"the article's {total} sentences with a number in them", "stay")


# What happened when no label came of it. One true sentence each: a model that answered wrongly did read, so "not read" would be false.
FAILED = {
    "model review failed; denominator remains unassessed": "The AI model gave no answer that could be used, so {what} {stay} unassessed.",
    "model returned an invalid denominator label": "The AI model answered with a label that does not exist, so {what} {stay} unassessed.",
    "model review skipped; regex did not settle every figure-sentence":
        "No AI model read the article, and the fixed rule could not settle everything, so {what} {stay} unassessed.",
}
EVIDENCE = (
    (r"model read all (\d+) figure-sentence\(s\); (\d+) of \d+ figure-sentence\(s\) matched a base cue", _read_all),
    (r"no figure in (\d+) chars of article text", lambda m: f"No number stands in the {number(m[1])} characters of the article that were read."),
    (r"all (\d+) figure-sentence\(s\) state a base", lambda m: (
        "The one sentence with a number in it says what to compare it with." if m[1] == "1"
        else f"All {m[1]} sentences with a number in them say what to compare it with.")),
    (r"complete figure evidence needs (\d+) prompt characters, above the (\d+)-character review budget",
     lambda m: f"The sentences with numbers are too long for the AI model ({number(m[1])} characters, {number(m[2])} at most), so none was read."),
    (r"no stored article", "No copy of the article is stored."),
    (r"article not fetched \((.+)\)", r"The article could not be fetched (\1)."),
    (r"empty article text; assessment unavailable", "The stored article is empty."),
    (r"(too little text was read): (\d+) characters, and the board asks for at least (\d+)",
     lambda m: f"{upper_first(m[1])}: {number(m[2])} characters, and the board asks for at least {number(m[3])}."),
)
LABELLED = {"rule": "A fixed rule set this label; no person has checked it.",
            "local-model": "An AI model set this label; no person has checked it."}


def labelled_by(item):
    """Who set the label about the numbers."""
    if item.get("_example"):
        return "The label was set when the example was chosen."
    if item.get("label_source") == "human":
        return "Human checked."
    if item.get("review_stale"):
        return "A person checked it once, and the article has changed since."
    return LABELLED.get(item.get("evidence_method"), "")


def label_evidence(item):
    """What the label rests on, and how many sentences with a number there are."""
    stored, total = str(item.get("label_evidence") or "").strip(), (item.get("evidence_coverage") or {}).get("total")
    if stored in FAILED:
        what, stay = _sentences(total)
        return FAILED[stored].format(what=what, stay=stay)
    said = say(EVIDENCE, stored)
    said = upper_first(said) + ("" if said.endswith(".") else ".") if said else "Not assessed."
    if total and not said.startswith(("It read", "All ", "The one ")):
        said += " The article has one sentence with a number in it." if total == 1 else f" The article has {total} sentences with a number in them."
    return said


# ---- who speaks: article_evidence.claim_relative_tier

NO_CLASS = "so the claim itself gets no class"
SPEAKS = (
    (r"no recorded claim relationship between (.+) and the subject",
     rf"Not known: the board has no record of a link between the publisher's owner, \1, and what the story is about, {NO_CLASS}."),
    (r"no recorded claim relationship between (.+) and (.+)", rf"Not known: the board has no record of a link between the publisher's owner, \1, and \2, {NO_CLASS}."),
    (r"publisher relationship to subject not recorded",
     f"Not known: the board has no record of how this publisher is linked to what the story is about, {NO_CLASS}."),
    (r"publisher is the subject \((.+)\)", r"\1 writes about itself here. The claim counts as class 5 of 5: it comes from the party it is about."),
    (r"publisher owner (.+) holds a recorded stake in (.+)", r"The owner, \1, holds a recorded stake in \2. The claim counts as class 4 of 5."),
)
PRESS_OFFICE = ("An institution writes here about its own work or its own people. The board has not recorded how the subject of this story is linked to "
                f"it, {NO_CLASS}.")


def speaks(record, kind=""):
    """How the publisher stands to the subject. kind is the kind of source: a press office speaks for its house either way."""
    basis = record.get("tier_basis") or "not assessed"
    if kind == "press-office" and not record.get("claim_tier"):
        return PRESS_OFFICE
    said = say(SPEAKS, basis)
    if said != basis:
        return said
    tier = record.get("claim_tier")
    return f"The claim counts as class {tier} of 5: {basis}." if tier else f"Not known: {basis}, {NO_CLASS}."


# ---- two different interests, never under one word

# The board's own link to a company: a model of it helped to make this board. Kept by hand, and the same words for each.
MAKERS = {
    "Anthropic": "An Anthropic model made this page and its wording, and helped to build the original method.",
    "OpenAI": "An OpenAI model later changed the matching, the tiers and the record of sources.",
    "Google": "A Google model read a draft of this page and named its faults.",
}
MAKERS["Google DeepMind"] = MAKERS["Google"]


def board_link(names):
    """What the board has to say about itself when one of these companies is the subject or the publisher."""
    said = list(dict.fromkeys(MAKERS[name] for name in names if name in MAKERS))
    return "A model of this company helped to make this board. " + " ".join(said) if said else ""


def firms(table):
    """{name: its row} for every firm that the board's own table puts into class 5. One row may name several firms."""
    found = {}
    for row in table.get("entities", []):
        if str(row.get("tier")) == "5" and not row.get("self"):
            for name in re.sub(r"\(.*?\)", "", row["entity"]).split("/"):
                found[name.strip()] = row
    return found


def interest(name, table):
    """What a firm of class 5 sells, in the words of the board's own table: for every such firm alike, or for none."""
    row = firms(table).get(name)
    if not row:
        return ""
    return f'{name}: {row["basis"].split(";")[0].strip()}. Where it speaks about this itself, its word counts as class 5 of 5.'


# Words of the hand-kept tables that only their authors would understand. The tables themselves are not changed here. One row
# carries a general rule as if it were its own; the page says that rule once, for every firm.
TABLE_WORDS = ((" Claim-relative: lower on unrelated facts", ""), ("funder prior", "funder bias"), ("usually carries less book", "is less likely to be self-interested"),
               ("moves three books:", "touches three roles at once:"),
               ("Non-neutral on this node; carried as reported", "So the board is not neutral here, and it only repeats what was reported"),
               ("no keyless machine-readable release route", "no list of releases that a program can read without a key"))


def table_words(text):
    for stored, plain in TABLE_WORDS:
        text = str(text).replace(stored, plain)
    return text


WHERE = {"headline": "in the headline", "publisher tag": "in the publisher's tag", "article span": "in the article"}
UNREACHED = (r"(.+); not reachable on this data tier", r"\1; the board's source of prices does not reach it")


def no_price(reason):
    """Why there is no price. ⛔ Only the lasting fact: a remark behind it (such as a reported listing) has neither source nor date."""
    return say((UNREACHED,), reason).rstrip(".")


def unlisted(reason):
    return str(reason).split(";")[0].strip().rstrip(".")


# ---- rules: sovereign_watch.py and sovereign_intake.py

REASONS = (
    (r"supporting quote is absent from the selected source ranges",
     "the sentence that the AI model quoted as its support is not in the text it was given"),
    (r"statutory reference is absent from the selected source ranges", "the law that the AI model named is not in the text it was given"),
    (r"invalid model schema", "the AI model's answer did not have the form that was asked for"),
    (r"priority exceeds assessed relevance", "the AI model gave a higher priority than its own judgement of the subject allows"),
    (r"no AI keyword match(?:; not evaluated)?", "no word about AI was found in it, so no AI model read it"),
)
DUTY = {"legacy": "Unassessed (an old record).", "none": "Unassessed.", "yes": "Possibly a new duty for those who run AI systems. Unverified.",
        "no": "The machine found no new duty for those who run AI systems. Unverified.", "no-human": "The person who read it found no new duty for those who run AI systems."}


def judged_by(alert, priority):
    """Who gave the priority, and whether a person looked. The names of the methods are those of board_checks.py."""
    method, model = alert.get("evaluation_method"), alert.get("model")
    if alert.get("assessment_withdrawal"):
        who = "The assessment was withdrawn, so the record has no priority."
    elif method == "legacy-unassessed":
        who = (f'Nobody: unassessed. It is an old record, and how it was judged then was not stored. '
               f'Its raw priority was {alert.get("legacy_raw_priority")}.')
    elif priority is None:
        reason = say(REASONS, alert.get("assessment_error") or "the assessment is incomplete")
        who = f"Nobody: unassessed, because {reason}."
    elif method == "human":
        who = f"A person gave it priority {priority}."
    elif method == "administrative-noise-rule":
        who = f"A fixed rule gave it priority {priority}."
    else:
        who = f"An AI model gave it priority {priority}."
    snippet = (" It saw only a snippet: this is an old assessment, and the full document was not stored."
               if method == "local-model" and alert.get("assessment_version") not in (3, 4) else "")
    named = f' The model{" in use then" if priority is None else ""}: {model}.' if model else ""
    reviewed = {True: " Human-reviewed.", False: " No person has reviewed it."}.get(
        alert.get("reviewed"), " Whether a person reviewed it was not recorded.")
    queue = f' Its place in the reading queue, {alert.get("source_queue_priority")}, only set the order of work.'
    return who + snippet + named + reviewed + queue


def what_was_read(alert):
    """The part of the document that was assessed, or "" for a record from before this was counted."""
    cover = alert.get("assessment_coverage")
    if not cover:
        return ""
    size = f'{cover["text_chars"]:,} characters'
    if cover["scope"] == "extracted text":
        return f"The whole text that was taken from the page, {size}."
    if cover["scope"] == "passages only":
        return (f'{cover["passages_read"]} of {cover["passages_read"] + cover["passages_left"]} passages, chosen from the opening and '
                f"the parts around words about AI. The text has {size}; what was left out is unassessed.")
    return f'Nothing: 0 passages read, {cover["passages_left"]} left. The text has {size}.'


def to_check(alert):
    """The exact characters and digests, for whoever wants to repeat it. A digest that two texts share is written once."""
    cover = alert.get("assessment_coverage")
    if not cover:
        return ""
    ranges = ", ".join(f"[{start}, {end})" for start, end in cover["ranges"])
    read = f"Characters read, counted from 0, without the last one of each range: {ranges}. " if ranges else ""
    text, part = alert["source_text_sha256"], cover["selected_text_sha256"]
    digests = f"of its text and of the part read {text}" if text == part else f"of its text {text}, of the part read {part}"
    return f'{read}SHA-256 of the document {alert["source_sha256"]}, {digests}.'


HEALTH = (
    ("Failed or limited sources:", "Sources that failed or gave too little:"),
    ("pending evaluations:", "documents waiting for an assessment:"),
    ("manual review required:", "documents waiting for a person:"),
    ("deferred document checks:", "checks put off to the next sweep:"),
    ("pending notifications:", "messages not sent yet:"),
    ("Passages-only documents:", "Documents read in passages only:"),
    ("evaluated documents without passage counts:", "older assessments that did not count passages:"),
    ("Not evaluated by reason:", "Not assessed, by reason:"),
    ("model assessment unsuccessful:", "the AI model gave no answer that could be used:"),
    ("no AI keyword match:", "no word about AI found:"),
    ("insufficient source text:", "too little text:"),
    ("source response exceeds byte limit:", "the document was too large:"),
    ("Passage counts cover recorded selections in the retained queue, including unassessed selections.",
     "The passages are counted over all documents that the board still keeps, assessed or not."),
    ("For long documents, candidates are the opening and AI keyword windows; other omitted text is unassessed.",
     "Of a long document the opening and the parts around words about AI can be read; what is left out is unassessed."),
)


def health(text):
    """The report on the last sweep. Its numbers and its state are not touched."""
    for stored, plain in HEALTH:
        text = text.replace(stored, plain)
    return re.sub(r"(\d{4}-\d\d-\d\d)T(\d\d:\d\d):[\d.]+\+00:00", r"\1 \2 UTC", text)
