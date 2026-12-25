# AGENTS.md: ecoregions

Data: `https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet` (GeoParquet 1.1, CRS84, `bbox` covering column). Read the [catalog guide](../AGENTS.md) first for the Rock and Ice row and the `SHAPE_AREA` unit.

## What a row is

One terrestrial ecoregion of RESOLVE's Ecoregions 2017 map, with its biome, its biogeographic realm and its Nature Needs Half category, plus one 'Rock and Ice' row (`ECO_ID` 0) that is not an ecoregion. Dinerstein et al. 2017 analyse "all 846 terrestrial ecoregions" in "the Earth's 14 terrestrial biomes". `ECO_ID` and `ECO_NAME` are unique.
<!-- SELECT 1 WHERE (SELECT count(DISTINCT ECO_ID) <> count(*) OR count(DISTINCT ECO_NAME) <> count(*) FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet')) -->

## Columns that need decoding

- `BIOME_NUM` and `BIOME_NAME`: the biome, 1 to 14. `biomes.parquet` lists each pair with RESOLVE's `COLOR_BIO`.
- `NNH` and `NNH_NAME`: the Nature Needs Half category. `nnh.parquet` gives each code with the definition from the paper's Methods: 1 Half Protected (more than 50% of the ecoregion protected), 2 Nature Could Reach Half Protected (less than 50% protected, but protected area plus remaining natural habitat over 50%), 3 Nature Could Recover (that sum less than 50% but more than 20%), 4 Nature Imperiled (that sum 20% or less). 0 is the Rock and Ice row.
- `ECO_BIOME_`: a realm prefix and the biome number. `realms.parquet` lists the prefixes that occur with each `REALM`.
- `COLOR`, `COLOR_BIO`, `COLOR_NNH`: RESOLVE's display colours as `#RRGGBB`. The three styles use them.

## Recipes

Ecoregion area by biome. This is the query that portolan-data#121 asks for:

```sql
SELECT BIOME_NAME, count(*) AS ecoregions, round(sum(area_km2)) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet')
WHERE ECO_ID <> 0
GROUP BY BIOME_NAME
ORDER BY km2 DESC;
```

Ecoregions per Nature Needs Half category, with the definition from the code table. The counts match the paper: 98 Half Protected, 313 Nature Could Reach Half, 228 Nature Could Recover and 207 Nature Imperiled.
<!-- SELECT p.NNH FROM (VALUES (1, 98), (2, 313), (3, 228), (4, 207)) p(NNH, n)
     LEFT JOIN (SELECT NNH, count(*) AS n FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet') WHERE ECO_ID <> 0 GROUP BY NNH) d USING (NNH)
     WHERE d.n IS DISTINCT FROM p.n -->

```sql
SELECT n.NNH, n.NNH_NAME, count(*) AS ecoregions, n.definition
FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet') e
JOIN read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/nnh.parquet') n USING (NNH)
WHERE e.ECO_ID <> 0
GROUP BY ALL ORDER BY n.NNH;
```

The ecoregion at a point (Nairobi), with the `bbox` column to skip row groups:

```sql
INSTALL spatial; LOAD spatial;
SELECT ECO_ID, ECO_NAME, BIOME_NAME, REALM, NNH_NAME
FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet')
WHERE bbox.xmin <= 36.82 AND bbox.xmax >= 36.82 AND bbox.ymin <= -1.29 AND bbox.ymax >= -1.29
  AND ST_Contains(geometry, ST_Point(36.82, -1.29));
```

## Quirks

- The Rock and Ice row has `BIOME_NUM` 11, which is also Tundra's number, and `BIOME_NAME` 'N/A'. Group by `BIOME_NAME`, or exclude `ECO_ID` 0, before you aggregate by biome.
- Some source polygons were invalid and were repaired with `ST_MakeValid`; no row was dropped. The collection README's provenance section gives the count.
- The geometry is the full-resolution shapefile geometry and makes up nearly all of the file (`file:size` of the `data` asset in [collection.json](collection.json)). To list or join attributes, select the columns you need and leave out `geometry`.

## Provenance

Built by `tools/build_data.py` in the [source repository](https://github.com/portolan-mirrors/resolve-ecoregions-2017) from [Ecoregions2017.zip](https://storage.googleapis.com/teow2016/Ecoregions2017.zip). The README's provenance section names the zip's checksum.
