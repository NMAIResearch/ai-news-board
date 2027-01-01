# Changelog

What somebody who reads the board or runs a copy of it would notice, newest first.

## 2027-01-01

- Two cybersecurity press feeds joined `fetch_feeds.py`: BleepingComputer and Krebs on Security, both classified as trade press (class 3) and screened by the `AI_TERMS` headline keyword list.
- The Hacker News feed threshold in `fetch_feeds.py` rose from 50 to 150 points, and `fetch_feeds.py` now matches source domains strictly by parsed hostname and trims whitespace when selecting Atom entry links and dates.
- A panel of new AI papers from arXiv (up to eight newest submissions in `cs.AI` or `cs.LG`, including cross-lists, by submission date, with no model) stands beside the news and under More.
- Links from Hacker News with no page or URL path date are dropped when a trailing (YYYY) headline year is past the age cutoff or when the target site returns HTTP 403.
- The README now starts with a Summary and links to `docs/DETAILS.md` for full item details, label rules, neutrality notes and the complete limits list.

## 2026-12-29

- `sovereign_watch.py --sweep` ends with an error as soon as no source gives an answer. Before, it did so only
  after more than three days.

## 2026-12-25

- A new page. Every story, notice and model is one line with its details behind it, in four places
  (`#news`, `#rules`, `#models`, `#more`) with one search over all. The older addresses still work; the digest
  and audit views are gone.
- A notice shows the day its office published it, where the office gives one, beside the day it was found.
- `latest.txt` holds the newest items as plain text.
- The page names Google beside Anthropic and OpenAI among the companies whose models helped to make it.
- A part whose data are missing says "not available today".
- How to run, publish and change a copy stands in `PIPELINE.md`. The build needs Python 3.12 or newer, which
  the README did not say before.

## 2026-12-23

- Below 500 characters of article text the board no longer says anything about numbers or links.
- Epoch AI counts as research (class 2, before 4), SemiAnalysis as an analyst (class 3, before 4).
- The mark "track record: trusted" is gone, because no reader could check it. A caution stays.
- Notices can be picked by priority and region. A changed document shows its newest record first.
- The page stores nothing in the browser but a colour theme, and that only when a visitor chooses one.
- `refresh.sh` ends with an error when any step has failed.

## 2026-12-22

- A story shows who owns its source and which deals the owner has with AI companies, where that is recorded.
- `sovereign_watch.py --sweep` ends with an error only when a person has something to do.

## 2026-11-05

- A notice that cannot be read or judged in three sweeps is marked "not evaluated", with the reason.

## 2026-11-04

- The record of a long document says how many passages were read and how many were left.

## 2026-09-15

- The Sovereign Watch judges the text of a document, no longer only a snippet. Older assessments are marked,
  and two were withdrawn. The page shows whether the last sweep covered everything.

## 2026-08-31

- Four outside sources on AI coding tools take the place of the board's own order of five.
- The list of documents holds only what the day's articles link to, no longer a general feed of papers.
- The page says that the sweep runs once a day. Before, it spoke of 24 hours.
- `python3 board_checks.py` checks all data and stops a wrong board.

## 2026-08-11

- A claim gets a class of its own only where the link between publisher and subject is recorded.
- The labels come from `gemma4:12b`. `QWEN_MODEL` and `QWEN_CTX` still work as names of the settings.

## 2026-08-10

- The board says that models of Anthropic and OpenAI helped to make it, and that both are subjects on it.

## 2026-08-08

- Company posts and links from Hacker News carry the day of publication. Before, some showed the day of a later
  change or of the link, so three older OpenAI posts looked new.

## 2026-07-31

- The labels about numbers rest on the sentences of the article, no longer on the headline.
- The label "claim type" is gone: two readers agreed on it too seldom. Since then the list of announcements to
  look at again has taken in nothing new.
- Every price shows its own date. Before, one date stood over prices of several days.
- Names that only point to the latest model no longer count as releases.
- The register of corrected figures says where a figure circulates, not who said it.

## 2026-07-30

- Feeds of public bodies joined, with an age limit for each kind of source. New models have a list, and an
  archive keeps every item.

## 2026-07-25

- Prices as context for a story, and the registers of dated questions and corrected figures.

## 2026-07-12

- First version.
