# SPDX-License-Identifier: AGPL-3.0-or-later
"""Guided setup for SGA SecRemote, the local TV remote. Run: python setup.py

It walks through six steps, each one a function below (step_verify ... step_test), and main() runs them in order:
check the downloaded files, find adb, find the TV, create the certificate, create the two secrets, run the self-check.
Everything it writes is a small text file next to this script; remote_fast.py reads those files when it starts.
Two ways, asked at the start: all-in-one (it finds the TV by itself, remembers it, and ends by starting the remote and
showing a QR code that pairs the phone) or manual (you type the TV address and choose each step, as before).
python setup.py --manual  goes straight to the manual way.
python setup.py --install  is the all-in-one way without the last question: install.cmd (Windows) runs it, then starts the
remote at sign-in and shows the QR code itself.

Safe to run again: it never overwrites an existing secret, certificate or setting.
python setup.py --check  does not change anything: it looks at everything that can go wrong and says what to do.
python setup.py --pair   shows a one-time QR code that pairs one more phone (valid once, for 10 minutes).
Works the same on Windows, macOS and Linux.
Standard library only. It does not change firewall, startup or system settings: it prints the commands for you to run."""
import contextlib, io, ipaddress, hashlib, json, os, re, secrets, shutil, socket, ssl, subprocess, sys, tempfile, textwrap, time

D = os.path.dirname(os.path.abspath(__file__))  # the folder this script is in: every file is read and written here
# Word list for the secrets: words are far easier to read and type than random letters. The list has 139 different
# words, so each random word adds log2(139) = 7.12 bits; SECRET_WORDS = 9 words give 64.07 bits, at least 64 even if
# the lockout were bypassed (five words gave only 35.6). The longest secret, 9 words of 10 letters and 8 dashes, has 98
# characters: within the 128 the phone apps accept in a pairing link.
SECRET_WORDS = 9
WORDS = """albero ape arancia asino aquila bacio barca bosco burro cane casa cavallo cielo cigno cinema colle corda
cuore delfino dado faro fiore fiume foglia formica fragola freccia fuoco gatto gelato giglio giardino lago lampada
leone libro luna maglia mare mela miele monte nave nebbia neve nido nuvola oca orso ombra onda orologio ostrica
palla panda pane penna pesce piazza pino pioggia pizza ponte porta prato pulce quadro rana razzo riso rosa ruota
sabbia sale scala scoiattolo sedia sole stella strada tavolo tazza tenda tigre torre tulipano uccello uva valle vento
verde volpe zebra zucca amico arco bandiera biscotto bottone campana candela castello cometa conchiglia cuscino diamante
estate farfalla fontana gabbiano gufo isola lepre limone lupo mulino notte olivo pantera papavero pennello pera
pinguino piuma prugna razza rondine sentiero serpente sirena tartaruga tempesta topo tramonto trota uovo vela violino zaino""".split()
NOWIN = 0x08000000 if os.name == "nt" else 0  # Windows: run helper programs without opening a console window
PY = "python" if os.name == "nt" else "python3"  # the command name to type, as the guide uses it on each system
PORT = 8765  # the remote's port (remote_fast.py)
PAIR_SECONDS = 600  # a pairing code works once, for 10 minutes


def say(m=""):
    """Print a line at once (flush), so the text shows before the next question."""
    print(m, flush=True)


def ask(q, default=""):
    """Ask a question; an empty answer means the default shown in [brackets]."""
    a = input(f"{q}" + (f" [{default}]" if default else "") + ": ").strip()
    return a or default


def path(name):
    """Full path of a file next to this script."""
    return os.path.join(D, name)


def read(name):
    """Content of a setting file, or "" if it does not exist yet."""
    return open(path(name)).read().strip() if os.path.exists(path(name)) else ""


def run(cmd, **k):
    """Run a program given as a list of arguments (never through a shell) and capture what it prints."""
    return subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=k.pop("timeout", 20), creationflags=NOWIN, **k)


def step_verify():
    """If SHA256SUMS is present, every listed file must match before anything is configured."""
    say("1. Checking the package files against SHA256SUMS")
    if not os.path.exists(path("SHA256SUMS")):
        say("   no SHA256SUMS next to this script (running from a clone): skipped")
        return
    for line in open(path("SHA256SUMS")):
        if not line.strip():
            continue
        digest, name = line.split(None, 1)
        name = name.strip().lstrip("*")
        got = hashlib.sha256(open(path(name), "rb").read()).hexdigest() if os.path.exists(path(name)) else ""
        if got.lower() != digest.lower():
            sys.exit(f"   STOP: {name} does not match SHA256SUMS. Download the package again from the official page.")
    say("   all files match")


def step_adb():
    """Find a working adb: the saved path, then PATH, then ask. Saves the path in adb.txt unless plain "adb" already works."""
    say("2. Android Debug Bridge (adb)")
    usual = [os.path.expanduser(p) for p in ("~/platform-tools/adb", "~/Downloads/platform-tools/adb", "~/Library/Android/sdk/platform-tools/adb")]
    # Windows: in the user's own folder. A folder made straight on C:\ can be changed by every account on the computer.
    usual += [os.path.expanduser(r"~\platform-tools\adb.exe"), "/opt/homebrew/bin/adb", "/usr/local/bin/adb"]
    found = read("adb.txt") or shutil.which("adb") or next((p for p in usual if os.path.exists(p)), "")
    while True:
        if found:
            try:
                if "Android Debug Bridge" in run([found, "version"]).stdout:
                    break
            except (OSError, subprocess.TimeoutExpired):
                pass
        say("   adb was not found. It is part of Google's free \"platform-tools\":")
        say("     " + {"win32": "download \"SDK Platform-Tools for Windows\" from developer.android.com/tools/releases/platform-tools, unzip it in your user folder (C:\\Users\\<you>\\platform-tools), not straight on C:\\",
                       "darwin": "download \"SDK Platform-Tools for Mac\" from developer.android.com/tools/releases/platform-tools and unzip it in your home folder"}.get(
                           sys.platform, "install it with the system's package manager, for example:  sudo apt install adb  (or android-tools)"))
        found = ask("   Then type the full path to adb here (or drag the adb file into this window)")
        if not found:
            sys.exit("   adb is required. Install platform-tools and run setup again.")
        found = os.path.abspath(found.strip('"'))  # accept a path pasted with quotes or a relative one
    if found != "adb" and not shutil.which("adb") == found:
        open(path("adb.txt"), "w").write(found)
    say(f"   using {found}")
    return found


def find_tvs():
    """The devices with network debugging on, found by precheck.py --tvs (it only looks). [] when it is not there or fails."""
    if not os.path.exists(path("precheck.py")):
        return []
    try:
        found = json.loads(run([sys.executable, path("precheck.py"), "--tvs"], timeout=60).stdout or "[]")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return []
    good = []
    for t in found if isinstance(found, list) else []:
        try:
            if isinstance(t, dict) and ipaddress.ip_address(t.get("address", "")).is_private:
                good.append({"address": t["address"], "name": str(t.get("name") or ""), "model": str(t.get("model") or ""),
                             "id": str(t.get("id") or "") if re.fullmatch(r"[0-9a-f]{64}", str(t.get("id") or "")) else ""})
        except ValueError:
            pass   # anything that is not a home-network address is left out
    return good


def remember_tv(ip, found=None):
    """Save the TV's identity (the SHA-256 of its Cast id, from precheck.py) in tv_id.txt. With it the remote finds the TV
    again by itself when the router gives it a new address (DHCP). Only the hash is saved; nothing is sent anywhere."""
    found = find_tvs() if found is None else found
    ident = next((t["id"] for t in found if t["address"] == ip and t["id"]), "")
    if ident:
        with open(path("tv_id.txt"), "w") as f:
            f.write(ident)
        say("   remembered this TV: if the router gives it a new address, the remote finds it again by itself")
    else:
        say("   this TV does not say who it is on the network (no Google Cast), so the remote cannot follow it to a new address.")
        say("   Give the TV a fixed address in your router (docs/troubleshooting.md, \"When addresses change\").")


def pick_tv():
    """Look for the TV and let the person choose it by name. "" = type the address instead."""
    if not sys.stdin.isatty():
        return ""   # run by a script: no questions, the address comes from tv.txt or from the line below
    say("   Looking for your TV on the home network (about 10 seconds). Keep the TV switched on...")
    found = find_tvs()
    if not found:
        say("   No TV with network debugging was found. That is fine: type its address below.")
        say("   (On the TV: Settings, Network, your Wi-Fi, IP address. And check that network debugging is ON, docs/install.md, Step 1.)")
        return ""
    for n, t in enumerate(found, 1):
        what = (t["name"] or "a device with network debugging on") + (f" ({t['model']})" if t["model"] else "")
        say(f"     {n}. {what}, address ending ...{t['address'].rsplit('.', 1)[-1]}")
    if len(found) == 1:
        a = ask("   Is this your TV? Press Enter for yes, or type n to type the address yourself", "Y")
        ip = "" if a.lower().startswith("n") else found[0]["address"]
    else:
        a = ask(f"   Which one is your TV? Type its number (1 to {len(found)}), or press Enter to type the address yourself")
        ip = found[int(a) - 1]["address"] if a.isdigit() and 1 <= int(a) <= len(found) else ""
    if ip:
        remember_tv(ip, found)
    return ip


def step_tv(adb, manual=False):
    """Find the TV (or ask for its address, home-network addresses only), save it in tv.txt and try a first connection."""
    say("3. Your TV")
    cur = read("tv.txt")
    if cur:
        say(f"   tv.txt already set to {cur}: kept")
        if not read("tv_id.txt") and sys.stdin.isatty() and (not manual or ask(
                "   Remember this TV, so the remote finds it again if the router gives it a new address? It looks on the home network once. Y/n", "Y").lower()[:1] != "n"):
            say("   Looking for it on the home network (about 10 seconds)...")
            remember_tv(cur.split(":")[0])
        return cur.split(":")[0]
    ip = "" if manual else pick_tv()
    typed = not ip
    while not ip:
        ip = ask("   TV address on your home network (TV settings > network; example 192.168.1.50)")
        try:
            if ipaddress.ip_address(ip).is_private:
                break
        except ValueError:
            pass
        say("   that is not a private home-network address, try again")
        ip = ""
    open(path("tv.txt"), "w").write(f"{ip}:5555")
    if typed and sys.stdin.isatty() and ask(
            "   Remember this TV, so the remote finds it again if the router gives it a new address? It looks on the home network once. Y/n", "Y").lower()[:1] != "n":
        say("   Looking for it on the home network (about 10 seconds)...")
        remember_tv(ip)
    tv_state(adb, f"{ip}:5555", tries=4)
    return ip


def tv_state(adb, tv, tries=1):
    """Connect to the TV and say, in plain words, what is wrong if it does not answer. Returns True when the TV is ready.
    With tries > 1 it waits for you to fix the problem and press Enter."""
    for left in range(tries, 0, -1):
        out = run([adb, "connect", tv]).stdout.strip()
        state = run([adb, "-s", tv, "get-state"]).stdout.strip()
        if state == "device":
            say(f"   the TV answers ({out or 'connected'})")
            return True
        low = (out + " " + state).lower()
        if "unauthorized" in low:
            say("   The TV is asking for permission. LOOK AT THE TV SCREEN: a box says \"Allow debugging?\".")
            say("   Tick \"Always allow from this computer\", then choose OK.")
        elif "refused" in low or "failed" in low or "cannot connect" in low or "no route" in low or "timed out" in low:
            say("   The TV does not answer. Check: (1) the TV is switched ON, not in standby, (2) debugging is ON in its")
            say("   developer options (docs/install.md, step 1), (3) the address is right, (4) the TV and this computer are on the same Wi-Fi.")
        else:
            say(f"   adb says: {out or 'no answer'}. Wake the TV with its own remote and check that debugging is ON.")
        if left == 1:
            break
        try:
            if input("   Fix it, then press Enter to try again (or type s and Enter to skip): ").strip().lower().startswith("s"):
                break
        except EOFError:
            break
    say(f"   Not connected yet. You can continue: run  {PY} setup.py --check  later to see what is still wrong.")
    return False


def lan_ip(tv_ip):
    """This computer's address on the network that leads to the TV. A UDP "connect" sends nothing; it only picks the network card."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.connect((tv_ip, 1))
    return s.getsockname()[0]


def openssl_bin():
    """openssl on PATH, or the copy that ships with Git for Windows. "" if neither exists."""
    return shutil.which("openssl") or next((p for p in (r"C:\Program Files\Git\usr\bin\openssl.exe", r"C:\Program Files\Git\mingw64\bin\openssl.exe") if os.path.exists(p)), "")


def cert_der():
    """The certificate in cert.pem (its first one) as it travels: DER. b"" if there is none."""
    m = re.search(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----", read("cert.pem"), re.S)
    try:
        return ssl.PEM_cert_to_DER_cert(m.group(0)) if m else b""
    except ValueError:
        return b""


def cert_ip():
    """The address the saved certificate was made for ("" if it cannot be read): in its subjectAltName (2.5.29.17), one
    entry of type IP address (0x87), four bytes. Read here, so that a computer without openssl can tell too."""
    m = re.search(rb"\x55\x1d\x11\x04.\x30.\x87\x04(.{4})", cert_der(), re.S)
    return socket.inet_ntoa(m.group(1)) if m else ""


def cert_fingerprint():
    """SHA-256 of the certificate in cert.pem, as browsers show it: 32 pairs of hex digits. The same number the phone apps
    pin (cert_pin in remote_fast.py). "" if cert.pem holds no certificate."""
    der = cert_der()
    d = hashlib.sha256(der).hexdigest().upper() if der else ""
    return ":".join(d[i:i + 2] for i in range(0, len(d), 2))


# On Windows the certificate is made by Windows itself (.NET Framework 4.7.2 or later, part of Windows 10 since 2018), so
# nothing has to be installed for it: 2048-bit RSA, one year, this computer's address in it, the same as openssl's. The key has no name, so Windows keeps no copy of it. Certificate and key
# come back on this program's pipe, never on a command line or in a temporary file; the address goes in the environment.
WIN_CERT = """$ErrorActionPreference='Stop'
$c='System.Security.Cryptography.'; $x=$c+'X509Certificates.'
$p=New-Object ($c+'CngKeyCreationParameters'); $p.ExportPolicy='AllowPlaintextExport'
$p.Parameters.Add((New-Object ($c+'CngProperty') -ArgumentList 'Length',([BitConverter]::GetBytes(2048)),'None'))
$k=[System.Security.Cryptography.CngKey]::Create([System.Security.Cryptography.CngAlgorithm]::Rsa,[NullString]::Value,$p)
$r=New-Object ($c+'RSACng') -ArgumentList $k
$q=New-Object ($x+'CertificateRequest') -ArgumentList 'CN=tv-remote',$r,([System.Security.Cryptography.HashAlgorithmName]::SHA256),([System.Security.Cryptography.RSASignaturePadding]::Pkcs1)
$s=New-Object ($x+'SubjectAlternativeNameBuilder'); $s.AddIpAddress([Net.IPAddress]::Parse($env:SGA_IP))
$q.CertificateExtensions.Add($s.Build($false))
$q.CertificateExtensions.Add((New-Object ($x+'X509BasicConstraintsExtension') -ArgumentList $true,$false,0,$true))
$q.CertificateExtensions.Add((New-Object ($x+'X509SubjectKeyIdentifierExtension') -ArgumentList $q.PublicKey,$false))
$n=[DateTimeOffset]::UtcNow; $e=$q.CreateSelfSigned($n.AddMinutes(-5),$n.AddDays(365))
[Convert]::ToBase64String($e.RawData)
[Convert]::ToBase64String($k.Export([System.Security.Cryptography.CngKeyBlobFormat]::Pkcs8PrivateBlob))"""


def windows_cert(me):
    """cert.pem and key.pem made by Windows itself. Returns what went wrong, "" when both are written."""
    try:
        r = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", WIN_CERT], timeout=60, env=dict(os.environ, SGA_IP=me))
    except (OSError, subprocess.SubprocessError) as e:
        return type(e).__name__
    out = r.stdout.split()
    if r.returncode or len(out) != 2:
        return (r.stderr.strip() or "Windows gave no certificate")[:200]
    for name, kind, body in (("key.pem", "PRIVATE KEY", out[1]), ("cert.pem", "CERTIFICATE", out[0])):
        with open(path(name), "w") as f:
            f.write(f"-----BEGIN {kind}-----\n" + "\n".join(textwrap.wrap(body, 64)) + f"\n-----END {kind}-----\n")
    return ""


def step_cert(tv_ip):
    """Create the TLS certificate for this computer's home-network address: Windows makes it by itself, elsewhere
    openssl does. Returns False if it could not."""
    say("4. Encrypted connection (TLS certificate)")
    if os.path.exists(path("cert.pem")) and os.path.exists(path("key.pem")):
        old, me = cert_ip(), lan_ip(tv_ip)
        if not old or old == me:
            say("   certificate already there: kept")
            return True
        say(f"   The certificate was made for the address {old}, but this computer is now {me}: the router gave it a new address (DHCP),")
        say("   and the phone would show an error. A new certificate fixes it; then pair the phone again (the QR code does it).")
        try:
            again = input("   Make a new certificate now? [Y/n]: ").strip().lower()
        except EOFError:
            again = "n"
        if again.startswith("n"):
            return True
        os.replace(path("cert.pem"), path("cert.pem.old"))
        os.replace(path("key.pem"), path("key.pem.old"))
        say("   old certificate kept as cert.pem.old and key.pem.old")
    me = lan_ip(tv_ip)
    if WIN:  # every Windows computer the same way: nothing to install for it
        why = windows_cert(me)
        if not why:
            say(f"   created by Windows for this computer's address {me}, valid one year")
            say("   If this computer's address changes, run setup again: it notices and offers a new one.")
            return True
        say(f"   Windows did not make it ({why}): trying openssl")
    ssl_bin = openssl_bin()
    if not ssl_bin:
        say("   openssl not found (most Linux and macOS systems have it; on Windows it comes with Git for Windows).")
        say("   Install it, then run setup again. The remote never starts without a certificate.")
        return False
    r = run([ssl_bin, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "365", "-keyout", path("key.pem"), "-out", path("cert.pem"),
             "-subj", "/CN=tv-remote", "-addext", f"subjectAltName=IP:{me}"], timeout=60)
    ok = os.path.exists(path("cert.pem")) and os.path.exists(path("key.pem"))
    if not ok:  # an older openssl, or the LibreSSL of macOS, may not know -addext: the same request through a small config file
        with tempfile.TemporaryDirectory() as t:
            cfg = os.path.join(t, "req.cnf")
            with open(cfg, "w") as f:
                f.write(f"[req]\ndistinguished_name=dn\nx509_extensions=v3\nprompt=no\n[dn]\nCN=tv-remote\n[v3]\nsubjectAltName=IP:{me}\n")
            r = run([ssl_bin, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "365", "-keyout", path("key.pem"),
                     "-out", path("cert.pem"), "-config", cfg], timeout=60)
        ok = os.path.exists(path("cert.pem")) and os.path.exists(path("key.pem"))
    if ok and os.name != "nt":  # the private key: readable by this user only, as token.txt and admin.txt (Windows: the folder's rights)
        os.chmod(path("key.pem"), 0o600)
    say(f"   created for this computer's address {me}, valid one year" if ok else f"   failed: {r.stderr.strip()[:200]}")
    say("   If this computer's address changes, delete cert.pem and key.pem and run setup again.")
    return ok


def step_secrets():
    """Create the two secrets, unless they exist. secrets.choice uses the system's secure random source."""
    say(f"5. Secrets ({SECRET_WORDS} random words each, never shared, never committed)")
    for f, what in (("token.txt", "plain remote URL"), ("admin.txt", "owner URL")):
        if read(f):
            say(f"   {f} already there: kept")
        else:
            fd = os.open(path(f), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)  # only this user can read it
            with os.fdopen(fd, "w") as out:
                out.write("-".join(secrets.choice(WORDS) for _ in range(SECRET_WORDS)))
            say(f"   {f} created ({what})")


def step_test():
    """Run the self-check and show its last line (all checks passed, or the first failure)."""
    say("6. Self-check")
    if os.path.exists(path("test_remote_fast.py")):
        r = run([sys.executable, path("test_remote_fast.py")], timeout=60)
        say("   " + (r.stdout.strip().splitlines() or [r.stderr.strip()[-200:]])[-1])
    else:
        say("   test file not present: skipped")


def check():
    """python setup.py --check : look at everything that can go wrong and say, in plain words, what to do about each thing."""
    say("SGA SecRemote: health check\n")
    bad = []

    def ok(m):
        say(f"  OK        {m}")

    def no(m, fix):
        bad.append(m)
        say(f"  PROBLEM   {m}\n            what to do: {fix}")

    tv = read("tv.txt")
    if not tv:
        no("the TV address is not set", f"run  {PY} setup.py  and answer the questions")
        return sys.exit(1)
    ip = tv.split(":")[0]
    ok(f"TV address is set ({tv})")
    adb = read("adb.txt") or shutil.which("adb") or ""
    try:
        good = "Android Debug Bridge" in run([adb, "version"]).stdout if adb else False
    except (OSError, subprocess.TimeoutExpired):
        good = False
    if good:
        ok("adb works")
        if tv_state(adb, tv):
            ok("the TV is switched on and has allowed this computer")
        else:
            no("the TV does not answer", "see the lines above; the most common cause is the TV in standby (wake it with its own remote)")
    else:
        no("adb is missing", f"install Android platform-tools and run  {PY} setup.py")
    try:
        me = lan_ip(ip)
        ok(f"this computer is on the home network as {me}")
        if me.split(".")[:3] != ip.split(".")[:3]:
            say(f"  NOTE      this computer ({me}) and the TV ({ip}) look like different networks.\n"
                "            Fine on a large network. If the phone cannot reach the remote, a second router or an extender with its own\n"
                "            network is in between: set it to bridge or access point mode (docs/compatibility.md, \"Home setups\").")
    except OSError:
        me = ""
        no("this computer cannot reach the home network", "connect it to the same Wi-Fi as the TV")
    if os.path.exists(path("cert.pem")) and os.path.exists(path("key.pem")):
        made = cert_ip()
        if made and me and made != me:
            no(f"the certificate was made for {made}, this computer is now {me}", f"run  {PY} setup.py  and answer Y to the new certificate; then open the links again on the phone")
        else:
            ok("the certificate matches this computer")
    else:
        no("there is no certificate", f"run  {PY} setup.py")
    for f, what in (("token.txt", "plain link"), ("admin.txt", "owner link")):
        ok(f"{f} exists ({what})") if read(f) else no(f"{f} is missing", f"start the remote once ({PY} remote_fast.py) or run  {PY} setup.py")
    ok("a phone is paired") if os.path.exists(path("device.txt")) else no("no phone is paired yet", f"run  {PY} setup.py --pair  and point the phone's camera at the code")
    if me:
        try:
            socket.create_connection((me, 8765), 3).close()
            ok("the remote is running and answers on port 8765")
        except OSError:
            no("the remote is not running", f"start it with  {PY} remote_fast.py  (leave that window open), then run this check again")
    say("\nAll good." if not bad else f"\n{len(bad)} problem(s). Fix the first one, then run  {PY} setup.py --check  again.")
    say("If the phone still cannot open the page while everything above is OK: the phone must be on the SAME Wi-Fi (not a guest network),")
    say("and on Windows the firewall must allow port 8765 (docs/troubleshooting.md, \"When something does not work\").")
    sys.exit(1 if bad else 0)


# ============================================================ QR code, for --pair
# A QR code drawn in the terminal, so the phone's camera can open the one-time pairing address: nothing to type.
# Byte mode, error correction level M, versions 1 to 10 (up to 213 bytes). Written from the QR standard (ISO/IEC 18004);
# the standard library has no QR code.
QR_BLOCKS = {1: (10, [16]), 2: (16, [28]), 3: (26, [44]), 4: (18, [32] * 2), 5: (24, [43] * 2), 6: (16, [27] * 4),
             7: (18, [31] * 4), 8: (22, [38] * 2 + [39] * 2), 9: (22, [36] * 3 + [37] * 2), 10: (26, [43] * 4 + [44])}
QR_ALIGN = {1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30], 6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42],
            9: [6, 26, 46], 10: [6, 28, 50]}


def _gf_mul(x, y):
    """Multiplication in GF(256) with the QR polynomial 0x11D."""
    z = 0
    for i in reversed(range(8)):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _rs_ecc(data, degree):
    """Reed-Solomon error correction bytes of one block."""
    gen, root = [0] * (degree - 1) + [1], 1
    for _ in range(degree):
        for j in range(degree):
            gen[j] = _gf_mul(gen[j], root)
            if j + 1 < degree:
                gen[j] ^= gen[j + 1]
        root = _gf_mul(root, 2)
    rem = [0] * degree
    for b in data:
        factor = b ^ rem.pop(0)
        rem.append(0)
        for i, coef in enumerate(gen):
            rem[i] ^= _gf_mul(coef, factor)
    return rem


def qr_matrix(text):
    """The QR code of a text as rows of True (dark) / False (light), without the quiet zone."""
    data = text.encode("utf-8")
    for ver in range(1, 11):
        ecc, blocks = QR_BLOCKS[ver]
        count_bits = 8 if ver < 10 else 16
        if 4 + count_bits + 8 * len(data) <= 8 * sum(blocks):
            break
    else:
        raise ValueError("too long for a QR code of version 10")
    bits = [0, 1, 0, 0] + [(len(data) >> i) & 1 for i in reversed(range(count_bits))]
    bits += [(b >> i) & 1 for b in data for i in reversed(range(8))]
    capacity = 8 * sum(blocks)
    bits += [0] * min(4, capacity - len(bits))
    bits += [0] * (-len(bits) % 8)
    words = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0
    while len(words) < sum(blocks):
        words.append((0xEC, 0x11)[pad % 2])
        pad += 1
    split, at = [], 0
    for n in blocks:
        split.append(words[at:at + n])
        at += n
    final = [blk[i] for i in range(max(blocks)) for blk in split if i < len(blk)]
    eccs = [_rs_ecc(blk, ecc) for blk in split]
    final += [e[i] for i in range(ecc) for e in eccs]

    size = 17 + 4 * ver
    dark = [[False] * size for _ in range(size)]
    fixed = [[False] * size for _ in range(size)]

    def put(x, y, value):
        dark[y][x], fixed[y][x] = value, True

    for i in range(size):  # timing patterns
        put(6, i, i % 2 == 0)
        put(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):  # finder patterns with their light border
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if 0 <= cx + dx < size and 0 <= cy + dy < size:
                    put(cx + dx, cy + dy, max(abs(dx), abs(dy)) not in (2, 4))
    pos = QR_ALIGN[ver]
    for i, ax in enumerate(pos):  # alignment patterns, except where a finder pattern is
        for j, ay in enumerate(pos):
            if (i, j) in ((0, 0), (0, len(pos) - 1), (len(pos) - 1, 0)):
                continue
            for dy in range(-2, 3):
                for dx in range(-2, 3):
                    put(ax + dx, ay + dy, max(abs(dx), abs(dy)) != 1)

    def format_bits(mask):  # level M (00) and the mask, with their BCH check, in both copies
        rem = mask
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        b = (mask << 10 | rem) ^ 0x5412
        bit = lambda i: (b >> i) & 1 == 1
        for i in range(6):
            put(8, i, bit(i))
        put(8, 7, bit(6))
        put(8, 8, bit(7))
        put(7, 8, bit(8))
        for i in range(9, 15):
            put(14 - i, 8, bit(i))
        for i in range(8):
            put(size - 1 - i, 8, bit(i))
        for i in range(8, 15):
            put(8, size - 15 + i, bit(i))
        put(8, size - 8, True)  # the dark module

    format_bits(0)  # reserves the format areas
    if ver >= 7:
        rem = ver
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        b = ver << 12 | rem
        for i in range(18):
            put(size - 11 + i % 3, i // 3, (b >> i) & 1 == 1)
            put(i // 3, size - 11 + i % 3, (b >> i) & 1 == 1)

    i, right = 0, size - 1  # the data, in two-column zigzags from the bottom right
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                y = size - 1 - vert if ((right + 1) & 2) == 0 else vert
                if not fixed[y][x] and i < len(final) * 8:
                    dark[y][x] = (final[i >> 3] >> (7 - (i & 7))) & 1 == 1
                    i += 1
        right -= 2

    masks = (lambda y, x: (x + y) % 2 == 0, lambda y, x: y % 2 == 0, lambda y, x: x % 3 == 0,
             lambda y, x: (x + y) % 3 == 0, lambda y, x: (y // 2 + x // 3) % 2 == 0,
             lambda y, x: x * y % 2 + x * y % 3 == 0, lambda y, x: (x * y % 2 + x * y % 3) % 2 == 0,
             lambda y, x: ((x + y) % 2 + x * y % 3) % 2 == 0)

    def penalty(m):
        score = 0
        for line in m + [list(c) for c in zip(*m)]:  # runs of five or more, and finder-like patterns
            run_len = 1
            for a, b in zip(line, line[1:]):
                run_len = run_len + 1 if a == b else 1
                score += 3 if run_len == 5 else (1 if run_len > 5 else 0)
            s = "".join("1" if v else "0" for v in line)
            score += 40 * (s.count("10111010000") + s.count("00001011101"))
        for y in range(size - 1):  # 2 x 2 blocks of one colour
            for x in range(size - 1):
                if m[y][x] == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                    score += 3
        darks = sum(map(sum, m))
        return score + 10 * (abs(darks * 20 - size * size * 10) // (size * size))

    best = None
    for k, rule in enumerate(masks):
        format_bits(k)
        m = [[dark[y][x] ^ (not fixed[y][x] and rule(y, x)) for x in range(size)] for y in range(size)]
        p = penalty(m)
        if best is None or p < best[0]:
            best = (p, m)
    return best[1]


def qr_lines(m, quiet=4):
    """The code as text lines: two rows of modules per line (upper and lower half blocks)."""
    size = len(m) + 2 * quiet
    get = lambda y, x: 0 <= y - quiet < len(m) and 0 <= x - quiet < len(m) and m[y - quiet][x - quiet]
    chars = {(False, False): " ", (True, False): "▀", (False, True): "▄", (True, True): "█"}
    return ["".join(chars[(get(y, x), get(y + 1, x))] for x in range(size)) for y in range(0, size, 2)]


def colours():
    """Let the Windows console understand colour codes (Windows 10 and later). Elsewhere there is nothing to do."""
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.windll.kernel32
            h, mode = k.GetStdHandle(-11), ctypes.c_uint32()
            if k.GetConsoleMode(h, ctypes.byref(mode)):
                k.SetConsoleMode(h, mode.value | 4)
        except (OSError, AttributeError):
            pass


def tint(text, code):
    """Text in a colour (ANSI code) on a terminal; plain when the output goes to a file."""
    return f"\x1b[{code}m{text}\x1b[0m" if sys.stdout.isatty() or os.environ.get("TERM") else text


RULE = "   " + "-" * 64


def row(ok, label, text):
    """One line of a status list: a mark, a label, what is so."""
    say("   " + (tint("[ok]", "32") if ok else tint("[!!]", "1;33")) + f"  {label:<13}{text}")


def show_qr(text):
    """Print the QR code black on white, whatever the colours of the terminal."""
    colours()
    try:
        "█".encode(sys.stdout.encoding or "utf-8")
    except UnicodeEncodeError:  # Git Bash on Windows, before Python 3.15: the window reads UTF-8, Python writes cp1252 and stops
        sys.stdout.reconfigure(encoding="utf-8")
    for line in qr_lines(qr_matrix(text)):
        print("   \x1b[30;107m" + line + "\x1b[0m", flush=True)


def pair(starting=False):
    """python setup.py --pair : a QR code that pairs one phone, once, within 10 minutes.
    The code holds a new random pairing secret. Only its SHA-256 and its end time are saved (pair.txt, readable by this user
    only); the remote takes it once and then forgets it. A photo of the code taken later opens nothing."""
    tv = read("tv.txt") or read("tv_webos.txt").split(" ")[0]  # an LG TV: the address webos.py saved
    if not tv or not (os.path.exists(path("cert.pem")) and os.path.exists(path("key.pem"))):
        sys.exit(f"The remote is not set up yet. Run  {PY} setup.py  first: it ends by showing this code.")
    try:
        me = lan_ip(tv.split(":")[0])
    except OSError:
        sys.exit("This computer is not on the home network: connect it to the same Wi-Fi as the TV and try again.")
    code = secrets.token_urlsafe(16)
    fd = os.open(path("pair.txt"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(f"{hashlib.sha256(code.encode()).hexdigest()} {int(time.time()) + PAIR_SECONDS}\n")
    if starting:  # the caller shows its own screen and starts the remote right after: the short form
        url, fp = f"https://{me}:{PORT}/{code}", cert_fingerprint()
        say("\n   " + tint("PAIR A PHONE", "1") + "   (a phone already paired just opens its bookmark)")
        say("   Point the phone's camera at this square. Same Wi-Fi as the TV.\n")
        show_qr(url)
        say("\n   No camera? Type this into the phone's browser:")
        say("      " + tint(url, "1;36"))
        say('\n   The browser says "not private": expected, this computer made its own certificate.')
        say('      iPhone: Show Details, then "visit this website"      Android: Advanced, then Proceed')
        if fp:
            say("   Certificate fingerprint, to compare before you accept:")
            say("      " + fp[:47] + "\n      " + fp[48:])
        say("   The code works once, for 10 minutes. Do not photograph this window.")
        return
    say("\nPair your phone: point its camera at this square\n")
    show_qr(f"https://{me}:{PORT}/{code}")
    say(f"\n   No camera? Type this into the phone's browser:  https://{me}:{PORT}/{code}")
    say("")
    say("   1. The phone must be on the same Wi-Fi as the TV.")
    say("   2. Open the camera, point it at the square, tap the link that appears.")
    say("   3. The browser warns that the connection is not private. That is expected: this computer made its own certificate.")
    say("      iPhone (Safari): Show Details, then \"visit this website\". Android (Chrome): Advanced, then Proceed.")
    fp = cert_fingerprint()
    if fp:  # trust on first use: this is how the owner knows the certificate is this computer's own
        say("      Before you accept, compare the SHA-256 fingerprint in the browser's certificate details with this one:")
        say("        " + fp[:47])
        say("        " + fp[48:])
    say("   4. The remote opens and this phone is paired. Bookmark the page.")
    say("")
    say("   This code works ONCE, for 10 minutes. Whoever scans it first gets in: show it only to your own phone,")
    say(f"   and do not take a photo or screenshot of it. Used or too late? Run  {PY} setup.py --pair  again.")
    try:
        socket.create_connection((me, PORT), 2).close()
    except OSError:
        say(f"   The remote is not running yet: start it within 10 minutes ({PY} remote_fast.py), then scan.")


def lg():
    """python setup.py --lg : everything for an LG TV (no adb), in one go. The first time it runs  webos.py  to meet the TV.
    It asks the TV for the key the whole remote uses (keys, apps, volume level, typing: the TV shows "Allow?" once),
    makes the certificate and the two secrets, shows the QR code for the phone and starts the remote.
    Safe to run again: a key, certificate or secret that is there is kept. One short screen: what is ready, the code
    and its link, then what the remote says."""
    tv = read("tv_webos.txt").split(" ")[0]
    if read("tv.txt"):
        sys.exit("tv.txt is here: this folder is set up for an Android TV.")
    if not tv:  # the first time: get to know the TV, with one permission, before the whole remote asks for more
        step_verify()
        say("\nFirst the TV and this computer meet. The TV asks twice: now only to show a note, then for the keys.\n")
        code = subprocess.run([sys.executable, "-u", path("webos.py")], cwd=D).returncode
        tv = read("tv_webos.txt").split(" ")[0]
        if code or not tv:
            sys.exit(f"\nNot connected yet: do what the line above says, then start this again. ({PY} setup.py --lg)")
    import webos  # next to this file; only an LG setup needs it
    webos.QUIET = True  # this screen says it in its own words
    colours()
    say("\n   " + tint("SGA SecRemote", "1") + "   remote for an LG TV")
    say(RULE)
    host = tv.rsplit(":", 1)[0]
    if webos.saved()[2] in ("full", "signedfull"):
        row(True, "TV key", "keys, apps, volume level, typing")
    else:
        say("   " + tint(">>>   LOOK AT THE TV: press OK with the TV's own remote (60 seconds).", "1;33"))
        say("         Nothing to press on this computer.")
        try:
            webos.Keys(host, want="full").close()
            row(True, "TV key", "keys, apps, volume level, typing")
        except KeyboardInterrupt:
            sys.exit("\nStopped while waiting for the TV. Nothing changed. Run it again, then press OK on the TV with the TV's "
                     "own remote when it asks: on this computer there is nothing to press.")
        except (OSError, ValueError) as e:
            row(False, "TV key", "keys only. The TV did not give apps, volume level and typing:")
            say(f"         {webos.clean(e)}")
            say("         Start this again to ask the TV once more.")
    if os.path.exists(path("cert.pem")) and os.path.exists(path("key.pem")) and cert_ip() not in ("", lan_ip(host)):
        cert = step_cert(host)  # this computer's address changed: the step asks its question in full
    else:
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            cert = step_cert(host)
        row(cert, "Certificate", "ready" if cert else "missing:")
        if not cert:
            say(said.getvalue().rstrip())
    with contextlib.redirect_stdout(io.StringIO()):
        step_secrets()
    row(True, "Secrets", "ready")
    if not cert:
        sys.exit("\nThe certificate is missing: fix that first, the remote will not start without it.")
    if webos.saved()[2] not in ("keys", "signedkeys", "full", "signedfull"):
        sys.exit(f"\nThe TV gave no key for the buttons yet. In front of the TV, run  {PY} webos.py --remote  once, then this again.")
    pair(starting=True)
    say(RULE)
    try:
        sys.exit(subprocess.run([sys.executable, path("remote_fast.py")], cwd=D).returncode)
    except KeyboardInterrupt:
        say("\n   The remote stopped.")


WIN = os.name == "nt"
LG_PORTS = (PORT, 8770)  # the remote, and the test page of  webos.py --remote
# What an LG setup leaves in this folder: the TV's key and address, the two secrets, the certificate, a pairing code,
# the paired phones, the record of alerts.
LG_LEFT = ("webos_key.txt", "tv_webos.txt", "token.txt", "admin.txt", "cert.pem", "key.pem", "cert.pem.old", "key.pem.old",
           "pair.txt", "device.txt", "alerts.txt", "stop.txt")


# On the Desktop: the name (a shortcut .lnk with the icon, or a plain .cmd when a shortcut cannot be made), what it starts,
# its icon, and what Windows shows under the pointer. The icons are the app's own picture (ios/mkicon.py ico): the TV
# with its eye closed to start the remote, open to switch it off.
DESK = (("SGA SecRemote - start", "lg-start.cmd", "lg-start.ico", "Start the remote for the LG TV. Close its window to stop it."),
        ("SGA SecRemote - stop", "lg-stop.cmd", "lg-stop.ico", "Stop the remote and check that everything is off."))
# Windows' own way to write a shortcut. The values travel in the environment, so no path is ever part of the command.
SHORTCUT = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:SGA_LNK);$s.TargetPath=$env:SGA_TARGET;"
            "$s.WorkingDirectory=$env:SGA_DIR;$s.IconLocation=$env:SGA_ICON;$s.Description=$env:SGA_TEXT;$s.Save()")


def desktop_dir():
    """The Desktop folder of this Windows user, also when Windows keeps it elsewhere (OneDrive). "" if there is none."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            d = os.path.expandvars(winreg.QueryValueEx(k, "Desktop")[0])
    except (ImportError, OSError):
        d = os.path.join(os.path.expanduser("~"), "Desktop")
    return d if os.path.isdir(d) else ""


def desktop_refresh(d):
    """Tell Windows that this folder's files changed, so the Desktop shows what is there now: without it an icon of a
    file that was replaced or deleted can stay drawn, and Windows then says it no longer exists and cannot delete it."""
    if os.name != "nt" or not d:
        return
    try:
        import ctypes
        ctypes.windll.shell32.SHChangeNotify(0x00001000, 0x1005, ctypes.c_wchar_p(d), None)  # SHCNE_UPDATEDIR, by path, done before returning
    except (OSError, AttributeError):
        pass


def lg_desktop():
    """python setup.py --lg-desktop : two shortcuts on the Windows Desktop, with the remote's icons, that start
    lg-start.cmd and lg-stop.cmd of this folder, so nobody has to find the folder. Where Windows will not make a
    shortcut, two one-line .cmd files without icon do the same. --lg-off deletes them."""
    d = desktop_dir() if WIN else ""
    if not d:
        sys.exit("This is for Windows, and its Desktop folder was not found here. The two files to double-click are in this folder:\n  "
                 + D + "\n  lg-start.cmd and lg-stop.cmd")
    plain = 0
    for name, target, icon, text in DESK:
        lnk, cmd = os.path.join(d, name + ".lnk"), os.path.join(d, name + ".cmd")
        try:
            run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SHORTCUT],
                env=dict(os.environ, SGA_LNK=lnk, SGA_TARGET=path(target), SGA_DIR=D, SGA_ICON=path(icon) + ",0", SGA_TEXT=text))
        except (OSError, subprocess.TimeoutExpired):
            pass
        if os.path.exists(lnk):
            if os.path.exists(cmd):
                os.remove(cmd)  # the plain file of an earlier run: one icon each, not two
            continue
        plain += 1
        try:
            data = f'@echo off\r\nrem Made by  setup.py --lg-desktop  of SGA SecRemote: it only starts the file below. Safe to delete.\r\ncall "{path(target)}"\r\n'.encode("ascii")
        except UnicodeEncodeError:
            sys.exit("This folder's path has letters a .cmd file cannot hold safely. Open the folder instead (explorer .) and make "
                     "a shortcut to lg-start.cmd and lg-stop.cmd by hand.")
        with open(cmd, "wb") as f:
            f.write(data)
    desktop_refresh(d)
    say("On the Desktop now:")
    say(f"   {DESK[0][0]}   (the TV with its eye closed)  double-click to start the remote; close its window to stop it")
    say(f"   {DESK[1][0]}    (the TV with its eye open)    double-click to switch it off and check that everything is off")
    if plain:
        say("Windows did not make the shortcuts, so they are plain files without the icons. They work the same.")
    say("An icon that is still drawn but \"no longer exists\": click an empty spot of the Desktop and press F5.")
    say("They start the files of this folder:  " + D)
    say(f"To remove them: delete them, or  {PY} setup.py --lg-off  (sh lg.sh off), which also deletes keys and secrets.")


def answering(ports=LG_PORTS):
    """The (address, port) pairs of this computer where something accepts a connection: the remote listens on the
    home-network address, the test page on 127.0.0.1."""
    mine = {"127.0.0.1"}
    try:
        mine.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    found = []
    for a in sorted(mine):
        for p in ports:
            try:
                socket.create_connection((a, p), 0.5).close()
                found.append((a, p))
            except OSError:
                pass
    return found


def listeners(ports=LG_PORTS):
    """Windows: {process id: (port, program name)} of what listens on these ports, from netstat and tasklist."""
    found = {}
    for line in run(["netstat", "-ano", "-p", "tcp"]).stdout.splitlines():
        col = line.split()  # protocol, local address:port, remote address:port, state, process id
        if len(col) == 5 and col[2].endswith(":0") and col[1].rsplit(":", 1)[-1] in map(str, ports) and col[4].isdigit():
            name = run(["tasklist", "/FI", "PID eq " + col[4], "/FO", "CSV", "/NH"]).stdout.strip().split('","')[0].strip('"')
            found[col[4]] = (int(col[1].rsplit(":", 1)[-1]), name)
    return found


def lg_off(delete):
    """python setup.py --lg-stop : stop the remote and the test page if one is still running, and check that nothing of
    them answers on this computer any more. python setup.py --lg-off : the same, and delete what the setup left in this
    folder (LG_LEFT). Both end by saying what is checked, what is left, and what only a person can undo."""
    if read("tv.txt"):
        sys.exit("tv.txt is here: this folder is set up for an Android TV. Nothing was touched.")
    say("SGA SecRemote: switching off (LG setup)\n")
    bad = 0
    say("1. Programs")
    if not answering():
        say("   OK  nothing was running")
    elif WIN:
        for pid, (port, name) in sorted(listeners().items()):
            if name.lower().startswith("python"):
                run(["taskkill", "/PID", pid, "/T", "/F"])
                say(f"   stopped: {name}, process {pid}, which was listening on port {port}")
            else:
                say(f"   NOT stopped: port {port} is held by {name or 'another program'} (process {pid}), which is not this remote")
        time.sleep(1)
    left = answering()
    for a, p in left:
        bad += 1
        say(f"   STILL ON  something answers on port {p}. Go to the window where it runs and press Ctrl+C, or close that window; then run this again.")
    if not left:
        say(f"   OK  checked: nothing answers on ports {LG_PORTS[0]} and {LG_PORTS[1]} of this computer")
    say("2. Files in this folder")
    desk = desktop_dir() if WIN else ""
    where = {f: path(f) for f in LG_LEFT}
    where.update({row[0] + ext + " (on the Desktop)": os.path.join(desk, row[0] + ext) for row in DESK for ext in (".lnk", ".cmd") if desk})
    here = [f for f in where if os.path.exists(where[f])]
    if delete:
        for f in here:
            try:
                os.remove(where[f])
            except OSError as e:
                say(f"   could not delete {f}: {e}")
        still = [f for f in here if os.path.exists(where[f])]
        desktop_refresh(desk)
        bad += len(still)
        say("   deleted: " + (", ".join(f for f in here if f not in still) or "nothing was there"))
        say("   STILL HERE  " + ", ".join(still) if still else "   OK  checked: the TV's key, the secrets, the certificate and the paired phones are gone")
    elif here:
        say("   kept: " + ", ".join(here))
        say(f"   Among them the TV's key, the secrets and the certificate. To delete them too:  {PY} setup.py --lg-off  (or  sh lg.sh off)")
    else:
        say("   OK  nothing of the setup is here")
    say("3. Not on this computer's side, to do by hand")
    say("   - TV: Settings, Network, LG Connect Apps: off. That closes the door this remote used.")
    say("   - Phone: delete the bookmark of the remote.")
    if WIN:
        say("   - Windows: if the firewall asked about Python and you allowed it, that permission is still in the firewall's list of allowed apps.")
    if delete:
        say("   - This folder now holds only the program and .venv: delete the folder to remove those too.")
    say("\n" + ("ALL OFF." if not bad else "NOT ALL OFF: see the lines marked STILL above."))
    sys.exit(1 if bad else 0)


def main():
    if "--check" in sys.argv:
        return check()
    if "--lg-desktop" in sys.argv:
        return lg_desktop()
    if "--lg-stop" in sys.argv or "--lg-off" in sys.argv:
        return lg_off("--lg-off" in sys.argv)
    if "--lg" in sys.argv:
        return lg()
    if "--pair" in sys.argv:
        return pair()
    say("SGA SecRemote: guided setup\n")
    manual = "--manual" in sys.argv
    install = "--install" in sys.argv and not manual   # from install.cmd: it starts the remote and shows the QR code itself
    if not manual and not install and sys.stdin.isatty():
        say("How do you want to set it up?")
        say("  1. All-in-one (recommended): it finds the TV by itself and ends with a QR code for your phone.")
        say("  2. Manual: you type the TV address yourself and choose each step, as in the guide's \"Setup by hand\".")
        manual = ask("Type 1 or 2", "1").strip() == "2"
        say("")
    step_verify()
    adb = step_adb()
    tv = step_tv(adb, manual)
    cert = step_cert(tv)
    step_secrets()
    step_test()
    if install:
        if not cert:
            say("\nThe certificate is missing: fix that first, the remote will not start without it.")
            sys.exit(1)
        say("\nSetup done.")
        return
    say("\nDone. Next:")
    say(f"  - Start it:  {PY} remote_fast.py   (leave that window open: closing it stops the remote)")
    say(f"  - Pair the phone:  {PY} setup.py --pair   shows a QR code: point the phone's camera at it")
    say(f"  - Something does not work? Run  {PY} setup.py --check  and follow what it says.")
    say("  - Tip: in your router, give this computer a fixed address (\"DHCP reservation\"). If its address changes, the phone")
    say(f"    must be paired again after  {PY} setup.py  (docs/troubleshooting.md, \"When addresses change\"). The TV is followed by itself.")
    if sys.platform == "darwin":
        say("  - macOS asks two things the first time: allow \"python3\" to accept incoming connections (firewall), and")
        say("    allow Terminal to find devices on the local network. Answer Allow to both: without them the phone or the TV cannot be reached.")
        say("  - Start at login (optional): docs/computers.md, \"Start it by itself on a Mac\".")
    if sys.platform == "win32":
        say("  - Windows firewall (administrator PowerShell, once), only if inbound traffic is blocked:")
        say("      New-NetFirewallRule -DisplayName 'TV Remote' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8765 -RemoteAddress LocalSubnet -Program '<path to pythonw.exe>' -Profile Private")
        say("  - Start at logon (optional): double-click install.cmd in this folder: it registers the task \"TV Remote\" and starts the remote.")
    if not cert:
        say("\nThe certificate is missing: fix that first, the remote will not start without it.")
        sys.exit(1)
    if manual:
        say(f"\nManual way: start the remote yourself ({PY} remote_fast.py), then pair the phone with  {PY} setup.py --pair")
        say("(a QR code) or by typing the owner link from admin.txt into the phone's browser.")
    elif sys.stdin.isatty() and ask("\nStart the remote now and show the QR code for your phone? Press Enter for yes, or type n", "Y").lower()[:1] != "n":
        pair()
        say("\nStarting the remote. Leave this window open: closing it stops the remote.\n")
        try:
            sys.exit(subprocess.run([sys.executable, path("remote_fast.py")], cwd=D).returncode)
        except KeyboardInterrupt:
            say("\nThe remote stopped.")


if __name__ == "__main__":
    main()
