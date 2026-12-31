"""Show the full Jarvis web app inside its own native application window."""
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

BACKGROUND_COLOR = "#0B0B0E"


def _icon_path():
    try:
        base = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
        icon = base / "jarvis.ico"
        return icon if icon.exists() else None
    except Exception:
        return None


def _is_local_uri(uri):
    try:
        parsed = urlparse(str(uri or ""))
    except ValueError:
        return False
    if parsed.scheme == "file":
        return True
    return (parsed.scheme in ("http", "https")
            and parsed.hostname in ("127.0.0.1", "localhost", "::1"))


def _grant_local_media_permissions(window):
    """Allow microphone/camera only for Jarvis-owned local pages on Windows."""
    try:
        import webview.platforms.winforms as winforms
        browser_view = winforms.BrowserView.instances.get(window.uid)
        if browser_view is None:
            return
        core = browser_view.browser.webview.CoreWebView2
        if core is None:
            return
        from Microsoft.Web.WebView2.Core import CoreWebView2PermissionKind, CoreWebView2PermissionState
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
    """Open a URL in a native window; must run on the process main thread."""
    import webview
    try:
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        webview.settings["ALLOW_DOWNLOADS"] = True
    except Exception:
        pass
    window = webview.create_window(title, url=url, background_color=BACKGROUND_COLOR)
    def _on_loaded():
        _set_window_icon(window)
        _grant_local_media_permissions(window)
    try:
        window.events.loaded += _on_loaded
    except Exception:
        pass
    webview.start()


def spawn_full_app(url):
    """Spawn a child process because the Tk HUD already owns its main thread."""
    try:
        cmd = ([sys.executable, "--full-app-window", url] if getattr(sys, "frozen", False)
               else [sys.executable, str(Path(__file__).resolve()), url])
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
