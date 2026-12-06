# Final slide outline — Group 16

Authoritative deck: `Group16_PostgreSQL_Final.pptx`. Full dialogue and timing: `FINAL_SPEAKING_SCRIPT.md`. Main slides 1–19, backup slides 20–23. Source commit 1e4cb092.

1. **PostgreSQL
under pressure** — Mrida | 0:25
2. **Can a tuning tool actually tell us what to fix?** — Mrida | 0:35
3. **From SQL statement to durable storage** — Mrida | 0:55
4. **Architecture creates both strengths and tuning risks** — Mrida | 0:40
5. **A reproducible retail-order workload** — Jasnav | 0:40
6. **Eight problems, one controlled method** — Jasnav | 0:40
7. **Four tools observe four different signals** — Atika | 0:40
8. **Logs and plans answer different questions** — Mrida | 0:40
9. **A visual plan is not an automatic diagnosis** — Atika / Jasnav | 0:45
10. **No tool covers every scenario** — Atika | 0:40
11. **A composite index transformed the workload** — Mrida | 0:40
12. **More memory was not the answer** — Mrida | 0:35
13. **Index cleanup reduces writes; bloat repair saves space** — Jasnav | 0:55
14. **Query shape and memory changed the execution path** — Atika | 0:50
15. **Removing a text cast unlocked indexed access** — Atika | 0:45
16. **Full logging costs storage, not throughput** — Jasnav | 0:35
17. **Watch the optimizer change its plan** — Mrida / Atika | 1:50
18. **We fixed the lab before trusting the results** — Jasnav / Atika | 0:45
19. **The best tuning tool is a verified workflow** — Atika | 0:35
20. **Experiment 3: concurrent results in full** — Backup. The three tested concurrent cases have different query costs and are not ranked by absolute TPS. The query-level and concurrent tests are separate.
21. **Peer review changed the interpretation** — Backup: final score 4/16 for postgresqltuner; canonical Experiment 2 replaces confounded original measurements.
22. **Reproduce the study from the repository** — Backup. The repository is the reproducibility package. The recording link must be added separately after the group records its presentation.
23. **References and presentation plan** — Backup: latest archive commit 1e4cb092. Rehearse and record; upload presentation link separately.
