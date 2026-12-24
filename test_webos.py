# SPDX-License-Identifier: AGPL-3.0-or-later
"""Self-check of webos.py against a fake LG TV on the loopback address. Run: python test_webos.py
The fake TV speaks plain WebSocket: it shows the prompt, gives a client key, answers two questions and takes a toast.
No real TV, no network beyond 127.0.0.1, files only in a temporary folder."""
import base64, contextlib, hashlib, importlib.util, io, json, os, socket, stat, struct, tempfile, threading

# Loaded by its path, as test_remote_fast.py does: that test allows only standard-library names after "import".
_spec = importlib.util.spec_from_file_location("webos", os.path.join(os.path.dirname(os.path.abspath(__file__)), "webos.py"))
webos = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(webos)
real_find = webos.find

KEY = "fake-client-key-0123"
SEEN = []  # what the fake TV received, in order


def frame(obj):
    data = json.dumps(obj).encode()
    head = bytes([0x81]) + (bytes([len(data)]) if len(data) < 126 else bytes([126]) + struct.pack(">H", len(data)))
    return head + data


def read_frame(f):
    b0, b1 = f.read(2)
    n = b1 & 0x7F
    n = struct.unpack(">H", f.read(2))[0] if n == 126 else struct.unpack(">Q", f.read(8))[0] if n == 127 else n
    assert b1 & 0x80, "a client must mask its frames"
    mask = f.read(4)
    return json.loads(bytes(b ^ mask[i % 4] for i, b in enumerate(f.read(n))))


def fake_tv(srv, refuse=False):
    c, _ = srv.accept()
    f = c.makefile("rb")
    head = b""
    while not head.endswith(b"\r\n\r\n"):
        head += f.read(1)
    key = [l.split(b": ")[1] for l in head.split(b"\r\n") if l.lower().startswith(b"sec-websocket-key")][0]
    accept = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
    c.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + accept + b"\r\n\r\n")
    reg = read_frame(f)
    SEEN.append(reg)
    if refuse:
        c.sendall(frame({"type": "error", "id": "register_0", "error": "403 User denied access"}))
    else:
        if reg["payload"].get("client-key") != KEY:
            c.sendall(frame({"type": "response", "id": "register_0", "payload": {"pairingType": "PROMPT", "returnValue": True}}))
        c.sendall(b"\x89\x00")  # a ping in between: must be ignored
        c.sendall(frame({"type": "registered", "id": "register_0", "payload": {"client-key": KEY}}))
        for answer in ({"product_name": "webOSTV 3.0", "major_ver": "05", "minor_ver": "30.50", "x" * 200: 1}, {"modelName": "FAKE-TV", "sdkVersion": "3.0.0"}):
            q = read_frame(f)
            SEEN.append(q)
            c.sendall(frame({"type": "response", "id": q["id"], "payload": answer}))
        SEEN.append(read_frame(f))
    c.close()


def run(refuse=False, again=False):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    webos.PORTS = ((srv.getsockname()[1], False),)
    t = threading.Thread(target=fake_tv, args=(srv, refuse), daemon=True)
    t.start()
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            webos.pair("127.0.0.1", again)
    finally:
        t.join(5)
        srv.close()
    return out.getvalue()


with tempfile.TemporaryDirectory() as tmp:
    webos.KEY_FILE, webos.TV_FILE = os.path.join(tmp, "webos_key.txt"), os.path.join(tmp, "tv_webos.txt")

    # First time: the TV prompts, the key is saved owner-only, the TV says what it is, the toast is sent.
    said = run()
    assert "press OK" in said and "New client key saved" in said and "OK: first connection done" in said, said
    assert open(webos.KEY_FILE).read() == KEY and open(webos.TV_FILE).read().startswith("127.0.0.1:")
    if os.name != "nt":
        assert stat.S_IMODE(os.stat(webos.KEY_FILE).st_mode) == 0o600, "the key file is owner-only"
    assert "FAKE-TV" in said and "webOSTV 3.0" in said, "model and version shown"
    assert KEY not in said and "127.0.0.1" not in said, "neither the key nor the address is printed"
    reg = SEEN[0]["payload"]
    assert SEEN[0]["type"] == "register" and reg["pairingType"] == "PROMPT" and "client-key" not in reg and reg["manifest"]["signatures"]
    assert SEEN[-1]["uri"] == "ssap://system.notifications/createToast"

    # Second time: the saved key is sent, the TV asks nothing.
    del SEEN[:]
    said = run()
    assert SEEN[0]["payload"]["client-key"] == KEY and "the TV asked nothing" in said and "press OK" not in said, said

    # --again: the saved key is not sent, the TV asks again.
    del SEEN[:]
    said = run(again=True)
    assert "client-key" not in SEEN[0]["payload"] and "press OK" in said, said

    # The owner presses "No" on the TV: an error, and the saved key is left alone.
    try:
        run(refuse=True, again=True)
        raise AssertionError("a refusal must not look like a success")
    except OSError as e:
        assert "denied" in str(e)
    assert open(webos.KEY_FILE).read() == KEY

    # Nothing listens: a plain sentence with what was seen, not a traceback, and no full address in it.
    s = socket.socket(); s.bind(("127.0.0.1", 0)); closed = s.getsockname()[1]; s.close()
    webos.PORTS = ((closed, False),)
    webos.find = lambda *a, **k: []
    try:
        webos.pair("127.0.0.1")
        raise AssertionError("no TV must not look like a success")
    except OSError as e:
        assert f"{closed} closed" in str(e) and "LG Connect Apps" in str(e) and "127.0.0.1" not in str(e), str(e)

# What answers at an address: a listening port is open, a port nobody holds is closed.
s = socket.socket(); s.bind(("127.0.0.1", 0)); s.listen(1)
assert webos.port_state("127.0.0.1", s.getsockname()[1]) == "open" and webos.port_state("127.0.0.1", closed) == "closed"
s.close()

# Why it failed, from what was seen. Only the last number of an address is ever said.
tv, other = "192.0.2.34", "192.0.2.77"
assert ".77" in webos.advice({3001: "silent", 3000: "silent"}, True, [other], tv) and "192.0.2" not in webos.advice({3001: "silent"}, True, [other], tv)
assert "LG Connect Apps" in webos.advice({3001: "closed", 3000: "closed"}, True, [], tv)
assert "LG Connect Apps" in webos.advice({3001: "silent", 3000: "silent"}, True, [tv], tv), "the TV answers UPnP but not the service"
assert "different networks" in webos.advice({3001: "silent", 3000: "silent"}, False, [], tv)
assert "Nothing answers" in webos.advice({3001: "silent", 3000: "silent"}, True, [], tv)
assert webos.last(tv) == ".34"

# Finding the TV: of two UPnP answers on the loopback address only the one with an LG SERVER line counts.
def upnp(sock, server):
    data, addr = sock.recvfrom(2000)
    assert data.startswith(b"M-SEARCH * HTTP/1.1")
    sock.sendto(b"HTTP/1.1 200 OK\r\nSERVER: " + server + b"\r\nST: upnp:rootdevice\r\n\r\n", addr)

for server, expected in ((b"WebOS/4.1.0 UPnP/1.0 webOSTV/1.0", ["127.0.0.1"]), (b"Linux UPnP/1.0 Sonos/70.3", [])):
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.bind(("127.0.0.1", 0))
    t = threading.Thread(target=upnp, args=(u, server), daemon=True); t.start()
    assert real_find(("127.0.0.1", u.getsockname()[1]), 1.0) == expected, server
    t.join(2); u.close()

# Standard library only, and nothing that downloads or starts programs.
src = open(webos.__file__, encoding="utf-8").read()
assert not any(w in src for w in ("urllib", "subprocess", "os.system", "http.client")), "webos.py only talks to the TV"
print("all checks passed")
