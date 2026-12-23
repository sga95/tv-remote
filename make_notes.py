# SPDX-License-Identifier: AGPL-3.0-or-later
"""Write the notes of a release to standard output, from docs/release-notes.md and CHANGELOG.md.

The release workflow runs it:  python3 make_notes.py VERSION ZIP_SHA256 ZIP_SIZE PRECHECK_SHA256 PRECHECK_SIZE
The workflow "Older release notes" runs, on the list GitHub gives of the releases (gh api .../releases):
  python3 make_notes.py --older RELEASES.json [TAG ...]   the tags of the releases older than the latest (all, or the ones named)
  python3 make_notes.py --old RELEASES.json TAG           their notes, from docs/release-notes-old.md: a link to the latest,
  the version's own text, its guide (README.md at its tag) and its own files with the size and SHA-256 GitHub lists.
- "New in": the text under the version's heading in CHANGELOG.md, down to its first bullet. Links to files of the
  repository point to the release's tag. A picture there (a line ![text](docs/file.jpg)) goes to the top of the notes;
  without one, the top shows docs/layouts.jpg.
- "Recent versions": the line under the heading of each of the three full releases before it.
- The zip's "SHA-256: <hex>" stays the last line of its kind (and not after "("): the Raspberry Pi runbooks read it there
  when GitHub lists no digest for the zip. The script stops if it is not.
Standard library only.
"""
import os
import re
import sys

REPO = "sga95/tv-remote"
HERE = os.path.dirname(os.path.abspath(__file__))
LOCAL_LINK = re.compile(r"\]\((?!https?:|#|mailto:)([^)\s]+)\)")   # ](docs/x.md), not ](https://...) or ](#anchor)


def section(changelog, version):
    """The text under '## <version> (...)', down to its first bullet or the next heading."""
    m = re.search(r"^## %s \(.*\n" % re.escape(version), changelog, re.M)
    if not m:
        sys.exit("CHANGELOG.md has no '## %s' heading" % version)
    rest = changelog[m.end():]
    end = re.search(r"^(## |- )", rest, re.M)
    return rest[:end.start() if end else len(rest)].strip()


def version_key(version):
    """'2.0.0-beta.3' -> (2, 0, 0, 0, 3), '2.0.0' -> (2, 0, 0, 1, 0): a beta comes before its full release; None if neither."""
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(-beta(?:\.(\d+))?)?", version)
    if not m:
        return None
    return (int(m[1]), int(m[2]), int(m[3])) + ((0, int(m[5] or 1)) if m[4] else (1, 0))


def read(*path):
    return open(os.path.join(HERE, *path), encoding="utf-8").read()


def urls(version):
    """The tag, the base links at the tag (files, raw files, downloads), and a function that points local links there."""
    tag = "v" + version
    blob = "https://github.com/%s/blob/%s/" % (REPO, tag)
    raw = "https://raw.githubusercontent.com/%s/%s/" % (REPO, tag)
    download = "https://github.com/%s/releases/download/%s/" % (REPO, tag)
    return tag, blob, raw, download, lambda text: LOCAL_LINK.sub(lambda m: "](" + blob + m.group(1) + ")", text)


def picture(news, raw, hero, alt):
    """A line ![text](path) in the news becomes the picture at the top; without one, the given picture stays."""
    pic = re.search(r"^!\[([^\]]*)\]\(([^)\s]+)\)[ \t]*$", news, re.M)
    if pic:
        alt, hero = pic.group(1), (pic.group(2) if pic.group(2).startswith("https:") else raw + pic.group(2))
        news = (news[:pic.start()] + news[pic.end():]).strip()
    return news, hero, alt


def recent_rows(changelog, version, to_tag):
    """One table row per full release before this version (three at most): its number and the line under its heading."""
    full = re.findall(r"^## (\d+\.\d+\.\d+) \(.*\n(.*)", changelog, re.M)
    older = [(v, line) for v, line in full if version_key(v) < version_key(version.split("-")[0])][:3]
    return "\n".join("| %s | %s |" % (v, to_tag(line).replace("|", "\\|")) for v, line in older)


def fill(template, fields, zip_sha):
    out = re.sub(r"\A<!--.*?-->\s*", "", template, flags=re.S)
    for name, value in fields.items():
        out = out.replace("{{%s}}" % name, value)
    out = re.sub(r"\n{3,}", "\n\n", out)   # a field left empty leaves no gap
    if "{{" in out:
        sys.exit("the template has a field make_notes.py does not fill: " + out[out.index("{{"):][:30])
    found = re.findall(r"[^(]SHA-256: ([0-9a-f]{64})", out)
    if not found or found[-1] != zip_sha:
        sys.exit("the zip's 'SHA-256: <hex>' must be the last line of its kind (the Raspberry Pi runbooks read it)")
    return out


def notes(version, zip_sha, zip_size, pre_sha, pre_size):
    changelog, template = read("CHANGELOG.md"), read("docs", "release-notes.md")
    tag, blob, raw, download, to_tag = urls(version)
    news, hero, alt = picture(section(changelog, version), raw, raw + "docs/layouts.jpg",
                              "The five layouts of the remote: Smart, Touch, Future, 90s and Simple")
    news = to_tag(news) or "See CHANGELOG.md."
    recent = recent_rows(changelog, version, to_tag)

    if "-beta" in version:
        tip = ("> [!NOTE]\n> **This is a beta**, a pre-release: the guide and the Raspberry Pi runbooks keep the last full "
               "release. To try it, take the zip and its SHA-256 from this page by hand.")
    else:
        tip = ("> [!TIP]\n> **Remote on a Raspberry Pi with the Telegram runbook?** Send `/update remote` with the TV on: "
               "the Pi installs %s by itself. If the bot answers that the update failed, it is older than 3.0.0: run "
               "Step 2 of the Telegram runbook by hand once, then send `/update remote` again." % version)

    return fill(template, {"version": version, "hero": hero, "hero_alt": alt.replace('"', "'"), "news": news, "tip": tip,
                           "recent": recent, "blob": blob, "zip_url": download + "tv-remote-%s.zip" % version,
                           "zip_sha": zip_sha, "zip_size": str(zip_size), "precheck_url": download + "precheck.py",
                           "precheck_sha": pre_sha, "precheck_size": str(pre_size)}, zip_sha)


def older(releases):
    """The published releases of the remote (tags v<version>) older than the latest full one, newest first."""
    if len(releases) >= 100:
        sys.exit("100 releases or more: read the next pages of the list too")
    mine = [r for r in releases if not r.get("draft") and r["tag_name"].startswith("v") and version_key(r["tag_name"][1:])]
    full = [version_key(r["tag_name"][1:]) for r in mine if not r.get("prerelease")]
    keep = [r for r in mine if full and version_key(r["tag_name"][1:]) < max(full)]
    return sorted(keep, key=lambda r: version_key(r["tag_name"][1:]), reverse=True)


def old_notes(releases, tag):
    rel = next((r for r in older(releases) if r["tag_name"] == tag), None)
    if not rel:
        sys.exit("%s is not a published release older than the latest" % tag)
    version = tag[1:]
    changelog, template = read("CHANGELOG.md"), read("docs", "release-notes-old.md")
    tag, blob, raw, download, to_tag = urls(version)
    zip_name = "tv-remote-%s.zip" % version
    files = sorted((a for a in rel["assets"] if not a["name"].endswith(".sha256")), key=lambda a: a["name"] != zip_name)
    if not files or files[0]["name"] != zip_name:
        sys.exit("%s has no %s" % (tag, zip_name))
    for a in files:
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", a.get("digest") or ""):
            sys.exit("%s: GitHub lists no SHA-256 for %s" % (tag, a["name"]))
    zip_sha, zip_size = files[0]["digest"][7:], files[0]["size"]
    if zip_sha not in (rel.get("body") or "").lower():
        sys.exit("%s: the SHA-256 GitHub lists for the zip is not in the text of the release" % tag)

    whole = re.search(r"^## %s \(.*\n((?:(?!## ).*\n?)*)" % re.escape(version), changelog, re.M)
    news, hero, alt = picture(section(changelog, version), raw, raw + "docs/layouts.jpg", "The remote in version " + version)
    news = to_tag(news or "\n".join(re.findall(r"^- .*", whole.group(1), re.M))) or "See CHANGELOG.md."
    rows = recent_rows(changelog, version, to_tag)
    kind = "beta, a test version" if rel.get("prerelease") else "version"
    pre = any(a["name"] == "precheck.py" for a in files)
    return fill(template, {
        "older": "> [!WARNING]\n> **An older %s.** For a new install take the **[latest release](https://github.com/%s/releases/latest)**."
                 % (kind, REPO),
        "hero": hero, "hero_alt": alt.replace('"', "'"), "version": version, "tag": tag, "blob": blob, "news": news,
        "recent": "**The versions before it**\n\n| Version | What it brought |\n| --- | --- |\n" + rows if rows else "",
        "zip_url": download + zip_name, "zip_sha": zip_sha, "zip_size": str(zip_size),
        "precheck": " Before any download, `precheck.py` checks your network and your TV: `python precheck.py`." if pre else "",
        "files": "\n".join("- [`%s`](%s) · %d bytes<br>`%s`" % (a["name"], download + a["name"], a["size"], a["digest"][7:])
                           for a in files)}, zip_sha)


if __name__ == "__main__":
    if sys.argv[1:2] in (["--older"], ["--old"]) and len(sys.argv) >= 3:
        import json
        with open(sys.argv[2], encoding="utf-8") as f:
            releases = json.load(f)
        if sys.argv[1] == "--old" and len(sys.argv) == 4:
            sys.stdout.write(old_notes(releases, sys.argv[3]))
            sys.exit()
        if sys.argv[1] == "--older":
            tags = [r["tag_name"] for r in older(releases)]
            for t in sys.argv[3:]:
                if t not in tags:
                    sys.exit("%s is not a published release older than the latest" % t)
            print("\n".join(sys.argv[3:] or tags))
            sys.exit()
    if len(sys.argv) != 6 or not re.fullmatch(r"[0-9a-f]{64}", sys.argv[2]) or not re.fullmatch(r"[0-9a-f]{64}", sys.argv[4]):
        sys.exit("usage: python3 make_notes.py VERSION ZIP_SHA256 ZIP_SIZE PRECHECK_SHA256 PRECHECK_SIZE\n"
                 "       python3 make_notes.py --older RELEASES.json [TAG ...]\n       python3 make_notes.py --old RELEASES.json TAG")
    sys.stdout.write(notes(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], int(sys.argv[5])))
