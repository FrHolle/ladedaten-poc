"""Small, source-independent data model (close to OCPI 3.0, but flattened).

Location -> EVSE (one charge point) -> Connector. An EVSE may carry an ad-hoc tariff.
Every Location remembers which source it came from, so licence and attribution can be shown.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

# Status values that mean "we actually know the live state".
LIVE_STATUSES = {"AVAILABLE", "CHARGING", "BLOCKED", "RESERVED", "OUTOFORDER", "INOPERATIVE"}


@dataclass(frozen=True)
class Source:
    uid: str
    name: str
    licence: str | None  # e.g. "cc-by/4.0", "cc-zero"; None = not stated
    contributor: str | None
    url: str | None
    has_realtime: bool
    # When the source last delivered live data. The per-EVSE "status_last_updated" only says
    # when the status last *changed*, so freshness must be judged per source.
    realtime_updated: datetime | None = None


@dataclass(frozen=True)
class Connector:
    standard: str  # e.g. IEC_62196_T2, IEC_62196_T2_COMBO (CCS), CHADEMO, DOMESTIC_F
    power_type: str  # AC_1_PHASE, AC_3_PHASE, DC
    max_kw: float | None


@dataclass(frozen=True)
class Tariff:
    """Ad-hoc price, always stored gross (incl. VAT) in EUR."""

    tariff_id: str
    energy_per_kwh: float | None
    # Time/blocking fee as delivered. OCPI defines TIME per hour, but the values seen so far
    # (e.g. EnBW ~0.24) only make sense per minute. Unit is an OPEN QUESTION -> see docs.
    time_price_raw: float | None
    time_from_min: float | None  # time fee starts after X minutes (None = from start)
    flat: float | None  # session/start fee


@dataclass
class Evse:
    uid: str
    evse_id: str | None  # eMI3 id like DE*TSL*E0P169N, if known
    status: str  # AVAILABLE, CHARGING, ..., STATIC (= no live data), UNKNOWN
    status_updated: datetime | None
    connectors: list[Connector] = field(default_factory=list)
    tariff: Tariff | None = None

    @property
    def max_kw(self) -> float | None:
        values = [c.max_kw for c in self.connectors if c.max_kw is not None]
        return max(values) if values else None

    @property
    def is_dc(self) -> bool:
        return any(c.power_type == "DC" for c in self.connectors)

    @property
    def has_live_status(self) -> bool:
        return self.status in LIVE_STATUSES


@dataclass
class Location:
    uid: str
    source_uid: str
    name: str | None
    address: str | None
    postal_code: str | None
    city: str | None
    lat: float
    lon: float
    operator: str | None
    evses: list[Evse] = field(default_factory=list)
    # Set by dedup.mark_duplicates: this (register) entry describes the same site as another one.
    duplicate_of: str | None = None
    duplicate_score: float | None = None


STALE = "STALE"  # had a live status, but the source has not delivered for too long


def mark_stale(
    locations: list[Location],
    sources: dict[str, Source],
    now: datetime,
    max_age_minutes: float = 30,
) -> int:
    """Replace live statuses of sources that stopped delivering by STALE. Returns count.

    Showing "occupied" from a feed that froze hours ago is worse than showing "unknown".
    """
    changed = 0
    for loc in locations:
        src = sources.get(loc.source_uid)
        updated = src.realtime_updated if src else None
        fresh = updated is not None and (now - updated).total_seconds() <= max_age_minutes * 60
        if fresh:
            continue
        for evse in loc.evses:
            if evse.has_live_status:
                evse.status = STALE
                changed += 1
    return changed
