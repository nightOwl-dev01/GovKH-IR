"""LADR (ladr.py) on a toy corpus: no database, no model. Run from Project/backend: ../.venv/bin/python -m pytest"""
from types import SimpleNamespace

import numpy as np
import pytest

from govkh import ladr


@pytest.fixture
def toy(monkeypatch):
    # 6 chunk vectors on a circle; the query points at chunk 3, which BM25 does not return
    ang = np.linspace(0, np.pi, 6)
    matrix = np.stack([np.cos(ang), np.sin(ang)], axis=1).astype(np.float32)
    sims = matrix @ matrix.T
    np.fill_diagonal(sims, -2)
    graph = np.argsort(-sims, axis=1)[:, :2].astype(np.int32)   # 2 nearest neighbours each
    monkeypatch.setattr(ladr.dense, "get", lambda *a, **k: SimpleNamespace(matrix=matrix))
    monkeypatch.setattr(ladr, "graph", lambda *a, **k: graph)
    return matrix


def test_proactive_reaches_a_chunk_without_lexical_match_through_its_neighbour(toy):
    rows, _ = ladr.search(toy[3], np.array([2]), k=2)
    assert rows[0] == 3


def test_adaptive_walks_several_hops(toy):
    # seed 0 is far from the query; proactive (one hop) cannot reach chunk 3, adaptive can
    pro, _ = ladr.search(toy[3], np.array([0]), k=2)
    ada, _ = ladr.search(toy[3], np.array([0]), adaptive=True, k=2, depth=1)
    assert 3 not in pro and ada[0] == 3


def test_mask_drops_filtered_chunks(toy):
    mask = np.ones(6, dtype=np.float32)
    mask[3] = 0
    rows, _ = ladr.search(toy[3], np.array([2]), k=2, dmask=mask)
    assert 3 not in rows


def test_rbo():
    assert ladr.rbo([1, 2, 3], [1, 2, 3]) == pytest.approx(1.0)
    assert ladr.rbo([1, 2, 3], [4, 5, 6]) == 0.0


def test_weighted_rrf_lets_the_heavier_list_win():
    from govkh.retrieval import rrf
    lex, den = np.array([1, 2]), np.array([2, 1])
    assert rrf(lex, den)[0].tolist() in ([1, 2], [2, 1])          # equal weights: a tie
    assert rrf(lex, den, weights=(0.5, 1.0))[0].tolist() == [2, 1]  # dense counts more
