# ladedaten – proof of concept

**Goal:** show that there is an open, free data source for EV charging stations in Germany,
including **live availability** and **ad-hoc prices**, good enough for the
[tankste!](https://github.com/tankste/app) app (see [tankste/app#106](https://github.com/tankste/app/issues/106)).

This is a standalone proof of concept, **not** part of tankste!. It is written with AI assistance
(Claude Code), kept small, and covered by tests. Licence: GPL-3.0-or-later (same as tankste!), so any
part can be reused there.

## What it does

1. **fetch:** downloads charging data from the public MobiData BW "OCPDB" API (no account needed),
   which already bundles the BNetzA register and many AFIR feeds from the Mobilithek
2. **stats:** reports coverage: how many charge points, how many have live status and an ad-hoc price,
   per source and licence
3. **nearby:** lists charge points around a position, the way an app would show them

## First results (Stuttgart, 30 km radius, 2026-11-29)

| | |
|---|---|
| Locations / charge points | 3,296 / 11,790 |
| with live status (fresh) | 54.5 % |
| with ad-hoc price | 54.1 % |
| DC charge points with price | 58.8 % |
| Median ad-hoc price AC / DC | 0.49 / 0.79 €/kWh (gross) |

Findings so far: [docs/findings.md](docs/findings.md)

## Usage

Requires Python ≥ 3.12.

```bash
python3 -m venv .venv            # on Ubuntu: needs `sudo apt install python3.12-venv`
.venv/bin/pip install -e ".[dev]"
.venv/bin/ladedaten fetch --lat 48.7758 --lon 9.1829 --radius-km 30   # ~1 min
.venv/bin/ladedaten stats
.venv/bin/ladedaten nearby --lat 48.7758 --lon 9.1829 --radius-km 5 --dc
```

`ladedaten fetch --all` downloads all of Germany (~110 requests, ~20 min, ~200 MB).
Please be gentle with the free API.

## Development

```bash
.venv/bin/ruff format . && .venv/bin/ruff check . && .venv/bin/pytest
```

Tests run against a small fixture cut from real API responses (`tests/fixtures/`).

## Data licences

See [DATA_SOURCES.md](DATA_SOURCES.md). The code is GPL; the data keeps its own licences.
