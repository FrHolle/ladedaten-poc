"""Key figures that answer: is this data good enough for tankste!?"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from statistics import median

from .model import Location, Source

HPC_KW = 150  # "high power charging"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    )
    return 2 * r * math.asin(math.sqrt(a))


def _pct(part: int, total: int) -> str:
    return f"{100 * part / total:.1f} %" if total else "–"


def report(locations: list[Location], sources: dict[str, Source]) -> str:
    """Return a Markdown report. Percentages count only what the app would show (no duplicates)."""
    shown = [loc for loc in locations if not loc.duplicate_of]
    evses = [e for loc in shown for e in loc.evses]
    dc = [e for e in evses if e.is_dc]
    hpc = [e for e in evses if (e.max_kw or 0) >= HPC_KW]
    live = [e for e in evses if e.has_live_status]
    priced = [e for e in evses if e.tariff and e.tariff.energy_per_kwh is not None]

    lines = [
        "# Ladedaten – Auswertung",
        "",
        "| Kennzahl | Wert |",
        "|---|---|",
        f"| Standorte (gesamt) | {len(locations):,} |",
        f"| davon Register-Duplikate, ausgeblendet | {len(locations) - len(shown):,} |",
        f"| Standorte in der App | {len(shown):,} |",
        f"| Ladepunkte (EVSE) | {len(evses):,} |",
        f"| davon DC | {len(dc):,} ({_pct(len(dc), len(evses))}) |",
        f"| davon ≥ {HPC_KW} kW | {len(hpc):,} ({_pct(len(hpc), len(evses))}) |",
        f"| mit Live-Status | {len(live):,} ({_pct(len(live), len(evses))}) |",
        f"| mit Ad-hoc-Preis | {len(priced):,} ({_pct(len(priced), len(evses))}) |",
        f"| DC mit Live-Status | {_pct(sum(e.has_live_status for e in dc), len(dc))} |",
        f"| DC mit Ad-hoc-Preis | {_pct(sum(e in priced for e in dc), len(dc))} |",
        "",
    ]

    prices_ac = [e.tariff.energy_per_kwh for e in priced if not e.is_dc]
    prices_dc = [e.tariff.energy_per_kwh for e in priced if e.is_dc]
    if prices_ac or prices_dc:
        lines += [
            "## Ad-hoc-Preise (brutto, €/kWh)",
            "",
            "| | Anzahl | Min | Median | Max |",
            "|---|---|---|---|---|",
        ]
        for label, values in (("AC", prices_ac), ("DC", prices_dc)):
            if values:
                lines.append(
                    f"| {label} | {len(values):,} | {min(values):.2f} | {median(values):.2f} "
                    f"| {max(values):.2f} |"
                )
        lines.append("")

    per_source: dict[str, list[Location]] = defaultdict(list)
    for loc in locations:
        per_source[loc.source_uid].append(loc)
    lines += [
        "## Nach Quelle",
        "",
        "| Quelle | Lizenz | Standorte | Ladepunkte | Live-Status | Preis |",
        "|---|---|---|---|---|---|",
    ]
    for uid, locs in sorted(per_source.items(), key=lambda kv: -len(kv[1])):
        src_evses = [e for loc in locs for e in loc.evses]
        src = sources.get(uid)
        licence = (src.licence if src else None) or "**nicht angegeben**"
        lines.append(
            f"| {src.name if src else uid} | {licence} "
            f"| {len(locs):,} | {len(src_evses):,} "
            f"| {_pct(sum(e.has_live_status for e in src_evses), len(src_evses))} "
            f"| {_pct(sum(e.tariff is not None for e in src_evses), len(src_evses))} |"
        )
    lines.append("")

    statuses = Counter(e.status for e in evses)
    lines += ["## Status-Werte", "", "| Status | Anzahl |", "|---|---|"]
    lines += [f"| {s} | {n:,} |" for s, n in statuses.most_common()]
    lines.append("")
    return "\n".join(lines)


def nearby(
    locations: list[Location],
    lat: float,
    lon: float,
    radius_km: float,
    min_kw: float = 0,
    dc_only: bool = False,
    include_duplicates: bool = False,
) -> list[tuple[float, Location]]:
    result = []
    for loc in locations:
        if loc.duplicate_of and not include_duplicates:
            continue
        dist = haversine_km(lat, lon, loc.lat, loc.lon)
        if dist > radius_km:
            continue
        evses = [e for e in loc.evses if (e.max_kw or 0) >= min_kw and (e.is_dc or not dc_only)]
        if evses:
            result.append((dist, loc))
    return sorted(result, key=lambda t: t[0])
