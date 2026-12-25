# AI News Board

A public page with some of the day's AI news. For each story it shows what kind of source it
comes from, who owns that source, if known, and whether its numbers are compared with
anything. It also lists new AI rules and notices from public bodies in the United States, the
United Kingdom and the European Union. It is for anyone who wants to check AI news before
repeating it. It does not say what is true.

Live: https://nmairesearch.github.io/ai-news-board/
Method changes and defects found, dated: [CHANGELOG.md](CHANGELOG.md)

Figures are quoted word for word from the article, with their position recorded. Every machine
label states its method, how much it covered, a content hash and a schema version, and no person
has checked it unless its details say so.

AI disclosure: AI models assisted with parts of this project. Machine and human evidence
methods are identified separately. The models and their conflicts are named below.

## Look at it or try it

The live page needs no installation. For a copy of your own, with the data of its last update:

    git clone https://github.com/NMAIResearch/ai-news-board
    cd ai-news-board
    python3 board_checks.py       # the data checks the page is built on

Then open `index.html` in a browser. You need Python 3 and nothing else. A few tests also use
Node.js and are skipped without it. There is a
[prompt for an AI coding agent](#not-a-coder-ask-an-ai-coding-agent-to-set-it-up) too.

`latest.txt` holds the newest items as plain text, about 20 KB, for readers without scripts, for programs and for AI
assistants. `build.py` writes it together with the page.

## For the maintainer

### Deploy, start to finish

Four commands, in this order.

    git pull --rebase origin main    # 1. take CI's market commits FIRST
    ./refresh.sh                     # 2. fetch, label, build
    python3 board_checks.py && git add -A && git commit   # 3. the check stops a broken board
    git push origin main             # 4. live in about a minute

Warning: **Step 1 comes first, always.** A CI job pushes market data to origin twice a day. Refreshing
before pulling is what strands a good run: the data is right locally and never reaches the board.

**If step 2 ends with an error**, nothing is committed. Only a failed build stops the script at
once, and `index.html` then stays as it was. After any other failed stage the script goes on, builds
the page, names the failed stages at the end and ends with an error. Do not publish such a page:
fix the stage and run step 2 again.

**If step 1 conflicts on `data/market.json`**, you pulled after refreshing. Take your side and let
step 2 rewrite it, rather than reasoning about which side is which:

    git checkout --theirs data/market.json data/market_history.json
    git add data/market.json data/market_history.json
    git rebase --continue

Warning: During a rebase `--theirs` means **your** commit and `--ours` means the upstream. The labels
read backwards. That is why the line above is written out rather than left to judgement.

Warning: **Never `git push --force`.** It deletes CI's market commits.

**Check it went live:**

    curl -s https://nmairesearch.github.io/ai-news-board/ | grep -oE 'Page built [^<]*'

The line ends in the date and time the live page was built.

### Daily fail-closed publication

`daily_publish.py` is the unattended route. A timer runs it in the evening, after the Sovereign
Watch sweep. It publishes broad intake and machine labels as visibly unreviewed
records. Sovereign Watch stores source queue order separately from evaluated substantive
priority. A failed or malformed evaluation is stored as unassessed and cannot inherit P1 or P2
from its source. The route does not publish a human judgement, write to the private tracker, set
`reviewed = true`, merge branches, rebase, force-push or bypass a hook.

Before any commit it requires local `main` to equal its upstream, permits only generated
board paths, parses every changed JSON or JSONL file, rejects machine-labelled records that
claim human review, rejects regulatory priorities without schema-versioned evaluation
provenance, runs the unit suite and runs both unstaged and staged diff checks. It
stops if any refresh stage reports failure. After a normal push it compares the live Pages
bytes with the committed `index.html`.

A dirty tree is a fail-closed condition. A failed run leaves its evidence in the systemd journal
and requires the tree or upstream divergence to be resolved before publication can resume.
Runtime bulletins, the event stream and the schedule log are local operational evidence. They are
ignored by Git and are not published as board content.

### Sovereign Watch provenance states

One sweep by hand:

    SURVEILLANCE_LOCAL_PACKS=off python3 sovereign_watch.py --sweep

It needs the network and Ollama with `qwen3.8:latest`, or another model named in
`SURVEILLANCE_MODEL`. That is not the model that reads the news figures. The rule packs that the
sweep also watches are private and not in this repository. `SURVEILLANCE_LOCAL_PACKS=off` says that
you do not have them; the sweep then counts them as not checked and stays incomplete. Without that
setting a missing pack folder is an error.

The September intake repair records per-source fetch and parse status. An unavailable feed,
malformed response, capped pagination, pending assessment or undelivered duty notification makes
the sweep incomplete. The command ends with an error only when a person has something to do, for
example when a source has been silent for more than three days, the local model is out of reach,
documents were set aside unread or wait for a person's reading, or a notice could not be shown. It
prints each one. The board shows the last recorded sweep state; a timer
alone is not evidence of coverage. An unavailable FTC feed is explicitly labelled limited.
It still makes the sweep incomplete; a later valid feed with entries can restore source health.

RSS and Atom intake examines every returned entry. Federal Register pagination covers a declared
30-day window, capped at five pages; reaching that cap is incomplete coverage. The persisted queue
survives feed rollover and failed evaluations. Each pass applies the document-check limit below and attempts
at most six model evaluations within a nine-minute document-processing budget. The source-fetch
stage has its own request timeouts. This is bounded monitoring, not a complete historical archive.

Assessments use captured document text. Raw captures and extracted text stay in the ignored local
`data/sovereign_sources/` cache; public records carry source hashes, an evidence quote, document
status and AI relevance. Long documents use passages only within the unchanged model input
budget. The opening is kept first, followed by sentence windows ranked by the strength of AI
wording. Explicit AI phrases rank above everyday words such as compute or transparency.
The passage vocabulary includes US spellings and plurals; the feed filter is unchanged.
The model receives those windows in document order. Version 4 records carry zero-based,
end-exclusive character ranges into the extracted text, passages read and left as counts,
and the selected-text hash. The board and bulletins show those counts and the raw document
hash; omitted text is unassessed. A failed assessment reports zero passages read and its reason.
The label "extracted text" describes the extractor's output, which may omit parts of a page.
Quote presence is
a mechanical support check and does not establish the legal interpretation. Older assessments
are labelled as historical snippet assessments. Withdrawn assessments retain their original fields
and reason; their actionable trigger and priority are suppressed.

Retry order counts failed captures as processing attempts, separately from model attempts.
A deferred evaluation uses no attempt. New or unreached documents with the same attempt count
can precede it on the next run, because a deferral records its check time. Settled documents rotate by their last check time. Records remain queued after
leaving a feed. A pass allows up to 120 document checks and six model calls within the nine-minute
document-processing window. Deferred checks still make a pass incomplete even when every stored
document has an earlier assessment. No queue drain time is promised.

Documents that cannot be assessed can reach a labelled "not evaluated" end state after three
separate runs with a healthy, non-empty feed. The same capture failure must recur, or assessment
must remain unsuccessful on the same extracted text. Reasons include HTTP errors, response size
or encoding limits, challenge or missing pages, insufficient text, other capture failures, no AI
keyword match, an opening or metadata that cannot fit the input budget, and unsuccessful model
assessments. A new failure or an unhealthy feed cannot earn an end state. Several page refusals
with a healthy feed are counted as document failures. An empty feed from any source is unhealthy,
even if the source might legitimately have no entries; it neither restores health nor retires
queued records. A non-empty feed with no matching current entries can still be healthy.

End states are checked again every seventh run, within the document-check allowance, including
after leaving a feed. Capture recovery clears a capture-failure state. Changed text starts a new
assessment qualification; a valid assessment clears it. A model failure recheck retries at most
one model call for that document, subject to the unchanged run limits, rather than a call on every
run. If a due check or evaluation cannot fit, the run stays incomplete. Earlier evaluated alerts
remain retained, and one wrong no-keyword response cannot settle a document. Old end states without
the new failure history reopen for verification. Unchanged failed alerts keep their timestamps.
These records are never counted as evaluated. The page and bulletin list them by reason and count
beside the run status. They alone do not prevent a complete run; unhealthy sources, pending
evaluations, deferred checks and notifications still do.

The run line gives passages read and left across recorded selections in the retained queue,
including known unread passages on unassessed records. These are inventory counts, not model work
performed during that run. Long-document passage counts cover the opening and AI keyword windows;
text outside those windows remains unassessed even when no candidate passages are left. Passage
boundaries retain common abbreviations but remain a heuristic, not a guarantee of complete sentences.
Older evaluated records without passage counts are counted separately. The "Captured source"
link identifies the capture URL, which may differ from the landing page. To reproduce the
selected-text hash, slice the extracted Unicode text at the stated ranges, join the slices with
the exact separator `\n[... omitted source text ...]\n`, encode as UTF-8, then take SHA-256.

The local watcher hashes the actual `clause_map.csv` and `source_register.csv` pack files. Local
pack watching detects local edits; it does not itself poll every jurisdiction's legislation.

Alerts are saved before the processing checkpoint. Stable version IDs make interrupted writes
retryable without duplicate alert rows. A persisted notification outbox retries failed delivery.
Delivery is at least once: a crash after notification delivery but before its receipt is saved may
repeat that notification. The sweep and daily publisher share one writer lock. Full quality
benchmarking and live model validation remain separate from these engineering checks.

Schema-versioned Sovereign Watch records keep these fields separate:

- `source_queue_priority`: processing order only. It is not a legal or substantive finding.
- `substantive_priority`: P1 to P5 only when a complete evaluation provenance chain exists.
- `evaluation_method` and `model`: how the evaluation was produced and which model ran.
- `reviewed`: the human review state. Automated paths set it only to `false`.
- `legacy_raw_priority`: the retained historical value where evaluation provenance was absent.

Legacy records with no stored method say so in their details ("Nobody: unassessed. It is an old record"). Their raw
priority remains visible but does not control the priority in the line, bulletin treatment or notification
eligibility. A missing historical `reviewed` field is labelled as not recorded rather than being
converted to a human decision. Notifications require an evaluated local-model P1 or P2, an
explicit model identity and the duty-shift predicate.

The retired 20-record model comparison is historical calibration evidence, not an independent
legal standard. Qwen agreement was 19 of 20, N = 20. The always-no baseline was also 19 of 20,
N = 20, and positive recall was 0 accepted positives out of 1 comparator-positive record,
N = 1 positive. The result files, recoverable from Git history, contain model outputs but no
independently reviewed gold labels.

### The pre-commit hook

The installed `.git/hooks/pre-commit` runs for staged changes to `feed_items.json`,
`article_spans.json`, `article_evidence.json`, `archive.json` or `index.html`. It rejects
editor lock files in that change set, calls `validate_board()` on working-tree data, and
checks whether `index.html` is older than `feed_items.json`. It does not read staged file
contents or run the full `board_checks.py` command.

Warning: **Git does not track hooks.** It protects this working copy only; a fresh clone has no gate.
Bypass with `git commit --no-verify` if you ever need to.

## Run

**One command does the whole thing.** Use this, not the list below:

    ./refresh.sh                  # every step in order, then builds index.html
    ./refresh.sh --no-label       # same, deterministic labels only (fast)

It runs the complete intake, evidence, archive, signal and build sequence in the required order.
If Ollama is unavailable, it runs the
deterministic label rules and leaves unresolved items unassessed. It skips the market pull if
`~/.config/nmai/keys.env` is absent, and
**aborts rather than leaving a stale `index.html`** if the build raises. It never runs
`--plain`, never commits and never pushes.

The shelf "Documents the news links to" under More is generated from primary links extracted from current article
elements in `article_evidence.json`. It does not run a separate general paper or dataset search.
Each row retains the originating article headline, and the shelf states that link presence alone
does not establish support for that headline.

The step list below is what `refresh.sh` runs, and a test compares the two. Keep it for reading a
single step in isolation or for re-running one after a failure. Warning: Running these by hand is
how you end up publishing a `--plain` page or skipping a step.

    python3 fetch_feeds.py        # pull BROAD AI news into feed_items.json (neutral intake)
    python3 fetch_vendor_news.py  # append vendor newsroom posts that publish no RSS
    python3 carry_reviews.py      # re-apply prior labels by URL; only NEW items stay unreviewed
    python3 apply_ratings.py      # layer local source trust ratings (optional, see RATINGS_PATH)
    python3 extract_spans.py      # fetch each article, store verbatim figure-spans + offsets
    python3 label_items.py        # denominator from spans where they settle it, model for the rest
    python3 carry_reviews.py      # persist current-schema labels by URL and content hash
    python3 resolve_entity.py     # decide who each claim is about, deterministically or blank
    python3 article_evidence.py   # per-article attribution, primary links, figure sourcing
    python3 fetch_releases.py     # models released in the last 60 days
    python3 archive.py            # permanent record + revisit queue
    python3 suggest_register_rows.py --write   # nominate candidate tracker rows, gitignored
    python3 fetch_market.py       # pull quotes into data/market.json (needs API keys)
    python3 trend_monitor.py --write   # search and market signals
    python3 build.py              # writes index.html and latest.txt. LAST STEP: see the --plain warning below

Optional check, after `extract_spans.py`:

    python3 extract_spans.py --verify   # every span is an exact substring of the stored article

All stdlib, no dependencies. Open `index.html` in any browser. A feed refresh costs nothing
but time; the only optional cost in the pipeline is the local model in `label_items.py`.

### Not a coder? Ask an AI coding agent to set it up

The live board needs no installation. To inspect or modify a local copy, install a coding agent
and give it the prompt below. The prompt keeps network refreshes, local-model work, credentials
and publication behind separate decisions.

```text
Clone https://github.com/NMAIResearch/ai-news-board into its own project directory and explain
the board to me in plain language. Run python3 board_checks.py and python3 -m unittest discover
-s tests before changing anything. The project uses the Python standard library and does not
need package installation; a few tests use Node.js and are skipped without it. Do not run ./refresh.sh, use Ollama, read or create API keys, rebuild
index.html, delete files, commit, push or publish until you have shown me what each action would
change and I approve that action. Never print a secret. If I only want to view the project, open
the live board instead of running its data pipeline.
```

### `--plain` is a toggle, not a pipeline step

    python3 build.py --plain      # same page, source-class tiering off

**`build.py` and `build.py --plain` write the same `index.html`.** There is one `OUT` path and
no separate plain file. This block used to sit as the last line of the run list above, which
reads as a step to run after `build.py`; doing that leaves the tier-OFF page published as the
board. Caught 2026-08-07 by falling into it.

Run one or the other. If you build `--plain` to look at it, **re-run plain `build.py` before
committing.** To check whether the current file is plain:

    grep -c 'body class="plainmode"' index.html    # 1 = plain, 0 = source-tiered

`--plain` removes the marks, the class filter, the key of the marks and the tier registry; the kind of a source stays as a
word. The other axes, including figure provenance, track record and research-context links, are unaffected.

### Manual publishing and upstream reconciliation

The board deploys from `origin/main`, and a CI job commits market-data refreshes to origin on
its own schedule. A local pipeline run therefore **diverges from origin most days**: local is
ahead on feed data, origin is ahead on market data. `git push` fails until the two are
reconciled, and the reconcile is a judgement (which side wins for `data/market.json`), not a
mechanical step.

The pattern that works, and the reason `bd4ef19` and `aadda8b` exist:

    git fetch origin && git status -sb     # read the ahead/behind counts first
    git merge origin/main                  # CI touches only data/, so this merges clean
    # then run the pipeline, so fetch_market.py rewrites data/market.json over the merge

Warning: Running the pipeline **before** merging is what strands a good refresh: the data is correct
locally and never reaches the board. On 2026-08-06 a full run sat unpushed at `ahead 2, behind
4` while the live board served the 4 August feed.

## Who sets the labels, and on how much text

Stated here and on the page itself, not only in a hover tooltip.

**Set from the domain, no model involved:** source type and source-class tier, using the
executable `source_types` registry in `tier_map.json`.

**Set deterministically:** the entity, by `resolve_entity.py` against `org_registry.json`,
resolved from the headline, a product name, the publisher's own JSON-LD tags, or the
publisher's site, in that order. Every result records which route reached it. Blank is a
valid and common outcome: a piece about a labour market or a lawsuit trend has no subject
organisation. An unresolved publisher relationship has no numeric claim tier.

**Set from article text:** `denominator_stated`. `extract_spans.py` fetches each article and
stores the verbatim sentence around every figure with a character offset into the stored text.
`--verify` re-asserts every span as an exact substring, so a label built on spans is auditable
without reading the article or trusting the script. `label_items.py` then answers what the
spans settle deterministically and asks a local model over Ollama only for the rest. The local
model receives every extracted figure sentence. Batches are packed by prompt size, not by a
fixed span count. An item above the prompt budget fails closed as unassessed rather than being
sampled. An article is also left unassessed when fewer than 500 characters of it were read. Most of
the stored texts that short were not the article itself, but a link box to another page, a video
page, a failed page or a home page. A longer paywall preview still counts as read. The number
stands in `MIN_ARTICLE_CHARS` in `board_checks.py`, and the build refuses a figure label below it.

The extractor prefers an `<article>` element over an outer `<main>`, trims known recommendation
and comment tails from legacy cache records, removes repeated renders of the same sentence, and
removes an exact figure sentence that appears under more than one article URL. Primary links are
eligible only when they were extracted from an article element. Main-page and document-level
link lists are withheld because they can contain recommendation or navigation links.

**Every machine denominator carries `evidence_method`, `evidence_coverage`, `label_evidence`,
`content_hash`, `evidence_hash` and `label_schema_version`.** The evidence hash covers the
article version and complete extracted span set, so an extraction-rule change invalidates a
label even when the cached article bytes are unchanged. A deterministic label and a local-model
label do not look identical.

The default local reader is `gemma4:12b` at a 32,768-token context. Override it with
`LABEL_MODEL` and `LABEL_CTX`. The older `QWEN_MODEL` and `QWEN_CTX` names remain accepted for
existing scripts. On 11 August 2026, Gemma 4 12B returned valid structured output for 6/6
single-item requests, N=6, in 9-60 seconds each. This measures output compliance and speed,
not label accuracy.

**No machine pass ever sets `reviewed = true`.** Machine provenance is visible in the details of each item, and a
machine label is never overwritten onto a human one.

### `claim_type` was retired, not fixed (2026-07-31)

It is no longer set or rendered. Two readers at full coverage over 38 items scored kappa 0.52
on headlines and 0.56 given the article opening plus the figure spans, so article context did
not rescue it, and there is no ground truth to score it against. A field that will not
stabilise is better deleted than caveated. `article_evidence.py` replaces the judgement with
four countable properties: who the article's claims are attributed to and how many of those
attributions are to a party to the claim, whether a piece describing a filing or a paper links
to one, how many extracted figures name a source in the same sentence, and a claim-relative
tier only where `stake_map.json` resolves the publisher relationship to the subject.

### The headline-only limit, and how it was closed

Until 2026-07-31 the labeller saw the headline and nothing else, about 27 tokens per item, so
"no denominator" meant only that the headline did not state one. Two rungs were measured
before the fix was built:

- **RSS `<description>` is not enough.** Of 35 items carrying one, exactly 1 gained a figure
  its headline lacked. It stays useful as a fallback when an article fetch fails.
- **Verbatim spans work.** Over 38 articles: 482 figure-spans, 46.6k characters, all 482
  verified as exact substrings.

Spans are quoted, never summarised. A span is checkable by exact substring; a paraphrase is
checkable by nothing.

### The reader cross-check was retired with the headline era

Several local models used to read the same headline and their disagreement was rendered as a
chip. Two of its three fields are now gone: `claim_type` is retired, and the denominator comes
from quoted spans, which is checkable rather than voted on. Provenance travels on the label
itself instead. The retired implementation was removed from the working tree and remains
recoverable from Git history.

## How the page is made

`build.py` reads and checks the data files. `board_page.py` turns them into HTML, `board_words.py` says the stored phrases in
plain words, and `board_page.css` and `board_page.js` are put into `index.html`, which stands alone. Standard library only.

One kind of row serves the whole page: a line says what is new, and the details behind it say how solid it is. There are four
places, each with an address of its own: `#news`, `#rules`, `#models` and `#more`. With the script one place shows at a time;
without it all four stand one below the other. The older addresses (`#method`, `#tab-radar`, `#tab-reference`,
`#tab-harnesses`, `#watch-...`) go on working.

One search and one set of filters cover all four places. The number beside a place counts what it shows for the search, and
a shelf with a hit opens. When the open place has nothing, one line says so and links the places that have something.

**A missing data file does not hide its part.** The part says "not available today" on the page, and `board_checks.py` prints
one line with every such part (`NOT AVAILABLE TODAY: ...`) for the evening's record. `SHELF_STORES` in `board_checks.py` holds
the list. A missing style or script stops the build, because no page can stand without them.

The stores keep their exact phrases. A phrase for which `board_words.py` has no plain words is shown as it is stored, so a
store that learns a new one loses nothing on the page.

`404.html` is a copy of the main site's page for broken addresses. GitHub shows it for every wrong address below
`/ai-news-board/`. When the main site changes its page, copy it again.

## What each item shows

In the line:

- **The mark of the source**, a shape and a word: official record, research, press, tool or data seller, company itself or
  press office. It stands for the source class, 1 to 5. The aggregate source mix is shown once under "How it works".
- **Source and entity**, or the companies the article mentions when no entity was resolved.
- **At most one further sign**, and only when it changes how to read the headline: a caution in the track record, an outlet that
  reports on its owner, or a share, a multiple or a sum in the headline when the article gives nothing to compare it with.

In the details:

- **denominator_stated**, Y / partial / N / n-a / unassessed, with method and complete-span
  coverage. The details say it in words, for example "The article gives nothing to compare its numbers with", and say who set
  the label. When a model gave no usable label they say why in one sentence: it failed, it answered with a label that does
  not exist, or it was not asked.
- **Citation chain**, whether the article links to another story on the board. The
  label is "cites", never "restates": absence of a link is not evidence that reporting is
  second-hand.
- **Owner, share price, topics** and who speaks, where there is a record.
- **Board's own link**: a model of this company helped to make the board (Anthropic, OpenAI, Google). The filter "With a
  disclosed conflict" means this and the conflicts recorded for a single source.
- **Interest of the subject**: what a firm of source class 5 sells, in the words of `tier_map.json`, for every such firm alike.
- **Research-context links**, typed as portfolio syntheses or article-linked primaries. Topics may be
  plural and require headline or publisher-tag evidence. Article spans can strengthen a topic
  but cannot create one alone. An automatic portfolio anchor also requires headline evidence
  and appears only when one topic clears its threshold without a tie. ArXiv, DOI and official
  links found in a verified article element are shown as links to inspect, not as automatic
  support for the headline.

## Model releases

Models that reached OpenRouter or the Hugging Face API in the last 60 days. The rows are listings:
one model can appear more than once, for example as a smaller or repackaged copy for other
hardware.

Each row says whether the weights are published. This is an attribute of the release, not a
grade. An API-only model is shipped, it is serving traffic and people are paying for it, it is
simply not downloadable. Whether it can be hashed and re-run later is an auditability question
and belongs in the companion Model Dependency work, not in a list of what came out.

**The open and API-only totals are not a ratio and are not presented as one.** OpenRouter is
taken in full; Hugging Face is a hand-written list of labs capped at five repositories each,
four of which sat on that cap on 2026-07-31. OpenRouter rows are deduped to a base model,
Hugging Face rows are not. Such a ratio would move with the org list rather than with the
world.

Warning: **The two dates differ in kind.** An OpenRouter date is a listing observed by a third party.
A Hugging Face `createdAt` is repo creation, which can sit either side of a public release.

Moving pointers such as `~x-ai/grok-latest` are excluded: their date is when the alias was
made, and each duplicates a versioned row already in the list. No benchmark scores, by choice;
that is a leaderboard, and a percentage with no stated denominator is the defect this board
flags elsewhere. A model announced but never shipped cannot appear in any release list,
including this one.

## Harness landscape

The Harness landscape under More points to four public sources, N = 4, and keeps their questions
separate:

- OpenLabor records attributed OpenRouter token, request and model-share activity.
- HarnessMatch separates eight public usage channels from documented capabilities and evidence.
- Best of Agent Harnesses is a curated discovery catalogue with machine-readable data.
- HarnessRank publishes a controlled same-model comparison with results for four tools, data of
  24 June 2026. A script puts them on the page, and the raw page still says that there are none.

Each entry says how old its source's own data are: three of the four are not renewed regularly.

`harnesses.json` does not copy a moving league table or calculate a winner. Usage, popularity,
documented capability and controlled task performance retain their own denominators and limits.
Qihoo360 Harness-Bench and Harbor are listed separately as method and implementation references,
not ranking authorities.

The old five-client PLAG IN compatibility order remains only as a compact, dated project note
pinned to its public evidence commit. It does not occupy the independent landscape and is not
presented as a quality ranking. The schema gate rejects missing source coverage, duplicate source
types, missing evidence boundaries, a board-authored rank and an unpinned PLAG IN project note.

## Search and market signals

The shelf "Search and market signals" under More combines three streams from `trend_monitor.py`: Google
Trends RSS search spikes for US and GB, Google News Search RSS clusters across the seven published
research topics, and symmetrical market anomalies from `data/market.json`. Search or price
movement is a lead for inspection, not evidence that a claim is true or that a news item caused a
market move.

## Archive and revisit queue

The board's lens is announced against delivered, but a feed can only ever show the
announcement. Measured over the git history of `feed_items.json`, 121 unique URLs were
captured across 18 days and each fetch replaced the last, so nothing could be asked again
later. `archive.py` keeps every item ever fetched. It was also meant to build a revisit
queue: a ranked list of items to look at again on a set date, to see whether the thing was
delivered. The list is capped, because far more comes in than one person can revisit.

**The queue has taken in nothing new since 31 July 2026.** It chooses items by `claim_type`, and
that field was retired on that day. The older items in it can still be listed with
`python3 archive.py --due`. No outcome has been recorded so far.

Capture is automated, and so are the due date, the ranking and the cap for those older items. The
`outcome` is not. Whether a
thing was delivered is the call, and a model must not make it.

## AI Watch registers

A dated resolution calendar and a set of live gauges, from `registers.json`. These are
extracted from a private working tracker by an external script that reads only rows marked for
publication and slices away the columns holding private material at read time. The generated
rows carry the date and the question; the reader-facing wording is written by hand and carried
forward by row id across regenerations, so a machine refresh cannot blow away human judgement.

## Market context

A shelf under More and a line in the fold of an item give the price context for an announced-against-delivered
claim. The board **states the move and the window, and stops**: it never says an item caused a
move, never ranks a company and never implies a trade. A tier-5 source can be right while the
stock falls. An entity that is privately held (OpenAI, Anthropic, xAI) gets an explicit **"Not on
a stock exchange"** rather than a blank, because the absence of a market check is itself a
finding under this board's method.

`ticker_map.json` is contestable in the same way as `tier_map.json`: a ticker is an observable
fact about a company, not a judgement about a claim.

Sources: **Finnhub** for equities (free tier, real-time quotes, no history) and **FRED** for
indices, because Finnhub's free tier refuses index data. **Twelve Data** is a fallback: if
Finnhub rate-limits or goes down, a symbol degrades to a second live quote rather than to
yesterday's number, and only a failure of *both* falls back to carrying the previous value
forward. It widens resilience, not coverage: its free tier is US and OTC only, and Hong Kong,
Shanghai and Seoul symbols return "available starting with the Pro or Venture plan". Indices
therefore run one trading day behind, which the strip says on its face. No euro-area index is
shown: FRED's only euro-area share-price series is monthly and about six months behind, so it
would print stale beside daily values.

**Coverage limit, disclosed rather than papered over.** The quote source serves US-listed and
OTC ADR securities only; native Hong Kong, Shanghai, Seoul and European symbols are refused.
So the reachable China names (Alibaba, Baidu, Tencent, Xiaomi, Kingsoft Cloud) are platform
and cloud companies, **not** the domestic chipmakers: SMIC, Hua Hong and Cambricon cannot be
shown, and neither can Samsung or SK Hynix. Reading the visible China names as coverage of
Chinese AI hardware would be a denominator error of the kind this board flags elsewhere.
Those entities therefore render **"Listed, but not covered here"**, a third state kept distinct
from "Not on a stock exchange", because one is a fact about the company and the other is a limit
of this data tier. OTC ADRs (Infineon, Schneider, Siemens, Tencent, Xiaomi) are thinly traded
and can lag their home listing, which is noted on each. Yahoo Finance and Stooq were both
tested on 2026-07-25 and are unusable: Yahoo returns 429 and blocks browser CORS, Stooq now
runs a JavaScript proof-of-work wall.

Refreshed by `.github/workflows/market.yml` (weekdays, twice) which writes **only**
`data/market.json`. The separate local daily publisher may publish unreviewed feed intake,
but only with machine provenance and review status visible. It cannot publish a human
judgement. The page renders real numbers at build time and works with JavaScript off; the
client-side refresh only keeps an open tab current, via a same-origin fetch of a static file,
so no API key reaches the browser.

## Neutrality (why the intake is broad, not watchlist-filtered)

The public board takes BROAD AI news (RSS). It does not run through any personal interest
watchlist: a topic watchlist is the right tool for private lead-hunting, but on a public page
it would bias which AI news appears. What it does reuse is a local source-ratings file, which
rates *who a source is* rather than the topic, so it is neutral. Source class and track record (from `sources.md`) remain
separate, so past accuracy is not confused with publisher type. An item shows only a caution, with its reason.
`watch_routine.py` is left untouched; `apply_ratings.py` is a separate read-only adapter over
`sources.md`.

Feeds are mixed by source type on purpose. Primary and regulatory sources (Federal Register,
FTC, SEC, CMA, Ofgem, NIST) sit alongside trade press and vendor newsrooms, because a board
that classifies sources and then carries only trade press does not span its own registry.
Staleness cutoffs are per source type: 30 days for news, 120 for independent
sources, 180 for primary ones. A flat 30-day cutoff deletes the regulator feeds on day one.

## Tier registries

Source tier classifies the publisher domain: 1 primary record, 2 research or academic source,
3 trade press, independent analyst, aggregator or unclassified publisher, 4 tool or data vendor,
and 5 vendor publication or press office. It is not a trust score. A separate claim tier is emitted only
when a recorded publisher or owner relationship to the subject resolves.

`stake_map.json` supplies the owner in the details of each item whose source has a recorded
owner. `publisher_owner` names the owner of an outlet or a self-published site. `platform_owner`
names a platform and its owner, with the post's author shown separately. The
`owner_holder` field supplies the recorded parent label. This can be an indirect relationship,
as the SpaceX prospectus states for X Corp. The Verge's about page identifies PMX Global, LLC
as a subsidiary of Penske Media Corporation. No former-owner deal is carried onto that line.

`owner_deals` keeps the claim IDs and public source addresses for the relationship or
announcement beside the recorded party. A shared deal appears once for each party. An
announcement of another organisation names it in `announced_by`, and its note must open with
that name and "announced", or it is not shown. It stands in a sentence of its own, before the
deals of the party it is recorded under. An entry with `platforms` is shown only for a source
on one of those platforms. The Copilot entry records GitHub's announcement of models from
Anthropic, Google and OpenAI, and shows on GitHub and GitHub Pages only. The Chosun line retains the
publisher's name and identifies The Chosun Daily as the English name used in Apple's list.

`owner_checked` marks records checked on 1 December 2026. The older records retain their
separate origin. Claim tiers read `publisher_owner` and `stakes`. Parent, platform-owner and deal data do not set a claim tier. When a story is about the recorded owner of its own publisher,
the board grades it as that owner's own claim. The note under "How it works" counts the news items that name an
owner, for each build. A feed with incoming stories and no owner lines shows a short zero-owner note.
A feed without incoming stories says so and omits the note.

`tier_map.json` records every tier with its basis, and every cell is contestable.

### Research Protocol intake contract

The Research Protocol may ingest `source_class_tier` as routing metadata only. It must read the
executable `source_types` registry, not the narrative entity examples. Source class cannot become
a truth score, quality score, automatic exclusion, automatic claim acceptance or research
priority. Claim relationship, private reliability rating, evidence coverage, primary-link status
and review status remain separate axes.

## What is decided by hand, and what is not

Automatable: the feed pull, source type and source tier from the URL, entity resolution against
a registry, the denominator where quoted spans settle it, topic candidates, unique automatic
anchor selection, archive capture and layout.

Not automatable, and not automated: whether an announcement was delivered, whether an item has
been reviewed, and which private register rows may be published.

## Honest ceilings

- `stake_map.json` needs curating. An unlisted publisher relationship has no numeric claim
  tier. Source class remains available as a separate field.
- The owners of the domains in `owner_checked` rest on a filing or a party's own page, read on
  1 December 2026. The other owners in `publisher_owner` come from the board's earlier registry
  and were not part of that check. The feed names no author for posts on a platform, so the
  owner line shows the author as "not recorded".
- Portfolio anchors cover only registered topics. Article-linked primaries widen the checkable
  source set, but the presence of a link does not establish support for the headline.
- Feed selection is editorial and disclosed. This is a curated digest, not a real-time
  firehose.
- Span precision is unmeasured. Long documents dominate the span counts, and in those the
  numbers are often legal citations or benchmark rows rather than claims.
- It surfaces the structural weakness of a claim; it does not adjudicate truth.

## Conflict of interest

An Anthropic model helped build the original method and tiers, and made the page of 25 December 2026 and its wording. An
OpenAI model implemented the current source-class split, label provenance, anchor rules, harness presentation and related
integrity gates. A Google model read a draft of the new page before it went live and named its faults; an Anthropic model
mended them. All three companies are subjects on the board, and Codex is covered by the named harness sources, so this
work is a direct conflict for each of them, and none of them is an independent check on its own company. All three remain
subjects under the same published registries. Independent analysis, not investment advice.

## Sovereign Watch execution and coverage

The local model request disables thinking, requests the assessment schema, limits output to 1,024 tokens and uses a 16,384-token context. A model call starts only when its 90-second timeout fits the remaining processing window. Otherwise the evaluation is deferred without using an attempt; new and unreached documents may precede it next time. Over-budget documents use the opening and ranked sentence windows, with passages read and left stated on each assessment. If the opening cannot fit or the metadata uses the budget, the document remains unassessed and can earn the labelled end state described above. Transport errors, output limits and schema errors retain their assessment details; repeated unsuccessful assessments share an end-state reason.

A pass remains incomplete when a source is unavailable, an evaluation is pending, a document check is deferred or a notification is pending. The labelled not-evaluated end states described above are listed by reason beside any complete status. The model-attempt cap remains six per pass. Fixing a timeout does not clear the existing queue or establish complete regulatory coverage. The status records identify manual-review work separately.

A bounded local smoke test reproduced the original 60-second timeout and obtained a schema-valid, source-quoted response with the revised settings in 23.5 seconds for one cached document. This establishes one observed integration result, not alert accuracy or independent acceptance. No classification-quality baseline was run for this correction. OpenAI GPT-6 assisted the repair.

## Watch calendar

The Watch calendar under More separates active questions from the retained dated archive, a shelf of its own. `watch_calendar.json` is the manually maintained source of published schedules, editorial checkpoints, source links and recorded outcomes. A daily news build does not update the check date or resolve an event. Missing or invalid watch data stops both the integrity check and the build.

`python3 build.py` renders the page and deterministically regenerates `AI_OUTLOOK.ics` from that JSON. The export contains published dates only, as all-day events without alarms. It is a download, not a live calendar subscription. Editorial court checks and longer-term review dates are excluded. Inspect the linked source before relying on a schedule.

Government records identify source dates and current-status limits separately. The earlier roster remains unchanged in the archive, with current verification withheld. No source-tier changes follow automatically from a government relationship.

After rebuilding, run `python3 board_checks.py`. It compares both `AI_OUTLOOK.ics` and the complete marked Watch HTML with the current JSON and rejects missing, stale or duplicated output. The daily publisher runs this check after its build. Watch source changes and both generated outputs require a reviewed manual release; the daily publisher's feed-only allowlist is unchanged. The local Git hook does not enforce Watch parity, so an arbitrary manual commit is not covered by this check.

`AI_OUTLOOK.ics -text` in `.gitattributes` preserves the generated calendar's exact bytes through Git. After an approved manual release, compare the live page and calendar bytes with the approved payload.

## Licence

[CC BY 4.0](LICENSE). Please credit NMAI Research and link to this repository. Headlines and
sentences quoted from news sites and public bodies belong to their publishers and are not covered.
