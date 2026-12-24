import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gui import hologram_orbit_ring, hologram_sphere_points, hologram_wireframe


def test_sphere_points_on_unit_sphere():
    pts = hologram_sphere_points(170, spin=0.7)
    assert len(pts) == 170
    for x, y, z in pts:
        assert abs(math.sqrt(x * x + y * y + z * z) - 1.0) < 1e-6
        assert -1.0 <= z <= 1.0


def test_sphere_rotates_with_spin():
    a = hologram_sphere_points(20, spin=0.0)
    b = hologram_sphere_points(20, spin=1.0)
    assert a != b


def test_wireframe_lines_cover_ball():
    lines = hologram_wireframe(spin=0.3)
    assert len(lines) == 17  # 7 latitudes + 10 longitudes
    for line in lines:
        assert len(line) == 41
        for x, y, z in line:
            assert abs(math.sqrt(x * x + y * y + z * z) - 1.0) < 1e-6


def test_orbit_ring_radius_and_depth():
    ring = hologram_orbit_ring(spin=0.5, radius=1.5)
    assert len(ring) == 73
    for x, y, z in ring:
        assert abs(math.sqrt(x * x + y * y + z * z) - 1.5) < 1e-6
    depths = [z for _, _, z in ring]
    assert min(depths) < 0 < max(depths)  # passes behind and in front
