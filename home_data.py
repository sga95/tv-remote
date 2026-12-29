# SPDX-License-Identifier: AGPL-3.0-or-later
"""Nothing about the maintainer's home goes out: no hour of what happened there, no name of a computer there.

    python home_data.py                 every file of the repository
    python home_data.py --zip FILE      every file inside the download, before it is published
    python home_data.py --text FILE     a text before it is published: a pull request, a message, release notes (- reads it from the keyboard)
    python home_data.py --event FILE    the same for the pull request of a GitHub event, with its commit messages
    python home_data.py --hook          from now on `git push` on this copy stops when one of these is found

It looks for any hour, not for a list of hours already known: a list would have to hold the real ones, in public.
The hours that say nothing about a home (a made-up example, a setting of the remote) are in home_data_ok.txt, each with
its file and how many times. A picture cannot be read: every picture is in that file with its fingerprint, and a new or
changed one stops everything until somebody has opened it and written the new line. What it does not see: an hour drawn
only as the hands of a clock in an .svg, and a computer's name that does not look like one of a Raspberry Pi.
Standard library only."""
import collections, hashlib, json, os, re, subprocess, sys, zipfile

D = os.path.dirname(os.path.abspath(__file__))
OK = "home_data_ok.txt"
ONLINE = "GITHUB_ACTIONS" in os.environ   # the log there is public: say where, never what
H = r"(?:[01]?\d|2[0-4])"
EN = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|midnight|noon)"
IT = r"(?:una|due|tre|quattro|cinque|sei|sette|otto|nove|dieci|undici|dodici|mezzanotte|mezzogiorno)"
DAY = r"(?:in the (?:morning|evening|afternoon|night)|at night|o'clock|every night|each night)"
GIORNO = r"(?:di notte|di mattina|del mattino|di sera|di pomeriggio|ogni notte|della notte)"
HOUR = re.compile("|".join([
    r"(?<![0-9A-Fa-f:.])%s:[0-5]\d(?::[0-5]\d(?:[.,]\d+)?)?(?![0-9A-Fa-f:])" % H,                 # with or without the seconds, as in a log
    r"(?<![\w:.])%s(?:[:.][0-5]\d)? ?(?:am|pm|a\.m\.|p\.m\.)(?![\w-])" % H,
    r"\b(?:at|from|until|till|since|before|after|between|around|about|by) %s\.[0-5]\d(?![\w.%%]| (?:s|ms|seconds|MB|GB|V|A|W)\b)" % H,
    r"\b(?:half|quarter) (?:past|to) (?:%s|%s)\b" % (EN, H),
    r"\b(?:%s|%s) o'clock\b" % (EN, H),
    r"\b(?:between|from) (?:%s|%s) (?:and|to|till|until) (?:half past |quarter to |quarter past )?(?:%s|%s),? %s" % (EN, H, EN, H, DAY),
    r"\b(?:at|from|to|until|around|about|by) (?:%s|%s),? %s" % (EN, H, DAY),
    r"(?:night|morning|evening|dawn|restart|reboot|sleep|asleep|woke|wakes)[^.\n]{0,80}?\b(?:between|from) (?:%s|%s) (?:and|to|till|until) (?:%s|%s)\b(?! (?:min|sec|time|night|hour|day|second|TV))" % (EN, H, EN, H),
    r"\b(?:between|from) (?:%s|%s) (?:and|to|till|until) (?:%s|%s)\b[^.\n]{0,40}?(?:night|morning|evening|dawn)" % (EN, H, EN, H),
    r"\b(?:every|each|one|that) night,? (?:at|between|around|from|about) (?:%s|%s)\b" % (EN, H),
    r"\b(?:alle|dalle|verso le|prima delle|dopo le|tra le|fra le|ore) %s(?:[:.,h][0-5]\d)?(?!\d|[.,]\d| (?:persone|volte|voci|righe|PR|TV|prove|ore)\b)" % H,
    r"\b(?:tra|fra) (?:le|la|l')\s?%s e (?:le|la|l')\s?%s\b" % (IT, IT),
    r"\bdall[e'] ?%s all[e'] ?%s\b|\bverso (?:le |l'|la )%s\b" % (IT, IT, IT),
    r"\b(?:alle|all'|dalle|dall'|le) ?%s(?: e (?:mezza|mezzo|un quarto)| %s)" % (IT, GIORNO),
    r"\b%s[h.][0-5]\d %s" % (H, GIORNO),
]), re.I)
NAME = re.compile(r"(?<![A-Za-z0-9-])(?:pi-?\d\w*|raspberry(?:pi)\w*)|(?<![A-Za-z0-9-])pi[\w-]*\.(?:local|lan|home)\b", re.I)
PICTURE = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".avif", ".bmp", ".heic", ".mp4", ".mov", ".pdf")


def hits(text):
    """[(line number, what was found)]. A drawing is read twice: as it is, and without its tags, where an hour cut by a <tspan> joins up."""
    found = []
    for n, line in enumerate(text.splitlines(), 1):
        here = [m.group(0) for r in (HOUR, NAME) for m in r.finditer(line)]
        if "<" in line and ">" in line:
            bare = [m.group(0) for r in (HOUR, NAME) for m in r.finditer(re.sub(r"<[^<>]*>", "", line))]
            here += list((collections.Counter(bare) - collections.Counter(here)).elements())
        found += [(n, x) for x in here]
    return found


def accepted():
    """home_data_ok.txt: {(file, hour): how many} and {file: fingerprint}."""
    hours, seen = collections.Counter(), {}
    with open(os.path.join(D, OK), encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            part = line.rstrip("\r\n").split(" | ")
            if part[0] == "hour" and len(part) == 4:
                hours[part[1], part[2]] += int(part[3])
            elif part[0] == "seen" and len(part) == 3:
                seen[part[1]] = part[2]
            elif line.strip() and not line.startswith("#"):
                sys.exit("STOP: %s, line %d: neither `hour | file | hour | how many` nor `seen | file | fingerprint`" % (OK, n))
    return hours, seen


def look(name, data, ok, bad):
    """Checks one file by its bytes. bad gets (where, the line that would accept it, what was found)."""
    hours, seen = ok
    for value in [x for _, x in hits(name)]:
        bad.append((name + ": in the name of the file", "", value))
    mark = hashlib.sha256(data).hexdigest()[:32]
    if seen.get(name) == mark:
        return
    try:
        text = None if name.lower().endswith(PICTURE) else data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = None
    if text is None or name in seen:   # a picture, or a file accepted as a whole that is no longer the same
        bad.append((name + ": nobody has looked at this %s yet" % ("picture" if text is None else "version"), "seen | %s | %s" % (name, mark), ""))
        return
    count = collections.Counter(x for _, x in hits(text))
    for value, n in count.items():
        if n > hours[name, value]:
            lines = ", ".join(str(i) for i, x in hits(text) if x == value)
            bad.append(("%s, line %s" % (name, lines), "hour | %s | %s | %d" % (name, value, n), value))


def look_text(name, text, ok, bad):
    """A text about to go out: only the hours accepted for "text", however many times."""
    for n, value in hits(text):
        if not ok[0]["text", value]:
            bad.append(("%s, line %d" % (name, n), "hour | text | %s | 1" % value, value))


def repository():
    names = subprocess.run(["git", "-C", D, "ls-files", "-z"], capture_output=True, check=True).stdout.decode("utf-8")
    return [n for n in names.split("\0") if n and n != OK and os.path.isfile(os.path.join(D, n))]


def main(args):
    ok, bad = accepted(), []
    what = args[0] if args else ""
    if what == "--hook":
        path = subprocess.run(["git", "-C", D, "rev-parse", "--git-path", "hooks/pre-push"], capture_output=True, check=True).stdout.decode().strip()
        path = os.path.join(D, path)
        if os.path.exists(path) and "home_data.py" not in open(path, encoding="utf-8").read():
            sys.exit("STOP: %s exists already, and it is not this one: add the line `python3 home_data.py --push` to it by hand" % path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("#!/bin/sh\n# written by home_data.py --hook\ncd \"$(git rev-parse --show-toplevel)\" || exit 1\n"
                    "if python3 -c '' 2>/dev/null; then exec python3 home_data.py --push; else exec python home_data.py --push; fi\n")
        os.chmod(path, 0o755)
        print("from now on `git push` on this copy looks first")
        return
    if what == "--zip":
        with zipfile.ZipFile(args[1]) as z:
            for i in z.infolist():
                if not i.is_dir() and i.filename.partition("/")[2] != OK:
                    look(i.filename.partition("/")[2] or i.filename, z.read(i), ok, bad)
    elif what == "--text":
        text = sys.stdin.read() if args[1] == "-" else open(args[1], encoding="utf-8").read()
        look_text("the text", text, ok, bad)
    elif what == "--event":
        with open(args[1], encoding="utf-8") as f:
            pull = json.load(f)["pull_request"]
        look_text("title", pull["title"], ok, bad)
        look_text("description", pull["body"] or "", ok, bad)
        look_text("branch", pull["head"]["ref"], ok, bad)
        look_text("commit messages", messages("%s..%s" % (pull["base"]["sha"], pull["head"]["sha"])), ok, bad)
    elif what in ("", "--push"):
        there = collections.Counter()
        for name in repository():
            with open(os.path.join(D, name), "rb") as f:
                data = f.read()
            look(name, data, ok, bad)
            there[name] = 1
            if name not in ok[1]:
                there.update((name, x) for _, x in hits(data.decode("utf-8", "replace")))
        for key, n in [*ok[0].items(), *((k, 1) for k in ok[1])]:   # a permission nobody uses is a hole for the next one
            if there[key] < n and key[0] != "text":
                bad.append(("%s: accepts more than there is in %s. Take it away" % (OK, key if isinstance(key, str) else key[0]), "", ""))
        if what:   # everything not yet on GitHub: the messages, and each step, because the steps stay in the history
            look_text("commit messages", messages("HEAD --not --remotes"), ok, bad)
            steps(ok, bad)
    else:
        sys.exit(__doc__)
    if bad:
        print("STOP: this could say something about a home.\n")
        for where, _, value in bad:
            print("  " + where + (": " + value if value and not ONLINE else ""))
        print("\nFirst choice: write it without the hour or the name.\n"
              "Only if it is made up, or a setting of the remote, or a picture you have just opened: accept it in %s.\n"
              "Never put a real one there: that file is public too." % OK)
        if ONLINE:
            print("What was found is not written here, because this page is public. On your computer: python home_data.py")
        else:
            print("".join("\n" + line for _, line, _ in bad if line))
        sys.exit(1)
    print("nothing about a home")


def messages(span):
    return subprocess.run(["git", "-C", D, "log", "--format=%B", *span.split()], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def steps(ok, bad):
    """The added lines of every commit not yet on GitHub: an hour added and then taken away is in the history all the same."""
    log = subprocess.run(["git", "-C", D, "log", "-p", "--no-color", "--no-ext-diff", "--unified=0", "--format=%x00%h", "HEAD", "--not", "--remotes", "--", ".", ":!" + OK],
                         capture_output=True, check=True).stdout.decode("utf-8", "replace")
    name = commit = ""
    for line in log.splitlines():
        if line.startswith("\0"):
            commit = line[1:]
        elif line.startswith("+++ b/"):
            name = line[6:]
        elif line.startswith("+") and not line.startswith("+++"):
            for _, value in hits(line[1:]):
                if not ok[0][name, value] and name not in ok[1]:
                    bad.append(("%s, in the commit %s (join the commits into one before you push)" % (name, commit), "hour | %s | %s | 1" % (name, value), value))


if __name__ == "__main__":
    main(sys.argv[1:])
