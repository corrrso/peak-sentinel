"""Checks that the protected sites layer covers the designations the scoping
report draws. The original layer only fetched SSSI, SAC, ancient woodland and
national park, so the Mersey Narrows SPA/Ramsar showed up as a gap on the
Wirral coast.

These read the committed pipeline output, so they need no network.
"""

from pathlib import Path

import geopandas as gpd

PROCESSED = Path(__file__).resolve().parent.parent / "data" / "processed"


def constraints():
    return gpd.read_file(PROCESSED / "env_constraints.geojson")


def designation_codes(series):
    return {
        code
        for value in series
        for code in str(value).split(",")
        if code
    }


def test_every_statutory_designation_is_in_the_combined_layer():
    designations = designation_codes(constraints()["designation"])
    assert {
        "sac",
        "spa",
        "ramsar",
        "sssi",
        "nnr",
        "lnr",
        "ancient_woodland",
        "national_park",
    } <= designations


def test_mersey_narrows_is_shown_as_spa_and_ramsar():
    """The gap reported on the Wirral coast was the missing Mersey Narrows
    SPA/Ramsar. Both designations have to be in the layer, not just the
    overlapping North Wirral Foreshore SSSI."""
    features = constraints()
    narrows = features[features["name"].str.contains("Mersey Narrows", na=False)]
    assert {"spa", "ramsar"} <= designation_codes(narrows["designation"])

    minx, miny, maxx, maxy = narrows.total_bounds
    assert minx < -3.2 and maxx > -3.02
    assert miny < 53.4 and maxy > 53.45


def test_repeated_designations_are_dissolved_into_one_polygon():
    """The Dee is SAC, SPA, Ramsar and SSSI; the Mersey estuary is SPA, Ramsar
    and SSSI. Each has to appear once, with the designations combined, or the
    fills stack and darken."""
    features = constraints()

    dee = features[features["name"] == "Dee Estuary"]
    assert len(dee) == 1
    assert {"sac", "spa", "ramsar", "sssi"} <= designation_codes(dee["designation"])

    mersey = features[features["name"] == "Mersey Estuary"]
    assert len(mersey) == 1
    assert {"spa", "ramsar", "sssi"} <= designation_codes(mersey["designation"])


def test_international_sites_use_the_fifteen_km_search_area():
    """The scoping report searches European sites to 15 km. These two are
    outside the old 5 km clip, so they guard the larger buffer."""
    names = set(constraints()["name"])
    assert "Ribble & Alt Estuaries" in names
    assert "Rostherne Mere" in names


def test_mersey_narrows_is_flagged_as_a_direct_conflict():
    conflicts = gpd.read_file(PROCESSED / "env_conflicts.geojson")
    names = set(conflicts["name"])
    assert "Mersey Narrows & North Wirral Foreshore" in names
    assert "North Wirral Foreshore SSSI" in names


def test_liverpool_bay_is_kept_out_of_the_filled_map_layer():
    """Liverpool Bay SPA covers 2,527 km2 of open sea. Clipping it to the
    search buffer drew a fake semicircle offshore, and drawing it whole would
    tint most of the Irish Sea. It stays in the per-dataset output."""
    features = constraints()
    assert not (features["name"] == "Liverpool Bay").any()

    spa = gpd.read_file(PROCESSED / "env_spa.geojson")
    assert "Liverpool Bay" in set(spa["name"])
