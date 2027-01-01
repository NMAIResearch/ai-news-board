#!/usr/bin/env python3
"""
AI News Board - fetch_papers.py (stdlib only).

Fetches up to eight newest AI papers from the arXiv Query API using a fixed
chronological rule: categories cs.AI or cs.LG (including cross-lists), ordered
newest first by submission date. No language model selects, ranks or summarises
the list.

Follows arXiv API Terms of Use: single-connection serialisation with at least a
three-second pause between requests (coordinated across invocations on this
computer via a local lock file, including redirect hops; arXiv's terms apply
the same limit across all machines under one operator's control), an explicit
application User-Agent, descriptive metadata only (CC0), canonical HTTPS links
to arXiv abstract pages, and arXiv's requested acknowledgement.

Exit codes:
  0   fetch succeeded and papers.json was atomically written (or --verify-outage
      confirmed a fresh empty error store matching the current run proof)
  75  upstream arXiv/network/HTTP/read/gzip/XML/encoding outage; papers.json was
      atomically updated with a confirmed current empty error state (EX_TEMPFAIL;
      non-fatal to daily news publication after refresh.sh verifies the store
      and invocation proof)
  1   fatal local/lock/write/verification error where a confirmed store or proof
      could not be written, local rate-limit locking failed before contacting
      arXiv, or post-contact rate-limit timestamp persistence failed

Run:  python3 fetch_papers.py                  # writes papers.json, then run build.py
      python3 fetch_papers.py --out PATH       # write to a chosen file
      python3 fetch_papers.py --outage-proof PATH --outage-token TOKEN
      python3 fetch_papers.py --verify-outage --outage-proof PATH --outage-token TOKEN
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import fcntl
import gzip
import hashlib
import hmac
import http.client
import json
import math
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "papers.json")

CATEGORIES = ("cs.AI", "cs.LG")
MAX_RESULTS = 8
MAX_ALLOWED_LIMIT = 50
TIMEOUT_SECONDS = 25
MIN_PAUSE_SECONDS = 3.0
MAX_REDIRECTS = 3
MAX_FUTURE_SKEW_MINUTES = 15

USER_AGENT = "NMAIResearchBoard/1.0 (+https://nmairesearch.github.io/ai-news-board)"
ACKNOWLEDGEMENT = "Thank you to arXiv for use of its open access interoperability."
DEFAULT_LOCK_PATH = os.path.join(
    os.path.expanduser("~"), ".cache", "nmai-news-board", "arxiv_rate_limit.lock"
)
ALLOWED_HOSTS = frozenset({"export.arxiv.org", "arxiv.org", "www.arxiv.org"})

ATOM_NS = "{http://www.w3.org/2005/Atom}"
ARXIV_NS = "{http://arxiv.org/schemas/atom}"

UTC_STAMP_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2} UTC$")
ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
ARXIV_ID_RE = re.compile(
    r"^(?:[0-9]{4}\.[0-9]{4,5}|[a-z-]+(?:\.[A-Z]{2})?/[0-9]{7})(?:v[1-9][0-9]*)?$"
)

EXIT_OK = 0
EXIT_FATAL = 1
EXIT_CONFIRMED_OUTAGE = 75

_LAST_REQUEST_AT: float | None = None


class ArxivFetchError(RuntimeError):
    """Raised on upstream arXiv HTTP, redirect, XML or API error responses."""


class RateLimitLockError(RuntimeError):
    """Raised when the local arXiv rate-limit lock cannot be acquired or persisted."""

    def __init__(self, message: str, *, phase: str = "initial") -> None:
        super().__init__(message)
        self.phase = phase


def parse_utc_stamp(value: object) -> datetime | None:
    """Strictly parse 'YYYY-MM-DD HH:MM UTC' into an aware UTC datetime, or None."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not UTC_STAMP_RE.fullmatch(text):
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def parse_iso_date(value: object) -> str:
    """Return a validated 'YYYY-MM-DD' calendar date, or blank."""
    if not isinstance(value, str):
        return ""
    text = value.strip()[:10]
    if not ISO_DATE_RE.fullmatch(text):
        return ""
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return ""
    return text


def extract_arxiv_id(value: object) -> str:
    """Extract a strictly validated arXiv identifier from an ID string or abstract URL."""
    if not isinstance(value, str):
        return ""
    raw = value.strip()
    if not raw or "?" in raw or "#" in raw:
        return ""
    if "://" in raw:
        try:
            parsed = urllib.parse.urlsplit(raw)
            port = parsed.port
        except ValueError:
            return ""
        if parsed.scheme.lower() not in {"http", "https"}:
            return ""
        if parsed.username is not None or parsed.password is not None:
            return ""
        if port is not None:
            return ""
        if parsed.query or parsed.fragment:
            return ""
        host = (parsed.hostname or "").lower()
        if host not in {"arxiv.org", "www.arxiv.org"}:
            return ""
        if not parsed.path.startswith("/abs/"):
            return ""
        candidate = parsed.path[len("/abs/"):]
    else:
        candidate = raw
    if not candidate or ".." in candidate or "//" in candidate or "%" in candidate:
        return ""
    if not ARXIV_ID_RE.fullmatch(candidate):
        return ""
    return candidate


def canonical_abstract_url(value: object) -> str:
    """Reconstruct a canonical HTTPS arXiv abstract URL from a valid ID or abstract URL."""
    arxiv_id = extract_arxiv_id(value)
    return f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else ""


def normalise_abstract_url(href: object) -> str:
    """Alias for canonical_abstract_url used at intake and in tests."""
    return canonical_abstract_url(href)


def arxiv_id_from_url(url: object) -> str:
    """Extract a validated arXiv identifier from an abstract URL."""
    return extract_arxiv_id(url)


def validate_papers_data(
    data: object,
    *,
    now: datetime | None = None,
    max_future_skew_minutes: int = MAX_FUTURE_SKEW_MINUTES,
) -> list[str]:
    """Validate the full shape of a papers.json payload; return a list of error strings."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["papers store must be an object"]

    status = data.get("status")
    if not isinstance(status, str) or status not in {"ok", "error"}:
        errors.append(f"papers store has unsupported status {status!r}")

    fetched_dt = parse_utc_stamp(data.get("fetched"))
    if fetched_dt is None:
        errors.append("papers store lacks a valid UTC fetched timestamp (YYYY-MM-DD HH:MM UTC)")
    elif now is not None and fetched_dt > now + timedelta(minutes=max_future_skew_minutes):
        errors.append("papers store fetched timestamp lies in the future")

    limit = data.get("limit")
    if type(limit) is not int or not (1 <= limit <= MAX_ALLOWED_LIMIT):
        errors.append(f"papers store limit must be an integer from 1 to {MAX_ALLOWED_LIMIT}")

    categories = data.get("categories")
    if (
        not isinstance(categories, list)
        or not categories
        or any(not isinstance(cat, str) or not cat.strip() for cat in categories)
    ):
        errors.append("papers store categories must be a non-empty list of strings")

    ack = data.get("acknowledgement")
    if not isinstance(ack, str) or not ack.strip():
        errors.append("papers store lacks arXiv acknowledgement")

    error_text = data.get("error", "")
    if not isinstance(error_text, str):
        errors.append("papers store error field must be a string")
    elif status == "error" and not error_text.strip():
        errors.append("papers error state must record a non-empty error reason")

    items = data.get("items")
    if not isinstance(items, list):
        errors.append("papers store items must be a list")
        return errors

    if status == "error" and items:
        errors.append("papers error state must not carry items")
    elif status == "ok" and type(limit) is int and len(items) > limit:
        errors.append(f"papers store holds {len(items)} items, exceeding limit {limit}")

    for index, entry in enumerate(items):
        if not isinstance(entry, dict):
            errors.append(f"paper {index} is not an object")
            continue
        title = entry.get("title")
        if not isinstance(title, str) or not title.strip():
            errors.append(f"paper {index} lacks a title")
        url = entry.get("url")
        canonical = canonical_abstract_url(url)
        if not isinstance(url, str) or not canonical or url != canonical:
            errors.append(f"paper {index} lacks a canonical HTTPS arXiv abstract URL")
        if "id" in entry:
            expected_id = extract_arxiv_id(canonical)
            if not isinstance(entry.get("id"), str) or not expected_id or entry["id"] != expected_id:
                errors.append(f"paper {index} id does not match its arXiv abstract URL")
        authors = entry.get("authors", "")
        if not isinstance(authors, str):
            errors.append(f"paper {index} authors must be a string")
        published = entry.get("published", "")
        if not isinstance(published, str) or (published != "" and parse_iso_date(published) != published):
            errors.append(f"paper {index} published date must be YYYY-MM-DD or blank")
        primary = entry.get("primary_category", "")
        if not isinstance(primary, str):
            errors.append(f"paper {index} primary_category must be a string")
        cats = entry.get("categories", [])
        if not isinstance(cats, list) or any(not isinstance(c, str) or not c.strip() for c in cats):
            errors.append(f"paper {index} categories must be a list of strings")

    return errors


def query_url(categories: tuple[str, ...] = CATEGORIES, limit: int = MAX_RESULTS) -> str:
    """Build the single arXiv Query API URL for the fixed category slice."""
    terms = "+OR+".join(f"cat:{urllib.parse.quote(cat, safe='.-')}" for cat in categories)
    return (
        f"https://export.arxiv.org/api/query?search_query={terms}"
        f"&sortBy=submittedDate&sortOrder=descending&max_results={int(limit)}"
    )


def _read_lock_timestamp(handle, *, phase: str = "initial") -> float | None:
    try:
        handle.seek(0)
        raw_data = handle.read()
    except (OSError, UnicodeDecodeError) as exc:
        raise RateLimitLockError(
            f"could not read arXiv rate-limit timestamp ({phase}): {exc}",
            phase=phase,
        ) from exc
    if isinstance(raw_data, bytes):
        try:
            raw = raw_data.decode("utf-8").strip()
        except UnicodeDecodeError as exc:
            raise RateLimitLockError(
                f"invalid UTF-8 in arXiv rate-limit timestamp ({phase}): {exc}",
                phase=phase,
            ) from exc
    else:
        raw = raw_data.strip()
    if not raw:
        return None
    try:
        ts = float(raw)
    except ValueError as exc:
        raise RateLimitLockError(
            f"corrupt arXiv rate-limit timestamp ({phase}): {raw!r}",
            phase=phase,
        ) from exc
    if not math.isfinite(ts):
        raise RateLimitLockError(
            f"non-finite arXiv rate-limit timestamp ({phase}): {raw!r}",
            phase=phase,
        )
    return ts


def _write_lock_timestamp(handle, stamp: float, *, phase: str = "initial") -> None:
    if not math.isfinite(stamp):
        raise RateLimitLockError(
            f"non-finite arXiv rate-limit timestamp ({phase}): {stamp!r}",
            phase=phase,
        )
    previous_raw: bytes | None = None
    try:
        handle.seek(0)
        existing = handle.read()
        existing_bytes = existing if isinstance(existing, bytes) else existing.encode("utf-8")
        stripped = existing_bytes.decode("utf-8").strip()
        if not stripped:
            previous_raw = b""
        elif math.isfinite(float(stripped)):
            previous_raw = existing_bytes
    except (OSError, UnicodeDecodeError, ValueError):
        previous_raw = None

    payload = f"{stamp:.6f}\n".encode("ascii")
    try:
        handle.seek(0)
        handle.write(payload)
        handle.truncate(len(payload))
        handle.flush()
        os.fsync(handle.fileno())
    except OSError as exc:
        if previous_raw is not None:
            restore = phase == "initial"
            if not restore:
                try:
                    handle.seek(0)
                    current = handle.read()
                    current_text = (current.decode("utf-8") if isinstance(current, bytes) else current).strip()
                    restore = not (bool(current_text) and math.isfinite(float(current_text)))
                except (OSError, UnicodeDecodeError, ValueError):
                    restore = True
            if restore:
                try:
                    handle.seek(0)
                    if previous_raw:
                        handle.write(previous_raw)
                    handle.truncate(len(previous_raw))
                    handle.flush()
                except OSError:
                    pass
        raise RateLimitLockError(
            f"could not persist arXiv rate-limit timestamp ({phase}): {exc}",
            phase=phase,
        ) from exc


@contextmanager
def _rate_limit_lock(lock_path: str | None):
    """Hold an exclusive local file lock; fail closed if locking is unavailable."""
    target = lock_path if lock_path is not None else os.environ.get("ARXIV_RATE_LIMIT_LOCK", DEFAULT_LOCK_PATH)
    if not isinstance(target, str) or not target.strip():
        raise RateLimitLockError("arXiv rate-limit lock path is empty", phase="initial")
    handle = None
    fd = None
    try:
        parent = os.path.dirname(os.path.abspath(target))
        if parent:
            os.makedirs(parent, exist_ok=True)
        fd = os.open(target, os.O_RDWR | os.O_CREAT, 0o666)
        handle = os.fdopen(fd, "r+b")
        fd = None
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
    except OSError as exc:
        if handle is not None:
            try:
                handle.close()
            except OSError:
                pass
        elif fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        raise RateLimitLockError(
            f"could not acquire arXiv rate-limit lock {target}: {exc}",
            phase="initial",
        ) from exc
    try:
        yield handle
    finally:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        try:
            handle.close()
        except OSError:
            pass


class ArxivRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Redirect handler that caps hops, enforces HTTPS on arXiv hosts and pauses per hop."""

    def __init__(self, wait_fn, *, max_redirects: int = MAX_REDIRECTS):
        super().__init__()
        self._wait_fn = wait_fn
        self._max_redirects = max_redirects
        self.redirects = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self.redirects += 1
        if self.redirects > self._max_redirects:
            raise ArxivFetchError(f"too many redirects ({self.redirects})")
        target = urllib.parse.urljoin(req.full_url, newurl)
        try:
            parsed = urllib.parse.urlsplit(target)
            port = parsed.port
        except ValueError as exc:
            raise ArxivFetchError(f"refused redirect with invalid URL: {target}") from exc
        host = (parsed.hostname or "").lower()
        if parsed.scheme.lower() != "https":
            raise ArxivFetchError(f"refused non-HTTPS redirect: {target}")
        if parsed.username is not None or parsed.password is not None:
            raise ArxivFetchError(f"refused redirect with credentials: {target}")
        if port is not None:
            raise ArxivFetchError(f"refused redirect to non-standard port: {target}")
        if host not in ALLOWED_HOSTS:
            raise ArxivFetchError(f"refused redirect outside arXiv: {target}")
        self._wait_fn()
        redirected = super().redirect_request(req, fp, code, msg, headers, target)
        if redirected is not None:
            redirected.add_unredirected_header("User-Agent", USER_AGENT)
        return redirected


def fetch_xml(
    url: str,
    *,
    timeout: int = TIMEOUT_SECONDS,
    pause: float = MIN_PAUSE_SECONDS,
    opener=None,
    sleeper=time.sleep,
    clock=time.time,
    lock_path: str | None = None,
) -> bytes:
    """Fetch one XML payload over a single serialised local connection with >=3 s spacing."""
    global _LAST_REQUEST_AT

    with _rate_limit_lock(lock_path) as lock_handle:
        def wait_slot(phase: str = "initial") -> None:
            global _LAST_REQUEST_AT
            now = clock()
            last = _LAST_REQUEST_AT
            if lock_handle is not None:
                persisted = _read_lock_timestamp(lock_handle, phase=phase)
                if persisted is not None:
                    last = persisted if last is None else max(last, persisted)
            if last is not None and pause > 0:
                elapsed = now - last
                wait = pause if elapsed < 0 else pause - elapsed
                if wait > 0:
                    sleeper(wait)
            stamp = clock()
            if lock_handle is not None:
                _write_lock_timestamp(lock_handle, stamp, phase=phase)
            _LAST_REQUEST_AT = stamp

        wait_slot("initial")
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        if opener is None:
            handler = ArxivRedirectHandler(lambda: wait_slot("redirect"), max_redirects=MAX_REDIRECTS)
            open_fn = urllib.request.build_opener(handler).open
        else:
            open_fn = opener

        try:
            with open_fn(request, timeout=timeout) as response:
                raw = response.read()
                encoding = ""
                if getattr(response, "headers", None) is not None:
                    encoding = (response.headers.get("Content-Encoding") or "").lower()
        finally:
            done_at = clock()
            _LAST_REQUEST_AT = done_at if _LAST_REQUEST_AT is None else max(_LAST_REQUEST_AT, done_at)
            if lock_handle is not None:
                _write_lock_timestamp(lock_handle, done_at, phase="completion")

    if "gzip" in encoding or raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return raw


def format_authors(names: list[str]) -> str:
    """Format up to three author names, adding 'et al.' when there are more."""
    clean = [" ".join(name.split()) for name in names if name and name.strip()]
    if not clean:
        return ""
    if len(clean) <= 3:
        return ", ".join(clean)
    return ", ".join(clean[:3]) + " et al."


def _is_arxiv_error_entry(entry: ET.Element, title: str) -> str | None:
    """Return an error summary if an Atom entry represents an arXiv API error."""
    entry_id = (entry.findtext(ATOM_NS + "id") or "").strip()
    lower_id = entry_id.lower()
    if (
        lower_id.startswith("http://arxiv.org/api/errors")
        or lower_id.startswith("https://arxiv.org/api/errors")
        or lower_id.startswith("urn:error")
        or title.lower() == "error"
    ):
        summary = " ".join((entry.findtext(ATOM_NS + "summary") or "").split())
        return summary or title or entry_id or "arXiv API error entry"
    return None


def parse_atom(xmlbytes: bytes, limit: int = MAX_RESULTS) -> list[dict]:
    """Parse an arXiv Atom 1.0 feed into normalised paper metadata records."""
    root = ET.fromstring(xmlbytes)
    if root.tag != ATOM_NS + "feed":
        raise ArxivFetchError(f"unexpected XML root element: {root.tag}")

    entries = root.findall(ATOM_NS + "entry")
    if not entries:
        return []

    items: list[dict] = []
    seen_urls: set[str] = set()
    for entry in entries:
        title = " ".join((entry.findtext(ATOM_NS + "title") or "").split())
        err = _is_arxiv_error_entry(entry, title)
        if err is not None:
            raise ArxivFetchError(f"arXiv API error: {err}")

        alt_url = ""
        for link_el in entry.findall(ATOM_NS + "link"):
            if link_el.get("rel") == "alternate" and link_el.get("href"):
                alt_url = canonical_abstract_url(link_el.get("href", ""))
                if alt_url:
                    break
        if not alt_url:
            alt_url = canonical_abstract_url(entry.findtext(ATOM_NS + "id") or "")
        if not title or not alt_url or alt_url in seen_urls:
            continue
        seen_urls.add(alt_url)

        authors = [
            name_el.text or ""
            for author_el in entry.findall(ATOM_NS + "author")
            for name_el in [author_el.find(ATOM_NS + "name")]
            if name_el is not None
        ]
        published = parse_iso_date(entry.findtext(ATOM_NS + "published") or "")
        primary_el = entry.find(ARXIV_NS + "primary_category")
        primary = (primary_el.get("term") or "").strip() if primary_el is not None else ""
        categories = list(dict.fromkeys(
            (cat.get("term") or "").strip()
            for cat in entry.findall(ATOM_NS + "category")
            if (cat.get("term") or "").strip()
        ))
        if not primary and categories:
            primary = categories[0]

        items.append({
            "id": extract_arxiv_id(alt_url),
            "title": title,
            "url": alt_url,
            "authors": format_authors(authors),
            "published": published,
            "primary_category": primary,
            "categories": categories,
            "venue": "arXiv",
        })
        if len(items) >= limit:
            break

    if not items:
        raise ArxivFetchError(f"none of {len(entries)} Atom entries yielded a valid arXiv paper")
    return items


def build_payload(
    items: list[dict],
    fetched: str,
    *,
    status: str = "ok",
    error: str = "",
    categories: tuple[str, ...] = CATEGORIES,
    limit: int = MAX_RESULTS,
) -> dict:
    """Build the JSON document written to papers.json."""
    return {
        "fetched": fetched,
        "status": status,
        "error": error,
        "source": "arXiv Query API",
        "categories": list(categories),
        "limit": int(limit),
        "order": "submittedDate descending",
        "acknowledgement": ACKNOWLEDGEMENT,
        "items": items,
    }


def write_payload_atomic(path: str, payload: dict) -> str:
    """Write JSON atomically via a temporary file in the same directory and os.replace."""
    target = os.path.abspath(path)
    parent = os.path.dirname(target) or "."
    encoded = (json.dumps(payload, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=parent,
            prefix=".papers-",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = handle.name
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise
    return hashlib.sha256(encoded).hexdigest()


def write_payload(path: str, payload: dict) -> str:
    """Write the JSON payload atomically to disk."""
    return write_payload_atomic(path, payload)


def verify_outage_store(
    path: str,
    *,
    now: datetime | None = None,
    max_age_minutes: int = MAX_FUTURE_SKEW_MINUTES,
    proof_path: str | None = None,
    expected_token: str | None = None,
    require_proof: bool = True,
) -> tuple[bool, str]:
    """Verify that path holds a valid, fresh confirmed empty error store from this run."""
    reference = datetime.now(timezone.utc) if now is None else now
    if not os.path.isfile(path):
        return False, f"papers outage store is missing: {path}"
    try:
        with open(path, "rb") as handle:
            raw_bytes = handle.read()
        data = json.loads(raw_bytes.decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        return False, f"papers outage store is unreadable: {exc}"
    errors = validate_papers_data(data, now=reference)
    if errors:
        return False, "; ".join(errors[:5])
    if data.get("status") != "error" or data.get("items") != []:
        return False, f"papers store is not an empty error state (status={data.get('status')!r})"
    fetched_dt = parse_utc_stamp(data.get("fetched"))
    if fetched_dt is None:
        return False, "papers outage store lacks a valid fetched timestamp"
    delta_seconds = (reference - fetched_dt).total_seconds()
    if delta_seconds < -60 or delta_seconds > max_age_minutes * 60:
        return False, f"papers outage store timestamp {data.get('fetched')} is not from the current run"

    if require_proof or proof_path is not None or expected_token is not None:
        if (
            not isinstance(proof_path, str)
            or not proof_path.strip()
            or not isinstance(expected_token, str)
            or not expected_token.strip()
        ):
            return False, "outage verification requires both --outage-proof and --outage-token"
        if not os.path.isfile(proof_path):
            return False, f"papers outage proof is missing: {proof_path}"
        try:
            with open(proof_path, "rb") as handle:
                proof = json.loads(handle.read().decode("utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            return False, f"papers outage proof is unreadable: {exc}"
        if not isinstance(proof, dict):
            return False, "papers outage proof must be an object"
        proof_token = proof.get("token")
        if (
            not isinstance(proof_token, str)
            or not proof_token.isascii()
            or not expected_token.isascii()
            or not hmac.compare_digest(proof_token, expected_token)
        ):
            return False, "papers outage proof token does not match this invocation"
        proof_out = proof.get("out")
        if not isinstance(proof_out, str) or proof_out != os.path.realpath(path):
            return False, "papers outage proof target path does not match"
        if proof.get("fetched") != data.get("fetched"):
            return False, "papers outage proof timestamp does not match papers store"
        proof_sha256 = proof.get("sha256")
        actual_sha256 = hashlib.sha256(raw_bytes).hexdigest()
        if (
            not isinstance(proof_sha256, str)
            or not proof_sha256.isascii()
            or not hmac.compare_digest(proof_sha256, actual_sha256)
        ):
            return False, "papers outage proof digest does not match papers store"
    return True, ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch up to eight newest arXiv cs.AI or cs.LG papers into papers.json."
    )
    parser.add_argument("--out", default=OUT, help="output JSON path (default: papers.json)")
    parser.add_argument("--max-results", type=int, default=MAX_RESULTS,
                        help=f"maximum number of papers to keep (default: {MAX_RESULTS})")
    parser.add_argument("--outage-proof", default=None,
                        help="temporary proof file outside the repo binding an outage write to this invocation")
    parser.add_argument("--outage-token", default=None,
                        help="invocation-specific run token paired with --outage-proof")
    parser.add_argument("--verify-outage", action="store_true",
                        help="verify that --out holds a fresh confirmed empty error store matching --outage-proof and --outage-token")
    args = parser.parse_args(argv)

    has_proof = args.outage_proof is not None
    has_token = args.outage_token is not None
    if has_proof != has_token:
        print("both --outage-proof and --outage-token must be provided together", file=sys.stderr)
        return EXIT_FATAL
    if has_proof and (not args.outage_proof.strip() or not args.outage_token.strip()):
        print("--outage-proof and --outage-token must be non-empty", file=sys.stderr)
        return EXIT_FATAL

    if args.verify_outage:
        ok, reason = verify_outage_store(
            args.out,
            proof_path=args.outage_proof,
            expected_token=args.outage_token,
            require_proof=True,
        )
        if not ok:
            print(f"papers outage verification failed: {reason}", file=sys.stderr)
            return EXIT_FATAL
        return EXIT_OK

    if not (1 <= args.max_results <= MAX_ALLOWED_LIMIT):
        print(f"invalid --max-results: must be between 1 and {MAX_ALLOWED_LIMIT}", file=sys.stderr)
        return EXIT_FATAL

    fetched = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    url = query_url(CATEGORIES, args.max_results)
    try:
        raw = fetch_xml(url)
        items = parse_atom(raw, limit=args.max_results)
    except RateLimitLockError as exc:
        if exc.phase == "initial":
            print(f"arXiv rate-limit lock failed ({exc}); aborted before contacting arXiv", file=sys.stderr)
        else:
            print(
                f"arXiv rate-limit lock failed during {exc.phase} persistence after contacting arXiv ({exc}); "
                f"aborted without updating {args.out}",
                file=sys.stderr,
            )
        return EXIT_FATAL
    except (
        ArxivFetchError,
        urllib.error.URLError,
        urllib.error.HTTPError,
        http.client.HTTPException,
        OSError,
        TimeoutError,
        ET.ParseError,
        ValueError,
        gzip.BadGzipFile,
        zlib.error,
        EOFError,
        LookupError,
    ) as exc:
        error_text = f"{type(exc).__name__}: {exc}"
        payload = build_payload(
            [], fetched, status="error", error=error_text, limit=args.max_results
        )
        try:
            papers_sha256 = write_payload_atomic(args.out, payload)
            if has_proof:
                proof = {
                    "token": args.outage_token,
                    "out": os.path.realpath(args.out),
                    "sha256": papers_sha256,
                    "fetched": fetched,
                }
                write_payload_atomic(args.outage_proof, proof)
        except OSError as write_exc:
            print(
                f"arXiv fetch failed ({error_text}) and could not write outage state/proof: {write_exc}",
                file=sys.stderr,
            )
            return EXIT_FATAL
        print(
            f"arXiv papers unavailable ({error_text}); wrote confirmed empty error state to {args.out}",
            file=sys.stderr,
        )
        return EXIT_CONFIRMED_OUTAGE

    payload = build_payload(
        items, fetched, status="ok", error="", limit=args.max_results
    )
    try:
        write_payload_atomic(args.out, payload)
    except OSError as write_exc:
        print(f"could not write {args.out}: {write_exc}", file=sys.stderr)
        return EXIT_FATAL

    print(f"written: {args.out} ({len(items)} papers from arXiv). Now run: python3 build.py")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
