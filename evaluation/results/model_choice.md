# Embedding model choice (task 2.9)

Dev queries: 40. Subset corpus: first 8 structure chunks of each of 1363 pooled documents (7829 chunks), shared by all queries. Relevant documents: 113 (query seeds plus qrels grade >= 2). Documents ranked by best chunk. Distractors come from the lexical pools, so absolute numbers are not comparable with full-corpus runs; the ranking of models is what counts.

| Model | Recall@20 | Recall@100 | MRR | Recall@20 km | Recall@20 en | MRR km | MRR en | chunks/s | query ms | dim |
|---|---|---|---|---|---|---|---|---|---|---|
| bm25_word (reference) | 0.604 | 0.758 | 0.624 | 0.790 | 0.399 | 0.884 | 0.336 |  |  |  |
| BAAI/bge-m3 | 0.880 | 0.944 | 0.789 | 0.894 | 0.864 | 0.958 | 0.601 | 6.15 | 365.8 | 1024 |
| intfloat/multilingual-e5-large | 0.830 | 0.955 | 0.628 | 0.826 | 0.833 | 0.723 | 0.523 | 6.31 | 204.4 | 1024 |
| Qwen/Qwen3-Embedding-0.6B | 0.670 | 0.882 | 0.662 | 0.816 | 0.509 | 0.849 | 0.456 | 2.81 | 265.6 | 1024 |
| google/embeddinggemma-2 | 0.880 | 0.979 | 0.762 | 0.919 | 0.838 | 0.879 | 0.632 | 9.22 | 10.3 | 768 |

## Paired comparison: BGE-M3 vs EmbeddingGemma 2 (2026-11-28)

Per-query, 40 dev queries. Recall@20: BGE-M3 better on 5, EmbeddingGemma 2 on 6, tie 29 (paired t-test p = 0.99,
Wilcoxon p = 0.96). MRR: BGE-M3 better on 8, EmbeddingGemma 2 on 7, tie 25 (t-test p = 0.56, Wilcoxon p = 0.61).
No significant difference. GPU peak while encoding: BGE-M3 2,360 MB, EmbeddingGemma 2 1,923 MB. Throughput was
measured with another training job sharing the GTX 1650, so compare speeds only roughly.
