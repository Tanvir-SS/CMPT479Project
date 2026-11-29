"""One-owner RR research simulator for non-induced tailed triangles."""
from dataclasses import dataclass

import numpy as np

from . import randomized_response as rr
from .noise import make_rng


@dataclass(frozen=True, slots=True)
class TailedTriangleResult:
    estimate: float
    privacy_status: str = "experimental_unverified"


def polynomial(weights):
    """Evaluate the distinct-edge polynomial with one matrix multiplication."""
    x = np.asarray(weights, dtype=np.float64)
    common = x @ x
    row_sum = x.sum(axis=1)
    return float(0.5 * np.sum(row_sum[:, None] * x * common) - np.sum(x * x * common))


def estimate(graph, epsilon, *, seed=None):
    bits = rr.sample_rr_upper(graph, epsilon, make_rng(seed))
    return TailedTriangleResult(polynomial(rr.rr_matrix(graph.num_vertices, bits, epsilon)))
