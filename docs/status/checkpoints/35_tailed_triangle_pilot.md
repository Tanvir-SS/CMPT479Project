# 35 — Non-induced tailed triangle pilot

Completed 2026-11-26. Seven public graphs, four total privacy budgets, two methods,
20 trials per cell, master seed 42. All 1,120 estimates completed without a failed
trial. Both implementations are NumPy research simulators with experimental,
unverified executable privacy status.

## Implementation and commands

- Added `src/private_graphlets/tailed_triangle_rr_only.py`. One shared one-owner RR
  table uses full epsilon. One float64 matrix multiplication accumulates the
  triangle factors. Subtracting the squared-edge term excludes both repeated
  tail edges. Dense arithmetic takes O(n³) time and O(n²) space.
- Added `src/private_graphlets/tailed_triangle_hybrid.py`. Each client multiplies
  its sum of RR closing edges over local unordered pairs by degree minus two.
  Every client adds independent Laplace noise, including clients with zero
  local contribution. The scale is 3(D−1)(D−2) times the maximum RR weight
  divided by the count budget for D ≥ 3, and zero otherwise. The two endpoint
  reports share the count budget. The RR and Laplace generators use separate
  child seeds. The fixed vertex set and a common supplied public degree bound
  define the intended edge-neighbor domain.
- Added `tests/test_tailed_triangle.py`. Ran
  `.venv/bin/python -m pytest -q tests/test_tailed_triangle.py`: **10 passed**.
  A separate `.venv/bin/python` invocation used `runpy.run_path` on
  `tests/test_escape_integration.py` and called its
  `test_original_six_column_fixtures` with `EscapeAdapter("build/phase34/escape/count_four")`
  for every cached fixture: **8 passed** using the existing native executable.
- Added and ran `OPENBLAS_NUM_THREADS=1 .venv/bin/python scripts/evaluate_tailed_triangle.py`.
  Both manifests provided hash-checked inputs and cached ESCAPE output. The
  supplied dimensions, upper bounds and exact counts passed preflight. Each
  optimized split minimizes the supplied public MSE bound over 99 candidate RR
  fractions before sampling. Ties take the lowest fraction.
- Output directory: `experiments/results/tailed_triangle_pilot/` (ignored).
  `config.json` records ordered cells, hashes, allocations and seeds;
  `trials.sqlite3` checkpoints individual observations; `trials.csv` and
  `summary.csv` contain unrounded signed observations and cell metrics.
  Rerunning the same command resumes the saved configuration. No new dependencies.
  Other edits are this checkpoint and `docs/status/STATUS.md`.

## Results

Each metric pair lists RR-only first, hybrid second. MARE is MAE divided by
the exact count. Runtime is mean estimator wall time in milliseconds, excluding
checkpoint I/O. The allocation column gives actual hybrid RR and count budgets.

| Graph | ε | Hybrid RR / count | RMSE (RR / hybrid) | MARE (RR / hybrid) | ms (RR / hybrid) |
|---|---:|---:|---:|---:|---:|
| karate | 0.5 | 0.24 / 0.26 | 12,646 / 82,462 | 10.1 / 73.7 | 0.95 / 1.26 |
| karate | 0.72 | 0.3384 / 0.3816 | 5,722 / 43,676 | 4.77 / 38.6 | 0.77 / 1.18 |
| karate | 1 | 0.47 / 0.53 | 1,590 / 25,380 | 1.3 / 22.3 | 0.80 / 1.51 |
| karate | 2 | 0.92 / 1.08 | 348 / 7,403 | 0.324 / 7.1 | 0.90 / 1.26 |
| dolphins | 0.5 | 0.24 / 0.26 | 61,963 / 78,988 | 32 / 37.8 | 2.09 / 2.92 |
| dolphins | 0.72 | 0.3384 / 0.3816 | 12,489 / 30,260 | 6.23 / 15.4 | 1.98 / 2.75 |
| dolphins | 1 | 0.46 / 0.54 | 3,740 / 19,822 | 1.74 / 9.42 | 1.96 / 2.86 |
| dolphins | 2 | 0.9 / 1.1 | 678 / 5,623 | 0.322 / 3.08 | 2.06 / 3.97 |
| les_miserables | 0.5 | 0.24 / 0.26 | 81,612 / 955,272 | 4.53 / 51.5 | 4.66 / 3.90 |
| les_miserables | 0.72 | 0.3456 / 0.3744 | 24,729 / 306,738 | 1.38 / 17.2 | 2.88 / 3.91 |
| les_miserables | 1 | 0.49 / 0.51 | 9,440 / 235,906 | 0.511 / 11.7 | 2.87 / 3.96 |
| les_miserables | 2 | 1 / 1 | 2,632 / 80,832 | 0.124 / 4.34 | 3.61 / 4.79 |
| brightkite_50 | 0.5 | 0.245 / 0.255 | 35,717 / 1,477,666 | 10.6 / 395 | 1.33 / 1.83 |
| brightkite_50 | 0.72 | 0.3528 / 0.3672 | 10,119 / 576,217 | 3 / 146 | 1.46 / 1.84 |
| brightkite_50 | 1 | 0.5 / 0.5 | 5,012 / 217,515 | 1.41 / 62.2 | 1.37 / 1.81 |
| brightkite_50 | 2 | 1.04 / 0.96 | 937 / 150,273 | 0.265 / 41.8 | 1.38 / 1.81 |
| ba_n100 | 0.5 | 0.25 / 0.25 | 491,443 / 4,119,539 | 0.429 / 3.73 | 5.50 / 7.62 |
| ba_n100 | 0.72 | 0.36 / 0.36 | 262,899 / 2,245,811 | 0.244 / 1.9 | 4.61 / 7.68 |
| ba_n100 | 1 | 0.52 / 0.48 | 164,821 / 1,240,466 | 0.139 / 1.07 | 4.86 / 7.20 |
| ba_n100 | 2 | 1.08 / 0.92 | 59,642 / 329,199 | 0.0557 / 0.277 | 5.92 / 6.99 |
| sbm_n100 | 0.5 | 0.24 / 0.26 | 182,566 / 304,805 | 4.42 / 7.54 | 4.59 / 6.45 |
| sbm_n100 | 0.72 | 0.3456 / 0.3744 | 71,966 / 240,155 | 1.61 / 6.42 | 4.65 / 7.46 |
| sbm_n100 | 1 | 0.47 / 0.53 | 29,795 / 129,099 | 0.791 / 3.2 | 4.93 / 6.33 |
| sbm_n100 | 2 | 0.96 / 1.04 | 6,798 / 38,564 | 0.145 / 0.984 | 4.62 / 6.30 |
| email_eu_core | 0.5 | 0.275 / 0.225 | 13,964,335 / 329,130,818 | 0.401 / 9.26 | 483.96 / 482.52 |
| email_eu_core | 0.72 | 0.4176 / 0.3024 | 5,863,630 / 148,948,744 | 0.159 / 4.29 | 511.23 / 504.75 |
| email_eu_core | 1 | 0.61 / 0.39 | 1,551,612 / 81,392,360 | 0.042 / 2.38 | 503.01 / 479.90 |
| email_eu_core | 2 | 1.3 / 0.7 | 1,295,581 / 28,102,726 | 0.036 / 0.8 | 506.01 / 499.11 |

Hybrid had lower observed RMSE in 0 of 28 comparisons.
For hybrid, signed cell biases ranged from -11,425,816 to 59,430,956; population variance accounted for 72.4%–100.0% of cell MSE.
For rr_only, signed cell biases ranged from -489,315 to 1,353,283; population variance accounted for 70.8%–100.0% of cell MSE.

RR-only had lower MARE in all 28 cells. On the six smaller graphs it also had
shorter mean runtime in 23 of 24 cells. On Email-Eu-core the hybrid was slightly
faster at every budget, with both near half a second per estimate. The accuracy
gap persisted there: at ε=2, RR-only's MAE was 3.6% of truth and hybrid's was
80%. The large public bound (345) increases hybrid's required Laplace scale.
These 20-trial comparisons favor RR-only for accuracy on the pilot inputs.
Timing is specific to this implementation and machine; observed signed biases
are sample means. Final method selection and formal privacy review remain open.
