"""Self-check for remote_fast.py. Run: python test_remote_fast.py
Works on a temporary copy with its own secrets, so your real token, owner and pairing files are never touched."""
import ast, faulthandler, io, os, re, shutil, subprocess, sys, tempfile

faulthandler.dump_traceback_later(300, exit=True)  # a check that hangs (a lock taken twice) ends the run with a traceback

# Tripwire, on for the whole run (including the import of remote_fast.py): every attempt to open a connection,
# resolve a name or start a program is recorded and then refused, so this test never contacts or launches anything.
tried = []
WATCH = ("socket.connect", "socket.getaddrinfo", "socket.gethostby", "socket.sendto", "socket.sendmsg", "subprocess.",
         "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.startfile", "urllib.", "http.client.", "ftplib.", "smtplib.", "webbrowser.")


def _hook(name, args):
    if name.startswith(WATCH):
        tried.append((name, args[1] if name.startswith(("socket.connect", "subprocess.", "socket.sendto")) else args[0]))
        raise OSError("refused by the test tripwire: " + name)


sys.addaudithook(_hook)

here = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp()
shutil.copy(os.path.join(here, "remote_fast.py"), tmp)
open(os.path.join(tmp, "tv.txt"), "w").write("192.0.2.1:5555")  # documentation address, never contacted
path = os.path.join(tmp, "remote_fast.py")
ns = {"__name__": "t", "__file__": path}
exec(compile(open(path, encoding="utf-8").read(), path, "exec"), ns)
H, TOKEN, ADMIN = ns["H"], ns["TOKEN"], ns["ADMIN"]
sent = []
ns["tv"] = lambda cmd, tap=False: sent.append(cmd)  # nothing is sent to a TV


class F(H):
    server = type("Srv", (), {"server_address": ("192.0.2.7", 8765)})  # where the stand-in server "listens"

    def __init__(self, path, cookie="", ip="192.168.0.9"):
        self.client_address, self.path, self.headers, self.out = (ip, 1), path, ({"Cookie": cookie} if cookie else {}), None

    def reply(self, code, body=b"", ctype="", cookie="", location=""):
        self.out = (code, cookie)
        F.body, F.location = body, location  # the last answer, for the checks that read it


def get(path, **k):
    f = F(path, **k)
    f.do_GET()
    return f.out


def post(path, **k):
    f = F(path, **k)
    f.do_POST()
    return f.out


assert TOKEN != ADMIN
assert get("/" + TOKEN + "/")[0] == 404, "closed by default: no paired device yet"
code, cookie = get("/" + ADMIN + "/")
assert code == 200 and len(cookie) >= 40, "owner URL pairs a device"
assert cookie not in open(os.path.join(tmp, "device.txt")).read(), "only a hash is stored"
if os.name != "nt":
    for f in ("token.txt", "admin.txt", "device.txt"):
        assert os.stat(os.path.join(tmp, f)).st_mode & 0o777 == 0o600, f + " can be read by this user only"
    os.chmod(os.path.join(tmp, "admin.txt"), 0o644)  # as setup made it before 3.0.0
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"), {"__name__": "t0", "__file__": path})
    assert os.stat(os.path.join(tmp, "admin.txt")).st_mode & 0o777 == 0o600, "an old secret file readable by all is closed at the start"
    key_pem = os.path.join(tmp, "key.pem")
    open(key_pem, "w").write("x")
    os.chmod(key_pem, 0o644)  # as an openssl that does not close it, or a copy, may leave it
    ns["close_to_others"](key_pem)
    assert os.stat(key_pem).st_mode & 0o777 == 0o600, "key.pem readable by all is closed the same way"
    os.remove(key_pem)
start_code = open(path, encoding="utf-8").read().split('if __name__ == "__main__":')[1]
assert start_code.index("close_to_others(key)") < start_code.index("ctx.load_cert_chain(cert, key)"), "and the remote does it to key.pem at every start"
assert get("/" + TOKEN + "/")[0] == 404, "right secret without the cookie is refused"
assert get("/" + TOKEN + "/", cookie="dev=" + cookie)[0] == 200, "paired device works"
assert get("/" + TOKEN + "/", cookie="dev=forged")[0] == 404
assert post("/" + TOKEN + "/key/OK", cookie="dev=" + cookie)[0] == 200 and "KEYCODE_DPAD_CENTER" in sent[-1]
assert post("/" + TOKEN + "/key/OK; reboot", cookie="dev=" + cookie)[0] == 404, "only allowlisted keys"
assert post("/" + TOKEN + "/snd/Evil", cookie="dev=" + cookie)[0] == 404
assert post("/" + TOKEN + "/key/7", cookie="dev=" + cookie)[0] == 200 and sent[-1].endswith("KEYCODE_7"), "number pad"
assert post("/" + TOKEN + "/key/Audio", cookie="dev=" + cookie)[0] == 200 and sent[-1].endswith("KEYCODE_MEDIA_AUDIO_TRACK"), \
    "Audio: the next audio track, or the list of the app on screen"
assert post("/" + TOKEN + "/vol/down/2", cookie="dev=" + cookie)[0] == 200 and sent[-1] == "input keyevent KEYCODE_VOLUME_DOWN & input keyevent KEYCODE_VOLUME_DOWN & ", "volume bar presses the volume key"
assert post("/" + TOKEN + "/vol/up/6", cookie="dev=" + cookie)[0] == 404, "at most 5 volume steps per request"
assert post("/" + TOKEN + "/vol/up/1; reboot", cookie="dev=" + cookie)[0] == 404, "volume steps come from a fixed table"
assert post("/" + TOKEN + "/jump/Down", cookie="dev=" + cookie)[0] == 200 and sent[-1] == "input keyevent" + " KEYCODE_DPAD_DOWN" * 5, "a block jump is 5 arrow presses in one command"
assert sorted(ns["JUMPS"]) == ["Down", "Left", "Right", "Up"] and post("/" + TOKEN + "/jump/OK", cookie="dev=" + cookie)[0] == 404, "block jumps exist for the four arrows only"
assert post("/" + TOKEN + "/jump/Down", cookie="")[0] == 404, "a block jump needs a paired device"
pg = ns["page"]("x", False)
assert "html{touch-action:manipulation}" in pg and "maximum-scale" not in pg and "user-scalable" not in pg, \
    "a double tap anywhere on the page never zooms; two fingers still can"
assert "if (!quick || !e.cancelable || e.touches.length || e.target == kbt) return;\n  e.preventDefault();" in pg and "gesturestart" not in pg, \
    "nor in Safari on the iPhone, where touch-action is not enough: the second tap is stopped in the script (tried in test_combos.py)"
assert pg.count('onclick="gest(') == 2 and "gest(gestures);" in pg and "localStorage.gest == '1'" in pg, "the gesture has a switch, off unless this phone saved it on"
# "How can I do it?": the four gesture drawings are in the page, and the same drawings (plus xmlns) are the files of docs/features.md.
import xml.etree.ElementTree as ET
G = ns["GESTURES"]
assert sorted(G) == ["flick", "hold", "swipe", "tap"] and all(pg.count(svg) == 1 for svg in G.values()), "each gesture drawing is in the page once"
assert pg.count("<details id=how><summary><b>?</b>How can I do it?</summary>") == 1 and pg.count("<figure") == 4, "one help section under Gestures"
for name, svg in G.items():
    with open(os.path.join(here, "docs", "gestures", name + ".svg"), encoding="utf-8") as f:
        assert f.read() == svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1) + "\n", "docs/gestures/%s.svg is the page's drawing: rewrite it from GESTURES" % name
    ET.fromstring(svg)  # well formed
    assert "prefers-reduced-motion:reduce" in svg and "<title>" in svg and "://" not in svg, "%s: a title, a still frame for less motion, no address" % name
    with open(os.path.join(here, "docs", "features.md"), encoding="utf-8") as f:
        assert '<img src="gestures/%s.svg"' % name in f.read(), "docs/features.md shows %s" % name
    if os.path.exists(os.path.join(here, "make_package.py")):  # in the repository; the download has no make_package.py
        with open(os.path.join(here, "make_package.py"), encoding="utf-8") as f:
            assert '"docs/gestures/%s.svg"' % name in f.read(), "the download holds docs/gestures/%s.svg" % name
ids = re.findall(r'\bid="([^"]+)"', "".join(G.values()))
assert len(ids) == len(set(ids)), "no id twice among the drawings: they share one page"
with open(os.path.join(here, "docs", "features.md"), encoding="utf-8") as f:
    assert '\n## A touchpad replaces the arrow keys\n' in f.read() and 'section "A touchpad replaces the arrow keys"' in pg, "the page names a section of the guide that exists"
assert "  arrange();\n" in pg and "grid-template-columns:repeat(6,1fr)" in pg, "an app the TV does not have leaves no hole in the row"
# Keyboard: the one command with text from the phone in it. Letters, digits and spaces only, at most 40, never kept.
dev = "dev=" + cookie
assert post("/" + TOKEN + "/type/Stranger%20Things%202", cookie=dev)[0] == 200 and sent[-1] == "input text Stranger%sThings%s2", "typed text reaches the TV, a space as %s"
for bad in ("a%3Bb", "a%27b", "a%22b", "a%24b", "a%26b", "a%7Cb", "a%0Ab", "a%0Db", "a%25b", "a%5Cb", "a%60b", "%C3%A0", "a-b", "a.b", "a%2Fb", "a%09b", "x" * 41, ""):
    n = len(sent)
    assert post("/" + TOKEN + "/type/" + bad, cookie=dev)[0] == 404 and len(sent) == n, "refused, nothing sent: %r" % bad
assert post("/" + TOKEN + "/type/" + "x" * 40, cookie=dev)[0] == 200 and sent[-1] == "input text " + "x" * 40, "up to 40 letters in one go"
assert post("/" + TOKEN + "/type/abc", cookie="")[0] == 404 and post("/" + TOKEN + "/del/1", cookie="")[0] == 404, "typing needs a paired device"
assert post("/" + TOKEN + "/del/3", cookie=dev)[0] == 200 and sent[-1] == "input keyevent" + " KEYCODE_DEL" * 3, "erase 3 letters in one command"
assert all(post("/" + TOKEN + "/del/" + n, cookie=dev)[0] == 404 for n in ("0", "41", "-1", "1;reboot", "")), "1 to 40 erases only"
assert "kbClear = () => { clearTimeout(kbTimer); kbt.value = ''; kbSent = ''; kbFind || kbPost('del/%d');" % ns["TYPE_MAX"] in ns["page"]("x"), "Clear always sends the most erases, so letters the TV missed go too and a second tap still works"
assert post("/" + TOKEN + "/key/Enter", cookie=dev)[0] == 200 and sent[-1] == "input keyevent KEYCODE_ENTER", "the keyboard's Search button"
# An app whose search ignores typed letters (Prime Video): the whole text goes as its search link, only while it is on screen.
front, asked_front = ["Netflix"], []
def front_answer(*a, **k):
    asked_front.append(a[-1])
    pkg = {"Prime": "com.amazon.amazonvideo.livingroom", "Netflix": "com.netflix.ninja"}[front[0]]
    return "  topResumedActivity=ActivityRecord{5c2b1a1 u0 %s/com.example.MainActivity t42}\n" % pkg
adb_before, ns["adb"] = ns["adb"], front_answer
assert get("/" + TOKEN + "/kb", cookie=dev)[0] == 200 and ns["json"].loads(F.body) == {"find": False}, "Netflix takes typed letters"
n = len(sent)
assert post("/" + TOKEN + "/find/the%20matrix", cookie=dev)[0] == 404 and len(sent) == n, "no search link while Prime is not on screen"
front[0] = "Prime"
assert get("/" + TOKEN + "/kb", cookie=dev)[0] == 200 and ns["json"].loads(F.body) == {"find": True}, "Prime on screen: the page sends the text as a link"
assert asked_front[-1] == "dumpsys activity activities | grep -m1 -e topResumedActivity -e mResumedActivity", "only the line of the app on screen is read"
assert post("/" + TOKEN + "/find/the%20Matrix%202", cookie=dev)[0] == 200 \
    and sent[-1] == ns["WAKE"] + "am start -a android.intent.action.VIEW -d 'https://app.primevideo.com/search?phrase=the+Matrix+2' -p com.amazon.amazonvideo.livingroom", \
    "the Prime search link, a space as +, for the Prime app only"
for bad in ("a%27b", "a%3Bb", "a%26b", "a%3Fb", "a%3Db", "a%2Fb", "x" * 41, ""):
    n, m = len(sent), len(asked_front)
    assert post("/" + TOKEN + "/find/" + bad, cookie=dev)[0] == 404 and len(sent) == n and len(asked_front) == m, "refused before the TV is asked: %r" % bad
assert post("/" + TOKEN + "/find/abc", cookie="")[0] == 404, "a search link needs a paired device"
page_js = ns["page"]("x")
assert "if (kbFind) { if (v && v !== kbSent) kbPost('find/' + encodeURIComponent(v)); kbSent = v; return; }" in page_js \
    and "const kbEnter = () => kbFind ? (kbSync(), kbt.focus()) : kbKey('Enter');" in page_js, "the page sends the whole text, and Enter presses nothing in Prime"
ns["adb"] = adb_before
secret_word = "Zq7xWordNobodyTypes"
ns["EV"].clear(), post("/" + TOKEN + "/type/" + secret_word, cookie=dev)
ns["adb"] = front_answer
post("/" + TOKEN + "/find/" + secret_word, cookie=dev)
ns["adb"] = adb_before
get("/" + ADMIN + "/stats")
kept = repr(list(ns["EV"])) + repr(ns["ST"]) + F.body.decode("utf-8", "replace")
for name in os.listdir(os.path.dirname(path)):
    full = os.path.join(os.path.dirname(path), name)
    if os.path.isfile(full) and name != os.path.basename(path):
        with open(full, "rb") as f:
            kept += f.read().decode("utf-8", "replace")
assert sent[-2].endswith(secret_word) and "phrase=" + secret_word + "'" in sent[-1] and secret_word not in kept, \
    "typed text, and the same text as a search link, is not in the records, the counters, the owner panel or any file"
pg = ns["page"]("x", False)
assert "autocomplete=off autocorrect=off autocapitalize=off spellcheck=false" in pg and "<form" not in pg, "the field asks the phone not to remember or correct it"
kbjs = pg.split("// ---------------------------------------------------------------- Keyboard")[1].split("// ----------------")[0]
assert "Storage" not in kbjs and "cookie" not in kbjs and "kbPost('type/'" in kbjs, "the keyboard keeps nothing on the phone"
assert "if (document.hidden && !kb.hidden) kbClose()" in pg and "kbt.value = ''; kbSent = ''; kb.hidden = true" in pg, "the field is emptied when the panel closes or the page leaves the screen"
assert "@TYPE_MAX@" not in pg and "slice(0, 40)" in pg and "maxlength=40" in pg, "the page holds the same limit as the server"
ns["vol_get"] = lambda: {"v": 1, "max": 100}  # no adb in the test
assert get("/" + TOKEN + "/vol", cookie="dev=" + cookie)[0] == 200 and get("/" + TOKEN + "/vol")[0] == 404, "volume read needs a paired device"
assert post("/" + TOKEN + "/priv/mic/block", cookie="dev=" + cookie)[0] == 200 and sent[-1] == "cmd sensor_privacy enable 0 microphone", "privacy switch"
assert post("/" + TOKEN + "/priv/cam/allow", cookie="dev=" + cookie)[0] == 200 and sent[-1] == "cmd sensor_privacy disable 0 camera"
assert post("/" + TOKEN + "/priv/mic/erase", cookie="dev=" + cookie)[0] == 404, "privacy switches come from a fixed table"
assert post("/" + TOKEN + "/priv/apps/revoke", cookie="dev=" + cookie)[0] == 200 and "pm revoke $p ${a%:}; pm set-permission-flags $p ${a%:} user-set;;" in sent[-1], "revoke all is one fixed command, and marks the choice as a person's"
assert post("/" + TOKEN + "/priv/apps/revoke", cookie="dev=" + cookie) and "com." not in sent[-1], "no app name is ever put into the command by the server"
# What the TV reports is read, not assumed: feed privacy() a recorded answer and check what it understood.
ns["adb"] = lambda *a, **k: ("sensors=[\n{\nsensor=1\ntoggles={\ntoggle_type=1\nstate_type=1\n}\n}\n{\nsensor=2\ntoggles={\ntoggle_type=1\nstate_type=2\n}\n}\n]\n"
                             "@cam\nNumber of camera devices: 0\n@in\n  1. Port ID: 2; \"Built-In Mic\"; {AUDIO_DEVICE_IN_BUILTIN_MIC, @:bottom}\n"
                             "  2. Port ID: 3; \"HDMI In\"; {AUDIO_DEVICE_IN_HDMI, @:}\n@apps\n  Package [com.netflix.ninja] (1a2b):\n"
                             "        android.permission.RECORD_AUDIO: granted=true, flags=[ USER_SET]\n  Package [com.example.quiet] (3c4d):\n"
                             "  Package [com.example.app] (5e6f):\n        android.permission.RECORD_AUDIO: granted=true\n"
                             "        android.permission.CAMERA: granted=true\n"
                             "@shared\n  SharedUser [android.uid.systemui] (7a8b):\n        android.permission.CAMERA: granted=true, flags=[ SYSTEM_FIXED]\n"
                             "        android.permission.RECORD_AUDIO: granted=true\n  SharedUser [android.uid.nfc] (9c0d):\n"
                             "  SharedUser [com.example.shared] (1e2f):\n        android.permission.CAMERA: granted=true\n")
assert ns["privacy"]() == {"mic_blocked": True, "cam_blocked": False, "cameras": 0, "mics": ["Built-In Mic"],
                           "mic_apps": ["Netflix", "com.example.app"], "cam_apps": ["com.example.app"],
                           "mic_system": ["Android's screen (System UI)"], "cam_system": ["Android's screen (System UI)", "com.example.shared"]}, "privacy report is parsed from the TV's answer"
ns["adb"] = lambda *a, **k: ("users={\nuser_id=0\nis_enabled=false\nindividual_enabled_sensor={\nsensor=1\nis_enabled=true\n}\n}\n@cam\n@in\n  - tag name: Speaker\n  - tag name: Built-In Mic\n  - type: AUDIO_DEVICE_IN_BUILTIN_MIC   \n"
                             "  - tag name: FM Tuner\n  - type: AUDIO_DEVICE_IN_FM_TUNER\n@apps\n@shared\n")
assert (ns["privacy"]()["mic_blocked"], ns["privacy"]()["cam_blocked"]) == (True, False), "the block as Android 12 writes it"
assert ns["privacy"]()["mics"] == ["Built-In Mic"], "and its microphones: inputs only"
ns["adb"] = lambda *a, **k: "garbage"
assert ns["privacy"]() == {}, "an unreadable answer shows as no answer, never as a guessed state"
assert get("/" + TOKEN + "/privacy", cookie="dev=" + cookie)[0] == 200 and get("/" + TOKEN + "/privacy")[0] == 404, "privacy report needs a paired device"
assert post("/" + TOKEN + "/tune/run", cookie="dev=" + cookie)[0] == 200 and sent[-1] == ns["TUNE"]["run"] and sent[-1].endswith("; am kill-all; pm trim-caches 999G"), "optimize is one fixed command"
# An app opened during the screensaver would stay hidden behind it: the screensaver is ended first, and only then.
assert ns["WAKE"] == "dumpsys power | grep -q mWakefulness=Dreaming && input keyevent KEYCODE_WAKEUP; ", "no key for a TV that is on or in standby"
assert all(ns["launch"](app).startswith(ns["WAKE"] + "monkey -p " + pkg + " ") for app, (pkg, _) in ns["APPS"].items()), "every app button, the launcher too"
# Optimize never closes what is on screen; when the TV does not say what that is, it closes nothing.
assert '; [ -n "$fg" ] && for p in ' in ns["TUNE"]["run"] and 'case "$fg" in *"$p/"*) ;; *) am force-stop $p' in ns["TUNE"]["run"], "no answer: nothing is closed"
assert 'case "$fg" in *"$p/"*) ;;' in sent[-1] and "io.freemytv" not in sent[-1], "optimize skips the app on screen and never names the launcher"
assert post("/" + TOKEN + "/tune/restart", cookie="dev=" + cookie)[0] == 200 and sent[-1] == ns["TUNE"]["run"] + "; reboot", "clean restart is one fixed command"
assert post("/" + TOKEN + "/tune/off", cookie="dev=" + cookie)[0] == 200 and sent[-1] == "reboot -p", "a complete turn off is one fixed command"
assert post("/" + TOKEN + "/tune/wipe", cookie="dev=" + cookie)[0] == 404
calls = []
ns["adb"] = lambda *a, **k: calls.append(a) or ("" if len(calls) < 3 else "answer")
assert ns["ask"]("question") == "answer" and calls[1][0] == "connect", "a TV that does not answer is connected again and asked once more"
ns["adb"] = lambda *a, **k: "MemTotal:        1727336 kB\nMemAvailable:     755988 kB\n@disk\n/dev/block/x   7651016 1809612   5693948  25% /data\n@up\n14563.73 46033.10\n@os\n14\n2025-07-05\n@layers\n  Current WebView package (name, version): (com.google.android.webview, 157.0.8103.40)\n    lastUpdateTime=2026-11-09 10:00:00\n    versionName=2024-05-01 S+\n@bt\n0\n@nfc\nfalse\n@net\n1\nnull\n"
assert ns["CVE"] == {} and ns["missing"]("14", "2025-07-05") == {}, "without the list file nothing is claimed"
ns["CVE"] = {"made": "2026-01-02", "bulletins": {
    "2025-07": [["CVE-2025-1", "system", "RCE", "Critical", "13,14"]],                      # the TV already has this month
    "2025-08": [["CVE-2025-2", "system", "RCE", "Critical", "13,14"], ["CVE-2025-3", "framework", "EoP", "High", "15,16"]],
    "2025-09": [["CVE-2025-4", "framework", "EoP", "High", "14"], ["CVE-2025-5", "system", "DoS", "Critical", "14,15"]]}}
assert ns["missing"]("14", "2025-07-05") == {"critical": 2, "high": 1, "remote": ["CVE-2025-2"], "reach": {"unknown": ["CVE-2025-2"]}, "play": {}, "first": "2025-08", "last": "2025-09",
                                             "made": "2026-01-02"}, "only later bulletins and only this Android version are counted"
ns["CVE"]["bulletins"]["2025-09"].append(["CVE-2026-0059", "system", "RCE", "High", "14"])
assert ns["missing"]("14", "2025-07-05")["reach"] == {"unknown": ["CVE-2025-2"], "bluetooth": ["CVE-2026-0059"]}, "flaws grouped by how they arrive"
assert ns["missing"]("14", "2025-09-01") == {} and ns["missing"]("14", "") == {}, "a patched or unknown TV gets no list"
old = ns["CVE"]
ns["CVE"] = {"made": "2025-07-01", "bulletins": {m: [["CVE-%s" % m, "system", "EoP", "High", "11,14" if m == "2025-01" else "14"]]
                                                 for m in ("2025-01", "2025-02", "2025-03", "2025-04", "2025-05", "2025-06")}}
assert ns["missing"]("11", "2024-12-01")["ended"] == "2025-01" and ns["missing"]("11", "2025-03-01")["high"] == 0, \
    "a version the bulletins stopped listing is marked as out of support, even when it shows no flaws"
assert ns["missing"]("9", "2024-12-01")["ended"] == "before 2025-01" and "ended" not in ns["missing"]("14", "2024-12-01"), \
    "never listed: out of support before the list starts; a supported version is not marked"
assert "m.ended" in ns["page"]("x"), "the page says so"
lb = ns["loopback"]
assert lb("127.0.0.1") and lb("[::1]") and lb("[::ffff:127.0.0.1]") and lb("[::1%lo]"), "only the TV itself can reach these"
assert not (lb("*") or lb("[::]") or lb("0.0.0.0") or lb("[2001:db8::1a]") or lb("192.168.1.5")), "these can be reached from the network"
ns["CVE"] = old
# Known flaws panel: each way in marked closed, not present, open, needing an app or unknown, from what the TV reports now.
ns["CVE"]["bulletins"]["2025-09"] += [["CVE-2026-28639", "system", "RCE", "Critical", "14"], ["CVE-2026-0073", "system", "RCE", "Critical", "14"]]
known = ns["missing"]("14", "2025-07-05")
rows = {r["way"]: r for r in ns["shield"](known, False, False)}
assert [r["way"] for r in ns["shield"](known, False, False)] == ["nfc", "bluetooth", "adb", "unknown", "app"], "the ways in a fixed order"
assert rows["nfc"]["state"] == "absent" and rows["nfc"]["cves"] == ["CVE-2026-28639"], "no NFC reader: not present"
assert rows["bluetooth"]["state"] == "closed" and rows["bluetooth"]["by"] == "tv", "Bluetooth off on the TV itself: closed, not by this app"
assert rows["nfc"]["by"] == "tv", "no NFC reader: not present on the TV, never claimed by this app"
mine = {r["way"]: r for r in ns["shield"](known, False, False, ["bt/off"])}
assert mine["bluetooth"]["by"] == "app" and "switch" in mine["bluetooth"]["why"], "Bluetooth off with this remote's switch: solved by this app"
assert {r["way"]: r["by"] for r in ns["shield"](known, True, False, ["bt/off"])}["bluetooth"] == "tv", "the switch was used but Bluetooth is on now: not claimed"
assert all(r["by"] == "tv" for r in ns["shield"](known, False, False, ["bt/off"]) if r["state"] in ("open", "unknown")), "an open way is never credited to this app"
assert rows["adb"]["state"] == "open" and "needs it" in rows["adb"]["why"], "network debugging, which the remote needs, is never claimed closed"
assert rows["unknown"]["state"] == "unknown"
assert rows["app"] == {"way": "app", "state": "needs", "by": "tv", "count": known["critical"] + known["high"] - len(known["remote"]), "why": rows["app"]["why"]}
assert rows["app"]["count"] == 2, "the flaws that need an app on the TV are counted, not listed"
assert "closes none of these" in rows["app"]["why"] and "REDUCED" not in ns["page"]("x", True), "no credit for flaws the remote does nothing about"
assert "does not keep it off" in rows["bluetooth"]["why"] and "turned off on the TV itself" not in rows["bluetooth"]["why"], "who turned Bluetooth off is not guessed"
on = {r["way"]: r["state"] for r in ns["shield"](known, True, True)}
assert on["nfc"] == on["bluetooth"] == "open", "an NFC reader, Bluetooth on: open"
unsaid = {r["way"]: r["state"] for r in ns["shield"](known, None, None)}
assert unsaid["nfc"] == unsaid["bluetooth"] == "unknown", "the TV does not say: never claimed closed"
assert ns["shield"]({}, False, False) == [], "no list: nothing claimed"
# Wi-Fi: closed only when the TV says it is off. Fixes that also come with a Google Play system update: named, with what the TV has.
ns["CVE"]["bulletins"]["2025-09"].append(["CVE-2026-49878", "system", "RCE", "High", "14"])
ns["CVE"]["play"] = {"2025-09": ["CVE-2026-49878", "CVE-2025-4"]}
known = ns["missing"]("14", "2025-07-05")
assert known["play"] == {"CVE-2026-49878": "2025-09"}, "only flaws usable from a distance"
doors = {w: ns["shield"](known, False, False, wireless=w)[2] for w in (None, False, True)}
assert all(d["way"] == "adb" and d["state"] == "open" for d in doors.values()) and [w for w in doors if "turn it off" in doors[w]["why"]] == [True], \
    "Wireless debugging on: said, with what to do"
wifi = lambda on, play="": [r for r in ns["shield"](known, False, False, (), on, play) if r["way"] == "wifi"][0]
assert [wifi(on)["state"] for on in (True, None, False)] == ["open", "open", "closed"] and wifi(False)["by"] == "tv", "Wi-Fi off closes it, silence does not"
assert "so it does not have it" in wifi(True, "2024-05-01")["why"] and "may be in already" in wifi(True, "2025-10-01")["why"] \
    and wifi(True, "2025-10-01")["state"] == "open" and "does not say the date" in wifi(True)["why"], "a newer update is a maybe, never a CLOSED"
assert not any("Google Play" in r["why"] for r in ns["shield"](known, False, False) if r["way"] != "wifi"), "only where the bulletin lists it"
assert sum(len(r.get("cves", [])) for r in ns["shield"](known, False, False)) == len(known["remote"]), "every flaw from a distance is in exactly one way"
ns["CVE"] = {}
assert ns["health"]() == {"missing": {}, "ram_free": 738, "ram_total": 1686, "disk_free": 5560, "disk_total": 7471, "seconds": 14563, "hours": 4,
                          "android": "14", "patch": "2025-07-05", "webview": "157.0.8103.40", "play_services": "2026-11-09",
                          "play_system": "2024-05-01", "bluetooth": False, "nfc": False, "wifi": True, "wireless_debugging": False, "shield": []}, "optimize panel numbers are parsed from the TV's answer"
ns["adb"] = lambda *a, **k: "garbage"
assert ns["health"]() == {}
assert get("/" + TOKEN + "/health", cookie="dev=" + cookie)[0] == 200 and get("/" + TOKEN + "/health")[0] == 404, "optimize panel needs a paired device"
assert post("/" + TOKEN + "/sec/cast/off", cookie="dev=" + cookie)[0] == 200 and sent[-1] == "pm disable-user --user 0 com.google.android.apps.mediashell", "security switch"
assert post("/" + TOKEN + "/sec/ads/limit", cookie="dev=" + cookie)[0] == 200 and sent[-1] == "settings put secure limit_ad_tracking 1"
assert post("/" + TOKEN + "/sec/cast/uninstall", cookie="dev=" + cookie)[0] == 404, "security switches come from a fixed table"
ns["adb"] = lambda *a, **k: "\n#next#\n".join((
    "null", "com.example.launcher/com.example.Listener", "0", "0", "No operations.", "", "null", "1\n0",
    "LISTEN 0 0 0.0.0.0:8008 0.0.0.0:* uid:10050 ino:1 sk:0\nLISTEN 0 0 *:5555 *:* uid:2000 ino:2 sk:0\n"
    "LISTEN 0 0 127.0.0.1:4000 0.0.0.0:* uid:10050 ino:3 sk:0\nLISTEN 0 0 *:40000 *:* uid:19998 ino:4 sk:0\nLISTEN 0 0 *:41000 *:* ino:5 sk:0\n",
    "package:com.example.cast uid:10050\npackage:com.netflix.ninja uid:10070\n",
    "UID NAME\n 2000 adbd\n19998 some@1.0-daemon\n10050 com.example.cast\n", "", "null", "0", "    versionName=2.0\n", "null\nnull\n", ""))
assert ns["security"]() == {"accessibility": [], "listeners": ["com.example.launcher"], "location_on": False, "hotword_on": False,
                            "installers": [], "usage": [], "ads_limited": False, "cast": "on", "unused": "none", "keys": "week", "bt": "off", "home_version": "2.0", "home_off": "",
                            "vpn": [], "vpn_always": "", "vpn_lockdown": False, "trusted": [],
                            "ports": [[5555, "network debugging (adb, what this remote uses)", "adbd"], [8008, "Cast", "com.example.cast"],
                                      [40000, "unknown", "some@1.0-daemon"], [41000, "unknown", "the system"]]}, "security report is parsed from the TV's answer"
ns["adb"] = lambda *a, **k: "garbage"
# Unused services: "on" while one of the TV's unused services is enabled, "off" when all the ones it has are disabled.
def sec_answer(installed, disabled, expiry="null", listeners="null", vpn_set="null\nnull", vpn_now="", home=""):
    return "\n#next#\n".join(["null", listeners, "0", "0", "", "", "null", "0\n0", "", installed, "UID NAME\n", disabled, expiry, "1", home,
                              vpn_set, vpn_now])
ns["adb"] = lambda *a, **k: sec_answer("package:com.android.adservices.api uid:10001\npackage:com.android.nearby.halfsheet uid:10002\n",
                                       "package:com.android.adservices.api\n")
assert ns["security"]()["unused"] == "on", "one unused service still enabled"
# What the TV does not say is never shown as off, closed or a factory value.
def sec_said(location, hotword, expiry="null"):
    part = sec_answer("", "", expiry=expiry).split("\n#next#\n")
    part[2:4] = [location, hotword]
    ns["adb"] = lambda *a, **k: "\n#next#\n".join(part)
    said = ns["security"]()
    return said["location_on"], said["hotword_on"], said["keys"]
assert sec_said("null", "null") == (None, None, "week"), "not said: not called off (null is Android's own 7 days for the keys)"
assert sec_said("0", "0", "0") == (False, False, "never") and sec_said("3", "1", "604800000") == (True, True, "week")
assert sec_said("0", "0", "86400000")[2] == "other", "one day set by hand is not called 7 days"
assert "Voice hotword: the TV does not say" in ns["page"]("x") and "Location: the TV does not say" in ns["page"]("x") \
    and "Open doors" in ns["page"]("x") and "join('') : ' none'" not in ns["page"]("x"), "the page has a line for what the TV does not say"
# The Philips app that handles the Input key message is no unused service: on, it changes nothing; Off leaves it, On enables it.
ns["adb"] = lambda *a, **k: sec_answer("package:com.android.adservices.api uid:10001\npackage:fusion.android.tv.demo uid:10002\n",
                                       "package:com.android.adservices.api\n")
assert ns["security"]()["unused"] == "off", "fusion.android.tv.demo on does not count"
assert "fusion.android.tv.demo" not in ns["SEC"]["unused/off"] and " fusion.android.tv.demo;" in ns["SEC"]["unused/on"], \
    "never turned off; On turns it back on where an older version turned it off"
assert ns["security"]()["home_version"] == "", "no Free My TV on the TV: no version, no line"
# Free My TV turned off on the TV (Google Play Protect can do that to an app it rates as harmful): CHECK, never ok.
fmt, fmt_user = "package:io.freemytv uid:10140\n", "    versionName=2.0.0\n"
ns["adb"] = lambda *a, **k: sec_answer(fmt, "", home=fmt_user)
assert (ns["security"]()["home_version"], ns["security"]()["home_off"]) == ("2.0.0", ""), "installed and on: the ok line"
ns["adb"] = lambda *a, **k: sec_answer(fmt, "package:io.freemytv\n", home=fmt_user)
assert ns["security"]()["home_off"] == "disabled", "in the list of disabled apps"
ns["adb"] = lambda *a, **k: sec_answer(fmt, "", home=fmt_user + "    User 0: ceDataInode=1 installed=true hidden=false suspended=true distractionFlags=0 stopped=false enabled=0\n")
assert ns["security"]()["home_off"] == "suspended", "Android reports it suspended"
ns["adb"] = lambda *a, **k: sec_answer("", "package:io.freemytv\n")
assert (ns["security"]()["home_version"], ns["security"]()["home_off"]) == ("", ""), "not installed: no line at all"
assert "grep -e versionName= -e ' suspended=true'" in ns["SEC_ASK"], "one dumpsys for the version and the suspended state"
assert all("TURNED OFF on the TV (' + j.home_off" in ns["page"]("x", o) for o in (True, False)), "the CHECK line on both pages"
ns["adb"] = lambda *a, **k: sec_answer("package:com.android.adservices.api uid:10001\npackage:com.android.nearby.halfsheet uid:10002\n",
                                       "package:com.android.adservices.api\npackage:com.android.nearby.halfsheet\n")
assert ns["security"]()["unused"] == "off", "all unused services the TV has are disabled"
assert post("/" + TOKEN + "/sec/unused/off", cookie="dev=" + cookie)[0] == 200 and sent[-1].startswith("for p in com.android.adservices.api ") \
    and sent[-1].endswith("; do pm disable-user --user 0 $p; done"), "unused services switch disables, never uninstalls"
assert post("/" + TOKEN + "/sec/unused/on", cookie="dev=" + cookie)[0] == 200 and sent[-1].endswith("; do pm enable $p; done")
# Key expiry: "never" only when the TV reports 0 (null = factory 7 days); the choice is saved; commands come from a fixed table.
ns["adb"] = lambda *a, **k: sec_answer("", "", expiry="0")
assert ns["security"]()["keys"] == "never", "0 means accepted keys never expire"
assert post("/" + TOKEN + "/sec/keys/never", cookie="dev=" + cookie)[0] == 200 and sent[-1] == "settings put global adb_allowed_connection_time 0"
assert open(ns["KEYS_FILE"]).read() == "never", "the choice is saved for the next start"
assert post("/" + TOKEN + "/sec/keys/week", cookie="dev=" + cookie)[0] == 200 and sent[-1].endswith("adb_allowed_connection_time 604800000")
assert post("/" + TOKEN + "/sec/keys/1", cookie="dev=" + cookie)[0] == 404, "only the two fixed values can be set"
# Key expiry repair: with "never" saved and the TV back on its factory value, reading the panel sets it again and reads it back.
ns["time"].sleep = lambda s: None
answers = iter([sec_answer("", ""), "0\n"])  # the panel read (expiry back to null), then the read-back after repairing
ns["adb"] = lambda *a, **k: next(answers)
post("/" + TOKEN + "/sec/keys/never", cookie="dev=" + cookie)
sent.clear()
assert ns["security"]()["keys"] == "never" and sent == ["settings put global adb_allowed_connection_time 0"], "saved choice is put back and read back"
os.remove(ns["KEYS_FILE"])
ns["adb"] = lambda *a, **k: sec_answer("", "")
sent.clear()
assert ns["security"]()["keys"] == "week" and sent == [], "no saved choice: the TV is left alone"
# Link to the TV: what adb says about it, and the reconnect action (adb connect, never kill-server).
TVN = ns["TV"]
for row, want in ((TVN + "\tdevice", "device"), (TVN + "\tunauthorized", "unauthorized"), (TVN + "\toffline", "offline"),
                  ("192.0.2.77:5555\tdevice", "none"), ("", "none")):
    ns["adb"] = lambda *a, row=row, **k: "List of devices attached\n" + row + "\n"
    assert ns["link_state"]() == want, row
# VPN on the TV: the always-on app (and whether it blocks traffic outside it) and the owner of each VPN connected now.
vpn_tv = "package:com.example.vpn uid:10123\npackage:com.example.home uid:10124\n"
ns["adb"] = lambda *a, **k: sec_answer(vpn_tv, "", vpn_now="Transports: WIFI|VPN Capabilities: INTERNET&NOT_RESTRICTED OwnerUid: 10123")
r = ns["security"]()
assert r["vpn"] == ["com.example.vpn"] and r["vpn_always"] == "" and not r["vpn_lockdown"], "the app behind a connected VPN, by its user id"
ns["adb"] = lambda *a, **k: sec_answer(vpn_tv, "", vpn_set="com.example.vpn\n1")
r = ns["security"]()
assert r["vpn"] == ["com.example.vpn"] and r["vpn_always"] == "com.example.vpn" and r["vpn_lockdown"], "always-on VPN, nothing outside it"
ns["adb"] = lambda *a, **k: sec_answer(vpn_tv, "", vpn_set="x;reboot\n1")
assert ns["security"]()["vpn"] == [] and ns["security"]()["vpn_always"] == "", "only a package name is taken from the TV's answer"
assert "grep -o 'Transports: [A-Z|]*VPN[^]]*OwnerUid: [0-9]*'" in ns["SEC_ASK"], "a VPN over Wi-Fi reads WIFI|VPN"
# Trusted apps: owner only, only a name the last check showed, kept in trusted.txt, nothing sent to the TV.
ns["adb"] = lambda *a, **k: sec_answer(vpn_tv, "", listeners="com.example.home/com.example.home.Listener", vpn_set="com.example.vpn\n0")
assert ns["security"]()["trusted"] == [] and ns["FLAGGED"] == {"com.example.vpn", "com.example.home"}
before = len(sent)
assert post("/" + TOKEN + "/trust/com.example.vpn", cookie="dev=" + cookie)[0] == 404, "a paired phone cannot trust: owner only"
assert post("/" + ADMIN + "/trust/com.example.other")[0] == 404, "a name the check did not show cannot be trusted"
assert post("/" + ADMIN + "/trust/com.example.vpn%0Aevil.app")[0] == 404 and post("/" + ADMIN + "/trust/")[0] == 404, "package names only"
assert post("/" + ADMIN + "/trust/com.example.vpn")[0] == 200 and open(ns["TRUST_FILE"]).read() == "com.example.vpn\n", "kept for the next start"
assert ns["security"]()["trusted"] == ["com.example.vpn"] and ns["EV"][0][1:] == ("app trusted by the owner", "com.example.vpn"), "shown and recorded"
assert len(sent) == before, "trusting sends nothing to the TV"
ns["adb"] = lambda *a, **k: sec_answer("", "")
ns["security"]()
assert post("/" + ADMIN + "/untrust/com.example.vpn")[0] == 200 and ns["trusted"]() == set(), "a trusted app can be taken back even when the check no longer shows it"
os.remove(ns["TRUST_FILE"])
owner_page, plain_page = ns["page"]("x", True), ns["page"]("x", False)
assert "window.secTrust = " in owner_page and "window.secTrust = " not in plain_page, "the trust buttons are on the owner page only"
assert "line(j.vpn, 'VPN (sees all the traffic of the TV)')" in plain_page, "both pages show the VPN line"
# The "?" next to each switch of the Privacy and Security panels and each action button, with its text, on both pages.
for p in (owner_page, plain_page):
    for key in ("mic", "cam", "cast", "adl", "ext", "kex", "btb", "rev", "tunebtn", "rst", "offb", "sngb"):
        assert p.count(f"onclick=\"help('{key}',this)\"") == 1 and p.count(f"\n  {key}: '") == 1, key + ": a ? and what it does"
    assert p.count("<p class=hlp hidden></p>") == (8 if p is owner_page else 7), "one help line under each row of switches and under each action button"
    # Smart, the layout for one hand: first in the Layout control and the default, the touchpad on the side of the hand,
    # mirrored for the left hand (a Hand choice shown with Smart only).
    assert p.index("lay('oh')\">Smart</button>") < p.index("lay('')\">Touch</button>"), "Smart first in the Layout control"
    assert "if (saved == null) saved = localStorage.lay || 'oh';" in p and "lay(saved == null ? 'oh' : saved);" in p, "Smart is the default"
    assert 'onclick="hand(false)">Right hand</button>' in p and 'onclick="hand(true)">Left hand</button>' in p, "the Hand choice"
    assert ".oh .pad{order:6;grid-column:span 2;height:calc(300px + (2 - var(--rows,2)) * 76px + var(--more,0px))}" in p and ".oh.lh main{direction:rtl}" in p, "touchpad under the thumb, mirrored for the left hand"
    assert ".ic small{" in p and "direction:ltr}" in p.split(".ic small{")[1][:140], "the words of the keys are never mirrored: Vol+, not +Vol"
    assert ".oh .app{height:calc(68px + var(--grow,0px))}" in p and ".oh .apps{" not in p, "Smart: taller apps, no gap under them"
    assert "const room = document.body.classList.contains('oh') ? Math.min(59, left) : 0" in p and "apps.style.marginTop = room - grow * rows + 'px';" in p, "Smart: the whole remote up to 59 px lower, where the screen has room"
    assert ".oh .mid{order:2;" in p and ".oh .dock .pill:last-child{order:3;" in p and '.oh .mid [aria-label="Play/Pause"]{order:1}' in p \
        and ".oh .nav [aria-label=Back],.oh .nav [aria-label=Menu]{order:-1}" in p and ".oh [aria-label=Mute]{order:-1}" in p, "Smart: keys that harm away from the keys used most"
# Critical buttons ask before they act: in each function the question comes before the request, and no key sends Power by itself.
for start, sends in (("const standby =", "k('Power')"), ("const shutdown =", "press("), ("const priv =", "press("), ("const revoke =", "press("), ("const secure =", "press("),
                     ("const moveTv =", "press("), ("const restart =", "press(")):
    body = owner_page.split(start, 1)[1]
    assert 0 <= body.find("await sure(") < body.index(sends), start + " asks for a confirmation first"
# The question is the remote's own window: Cancel comes first, a tap in the first 0.4 s is not heard, anything but the red button is a no.
for p in (owner_page, plain_page):
    assert p.count("confirm(") == 1 and "if (!box.showModal) return answer(confirm(" in p, "the browser's own question only where there is no other"
    assert p.count("<dialog id=sure ") == 1 and p.index('onclick="reply(false)">Cancel') < p.index('onclick="reply(true)"'), "Cancel first"
    assert "if (Date.now() - askedAt > 400) box.close(yes ? 'yes' : '')" in p and "box.returnValue = ''; askedAt" in p and "if (!box.open) answer(box.returnValue == 'yes')" in p, "yes only from the red button"
    assert not re.search(r"await sure\(.*\) \|\| ", p), "a yes is always sent: nothing that changed behind the question drops it"
assert owner_page.count("k('Power')") == 1 and 'onclick="standby()"' in plain_page, "Standby goes through its question only"
assert "press Power to turn the TV off" not in owner_page, "Power is standby: it is never offered as a way to cut the TV off"
# Every key with an icon says what it does: a word under the icon, the same word a screen reader speaks.
words = re.findall(r'<button (?:disabled data-wip title="Work in progress" )?class="ic[^>]*aria-label="([^"]+)"><svg.*?</svg><small>([^<]+)</small></button>', plain_page)
assert all(spoken == shown for spoken, shown in words) and [shown for _, shown in words] == \
    ["Back", "Home", "Menu", "Keyboard", "Language", "Vol+", "Mute", "Vol-", "Standby", "Play/Pause", "Input", "Ch+", "Ch-"], "a word under every icon"
# What nobody has tried on a real TV yet stays in its place, switched off, and says so: the flick, the song finder.
off = lambda p: [re.search(r"id=\w+|data-g=\d|aria-label=\"[^\"]+|onclick=\"[^\"]+", b)[0] for b in re.findall(r"<button disabled data-wip[^>]*>", p)]
assert not ns["TRIAL"] and off(plain_page) == ["data-g=0", "data-g=1", "id=sngb"] and off(owner_page)[-1] == "id=sngo", off(plain_page)
assert plain_page.count("data-wip>Work in progress</p>") == 2 and "querySelector('#gst [data-wip]') && localStorage.gest" in plain_page, "a flick saved on earlier is off too"
assert "if (document.querySelector('#' + id + '[data-wip]')) return;" in plain_page, "and nothing is asked for it"
# Off means that nothing is sent: `disabled` stops a click, not the finger landing, so a key that is off carries no command at all.
acts = lambda p: [b for b in re.findall(r"<button disabled[^>]*>", p) if "onpointer" in b or "ontouch" in b or "onmouse" in b]
assert acts(plain_page) == acts(owner_page) == [] and """onpointerdown="k('Audio')" aria-label="Language\"""" in plain_page, "Language is on: tried on a real TV"
ns["TRIAL"] = True
assert "<button disabled data-wip" not in ns["page"]("x", True) and "data-wip>Work" not in ns["page"]("x", True), "trial.txt with on: everything can be tried"
ns["TRIAL"] = False
assert owner_page.count("onclick=\"help('sngo',this)\"") == 1 and "id=sngo" not in plain_page, "the song finder switch is on the owner page only"
# Each help text is one whole JavaScript string: an apostrophe left unescaped (What's) would stop the whole page script.
helps = plain_page.split("const HELP = {\n", 1)[1].split("\n};", 1)[0].splitlines()
assert len(helps) == 13 and all(re.fullmatch(r"  \w+: '(?:[^'\\]|\\.)*',?", h) for h in helps), "every help text is a well-formed string"
# Every switch goes through flip(): it shows that it is working and sends one command however often it is tapped.
assert not re.search(r"press\('(?:priv|sec|song)/", owner_page), "no switch sends its command around flip()"
assert owner_page.count("flip({panel: ") == 4 and all(t in plain_page for t in
    ("if (working.has(panel)) return Promise", "working.has('sng')", "ask('pvt', ", "ask('sct', ", "n == flips[panel] && show(j)")), \
    "privacy, revoke, song and security; no refresh writes over a switch at work"
# Scrolling back to a panel never greys what it already knows: only ask() may dim, and only a panel that knows nothing.
assert plain_page.count("'...')") == 1 and "if (!known) {" in plain_page and plain_page.count("new IntersectionObserver") == 1 \
    and plain_page.count("\nonView('") == 5, "five panels, one way to ask"
# Song finder: off by default (the TV is not asked), switched by the owner only; on, it reads the TV's media sessions.
song_seen = []
ns["adb"] = lambda *a, **k: (song_seen.append(a[-1]), "")[1]
assert get("/" + TOKEN + "/song", cookie="dev=" + cookie)[0] == 200 and ns["json"].loads(F.body) == {"off": True} and song_seen == [], \
    "off by default: the TV is not asked"
assert post("/" + TOKEN + "/song/on", cookie="dev=" + cookie)[0] == 404 and not os.path.exists(ns["SONG_FILE"]), "a paired phone cannot switch it on"
assert post("/" + ADMIN + "/song/on")[0] == 200 and open(ns["SONG_FILE"]).read() == "on" \
    and ns["EV"][0][1] == "song finder switched on by the owner", "the owner switches it on, and it is recorded"
sessions = ("    package=com.google.android.youtube.tv\n      state=PlaybackState {state=PAUSED, position=1000, buffered position=0}\n"
            "      metadata: size=5, description=A video, A channel, null\n"
            "    package=com.spotify.tv.android\n      state=PlaybackState {state=PLAYING, position=2000, buffered position=0}\n"
            "      metadata: size=9, description=Song, with a comma, Artist, Album\n#end#\n")
ns["adb"] = lambda *a, **k: (song_seen.append(a[-1]), sessions)[1]
assert get("/" + TOKEN + "/song", cookie="dev=" + cookie)[0] == 200 \
    and ns["json"].loads(F.body) == {"title": "Song, with a comma, Artist, Album", "app": "Spotify", "playing": True}, "the app that plays, by its button name"
assert "dumpsys media_session | grep -E '^ *(package=|state=|metadata: )'; echo '#end#'" == song_seen[-1], "only three kinds of line leave the TV"
now_playing = ns["now_playing"]
assert now_playing(sessions.replace("PLAYING", "PAUSED")) == {"title": "A video, A channel", "app": "YouTube", "playing": False}, \
    "nothing plays: the first that says what it holds, empty fields left out"
assert now_playing("package=com.example.music\nstate=PlaybackState {state=3, position=0}\nmetadata: size=2, description=Old, Android, null\n#end#") \
    == {"title": "Old, Android", "app": "com.example.music", "playing": True}, "Android 13 and before write the state as a number"
assert now_playing("package=bad name;rm\nstate=null\nmetadata: size=1, description=X\x07" + "y" * 300 + "\n#end#") \
    == {"title": "X" + "y" * 199, "app": "", "playing": False}, "an odd package name is left out, unprintable characters dropped, 200 characters at most"
assert now_playing("package=com.example.music\nmetadata: null\n#end#\n") == {"title": ""}, "no app says what it plays"
assert ns["song"]() == {"title": "Song, with a comma, Artist, Album", "app": "Spotify", "playing": True}
ns["adb"] = lambda *a, **k: ""
assert ns["song"]() == {}, "no answer from the TV"
assert post("/" + ADMIN + "/song/off")[0] == 200 and ns["song"]() == {"off": True}, "switched off: the TV is not asked again"
os.remove(ns["SONG_FILE"])
# Bluetooth switch and kept choices: the last press is saved; a choice the TV undid by itself is recorded and set again.
ns["adb"] = lambda *a, **k: sec_answer("", "")
assert ns["security"]()["bt"] == "on"
assert post("/" + TOKEN + "/sec/bt/off", cookie="dev=" + cookie)[0] == 200 and sent[-1] == ns["SEC"]["bt/off"]
assert sent[-1].startswith("cmd bluetooth_manager disable; ") and sent[-1].endswith(" -ge 33 ] || svc bluetooth disable"), "Android 12 has another word for it"
# A press that never reached the TV is not answered "ok", and is not kept: the TV would seem to undo a choice it never got.
os.remove(ns["CHOICES_FILE"])
tv_was, ns["tv"] = ns["tv"], lambda *a, **k: False
assert post("/" + TOKEN + "/sec/bt/off", cookie="dev=" + cookie)[0] == 503 and ns["saved_choices"]() == [], "dropped: said so, not kept"
assert post("/" + TOKEN + "/sec/keys/never", cookie="dev=" + cookie)[0] == 503 and not os.path.exists(ns["KEYS_FILE"]), "nor a key expiry"
ns["tv"] = tv_was
post("/" + TOKEN + "/sec/unused/off", cookie="dev=" + cookie)
post("/" + TOKEN + "/sec/bt/on", cookie="dev=" + cookie)
post("/" + TOKEN + "/sec/bt/off", cookie="dev=" + cookie)
assert ns["saved_choices"]() == ["unused/off", "bt/off"], "one kept choice per switch, the last press wins"
assert all(p.replace("com.android.", "com.google.android.").replace("compute.services", "compute") in ns["UNUSED"] for p in ns["UNUSED"][:4]), \
    "each service under both its names: Android's and Google's"
demo = "package:com.android.nearby.halfsheet\npackage:com.android.adservices.api\n"
bt_log = ("01-02 10:00:00.000 Disabled due to APPLICATION_REQUEST by com.android.shell\n"
          "01-02 11:00:00.000  Enabled  due to SYSTEM_BOOT by android\n")
ask_seen = []
obeys = True   # whether the TV does what it is sent
def tv_answers(*a, **k):  # the TV undid both; asked why, it gives its start reason and its Bluetooth enable log
    ask_seen.append(a[-1])
    if "bluetooth_manager" in a[-1]:
        return "reboot,ota\n#next#\n" + bt_log
    done = sent if obeys else []
    return ("0" if ns["SEC"]["bt/off"] in done else "1") + "\n#next#\n" + demo + "#next#\n" \
        + (demo if ns["SEC"]["unused/off"] in done else "package:com.android.adservices.api\n")
ns["time"].sleep = lambda s: None
ns["adb"] = tv_answers
sent.clear()
ns["keep_choices"]("after a TV restart")
assert sent == [ns["SEC"]["unused/off"], ns["SEC"]["bt/off"]], "both undone choices are set again"
log = open(ns["CHANGES_FILE"]).read()
assert "Bluetooth was on again (TV start reason: reboot,ota; turned on by: android, system boot) (after a TV restart), set back" in log \
    and "unused service was enabled again (after a TV restart)" in log, "and written down, Bluetooth with why it came back"
assert [q for q in ask_seen if "bluetooth_manager" in q] == [ns["BT_WHY_ASK"]] and "| grep -E ' (Enabled|Disabled) |requested to \\['" in ns["BT_WHY_ASK"], \
    "the radio's address and name are filtered out on the TV"
# "set back" is written only when the TV, asked again, follows the choice.
obeys = False
sent.clear(); ns["TOLD"].clear()
ns["keep_choices"]("the TV refuses")
log = open(ns["CHANGES_FILE"]).read()
assert log.count("NOT set back: the TV did not obey (the TV refuses)\n") == 2 and "(the TV refuses), set back" not in log, "refused: written as not set back"
assert any("Bluetooth was on again" in e[1] and "NOT set back" in e[1] for e in ns["EV"]), "and the owner is told so"
calls_left = [1]
ns["adb"] = lambda *a, **k: tv_answers(*a, **k) if calls_left and (calls_left.pop() or True) else ""
open(ns["CHOICES_FILE"], "w").write("unused/off\n")
ns["keep_choices"]("the TV went silent")
assert "sent back, the TV did not answer (the TV went silent)\n" in open(ns["CHANGES_FILE"]).read(), "no answer: neither claimed nor denied"
open(ns["CHOICES_FILE"], "w").write("unused/off\nbt/off\n"); os.remove(ns["CHANGES_FILE"])
obeys = True; ns["TOLD"].clear(); sent.clear(); ns["adb"] = tv_answers
ns["keep_choices"]("after a TV restart")
# Why Bluetooth came back, as Android 10 to 14 and Android 15 write it; the newest enable is the last line.
bt_why = ns["bt_why"]
assert bt_why("cold,powerkey\n#next#\n" + bt_log) == "TV start reason: cold,powerkey; turned on by: android, system boot"
assert bt_why("\n#next#\n2026-01-02 11:00:00.000 +0100 \tPackage [com.vendor.rc] requested to [Enable]. \tReason is ENABLE_DISABLE_REASON_APPLICATION_REQUEST\n") \
    == "turned on by: com.vendor.rc, application request", "the Android 15 wording"
assert bt_why("\n#next#\n01-02 11:00:00 Enabled by com.example.app\n") == "turned on by: com.example.app", "no reason given (older Android)"
assert bt_why("\n#next#\n") == "" and bt_why("") == "", "nothing said: nothing added"
assert bt_why("x; rm -rf /\n#next#\n") == "TV start reason: xrm-rf", "a start reason keeps only plain characters"
ns["adb"] = lambda *a, **k: "0\n#next#\n" + demo + "#next#\n" + demo                                 # the TV kept both
sent.clear()
ns["keep_choices"]("after a TV restart")
assert sent == [], "nothing undone: nothing sent"
# The same undone choice is told once in 10 minutes; tv-changes.log keeps every one, and it is set back every time.
ns["adb"] = tv_answers
sent.clear()
told = lambda: sum("TV changed, not by this remote" in e[1] for e in ns["EV"])
before = told()
ns["keep_choices"]("2 min after the TV started")
assert told() == before and open(ns["CHANGES_FILE"]).read().count("Bluetooth was on again") == 2 \
    and sent[-1] == ns["SEC"]["bt/off"], "told once, written down and set back each time"
# Watched packages: told and written down when the TV has one on, never changed; off or absent, nothing is said.
seen = "package:org.droidtv.gel\npackage:org.droidtv.candeebug\n" + demo
assert ns["watched_on"]("0\n#next#\n" + seen + "#next#\npackage:org.droidtv.candeebug\n") == ["org.droidtv.gel"]
assert ns["watched_on"]("0\n#next#\n" + seen + "#next#\n" + seen) == [] and ns["watched_on"]("0\n#next#\n" + demo + "#next#\n") == []
ns["adb"] = lambda *a, **k: "0\n#next#\n" + seen + "#next#\npackage:org.droidtv.candeebug\n" + demo  # gel on, the kept choices followed
sent.clear()
before = told()
ns["keep_choices"]("after a TV restart")
assert sent == [] and told() == before + 1 and "watched service enabled: org.droidtv.gel (after a TV restart), not changed" \
    in open(ns["CHANGES_FILE"]).read() and ns["EV"][0][1] == "TV changed, not by this remote: watched service enabled: org.droidtv.gel", \
    "a watched package that is on is told and written down, and nothing is sent to the TV"
ns["keep_choices"]("after a TV restart")
assert told() == before + 1 and open(ns["CHANGES_FILE"]).read().count("watched service enabled") == 2, "told once in 10 minutes"
assert not any(p in ns["SEC"]["unused/off"] or p in ns["SEC"]["unused/on"] for p in ns["WATCHED"]), "no switch touches a watched package"
# The link keeper notices a TV restart by its uptime going down, and then looks at the kept choices; while Bluetooth
# is kept off it also asks whether Bluetooth is on, every 5 seconds, and sets it off at once, at most once a minute.
ns["link_state"] = lambda: "device"
ns["time"].sleep = lambda s: None


def run_keeper(answers):
    looks, asked, it = [], [], iter(answers)
    ns["keep_choices"] = lambda why: looks.append(why)
    ns["adb"] = lambda *a, **k: (asked.append(a[-1]), next(it))[1]  # no answer left: StopIteration ends the loop
    try:
        ns["keep_linked"]()
    except StopIteration:
        pass
    return looks, asked


looks, asked = run_keeper(["5000.0 1", "5030.0 1", "40.0 1"])
assert looks == ["after a TV restart"], "one look, after the uptime went down"
assert asked[0] == "cat /proc/uptime; settings get global bluetooth_on", "Bluetooth kept off: asked with the uptime"
looks, _ = run_keeper(["5000.0 1\n0", "5005.0 1\n1", "5010.0 1\n1", "5015.0 1\n0"])
assert looks == ["83 min after the TV started"], "Bluetooth on while the TV was on: set off at once, then not again within a minute"
looks, _ = run_keeper(["5000.0 1\n0", "40.0 1\n1", "45.0 1\n1"])
assert looks == ["after a TV restart"], "the look after a restart counts as the look of that minute"
open(ns["CHOICES_FILE"], "w").write("unused/off\n")
looks, asked = run_keeper(["5000.0 1", "5005.0 1"])
assert looks == [] and set(asked) == {"cat /proc/uptime"}, "Bluetooth not kept off: only the uptime is asked"
os.remove(ns["CHOICES_FILE"]); os.remove(ns["CHANGES_FILE"])
calls = []
ns["adb"] = lambda *a, **k: calls.append(a) or ""
assert post("/" + TOKEN + "/link/reconnect", cookie="dev=" + cookie)[0] == 200 and calls == [("connect", TVN)], "reconnect only connects"
assert post("/" + TOKEN + "/link/kill", cookie="dev=" + cookie)[0] == 404, "no other link action exists"
ns["adb"] = lambda *a, **k: "garbage"
assert ns["security"]() == {}
assert get("/" + TOKEN + "/security", cookie="dev=" + cookie)[0] == 200 and get("/" + TOKEN + "/security")[0] == 404, "security report needs a paired device"
# The remote adapts to the TV it finds. Three recorded answers: the tested TV, an older Android TV of another maker
# with no sound settings and one app, and an answer that is not an answer.
tv_answer = lambda brand, model, release, sdk, packages, settings: "\n#next#\n".join(
    (brand, model, release, sdk, "".join("package:%s\n" % p for p in packages), "".join("%s=1\n" % s for s in settings)))
ns["adb"] = lambda *a, **k: tv_answer("Philips", "UHD Android TV", "14", "34", [p for p, _ in ns["APPS"].values()], ns["SOUND_KEYS"] + ("adb_enabled",))
assert ns["profile"]() == {"brand": "Philips", "model": "UHD Android TV", "android": "14", "sdk": 34, "apps": list(ns["APPS"]),
                           "sound": True, "preset": "", "blocks": True}, "the tested TV gets everything"
for name, values in ns["SND_VALUES"].items():
    settings = "".join("%s=%s\n" % kv for kv in zip(ns["SOUND_KEYS"], values)) + "adb_enabled=1\n"
    ns["adb"] = lambda *a, **k: "\n#next#\n".join(("Philips", "TV", "14", "34", "", settings))
    assert ns["profile"]()["preset"] == name, "the page is told which sound preset the TV has now: " + name
    assert ns["SND"][name] == "; ".join("settings put global %s %s" % kv for kv in zip(ns["SOUND_KEYS"], values)), "a preset writes its four values"
settings = "".join("%s=%s\n" % kv for kv in zip(ns["SOUND_KEYS"], (1, 1, 50, 41)))
ns["adb"] = lambda *a, **k: "\n#next#\n".join(("Philips", "TV", "14", "34", "", settings))
assert ns["profile"]()["preset"] == "", "values set by hand on the TV match no preset, and none is shown as chosen"
assert len(set(ns["SND_VALUES"].values())) == len(ns["SND_VALUES"]), "no two presets have the same values"
ns["adb"] = lambda *a, **k: tv_answer("Sony<script>", "BRAVIA 4K GB", "9", "28", ["com.netflix.ninja", "com.example.other"], ["adb_enabled", "sound_bass"])
assert ns["profile"]() == {"brand": "Sonyscript", "model": "BRAVIA 4K GB", "android": "9", "sdk": 28, "apps": ["Netflix"],
                           "sound": False, "preset": "", "blocks": False}, "another TV gets only what it has, and its name is cleaned"
ns["adb"] = lambda *a, **k: "garbage"
assert ns["profile"]() == {}, "an unreadable answer hides nothing and claims nothing"
assert get("/" + TOKEN + "/tv", cookie="dev=" + cookie)[0] == 200 and get("/" + TOKEN + "/tv")[0] == 404, "the TV profile needs a paired device"
pg0 = ns["page"]("x")
assert "[hidden]{display:none!important}" in pg0 and "if (!('sdk' in j)) return;" in pg0, "what the TV lacks is hidden; no answer hides nothing"
assert ns["VOL_GET"].endswith("|| media volume --stream 3 --get"), "the volume is read with the old command form when the new one fails"
assert get("/" + TOKEN + "/stats", cookie="dev=" + cookie)[0] == 404, "status panel is owner only"
assert get("/" + ADMIN + "/stats")[0] == 200
assert get("/" + ADMIN + "/", ip="8.8.8.8")[0] == 404, "non-LAN client refused"
for _ in range(5):
    get("/wrong/", ip="192.168.0.77")
assert get("/" + TOKEN + "/", cookie="dev=" + cookie, ip="192.168.0.77")[0] == 404, "5 wrong secrets lock the address"
assert get("/" + ADMIN + "/", ip="192.168.0.77")[0] == 404, "a locked address cannot go on guessing the owner secret"
assert get("/" + ADMIN + "/", cookie="dev=" + cookie, ip="192.168.0.77")[0] == 200, "the owner secret on a paired phone still gets in"
for _ in range(4):
    get("/wrong/", ip="192.168.0.78")
assert ns["FAILS"]["192.168.0.78"][0] == 4
ns["FAILS"]["192.168.0.78"] = (4, 0)  # as if the last wrong secret were more than 5 minutes old
get("/wrong/", ip="192.168.0.78")
assert ns["FAILS"]["192.168.0.78"][0] == 1, "wrong secrets older than 5 minutes are forgotten: one slip a day never adds up to a lockout"
ns["FAILS"]["192.168.0.77"] = (5, 0)  # the lockout time has passed
import threading as _th
start, looked, real_code = _th.Barrier(40), [], ns["take_pair_code"]
ns["take_pair_code"] = lambda secret: looked.append(secret) or _th.Event().wait(0.2)  # a guess being looked at holds on: all overlap


def guess():
    start.wait(5)  # all 40 leave together
    get("/wrong/", ip="192.168.0.79")


guesses = [_th.Thread(target=guess) for _ in range(40)]
[g.start() for g in guesses], [g.join() for g in guesses]
ns["take_pair_code"] = real_code
assert len(looked) == 5 and ns["FAILS"]["192.168.0.79"][0] == 5, \
    "of 40 wrong secrets sent at the same moment, 5 are looked at and 35 refused unread: the limit holds, the address is locked"
assert get("/" + TOKEN + "/", cookie="dev=" + cookie, ip="192.168.0.77")[0] == 200, "a lockout ends by itself after 5 minutes"
# Wrong secrets sent by another web page (the browser marks them) are refused but counted apart: a site the phone visits
# cannot lock the remote out on it. A program that forges the marks gets a count of its own, not unlimited guesses.
own = {"Sec-Fetch-Site": "same-origin", "Origin": "https://192.0.2.7:8765"}  # the remote's own page (F's server address)


def marked(path, ip, headers, cookie="", post=False):
    f = F(path, cookie=cookie, ip=ip)
    f.headers = dict(f.headers, **headers)
    f.do_POST() if post else f.do_GET()
    return f.out


site = "192.0.2.80"
for marks in ({"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}, {"Origin": "https://evil.example"}, {"Origin": "null"},
              {"Origin": "http://192.0.2.7:8765"}, {"Sec-Fetch-Site": "cross-site", "Origin": "https://192.0.2.7:8765"}):
    ns["FAILS"].clear(), ns["EV"].clear()
    assert all(marked("/wrong/", site, marks)[0] == 404 for _ in range(10)), "still refused: %r" % marks
    assert site not in ns["FAILS"] and ns["EV"][-1][1] == "wrong token from another web page", "never counted for the address itself: %r" % marks
    assert marked("/" + TOKEN + "/", site, {"Sec-Fetch-Site": "none"}, cookie="dev=" + cookie)[0] == 200, "a bookmark or typed address still opens the remote"
    assert marked("/" + TOKEN + "/key/OK", site, own, cookie="dev=" + cookie, post=True)[0] == 200 and marked("/" + TOKEN + "/vol", site, {"Sec-Fetch-Site": "same-origin"}, cookie="dev=" + cookie)[0] == 200, \
        "and the remote's own page still works on that phone: %r" % marks
    assert ns["FAILS"][site + " other site"][0] == 5 and marked("/" + TOKEN + "/", site, marks, cookie="dev=" + cookie)[0] == 404, \
        "the marked ones have a count of their own, which locks out only requests marked the same way: %r" % marks
ns["FAILS"].clear()
for _ in range(5):
    marked("/wrong/", site, own)
    marked("/wrong/", "192.0.2.81", {"Sec-Fetch-Site": "none"})
assert ns["FAILS"][site][0] == ns["FAILS"]["192.0.2.81"][0] == 5 and marked("/" + TOKEN + "/", site, {}, cookie="dev=" + cookie)[0] == 404, \
    "wrong secrets from the remote's own page or a top-level navigation count for the address as before"
ns["FAILS"].clear()
# A page left open when the pairing ends: its question every 20 seconds is refused and counted, so it must stop at the first refusal.
assert "if (r.status == 404) { clearInterval(linkTimer); return {state: 'refused'}; }" in ns["page"]("x") and "const linkTimer = setInterval(readLink, 20000)" in ns["page"]("x") \
    and "refused: 'The remote no longer accepts this page" in ns["page"]("x"), "a refused page stops asking and says so, or it locks its own phone out"
assert "do_handshake_on_connect=False" in open(path).read() and "self.connection.do_handshake()" in open(path).read(), \
    "the encrypted handshake runs in each connection's own thread, never while accepting"
foot = ns["page"]("x", True).split("<footer>")[1].split("</footer>")[0]
assert "onpointerdown" not in foot and "b.onpointerdown" not in ns["STATS_JS"], "below the remote nothing acts on the first touch: a scroll that starts there flips nothing"
assert "onpointerdown=\"s(" not in ns["page"]("x"), "a sound preset is chosen on click too"
assert "optimize.disabled = restarting = true" in ns["page"]("x") and "if (restarting) return" in ns["page"]("x") and "el.disabled = true;" in ns["page"]("x"), "Optimize and Clean restart run one at a time"
assert all(ord(c) < 128 for c in ns["page"]("x", True)), "page is plain ASCII"
assert "Remove an app" not in ns["page"]("x", True), "no guided removal of apps, on any TV"

# --- Stays local: the code has no way to call out except adb to the TV (plus two read-only Windows tools for the traffic watch).
src = open(path, encoding="utf-8").read()
tree = ast.parse(src)
mods = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
assert mods == {"collections", "hashlib", "hmac", "ipaddress", "json", "os", "re", "secrets", "socket", "ssl", "subprocess", "sys",
                "threading", "time", "http.server", "urllib.parse", "webos"}, "imports changed: review the list, standard library only (webos is webos.py, next to this file)"
# No third-party package anywhere: every script of the project imports only the standard library, so there is no
# package name an assistant could have invented (slopsquatting) and nothing to install with pip.
if hasattr(sys, "stdlib_module_names"):  # Python 3.10 and later; older versions skip this one check
    for f in sorted(x for x in os.listdir(here) if x.endswith(".py")):
        t = ast.parse(open(os.path.join(here, f), encoding="utf-8").read())
        used = {a.name for n in ast.walk(t) if isinstance(n, ast.Import) for a in n.names} | {n.module for n in ast.walk(t) if isinstance(n, ast.ImportFrom) and n.level == 0}
        ours = {x[:-3] for x in os.listdir(here) if x.endswith(".py")}  # a file of this folder is not a package from outside
        assert not {m.split(".")[0] for m in used} - set(sys.stdlib_module_names) - ours, f"{f}: imports a package outside the standard library"
names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
assert not names & {"eval", "exec", "compile", "__import__", "getattr", "globals", "vars", "importlib"}, "no dynamic code or hidden lookups"
attrs = lambda mod: {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == mod}
assert attrs("subprocess") <= {"run", "Popen", "PIPE", "DEVNULL", "TimeoutExpired"}
assert attrs("socket") <= {"socket", "AF_INET", "SOCK_DGRAM", "create_connection"}
assert attrs("os") <= {"path", "getpid", "open", "fdopen", "O_WRONLY", "O_CREAT", "O_TRUNC", "chmod", "stat", "name"}, \
    "os is used for file paths, the own process id and files only this user can read"
calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)]
for c in calls:
    if isinstance(c.func.value, ast.Name) and c.func.value.id == "subprocess":
        prog = ast.unparse(c.args[0].elts[0]) if isinstance(c.args[0], ast.List) else "?"
        args = ast.unparse(c.args[0]) if isinstance(c.args[0], ast.List) else "?"
        # The one exception: this same Python running precheck.py from this folder, only to find the TV again by its identity.
        assert prog in ("ADB", "'tasklist'", "'netstat'") or args == "[sys.executable, os.path.join(_dir, 'precheck.py'), '--tvs']", \
            "only adb, tasklist, netstat and precheck.py --tvs are ever started: " + args
        assert not any(k.arg == "shell" for k in c.keywords), "never through a shell on the computer"
    if c.func.attr in ("connect", "create_connection", "connect_ex", "sendto"):
        assert ast.unparse(c.args[0]).startswith("(TV.split(':')[0], "), "the only address ever dialled is the TV from tv.txt"

# Same thing at run time: the real functions (not the stand-ins above) are driven and every attempt is checked.
del tried[:]
ns2 = {"__name__": "t2", "__file__": path}
exec(compile(src, path, "exec"), ns2)  # a fresh copy with the real tv() and vol_get()
if os.name != "nt":
    ns2["NOWIN"] = 0  # the Windows-only "no console window" flag
ns2["tv"]("input keyevent KEYCODE_HOME"), ns2["vol_get"](), ns2["stats"]()
try:
    ns2["lan_ip"]()
except OSError:
    pass
TVA, ADBP = ns2["TV"], ns2["ADB"]
assert tried, "the tripwire saw the attempts"
for name, what in tried:
    if name.startswith("subprocess."):
        cmd = what if isinstance(what, str) else subprocess.list2cmdline(list(what))  # Windows reports one command line, Linux a list
        assert cmd == subprocess.list2cmdline([ADBP, "connect", TVA]) or cmd.startswith(subprocess.list2cmdline([ADBP, "-s", TVA, "shell"])), "unexpected program: %r" % (what,)
    else:
        assert (what[0] if isinstance(what, tuple) else what) == TVA.split(":")[0], "unexpected address: %s %r" % (name, what)

# A shell that stops reading (a stalled link fills its pipe) is ended after 2 s and the tap goes through a fresh one;
# a tap that cannot reach the TV within a second is dropped, never sent late.
import threading as _th, time as _time


class _Pipe:
    def __init__(self, stuck):
        self.stuck, self.killed, self.lines = stuck, _th.Event(), []

    def write(self, line):
        if self.stuck:
            self.killed.wait(10)
            raise BrokenPipeError("the shell was ended")
        self.lines.append(line)

    def flush(self):
        pass


class _Shell:
    made = []

    def __init__(self, *a, **k):
        self.stdin = _Pipe(stuck=not _Shell.made)  # the first shell is stalled, the next one reads
        _Shell.made.append(self)

    def poll(self):
        return None

    def kill(self):
        self.stdin.killed.set()


ns3 = {"__name__": "t3", "__file__": path}
exec(compile(src, path, "exec"), ns3)
ns3["adb"] = lambda *a, **k: ""
ns3["subprocess"] = type("SP", (), {"Popen": _Shell, "PIPE": -1, "DEVNULL": -3, "TimeoutExpired": subprocess.TimeoutExpired})
t = _time.time()
ns3["tv"]("input keyevent KEYCODE_HOME", tap=True)
assert 1.5 < _time.time() - t < 5 and len(_Shell.made) == 2 and _Shell.made[1].stdin.lines == [b"input keyevent KEYCODE_HOME\n"], \
    "a stalled shell is ended after 2 s and the tap is sent through a fresh shell"
ns3["_lock"].acquire()
t = _time.time()
ns3["tv"]("input keyevent KEYCODE_POWER", tap=True)
ns3["_lock"].release()
assert _time.time() - t < 2 and _Shell.made[1].stdin.lines == [b"input keyevent KEYCODE_HOME\n"], "a tap that cannot get through in 1 s is dropped"
clock = [0.0]  # time.sleep is a stand-in by now, so the slow answer moves this clock instead
ns3["time"] = type("T", (), {"perf_counter": staticmethod(lambda: clock[0]), "time": staticmethod(_time.time)})
ns3["adb"] = lambda *a, **k: clock.__setitem__(0, clock[0] + 3.5)  # adb connect answers after 3.5 s: the TV was unreachable
ns3["_sh"] = None
ns3["tv"]("input keyevent KEYCODE_POWER", tap=True)
assert len(_Shell.made) == 2, "a tap that waited for a slow connect is dropped, not sent late"
ns3["tv"]("settings put global x 1")
assert len(_Shell.made) == 3 and _Shell.made[2].stdin.lines == [b"settings put global x 1\n"], "the remote's own settings still wait and go through"

# The page cannot load from, or send to, anywhere but the server it came from.
# One exception, on the owner page only: the link that pairs the phone app (android/, ios/) with this very server.
outside = r"[a-z][a-z0-9+.-]*://|\b(src|href|action)\s*="
assert ns["app_link"](("192.0.2.7", 8765), "ticket-1") == "" and "<a" not in ns["page"]("x", True), "no certificate fingerprint yet: no link"
assert not ns["TICKETS"], "and no ticket is made for a link that is not shown"
pem = ns["ssl"].DER_cert_to_PEM_cert(b"first certificate") + ns["ssl"].DER_cert_to_PEM_cert(b"second")
ns["PIN"] = ns["cert_pin"](pem)
assert ns["PIN"] == ns["hashlib"].sha256(b"first certificate").hexdigest(), "the fingerprint is the SHA-256 of the first certificate, as it travels (DER)"
link = ns["app_link"](("192.0.2.7", 8765), "ticket-1")
assert link == f"sga95-tvremote://192.0.2.7:8765/ticket-1?t={TOKEN}&pin={ns['PIN']}", "the app link holds the listening address, a ticket, the plain secret and the fingerprint"
droid = ns["app_link"](("192.0.2.7", 8765), "ticket-1", True)
assert droid == (f"intent://192.0.2.7:8765/ticket-1?t={TOKEN}&pin={ns['PIN']}#Intent;scheme=sga95-tvremote;package=io.github.sga95.tvremote;"
                 f"S.browser_fallback_url=https%3A%2F%2F192.0.2.7%3A8765%2F{TOKEN};end"), "on Android only the app's own package can take the link"
assert 'package="io.github.sga95.tvremote"' in open(os.path.join(here, "android", "AndroidManifest.xml")).read() if os.path.exists(os.path.join(here, "android")) else True
assert '"Host"' not in src and "headers.get('Host'" not in src, "the address in the link is never taken from what a visitor sent"
# The home-screen icon: inside the page (two tags, the same picture), so no browser asks the server for one.
import base64
icon_tags = f'<link rel=apple-touch-icon href="{ns["HOME_ICON"]}"><link rel=icon href="{ns["HOME_ICON"]}">'
for p in (ns["page"]("x", False, link), ns["page"]("x", True, link)):
    assert p.count(icon_tags) == 1 and p.count("data:") == 2, "both pages carry the icon, the only data in the page"
png = base64.b64decode(ns["HOME_ICON"].removeprefix("data:image/png;base64,"))
assert ns["HOME_ICON"].startswith("data:image/png;base64,") and png[:8] == b"\x89PNG\r\n\x1a\n", "a PNG picture"
assert png[16:24] == (180).to_bytes(4, "big") * 2, "180 x 180, the size of an iPhone home screen"
mkicon = os.path.join(here, "ios", "mkicon.py")
if os.path.exists(mkicon):  # in the repository, not in the download: the app's own picture, drawn again (about 6 seconds)
    icon_ns = {"__name__": "mkicon"}
    exec(compile(open(mkicon, encoding="utf-8").read(), mkicon, "exec"), icon_ns)
    out = os.path.join(tmp, "icon180.png")
    icon_ns["main"](180, out)
    assert open(out, "rb").read() == png, "HOME_ICON is ios/mkicon.py 180: draw it again and paste it"
assert not re.search(outside, ns["page"]("x", False, link).replace(icon_tags, ""), re.I), "the plain remote never shows the app link"
pg = ns["page"]("x", True, link).replace(icon_tags, "")
assert pg.count(f'<a id=app href="{link}">Open in the app</a>') == 1 and len(re.findall(r"<a\b", pg)) == 1, "the owner page has exactly one link"
pg = pg.replace(f'<a id=app href="{link}">', "")
assert pg.count("a.href = j.link") == 1, "the page changes one link only: its own, with the one the owner panel sends"
pg = pg.replace("a.href = j.link", "")
assert not re.search(outside, pg, re.I), "no outside address, no other link, no form in the page"
# The ticket in the link: it pairs one app, once, from the address the owner page was sent to, within 10 minutes.
# It is not a secret of the remote: it opens no page and sends no key. The owner secret is never in the link.
phone, other = "192.168.0.31", "192.168.0.32"


def ticket_of(ip):
    assert get("/" + ADMIN, ip=ip)[0] == 200
    href = re.search(r'<a id=app href="([^"]+)"', F.body.decode()).group(1)
    assert ADMIN not in href, "the owner secret is not in the link"
    return re.fullmatch(r"sga95-tvremote://192\.0\.2\.7:8765/([A-Za-z0-9_-]{8,128})\?t=%s&pin=%s" % (TOKEN, ns["PIN"]), href).group(1)


ticket_of(other)  # the other address holds a ticket of its own
t1 = ticket_of(phone)
assert 590 < ns["TICKETS"][phone][1] - ns["time"].time() <= 600, "a ticket lasts 10 minutes"
assert len(t1) == 22 and "    ticket = secrets.token_urlsafe(16)\n" in src, "a ticket is 16 bytes from the system's generator of secrets, never a number that can be guessed"
assert post("/" + t1 + "/key/OK", ip=phone)[0] == 404 and get("/" + t1 + "/vol", ip=phone)[0] == 404, "a ticket sends no key and reads nothing"
assert post("/" + t1, ip=phone)[0] == 404, "and it pairs by GET only"
assert get("/" + t1, ip=other)[0] == 404, "a ticket works only from the address it was given to, even if the other address has one too"
devices = len(ns["DEVS"])
code, app = get("/" + t1, ip=phone)
assert code == 200 and len(app) >= 40 and len(ns["DEVS"]) == min(devices + 1, 10), "the ticket pairs the app"
assert F.body == b"<!doctype html><title>Paired</title>", "and the app gets nothing to read: not the owner page, no secret"
assert get("/" + TOKEN, ip=phone)[0] == 404 and get("/" + TOKEN, ip=phone, cookie="dev=" + app)[0] == 200, "the paired app opens the plain remote"
assert get("/" + ADMIN + "/stats", ip=phone, cookie="dev=" + app)[0] == 200 and get("/" + t1 + "/stats", ip=phone, cookie="dev=" + app)[0] == 404, "the ticket never opens the owner panel"
assert get("/" + t1, ip=phone)[0] == 404, "a ticket works once"
# The owner page back on the screen asks for a new link, because the one in it may be used up (see STATS_JS).
t7 = ticket_of(phone)
assert get("/" + ADMIN + "/applink", ip=phone)[0] == 200
fresh = re.fullmatch(r"sga95-tvremote://192\.0\.2\.7:8765/([A-Za-z0-9_-]{8,128})\?t=%s&pin=%s" % (TOKEN, ns["PIN"]),
                     ns["json"].loads(F.body)["link"]).group(1)
assert fresh != t7 and get("/" + t7, ip=phone)[0] == 404, "a new link, and the one before stops working"
assert get("/" + fresh, ip=phone, cookie="dev=" + app) == (200, ""), "the new link works"
assert get("/" + TOKEN + "/applink", ip=phone, cookie="dev=" + app)[0] == 404, "only the owner page gets a new link"
assert get("/" + fresh + "/applink", ip=phone)[0] == 404, "a ticket never gets one"
t2, t3 = ticket_of(phone), ticket_of(phone)
assert len({t1, t2, t3}) == 3 and get("/" + t2, ip=phone)[0] == 404, "every owner page gives a new ticket, and the one before stops working"
devices = len(ns["DEVS"])
assert get("/" + t3, ip=phone, cookie="dev=" + app) == (200, "") and len(ns["DEVS"]) == devices, "a phone that is already paired gets no second cookie"
t4 = ticket_of(phone)
ns["TICKETS"][phone] = (t4, ns["time"].time() - 1)
assert get("/" + t4, ip=phone)[0] == 404, "a ticket that has ended is refused"
ticket_of(other)
assert phone not in ns["TICKETS"], "ended tickets are forgotten when the next one is made"
# One connection carries several requests (keep-alive): the pairing must not stick to the next one.
t5 = ticket_of(phone)
pairings = ns["ST"]["paired"]
f = F("/" + t5, ip=phone)
f.do_GET()
panel = ns["stats"]()
assert f.out[0] == 200 and ns["EV"][0][1:] == ("app paired with a ticket", phone), "a pairing by ticket is recorded"
assert "app paired with a ticket " + phone in panel["live records"], "and the owner panel lists it among its newest records"
assert panel["app pairings by ticket"] == pairings + 1 and panel["last app pairing"].endswith(" " + phone), "and counts it, with the time and the address of the last one"
assert f.ticket and not f.admin, "and it is never taken for the owner"
f.path, f.headers = "/" + TOKEN, {"Cookie": "dev=" + f.out[1]}
f.do_GET()
assert f.out[0] == 200 and F.body == ns["page"](TOKEN, False, "").encode("utf-8"), "after pairing, the same connection gets the plain remote"
f.path = "/" + ADMIN
f.do_GET()
assert f.out[0] == 200 and b"Open in the app" in F.body, "and the owner address on it still gets the owner page"
t6 = ticket_of(phone)
for _ in range(4):
    get("/wrong", ip=phone)
assert phone in ns["FAILS"] and get("/" + t6, ip=phone)[0] == 200 and phone not in ns["FAILS"], "a pairing clears the count of wrong secrets"
# Every request has its own thread: a ticket is made, and taken, under one lock, and only the one that was compared is taken.
t7, before = ticket_of(phone), ns["TICKETS"][phone]
t8 = ticket_of(phone)
assert not ns["take_ticket"](phone, *before) and ns["TICKETS"][phone][0] == t8, "a ticket replaced in the same instant is refused, and the new one stays"
last = ns["TICKETS"][phone]
assert ns["take_ticket"](phone, *last) and phone not in ns["TICKETS"], "the ticket that is still the stored one is taken, once"
assert not ns["take_ticket"](phone, *last), "and a second take of the same ticket is refused, also when nothing is stored any more"


class Counted:
    """Stands in for the lock: counts how often it is taken, and knows whether it is held right now."""
    held = inside = 0

    def __enter__(self):
        Counted.held += 1
        Counted.inside += 1

    def __exit__(self, *why):
        Counted.inside -= 1


class Watched(dict):
    """Stands in for the ticket store: it may be changed only while the lock is held."""

    def __setitem__(self, key, value):
        assert Counted.inside == 1, "a ticket is stored only while the lock is held"
        dict.__setitem__(self, key, value)

    def __delitem__(self, key):
        assert Counted.inside == 1, "a ticket is deleted only while the lock is held"
        dict.__delitem__(self, key)

    def pop(self, *key):
        assert Counted.inside == 1, "a ticket is deleted only while the lock is held"
        return dict.pop(self, *key)

    def clear(self):
        assert Counted.inside == 1, "tickets are deleted only while the lock is held"
        dict.clear(self)


assert type(ns["TICKET_LOCK"]) is type(ns["threading"].Lock()), "the lock has one holder at a time"
lock, ns["TICKET_LOCK"] = ns["TICKET_LOCK"], Counted()
ns["TICKETS"] = Watched(ns["TICKETS"])
t9 = ticket_of(phone)
assert Counted.held == 1 and get("/" + t9, ip=phone)[0] == 200 and Counted.held == 2, "making a ticket and taking it both hold the lock"
ns["TICKET_LOCK"], ns["TICKETS"] = lock, dict(ns["TICKETS"])
t10 = ticket_of(phone)
for _ in range(5):
    get("/wrong", ip=phone)
assert get("/" + t10, ip=phone)[0] == 404, "a locked address cannot pair with a ticket either"
assert ns["TICKETS"][phone][0] == t10, "and the refusal does not use the ticket up"
assert get("/" + ADMIN, ip=phone)[0] == 404, "nor reach the owner page, which would give it a new ticket"
ns["FAILS"].pop(phone)  # as if the 5 minutes had passed
# What a ticket of one address does to the others, and what other requests do to a ticket.
ta = ticket_of(other)
ns["TICKETS"][other] = (ta, ns["time"].time() + 1)
paired = get("/" + ADMIN, ip=phone)[1]
tb = ticket_of(phone)
assert ns["TICKETS"].get(other, ("",))[0] == ta, "a new ticket for one address leaves the ticket of every other address alone, to its last second"
assert get("/" + TOKEN, ip=phone, cookie="dev=" + paired)[0] == 200 and ns["TICKETS"][phone][0] == tb, "the plain remote page makes no ticket and leaves the stored one alone"
assert get("/", ip="192.168.0.99")[0] == 404 and get("//", ip=phone)[0] == 404 and post("/", ip=phone)[0] == 404, "the empty address is never a ticket"
f = F("/" + tb, ip=other)
f.headers = {"X-Forwarded-For": phone, "Forwarded": "for=" + phone, "X-Real-IP": phone}
f.do_GET()
assert f.out[0] == 404, "the address is the one of the connection, never one a header names"
ns["FAILS"].clear(), ns["EV"].clear(), get("/wrong", ip=other), ns["EV"].clear()
pairings = ns["ST"]["paired"]
assert post("/" + tb, ip=phone)[0] == 404 and ns["FAILS"][phone][0] == 1 and [e[1] for e in ns["EV"]] == ["wrong token"], "a ticket used the wrong way is one more wrong secret"
assert ns["ST"]["paired"] == pairings, "and no pairing is counted or recorded for it"
assert get("/" + tb, ip=phone)[0] == 200 and other in ns["FAILS"], "a pairing clears the count of its own address only"
for _ in range(9):
    get("/wrong", ip=other)
panel = ns["stats"]()
assert "app paired" not in panel["live records"] and panel["live records"].count("\n") == 8, "the panel lists the 8 newest records: later ones push a pairing out of the list"
assert panel["app pairings by ticket"] == pairings + 1 and panel["last app pairing"].endswith(" " + phone), "the count and the last pairing stay on the panel all the same"
ns["DEVS"][:] = []
made = [ns["new_device"]() for _ in range(11)]
hashes = lambda devs: [d for d, _ in devs]
assert len(ns["DEVS"]) == 10 and ns["_h"](made[0]) not in hashes(ns["DEVS"]) and ns["_h"](made[1]) in hashes(ns["DEVS"]), "the newest 10 phones are kept, the oldest is forgotten"
# A pairing ends after 90 days on the server too, not only in the phone's browser: device.txt keeps the time of each one.
devf, now = os.path.join(tmp, "device.txt"), int(ns["time"].time())
lines = open(devf).read().split("\n")
assert len(lines) == 10 and all(re.fullmatch(r"[0-9a-f]{64} \d+", x) and abs(int(x.split()[1]) - now) < 60 for x in lines), "each pairing is kept with the time it was made"
assert get("/" + TOKEN, cookie="dev=" + made[-2])[0] == 200
ns["DEVS"][-2] = (ns["DEVS"][-2][0], now - 91 * 86400)
assert get("/" + TOKEN, cookie="dev=" + made[-2])[0] == 404, "a pairing older than 90 days is refused, whatever the phone still holds"
ns["FAILS"].clear()
code, again = get("/" + ADMIN, cookie="dev=" + made[-2])
assert code == 200 and again and get("/" + TOKEN, cookie="dev=" + again)[0] == 200, "the owner link pairs that phone again, for 90 more days"
assert ns["_h"](made[-2]) not in hashes(ns["DEVS"]) and len(ns["DEVS"]) == 10, "the ended pairing made room for the new one"
# A device.txt from before: hashes without a time, and a very old plain cookie. They count from the first start after the
# update (and are written back with that time), so those phones keep working 90 more days; an ended line is left out.
old = open(devf).read()
open(devf, "w").write("%s\nvery-old-plain-cookie\n%s %d\n" % (ns["_h"]("phone-from-before"), ns["_h"]("ended"), now - 91 * 86400))
nd = {"__name__": "devices_t", "__file__": path}
exec(compile(open(path, encoding="utf-8").read(), path, "exec"), nd)
assert hashes(nd["DEVS"]) == [ns["_h"]("phone-from-before"), ns["_h"]("very-old-plain-cookie")] and all(abs(t - now) < 60 for _, t in nd["DEVS"]), \
    "old lines count from now, a very old plain cookie is hashed, an ended line is left out"
assert open(devf).read() == "\n".join("%s %d" % d for d in nd["DEVS"]), "and the file is written back with the times"
assert nd["cookie_ok"]({"Cookie": "dev=phone-from-before"}) and not nd["cookie_ok"]({"Cookie": "dev=ended"}), "a phone paired before the update still gets in"
open(devf, "w").write(old)
ns["FAILS"].pop(phone, None), ns["FAILS"].pop(other, None), ns["TICKETS"].clear()
# The page shows the release it came from (version.txt, written by make_package.py), on both pages; no file, no line.
assert ns["VERSION"] == "" and "id=ver>" not in ns["page"]("x", True), "a copy without version.txt shows no version"
for ver, kind in (("1.4.0-beta.3", "beta"), ("1.4.0", "stable")):
    with open(os.path.join(tmp, "version.txt"), "w") as f:
        f.write(ver + "\n")
    nv = {"__name__": "version_check", "__file__": path}
    exec(compile(src, path, "exec"), nv)
    assert (nv["VERSION"], nv["CHANNEL"]) == (ver, kind), "the release and its kind are read from version.txt"
    assert all(nv["page"]("x", adm).count(f"<p id=ver>tv-remote {ver} {kind}</p>") == 1 for adm in (False, True)), "shown once on each page"
os.remove(os.path.join(tmp, "version.txt"))
assert 're.fullmatch(r"[0-9A-Za-z.-]{1,24}", VERSION)' in src, "a version.txt that does not look like a version is ignored"
# A panel never stays on "Asking the TV...": a request that fails on the way is shown like a TV that did not answer.
assert ".then(showHealth).catch(() => showHealth({}))" in pg, "showHealth shows a failed request as no answer"
assert ".then(fresh).catch(() => fresh({}))" in pg and all(re.search(r"=> ask\('.*, %s\);" % show, pg) for show in ("showPrivacy", "showSecurity")), \
    "privacy and security show a failed request as no answer, through ask()"
assert not re.search(r"fetch\((?!'/'\+T\+)|XMLHttpRequest|WebSocket|sendBeacon|EventSource|import\(", pg), "every request goes to the same server, under the secret path"


class R(H):
    def __init__(self):
        self.h, self.wfile = {}, io.BytesIO()

    def send_response(self, code):
        pass

    def send_header(self, k, v):
        self.h[k] = v

    def end_headers(self):
        pass


r = R()
r.reply(200)
assert r.h["Content-Security-Policy"] == "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
assert r.h["Cache-Control"] == "no-store" and r.h["Referrer-Policy"] == "no-referrer"
r = R()
r.reply(200, cookie="abc")
assert all(f in r.h["Set-Cookie"] for f in ("Secure", "HttpOnly", "SameSite=Strict", "Max-Age=7776000")), "pairing cookie flags"
import contextlib
with contextlib.redirect_stdout(io.StringIO()) as o1, contextlib.redirect_stderr(io.StringIO()) as o2:
    R().log_message("%s", "GET /secret-token/ HTTP/1.1")
assert o1.getvalue() + o2.getvalue() == "", "requests and secrets are never logged"
# Pairing by QR code: setup.py --pair writes the SHA-256 of a one-time code; the server takes it once, in time, then erases it.
import hashlib, time as _time
pairf = os.path.join(tmp, "pair.txt")


def pair_code(code, seconds=600):
    open(pairf, "w").write(f"{hashlib.sha256(code.encode()).hexdigest()} {int(_time.time()) + seconds}\n")


ns["FAILS"].clear()
pair_code("one-time-code-1")
assert "one-time-code-1" not in open(pairf).read()
assert get("/wrong-code-123", ip="192.168.0.40")[0] == 404 and open(pairf).read(), "a wrong code is refused and does not use the code up"
assert post("/one-time-code-1", ip="192.168.0.41")[0] == 404 and open(pairf).read(), "only a GET can take the code"
assert get("/one-time-code-1/vol", ip="192.168.0.42")[0] == 404 and open(pairf).read(), "only the bare address can take the code"
assert get("/one-time-code-1", ip="192.168.0.43")[0] == 303 and F.location == "/" + ADMIN, "the code leads to the owner page"
assert open(pairf).read() == "", "used once: erased"
assert get("/one-time-code-1", ip="192.168.0.44")[0] == 404, "the same code a second time opens nothing"
pair_code("old-code-12345", seconds=-1)
assert get("/old-code-12345", ip="192.168.0.45")[0] == 404 and open(pairf).read() == "", "an expired code opens nothing and is erased"
pair_code("good-code-6789")
assert get("/" + TOKEN + "/", ip="192.168.0.46")[0] == 404 and open(pairf).read(), "the plain secret without a paired phone neither pairs nor uses the code"
os.remove(pairf)
assert get("/good-code-6789", ip="192.168.0.47")[0] == 404, "no pair.txt: no code"
ns["FAILS"].clear()

# The TV got a new address from the router: the remote finds it again only by its identity.
mv = ns["moved_tv"]
listing = '[{"address": "192.0.2.30", "id": "' + "cd" * 32 + '"}, {"address": "192.0.2.31", "id": "' + "ef" * 32 + '"}]'
assert mv(listing, "ef" * 32) == "192.0.2.31:5555"
assert mv(listing, "") == "" and mv(listing, "12" * 32) == "", "no saved identity, or not found: stay"
assert mv('[{"address": "8.8.8.8", "id": "' + "ef" * 32 + '"}]', "ef" * 32) == "", "never a public address"
assert mv("not json", "ef" * 32) == "" and mv('[{"address": "x", "id": "' + "ef" * 32 + '"}]', "ef" * 32) == ""
two = listing[:-1] + ', {"address": "192.0.2.32", "id": "' + "ef" * 32 + '"}]'
assert mv(two, "ef" * 32) == "", "two addresses claim the same identity: one of them is copying it, so neither is offered"
ns["reconnect"] = lambda: None
old_tv = ns["TV"]
ns["move_tv"]("192.0.2.31:5555")
assert ns["TV"] == "192.0.2.31:5555" and open(os.path.join(tmp, "tv.txt")).read() == "192.0.2.31:5555", "followed and remembered"
ns["TV"] = old_tv
open(os.path.join(tmp, "tv.txt"), "w").write(old_tv)
# keep_linked: a missing TV is looked for after 18 checks (90 s), then every 120 (10 minutes); found: only offered.
class _Stop(Exception):
    pass


def run_linked(states, found=""):
    log, it = [], iter(states)
    saved = {k: ns[k] for k in ("link_state", "find_tv_again", "move_tv", "reconnect", "TV_ID")}
    ns["time"] = type("T", (), {"sleep": staticmethod(lambda s: None), "time": staticmethod(_time.time), "strftime": staticmethod(_time.strftime)})

    def state():
        try:
            return next(it)
        except StopIteration:
            raise _Stop()
    ns.update(link_state=state, find_tv_again=lambda: (log.append("look"), found)[1], move_tv=lambda new: log.append("move " + new),
              reconnect=lambda: log.append("reconnect"), TV_ID="ab" * 32)
    try:
        ns["keep_linked"]()
    except _Stop:
        pass
    finally:
        ns.update(saved)
        ns["time"] = _time
    return log


log = run_linked(["none"] * 140)
assert [i for i, x in enumerate(e for e in log if e in ("look", "reconnect")) if x == "look"] == [17, 138], "looked for after 18 checks, then after 120 more"
log = run_linked(["none"] * 18, found="192.0.2.31:5555")
assert "move 192.0.2.31:5555" not in log and ns["MOVED"] == "192.0.2.31:5555", "found at a new address: offered, never followed by itself"
assert get("/" + TOKEN + "/link", cookie="dev=" + made[-1])[0] == 200 and "moved" not in ns["json"].loads(F.body), "the plain remote is not told"
assert get("/" + ADMIN + "/link")[0] == 200 and ns["json"].loads(F.body)["moved"] == "192.0.2.31", "the owner page is told where"
assert post("/" + TOKEN + "/link/move", cookie="dev=" + made[-1])[0] == 404 and ns["TV"] == old_tv, "only the owner can move the remote"
assert 'id=mv hidden onclick="moveTv()"' in ns["page"]("x", True) and "id=mv" not in ns["page"]("x"), "the button is on the owner page only"
assert post("/" + ADMIN + "/link/move")[0] == 200 and ns["TV"] == "192.0.2.31:5555" and ns["MOVED"] == "", "the owner's tap moves it"
assert post("/" + ADMIN + "/link/move")[0] == 404, "nothing offered: nothing to move to"
ns["TV"] = old_tv
open(os.path.join(tmp, "tv.txt"), "w").write(old_tv)
ns["MOVED"] = "192.0.2.31:5555"
run_linked(["device"])
assert ns["MOVED"] == "", "the TV answers where it was: the offer is withdrawn"
assert "look" not in run_linked(["device"] * 0 + ["offline", "none", "unauthorized", "none", "none"]), "an unauthorized TV resets the count"
# The security stop: while stop.txt is there the page is the service page, every other request of a paired phone is answered
# "stopped", nothing at all is sent to the TV, and who may not come in gets the same 404 as always.
sf = os.path.join(tmp, "stop.txt")
assert ns["STOP_FILE"] == sf and not ns["stopped"](), "open unless the file is there"
ns5 = {"__name__": "t5", "__file__": path}   # the real ways to the TV, not the stand-ins used so far; only the programs are pretend
exec(compile(src, path, "exec"), ns5)
ran = []
ns5["subprocess"] = type("SP", (), {"Popen": _Shell, "PIPE": -1, "DEVNULL": -3, "TimeoutExpired": subprocess.TimeoutExpired,
                                    "run": staticmethod(lambda cmd, **k: ran.append(cmd[1:]) or type("R", (), {"stdout": "said"}))})
assert ns5["adb"]("devices") == "said" and ns5["tv"]("input keyevent KEYCODE_HOME") and ns5["_sh"], "open: both ways work, the shell stays open"
shell, naps = ns5["_sh"], []


def nap(s):   # stands in for the 5 seconds between two looks: the stop comes, stays for a few looks, and ends
    naps.append(list(ran))
    if len(naps) == 1:
        open(sf, "w").close()
    if len(naps) == 4:
        assert ns5["adb"]("-s", old_tv, "shell", "echo 1") == "" and not ns5["tv"]("input keyevent KEYCODE_POWER") and not ns5["tv"]("x", tap=True)
        assert ns5["ask"]("echo 1") == "" and ns5["link_state"]() == "none", "no question either"
        os.remove(sf)
    if len(naps) == 5:
        raise _Stop()


ns5["time"] = type("T", (), {"sleep": staticmethod(nap), "time": staticmethod(_time.time), "strftime": staticmethod(_time.strftime), "perf_counter": staticmethod(_time.perf_counter)})
ns5["saved_choices"] = lambda: []
del ran[:]
try:
    ns5["keep_linked"]()
except _Stop:
    pass
assert naps[1] == naps[3] == [["disconnect", old_tv]] and shell.stdin.killed.is_set(), "the stop closes both links once, then the TV is left alone: %r" % (naps,)
assert naps[4][1] == ["connect", old_tv] and len(naps[4]) > 1, "opened again by the end of the stop, with no restart"
told = [e[1] for e in ns5["EV"]]
assert "stopped for security: nothing is sent to the TV" in told and "open again after the security stop" in told, "both are told: %r" % told
assert len(shell.stdin.lines) == 1, "nothing went through the shell that was open"
open(sf, "w").close()
ns["FAILS"].clear()
before, dropped = len(tried), len(sent)
paired = "dev=" + made[-1]
for who, k in ((TOKEN, {"cookie": paired}), (ADMIN, {})):
    assert get("/" + who + "/", **k) == (200, "") and F.body == ns["STOP_PAGE"], "the service page, and no phone is paired meanwhile"
    for part in ("vol", "tv", "privacy", "security", "song", "kb", "health", "link", "stats", "applink", "nothing"):
        assert get("/" + who + "/" + part, **k)[0] == 503 and F.body == b"stopped", part
    for tap in ("key/OK", "key/Power", "app/Netflix", "vol/up/3", "type/abc", "tune/off", "sec/bt/off", "link/reconnect", "song/on"):
        assert post("/" + who + "/" + tap, **k)[0] == 503 and F.body == b"stopped", tap
assert get("/" + TOKEN + "/")[0] == get("/wrong/")[0] == post("/wrong/key/OK")[0] == 404 and F.body == b"", "a stranger learns nothing about the stop"
assert len(tried) == before and len(sent) == dropped, "nothing is started, opened or sent"
for secret in (TOKEN, ADMIN, old_tv, "192."):
    assert secret.encode() not in ns["STOP_PAGE"], "no secret and no address on the service page"
assert b"<script" not in ns["STOP_PAGE"] and b"http://" not in ns["STOP_PAGE"] and b"https://" not in ns["STOP_PAGE"]
os.remove(sf)
ns["FAILS"].clear()
assert get("/" + TOKEN + "/", cookie=paired)[0] == 200 and F.body != ns["STOP_PAGE"], "the file is gone: the remote is back, no restart"
# Opt-in alerts file for the Telegram notifier: nothing without alerts.txt; with it, when and what, never who.
af = os.path.join(tmp, "alerts.txt")
assert ns["ALERTS_FILE"] == af and not os.path.exists(af)
ns["ev"]("wrong token", "192.168.0.9 -> LOCKED 5 min")
assert not os.path.exists(af), "never created by the remote"
open(af, "w").close()
ns["ev"]("wrong token", "192.168.0.9 -> LOCKED 5 min")
ns["ev"]("OUTBOUND 203.0.113.5:443", "192.168.0.9 pid 1")
ns["ev"]("OUTBOUND [2001:db8::1]:443", "x")
got = open(af, encoding="utf-8").read().splitlines()
assert [g[20:] for g in got] == ["wrong token (locked out 5 min)", "OUTBOUND <address>", "OUTBOUND <address>"], got
assert "192.168.0.9" not in open(af).read() and re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d ", got[0])
with open(af, "w") as f:
    f.write("x" * (ns["ALERTS_MAX"] + 1))
ns["ev"]("phone paired with the QR code", "192.168.0.9")
assert open(af).read().endswith("phone paired with the QR code\n") and os.path.getsize(af) < 100, "emptied past 64 KB"
os.remove(af)

shutil.rmtree(tmp)
# precheck.py: the check before the download. It must only look, and read the answers of the home network safely.
pre_path = os.path.join(here, "precheck.py")
pre_tree = ast.parse(open(pre_path, encoding="utf-8").read())
pre_mods = {a.name for n in ast.walk(pre_tree) if isinstance(n, ast.Import) for a in n.names} | {n.module for n in ast.walk(pre_tree) if isinstance(n, ast.ImportFrom)}
assert pre_mods == {"hashlib", "ipaddress", "json", "os", "platform", "shutil", "socket", "struct", "sys", "time", "concurrent.futures"}, "precheck: no download, no program started, no file written"
assert {n.attr for n in ast.walk(pre_tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "os"} <= {"path"}, "precheck: os for paths only"
assert "open" not in {n.id for n in ast.walk(pre_tree) if isinstance(n, ast.Name)}, "precheck opens no file: it saves nothing"
pre = {"__name__": "precheck_t", "__file__": pre_path}
exec(compile(open(pre_path, encoding="utf-8").read(), pre_path, "exec"), pre)
import struct
lab = lambda *ps: b"".join(bytes([len(x)]) + x for x in ps)
svc = lab(b"_googlecast", b"_tcp", b"local") + b"\0"
inst = lab(b"TV-1") + b"\xc0\x0c"   # the instance name points back to the service name
t = lab(b"id=1", b"md=Example TV", b"fn=Living room")
cast_pkt = (struct.pack(">6H", 0, 0x8400, 0, 1, 0, 1) + svc + struct.pack(">HHIH", 12, 1, 120, len(inst)) + inst
            + struct.pack(">H", 0xC000 | (12 + len(svc) + 10)) + struct.pack(">HHIH", 16, 0x8001, 4500, len(t)) + t)
import hashlib as _hl
assert pre["cast_info"](cast_pkt) == ("Living room", "Example TV", _hl.sha256(b"1").hexdigest()), "the Cast id only as its hash"
for broken in (cast_pkt[:-5], b"\0" * 5, struct.pack(">6H", 0, 0x8400, 0, 1, 0, 0) + b"\xc0\x0c"):   # cut, empty, pointer loop
    assert pre["cast_info"](broken) is None
assert pre["cast_query"]()[12:12 + len(svc)] == svc
fam = pre["no_adb_family"]
assert fam("HTTP/1.1 200 OK\r\nSERVER: SHP, UPnP/1.0, Samsung UPnP SDK/1.0\r\n") == "Samsung"
assert fam("HTTP/1.1 200 OK\r\nServer: WebOS/4.1.0 UPnP/1.0 webOSTV/1.0\r\n") == "LG (webOS)"
assert fam("HTTP/1.1 200 OK\r\nServer: Roku/12.0.0 UPnP/1.0\r\n") == "Roku"
assert fam("HTTP/1.1 200 OK\r\nServer: Linux/5.4 UPnP/1.0 Philips/1.0\r\n") is None
assert fam("HTTP/1.1 200 OK\r\nX-Note: samsung\r\n") is None, "only the SERVER line counts"
assert pre["short"]("192.0.2.42") == "...42", "addresses are shown by their last number only"
assert pre["on_home_network"]("192.168.1.9") and not pre["on_home_network"]("100.100.1.2") and not pre["on_home_network"]("11.0.0.1")


def pre_run(me, cast, no_adb, adb):
    pre["home_address"], pre["on_home_network"] = (lambda: me), (lambda ip: not ip.startswith("100."))
    pre["find_cast"], pre["find_no_adb"], pre["find_adb"] = (lambda: cast), (lambda: no_adb), (lambda m, extra=(): set(adb))
    out = io.StringIO()
    old, sys.stdout = sys.stdout, out
    try:
        code = pre["main"]()
    finally:
        sys.stdout = old
    return code, out.getvalue()


tv = "192.0.2.20"
code, out = pre_run("192.0.2.5", {tv: ("Living room", "Example TV", "")}, {}, {tv})
assert code == 0 and "READY" in out and tv not in out
for case in (("192.0.2.5", {tv: ("Living room", "Example TV", "")}, {}, set()), ("192.0.2.5", {}, {tv: "Samsung (Tizen)"}, set()),
             ("192.0.2.5", {}, {}, set()), ("100.100.1.2", {}, {}, set())):   # debugging off, a TV without adb, no TV, a VPN
    code, out = pre_run(*case)
    assert code == 1 and "NOT READY" in out and "Do not download" in out

# setup.py: finding the TV, the QR code and --pair
st_dir = tempfile.mkdtemp()
shutil.copy(os.path.join(here, "setup.py"), st_dir)
st = {"__name__": "setup_t", "__file__": os.path.join(st_dir, "setup.py")}
exec(compile(open(os.path.join(here, "setup.py"), encoding="utf-8").read(), "setup.py", "exec"), st)
open(os.path.join(st_dir, "precheck.py"), "w").write("")
HID = "ab" * 32
st["run"] = lambda cmd, **k: type("R", (), {"stdout": '[{"address": "192.0.2.20", "name": "Living room", "model": "TV", "id": "' + HID + '"}, '
                                             '{"address": "192.0.2.21", "id": "not-a-hash"}, {"address": "8.8.4.4"}, {"address": "x"}, "junk"]'})
assert st["find_tvs"]() == [{"address": "192.0.2.20", "name": "Living room", "model": "TV", "id": HID},
                            {"address": "192.0.2.21", "name": "", "model": "", "id": ""}], "only home-network addresses; an id only as a hash"
out = io.StringIO()
old_out, sys.stdout = sys.stdout, out
try:
    st["remember_tv"]("192.0.2.20")
    assert open(os.path.join(st_dir, "tv_id.txt")).read() == HID, "the TV is remembered by the hash of its Cast id"
    os.remove(os.path.join(st_dir, "tv_id.txt"))
    st["remember_tv"]("192.0.2.21")
    assert not os.path.exists(os.path.join(st_dir, "tv_id.txt")) and "fixed address" in out.getvalue(), "no identity: advice instead"
finally:
    sys.stdout = old_out
st["run"] = lambda cmd, **k: type("R", (), {"stdout": "not json"})
assert st["find_tvs"]() == []
for text in ("a", "https://192.168.100.200:8765/" + "x" * 22, "y" * 213):
    m = st["qr_matrix"](text)
    n = len(m)
    assert n in range(21, 58, 4) and all(len(r) == n for r in m)
    for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):  # the three finder patterns
        assert all(m[cy + d][cx + e] == (max(abs(d), abs(e)) != 2) for d in range(-3, 4) for e in range(-3, 4))
    lines = st["qr_lines"](m, quiet=0)
    back = [[c in "\u2580\u2588" for c in row] for row in lines]   # upper halves = even rows
    assert [r for r in back] == [m[y] for y in range(0, n, 2)], "the text drawing shows every module"
try:
    st["qr_matrix"]("z" * 214)
    raise AssertionError("too long must be refused")
except ValueError:
    pass
open(os.path.join(st_dir, "tv.txt"), "w").write("192.0.2.20:5555")
st["lan_ip"] = lambda tv_ip: "192.0.2.7"
# The certificate step: openssl stands in here, and leaves key.pem readable by all; setup closes it to other users.
made_cert = []


def fake_openssl(cmd, **k):
    made_cert.append(cmd)
    for f, text in (("key.pem", "private key"), ("cert.pem", st["ssl"].DER_cert_to_PEM_cert(b"first certificate"))):
        open(os.path.join(st_dir, f), "w").write(text)
        os.chmod(os.path.join(st_dir, f), 0o644)
    return type("R", (), {"stdout": "", "stderr": ""})


st["run"], st["openssl_bin"], st["WIN"] = fake_openssl, lambda: "openssl", False
old, sys.stdout = sys.stdout, io.StringIO()
try:
    assert st["step_cert"]("192.0.2.20") is True and made_cert[0][:3] == ["openssl", "req", "-x509"]
finally:
    sys.stdout = old
if os.name != "nt":
    assert os.stat(os.path.join(st_dir, "key.pem")).st_mode & 0o777 == 0o600, "setup makes key.pem readable by this user only"
# On Windows it is Windows that makes the certificate (setup.py: WIN_CERT), so nothing is installed for it; tried on a real
# Windows by test_first_start.py. Here: what it prints becomes the two files, the address is read back from the certificate
# without any program, the key is never on a command line, and what went wrong is said before openssl is tried.
der, asked = b"\x30\x82\x55\x1d\x11\x04\x08\x30\x06\x87\x04\xc0\x00\x02\x07\x01", []
said = {"stdout": base64.b64encode(der).decode() + "\r\n" + base64.b64encode(b"k" * 90).decode() + "\r\n", "stderr": "", "returncode": 0}
st["run"], st["WIN"] = (lambda cmd, **k: asked.append((cmd, k)) or type("R", (), said)), True
for f in ("cert.pem", "key.pem"):
    os.remove(os.path.join(st_dir, f))
old, sys.stdout = sys.stdout, io.StringIO()
try:
    assert st["step_cert"]("192.0.2.20") is True and st["cert_ip"]() == "192.0.2.7" and st["cert_der"]() == der
    assert open(os.path.join(st_dir, "key.pem")).read().startswith("-----BEGIN PRIVATE KEY-----\n" + base64.b64encode(b"k" * 48).decode() + "\n")
    assert [c[0][0] for c in asked] == ["powershell"] and asked[0][1]["env"]["SGA_IP"] == "192.0.2.7" and "192.0.2" not in "".join(asked[0][0]), "one program, the address in the environment"
    for f in ("cert.pem", "key.pem"):
        os.remove(os.path.join(st_dir, f))
    said.update(stdout="", stderr="no such type", returncode=1)
    st["openssl_bin"] = lambda: ""
    assert st["step_cert"]("192.0.2.20") is False and "Windows did not make it (no such type)" in sys.stdout.getvalue() and st["cert_ip"]() == ""
finally:
    sys.stdout = old
st["run"], st["openssl_bin"], st["WIN"] = fake_openssl, lambda: "openssl", False
fake_openssl([])
# The secrets: SECRET_WORDS words from the list, at least 64 bits, in the shape the server and the apps' pairing link accept.
old, sys.stdout = sys.stdout, io.StringIO()
try:
    st["step_secrets"]()
finally:
    sys.stdout = old
W, n = st["WORDS"], st["SECRET_WORDS"]
assert len(set(W)) == len(W) and len(set(W)) ** n >= 2 ** 64, "the secrets hold at least 64 bits"
for f in ("token.txt", "admin.txt"):
    words = open(os.path.join(st_dir, f)).read().split("-")
    assert len(words) == n and all(w in W for w in words), f + ": %d words from the list" % n
    if os.name != "nt":
        assert os.stat(os.path.join(st_dir, f)).st_mode & 0o777 == 0o600, f + " readable by this user only"
longest = "-".join([max(W, key=len)] * n)
assert re.fullmatch(r"[A-Za-z0-9_-]{8,128}", longest), "even the longest secret fits the apps' pairing link"
out = io.StringIO()
old, sys.stdout = sys.stdout, out
try:
    st["pair"]()
finally:
    sys.stdout = old
saved = open(os.path.join(st_dir, "pair.txt")).read().split()
shown = re.search(r"https://192\.0\.2\.7:8765/([A-Za-z0-9_-]{20,})", out.getvalue()).group(1)
assert saved[0] == hashlib.sha256(shown.encode()).hexdigest() and shown not in " ".join(saved), "only the hash of the code is saved"
assert 590 < float(saved[1]) - _time.time() <= 600, "it ends after 10 minutes"
if os.name != "nt":
    assert os.stat(os.path.join(st_dir, "pair.txt")).st_mode & 0o077 == 0, "readable by this user only"
assert "ONCE" in out.getvalue() and "\x1b[30;107m" in out.getvalue()
# Trust on first use: --pair shows the certificate's SHA-256 fingerprint, to compare before accepting the browser's warning.
fp = hashlib.sha256(b"first certificate").hexdigest().upper()
fp = ":".join(fp[i:i + 2] for i in range(0, 64, 2))
assert st["cert_fingerprint"]() == fp and "\n        %s\n        %s\n" % (fp[:47], fp[48:]) in out.getvalue(), "the fingerprint, as browsers show it"
assert "compare the SHA-256 fingerprint in the browser's certificate details" in out.getvalue()
open(os.path.join(st_dir, "cert.pem"), "w").write("x")
assert st["cert_fingerprint"]() == "", "no certificate in cert.pem: no fingerprint"
# The QR code in a window whose text encoding has no block characters (Git Bash on Windows, before Python 3.15).
raw = io.BytesIO()
win = io.TextIOWrapper(raw, encoding="cp1252")
old, sys.stdout = sys.stdout, win
try:
    st["show_qr"]("https://192.0.2.10:8765/abc")
    sys.stdout.flush()
finally:
    sys.stdout = old
assert "█" in raw.getvalue().decode("utf-8"), "the code is printed, not a UnicodeEncodeError"
# setup.py --install (from install.cmd): the all-in-one way, no question about the way, and it starts nothing itself.
done = []
for step in ("step_verify", "step_secrets", "step_test"):
    st[step] = lambda step=step: done.append(step)
st["step_adb"] = lambda: done.append("step_adb") or "adb"
st["step_tv"] = lambda adb, manual: done.append(("step_tv", manual)) or "192.0.2.20"
st["step_cert"] = lambda tv: done.append("step_cert") or True
st["ask"] = lambda *a: (_ for _ in ()).throw(AssertionError("--install asks nothing of its own"))
st["pair"] = lambda: done.append("pair")
st["subprocess"] = None   # starting the remote would fail here
old_argv, sys.argv = sys.argv, ["setup.py", "--install"]
old, sys.stdout = sys.stdout, io.StringIO()
try:
    st["main"]()
    printed = sys.stdout.getvalue()
finally:
    sys.stdout, sys.argv = old, old_argv
assert done == ["step_verify", "step_adb", ("step_tv", False), "step_cert", "step_secrets", "step_test"], "all six steps, the all-in-one way"
assert "Setup done." in printed and "Next:" not in printed, "no QR code and no start: install.cmd does those"
st["step_cert"] = lambda tv: False
sys.argv, sys.stdout = ["setup.py", "--install"], io.StringIO()
try:
    st["main"]()
    raise AssertionError("no certificate must stop install.cmd")
except SystemExit as e:
    assert e.code == 1
finally:
    sys.stdout, sys.argv = old, old_argv
shutil.rmtree(st_dir)
# install.cmd: the Windows installer in the download. Plain text a person can read before running it.
with open(os.path.join(here, "install.cmd"), "rb") as f:
    cmd = f.read()
text = cmd.decode("ascii")   # ASCII only
assert cmd.count(b"\r\n") == cmd.count(b"\n"), "Windows line ends everywhere: cmd.exe misreads labels without them"
assert set(re.findall(r"--id (\S+)", text)) == {"%%p"} and re.findall(r"MISSING=%MISSING% (\S+)\"", text) == ["Python.Python.3.13", "Google.PlatformTools"], "winget installs two fixed programs, nothing else"
assert not re.search(r"https?://|Invoke-WebRequest|curl|bitsadmin|certutil|Set-ExecutionPolicy|-Verb RunAs|reg add|netsh", text, re.I), "no download of its own, no administrator, no other setting"
assert re.findall(r'"%PY%" (setup\.py[^\r]*)', text) == ["setup.py --install", "setup.py --pair"], "it runs the setup and the QR code, nothing else in Python"
assert text.count("Register-ScheduledTask") == 1 and "-TaskName 'TV Remote'" in text and "-AtLogOn -User $env:USERNAME" in text, "one task, at this user's sign-in"
if os.path.exists(os.path.join(here, "make_package.py")):  # in the repository; the download has no make_package.py
    with open(os.path.join(here, "make_package.py"), encoding="utf-8") as f:
        mk = f.read()
    assert '"install.cmd"' in mk and 'if not f.endswith(".cmd"):' in mk, "the download holds install.cmd, with its Windows line ends"
    # make_package.py stops on a user path in a text file it ships: found here, not when the release runs.
    for name in ast.literal_eval(re.search(r"^FILES = (\[.*\])$", mk, re.M)[1]):
        if not name.endswith((".jpg", ".png", ".svg", ".ico")):
            with open(os.path.join(here, name), "rb") as f:
                assert b"C:" + b"\\Users\\" not in f.read(), "%s holds a user path: make_package.py would stop the release" % name
# The release notes (repository only, like make_package.py): every field filled, this version's text and the zip's
# "SHA-256:" line last, where the Raspberry Pi runbooks read it when GitHub lists no digest.
if os.path.exists(os.path.join(here, "make_notes.py")):
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_notes", os.path.join(here, "make_notes.py"))
    mn = importlib.util.module_from_spec(spec); spec.loader.exec_module(mn)
    with open(os.path.join(here, "CHANGELOG.md"), encoding="utf-8") as f:
        last, prev = re.findall(r"^## (\d+\.\d+\.\d+) \(", f.read(), re.M)[:2]
    zs, ps = "a" * 64, "b" * 64
    rn = mn.notes(last, zs, 12345, ps, 678)
    assert "{{" not in rn and "\u2014" not in rn and "New in " + last in rn and "tv-remote-%s.zip" % last in rn, "release notes filled"
    assert re.findall(r"[^(]SHA-256: ([0-9a-f]{64})", rn)[-1] == zs and "12345 bytes<br>`%s`" % zs in rn and ps in rn, "the zip's SHA-256 last"
    assert "[!TIP]" in rn and "/update remote" in rn, "a full release points the Pi to /update remote"
    # An older release, from what GitHub lists (here made up): only releases before the latest, the zip's SHA-256 checked
    # against the old text and last, its files listed, a warning that points to the latest.
    asset = lambda name, h: {"name": name, "size": 9, "digest": "sha256:" + h}
    rels = [{"tag_name": "v" + last, "draft": False, "prerelease": False, "body": "", "assets": []},
            {"tag_name": "v" + prev, "draft": False, "prerelease": False, "body": "SHA-256: " + zs,
             "assets": [asset("precheck.py", ps), asset("tv-remote-%s.zip" % prev, zs)]},
            {"tag_name": "ios-1.0.0-17", "draft": True, "prerelease": False, "body": "", "assets": []}]
    assert [r["tag_name"] for r in mn.older(rels)] == ["v" + prev], "only the releases older than the latest"
    on = mn.old_notes(rels, "v" + prev)
    assert "{{" not in on and "\u2014" not in on and "New in " + prev in on and "[!WARNING]" in on and "/releases/latest" in on, "older release notes filled"
    assert re.findall(r"[^(]SHA-256: ([0-9a-f]{64})", on)[-1] == zs and on.index("- [`tv-remote-") < on.index("- [`precheck.py`"), "the zip first, its SHA-256 last"
    try:
        mn.old_notes([rels[0], dict(rels[1], body="")], "v" + prev)
        raise AssertionError("an old text without the zip's SHA-256 must stop the rewrite")
    except SystemExit:
        pass
    assert mn.version_key("1.4.0-beta") < mn.version_key("1.4.0-beta.2") < mn.version_key("1.4.0") < mn.version_key("1.4.1"), "betas before their release"

# The guide: every link and picture leads somewhere, to a heading that exists; in the repository, also inside the download.
import glob
pages = [os.path.join(here, "README.md"), *sorted(glob.glob(os.path.join(here, "docs", "**", "*.md"), recursive=True))]
pages = [p for p in pages if "release-notes" not in p]   # templates, filled by make_notes.py
def guide(p):
    with open(p, encoding="utf-8") as f:
        return re.sub(r"```.*?```", "", f.read(), flags=re.S)
def anchors(p):   # as GitHub makes them
    plain = lambda h: re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h)
    return {re.sub(r"[^\w\- ]", "", plain(h).strip().lower()).replace(" ", "-") for h in re.findall(r"^#{1,6} (.+)$", guide(p), re.M)}
shipped = None
if os.path.exists(os.path.join(here, "make_package.py")):
    with open(os.path.join(here, "make_package.py"), encoding="utf-8") as f:
        shipped = set(ast.literal_eval(re.search(r"^FILES = (\[.*\])$", f.read(), re.M)[1]))
for p in pages:
    links = re.findall(r"\]\(([^)\s]+)\)|(?:src|href)=\"([^\"]+)\"", re.sub(r"`[^`\n]*`", "", guide(p)))
    for link in (a or b for a, b in links):
        if re.match(r"[a-z][a-z0-9+.-]*:", link):
            continue
        path, _, anchor = link.partition("#")
        to = os.path.normpath(os.path.join(os.path.dirname(p), path)) if path else p
        where = "%s -> %s" % (os.path.relpath(p, here), link)
        assert os.path.exists(to), "a link to nothing: " + where
        assert not anchor or anchor in anchors(to), "a link to a heading that is not there: " + where
        name = os.path.relpath(to, here).replace(os.sep, "/")
        assert shipped is None or name in shipped, "a link to a file the download does not hold: " + where
# The architecture page and its pictures say what the code says: each name of the code on the page exists, and the
# pictures (repository only: the script that draws them is not in the download) are drawn again and compared.
with open(os.path.join(here, "docs", "architecture.md"), encoding="utf-8") as f:
    arch = f.read()
with open(os.path.join(here, "remote_fast.py"), encoding="utf-8") as f:
    program = f.read()
for name in set(re.findall(r"`([a-z_]+)\(\)`|`([A-Z][A-Z_]*)`", arch)):
    name = name[0] or name[1]
    assert re.search(r"^\s*(def|class) %s\b|^%s = " % (name, name), program, re.M), "docs/architecture.md names %s, the code does not" % name
for path in set(re.findall(r"`(?:GET |POST )?/([a-z]+)", arch)):
    assert re.search(r'(rest|kind) == "%s"|kind in \([^)]*"%s"' % (path, path), program), "docs/architecture.md lists /%s, the server does not" % path
if os.path.exists(os.path.join(here, "make_docs.py")):
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_docs", os.path.join(here, "make_docs.py"))
    md = importlib.util.module_from_spec(spec); spec.loader.exec_module(md)
    for name, picture in md.pictures().items():
        ET.fromstring(picture)
        with open(os.path.join(here, "docs", "design", name + ".svg"), encoding="utf-8") as f:
            assert f.read() == picture, "docs/design/%s.svg no longer says what the code says: run python3 make_docs.py" % name
    now = md.facts()
    with open(os.path.join(here, "README.md"), encoding="utf-8") as f:
        assert "%d of %d claims tested" % (now["tested"], now["claims"]) in f.read(), "the README's words for the picture give the same numbers"
    with open(os.path.join(here, "README.md"), encoding="utf-8") as f:
        assert 'alt="%s"' % md.help_words() in f.read(), "the same for the help desk"
    with open(os.path.join(here, "docs", "design", "counted.json"), encoding="utf-8") as f, open(os.path.join(here, "README.md"), encoding="utf-8") as g:
        assert 'alt="%s"' % md.words(md.json.load(f)) in g.read(), "and so do the words for what --count counted"

# --- An LG TV. Without tv.txt, the TV webos.py connected to (tv_webos.txt) is used through webos.py's
# link: the keys of LG_KEYS and nothing else. What needs adb answers 404 or {}, and no program is ever started.
if os.path.exists(os.path.join(here, "webos.py")):  # in the repository; the download has no webos.py
    import importlib.util, json as _json
    spec = importlib.util.spec_from_file_location("webos", os.path.join(here, "webos.py"))
    wb = importlib.util.module_from_spec(spec); spec.loader.exec_module(wb)

    class FakeKeys:  # stands in for the link to the TV: records the key names, can be made to fail
        sent, fail, opened, at = [], False, [], ""

        def __init__(self, host, prompt=True, want="keys"):
            FakeKeys.opened.append((host, prompt) if want == "keys" else (host, prompt, want))
            self.host = FakeKeys.at or host  # the address the link ended on: another one when webos followed the TV
            self.facts = {"deviceOS": "webOS", "deviceOSReleaseVersion": "3.4.3", "modelName": "FAKE-LG", "major_ver": "05",
                          "minor_ver": "30.50", "port": 3001, "tls": True, "kind": "keys"}

        def send(self, name):
            if FakeKeys.fail:
                raise OSError("gone")
            FakeKeys.sent.append(name)

        def call(self, what, payload=None):
            if FakeKeys.fail:
                raise OSError("gone")
            FakeKeys.sent.append((what, payload))
            if what == "volume":
                return {"volume": 12, "muted": False}
            if what == "apps":
                return {"launchPoints": [{"id": "netflix", "title": "Netflix"}, {"id": "com.x.tv", "title": "Zeta\x1b[2J"},
                                         {"id": "bad id;rm", "title": "x"}, "junk", {"id": 5}]}
            if what == "text" and payload["text"] == "no":
                raise OSError("the TV said: 401 insufficient permissions")
            return {"returnValue": True}

        def close(self):
            pass

    kind = ["keys"]
    wb.Keys, wb.saved, wb.port_state = FakeKeys, (lambda: ("k", "192.0.2.9:3001", kind[0], "pin")), (lambda host, port, wait=3: "open")
    sys.modules["webos"] = wb
    lgdir = tempfile.mkdtemp()
    shutil.copy(os.path.join(here, "remote_fast.py"), lgdir)
    open(os.path.join(lgdir, "tv_webos.txt"), "w").write("192.0.2.9:3001 keys pin")
    lpath = os.path.join(lgdir, "remote_fast.py")
    lns = {"__name__": "t", "__file__": lpath}
    exec(compile(open(lpath, encoding="utf-8").read(), lpath, "exec"), lns)
    assert lns["WEBOS"] == lns["TV"] == "192.0.2.9:3001" and not ns["WEBOS"], "LG only without tv.txt; with tv.txt it is the Android remote"
    before = len(tried)

    class LF(lns["H"]):
        server = F.server

        def __init__(self, path, cookie=""):
            self.client_address, self.path, self.headers, self.out = ("192.168.0.9", 1), path, ({"Cookie": cookie} if cookie else {}), None

        def reply(self, code, body=b"", ctype="", cookie="", location=""):
            self.out, LF.body = (code, cookie), body

    def lg_ask(method, path, cookie=""):
        f = LF("/" + lns["ADMIN"] + "/" + path, cookie)
        f.do_GET() if method == "GET" else f.do_POST()
        return f.out[0]

    assert lg_ask("GET", "") == 200 and b"<html class=lg>" in LF.body and b"<html class=lg>" not in ns["page"](TOKEN).encode()
    # The same page as on Android TV: the same words and buttons in the same order; what needs adb is off and says so.
    bare = lambda p: re.sub(r" &middot; Work in progress|<script>.*?</script>|<p id=\w+[^>]*>[^<]*</p>| disabled| data-wip| title=\"Work in progress\"| class=lg", "", p, flags=re.S)
    lg_page, tv_page = lns["page"]("x", True), ns["page"]("x", True)
    keys_off = lambda p: p.replace(""" onpointerdown="k('Audio')\"""", "").replace(""" onpointerdown="k('Play/Pause')\"""", "")
    assert bare(lg_page) == keys_off(bare(tv_page)) != bare(tv_page) and acts(lg_page) == [], "one page for every TV; the two keys that are off send nothing"
    assert set(off(lg_page)) - set(off(tv_page)) == {'aria-label="Play/Pause', 'aria-label="Language'} | {"onclick=\"s('%s',this)" % x for x in ns["SND"]} | {"id=" + x for x in
        ("mic", "cam", "rev", "cast", "adl", "ext", "kex", "btb", "tunebtn", "rst", "offb")}, off(lg_page)
    assert "Sound &middot; Work in progress" in lg_page and lg_page.count("data-wip>Work in progress</p>") == 5 and "Sound &middot;" not in tv_page
    assert lg_ask("POST", "key/OK") == 200 and FakeKeys.sent == ["ENTER"] and FakeKeys.opened == [("192.0.2.9", False)], "one key, the TV never made to ask"
    assert lg_ask("POST", "vol/up/3") == 200 and FakeKeys.sent[1:] == ["VOLUMEUP"] * 3
    assert lg_ask("POST", "jump/Left") == 200 and FakeKeys.sent[4:] == ["LEFT"] * 5
    assert lg_ask("POST", "key/Power") == 200 and FakeKeys.sent[-1] == "POWER"
    n = len(FakeKeys.sent)
    for refused in ("key/Play%2FPause", "key/Audio", "app/Netflix", "type/abc", "del/3", "snd/Night", "priv/mic/off", "sec/cast/off",
                    "tune/run", "tune/off", "key/NOPE", "song/on", "link/move"):
        assert lg_ask("POST", refused) == 404, refused + ": adb only, refused on an LG"
    assert len(FakeKeys.sent) == n, "a refused request presses nothing"
    for empty in ("vol", "privacy", "security", "song", "kb"):
        assert lg_ask("GET", empty) == 200 and LF.body == b"{}", empty + ": the LG TV is not asked"
    assert lg_ask("GET", "tv") == 200
    about = _json.loads(LF.body)
    assert about["brand"] == "LG" and about["model"] == "FAKE-LG" and about["webos"] == "3.4.3" and about["apps"] == [] and "sdk" in about
    assert about["can"] == {"apps": False, "vol": False, "kb": False}, "the first key: keys only, the TV is asked nothing more"
    assert lg_ask("GET", "health") == 200
    h = _json.loads(LF.body)
    assert h["lg"] and len(h["flaws"]) == 5 and {f["state"] for f in h["flaws"]} == {"untested"}, "webOS 3: no flaw confirmed on it, none called safe"
    assert any("3.4.3" in line and "05.30.50" in line for line in h["facts"]) and any("TLS" in line for line in h["facts"])
    assert [f["state"] for f in wb.flaws("5.5.0")] == ["listed"] * 4 + ["untested"] and [f["state"] for f in wb.flaws("")] == ["untested"] * 5
    assert lg_ask("GET", "link") == 200 and _json.loads(LF.body) == {"state": "device"}
    kind[0] = "small"  # the key of the first connection only: not enough for the keys
    assert lg_ask("GET", "link") == 200 and _json.loads(LF.body) == {"state": "nokey"}
    kind[0] = "keys"
    FakeKeys.fail = True
    assert lg_ask("POST", "key/OK") == 503 and lns["_lg"] is None, "a press the TV did not take is not answered ok, and the link is dropped"
    FakeKeys.fail = False
    assert lg_ask("POST", "key/OK") == 200 and len(FakeKeys.opened) == 2, "the next tap opens the link again"
    assert lg_ask("GET", "stats") == 200 and b"LG link open" in LF.body
    # The wider key (python webos.py --remote --all): apps from the TV's own list, the volume level, typing.
    kind[0] = "full"
    assert lg_ask("GET", "tv") == 200
    about = _json.loads(LF.body)
    assert about["can"] == {"apps": True, "vol": True, "kb": True} and about["apps"] == ["Netflix"]
    assert lns["LG_SEEN"] == {"netflix", "com.x.tv"}, "an id that is not an id is left out"
    assert lg_ask("GET", "vol") == 200 and _json.loads(LF.body) == {"v": 12, "max": 100}
    assert lg_ask("POST", "app/Netflix") == 200 and FakeKeys.sent[-1] == ("launch", {"id": "netflix"})
    n = len(FakeKeys.sent)
    for refused in ("app/Prime", "lgapp/com.x.tv", "lgclose/front", "type/a%3Bb", "del/99", "snd/Night", "find/abc"):
        assert lg_ask("POST", refused) == 404, refused
    assert len(FakeKeys.sent) == n, "an app the TV did not list, or text with a sign in it, is never sent"
    assert lg_ask("POST", "type/star%20wars") == 200 and FakeKeys.sent[-1] == ("text", {"text": "star wars", "replace": 0})
    assert lg_ask("POST", "del/3") == 200 and FakeKeys.sent[-1] == ("delete", {"count": 3})
    assert lg_ask("POST", "key/Enter") == 200 and FakeKeys.sent[-1] == ("enter", None)
    FakeKeys.at, lns["_lg"] = "192.0.2.77", None  # the router moved the TV and webos followed it: the remote uses the new address
    assert lg_ask("POST", "key/OK") == 200 and lns["TV"] == "192.0.2.77:3001", lns["TV"]
    FakeKeys.at = ""
    assert lg_ask("POST", "type/no") == 503 and lns["_lg"] is not None, "a refusal by the TV is not answered ok, and the link stays"
    # The security stop on an LG TV: the same service page, the link closed at the first request, nothing pressed.
    held = os.path.join(lgdir, "stop.txt")
    open(held, "w").close()
    n = len(FakeKeys.sent)
    assert lns["_lg"] and lg_ask("GET", "") == 200 and LF.body == lns["STOP_PAGE"] and lns["_lg"] is None, "stopped: the link is closed"
    assert lg_ask("POST", "key/OK") == lg_ask("GET", "health") == 503 and not lns["lg"](("ENTER",)) and lns["lg_call"]("volume") is None
    assert len(FakeKeys.sent) == n and lns["_lg"] is None, "nothing pressed, nothing asked, the link not opened again"
    os.remove(held)
    assert lg_ask("POST", "key/OK") == 200 and len(FakeKeys.sent) == n + 1, "open again: the next tap opens the link"
    assert not [t for t in tried[before:] if t[0].startswith(("subprocess.", "os."))], "no adb, no program at all, on the LG way in"
    # A phone paired by the QR code is also told on the TV's own screen, and the request does not wait for the TV.
    lns["lg_note"]("SGA SecRemote: a phone was paired")
    for _ in range(100):
        if FakeKeys.sent[-1] == ("note", {"message": "SGA SecRemote: a phone was paired"}):
            break
        _th.Event().wait(0.02)  # a real wait: time.sleep is a stand-in by now
    assert FakeKeys.sent[-1] == ("note", {"message": "SGA SecRemote: a phone was paired"})
    assert 'lg_note("SGA SecRemote: a phone was paired")' in open(lpath, encoding="utf-8").read().split('ev("phone paired with the QR code", ip)')[1][:200]
    # setup.py --lg: one command. It asks the TV for the wider key (once: a key that is there is kept), makes the
    # certificate and the secrets, shows the QR code and starts the remote; with the keys-only key it still starts.
    shutil.copy(os.path.join(here, "setup.py"), lgdir)
    spath = os.path.join(lgdir, "setup.py")
    sl = {"__name__": "setup_lg", "__file__": spath}
    exec(compile(open(spath, encoding="utf-8").read(), spath, "exec"), sl)
    did = []
    sl["step_cert"] = lambda host: did.append(("cert", host)) or True
    sl["step_secrets"] = lambda: did.append("secrets")
    sl["pair"] = lambda starting=False: did.append(("pair", starting))
    sl["subprocess"] = type("S", (), {"run": staticmethod(lambda cmd, **k: did.append(os.path.basename(cmd[1])) or type("R", (), {"returncode": 0}))})
    def setup_lg():
        del did[:], FakeKeys.opened[:]
        old_argv, sys.argv = sys.argv, ["setup.py", "--lg"]
        old, sys.stdout = sys.stdout, io.StringIO()
        try:
            sl["main"]()
        except SystemExit as e:
            return e.code, sys.stdout.getvalue()
        finally:
            sys.stdout, sys.argv = old, old_argv
    kind[0] = "keys"
    code, out = setup_lg()
    assert code == 0 and FakeKeys.opened == [("192.0.2.9", True, "full")], "the TV is asked for the wider key, by a person in front of it"
    assert did == [("cert", "192.0.2.9"), "secrets", ("pair", True), "remote_fast.py"], did
    kind[0] = "full"
    code, out = setup_lg()
    assert code == 0 and not FakeKeys.opened and "LOOK AT THE TV" not in out and "TV key" in out and did[-1] == "remote_fast.py", "run again: the TV is not asked twice"
    kind[0] = "small"
    code, out = setup_lg()
    assert "webos.py --remote" in str(code) and "remote_fast.py" not in did, "no key for the buttons: it says what to run, and starts nothing"
    kind[0], real_init = "keys", FakeKeys.__init__
    FakeKeys.__init__ = lambda self, host, prompt=True, want="keys": (_ for _ in ()).throw(KeyboardInterrupt())
    code, out = setup_lg()
    FakeKeys.__init__ = real_init
    assert "press OK on the TV" in str(code) and not did, "Ctrl+C while the TV asks: one plain sentence, no traceback, nothing started"
    # setup.py --lg-stop and --lg-off: stop what still runs, check that nothing answers, say what is left; off deletes it.
    for f in sl["LG_LEFT"]:
        open(os.path.join(lgdir, f), "w").write("x")
    up, ran = [[("192.0.2.5", 8765)]], []

    def fake_run(cmd, **k):
        ran.append(cmd)
        out = ""
        if cmd[0] == "netstat":
            out = ("  TCP    192.0.2.5:8765    0.0.0.0:0    LISTENING    4242\n  TCP    127.0.0.1:8770    0.0.0.0:0    LISTENING    77\n"
                   "  TCP    192.0.2.5:8765    192.0.2.9:50000    ESTABLISHED    4242\n  TCP    0.0.0.0:445    0.0.0.0:0    LISTENING    4\n")
        if cmd[0] == "tasklist":
            out = '"python.exe","4242","Console","1","30.000 K"\n' if cmd[2].endswith(" 4242") else '"other.exe","77","Console","1","9 K"\n'
        if cmd[0] == "taskkill":
            up[0] = []
        return type("R", (), {"stdout": out, "stderr": "", "returncode": 0})

    sl["run"], sl["answering"], sl["WIN"] = fake_run, (lambda ports=None: list(up[0])), True
    sl["time"] = type("T", (), {"sleep": staticmethod(lambda s: None), "time": staticmethod(_time.time)})

    def setup_off(flag):
        old_argv, sys.argv = sys.argv, ["setup.py", flag]
        old, sys.stdout = sys.stdout, io.StringIO()
        try:
            sl["main"]()
            return 0, sys.stdout.getvalue()
        except SystemExit as e:
            return e.code, sys.stdout.getvalue()
        finally:
            sys.stdout, sys.argv = old, old_argv

    # setup.py --lg-desktop: two shortcuts on the Desktop, made by Windows itself, with the two icons; the values go in
    # the environment, never in the command. Where no shortcut comes out, two one-line files do the same. off deletes them.
    desk = tempfile.mkdtemp()
    sl["desktop_dir"] = lambda: desk
    code, out = setup_off("--lg-desktop")
    assert sorted(os.listdir(desk)) == ["SGA SecRemote - start.cmd", "SGA SecRemote - stop.cmd"] and "without the icons" in out, out
    for name, target, icon, text in sl["DESK"]:
        raw = open(os.path.join(desk, name + ".cmd"), "rb").read()
        assert raw.count(b"\r\n") == raw.count(b"\n") == 3 and raw.decode("ascii").splitlines()[-1] == 'call "%s"' % os.path.join(lgdir, target)
        ico = open(os.path.join(here, icon), "rb").read()
        assert ico[:6] == b"\x00\x00\x01\x00\x04\x00" and b"\x89PNG" in ico and len(ico) < 40000, icon + ": a Windows icon with four sizes"
    assert open(os.path.join(here, "lg-start.ico"), "rb").read() != open(os.path.join(here, "lg-stop.ico"), "rb").read()
    asked = [c for c in ran if c[0] == "powershell"]
    assert len(asked) == 2 and all(c[1:4] == ["-NoProfile", "-NonInteractive", "-Command"] and c[4] == sl["SHORTCUT"] for c in asked)
    assert lgdir not in sl["SHORTCUT"] and "$env:SGA_LNK" in sl["SHORTCUT"] and not re.search(r"bypass|iex|invoke-expression|http", sl["SHORTCUT"], re.I)
    shortcuts = []

    def with_shortcuts(cmd, **k):
        if cmd[0] == "powershell":
            shortcuts.append(k["env"])
            open(k["env"]["SGA_LNK"], "w").write("lnk")
        return fake_run(cmd, **k)

    sl["run"] = with_shortcuts
    code, out = setup_off("--lg-desktop")
    assert sorted(os.listdir(desk)) == ["SGA SecRemote - start.lnk", "SGA SecRemote - stop.lnk"] and "without the icons" not in out, "the plain files give way"
    assert [(os.path.basename(e["SGA_TARGET"]), os.path.basename(e["SGA_ICON"])) for e in shortcuts] == [("lg-start.cmd", "lg-start.ico,0"), ("lg-stop.cmd", "lg-stop.ico,0")]
    assert shortcuts[0]["SGA_DIR"] == lgdir and "eye closed" in out and "eye open" in out
    sl["run"] = fake_run
    code, out = setup_off("--lg-stop")
    assert code == 0 and ["taskkill", "/PID", "4242", "/T", "/F"] in ran and "SGA SecRemote - start.lnk (on the Desktop)" in out and len(os.listdir(desk)) == 2, out
    assert not [c for c in ran if c[0] == "taskkill" and c[2] != "4242"], "only the Python that listens on the remote's port is stopped"
    assert "NOT stopped: port 8770 is held by other.exe" in out and "ALL OFF." in out and "kept: webos_key.txt" in out
    assert all(os.path.exists(os.path.join(lgdir, f)) for f in sl["LG_LEFT"]), "stop deletes nothing"
    up[0], sl["WIN"] = [("192.0.2.5", 8765)], False
    code, out = setup_off("--lg-stop")
    assert code == 1 and "STILL ON" in out and "NOT ALL OFF" in out, "something still answers: it says so and ends with an error"
    up[0] = []
    code, out = setup_off("--lg-off")
    assert code == 0 and "ALL OFF." in out and not [f for f in sl["LG_LEFT"] if os.path.exists(os.path.join(lgdir, f))], "off deletes key, secrets, certificate"
    assert os.path.exists(os.path.join(lgdir, "setup.py")) and "192.0.2" not in out, "the program stays, and no address is printed"
    sl["WIN"] = True
    code, out = setup_off("--lg-off")
    assert code == 0 and not os.listdir(desk), "off also takes the two files off the Desktop"
    sl["WIN"] = False
    code, out = setup_off("--lg-desktop")
    assert "lg-start.cmd" in str(code) and not os.listdir(desk), "not on Windows: it says where the files are and writes nothing"
    for name, runs in (("lg-start.cmd", ["setup.py --lg", "setup.py --lg-stop"]), ("lg-stop.cmd", ["setup.py --lg-stop"])):
        raw = open(os.path.join(here, name), "rb").read()
        assert raw.count(b"\r\n") == raw.count(b"\n") and raw.decode("ascii"), name + ": ASCII, Windows line ends"
        assert re.findall(r'python\.exe" -u (setup\.py[^\r]*)', raw.decode("ascii")) == runs, name + " runs the setup and nothing else"
        assert not re.search(r"schtasks|reg add|powershell|curl|netsh|runas", raw.decode("ascii"), re.I), name + ": nothing at logon, no download of its own"
        asks = raw.decode("ascii").partition("winget install")  # Python, if it is missing, and only after a key is pressed
        assert ("pause >nul" in asks[0] and asks[2].split()[:3] == ["--exact", "--id", "Python.Python.3.13"] and "winget install" not in asks[2]) if name == "lg-start.cmd" else not asks[1], name
    open(os.path.join(lgdir, "tv.txt"), "w").write("192.0.2.20:5555")
    code, out = setup_off("--lg-off")
    assert "Android TV" in str(code), "an Android folder is never switched off this way"
    open(os.path.join(lgdir, "tv_webos.txt"), "w").write("192.0.2.9:3001 keys pin")
    code, out = setup_lg()
    assert "Android TV" in str(code) and not did, "a folder set up for an Android TV is left alone"
    del sys.modules["webos"]
# Windows tools answer in the console's own encoding (an Italian tasklist says "attività" in cp850), Python 3.15 reads
# UTF-8: every program output read as text must survive bytes that are not UTF-8 (seen on a real PC: the watch died).
for name in ("remote_fast.py", "setup.py"):
    code = open(os.path.join(here, name), encoding="utf-8").read()
    assert code.count("text=True") == code.count('text=True, errors="replace"') > 0, name + ": text=True without errors=replace"
assert b"attivit\x85 1234".decode("utf-8", errors="replace").split()[1] == "1234"
# Code from outside (docs/outside-code.md: Dogana, the standard). An action from outside is fixed by its full commit and listed,
# or it is not used; no line installs a package by name; every download carries its SHA-256; and each name that cannot
# be frozen is on the page. A name used and not listed, or listed and no longer used, fails here. Repository only: the
# download holds no workflow.
flows = sorted(glob.glob(os.path.join(here, ".github", "workflows", "*.yml")))
if flows:
    read = lambda *p: open(os.path.join(here, *p), encoding="utf-8").read()
    table = read("docs", "outside-code.md").split("\n## This repository\n")[1].split("\n## ")[0]
    listed = {n for cell in re.findall(r"^\| (`[^|]*)\|", table, re.M) for n in re.findall(r"`([^`]+)`", cell)}
    kind = lambda n: ("action" if "/" in n else "host" if re.fullmatch(r"[a-z0-9.-]+\.[a-z]+", n) else "winget" if "." in n else "runner" if re.match(r"(ubuntu|macos|windows)-", n)
                      else "sdk" if n in ("platform-tools", "emulator") or n.startswith("system-images;") else "system")
    want = lambda k: {n for n in listed if kind(n) == k}
    work = "\n".join(open(p, encoding="utf-8").read() for p in flows)
    files = [p for e in ("sh", "cmd") for p in glob.glob(os.path.join(here, "**", "*." + e), recursive=True)]
    scripts = work + "\n".join(open(p, encoding="utf-8").read() for p in files)
    outside = [u for u in re.findall(r"^\s*-?\s*uses:\s*(\S+)", work, re.M) if not u.startswith("./")]
    assert all(re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", u) for u in outside) and {u.split("@")[0] for u in outside} == want("action"), "an action from outside: its full commit and a line in docs/outside-code.md, or not used: %s" % outside
    assert not re.search(r"\b(pip3?|npm|pnpm|yarn|gem|cargo|go) +(install|add|i)\b|\bnpx +\S|\| *(sudo +)?(ba)?sh\b", scripts), "no line installs a package by name or pipes a download into a shell"
    assert set(re.findall(r"https?://([A-Za-z0-9.-]+)", scripts)) == want("host"), "the hosts the workflows and the scripts name are the ones on the page"
    assert set(re.findall(r"https://github\.com/([^\s\"]+)", scripts)) == {"$GITHUB_REPOSITORY.git"}, "from github.com the workflows take this repository and nothing else"
    assert [os.path.relpath(p, here).replace(os.sep, "/") for p in files if re.search(r"\b(curl|wget|Invoke-WebRequest|iwr)\b", open(p, encoding="utf-8").read())] == ["android/build.sh"] and not re.search(r"\b(curl|wget)\b", work), "one script downloads, no workflow does"
    build = read("android", "build.sh")
    assert len(re.findall(r"^\s*fetch \"?https://", build, re.M)) == len(set(re.findall(r"\b[0-9a-f]{64}\b", build))) > 0 and "sha256sum --check" in build and build.count("curl -") == 1, "android/build.sh: every download goes through fetch, with its SHA-256 written in the script"
    assert set(re.findall(r"^\s*runs-on:\s*(\S+)", work, re.M)) == want("runner"), "the runner images are the ones on the page"
    assert set(re.findall(r'"([^"$ ]+)"', " ".join(re.findall(r'sdkmanager" --install ([^<\n]*)', work)))) | set(re.findall(r'image: "([^"]+)"', work)) == want("sdk"), "what Google's installer takes is on the page"
    assert set(re.findall(r'MISSING=%MISSING% (\S+)"', read("install.cmd"))) == want("winget"), "the programs of install.cmd are on the page"
    guides = "\n".join(open(p, encoding="utf-8").read() for p in pages)   # the Pi runbooks install from a list: for pkg in ...; do
    asked = re.findall(r"(?:apk add|apt install|apt-get install -y|dnf install)(?: -q)?((?: [a-z0-9][a-z0-9-]*)+)", guides + read("setup.py") + scripts) + re.findall(r"for (?:p|pkg) in((?: [a-z0-9][a-z0-9-]*)+); do", guides)
    assert set(" ".join(asked).split()) == want("system"), "the system programs the guides ask for are on the page"
# The security stop on the code side (SECURITY.md): while SECURITY-STOP.md is in the repository a 0-day or a critical flaw is
# open, and this fails on purpose, on every pull request and in every release. The change that closes it takes the file away.
assert not os.path.exists(os.path.join(here, "SECURITY-STOP.md")), "SECURITY STOP: read SECURITY-STOP.md. Nothing is merged or released until the change that closes it"
print("all checks passed")
