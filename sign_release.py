# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sign a published release, on the maintainer's own computer. Run: python3 sign_release.py <version>   (for example 3.6.0; on Windows: python)
Copy this file once into a folder of its own, next to the private key (release-key), and run that copy: a copy that a
"git pull" can change would run whatever the repository says, on the one computer that holds the key.
It downloads the zip of the release, builds the same zip again from the files at the release's tag, and signs only if the
two are the same. It needs Python, git and ssh-keygen, on Linux or on Windows. It never runs code from the repository, never
sends anything, and asks GitHub for nothing but public files. ssh-keygen asks for the key's passphrase by itself: this
script never sees it.
How the key is made, and where the signature goes: docs/releasing.md, step 5. What the Pi does with it:
docs/agents/pi-telegram-alerts.md, step 4."""
import hashlib, io, os, re, struct, subprocess, sys, tempfile, urllib.request, zipfile, zlib

D = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(D, "release-key")
SITE = os.environ.get("TV_REMOTE_SITE", "https://github.com/sga95/tv-remote")  # another address only for the tests
USE = "tv-remote-release"  # written into the signature: the same key used for anything else gives a signature the Pi refuses


def rebuild(version, names, read, got):
    """The zip make_package.py makes from the files that read(name) gives: same order, date, permissions and line ends.
    The one thing taken from got, the zip to check, is the packed form of each file, once it unpacks to exactly that file:
    another computer may pack the same file into other bytes (Python 3.14 on Windows does)."""
    blobs = {}
    for n in names:
        data = read(n)
        if not n.endswith((".jpg", ".png", ".svg", ".ico", ".cmd")):
            data = data.replace(b"\r\n", b"\n")
        blobs[n] = data
    blobs["version.txt"] = (version + "\n").encode()
    blobs["SHA256SUMS"] = "".join(f"{hashlib.sha256(b).hexdigest()} *{n}\n" for n, b in sorted(blobs.items())).encode()
    z = zipfile.ZipFile(io.BytesIO(got))
    files, index = b"", b""
    for n in sorted(blobs):
        name = f"tv-remote-{version}/{n}".encode()
        d = zlib.decompressobj(-15)
        try:
            i = z.getinfo(name.decode())
            at = i.header_offset + 30 + len(name)
            packed = got[at:at + i.compress_size]
            same = d.decompress(packed, len(blobs[n]) + 1) == blobs[n] and d.eof and not d.unused_data
        except (KeyError, zlib.error):
            same = False
        if not same:
            return b""  # nothing that a published zip can be equal to
        # version needed, flags, deflate, 00:00 of 1 January 2026, checksum, the two sizes, length of the name, no extra field
        head = struct.pack("<HHHHHLLLHH", 20, 0, 8, 0, 46 << 9 | 1 << 5 | 1, zlib.crc32(blobs[n]), len(packed), len(blobs[n]), len(name), 0)
        index += b"PK\1\2" + struct.pack("<BB", 20, 3) + head + struct.pack("<HHHLL", 0, 0, 0, 0o644 << 16, len(files)) + name
        files += b"PK\3\4" + head + name + packed
    return files + index + b"PK\5\6" + struct.pack("<HHHHLLH", 0, 0, len(blobs), len(blobs), len(index), len(files), 0)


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
        git = lambda *a, **k: subprocess.run(["git", "-C", t, *a], check=True, capture_output=True, **k).stdout
        subprocess.run(["git", "clone", "--quiet", "--bare", "--depth", "1", "--branch", f"v{version}", SITE, t], check=True)
        known = set(git("ls-tree", "-r", "-z", "--name-only", "HEAD").decode().split("\0"))
        commit = git("log", "-1", "--format=%H, %cd", "--date=iso").decode().strip()
        root = f"tv-remote-{version}/"
        inside = [n[len(root):] if n.startswith(root) else n for n in zipfile.ZipFile(io.BytesIO(got)).namelist()]
        names = [n for n in inside if n not in ("version.txt", "SHA256SUMS")]
        strange = [n for n in names if n not in known]
        if strange:
            sys.exit(f"STOP, not signed: the zip holds files that are not in the repository: {', '.join(strange[:5])}")
        # One run of git for all of them: for each name a line that ends with its size, then the file, then a line end.
        said = io.BytesIO(git("cat-file", "--batch", input="".join(f"HEAD:{n}\n" for n in names).encode()))
        files = {}
        for n in names:
            files[n] = said.read(int(said.readline().split()[-1]))
            said.read(1)
        mine = rebuild(version, names, files.get, got)
    if mine != got:
        sys.exit("STOP, not signed: the published zip is not what the files at the tag give. Somebody changed it, or it was built in another way.")
    print(f"      the same: these files, and nothing else in the zip. SHA-256 {hashlib.sha256(got).hexdigest()}\n      commit {commit}")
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
    with tempfile.TemporaryDirectory() as t:
        signers = os.path.join(t, "signers")
        with open(signers, "wb") as f:
            f.write(f'release namespaces="{USE}" {pub}\n'.encode())
        ok = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", signers, "-I", "release", "-n", USE, "-s", path + ".sig"], input=got, capture_output=True)
    if ok.returncode or not pub.startswith("ssh-ed25519 "):
        os.remove(path + ".sig")
        sys.exit("STOP: the signature does not match release-key.pub, or the key is not an Ed25519 key. Removed.")
    print(f"SIGNED. Now attach this file to the release:\n      {path}.sig\n      {SITE}/releases/edit/v{version}   (drop it on the files box, then Update release)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, zipfile.BadZipFile, subprocess.CalledProcessError) as e:  # no network, no such release, a wrong passphrase
        sys.exit(f"STOP, not signed: {e}")
