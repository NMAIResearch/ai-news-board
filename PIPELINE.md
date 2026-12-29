# Running the board

For whoever runs this board or a copy of it. What the page shows and where its labels end stands in the
[README](README.md).

## What you need

- Linux, Git and Python 3.12 or newer. No packages.
- For the labels: [Ollama](https://ollama.com) with `gemma4:12b`. Without it the fixed rules set what they
  can, and the rest stays "not assessed".
- For the notices: Ollama with `qwen3.8:latest`, a model of 27 billion parameters.
- For the prices: keys of Finnhub and FRED, and of Twelve Data for the times when Finnhub fails (the free
  plans are enough), in `~/.config/nmai/keys.env`, one `NAME=value` in a line: `FINNHUB_API_KEY`,
  `FRED_API_KEY`, `TWELVEDATA_API_KEY`. Without that file `refresh.sh` skips the prices.

## Refresh

`./refresh.sh` runs the steps listed in the [README](README.md#for-the-maintainer) and builds the page. It
commits and publishes nothing. Look at the result with

    python3 -m http.server 8123 --bind 127.0.0.1     # then open http://127.0.0.1:8123

**If it ends with an error,** do not publish the page. A failed build stops the script at once, and
`index.html` stays as it was. After any other failed step the script goes on, builds the page and names the
failed steps at the end. Mend the step and run it again.

It opens every new article, pauses between two requests to one site, and leaves out what `robots.txt`
closes. The full texts stay in `article_text.json`, which Git ignores: do not publish them, since they belong
to others.

**`python3 build.py --plain`** builds the page without source classes into the same `index.html`. Run
`python3 build.py` again before you commit. This tells the two apart:

    grep -c 'body class="plainmode"' index.html      # 1 = plain, 0 = normal

## Publish

Four commands, in this order:

    git pull --rebase origin main                         # first the commits of the market job
    ./refresh.sh
    python3 board_checks.py && git add -A && git commit   # a broken board is not committed
    git push origin main                                  # live after about a minute

- **Pull first, always.** On weekdays [a job](.github/workflows/market.yml) commits new prices to
  `origin/main` twice a day. Without the pull, the push of a finished run is refused. (In a copy the job
  needs the keys as repository secrets.)
- **A conflict on `data/market.json`** means that you pulled after the refresh. Keep your side; the next
  refresh writes the file anew. During a rebase `--theirs` is your own commit, although it reads otherwise:

      git checkout --theirs data/market.json data/market_history.json
      git add data/market.json data/market_history.json
      git rebase --continue

- **Never `git push --force`.** It deletes the commits of the job.
- **A clone brings no commit hook.** Nothing checks a commit for you, so run `board_checks.py` yourself.

The foot of the page says when it was built:

    curl -sL https://nmairesearch.github.io/ai-news-board/ | grep -oE 'Page built [^<]*'

## Publish every day without a person

`python3 daily_publish.py` refreshes, checks, commits and pushes, and then compares the live page with
`index.html`. With `--check-only` it only checks. The timer that starts it is not in this repository.

It publishes machine labels that no person has read, and the page says so. It never merges, rebases,
force-pushes, skips a hook or sets a human judgement.

It stops, and publishes nothing, when `main` and its upstream differ, when a file has changed that the refresh
does not write, when a sweep is running, or when a step, a check or a test fails. What a stopped run has
changed stays in the folder, and the next run does not start over it: a person has to check and commit it, or
take it back. If GitHub serves the new page late, the run ends with an error although the push has gone out.

## The sweep for notices

    SURVEILLANCE_LOCAL_PACKS=off python3 sovereign_watch.py --sweep
    python3 sovereign_watch.py --status

It reads the feeds of the offices, judges new documents with the model and builds the page again. `refresh.sh`
does not run it: run it between the pull and the refresh.

- **`off`** says that you do not have the private rule files which the maintainer's sweep also watches.
  Without it a missing folder is an error. With it a sweep always counts as incomplete.
- **One sweep** checks up to 120 documents and asks the model at most six times, within nine minutes. The
  rest waits for the next sweep; no time is promised for emptying the queue.
- **It ends with an error only when a person has something to do,** and prints each point after `FOR A
  PERSON:`. Such points are: none of several sources gave an answer (most likely without an internet
  connection), a source has never answered or has been silent for more than three days, the private rule files
  could not be checked, the model is out of reach, a document was set aside unread or is too long for the
  model, or the notice of a possible new duty could not be shown. An empty feed counts as silent, even where
  that may be right.
- **A desktop notice about a document** (Linux, `notify-send`) comes only for priority 1 or 2 with a possible
  new duty. After a crash it can come twice.
- Captured pages, bulletins and logs stay on your computer; Git ignores them.
- `sovereign_watch_schedule.sh` is an example for cron. Read it before you use it.

## Settings

| Setting | Default | What it does |
|---|---|---|
| `LABEL_MODEL`, `LABEL_CTX` | `gemma4:12b`, `32768` | The model for the labels and its context. The older names `QWEN_MODEL` and `QWEN_CTX` still work. |
| `SURVEILLANCE_MODEL` | `qwen3.8:latest` | The model for the notices. |
| `OLLAMA_HOST` | `http://localhost:11434` | Where Ollama answers. `refresh.sh` itself looks for it only at the default. |
| `RATINGS_PATH` | a private file | A list of sources by track record. Without it no source gets a caution or is blocked. |
| `FEED_MAX_AGE_DAYS` | `30` | The age limit for news. The other limits stand in `fetch_feeds.py`. |

## Make a copy your own

| Where | What to change |
|---|---|
| `fetch_feeds.py`, `fetch_vendor_news.py`, `sovereign_watch.py` | The sources (`FEEDS`, `SITEMAPS`, `REGULATORY_TARGETS`) and the kind of each address (`DOMAIN_TYPE`) |
| `tier_map.json`, `stake_map.json`, `org_registry.json`, `topic_registry.json`, `ticker_map.json` | Classes, owners, names, topics with their research, share symbols |
| `items.json`, `registers.json`, `watch_calendar.json`, `harnesses.json`, `upcoming_models.json`, `gov_conflict.json` | Examples, registers, calendar and archive, all kept by hand |
| `board_page.py`, `board_words.py` | `DISCLOSURE`, `CONFLICT` and `MAKERS` say who made this board; `PAGE` and `CODE_URL` are its addresses |
| `text_version.py`, `daily_publish.py` | More addresses: `PAGE`, `REPOSITORY`, `FEEDBACK`, `PAGES_URL` |
| `404.html` | A copy of the main site's page, to be renewed by hand when that one changes |

Some tests and checks hold the words and sources of this board, so they have to change along.

## Data and page

- `build.py` reads and checks the data. `board_page.py` turns them into HTML, `board_words.py` puts the stored
  phrases into plain words, and `board_page.css` and `board_page.js` go into `index.html`, which stands alone.
- A part whose data file is missing says "not available today", and `board_checks.py` names it. Without the
  style, the script or a sound `watch_calendar.json` the build stops.
- `watch_calendar.json` is the source of the calendar on the page and of `AI_OUTLOOK.ics`. The daily publisher
  does not touch it: change it by hand, build, check and commit.
- `registers.json` comes from a private working table. Only rows marked for publication are read, and the
  public words are written by hand. A row stays after its date has passed until somebody takes it out. A month
  without a day is stored as its first day.
- `register_candidates_*.md`, which Git ignores, names figures and dates worth a look. It proposes no
  corrected figure: that stays a person's work.
- `python3 archive.py --due` lists five older announcements to look at again (`-n 10` for ten). What came of
  them is for a person to say, in `archive.json`.
- Every price keeps its own date. A price that could not be fetched is carried forward and says so.

**Labels** in `feed_items.json`: `denominator_stated` is `Y`, `partial`, `N`, `n/a` (no numbers) or `?` (not
assessed). `evidence_method`, `evidence_coverage` and `label_evidence` say how it was made and on how much
text, `content_hash` and `evidence_hash` on which text. `reviewed` is true only after a person.

**Notices** in `data/regulatory_alerts.json`: `source_queue_priority` is only the order of work.
`substantive_priority`, 1 to 5, stands where the record says how it was judged (`evaluation_method`, `model`);
`legacy_raw_priority` is an old value that does not. `source_capture_url` is the page that was read; it can
differ from the notice's own address, and the captured text is not published. To repeat
`selected_text_sha256`, extract the text with `document_text` in `sovereign_intake.py`, join the stated ranges
with `\n[... omitted source text ...]\n` and hash the UTF-8 bytes.

**The class of a source** may sort incoming material elsewhere. It is not to be used as a score of truth or
quality, to exclude a source, to accept a claim or to set a priority.
