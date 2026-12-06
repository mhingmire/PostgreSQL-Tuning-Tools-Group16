# Presentation Slides – Group 16: PostgreSQL Tuning Tools

Slide-by-slide content for a ~15-minute talk plus demo. Each slide lists the speaker, the on-slide text (keep it this short), the visual, and speaker notes (what to say; not on the slide). Slides marked **[P2]** need Jasnav's results.

Speakers: **M** = Mrida (P1), **A** = Atika (P3), **J** = Jasnav (P2).

---

### 1. Title (M)
**On slide:** Evaluating PostgreSQL Tuning Tools Against Controlled Ground Truth · COMPSCI 4411/9538 · Group 16 · Mrida Hingmire, Jasnav Bajaj, Atika Hussain
**Visual:** none
**Notes:** Introduce the team and the one-sentence aim: we tested what PostgreSQL tuning tools actually find, against problems where we knew the right answer.

### 2. The problem (M)
**On slide:**
- Many tools claim to "find slow queries" and "recommend indexes"
- They read different data: logs, plans, catalog, live stats
- Vendors say what a tool *can* do — not how often it's right
**Visual:** none, or four icons (log file, plan tree, IDE window, terminal)
**Notes:** A DBA picking a tool has no fair comparison. Our question: if we create a problem on purpose, which tools find it, and is their advice right?

### 3. The five readings (A)
**On slide:**

| Tool | Reads | Type |
|---|---|---|
| Statistics views | built-in counters | reference |
| pgBadger | server logs | log analyser (free) |
| pgMustard | one query plan | web service (paid) |
| dbForge Studio | live DB + plans | Windows IDE (paid) |
| postgresqltuner | settings + catalog | audit script (free) |

**Big idea:** a tool can only find what its data source shows.
**Notes:** Group the readings by data source. Mention PG15+ replaced the stats collector process with shared-memory statistics; same views. That big idea is what the rest of the talk tests.

### 4. What we did beyond the readings (A)
**On slide:**
1. 8 problems created on purpose → known right answer
2. Same 0–2 score per problem for every tool (max 16)
3. Applied the fixes and measured 3× before and after
4. Measured the cost of the logging tools need **[P2]**
**Notes:** Points 1 and 3 are our main extensions. Detection alone isn't enough; we checked whether the advice actually works.

### 5. The lab (M)
**On slide:**
- PostgreSQL 17 in Docker, identical on all 3 machines
- 20,000 customers · 500,000 orders · pgbench scale 50
- Deterministic data: same MD5 fingerprint on every machine
- pgbench: 10 clients, 60 s, 3 runs per condition
**Visual:** `reports/figures/architecture/postgresql_lab_architecture.png`
**Notes:** Docker gave everyone the same server and config. Mention the fingerprint check: a fresh clone produced byte-identical data. Full statement logging stayed on for every run so comparisons are fair.

### 6. Eight controlled problems (J)
**On slide:**

| | Problem | | Problem |
|---|---|---|---|
| S01 | missing index | S05 | poor configuration |
| S02 | duplicate indexes | S06 | non-SARGable filter |
| S03 | unused indexes | S07 | inefficient join |
| S04 | table bloat | S08 | sort spills to disk |

setup → probe → run tools → restore, one at a time
**Notes:** Each scenario has a setup, probe and restore script. Run one at a time so problems don't mask each other. **[P2: mention data checks]**

### 7. How we scored (A)
**On slide:**
- **2** – tool names the cause *and* a correct fix
- **1** – tool shows a symptom only
- **0** – nothing
- SQL we typed ourselves earns 0 → tool ≠ analyst
**Notes:** The last rule matters: typing a catalog query into dbForge is the analyst finding the problem, not the tool.

### 8. pgBadger: finds where the time goes (M)
**On slide:**
- S01 query = **92% of DB time** (780 calls × 70 ms)
- S05: all 5 checkpoints caused by WAL → `max_wal_size`
- S08: temp files tied to the exact sort query
- Blind to S02–S04 · gives no advice · **5/16**
**Visual:** `reports/screenshots/pgbadger/pgbadger_s01_time_consuming_queries.png`
**Notes:** Its unique strength: total time = frequency × duration. The S01 query isn't slow on its own, but it runs constantly. Caveats: 364 MB of logs a day, 2.5 min per report, and at a production log threshold it would miss this query.

### 9. pgMustard: explains one query (M)
**On slide:**
- S01: "Index Potential 5.0" → the fix that gave 46×
- S08: ranked index fix **above** the disk spill — matched our measurements
- S06/S07: right node, cause not named
- Parallelism tip on all 5 plans (noise) · 5-plan free trial · **7/16**
**Visual:** `reports/screenshots/pgmustard/pgmustard_s08_overview.png`
**Notes:** Best tool for "why is this query slow?" But it can't tell you which query to look at, and it can't see S02/S03/S05.

### 10. dbForge Studio: visual, but no advice (A)
**On slide:**
- Clear plan diagrams and top-operation views
- No native warning for duplicates, unused indexes, bloat, config
- "Percent Cost" = estimate, not measured time
- Profiler needs Standard/Professional ($90–140/yr) · **4/16**
**Visual:** `reports/screenshots/dbforge/official_S07_typecast_join.png`
**Notes:** Convenient for investigation; every diagnosis still came from the person reading the plan.

### 11. postgresqltuner **[P2]** (J)
**On slide:** setup in Docker · what it saw · score **?/16**
**Notes:** Key question for the audience: does it catch S02–S05, which the other three missed?

### 12. Side by side (A)
**On slide:** detection table (S01–S08 × 4 tools) — as a heat-map
- Coverage follows the data source
- **S02/S03 missed by all three** evaluated tools
**Visual:** heat-map of `experiments/tool_evaluations/ground_truth_matrix.md` (build once P2's column is in)
**Notes:** Logs → workload symptoms; plans → single-query causes; catalog problems need catalog access.

### 13. Experiment 1: does the advice work? (M)
**On slide:**
- S01 composite index: **20× throughput**, p95 184 → 7 ms
- S08 "raise work_mem": **slower** for one query, no gain for the other
- S08 order-providing index: **1.9–2.9× faster**, no temp files
**Visual:** `reports/figures/experiment1/s08_conditions.png` (and `s01_workload_tps_p95.png` if space)
**Notes:** The textbook fix for a disk spill failed. The spill was a symptom; the cost was the sort itself. Without a before/after measurement we'd have called work_mem a success.

### 14. Experiment 2 **[P2]** (J)
**On slide:** duplicate/unused index removal and VACUUM — before/after results
**Notes:** **[P2]**

### 15. Experiment 3: config, scans, joins (A)
**On slide:**
- Remove `::text` cast in join: **21 → 465 TPS (22×)**
- Expression index on `LOWER(email)`: **99.7%** faster
- `work_mem` 256 kB → 4 MB: 18%, spill gone
- `random_page_cost`: same plan → inconclusive
**Visual:** `reports/figures/experiment3/concurrent_tps.png`
**Notes:** The biggest win in the whole project was a cause **no tool named**.

### 16. Cost of watching **[P2]** (J)
**On slide:** TPS with minimal / slow-query / full logging
**Notes:** **[P2]** Link back to pgBadger needing full logging.

### 17. What we'd tell a DBA (M)
**On slide:**
1. **Find** – pgBadger / pg_stat_statements: what costs the most?
2. **Explain** – pgMustard / dbForge: why is it slow?
3. **Audit** – stats views / postgresqltuner: indexes, bloat, config
4. **Verify** – benchmark before and after, every time
**Visual:** `reports/figures/architecture/combined_tuning_workflow.png`
**Notes:** The tools complement each other; none covers everything.

### 18. Challenges & limits (A)
**On slide:**
- A restore script silently changed data for later tests
- pgBadger fails silently on a log-format mismatch
- Second PostgreSQL on port 5432 → "wrong password"
- Trial limits (pgMustard 5 plans, dbForge 30 days)
- 1 machine per experiment, 3 runs, synthetic data
**Notes:** Pick two stories; the restore-script one is the best.

### 19. Conclusions (M)
**On slide:**
- What a tool finds is set by the data it reads
- Detection ≠ diagnosis ≠ a working fix
- Use them together — and always measure
**Notes:** Then hand over to the demo / Q&A.

### 20. Questions
**On slide:** Questions? · repository link

---

## Likely questions and short answers
- **Why only 3 runs?** Enough to show the effects are consistent (ranges don't overlap for S01/S07); not enough for significance tests, which we say in limitations.
- **Isn't full logging unrealistic?** Yes — that's why we measured its cost, and why we note pgBadger would miss the S01 query at a production threshold.
- **Why didn't more work_mem help S08?** Q1's sort needed more than 32 MB so it still spilled, and the bigger in-memory runs cost more CPU. For Q2 the spill was small; the real cost was sorting 212k rows.
- **Why is pgMustard's S04 only 1?** Its bloat tip ranked third, below an index tip that wouldn't help a scan returning 20% of the table.
- **Would you buy any of these?** pgBadger is free and worth running always. pgMustard Pro (€95/yr) is cheap if you read plans often. dbForge is worth it mainly as an IDE.
