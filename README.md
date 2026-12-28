# SGA SecRemote

<p align="center"><img src="docs/design/hero.svg" width="820" alt="SGA SecRemote, the TV remote that stays at home. Phone, computer, TV. No third-party packages, no packets to the internet in a ten-minute capture, six virtual TVs try every release, 38 of 54 claims tested and the rest say so"></p>

<p align="center"><b><a href="docs/install.md">Install</a></b> &nbsp;·&nbsp; <a href="docs/features.md">Features</a> &nbsp;·&nbsp; <a href="docs/architecture.md">Architecture</a> &nbsp;·&nbsp; <a href="docs/security.md">Security</a> &nbsp;·&nbsp; <a href="docs/proof.md">Proof</a> &nbsp;·&nbsp; <a href="docs/README.md">All docs</a></p>

Your phone becomes the remote of your Android TV, Google TV or LG. One Python file on a computer at home, no cloud, no account.

<p align="center"><img src="docs/parts/remote-whole.png" alt="The remote on a phone in the Smart layout: six app buttons, sound presets, keys with a word under each icon and a touchpad" width="280"></p>

## Start

<p align="center">
<a href="docs/compatibility.md"><img src="docs/design/step-1.svg" width="820" alt="1. Check your TV: Android TV, Google TV and LG (webOS), yes. Samsung and Roku, no. Open the list"></a>
<a href="https://github.com/sga95/tv-remote/releases/latest"><img src="docs/design/step-2.svg" width="820" alt="2. Install: one download; on Windows, one double click. Open the latest release"></a>
<a href="docs/install.md"><img src="docs/design/step-3.svg" width="820" alt="3. Pair: point the phone's camera at the QR code. Open the guide"></a>
</p>

An LG has its own way to start: [LG TV](docs/lg-webos.md).

## Stuck?

<p align="center"><a href="https://t.me/sga_secremote_help_bot"><img src="docs/design/help.svg" width="820" alt="Stuck? Paste what you see. The help desk on Telegram says what to do next. Counted on 2026-12-28: 61 problems and 9 false alarms, 4 taps at most from start to fix, 41 messages it reads, line by line, 17 steps in three guides, 443 screens in English or Italian, 0 messages kept and it is not an AI. If that is not enough, a person answers in the same chat"></a></p>

**[Open the help desk on Telegram](https://t.me/sga_secremote_help_bot)**. It is optional: the remote itself never talks to it. [What it sees](docs/troubleshooting.md#ask-for-help).

## What you get

<p align="center">
<a href="docs/features.md"><img src="docs/design/card-remote.svg" width="49%" alt="A remote for your hand: five layouts, a touchpad, a keyboard, a volume bar with a night limit"></a>
<a href="docs/panels.md#the-privacy-panel"><img src="docs/design/card-privacy.svg" width="49%" alt="Privacy switches: block the microphone and the camera, see which apps may use them"></a>
<a href="docs/panels.md#the-security-panel"><img src="docs/design/card-doors.svg" width="49%" alt="Doors you can close: Bluetooth, Cast and the services of the TV you never use"></a>
<a href="docs/panels.md#optimize-tv-and-known-flaws"><img src="docs/design/card-flaws.svg" width="49%" alt="The flaws it knows: which Android fixes your TV lacks, and which ways in are open right now"></a>
</p>

## How it works

<p align="center"><a href="docs/architecture.md"><img src="docs/design/tap.svg" width="820" alt="One tap: the phone sends a name, like Home; the computer looks it up in a fixed list; one command goes to the TV. Nothing the phone writes becomes a command. Open the whole system in three zoom levels"></a></p>

## What it does not promise

<p align="center"><a href="docs/proof.md"><img src="docs/design/limits.svg" width="820" alt="Tried on two real TVs, a Philips with Android 14 and an LG with webOS 3.4, and on six virtual Android TVs. On an LG you get the remote only: its privacy and security panels are work in progress. The link to an Android TV is not encrypted: keep the TV and the computer on your own network. It cannot patch the TV: it shows what is missing and closes what it can. Open every claim with its test"></a></p>

## In numbers

<p align="center"><a href="docs/code.md"><img src="docs/design/numbers.svg" width="820" alt="In numbers, counted on 2026-12-28: 239 commits in 48 days, 40 releases, 90 pull requests merged, 639 checks in the tests, 975 Android fixes followed, 6 virtual TVs before each release. Languages: Python 76%, JavaScript 8%, Swift 6%, Java 5%, CSS 3%, Shell and Batch 3%"></a></p>

## Contributing

<p align="center"><a href="CONTRIBUTING.md"><img src="docs/design/contributing.svg" width="820" alt="Tried on two real TVs. The third one could be yours. Missing from the tests: Sony, TCL, Xiaomi, Hisense, Nvidia Shield, Chromecast, a newer LG, Android 15. Three ways to help: 1 look, one small file, nothing changes; 2 read the TV's answers, nothing changes; 3 press, one key at a time, each with its undo. The guide is written for an AI too: it explains, you decide. What your code meets, measured on 2026-12-27: every check in 21 seconds, 8,400 combinations and 60 sizes of screen in 81 seconds, every switch on 6 virtual TVs in 5 minutes"></a></p>

**[Test your TV](docs/agents/test-your-tv.md)**, also with an AI next to you. **[Write code](CONTRIBUTING.md#if-you-write-code)**: no package to install, no account.

## License

[GNU AGPL v3.0 or later](LICENSE). Found a security problem? [SECURITY.md](SECURITY.md). What changed: [CHANGELOG.md](CHANGELOG.md).
