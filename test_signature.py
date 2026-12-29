# SPDX-License-Identifier: AGPL-3.0-or-later
"""The signature of a release: tv-verify, as the Pi's page installs it, run on zips signed here with made-up keys, and
sign_release.py building the very zip that make_package.py builds. Run: python3 test_signature.py   (Linux, with ssh-keygen and unzip)"""
import os, re, shutil, subprocess, sys, tempfile, zipfile
import sign_release

here = os.path.dirname(os.path.abspath(__file__))
for tool in ("ssh-keygen", "unzip"):
    if not shutil.which(tool):
        sys.exit(f"{tool} is not on this computer: this test needs it")
page = open(os.path.join(here, "docs/agents/pi-telegram-alerts.md"), encoding="utf-8").read()
block = open(os.path.join(here, "docs/agents/pi-all-in-one.md"), encoding="utf-8").read()
script = re.search(r"^put /usr/local/bin/tv-verify <<'SH'\n(.*?)^SH$", page, re.S | re.M).group(1)

with tempfile.TemporaryDirectory() as t:
    p = lambda n: os.path.join(t, n)
    keys, z = p("release-keys"), p("r.zip")
    assert script.count("K=/etc/tv-alerts/release-keys") == 1
    open(p("tv-verify"), "w").write(script.replace("K=/etc/tv-alerts/release-keys", f"K='{keys}'"))
    for k in ("mine", "thief"):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", k, "-f", p(k)], check=True)

    def make(version):
        with zipfile.ZipFile(z, "w") as f:
            f.writestr(f"tv-remote-{version}/version.txt", version + "\n")
            f.writestr(f"tv-remote-{version}/remote_fast.py", "print(1)\n" * 50)

    def sign(key="mine", use=sign_release.USE):
        if os.path.exists(z + ".sig"):
            os.remove(z + ".sig")
        subprocess.run(["ssh-keygen", "-Y", "sign", "-f", p(key), "-n", use, z], check=True, capture_output=True)

    def check(says, version="3.6.0", good=False):
        r = subprocess.run(["sh", p("tv-verify"), z, version], capture_output=True, text=True)
        assert (r.returncode == 0) == good and says in r.stdout and r.stdout.count("\n") == 1, (says, r)

    pub = open(p("mine.pub")).read()
    open(keys, "w").write(pub)
    make("3.6.0"); check("is not signed")
    sign(); check("Signature good", good=True)
    open(keys, "w").write("# a comment\r\n" + open(p("thief.pub")).read() + pub.strip() + "\r\n"); check("Signature good", good=True)   # two keys, Windows line ends
    open(keys, "w").write(pub)
    whole = open(z, "rb").read()
    for at in (0, len(whole) // 2, len(whole) - 1):   # one bit, anywhere
        open(z, "wb").write(whole[:at] + bytes([whole[at] ^ 1]) + whole[at + 1:]); check("IS NOT GOOD")
    open(z, "wb").write(whole + b"x"); check("IS NOT GOOD")
    open(z, "wb").write(whole); check("Signature good", good=True)
    check("is not version 9.9.9", "9.9.9")   # an old signed zip under a new number
    sign("thief"); check("IS NOT GOOD")
    sign(use="file"); check("IS NOT GOOD")   # the right key, a signature made for something else
    open(z + ".sig", "w").write("<html>"); check("IS NOT GOOD")
    sign(); open(keys, "w").close(); check("no public key")
    os.remove(keys); check("no public key")

    # Where the check stands: in Block 1 before the zip is opened, in tv-update before a page is read.
    assert block.index("/usr/local/bin/tv-verify") < block.index('unzip -oq "$Z"'), "Block 1 checks the signature before it opens the zip"
    prepare = page[page.index("\nprepare() {"):page.index("\nrun() {")]
    assert prepare.index("L=$(signed)") < prepare.index('fetch "$p"'), "tv-update checks the signature before it reads a page"

# sign_release.py builds the zip by itself, without running make_package.py: the two must give the same bytes.
subprocess.run([sys.executable, os.path.join(here, "make_package.py"), "0.0.1"], check=True, capture_output=True)
built = os.path.join(here, "dist", "tv-remote-0.0.1.zip")
names = [n.split("/", 1)[1] for n in zipfile.ZipFile(built).namelist()]
mine = sign_release.rebuild("0.0.1", [n for n in names if n not in ("version.txt", "SHA256SUMS")], lambda n: open(os.path.join(here, n), "rb").read())
assert mine == open(built, "rb").read(), "sign_release.py and make_package.py no longer build the same zip: change them together"
print("the signature of a release: all checks passed")
