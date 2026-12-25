#!/usr/bin/env python3
"""Behaviour of tools/build_data.py on a tiny synthetic shapefile.

No download: the test writes a four-feature shapefile with RESOLVE's columns
(one of them 'Rock and Ice', one a bowtie polygon), then runs build() with
its own expected counts and no tiles. It checks that the bowtie is repaired,
OBJECTID and BIOME_NUM become INTEGER with values unchanged, area_km2 is
added, the code tables are written, and that a wrong count, a second LICENSE
value, a malformed colour, a repeated ECO_ID and a biome with two colours
each stop the build. Also checks the SQL quoting with a directory name that
holds an apostrophe, and the zip guards.

    python3 tests/test_build.py
"""
from __future__ import annotations

import copy
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import importlib.util

if importlib.util.find_spec("duckdb") is None:
    print("skip: duckdb not installed (pip install -r requirements.txt)")
    raise SystemExit(0)

import build_data as bd  # noqa: E402

errors: list[str] = []


def ok(cond: bool, msg: str) -> None:
    print(("ok    " if cond else "FAIL  ") + msg)
    if not cond:
        errors.append(msg)


EXP = {"rows": 4, "ecoregions": 3, "biomes": 2, "realms": 2, "invalid_polygons": 1,
       "license": "CC-BY 4.0", "realm_prefixes": ["AF", "PA"]}
# OBJECTID, ECO_NAME, BIOME_NUM, BIOME_NAME, REALM, ECO_BIOME_, NNH, ECO_ID,
# NNH_NAME, COLOR, COLOR_BIO, COLOR_NNH, LICENSE, WKT
ROWS = [
    (1.0, "Alpha forests", 1.0, "Tropical & Subtropical Moist Broadleaf Forests", "Afrotropic",
     "AF01", 1, 10, "Half Protected", "#112233", "#38A700", "#257339", "CC-BY 4.0",
     "POLYGON((0 0,1 0,1 1,0 1,0 0))"),
    (2.0, "Beta forests", 1.0, "Tropical & Subtropical Moist Broadleaf Forests", "Palearctic",
     "PA01", 4, 11, "Nature Imperiled", "#112233", "#38A700", "#EE1E23", "CC-BY 4.0",
     "POLYGON((2 0,3 1,3 0,2 1,2 0))"),  # bowtie: invalid, repaired
    (3.0, "Gamma tundra", 11.0, "Tundra", "Palearctic", "PA11", 4, 12, "Nature Imperiled",
     "#445566", "#9ED7C2", "#EE1E23", "CC-BY 4.0", "POLYGON((4 60,5 60,5 61,4 61,4 60))"),
    (4.0, "Rock and Ice", 11.0, "N/A", "N/A", "N/A", 0, 0, "N/A", "#E2E2E0", "#FFEAAF",
     "#E2E2E0", "CC-BY 4.0", "POLYGON((6 -80,7 -80,7 -79,6 -79,6 -80))"),
]
NAMES = ["OBJECTID", "ECO_NAME", "BIOME_NUM", "BIOME_NAME", "REALM", "ECO_BIOME_", "NNH",
         "ECO_ID", "NNH_NAME", "COLOR", "COLOR_BIO", "COLOR_NNH", "LICENSE"]


def write_shp(d: Path, rows=ROWS) -> Path:
    shp = d / "Ecoregions2017.shp"
    for f in d.glob("Ecoregions2017.*"):
        f.unlink()
    con = bd.connect("1GB")
    vals = []
    for r in rows:
        (oid, name, bnum, bname, realm, eb, nnh, eid, nnhn, c, cb, cn, lic, wkt) = r
        vals.append(f"({oid}::DOUBLE, {bd.lit(name)}, {bnum}::DOUBLE, {bd.lit(bname)}, "
                    f"{bd.lit(realm)}, {bd.lit(eb)}, {nnh}::BIGINT, {eid}::BIGINT, "
                    f"1.5::DOUBLE, 0.25::DOUBLE, {bd.lit(nnhn)}, {bd.lit(c)}, {bd.lit(cb)}, "
                    f"{bd.lit(cn)}, {bd.lit(lic)}, ST_GeomFromText({bd.lit(wkt)}))")
    cols = ("OBJECTID, ECO_NAME, BIOME_NUM, BIOME_NAME, REALM, ECO_BIOME_, NNH, ECO_ID, "
            "SHAPE_LENG, SHAPE_AREA, NNH_NAME, COLOR, COLOR_BIO, COLOR_NNH, LICENSE, geom")
    con.execute(f"""COPY (SELECT * FROM (VALUES {', '.join(vals)}) v({cols}))
                    TO {bd.lit(shp)} (FORMAT gdal, DRIVER 'ESRI Shapefile', SRS 'EPSG:4326')""")
    return shp


def build(d: Path, shp: Path, exp=EXP) -> dict:
    return bd.build(bd.connect("1GB"), shp, d / "out", exp=exp, tiles=False)


def stops(fn) -> str | None:
    try:
        fn()
    except SystemExit as exc:
        return str(exc)
    return None


def variant(i: int, field: str, value) -> list:
    rows = [list(r) for r in ROWS]
    rows[i][NAMES.index(field)] = value
    return [tuple(r) for r in rows]


with tempfile.TemporaryDirectory() as tmpd:
    d = Path(tmpd) / "O'Brien work"  # an apostrophe in every SQL path literal
    d.mkdir()
    rep = build(d, write_shp(d))
    out = d / "out" / "ecoregions" / "ecoregions.parquet"
    con = bd.connect("1GB")
    ok(rep["rows"] == 4 and rep["ecoregions"] == 3, "four rows, three of them ecoregions")
    ok(rep["invalid_polygons_repaired"] == 1, "the bowtie is counted as repaired")
    valid = con.execute(f"SELECT bool_and(ST_IsValid(geometry)) FROM read_parquet({bd.lit(out)})"
                        ).fetchone()[0]
    ok(valid, "every output geometry is valid")
    types = {r[0]: r[1] for r in con.execute(
        f"DESCRIBE SELECT * FROM read_parquet({bd.lit(out)})").fetchall()}
    ok(types["OBJECTID"] == "INTEGER" and types["BIOME_NUM"] == "INTEGER",
       "OBJECTID and BIOME_NUM are INTEGER")
    names = [c for c, _ in rep["columns"]]
    ok(names == [c for c, _ in bd.eco.COLUMNS] + bd.eco.DERIVED,
       "every source column is kept, in order, then area_km2, geometry and bbox")
    a = dict(con.execute(f"SELECT ECO_ID, area_km2 FROM read_parquet({bd.lit(out)})").fetchall())
    ok(12300 < a[10] < 12400, f"a 1x1 degree cell at the equator is about 12,300 km2 ({a[10]})")
    ok(a[12] < a[10] / 1.9, "a cell at 60N is about half as large")
    vals = con.execute(f"SELECT OBJECTID, BIOME_NUM, SHAPE_AREA FROM read_parquet({bd.lit(out)}) "
                       "WHERE ECO_ID = 0").fetchone()
    ok(vals == (4, 11, 0.25), "values are copied unchanged")
    for t, n in (("biomes", 3), ("realms", 3), ("nnh", 3)):
        rows = con.execute(f"SELECT count(*) FROM read_parquet("
                           f"{bd.lit(d / 'out' / 'ecoregions' / (t + '.parquet'))})").fetchone()[0]
        ok(rows == n, f"the {t} code table has {n} rows")
    ok(rep["profiles"]["NNH_NAME"][0][:2] == ["Half Protected", "#257339"],
       "the NNH profile pairs each name with RESOLVE's colour")
    ok(rep["row_hash"].endswith(":4"), "the row hash carries the row count")
    ok(build(d, write_shp(d))["row_hash"] == rep["row_hash"],
       "a rebuild of the same input has the same row hash")

    for field, wrong in (("rows", 5), ("ecoregions", 4), ("biomes", 3), ("invalid_polygons", 0)):
        bad = copy.deepcopy(EXP)
        bad[field] = wrong
        shp = write_shp(d)
        msg = stops(lambda: build(d, shp, bad))
        ok(msg is not None and msg.startswith("guard failed"), f"a wrong {field} stops the build")
    for what, rows in (("a second LICENSE value", variant(0, "LICENSE", "CC-BY-NC 4.0")),
                       ("a malformed colour", variant(0, "COLOR", "red")),
                       ("a repeated ECO_ID", variant(1, "ECO_ID", 10)),
                       ("a biome with two colours", variant(1, "COLOR_BIO", "#000000"))):
        shp = write_shp(d, rows)
        msg = stops(lambda: build(d, shp))
        ok(msg is not None and msg.startswith("guard failed"), f"{what} stops the build")

    junk = Path(tmpd) / "junk.zip"
    junk.write_bytes(b"<html>error</html>")
    ok(stops(lambda: bd.fetch_zip(Path(tmpd), junk)) is not None, "an invalid --zip is refused")
    extra = Path(tmpd) / "extra.zip"
    with zipfile.ZipFile(extra, "w") as z:
        for m in bd.eco.MEMBERS + ["../evil.txt"]:
            z.writestr(m, "x")
    ok(stops(lambda: bd.extract(extra, Path(tmpd) / "w")) is not None,
       "a zip with other members is refused")

if errors:
    raise SystemExit(f"{len(errors)} build check(s) failed")
print("build checks passed")
