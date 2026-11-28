"""Tests against a small fixture cut from real MobiData BW (OCPDB) responses.

Fixture content (tests/fixtures/mobidata_sample.json):
  * a BNetzA location in Lünen (2 AC points, no live status, no price)
  * a Tesla Supercharger (2 DC points, live status; one set to CHARGING for the test)
  * an EnBW DC point (real EVSE + real ad-hoc tariff; location wrapper is synthetic)
"""

import json
from pathlib import Path

import pytest

from ladedaten import mobidata
from ladedaten.stats import nearby, report

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "mobidata_sample.json").read_text(encoding="utf-8")
)


@pytest.fixture
def model():
    index = mobidata.build_evse_tariff_index(FIXTURE["tariffs"], FIXTURE["tariff_associations"])
    locations = [mobidata.parse_location(raw, index) for raw in FIXTURE["locations"]]
    sources = {s.uid: s for s in map(mobidata.parse_source, FIXTURE["sources"])}
    return {loc.source_uid: loc for loc in locations}, sources


def test_tariff_is_converted_to_gross_price():
    tariff = mobidata.parse_tariff(FIXTURE["tariffs"][0])
    # 0.66386555 € net + 19 % VAT = 0.79 €/kWh
    assert tariff.energy_per_kwh == pytest.approx(0.79, abs=0.001)
    assert tariff.time_price_raw == pytest.approx(0.24, abs=0.001)
    assert tariff.time_from_min == 30


def test_bnetza_location_has_no_live_data(model):
    locs, _ = model
    loc = locs["bnetza_api"]
    assert loc.city == "Lünen"
    assert len(loc.evses) == 2
    assert all(e.status == "STATIC" and not e.has_live_status for e in loc.evses)
    assert all(e.tariff is None for e in loc.evses)
    assert loc.evses[0].max_kw == 11.0
    assert not loc.evses[0].is_dc


def test_tesla_location_has_live_status(model):
    locs, _ = model
    loc = locs["datex2_tesla"]
    assert [e.status for e in loc.evses] == ["AVAILABLE", "CHARGING"]
    assert all(e.has_live_status and e.is_dc for e in loc.evses)
    assert loc.evses[0].max_kw == 250.0
    assert loc.evses[0].evse_id.startswith("DE*TSL*")


def test_enbw_evse_gets_tariff_via_association(model):
    locs, _ = model
    evse = locs["datex2_enbw"].evses[0]
    assert evse.tariff is not None
    assert evse.tariff.energy_per_kwh == pytest.approx(0.79, abs=0.001)
    assert evse.max_kw == 300.0


def test_sources_carry_licence(model):
    _, sources = model
    assert sources["bnetza_api"].licence == "cc-by/4.0"
    assert sources["datex2_tesla"].licence == "cc-zero"
    assert sources["datex2_eulektro"].licence is None  # must be shown as "not stated"


def test_report_counts(model):
    locs, sources = model
    text = report(list(locs.values()), sources)
    assert "| Standorte in der App | 3 |" in text
    assert "| Ladepunkte (EVSE) | 5 |" in text
    assert "| mit Live-Status | 3 (60.0 %) |" in text
    assert "| mit Ad-hoc-Preis | 1 (20.0 %) |" in text


def test_nearby_filters_by_distance_and_dc(model):
    locs, _ = model
    stuttgart = (48.7758, 9.1829)
    hits = nearby(list(locs.values()), *stuttgart, radius_km=150, dc_only=True)
    assert [loc.source_uid for _, loc in hits] == ["datex2_enbw", "datex2_tesla"]
    assert nearby(list(locs.values()), *stuttgart, radius_km=1, min_kw=400) == []


def test_stale_source_status_becomes_stale(model):
    from datetime import timedelta

    from ladedaten.model import STALE, mark_stale

    locs, sources = model
    tesla_updated = sources["datex2_tesla"].realtime_updated
    assert tesla_updated is not None

    # 10 minutes after Tesla's last delivery: Tesla is fresh; sources that delivered
    # earlier than 30 min before are stale (the BNetzA location has no live status anyway).
    now = tesla_updated + timedelta(minutes=10)
    mark_stale(list(locs.values()), sources, now)
    assert [e.status for e in locs["datex2_tesla"].evses] == ["AVAILABLE", "CHARGING"]

    # 2 hours later: the frozen feed must no longer claim AVAILABLE/CHARGING
    changed = mark_stale(list(locs.values()), sources, tesla_updated + timedelta(hours=2))
    assert changed >= 2
    assert all(e.status == STALE for e in locs["datex2_tesla"].evses)
    assert not any(e.has_live_status for e in locs["datex2_tesla"].evses)
