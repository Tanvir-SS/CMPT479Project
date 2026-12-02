"""SNAP 10k SC-ESCAPE non-induced P4 evaluation."""
import math
from _snap_10k_evaluation import EPSILONS, main
from private_graphlets.four_path_sc_escape import SCEscapeBudget, estimate_sc_escape

BUDGETS = {e: SCEscapeBudget(.10*e, .20*e, .30*e, .30*e) for e in EPSILONS}


def settings(graph, epsilon):
    b = BUDGETS[epsilon]
    if not math.isclose(b.total, epsilon, rel_tol=1e-14):
        raise ValueError("2*degree + rr + product + triangle must equal epsilon")
    return dict(D_max=graph["D_max"], epsilon_D=b.degree, epsilon_R=b.rr,
                epsilon_S=b.product, epsilon_T=b.triangle)


def estimate(graph, key):
    return estimate_sc_escape(graph, budget=BUDGETS[key["epsilon"]], public_max_degree=key["D_max"],
                              seed=key["seed"], large_graph=True).estimate


if __name__ == "__main__":
    main("sc_escape", "3-path", settings, estimate)
