"""Mojibake repair (text.fix_mojibake). Run from Project/backend: ../.venv/bin/python -m pytest"""
from govkh.text import fix_mojibake


def test_khmer_read_as_ptcp154_is_repaired():
    assert fix_mojibake("бһ‘бҹҶбһ–бҹҗбһҡбһҠбһҫбһҳ") == "ទំព័រដើម"


def test_lost_no_break_space_byte_is_restored():
    # "ហ" is E1 9E A0; the A0 byte was saved as a plain space
    assert fix_mojibake("бһҷбһ“бҹ’бһҸбһ бҹ„бҹҮ") == "យន្តហោះ"


def test_real_punctuation_and_other_scripts_are_kept():
    assert fix_mojibake("бһ‘бҹҶ – бһ–бҹҗбһҡ") == "ទំ – ព័រ"
    assert fix_mojibake("Привет мир") == "Привет мир"
    assert fix_mojibake("Prakas No. 511 – road") == "Prakas No. 511 – road"
