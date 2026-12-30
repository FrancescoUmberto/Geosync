"""Random scenarios: osmium-tool and the Python selection must keep the same objects."""

import math
import random
import shutil
from pathlib import Path

import osmium
import pytest

from geosync import Polygon, extract
from geosync.state import BBox
from tests.test_state import ids

SCENARIOS = 60

pytestmark = pytest.mark.skipif(
    shutil.which("osmium") is None, reason="osmium-tool is not installed"
)


def write_random(path: Path, rng: random.Random) -> None:
    """Nodes, ways of 2-6 nodes and relations of nodes and ways, all in 0..10."""
    mutable = osmium.osm.mutable
    nodes = rng.randint(20, 150)
    with osmium.SimpleWriter(str(path)) as writer:
        for id in range(1, nodes + 1):
            location = (rng.uniform(0, 10), rng.uniform(0, 10))
            writer.add_node(mutable.Node(id=id, location=location))
        ways = rng.randint(5, 40)
        for id in range(1, ways + 1):
            refs = rng.sample(range(1, nodes + 1), rng.randint(2, 6))
            writer.add_way(mutable.Way(id=id, nodes=refs))
        for id in range(1, rng.randint(2, 15)):
            members = [("n", rng.randint(1, nodes), "")]
            members += [
                ("w", rng.randint(1, ways), "") for _ in range(rng.randint(0, 3))
            ]
            writer.add_relation(mutable.Relation(id=id, members=members))


def random_polygon(rng: random.Random) -> Polygon:
    """A star-shaped polygon: simple, but often concave."""
    cx, cy = rng.uniform(2, 8), rng.uniform(2, 8)
    count = rng.randint(3, 9)
    angles = sorted(rng.uniform(0, 2 * math.pi) for _ in range(count))
    points = [
        (cx + r * math.cos(a), cy + r * math.sin(a))
        for a in angles
        for r in [rng.uniform(0.5, 4)]
    ]
    return Polygon((*points, points[0]))


def run(source: Path, area: Polygon | BBox, use_tool: bool, mp: pytest.MonkeyPatch):
    if not use_tool:
        mp.setattr("geosync.state.shutil.which", lambda name: None)
    target = source.with_name(f"{'tool' if use_tool else 'python'}.osm.pbf")
    extract(source, area, target)
    return ids(target)


@pytest.mark.parametrize("seed", range(SCENARIOS))
def test_polygon_matches_osmium_tool(seed: int, tmp_path: Path) -> None:
    rng = random.Random(seed)
    source = tmp_path / "all.osm.pbf"
    write_random(source, rng)
    polygon = random_polygon(rng)
    with pytest.MonkeyPatch.context() as mp:
        python = run(source, polygon, False, mp)
    tool = run(source, polygon, True, pytest.MonkeyPatch())
    assert python == tool, f"polygon {polygon.ring}"


@pytest.mark.parametrize("seed", range(SCENARIOS))
def test_bbox_matches_osmium_tool(seed: int, tmp_path: Path) -> None:
    rng = random.Random(1000 + seed)
    source = tmp_path / "all.osm.pbf"
    write_random(source, rng)
    x, y = rng.uniform(0, 8), rng.uniform(0, 8)
    box = BBox(x, y, x + rng.uniform(0.5, 2), y + rng.uniform(0.5, 2))
    with pytest.MonkeyPatch.context() as mp:
        python = run(source, box, False, mp)
    assert python == run(source, box, True, pytest.MonkeyPatch()), f"{box}"
