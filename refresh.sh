#!/usr/bin/env bash
# AI News Board - full local refresh, in the order the pipeline requires.
#
# WHY THE ORDER MATTERS, since getting it wrong silently loses work:
#   fetch_feeds       replaces the feed with a fresh pull; anything not persisted is gone
#   fetch_vendor_news appends vendor newsroom posts that publish no RSS; must follow the
#                     fetch, since the fetch overwrites the file it appends to
#   carry_reviews     re-applies prior labels by URL, so ONLY genuinely new items come back
#                     unreviewed. Must run immediately after the intake steps.
#   apply_ratings     layers the topic-agnostic track-record ratings from sources.md
#   extract_spans     fetches each article, stores the verbatim sentence around every figure
#                     with a character offset. Must precede label_items: it is the evidence
#                     label_items reads.
#   label_items       denominator from spans where they settle it, a local model for the
#                     rest. If ollama is unavailable, deterministic labels still land and
#                     unresolved items remain visibly unassessed.
#   carry_reviews     persists the labels before the next feed pull can replace the feed.
#   resolve_entity    who the claim is about, from the registry, or blank
#   article_evidence  attribution, primary links, figure sourcing, claim-relative tier
#   fetch_releases    models that reached OpenRouter or Hugging Face in the window
#   fetch_papers      up to eight newest arXiv submissions in cs.AI or cs.LG (no model)
#   archive           permanent record + revisit queue; run before the build
#   suggest_register_rows  nominates candidate tracker rows into a dated, gitignored file.
#                     Writes nothing anyone publishes from, so it is safe to run every time.
#   fetch_market      quotes; needs keys, skipped if absent
#   trend_monitor     search and market signals; reads the quotes, so it follows them
#   build             renders index.html
#
# ⛔ It does NOT commit or push. Review the page first: a feed pull brings in unreviewed
# items, and whether those go public is a judgement call, not a step in a script.
#
# ⛔ The cross-check readers are retired and remain available in Git history. Do not add them back here.
#
# Usage:  ./refresh.sh            full refresh
#         ./refresh.sh --no-label run deterministic labels only (fast)
set -uo pipefail
cd "$(dirname "$0")"

step() { printf '\n\033[1m== %s\033[0m\n' "$1"; }
# A failed stage does not stop the run: a board with one stale panel is still worth looking at.
# It is named again at the end, and the run then ends with an error.
FAILED=()
fail() { echo "  ! $1"; FAILED+=("$1"); }
LABEL=1
[ "${1:-}" = "--no-label" ] && LABEL=0

# Pre-flight, READ-ONLY. A CI job commits market data to origin on its own schedule, so the
# local branch falls behind most days. Push then fails, and a full refresh sits unpushed while
# the live board serves stale data. That happened on 2026-08-06: a good run stranded at
# `ahead 2, behind 4` and the board showed the 4 August feed for two days.
# This warns and does not act: `git fetch` writes no working-tree file, and merging is a
# judgement about which side wins for data/market.json, which is not a script's call.
step "0/16 pre-flight: origin divergence"
if git rev-parse --git-dir >/dev/null 2>&1; then
  git fetch -q origin 2>/dev/null || fail "could not reach origin, continuing offline"
  behind=$(git rev-list --count HEAD..@{u} 2>/dev/null || echo 0)
  ahead=$(git rev-list --count @{u}..HEAD 2>/dev/null || echo 0)
  echo "  ahead $ahead, behind $behind"
  if [ "${behind:-0}" -gt 0 ]; then
    echo "  ⚠️  BEHIND origin by $behind commit(s). Push WILL be rejected after this run."
    echo "     Merge first, then re-run, so fetch_market.py rewrites data/ over the merge:"
    echo "         git merge origin/main"
  fi
else
  echo "  not a git repo, skipping"
fi

step "1/16 fetch feeds";      python3 fetch_feeds.py       || fail "feed fetch failed, continuing with the existing feed"
step "2/16 vendor newsrooms"; python3 fetch_vendor_news.py || fail "vendor news failed"
step "3/16 carry reviews";    python3 carry_reviews.py     || fail "carry_reviews failed - CHECK BEFORE BUILDING, prior labels may be lost"
step "4/16 apply ratings";    python3 apply_ratings.py     || fail "apply_ratings failed"
step "5/16 extract spans";    python3 extract_spans.py     || fail "span extraction failed - affected labels remain unassessed"

step "6/16 label items"
if [ "$LABEL" = "0" ]; then
  python3 label_items.py --rules-only || fail "deterministic label pass failed"
elif ! curl -sf --max-time 3 http://localhost:11434/api/tags >/dev/null 2>&1; then
  echo "  ollama is not responding on :11434; running deterministic labels only"
  python3 label_items.py --rules-only || fail "deterministic label pass failed"
else
  python3 label_items.py || fail "label pass failed"
fi

step "7/16 persist labels";   python3 carry_reviews.py     || fail "labels were not persisted"
step "8/16 resolve entity";   python3 resolve_entity.py    || fail "entity resolution failed"
step "9/16 article evidence"; python3 article_evidence.py  || fail "article evidence failed"
step "10/16 fetch releases";  python3 fetch_releases.py    || fail "release fetch failed"

step "11/16 fetch papers"
papers_token="$(cat /proc/sys/kernel/random/uuid 2>/dev/null || printf '%s-%s-%s' "$(date -u +%s)" "$$" "$RANDOM")"
papers_proof="$(mktemp "${TMPDIR:-/tmp}/nmai-papers-outage.XXXXXX" 2>/dev/null || true)"
if [ -n "$papers_proof" ] && [ -n "$papers_token" ]; then
  python3 fetch_papers.py --outage-proof "$papers_proof" --outage-token "$papers_token"
  papers_rc=$?
  if [ "$papers_rc" -eq 75 ] && python3 fetch_papers.py --verify-outage --outage-proof "$papers_proof" --outage-token "$papers_token"; then
    echo "  note: arXiv papers unavailable; continuing with confirmed empty error state"
  elif [ "$papers_rc" -ne 0 ]; then
    fail "arXiv papers fetch failed"
  fi
  rm -f "$papers_proof"
else
  fail "arXiv papers fetch failed"
fi

step "12/16 archive";         python3 archive.py           || fail "archive failed"
step "13/16 candidates";      python3 suggest_register_rows.py --write >/dev/null \
                              || fail "candidate scan failed"

step "14/16 fetch market"
if [ -f ~/.config/nmai/keys.env ]; then python3 fetch_market.py || fail "market fetch failed"
else echo "  skipped: no ~/.config/nmai/keys.env"; fi
step "15/16 trend monitor";    python3 trend_monitor.py --write >/dev/null || fail "trend monitor scan failed"

step "16/16 build"
# ⛔ Never pipe build.py into tail/head when chaining with &&. The pipeline's exit status is
# the LAST command's, so a build that raises still reports success and a stale index.html
# gets committed. Cost that mistake once, 2026-07-31.
python3 build.py || { echo "  ! BUILD FAILED - do not commit, index.html is stale"; exit 1; }

if [ "${#FAILED[@]}" -gt 0 ]; then
  printf '\nThe page was built, but %s stage(s) failed. Nothing has been committed. Do not publish yet:\n' "${#FAILED[@]}"
  printf '  ! %s\n' "${FAILED[@]}"
  exit 1
fi

cat <<'EOF'

Done. Nothing has been committed.
  review:  python3 -m http.server 8123 --bind 127.0.0.1   then open http://127.0.0.1:8123
  publish: git add -A && git commit && git push
EOF
