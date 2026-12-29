"""Show the full Jarvis web app inside a Jarvis application window.

The full app used to open in the user's web browser. Now it opens in its own
native window (pywebview, using the Edge WebView2 engine that ships with
Windows 11), framed in the Bear red/black colors, so Jarvis feels like one
program instead of a browser tab.

Two entry points:

- ``show_url(url, title="Jarvis")`` — blocking. Opens the window and runs
  until it is closed. pywebview's ``webview.start()`` must run on a main
  thread, so this is only called from a process whose main thread is free.
- ``spawn_full_app(url)`` — non-blocking. The Tk HUD (gui.py) owns its main
  thread, so it cannot call ``show_url`` directly; instead it launches a
  child process running this same file (``python app_window.py <url>``, or
  ``Jarvis.exe --full-app-window <url>`` when frozen) and that child's main
  thread shows the window.

Run standalone:  python app_window.py http://127.0.0.1:8765/
"""
import subprocess
import sys
from pathlib import Path

BACKGROUND_COLOR = "#0B0B0E"  # Bear red/black framing: near-black window backdrop.


def _icon_path():
    """Best-effort path to jarvis.ico sitting next to this file / the exe."""
    try:
        if getattr(sys, "frozen", False):
            base = Path(sys.executable).resolve().parent
        else:
            base = Path(__file__).resolve().parent
        icon = base / "jarvis.ico"
        return icon if icon.exists() else None
    except Exception:
        return None


def _is_local_uri(uri):
    """True for Jarvis's own pages: loopback HTTP or local files only."""
    text = str(uri or "").lower()
    return (
        text.startswith("http://127.0.0.1")
        or text.startswith("https://127.0.0.1")
        or text.startswith("http://localhost")
        or text.startswith("https://localhost")
        or text.startswith("file://")
    )


def _grant_local_media_permissions(window):
    """Allow microphone/camera for Jarvis's own local pages on Windows.

    pywebview's EdgeChromium backend never registers a CoreWebView2
    PermissionRequested handler, so a mic request from the web UI would go
    unanswered and the page's voice features would silently fail. After the
    page loads we reach the native WebView2 control and subscribe a handler
    that allows Microphone/Camera ONLY when the requesting URI is local
    (127.0.0.1 / localhost / file://). Everything else is left to WebView2's
    default (deny/prompt) behavior.

    Best-effort by design: any failure (not Windows, different pywebview
    internals, no pythonnet) just leaves the default behavior in place.
    NOTE: this hook can only be runtime-verified on Windows.
    """
    try:
        import webview.platforms.winforms as winforms

        browser_view = winforms.BrowserView.instances.get(window.uid)
        if browser_view is None:
            return
        core = browser_view.browser.webview.CoreWebView2
        if core is None:
            return
        from Microsoft.Web.WebView2.Core import (
            CoreWebView2PermissionKind,
            CoreWebView2PermissionState,
        )

        media_kinds = (CoreWebView2PermissionKind.Microphone, CoreWebView2PermissionKind.Camera)

        def _on_permission_requested(sender, args):
            try:
                if args.PermissionKind in media_kinds and _is_local_uri(args.Uri):
                    args.State = CoreWebView2PermissionState.Allow
                    args.Handled = True
            except Exception:
                pass

        try:
            core.PermissionRequested += _on_permission_requested
        except Exception:
            core.add_PermissionRequested(_on_permission_requested)
    except Exception:
        pass


def _set_window_icon(window):
    """Best-effort: put jarvis.ico on the native window (Windows form)."""
    icon = _icon_path()
    if icon is None:
        return
    try:
        import webview.platforms.winforms as winforms

        browser_view = winforms.BrowserView.instances.get(window.uid)
        if browser_view is None:
            return
        from System.Drawing import Icon

        browser_view.Icon = Icon(str(icon))
    except Exception:
        pass


def show_url(url, title="Jarvis"):
    """Open ``url`` in a Jarvis application window. Blocks until closed.

    Must be called from a main thread (pywebview requirement). Raises if
    pywebview or its platform backend is unavailable, so callers can fall
    back gracefully.
    """
    import webview

    # Genuine external links (for example a GitHub approve page the web UI
    # links to) still open in the real browser; the app itself stays here.
    # Downloads stay off: Jarvis's web UI does not need them.
    try:
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        webview.settings["ALLOW_DOWNLOADS"] = False
    except Exception:
        pass

    window = webview.create_window(
        title,
        url=url,
        background_color=BACKGROUND_COLOR,
    )

    def _on_loaded():
        _set_window_icon(window)
        _grant_local_media_permissions(window)

    try:
        window.events.loaded += _on_loaded
    except Exception:
        pass

    webview.start()


def spawn_full_app(url):
    """Open the full app window in a child process; return the Popen or None.

    A child process is required because the Tk HUD owns the main thread of
    the GUI process, and pywebview must start on a main thread.
    """
    try:
        if getattr(sys, "frozen", False):
            cmd = [sys.executable, "--full-app-window", url]
        else:
            cmd = [sys.executable, str(Path(__file__).resolve()), url]
        return subprocess.Popen(cmd)
    except Exception:
        return None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print("Usage: python app_window.py <url>")
        return 2
    show_url(argv[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
