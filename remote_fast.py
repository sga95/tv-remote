# SPDX-License-Identifier: AGPL-3.0-or-later
"""SGA SecRemote, a local TV remote: a web page on your phone that controls an Android TV on the same home network.
(An LG webOS TV works too, through webos.py instead of adb: same page, what needs adb is switched off. See WEBOS below.)

Run:  python remote_fast.py     then open the printed address on the phone (same Wi-Fi).

How it works, in one breath: the phone loads one page from this program; every button sends a
small request back; this program turns the request into one fixed command and hands it to the
TV through adb (Android's own debugging tool). Nothing leaves the home network.

The file reads top to bottom in this order:
  1. Settings          the small text files next to this script
  2. Commands          the complete list of things the remote may ever send to the TV
  3. Secrets, pairing  who is allowed to use the remote
  4. Talking to the TV adb, the volume reading
  5. Owner panel       live health numbers and the traffic watch
  6. The page          its style (CSS), its behaviour (JS) and its buttons (HTML)
  7. Web server        checks every request, then answers it
  8. Start             certificate, then serve

Safety rules this file keeps (each one is checked by test_remote_fast.py where it can be):
- It listens on the computer's home-network address only, and serves home-network clients only.
- It is closed by default: no TV address, no certificate or no paired phone means no remote.
- Every request needs a secret in its address, or the one-time pairing ticket made for its sender.
  Secrets are compared in constant time and never logged.
- Whatever the phone sends is only ever used to look a command up in the fixed lists of section 2.
  One exception, the keyboard: the text it types reaches the TV, but only ASCII letters, digits and spaces,
  at most 40, checked one by one; nothing the TV's shell could read as an instruction gets through.
  That text is never recorded anywhere.
- adb is started with a list of arguments, never through a shell on this computer.
- Encryption (TLS) is mandatory. Secrets live in files next to the script, never in the code.
- Nothing is recorded about what is watched. Counters live in memory and vanish on exit.
"""
import collections, hashlib, hmac, ipaddress, json, os, re, secrets, socket, ssl, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote

# ============================================================ 1. Settings
_dir = os.path.dirname(os.path.abspath(__file__))  # the folder this script is in


def _cfg(name):
    """Read one setting file next to this script ("" if it is not there).
    Settings live in files (tv.txt, adb.txt) so the code holds nothing personal and can be published as is."""
    f = os.path.join(_dir, name)
    return open(f).read().strip() if os.path.exists(f) else ""


ADB = _cfg("adb.txt") or "adb"  # path to the adb program; plain "adb" works when it is on PATH
TV = _cfg("tv.txt")             # the TV as address:port, for example 192.168.1.50:5555
TRIAL = _cfg("trial.txt") == "on"  # show also the parts nobody has tried on a real TV yet (see page)
TV_ID = _cfg("tv_id.txt")       # SHA-256 of the TV's Cast id (setup.py): finds the TV again when the router moves it
# An LG TV (webOS) has no adb. Without tv.txt, the TV that webos.py connected to is used instead (tv_webos.txt: its
# address and port), through webos.py's own link: the TV's second screen service. Only what that link can do is on
# then: the keys of LG_KEYS. Everything that needs adb answers 404, and the page shows it in its place, off, as work in progress.
WEBOS = "" if TV else _cfg("tv_webos.txt").split(" ")[0]
if WEBOS:
    import webos
    TV = WEBOS
    webos.QUIET = True  # the link's own remarks stay out of the remote's window
if not TV:
    sys.exit("tv.txt is missing: put the TV address and port in it, for example 192.168.1.50:5555")
if ":" not in TV:
    TV += ":5555"  # adb lists the TV as address:5555; without the port the link would always look missing
PORT = 8765                     # the port the phone connects to
# Windows only: start helper programs without a console window, so nothing flashes when this runs in the background.
NOWIN = 0x08000000 if sys.platform == "win32" else 0

# ============================================================ 2. Commands
# These tables are the whole vocabulary of the remote. A request can only pick an entry by its name.

KEYS = {  # button name -> Android key code
    "Power": "KEYCODE_POWER", "Home": "KEYCODE_HOME", "Back": "KEYCODE_BACK", "Menu": "KEYCODE_MENU",
    "Up": "KEYCODE_DPAD_UP", "Down": "KEYCODE_DPAD_DOWN", "Left": "KEYCODE_DPAD_LEFT", "Right": "KEYCODE_DPAD_RIGHT",
    "OK": "KEYCODE_DPAD_CENTER",
    "Vol+": "KEYCODE_VOLUME_UP", "Vol-": "KEYCODE_VOLUME_DOWN", "Mute": "KEYCODE_VOLUME_MUTE",
    "Ch+": "KEYCODE_CHANNEL_UP", "Ch-": "KEYCODE_CHANNEL_DOWN",
    "Play/Pause": "KEYCODE_MEDIA_PLAY_PAUSE", "Input": "KEYCODE_TV_INPUT",
    "Audio": "KEYCODE_MEDIA_AUDIO_TRACK",  # the next audio track, or the app's own list of them (Netflix opens Audio and Subtitles)
    "Pause": "KEYCODE_MEDIA_PAUSE",  # not on the page: for phone automations (pause only, never toggles)
    "Enter": "KEYCODE_ENTER",        # the keyboard's Search button
}
for digit in range(10):  # the number pad: "0".."9"
    KEYS[str(digit)] = f"KEYCODE_{digit}"

# The same buttons on an LG TV: button name -> the name the TV's own remote service knows the key by. A button that is
# not here does nothing on an LG: Play/Pause (the TV has two keys, Play and Pause, and does not say which one is due)
# and Audio. Apps, the volume bar, the keyboard and every panel that reads or changes Android are adb only.
LG_KEYS = {
    "Power": "POWER", "Home": "HOME", "Back": "BACK", "Menu": "MENU",
    "Up": "UP", "Down": "DOWN", "Left": "LEFT", "Right": "RIGHT", "OK": "ENTER",
    "Vol+": "VOLUMEUP", "Vol-": "VOLUMEDOWN", "Mute": "MUTE", "Ch+": "CHANNELUP", "Ch-": "CHANNELDOWN",
    "Input": "INPUT_HUB", "Pause": "PAUSE", "Enter": "ENTER",
}
for digit in range(10):
    LG_KEYS[str(digit)] = str(digit)
# More than keys, only when the TV gave the wider key (python webos.py --remote --all): the app buttons below, by the
# id the app has on an LG; the volume level; typing.
LG_APPS = {"Netflix": "netflix", "Prime": "amazon", "YouTube": "youtube.leanback.v4", "Spotify": "spotify-beehive"}
LG_SEEN = set()  # the app ids the TV listed last: a button opens its app only when the TV has it
LG_ID = re.compile(r"[A-Za-z0-9._-]{1,80}")

APPS = {  # button name -> (Android package, colour of the line under the button)
    "Netflix": ("com.netflix.ninja", "#e50914"), "Prime": ("com.amazon.amazonvideo.livingroom", "#00a8e1"),
    "YouTube": ("com.google.android.youtube.tv", "#ff0000"), "Spotify": ("com.spotify.tv.android", "#1db954"),
    "Twitch": ("tv.twitch.android.app", "#9146ff"), "Free My TV": ("io.freemytv", "#f5a623"),
}
LAUNCHER = "io.freemytv"  # the TV's home screen app: it is never force-stopped
# An app opened during the screensaver opens behind it and stays hidden until a key is pressed. So a command that opens
# something first ends the screensaver, and only that: a TV that is on or in standby gets no extra key.
WAKE = "dumpsys power | grep -q mWakefulness=Dreaming && input keyevent KEYCODE_WAKEUP; "


def launch(name):
    """The command that opens an app. The TV has little memory, so opening one streaming app
    also closes the others in the list (never the launcher). Opening the launcher closes nothing."""
    pkg = APPS[name][0]
    cmd = WAKE + "monkey -p " + pkg + " -c android.intent.category.LEANBACK_LAUNCHER 1"  # monkey = Android's way to start an app by package
    if pkg != LAUNCHER:
        cmd += "".join("; am force-stop " + other for other, _ in APPS.values() if other not in (pkg, LAUNCHER))
    return cmd


# The four sound settings the presets write. They exist on TVs built by TPV (Philips); other makers name theirs
# differently or keep them out of reach, so the page shows the presets only on a TV that has all four (see profile()).
SOUND_KEYS = ("sound_dialog_enhancement", "sound_advanced_volume_leveler", "sound_treble", "sound_bass")


# Sound presets: the values of the four settings, in that order. "Normal" holds the values the TV had before
# (kept in diag/audio-restore-2026-11-10.txt).
SND_VALUES = {"Voice": (1, 1, 60, 45), "Movie": (0, 0, 55, 60), "Night": (1, 1, 50, 40), "Normal": (0, 0, 50, 50)}
# One preset = the four settings written one after the other.
SND = {name: "; ".join(f"settings put global {key} {value}" for key, value in zip(SOUND_KEYS, values))
       for name, values in SND_VALUES.items()}

# Volume. Reading the level works (stream 3 is the media stream), but the tested TV ignores a direct
# "set volume" (--set and --adj do nothing): it only obeys the volume key. So the volume bar on the page
# asks for 1 to 5 key presses at a time, and these ten fixed commands are all it can ask for.
# The presses of one request run side by side ("&"): measured on the TV, 3 take 0.5 s and 6 take 0.75 s,
# about twice as fast as one after the other. That is the TV's own pace; nothing faster was found.
VOL = "cmd media_session volume --stream 3 "
# Reading the level: Android 11 and later answer the first form, older versions the second ("media" was its name then).
VOL_GET = VOL + "--get || media volume --stream 3 --get"

# What kind of TV is this? One read-only question, asked when the page opens, so the remote can adapt instead of
# assuming the TV it was written on: maker, model, Android version and level, the installed apps, the settings that exist.
# No list of brands is kept anywhere: a feature is offered when the TV itself shows it can do it.
TV_ASK = "; echo '#next#'; ".join((
    "getprop ro.product.brand", "getprop ro.product.model", "getprop ro.build.version.release",
    "getprop ro.build.version.sdk", "pm list packages", "settings list global"))
VSTEP = {}  # "up/2" -> "input keyevent KEYCODE_VOLUME_UP & input keyevent KEYCODE_VOLUME_UP &"
for way in ("up", "down"):
    for presses in (1, 2, 3, 4, 5):
        VSTEP[f"{way}/{presses}"] = f"input keyevent KEYCODE_VOLUME_{way.upper()} & " * presses

# Block jump (optional touchpad gesture, see the page): one arrow key pressed JUMP times in one go.
# One `input keyevent` with several key codes sends them one after the other.
JUMP = 5
JUMPS = {d: "input keyevent " + " ".join([KEYS[d]] * JUMP) for d in ("Up", "Down", "Left", "Right")}

# Keyboard (see the page): text typed on the phone goes into the search field on the TV. It is the one command with
# something from the phone in it, so the text must match TYPE_OK in full: ASCII letters, digits and spaces, at most
# TYPE_MAX. No quote, no ; $ & | or newline, nothing the TV's shell would read as an instruction. A space travels as %s,
# the way `input text` wants it. The text only passes through: it is never kept, counted or shown, here or on the panel.
TYPE_MAX = 40
TYPE_OK = re.compile(r"[A-Za-z0-9 ]{1,%d}" % TYPE_MAX)
DELS = {str(n): "input keyevent " + " ".join(["KEYCODE_DEL"] * n) for n in range(1, TYPE_MAX + 1)}  # erase n letters
# Apps whose own search ignores typed letters and takes only the arrows and OK: there the page sends the whole text as
# the app's own search link instead (find/<text>), which opens its search with the results. Prime Video: no search
# request and no system search on the tested TV, but its web link opens the search (tried on it on 2026-12-13; when
# Prime asks who is watching, the results come after the profile is picked). The text is the same TYPE_OK text, a space
# travels as +, and the link is sent only while that app is on screen.
FINDS = {"com.amazon.amazonvideo.livingroom": "https://app.primevideo.com/search?phrase="}
FRONT_ASK = "dumpsys activity activities | grep -m1 -e topResumedActivity -e mResumedActivity"   # Android 12 has only the second name


def front_find():
    """(package, search link) of the app on screen when it is in FINDS, else ("", "")."""
    try:
        on = re.search(r" ([\w.]+)/", ask(FRONT_ASK))
    except (subprocess.TimeoutExpired, OSError):
        return "", ""
    return (on[1], FINDS[on[1]]) if on and on[1] in FINDS else ("", "")

# Volume bar safety, so a slip of the finger cannot blast the speakers or wake the house. Change the numbers here.
# The bar never raises the volume above "day" (or above "night" between night_from and night_to o'clock),
# and one drag raises it by at most "drag" steps: for more, lift the finger and drag again. Lowering is never limited.
# Night is decided by the phone's own clock, inside the page: no time, place or time zone is asked of anyone.
VOL_LIMITS = {"day": 50, "night": 30, "night_from": 22, "night_to": 7, "drag": 10}

# Privacy switches. Android (12 and later) has a system-wide block for the microphone and one for the camera:
# while a block is on, the system hands every app silence or a black picture, whatever permissions the app holds.
# These four fixed commands turn the two blocks on and off; nothing else about the TV is changed.
PRIV = {
    "mic/block": "cmd sensor_privacy enable 0 microphone", "mic/allow": "cmd sensor_privacy disable 0 microphone",
    "cam/block": "cmd sensor_privacy enable 0 camera", "cam/allow": "cmd sensor_privacy disable 0 camera",
}
# The TV's list of installed apps, cut down on the TV to two kinds of line: "Package [name]" and, under an app
# that holds one, "android.permission.RECORD_AUDIO: granted=true" (or CAMERA). About 2 seconds of work for the TV.
_HOLDERS = "dumpsys package packages | grep -E '^  Package \\[|android.permission.(RECORD_AUDIO|CAMERA): granted=true'"
# "Revoke all": one more fixed command. It walks that same list on the TV and takes the microphone and camera
# permission away from every app that holds it. The app names come from the TV's own list, never from the phone.
# Android closes an app when it loses a permission, and the app has to ask again the next time it wants it.
# "user-set" says that a person chose this. Without it Android gives a permission that comes with an app's role back by
# itself when another app is turned off and on: seen on every virtual TV with Google's speech app. Android 12 does not
# know that command and answers with an error: there the permission can come back, and the block above is what holds.
PRIV["apps/revoke"] = _HOLDERS + (" | while read a b c; do case $a in Package) p=${b#[}; p=${p%]};; "
                                  "*) pm revoke $p ${a%:}; pm set-permission-flags $p ${a%:} user-set;; esac; done")
# One read-only question for the Privacy panel, answered in four parts separated by the @ marks:
# the state of the two blocks, how many cameras the TV sees, its audio inputs, and which apps hold the permissions.
PRIV_ASK = ("dumpsys sensor_privacy; echo @cam; dumpsys media.camera | grep 'Number of camera devices'; "
            "echo @in; dumpsys media.audio_policy | grep -E '^  [0-9]+\\. Port ID.*AUDIO_DEVICE_IN_|^  - (tag name|type: AUDIO_DEVICE_IN_)'; "
            "echo @apps; " + _HOLDERS + "; echo @shared; dumpsys package shared-users "
            "| grep -E '^  SharedUser \\[|android.permission.(RECORD_AUDIO|CAMERA): granted=true'")
# System parts that share one identity: Android lists their permissions apart from the apps', and Revoke does not touch them.
SHARED = {"android.uid.system": "Android itself", "android.uid.systemui": "Android's screen (System UI)", "com.google.uid.shared": "Google Play services",
          "android.uid.shell": "network debugging (adb)"}

# Security panel. A read-only look at the settings that decide who can watch, listen or get in, plus two switches.
CAST = "com.google.android.apps.mediashell"  # Google's Cast receiver ("Chromecast built-in"): lets any device on the Wi-Fi send video to the TV
SEC = {
    # Off: the receiver is disabled for the TV's user and its network ports close. Nothing is uninstalled.
    "cast/off": "pm disable-user --user 0 " + CAST,
    # On again: enable it and start its service (measured: without the start it only comes back after a TV restart).
    "cast/on": "pm enable " + CAST + "; am startservice -n " + CAST + "/.MediaShellCastReceiverService",
    # The setting limit_ad_tracking. Only Amazon documents it, for Fire TV; Google Play services keeps the choice of a TV with
    # Google in its own menu (Settings, Privacy, Ads), out of adb's reach. So on such a TV this may change nothing.
    "ads/limit": "settings put secure limit_ad_tracking 1", "ads/free": "settings delete secure limit_ad_tracking",
}
# Key expiry: Android forgets "always allow" adb keys after this many ms of the first disconnect (factory 7 days), and the remote
# is then "unauthorized" until someone presses OK on the TV itself. 0 = accepted keys never expire. This can only be set
# while the key is still accepted, so the choice is saved in keys.txt and applied again each time the remote starts.
KEY_EXPIRY = "adb_allowed_connection_time"
KEYS_FILE = os.path.join(_dir, "keys.txt")
def saved_keys():
    """The key-expiry choice saved in keys.txt ("never" or "week"), or "" if none has been made."""
    try:
        with open(KEYS_FILE, encoding="utf-8") as f:
            saved = f.read().strip()
    except OSError:
        return ""
    return saved if "keys/" + saved in SEC else ""


SEC["keys/never"] = "settings put global " + KEY_EXPIRY + " 0"
SEC["keys/week"] = "settings put global " + KEY_EXPIRY + " 604800000"
# Unused services: system parts a TV does not need, each marked "Recommended" for removal in the Universal Android Debloater NG
# list (GPL-3.0). Off = disabled for the TV's user, nothing is uninstalled; one press brings them all back. A package the
# TV does not have is skipped by Android with an error that nobody sees.
UNUSED = (
    "com.android.adservices.api",                    # Privacy Sandbox advertising
    "com.android.ondevicepersonalization.services",  # Privacy Sandbox: personalisation on the device
    "com.android.federatedcompute.services",         # Privacy Sandbox: learning from usage data
    "com.android.nearby.halfsheet",                  # "device nearby" pop-ups
    "com.google.android.tv.remote.service",          # Android TV remote service: phone apps as remote, ports 6466/6467
    # The first four again, as Google builds them: the names on a TV with Google (seen on Google's TV systems, Android 13, 14 and 16).
    "com.google.android.adservices.api", "com.google.android.ondevicepersonalization.services",
    "com.google.android.federatedcompute", "com.google.android.nearby.halfsheet",
)
# Once in the list as the shop demo of Philips TVs, never turned off since 3.1.1: on the tested TV it is a system app that
# handles the Input key message (TV_INPUT_BUTTON) and holds the TV input permissions. On still turns it back on, for a
# TV where an older version turned it off.
FORMER_UNUSED = ("fusion.android.tv.demo",)
# Watched only, never changed by the remote: TP Vision usage statistics and Google partner pings, turned off on the tested
# TV by the owner with the home screen app. If the TV turns one on again (at a restart, like fusion.android.tv.demo), the
# owner is told (owner panel, tv-changes.log, alerts.txt) and decides; found on the TV they are left as they are.
WATCHED = ("org.droidtv.candeebug", "org.droidtv.gel", "com.google.android.partnersetup", "android.autoinstalls.config.tpv.device")
SEC["unused/off"] = "for p in " + " ".join(UNUSED) + "; do pm disable-user --user 0 $p; done"
SEC["unused/on"] = "for p in " + " ".join(UNUSED + FORMER_UNUSED) + "; do pm enable $p; done"
# Bluetooth radio. Measured on the tested TV: turned off this way it comes back on after the TV restarts by itself.
# Before Android 13 (level 33) "cmd" has no such word and does nothing, without an error: there "svc" is the way.
SEC["bt/off"], SEC["bt/on"] = ("cmd bluetooth_manager %s; [ $(getprop ro.build.version.sdk) -ge 33 ] || svc bluetooth %s" % (do, do)
                               for do in ("disable", "enable"))
# Kept choices. A TV can undo some switches by itself: the tested TV turned Bluetooth on again and re-enabled
# fusion.android.tv.demo (see FORMER_UNUSED) at a night restart, without telling anyone. The last press of the Unused
# services and Bluetooth switches is saved in choices.txt; when the remote sees that the TV restarted (its uptime went
# down) or when the remote starts, it reads the TV, writes down every kept choice the TV undid (owner panel and
# tv-changes.log next to this script: time, what changed and, for Bluetooth, why the TV says it came back, see
# BT_WHY_ASK), and sets it again. While Bluetooth is kept off it is also looked at every 5 seconds, so a TV that turns
# it on is answered within seconds (keep_linked).
CHOICES_FILE, CHANGES_FILE = os.path.join(_dir, "choices.txt"), os.path.join(_dir, "tv-changes.log")
TOLD = {}  # kept choice -> when the owner was last told the TV undid it
KEEP_ASK = "settings get global bluetooth_on; echo '#next#'; pm list packages; echo '#next#'; pm list packages -d"
# Why Bluetooth came back, read when the remote finds it on again: why the TV last started (sys.boot.reason) and the
# TV's own record of who turned the radio on (the enable log of dumpsys bluetooth_manager: Enabled or Disabled, the
# reason and the app). grep runs on the TV, so the radio's address and name, which the same dump prints, never leave it.
BT_WHY_ASK = "getprop sys.boot.reason; echo '#next#'; dumpsys bluetooth_manager | grep -E ' (Enabled|Disabled) |requested to \\['"


def bt_why(answer):
    """From the answer to BT_WHY_ASK, for example "TV start reason: reboot,ota; turned on by: android, system boot";
    "" if the TV says neither. The newest enable is the last line of the log (Android 10 to 14 and 15 wording)."""
    boot, _, log = answer.partition("#next#")
    on = []
    for line in log.splitlines():
        a = re.search(r"\bEnabled\s+(?:due to (\w+)\s+)?by ([\w.:-]+)", line)
        b = re.search(r"Package \[([\w.:-]+)\] requested to \[Enable\]\.?\s*(?:Reason is (\w+))?", line)
        if a:
            on.append((a.group(2), a.group(1) or ""))
        elif b:
            on.append((b.group(1), b.group(2) or ""))
    boot = re.sub(r"[^\w,.-]", "", boot.strip())[:40]
    parts = ["TV start reason: " + boot] if boot else []
    if on:
        reason = re.sub(r"^ENABLE_DISABLE_REASON_", "", on[-1][1]).replace("_", " ").lower()
        parts.append("turned on by: " + on[-1][0] + (", " + reason if reason else ""))
    return "; ".join(parts)


def saved_choices():
    """The kept choices, for example ["unused/off", "bt/off"]; [] if none was made."""
    try:
        with open(CHOICES_FILE, encoding="utf-8") as f:
            return [line.strip() for line in f if line.strip() in SEC]
    except OSError:
        return []


def save_choice(name):
    """Keep the last press of a switch group ("bt/off" replaces "bt/on")."""
    kept = [c for c in saved_choices() if c.split("/")[0] != name.split("/")[0]] + [name]
    with open(CHOICES_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(kept) + "\n")


def undone(choices, answer):
    """Which kept choices the TV no longer follows, read from the answer to KEEP_ASK."""
    bt, installed, off = answer.split("#next#")
    have = [pkg for pkg in UNUSED if "package:" + pkg in installed.split()]
    state = {"bt": "on" if bt.strip() == "1" else "off" if bt.strip() == "0" else "",
             "unused": "" if not have else "off" if all("package:" + pkg in off.split() for pkg in have) else "on"}
    return [c for c in choices if state.get(c.split("/")[0]) not in ("", c.split("/")[1])]


def watched_on(answer):
    """The watched packages (WATCHED) the TV has enabled, read from the answer to KEEP_ASK; [] when all are off or absent."""
    _, installed, off = answer.split("#next#")
    return [pkg for pkg in WATCHED if "package:" + pkg in installed.split() and "package:" + pkg not in off.split()]


def followed(choice):
    """Whether the TV follows a kept choice just set again, read from the TV: three looks, 3 seconds apart, since it
    needs a moment. None when it does not answer."""
    left = [choice]
    for _ in range(3):
        time.sleep(3)
        try:
            left = undone([choice], ask(KEEP_ASK, timeout=12))
        except (subprocess.TimeoutExpired, OSError, ValueError):
            left = None
        if left == []:
            return True
    return None if left is None else False


def keep_choices(why):
    """Read the TV, record and set again every kept choice it undid, and record every watched package it has on.
    `why` says what prompted the look."""
    choices = saved_choices()
    try:
        answer = ask(KEEP_ASK, timeout=12)
        lost = undone(choices, answer)
        for pkg in watched_on(answer):
            what = "watched service enabled: " + pkg
            if time.time() - TOLD.get(pkg, -1e9) >= 600:
                TOLD[pkg] = time.time()
                ev("TV changed, not by this remote: " + what, why)
            with open(CHANGES_FILE, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + what + " (" + why + "), not changed\n")
    except (subprocess.TimeoutExpired, OSError, ValueError):
        return
    for choice in lost:
        what = {"bt": "Bluetooth was on again", "unused": "an unused service was enabled again"}[choice.split("/")[0]]
        if choice.startswith("bt/"):  # ask the TV why, before setting it back
            try:
                found = bt_why(ask(BT_WHY_ASK, timeout=12))
            except (subprocess.TimeoutExpired, OSError, ValueError):
                found = ""
            what += " (" + found + ")" if found else ""
        tv(SEC[choice])
        result = {True: "set back", False: "NOT set back: the TV did not obey", None: "sent back, the TV did not answer"}[followed(choice)]
        if result != "set back":
            what += ", " + result
        if time.time() - TOLD.get(choice, -1e9) >= 600:  # the same change is told at most once in 10 minutes; the log keeps all
            TOLD[choice] = time.time()
            ev("TV changed, not by this remote: " + what, why)
        try:
            with open(CHANGES_FILE, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + what + " (" + why + ")" + (", set back" if result == "set back" else "") + "\n")
        except OSError:
            pass
# The read-only question, in seventeen parts separated by "#next#": accessibility services, apps that read notifications,
# location, voice hotword, apps allowed to install apps, apps allowed to read usage, the advertising request,
# the Cast receiver (installed? disabled?), the network ports the TV listens on with the user id that owns each,
# two lists that turn a user id into a name: the installed apps and the running programs, the disabled apps, the key expiry, Bluetooth, the version of the home screen app (Free My TV) if it is installed
# (with "suspended=true" when Android reports it suspended),
# and the VPN: the app set as "always-on VPN" and whether it blocks traffic outside the VPN, then the user id that owns
# each VPN connected now (Android's own description of its networks, where a VPN reads "Transports: WIFI|VPN" or
# "Transports: VPN"; "OwnerUid" is there from Android 11). A VPN app sees all the TV's traffic.
SEC_ASK = "; echo '#next#'; ".join((
    "settings get secure enabled_accessibility_services", "settings get secure enabled_notification_listeners",
    "settings get secure location_mode", "settings get global hotword_detection_enabled",
    "cmd appops query-op REQUEST_INSTALL_PACKAGES allow", "cmd appops query-op GET_USAGE_STATS allow",
    "settings get secure limit_ad_tracking",
    "pm list packages | grep -c " + CAST + "; pm list packages -d | grep -c " + CAST,
    "ss -ltne | grep LISTEN", "pm list packages -U", "ps -A -o UID,NAME", "pm list packages -d", "settings get global " + KEY_EXPIRY,
    "settings get global bluetooth_on", "dumpsys package " + LAUNCHER + " | grep -e versionName= -e ' suspended=true'",
    "settings get secure always_on_vpn_app; settings get secure always_on_vpn_lockdown",
    "dumpsys connectivity | grep -o 'Transports: [A-Z|]*VPN[^]]*OwnerUid: [0-9]*'"))
# Trusted apps. The owner can mark an app the check shows (the VPN app they chose, a home screen that reads notifications
# on purpose) as trusted: its line then says ok for it. Nothing changes on the TV. The names are kept in trusted.txt next
# to this script, one per line, and only a name the last check showed can be added: the phone never writes a name of its own.
TRUST_FILE = os.path.join(_dir, "trusted.txt")
PKG = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+")  # an Android package name, nothing else
FLAGGED = set()  # the apps the last check showed: the only ones the owner can trust


def trusted():
    """The package names in trusted.txt; an empty set if there is none."""
    try:
        with open(TRUST_FILE, encoding="utf-8") as f:
            return {line.strip() for line in f if PKG.fullmatch(line.strip())}
    except OSError:
        return set()


def set_trust(pkg, on):
    """Add pkg to trusted.txt (on) or take it out. At most 100 names are kept."""
    names = (trusted() | {pkg}) if on else (trusted() - {pkg})
    with open(TRUST_FILE, "w", encoding="utf-8") as f:
        f.write("".join(name + "\n" for name in sorted(names)[:100]))
# Well-known ports of an Android TV, to give the open doors a name. Any other port is shown as "unknown".
PORTS = {5555: "network debugging (adb, what this remote uses)", 8008: "Cast", 8009: "Cast", 8443: "Cast",
         6465: "Android TV remote service", 6466: "Android TV remote service", 6467: "Android TV remote service"}

# Optimize. One fixed command. Two of its steps are safe on any Android TV and need no list of apps:
#   am kill-all            ends background processes that Android itself marks as safe to end (never the app on screen)
#   pm trim-caches 999G    asks every app to drop its cache files (thumbnails, temporary downloads); apps rebuild them as needed
# Measured on the tested TV: the first step freed almost nothing (the remote already closes other apps when one is
# opened), the second freed 146 MB of storage. Caches are rewritten afterwards, so this is not something to press daily.
# A third step comes first: close the streaming apps of the APPS list that are NOT on screen. Some TVs start an app
# by themselves after a restart, or an app is opened from the TV's own menu, where this remote cannot close the others.
# The check runs on the TV: it reads which app is on screen and skips it, so what is on screen is never closed.
# If the TV does not say what is on screen, nothing is closed: the app being watched could be among them.
_CLOSE_OTHERS = ('fg=$(dumpsys activity activities | grep -m1 -e topResumedActivity -e mResumedActivity); [ -n "$fg" ] && for p in '
                 + " ".join(pkg for pkg, _ in APPS.values() if pkg != LAUNCHER)
                 + '; do case "$fg" in *"$p/"*) ;; *) am force-stop $p;; esac; done')
TUNE = {"run": _CLOSE_OTHERS + "; am kill-all; pm trim-caches 999G"}
# Clean restart: the same clean-up, then the TV restarts. Measured on the tested TV: it was back and answering after
# 68 seconds, network debugging came back by itself, and every privacy and security setting was as it had been left.
# The page takes a picture of those settings before and compares after; see "Clean restart" in the page script.
TUNE["restart"] = TUNE["run"] + "; reboot"
TUNE["off"] = "reboot -p"  # a real shutdown: Android stops. The Power key (KEYCODE_POWER) is only standby
# The read-only question for the Optimize panel: memory, storage of the data partition, seconds since the TV started,
# the Android version and the date of the last security patch the TV received. Last, the three parts of Android that
# the app store keeps updating even when the TV maker has stopped: the WebView (the web engine inside apps),
# Google Play services and the "Google Play system update" (system modules Google updates itself). Then whether
# Bluetooth is on, whether the TV has an NFC reader at all, whether Wi-Fi is on and whether "Wireless debugging" (a second,
# separate door of network debugging, which this remote does not use) is on, for the Known flaws panel.
TUNE_ASK = ("grep -E 'MemTotal|MemAvailable' /proc/meminfo; echo @disk; df /data | tail -1; echo @up; cat /proc/uptime; "
            "echo @os; getprop ro.build.version.release; getprop ro.build.version.security_patch; "
            "echo @layers; dumpsys webviewupdate | grep 'Current WebView package'; "
            "dumpsys package com.google.android.gms | grep -m1 lastUpdateTime; "
            "dumpsys package com.google.android.modulemetadata | grep -m1 versionName; "
            "echo @bt; settings get global bluetooth_on; echo @nfc; pm has-feature android.hardware.nfc; "
            "echo @net; settings get global wifi_on; settings get global adb_wifi_enabled")

# ============================================================ 3. Secrets and pairing
# Two secrets, each one the first part of an address:
#   TOKEN  opens the remote, and only on a phone that was paired before
#   ADMIN  the owner's address: the remote plus the status panel. Opening it on a phone pairs that phone.


def write_private(f, text):
    """Write a file that only this user can read (Linux and macOS; on Windows the folder's own rights apply)."""
    with os.fdopen(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as out:
        out.write(text)
    os.chmod(f, 0o600)  # a file that was already there keeps its old rights under os.open


def close_to_others(f):
    """A secret file that other users of the computer can read (made by setup before 3.0.0, or a key.pem made by openssl)
    is closed to them. On Windows the folder's own rights apply."""
    if os.stat(f).st_mode & 0o077 and os.name != "nt":
        os.chmod(f, 0o600)


def _secret(name):
    """Read a secret from its file. On the very first start the file does not exist yet: create it.
    One made readable by everyone (setup before 3.0.0) is closed to other users of the computer."""
    f = os.path.join(_dir, name)
    if not os.path.exists(f):
        write_private(f, secrets.token_urlsafe(16))
    else:
        close_to_others(f)
    return open(f).read().strip()


TOKEN = _secret("token.txt")  # kept in a file so the address stays the same and the phone can bookmark it
ADMIN = _secret("admin.txt")


def _h(value):
    """SHA-256 of a text, as 64 hex characters."""
    return hashlib.sha256(value.encode()).hexdigest()


# Pairing: the owner address, or the one-time ticket of the app link, gives the phone a random cookie
# (256 bits, it carries no data).
# The server keeps only the SHA-256 hash of each cookie in device.txt (one per line, newest 10), never the cookie.
# So a leaked TOKEN alone is useless, and a stolen device.txt cannot be turned back into a cookie.
# Each line also holds the time the phone was paired. A pairing ends after 90 days, the life of its cookie (Max-Age in
# H.reply): the server refuses an older one itself, so a cookie copied off a phone does not work for ever.
_devfile = os.path.join(_dir, "device.txt")
DEV_DAYS = 90


def load_devs():
    """device.txt as (hash, time paired) pairs, ended pairings left out. A line without a time (written before pairings
    ended) counts from now, so its phone keeps working 90 more days. A very old line held the plain cookie: it is hashed."""
    now, devs = int(time.time()), []
    for line in open(_devfile) if os.path.exists(_devfile) else ():
        parts = line.split()
        if parts:
            when = int(parts[1]) if parts[1:] and parts[1].isdigit() else now
            devs.append((parts[0] if len(parts[0]) == 64 else _h(parts[0]), when))
    return [d for d in devs if now - d[1] < DEV_DAYS * 86400]


DEVS = load_devs()


def save_devs():
    write_private(_devfile, "\n".join(f"{d} {t}" for d, t in DEVS))


if os.path.exists(_devfile):
    save_devs()  # writes back the hashed form and the times, in case load_devs converted an old file or left a line out


def new_device():
    """Pair one more phone. Returns its new cookie; only the hash is kept, with the time, for the newest 10."""
    cookie, now = secrets.token_urlsafe(32), int(time.time())
    DEVS[:] = [d for d in DEVS if now - d[1] < DEV_DAYS * 86400]  # ended pairings make room first
    DEVS.append((_h(cookie), now))
    del DEVS[:-10]  # keep the newest 10 phones
    save_devs()
    return cookie


def cookie_ok(headers):
    """True if the request carries the cookie of a phone paired less than 90 days ago.
    Every stored hash is compared, each in constant time, so the answer time tells an attacker nothing."""
    ok, oldest = False, time.time() - DEV_DAYS * 86400
    for part in headers.get("Cookie", "").split(";"):
        part = part.strip()
        if part.startswith("dev="):
            sent = _h(part[4:])
            for known, when in DEVS:
                ok |= hmac.compare_digest(sent, known) and when > oldest
    return ok


FAILS = {}  # client address -> (wrong secrets in a row, time the count or the lockout ends)
FAILS_LOCK = threading.Lock()  # every request has its own thread: 40 guesses at once must still count as 40

# The phone apps (android/ and ios/) are paired by one link on the owner page. It carries what the app needs to
# find this server and to recognise it: the address, a pairing ticket, the secret of the plain remote and the
# fingerprint of the certificate. The owner secret is never in the link: a phone may keep a tapped link in its own
# records, so what the link holds must be worth nothing a moment later.
# The release this copy came from: make_package.py writes version.txt into the download. A copy taken straight from
# the repository has no such file and shows no version. Anything that does not look like a version is ignored.
try:
    VERSION = open(os.path.join(_dir, "version.txt"), encoding="utf-8").read().strip()
except OSError:
    VERSION = ""
if not re.fullmatch(r"[0-9A-Za-z.-]{1,24}", VERSION):
    VERSION = ""
# Two kinds of release: "beta" (a pre-release, the number ends in -beta) and "stable" (the latest one, three numbers).
CHANNEL = "" if not VERSION else "beta" if "-beta" in VERSION else "stable"
PIN = ""  # set once at start from cert.pem; while it is empty the owner page shows no link


def cert_pin(pem):
    """SHA-256 of the first certificate of a PEM text, as 64 hex characters: what the apps compare on every connection."""
    first = re.search(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----", pem, re.S).group(0)
    return hashlib.sha256(ssl.PEM_cert_to_DER_cert(first)).hexdigest()


TICKETS = {}  # client address -> (pairing ticket, time it ends): memory only, gone at the next start
TICKET_LOCK = threading.Lock()  # every request has its own thread: a ticket is made, and taken, under this lock


def new_ticket(ip):
    """A fresh pairing ticket for the address the owner page is sent to: good for one pairing, from that address,
    within 10 minutes. It replaces the ticket that address had before."""
    now = time.time()
    ticket = secrets.token_urlsafe(16)
    with TICKET_LOCK:
        for old, (_, end) in list(TICKETS.items()):
            if end <= now:
                del TICKETS[old]
        TICKETS[ip] = (ticket, now + 600)
    return ticket


def take_ticket(ip, ticket, end):
    """Use a ticket up. True once, and only while it is still the one this address holds: a new owner page
    sent in the same instant keeps its own, new ticket."""
    with TICKET_LOCK:
        if TICKETS.get(ip) != (ticket, end):
            return False
        del TICKETS[ip]
        return True


# Pairing by QR code (python setup.py --pair). pair.txt holds only the SHA-256 of a one-time code and the time it ends.
# The code is taken once, from any home-network address, as a GET of the bare address, and erased at once; it leads to
# the owner page, which pairs the phone. A used or expired code is erased too, so a photo of the QR code opens nothing.
_pairfile = os.path.join(_dir, "pair.txt")


def take_pair_code(secret):
    """True once for the code of pair.txt, within its time. Under the ticket lock: two phones scanning at once get one yes."""
    with TICKET_LOCK:
        if not os.path.exists(_pairfile):
            return False
        try:
            digest, end = open(_pairfile).read().split()
            end = float(end)
        except ValueError:
            return False  # empty (already used) or not ours
        good = hmac.compare_digest(_h(secret), digest) and time.time() < end
        if good or time.time() >= end:
            open(_pairfile, "w").close()  # erased: it can never be taken twice
        return good


def app_link(address, ticket, android=False):
    """The pairing link for the apps. `address` is the (address, port) this server listens on, never what a visitor sent.
    On Android the link also names the app's package (intent://), so only that app can receive it, never another app that
    claims the same scheme; where the app is not installed, the browser opens the plain remote instead."""
    if not PIN:
        return ""
    where = f"{address[0]}:{address[1]}/{ticket}?t={TOKEN}&pin={PIN}"
    if android:
        back = quote(f"https://{address[0]}:{address[1]}/{TOKEN}", safe="")
        return f"intent://{where}#Intent;scheme=sga95-tvremote;package=io.github.sga95.tvremote;S.browser_fallback_url={back};end"
    return "sga95-tvremote://" + where

# ============================================================ 4. Talking to the TV
# Health counters for the owner panel: memory only, never written to disk, no history of keys.
ST = {"start": time.time(), "taps": 0, "dropped": 0, "restarts": 0, "ms_sum": 0.0, "ms_max": 0.0, "bad": 0, "locks": 0, "last_bad": "",
      "paired": 0, "last_pair": "", "alert": False}
_sh, _lock = None, threading.Lock()  # the one long-lived `adb shell`, and a lock so two taps never write into it at once


def adb(*args, timeout=4):
    """Run adb once and return what it printed. The arguments are a list: no shell on this computer is involved.
    During a security stop only the link's own end is asked for (see stopped)."""
    if stopped() and args[0] != "disconnect":
        return ""
    return subprocess.run([ADB, *args], capture_output=True, encoding="utf-8", errors="replace",  # TV names can hold any letter
                          timeout=timeout, creationflags=NOWIN).stdout


# The security stop: with a 0-day or a critical flaw open, the remote stops until it is closed (docs/security.md). It is on
# while a file named stop.txt lies next to this script: on a Raspberry Pi the Telegram bot's /stop and /reopen write it and
# take it away, elsewhere its owner does. The page is then the service page, and nothing is sent to the TV.
STOP_FILE = os.path.join(_dir, "stop.txt")
STOP_PAGE = b"""<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<meta http-equiv=refresh content=20><title>Stopped for security</title><style>
html,body{height:100%;margin:0}body{background:#0b0d10;color:#e8eaed;font:16px/1.55 system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;
display:flex;align-items:center;justify-content:center}main{max-width:460px;padding:32px 22px}h1{font-size:25px;line-height:1.2;margin:0 0 12px}
p{margin:0 0 12px;color:#b6bcc6}b{color:#f5a524;font-weight:600}code{color:#e8eaed}</style></head><body><main><p><b>SGA SecRemote</b></p>
<h1>Stopped for security</h1><p>A serious flaw is open in something this remote uses. Until it is closed the remote stays off: a choice, not a failure.
Nothing is sent to the TV. Use the TV's own remote.</p><p>To open it again, once the fix is installed: <code>/reopen</code> to the Telegram bot, or
delete <code>stop.txt</code> next to the remote on its computer. This page looks again by itself.</p></main></body></html>"""


def stopped():
    """True while the security stop is on. Asked at every request and before every line sent to the TV."""
    return os.path.lexists(STOP_FILE)


def let_go():
    """Close what is already open towards the TV, so that nothing started before the stop can still carry a command."""
    global _sh, _lg
    with _lock:
        if _sh:
            _sh.kill()
        if _lg:
            _lg.close()
        _sh = _lg = None
    if not WEBOS:
        try:
            adb("disconnect", TV, timeout=8)
        except (OSError, subprocess.TimeoutExpired):
            pass


def link_state():
    """How adb sees the TV right now: "device" (working), "unauthorized" (the TV has not accepted this computer's key),
    "offline" (answers but is not usable) or "none" (not connected at all). An LG TV: "device" while its port answers,
    "nokey" when the TV gave this computer no key for the buttons yet."""
    if WEBOS:
        if webos.saved()[2] not in ("keys", "signedkeys", "full", "signedfull"):
            return "nokey"
        host, _, port = TV.rpartition(":")
        return "device" if webos.port_state(host, int(port), 1) == "open" else "none"
    try:
        for row in adb("devices", timeout=5).splitlines():
            name, _, state = row.partition("\t")
            if name == TV:
                return state.strip() or "none"
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "none"


def reconnect():
    """Open the link to the TV again (adb connect, never kill-server) and drop the open shell so the next tap starts a fresh one."""
    global _sh
    if WEBOS:
        return lg(())  # no key press: it only opens the link again if it is closed
    try:
        adb("connect", TV, timeout=8)
    except (OSError, subprocess.TimeoutExpired):
        pass
    with _lock:
        _sh = None


def moved_tv(listing, ident=None):
    """Where the TV may be now, from the JSON of precheck.py --tvs: the device with the same Cast identity, as address:5555.
    "" when it is not there, when there is no saved identity, for anything that is not a home-network address, and when
    more than one address claims the identity: the identity is announced openly, so any device can copy it."""
    ident = TV_ID if ident is None else ident
    found = set()
    try:
        for t in json.loads(listing) if ident else []:
            if isinstance(t, dict) and t.get("id") == ident and ipaddress.ip_address(t.get("address", "")).is_private:
                found.add(t["address"] + ":5555")
    except ValueError:
        return ""
    return found.pop() if len(found) == 1 else ""


def find_tv_again():
    """The router gave the TV a new address (DHCP): look for it by its identity, never by trying devices one by one,
    so no other device ever gets an "Allow debugging?" question. precheck.py only looks; nothing leaves the home network."""
    try:
        listing = subprocess.run([sys.executable, os.path.join(_dir, "precheck.py"), "--tvs"], capture_output=True,
                                 text=True, errors="replace", timeout=60, creationflags=NOWIN).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return moved_tv(listing)


MOVED = ""  # an address where the TV may be now: offered on the owner page, used only when the owner taps it


def move_tv(new):
    """Use the TV at its new address from now on, and remember it in tv.txt for the next start.
    Only the owner page calls it: the remote never moves to another device by itself."""
    global TV, _sh, MOVED
    with _lock:
        TV, _sh, MOVED = new, None, ""
    with open(os.path.join(_dir, "tv.txt"), "w") as f:
        f.write(new)
    ev("the owner moved the remote to the TV's new address", new.split(":")[0])
    reconnect()


def begin(why):
    """The first words to the TV when the remote starts, or opens again after a security stop: the link, then the kept
    choices. Returns what adb said."""
    said = ""
    try:
        said = adb("connect", TV, timeout=10).strip()
    except (OSError, subprocess.TimeoutExpired):
        pass  # not fatal: tv() connects again on the first tap
    if saved_keys():  # put the saved key-expiry choice back (a TV update or reset can restore the factory 7 days)
        tv(SEC["keys/" + saved_keys()])
    keep_choices(why)
    return said


def keep_linked():
    """Every 5 seconds: a TV that is missing or offline gets one adb connect. An unauthorized TV is left alone, since
    connecting again only raises another prompt on the TV; that one needs a person with the TV's own remote.
    A TV missing for about 90 seconds may have a new address from the router: it is looked for by its identity
    (then every 10 minutes while it stays missing), when setup.py saved one. What is found is only offered on the
    owner page: the identity is announced openly, so another device could copy it while the TV is off.
    A TV that answers is asked how long it has been on and, while Bluetooth is kept off, whether it is on: after a
    restart the kept choices are checked (see keep_choices), and Bluetooth found on is set off again within seconds,
    at most once a minute, so a TV that keeps turning it on cannot keep the remote busy."""
    global MOVED
    held = False
    last_up, missing, bt_look = None, 0, 0.0
    while True:
        time.sleep(5)
        if stopped():  # the security stop: the links are closed once and the TV is left alone
            if not held:
                held = True
                let_go()
                ev("stopped for security: nothing is sent to the TV", "stop.txt")
            continue
        if held:
            held = False
            ev("open again after the security stop", "stop.txt")
            begin("after the security stop")
        state = link_state()
        missing = missing + 1 if state in ("none", "offline") else 0
        if not missing:
            MOVED = ""  # the TV answers where it was: nothing to offer
        if TV_ID and missing >= 18 and (missing - 18) % 120 == 0:  # after 90 s, then every 10 minutes
            new = find_tv_again()
            if new != MOVED:
                MOVED = new if new != TV else ""
                if MOVED:
                    ev("the TV may have a new address: the owner page asks", MOVED.split(":")[0])
        if state in ("none", "offline"):
            reconnect()
        elif state == "device":
            bt_kept = "bt/off" in saved_choices()
            try:  # seconds since the TV started; a smaller number than last time means it restarted
                lines = adb("-s", TV, "shell", "cat /proc/uptime" + ("; settings get global bluetooth_on" if bt_kept else ""),
                            timeout=5).splitlines()
                up = float(lines[0].split()[0])
            except (subprocess.TimeoutExpired, OSError, ValueError, IndexError):
                continue
            if last_up is not None and up < last_up:
                bt_look = time.time()
                keep_choices("after a TV restart")
            elif bt_kept and len(lines) > 1 and lines[1].strip() == "1" and time.time() - bt_look >= 60:
                bt_look = time.time()
                keep_choices(f"{int(up // 60)} min after the TV started")
            last_up = up


def ask(question, timeout=4):
    """One read-only question to the TV, answered as text.
    No answer at all means the link to the TV is gone (it restarted, or the Wi-Fi dropped): connect again and ask once more."""
    answer = adb("-s", TV, "shell", question, timeout=timeout)
    if not answer.strip():
        adb("connect", TV, timeout=8)
        answer = adb("-s", TV, "shell", question, timeout=timeout)
    return answer


def tv(cmd, tap=False):
    """Send one command line to the TV. `cmd` always comes from the tables of section 2.
    Speed: starting adb for every tap takes too long, so one `adb shell` stays open and each tap is
    just one line written into it. If that shell died (TV restarted, Wi-Fi dropped) it is reopened once.
    A tap from the page (tap=True) is sent at once or not at all: while the TV cannot be reached, taps are dropped
    instead of piling up and arriving late, since a late Power is a nasty surprise. A shell that stops reading
    is ended after 2 seconds, so one stalled link can never hold the remote for good.
    Returns True when the line was handed to adb, False when it was dropped. What the TV did with it is not known here."""
    global _sh
    if stopped():
        ST["dropped"] += 1
        return False
    t0, sent = time.perf_counter(), False
    if not _lock.acquire(timeout=1 if tap else -1):  # another tap is still reaching the TV
        ST["dropped"] += 1
        return False
    try:
        for _ in range(2):  # first try, plus one retry after reopening the shell
            try:
                if _sh is None or _sh.poll() is not None:  # no shell yet, or it has ended
                    ST["restarts"] += _sh is not None
                    adb("connect", TV, timeout=8)
                    if tap and time.perf_counter() - t0 > 3:
                        break  # the TV took too long to answer: this tap would arrive late, so it is dropped
                    _sh = subprocess.Popen([ADB, "-s", TV, "shell"], stdin=subprocess.PIPE,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NOWIN)
                stall = threading.Timer(2, _sh.kill)  # a full pipe would block this write for ever
                stall.start()
                try:
                    _sh.stdin.write((cmd + "\n").encode())
                    _sh.stdin.flush()
                finally:
                    stall.cancel()
                sent = True
                break
            except (OSError, subprocess.TimeoutExpired):
                _sh = None
        if sent:
            ms = (time.perf_counter() - t0) * 1000
            ST["taps"] += 1
            ST["ms_sum"] += ms
            ST["ms_max"] = max(ST["ms_max"], ms)
        else:
            ST["dropped"] += 1
        return sent
    finally:
        _lock.release()


_lg = None  # the open link to an LG TV (webos.Keys); guarded by _lock, as the adb shell is


def lg(names, tap=False):
    """Press these keys on the LG TV, one after the other. `names` always comes from LG_KEYS.
    The link is opened with the saved key only: the TV is never made to show its question from here, that is done once
    with webos.py, by a person in front of the TV. Like tv(): a tap is sent at once or dropped, never kept for later.
    Returns True when every press was handed to the TV's socket."""
    global _lg
    t0 = time.perf_counter()
    if not _lock.acquire(timeout=1 if tap else -1):
        ST["dropped"] += 1
        return False
    try:
        lg_open()
        for n, name in enumerate(names):
            if n:
                time.sleep(0.03)  # the same key several times (volume, jump): a breath between presses
            _lg.send(name)
        lg_moved()
    except (OSError, ValueError) as e:
        if _lg:
            _lg.close()
        _lg = None
        ST["dropped"] += 1
        ev("LG TV link: " + webos.clean(e, 80), "")
        return False
    finally:
        _lock.release()
    if names:
        ms = (time.perf_counter() - t0) * 1000
        ST["taps"] += 1
        ST["ms_sum"] += ms
        ST["ms_max"] = max(ST["ms_max"], ms)
    return True


def lg_open():
    """The link to the LG TV, opened with the saved key if it is closed. During a security stop: refused, and whoever
    asked closes the link that was still open."""
    global _lg
    if stopped():
        raise OSError("stopped for security")
    if _lg is None:
        ST["restarts"] += 1
        _lg = webos.Keys(TV.rpartition(":")[0], prompt=False)
    return _lg


def lg_moved():
    """After the link was used: if the TV had moved, webos followed it (same certificate only) while opening the
    link, and the new address is the one this program uses from then on."""
    global TV
    if _lg.host != TV.rpartition(":")[0]:
        ev("the LG TV has a new address: same certificate, followed", _lg.host)
        TV = _lg.host + ":" + TV.rpartition(":")[2]


def lg_presses(kind, name):
    """The key presses one request of the page means on an LG TV; () when the LG way in cannot do it."""
    if kind == "key" and name in LG_KEYS:
        return (LG_KEYS[name],)
    if kind == "vol" and name in VSTEP:
        way, _, presses = name.partition("/")
        return (LG_KEYS["Vol+" if way == "up" else "Vol-"],) * int(presses)
    if kind == "jump" and name in JUMPS:
        return (LG_KEYS[name],) * JUMP
    return ()


def lg_call(what, payload=None, tap=False):
    """One of webos.CALLS on the LG TV, and its answer; None when the TV refused it or cannot be reached."""
    global _lg
    if not _lock.acquire(timeout=1 if tap else 5):
        return None
    try:
        lg_open()
        try:
            return _lg.call(what, payload)
        finally:
            if _lg:
                lg_moved()
    except (OSError, ValueError) as e:
        if not str(e).startswith("the TV said"):  # not a refusal: the link is gone
            if _lg:
                _lg.close()
            _lg = None
        return None
    finally:
        _lock.release()


def lg_note(text):
    """A short note on the LG TV's own screen, sent aside so nobody waits for it. Whoever watches the TV sees that the
    remote started and, above all, that a phone was paired: a pairing the owner did not make does not pass unseen."""
    threading.Thread(target=lg_call, args=("note", {"message": text}), daemon=True).start()


def lg_full():
    """Whether the saved key is the wider one: apps, volume level and text, not only keys."""
    return webos.saved()[2] in ("full", "signedfull")


def lg_vol():
    """vol_get() for an LG TV: {"v": 12, "max": 100}, or {} when the TV does not give the level to this key."""
    body = (lg_call("volume") if lg_full() else None) or {}
    status = body["volumeStatus"] if isinstance(body.get("volumeStatus"), dict) else body  # newer webOS nests it
    v, top = status.get("volume"), status.get("maxVolume", 100)
    return {"v": v, "max": top} if type(v) is int and type(top) is int and 0 <= v <= top else {}


def lg_do(kind, name):
    """What one request of the page does on an LG TV: True done, False not sent, None not possible on an LG."""
    if kind == "key" and name == "Enter" and lg_full():
        return lg_call("enter", tap=True) is not None  # the Search key of the keyboard panel
    presses = lg_presses(kind, name)
    if presses:
        return lg(presses, tap=True)
    call = None
    if not lg_full():
        return None
    if kind == "app" and LG_APPS.get(name) in LG_SEEN:
        call = ("launch", {"id": LG_APPS[name]})
    elif kind == "type" and TYPE_OK.fullmatch(name):
        call = ("text", {"text": name, "replace": 0})
    elif kind == "del" and name in DELS:
        call = ("delete", {"count": int(name)})
    return lg_call(*call, tap=True) is not None if call else None


def lg_facts():
    """What the LG TV said about itself when the link was opened (opened now if it is closed); {} without a link."""
    if _lg is None:
        lg(())
    link = _lg
    return dict(link.facts) if link else {}


def lg_profile():
    """profile() for an LG TV: what it is, and nothing that needs adb. {} while the link is closed."""
    f = lg_facts()
    if not f:
        return {}
    full = lg_full()
    listed = (lg_call("apps") or {}).get("launchPoints") if full else None
    seen = {p["id"] for p in listed if isinstance(p, dict)
            and isinstance(p.get("id"), str) and LG_ID.fullmatch(p["id"])} if isinstance(listed, list) else set()
    LG_SEEN.clear()
    LG_SEEN.update(seen)
    return {"brand": "LG", "model": f.get("modelName") or f.get("model_name") or f.get("product_name") or "TV", "android": "",
            "webos": f.get("deviceOSReleaseVersion", ""), "sdk": 0, "sound": False, "preset": "", "blocks": False,
            "apps": [name for name, app in LG_APPS.items() if app in seen],
            "can": {"apps": bool(seen), "vol": bool(lg_vol()), "kb": full}}


def lg_health():
    """What the Known flaws panel shows for an LG TV: what the TV says about itself, how this remote is let in, and the
    known flaws of the service it uses, compared with the version the TV states. Nothing is tried on the TV."""
    f = lg_facts()
    if not f:
        return {}
    release = f.get("deviceOSReleaseVersion", "")
    firmware = ".".join(x for x in (f.get("major_ver", ""), f.get("minor_ver", "")) if x)
    asked = {"keys": "the note on the screen and the keys of a remote, asked without LG's signed request",
             "full": "keys, the list of apps and opening one, the volume level, typing text; asked without LG's signed request",
             "signedkeys": "LG's standard signed request: keys, and also power, apps, text and settings",
             "signedfull": "LG's standard signed request: keys, apps, volume, text, and also power and settings"}.get(webos.saved()[2], "unknown")
    facts = ["TV: LG " + (f.get("modelName") or f.get("model_name") or f.get("product_name") or "(model not stated)"),
             "System: webOS " + (release or "(not stated)") + (", firmware " + firmware if firmware else ""),
             "Link: port %s, %s" % (f.get("port"), "encrypted (TLS), the TV's certificate remembered" if f.get("tls")
                                    else "NOT encrypted: the key crosses the home network in clear"),
             "This remote's key lets it: " + asked]
    return {"lg": True, "facts": facts, "flaws": webos.flaws(release),
            "warn": "This remote needs LG Connect Apps on (TV: Settings, Network). While it is on, every device on the home "
                    "network can try the same door, and the flaws below are in that door.",
            "note": "Compared with the version the TV states, nothing is tried on it. NOT TRIED means the finders did not "
                    "test that webOS generation: unknown, not safe. List: Bitdefender Labs 2024, SSD advisory 2026-10-12."}


def vol_get():
    """The TV's volume now and its top value, as {"v": 28, "max": 100}; {} if it cannot be read.
    The long-lived shell throws its output away, so this one question uses a separate adb call."""
    try:
        found = re.search(r"volume is (\d+) in range \[\d+\.\.(\d+)\]", ask(VOL_GET))
        return {"v": int(found[1]), "max": int(found[2])}
    except (subprocess.TimeoutExpired, OSError, TypeError):  # TypeError: the line was not in the answer
        return {}


def profile():
    """What this TV is and what it can do, read from the TV; {} if it does not answer.
    Example: {"brand": "Philips", "model": "UHD Android TV", "android": "14", "sdk": 34,
              "apps": ["Netflix", "YouTube"], "sound": True, "preset": "Night", "blocks": True}
    apps   the buttons of the APPS list whose app is really installed on this TV
    sound  True if the TV has the four settings the sound presets write
    preset the sound preset whose four values the TV has right now, or "" when none matches (set by hand on the TV)
    blocks True if this Android has the system-wide microphone and camera blocks (Android 12, level 31, and later)"""
    try:
        brand, model, android, sdk, packages, settings = (part.strip() for part in ask(TV_ASK, timeout=10).split("#next#"))
    except (subprocess.TimeoutExpired, OSError, ValueError):  # ValueError: the answer did not have its six parts
        return {}

    def name(text):  # a maker or model name as plain letters, digits and a few signs, at most 40 characters
        return re.sub(r"[^\w .()+-]", "", text)[:40]

    installed = set(re.findall(r"package:(\S+)", packages))
    values = dict(re.findall(r"^(\w+)=(\S*)", settings, re.M))
    existing = set(values)
    now = tuple(values.get(key, "") for key in SOUND_KEYS)
    preset = next((name for name, want in SND_VALUES.items() if now == tuple(str(v) for v in want)), "")
    level = int(sdk) if sdk.isdecimal() else 0
    return {"brand": name(brand), "model": name(model), "android": name(android), "sdk": level,
            "apps": [button for button, (pkg, _) in APPS.items() if pkg in installed],
            "sound": set(SOUND_KEYS) <= existing, "preset": preset, "blocks": level >= 31}


def privacy():
    """What the Privacy panel shows, read from the TV each time, never assumed and never stored; {} if the TV does not answer.
    Example: {"mic_blocked": False, "cam_blocked": False, "cameras": 0, "mics": ["Built-In Mic"],
              "mic_apps": ["Netflix", "com.example.app"], "cam_apps": [], "mic_system": ["Android itself"], "cam_system": []}"""
    try:
        state, cameras, inputs, holders, shared = re.split(r"@cam|@in|@apps|@shared", ask(PRIV_ASK, timeout=12))
    except (subprocess.TimeoutExpired, OSError, ValueError):  # ValueError: the answer did not have its five parts
        return {}
    # In the system's report sensor 1 is the microphone and 2 the camera; state 1 means the block is on.
    # Android 12 writes it another way: "sensor=1 is_enabled=true".
    block = dict(re.findall(r"sensor=(\d)\s+toggles=\{\s+toggle_type=\d+\s+state_type=(\d)", state)
                 + [(sensor, "1") for sensor in re.findall(r"sensor=(\d)\s+is_enabled=true", state)])
    count = re.search(r"devices: (\d+)", cameras)
    # Audio inputs that can be a microphone (built in, USB, Bluetooth, headset). HDMI, tuner and line inputs are left out.
    # Android 12 uses two lines for each: its name, then its type (only the types of inputs are asked for).
    mics = [name for name, kind in re.findall(r'"([^"]+)"; \{AUDIO_DEVICE_IN_(\w+)', inputs)
            + re.findall(r"tag name: ([^\n]+)\n\s*- type: AUDIO_DEVICE_IN_(\w+)", inputs) if re.search("MIC|USB|BLUETOOTH|HEADSET", kind)]
    # Walk the app list: remember the app each "Package [name]" line names, and file it under every permission line that follows.
    label = {pkg: name for name, (pkg, _) in APPS.items()}  # show "Netflix" rather than its package name
    holding, app = {"RECORD_AUDIO": [], "CAMERA": []}, ""
    for line in holders.splitlines():
        named = re.match(r"\s*Package \[([\w.]+)\]", line)
        granted = re.search(r"android\.permission\.(RECORD_AUDIO|CAMERA): granted=true", line)
        if named:
            app = label.get(named[1], named[1])
        elif granted and app not in holding[granted[1]]:
            holding[granted[1]].append(app)
    system = {"RECORD_AUDIO": [], "CAMERA": []}
    for name, lines in re.findall(r"SharedUser \[([\w.]+)\][^\n]*\n((?:(?!  SharedUser)[^\n]*\n?)*)", shared):
        for what in system:
            if what + ": granted=true" in lines:
                system[what].append(SHARED.get(name, name))
    return {"mic_blocked": block.get("1") == "1", "cam_blocked": block.get("2") == "1",
            "cameras": int(count[1]) if count else None, "mics": mics,
            "mic_apps": holding["RECORD_AUDIO"], "cam_apps": holding["CAMERA"],
            "mic_system": system["RECORD_AUDIO"], "cam_system": system["CAMERA"]}


# Song finder, off until the owner switches it on. "What's playing?" asks the TV, read-only, what its media apps say they
# play: Android keeps a media session per app with the title, artist and album the app gives it. Nothing is heard: no
# microphone, no recording. grep runs on the TV, so only three kinds of line leave it: the app, its play state and the
# text of what it plays; "#end#" tells an answer with nothing playing from no answer. Shown on the page, then forgotten.
SONG_FILE = os.path.join(_dir, "songfinder.txt")  # "on" while the owner keeps the song finder on
SONG_ASK = "dumpsys media_session | grep -E '^ *(package=|state=|metadata: )'; echo '#end#'"


def song_on():
    try:
        with open(SONG_FILE, encoding="utf-8") as f:
            return f.read().strip() == "on"
    except OSError:
        return False


def now_playing(answer):
    """From the answer to SONG_ASK, the session that plays, else the first that says what it holds, for example
    {"title": "Song, Artist, Album", "app": "Spotify", "playing": True}; {"title": ""} when no app says anything.
    The text is the app's own: unprintable characters are dropped and it is cut at 200 characters."""
    label = {pkg: name for name, (pkg, _) in APPS.items()}
    found, app, state = [], "", ""
    for line in answer.splitlines():
        line = line.strip()
        if line.startswith("package="):
            app, state = line[8:] if PKG.fullmatch(line[8:]) else "", ""
        elif line.startswith("state="):
            playing = re.match(r"state=PlaybackState \{state=(\w+)", line)  # "PLAYING" from Android 14, "3" before
            state = playing[1] if playing else ""
        elif line.startswith("metadata: ") and "description=" in line:
            text = line.split("description=", 1)[1]
            text = ", ".join(part for part in text.split(", ") if part not in ("null", ""))  # empty fields print as null
            text = "".join(c for c in text if c.isprintable())[:200].strip()
            if text:
                found.append({"title": text, "app": label.get(app, app), "playing": state in ("PLAYING", "3")})
    return next((s for s in found if s["playing"]), found[0] if found else {"title": ""})


def song():
    """What the Song panel shows: {"off": True} while the song finder is off (the TV is not asked), {} if the TV
    does not answer, else now_playing()."""
    if not song_on():
        return {"off": True}
    try:
        answer = ask(SONG_ASK, timeout=8)
    except (subprocess.TimeoutExpired, OSError):
        return {}
    return now_playing(answer) if "#end#" in answer else {}


def security():
    """What the Security panel shows, read from the TV each time; {} if the TV does not answer.
    Lists hold package names. "cast" is "on", "off" or "none" (no Cast receiver on this TV).
    "ports" is [[8008, "Cast", "com.google.android.apps.mediashell"], ...]: port, what it is known as, who holds it open."""
    try:
        (access, listeners, location, hotword, installers, usage, ads, cast, ports,
         apps, programs, off, expiry, bt, home, vpn_set, vpn_now) = ask(SEC_ASK, timeout=12).split("#next#")
        installed, disabled = (int(n) for n in cast.split())
        if saved_keys() and expiry.strip() != ("0" if saved_keys() == "never" else "604800000"):
            tv(SEC["keys/" + saved_keys()])  # a TV update or reset put the factory value back: set the saved choice again
            time.sleep(0.5)
            expiry = ask("settings get global " + KEY_EXPIRY)  # and read it back, so the panel shows what the TV now says
    except (subprocess.TimeoutExpired, OSError, ValueError):  # ValueError: the answer did not have its seventeen parts
        return {}

    def services(text):  # "pkg/class:pkg2/class" or "null" -> ["pkg", "pkg2"]
        return sorted({item.split("/")[0] for item in text.strip().split(":") if "/" in item})

    def packages(text):  # one package per line; other lines ("No operations.") have a space in them
        return [line.strip() for line in text.splitlines() if "." in line and " " not in line.strip()]

    # Who owns a user id: an installed app if there is one (shown by its button name when it has one),
    # otherwise the running program with that id (system services are programs, not apps).
    label = {pkg: name for name, (pkg, _) in APPS.items()}
    owner = {uid: name for uid, name in re.findall(r"^\s*(\d+)\s+(\S+)\s*$", programs, re.M)}
    owner.update({uid: label.get(pkg, pkg) for pkg, uid in re.findall(r"package:(\S+) uid:(\d+)", apps)})
    # Listening sockets, without the ones only the TV itself can reach (loopback addresses).
    # A line without "uid:" belongs to the system itself (user id 0).
    have = [pkg for pkg in UNUSED if "package:" + pkg + " " in apps + " "]
    unused = "none" if not have else "off" if all("package:" + pkg in off.split() for pkg in have) else "on"
    # Free My TV: its version, and whether the TV has turned it off. The version can be read from an app that is off, so
    # the line said ok even then. Google Play Protect can turn off an app it rates as harmful (Free My TV issue #611):
    # how it does is not documented, so both ways are read, disabled (the list of disabled apps) and suspended.
    version = next((ln.partition("=")[2].strip() for ln in home.splitlines() if "versionName=" in ln), "")
    home_off = "" if not version else "disabled" if "package:" + LAUNCHER in off.split() else "suspended" if "suspended=true" in home else ""
    # The VPN: the always-on app, and the apps behind each user id that owns a VPN connected now.
    always, lockdown = (vpn_set.split() + ["null", "null"])[:2]
    always = always if PKG.fullmatch(always) else ""
    by_uid = {}
    for pkg, uid in re.findall(r"package:(\S+) uid:(\d+)", apps):
        by_uid.setdefault(uid, []).append(pkg)
    vpn = sorted({pkg for uid in re.findall(r"OwnerUid: (\d+)", vpn_now) for pkg in by_uid.get(uid, [])} | ({always} if always else set()))
    FLAGGED.clear()
    FLAGGED.update(services(access) + services(listeners) + packages(installers) + packages(usage) + vpn)
    doors = {}
    for address, port, uid in re.findall(r"LISTEN\s+\d+\s+\d+\s+(\S+):(\d+)\s+\S+(?:[^\n]*?uid:(\d+))?", ports):
        if not loopback(address):
            doors[int(port)] = owner.get(uid, "unknown program") if uid else "the system"
    return {"accessibility": services(access), "listeners": services(listeners),
            # None = the TV does not say. The setting read for the hotword is Android's; the Google Assistant of a TV
            # keeps its own, which cannot be read from here, so a missing value must never read as "off".
            "location_on": {"0": False, "null": None, "": None}.get(location.strip(), True),
            "hotword_on": {"1": True, "0": False}.get(hotword.strip()),
            "installers": packages(installers), "usage": packages(usage), "ads_limited": ads.strip() == "1",
            "cast": "none" if not installed else "off" if disabled else "on", "unused": unused,
            "keys": {"0": "never", "604800000": "week", "null": "week", "": "week"}.get(expiry.strip(), "other"),  # null = Android's own 7 days
            "bt": "on" if bt.strip() == "1" else "off" if bt.strip() == "0" else "none",
            "home_version": version,  # "" when Free My TV is not installed
            "home_off": home_off,
            "vpn": vpn, "vpn_always": always, "vpn_lockdown": lockdown == "1", "trusted": sorted(trusted()),
            "ports": [[port, PORTS.get(port, "unknown"), doors[port]] for port in sorted(doors)]}


def _cve_list():
    """The list of known Android security fixes that ships with the remote (cve_data.json, next to this script);
    {} if the file is not there. It is built from the official Android Security Bulletins by make_cve_data.py
    before a release. The remote only reads it: nothing is ever looked up online while it runs."""
    try:
        with open(os.path.join(_dir, "cve_data.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


CVE = _cve_list()


# How a remote-code flaw (RCE) reaches the device, read by hand from the component each bulletin names. The bulletins
# give no such column, so this short table is kept with the list; a flaw not in it is shown as "not determined".
# nfc: an NFC reader within a few centimetres (TVs have none). bluetooth: radio range, only while Bluetooth is on.
# adb: the network debugging service. wifi: a device on the same wireless network. content: a file or stream an app
# opens (video, font, protected stream), so fewer apps and a player with its own decoders shrink it.
REACH = {"CVE-2026-28639": "nfc", "CVE-2026-49882": "nfc", "CVE-2026-49884": "nfc",
         "CVE-2025-48593": "bluetooth", "CVE-2026-0059": "bluetooth", "CVE-2026-0073": "adb", "CVE-2026-49878": "wifi",
         "CVE-2026-28609": "content", "CVE-2026-58868": "content", "CVE-2026-49919": "content",
         "CVE-2026-58822": "content", "CVE-2026-58857": "content"}


# What the remote and its guide do about each way in, for the Known flaws panel. "closed": that way cannot reach the
# TV now; "absent": the TV does not have that part at all (no NFC reader); "open": it can; "needs": it can too, but only
# through an app already on the TV; "unknown": nobody can say.
# "by" says who closed it: "app" (this remote did it, the page writes "solved by this app") or "tv" (anything else). Written plainly on purpose: a way the remote
# needs (network debugging) is marked open, and Bluetooth counts as solved by this app only when its switch was used.
WAYS = {
    "adb": ("open", "network debugging is on, and this remote needs it. Its door also takes certificates, which is where this flaw is, "
                    "even with Wireless debugging off (seen on Android TV 12, 13, 14 and 16). Keep the TV on a network only your own devices use "
                    "(docs/security.md, \"When updates stop\"); the Security panel lists the TV's open doors"),
    "wifi": ("open", "a device on the same wireless network. A TV on a cable, or on a network of its own, keeps other "
                     "devices away (docs/security.md, \"When updates stop\")"),
    "content": ("open", "a video, font or protected stream that an app opens. Fewer apps make it smaller"),
    "unknown": ("unknown", "the bulletin does not say enough to tell how it arrives"),
}


def shield(m, bt, nfc, kept=(), wifi=None, play="", wireless=None):
    """The flaws of missing() sorted by the way they reach the TV, each with whether that way is closed now and by whom.
    bt, nfc and wifi are what the TV reports (True, False, or None when it does not say); kept is saved_choices(); play is the
    date of its last Google Play system update, "" when unknown: some fixes also come with one, without the TV's maker.
    wireless is True when Wireless debugging, a second door that this remote does not use, is on.
    Example: [{"way": "nfc", "state": "absent", "by": "tv", "why": "this TV has no NFC reader", "cves": [...]},
              ..., {"way": "app", "state": "needs", "by": "tv", "why": "...", "count": 820}]"""
    if not m:
        return []
    ways = dict(WAYS)
    ways["nfc"] = {False: ("absent", "this TV has no NFC reader"),
                   True: ("open", "this TV has an NFC reader: someone a few centimetres from it")}.get(
                       nfc, ("unknown", "the TV does not say whether it has an NFC reader"))
    ways["bluetooth"] = {False: ("closed", "Bluetooth is off: turned off with the Bluetooth switch of the Security "
                                           "panel, and this remote keeps it off, also after the TV restarts")
                         if "bt/off" in kept else
                         ("closed", "Bluetooth is off, but this remote does not keep it off: the TV may turn it on again, for example "
                                    "when it restarts. Off chosen with the Bluetooth switch of the Security panel is kept"),
                         True: ("open", "Bluetooth is ON: anyone within radio range. Turn it off with the Bluetooth "
                                        "switch of the Security panel")}.get(
                             bt, ("unknown", "the TV does not say whether Bluetooth is on"))
    if wireless:
        ways["adb"] = ("open", "Wireless debugging is on too: turn it off in the TV's Developer options, this remote does not use it. N" + ways["adb"][1][1:])
    if wifi is False:
        ways["wifi"] = ("closed", "Wi-Fi is off on the TV: it is on a network cable, or on no network. This remote does not keep it off")
    by_app = {"bluetooth": "bt/off" in kept}   # the only way in that a switch of this remote closes
    rows = [{"way": way, "state": ways[way][0], "by": "app" if by_app.get(way) and ways[way][0] == "closed" else "tv",
             "why": ways[way][1] + by_play(m, m["reach"][way], play), "cves": m["reach"][way]}
            for way in ("nfc", "bluetooth", "adb", "wifi", "content", "unknown") if m["reach"].get(way)]
    local = m["critical"] + m["high"] - len(m["remote"])
    if local:  # privilege, information and denial-of-service flaws: they need code already running on the TV
        rows.append({"way": "app", "state": "needs", "by": "tv", "count": local,
                     "why": "it needs an app already on the TV. This remote closes none of these: keep few apps, from makers "
                            "you trust. The Security panel shows which apps can install apps, read the screen or read notifications"})
    return rows


def by_play(m, cves, play):
    """The sentence about the flaws in cves whose fix also comes with a Google Play system update; "" when there is none."""
    fixes = {cve: m["play"][cve] for cve in cves if cve in m.get("play", {})}
    if not fixes:
        return ""
    late = [cve for cve, month in fixes.items() if month > play[:7]]
    text = ". Google can also fix %s without the TV's maker, with a Google Play system update of %s or later" % (
        ", ".join(late or fixes), max(fixes[cve] for cve in late or fixes))
    if not play:
        return text + ": the TV does not say the date of its last one"
    if late:
        return text + ": this TV's is of " + play + ", so it does not have it"
    return text + ": this TV's is of " + play + ", so the fix may be in already, but the TV does not say it"


def loopback(address):
    """True for a listening address only the TV itself can reach: 127.x or ::1, also as [::ffff:127.0.0.1] or with a %zone."""
    try:
        ip = ipaddress.ip_address(address.strip("[]").split("%")[0])
    except ValueError:
        return False  # "*" or anything unexpected: reachable from the network, so it is shown
    return (ip.ipv4_mapped if ip.version == 6 and ip.ipv4_mapped else ip).is_loopback


def missing(android, patch):
    """The Critical and High fixes published after the TV's last patch that apply to its Android version; {} if unknown.
    A bulletin of month M is contained in every patch level dated M or later, so "after" means a later month.
    Example: {"critical": 40, "high": 291, "remote": ["CVE-2025-48593", ...], "first": "2025-08", "last": "2026-11", "made": "2026-11-12"}
    "remote" lists the flaws of the kind RCE (usable from a distance, without touching the TV), the ones that matter most.
    "reach" groups them by how they arrive (see REACH): {"nfc": [...], "content": [...], "unknown": [...]}.
    "play" holds the ones that a Google Play system update also fixes, with the month of the fix: {"CVE-2026-0073": "2026-05"}.
    "ended", only for an Android version out of support: the last month a bulletin listed it. From then on its new flaws
    are neither listed nor fixed, so the counts stop growing although the TV only gets less safe."""
    months = sorted(month for month in CVE.get("bulletins", {}) if month > patch[:7])
    if not (months and android and patch):
        return {}
    fixes = [fix for month in months for fix in CVE["bulletins"][month] if android in fix[4].split(",")]
    remote = [fix[0] for fix in fixes if fix[2] == "RCE"]
    reach = {}
    for cve in remote:
        reach.setdefault(REACH.get(cve, "unknown"), []).append(cve)
    play = {cve: month for month in months for cve in CVE.get("play", {}).get(month, []) if cve in remote}
    found = {"critical": sum(fix[3] == "Critical" for fix in fixes), "high": sum(fix[3] == "High" for fix in fixes),
             "remote": remote, "reach": reach, "play": play, "first": months[0], "last": months[-1], "made": CVE.get("made", "")}
    every = sorted(CVE["bulletins"])
    listed = [month for month in every if any(android in fix[4].split(",") for fix in CVE["bulletins"][month])]
    if not set(listed) & set(every[-3:]):  # in none of the last three bulletins: no longer supported
        found["ended"] = listed[-1] if listed else "before " + every[0]
    return found


def health():
    """What the Optimize panel shows, in MB and hours, read from the TV each time; {} if the TV does not answer.
    Example: {"ram_free": 738, "ram_total": 1686, "disk_free": 5706, "disk_total": 7471, "seconds": 14563, "hours": 4,
              "android": "14", "patch": "2025-07-05", "webview": "157.0.8103.40", "play_services": "2026-11-09",
              "play_system": "2024-05-01", "bluetooth": False, "wifi": True, "wireless_debugging": False}   (a text is "" and the last ones None when the TV does not state it)"""
    def find(pattern, text):  # the first group of the pattern, or "" if it is not there
        found = re.search(pattern, text)
        return found[1] if found else ""

    try:
        mem, disk, up, system, layers, bt, nfc, net = re.split(r"@disk|@up|@os|@layers|@bt|@nfc|@net", ask(TUNE_ASK, timeout=10))
        kb = {name: int(value) for name, value in re.findall(r"(MemTotal|MemAvailable):\s+(\d+)", mem)}
        size, used, free = (int(n) for n in disk.split()[1:4])  # df prints: device, size, used, free (in kB), percent, mount point
        # Only real version numbers and dates are passed on to the page, never free text from the TV.
        android, patch = find(r"([\d.]+)", system), find(r"(\d{4}-\d{2}-\d{2})", system)
        known = missing(android, patch)
        bt, nfc = {"1": True, "0": False}.get(bt.strip()), {"true": True, "false": False}.get(nfc.strip())  # None: not said
        wifi, wireless = (net.split() + ["", ""])[:2]   # wifi_on: 2 is on in flight mode, 3 is off because of flight mode
        wifi, wireless = {"0": False, "1": True, "2": True, "3": False}.get(wifi), {"0": False, "null": False, "1": True}.get(wireless)
        play = find(r"versionName=(\d{4}-\d{2}(?:-\d{2})?)", layers)   # some say the month only
        return {"missing": known, "shield": shield(known, bt, nfc, saved_choices(), wifi, play, wireless),
                "ram_free": kb["MemAvailable"] // 1024, "ram_total": kb["MemTotal"] // 1024,
                "disk_free": free // 1024, "disk_total": size // 1024,
                "seconds": int(float(up.split()[0])), "hours": int(float(up.split()[0]) // 3600),
                "android": android, "patch": patch,
                "webview": find(r"WebView package[^\n]*?, ([\d.]+)\)", layers),
                "play_services": find(r"lastUpdateTime=(\d{4}-\d{2}-\d{2})", layers),
                "play_system": play, "bluetooth": bt, "nfc": nfc, "wifi": wifi, "wireless_debugging": wireless}
    except (subprocess.TimeoutExpired, OSError, ValueError, KeyError, IndexError):  # no answer, or not the answer expected
        return {}


def lan_ip():
    """This computer's address on the network that leads to the TV.
    A UDP "connect" sends nothing; it only makes the system choose the right network card."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect((TV.split(":")[0], 1))
    return s.getsockname()[0]


# ============================================================ 5. Owner panel
EV = collections.deque(maxlen=40)  # live security records, newest first, memory only: (time, what, who)


# Opt-in copy of the security records for a notifier outside this program (Telegram alerts on the Pi:
# docs/agents/pi-telegram-alerts.md). Written only when alerts.txt already exists, never created here.
# It holds when and what, never who: no client address, and any address inside the text is masked.
ALERTS_FILE, ALERTS_MAX = os.path.join(_dir, "alerts.txt"), 64 * 1024


def ev(what, who):
    EV.appendleft((time.strftime("%H:%M:%S"), what, who))
    ST["alert"] |= what.startswith(("OUTBOUND", "INBOUND"))  # kept until the next start: newer records push the line out of the list
    try:
        if os.path.getsize(ALERTS_FILE) > ALERTS_MAX:  # missing file: OSError, nothing written
            open(ALERTS_FILE, "w").close()
        line = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b|\[?[0-9a-fA-F]*:[0-9a-fA-F:]+:[0-9a-fA-F]*\]?(?::\d+)?", "<address>", what)
        with open(ALERTS_FILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(line.split()) + (" (locked out 5 min)" if "LOCKED" in who else "") + "\n")
    except OSError:
        pass


def watch():
    """Traffic watch (Windows). Every 15 seconds: list the network connections of this program and of adb.
    Anything that is not a phone of ours, adb's own local plumbing or the TV is recorded once.
    It proves the promise "nothing leaves the home network" while the remote runs."""
    seen = set()
    while True:
        try:
            tv_ip = TV.split(":")[0]  # read each time: the owner may have moved the remote to the TV's new address
            pids = {str(os.getpid())}  # our own process id, plus every adb.exe below
            for line in subprocess.run(["tasklist", "/FI", "IMAGENAME eq adb.exe", "/FO", "CSV", "/NH"],
                                       capture_output=True, text=True, errors="replace", timeout=8, creationflags=NOWIN).stdout.splitlines():
                if line.startswith('"adb.exe"'):
                    pids.add(line.split('","')[1])
            for line in subprocess.run(["netstat", "-ano", "-p", "tcp"],
                                       capture_output=True, text=True, errors="replace", timeout=8, creationflags=NOWIN).stdout.splitlines():
                col = line.split()  # protocol, local address:port, remote address:port, state, process id
                if len(col) == 5 and col[3] in ("ESTABLISHED", "SYN_SENT") and col[4] in pids:
                    local_port, remote = col[1].rsplit(":", 1)[1], col[2].rsplit(":", 1)[0]
                    if local_port == str(PORT) or ipaddress.ip_address(remote).is_loopback or remote == tv_ip:
                        continue  # expected: a phone talking to us, adb talking to itself, or the TV
                    if (col[4], remote) not in seen:
                        seen.add((col[4], remote))
                        where = "to unexpected LAN host" if ipaddress.ip_address(remote).is_private else "to internet"
                        ev("OUTBOUND " + where, f"{remote} pid {col[4]}")
        except (subprocess.TimeoutExpired, OSError, ValueError, IndexError):
            pass  # one failed look is not worth stopping the watch
        time.sleep(15)


def stats():
    """Everything the owner panel shows. Built fresh on each call; what the TV is running is shown, never stored."""
    try:
        socket.create_connection((TV.split(":")[0], int(TV.partition(":")[2] or 5555)), 0.5).close()
        up = True
    except OSError:
        up = False
    running, ram = "unknown", "unknown"
    if up and not WEBOS:
        try:
            label = {pkg: name for name, (pkg, _) in APPS.items()}
            # One question to the TV: which of our apps are in memory (size, name), and how much memory is free.
            answer = adb("-s", TV, "shell", "ps -A -o RSS,NAME | grep -E '" + "|".join(label) + "'; grep -E 'MemTotal|MemAvailable' /proc/meminfo")
            apps, mem = [], {}
            for line in answer.splitlines():
                part = line.split()
                if len(part) == 2 and part[0].isdigit() and part[1].split(":")[0] in label:  # "123456 com.netflix.ninja"
                    apps.append(f"{label[part[1].split(':')[0]]} {int(part[0]) // 1024} MB")
                elif line.startswith("Mem"):                                                 # "MemTotal:  1700000 kB"
                    mem[part[0]] = int(part[1]) // 1024
            running = ", ".join(apps) or "none"
            ram = f"{mem['MemAvailable:']} free of {mem['MemTotal:']} MB"
        except (subprocess.TimeoutExpired, OSError, KeyError, IndexError, ValueError):
            pass
    taps = max(ST["taps"], 1)
    uptime = int(time.time() - ST["start"])
    if sys.platform != "win32":
        traffic = "not available on this system"
    else:
        traffic = "ALERT since the remote started" if ST["alert"] else "nothing unexpected seen"
    return {"TV port (LG, no adb)" if WEBOS else "TV adb port": "reachable" if up else "NOT reachable",
            "our apps in the TV's memory": running, "TV free RAM": ram,
            "adb shell": ("LG link open" if _lg else "LG link closed") if WEBOS else "alive" if _sh and _sh.poll() is None else "idle/dead",
            "remote running for": f"{uptime // 3600}h {uptime % 3600 // 60}m", "commands sent": ST["taps"], "commands dropped": ST["dropped"],
            "time to hand to adb avg/max": f"{ST['ms_sum'] / taps:.1f} / {ST['ms_max']:.1f} ms", "shell restarts": ST["restarts"],
            "wrong tokens": ST["bad"], "lockouts": ST["locks"], "last wrong token": ST["last_bad"] or "never",
            "app pairings by ticket": ST["paired"], "last app pairing": ST["last_pair"] or "never",
            "locked now": sum(1 for count, until in list(FAILS.values()) if count >= 5 and until > time.time()),
            "traffic watch": traffic,
            "live records": "\n  " + "\n  ".join(" ".join(e) for e in list(EV)[:8]) if EV else "none"}


# ============================================================ 6. The page
# One self-contained page: style, script and buttons travel together, nothing is loaded from anywhere else.
# All the layouts are the same page. A class on <body> (oh = Smart, the default, "" = Touch, fx = Future, r90 = 90s,
# sm = Simple) shows, hides, moves and restyles the blocks; lh = Smart for the left hand. The choices are remembered on the phone only.
LAYOUTS = (("oh", "Smart"), ("", "Touch"), ("fx", "Future"), ("r90", "90s"), ("sm", "Simple"))


def _i(shape):
    """An icon: line drawing on a 24x24 grid, in the colour of the text around it. Plain ASCII, so it can never garble."""
    return '<svg viewBox="0 0 24 24" fill=none stroke=currentColor stroke-width=1.8 stroke-linecap=round stroke-linejoin=round>' + shape + "</svg>"


_SPK = '<path d="M4 9v6h4l5 4V5L8 9z"/>'  # the loudspeaker shared by the three volume icons
CHEV = _i('<path d="M6 15l6-6 6 6"/>')    # an arrow pointing up; CSS turns it for the other directions
ICONS = {
    "Power": _i('<path d="M12 3v9"/><path d="M6.4 6.6a8 8 0 1 0 11.2 0"/>'),
    "Input": _i('<path d="M7 4h12a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H7M9 21h8"/><path d="M2 10.5h11M9.5 7l3.5 3.5L9.5 14"/>'),  # an arrow into a TV
    "Home": _i('<path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/>'),
    "Back": _i('<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>'),
    "Menu": _i('<path d="M4 7h16M4 12h16M4 17h16"/>'),
    "Audio": _i('<path d="M2.5 5.5h11M8 3v2.5M11 5.5c-.8 4-3.6 7-8 8.5M5 8.5c1.2 2.4 3 4.2 5.2 5.3"/><path d="M12 21l4.5-10.5L21 21M13.6 17.5h5.8"/>'),  # two scripts: languages
    "Keyboard": _i('<rect x="2" y="5" width="20" height="14" rx="2.5"/><path d="M6 9h.01M10 9h.01M14 9h.01M18 9h.01M6 12h.01M10 12h.01M14 12h.01M18 12h.01M8 15.5h8"/>'),
    "Vol+": _i(_SPK + '<path d="M18 9v6M15 12h6"/>'),
    "Vol-": _i(_SPK + '<path d="M15 12h6"/>'),
    "Mute": _i(_SPK + '<path d="M16 9l5 6M21 9l-5 6"/>'),
    "Play/Pause": _i('<path d="M4 5l8 7-8 7z"/><path d="M17 5v14M21 5v14"/>'),
    "Ch+": CHEV,
    "Ch-": _i('<path d="M6 9l6 6 6-6"/>'),
    "!": _i('<path d="M12 5v9M12 18.5v.01"/>'),  # in the question before a critical button
}

CSS = """
/* Colours, one place: background, surface, pressed surface, border, text, muted text, accent. Layouts only change these. */
:root{--bg:#0a0a0f;--s:#14141c;--s2:#1d1d29;--bd:#242431;--tx:#e9e9ef;--mu:#7d7d8c;--ac:#6ea8ff}
*{box-sizing:border-box}
html{touch-action:manipulation}
body{margin:0;background:var(--bg);color:var(--tx);font:16px/1.2 -apple-system,system-ui,sans-serif;padding:max(14px,env(safe-area-inset-top)) max(14px,env(safe-area-inset-right)) max(24px,env(safe-area-inset-bottom)) max(14px,env(safe-area-inset-left));-webkit-user-select:none;user-select:none}

/* First screen = the remote. .scr is as tall as the screen with the browser bars hidden (lvh), so the settings (footer)
   always start below the first screen. #sv is an invisible ruler as tall as the screen with the bars shown (svh): the
   remote is sized to it once, so it always fits and nothing has to be re-measured while the page scrolls. */
.scr{min-height:calc(100vh - 14px);min-height:calc(100lvh - 14px)}
#sv{position:fixed;top:0;left:0;width:0;height:100vh;height:100svh;visibility:hidden;pointer-events:none}
main{max-width:440px;width:100%;margin:0 auto;display:grid;gap:12px}
footer{max-width:440px;margin:0 auto;padding-top:24px;display:grid;gap:12px}
/* An LG TV (class lg on <html>): what its way in cannot do is hidden (apps, sound, the adb panels) or greyed and dead */
.lg:not(.cv) #vol,.lg:not(.ck) [aria-label="Keyboard"]{opacity:.25;pointer-events:none}
/* cv, ck: the TV gave the wider key and answered, so the volume bar and the keyboard are on (see adapt) */
.snd{order:2}
/* The strip under the remote: the safe place to start a scroll (keys act the moment they are touched), or tap it to jump to the settings */
.more{max-width:440px;height:30px;margin:6px auto 0;display:flex;align-items:center;justify-content:center;color:var(--mu)}
.more svg{transform:rotate(180deg)}

/* Buttons and icons */
button{font:inherit;color:var(--tx);background:var(--s);border:1px solid var(--bd);border-radius:20px;height:56px;display:flex;align-items:center;justify-content:center;touch-action:manipulation;-webkit-tap-highlight-color:transparent;transition:transform .08s,background .15s}
#ver{margin:0;text-align:center;color:var(--mu);font-size:13px}
#app{color:var(--tx);background:var(--s);border:1px solid var(--bd);border-radius:20px;height:56px;display:flex;align-items:center;justify-content:center;text-decoration:none}
button:active{transform:scale(.95);background:var(--s2)}
button:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
button:disabled{opacity:.4}  /* nothing to act on (for example: no camera found) */
button[aria-busy]:disabled{opacity:1;color:var(--tx)}  /* at work: see flip() */
button[aria-busy]::after{content:"";flex:none;width:12px;height:12px;margin-left:8px;border:2px solid;border-right-color:transparent;border-radius:50%;animation:turn .8s linear infinite}
@keyframes turn{to{transform:rotate(1turn)}}
/* The question before a critical button (see sure() in the script): the remote's own window, so it takes the colours and the letters of
   the layout in use. The padding is on the inner box: a tap on the dialog itself is then a tap outside the window. */
#sure{border:0;padding:0;background:none;color:var(--tx);font:inherit;width:min(340px,calc(100vw - 32px))}
#sure::backdrop{background:#000b;-webkit-backdrop-filter:blur(3px);backdrop-filter:blur(3px)}
#sure div{background:var(--s);border:1px solid var(--bd);border-radius:26px;padding:22px 20px 18px;text-align:center}
#sure i{width:52px;height:52px;margin:0 auto 12px;border-radius:50%;display:grid;place-items:center;color:#ff6b5e;background:#ff6b5e24}
#sure b{display:block;font-size:18px;margin-bottom:8px}
#sure p{margin:0 0 18px;font-size:14px;line-height:1.45;color:var(--tx);opacity:.8}
#sure section{display:grid;grid-template-columns:1fr 1fr;gap:10px}
#sure button{height:52px;font-size:16px}
#sure button:last-child{background:#c22d24;border-color:#c22d24;color:#fff;font-weight:600}
[hidden]{display:none!important}  /* what this TV does not have (an app that is not installed, the sound presets) */
svg{width:24px;height:24px}
.ic{flex-direction:column;gap:3px;padding:0}  /* a key: the icon and, under it, the word that says what it does */
.ic small{font-size:calc(10.5px / var(--z,1));line-height:1;white-space:nowrap;direction:ltr}  /* --z: see fit(); the word stays readable when the remote shrinks */

/* App row: each button has a short line in the app's own colour (--c) */
.apps{display:grid;grid-template-columns:repeat(6,1fr);gap:8px}
.app{grid-column:span 2;height:46px;font-size:14px;font-weight:600;border-radius:16px;position:relative;overflow:hidden}
.app::after{content:"";position:absolute;left:22%;right:22%;bottom:0;height:3px;border-radius:3px 3px 0 0;background:var(--c)}

/* Touchpad: a dot grid that slides with the finger (--bx, --by), four edge arrows (.e) and a centre ring. .hit = lit for a moment. */
.pad{position:relative;height:calc(250px + var(--more,0px));border-radius:30px;border:1px solid var(--bd);background:radial-gradient(circle,#34344a 1.3px,transparent 1.9px) var(--bx,0) var(--by,0)/22px 22px,radial-gradient(circle,#1f1f2d,#12121a 72%);touch-action:none;overflow:hidden}
.e{position:absolute;color:#4a4a60;transition:color .15s}
.e svg{width:28px;height:28px}
.u{top:12px;left:50%;margin-left:-14px}
.d{bottom:12px;left:50%;margin-left:-14px;transform:rotate(180deg)}
.l{left:12px;top:50%;margin-top:-14px;transform:rotate(-90deg)}
.r{right:12px;top:50%;margin-top:-14px;transform:rotate(90deg)}
.ring{position:absolute;left:50%;top:50%;width:76px;height:76px;margin:-38px;border-radius:50%;border:1.5px solid #34344a;display:grid;place-items:center;font-style:normal;transition:.15s}
.ring::after{content:"";width:10px;height:10px;border-radius:50%;background:#55556a;transition:.15s}
.ring.hit::after{background:var(--ac)}
.hit{color:var(--ac)}
.ring.hit{border-color:var(--ac);background:#6ea8ff22;transform:scale(1.08)}

/* Rows under the pad: Back/Home/Menu, then three columns: volume pill, Power/Play/Input, channel pill */
.nav,.dock{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.nav{grid-template-columns:none;grid-auto-flow:column;grid-auto-columns:1fr}
/* Work in progress: in its place, off, and it says so (see wip) */
p[data-wip]::before{content:"";display:inline-block;width:7px;height:7px;margin-right:8px;border-radius:50%;background:var(--ac)}
.ic[data-wip]{position:relative;opacity:1}.ic[data-wip]>*{opacity:.35}
.ic[data-wip]::after{content:"WIP";position:absolute;top:4px;right:6px;font-size:8px;font-weight:700;letter-spacing:.06em;color:var(--mu)}
#kb{position:fixed;left:0;right:0;top:0;z-index:30;display:grid;gap:8px;max-width:440px;margin:0 auto;background:var(--s);border:1px solid var(--bd);border-top:0;border-radius:0 0 18px 18px;padding:max(10px,env(safe-area-inset-top)) 12px 10px;box-shadow:0 10px 30px #000c}
#kb[hidden]{display:none}
#kbt{font:16px/1.2 -apple-system,system-ui,sans-serif;height:44px;padding:0 12px;border-radius:12px;border:1.5px solid var(--ac);background:var(--bg);color:var(--tx);-webkit-user-select:text;user-select:text;outline:0}
.kbr{display:grid;grid-template-columns:repeat(6,1fr);gap:6px}.kb3{grid-template-columns:repeat(3,1fr)}
.kbr button{height:40px;border-radius:12px;background:var(--s2);border:1px solid var(--bd);color:var(--tx);font-size:14px;display:grid;place-items:center}
.kbr svg{width:20px;height:20px}.kl svg{transform:rotate(-90deg)}.kr svg{transform:rotate(90deg)}.kd svg{transform:rotate(180deg)}
#kbn{margin:0 2px;font-size:12px;line-height:1.4;color:var(--mu)}#kbn.hit{color:var(--ac)}
.pill,.mid{display:flex;flex-direction:column;gap:8px}
.pill{background:var(--s);border:1px solid var(--bd);border-radius:28px;padding:6px}
.pill button{flex:1;border:0;background:transparent;height:auto;min-height:52px;border-radius:22px}
.pill button:active{background:var(--s2)}
.mid button{flex:1;height:auto;min-height:52px}
.pw{color:#ff6b61;border-color:#4a2522;background:#1c1213}

/* Small headings and the "pick one" rows (Sound, Layout). .on = the chosen one */
h2{margin:6px 2px 0;font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--mu);font-weight:600}
.seg{display:grid;grid-template-columns:repeat(4,1fr);background:var(--s);border:1px solid var(--bd);border-radius:18px;padding:4px;gap:4px}
.seg button{height:42px;border:0;background:transparent;border-radius:14px;font-size:14px;color:var(--mu)}
.seg button.on{background:#1f2c45;color:#fff;font-weight:600;box-shadow:inset 0 0 0 1.5px var(--ac)}
#trb{grid-template-columns:1fr}#trb button{height:auto;min-height:42px;overflow-wrap:anywhere}

/* Privacy panel: what the TV reported (#pvt) and the two switches. A switch that is .on means "blocked". */
#prv,#secb,#gst,#hnd{grid-template-columns:repeat(2,1fr)}
#sngs{grid-template-columns:1fr}  /* the song finder switch: one, across the row */
/* The "?" next to a switch (.q), and the line under the row that says what the switch does (.hlp). */
.sw{display:flex;gap:2px;min-width:0}.sw button:first-child{flex:1;min-width:0}.seg .q{flex:0 0 30px;padding:0;font-weight:700}
.hlp{margin:8px 4px 0;font-size:13px;line-height:1.4;color:var(--mu)}
.act{gap:8px}.act .q{flex:0 0 56px;font-weight:700}.act .q.on{box-shadow:inset 0 0 0 1.5px var(--ac)}
#gsh{margin:-4px 2px 0;font-size:12px;line-height:1.4;color:var(--mu)}
#how summary{list-style:none;font-size:13px;color:var(--mu);cursor:pointer;display:flex;align-items:center;gap:8px}
#how summary::-webkit-details-marker{display:none}
#how summary b{display:grid;place-items:center;width:20px;height:20px;border-radius:50%;border:1.5px solid currentColor;font-size:12px}
#how[open] summary{color:var(--tx)}
#how figure{margin:12px 0 0}
#how svg{display:block;width:100%;max-width:300px;height:auto;margin:0 auto}
#how figcaption,#how p{margin:6px 2px 0;font-size:12px;line-height:1.4;color:var(--mu);text-align:center}
/* Known flaws panel: a count per mark, one line per way with an arrow that opens its reason and CVE numbers. */
#cvt p{margin:0 0 6px}#cvt .head{color:var(--tx);margin-top:10px}#cvt .note{margin-top:8px;font-size:11px}
#cvt .bad{color:#ff5c5c}#cvt .mid{color:#ffc93c}#cvt .good{color:#3ddc84}#cvt .unk{color:var(--tx)}
#cvt .tally{display:flex;flex-wrap:wrap;gap:6px}#cvt .tally span{padding:2px 8px;border-radius:999px;border:1px solid currentColor}
#cvt summary{list-style:none;display:flex;align-items:center;gap:8px;padding:8px 0;border-top:1px solid var(--bd);cursor:pointer}
#cvt summary::-webkit-details-marker{display:none}
#cvt summary::before{content:'\\25B8';color:var(--mu);width:10px}#cvt details[open]>summary::before{content:'\\25BE'}
#cvt .mark{display:block;font-size:11px;font-weight:700;letter-spacing:.04em}#cvt .way{flex:1;color:var(--tx)}#cvt .n{font-weight:700;font-size:14px;min-width:28px;text-align:right}
#cvt .why,#cvt .ids{padding:0 0 8px 18px}#cvt .ids{color:var(--tx)}
#pvt,#opt,#sct,#cvt,#sng{margin:0;padding:12px;border-radius:16px;background:#0f0f15;border:1px solid var(--bd);font:12px/1.5 ui-monospace,monospace;color:var(--mu);white-space:pre-wrap}

/* Warning when adb cannot use the TV (#lnk): fixed over the page, so the layout does not move */
#lnk{position:fixed;top:0;left:0;right:0;z-index:9;display:flex;gap:10px;align-items:center;justify-content:center;padding:8px 12px;background:#3a1f1f;color:#ffd7d7;font-size:13px;border-bottom:1px solid #6b3434}
#lnk[hidden]{display:none}
#lnk button{height:30px;padding:0 12px;border-radius:10px;border:1px solid #6b3434;background:#4a2626;color:#ffd7d7}

/* Owner status panel */
#st{margin:6px 0 0;padding:12px;border-radius:16px;background:#0f0f15;border:1px solid var(--bd);font:12px/1.5 ui-monospace,monospace;color:#8fb59a;white-space:pre-wrap}

/* "Ghost finger": shows a sideways and an up-down swipe until the pad is first touched (.used). Off when the phone asks for less motion. */
.ghost{position:absolute;left:50%;top:50%;width:34px;height:34px;margin:-17px;border-radius:50%;background:#ffffff26;box-shadow:0 0 0 6px #ffffff0d;opacity:0;pointer-events:none;animation:hint 7s 1.2s infinite}
.used .ghost{display:none}
@keyframes hint{0%{opacity:0;transform:translate(-70px,0)}8%{opacity:.9}30%{opacity:.9;transform:translate(70px,0)}38%,39%{opacity:0;transform:translate(0,-60px)}46%{opacity:.9}68%{opacity:.9;transform:translate(0,60px)}76%,100%{opacity:0;transform:translate(0,60px)}}
@media (prefers-reduced-motion:reduce){*{transition:none!important}.ghost{animation:none}}

/* Layout "Simple" (.sm): hide everything but a large D-pad, Back, Home, volume and power */
.sm .apps,.sm .pad,.sm .snd,.sm .nav button:nth-child(n+3),.sm .dock .pill:last-child,.sm .mid button:not(.pw){display:none}
.sm .nav,.sm .dock{grid-template-columns:repeat(2,1fr)}
.sm button{min-height:64px}
.sm .dp{display:grid;grid-template:repeat(3,calc(92px + var(--more,0px)/3))/repeat(3,min(calc(92px + var(--more,0px)/3),calc((100% - 16px)/3)))}
.sm .dp svg{width:34px;height:34px}
.sm .go{font-size:20px;font-weight:700}
.sm .ic small{font-size:calc(14px / var(--z,1))}

/* Blocks that only some layouts show: volume bar, button D-pad, number pad */
#vol,.dp,.num{display:none}
/* Volume bar: <i> is the fill, as tall as --v; <b> is the number on top */
#vol{position:relative;flex:1;min-height:100px;border-radius:22px;background:#04090f;border:1px solid var(--bd);overflow:hidden;touch-action:none}
#vol i{position:absolute;left:0;right:0;bottom:0;height:var(--v,0%);background:linear-gradient(0deg,#0b4a6b,var(--ac));box-shadow:0 0 18px var(--ac)}
#vol b{position:absolute;inset:0;display:grid;place-items:center;font:700 22px ui-monospace,monospace;text-shadow:0 0 8px #000}
#vol.cap b{color:#ffb84d}  /* the number turns amber when the drag has reached its safety limit */

/* Layout "Future" (.fx): neon colours and glow, volume bar instead of Vol+/Vol- (.v), number pad instead of the channel pill */
.fx{--bg:#03060d;--s:#07121f;--s2:#0c2036;--bd:#14405f;--tx:#d8f6ff;--mu:#5b8fb0;--ac:#39e6ff;font-family:ui-monospace,monospace}
.fx button,.fx .pill,.fx .pad,.fx .seg{box-shadow:0 0 14px #39e6ff1f,inset 0 0 10px #39e6ff12}
.fx .pad{background:radial-gradient(circle,#1c5f85 1.3px,transparent 1.9px) var(--bx,0) var(--by,0)/22px 22px,radial-gradient(circle,#0a2236,#040b14 72%)}
.fx .e{color:#1c5f85}
.fx .ring{border-color:#1c5f85}
.fx #vol{display:block}
.fx .v{display:none}
.fx .num{display:grid;grid-template-columns:repeat(5,1fr);order:1}
.fx .num button:last-child{grid-column:auto}
.fx .dock .pill:last-child{display:none}
.fx .dock{grid-template-columns:repeat(2,1fr)}

/* Layout "90s" (.r90): a dark plastic body, raised rubber keys, number pad on top, button D-pad instead of the touchpad */
.r90{--bg:#3a342c;--s:#4b4c50;--s2:#606166;--bd:#2a2a2d;--tx:#f1efe6;--mu:#a8a59a;--ac:#f1efe6;font-family:Arial Narrow,Arial,sans-serif}
.r90 main{max-width:330px;background:#1c1c1e;border-radius:38px;padding:22px 18px;border:2px solid #0d0d0e;box-shadow:inset 0 2px 0 #3a3a3e,0 12px 30px #0008}
.r90 button{border-radius:10px;font-weight:700;box-shadow:0 4px 0 #111,inset 0 1px 0 #7b7c82}
.r90 button:active{transform:translateY(3px);box-shadow:0 1px 0 #111}
.r90 .pill,.r90 .seg{background:transparent;border:0;padding:0}
.r90 .pill button,.r90 .seg button{background:var(--s);color:var(--tx)}
.r90 .seg button.on{background:#1f2c45;color:#fff;box-shadow:inset 0 0 0 1.5px var(--ac)}
.r90 .pw{background:#c22d24;color:#fff}
.r90 .go{border-radius:50%}
.r90 .ic small{font-size:10px}  /* this body narrows with the zoom: the words shrink with it, or they would not fit */
.r90 .pad{display:none}
.r90 .dp,.r90 .num{display:grid}

/* Layout "Smart" (.oh, the default; .oh.lh for the left hand), for a phone held and used with one hand. The touchpad goes where the
   thumb rests: two thirds of the width on the side of the hand, low on the screen. The volume is next to it on the inner side,
   Back just above it on the side of the hand, and the keys used less (apps, Sound, power, play, input, channels)
   at the top. Keys that do harm when pressed by mistake sit away from the keys used most: Power at the inner end of its row,
   between Input, Sound and Keyboard; Menu (harmless) between Back and Home; Mute above Vol+, not between Vol+ and Vol-.
   .dock lets its three parts into the page grid (display:contents) so each can be placed on its own.
   .lh is the mirror image: direction:rtl mirrors the grid and the rows; app names and Sound keep their reading order. */
#lay{grid-template-columns:repeat(5,1fr)}
body:not(.oh) .hd{display:none}  /* the Hand choice is for Smart only */
.oh main{grid-template-columns:repeat(3,1fr)}
.oh .dock{display:contents}
.oh .apps,.oh .nav,.oh .snd{grid-column:1/-1}
.oh .app{height:calc(68px + var(--grow,0px))}  /* taller apps push everything under them lower, nearer the thumb, with no gap */
.oh .snd{order:1}
.oh .mid{order:2;grid-column:span 2;flex-direction:row}
.oh .dock .pill:last-child{order:3;flex-direction:row;align-items:center}
.oh .mid [aria-label="Play/Pause"]{order:1}
.oh .nav [aria-label=Back],.oh .nav [aria-label=Menu]{order:-1}
.oh [aria-label=Mute]{order:-1}
.oh .nav{order:4;direction:rtl}
.oh .dock .pill:first-child{order:5}
.oh .pad{order:6;grid-column:span 2;height:calc(300px + (2 - var(--rows,2)) * 76px + var(--more,0px))}  /* fewer rows of apps: a larger touchpad */
.oh.lh main{direction:rtl}
.oh.lh .apps,.oh.lh .snd,.oh.lh .nav{direction:ltr}

/* Number pad (3 columns, the 0 centred) and button D-pad (a cross: up, left, OK, right, down) */
.num{grid-template-columns:repeat(3,1fr);gap:10px;order:-1}
.num button{height:44px}
.num button:last-child{grid-column:2}
.dp{grid-template:repeat(3,62px)/repeat(3,62px);gap:8px;justify-content:center}
.dp button{height:auto}
.gu{grid-area:1/2}.gl{grid-area:2/1}.go{grid-area:2/2}.gr{grid-area:2/3}.gd{grid-area:3/2}
.gl svg{transform:rotate(-90deg)}.gr svg{transform:rotate(90deg)}.gd svg{transform:rotate(180deg)}

/* Lying (.ls): a wide, low screen, like a phone held sideways. fit() turns it on when the remote standing up would have to shrink.
   The same parts of the same layout side by side: apps, keys and sound; volume, power and channels; the touchpad under the thumb. */
.ls main{max-width:none;width:max-content;grid-template:var(--a,3fr) 2fr auto auto/310px 230px 240px}
.ls .ic{padding:0 3px}.ls .ic small{font-size:calc(9.6px / var(--z,1))}.ls.r90 .ic small{font-size:9.2px}  /* narrower keys: Language and Keyboard keep some air at the sides */
.ls .apps{grid-area:1/1}.ls .app{height:auto;min-height:46px;padding:0}
.ls .nav{grid-area:2/1}.ls .nav button{height:auto;min-height:56px}
.ls h2.snd{grid-area:3/1}.ls .seg.snd{grid-area:4/1}
.ls .num{grid-area:1/2;grid-template-columns:repeat(5,1fr);gap:8px}.ls .num button{height:auto;min-height:44px}.ls .num button:last-child{grid-column:auto}
.ls .dock{display:grid;grid-area:1/2/-1}.ls.fx .dock,.ls.r90 .dock{grid-row:2/-1}
.ls .mid{grid-column:auto;flex-direction:column}.ls .dock .pill:last-child{flex-direction:column;align-items:stretch}
.ls .pad{grid-area:1/3/-1;height:auto;min-height:200px}.ls .dp{grid-area:1/3/-1;align-content:center}
.ls.r90 main{grid-template-columns:300px 230px 206px}.ls.sm main{grid-template-columns:200px 230px 300px}.ls.sm .nav{grid-area:1/1/-1}
"""

JS = """
// ---------------------------------------------------------------- Sending
// Every request goes back to the server this page came from, under the secret path T.
const T = '@TOK@';
// A press: a short buzz where the phone supports it, then the request. Nothing waits for the answer, except with the keyboard panel
// open: letters still waiting for their 0.4 s go first, or Home would leave the app and the letters would arrive after it.
const press = path => {
  navigator.vibrate && navigator.vibrate(10);
  const go = () => fetch('/'+T+'/'+path, {method: 'POST'}).then(r => { if (r.status == 503) readLink(); }).catch(() => {});
  if (kb.hidden) go(); else { kbSync(); kbQ = kbQ.then(go); }
};
const k = name => press('key/' + encodeURIComponent(name));   // a remote key
const a = name => press('app/' + encodeURIComponent(name));   // open an app
// The question before a critical button, in the remote's own window. Only a tap on the red button is a yes: Cancel, Esc and a tap
// outside are a no. For the first 0.4 s it hears nothing, so a double tap on the key that asked cannot answer it.
// The page goes on while it waits: what will be sent is decided before the question, and a yes is always sent, also when the panel
// behind it has lost the TV in the meantime and greyed its buttons.
const box = document.getElementById('sure');
let askedAt = 0;
const reply = yes => { if (Date.now() - askedAt > 400) box.close(yes ? 'yes' : ''); };
const sure = (title, text, word) => new Promise(answer => {
  if (!box.showModal) return answer(confirm(title + ' ' + text));   // a browser from before 2022: its own question
  if (box.open) return answer(false);
  const [power, mark] = box.querySelectorAll('svg'), off = ['Standby', 'Turn off', 'Restart'].includes(word);
  power.toggleAttribute('hidden', !off); mark.toggleAttribute('hidden', off);
  box.querySelector('b').textContent = title; box.querySelector('p').textContent = text;
  box.querySelector('button:last-child').textContent = word;
  box.returnValue = ''; askedAt = Date.now();
  box.onclose = () => { if (!box.open) answer(box.returnValue == 'yes'); };   // open again: the late word of the question before this one
  box.showModal();
});
box.onclick = e => { if (e.target == box) reply(false); };
// Critical buttons ask a second time (sure) before they act: what the phone cannot undo, and what takes a protection away.
// Standby is one: Android's power key, not a shutdown, but a TV in standby usually stops answering over the network.
// The key is a toggle: a TV already in standby that still answers wakes up.
const standby = async () => { if (await sure('Put the TV in standby?', 'The phone usually cannot wake it: you need the TV\\'s own remote or button. A TV already in standby that still answers wakes up instead.', 'Standby')) k('Power'); };
// A sound preset: send it, mark its button at once, then ask the TV which one it has: the mark follows the answer.
const s = (name, el) => { press('snd/' + encodeURIComponent(name)); el.parentNode.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === el)); setTimeout(readTv, 1500); };
// Light an element up for a moment (feedback for swipes and taps).
const flash = (el, cls) => { el.classList.add(cls); setTimeout(() => el.classList.remove(cls), 180); };

// ---------------------------------------------------------------- Keyboard
// Type on the phone, the search field on the TV follows. 0.4 s after the last change the page sends only what
// changed: erase the letters that went (del/<n>), type the new ones (type/<text>). The requests go one after the
// other, in order. Letters, digits and spaces only, as the server allows; accents become plain letters.
// Nothing is kept: no storage, and the field is emptied when the panel closes or the page leaves the screen.
const kb = document.getElementById('kb'), kbt = document.getElementById('kbt'), kbn = document.getElementById('kbn');
let kbSent = '', kbTimer = 0, kbQ = Promise.resolve();   // kbSent: what this page has typed on the TV so far
// kbFind: the app on screen ignores typed letters (Prime Video), so the whole text goes as its search link (find/<text>).
let kbFind = false;
const KBN = kbn.textContent;
const kbPost = path => { kbQ = kbQ.then(() => fetch('/'+T+'/'+path, {method: 'POST'})).catch(() => {}); };
// NFKD also turns ligatures and wide letters into plain ones (the fi ligature becomes fi); the sharp s becomes ss.
const kbClean = v => v.normalize('NFKD').replace(/[\\u0300-\\u036f]/g, '').replace(/\\u00df/g, 'ss').replace(/[^A-Za-z0-9 ]/g, '').slice(0, @TYPE_MAX@);
const kbSync = () => {
  clearTimeout(kbTimer);
  const v = kbt.value; let p = 0;
  if (kbFind) { if (v && v !== kbSent) kbPost('find/' + encodeURIComponent(v)); kbSent = v; return; }
  while (p < v.length && p < kbSent.length && v[p] === kbSent[p]) p++;
  if (kbSent.length > p) kbPost('del/' + (kbSent.length - p));
  if (v.length > p) kbPost('type/' + encodeURIComponent(v.slice(p)));
  kbSent = v;
};
kbt.addEventListener('input', () => {
  const v = kbClean(kbt.value);
  if (v !== kbt.value) {   // something was left out: the note lights up, and the caret stays where the typing was
    const caret = kbClean(kbt.value.slice(0, kbt.selectionStart)).length;
    kbt.value = v; kbt.setSelectionRange(caret, caret); flash(kbn, 'hit');
  }
  clearTimeout(kbTimer); kbTimer = setTimeout(kbSync, 400);
});
kbt.addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); kbEnter(); } });
// The panel's buttons must not take the focus from the field, or the phone's keyboard would close at every tap.
['pointerdown', 'mousedown'].forEach(t => kb.addEventListener(t, e => { if (e.target.closest('button')) e.preventDefault(); }));
const kbKey = name => { kbSync(); kbPost('key/' + encodeURIComponent(name)); kbt.focus(); };   // move around, text sent first
// With a search link the results are already there: Enter would press the key of the app's own keyboard that has the focus.
const kbEnter = () => kbFind ? (kbSync(), kbt.focus()) : kbKey('Enter');
// Clear empties the TV's field with the most erases there can be (@TYPE_MAX@), not only as many as this page typed:
// a TV busy refreshing its results can miss a few, and a second tap must still erase what is left.
const kbClear = () => { clearTimeout(kbTimer); kbt.value = ''; kbSent = ''; kbFind || kbPost('del/@TYPE_MAX@'); kbt.focus(); };
// On opening, the page asks once whether the app on screen takes the text as its search link.
const kbOpen = () => {
  kbt.value = ''; kbSent = ''; kbFind = false; kbn.textContent = KBN; kb.hidden = false; kbt.focus();
  fetch('/'+T+'/kb').then(r => r.json()).then(j => {
    kbFind = !!j.find;
    if (kbFind) kbn.textContent = 'Prime Video: the text opens the Prime search with its results. If Prime asks who is watching, pick the profile first. Letters, numbers and spaces; the remote keeps nothing you type.';
  }).catch(() => {});
};
const kbClose = () => { kbSync(); kbt.value = ''; kbSent = ''; kb.hidden = true; kbt.blur(); };
document.addEventListener('visibilitychange', () => { if (document.hidden && !kb.hidden) kbClose(); });

// ---------------------------------------------------------------- Touchpad
// Swipe = arrow keys, tap = OK. Hold the finger pushed to one side and it keeps stepping, faster the further you push.
const pad = document.getElementById('pad');
const ARROW = {Left: 'l', Right: 'r', Up: 'u', Down: 'd'};                    // direction -> class of its arrow on the pad
const OPPOSITE = {Left: 'Right', Right: 'Left', Up: 'Down', Down: 'Up'};
const move = dir => { k(dir); flash(pad.querySelector('.' + ARROW[dir]), 'hit'); };
const STEP = 28;   // px the finger travels for one step
const TAP = 16;    // a touch that moved less than this, and lasted under 0.6 s, is a tap
let startX = null, startY,        // where the finger landed (null = no finger on the pad)
    anchorX, anchorY,             // where the last step was counted from
    lastX, lastY,                 // the finger's previous position
    downAt, movedAt, steppedAt,   // times: finger down, last movement, last step sent
    reach,                        // furthest distance from the start: tells a tap from a swipe
    gridX = 0, gridY = 0,         // how far the dot grid has slid
    axis, dir,                    // the locked axis ('x' or 'y') and the last direction sent
    timer,                        // the hold-to-repeat timer
    held,                         // the hold-to-repeat has stepped during this touch: a flick can follow
    holdX, holdY,                 // where the finger rested at the last repeated step
    flick;                        // time a flick against the held direction began (null = none)

// Optional gesture, off unless switched on in the settings. The choice stays on this phone, like the layout.
// While the hold repeats one direction, a quick flick the other way and back sends a block of steps at once
// (one request, see JUMPS in the server file) instead of a step back. A flick that does not come back within
// 0.6 s was a real turn: the touchpad then goes on as it always does.
let gestures = false;
const gest = on => {
  gestures = !!on;
  try { localStorage.gest = on ? '1' : ''; } catch (e) {}
  document.querySelectorAll('#gst button').forEach(b => b.classList.toggle('on', b.dataset.g == (on ? '1' : '0')));
};
try { gestures = !document.querySelector('#gst [data-wip]') && localStorage.gest == '1'; } catch (e) {}
const FLICK = 20;   // px against the held direction that start a flick
const BACK = 10;    // px from the resting point that count as "back"
const TURN = 60;    // px against the hold that are a real turn at once, not a flick

// Runs 33 times a second while a finger is down. If the finger rests (150 ms) at least 40 px away from
// where it started, repeat the last direction: every 380 ms at first, down to every 70 ms far out.
const repeat = () => {
  if (flick != null && Date.now() - flick > 600) { flick = null; held = false; anchorX = lastX; anchorY = lastY; }
  if (dir == null || flick != null || Date.now() - movedAt < 150) return;
  const sign = (dir == 'Right' || dir == 'Down') ? 1 : -1;
  const pushed = (axis == 'x' ? lastX - startX : lastY - startY) * sign;
  if (pushed < 40) return;
  const gap = Math.max(70, 380 - (pushed - 40) * 4);
  if (Date.now() - steppedAt >= gap) { steppedAt = Date.now(); held = true; holdX = lastX; holdY = lastY; move(dir); }
};
let finger = null;   // the one finger the touchpad follows: a second finger on it is ignored, so two never mix their moves
const release = () => { startX = finger = null; clearInterval(timer); };

pad.onpointerdown = e => {
  if (finger != null) return;
  finger = e.pointerId;
  pad.setPointerCapture(e.pointerId);   // keep getting this finger's moves even if it leaves the pad
  pad.classList.add('used');            // hides the ghost-finger hint for good
  startX = anchorX = lastX = e.clientX;
  startY = anchorY = lastY = e.clientY;
  downAt = movedAt = Date.now(); reach = 0; axis = dir = null; steppedAt = 0; held = false; flick = null;
  clearInterval(timer);
  timer = setInterval(repeat, 30);
};
pad.onpointermove = e => {
  if (startX == null || e.pointerId != finger) return;
  reach = Math.max(reach, Math.abs(e.clientX - startX), Math.abs(e.clientY - startY));
  // slide the dot grid with the finger (22 px = one grid cell, so it wraps without a jump)
  gridX = (gridX + e.clientX - lastX) % 22; gridY = (gridY + e.clientY - lastY) % 22;
  lastX = e.clientX; lastY = e.clientY; movedAt = Date.now();
  pad.style.setProperty('--bx', gridX + 'px'); pad.style.setProperty('--by', gridY + 'px');
  if (gestures && held) {
    const sign = (dir == 'Right' || dir == 'Down') ? 1 : -1;
    const back = (axis == 'x' ? holdX - lastX : holdY - lastY) * sign;   // how far the finger went against the hold
    if (flick == null && back >= FLICK) flick = Date.now();
    if (flick != null && back > TURN) { flick = null; held = false; }   // too far for a flick: a real turn, handled below
    if (flick != null) {
      if (back <= BACK) {   // back where it rested: one block, then the hold goes on
        flick = null; anchorX = lastX; anchorY = lastY; steppedAt = Date.now();
        press('jump/' + dir); flash(pad.querySelector('.' + ARROW[dir]), 'hit');
      }
      return;
    }
  }
  // Has the finger gone one STEP from the anchor, clearly more along one axis than the other?
  // After the first step the swipe is locked to that axis, so a slightly diagonal finger does not wander.
  const dx = lastX - anchorX, dy = lastY - anchorY;
  let d = null;
  if (axis != 'y' && Math.abs(dx) >= STEP && Math.abs(dx) >= 1.2 * Math.abs(dy)) d = dx > 0 ? 'Right' : 'Left';
  else if (axis != 'x' && Math.abs(dy) >= STEP && Math.abs(dy) >= 1.2 * Math.abs(dx)) d = dy > 0 ? 'Down' : 'Up';
  if (!d) return;
  // Turning back needs a clearly longer move (1.7 steps), so a small wobble does not undo the last step.
  if (dir && OPPOSITE[dir] == d && Math.max(Math.abs(dx), Math.abs(dy)) < STEP * 1.7) return;
  axis = (d == 'Left' || d == 'Right') ? 'x' : 'y';
  dir = d; anchorX = lastX; anchorY = lastY; steppedAt = Date.now();
  move(d);
};
pad.onpointerup = e => {
  if (e.pointerId != finger) return;
  pad.onpointermove(e);   // a very quick swipe can end before its last move was told: it is a step, never an OK
  if (startX != null && reach < TAP && Date.now() - downAt < 600) { k('OK'); flash(pad.querySelector('.ring'), 'hit'); }
  release();
};
pad.onpointercancel = e => { if (e.pointerId == finger) release(); };

// Two quick taps never zoom the page. touch-action in the style says so already, but Safari on the iPhone does not follow it on
// what is laid over something else (bugs.webkit.org 218015), like the arrows on the touchpad. So the second tap of a quick pair
// is taken out of the browser's hands, and a button under it gets its click from here. Two fingers still zoom.
let liftedAt = 0;
document.addEventListener('touchend', e => {
  const quick = e.timeStamp - liftedAt < 500, at = e.changedTouches[0];
  liftedAt = e.timeStamp;
  if (!quick || !e.cancelable || e.touches.length || e.target == kbt) return;
  e.preventDefault();
  const b = e.target.closest('button, summary, a');
  if (b && b.contains(document.elementFromPoint(at.clientX, at.clientY))) b.click();   // not after the finger slid off it
}, {passive: false});

// ---------------------------------------------------------------- Volume bar (Future layout)
// The number follows the finger at once; the TV walks to it. The TV only obeys volume keys, so the page asks for
// at most 5 presses per request (the first leaves the moment the finger moves), sends the next request only when
// those are done and always towards the newest number. Nothing queues up, a change of direction takes effect at
// once, and the TV moves at about 8 steps a second, which is as fast as it accepts them.
const vol = document.getElementById('vol');
const LIMIT = @LIMITS@;   // the safety numbers from VOL_LIMITS in the server file
// Night by this phone's own clock only. Nothing is asked of any service and nothing is sent.
const isNight = () => {
  const hour = new Date().getHours(), from = LIMIT.night_from, to = LIMIT.night_to;
  return from > to ? (hour >= from || hour < to) : (hour >= from && hour < to);
};
let volMax = 100,
    wanted = null,      // the number on the bar (null until the TV's level has been read)
    reached = null,     // where the TV is, counting the key presses already sent
    dragFrom = null,    // the bar's number when the finger landed (null = no finger on the bar)
    dragY,              // where the finger landed
    dragTop,            // the highest number this drag may reach
    dragBy,             // the one finger the bar follows: a second one would make the number jump
    busy = 0;           // 1 while the TV is still working through the last presses
// The touchpad and the bar take the whole touch: nothing that starts on them scrolls or zooms the page. Their touch-action says so
// too, but a browser can miss it (Safari, see above; Chrome with a swipe a moment after a tap), and every key then moves away.
[pad, vol].forEach(part => part.addEventListener('touchstart', e => e.preventDefault(), {passive: false}));
const showVol = v => { wanted = v; vol.style.setProperty('--v', v / volMax * 100 + '%'); vol.lastChild.textContent = v; };
// Ask the server for the TV's real level. Ignored while a drag or key presses are in progress.
const readVol = () => fetch('/'+T+'/vol').then(r => r.json()).then(j => {
  if (j.max && dragFrom == null && !busy) { volMax = j.max; reached = j.v; showVol(j.v); }
}).catch(() => {});
const walk = () => {
  if (busy) return;
  const steps = Math.max(-5, Math.min(5, wanted - reached));
  if (!steps) { dragFrom == null && readVol(); return; }    // arrived: once the finger is up, read the real level back
  reached += steps; busy = 1;
  fetch('/'+T+'/vol/' + (steps > 0 ? 'up/' : 'down/') + Math.abs(steps), {method: 'POST'});
  setTimeout(() => { busy = 0; walk(); }, 250 + 85 * Math.abs(steps));   // the time the TV needs for these presses (measured)
};
// The drag is relative, 3 px per step: touching the bar never jumps the volume, only moving the finger changes it.
vol.onpointerdown = e => {
  if (wanted == null) { readVol(); return; }   // the level could not be read yet (the TV was slow): ask again, so the bar comes back
  if (dragFrom != null) return;
  vol.setPointerCapture(dragBy = e.pointerId);
  dragFrom = wanted; dragY = e.clientY;
  // Safety ceiling for this drag: the day or night maximum and at most LIMIT.drag steps up, whichever is lower.
  // If the TV is already louder than that (set with another remote), the bar simply cannot raise it further.
  // The limits are written for a 0 to 100 scale; on a TV with another scale (say 0 to 30) they shrink in proportion.
  const scaled = n => Math.max(1, Math.round(n * volMax / 100));
  dragTop = Math.max(dragFrom, Math.min(volMax, scaled(isNight() ? LIMIT.night : LIMIT.day), dragFrom + scaled(LIMIT.drag)));
};
vol.onpointermove = e => {
  if (dragFrom == null || e.pointerId != dragBy) return;
  const asked = dragFrom + Math.round((dragY - e.clientY) / 3);
  vol.classList.toggle('cap', asked > dragTop);
  showVol(Math.max(0, Math.min(dragTop, asked)));   // lowering is never limited
  walk();
};
vol.onpointerup = vol.onpointercancel = e => { if (dragFrom != null && e.pointerId == dragBy) { dragFrom = null; vol.classList.remove('cap'); walk(); } };

// ---------------------------------------------------------------- Privacy panel (in the settings)
// Shows what the TV itself reports about cameras and microphones, and two switches for Android's system-wide blocks.
// The state always comes from the TV: after a switch is pressed the TV is asked again, nothing is assumed.
let privacy = null;   // the TV's last answer (null until it has answered)
let tvInfo = null;    // what kind of TV this is (null until it has said so; see "The TV decides" below)
// A panel's switches are never shown in a state the TV did not report. While the TV is being asked they are greyed and
// end in "...", and without an answer in "?" with a tap-to-retry line, so "nothing came back" never looks like "all off".
const dim = (ids, mark) => ids.forEach(id => {
  const b = document.getElementById(id);
  b.dataset.was = b.dataset.was || b.textContent.split(':')[0];
  b.textContent = b.dataset.was + ': ' + mark; b.disabled = true; b.classList.remove('on');
});
const noAnswer = (text, again) => { text.textContent = 'The TV did not answer. Tap here to try again.'; text.onclick = again; };
// Every switch works the same way: from the tap until the TV reports the new state, the switch says what it is doing, and
// all the switches of its panel are off, so a second tap sends nothing. The TV is asked again until it says it is done,
// for 15 seconds at most; a press that was not sent, or that the TV did not carry out, is said above the panel's text.
const working = new Set();   // the panels with a switch at work: nothing else may write over them
const flips = {};   // panel: how many switches it has run. An answer asked for before a switch is old: it is dropped
const flip = async ({panel, all, id, label, path, wait, part, show, done}) => {
  if (working.has(panel)) return;
  working.add(panel); flips[panel] = (flips[panel] || 0) + 1;
  const b = document.getElementById(id), text = document.getElementById(panel), end = Date.now() + 15000;
  all.forEach(one => { const o = document.getElementById(one); if (o) o.disabled = true; });
  b.textContent = label + '...'; b.setAttribute('aria-busy', 'true');
  navigator.vibrate && navigator.vibrate(10);
  let j = {};
  const sent = await fetch('/'+T+'/'+path, {method: 'POST'}).then(r => r.ok).catch(() => false);
  do {
    if (sent) await sleep(wait);
    j = await fetch('/'+T+'/'+part).then(r => r.json()).catch(() => ({}));
    wait = 1000;
  } while (sent && !done(j) && Date.now() < end);
  working.delete(panel); b.removeAttribute('aria-busy');
  show(j);
  if (!text.onclick && !(sent && done(j))) text.textContent = (sent ? 'CHECK The TV was asked, but after 15 seconds it still reports the old state.'
    : 'CHECK Not sent: the TV could not be reached. Nothing changed, try again.') + '\\n' + text.textContent;
};
// Ask the TV about a panel and show the answer. A state already on screen stays there, and its switches stay usable, until
// the new answer comes: only a panel that knows nothing yet turns grey.
const ask = (panel, part, ids, known, show) => {
  if (working.has(panel)) return Promise.resolve();
  if (!known) { document.getElementById(panel).onclick = null; dim(ids, '...'); }
  const n = flips[panel], fresh = j => n == flips[panel] && show(j);
  return fetch('/'+T+'/'+part).then(r => r.json()).then(fresh).catch(() => fresh({}));
};
// A panel asks when it is about to scroll into view (half a screen before), not on every page load. Scrolled back to, it
// asks again only when its answer is more than 30 seconds old, or when there was none.
const onView = (id, known, read) => {
  if (document.querySelector('#' + id + '[data-wip]')) return;   // work in progress: nothing to ask
  let at = 0;
  new IntersectionObserver(seen => {
    if (!seen[seen.length - 1].isIntersecting || (known() && Date.now() - at < 30000)) return;
    at = Date.now(); read();
  }, {rootMargin: '50% 0px'}).observe(document.getElementById(id));
};
const list = names => names.length ? names.join(', ') : 'none';
const showPrivacy = j => {
  const text = document.getElementById('pvt');
  if (!('mic_blocked' in j)) {
    privacy = null; noAnswer(text, readPrivacy); dim(['mic', 'cam'], '?');
    document.getElementById('rev').textContent = 'Revoke all permissions';   // never left on "Revoking..."
    return;
  }
  privacy = j;
  // A control with nothing to act on is greyed out and says why, so the panel reads at a glance.
  // Exception: a block that is already on stays clickable even with no device found, so it can always be turned off.
  const found = {mic: j.mics.length > 0, cam: j.cameras > 0};
  for (const what of ['mic', 'cam']) {
    const button = document.getElementById(what), blocked = j[what + '_blocked'];
    const able = !tvInfo || tvInfo.blocks;   // the system-wide blocks exist from Android 12 on
    button.disabled = !able || (!found[what] && !blocked);
    button.textContent = (what == 'mic' ? 'Microphone: ' : 'Camera: ') + (!able ? 'needs Android 12' : blocked ? 'BLOCKED' : found[what] ? 'allowed' : 'not found');
    button.classList.toggle('on', blocked);
  }
  const holders = j.mic_apps.length + j.cam_apps.length, rev = document.getElementById('rev');
  rev.disabled = !holders;
  rev.textContent = holders ? 'Revoke all permissions' : 'No permissions to revoke';
  text.textContent = 'Camera: ' + (j.cameras == null ? 'unknown' : j.cameras ? 'FOUND (' + j.cameras + ')' : 'not found')
    + '\\nMicrophone: ' + (j.mics.length ? 'FOUND (' + j.mics.join(', ') + ')' : 'not found')
    + '\\nApps holding the microphone permission: ' + list(j.mic_apps)
    + '\\nApps holding the camera permission: ' + list(j.cam_apps)
    + '\\nSystem parts that hold one too, not touched by Revoke: microphone ' + list(j.mic_system) + '; camera ' + list(j.cam_system);
};
// A panel is always in one of three states: asking, answered, or no answer. A request that fails on the way
// (phone off the Wi-Fi, the remote's computer asleep) is shown as "no answer", never left on "Asking the TV...".
const readPrivacy = () => ask('pvt', 'privacy', ['mic', 'cam'], privacy, showPrivacy);
// A switch: ask for the opposite of what the TV last reported, then read the TV again.
const priv = async what => {
  const el = document.getElementById(what);
  if (!privacy || el.disabled) return;
  const block = !privacy[what + '_blocked'];
  if (!block && !await sure('Remove the block?', 'Apps with the permission can use the ' + (what == 'mic' ? 'microphone' : 'camera') + ' again.', 'Remove')) return;
  flip({panel: 'pvt', all: ['mic', 'cam', 'rev'], id: what, label: (what == 'mic' ? 'Microphone' : 'Camera') + (block ? ': blocking' : ': allowing'), path: 'priv/' + what + '/' + (block ? 'block' : 'allow'),
    wait: 700, part: 'privacy', show: showPrivacy, done: j => j[what + '_blocked'] == block});
};
// Revoke all: take the microphone and camera permission away from every app, then read the TV again (it needs a few seconds).
// Android may refuse for some apps, so there is no "done" to wait for: the list that comes back says who still holds one.
const revoke = async el => {
  if (el.disabled || !await sure('Revoke all permissions?', 'The apps that hold the microphone and camera permission lose it. There is no undo button, and an app on screen may restart.', 'Revoke')) return;
  flip({panel: 'pvt', all: ['mic', 'cam', 'rev'], id: 'rev', label: 'Revoking', path: 'priv/apps/revoke', wait: 5000, part: 'privacy', show: showPrivacy, done: () => true});
};
// Reading takes the TV about 2 seconds, so it is done when the panel scrolls into view, not on every page load.
onView('pvt', () => privacy, readPrivacy);

// ---------------------------------------------------------------- Song panel (in the settings)
// "What's playing?" asks the TV what its media apps say they play: the title, artist and album as the app gives them.
// Nothing is heard and nothing is kept. Off until the owner switches the song finder on (the switch is on the owner page).
let songOn = false, songKnown = false;   // songKnown: the remote has answered
const showSong = j => {
  const text = document.getElementById('sng'), b = document.getElementById('sngb'), o = document.getElementById('sngo');
  songOn = !j.off; songKnown = 'off' in j || 'title' in j;
  b.disabled = !!j.off;
  if (o) { o.disabled = false; o.textContent = 'Song finder: ' + (j.off ? 'off' : 'ON'); o.classList.toggle('on', !j.off); }
  if (j.off) { text.textContent = o ? 'Off. Switch the song finder on below to use it.' : 'Off. The owner can switch it on.'; return; }
  if (!('title' in j)) { noAnswer(text, whatSong); return; }
  text.textContent = j.title ? (j.playing ? 'Playing' : 'Not playing') + (j.app ? ' in ' + j.app : '') + ':\\n' + j.title
    : 'No app on the TV says what it is playing.';
};
const whatSong = () => {
  if (working.has('sng')) return Promise.resolve();
  const text = document.getElementById('sng');
  document.getElementById('sngb').disabled = true;   // showSong turns it back on
  text.onclick = null; text.textContent = songOn ? 'Asking the TV...' : 'Asking the remote...';
  return fetch('/'+T+'/song').then(r => r.json()).then(showSong).catch(() => showSong({}));
};
const songSwitch = () => {
  const on = !songOn;
  flip({panel: 'sng', all: ['sngb', 'sngo'], id: 'sngo', label: on ? 'Turning on' : 'Turning off', path: 'song/' + (on ? 'on' : 'off'),
    wait: 0, part: 'song', show: showSong, done: j => !j.off == on});
};
onView('sng', () => songKnown, () => songKnown || whatSong());   // once: after that, only the button asks

// ---------------------------------------------------------------- Security panel (in the settings)
// A read-only check of the TV's settings, one line each: "ok" when nothing is exposed, "CHECK" when something is
// worth a look. Then the network ports the TV listens on, and two switches. Everything shown comes from the TV.
let secState = null;   // the TV's last answer
// An app the owner trusts (secState.trusted, chosen on the owner page) counts as ok and is named apart.
const line = (names, what) => {
  const tr = (secState && secState.trusted) || [], open = names.filter(n => !tr.includes(n)), ok = names.filter(n => tr.includes(n));
  return (open.length ? 'CHECK ' : 'ok    ') + what + ': ' + (open.length || !ok.length ? list(open) : '')
    + (ok.length ? (open.length ? '; ' : '') + 'trusted by the owner: ' + ok.join(', ') : '');
};
const SECB = ['cast', 'adl', 'ext', 'kex', 'btb'];
const showSecurity = j => {
  const text = document.getElementById('sct');
  if (!('ports' in j)) { secState = null; noAnswer(text, readSecurity); dim(SECB, '?'); window.secTrust && secTrust(null); return; }
  secState = j;
  SECB.forEach(id => document.getElementById(id).disabled = false);
  text.textContent = line(j.accessibility, 'Accessibility services (can read the screen)')
    + '\\n' + line(j.listeners, 'Apps that read notifications')
    + '\\n' + line(j.installers, 'Apps allowed to install apps')
    + '\\n' + line(j.usage, 'Apps that see what you use')
    + '\\n' + line(j.vpn, 'VPN (sees all the traffic of the TV)')
    + (j.vpn_always ? ', always on' + (j.vpn_lockdown ? ', no traffic outside it' : '') : '')
    + '\\n' + (j.location_on == null ? '?     Location: the TV does not say' : j.location_on ? 'CHECK Location: on' : 'ok    Location: off')
    + '\\n' + (j.hotword_on == null ? '?     Voice hotword: the TV does not say, look in its Google Assistant settings' : j.hotword_on ? 'CHECK Voice hotword: on' : 'ok    Voice hotword: off')
    + (j.home_version ? (j.home_off ? '\\nCHECK Free My TV (home screen app): version ' + j.home_version + ', TURNED OFF on the TV (' + j.home_off
      + '; Google Play Protect can do this, and the TV may then have no home screen): look in Settings, Apps, Free My TV on the TV'
      : '\\nok    Free My TV (home screen app): version ' + j.home_version) : '')
    + '\\nOpen doors on the home network:'
    + (j.ports.length ? j.ports.map(p => '\\n  ' + p[0] + '  ' + p[1] + ', held open by ' + p[2]).join('') : ' the TV does not say');   // never "none": this remote comes in through one
  const cast = document.getElementById('cast'), ads = document.getElementById('adl');
  cast.disabled = j.cast == 'none';
  cast.textContent = 'Cast: ' + (j.cast == 'none' ? 'not found' : j.cast == 'on' ? 'on' : 'OFF');
  cast.classList.toggle('on', j.cast == 'off');
  ads.textContent = 'Ad limit request: ' + (j.ads_limited ? 'SET' : 'not set');
  ads.classList.toggle('on', j.ads_limited);
  const ext = document.getElementById('ext');
  ext.disabled = j.unused == 'none';
  ext.textContent = 'Unused services: ' + (j.unused == 'none' ? 'none found' : j.unused == 'on' ? 'on' : 'OFF');
  ext.classList.toggle('on', j.unused == 'off');
  const kex = document.getElementById('kex');
  kex.textContent = 'Key expiry: ' + (j.keys == 'never' ? 'NEVER' : j.keys == 'week' ? '7 days' : 'another value');
  kex.classList.toggle('on', j.keys == 'never');
  const btb = document.getElementById('btb');
  btb.disabled = j.bt == 'none';
  btb.textContent = 'Bluetooth: ' + (j.bt == 'none' ? 'not found' : j.bt == 'on' ? 'on' : 'OFF');
  btb.classList.toggle('on', j.bt == 'off');
  window.secTrust && secTrust(j);
};
// The "?" next to a switch: what the switch does, shown under its row; tapped again, hidden. Written out here, nothing is asked.
const HELP = {
  mic: 'Microphone: turns the Android block of the microphone on or off (Android 12 and later). While it is on, Android gives apps silence, whatever permission they hold. Not proven with a recording, and the microphone inside the remote of the TV may take another way. Nothing is uninstalled.',
  cam: 'Camera: turns the Android block of the camera on or off (Android 12 and later). While it is on, every app gets a black picture. Greyed out when the TV has no camera.',
  cast: 'Cast: turns the Google Cast receiver of the TV off, or on again. Off: nobody on the Wi-Fi can send video to the TV with Google Cast, you neither, and its network ports close. Other ways stay as they are: an app linked to a phone, the screen mirroring of the TV maker. Nothing is uninstalled.',
  adl: 'Ad limit request: writes or removes the setting limit_ad_tracking. It is documented for Amazon Fire TV only. On a TV with Google the choice that counts is in the TV menu (Settings, Privacy, Ads): make it there, this remote cannot read or change it. Here the setting may change nothing.',
  ext: 'Unused services: turns off five system parts at once, or on again: the three Privacy Sandbox ad services, the "device nearby" pop-ups and the Android TV remote service (the Google TV phone app stops working as a remote). Nothing is uninstalled. The remote sets your choice again after a TV restart.',
  kex: 'Key expiry: Android forgets an accepted remote key that has not connected for 7 days (the factory setting), and then someone must press OK on the TV again. NEVER keeps accepted keys: keep the keys accepted on the TV to the ones you know.',
  rev: 'Revoke all permissions: takes the microphone and camera permission away from the apps on the TV that hold it. Android can refuse for a part of the system: the list above shows who still holds one afterwards. Android closes an app when it loses a permission, so an app you are watching may restart. There is no undo button: an app asks again the next time it needs the permission, and you decide then. On Android 12 the TV can give the microphone back to its speech app by itself: there use the microphone block above.',
  tunebtn: 'Optimize now: closes the streaming apps of this remote that are not on screen (music playing behind another app stops), ends the background processes Android marks as safe to end and asks every app to drop its cache files. Then the numbers above show the change. Nothing is uninstalled and no setting changes.',
  rst: 'Clean restart: after you confirm, notes the privacy and security state of the TV, runs the same clean-up as Optimize now, restarts the TV (about a minute; what is playing stops), waits for it, then compares the two and lists what is more exposed than before. Keep this page open until it reports.',
  offb: 'Turn off completely: asks Android to shut down, then looks whether the TV still answers. The Standby key of the remote does not shut down: it leaves Android in memory, so the TV comes back on the last screen. After this one the next start is a full one. Some TVs may start again by themselves, or need the plug to come back.',
  btb: 'Bluetooth: turns the Bluetooth radio of the TV off, or on again. Off closes the flaws that arrive by radio, but Bluetooth remotes, headphones and speakers stop working: the remote that came with the TV too, if it is a Bluetooth one. The remote keeps your choice: Bluetooth turned on by the TV goes off again within seconds.',
  sngb: 'What\\'s playing: asks the TV what its apps say they are playing, the title, artist and album that a music or video app gives Android. Nothing is heard: no microphone, no recording. Nothing is kept, and nothing leaves your home. An app that says nothing (many films and ads) shows nothing.',
  sngo: 'Song finder: off unless you switch it on. On: this page and the paired phones can ask the TV what is playing. Off: the remote never asks.'
};
const help = (id, q) => {
  const row = q.closest('section'), p = row.nextElementSibling, same = !p.hidden && p.dataset.id == id;
  p.hidden = same; p.dataset.id = id; p.textContent = HELP[id];
  row.querySelectorAll('.q').forEach(b => b.classList.toggle('on', b == q && !same));
};
const readSecurity = () => ask('sct', 'security', SECB, secState, showSecurity);
// A switch: ask for the opposite of what the TV last reported, then read the TV again (Cast needs a few seconds to start or stop).
const secure = async what => {
  const id = {cast: 'cast', ads: 'adl', unused: 'ext', keys: 'kex', bt: 'btb'}[what], el = document.getElementById(id);
  if (!secState || el.disabled) return;
  const question = what == 'bt' ? (secState.bt == 'on' ? ['Turn the Bluetooth of the TV off?', 'Bluetooth remotes, headphones and speakers stop working, the TV\\'s own remote too if it is a Bluetooth one.', 'Turn it off']
      : ['Turn the Bluetooth of the TV on?', 'The flaws that arrive by radio are open again.', 'Turn it on'])
    : what == 'keys' && secState.keys != 'never' ? ['Never let accepted remote keys expire?', 'A key accepted on the TV then works until someone removes it.', 'Never expire'] : null;
  const [name, field, now] = {ads: ['Ad limit request', 'ads_limited', secState.ads_limited], keys: ['Key expiry', 'keys', secState.keys]}[what]
    || [{cast: 'Cast', unused: 'Unused services', bt: 'Bluetooth'}[what], what, secState[what]];
  const next = what == 'ads' ? !now : what == 'keys' ? (now == 'never' ? 'week' : 'never') : now == 'on' ? 'off' : 'on';
  if (question && !await sure(...question)) return;
  flip({panel: 'sct', all: SECB, id, label: name + ': ' + (what == 'ads' || what == 'keys' ? 'changing' : 'turning ' + next),
    path: 'sec/' + what + '/' + (what == 'ads' ? (next ? 'limit' : 'free') : next),
    wait: what == 'cast' ? 7000 : 800, part: 'security', show: showSecurity, done: j => j[field] == next});
};
onView('sct', () => secState, readSecurity);

// ---------------------------------------------------------------- Optimize panel (in the settings)
// Shows the TV's free memory, free storage and the time since its last full start (standby counts too). The button runs the fixed clean-up on the TV,
// then the TV is read again and the change is shown next to each number, so the effect is measured, not claimed.
let before = null;   // the numbers from just before the last clean-up (null = no clean-up yet)
const gained = (now, was) => was == null || now == was ? '' : ' (' + (now > was ? '+' : '') + (now - was) + ' MB)';
// How old the TV's last security patch is, counted with this phone's own clock: nothing is looked up anywhere.
// Android publishes security fixes every month, so each month of age is one round of fixes this TV does not have.
// Year and month read from the text: new Date('2026-06-01') is midnight in London, still May west of it.
const monthsSince = date => { const [y, m] = date.split('-').map(n => parseInt(n, 10)), now = new Date();
  return (now.getFullYear() - y) * 12 + now.getMonth() + 1 - m; };
const aged = date => date ? date + ' (' + monthsSince(date) + ' months old)' : 'the TV does not say';
// Known flaws panel. The server sorts the flaws by the way they reach the TV and says whether that way is closed now
// (shield() in the server). The page shows a count per mark, then one line per way with its number, the open ones
// first; an arrow opens the reason and the CVE numbers. Built from elements and text only: nothing the TV or the
// server says is ever read as markup.
const WAYS = {nfc: 'NFC', bluetooth: 'Bluetooth', adb: 'Network debugging', wifi: 'Wi-Fi', content: 'Content that apps open',
              unknown: 'Way not determined', app: 'An app on the TV'};
const MARKS = {open: ['OPEN', 'bad'], unknown: ['?', 'unk'], needs: ['NEEDS AN APP', 'mid'], closed: ['CLOSED', 'good'],
               absent: ['NOT PRESENT', 'good']};
const mark = r => r.by == 'app' && r.state == 'closed' ? ['SOLVED BY THIS APP', 'good'] : MARKS[r.state];
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const fold = (title, cls, n, key, open) => {   // one line with an arrow; its details are added by the caller
  const d = el('details'), s = el('summary');
  d.dataset.key = key; d.open = open.includes(key);
  const name = el('span', 'way', title);
  if (cls[0]) name.append(el('span', 'mark ' + cls[1], cls[0]));   // the mark on its own line, under the way
  s.append(name, el('span', 'n ' + cls[1], n));
  d.append(s);
  return d;
};
const showFlaws = (box, j) => {
  const open = [...box.querySelectorAll('details[open]')].map(d => d.dataset.key);   // keep what was opened
  box.textContent = '';
  if (!j.patch) box.append(el('p', '', 'Security patch: the TV does not say'));
  else {
    const months = monthsSince(j.patch);
    box.append(el('p', '', 'Android ' + j.android + ', security patch ' + j.patch + ' (' + months + ' months old)'));
    if (months > 6) box.append(el('p', 'bad', 'WARNING: the last security patch is ' + months + ' months old. Check for a system update in the TV menu;'
      + ' if none comes any more, see "When updates stop" in docs/security.md.'));
  }
  const m = j.missing || {}, rows = j.shield || [];
  if ('critical' in m) {
    if (m.ended) box.append(el('p', 'bad', 'Android ' + j.android + ' no longer gets security fixes: the bulletins stopped listing it '
      + (m.ended.startsWith('before') ? m.ended : 'after ' + m.ended) + '. Flaws found since then are not counted here, and no update will fix them.'));
    box.append(el('p', '', 'Known Android fixes this TV does not have: ' + m.critical + ' critical, ' + m.high + ' high.'));
    // The ways from a distance first (open, not determined, closed, not present), then the flaws that need an app on the TV.
    const order = ['open', 'unknown', 'closed', 'absent', 'needs'];
    if (m.remote.length) {
      box.append(el('p', 'head', 'Usable from a distance (RCE): ' + m.remote.length));
      const tally = el('p', 'tally');   // how many flaws from a distance each mark covers
      const counts = new Map();   // label -> [colour, how many flaws from a distance]
      rows.filter(r => r.cves).sort((a, b) => order.indexOf(a.state) - order.indexOf(b.state)).forEach(r => {
        const [label, colour] = mark(r);
        counts.set(label, [colour, (counts.get(label) || [0, 0])[1] + r.cves.length]);
      });
      counts.forEach(([colour, n], label) => tally.append(el('span', colour, label + ' ' + n)));
      box.append(tally);
    }
    order.forEach(state => rows.filter(r => r.state == state).forEach(r => {
      if (r.way == 'app') box.append(el('p', 'head', 'Needing an app already on the TV (privilege, data, crash): ' + r.count));
      const d = fold(WAYS[r.way], mark(r), String(r.cves ? r.cves.length : r.count), r.way, open);
      d.append(el('p', 'why', r.why.charAt(0).toUpperCase() + r.why.slice(1) + '.'));
      if (r.cves) d.append(el('p', 'ids', r.cves.join('\\n')));
      box.append(d);
    }));
    box.append(el('p', 'note', 'Bulletins ' + m.first + ' to ' + m.last + ', list made on ' + m.made
      + '. Newer flaws are not in it, and not every one affects a TV.'));
  }
  // The parts the app store keeps updating after the TV maker has stopped. They do not replace system patches,
  // but while they are fresh a good share of the usual ways in (web content, Google's own services) stays patched.
  const store = fold('Parts the store can still update', ['', ''], '3', 'store', open);
  store.append(el('p', 'why', 'WebView (web engine inside apps): ' + (j.webview || 'the TV does not say')
    + '\\nGoogle Play services: ' + aged(j.play_services) + '\\nGoogle Play system update: ' + aged(j.play_system)
    + '. Google sends it by itself, if it does at all: no page to ask for it was found on the TVs checked'));
  box.append(store);
};
// An LG TV: what it says about itself, how the remote is let in, and the known flaws of the service it uses.
const LG_MARKS = {listed: ['CONFIRMED ON THIS GENERATION', 'bad'], untested: ['NOT TRIED ON THIS VERSION', 'mid']};
const showLg = (box, j) => {
  const open = [...box.querySelectorAll('details[open]')].map(d => d.dataset.key);
  box.textContent = '';
  j.facts.forEach(line => box.append(el('p', '', line)));
  box.append(el('p', 'bad', j.warn));
  box.append(el('p', 'head', 'Known flaws of that service: ' + j.flaws.length));
  j.flaws.forEach(f => {
    const d = fold(f.id, LG_MARKS[f.state], '', f.id, open);
    d.append(el('p', 'why', f.what.charAt(0).toUpperCase() + f.what.slice(1) + '.\\nConfirmed on webOS ' + f.on + '; ' + f.fix + '.'));
    box.append(d);
  });
  box.append(el('p', 'note', j.note));
};
const showHealth = j => {
  const text = document.getElementById('opt');
  const tuneBtn = document.getElementById('tunebtn');
  tuneBtn.textContent = 'Optimize now'; tuneBtn.disabled = !('ram_free' in j);
  const flaws = document.getElementById('cvt');
  if (j.lg) { showLg(flaws, j); return; }
  if (!('ram_free' in j)) { noAnswer(text, readHealth); noAnswer(flaws, readHealth); return; }
  showFlaws(flaws, j);
  const was = before || {};
  text.textContent = note + 'Memory free: ' + j.ram_free + ' of ' + j.ram_total + ' MB' + gained(j.ram_free, was.ram_free)
    + '\\nStorage free: ' + j.disk_free + ' of ' + j.disk_total + ' MB' + gained(j.disk_free, was.disk_free)
    + '\\nSince the last full start: ' + (j.hours < 48 ? j.hours + ' h' : Math.floor(j.hours / 24) + ' days') + ', standby included'
    + (j.hours >= 168 ? '\\nOver a week without a full start: a clean restart clears more than Optimize can.' : '');
  before = null;
  last = j;
};
let last = null;     // the numbers now on screen
let note = '';       // the report of the last clean restart, kept above the numbers until the page is closed
let asking = null;   // the question to the TV now on its way, shared by the Optimize and Known flaws panels
let restarting = false;   // a clean restart is running: it shows its own progress, nothing may write over it
const readHealth = () => { if (restarting) return Promise.resolve();
  document.getElementById('opt').onclick = document.getElementById('cvt').onclick = null;
  return asking || (asking = fetch('/'+T+'/health').then(r => r.json()).then(showHealth).catch(() => showHealth({})).finally(() => asking = null)); };

// Clean restart. 1) Take a picture of what matters: the privacy blocks, who holds the permissions, the security
// settings, the open ports and who holds them. 2) Clean up and restart the TV. 3) Wait until it answers again with a
// fresh time since its start. 4) Take the picture again and list what is more exposed than before.
// The picture lives in this page only, for these few minutes: nothing is saved, on the phone or on the server.
const sleep = ms => new Promise(done => setTimeout(done, ms));
const picture = () => Promise.all(['privacy', 'security', 'health'].map(part => fetch('/'+T+'/'+part).then(r => r.json())))
  .then(([p, s, h]) => ({p, s, h, ok: 'mic_blocked' in p && 'ports' in s && 'ram_free' in h}));
const added = (was, now) => now.filter(x => !was.includes(x));
const worse = (was, now) => {
  const found = [];
  if (was.p.mic_blocked && !now.p.mic_blocked) found.push('the microphone block is off');
  if (was.p.cam_blocked && !now.p.cam_blocked) found.push('the camera block is off');
  added(was.p.mic_apps, now.p.mic_apps).forEach(app => found.push(app + ' holds the microphone permission again'));
  added(was.p.cam_apps, now.p.cam_apps).forEach(app => found.push(app + ' holds the camera permission again'));
  if (was.s.cast == 'off' && now.s.cast == 'on') found.push('Cast is on again');
  if (was.s.bt == 'off' && now.s.bt == 'on') found.push('Bluetooth is on again');
  if (was.s.unused == 'off' && now.s.unused == 'on') found.push('an unused service is on again');
  added(was.s.vpn, now.s.vpn).forEach(app => found.push(app + ' is a new VPN'));
  if (was.s.ads_limited && !now.s.ads_limited) found.push('the ad limit request is gone');
  if (!was.s.location_on && now.s.location_on) found.push('location is on');
  if (!was.s.hotword_on && now.s.hotword_on) found.push('the voice hotword is listening');
  added(was.s.accessibility, now.s.accessibility).forEach(app => found.push(app + ' is a new accessibility service'));
  added(was.s.listeners, now.s.listeners).forEach(app => found.push(app + ' now reads notifications'));
  added(was.s.installers, now.s.installers).forEach(app => found.push(app + ' may now install apps'));
  added(was.s.usage, now.s.usage).forEach(app => found.push(app + ' now sees what you use'));
  // A port counts as new only if its owner did not hold a port before: apps pick a different port number at each start.
  const owners = was.s.ports.map(port => port[2]);
  now.s.ports.filter(port => !owners.includes(port[2])).forEach(port => found.push('port ' + port[0] + ' is open, held by ' + port[2]));
  return found;
};
const restart = async el => {
  if (el.disabled || !await sure('Restart the TV now?', 'It takes about a minute and stops whatever is playing.', 'Restart')) return;
  const text = document.getElementById('opt'), optimize = document.getElementById('tunebtn');
  el.disabled = optimize.disabled = restarting = true;   // one job at a time: no second restart, no Optimize, no refresh
  try {
    const was = await picture().catch(() => ({}));
    if (!was.ok) { text.textContent = 'The TV did not answer, so nothing was done.'; return; }
    press('tune/restart');
    const started = Date.now();
    text.textContent = 'Cleaning up and restarting the TV. Keep this page open...';
    let back = false;
    while (!back && Date.now() - started < 300000) {   // give it 5 minutes
      await sleep(5000);
      const h = await fetch('/'+T+'/health').then(r => r.json()).catch(() => ({}));
      back = 'seconds' in h && h.seconds < was.h.seconds;   // answering again, and its clock started over
    }
    if (!back) { text.textContent = 'The TV has not come back after 5 minutes. If it is on, turn network debugging on again in its menu.'; return; }
    const took = Math.round((Date.now() - started) / 1000);
    text.textContent = 'The TV is back after ' + took + ' s. Checking it...';
    await sleep(25000);   // let its services start before looking
    const now = await picture().catch(() => ({}));
    if (!now.ok) { text.textContent = 'The TV restarted but did not answer the check. Open the panels above to read its state.'; return; }
    const found = worse(was, now);
    note = 'Clean restart done in ' + took + ' s. Memory free before: ' + was.h.ram_free + ' MB.\\n'
      + (found.length ? 'CHECK, more exposed than before the restart:\\n' + found.map(f => '  - ' + f).join('\\n')
          + '\\nIf you do not expect this, unplug the TV: Standby leaves Android in memory.\\n'
        : 'Nothing this remote checks is more exposed than before: blocks, permissions, Cast, Bluetooth, unused services, settings and port owners.\\n');
    showPrivacy(now.p); showSecurity(now.s); showHealth(now.h);
  } finally { el.disabled = optimize.disabled = restarting = false; }
};
// Turn off completely: a real shutdown, unlike the Standby key. The TV may not be reachable again from here, so it asks first.
// Whether the TV obeyed is not assumed: half a minute later it is asked again, and the page says what came back.
const shutdown = async el => {
  if (el.disabled || !await sure('Turn the TV off completely?', 'Android shuts down. The phone cannot turn it on again: use the TV\\'s own remote or button, or the plug.', 'Turn off')) return;
  const text = document.getElementById('opt');
  el.disabled = restarting = true;   // no refresh may write over the answer
  try {
    press('tune/off'); text.textContent = 'Asked the TV to turn off. Looking in half a minute whether it did...';
    await sleep(30000);
    const h = await fetch('/'+T+'/health').then(r => r.json()).catch(() => ({}));
    text.textContent = 'seconds' in h ? 'The TV still answers: it did not turn off, or it started again by itself.'
      : 'The TV no longer answers, as expected from a TV that is off. If it comes back by itself, it restarted instead.';
  } finally { el.disabled = restarting = false; }
};
// Optimize is idle or running. While it runs (5 seconds) the button is off, so a second press cannot start a second
// clean-up or spoil the "before" numbers; the answer from the TV, or its absence, turns it back on.
const tune = el => {
  if (!last || el.disabled) return;
  before = last; el.disabled = true;
  press('tune/run'); el.textContent = 'Optimizing...';
  setTimeout(() => { el.disabled = false; readHealth(); }, 5000);
};
onView('opt', () => last && !document.getElementById('opt').onclick, readHealth);
onView('cvt', () => last && !document.getElementById('cvt').onclick, readHealth);

// ---------------------------------------------------------------- Link to the TV
// Every 20 seconds, ask how adb sees the TV. Anything but "device" shows a warning with what to do, so a dead link is
// not mistaken for a broken remote. "Reconnect TV" opens the link again; an unauthorized TV needs the TV's own remote.
const LINK_TEXT = {nokey: 'This LG TV gave the remote no key for the buttons yet. At the computer, in front of the TV: python setup.py --lg (the TV asks to allow it, once).',
  unauthorized: 'The TV has not accepted this remote yet. On the TV, accept the prompt and tick Always allow.',
  offline: 'The TV is not responding.', none: 'Not connected to the TV.',
  refused: 'The remote no longer accepts this page: the pairing of this phone has ended. Close this page, then open the owner link or scan a new pairing code.'};
// On the owner page only, a device that announces the TV's identity at another address is offered, never used by itself.
const showLink = j => {
  const box = document.getElementById('lnk'), bad = j.state && j.state != 'device', mv = document.getElementById('mv');
  box.hidden = !bad;
  if (bad) { box.firstChild.textContent = (LINK_TEXT[j.state] || 'The TV link is ' + j.state + '.')
    + (j.moved ? ' A device that claims to be your TV answers at ' + j.moved + '. Use it only if your TV is on now.' : ''); }
  if (mv) mv.hidden = !j.moved;
};
const moveTv = async () => {
  if (!await sure('Use the new address?', 'Every key then goes to the device that answers there. Say yes only if your TV is on now.', 'Use it')) return;
  press('link/move'); setTimeout(readLink, 3000);
};
// /link is answered 503 only while the remote is stopped for security: the page is loaded again and is then the service page.
// It is answered 404 once the remote refuses this page (the pairing ended while the page was open). The remote counts
// every refused question as a wrong secret, and five lock this phone out, for the owner link too: so the page stops
// asking at the first refusal and says so.
const readLink = () => fetch('/'+T+'/link').then(r => {
  if (r.status == 503) location.reload();
  if (r.status == 404) { clearInterval(linkTimer); return {state: 'refused'}; }
  return r.json(); }).then(showLink).catch(() => showLink({}));  // the remote itself unreachable: the page is dead anyway, no TV warning
const reconnectTv = () => { press('link/reconnect'); setTimeout(readLink, 3000); };
const linkTimer = setInterval(readLink, 20000); readLink();

// ---------------------------------------------------------------- Fit to the screen
// Scale the whole remote with one zoom factor so it fits the screen as it is with the browser bars showing
// (the smallest it ever gets; #sv measures it), whether the bars sit at the top or the bottom. Never below 0.7
// (keys too small) or above 3. Where it would have to shrink and the screen is wide, it lies down (.ls) if its keys are larger
// that way. It is done when the page opens, when the layout changes, when the phone is turned and when the window changes size,
// and NOT while scrolling: browser bars slide in and out during a scroll, and re-measuring on each of those changes made the
// page stutter and jam.
const M = document.querySelector('main');
// Only the apps the TV has are shown, so the row must never have a hole: 1, 2 or 4 apps are wider, and of 5 the last two.
let rows = 2;
const arrange = () => {
  const shown = [...document.querySelectorAll('.app')].filter(b => !b.hidden), n = shown.length;
  shown.forEach((b, i) => { b.style.gridColumn = 'span ' + (n == 1 ? 6 : n == 2 || n == 4 || (n == 5 && i > 2) ? 3 : 2); });
  rows = Math.ceil(n / 3);
  document.body.style.setProperty('--rows', rows);
  document.body.style.setProperty('--a', rows * 1.5 + 'fr');   // lying: the height the apps take
};
const fit = () => {
  const body = getComputedStyle(document.body), visible = document.getElementById('sv').offsetHeight || innerHeight;
  const freeHeight = visible - parseFloat(body.paddingTop) - 50;   // 50 = the strip under the remote + a little air
  const freeWidth = document.body.clientWidth - parseFloat(body.paddingLeft) - parseFloat(body.paddingRight);
  const largest = lying => {
    document.body.classList.toggle('ls', lying);
    return Math.min(3, freeHeight / M.offsetHeight, freeWidth / M.offsetWidth);
  };
  const apps = document.querySelector('.apps');
  M.style.zoom = 1;   // measure the remote at its natural size first
  M.style.minHeight = apps.style.marginTop = '';
  for (const v of ['--grow', '--more']) document.body.style.setProperty(v, '0px');
  let zoom = largest(false);
  const height = M.offsetHeight, side = zoom < 1 ? largest(true) : 0, lies = side > Math.max(.74, zoom);   // under 0.74 its words would not fit
  document.body.classList.toggle('ls', lies);
  zoom = lies ? side : Math.max(.7, zoom);
  if (lies) M.style.minHeight = freeHeight / zoom + 'px';   // the keys take the height that is left
  M.style.zoom = zoom;
  document.querySelector('footer').style.zoom = box.style.zoom = Math.max(1, zoom / 1.6);   // on a very large screen the settings and the question grow too
  M.style.setProperty('--z', Math.min(1, zoom));
  // Smart: the whole remote, apps included, goes down by up to 59 px (where the screen has that room), so the centre of
  // the touchpad comes under the thumb. Left = the screen without its top and bottom padding and the strip (36 px).
  // What is still left on a tall screen makes the touchpad taller, in every layout that has one.
  const left = (visible - parseFloat(body.paddingTop) - parseFloat(body.paddingBottom) - 36 - height * zoom) / zoom;
  if (left > 0 && !lies) {   // the apps take what they can, up to 16 px a row; the rest stays above them
    const room = document.body.classList.contains('oh') ? Math.min(59, left) : 0, grow = rows ? Math.min(16, room / rows) : 0;
    document.body.style.setProperty('--grow', grow + 'px');
    apps.style.marginTop = room - grow * rows + 'px';
    document.body.style.setProperty('--more', Math.min(150, left - room) + 'px');
  }
};
// #sv does not move with the browser's bars, so a change of it is another screen or window. The phone's own keyboard is not one.
const size = () => innerWidth + 'x' + document.getElementById('sv').offsetHeight;
let fitted = size();
onresize = () => { if (kb.hidden && size() != fitted) { fitted = size(); fit(); } };

// ---------------------------------------------------------------- Layouts
// A layout is just a class on <body>, and so is the hand Smart is laid out for (lh = left). Both choices are kept on
// this phone (localStorage), the server never learns them.
let left = false;
const lay = name => {
  document.body.className = name;
  document.body.classList.toggle('lh', left);
  try { localStorage.layout = name; } catch (e) {}   // private browsing may refuse: the layout then lasts until reload
  document.querySelectorAll('#lay button').forEach(x => x.classList.toggle('on', x.dataset.l == name));
  if (name == 'fx') readVol();
  fit();
};
const hand = l => {
  left = l;
  document.body.classList.toggle('lh', l);
  try { localStorage.hand = l ? 'l' : ''; } catch (e) {}
  document.querySelectorAll('#hnd button').forEach(x => x.classList.toggle('on', (x.dataset.h == 'l') == l));
};
// Smart is the default. The choice was kept as "lay" before Smart came, and every page that opened saved Touch ("") there
// even when nobody chose it: Touch becomes Smart once, a choice of Future, 90s or Simple is kept.
let saved = null;
try { left = localStorage.hand == 'l'; saved = localStorage.layout; if (saved == null) saved = localStorage.lay || 'oh'; } catch (e) {}
hand(left);
lay(saved == null ? 'oh' : saved);
gest(gestures);
// ---------------------------------------------------------------- The TV decides
// When the page opens it asks the TV what it is and what it has, and offers only that: buttons for the apps that
// are installed, the sound presets only where their settings exist, the privacy blocks only from Android 12 on.
// If the TV does not answer, nothing is hidden: the page stays as it is and every button can still be tried.
const adapt = j => {
  if (!('sdk' in j)) return;
  tvInfo = j;
  document.getElementById('tvn').textContent = 'Connected to: ' + (j.model.startsWith(j.brand) ? j.model : (j.brand + ' ' + j.model).trim()) + (j.webos ? ', webOS ' + j.webos : ', Android ' + j.android);
  if (j.can) {   // an LG TV: what its key allows is switched on
    const c = document.documentElement.classList;
    c.toggle('cv', j.can.vol); c.toggle('ck', j.can.kb);
    if (j.can.vol) readVol();
  }
  document.querySelectorAll('.app').forEach(button => { button.hidden = !j.apps.includes(button.textContent); });
  arrange();
  if (!j.webos) document.querySelectorAll('.snd').forEach(part => { part.hidden = !j.sound; });
  // The preset the TV has now is the chosen one; none is marked when the values were set by hand on the TV.
  document.querySelectorAll('section.snd button').forEach(button => button.classList.toggle('on', button.textContent === j.preset));
  if (privacy) showPrivacy(privacy);   // the panel was drawn before the TV said what it can do: draw it again
  fit();
};
const readTv = () => fetch('/'+T+'/tv').then(r => r.json()).then(adapt).catch(() => {});
readTv();
// Back from another app: the volume may have changed meanwhile, read it again.
// Back on the screen: ask the TV again, so the chosen sound preset (and the rest) is what the TV has now.
document.onvisibilitychange = () => {
  if (document.hidden) return;
  readTv();
  if (document.body.classList.contains('fx')) readVol();
};
"""

# Owner page only: fill the status panel now and every 5 seconds.
STATS_JS = """
const showStats = () => fetch('/'+T+'/stats').then(r => r.json()).then(j => {
  document.getElementById('st').textContent = Object.entries(j).map(e => e.join(': ')).join('\\n');
});
showStats(); setInterval(showStats, 5000);
// Trusted apps (owner page only): under the Security check, one button for each app it shows. Trusting changes nothing
// on the TV; the check then says ok for that app. Pressed again, the trust is taken back.
const trustBox = document.createElement('div');
document.getElementById('sct').after(trustBox);
window.secTrust = j => {
  const names = j ? [...new Set([...j.accessibility, ...j.listeners, ...j.installers, ...j.usage, ...j.vpn, ...j.trusted])].sort() : [];
  trustBox.replaceChildren();
  if (!names.length) return;
  const note = document.createElement('p'), row = document.createElement('section');
  note.id = 'trn'; note.className = 'hlp';
  note.textContent = 'Trust an app only if you installed it yourself and know why it needs this access: the VPN app you chose, '
    + 'a home screen that shows what is playing. Trusting changes nothing on the TV: the check then says ok for it. Tap again to take it back.';
  row.className = 'seg'; row.id = 'trb';
  names.forEach(n => {
    const b = document.createElement('button'), on = j.trusted.includes(n);
    b.textContent = (on ? 'Trusted: ' : 'Trust: ') + n;
    b.classList.toggle('on', on);
    b.onclick = () => { b.disabled = true; press((on ? 'untrust/' : 'trust/') + n); setTimeout(readSecurity, 500); };
    row.append(b);
  });
  trustBox.append(note, row);
};
// Back on the owner page, for example after "Open in the app": the one-time link in it may be used up, so ask for
// a new one. Only then: every new link replaces the one before, so the page never asks while it is on the screen.
document.addEventListener('visibilitychange', () => {
  const a = document.getElementById('app');
  if (document.hidden || !a) return;
  fetch('/'+T+'/applink').then(r => r.json()).then(j => { if (j.link) a.href = j.link; }).catch(() => {});
});
"""


# Gesture drawings: a short loop of the touchpad (left) and of what the TV does (right), in the page's colours.
# The page shows them under Settings, Gestures, "How can I do it?"; docs/features.md shows the same drawings from
# docs/gestures/<name>.svg (the files add only the xmlns attribute; a test keeps them equal). A phone that asks for less
# motion gets one still frame.
def _kf(name, dur, frames, prop):
    return "@keyframes %s{%s}" % (name, "".join(f"{round(100 * t / dur, 1):g}%{{{prop(*v)}}}" for t, *v in frames))


def _gesture(n, title, dur, tv, finger, hl, still, extra="", css=""):
    move = lambda x, y, o=None: f"transform:translate({x}px,{y}px)" + ("" if o is None else f";opacity:{o}")
    if tv == "row":   # four tiles side by side, like a row of films
        items = "".join(f'<rect x="{176 + 28 * i}" y="58" width="22" height="34" rx="4" fill="#1d1d29"/>' for i in range(4))
        box = '<rect x="174" y="56" width="26" height="38" rx="6"'
    else:             # a long list
        items = "".join(f'<rect x="176" y="{22 + 11 * i}" width="106" height="8" rx="2" fill="#1d1d29"/>' for i in range(10))
        box = '<rect x="173" y="20" width="112" height="12" rx="3"'
    return (f'<svg viewBox="0 0 300 150" width="300" height="150" font-family="-apple-system,system-ui,sans-serif" '
            f'role="img" aria-label="{title}"><title>{title}</title><style>'
            f'.{n}f{{animation:{n}f {dur}s linear infinite}}.{n}h{{animation:{n}h {dur}s step-end infinite}}'
            + _kf(n + "f", dur, finger, move) + _kf(n + "h", dur, hl, move) + css
            + f'@media (prefers-reduced-motion:reduce){{.{n}f,.{n}h,.{n}x{{animation:none}}}}</style>'
            f'<defs><pattern id="{n}d" width="12" height="12" patternUnits="userSpaceOnUse">'
            '<circle cx="6" cy="6" r="1" fill="#2e2e3e"/></pattern></defs>'
            '<rect x="8" y="8" width="134" height="134" rx="20" fill="#14141c" stroke="#242431"/>'
            f'<rect x="8" y="8" width="134" height="134" rx="20" fill="url(#{n}d)"/>'
            '<circle cx="75" cy="75" r="15" fill="none" stroke="#2e2e3e" stroke-width="2"/>'
            '<path d="M148 75h12m-4-4 4 4-4 4" fill="none" stroke="#7d7d8c" stroke-width="1.5"/>'
            '<rect x="166" y="14" width="126" height="122" rx="10" fill="#0a0a0f" stroke="#3a3a46" stroke-width="2"/>'
            + items + f'{box} class="{n}h" style="{move(*still[1])}" fill="none" stroke="#6ea8ff" stroke-width="2"/>' + extra
            + f'<circle class="{n}f" style="{move(*still[0])}" cx="75" cy="75" r="13" fill="#6ea8ff" fill-opacity=".45" '
            'stroke="#6ea8ff" stroke-width="2"/></svg>')


def _steps(t0, dt, n, step, end, dur):   # the highlight: one row more every dt seconds, back to the top at `end`
    return [(0, 0, 0)] + [(t0 + dt * k, 0, step * k) for k in range(1, n + 1)] + [(end, 0, 0), (dur, 0, 0)]


GESTURES = {
    "swipe": _gesture("gsw", "Swipe: one step on the TV", 3, "row",
                      [(0, -28, 0, 0), (0.3, -28, 0, 1), (0.75, 28, 0, 1), (0.95, 28, 0, 0), (3, 28, 0, 0)],
                      [(0, 0, 0), (0.75, 28, 0), (2.8, 0, 0), (3, 0, 0)], ((28, 0, 1), (28, 0))),
    "tap": _gesture("gtp", "Tap: OK", 2.5, "row",
                    [(0, 0, 0, 0), (0.3, 0, 0, 1), (0.7, 0, 0, 1), (0.9, 0, 0, 0), (2.5, 0, 0, 0)],
                    [(0, 28, 0), (2.5, 28, 0)], ((0, 0, 1), (28, 0)),
                    '<circle class="gtpx" cx="75" cy="75" r="13" fill="none" stroke="#6ea8ff" stroke-width="2" style="opacity:0"/>'
                    '<rect class="gtpy" x="204" y="58" width="22" height="34" rx="4" fill="#6ea8ff" style="opacity:.6"/>',
                    '.gtpx{transform-box:fill-box;transform-origin:center;animation:gtpx 2.5s ease-out infinite}'
                    '.gtpy{animation:gtpy 2.5s linear infinite}'
                    '@keyframes gtpx{0%,14%{transform:scale(1);opacity:0}16%{transform:scale(1);opacity:.9}40%,100%{transform:scale(2.4);opacity:0}}'
                    '@keyframes gtpy{0%,16%{opacity:0}20%{opacity:.6}44%,100%{opacity:0}}'
                    '@media (prefers-reduced-motion:reduce){.gtpy{animation:none}}'),
    "hold": _gesture("ghd", "Hold pushed: the TV keeps scrolling", 4, "list",
                     [(0, 0, 0, 0), (0.3, 0, 0, 1), (0.7, 0, 36, 1), (3.2, 0, 36, 1), (3.45, 0, 36, 0), (4, 0, 36, 0)],
                     _steps(0.6, 0.3, 8, 11, 3.7, 4), ((0, 36, 1), (0, 88))),
    "flick": _gesture("gfj", f"Flick to jump {JUMP}: while holding, a quick flick back and return jumps {JUMP} rows", 5, "list",
                      [(0, 0, 0, 0), (0.3, 0, 0, 1), (0.7, 0, 36, 1), (1.7, 0, 36, 1), (1.85, 0, 10, 1), (2, 0, 36, 1),
                       (3.4, 0, 36, 1), (3.65, 0, 36, 0), (5, 0, 36, 0)],
                      [(0, 0, 0), (1, 0, 11), (1.35, 0, 22), (2, 0, 22 + 11 * JUMP), (2.5, 0, 33 + 11 * JUMP),
                       (3.9, 0, 0), (5, 0, 0)], ((0, 10, 1), (0, 22 + 11 * JUMP)),
                      f'<text class="gfjx" x="154" y="98" text-anchor="middle" font-size="12" font-weight="700" fill="#6ea8ff">+{JUMP}</text>',
                      '.gfjx{animation:gfjx 5s linear infinite}@keyframes gfjx{0%,39.8%{opacity:0}40%,56%{opacity:1}62%,100%{opacity:0}}'),
}


# The home-screen icon: the app's own picture (ios/mkicon.py 180, the size of an iPhone home screen), inside the page itself.
# A browser that finds no icon in the page may ask /favicon.ico or /apple-touch-icon.png, which the gate counts as a wrong secret;
# with the icon in the page it has no reason to, and the remote still shows nothing to a visitor without a secret.
HOME_ICON = "data:image/png;base64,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"


def page(tok, admin=False, app=""):
    """Build the whole page. `tok` is the secret the page will use for its own requests; `admin` adds the status panel
    and, when `app` is given, the one link of the page: "Open in the app" (see app_link).
    Every name written into the page comes from the tables in this file, never from a visitor."""
    def wip(html, off):
        """The same block, switched off and marked "Work in progress" when `off`: not tried on a real TV yet (trial.txt with
        "on" in it switches those on), or only for Android TV while the TV is an LG. The page looks the same for every TV.
        The key's own command goes too: `disabled` stops a click, but a phone still reports the finger landing (pointerdown),
        so until 3.4.1 a key that was off went on sending."""
        if not off:
            return html
        html = re.sub(r' onpointerdown="[^"]*"', "", html)
        html = re.sub("<button (?!class=q)", '<button disabled data-wip title="Work in progress" ', html.replace(" disabled", ""))
        html = html.replace("<h2 class=snd>Sound", "<h2 class=snd>Sound &middot; Work in progress")
        return re.sub(r"(<p id=\w+)>[^<]*</p>", r"\1 data-wip>Work in progress</p>", html)

    def key(name, cls="", word="", act=""):  # an icon and the word under it; it acts on touch-down, not on release, to feel instant
        act = f'onclick="{act}"' if act else f'onpointerdown="k(\'{name}\')"'   # with act: on click, for what opens or asks
        return f'<button class="ic {cls}" {act} aria-label="{word or name}">{ICONS[name]}<small>{word or name}</small></button>'

    apps = "".join(f'<button class=app style="--c:{colour}" onpointerdown="a(\'{name}\')">{name}</button>' for name, (_, colour) in APPS.items())
    sound = "".join(f'<button onclick="s(\'{name}\',this)">{name}</button>' for name in SND)  # a setting: on click, like the footer
    arrows = "".join(f'<i class="e {side}">{CHEV}</i>' for side in "udlr")
    digits = "".join(f'<button onpointerdown="k(\'{n}\')">{n}</button>' for n in "1234567890")
    dpad = "".join(f'<button class=g{cls} onpointerdown="k(\'{name}\')" aria-label="{name}">{"OK" if name == "OK" else CHEV}</button>'
                   for cls, name in zip("ulord", ("Up", "Left", "OK", "Right", "Down")))
    layouts = "".join(f'<button data-l="{cls}" onclick="lay(\'{cls}\')">{name}</button>' for cls, name in LAYOUTS)
    body = (
        '<div id=lnk hidden><span></span><button onpointerdown="reconnectTv()">Reconnect TV</button>'
        + ('<button id=mv hidden onclick="moveTv()">Use the new address</button>' if admin else "") + '</div>'
        '<div class=scr><main>'
        f'<section class=apps>{apps}</section>'
        f'<section class=num>{digits}</section>'
        f'<section class=pad id=pad role=application aria-label="Touchpad: swipe to move, tap to select">{arrows}<i class=ring></i><i class=ghost></i></section>'
        f'<section class=dp>{dpad}</section>'
        f'<section class=nav>{key("Back")}{key("Home")}{key("Menu")}'
        f'{key("Keyboard", act="kbOpen()")}{wip(key("Audio", word="Language"), WEBOS)}</section>'
        '<section class=dock>'
        f'<div class=pill>{key("Vol+", "v")}<div id=vol role=slider aria-label="Volume: drag up or down"><i></i><b>--</b></div>{key("Mute")}{key("Vol-", "v")}</div>'
        f'<div class=mid>{key("Power", "pw", word="Standby", act="standby()")}{wip(key("Play/Pause"), WEBOS)}{key("Input")}</div>'
        f'<div class=pill>{key("Ch+")}{key("Ch-")}</div>'
        '</section>'
        + wip(f'<h2 class=snd>Sound</h2><section class="seg snd">{sound}</section>', WEBOS)
        + '</main>'
        f'<div class=more aria-label="Settings below" onclick="document.querySelector(\'footer\').scrollIntoView()">{CHEV}</div>'
        '</div><i id=sv></i>'
        # The keyboard panel: at the top of the screen, so the phone's own keyboard below does not cover it.
        '<div id=kb hidden role=dialog aria-label="Type on the TV">'
        f'<input id=kbt maxlength={TYPE_MAX} autocomplete=off autocorrect=off autocapitalize=off spellcheck=false '
        'enterkeyhint=search placeholder="Type here, the TV follows" aria-label="Text for the search on the TV">'
        '<div class=kbr>' + "".join(f'<button class=k{c} onpointerdown="kbKey(\'{n}\')" aria-label="{n}">{CHEV}</button>'
                                    for c, n in zip("ludr", ("Left", "Up", "Down", "Right")))
        + '<button onpointerdown="kbKey(\'OK\')">OK</button>'
        f'<button onpointerdown="kbKey(\'Back\')" aria-label="Back">{ICONS["Back"]}</button></div>'
        '<div class="kbr kb3"><button onpointerdown="kbClear()">Clear</button><button onpointerdown="kbEnter()">Search</button>'
        '<button onpointerdown="kbClose()">Done</button></div>'
        f'<p id=kbn>Open the search on the TV first. Letters, numbers and spaces, up to {TYPE_MAX}; accents become plain '
        'letters. Nothing you type is kept, on this page or on the remote.</p></div>'
        # Below the remote every button acts on click, not on the first touch: a scroll that starts on a switch must not flip it.
        f'<footer><h2 id=tvn></h2><h2>Layout</h2><section class=seg id=lay>{layouts}</section>'
        '<h2 class=hd>Hand</h2><section class="seg hd" id=hnd><button data-h=r onclick="hand(false)">Right hand</button>'
        '<button data-h=l onclick="hand(true)">Left hand</button></section>'
        + wip('<h2>Gestures</h2><section class=seg id=gst><button data-g=0 onclick="gest(0)">Off</button>'
        f'<button data-g=1 onclick="gest(1)">Flick to jump {JUMP}</button></section>'
        '<p id=gsh>Hold the touchpad pushed to one side; a quick flick the other way and back moves '
        f'{JUMP} steps at once. Off: the touchpad works as always.</p>', not TRIAL)
        + '<details id=how><summary><b>?</b>How can I do it?</summary>'
        f'<figure>{GESTURES["swipe"]}<figcaption><b>Swipe</b> one way: one step on the TV.</figcaption></figure>'
        f'<figure>{GESTURES["tap"]}<figcaption><b>Tap</b> the touchpad: OK.</figcaption></figure>'
        f'<figure>{GESTURES["hold"]}<figcaption><b>Hold</b> the finger pushed: the TV keeps scrolling, faster the further '
        'it is pushed.</figcaption></figure>'
        f'<figure>{GESTURES["flick"]}<figcaption><b>Flick to jump {JUMP}</b> ({"switch it on above" if TRIAL else "work in progress"}): while holding, a quick '
        f'flick the other way and back moves {JUMP} steps at once.</figcaption></figure>'
        '<p>The full guide is on GitHub, github.com/sga95/tv-remote, docs/features.md, section "A touchpad replaces the arrow '
        'keys". Written out, not linked: the remote\'s page holds no address outside your home.</p></details>'
        + wip('<h2>Song</h2><p id=sng>Asking the remote...</p>'
        '<section class="sw act"><button id=sngb disabled onclick="whatSong()">What\'s playing?</button><button class=q onclick="help(\'sngb\',this)" aria-label="What What\'s playing does">?</button></section><p class=hlp hidden></p>'
        + ('<section class=seg id=sngs><span class=sw><button id=sngo disabled onclick="songSwitch()">Song finder</button><button class=q onclick="help(\'sngo\',this)" aria-label="What Song finder does">?</button></span></section><p class=hlp hidden></p>' if admin else ""), not TRIAL or WEBOS)
        + wip('<h2>Privacy</h2><p id=pvt>Asking the TV...</p>'
        '<section class=seg id=prv><span class=sw><button id=mic disabled onclick="priv(\'mic\')">Microphone</button><button class=q onclick="help(\'mic\',this)" aria-label="What Microphone does">?</button></span>'
        '<span class=sw><button id=cam disabled onclick="priv(\'cam\')">Camera</button><button class=q onclick="help(\'cam\',this)" aria-label="What Camera does">?</button></span></section>'
        '<p class=hlp hidden></p>'
        '<section class="sw act"><button id=rev onclick="revoke(this)">Revoke all permissions</button><button class=q onclick="help(\'rev\',this)" aria-label="What Revoke all permissions does">?</button></section><p class=hlp hidden></p>'
        '<h2>Security</h2><p id=sct>Asking the TV...</p>'
        '<section class=seg id=secb><span class=sw><button id=cast disabled onclick="secure(\'cast\')">Cast</button><button class=q onclick="help(\'cast\',this)" aria-label="What Cast does">?</button></span>'
        '<span class=sw><button id=adl disabled onclick="secure(\'ads\')">Ad limit request</button><button class=q onclick="help(\'adl\',this)" aria-label="What Ad limit request does">?</button></span>'
        '<span class=sw><button id=ext disabled onclick="secure(\'unused\')">Unused services</button><button class=q onclick="help(\'ext\',this)" aria-label="What Unused services does">?</button></span>'
        '<span class=sw><button id=kex disabled onclick="secure(\'keys\')">Key expiry</button><button class=q onclick="help(\'kex\',this)" aria-label="What Key expiry does">?</button></span>'
        '<span class=sw><button id=btb disabled onclick="secure(\'bt\')">Bluetooth</button><button class=q onclick="help(\'btb\',this)" aria-label="What Bluetooth does">?</button></span></section>'
        '<p class=hlp hidden></p>', WEBOS)
        + '<h2>Known flaws</h2><div id=cvt>Asking the TV...</div>'
        + wip('<h2>Optimize TV</h2><p id=opt>Asking the TV...</p>'
        '<section class="sw act"><button id=tunebtn disabled onclick="tune(this)">Optimize now</button><button class=q onclick="help(\'tunebtn\',this)" aria-label="What Optimize now does">?</button></section><p class=hlp hidden></p>'
        '<section class="sw act"><button id=rst onclick="restart(this)">Clean restart</button><button class=q onclick="help(\'rst\',this)" aria-label="What Clean restart does">?</button></section><p class=hlp hidden></p>'
        '<section class="sw act"><button id=offb onclick="shutdown(this)">Turn off completely</button><button class=q onclick="help(\'offb\',this)" aria-label="What Turn off completely does">?</button></section><p class=hlp hidden></p>', WEBOS)
        + (f'<a id=app href="{app}">Open in the app</a>' if admin and app else "")
        + ("<pre id=st></pre>" if admin else "")
        + (f'<p id=ver>tv-remote {VERSION} {CHANNEL}</p>' if VERSION else "") + '</footer>'
        f'<dialog id=sure role=alertdialog aria-labelledby=surt aria-describedby=surp><div><i>{ICONS["Power"]}{ICONS["!"]}</i><b id=surt></b><p id=surp></p>'
        '<section><button onclick="reply(false)">Cancel</button><button onclick="reply(true)"></button></section></div></dialog>')
    script = JS.replace("@TOK@", tok).replace("@TYPE_MAX@", str(TYPE_MAX)).replace("@LIMITS@", json.dumps(VOL_LIMITS)) + (STATS_JS if admin else "")
    return ('<!doctype html><html' + (" class=lg" if WEBOS else "") + '><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<meta name=color-scheme content=dark><meta name=theme-color content="#0a0a0f"><meta name=apple-mobile-web-app-capable content=yes>'
            f'<link rel=apple-touch-icon href="{HOME_ICON}"><link rel=icon href="{HOME_ICON}">'
            f'<title>SGA SecRemote</title><style>{CSS}</style></head><body>{body}<script>{script}</script></body></html>')


# ============================================================ 7. Web server
# Sent with every answer. In short: keep nothing, load nothing from elsewhere, never show this page inside another.
HEADERS = (
    ("Cache-Control", "no-store"),
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),  # the secret is in the address: never pass the address on
    ("X-Frame-Options", "DENY"),
    ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:; "
                                "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"),
    ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
    ("Cross-Origin-Resource-Policy", "same-origin"),
)


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # keeps the connection open: one encrypted handshake per session, not per tap
    timeout = 30                   # an idle connection gives its thread back after 30 s

    def setup(self):
        """The encrypted handshake runs here, in this connection's own thread and under its 30 s limit. Done while
        accepting, one device that connects and sends nothing would hold up every other phone."""
        super().setup()
        self.connection.do_handshake()

    def reply(self, code, body=b"", ctype="text/html; charset=utf-8", cookie="", location=""):
        self.send_response(code)
        if location:  # only the QR code's way to the owner page uses it
            self.send_header("Location", location)
        if cookie:  # pairing: 90 days, sent over TLS only, hidden from page scripts, never sent from other sites
            self.send_header("Set-Cookie", f"dev={cookie}; Max-Age=7776000; Path=/; Secure; HttpOnly; SameSite=Strict")
        for name, value in (("Content-Type", ctype), ("Content-Length", str(len(body)))) + HEADERS:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def allowed(self, path, may_pair=False):
        """The gate every request passes. Returns the part of the address after the secret, or None (= answer 404).
        Also sets self.admin and self.ticket. A refusal looks the same whatever the reason, so it reveals nothing."""
        self.ticket = self.qr = False
        ip = self.client_address[0]
        if not ipaddress.ip_address(ip).is_private:  # home-network addresses only
            ev("INBOUND from non-LAN address", ip)
            return None
        secret, _, rest = path.lstrip("/").partition("/")
        # Both comparisons always run, each in constant time: the answer time does not tell which secret was closer.
        user = hmac.compare_digest(secret.encode(), TOKEN.encode())
        admin = hmac.compare_digest(secret.encode(), ADMIN.encode())
        ticket, end = TICKETS.get(ip, ("", 0))
        by_ticket = hmac.compare_digest(secret.encode(), ticket.encode()) and ticket != "" and time.time() < end
        # Sent by another web page? A site the phone visits can make its browser send requests here (an image, a form),
        # and the browser marks them: Sec-Fetch-Site cross-site or same-site, or an Origin that is not this server. Their
        # wrong secrets are refused but counted apart from the address's own, so no web page can lock the remote out on a
        # phone: they can lock out only requests marked the same way. A program can forge the marks, so they get a count
        # of their own rather than none: five more guesses, not unlimited ones.
        host, port = self.server.server_address[:2]
        origin = self.headers.get("Origin")
        other = self.headers.get("Sec-Fetch-Site") in ("cross-site", "same-site") or (bool(origin) and origin != "https://%s:%d" % (host, port))
        key = ip + " other site" if other else ip
        # The wrong-secret count has three states: clean (no entry), counting (1 to 4, forgotten 5 minutes after the last
        # wrong secret) and locked (5, refused until 5 minutes have passed). Time alone moves it back to clean.
        # Checked and counted in one step, under the lock: each request takes its place in the count before its secret is
        # looked at, and a right secret clears the count again. So of 40 wrong secrets sent at the same moment, five are
        # looked at and the other 35 are refused unread.
        with FAILS_LOCK:
            count, until = FAILS.get(key, (0, 0))
            if time.time() >= until:
                count = 0  # the last wrong secret is older than 5 minutes: start counting afresh
            if count < 5:
                if len(FAILS) > 1000:
                    FAILS.clear()  # a flood of addresses must not grow memory without limit
                FAILS[key] = (count + 1, time.time() + 300)
        if count >= 5 and not (admin and cookie_ok(self.headers)):
            # 5 wrong secrets = locked for 5 minutes, for every secret: a locked address could otherwise go on guessing
            # the owner secret. Only a phone already paired gets in with it, so the owner is never locked out at home.
            ev("request while locked out", ip)
            return None
        # The app pairing: the ticket this very address was given, once, and only as a GET of the bare address.
        if by_ticket and may_pair and rest == "" and take_ticket(ip, ticket, end):
            self.admin, self.ticket = False, True
            with FAILS_LOCK:
                FAILS.pop(key, None)
            # Counted and recorded for the owner panel, so a pairing the owner did not make stands out.
            # The count stays when later records push this one out of the list.
            ST["paired"] += 1
            ST["last_pair"] = time.strftime("%H:%M:%S ") + ip
            ev("app paired with a ticket", ip)
            return rest
        # The QR code of setup.py --pair: once, within 10 minutes, only as a GET of the bare address.
        if may_pair and rest == "" and secret and not (user or admin or by_ticket) and take_pair_code(secret):
            self.admin, self.qr = False, True
            with FAILS_LOCK:
                FAILS.pop(key, None)
            ST["last_pair"] = time.strftime("%H:%M:%S ") + ip
            ev("phone paired with the QR code", ip)  # in the owner panel, so a pairing the owner did not make stands out
            if WEBOS:
                lg_note("SGA SecRemote: a phone was paired")  # and on the TV's screen
            return rest
        if admin or (user and cookie_ok(self.headers)):  # the plain remote also needs a paired phone
            self.admin = admin
            with FAILS_LOCK:
                FAILS.pop(key, None)
            return rest
        # Refused: already counted above, before the secret was looked at.
        locked = count + 1 == 5
        ST["bad"] += 1
        ST["locks"] += locked
        ST["last_bad"] = time.strftime("%H:%M:%S ") + ip
        what = "right token, device not paired" if user else "wrong token"
        ev(what + (" from another web page" if other else ""), ip + (" -> LOCKED 5 min" if locked else ""))
        return None

    def do_GET(self):
        """GET only reads: the page, the volume level, the owner's status numbers."""
        stop = stopped()
        rest = self.allowed(self.path, may_pair=not stop)  # no phone is paired during a stop: its code stays good for later
        if stop and rest is not None:  # who may not come in gets the same 404 as always, below
            if _lg:
                let_go()
            if rest == "":
                self.reply(200, STOP_PAGE)  # 200: at any other answer the phone apps show their own screen instead of this page
            else:
                self.reply(503, b"stopped", "text/plain")
        elif rest == "" and self.qr:  # the QR code: on to the owner page, which pairs this phone
            self.reply(303, location="/" + ADMIN)
        elif rest == "" and self.ticket:  # the app, pairing: it gets the cookie and nothing to read, then loads the plain remote
            self.reply(200, b"<!doctype html><title>Paired</title>", cookie="" if cookie_ok(self.headers) else new_device())
        elif rest == "":
            cookie = ""
            if self.admin and not cookie_ok(self.headers):  # the owner address on a new phone: pair it
                cookie = new_device()
            android = "Android" in self.headers.get("User-Agent", "")
            link = app_link(self.server.server_address, new_ticket(self.client_address[0]), android) if self.admin and PIN else ""
            self.reply(200, page(ADMIN if self.admin else TOKEN, self.admin, link).encode("utf-8"), cookie=cookie)
        elif WEBOS and rest == "vol":
            self.reply(200, json.dumps(lg_vol()).encode(), "application/json")
        elif WEBOS and rest in ("privacy", "security", "song", "kb"):  # adb only: an LG TV is not asked
            self.reply(200, b"{}", "application/json")
        elif WEBOS and rest in ("tv", "health"):
            self.reply(200, json.dumps(lg_profile() if rest == "tv" else lg_health()).encode(), "application/json")
        elif rest == "vol":
            self.reply(200, json.dumps(vol_get()).encode(), "application/json")
        elif rest == "tv":
            self.reply(200, json.dumps(profile()).encode(), "application/json")
        elif rest == "privacy":
            self.reply(200, json.dumps(privacy()).encode(), "application/json")
        elif rest == "security":
            self.reply(200, json.dumps(security()).encode(), "application/json")
        elif rest == "song":
            self.reply(200, json.dumps(song()).encode(), "application/json")
        elif rest == "kb":  # the keyboard panel opened: does the app on screen take the text as its search link?
            self.reply(200, json.dumps({"find": bool(front_find()[1])}).encode(), "application/json")
        elif rest == "health":
            self.reply(200, json.dumps(health()).encode(), "application/json")
        elif rest == "link":  # the owner page also gets the address where the TV may be now, to confirm it
            moved = {"moved": MOVED.split(":")[0]} if self.admin and MOVED else {}
            self.reply(200, json.dumps({"state": link_state(), **moved}).encode(), "application/json")
        elif rest == "stats" and self.admin:
            self.reply(200, json.dumps(stats()).encode(), "application/json")
        elif rest == "applink" and self.admin and PIN:  # the owner page back on the screen: its link was used, a new one
            link = app_link(self.server.server_address, new_ticket(self.client_address[0]), "Android" in self.headers.get("User-Agent", ""))
            self.reply(200, json.dumps({"link": link}).encode(), "application/json")
        else:
            self.reply(404)

    def do_POST(self):
        """POST acts: /<secret>/<kind>/<name>. The name only selects an entry of a table; unknown = 404."""
        if self.headers.get("Content-Length", "0") != "0":
            self.close_connection = True  # a body is never read, so a connection that sent one is not reused
        kind, _, name = (self.allowed(self.path) or "").partition("/")
        name = unquote(name)
        if kind and stopped():
            return self.reply(503, b"stopped", "text/plain")
        if WEBOS:  # an LG TV: the keys of LG_KEYS and nothing else; no command line exists on this way in
            if kind == "link" and name == "reconnect":
                reconnect()
                return self.reply(200, b"ok", "text/plain")
            done = lg_do(kind, name)
            if done is None:
                return self.reply(404)
            return self.reply(200, b"ok", "text/plain") if done else self.reply(503, b"not sent", "text/plain")
        if kind == "key" and name in KEYS:
            cmd = "input keyevent " + KEYS[name]
        elif kind == "app" and name in APPS:
            cmd = launch(name)
        elif kind == "vol" and name in VSTEP:
            cmd = VSTEP[name]
        elif kind == "jump" and name in JUMPS:
            cmd = JUMPS[name]
        elif kind == "type" and TYPE_OK.fullmatch(name):
            cmd = "input text " + name.replace(" ", "%s")
        elif kind == "del" and name in DELS:
            cmd = DELS[name]
        elif kind == "find" and TYPE_OK.fullmatch(name):
            pkg, link = front_find()
            if not link:  # that app is no longer on screen: nothing is sent
                return self.reply(404)
            cmd = WAKE + "am start -a android.intent.action.VIEW -d '" + link + name.replace(" ", "+") + "' -p " + pkg
        elif kind == "snd" and name in SND:
            cmd = SND[name]
        elif kind == "priv" and name in PRIV:
            cmd = PRIV[name]
        elif kind == "sec" and name in SEC:
            cmd = SEC[name]
        elif kind == "tune" and name in TUNE:
            cmd = TUNE[name]
        elif kind in ("trust", "untrust") and self.admin and PKG.fullmatch(name) and (name in FLAGGED or name in trusted()):
            set_trust(name, kind == "trust")  # a file next to the script; nothing is sent to the TV
            ev("app trusted by the owner" if kind == "trust" else "app no longer trusted", name)
            return self.reply(200, b"ok", "text/plain")
        elif kind == "song" and name in ("on", "off") and self.admin:  # the song finder: only the owner switches it
            with open(SONG_FILE, "w", encoding="utf-8") as f:
                f.write(name)
            ev("song finder switched " + name + " by the owner", "")
            return self.reply(200, b"ok", "text/plain")
        elif kind == "link" and name == "reconnect":
            reconnect()
            return self.reply(200, b"ok", "text/plain")
        elif kind == "link" and name == "move" and self.admin and MOVED:  # the owner confirmed the TV's new address
            move_tv(MOVED)
            return self.reply(200, b"ok", "text/plain")
        else:
            return self.reply(404)
        if tv(cmd, tap=True) is False:  # dropped: never answered "ok", and never kept as a choice the TV would then seem to undo
            return self.reply(503, b"not sent", "text/plain")
        if name.startswith("keys/"):  # remember the choice: applied again at each start (see KEY_EXPIRY)
            with open(KEYS_FILE, "w", encoding="utf-8") as f:
                f.write(name[5:])
        elif kind == "sec" and name.split("/")[0] in ("unused", "bt"):  # kept: set again if the TV undoes it (see keep_choices)
            save_choice(name)
        self.reply(200, b"ok", "text/plain")

    def log_message(self, *a):
        pass  # the secret is part of the address, so requests are never logged


class S(ThreadingHTTPServer):
    allow_reuse_address = False  # on Windows the opposite would let a second program share the port and answer for us

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], OSError):  # a phone closing or timing out is normal: stay silent
            super().handle_error(request, client_address)


# ============================================================ 8. Start
if __name__ == "__main__":
    connected = ""
    if stopped():
        connected = "STOPPED FOR SECURITY: nothing is sent to the TV until stop.txt is taken away."
    elif WEBOS:  # an LG TV: no adb, nothing kept or watched on the TV; the link opens here or on the first tap
        connected = "LG TV: link open." if lg(()) else "LG TV: no link yet (is the TV on, and LG Connect Apps on?). It is tried again on the first tap."
        if _lg:
            lg_note("SGA SecRemote is on")
    else:
        connected = begin("when the remote started")
    if not WEBOS:
        threading.Thread(target=keep_linked, daemon=True).start()
    while True:
        try:
            ip = lan_ip()
            break
        except OSError:  # no network yet (started at logon, before Wi-Fi): wait, since stopping here would never recover
            time.sleep(5)
    if WEBOS:  # an LG TV: one short block to read, the same shape as the setup's screen above it
        f = lg_facts()
        print(f"\n   REMOTE ON      {('LG ' + str(f.get('modelName', 'TV'))).strip()}, webOS {f.get('deviceOSReleaseVersion', '?')}" if f
              else "\n   REMOTE ON      " + (connected if stopped() else "the TV does not answer yet (is it on, with LG Connect Apps on?): tried again on the first tap"))
        print(f"   Phone          https://{ip}:{PORT}/{TOKEN}\n   Owner panel    https://{ip}:{PORT}/{ADMIN}")
        print("   Paired phones  " + (str(len(DEVS)) if DEVS else "none yet: scan the square above"))
        print("   Stop           close this window, or press Ctrl+C\n")
        print("   The two links are secrets: never photograph or share them.\n", flush=True)
    else:
        print(connected, f"\nOpen on phone: https://{ip}:{PORT}/{TOKEN}\nOwner panel (remote + status): https://{ip}:{PORT}/{ADMIN}", flush=True)
    if not DEVS and not WEBOS:
        print("No phone is paired yet. Easiest: in a second window, in this folder, run  python setup.py --pair  and point the "
              "phone's camera at the code (python3 on macOS and Linux).", flush=True)
    if sys.platform == "win32":  # the watch reads tasklist and netstat, which exist on Windows only
        threading.Thread(target=watch, daemon=True).start()
    cert, key = os.path.join(_dir, "cert.pem"), os.path.join(_dir, "key.pem")
    if not (os.path.exists(cert) and os.path.exists(key)):
        sys.exit("cert.pem and key.pem are missing: the remote never serves plain HTTP")
    close_to_others(key)  # the private key of the certificate: this user only, as the secrets
    PIN = cert_pin(open(cert).read())  # read once: this is the certificate served until the next start
    srv = S((ip, PORT), H)  # bound to the home-network address only, never to every address
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(cert, key)
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True, do_handshake_on_connect=False)  # see H.setup
    if not WEBOS:
        print("TLS on: use https://", flush=True)
    srv.serve_forever()
