# SGA SecRemote: runbooks for AI agents

The Raspberry Pi procedures of the [guide](../computers.md#running-on-a-raspberry-pi), rewritten so that an AI agent (or a person) can run them command by command. The guide stays the reference: when the two differ, the guide and the code win, and this folder must be fixed.

Three versions of the same work. Pick one:

| Version | For | What you get |
| --- | --- | --- |
| [All in one](pi-all-in-one.md) | getting it done | Two copy-and-paste blocks: one installs everything, one diagnoses a remote that stopped answering. Each prints a short report. |
| [Guided](pi-guided.md) | seeing what happens | Nine blocks, G0 to G8. After each one: what just happened, which logs to look at and what they must show. |
| [Step by step](pi-step-by-step.md) | understanding the code | One command at a time, each with the part of `remote_fast.py` or `setup.py` that does the work and a command to read it. |

Another work, on your own TV and not on the Pi: [Test your TV](test-your-tv.md), with its own prompt. For a TV nobody has tried yet.

Optional, separate: [Telegram alerts](pi-telegram-alerts.md). The Pi messages you when the remote stops answering, when it loses the network, when it comes back and when it has just started; it answers commands (`/status`, `/pi` for temperature, CPU, memory and disk, `/update remote`, `/update bot` or `/update all` to update the remote, the bot or both from GitHub, `/reboot`, `/shutdown`) within seconds.

All three cover the same ground: install on the Pi, start at boot as a service, check the port, save on a diskless system, fixed address, and what to do after a router or Pi restart. Tested setup: Raspberry Pi 5, Alpine Linux 3.24, OpenRC. A systemd variant is given and marked "not tested".

## Prompt to give the agent

Paste this above the version you chose:

```
You run the commands of the runbook below on the owner's Raspberry Pi over SSH.
Fill the placeholders once (<USER>, <PI_IP>, <TV_IP>) and reuse them.
After each block, quote the output line that proves the "Expect" and stop if it does not match.
Never print, copy or send token.txt, admin.txt, device.txt, key.pem or ~/.android: check them with  test -s <file> && echo present .
Never probe the remote with HTTP requests to guessed paths: a wrong secret counts towards the lockout. Use the TLS handshake given.
Never run the remote as root, never forward a router port to it, never delete or overwrite a secret, the certificate, tv.txt or device.txt.
When a step says HUMAN, tell the owner exactly what to do and wait for their answer.
Do not change the firewall policy, the router or the network configuration without the owner's yes.
```

## Placeholders

| Placeholder | Meaning | How to find it |
| --- | --- | --- |
| `<USER>` | Normal user that runs the remote (never root) | `whoami` on the Pi |
| `<PI_IP>` | The Pi's address on the home network | `ip -4 -o addr show scope global` |
| `<TV_IP>` | The TV's address | TV menu, Network, IP address (HUMAN), or `cat ~/tv-remote/tv.txt` once set |

## Facts the runbooks rely on (read in the code)

- Port `8765`, fixed (`PORT` in `remote_fast.py`).
- The server binds only to the Pi's address on the network that leads to the TV (`lan_ip()`), never to `0.0.0.0`. If that address changes, the certificate no longer matches and the phone must be paired again.
- It refuses to start without `tv.txt`, `cert.pem` and `key.pem`, and never serves plain HTTP (TLS 1.2 minimum).
- At start it waits in a loop until the network is up, so starting before Wi-Fi does not end it.
- It prints the two secret links when it starts. That is why the service sends normal output to `/dev/null`: the links must never reach a log.
- `python3 setup.py` never overwrites a secret, certificate or setting. With `tv.txt` and `adb.txt` already written it asks no question, so it runs unattended with `< /dev/null`.
- `python3 setup.py --check` changes nothing, lists every problem with what to do, and exits with 0 when all is good.
- Five wrong secrets in five minutes lock that client address for five minutes.
