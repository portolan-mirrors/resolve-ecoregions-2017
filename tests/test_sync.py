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


# --- archive_current, offline: download and the row comparison are stubbed ---
import tempfile  # noqa: E402

WANT = "1220" + "a" * 64


def run_archive(responses: dict, same: bool) -> tuple[str | None, list[str]]:
    """Run archive_current against a temporary collection.json. `responses`
    maps a URL suffix to the multihash the stubbed download returns (None is
    a 404). Returns (SystemExit message or None, URLs fetched)."""
    fetched: list[str] = []
    saved = (sync.CATALOG, sync.download, sync.same_rows)
    with tempfile.TemporaryDirectory() as d:
        cat = Path(d) / "catalog"
        (cat / eco.CID).mkdir(parents=True)
        (cat / eco.CID / "collection.json").write_text(json.dumps(
            {"assets": {"data": {"file:checksum": WANT}}}))

        def fake_download(url: str, dest: Path):
            fetched.append(url)
            for suffix, digest in responses.items():
                if url.endswith(suffix):
                    if digest is not None:
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        dest.write_bytes(b"x")
                    return digest
            raise AssertionError(url)

        sync.CATALOG, sync.download = cat, fake_download
        sync.same_rows = lambda a, b: same
        try:
            path = sync.archive_current("2026-12-25T040000Z", Path(d) / "stage",
                                        Path(d) / "rebuilt.parquet")
            msg = None
            check(path.name == "2026-12-25T040000Z.parquet"
                  and path.parent.name == "versions", "the archive is staged under versions/")
        except SystemExit as exc:
            msg = str(exc)
        finally:
            sync.CATALOG, sync.download, sync.same_rows = saved
    return msg, fetched


cur = f"/{eco.CID}/{eco.CID}.parquet"
arc = f"/{eco.CID}/versions/2026-12-25T040000Z.parquet"
msg, got = run_archive({cur: WANT}, same=False)
check(msg is None and len(got) == 1, "a published file that matches its checksum is archived")
msg, got = run_archive({cur: "1220" + "b" * 64, arc: WANT}, same=True)
check(msg is None and got[-1].endswith(arc),
      "when the bucket already serves the rebuilt rows, the earlier archive is reused")
msg, got = run_archive({cur: "1220" + "b" * 64, arc: "1220" + "c" * 64}, same=True)
check(msg is not None, "a resumed archive with the wrong checksum stops the run")
msg, got = run_archive({cur: "1220" + "b" * 64}, same=False)
check(msg is not None and len(got) == 1, "a published file with other rows stops the run")
msg, got = run_archive({cur: None}, same=False)
check(msg is not None, "a missing published file stops the run")

if failures:
    raise SystemExit(1)
