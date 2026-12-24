# SPDX-License-Identifier: AGPL-3.0-or-later
"""First connection to an LG webOS TV. Run: python webos.py   (or: python webos.py <TV address>)

With no address it looks for the LG TV on the home network by itself (UPnP, as a phone finds a TV) and connects to it.

LG TVs have no adb, so this is a different way in: the TV's own "second screen" service (SSAP), a WebSocket on port
3001 (TLS) or 3000 (plain, older firmware). The first time, the TV shows "Allow this device?": press OK with the TV's
remote. The TV then gives a client key, saved in webos_key.txt next to this script (owner-only), so the next connection
asks nothing. To check the link works it reads the TV's model and software version and shows a short note on the TV.

Only the first connection is here: the buttons of the remote still speak adb. Standard library only. It changes
nothing on the TV. It never prints the key, and of an address only its last number, so its output can be shared when
asking for help. When it cannot connect it says why: what answers at that address, and whether an LG TV answers at all.
python webos.py --again  forgets the saved key and asks the TV again. Copy-and-paste commands: docs/lg-webos.md."""
import base64, ipaddress, json, os, secrets, socket, ssl, struct, sys, time

D = os.path.dirname(os.path.abspath(__file__))
KEY_FILE = os.path.join(D, "webos_key.txt")
TV_FILE = os.path.join(D, "tv_webos.txt")
PORTS = ((3001, True), (3000, False))  # TLS first; webOS 3 sets that never got the TLS port answer only on 3000
WAIT = 60  # seconds to press OK on the TV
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
MANIFEST = {
    "appVersion": "1.1", "manifestVersion": 1,
    "permissions": ["LAUNCH", "LAUNCH_WEBAPP", "APP_TO_APP", "CLOSE", "TEST_OPEN", "TEST_PROTECTED", "CONTROL_AUDIO",
                    "CONTROL_DISPLAY", "CONTROL_INPUT_JOYSTICK", "CONTROL_INPUT_MEDIA_RECORDING",
                    "CONTROL_INPUT_MEDIA_PLAYBACK", "CONTROL_INPUT_TV", "CONTROL_POWER", "CONTROL_TV_SCREEN",
                    "READ_APP_STATUS", "READ_CURRENT_CHANNEL", "READ_INPUT_DEVICE_LIST", "READ_NETWORK_STATE",
                    "READ_RUNNING_APPS", "READ_TV_CHANNEL_LIST", "WRITE_NOTIFICATION_TOAST", "READ_POWER_STATE",
                    "READ_COUNTRY_INFO", "CONTROL_INPUT_TEXT", "CONTROL_MOUSE_AND_KEYBOARD", "READ_INSTALLED_APPS",
                    "READ_SETTINGS"],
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


class WS:
    """The smallest WebSocket client the TV needs: text frames only, one request at a time."""

    def __init__(self, host, port, tls, timeout=5):
        s = socket.create_connection((host, port), timeout=timeout)
        if tls:  # the TV's certificate is self-signed by LG: it cannot be checked, the link stays on the home network
            ctx = ssl.create_default_context()
            ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
            s = ctx.wrap_socket(s, server_hostname=host)
        self.s, self.buf = s, b""
        key = base64.b64encode(secrets.token_bytes(16)).decode()
        s.sendall(f"GET / HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                  f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        while b"\r\n\r\n" not in self.buf:
            self._more()
        head, self.buf = self.buf.split(b"\r\n\r\n", 1)
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise OSError("the TV refused the WebSocket: " + head.split(b"\r\n")[0].decode(errors="replace"))

    def _more(self):
        chunk = self.s.recv(65536)
        if not chunk:
            raise OSError("the TV closed the connection")
        self.buf += chunk

    def _take(self, n):
        while len(self.buf) < n:
            self._more()
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, obj):
        data = json.dumps(obj).encode()
        n = len(data)
        head = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0xFE]) + struct.pack(">H", n) if n < 65536
                                else bytes([0xFF]) + struct.pack(">Q", n))
        mask = secrets.token_bytes(4)
        self.s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self):
        while True:
            b0, b1 = self._take(2)
            n = b1 & 0x7F
            n = struct.unpack(">H", self._take(2))[0] if n == 126 else struct.unpack(">Q", self._take(8))[0] if n == 127 else n
            mask = self._take(4) if b1 & 0x80 else b""
            data = self._take(n)
            if mask:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            op = b0 & 0x0F
            if op == 1:
                return json.loads(data)
            if op == 8:
                raise OSError("the TV closed the connection")
            # ping (9), pong (10) and anything else: ignored, the TV does not need an answer within one minute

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


def find(group=SSDP, seconds=2.5):
    """LG TVs that answer UPnP on the home network: a sorted list of addresses. TTL 1: it never passes the router."""
    found = set()
    ask = b'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: ssdp:all\r\n\r\n'
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        s.sendto(ask, group)
        # A VPN on this computer takes the question for itself: ask again from each of this computer's own home
        # addresses (192.168.x, 10.x, 172.16-31.x), so it also leaves on the Wi-Fi or the cable.
        try:
            mine = {a for a in socket.gethostbyname_ex(socket.gethostname())[2] if ipaddress.ip_address(a).is_private
                    and not ipaddress.ip_address(a).is_loopback and not ipaddress.ip_address(a).is_link_local}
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
            if server and ("webos" in server[0].lower() or "lge" in server[0].lower()):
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


def advice(states, same_range, found, host):
    """Why the connection failed, in one sentence, from what was seen. states: {port: port_state}."""
    others = [a for a in found if a != host]
    if others:
        return ("An LG TV answers at another address, ending in " + ", ".join(last(a) for a in others)
                + ": the address typed is not the TV's. Run again with no address.")
    if "closed" in states.values() or host in found:
        return "The TV is there but its service is off. On the TV: Settings > Network > LG Connect Apps: On."
    if not same_range:
        return ("This computer and that address are on different networks. Put both on the same Wi-Fi "
                "(not a guest network); " + VPN_HINT + ".")
    return ("Nothing answers at that address and no LG TV answers on this network. The TV is off, or not connected "
            "(on the TV: Settings > Network), or this computer cannot see the home network: guest Wi-Fi, or "
            + VPN_HINT + ".")


def diagnose(host):
    """Look, without changing anything, at why the TV did not answer. Returns the lines to show."""
    states = {port: port_state(host, port) for port, _ in PORTS}
    me = home_address(host)
    same = bool(me) and me.rsplit(".", 1)[0] == host.rsplit(".", 1)[0]
    found = find()
    return ["  ports: " + ", ".join(f"{p} {s}" for p, s in states.items()),
            "  this computer and the address in the same range: " + ("yes" if same else "no"),
            "  LG TVs that answer on this network: " + (", ".join(last(a) for a in found) or "none"),
            advice(states, same, found, host)]


def connect(host):
    """Open the first port that answers: (WS, port, tls)."""
    for port, tls in PORTS:
        try:
            return WS(host, port, tls), port, tls
        except (OSError, ssl.SSLError):
            pass
    raise OSError("no answer on 3001 or 3000.\n" + "\n".join(diagnose(host)))


def pair(host, again=False):
    key = "" if again or not os.path.exists(KEY_FILE) else open(KEY_FILE).read().strip()
    ws, port, tls = connect(host)
    print(f"Connected on port {port} ({'TLS' if tls else 'plain, no TLS'}).", flush=True)
    payload = {"forcePairing": False, "pairingType": "PROMPT", "manifest": MANIFEST}
    if key:
        payload["client-key"] = key
    ws.send({"type": "register", "id": "register_0", "payload": payload})
    ws.s.settimeout(WAIT)
    while True:
        m = ws.recv()
        if m.get("type") == "error":
            raise OSError("the TV said: " + str(m.get("error")))
        if m.get("payload", {}).get("pairingType") == "PROMPT":
            print(f"Look at the TV: press OK on 'Allow' with the TV's remote (within {WAIT} seconds).", flush=True)
        if m.get("type") == "registered":
            new = m["payload"]["client-key"]
            break
    if new != key:
        fd = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # owner-only, like the remote's secrets
        with os.fdopen(fd, "w") as f:
            f.write(new)
        print("New client key saved in webos_key.txt (owner-only).")
    else:
        print("Saved client key accepted: the TV asked nothing.")
    with open(TV_FILE, "w") as f:
        f.write(f"{host}:{port}")
    ws.s.settimeout(5)
    info = {}
    for n, uri in enumerate(("ssap://com.webos.service.update/getCurrentSWInformation", "ssap://system/getSystemInfo")):
        ws.send({"type": "request", "id": f"q{n}", "uri": uri})
        try:
            r = ws.recv()
            info.update(r.get("payload", {}) if r.get("type") == "response" else {})
        except OSError:
            pass
    ws.send({"type": "request", "id": "toast", "uri": "ssap://system.notifications/createToast",
             "payload": {"message": "SGA SecRemote connected"}})
    ws.close()
    shown = {k: info[k] for k in ("modelName", "product_name", "major_ver", "minor_ver", "sdkVersion") if k in info}
    print("TV:", json.dumps(shown) if shown else "connected (it did not say its version)")
    print("OK: first connection done. A note 'SGA SecRemote connected' should be on the TV now.")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) > 1:
        sys.exit("Usage: python webos.py [TV address] [--again]")
    if not args:
        print("Looking for an LG TV on this network...", flush=True)
        tvs = find()
        if len(tvs) != 1:
            sys.exit("NOT CONNECTED: " + ("no LG TV answers on this network. Is the TV on and connected (on the TV: "
                     "Settings > Network), and this computer on the same Wi-Fi, not a guest network? Also: " + VPN_HINT + "."
                     if not tvs else
                     "more than one LG TV answers (addresses ending in " + ", ".join(last(a) for a in tvs)
                     + "): run again with the address of the one you want."))
        print(f"Found one, address ending in {last(tvs[0])}.", flush=True)
        args = tvs
    try:
        pair(args[0], "--again" in sys.argv)
    except (OSError, ValueError, KeyError) as e:
        sys.exit(f"NOT CONNECTED: {e}")
