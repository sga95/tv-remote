# SPDX-License-Identifier: AGPL-3.0-or-later
"""The first start, as a person does it, on a computer that has Python and nothing else for the remote.
Run: python test_first_start.py

It makes the download (make_package.py), unzips it into a folder with a space and an accent in its name, starts the file a
person would start (lg-start.cmd on Windows, lg.sh elsewhere) and plays the two others: a stand-in LG TV on this computer's
own address, found and asked as a real one, and a phone that opens the link under the square and presses a key.
It must end with the key at the TV, two questions on the TV's screen and no more, and nothing left running.
Repository only. It needs a computer with a home address (10.x, 172.16-31.x, 192.168.x). About 30 seconds."""
import base64, contextlib, hashlib, json, os, queue, re, runpy, shutil, socket, ssl, struct, subprocess, sys, tempfile, threading, time, zipfile
import urllib.error, urllib.request

here = os.path.dirname(os.path.abspath(__file__))
WIN = os.name == "nt"
KEY = "0123456789abcdef0123456789abcdef"
asked, pressed, notes = [], [], []  # what the TV saw: the permissions of each question, the keys, the notes on its screen
setup = runpy.run_path(os.path.join(here, "setup.py"), run_name="setup")
web = runpy.run_path(os.path.join(here, "webos.py"), run_name="webos")
me = web["home_address"]()
if not web["at_home"](me):
    sys.exit("this computer has no home address: the test cannot run here")


def frame(obj):
    data = json.dumps(obj).encode()
    return b"\x81" + (bytes([len(data)]) if len(data) < 126 else b"\x7e" + struct.pack(">H", len(data))) + data


def read_frame(f):
    b0, b1 = f.read(2)
    n = b1 & 0x7F
    n = struct.unpack(">H", f.read(2))[0] if n == 126 else struct.unpack(">Q", f.read(8))[0] if n == 127 else n
    mask = f.read(4)
    data = bytes(b ^ mask[i % 4] for i, b in enumerate(f.read(n)))
    return data if b0 & 15 == 1 else read_frame(f)  # pings and their answers are not for the TV's screen


def visit(raw, ctx):
    """One connection to the stand-in TV, over TLS, as an LG answers it."""
    with contextlib.suppress(OSError, ValueError, IndexError), ctx.wrap_socket(raw, server_side=True) as c:
        f, head = c.makefile("rb"), b""
        while not head.endswith(b"\r\n\r\n"):
            head += f.readline() or f.read(-1)[:1] or b"\r\n\r\n"
        key = re.search(rb"(?i)sec-websocket-key: (\S+)", head)[1]
        accept = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest())
        c.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + accept + b"\r\n\r\n")
        while b"pointer.sock" in head:
            pressed.append(re.search(rb"name:(\S+)", read_frame(f))[1].decode())
        while True:
            q = json.loads(read_frame(f))
            body, uri = q.get("payload") or {}, q.get("uri", "")
            if q["type"] == "hello":
                c.sendall(frame({"type": "hello", "id": q["id"], "payload": {"deviceOS": "webOS", "deviceOSVersion": "3.4.3", "deviceOSReleaseVersion": "3.4.3"}}))
            elif q["type"] == "register":
                if body.get("client-key") != KEY or (asked and len(asked) < 2):
                    asked.append(body["manifest"]["permissions"])
                    c.sendall(frame({"type": "response", "id": q["id"], "payload": {"pairingType": "PROMPT", "returnValue": True}}))
                    time.sleep(1)  # the person reaches for the TV's remote and presses OK
                c.sendall(frame({"type": "registered", "id": q["id"], "payload": {"client-key": KEY}}))
            else:
                if uri.endswith("createToast"):
                    notes.append(body.get("message"))
                c.sendall(frame({"type": "response", "id": q["id"], "payload": {"returnValue": True, "modelName": "STAND-IN", "launchPoints": [], "volume": 10,
                                 "socketPath": f"wss://{me}:3001/resources/abc/netinput.pointer.sock"}}))


def tv(ctx):
    srv = socket.create_server((me, 3001))
    while True:
        raw, _ = srv.accept()
        threading.Thread(target=visit, args=(raw, ctx), daemon=True).start()


def upnp():
    """The TV's answer to "who is there?" on the home network."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("", 1900))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton("239.255.255.250") + socket.inet_aton(me))
    while True:
        with contextlib.suppress(OSError):
            data, who = s.recvfrom(2000)
            if data.startswith(b"M-SEARCH"):
                out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                out.bind((me, 0))
                out.sendto(b"HTTP/1.1 200 OK\r\nSERVER: WebOS/4.1.0 UPnP/1.0\r\nST: ssdp:all\r\n\r\n", who)
                out.close()


def certificate(folder):
    """setup.py's own certificate step, in a folder: on Windows it is Windows that makes it. Read back by Python's TLS."""
    g = setup["step_cert"].__globals__
    g["D"] = folder
    assert setup["step_cert"](me) is True, "no certificate"
    assert setup["cert_ip"]() == me and not setup["windows_cert"].__globals__["read"]("nothing"), "the certificate says which address it is for"
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(os.path.join(folder, "cert.pem"), os.path.join(folder, "key.pem"))
    return ctx


work = os.path.realpath(tempfile.mkdtemp())
box = os.path.join(work, "my dòwnloads")
os.mkdir(box)
t0, lines, screen = time.time(), queue.Queue(), []
run = None
try:
    threading.Thread(target=tv, args=(certificate(work),), daemon=True).start()
    threading.Thread(target=upnp, daemon=True).start()
    subprocess.run([sys.executable, os.path.join(here, "make_package.py"), "0.0.0"], check=True, stdout=subprocess.DEVNULL)
    made = os.path.join(here, "dist", "tv-remote-0.0.0.zip")
    zipfile.ZipFile(made).extractall(box)
    os.remove(made)
    os.remove(made + ".sha256")
    folder = os.path.join(box, "tv-remote-0.0.0")
    env = dict(os.environ, PYTHONIOENCODING="")
    if WIN:  # as on a computer without git and openssl: only Windows' own folders and Python on the path
        keep = [os.environ["SystemRoot"], os.path.dirname(sys.executable), os.path.dirname(shutil.which("py") or sys.executable)]
        env["PATH"] = os.pathsep.join(d for d in os.environ["PATH"].split(os.pathsep) if any(d.lower().startswith(k.lower()) for k in keep))
        assert not shutil.which("git", path=env["PATH"]) and not shutil.which("openssl", path=env["PATH"]), "git or openssl is still on the path"
    run = subprocess.Popen(["cmd", "/c", "lg-start.cmd"] if WIN else ["sh", "lg.sh"], cwd=folder, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=not WIN)
    threading.Thread(target=lambda: ([lines.put(l) for l in run.stdout], lines.put(None)), daemon=True).start()

    def until(word, seconds=60):
        """The window's lines up to the one that holds the word."""
        end = time.time() + seconds
        while True:
            try:
                l = lines.get(timeout=max(end - time.time(), 0.1))
            except queue.Empty:
                l = None
            if l is None:
                sys.exit("\n".join(screen) + f"\n\nFAILED: the window never said: {word}")
            screen.append(l.decode("utf-8", errors="replace").rstrip())
            if word in screen[-1]:
                return screen[-1]

    until("OK: first connection done.")
    link = until(f"https://{me}:8765/").strip()
    until("never photograph")
    phone = ssl.create_default_context(cafile=os.path.join(folder, "cert.pem"))  # the phone accepted this certificate, and no other
    jar = urllib.request.HTTPCookieProcessor()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=phone), jar)
    link = re.search(r"https://[\w.:/-]+", link)[0]
    page = opener.open(link, timeout=15)
    home = page.geturl()
    assert b"SGA SecRemote" in page.read() and home != link, "the link pairs the phone and opens the remote"
    assert opener.open(urllib.request.Request(f"{home.rstrip("/")}/key/Home", method="POST"), timeout=15).read() == b"ok"
    end = time.time() + 5
    while not pressed and time.time() < end:
        time.sleep(0.05)
    assert pressed == ["HOME"], pressed
    assert len(asked) == 2, "two questions on the TV's screen, no more: %s" % asked
    assert "SGA SecRemote connected" in notes and "SGA SecRemote: a phone was paired" in notes, notes
    try:
        opener.open(link, timeout=15)
        sys.exit("FAILED: the link opened twice")
    except urllib.error.HTTPError as e:
        assert e.code == 404, "the link works once"
    stop = [["cmd", "/c", "lg-stop.cmd"]] if WIN else [["sh", "lg.sh", "stop"]]
    said = subprocess.run(stop[0], cwd=folder, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=60).stdout.decode("utf-8", errors="replace")
    if WIN:  # elsewhere it only says what still runs, and the person closes that window
        assert "ALL OFF." in said and "NOT ALL OFF" not in said, said
finally:
    if run and run.poll() is None:
        if WIN:
            subprocess.run(["taskkill", "/PID", str(run.pid), "/T", "/F"], capture_output=True)
        else:
            os.killpg(run.pid, 15)  # the window and what it started
        run.wait(20)
    shutil.rmtree(work, ignore_errors=True)
print("\n".join(l for l in screen if l.strip() and not re.search(r"https://|[█▀▄]|([0-9A-F]{2}:){8}", l)))
print(f"\nfirst start: passed in {time.time() - t0:.0f} s. Installed for it: nothing but Python. Two questions on the TV, one key pressed.")
