#!/usr/bin/env python3
"""Layout, item-mirror and style gates.

1. The ecoregions collection holds one GeoParquet file, so it MUST expose it
   as a collection-level `data` asset with no items (PORTO-CORE-017, rashid
   PTL-COL-001), and so it is exempt from the stac-geoparquet items.parquet
   mirror. The exemption holds only while the collection has no items: a
   collection with item links and no `items.parquet` asset with role
   `collection-mirror` (PORTO-FMT-040, PORTO-FMT-041) fails this test.
2. The collection has a PMTiles link with layers, exactly one default style,
   a thumbnail and the three code tables.
3. The style assets are exactly the styles in tools/ecoregions.py, with the
   default role where it says so. A legend style's `match` labels are
   exactly the labels in the data, each with RESOLVE's colour for it, as
   measured by tools/build_data.py (tools/build_report.json): the legend
   rule. The default style reads the feature's own COLOR, grey where it is missing.
4. Every column a style reads is in the PMTiles.

    python3 tests/test_layout.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import ecoregions as eco  # noqa: E402

failures = []


def fail(msg: str) -> None:
    failures.append(msg)
    print(f"FAIL  {msg}")


report = json.loads((ROOT / "tools" / "build_report.json").read_text())
root = json.loads((ROOT / "catalog" / "catalog.json").read_text())
children = [(ROOT / "catalog" / link["href"]).resolve()
            for link in root["links"] if link["rel"] == "child"]
expected = [(ROOT / "catalog" / eco.CID / "collection.json").resolve()]
if children != expected:
    fail(f"root child links {children} are not exactly {expected}")

# Every collection.json under catalog/, reached or not.
for path in sorted((ROOT / "catalog").rglob("collection.json")):
    coll = json.loads(path.read_text())
    cid = coll.get("id")
    assets = coll["assets"]
    items = [link for link in coll["links"] if link["rel"] == "item"]
    data = [k for k, a in assets.items() if "data" in a.get("roles", [])]
    if items:
        mirror = [a for a in assets.values() if "collection-mirror" in a.get("roles", [])
                  and a["href"].endswith("items.parquet")]
        if not mirror:
            fail(f"{cid}: has {len(items)} items but no items.parquet collection-mirror asset")
    elif data != ["data"]:
        fail(f"{cid}: single-file collection needs exactly one collection-level data asset, "
             f"has {data}")
    for sub in path.parent.iterdir():
        if sub.is_dir() and sub.name != "styles" and any(sub.glob("*.json")):
            fail(f"{cid}: unexpected item directory {sub.name}")

coll_path = expected[0]
coll = json.loads(coll_path.read_text())
assets = coll["assets"]
if coll.get("id") != eco.CID:
    fail(f"{coll_path}: id {coll.get('id')!r}")
pm = [link for link in coll["links"] if link["rel"] == "pmtiles"]
if len(pm) != 1 or pm[0].get("pmtiles:layers") != [eco.CID]:
    fail("needs one pmtiles link with pmtiles:layers [ecoregions]")
defaults = [k for k, a in assets.items() if {"style", "default"} <= set(a.get("roles", []))]
if len(defaults) != 1:
    fail(f"{len(defaults)} default styles")
for key in ("thumbnail", "source", "code-table-biomes", "code-table-realms", "code-table-nnh"):
    if key not in assets:
        fail(f"no {key} asset")

rep = report[eco.CID]
styles = {k: a for k, a in assets.items() if "style" in a.get("roles", [])}
want = {f"style-{st['id']}" for st in eco.STYLES}
if set(styles) != want:
    fail(f"style assets {sorted(styles)}, expected {sorted(want)}")
for st in eco.STYLES:
    asset = styles.get(f"style-{st['id']}")
    if asset is None:
        continue
    if asset["href"] != f"./styles/{st['id']}.json":
        fail(f"{st['id']}: style asset href {asset['href']}")
    if ("default" in asset["roles"]) != bool(st["default"]):
        fail(f"{st['id']}: default role does not match tools/ecoregions.py")
    style = json.loads((coll_path.parent / asset["href"]).read_text())
    fill = next(layer for layer in style["layers"] if layer["type"] == "fill")
    expr = fill["paint"]["fill-color"]
    if st["label_column"]:
        if expr[0] != "match" or expr[1] != ["get", st["label_column"]]:
            fail(f"{st['id']}: fill-color is not a match on {st['label_column']}")
            continue
        got = dict(zip(expr[2:-1:2], expr[3:-1:2]))
        data_pairs = {lb: c for lb, c, _n in rep["profiles"][st["label_column"]]}
        for lb in sorted(set(got) - set(data_pairs)):
            fail(f"{st['id']}: legend lists {lb!r}, which the data does not have")
        for lb in sorted(set(data_pairs) - set(got)):
            fail(f"{st['id']}: populated label {lb!r} has no colour")
        for lb in sorted(set(got) & set(data_pairs)):
            if got[lb] != data_pairs[lb]:
                fail(f"{st['id']}: {lb!r} is {got[lb]}, RESOLVE's {st['color_column']} is "
                     f"{data_pairs[lb]}")
    elif expr[:3] != ["case", ["has", st["color_column"]],
                      ["to-color", ["get", st["color_column"]], "#cccccc"]]:
        fail(f"{st['id']}: fill-color does not read {st['color_column']}")
    for col in filter(None, (st["label_column"], st["color_column"])):
        if col not in rep["tile_columns"]:
            fail(f"{st['id']}: {col} is not in the PMTiles")
    src = style["sources"][eco.CID]["url"]
    if src != f"pmtiles://../{eco.CID}.pmtiles":
        fail(f"{st['id']}: source url {src}")

if failures:
    raise SystemExit(1)
print("layout, item-mirror and style gates passed")
