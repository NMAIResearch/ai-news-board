"""Tests for fetch_papers.py and the arXiv new-papers panel (made-up data, no network)."""
import contextlib
from datetime import datetime, timedelta, timezone
import gzip
import html
import http.client
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.request

import board_checks
import board_page
import build
import daily_publish
import fetch_papers
from page_parts import build_page, context, place, text

ROOT = Path(__file__).resolve().parents[1]

SAMPLE_ATOM = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <title>ArXiv Query</title>
  <entry>
    <id>http://www.arxiv.org/abs/2612.00001v1</id>
    <published>2026-12-24T14:00:00Z</published>
    <title>
      Structured Planning   in
      Sparse Graphs
    </title>
    <author><name>Ada Example</name></author>
    <author><name>Ben Example</name></author>
    <author><name>Cy Example</name></author>
    <author><name>Dee Example</name></author>
    <link href="http://www.arxiv.org/abs/2612.00001v1" rel="alternate" type="text/html"/>
    <arxiv:primary_category term="cs.AI"/>
    <category term="cs.AI"/>
    <category term="cs.LG"/>
  </entry>
  <entry>
    <id>https://arxiv.org/abs/hep-ex/0307015v1</id>
    <published>2026-12-23T23:55:00Z</published>
    <title>Calibration Bounds for Linear Probes</title>
    <author><name>Eli Researcher</name></author>
    <link href="https://arxiv.org/abs/hep-ex/0307015v1" rel="alternate" type="text/html"/>
    <arxiv:primary_category term="cs.LG"/>
    <category term="cs.LG"/>
  </entry>
</feed>
"""

PINNED_FEED_STAMP = "2026-12-24 18:20 UTC"
PINNED_PAPERS_STAMP = "2026-12-24 18:21 UTC"


def pinned_feed(fetched=PINNED_FEED_STAMP):
    return {"fetched": fetched, "items": []}


def sample_payload(fetched=PINNED_PAPERS_STAMP, *, status="ok", error="", items=None):
    if items is None:
        items = [] if status == "error" else fetch_papers.parse_atom(SAMPLE_ATOM, limit=8)
    return fetch_papers.build_payload(items, fetched=fetched, status=status, error=error)


class FakeResponse:
    def __init__(self, body: bytes, headers: dict | None = None):
        self._body = body
        self.headers = headers or {}

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FetchPapersParsingTests(unittest.TestCase):
    def test_parse_atom_normalises_titles_authors_and_canonical_https_links(self):
        items = fetch_papers.parse_atom(SAMPLE_ATOM, limit=8)
        self.assertEqual(len(items), 2)
        first, second = items
        self.assertEqual(first["id"], "2612.00001v1")
        self.assertEqual(first["title"], "Structured Planning in Sparse Graphs")
        self.assertEqual(first["url"], "https://arxiv.org/abs/2612.00001v1")
        self.assertEqual(first["authors"], "Ada Example, Ben Example, Cy Example et al.")
        self.assertEqual(first["published"], "2026-12-24")
        self.assertEqual(first["primary_category"], "cs.AI")
        self.assertEqual(first["categories"], ["cs.AI", "cs.LG"])
        self.assertEqual(second["id"], "hep-ex/0307015v1")
        self.assertEqual(second["url"], "https://arxiv.org/abs/hep-ex/0307015v1")
        self.assertEqual(second["authors"], "Eli Researcher")
        self.assertEqual(second["published"], "2026-12-23")

    def test_parse_atom_enforces_limit_and_rejects_non_atom_root(self):
        self.assertEqual(len(fetch_papers.parse_atom(SAMPLE_ATOM, limit=1)), 1)
        with self.assertRaises(fetch_papers.ArxivFetchError):
            fetch_papers.parse_atom(b"<rss><channel></channel></rss>")

    def test_parse_atom_separates_true_empty_feed_from_api_errors_and_all_invalid_entries(self):
        empty_atom = b'<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom"></feed>'
        self.assertEqual(fetch_papers.parse_atom(empty_atom, limit=8), [])

        error_feeds = (
            b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Error</title>'
            b'<id>http://arxiv.org/api/errors#incorrect_id_format</id><summary>bad query</summary></entry></feed>',
            b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Error</title>'
            b'<id>urn:error</id></entry></feed>',
            b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Foreign only</title>'
            b'<id>https://example.test/abs/2612.00001v1</id></entry></feed>',
        )
        for xml in error_feeds:
            with self.subTest(xml=xml[:70]):
                with self.assertRaises(fetch_papers.ArxivFetchError):
                    fetch_papers.parse_atom(xml, limit=8)

    def test_strict_arxiv_identifier_and_canonical_url_validation(self):
        valid = {
            "http://www.arxiv.org/abs/2612.00001v1": "https://arxiv.org/abs/2612.00001v1",
            "https://arxiv.org/abs/2612.51184": "https://arxiv.org/abs/2612.51184",
            "http://arxiv.org/abs/hep-ex/0307015v2": "https://arxiv.org/abs/hep-ex/0307015v2",
            "https://arxiv.org/abs/math.QA/0102003": "https://arxiv.org/abs/math.QA/0102003",
        }
        for raw, expected in valid.items():
            with self.subTest(valid=raw):
                self.assertEqual(fetch_papers.canonical_abstract_url(raw), expected)

        invalid = (
            "http://www.arxiv.org/abs/2612.00001v1?a=1#frag",
            "https://arxiv.org/abs/2612.00001v1?source=feed",
            "https://arxiv.org/abs/2612.00001v1#top",
            "https://arxiv.org/abs/../pdf/x",
            "https://arxiv.org/abs/2612.00001/../../etc/passwd",
            "https://arxiv.org/pdf/2612.00001v1",
            "https://example.test/abs/2612.00001v1",
            "https://arxiv.org@other.test/abs/2612.00001v1",
            "https://arxiv.org:8443/abs/2612.00001v1",
            "https://arxiv.org:bad/abs/2612.00001v1",
            "https://[bad/abs/2612.00001v1",
            "https://arxiv.org/abs/2612.00001v0",
            "javascript:alert(1)",
            "",
            None,
        )
        for raw in invalid:
            with self.subTest(invalid=raw):
                self.assertEqual(fetch_papers.canonical_abstract_url(raw), "")


class FetchPapersRateLimitAndAtomicTests(unittest.TestCase):
    def test_fetch_xml_persists_pause_across_module_resets_uses_app_agent_and_unpacks_gzip(self):
        with tempfile.TemporaryDirectory() as folder:
            lock_path = str(Path(folder) / "arxiv.lock")
            seen_requests = []
            sleeps = []
            now = [100.0]

            def fake_clock():
                return now[0]

            def fake_sleep(seconds):
                sleeps.append(seconds)
                now[0] += seconds

            def fake_open(req, timeout=None):
                seen_requests.append((req.full_url, req.get_header("User-agent"), timeout))
                return FakeResponse(gzip.compress(SAMPLE_ATOM), {"Content-Encoding": "gzip"})

            with patch.object(fetch_papers, "_LAST_REQUEST_AT", None):
                first = fetch_papers.fetch_xml(
                    fetch_papers.query_url(),
                    opener=fake_open,
                    sleeper=fake_sleep,
                    clock=fake_clock,
                    lock_path=lock_path,
                )
            # Simulate a fresh process by clearing in-memory state after only 1.1 seconds.
            now[0] += 1.1
            with patch.object(fetch_papers, "_LAST_REQUEST_AT", None):
                second = fetch_papers.fetch_xml(
                    fetch_papers.query_url(),
                    opener=fake_open,
                    sleeper=fake_sleep,
                    clock=fake_clock,
                    lock_path=lock_path,
                )

        self.assertEqual(first, SAMPLE_ATOM)
        self.assertEqual(second, SAMPLE_ATOM)
        self.assertEqual(len(sleeps), 1)
        self.assertAlmostEqual(sleeps[0], 1.9, places=5)
        self.assertEqual(seen_requests[0][1], fetch_papers.USER_AGENT)
        self.assertNotIn("Mozilla/", fetch_papers.USER_AGENT)
        self.assertEqual(seen_requests[0][2], fetch_papers.TIMEOUT_SECONDS)

    def test_overlapping_offline_subprocesses_serialise_on_shared_lockfile(self):
        with tempfile.TemporaryDirectory() as folder:
            lock_path = str(Path(folder) / "shared.lock")
            worker = "\n".join([
                "import json, sys, time",
                f"sys.path.insert(0, {str(ROOT)!r})",
                "import fetch_papers",
                "events = {}",
                "class R:",
                "  headers = {}",
                "  def read(self): return b'ok'",
                "  def __enter__(self): return self",
                "  def __exit__(self, *a): return False",
                "def fake_open(req, timeout=None):",
                "  events['start'] = time.time()",
                "  time.sleep(0.08)",
                "  events['end'] = time.time()",
                "  return R()",
                f"fetch_papers.fetch_xml('https://export.arxiv.org/api/query', pause=0.25, opener=fake_open, lock_path={lock_path!r})",
                "print(json.dumps(events))",
            ])
            p1 = subprocess.Popen([sys.executable, "-B", "-c", worker], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            p2 = subprocess.Popen([sys.executable, "-B", "-c", worker], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            out1, err1 = p1.communicate(timeout=15)
            out2, err2 = p2.communicate(timeout=15)
            self.assertEqual(p1.returncode, 0, err1)
            self.assertEqual(p2.returncode, 0, err2)
            t1 = json.loads(out1)
            t2 = json.loads(out2)
            earlier, later = sorted((t1, t2), key=lambda rec: rec["start"])
            self.assertGreaterEqual(later["start"], earlier["end"] + 0.20)

    def test_redirect_handler_pauses_caps_hops_and_rejects_foreign_targets(self):
        waits = []
        handler = fetch_papers.ArxivRedirectHandler(lambda: waits.append(1), max_redirects=2)
        base_req = urllib.request.Request(
            "https://export.arxiv.org/api/query?search_query=cat:cs.AI",
            headers={"User-Agent": fetch_papers.USER_AGENT},
        )
        hop1 = handler.redirect_request(base_req, None, 301, "Moved", {}, "https://arxiv.org/api/query?search_query=cat:cs.AI")
        self.assertEqual(len(waits), 1)
        self.assertEqual(hop1.get_header("User-agent"), fetch_papers.USER_AGENT)
        handler.redirect_request(hop1, None, 302, "Found", {}, "/api/query?search_query=cat:cs.LG")
        self.assertEqual(len(waits), 2)
        with self.assertRaises(fetch_papers.ArxivFetchError):
            handler.redirect_request(hop1, None, 302, "Found", {}, "/api/query?search_query=cat:cs.AI")

        for bad_target in (
            "https://example.test/api/query",
            "http://arxiv.org/api/query",
            "file:///etc/passwd",
            "https://arxiv.org@evil.test/api/query",
            "https://arxiv.org:8443/api/query",
            "https://arxiv.org:bad/api/query",
        ):
            with self.subTest(target=bad_target):
                strict = fetch_papers.ArxivRedirectHandler(lambda: waits.append(1), max_redirects=3)
                with self.assertRaises(fetch_papers.ArxivFetchError):
                    strict.redirect_request(base_req, None, 302, "Found", {}, bad_target)

    def test_rate_limit_lock_fails_closed_before_contacting_arxiv(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            blocker = root / "not-a-dir"
            blocker.write_text("file", encoding="utf-8")
            impossible_lock = str(blocker / "arxiv.lock")
            calls = []

            def fail_if_called(req, timeout=None):
                calls.append(req.full_url)
                return FakeResponse(SAMPLE_ATOM)

            with self.assertRaises(fetch_papers.RateLimitLockError):
                fetch_papers.fetch_xml(fetch_papers.query_url(), opener=fail_if_called, lock_path=impossible_lock)
            self.assertEqual(calls, [])

            # main() with an unwritable lock path exits fatally (1) without contacting arXiv or touching papers.json.
            out = root / "papers.json"
            with patch.dict(os.environ, {"ARXIV_RATE_LIMIT_LOCK": impossible_lock}), \
                    patch.object(urllib.request, "build_opener", side_effect=AssertionError("should not contact arXiv")), \
                    contextlib.redirect_stderr(io.StringIO()):
                rc = fetch_papers.main(["--out", str(out)])
            self.assertEqual(rc, fetch_papers.EXIT_FATAL)
            self.assertFalse(out.exists())

            # Failed flock raises RateLimitLockError before opening a network connection.
            valid_lock = str(root / "valid.lock")
            with patch.object(fetch_papers.fcntl, "flock", side_effect=OSError("flock blocked")):
                with self.assertRaises(fetch_papers.RateLimitLockError):
                    fetch_papers.fetch_xml(fetch_papers.query_url(), opener=fail_if_called, lock_path=valid_lock)
            self.assertEqual(calls, [])

            # Failed timestamp persistence raises RateLimitLockError before opening a network connection
            # and preserves the last usable timestamp on disk.
            Path(valid_lock).write_text("100.000000\n", encoding="utf-8")
            with patch.object(fetch_papers, "_LAST_REQUEST_AT", None), \
                    patch.object(fetch_papers.os, "fsync", side_effect=OSError("fsync failed")):
                with self.assertRaises(fetch_papers.RateLimitLockError) as initial_err:
                    fetch_papers.fetch_xml(
                        fetch_papers.query_url(),
                        opener=fail_if_called,
                        clock=lambda: 105.0,
                        lock_path=valid_lock,
                    )
            self.assertEqual(initial_err.exception.phase, "initial")
            self.assertEqual(calls, [])
            self.assertEqual(Path(valid_lock).read_text(encoding="utf-8"), "100.000000\n")

    def test_corrupt_nonfinite_and_invalid_utf8_lock_files_fail_closed_and_preserve_diagnostics(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            lock_path = root / "corrupt.lock"
            out = root / "papers.json"
            prior_store = b'{"status":"ok","items":[]}\n'
            calls = []

            def fail_if_called(req, timeout=None):
                calls.append(req.full_url)
                return FakeResponse(SAMPLE_ATOM)

            for label, raw_bytes in (
                ("nan", b"nan\n"),
                ("inf", b"inf\n"),
                ("-inf", b"-inf\n"),
                ("overflow-inf", b"1e309\n"),
                ("broken-text", b"not-a-number\n"),
                ("invalid-utf8", b"\xff\xfe"),
            ):
                with self.subTest(lock_content=label):
                    lock_path.write_bytes(raw_bytes)
                    out.write_bytes(prior_store)
                    with patch.object(fetch_papers, "_LAST_REQUEST_AT", None):
                        with self.assertRaises(fetch_papers.RateLimitLockError) as raised:
                            fetch_papers.fetch_xml(
                                fetch_papers.query_url(),
                                opener=fail_if_called,
                                lock_path=str(lock_path),
                            )
                    self.assertEqual(raised.exception.phase, "initial")
                    self.assertEqual(calls, [])

                    err_buf = io.StringIO()
                    with patch.object(fetch_papers, "_LAST_REQUEST_AT", None), \
                            patch.dict(os.environ, {"ARXIV_RATE_LIMIT_LOCK": str(lock_path)}), \
                            patch.object(urllib.request, "build_opener", side_effect=AssertionError("no request expected")), \
                            contextlib.redirect_stderr(err_buf):
                        rc = fetch_papers.main(["--out", str(out)])
                    self.assertEqual(rc, fetch_papers.EXIT_FATAL)
                    self.assertIn("aborted before contacting arXiv", err_buf.getvalue())
                    self.assertEqual(out.read_bytes(), prior_store)

            # Initial persistence failure in main(): 0 opener calls, preserves prior lock timestamp and says before contacting.
            lock_path.write_text("100.000000\n", encoding="utf-8")
            out.write_bytes(prior_store)
            initial_stderr = io.StringIO()
            with patch.object(fetch_papers, "_LAST_REQUEST_AT", None), \
                    patch.dict(os.environ, {"ARXIV_RATE_LIMIT_LOCK": str(lock_path)}), \
                    patch.object(fetch_papers.os, "fsync", side_effect=OSError("initial fsync failed")), \
                    patch.object(urllib.request, "build_opener", side_effect=AssertionError("no request expected")), \
                    contextlib.redirect_stderr(initial_stderr):
                rc_init = fetch_papers.main(["--out", str(out)])
            self.assertEqual(rc_init, fetch_papers.EXIT_FATAL)
            self.assertIn("aborted before contacting arXiv", initial_stderr.getvalue())
            self.assertEqual(lock_path.read_text(encoding="utf-8"), "100.000000\n")
            self.assertEqual(out.read_bytes(), prior_store)

            # Completion (post-contact) persistence failure: 1 opener call, preserves a valid finite lock timestamp,
            # exits fatally, leaves papers.json untouched, and explicitly states after contacting arXiv.
            lock_path.write_text("100.000000\n", encoding="utf-8")
            out.write_bytes(prior_store)
            opener_calls = []
            fsync_count = [0]
            real_fsync = os.fsync

            def fail_second_fsync(fd):
                fsync_count[0] += 1
                if fsync_count[0] >= 2:
                    raise OSError("late completion fsync failed")
                return real_fsync(fd)

            class FakeOpener:
                def open(self, req, timeout=None):
                    opener_calls.append(req.full_url)
                    return FakeResponse(SAMPLE_ATOM)

            late_stderr = io.StringIO()
            with patch.object(fetch_papers, "_LAST_REQUEST_AT", None), \
                    patch.dict(os.environ, {"ARXIV_RATE_LIMIT_LOCK": str(lock_path)}), \
                    patch.object(fetch_papers.os, "fsync", side_effect=fail_second_fsync), \
                    patch.object(urllib.request, "build_opener", return_value=FakeOpener()), \
                    contextlib.redirect_stderr(late_stderr):
                rc_late = fetch_papers.main(["--out", str(out)])
            self.assertEqual(rc_late, fetch_papers.EXIT_FATAL)
            self.assertEqual(len(opener_calls), 1)
            self.assertIn("after contacting arXiv", late_stderr.getvalue())
            self.assertNotIn("aborted before contacting arXiv", late_stderr.getvalue())
            self.assertEqual(out.read_bytes(), prior_store)
            persisted_ts = float(lock_path.read_text(encoding="utf-8").strip())
            self.assertGreater(persisted_ts, 100.0)

            # Direct write failure during completion persistence preserves the prior usable timestamp (no empty truncation).
            class FailingWriteHandle:
                def __init__(self, initial_bytes: bytes):
                    self.buf = initial_bytes

                def seek(self, pos: int):
                    pass

                def read(self) -> bytes:
                    return self.buf

                def write(self, data: bytes):
                    raise OSError("disk full during write")

                def truncate(self, size: int | None = None):
                    self.buf = self.buf[:size] if size is not None else b""

                def flush(self):
                    pass

                def fileno(self) -> int:
                    return 0

            fake_handle = FailingWriteHandle(b"105.000000\n")
            with self.assertRaises(fetch_papers.RateLimitLockError) as write_err:
                fetch_papers._write_lock_timestamp(fake_handle, 105.5, phase="completion")
            self.assertEqual(write_err.exception.phase, "completion")
            self.assertEqual(fake_handle.buf, b"105.000000\n")

    def test_main_exit_codes_atomic_write_and_outage_recovery(self):
        self.assertEqual(fetch_papers.EXIT_CONFIRMED_OUTAGE, 75)
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "papers.json"
            proof = Path(folder) / "outage.proof"
            lock_path = str(Path(folder) / "arxiv.lock")
            with patch.object(fetch_papers, "fetch_xml", return_value=SAMPLE_ATOM), \
                    contextlib.redirect_stdout(io.StringIO()):
                code = fetch_papers.main(["--out", str(out)])
            self.assertEqual(code, fetch_papers.EXIT_OK)
            ok_data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(ok_data["status"], "ok")
            self.assertEqual(len(ok_data["items"]), 2)
            self.assertEqual(list(Path(folder).glob(".papers-*.tmp")), [])

            # --verify-outage requires --outage-proof and --outage-token and rejects healthy status='ok' stores.
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(fetch_papers.main(["--out", str(out), "--verify-outage"]), fetch_papers.EXIT_FATAL)
                self.assertEqual(
                    fetch_papers.main(["--out", str(out), "--verify-outage", "--outage-proof", str(proof), "--outage-token", "tok-ok"]),
                    fetch_papers.EXIT_FATAL,
                )
                self.assertEqual(
                    fetch_papers.main(["--out", str(out), "--outage-proof", str(proof)]),
                    fetch_papers.EXIT_FATAL,
                )

            # Invalid CLI arguments exit 2 (distinct from EXIT_CONFIRMED_OUTAGE=75) without altering papers.json.
            good_bytes = out.read_bytes()
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx_exit:
                    fetch_papers.main(["--bad-argument"])
            self.assertEqual(ctx_exit.exception.code, 2)
            self.assertEqual(out.read_bytes(), good_bytes)

            # Upstream outages (network, IncompleteRead, truncated gzip, unknown XML encoding) all exit 75,
            # atomically replace prior rows with a confirmed empty error store (with no ephemeral token inside
            # papers.json), and bind the temporary proof file to the invocation token and papers.json SHA-256.
            real_fetch = fetch_papers.fetch_xml
            upstream_cases = (
                ("oserror", lambda _url: (_ for _ in ()).throw(OSError("network down"))),
                ("incomplete-read", lambda _url: (_ for _ in ()).throw(http.client.IncompleteRead(b"part", 100))),
                ("truncated-gzip-header", lambda url: real_fetch(url, opener=lambda *a, **kw: FakeResponse(b"\x1f\x8b"), pause=0, lock_path=lock_path)),
                ("truncated-gzip-body", lambda url: real_fetch(url, opener=lambda *a, **kw: FakeResponse(gzip.compress(SAMPLE_ATOM)[:-5]), pause=0, lock_path=lock_path)),
                ("unknown-xml-encoding", lambda _url: b'<?xml version="1.0" encoding="strange_unknown"?><feed/>'),
            )
            for idx, (label, fake_fetch) in enumerate(upstream_cases):
                with self.subTest(outage=label):
                    token = f"run-token-{idx}"
                    proof.write_text("", encoding="utf-8")
                    out.write_bytes(good_bytes)
                    with patch.object(fetch_papers, "fetch_xml", side_effect=fake_fetch), \
                            contextlib.redirect_stderr(io.StringIO()):
                        outage_code = fetch_papers.main([
                            "--out", str(out),
                            "--outage-proof", str(proof),
                            "--outage-token", token,
                        ])
                    self.assertEqual(outage_code, fetch_papers.EXIT_CONFIRMED_OUTAGE)
                    err_data = json.loads(out.read_text(encoding="utf-8"))
                    self.assertEqual(err_data["status"], "error")
                    self.assertEqual(err_data["items"], [])
                    self.assertTrue(err_data["error"])
                    self.assertNotIn("token", err_data)
                    self.assertEqual(board_checks.validate_papers(err_data), 0)
                    self.assertEqual(
                        fetch_papers.main([
                            "--out", str(out),
                            "--verify-outage",
                            "--outage-proof", str(proof),
                            "--outage-token", token,
                        ]),
                        fetch_papers.EXIT_OK,
                    )
                    # Mismatched token, missing proof, and tampered papers.json all fail verification.
                    with contextlib.redirect_stderr(io.StringIO()):
                        self.assertEqual(
                            fetch_papers.main([
                                "--out", str(out),
                                "--verify-outage",
                                "--outage-proof", str(proof),
                                "--outage-token", token + "-other",
                            ]),
                            fetch_papers.EXIT_FATAL,
                        )

            # Tampered papers.json (digest mismatch) fails --verify-outage even with matching token.
            tampered = json.loads(out.read_text(encoding="utf-8"))
            tampered["error"] = "modified after proof"
            fetch_papers.write_payload_atomic(str(out), tampered)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(
                    fetch_papers.main([
                        "--out", str(out),
                        "--verify-outage",
                        "--outage-proof", str(proof),
                        "--outage-token", f"run-token-{len(upstream_cases) - 1}",
                    ]),
                    fetch_papers.EXIT_FATAL,
                )

            # Future (+10 min) and stale (-16 min) outage timestamps both fail verify_outage_store even with matching proof.
            now = datetime(2027, 1, 1, 19, 0, tzinfo=timezone.utc)
            for label, offset_minutes in (("future-10m", 10), ("stale-16m", -16)):
                with self.subTest(timestamp=label):
                    stamp = (now + timedelta(minutes=offset_minutes)).strftime("%Y-%m-%d %H:%M UTC")
                    rec = fetch_papers.build_payload([], stamp, status="error", error="offline")
                    digest = fetch_papers.write_payload_atomic(str(out), rec)
                    fetch_papers.write_payload_atomic(str(proof), {
                        "token": "tok-age",
                        "out": os.path.realpath(str(out)),
                        "sha256": digest,
                        "fetched": stamp,
                    })
                    ok, _ = fetch_papers.verify_outage_store(
                        str(out),
                        now=now,
                        proof_path=str(proof),
                        expected_token="tok-age",
                    )
                    self.assertFalse(ok)

            # Non-ASCII token or digest strings fail verification cleanly without raising TypeError.
            now_stamp = now.strftime("%Y-%m-%d %H:%M UTC")
            valid_err = fetch_papers.build_payload([], now_stamp, status="error", error="offline")
            valid_digest = fetch_papers.write_payload_atomic(str(out), valid_err)
            for label, proof_tok, expected_tok, proof_sha in (
                ("non-ascii-expected-token", "ascii-token", "caf\u00e9-token", valid_digest),
                ("non-ascii-proof-token", "caf\u00e9-token", "ascii-token", valid_digest),
                ("non-ascii-both-tokens", "caf\u00e9-token", "caf\u00e9-token", valid_digest),
                ("non-ascii-proof-digest", "ascii-token", "ascii-token", "caf\u00e9-digest"),
            ):
                with self.subTest(non_ascii=label):
                    fetch_papers.write_payload_atomic(str(proof), {
                        "token": proof_tok,
                        "out": os.path.realpath(str(out)),
                        "sha256": proof_sha,
                        "fetched": now_stamp,
                    })
                    ok, reason = fetch_papers.verify_outage_store(
                        str(out),
                        now=now,
                        proof_path=str(proof),
                        expected_token=expected_tok,
                    )
                    self.assertFalse(ok)
                    self.assertTrue(reason)

            # Fatal write failure exits 1 and leaves the existing file intact.
            before_bytes = out.read_bytes()
            with patch.object(fetch_papers, "fetch_xml", return_value=SAMPLE_ATOM), \
                    patch.object(fetch_papers, "write_payload_atomic", side_effect=OSError("disk full")), \
                    contextlib.redirect_stderr(io.StringIO()):
                fatal_code = fetch_papers.main(["--out", str(out)])
            self.assertEqual(fatal_code, fetch_papers.EXIT_FATAL)
            self.assertEqual(out.read_bytes(), before_bytes)

            # Interrupted atomic write cleans up temporary file and leaves target intact.
            with patch.object(fetch_papers.os, "replace", side_effect=OSError("interrupted")):
                with self.assertRaises(OSError):
                    fetch_papers.write_payload_atomic(str(out), ok_data)
            self.assertEqual(out.read_bytes(), before_bytes)
            self.assertEqual(list(Path(folder).glob(".papers-*.tmp")), [])


class PapersPanelRenderTests(unittest.TestCase):
    def render_with(self, papers, *, feed_fetched=PINNED_FEED_STAMP):
        return build_page(files={"feed_items.json": pinned_feed(feed_fetched), "papers.json": papers})

    def test_papers_render_beside_news_and_in_more_with_rule_date_and_credit(self):
        page = self.render_with(sample_payload())
        aside = page.split('<aside class="side"', 1)[1].split("</aside>", 1)[0]
        shelf = place(page, "more").split('id="papers"', 1)[1].split("</details>", 1)[0]
        for section in (aside, shelf):
            self.assertIn("Structured Planning in Sparse Graphs", section)
            self.assertIn("https://arxiv.org/abs/2612.00001v1", section)
            self.assertIn("Ada Example, Ben Example, Cy Example et al.", section)
            self.assertIn("cs.AI or cs.LG (including cross-lists)", section)
            self.assertIn("No AI model selects, ranks or summarises these papers", section)
            self.assertIn("Thank you to arXiv for use of its open access interoperability.", section)
            self.assertIn("24 December 2026, 18:21 UTC", text(section))
        self.assertIn('href="#papers"', aside)
        self.assertIn("A Google model also made the arXiv new-papers panel, and an OpenAI model reviewed it.", page)

    def test_freshness_states_stale_absent_malformed_future_midnight_empty_and_two_old_stores(self):
        ok_data = sample_payload()
        cases = (
            ("missing", None, PINNED_FEED_STAMP, "2026-12-24 18:22 UTC", "missing"),
            ("error", sample_payload(status="error", error="timeout"), PINNED_FEED_STAMP, "2026-12-24 18:22 UTC", "error"),
            ("stale", sample_payload(fetched="2026-12-23 18:21 UTC"), PINNED_FEED_STAMP, "2026-12-24 18:22 UTC", "stale"),
            ("missing-feed-time", ok_data, "", "2026-12-24 18:22 UTC", "stale"),
            ("bad-paper-time", dict(ok_data, fetched="bad"), PINNED_FEED_STAMP, "2026-12-24 18:22 UTC", "invalid"),
            ("future-vs-build", sample_payload(fetched="2026-12-24 19:00 UTC"), PINNED_FEED_STAMP, "2026-12-24 18:22 UTC", "future"),
            ("future-vs-feed", sample_payload(fetched="2026-12-26 18:21 UTC"), PINNED_FEED_STAMP, "2026-12-26 18:22 UTC", "future"),
            ("midnight-after", sample_payload(fetched="2026-12-25 00:05 UTC"), "2026-12-24 23:55 UTC", "2026-12-25 00:06 UTC", "ok"),
            ("midnight-before-stale", sample_payload(fetched="2026-12-24 23:55 UTC"), "2026-12-25 00:05 UTC", "2026-12-25 00:06 UTC", "stale"),
            ("pre-midnight-stale", sample_payload(fetched="2026-12-30 23:59 UTC"), "2026-12-31 00:01 UTC", "2027-01-02 00:00 UTC", "stale"),
            ("missed-run-later-build", sample_payload(fetched="2026-12-30 18:00 UTC"), "2026-12-31 18:00 UTC", "2027-01-02 00:00 UTC", "stale"),
            ("current-same-day", sample_payload(fetched="2026-12-24 18:21 UTC"), "2026-12-24 18:20 UTC", "2026-12-24 18:22 UTC", "ok"),
            ("standalone-before-evening-sweep", sample_payload(fetched="2027-01-01 16:29 UTC"), "2026-12-31 18:13 UTC", "2027-01-01 17:15 UTC", "ok"),
            ("two-old-stores", sample_payload(fetched="2026-12-20 18:21 UTC"), "2026-12-20 18:20 UTC", "2026-12-24 18:22 UTC", "ok"),
            ("true-empty", sample_payload(items=[]), PINNED_FEED_STAMP, "2026-12-24 18:22 UTC", "empty"),
        )
        for label, papers, feed_stamp, built_stamp, expected in cases:
            with self.subTest(case=label):
                ctx = context(fetched=feed_stamp, built=built_stamp) | {"papers": papers}
                status, items, _ = board_page.papers_state(ctx)
                self.assertEqual(status, expected)
                aside = board_page.beside(ctx)
                shelf = board_page.papers_shelf(ctx)
                for view in (aside, shelf):
                    self.assertIn("cs.AI or cs.LG (including cross-lists)", view)
                    self.assertIn(fetch_papers.ACKNOWLEDGEMENT, view)
                    self.assertNotIn("Today's", text(view))
                if expected != "ok":
                    self.assertEqual(items, [])
                    self.assertNotIn("Structured Planning in Sparse Graphs", aside)
                    self.assertNotIn("Structured Planning in Sparse Graphs", shelf)
                if expected == "empty":
                    self.assertIn("No new AI papers were returned by arXiv", text(aside))
                    self.assertIn("No new AI papers were returned by arXiv", text(shelf))
                if label == "two-old-stores":
                    self.assertIn("Snapshot list fetched 20 December 2026, 18:21 UTC (matching the 20 December 2026 feed).", text(aside))
                    self.assertIn("(snapshot)", text(shelf))
                    self.assertIn('data-ts="2026-12-20T18:21:00Z"', aside)
                if label == "current-same-day":
                    self.assertIn("List fetched 24 December 2026, 18:21 UTC", text(aside))
                    self.assertIn('data-ts="2026-12-24T18:21:00Z">24 December 2026, 18:21 UTC', aside)
                    self.assertNotIn("Snapshot", text(aside))

    def test_escaping_and_canonical_link_rejection_in_both_views(self):
        bad = '<script>alert(1)</script><b>BAD</b>'
        payload = sample_payload(
            items=[{
                "id": "2612.00001v1",
                "title": bad + "T",
                "url": "https://arxiv.org/abs/2612.00001v1",
                "authors": bad + "A",
                "published": "2026-12-24",
                "primary_category": bad + "P",
                "categories": [bad + "C"],
                "venue": "arXiv",
            }]
        )
        payload["categories"] = [bad + "R"]
        payload["acknowledgement"] = bad + "K"
        page = self.render_with(payload)
        aside = page.split('<aside class="side"', 1)[1].split("</aside>", 1)[0]
        shelf = place(page, "more").split('id="papers"', 1)[1].split("</details>", 1)[0]
        escaped = html.escape(bad, quote=True)
        for section in (aside, shelf):
            self.assertNotIn(bad, section)
            self.assertIn(escaped + "T", section)
            self.assertIn(escaped + "A", section)
            self.assertIn(escaped + "R", section)
            self.assertIn(escaped + "K", section)
        self.assertIn(escaped + "P", aside)
        self.assertIn(escaped + "C", shelf)

        self.assertEqual(
            board_page.paper_link({"title": "<b>Paper</b>", "url": "http://www.arxiv.org/abs/2612.00001v1"}),
            '<a href="https://arxiv.org/abs/2612.00001v1" target="_blank" rel="noopener noreferrer">&lt;b&gt;Paper&lt;/b&gt;</a>',
        )
        for bad_url in (
            "javascript:alert(1)",
            "https://example.test/abs/2612.00001v1",
            "https://arxiv.org/abs/../pdf/x",
            "https://arxiv.org@other.test/abs/2612.00001v1",
            "http://www.arxiv.org/abs/2701.00001v1?a#b",
        ):
            with self.subTest(url=bad_url):
                bad_payload = sample_payload()
                bad_payload["items"][0]["url"] = bad_url
                page_bad = self.render_with(bad_payload)
                self.assertNotIn(bad_url, page_bad)
                self.assertEqual(board_page.paper_link({"title": "Paper", "url": bad_url}), "Paper")
                with self.assertRaises(board_checks.BoardIntegrityError):
                    board_checks.validate_papers(bad_payload, now=datetime(2026, 12, 24, 18, 22, tzinfo=timezone.utc))

    def test_partial_json_and_bad_limit_build_unavailable_while_gate_fails_closed(self):
        # Partial JSON, JSON null, unhashable status, and malformed URL ports must never crash
        # build.py, while board_checks rejects every invalid file present on disk.
        now = datetime(2026, 12, 24, 18, 22, tzinfo=timezone.utc)
        for label, raw_bytes in (
            ("partial-json", b'{"items":['),
            ("json-null", b"null"),
            ("empty-object", b"{}"),
            ("empty-list", b"[]"),
            ("invalid-utf8", b"\xff\xfe"),
        ):
            with self.subTest(raw=label):
                with tempfile.TemporaryDirectory() as folder:
                    root = Path(folder)
                    (root / "papers.json").write_bytes(raw_bytes)
                    with patch.object(build, "HERE", str(root)):
                        loaded = build.read_papers()
                    page = self.render_with(loaded)
                    aside = page.split('<aside class="side"', 1)[1].split("</aside>", 1)[0]
                    self.assertIn("could not be fetched", text(aside))
                    self.assertIn("cs.AI or cs.LG (including cross-lists)", aside)

        for label, bad_payload in (
            ("unhashable-status-list", dict(sample_payload(), status=[])),
            ("unhashable-status-dict", dict(sample_payload(), status={})),
            ("malformed-url-port", sample_payload(items=[dict(sample_payload()["items"][0], url="https://arxiv.org:bad/abs/2612.00001v1")])),
            ("limit-string", dict(sample_payload(), limit="broken")),
            ("limit-zero", dict(sample_payload(), limit=0)),
            ("limit-negative", dict(sample_payload(), limit=-1)),
            ("limit-bool", dict(sample_payload(), limit=True)),
            ("limit-over-max", dict(sample_payload(), limit=99)),
        ):
            with self.subTest(payload=label):
                with self.assertRaises(board_checks.BoardIntegrityError):
                    board_checks.validate_papers(bad_payload, now=now)
                page_bad = self.render_with(bad_payload)
                aside = page_bad.split('<aside class="side"', 1)[1].split("</aside>", 1)[0]
                shelf = place(page_bad, "more").split('id="papers"', 1)[1].split("</details>", 1)[0]
                self.assertIn("could not be fetched", text(aside))
                self.assertIn("could not be fetched", text(shelf))

        # Verify build.py exits 0 with unavailable notice while board_checks.py fails closed (exit 1,
        # BoardIntegrityError) on both JSON null and invalid UTF-8 bytes in papers.json.
        for label, raw_bytes in (("json-null", b"null\n"), ("invalid-utf8", b"\xff\xfe")):
            with self.subTest(subprocess_case=label), tempfile.TemporaryDirectory() as folder:
                work = Path(folder) / "work"
                shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__", "tests"))
                (work / "papers.json").write_bytes(raw_bytes)
                build_res = subprocess.run(
                    [sys.executable, "-B", str(work / "build.py")],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertEqual(build_res.returncode, 0, build_res.stderr)
                built_html = (work / "index.html").read_text(encoding="utf-8")
                shelf = built_html.split('id="papers"', 1)[1].split("</details>", 1)[0]
                self.assertIn("could not be fetched", text(shelf))
                self.assertEqual(shelf.count("https://arxiv.org/abs/"), 0)

                gate_res = subprocess.run(
                    [sys.executable, "-B", str(work / "board_checks.py")],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                self.assertNotEqual(gate_res.returncode, 0)
                self.assertIn("BoardIntegrityError", gate_res.stderr)

    def test_render_fixtures_survive_future_checked_in_feed_date(self):
        real_load = build.load_json

        def later_feed(path):
            data = real_load(path)
            if Path(path).name == "feed_items.json":
                data = dict(data, fetched="2027-01-02 00:00 UTC")
            return data

        with patch.object(build, "load_json", side_effect=later_feed):
            page = self.render_with(sample_payload())
        aside = page.split('<aside class="side"', 1)[1].split("</aside>", 1)[0]
        self.assertIn("Structured Planning in Sparse Graphs", aside)


class PapersOutagePublicationTests(unittest.TestCase):
    def run_refresh_with_papers_rc(self, papers_rc: int, *, verify_rc: int = 0):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copy(ROOT / "refresh.sh", root / "refresh.sh")
            tools = root / "tools"
            tools.mkdir()
            python_stub = (
                "#!/bin/sh\n"
                f'echo "ran $1 $2" >> "{root}/ran"\n'
                f'if [ "$1" = "fetch_papers.py" ] && [ "$2" = "--verify-outage" ]; then exit {verify_rc}; fi\n'
                f'if [ "$1" = "fetch_papers.py" ]; then exit {papers_rc}; fi\n'
                "exit 0\n"
            )
            (tools / "python3").write_text(python_stub, encoding="utf-8")
            (tools / "python3").chmod(0o755)
            for name, body in (("curl", "exit 7"), ("git", "exit 128")):
                (tools / name).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
                (tools / name).chmod(0o755)
            result = subprocess.run(
                ["bash", str(root / "refresh.sh")],
                capture_output=True,
                text=True,
                timeout=30,
                env={"PATH": f"{tools}:{os.environ['PATH']}", "HOME": folder},
            )
            return result, (root / "ran").read_text(encoding="utf-8").splitlines()

    def test_refresh_sh_warns_only_on_verified_outage_and_halts_otherwise(self):
        outage_res, outage_ran = self.run_refresh_with_papers_rc(fetch_papers.EXIT_CONFIRMED_OUTAGE, verify_rc=0)
        self.assertEqual(outage_res.returncode, 0, outage_res.stdout)
        self.assertIn("ran fetch_papers.py --verify-outage", outage_ran)
        self.assertIn("ran build.py ", outage_ran)
        self.assertIn("arXiv papers unavailable", outage_res.stdout)
        self.assertIn("Done.", outage_res.stdout)
        self.assertFalse(any(line.lstrip().startswith("!") for line in outage_res.stdout.splitlines()))

        # Unverified exit 75 (no fresh empty error store), argparse exit 2, and fatal exit 1 all halt.
        for label, rc, v_rc in (
            ("unverified-75", fetch_papers.EXIT_CONFIRMED_OUTAGE, 1),
            ("argparse-2", 2, 0),
            ("fatal-1", fetch_papers.EXIT_FATAL, 0),
        ):
            with self.subTest(case=label):
                res, ran = self.run_refresh_with_papers_rc(rc, verify_rc=v_rc)
                self.assertEqual(res.returncode, 1)
                self.assertIn("ran build.py ", ran)
                self.assertNotIn("Done.", res.stdout)
                self.assertIn("arXiv papers fetch failed", res.stdout)
                self.assertTrue(any(line.lstrip().startswith("!") for line in res.stdout.splitlines()))

    def test_refresh_sh_outage_proof_rejects_repeat_no_write_and_accepts_genuine_write(self):
        # End-to-end shell test against the real fetch_papers.py --verify-outage and build.py.
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder) / "work"
            tmp_dir = Path(folder) / "tmp"
            tmp_dir.mkdir()
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__", "tests"))
            # Pin feed_items.json["fetched"] in the temp copy to now UTC so recovery rendering stays date-independent.
            feed_file = work / "feed_items.json"
            feed_obj = json.loads(feed_file.read_text(encoding="utf-8"))
            feed_obj["fetched"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            feed_file.write_text(json.dumps(feed_obj), encoding="utf-8")

            sample_xml = Path(folder) / "sample.xml"
            sample_xml.write_bytes(SAMPLE_ATOM)
            driver = Path(folder) / "stub_fetch.py"
            driver.write_text(
                "\n".join([
                    "import pathlib, sys, unittest.mock",
                    f"sys.path.insert(0, {str(work)!r})",
                    "import fetch_papers",
                    "mode = sys.argv[1]",
                    "args = sys.argv[2:]",
                    "if mode == 'genuine-outage':",
                    "    p = unittest.mock.patch.object(fetch_papers, 'fetch_xml', side_effect=OSError('offline'))",
                    "else:",
                    f"    raw = pathlib.Path({str(sample_xml)!r}).read_bytes()",
                    "    p = unittest.mock.patch.object(fetch_papers, 'fetch_xml', return_value=raw)",
                    "with p:",
                    "    raise SystemExit(fetch_papers.main(args))",
                ]) + "\n",
                encoding="utf-8",
            )

            tools = Path(folder) / "tools"
            tools.mkdir()

            def make_python_stub(mode: str) -> None:
                stub = (
                    "#!/bin/sh\n"
                    'if [ "$1" = "fetch_papers.py" ]; then\n'
                    '  if [ "${2:-}" = "--verify-outage" ]; then\n'
                    f'    exec "{sys.executable}" -B "$@"\n'
                    "  fi\n"
                    f'  if [ "{mode}" = "repeat-no-write" ]; then exit 75; fi\n'
                    "  shift\n"
                    f'  exec "{sys.executable}" -B "{driver}" "{mode}" "$@"\n'
                    'elif [ "$1" = "build.py" ]; then\n'
                    f'  exec "{sys.executable}" -B "$@"\n'
                    "fi\n"
                    "exit 0\n"
                )
                (tools / "python3").write_text(stub, encoding="utf-8")
                (tools / "python3").chmod(0o755)

            for name, body in (("curl", "exit 7"), ("git", "exit 128")):
                (tools / name).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
                (tools / name).chmod(0o755)

            env = {"PATH": f"{tools}:{os.environ['PATH']}", "HOME": folder, "TMPDIR": str(tmp_dir)}

            # 1. Genuine outage write for this run token passes --verify-outage and continues.
            make_python_stub("genuine-outage")
            res_outage = subprocess.run(["bash", str(work / "refresh.sh"), "--no-label"], capture_output=True, text=True, timeout=30, env=env)
            self.assertEqual(res_outage.returncode, 0, res_outage.stdout + res_outage.stderr)
            self.assertIn("arXiv papers unavailable", res_outage.stdout)
            self.assertFalse(any(line.lstrip().startswith("!") for line in res_outage.stdout.splitlines()))
            self.assertEqual(list(tmp_dir.glob("nmai-papers-outage.*")), [])
            outage_store = json.loads((work / "papers.json").read_text(encoding="utf-8"))
            self.assertEqual(outage_store["status"], "error")
            self.assertNotIn("token", outage_store)

            # 2. Immediate back-to-back simulated exit 75 with NO write for the new token is rejected.
            make_python_stub("repeat-no-write")
            res_repeat = subprocess.run(["bash", str(work / "refresh.sh"), "--no-label"], capture_output=True, text=True, timeout=30, env=env)
            self.assertEqual(res_repeat.returncode, 1, res_repeat.stdout + res_repeat.stderr)
            self.assertIn("arXiv papers fetch failed", res_repeat.stdout)
            self.assertTrue(any(line.lstrip().startswith("!") for line in res_repeat.stdout.splitlines()))
            self.assertEqual(list(tmp_dir.glob("nmai-papers-outage.*")), [])

            # 3. Healthy recovery writes papers.json and renders paper links cleanly.
            make_python_stub("recovery")
            res_ok = subprocess.run(["bash", str(work / "refresh.sh"), "--no-label"], capture_output=True, text=True, timeout=30, env=env)
            self.assertEqual(res_ok.returncode, 0, res_ok.stdout + res_ok.stderr)
            self.assertIn("Done.", res_ok.stdout)
            self.assertEqual(list(tmp_dir.glob("nmai-papers-outage.*")), [])
            panel = (work / "index.html").read_text(encoding="utf-8").split('id="papers"', 1)[1].split("</details>", 1)[0]
            self.assertEqual(panel.count("https://arxiv.org/abs/"), 2)

    def test_daily_publish_preflight_outage_and_recovery_flow(self):
        for patterns in (daily_publish.PRE_SWEEP_PATTERNS, daily_publish.PUBLISH_PATTERNS):
            self.assertEqual(daily_publish.require_allowed(["papers.json"], patterns, "test"), ["papers.json"])

        now = datetime(2026, 12, 24, 18, 22, tzinfo=timezone.utc)
        outage_store = sample_payload(status="error", error="URLError: offline")
        healthy_store = sample_payload(status="ok")
        self.assertEqual(board_checks.validate_papers(outage_store, now=now), 0)
        self.assertEqual(board_checks.validate_papers(healthy_store, now=now), 2)

        # Simulated publish on verified outage succeeds through refresh + gates, then recovers;
        # unverified exit 75, argparse exit 2 and fatal exit 1 halt publication.
        phases = (
            ("outage", self.run_refresh_with_papers_rc(fetch_papers.EXIT_CONFIRMED_OUTAGE, verify_rc=0)[0], False),
            ("recovery", self.run_refresh_with_papers_rc(fetch_papers.EXIT_OK)[0], False),
            ("unverified-75", self.run_refresh_with_papers_rc(fetch_papers.EXIT_CONFIRMED_OUTAGE, verify_rc=1)[0], True),
            ("argparse-2", self.run_refresh_with_papers_rc(2, verify_rc=0)[0], True),
            ("fatal", self.run_refresh_with_papers_rc(fetch_papers.EXIT_FATAL)[0], True),
        )

        for label, res, should_fail in phases:
            with self.subTest(phase=label):
                def fake_run(args, **kwargs):
                    if args == ["bash", "refresh.sh"]:
                        return res
                    return subprocess.CompletedProcess(args=args, returncode=0, stdout="", stderr="")

                with patch.object(daily_publish, "check_repository_start", return_value=["papers.json"]), \
                        patch.object(daily_publish, "run", side_effect=fake_run), \
                        patch.object(daily_publish, "changed_paths", return_value=["papers.json", "index.html"]), \
                        patch.object(daily_publish, "run_gates"), \
                        patch.object(daily_publish, "verify_pages"):
                    if should_fail:
                        with self.assertRaises(daily_publish.PublishError):
                            daily_publish.publish()
                    else:
                        daily_publish.publish()


if __name__ == "__main__":
    unittest.main()
