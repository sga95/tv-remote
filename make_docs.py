# SPDX-License-Identifier: AGPL-3.0-or-later
"""Draw the pictures of README.md and docs/architecture.md: docs/design/*.svg, in the colours of sgalliani.com.

  python3 make_docs.py           writes them
  python3 make_docs.py --count   first counts the repository again (git history, languages) into docs/design/counted.json
The numbers on them are read from the code and from docs/proof.md, never typed here: test_remote_fast.py draws them
again and fails when a saved picture no longer matches. What changes at every commit is counted by --count, and the
picture carries the day it was counted. Not in the download. Standard library only."""
import ast, datetime, glob, json, os, re, subprocess, sys
from html import escape

D = os.path.dirname(os.path.abspath(__file__))
BG, BOX, INNER, LINE, INK, SOFT, VIOLET, PALE = "#0b0b13", "#14141e", "#1b1b28", "#33334a", "#ececf2", "#a9a3c0", "#8b5cf6", "#b9a7f5"
MONO, SANS = "'JetBrains Mono',ui-monospace,Menlo,Consolas,monospace", "Inter,system-ui,-apple-system,'Segoe UI',sans-serif"


def read(*path):
    with open(os.path.join(D, *path), encoding="utf-8") as f:
        return f.read()


def facts():
    """Every number on the pictures, with the place it comes from."""
    code = read("remote_fast.py")
    states = [row.rsplit("|", 2)[1].strip() for row in re.findall(r"^\|.*\|$", read("docs", "proof.md").split("\n## ")[0], re.M)[2:]]
    value = lambda pattern: re.search(pattern, code, re.M)[1]
    return {
        "tested": sum(s.startswith("tested") for s in states), "claims": len(states),
        "tvs": len(glob.glob(os.path.join(D, "tvs", "*.json"))),
        "port": value(r"^PORT = (\d+)"), "days": value(r"^DEV_DAYS = (\d+)"),
        "layouts": len(ast.literal_eval(value(r"^LAYOUTS = (\(.*\))$"))),
        "tries": value(r"if count < (\d+):"), "keep": value(r"last_up, missing, bt_look = .*\n    while True:\n        time\.sleep\((\d+)\)"),
        "packets": re.search(r"([\d,]+) packets, none lost", read("docs", "proof.md"))[1],
    }


def text(x, y, s, size=20, fill=INK, mono=False, weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}"'
            + (f' font-family="{MONO}"' if mono else "") + f">{escape(s)}</text>")


def box(x, y, w, h, title, *lines, fill=BOX, stroke=LINE, dash=""):
    out = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="1.5"{dash and " stroke-dasharray=" + chr(34) + dash + chr(34)}/>'
    out += text(x + 16, y + 32, title, 21, weight=600)
    return out + "".join(text(x + 16, y + 60 + 25 * i, s, 17, SOFT) for i, s in enumerate(lines))


def arrow(path, label="", x=0, y=0, anchor="start", dash=False):
    return (f'<path class="{"opt" if dash else "flow"}" d="{path}" marker-end="url(#a)"/>'
            + (text(x, y, label, 16, PALE, True, anchor=anchor) if label else ""))


def svg(w, h, title, desc, *body):
    """One picture. The moving dashes run only for who has not asked their system for less motion."""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d" font-family="{SANS}">\n'
            f'<title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>\n'
            f'<defs><marker id="a" markerWidth="12" markerHeight="12" refX="8" refY="4" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0L9 4L0 8z" fill="{VIOLET}"/></marker>'
            f'<radialGradient id="g" cx="50%" cy="0%" r="80%"><stop offset="0" stop-color="{VIOLET}" stop-opacity=".2"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient></defs>\n'
            f'<style>.flow,.opt{{stroke:{VIOLET};stroke-width:2.5;fill:none}}.flow{{stroke-dasharray:10 6}}.opt{{stroke-dasharray:3 6;opacity:.8}}'
            '@media (prefers-reduced-motion:no-preference){.flow{animation:f 1.2s linear infinite}@keyframes f{to{stroke-dashoffset:-16}}}</style>\n'
            f'<rect width="{w}" height="{h}" rx="18" fill="{BG}"/><rect width="{w}" height="{h}" rx="18" fill="url(#g)"/>\n' + "\n".join(body) + "\n</svg>\n")


def tv_icon(x, y):   # the TV that does not watch: its eye is closed
    return (f'<g transform="translate({x} {y})" fill="none" stroke="{PALE}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">'
            '<rect width="96" height="66" rx="10"/><path d="M30 78h36M24 30q24 22 48 0M32 40l-5 7M48 44v8M64 40l5 7"/></g>')


def hero(f):
    tile = lambda x, y, n, a, b: (f'<rect x="{x}" y="{y}" width="384" height="112" rx="12" fill="{BOX}" stroke="{LINE}" stroke-width="1.5"/>'
                                  + text(x + 20, y + 70, n, 46, PALE, True, 700) + text(x + 190, y + 50, a, 21, weight=600) + text(x + 190, y + 80, b, 18, SOFT))
    return svg(820, 560, "SGA SecRemote", "Your phone, your computer, your TV, on the home network. The internet is outside. Then four numbers read from the code and its tests.",
        tv_icon(362, 36), text(410, 168, "SGA SecRemote", 46, weight=700, anchor="middle"),
        text(410, 204, "the TV remote that stays at home", 21, SOFT, True, anchor="middle"),
        *(f'<rect x="{x}" y="234" width="170" height="52" rx="26" fill="{INNER}" stroke="{LINE}" stroke-width="1.5"/>' + text(x + 85, 267, s, 20, weight=600, anchor="middle")
          for x, s in ((60, "phone"), (325, "computer"), (590, "TV"))),
        arrow("M234 260H319"), arrow("M499 260H584"),
        tile(20, 314, "0", "third-party", "packages"), tile(416, 314, "0", "packets to the", "internet in 10 min"),
        tile(20, 438, str(f["tvs"]), "virtual TVs try", "every release"), tile(416, 438, f'{f["tested"]}/{f["claims"]}', "claims tested,", "the rest say so"))


def blueprint(f):
    return svg(820, 1204, "Blueprint: the whole ecosystem", "At home: phones talk to a computer over HTTPS; the computer talks to an Android TV through adb, or to an LG TV through webos.py. Outside the home: GitHub, Telegram and the Android bulletins, reached only by optional helpers or by the maintainer, never by the remote.",
        text(28, 48, "Blueprint", 30, weight=700), text(792, 48, "level 0 · the ecosystem", 17, PALE, True, anchor="end"),
        f'<rect x="20" y="72" width="780" height="714" rx="16" fill="none" stroke="{VIOLET}" stroke-width="2"/>', text(40, 104, "YOUR HOME NETWORK", 17, PALE, True),
        box(40, 122, 236, 92, "Browser page", "any phone, no install"), box(292, 122, 236, 92, "Android app", "optional, thin shell"), box(544, 122, 236, 92, "iPhone app", "optional, thin shell"),
        arrow("M158 214V240H290V292"), arrow("M410 214V240H290V292"), arrow("M662 214V240H290V292"), text(306, 272, f'HTTPS, port {f["port"]}: secret address + paired phone', 16, PALE, True),
        box(40, 298, 500, 282, "The computer that stays on", "Windows, Mac, Linux or Raspberry Pi"),
        box(60, 372, 460, 76, "remote_fast.py", "the page, the door, the list of commands", fill=INNER, stroke=VIOLET),
        arrow("M171 448V482"), arrow("M409 448V482"),
        box(60, 488, 222, 76, "adb", "Google's debug tool", fill=INNER), box(298, 488, 222, 76, "webos.py", "LG's own TV service", fill=INNER),
        box(560, 298, 220, 282, "Pi helpers", "optional:", "watch, every 2 min", "bot, answers you", "update, with a code", "daily reminders", dash="4 5"),
        arrow("M171 564V646"), text(187, 620, "adb, port 5555", 16, PALE, True), arrow("M409 564V604H520V646"), text(536, 630, "TLS, paired on the TV", 16, PALE, True),
        box(40, 652, 362, 114, "Android TV or Google TV", "keys, apps, volume, typing, sound,", "and every privacy and security panel"),
        box(418, 652, 362, 114, "LG TV (webOS)", "keys, apps, volume, typing", "same page, its panels in progress"),
        f'<rect x="20" y="834" width="780" height="350" rx="16" fill="none" stroke="{LINE}" stroke-width="2" stroke-dasharray="8 6"/>', text(40, 868, "OUTSIDE THE HOME", 17, SOFT, True),
        text(40, 818, "The remote has no line that crosses this gap.", 18, weight=600),
        arrow("M780 440H790V894H784", dash=True), text(778, 818, "helpers only", 16, PALE, True, anchor="end"),
        box(40, 886, 236, 114, "Android bulletins", "read by the maintainer", "before a release"), box(292, 886, 236, 114, "GitHub", "the code, the releases,", "their SHA-256"), box(544, 886, 236, 114, "Telegram", "your own bot, only if", "you set it up"),
        text(40, 1040, "HOW A RELEASE IS MADE", 17, SOFT, True),
        *(box(x, 1056, 166, 108, t, a, b, fill=INNER) for x, t, a, b in ((40, "Change", "pull request,", "in the open"), (231, "Tests", "the code reads", "its own promises"), (422, f'{f["tvs"]} virtual TVs', "every switch", "pressed"), (614, "Release", "zip + SHA-256,", "same bytes again"))),
        arrow("M206 1110H226"), arrow("M397 1110H417"), arrow("M588 1110H609"))


def hld(f):
    layer = lambda y, h, t, *l, **k: box(20, y, 500, h, t, *l, **k)
    side = lambda y, h, t, *l, **k: box(556, y, 244, h, t, *l, **k)
    down = lambda y, s="": arrow(f"M60 {y}V{y + 40}", s, 80, y + 26)
    return svg(820, 1000, "High level design: inside remote_fast.py", "From top to bottom: the page on the phone, the encrypted door, the gate, two kinds of request, a question or a command, then adb for an Android TV or webos.py for an LG. On the side: what runs on a clock, what is on disk, what is only in memory.",
        text(28, 48, "High level design", 30, weight=700), text(792, 48, "level 1 · one file", 17, PALE, True, anchor="end"),
        layer(80, 92, "Page", f'one reply, {f["layouts"]} layouts, loads nothing from elsewhere'), down(172, "HTTPS"),
        layer(218, 92, "Door", "TLS 1.2 or newer, one thread per connection"), down(310, "GET or POST"),
        layer(356, 142, "Gate", "home address? locked out? right secret?", f'phone paired in the last {f["days"]} days?', "any no: the same silent 404", stroke=VIOLET), down(498, "allowed"),
        box(20, 544, 242, 142, "GET reads", "the page, states,", "volume, health.", "Changes nothing on TV"), box(278, 544, 242, 142, "POST acts", "a name picks a line", "of a fixed table.", "Unknown: 404"),
        arrow("M141 686V726"), arrow("M399 686V726"),
        box(20, 732, 242, 118, "Question", "asked, then answered", "by the TV itself"), box(278, 732, 242, 118, "Command", "one link kept open;", "a late tap is dropped"),
        '<path class="flow" d="M399 850V870H141"/>', arrow("M141 850V890"), arrow("M399 850V890"),
        box(20, 896, 242, 80, "adb", "Android TV, Google TV"), box(278, 896, 242, 80, "webos.py", "LG TV, over TLS"),
        side(80, 168, "On a clock", f'link and choices: {f["keep"]} s', "traffic watch: 15 s,", "Windows only", "lost TV: after 90 s"),
        side(272, 226, "On disk", "secrets, certificate", "paired phones, as hashes", "TV address", "your kept choices", "readable by you only*"),
        text(566, 520, "* secret files; not on Windows", 14, SOFT),
        side(544, 168, "In memory only", "counters", "security records", "pairing tickets", "gone at the next start"),
        side(732, 118, "Never", "what you watch,", "what you type"))


# The parts of README.md: each is a picture that is also a link.
ICON = {   # 48 by 48, lines only
    "pad": '<rect x="4" y="4" width="40" height="40" rx="10"/><path d="M24 14v20M14 24h20M20 17l4-4 4 4M20 31l4 4 4-4M17 20l-4 4 4 4M31 20l4 4-4 4"/>',
    "mic": '<rect x="17" y="4" width="14" height="24" rx="7"/><path d="M9 22c0 20 30 20 30 0M24 37v7M6 6l36 36"/>',
    "door": '<path d="M10 44V6h28v38M4 44h40M31 24v3"/>',
    "find": '<circle cx="20" cy="20" r="15"/><path d="M31 31l13 13M20 12v10M20 28v.5"/>'}


def step(n, title, line, link):
    return svg(820, 132, f"Step {n}: {title}", line,
        text(36, 88, str(n), 64, PALE, True, 700), text(112, 60, title, 32, weight=700), text(112, 98, line, 24, SOFT),
        text(790, 58, link, 22, PALE, True, anchor="end"))


def card(icon, title, *lines):
    return svg(404, 232, title, " ".join(lines),
        f'<g transform="translate(24 24)" fill="none" stroke="{PALE}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">{ICON[icon]}</g>',
        text(24, 114, title, 27, weight=700), *(text(24, 150 + 30 * i, s, 23, SOFT) for i, s in enumerate(lines)))


def tap():
    node = lambda x, title, line, stroke=LINE: (f'<rect x="{x}" y="92" width="216" height="112" rx="14" fill="{BOX}" stroke="{stroke}" stroke-width="1.5"/>'
                                                + text(x + 108, 142, title, 27, weight=700, anchor="middle") + text(x + 108, 178, line, 22, SOFT, anchor="middle"))
    return svg(820, 272, "How it works", "The phone sends a name, like Home. The computer looks it up in a fixed list and sends that one command to the TV.",
        text(28, 54, "One tap", 30, weight=700), text(792, 54, "all three zoom levels", 20, PALE, True, anchor="end"),
        node(28, "Home", "a name, sent"), node(302, "fixed list", "looked up", VIOLET), node(576, "one command", "to the TV"),
        arrow("M248 148H296"), arrow("M522 148H570"),
        text(28, 246, "Nothing the phone writes becomes a command.", 24, weight=600))


def limits():
    rows = (("Tried on two real TVs", "a Philips (Android 14) and an LG (webOS 3.4)"),
            ("On an LG, the remote only", "its privacy and security panels are work in progress"),
            ("The link to an Android TV is not encrypted", "keep the TV and the computer on your own network"),
            ("It cannot patch the TV", "it shows what is missing and closes what it can"))
    return svg(820, 424, "What it does not promise", " ".join(f"{a}: {b}." for a, b in rows),
        *(f'<rect x="20" y="{20 + 98 * i}" width="780" height="86" rx="12" fill="{BOX}" stroke="{LINE}" stroke-width="1.5"/>'
          + text(48, 74 + 98 * i, "!", 40, "#f5c451", True, 700) + text(92, 56 + 98 * i, a, 25, weight=600) + text(92, 88 + 98 * i, b, 22, SOFT)
          for i, (a, b) in enumerate(rows)))


# One colour each, in this order: checked for colour blindness between neighbours (the names are written out as well).
LANGUAGES = (("Python", "#8b5cf6"), ("JavaScript", "#199e70"), ("Swift", "#3987e5"), ("Java", "#c98500"), ("CSS", "#0ea5a4"), ("Shell and Batch", "#d95926"))


def git(*args):
    return subprocess.run(["git", "-C", D, *args], capture_output=True, text=True, check=True).stdout


def count():
    """What the repository's own history says today. Days only: no hours, no names."""
    days = {}
    for day in git("log", "--no-merges", "--format=%ad", "--date=short").split():
        days[day] = days.get(day, 0) + 1
    size = dict.fromkeys([name for name, _ in LANGUAGES], 0)
    kinds = {"py": "Python", "swift": "Swift", "java": "Java", "sh": "Shell and Batch", "cmd": "Shell and Batch"}
    for f in git("ls-files").split("\n"):
        if f.rpartition(".")[2] in kinds and os.path.exists(os.path.join(D, f)):
            size[kinds[f.rpartition(".")[2]]] += os.path.getsize(os.path.join(D, f))
    for part in ast.parse(read("remote_fast.py")).body:   # the page's own code lives in the Python file
        if isinstance(part, ast.Assign) and getattr(part.targets[0], "id", "") in ("JS", "STATS_JS", "CSS"):
            n = len(part.value.value.encode())
            size["CSS" if part.targets[0].id == "CSS" else "JavaScript"] += n
            size["Python"] -= n
    return {"day": max(datetime.date.today().isoformat(), max(days)), "commits": sum(days.values()), "days": dict(sorted(days.items())),
            "releases": sorted(d for d in git("for-each-ref", "refs/tags/v*", "--format=%(creatordate:short)").split() if d),
            "merged": len(re.findall(r"^Merge pull request #\d+", git("log", "--merges", "--format=%s"), re.M)), "bytes": size,
            "checks": sum(len(re.findall(r"^\s*assert ", read(f), re.M)) for f in ("test_remote_fast.py", "test_webos.py")),
            "flaws": sum(len(b) for b in json.loads(read("cve_data.json"))["bulletins"].values())}


def share(c):
    total = sum(c["bytes"].values())
    return [(name, colour, 100 * c["bytes"][name] / total) for name, colour in LANGUAGES]


def span(c):
    first, last = (datetime.date.fromisoformat(d) for d in (min(c["days"]), c["day"]))
    return first, last, (last - first).days + 1


def words(c):   # the same numbers in words, for README.md: who cannot see the picture reads these
    return ("In numbers, counted on %s: %d commits in %d days, %d releases, %d pull requests merged, %d checks in the tests, %s Android fixes followed, %d virtual TVs before each release. Languages: %s"
            % (c["day"], c["commits"], span(c)[2], len(c["releases"]), c["merged"], c["checks"], f'{c["flaws"]:,}', facts()["tvs"],
               ", ".join("%s %.0f%%" % (name, part) for name, _, part in share(c))))


def numbers(c):
    first, last, total = span(c)
    out = ['<g transform="translate(0 -60)">']   # the title is the heading of README.md
    tiles = ((c["commits"], "commits", f"in {total} days"), (len(c["releases"]), "releases", "all with a SHA-256"), (c["merged"], "pull requests", "merged, in the open"),
             (c["checks"], "checks", "at every change"), (f'{c["flaws"]:,}', "Android fixes", "followed, offline"),
             (facts()["tvs"], "virtual TVs", "before each release"))
    for i, (n, a, b) in enumerate(tiles):
        x, y = 20 + 396 * (i % 2), 80 + 116 * (i // 2)
        out.append(f'<rect x="{x}" y="{y}" width="384" height="104" rx="12" fill="{BOX}" stroke="{LINE}" stroke-width="1.5"/>'
                   + text(x + 20, y + 66, str(n), 44, PALE, True, 700) + text(x + 178, y + 47, a, 23, weight=600) + text(x + 178, y + 77, b, 20, SOFT))
    out.append(text(28, 474, "Languages", 25, weight=600) + text(792, 474, "counted " + c["day"], 20, PALE, True, anchor="end"))
    x, wide = 28.0, 764 - 2 * (len(LANGUAGES) - 1)
    out.append('<clipPath id="r"><rect x="28" y="494" width="764" height="24" rx="6"/></clipPath><g clip-path="url(#r)">')
    for name, colour, part in share(c):
        w = wide * part / 100
        out.append(f'<rect x="{x:.1f}" y="494" width="{w:.1f}" height="24" fill="{colour}"><title>{name} {part:.0f}%</title></rect>')
        x += w + 2
    out.append("</g>")
    for i, (name, colour, part) in enumerate(share(c)):
        x, y = 28 + 262 * (i % 3), 554 + 36 * (i // 3)
        out.append(f'<rect x="{x}" y="{y - 15}" width="16" height="16" rx="4" fill="{colour}"/>' + text(x + 26, y, f"{name} {part:.0f}%", 21, SOFT))
    out.append(text(28, 624, "JavaScript and CSS live inside the Python file: the page is one file too.", 20, SOFT))
    # one bar a day, on one baseline; a dot under it for each day with a release
    out.append(text(28, 686, "Commits, day by day", 25, weight=600))
    top, step_x = max(c["days"].values()), 764 / total
    for i in range(total):
        day, x = (first + datetime.timedelta(i)).isoformat(), 28 + step_x * i
        n = c["days"].get(day, 0)
        if n:
            h = max(4, 130 * n / top)
            out.append(f'<path d="M{x + 1:.1f} 850v{-(h - 3):.1f}q0 -3 3 -3h{step_x - 8:.1f}q3 0 3 3v{h - 3:.1f}z" fill="{VIOLET}"><title>{day}: {n}</title></path>')
            if n == top:
                out.append(text(round(x - 8), 736, f"{n} on {day[8:]}/{day[5:7]}", 20, anchor="end"))
        if day in c["releases"]:
            out.append(f'<circle cx="{x + step_x / 2 - 1:.1f}" cy="864" r="4" fill="{INK}"/>')
    out.append(f'<path d="M28 850.5H792" stroke="{LINE}"/>' + text(28, 898, first.isoformat(), 19, SOFT, True) + text(792, 898, last.isoformat(), 19, SOFT, True, anchor="end")
               + f'<circle cx="322" cy="892" r="4" fill="{INK}"/>' + text(334, 898, "a day with a release", 19, SOFT))
    return svg(820, 864, "In numbers", words(c), *out, "</g>")


# The kinds of TV nobody has tried yet (CONTRIBUTING.md has the whole table), and how long the tests of a pull request took on
# GitHub on the day written on the picture. By hand: change them when a TV is tried, or when the times are measured again.
WANTED = ("Sony", "TCL", "Xiaomi", "Hisense", "Shield", "Chromecast", "a newer LG", "Android 15")
MEASURED = ("2026-12-27", ("21 s", "every check,", "and the guides too"), ("81 s", "8,400 combinations,", "60 sizes of screen"), ("5 min", "every switch,", "on 6 virtual TVs"))


def contributing():
    day, *times = MEASURED
    third = [20, 284, 548]
    out = [tv_icon(56, 52), text(190, 84, "Tried on two real TVs.", 34, weight=700), text(190, 126, "The third one could be yours.", 30, PALE, weight=600),
           text(28, 200, "Missing from the tests", 25, weight=600)]
    for i, name in enumerate(WANTED):
        x, y = 20 + 198 * (i % 4), 218 + 72 * (i // 4)
        out.append(f'<rect x="{x}" y="{y}" width="186" height="60" rx="30" fill="{INNER}" stroke="{VIOLET}" stroke-width="2" stroke-dasharray="7 6"/>' + text(x + 93, y + 38, name, 23, weight=600, anchor="middle"))
    out.append(text(28, 408, "Three ways to help", 25, weight=600))
    for x, (n, a, b, c) in zip(third, (("1", "Look", "one small file,", "nothing changes"), ("2", "Read", "the TV's answers,", "nothing changes"), ("3", "Press", "one key at a time,", "each with its undo"))):
        out.append(f'<rect x="{x}" y="426" width="252" height="138" rx="12" fill="{BOX}" stroke="{LINE}" stroke-width="1.5"/>'
                   + text(x + 20, 480, n, 44, PALE, True, 700) + text(x + 62, 478, a, 28, weight=700) + text(x + 20, 518, b, 22, SOFT) + text(x + 20, 546, c, 22, SOFT))
    out.append(text(410, 612, "The guide is written for an AI too: it explains, you decide.", 25, weight=600, anchor="middle"))
    out.append(text(28, 670, "What your code meets", 25, weight=600) + text(792, 670, "measured " + day, 20, PALE, True, anchor="end"))
    for x, (n, a, b) in zip(third, times):
        out.append(f'<rect x="{x}" y="688" width="252" height="138" rx="12" fill="{BOX}" stroke="{LINE}" stroke-width="1.5"/>'
                   + text(x + 20, 744, n, 44, PALE, True, 700) + text(x + 20, 780, a, 22, SOFT) + text(x + 20, 808, b, 22, SOFT))
    return svg(820, 846, "Contributing", "Tried on two real TVs; missing: " + ", ".join(WANTED) + ". Three ways to help: look, read, press one key at a time. The tests of a pull request: "
               + "; ".join(" ".join(t) for t in times) + ".", *out)


# The help desk on Telegram, counted on the day written on the picture by following every button from /start. Its code is not
# in this repository, so the numbers are typed: a test there counts them again ("every fix is at most four taps away").
HELP = ("2026-12-28", (61, "problems", "and 9 false alarms"), (4, "taps at most", "from start to fix"), (41, "messages", "it reads, line by line"),
        (17, "steps", "in three guides"), (443, "screens", "in English or Italian"), (0, "messages kept", "and it is not an AI"))


def help_words():   # the picture in words, for README.md
    return ("Stuck? Paste what you see. The help desk on Telegram says what to do next. Counted on " + HELP[0] + ": "
            + ", ".join(f"{n} {a} {b}" for n, a, b in HELP[1:]) + ". If that is not enough, a person answers in the same chat")


def help_desk():
    out = [f'<g transform="translate(56 48)" fill="none" stroke="{PALE}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round">'
           '<path d="M10 0h76q10 0 10 10v44q0 10 -10 10H46L26 82V64H10Q0 64 0 54V10Q0 0 10 0zM26 24h44M26 40h28"/></g>',
           text(190, 84, "Stuck? Paste what you see.", 34, weight=700), text(190, 126, "The bot says what to do next.", 30, PALE, weight=600),
           f'<rect x="272" y="168" width="520" height="62" rx="18" fill="{INNER}" stroke="{VIOLET}" stroke-width="2"/>', text(532, 207, "NOT CONNECTED: no LG TV found", 24, mono=True, anchor="middle"),
           f'<rect x="28" y="248" width="620" height="180" rx="18" fill="{BOX}" stroke="{LINE}" stroke-width="1.5"/>',
           text(52, 286, "The computer sees the network, but not the TV.", 24, weight=600)]
    out += [text(52, 324 + 34 * i, s, 23, SOFT) for i, s in enumerate(("1. LG Connect Apps says On", "2. The TV is on this same network", "3. The TV is on, not in standby"))]
    out += [f'<rect x="28" y="440" width="620" height="54" rx="14" fill="{INNER}" stroke="{LINE}" stroke-width="1.5"/>', text(338, 475, "Try the step again", 23, PALE, weight=600, anchor="middle"),
            text(28, 552, "What it knows", 25, weight=600), text(792, 552, "counted " + HELP[0], 20, PALE, True, anchor="end")]
    for i, (n, a, b) in enumerate(HELP[1:]):
        x, y = 20 + 396 * (i % 2), 572 + 116 * (i // 2)
        out.append(f'<rect x="{x}" y="{y}" width="384" height="104" rx="12" fill="{BOX}" stroke="{LINE}" stroke-width="1.5"/>'
                   + text(x + 20, y + 66, str(n), 44, PALE, True, 700) + text(x + 142, y + 47, a, 23, weight=600) + text(x + 142, y + 77, b, 20, SOFT))
    out.append(text(410, 962, "Not enough? A person answers, in the same chat.", 25, weight=600, anchor="middle"))
    return svg(820, 990, "The help desk", help_words() + ".", *out)


def pictures():
    f, c = facts(), json.loads(read("docs", "design", "counted.json"))
    return {"step-1": step(1, "Check your TV", "Android TV, Google TV, LG: yes. Samsung, Roku: no.", "the list"),
            "step-2": step(2, "Install", "One download. On Windows, one double click.", "download"),
            "step-3": step(3, "Pair", "Point the phone's camera at the QR code.", "the guide"),
            "card-remote": card("pad", "A remote for your hand", f'{f["layouts"]} layouts, a touchpad, a', "keyboard, a volume bar", "with a night limit"),
            "card-privacy": card("mic", "Privacy switches", "block the microphone and", "the camera, see which", "apps may use them"),
            "card-doors": card("door", "Doors you can close", "Bluetooth, Cast and the", "services of the TV you", "never use"),
            "card-flaws": card("find", "The flaws it knows", "which Android fixes your", "TV lacks, and which ways", "in are open right now"),
            "tap": tap(), "limits": limits(), "contributing": contributing(), "help": help_desk(), "numbers": numbers(c),
            "hero": hero(f), "blueprint": blueprint(f), "high-level": hld(f)}


if __name__ == "__main__":
    os.makedirs(os.path.join(D, "docs", "design"), exist_ok=True)
    if "--count" in sys.argv:
        with open(os.path.join(D, "docs", "design", "counted.json"), "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(count(), indent=1) + "\n")
    for name, picture in pictures().items():
        with open(os.path.join(D, "docs", "design", name + ".svg"), "w", encoding="utf-8", newline="\n") as f:
            f.write(picture)
    readme = re.sub(r'alt="In numbers, [^"]*"', 'alt="%s"' % words(json.loads(read("docs", "design", "counted.json"))), read("README.md"))
    readme = re.sub(r'alt="Stuck\? [^"]*"', 'alt="%s"' % help_words(), readme)
    with open(os.path.join(D, "README.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(readme)
    print(facts())
