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


# --- smooth glowing orb (arc-reactor style, like other Jarvis builds) ---
from gui import orb_ring_segments, orb_waveform_bars, render_orb_frame


def test_waveform_bars_move_and_stay_in_range():
    calm = orb_waveform_bars(72, phase=0.0, energy=0.3)
    loud = orb_waveform_bars(72, phase=1.0, energy=1.0)
    assert len(calm) == len(loud) == 72
    for _a, h in calm + loud:
        assert 0.0 < h <= 1.0
    assert max(h for _a, h in loud) > max(h for _a, h in calm)


def test_ring_segments_turn_opposite_ways():
    a = orb_ring_segments(phase=0.0)
    b = orb_ring_segments(phase=1.0)
    assert [r for r, _s, _w in a] == [1.36, 1.50, 1.64]
    assert a[0][1] != b[0][1] and a[1][1] != b[1][1]


def test_orb_frame_renders_each_state():
    for state in ("calm", "listening", "speaking", "thinking"):
        img = render_orb_frame(470, 215, phase=0.7, state=state)
        assert img is not None and img.size == (470, 215)
        # centre of the orb is bright (the glowing core)
        assert sum(img.getpixel((235, 75))) > 380


# --- full cockpit HUD (like popular Jarvis builds) ---
from gui import gauge_text, system_stats


def test_ring_radii_reactor_proportions():
    radii = [r for r, _s, _w in orb_ring_segments(phase=0.0)]
    assert radii == [1.36, 1.50, 1.64]


def test_system_stats_real_or_none():
    stats = system_stats()
    assert set(stats) == {"cpu", "ram", "disk"}
    for value in stats.values():
        assert value is None or 0.0 <= value <= 100.0
    assert stats["disk"] is not None  # home disk always measurable


def test_gauge_text_bar():
    assert "100%" in gauge_text("CPU", 100)
    assert "  0%" in gauge_text("RAM", 0)
    assert "--" in gauge_text("DISK", None)
    assert gauge_text("CPU", 57).count("█") == 6
