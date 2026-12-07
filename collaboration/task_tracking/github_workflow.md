# Git & GitHub Collaboration Workflow

## 1. Final state (December 2026)
- **`main` is the final branch.** It holds the submitted report, code, results and evidence. All work is pulled from and pushed to `main`.
- **Archived branches (kept, no longer used):** `finalbranch` (integration branch during the project), `mrida-p1-work`, `atika-p3-final`, `atika-p3-workload-analysis`, `jasnav-dev`. Everything in them is already in `main`.
- **History rewrite (6 Dec 2026):** P1's commit messages were shortened and their co-author lines removed. File contents did not change, but every commit ID did. Anyone with an older clone must run:
  ```powershell
  git fetch origin
  git checkout main
  git reset --hard origin/main
  ```

## 2. How the team worked
1. Each member worked on a personal branch (`mrida-p1-work`, `jasnav-dev`, `atika-p3-*`) and merged into the shared `finalbranch`; `finalbranch` was merged into `main` at the end.
2. Before every push: `git pull`, then check `git status` so that secrets and runtime data (`.env`, `pgdata/`, `logs/`) are never committed. `tests/test_project.py` checks that `.env` is not tracked.
3. **Cross-review:** every tool score was checked by a second member against the saved raw output (see [TEAM_DIVISION.md](../TEAM_DIVISION.md), "Final outcome").
4. Commit messages are short (one line, 5-6 words).

## 3. Issue templates
`.github/ISSUE_TEMPLATE/task_issue.md` and `collaboration/task_tracking/github_issues_backlog.csv` hold the original task backlog (T-01 to T-22). The final status of every task is in [contribution_logs.md](../individual_contributions/contribution_logs.md).
