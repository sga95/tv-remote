# SGA SecRemote

<p align="center"><img src="docs/design/hero.svg" width="820" alt="SGA SecRemote, the TV remote that stays at home. Phone, computer, TV. No third-party packages, no packets to the internet in a ten-minute capture, six virtual TVs try every release, 35 of 51 claims tested and the rest say so"></p>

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

<p align="center"><a href="docs/code.md"><img src="docs/design/numbers.svg" width="820" alt="In numbers, counted on 2026-12-25: 215 commits in 45 days, 35 releases, 79 pull requests merged, 593 checks in the tests, 977 Android fixes followed, 215 of 215 commits written with an AI. Languages: Python 73%, JavaScript 9%, Swift 7%, Java 6%, CSS 3%, Shell and Batch 3%"></a></p>

## License

[GNU AGPL v3.0 or later](LICENSE). Found a security problem? [SECURITY.md](SECURITY.md). What changed: [CHANGELOG.md](CHANGELOG.md).
