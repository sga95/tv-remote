# SGA SecRemote

<p align="center"><img src="docs/design/hero.svg" width="820" alt="SGA SecRemote, the TV remote that stays at home. Phone, computer, TV. No third-party packages, no packets to the internet in a ten-minute capture, six virtual TVs try every release, 35 of 51 claims tested and the rest say so"></p>

<p align="center"><b><a href="docs/install.md">Install</a></b> &nbsp;·&nbsp; <a href="docs/features.md">Features</a> &nbsp;·&nbsp; <a href="docs/architecture.md">Architecture</a> &nbsp;·&nbsp; <a href="docs/security.md">Security</a> &nbsp;·&nbsp; <a href="docs/proof.md">Proof</a> &nbsp;·&nbsp; <a href="docs/README.md">All docs</a></p>

Your phone becomes the remote of your Android TV, Google TV or LG. One Python file on a computer at home, no cloud, no account.

<p align="center"><img src="docs/parts/remote-whole.png" alt="The remote on a phone in the Smart layout: six app buttons, sound presets, keys with a word under each icon and a touchpad" width="280"></p>

## Start

1. **Check.** Is your TV [on the list](docs/compatibility.md)? Android TV and Google TV, yes. LG (webOS), yes, from the next release. Samsung and Roku, no.
2. **Install.** Download [the latest release](https://github.com/sga95/tv-remote/releases/latest) and follow [the guide](docs/install.md). On Windows it is one double click, on the other computers a few steps.
3. **Pair.** Point the phone's camera at the QR code.

## What you get

| | |
| --- | --- |
| **[A remote for your hand](docs/features.md)** | Five layouts, a touchpad, a keyboard, a volume bar with a night limit. |
| **[Privacy switches](docs/panels.md#the-privacy-panel)** | Block the TV's microphone and camera, see which apps may use them. |
| **[Doors you can close](docs/panels.md#the-security-panel)** | Bluetooth, Cast, unused services. If the TV turns Bluetooth or a service back on, the remote turns it off again. |
| **[The flaws it knows](docs/panels.md#optimize-tv-and-known-flaws)** | Which Android fixes your TV lacks, and which ways in are open right now. |

## How it works

The phone sends a name, like `Home`. The computer looks it up in a fixed list and sends that one command to the TV. Nothing the phone writes becomes a command. [The whole system in three zoom levels](docs/architecture.md).

## What it does not promise

- Tried on **two real TVs**, a Philips with Android 14 and an LG of 2016 with webOS 3.4, and on six virtual Android TVs. Others should work, not tested.
- On an LG you get the remote, **not the privacy and security panels**: those read Android.
- The link from the computer to an Android TV **is not encrypted**. Keep both on your own network.
- It cannot patch the TV. It shows what is missing and closes what it can.

Each promise, with its test or the words "not tested": [Checked claims](docs/proof.md).

## License

[GNU AGPL v3.0 or later](LICENSE). Found a security problem? [SECURITY.md](SECURITY.md). What changed: [CHANGELOG.md](CHANGELOG.md).
