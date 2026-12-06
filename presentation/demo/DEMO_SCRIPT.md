# Live Demo Script (~9 minutes)

Run from the repository root in PowerShell. Every query is in `presentation/demo/sql/`, so nothing is typed live. Each step pipes a file into the container:

```powershell
Get-Content presentation\demo\sql\<file>.sql | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
```

The demo shows the project's three main findings live, using the fixes that worked:
1. one frequent query dominates the workload, and an index makes it ~20× faster (S01);
2. the textbook fix for a disk spill does not work, and avoiding the sort does (S08);
3. the biggest problem was one no tool named (S07).

> **pgMustard cannot be used live:** the free trial's 5 plans are used up. Show its saved screenshots instead. (pgMustard's built-in example plans still work if someone asks to see the UI.)

---

## The day before
- [ ] **Stop any Windows PostgreSQL service** (admin PowerShell: `Stop-Service postgresql-x64-18`), or the demo machine may connect to the wrong server.
- [ ] `docker compose up -d`, then `docker compose ps` shows `tuning_lab_pg17` **healthy**.
- [ ] Reseed so the data is clean:
      `Get-Content database\seed\01_generate_order_data.sql -Raw | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab`
- [ ] Run `99_restore.sql` and `00_check_state.sql`: exactly 2 indexes on `orders`, `work_mem` = 4MB.
- [ ] Do one full dry run of steps 1–6, then run `99_restore.sql` again.
- [ ] Open in browser tabs, in order: `reports/tool_reports/pgbadger_s01.html` (scrolled to *Time consuming queries*), `reports/screenshots/pgmustard/pgmustard_s01_overview.png`, `pgmustard_s08_overview.png`, `reports/figures/experiment1/s08_conditions.png`, `experiments/tool_evaluations/ground_truth_matrix.md`.
- [ ] Terminal font ≥ 14 pt, window wide enough that plan lines don't wrap. **Close `.env`** and never show it on screen.

## Just before presenting
- [ ] Run `00_check_state.sql` once (it also warms the cache, so the first timings aren't cold).

---

## Segment 1 — Environment (Mrida, ~1.5 min)
```powershell
docker compose ps
Get-Content presentation\demo\sql\00_check_state.sql | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
```
**Say:** "PostgreSQL 17 in Docker, identical on all three of our machines. 20,000 customers and 500,000 orders, generated from a fixed seed. A fresh clone of our repository produces byte-identical data, which we checked with an MD5 fingerprint. `orders` has only its primary key and a customer index."

## Segment 2 — S01: finding and fixing the expensive query (Mrida, ~3 min)
1. Switch to the **pgBadger S01 report** tab.
   **Say:** "pgBadger read the server logs and ranked this query first: 92% of all database time, from 780 calls of about 70 ms. It's not slow on its own, it just runs constantly. pgBadger tells us *which* query, but not *why*."
2. Run the query's plan:
   ```powershell
   Get-Content presentation\demo\sql\01_s01_before.sql | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
   ```
   **Point at:** `Seq Scan on orders`, `Rows Removed by Filter` (~166,000), `Execution Time` (~40–50 ms).
3. Switch to the **pgMustard S01 screenshot**.
   **Say:** "pgMustard explains why: Index Potential, five stars, on that scan."
4. Apply the fix:
   ```powershell
   Get-Content presentation\demo\sql\02_s01_fix.sql | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
   ```
   **Point at:** `Index Scan using idx_orders_status_date`, no Sort node, `Execution Time` about 1 ms.
   **Say:** "About 46 times faster for the query. Across the whole workload, throughput went from 87 to about 1,740 transactions per second."
5. *(Optional, +40 s)* Show throughput live, 15 s each:
   ```powershell
   docker exec tuning_lab_pg17 pgbench -n -c 10 -j 2 -T 15 -f /project/workload/pgbench/custom_order_oltp.sql -U projectuser tuning_lab
   ```
   Run it once now (index present). For the "before" number, run `99_restore.sql` first, run pgbench, then re-run `02_s01_fix.sql`. If time is short, skip this and quote the numbers.

## Segment 3 — S08: the textbook fix that didn't work (Mrida or Atika, ~2.5 min)
1. ```powershell
   Get-Content presentation\demo\sql\03_s08_workmem.sql | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
   ```
   **Point at:** in **both** plans `Sort Method: external merge  Disk: …`, and the second `Execution Time` is **not lower** than the first.
   **Say:** "The standard advice for a sort spilling to disk is to raise `work_mem`. At 32 MB it still spills, and in our measurements it was 45% *slower*."
2. Switch to the **pgMustard S08 screenshot**.
   **Say:** "pgMustard ranked an index above the disk spill, and that's what our measurements agreed with."
3. ```powershell
   Get-Content presentation\demo\sql\04_s08_fix.sql | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
   ```
   **Point at:** `Incremental Sort` over `Index Scan using idx_orders_amount_date`, no `Disk`, roughly half the time.
4. *(If asked for numbers)* Show `reports/figures/experiment1/s08_conditions.png`.

## Segment 4 — S07: the problem no tool named (Atika, ~1.5 min)
```powershell
Get-Content presentation\demo\sql\05_s07_cast_join.sql | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
```
**Point at:** first plan, `Hash Join` with `Seq Scan on orders`; second plan, `Nested Loop` with `Index Scan using idx_orders_customer_id`, and the time difference.
**Say:** "The only difference is `::TEXT` on both sides of the join. Every tool flagged this join as slow, but none said the cast was the cause. Removing it took throughput from 21 to 465 transactions per second, the biggest gain in the project."

## Segment 5 — postgresqltuner and wrap-up (Jasnav, ~1.5 min) **[P2]**
- **[P2]** Run postgresqltuner live (or show its saved output) and point at what it reports for S02–S05.
- Switch to the **ground-truth matrix**. **Say:** "Each tool finds what its data shows. Logs found the expensive query, plans explained it, and only catalog-level checks see duplicate and unused indexes."

## Cleanup (immediately after)
```powershell
Get-Content presentation\demo\sql\99_restore.sql | docker exec -i tuning_lab_pg17 psql -U projectuser -d tuning_lab
```
Expect only `orders_pkey` and `idx_orders_customer_id`.

---

## If something goes wrong
| Problem | Fallback |
|---|---|
| Docker won't start / container unhealthy | Present from screenshots and figures; every step has a saved equivalent (pgBadger HTML, pgMustard and dbForge screenshots, figures in `reports/figures/`). |
| `CREATE INDEX` says "already exists" | Run `99_restore.sql`, then repeat the step. |
| Timings differ from the slides | Expected: single runs vary. Point at the *plan change*, then quote the 3-run averages from the report. |
| Step 3 shows no `Disk` at 4MB | Someone changed `work_mem`; run `SET work_mem='256kB'` first (the S08 scenario value) to show the spill. |
| "password authentication failed" in a GUI client | A local PostgreSQL service is on port 5432; stop it (see the day-before checklist). |

## Recording a demo video instead
Same segments, 1080p, terminal font ≥ 14 pt, `.env` never on screen. Record each segment separately and cut them together; keep it under 8 minutes.
