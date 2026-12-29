# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every key after every other key: the page in a real browser, tapped like a phone, against a stand-in TV.

  python test_combos.py            all of it, about a minute (needs Chrome or Chromium; nothing else, no package)
  python test_combos.py walk       one part of it: walk, hands, panels, volume, typing, busy, off, questions, lg, screens

The page is the real one, served by the remote's own code. The TV is a stand-in that keeps a state (switches, volume, the
text in its search field) and writes down every command that reaches it. The test says what each key must do from the word
written on it (SAYS), then presses the keys in combination and compares: a command too many, one too few, one that is not
what the key says, or an error in the page is a finding. What each part does is written above it, and in docs/combinations.md.
"""
import collections, json, os, queue, shutil, subprocess, sys, tempfile, threading, time
from http.server import BaseHTTPRequestHandler
from urllib.parse import unquote
import virtual_tv

# What each key says -> what the TV must get. Written out here on purpose, not read from remote_fast.py: a table compared
# with itself would agree with any mistake.
SAYS = {"Back": "BACK", "Home": "HOME", "Menu": "MENU", "Language": "MEDIA_AUDIO_TRACK", "Vol+": "VOLUME_UP", "Vol-": "VOLUME_DOWN",
        "Mute": "VOLUME_MUTE", "Play/Pause": "MEDIA_PLAY_PAUSE", "Input": "TV_INPUT", "Ch+": "CHANNEL_UP", "Ch-": "CHANNEL_DOWN",
        "Up": "DPAD_UP", "Down": "DPAD_DOWN", "Left": "DPAD_LEFT", "Right": "DPAD_RIGHT", "OK": "DPAD_CENTER", "Standby": "POWER",
        **{n: n for n in "0123456789"}}
APPS = {"Netflix": "com.netflix.ninja", "Prime": "com.amazon.amazonvideo.livingroom", "YouTube": "com.google.android.youtube.tv",
        "Spotify": "com.spotify.tv.android", "Twitch": "tv.twitch.android.app", "Free My TV": "io.freemytv"}
SOUNDS = ("Voice", "Movie", "Night", "Normal")
LAYOUTS = {"Smart": "oh", "Touch": "", "Future": "fx", "90s": "r90", "Simple": "sm"}
SPEED = 20  # the panels' own waits (0.7 to 30 seconds for a real TV) run this much faster where a part says so


class TV:
    """The stand-in. It answers the page's questions from its own state, and a command that reaches it changes that state."""

    def __init__(self, ns):
        self.ns, self.got, self.refused, self.up, self.text = ns, [], [], True, ""
        self.mic = self.cam = False
        self.sec = {"cast": "on", "ads": "free", "unused": "on", "keys": "week", "bt": "on"}
        self.vol, self.seconds, self.off = 20, 9e5, False
        self.ready = threading.Event()  # cleared: the TV takes its time, and a panel stays at work until it is set again
        self.ready.set()
        self.means = {cmd: (table, name) for table in ("PRIV", "SEC", "TUNE", "SND") for name, cmd in ns[table].items()}
        for name in ("privacy", "security", "health", "song", "profile", "vol_get", "link_state", "stats", "reconnect"):
            ns[name] = getattr(self, name)
        ns.update(tv=self.tv, front_find=lambda: ("", ""))

    def tv(self, cmd, tap=False):
        if not self.up:
            self.refused.append(cmd)
            return False
        self.got.append(cmd)
        table, name = self.means.get(cmd, ("", ""))
        what, _, to = name.partition("/")
        if table == "PRIV" and what in ("mic", "cam"):
            setattr(self, what, to == "block")
        elif table == "SEC":
            self.sec[what] = to
        elif name in ("restart", "off"):
            self.seconds, self.off = 5, name == "off"
        elif cmd.startswith("input text "):
            self.text += cmd[11:].replace("%s", " ")
        elif cmd.startswith("input keyevent KEYCODE_DEL"):
            self.text = self.text[:-cmd.count("KEYCODE_DEL")]
        elif "KEYCODE_VOLUME_UP" in cmd or "KEYCODE_VOLUME_DOWN" in cmd:
            self.vol = max(0, min(100, self.vol + cmd.count("VOLUME_UP") - cmd.count("VOLUME_DOWN")))
        return True

    def privacy(self):
        self.ready.wait(20)
        return {"mic_blocked": self.mic, "cam_blocked": self.cam, "cameras": 1, "mics": ["Mic"], "mic_apps": ["Netflix"], "cam_apps": [],
                "mic_system": [], "cam_system": []} if self.up else {}

    def security(self):
        self.ready.wait(20)
        s = self.sec
        return dict(accessibility=[], listeners=[], installers=[], usage=[], vpn=[], vpn_always=False, vpn_lockdown=False, location_on=False,
                    hotword_on=False, home_version="", home_off="", ports=[[5555, "adb", "adbd"]], cast=s["cast"], ads_limited=s["ads"] == "limit",
                    unused=s["unused"], keys=s["keys"], bt=s["bt"], trusted=[]) if self.up else {}

    def health(self):
        self.seconds += 10
        return {"ram_free": 500, "ram_total": 2000, "disk_free": 900, "disk_total": 8000, "hours": 3, "seconds": self.seconds, "android": "14",
                "patch": "", "webview": "", "play_services": "", "play_system": ""} if self.up and not self.off else {}

    def song(self):
        return {"off": True}

    def profile(self):
        return {"brand": "Test", "model": "TV", "android": "14", "sdk": 34, "apps": list(APPS), "sound": True, "preset": "", "blocks": True} if self.up else {}

    def vol_get(self):
        return {"v": self.vol, "max": 100} if self.up else {}

    def link_state(self):
        return "device" if self.up else "offline"

    def stats(self):
        return {}

    def reconnect(self):
        pass

    def meant(self, path):
        """The command this TV must get for a request of the page: keys and apps as SAYS has them, the rest from the remote's tables."""
        kind, _, name = path.partition("/")
        if kind == "key":
            return "input keyevent KEYCODE_" + dict(SAYS, Audio=SAYS["Language"], Power=SAYS["Standby"], Enter="ENTER")[name]
        if kind == "app":
            return self.ns["launch"](name)
        if kind == "type":
            return "input text " + name.replace(" ", "%s")
        return self.ns[{"snd": "SND", "priv": "PRIV", "sec": "SEC", "tune": "TUNE", "vol": "VSTEP", "del": "DELS", "jump": "JUMPS"}[kind]][name]


class LG(TV):
    """The stand-in for an LG TV: no command lines, only the names of its own keys, the apps it lists, a volume level and typing."""
    SAYS = {"Back": "BACK", "Home": "HOME", "Menu": "MENU", "Vol+": "VOLUMEUP", "Vol-": "VOLUMEDOWN", "Mute": "MUTE", "Input": "INPUT_HUB", "Ch+": "CHANNELUP",
            "Ch-": "CHANNELDOWN", "Up": "UP", "Down": "DOWN", "Left": "LEFT", "Right": "RIGHT", "OK": "ENTER", "Power": "POWER", **{n: n for n in "0123456789"}}
    IDS = {"Netflix": "netflix", "Prime": "amazon", "YouTube": "youtube.leanback.v4", "Spotify": "spotify-beehive"}

    def __init__(self, ns):
        ns["WEBOS"] = "192.0.2.10:3001"
        super().__init__(ns)
        ns["LG_SEEN"].update(self.IDS.values())
        ns.update(lg=self.lg, lg_call=self.call, lg_full=lambda: True, lg_vol=self.vol_get, lg_health=dict,
                  lg_profile=lambda: {**self.profile(), "webos": "3.4", "android": "", "sdk": 0, "apps": list(self.IDS), "can": {"apps": True, "vol": True, "kb": True}})

    def lg(self, presses, tap=False):
        self.got.extend(presses)
        return True

    def call(self, what, payload=None, tap=False):
        self.got.append((what, (payload or {}).get("id")))
        return {}

    def meant(self, path):
        kind, _, name = path.partition("/")
        return self.SAYS[name] if kind == "key" else ("launch", self.IDS[name])


class Chrome:
    """The browser, driven through the pipe it offers for this (--remote-debugging-pipe): JSON messages, no package, no port."""

    def __init__(self):
        found = [p for p in map(shutil.which, ("google-chrome", "chromium", "chromium-browser", "chrome")) if p] + [
            p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",) if os.path.exists(p)]
        if not found:
            sys.exit("no Chrome or Chromium on this computer: this test needs one")
        self.home = tempfile.mkdtemp(prefix="combos-")
        ours_in, theirs_out = os.pipe()
        theirs_in, ours_out = os.pipe()
        import fcntl
        high = [fcntl.fcntl(fd, fcntl.F_DUPFD, 20) for fd in (theirs_in, theirs_out)]
        self.run = subprocess.Popen([found[0], "--headless=new", "--remote-debugging-pipe", "--user-data-dir=" + self.home, "--no-first-run", "--no-sandbox",
                                     "--disable-gpu", "--disable-background-networking", "--disable-component-update", "--disable-sync", "--mute-audio",
                                     "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding", "--disable-background-timer-throttling",
                                     "--no-proxy-server", "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"],
                                    preexec_fn=lambda: (os.dup2(high[0], 3), os.dup2(high[1], 4)), pass_fds=(3, 4), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for fd in high + [theirs_in, theirs_out]:
            os.close(fd)
        self.out, self.inn, self.lock = os.fdopen(ours_out, "wb", 0), os.fdopen(ours_in, "rb"), threading.Lock()
        self.count, self.waits, self.pages, self.folders = 0, {}, {}, [self.home]
        threading.Thread(target=self.listen, daemon=True).start()

    def listen(self):
        rest = b""
        while chunk := self.inn.read1(1 << 16):
            *whole, rest = (rest + chunk).split(b"\0")
            for one in whole:
                said = json.loads(one)
                if said.get("id") in self.waits:
                    self.waits.pop(said["id"]).put(said)
                elif said.get("method") == "Runtime.exceptionThrown" and said.get("sessionId") in self.pages:
                    about = said["params"]["exceptionDetails"]
                    self.pages[said["sessionId"]].errors.append(about.get("exception", {}).get("description", about["text"]).splitlines()[0])

    def send(self, method, params, session=None, wait=True):
        with self.lock:
            self.count += 1
            number = self.count
            if wait:
                box = self.waits[number] = queue.Queue()
            self.out.write(json.dumps(dict({"id": number, "method": method, "params": params}, **({"sessionId": session} if session else {}))).encode() + b"\0")
        if wait:
            said = box.get(timeout=30)
            if "error" in said:
                raise RuntimeError("%s: %s" % (method, said["error"]["message"]))
            return said["result"]

    def close(self):
        self.run.terminate()
        self.run.wait()
        for folder in self.folders:
            shutil.rmtree(folder, ignore_errors=True)


# Runs in the page before its own script: every request that acts is noted in the order the page made it, and the waits can be sped up.
FIRST = """sent = []; fast = 1;
{ const get = fetch, later = setTimeout;
  fetch = (at, how) => { if (how && how.method == 'POST') sent.push(decodeURIComponent(at.split('/').slice(2).join('/'))); return get(at, how); };
  setTimeout = (run, ms, ...rest) => later(run, (ms || 0) / fast, ...rest); }"""
# What can be tapped, with the middle of each: name, x, y, off, and whether it acts when the finger lands (down) or on the tap (click).
LOOK = """[...document.querySelectorAll('button, summary')].filter(b => b.getClientRects().length && !b.closest('dialog, #lnk')).map(b => {
  const r = b.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2, top = document.elementFromPoint(x, y);
  return {name: (b.closest('#kb') ? 'kb ' : '') + (b.id || b.getAttribute('aria-label') || b.textContent.trim()), x, y, off: !!b.disabled,
    down: b.hasAttribute('onpointerdown'), foot: !!b.closest('footer'), panel: (b.closest('footer') && {prv: 'pvt', secb: 'sct'}[(b.closest('section') || {}).id] || (b.id == 'rev' ? 'pvt' : '')) || '',
    covered: !(top && (top == b || b.contains(top)))}; })"""


class Page:
    def __init__(self, chrome, ns, tall=2600, layout="oh", kind=TV):
        self.chrome, self.ns, self.tv, self.errors, self.fingers = chrome, ns, kind(ns), [], {}
        os.makedirs(ns["_dir"])  # the remote keeps its small files here (paired phones, kept choices); taken away in Chrome.close
        chrome.folders.append(ns["_dir"])

        class Door(ns["H"]):  # the remote's own server, without the encryption: this never leaves the computer
            setup = BaseHTTPRequestHandler.setup
        self.server = ns["S"](("127.0.0.1", 0), Door)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        context = chrome.send("Target.createBrowserContext", {})["browserContextId"]
        target = chrome.send("Target.createTarget", {"url": "about:blank", "browserContextId": context, "newWindow": True})["targetId"]
        self.session = chrome.send("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        chrome.pages[self.session] = self
        for method, params in (("Runtime.enable", {}), ("Page.enable", {}), ("Page.addScriptToEvaluateOnNewDocument", {"source": FIRST}),
                               ("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5}), ("Emulation.setFocusEmulationEnabled", {"enabled": True}),
                               ("Emulation.setDeviceMetricsOverride", {"width": 390, "height": tall, "deviceScaleFactor": 1, "mobile": True})):
            self.cmd(method, **params)
        self.cmd("Page.navigate", url="http://127.0.0.1:%d/%s" % (self.server.server_address[1], ns["ADMIN"]))
        self.until("document.readyState == 'complete' && !!tvInfo")
        self.js("lay('%s')" % layout)
        if tall > 2000 and not ns["WEBOS"]:
            self.until("!!privacy && !!secState && !!last")  # every panel is on screen and has its answer
        time.sleep(.1)
        self.clear()

    def cmd(self, method, wait=True, **params):
        return self.chrome.send(method, params, self.session, wait)

    def js(self, code):
        said = self.cmd("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=False)
        if "exceptionDetails" in said:
            raise RuntimeError(code[:80] + ": " + str(said["exceptionDetails"].get("exception", {}).get("description")))
        return said["result"].get("value")

    def until(self, true, most=10):
        end = time.time() + most
        while time.time() < end:
            if self.js("(() => { try { return !!(%s); } catch (e) { return false; } })()" % true):   # not there yet = not true yet
                return True
            time.sleep(.01)
        return False

    def look(self):
        return {b["name"]: b for b in self.js(LOOK)}

    def touch(self, kind, wait=False, fingers=None):  # down and move: all the fingers on the screen. Up: the ones that leave, none = all
        self.cmd("Input.dispatchTouchEvent", wait, type=kind, touchPoints=[{"x": x, "y": y, "id": n} for n, (x, y) in (self.fingers if fingers is None else fingers).items()])

    def land(self, x, y, finger=0, wait=False):
        self.fingers[finger] = (x, y)
        self.touch("touchStart", wait)

    def slide(self, x, y, finger=0, wait=False):
        self.fingers[finger] = (x, y)
        self.touch("touchMove", wait)

    def lift(self, finger=0, wait=False):
        gone = {finger: self.fingers.pop(finger)}
        self.touch("touchEnd", wait, gone if self.fingers else {})

    def still(self):  # back to the top after a scroll, and at rest: a tap on a page that still moves hits another key
        rest = 0
        while rest < 4:
            rest = rest + 1 if self.js("(y => (y && scrollTo({top: 0, behavior: 'instant'}), y == 0))(scrollY)") else 0
            time.sleep(.012)

    def tap(self, b, wait=False):
        self.land(b["x"], b["y"])
        self.lift(wait=wait)

    def swipe(self, b, dx, dy, wait=False):   # one move, one step: a browser in a hurry melts two moves into one
        self.land(b["x"], b["y"]), self.slide(b["x"] + dx, b["y"] + dy), self.lift(wait=wait)

    def answer(self, yes):  # the question before a critical button; the 0.4 s in which it hears nothing are tested in sure()
        if not self.until("document.getElementById('sure').open", 2):
            return False
        r = self.js("askedAt = 0; (r => [r.x + r.width / 2, r.y + r.height / 2])(document.querySelector('#sure button:%s-child').getBoundingClientRect())" % ("last" if yes else "first"))
        self.land(*r), self.lift(wait=True)
        return self.until("!document.getElementById('sure').open", 2)

    def clear(self):
        self.js("sent.length = 0")
        self.tv.got.clear()
        self.tv.refused.clear()

    def arrived(self, commands):   # the page does not wait for the TV, so the test does; a command that a TV switched off refused has arrived too
        end = time.time() + 2
        while len(self.tv.got) + len(self.tv.refused) < commands and time.time() < end:
            time.sleep(.005)

    def sent(self, least=0, most=2):
        """What the page has asked for, once at least so many requests are there and all of them have reached the remote."""
        end = time.time() + most
        while True:
            said = self.js("sent")
            if len(said) >= least or time.time() > end:
                time.sleep(.02)
                return self.js("sent")
            time.sleep(.005)


def says(name):
    """The request the word on a key stands for, or None when that key sends nothing by itself (it changes the page)."""
    if name in APPS:
        return "app/" + name
    if name in SOUNDS:
        return "snd/" + name
    return "key/" + {"Language": "Audio"}.get(name, name) if name in SAYS and name != "Standby" else None


def every_pair(n):
    """0..n-1 in an order where each one comes right after each other one, and after itself, exactly once: n*n presses, not 2*n*n."""
    out = []
    for k in range(n - 1):
        out += [k, k]
        for j in range(k + 1, n - 1):
            out += [j, k]
        out.append(n - 1)
    return out + [n - 1, 0]


findings = []


def say(where, what):
    findings.append("%s: %s" % (where, what))


def compare(page, where, steps):
    """steps: [(what was done, [requests it must make])]. The page must have made exactly those, in that order, and the TV must have
    got exactly the commands the keys say. One difference is reported with the step before it: it takes two to make a combination."""
    want = [(path, n) for n, (_, paths) in enumerate(steps) for path in paths]
    said = page.sent(len(want))
    for n in range(max(len(want), len(said))):
        if n >= len(want) or n >= len(said) or said[n] != want[n][0]:
            at = want[n][1] if n < len(want) else len(steps) - 1
            say(where, "%s, then %s: expected %s, the page asked for %s" % (
                steps[at - 1][0] if at else "nothing", steps[at][0], want[n][0] if n < len(want) else "nothing more", said[n] if n < len(said) else "nothing"))
            break
    else:
        commands = [page.tv.meant(path) for path in said if not path.startswith(("find/", "link/"))]
        page.arrived(len(commands))
        got, due = collections.Counter(page.tv.got), collections.Counter(commands)
        if got != due:
            say(where, "from %s to %s the TV got %s and missed %s" % (steps[0][0], steps[-1][0], list((got - due).elements())[:3], list((due - got).elements())[:3]))
    for error in page.errors:
        say(where, "error in the page: " + error)
    page.errors.clear()
    page.arrived(len([path for path in said if not path.startswith(("find/", "link/"))]))   # nothing late is counted in the next round
    page.clear()


def ends(page, b):
    """The actions of one thing on the page, as (what, do it, requests it must make)."""
    if b["off"]:
        return [(b["name"] + " (off)", lambda: page.tap(b), [])]
    if b["name"] == "Standby":
        def ask(yes):
            page.tap(b)
            if not page.answer(yes):
                say("question", "the question before Standby did not open or did not close")
        return [("Standby, no", lambda: ask(False), []), ("Standby, yes", lambda: ask(True), ["key/Power"])]
    path = says(b["name"])

    def tap():
        page.tap(b)
        if path and not b["down"]:   # a click comes a moment after the finger has left: no hand is quicker, this test would be
            page.until("sent[sent.length - 1] == '%s'" % path, 1)
    return [(b["name"], tap, [path] if path else [])]


def walk(chrome, layouts=LAYOUTS, kind=TV):
    """Every key of a layout right after every other one, as fast as the browser takes it: what a key does never depends on the key before."""
    def one(chrome, name, cls):
        page = Page(chrome, virtual_tv.load_remote(), tall=844, layout=cls, kind=kind)
        page.still()
        see = page.look()
        actions = [a for b in see.values() if not b["foot"] and b["name"] != "Keyboard" for a in ends(page, b)]
        for b in see.values():
            if b["covered"] and not b["foot"]:   # the settings are lower down: panels() scrolls to them
                say(name, b["name"] + " is covered by something else: a finger cannot reach it")
        pad = page.js("(r => r.width ? {name: 'touchpad', x: r.x + r.width / 2, y: r.y + r.height / 2} : null)(document.getElementById('pad').getBoundingClientRect())")
        if pad:
            actions += [("tap on the touchpad", lambda: page.tap(pad), ["key/OK"])] + [
                ("swipe " + way, lambda dx=dx, dy=dy: page.swipe(pad, dx, dy), ["key/" + way]) for way, dx, dy in (("Left", -34, 0), ("Right", 34, 0), ("Up", 0, -34), ("Down", 0, 34))]
        if cls != "oh":   # what needs a wait (a click, a question) in all its combinations in Smart, one of each kind in the others
            actions = [a for a in actions if a[0] not in ("Movie", "Night", "Normal", "Standby, no")]
        steps = []
        for n in every_pair(len(actions)):
            what, act, paths = actions[n]
            act()
            steps.append((what, paths))
            if len(steps) == 150:
                compare(page, name, steps)
                steps = [(what, [])]
        compare(page, name, steps)
        done[name] = len(actions) ** 2
    done = {}
    each_layout(one, layouts)
    return "%d pairs of keys in %d layouts" % (sum(done.values()), len(done))


def each_layout(one, layouts=LAYOUTS):
    """The five layouts at the same time, each in a browser of its own: pages of the same browser wait for one another to be drawn.
    An error in one is the test's own error, never swallowed."""
    wrong = []

    def run(chrome, name, cls):
        try:
            one(chrome, name, cls)
        except Exception as e:
            wrong.append(e)
        finally:
            chrome.close()
    threads = [threading.Thread(target=run, args=(Chrome(), *layout)) for layout in layouts.items()]
    [t.start() for t in threads], [t.join() for t in threads]
    if wrong:
        raise wrong[0]


def panels(chrome):
    """The settings under the remote: every switch right after every other one, each time waiting for the TV's answer. A switch must
    always ask for the opposite of what the TV says now, whatever was pressed before it, and both must agree at the end."""
    page = Page(chrome, virtual_tv.load_remote())
    page.js("fast = %d; document.querySelector('footer').scrollIntoView()" % SPEED)
    tv, idle = page.tv, "!working.size && !restarting && !asking && document.getElementById('tunebtn').textContent == 'Optimize now'"

    def press(name, path, asks=False):
        b = page.look()[name]
        if b["off"] or b["covered"]:
            return say("panels", "%s is %s while the TV answers" % (name, "off" if b["off"] else "covered"))
        page.tap(b)
        if asks and not page.answer(True):
            say("panels", name + " did not ask before acting")
        if path and not page.until("sent.includes('%s')" % path, 2):
            say("panels", "%s did not ask for %s" % (name, path))
        if not page.until(idle, 6):
            say("panels", "after %s the panel never came to rest" % name)

    turn = lambda what, one, two: two if tv.sec[what] == one else one
    acts = {
        "mic": lambda: ("priv/mic/" + ("allow" if tv.mic else "block"), tv.mic), "cam": lambda: ("priv/cam/" + ("allow" if tv.cam else "block"), tv.cam),
        "rev": lambda: ("priv/apps/revoke", True), "cast": lambda: ("sec/cast/" + turn("cast", "on", "off"), False),
        "adl": lambda: ("sec/ads/" + turn("ads", "limit", "free"), False), "ext": lambda: ("sec/unused/" + turn("unused", "on", "off"), False),
        "kex": lambda: ("sec/keys/" + turn("keys", "never", "week"), tv.sec["keys"] != "never"), "btb": lambda: ("sec/bt/" + turn("bt", "on", "off"), True),
        "tunebtn": lambda: ("tune/run", False), "What Camera does": lambda: ("", False), "Left hand": lambda: ("", False)}
    names, steps = list(acts), []
    for n in every_pair(len(names)):
        path, asks = acts[names[n]]()
        page.js("sent.length = 0")
        page.tv.got.clear()
        press(names[n], path, asks)
        steps.append(names[n])
        said = page.sent(1 if path else 0)
        if said != ([path] if path else []) or [c for c in page.tv.got] != ([page.tv.meant(path)] if path else []):
            say("panels", "%s, then %s: expected %s, got %s" % (steps[-2] if len(steps) > 1 else "nothing", names[n], path or "nothing", said))
    shown = page.js("[mic, cam, cast, adl, ext, kex, btb].map(b => b.textContent.split(': ')[1])")
    real = ["BLOCKED" if tv.mic else "allowed", "BLOCKED" if tv.cam else "allowed", "OFF" if tv.sec["cast"] == "off" else "on", "SET" if tv.sec["ads"] == "limit" else "not set",
            "OFF" if tv.sec["unused"] == "off" else "on", "NEVER" if tv.sec["keys"] == "never" else "7 days", "OFF" if tv.sec["bt"] == "off" else "on"]
    if shown != real:
        say("panels", "the page says %s and the TV is %s" % (shown, real))
    compare(page, "panels", [("the last switch", page.js("sent"))])
    return "%d pairs of switches, the page and the TV agree" % len(names) ** 2


def remote_keys(page):
    """What is on the remote itself, on the screen of a phone, without what only changes the page."""
    return [b for b in page.look().values() if not b["foot"]]


def hands(chrome):
    """What a hand does besides tapping: twice in a row, holding, sliding off, a scroll that starts on a key, a touch the phone takes
    back, two fingers on two keys, one finger resting on the touchpad while another presses. No key may ever act twice for one touch."""
    done = collections.Counter()

    def one(chrome, name, cls):
        page = Page(chrome, virtual_tv.load_remote(), tall=844, layout=cls)
        page.js("scrollTo(0, 0)")
        keys = [b for b in remote_keys(page) if not b["covered"]]
        steps, pad = [], page.js("(r => r.width ? {x: r.x + r.width / 2, y: r.y + r.height / 2} : null)(document.getElementById('pad').getBoundingClientRect())")
        # Two quick taps, on every key, on the touchpad and between the keys: the browser must not get the second one, or it zooms.
        page.js("taken = []; addEventListener('touchend', e => taken.push(e.defaultPrevented)); 0")
        for x, y in [(b["x"], b["y"]) for b in keys if b["name"] not in ("Standby", "Keyboard")] + ([(pad["x"], pad["y"])] if pad else []) + [(3, 400)]:
            time.sleep(.52)
            page.js("taken.length = 0")
            for _ in range(2):
                page.land(x, y), page.lift(wait=True)
            if page.js("taken.join()") != "false,true":
                say(name, "two quick taps at %d,%d are left to the browser: it can zoom" % (x, y))
        page.sent()
        page.clear()
        for b in keys:
            path = says(b["name"]) if not b["off"] else None
            lands = [path] if path and b["down"] else []   # these act when the finger lands, on purpose: it feels instant
            for what in ("twice", "slid off", "scrolled from", "taken back"):
                if what == "twice" and b["name"] in ("Standby", "Keyboard"):
                    continue   # they open something: see questions() and typing()
                page.land(b["x"], b["y"])
                if what == "twice":
                    page.lift(), page.tap(b)
                    steps.append((b["name"] + " twice", [path] * 2 if path else []))
                else:
                    if what == "taken back":
                        page.fingers.clear(), page.touch("touchCancel", True)
                    else:
                        dx, dy = (90 if b["x"] < 200 else -90, 0) if what == "slid off" else (0, -90)
                        page.slide(b["x"] + dx / 2, b["y"] + dy / 2), page.slide(b["x"] + dx, b["y"] + dy, wait=True), page.lift(wait=True)
                        page.still()
                    steps.append((b["name"] + " " + what, lands))
                done["gestures"] += 1
        compare(page, name, steps)
        # Two fingers: the second lands while the first is still down, for every pair of keys.
        down, steps = [b for b in keys if b["down"] and not b["off"] and says(b["name"])], []
        for first in down:
            for second in down:
                page.land(first["x"], first["y"]), page.land(second["x"] + 6, second["y"], 1), page.lift(0), page.lift(1)
                steps += [(first["name"], [says(first["name"])]), (second["name"] + " with a second finger", [says(second["name"])])]
            if len(steps) > 150:
                compare(page, name + ", two fingers", steps)
                steps = []
        compare(page, name + ", two fingers", steps)
        done["pairs of fingers"] += len(down) ** 2
        # One finger resting on the touchpad, pushed to the right: the TV keeps scrolling, and every other key still acts once.
        if pad:
            page.land(pad["x"] - 50, pad["y"]), page.slide(pad["x"] - 10, pad["y"]), page.slide(pad["x"] + 50, pad["y"], wait=True)
            time.sleep(.5)
            for b in down:
                page.land(b["x"], b["y"], 1), page.lift(1)
            page.js("1")
            page.fingers.clear(), page.touch("touchEnd", True)
            said = page.sent(len(down))
            if [p for p in said if p != "key/Right"] != [says(b["name"]) for b in down if says(b["name"]) != "key/Right"] or "key/Right" not in said:
                say(name, "a finger resting on the touchpad and one on the keys: " + str(said))
            page.clear()
            time.sleep(.3)
            if page.js("sent.length"):
                say(name, "the arrows go on after the finger has left the touchpad")
    each_layout(one)
    return "%d gestures and %d pairs of fingers in %d layouts" % (done["gestures"], done["pairs of fingers"], len(LAYOUTS))


def volume(chrome):
    """The volume bar of the Future layout. The TV must end where the bar says, no drag may raise it by more than the limit in the
    code, a touch alone never changes it, and the limits hold whatever else is pressed or touched."""
    ns = virtual_tv.load_remote()
    page, limit = Page(chrome, ns, tall=844, layout="fx"), ns["VOL_LIMITS"]
    page.js("scrollTo(0, 0); isNight(); LIMIT.night = LIMIT.day")   # the same result at any hour
    bar = page.js("(r => ({x: r.x + r.width / 2, y: r.y + r.height / 2, half: r.height / 2 - 8}))(vol.getBoundingClientRect())")
    calm = "!busy && dragFrom == null && wanted == reached"

    def drag(what, moves, most, start):
        page.tv.vol = start
        page.js("busy = 0; readVol()")
        page.until("wanted == %d && reached == %d" % (start, start))
        for step in moves:
            step()
        page.until(calm, 8)
        time.sleep(.1)
        shown = page.js("wanted")
        if page.tv.vol != shown:
            say("volume", "%s: the bar says %s, the TV is at %s" % (what, shown, page.tv.vol))
        if not most[0] <= page.tv.vol <= most[1]:
            say("volume", "%s: from %d to %d, allowed %d to %d" % (what, start, page.tv.vol, *most))
        for error in page.errors:
            say("volume", "error in the page: " + error)
        page.clear()
    down, move, up = (lambda dy=0, f=0: lambda: page.land(bar["x"] + 8 * f, bar["y"] + dy, f)), (lambda dy, f=0: lambda: page.slide(bar["x"] + 8 * f, bar["y"] + dy, f, True)), (lambda f=0: lambda: page.lift(f, True))
    drag("a tap", [down(), up()], (20, 20), 20)
    drag("a drag of 9 px up", [down(), move(-9), up()], (23, 23), 20)
    drag("a long drag up", [down(), move(-40), move(-90), up()], (20, 20 + limit["drag"]), 20)
    drag("a drag down", [down(), move(40), move(60), up()], (0, 0), 20)
    drag("a drag up near the top allowed", [down(), move(-90), up()], (45, limit["day"]), 45)
    drag("two fingers, the second only touches", [down(), down(-bar["half"], 1), move(1), up(1), up()], (19, 21), 20)
    drag("two fingers, one above the other", [down(), down(bar["half"], 1), move(-1), up(1), up()], (19, 21), 20)
    keys = {b["name"]: b for b in remote_keys(page)}
    if "Vol+" in keys:
        drag("Vol+ ten times, then a long drag", [lambda: page.tap(keys["Vol+"], True)] * 10 + [lambda: time.sleep(.1), down(), move(-90), up()], (45, limit["day"]), 45)
    return "8 ways to touch the bar"


def typing(chrome):
    """The keyboard panel: letters go to the TV 0.4 s after the last one. Whatever is pressed right after them must come after them, and
    what the TV has in its field must be what the phone shows."""
    page = Page(chrome, virtual_tv.load_remote(), tall=844)
    page.js("scrollTo(0, 0); kbOpen()")
    keys = [b for b in page.look().values() if not b["foot"] and not b["covered"] and not b["off"] and b["name"] not in ("Keyboard", "Standby")]
    for b in keys:
        page.js("kb.hidden && kbOpen(); kbt.value = ''; kbSent = ''; kbt.focus()")
        page.clear()
        page.tv.text = ""
        page.cmd("Input.insertText", text="ab")
        page.tap(b, True)
        name = b["name"][3:] if b["name"].startswith("kb ") else b["name"]
        path = {"Search": "key/Enter", "Done": None, "Clear": "del/%d" % page.ns["TYPE_MAX"]}.get(name, says(name)) if b["name"].startswith("kb ") else says(name)
        want = ["type/ab"] + ([path] if path else [])
        page.until("sent.length >= %d" % len(want), 1)
        time.sleep(.45 if name == "Clear" else .02)
        said = page.js("sent")
        if name == "Clear":   # nothing was on the TV yet: the letters may be left out, the TV's field must be empty
            if page.tv.text or said[-1:] != [path]:
                say("typing", "ab, then Clear: the page asked for %s, the TV has %r" % (said, page.tv.text))
        elif said != want:
            say("typing", "ab, then %s: expected %s, the page asked for %s" % (b["name"], want, said))
    # Every way to change the text after every other one: the TV follows.
    edits = [("type a", "document.execCommand('insertText', false, 'a')"), ("type two words", "document.execCommand('insertText', false, 'b c')"),
             ("erase one", "document.execCommand('delete')"), ("go to the start", "kbt.setSelectionRange(0, 0)"), ("select all", "kbt.select()"),
             ("type what is not allowed", "document.execCommand('insertText', false, '\u00e9!')"), ("clear", "kbClear()"), ("wait", "kbSync()")]
    page.js("kb.hidden && kbOpen(); kbClear()")
    for n in every_pair(len(edits)):
        page.js("kbt.focus(); " + edits[n][1])
    page.js("kbSync()")
    page.until("kbDone = false, kbQ.then(() => kbDone = true), true"), page.until("kbDone", 3)
    time.sleep(.1)
    if page.tv.text != page.js("kbt.value"):
        say("typing", "after every pair of edits the phone shows %r and the TV has %r" % (page.js("kbt.value"), page.tv.text))
    for error in page.errors:
        say("typing", "error in the page: " + error)
    return "text, then each of %d keys; %d pairs of edits" % (len(keys), len(edits) ** 2)


def busy(chrome):
    """A switch at work: until the TV has answered, a second tap on it or on its neighbours sends nothing, and the rest of the remote
    goes on as always."""
    page = Page(chrome, virtual_tv.load_remote())
    page.js("document.querySelector('footer').scrollIntoView(); fast = %d" % SPEED)
    first = {"pvt": ["mic", "cam", "rev"], "sct": ["cast", "adl", "ext", "kex", "btb"]}
    for panel, names in first.items():
        for name in names:
            page.until("!working.size", 5)
            see = page.look()
            page.clear()
            page.tv.ready.clear()
            page.tap(see[name], True)
            if page.until("document.getElementById('sure').open", .15):
                page.answer(True)
            if not page.until("working.has('%s')" % panel, 1):
                say("busy", name + " did not start")
            for other in names * 2:
                page.tap(see[other], True)
            if page.js("document.getElementById('sure').open"):
                say("busy", name + " at work, and a neighbour still asks its question")
                page.answer(False)
            page.js("k('Mute')")
            said = page.sent(2)
            if len(said) != 2 or said[1] != "key/Mute":
                say("busy", "%s at work, everything next to it tapped twice, then Mute: the page asked for %s" % (name, said))
            page.tv.ready.set()
            if not page.until("!working.size", 6):
                say("busy", name + " never came to rest")
    for error in page.errors:
        say("busy", "error in the page: " + error)
    return "each of 8 switches at work, the whole panel tapped twice"


def off(chrome):
    """The TV does not answer: every key is refused at once and nothing arrives later, no switch pretends to have worked, and when the
    TV is back everything works again."""
    page = Page(chrome, virtual_tv.load_remote())
    tv = page.tv
    keys = [b for b in remote_keys(page) if says(b["name"])]
    for up in (False, True):
        tv.up = up
        for b in keys:
            page.tap(b)
        said = page.sent(len(keys))
        page.arrived(len(keys))   # with the TV off too: one still on its way would reach the TV once it is on
        page.js("readLink()")
        if not page.until("document.getElementById('lnk').hidden == %s" % str(up).lower(), 3):
            say("off", "the warning is wrong while the TV is " + ("on" if up else "off"))
        if said != [says(b["name"]) for b in keys] or len(tv.got) != (len(keys) if up else 0):
            say("off", "TV %s: %d keys, %d requests, %d commands on the TV" % ("on" if up else "off", len(keys), len(said), len(tv.got)))
        page.clear()
    page.js("document.querySelector('footer').scrollIntoView(); fast = %d" % SPEED)
    for name in ("mic", "cast", "adl", "ext"):
        tv.up = False
        page.tap(page.look()[name], True)
        page.until("!working.size", 6)
        if not page.js("[pvt, sct].some(t => t.textContent.includes('did not answer') || t.textContent.includes('Not sent'))") or tv.got:
            say("off", name + " pressed with the TV off: the panel does not say that nothing was sent")
        tv.up = True
        page.js("readPrivacy(); readSecurity()")
        if not page.until("!!privacy && !!secState && !document.getElementById('%s').disabled" % name, 3):
            say("off", name + " does not come back with the TV")
    for error in page.errors:
        say("off", "error in the page: " + error)
    return "%d keys and 4 switches with the TV off, then on" % len(keys)


def questions(chrome):
    """The question before a critical button: only the red button is a yes. A double tap, Cancel, a tap outside, the Esc key and a tap
    on the keys behind it send nothing."""
    page = Page(chrome, virtual_tv.load_remote(), tall=844)
    tv, asked = page.tv, {
        "Standby": ("standby()", "key/Power"), "microphone": ("priv('mic')", "priv/mic/allow"), "camera": ("priv('cam')", "priv/cam/allow"),
        "Revoke": ("revoke(rev)", "priv/apps/revoke"), "Bluetooth off": ("secure('bt')", "sec/bt/off"), "Bluetooth on": ("secure('bt')", "sec/bt/on"),
        "Key expiry": ("secure('keys')", "sec/keys/never"), "Turn off": ("shutdown(offb)", "tune/off"), "Clean restart": ("restart(rst)", "tune/restart"),
        "Use the new address": ("moveTv()", "link/move")}
    open_ = "document.getElementById('sure').open"
    middle = lambda which: page.js("(r => [r.x + r.width / 2, r.y + r.height / 2])(document.querySelector('#sure button:%s-child').getBoundingClientRect())" % which)
    page.js("fast = %d; setInterval(() => document.querySelectorAll('footer button[id]:not([data-wip])').forEach(b => b.disabled = false), 5)" % SPEED)
    keys = [b for b in remote_keys(page) if not b["covered"]]
    count = 0
    for name, (call, path) in asked.items():
        for how in ("too early", "cancel", "outside", "esc", "yes"):
            page.until("!working.size && !restarting", 6)
            tv.off = False
            page.js("privacy = {mic_blocked: true, cam_blocked: true}; secState = {bt: '%s', keys: 'week'}; sent.length = 0; %s; 0" % ("off" if name.endswith("on") else "on", call))
            if not page.until(open_, 1):
                say("questions", name + " acts without asking")
                continue
            if how == "too early":   # the double tap: both taps land in the first 0.4 s, on the red button and outside
                for x, y in (middle("last"), (5, 5)):
                    page.js("askedAt = Date.now()")
                    page.land(x, y), page.lift(wait=True)
                if not page.js(open_):
                    say("questions", name + ": a tap in the first 0.4 s was taken as an answer")
                page.js("askedAt = 0; reply(false)")
            elif how == "esc":
                for kind in ("keyDown", "keyUp"):
                    page.cmd("Input.dispatchKeyEvent", type=kind, key="Escape", code="Escape", windowsVirtualKeyCode=27)
            else:
                page.js("askedAt = 0")
                x, y = middle("last") if how == "yes" else middle("first") if how == "cancel" else [(b["x"], b["y"]) for b in keys if b["y"] < 200 or b["y"] > 640][count % 5]
                page.land(x, y), page.lift(wait=True)
            page.until("!" + open_, 2)
            page.until("sent.length > 0", 2 if how == "yes" else .06)
            said = page.js("sent")
            if (path in said) != (how == "yes") or len(said) > 1:
                say("questions", "%s, %s: the page asked for %s" % (name, how, said or "nothing"))
            count += 1
    for error in page.errors:
        say("questions", "error in the page: " + error)
    return "%d questions, 5 answers each" % len(asked)


# Screens in CSS pixels, standing: phones from the narrowest (a closed folding one, 280) on, tablets, a poster. Lying: the same turned, then laptops, monitors, a 4K TV.
SCREENS = [(280, 653), (320, 480), (320, 568), (344, 882), (360, 640), (360, 780), (375, 667), (375, 812), (384, 832), (390, 664), (390, 844),
           (402, 874), (412, 915), (430, 932), (440, 956), (480, 854), (540, 720), (600, 960), (673, 841), (744, 1133), (768, 1024), (800, 1280), (834, 1194),
           (912, 1368), (1024, 1366), (1080, 1920)]
SCREENS += [(h, w) for w, h in SCREENS] + [(1024, 600), (1280, 720), (1366, 768), (1440, 900), (1536, 864), (2560, 1440), (3440, 1440), (3840, 2160)]
# What is wrong on the screen now: words out of their key, keys over other keys, a page wider than the screen, a remote taller than it
SEEN = """(() => {
  const keys = [...document.querySelectorAll('main button, #pad, #vol')].filter(e => e.checkVisibility()).map(e => [e, e.getBoundingClientRect()]), out = [];
  const name = e => e.id || e.getAttribute('aria-label') || e.textContent, box = document.createRange();
  for (const [key, k] of keys) for (const word of key.querySelectorAll('small')) {
    box.selectNodeContents(word); const w = box.getBoundingClientRect();
    if (w.left < k.left - 1 || w.right > k.right + 1 || w.top < k.top - 1 || w.bottom > k.bottom + 1) out.push('the word ' + word.textContent + ' leaves its key');
    else if (document.body.classList.contains('ls') && Math.min(w.left - k.left, k.right - w.right) < 3) out.push('the word ' + word.textContent + ' touches the side of its key');
  }
  keys.forEach(([a, x], i) => keys.slice(i + 1).forEach(([b, y]) => {
    if (Math.min(x.right, y.right) - Math.max(x.left, y.left) > 1.5 && Math.min(x.bottom, y.bottom) - Math.max(x.top, y.top) > 1.5) out.push(name(a) + ' is over ' + name(b));
  }));
  if (document.documentElement.scrollWidth > innerWidth) out.push('the page is wider than the screen');
  const small = Math.min(...keys.map(([, k]) => Math.min(k.width, k.height)));
  if (small < 25) out.push('a key of ' + small.toFixed(0) + ' px');
  return [out, Math.round(Math.max(...keys.map(([, k]) => k.bottom)) - innerHeight), +M.style.zoom, document.body.classList.contains('ls')];
})()"""


def screens(chrome, sizes=SCREENS):
    """Every layout on every size of screen: nothing cut, nothing over something else, and the whole remote in one screen
    from 360 x 640 standing and 640 x 360 lying. Then the phone is turned, the window made lower, and the phone's keyboard opened."""
    page = Page(chrome, virtual_tv.load_remote(), tall=844)
    size = lambda w, h: page.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=True)
    looks = 0
    for w, h in sizes:
        size(w, h)
        for name, cls in [*LAYOUTS.items(), ("Smart, left hand", "oh")]:
            page.js("left = %s; lay('%s'); scrollTo(0, 0)" % (str("left" in name).lower(), cls))
            wrong, over, _, _ = page.js(SEEN)
            looks += 1
            for what in wrong:
                say("screens", "%s on %d x %d: %s" % (name, w, h, what))
            if over > 0 and (w >= 360 and h >= 640 or w >= 640 and h >= 360):
                say("screens", "%s on %d x %d: the remote goes %d px below the screen" % (name, w, h, over))
    page.js("left = false; lay('oh')")
    zoom = "JSON.stringify([+(+M.style.zoom).toFixed(2), document.body.classList.contains('ls')])"
    for (w, h), kb, what in (((390, 844), "", "standing"), ((844, 390), "", "turned"), ((390, 844), "", "turned back"),
                             ((390, 600), "kb.hidden = false", "phone's keyboard open"), ((390, 844), "kb.hidden = true", "keyboard closed"), ((390, 600), "", "a lower window")):
        page.js(kb or "0")
        size(w, h)
        if kb:
            time.sleep(.3)
            now = page.js(zoom)
        else:
            page.js("lay('oh')") if what == "standing" else 0
            now = page.js(zoom) if page.until(zoom + (" != '%s'" % before if what != "standing" else " != ''"), 2) else before
        want = {"standing": [1, False], "turned back": [1, False], "phone's keyboard open": [1, False], "keyboard closed": [1, False]}.get(what)
        if want and json.loads(now) != want or what == "turned" and not json.loads(now)[1] or what == "a lower window" and json.loads(now)[0] >= 1:
            say("screens", "%s: size and shape %s" % (what, now))
        before = now
    return "%d screens, %d looks, turning and resizing" % (len(sizes), looks)


def lg(chrome):
    """The page of an LG TV, the same way: every key after every other one, and the keys that are off there send nothing."""
    return walk(chrome, {"LG, Smart": "oh", "LG, 90s": "r90"}, LG)


PARTS = [[walk], [hands, panels, questions, volume], [typing, busy, off, lg, screens]]   # one row after the other, the parts of a row together

def run(part):
    chrome, at, before = Chrome(), time.time(), len(findings)
    try:
        said = part(chrome)
        print("%-10s %-62s %5.1f s" % (part.__name__, said, time.time() - at), flush=True)
    except Exception as e:   # the test itself broke: never taken for a pass
        say(part.__name__, "the test stopped: %s: %s" % (type(e).__name__, str(e)[:300]))
    finally:
        chrome.close()


if __name__ == "__main__":
    began = time.time()
    for row in PARTS:
        threads = [threading.Thread(target=run, args=(part,)) for part in row if len(sys.argv) < 2 or part.__name__ in sys.argv[1:]]
        for thread in threads:
            thread.start()
            time.sleep(.5)   # one browser starts after the other: they are given their pipes by number
        for thread in threads:
            thread.join()
    for line in dict.fromkeys(findings):
        print("  FOUND  " + line)
    sys.exit("%d findings in %.0f s" % (len(dict.fromkeys(findings)), time.time() - began) if findings else print("nothing found in %.0f s" % (time.time() - began)))
