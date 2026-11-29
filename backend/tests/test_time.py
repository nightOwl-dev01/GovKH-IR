"""Years and "current" in the query (retrieval.query_time, _time_order). Run from Project/backend: ../.venv/bin/python -m pytest"""
from types import SimpleNamespace

import numpy as np

from govkh import retrieval as R


def test_years_and_current_are_read():
    assert R.query_time("Water Festival 2025 cancelled") == ([2025], False)
    assert R.query_time("ពន្យារពេលបង់ពន្ធសម្រាប់ឆ្នាំ២០២០") == ([2020], False)
    assert R.query_time("ព.ស. ២៥៦៨") == ([2025], False)
    assert R.query_time("ពន្ធលើប្រាក់បៀវត្សដែលកំពុងអនុវត្ត") == ([], True)
    assert R.query_time("current law on taxation") == ([], True)


def test_new_year_and_document_numbers_are_not_time():
    assert R.query_time("ប្រាក់ឧបត្ថម្ភក្នុងឱកាសពិធីបុណ្យចូលឆ្នាំថ្មី") == ([], False)
    assert R.query_time("Khmer New Year allowance") == ([], False)
    assert R.query_time("Sub-decree No. 2019") == ([], False)
    assert R.query_time("decision 2019/05") == ([], False)


def _meta(rows, monkeypatch):
    ids = [r[0] for r in rows]
    monkeypatch.setattr(R, "_src_pos", lambda strategy="structure": {s: i for i, s in enumerate(ids)})
    return SimpleNamespace(year=np.array([r[1] for r in rows]), title_year=np.array([0] * len(rows)),
                           status=np.array([r[2] for r in rows], dtype=object), title=np.array([r[3] for r in rows], dtype=object))


def test_family_member_from_the_asked_year_moves_up(monkeypatch):
    rows = [("a", 2017, "in_force", "ប្រកាសស្តីពីការកំណត់ប្រាក់ឈ្នួលអប្បបរមា ឆ្នាំ២០១៨"),
            ("b", 2022, "in_force", "Press briefing on the economy"),
            ("c", 2025, "unknown", "ប្រកាសស្តីពីការកំណត់ប្រាក់ឈ្នួលអប្បបរមា ឆ្នាំ២០២៦")]
    meta = _meta(rows, monkeypatch)
    assert R._time_order(["a", "b", "c"], meta, [2026], False)[0] == "c"
    assert R._time_order(["a", "b", "c"], meta, [], True)[0] == "c"   # current: newest version first
    assert R._time_order(["a", "b", "c"], meta, [], False) == ["a", "b", "c"]  # no time in the query: unchanged
