# P3 final integration and verification

Base archive commit: `2d1ac21353c31f5a10a14b4b8bba10c26181a201`.

## Offline checks completed
- `python -m unittest discover -s tests -q`: 5/5 passed.
- `python experiments/optimization/analyze_experiment3.py --stamp 20261204T202741094192Z`: 36 plans verified.
- `python experiments/optimization/analyze_experiment3_concurrent.py --stamp 20261204T203749519302Z`: 18 runs and 100,183 transaction samples verified.
- `python reports/figures/generate_groupwide_figures.py`: generated four CSVs and seven figures from canonical evidence; score totals 5, 7, 4, 4.
- `pdflatex -interaction=nonstopmode -halt-on-error main.tex`: successful first pass; BibTeX executable unavailable in the review environment, so final reference resolution and preview rebuild must be done on Overleaf.

## Remaining live checks — Atika
Follow `clean_machine_reproducibility.md` §6 and record the actual fingerprint in Atika's row. Do not claim a match before observing both hashes. Confirm container health and absence of leftover bloat markers; check configuration and indexes using `presentation/demo/sql/00_check_state.sql`. Preserve the local port override (5433); never commit `.env`.

## Final group submission
Build the updated LaTeX source on Overleaf; verify references and visual layout; replace the earlier preview only after the build succeeds. Rehearse the final PowerPoint using `presentation/slides/FINAL_SPEAKING_SCRIPT.md`, record all three presenters and the S01 demo within 15 minutes, upload the video and include its link in the submission. Keep the repository and reproducibility artifacts accessible to the marker.
