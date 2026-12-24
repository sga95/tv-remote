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

## Again, after an update of this branch

```bash
cd ~/tv-remote-lg && git pull && python -u webos.py
```

## With the TV's address typed by hand
Only if it says that more than one LG TV answers, or that none does while the TV is on. The address is on the TV: Settings > Network, the connection in use, advanced settings.

```bash
cd ~/tv-remote-lg && python -u webos.py <TV address>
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
| `NOT CONNECTED: no answer on 3001 or 3000.` | Followed by what it saw (ports, same range, LG TVs that answer) and one sentence on what to do. |
| `NOT CONNECTED: the TV said: 403 ...` | "Allow?" was refused on the TV. Run again and press OK. |
| `NOT CONNECTED: timed out` | Nobody pressed OK within 60 seconds. |

The output never holds the key, and of an address only its last number: it can be shared when asking for help.

## Undo
Delete the folder `~/tv-remote-lg`. On the TV, Settings > Network > LG Connect Apps: Off closes the door this uses. Nothing else was changed.
