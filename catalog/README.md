# RESOLVE Ecoregions 2017

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/resolve-ecoregions-2017/catalog.json) · [Source repository](https://github.com/portolan-mirrors/resolve-ecoregions-2017) · [Report a problem](https://github.com/portolan-mirrors/resolve-ecoregions-2017/issues) · [Hosting repository](https://source.coop/portolan-mirrors/resolve-ecoregions-2017)

License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), as RESOLVE states on the [Ecoregions 2017 site](https://ecoregions.appspot.com/). Attribution: Ecoregions 2017 © RESOLVE, Dinerstein et al. 2017.

Mirror of [RESOLVE's Ecoregions 2017](https://ecoregions.appspot.com/), the 846 terrestrial ecoregions of the world in 14 biomes and 8 realms with their Nature Needs Half categories ([Dinerstein et al. 2017](https://doi.org/10.1093/biosci/bix014)), as GeoParquet with PMTiles map tiles, styles in RESOLVE's colours and decoded code tables. Converted from RESOLVE's shapefile with attribute values unchanged, under CC BY 4.0. Start with the [agent guide](AGENTS.md).

Ecoregions 2017 is the standard global frame of terrestrial ecoregions and biomes. Dinerstein et al. 2017 use it to measure, for each ecoregion, how far it is from having half its area protected. The Earth Engine catalog carries the same dataset as [RESOLVE/ECOREGIONS/2017](https://developers.google.com/earth-engine/datasets/catalog/RESOLVE_ECOREGIONS_2017). For finer US ecoregions, see the US EPA Level III Ecoregions in the [Geoconnex catalog](https://storage.googleapis.com/harvest-geoconnex-us/stac/ref-ecoregions_level3/collection.json).

## Collections

| Collection | Rows | Docs |
|---|---|---|
| [Terrestrial ecoregions of the world (RESOLVE Ecoregions 2017)](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/resolve-ecoregions-2017/ecoregions/collection.json) | `table:row_count` in [collection.json](ecoregions/collection.json) | [README](ecoregions/README.md) · [AGENTS.md](ecoregions/AGENTS.md) |

The collection has one GeoParquet file with every attribute, a PMTiles file for maps, three styles (ecoregions, biomes, Nature Needs Half) and three code tables; see [AGENTS.md](AGENTS.md).

## Provenance

- Producer: [RESOLVE](https://www.resolv.org/), with the authors of [Dinerstein et al. 2017](https://doi.org/10.1093/biosci/bix014). Source: [Ecoregions2017.zip](https://storage.googleapis.com/teow2016/Ecoregions2017.zip).
- Host: Portolan Mirrors (nissim@radiant.earth), from the [source repository](https://github.com/portolan-mirrors/resolve-ecoregions-2017).
- The mirror checks RESOLVE's download each week; see [How this mirror stays current](https://github.com/portolan-mirrors/resolve-ecoregions-2017#how-this-mirror-stays-current).

## Citation

Dinerstein, E., D. Olson, A. Joshi, C. Vynne, N. D. Burgess, E. Wikramanayake, N. Hahn, et al. 2017. “An Ecoregion-Based Approach to Protecting Half the Terrestrial Realm.” BioScience 67 (6): 534–545. https://doi.org/10.1093/biosci/bix014.
