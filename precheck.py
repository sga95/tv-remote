# SPDX-License-Identifier: AGPL-3.0-or-later
"""Will it work for me? Run it BEFORE you download the remote:  python precheck.py

It only looks: at this computer, at the home network and at the TVs on it. It changes nothing, saves nothing,
downloads nothing and sends nothing outside the home network. It says "READY" (exit code 0) only when everything
the remote needs is there; otherwise it says what is missing and what to do (exit code 1): then do not download yet.

How it finds the TV, all inside the home network:
- it asks who is a Google Cast device (mDNS, the way a phone finds a TV to cast to): names and models of Android TVs;
- it asks who answers UPnP (SSDP): this is how it recognises Samsung, LG, Roku and VIDAA TVs, which have no adb;
- it tries port 5555 (network debugging) on the addresses of the home network, one short connection each.
Addresses are shown by their last number only, so the output can be shared when asking for help.
python precheck.py --tvs  is for setup.py and the remote: it prints only the devices with network debugging on, as JSON,
with their full address and the hash of their Cast identity, so the setup can offer them by name and the remote can find
its TV again when the router gives it a new address (DHCP).
Standard library only."""
import hashlib, ipaddress, json, os, platform, shutil, socket, struct, sys, time
from concurrent.futures import ThreadPoolExecutor

PORT = 8765           # the remote's own port (remote_fast.py)
ADB = 5555            # network debugging on the TV
MDNS = ("224.0.0.251", 5353)
SSDP = ("239.255.255.250", 1900)
NO_ADB = (("tizen", "Samsung (Tizen)"), ("samsung", "Samsung"), ("webos", "LG (webOS)"), ("lge", "LG (webOS)"),
          ("roku", "Roku"), ("vidaa", "Hisense VIDAA"))   # words in an SSDP SERVER line -> a TV family without adb


def say(m=""):
    print(m, flush=True)


def short(ip):
    """Only the last number of an address: enough to tell devices apart, nothing to copy from a shared screenshot."""
    return "..." + ip.rsplit(".", 1)[-1]


# --- DNS messages (mDNS answers), read by hand: the standard library has no DNS parser ---

def dns_name(buf, i):
    """Read a name at offset i, following compression pointers. Returns (name, offset after the name)."""
    labels, end, hops = [], None, 0
    while True:
        n = buf[i]
        if n & 0xC0 == 0xC0:   # pointer to an earlier name
            if end is None:
                end = i + 2
            i = ((n & 0x3F) << 8) | buf[i + 1]
            hops += 1
            if hops > 20:
                raise ValueError("pointer loop")
            continue
        if n == 0:
            return ".".join(labels), (end if end is not None else i + 1)
        labels.append(buf[i + 1:i + 1 + n].decode("utf-8", "replace"))
        i += 1 + n


def dns_records(buf):
    """All answer, authority and additional records of a DNS message, as (name, type, data)."""
    qd, an, ns, ar = struct.unpack(">4H", buf[4:12])
    i = 12
    for _ in range(qd):
        _, i = dns_name(buf, i)
        i += 4
    out = []
    for _ in range(an + ns + ar):
        name, i = dns_name(buf, i)
        kind, _, _, size = struct.unpack(">HHIH", buf[i:i + 10])
        i += 10
        if i + size > len(buf):
            raise ValueError("record longer than the message")   # a cut answer is not read halfway
        out.append((name, kind, buf[i:i + size]))
        i += size
    return out


def txt(data):
    """The key=value strings of a TXT record."""
    out, i = {}, 0
    while i < len(data):
        n = data[i]
        k, _, v = data[i + 1:i + 1 + n].decode("utf-8", "replace").partition("=")
        out[k.lower()] = v
        i += 1 + n
    return out


def cast_query():
    """A one-question mDNS query: who offers _googlecast._tcp.local ?"""
    q = b"".join(bytes([len(p)]) + p for p in (b"_googlecast", b"_tcp", b"local")) + b"\0"
    return struct.pack(">6H", 0, 0, 1, 0, 0, 0) + q + struct.pack(">2H", 12, 1)


def cast_info(buf):
    """Friendly name, model and identity from one mDNS answer, or None if it holds no Cast TXT record.
    The identity is the SHA-256 of the device's Cast id: it stays the same when the router gives the TV a new address,
    so the remote can find its TV again. Only the hash is ever kept or shown."""
    try:
        for _, kind, data in dns_records(buf):
            if kind == 16:
                t = txt(data)
                if "fn" in t or "md" in t:
                    ident = hashlib.sha256(t["id"].encode()).hexdigest() if t.get("id") else ""
                    return t.get("fn", "?"), t.get("md", "?"), ident
    except (IndexError, ValueError, struct.error):
        pass   # a broken answer is skipped, never trusted
    return None


def no_adb_family(answer):
    """The TV family without adb that an SSDP answer comes from, or None."""
    for line in answer.splitlines():
        head, _, value = line.partition(":")
        if head.strip().lower() == "server":
            low = value.lower()
            for word, family in NO_ADB:
                if word in low:
                    return family
    return None


# --- looking around ---

def ask_group(message, group, seconds, read):
    """Send one message to a multicast group of the home network and collect {address: read(answer)} for a few
    seconds. Answers that read() does not recognise are left out. TTL 1: the message never passes the home router."""
    found = {}
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        s.sendto(message, group)
        stop = time.monotonic() + seconds
        while time.monotonic() < stop:
            s.settimeout(max(stop - time.monotonic(), 0.01))
            try:
                data, addr = s.recvfrom(9000)
            except socket.timeout:
                break
            value = read(data)
            if value and addr[0] not in found:
                found[addr[0]] = value
    except OSError:
        pass   # no multicast here: the port scan below still finds a TV with debugging on
    finally:
        s.close()
    return found


def find_cast():
    """Google Cast devices: {address: (name, model)}."""
    return ask_group(cast_query(), MDNS, 2.0, cast_info)


def find_no_adb():
    """TVs that answer SSDP as Samsung, LG, Roku or VIDAA: {address: family}."""
    ask = b"M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\nST: ssdp:all\r\n\r\n"
    return ask_group(ask, SSDP, 2.5, lambda d: no_adb_family(d.decode("latin-1")))


def open_port(ip, port=ADB, wait=0.5):
    try:
        socket.create_connection((ip, port), wait).close()
        return True
    except OSError:
        return False


def find_adb(me, extra=()):
    """Addresses of the home network (the /24 around this computer) with network debugging switched on."""
    net = ipaddress.ip_network(me + "/24", strict=False)
    targets = sorted({str(h) for h in net.hosts() if str(h) != me} | set(extra))
    with ThreadPoolExecutor(64) as pool:
        return {ip for ip, up in zip(targets, pool.map(open_port, targets)) if up}


def home_address():
    """This computer's IPv4 address on the home network. A UDP 'connect' only picks the way out: nothing is sent."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(MDNS)
        return s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()


def on_home_network(ip):
    """A private IPv4 address, and not the shared range that carrier networks and some VPNs use."""
    a = ipaddress.ip_address(ip)
    return a.is_private and a not in ipaddress.ip_network("100.64.0.0/10") and not a.is_loopback


# --- the checks ---

def main():
    say("Will the remote work here? (nothing is changed and nothing is downloaded)\n")
    stops = []

    def ok(m):
        say(f"  OK        {m}")

    def stop(m, fix):
        stops.append(m)
        say(f"  STOP      {m}\n            what to do: {fix}")

    def note(m):
        say(f"  NOTE      {m}")

    say("This computer")
    system = platform.system()
    if system in ("Windows", "Linux"):
        ok(f"{system} ({platform.machine() or '?'})")
    elif system == "Darwin":
        note("macOS: not tested yet, but the remote uses nothing special to Windows or Linux")
    else:
        stop(f"{system or 'this system'} is not supported", "use a Windows computer, a Linux computer or a Raspberry Pi")
    if sys.version_info >= (3, 8):
        ok(f"Python {platform.python_version()}")
    else:
        stop(f"Python {platform.python_version()} is too old", "install Python 3.8 or later (python.org)")
    if time.gmtime().tm_year < 2025:
        stop("the clock of this computer is wrong", "set the date and time: the certificate of the remote depends on it")
    else:
        ok("the clock looks right")
    if shutil.disk_usage(os.path.dirname(os.path.abspath(__file__))).free > 50 * 2**20:
        ok("enough free space")
    else:
        stop("less than 50 MB free here", "free some space, or run it from another folder")
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("", PORT))
        ok(f"port {PORT} is free for the remote")
    except OSError:
        note(f"port {PORT} is already taken: is the remote already running here? Another program would have to move")
    finally:
        s.close()

    say("\nHome network")
    me = home_address()
    if not me:
        stop("this computer has no IPv4 address on a network", "connect it to the home Wi-Fi or router (the remote uses IPv4)")
    elif not on_home_network(me):
        stop("this computer is not on a home network (or a VPN takes all its traffic)",
             "switch off the VPN, or allow the local network in it, and connect to the home Wi-Fi")
        me = None
    else:
        ok(f"on the home network (address {short(me)})")

    if me:
        say("\nThe TV (it must be switched on, not in standby)")
        cast = find_cast()
        no_adb = find_no_adb()
        adb = find_adb(me, extra=cast)
        order = lambda a: ipaddress.ip_address(a)
        for ip in sorted(adb, key=order):
            name, model, _ = cast.get(ip) or ("a device", "", "")
            ok(f"{name} {('(' + model + ') ') if model else ''}at {short(ip)}: network debugging is on")
        for ip in sorted(set(cast) - adb, key=order):
            name, model, _ = cast[ip]
            say(f"  FOUND     {name} ({model}) at {short(ip)}: a Google Cast device without network debugging.\n"
                "            If this is your Android TV or Google TV: switch on network debugging (docs/install.md, Step 1), then run this again.\n"
                "            A Chromecast without Google TV, a speaker or a Cast-only TV cannot be used: they have no adb.")
        for ip in sorted(set(no_adb) - adb - set(cast), key=order):
            say(f"  FOUND     {no_adb[ip]} at {short(ip)}: " + ("it works, with its own way to start: docs/lg-webos.md" if no_adb[ip].startswith("LG")
                else "it has neither adb nor LG's service, the two ways the remote talks to a TV. Not supported."))
        if not adb:
            if cast:
                stop("no TV with network debugging switched on", "switch it on in the TV's Developer options (docs/install.md, Step 1), then run this again")
            elif no_adb:
                stop("only TVs without adb were found", "an LG has its own way to start (docs/lg-webos.md); the others are not supported (docs/compatibility.md, \"Which TVs\")")
            else:
                stop("no TV was found on this network",
                     "switch the TV on and connect it to the same network as this computer; a guest Wi-Fi or a second router "
                     "keeps devices apart (docs/compatibility.md, \"Will it work for me?\")")
        elif len(adb) > 1:
            note("more than one device has network debugging on: the setup will ask which one is the TV")

    say("\nThe phone (this computer cannot see it: check it yourself)")
    say("  -         on the SAME Wi-Fi as the TV, not a guest network, and without a VPN that takes all traffic")
    say("  -         for the app: Android 10 or later, or an iPhone with iOS 15 or later; for the page: any recent browser")

    if stops:
        say(f"\nNOT READY: {len(stops)} thing(s) to fix. Do not download the remote yet: fix the first one and run this again.")
        return 1
    say("\nREADY: everything the remote needs is here. Next: download the remote and check its SHA-256 (docs/install.md, Step 3).")
    return 0


def tvs():
    """For setup.py and the remote: the devices with network debugging on, as JSON [{"address", "name", "model", "id"}]
    ("id": the SHA-256 of the Cast id, "" when the device is not a Cast device). Prints nothing else."""
    me = home_address()
    if not me or not on_home_network(me):
        print("[]")
        return 0
    cast = find_cast()
    found = [dict(zip(("address", "name", "model", "id"), (ip,) + (cast.get(ip) or ("", "", ""))))
             for ip in sorted(find_adb(me, extra=cast), key=lambda a: ipaddress.ip_address(a))]
    print(json.dumps(found))
    return 0


if __name__ == "__main__":
    sys.exit(tvs() if "--tvs" in sys.argv else main())
