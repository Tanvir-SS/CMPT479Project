# 38 — SNAP 10k evaluation runners

Prepared 2026-12-01. From the project root, invoke
`.venv/bin/python scripts/evaluate_<method>_10k.py run --trials 20 --seed 43`
for each of `diamond_rr_only`, `tailed_triangle_rr_only`, `four_clique`,
`sc_escape` and `four_cycle_uniform_rr`. Append `--resume` with the original
settings to continue. Each entry point uses `scripts/_snap_10k_evaluation.py`
and its own directory under `experiments/results/snap_10k/`. The runner checks
the phase 37 manifest, graph hashes, native counts and supplied inputs before
sampling. It prints trial starts and atomically checkpoints signed estimates
before printing completion. MARE uses the original non-induced ground truth.

The six edited package modules are `randomized_response.py`, `diamond_rr_only.py`,
`tailed_triangle_rr_only.py`, `four_clique.py`, `four_path_sc_escape.py` and
`four_cycle_uniform_rr.py`. Row-wise dense RR mirrors each reported pair once.
Blocked products use float64 and can change floating-point summation order.
The k-CoreD/public-cap and SC-ESCAPE opt-ins now accept 12,008 vertices.
C4 samples independent uniform distinct four-sets and one of three cycle orders
per candidate, retaining repeated candidates across draws. Compact integer IDs
and full-trial participation counts allow bounded batches of independently
randomized wedge reports. Its batched PRNG draw order differs from the historical
implementation. Historical runners continue using their original paths.

Static source inspection and py_compile covered the new runner code and edited
estimator modules. No estimator calls, tests, timings or experimental results.
The largest dense matrix alone requires about 1.07 GiB; cubic arithmetic and
millions of C4 candidates can still make 20 trials per cell expensive.
No new dependencies. Execution and numerical verification remain pending.
