# Changelog

Dated, descriptive, newest first. Method changes and defects found, not every commit.

## 2026-12-25

- **A new page on the same data.** Many small repairs had left the old one crowded. Now one kind of row serves everything: the line
  says what is new, the details behind it how solid it is. News comes first, by day. Rules, models and the rest have a place and
  an address of their own (`#rules`, `#models`, `#more`), and the older addresses go on working. One search covers all of
  them. No fact and no caveat was dropped: a test holds the stored facts of every item against its line and its details.
- **One mark for the source,** a shape and a word, takes the place of up to seven coloured labels. Conflict, share price, owner and
  the label about the numbers moved into the details.
- **The details speak plain words.** "Claim relationship unresolved" reads "Not known: the board has no record of a link", and "no figure in
  2385 chars" reads "No number stands in the 2,385 characters of the article that were read". The stored phrases are unchanged.
- **A notice says when its office published it and when the board found it.** The page gave only the day of finding, so an
  EU notice of 2 December stood under 24 December as if it were new. The office's day comes from its own feed or from the
  address in the Federal Register. Where there is none, or two sources disagree, the page gives only the day of finding.
- **The board's own link and a firm's interest are two things.** "A model of this company helped to make this board" now stands on
  stories about Anthropic, OpenAI and Google alike. What a firm sells stands on every firm of class 5, not on some.
- **Three companies stand in the disclosure:** Anthropic, OpenAI and Google. A Google model read a draft of this page and
  named faults in it, which are mended.
- **A missing data file no longer hides its part.** The page says "not available today", and the evening's check names it.
- **A part that was not renewed for a day and a half says so** in the line of times.
- **Smaller faults mended.** Only http and https addresses become links. A search counts what it shows and says where else
  there are hits. "New models" says "new model listings". The foot counts the stories on the page, not the stored ones. A
  withdrawn assessment says so. An unsourced remark about an OpenAI share sale is out of the price line.
- The digest and audit views, the side tabs and the boxes for each topic are gone; every single topic is a choice under
  "More filters". The view left `build.py` for `board_page.py`, `board_words.py`, `board_page.css` and `board_page.js`.
- A wrong address below the board shows the main site's page for broken addresses.
- **The newest items as plain text.** `latest.txt` holds the news and new models of the last 14 days and the notices of
  the last 7, about 20 KB. The page is over a megabyte, so a program that reads only its start misses most of the news.
  `build.py` writes both in one run, and the daily publisher sends both.
- The page has a description, for search engines and AI assistants.
- **The four harness sites were looked up again.** Each entry now says how old the site's own data are. HarnessRank was listed
  as "results pending"; it shows results for four tools, which its raw page does not mention because a script adds them.

## 2026-12-23

The page claimed some things that it could not back. These are mended.

- **Too little text is no longer a finding.** A card said "No figures in this article" after 21
  characters of it had been read. Below 500 characters it now says that too little text was read,
  and the build refuses any other label. Of 630 stored labels of this kind, 89 rest on less.
  Links are called "not checked" where nobody could check them.
- **The figure labels use plain words,** and "nothing to compare them with" is grey, not red. One
  sentence above the news says that machines made these labels and no person checked them.
- **Epoch AI is a research institute on the cards too,** as in the board's own table, not a tool
  vendor. Its tier goes from 4 to 2, and its posts now stay on the feed for up to 120 days, not 90.
- **SemiAnalysis is an independent analyst in the address list too,** as in the board's own table,
  not a tool vendor. Its tier goes from 4 to 3. No card on today's page comes from it.
- **The green mark "track record: trusted" is gone.** It came from a private list that no reader can
  check, and it stood on 18 of 91 news cards. A caution keeps its mark, because it gives its reason.
- **The release list says listings, not models.** The newest row was headed "Frontier release".
- **Every rule record shows its date.** A changed document shows its newest record, with the
  earlier ones folded under it. Day headings on the news are dates, not "Today".
- **Prices:** failed indices are carried forward like shares, a bad second run no longer wipes the
  day's prices, and the colour of a price follows its sign when the page refreshes itself.
- **Names:** Meta, Snap and SEC count only as written, so "meta-analysis" names no company.
  A Facebook share button above an article no longer makes its card say "Mentions Meta".
- `refresh.sh` ends with an error when any stage failed. The README says that the revisit queue
  has taken in nothing since 31 July 2026.
- The page stores a colour theme only when a visitor chooses one.
- **The news comes first.** On a phone the first headline stood more than three screens down. It now
  starts near the bottom of the first screen. The filters fold under the search box, the dates and
  the AI disclosure under "About this page", and Method stands below the news. In a wide window the
  filters and "About this page" start open.
- **Sovereign Watch has buttons for priority and region.** It opens on priority 1 to 4
  and the documents not yet assessed, and says how many it shows. The full report on the last sweep
  folds under its time and state.
- The page opens in plainer words, each source tier says what it is, and the page links its code.
  Method says each limit once.

## 2026-12-22

GitHub's announcement of models for Copilot stands in a sentence of its own on the owner line of
GitHub and GitHub Pages, and on no other source of Microsoft. An unpublished draft listed it under
the deals of Microsoft, which did not make it. A test reads every recorded deal and fails when one
would be dropped, or when an announcement does not name its announcer. The line reads "Deal of" for
one deal and "Deals of" for more. The note above Latest says what the owner lines show and where the
owners come from. This entry and the two below it were released together.

The evening Sovereign Watch sweep ends with an error only when a person has something to do.
Coverage gaps that need nobody, such as a short outage of one source, still leave the sweep marked
incomplete.

## 2026-12-05

The owner line uses “parent”, including The Verge's documented PMX Global and Penske Media
Corporation relationship. Apple's Chosun English name and all three providers in GitHub's
Copilot announcement are now attributed explicitly. Shared deals retain both parties.
The plain-language note describes the existing publisher-owner grading rule. Claim tiers
are unchanged on the frozen comparison feed.

## 2026-12-02

Each card whose source has a recorded owner shows an owner line under the source: the owner of
an outlet, or a platform and its owner with the post's author apart, and the holder above an
owner where one is recorded. Deals follow under the name of the party that made them, owner or
holder. No claim tier value changes on the present feed. The owners reach the page in order:
`article_evidence.py` writes them into each evidence record, then `build.py` renders them from
there, so the page shows them only after both have run.

## 2026-11-05

Sovereign Watch reports passage totals on the run line and qualifies persistent capture and
assessment failures for labelled, periodically rechecked end states. Every empty feed keeps the
run incomplete. A single no-keyword response stays pending; retained evaluations survive it.
Abbreviation handling, reference specificity, short-element extraction and interrupted-run status
have additional guards. Domain filters use the sidebar topic data, empty results have a message,
and the conflict filter uses existing item, source and registry disclosures. The header uses the
shared Common ground logo in both themes. Offline checks do not establish live source behaviour
or classification accuracy.

## 2026-11-04

Sovereign Watch keeps the opening of a long document and ranks sentence windows by AI wording.
Records, cards and bulletins state passages read and left; failed assessments state zero read.
Coverage describes extracted text. The run line counts passages-only documents, documents with
passages left and older evaluations without passage counts. Not-evaluated end states have reasons,
counts and scheduled rechecks; pending work and limited sources still keep a run incomplete.
The document-check allowance is 120; the six model calls, nine-minute processing window and
reserved schedule are unchanged. Time-deferred model calls use no attempt, capture recovery restores
coverage, and settled rechecks rotate by age. The bulletin includes run health and escapes text
inside its table. These changes establish no classification accuracy or queue drain time.

## 2026-09-15

Sovereign Watch records source failures and incomplete coverage, watches the actual jurisdiction
pack filenames, and retains pending work across failed evaluations and storage interruptions.
Document versions use captured text rather than title-only identity. Source text capture, quoted
support, document status and AI relevance are required for new machine assessments. The EU feed
uses the working RSS endpoint. FTC access failures remain explicit.

The sweep and publisher share a writer lock. Stable alert IDs and a notification outbox support
recovery; notification delivery is at least once. The board displays sweep health, labels older
snippet assessments, and preserves two withdrawn assessments with reasons. These changes do not
establish legal accuracy or complete historical coverage.

## 2026-08-31

**The Harnesses surface now covers the independent public landscape.** Four sources, N = 4, stay
separate by question: OpenLabor for attributed OpenRouter usage, HarnessMatch for source-separated
usage and documented capabilities, Best of Agent Harnesses for curated discovery, and HarnessRank
for a controlled-comparison method. HarnessRank published no full result rows at the checked date.
The board calculates no composite rank. Qihoo360 Harness-Bench and Harbor appear as method
references, and the older PLAG IN comparison is now a compact, dated project note.

**The README now includes a non-coder AI setup prompt.** It permits explanation and non-writing
checks first. Network refreshes, local-model work, credentials, generated-page writes, deletion,
commits and publication remain explicit approval points.

⛔ WITHDRAWN 2026-08-31: the Harnesses surface no longer presents the PLAG IN client order as a
top-level comparison. **The public board now separates three surfaces at the top level.** News evidence and Sovereign
radar remain. Harnesses adds a source-bound client-compatibility order. The right-rail `Radar`
label is now `Search & market`, which identifies its actual inputs: Google Trends RSS, Google News
Search RSS and symmetrical market anomalies.

⛔ WITHDRAWN 2026-08-31: this five-client order remains only as a dated project note. **Harness
order is bounded to one compatibility question.** `harnesses.json` records five client
rows, N = 5, from the public PLAG IN verification boundary at a full Git identity. Equal recorded
statuses share a competition rank. No installed client completed a verified end-to-end integration
in the cited evidence. The order does not claim model quality, client quality, performance or
safety. `board_checks.py` rejects missing source provenance, unsupported statuses and rank drift.

**The five source-tier levels now have an explicit Research Protocol contract.** The only permitted
field is `source_class_tier`, used as intake-routing metadata. It cannot operate as a truth score,
quality score, automatic exclusion, automatic acceptance or research priority. Claim relationship,
private reliability rating, evidence coverage, primary-link status and review status remain
separate axes.

**Hard-coded public state was removed.** The Sovereign tab count now comes from the validated alert
bank instead of the number 20. The executive strip omits a card when its input is absent instead
of inventing a release, paper or market fallback. The header now describes a scheduled daily
Sovereign pass rather than continuous 24-hour operation.

**The Primary sources rail now follows board evidence rather than a general feed.** It deduplicates
primary URLs extracted from current, successfully fetched article elements and retains the
originating article headline. The separate broad arXiv and Hugging Face fetch, and its generated
payload, were removed. The panel states that a link is checkable but does not by itself establish
support for the article headline.

**Sovereign Watch has one scheduled implementation.** Local jurisdiction-pack hashing moved into
`sovereign_watch.py`; local changes produce a local notification but no public alert, path or pack
content. The compatibility daemon and detached runner were removed. Runtime bulletins, the JSONL
event stream and the schedule log remain locally generated but are ignored by Git and excluded
from the daily publication allowlist.

**Thirty-one stale or misleading tracked paths were removed, N = 31.** These comprised the six
retired headline-reader files, two obsolete daemon files, two one-off benchmark runners, six held
benchmark outputs and reports, nine old bulletins, one bulletin generator, one cross-check script
that did not perform the filing comparison its description claimed, two runtime logs, and the
unrelated scholar fetch plus its generated payload. Git history remains the recovery path. The
stored 20-record Sovereign comparison had matched its
always-no baseline on 19 of 20 records, N = 20, with a margin of 0 records and positive recall of
0 accepted positives out of 1 comparator-positive record, N = 1 positive. It was not a calibrated
ranking source.

**The standalone integrity command is now a real gate.** `python3 board_checks.py` validates board
items, source classes, the Research Protocol contract, regulatory-alert provenance and the harness
registry. The unattended publisher runs it before the unit suite.

## 2026-08-14

**Model releases and primary sources moved to a right rail, level with the top of the feed.** The
page is now three columns: filters and the deflation register left, feed centre, reference right.
Both panels render open, so neither needs a click. Method stays collapsed in the centre column; it
is reference, not news. The collapsed panel at the foot now holds markets and reference material
only.

This is a correction to a stated position rather than a preference. The board's method note says
source class outranks coverage volume and that article-linked primaries are shown to be inspected.
A layout that buried the release list and the primary sources under 45 feed cards contradicted the
claim the page makes about itself.

**Two wrong arrangements were tried first and both are recorded so neither gets retried.** (a)
Folded into the collapsed panel below the entire feed: behind a click and past a full scroll, so
nobody reached them. (b) Stacked full-width above the feed cards: readable without a click, but it
pushed the first news card about 2,400px down, roughly two and a half screens on a 1080p display.
That is the same fault as (a) in the other direction. A rail is visible without a click, level with
the first card, and costs the feed no vertical space.

⛔ Do not move either panel back into the main column, in either direction.

**The release list in the rail shows 10 rows, not 16.** Sixteen was tall enough to push Primary
sources below the fold of the rail's own scroll, which re-buried the panel the change exists to
surface. The heading still states the true total.

**Defect found in the same pass, recorded because it cost a deploy.** The first version of this
layout change was made locally on 14 August and built into `index.html`, but never committed, so
the live board served the old order for a day while the working copy looked correct. A local build
is not a deploy.

**Defect found by looking at the rendered page, which the integrity checks cannot catch.** Of the
16 rows in Primary sources, the 8 arXiv papers all carry the same date, so the pull is taking a
slice rather than making a selection, and at least two are unrelated to anything the board covers.
Of the 8 datasets, `huggingface/documentation-images` is documentation images, `ayuo/hd_tmp` is a
temporary dump, and `Salesforce/wikitext` is dated 2024-01-04, with two more from 2025, in a panel
labelled recent. Five of eight cannot check any claim on this board. The panel is now the second
thing a reader sees, so its selection rule needs writing. **Not fixed in this pass; recorded as
open.** ⛔ WITHDRAWN 2026-08-31: the unrelated feed and payload were removed. The rail now contains
only deduplicated primary links extracted from current, successfully fetched article elements.

## 2026-08-11

**Source class is now separate from claim relationship.** Publisher class and its executable
source tier come only from `tier_map.json`. A numeric claim tier is withheld unless
`stake_map.json` resolves the publisher's relationship to the subject. The source rating now
matches only publisher name or hostname. This removed 2 false path matches from 14 previously
trusted feed items, leaving 12 trusted items out of 74, N=74.

**Topics and anchors now fail closed.** `topic_registry.json` holds scored topic rules,
exclusions and typed anchors. Article text can strengthen a topic but cannot create one without
headline or publisher-tag evidence. Repeated weak phrases are capped, an automatic portfolio
anchor requires unique headline evidence, and tied candidates abstain. The active feed now has
12 automatic anchors across 74 items, N=74. False matches for Silicon Valley as chips, remote
code execution as code automation and a watering can as water are regression tests.

**URL identity, label coverage and cached evidence are executable invariants.** Semantic query
parameters and distinct YouTube video IDs are retained while known tracking parameters are
removed. Machine labels cover every extracted span or remain unassessed. They carry both the
article-content hash and extracted-evidence hash, so an extraction-rule change invalidates a
label even when the cached article bytes have not changed.

**Page metadata no longer becomes quantitative evidence.** Publisher timestamps, video
durations, reading times, comment totals, DOI-only lines and bare Figure, Table or Algorithm
labels are excluded. In two measured passes, 39 of 439 candidate spans were removed as page or
document structure, N=439, leaving 400 exact spans. All 400 remain exact substrings of the
cached articles. One of 74 articles was not fetched, N=74, and stays unassessed.

**Local-model output is provenance, not review.** The current 74-item feed has 20 rule labels,
37 valid local-model labels and 17 unassessed labels, N=74. Gemma 4 12B returned valid
structured output for 6 of 6 single-item repair requests, N=6, in 9-60 seconds each and is now
the default local reader. This establishes speed and output compliance only, not label
accuracy. The 10 August role description was accurate for that change and is now superseded:
the OpenAI model implemented the source-class split, provenance hashes and anchor rules.

**The board layout now separates the primary reading path from audit detail.** Cards show
source class, evidence method, complete-span coverage, plural topics and typed anchors without
the repeated universal badge. Method detail and secondary evidence remain available in
collapsed sections. ArXiv, DOI and official links extracted from a verified article element
are labelled as article-linked primaries, not as proof that they support the headline.

## 2026-08-10

**Cross-lab assistance is now disclosed.** The first-exposure line, method panel, footer,
README and tier map name the distinct Anthropic and OpenAI roles. The OpenAI model assisted
with feed-pipeline code and deployment checks. It did not assign the refreshed item labels or
revise motive tiers. OpenAI is marked as a direct conflict because it is also a subject on the
board.

**Defect: generated cards contained whitespace-only lines.** Empty optional card fields left
indentation in `index.html`, which failed `git diff --check`. The renderer now strips trailing
whitespace from every generated line before writing the page.

## 2026-08-08

**Defect: modification and submission times were displayed as article dates.** The vendor
intake treated sitemap `<lastmod>` as a publication date. OpenAI marked three pages as
modified on 8 August even though the pages were published on 12 February, 5 March and
25 March. All three were consequently presented as current. The vendor intake now fetches
the publication date from each candidate page, caches it, and uses it for ranking, the
freshness cutoff and display. Sitemap modification times are used only to discover unseen
pages worth checking. The Hacker News intake now makes the same distinction: its `pubDate`
is the link's submission time, so the linked page's own publication date is used when the
page exposes one.

## 2026-08-07

**Defect: headlines printed their own HTML entities.** The board showed
`Jony Ive&#8217;s first OpenAI gadget` and `Announcing the &quot;AI Agent Standards
Initiative&quot;`. Publishers escape titles in the feed body, so an apostrophe arrives as
`&#8217;`; `build.py` then runs `html.escape` over every rendered field, turning that leading
`&` into `&amp;` and printing the entity verbatim. Escaping is right, escaping something
already escaped is the bug. Fixed at intake in `fetch_feeds.py` (`clean_title`, one
`html.unescape` on the RSS and Atom paths) rather than in `esc()`, because `esc()` touches
every string on the page and unescaping there would corrupt text meant to show an entity
literally. `fetch_vendor_news.py` had done this correctly since it was written, so only the
RSS path was wrong and the two intake paths now agree. 11 stored headlines were migrated
across `feed_items.json`, `archive.json` and `article_evidence.json`. ⛔ `article_spans.json`
and `article_text.json` were deliberately NOT touched: spans carry character offsets into the
cached article and must stay byte-exact. `extract_spans.py --verify` re-run after the
migration: 687 spans, 0 mismatched.

**Defect: the feed grid left dead space between tiles.** `.feedgrid` carried
`align-items:start`, and a CSS grid places items row by row, so whenever two cards in a row
differed in height the shorter one ended early and left a hole until the next row began. With
one column often carrying long "possible anchor" blocks and the other not, this was most of
the feed. Removed `align-items:start` (stretch is the default) and gave `.feedgrid .card`
`height:calc(100% - 16px)`. Row-major reading order is unchanged, newest first, left to
right; the whitespace moves inside the shorter card. Verified against before-and-after renders
at 1900px. ⛔ True masonry packing was considered and rejected: CSS columns pack with no gaps
at all but reorder the feed column-major, which changes what "first" means on a
recency-ordered board.

**`refresh.sh` was invisible in the README, so the pipeline looked like fourteen manual
commands.** It has existed and been maintained for weeks. The `## Run` section listed the raw
steps and never mentioned it, which is how a full run gets done by hand. `## Run` now leads
with `./refresh.sh` and keeps the step list for reading or re-running a single step. The list
was also missing `suggest_register_rows.py`, which the script has always run.

**`build.py --plain` sat as the last line of the run list, and both builds write the same
`index.html`.** Following the list literally publishes the motive-tier-OFF page. Moved into
its own block with a check command. The check is `grep -c motivebar index.html` == 1 for
plain, **not 0**: the `.motivebar` CSS rule is emitted either way and only the per-item divs
are dropped.

**`refresh.sh` gained a read-only pre-flight for origin divergence.** A CI job commits market
data to origin on its own schedule, so the local branch falls behind most days and the push
after a refresh is rejected. On 2026-08-06 a complete, correct run sat unpushed at `ahead 2,
behind 4` while the live board served the 4 August feed. The pre-flight fetches and prints the
ahead/behind counts, warning before the work rather than after. It does not merge: which side
wins for `data/market.json` is a judgement, not a step in a script.

## 2026-07-31

**Releases panel states what came out, not how well it is evidenced.** The headline was
"80 in the last 60 days: 53 open weights, an artefact you can download and hash, and 27
closed, known only because the party selling it says so." It is now the count and the
window. An API-only model is shipped: it serves traffic and people pay for it, and grading it
as a lesser release answered an auditability question the panel was not asking. Whether the
weights are published stays on each row as a plain attribute in a neutral colour, reading
"API only" rather than "closed".

**The open against API-only split was never comparable.** OpenRouter is taken in full;
Hugging Face is a hand-written list of labs capped at five repositories each, four of which
sat on the cap. OpenRouter rows dedupe to a base model, Hugging Face rows do not. The split
is no longer summarised as a ratio.

**Defect: two moving pointers were counted as releases.** `~x-ai/grok-latest` and
`~anthropic/claude-fable-latest` carry the date the alias was made, and each duplicated a
versioned row hours away (grok-latest 14:02 against grok-4.5 15:05 on 2026-07-08;
claude-fable-latest 18:32 against claude-fable-5 12:18 on 2026-06-09). Excluded by an alias
rule. Closed count 27 to 25.

**Trap recorded in the code, not just here:** `canonical_slug != id` looks like a second
alias test and empties the list. All 41 in-window OpenRouter rows have a dated canonical slug
behind an undated public id.

**Headline-only labelling closed.** `extract_spans.py` fetches each article and stores the
verbatim sentence around every figure with a character offset; `--verify` re-asserts each
span as an exact substring. `label_items.py` answers what the spans settle (tier 1) and asks
a local model only for the rest (tier 3). Every label carries `label_tier` and
`label_evidence`. First full run: 38 of 38 articles, 482 spans, all verified.

**RSS `<description>` falsified as a figure source.** Of 35 items carrying one, exactly 1
gained a figure its headline lacked. Kept only as a fallback when an article fetch fails.

**`claim_type` retired rather than fixed.** Two readers at full coverage over 38 items scored
kappa 0.52 on headlines and 0.56 given the article opening plus figure spans, and there is no
ground truth to score against. `article_evidence.py` replaces the judgement with countable
properties: attribution, primary links, figure sourcing, claim-relative motive tier.

**`resolve_entity.py`** replaces a model fill that fabricated "None", "Researchers", "AI
startups" and "x.com". Deterministic against `org_registry.json`, or blank.

**`robots.txt` was fetched with urllib's default agent**, which nist.gov blocks. On 401 or
403 the parser refuses every URL while holding zero rules, and it had silently excluded six
NIST articles, the tier-1 class the board was short of. Now fetched with the same agent as
the request. The fetch cache also reuses successes only, so a transient block cannot outlive
its fix.

**Docs realigned to the deployed board** (README and script docstrings): retired fields
marked as dead rather than described as live, the run order corrected to the full pipeline.

**Reader cross-check retired to `archive/`.** `autolabel.py`, `autolabel_crosscheck.py` and
the three runner scripts were built to read headlines, and two of the cross-check's three
fields no longer exist: `claim_type` is retired and the denominator now comes from quoted
spans, which is checkable rather than voted on. The chip is removed from `build.py` and the
stored disagreement is stripped from 19 items in `feed_items.json` and 38 in
`reviews_store.json`, so nothing renders a reading that nothing can regenerate. Provenance
travels on the label instead, as `label_tier` and `label_evidence`.

**`refresh.sh` was running the retired labeller and skipping the span ladder entirely.** It
listed 7 steps against a 12-step pipeline: no vendor newsrooms, no spans, no entity
resolution, no article evidence, no releases and no archive. Rewritten to the real order,
with the reason each step sits where it does.

**Registers extended.** Deflation register 14 rows to 16: OpenAI's "lost $38.5B in 2025"
(operating loss $20.9B; the headline carries a $41.55B non-cash charge from the nonprofit to
for-profit conversion) and Pangram's "1-in-10,000 false-positive rate". The second corrects a
skew in the register itself: 11 of the previous 14 rows deflated tier-4 press and creator
claims, while the board's thesis is that incentive concentrates at tier 5, the party selling
the thing. Resolution calendar 5 rows to 7: the ASML lithography controls expiring 10 November
and the PJM 2030/31 capacity auction in December.

**Research-context links: 6 of 76 to 32 of 76, and two mistakes made getting there.**
`publisher_tags` was never broken. `extract_spans.py` harvested it into `article_text.json`,
which is gitignored, and never copied it to `article_spans.json`. Anything living only in a
gitignored file is invisible to a clean clone. Backfilled from the local cache, no refetch.
Three topics the portfolio already covered were then wired: models to The Model Is a
Dependency, chips to the Barbell.

⛔ WITHDRAWN: the commit for that work says "anchored 38 of 76". The measured figure is 32.
The number was written before the script printed it.

Two errors worth keeping in view. A failed build was committed because `build.py` was piped
into `tail`, and a pipeline reports the exit status of its last command, so a raised exception
looked like success; `refresh.sh` now aborts on a failed build. And the `agents` topic was
anchored to the shopping-agent paper, which mapped an MIT robotics award to a retail-commerce
finding, because the topic keywords catch embodied AI. Anchor removed. Narrow the topic before
anchoring it, not the other way round.

**The market strip stamped one date over four vintages.** Brent read 27 July, the US indices
30 July, the Nikkei and 29 of 34 equities 31 July, and the footer said "indices close
2026-07-30" because it took the S&P's date and applied it to everything. A four-day-old oil
price was displaying under a date that was not its own, which is the vintage error this board
flags in other people's work. The label-to-value pairing was never wrong; the date was.

Now the freshest value sets the reference, each cell carries its own date, and a cell behind
the reference is marked in visible text. Eight cells currently carry one. The footer also says
what each percentage is measured over, since a gap in a source series makes the window longer
than a day. Rule written up in PIPELINE.md.

**Hormuz gauge updated, and it now records a call that did not hold.** It read "Brent crossed
$100 on 23 July, the tell is whether it holds above $100". It did not: $105.32 on 23 July,
$100.31 on 24 July, $91.82 by 27 July, from a low of $68.53 on 2 July. Roughly $37 up and $13
back inside four weeks. All figures from FRED DCOILBRENTEU, the same series the market strip
reads, so the gauge and the strip can no longer disagree. Goldman's above-$120 case required
Hormuz disruption to persist, which on this path it has not.

**Hyperscaler capex row extended rather than closed**, from late July to late October. The Q2
read confirmed acceleration, so the crack the row watches for has not fired and the question
is still open. Extending changes the row id, so the hand-written public copy was rewritten
under the new id rather than silently lost.

**The deflation register implied an attribution it did not have.** Measured over the 16
published rows, 13 had a claim side that read like a citation and was not one: "YouTube
AI-finance video [4]", "grid-doom framing [4]", "press/aggregator [4]". A reader could not
check that anyone said it, on a board that flags exactly that failure in others, and whose
own ResearchGate row calls it institutional-name laundering.

Fixed by changing what the column claims rather than by naming creators. The claim line now
reads "circulating via" and the panel states the rule: the register grades the number, not
the person, so a figure taken from video or press is described by genre and motive tier, and
the checkable weight sits on the corrected line. Naming individual channels would turn a
register of numbers into a list of people being corrected.

`make_registers.py` gains a publication gate on the corrected side, since that is now where
all the weight sits. It blocks a row with no corrected reading or no stated error, which is
deterministic, and warns where no institution is named anywhere in the row, which is not: a
correction can rest on reasoning a reader can follow or on a fact anyone can look up. Six
rows warn, of which two want a source added.

**`PIPELINE.md`** states which store owns what. The tracker owns judgements, the board owns
intake, and neither writes to the other. Direction two, the board nominating candidate rows,
is designed there and not built.

## 2026-07-30

**Machine labels never survived a fetch.** `carry_reviews.py` harvested only items with
`reviewed=true`, which no machine pass sets, so every fetch wiped the labelling. A four-reader
cross-check over 35 items was lost this way and the board shipped with an unreviewed
denominator on every card. Fixed with `label_source` provenance; a human label is never
overwritten by a machine one.

**Labelling batched.** One all-items call timed out at 900s. The prompt was about 1,010
tokens, but reasoning models emit roughly 400 discarded thinking tokens per headline. Output
was the limit, never context, so a larger context window makes it worse.

**Tier-1 feeds added** (Federal Register, FTC, SEC, CMA, Ofgem, NIST); the board had none
before. Staleness is per source type: 30 days for news, 120 for independent, 180 for primary.
A flat 30-day cutoff deletes the regulator feeds on day one.

**`archive.py`** keeps every item ever fetched plus a ranked, capped revisit queue. Measured
over the git history of `feed_items.json`, 121 unique URLs were captured across 18 days and
each fetch replaced the last. Intake is about 6.7 items a day, so an uncapped queue was never
sustainable. The `outcome` is not automated.

**`fetch_releases.py`** replaced a hand-written closed-model list built and deleted the same
hour: it already lagged the sites that automate it.

**`claim_type` default changed from "announced" to "unclassified"** before it was retired. The
old default asserted a judgement nobody had made.

## 2026-07-25

Market strip and per-item chips (`fetch_market.py`, FRED for indices, Finnhub for equities).
Three chip states kept distinct: a ticker, "no listed security", and "listed, not covered
here". Collapsing them would misreport the gap. The free tier serves US and OTC ADR listings
only, so the reachable China names are platform and cloud companies rather than the domestic
chipmakers; presenting them as "China AI" would be a denominator error of the kind this board
flags in others.

Private-to-public boundary for the AI Watch registers: only rows marked for publication are
read, and the private columns are sliced away at read time rather than filtered later.

## 2026-07-13

Article-level human review pass over 30 of 36 items. Gov-conflict panel added.
`carry_reviews.py` persists reviews by URL so a refresh only leaves genuinely new items
unreviewed.

## 2026-07-12

First deploy. Live feed, contestable `tier_map.json`, research-context links generalised beyond code,
`--plain` build flag, scholarship section. Tier scale reconciled to the canonical direction:
1 = least incentive to shade the claim, 5 = the party selling the thing.

## Local runtime repair, 2026-09-19

Structured model responses, explicit non-thinking execution, bounded context and output, separate transport errors, remaining-pass timeout and a manual-review count. Historical alert and state records are preserved. The correction does not claim a cleared queue, reachable blocked sources or independently validated classifications.
