#!/usr/bin/env python3
"""Fail-closed integrity checks for data consumed by the static board build."""

from datetime import datetime, timezone
import json
import hashlib
import pathlib
import re

import fetch_papers
from url_identity import canonical_url


ALERT_SCHEMA_VERSION = 2
EVALUATED_ALERT_METHODS = {"local-model", "administrative-noise-rule", "human"}
UNASSESSED_ALERT_METHODS = {"unassessed", "legacy-unassessed"}
HARNESS_SCHEMA_VERSION = 2

# Below this many characters the board says nothing about an article's figures or links.
# Read in the stored texts on 23 December 2026: under 500 characters stood mostly link boxes to
# other pages, video pages, failed pages and home pages, and the first lines of some longer
# articles (IEEE Spectrum at 412 and 415, The Daily Californian at 490). Some complete notes
# under 500 also stay unassessed, which is the safe error. Above 500 most short texts were short
# notes read whole, but not all: a paywall preview of 670 characters (404 Media) passes.
MIN_ARTICLE_CHARS = 500
TOO_LITTLE_TEXT = "too little text was read"
HARNESS_SOURCE_KINDS = {
    "usage-ranking",
    "multi-source-catalogue",
    "curated-catalogue",
    "controlled-benchmark",
}
HARNESS_SOURCE_IDS = {
    "openlabor",
    "harnessmatch",
    "best-of-agent-harnesses",
    "harnessrank",
}
HARNESS_REFERENCE_IDS = {"harness-bench", "harbor"}


class BoardIntegrityError(ValueError):
    """Raised when generated board data makes an unsupported provenance claim."""


def _url_of(item):
    return next((source.get("url", "") for source in item.get("sources", [])
                 if source.get("url")), "")


def has_readable_article(rec):
    """A successful download is not a read article: enough text has to be there."""
    return bool(rec and rec.get("fetch") == "ok"
                and isinstance(rec.get("n_chars"), int)
                and not isinstance(rec.get("n_chars"), bool)
                and rec["n_chars"] >= MIN_ARTICLE_CHARS)


def unreadable_reason(rec):
    """Why no label can rest on this record, in words the card can show."""
    if rec is None:
        return "no stored article"
    if rec.get("fetch") != "ok":
        return f"article not fetched ({rec.get('fetch')})"
    if not rec.get("n_chars"):
        return "empty article text; assessment unavailable"
    return (f"{TOO_LITTLE_TEXT}: {rec['n_chars']} characters, "
            f"and the board asks for at least {MIN_ARTICLE_CHARS}")


def validate_board(items, spans, evidence, registry, source_types):
    """Validate source, label, URL, topic and claim-relationship provenance."""
    errors = []
    identities = {}

    for index, item in enumerate(items):
        label = item.get("headline", f"item {index}")
        sources = item.get("sources") or []
        for source in sources:
            source_type = source.get("source_type", "other")
            spec = source_types.get(source_type)
            if spec is None:
                errors.append(f"{label}: unknown source type {source_type}")
                continue
            expected = int(spec["tier"])
            actual = source.get("source_tier")
            if actual is None or int(actual) != expected:
                errors.append(
                    f"{label}: source tier {actual} disagrees with {source_type} tier {expected}")

        url = _url_of(item)
        if url:
            identity = canonical_url(url)
            if identity in identities:
                errors.append(
                    f"{label}: URL identity duplicates {identities[identity]} ({identity})")
            else:
                identities[identity] = label

        rec = spans.get(url) or {}
        span_total = len(rec.get("spans", [])) if rec.get("fetch") == "ok" else 0
        method = item.get("evidence_method")
        denominator = item.get("denominator_stated", "?")
        coverage = item.get("evidence_coverage") or {}
        seen = int(coverage.get("seen", 0))
        stated_total = int(coverage.get("total", 0))
        if seen < 0 or stated_total < 0 or seen > stated_total:
            errors.append(f"{label}: invalid evidence coverage {seen}/{stated_total}")
        if denominator == "n/a" and span_total:
            errors.append(f"{label}: n/a denominator conflicts with {span_total} figure spans")
        if method in {"rule", "local-model"}:
            if rec.get("fetch") != "ok":
                errors.append(f"{label}: {method} label has no fetched article evidence")
            elif not has_readable_article(rec):
                errors.append(f"{label}: {method} label rests on {rec.get('n_chars')} characters")
            if seen != span_total or stated_total != span_total:
                errors.append(
                    f"{label}: {method} coverage {seen}/{stated_total} does not cover "
                    f"all {span_total} spans")
            if not rec.get("content_hash") or not item.get("content_hash"):
                errors.append(f"{label}: {method} label is missing an article content hash")
            elif item.get("content_hash") != rec.get("content_hash"):
                errors.append(f"{label}: label content hash is stale")
            if not rec.get("evidence_hash") or not item.get("evidence_hash"):
                errors.append(f"{label}: {method} label is missing an extracted evidence hash")
            elif item.get("evidence_hash") != rec.get("evidence_hash"):
                errors.append(f"{label}: extracted evidence hash is stale")
        if method == "unassessed" and seen:
            errors.append(f"{label}: unassessed label claims {seen} spans read")

        topics = item.get("topics") or []
        unknown_topics = [topic for topic in topics if topic not in registry]
        if unknown_topics:
            errors.append(f"{label}: unknown topics {', '.join(unknown_topics)}")
        anchor = item.get("_anchor_match")
        if anchor and item.get("_anchor_ambiguous"):
            errors.append(f"{label}: ambiguous automatic anchor was published")
        if anchor and anchor.get("topic") not in topics:
            errors.append(f"{label}: anchor topic is absent from item topics")

        ev = evidence.get(url) or {}
        claim_tier = ev.get("claim_tier")
        relationship = ev.get("claim_relationship")
        if claim_tier is not None and relationship in {None, "unresolved"}:
            errors.append(f"{label}: numeric claim tier has no resolved relationship")
        if sources and ev and int(ev.get("source_tier", -1)) != int(sources[0].get("source_tier", -2)):
            errors.append(f"{label}: article evidence carries a stale source tier")

    if errors:
        preview = "\n  - ".join(errors[:20])
        extra = f"\n  - and {len(errors) - 20} more" if len(errors) > 20 else ""
        raise BoardIntegrityError(f"board integrity check failed:\n  - {preview}{extra}")
    return len(items)


def _valid_alert_priority(value):
    return not isinstance(value, bool) and isinstance(value, int) and 1 <= value <= 5


def has_valid_alert_evaluation(alert):
    """Return whether an alert carries a complete assessed-priority provenance chain."""
    if alert.get("alert_schema_version") != ALERT_SCHEMA_VERSION:
        return False
    if alert.get("assessment_withdrawal"):
        return False
    if alert.get("assessment_version") in (3, 4) and not valid_source_assessment(alert):
        return False
    method = alert.get("evaluation_method")
    priority = alert.get("substantive_priority")
    if method not in EVALUATED_ALERT_METHODS or not _valid_alert_priority(priority):
        return False
    if method == "local-model":
        return isinstance(alert.get("model"), str) and bool(alert["model"].strip())
    if method == "administrative-noise-rule":
        return alert.get("model") is None
    return alert.get("reviewed") is True


def valid_assessment_coverage(alert):
    """Require explicit input scope and valid character ranges for version 4."""
    coverage = alert.get("assessment_coverage")
    if not isinstance(coverage, dict):
        return False
    if alert.get("assessment_version") != 4:
        return False
    if any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
           for value in (alert.get("source_sha256"), alert.get("source_text_sha256"),
                         coverage.get("selected_text_sha256"))):
        return False
    total = coverage.get("text_chars")
    ranges = coverage.get("ranges")
    if type(total) is not int or total <= 0 or not isinstance(ranges, list):
        return False
    count, read, left = (coverage.get(k) for k in ("passages_total", "passages_read", "passages_left"))
    if (any(type(n) is not int or n < 0 for n in (count, read, left)) or
            read + left != count or read != len(ranges)):
        return False
    previous_end = 0
    for span in ranges:
        if (not isinstance(span, list) or len(span) != 2 or
                any(type(n) is not int for n in span) or
                not previous_end <= span[0] < span[1] <= total):
            return False
        previous_end = span[1]
    if coverage.get("scope") == "unassessed":
        return (not ranges and alert.get("evaluation_method") == "unassessed" and
                coverage.get("selection_status") == "not assessed" and
                coverage.get("selected_text_sha256") == hashlib.sha256(b"").hexdigest())
    if alert.get("evaluation_method") != "local-model" or not ranges:
        return False
    if coverage.get("selected_text_sha256") == hashlib.sha256(b"").hexdigest():
        return False
    if coverage.get("scope") == "extracted text":
        return (coverage.get("selector") == "full-text" and ranges == [[0, total]] and
                coverage.get("selection_status") == "selected" and count == 1 and left == 0 and
                coverage.get("selected_text_sha256") == alert.get("source_text_sha256"))
    if coverage.get("scope") != "passages only" or coverage.get("selector") != "ai-keywords-v2":
        return False
    return coverage.get("selection_status") == "selected" and ranges[0][0] == 0


def valid_source_assessment(alert):
    """Check the new assessment contract; source support remains a separate review."""
    if not _valid_alert_priority(alert.get("substantive_priority")):
        return False
    if alert.get("assessment_version") == 4 and not valid_assessment_coverage(alert):
        return False
    if any(not isinstance(alert.get(k), str) or not re.fullmatch(r"[0-9a-f]{64}", alert[k])
           for k in ("source_sha256", "source_text_sha256")):
        return False
    if alert.get("document_status") not in {"binding", "proposed", "consultation", "other"}:
        return False
    relevance = alert.get("ai_relevance")
    if relevance not in {"relevant", "not_relevant", "uncertain"}:
        return False
    quote = alert.get("evidence_quote")
    if not isinstance(quote, str) or len(quote.strip()) < 20:
        return False
    duty = alert.get("is_operator_duty_shift")
    if duty and (alert.get("document_status") != "binding" or relevance != "relevant"):
        return False
    if alert.get("substantive_priority") == 1 and not duty:
        return False
    if relevance != "relevant" and alert.get("substantive_priority", 5) < 4:
        return False
    return True


def validate_surveillance_store(store):
    """Refuse a complete claim that contradicts the retained progress evidence."""
    from sovereign_intake import run_is_complete
    if not isinstance(store, dict):
        raise BoardIntegrityError("surveillance store must be an object")
    if store.get("last_run_status") == "complete" and not run_is_complete(store):
        raise BoardIntegrityError("complete surveillance status contradicts coverage evidence")


def evaluated_alert_priority(alert):
    """Return the substantive priority only when its provenance is valid."""
    if has_valid_alert_evaluation(alert):
        return alert["substantive_priority"]
    return None


def regulatory_notification_eligible(alert):
    """Require an evaluated local-model P1 or P2 and the existing duty-shift predicate."""
    return (
        alert.get("evaluation_method") == "local-model"
        and has_valid_alert_evaluation(alert)
        and evaluated_alert_priority(alert) in (1, 2)
        and alert.get("is_operator_duty_shift") is True
    )


def validate_regulatory_alerts(alerts):
    """Reject ambiguous, incomplete or unsupported Sovereign Watch provenance."""
    if not isinstance(alerts, list) or not alerts:
        raise BoardIntegrityError("regulatory alerts must be a non-empty list")

    errors = []
    allowed_methods = EVALUATED_ALERT_METHODS | UNASSESSED_ALERT_METHODS
    for index, alert in enumerate(alerts):
        label = f"regulatory alert {index}"
        if not isinstance(alert, dict):
            errors.append(f"{label} is not an object")
            continue
        if alert.get("alert_schema_version") != ALERT_SCHEMA_VERSION:
            errors.append(f"{label} has unsupported or missing alert schema version")

        queue_priority = alert.get("source_queue_priority")
        if not _valid_alert_priority(queue_priority):
            errors.append(f"{label} has invalid source queue priority")

        method = alert.get("evaluation_method")
        if method not in allowed_methods:
            errors.append(f"{label} has invalid or missing evaluation method")
            continue
        if alert.get("assessment_version") in (3, 4) and method == "local-model" and not valid_source_assessment(alert):
            errors.append(f"{label} has invalid captured-source assessment metadata")
        if (alert.get("assessment_version") == 4 or "assessment_coverage" in alert) and not valid_assessment_coverage(alert):
            errors.append(f"{label} has invalid assessment coverage")
        withdrawal = alert.get("assessment_withdrawal")
        if withdrawal is not None and (not isinstance(withdrawal, dict) or not withdrawal.get("reason") or not withdrawal.get("date")):
            errors.append(f"{label} has invalid assessment withdrawal")

        substantive = alert.get("substantive_priority")
        reviewed = alert.get("reviewed")
        model = alert.get("model")
        legacy_raw = alert.get("legacy_raw_priority")
        deprecated_raw = alert.get("priority")

        if not isinstance(alert.get("is_operator_duty_shift"), bool):
            errors.append(f"{label} has invalid duty-shift state")
        if reviewed is True and method != "human":
            errors.append(f"{label} claims human review without a human method")

        if method == "legacy-unassessed":
            if substantive is not None:
                errors.append(f"{label} gives legacy unassessed data a substantive priority")
            if not _valid_alert_priority(legacy_raw):
                errors.append(f"{label} has invalid or missing legacy raw priority")
            if deprecated_raw is not None and deprecated_raw != legacy_raw:
                errors.append(f"{label} legacy raw priority disagrees with retained priority")
            if model is not None:
                errors.append(f"{label} assigns a model identity to missing legacy provenance")
        elif method == "unassessed":
            if substantive is not None:
                errors.append(f"{label} gives an unassessed record a substantive priority")
            if reviewed is not False:
                errors.append(f"{label} unassessed record lacks explicit reviewed false")
            if legacy_raw is not None:
                errors.append(f"{label} unassessed record carries a legacy raw priority")
        elif method == "local-model":
            if not _valid_alert_priority(substantive):
                errors.append(f"{label} has invalid evaluated priority")
            if not isinstance(model, str) or not model.strip():
                errors.append(f"{label} local-model evaluation lacks model identity")
            if reviewed is not False:
                errors.append(f"{label} local-model record lacks explicit reviewed false")
            if legacy_raw is not None:
                errors.append(f"{label} evaluated record carries a legacy raw priority")
        elif method == "administrative-noise-rule":
            if not _valid_alert_priority(substantive):
                errors.append(f"{label} has invalid rule-evaluated priority")
            if model is not None:
                errors.append(f"{label} rule evaluation has a model identity")
            if reviewed is not False:
                errors.append(f"{label} rule-evaluated record lacks explicit reviewed false")
            if legacy_raw is not None:
                errors.append(f"{label} rule-evaluated record carries a legacy raw priority")
        elif method == "human":
            if not _valid_alert_priority(substantive):
                errors.append(f"{label} has invalid human-evaluated priority")
            if reviewed is not True:
                errors.append(f"{label} human method lacks reviewed true")
            if legacy_raw is not None:
                errors.append(f"{label} human-evaluated record carries a legacy raw priority")

        if method in EVALUATED_ALERT_METHODS and deprecated_raw is not None:
            if deprecated_raw != substantive:
                errors.append(f"{label} retained priority disagrees with substantive priority")

    if errors:
        preview = "\n  - ".join(errors[:20])
        extra = f"\n  - and {len(errors) - 20} more" if len(errors) > 20 else ""
        raise BoardIntegrityError(
            f"regulatory alert integrity check failed:\n  - {preview}{extra}")
    return len(alerts)


def validate_tier_contract(tier_map):
    """Require the public Research Protocol boundary to remain metadata-only."""
    contract = tier_map.get("research_protocol_contract")
    if not isinstance(contract, dict):
        raise BoardIntegrityError("tier map lacks a Research Protocol intake contract")
    if contract.get("field") != "source_class_tier":
        raise BoardIntegrityError("Research Protocol contract uses an ambiguous tier field")
    if contract.get("use") != "intake-routing-metadata-only":
        raise BoardIntegrityError("source class is not restricted to intake metadata")
    if contract.get("executable_registry") != "source_types":
        raise BoardIntegrityError("Research Protocol contract does not bind source_types")
    required_prohibitions = {
        "truth score",
        "quality score",
        "automatic source exclusion",
        "automatic claim acceptance",
        "research priority",
    }
    if not required_prohibitions.issubset(set(contract.get("prohibited_uses", []))):
        raise BoardIntegrityError("Research Protocol contract omits a prohibited tier use")
    return len(tier_map.get("source_types", {}))


# The files behind single parts of the page. Without one of them the page stands and the part says that it is not available today.
SHELF_STORES = {"feed_items.json": "News", "releases.json": "Models, and Sound and film models", "papers.json": "New AI papers (arXiv)",
                "data/regulatory_alerts.json": "Rules",
                "data/market.json": "Market quotes", "data/trend_alerts.json": "Search and market signals", "harnesses.json": "AI coding tools",
                "registers.json": "Dated archive: registers", "upcoming_models.json": "Dated archive: announced models",
                "gov_conflict.json": "Dated archive: government stakes"}


def validate_papers(data, *, now=None):
    """Validate the arXiv new-papers store using the shared full-shape validator."""
    reference = datetime.now(timezone.utc) if now is None else now
    errors = fetch_papers.validate_papers_data(data, now=reference)
    if errors:
        preview = "\n  - ".join(errors[:20])
        raise BoardIntegrityError(f"papers integrity check failed:\n  - {preview}")
    return len(data.get("items", []))


def missing_stores(root):
    """The stores that are not there or hold nothing, each with the part of the page that goes without."""
    missing = {}
    for name, part in SHELF_STORES.items():
        try:
            held = (pathlib.Path(root) / name).read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            held = ""
        except (OSError, UnicodeDecodeError):
            if name == "papers.json":
                held = ""
            else:
                raise
        if held in ("", "{}", "[]", "null"):
            missing[name] = part
    return missing


def report_missing_stores(root):
    """One line for the evening's record. It does not stop the page: the part itself says it too."""
    missing = missing_stores(root)
    if missing:
        print("NOT AVAILABLE TODAY: " + "; ".join(f"{part} ({name})" for name, part in missing.items()))
    return missing


def validate_harnesses(data):
    """Validate the source-separated harness landscape and its provenance."""
    if not isinstance(data, dict) or data.get("schema_version") != HARNESS_SCHEMA_VERSION:
        raise BoardIntegrityError("harness data has an unsupported schema version")
    for field in ("title", "scope", "checked_date"):
        if not isinstance(data.get(field), str) or not data[field].strip():
            raise BoardIntegrityError(f"harness landscape lacks {field}")

    method = data.get("method")
    if not isinstance(method, dict):
        raise BoardIntegrityError("harness landscape lacks a method")
    for field in ("order", "limits"):
        if not isinstance(method.get(field), str) or not method[field].strip():
            raise BoardIntegrityError(f"harness method lacks {field}")
    if "No composite rank" not in method["order"]:
        raise BoardIntegrityError("harness method permits an unsupported composite rank")

    sources = data.get("sources")
    if not isinstance(sources, list) or not sources:
        raise BoardIntegrityError("harness landscape must contain public sources")
    ids = set()
    kinds = set()
    for index, entry in enumerate(sources):
        label = f"harness source {index}"
        if not isinstance(entry, dict):
            raise BoardIntegrityError(f"{label} is not an object")
        entry_id = entry.get("id")
        if not isinstance(entry_id, str) or not entry_id or entry_id in ids:
            raise BoardIntegrityError(f"{label} has a missing or duplicate id")
        ids.add(entry_id)
        kind = entry.get("source_kind")
        if kind not in HARNESS_SOURCE_KINDS or kind in kinds:
            raise BoardIntegrityError(f"{label} has a missing or duplicate source kind")
        kinds.add(kind)
        for field in ("name", "status_label", "observed_signal", "boundary"):
            if not isinstance(entry.get(field), str) or not entry[field].strip():
                raise BoardIntegrityError(f"{label} lacks {field}")
        if not isinstance(entry.get("url"), str) or not entry["url"].startswith("https://"):
            raise BoardIntegrityError(f"{label} lacks an HTTPS source URL")
        if "rank" in entry or "score" in entry:
            raise BoardIntegrityError(f"{label} contains an unsupported board-authored ranking")
    if ids != HARNESS_SOURCE_IDS or kinds != HARNESS_SOURCE_KINDS:
        raise BoardIntegrityError("harness landscape source coverage changed without review")

    references = data.get("method_references")
    if not isinstance(references, list) or len(references) != len(HARNESS_REFERENCE_IDS):
        raise BoardIntegrityError("harness landscape lacks its method references")
    reference_ids = set()
    for index, reference in enumerate(references):
        label = f"harness method reference {index}"
        if not isinstance(reference, dict):
            raise BoardIntegrityError(f"{label} is not an object")
        reference_id = reference.get("id")
        if reference_id in reference_ids:
            raise BoardIntegrityError(f"{label} has a duplicate id")
        reference_ids.add(reference_id)
        for field in ("name", "role", "boundary"):
            if not isinstance(reference.get(field), str) or not reference[field].strip():
                raise BoardIntegrityError(f"{label} lacks {field}")
        if not isinstance(reference.get("url"), str) or not reference["url"].startswith("https://"):
            raise BoardIntegrityError(f"{label} lacks an HTTPS source URL")
    if reference_ids != HARNESS_REFERENCE_IDS:
        raise BoardIntegrityError("harness method references changed without review")

    project = data.get("project_status")
    if not isinstance(project, dict):
        raise BoardIntegrityError("harness landscape lacks the PLAG IN project note")
    for field in ("title", "summary", "boundary"):
        if not isinstance(project.get(field), str) or not project[field].strip():
            raise BoardIntegrityError(f"harness project note lacks {field}")
    source = project.get("source")
    if not isinstance(source, dict):
        raise BoardIntegrityError("harness project note lacks source provenance")
    commit = source.get("commit")
    if not isinstance(commit, str) or len(commit) != 40 or any(
        character not in "0123456789abcdef" for character in commit
    ):
        raise BoardIntegrityError("harness project source commit is not a full Git identity")
    for field in ("repository", "url", "evidence_date"):
        if not isinstance(source.get(field), str) or not source[field].strip():
            raise BoardIntegrityError(f"harness project source lacks {field}")
    if f"/blob/{commit}/" not in source["url"]:
        raise BoardIntegrityError("harness project URL is not pinned to its source commit")
    return len(sources)


def main():
    """Run the public data gates without writing generated output."""
    root = pathlib.Path(__file__).resolve().parent
    from watch_panel import load_watch, validate_watch_outputs
    watch = load_watch(root / "watch_calendar.json")
    validate_watch_outputs(watch, root)
    tier_map = json.loads((root / "tier_map.json").read_text(encoding="utf-8"))
    tier_count = validate_tier_contract(tier_map)

    missing = report_missing_stores(root)
    harness_count = 0
    if "harnesses.json" not in missing:
        harness_count = validate_harnesses(json.loads((root / "harnesses.json").read_text(encoding="utf-8")))
    papers_path = root / "papers.json"
    if papers_path.exists():
        try:
            papers_data = json.loads(papers_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BoardIntegrityError(f"papers store is not valid JSON: {exc}") from exc
        validate_papers(papers_data)

    alert_count = 0
    store_path = root / "data" / "surveillance_store.json"
    if store_path.exists():
        validate_surveillance_store(json.loads(store_path.read_text(encoding="utf-8")))
    alert_path = root / "data" / "regulatory_alerts.json"
    if alert_path.exists():
        alert_count = validate_regulatory_alerts(
            json.loads(alert_path.read_text(encoding="utf-8"))
        )

    from topic_matcher import load_registry, match_item

    registry = load_registry()
    spans = json.loads((root / "article_spans.json").read_text(encoding="utf-8"))
    evidence = json.loads((root / "article_evidence.json").read_text(encoding="utf-8"))
    seed = json.loads((root / "items.json").read_text(encoding="utf-8"))
    feed = json.loads((root / "feed_items.json").read_text(encoding="utf-8"))
    reviewed = [dict(item, reviewed=item.get("reviewed", True)) for item in seed["items"]]
    for item in reviewed:
        item["topics"] = [item["topic"]] if item.get("topic") else []
    incoming = [dict(item, reviewed=item.get("reviewed", False)) for item in feed.get("items", [])]
    for item in incoming:
        if item.get("reviewed") and item.get("topic"):
            item["topics"] = [item["topic"]]
            continue
        match = match_item(item, spans, registry)
        item["topics"] = [candidate["topic"] for candidate in match["topics"]]
        item["_anchor_match"] = match["anchor"]
        item["_anchor_ambiguous"] = match["ambiguous"]
    item_count = validate_board(
        reviewed + incoming,
        spans,
        evidence,
        registry,
        tier_map.get("source_types", {}),
    )
    print(
        f"board checks passed: {item_count} items, {alert_count} regulatory alerts, "
        f"{harness_count} harness entries, {tier_count} source classes"
    )


if __name__ == "__main__":
    main()
