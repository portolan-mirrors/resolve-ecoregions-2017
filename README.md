# RESOLVE Ecoregions 2017: Portolan mirror

A [Portolan](https://www.portolan-sdi.org/) catalog of [RESOLVE's Ecoregions 2017](https://ecoregions.appspot.com/)
map (Dinerstein et al. 2017): the 846 terrestrial ecoregions of the world in 14 biomes and 8 realms,
with their Nature Needs Half categories, as GeoParquet with PMTiles map tiles, styles in RESOLVE's own
colours, decoded code tables and documentation.

- Catalog: <https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/catalog.json>
- Hosting page: <https://source.coop/portolan-mirrors/resolve-ecoregions-2017>
- Data browser: <https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/resolve-ecoregions-2017/catalog.json>
- Request: [portolan-data#121](https://github.com/portolan-sdi/portolan-data/issues/121)
- Contact: nissim@radiant.earth

| File in `ecoregions/` | What it holds |
|---|---|
| `ecoregions.parquet` | one row per ecoregion (plus one 'Rock and Ice' row): every attribute of RESOLVE's shapefile, a geodesic `area_km2`, full-resolution polygons |
| `ecoregions.pmtiles` | vector tiles, zoom 0 to 9, every attribute |
| `biomes.parquet`, `realms.parquet`, `nnh.parquet` | code tables for `BIOME_NUM`, `REALM` / `ECO_BIOME_` and `NNH` |
| `styles/` | ecoregions (`COLOR`, default), biomes (`COLOR_BIO`) and Nature Needs Half (`COLOR_NNH`) |

## License

The data is Ecoregions 2017 © RESOLVE, licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): the
[Ecoregions 2017 site](https://ecoregions.appspot.com/) says "Licensed under CC-BY 4.0", and every
feature carries `LICENSE` = "CC-BY 4.0". The BioScience article itself is published under its own
licence (CC BY-NC); this mirror carries the data, not the article. Cite:

> Dinerstein, E., D. Olson, A. Joshi, C. Vynne, N. D. Burgess, E. Wikramanayake, N. Hahn, et al. 2017.
> "An Ecoregion-Based Approach to Protecting Half the Terrestrial Realm." BioScience 67 (6): 534–545.
> [doi.org/10.1093/biosci/bix014](https://doi.org/10.1093/biosci/bix014).

The code in this repository is under the license in [LICENSE](LICENSE).

## Quick start

Ecoregion area by biome (DuckDB):

```sql
SELECT BIOME_NAME, count(*) AS ecoregions, round(sum(area_km2)) AS km2
FROM read_parquet('https://data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/ecoregions.parquet')
WHERE ECO_ID <> 0
GROUP BY BIOME_NAME
ORDER BY km2 DESC;
```

It returns one row per biome, 14 in all, largest first. `ECO_ID <> 0` drops the 'Rock and Ice' row, which is not an ecoregion. See the
[agent guide](catalog/AGENTS.md) for that and the other quirks.

## How this mirror stays current

Ecoregions 2017 is a fixed release: RESOLVE's zip was last modified on 2019-05-07. The
[Sync workflow](.github/workflows/sync.yml) runs every Wednesday with no person or agent involved:

1. **Probe** (two requests, about 30 KB): `HEAD` the zip for its ETag (Google Cloud Storage sets it
   to the file's MD5), Last-Modified and size, and read the Ecoregions 2017 site for the zip links on
   it and its "Licensed under CC-BY 4.0" statement. Compare with [`tools/upstream.json`](tools/upstream.json).
   Most weeks the run stops here.
2. **Rebuild**, only when the zip changed: run `tools/build_data.py` on the new zip. Its count guards
   stop the run if the release no longer matches what the docs describe. The order-independent row
   hash is compared with [`tools/build_report.json`](tools/build_report.json); if the rows are the
   same, only the metadata is refreshed. Otherwise the outgoing GeoParquet is checked against its
   `file:checksum` and archived as `versions/<date>.parquet` (never overwritten), then the new data
   and the metadata are uploaded with the portolan-mirrors org OIDC role. A separate job commits the
   new metadata.
3. **New release or licence change**: if the site links a different zip, or no longer states
   CC BY 4.0, the run fails and opens an issue for a person to review. Nothing is ingested.

A [Docs check](.github/workflows/docs-check.yml) runs every documented query against the bucket
each week, runs rashid on the published catalog, and opens an issue when either fails.

## Working on it

See [AGENTS.md](AGENTS.md) for the generators, the rebuild commands and the publish path, and
[docs/conformance.md](docs/conformance.md) for the validator gate.
