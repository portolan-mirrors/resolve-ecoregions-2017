#!/usr/bin/env python3
"""Build the ecoregions collection from RESOLVE's Ecoregions2017.zip.

    python3 tools/build_data.py --work ../resolve-ecoregions-2017-work [--zip PATH] [--fresh]

Steps (see tools/ecoregions.py for the column list and the guards):

1. Download the zip (or use --zip), check every member's CRC, and refuse a
   zip whose members are not exactly the four shapefile parts.
2. Read the shapefile with DuckDB spatial. Check the column names and types,
   the row count, the unique keys, the LICENSE value and the colour columns
   against tools/ecoregions.py, and stop on any mismatch.
3. Copy every attribute unchanged. OBJECTID and BIOME_NUM are whole numbers
   stored as Real in the shapefile; they become INTEGER. Repair invalid
   polygons with ST_MakeValid, keep the polygon parts, and write
   MULTIPOLYGON in OGC:CRS84 (the .prj is EPSG:4326, longitude/latitude).
4. Add `area_km2`, the geodesic area of the repaired polygon on the WGS 84
   ellipsoid (ST_Area_Spheroid), because the upstream SHAPE_AREA is in
   square degrees.
5. Hilbert-sort, add a bbox covering column, write GeoParquet 1.1, check it
   with gpio, and tile every column to PMTiles with tippecanoe.
6. Write the three code tables (biomes, realms, nnh) as small Parquet files.

Builds into a private staging directory and moves the files to
<work>/publish/ecoregions/ only when every step passed, then writes
tools/build_report.json (row count, row hash, bbox, columns, style profiles),
which tools/make_catalog.py and tools/sync.py read.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ecoregions as eco  # noqa: E402

import duckdb  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

INCOMPLETE = ".promotion-incomplete"
SOURCE_STAMP = ".source.json"
REPORT = Path(__file__).resolve().parent / "build_report.json"
ROW_GROUP = eco.ROW_GROUP


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def lit(value) -> str:
    """A SQL string literal."""
    return "'" + str(value).replace("'", "''") + "'"


def q(name: str) -> str:
    """A quoted SQL identifier."""
    return '"' + name.replace('"', '""') + '"'


def check(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit(f"guard failed: {msg}")


def valid_zip(path: Path) -> bool:
    """True when path is a readable zip whose members all pass their CRC."""
    try:
        with zipfile.ZipFile(path) as z:
            return z.testzip() is None
    except (zipfile.BadZipFile, OSError, zlib.error, EOFError, ValueError):
        return False


def fetch_zip(work: Path, given: Path | None, fresh: bool = False) -> Path:
    """The zip to build from. A given --zip is used as is and never touched.

    The cached download is reused unless `fresh` is set or it fails its CRC
    check. A new download is checked before it replaces the cache.
    """
    if given:
        if not valid_zip(given):
            raise SystemExit(f"{given} is not a valid zip")
        return given
    dest = work / "src" / Path(eco.ZIP_URL).name
    if dest.exists() and not fresh and valid_zip(dest):
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    print(f"download {eco.ZIP_URL}", flush=True)
    req = urllib.request.Request(eco.ZIP_URL, headers={"User-Agent": eco.USER_AGENT})
    with urllib.request.urlopen(req, timeout=600) as r, tmp.open("wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    if not valid_zip(tmp):
        tmp.unlink()
        raise SystemExit(f"the download of {eco.ZIP_URL} is not a valid zip")
    tmp.replace(dest)
    return dest


def extract(zip_path: Path, work: Path) -> Path:
    out = work / "src" / "unzipped"
    if zip_path.resolve().is_relative_to(out.resolve()):
        raise SystemExit(f"{zip_path} is inside the extraction directory {out}; move it out")
    with zipfile.ZipFile(zip_path) as z:
        names = sorted(m.filename for m in z.infolist())
    check(names == sorted(eco.MEMBERS), f"zip members {names}, expected {eco.MEMBERS}")
    marker = out / ".zip-sha256"
    digest = sha256(zip_path)
    if marker.exists() and marker.read_text() == digest:
        return out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(out)  # member names checked above: four bare file names
    marker.write_text(digest)
    return out


def connect(memory: str = "16GB"):
    con = duckdb.connect()
    con.execute(f"SET memory_limit={lit(memory)}")
    con.execute("INSTALL spatial; LOAD spatial")
    con.execute("SET geometry_always_xy = true")
    return con


def table_hash(con, path: Path) -> str:
    """Order-independent hash of a built GeoParquet's rows, geometry normalized
    (automated-catalog-updates skill). Two files with the same rows hash the
    same even if their bytes differ. tools/sync.py uses it too."""
    return con.execute(f"""
        SELECT sum(hash(t)::HUGEINT)::VARCHAR || ':' || count(*)
        FROM (SELECT * EXCLUDE (bbox) REPLACE (ST_AsWKB(ST_Normalize(geometry)) AS geometry)
              FROM read_parquet({lit(path)})) t""").fetchone()[0]


def n_rows(con) -> int:
    return con.execute("SELECT count(*) FROM out").fetchone()[0]


def load_source(con, shp: Path, exp: dict) -> int:
    """Read the shapefile into table `src` and run the source guards.
    Returns the number of invalid source polygons."""
    con.execute(f"CREATE OR REPLACE TABLE src AS SELECT * FROM ST_Read({lit(shp)})")
    desc = [(r[0], r[1]) for r in con.execute("DESCRIBE src").fetchall()]
    # Some GDAL builds expose the shapefile's record number as OGC_FID; it is
    # not an attribute of the dataset.
    attrs = [c for c in desc if c[0] not in ("geom", "OGC_FID")]
    want = [(c, "DOUBLE" if c in ("OBJECTID", "BIOME_NUM") else t) for c, t in eco.COLUMNS]
    check(attrs == want, f"shapefile columns {attrs}, expected {want}")
    n, n_id, n_name, n_obj = con.execute("""
        SELECT count(*), count(DISTINCT ECO_ID), count(DISTINCT ECO_NAME),
               count(DISTINCT OBJECTID) FROM src""").fetchone()
    check(n == exp["rows"], f"{n} features, expected {exp['rows']}")
    check(n == n_id == n_name == n_obj, "ECO_ID, ECO_NAME or OBJECTID repeats")
    n_eco = con.execute("SELECT count(*) FROM src WHERE ECO_ID <> 0").fetchone()[0]
    check(n_eco == exp["ecoregions"], f"{n_eco} ecoregions, expected {exp['ecoregions']}")
    for col, k in (("BIOME_NAME", "biomes"), ("REALM", "realms")):
        got = con.execute(f"SELECT count(DISTINCT {q(col)}) FROM src "
                          f"WHERE {q(col)} <> 'N/A'").fetchone()[0]
        check(got == exp[k], f"{got} distinct {col}, expected {exp[k]}")
    lic = [r[0] for r in con.execute("SELECT DISTINCT LICENSE FROM src").fetchall()]
    check(lic == [exp["license"]], f"LICENSE values {lic}, expected {exp['license']!r}")
    frac = con.execute("""SELECT count(*) FROM src WHERE OBJECTID <> round(OBJECTID)
                          OR BIOME_NUM <> round(BIOME_NUM)""").fetchone()[0]
    check(frac == 0, f"{frac} rows have a fractional OBJECTID or BIOME_NUM")
    bad = con.execute("""SELECT count(*) FROM src WHERE NOT (
        regexp_full_match(COLOR, '#[0-9A-Fa-f]{6}') AND
        regexp_full_match(COLOR_BIO, '#[0-9A-Fa-f]{6}') AND
        regexp_full_match(COLOR_NNH, '#[0-9A-Fa-f]{6}'))""").fetchone()[0]
    check(bad == 0, f"{bad} rows have a colour that is not #RRGGBB")
    # The biome and NNH styles map a name to a colour: each name needs one.
    for name, color in (("BIOME_NAME", "COLOR_BIO"), ("NNH_NAME", "COLOR_NNH")):
        multi = con.execute(f"""SELECT {q(name)} FROM src GROUP BY 1
                                HAVING count(DISTINCT {q(color)}) > 1""").fetchall()
        check(not multi, f"{name} values with more than one {color}: {multi}")
    n_invalid = con.execute("SELECT count(*) FROM src WHERE NOT ST_IsValid(geom)").fetchone()[0]
    check(n_invalid == exp["invalid_polygons"],
          f"{n_invalid} invalid polygons, expected {exp['invalid_polygons']}")
    return n_invalid


def build(con, shp: Path, out_dir: Path, exp: dict | None = None, tiles: bool = True) -> dict:
    """Build the collection files into out_dir/ecoregions/ and return its
    report entry. `exp` overrides the release guards and `tiles=False` skips
    gpio and tippecanoe (both for the tests)."""
    exp = exp or eco.EXPECTED
    n_invalid = load_source(con, shp, exp)
    cast = {"OBJECTID", "BIOME_NUM"}
    cols = ", ".join(f"CAST({q(c)} AS INTEGER) AS {q(c)}" if c in cast else q(c)
                     for c, _ in eco.COLUMNS)
    con.execute(f"""
        CREATE OR REPLACE TABLE fixed AS
        SELECT {cols}, ST_Multi(ST_CollectionExtract(ST_MakeValid(geom), 3)) AS geometry
        FROM src""")
    con.execute("""
        CREATE OR REPLACE TABLE out AS
        SELECT * EXCLUDE (geometry),
               round(ST_Area_Spheroid(geometry) / 1e6, 1) AS area_km2,
               geometry
        FROM fixed""")
    bad = con.execute("""SELECT count(*) FROM out WHERE geometry IS NULL OR ST_IsEmpty(geometry)
                         OR NOT ST_IsValid(geometry)""").fetchone()[0]
    check(bad == 0, f"{bad} output geometries are null, empty or invalid after repair")
    gtypes = sorted({r[0] for r in con.execute(
        "SELECT DISTINCT ST_GeometryType(geometry)::VARCHAR FROM out").fetchall()})
    check(gtypes == ["MULTIPOLYGON"], f"geometry types {gtypes}")

    cdir = out_dir / eco.CID
    cdir.mkdir(parents=True, exist_ok=True)
    final = cdir / f"{eco.CID}.parquet"
    ext = con.execute("""SELECT min(ST_XMin(geometry)), min(ST_YMin(geometry)),
                                max(ST_XMax(geometry)), max(ST_YMax(geometry)) FROM out""").fetchone()
    # DuckDB writes GeoParquet 1.0 metadata, which cannot declare the bbox
    # covering, so the build writes the 1.1 "geo" key itself.
    geo = {"version": "1.1.0", "primary_column": "geometry",
           "columns": {"geometry": {
               "encoding": "WKB", "geometry_types": ["MultiPolygon"],
               "bbox": [float(v) for v in ext],
               "covering": {"bbox": {k: ["bbox", k] for k in ("xmin", "ymin", "xmax", "ymax")}}}}}
    # DuckDB writes at least one 2,048-row vector per row group, so all 847
    # rows would land in one group. pyarrow rewrites the Hilbert-ordered rows
    # in groups of ROW_GROUP rows, keeping the "geo" key, so a reader that
    # filters on bbox fetches only the groups it needs: a few ecoregions
    # hold most of the 240 MB of vertices.
    tmp = cdir / f".{eco.CID}.duckdb.parquet"
    con.execute(f"""
        COPY (
          SELECT * EXCLUDE (geometry), ST_AsWKB(geometry) AS geometry,
                 struct_pack(xmin := ST_XMin(geometry), ymin := ST_YMin(geometry),
                             xmax := ST_XMax(geometry), ymax := ST_YMax(geometry)) AS bbox
          FROM out
          ORDER BY ST_Hilbert(geometry, ST_Extent(ST_MakeEnvelope(-180, -90, 180, 90))), ECO_ID
        ) TO {lit(tmp)} (FORMAT parquet, COMPRESSION zstd,
                        GEOPARQUET_VERSION 'NONE', KV_METADATA {{geo: {lit(json.dumps(geo))}}})""")
    table = pq.read_table(tmp)
    check(json.loads(table.schema.metadata[b"geo"]) == geo, "the geo metadata did not survive")
    pq.write_table(table, final, row_group_size=ROW_GROUP, compression="zstd")
    tmp.unlink()
    groups = pq.ParquetFile(final).metadata.num_row_groups
    check(groups == -(-n_rows(con) // ROW_GROUP), f"{groups} row groups, expected "
          f"{-(-n_rows(con) // ROW_GROUP)} of {ROW_GROUP} rows")
    if tiles:
        subprocess.run(["gpio", "check", "all", str(final)], check=True, stdout=subprocess.DEVNULL)
    row_hash = table_hash(con, final)
    n_out = con.execute(f"SELECT count(*) FROM read_parquet({lit(final)})").fetchone()[0]
    check(n_out == exp["rows"], f"output has {n_out} rows, expected {exp['rows']}")

    # Code tables: one row per code, with the ecoregion count and area.
    p = lit(final)
    tables = {
        "biomes": f"""SELECT BIOME_NUM, BIOME_NAME, COLOR_BIO, count(*) AS ecoregions,
                             round(sum(area_km2)) AS area_km2
                      FROM read_parquet({p}) GROUP BY ALL ORDER BY BIOME_NUM, BIOME_NAME""",
        "realms": f"""SELECT REALM, list_sort(list(DISTINCT left(ECO_BIOME_, 2))
                                  FILTER (WHERE ECO_BIOME_ <> 'N/A')) AS eco_biome_prefixes, count(*) AS ecoregions,
                             round(sum(area_km2)) AS area_km2
                      FROM read_parquet({p}) GROUP BY ALL ORDER BY REALM""",
        "nnh": f"""SELECT NNH, NNH_NAME, COLOR_NNH, d.definition, count(*) AS ecoregions,
                          round(sum(area_km2)) AS area_km2
                   FROM read_parquet({p}) e
                   JOIN (VALUES {', '.join(f'({k}, {lit(v)})' for k, v in eco.NNH_DEFINITIONS.items())})
                        d(code, definition) ON e.NNH = d.code
                   GROUP BY ALL ORDER BY NNH""",
    }
    code_tables = {}
    for name, sql in tables.items():
        dest = cdir / f"{name}.parquet"
        con.execute(f"COPY ({sql}) TO {lit(dest)} (FORMAT parquet, COMPRESSION zstd)")
        code_tables[name] = {
            "rows": con.execute(f"SELECT count(*) FROM read_parquet({lit(dest)})").fetchone()[0],
            "columns": [[r[0], r[1]] for r in con.execute(
                f"DESCRIBE SELECT * FROM read_parquet({lit(dest)})").fetchall()]}
    n_nnh = con.execute(f"SELECT count(*) FROM read_parquet({lit(cdir / 'nnh.parquet')})").fetchone()[0]
    check(n_nnh == con.execute("SELECT count(DISTINCT NNH) FROM out").fetchone()[0],
          "an NNH code has no definition in tools/ecoregions.py NNH_DEFINITIONS")
    prefixes = {r[0]: r[1] for r in con.execute(
        "SELECT left(ECO_BIOME_, 2), list_sort(list(DISTINCT REALM)) FROM out "
        "WHERE ECO_BIOME_ <> 'N/A' GROUP BY 1 ORDER BY 1").fetchall()}
    check(sorted(prefixes) == exp["realm_prefixes"],
          f"ECO_BIOME_ prefixes {sorted(prefixes)}, expected {exp['realm_prefixes']}")

    def profile(label: str, color: str) -> list:
        return [list(r) for r in con.execute(
            f"SELECT {q(label)}, {q(color)}, count(*) FROM out GROUP BY ALL ORDER BY 1").fetchall()]

    report = {
        "rows": n_out,
        "ecoregions": con.execute("SELECT count(*) FROM out WHERE ECO_ID <> 0").fetchone()[0],
        "invalid_polygons_repaired": n_invalid,
        "row_hash": row_hash,
        "bbox": [round(v, 6) for v in ext],
        "columns": [[r[0], r[1]] for r in con.execute(
            f"DESCRIBE SELECT * FROM read_parquet({lit(final)})").fetchall()],
        "n_colors": con.execute("SELECT count(DISTINCT COLOR) FROM out").fetchone()[0],
        "profiles": {"BIOME_NAME": profile("BIOME_NAME", "COLOR_BIO"),
                     "NNH_NAME": profile("NNH_NAME", "COLOR_NNH")},
        "realm_prefixes": prefixes,
        "code_tables": code_tables,
        "tile_columns": eco.TILE_COLUMNS,
    }
    print(f"   {n_out} rows, {n_invalid} repaired, hash {row_hash}", flush=True)
    if not tiles:
        return report
    fgb = cdir / f"{eco.CID}.fgb"
    fgb.unlink(missing_ok=True)
    con.execute(f"""
        COPY (SELECT {', '.join(q(c) for c in eco.TILE_COLUMNS)}, geometry FROM out)
        TO {lit(fgb)} (FORMAT gdal, DRIVER 'FlatGeobuf', SRS 'EPSG:4326')""")
    pm = cdir / f"{eco.CID}.pmtiles"
    subprocess.run(["tippecanoe", "-o", str(pm), "--force", "-q", "-l", eco.CID,
                    *eco.TIPPECANOE_ARGS, str(fgb)], check=True)
    fgb.unlink()
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--work", type=Path, required=True, help="work dir (holds src/ and publish/)")
    ap.add_argument("--zip", type=Path, help="use this zip instead of downloading")
    ap.add_argument("--memory", default="8GB", help="DuckDB memory limit")
    ap.add_argument("--fresh", action="store_true",
                    help="download the zip again even if a valid copy is cached")
    args = ap.parse_args()
    work = args.work.resolve()
    zip_path = fetch_zip(work, args.zip, args.fresh)
    root = extract(zip_path, work)
    con = connect(args.memory)
    source = {"zip": zip_path.name, "zip_sha256": sha256(zip_path), "zip_md5": md5(zip_path),
              "zip_size": zip_path.stat().st_size}
    publish = work / "publish"
    marker = publish / INCOMPLETE
    staging = Path(tempfile.mkdtemp(prefix=".build-", dir=work))
    try:
        entry = build(con, root / eco.SHP, staging)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    report = {eco.CID: entry, "_source": source}
    tmp_report = REPORT.with_suffix(".json.tmp")
    try:
        tmp_report.write_text(json.dumps(report, indent=1, default=str) + "\n")
        publish.mkdir(parents=True, exist_ok=True)
        # tools/upload_data.py refuses a publish dir that carries the marker.
        marker.write_text(source["zip_sha256"] + "\n")
        dest = publish / eco.CID
        dest.mkdir(parents=True, exist_ok=True)
        for f in (staging / eco.CID).iterdir():
            f.replace(dest / f.name)
        tmp_report.replace(REPORT)
        (publish / SOURCE_STAMP).write_text(json.dumps(source) + "\n")
        marker.unlink()
    finally:
        shutil.rmtree(staging, ignore_errors=True)
        tmp_report.unlink(missing_ok=True)
    print(f"wrote {REPORT}")


if __name__ == "__main__":
    main()
