"""Run or resume the pilot or the large SNAP comparison. Each completed estimate is committed separately."""
import argparse
import fcntl
import json
import sqlite3
import time

import numpy as np
import pandas as pd

from private_graphlets import tailed_triangle_hybrid as hybrid, tailed_triangle_rr_only as only
from private_graphlets.escape import parse_count_four_output
from private_graphlets.graph_datasets import PROJECT, load_prepared_graph, write_identical_or_new, json_bytes

OUTPUT = PROJECT/'experiments/results/tailed_triangle_pilot'
# Supplied acceptance checks. Actual truth comes from parsing the native output.
EXPECTED = {
    'karate': (34, 78, 17, 924), 'dolphins': (62, 159, 12, 1644),
    'les_miserables': (77, 254, 36, 15347), 'brightkite_50': (50, 97, 49, 2812),
    'ba_n100': (100, 1600, 75, 961713), 'sbm_n100': (100, 760, 24, 31718),
    'email_eu_core': (1005, 16064, 345, 29963822),
}
EPSILONS = [.5, .72, 1., 2.]


LARGE_EXPECTED = {
    'email_eu_core': EXPECTED['email_eu_core'],
    'facebook': (4039, 88234, 1045, 703783680),
    'wikispeedia': (4604, 106537, 1621, 407244381),
}


def inputs(expected_graphs):
    base = PROJECT/'data/processed'
    small = {r['id']: r for r in json.loads((base/'graph_manifest.json').read_text())['graphs']}
    large = {r['id']: r for r in json.loads((base/'snap_large/graph_manifest.json').read_text())['graphs']}
    for name, (n, m, bound, expected) in expected_graphs.items():
        if name in small:
            row = small[name]
            spec = dict(n=row['processed_vertices'], m=row['processed_edges'], sha256=row['sha256'],
                        path='data/processed/'+row['path'])
            raw = row['validation']['escape_output']
        else:
            spec = large[name]
            raw = spec['escape_output']
        graph = load_prepared_graph(spec)
        truth = parse_count_four_output(raw, num_vertices=n, num_edges=m).connected_four['tailed triangle']
        if (graph.num_vertices, graph.num_edges, truth) != (n, m, expected) or max(map(len, graph.adjacency)) > bound:
            raise ValueError(f'{name}: supplied dimensions, public bound or truth disagree')
        yield graph, dict(graph=name, sha256=spec['sha256'], n=n, m=m, exact_count=truth, d_max=bound)


def run(output, expected_graphs, epsilons, master_seed):
    cells = []
    graphs = {}
    for graph, meta in inputs(expected_graphs):
        graphs[meta['graph']] = graph
        for epsilon in epsilons:
            r, c = hybrid.choose_allocation(meta['n'], meta['d_max'], epsilon)
            for method, er, ec in [('rr_only', epsilon, 0.), ('hybrid', r, c)]:
                cells.append(dict(**meta, method=method, epsilon=epsilon, epsilon_rr=er, epsilon_count=ec))
    config = dict(master_seed=master_seed, trials_per_cell=20, cells=cells,
                  seed_rule=f'({master_seed}<<32)|(cell_index<<8)|trial; cell index includes method')
    write_identical_or_new(output/'config.json', json_bytes(config))
    with sqlite3.connect(output/'trials.sqlite3') as db:
        db.execute('CREATE TABLE IF NOT EXISTS trials(seed INTEGER PRIMARY KEY, payload TEXT)')
        rows = []
        for index, cell in enumerate(cells):
            graph = graphs[cell['graph']]
            for trial in range(20):
                seed = (master_seed << 32) | (index << 8) | trial
                saved = db.execute('SELECT payload FROM trials WHERE seed=?', (seed,)).fetchone()
                if saved:
                    rows.append(json.loads(saved[0]))
                    continue
                start = time.perf_counter()
                if cell['method'] == 'rr_only':
                    result = only.estimate(graph, cell['epsilon'], seed=seed)
                else:
                    result = hybrid.estimate(graph, cell['d_max'], cell['epsilon_rr'], cell['epsilon_count'], seed=seed)
                record = dict(**cell, trial=trial, seed=seed, estimate=result.estimate,
                              runtime_seconds=time.perf_counter()-start)
                db.execute('INSERT INTO trials VALUES (?,?)', (seed, json.dumps(record, allow_nan=False)))
                db.commit()
                rows.append(record)
    frame = pd.DataFrame(rows)
    summary = []
    for cell, (_, group) in zip(cells, frame.groupby(['graph','epsilon','method'], sort=False), strict=True):
        x = group.estimate.to_numpy()
        errors = x - cell['exact_count']
        mse = np.mean(errors**2)
        mae = np.mean(abs(errors))
        summary.append(dict(**cell, trials=len(x), mean_estimate=x.mean(), mse=mse, rmse=np.sqrt(mse),
                            mae=mae, mare=mae/cell['exact_count'], bias=x.mean()-cell['exact_count'],
                            variance=x.var(ddof=0), mean_runtime_seconds=group.runtime_seconds.mean(),
                            negative_count=sum(x<0), negative_pct=100*np.mean(x<0),
                            fractional_count=sum(x!=np.trunc(x))))
    for name, table in [('trials', frame), ('summary', pd.DataFrame(summary))]:
        temporary = output/(name+'.tmp')
        table.to_csv(temporary, index=False, float_format='%.17g')
        temporary.replace(output/(name+'.csv'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--large', action='store_true', help='run the separate Task 36 comparison')
    large = parser.parse_args().large
    output = OUTPUT.with_name('tailed_triangle_large_comparison') if large else OUTPUT
    output.mkdir(parents=True, exist_ok=True)
    with (output/'run.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if large:
            run(output, LARGE_EXPECTED, [.5, .75, 1., 2.], 43)
        else:
            run(output, EXPECTED, EPSILONS, 42)
