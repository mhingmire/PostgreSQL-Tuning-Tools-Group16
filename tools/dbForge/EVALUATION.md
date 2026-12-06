# Tool Evaluation: dbForge Studio for PostgreSQL

- Primary evaluator: P3 (Atika); cross-reviewed by P1 (score 4/16 agreed, 2026-12-06).
- Vendor: Devart.
- Category: Commercial desktop SQL IDE and visual query profiler.
- Status: Official diagnostic probes reviewed; score 4/16, agreed in P1 cross-review (see ground_truth_matrix.md); final restoration confirmation not supplied.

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

## 7. Official diagnostic observations and detection score
The selected common probes were inspected in dbForge. This is a diagnostic pass, not a replay of every workload statement or a repeated optimization benchmark. No specific native tuning recommendation was observed in the supplied evidence. Manual SQL does not earn native detection credit.

| Scenario | Score (0–2) | Observations | Screenshot filenames |
|---|---:|---|---|
| S01 | 1 | Parallel scan 94.11% estimated cost; root 87.305 ms; 100 returned. | official_S01_plan.png; official_S01_top_operations.png |
| S02 | 0 | Manual catalog SQL: three identical nonunique customer_id btree definitions; two duplicates each 3776 kB. | official_S02_duplicate_indexes.png |
| S03 | 0 | Manual statistics SQL: three designated indexes with zero recorded scans, 7304 kB combined. Zero scans are window-specific. | official_S03_unused_indexes.png |
| S04 | 0 | Manual pgstattuple: 500000 live, 159978 dead, 22.7% dead space, heap 148201472 bytes. | official_S04_table_bloat.png |
| S05 | 0 | Manual settings: work_mem 256 kB, maintenance_work_mem 4 MB, effective_cache_size 64 MB, random_page_cost 4, max_wal_size 96 MB, checkpoint_timeout 60 s. Profiler root 414.994 ms with pagination warning; no configuration diagnosis demonstrated. | official_S05_configuration.png; official_S05_plan.png; official_S05_top_operations.png |
| S06 | 1 | LOWER(email): scan 27.079 ms, estimated 100 vs actual 1. Corrected year probe: scan 94.43% cost, estimated 208 vs actual 12515 at displayed scan node; root 139.641 ms. | official_S06_email.png; official_S06_year.png |
| S07 | 1 | Cast join root 134.333 ms, hash node 105.573 ms; second join root 366.003 ms, hash node 254.239 ms. No hash batch or spill evidence in these GUI screenshots. | official_S07_typecast_join.png; official_S07_hash_join.png |
| S08 | 1 | OFFSET root 1545.675 ms; window root 922.129 ms. Manual database statistics show 6 temp files, 98 MB cumulative; not query-specific. | official_S08_offset_sort.png; official_S08_window_sort.png; official_S08_temp_files.png |
| Total | 4/16 | Agreed in P1 cross-review (2026-12-06) | |

S05 is conservatively scored zero because plan operators alone do not establish a configuration-specific symptom, and the warning concerned pagination, not tuning. S01/S05 earlier profiler observations have a pagination caveat; pagination was disabled for subsequent tests. S06 initially used a residual S03 index; the corrected screenshot replaces that observation. S07/S08 work_mem verification and final S08 restoration output were not supplied; do not claim independently verified settings or cleanup. The GUI evidence does not independently confirm every ground-truth condition. Proposed capabilities (1–5): bottleneck 3, index 2, recommendations 1, reporting 3 (9/20); useful plan views, manual index inspection, no verified actionable automated advice or standalone exports. Zero is lack of observed native detection, not a universal claim about the product.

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
dbForge is useful for interactive visualization and manual investigation, especially explaining query-plan changes. The selected official diagnostic observations support a proposed 4/16 under the strict group rubric, subject to peer review and the qualifications in section 7. Formal optimization performance is reported separately in `experiments/optimization/EXPERIMENT3_FINDINGS.md`.

## Vendor references
- https://www.devart.com/dbforge/postgresql/studio/
- https://www.devart.com/dbforge/postgresql/studio/query-profiler.html
- https://docs.devart.com/studio-for-postgresql/getting-started/licensing.html
- https://www.devart.com/dbforge/postgresql/studio/editions.html
