# SPDX-License-Identifier: AGPL-3.0-or-later
"""Virtual TVs: try the remote on TVs you do not own. How to use it: docs/virtual-tvs.md.

A virtual TV here is a recording, never an invention: what a real Android TV system answered to the remote's own
questions, before and after each switch was pressed. The recordings are the files in tvs/.

  python virtual_tv.py replay            run the remote against every recording (no TV, no network, about a second)
  python virtual_tv.py record NAME       read-only: ask your own TV the remote's questions and save tvs/NAME.json
  python virtual_tv.py check NAME ADDR   press every switch on the TV at ADDR, restart it, turn it off, and save what it
                                         did. Only for an emulator or a TV you can afford to disturb: it asks first.
                                         It fails when something that worked in the saved recording no longer does.

It loads remote_fast.py in a folder of its own, so your settings, secrets and kept choices are not touched.
"""
import json, os, re, shutil, socket, ssl, struct, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
TVS = os.path.join(HERE, "tvs")
PANELS = ("profile", "privacy", "security", "health")  # the remote's functions that turn answers into what the page shows
# What the remote asks (names of its constants), and the questions that show what the TV really did, asked apart.
ASKS = ("TV_ASK", "PRIV_ASK", "SEC_ASK", "TUNE_ASK", "KEEP_ASK", "BT_WHY_ASK", "FRONT_ASK", "VOL_GET")
TRUTH = {
    "awake": "dumpsys power | grep -m1 mWakefulness=",
    "bluetooth radio": "dumpsys bluetooth_manager | grep -m2 -e enabled: -e state:; settings get global ble_scan_always_enabled",
    "location": "cmd location is-location-enabled",
    "advertising id present": "settings get secure advertising_id | grep -c -e -",
    "wireless debugging": "settings get global adb_wifi_enabled; getprop service.adb.tls.port; getprop ro.adb.secure",
    "network": "settings get global wifi_on; ls /sys/class/net; cat /sys/class/net/eth0/operstate",
    "wifi program": "getprop | grep -e svc.wpa_supplicant -e svc.vendor.wpa_supplicant -e svc.wificond",
    "update screens": "for a in MODULE_UPDATE_SETTINGS SYSTEM_UPDATE_SETTINGS; do cmd package resolve-activity --brief -a android.settings.$a | tail -1; done",
    "app on screen": "dumpsys activity activities | grep -i resumedactivity; dumpsys window displays | grep -m2 -e mCurrentFocus -e mFocusedApp",
    "audio inputs": "dumpsys media.audio_policy | grep -m8 -B3 AUDIO_DEVICE_IN_",
    "modules": "pm list packages --apex-only --show-versioncode",
    "shared permissions": "dumpsys package shared-users | grep -e SharedUser -e RECORD_AUDIO:.granted=true -e CAMERA:.granted=true | grep -B1 granted=true",
    "service names": "pm list packages | grep -e adservices -e ondevicepersonalization -e federatedcompute -e nearby.halfsheet -e tv.remote.service",
}
# A press: the remote's table and entry, the seconds a slow TV may take to show it (and 15 more), the panel to read again,
# its field, and what it must then say.
PRESSES = [
    ("PRIV", "mic/block", 3, "privacy", "mic_blocked", True), ("PRIV", "mic/allow", 3, "privacy", "mic_blocked", False),
    ("PRIV", "cam/block", 3, "privacy", "cam_blocked", True), ("PRIV", "cam/allow", 3, "privacy", "cam_blocked", False),
    ("SEC", "cast/off", 5, "security", "cast", "off"), ("SEC", "cast/on", 8, "security", "cast", "on"),
    ("SEC", "ads/limit", 2, "security", "ads_limited", True), ("SEC", "ads/free", 2, "security", "ads_limited", False),
    ("SEC", "keys/never", 2, "security", "keys", "never"), ("SEC", "keys/week", 2, "security", "keys", "week"),
    ("SEC", "unused/off", 12, "security", "unused", "off"), ("SEC", "unused/on", 12, "security", "unused", "on"),
    ("SEC", "bt/off", 6, "security", "bt", "off"), ("SEC", "bt/on", 6, "security", "bt", "on"),
]
ASK_OF = {"privacy": "PRIV_ASK", "security": "SEC_ASK"}


def load_remote(address="192.0.2.10:5555", adb="adb"):
    """The names of remote_fast.py, loaded in a throwaway folder that holds only the TV's address, adb and the list of flaws."""
    box = tempfile.mkdtemp(prefix="virtual-tv-")
    for name, text in (("tv.txt", address), ("adb.txt", adb)):
        with open(os.path.join(box, name), "w", encoding="utf-8") as f:
            f.write(text)
    shutil.copy(os.path.join(HERE, "cve_data.json"), box)
    ns = {"__name__": "remote_fast", "__file__": os.path.join(box, "remote_fast.py")}
    with open(os.path.join(HERE, "remote_fast.py"), encoding="utf-8") as f:
        exec(compile(f.read(), ns["__file__"], "exec"), ns)
    shutil.rmtree(box)  # everything was read at load
    return ns


def clean(text):
    """An answer without what could name a home: hardware addresses and network addresses are replaced."""
    text = re.sub(r"\b(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b", "02:00:00:00:00:00", text)
    text = re.sub(r"(?<=[\s:\[])(?!0\.0\.0\.0|127\.)\d{1,3}(?:\.\d{1,3}){3}(?=[:%\]/])", "192.0.2.1", text)
    return re.sub(r"\b(?:fe80|f[cd][0-9a-f]{2}|2[0-9a-f]{3})(?::[0-9a-f]{0,4}){2,7}", "2001:db8::1", text)


def door(host, port):
    """How a door of network debugging identifies a computer, and whether it takes the certificates of Wireless debugging,
    where CVE-2026-0073 is. First the packet any adb sends: "AUTH" is the key question of network debugging, "STLS" asks
    for the certificates, "CNXN" is no question at all. Then the certificates are asked for from this side.
    No key and no certificate of ours is offered, so nothing is accepted, opened or asked on the screen."""
    packet = lambda word, a, b, data=b"": struct.pack("<6I", word, a, b, len(data), sum(data), word ^ 0xFFFFFFFF) + data
    try:
        with socket.create_connection((host, port), 5) as s:
            s.sendall(packet(0x4E584E43, 0x01000001, 1 << 20, b"host::features=shell_v2,cmd\0"))
            answer = s.makefile("rb", buffering=0)
            head = answer.read(24) or b""
            if len(head) < 24:
                return "closed at once"
            answer.read(struct.unpack("<I", head[12:16])[0])
            s.sendall(packet(0x534C5453, 0x01000000, 0))
            wrap = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            wrap.check_hostname, wrap.verify_mode = False, ssl.CERT_NONE
            try:
                with wrap.wrap_socket(s) as tls:
                    said = "takes certificates (%s)" % tls.version()
            except (ssl.SSLError, OSError) as e:
                said = "no certificates (%s)" % type(e).__name__
            return head[:4].decode("ascii", "replace") + ", " + said
    except OSError as e:
        return "no answer (%s)" % type(e).__name__


def answers(ns):
    """{question: answer}, asked now."""
    out = {}
    for q in [ns[n] for n in ASKS] + list(TRUTH.values()):
        try:
            out[q] = clean(ns["ask"](q, timeout=60))
        except (subprocess.TimeoutExpired, OSError):
            out[q] = ""
    return out


def panels(ns):
    """What the page would show, without the list of flaws (it depends on the release, not on the TV)."""
    said = {p: ns[p]() for p in PANELS}
    for field in ("missing", "shield"):
        said["health"].pop(field, None)
    return json.loads(json.dumps(said))


class Virtual:
    """A TV made of a recording: it answers what was recorded, and after a press what was recorded after that press."""

    def __init__(self, recording, ns):
        self.base, self.after, self.now = recording["answers"], recording.get("after", {}), {}
        self.presses = {ns[table][entry]: table + " " + entry for table, entry, *_ in PRESSES}
        ns["adb"], ns["tv"] = self.adb, self.tv

    def adb(self, *args, **_):
        if args[0] != "-s":
            return ""
        if args[-1] not in self.base:
            raise KeyError("this recording has no answer to: %s\nRecord it again: docs/virtual-tvs.md" % args[-1][:120])
        return self.now.get(args[-1], self.base[args[-1]])

    def tv(self, command, tap=False):
        self.now = dict(self.now, **self.after.get(self.presses.get(command, ""), {}))
        return True


def save(name, data):
    os.makedirs(TVS, exist_ok=True)
    with open(os.path.join(TVS, name + ".json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
        f.write("\n")


def record(name, ns, how):
    data = {"name": name, "how": how, "made": time.strftime("%Y-%m-%d"), "answers": answers(ns)}
    replayed = load_remote()
    Virtual(data, replayed)
    data["page"] = panels(replayed)  # from the cleaned answers, so a replay must give the same
    if not data["page"]["profile"]:
        sys.exit("The TV did not answer. Is network debugging on, and is this computer accepted?")
    save(name, data)
    return data


def until(look, good, most, step=1):
    """Look again and again until the answer is the hoped one, for `most` seconds at most; the last answer is returned.
    A TV that is done early is not waited for, a slow one gets all its time."""
    stop = time.monotonic() + most
    while True:
        got = look()
        if good(got) or time.monotonic() >= stop:
            return got
        time.sleep(step)


def report(data, old, old_took, worse):
    """One run as a short page: the verdict, what changed since the saved recording, where the time went.
    GitHub shows it on the run's own page (GITHUB_STEP_SUMMARY), so nobody has to open a log to know."""
    rows, took = data["rows"], data["took"]
    clock = lambda seconds: "%d min %02d s" % divmod(seconds, 60)
    names = lambda some: ", ".join(some) or "nothing"
    cell = lambda text: " ".join(str(text).replace("|", "/").split())[:200]
    count = lambda ok: sum(1 for r in rows if r[2] is ok)
    new = [what for what, _, _ in rows if old and what not in old]
    out = ["### %s: Android %s, %d ok, %d NO, %d noted, in %s" % (data["name"], data["page"]["profile"].get("android"), count(True), count(False), count(None), clock(sum(took.values()))), ""]
    if old:
        out.append("Against the saved recording%s: worse: **%s**; better: %s; new here: %s." % (
            " (%s)" % clock(sum(old_took.values())) if old_took else "", names(worse),
            names([what for what, _, ok in rows if ok and old.get(what) is False]), names(new)))
    else:
        out.append("No saved recording to compare with.")
    shown = [r for r in rows if r[2] is False or r[0] in new]
    if shown:
        out += ["", "| | What | What the TV did |", "| --- | --- | --- |"]
        out += ["| %s | %s | %s |" % ({True: "ok", False: "NO", None: "noted"}[ok], cell(what), cell(got)) for what, got, ok in shown]
    slow = sorted(took, key=took.get, reverse=True)[:5]
    out += ["", "Where the time went: " + ", ".join("%s %d s%s" % (what, took[what], " (%+d)" % (took[what] - old_took[what]) if abs(took[what] - old_took.get(what, took[what])) >= 5 else "") for what in slow) + "."]
    return "\n".join(out) + "\n"


def check(name, address, adb):
    """Every switch pressed for real, what the page then says next to what the TV did."""
    ns = load_remote(address, adb)
    ns["adb"]("connect", address, timeout=20)
    old, old_took, clock = {}, {}, [time.monotonic()]
    if os.path.exists(os.path.join(TVS, name + ".json")):
        with open(os.path.join(TVS, name + ".json"), encoding="utf-8") as f:
            saved = json.load(f)
        old, old_took = {what: ok for what, _, ok in saved.get("rows", [])}, saved.get("took", {})
    data = record(name, ns, "check: every switch pressed on a running system")
    rows, page = [], data["page"]
    data["rows"], data["after"], data["took"] = rows, {}, {}

    def row(what, got, ok):   # ok None: nothing to compare, noted only
        rows.append([what, str(got), ok])
        data["took"][what], clock[0] = round(time.monotonic() - clock[0]), time.monotonic()   # the stopwatch: the seconds since the row before
        print("%-3s %s: %s" % ({True: "ok", False: "NO", None: "-"}[ok], what, got), flush=True)
        save(name, data)

    def read(call, *args, **more):   # the TV may be away for a moment: no answer is an answer too
        try:
            return call(*args, **more)
        except (subprocess.TimeoutExpired, OSError):
            return ""

    def there():
        """Wait until the TV answers. On the Pi the remote connects again by itself every 5 seconds; here nothing does, and
        a press sent while the link is down would be written down as a switch that does not work."""
        for _ in range(30):
            if read(ns["ask"], "echo here", timeout=8).strip():
                return
            time.sleep(2)
        sys.exit("The TV stopped answering for a minute. This says nothing about the switches: run it again.")

    def press(command):
        there()
        ns["tv"](command)

    def done():
        """Presses go down one open line to the TV and are done there one after the other: wait for the end of the last one.
        A mark is written after it (a debug value that the TV forgets at its next start) and looked for."""
        mark = str(time.monotonic_ns())
        ns["tv"]("setprop debug.virtual_tv.done " + mark)
        until(lambda: read(ns["ask"], "getprop debug.virtual_tv.done").strip(), lambda got: got == mark, 30)

    truth = lambda key: clean(read(ns["ask"], TRUTH[key], timeout=30)).strip().replace("\n", ", ")
    def adb_door(port):   # through adb itself, so that it is the TV's own door also inside an emulator
        ns["adb"]("-s", address, "forward", "tcp:45555", "tcp:" + port)
        said = door("127.0.0.1", 45555)
        time.sleep(5)   # seen once: the link dropped a moment after this, for less than 3 seconds
        there()
        return said

    said = adb_door("5555")
    if "," not in said:   # an emulator's adb may come in another way only: open the usual door, as "adb tcpip 5555" does
        ns["adb"]("-s", address, "tcpip", "5555")
        time.sleep(8)
        ns["adb"]("connect", address, timeout=20)
        said = adb_door("5555")
    row("network debugging door", said, None)
    for key in ("wireless debugging", "network", "wifi program", "update screens", "app on screen", "audio inputs", "location", "advertising id present", "service names"):
        row(key, truth(key), None)
    for table, entry, wait, panel, field, want in PRESSES:
        if page[panel].get(field) == "none" or (table == "PRIV" and not page["profile"]["blocks"]):
            row(entry, "not on this TV", None)
            continue
        press(ns[table][entry])
        done()
        # The press is done: the page is looked at until it says so, and a slow TV gets as long as it always did.
        # Bluetooth also has to finish turning, or the next press would find it halfway.
        settled = lambda got: got == want and (field != "bt" or "TURNING" not in truth("bluetooth radio"))
        until(lambda: (read(ns[panel]) or {}).get(field), settled, wait + 15)
        question = ns[ASK_OF[panel]]
        data["after"][table + " " + entry] = {question: clean(read(ns["ask"], question, timeout=60))}
        got = ns[panel]().get(field)
        row(entry, "%s = %s%s" % (field, got, "; radio: " + truth("bluetooth radio") if field == "bt" else ""), got == want)
    read(ns["ask"], "svc wifi disable; sleep 6; echo done", timeout=20)   # the remote has no such switch: is "Wi-Fi off" true when it says so?
    got = ns["health"]().get("wifi")
    row("Wi-Fi turned off on the TV", "wifi = %s; %s" % (got, truth("wifi program")), got is False)
    read(ns["ask"], "svc wifi enable; echo done")
    # Presses with no field to read back: what the TV did is asked apart.
    app = lambda: (re.search(r" u\d+ ([\w./$]+)", read(ns["ask"], ns["FRONT_ASK"])) or [None, ""])[1]
    front = app()
    press(ns["TUNE"]["run"])
    done()
    time.sleep(3)
    row("Optimize leaves the app on screen", "%s, then %s" % (front, app()), bool(front) and app() == front)
    held = ns["privacy"]()
    press(ns["PRIV"]["apps/revoke"])
    done()
    left = until(lambda: read(ns["privacy"]) or {}, lambda now: now.get("mic_apps") == now.get("cam_apps") == [], 10)
    row("Revoke all permissions", "microphone held by %s, then %s; camera by %s, then %s" % (
        held.get("mic_apps"), left.get("mic_apps"), held.get("cam_apps"), left.get("cam_apps")), left.get("mic_apps") == left.get("cam_apps") == [])
    # Android gives some of these permissions by an app's role, and looks at the roles again when an app is turned on or
    # off, as the remote's own switches do. A revoked permission must not come back then.
    def after_a_switch():
        for entry in ("cast/off", "cast/on"):
            press(ns["SEC"][entry])
        done()
        now = until(lambda: read(ns["privacy"]) or {}, lambda now: now.get("mic_apps") or now.get("cam_apps"), 15)
        return now.get("mic_apps"), now.get("cam_apps")
    mic, cam = after_a_switch()
    row("Revoked permissions stay revoked", "after Cast off and on: microphone held by %s, camera by %s" % (mic, cam), mic == cam == [])
    if mic or cam:   # TO BE REMOVED: what works on this Android?
        say = lambda q: clean(read(ns["ask"], q, timeout=30)).strip().replace("\n", ", ")[:400]
        tts = "com.google.android.tts android.permission.RECORD_AUDIO"
        flags = "dumpsys package com.google.android.tts | grep RECORD_AUDIO"
        row("Try 0", say("pm set-permission-flags %s user-set 2>&1 | head -2; %s" % (tts, flags)), None)
        for n, more in enumerate(("pm set-permission-flags %s user-set user-fixed" % tts, "cmd appops set com.google.android.tts RECORD_AUDIO ignore", "cmd appops set --uid com.google.android.tts RECORD_AUDIO ignore"), 1):
            first = say("pm revoke %s 2>&1; %s 2>&1; %s; cmd appops get com.google.android.tts RECORD_AUDIO" % (tts, more, flags))
            back = after_a_switch()
            row("Try %d" % n, "%s || then %s || %s" % (first, back, say(flags + "; cmd appops get com.google.android.tts RECORD_AUDIO")), None)
    row("system parts that hold one and are not in that list", truth("shared permissions") or "none", None)
    # An app opened during the screensaver: by itself it stays hidden behind it (seen on a real TV), so the remote ends the
    # screensaver first. Tried without and with that, on the same screensaver.
    alone, pkg = ns["launch"]("YouTube").replace(ns["WAKE"], ""), ns["APPS"]["YouTube"][0]
    awake = lambda: truth("awake").rpartition("=")[2]
    for what, command in (("An app opened during the screensaver, not woken first", alone), ("An app opened during the screensaver", ns["launch"]("YouTube"))):
        read(ns["ask"], "settings put secure screensaver_enabled 1; am force-stop %s; input keyevent KEYCODE_WAKEUP; input keyevent KEYCODE_HOME; echo done" % pkg, timeout=40)
        until(awake, lambda got: got == "Awake", 6)
        time.sleep(3)
        read(ns["ask"], "service call dreams 1; echo done", timeout=20)
        before = until(lambda: (awake(), app()), lambda now: now[0] == "Dreaming" and "Dream" in now[1], 8)[0]   # the screensaver itself is up, not only announced
        press(command)
        done()
        got, front = until(lambda: (awake(), app()), lambda now: now[0] == "Awake" and pkg in now[1], 10)
        row(what, "%s, then %s; in front: %s" % (before, got, front), None if command == alone or before != "Dreaming" else got == "Awake")
    # Off before standby and before the restart, where some TVs turn things on again. The remote is not running here, so
    # nothing sets them back: this is what the TV does by itself.
    for entry in ("bt/off", "unused/off"):
        if page["security"].get(entry.split("/")[0]) != "none":
            press(ns["SEC"][entry])
    done()
    until(lambda: read(ns["security"]) or {}, lambda now: now.get("bt") in ("off", "none") and now.get("unused") in ("off", "none") and "TURNING" not in truth("bluetooth radio"), 12)
    for state, want in (("Standby", ("Asleep", "Dozing", "Dreaming")), ("Standby pressed again", ("Awake",))):
        press("input keyevent " + ns["KEYS"]["Power"])
        time.sleep(8)
        got = truth("awake").rpartition("=")[2]
        row(state, got, got in want)
        row("Bluetooth, turned off before: after " + state, "bt = %s; radio: %s" % (ns["security"]().get("bt"), truth("bluetooth radio")), None)
    # The certificates' door: Wireless debugging, turned on for this check only.
    read(ns["ask"], "settings put global adb_wifi_enabled 1; sleep 4; echo done", timeout=20)
    tls = read(ns["ask"], "getprop service.adb.tls.port").strip()
    row("Wireless debugging door", adb_door(tls) if tls.isdecimal() and int(tls) > 0 else "did not open here", None)
    read(ns["ask"], "settings put global adb_wifi_enabled 0; echo done")
    # Restart: does the microphone block hold, and does the clock the page shows start over?
    if page["profile"]["blocks"]:
        press(ns["PRIV"]["mic/block"])
        time.sleep(3)
    up, t0, h = ns["health"]().get("seconds", 0), time.time(), {}
    press(ns["TUNE"]["restart"])
    while time.time() - t0 < 400 and not ("seconds" in h and h["seconds"] < up):
        time.sleep(2)
        h = read(ns["health"]) or {}
    back = time.time() - t0
    row("Clean restart", "back after %d s, up for %s s (%s before)" % (back, h.get("seconds"), up), h.get("seconds", up) < up)
    time.sleep(30)
    if page["profile"]["blocks"]:
        blocked = ns["privacy"]().get("mic_blocked")
        row("the microphone block after a restart", blocked, blocked is True)
    left = ns["security"]()
    row("Bluetooth, turned off before: after the restart", "bt = %s; %s" % (left.get("bt"), clean(read(ns["ask"], ns["BT_WHY_ASK"])).strip()[-160:]), None)
    row("Unused services, turned off before: after the restart", left.get("unused"), None)
    row("the home screen after the restart", app(), bool(app()))
    press(ns["TUNE"]["off"])
    # A TV that started again instead of turning off would answer after the time its restart has just taken: it is
    # looked for after twice that time (half a minute at least, two minutes at most), not after a minute whatever the TV.
    wait = min(max(30, 2 * back), 120)
    time.sleep(wait)
    gone = not (read(ns["ask"], "echo here", timeout=8) or "").strip()
    row("Turn off completely", "no answer %d s later (its restart took %d s)" % (wait, back) if gone else "still answers", gone)
    worse = [what for what, _, ok in rows if old.get(what) and not ok] + [what for what, ok in old.items() if ok and what not in [r[0] for r in rows]]
    print("WORSE THAN THE SAVED RECORDING: " + ", ".join(worse) if worse else "nothing worse than the saved recording" if old else "no earlier recording to compare")
    text = report(data, old, old_took, worse)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text)
    return not worse


def replay():
    """Every recording: the page must say what it said when it was recorded, and after a press what the TV then did."""
    bad = 0
    names = sorted(f[:-5] for f in os.listdir(TVS) if f.endswith(".json")) if os.path.isdir(TVS) else []
    for name in names:
        with open(os.path.join(TVS, name + ".json"), encoding="utf-8") as f:
            data = json.load(f)
        ns = load_remote()
        tv = Virtual(data, ns)
        said = panels(ns)
        wrong = ["%s says something else than when recorded" % p for p in PANELS if said[p] != data["page"][p]]
        noted = {what: ok for what, _, ok in data.get("rows", [])}
        for table, entry, _, panel, field, want in PRESSES:
            if table + " " + entry in data.get("after", {}):
                tv.tv(ns[table][entry])
                if (ns[panel]().get(field) == want) != noted[entry]:
                    wrong.append("%s: %s" % (entry, ns[panel]().get(field)))
        bad += bool(wrong)
        print("%-24s Android %-3s %s" % (name, data["page"]["profile"]["android"], "; ".join(wrong) or "ok, %d presses" % len(data.get("after", {}))))
    return names, bad


if __name__ == "__main__":
    job, rest = (sys.argv[1:] or [""])[0], sys.argv[2:]
    saved = lambda name: open(os.path.join(HERE, name)).read().strip() if os.path.exists(os.path.join(HERE, name)) else ""
    adb_program = os.environ.get("ADB") or saved("adb.txt") or "adb"
    if job == "replay":
        found, failed = replay()
        sys.exit("no recording in tvs/" if not found else bool(failed))
    if job not in ("record", "check") or not rest or not re.fullmatch(r"[a-z0-9-]{1,60}", rest[0]):
        sys.exit(__doc__)
    where = rest[1] if rest[1:] else saved("tv.txt") if job == "record" else ""
    if not where:
        sys.exit(__doc__)
    where += "" if ":" in where else ":5555"
    if job == "record":
        print("Reading only: nothing is changed on the TV. The file lists the apps installed on it: read it before you share it.")
        record(rest[0], load_remote(where, adb_program), "record: read-only, a real TV")
    elif not sys.stdin.isatty() or input("This presses every switch of the remote on that TV, restarts it and turns it off. Type YES: ") == "YES":
        sys.exit(0 if check(rest[0], where, adb_program) else 1)
