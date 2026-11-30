"""Serial non-induced K4 evaluation on the full SNAP suite with given public caps."""
import argparse
import csv
from dataclasses import asdict
import fcntl
import json
import math
from pathlib import Path
import time

import numpy as np

from private_graphlets.escape import parse_count_four_output
from private_graphlets.four_clique import CliqueBudget, simulate_four_cliques
from private_graphlets.graph_datasets import PROJECT, digest, load_prepared_graph
from private_graphlets.kcore import KCoreConfig

OUTPUT = PROJECT / "experiments/results/four_clique_large_public_dmax"
MANIFEST = PROJECT / "data/processed/snap_large/graph_manifest.json"
# Public bounds and acceptance checks on the cached native count.
DATASETS = {"email_eu_core": (345, 423750), "facebook": (1045, 30004668),
            "wikispeedia": (1621, 1868968)}
# CliqueBudget validates the stage sum against total epsilon with rel_tol=1e-14.
BUDGETS = (
    CliqueBudget(.50, .0500, 0., .3275, .1225),
    CliqueBudget(.75, .0750, 0., .4831, .1919),
    CliqueBudget(1., .1000, 0., .6329, .2671),
    CliqueBudget(2., .2000, 0., 1.1699, .6301),
)
KCORE = KCoreConfig(psi=.5, threshold_fraction=.5, bias_factor=1)
BETA = .05


def load_inputs():
    specs = json.loads(MANIFEST.read_text())["graphs"]
    lookup = {s["id"]: s for s in specs}
    if len(specs) != len(DATASETS) or lookup.keys() != DATASETS.keys():
        raise ValueError("expected exactly the three large SNAP datasets")
    graphs, metadata = [], []
    for name, (cap, expected) in DATASETS.items():
        spec = lookup[name]
        graph = load_prepared_graph(spec)
        truth = parse_count_four_output(spec["escape_output"], num_vertices=graph.num_vertices,
                                        num_edges=graph.num_edges).connected_four["4-clique"]
        if truth != expected or spec["connected_four"]["4-clique"] != truth:
            raise ValueError(f"{name}: cached native 4-clique count disagrees")
        if any(len(row) > cap for row in graph.adjacency):
            raise ValueError(f"{name}: graph exceeds supplied public D_max")
        metadata.append(dict(graph=name, n=graph.num_vertices, m=graph.num_edges,
                             D_max=cap, exact_count=truth, sha256=spec["sha256"]))
        graphs.append(graph)
    return graphs, metadata


def write_csv(path, records):
    """Publish the complete small table atomically, including on the first trial."""
    tmp = path.with_suffix(".csv.tmp")
    with tmp.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
    tmp.replace(path)


def summary(cell, rows):
    estimates = np.array([float(row["estimate"]) for row in rows])
    errors = estimates - cell["exact_count"]
    mse = np.mean(errors**2)
    mae = np.mean(abs(errors))
    return dict(**cell, trials=len(rows), mean_estimate=estimates.mean(),
                mse=mse, rmse=math.sqrt(mse), mae=mae, mare=mae/cell["exact_count"],
                bias=errors.mean(), variance=estimates.var(ddof=0),
                mean_runtime_seconds=np.mean([float(row["runtime_seconds"]) for row in rows]))


def run(output, trials, master_seed, resume):
    if not 1 <= trials <= 2**32 or master_seed < 0:
        raise ValueError("require 1..2^32 trials per cell and a nonnegative master seed")
    graphs, metadata = load_inputs()
    config = dict(graphs=metadata, budgets=[asdict(b) for b in BUDGETS],
                  ordering="kcore", cap_mode="public", kcore=asdict(KCORE), beta=BETA,
                  master_seed=master_seed, trials=trials, numpy_version=np.__version__,
                  manifest_sha256=digest(MANIFEST),
                  seed_rule="(master<<64)|(graph_index<<48)|(epsilon_index<<32)|trial")
    if resume and not output.is_dir():
        raise FileNotFoundError(f"no run to resume at {output}")
    output.mkdir(parents=True, exist_ok=resume)
    with (output/"run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        path = output/"config.json"
        if resume:
            if json.loads(path.read_text()) != config:
                raise ValueError("cannot resume with a different configuration")
        else:
            tmp = path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(config, indent=2) + "\n")
            tmp.replace(path)
        trial_path = output/"trials.csv"
        rows = []
        if trial_path.exists():
            with trial_path.open(newline="") as stream:
                rows = list(csv.DictReader(stream))
        if len(rows) > len(graphs)*len(BUDGETS)*trials:
            raise ValueError("too many saved trials")
        ordinal = 0
        summaries = []
        for gi, (graph, meta) in enumerate(zip(graphs, metadata, strict=True)):
            for ei, budget in enumerate(BUDGETS):
                cell = dict(**meta, epsilon=budget.total, epsilon_O=budget.ordering,
                            epsilon_D=budget.cap, epsilon_R=budget.rr, epsilon_C=budget.count)
                start = ordinal
                for trial in range(trials):
                    seed = (master_seed << 64) | (gi << 48) | (ei << 32) | trial
                    key = dict(**cell, trial=trial, seed=seed)
                    if ordinal < len(rows):
                        row = rows[ordinal]
                        if any(row[k] != str(v) for k, v in key.items()):
                            raise ValueError(f"incompatible saved trial at row {ordinal}")
                        if not all(math.isfinite(float(row[k])) for k in ("estimate", "runtime_seconds")):
                            raise ValueError(f"nonfinite saved trial at row {ordinal}")
                    else:
                        begin = time.perf_counter()
                        simulation = simulate_four_cliques(
                            graph, budget.total, ordering="kcore", cap_mode="public",
                            cap=meta["D_max"], budget=budget, beta=BETA, kcore_config=KCORE,
                            seed=seed, large_public_cap=True)
                        seconds = time.perf_counter() - begin
                        result = simulation.result
                        del simulation  # Drop the dense RR transcript before the next trial.
                        if result.budget != budget or result.released_cap != meta["D_max"]:
                            raise ValueError("simulator returned a different budget or cap")
                        rows.append(dict(**key, estimate=result.estimate, runtime_seconds=seconds))
                        write_csv(trial_path, rows)
                    ordinal += 1
                summaries.append(summary(cell, rows[start:ordinal]))
                write_csv(output/"summary.csv", summaries)
                print(f"{meta['graph']} epsilon={budget.total}: {trials} trials saved", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "resume"], default="run", nargs="?")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--trials", type=int, default=20)
    parser.add_argument("--seed", type=int, default=43)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    run(args.output, args.trials, args.seed, args.resume or args.command == "resume")
