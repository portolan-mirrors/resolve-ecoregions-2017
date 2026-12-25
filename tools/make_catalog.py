#!/usr/bin/env python3
"""Write the STAC metadata, styles and READMEs under catalog/.

    python3 tools/make_catalog.py [--data-dir ../resolve-ecoregions-2017-work/publish]

Inputs:
  tools/ecoregions.py         column list, styles, NNH definitions
  tools/upstream.json         what the last sync saw upstream (ETag, dates)
  tools/build_report.json     what the last build measured (rows, hash,
                              bbox, columns, style profiles)
  <data-dir>/ecoregions/*     the built files, for file:size and checksums.
                              Without --data-dir the sizes and checksums
                              already in collection.json are kept.

Generated, never hand-edited: catalog.json, collection.json, styles/*.json
and both README.md files. The AGENTS.md files are hand-written and this
script never touches them. Running it twice changes nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ecoregions as eco  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "catalog"
SLUG = "resolve-ecoregions-2017"
PUBLIC = f"https://data.source.coop/portolan-mirrors/{SLUG}"
HOSTING = f"https://source.coop/portolan-mirrors/{SLUG}"
REPO = f"https://github.com/portolan-mirrors/{SLUG}"
BROWSER = "https://browser.portolan-sdi.org/#/external/"
CONTACT = "nissim@radiant.earth"
SCHEMA = "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json"
EXT = [SCHEMA,
       "https://stac-extensions.github.io/file/v2.1.0/schema.json",
       "https://stac-extensions.github.io/table/v1.2.0/schema.json",
       "https://stac-extensions.github.io/scientific/v1.0.0/schema.json",
       "https://stac-extensions.github.io/web-map-links/v1.3.0/schema.json"]
GEOCONNEX_L3 = ("https://storage.googleapis.com/harvest-geoconnex-us/stac/"
                "ref-ecoregions_level3/collection.json")
CITATION = ("Dinerstein, E., D. Olson, A. Joshi, C. Vynne, N. D. Burgess, E. Wikramanayake, "
            "N. Hahn, et al. 2017. \u201cAn Ecoregion-Based Approach to Protecting Half the "
            "Terrestrial Realm.\u201d BioScience 67 (6): 534\u2013545. "
            "doi:10.1093/biosci/bix014.")
# The same citation for Markdown, with the DOI as a link.
CITATION_MD = CITATION.replace("doi:10.1093/biosci/bix014",
                               "[doi:10.1093/biosci/bix014](https://doi.org/10.1093/biosci/bix014)")
ATTRIBUTION = "Ecoregions 2017 \u00a9 RESOLVE, Dinerstein et al. 2017"
TITLE = "RESOLVE Ecoregions 2017"
CTITLE = "Terrestrial ecoregions of the world (RESOLVE Ecoregions 2017)"

PROVIDERS = [
    {"name": "RESOLVE",
     "description": "Produced the Ecoregions 2017 map with the authors of Dinerstein et al. 2017 "
                    "and publishes the shapefile from its Ecoregions 2017 site.",
     "roles": ["producer", "licensor"],
     "url": eco.LANDING},
    {"name": "Portolan Mirrors",
     "description": "Converts RESOLVE's shapefile to GeoParquet and PMTiles, writes the "
                    "documentation, code tables and map styles, and hosts the mirror on Source "
                    "Cooperative. Attribute values are copied unchanged; see the processing notes.",
     "roles": ["processor", "host"],
     "url": REPO,
     "email": CONTACT},
]

# Column meanings. "Attested" ones quote the paper or RESOLVE's site; the
# rest are measured from the data (AGENTS.md has the queries).
COLUMN_DESC = {
    "OBJECTID": "Source column. Sequential feature number in RESOLVE's file. "
                "Stored as Real in the shapefile, here INTEGER with values unchanged. Not a "
                "stable identifier across releases; use `ECO_ID`.",
    "ECO_NAME": "Source column. Ecoregion name, unique per row. 'Rock and Ice' is the one row "
                "that is not an ecoregion (`ECO_ID` 0).",
    "BIOME_NUM": "Source column. Biome number, 1 to 14, decoded by `BIOME_NAME` and the "
                 "`biomes` code table. Stored as Real in the shapefile, here INTEGER. The Rock "
                 "and Ice row carries 11 (Tundra's number) with `BIOME_NAME` 'N/A'; filter on "
                 "`BIOME_NAME`, not on `BIOME_NUM`, to exclude it.",
    "BIOME_NAME": "Source column. One of the 14 terrestrial biomes of Dinerstein et al. 2017, "
                  "or 'N/A' for Rock and Ice.",
    "REALM": "Source column. Biogeographic realm: Afrotropic, Antarctica, Australasia, "
             "Indomalayan, Nearctic, Neotropic, Oceania or Palearctic; 'N/A' for Rock and Ice. "
             "The paper speaks of seven realms; the data has these eight.",
    "ECO_BIOME_": "Source column. Realm and biome code: a two-letter realm prefix and the "
                  "two-digit biome number, for example `AF01`. RESOLVE publishes no code list; "
                  "the `realms` code table gives the prefixes measured per `REALM`. Some "
                  "Oceania ecoregions carry the Neotropic prefix `NO`, and one row's digits "
                  "differ from `BIOME_NUM` (the catalog guide, ../AGENTS.md, has the "
                  "query).",
    "NNH": "Source column. Nature Needs Half category code, decoded by `NNH_NAME` and the "
           "`nnh` code table: 1 Half Protected, 2 Nature Could Reach Half Protected, "
           "3 Nature Could Recover, 4 Nature Imperiled, 0 for Rock and Ice (not assessed). "
           "Thresholds are those of Dinerstein et al. 2017.",
    "ECO_ID": "Source column. RESOLVE's ecoregion identifier, unique per row; 0 is Rock and "
              "Ice. The join key to other datasets built on Ecoregions 2017, such as Google "
              "Earth Engine's `RESOLVE/ECOREGIONS/2017`.",
    "SHAPE_LENG": "Source column. Perimeter in the shapefile's geographic coordinates, so "
                  "in degrees, not metres, like `SHAPE_AREA`. RESOLVE does not document it.",
    "SHAPE_AREA": "Source column. Area in the shapefile's geographic coordinates, so in "
                  "square degrees: its ratio to `area_km2` falls from about 12,300 km2 per "
                  "unit at the equator toward the poles (the catalog guide, ../AGENTS.md, has "
                  "the query). RESOLVE "
                  "does not document it; use `area_km2` for areas.",
    "NNH_NAME": "Source column. Name of the Nature Needs Half category in `NNH`; 'N/A' for "
                "Rock and Ice.",
    "COLOR": "Source column. RESOLVE's display colour for the ecoregion, as `#RRGGBB`. "
             "Several ecoregions share a colour. The default map style uses it.",
    "COLOR_BIO": "Source column. RESOLVE's display colour for the biome, as `#RRGGBB`, one "
                 "per `BIOME_NAME`. The biomes style uses it.",
    "COLOR_NNH": "Source column. RESOLVE's display colour for the Nature Needs Half category, "
                 "as `#RRGGBB`, one per `NNH_NAME`. The nature-needs-half style uses it.",
    "LICENSE": "Source column. The licence RESOLVE attaches to every feature: 'CC-BY 4.0'.",
    "area_km2": "Derived. Geodesic area of the polygon on the WGS 84 ellipsoid in km2, "
                "rounded to 0.1 km2 (DuckDB `ST_Area_Spheroid` on the repaired geometry). "
                "Added by this mirror; RESOLVE's own `SHAPE_AREA` is in square degrees.",
    "geometry": "Ecoregion polygon in OGC:CRS84 (longitude, latitude), as in RESOLVE's "
                "shapefile. Invalid source polygons were repaired with `ST_MakeValid`.",
    "bbox": "Derived. Bounding box of `geometry` (GeoParquet 1.1 covering column).",
}
CODE_TABLES = {
    "biomes": ("Biome code table (Parquet)",
               "One row per `BIOME_NUM` and `BIOME_NAME` pair in the data, with RESOLVE's "
               "`COLOR_BIO`, the number of rows and the summed `area_km2`. The Rock and Ice "
               "row shows as `BIOME_NUM` 11 with `BIOME_NAME` 'N/A'."),
    "realms": ("Realm code table (Parquet)",
               "One row per `REALM`, with the `ECO_BIOME_` prefixes that occur with it, the "
               "number of rows and the summed `area_km2`. Measured from the data; RESOLVE "
               "publishes no code list."),
    "nnh": ("Nature Needs Half code table (Parquet)",
            "One row per `NNH` code, with `NNH_NAME`, `COLOR_NNH`, the category definition "
            "from Dinerstein et al. 2017, the number of rows and the summed `area_km2`."),
}
TYPE_MAP = {"VARCHAR": "string", "BIGINT": "int64", "INTEGER": "int32", "DOUBLE": "float64",
            "BLOB": "binary", "GEOMETRY": "geometry", "VARCHAR[]": "array"}

def known_issues(r: dict) -> list[str]:
    return [
        f"The shapefile has {r['rows']} features: the {r['ecoregions']} ecoregions of "
        "Dinerstein et al. 2017 and one "
        "'Rock and Ice' feature (`ECO_ID` 0) with 'N/A' for biome, realm and Nature Needs Half. "
        "Exclude it with `ECO_ID <> 0` when you count ecoregions.",
        "The Rock and Ice feature has `BIOME_NUM` 11, the number of Tundra. Group by "
        "`BIOME_NAME`, or exclude `ECO_ID` 0, before you aggregate by biome number.",
        "The `ECO_BIOME_` prefix is not always the realm: some Oceania ecoregions carry `NO` "
        "(Neotropic), and Socotra Island xeric shrublands is `AF07` with `BIOME_NUM` 13. The "
        "[catalog guide](../AGENTS.md) has the query that lists them.",
        "Dinerstein et al. 2017 speak of seven biogeographic realms; the data has eight `REALM` "
        "values, counting Antarctica.",
        "`SHAPE_AREA` is in square degrees and `SHAPE_LENG` in degrees, not metric units. "
        "RESOLVE does not document them. Use `area_km2`.",
        f"{r['invalid_polygons_repaired']} source polygons are invalid (DuckDB `ST_IsValid`). "
        "They were repaired with `ST_MakeValid`; no feature was dropped.",
        "This mirror found no published accuracy assessment of the ecoregion boundaries, "
        "from RESOLVE or in Dinerstein et al. 2017, so none is given here.",
    ]


def multihash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "1220" + h.hexdigest()


def file_info(path: Path) -> dict:
    return {"file:size": path.stat().st_size, "file:checksum": multihash(path)}


def browser(url: str) -> str:
    return BROWSER + url.removeprefix("https://")


def nav_links(json_url: str, title: str) -> list[dict]:
    return [
        {"rel": "alternate", "href": browser(json_url), "type": "text/html",
         "title": f"{title} in the Portolan data browser"},
        {"rel": "vcs", "href": REPO, "type": "text/html", "title": "Source repository"},
        {"rel": "issues", "href": REPO + "/issues", "type": "text/html", "title": "Issue tracker"},
        {"rel": "about", "href": HOSTING, "type": "text/html",
         "title": "Hosting page on Source Cooperative"},
    ]


def nav_line(json_url: str) -> str:
    return (f"[Open in data browser]({browser(json_url)}) · [Source repository]({REPO}) · "
            f"[Report a problem]({REPO}/issues) · [Hosting repository]({HOSTING})")


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, indent=2, ensure_ascii=False) + "\n"
    if not path.exists() or path.read_text() != text:
        path.write_text(text)


def write_text(path: Path, text: str) -> None:
    if not path.exists() or path.read_text() != text:
        path.write_text(text)


def col_type(t: str) -> str:
    if t.startswith("STRUCT"):
        return "struct"
    if t.startswith("GEOMETRY"):
        return "geometry"
    return TYPE_MAP[t]


# --- styles ------------------------------------------------------------------
def build_style(st: dict, r: dict) -> dict:
    """A MapLibre style. With a label column: one `match` branch per label in
    the data, coloured with RESOLVE's colour for it (a legend). Without: the
    feature's own colour column."""
    cid = eco.CID
    if st["label_column"]:
        match = ["match", ["get", st["label_column"]]]
        for label, color, _n in r["profiles"][st["label_column"]]:
            match += [label, color]
        match.append("#cccccc")
        fill = match
    else:
        col = st["color_column"]
        fill = ["case", ["has", col], ["to-color", ["get", col], "#cccccc"], "#cccccc"]
    return {
        "version": 8,
        "name": f"{TITLE}: {st['title']}",
        "metadata": {"portolan:collection": cid,
                     "description": st["description"].format(n_colors=r["n_colors"])},
        "sources": {cid: {"type": "vector", "url": f"pmtiles://../{cid}.pmtiles",
                          "attribution": f"{ATTRIBUTION}, CC BY 4.0"}},
        "layers": [
            {"id": st["id"], "type": "fill", "source": cid, "source-layer": cid,
             "paint": {"fill-color": fill, "fill-opacity": 0.9}},
            {"id": f"{st['id']}-outline", "type": "line", "source": cid, "source-layer": cid,
             "minzoom": 3,
             "paint": {"line-color": "rgba(40,40,40,0.4)", "line-width": 0.4}},
        ],
    }


def processing_notes(r: dict, src: dict) -> str:
    return (f"Built by [tools/build_data.py]({REPO}/blob/main/tools/build_data.py) from "
            f"`{src['zip']}` (sha256 `{src['zip_sha256']}`). Every attribute of the "
            "shapefile is kept with its value unchanged; `OBJECTID` and `BIOME_NUM` (whole "
            "numbers stored as Real) are stored as INTEGER. "
            f"{r['invalid_polygons_repaired']} invalid polygons were repaired with DuckDB "
            "`ST_MakeValid`, keeping polygon parts, and every geometry is written as "
            "MULTIPOLYGON in OGC:CRS84. `area_km2` is added: the geodesic area on the WGS 84 "
            f"ellipsoid (`ST_Area_Spheroid`). Rows are in Hilbert order in row groups of {eco.ROW_GROUP}, "
            "with a `bbox` covering column (GeoParquet 1.1). The PMTiles carry every "
            "attribute and were built with tippecanoe " + " ".join(eco.TIPPECANOE_ARGS) +
            ". The code tables are grouped from the same file; NNH definitions are quoted "
            f"from [Dinerstein et al. 2017]({eco.PAPER_DOI}).")


def collection_description(r: dict) -> str:
    return (f"The {r['ecoregions']} terrestrial ecoregions of the world in "
            f"{eco.EXPECTED['biomes']} biomes and {eco.EXPECTED['realms']} "
            "realms, with the Nature Needs Half category of each, from "
            f"[RESOLVE's Ecoregions 2017]({eco.LANDING}) map "
            f"([Dinerstein et al. 2017]({eco.PAPER_DOI})). GeoParquet with every attribute "
            "of RESOLVE's shapefile and a geodesic `area_km2`, a PMTiles copy for maps, "
            "styles in RESOLVE's own ecoregion, biome and Nature Needs Half colours, and "
            "decoded code tables. Read the [agent guide](AGENTS.md) before you query: one "
            "row is 'Rock and Ice', not an ecoregion.")


def build_collection(rep: dict, up: dict, data_dir: Path | None,
                     archives: dict[str, Path]) -> dict:
    cid = eco.CID
    r = rep[cid]
    src = r.get("source", rep["_source"])
    cdir = CAT / cid
    url = f"{PUBLIC}/{cid}/collection.json"
    old = json.loads((cdir / "collection.json").read_text()) if (cdir / "collection.json").exists() else {}
    old_assets = old.get("assets", {})

    def finfo(key: str, name: str) -> dict:
        if data_dir:
            return file_info(data_dir / cid / name)
        if key in old_assets and "file:checksum" in old_assets[key]:
            return {k: old_assets[key][k] for k in ("file:size", "file:checksum")}
        raise SystemExit(f"no {name} in a data dir and no previous checksum; pass --data-dir")

    style_assets = {}
    for st in eco.STYLES:
        spath = cdir / "styles" / f"{st['id']}.json"
        dump(spath, build_style(st, r))
        style_assets[f"style-{st['id']}"] = {
            "href": f"./styles/{st['id']}.json",
            "type": "application/vnd.mapbox.style+json",
            "title": st["title"],
            "description": st["description"].format(n_colors=r["n_colors"]),
            "roles": ["style", "default"] if st["default"] else ["style"],
            **file_info(spath),
        }
    missing = [n for n, _ in r["columns"] if n not in COLUMN_DESC]
    if missing:
        raise SystemExit(f"no description for columns {missing}")
    columns = [{"name": n, "type": col_type(t), "description": COLUMN_DESC[n]}
               for n, t in r["columns"]]
    assets = {
        "data": {
            "href": f"./{cid}.parquet",
            "type": "application/vnd.apache.parquet",
            "title": "Ecoregions 2017, GeoParquet (all attributes, full-resolution polygons)",
            "description": "Every attribute of RESOLVE's shapefile plus `area_km2`, one row "
                           "per ecoregion. Hilbert-ordered, with a bbox covering column.",
            "roles": ["data"],
            **finfo("data", f"{cid}.parquet"),
            "table:primary_geometry": "geometry",
            "table:row_count": r["rows"],
        },
        "pmtiles": {
            "href": f"./{cid}.pmtiles",
            "type": "application/vnd.pmtiles",
            "title": f"Ecoregions 2017, PMTiles (layer: {cid}; every attribute)",
            "description": "Vector tiles, zoom 0 to 9, for the styles below. Polygons are "
                           "simplified for display; query the GeoParquet for full detail.",
            "roles": ["visual"],
            **finfo("pmtiles", f"{cid}.pmtiles"),
            "pmtiles:layers": [cid],
        },
        **style_assets,
    }
    for name, (title, desc) in CODE_TABLES.items():
        ct = r["code_tables"][name]
        assets[f"code-table-{name}"] = {
            "href": f"./{name}.parquet",
            "type": "application/vnd.apache.parquet",
            "title": title,
            "description": desc,
            "roles": ["metadata"],
            **finfo(f"code-table-{name}", f"{name}.parquet"),
            "table:row_count": ct["rows"],
        }
    for key, a in old_assets.items():
        if key.startswith("version-"):
            assets[key] = a
    for label, path in archives.items():
        info = file_info(path)
        prev = old_assets.get(f"version-{label}")
        if prev and prev.get("file:checksum") != info["file:checksum"]:
            raise SystemExit(f"version-{label} already records a different file; "
                             "an archive is never replaced")
        assets[f"version-{label}"] = {
            "href": f"./versions/{label}.parquet",
            "type": "application/vnd.apache.parquet",
            "title": f"Earlier version of this collection, synced {label}",
            "description": "The GeoParquet this collection served before the sync that "
                           "replaced it. Never overwritten.",
            "roles": ["archive"],
            **info,
        }
    if (cdir / "thumbnail.png").exists():
        assets["thumbnail"] = {
            "href": "./thumbnail.png", "type": "image/png",
            "title": "Ecoregions 2017 in RESOLVE's colours over a light basemap",
            "description": "World render of the default style.",
            "roles": ["thumbnail"], **file_info(cdir / "thumbnail.png")}
    assets["source"] = {
        "href": eco.ZIP_URL, "type": "application/zip",
        "title": "RESOLVE Ecoregions2017.zip (ESRI shapefile, the upstream download)",
        "description": "The file this collection was converted from, at RESOLVE's Google "
                       "Cloud Storage bucket, as linked from the Ecoregions 2017 site.",
        "roles": ["source"], "file:size": up["zip"]["content_length"],
        "file:checksum": "1220" + src["zip_sha256"]}

    links = [
        {"rel": "root", "href": "../catalog.json", "type": "application/json", "title": TITLE},
        {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": TITLE},
        {"rel": "self", "href": url, "type": "application/json", "title": CTITLE},
        {"rel": "describedby", "href": "./README.md", "type": "text/markdown",
         "title": "Collection README"},
        {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown",
         "title": "Collection agent guide"},
        {"rel": "via", "href": eco.LANDING, "type": "text/html",
         "title": "RESOLVE Ecoregions 2017 site (original source and download page)"},
        {"rel": "license", "href": eco.LICENSE_URL, "type": "text/html",
         "title": "Creative Commons Attribution 4.0 International (CC BY 4.0)"},
        {"rel": "cite-as", "href": eco.PAPER_DOI, "type": "text/html",
         "title": "Dinerstein et al. 2017, BioScience (DOI)"},
        {"rel": "related", "href": eco.GEE_URL, "type": "text/html",
         "title": "The same dataset in the Google Earth Engine catalog (RESOLVE/ECOREGIONS/2017)"},
        {"rel": "related", "href": GEOCONNEX_L3, "type": "application/json",
         "title": "US EPA Level III Ecoregions in the Geoconnex Portolan catalog"},
        {"rel": "pmtiles", "href": f"./{cid}.pmtiles", "type": "application/vnd.pmtiles",
         "title": f"Ecoregions 2017, PMTiles (layer: {cid})", "pmtiles:layers": [cid]},
        *nav_links(url, CTITLE),
    ]
    coll = {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": EXT,
        "id": cid,
        "title": CTITLE,
        "description": collection_description(r),
        "license": "CC-BY-4.0",
        "keywords": ["ecoregions", "biomes", "biogeographic realms", "Nature Needs Half",
                     "biodiversity", "conservation", "30x30", "RESOLVE", "global",
                     "license:open"],
        "providers": PROVIDERS,
        "attribution": ATTRIBUTION,
        "sci:doi": "10.1093/biosci/bix014",
        "sci:citation": CITATION,
        "extent": {"spatial": {"bbox": [[max(-180.0, r["bbox"][0]), max(-90.0, r["bbox"][1]),
                                         min(180.0, r["bbox"][2]), min(90.0, r["bbox"][3])]]},
                   # The Earth Engine catalog dates the dataset 2017-04-05.
                   "temporal": {"interval": [["2017-04-05T00:00:00Z", "2017-04-05T00:00:00Z"]]}},
        "updated": up["synced"],
        "resolve:source_updated": up["zip"]["last_modified"],
        "assets": assets,
        "links": links,
        "table:row_count": r["rows"],
        "table:columns": columns,
    }
    dump(cdir / "collection.json", coll)
    write_text(cdir / "README.md", collection_readme(coll, rep, up))
    return coll


def legend(r: dict) -> str:
    out = []
    for st in eco.STYLES:
        if st["label_column"]:
            cats = "; ".join(f"{lb} `{c}`" for lb, c, _ in r["profiles"][st["label_column"]])
        else:
            cats = f"each feature's own `COLOR` ({r['n_colors']} distinct colours, no legend)"
        out.append(f"| `{st['id']}`{' (default)' if st['default'] else ''} | {st['title']} | "
                   f"`{st['color_column']}` | {cats} |")
    return ("| Style | Shows | Colour column | Entries |\n|---|---|---|---|\n" + "\n".join(out))


def collection_readme(coll: dict, rep: dict, up: dict) -> str:
    cid = eco.CID
    r = rep[cid]
    url = f"{PUBLIC}/{cid}/collection.json"
    data_url = f"{PUBLIC}/{cid}/{cid}.parquet"
    known = "\n".join(f"- {k}" for k in known_issues(r))
    cols = "\n".join(f"| `{c['name']}` | {c['type']} | {c['description']} |"
                     for c in coll["table:columns"])
    tables = "\n".join(f"| [`{n}.parquet`]({PUBLIC}/{cid}/{n}.parquet) | {d} |"
                       for n, (_t, d) in CODE_TABLES.items())
    return f"""# {coll['title']}

{nav_line(url)}

License: [CC BY 4.0]({eco.LICENSE_URL}), as RESOLVE states on the [Ecoregions 2017 site]({eco.LANDING}) ("Licensed under CC-BY 4.0") and in every feature's `LICENSE` attribute. Attribution: {ATTRIBUTION}.

{coll['description']}

## What the data describes

"Ecoregions, in the simplest definition, are ecosystems of regional extent" ([Earth Engine catalog]({eco.GEE_URL})). Ecoregions 2017 is RESOLVE's revision of the 2001 terrestrial ecoregions map of Olson et al.; Dinerstein et al. 2017 say it differs from the original in four regions: the Arabian Peninsula, some desert and drier ecoregions of Africa, Antarctica and the southeastern United States. The paper assigns each ecoregion to one of four Nature Needs Half categories, from the share of its area that is protected and the share of natural habitat that remains. The file has one row per ecoregion plus one 'Rock and Ice' row (`table:row_count` in [collection.json](collection.json)).

## Columns

| Column | Type | Meaning |
|---|---|---|
{cols}

## Code tables

| Table | Contents |
|---|---|
{tables}

## Quick start

Ecoregion area by biome, from the geodesic `area_km2`:

```sql
SELECT BIOME_NAME, count(*) AS ecoregions, round(sum(area_km2)) AS km2
FROM read_parquet('{data_url}')
WHERE ECO_ID <> 0
GROUP BY BIOME_NAME
ORDER BY km2 DESC;
```

## Map styles

{legend(r)}

## Uses and limits

- Dinerstein et al. 2017 made the map to assess, ecoregion by ecoregion, how far each is from having half its area protected; the Nature Needs Half columns are that assessment.
- It suits global and regional summaries by ecoregion, biome or realm, such as the area query above, and joins on `ECO_ID` to other products built on it, such as the [Earth Engine copy]({eco.GEE_URL}).
- Do not read `NNH` as today's protection status: it is the 2017 assessment.
- Do not use the PMTiles for analysis: tiles are simplified for display. Query the GeoParquet.
- Do not count or average over the 'Rock and Ice' row (`ECO_ID` 0); it is not an ecoregion.

## Known limitations

{known}

## Provenance

- Source: [Ecoregions2017.zip]({eco.ZIP_URL}), linked from the [RESOLVE Ecoregions 2017 site]({eco.LANDING}). Last modified upstream {up['zip']['last_modified'][:10]}.
- Processing: {processing_notes(r, r.get('source', rep['_source']))}
- Updates: see [How this mirror stays current]({REPO}#how-this-mirror-stays-current).

## Citation

{CITATION_MD}
"""


def root(coll: dict, rep: dict, up: dict) -> None:
    url = f"{PUBLIC}/catalog.json"
    desc = ("Mirror of [RESOLVE's Ecoregions 2017]({landing}), the {n} terrestrial ecoregions "
            "of the world in {b} biomes and {rl} realms with their Nature Needs Half categories "
            "([Dinerstein et al. 2017]({doi})), as GeoParquet with PMTiles map tiles, styles "
            "in RESOLVE's colours and decoded code tables. Converted from RESOLVE's shapefile "
            "with attribute values unchanged, under CC BY 4.0. Start with the "
            "[agent guide](AGENTS.md).").format(landing=eco.LANDING, doi=eco.PAPER_DOI,
                                                n=rep[eco.CID]["ecoregions"],
                                                b=eco.EXPECTED["biomes"],
                                                rl=eco.EXPECTED["realms"])
    links = [
        {"rel": "root", "href": "./catalog.json", "type": "application/json", "title": TITLE},
        {"rel": "self", "href": url, "type": "application/json", "title": TITLE},
        {"rel": "describedby", "href": "./README.md", "type": "text/markdown",
         "title": "Catalog README"},
        {"rel": "agents", "href": "./AGENTS.md", "type": "text/markdown",
         "title": "Catalog agent guide"},
        {"rel": "icon", "href": "./_assets/icon.png", "type": "image/png",
         "title": "Leaf over four biome colours (not a RESOLVE logo)"},
        {"rel": "via", "href": eco.LANDING, "type": "text/html",
         "title": "RESOLVE Ecoregions 2017 site (original source)"},
        {"rel": "license", "href": eco.LICENSE_URL, "type": "text/html",
         "title": "Creative Commons Attribution 4.0 International (CC BY 4.0)"},
        {"rel": "related", "href": "https://storage.googleapis.com/harvest-geoconnex-us/stac/catalog.json",
         "type": "application/json",
         "title": "Geoconnex Portolan catalog (holds US EPA Level III Ecoregions)"},
        {"rel": "child", "href": f"./{coll['id']}/collection.json", "type": "application/json",
         "title": coll["title"]},
        *nav_links(url, TITLE),
    ]
    cat = {"type": "Catalog", "stac_version": "1.1.0", "stac_extensions": [SCHEMA],
           "id": SLUG, "title": TITLE, "description": desc,
           "updated": coll["updated"], "links": links}
    dump(CAT / "catalog.json", cat)
    write_text(CAT / "README.md", f"""# {TITLE}

{nav_line(url)}

License: [CC BY 4.0]({eco.LICENSE_URL}), as RESOLVE states on the [Ecoregions 2017 site]({eco.LANDING}). Attribution: {ATTRIBUTION}.

{desc}

Dinerstein et al. 2017 built Ecoregions 2017 to measure, for each ecoregion, how far it is from having half its area protected. The Earth Engine catalog carries the same dataset as [RESOLVE/ECOREGIONS/2017]({eco.GEE_URL}). For finer US ecoregions, see the US EPA Level III Ecoregions in the [Geoconnex catalog]({GEOCONNEX_L3}).

## Collections

| Collection | Rows | Docs |
|---|---|---|
| [{coll['title']}]({browser(PUBLIC + '/' + coll['id'] + '/collection.json')}) | `table:row_count` in [collection.json]({coll['id']}/collection.json) | [README]({coll['id']}/README.md) · [AGENTS.md]({coll['id']}/AGENTS.md) |

The collection has one GeoParquet file with every attribute, a PMTiles file for maps, three styles (ecoregions, biomes, Nature Needs Half) and three code tables; see [AGENTS.md](AGENTS.md).

## Provenance

- Producer: [RESOLVE]({eco.RESOLVE_URL}), with the authors of [Dinerstein et al. 2017]({eco.PAPER_DOI}). Source: [Ecoregions2017.zip]({eco.ZIP_URL}).
- Host: Portolan Mirrors ({CONTACT}), from the [source repository]({REPO}).
- The mirror checks RESOLVE's download each week; see [How this mirror stays current]({REPO}#how-this-mirror-stays-current).

## Citation

{CITATION_MD}
""")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--data-dir", type=Path, help="built files, for sizes and checksums")
    ap.add_argument("--archive", action="append", default=[], metavar="LABEL:PATH",
                    help="record an archived earlier version (tools/sync.py passes this)")
    args = ap.parse_args()
    archives = {}
    for a in args.archive:
        label, path = a.split(":", 1)
        archives[label] = Path(path)
    rep = json.loads((ROOT / "tools" / "build_report.json").read_text())
    up = json.loads((ROOT / "tools" / "upstream.json").read_text())
    coll = build_collection(rep, up, args.data_dir.resolve() if args.data_dir else None, archives)
    root(coll, rep, up)
    print("catalog written")


if __name__ == "__main__":
    main()
