<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / Architecture</sub>

# Architecture

One system, three zoom levels. Stop at the one you need.

| Level | Question it answers | For |
| --- | --- | --- |
| [0. Blueprint](#level-0-blueprint) | What exists, and what crosses the door of the house? | everyone, one minute |
| [1. High level design](#level-1-high-level-design) | What are the parts of the program, and who may talk to whom? | who wants to trust it |
| [2. Low level design](#level-2-low-level-design) | What happens, in order, with which limits? | who wants to change it |

## Level 0: blueprint

<p align="center"><img src="design/blueprint.svg" width="720" alt="Blueprint. At home: the browser page or an optional phone app talks to a computer that stays on, over HTTPS; remote_fast.py on that computer hands fixed commands to adb, which talks to an Android TV, or to webos.py, which talks to an LG TV. On a Raspberry Pi optional helpers watch, answer you, update and remind. Outside the home: the Android bulletins, GitHub and Telegram, reached only by the optional helpers or by the maintainer. A release goes from change to tests, to virtual TVs, to a zip with its SHA-256"></p>

Three things to read in it:

- **The remote never leaves the house.** Its code can start only adb, a look at the home network and, on Windows, two system tools. What proves it, and what does not: [Checked claims](proof.md).
- **The helpers do leave, and only they.** They are optional, for a Raspberry Pi: they send Telegram messages through your own bot and ask GitHub for new releases. They are separate programs, installed by you ([Telegram alerts](agents/pi-telegram-alerts.md)).
- **Two ways into a TV.** Android TV and Google TV through adb; an LG through the service its own phone app uses. The page is the same; what that TV cannot do is off and says **Work in progress**: [Android TV and LG side by side](#android-tv-and-lg-side-by-side).
- **The link to an Android TV is the weak one.** adb over the network is not encrypted. That is why the TV and the computer belong on your own network, away from guests ([Security model](security.md)).

## Level 1: high level design

<p align="center"><img src="design/high-level.svg" width="720" alt="Inside remote_fast.py, top to bottom: the page, the encrypted door, the gate, GET that reads and POST that acts, a question or a command, then adb for Android TV or webos.py for LG. On the side: what runs on a clock, what is kept on disk, what is only in memory, what is never recorded"></p>

| Part | One job | In the code |
| --- | --- | --- |
| Page | Draws the remote, shows only what the TV reported | `page()`, `CSS`, `ICONS` |
| Door | Encrypts, and gives each connection its own thread | `S`, `H` |
| Gate | Says yes or a silent 404 | `allowed()` |
| Lists | The only commands that exist | `KEYS`, `APPS`, `SND`, `PRIV`, `SEC`, `TUNE` |
| Voice | Sends a command, or asks a question | `tv()`, `ask()` |
| Memory | Keeps your choices when the TV forgets them | `keep_choices()`, `saved_choices()` |
| Watch | Keeps the link up, notices odd traffic | `keep_linked()`, `watch()` |

**The rule that holds it together:** what the phone sends is a name to look up, never a piece of a command. The one exception is the text of the keyboard, and it can hold only letters, digits and spaces (`TYPE_OK`).

## Level 2: low level design

### One tap, from finger to TV

```mermaid
sequenceDiagram
    participant P as Phone
    participant G as Gate
    participant V as tv()
    participant T as TV
    P->>G: POST /secret/key/Home
    G->>G: address, lockout, secret, cookie
    alt any check fails
        G-->>P: 404, always the same
    else allowed, name found in KEYS
        G->>V: input keyevent KEYCODE_HOME
        Note over V: waits 1 s at most for the tap before
        alt shell still open
            V->>T: one line into the open adb shell
        else shell gone
            V->>T: adb connect, then a new shell
            Note over V: over 3 s: dropped, never sent late
        end
        V-->>P: 200 handed to adb, or 503 not sent
    end
```

`200` means the command was handed to adb, not that the TV obeyed. That is why a switch asks the TV again before it shows a new state.

### Three ways to pair a phone

```mermaid
flowchart LR
    Q["QR code<br>setup.py --pair"] -- "once, 10 minutes" --> O["Owner page"]
    U["Owner address, typed"] --> O
    O -- "one-time ticket,<br>same address, 10 minutes" --> A["Phone app"]
    O --> C["Random 256-bit cookie, 90 days"]
    A --> C
    C -- "only its SHA-256 is kept" --> F[("device.txt<br>newest 10 phones")]
```

The gate itself, step by step, is drawn in [Security model](security.md).

### The link, every 5 seconds

```mermaid
flowchart TD
    L["Linked"] -- "TV missing or offline" --> M["adb connect"]
    M -- "it answers" --> L
    M -- "missing for 90 s,<br>identity saved at setup" --> S["Look for the TV by its identity"]
    S -- "exactly one match" --> N["Offer the new address<br>on the owner page"]
    N -- "the owner taps" --> L
    L -- "the TV restarted" --> K["Set your kept choices again"]
    K --> L
    L -- "unauthorized" --> W["Wait for a person<br>to accept on the TV"]
    W --> L
```

A new address is only offered, never followed: the identity of a TV is announced openly, so another device could copy it.

### Android TV and LG, side by side

| | Android TV, Google TV | LG (webOS) |
| --- | --- | --- |
| Way in | adb, network debugging on | LG's second screen service, **LG Connect Apps** on |
| The TV says yes with | "Allow debugging?" | "Allow?", then it gives this computer a key |
| Encrypted on the home network | no | yes, TLS; a plain link only if you ask for it |
| Keys, apps, volume, typing | yes | yes |
| Sound presets, Privacy, Security, Optimize | yes | on the page, off: work in progress |
| Known flaws | those of its Android version | those of the LG service this remote uses |
| The TV moved to a new address | offered, the owner confirms | followed, only if it shows the same certificate |
| Tested on | one Philips, Android 14, and six virtual TVs | one LG of 2016, webOS 3.4.3, by hand |

LG is in the releases from 3.3.0. How to start: [LG TV](lg-webos.md). The service has known flaws on older webOS versions, so switch LG Connect Apps on when you use the remote and off when you do not.

### Requests

| Request | Does | Who |
| --- | --- | --- |
| `GET /` | the page | paired phone |
| `GET /vol`, `/tv`, `/link`, `/kb` | volume, what the TV has, state of the link, does the app on screen take a search | paired phone |
| `GET /privacy`, `/security`, `/health`, `/song` | asks the TV for one panel | paired phone |
| `GET /stats`, `/applink` | counters, a new link for the app | owner |
| `POST /key`, `/app`, `/vol`, `/jump`, `/snd` | a key, an app, volume steps, 5 arrows, a sound preset | paired phone |
| `POST /type`, `/del`, `/find` | keyboard text, erase, search in the app on screen | paired phone |
| `POST /priv`, `/sec`, `/tune` | a switch or a button of the panels | paired phone |
| `POST /link/reconnect` | opens the link again | paired phone |
| `POST /link/move`, `/trust`, `/untrust`, `/song` | accept the new address, trust an app, song finder | owner |

Every address starts with the secret, left out here. Anything not in the table is a 404.

### Limits, all in one place

| Limit | Value | Why |
| --- | --- | --- |
| Wrong secrets before a lockout | 5, then 5 minutes | guessing takes longer than a life |
| A pairing lasts | 90 days (`DEV_DAYS`) | a copied cookie ends |
| Phones kept | the newest 10 | a home, not a building |
| A tap waits for the one before | 1 second | a late key is worse than a lost one |
| A stalled shell is closed after | 2 seconds | one bad link cannot hold the rest |
| Text in one go | 40 characters (`TYPE_MAX`) | titles, not documents |
| Volume bar | 50 by day, 30 by night (`VOL_LIMITS`) | ears, and neighbours |
| Security stop | everything, while `stop.txt` is there (`STOP_FILE`) | a 0-day or a critical flaw is open: off is safer than useful |

### Choices, and what each one costs

| Choice | Instead of | What it costs |
| --- | --- | --- |
| One Python file, standard library only | a web framework | a long file, and a page written by hand |
| adb, already in the TV | an app installed on the TV | network debugging stays on, one open door |
| A certificate made at home | a public certificate | the browser warns the first time |
| A shell kept open | one adb for each tap | the program must notice when it dies |
| Drop a late command | queue it | sometimes you tap twice |
| Offer the TV's new address | follow it | one tap from the owner |

## Why these drawings can be trusted

Drawings age in silence. These are written by `make_docs.py`, which reads the numbers from the code and from the table of claims. `test_remote_fast.py` draws them again on every change and fails when a saved picture, or a name of the code on this page, is no longer true. The words are still written by hand: a test cannot tell whether a sentence is right.
