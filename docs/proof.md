<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / Checked claims</sub>

# Checked claims

Each promise with the test behind it. Where there is no test, it says so.

Every promise of these pages, and the check behind it (`python test_remote_fast.py`). "Not tested" is stated plainly.

| Claim | Checked by | State |
| --- | --- | --- |
| Closed by default, the plain URL needs a paired device | closed-by-default and right-secret-without-cookie checks | tested |
| The song finder is off by default and the TV is not asked; only the owner switches it; on, only the app, its play state and the text it gives leave the TV, and nothing is kept | off-by-default, paired-phone-switch, owner-switch, question-filter, playing-app, nothing-plays, Android 13 state, odd-package, no-session and no-answer checks | tested |
| `install.cmd` installs two fixed programs with winget, downloads nothing of its own, needs no administrator, runs only `setup.py --install` and `--pair`, registers one task at this user's sign-in | checks on the file's text; `setup.py --install` runs the six steps without the question about the way and without starting the remote | the file is checked; **not yet run on a real Windows computer** |
| Nothing comes from outside without a line in [Dogana](outside-code.md): no package, no action from outside, no line that installs by name, every download with its SHA-256, and the names that cannot be frozen listed | the code from outside checks, which compare that page with the workflows, the build scripts and the guides | tested |
| While the [security stop](security.md#the-security-stop) is on the page is the service page, nothing is sent to the TV and the open links are closed, on Android TV and on LG; it ends without a restart | service page, refused parts and taps, stranger, no-program-started, closed-links, left-alone and open-again checks, the same on the LG stand-in; the real program with a stand-in adb and Telegram, on 2026-12-27. Not yet tried on the owner's TV | tested |
| Pairing cookie: only its hash is stored, a forged cookie is refused | stored-hash and forged-cookie checks | tested |
| Cookie is `Secure`, `HttpOnly`, `SameSite=Strict`, 90 days | cookie flags check | tested |
| The server refuses a pairing older than 90 days; a `device.txt` line from an older version counts from the first start after the update | pairing-time, ended-pairing, pairing-again and old-file checks | tested |
| The remote offers only what the TV reports (installed apps, sound settings, Android level); an unreadable answer hides nothing | recorded answers of two TVs and an unreadable one | tested |
| Each switch does what it says on Android TV 12, 13, 14 and 16 | `virtual_tv.py check` on Google's emulators, before every release; saved answers replayed on every change | tested, on emulators |
| On an LG TV (webOS) the keys, the apps, the volume and typing work | the owner, by hand, on one LG of 2016 with webOS 3.4.3 | tested by hand, on one TV |
| It works on TVs of other makers | none (one TV available; the virtual TVs carry no maker's parts) | not tested |
| Commands only from fixed tables, volume steps and privacy switches included | allowlist, `snd/Evil`, volume step and privacy switch checks | tested |
| Keyboard text: letters, digits and spaces only, 1 to 40, paired device only, never recorded | 18 refused texts (quotes, `;`, `$`, `&`, `\|`, `\`, backtick, `%`, `/`, newline, tab, accents, 41 letters, empty) send nothing; a typed word is not in the records, counters, owner panel or files | tested |
| On Prime Video the text goes as Prime's search link, the same letters, digits and spaces, only while Prime is on screen | app-on-screen, link-refused-on-another-app, link-with-+, bad-text-before-asking, pairing and typed-word-not-kept checks; seen in a phone browser with Prime and Netflix on screen | tested; the link tried by hand on the tested TV, **not yet run with the remote on the Pi** |
| The Optimize panel shows numbers parsed from the TV's answer; the clean-up is one fixed command | recorded-answer, unreadable-answer and fixed-command checks | tested |
| The Known flaws panel marks a way in CLOSED or NOT PRESENT only on what the TV reports (Bluetooth off, no NFC reader), never network debugging, and puts every flaw from a distance in exactly one way | classification checks with Bluetooth and NFC off, on and not reported | tested |
| Clean restart is one fixed command; a TV that stopped answering is connected again | fixed-command and reconnect checks | tested |
| After a clean restart the page reports what became more exposed | none (run once by hand on the tested TV: nothing changed, reported as such) | not tested |
| The list of missing fixes counts only later bulletins and only the TV's Android version; without the list file nothing is claimed | missing-fixes checks | tested |
| Every entry of `cve_data.json` matches the official bulletins | none (taken mechanically from the bulletin tables by `make_cve_data.py`) | not tested |
| Optimize makes the TV faster | none (measured once by hand: 146 MB of storage freed, memory unchanged) | not tested |
| The security panel shows what the TV reports; its switches are fixed commands | recorded-answer, unreadable-answer and fixed-table checks | tested |
| Trusting an app is for the owner only, takes only a name the last check showed and sends nothing to the TV | owner-only, unknown-name, bad-name and nothing-sent checks | tested |
| The check says `CHECK` when the TV has turned Free My TV off (disabled or suspended), never `ok` | on, disabled, suspended and not-installed answers | tested |
| The VPN line finds the VPN app on a real TV | none (recorded answers only; no TV with a VPN available) | not tested |
| The ad limit request changes what apps do on a TV with Google | none; the setting is documented for Fire TV only | not tested, probably not |
| The privacy panel shows what the TV reports, never a guessed state | recorded-answer and unreadable-answer checks | tested |
| A privacy block really silences the microphone or blanks the camera | none (Android's own enforcement; the TV stores and reports the block) | not tested |
| Status panel for the owner only | status panel check | tested |
| Private-range clients only | non-LAN client check | tested |
| Five wrong secrets lock the address for every secret, QR code and ticket included, and of wrong secrets sent at the same moment only five are tried; only the owner secret on a paired phone still gets in | lockout checks, 40 wrong secrets at once (5 looked at), a locked ticket | tested |
| Wrong secrets sent by another web page are refused but counted apart: they never lock out the remote page, a bookmark or a typed address on that phone | six kinds of marks (`Sec-Fetch-Site` cross-site and same-site, other `Origin`s, `null`), then the plain remote, a key and the volume from the same address | tested |
| `token.txt`, `admin.txt`, `device.txt`, `pair.txt` and `key.pem` are readable by their user only (Mac, Linux, Raspberry Pi), and an older secret or key readable by all is closed at the start | file-rights checks, `setup.py`'s certificate step with an openssl that leaves the key open | tested |
| `setup.py` makes secrets of 9 words from a list of 139 (64 bits), which the server and the apps' pairing link accept | word count, bits, shape and length checks | tested |
| `setup.py --pair` shows the certificate's SHA-256 fingerprint, to compare before accepting the browser's warning | fingerprint check against a known certificate | tested |
| A TV found at a new address is only offered on the owner page, never followed by the remote itself; two addresses with the same identity offer nothing | move checks: offered not followed, plain remote not told, owner only | tested |
| A key never arrives late: it waits at most 1 s, is dropped after a 3 s connect, and a stalled link is closed after 2 s | slow-tap, slow-connect and stalled-shell checks | tested |
| The encrypted handshake runs in each connection's own thread | a check on the file's text | the file is checked; not timed |
| Requests and secrets are never logged | log check | tested |
| No third-party package: every script of the project imports only Python's standard library, so there is nothing to install with pip and no package name that could be invented or squatted | standard-library check over every `.py` file (Python 3.10 or later) | tested |
| No way to call out except adb to the TV (code) | import list, no dynamic code, only adb/tasklist/netstat and the project's own `precheck.py --tvs` started, only the TV address dialled, tripwire at run time | tested, see limits below |
| The page cannot load from or send to anywhere else; strict headers | page checks and exact CSP check | tested |
| The page holds no link, except one on the owner page: **Open in the app**, a `sga95-tvremote://` address (on Android an `intent://` address that names the app and falls back to the plain remote) built from the server's own address, a one-time ticket and the plain secret, never from the request and never with the owner secret | exact-link, one-link and no-`Host` checks | tested |
| The ticket in that link pairs one app once, only from the address the owner page was sent to, within 10 minutes, by GET only, and opens nothing else | ticket checks: once, other address, ended, replaced, POST, `/vol`, `/stats`, locked address, the answer holds no secret, the next request on the same connection, the count and the record on the owner panel, other addresses, the lock | tested |
| The apps accept only the paired certificate and only the remote's address | link self-checks run at every build (`android/test/LinkTest.java`, `ios/SelfTest.swift`); the rest is read in the code | built; one pairing tried on one iPhone, the refusals not tried on a phone; Android not tested on a phone |
| In real use, the remote and adb talk only to the phone and the TV | ten-minute traffic capture on the machine that runs it, release 1.2.0 ([result](proofs/capture-2026-11-18.md)) | measured once, see limits below |
| On the Raspberry Pi setup, the remote's user cannot send anything except to its clients and the TV | firewall rule by socket owner, with one deliberate attempt refused and counted ([result](proofs/outbound-rule-2026-11-18.md)) | tested once on one machine, see limits there |
| On the tested TV, a preinstalled app (`com.mediatek.tv.factory`) turns Bluetooth on again after the TV restarts (twelve nights out of twenty-three, 6 to 28 December), and the TV refuses Android's Bluetooth ban over adb | the TV's own enable log, the app's package record and one refused `pm set-user-restriction` ([result](proofs/bluetooth-2026-12-14.md)) | seen on one TV; why the TV does it is not confirmed |
| Permissions taken away with Revoke all permissions stay away when another app is turned off and on (Android 13 and later) | pressed on six virtual TVs at every release ([result](proofs/comes-back-2026-12-28.md)) | tested on virtual TVs; not on a real one. On Android 12 the microphone can come back |
| TLS mandatory, never plain HTTP, TLS 1.2 minimum | none | not tested |
| Binds to the LAN address only, exclusive port | none | not tested |
| Secrets compared in constant time | none (read in the code: `hmac.compare_digest`) | not tested |
| Traffic watch reports outbound connections | none | not tested |

What the "stays local" checks show: this version of the file holds no way to call out except adb to the TV, and any change that adds one turns the test red until a person reviews it. What they do not show: a tripwire is not a defence against an author who hides code on purpose, and it says nothing about what adb (a Google program), Windows or the TV do on their own. `script-src 'unsafe-inline'` stays because the page is one self-contained file; the page is safe from injected script because nothing a visitor types is ever written into it.

## Measured: what it talks to

The checks above read the code. This one watches the wire. On 18 November 2026 everything sent and received by the machine running release 1.2.0 was recorded for ten minutes of normal use from a phone: 14,560 packets, none lost.

| Who | Talked to | Packets |
| --- | --- | ---: |
| The remote | the phone (HTTPS on its port) | 1,476 |
| adb, started by the remote | the TV | 12,804 |
| The machine's clock | one public time server (NTP) | 8 |
| Other home devices and the router | broadcast chatter the machine only overheard | 264 |
| The computer that ran the capture | the machine (SSH) | 8 |

Nothing from the remote or adb went to the internet. The only address outside the home was the time server that keeps the machine's clock right. Full table, method, file fingerprints and how to repeat it: [docs/proofs/capture-2026-11-18.md](proofs/capture-2026-11-18.md).

What it shows: those ten minutes, that version. What it does not show: other moments or versions, the content of the packets (only endpoints and sizes were read; the remote's traffic is encrypted), or what the TV and the phone send to the internet on their own, which never passes through the remote. The capture ran on the machine itself; one taken from the router would be stronger. Addresses and device names are replaced by roles, and the raw file stays offline.

## Enforced: what it cannot talk to

A capture shows ten minutes. On the Raspberry Pi setup a firewall rule covers the rest of the time: the user that runs the remote and adb may answer its clients and talk to the TV, and every other packet it sends is refused and counted. Tested on 18 November 2026: a deliberate download from a public address as that user timed out and the counter went from 0 to 5 packets, while the rest of the machine (updates, name lookups, clock) kept working and the remote kept answering the phone. The four lines, the full test and the limits: [docs/proofs/outbound-rule-2026-11-18.md](proofs/outbound-rule-2026-11-18.md). It applies only where the rule is loaded; this guide has no equivalent for Windows yet.

## Run the checks yourself

```
python test_remote_fast.py
```

Covers closed-by-default, pairing, forged cookie, allowlisted keys only, number pad, volume steps (fixed table, at most 5, level read by a paired device only), privacy switches, revoke all and report (fixed table, no app name built by the server, parsed from the TV's answer, paired device only), security switches and report (fixed table, parsed from the TV's answer, paired device only), trusted apps (owner only, only names from the last check, nothing sent to the TV), optimize (fixed command, numbers parsed from the TV's answer, paired device only), owner-only status, non-LAN clients, lockout for every secret and the paired owner's way in, wrong secrets sent at once or from other web pages, pairings ended after 90 days, ASCII-only page.
