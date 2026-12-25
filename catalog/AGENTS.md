# AGENTS.md: RESOLVE Ecoregions 2017

Every claim here is quoted from [Dinerstein et al. 2017](https://doi.org/10.1093/biosci/bix014) or the [RESOLVE Ecoregions 2017 site](https://ecoregions.appspot.com/), or measured from the data with the query beside it.

Root: `https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/catalog.json`.

## What this catalog holds

One collection, [ecoregions](ecoregions/AGENTS.md): RESOLVE's Ecoregions 2017 shapefile as one GeoParquet file, one row per ecoregion, with every source attribute and a geodesic `area_km2`. It also has a PMTiles file for maps, three styles and three code tables (`biomes`, `realms`, `nnh`).

| File | One row per | Key |
|---|---|---|
| `ecoregions/ecoregions.parquet` | ecoregion, plus one 'Rock and Ice' row | `ECO_ID` (unique) |
| `ecoregions/biomes.parquet` | `BIOME_NUM`, `BIOME_NAME` pair | `BIOME_NAME` |
| `ecoregions/realms.parquet` | `REALM` | `REALM` |
| `ecoregions/nnh.parquet` | Nature Needs Half category | `NNH` |

## Join keys

`ECO_ID` (BIGINT) is RESOLVE's ecoregion identifier and is unique. It is the key that other products built on Ecoregions 2017 carry, such as the [Earth Engine copy](https://developers.google.com/earth-engine/datasets/catalog/RESOLVE_ECOREGIONS_2017). Join the code tables on `BIOME_NAME`, `REALM` or `NNH`. `BIOME_NUM` is not unique in `biomes.parquet`: 11 is both Tundra and the Rock and Ice row.

<!-- SELECT ECO_ID FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet') GROUP BY ECO_ID HAVING count(*) > 1 -->
<!-- SELECT 1 WHERE (SELECT list_sort(list(BIOME_NAME)) FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/biomes.parquet') WHERE BIOME_NUM = 11) <> ['N/A', 'Tundra'] -->

## Quirks that produce silently wrong answers

- **847 rows, 846 ecoregions.** One row is 'Rock and Ice' (`ECO_ID` 0), with 'N/A' for biome, realm and Nature Needs Half. It is the largest polygon by area, so leaving it in a sum or an average distorts the result.
  <!-- SELECT ECO_NAME FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet') WHERE ECO_ID <> 0 AND area_km2 >= (SELECT area_km2 FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet') WHERE ECO_ID = 0) -->
  Exclude it with `WHERE ECO_ID <> 0`. This returns 846:

```sql
SELECT count(*) AS ecoregions
FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet')
WHERE ECO_ID <> 0;
```

- **`SHAPE_AREA` is in square degrees.** RESOLVE does not document it. One square degree is about 12,300 km2 at the equator and less toward the poles, which this shows. Use `area_km2`:

```sql
SELECT round((bbox.ymin + bbox.ymax) / 2, -1) AS latitude_band,
       round(median(area_km2 / SHAPE_AREA)) AS km2_per_shape_area_unit
FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet')
WHERE ECO_ID <> 0
GROUP BY ALL ORDER BY latitude_band;
```

- **The `ECO_BIOME_` prefix is not always the realm.** Seven Oceania ecoregions carry the Neotropic prefix `NO` (the query below lists them), and Socotra Island xeric shrublands is `AF07` with `BIOME_NUM` 13. Use `REALM` and `BIOME_NAME`, not the code:

```sql
SELECT ECO_NAME, REALM, ECO_BIOME_, BIOME_NUM
FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet')
WHERE ECO_ID <> 0
  AND (TRY_CAST(right(ECO_BIOME_, 2) AS INTEGER) <> BIOME_NUM
       OR (left(ECO_BIOME_, 2) = 'NO' AND REALM <> 'Neotropic'))
ORDER BY ECO_NAME;
```

- **Eight realms, not seven.** The paper refers to "the seven biogeographical realms"; `REALM` has eight values, counting Antarctica.
  <!-- SELECT 1 WHERE (SELECT count(DISTINCT REALM) FILTER (WHERE REALM <> 'N/A') FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet')) <> 8
       OR NOT EXISTS (SELECT 1 FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet') WHERE REALM = 'Antarctica') -->
- **`COLOR` is not unique.** Several ecoregions share a display colour, so do not use it as a key.
  <!-- SELECT 1 WHERE (SELECT count(DISTINCT COLOR) = count(*) FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet')) -->

## Related data

- The [Earth Engine catalog](https://developers.google.com/earth-engine/datasets/catalog/RESOLVE_ECOREGIONS_2017) carries the same dataset as `RESOLVE/ECOREGIONS/2017`, with the same columns except `ECO_BIOME_`, so `ECO_ID` joins the two.
- For finer ecoregions in the United States, the [Geoconnex catalog](https://storage.googleapis.com/harvest-geoconnex-us/stac/ref-ecoregions_level3/collection.json) holds US EPA Level III Ecoregions. They are a different classification; no key joins them to this one, so join by geometry.

## CRS

All geometry is OGC:CRS84 (longitude, latitude in degrees), as in RESOLVE's shapefile. The GeoParquet has a `bbox` covering column; filter on it before a spatial predicate to skip row groups.

## Structure

The collection has its GeoParquet (`data` asset), the PMTiles file (`pmtiles` link and asset), three styles under `styles/`, the code tables (`metadata` assets), a thumbnail, and a `source` asset that links RESOLVE's zip. Assets and structural links resolve relative to the object that carries them. Column descriptions are in the collection's `table:columns`.
