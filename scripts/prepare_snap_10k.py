"""Prepare the separately selectable 10k SNAP suite from pinned source archives."""
import csv
import gzip
import io
import json
import math
from pathlib import Path
import subprocess
import tempfile
import zipfile

from prepare_snap_large import limit_memory, records
from private_graphlets.escape import build_count_four, parse_count_four_output
from private_graphlets.graph import SimpleGraph
from private_graphlets.graph_datasets import (
    PROJECT, canonical_bytes, digest, json_bytes, load_prepared_graph, write_identical_or_new,
)

RAW = PROJECT / "data/raw/snap_10k"
OUT = PROJECT / "data/processed/snap_10k"
BUILD = PROJECT / "build/snap_10k"
SOURCES = (
    ("gnutella04", "p2p-Gnutella04.txt.gz", 10876, 39994,
     "44b7bf7b2238dc1fae8f50146b769b803ed7455e1fd7a598daebce319803397e"),
    ("ca_hepph", "ca-HepPh.txt.gz", 12008, 118521,
     "8d679f64ea507834613f4c09e6f692cc8a2405d5a01bfe1ee3b24fbbea1d807f"),
    ("crocodile", "wikipedia.zip", 11631, 170918,
     "aeef409fca6b08abe9e3751bf41839b2544d499f0eca174701f87c9f93c71b86"),
)


def inputs(archive):
    if archive.suffix == ".zip":
        prefix = "wikipedia/crocodile/musae_crocodile_"
        with zipfile.ZipFile(archive) as z:
            with io.TextIOWrapper(z.open(prefix + "target.csv")) as stream:
                nodes = sorted(int(row["id"]) for row in csv.DictReader(stream))
            with io.TextIOWrapper(z.open(prefix + "edges.csv")) as stream:
                pairs = [(int(r["id1"]), int(r["id2"])) for r in csv.DictReader(stream)]
    else:
        with gzip.open(archive) as stream:
            pairs = [tuple(map(int, line.split())) for line in records(stream)]
        nodes = sorted({v for edge in pairs for v in edge})
    return nodes, pairs


def main():
    binary = build_count_four(build_dir=BUILD)
    graphs = []
    for name, filename, n, published, pin in SOURCES:
        archive = RAW / filename
        if digest(archive) != pin:
            raise ValueError(f"{archive}: archive hash mismatch")
        nodes, pairs = inputs(archive)
        ids = {v: i for i, v in enumerate(nodes)}
        if len(nodes) != n or len(ids) != n:
            raise ValueError(f"{name}: incomplete vertex roster")
        loops = sum(u == v for u, v in pairs)
        graph = SimpleGraph.from_edges(n, ((ids[u], ids[v]) for u, v in pairs if u != v))
        path = OUT / f"{name}.edges"
        mapping = OUT / f"{name}.mapping.json"
        write_identical_or_new(path, canonical_bytes(graph))
        write_identical_or_new(mapping, json_bytes([dict(processed_id=i, original_id=v)
                                                   for i, v in enumerate(nodes)]))
        m = graph.num_edges
        spec = dict(id=name, family="prepared_edge_list", n=n, m=m,
                    path=str(path.relative_to(PROJECT)), sha256=digest(path))
        if load_prepared_graph(spec) != graph:
            raise ValueError(f"{name}: round-trip failure")
        with tempfile.TemporaryDirectory(dir=BUILD) as work:
            subprocess.run([binary, path], cwd=work, check=True, timeout=120,
                           preexec_fn=limit_memory, stdout=subprocess.DEVNULL)
            raw = (Path(work) / "out.txt").read_text()
        counts = parse_count_four_output(raw, num_vertices=n, num_edges=m)
        if counts.four_vertex[0] != math.comb(n, 4):
            raise ValueError("ESCAPE four-set column lost precision")
        degrees = list(map(len, graph.adjacency))
        graphs.append(dict(**spec, archive=filename, archive_sha256=pin, original_vertices=n,
                           original_edges=published, raw_records=len(pairs), self_loops_removed=loops,
                           duplicate_or_reverse_edges_removed=len(pairs)-loops-m, isolates=degrees.count(0),
                           maximum_degree=max(degrees), public_D_max=max(degrees), density=m/math.comb(n, 2),
                           mapping_path=str(mapping.relative_to(PROJECT)), mapping_sha256=digest(mapping),
                           escape_output=raw, connected_four=counts.connected_four))
        print(name, len(pairs), loops, m, max(degrees), counts.connected_four, flush=True)
    build = json.loads((BUILD / "build.json").read_text())
    write_identical_or_new(OUT / "graph_manifest.json", json_bytes(dict(
        dataset_suite="snap_10k", escape_source_sha256=build["source_sha256"], graphs=graphs)))


if __name__ == "__main__":
    main()
