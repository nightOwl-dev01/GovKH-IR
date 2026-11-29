"""RAG helpers (rag.py) without the database or the language model. Run from Project/backend: ../.venv/bin/python -m pytest"""
from datetime import date
from types import SimpleNamespace

from govkh import rag


def test_garbled_legacy_font_text_is_detected():
    assert rag.is_garbled("iBu3t($nnYMtunlmnis By HErumMQngLNumw'mmStUnQI uno An6igRQlmisLR :nfnfmonnqalmG3ig " * 5)
    assert rag.is_garbled("lixitRbkasBn§kat;Tuk Return for Withholding Tax ¬maRta25fμI maRta26fμI nigmaRta31fμI énc,ab;sþIBIsareBIBn§ " * 3)
    # English with names and acronyms is not noise
    assert not rag.is_garbled("Samdech Techo Hun Sen presides over the closing ceremony of the ACMECS and CLMV Summit "
                              "in Phnom Penh with leaders from Lao PDR, Thailand, Myanmar and Viet Nam " * 2)
    assert not rag.is_garbled("ប្រកាសស្តីពីបែបបទ និងនីតិវិធីនៃការស្នើសុំអត្តសញ្ញាណប័ណ្ណសញ្ជាតិខ្មែរ")
    assert not rag.is_garbled("Article 2: This law governs the possession and use of weapons in the Kingdom of Cambodia")


def test_window_centres_on_the_child_chunk():
    parent = "a" * 1000 + "CHILD TEXT HERE" + "b" * 1000
    w = rag._window(parent, "CHILD TEXT HERE", 200)
    assert len(w) == 200 and "CHILD TEXT HERE" in w
    assert rag._window("short", "x", 200) == "short"


def test_refusal_detection():
    assert rag._is_refusal("Not found in the official sources.")
    assert rag._is_refusal("'រកមិនឃើញក្នុងប្រភពផ្លូវការទេ។'")
    assert not rag._is_refusal("The deadline is 31 October 2025 [2]. It was not found in the official sources before.")


def test_answer_parses_citations_and_warns_on_repealed(monkeypatch):
    ctx = [rag.Citation(n=i, source_id=f"s{i}", chunk_id=i, title=f"Doc {i}", doc_number="", issue_date=date(2020, 1, 1),
                        status=st, institution="GDT", url="") for i, st in [(1, "in_force"), (2, "repealed"), (3, "unknown")]]
    monkeypatch.setattr(rag, "build_context", lambda *a, **k: (ctx, ["[1] a", "[2] b", "[3] c"], 5.0))
    monkeypatch.setattr(rag, "_generate", lambda *a, **k: ("Pay by 31 March [2]. Use form PT01 [1][2].",
                                                           SimpleNamespace(prompt_tokens=10, completion_tokens=5), 7.0))
    a = rag.answer("When is the deadline?", model="m")
    assert [c.n for c in a.citations] == [2, 1]
    assert not a.refused and len(a.warnings) == 1 and "repealed" in a.warnings[0]


def test_answer_flags_uncited_text(monkeypatch):
    ctx = [rag.Citation(n=1, source_id="s1", chunk_id=1, title="Doc", doc_number="", issue_date=None, status="unknown",
                        institution="", url="")]
    monkeypatch.setattr(rag, "build_context", lambda *a, **k: (ctx, ["[1] a"], 1.0))
    monkeypatch.setattr(rag, "_generate", lambda *a, **k: ("It costs 5,000 riel.", None, 1.0))
    a = rag.answer("តម្លៃប៉ុន្មាន?", model="m")
    assert a.language == "km" and not a.citations and a.warnings
