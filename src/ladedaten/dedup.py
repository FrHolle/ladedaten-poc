"""Find BNetzA register entries that describe the same site as an operator (AFIR) feed.

The BNetzA register has no EVSE IDs, so the same site often appears twice: once from the register
(no status, no price) and once from the operator (live status, price). We mark the register entry
as duplicate of the operator entry and hide it in the app.

The scoring follows the documented OCPDB matching strategy
(https://github.com/binary-butterfly/ocpdb/blob/main/docs/matching.md), re-implemented here:

    factor = sqrt(f_distance) * sqrt(f_address) * f_operator * f_evse_count
    f_distance   = exp(-(distance_m / 100)^2)
    f_address    = trigram similarity of the normalized addresses
    f_operator   = trigram similarity of operator names (1 if one side has none)
    f_evse_count = 1 - 0.4 * diff / (diff + 1)

Candidates: operator locations within +/- 250 m. Best candidate wins if factor >= THRESHOLD
and the operator entry has at least half as many charge points (never hide a big register site
behind a small one).

Additions compared to OCPDB (found necessary on real data): addresses are normalized
("Str." = "Straße" = "Strasse"), operator names without legal forms, and a name that starts with
the other one counts as equal ("ENBW" vs "EnBW mobility+ AG und Co.KG").
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

from .model import Location
from .stats import haversine_km

STATIC_SOURCES = frozenset({"bnetza_api"})
SEARCH_RADIUS_M = 250
# OCPDB uses 0.25. On real data (Stuttgart) 0.25-0.4 still confused different streets of the same
# operator, so we are more careful: better show a site twice than hide a real one.
THRESHOLD = 0.45
_CELL_DEG = 0.005  # grid cell ~550 m (lat) x ~370 m (lon in Germany) for the candidate search


def trigram_similarity(a: str | None, b: str | None) -> float:
    """Similarity like `ngram.NGram.compare` (N=3, padded with '$'): shared / (all - shared)."""
    if a is None or b is None:
        return 1.0 if a == b else 0.0

    def grams(s: str) -> Counter:
        padded = f"$${s}$$"
        return Counter(padded[i : i + 3] for i in range(len(padded) - 2))

    ga, gb = grams(a), grams(b)
    same = sum((ga & gb).values())
    if same == 0:
        return 0.0
    return same / (sum(ga.values()) + sum(gb.values()) - same)


_LEGAL_FORMS = {
    "gmbh", "mbh", "ag", "se", "kg", "co", "ohg", "ug", "e", "k", "v", "ev", "bv", "inc",
    "ltd", "und", "public", "1", "germany", "deutschland",
}  # fmt: skip


def normalize_address(address: str | None) -> str:
    """'Bolzstr. 5' and 'Bolzstraße 5' and 'Bolzstrasse 5' -> 'bolzstraße 5'."""
    a = (address or "").lower().strip()
    a = re.sub(r"str\.|strasse\b", "straße", a)
    return re.sub(r"\s+", " ", a)


def normalize_operator(name: str | None) -> str:
    """'EnBW mobility+ AG und Co.KG' -> 'enbw mobility'; 'E.ON Drive GmbH' -> 'eon drive'."""
    n = (name or "").lower().replace("e.on", "eon")
    tokens = re.split(r"[^a-z0-9äöüß]+", n)
    return " ".join(t for t in tokens if t and t not in _LEGAL_FORMS)


def operator_similarity(a: str | None, b: str | None) -> float:
    """1.0 if one normalized name starts with the other (ENBW vs EnBW mobility+), else trigrams."""
    na, nb = normalize_operator(a), normalize_operator(b)
    if not na or not nb:
        return 1.0
    if na.startswith(nb) or nb.startswith(na):
        return 1.0
    return trigram_similarity(na, nb)


def pair_score(static: Location, dynamic: Location) -> float:
    distance_m = haversine_km(static.lat, static.lon, dynamic.lat, dynamic.lon) * 1000
    f_distance = math.exp(-((distance_m / 100) ** 2))
    f_address = trigram_similarity(
        normalize_address(static.address), normalize_address(dynamic.address)
    )
    f_operator = operator_similarity(static.operator, dynamic.operator)
    diff = abs(len(static.evses) - len(dynamic.evses))
    f_evse = 1 - 0.4 * diff / (diff + 1)
    return math.sqrt(f_distance) * math.sqrt(f_address) * f_operator * f_evse


def _cell(lat: float, lon: float) -> tuple[int, int]:
    return int(lat // _CELL_DEG), int(lon // _CELL_DEG)


def mark_duplicates(locations: list[Location]) -> int:
    """Set `duplicate_of` on static (BNetzA) locations that match an operator location.

    Returns the number of static locations marked as duplicate.
    """
    grid: dict[tuple[int, int], list[Location]] = defaultdict(list)
    for loc in locations:
        if loc.source_uid not in STATIC_SOURCES:
            grid[_cell(loc.lat, loc.lon)].append(loc)

    marked = 0
    for static in locations:
        if static.source_uid not in STATIC_SOURCES:
            continue
        cy, cx = _cell(static.lat, static.lon)
        best: tuple[float, Location] | None = None
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for cand in grid.get((cy + dy, cx + dx), ()):
                    dist_m = haversine_km(static.lat, static.lon, cand.lat, cand.lon) * 1000
                    if dist_m > SEARCH_RADIUS_M:
                        continue
                    score = pair_score(static, cand)
                    if best is None or score > best[0]:
                        best = (score, cand)
        if best and best[0] >= THRESHOLD and 2 * len(best[1].evses) >= len(static.evses):
            static.duplicate_of = best[1].uid
            static.duplicate_score = round(best[0], 3)
            marked += 1
    return marked
