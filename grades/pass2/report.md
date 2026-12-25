# Grade pass 2: A

Local tree at 0f36b05 (with sync tooling). All pass 1 findings are fixed; rashid is clean, every documented query and claim check passes, and the A requirements are met. A+ is missing only a statement on boundary accuracy.

| Area | Grade | Main reason |
|---|---|---|
| Machine contract | A | rashid 0 errors / 0 warnings; every column described; codes decoded with code tables |
| Honesty | A | claims sourced or measured; 7 claim checks hold |
| Documentation | A | complete at both levels, with uses and limits |
| Access | A | 7 queries on published URLs, including a join and a bbox point lookup |
| Visuals | A | thumbnail passes; three data-driven styles; legends match |
| Organization | A | one dataset, one collection |
| Maintenance | A | updated, via, contact, nav links, generated docs |
| Concision | B | the NNH 2017 caveat appears twice (F1) |

A requirements: all met (registry waived). A+: candid not met (F2).

## Findings

1. **F1 (minor, duplicated)** the 2017 NNH caveat is in both "Uses and limits" and "Known limitations". Fix: keep one.
2. **F2 (minor, missing)** no statement that RESOLVE publishes no boundary accuracy assessment. Fix: say so.

## Not checked

doi.org refused the link checker (403) and www.resolv.org reset the connection. Facts: [facts.json](facts.json).
