// SPDX-License-Identifier: AGPL-3.0-or-later
// The whole app: one screen that shows the page the remote already serves, and nothing else.
// Platform classes only, no library. It talks to one address: the remote it was paired with.
package io.github.sga95.tvremote;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Insets;
import android.net.Uri;
import android.net.http.SslCertificate;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.CookieManager;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.SslErrorHandler;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.ByteArrayInputStream;
import java.security.MessageDigest;
import java.security.cert.X509Certificate;

public final class MainActivity extends Activity {

    private static final String NOT_PAIRED = "This phone is not paired with the remote.\n\n"
            + "Open the owner page of the remote in the browser of this phone and tap \"Open in the app\".";
    private static final String PAIR_AGAIN = "The remote did not accept this phone.\n\n"
            + "The pairing lasts 90 days, or the remote got new secrets. "
            + "Open the owner page of the remote in the browser of this phone and tap \"Open in the app\".";
    private static final String BAD_LINK = "This link is not a pairing link of the remote. Nothing was changed.";
    private static final String BAD_CERT = "The remote answered with a different certificate than the one it was paired with, "
            + "so nothing was sent to it.\n\nIf you made a new certificate on the remote, open its owner page in the browser "
            + "of this phone and tap \"Open in the app\". If you did not, another device may be answering at that address.";
    private static final String UNREACHABLE = "The remote does not answer. Is this phone on the home Wi-Fi, and is the remote running?";

    private static final String PREFS = "remote";
    private static final int BACKGROUND = 0xff0a0a0f;   // the page's own background colour

    /** What the app keeps about the remote. Immutable, so the WebView worker threads can read it safely. */
    private static final class Remote {
        final String host;
        final int port;
        final String token;
        final byte[] pin;   // SHA-256 of the server certificate in DER form

        Remote(String host, int port, String token, String pinHex) {
            this.host = host;
            this.port = port;
            this.token = token;
            this.pin = new byte[32];
            for (int i = 0; i < 32; i++) {
                pin[i] = (byte) Integer.parseInt(pinHex.substring(2 * i, 2 * i + 2), 16);
            }
        }

        String origin() {
            return "https://" + host + ":" + port;
        }
    }

    private volatile Remote remote;   // read by shouldInterceptRequest on a worker thread
    private FrameLayout root;
    private WebView web;
    private LinearLayout panel;       // the native message shown instead of the page
    private TextView note;
    private Button retry;
    private Link pairing;             // not null while the owner address is being opened, once
    private boolean failed;           // the current main-frame load ended in an error

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        root = new FrameLayout(this);
        root.setBackgroundColor(BACKGROUND);
        // From Android 15 the app draws under the status and navigation bars: keep the page clear of them.
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            pad(view, insets);
            return insets;
        });
        note = new TextView(this);
        note.setGravity(Gravity.CENTER);
        note.setTextColor(0xffe8e8ee);
        note.setTextSize(17);
        retry = new Button(this);
        retry.setText("Try again");
        retry.setOnClickListener(view -> open());
        panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setGravity(Gravity.CENTER);
        panel.setPadding(64, 64, 64, 64);
        panel.addView(note, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        LinearLayout.LayoutParams below = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        below.topMargin = 48;
        panel.addView(retry, below);
        root.addView(panel, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(root);
        newWebView();
        remote = load();
        if (!offerPairing(getIntent())) {
            open();
        }
    }

    @SuppressWarnings("deprecation")   // the older calls are the only ones Android 10 has
    private static void pad(View view, WindowInsets insets) {
        if (Build.VERSION.SDK_INT >= 30) {
            Insets i = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
            view.setPadding(i.left, i.top, i.right, i.bottom);
        } else {
            view.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
        }
    }

    /** A fresh WebView with every switch set by hand, so that a changed platform default cannot open anything. */
    private void newWebView() {
        if (web != null) {
            root.removeView(web);
            web.destroy();
        }
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);                 // the page is a script
        s.setDomStorageEnabled(true);                 // the page keeps the chosen layout on the phone
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setSafeBrowsingEnabled(false);              // no address is ever sent to Google for checking
        s.setGeolocationEnabled(false);
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setSupportMultipleWindows(false);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);    // the server already answers no-store
        s.setSupportZoom(false);
        CookieManager c = CookieManager.getInstance();
        c.setAcceptCookie(true);                      // the pairing cookie
        c.setAcceptThirdPartyCookies(web, false);
        web.setBackgroundColor(BACKGROUND);
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        web.setWebViewClient(new Client());
        // Without a WebChromeClient every confirm() of the page is answered "cancel" and nothing shows.
        // The stock one shows the platform dialog, which the page needs for "Clean restart".
        web.setWebChromeClient(new WebChromeClient());
        root.addView(web, 0, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    @Override
    protected void onNewIntent(Intent intent) {   // launchMode singleTask: a link tapped while the app is open lands here
        super.onNewIntent(intent);
        offerPairing(intent);
    }

    @Override
    protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush();   // write the pairing cookie to storage now
    }

    @Override
    protected void onDestroy() {
        root.removeView(web);
        web.destroy();
        super.onDestroy();
    }

    // ---------------------------------------------------------------- pairing

    /** Returns true if the intent was a sga95-tvremote link (valid or not). Any app can send one, so nothing happens without a tap on "Pair". */
    private boolean offerPairing(Intent intent) {
        Uri uri = intent == null ? null : intent.getData();
        if (uri == null || !Intent.ACTION_VIEW.equals(intent.getAction())) {
            return false;
        }
        setIntent(new Intent(Intent.ACTION_MAIN));   // forget the link: a restart of the screen must not offer it again
        final Link link = Link.parse(uri.toString());
        if (link == null) {
            new AlertDialog.Builder(this).setMessage(BAD_LINK).setPositiveButton("OK", null).show();
        } else {
            new AlertDialog.Builder(this)
                    .setTitle("Pair with this remote?")
                    .setMessage(link.host + ":" + link.port + "\n\nPair only if you just tapped \"Open in the app\" "
                            + "on the owner page of your own remote. This replaces any earlier pairing.")   // the secrets are never shown
                    .setNegativeButton("Cancel", null)
                    .setPositiveButton("Pair", (dialog, which) -> pair(link))
                    .show();
        }
        if (remote == null) {
            show(NOT_PAIRED, false);
        } else if (pairing == null && !failed && web.getUrl() == null) {
            open();   // the app was started by the link while already paired: show the remote behind the question
        }
        return true;
    }

    private void pair(final Link link) {
        forget();
        final Remote r = new Remote(link.host, link.port, link.token, link.pin);
        remote = r;                                       // in memory only until the remote has answered
        web.stopLoading();
        web.clearSslPreferences();                        // forget every earlier "this certificate is fine"
        show("Pairing...", false);
        CookieManager.getInstance().removeAllCookies(new ValueCallback<Boolean>() {
            @Override
            public void onReceiveValue(Boolean removed) {
                pairing = link;
                failed = false;
                // The owner address is opened once and is never written anywhere: the remote answers with the pairing cookie.
                web.loadUrl(r.origin() + "/" + link.admin);
            }
        });
    }

    private void forget() {
        remote = null;
        pairing = null;
        getSharedPreferences(PREFS, MODE_PRIVATE).edit().clear().apply();
    }

    private Remote load() {
        SharedPreferences p = getSharedPreferences(PREFS, MODE_PRIVATE);
        String host = p.getString("host", null);
        String token = p.getString("token", null);
        String pin = p.getString("pin", null);
        if (host == null || token == null || pin == null || !pin.matches("[0-9a-f]{64}")) {
            return null;
        }
        return new Remote(host, p.getInt("port", 0), token, pin);
    }

    /** Load the remote. Called at start and by "Try again", never by the app on its own after a refusal. */
    private void open() {
        Remote r = remote;
        if (r == null) {
            show(NOT_PAIRED, false);
            return;
        }
        failed = false;
        show(null, false);
        web.loadUrl(r.origin() + "/" + r.token);
    }

    /** null = show the page; otherwise a plain native message instead of it. */
    private void show(String text, boolean canRetry) {
        note.setText(text == null ? "" : text);
        retry.setVisibility(canRetry ? View.VISIBLE : View.GONE);
        panel.setVisibility(text == null ? View.GONE : View.VISIBLE);
        web.setVisibility(text == null ? View.VISIBLE : View.INVISIBLE);
    }

    /** The load failed: say why, and stop. A refused pairing leaves the app unpaired. */
    private void fail(String text, boolean canRetry) {
        failed = true;
        if (pairing != null) {
            forget();
            canRetry = false;
        }
        web.stopLoading();
        web.loadUrl("about:blank");   // nothing of the remote stays on screen behind the message
        show(text, canRetry);
    }

    // ---------------------------------------------------------------- the only address the WebView may reach

    private boolean isRemote(Uri u) {
        Remote r = remote;
        return r != null && u != null && "https".equals(u.getScheme()) && r.host.equals(u.getHost()) && u.getPort() == r.port;
    }

    private boolean pinMatches(SslCertificate presented) {
        Remote r = remote;
        try {
            X509Certificate x = presented == null ? null : presented.getX509Certificate();   // Android 10 and later
            return r != null && x != null
                    && MessageDigest.isEqual(MessageDigest.getInstance("SHA-256").digest(x.getEncoded()), r.pin);
        } catch (Exception e) {
            return false;
        }
    }

    private final class Client extends WebViewClient {

        @Override
        public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
            // The remote's own certificate is not signed by anyone the phone knows, so every first connection lands here.
            // Go on only to the remote, and only if it shows exactly the certificate it was paired with. Decided at once:
            // no question is asked while the connection waits.
            if (isRemote(Uri.parse(error.getUrl())) && pinMatches(error.getCertificate())) {
                handler.proceed();
            } else {
                handler.cancel();
                fail(BAD_CERT, false);
            }
        }

        @Override
        public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            // The page's process was killed or crashed: this WebView is dead. Make a new one and wait for a tap.
            // Returning true keeps the app alive.
            newWebView();
            failed = true;
            show("The page stopped.", remote != null);
            return true;
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            return !isRemote(request.getUrl());   // true = the navigation is dropped
        }

        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            Uri u = request.getUrl();
            if (isRemote(u) || "about".equals(u.getScheme())) {
                return null;                      // let the WebView load it
            }
            // Anything else (another address, plain http) gets an empty local answer: nothing is sent.
            return new WebResourceResponse("text/plain", "utf-8", 403, "Blocked", null, new ByteArrayInputStream(new byte[0]));
        }

        @Override
        public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse response) {
            // The remote answers the same empty 404 to everything it refuses, and counts each one: five lock this phone
            // out for five minutes. So the app never asks again by itself.
            if (request.isForMainFrame() && !failed) {
                fail(PAIR_AGAIN, false);
            }
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame() && !failed) {   // remote switched off, other Wi-Fi
                fail(UNREACHABLE + "\n\n(" + error.getErrorCode() + ")", true);
            }
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            if (failed || !isRemote(Uri.parse(url))) {
                return;
            }
            // A certificate the phone trusts by itself never reaches onReceivedSslError, so the pin is checked here too.
            if (!pinMatches(view.getCertificate())) {
                forget();
                fail(BAD_CERT, false);
                return;
            }
            Link link = pairing;
            if (link != null) {                   // the owner page arrived, so the cookie is set
                pairing = null;
                getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString("host", link.host).putInt("port", link.port)
                        .putString("token", link.token).putString("pin", link.pin).apply();
                CookieManager.getInstance().flush();
                open();                           // from now on only the plain remote is ever loaded
            } else {
                view.clearHistory();              // the owner address does not stay in the back list
            }
        }
    }

    // ---------------------------------------------------------------- phone volume keys drive the TV

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {   // sees every key before any view does
        int code = event.getKeyCode();
        boolean volume = code == KeyEvent.KEYCODE_VOLUME_UP || code == KeyEvent.KEYCODE_VOLUME_DOWN;
        if (!volume || remote == null || failed || pairing != null) {
            return super.dispatchKeyEvent(event);
        }
        // Same as a tap on the page's own Vol+ or Vol- button. Held down, the phone repeats the key:
        // one step for the first press and one for every fourth repeat.
        if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() % 4 == 0) {
            web.evaluateJavascript(code == KeyEvent.KEYCODE_VOLUME_UP
                    ? "typeof k==='function'&&k('Vol+')" : "typeof k==='function'&&k('Vol-')", null);
        }
        return true;                                    // consumed: the phone's own volume does not change
    }
}
