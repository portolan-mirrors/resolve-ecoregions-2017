#!/usr/bin/env python3
"""Offline checks of tools/sync.py's change detection and state file.

No network: the probe itself is exercised by the scheduled workflow.

    python3 tests/test_sync.py
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import ecoregions as eco  # noqa: E402
import sync  # noqa: E402

state = json.loads((ROOT / "tools" / "upstream.json").read_text())
report = json.loads((ROOT / "tools" / "build_report.json").read_text())
failures = []


def check(cond: bool, msg: str) -> None:
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        failures.append(msg)


for key in ("zip", "landing_zip_links", "landing_states_cc_by_4", "synced", "checked",
            "data_synced"):
    check(key in state, f"upstream.json has {key}")
check(state["zip"]["url"] == eco.ZIP_URL, "upstream.json tracks the pinned zip")
check(state["zip"]["etag"] == report["_source"]["zip_md5"],
      "the recorded ETag is the MD5 of the zip the build used")
check(state["zip"]["content_length"] == report["_source"]["zip_size"],
      "the recorded size is the size of the zip the build used")

check(sync.compare(state, copy.deepcopy(state)) == (False, []), "an identical probe is no change")
for field, value in (("etag", "different"), ("last_modified", "2030-01-01T00:00:00Z"),
                     ("content_length", 1)):
    new = copy.deepcopy(state)
    new["zip"][field] = value
    check(sync.compare(state, new) == (True, []), f"a new {field} is a change")

link = "https://storage.googleapis.com/teow2016/Ecoregions2030.zip"
new = copy.deepcopy(state)
new["landing_zip_links"].append(link)
check(sync.compare(state, new) == (False, [link]), "a new zip link is reported, not ingested")
new = copy.deepcopy(state)
new["landing_zip_links"] = []
check(sync.compare(state, new) == (False, []), "a removed link alone is no change")

check(sync.ZIP_LINK.fullmatch(eco.ZIP_URL) is not None, "the link pattern matches the zip")
page = 'Ecoregions 2017 &copy; Licensed under <a href="https://creativecommons.org/licenses/by/4.0/">CC-BY 4.0</a>'
check(sync.LICENCE_TEXT.search(page) is not None, "the licence pattern matches the site's markup")
check(sync.LICENCE_TEXT.search(page.replace("CC-BY 4.0", "CC-BY-NC 4.0")) is None,
      "a changed licence statement does not match")
check(sync.version_label("2026-12-25T04:00:00Z") == "2026-12-25T040000Z",
      "archive labels keep the time of day")

if failures:
    raise SystemExit(1)
