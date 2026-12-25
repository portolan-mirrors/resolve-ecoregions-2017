# Grade pass 1: C

Local tree at 57349b3 (with sync tooling). One unsupported claim in the root README ("the standard global frame") triggers the honesty cap; without it the catalog would be B, close to A.

| Area | Grade | Main reason |
|---|---|---|
| Machine contract | A | rashid 0 errors / 0 warnings; every column described; codes decoded |
| Honesty | C | F1 unsupported claim; F2 hand-written counts |
| Documentation | B | complete at both levels; bare DOI URLs (F3); no uses section (F5) |
| Access | A | 7 queries and 7 claim checks pass on published URLs |
| Visuals | B | good thumbnail, three styles, legends match; unexplained 'N/A' entry (F4) |
| Organization | A | one dataset, one collection |
| Maintenance | A | updated, via, contact, nav links, generated docs |
| Concision | A | no filler |

A requirements: all met (git, ci, logo; registry waived). A+: candid not met.

## Findings

1. **F1 (invented, unsupported)** root README: "Ecoregions 2017 is the standard global frame…". Fix: remove or source it.
2. **F2 (minor, drift-prone)** README counts "seven Oceania ecoregions", "1 to 847" by hand. Fix: point to the query.
3. **F3 (minor)** citations end with a bare DOI URL. Fix: markdown link.
4. **F4 (minor)** legends show 'N/A' without saying it is the Rock and Ice row. Fix: say so in the style descriptions.
5. **F5 (minor)** no suggested/inappropriate uses section. Fix: add a sourced one.

## Not checked

doi.org refused the link checker (403); www.resolv.org reset the connection. Facts: [facts.json](facts.json).
