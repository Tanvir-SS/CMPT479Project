# 36 — Large SNAP tailed triangle comparison

All 480 fresh estimates completed in 4,302.11 seconds (71.7 minutes) wall time with zero failures. Every one of the 24 cells contains 20 estimates. Both research simulators retain experimental/unverified executable privacy status.

The only runner change was adding the large configuration and routing it to its own directory. The command was `OPENBLAS_NUM_THREADS=1 .venv/bin/python scripts/evaluate_tailed_triangle.py --large`, timed using `/usr/bin/time`. Trials ran serially with per-trial SQLite commits. No new dependencies. The pilot defaults and results were preserved.

The existing loader checked the canonical files and hashes against the SNAP manifest. Dimensions, public degree bounds and cached native ESCAPE counts passed preflight for all three inputs. The runner used the existing public budget optimizer and froze the 24 allocations before sampling. RR-only used full epsilon. Trial seeds used master 43, ordered cell index (including method) and trial index.

## Paired results

MARE is a ratio. Each metric pair gives RR-only / hybrid. Factor is hybrid RMSE divided by RR-only RMSE. Times are mean estimator seconds per trial. Negative counts are out of 20 per method per row.

| Graph | ε | Hybrid RR / count budget | RMSE (RR / hybrid) | Factor | MARE (RR / hybrid) | Seconds (RR / hybrid) | Negatives (RR / hybrid) |
|---|---:|---:|---:|---:|---:|---:|---:|
| email_eu_core | 0.5 | 0.275 / 0.225 | 19,170,709 / 362,319,374 | 18.90 | 0.5262 / 9.02 | 0.780 / 0.709 | 1 / 10 |
| email_eu_core | 0.75 | 0.435 / 0.315 | 5,118,512 / 119,344,552 | 23.32 | 0.1379 / 2.881 | 0.652 / 0.524 | 0 / 5 |
| email_eu_core | 1 | 0.61 / 0.39 | 1,949,479 / 89,619,225 | 45.97 | 0.05373 / 2.315 | 0.538 / 0.551 | 0 / 11 |
| email_eu_core | 2 | 1.3 / 0.7 | 810,946 / 34,321,684 | 42.32 | 0.02196 / 0.9884 | 0.628 / 0.691 | 0 / 3 |
| facebook | 0.5 | 0.31 / 0.19 | 185,588,213 / 4,879,893,695 | 26.29 | 0.2094 / 5.735 | 14.519 / 9.167 | 0 / 10 |
| facebook | 0.75 | 0.495 / 0.255 | 63,241,219 / 2,478,057,180 | 39.18 | 0.06435 / 2.825 | 10.822 / 7.963 | 0 / 10 |
| facebook | 1 | 0.69 / 0.31 | 30,473,960 / 1,920,292,257 | 63.01 | 0.03468 / 2.22 | 10.629 / 7.786 | 0 / 4 |
| facebook | 2 | 1.46 / 0.54 | 8,838,283 / 692,746,294 | 78.38 | 0.01033 / 0.8235 | 10.098 / 8.561 | 0 / 2 |
| wikispeedia | 0.5 | 0.325 / 0.175 | 351,236,535 / 14,836,110,111 | 42.24 | 0.7477 / 31.76 | 17.885 / 13.477 | 2 / 6 |
| wikispeedia | 0.75 | 0.5175 / 0.2325 | 57,890,362 / 8,192,613,584 | 141.52 | 0.1247 / 16.49 | 18.855 / 16.902 | 0 / 11 |
| wikispeedia | 1 | 0.72 / 0.28 | 27,536,309 / 5,959,767,740 | 216.43 | 0.04956 / 11.49 | 16.537 / 14.159 | 0 / 4 |
| wikispeedia | 2 | 1.52 / 0.48 | 8,210,662 / 1,996,595,228 | 243.17 | 0.01602 / 3.993 | 18.530 / 13.786 | 0 / 9 |

RR-only won 12/12 RMSE and 12/12 MARE comparisons.
hybrid produced 85 negatives (35.42%) and 240 fractional estimates in 240 trials.
rr_only produced 3 negatives (1.25%) and 240 fractional estimates in 240 trials.
On email_eu_core, RR-only averaged 0.649 s and hybrid 0.619 s (4.7% less elapsed time for hybrid).
On facebook, RR-only averaged 11.517 s and hybrid 8.370 s (27.3% less elapsed time for hybrid).
On wikispeedia, RR-only averaged 17.952 s and hybrid 14.581 s (18.8% less elapsed time for hybrid).

The accuracy finding from the pilot held on all three SNAP datasets. The hybrid saved approximately three seconds per trial on each of the two largest graphs under the single-threaded BLAS setting. Those runtime savings came with substantially larger errors. Each comparison uses 20 trials per method; final estimator selection remains open.

## Verification and files

Compared the saved trial CSV with SQLite, checked 480 distinct seeds and their expected coordinates, all 24 configurations and allocations, and recomputed the summary metrics from saved estimates with population variance. Verification used saved outputs only. Existing estimator tests were outside this task.

- Updated `scripts/evaluate_tailed_triangle.py`, `docs/status/STATUS.md` and added this checkpoint.
- The isolated directory `experiments/results/tailed_triangle_large_comparison/` holds `config.json`, `trials.sqlite3`, `trials.csv`, `summary.csv`, the runner lock, log and measured wall time. CSV files preserve signed estimates at round-trip precision.
