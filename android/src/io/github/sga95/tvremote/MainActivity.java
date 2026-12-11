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
import android.os.SystemClock;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.CookieManager;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.SslErrorHandler;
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
            + "The pairing lasts 90 days, or the remote got new secrets. Open the owner page of the remote "
            + "in the browser of this phone (reload it if it is already open) and tap \"Open in the app\".";
    private static final String LINK_REFUSED = "The remote did not accept this pairing link: it may be old or already used.\n\n"
            + "Reload the owner page of the remote in the browser of this phone and tap \"Open in the app\" again.";
    private static final String BAD_LINK = "This is not a pairing link of the remote. Nothing was changed.";
    private static final String BAD_CERT = "The remote answered with a different certificate than the one it was paired with";
    private static final String BAD_CERT_NEXT = "\n\nIf you made a new certificate on the remote, open its owner page in the browser "
            + "of this phone (reload it if it is already open) and tap \"Open in the app\". If you did not, another device may be "
            + "answering at that address.";
    private static final String UNREACHABLE = "The remote does not answer. Is this phone on the home Wi-Fi, and is the remote running?";
    private static final String COOKIE_STAYED = "The app could not remove the cookie an earlier pairing left for this address, "
            + "so the pairing was not started and nothing was sent.";

    private static final String KEPT = "\n\nThe earlier pairing was kept.";
    private static final String TRY_AGAIN = "Try again";
    private static final String OPEN_REMOTE = "Open the remote";

    private static final String PREFS = "remote";
    private static final int BACKGROUND = 0xff0a0a0f;   // the page's own background colour
    private static final int WAIT_MS = 15000;           // how long the app waits for the page before it says so

    // What is on screen.
    private static final int MESSAGE = 0;   // a plain message, nothing is being loaded
    private static final int WAITING = 1;   // "Connecting..." or "Pairing...": a load is on its way
    private static final int PAGE = 2;      // the page of the remote

    /** What the app keeps about the remote. Immutable, so the WebView worker threads can read it safely. */
    private static final class Remote {
        final String host;
        final int port;
        final String token;
        final byte[] pin;   // SHA-256 of the server certificate in DER form
        final String path;  // "/" and the one secret the WebView may ask for: the pairing ticket while pairing, the token afterwards

        Remote(String host, int port, String token, String pinHex, String secret) {
            this.host = host;
            this.port = port;
            this.token = token;
            this.path = "/" + secret;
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
    private Button saved;             // under "Try again" for a pairing: opens the remote this phone already has
    private Link pairing;             // not null while the pairing address is being opened, once
    private Link again;               // a pairing that got no answer: "Try again" repeats it. In memory only.
    private AlertDialog asking;       // the question about a pairing link, while it is on screen
    private int screen = MESSAGE;
    private boolean started;          // the app is on screen
    private boolean reopen;           // the page stopped while the app was in the background: open it at the next start
    private long reopened = -60000;   // when the app last opened the page again by itself
    private final Runnable tooLong = () -> {
        if (screen == WAITING) {
            fail(UNREACHABLE + "\n\n(no answer in " + WAIT_MS / 1000 + " s)", true);
        }
    };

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
        retry.setOnClickListener(view -> {
            Link link = again;
            if (link != null) {
                pair(link);
            } else {
                newWebView();   // whatever the failed load still reports is ignored
                open();
            }
        });
        panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setGravity(Gravity.CENTER);
        panel.setPadding(64, 64, 64, 64);
        panel.addView(note, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        LinearLayout.LayoutParams below = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        below.topMargin = 48;
        panel.addView(retry, below);
        saved = new Button(this);
        saved.setText(OPEN_REMOTE);
        saved.setOnClickListener(view -> {
            newWebView();
            open();                                   // forgets the link that got no answer
        });
        LinearLayout.LayoutParams under = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        under.topMargin = 24;
        panel.addView(saved, under);
        root.addView(panel, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(root);
        newWebView();
        remote = load();
        open();
        // Android keeps the link that started the app in its own record of the app. When the screen is rebuilt, or the
        // app is opened again from the recent apps, that is an old link: it is not offered a second time.
        if (state == null) {
            offerPairing(getIntent());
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
        // Forget every earlier "this certificate is fine": the WebView keeps them for all its pages, and with one left
        // from a pairing that failed it would go on to that certificate again without asking the app.
        web.clearSslPreferences();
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
        web.setVisibility(View.INVISIBLE);            // shown once its page has arrived
        root.addView(web, 0, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    @Override
    protected void onNewIntent(Intent intent) {   // launchMode singleTask: a link tapped while the app is open lands here
        super.onNewIntent(intent);
        offerPairing(intent);
    }

    @Override
    protected void onStart() {
        super.onStart();
        started = true;
        web.resumeTimers();
        web.onResume();
        if (reopen) {
            reopened = SystemClock.elapsedRealtime();
            open();
        } else if (screen == WAITING) {
            root.postDelayed(tooLong, WAIT_MS);   // the wait counts only while the app is on screen
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush();   // write the pairing cookie to storage now
    }

    @Override
    protected void onStop() {
        started = false;
        root.removeCallbacks(tooLong);
        web.onPause();
        web.pauseTimers();   // the page's timers stop: off the screen it no longer asks the remote every 20 seconds
        super.onStop();
    }

    @Override
    protected void onDestroy() {
        root.removeCallbacks(tooLong);
        root.removeView(web);
        web.destroy();
        super.onDestroy();
    }

    // ---------------------------------------------------------------- pairing

    /** Any app can send a sga95-tvremote link, so nothing happens without a tap on "Pair". */
    private void offerPairing(Intent intent) {
        Uri uri = intent == null ? null : intent.getData();
        if (uri == null || !Intent.ACTION_VIEW.equals(intent.getAction())
                || (intent.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0) {   // from the recent apps: an old link
            return;
        }
        setIntent(new Intent(Intent.ACTION_MAIN));   // forget the link: a rebuilt screen must not offer it again
        if (asking != null && asking.isShowing()) {
            return;   // one question at a time: a second link cannot slip a new question under a finger on the first
        }
        final Link link = Link.parse(uri.toString());
        if (link == null) {
            asking = new AlertDialog.Builder(this).setMessage(BAD_LINK).setPositiveButton("OK", null).show();
        } else {
            // Few people know the address of their remote by heart, so the question says when the link is for
            // another address or another certificate than the pairing this phone has now.
            SharedPreferences p = getSharedPreferences(PREFS, MODE_PRIVATE);
            String host = p.getString("host", null);
            int port = p.getInt("port", 0);
            boolean other = host != null && !link.sameAs(host, port, p.getString("pin", null));
            asking = new AlertDialog.Builder(this)
                    .setTitle("Pair with this remote?")
                    .setMessage(link.host + ":" + link.port + "\n\nPair only if you just tapped \"Open in the app\" "
                            + "on the owner page of your own remote. " + (other
                            ? "This phone is paired with " + host + ":" + port + " now. The link is for another address or "
                            + "another certificate: go on only if you changed the remote yourself."
                            : "This replaces any earlier pairing."))   // the secrets are never shown
                    .setNegativeButton("Cancel", null)
                    .setPositiveButton("Pair", (dialog, which) -> pair(link))
                    .show();
            // Android 10 and 11 let another app's window drawn on top pass a tap through to "Pair": such a tap does not count.
            asking.getButton(AlertDialog.BUTTON_POSITIVE).setFilterTouchesWhenObscured(true);
        }
    }

    /**
     * Open the pairing address, once. The pairing saved before stays as it is until the remote has answered, unless the
     * link is for its address with another port or certificate: then its cookie goes, and that pairing with it.
     */
    private void pair(Link link) {
        Remote r = new Remote(link.host, link.port, link.token, link.pin, link.admin);
        // Whoever wrote the link chose the certificate the app will accept. So a cookie this phone holds for that address
        // goes out with the pairing address only if the link is for exactly the pairing saved now.
        SharedPreferences p = getSharedPreferences(PREFS, MODE_PRIVATE);
        String host = p.getString("host", null);
        if (!link.sameAs(host, p.getInt("port", 0), p.getString("pin", null))) {
            if (!forgetCookies(r.origin() + r.path)) {
                asking = new AlertDialog.Builder(this).setMessage(COOKIE_STAYED).setPositiveButton("OK", null).show();
                return;
            }
            if (link.host.equals(host)) {
                p.edit().clear().apply();             // that pairing just lost its cookie: the remote would refuse it now
            }
        }
        again = null;
        newWebView();                                 // whatever the page behind the question still reports is ignored
        remote = r;                                   // in memory only until the remote has answered
        pairing = link;
        // The pairing address is never written anywhere: the remote answers it with the pairing cookie.
        start(r.origin() + r.path, "Pairing...");
    }

    /** Removes every cookie that would go out to this address. True when none is left. */
    private static boolean forgetCookies(String url) {
        CookieManager c = CookieManager.getInstance();
        String all = c.getCookie(url);
        if (all == null || all.isEmpty()) {
            return true;
        }
        for (String one : all.split(";")) {
            // An expired cookie of the same name and path removes the one there. The remote sets its cookie on Path=/.
            c.setCookie(url, one.split("=", 2)[0].trim() + "=; Max-Age=0; Path=/; Secure; HttpOnly");
        }
        c.flush();
        String left = c.getCookie(url);
        return left == null || left.isEmpty();
    }

    private Remote load() {
        SharedPreferences p = getSharedPreferences(PREFS, MODE_PRIVATE);
        String host = p.getString("host", null);
        String token = p.getString("token", null);
        String pin = p.getString("pin", null);
        if (host == null || token == null || pin == null || !pin.matches("[0-9a-f]{64}")) {
            return null;
        }
        return new Remote(host, p.getInt("port", 0), token, pin, token);
    }

    /** Load the remote. Never called by the app on its own after a refusal. */
    private void open() {
        Remote r = remote;
        again = null;
        if (r == null) {
            screen = MESSAGE;
            show(NOT_PAIRED, null);
            return;
        }
        start(r.origin() + r.path, "Connecting...");
    }

    /** The page stays hidden behind the text until it has arrived, and the wait has an end. */
    private void start(String url, String text) {
        screen = WAITING;
        reopen = false;
        show(text, null);
        root.removeCallbacks(tooLong);
        if (started) {
            root.postDelayed(tooLong, WAIT_MS);
        }
        web.loadUrl(url);
    }

    /** text null = show the page; otherwise a plain native message instead of it. button null = no button under it. */
    private void show(String text, String button) {
        note.setText(text == null ? "" : text);
        retry.setText(button == null ? "" : button);
        retry.setVisibility(button == null ? View.GONE : View.VISIBLE);
        saved.setVisibility(text != null && again != null && remote != null ? View.VISIBLE : View.GONE);
        panel.setVisibility(text == null ? View.GONE : View.VISIBLE);
        web.setVisibility(text == null ? View.VISIBLE : View.INVISIBLE);
    }

    /** The load failed: say why, and stop. A pairing that did not get through leaves the one saved before as it was. */
    private void fail(String text, boolean canRetry) {
        if (screen == MESSAGE) {
            return;                                   // one message for one load
        }
        screen = MESSAGE;
        root.removeCallbacks(tooLong);
        String button = canRetry ? TRY_AGAIN : null;
        Link link = pairing;
        if (link != null) {
            pairing = null;
            remote = load();                          // back to the pairing saved before, if there is one
            if (canRetry) {
                again = link;                         // "Try again" asks the pairing address once more
            }
            if (remote != null) {
                text += KEPT;                         // with "Try again" a second button opens it, see show()
                if (!canRetry) {
                    button = OPEN_REMOTE;             // nothing to repeat: the one button opens the remote this phone has
                }
            }
        }
        web.stopLoading();
        web.loadUrl("about:blank");                   // nothing of the remote stays behind the message, and its page stops asking
        show(text, button);
    }

    // ---------------------------------------------------------------- the only address the WebView may reach

    /** True for an address on the remote and under the one secret in use. Nothing else is ever asked for. */
    private boolean isRemote(Uri u) {
        Remote r = remote;
        if (r == null || u == null || !"https".equals(u.getScheme()) || !r.host.equals(u.getHost())
                || (u.getPort() == -1 ? 443 : u.getPort()) != r.port) {   // an address on port 443 is written without it
            return false;
        }
        String path = u.getPath();
        return path != null && (path.equals(r.path) || path.startsWith(r.path + "/"));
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
        // Every load that starts with a tap gets a new WebView, so "view != web" means: a report of an old load.

        @Override
        public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
            // The remote's own certificate is not signed by anyone the phone knows, so every first connection lands here.
            // Go on only to the remote, and only if it shows exactly the certificate it was paired with. Decided at once:
            // no question is asked while the connection waits.
            if (view == web && screen != MESSAGE && isRemote(Uri.parse(error.getUrl())) && pinMatches(error.getCertificate())) {
                handler.proceed();
                return;
            }
            handler.cancel();
            if (view == web) {
                // The pairing is kept: on another Wi-Fi a different device may simply sit at the same address.
                fail(BAD_CERT + ", so nothing was sent to it." + BAD_CERT_NEXT, pairing == null);
            }
        }

        @Override
        public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            // The page's process was killed (Android does that to apps in the background) or crashed: this WebView is
            // dead. Returning true keeps the app alive.
            if (view != web) {
                return true;
            }
            boolean page = screen == PAGE;
            long now = SystemClock.elapsedRealtime();
            newWebView();
            if (page && now - reopened > 60000) {     // open the page again without a tap, but never in a loop
                reopened = now;
                if (started) {
                    open();
                } else {
                    screen = MESSAGE;
                    show("Connecting...", null);
                    reopen = true;                    // opened at the next start, not now
                }
            } else {
                fail("The page stopped.", true);
            }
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
            // Anything else (another address, plain http, an address on the remote outside the secret) gets an empty
            // local answer: nothing is sent, so nothing can be counted by the remote as a refusal.
            return new WebResourceResponse("text/plain", "utf-8", 403, "Blocked", null, new ByteArrayInputStream(new byte[0]));
        }

        @Override
        public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse response) {
            // The remote answers the same empty 404 to everything it refuses, and counts each one: five lock this phone
            // out for five minutes. So the app never asks again by itself. The page asks the remote every 20 seconds:
            // once the pairing has ended those are refusals too, so the first one stops the page.
            Remote r = remote;
            Uri u = request.getUrl();
            if (view != web || r == null || !isRemote(u)) {
                return;
            }
            if (request.isForMainFrame() || (response.getStatusCode() == 404 && (r.path + "/link").equals(u.getPath()))) {
                fail(pairing != null ? LINK_REFUSED : PAIR_AGAIN, false);
            }
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (view == web && request.isForMainFrame()) {   // remote switched off, other Wi-Fi
                // The number tells which rule stopped the load, so one photo of this screen is enough to find out.
                fail(UNREACHABLE + "\n\n(" + error.getErrorCode() + ")", true);
            }
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            Remote r = remote;
            Uri u = Uri.parse(url);
            if (view != web || screen != WAITING || r == null || !isRemote(u) || !r.path.equals(u.getPath())) {
                return;                           // not the page the app is waiting for
            }
            // A certificate the phone trusts by itself never reaches onReceivedSslError, so the pin is checked here too.
            // By now the request has been sent, so this message does not say that nothing was.
            if (!pinMatches(view.getCertificate())) {
                fail(BAD_CERT + "." + BAD_CERT_NEXT, pairing == null);
                return;
            }
            Link link = pairing;
            if (link != null) {                   // the pairing answer arrived, so the cookie is set: only now is the pairing saved
                pairing = null;
                getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString("host", link.host).putInt("port", link.port)
                        .putString("token", link.token).putString("pin", link.pin).apply();
                CookieManager.getInstance().flush();
                remote = new Remote(link.host, link.port, link.token, link.pin, link.token);
                open();                           // from now on only the plain remote is ever loaded
            } else {
                root.removeCallbacks(tooLong);
                view.clearHistory();              // once the remote is shown, the pairing address is not in the back list
                screen = PAGE;
                show(null, null);
            }
        }
    }

    // ---------------------------------------------------------------- phone volume keys drive the TV

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {   // sees every key before any view does
        int code = event.getKeyCode();
        boolean volume = code == KeyEvent.KEYCODE_VOLUME_UP || code == KeyEvent.KEYCODE_VOLUME_DOWN;
        if (!volume || screen != PAGE) {   // while a message or the wait is on screen the keys stay with the phone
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
