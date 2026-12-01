"""Serial two-round SC-ESCAPE non-induced P4 evaluation on the three full SNAP graphs."""
import argparse
import csv
import fcntl
import json
import math
import os
from pathlib import Path
import time

import numpy as np

from private_graphlets.four_path_sc_escape import SCEscapeBudget, estimate_sc_escape
from private_graphlets.escape import parse_count_four_output
from private_graphlets.graph_datasets import PROJECT, digest, load_prepared_graph

OUTPUT = PROJECT / "experiments/results/four_path_sc_escape_large"
MANIFEST = PROJECT / "data/processed/snap_large/graph_manifest.json"
EXPECTED = {"email_eu_core": (345, 85_410_303), "facebook": (1045, 1_055_326_189),
            "wikispeedia": (1621, 1_815_716_842)}
EPSILONS = (0.5, 0.75, 1.0, 2.0)


RESULT_FIELDS = ("estimate", "degree_product_estimate", "triangle_estimate", "runtime_seconds")


def budget_for(epsilon):
    budget = SCEscapeBudget(degree=.10 * epsilon, rr=.20 * epsilon,
                            product=.30 * epsilon, triangle=.30 * epsilon)
    if not math.isclose(budget.total, epsilon, rel_tol=1e-14, abs_tol=0):
        raise ValueError("SC-ESCAPE budget must satisfy 2D + R + S + T = epsilon")
    return budget


def load_inputs():
    specs = json.loads(MANIFEST.read_text())["graphs"]
    lookup = {row["id"]: row for row in specs}
    if len(specs) != len(EXPECTED) or lookup.keys() != EXPECTED.keys():
        raise ValueError("expected exactly the three large SNAP graphs")
    graphs, metadata = [], []
    for name, (bound, expected) in EXPECTED.items():
        spec = lookup[name]
        graph = load_prepared_graph(spec)
        count = parse_count_four_output(spec["escape_output"], num_vertices=graph.num_vertices,
                                        num_edges=graph.num_edges).connected_four["3-path"]
        if count != expected or count != spec["connected_four"]["3-path"]:
            raise ValueError(f"{name}: cached ESCAPE 3-path count disagrees")
        if any(len(row) > bound for row in graph.adjacency):
            raise ValueError(f"{name}: graph violates the supplied public degree bound")
        graphs.append(graph)
        metadata.append(dict(graph=name, n=graph.num_vertices, m=graph.num_edges,
                             sha256=spec["sha256"], D_max=bound, exact_count=count))
    return graphs, metadata


def write_csv(path, rows):
    temporary = path.with_suffix(".csv.tmp")
    with temporary.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def trial_key(config, ordinal):
    cell, trial = divmod(ordinal, config["trials"])
    gi, ei = divmod(cell, len(EPSILONS))
    epsilon = EPSILONS[ei]
    seed = (config["master_seed"] << 64) | (gi << 48) | (ei << 32) | trial
    return dict(**config["graphs"][gi], epsilon=epsilon, **config["stage_budgets"][ei],
                trial=trial, seed=seed)


def read_checkpoint(path, config, total):
    if not path.exists():
        if (path.parent / "summary.csv").exists():
            raise ValueError("summary exists without its trial checkpoint")
        return []
    with path.open(newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != [*trial_key(config, 0), *RESULT_FIELDS]:
            raise ValueError("unexpected trial CSV columns")
        rows = list(reader)
    if len(rows) > total:
        raise ValueError("trial checkpoint exceeds configured grid")
    for ordinal, row in enumerate(rows):
        key = trial_key(config, ordinal)
        if None in row or any(row[k] != str(value) for k, value in key.items()):
            raise ValueError(f"incompatible trial checkpoint at row {ordinal + 1}")
        elapsed = float(row["runtime_seconds"])
        if not all(math.isfinite(float(row[k])) for k in RESULT_FIELDS) or elapsed < 0:
            raise ValueError(f"invalid trial value at row {ordinal + 1}")
    return rows


def summaries(rows, trials):
    records = []
    for start in range(0, len(rows), trials):
        cell = rows[start:start + trials]
        first = cell[0]
        truth = int(first["exact_count"])
        values = np.array([float(r["estimate"]) for r in cell])
        errors = values - truth
        mse = np.mean(errors**2)
        mae = np.mean(abs(errors))
        records.append(dict(graph=first["graph"], epsilon=first["epsilon"], D_max=first["D_max"],
                            trials=len(cell), exact_count=truth, mean_estimate=values.mean(),
                            mse=mse, rmse=math.sqrt(mse), mae=mae, mare=mae/truth,
                            bias=values.mean()-truth, variance=values.var(ddof=0), variance_ddof=0,
                            mean_runtime_seconds=np.mean([float(r["runtime_seconds"]) for r in cell])))
    return records


def run(output, trials, seed, resume):
    if not 1 <= trials <= 2**32 or seed < 0:
        raise ValueError("require 1..2^32 trials per cell and a nonnegative seed")
    graphs, metadata = load_inputs()
    budgets = [budget_for(epsilon) for epsilon in EPSILONS]
    stages = [dict(epsilon_D=b.degree, epsilon_R=b.rr, epsilon_S=b.product,
                   epsilon_T=b.triangle, epsilon_total=b.total) for b in budgets]
    config = dict(method="sc_escape", graphs=metadata, epsilons=list(EPSILONS),
                  stage_budgets=stages, trials=trials, master_seed=seed,
                  seed_rule="(master<<64)|(graph_index<<48)|(epsilon_index<<32)|trial",
                  manifest_sha256=digest(MANIFEST), numpy_version=np.__version__)
    total = len(graphs) * len(EPSILONS) * trials
    if not resume:
        output.mkdir(parents=True, exist_ok=False)
    # Lock the directory itself so an incompatible resume creates no artifacts.
    lock = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        config_path = output / "config.json"
        if resume:
            if json.loads(config_path.read_text()) != config:
                raise ValueError("resume configuration differs from config.json")
        else:
            temporary = config_path.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(config, indent=2) + "\n")
            temporary.replace(config_path)
        path = output / "trials.csv"
        rows = read_checkpoint(path, config, total)
        for ordinal in range(len(rows), total):
            key = trial_key(config, ordinal)
            graph = graphs[ordinal // (trials * len(EPSILONS))]
            epsilon, trial_seed = key["epsilon"], key["seed"]
            budget = budgets[(ordinal // trials) % len(budgets)]
            bound = key["D_max"]
            start = time.perf_counter()
            result = estimate_sc_escape(graph, budget=budget, public_max_degree=bound,
                                        seed=trial_seed, large_graph=True)
            elapsed = time.perf_counter() - start
            rows.append(dict(**key, estimate=result.estimate, degree_product_estimate=result.degree_product_estimate,
                             triangle_estimate=result.triangle_estimate, runtime_seconds=elapsed))
            write_csv(path, rows)
            print(f"{key['graph']} epsilon={epsilon:g} trial={key['trial'] + 1}/{trials} "
                  f"elapsed={elapsed:.3f}s saved={len(rows)}/{total}", flush=True)
            if len(rows) % trials == 0:
                write_csv(output / "summary.csv", summaries(rows, trials))
        # Also recover an interruption between the final trial and summary writes.
        if resume:
            write_csv(output / "summary.csv", summaries(rows, trials))
    finally:
        os.close(lock)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "resume"], default="run", nargs="?")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--trials", type=int, default=20)
    parser.add_argument("--seed", type=int, default=43)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    run(args.output, args.trials, args.seed, args.resume or args.command == "resume")
