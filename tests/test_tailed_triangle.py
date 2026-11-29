import json
from dataclasses import asdict
from itertools import combinations
from unittest.mock import Mock

import numpy as np
import pytest

from private_graphlets import tailed_triangle_hybrid as hybrid, tailed_triangle_rr_only as only
from private_graphlets.graph import load_edge_list
from private_graphlets.graph_datasets import PROJECT

FIX = PROJECT / 'data/fixtures'
CASES = json.loads((FIX/'expected_counts.json').read_text())['cases']


@pytest.mark.parametrize('name', CASES)
def test_fixture(name):
    graph = load_edge_list(FIX/f'{name}.edges')
    x = np.array([[i in row for i in range(graph.num_vertices)] for row in graph.adjacency], float)
    assert only.polynomial(x) == sum(hybrid.local_contribution(row, x) for row in graph.adjacency) == CASES[name][2]


def test_weighted():
    x = np.triu(np.arange(25).reshape(5, 5)/7 - 1, 1)
    x = x + x.T
    before = x.copy()
    direct = sum(x[v,a]*x[v,b]*x[a,b]*x[v,c] for v in range(5)
                 for a,b in combinations(set(range(5))-{v}, 2) for c in set(range(5))-{a,b,v})
    assert only.polynomial(x) == pytest.approx(direct)
    np.testing.assert_array_equal(x, before)


def test_protocol(monkeypatch):
    graph = load_edge_list(FIX/'edgeless.edges')
    sample = Mock(wraps=only.rr.sample_rr_upper)
    monkeypatch.setattr(only.rr, 'sample_rr_upper', sample)
    monkeypatch.setattr(only, 'polynomial', lambda x: -1.25)
    result = only.estimate(graph, 1., seed=35)
    assert asdict(result) == dict(estimate=-1.25, privacy_status='experimental_unverified')
    assert sample.call_count == 1 and sample.call_args.args[1] == 1
    n = graph.num_vertices
    r, c = hybrid.choose_allocation(n, 3, 1.)
    assert r + c == 1.
    noise = Mock()
    noise.laplace.return_value = np.full(n, -.125)
    rr_rng = np.random.default_rng(35)
    monkeypatch.setattr(np.random, 'default_rng', Mock(side_effect=[rr_rng, noise]))
    result = hybrid.estimate(graph, 3, r, c, seed=35)
    assert sample.call_count == 2 and sample.call_args.args[1:] == (r, rr_rng)
    noise.laplace.assert_called_once_with(0., pytest.approx(6 / (-np.expm1(-r)*c)), size=n)
    assert asdict(result) == dict(estimate=-.125*n, privacy_status='experimental_unverified')
