# LG TV (webOS)

A guide for someone who knows computers and networks but has never seen this project. It explains what the thing is, how it talks to the TV, every command and what each one does, what it leaves on the computer, and how to undo it.

**The same remote, the same page as on an Android TV.** Tested by hand by the owner on one real set, an LG of 2016 with webOS 3.4.3: keys, apps, volume, typing. Other sets and versions are not tested. What needs adb (Sound, Song, Privacy, Security, Optimize) is in its place on the page, switched off and marked **Work in progress**. In the releases from 3.3.0.

## 1. What this is

**SGA SecRemote** (this repository) is a TV remote that runs at home: a small Python program on a computer or a Raspberry Pi serves one web page, the phone opens that page, and the program passes the taps to the TV. Nothing goes through the internet.

LG TVs run **webOS** and have no `adb`. The way in is [`webos.py`](../webos.py), which makes a computer and an LG TV know each other; the remote then sends its keys through it.

| File | What it is |
| --- | --- |
| `webos.py` | The link to the TV. Python standard library only, nothing to install with pip. |
| `test_webos.py` | Its self-check: runs the script against a fake TV on the loopback address. |
| `docs/lg-webos.md` | This page. |
| `remote_fast.py`, `setup.py` | The remote itself, the same for every TV. Without a `tv.txt` it uses the LG. |
| `lg.sh`, `lg-start.cmd`, `lg-stop.cmd` | Start and stop, in one line or by double-click (section 4.5). |

## 2. How it talks to the TV

LG TVs have a service for "second screen" apps, the one LG's own phone app uses. It is called **SSAP**: JSON messages over a WebSocket, on TCP port **3001** (TLS) or **3000** (no TLS, the only one on older firmware). On the TV it is switched on by the setting **LG Connect Apps**.

<p align="center"><img src="setups/lg-webos-pairing.svg" width="460" alt="The messages between the computer and the TV, top to bottom: find the TV, connect over TLS, hello, register, OK pressed on the TV, client key given and saved, note shown on the TV"></p>

Words used on this page:

| Word | Meaning |
| --- | --- |
| **Pairing** | The first time: the TV asks the person in front of it whether this computer may connect. |
| **Client key** | What the TV gives after OK. A password for this computer: with it, later connections ask nothing. |
| **Manifest** | The list of permissions the computer asks for when pairing. |
| **UPnP / SSDP** | How devices announce themselves on a home network. Used here only to find the TV's address. |
| **Certificate pin** | The fingerprint of the TV's TLS certificate, remembered at the first connection and compared afterwards. |
| **LG Connect Apps** | The TV setting that opens or closes the service on ports 3000 and 3001. |

## 3. What you need

- A computer with Windows, macOS or Linux. The one program it needs is **Python 3** (with its `venv` module, which the installers for Windows and macOS include), a version that still gets security fixes (3.11 or newer at the end of 2026). On Windows `lg-start.cmd` offers to install it when it is missing. No git, no OpenSSL, no app on the TV.
- The **TV on and connected** to the home network (on the TV: Settings > Network). **If its Wi-Fi drops, or it does not join: a network cable from the router to the TV.** The first LG needed it: its Wi-Fi went off, and with the cable the remote worked. The computer and the phone can stay on Wi-Fi.
- On the TV: Settings > Network > **LG Connect Apps: On**. The word next to it is how it is **now**, not what pressing OK will do. It matters in Italian, where LG translates Off as an order:

  | The TV shows | It is | What to do |
  | --- | --- | --- |
  | **On**, in Italian **Attiva** | on, the door is open | nothing |
  | **Off**, in Italian **Disattiva** | off, even if it reads like a button that switches it off | select it with OK: the word must become On (Attiva) |

  From LG's own words: the [Italian manual of 2016](http://kr.eguide.lgappstv.com/manual/w16/dvb/Contents/settings/network/lgconnect_e_c_a_t/ita/w3a__settings__network__lgconnect_e_c_a_t__ita.html) and the [Italian support page](https://www.lg.com/it/supporto/aiuto-prodotto/CT20154005-1435238600921) for webOS 1 to 4. Still in doubt? The computer knows: start it, and if the TV asks "Allow?" it is on; if it says "its service is off" or "no LG TV found", put it on the other word and start again: there are only two.
- The computer on the **same network** as the TV. Not a guest Wi-Fi: guest networks keep devices apart.
- A **VPN** on the computer can stay on, if it lets the home network through. NordVPN on Windows: profile icon > Settings > VPN connection > Stay invisible on LAN: Off. The link to the TV never leaves the home network, so it does not pass through the VPN and is not exposed to the internet either way.
- Somebody **in front of the TV** with its remote, to press OK once.

Stuck? [The help desk on Telegram](https://t.me/sga_secremote_help_bot?start=lg) goes through the start one step at a time and knows the messages of section 6 ([what it sees](troubleshooting.md#ask-for-help)).

## 4. The commands

### 4.0 The short way: one file

1. Open **[the latest release](https://github.com/sga95/tv-remote/releases/latest)**, download **tv-remote-&lt;version&gt;.zip** (3.5.0 or later) and extract it.
2. **Windows:** in the folder that has it inside, double-click **lg-start.cmd**. A blue box "Windows protected your PC": **More info**, then **Run anyway** (the file is plain text: right click, Edit, to read it first). If Python is missing it says so and installs it after you press a key; then double-click the file again.
   **Mac and Linux:** open a terminal in that folder and type `sh lg.sh`.
3. **Look at the TV.** It asks "Allow?" twice, some seconds apart: first only to show a note, then for the keys. Press OK with the TV's own remote each time, within 60 seconds.
4. Point the phone's camera at the square in the window. Details in 4.5.

To stop: close the window, or `lg-stop.cmd` (`sh lg.sh stop`). The first start is tried on every change, on Linux and on a real Windows with neither git nor OpenSSL in reach, with a stand-in for the TV and one for the phone (`test_first_start.py`). On a person's Windows with a real LG this way is not tried yet: the first LG was paired with the commands below.

The rest of this section is the same work one command at a time, to see each part or when the short way stops.

The commands are run in a terminal. `-u` only makes Python print each line at once.

Python is run from a virtual environment, a folder `.venv` next to the script that `python -m venv .venv` makes the first time (and leaves alone afterwards). Nothing is installed into it: the script needs only what Python has. It keeps the run apart from whatever packages the computer's own Python carries. The commands below are written for Windows (Git Bash); on macOS and Linux write `.venv/bin/python` where they say `.venv/Scripts/python`. git ignores the folder.

In the table of 4.3 `python` is short for that `.venv/Scripts/python`.

### 4.1 Download with git and connect (first time)

```bash
git clone https://github.com/sga95/tv-remote.git ~/tv-remote-lg && cd ~/tv-remote-lg && python -m venv .venv && .venv/Scripts/python -u webos.py
```

| Part | What it does |
| --- | --- |
| `git clone ... ~/tv-remote-lg` | Downloads the public repository into the folder `tv-remote-lg` in your home. Nothing is installed. |
| `cd ~/tv-remote-lg` | Goes into that folder. |
| `python -m venv .venv` | Makes the virtual environment in the folder `.venv`, once. |
| `.venv/Scripts/python -u webos.py` | Finds the LG TV, connects, asks it to pair. |

When the TV shows "Allow?", press OK with the TV's remote within 60 seconds.

### 4.2 Run it again (after an update, or to check the saved key)

```bash
cd ~/tv-remote-lg && git pull && python -m venv .venv && .venv/Scripts/python -u webos.py
```

`git pull` takes the latest version. A folder made before 3.3.0 follows the branch of the first tries: move it once with `git fetch && git checkout main`. The second run sends the saved key and the TV asks nothing.

To know exactly which version you are running: `git log -1 --format=%H` prints the commit, to compare with the one you were told.

### 4.3 The other ways to start it

| Command | When |
| --- | --- |
| `python -u webos.py` | Normal. Finds the TV by itself. |
| `python -u webos.py 192.168.1.50` | With the TV's address typed (this one is an example). Only if it says that more than one candidate answers. The address is on the TV: Settings > Network, the connection in use, advanced settings. Only home addresses are accepted. |
| `python -u webos.py --plain` | Only after it stopped with `this TV answers only on port 3000`: accepts a link without TLS. The key then crosses the home network in clear. |
| `python -u webos.py --remote` | After the first connection worked: ten buttons (arrows, OK, back, home, volume, mute) on a page in this computer's browser. See 4.4. |
| `python -u webos.py --again` | Ignores the saved key, so the TV shows "Allow?" once more. |
| `python -u webos.py --forget` | Deletes the key and the TV's address from this computer. Does not contact the TV. |
| `python test_webos.py` | The self-check, against a fake TV on this computer. Ends with `all checks passed`. Needs no TV and no network. |

The flags can be combined with an address, for example `python -u webos.py 192.168.1.50 --plain`.

### 4.4 The buttons, from this computer (test)

```bash
cd ~/tv-remote-lg && git pull && python -m venv .venv && .venv/Scripts/python -u webos.py --remote
```

What happens:

1. It goes back to the TV that gave the key (or looks for it, as in 4.1).
2. The key from the first connection was given for the note on the screen only, so the TV shows "Allow?" once more: press OK on the TV's remote. This time it asks for the buttons too (`CONTROL_MOUSE_AND_KEYBOARD`, `CONTROL_INPUT_JOYSTICK`), still without LG's signed request. No power, no apps, no settings, no text.
3. It asks the TV for its "pointer" socket, where every remote app sends key presses, and opens it only if it is on the TV itself (same address, port and certificate).
4. It prints an address like `http://127.0.0.1:8770/<random word>/` and opens it in the browser. Click the buttons, or use the keyboard: arrows, Enter, Backspace (back), H (home), + and - (volume), M (mute).
5. Ctrl+C in the terminal stops it.

The page answers this computer only: it listens on 127.0.0.1, not on the network, behind a random word that changes at every start. It can press the ten buttons and nothing else. A phone cannot open it, on purpose: this is a test of the link, not the remote.

If the TV keeps the buttons from the small request it says `The TV does not give the buttons to the small request ...` and asks again with LG's standard signed one, which carries wide permissions (section 10).

### 4.5 The real remote, on the phone

One command, in front of the TV, with the phone at hand. In the same folder, with no `tv.txt` in it. If the TV was never met before (4.1), it does that first:

```bash
cd ~/tv-remote-lg && sh lg.sh
```

`lg.sh` gets the latest version when the folder is a git clone, makes the virtual environment if it is missing, and runs `setup.py --lg` in it. By hand, the same is `git pull`, `python -m venv .venv`, `.venv/Scripts/python -u setup.py --lg` (on Mac and Linux `.venv/bin/python`).

What happens, in order:

1. **The TV shows "Allow?" once more: press OK on the TV's remote.** The key so far was given for the note and the buttons; the whole remote also asks for the list of installed apps and opening one, the volume level, and typing text (`READ_INSTALLED_APPS`, `LAUNCH`, `CONTROL_AUDIO`, `CONTROL_INPUT_TEXT`), still without LG's signed request and still without power or settings. If the TV says no, the remote starts with the keys only.
2. It makes the TLS certificate for this computer's address (Windows makes it by itself; elsewhere `openssl` does, which macOS and most Linux systems have) and the two secrets. What is there already is kept.
3. It shows a QR code: point the phone's camera at it. The code works once, for 10 minutes. The phone's browser warns about the certificate, as explained on the screen.
4. It starts the remote. Leave the window open; Ctrl+C stops it. Windows may ask once to let Python through the firewall: allow it on private networks.
5. When the phone is paired, the TV shows a short note, "SGA SecRemote: a phone was paired". Each later pairing shows it too, so one the owner did not make does not pass unseen.

**Stop it, and check that it is off.** Closing the window or Ctrl+C stops the remote. To be sure nothing of it is left running:

```bash
sh lg.sh stop
```

It stops a remote or test page that still runs (on Windows it ends the Python process that listens on the remote's port, and no other program), then checks that nothing answers on ports 8765 and 8770 of this computer, lists the files the setup left, and says what only a person can undo (LG Connect Apps on the TV, the phone's bookmark, the Windows firewall permission). It ends with `ALL OFF.` or with `NOT ALL OFF` and the lines marked `STILL`. `sh lg.sh off` does the same and also deletes the TV's key, the secrets, the certificate and the paired phones: the next start asks the TV again.

**By double-click, on Windows.** In the folder: `lg-start.cmd` starts the remote in a window of its own (close the window to stop it; it then runs the same check), `lg-stop.cmd` runs the check alone. The only thing the first one can install is Python, if it is missing and after a key is pressed. They start nothing at logon and need no administrator rights; `sh lg.sh desktop` puts two shortcuts on the Desktop that start them, with the remote's own icon (the TV with its eye closed to start, with its eye open to switch off; `lg-start.ico` and `lg-stop.ico`, drawn by `ios/mkicon.py ico`), so nobody has to find the folder. The shortcuts are written by Windows itself (one PowerShell line, the paths passed in the environment); where that is not allowed, two one-line `.cmd` files without icon do the same (`~` in Git Bash is the Windows user folder; `explorer .` opens the current folder). `sh lg.sh off` deletes them too. After writing or deleting them the script tells Windows to draw the Desktop again; an icon that is still drawn and "no longer exists" goes away with F5 on the Desktop. This is not a Windows service on purpose: a service would keep the remote, and with it LG Connect Apps on the TV, always on.

**What the window shows.** One short screen: what is ready (TV key, certificate, secrets), the QR code with its link written out below it, then the remote's block (the TV, the two links, how to stop). The two links are secrets: the window is not to be photographed.

Later starts: the same command. It asks the TV nothing more, shows a new code (not needed for a phone already paired) and starts the remote. `setup.py --pair` in a second terminal gives a code for one more phone; `python webos.py --remote --all` asks the TV for the wider key without starting anything.

**When the router gives the TV another address** (seen after the TV was unplugged for a minute): the remote follows it by itself. If nobody answers at the saved address, it looks for LG TVs on the home network and opens a TLS connection to each; only the one that shows the same certificate as when it gave the key gets the key, and its new address is saved. The TLS handshake proves the device holds that certificate's private key, so another device at any address is never handed the key, and the TV asks nothing again. The first press after a move takes some seconds. A key given without TLS (`--plain`) is never followed: run `python webos.py` again. Checked against stand-ins only, not on a real TV.

The computer must stay on while the remote is used. A Raspberry Pi in its place is a later step.

### 4.6 What fills the TV (a collection, started 2026-12-24)

Seen on the tested set (webOS 3.4.3) after an afternoon of tests: every app, Settings too, showed the TV's "restart the app" message, then Settings loaded for a long time and closed. With the remote stopped (`sh lg.sh stop`) and the TV unplugged from the mains for one minute, it was fast again. Switching off with the remote is not enough: the TV only sleeps and keeps its memory as it is.

| What | Source | State here |
|---|---|---|
| A TV older than webOS 3.5 (2017) does not support current web standards; apps can fail to run with a memory message | [LG help](https://www.lg.com/us/support/help-library/lg-tv-troubleshooting-low-memory-notifications-and-apps-not-working--20153165912773) | Applies: the set is webOS 3.4.3 |
| Heavy pages in the TV's browser (large images and data) | same LG page | Not used in the tests |
| Many installed apps; LG's remedy is to delete the ones not needed | same LG page | Not counted yet |
| Data an app keeps stored and that needs a refresh; remedy: unplug for 1 to 3 minutes | [Netflix help](https://help.netflix.com/en/node/118275) | The unplug fixed it |
| A TV that is never unplugged, so nothing is ever cleared | inference from the two above | Likely; not measured |
| Many apps opened one after the other from the remote's list | not established | Done during the tests |
| The remote's own requests to the TV (volume level, list of apps, notes on the screen) | not established | To check: does the message come back only while the remote runs? |

What can be measured: the TV's remote service gives no memory figure. It gives which app is in front, and how long the TV takes to answer. Nothing else is looked for outside that service.

**What works on an LG, and what is off.** The remote was written for Android TV, through adb. An LG gives it the keys of a remote and a few calls of its own service.

| On the page | On an LG |
|---|---|
| Touchpad and arrows, OK, Back, Home, Menu | Work. |
| Vol+, Vol-, Mute, Ch+, Ch-, the number pad, Input | Work (Input opens the TV's list of inputs). |
| Standby | Works: it is the TV's power key. A TV switched off this way does not answer the network: it is switched on with its own remote. |
| Flick to jump 5 | Off, marked Work in progress, on every TV: nobody has tried it on a real one yet. |
| The volume bar | With the wider key: shows the TV's level. |
| Keyboard | With the wider key: types into the field that is open on the TV (a search box), deletes, sends Enter. Letters, digits and spaces only, as on Android. |
| App buttons | With the wider key: the ones the TV has installed. The others leave no hole. |
| Removing an app | Not in the remote: it is done on the TV, with its own remote. |
| Play/Pause, Language | In their place, off, marked WIP: a tap sends nothing. The TV has separate Play and Pause keys and does not say which is due; in most apps OK does it. |
| Sound, Song, Privacy, Security, Optimize TV, Clean restart, Turn off completely | In their place, off, marked **Work in progress**: on Android they read or change the system through adb. Nothing is asked of the TV for them. |
| Known flaws | Shows the LG's own: model, webOS version and firmware as the TV states them, how the remote is let in, and the known flaws of the service it uses (section 10), each marked "confirmed on this generation" or "not tried on this version". Nothing is tried on the TV. |

With the keys-only key the volume bar, the keyboard and the apps stay off, as before. The server refuses the same things the page hides: a request for something the key does not cover, an app the TV did not list, or a setting gets 404 and nothing is sent to the TV. The remote itself never makes the TV show its "Allow?" question: that is done by `setup.py --lg` or `webos.py`, by a person in front of the TV.

## 5. What it does, step by step

1. **Prints the Python version.** Its `ssl` and `json` are what reads the TV's answers.
2. **Finds the TV** (when no address is typed): a UPnP question to the home network, up to three times, with a reach of one hop, so it never passes the router. Only answers that say LG or webOS, from a home address, count. If none comes, it knocks on the TV's two ports at each of the 254 addresses next to the computer's own (a connection opened and closed at once, nothing sent), which also finds a TV that does not announce itself. Exactly one candidate must come out.
3. **Connects** on port 3001 with TLS. If only port 3000 answers it stops and explains, unless `--plain` was given.
4. **Asks the TV what it is** (`hello`): system and version. The TV says them to anyone. Its own id comes in the same answer and is dropped.
5. **Decides about the saved key.** It is sent only to the address and port that gave it, and over TLS only to the same certificate. Otherwise it is kept back.
6. **Asks to pair** with the small request: no LG signature, one permission, the note on the screen. If the TV refuses that or does not answer within 8 seconds, it says so and asks again with LG's standard signed request, which carries wide permissions.
7. **Waits for OK on the TV**, 60 seconds at most.
8. **Saves** the key and where it came from (two small files, next section).
9. **Proves the link**: reads the software version if the TV allows it, and shows the note "SGA SecRemote connected" on the TV.
10. **Says how to clean up.**

It changes no setting on the TV.

## 6. What you see

A successful first run looks like this (values are examples):

```text
Python 3.13.1
Looking for an LG TV on this network...
Found one, address ending in .50 (it answers UPnP as an LG TV).
Connected on port 3001 (TLS).
TV system: {"deviceOS": "webOS", "deviceOSVersion": "4.1.0", "deviceOSReleaseVersion": "3.0.0"}
Look at the TV: press OK on 'Allow' with the TV's remote (within 60 seconds).
Permissions asked: only the note on the screen.
New client key saved in webos_key.txt (owner-only). The TV's certificate is remembered.
OK: first connection done. A note 'SGA SecRemote connected' should be on the TV now.
To undo it all: python webos.py --forget   and, on the TV, LG Connect Apps: Off.
```

The output never holds the key, and of an address only its last number: it can be shared when asking for help.

| It says | Meaning, and what to do |
| --- | --- |
| `OK: first connection done.` | Connected. |
| `Saved client key accepted: the TV asked nothing.` | A later run: the key from the first time still works. |
| `Permissions asked: only the note on the screen.` | The TV took the small request: the key it gave can do one thing. |
| `The TV does not take the small request ...` | It then sends LG's standard signed request, which carries wide permissions, and says so. |
| `The saved key is kept back: ...` | The TV has another address, port or certificate than when it gave the key. The key is not sent; the TV asks "Allow?" again. |
| `No LG TV answers UPnP. Knocking on the TV's ports ...` | Not an error. The TV did not announce itself, so it tries the TV's two ports at each of the 254 addresses of this computer's own range. Some seconds. |
| `Found one ... (found by its open port, not by name: it may be another device)` | One device has the TV's port open. It goes on: if it is not the TV, the pairing simply fails. No saved key is sent to it (section 10). |
| `NOT CONNECTED: no LG TV found on this network. N other device(s) answer here ...` | The computer sees the home network but no TV service. Either LG Connect Apps is off on the TV, or the TV is not on this network: on the TV, Settings > Network, is it connected, to this same network, with an address it got by itself? If its Wi-Fi does not hold: a network cable from the router. It also reminds that the word on the TV is the state (section 3). |
| `NOT CONNECTED: no LG TV answers on this network, and no other device either.` | The computer sees nobody: guest Wi-Fi, a VPN that hides the home network, or the TV and everything else are off. |
| `NOT CONNECTED: more than one candidate` | More than one device answers as the TV. Run it with the address of the one you want. |
| `NOT CONNECTED: no usable answer on 3001 or 3000.` | Followed by what it saw and one sentence on what to do. `open`: something listens. `closed`: a device is there and refuses. `silent`: no answer at all. |
| `NOT CONNECTED: this TV answers only on port 3000 ...` | The TV has no TLS port. Nothing was sent. `--plain` accepts a link in clear. |
| `NOT CONNECTED: only a home address is accepted` | The address typed is a name or a public address. It only talks to 192.168.x.x, 10.x.x.x and 172.16-31.x.x. |
| `NOT CONNECTED: the TV said: 403 ...` | "Allow?" was refused on the TV. Run again and press OK. |
| `NOT CONNECTED: timed out` | Nobody pressed OK within 60 seconds. |

## 7. What it leaves on the computer

Two text files next to `webos.py`, never committed (the repository's `.gitignore` is an allowlist), readable by the owner only on Linux and macOS; on Windows they have the rights of the folder.

| File | Holds | Example |
| --- | --- | --- |
| `webos_key.txt` | The client key the TV gave. **A secret**: with it, a device on the same network can do to the TV whatever the pairing allowed. | 32 letters and digits |
| `tv_webos.txt` | Where the key came from: address and port, which request gave it (`small` or `signed`), and the certificate pin. | `192.168.1.50:3001 small 9f2c...` |

Nothing else: no service, no startup entry, no firewall change, no package.

## 8. What goes over the network

| From the computer | To | Why |
| --- | --- | --- |
| UDP 1900, multicast 239.255.255.250, one hop | the home network | Find the TV (only when no address is typed, and when a connection fails). |
| TCP 3001 and 3000, opened and closed at once | each of the 254 addresses of the computer's own range | Only when the TV did not answer UPnP, or a connection failed: find the TV by its port and count the devices that answer. A computer with more than one home range (a VPN, a virtual machine) has each tried, three at most. |
| TCP 3001, TLS | the TV | The pairing and the messages. |
| TCP 3001, TLS, a second connection | the TV | Only with `--remote`: the pointer socket, for the key presses. |
| TCP 8770 on 127.0.0.1 | this computer's own browser | Only with `--remote`: the test page. Not reachable from the network. |
| TCP 3000, no TLS | the TV | Only with `--plain`. Without it, at most a connection that is opened and closed at once, to see whether the port is there. |
| HTTPS to github.com | GitHub | Only `git clone` and `git pull`. The script itself never contacts the internet. |

## 9. Where things are in the code

| In `webos.py` | Does |
| --- | --- |
| `at_home`, `HOME` | The only addresses it talks to. |
| `find` | The UPnP question and the reading of the answers. |
| `look`, `own_networks` | The second way to find the TV: its ports, at each address of the computer's own range. |
| `WS` | A small WebSocket client: handshake, limits on size and time, the certificate pin. |
| `connect`, `PLAIN_STOP` | TLS first; the plain port only with `--plain`. |
| `hello`, `register`, `SMALL`, `MANIFEST` | What is asked to the TV, and with which permissions. |
| `saved`, `pair`, `forget` | The rule on when the saved key is sent, the whole first connection, the clean-up. |
| `enter` | Connect and be let in: what `pair` and the buttons share. |
| `Keys`, `BUTTONS`, `ask` | The pointer socket and the ten buttons it may press. |
| `FULL`, `CALLS`, `Keys.call` | The wider request (`--remote --all`) and the only calls that can be made with it: volume level, app list, open an app, text, the note. |
| `serve`, `PAGE`, `remote` | The test page on 127.0.0.1. |
| `FLAWS`, `flaws`, `report` | The known flaws of the TV's service and how they are compared with the version the TV states. |
| in `remote_fast.py`: `WEBOS`, `LG_KEYS`, `lg`, `lg_presses`, `lg_call`, `lg_do`, `lg_note`, `lg_profile`, `lg_health` | The real remote on an LG: when it is used, the keys it may press, the link, the calls, the note on the TV when a phone is paired, and what the page is told. |
| `lg.sh`, `lg-start.cmd`, `lg-stop.cmd` | The short command (update of a git clone, virtual environment, `setup.py --lg`; `stop` and `off`), and start and stop by double-click on Windows. |
| in `setup.py`: `lg_off`, `answering`, `listeners` | `--lg-stop` and `--lg-off`: stop, check the ports, delete, report. |
| in `setup.py`: `lg` | `setup.py --lg`: the wider key, certificate, secrets, QR code and start, no adb. |
| `diagnose`, `advice` | What it says when it cannot connect. |

`test_webos.py` holds one case for each line of the tables in section 10.

## 10. Security review (2026-12-24)
Asked by the owner before trying it on a TV that is not his. `webos.py` was read line by line as if the TV, or something pretending to be it, were hostile.

**Found and fixed**

| Was | Now |
| --- | --- |
| The saved key was sent to whatever answered: a false UPnP answer "I am an LG TV", or another device at the TV's old address, would have received it. | The key goes back only to the address and port that gave it, and over TLS only to the same certificate (its SHA-256 is remembered). Otherwise it is kept back and the TV asks again. |
| A key first given over TLS could later be sent on the plain port. | Never: another port counts as another place. |
| A name or a public address could be typed, and the pairing request would have left the home. | Only home addresses are accepted, typed or found. |
| It asked the TV for 27 permissions (sound, power, apps, input) and used one. | It asks for the one it uses, the note on the screen, and first without LG's signed request at all (see "The key can be powerful" below). |
| The TV's words were printed as they came: escape sequences could redraw the terminal. | Control characters are replaced and the text is cut. |
| A message announced as huge, headers that never end, or bytes sent one by one could keep it busy or fill the memory. | Limits: 16 KB of headers, 1 MB a message, 60 seconds in all for the prompt. |
| A "key" of any shape was written to the key file. | Only letters and digits, 8 to 128. |
| A message that was not a JSON object ended in a Python traceback. | A plain error. |

**Open, and why**

- **Port 3000 has no TLS.** On a TV that only answers there, the key crosses the home network in clear: anyone already on that Wi-Fi who listens can take it. This is the TV's side and cannot be fixed from here. What the script does about it: it uses TLS, and it does not speak on the plain port unless told to with `--plain`, after saying what that means. What makes listening harder is outside the script: the TV on a cable instead of Wi-Fi, or a Wi-Fi with WPA3, where one device cannot read another's traffic.
- **TLS without an authority.** LG signs its own certificate, so the very first connection cannot tell the TV from an impostor already on the network at that moment. From the second time on, a changed certificate is noticed.
- **The key can be powerful.** The pairing manifest LG signed (the public one every open-source webOS remote sends) carries its own permissions, among them power, text input and writing settings, and they cannot be taken out of it. What the script does about it: it first asks without that manifest, for the one permission it uses; a key given that way can only show a note. Only if the TV does not take the small request it sends LG's, and says so; `tv_webos.txt` records which one gave the key. Not yet known: which TVs take the small request. The key file is owner-only on Linux and macOS; on Windows it has the rights of the folder it is in. `python webos.py --forget` deletes it.
- **The door it uses is the TV's weak spot.** LG Connect Apps opens the service on ports 3000 and 3001. Known flaws in that service: CVE-2023-6317 (pairing without the prompt), followed by CVE-2023-6318, CVE-2023-6319 and CVE-2023-6320 (commands as root), confirmed by Bitdefender on webOS 4.9.7 to 7.3.1 and fixed by LG in March 2024; and a chain shown in 2026 on webOS 7.5 that reaches root through port 3001 with no prompt. webOS 3 was not tested in either, which is not the same as not affected, and a TV of 2016 gets no more updates. This script uses none of them: it asks, and the owner presses OK. But while LG Connect Apps is on, anything else on the same network can try that door.

**So, on a TV that gets no updates:** switch LG Connect Apps on for the time it is used and off afterwards, and run `python webos.py --forget` when you stop using it. What would close this door for good is not in a script: a network of its own for the TV, where only the computer that runs the remote can reach ports 3000 and 3001 (a guest network does not do it, since the remote must reach the TV). That is a design of its own, not built here.

**Finding the TV by its port (added later the same day).** When the TV does not answer UPnP, the script tries ports 3001 and 3000 at the 254 addresses of the computer's own range (of each of its ranges, three at most, when it has a VPN or a virtual machine: it cannot tell them apart). It is a small port sweep of one's own home network: do it only on a network that is yours or whose owner agrees. A device found this way is not known to be the TV, and the output says so; it gets a pairing request with one permission and never a saved key, because a key only goes back to the address, port and certificate that gave it.

**The buttons (`--remote`, added later the same day).** More is asked of the TV than for the note: the permissions for pointer and keys, which let the holder of the key press any button of a remote, the power button included, even if this page offers only ten and no power. The key is still bound to address, port and certificate. The pointer socket's address comes from the TV: it is followed only on the TV itself and with the same certificate. The page is a small web server, so the usual care applies: it listens on 127.0.0.1 only, needs a random word of 128 bits in the address, checks the `Host` line (a site that points its own name at 127.0.0.1 is refused) and `Sec-Fetch-Site` (another site's page cannot press), takes ten fixed names and nothing typed, and sends a strict Content-Security-Policy. Other programs and users of the same computer could reach the port; they would still need the random word, which is printed in the terminal and held by the browser.

It also reads the TV's system and version before pairing (the TV says them to anyone who asks), so the output shows which webOS the known flaws have to be compared with. The TV's own id comes in the same answer and is never kept or shown.

No third-party package is used, so there is no dependency to check for known flaws; what remains is Python itself (its `ssl` and `json` read what the TV sends), so run it on a Python version that still gets security fixes. The first line it prints is that version.

**The real remote (`remote_fast.py` on an LG, added later the same day).** What changes for security:

- The remote opens the link with the saved key only (`prompt=False`): a TV that no longer takes the key is not made to ask, so nobody at home gets an "Allow?" they did not start.
- The page can now press the power key and the numbers, behind the same gate as for Android: TLS, a secret in the address, a paired phone.
- **The cost of leaving it on.** A remote that is always ready needs LG Connect Apps always on, and that is the door the known flaws are in. On webOS 3 none of them is confirmed and none is excluded. On a TV that gets no more updates this is the main thing to weigh, more than anything in this script.
- After each connection the script prints, and the page shows, the known flaws next to the version the TV states. It is a comparison of version numbers: nothing is tried on the TV.
- **The wider key (`setup.py --lg`, `webos.py --remote --all`).** Four more permissions, asked unsigned: read the installed apps, open one, the volume, text input. Still not in it: power (the Standby button is the remote's own power key), settings, alerts. With it a paired phone can type into whatever field is open on the TV and open any app the TV lists; the server passes only letters, digits and spaces, only app ids the TV itself listed, and only the calls named in `CALLS`. webOS 3.4.3 gave these to the unsigned request; where a TV does not, `setup.py --lg` says so and the TV is asked with LG's signed request, which is wide (above).
- **A note on the TV at each pairing.** When a phone is paired by the QR code the TV shows "SGA SecRemote: a phone was paired": the people in the room see a pairing they did not make.

## 11. Privacy on the TV itself

Asked by the owner: switch off the microphone and whatever else collects data. What was found, and what is not known:

- **Microphone and camera.** LG's page for this model lists a standard remote and no camera or microphone in the set. On LG TVs of those years the microphone is in the Magic Remote, sold apart for this model: with a standard remote there is nothing that listens. Not verified on the set itself: look at the remote, a Magic Remote has a microphone key.
- **What the remote can switch off: nothing yet.** On Android the remote has switches because adb can change settings. On an LG the key it holds presses buttons and shows a note. LG's signed request carries a permission to write settings; whether the privacy choices are among them on webOS 3 is not known, and it is not tried on a TV that is not the owner's without asking.
- **What is switched off by hand, in the TV's menu** (names as in English guides for LG TVs; on a set of 2016 a name can differ, and nothing here was pressed on the tested set):
  - Settings > All Settings > General > **LivePlus**: Off. It recognises what is on the screen and reports it.
  - Settings > All Settings > General > **User Agreements** (on some sets under About This TV): leave **Viewing Information**, **Voice Information** and **Personalised Advertising** unticked. Terms of Use and Privacy Policy are needed for the apps.
  - **HbbTV**, in the channel settings: Off, if the red-button services of the broadcasters are not used. They let a channel load a web page, with its own tracking, while it is watched.
  - **LG Connect Apps**: Off whenever this remote is not used.
  - Do not touch Wi-Fi Direct or Screen Share for this: on the tested set, switching the listen mode off was followed by the TV no longer joining the Wi-Fi. The way out was a network cable.
- **What a filter in the home network adds.** The TV still calls LG's servers for adverts, recommendations and statistics. A name filter on the home's own DNS (a Raspberry Pi with a block list) stops those calls for every device at once. A public list for LG TVs exists (github.com/hugobatista/lg-tv-ad-block, GPL-3.0, tried by its author on webOS 3.53); not tried here.

## 12. Undo

1. `cd ~/tv-remote-lg && sh lg.sh off` stops the remote if it runs, checks that nothing of it answers any more, and deletes the key, the TV's address, the secrets, the certificate and the paired phones. (Only the first connection was made: `.venv/Scripts/python -u webos.py --forget` deletes the key and the address.)
2. Delete the folder `~/tv-remote-lg` (the virtual environment goes with it).
3. On the TV: Settings > Network > LG Connect Apps: Off. This closes the door the script used.
4. If a VPN setting was changed for this (NordVPN: Stay invisible on LAN), put it back.

Nothing else was changed, on the computer or on the TV. The TV keeps the pairing in its memory; without the key, and with LG Connect Apps off, it is of no use to anyone.
