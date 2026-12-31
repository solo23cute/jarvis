# Full Jarvis application window

The desktop HUD's **Full app** action opens Jarvis's existing web interface in a native pywebview window rather than a browser tab. The Tk HUD remains responsive because it launches a child process; pywebview owns that child process's main thread.

External links open in the user's browser. Downloads from Jarvis's own project/export routes are enabled so generated APKs and project ZIPs can be saved from the app window. Microphone and camera permission is allowed only for Jarvis's local loopback/file pages on Windows; permission-hook failure leaves the WebView defaults in place.

The Windows PyInstaller workflow collects pywebview, pythonnet, and clr_loader. On systems without a supported native backend, the launcher falls back to the terminal assistant rather than falsely claiming that the window opened.
