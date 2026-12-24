import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gui


def test_bear_red_black_is_default():
    assert gui.DEFAULT_THEME == "bear"
    bear = gui.get_theme("bear")
    assert "Bear" in bear["label"]
    # black background, red line/accent
    assert gui._hex_rgb(bear["bg"])[0] < 32
    r, g, b = gui._hex_rgb(bear["accent"])
    assert r > 200 and g < 90 and b < 90


def test_theme_switcher_cycles_all():
    assert gui.theme_names() == ["bear", "classic", "violet"]
    assert gui.next_theme_name("bear") == "classic"
    assert gui.next_theme_name("classic") == "violet"
    assert gui.next_theme_name("violet") == "bear"
    assert gui.next_theme_name("nope") == "bear"


def test_set_active_theme_changes_palette_and_orb():
    try:
        gui.set_active_theme("classic")
        assert gui.active_theme_name() == "classic"
        assert gui.BG == gui.THEMES["classic"]["bg"]
        gui.set_active_theme("bear")
        assert gui.BG == "#0a0103" and gui.LINE == "#c81e2b"
        assert gui.ORB_STATE_STYLE is gui.THEMES["bear"]["orb"]
        gui.set_active_theme("bogus")
        assert gui.active_theme_name() == "bear"
    finally:
        gui.set_active_theme("bear")


def test_orb_renders_red_in_bear_theme():
    img = gui.render_orb_frame(360, 300, phase=0.7, state="speaking", theme="bear")
    assert img is not None and img.size == (360, 300)
    px = img.convert("RGB")
    reds = sum(1 for r, g, b in px.getdata() if r > 150 and r > g + 60)
    blues = sum(1 for r, g, b in px.getdata() if b > 150 and b > r + 60)
    assert reds > 500 and reds > blues * 4


def test_web_hologram_has_theme_switcher():
    html = (Path(__file__).resolve().parents[1] / "web" / "hologram.html").read_text()
    assert 'id="themeBtn"' in html
    assert 'data-theme="bear"' in html
    assert "jarvisTheme" in html
    assert "Bear Red/Black" in html
