"""SNAP 10k RR-only non-induced diamond evaluation."""
from _snap_10k_evaluation import main
from private_graphlets.diamond_rr_only import estimate_rr_only_diamonds as rr_estimate


def settings(graph, epsilon):
    return dict(epsilon_rr=epsilon)


def estimate(graph, key):
    return rr_estimate(graph, key["epsilon"], seed=key["seed"], blocked=True).estimate


if __name__ == "__main__":
    main("diamond_rr_only", "diamond", settings, estimate)
