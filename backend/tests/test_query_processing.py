"""Query processing (task 3.3): language detection and exact-reference detection on Khmer, English and mixed queries.
No database needed. Run from Project/backend: ../.venv/bin/python -m pytest
"""
import pytest

from govkh.retrieval import _parse_refs, references
from govkh.text import query_language

REFS = [
    # (query, expected references in display form)
    ("អនុក្រឹត្យលេខ ១៨៧ អនក្រ.បក", ["187 អនក្របក"]),
    ("ប្រកាសលេខ ៦៣៧៥ ប្រក", ["6375"]),
    ("Prakas No. 6375", ["6375"]),
    ("Sub-decree 205 on ordinary passports for workers and students", ["205"]),
    ("Sub-Decree No. 131 on the maximum licence fee", ["131"]),
    ("អនុក្រឹត្យលេខ ១០៩ ស្តីពីការរៀបចំ និងការប្រព្រឹត្តទៅនៃក្រសួងមហាផ្ទៃ", ["109"]),
    ("ច្បាប់ស្តីពីសារពើពន្ធ នស/រកម/0523/004", ["នស/រកម/0523/004"]),
    ("Prakas No. 389/19 on minimum wage", ["389/19"]),
    ("សេចក្ដីសម្រេច លេខ៥៨ ស្តីពីការកែសម្រួលតម្លៃសេវាប្រៃសណីយ៍", ["58"]),
    ("187 អនក្រ.បក", ["187 អនក្របក"]),
    ("how to renew ID card 2024", []),
    ("value added tax", []),
    ("ពន្ធលើតម្លៃបន្ថែម", []),
    ("public holidays in 2026", []),
]


@pytest.mark.parametrize("query,expected", REFS)
def test_references(query, expected):
    assert references(query) == expected


@pytest.mark.parametrize("query,subtype", [
    ("Sub-decree 205 on passports", "sub_decree"),
    ("អនុក្រឹត្យលេខ ១០៩", "sub_decree"),
    ("Prakas No. 6375", "prakas"),
    ("សេចក្ដីសម្រេច លេខ៥៨", "decision"),
    ("សេចក្តីសម្រេច លេខ៥៨", "decision"),  # ត spelling of សេចក្ដី
])
def test_instrument_word_sets_subtype(query, subtype):
    assert [r.subtype for r in _parse_refs(query)] == [subtype]


@pytest.mark.parametrize("query,lang", [
    ("អត្តសញ្ញាណប័ណ្ណសញ្ជាតិខ្មែរ", "km"),
    ("How do I apply for a Khmer national identity card?", "en"),
    ("value added tax", "en"),
    ("ពន្ធលើតម្លៃបន្ថែម", "km"),
])
def test_query_language(query, lang):
    assert query_language(query) == lang


def test_khmer_digits_are_normalised():
    assert references("លេខ ១២៣ អនក្រ.បក") == references("លេខ 123 អនក្រ.បក") == ["123 អនក្របក"]
