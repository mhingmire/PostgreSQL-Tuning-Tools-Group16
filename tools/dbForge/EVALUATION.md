# Tool Evaluation: dbForge Studio for PostgreSQL

- Primary evaluator: P3 (Atika); group cross-review pending.
- Vendor: Devart.
- Category: Commercial desktop SQL IDE and visual query profiler.
- Status: Preliminary observations documented; exact-scenario evidence and scoring pending.

## 1. Purpose and architecture
The desktop client connects over TCP to the PostgreSQL server and presents query plans, operation costs and database objects interactively. PostgreSQL performs the query execution; the client displays the resulting information. This complements historical log analysis rather than replacing it.

## 2. Installation and setup
The evaluation used the Professional trial on Windows with PostgreSQL 17 in Docker, database `tuning_lab`, user `projectuser`. The evaluator used localhost:5433 mapped to container port 5432 because host port 5432 was occupied. Other group members may use the default port. Credentials remain in local configuration and must not be committed. See `connection_and_profiler_guide.md`. Exact installed build and setup duration were not recorded in the available evidence.

## 3. Data sources
Visual Query Profiler (Plan Diagram, Plan Tree and Top Operations), SQL editor, schema/index inspection and manually executed PostgreSQL catalog/statistics queries. Manual EXPLAIN ANALYZE and pgstattuple evidence is distinguished from native profiler features.

## 4. Features tested
- [x] Visual query-plan inspection (S01, S06, S07, S08 demonstrations).
- [x] SQL editor and manual index/catalog inspection (S02, S03).
- [x] Manual storage and configuration inspection (S04, S05).
- [ ] Dedicated server monitor and exportable profiler reports: not verified.
- [ ] AI recommendations: not evaluated.

## 5. Four core evaluation criteria
1. Bottleneck identification: Visual plans and operation costs make scans, joins and sorts visible. A visible operator is not by itself evidence of an inefficient operation.
2. Index analysis: Index metadata and query-plan access paths support manual diagnosis. Automatic duplicate/unused-index warnings were not demonstrated.
3. Tuning recommendations: The evaluator manually derived the tested index and memory changes. No autonomous recommendation was verified; do not attribute these changes to the tool.
4. Reporting: Interactive plan diagrams, trees and top-operation views support explanation. Standalone report export and historical aggregation were not verified.

## 6. Experimental observations (S01–S08)
These are preliminary demonstrations from the evaluator's recorded observations, not a completed run of the official scenario suite. All 16 supplied screenshots were reviewed. They establish the observations below, subject to the qualifications stated.

| Scenario | Observed evidence | Method | Qualification |
|---|---|---|---|
| S01 missing index | Returned-order query: sequential scan and separate sort; the root Limit node took 248.780 ms and the scan accounted for 94.21% of estimated cost. An earlier reported optimized plan is not among the 16 supplied screenshots and is not treated as verified. | Visual profiler | Single observations; not the formal Experiment 1 result. |
| S02 duplicate indexes | Two manually created customer_id duplicates, each reported as 3776 kB. | Manual catalog query | No automatic redundant-index alert demonstrated. |
| S03 unused indexes | Test amount index reported zero scans and approximately 11 MB. | Manual statistics query | Zero scans over an observation window do not establish that an index is unnecessary. |
| S04 table bloat | Isolated test copy after update: 20,000 dead tuples and reported 44.95% dead-tuple proportion. | Manual pgstattuple | Different table from original comparison; not a controlled before/after result for the official S04. |
| S05 poor configuration | Inspected shared_buffers, work_mem, effective_cache_size, maintenance_work_mem, max_connections and random_page_cost. | Manual pg_settings query | Inspecting settings does not establish that they are poor; no automatic tuning advice demonstrated. |
| S06 slow sequential scans | Nonmatching full_name query displayed a sequential scan. | Visual profiler | Does not establish a non-SARGable predicate or reproduce the official S06. |
| S07 inefficient joins | Region/segment aggregation showed hash join and scan costs. | Visual profiler | Hash join is not intrinsically inefficient; official type-cast and low-memory probes require matching evidence. |
| S08 sorting and temporary files | Sort over 500,000 orders; manual EXPLAIN recorded external merge with 20,608 kB disk, then quicksort with session work_mem 64 MB. Recorded execution times 1040.986 and 849.501 ms. | Visual profiler and manual EXPLAIN | Single observations; not the formal Experiment 1 benchmark. |

## 7. Ground-truth detection score
Official shared-scenario score: pending / 16. Preliminary demonstration-only scores S01–S08: 1, 0, 0, 0, 0, 1, 1, 1 (4/16). These are not comparable to the official scenario scores because the queries and conditions differ. Zero means no native detection demonstrated in these examples, not proof of incapability. Proposed capability ratings (1–5), limited to observed features: bottleneck identification 3; index analysis 2; tuning recommendations 1; reporting 3. Rationale: useful plan-level diagnosis and manual index inspection; no verified specific automated advice; clear interactive views but no verified standalone exports or workload-wide reporting. Cross-review pending.

## 8. Screenshots and raw outputs
All screenshots are stored locally by the evaluator in `reports/screenshots/dbforge/` as PNG files. The uploaded WebP copies were reviewed. Evidence inventory:

| Scenario | Files (relative to screenshot directory) | Verified details |
|---|---|---|
| S01 | S01_dbforge_before_plan.png; S01_dbforge_before_plan_tree.png; S01_dbforge_before_top_operations.png | LIMIT 25; cost 17673.77; root node 248.780 ms; scan 94.21% estimated cost. |
| S02 | S02_dbforge_duplicate_indexes.png | Two test indexes each 3776 kB; definitions truncated in grid; manual inspection, no alert. |
| S03 | S03_dbforge_unused_indexes.png | Test amount index 11 MB, zero scans; primary key also zero, illustrating why scan count alone is insufficient. |
| S04 | S04_dbforge_before_bloat.png; S04_dbforge_after_bloat.png | customers: 3522560 bytes, 22 dead tuples, 0.1% dead space; separate p3_bloat_test: 6873088 bytes, 20000 dead tuples, 44.95% dead space. Both 20000 live tuples. |
| S05 | S05_dbforge_configuration.png | shared_buffers 256 MB, effective_cache_size 768 MB, maintenance_work_mem 64 MB, work_mem 4 MB, max_connections 100, random_page_cost 1.1. No degraded-settings warning demonstrated. |
| S06 | S06_dbforge_plan_diagram.png; S06_dbforge_top_operations.png | full_name lookup, zero rows, scan node 14.503 ms and estimated cost 680. |
| S07 | S07_dbforge_plan_diagram.png; S07_dbforge_top_operations.png | region/segment aggregate; hash join node 366.565 ms, root sort 558.905 ms; orders scan 77.56% estimated cost. |
| S08 | S08_dbforge_plan_diagram.png; S08_dbforge_top_operations.png; S08_dbforge_disk_spill.png; S08_optimized_work_mem.png | 500000 rows, sort 75% estimated cost. Manual EXPLAIN: external merge 20608 kB disk, temp read 2576/written 2584 blocks, execution 1040.986 ms; with SET LOCAL work_mem=64MB quicksort 35726 kB memory, no reported temp blocks, 849.501 ms (18.39% reduction). |

Percent Cost is an estimated planner-cost share, not measured elapsed-time share. Use actual node times and explicit EXPLAIN Execution Time, not the profiler header, whose displayed units are inconsistent. S08 is a single-run demonstration, not a formal replication of Experiment 1. No standalone profiler export verified. Experiment 3 raw plans corroborate optimization mechanisms but do not establish dbForge detection.

## 9. Setup effort
Windows installation, trial activation and creation of a TCP connection profile were sufficient to connect to the local test server. A host-port conflict required mapping 5433 to 5432. Interactive profiling requires selecting and executing representative SQL. Setup time, tool-specific overhead and exact version were not measured here; use the shared overhead study only where it actually covers this tool.

## 10. Cost and licensing
Devart lists Express (free), Standard (starting at $89.95/year) and Professional (starting at $139.95/year). Query Profiler is offered in Standard and Professional. The Professional trial lasts 30 days, after which the application switches to limited Express unless licensed. AI Assistant licensing is separate and its recommendations were not tested. Prices are vendor-listed starting amounts, checked 4 December 2026; no purchase cost is claimed. The evaluation was on Windows; other operating systems were not tested.

## 11. Limitations
- Interactive plan analysis requires query selection and interpretation; no verified automatic workload-wide diagnosis.
- Manual catalog findings depend on statistics collection windows, permissions and available extensions.
- Running EXPLAIN ANALYZE executes the query and may affect data or runtime; use controlled test queries and restoration procedures.
- No validated profiler-export, dedicated server-monitor or AI recommendation results.
- Paid feature availability and trial expiry affect reproducibility; retain SQL and raw plans independently.
- Preliminary demonstrations differ from official scenario probes in several cases; do not directly rank tools using unmatched conditions.

## 12. Final assessment
dbForge is useful for interactive visualization and manual investigation, especially explaining query-plan changes. The available observations support this qualitative finding, not a final quantitative detection score. Complete the evidence inventory and common-scenario mapping before finalizing the cross-tool comparison. Formal optimization performance is reported separately in `experiments/optimization/EXPERIMENT3_FINDINGS.md`.

## Vendor references
- https://www.devart.com/dbforge/postgresql/studio/
- https://www.devart.com/dbforge/postgresql/studio/query-profiler.html
- https://docs.devart.com/studio-for-postgresql/getting-started/licensing.html
- https://www.devart.com/dbforge/postgresql/studio/editions.html
