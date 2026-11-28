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

Along the way it hides stale live data (source silent > 30 min) and BNetzA register entries that
duplicate an operator feed.

## First results (Stuttgart, 30 km radius, 2026-11-29)

| | |
|---|---|
| Locations / charge points shown | 3,122 / 11,406 (174 duplicates hidden) |
| with live status (fresh) | 56.3 % |
| with ad-hoc price | 56.0 % |
| DC charge points with price | 59.2 % |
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

## How to verify

```bash
./check.sh        # formatting, lint and all tests in one go
```

The project is kept small on purpose so it can be reviewed in one sitting:

| File | What it does |
|---|---|
| `src/ladedaten/model.py` | data model + `mark_stale` (freshness rule) |
| `src/ladedaten/mobidata.py` | download and parse the OCPDB API |
| `src/ladedaten/dedup.py` | duplicate detection (register vs operator feed) |
| `src/ladedaten/stats.py` | report and radius search |
| `src/ladedaten/cli.py` | command line |
| `tests/` | tests against real API excerpts (`tests/fixtures/`), each rule with an example |

Every rule (VAT, freshness, duplicates) has a test with a real example and the reason written next
to it. No network access is needed for the tests.

## Data licences

See [DATA_SOURCES.md](DATA_SOURCES.md). The code is GPL; the data keeps its own licences.
