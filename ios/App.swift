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
}

final class RemoteViewController: UIViewController, WKNavigationDelegate, WKUIDelegate {
    private static let notPaired = "This phone is not paired with the remote.\n\n"
        + "Open the owner page of the remote in the browser of this phone and tap \"Open in the app\"."
    private static let pairAgain = "The remote did not accept this phone.\n\n"
        + "The pairing lasts 90 days, or the remote got new secrets. "
        + "Open the owner page of the remote in the browser of this phone and tap \"Open in the app\"."
    private static let badLink = "This is not a pairing link of the remote. Nothing was changed."
    private static let badCertificate = "The remote answered with a different certificate than the one it was paired with, "
        + "so nothing was sent to it.\n\nIf you made a new certificate on the remote, open its owner page in the browser "
        + "of this phone and tap \"Open in the app\". If you did not, another device may be answering at that address."
    private static let unreachable = "The remote does not answer. Is this phone on the home Wi-Fi, and is the remote running?"

    private let pageColor = UIColor(red: 10 / 255, green: 10 / 255, blue: 15 / 255, alpha: 1)   // the page's own background
    private let note = UILabel()
    private let retry = UIButton(type: .system)
    private let paste = UIButton(type: .system)
    private let panel = UIStackView()
    private var webView: WKWebView?
    private var pairing: Pairing? = Store.load()
    private var pending: PairLink?        // not nil while the owner address is being opened, once
    private var wrongCertificate = false  // the remote showed another certificate during the current load
    private var failed = false            // the current load ended in an error that is already on screen

    override var preferredStatusBarStyle: UIStatusBarStyle { .lightContent }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = pageColor
        note.numberOfLines = 0
        note.textAlignment = .center
        note.textColor = UIColor(white: 0.92, alpha: 1)
        note.font = UIFont.preferredFont(forTextStyle: .body)
        retry.setTitle("Try again", for: .normal)
        retry.addTarget(self, action: #selector(openRemote), for: .touchUpInside)
        paste.setTitle("Paste the pairing link", for: .normal)
        paste.addTarget(self, action: #selector(pasteLink), for: .touchUpInside)
        panel.axis = .vertical
        panel.spacing = 24
        panel.alignment = .center
        panel.translatesAutoresizingMaskIntoConstraints = false
        panel.addArrangedSubview(note)
        panel.addArrangedSubview(retry)
        panel.addArrangedSubview(paste)
        view.addSubview(panel)
        NSLayoutConstraint.activate([
            panel.centerYAnchor.constraint(equalTo: view.safeAreaLayoutGuide.centerYAnchor),
            panel.leadingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.leadingAnchor, constant: 32),
            panel.trailingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.trailingAnchor, constant: -32),
        ])
        openRemote()
    }

    // MARK: the web view

    /// A fresh web view. The old one is thrown away, so nothing of an earlier page (or of the owner address) stays in memory.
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

    /// nil = show the page; otherwise a plain message instead of it.
    private func show(_ text: String?, canRetry: Bool = false) {
        note.text = text
        panel.isHidden = text == nil
        retry.isHidden = !canRetry
        paste.isHidden = text == nil || pending != nil
        webView?.isHidden = text != nil
    }

    /// Load the remote. Called at start and by "Try again", never by the app on its own after a refusal.
    @objc private func openRemote() {
        guard let pairing = pairing, let url = Logic.url(pairing, secret: pairing.token) else {
            show(Self.notPaired)
            return
        }
        failed = false
        wrongCertificate = false
        let web = newWebView()
        show(nil)
        web.load(URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData))
    }

    /// The load failed: say why, and stop. A refused pairing leaves the app unpaired.
    private func fail(_ text: String, canRetry: Bool) {
        guard !failed else { return }
        failed = true
        var canRetry = canRetry
        if pending != nil {
            pending = nil
            pairing = nil
            Store.clear()
            canRetry = false
        }
        _ = newWebView()   // nothing of the remote stays behind the message
        show(text, canRetry: canRetry && pairing != nil)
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
        let message = "\(link.pairing.host):\(link.pairing.port)\n\nPair only if you just tapped \"Open in the app\" "
            + "on the owner page of your own remote. This replaces any earlier pairing."   // the secrets are never shown
        let alert = UIAlertController(title: "Pair with this remote?", message: message, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "Cancel", style: .cancel, handler: nil))
        alert.addAction(UIAlertAction(title: "Pair", style: .default) { [weak self] _ in self?.pair(link) })
        present(alert, animated: true)
    }

    /// A second way in, for a browser that does not open the link: copy the link on the owner page, then paste it here.
    @objc private func pasteLink() {
        offer((UIPasteboard.general.string ?? "").trimmingCharacters(in: .whitespacesAndNewlines))
    }

    private func pair(_ link: PairLink) {
        guard let ownerAddress = Logic.url(link.pairing, secret: link.admin) else { return }
        Store.clear()
        pairing = link.pairing   // in memory only until the remote has answered
        pending = link
        failed = false
        wrongCertificate = false
        let web = newWebView()   // stays hidden: the owner page is never shown in the app
        show("Pairing...")
        WKWebsiteDataStore.default().removeData(ofTypes: [WKWebsiteDataTypeCookies], modifiedSince: .distantPast) {
            // The owner address is opened once and is never written anywhere: the remote answers with the pairing cookie.
            web.load(URLRequest(url: ownerAddress, cachePolicy: .reloadIgnoringLocalCacheData))
        }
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
            fail(Self.pairAgain, canRetry: false)
            return
        }
        decisionHandler(.allow)
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard !failed, let link = pending else { return }
        pending = nil            // the owner page arrived, so the cookie is set
        if !Store.save(link.pairing) {
            pairing = nil
            fail("The pairing could not be saved on this phone.", canRetry: false)
            return
        }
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
            pairing = nil
            Store.clear()
            fail(Self.badCertificate, canRetry: false)
        } else {
            // The number tells which rule stopped the load, so one photo of this screen is enough to find out.
            fail(Self.unreachable + "\n\n(\((error as NSError).domain) \((error as NSError).code))", canRetry: true)
        }
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        fail("The page stopped.", canRetry: true)
    }

    // MARK: WKUIDelegate: the page asks "are you sure?" before "Clean restart"

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo,
                 completionHandler: @escaping @MainActor @Sendable (Bool) -> Void) {
        guard presentedViewController == nil else {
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
        clear()
        var add = item
        add[kSecValueData as String] = data
        add[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        return SecItemAdd(add as CFDictionary, nil) == errSecSuccess
    }

    static func clear() {
        SecItemDelete(item as CFDictionary)
    }
}
