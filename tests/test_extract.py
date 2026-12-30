"""Extract tests, once with osmium-tool and once with the Python selection."""

import shutil
from pathlib import Path

import pytest

from geosync import extract
from geosync.state import PBF, Polygon
from tests.test_state import BBOX, ids, list_files, write_area, write_pbf

AREA = ["n1", "n2", "w10", "r20", "r22"]  # node 2 is outside, but way 10 needs it


@pytest.fixture(params=["osmium-tool", "python"])
def backend(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> str:
    if request.param == "python":
        monkeypatch.setattr("geosync.state.shutil.which", lambda name: None)
    elif shutil.which("osmium") is None:
        pytest.skip("osmium-tool is not installed")
    else:

        def unused(*args: object) -> None:
            raise AssertionError("the Python selection ran instead of osmium-tool")

        monkeypatch.setattr("geosync.state._select_area", unused)
    return str(request.param)


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "centro-latest.osm.pbf"
    write_area(path)
    return path


def test_extract_keeps_the_area_and_whole_ways(backend: str, source: Path) -> None:
    path = extract(source, [12, 41, 13, 42])
    assert path == source.with_name("centro-latest_12_41_13_42.osm.pbf")
    assert ids(path) == AREA


@pytest.mark.parametrize("name", ["area.osm.pbf", "area.osm.bz2", "area.osm"])
def test_extension_sets_the_format(backend: str, source: Path, name: str) -> None:
    path = extract(source, BBOX, source.with_name(name))
    assert path.name == name
    assert ids(path) == AREA


def test_replication_header_is_dropped(backend: str, tmp_path: Path) -> None:
    source = tmp_path / "centro-latest.osm.pbf"
    write_pbf(source, 4062)  # node 1 at 12.5, 41.9
    path = extract(source, BBOX)
    assert ids(path) == ["n1"]
    assert PBF(path).replication_state() is None


def test_existing_target_is_replaced(backend: str, source: Path) -> None:
    target = source.with_name("area.osm.pbf")
    target.write_bytes(b"old")
    extract(source, BBOX, target)
    assert ids(target) == AREA


def test_corrupt_source_writes_nothing(backend: str, tmp_path: Path) -> None:
    source = tmp_path / "centro-latest.osm.pbf"
    source.write_bytes(b"garbage")
    with pytest.raises(RuntimeError):
        extract(source, BBOX)
    assert list_files(tmp_path) == [source.name]


def test_missing_source(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        extract(tmp_path / "missing.osm.pbf", BBOX)


@pytest.mark.parametrize(
    ("bbox", "message"),
    [([12, 41, 13], "expected 4 numbers"), ([13, 41, 12, 42], "Invalid bbox")],
)
def test_invalid_bbox(source: Path, bbox: list[float], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        extract(source, bbox)


# Triangle around node 1 (12.5, 41.5); node 2 (13.5, 41.5) is outside, way 10 needs it.
TRIANGLE = Polygon(((12.2, 41.2), (12.8, 41.2), (12.5, 41.8), (12.2, 41.2)))


def test_polygon_keeps_the_area_and_whole_ways(backend: str, source: Path) -> None:
    path = extract(source, TRIANGLE)
    assert path == source.with_name("centro-latest_polygon.osm.pbf")
    assert ids(path) == AREA


def test_polygon_excludes_what_the_box_around_it_includes(
    backend: str, source: Path
) -> None:
    corner = Polygon(((12.0, 41.0), (12.1, 41.0), (12.0, 41.1), (12.0, 41.0)))
    assert ids(extract(source, corner)) == []


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"type": "Point", "coordinates": [1, 2]}, "expected a GeoJSON Polygon"),
        (
            {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [0, 0]]]},
            "at least 4 points",
        ),
        (
            {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1]]]},
            "first",
        ),
        (
            {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 91], [0, 0]]]},
            "lat",
        ),
        ({"type": "Polygon", "coordinates": [[[0, 0]] * 4, [[0, 0]] * 4]}, "holes"),
    ],
)
def test_invalid_polygon(data: dict[str, object], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        Polygon.from_geojson(data)


def test_polygon_from_a_feature() -> None:
    geometry = {"type": "Polygon", "coordinates": [[list(p) for p in TRIANGLE.ring]]}
    feature = {"type": "Feature", "properties": {}, "geometry": geometry}
    assert Polygon.from_geojson(feature) == TRIANGLE
