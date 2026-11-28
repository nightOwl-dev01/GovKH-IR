"""Corpus and pipeline counts for `python -m govkh stats` and the admin endpoint."""
from __future__ import annotations

import json

from . import config, db


def corpus() -> dict:
    with db.connect() as con:
        one = lambda sql: con.execute(sql).fetchone()["n"]  # noqa: E731
        group = lambda sql: {r["k"]: r["n"] for r in con.execute(sql).fetchall()}  # noqa: E731
        out = {
            "sources": one("SELECT count(*) AS n FROM sources"),
            "press": one("SELECT count(*) AS n FROM sources WHERE is_press"),
            "by_doc_type": group("SELECT doc_type AS k, count(*) AS n FROM sources GROUP BY 1 ORDER BY 2 DESC"),
            "by_language": group("SELECT language AS k, count(*) AS n FROM sources GROUP BY 1 ORDER BY 2 DESC"),
            "by_status": group("SELECT status AS k, count(*) AS n FROM sources GROUP BY 1 ORDER BY 2 DESC"),
            "by_institution": group("SELECT institution AS k, count(*) AS n FROM sources GROUP BY 1 ORDER BY 2 DESC LIMIT 25"),
            "documents": group("SELECT parse_status AS k, count(*) AS n FROM documents GROUP BY 1 ORDER BY 2 DESC"),
            "ocr_used": one("SELECT count(*) AS n FROM documents WHERE ocr_used"),
            "chunks": group("""SELECT chunking_strategy || CASE WHEN is_parent THEN ':parent' ELSE ':child' END AS k,
                                      count(*) AS n FROM chunks GROUP BY 1 ORDER BY 1"""),
            "relations": group("SELECT relation AS k, count(*) AS n FROM doc_relations GROUP BY 1 ORDER BY 2 DESC"),
            "embeddings": group("SELECT model_name AS k, count(*) AS n FROM embeddings GROUP BY 1"),
            "queries": group("SELECT split AS k, count(*) AS n FROM queries GROUP BY 1"),
            "judgments": one("SELECT count(*) AS n FROM relevance_judgments"),
        }
    out["indexes"] = {}
    for meta in sorted(config.INDEX_DIR.glob("*/meta.json")):
        m = json.loads(meta.read_text())
        out["indexes"][meta.parent.name] = {"chunks": m.get("chunks"), "modes": sorted(m.get("modes", {}))}
    return out
