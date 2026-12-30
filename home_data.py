# SPDX-License-Identifier: AGPL-3.0-or-later
"""Nothing about the maintainer's home goes out: no hour of what happened there, no name of a computer there.

    python home_data.py                 every file of the repository
    python home_data.py --zip FILE      every file inside the download, before it is published
    python home_data.py --text FILE     a text before it is published: a pull request, a message, release notes (- reads it from the keyboard)
    python home_data.py --event FILE    the same for the pull request of a GitHub event, with its commit messages
    python home_data.py --new COMMIT    what the list accepts today and did not at that commit or tag, for the owner to read
    python home_data.py --hook          from now on `git push` on this copy stops when one of these is found

It looks for any hour, not for a list of hours already known: a list would have to hold the real ones, in public.
The hours that say nothing about a home (a made-up example, a setting of the remote) are in home_data_ok.txt, each with
its file and how many times. Whoever adds a line there shows it to the owner. A picture cannot be read: every picture,
also one written inside a text, is in that file with its fingerprint, and a new or
changed one stops everything until somebody has opened it and written the new line. What it does not see: an hour drawn
only as the hands of a clock in an .svg, a computer's name that does not look like one of a Raspberry Pi, a turn of phrase
nobody thought of.
Standard library only."""
import collections, hashlib, json, os, re, subprocess, sys, unicodedata, zipfile

D = os.path.dirname(os.path.abspath(__file__))
OK = "home_data_ok.txt"
ONLINE = "GITHUB_ACTIONS" in os.environ   # the log there is public: say where, never what
H = r"(?:[01]?\d|2[0-4])"
EN = r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|midnight|noon)"
IT = r"(?:una|due|tre|quattro|cinque|sei|sette|otto|nove|dieci|undici|dodici|tredici|quattordici|quindici|sedici|diciassette|diciotto|diciannove|venti(?:due|tr[eé]|quattro)?|ventuno|mezzanotte|mezzogiorno)"
DAY = r"(?:in the (?:early )?(?:morning|evening|afternoon|night)|at night|o'? ?clock|(?:every|each) (?:morning|evening|afternoon|night|day))"
GIORNO = r"(?:(?:di|della|ogni) notte|di mattina|(?:del|ogni) mattin[oa]|della mattina|di sera|della sera|ogni sera|(?:di|del) pomeriggio|ogni giorno)"
NIGHT = r"(?:night|restart|reboot|woke|wakes|asleep|small hours|wee hours|dawn|notte|riavvi|risvegli|spegn|riaccen|accensione|piccole ore|alba)"
MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|march|april|may|june|july|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)"
# A number after "at" or "alle" is an hour when the phrase ends there or goes on without a noun; before a noun it counts things.
ENDS = r"(?=\W*$|\s*[.,;:!?)\]\"\u201d\u00bb|<]|\s+(?:in|on|at|and|or|every|each|the|a|an|to|till|until|it|its|he|she|they|we|i|you|when|while|but|for|again|already|this|that|then|so|because|as|with|without|sharp|exactly|nobody|somebody|turns?|wakes?|starts?|restarts?)\b)"
FINE = r"(?=\W*$|\s*[.,;:!?)\]\"\u201d\u00bb|<]|\s+(?:di|del|della|dello|la|il|lo|le|i|gli|un|una|si|e|o|ed|ma|in|al|alle|a|da|per|con|fino|ogni|quando|mentre|circa|che|non|ha|era|poi|tutte|nessuno|qualcuno)\b)"
CLOCK = r"(?<![0-9A-Fa-f:.])%s:[0-5]\d(?::[0-5]\d(?:[.,]\d+)?)?(?![0-9A-Fa-f:])" % H   # with or without the seconds, as in a log
HOUR = re.compile("|".join(x.replace("<H>", H).replace("<EN>", EN).replace("<IT>", IT).replace("<N>", "(?:%s|%s)" % (EN, H)).replace("<I>", "(?:%s|%s)" % (IT, H))
                           .replace("<DAY>", DAY).replace("<GIORNO>", GIORNO).replace("<MONTH>", MONTH).replace("<NIGHT>", NIGHT).replace("<ENDS>", ENDS).replace("<FINE>", FINE) for x in [
    CLOCK,
    r"(?<![\w:.])<H>(?:[:.][0-5]\d)? ?(?:am|pm|a\.m\.|p\.m\.)(?![\w-])",
    r"\b<EN>(?:[ -](?:oh[ -])?(?:five|ten|fifteen|twenty|thirty|forty|fifty)(?:[ -]five)?)? (?:am|pm|a\.m\.|p\.m\.)(?![\w-])",
    r"(?<![\w.-])(?:<H>h|0\d h )[0-5]\d(?:m(?:[0-5]\ds)?)?(?!\w)",
    r"\b\d\d?/\w{3}/\d{4}:<H>:[0-5]\d(?::[0-5]\d)?",   # the log of a web server
    r"[\"']?\b(?:hour|hour_?of_?day|tm_hour|ora)\b[\"']? ?[:=] ?[\"']?<H>\b(?!-)",
    r"\b(?:datetime|Date|UTC|time)\((?:20\d\d, ?\d+, ?\d+, ?)?<H>, ?[0-5]?\d\b|\bsetHours\((?!0\b)<H>\b",
    r"(?<![\w.-])<H>-[0-5]\d-[0-5]\d(?![\w-])",
    r"(?<![\w.,])0\d\.[0-5]\d(?![\w.%])",
    r"\bT[0-2]\d[0-5]\d[0-5]\dZ|(?<![\w.])[0-2]\d[0-5]\d ?(?:hrs|hours)\b|\bat 0\d[0-5]\d\b|<NIGHT>[^.\n]{0,30}? at [0-2]\d[0-5]\d\b",
    r"(?<![\w.])1[78]\d{8}(?:\d{3}|\.\d+)?(?!\w|\.\d)",   # seconds since 1970, as a program writes them
    r"(?<![\d*])[0-5]?\d <H> \* \*",   # a line of cron
    r"(?<!\d)20\d\d-?[01]\d-?[0-3]\d[T_ -]<H>-?[0-5]\d(?:-?[0-5]\d)?(?!\d|-\d)",
    r"(?<!\d)(?:20\d\d[/.-][01]?\d[/.-][0-3]?\d|[0-3]?\d[/.-][01]?\d[/.-]20\d\d),? <H>\.[0-5]\d(?:\.[0-5]\d)?(?![\w.])",
    r"\b<MONTH>[^.\n]{0,12}?[ ,(]<H>\.[0-5]\d(?![\w.%])",
    r"(?<![\w.])<H>\.[0-5]\d,? (?:on|of|del|di|il) \d{1,2} <MONTH>\b",
    r"\b(?:at|from|until|till|since|before|after|between|around|about|by) <H>\.[0-5]\d(?![\w.%]| (?:s|ms|seconds|MB|GB|V|A|W)\b)",
    r"\b(?:half|quarter|five|ten|twenty|twenty-five|\d{1,2})(?: minutes)? past <N>\b",
    r"\bquarter to <N>\b|\bquarter (?:of|before|till) <EN><ENDS>",
    r"(?<!from )(?<!between )\b(?:five|ten|twenty|twenty-five)(?: minutes)? to <EN><ENDS>",
    r"\bhalf <EN><ENDS>|\b<EN>-(?:thirty|fifteen|forty-five)\b|\b<N>[ -]?ish\b",
    r"\bat (?:about|around|roughly|nearly|almost|exactly) <N><ENDS>|\bsome(?:where|time) (?:after|before|around|past|about) <N>\b",
    r"\b<NIGHT>[^.\n]{0,40}?\b(?:about|around|after|before|past|nearly|almost) <N><ENDS>|\bfrom <N> on(?:wards?)?\b|\bby <H> (?:it|he|she|they|we|i|the (?:tv|pi))\b",
    r"\b(?:at|since|until|till|around|towards|by(?! one)|before) <EN><ENDS>|\b(?:after|past|before|until|since|around|at) (?:midnight|noon|dawn)\b",
    r"\bat <EN> (?:oh |o)?(?:five|ten|eleven|twelve|\w+teen|twenty|thirty|forty|fifty)\b",
    r"\b(?:around|until|till|since) <H><ENDS>(?!\s*[%.:]\d)",
    r"\bat <H><ENDS>(?!\s*[%.:]\d)",
    r"\b(?:shortly|just|soon|right|well|long|little|a bit|minutes|hours?) (?:before|after|past) <N>\b",
    r"(?<![\w.:])<N>(?:[ -](?:oh|five|ten|fifteen|twenty|thirty|forty|fifty)(?:[ -]\w+)?)? <DAY>",
    r"\bbetween <N> and (?:half past |quarter to |quarter past )?<N><ENDS>",
    r"(?:night|morning|evening|dawn|restart|reboot|sleep|asleep|woke|wakes)[^.\n]{0,80}?\b(?:between|from) <N> (?:and|to|till|until) <N>\b(?! (?:min|sec|time|night|hour|day|second|TV))",
    r"(?:night|window|restarts?|reboots?|fascia|notte)[^.\n]{0,30}?(?<![\w.:-])<N>(?: to | a |[-\u2013])<N>(?![\w:-]| (?:min|sec|time|night|hour|day|TV))",
    r"\b(?:between|from) <N> (?:and|to|till|until) <N>\b[^.\n]{0,40}?(?:night|morning|evening|dawn)",
    r"\b(?:alle|dalle|verso le|prima delle|dopo le|tra le|fra le|ore) <H>(?:[:.,h][0-5]\d)?(?!\d|[.,]\d| (?:persone|volte|voci|righe|PR|TV|prove|ore)\b)",
    r"\b(?:alle|all'|dalle|dall'|verso (?:le |l'|la )|prima delle |dopo (?:le |l'|la )|(?:tra|fra|entro|sulle|sono|erano) (?:le |l'|la )?) ?<IT>(?: passate\b|<FINE>)",
    r"\b(?:dopo|prima di|verso|fino a|circa) (?:mezzanotte|mezzogiorno)\b|\b(?:mezzanotte|mezzogiorno) e \w+",
    r"\ba (?:mezzanotte|mezzogiorno)\b",
    r"\b<IT> meno (?:un quarto|cinque|dieci|venti|venticinque)\b|\bore <IT>\b",
    r"\b(?:sono|erano|saranno|fatte) (?:le |l')<I><FINE>|\ble <H> (?:passate|e (?:mezza|mezzo|un quarto|[0-5]\d))\b",
    r"\b<NIGHT>\w*[^.\n]{0,20}? (?:delle |dell')<I><FINE>",
    r"\b(?:le|l'|la|alle|all'|dalle|dall') ?<IT> e (?:mezza|mezzo|un quarto|tre quarti|cinque|dieci|venti|venticinque|trenta|quaranta|cinquanta)\b",
    r"\b(?:tra|fra) (?:(?:le |la |l')<I>|mezzanotte|mezzogiorno) e (?:(?:le |la |l')<I>|mezzanotte|mezzogiorno)\b",
    r"\bdall[e'] ?<IT> (?:fino )?all[e'] ?<IT>\b",
    r"(?<![\w.:])<I>(?:[h.:][0-5]\d| e \w+)? <GIORNO>",
]), re.I | re.M)
NAME = re.compile(r"(?<![\w-])(?!raspberry|the)[a-z]\w*-r?pi-?\d\w*|(?<![\w-])rpi-(?!imager|update|eeprom|clone|connect)\w+|\bhost(?:name)?[\"']? ?[:=] ?[\"']?r?pi\b[ -]?\w*|(?<=\w)@(?!api)[\w-]*pi\d?\b(?!\.)|(?<![A-Za-z0-9-])(?:r?pi-?\d\w*|raspi-?\d\w*|raspberry(?:-?pi)?-?\d\w*|raspberry(?:pi)\w*|pi(?:zero)\w*)|\b(?!raspberry|the)\w+-pi\b(?!-)|\b\w+-raspberry\b(?!-pi)|(?<![A-Za-z0-9-])r?pi[\w-]*\.(?:local|lan|home)\b", re.I)
INSIDE = re.compile(r"data:image/[\w.+-]+;base64,([A-Za-z0-9+/=]{200,})")   # a picture written inside a text
PICTURE = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".ico", ".avif", ".bmp", ".heic", ".mp4", ".mov", ".pdf")


def hits(text):
    """[(line number, what was found)]. A drawing is read twice: as it is, and without its tags, where an hour cut by a <tspan> joins up."""
    found, text = [], unicodedata.normalize("NFKC", text).replace("\u2236", ":").replace("\u2019", "'")
    text = re.sub(r"&(?:#0*58|#x0*3a|colon);", ":", text, flags=re.I)
    for n, line in enumerate(text.splitlines(), 1):
        here = [m.group(0) for r in (HOUR, NAME) for m in r.finditer(line)]
        if "<" in line and ">" in line:
            bare = [m.group(0) for r in (HOUR, NAME) for m in r.finditer(re.sub(r"<[^<>]*>", "", line))]
            here += list((collections.Counter(bare) - collections.Counter(here)).elements())
        found += [(n, x) for x in here]
    if "<svg" in text or "<html" in text:   # an hour drawn in two pieces, one line under the other
        whole = collections.Counter(re.findall(CLOCK, re.sub(r"\s*<[^<>]*>\s*", "", text))) - collections.Counter(x for _, x in found)
        found += [(0, x) for x in whole.elements()]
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
    for i, m in enumerate(INSIDE.finditer(text), 1):
        inside, mark = "%s#%d" % (name, i), hashlib.sha256(m[1].encode()).hexdigest()[:32]
        if seen.get(inside) != mark:
            bad.append((inside + ": nobody has looked at this picture inside the file yet", "seen | %s | %s" % (inside, mark), ""))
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
    elif what == "--new":
        old = subprocess.run(["git", "-C", D, "show", args[1] + ":" + OK], capture_output=True).stdout.decode("utf-8").splitlines()   # not there yet: all of it is new
        with open(os.path.join(D, OK), encoding="utf-8") as f:
            new = [x for x in f.read().splitlines() if x.startswith(("hour | ", "seen | ")) and x not in old]
        print("%d new lines in %s since %s" % (len(new), OK, args[1]) + "".join("\n- `%s`" % x for x in new))
        return
    elif what in ("", "--push"):
        there = collections.Counter()
        for name in repository():
            with open(os.path.join(D, name), "rb") as f:
                data = f.read()
            look(name, data, ok, bad)
            text = data.decode("utf-8", "replace")
            there.update([name, *("%s#%d" % (name, i) for i, _ in enumerate(INSIDE.finditer(text), 1))])
            if name not in ok[1]:
                there.update((name, x) for _, x in hits(text))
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
