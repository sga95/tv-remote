# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sign a published release, on the maintainer's own computer. Run: python3 sign_release.py <version>   (for example 3.6.0)
Copy this file once into a folder of its own, next to the private key (release-key), and run that copy: a copy that a
"git pull" can change would run whatever the repository says, on the one computer that holds the key.
It downloads the zip of the release, builds the same zip again from the files at the release's tag, and signs only if the
two are the same, byte for byte. It never runs code from the repository, never sends anything, and asks GitHub for nothing
but public files. ssh-keygen asks for the key's passphrase by itself: this script never sees it.
How the key is made, and where the signature goes: docs/releasing.md, step 5. What the Pi does with it:
docs/agents/pi-telegram-alerts.md, step 4."""
import hashlib, io, os, re, subprocess, sys, tempfile, urllib.request, zipfile

D = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(D, "release-key")
SITE = os.environ.get("TV_REMOTE_SITE", "https://github.com/sga95/tv-remote")  # another address only for the tests
USE = "tv-remote-release"  # written into the signature: the same key used for anything else gives a signature the Pi refuses


def rebuild(version, names, read):
    """The zip make_package.py makes, from the files that read(name) gives: same order, date, permissions and line ends."""
    blobs = {}
    for n in names:
        data = read(n)
        if not n.endswith((".jpg", ".png", ".svg", ".ico", ".cmd")):
            data = data.replace(b"\r\n", b"\n")
        blobs[n] = data
    blobs["version.txt"] = (version + "\n").encode()
    blobs["SHA256SUMS"] = "".join(f"{hashlib.sha256(b).hexdigest()} *{n}\n" for n, b in sorted(blobs.items())).encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n in sorted(blobs):
            i = zipfile.ZipInfo(f"tv-remote-{version}/{n}", (2026, 1, 1, 0, 0, 0))
            i.external_attr = 0o644 << 16
            i.create_system = 3
            z.writestr(i, blobs[n], compress_type=zipfile.ZIP_DEFLATED)
    return out.getvalue()


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"\d+\.\d+\.\d+", sys.argv[1]):
        sys.exit("usage: python3 sign_release.py <version>   (three numbers, for example 3.6.0)")
    version = sys.argv[1]
    if os.path.exists(os.path.join(D, ".git")):
        sys.exit("STOP: this copy is inside the repository. Copy it to a folder of its own, next to the key, and run that one.")
    if not (os.path.isfile(KEY) and os.path.isfile(KEY + ".pub")):
        sys.exit(f"STOP: no {KEY} and {KEY}.pub. How to make them: docs/releasing.md, step 5.")
    done = sorted((f for f in os.listdir(D) if re.fullmatch(r"tv-remote-\d+\.\d+\.\d+\.zip\.sig", f)), key=lambda f: [int(x) for x in re.findall(r"\d+", f)])
    before = done[-1][len("tv-remote-"):-len(".zip.sig")] if done else ""
    name = f"tv-remote-{version}.zip"
    print(f"1/4 download {name}")
    with urllib.request.urlopen(f"{SITE}/releases/download/v{version}/{name}", timeout=60) as r:
        got = r.read()
    print("2/4 build it again from the files at the tag, and compare")
    with tempfile.TemporaryDirectory() as t:
        # Nothing is written out as a file and nothing in it runs: the contents are read straight from git's store.
        git = lambda *a: subprocess.run(["git", "-C", t, *a], check=True, capture_output=True).stdout
        subprocess.run(["git", "clone", "--quiet", "--bare", "--depth", "1", "--branch", f"v{version}", SITE, t], check=True)
        known = set(git("ls-tree", "-r", "-z", "--name-only", "HEAD").decode().split("\0"))
        commit = git("log", "-1", "--format=%H, %cd", "--date=iso").decode().strip()
        root = f"tv-remote-{version}/"
        inside = [n[len(root):] if n.startswith(root) else n for n in zipfile.ZipFile(io.BytesIO(got)).namelist()]
        names = [n for n in inside if n not in ("version.txt", "SHA256SUMS")]
        strange = [n for n in names if n not in known]
        if strange:
            sys.exit(f"STOP, not signed: the zip holds files that are not in the repository: {', '.join(strange[:5])}")
        mine = rebuild(version, names, lambda n: git("show", f"HEAD:{n}"))
    if mine != got:
        sys.exit("STOP, not signed: the published zip is not what the files at the tag give. Somebody changed it, or it was built in another way.")
    print(f"      the same, byte for byte. SHA-256 {hashlib.sha256(got).hexdigest()}\n      commit {commit}")
    print("3/4 look at what you are signing")
    print(f"      {SITE}/compare/v{before}...v{version}" if before else f"      {SITE}/commits/v{version}   (the first release signed here)")
    if input(f"      Did you publish {version} yourself, and is every change yours? Type the version to sign it: ").strip() != version:
        sys.exit("Not signed.")
    path = os.path.join(D, name)
    with open(path, "wb") as f:
        f.write(got)
    if os.path.exists(path + ".sig"):
        os.remove(path + ".sig")  # ssh-keygen would ask before it overwrites
    print("4/4 sign")
    subprocess.run(["ssh-keygen", "-Y", "sign", "-f", KEY, "-n", USE, path], check=True)
    # Read it back as the Pi does, with the public key that the Pi holds.
    pub = " ".join(open(KEY + ".pub").read().split()[:2])
    with tempfile.NamedTemporaryFile("w", suffix=".signers") as a:
        a.write(f'release namespaces="{USE}" {pub}\n')
        a.flush()
        ok = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", a.name, "-I", "release", "-n", USE, "-s", path + ".sig"], input=got, capture_output=True)
    if ok.returncode or not pub.startswith("ssh-ed25519 "):
        os.remove(path + ".sig")
        sys.exit("STOP: the signature does not match release-key.pub, or the key is not an Ed25519 key. Removed.")
    print(f"SIGNED. Now attach this file to the release:\n      {path}.sig\n      {SITE}/releases/edit/v{version}   (drop it on the files box, then Update release)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, zipfile.BadZipFile, subprocess.CalledProcessError) as e:  # no network, no such release, a wrong passphrase
        sys.exit(f"STOP, not signed: {e}")
