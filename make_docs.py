# SPDX-License-Identifier: AGPL-3.0-or-later
"""Draw the pictures of README.md and docs/architecture.md: docs/design/*.svg, in the colours of sgalliani.com.

  python3 make_docs.py           writes them
The numbers on them are read from the code and from docs/proof.md, never typed here: test_remote_fast.py draws them
again and fails when a saved picture no longer matches. Not in the download. Standard library only."""
import ast, glob, os, re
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
        box(418, 652, 362, 114, "LG TV (webOS)", "keys, apps, volume, typing", "the panels read Android: not here"),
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


def pictures():
    f = facts()
    return {"hero": hero(f), "blueprint": blueprint(f), "high-level": hld(f)}


if __name__ == "__main__":
    os.makedirs(os.path.join(D, "docs", "design"), exist_ok=True)
    for name, picture in pictures().items():
        with open(os.path.join(D, "docs", "design", name + ".svg"), "w", encoding="utf-8", newline="\n") as f:
            f.write(picture)
    print(facts())
