# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build the one-file download. Run: python make_package.py <version>   (for example 1.0.0)
Output in dist/: tv-remote-<version>.zip and tv-remote-<version>.zip.sha256.
The zip holds the program, the tests, the guided setup, the docs, version.txt (shown on the page) and SHA256SUMS (what setup.py checks).
It is reproducible: same files in, same zip and same SHA-256 out (Python 3.14 or newer on Windows packs them into other bytes). Secrets, certificates and settings are never included."""
import hashlib, os, sys, zipfile

D = os.path.dirname(os.path.abspath(__file__))  # the folder this script is in
# The only files that go into the download. Anything else in the folder (secrets, certificate, settings) cannot get in.
FILES = ["LICENSE", "SECURITY.md", "CONTRIBUTING.md", "README.md", "CHANGELOG.md", "docs/layouts.jpg", "docs/parts/apps.png", "docs/parts/lying.png", "docs/parts/privacy-switches.png", "docs/parts/question.png", "docs/parts/remote-whole.png", "docs/parts/status.png", "docs/parts/touchpad.png", "docs/parts/volume.png", "docs/README.md", "docs/architecture.md", "docs/code.md", "docs/combinations.md", "docs/compatibility.md", "docs/computers.md", "docs/features.md", "docs/free-my-tv.md", "docs/install.md", "docs/panels.md", "docs/phone-app.md", "docs/proof.md", "docs/outside-code.md", "docs/releasing.md", "docs/security.md", "docs/troubleshooting.md", "docs/design/hero.svg", "docs/design/step-1.svg", "docs/design/step-2.svg", "docs/design/step-3.svg", "docs/design/card-remote.svg", "docs/design/card-privacy.svg", "docs/design/card-doors.svg", "docs/design/card-flaws.svg", "docs/design/tap.svg", "docs/design/limits.svg", "docs/design/numbers.svg", "docs/design/contributing.svg", "docs/design/help.svg", "docs/design/blueprint.svg", "docs/design/high-level.svg", "docs/lg-webos.md", "docs/setups/lg-webos-pairing.svg", "docs/smart-layout.md", "docs/virtual-tvs.md", "docs/smart-layout.jpg", "docs/smart-layout-risk.py", "docs/gestures/flick.svg", "docs/gestures/hold.svg", "docs/gestures/swipe.svg", "docs/gestures/tap.svg", "docs/setups/away.svg", "docs/setups/guest-wifi.svg", "docs/setups/pc-cable.svg", "docs/setups/pc-powerline.svg", "docs/setups/pc-wifi.svg", "docs/setups/raspberry-pi.svg", "docs/setups/second-router.svg", "docs/proofs/capture-2026-11-18.md", "docs/proofs/capture-2026-11-18.csv", "docs/proofs/outbound-rule-2026-11-18.md", "docs/proofs/bluetooth-2026-12-14.md", "docs/proofs/comes-back-2026-12-28.md","docs/agents/README.md", "docs/agents/pi-all-in-one.md", "docs/agents/pi-guided.md", "docs/agents/pi-step-by-step.md", "docs/agents/pi-telegram-alerts.md", "docs/agents/test-your-tv.md", "remote_fast.py", "precheck.py", "virtual_tv.py", "setup.py", "install.cmd", "webos.py", "lg.sh", "lg-start.cmd", "lg-stop.cmd", "lg-start.ico", "lg-stop.ico", "test_webos.py", "test_remote_fast.py", "cve_data.json"]
if len(sys.argv) != 2:
    sys.exit("usage: python make_package.py <version>")
version = sys.argv[1]
root = f"tv-remote-{version}"
# Strings that must never ship: user paths always, plus whatever the author lists in forbidden.txt (kept local, never committed).
FORBIDDEN = [b"C:" + b"\\Users\\"]
if os.path.exists(os.path.join(D, "forbidden.txt")):
    FORBIDDEN += [l.strip().encode() for l in open(os.path.join(D, "forbidden.txt")) if l.strip()]
blobs = {}  # file name -> its bytes, exactly as they will be zipped
for f in FILES:
    data = open(os.path.join(D, f), "rb").read()
    text = not f.endswith((".jpg", ".png", ".svg", ".ico"))  # pictures are binary: no line-ending change (a PNG holds \r\n), no text scan
    if text:
        if not f.endswith(".cmd"):  # cmd.exe misreads a batch file without Windows line ends: install.cmd keeps them
            data = data.replace(b"\r\n", b"\n")  # same bytes on every machine
        for bad in FORBIDDEN:
            if bad in data:
                sys.exit(f"STOP: {f} contains {bad!r}, remove it before publishing")
    blobs[f] = data
# The page shows which release it is: remote_fast.py reads this file. It exists only in the download.
blobs["version.txt"] = (version + "\n").encode()
# SHA256SUMS lists the hash of every file inside; setup.py checks it before configuring anything.
sums = "".join(f"{hashlib.sha256(b).hexdigest()} *{n}\n" for n, b in sorted(blobs.items())).encode()
blobs["SHA256SUMS"] = sums
os.makedirs(os.path.join(D, "dist"), exist_ok=True)
out = os.path.join(D, "dist", root + ".zip")
# Reproducible zip: files in name order, one fixed date and fixed permissions, so the same input always gives the same hash.
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for name in sorted(blobs):
        i = zipfile.ZipInfo(f"{root}/{name}", (2026, 1, 1, 0, 0, 0))
        i.external_attr = 0o644 << 16
        i.create_system = 3  # always marked as made on Unix: a build on Windows gives the same bytes
        z.writestr(i, blobs[name], compress_type=zipfile.ZIP_DEFLATED)
# The hash of the zip itself, published next to it so a download can be verified before it is opened.
digest = hashlib.sha256(open(out, "rb").read()).hexdigest()
open(out + ".sha256", "w").write(f"{digest} *{root}.zip\n")
print(f"{root}.zip  {os.path.getsize(out)} bytes\nSHA-256 {digest}")
