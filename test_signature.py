# SPDX-License-Identifier: AGPL-3.0-or-later
"""The signature of a release, with made-up keys: tv-verify, as the Pi's page installs it (Linux, with unzip), and
sign_release.py from the download to the signature, on a repository and releases made here (Linux and Windows).
Run: python3 test_signature.py   (it needs git and ssh-keygen)"""
import os, pathlib, re, shutil, subprocess, sys, tempfile, warnings, zipfile
import sign_release

here = os.path.dirname(os.path.abspath(__file__))
WINDOWS = os.name == "nt"
for tool in ("git", "ssh-keygen") if WINDOWS else ("git", "ssh-keygen", "unzip"):
    if not shutil.which(tool):
        sys.exit(f"{tool} is not on this computer: this test needs it")


def new_key(path):
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "test", "-f", path], check=True)


def on_the_pi():
    page = open(os.path.join(here, "docs/agents/pi-telegram-alerts.md"), encoding="utf-8").read()
    block = open(os.path.join(here, "docs/agents/pi-all-in-one.md"), encoding="utf-8").read()
    script = re.search(r"^put /usr/local/bin/tv-verify <<'SH'\n(.*?)^SH$", page, re.S | re.M).group(1)

    with tempfile.TemporaryDirectory() as t:
        p = lambda n: os.path.join(t, n)
        keys, z = p("release-keys"), p("r.zip")
        assert script.count("K=/etc/tv-alerts/release-keys") == 1
        open(p("tv-verify"), "w").write(script.replace("K=/etc/tv-alerts/release-keys", f"K='{keys}'"))
        for k in ("mine", "thief"):
            new_key(p(k))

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


def on_the_maintainers_computer():
    subprocess.run([sys.executable, os.path.join(here, "make_package.py"), "0.0.1"], check=True, capture_output=True)
    built = os.path.join(here, "dist", "tv-remote-0.0.1.zip")
    with zipfile.ZipFile(built) as f:
        files = [(n, f.read(n)) for n in f.namelist()]
    with tempfile.TemporaryDirectory() as t:
        site, desk = os.path.join(t, "site"), os.path.join(t, "desk")
        # The repository, with the files of the zip and a tag, and next to it the release: the two addresses sign_release.py asks for.
        for n in [n.split("/", 1)[1] for n, _ in files] + [".gitattributes"]:
            if n not in ("version.txt", "SHA256SUMS"):
                os.makedirs(os.path.dirname(os.path.join(site, n)), exist_ok=True)
                shutil.copyfile(os.path.join(here, n), os.path.join(site, n))
        for a in (["init", "-q"], ["add", "-A", "-f"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "t"], ["tag", "v0.0.1"]):
            subprocess.run(["git", "-C", site, *a], check=True, capture_output=True)
        there = os.path.join(site, "releases", "download", "v0.0.1", "tv-remote-0.0.1.zip")
        os.makedirs(os.path.dirname(there))
        os.makedirs(desk)
        shutil.copy(os.path.join(here, "sign_release.py"), desk)
        new_key(os.path.join(desk, "release-key"))
        sig = os.path.join(desk, "tv-remote-0.0.1.zip.sig")

        def publish(files, level=None, front=b""):
            with warnings.catch_warnings(), zipfile.ZipFile(there, "w") as z:
                warnings.simplefilter("ignore")   # the same name twice is one of the tries
                for n, data in files:
                    i = zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0))
                    i.external_attr, i.create_system = 0o644 << 16, 3
                    z.writestr(i, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=level)
            whole = open(there, "rb").read()
            open(there, "wb").write(front + whole)

        def sign(says, good=False, answer="0.0.1", version="0.0.1"):
            if os.path.exists(sig):
                os.remove(sig)
            r = subprocess.run([sys.executable, os.path.join(desk, "sign_release.py"), version], input=answer + "\n", capture_output=True, text=True,
                               env={**os.environ, "TV_REMOTE_SITE": pathlib.Path(site).resolve().as_uri()})
            assert (r.returncode == 0) == os.path.exists(sig) == good and says in r.stdout + r.stderr and "Traceback" not in r.stderr, (says, r)

        shutil.copy(built, there); sign("SIGNED", good=True)   # the very zip of make_package.py
        sign("Not signed.", answer="yes")
        sign("STOP, not signed", version="0.0.2")   # no such release
        publish(files, level=1); sign("SIGNED", good=True)   # the same files, packed by another computer in other bytes
        assert open(there, "rb").read() != open(built, "rb").read()
        no = "is not what the files at the tag give"
        publish(files, front=b"hidden"); sign(no)
        publish(files + [("tv-remote-0.0.1/version.txt", b"0.0.1\n")]); sign(no)   # the same name twice
        publish(files + [("tv-remote-0.0.1/extra.sh", b"x")]); sign("files that are not in the repository")
        publish(files[1:]); sign(no)
        publish([(n, d + b"#" if n.endswith("/webos.py") else d) for n, d in files]); sign(no)
        shutil.copy(built, there); os.makedirs(os.path.join(desk, ".git")); sign("inside the repository")


if WINDOWS:
    print("tv-verify runs on the Pi: not tried on Windows")
else:
    on_the_pi()
on_the_maintainers_computer()
print("the signature of a release: all checks passed")
