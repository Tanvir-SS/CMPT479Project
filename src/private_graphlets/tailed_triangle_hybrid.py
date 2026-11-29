"""Two-round research simulator. Both neighbors must satisfy the public degree bound."""
import math

import numpy as np

from . import randomized_response as rr
from .noise import validate_epsilon
from .tailed_triangle_rr_only import TailedTriangleResult


def laplace_scale(d_max, epsilon_rr, epsilon_count):
    if type(d_max) is not int or d_max < 0:
        raise ValueError("expected nonnegative public integer degree bound")
    maximum = rr.rr_parameters(epsilon_rr).maximum
    budget = validate_epsilon(epsilon_count)
    return 3 * (d_max - 1) * (d_max - 2) * maximum / budget if d_max >= 3 else 0.


def choose_allocation(n, d_max, epsilon):
    """Minimize the public MSE bound; ties select the smallest RR fraction."""
    total = validate_epsilon(epsilon)
    candidates = []
    for percent in range(1, 100):
        r = total * percent / 100
        c = total - r
        scale = laplace_scale(d_max, r, c)
        weight_bound = n * min(d_max, n-2) * (d_max-2)**2 * math.comb(d_max, 2) if d_max >= 3 else 0
        candidates.append((rr.rr_parameters(r).variance * weight_bound + 2*n*scale**2, r, c))
    _, r, c = min(candidates)
    return r, c


def local_contribution(neighbors, weights):
    degree = len(neighbors)
    if degree < 3:
        return 0.
    ids = np.fromiter(neighbors, dtype=np.intp, count=degree)
    i, j = np.triu_indices(degree, 1)
    return (degree - 2) * weights[ids[i], ids[j]].sum()


def estimate(graph, d_max, epsilon_rr, epsilon_count, *, seed=None):
    scale = laplace_scale(d_max, epsilon_rr, epsilon_count)
    rr_rng, noise_rng = map(np.random.default_rng, np.random.SeedSequence(seed).spawn(2))
    bits = rr.sample_rr_upper(graph, epsilon_rr, rr_rng)
    weights = rr.rr_matrix(graph.num_vertices, bits, epsilon_rr)
    noises = noise_rng.laplace(0., scale, size=graph.num_vertices)
    return TailedTriangleResult(math.fsum(local_contribution(row, weights) + noise
                                         for row, noise in zip(graph.adjacency, noises, strict=True)))
