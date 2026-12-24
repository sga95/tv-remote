# SPDX-License-Identifier: AGPL-3.0-or-later
"""Self-check of webos.py against a fake LG TV on the loopback address. Run: python test_webos.py
The fake TV speaks plain WebSocket: it shows the prompt, gives a client key, answers two questions and takes a toast.
It can also misbehave, as something that only pretends to be the TV would: each such case must end in a plain error.
No real TV, no network beyond 127.0.0.1, files only in a temporary folder."""
import base64, contextlib, hashlib, importlib.util, io, ipaddress, json, os, socket, stat, struct, tempfile, threading

# Loaded by its path, as test_remote_fast.py does: that test allows only standard-library names after "import".
_spec = importlib.util.spec_from_file_location("webos", os.path.join(os.path.dirname(os.path.abspath(__file__)), "webos.py"))
webos = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(webos)
real_find = webos.find
webos.QUICK, webos.HELLO = 0.6, 0.4  # the fake TV answers at once: no need to wait as long as for a real one

# Home addresses only: names, public addresses, IPv6 and the loopback address are refused before anything is sent.
for good in ("192.168.0.34", "10.1.2.3", "172.16.0.1", "172.31.255.254"):
    assert webos.at_home(good), good
for bad in ("8.8.8.8", "example.com", "172.32.0.1", "192.169.0.1", "127.0.0.1", "169.254.1.1", "100.64.0.1", "::1", "192.168.0.34:3000", "", "0x7f.1"):
    assert not webos.at_home(bad), bad
try:
    webos.pair("8.8.8.8")
    raise AssertionError("a public address must be refused")
except OSError as e:
    assert "home address" in str(e)
webos.HOME = webos.HOME + [ipaddress.ip_network("127.0.0.0/8")]  # from here on the fake TV on the loopback address counts as home

# What a TV says is never printed raw: no escape sequences, no endless line.
assert webos.clean("ok\x1b[2J\x07\r\nmore\u202e") == "ok?[2J???more?" and len(webos.clean("x" * 5000)) == 120

KEY = "0123456789abcdef0123456789abcdef"
SEEN = []  # what the fake TV received, in order


def frame(obj, op=0x81):
    data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
    head = bytes([op]) + (bytes([len(data)]) if len(data) < 126 else bytes([126]) + struct.pack(">H", len(data)))
    return head + data


def read_frame(f):
    b0, b1 = f.read(2)
    n = b1 & 0x7F
    n = struct.unpack(">H", f.read(2))[0] if n == 126 else struct.unpack(">Q", f.read(8))[0] if n == 127 else n
    assert b1 & 0x80, "a client must mask its frames"
    mask = f.read(4)
    return json.loads(bytes(b ^ mask[i % 4] for i, b in enumerate(f.read(n))))


def fake_tv(srv, how, times=1):
    srv.settimeout(3)  # a visit that never comes (the client gave up before) is not waited for long
    for _ in range(times):
        try:
            c, _ = srv.accept()
        except OSError:
            return
        c.settimeout(None)
        one_visit(c, how)


def one_visit(c, how):
    f = c.makefile("rb")
    head = b""
    while not head.endswith(b"\r\n\r\n"):
        one = f.read(1)
        if not one:  # a visitor that only knocked (a port probe) and left
            c.close()
            return
        head += one
    key = [l.split(b": ")[1] for l in head.split(b"\r\n") if l.lower().startswith(b"sec-websocket-key")][0]
    accept = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
    if how == "not a websocket":
        accept = b"AAAAAAAAAAAAAAAAAAAAAAAAAAA="
    if how == "endless headers":
        with contextlib.suppress(OSError):
            c.sendall(b"HTTP/1.1 101 Switching Protocols\r\n" + b"X: " + b"a" * 40000)
        c.close()
        return
    c.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + accept + b"\r\n\r\n")
    if how == "not a websocket":
        c.close()
        return
    reg = read_frame(f)
    if reg.get("type") == "hello":  # asked before any pairing: the TV says what it is, and its own id
        if how != "old":
            c.sendall(frame({"type": "hello", "id": reg["id"], "payload": {"deviceOS": "webOS", "deviceOSVersion": "4.1.0",
                             "deviceOSReleaseVersion": "3.0.0\x1b[1m", "deviceUUID": "11111111-2222-3333-4444-555555555555"}}))
        reg = read_frame(f)
    SEEN.append(reg)
    with contextlib.suppress(OSError):
        if how == "refuse":
            c.sendall(frame({"type": "response", "id": "register_0", "payload": {"pairingType": "PROMPT", "returnValue": True}}))
            c.sendall(frame({"type": "error", "id": "register_0", "error": "403 User denied access\x1b[2J" + "!" * 900}))
        elif how in ("wants signed", "old") and "signed" not in reg["payload"]["manifest"]:
            c.sendall(frame({"type": "error", "id": "register_0", "error": "401 insufficient permissions"}))
        elif how == "mute" and "signed" not in reg["payload"]["manifest"]:
            f.read(1)  # an unsigned request is simply not answered
        elif how == "huge":
            c.sendall(bytes([0x81, 127]) + struct.pack(">Q", 1 << 40))
        elif how == "bad key":
            c.sendall(frame({"type": "registered", "id": "register_0", "payload": {"client-key": "../../x\nrm"}}))
        elif how == "not a message":
            c.sendall(frame([1, 2, 3]))
        elif how == "silent":
            c.sendall(frame({"type": "response", "id": "register_0", "payload": {"pairingType": "PROMPT", "returnValue": True}}))
            f.read(1)  # says nothing more, until the client gives up and closes
        else:
            if reg["payload"].get("client-key") != KEY:
                c.sendall(frame({"type": "response", "id": "register_0", "payload": {"pairingType": "PROMPT", "returnValue": True}}))
            c.sendall(b"\x89\x00")  # a ping in between: must be ignored
            whole = json.dumps({"type": "registered", "id": "register_0", "payload": {"client-key": KEY}}).encode()
            c.sendall(frame(whole[:20], 0x01) + frame(whole[20:], 0x80))  # one message sent in two pieces
            for answer in ({"product_name": "webOSTV 3.0", "major_ver": "05", "minor_ver": "30.50\x1b[31m", "x" * 200: 1}, {"modelName": "FAKE-TV", "sdkVersion": "3.0.0"}):
                q = read_frame(f)
                SEEN.append(q)
                c.sendall(frame({"type": "response", "id": q["id"], "payload": answer}))
            SEEN.append(read_frame(f))
    c.close()


def run(how="", again=False, times=1, plain=True):
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(2)
    webos.PORTS = ((srv.getsockname()[1], False),)
    t = threading.Thread(target=fake_tv, args=(srv, how, times), daemon=True)
    t.start()
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            webos.pair("127.0.0.1", again, plain)
    finally:
        srv.close()
        t.join(5)
    return out.getvalue()


def fails(how, word, again=True):
    """The fake TV misbehaves: pair() must end in an error that holds this word, and leave the saved key alone."""
    before = open(webos.KEY_FILE).read()
    try:
        run(how, again, times=2)  # twice: what goes wrong before any prompt is tried once more with LG's standard request
        raise AssertionError(how + ": must not look like a success")
    except (OSError, ValueError) as e:
        assert word in str(e), (how, str(e))
        assert "\x1b" not in str(e) and len(str(e)) < 700, how + ": the error is shown clean and short"
    assert open(webos.KEY_FILE).read() == before, how + ": the saved key is untouched"


with tempfile.TemporaryDirectory() as tmp:
    webos.KEY_FILE, webos.TV_FILE = os.path.join(tmp, "webos_key.txt"), os.path.join(tmp, "tv_webos.txt")

    # First time: the TV prompts, the key is saved owner-only, the TV says what it is, the toast is sent.
    said = run()
    assert "press OK" in said and "New client key saved" in said and "OK: first connection done" in said, said
    assert open(webos.KEY_FILE).read() == KEY and open(webos.TV_FILE).read().startswith("127.0.0.1:")
    if os.name != "nt":
        assert stat.S_IMODE(os.stat(webos.KEY_FILE).st_mode) == 0o600 and stat.S_IMODE(os.stat(webos.TV_FILE).st_mode) == 0o600, "owner-only files"
    assert "FAKE-TV" in said and "webOSTV 3.0" in said, "model and version shown"
    assert "\x1b" not in said and "\\u001b" not in said and "30.50?[31m" in said, "what the TV says about itself is shown clean"
    assert KEY not in said and "127.0.0.1" not in said, "neither the key nor the address is printed"
    assert "in clear" in said, "a link without TLS is called that"
    reg = SEEN[0]["payload"]
    assert SEEN[0]["type"] == "register" and reg["pairingType"] == "PROMPT" and "client-key" not in reg
    assert reg["manifest"] == {"manifestVersion": 1, "appVersion": "1.1", "permissions": ["WRITE_NOTIFICATION_TOAST"]}, "first the small request: nothing signed, one permission"
    assert "only the note on the screen" in said and open(webos.TV_FILE).read().split()[1] == "small"
    assert SEEN[-1]["uri"] == "ssap://system.notifications/createToast"
    assert '"deviceOSReleaseVersion": "3.0.0?[1m"' in said and "11111111" not in said, "the TV's system is shown clean, its own id never"
    assert "--forget" in said, "it ends by saying how to clean up"

    # Second time, same address and port: the saved key is sent, the TV asks nothing.
    port = int(open(webos.TV_FILE).read().split()[0].split(":")[1])
    def again_on_same_port():
        srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); srv.bind(("127.0.0.1", port)); srv.listen(1)
        webos.PORTS = ((port, False),)
        t = threading.Thread(target=fake_tv, args=(srv, ""), daemon=True); t.start()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            webos.pair("127.0.0.1", plain=True)
        t.join(5); srv.close()
        return out.getvalue()
    del SEEN[:]
    said = again_on_same_port()
    assert SEEN[0]["payload"]["client-key"] == KEY and "the TV asked nothing" in said and "press OK" not in said, said

    # The saved key goes back only where it came from. Another port (so also: the plain port after a TLS pairing):
    del SEEN[:]
    said = run()
    assert "client-key" not in SEEN[0]["payload"] and "kept back" in said and "press OK" in said, said
    # ... another address:
    where = open(webos.TV_FILE).read()
    webos.write_private(webos.TV_FILE, where.replace("127.0.0.1", "192.168.9.9"))
    assert webos.saved()[1].startswith("192.168.9.9:")
    del SEEN[:]
    said = run()
    assert "client-key" not in SEEN[0]["payload"] and "kept back" in said, said
    # ... another certificate than the one remembered:
    webos.PORTS = ((port, False),)
    webos.write_private(webos.TV_FILE, f"127.0.0.1:{port} small " + "ab" * 32)
    del SEEN[:]
    said = again_on_same_port()
    assert "client-key" not in SEEN[0]["payload"] and "another certificate" in said, said
    # A key file that does not hold a key (edited, damaged) is not sent at all.
    webos.write_private(webos.KEY_FILE, "not a key\n../x")
    assert webos.saved() == ("", "", "", "")
    webos.write_private(webos.KEY_FILE, KEY)

    # A TV that does not take the small request: said in words, then LG's standard one is sent on a new connection.
    for how in ("wants signed", "mute", "old"):  # refused at once; not answered at all; and a TV that does not know "hello" either
        del SEEN[:]
        said = run(how, again=True, times=2)
        assert "signed" not in SEEN[0]["payload"]["manifest"] and SEEN[1]["payload"]["manifest"]["signatures"], how
        assert SEEN[1]["payload"]["manifest"]["permissions"] == ["WRITE_NOTIFICATION_TOAST"], "also there, nothing more is added to what LG signed"
        assert "does not take the small request" in said and "wide" in said and "OK: first connection done" in said, (how, said)
        assert open(webos.TV_FILE).read().split()[1] == "signed"
    # ... and the next time the same request that gave the key is used, with the key.
    port = int(open(webos.TV_FILE).read().split()[0].split(":")[1])
    del SEEN[:]
    said = again_on_same_port()
    assert SEEN[0]["payload"]["client-key"] == KEY and "signatures" in SEEN[0]["payload"]["manifest"] and "the TV asked nothing" in said, said

    # The port without TLS is used only when the owner says so. Without --plain: nothing is sent, and the reason is given.
    del SEEN[:]
    try:
        run(times=0, plain=False)
        raise AssertionError("the plain port must not be used unasked")
    except OSError as e:
        assert "--plain" in str(e) and "in clear" in str(e) and not SEEN, str(e)

    # --again: the saved key is not sent, the TV asks again.
    del SEEN[:]
    said = run(again=True)
    assert "client-key" not in SEEN[0]["payload"] and "press OK" in said and "kept back" not in said, said

    # Something that misbehaves as the TV: each case is a plain error, short, without control characters, key untouched.
    fails("refuse", "denied")                       # the owner presses "No"; the TV's words come with an escape sequence and 900 characters
    fails("huge", "too long")                       # a message announced as a million megabytes is not waited for
    fails("endless headers", "too long")            # nor are answer headers that never end
    fails("bad key", "does not look like one")      # a "key" with a path and a line break is not written to the file
    fails("not a message", "not a message")         # JSON that is not an object
    fails("not a websocket", "not a WebSocket")     # a wrong accept line
    webos.WAIT = 0.4
    fails("silent", "timed out")                    # nobody presses OK: it gives up after WAIT, in all
    webos.WAIT = 60

    # Nothing listens: a plain sentence with what was seen, not a traceback, and no full address in it.
    s = socket.socket(); s.bind(("127.0.0.1", 0)); closed = s.getsockname()[1]; s.close()
    webos.PORTS = ((closed, False),)
    webos.find = lambda *a, **k: []
    try:
        webos.pair("127.0.0.1", plain=True)
        raise AssertionError("no TV must not look like a success")
    except OSError as e:
        assert f"{closed} closed" in str(e) and "LG Connect Apps" in str(e) and "127.0.0.1" not in str(e), str(e)

    # --forget: both files go, and saying it twice is not an error.
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        webos.forget(); webos.forget()
    assert not os.path.exists(webos.KEY_FILE) and not os.path.exists(webos.TV_FILE)
    assert "webos_key.txt, tv_webos.txt" in out.getvalue() and "Nothing to delete" in out.getvalue() and "LG Connect Apps: Off" in out.getvalue()

# What answers at an address: a listening port is open, a port nobody holds is closed.
s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(1)
assert webos.port_state("127.0.0.1", s.getsockname()[1]) == "open" and webos.port_state("127.0.0.1", closed) == "closed"
s.close()

# Looking for the TV by its port, when it does not answer UPnP or its address changed: of the addresses next to this
# computer's own, only the one that listens is a candidate; the ones that refuse count as devices that are there.
# Loopback addresses only: this test never knocks on a real network.
s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(8)
webos.PORTS = ((s.getsockname()[1], False),)
doors, alive = webos.look(["127.0.0.77"], 1)
assert doors == ["127.0.0.1"] and alive >= 1, (doors, alive)
s.close()
assert webos.look([], 1) == ([], 0)
assert all(webos.at_home(a) for a in webos.own_networks()) and len(webos.own_networks()) <= 3

# Why it failed, from what was seen. Only the last number of an address is ever said.
tv, other = "192.168.2.34", "192.168.2.77"
assert ".77" in webos.advice({3001: "silent", 3000: "silent"}, True, [other], tv) and "192.168.2" not in webos.advice({3001: "silent"}, True, [other], tv)
assert "LG Connect Apps" in webos.advice({3001: "closed", 3000: "closed"}, True, [], tv)
assert "LG Connect Apps" in webos.advice({3001: "silent", 3000: "silent"}, True, [tv], tv), "the TV answers UPnP but not the service"
assert "different networks" in webos.advice({3001: "silent", 3000: "silent"}, False, [], tv)
assert "Nothing answers" in webos.advice({3001: "silent", 3000: "silent"}, True, [], tv)
assert "sees the home network" in webos.advice({3001: "silent", 3000: "silent"}, True, [], tv, alive=4), "other devices answer: the TV is the one missing"
assert "not the way an LG TV does (wrong?)" in webos.advice({3001: "silent", 3000: "open"}, True, [], tv, "wrong\x1b")
assert webos.last(tv) == ".34"

# Finding the TV: of two UPnP answers on the loopback address only the one with an LG SERVER line counts.
def upnp(sock, server):
    data, addr = sock.recvfrom(2000)
    assert data.startswith(b"M-SEARCH * HTTP/1.1")
    sock.sendto(b"HTTP/1.1 200 OK\r\nSERVER: " + server + b"\r\nST: upnp:rootdevice\r\n\r\n", addr)

for server, home, expected in ((b"WebOS/4.1.0 UPnP/1.0 webOSTV/1.0", True, ["127.0.0.1"]), (b"Linux UPnP/1.0 Sonos/70.3", True, []),
                               (b"WebOS/4.1.0 UPnP/1.0 webOSTV/1.0", False, [])):  # the last: an LG answer from an address that is not home
    saved_home = webos.HOME
    if not home:
        webos.HOME = webos.HOME[:3]
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.bind(("127.0.0.1", 0))
    t = threading.Thread(target=upnp, args=(u, server), daemon=True); t.start()
    assert real_find(("127.0.0.1", u.getsockname()[1]), 1.0) == expected, (server, home)
    t.join(2); u.close()
    webos.HOME = saved_home

# Standard library only, nothing that downloads or starts programs, no dynamic code.
src = open(webos.__file__, encoding="utf-8").read()
assert not any(w in src for w in ("urllib", "subprocess", "os.system", "http.client", "eval(", "exec(", "pickle", "shell")), "webos.py only talks to the TV"
print("all checks passed")
