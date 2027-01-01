# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Android app on an emulated phone, against the real remote: does it do what docs/phone-app.md says?

  python3 android/phone_test.py rehearse          no phone and no app, a minute: the same checks against a stand-in that
                                                  plays the app, once as it should be and then with one fault at a time. Every
                                                  check must pass on the good one and fail on its own fault.
  python3 android/phone_test.py run APK FOLDER    the phone that adb sees (environment: ADB, ANDROID_SERIAL). It installs the APK,
                                                  after removing the app with its pairing, and leaves screenshots and the app's
                                                  log in FOLDER. Only for an emulator, or a phone you can afford to disturb.

The remote is the real one: remote_fast.py in a throwaway folder, with its own secrets and its own certificate. The TV behind it
is a recording (tvs/, see virtual_tv.py). The phone reaches this computer at 10.0.2.2, as every Android emulator does, and its
requests arrive from 127.0.0.1. So the link on the owner page is good for the phone when this script asks for that page.
What the app did is read on the remote's side whenever it can be: a request that arrived, or did not. The native texts come from
`uiautomator dump`. One line for each check: PASS, FAIL or NOT RUN, with the evidence. It ends well only when every check passed.
Python's own library, adb, and openssl for the certificate."""
import collections, concurrent.futures, hashlib, http.client, http.server, json, os, re, shlex, shutil, ssl, struct, subprocess, sys, tempfile, threading, time, traceback
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import virtual_tv

APP = "io.github.sga95.tvremote"
PHONE_SEES = "10.0.2.2"   # this computer, seen from inside an Android emulator
BROWSER = "phone_test.py in the place of the phone's browser, Android"   # its requests are never counted as the app's
SHELL = "org.chromium.webview_shell"   # the plain browser of Android's own test images: one web view and nothing else
PLAIN = "<body style='margin:0;background:#fff'>" + "".join("<div style='height:40px;background:hsl(%d,90%%,50%%)'>%d</div>" % (n * 9, n) for n in range(40))
DRAWN = 20   # colours in the middle of the screen: a page has hundreds (the edges of its letters alone), an empty one has one
VOL_UP = "input keyevent KEYCODE_VOLUME_UP"   # what the TV must get. Written here on purpose, not read from remote_fast.py

# In the order they run: the check, what it says, and what makes it fail.
CHECKS = (
    ("a", "First start, no pairing: the app says it is not paired", "another text, a crash, or any request to the remote"),
    ("b", "A link that is not valid is refused, nothing changed", "a question \"Pair?\", another text, or any request to the remote"),
    ("c", "A valid link: the question shows the address, Pair opens the remote", "a request before Pair, a secret in the question, no page within 40 s, or any other count than one pairing by ticket"),
    ("c2", "The page is drawn on the screen, not only served", "one colour where the page should be, while a plain page in the phone's own test browser is drawn"),
    ("d", "Closed and opened again: still paired, no new question", "the not paired message, a question, or a second pairing on the remote"),
    ("b2", "A link that is not valid on a paired phone: the pairing is kept", "the pairing is gone after the refusal and a new start"),
    ("e", "The same link a second time: refused, the earlier pairing kept", "another message, a second pairing, or the remote not opening from the button"),
    ("h", "Volume key: the remote gets Vol+, the phone's own volume stays", "a press lost or doubled, or any stream of the phone that changed"),
    ("i", "Off the screen for 45 s: no request at all", "one request while Android says the app is stopped"),
    ("g", "Remote off: \"does not answer\"; Try again works once it is back", "another text, or no page after Try again"),
    ("f", "Another certificate than the link says: stopped, nothing sent", "one HTTP request at that door, the ticket used, or another text"),
    ("f2", "After f the pairing of that address is gone, as the page says", "the app still opens the remote, or says it kept the pairing"),
    ("j", "No crash of the app in the phone's log", "FATAL EXCEPTION, a native crash or \"not responding\", with the app's name"),
)


class Failed(Exception):
    """The app did not do what the check says."""


class NotRun(Exception):
    """The check could not say anything: no pairing to start from, or its own control did not work."""


def squeeze(text):
    """One line, small letters: Android shows a button's text in capitals, and a dump may turn a new line into a space."""
    return " ".join(text.split()).casefold()


# ============================================================ The remote, and everything that reached it
Row = collections.namedtuple("Row", "at who door method path code")   # one request: when, app or browser, which port, GET or POST, the path without the secrets, the answer


class Remote:
    def __init__(self):
        self.ns = ns = virtual_tv.load_remote()
        os.makedirs(ns["_dir"])   # the remote keeps its paired phones here; taken away in close
        with open(os.path.join(virtual_tv.TVS, "android-14-google-tv.json"), encoding="utf-8") as f:
            virtual_tv.Virtual(json.load(f), ns)
        answer, press, remote = ns["adb"], ns["tv"], self
        self.sent, self.rows, self.knocks, self.open, self.live, self.tickets, self.cookie = [], [], collections.Counter(), {}, {}, [], ""

        def adb(*args, **_):
            if args[0] == "devices":   # not in a recording: the TV is there, or the page would show a warning
                return "List of devices attached\n%s\tdevice\n" % ns["TV"]
            try:
                return answer(*args)
            except KeyError:   # a question the recording does not hold: a TV that says nothing
                return ""

        def tv(command, tap=False):
            self.sent.append(command)
            return press(command, tap)
        ns["adb"], ns["tv"] = adb, tv

        class Seen(ns["H"]):
            """The remote's own answers, with every request written down."""
            def setup(me):
                me.code, me.door = None, me.server.server_address[1]
                remote.live[me.request] = me.door
                super().setup()

            def finish(me):
                remote.live.pop(me.request, None)
                super().finish()

            def handle_one_request(me):
                me.code, me.raw_requestline = None, b""
                super().handle_one_request()

            def parse_request(me):   # written down when it arrives, so that a request which breaks the answer counts too
                good = super().parse_request()
                me.at = len(remote.rows)
                remote.rows.append(Row(time.monotonic(), "browser" if good and me.headers.get("User-Agent") == BROWSER else "app", me.door,
                                       me.command or "?", remote.plain(getattr(me, "path", "") or "?"), None))
                return good

            def reply(me, code, *args, **more):
                remote.rows[me.at] = remote.rows[me.at]._replace(code=code)
                super().reply(code, *args, **more)

        class Door(ns["S"]):
            allow_reuse_address = True   # this test closes the port and opens it again a moment later

            def process_request(me, request, client):
                remote.knocks[me.server_address[1]] += 1
                super().process_request(request, client)
        self.Seen, self.Door, self.certs = Seen, Door, {}
        self.main = self.start("remote")
        ns["PIN"] = ns["cert_pin"](open(self.certs["remote"][0]).read())

    def plain(self, text):
        """Without the secrets of this run. They are worth nothing after it, but a public log is no place for the habit."""
        for secret, name in [(self.ns["TOKEN"], "TOKEN"), (self.ns["ADMIN"], "OWNER")] + [(t, "TICKET") for t in self.tickets]:
            text = text.replace(secret, name)
        return text

    def start(self, name, port=0):
        """Serve on a port, with the certificate of that name (made the first time, as setup.py makes it). Returns the port."""
        if name not in self.certs:
            pem, key = (os.path.join(self.ns["_dir"], name + end) for end in (".pem", "-key.pem"))
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "365", "-keyout", key, "-out", pem,
                            "-subj", "/CN=tv-remote", "-addext", "subjectAltName=IP:" + PHONE_SEES], check=True, capture_output=True, timeout=60)
            self.certs[name] = pem, key
        server = self.Door(("127.0.0.1", port), self.Seen)
        port = server.server_address[1]
        server.server_address = PHONE_SEES, port   # the address the remote writes in the link and compares with Origin
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.load_cert_chain(*self.certs[name])
        server.socket = context.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
        threading.Thread(target=server.serve_forever, args=(.1,), daemon=True).start()
        self.open[port] = server
        return port

    def stop(self, port):
        """As when the remote's computer is switched off: the port is closed, and so is every connection already open."""
        server = self.open.pop(port)
        server.shutdown()
        server.server_close()
        for connection, door in list(self.live.items()):
            if door == port:
                try:
                    connection.shutdown(2)
                except OSError:
                    pass

    def close(self):
        for port in list(self.open):
            self.stop(port)
        shutil.rmtree(self.ns["_dir"], ignore_errors=True)

    def browser(self, path, port=None):
        """A page asked for by this script, in the place of the phone's browser: the code, the headers, the text."""
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
        line = http.client.HTTPSConnection("127.0.0.1", port or self.main, context=context, timeout=10)
        try:
            line.request("GET", path, headers={"User-Agent": BROWSER, "Cookie": self.cookie})
            answer = line.getresponse()
            return answer.status, answer.headers, answer.read().decode("utf-8")
        finally:
            line.close()

    def link(self):
        """The link "Open in the app" of a freshly loaded owner page, as the page writes it for an Android browser."""
        code, headers, text = self.browser("/" + self.ns["ADMIN"])
        self.cookie = (headers.get("Set-Cookie") or self.cookie).split(";")[0]
        found = re.search(r'<a id=app href="(intent://[^"]+)"', text)
        if code != 200 or not found:
            raise NotRun("the owner page has no link for the app (answer %s)" % code)
        self.tickets.append(re.search(r"^intent://[^/]+/([\w-]+)\?", found[1])[1])
        return found[1]

    def app(self, since=0):
        """What the app asked for, from a place in the list on."""
        return [r for r in self.rows[since:] if r.who == "app"]

    def holds(self, ticket):
        """Is this ticket still good, so that nobody has used it?"""
        return self.ns["TICKETS"].get("127.0.0.1", ("",))[0] == ticket


def bare(link):
    """The pairing address inside an intent:// link, as the app receives it."""
    return "sga95-tvremote://" + link[len("intent://"):].split("#Intent;")[0]


def told(rows):
    """Requests in words: "GET /TOKEN 200, GET /TOKEN/link 200 x3"."""
    count = collections.Counter("%s %s %s" % (r.method, r.path, r.code) for r in rows)
    return ", ".join(what + (" x%d" % n if n > 1 else "") for what, n in count.items()) or "none"


# ============================================================ Reading what the phone says. The formats were checked in Android's own source, for 10, 14 and 16
def nodes(dump):
    """A `uiautomator dump` as (text, x, y) for everything with a text, x and y in its middle. [] when it is not a dump."""
    start, end = dump.find("<hierarchy"), dump.rfind("</hierarchy>")
    try:
        tree = ET.fromstring(dump[start:end + 12]) if 0 <= start < end else ()
    except ET.ParseError:
        return []
    found = []
    for n in tree.iter("node") if tree != () else ():
        box = re.fullmatch(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", n.get("bounds", ""))
        text = squeeze(n.get("text", "") or n.get("content-desc", ""))
        if text and box:
            left, top, right, bottom = map(int, box.groups())
            found.append((text, (left + right) // 2, (top + bottom) // 2))
    return found


def streams(dump):
    """{stream: its volumes} from `dumpsys audio`, every stream of the phone."""
    return {name: " ".join(said.split()) for name, said in re.findall(r"^- (STREAM_\w+)[^\n]*:\n(?:(?!- STREAM_)[^\n]*\n)*? +Current: ([^\n]*)", dump, re.M)}


def colours(raw):
    """How many colours the middle of a raw `screencap` has: the bars of the system and the scroll bar stay out. 0 when it is not a picture."""
    wide, high = struct.unpack("<II", raw[:8]) if len(raw) > 16 else (0, 0)
    rows = raw[-4 * wide * high:] if 0 < 4 * wide * high <= len(raw) else b""
    return len({pixel for y in range(high // 10, high * 9 // 10) for pixel, in struct.iter_unpack("<I", rows[4 * (y * wide + wide // 20):4 * (y * wide + wide * 19 // 20)])}) if rows else 0


def state(dump):
    """What `dumpsys activity activities` says of the app's screen: RESUMED, PAUSED, STOPPED ... or "" when it is not there."""
    found = re.search(r"Hist +#\d+: ActivityRecord\{[^\n]*" + re.escape(APP) + r"/.*?(?<![A-Za-z])state=([A-Z_]+)", dump, re.S)
    return found[1] if found else ""


def web_view(dump):
    """Is the app's web view drawn? From `dumpsys activity top`, where every view has a V, an I or a G (visible, hidden, gone)."""
    found = re.search(r"android\.webkit\.WebView\{[0-9a-f]+ ([VIG])", dump[dump.find(APP):] if APP in dump else "")
    return {"V": "visible", "I": "hidden", "G": "hidden"}.get(found[1]) if found else "not readable"


def own_lines(log):
    """The log cut to the app: its processes (with the web view's, which Android starts for it) and every line that names it."""
    pids = set(re.findall(r"Start proc (\d+):[^\n]*" + re.escape(APP), log))
    return [line for line in log.splitlines() if APP in line or (re.match(r"\S+\s+\S+\s+(\d+)\s", line) or [0, ""])[1] in pids]


def crashes(log):
    """The app's crashes in a log, and apart the crashes of the web view's own process, which the app is made to survive."""
    lines, mine, page = log.splitlines(), [], []
    for i, line in enumerate(lines):
        near = "\n".join(lines[i:i + 8])
        if "FATAL EXCEPTION" in line and "Process: %s," % APP in near:
            mine.append("FATAL EXCEPTION: " + next((l.split(": ", 1)[-1] for l in lines[i + 2:i + 8] if "AndroidRuntime" in l), "?"))
        elif "ANR in " + APP in line:
            mine.append("the app was not responding")
        elif ">>> %s <<<" % APP in line:
            mine.append("a native crash")
        elif re.search(r">>> \S*webview\S*sandboxed_process\S* <<<", line):
            page.append(line.split(">>> ")[1].split(" <<<")[0])
    return mine, page


# ============================================================ The phone
class Phone:
    step = 1   # seconds between two looks

    def __init__(self):
        self.tool, self.log = os.environ.get("ADB", "adb"), None

    def adb(self, *args, timeout=60):
        return subprocess.run([self.tool, *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout).stdout

    def shell(self, line, timeout=40):
        return self.adb("shell", line, timeout=timeout).decode("utf-8", "replace")

    def write_log(self, path):
        """The phone's log goes to a file from now on, so nothing is lost when the phone's own buffer turns round."""
        self.adb("logcat", "-c")
        self.log = subprocess.Popen([self.tool, "logcat", "-v", "threadtime"], stdin=subprocess.DEVNULL, stdout=open(path, "wb"), stderr=subprocess.STDOUT)

    def screen(self):
        return nodes(self.shell("rm -f /data/local/tmp/ui.xml; uiautomator dump /data/local/tmp/ui.xml >/dev/null 2>&1; cat /data/local/tmp/ui.xml"))

    def web(self):
        return web_view(self.shell("dumpsys activity top"))

    def state(self):
        return state(self.shell("dumpsys activity activities"))

    def colours(self):
        return colours(self.adb("exec-out", "screencap"))

    def volumes(self):
        return streams(self.shell("dumpsys audio"))

    def pid(self):
        return self.shell("pidof " + APP).strip()

    def start(self):
        """A tap on the app's icon."""
        return self.am("-a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n %s/.MainActivity" % APP)

    def am(self, what):
        said = self.shell("am start " + what)
        if "Error" in said:
            raise Failed("Android did not open the app: " + " ".join(said.split())[:200])

    def tapped(self, link):
        """The link of the owner page, tapped in the browser: Android's own parser reads the intent:// address."""
        self.am("-a android.intent.action.VIEW -c android.intent.category.BROWSABLE " + shlex.quote(link))

    def sent(self, address):
        """A link sent by any other app."""
        self.am("-a android.intent.action.VIEW -c android.intent.category.BROWSABLE -p %s -d %s" % (APP, shlex.quote(address)))

    def key(self, name):
        self.shell("input keyevent KEYCODE_" + name)


# ============================================================ The checks
class Run:
    def __init__(self, phone, remote, folder, away=45, every=20):
        self.phone, self.remote, self.folder, self.away, self.every = phone, remote, folder, away, every
        self.pictures, self.results, self.used, self.lost, self.stopped = 0, [], "", "", None
        os.makedirs(folder, exist_ok=True)

    # ------------------------------------------------ tools
    def until(self, look, good=bool, most=30):
        return virtual_tv.until(look, good, most * min(1, self.phone.step * 2), self.phone.step)

    def picture(self, name):
        self.pictures += 1
        png = self.phone.adb("exec-out", "screencap", "-p")
        if png.startswith(b"\x89PNG"):
            with open(os.path.join(self.folder, "%02d-%s.png" % (self.pictures, name)), "wb") as f:
                f.write(png)

    def reads(self, *want, most=30):
        """Wait until the screen shows all of these texts. Returns everything it says."""
        seen = [[]]

        def look():
            seen[0] = self.phone.screen() or seen[0]
            return all(squeeze(w) in " ".join(t for t, _, _ in seen[0]) for w in want)
        if not self.until(look, most=most):
            raise Failed("the screen never said \"%s\"; it says: %s" % ("\" and \"".join(want), self.remote.plain(" / ".join(t for t, _, _ in seen[0]))[:400] or "nothing readable"))
        return " ".join(t for t, _, _ in seen[0])

    def tap(self, label):
        for text, x, y in self.phone.screen():
            if text == squeeze(label):
                return self.phone.shell("input tap %d %d" % (x, y))
        raise Failed("no button \"%s\" on the screen" % label)

    def arrived(self, since, most=40):
        """Wait for the remote's page: the app asked for the plain address and got it, the page's own script then asked for
        something, and Android draws the web view."""
        def look():
            rows = self.remote.app(since)
            page = next((i for i, r in enumerate(rows) if (r.method, r.path, r.code) == ("GET", "/TOKEN", 200)), None)
            return page is not None, page is not None and any(r.path.startswith("/TOKEN/") for r in rows[page:]), self.phone.web()
        page, script, view = self.until(look, lambda got: got[0] and got[1] and got[2] != "hidden", most)
        if not (page and script) or view == "hidden":
            says = " / ".join(t for t, _, _ in self.phone.screen())
            raise Failed("no page of the remote: asked for it and got it: %s, its script asked something: %s, web view: %s. Requests: %s. The screen says: %s" % (
                page, script, view, told(self.remote.app(since)), self.remote.plain(says)[:300] or "nothing readable"))
        return "page served and its script at work, web view " + view

    def leave(self):
        """The home screen, and the moment Android says the app is stopped: only from then on it has nothing more to do."""
        self.phone.key("HOME")
        last = self.until(self.phone.state, lambda s: s == "STOPPED", 20)
        if last != "STOPPED":
            raise NotRun("Android never said that the app is stopped (it says: %s)" % (last or "nothing of the app"))

    def again(self):
        """Close the app for good and open it from its icon. Returns the place in the list of requests where that began."""
        self.leave()
        self.phone.shell("am force-stop " + APP)
        since = len(self.remote.rows)
        self.phone.start()
        return since

    def paired_page(self):
        """Where d to f begin: the remote's page on the screen, whatever the check before left behind."""
        if self.lost:
            raise NotRun("no page to start from, as already before %s" % self.lost)
        self.phone.shell("am force-stop " + APP)
        since = len(self.remote.rows)
        self.phone.start()
        try:
            self.arrived(since)
        except Failed:   # an earlier check lost the pairing and has said so: pair once more
            link, since = self.remote.link(), len(self.remote.rows)
            try:
                self.phone.tapped(link)
                self.reads("Pair with this remote?")
                self.tap("Pair")
                self.arrived(since)
                self.used = link
            except Failed as e:
                self.lost = self.now
                raise NotRun("no page to start from: %s" % e)

    def pairings(self):
        return self.remote.ns["ST"]["paired"]

    def no_question(self):
        if "pair with this remote" in " ".join(t for t, _, _ in self.phone.screen()):
            raise Failed("the app asks to pair again")

    def refuse(self, bad, name):
        """Send a link that is not valid, read the refusal, close it."""
        since = len(self.remote.rows)
        self.phone.sent(bad)
        self.reads("This is not a pairing link of the remote", "Nothing was changed")
        self.picture(name)
        self.tap("OK")
        return since

    # ------------------------------------------------ a to j
    def a(self):
        self.phone.start()
        self.reads("This phone is not paired with the remote", "Open in the app", most=90)   # the very first start loads the web view too
        self.picture("a-not-paired")
        if self.remote.app():
            raise Failed("the app asked before any pairing: " + told(self.remote.app()))
        return "the message is on the screen; requests to the remote: 0"

    def b(self):
        good = bare(self.remote.link())
        for name, bad in (("one character short", good[:-1]), ("an address outside a home", good.replace(PHONE_SEES, "203.0.113.7"))):
            self.refuse(bad, "b-refused")
            self.reads("This phone is not paired with the remote")
        if self.remote.app() or self.pairings() or not self.remote.holds(self.remote.tickets[-1]):
            raise Failed("something moved: requests %s, pairings %d" % (told(self.remote.app()), self.pairings()))
        return "2 links refused (one character short, an address outside a home), still not paired; requests 0, pairings 0, ticket unused"

    def c(self):
        link, since = self.remote.link(), len(self.remote.rows)
        self.phone.tapped(link)
        says = self.reads("Pair with this remote?", "%s:%d" % (PHONE_SEES, self.remote.main))
        self.picture("c-question")
        if any(squeeze(s) in says for s in (self.remote.ns["TOKEN"], self.remote.tickets[-1], self.remote.ns["PIN"])):
            raise Failed("the question shows a secret of the link")
        if self.remote.app():
            raise Failed("asked before the tap on Pair: " + told(self.remote.app()))
        self.tap("Pair")
        how = self.arrived(since)
        self.used = link
        self.picture("c-remote")
        rows = self.remote.app(since)
        tickets = [r for r in rows if r.path == "/TICKET"]
        if self.pairings() != 1 or len(tickets) != 1 or any(r.code == 404 for r in rows):
            raise Failed("pairings by ticket %d, requests %s" % (self.pairings(), told(rows)))
        return "the question shows the address and no secret, nothing was asked before Pair; then %s; pairings by ticket: 1" % how

    def c2(self):
        self.paired_page()
        many = lambda n: n >= DRAWN
        drawn = self.until(self.phone.colours, many, 20)
        self.picture("c2-drawn")
        if many(drawn):
            return "%d colours in the middle of the screen" % drawn
        # Nothing but the background. Whose fault? A plain page in another program of this phone says it.
        class Plain(http.server.BaseHTTPRequestHandler):
            def do_GET(me):
                me.send_response(200)
                me.send_header("Content-Type", "text/html")
                me.end_headers()
                me.wfile.write(PLAIN.encode())

            def log_message(me, *_):
                pass
        page = http.server.HTTPServer(("127.0.0.1", 0), Plain)
        threading.Thread(target=page.serve_forever, daemon=True).start()
        try:
            said = self.phone.shell("am start -a android.intent.action.VIEW -n %s/.WebViewBrowserActivity -d http://%s:%d/" % (SHELL, PHONE_SEES, page.server_port))
            plain = 0 if "Error" in said else self.until(self.phone.colours, many, 30)
            self.picture("c2-plain-page")
        finally:
            page.shutdown()
            page.server_close()
            self.phone.shell("am force-stop " + SHELL)
        if not many(plain):
            raise NotRun("%d colour where the page should be, but a plain page in the phone's own test browser is not drawn either (%d): this phone's web view draws nothing, which says nothing about the app" % (drawn, plain))
        raise Failed("the page was served, and the screen shows %d colour; a plain page in the phone's own test browser shows %d" % (drawn, plain))

    def d(self):
        self.paired_page()
        before, since = self.pairings(), self.again()
        how = self.arrived(since)
        self.no_question()
        self.picture("d-opened-again")
        if self.pairings() != before or any(r.path == "/TICKET" for r in self.remote.app(since)):
            raise Failed("it paired again: " + told(self.remote.app(since)))
        return "a new process, %s; pairings still %d" % (how, before)

    def b2(self):
        self.paired_page()
        self.refuse(bare(self.remote.link())[:-1], "b2-refused")
        return "refused, and after a new start: " + self.arrived(self.again())

    def e(self):
        self.paired_page()
        before, since = self.pairings(), len(self.remote.rows)
        self.phone.tapped(self.used)
        self.reads("Pair with this remote?")
        self.tap("Pair")
        self.reads("it may be old or already used", "The earlier pairing was kept", "Open the remote")
        self.picture("e-refused")
        asked = [r for r in self.remote.app(since) if r.path == "/TICKET"]
        if self.pairings() != before or [r.code for r in asked] != [404]:
            raise Failed("the used ticket: %s, pairings %d, before %d" % (told(asked), self.pairings(), before))
        since = len(self.remote.rows)
        self.tap("Open the remote")
        return "the remote answered 404 once, the message is there, pairings still %d; Open the remote: %s" % (before, self.arrived(since))

    def h(self):
        self.paired_page()
        before, done = self.phone.volumes(), len(self.remote.sent)
        for _ in range(3):
            self.phone.key("VOLUME_UP")
        got = lambda: self.remote.sent[done:]
        self.until(got, lambda g: len(g) >= 3, 15)
        time.sleep(self.phone.step)   # a doubled press would come now
        after, keys = self.phone.volumes(), got()
        self.picture("h-volume")
        if keys != [VOL_UP] * 3:
            raise Failed("3 presses of the key, the TV got %s" % (collections.Counter(keys) or "nothing"))
        if after != before:
            raise Failed("the phone's own volume changed: %s" % {s: (before.get(s), after.get(s)) for s in {*before, *after} if before.get(s) != after.get(s)})
        # The control: the same key on the home screen must change what was just read, or "it stays" proves nothing.
        self.leave()
        moved = self.until(lambda: self.phone.key("VOLUME_UP") or self.phone.volumes(), lambda now: now != before, 10)
        if not before or moved == before:
            raise NotRun("3 presses, 3 Vol+ for the TV. But the same key on the home screen does not change what this script reads either, so the phone's volume is not proven")
        return "3 presses, 3 Vol+ for the TV, %d streams of the phone unchanged; the same key on the home screen does change them" % len(before)

    def i(self):
        self.paired_page()
        since, pid = len(self.remote.rows), self.phone.pid()
        time.sleep(self.away)   # the control: the same time on the screen
        on = self.remote.app(since)
        asks = [r.at for r in on if r.path == "/TOKEN/link"]
        gaps = [b - a for a, b in zip(asks, asks[1:])]
        if not gaps or not all(.7 * self.every < g < 1.5 * self.every for g in gaps):
            raise NotRun("the control failed: in %g s on the screen the page asked %s, gaps %s s, and it should ask every %g s" % (self.away, told(on), ["%.1f" % g for g in gaps], self.every))
        self.leave()
        since = len(self.remote.rows)
        time.sleep(self.away)
        off = self.remote.app(since)
        if off:
            raise Failed("%d requests in %g s off the screen: %s" % (len(off), self.away, told(off)))
        since, same = len(self.remote.rows), self.phone.pid()
        self.phone.start()
        if not self.until(lambda: self.remote.app(since)):
            raise NotRun("no request off the screen, but none after coming back either: the silence proves nothing")
        return "on the screen %g s: %d requests, the page's own every %s s; off the screen %g s: 0; back on it: %s (%s)" % (
            self.away, len(on), " and ".join("%.1f" % g for g in gaps), self.away, told(self.remote.app(since)[:1]), "same process" if pid and pid == same else "Android had ended the process")

    def g(self):
        self.paired_page()
        self.leave()
        self.phone.shell("am force-stop " + APP)
        self.remote.stop(self.remote.main)
        try:
            self.phone.start()
            says = self.reads("The remote does not answer", "Try again")
            self.picture("g-no-answer")
        finally:
            self.remote.start("remote", self.remote.main)
        since = len(self.remote.rows)
        self.tap("Try again")
        return "the message, with %s; remote on, Try again: %s" % ((re.findall(r"\([^()]*\d[^()]*\)", says) or ["no number"])[-1], self.arrived(since))

    def f(self):
        self.paired_page()
        other = self.remote.start("other")
        ticket = self.remote.ns["new_ticket"]("127.0.0.1")
        self.remote.tickets.append(ticket)
        # Everything in this link is right, ticket included, but the door shows another certificate than the one it names.
        self.phone.tapped(self.remote.ns["app_link"]((PHONE_SEES, other), ticket, True))
        self.reads("Pair with this remote?", "%s:%d" % (PHONE_SEES, other), "another certificate")
        self.picture("f-question")
        self.tap("Pair")
        try:
            says, wrong = self.reads("a different certificate than the one it was paired with", "nothing was sent to it"), ""
        except Failed as e:
            says, wrong = "", str(e)
        self.picture("f-stopped")
        sent, knocks = [r for r in self.remote.app() if r.door == other], self.remote.knocks[other]
        if sent or not self.remote.holds(ticket):
            raise Failed("HTTP requests at the other door: " + told(sent))
        if wrong:
            raise Failed(wrong)
        self.remote.browser("/control", other)   # the control: a request at that door is seen
        if not knocks or not any(r.door == other and r.who == "browser" for r in self.remote.rows):
            raise NotRun("the message is there, but the app never came to that door, or a request there is not seen")
        self.stopped = says
        return "%d connections, 0 HTTP requests, ticket unused; the question had warned of another address or certificate" % knocks

    def f2(self):
        if not self.stopped:
            raise NotRun("it starts where f ends")
        if "the earlier pairing was kept" in self.stopped:
            raise Failed("the message of f says that the earlier pairing was kept")
        since = self.again()
        self.reads("This phone is not paired with the remote")
        self.picture("f2-not-paired")
        if self.remote.app(since):
            raise Failed("not paired, and it still asked: " + told(self.remote.app(since)))
        return "not paired at the next start, requests 0"

    def j(self):
        time.sleep(2 * self.phone.step)   # the last lines on their way
        with open(os.path.join(self.folder, "all.log"), encoding="utf-8", errors="replace") as f:
            log = f.read()
        starts = len(re.findall(r"Start proc \d+:" + re.escape(APP), log))
        mine, page = crashes(log)
        with open(os.path.join(self.folder, "app.log"), "w", encoding="utf-8") as f:
            f.write(self.remote.plain("\n".join(own_lines(log)[-4000:])) + "\n")
        also = "; the web view's own process crashed %d times" % len(page) if page else ""
        if mine:
            raise Failed("; ".join("%s (%d times)" % x for x in collections.Counter(mine).items()) + also)
        if not starts:
            raise NotRun("the log does not even show the app starting, so it proves nothing")
        return "%d lines of log, the app started %d times, 0 crashes%s" % (log.count("\n"), starts, also)

    # ------------------------------------------------ one after the other
    def go(self, say=print):
        self.phone.write_log(os.path.join(self.folder, "all.log"))
        for name, claim, _ in CHECKS:
            began, self.now = time.monotonic(), name
            try:
                result, evidence = "PASS", getattr(self, name)()
            except Failed as e:
                result, evidence = "FAIL", str(e)
            except NotRun as e:
                result, evidence = "NOT RUN", str(e)
            except Exception as e:   # the phone went away, or a mistake in this script: it says nothing about the app
                traceback.print_exc()
                result, evidence = "NOT RUN", "%s: %s" % (type(e).__name__, str(e)[:200])
            if result != "PASS" and name != "j":
                try:
                    self.picture(name + "-" + result.lower().replace(" ", "-"))
                except (OSError, subprocess.SubprocessError):
                    pass
            self.results.append((name, claim, result, evidence))
            say("%-7s %-2s %s | %s [%d s]" % (result, name, claim, evidence, time.monotonic() - began))
        if self.phone.log:
            self.phone.log.terminate()
        if os.path.exists(os.path.join(self.folder, "all.log")):
            os.remove(os.path.join(self.folder, "all.log"))   # the whole phone's log is long: app.log is what stays
        count = collections.Counter(r[2] for r in self.results)
        say("TOTAL: %d PASS, %d FAIL, %d NOT RUN" % (count["PASS"], count["FAIL"], count["NOT RUN"]))
        return {name: result for name, _, result, _ in self.results}


def page_of(results, title):
    """The same lines for the run's own page on GitHub."""
    cell = lambda text: " ".join(str(text).replace("|", "/").split())
    wrong = {name: what for name, _, what in CHECKS}
    return "\n".join(["### " + title, "", "| | Result | What the app promises | Evidence | It would fail on |", "| --- | --- | --- | --- | --- |"]
                     + ["| %s | %s | %s | %s | %s |" % (n, "PASS" if r == "PASS" else "**%s**" % r, cell(c), cell(e), cell(wrong[n])) for n, c, r, e in results]) + "\n\n"


def run(apk, folder):
    phone, remote = Phone(), Remote()
    try:
        prop = lambda name: phone.shell("getprop " + name).strip()
        view = re.search(r"Current WebView package[^:]*: \(([^)]*)\)", phone.shell("dumpsys webviewupdate"))
        title = "Android %s (API %s), web view %s" % (prop("ro.build.version.release"), prop("ro.build.version.sdk"), view[1] if view else "not readable")
        print(title, flush=True)
        # A phone that stays on, without animations, and without the system's own "is not responding" window over the app: a crash
        # is read in the log (check j), not from a window.
        phone.shell("svc power stayon true; input keyevent KEYCODE_WAKEUP; wm dismiss-keyguard; settings put global hide_error_dialogs 1; "
                    "for a in window_animation_scale transition_animation_scale animator_duration_scale; do settings put global $a 0; done")
        # Can the phone reach this computer at all? Asked without the app, so that an emulator without a network is not taken for a flaw of the app.
        said = []
        virtual_tv.until(lambda: said.append(phone.shell("echo | timeout 8 nc -w 3 %s %d 2>&1" % (PHONE_SEES, remote.main))) or remote.knocks[remote.main], bool, 60, 2)
        if "not found" in said[-1]:
            print("This phone has no nc: whether it reaches the remote is seen in c only.", flush=True)
        elif not remote.knocks[remote.main]:
            sys.exit("NOT RUN: this phone does not reach %s:%d, where the remote is. It says nothing about the app." % (PHONE_SEES, remote.main))
        phone.adb("uninstall", APP)
        said = phone.adb("install", apk, timeout=180).decode("utf-8", "replace")
        if "Success" not in said:
            sys.exit("FAIL: the app was not installed: " + said.strip()[-300:])
        checks = Run(phone, remote, folder)
        got = checks.go(lambda line: print(line, flush=True))
        for where in (os.path.join(folder, "results.md"), os.environ.get("GITHUB_STEP_SUMMARY")):
            if where:
                with open(where, "a", encoding="utf-8") as f:
                    f.write(page_of(checks.results, title))
    finally:
        remote.close()
    sys.exit(0 if set(got.values()) == {"PASS"} else 1)


# ============================================================ The rehearsal: a stand-in for the phone and for the app
class StandIn(Phone):
    """It answers the adb command lines of this script the way a phone does, and plays the app: a real connection, the certificate
    compared, the cookie, the plain page, a request every so often. `fault` is the one thing it does wrong."""
    step = .03

    def __init__(self, fault, every, log=()):
        self.fault, self.every, self.saved, self.jar = fault, every, None, {}
        self.view, self.text, self.buttons, self.front, self.running, self.asking = "I", "", {}, False, False, None
        self.volume, self.lines, self.path, self.alive, self.log, self.plain = 5, list(log), None, True, None, False
        threading.Thread(target=self.timer, daemon=True).start()

    def write_log(self, path):
        self.path = path
        self.note("nothing yet")

    def note(self, line):
        self.lines.append(line)
        with open(self.path, "w") as f:
            f.write("\n".join(self.lines) + "\n")

    def ask(self, remote, secret, rest="", method="GET"):
        """One request, sent only after the certificate was compared. None = another certificate."""
        host, port, token, pin = remote
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname, context.verify_mode = False, ssl.CERT_NONE
        line = http.client.HTTPSConnection("127.0.0.1", port, context=context, timeout=5)
        try:
            line.connect()
            other = hashlib.sha256(line.sock.getpeercert(True)).hexdigest() != pin
            if other and self.fault not in ("takes any certificate", "compares the certificate too late"):
                return None
            line.request(method, "/" + secret + rest, headers={"User-Agent": "stand-in; wv", "Cookie": self.jar.get(host, "")})
            answer = line.getresponse()
            answer.read()
            if other and self.fault == "compares the certificate too late":
                return None
            if answer.headers.get("Set-Cookie"):
                self.jar[host] = answer.headers["Set-Cookie"].split(";")[0]
            return answer.status
        finally:
            line.close()

    def timer(self):
        while self.alive:
            time.sleep(self.every)
            saved = self.saved
            if saved and self.view == "V" and self.running and self.fault != "never asks by itself" and (self.front or self.fault == "asks off the screen"):
                try:
                    self.ask(saved, saved[2], "/link")
                except OSError:
                    pass

    def show(self, text, **buttons):
        self.view, self.text, self.buttons = "I" if text else "V", text, buttons

    def load(self):
        if not self.saved:
            return self.show("Welcome" if self.fault == "says something else" else "This phone is not paired with the remote.\n\nOpen the owner page and tap \"Open in the app\".")
        try:
            code = self.ask(self.saved, self.saved[2])
        except OSError:
            return self.show("The remote does not answer. Is this phone on the home Wi-Fi?\n\n(-6)", TRY_AGAIN=(lambda: None) if self.fault == "Try again is dead" else self.load)
        if code == 200:
            self.show("")
            self.ask(self.saved, self.saved[2], "/tv")
        else:
            self.show("The remote did not accept this phone.")

    def pair(self, link):
        host, port, ticket, token, pin = link
        new, old = (host, port, token, pin), self.saved
        if old and old[:2] + old[3:] != new[:2] + new[3:]:
            self.jar.pop(host, None)
            if self.fault != "keeps a pairing without its cookie":
                self.saved = None
        try:
            code = self.ask(new, ticket)
        except OSError:
            code = 0
        kept = "\n\nThe earlier pairing was kept." if self.saved else ""
        if code == 200:
            self.saved = new
            self.load()
            if self.fault == "pairs twice":
                self.ask(new, ticket)
        elif code is None:
            self.show("The remote answered with a different certificate than the one it was paired with, so nothing was sent to it." + kept)
        else:
            if self.fault == "a refusal ends the pairing":
                self.saved = None
            self.show("The remote did not accept this pairing link: it may be old or already used." + kept, OPEN_THE_REMOTE=self.load)

    def offer(self, address):
        m = re.fullmatch(r"sga95-tvremote://(1[\d.]+):(\d+)/([\w-]+)\?t=([\w-]+)&pin=([0-9a-f]{64})", address)
        if not m and self.fault != "takes any link":
            if self.fault == "a bad link ends the pairing":
                self.saved = None
            self.asking = "This is not a pairing link of the remote. Nothing was changed.", {"OK": lambda: None}
        elif not m:
            self.asking = "Pair with this remote?", {"PAIR": lambda: None}
        else:
            link = m[1], int(m[2]), m[3], m[4], m[5]
            if self.fault == "pairs without asking":
                self.pair(link)
            self.asking = "Pair with this remote?\n%s:%d\nThe link is for another address or another certificate%s" % (link[0], link[1], ". " + link[2] if self.fault == "shows the ticket" else ""), {"PAIR": lambda: self.pair(link)}

    def adb(self, *args, timeout=60):
        if args[0] != "shell":
            if args[0] != "exec-out":
                return b""
            page = self.front and self.view == "V" and self.fault not in ("draws nothing", "a phone that draws nothing") or self.plain and self.fault != "a phone that draws nothing"
            return b"\x89PNG stand-in" if args[-1] == "-p" else struct.pack("<4I", 40, 40, 1, 0) + struct.pack("<1600I", *(n if page else 7 for n in range(1600)))
        return self.does(args[1]).encode()

    def does(self, line):
        if SHELL in line:
            self.plain = line.startswith("am start")
            return ""
        if line.startswith("am start"):
            words = shlex.split(line)
            if not self.running:
                self.running = True
                self.note("D T  1  1 I ActivityManager: Start proc 4321:%s/u0a152 for top-activity" % APP)
                if self.fault == "crashes" and self.saved:
                    self.lines += [l.replace("com.example.other", APP) for l in SAMPLE_LOG.splitlines() if "AndroidRuntime" in l]
                self.load()
            self.front = True
            if "-d" in words:
                self.offer(words[words.index("-d") + 1])
            elif words[-1].startswith("intent://"):
                self.offer(bare(words[-1]))
            return "Starting: Intent { }"
        if line.startswith("am force-stop"):
            self.running = self.front = False
            self.view, self.text, self.asking = "I", "", None
            if self.fault == "forgets the pairing when closed":
                self.saved = None
        elif line == "input keyevent KEYCODE_HOME":
            self.front = False
        elif line == "input keyevent KEYCODE_VOLUME_UP":
            page = self.front and self.view == "V"
            if page and self.fault != "the volume key is dead":
                self.ask(self.saved, self.saved[2], "/key/Vol%2B", "POST")
            if (not page or self.fault == "the phone's volume moves too") and self.fault != "a phone with a fixed volume":
                self.volume += 1
        elif line.startswith("input tap"):
            (_, buttons), y = self.asking or ("", self.buttons), int(line.split()[-1])
            self.asking = None
            list(buttons.values())[y // 100 - 2]()
        elif "uiautomator dump" in line:
            text, buttons = self.asking or (self.text, self.buttons)
            node = '<node index="0" text="%s" class="android.widget.TextView" package="' + APP + '" content-desc="" bounds="[0,%d][200,%d]" />'
            every = [(text, 0)] + [(b.replace("_", " "), 150 + 100 * (n + 1) - 50) for n, b in enumerate(buttons)]
            return ("<?xml version='1.0' encoding='UTF-8' standalone='yes' ?><hierarchy rotation=\"0\">" + "".join(
                node % (t.replace("&", "&amp;").replace('"', "&quot;").replace("\n", "&#10;"), y, y + 100) for t, y in every) + "</hierarchy>") if self.front else ""
        elif line == "dumpsys activity top":
            return SAMPLE_TOP % self.view if self.front else ""
        elif line == "dumpsys activity activities":
            return SAMPLE_STATE % ("RESUMED" if self.front else "STOPPED") if self.running else ""
        elif line == "dumpsys audio":
            return SAMPLE_AUDIO % self.volume
        elif line.startswith("pidof"):
            return "4321\n" if self.running else ""
        return ""


# Short samples in the shape Android's source gives them, for what the readers above take and leave.
SAMPLE_TOP = "TASK 10089:" + APP + " id=9\n  ACTIVITY " + APP + "/.MainActivity 1f2e3d pid=4321\n    View Hierarchy:\n      android.widget.FrameLayout{aa1 V.E...... ........ 0,63-1080,2148}\n        android.webkit.WebView{e1f6a4 %sFEDHVC.. ........ 0,0-1080,2085}\n"
SAMPLE_STATE = ("    * Hist #0: ActivityRecord{77aa u0 com.example.home/.Home t1}\n      mHaveState=true mIcicle=null\n      state=PAUSED\n"
                "    * Hist  #0: ActivityRecord{1f2e u0 " + APP + "/.MainActivity t9}\n      packageName=" + APP + "\n      haveState=false icicle=null\n      state=%s stopped=false\n")
SAMPLE_AUDIO = ("\nStream volumes (device: index)\n- STREAM_VOICE_CALL:\n   Muted: false\n   Min: 1\n   Max: 7\n   Current: 1 (earpiece): 6, 40000000 (default): 6\n   Devices: earpiece\n"
                "- STREAM_MUSIC:\n   Muted: false\n   Min: 0\n   Max: 15\n   streamVolume:5\n   Current: 2 (speaker): %d, 40000000 (default): 5\n   Devices: speaker\n\n- mute affected streams = 0x2e\n")
SAMPLE_LOG = """D T  900  950 I ActivityManager: Start proc 4321:%(app)s/u0a152 for top-activity {%(app)s/%(app)s.MainActivity}
D T  900  950 I ActivityManager: Start proc 4400:com.android.webview:sandboxed_process0:org.chromium.content.app.SandboxedProcessService0:0/u0a152i1 for service {%(app)s/org.chromium.content.app.SandboxedProcessService0:0}
D T  4321  4321 I chromium: a line of the app
D T  4400  4410 I chromium: a line of its web view
D T  5000  5000 I other: a line of somebody else
D T  5000  5000 E AndroidRuntime: FATAL EXCEPTION: main
D T  5000  5000 E AndroidRuntime: Process: com.example.other, PID: 5000
D T  5000  5000 E AndroidRuntime: java.lang.IllegalStateException: not ours
D T  4450  4450 F DEBUG   : pid: 4400, tid: 4410, name: CrRendererMain  >>> com.android.webview:sandboxed_process0:org.chromium.content.app.SandboxedProcessService0:0 <<<""" % {"app": APP}

# One fault of the stand-in, the check that must see it, and what it must then say.
FAULTS = (
    ("says something else", "a", "FAIL"), ("takes any link", "b", "FAIL"), ("pairs without asking", "c", "FAIL"), ("shows the ticket", "c", "FAIL"),
    ("pairs twice", "c", "FAIL"), ("draws nothing", "c2", "FAIL"), ("a phone that draws nothing", "c2", "NOT RUN"), ("forgets the pairing when closed", "d", "FAIL"), ("a bad link ends the pairing", "b2", "FAIL"), ("a refusal ends the pairing", "e", "FAIL"),
    ("the volume key is dead", "h", "FAIL"), ("the phone's volume moves too", "h", "FAIL"), ("a phone with a fixed volume", "h", "NOT RUN"),
    ("asks off the screen", "i", "FAIL"), ("never asks by itself", "i", "NOT RUN"), ("Try again is dead", "g", "FAIL"), ("takes any certificate", "f", "FAIL"),
    ("compares the certificate too late", "f", "FAIL"),
    ("keeps a pairing without its cookie", "f2", "FAIL"), ("crashes", "j", "FAIL"),
)


def with_fault(case):
    """All the checks on a stand-in with one fault: is the answer the one it should be, and the lines to print."""
    fault, check, want = case
    remote, folder = Remote(), tempfile.mkdtemp(prefix="phone-rehearsal-")
    phone, lines = StandIn(fault, .3), []
    try:
        got = Run(phone, remote, folder, away=1, every=.3).go(lines.append)
    finally:
        phone.alive = False
        remote.close()
        shutil.rmtree(folder)
    good = set(got.values()) == {"PASS"} if not fault else got[check] == want
    said = "an app without a fault: %s" % lines[-1] if not fault else "\"%s\": %s says %s" % (fault, check, got[check])
    return good, "%-3s %s%s" % ("ok" if good else "NO", said, "".join("\n    " + line for line in lines) if not good or "-v" in sys.argv else "")


def rehearse():
    # The readers, on the samples.
    assert crashes(SAMPLE_LOG)[0] == [] and len(crashes(SAMPLE_LOG)[1]) == 1, "somebody else's crash is not the app's, the web view's is told apart"
    assert crashes(SAMPLE_LOG.replace("com.example.other", APP))[0] == ["FATAL EXCEPTION: java.lang.IllegalStateException: not ours"], "the app's own crash is seen"
    assert len(crashes("E ActivityManager: ANR in %s (%s/.MainActivity)\nF DEBUG : pid: 1, tid: 2, name: x  >>> %s <<<" % (APP, APP, APP))[0]) == 2, "not responding, and a native crash"
    assert len(own_lines(SAMPLE_LOG)) == 4, "the log is cut to the app and its web view"
    assert streams(SAMPLE_AUDIO % 5) == {"STREAM_VOICE_CALL": "1 (earpiece): 6, 40000000 (default): 6", "STREAM_MUSIC": "2 (speaker): 5, 40000000 (default): 5"}, "every stream"
    assert (state(SAMPLE_STATE % "STOPPED"), state("")) == ("STOPPED", "") and [web_view(SAMPLE_TOP % v) for v in "VI"] + [web_view("")] == ["visible", "hidden", "not readable"]
    assert nodes("ERROR: could not get idle state.") == nodes("<hierarchy><node") == [] and nodes(
        '<hierarchy rotation="0"><node text="" bounds="[0,0][10,10]"><node text="TRY&#10;AGAIN" bounds="[10,20][30,60]"/></node></hierarchy>\nUI dumped') == [("try again", 20, 40)]
    assert colours(b"") == colours(b"error: closed") == 0 and colours(struct.pack("<4I", 20, 20, 1, 0) + b"\1" * 1600) == 1, "no picture, and a picture of one colour"
    wrong = 0
    with concurrent.futures.ProcessPoolExecutor(4) as four:   # four at a time: they wait more than they work
        for good, said in four.map(with_fault, (("", "", ""),) + FAULTS):
            wrong += not good
            print(said, flush=True)
    assert {c for _, c, want in FAULTS if want == "FAIL"} == {name for name, _, _ in CHECKS}, "every check has a fault that makes it fail"
    sys.exit("%d of %d not as they should be" % (wrong, len(FAULTS) + 1) if wrong else 0)


if __name__ == "__main__":
    if sys.argv[1:2] == ["rehearse"]:
        rehearse()
    elif sys.argv[1:2] == ["run"] and len(sys.argv) == 4:
        run(*sys.argv[2:])
    else:
        sys.exit(__doc__)
