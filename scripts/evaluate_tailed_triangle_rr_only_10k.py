"""SNAP 10k RR-only non-induced tailed triangle evaluation."""
from _snap_10k_evaluation import main
from private_graphlets.tailed_triangle_rr_only import estimate as rr_estimate


def settings(graph, epsilon):
    return dict(epsilon_rr=epsilon)


def estimate(graph, key):
    return rr_estimate(graph, key["epsilon"], seed=key["seed"], blocked=True).estimate


if __name__ == "__main__":
    main("tailed_triangle_rr_only", "tailed triangle", settings, estimate)
