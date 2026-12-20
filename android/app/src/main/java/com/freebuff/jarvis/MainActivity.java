package com.freebuff.jarvis;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.os.Build;
import android.os.Bundle;
import android.text.InputType;
import android.view.KeyEvent;
import android.view.ViewGroup;
import android.webkit.PermissionRequest;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.FrameLayout;

import java.util.ArrayList;
import java.util.List;

/**
 * Jarvis mobile app: a full-screen WebView that loads the Jarvis web app running on your PC
 * and adds phone powers through the JarvisPhone bridge: voice talk and listen, save files,
 * install game APKs, reminders, and phone control (tap, swipe, type, open apps, screenshots).
 */
public class MainActivity extends Activity {
    private static final String PREFS = "jarvis";
    private static final String KEY_URL = "server_url";

    private WebView web;
    private SharedPreferences prefs;
    private PhoneBridge phone;
    private PermissionRequest pendingMic;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences(PREFS, Context.MODE_PRIVATE);

        FrameLayout root = new FrameLayout(this);
        web = new WebView(this);
        web.setLayoutParams(new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        root.addView(web);
        setContentView(root);

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setDatabaseEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);

        phone = new PhoneBridge(this, web);
        web.addJavascriptInterface(phone, "JarvisPhone");
        askForPermissions();

        // Let the web page use the microphone for voice input (speech recognition).
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onPermissionRequest(final PermissionRequest request) {
                runOnUiThread(new Runnable() {
                    @Override
                    public void run() {
                        if (Build.VERSION.SDK_INT >= 23 && checkSelfPermission(android.Manifest.permission.RECORD_AUDIO)
                                != PackageManager.PERMISSION_GRANTED) {
                            pendingMic = request;
                            requestPermissions(new String[]{android.Manifest.permission.RECORD_AUDIO}, 1);
                        } else {
                            request.grant(request.getResources());
                        }
                    }
                });
            }
        });

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                String url = request.getUrl().toString();
                // Keep Jarvis pages inside the app; hand other links to the browser.
                String saved = prefs.getString(KEY_URL, "");
                String host = "";
                try {
                    host = new java.net.URI(saved).getHost();
                } catch (Exception ignored) {
                }
                if (request.getUrl().getHost() != null && request.getUrl().getHost().equals(host)) {
                    return false;
                }
                try {
                    startActivity(new android.content.Intent(android.content.Intent.ACTION_VIEW, request.getUrl()));
                } catch (Exception ignored) {
                }
                return true;
            }

            @Override
            public void onPageStarted(WebView view, String url, Bitmap favicon) {
                if (url != null && url.contains("token=")) {
                    prefs.edit().putString(KEY_URL, url).apply();
                }
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                if (request.isForMainFrame()) {
                    showAddressDialog("Can't reach your PC. Check that Jarvis is running on the PC and both devices are on the same Wi-Fi or Tailscale. Error: " + error.getDescription());
                }
            }
        });

        String saved = prefs.getString(KEY_URL, "");
        if (saved.isEmpty()) {
            showAddressDialog("Type the address shown on your PC when Jarvis starts. It looks like http://192.168.1.20:8765/?token=...");
        } else {
            web.loadUrl(saved);
        }
    }

    private void askForPermissions() {
        if (Build.VERSION.SDK_INT < 23) return;
        List<String> need = new ArrayList<>();
        if (checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            need.add(android.Manifest.permission.RECORD_AUDIO);
        }
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
            need.add("android.permission.POST_NOTIFICATIONS");
        }
        if (Build.VERSION.SDK_INT <= 28 && checkSelfPermission(android.Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED) {
            need.add(android.Manifest.permission.WRITE_EXTERNAL_STORAGE);
        }
        if (!need.isEmpty()) requestPermissions(need.toArray(new String[0]), 1);
    }

    private void showAddressDialog(String message) {
        final EditText input = new EditText(this);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        input.setSingleLine(true);
        input.setHint("http://192.168.1.20:8765/?token=...");
        String saved = prefs.getString(KEY_URL, "");
        if (saved.startsWith("http://") || saved.startsWith("https://")) {
            input.setText(saved);
        }

        AlertDialog.Builder b = new AlertDialog.Builder(this);
        b.setTitle("Connect to Jarvis");
        b.setMessage(message);
        b.setView(input);
        b.setCancelable(false);
        b.setPositiveButton("Connect", new DialogInterface.OnClickListener() {
            @Override
            public void onClick(DialogInterface d, int which) {
                String url = input.getText().toString().trim();
                if (url.isEmpty()) {
                    showAddressDialog("The address is empty. Type the address shown on your PC.");
                    return;
                }
                if (!url.startsWith("http://") && !url.startsWith("https://")) {
                    url = "http://" + url;
                }
                prefs.edit().putString(KEY_URL, url).apply();
                web.loadUrl(url);
            }
        });
        b.setNegativeButton("Change address", new DialogInterface.OnClickListener() {
            @Override
            public void onClick(DialogInterface d, int which) {
                prefs.edit().putString(KEY_URL, input.getText().toString().trim()).apply();
                showAddressDialog("Change the address and tap Connect.");
            }
        });
        b.show();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (pendingMic != null) {
            if (grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
                pendingMic.grant(pendingMic.getResources());
            } else {
                pendingMic.deny();
            }
            pendingMic = null;
        }
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK && web != null && web.canGoBack()) {
            web.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onDestroy() {
        if (phone != null) phone.destroy();
        super.onDestroy();
    }
}
