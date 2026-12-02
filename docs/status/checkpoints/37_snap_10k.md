# 37 — Full 10k SNAP graphs

Completed 2026-12-01. Downloaded the three Stanford archives into the ignored
`data/raw/snap_10k/` directory. Reproduction on WSL uses the existing environment
and pinned native ESCAPE checkout. In an empty archive directory download with:

```bash
curl -fsSLO https://snap.stanford.edu/data/p2p-Gnutella04.txt.gz
curl -fsSLO https://snap.stanford.edu/data/ca-HepPh.txt.gz
curl -fsSLO https://snap.stanford.edu/data/wikipedia.zip
```

From the project root run `.venv/bin/python scripts/prepare_snap_10k.py`.
It checks archive SHA-256 pins, reads the gzip edge lists and only the Crocodile
edge and target CSVs in the Wikipedia archive. The complete target ID column
provides the Crocodile roster. For both text archives, unique IDs across all
endpoints, including loops, matched the full published vertex count. Sorted
numeric original IDs map to 0-based IDs. All components are retained.

| Source | Vertices before and after | Published edges | File rows | Loops removed | Reverse/duplicate non-loop rows removed | Simple edges | Public Dmax |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Gnutella04](https://snap.stanford.edu/data/p2p-Gnutella04.html) | 10876 | 39994 | 39994 | 0 | 0 | 39994 | 103 |
| [ca-HepPh](https://snap.stanford.edu/data/ca-HepPh.html) | 12008 | 118521 | 237010 | 32 | 118489 | 118489 | 491 |
| [Wikipedia Crocodile](https://snap.stanford.edu/data/wikipedia-article-networks.html) | 11631 | 170918 | 180020 | 145 | 9102 | 170773 | 3546 |

All three canonical files round-tripped through the hash-checked prepared loader.
Native count_four read each file directly within 120 seconds and a 1 GiB
address-space limit. The earlier adapter and snap_large preparation size limits
remain in place. Native connected counts are accumulated in 64-bit integers;
the parser checked integral outputs below 2^53 and the n,2m headers. The
four-set column also matched Python's integer binomial coefficient on each graph.

| Graph | 4-clique | Diamond | 4-cycle | P4 (3-path) | Tailed triangle |
|---|---:|---:|---:|---:|---:|
| Gnutella04 | 3 | 750 | 28497 | 6669534 | 45558 |
| ca-HepPh | 150281372 | 936890335 | 486866960 | 3146167903 | 2406436811 |
| Crocodile | 3268191 | 141173584 | 585264980 | 4762275932 | 921125050 |

The seven files in `data/processed/snap_10k/` comprise three canonical edge
lists, three ID mappings and a separate manifest with densities, public bounds,
native outputs and hashes. The new ground-truth group preserves the existing
six-column order, including the 3-star column already emitted by ESCAPE.
Changed files also include the preparation script, .gitignore, data/README.md,
data/fixtures/expected_counts.json, STATUS.md and this checkpoint.
Build evidence is local under build/snap_10k/. No new dependencies.

The first download attempt encountered sandbox DNS restrictions; the permitted
downloads succeeded using curl after removing an unsupported --no-clobber option.
Checks covered data compatibility and exact counts only. Future evaluations
can select the separate manifest explicitly; no private trials ran.
