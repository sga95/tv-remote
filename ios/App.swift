// SPDX-License-Identifier: AGPL-3.0-or-later
// The whole app: one screen that shows the page the remote already serves, and nothing else.
// Apple's own frameworks only, no library. It talks to one address: the remote it was paired with.
import Security
import UIKit
import WebKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication,
                     didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil) -> Bool {
        // The Keychain outlives the app. A pairing left there by an earlier install has lost its cookie, so it is
        // removed at the first start of a new install. Only on an unlocked phone: on a locked one the mark of an
        // earlier start may not be readable, and a good pairing would be taken for an old one.
        if application.isProtectedDataAvailable, !UserDefaults.standard.bool(forKey: "installed") {
            Store.clear()
            UserDefaults.standard.set(true, forKey: "installed")
        }
        return true
    }

    func application(_ application: UIApplication, configurationForConnecting connectingSceneSession: UISceneSession,
                     options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let configuration = UISceneConfiguration(name: "Default", sessionRole: connectingSceneSession.role)
        configuration.delegateClass = SceneDelegate.self
        return configuration
    }
}

@objc(SceneDelegate)   // the same plain name as in Info.plist
final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    private let remote = RemoteViewController()

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard let windowScene = scene as? UIWindowScene else { return }
        let window = UIWindow(windowScene: windowScene)
        window.rootViewController = remote
        window.makeKeyAndVisible()
        self.window = window
        if let url = connectionOptions.urlContexts.first?.url {   // the app was started by the pairing link
            DispatchQueue.main.async { self.remote.offer(url.absoluteString) }
        }
    }

    func scene(_ scene: UIScene, openURLContexts URLContexts: Set<UIOpenURLContext>) {   // the link was tapped while the app was open
        if let url = URLContexts.first?.url { remote.offer(url.absoluteString) }
    }

    func sceneDidEnterBackground(_ scene: UIScene) { remote.left() }

    // Not sceneWillEnterForeground: a web view made before the app is in front may be taken for one in the background.
    func sceneDidBecomeActive(_ scene: UIScene) { remote.back() }
}

final class RemoteViewController: UIViewController, WKNavigationDelegate, WKUIDelegate {
    private static let notPaired = "This phone is not paired with the remote.\n\n"
        + "Open the owner page of the remote in the browser of this phone and tap \"Open in the app\"."
    private static let pairAgain = "The remote did not accept this phone.\n\n"
        + "The pairing lasts 90 days, or the remote got new secrets. Open the owner page of the remote "
        + "in the browser of this phone (reload it if it is already open) and tap \"Open in the app\"."
    private static let linkRefused = "The remote did not accept this pairing link: it may be old or already used.\n\n"
        + "Reload the owner page of the remote in the browser of this phone and tap \"Open in the app\" again."
    private static let badLink = "This is not a pairing link of the remote. Nothing was changed."
    private static let badCertificate = "The remote answered with a different certificate than the one it was paired with, "
        + "so nothing was sent to it.\n\nIf you made a new certificate on the remote, open its owner page in the browser "
        + "of this phone (reload it if it is already open) and tap \"Open in the app\". If you did not, another device "
        + "may be answering at that address."
    private static let unreachable = "The remote does not answer. Is this phone on the home Wi-Fi, and is the remote running?\n\n"
        + "If the iPhone asked whether this app may find devices on your local network, allow it "
        + "(Settings, Privacy & Security, Local Network), then try again."
    private static let cookieStayed = "The app could not remove the cookie an earlier pairing left for this address, "
        + "so the pairing was not started and nothing was sent."
    private static let kept = "\n\nThe earlier pairing was kept."
    private static let tryAgain = "Try again"
    private static let openTheRemote = "Open the remote"
    private static let wait = 15   // seconds the app waits for the page before it says so

    private enum Screen {
        case message   // a plain message, nothing is being loaded
        case waiting   // "Connecting..." or "Pairing...": a load is on its way
        case page      // the page of the remote
    }

    private let pageColor = UIColor(red: 10 / 255, green: 10 / 255, blue: 15 / 255, alpha: 1)   // the page's own background
    private let note = UILabel()
    private let retry = UIButton(type: .system)
    private let saved = UIButton(type: .system)   // under "Try again" for a pairing: opens the remote this phone already has
    private let paste = UIButton(type: .system)
    private let panel = UIStackView()
    private var webView: WKWebView?
    private var screen = Screen.message
    private var pairing: Pairing? = Store.load()
    private var pending: PairLink?        // not nil while the pairing address is being opened, once
    private var again: PairLink?          // a pairing that got no answer: "Try again" repeats it. In memory only.
    private var wrongCertificate = false  // the remote showed another certificate during the current load
    private var away: Date?               // since when the app is off the screen
    private var reopen = false            // the page stopped while the app was off the screen: open it when it is back
    private var reopened = Date.distantPast   // when the app last opened the page again by itself

    override var preferredStatusBarStyle: UIStatusBarStyle { .lightContent }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = pageColor
        note.numberOfLines = 0
        note.textAlignment = .center
        note.textColor = UIColor(white: 0.92, alpha: 1)
        // The text follows the size chosen in Settings up to a limit, a lower one on a short screen. Where the room is
        // still short the text gives way (it is cut at the end): the buttons keep their size.
        let limit: CGFloat = view.bounds.height < 600 ? 17 : 22
        note.font = UIFont.systemFont(ofSize: min(UIFont.preferredFont(forTextStyle: .body).pointSize, limit))
        note.setContentCompressionResistancePriority(.defaultLow, for: .vertical)
        retry.addTarget(self, action: #selector(retryTapped), for: .touchUpInside)
        saved.setTitle(Self.openTheRemote, for: .normal)
        saved.addTarget(self, action: #selector(savedTapped), for: .touchUpInside)
        paste.setTitle("Paste the pairing link", for: .normal)
        paste.addTarget(self, action: #selector(pasteLink), for: .touchUpInside)
        panel.axis = .vertical
        panel.spacing = 24
        panel.alignment = .center
        panel.translatesAutoresizingMaskIntoConstraints = false
        panel.addArrangedSubview(note)
        panel.addArrangedSubview(retry)
        panel.addArrangedSubview(saved)
        panel.addArrangedSubview(paste)
        view.addSubview(panel)
        NSLayoutConstraint.activate([
            panel.centerYAnchor.constraint(equalTo: view.safeAreaLayoutGuide.centerYAnchor),
            panel.topAnchor.constraint(greaterThanOrEqualTo: view.safeAreaLayoutGuide.topAnchor, constant: 16),
            panel.bottomAnchor.constraint(lessThanOrEqualTo: view.safeAreaLayoutGuide.bottomAnchor, constant: -16),
            panel.leadingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.leadingAnchor, constant: 32),
            panel.trailingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.trailingAnchor, constant: -32),
        ])
        openRemote()
        if !UIAccessibility.isReduceMotionEnabled {   // the remote loads behind the opening animation, see Intro.swift
            let intro = IntroView(background: pageColor)
            intro.frame = view.bounds
            intro.autoresizingMask = [.flexibleWidth, .flexibleHeight]
            view.addSubview(intro)
            intro.play()
        }
    }

    // MARK: the web view

    /// A fresh web view. The old one is thrown away, so nothing of an earlier page (or of the pairing address) stays in memory.
    private func newWebView() -> WKWebView {
        webView?.navigationDelegate = nil
        webView?.uiDelegate = nil
        webView?.stopLoading()
        webView?.removeFromSuperview()
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = WKWebsiteDataStore.default()            // on the phone's disk: keeps the pairing cookie
        configuration.preferences.isFraudulentWebsiteWarningEnabled = false      // no address is handed to Safe Browsing
        configuration.preferences.javaScriptCanOpenWindowsAutomatically = false
        let web = WKWebView(frame: view.bounds, configuration: configuration)
        web.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        web.navigationDelegate = self
        web.uiDelegate = self
        web.allowsLinkPreview = false
        web.allowsBackForwardNavigationGestures = false
        web.isOpaque = false
        web.backgroundColor = pageColor
        web.scrollView.backgroundColor = pageColor
        web.scrollView.contentInsetAdjustmentBehavior = .never   // the page keeps clear of the notch by itself
        web.scrollView.bounces = false
        web.isHidden = true
        view.insertSubview(web, belowSubview: panel)
        webView = web
        return web
    }

    /// text nil = show the page; otherwise a plain message instead of it. button nil = no button under it.
    private func show(_ text: String?, button: String? = nil) {
        note.text = text
        panel.isHidden = text == nil
        retry.setTitle(button, for: .normal)
        retry.isHidden = button == nil
        saved.isHidden = text == nil || again == nil || pairing == nil
        paste.isHidden = text == nil || screen == .waiting
        webView?.isHidden = text != nil
    }

    /// Load the remote. Never called by the app on its own after a refusal.
    private func openRemote() {
        again = nil
        guard let pairing = pairing, let url = Logic.url(pairing, secret: pairing.token) else {
            screen = .message
            show(Self.notPaired)
            return
        }
        start(url, "Connecting...")
    }

    /// The page stays hidden behind the text until it has arrived, and the wait has an end.
    /// With forgetting, the cookies of that address are removed first.
    private func start(_ url: URL, _ text: String, forgetting host: String? = nil) {
        screen = .waiting
        reopen = false
        wrongCertificate = false
        let web = newWebView()
        show(text)
        NSObject.cancelPreviousPerformRequests(withTarget: self, selector: #selector(tooLong), object: nil)
        if away == nil {
            perform(#selector(tooLong), with: nil, afterDelay: TimeInterval(Self.wait))
        }
        if let host = host {
            forgetCookies(of: host, then: url, in: web, rounds: 20)
        } else {
            web.load(URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData))
        }
    }

    /// The cookies of this address are removed one at a time, then the address is opened: none of them goes out with it.
    /// At most 20 rounds, so a cookie that does not go cannot keep the app in a loop: then nothing is opened.
    private func forgetCookies(of host: String, then url: URL, in web: WKWebView, rounds: Int) {
        WKWebsiteDataStore.default().httpCookieStore.getAllCookies { [weak self] cookies in
            guard let self = self, web === self.webView else { return }   // another load has started since
            guard let cookie = cookies.first(where: { $0.domain == host || $0.domain == "." + host }) else {
                web.load(URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData))
                return
            }
            guard rounds > 0 else {
                self.fail(Self.cookieStayed, canRetry: false)
                return
            }
            WKWebsiteDataStore.default().httpCookieStore.delete(cookie) { [weak self] in
                self?.forgetCookies(of: host, then: url, in: web, rounds: rounds - 1)
            }
        }
    }

    @objc private func tooLong() {
        guard screen == .waiting else { return }
        fail(Self.unreachable + "\n\n(no answer in \(Self.wait) s)", canRetry: true)
    }

    @objc private func savedTapped() {
        openRemote()   // forgets the link that got no answer
    }

    @objc private func retryTapped() {
        if let link = again {
            pair(link)
        } else {
            openRemote()
        }
    }

    /// The load failed: say why, and stop. A pairing that did not get through leaves the one saved before as it was.
    private func fail(_ text: String, canRetry: Bool) {
        guard screen != .message else { return }   // one message for one load
        screen = .message
        NSObject.cancelPreviousPerformRequests(withTarget: self, selector: #selector(tooLong), object: nil)
        var text = text
        var button: String? = canRetry ? Self.tryAgain : nil
        if let link = pending {
            pending = nil
            pairing = Store.load()   // back to the pairing saved before, if there is one
            if canRetry { again = link }      // "Try again" asks the pairing address once more
            if pairing != nil {
                text += Self.kept             // with "Try again" a second button opens it, see show()
                if !canRetry { button = Self.openTheRemote }   // nothing to repeat: the one button opens the remote this phone has
            }
        }
        _ = newWebView()   // nothing of the remote stays behind the message, and its page stops asking
        show(text, button: button)
    }

    // MARK: leaving and coming back

    /// The app left the screen.
    func left() {
        away = Date()
        NSObject.cancelPreviousPerformRequests(withTarget: self, selector: #selector(tooLong), object: nil)
    }

    /// The app is on screen again.
    func back() {
        guard let since = away else { return }
        away = nil
        switch screen {
        case .waiting:
            perform(#selector(tooLong), with: nil, afterDelay: TimeInterval(Self.wait))   // the wait counts only on screen
        case .page:
            // After a long time away the pairing may have ended. The page would then ask the remote every 20 seconds and
            // be refused each time, until the remote locks this phone out. One fresh load finds out with one request.
            if reopen { reopened = Date() }
            if reopen || Date().timeIntervalSince(since) > 600 {
                openRemote()
            }
        case .message:
            break
        }
    }

    // MARK: pairing

    /// Any app can open a sga95-tvremote link, so nothing happens without a tap on "Pair".
    func offer(_ text: String) {
        guard presentedViewController == nil else { return }
        guard let link = Logic.parse(text) else {
            let alert = UIAlertController(title: nil, message: Self.badLink, preferredStyle: .alert)
            alert.addAction(UIAlertAction(title: "OK", style: .default, handler: nil))
            present(alert, animated: true)
            return
        }
        // Few people know the address of their remote by heart, so the question says when the link is for
        // another address or another certificate than the pairing this phone has now.
        var last = "This replaces any earlier pairing."
        if let saved = Store.load(), !Logic.same(link.pairing, as: saved) {
            last = "This phone is paired with \(saved.host):\(saved.port) now. The link is for another address or "
                + "another certificate: go on only if you changed the remote yourself."
        }
        let message = "\(link.pairing.host):\(link.pairing.port)\n\nPair only if you just tapped \"Open in the app\" "
            + "on the owner page of your own remote. " + last   // the secrets are never shown
        let alert = UIAlertController(title: "Pair with this remote?", message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "Cancel", style: .cancel, handler: nil))
        alert.addAction(UIAlertAction(title: "Pair", style: .default) { [weak self] _ in self?.pair(link) })
        present(alert, animated: true)
    }

    /// A second way in, for a browser that does not open the link: copy the link on the owner page, then paste it here.
    @objc private func pasteLink() {
        let text = (UIPasteboard.general.string ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        if Logic.parse(text) != nil {
            UIPasteboard.general.items = []   // the link holds secrets: once read, it does not stay in the clipboard
        }
        offer(text)
    }

    /// Open the pairing address, once. The pairing saved before stays as it is until the remote has answered, unless the
    /// link is for its address with another port or certificate: then its cookie goes, and that pairing with it.
    private func pair(_ link: PairLink) {
        guard let pairingAddress = Logic.url(link.pairing, secret: link.admin) else { return }
        // Whoever wrote the link chose the certificate the app will accept. So a cookie this phone holds for that address
        // goes out with the pairing address only if the link is for exactly the pairing saved now.
        let saved = Store.load()
        let keep = Logic.same(link.pairing, as: saved)
        if !keep, saved?.host == link.pairing.host {
            Store.clear()        // that pairing loses its cookie below: the remote would refuse it now
        }
        again = nil
        pairing = link.pairing   // in memory only until the remote has answered
        pending = link
        // The pairing address is never written anywhere: the remote answers it with the pairing cookie.
        // Its page stays hidden: the answer to a pairing is never shown in the app.
        start(pairingAddress, "Pairing...", forgetting: keep ? nil : link.pairing.host)
    }

    // MARK: WKNavigationDelegate

    func webView(_ webView: WKWebView, didReceive challenge: URLAuthenticationChallenge,
                 completionHandler: @escaping @MainActor @Sendable (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        // The remote's own certificate is not signed by anyone the phone knows. Go on only to the remote, and only if it
        // shows exactly the certificate it was paired with. Decided at once: no question is asked while the connection waits.
        let space = challenge.protectionSpace
        guard space.authenticationMethod == NSURLAuthenticationMethodServerTrust,
              let pairing = pairing, space.host == pairing.host, space.port == pairing.port,
              let trust = space.serverTrust,
              let chain = SecTrustCopyCertificateChain(trust) as? [SecCertificate],
              let leaf = chain.first,
              Logic.pin(ofDER: SecCertificateCopyData(leaf) as Data) == pairing.pin
        else {
            wrongCertificate = challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust
            completionHandler(.cancelAuthenticationChallenge, nil)
            return
        }
        completionHandler(.useCredential, URLCredential(trust: trust))
    }

    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction,
                 decisionHandler: @escaping @MainActor @Sendable (WKNavigationActionPolicy) -> Void) {
        // The page may only ever be the remote. No new windows, no other address.
        guard let pairing = pairing, let url = navigationAction.request.url,
              navigationAction.targetFrame != nil, Logic.isRemote(url, pairing)
        else {
            decisionHandler(.cancel)
            return
        }
        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, decidePolicyFor navigationResponse: WKNavigationResponse,
                 decisionHandler: @escaping @MainActor @Sendable (WKNavigationResponsePolicy) -> Void) {
        // The remote answers the same empty 404 to everything it refuses, and counts each one: five lock this phone
        // out for five minutes. So the app never asks again by itself.
        if navigationResponse.isForMainFrame,
           let answer = navigationResponse.response as? HTTPURLResponse, answer.statusCode != 200 {
            decisionHandler(.cancel)
            fail(pending != nil ? Self.linkRefused : Self.pairAgain, canRetry: false)
            return
        }
        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard screen == .waiting else { return }
        NSObject.cancelPreviousPerformRequests(withTarget: self, selector: #selector(tooLong), object: nil)
        guard let link = pending else {
            screen = .page
            show(nil)
            return
        }
        // The pairing answer arrived, so the cookie is set: only now is the pairing saved.
        if !Store.save(link.pairing) {
            fail("The pairing could not be saved on this phone.", canRetry: false)   // goes back to the one saved before
            return
        }
        pending = nil
        UserDefaults.standard.set(true, forKey: "installed")   // a pairing saved by this install is never taken for an old one
        openRemote()             // a new web view: from now on only the plain remote is ever loaded
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: any Error) {
        loadFailed(error)
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: any Error) {
        loadFailed(error)
    }

    private func loadFailed(_ error: any Error) {
        if wrongCertificate {
            // The pairing is kept: on another Wi-Fi a different device may simply sit at the same address.
            fail(Self.badCertificate, canRetry: pending == nil)
        } else {
            // The number tells which rule stopped the load, so one photo of this screen is enough to find out.
            fail(Self.unreachable + "\n\n(\((error as NSError).domain) \((error as NSError).code))", canRetry: true)
        }
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        // iOS stops the page's process when it wants the memory, mostly while the app is off the screen.
        let now = Date()
        if screen == .page, now.timeIntervalSince(reopened) > 60 {   // open the page again without a tap, but never in a loop
            reopened = now
            if away == nil {
                openRemote()
            } else {
                reopen = true
            }
        } else {
            fail("The page stopped.", canRetry: true)
        }
    }

    // MARK: WKUIDelegate: the page asks "are you sure?" before "Clean restart"

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping @MainActor @Sendable (Bool) -> Void) {
        guard presentedViewController == nil, view.window != nil else {   // the question cannot be shown: the answer is no
            completionHandler(false)
            return
        }
        let alert = UIAlertController(title: nil, message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "Cancel", style: .cancel) { _ in completionHandler(false) })
        alert.addAction(UIAlertAction(title: "OK", style: .default) { _ in completionHandler(true) })
        present(alert, animated: true)
    }
}

/// The pairing is kept in the phone's Keychain, marked "this device only": it is not part of a backup and does not move to another phone.
enum Store {
    private static let item: [String: Any] = [kSecClass as String: kSecClassGenericPassword,
                                              kSecAttrService as String: "tvremote",
                                              kSecAttrAccount as String: "pairing"]

    static func load() -> Pairing? {
        var query = item
        query[kSecReturnData as String] = true
        query[kSecMatchLimit as String] = kSecMatchLimitOne
        var found: CFTypeRef?
        guard SecItemCopyMatching(query as CFDictionary, &found) == errSecSuccess, let data = found as? Data else { return nil }
        return try? JSONDecoder().decode(Pairing.self, from: data)
    }

    static func save(_ pairing: Pairing) -> Bool {
        guard let data = try? JSONEncoder().encode(pairing) else { return false }
        // Changed in place, not removed and written again: if this fails, the pairing saved before is still there.
        let change: [String: Any] = [kSecValueData as String: data]
        let status = SecItemUpdate(item as CFDictionary, change as CFDictionary)
        guard status == errSecItemNotFound else { return status == errSecSuccess }
        var add = item
        add[kSecValueData as String] = data
        add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        return SecItemAdd(add as CFDictionary, nil) == errSecSuccess
    }

    static func clear() {
        SecItemDelete(item as CFDictionary)
    }
}
