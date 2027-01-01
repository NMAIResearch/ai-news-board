# AI News Board: full reference

Full descriptions, label table, neutrality rules and complete limit list summarised in [README.md](../README.md).

## What each item shows

A line says what is new, and the details behind it say how solid it is. The top of the page says when news, rules and models were last looked at. One search covers all four places:

- **News.** The line has the headline, the kind of source and the company the story is about, and one warning at most: a caution about the source's track record, an outlet that reports on its own owner, or a share, a multiple or a sum in the headline that the article compares with nothing. The details say what the label about the numbers rests on, who owns the source, where the article links to and what the company sells.
- **Rules**, the Sovereign Watch: notices of public bodies, with a priority from 1, a duty about AI that binds now, to 5, outside the subject.
- **Models** that reached OpenRouter or Hugging Face in the last 60 days, with open weights or as "API only".
- **More:** market prices, sound and film models, new AI papers (arXiv), documents the news links to, search signals, sources on AI coding tools, worked examples, a calendar of dates to check (also as `AI_OUTLOOK.ics`) and a dated archive.

## Labels and neutrality

### Who sets the labels, and on how much text

| What you see | Who sets it | How far it goes |
|---|---|---|
| The kind of source, class 1 to 5 | The web address, by a list in `fetch_feeds.py` and by [`tier_map.json`](../tier_map.json) | Who speaks and what they gain, not whether they are right. It never accepts, rejects or ranks a claim. |
| The company a story is about | Fixed rules: headline, product name, the publisher's tags and site | Often blank, because many stories have no single subject. |
| Whether the numbers are compared with anything | Fixed rules where they settle it, or else a local AI model, Google's `gemma4:12b`, which reads every sentence with a number in it | No person has checked it, unless the details say "human checked". The sentences are quoted word for word, never summarised. |
| The owner of the source, and the owner's deals with AI companies | A list kept by hand, [`stake_map.json`](../stake_map.json) | A story about the owner of its own publisher counts as the owner's claim, class 5. The deals change no class. |
| A caution about the track record | A private list of sources, which no reader can check | Only cautions are shown, each with its reason. |
| Related research | Fixed rules, by [`topic_registry.json`](../topic_registry.json) | Always NMAI Research's own work, and only when one topic fits best. |
| Priority, summary and duty of a notice | A local AI model, Alibaba's `qwen3.8` | A machine's guess, not a legal finding. |

Class 1 is an official record, 2 research, 3 press, analysts, aggregators and sites not classified yet, 4 a seller of tools or data, 5 a company on its own topic or a press office. Anybody can dispute a class; the page says how. A label about numbers is made again when the text it rests on changes.

### Neutrality

The feeds are mixed by kind of source on purpose: press, company newsrooms, research institutes, press offices and public bodies. No list of personal interests decides what appears. This does:

- **The choice of feeds,** which is editorial: `FEEDS` in `fetch_feeds.py` (AI trade press, cybersecurity press screened by AI headline keywords, Hacker News at 150 or more points, research institutes, analysts, vendor blogs and public bodies) and `SITEMAPS` in `fetch_vendor_news.py`.
- **Age:** news, company posts and press offices 30 days, analysts and sellers of tools 90, research 120, official records 180.
- **Number:** at most nine items of a feed at a time, three of a company's newsroom. Headlines that name an event, such as a takeover, a lawsuit or an outage, go first. What leaves the page stays in `archive.json`.
- **Subject:** feeds that are not only about AI are screened by a fixed headline keyword list (`AI_TERMS` in `fetch_feeds.py`).
- **Track record:** the private list can also block a source, which then does not appear.

## More limits

**News**

- Whether the labels about numbers are right has not been measured, nor how well the sentences with numbers are picked out. The model's answers were tested for form and speed only, on six requests. In long documents many numbers are law citations or rows of a benchmark, not claims. A sentence that stands in more than one article is left out.
- When fewer than 500 characters of an article could be read, the board says nothing about its numbers or links. A longer preview in front of a paywall still counts as read.
- An article that cannot be fetched, or whose sentences with numbers are too long for the model, stays "not assessed", with the reason.
- A story found through Hacker News (150 or more points) with no page or URL path date is dropped when a trailing (YYYY) headline year is past the age cutoff or when the target site returns HTTP 403; otherwise it shows the day it was posted on Hacker News.
- The list of owners has gaps, an owner can be an indirect one, and the author of a post on a platform is "not recorded". Ten addresses were checked against a filing or the party's own page on 1 December 2026; the others come from an older record.
- A claim gets a class of its own only where a company writes about itself or an outlet about its owner. Shareholdings are not recorded yet.
- A link in an article does not show that the paper or record behind it supports the headline, and a missing link proves nothing. Where a page does not mark which part is the article, its links are "not checked".

**Rules and notices**

- One sweep a day reads eight feeds. United States: the Federal Register (documents that mention AI, and presidential documents), NIST, the SEC and the FTC. European Union: the Commission's digital strategy site. United Kingdom: the CMA (competition) and Ofgem (energy). No other office is watched. The Federal Register goes back 30 days, five pages at most; the other six feeds are filtered by words about AI in title or summary.
- The FTC's site refuses the board's requests; its last good answer came on 8 October 2026. So its notices are missing, and every sweep counts as incomplete. The page shows the state of the last sweep.
- Whether the priorities are right is not known. In the only comparison so far, on 20 records, the model then in use agreed with the reference 19 times, as often as an answer that always says no, and it missed the one positive. No person had checked the reference.
- The quote in a record does stand in the document. That does not make the reading of the law right.
- Long documents are read in passages, cut by a simple rule: the opening and the parts around words about AI. What was left out, or got lost when the page became plain text, is unassessed. The record says how many passages were left.
- A document that cannot be read or judged in three sweeps is set aside as "not evaluated", with the reason, and tried again every seventh sweep. So a "complete" sweep does not mean that every document was judged.
- Some old records saw only a snippet, and are marked. Others do not say how they were judged, and count as not assessed. Withdrawn assessments stay, with the reason.
- "Found" is the day the board found a notice. The office's own day stands beside it only where the office gives one.

**Models, prices and the rest**

- A row in the list of models is a listing: one model can appear more than once, for example as a smaller or repackaged copy for other hardware. Its date is the day of the listing or of the repository, which can lie before or after the release.
- OpenRouter is taken in full, Hugging Face as five repositories each from a fixed list of labs. So the totals of "open weights" and "API only" cannot be compared; neither is a grade. A model that was announced but never released cannot appear. Benchmark scores are left out by choice.
- Prices cover shares listed in the US, and some traded there over the counter (OTC), which change hands rarely and can lag. SMIC, Hua Hong, Cambricon, Samsung and SK Hynix are "listed, but not covered here". Indices run a trading day behind, and none is from the euro area. The board never says that a story moved a price.
- Search and price signals are leads, not evidence. The four sources on AI coding tools are not ranked, and three of them are not renewed regularly.
- The calendar is kept by hand and can be behind, so check the linked source before you rely on a date. `AI_OUTLOOK.ics` holds published dates only, without alarms, and does not renew itself.
- The dated archive is kept by hand too. Passed dates stay in it, and nobody has checked since whether its entries still hold. Its corrected figures are picked by hand from a private working table, mostly claims from press and video, and some name no source for the correction.
- Whether an announced thing was delivered is still an open question here: the list for asking again has taken in nothing since 31 July 2026, and no outcome is recorded.
- Without scripts the page shows everything, but has no search and no filters. The page was tried in Chromium, not in Firefox or Safari, on a real phone or with a screen reader.

## Pipeline steps

The 16-step `refresh.sh` list and `sovereign_watch.py` limits stand in [README.md](../README.md#for-the-maintainer) (tested directly against `refresh.sh` and `sovereign_watch.py`).
