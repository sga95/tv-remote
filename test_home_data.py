# SPDX-License-Identifier: AGPL-3.0-or-later
"""home_data.py, tried on made-up cases: what must stop, what must pass, and that the log on GitHub never repeats what was found.

    python test_home_data.py

Every hour here is invented and written with "§" for ":" (## for the name, ~ for a space, ¦ for nothing), or this file would stop itself."""
import json, os, shutil, subprocess, sys, tempfile, zipfile

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
sys.dont_write_bytecode = True
import home_data

fix = lambda s: s.replace("§", ":").replace("##", "pi" + "7").replace("~", " ").replace("¦", "")
STOP = ["2026-01-02 03§04 the app was turned on", "01-02 03§04§05.678 E/Example", '["01-02 03§04§05.678 Enabled"]', "2026-01-02T03§04Z", "(03§04)", "_## · 02/01, 03§04_",
        "2026-01-02~0304", "20260102~030405", "it was on by~three", "after~midnight", "at~three twenty", "restart window: 3~to~9", "it turned on 0~3.17".replace("0~3", "03"), "17~3~*~*~*", "T03~1700Z".replace("~", ""), "17670~00000".replace("~", ""), "03\uff1a04", "sono~le~tre", "mezzanotte~e dieci", "casa~pi".replace("~", "-"), "3~January,~2.17", "2.17~of~3~January", "restart 02~h17".replace("~", ""), "02~-17-44 restart".replace("~", ""), "03~h10 di notte".replace("~h", "h"),
        "at~4~am", "at~4.30~pm", "at~4.30 it was on again", "four~a.m.", "just before~four~a.m.",
        "half~past~three", "quarter~to~four", "ten~past~two", "four~o'clock", "it wakes at~three", "at~three~every~morning", "at~three.", "at~9 it starts again", "shortly~after~3, on again", "since~three it is on",
        "3~in~the~morning", "shortly after~3~in~the~morning", "two~thirty~in~the~morning", "3–9~in~the~morning", "at~four~in~the~morning", "every night~at~four",
        "it restarts between~three~and~nine~in~the~morning", "between~3~and~9", "from~3~to~9~at~night", "The TV restarts every night, somewhere between~three~and~nine", "every night, between~03§10 and 09§00",
        "si riavvia alle~tre", "ogni notte alle~tre", "alle~tre e venti", "intorno alle~tre", "poco dopo~le~tre la TV si riaccende", "dalle~tre~fino~alle~nove", "dalle~tre~alle~nove", "tra~mezzanotte~e~le tre",
        "le~3~di~notte", "le~due~di~notte", "alle~quattro~di~notte", "alle~quattro~e~mezza", "verso~le~quattro", "si riavvia tra~le~3 e le 9", "si riavvia tra~le~tre~e~le~nove", "alle~03§04", "dalle~3.10", "a~mezzanotte",
        "ssh me@##", "`##`", "_## is silent_", fix("## is silent").upper(), "raspberry##", "r##", "ras##", "raspberry~5".replace("~", ""), "my-" + "raspberry", "pi-hall." + "local",
        '<text x="1">03§04</text>', '<text>0<tspan>3§0</tspan>4</text>', "<text>every night~at~four</text>", "<svg><text>03</text>\n  <text>§04</text></svg>",
        "restart at~0¦217", "0¦217~hours", "02&#5¦8;17", "02&col¦on;17", "twenty~to~four", "two¦-thirty", "in the small~hours, about~three", "half~three", "ten~thirty~pm", "3¦ish", "quarter~of~four", "at~about~four", "somewhere~after~two",
        "[03/Jan/2027¦:03§17§44 +0100]", "2027/01/03~03¦.17¦.44", "2027-01-03~03¦h17¦m44s", '"hour"¦: 3, "minute": 17', "17670¦00000.123", "datetime(2027,¦ 1, 3, 3, 17)", "setHours(¦3, 17)",
        "my-##", "hall-##.lan", "rp¦i-hall", "host¦: pi 5", "root@my##§~#",
        "alle~quattro~meno~un quarto", "il riavvio~delle~tre", "riavvio~delle~3", "alle~ventidue", "ore~tre e dieci", "sono~le~3 e mezza", "le~3~passate", "erano~le~3", "all’¦una di~notte",
        "restart~after~3, then nothing", "by~3~it was off", "it is off from~three~on", "the 3~o’clock~restart", "the three~o~clock restart"]
PASS = ["12 nights out of 23", "after 71 minutes", "5 min 49 s", "from 20 to 30, or down to 7", "Each key has two scores, from 1 to 5.", "Between five and six minutes for the whole run", "Android 13, 14 and 16",
        "aa:bb:12:34:56:78", "192.0.2.20:5555", "[2001:db8::12:34]", "buf[12:]", "Raspberry Pi 5", "pi-all-in-one.md", "raspberry-pi.svg", "raspi-config", "pip3", "api3", "the Pi", "version 3.5.2", "release 1.20",
        "it takes 4.30 s", "ten percent", "le tre schede", "alle tre schede", "le nove immagini", "tra le 3 PR", "dopo le due unioni", "at three points of the page", "at 5 V", "at two taps from the start", "docs/agents/pi-guided.md",
        "opacity:.12", "2026-01-02", "on December 12, in the morning", "sha256 0304aa", "a second or two", "one of the two.",
        "month: 'long', hour: '2-digit'", "from five to ten pages", "one of the three", "una delle tre schede", "rpi-imager", "me@example.com", "restart after three tries", "the fifteen files", "half the files", "sono tre schede", "a run of 3 h and 17 min"]
for line in STOP:
    assert home_data.hits(fix(line)), "must stop: " + fix(line)
for line in PASS:
    assert not home_data.hits(fix(line)), "must pass: %s %s" % (fix(line), home_data.hits(fix(line)))

# A repository of its own, with the program inside, used as a person would.
tmp = tempfile.mkdtemp(prefix="home-data-")
try:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT")}
    env.pop("GITHUB_ACTIONS", None)
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com", PYTHONDONTWRITEBYTECODE="1")
    repo = os.path.join(tmp, "repo")
    os.makedirs(repo)
    path = lambda *p: os.path.join(repo, *p)
    git = lambda *a: subprocess.run(["git", "-C", repo, *a], env=env, capture_output=True, check=True).stdout.decode()

    def write(name, data):
        os.makedirs(os.path.dirname(path(name)), exist_ok=True)
        with open(path(name), "wb") as f:
            f.write(data if isinstance(data, bytes) else fix(data).encode())
        git("add", "-f", "--all")

    def run(*a, online=False):
        got = subprocess.run([sys.executable, path("home_data.py"), *a], env=dict(env, **({"GITHUB_ACTIONS": "true"} if online else {})), capture_output=True)
        return got.returncode, (got.stdout + got.stderr).decode()

    git("init", "-q")
    shutil.copy(os.path.join(here, "home_data.py"), path("home_data.py"))
    write("home_data_ok.txt", "# nothing yet\n")
    assert run() == (0, "nothing about a home\n".replace("\n", os.linesep)), run()

    # A document, a test, a drawing, a picture: each stops, says where, and gives the line that would accept it.
    for name, data in (("docs/night.md", "On 2026-01-02 at 03§04 the TV\n"), ("test_x.py", 'log = "01-02 03§04§05.678 Enabled"\n'), ("docs/clock.svg", "<svg><text>0<tspan>3§0</tspan>4</text></svg>\n"),
                       ("docs/screen.png", b"\x89PNG\r\n\x1a\n\0\0"), ("docs/inside.svg", '<svg><image href="data:image/png;base64,' + "QUJD" * 60 + '"/></svg>'), ("docs/words.md", "it restarts between~three~and~nine in~the~morning\n"), (fix("docs/##.md"), "nothing\n")):
        write(name, data)
        code, said = run()
        assert code == 1 and name in said and "STOP" in said, (name, said)
        code, said = run(online=True)
        assert code == 1 and name in said and fix("03§04") not in said and "three" not in said and "hour |" not in said, "the log on GitHub is public: " + said
        lines = [x for x in run()[1].splitlines() if x.startswith(("hour | ", "seen | "))]
        if lines:   # accepted by hand: passes, but only that many times, and only those bytes
            write("home_data_ok.txt", "\n".join(lines) + "\n")
            assert run()[0] == 0, run()
            with open(path(name), "rb") as f:
                write(name, f.read() * 2)
            assert run()[0] == 1, name + ": once more, or changed, is not accepted"
            os.remove(path(name))
            git("add", "--all")
            assert "Take it away" in run()[1], "a permission nobody uses is refused"
            write("home_data_ok.txt", "")
        else:
            os.remove(path(name))
            git("add", "--all")
    write("home_data_ok.txt", "hour | anything\n")
    assert "line 1" in run()[1], "a line that is not understood stops everything"
    write("home_data_ok.txt", "")

    git("commit", "-q", "-m", "empty list")
    write("home_data_ok.txt", "hour | docs/a.md | made up | 1\n")
    assert run("--new", "HEAD")[1].splitlines() == ["1 new lines in home_data_ok.txt since HEAD", "- `hour | docs/a.md | made up | 1`"], run("--new", "HEAD")
    write("home_data_ok.txt", "")

    # The download: the same rules on what is inside, the top folder does not count.
    pack = os.path.join(tmp, "x.zip")
    for text, want in (("12 nights\n", 0), ("at 03§04\n", 1)):
        with zipfile.ZipFile(pack, "w") as z:
            z.writestr("tv-remote-1/docs/a.md", fix(text))
        assert run("--zip", pack)[0] == want, text

    # What is about to be pushed: the message, and an hour added in one commit and taken away in the next.
    git("commit", "-q", "--allow-empty", "-m", "start")
    base = git("rev-parse", "HEAD").strip()
    git("update-ref", "refs/remotes/origin/main", base)
    assert run("--push")[0] == 0, run("--push")
    git("commit", "-q", "--allow-empty", "-m", fix("on again at 03§04"))
    assert "commit messages" in run("--push")[1]
    git("reset", "-q", "--hard", base)
    write("docs/a.md", "at 03§04\n")
    git("commit", "-q", "-m", "one")
    write("docs/a.md", "at night\n")
    git("commit", "-q", "-m", "two")
    assert run()[0] == 0 and "in the commit" in run("--push")[1], "the first commit would stay public"

    # A pull request: title, text, branch and commit messages.
    event = os.path.join(tmp, "event.json")
    def pull(title="Fix", body="Nothing", ref="fix"):
        with open(event, "w", encoding="utf-8") as f:
            json.dump({"pull_request": {"title": fix(title), "body": body and fix(body), "base": {"sha": base}, "head": {"sha": git("rev-parse", "HEAD").strip(), "ref": fix(ref)}}}, f)
        return run("--event", event, online=True)
    assert pull()[0] == 0 and pull(body=None)[0] == 0
    for case, where in (({"title": "Alert at 03§04"}, "title"), ({"body": "Example\n_## · on_"}, "description, line 2"), ({"ref": "##-log"}, "branch")):
        code, said = pull(**case)
        assert code == 1 and where in said and fix("03§04") not in said and fix("##") not in said, said
    git("commit", "-q", "--allow-empty", "-m", fix("on again at 03§04"))
    assert pull()[0] == 1, "a commit message"
    note = os.path.join(tmp, "notes.md")
    with open(note, "w", encoding="utf-8") as f:
        f.write(fix("What is new: at 03§04"))
    assert run("--text", note)[0] == 1

    # The hook: git push itself stops, and an hour never leaves the computer.
    away = os.path.join(tmp, "away.git")
    subprocess.run(["git", "init", "-q", "--bare", away], env=env, check=True)
    git("remote", "add", "origin", away)
    assert run("--hook")[0] == 0
    push = lambda: subprocess.run(["git", "-C", repo, "push", "origin", "HEAD:refs/heads/x"], env=env, capture_output=True)
    refused = push()
    assert refused.returncode and b"STOP" in refused.stdout + refused.stderr, refused
    git("reset", "-q", "--hard", base)
    assert push().returncode == 0, push()
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("home data: %d cases that must stop, %d that must pass, and the download, the push, the pull request" % (len(STOP), len(PASS)))
