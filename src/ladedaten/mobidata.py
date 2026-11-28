"""MobiData BW "OCPDB" (Open ChargePoint DataBase) as data source.

Public API, no registration: https://api.mobidata-bw.de/ocpdb/documentation/public.html
Despite the name it covers all of Germany: it bundles the BNetzA register and several
AFIR/DATEX II feeds from the Mobilithek (Tesla, EnBW, Eco-Movement, e-clearing.net, ...).
Data licence: DL-DE BY 2.0 for the bundle, plus each source's own licence (see /v1/sources).

Two parts:
  * fetch_*  -> download raw JSON (network)
  * parse_*  -> turn raw JSON into our model (pure functions, unit-tested with fixtures)
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from collections.abc import Iterator
from datetime import datetime

from . import __version__
from .model import Connector, Evse, Location, Source, Tariff

BASE_URL = "https://api.mobidata-bw.de/ocpdb/api/public"
USER_AGENT = f"ladedaten-poc/{__version__} (+https://github.com/tankste/app/issues/106)"
PAGE_SIZE = 1000
PAUSE_SECONDS = 1.0  # be polite to a free public service


# --------------------------------------------------------------------------- network


def _get_json(url: str, timeout: int = 120) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def fetch_paged(
    path: str, params: dict | None = None, max_items: int | None = None
) -> Iterator[dict]:
    """Yield all items of a paged OCPDB endpoint (follows `next_path`)."""
    query = {"limit": PAGE_SIZE, "sorted_by": "id", **(params or {})}
    url = f"{BASE_URL}{path}?{urllib.parse.urlencode(query)}"
    count = 0
    while url:
        page = _get_json(url)
        for item in page.get("items", []):
            yield item
            count += 1
            if max_items is not None and count >= max_items:
                return
        next_path = page.get("next_path")
        if not next_path:
            return
        url = "https://api.mobidata-bw.de" + next_path
        time.sleep(PAUSE_SECONDS)


def fetch_sources() -> list[dict]:
    # /v1/sources sorts by "uid", not "id"
    return list(fetch_paged("/v1/sources", {"sorted_by": "uid"}))


def fetch_locations(params: dict | None = None, max_items: int | None = None) -> list[dict]:
    return list(fetch_paged("/ocpi/3.0/locations", params, max_items))


def fetch_tariffs() -> list[dict]:
    return list(fetch_paged("/ocpi/3.0/tariffs"))


def fetch_tariff_associations() -> list[dict]:
    return list(fetch_paged("/ocpi/3.0/tariff-associations"))


# --------------------------------------------------------------------------- parsing


def _dt(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def parse_source(raw: dict) -> Source:
    return Source(
        uid=raw["uid"],
        name=raw.get("name") or raw["uid"],
        licence=raw.get("attribution_license"),
        contributor=raw.get("attribution_contributor"),
        url=raw.get("public_url"),
        has_realtime=raw.get("realtime_status") == "ACTIVE",
        realtime_updated=_dt(raw.get("realtime_data_updated_at")),
    )


def _gross(component: dict, tariff_tax_included: object) -> float:
    """Return price incl. VAT. OCPDB states VAT per component."""
    price = float(component["price"])
    included = component.get("tax_included", tariff_tax_included)
    if included in (True, "YES"):
        return price
    vat = sum(float(t.get("percentage", 0)) for t in component.get("taxes", []))
    return round(price * (1 + vat / 100), 4)


def parse_tariff(raw: dict) -> Tariff:
    energy = time_price = time_from = flat = None
    for element in raw.get("elements", []):
        restrictions = element.get("restrictions") or {}
        for comp in element.get("price_components", []):
            kind = comp.get("type")
            gross = _gross(comp, raw.get("tax_included"))
            if kind == "ENERGY" and energy is None:
                energy = gross
            elif kind in ("TIME", "PARKING_TIME") and time_price is None:
                time_price = gross
                if restrictions.get("min_duration"):
                    time_from = restrictions["min_duration"] / 60
            elif kind == "FLAT" and flat is None:
                flat = gross
    return Tariff(
        tariff_id=str(raw["id"]),
        energy_per_kwh=energy,
        time_price_raw=time_price,
        time_from_min=time_from,
        flat=flat,
    )


def build_evse_tariff_index(tariffs: list[dict], associations: list[dict]) -> dict[str, Tariff]:
    """Map EVSE uid -> ad-hoc tariff, using the tariff-associations endpoint."""
    by_id = {str(t["id"]): parse_tariff(t) for t in tariffs}
    index: dict[str, Tariff] = {}
    for assoc in associations:
        if assoc.get("audience") not in (None, "AD_HOC_PAYMENT"):
            continue
        tariff = by_id.get(str(assoc.get("tariff_id")))
        if tariff is None:
            continue
        for ref in assoc.get("evses", []):
            index[str(ref["evse_uid"])] = tariff
    return index


def _connector_kw(raw: dict) -> float | None:
    watts = raw.get("max_electric_power")
    if watts:
        return round(watts / 1000, 1)
    volts, amps = raw.get("max_voltage"), raw.get("max_amperage")
    if volts and amps:
        phases = 3 if raw.get("power_type") == "AC_3_PHASE" else 1
        return round(volts * amps * phases / 1000, 1)
    return None


def parse_location(raw: dict, tariff_index: dict[str, Tariff] | None = None) -> Location:
    tariff_index = tariff_index or {}
    coords = raw.get("coordinates") or {}
    evses: list[Evse] = []
    for pool in raw.get("charging_pool", []):
        for e in pool.get("evses", []):
            if e.get("presence", "PRESENT") != "PRESENT":
                continue
            uid = str(e["uid"])
            evses.append(
                Evse(
                    uid=uid,
                    evse_id=e.get("evse_id"),
                    status=e.get("status", "UNKNOWN"),
                    status_updated=_dt(e.get("status_last_updated")),
                    connectors=[
                        Connector(
                            standard=c.get("standard", "UNKNOWN"),
                            power_type=c.get("power_type", "UNKNOWN"),
                            max_kw=_connector_kw(c),
                        )
                        for c in e.get("connectors", [])
                    ],
                    tariff=tariff_index.get(uid),
                )
            )
    return Location(
        uid=str(raw["id"]),
        source_uid=raw.get("source", "unknown"),
        name=raw.get("name"),
        address=raw.get("address"),
        postal_code=raw.get("postal_code"),
        city=raw.get("city"),
        lat=float(coords["latitude"]),
        lon=float(coords["longitude"]),
        operator=(raw.get("operator") or {}).get("name"),
        evses=evses,
    )
