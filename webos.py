# SPDX-License-Identifier: AGPL-3.0-or-later
"""First connection to an LG webOS TV. Run: python webos.py   (or: python webos.py <TV address>)

With no address it looks for the LG TV on the home network by itself (UPnP, as a phone finds a TV; if the TV
does not answer that, by trying its two ports at each address of this computer's own range) and connects to it.

LG TVs have no adb, so this is a different way in: the TV's own "second screen" service (SSAP), a WebSocket on port
3001 (TLS) or 3000 (plain, older firmware). The first time, the TV shows "Allow this device?": press OK with the TV's
remote. The TV then gives a client key, saved in webos_key.txt next to this script (owner-only), so the next connection
asks nothing. To check the link works it reads the TV's model and software version and shows a short note on the TV.

Care taken, because the key lets its holder drive the TV: it only talks to home addresses (192.168.x, 10.x,
172.16-31.x), never to the internet; the saved key goes back only to the address and port that gave it, and over TLS
only to the same certificate; what the TV sends is size-limited, time-limited and never shown raw. The security
review, with what stays open, is in docs/lg-webos.md.

It connects with TLS (port 3001). A TV that only answers on the plain port is not spoken to unless you say so:
python webos.py --plain. It first asks the TV for one permission only, the note on the screen, without LG's signed
request; only if the TV does not take that, it says so and sends LG's standard request, which carries wider permissions.
python webos.py --forget  deletes the key and the TV's address from this computer.

The first connection and that test page are here, and the link the real remote (remote_fast.py) uses for an LG TV:
Keys, CALLS, FLAWS. --remote --all asks the TV for the wider key that remote uses for apps, volume level and text. Standard library only. It changes
nothing on the TV. It never prints the key, and of an address only its last number, so its output can be shared when
asking for help. When it cannot connect it says why: what answers at that address, and whether an LG TV answers at all.
python webos.py --remote  goes one step further, as a test: after the TV allowed it, ten buttons (arrows, OK, back,
home, volume, mute) on a page that only this computer can open. python webos.py --again  forgets the saved key and
asks the TV again. Copy-and-paste commands: docs/lg-webos.md."""
import base64, hashlib, ipaddress, json, os, re, secrets, select, socket, ssl, struct, sys, time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import unquote, urlsplit

D = os.path.dirname(os.path.abspath(__file__))
QUIET = False  # True: enter() and register() say nothing but a refusal (a program with its own screen sets it)


def note(*a, **k):
    """A line for the person at the terminal, unless QUIET."""
    if not QUIET:
        print(*a, **k)


KEY_FILE = os.path.join(D, "webos_key.txt")
TV_FILE = os.path.join(D, "tv_webos.txt")
PORTS = ((3001, True), (3000, False))  # TLS first; webOS 3 sets that never got the TLS port answer only on 3000
WAIT = 60  # seconds to press OK on the TV
QUICK, HELLO = 8, 4  # seconds a TV gets to say it is showing the prompt, and to say what it is
MAX_HEAD, MAX_FRAME = 16384, 1 << 20  # the most a TV may send as answer headers and as one message: more is refused
KEY_OK = re.compile(r"[0-9A-Za-z]{8,128}")  # a client key as TVs give it (32 hex letters): nothing else is saved
# The only addresses this ever talks to. Written out rather than asked to the ipaddress module, whose "is_private"
# was wrong for some ranges before Python 3.12.4 (CVE-2024-4032).
HOME = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]


def at_home(address):
    """True for a plain IPv4 address of a home network: not a name, not a public address, not IPv6."""
    try:
        a = ipaddress.IPv4Address(address)
    except ValueError:
        return False
    return any(a in n for n in HOME)


def clean(text, most=120):
    """What the TV (or something that pretends to be it) said, safe to print: no control characters, not too long."""
    return "".join(c if " " <= c <= "~" else "?" for c in str(text))[:most]


def write_private(f, text):
    """Write a file that only this user can read (Linux and macOS; on Windows the folder's own rights apply)."""
    with os.fdopen(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as out:
        out.write(text)
    if os.name != "nt":
        os.chmod(f, 0o600)  # a file that was already there keeps its old rights under os.open
SSDP = ("239.255.255.250", 1900)  # where UPnP devices of the home network listen
# The VPN can stay on: the link to the TV never leaves the home network, the VPN only has to let that through.
VPN_HINT = "a VPN on this computer must allow the local network (NordVPN: Settings > VPN connection > Stay invisible on LAN: Off)"

# The pairing manifest every open-source webOS remote sends (LG's own test signature, public since 2014).
# Copied from aiowebostv (Apache-2.0), aiowebostv/handshake.py. Without it newer firmware refuses the prompt.
SIGNATURE = ("eyJhbGdvcml0aG0iOiJSU0EtU0hBMjU2Iiwia2V5SWQiOiJ0ZXN0LXNpZ25pbmctY2VydCIsInNpZ25hdHVyZVZlcnNpb24iOjF9"
             ".hrVRgjCwXVvE2OOSpDZ58hR+59aFNwYDyjQgKk3auukd7pcegmE2CzPCa0bJ0ZsRAcKkCTJrWo5iDzNhMBWRyaMOv5zWSrthlf7G1"
             "28qvIlpMT0YNY+n/FaOHE73uLrS/g7swl3/qH/BGFG2Hu4RlL48eb3lLKqTt2xKHdCs6Cd4RMfJPYnzgvI4BNrFUKsjkcu+WD4OO2A"
             "27Pq1n50cMchmcaXadJhGrOqH5YmHdOCj5NSHzJYrsW0HPlpuAx/ECMeIZYDh6RMqaFM2DXzdKX9NmmyqzJ3o/0lkk/N97gfVRLW5h"
             "A29yeAwaCViZNCP8iC9aO0q9fQojoa7NQnAtw==")
SMALL = {"manifestVersion": 1, "appVersion": "1.1", "permissions": ["WRITE_NOTIFICATION_TOAST"]}  # asked first: nothing signed, one permission
MANIFEST = {
    "appVersion": "1.1", "manifestVersion": 1,
    # Only what the first connection uses: the note on the TV. Other remotes ask here for 27 permissions (sound,
    # power, apps, input); none is needed yet. The "signed" list below cannot be shortened: LG signed it as it is.
    "permissions": ["WRITE_NOTIFICATION_TOAST"],
    "signatures": [{"signature": SIGNATURE, "signatureVersion": 1}],
    "signed": {
        "appId": "com.lge.test", "created": "20140509",
        "localizedAppNames": {"": "LG Remote App", "ko-KR": "리모컨 앱", "zxx-XX": "ЛГ Rэмotэ AПП"},
        "localizedVendorNames": {"": "LG Electronics"},
        "permissions": ["TEST_SECURE", "CONTROL_INPUT_TEXT", "CONTROL_MOUSE_AND_KEYBOARD", "READ_INSTALLED_APPS",
                        "READ_LGE_SDX", "READ_NOTIFICATIONS", "SEARCH", "WRITE_SETTINGS", "WRITE_NOTIFICATION_ALERT",
                        "CONTROL_POWER", "READ_CURRENT_CHANNEL", "READ_RUNNING_APPS", "READ_UPDATE_INFO",
                        "UPDATE_FROM_REMOTE_APP", "READ_LGE_TV_INPUT_EVENTS", "READ_TV_CURRENT_TIME"],
        "serial": "2f930e2d2cfe083771f68e4fe7bb07", "vendorId": "com.lge"}}


# For the buttons (python webos.py --remote): what the TV asks for before it gives its "pointer" socket, where remotes
# send key presses. Still no power, no apps, no settings, no text. First unsigned, then inside LG's signed request.
KEYS = ["WRITE_NOTIFICATION_TOAST", "CONTROL_MOUSE_AND_KEYBOARD", "CONTROL_INPUT_JOYSTICK"]
# For the whole remote (python webos.py --remote --all): the keys, and what the TV's own calls need to list and open
# the installed apps, read the volume level and type text in a search field. Still no power call and no settings.
FULL = KEYS + ["READ_INSTALLED_APPS", "LAUNCH", "CONTROL_AUDIO", "CONTROL_INPUT_TEXT"]
MANIFESTS = {"small": SMALL, "signed": MANIFEST, "keys": dict(SMALL, permissions=KEYS),
             "signedkeys": dict(MANIFEST, permissions=KEYS), "full": dict(SMALL, permissions=FULL),
             "signedfull": dict(MANIFEST, permissions=FULL)}
# The only calls made to the TV besides the key presses, by name. Nothing else can be asked of it from the remote.
CALLS = {"volume": "ssap://audio/getVolume", "apps": "ssap://com.webos.applicationManager/listLaunchPoints",
         "launch": "ssap://system.launcher/launch", "text": "ssap://com.webos.service.ime/insertText",
         "delete": "ssap://com.webos.service.ime/deleteCharacters", "enter": "ssap://com.webos.service.ime/sendEnterKey",
         "note": "ssap://system.notifications/createToast"}
ASKED = {"small": "only the note on the screen.",
         "signed": "LG's standard signed set (wide: it includes power, text input and settings).",
         "keys": "the note on the screen and the buttons of a remote (pointer and keys). No power, apps or settings.",
         "signedkeys": "the buttons of a remote, inside LG's standard signed set (wide: it includes power, text "
                       "input and settings).",
         "full": "the note, the buttons of a remote, the list of installed apps and opening one, the volume level, "
                 "typing text. No power call, no settings.",
         "signedfull": "the buttons, apps, volume and text, inside LG's standard signed set (wide: it includes power "
                       "and settings)."}
# The only buttons the page can press: label -> the name the TV knows. Anything else is refused before the TV.
BUTTONS = {"up": "UP", "down": "DOWN", "left": "LEFT", "right": "RIGHT", "ok": "ENTER", "back": "BACK", "home": "HOME",
           "vol+": "VOLUMEUP", "vol-": "VOLUMEDOWN", "mute": "MUTE"}
PLAIN_STOP = ("this TV answers only on port 3000, where nothing is encrypted{why}. The key it gives would cross the home "
              "network in clear: someone already on that Wi-Fi who listens could take it and drive the TV. Nothing was "
              "sent. To accept that on a home network you trust, run again with --plain.")


# The two read-only questions about the TV itself, and the only answers that are shown: model and software version.
INFO = ("ssap://com.webos.service.update/getCurrentSWInformation", "ssap://system/getSystemInfo")
SHOWN = ("modelName", "model_name", "product_name", "major_ver", "minor_ver", "sdkVersion")

# Known flaws of the service this script talks to (LG Connect Apps, ports 3000 and 3001), with the webOS versions their
# finders confirmed them on. Nothing here is tried on the TV: the list is only compared with the version the TV states.
# Sources: Bitdefender Labs, "Vulnerabilities identified in LG WebOS" (LG's fixes are dated 2024-03-22),
# and the SSD advisory of 2026-10-12 for the chain shown at TyphoonPWN 2026.
FLAWS = (
    ("CVE-2023-6317", "a device on the home network makes itself a trusted remote without the question on the TV",
     ("4.9.7", "5.5.0", "6.3.3", "7.3.1"), "fixed by LG on 2024-03-22"),
    ("CVE-2023-6318", "after that, commands as root (the service that sends reports to LG)",
     ("5.5.0", "6.3.3", "7.3.1"), "fixed by LG on 2024-03-22"),
    ("CVE-2023-6319", "after that, commands as root (the lyrics file of a song)",
     ("4.9.7", "5.5.0", "6.3.3", "7.3.1"), "fixed by LG on 2024-03-22"),
    ("CVE-2023-6320", "after that, commands as the system's message bus user (a network setting)",
     ("5.5.0", "6.3.3"), "fixed by LG on 2024-03-22"),
    ("TyphoonPWN 2026 (no CVE number)", "pairing on port 3001 without the question, then commands as root",
     ("7.5.7",), "published 2026-10-12; no fix known here"),
)


def flaws(release):
    """FLAWS compared with the version a TV states ("3.4.3"), as [{"id", "what", "on", "fix", "state"}, ...].
    state: "listed" when a version of the same webOS generation was confirmed by the finder, "untested" otherwise.
    Untested is not safe: the finders did not try that generation, and nobody tries anything here either."""
    major = release.split(".")[0] if release else ""
    return [{"id": i, "what": what, "on": ", ".join(on), "fix": fix,
             "state": "listed" if major and major in {v.split(".")[0] for v in on} else "untested"}
            for i, what, on, fix in FLAWS]


def report(release):
    """The lines about known flaws that are printed after the TV has said its version."""
    found = flaws(release)
    listed = [f["id"] for f in found if f["state"] == "listed"]
    lines = [f"Known flaws of this service (LG Connect Apps): {len(found)} on record, none tried here."]
    if listed:
        lines.append(f"  webOS {clean(release, 20)}: its generation is among the versions confirmed for " + ", ".join(listed)
                     + ". Has the TV had LG's updates since March 2024?")
    else:
        lines.append(f"  webOS {clean(release, 20) or '(not stated)'}: not among the versions the finders tried (4 to 7). "
                     "That is unknown, not safe: keep LG Connect Apps on only while the remote is used.")
    return lines


class Unasked(OSError):
    """The TV turned the request down, or said nothing, before it ever showed "Allow?" on its screen."""


class WS:
    """The smallest WebSocket client the TV needs: text frames only, one request at a time."""

    def __init__(self, host, port, tls, timeout=5, path="/"):
        s = socket.create_connection((host, port), timeout=timeout)
        self.pin = ""  # SHA-256 of the TV's certificate, "" on the plain port
        if tls:
            # The TV's certificate is signed by LG itself, so no authority vouches for it. It is remembered instead
            # (pair): the saved key is sent again only to a TV that shows the same certificate.
            ctx = ssl.create_default_context()
            ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
            s = ctx.wrap_socket(s, server_hostname=host)
            self.pin = hashlib.sha256(s.getpeercert(binary_form=True)).hexdigest()
        self.s, self.buf, self.until = s, b"", time.monotonic() + timeout
        key = base64.b64encode(secrets.token_bytes(16)).decode()
        s.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                  f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        while b"\r\n\r\n" not in self.buf:
            if len(self.buf) > MAX_HEAD:
                raise OSError("the answer is too long to come from a TV")
            self._more()
        head, self.buf = self.buf.split(b"\r\n\r\n", 1)
        lines = head.decode("latin-1").split("\r\n")
        if " 101 " not in lines[0]:
            raise OSError("the TV refused the WebSocket: " + clean(lines[0], 60))
        accept = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
        if accept not in [l.partition(":")[2].strip() for l in lines if l.lower().startswith("sec-websocket-accept:")]:
            raise OSError("what answered is not a WebSocket (wrong accept line)")

    def wait(self, seconds):
        """From now, everything still to come must arrive within this many seconds in all, however slowly it drips."""
        self.until = time.monotonic() + seconds

    def _more(self):
        left = self.until - time.monotonic()
        if left <= 0:
            raise OSError("timed out")
        self.s.settimeout(left)
        chunk = self.s.recv(65536)
        if not chunk:
            raise OSError("the TV closed the connection")
        self.buf += chunk

    def _take(self, n):
        while len(self.buf) < n:
            self._more()
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, obj, op=0x81):
        """A JSON message, or (bytes) the plain lines the TV's pointer socket takes."""
        data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        n = len(data)
        head = bytes([op]) + (bytes([0x80 | n]) if n < 126 else bytes([0xFE]) + struct.pack(">H", n) if n < 65536
                                else bytes([0xFF]) + struct.pack(">Q", n))
        mask = secrets.token_bytes(4)
        self.s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def tend(self):
        """Between two key presses: read what the TV sent meanwhile and answer its "still there?". OSError if it left."""
        while self.buf or (self.pin and self.s.pending()) or select.select([self.s], [], [], 0)[0]:
            self.wait(3)
            self.recv(once=True)

    def recv(self, once=False):
        """The next message, as a dict. Anything else (too long, not JSON, not an object) is an error, never trusted.
        once: read one frame only and return None if it was not a whole message (tend)."""
        text, parts = False, b""
        while True:
            b0, b1 = self._take(2)
            n = b1 & 0x7F
            n = struct.unpack(">H", self._take(2))[0] if n == 126 else struct.unpack(">Q", self._take(8))[0] if n == 127 else n
            if n + len(parts) > MAX_FRAME:
                raise OSError("the message is too long to come from a TV")
            mask = self._take(4) if b1 & 0x80 else b""
            data = self._take(n)
            if mask:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            op = b0 & 0x0F
            if op == 8:
                raise OSError("the TV closed the connection")
            if op == 9 and n < 126:
                self.send(data, 0x8A)  # the TV asks "still there?": answered, or it hangs up after a while
            if once:
                return None
            if op == 1 or (op == 0 and text):  # a text message, or the next piece of one sent in pieces
                text, parts = True, parts + data
                if b0 & 0x80:  # the last piece
                    try:
                        m = json.loads(parts)
                    except RecursionError:
                        raise ValueError("the TV sent a message nested too deep to read") from None
                    if not isinstance(m, dict):
                        raise ValueError("the TV sent something that is not a message")
                    return m
            # pong (10), binary (2): ignored

    def close(self):
        self.s.close()


def home_address(toward=SSDP[0]):
    """This computer's address on the way to the TV. A UDP 'connect' only picks the way out: nothing is sent."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((toward, 9))
        return s.getsockname()[0]
    except OSError:
        return ""
    finally:
        s.close()


def find(group=SSDP, seconds=2.5, tries=3):
    """LG TVs that answer UPnP on the home network: a sorted list of addresses. TTL 1: it never passes the router.
    Asked up to three times: over Wi-Fi a question or an answer is easily lost, and a real TV answered only now and then."""
    for _ in range(tries):
        found = find_once(group, seconds)
        if found:
            return found
    return []


def find_once(group, seconds):
    """One round of the UPnP question."""
    found = set()
    ask = b'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: ssdp:all\r\n\r\n'
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        s.sendto(ask, group)
        # A VPN on this computer takes the question for itself: ask again from each of this computer's own home
        # addresses (192.168.x, 10.x, 172.16-31.x), so it also leaves on the Wi-Fi or the cable.
        try:
            mine = {a for a in socket.gethostbyname_ex(socket.gethostname())[2] if at_home(a)}
        except (OSError, ValueError):
            mine = set()
        for a in sorted(mine):
            try:
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(a))
                s.sendto(ask, group)
            except OSError:
                pass
        stop = time.monotonic() + seconds
        while time.monotonic() < stop:
            s.settimeout(max(stop - time.monotonic(), 0.01))
            try:
                data, addr = s.recvfrom(9000)
            except socket.timeout:
                break
            server = [l for l in data.decode("latin-1").splitlines() if l.lower().startswith("server:")]
            if server and ("webos" in server[0].lower() or "lge" in server[0].lower()) and at_home(addr[0]):
                found.add(addr[0])
    except OSError:
        pass  # no multicast here: the caller says that no TV answered
    finally:
        s.close()
    return sorted(found)


def last(address):
    """An address as it may be shared: its last number only."""
    return "." + address.rsplit(".", 1)[-1]


def port_state(host, port, wait=3):
    """'open', 'closed' (something is there and refuses) or 'silent' (no answer at all)."""
    try:
        socket.create_connection((host, port), wait).close()
        return "open"
    except ConnectionRefusedError:
        return "closed"
    except OSError:
        return "silent"


def own_networks():
    """This computer's own addresses on home ranges (192.168.x, 10.x, 172.16-31.x), at most 3: the Wi-Fi or the cable,
    and whatever else it has (a VPN, a virtual machine). It cannot tell which is which, so each one's range is tried."""
    try:
        return sorted({a for a in socket.gethostbyname_ex(socket.gethostname())[2] if at_home(a)})[:3]
    except (OSError, ValueError):
        return []


def look(mine, wait=2.5):
    """Knock on the TV's ports at every address next to this computer's own (the 254 of its range): for a TV that
    does not answer UPnP, or whose address changed. A TCP connection opened and closed at once, nothing is sent.
    Returns (addresses with one of the TV's ports open, how many other devices answered at all)."""
    doors, alive = set(), 0
    for me in mine:
        base = me.rsplit(".", 1)[0]
        hosts = [f"{base}.{n}" for n in range(1, 255) if f"{base}.{n}" != me]
        with ThreadPoolExecutor(len(hosts)) as pool:
            seen = list(pool.map(lambda h: {port_state(h, port, wait) for port, _ in PORTS}, hosts))
        doors |= {h for h, states in zip(hosts, seen) if "open" in states}
        alive += sum(1 for states in seen if states != {"silent"})
    return sorted(doors, key=lambda a: tuple(map(int, a.split(".")))), alive


# LG's Italian menus translate On and Off as "Attiva" and "Disattiva", which read like orders. LG's own manual says
# "Impostare l'opzione LG Connect Apps su Attiva ... reimpostarla su Disattiva": the word is the state.
WORD = "The word next to it is how it is now, not what OK will do (in Italian: Attiva is on, Disattiva is off)."


def advice(states, same_range, found, host, why="", alive=None):
    """Why the connection failed, in one sentence, from what was seen. states: {port: port_state}."""
    if "open" in states.values():
        return "Something answers at that address, but not the way an LG TV does (" + clean(why or "no reason given") + ")."
    others = [a for a in found if a != host]
    if others:
        return ("An LG TV, or a device with the TV's port open, answers at another address, ending in "
                + ", ".join(last(a) for a in others) + ": the address typed is not the TV's. Run again with no address.")
    if "closed" in states.values() or host in found:
        return ("The TV is there but its service is off. On the TV: Settings > Network > LG Connect Apps: On. " + WORD)
    if not same_range:
        return ("This computer and that address are on different networks. Put both on the same Wi-Fi "
                "(not a guest network); " + VPN_HINT + ".")
    if alive:
        return (f"Nothing answers at that address, while {alive} other device(s) on this network do, and none has the "
                "TV's ports open: this computer sees the home network. Either the TV has another address or is not "
                "connected, or its service is off. On the TV: Settings > Network, then LG Connect Apps: On. " + WORD)
    return ("Nothing answers at that address and no LG TV answers on this network. The TV is off, or not connected "
            "(on the TV: Settings > Network), or this computer cannot see the home network: guest Wi-Fi, or "
            + VPN_HINT + ".")


def diagnose(host, why=""):
    """Look, without changing anything, at why the TV did not answer. Returns the lines to show."""
    states = {port: port_state(host, port) for port, _ in PORTS}
    me = home_address(host)
    same = bool(me) and me.rsplit(".", 1)[0] == host.rsplit(".", 1)[0]
    found = find()
    doors, alive = look([me] if same else own_networks())
    return ["  ports: " + ", ".join(f"{p} {s}" for p, s in states.items()),
            "  this computer and the address in the same range: " + ("yes" if same else "no"),
            "  LG TVs that answer on this network: " + (", ".join(last(a) for a in found) or "none"),
            "  devices with the TV's port open on this network: " + (", ".join(last(a) for a in doors) or "none"),
            f"  other devices that answer on this network: {alive}",
            advice(states, same, sorted(set(found) | set(doors)), host, why, alive)]


def connect(host, plain=False):
    """Open the first port that answers: (WS, port, tls). The port without TLS only if the owner said so (plain)."""
    why = ""
    for port, tls in PORTS:
        if not tls and not plain:
            if port_state(host, port) == "open":
                raise OSError(PLAIN_STOP.format(why=" (the TLS port: " + clean(why, 60) + ")" if why else ""))
            continue
        try:
            return WS(host, port, tls), port, tls
        except (OSError, ValueError) as e:  # ssl errors are OSError too
            why = why or str(e)
    raise OSError("no usable answer on 3001 or 3000.\n" + "\n".join(diagnose(host, why)))


def hello(ws):
    """What the TV says about itself before any pairing: its system and version. {} if it does not say."""
    ws.wait(HELLO)
    try:
        ws.send({"type": "hello", "id": "hello_0"})
        m = ws.recv()
    except (OSError, ValueError):
        return {}
    body = m.get("payload") if isinstance(m.get("payload"), dict) else {}
    # deviceUUID is in the answer too: it names this one TV, so it is never kept or shown
    return {k: clean(body[k], 40) for k in ("deviceOS", "deviceOSVersion", "deviceOSReleaseVersion") if k in body}


def register(ws, key, kind):
    """Ask the TV to let this computer in, with the saved key or by its "Allow?" prompt. Returns the TV's key.
    Unasked: the TV said no, or nothing, before showing any prompt (so nobody refused anything on the screen)."""
    payload = {"forcePairing": False, "pairingType": "PROMPT", "manifest": MANIFESTS[kind]}
    if key:
        payload["client-key"] = key
    ws.wait(QUICK)  # a TV answers at once that it is showing the prompt; the long wait starts only then
    prompted = False
    try:
        ws.send({"type": "register", "id": "register_0", "payload": payload})
        while True:
            m = ws.recv()
            if m.get("id") not in ("register_0", None):
                continue
            body = m.get("payload") if isinstance(m.get("payload"), dict) else {}
            if m.get("type") == "error":
                raise OSError("the TV said: " + clean(m.get("error")))
            if body.get("pairingType") == "PROMPT" and not prompted:
                prompted = True
                ws.wait(WAIT)
                note(f"Look at the TV: press OK on 'Allow' with the TV's remote (within {WAIT} seconds).", flush=True)
            if m.get("type") == "registered":
                new = body.get("client-key")
                if not isinstance(new, str) or not KEY_OK.fullmatch(new):
                    raise ValueError("the TV gave a key that does not look like one: nothing was saved")
                return new
    except OSError as e:
        if prompted or isinstance(e, Unasked):
            raise
        raise Unasked(str(e)) from None


def saved():
    """What the last successful pairing left: (key, "address:port", which request, certificate pin). Empty if none."""
    try:
        key = open(KEY_FILE).read().strip()
        where, kind, pin = (open(TV_FILE).read().split() + ["", "", ""])[:3]
    except OSError:
        return "", "", "", ""
    return (key, where, kind, pin) if KEY_OK.fullmatch(key) and kind in MANIFESTS else ("", "", "", "")


def forget():
    """Delete the key and the TV's address from this computer. The TV is not touched."""
    gone = [os.path.basename(f) for f in (KEY_FILE, TV_FILE) if os.path.exists(f)]
    for f in (KEY_FILE, TV_FILE):
        if os.path.exists(f):
            os.remove(f)
    print(("Deleted from this computer: " + ", ".join(gone) + ".") if gone else "Nothing to delete: no key is saved here.")
    print("The TV still remembers the pairing, but the key that used it no longer exists here. "
          "To close the door on the TV: Settings > Network > LG Connect Apps: Off.")


def follow(host):
    """The TV's address now, when it no longer answers at host, where its key was given (the router gave it another
    one); "" if it is not found. Only a TV that shows, in a TLS handshake, the same certificate as when it gave the
    key is followed: the handshake proves it holds that certificate's private key, so a device that merely sits on
    the network is never handed the key. A key given without TLS has no certificate and is never followed."""
    key, where, kind, pin = saved()
    old, _, port = where.rpartition(":")
    if not key or not pin or not port.isdigit():
        return ""
    if old != host:  # already followed (by another run): the address on file is the one to try
        return old
    for a in [a for a in find() if a != host] or [a for a in look(own_networks())[0] if a != host]:
        try:
            ws = WS(a, int(port), True)
        except (OSError, ValueError):
            continue
        same = ws.pin == pin
        ws.close()
        if same:
            write_private(TV_FILE, f"{a}:{port} {kind} {pin}")
            note("The TV has a new address, ending in " + last(a) + ": same certificate as before, followed.", flush=True)
            return a
    return ""


def enter(host, again=False, plain=False, fresh=("small", "signed"), usable=None, prompt=True):
    """Connect and be let in, with the saved key or by the TV's prompt. Returns (ws, port, tls).
    fresh: the requests to try, in order, when the TV has to be asked; usable: the requests whose saved key will do
    (None: any); prompt=False: only with a saved key, the TV is never made to ask (for a program nobody sits at)."""
    if not at_home(host):
        raise OSError("only a home address is accepted (192.168.x.x, 10.x.x.x, 172.16-31.x.x): "
                      "this never talks to the internet.")
    key, where, kind, pin = ("", "", "", "") if again else saved()
    ws, port, tls = connect(host, plain)
    note(f"Connected on port {port} ({'TLS' if tls else 'plain, no TLS: the key crosses the home network in clear'}).", flush=True)
    about = hello(ws)
    if about:
        note("TV system:", json.dumps(about), flush=True)
        for line in report(about.get("deviceOSReleaseVersion", "")):
            note(line, flush=True)
    # The saved key goes back only where it came from: same address, same port, and over TLS the same certificate.
    # So something that only claims to be the TV (a false UPnP answer, a taken-over address) is not handed the key,
    # and a key first given over TLS is never sent in clear.
    if key and (where != f"{host}:{port}" or pin != ws.pin):
        note("The saved key is kept back: " + ("this is not the address and port that gave it" if where != f"{host}:{port}"
              else "the TV shows another certificate than last time") + ". Asking the TV again.", flush=True)
        key = ""
    if key and usable and kind not in usable:
        note("The saved key was given for less than this needs: the TV will ask again.", flush=True)
        key = ""
    if not key and not prompt:
        ws.close()
        raise OSError("no saved key that this TV takes for the buttons: run  python webos.py --remote  once, in front of the TV")
    kinds = [kind] if key else list(fresh)
    for n, kind in enumerate(kinds):
        try:
            new = register(ws, key, kind)
            break
        except Unasked as e:
            ws.close()
            if n + 1 == len(kinds):
                raise OSError(str(e)) from None
            print(f"The TV does not take the small request ({clean(e, 60)}). Asking again with LG's standard one, "
                  "which carries wider permissions.", flush=True)
            ws = WS(host, port, tls)
    note("Permissions asked: " + ASKED[kind], flush=True)
    if new != key:
        write_private(KEY_FILE, new)
        note("New client key saved in webos_key.txt (owner-only)." + (" The TV's certificate is remembered." if tls else ""))
    else:
        note("Saved client key accepted: the TV asked nothing.")
    write_private(TV_FILE, f"{host}:{port} {kind} {ws.pin}".strip())
    ws.about, ws.kind = about, kind
    return ws, port, tls


def pair(host, again=False, plain=False):
    ws, port, tls = enter(host, again, plain)
    ws.wait(10)
    info = {}
    for n, uri in enumerate(INFO):
        try:
            ws.send({"type": "request", "id": f"q{n}", "uri": uri})
            r = ws.recv()
            if r.get("type") == "response" and isinstance(r.get("payload"), dict):
                info.update(r["payload"])
        except (OSError, ValueError):
            break
    try:
        ws.send({"type": "request", "id": "toast", "uri": "ssap://system.notifications/createToast",
                 "payload": {"message": "SGA SecRemote connected"}})
    except OSError:
        pass
    ws.close()
    shown = {k: clean(info[k], 60) for k in SHOWN if k in info}
    if shown:
        print("TV:", json.dumps(shown))
    print("OK: first connection done. A note 'SGA SecRemote connected' should be on the TV now.")
    print("To undo it all: python webos.py --forget   and, on the TV, LG Connect Apps: Off.")


def ask(ws, uri, name, payload=None):
    """One request to the TV and its answer's payload. A refusal is an OSError with the TV's words, shown clean."""
    ws.wait(10)
    ws.send({"type": "request", "id": name, "uri": uri, **({} if payload is None else {"payload": payload})})
    while True:
        m = ws.recv()
        if m.get("id") != name:
            continue
        body = m.get("payload") if isinstance(m.get("payload"), dict) else {}
        if m.get("type") == "error" or body.get("returnValue") is False:
            raise OSError("the TV said: " + clean(m.get("error") or body.get("errorText") or "no"))
        return body


class Keys:
    """The link the buttons go through: the TV's pointer socket, opened after the TV let this computer in."""

    def __init__(self, host, again=False, plain=False, prompt=True, want="keys"):
        """want: "keys" for the buttons only, "full" for the buttons and the calls of CALLS (a wider request)."""
        self.host, self.plain, self.prompt, self.want, self.main, self.sock, self.n = host, plain, prompt, want, None, None, 0
        self.facts = {}  # what the TV says about itself: system, versions, model; the port and the request that gave the key
        self.open(again)

    def open(self, again=False):
        wide = moved = False
        usable = ("full", "signedfull") if self.want == "full" else ("keys", "signedkeys", "full", "signedfull")
        while True:
            fresh = ("signed" + self.want,) if wide else (self.want, "signed" + self.want)
            try:
                ws, port, tls = enter(self.host, again or wide, self.plain, fresh, usable, self.prompt)
            except OSError as e:  # nobody at the saved address: has the router moved the TV?
                new = "" if again or moved or not str(e).startswith("no usable answer") else follow(self.host)
                if not new:
                    raise
                self.host, moved = new, True
                continue
            try:
                where = urlsplit(str(ask(ws, "ssap://com.webos.service.networkinput/getPointerInputSocket", "sock").get("socketPath", "")))
                break
            except OSError as e:
                ws.close()
                if wide or not self.prompt or saved()[2].startswith("signed"):
                    raise
                print(f"The TV does not give the buttons to the small request ({clean(e, 60)}). Asking again with "
                      "LG's standard one, which carries wider permissions.", flush=True)
                wide = True
        # The TV says where its pointer socket is. It is followed only if it is on the TV itself, same address, same
        # port, same encryption: a made-up answer cannot send the key presses anywhere else.
        if (where.scheme, where.hostname, where.port) != ("wss" if tls else "ws", self.host, port) or not where.path.startswith("/"):
            ws.close()
            raise OSError("the TV points to a socket that is not its own: not followed")
        sock = WS(self.host, port, tls, path=where.path + ("?" + where.query if where.query else ""))
        if sock.pin != ws.pin:
            ws.close()
            sock.close()
            raise OSError("the pointer socket shows another certificate than the TV: not used")
        self.main, self.sock = ws, sock
        self.facts = dict(ws.about, port=port, tls=tls, kind=ws.kind)
        for n, uri in enumerate(INFO):  # model and software version, where the TV gives them to this key
            try:
                got = ask(ws, uri, f"i{n}")
                self.facts.update({k: clean(got[k], 60) for k in SHOWN if k in got})
            except (OSError, ValueError):
                pass

    def press(self, label):
        """Press one of BUTTONS, by its name on the test page."""
        self.send(BUTTONS[label])

    def send(self, name):
        """Press one button, by the name the TV knows it by. The caller takes the name from its own fixed table.
        If the link dropped (TV in standby, Wi-Fi), it is opened again once, with the saved key."""
        line = f"type:button\nname:{name}\n\n".encode()
        try:
            self.main.tend()
            self.sock.tend()
            self.sock.send(line)
        except (OSError, ValueError):
            self.close()
            self.open()
            self.sock.send(line)

    def call(self, what, payload=None):
        """One of CALLS, by its name, and the TV's answer. A refusal by the TV is an OSError that starts with
        "the TV said". A link that dropped is opened again once, with the saved key."""
        self.n += 1
        try:
            self.main.tend()
            return ask(self.main, CALLS[what], f"c{self.n}", payload)
        except (OSError, ValueError) as e:
            if str(e).startswith("the TV said"):
                raise
            self.close()
            self.open()
            return ask(self.main, CALLS[what], f"c{self.n}", payload)

    def close(self):
        for w in (self.sock, self.main):
            if w:
                try:
                    w.close()
                except OSError:
                    pass


PAGE = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SGA SecRemote: LG test</title>
<style>body{font:16px system-ui,sans-serif;background:#111;color:#eee;text-align:center;margin:2em}
div{display:grid;grid-template-columns:repeat(3,5.5em);gap:.6em;justify-content:center;margin:1.2em}
button{font:inherit;padding:1.1em 0;border-radius:.7em;border:1px solid #555;background:#222;color:#eee;cursor:pointer}
button:active{background:#444}p{color:#aaa;max-width:32em;margin:1em auto}#s{min-height:1.4em;color:#f88}</style>
<h1>LG test remote</h1><p>A test: ten buttons, this computer only. Arrow keys, Enter, Backspace (back),
H (home), + and - (volume), M (mute) work too.</p>
<div><span></span><button data-k="up">&#9650;</button><span></span>
<button data-k="left">&#9664;</button><button data-k="ok">OK</button><button data-k="right">&#9654;</button>
<span></span><button data-k="down">&#9660;</button><span></span></div>
<div><button data-k="back">Back</button><button data-k="home">Home</button><button data-k="mute">Mute</button>
<button data-k="vol-">Vol -</button><span></span><button data-k="vol+">Vol +</button></div><p id="s"></p>
<script>
const s=document.getElementById("s");
async function press(k){try{const r=await fetch("key/"+encodeURIComponent(k),{method:"POST"});
s.textContent=r.ok?"":await r.text()}catch(e){s.textContent="This computer no longer answers: is webos.py still running?"}}
document.querySelectorAll("button").forEach(b=>b.onclick=()=>press(b.dataset.k));
const K={ArrowUp:"up",ArrowDown:"down",ArrowLeft:"left",ArrowRight:"right",Enter:"ok",Backspace:"back",h:"home",H:"home","+":"vol+","-":"vol-",m:"mute",M:"mute"};
document.onkeydown=e=>{if(K[e.key]){e.preventDefault();press(K[e.key])}};
</script>"""


def serve(keys, port=8770):
    """The page with the buttons, for this computer only: it listens on 127.0.0.1, behind a random word in the address,
    and presses nothing that is not in BUTTONS. Returns (server, address of the page)."""
    word = secrets.token_urlsafe(16)

    class Page(BaseHTTPRequestHandler):
        def answer(self, code, text, kind="text/plain"):
            data = text.encode()
            self.send_response(code)
            for k, v in (("Content-Type", kind + "; charset=utf-8"), ("Content-Length", str(len(data))),
                         ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "no-referrer"),
                         ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                                                     "connect-src 'self'; frame-ancestors 'none'")):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def mine(self):
            """Only a request typed for this very page: the right name in Host (another site's name pointed here is
            refused) and the random word."""
            ok = self.headers.get("Host", "") == f"127.0.0.1:{self.server.server_address[1]}" and self.path.startswith(f"/{word}/")
            if not ok:
                self.answer(404, "not here")
            return ok

        def do_GET(self):
            if self.mine():
                self.answer(200, PAGE, "text/html") if self.path == f"/{word}/" else self.answer(404, "not here")

        def do_POST(self):
            if not self.mine():
                return
            what, _, label = self.path[len(word) + 2:].partition("/")
            label = unquote(label)
            # Sec-Fetch-Site: a browser says where the request was written; another site's page is not "same-origin"
            if what == "key" and label in BUTTONS and self.headers.get("Sec-Fetch-Site", "same-origin") == "same-origin":
                try:
                    keys.press(label)
                    self.answer(200, "ok")
                except (OSError, ValueError) as e:
                    self.answer(502, "The TV did not take it: " + clean(e))
            else:
                self.answer(404, "not a button")

        def log_message(self, *a):  # nothing is written about who asked what
            pass

    for p in (port, 0):  # the usual port, or any free one
        try:
            srv = HTTPServer(("127.0.0.1", p), Page)
            break
        except OSError:
            if p == 0:
                raise
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/{word}/"


def remote(host, again=False, plain=False, want="keys"):
    keys = Keys(host, again, plain, want=want)
    srv, url = serve(keys)
    print("Buttons ready. Open this page in the browser of THIS computer (it answers no other device):\n  " + url, flush=True)
    print("To stop: Ctrl+C here. To undo it all: python webos.py --forget   and, on the TV, LG Connect Apps: Off.", flush=True)
    try:
        webbrowser.open(url)
    except Exception:  # no browser to open: the address is printed above
        pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")
    finally:
        srv.server_close()
        keys.close()


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    if len(args) > 1 or flags - {"--again", "--plain", "--forget", "--remote", "--all"} or ("--all" in flags and "--remote" not in flags):
        sys.exit("Usage: python webos.py [TV address] [--again] [--plain] [--remote [--all]]   or   python webos.py --forget")
    if "--forget" in flags:
        forget()
        sys.exit(0)
    print("Python " + sys.version.split()[0], flush=True)  # for the record: its ssl and json are what reads the TV
    known = saved()[1].rsplit(":", 1)[0]
    if not args and "--remote" in flags and known and port_state(known, int(saved()[1].rsplit(":", 1)[1])) == "open":
        args = [known]  # the TV that gave the key still answers where it was: no need to look for it
    if not args:
        print("Looking for an LG TV on this network...", flush=True)
        tvs = find()
        how = "it answers UPnP as an LG TV"
        alive = None
        if not tvs:
            print("No LG TV answers UPnP. Knocking on the TV's ports at each address of this network (some seconds)...",
                  flush=True)
            tvs, alive = look(own_networks())
            how = "found by its open port, not by name: it may be another device"
        if len(tvs) != 1:
            sys.exit("NOT CONNECTED: " + ((
                     f"no LG TV found on this network. {alive} other device(s) answer here and none has the TV's ports "
                     "open. Either the TV's service is off (on the TV: Settings > Network > LG Connect Apps: On) or the "
                     "TV is not on this network (same menu: is it connected, and to this same network?). " + WORD if alive else
                     "no LG TV answers on this network, and no other device either. Is the TV on and connected (on "
                     "the TV: Settings > Network), and this computer on the same Wi-Fi, not a guest network? Also: "
                     + VPN_HINT + ".")
                     if not tvs else
                     "more than one candidate (addresses ending in " + ", ".join(last(a) for a in tvs)
                     + "): run again with the address of the one you want."))
        print(f"Found one, address ending in {last(tvs[0])} ({how}).", flush=True)
        args = tvs
    try:
        if "--remote" in flags:
            remote(args[0], "--again" in flags, "--plain" in flags, "full" if "--all" in flags else "keys")
        else:
            pair(args[0], "--again" in flags, "--plain" in flags)
    except (OSError, ValueError) as e:
        sys.exit(f"NOT CONNECTED: {e}")
