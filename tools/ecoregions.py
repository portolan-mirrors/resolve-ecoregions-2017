"""Shared facts about the RESOLVE Ecoregions 2017 download, used by the build,
the catalog generator, the sync job and the tests.

Every number in EXPECTED was measured from Ecoregions2017.zip as RESOLVE
serves it since 2019-05-07 (ETag 5d568e0d7b25602a12bba18baf0b03ba, the MD5 of
the zip). The build stops when a new zip does not match them, so a changed
release is reviewed by a person before it is published.
"""
from __future__ import annotations

ZIP_URL = "https://storage.googleapis.com/teow2016/Ecoregions2017.zip"
LANDING = "https://ecoregions.appspot.com/"
PAPER_DOI = "https://doi.org/10.1093/biosci/bix014"
PAPER_URL = "https://academic.oup.com/bioscience/article/67/6/534/3102935"
GEE_URL = "https://developers.google.com/earth-engine/datasets/catalog/RESOLVE_ECOREGIONS_2017"
RESOLVE_URL = "https://www.resolv.org/"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
USER_AGENT = ("portolan-mirror-sync/1.0 "
              "(+https://github.com/portolan-mirrors/resolve-ecoregions-2017)")

CID = "ecoregions"
SHP = "Ecoregions2017.shp"
# The members of the zip, by name. The build refuses a zip with others.
MEMBERS = ["Ecoregions2017.dbf", "Ecoregions2017.prj", "Ecoregions2017.shp",
           "Ecoregions2017.shx"]

# The upstream columns in their shapefile order, with the DuckDB type the
# build stores. OBJECTID and BIOME_NUM are whole numbers that the shapefile
# stores as Real; the build casts them to INTEGER (values unchanged).
COLUMNS = [
    ("OBJECTID", "INTEGER"), ("ECO_NAME", "VARCHAR"), ("BIOME_NUM", "INTEGER"),
    ("BIOME_NAME", "VARCHAR"), ("REALM", "VARCHAR"), ("ECO_BIOME_", "VARCHAR"),
    ("NNH", "BIGINT"), ("ECO_ID", "BIGINT"), ("SHAPE_LENG", "DOUBLE"),
    ("SHAPE_AREA", "DOUBLE"), ("NNH_NAME", "VARCHAR"), ("COLOR", "VARCHAR"),
    ("COLOR_BIO", "VARCHAR"), ("COLOR_NNH", "VARCHAR"), ("LICENSE", "VARCHAR"),
]
# Derived by the build, after the upstream columns.
DERIVED = ["area_km2", "geometry", "bbox"]

# The 2019-05-07 zip. 846 ecoregions (Dinerstein et al. 2017) plus one
# "Rock and Ice" feature with ECO_ID 0 and N/A for biome, realm and NNH.
EXPECTED = {
    "rows": 847,
    "ecoregions": 846,
    "biomes": 14,
    "realms": 8,
    "invalid_polygons": 69,
    "license": "CC-BY 4.0",
    "realm_prefixes": ["AF", "AN", "AU", "IN", "NE", "NO", "OC", "PA"],
}

# NNH categories as Dinerstein et al. 2017 define them (Methods, "Nature
# Needs Half" assessment). The NNH_NAME values are the publisher's.
NNH_DEFINITIONS = {
    0: "Not assessed: the Rock and Ice feature (ECO_ID 0), which is not an ecoregion.",
    1: "Half Protected: more than 50% of the ecoregion's area is protected.",
    2: "Nature Could Reach Half Protected: less than 50% is protected, but protected "
       "area plus unprotected natural habitat remaining is more than 50%.",
    3: "Nature Could Recover: protected area plus remaining natural habitat is less "
       "than 50% but more than 20%.",
    4: "Nature Imperiled: protected area plus remaining natural habitat is 20% or less.",
}

# Map styles. Each colours polygons with one of RESOLVE's own colour columns.
STYLES = [
    {"id": "ecoregions", "title": "Ecoregions (RESOLVE colours)", "color_column": "COLOR",
     "label_column": None, "default": True,
     "description": "Each ecoregion in its own RESOLVE colour from the `COLOR` column, as on "
                    "the Ecoregions 2017 map. The 847 features share {n_colors} colours, so this style "
                    "has no legend; hover a polygon or query `ECO_NAME`."},
    {"id": "biomes", "title": "Biomes", "color_column": "COLOR_BIO",
     "label_column": "BIOME_NAME", "default": False,
     "description": "The 14 biomes in RESOLVE's biome colours (`COLOR_BIO`), one legend entry "
                    "per `BIOME_NAME`. 'N/A' is the Rock and Ice row (`ECO_ID` 0), which is not an "
                    "ecoregion."},
    {"id": "nature-needs-half", "title": "Nature Needs Half", "color_column": "COLOR_NNH",
     "label_column": "NNH_NAME", "default": False,
     "description": "The four Nature Needs Half categories of Dinerstein et al. 2017 in "
                    "RESOLVE's colours (`COLOR_NNH`), one legend entry per `NNH_NAME`. 'N/A' is the "
                    "Rock and Ice row, which was not assessed."},
]

# Rows per GeoParquet row group (tools/build_data.py).
ROW_GROUP = 32

# Every attribute goes into the tiles: the table is small.
TILE_COLUMNS = [c for c, _ in COLUMNS] + ["area_km2"]

# tippecanoe: whole world at z0, coastline detail by z9. --coalesce-densest
# keeps tiles under 500 KB without dropping polygons; the GeoParquet has
# full detail.
TIPPECANOE_ARGS = [
    "-Z0", "-z9",
    "--simplification=4",
    "--coalesce-densest-as-needed",
    "--detect-shared-borders",
    "--no-tile-stats",
]
