# Terrestrial ecoregions of the world (RESOLVE Ecoregions 2017)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/collection.json) · [Source repository](https://github.com/portolan-mirrors/resolve-ecoregions-2017) · [Report a problem](https://github.com/portolan-mirrors/resolve-ecoregions-2017/issues) · [Hosting repository](https://source.coop/portolan-mirrors/resolve-ecoregions-2017)

License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), as RESOLVE states on the [Ecoregions 2017 site](https://ecoregions.appspot.com/) ("Licensed under CC-BY 4.0") and in every feature's `LICENSE` attribute. Attribution: Ecoregions 2017 © RESOLVE, Dinerstein et al. 2017.

The 846 terrestrial ecoregions of the world in 14 biomes and 8 realms, with the Nature Needs Half category of each, from [RESOLVE's Ecoregions 2017](https://ecoregions.appspot.com/) map ([Dinerstein et al. 2017](https://doi.org/10.1093/biosci/bix014)). GeoParquet with every attribute of RESOLVE's shapefile and a geodesic `area_km2`, a PMTiles copy for maps, styles in RESOLVE's own ecoregion, biome and Nature Needs Half colours, and decoded code tables. Read the [agent guide](AGENTS.md) before you query: one row is 'Rock and Ice', not an ecoregion.

## What the data describes

"Ecoregions, in the simplest definition, are ecosystems of regional extent" ([Earth Engine catalog](https://developers.google.com/earth-engine/datasets/catalog/RESOLVE_ECOREGIONS_2017)). Ecoregions 2017 is RESOLVE's revision of the 2001 terrestrial ecoregions map of Olson et al.; Dinerstein et al. 2017 say it differs from the original in four regions: the Arabian Peninsula, some desert and drier ecoregions of Africa, Antarctica and the southeastern United States. The paper assigns each ecoregion to one of four Nature Needs Half categories, from the share of its area that is protected and the share of natural habitat that remains. The file has one row per ecoregion plus one 'Rock and Ice' row (`table:row_count` in [collection.json](collection.json)).

## Columns

| Column | Type | Meaning |
|---|---|---|
| `OBJECTID` | int32 | Source column. Sequential feature number in RESOLVE's file. Stored as Real in the shapefile, here INTEGER with values unchanged. Not a stable identifier across releases; use `ECO_ID`. |
| `ECO_NAME` | string | Source column. Ecoregion name, unique per row. 'Rock and Ice' is the one row that is not an ecoregion (`ECO_ID` 0). |
| `BIOME_NUM` | int32 | Source column. Biome number, 1 to 14, decoded by `BIOME_NAME` and the `biomes` code table. Stored as Real in the shapefile, here INTEGER. The Rock and Ice row carries 11 (Tundra's number) with `BIOME_NAME` 'N/A'; filter on `BIOME_NAME`, not on `BIOME_NUM`, to exclude it. |
| `BIOME_NAME` | string | Source column. One of the 14 terrestrial biomes of Dinerstein et al. 2017, or 'N/A' for Rock and Ice. |
| `REALM` | string | Source column. Biogeographic realm: Afrotropic, Antarctica, Australasia, Indomalayan, Nearctic, Neotropic, Oceania or Palearctic; 'N/A' for Rock and Ice. The paper speaks of seven realms; the data has these eight. |
| `ECO_BIOME_` | string | Source column. Realm and biome code: a two-letter realm prefix and the two-digit biome number, for example `AF01`. RESOLVE publishes no code list; the `realms` code table gives the prefixes measured per `REALM`. Some Oceania ecoregions carry the Neotropic prefix `NO`, and one row's digits differ from `BIOME_NUM` (the catalog guide, ../AGENTS.md, has the query). |
| `NNH` | int64 | Source column. Nature Needs Half category code, decoded by `NNH_NAME` and the `nnh` code table: 1 Half Protected, 2 Nature Could Reach Half Protected, 3 Nature Could Recover, 4 Nature Imperiled, 0 for Rock and Ice (not assessed). Thresholds are those of Dinerstein et al. 2017. |
| `ECO_ID` | int64 | Source column. RESOLVE's ecoregion identifier, unique per row; 0 is Rock and Ice. The join key to other datasets built on Ecoregions 2017, such as Google Earth Engine's `RESOLVE/ECOREGIONS/2017`. |
| `SHAPE_LENG` | float64 | Source column. Perimeter in the shapefile's geographic coordinates, so in degrees, not metres, like `SHAPE_AREA`. RESOLVE does not document it. |
| `SHAPE_AREA` | float64 | Source column. Area in the shapefile's geographic coordinates, so in square degrees: its ratio to `area_km2` falls from about 12,300 km2 per unit at the equator toward the poles (the catalog guide, ../AGENTS.md, has the query). RESOLVE does not document it; use `area_km2` for areas. |
| `NNH_NAME` | string | Source column. Name of the Nature Needs Half category in `NNH`; 'N/A' for Rock and Ice. |
| `COLOR` | string | Source column. RESOLVE's display colour for the ecoregion, as `#RRGGBB`. Several ecoregions share a colour. The default map style uses it. |
| `COLOR_BIO` | string | Source column. RESOLVE's display colour for the biome, as `#RRGGBB`, one per `BIOME_NAME`. The biomes style uses it. |
| `COLOR_NNH` | string | Source column. RESOLVE's display colour for the Nature Needs Half category, as `#RRGGBB`, one per `NNH_NAME`. The nature-needs-half style uses it. |
| `LICENSE` | string | Source column. The licence RESOLVE attaches to every feature: 'CC-BY 4.0'. |
| `area_km2` | float64 | Derived. Geodesic area of the polygon on the WGS 84 ellipsoid in km2, rounded to 0.1 km2 (DuckDB `ST_Area_Spheroid` on the repaired geometry). Added by this mirror; RESOLVE's own `SHAPE_AREA` is in square degrees. |
| `geometry` | geometry | Ecoregion polygon in OGC:CRS84 (longitude, latitude), as in RESOLVE's shapefile. Invalid source polygons were repaired with `ST_MakeValid`. |
| `bbox` | struct | Derived. Bounding box of `geometry` (GeoParquet 1.1 covering column). |

## Code tables

| Table | Contents |
|---|---|
| [`biomes.parquet`](https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/biomes.parquet) | One row per `BIOME_NUM` and `BIOME_NAME` pair in the data, with RESOLVE's `COLOR_BIO`, the number of rows and the summed `area_km2`. The Rock and Ice row shows as `BIOME_NUM` 11 with `BIOME_NAME` 'N/A'. |
| [`realms.parquet`](https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/realms.parquet) | One row per `REALM`, with the `ECO_BIOME_` prefixes that occur with it, the number of rows and the summed `area_km2`. Measured from the data; RESOLVE publishes no code list. |
| [`nnh.parquet`](https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/nnh.parquet) | One row per `NNH` code, with `NNH_NAME`, `COLOR_NNH`, the category definition from Dinerstein et al. 2017, the number of rows and the summed `area_km2`. |

## Quick start

Ecoregion area by biome, from the geodesic `area_km2`:

```sql
SELECT BIOME_NAME, count(*) AS ecoregions, round(sum(area_km2)) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet')
WHERE ECO_ID <> 0
GROUP BY BIOME_NAME
ORDER BY km2 DESC;
```

## Map styles

| Style | Shows | Colour column | Entries |
|---|---|---|---|
| `ecoregions` (default) | Ecoregions (RESOLVE colours) | `COLOR` | each feature's own `COLOR` (538 distinct colours, no legend) |
| `biomes` | Biomes | `COLOR_BIO` | Boreal Forests/Taiga `#7AB6F5`; Deserts & Xeric Shrublands `#CC6767`; Flooded Grasslands & Savannas `#BEE7FF`; Mangroves `#FE01C4`; Mediterranean Forests, Woodlands & Scrub `#FE0000`; Montane Grasslands & Shrublands `#D6C39D`; N/A `#FFEAAF`; Temperate Broadleaf & Mixed Forests `#00734C`; Temperate Conifer Forests `#458970`; Temperate Grasslands, Savannas & Shrublands `#FEFF73`; Tropical & Subtropical Coniferous Forests `#88CE66`; Tropical & Subtropical Dry Broadleaf Forests `#CCCD65`; Tropical & Subtropical Grasslands, Savannas & Shrublands `#FEAA01`; Tropical & Subtropical Moist Broadleaf Forests `#38A700`; Tundra `#9ED7C2` |
| `nature-needs-half` | Nature Needs Half | `COLOR_NNH` | Half Protected `#257339`; N/A `#E2E2E0`; Nature Could Reach Half Protected `#7BC141`; Nature Could Recover `#F9A91B`; Nature Imperiled `#EE1E23` |

## Uses and limits

- Dinerstein et al. 2017 made the map to assess, ecoregion by ecoregion, how far each is from having half its area protected; the Nature Needs Half columns are that assessment.
- It suits global and regional summaries by ecoregion, biome or realm, such as the area query above, and joins on `ECO_ID` to other products built on it, such as the [Earth Engine copy](https://developers.google.com/earth-engine/datasets/catalog/RESOLVE_ECOREGIONS_2017).
- Do not read `NNH` as today's protection status: it is the 2017 assessment.
- Do not use the PMTiles for analysis: tiles are simplified for display. Query the GeoParquet.
- Do not count or average over the 'Rock and Ice' row (`ECO_ID` 0); it is not an ecoregion.

## Known limitations

- The shapefile has 847 features: the 846 ecoregions of Dinerstein et al. 2017 and one 'Rock and Ice' feature (`ECO_ID` 0) with 'N/A' for biome, realm and Nature Needs Half. Exclude it with `ECO_ID <> 0` when you count ecoregions.
- The Rock and Ice feature has `BIOME_NUM` 11, the number of Tundra. Group by `BIOME_NAME`, or exclude `ECO_ID` 0, before you aggregate by biome number.
- The `ECO_BIOME_` prefix is not always the realm: some Oceania ecoregions carry `NO` (Neotropic), and Socotra Island xeric shrublands is `AF07` with `BIOME_NUM` 13. The [catalog guide](../AGENTS.md) has the query that lists them.
- Dinerstein et al. 2017 speak of seven biogeographic realms; the data has eight `REALM` values, counting Antarctica.
- `SHAPE_AREA` is in square degrees and `SHAPE_LENG` in degrees, not metric units. RESOLVE does not document them. Use `area_km2`.
- 69 source polygons are invalid (DuckDB `ST_IsValid`). They were repaired with `ST_MakeValid`; no feature was dropped.
- This mirror found no published accuracy assessment of the ecoregion boundaries, from RESOLVE or in Dinerstein et al. 2017, so none is given here.

## Provenance

- Source: [Ecoregions2017.zip](https://storage.googleapis.com/teow2016/Ecoregions2017.zip), linked from the [RESOLVE Ecoregions 2017 site](https://ecoregions.appspot.com/). Last modified upstream 2019-05-07.
- Processing: Built by [tools/build_data.py](https://github.com/portolan-mirrors/resolve-ecoregions-2017/blob/main/tools/build_data.py) from `Ecoregions2017.zip` (sha256 `be36d6209e443038d02e309f0447c6e7f2a62f5fe60c605ffe90d064952f2a60`). Every attribute of the shapefile is kept with its value unchanged; `OBJECTID` and `BIOME_NUM` (whole numbers stored as Real) are stored as INTEGER. 69 invalid polygons were repaired with DuckDB `ST_MakeValid`, keeping polygon parts, and every geometry is written as MULTIPOLYGON in OGC:CRS84. `area_km2` is added: the geodesic area on the WGS 84 ellipsoid (`ST_Area_Spheroid`). Rows are in Hilbert order in row groups of 32, with a `bbox` covering column (GeoParquet 1.1). The PMTiles carry every attribute and were built with tippecanoe -Z0 -z9 --simplification=4 --coalesce-densest-as-needed --detect-shared-borders --no-tile-stats. The code tables are grouped from the same file; NNH definitions are quoted from [Dinerstein et al. 2017](https://doi.org/10.1093/biosci/bix014).
- Updates: see [How this mirror stays current](https://github.com/portolan-mirrors/resolve-ecoregions-2017#how-this-mirror-stays-current).

## Citation

Dinerstein, E., D. Olson, A. Joshi, C. Vynne, N. D. Burgess, E. Wikramanayake, N. Hahn, et al. 2017. “An Ecoregion-Based Approach to Protecting Half the Terrestrial Realm.” BioScience 67 (6): 534–545. [doi:10.1093/biosci/bix014](https://doi.org/10.1093/biosci/bix014).
