"""Acronym matching, year codes and range stats, found by building a real talk with the deck skill."""

import pytest

from prepdeck import cli


@pytest.mark.parametrize("word", ["GLP-1", "GLP-1s", "COVID-19", "OEE", "MTBFs"])
def test_acronyms_found_whole(word):
    assert cli.is_acronym(word)
    assert [m.group(0) for m in cli.ACRONYM_RE.finditer(f"the {word} line")] == [word]


@pytest.mark.parametrize("word", ["FY2026", "FY26", "CY2025", "MY2027", "FY2026s"])
def test_year_codes_are_not_acronyms(word):
    assert not cli.is_acronym(word)


DECK_SLIDE = """+++
layout = "stats"
title = "GLP-1 drugs arrived before FY2026"

[[stat]]
low = {low}
value = 4
suffix = "M"
caption = "Barrels a year, GLP-1 era."
+++
Two to four million barrels.
"""


def make_deck(tmp_path, low):
    assert cli.main(["--root", str(tmp_path), "new", "gap-talk", "--deck"]) == 0
    deck = tmp_path / "decks" / "gap-talk"
    for f in (deck / "slides").glob("*.md"):
        if not f.name.startswith(("01-", "11-")):
            f.unlink()
    (deck / "slides" / "02-range.md").write_text(DECK_SLIDE.format(low=low))
    with (deck / "glossary.toml").open("a") as g:
        g.write('\n[[term]]\nterm = "GLP-1"\nfull = "Glucagon-like peptide-1 receptor agonist"\n')
    return deck


def test_deck_range_stat_and_hyphenated_term(tmp_path, capsys):
    make_deck(tmp_path, 2)
    assert cli.main(["--root", str(tmp_path), "check", "gap-talk"]) == 0
    out = capsys.readouterr().out
    assert "DCK-C10" not in out and "FY2026" not in out and "0 warning(s)" in out
    assert cli.main(["--root", str(tmp_path), "build", "gap-talk"]) == 0
    page = (tmp_path / "dist" / "gap-talk" / "index.html").read_text()
    assert 'data-count="2" data-dec="0"' in page and 'data-count="4" data-dec="0"' in page
    assert ">2M</span> to <span" in page
    assert 'data-term="GLP-1"' in page


def test_deck_range_stat_low_must_be_below_value(tmp_path, capsys):
    make_deck(tmp_path, 5)
    assert cli.main(["--root", str(tmp_path), "check", "gap-talk"]) != 0
    assert "`low` below `value`" in capsys.readouterr().out
