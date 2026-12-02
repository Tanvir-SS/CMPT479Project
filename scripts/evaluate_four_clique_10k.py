"""SNAP 10k non-induced four-clique evaluation with supplied public cap."""
from _snap_10k_evaluation import main
from private_graphlets.four_clique import CliqueBudget, estimate_four_cliques
from private_graphlets.kcore import KCoreConfig

BUDGETS = {b.total: b for b in (
    CliqueBudget(.5, .05, 0., .3275, .1225), CliqueBudget(.75, .075, 0., .4831, .1919),
    CliqueBudget(1., .10, 0., .6329, .2671), CliqueBudget(2., .20, 0., 1.1699, .6301))}
KCORE = KCoreConfig(psi=.5, threshold_fraction=.5, bias_factor=1)


def settings(graph, epsilon):
    b = BUDGETS[epsilon]
    return dict(D_max=graph["D_max"], epsilon_O=b.ordering, epsilon_D=b.cap,
                epsilon_R=b.rr, epsilon_C=b.count)


def estimate(graph, key):
    epsilon = key["epsilon"]
    return estimate_four_cliques(graph, epsilon, ordering="kcore", cap_mode="public",
                                 cap=key["D_max"], budget=BUDGETS[epsilon], seed=key["seed"],
                                 beta=.05, kcore_config=KCORE, large_public_cap=True).estimate


if __name__ == "__main__":
    main("four_clique", "4-clique", settings, estimate)
