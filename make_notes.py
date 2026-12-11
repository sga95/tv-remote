# SPDX-License-Identifier: AGPL-3.0-or-later
"""Write the notes of a release to standard output, from docs/release-notes.md and CHANGELOG.md.

The release workflow runs it:  python3 make_notes.py VERSION ZIP_SHA256 ZIP_SIZE PRECHECK_SHA256 PRECHECK_SIZE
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


def notes(version, zip_sha, zip_size, pre_sha, pre_size):
    read = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read()
    changelog, template = read("CHANGELOG.md"), read("docs", "release-notes.md")
    tag = "v" + version
    blob = "https://github.com/%s/blob/%s/" % (REPO, tag)
    raw = "https://raw.githubusercontent.com/%s/%s/" % (REPO, tag)
    download = "https://github.com/%s/releases/download/%s/" % (REPO, tag)
    to_tag = lambda text: LOCAL_LINK.sub(lambda m: "](" + blob + m.group(1) + ")", text)

    news = section(changelog, version)
    hero, alt = raw + "docs/layouts.jpg", "Four of the layouts of the remote: Touch, Future, 90s and Simple"
    pic = re.search(r"^!\[([^\]]*)\]\(([^)\s]+)\)[ \t]*$", news, re.M)
    if pic:
        alt, hero = pic.group(1), (pic.group(2) if pic.group(2).startswith("https:") else raw + pic.group(2))
        news = (news[:pic.start()] + news[pic.end():]).strip()
    news = to_tag(news) or "See CHANGELOG.md."

    number = lambda v: tuple(int(x) for x in v.split("."))
    full = re.findall(r"^## (\d+\.\d+\.\d+) \(.*\n(.*)", changelog, re.M)
    older = [(v, line) for v, line in full if number(v) < number(version.split("-")[0])][:3]
    recent = "\n".join("| %s | %s |" % (v, to_tag(line).replace("|", "\\|")) for v, line in older)

    if "-beta" in version:
        tip = ("> [!NOTE]\n> **This is a beta**, a pre-release: the guide and the Raspberry Pi runbooks keep the last full "
               "release. To try it, take the zip and its SHA-256 from this page by hand.")
    else:
        tip = ("> [!TIP]\n> **Remote on a Raspberry Pi with the Telegram runbook?** Send `/update remote` with the TV on: "
               "the Pi installs %s by itself. Nothing else to do." % version)

    out = re.sub(r"\A<!--.*?-->\s*", "", template, flags=re.S)
    fields = {"version": version, "hero": hero, "hero_alt": alt.replace('"', "'"), "news": news, "tip": tip,
              "recent": recent, "blob": blob, "zip_url": download + "tv-remote-%s.zip" % version, "zip_sha": zip_sha,
              "zip_size": str(zip_size), "precheck_url": download + "precheck.py", "precheck_sha": pre_sha,
              "precheck_size": str(pre_size)}
    for name, value in fields.items():
        out = out.replace("{{%s}}" % name, value)
    if "{{" in out:
        sys.exit("docs/release-notes.md has a field make_notes.py does not fill: " + out[out.index("{{"):][:30])
    found = re.findall(r"[^(]SHA-256: ([0-9a-f]{64})", out)
    if not found or found[-1] != zip_sha:
        sys.exit("the zip's 'SHA-256: <hex>' must be the last line of its kind (the Raspberry Pi runbooks read it)")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 6 or not re.fullmatch(r"[0-9a-f]{64}", sys.argv[2]) or not re.fullmatch(r"[0-9a-f]{64}", sys.argv[4]):
        sys.exit("usage: python3 make_notes.py VERSION ZIP_SHA256 ZIP_SIZE PRECHECK_SHA256 PRECHECK_SIZE")
    sys.stdout.write(notes(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], int(sys.argv[5])))
