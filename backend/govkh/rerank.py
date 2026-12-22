"""Cross-encoder reranking of the top documents (proposal 10.3, task 3.12, experiment E4).

The first-stage method returns documents with their best chunks; the cross-encoder reads (query, title + best chunk)
for the top RERANK_TOP documents and reorders them. Exact reference matches stay on top.
"""
from __future__ import annotations

import threading
from functools import lru_cache

import numpy as np

from . import config, db

MAX_LENGTH = 256  # query + passage tokens; 512 was slower and no better on dev


_lock = threading.Lock()  # FastAPI runs requests in threads: without it, concurrent first searches each load a copy


@lru_cache(maxsize=1)
def _load(name: str):
    import torch
    from sentence_transformers import CrossEncoder
    dev = config.RERANK_DEVICE or ("cuda" if torch.cuda.is_available() else "cpu")
    m = CrossEncoder(name, max_length=MAX_LENGTH, device="cpu")
    if dev == "cuda":
        # The 250k-word embedding table is ~1 GB of the 568M parameters but is only looked up, so it goes to float16;
        # the transformer layers stay float32 (on the GTX 1650 float16 matmul is 5x slower than float32). ~1.4 GB total.
        try:
            m.model.get_input_embeddings().half()
            m = m.to("cuda")
        except RuntimeError:  # out of GPU memory (OutOfMemoryError, AcceleratorError): rerank on the CPU instead
            m = CrossEncoder(name, max_length=MAX_LENGTH, device="cpu")
            torch.cuda.empty_cache()
            print("rerank: not enough GPU memory, using the CPU", flush=True)
    return m


def model(name: str = config.RERANK_MODEL):
    with _lock:
        return _load(name)


def passages(chunk_ids: list[int]) -> dict[int, str]:
    with db.connect() as con:
        return {r["chunk_id"]: (r["context_header"] + "\n" + r["text"]).strip() for r in con.execute(
            "SELECT chunk_id, context_header, text FROM chunks WHERE chunk_id = ANY(%s)", (chunk_ids,)).fetchall()}


def scores(query: str, texts: list[str], batch_size: int = 8) -> np.ndarray:
    if not texts:
        return np.empty(0, dtype=np.float32)
    return np.asarray(model().predict([(query, t) for t in texts], batch_size=batch_size,
                                      show_progress_bar=False), dtype=np.float32)


def rerank(query: str, order: list[str], best_chunk: dict[str, int], keep_first: int = 0,
           top: int = config.RERANK_TOP) -> list[str]:
    """Reorder order[keep_first:keep_first + top] by cross-encoder score; the rest keeps its place after them."""
    head, cand, tail = order[:keep_first], order[keep_first:keep_first + top], order[keep_first + top:]
    cand = [s for s in cand if s in best_chunk]
    rest = [s for s in order[keep_first:keep_first + top] if s not in best_chunk]
    text = passages([best_chunk[s] for s in cand])
    sc = scores(query, [text.get(best_chunk[s], "") for s in cand])
    ranked = [cand[i] for i in np.argsort(-sc, kind="stable")]
    return head + ranked + rest + tail
