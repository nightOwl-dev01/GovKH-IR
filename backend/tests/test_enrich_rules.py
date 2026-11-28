"""Metadata rules (tasks 1.7, 2.6, 2.7): instrument identity, citation year, own-number extraction.
Cases are taken from documents in the corpus. No database needed. Run from Project/backend: ../.venv/bin/python -m pytest
"""
from datetime import date

import pytest

from govkh.enrich import _cited_in_title, _cited_year, ident_key, number_fits, title_number
from govkh.text import normalize


def test_number_restarts_every_year_so_year_is_part_of_the_key():
    # Sub-decree 189 exists in 2009, 2016 and 2023: three different instruments
    keys = {ident_key("189 អនក្រ.បក", date(y, 1, 1)) for y in (2009, 2016, 2023)}
    assert len(keys) == 3


def test_royal_kram_number_carries_its_year():
    assert ident_key("នស/រកម/1215/015", None) == ident_key("នស/រកម/1215/015", date(2015, 12, 17)) != ""


def test_number_without_year_cannot_identify_an_instrument():
    assert ident_key("189 អនក្រ.បក", None) == ""


@pytest.mark.parametrize("text, year", [
    # Prakas 6375's preamble cites the 2007 ID-card sub-decree, not another "Sub-decree 60"
    ("- បានឃើញ អនុក្រឹត្យលេខ 60 អនក្រ.បក ចុះថ្ងៃទី 12 ខែ មិថុនា ឆ្នាំ 2007 ស្តីពីអត្តសញ្ញាណប័ណ្ណ", 2007),
    ("Sub-Decree 65 ANKr.BK dated on 08 April 2021 on Implementing", 2021),
    # the next citation's year must not be taken
    ("អនុក្រឹត្យលេខ 60 អនក្រ.បក - បានឃើញ អនុក្រឹត្យលេខ 132 អនក្រ.បក ចុះថ្ងៃទី 2 ឆ្នាំ 2011", None),
])
def test_cited_year_comes_from_the_citation_itself(text, year):
    text = normalize(text)
    end = text.index("អនក្រ.បក") + len("អនក្រ.បក") if "អនក្រ.បក" in text else text.index("ANKr.BK") + 7
    assert _cited_year(text, end) == year


@pytest.mark.parametrize("title, expected", [
    ("អនុក្រឹត្យលេខ ១៨៧ អនក្រ.បក ស្តីពីការបង្កើតតំបន់", "187"),
    # the number after "ស្តីពី" is the amended instrument's, not this document's
    ("អនុក្រឹត្យស្តីពីការកែសម្រួលមាត្រា៨ នៃអនុក្រឹត្យលេខ ១២៨ អនក្រ.បក", ""),
    ("ប្រកាស ស្ដីពីការអនុវត្តអនុក្រឹត្យលេខ ៤០ អនក្រ.បក", ""),
])
def test_title_number_ignores_numbers_after_the_subject(title, expected):
    assert title_number(title).split(" ")[0] == expected


def test_catalogue_number_copied_from_the_cited_title_is_detected():
    title = "អនុក្រឹត្យ ស្តីពី ការកែសម្រួលមាត្រា៤៦ មាត្រា៤៨ មាត្រា៤៩ និងមាត្រា៥៣ នៃអនុក្រឹត្យលេខ១០៩ អនក្រ.បក"
    assert _cited_in_title("109 អនក្រ.បក", title)
    assert not _cited_in_title("187 អនក្រ.បក", "អនុក្រឹត្យលេខ ១៨៧ អនក្រ.បក ស្តីពីការបង្កើតតំបន់")


@pytest.mark.parametrize("num, subtype, ok", [
    ("នស/រកម/0523/004", "law", True),
    ("នស/រកម/0618/012", "prakas", False),      # a law's Royal Kram number on a prakas: cited in its preamble
    ("នស/រកត/0918/925", "sub_decree", False),  # a royal decree's number on a sub-decree
    ("187 អនក្រ.បក", "sub_decree", True),
    ("6375 ប្រ.ក", "prakas", True),
])
def test_number_type_must_fit_document_type(num, subtype, ok):
    assert number_fits(num, subtype) is ok
