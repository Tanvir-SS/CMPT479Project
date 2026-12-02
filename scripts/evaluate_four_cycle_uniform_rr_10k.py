"""SNAP 10k uniform wedge-RR non-induced four-cycle evaluation."""
from _snap_10k_evaluation import main
from private_graphlets.four_cycle_uniform_rr import estimate_compact, sample_count


def settings(graph, epsilon):
    return dict(q=sample_count(graph["n"]))


def estimate(graph, key):
    return estimate_compact(graph, key["epsilon"], seed=key["seed"])


if __name__ == "__main__":
    main("four_cycle_uniform_rr", "4-cycle", settings, estimate)
