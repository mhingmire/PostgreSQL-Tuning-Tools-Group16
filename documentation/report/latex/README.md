# Final report (IEEE LaTeX)

| File | Purpose |
|---|---|
| `main.tex` | Report source (IEEE conference format) |
| `refs.bib` | Bibliography (`IEEEtran` style) |
| `figures/` | pgBadger and pgMustard screenshots used in Figs. 2–3 (other figures are drawn in LaTeX) |
| `PostgreSQL_Tuning_Tools_Group16_preview.pdf` | Compiled preview of the current source |
| `overleaf_upload.zip` | `main.tex` + `refs.bib` + `figures/`, ready for Overleaf (not committed) |

**Build on Overleaf:** New Project → Upload Project → `overleaf_upload.zip`. Overleaf runs pdflatex + bibtex automatically. The bibliography style is the standard `IEEEtran` (the earlier draft used `IEEEtran-doi`, which is not part of every TeX distribution).

**Before submitting:** search `main.tex` for `\res{` and `\todo{` — every red item is a result still owed by P2 (postgresqltuner, Experiment 2, overhead). Nothing in red has been estimated.

**Local build note:** some MiKTeX installs have mismatched `colortbl`/`array` versions and fail on any table. Overleaf is unaffected. Updating MiKTeX (MiKTeX Console → Updates) fixes local builds.
