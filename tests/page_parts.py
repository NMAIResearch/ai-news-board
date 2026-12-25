"""Parts of the page for the tests: the whole page from the board's own data, or one row or place from made-up data.

The scripts of the page run in Node.js on a small document of their own (page_dom.js), on the real page and not on a stand-in.
"""
import contextlib
import datetime as dt
import functools
import html
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import board_page
import build
from board_checks import SHELF_STORES, evaluated_alert_priority, has_valid_alert_evaluation, validate_regulatory_alerts

ROOT = Path(build.HERE)
NODE = shutil.which("node")
DOM = Path(__file__).with_name("page_dom.js")


def context(**given):
    """What build.main() hands to the page, with nothing in it."""
    base = {"build": build, "plain": False, "built": "2026-12-24 18:22 UTC", "today": dt.date(2026, 12, 24), "fetched": "", "items": [],
            "incoming": [], "reviewed": [], "registry": {}, "tier_map": {}, "kinds": {}, "ev": {}, "spans": None, "mk": {}, "tmap": {},
            "documents": [], "records": 0, "priority": evaluated_alert_priority, "valid": has_valid_alert_evaluation, "health": {},
            "releases": {}, "owner_note": "", "primary": [], "trends": {}, "harnesses": {}, "registers": {}, "upcoming": {},
            "government": {}, "government_date": None, "watch_html": "", "watch_date": "2026-11-17", "days": {}}
    unknown = set(given) - set(base)
    if unknown:
        raise TypeError(f"the page takes no {', '.join(sorted(unknown))}")
    return base | given


def item(**changes):
    base = {"headline": "Example", "denominator_stated": "N", "entity": "", "sources": [
        {"name": "press.example", "url": "https://press.example/a", "source_type": "trade-press", "source_tier": 3}]}
    return base | changes


def news_row(it, **given):
    return board_page.news_row(it, context(**given))


def rules(alerts=(), health=None):
    """The rules as the page shows them. Records that the build would refuse are refused here too."""
    alerts = list(alerts)
    if alerts:
        validate_regulatory_alerts(alerts)
    return board_page.rules_place(context(documents=build.newest_per_document(alerts), records=len(alerts), health=health or {}))


def build_page(plain=False, files=None):
    """build.main() on the board's own data. files maps the name of a data file to what stands in for it; None takes it away."""
    files, real, there = files or {}, build.load_json, build.os.path.isfile
    load = lambda path: files[Path(path).name] if Path(path).name in files else real(path)
    exists = lambda path: files[Path(path).name] is not None if Path(path).name in files else there(path)
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "index.html"
        with (patch.object(build, "OUT", str(output)), patch("sys.argv", ["build.py"] + (["--plain"] if plain else [])),
              patch.object(build, "load_json", side_effect=load), patch.object(build.os.path, "isfile", side_effect=exists),
              contextlib.redirect_stdout(io.StringIO())):
            build.main()
        return output.read_text(encoding="utf-8")


@functools.lru_cache(maxsize=2)
def render_page(plain=False):
    return build_page(plain)


def place(page, name):
    """One of the four places of the page, and only that."""
    return page.split(f'<section class="place" id="{name}"', 1)[1].split('<section class="place"', 1)[0].split('<footer class="foot">', 1)[0]


def text(markup):
    """What a reader sees: no tags, no entities, one blank between words."""
    markup = re.sub(r"<(script|style)\b.*?</\1>", " ", markup, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", markup))).strip()


def stored(name):
    """A data file of the board. One that is missing this evening counts as empty, as it does on the page; the gate names it."""
    path = ROOT / name
    return {} if name in SHELF_STORES and not path.is_file() else json.loads(path.read_text(encoding="utf-8"))


def in_browser(page, steps, **world):
    """Run the page's own scripts, then steps, whose return value comes back. world: hash, dark, stored, now, market."""
    done = subprocess.run([NODE, str(DOM)], input=json.dumps({"page": page, "steps": steps, "world": world}), capture_output=True, text=True, timeout=30)
    if done.returncode:
        raise AssertionError(done.stderr[-2000:])
    return json.loads(done.stdout)
