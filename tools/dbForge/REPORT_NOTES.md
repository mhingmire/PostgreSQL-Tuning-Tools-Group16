# dbForge report-writing notes (P3)

Use alongside `documentation/methodology/P3_REPORT_NOTES.md`; do not overwrite the existing experiment notes.

- Describe the desktop profiler as a complementary interactive diagnostic tool, tested against PostgreSQL 17 in Docker via host port 5433.
- Separate native visual observations from manual PostgreSQL catalog queries and manually chosen tuning actions.
- Strongest preliminary visual examples: missing-index scan/sort and disk-spilling sort. Formal Experiment 3 results are independent performance evidence, not automatic dbForge recommendations.
- Professional trial 30 days; Standard and Professional include Query Profiler. Vendor pricing and sources are in EVALUATION.md.
- Limitations: no verified automated recommendations, report export, tool-specific overhead measurement or exact-scenario detection score yet.
- Before submission: locate original screenshots, record installed build if available, map to official scenario probes, apply group scoring rubric, and cross-review with teammate results.

## Screenshot verification (16 supplied images)
See EVALUATION.md section 8 for exact evidence and file names. Demonstration-only score 4/16, not an official common-scenario score. Proposed capabilities 3/2/1/3 (bottleneck/index/recommendations/reporting). S08 single observation: 1040.986 to 849.501 ms, 18.39% reduction, external merge to quicksort. S01 optimized screenshot not supplied; do not claim verified before/after. Use S01 top operations, S03 statistics, and S08 spill/optimized pair in report as space allows. Do not conflate manual SQL with automated recommendations.

## Official dbForge validation — December 6, 2026
Proposed detection 4/16; capabilities 3/2/1/3 (9/20). See tools/dbForge/EVALUATION.md §7 for exact metrics and screenshot references. Manual SQL findings are not automatic tool recommendations. S05 pagination warning is a methodological caveat; S06–S08 used pagination disabled. Residual S03 index initially changed S06 access path; corrected date screenshot shows parallel sequential scan. Record final S08 restore and verify baseline work_mem and configuration overrides before claiming cleanup. S07/S08 setting confirmations were not supplied. S04 restore reported UPDATE 0; suffix cleanup cannot be inferred from that output. No new formal optimization benchmark is needed. Keep preliminary baseline separate from P1 formal baseline. P3 review supports pgBadger 5/16 based on P1 narrative; pgMustard and postgresqltuner scores await owners.
