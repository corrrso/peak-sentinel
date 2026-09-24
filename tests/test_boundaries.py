"""Checks on the Peak Cluster boundary data and what the pipeline derives from it.

These read the committed files under data/, so they need no network. They guard
the September 2026 DEF2B update: the previous phase 1 data was in place for
months and it would be easy to silently regenerate against the wrong boundary.
"""

from pathlib import Path

import re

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
def def2b():
    return gpd.read_file(MANUAL / "corridor_aligned.geojson")


@pytest.fixture(scope="module")
def def1():
    return gpd.read_file(MANUAL / "scoping_boundary_official.geojson")


def test_def2b_is_the_primary_corridor(def2b):
    """The corridor the pipeline reads must be the updated project boundary."""
    assert len(def2b) == 1
    assert "DEF2B" in str(def2b["version"].iloc[0])
    # DEF2B covers permanent elements only, so it is roughly a quarter of DEF1.
    assert 25 <= dissolved_area_km2(MANUAL / "corridor_aligned.geojson") <= 35


def test_def1_is_kept_as_the_wider_reference(def1):
    area = dissolved_area_km2(MANUAL / "scoping_boundary_official.geojson")
    assert "DEF1" in str(def1["version"].iloc[0])
    assert 115 <= area <= 130


def test_def2b_sits_mostly_inside_def1(def1, def2b):
    outer = def1.to_crs(BNG).union_all()
    inner = def2b.to_crs(BNG).union_all()
    inside = inner.intersection(outer).area / inner.area
    # The route changes push some of DEF2B outside DEF1, but not much.
    assert 0.75 <= inside <= 0.90


def test_change_layer_covers_the_published_changes():
    changes = gpd.read_file(MANUAL / "def2b_changes.geojson")
    assert len(changes) == 13
    assert set(changes["category"]) == {"route", "agi"}
    assert (changes["category"] == "agi").sum() == 1
    # Every published change carries the developer's own narrative.
    assert changes["narrative"].str.len().min() > 40


def test_summaries_are_attributed_and_not_first_person():
    """The map must not read as though this project is Peak Cluster. The
    applicant writes its narratives as "We've moved...", so the published
    summary has to restate them in the third person."""
    changes = gpd.read_file(PROCESSED / "def2b_changes.geojson")
    assert "summary" in changes.columns
    assert changes["summary"].str.len().min() > 40

    first_person = re.compile(r"\b(we|we've|we have|us|our)\b", re.IGNORECASE)
    for _, row in changes.iterrows():
        summary = row["summary"]
        assert not first_person.search(summary), (
            f"{row['name']} summary is still first person: {summary}"
        )
        assert "Peak Cluster" in summary or "It says" in summary

    # The applicant's verbatim wording is kept alongside for provenance.
    assert changes["narrative"].str.contains("We", case=False).all()


def test_north_feeder_agi_is_removed():
    """The September 2026 update removed the North Feeder AGI and its search
    area, moving the connection point back to Tunstead."""
    changes = gpd.read_file(MANUAL / "def2b_changes.geojson")
    agi = changes[changes["category"] == "agi"]
    assert "North Feeder AGI Removal" in set(agi["name"])

    sites = gpd.read_file(PROCESSED / "agi_sites.geojson")
    assert len(sites) == 9
    assert not sites["name"].str.contains("North Feeder").any()


def test_agi_sites_remain_inside_the_phase_one_boundary(def1):
    """AGI positions are still the phase 1 ones, because DEF2B excludes them."""
    outer = def1.to_crs(BNG).union_all()
    sites = gpd.read_file(PROCESSED / "agi_sites.geojson").to_crs(BNG)
    assert sites.geometry.within(outer).all()


def test_processed_corridor_matches_def2b():
    processed = dissolved_area_km2(PROCESSED / "corridor.geojson")
    source = dissolved_area_km2(MANUAL / "corridor_aligned.geojson")
    assert processed == pytest.approx(source, rel=0.01)


def test_buffers_are_nested():
    def area(name):
        return dissolved_area_km2(PROCESSED / name)

    assert area("corridor_500m.geojson") < area("corridor_1km.geojson")

    rings = gpd.read_file(PROCESSED / "corridor_buffered.geojson")
    assert set(rings["buffer"]) == {"500m", "1km", "2km"}


def test_route_sections_flag_the_superseded_agi():
    """Sections 1 to 3 are defined by the removed North Feeder AGI. They have
    no DEF2B replacement, so they must say so rather than look current."""
    sections = gpd.read_file(PROCESSED / "route_sections.geojson")
    assert len(sections) == 10
    flagged = sections[sections["stale_note"].fillna("") != ""]
    assert len(flagged) == 3
    assert flagged["name"].str.contains("North Feeder").all()
