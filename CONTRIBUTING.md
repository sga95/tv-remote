# Contributing

SGA SecRemote is free, has no account and no ads, and talks to nobody outside your home. It was tried on two real TVs. **What it needs most is a third one: yours.**

## Is your TV missing?

| TV | Tried so far | What helps |
| --- | --- | --- |
| Philips, Android 14 | one real TV, used every day | another Philips, another Android version |
| LG, webOS 3.4 (2016) | one real TV, by hand | **any other LG**, above all a newer one |
| Sony, TCL, Xiaomi, Hisense with Google TV, Nvidia Shield, Chromecast with Google TV | nobody | **the most wanted**: it should work, nobody has seen it |
| Android TV or Google TV 12, 13, 14, 16 | on Google's emulator, every switch | a real one: an emulator has no maker's parts |
| Android TV 9, 10, 11, 15 | nobody | what works and what is missing |
| Fire TV, Samsung (Tizen), Roku, Hisense VIDAA | nobody: not supported | only the look from outside ([path C](docs/agents/test-your-tv.md#path-c-a-new-system)): it is how a new kind of TV begins |

## Three ways to help

| | What you do | On the TV |
| --- | --- | --- |
| **Look** | run `precheck.py` and send what it prints | nothing is changed |
| **Read** | save the TV's answers in a file, read it, send it | nothing is changed |
| **Press** | one button at a time, and say what the TV did | each one can be undone |

**You do not have to know how.** [Test your TV](docs/agents/test-your-tv.md) is written to be given to an AI assistant: it explains, you decide and look at the TV. It never presses a button you have not said yes to, and on a TV nobody has tried it starts by only looking.

Then [open an issue](https://github.com/sga95/tv-remote/issues/new) with the report. Stuck before you get there: [the help desk on Telegram](https://t.me/sga_secremote_help_bot). No TV to try? Ideas, a guide that was not clear, a translation: an issue too.

**Never send**: the two secret links or a photo of the QR code, `token.txt`, `admin.txt`, `device.txt`, `key.pem`, the TV's address, its serial number, your account names.

## If you write code

- Python's own library and nothing else: no package, no account, no address outside the home ([Dogana](docs/outside-code.md) says why).
- One change per pull request, with a line in `CHANGELOG.md` and the page of the docs it touches.
- Nothing about a home, yours or the maintainer's: no hour of what happened there, no name of a computer. Examples are made up. `home_data.py` checks it.
- A switch that nobody has seen work on a real TV or on an emulator stays off, marked "Work in progress".

What your change meets, on GitHub, in the time of a coffee (measured on 2026-12-27):

| Test | What it does | Time |
| --- | --- | ---: |
| `test_remote_fast.py`, `test_webos.py` | the code, the guides and the workflows say the same thing | 21 s |
| `home_data.py`, `test_home_data.py` | no hour of a home, no name of a computer there, no picture that nobody has opened; also in the text of the pull request | 12 s |
| `test_first_start.py` | the download opened and started for an LG by somebody who has only Python, on Linux and on a real Windows, with a stand-in TV and phone | 7 s, 22 s on Windows |
| [`test_combos.py`](docs/combinations.md) | more than 8,400 combinations of keys, gestures and text; 60 sizes of screen | 81 s |
| [`virtual_tv.py`](docs/virtual-tvs.md) | every switch pressed on six Android TVs, their answers compared with the saved ones | 5 min 23 s |

They run side by side, so the longest one is the wait. On your computer, before you push (the first line once: from then on `git push` looks by itself, because what is pushed is public at once):

```
python home_data.py --hook
python test_remote_fast.py
python test_webos.py
python test_combos.py
python virtual_tv.py replay
```

Your work stays under the project's licence, [AGPL v3 or later](LICENSE). Found a security problem? Not in an issue: [SECURITY.md](SECURITY.md).
