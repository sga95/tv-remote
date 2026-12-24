# LG webOS TV: first connection (experiment)

Copy-and-paste commands for the first connection to an LG webOS TV. An experiment on a branch, in no release: only the first connection works, no button of the remote does yet. What it is and its limits: the top of [`webos.py`](../webos.py) and the changelog.

## Before
1. TV on and connected to the home network (on the TV: Settings > Network).
2. On the TV: Settings > Network > LG Connect Apps: On.
3. The computer on the same network as the TV, not a guest Wi-Fi.
4. A VPN on the computer can stay on, if it lets the home network through. NordVPN on Windows: profile icon > Settings > VPN connection > Stay invisible on LAN: Off. The link to the TV never leaves the home network, so it does not pass through the VPN and is not exposed to the internet either way.

## First time: download and connect
In Git Bash (or any shell with git and Python):

```bash
git clone -b claude/project-thread-6kecoi https://github.com/sga95/tv-remote.git ~/tv-remote-lg && cd ~/tv-remote-lg && python -u webos.py
```

It looks for the LG TV by itself. When the TV shows "Allow?", press OK with the TV's remote within 60 seconds.

It connects with TLS. If it stops with `this TV answers only on port 3000`, the TV has no TLS port: read what it says, and if the home network is one you trust, run it again with `--plain` (see below).

## Again, after an update of this branch

```bash
cd ~/tv-remote-lg && git pull && python -u webos.py
```

## With the TV's address typed by hand
Only if it says that more than one LG TV answers, or that none does while the TV is on. The address is on the TV: Settings > Network, the connection in use, advanced settings.

```bash
cd ~/tv-remote-lg && python -u webos.py <TV address>
```

## A TV without the TLS port
Only after it said `this TV answers only on port 3000`. The key then crosses the home network in clear.

```bash
cd ~/tv-remote-lg && python -u webos.py --plain
```

## When the experiment is over
Deletes the key and the TV's address from this computer. Then, on the TV: Settings > Network > LG Connect Apps: Off.

```bash
cd ~/tv-remote-lg && python -u webos.py --forget
```

## Ask the TV again
Forgets the saved key, so the TV shows "Allow?" once more.

```bash
cd ~/tv-remote-lg && python -u webos.py --again
```

## What it says
| It says | Meaning |
| --- | --- |
| `OK: first connection done.` | Connected. A note "SGA SecRemote connected" is on the TV. |
| `Saved client key accepted: the TV asked nothing.` | A later run: the key from the first time still works. |
| `NOT CONNECTED: no LG TV answers on this network.` | The TV is off or not connected, or the computer is on another network. |
| `NOT CONNECTED: no usable answer on 3001 or 3000.` | Followed by what it saw (ports, same range, LG TVs that answer) and one sentence on what to do. |
| `NOT CONNECTED: the TV said: 403 ...` | "Allow?" was refused on the TV. Run again and press OK. |
| `NOT CONNECTED: timed out` | Nobody pressed OK within 60 seconds. |
| `NOT CONNECTED: this TV answers only on port 3000 ...` | The TV has no TLS port. Nothing was sent. `--plain` accepts a link in clear. |
| `Permissions asked: only the note on the screen.` | The TV took the small request: the key it gave can do one thing, show a note. |
| `The TV does not take the small request ...` | It then sends LG's standard signed request, which carries wide permissions, and says so. |
| `The saved key is kept back: ...` | The TV has another address, port or certificate than when it gave the key. The key is not sent; the TV asks "Allow?" again. |
| `NOT CONNECTED: only a home address is accepted` | The address typed is a name or a public address. It only talks to 192.168.x.x, 10.x.x.x and 172.16-31.x.x. |

The output never holds the key, and of an address only its last number: it can be shared when asking for help.

## Security review (2026-12-24)
Asked by the owner before trying it on a TV that is not his. `webos.py` was read line by line as if the TV, or something pretending to be it, were hostile.

**Found and fixed**

| Was | Now |
| --- | --- |
| The saved key was sent to whatever answered: a false UPnP answer "I am an LG TV", or another device at the TV's old address, would have received it. | The key goes back only to the address and port that gave it, and over TLS only to the same certificate (its SHA-256 is remembered). Otherwise it is kept back and the TV asks again. |
| A key first given over TLS could later be sent on the plain port. | Never: another port counts as another place. |
| A name or a public address could be typed, and the pairing request would have left the home. | Only home addresses are accepted, typed or found. |
| It asked the TV for 27 permissions (sound, power, apps, input) and used one. | It asks for the one it uses, the note on the screen. The list LG signed cannot be shortened, see below. |
| The TV's words were printed as they came: escape sequences could redraw the terminal. | Control characters are replaced and the text is cut. |
| A message announced as huge, headers that never end, or bytes sent one by one could keep it busy or fill the memory. | Limits: 16 KB of headers, 1 MB a message, 60 seconds in all for the prompt. |
| A "key" of any shape was written to the key file. | Only letters and digits, 8 to 128. |
| A message that was not a JSON object ended in a Python traceback. | A plain error. |

**Open, and why**

- **Port 3000 has no TLS.** On a TV that only answers there, the key crosses the home network in clear: anyone already on that Wi-Fi who listens can take it. This is the TV's side and cannot be fixed from here. What the script does about it: it uses TLS, and it does not speak on the plain port unless told to with `--plain`, after saying what that means. What makes listening harder is outside the script: the TV on a cable instead of Wi-Fi, or a Wi-Fi with WPA3, where one device cannot read another's traffic.
- **TLS without an authority.** LG signs its own certificate, so the very first connection cannot tell the TV from an impostor already on the network at that moment. From the second time on, a changed certificate is noticed.
- **The key can be powerful.** The pairing manifest LG signed (the public one every open-source webOS remote sends) carries its own permissions, among them power, text input and writing settings, and they cannot be taken out of it. What the script does about it: it first asks without that manifest, for the one permission it uses; a key given that way can only show a note. Only if the TV does not take the small request it sends LG's, and says so; `tv_webos.txt` records which one gave the key. Not yet known: which TVs take the small request. The key file is owner-only on Linux and macOS; on Windows it has the rights of the folder it is in. `python webos.py --forget` deletes it.
- **The door it uses is the TV's weak spot.** LG Connect Apps opens the service on ports 3000 and 3001. Known flaws in that service: CVE-2023-6317 (pairing without the prompt), followed by CVE-2023-6318, CVE-2023-6319 and CVE-2023-6320 (commands as root), confirmed by Bitdefender on webOS 4.9.7 to 7.3.1 and fixed by LG in March 2024; and a chain shown in 2026 on webOS 7.5 that reaches root through port 3001 with no prompt. webOS 3 was not tested in either, which is not the same as not affected, and a TV of 2016 gets no more updates. This script uses none of them: it asks, and the owner presses OK. But while LG Connect Apps is on, anything else on the same network can try that door.

**So, on a TV that gets no updates:** switch LG Connect Apps on for the time it is used and off afterwards, and run `python webos.py --forget` when the experiment is over. What would close this door for good is not in a script: a network of its own for the TV, where only the computer that runs the remote can reach ports 3000 and 3001 (a guest network does not do it, since the remote must reach the TV). That is a design of its own, not built here.

It also reads the TV's system and version before pairing (the TV says them to anyone who asks), so the output shows which webOS the known flaws have to be compared with. The TV's own id comes in the same answer and is never kept or shown.

No third-party package is used, so there is no dependency to check for known flaws; what remains is Python itself (its `ssl` and `json` read what the TV sends), so run it on a Python version that still gets security fixes. The first line it prints is that version.

## Undo
Delete the folder `~/tv-remote-lg`. On the TV, Settings > Network > LG Connect Apps: Off closes the door this uses. Nothing else was changed.
