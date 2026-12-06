# P3 challenges and limitations log

| Challenge | Evidence / impact | Response / remaining limitation |
|---|---|---|
| Host port collision | Windows PostgreSQL occupied 5432 | P3 mapped host 5433 to container 5432; shared default remains configurable. |
| Baseline drift | 74.03 → 64.73 → 50.23 TPS | Retain as preliminary workload validation, not formal cross-tool baseline. Cause unconfirmed; updates and host conditions may contribute. |
| Scenario numbering | Assignment wording differs from repository IDs | Use S05 configuration, S06 non-SARGable predicates, S07 joins for Experiment 3; S08 belongs to P1 Experiment 1. |
| GUI pagination | S05 dbForge warning stated paginal mode could affect results | Disabled for later profiling; retain earlier timings with caveat. Python benchmark results independent. |
| Residual S03 index | S06 date probe initially used region/priority index | Restore S03 and repeat date probe; corrected plan uses parallel sequential scan. Verify cleanup between scenarios. |
| Manual versus native detection | dbForge displayed catalog SQL results without observed native advice | Separate analyst findings from tool detection; 4/16 agreed in P1 cross-review (2026-12-06). |
| Commercial GUI | Professional trial and manual screenshots | Record actual features only; setup time/export and monitoring overhead not independently measured by P3. |
| Scope of configuration experiment | P3 isolated settings and three representative concurrent conditions | Do not generalize to full server tuning or production. Planner cost effect inconclusive. |
| Restoration evidence | S04 restore returned UPDATE 0, then ALTER TABLE/VACUUM; S08 final confirmation not supplied | Do not assert suffix removal or final configuration verification without output. |
| Group evidence dependencies | pgMustard now scored (7/16, P1, 2026-12-06); postgresqltuner observations and P2 benchmark/overhead outputs still pending | Cross-tool comparison (`experiments/tool_evaluations/CROSS_TOOL_COMPARISON.md`) leaves the postgresqltuner column pending rather than inventing values. |

Report sources: `P3_REPORT_NOTES.md`, `p3_workload_review.md`, `tools/dbForge/EVALUATION.md`, `experiments/optimization/EXPERIMENT3_FINDINGS.md`, official screenshot evidence and terminal outputs. This log complements, rather than replaces, the existing notes.
