#!/usr/bin/env python3
"""Keep the mirror in step with RESOLVE's Ecoregions2017.zip.

Ecoregions 2017 is a fixed release: the zip was last modified upstream on
2019-05-07. So the job is cheap and almost always does nothing.

probe (every run: one HEAD of the zip and one GET of the landing page, ~30 KB)
    HEAD the zip (ETag, which Google Cloud Storage sets to the MD5 of the
    file, Last-Modified, Content-Length). GET the Ecoregions 2017 site and
    list the zip links on it, and check that it still says "Licensed under
    CC-BY 4.0". Compare with tools/upstream.json.

    unchanged   -> exit 0, changed=false.
    zip changed -> changed=probe; the rebuild step runs.
    new link    -> the site offers a different zip, which means a new
                   release. It is never ingested automatically: the run
                   exits 2, the report job opens an issue, and a person
                   decides. Rerun with --accept-new-links to record it.
    licence     -> the licence statement is gone or changed: exit 2 for a
                   person to review. Nothing is published.

rebuild (only when the zip changed, or with --force)
    1. tools/build_data.py --fresh into the work dir. Its guards stop the run
       when the new zip's counts differ from tools/ecoregions.py EXPECTED, so
       a changed release is reviewed by a person.
    2. Compare the order-independent row hash with tools/build_report.json.
       Equal: the zip was re-uploaded without a data change. Record the check,
       regenerate the metadata (source checksum) and publish no data
       (changed=metadata).
    3. Otherwise download the published GeoParquet, check it against the
       file:checksum in collection.json, and stage it as
       versions/<previous data sync time>.parquet (never replaced).
    4. tools/make_catalog.py with the new files, then tools/thumbnail.py if a
       chiitiler server is up (the previous image stays otherwise).
    5. Stage the files to publish, hard-linked: the archive under
       <work>/stage-archive, the new data files under <work>/stage-data. The
       workflow uploads the archive first, the new data next and the
       metadata last.

    On a failure the generated catalog files, the build report and
    upstream.json are restored, so a retry sees the same change. `synced` in
    upstream.json is the metadata revision (every publish); `data_synced` is
    the last data change.

    python3 tools/sync.py --probe-only           # what changed upstream
    python3 tools/sync.py --work ../resolve-ecoregions-2017-work [--force] [--dry-run]

In GitHub Actions it writes `changed=` to $GITHUB_OUTPUT: `false` (nothing to
do), `probe` (from --probe-only: run the rebuild), `metadata` (publish and
commit metadata only) or `true` (publish archive, data and metadata).
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ecoregions as eco  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "tools" / "upstream.json"
REPORT = ROOT / "tools" / "build_report.json"
CATALOG = ROOT / "catalog"
PUBLIC = "https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017"
ZIP_LINK = re.compile(r"https://storage\.googleapis\.com/teow2016/[A-Za-z0-9._/-]+\.zip")
LICENCE_TEXT = re.compile(r"Licensed under\s*(?:<[^>]*>\s*)*CC-BY 4\.0")
DATA_FILES = ["ecoregions.parquet", "ecoregions.pmtiles", "biomes.parquet", "realms.parquet",
              "nnh.parquet"]


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def http(url: str, method: str = "GET"):
    req = urllib.request.Request(url, method=method, headers={
        "User-Agent": eco.USER_AGENT, "Accept-Encoding": "gzip"})
    return urllib.request.urlopen(req, timeout=120)


def page_text(r) -> str:
    body = r.read()
    if r.headers.get("Content-Encoding") == "gzip":
        body = gzip.decompress(body)
    return body.decode("utf-8", "replace")


def probe() -> dict:
    with http(eco.ZIP_URL, "HEAD") as r:
        h = r.headers
        lm = dt.datetime.strptime(h["Last-Modified"], "%a, %d %b %Y %H:%M:%S %Z")
        zip_state = {"url": eco.ZIP_URL, "etag": h["ETag"].strip('"'),
                     "last_modified": lm.strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "content_length": int(h["Content-Length"])}
    with http(eco.LANDING) as r:
        page = page_text(r)
    return {"zip": zip_state,
            "landing_zip_links": sorted(set(ZIP_LINK.findall(page))),
            "landing_states_cc_by_4": bool(LICENCE_TEXT.search(page))}


def output(**kv) -> None:
    gh = os.environ.get("GITHUB_OUTPUT")
    for k, v in kv.items():
        print(f"{k}={v}")
        if gh:
            with open(gh, "a") as f:
                f.write(f"{k}={v}\n")


def compare(old: dict, new: dict) -> tuple[bool, list[str]]:
    """(zip changed, new zip links on the landing page)."""
    keys = ("etag", "last_modified", "content_length")
    zip_changed = any(old["zip"][k] != new["zip"][k] for k in keys)
    added = [u for u in new["landing_zip_links"] if u not in old["landing_zip_links"]]
    return zip_changed, added


def sha256_multihash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "1220" + h.hexdigest()


def generated_files() -> list[Path]:
    """The exact files tools/make_catalog.py and tools/thumbnail.py write.
    No globs: any other file in catalog/ is never touched by a rollback."""
    d = CATALOG / eco.CID
    out = [CATALOG / "catalog.json", CATALOG / "README.md",
           d / "collection.json", d / "README.md", d / "thumbnail.png"]
    out += [d / "styles" / f"{st['id']}.json" for st in eco.STYLES]
    return [p for p in out if p.exists()]


def version_label(stamp: str) -> str:
    """Archive label from a sync timestamp: 2026-12-25T04:00:00Z -> 2026-12-25T040000Z."""
    return stamp.replace(":", "")


def download(url: str, dest: Path) -> str | None:
    """Download url to dest and return its multihash, or None on 404."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": eco.USER_AGENT})
        with urllib.request.urlopen(req, timeout=600) as r, dest.open("wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    return sha256_multihash(dest)


def same_rows(a: Path, b: Path) -> bool:
    """True when two GeoParquet files hold the same rows (bytes may differ)."""
    import build_data
    con = build_data.connect("4GB")
    return build_data.table_hash(con, a) == build_data.table_hash(con, b)


def archive_current(label: str, stage: Path, rebuilt: Path) -> Path:
    """Download the published GeoParquet, verify it, stage it as a version.

    If the bucket already serves the rebuilt rows (an earlier run uploaded the
    data and failed before the metadata), the archive that run uploaded is
    fetched and verified instead, so the sync resumes.
    """
    cid = eco.CID
    coll = json.loads((CATALOG / cid / "collection.json").read_text())
    want = coll["assets"]["data"]["file:checksum"]
    dest = stage / cid / "versions" / f"{label}.parquet"
    got = download(f"{PUBLIC}/{cid}/{cid}.parquet", dest)
    if got == want:
        return dest
    if got is not None and same_rows(dest, rebuilt):
        print("the bucket already serves the rebuilt rows; checking the archive an earlier "
              "run uploaded")
        got = download(f"{PUBLIC}/{cid}/versions/{label}.parquet", dest)
        if got == want:
            return dest
    raise SystemExit(f"the published GeoParquet does not match collection.json "
                     f"({got} != {want}). Something else wrote to the bucket; stop.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--probe-only", action="store_true")
    ap.add_argument("--work", type=Path, default=ROOT.parent / "resolve-ecoregions-2017-work")
    ap.add_argument("--force", action="store_true", help="rebuild even if the zip is unchanged")
    ap.add_argument("--dry-run", action="store_true", help="report and stop before building")
    ap.add_argument("--accept-new-links", default="",
                    help="comma-separated zip links to record as seen without ingesting them")
    args = ap.parse_args()

    old = json.loads(UPSTREAM.read_text())
    new = probe()
    zip_changed, added = compare(old, new)
    accepted = {u for u in args.accept_new_links.split(",") if u}
    unreviewed = [u for u in added if u not in accepted]
    to_record = [u for u in added if u in accepted]
    print(json.dumps({"previous": old["zip"], "now": new["zip"], "zip_changed": zip_changed,
                      "new_zip_links": added,
                      "landing_states_cc_by_4": new["landing_states_cc_by_4"]}, indent=1))
    if not new["landing_states_cc_by_4"]:
        print("The Ecoregions 2017 site no longer says 'Licensed under CC-BY 4.0'. A person "
              "must review the licence before anything is published.", file=sys.stderr)
        output(changed="false")
        return 2
    if unreviewed:
        print("A new zip is linked from the Ecoregions 2017 site:\n  " +
              "\n  ".join(unreviewed) +
              "\nThat may be a new release and needs a reviewed catalog version. Nothing is "
              "ingested. Rerun with --accept-new-links to record it as seen.", file=sys.stderr)
        output(changed="false")
        return 2
    if args.probe_only:
        output(changed="probe" if (zip_changed or args.force or to_record) else "false")
        return 0
    if not (zip_changed or args.force or to_record):
        print("upstream unchanged; nothing to do")
        output(changed="false")
        return 0
    if args.dry_run:
        print("dry run: would " + ("rebuild the collection from the zip"
                                   if zip_changed or args.force else
                                   f"record the accepted links {to_record}"))
        output(changed="false")
        return 0

    stamp = now()
    data_synced = old.get("data_synced", old["synced"])
    new.update(checked=stamp, synced=stamp, data_synced=data_synced)
    work = args.work.resolve()
    saved = {path: path.read_text() for path in (REPORT, UPSTREAM)}
    snapshot = {p: p.read_bytes() for p in generated_files()}
    try:
        if not (zip_changed or args.force):
            print(f"recording the accepted links {to_record}; the zip is unchanged")
            UPSTREAM.write_text(json.dumps(new, indent=1) + "\n")
            subprocess.run([sys.executable, str(ROOT / "tools" / "make_catalog.py")], check=True)
            output(changed="metadata")
            return 0
        return rebuild(work, new, stamp, data_synced)
    except BaseException:
        for path, text in saved.items():
            path.write_text(text)
        for path in generated_files():
            if path not in snapshot:
                path.unlink()
        for path, data in snapshot.items():
            if not path.exists() or path.read_bytes() != data:
                path.write_bytes(data)
        print("sync failed: the generated catalog files, tools/build_report.json and "
              "tools/upstream.json restored", file=sys.stderr)
        raise


def rebuild(work: Path, new: dict, stamp: str, data_synced: str) -> int:
    cid = eco.CID
    old_report = json.loads(REPORT.read_text())
    subprocess.run([sys.executable, str(ROOT / "tools" / "build_data.py"), "--work", str(work),
                    "--fresh"], check=True)
    report = json.loads(REPORT.read_text())
    # Google Cloud Storage sets a single-part object's ETag to its MD5, so
    # the zip we built from must be the one the probe saw.
    if report["_source"]["zip_md5"] != new["zip"]["etag"]:
        raise SystemExit(f"the downloaded zip (MD5 {report['_source']['zip_md5']}) is not the "
                         f"one the probe saw (ETag {new['zip']['etag']}); retry later")
    if report[cid]["row_hash"] == old_report[cid]["row_hash"]:
        print("the rebuilt rows hash the same as the published ones; recording the check and "
              "refreshing the metadata (source checksum)")
        # The bucket keeps serving the files this report entry describes.
        report[cid] = old_report[cid]
        REPORT.write_text(json.dumps(report, indent=1, default=str) + "\n")
        UPSTREAM.write_text(json.dumps(new, indent=1) + "\n")
        subprocess.run([sys.executable, str(ROOT / "tools" / "make_catalog.py")], check=True)
        output(changed="metadata")
        return 0

    new["data_synced"] = stamp
    stage = work / "stage-archive"
    data_stage = work / "stage-data"
    for d in (stage, data_stage):
        if d.exists():
            shutil.rmtree(d)
    label = version_label(data_synced)
    path = archive_current(label, stage, work / "publish" / cid / f"{cid}.parquet")
    UPSTREAM.write_text(json.dumps(new, indent=1) + "\n")
    catalog = [sys.executable, str(ROOT / "tools" / "make_catalog.py"),
               "--data-dir", str(work / "publish")]
    subprocess.run(catalog + ["--archive", f"{label}:{path}"], check=True)
    thumb = subprocess.run([sys.executable, str(ROOT / "tools" / "thumbnail.py"),
                            "--data-dir", str(work / "publish")])
    if thumb.returncode != 0:
        print("thumbnail render failed or no server; the previous thumbnail stays")
    # Regenerate either way for the thumbnail checksum; the archive recorded
    # above is kept from collection.json.
    subprocess.run(catalog, check=True)
    for name in DATA_FILES:
        dest = data_stage / cid / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        os.link(work / "publish" / cid / name, dest)
    print(f"staged: archive in {stage}, new files in {data_stage}")
    output(changed="true")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
