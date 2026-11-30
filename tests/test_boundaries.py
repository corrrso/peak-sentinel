"""Checks on the Peak Cluster boundary data and what the pipeline derives from it.

These read the committed files under data/, so they need no network. They guard
the November 2026 update: the September data was in place for months and it
would be easy to silently regenerate against the wrong boundary.
"""

from pathlib import Path

import geopandas as gpd
import pytest

ROOT = Path(__file__).resolve().parent.parent
MANUAL = ROOT / "data" / "manual"
PROCESSED = ROOT / "data" / "processed"

BNG = "EPSG:27700"


def dissolved_area_km2(path):
    gdf = gpd.read_file(path)
    return gdf.to_crs(BNG).union_all().area / 1e6


@pytest.fixture(scope="module")
def boundary():
    return gpd.read_file(MANUAL / "corridor_aligned.geojson")


@pytest.fixture(scope="module")
def def1():
    return gpd.read_file(MANUAL / "scoping_boundary_official.geojson")


def test_project_boundary_is_the_primary_corridor(boundary):
    """The corridor the pipeline reads must be the November 2026 boundary."""
    assert len(boundary) == 1
    assert "November 2026" in str(boundary["version"].iloc[0])
    # The boundary includes temporary construction and access land, so it is
    # wider than the permanent corridor but still far smaller than DEF1.
    assert 33 <= dissolved_area_km2(MANUAL / "corridor_aligned.geojson") <= 38


def test_def1_is_kept_for_provenance(def1):
    area = dissolved_area_km2(MANUAL / "scoping_boundary_official.geojson")
    assert "DEF1" in str(def1["version"].iloc[0])
    assert 115 <= area <= 130


def test_project_boundary_sits_mostly_inside_def1(def1, boundary):
    outer = def1.to_crs(BNG).union_all()
    inner = boundary.to_crs(BNG).union_all()
    inside = inner.intersection(outer).area / inner.area
    # The November boundary adds construction and access land outside the
    # phase 1 scoping boundary, but most of the route is still within it.
    assert 0.65 <= inside <= 0.85


def test_agi_list_is_the_november_set(def1):
    sites = gpd.read_file(PROCESSED / "agi_sites.geojson")
    assert len(sites) == 8
    assert set(sites["name"]) == {
        "Coastal AGI",
        "Central Feeder AGI",
        "Tunstead AGI",
        "Cauldon AGI",
        "Hope AGI",
        "Connection AGI 1",
        "Connection AGI 2",
        "Connection AGI 3",
    }
    assert not sites["name"].str.contains("North Feeder").any()
    assert sites.to_crs(BNG).geometry.within(def1.to_crs(BNG).union_all()).all()


def test_coastal_agi_is_the_smaller_november_site():
    sites = gpd.read_file(PROCESSED / "agi_sites.geojson")
    coastal = sites[sites["name"] == "Coastal AGI"].iloc[0]
    assert int(coastal["height_m"]) == 10
    assert coastal["footprint"] == "80m x 80m"


def test_bvs_sites_are_published_positions():
    bvs = gpd.read_file(PROCESSED / "bvs_sites.geojson")
    assert len(bvs) == 11
    assert not bvs["estimated"].any()
    assert set(bvs["footprint"]) == {"25m x 25m"}


def test_sections_are_the_nine_consultation_sections():
    sections = gpd.read_file(PROCESSED / "route_sections.geojson")
    assert len(sections) == 9
    assert set(sections["section"]) == set(range(1, 10))
    assert set(sections["phase"]) == {"November 2026"}
    assert "stale_note" not in sections.columns
    assert sections["popup"].str.len().min() > 40
    # ArcGIS ships nested duplicate shells; the pipeline must repair them.
    assert sections.geometry.is_valid.all()


def test_processed_corridor_matches_source():
    processed = dissolved_area_km2(PROCESSED / "corridor.geojson")
    source = dissolved_area_km2(MANUAL / "corridor_aligned.geojson")
    assert processed == pytest.approx(source, rel=0.01)


def test_buffers_are_nested():
    def area(name):
        return dissolved_area_km2(PROCESSED / name)

    assert area("corridor_500m.geojson") < area("corridor_1km.geojson")

    rings = gpd.read_file(PROCESSED / "corridor_buffered.geojson")
    assert set(rings["buffer"]) == {"500m", "1km", "2km"}


def test_superseded_layers_are_not_published():
    """The old pipeline and September change layers must not creep back into
    the frontend output."""
    assert not (PROCESSED / "scoping_boundary_def1.geojson").exists()
    assert not (PROCESSED / "def2b_changes.geojson").exists()


def test_historical_change_layer_is_retained():
    """The September change polygons stay in data/manual/ as provenance."""
    changes = gpd.read_file(MANUAL / "def2b_changes.geojson")
    assert len(changes) == 13


def test_construction_layers_are_published():
    construction = gpd.read_file(PROCESSED / "construction.geojson")
    assert len(construction) >= 500
    assert set(construction["category"]) == {
        "main_compounds",
        "laydown",
        "trenchless_compounds",
        "trenchless_areas",
        "access_routes",
        "road_upgrades",
    }
    assert construction.geometry.is_valid.all()
    assert (construction["area_ha"] >= 0).all()


def test_gas_network_layers_are_published():
    gas = gpd.read_file(PROCESSED / "gas_network.geojson")
    assert len(gas) >= 30
    assert gas.geometry.is_valid.all()
    assert {"pipe_name", "diameter_m", "distance_m", "near_pipeline"} <= set(
        gas.columns
    )

    near = gpd.read_file(PROCESSED / "gas_network_near.geojson")
    assert len(near) >= 10
    assert near["near_pipeline"].all()
    assert near.geometry.is_valid.all()


def test_cultural_heritage_layers_are_published():
    heritage = gpd.read_file(PROCESSED / "cultural_heritage.geojson")
    assert set(heritage["category"]) == {
        "scheduled_monuments",
        "conservation_areas",
        "battlefields",
        "parks_gardens",
    }
    assert heritage.geometry.is_valid.all()

    listed = gpd.read_file(PROCESSED / "listed_buildings.geojson")
    assert len(listed) >= 2000
    assert set(listed["category"]) == {"listed_building"}
    assert set(listed["grade"]) <= {"I", "II*", "II"}
    # The pipeline clips heritage to 3 km around the boundary.
    assert listed["distance_m"].max() <= 3001
