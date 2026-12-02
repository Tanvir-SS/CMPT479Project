"""Input validation, checkpointing and metrics shared by the five serial 10k runners."""
import argparse
import csv
import fcntl
import json
import math
import os
from pathlib import Path
import time

import numpy as np

from private_graphlets.escape import parse_count_four_output
from private_graphlets.graph_datasets import PROJECT, digest, load_prepared_graph

MANIFEST = PROJECT / "data/processed/snap_10k/graph_manifest.json"
ROOT = PROJECT / "experiments/results/snap_10k"
EPSILONS = (.5, .75, 1., 2.)
PATTERNS = ("diamond", "tailed triangle", "4-clique", "3-path", "4-cycle")
# Input acceptance checks. Truth used for metrics comes from native output.
EXPECTED = {
    "gnutella04": (10876, 39994, 103, (750, 45558, 3, 6669534, 28497)),
    "ca_hepph": (12008, 118489, 491, (936890335, 2406436811, 150281372, 3146167903, 486866960)),
    "crocodile": (11631, 170773, 3546, (141173584, 921125050, 3268191, 4762275932, 585264980)),
}


def load_inputs(pattern):
    specs = json.loads(MANIFEST.read_text())["graphs"]
    lookup = {row["id"]: row for row in specs}
    if len(specs) != len(EXPECTED) or lookup.keys() != EXPECTED.keys():
        raise ValueError("unexpected SNAP 10k suite")
    graphs, metadata = {}, []
    for name, (n, m, bound, expected) in EXPECTED.items():
        spec = lookup[name]
        graph = load_prepared_graph(spec)
        truth = parse_count_four_output(spec["escape_output"], num_vertices=n, num_edges=m).connected_four[pattern]
        if (graph.num_vertices, graph.num_edges, spec["public_D_max"]) != (n, m, bound):
            raise ValueError(f"{name}: dimensions or public bound differ")
        expected_truth = expected[PATTERNS.index(pattern)]
        if (max(map(len, graph.adjacency)) != bound or truth != spec["connected_four"][pattern]
                or truth != expected_truth):
            raise ValueError(f"{name}: degree or cached ESCAPE count differs")
        graphs[name] = graph
        metadata.append(dict(graph=name, n=n, m=m, sha256=spec["sha256"], exact_count=truth,
                             D_max=spec["public_D_max"]))
    return graphs, metadata


def write_csv(path, rows):
    tmp = path.with_suffix(".csv.tmp")
    with tmp.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def coordinate(cells, index, trials, master_seed):
    cell_index, trial = divmod(index, trials)
    gi, ei = divmod(cell_index, len(EPSILONS))
    seed = (master_seed << 64) | (gi << 48) | (ei << 32) | trial
    return dict(**cells[cell_index], trial=trial, seed=seed)


def summarize(rows, cells, trials):
    summary = []
    for i, cell in enumerate(cells):
        group = rows[i*trials:(i+1)*trials]
        if not group:
            break
        x = np.array([float(row["estimate"]) for row in group])
        truth = cell["exact_count"]
        error = x - truth
        mae, mse = np.mean(abs(error)), np.mean(error**2)
        summary.append(dict(**cell, trials=len(group), mare=mae/truth, mae=mae, mse=mse,
                            rmse=math.sqrt(mse), bias=x.mean()-truth, variance=x.var(ddof=0),
                            variance_ddof=0, mean_estimate=x.mean(),
                            mean_runtime_seconds=np.mean([float(row["runtime_seconds"]) for row in group])))
    return summary


def main(method, pattern, settings, estimate):
    parser = argparse.ArgumentParser(description=f"Serial {method} SNAP 10k evaluation")
    parser.add_argument("command", choices=["run"])
    parser.add_argument("--trials", type=int, default=20)
    parser.add_argument("--seed", type=int, default=43)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.trials <= 2**32 or args.seed < 0:
        parser.error("require 1..2^32 trials and a nonnegative master seed")
    graphs, metadata = load_inputs(pattern)
    cells = [dict(method=method, graph=g["graph"], epsilon=e, exact_count=g["exact_count"],
                  **settings(g, e)) for g in metadata for e in EPSILONS]
    config = dict(graphs=metadata, cells=cells, pattern=pattern, trials=args.trials,
                  master_seed=args.seed, numpy_version=np.__version__, manifest_sha256=digest(MANIFEST),
                  seed_rule="(master<<64)|(graph_index<<48)|(epsilon_index<<32)|trial")
    out = ROOT / method
    if not args.resume:
        out.mkdir(parents=True, exist_ok=False)
    lock = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        config_path = out / "config.json"
        if args.resume:
            if json.loads(config_path.read_text()) != config:
                raise ValueError("saved configuration differs")
        else:
            tmp = out / "config.json.tmp"
            tmp.write_text(json.dumps(config, indent=2) + "\n")
            tmp.replace(config_path)
        path = out / "trials.csv"
        rows = []
        if path.exists():
            with path.open(newline="") as stream:
                rows = list(csv.DictReader(stream))
        elif (out / "summary.csv").exists():
            raise ValueError("missing trial checkpoint")
        total = args.trials * len(cells)
        if len(rows) > total:
            raise ValueError("too many saved trials")
        for index in range(total):
            key = coordinate(cells, index, args.trials, args.seed)
            if index < len(rows):
                row = rows[index]
                if any(row[k] != str(v) for k, v in key.items()):
                    raise ValueError(f"incompatible saved coordinate at row {index+1}")
                if not all(math.isfinite(float(row[k])) for k in ("estimate", "runtime_seconds")):
                    raise ValueError(f"invalid result at row {index+1}")
                continue
            label = f"{key['graph']} epsilon={key['epsilon']:g} trial={key['trial']+1}/{args.trials}"
            graph = graphs[key["graph"]]
            print(f"Starting {label}", flush=True)
            start = time.perf_counter()
            value = estimate(graph, key)
            elapsed = time.perf_counter() - start
            if not math.isfinite(value):
                raise FloatingPointError(f"nonfinite estimate: {label}")
            rows.append(dict(**key, estimate=value, runtime_seconds=elapsed))
            write_csv(path, rows)
            print(f"Saved {label} elapsed={elapsed:.3f}s completed={len(rows)}/{total}", flush=True)
            if len(rows) % args.trials == 0:
                write_csv(out/"summary.csv", summarize(rows, cells, args.trials))
        # Repair a summary interrupted after the final atomic trial save.
        if args.resume:
            write_csv(out/"summary.csv", summarize(rows, cells, args.trials))
    finally:
        os.close(lock)
