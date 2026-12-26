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
# A press: the remote's table and entry, seconds to wait, the panel to read again, its field, and what it must then say.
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


def check(name, address, adb):
    """Every switch pressed for real, what the page then says next to what the TV did."""
    ns = load_remote(address, adb)
    ns["adb"]("connect", address, timeout=20)
    old = {}
    if os.path.exists(os.path.join(TVS, name + ".json")):
        with open(os.path.join(TVS, name + ".json"), encoding="utf-8") as f:
            old = {what: ok for what, _, ok in json.load(f).get("rows", [])}
    data = record(name, ns, "check: every switch pressed on a running system")
    rows, page = [], data["page"]
    data["rows"], data["after"] = rows, {}

    def row(what, got, ok):   # ok None: nothing to compare, noted only
        rows.append([what, str(got), ok])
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
        time.sleep(wait)
        question = ns[ASK_OF[panel]]
        data["after"][table + " " + entry] = {question: clean(read(ns["ask"], question, timeout=60))}
        got = ns[panel]().get(field)
        if got != want:   # a slow TV: one more look, and that answer is the one kept
            time.sleep(15)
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
    time.sleep(10)
    row("Optimize leaves the app on screen", "%s, then %s" % (front, app()), bool(front) and app() == front)
    held = ns["privacy"]()
    press(ns["PRIV"]["apps/revoke"])
    time.sleep(10)
    left = ns["privacy"]()
    row("Revoke all permissions", "microphone held by %s, then %s; camera by %s, then %s" % (
        held.get("mic_apps"), left.get("mic_apps"), held.get("cam_apps"), left.get("cam_apps")), left.get("mic_apps") == left.get("cam_apps") == [])
    row("system parts that hold one and are not in that list", truth("shared permissions") or "none", None)
    # An app opened during the screensaver: by itself it stays hidden behind it (seen on a real TV), so the remote ends the
    # screensaver first. Tried without and with that, on the same screensaver.
    alone = ns["launch"]("YouTube").replace(ns["WAKE"], "")
    for what, command in (("An app opened during the screensaver, not woken first", alone), ("An app opened during the screensaver", ns["launch"]("YouTube"))):
        read(ns["ask"], "settings put secure screensaver_enabled 1; am force-stop %s; input keyevent KEYCODE_WAKEUP; input keyevent KEYCODE_HOME; sleep 3; service call dreams 1; sleep 6; echo done" % ns["APPS"]["YouTube"][0], timeout=40)
        before = truth("awake").rpartition("=")[2]
        press(command)
        time.sleep(10)
        got = truth("awake").rpartition("=")[2]
        row(what, "%s, then %s; in front: %s" % (before, got, app()), None if command == alone or before != "Dreaming" else got == "Awake")
    # Off before standby and before the restart, where some TVs turn things on again. The remote is not running here, so
    # nothing sets them back: this is what the TV does by itself.
    for entry in ("bt/off", "unused/off"):
        if page["security"].get(entry.split("/")[0]) != "none":
            press(ns["SEC"][entry])
    time.sleep(12)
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
        time.sleep(5)
        h = read(ns["health"]) or {}
    row("Clean restart", "back after %d s, up for %s s (%s before)" % (time.time() - t0, h.get("seconds"), up), h.get("seconds", up) < up)
    time.sleep(30)
    if page["profile"]["blocks"]:
        blocked = ns["privacy"]().get("mic_blocked")
        row("the microphone block after a restart", blocked, blocked is True)
    left = ns["security"]()
    row("Bluetooth, turned off before: after the restart", "bt = %s; %s" % (left.get("bt"), clean(read(ns["ask"], ns["BT_WHY_ASK"])).strip()[-160:]), None)
    row("Unused services, turned off before: after the restart", left.get("unused"), None)
    row("the home screen after the restart", app(), bool(app()))
    press(ns["TUNE"]["off"])
    time.sleep(60)
    gone = not (read(ns["ask"], "echo here", timeout=8) or "").strip()
    row("Turn off completely", "no answer a minute later" if gone else "still answers", gone)
    worse = [what for what, _, ok in rows if old.get(what) and not ok] + [what for what, ok in old.items() if ok and what not in [r[0] for r in rows]]
    print("WORSE THAN THE SAVED RECORDING: " + ", ".join(worse) if worse else "nothing worse than the saved recording" if old else "no earlier recording to compare")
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
