# Experiment results

One section per experiment, newest first. Format: [docs/TEAM_PLAN.md §10](../docs/TEAM_PLAN.md#10-reporting-results-experimentsresultsmd).
Commit `experiments/<name>/summary.csv` and `grid.jpg` with your section (page folders are ignored by git).

### random_40  (setup check, 2026-12-11)
Command: `run_experiment.py --random 40`
Pass rate: 24/40 overall · **24/24 for Amiri + Scheherazade New** · 0/16 for Noto Naskh Arabic
What we learned: every rejection is the Noto font missing `( )` (and Latin letters when `mixed_english` is on). This is task P1.1. Fit-to-page dropped the chart on 3 small one-column pages.
