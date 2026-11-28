"""Duplicate detection, tested with real pairs from the Stuttgart region (2026-11-29).

Each case in tests/fixtures/dedup_pairs.json is one BNetzA register entry plus the best-matching
operator-feed entry within 250 m. The expected result is written next to each case below.
"""

import json
from pathlib import Path

import pytest

from ladedaten import mobidata
from ladedaten.dedup import (
    mark_duplicates,
    normalize_address,
    normalize_operator,
    operator_similarity,
    trigram_similarity,
)

CASES = {
    c["case"]: c
    for c in json.loads(
        (Path(__file__).parent / "fixtures" / "dedup_pairs.json").read_text(encoding="utf-8")
    )
}

# case -> (should the register entry be hidden?, why)
EXPECTED = {
    "Bahnhofstr. 19": (True, "same operator, 'Str.' vs 'Straße', same number of points"),
    "Kirchheimer Str. 142": (True, "'Wirelane Public 1 GmbH' vs 'Wirelane GmbH'"),
    "Bolzstraße 5": (True, "'E.ON Drive Germany GmbH' vs 'E.ON Drive', 'Bolzstr.' vs 'Bolzstraße'"),
    "Greutlachweg 10": (False, "same operator, but a different street (score 0.36 < 0.45)"),
    "Heilbronner Str. 41": (
        False,
        "register has 24 points, feed only 1: never hide the bigger one",
    ),
}


@pytest.mark.parametrize("case", sorted(EXPECTED))
def test_real_pairs(case):
    pair = CASES[case]
    register = mobidata.parse_location(pair["register"])
    feed = mobidata.parse_location(pair["operator_feed"])
    mark_duplicates([register, feed])
    should_hide, why = EXPECTED[case]
    assert (register.duplicate_of == feed.uid) is should_hide, why
    assert feed.duplicate_of is None  # operator feeds are never hidden


def test_trigram_similarity_matches_ngram_library_examples():
    # documented examples of the `ngram` package that OCPDB uses
    assert trigram_similarity("spa", "spam") == pytest.approx(0.375)
    assert trigram_similarity("ham", "bam") == pytest.approx(0.25)
    assert trigram_similarity("abc", "xyz") == 0.0


def test_normalization():
    assert normalize_address("Bolzstr. 5") == normalize_address("Bolzstraße 5")
    assert normalize_address("Plieninger Strasse 100") == "plieninger straße 100"
    assert normalize_operator("EnBW mobility+ AG und Co.KG") == "enbw mobility"
    assert normalize_operator("E.ON Drive Germany GmbH") == "eon drive"
    assert operator_similarity("ENBW", "EnBW mobility+ AG und Co.KG") == 1.0
    assert operator_similarity("Tesla, Inc.", "deer GmbH") < 0.2


def test_far_away_sites_are_never_matched():
    pair = CASES["Bahnhofstr. 19"]
    register = mobidata.parse_location(pair["register"])
    feed = mobidata.parse_location(pair["operator_feed"])
    feed.lat += 0.01  # ~1.1 km north
    assert mark_duplicates([register, feed]) == 0
