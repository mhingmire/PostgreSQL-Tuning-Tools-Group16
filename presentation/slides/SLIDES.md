# Final Presentation: Group 16

**Final deck:** [Group16_Final_Presentation_Slides.pdf](Group16_Final_Presentation_Slides.pdf) (editable: [.pptx](Group16_Final_Presentation_Slides.pptx); 27 slides: main talk 1-22, appendix 23-27).  
**Speaking script:** [FINAL_SPEAKING_SCRIPT.md](FINAL_SPEAKING_SCRIPT.md). **Demo:** [../demo/DEMO_SCRIPT.md](../demo/DEMO_SCRIPT.md).

## Main talk
| Slide | Section | Title |
|---:|---|---|
| 1 | Title | PostgreSQL performance tuning tools |
| 2 | Research objective | Why PostgreSQL tuning matters (goals and extensions) |
| 3 | Architecture | How a SQL query becomes durable data |
| 4 | Architecture | Core functions, scalability and security |
| 5 | Testbed | Reproducible laboratory and data flow |
| 6 | Case study | Retail-order workload and benchmark design |
| 7 | Methodology | Eight fault scenarios, one evaluation method |
| 8 | Tool evaluation | Five evidence sources, four scored tools |
| 9-12 | Tool evidence | From workload hotspot to plan diagnosis (pgBadger, pgMustard, dbForge screenshots) |
| 13 | Ground truth | No single tool covered every fault (scores 7, 5, 4, 4 of 16) |
| 14 | Experiment 1, S01 | Composite index eliminates scan and sort work (46.6×, 20.1×) |
| 15 | Experiment 1, S08 | Removing the sort beats adding memory (+45% slower with more work_mem) |
| 16 | Experiment 2, S02-S04 | Index hygiene reduces write amplification (−26%, −37%) |
| 17 | Experiment 3, S05-S07 | Six paired changes reveal different mechanisms |
| 18 | Experiment 3, concurrent | Native join keys unlock indexed access (22× TPS) |
| 19 | Monitoring overhead | Full logging: limited observed throughput impact (−4.6%) |
| 20 | Live demonstration | Watch the optimizer change its plan |
| 21 | Challenges and limitations | What went wrong and how we fixed it |
| 22 | Conclusion | A verified workflow beats any single tuning tool |

## Appendix (backup)
| Slide | Title |
|---:|---|
| 23 | Concurrent results in full |
| 24 | Buffer and temporary-block evidence |
| 25 | dbForge plan and catalog snapshots |
| 26 | PowerShell commands for the S01 demo |
| 27 | Evidence and final deliverables |
