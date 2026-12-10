# Changelog

## Unreleased

- Asked by the maintainer: Telegram bot commands from the Pi. `/status` answers with a card: service, port 8765, network, Pi address against the certificate, TV reachable, version, certificate end date, uptime, temperature, free memory. The watch also alerts when the Pi's address no longer matches the certificate (the cause of "the phone cannot connect" after a router restart). Long polling, outbound only; other chats and messages older than 5 minutes are ignored; no command changes anything. Runbook: [docs/agents/pi-telegram-alerts.md](docs/agents/pi-telegram-alerts.md). Checks: scripts run against stand-in commands (owner's /status answered, another chat and an old message ignored, `/help@bot` understood). Not yet run on the Pi.
- Daily reminders and release news on Telegram (09:07): the iPhone app (free Apple ID, 7 days; `/iphone` records the import day) from day 5, the remote's certificate 30 days before it ends, a new stable release of the remote (compared with `version.txt`) and of Free My TV (once per version). State in `/etc/tv-alerts`, committed with lbu only when it is the only unsaved change. Checks: against stand-in commands and a 10-day test certificate (reminder sent, release announced once, Free My TV first run silent, bad `/iphone` date refused).

- Asked by the maintainer: Telegram alerts from the Pi. New runbook [docs/agents/pi-telegram-alerts.md](docs/agents/pi-telegram-alerts.md): a cron watch every 2 minutes sends a message when the remote stops answering (service stopped, port 8765 closed, no route, router not answering), when it is back with how long it was down, and once per boot. No change to the remote's code; nothing secret is sent. Checks: the watch run against stand-in commands (start, service down and back, Wi-Fi drop reported when it ends). Not yet run on the Pi.

## 2.1.2 (2026-12-09)
Keyboard: Clear empties the TV's field even when the TV missed some erases. Security panel: a VPN line, trusted apps, and a `?` next to each switch that says what it does.

- Asked by the maintainer: one release for the fix and the new features, numbered 2.1.2 (2.0.2 was never published).

Keyboard (the fix):

- Reported by the maintainer with 2.0.1: after typing "Jurassic park", **Clear** left "Ju" in the TV's search field. Clear sent as many erases as the page had typed (13, in one command); the TV acted on 11. Then the page counted the field as empty, so a second Clear sent nothing and the phone had no way to erase the rest.
- Now Clear always sends 40 erases (the most the page can type, `TYPE_MAX`), every time. An erase in an empty field does nothing in the usual Android apps, so the extra ones are harmless; letters the TV missed go too, and a second tap works.
- Not known yet: why the TV missed two. Likely a TV busy refreshing its results while the erases arrive; but "Ju" is also how the page sends a word typed with a short pause after two letters (it sends what changed 0.4 s after the last letter), and the first letters may land differently on some TVs (for example, opening the full search screen). If Clear leaves letters again with 2.1.2, that is the next thing to look at.
- Checks: a test that Clear sends `del/40` and resets what the page counts as typed. In Chromium, typing "Ju", then "rassic park", then Clear twice sends `type/Ju`, `type/rassic park`, `del/40`, `del/40` (2.0.1 sent `del/13` and then nothing). Not yet tried on the TV.

Security panel: VPN line and trusted apps:

- Asked by the maintainer: someone who uses a VPN on the TV, or other apps that need this kind of access, should be able to set an exception, with the page guiding them. A VPN app sees all the traffic of the TV, so the check now has a line for it: the app set as "always-on VPN" (and whether the TV blocks traffic outside it) and the app behind each VPN connected now, by the owner user id Android gives in `dumpsys connectivity` (Android 11 and newer).
- On the owner page, under the check, one `Trust: <app>` button for each app the check names, with a short note on when to use it. A trusted app counts as `ok` and is named apart; another app on the same line still makes it `CHECK`. Trusting changes nothing on the TV. The names are kept in `trusted.txt` next to the remote; only a name the last check showed can be added, at most 100; each change is recorded in the owner panel. A paired phone has no buttons.
- Checks: VPN parsing (connected VPN by user id, always-on with lockdown, an answer that is not a package name is ignored, a VPN over Wi-Fi that Android describes as `WIFI|VPN`); trust and untrust for the owner only, a name the check did not show, a bad name and an empty one refused, the file written, the record kept, nothing sent to the TV; the buttons on the owner page only. In Chromium, against a stand-in server: the VPN line reads `CHECK`, a tap on `Trust: <app>` turns it to `ok ... trusted by the owner`, a second tap takes it back, no page error. Not yet tried on a TV with a VPN.

The `?` next to each switch:

- Asked by the maintainer: a question mark next to Cast, Ad personalisation and the other switches that explains what each one does. The Privacy panel (Microphone, Camera) and the Security panel (Cast, Ad personalisation, Unused services, Key expiry, Bluetooth) now have a `?` next to each switch, and so do the buttons Revoke all permissions, Optimize now and Clean restart (asked by the maintainer after the first seven); a tap shows under the row what it does and what it costs, a second tap hides it. The texts are written in the page and follow these notes and the README; nothing is asked of the TV and the switch is not pressed. The note above the trust buttons now uses the same small grey text.
- Checks: each of the seven switches and three buttons has its `?` and its text, on the owner page and on a paired phone's page, with one help line under each row. In Chromium: the `?` of Cast shows its text under the Security row, the `?` of Bluetooth replaces it and a second tap hides it, the `?` of Microphone shows under the Privacy row; no request is sent, the page stays 390 pixels wide, no page error.

## 2.0.1 (2026-12-09)
The page gets the remote's icon on the home screen; the self-check passes inside the download.

- Asked by the maintainer, as the way for everyone on the iPhone (no Apple ID, no Apple review): the page carries the app's own picture as its home-screen icon (180 x 180, drawn by `ios/mkicon.py`, the same as the iPhone app), inside the page itself, so the phone asks the remote for no file. Before, the home screen showed a shot of the page. On the iPhone the page already opened full screen from the home screen. The security rules of the page allow pictures written in the page (`img-src data:`) and nothing else new. Expected but not measured: a browser that finds no icon in a page may ask `/favicon.ico` or `/apple-touch-icon.png`, which the remote counts as a wrong secret; now it has no reason to.
- Fixed: the self-check that `setup.py` runs in the download (step 6, and the last line `install.cmd` shows there) stopped with an error since 1.4.0-beta.6, because two checks read `make_package.py`, which is not in the download. They now run only in the repository, and the Release workflow runs the self-check again inside the zip before publishing, so a check that needs a repository file cannot ship again.
- README: the phone step says the page gets the icon; the app's advantages no longer list the icon, and keep "no address bar" for Android only.
- Checks: the icon in both pages, once, as the only data in the page; a 180 x 180 PNG; identical to `ios/mkicon.py 180` (a changed icon fails the test, tried). In Chromium the icon is read and the page's security rules do not block it. The self-check passes inside a zip built here. Not yet seen on a phone's home screen.

## 2026-12-09 (README: the quick way and the iPhone app, click by click)
- Asked by the maintainer: links and steps nobody can get wrong. "The quick way (Windows)" is now three parts (TV, computer, phone) with one action per line, the exact words Windows, the TV and `install.cmd` show, and a direct link to the latest release; the iPhone steps with iloader now have their links (iTunes from Apple, iloader's release page, the latest release) and one action per line, and say in bold before the first step that they need an Apple ID (iloader signs in with it), with the page on the home screen as the way without one. Asked by the maintainer after a check of iloader's code (2.4.4, with its sign-in library isideload 0.6.0): a "Protect your account" list (a second Apple ID made only for this, iloader only from its official places, "Save Credentials" off, and what leaves the computer: the password never as such, the helper server of a third person never the email, the password or the codes), and iTunes for Windows as iloader's own guide says instead of "not from the Microsoft Store". The same guide, with direct links to the 2.0.0 files, is for the notes of release 2.0.0 (the maintainer pastes it there: this session cannot edit releases).
- Not checked from here: the links to apple.com and to iloader's release page (this session cannot open those sites), and the steps themselves on a real Windows computer.

## 2.0.0 (2026-12-09)
Stable: the quick way on Windows (install.cmd), and the iPhone app 1.0.0 attached to the release.

- Asked by the maintainer: this release becomes the latest one in place of 1.3.0, so the guide (which downloads from the latest release) gives the new remote, `install.cmd` and the iPhone app. It holds everything of the 2.0.0 betas below. Published stable before the weeks of daily use the README asks for: the maintainer runs the 2.0.0 betas on a Raspberry Pi and an iPhone, and `install.cmd` has not run on a real Windows computer yet.
- The iPhone app 1.0.0 (`TVRemote-1.0.0-unsigned.ipa`, the same file as the app build 1.0.0) is attached to this release, with its SHA-256 in the release notes, for iloader or SideStore.
- Asked by the maintainer: make it simple for people without a Raspberry Pi, before the stable release.
- New `install.cmd` in the download, for a Windows computer that stays on. Double-click it in the unzipped folder: it installs what is missing (Python, Android platform-tools, Git for Windows) with winget, the installer that comes with Windows, then asks to be run again; the second time it runs the guided setup (`setup.py --install`), registers the task "TV Remote" that starts the remote at every sign-in without administrator rights, starts it, and shows the QR code for the phone (`setup.py --pair`). Run again, it keeps everything and shows a new QR code. It is plain text and does only what its first lines say: no download of its own, no other setting.
- `make_package.py` keeps the Windows line ends of `.cmd` files (it turns every other text file to plain line ends): `cmd.exe` misreads a batch file without them.
- `setup.py --install`: the all-in-one way without the question about the way and without starting the remote at the end. The tip at the end of the setup on Windows now points to `install.cmd` for the start at sign-in.
- README: "The quick way (Windows)" in four steps before the step by step guide (renamed "Get it running, step by step"), and for the iPhone "The simple way: iloader, from a computer" in six steps, with the 7-day renewal; SideStore stays as the other way.
- Checks: tests on the text of `install.cmd` (ASCII, Windows line ends, three fixed winget programs, no download, no administrator, one task, only `--install` and `--pair`) and on `setup.py --install` (six steps, no question, no start, stops without a certificate). **Not yet run on a real Windows computer**: no Windows here.

## 2.0.0-beta.3 (2026-12-09)
Known flaws: brighter colours.

- Asked by the maintainer: the colours of the Known flaws panel were hard to see in Brave on the iPhone (the green looked grey at night). The marks now use brighter colours: green `#3ddc84`, yellow `#ffc93c`, red `#ff5c5c` (were `#8fb59a`, `#e6c07b`, `#ff8a80`). Only the panel changes; checked in Chromium on a phone-sized screen, not yet seen on the phone.
- Reported by the maintainer with remote 2.0.0-beta.2 (README only): the second tap on **Open in the app** after coming back to the owner page worked, with no wrong secret in the owner panel. Brave on the iPhone still shows its own message "cannot open the page because the address is invalid" at each tap, even when the app opens; the README says to press OK. Not explained: the link is a plain one, and Safari was not tried.
- Pre-release, like the betas before: not yet used by the maintainer in daily life.

## 2.0.0-beta.2 (2026-12-09)
Open in the app: a new link when you come back to the owner page.

- Asked by the maintainer after a night of tries on the iPhone: tapping **Open in the app** a second time sent a link already used, which the remote counted as a wrong secret (4 in the owner panel's records, 5 in 5 minutes lock the phone out for 5 minutes).
- Now, when the owner page comes back on the screen, it asks the remote for a new link (`/<owner secret>/applink`, owner only) and puts it in place of the old one. The new ticket replaces the one before, like a reload of the page. It asks only when the page comes back, never while it is on the screen, so a ticket the app is about to use is not replaced under it.
- Not changed: a used or replaced link still counts as a wrong secret, the ticket still lasts 10 minutes, and a page left on the screen longer than that still needs a reload.
- Found in the same records, not explained yet: twice the plain remote was asked from the phone without an accepted pairing cookie, a few minutes after the app worked. The Pi was not restarted and keeps 9 pairings (the limit is 10); whether the app lost its cookie or the request came from the browser is still to be tried.
- Checks: tests for the new link (owner only, a ticket never gets one, the new one works and the one before stops) and that the page changes no other link. In Chromium: the page asks once when it comes back, never while hidden, and puts the new link in place. Not yet tried on a phone.
- Pre-release, like the betas before: not yet used by the maintainer in daily life.

## 2026-12-09 (2.0.0-beta tried on the Pi and the iPhone)
- README only, no code. Reported by the maintainer: the Raspberry Pi runs 2.0.0-beta (updated with the update script). iPhone app 1.0.0, installed with iloader over 0.1.4: the name "SGA SecRemote" shows whole under the icon (not shortened), the pairing was kept, and the Known flaws panel shows NFC as NOT PRESENT. Not reported yet: the keys from the app.

## 2.0.0-beta (2026-12-09)
New name: SGA SecRemote. The version jumps to 2.0.0 with the name, and the phone apps to 1.0.0 (asked by the maintainer); it stays a pre-release.

- Asked by the maintainer: the project is now called **SGA SecRemote** where a person reads the name: the title of the README and of the page, the two headings of `setup.py`, the name under the app icon on iPhone and Android, the iPhone local network text and the title of the agents' runbooks.
- Kept on purpose: the repository name, the download `tv-remote-<version>.zip` and its folder, file names, the Windows scheduled task "TV Remote", the OpenRC and systemd service and its description, the Android package and iPhone bundle identifiers and the `sga95-tvremote` link. Changing them would make every install, runbook and pairing start again; an app with a new identifier would also lose its saved pairing.
- On the phone: the new name shows with app builds 1.0.0 (iPhone and Android). iOS may shorten a long name under the icon with an ellipsis; not yet seen on the phone.
- Checks: all tests pass; the iPhone and Android apps are built by the workflows of this pull request.
- Pre-release, like the betas before: `releases/latest` stays 1.3.0 until 2.0.0 has been used daily for weeks.

## 1.4.0-beta.10 (2026-12-09)
Known flaws panel: who closed each way (solved by this app, reduced by this app, not present).

- Asked by the maintainer: in the Known flaws panel, write "solved by this app" in green and "reduced by this app" in yellow.
- Bluetooth is marked **SOLVED BY THIS APP** (green) when it is off and the Bluetooth switch of the Security panel turned it off (the kept choice in `choices.txt`); off for another reason it stays **CLOSED** (green), on it is OPEN. The flaws that need an app on the TV are **REDUCED BY THIS APP** (yellow). NFC on a TV without a reader is marked **NOT PRESENT** (green) instead of CLOSED (asked by the maintainer: "NOT PRESENT instead of closed"): there is no reader to close, and nothing is credited to this app. Open and undetermined ways are never credited to the app.
- Each line now shows the way, its mark on a second line, and the number; the counts at the top use the same labels.
- Checks: tests for who closed each way (switch used, Bluetooth off on the TV, switch used but Bluetooth on again, NFC not present, open ways). In Chromium on a phone-sized screen with the tested TV's numbers: SOLVED BY THIS APP 2, NOT PRESENT 3, OPEN 7, ? 3, REDUCED BY THIS APP 316. Not yet seen on a real phone.
- Reported by the maintainer (README only, no code): the Raspberry Pi was updated to 1.4.0-beta.9 with the update script and works; iPhone test build 0.1.4, installed with iloader over 0.1.3, shows the new icon and the opening animation, and kept its pairing (no new pairing needed after the update). Not reported yet: the keys and the Known flaws panel on the phone.
- Pre-release, like the other betas: not yet used by the maintainer in daily life.

## 2026-12-09 (phone apps: new icon, opening animation on iPhone)
- Asked by the maintainer: an icon of a TV that does not watch, and on the iPhone an opening animation where the TV closes its eye. Android icon too.
- iPhone: `ios/mkicon.py` draws the purple neon icon; new `ios/Intro.swift` plays the animation once when the app opens (the eye closes at 0.45 s, the picture fades out at 1.25 s), a tap skips it, and it is not shown when the phone is set to reduce motion. `build.sh` compiles the new file.
- Android: the adaptive icon is redrawn as vector files (foreground, background with a soft glow, and a single-colour version for themed icons).
- The apps keep their identity (same bundle and package id), so an installed app is updated in place: the pairing should stay. To be tried with the next iPhone test build (0.1.4) installed over 0.1.3.
- Checks: the icon and the animation were drawn and looked at frame by frame on this computer. The Swift and Android code is compiled for the first time by the workflows of this pull request. Not yet seen on a phone.

## 1.4.0-beta.9 (2026-12-09)
Known flaws panel: what this remote closes, and what it does not.

- Asked by the maintainer: make the known flaws easier to see, and mark which ones this project's setup avoids.
- New **Known flaws** panel in the settings, between Security and Optimize. It shows what was at the bottom of the Optimize panel: the age of the security patch, the known Android fixes the TV lacks and the parts still updated through the store. The Optimize panel keeps memory, storage and time on.
- The flaws usable from a distance (RCE) are grouped by the way they reach the TV, and each way is marked, open ones first, in colour: **CLOSED** (green) when the TV reports that way shut now (no NFC reader; Bluetooth off, which the Security panel switch keeps off after restarts), **OPEN** (red) for network debugging (this remote needs it), Wi-Fi and content that apps open, **?** when the bulletin or the TV does not say, and **REDUCED** (yellow) for the privilege, data and crash flaws, which need an app already on the TV (counted, not listed). At the top, one count per mark (`OPEN 7`, `? 3`, `CLOSED 5`); then one line per way with its number, and an arrow that opens the reason and the CVE numbers (asked by the maintainer: "more readable, arrows to open details, a number next to each"). An opened line stays open when the panel is read again. Checked on the tested TV's numbers (Android 14, patch 2025-07, Bluetooth off): 15 from a distance, 5 closed now, 7 open, 3 not determined.
- Written plainly on purpose: the earlier text said a network-debugging flaw needs "a paired key". The bulletins do not state that, and it could not be checked here, so that way is now marked open.
- Server: the read-only question of the panel also asks `pm has-feature android.hardware.nfc`; `shield()` sorts the flaws and marks each way. The page builds the coloured lines from text nodes only, and the two panels share one question to the TV.
- README: the panel, a table of each way with its mark and why, and in "Running on a Raspberry Pi" why the TV should keep a fixed address there (the outbound rule lets the remote talk only to the TV, so following a TV to a new address cannot work on the Pi).
- Checks: tests for every mark with Bluetooth and NFC off, on and not reported, network debugging never closed, every flaw in exactly one way, and nothing claimed without the list. In Chromium on a phone-sized screen with the tested TV's numbers: the colours, the order, one question to the TV per load. Not yet seen on a real phone.
- Pre-release, like the other betas: not yet used by the maintainer in daily life.

## 1.4.0-beta.8 (2026-12-09)
Easier install: check first, the TV found by name, the phone paired with a QR code, Mac and Linux guides, addresses that change.

- Asked by the maintainer: make installing easy for people who do not know what they are doing, keep privacy and security at the maximum, and cover Windows, macOS and Linux with the iPhone.
- **The setup finds the TV.** Step 3 of `setup.py` runs `precheck.py --tvs` (it only looks) and offers the devices with network debugging on by name and model, for example "1. Living room (...), address ending ...50": Enter picks it. Only home-network addresses are offered; typing the address still works, and a setup run by a script (no terminal) asks nothing new.
- **The phone is paired with a QR code.** `python setup.py --pair` draws a QR code in the terminal (black on white whatever the terminal colours; Windows 10 and later included). It holds a new random code (128 bits) that works once, for 10 minutes, as a plain page request from the home network: it leads to the owner page, which pairs the phone as before. The computer keeps only the code's SHA-256 and its end time in `pair.txt` (mode 600), and the remote empties that file as soon as the code is used or expired, so a photo of the screen taken later opens nothing. A wrong code does not use it up and counts towards the lockout like any wrong secret; a POST or a longer address cannot take it. Each use is listed in the owner panel. At the end of the first setup it offers to start the remote and show the code in the same window. The remote also says, at start, when no phone is paired yet. The QR code is written for this project from the QR standard (byte mode, level M, versions 1 to 10), standard library only.
- **macOS.** Setup finds adb in the home folder and in Homebrew's places, says where to get it on each system, and names the command `python3` outside Windows. The certificate is made with a small config file when `openssl req -addext` is not known (older OpenSSL, LibreSSL of macOS), and its address is read with `-text`, which every version knows. README: "Running on a Mac" (Python and platform-tools, the two macOS questions to allow, `caffeinate` to keep it awake, start at login with a LaunchAgent whose output goes nowhere) and "Running on Linux"; "Will it work for me?" lists Mac and Linux as expected to work. Not yet tried on a real Mac.
- README Step 5 to 7 now describe the TV found by name and the QR code.
- Checks: 101 QR codes of every size from 1 to 213 bytes, and the code printed by `setup.py --pair` read back from the terminal output, decoded by an independent reader (jsQR, used only for this test, not part of the project). End to end with the real server on this computer: the code opened the owner page (redirect), the owner page paired the browser (cookie), a second use answered 404 and `pair.txt` was emptied. Suite: the code works once, in time, only as a GET of the bare address, a wrong code leaves it, only its hash is saved, the file is readable by its user only, only home-network TVs are offered, and the text drawing shows every module. Four deliberate breaks (no erase, no expiry, POST accepted, plain code saved) each made the suite fail. The interactive setup was driven in a pseudo-terminal with a stand-in TV finder. Not yet tried with a real phone camera, a real TV, or on a Mac.

### All-in-one or by hand, and addresses that change (same day)
- Asked by the maintainer: the automatic way is the all-in-one setup; people can still type the TV address themselves as before; addresses given by DHCP can change.
- `python setup.py` now asks first: **1. All-in-one** (recommended: finds the TV, ends with the QR code) or **2. Manual** (the TV address is typed, each step is chosen, nothing is started by itself); `--manual` goes straight to the second. A setup run by a script asks nothing new.
- **The TV is followed.** The setup can remember the TV: `tv_id.txt` holds only the SHA-256 of its Google Cast identity. When the TV stops answering for 90 seconds, the remote runs `precheck.py --tvs` once, and again every 10 minutes while the TV is missing, and moves to the address of the TV with the same identity only; it never tries other devices, so none of them shows an "Allow debugging?" box. The move is listed in the owner panel. This is the one new program the remote may start besides adb, tasklist and netstat: the started-programs check allows exactly `precheck.py --tvs` from the remote's own folder, chosen because it only listens for answers on the home network.
- **The computer's address** stays tied to the certificate and the pairing, on purpose. The setup's messages and README "When addresses change" say what to do (new certificate, pair again) and how to avoid it (DHCP reservation in the router).
- Checks: tests for the identity match (same, other, missing, a TV without identity), the move (address, file, panel record) and the timing (first look after the third missing check, then every twentieth), the identity saved only as a hash, and both setup ways driven in a pseudo-terminal. Not yet tried with a real router changing a real TV's address.

### Check before the download (same day)
- Asked by the maintainer: installing should be simple, and nothing should be downloaded when the prerequisites do not match. New `precheck.py`, a small standard-library script that runs **before** the remote is downloaded. It looks at this computer (system, Python, clock, free space, port 8765), the home network (an IPv4 home address, no VPN taking all traffic) and the TVs on it: Google Cast devices by name and model (mDNS, as a phone finds a TV to cast to), Samsung, LG, Roku and VIDAA TVs by their UPnP answer (they have no adb), and network debugging (port 5555) on the home network. It ends with `READY` (exit 0) or `NOT READY` with what to fix first (exit 1): then the remote is not downloaded yet.
- It only looks: it changes nothing, opens no file, starts no program and downloads nothing; its multicast questions have TTL 1 and never pass the home router. Addresses are printed by their last number only, so the output can be shared when asking for help.
- The release now also publishes `precheck.py` on its own, with its SHA-256 in the release notes. README: Step 3 starts with the check, "Will it work for me?" and "Read the code" name it. It is also in the download.
- Checks: tests for the answer readers (a Cast answer with compressed names; cut answers, an empty one and a pointer loop are refused; Samsung, LG and Roku told apart only by the SERVER line) and for the verdict in five cases (ready; debugging off; only a TV without adb; no TV; a VPN), and that the script imports nothing that downloads, writes or starts programs. The port scan and the multicast question were run against a fake TV on the loopback address. Not yet run on a real home network.
- Pre-release, like the other betas: not yet used by the maintainer in daily life.

## 1.4.0-beta.7 (2026-12-09)
- New keyboard, asked by the maintainer: "anonymous, and easy to move around while typing". The keyboard key, next to Menu, opens a field at the top of the screen; type on the phone and the search field on the TV follows (0.4 s after you stop, only what changed is sent: letters erased, then letters typed, in order). The panel has the arrows, OK and Back to move around the results without closing the phone's keyboard, plus **Search** (Enter), **Clear** and **Done**.
- Server: `POST /type/<text>` and `/del/<1..40>`, plus `Enter` in the key table. The typed text is the one command with something from the phone in it, so it must match `[A-Za-z0-9 ]{1,40}` in full; a space travels as `%s` for `input text`. The safety rules at the top of `remote_fast.py` and the README say so.
- Anonymous: the remote keeps no trace of the text (no record, counter, file or owner panel line); the page stores nothing, empties the field when the panel closes or leaves the screen, and turns off autocomplete, autocorrect and spellcheck. Out of the remote's reach, and said in the README: the phone's keyboard may learn words, and the TV app sees the search.
- Checks: tests for the text that gets through, 18 refused texts that send nothing, the erase table, a paired device needed, Enter, a typed word found nowhere afterwards, and the page settings; six deliberate breaks of the new code each turned the tests red. In Chromium on a simulated phone: accents made plain and `!` left out, requests in order, the focus kept in the field after the arrows, Clear erases what was typed, Done and leaving the screen empty the field, nothing in storage; the four layouts looked at. Not tried on a phone or with the TV's apps.
- Pre-release, like the other betas: not yet used by the maintainer in daily life.

## 1.4.0-beta.6 (2026-12-08)
- Asked by the maintainer: people should see how a gesture is done. Under Settings, Gestures, a small **? How can I do it?** opens four short looping drawings, one per touchpad gesture: swipe (one step), tap (OK), hold (keeps scrolling) and flick to jump 5. Each shows the finger on the touchpad and what the TV does. They are drawn by the page itself (inline SVG, no file to fetch) and stand still on a phone set to reduce motion.
- The same four drawings are in the README, touchpad section, from `docs/gestures/` (allowlisted in `.gitignore` and added to the download). A test keeps the files equal to the page's drawings.
- The help names the README section on GitHub in plain text, not as a link: the page still holds no outside address (one of its tested safety rules), and the phone apps drop any link to another address anyway.
- Checks: all tests pass; the drawings were looked at frame by frame and the page in Chromium on a phone-sized screen, with the page's own security policy. Not yet seen on a real phone.
- Pre-release, like the other betas: not yet used by the maintainer in daily life.

## 1.4.0-beta.5 (2026-12-08)
- New optional gesture, off by default, switched on under Settings, Gestures (kept on the phone, like the layout). While the finger is held pushed and the touchpad repeats one direction, a quick flick the other way and back sends 5 presses of that arrow at once instead of a step back. The maintainer's idea for long lists. A move back of more than 60 px, or one that does not come back within 0.6 s, is a normal turn; with the switch off the touchpad works exactly as before.
- Server: a fixed table `JUMPS` (`/jump/Up`, `Down`, `Left`, `Right`), each one `input keyevent` with the arrow key 5 times. Nothing else is accepted after `/jump/`.
- Checks: server tests for the table, the refusals and the switch; the gesture run in Chromium with simulated touches (switch off: no jump, as before; on: one jump per flick and no step back; no return: no jump; a long fast move back: steps the other way at once; the choice survives a reload). Not tried on a phone or on the TV: whether every app follows 5 quick presses is not known.
- Sound presets: the page now shows which preset the TV has. Found on the first evening of use with the iPhone app: after opening the page, no preset was marked, and the marked one was hard to tell from the others. The TV profile the page already asks for (`/tv`) now also says which preset matches the TV's four sound settings (`preset`, empty when the values were set by hand on the TV); the page marks it when it opens and asks again each time it comes back to the screen. The chosen button of a "pick one" row (Sound, Layout) now has a blue outline and white text.
- Pre-release, like the other betas: not yet used by the maintainer in daily life.

## 2026-12-07 (iPhone app: first try on a real phone)
- README only, no code. The iPhone app (test build 0.1.3) was installed on the maintainer's iPhone with iloader 2.4.3 and paired with remote 1.4.0-beta.4: the app starts, **Open in the app** in Brave opens it directly, iOS asked no question about the local network, the pairing by ticket went through. "Optional: the phone app" now says what was tried and what was not (SideStore steps, paste route, refusal messages, reload after time off the screen, renewal after 7 days, daily use). The Android app is still not tested on a phone.

## 1.4.0-beta.4 (2026-12-07)
- The **Open in the app** link no longer holds the owner secret. In its place is a one-time pairing ticket: `sga95-tvremote://<address>:<port>/<ticket>?t=<plain secret>&pin=<certificate hash>`. A ticket is made new at every load of the owner page, pairs one app once, within 10 minutes, only from the network address that page was sent to, and only as a GET of the bare address. It opens no page and sends no key: the answer is an empty page named "Paired" with the pairing cookie, and a phone that is already paired gets no second cookie. Tickets are kept in memory only, one per address, and are gone when the remote restarts. A locked-out address cannot pair with a ticket either.
- Why: the link is handed to other programs (the phone's system, then the app), and the owner secret never ends. A security review of 2026-12-06 pointed at Android's log, and a second reader confirmed it in Android's own source: Android 10 to 12 writes the whole tapped link into the system log (from Android 13 only the address). Ordinary apps cannot read that log; a computer connected with USB debugging, system apps of the phone maker and a bug report can. What they find there now is a ticket that is used up once the app has paired and ends after 10 minutes in any case, and the plain secret, which opens nothing without a paired device. Where it was read (a public mirror of Android's source, `frameworks/base`, releases 10 to 13): `ActivityStarter.java` logs every started activity with `Intent.toShortString`, which writes the address with `Uri.toSafeString`; up to 12L that function shortens only a few known link types and writes any other one in full, from 13 it writes only type, host and port. `READ_LOGS` is marked `signature|privileged|development` in `core/res/AndroidManifest.xml`. Not tried on a phone.
- What you notice: an owner page that was left open holds an old link, because a page does not renew its link by itself. **Load the owner page again, then tap Open in the app.** A link that is old, already used or from before a restart is refused, and the app says so ("did not accept this pairing link"; an app built before that message was added, see the entry below, says "did not accept this phone").
- The owner panel counts the pairings by ticket since the remote started (`app pairings by ticket`, `last app pairing` with time and address) and lists each one among its 8 newest records (`app paired with a ticket`). Later records push a pairing out of that list, so the count is what to look at: if it is higher than the pairings you made (another app on the phone took the link first), delete `device.txt`, restart and pair your devices again. The count is kept in memory and starts at 0 after a restart.
- The apps behave as before: the link has the same shape, so an app built from 1.4.0-beta.2 on pairs with this remote, and a new app pairs with a remote from 1.4.0-beta.2 on. In `android/` and `ios/` only comments and the name of one local value changed (they still said the link holds the owner secret).
- Tests: the ticket checks in `test_remote_fast.py` (once, other address, ended, replaced, GET only, no key, no `/stats`, locked address, no second cookie, the next request on the same connection, the count and the record on the panel, what a ticket does to other addresses, the empty address, an address named by a header, the lock held while tickets are stored or deleted, the newest 10 devices). A check that hangs now ends the run after 5 minutes with a traceback. 46 deliberate breaks of the ticket code were run against the tests on copies, and each one turned the test red. Three independent readers read the change (one the first version, two the final one): nothing was found that lets someone in; the lock around the tickets, the count on the owner panel, most of the new checks and several README sentences come from those readings. Left as it is, on purpose: the 10 minutes follow the computer's clock, like the lockout always did.
- Other documents brought in line: the list of safety rules at the top of `remote_fast.py`, the panel description and "Unpair a device" in the README, step S10 of `docs/agents/pi-step-by-step.md`.
- Pre-release, like the other betas: not yet used by the maintainer in daily life.

## 2026-12-07 (phone apps: small fixes after two more readers)
- Both apps, found by reading the code after the entry below was merged. **Still not tested on a real phone.** A pairing that got no answer while the phone already has a pairing now shows two buttons: **Try again** (repeats the pairing) and **Open the remote** (opens the one saved before). With one button only, a phone whose earlier pairing had ended could not repeat the pairing from the app. The certificate message says to reload the owner page if it is already open, like the "did not accept this phone" message.
- Android: every new WebView starts by forgetting the certificates accepted before (`clearSslPreferences`), not only the one made for a pairing. Before, after a pairing that failed, the WebView could go on to that link's certificate again without asking the app, and the pin was compared only once the page had been asked. The link self-check now reads eight links the way Android reads the pattern (each number of the address, the port, the pin, both secrets); before it read one, so `\d` in another place would have passed.
- iPhone: a pairing saved by this install marks the install as started, so the clean-up of the first start can never remove it later. The message text is no longer made smaller to fit (Apple documents that for one-line labels only): the size limit is lower on a short screen, and where the room is still short the text is cut at the end and the buttons keep their size. Not measured on a phone.
- Both apps: a refused pairing link has its own message ("did not accept this pairing link: it may be old or already used", reload the owner page), instead of the one about the 90 days.
- README, after a reader checked the two built files (0.1.2) against the source of the signing tools: nothing found that stops the install or the first start. iPhone steps: the question about the local network may or may not come (Apple's own documents disagree for an app that only shows a web view); the two phone settings a first sideloaded app needs; a paragraph on other signing tools (no refresh by SideStore, a new pairing after changing the tool, a shared Keychain group). Android steps: the file name from the workflow, and the one-time signing key of test builds (uninstall before a newer build).

## 2026-12-06 (phone apps: fixes after a code review)
- Both apps, found by reading the code. **Still not tested on a real phone.** A pairing that does not get through no longer erases the one saved before: nothing is cleared and no cookie is removed until the remote has answered, and a first pairing that got no answer has a **Try again** button that repeats it (on iPhone the first try can fail while the system asks about the local network); when the phone already had a pairing, the message says it was kept and its button (**Open the remote**) opens that remote. A wrong certificate no longer erases the pairing either. The page stays hidden behind "Connecting..." until it has arrived, for 15 seconds at most, then a message with **Try again**. When the system stops the page of an app that was off the screen, the app loads it again by itself, once in 60 seconds, instead of showing "The page stopped.". A remote on port 443 is recognised (such an address is written without the port). The link reader has the same length limit on both phones (400 characters; the longest link of the right shape has 367). The pairing question says when the phone is already paired with another address or another certificate. The "did not accept this phone" message says to reload the owner page.
- Android: a pairing link that started the app is not offered again when the screen is rebuilt or the app is reopened from the recent apps, and Android is asked not to write its record of the app to storage (`persistableMode="persistNever"`). Requests on the remote outside the secret are answered locally and never reach the remote. The first refused `/link` question (pairing ended while the page was open) stops the page with the "pair again" message instead of running into the five-minute lock. The page's timers stop while the app is off the screen. The phone's volume keys drive the TV only while the page is on screen. The link reader takes ASCII digits only (`[0-9]`: on Android `\d` also takes the digits of other scripts).
- iPhone: a pairing left in the Keychain by an earlier install is removed at the first start of a new one. After more than 10 minutes off the screen the page is loaded again, because the app cannot see the remote refusing the page's own requests. A pasted pairing link is removed from the clipboard once the app has read it. The page's "are you sure?" question is answered "no" when it cannot be shown. Very large text sizes are capped so the longest message fits. The "does not answer" message names the local network permission.
- After a second reading of these changes by two independent readers. Android: an old link is not offered either when it comes back from the recent apps while the app is running; the certificate message no longer says "nothing was sent" in the one case where the page had already been asked (a certificate the phone trusts by itself); the link self-check now fails if the pattern goes back to `\d` (it reads the pattern once more the way Android does). iPhone: the reload on return starts when the app is in front (`sceneDidBecomeActive`, not `sceneWillEnterForeground`); the pairing is changed in place in the Keychain, so a failed write leaves the earlier one; the clean-up at the first start runs only on an unlocked phone; on a small screen the text gets smaller and the buttons keep their size. Both: the 60 seconds between two automatic reloads count from the reload itself. Not changed, and now in the README limits: the cookie of an earlier remote stays until it ends.
- README, "Optional: the phone app": what blocks other addresses on each phone (on iPhone only the remote's own security header limits what the page loads), nothing runs off the screen, and the new limits (no key vibration on Android without the `VIBRATE` permission, the link in Android's record of the app, the reload on iPhone).

## 1.4.0-beta.3 (2026-12-06)
- The page shows the release in use, one small line at the bottom of both pages (`tv-remote 1.4.0-beta.3 beta`). `make_package.py` writes `version.txt` into the download (listed in `SHA256SUMS`), `remote_fast.py` reads it at start; a copy without the file, or with text that does not look like a version, shows nothing. The line also says the kind of release: `beta` for a pre-release, `stable` for a full one (the latest), for example `tv-remote 1.4.0 stable`. Tests: no file no line, one line on each page, both kinds. README, "Publishing a release": stable means used by the maintainer for weeks, every day, on his own setup; beta means ideas that are in the code and not tested yet. README: file table. Pre-release.

## 1.4.0-beta.2 (2026-12-06)
- The pairing link is now `sga95-tvremote://` instead of `tvremote://`. Found on the first try on an iPhone: `tvremote://` already belongs to Apple's own remote app, so **Open in the app** opened that one. The remote, both apps, their self-checks and the README change together; an app built before this change does not read the new link. Pre-release, like 1.4.0-beta.

## 1.4.0-beta (2026-12-06)
- Beta of the phone apps and of the **Open in the app** link (entry below). It is a pre-release: `releases/latest` stays 1.3.0, so the guide and the Raspberry Pi runbooks do not pick it up by themselves. To try it, take the zip and the SHA-256 from the release page of `v1.4.0-beta` by hand. The apps are built, not yet tested on a real phone.
- Release workflow: a version ending in `-beta` (also `-beta.2`) is published with `--prerelease --latest=false`; any other version as before. README: "Publishing a release", step 3.

## 2026-12-06 (phone apps)
- New optional apps for Android (`android/`, Java, minimum Android 10) and iPhone (`ios/`, Swift, minimum iOS 15, installed with SideStore): a thin shell around the page the remote already serves. One address only (the paired remote), only the paired certificate (SHA-256 pin), no library, no analytics, no account inside the app. Android: the phone's volume keys send Vol+ and Vol-. Built by one script each, without Gradle or an Xcode project; workflows `android.yml` and `ios.yml` build on pull requests (nothing published) and by hand (draft release), with no third-party action. **Built, not yet tested on a real phone.**
- Server: the owner page footer has one link, **Open in the app** (`tvremote://<address>:<port>/<owner secret>?t=<remote secret>&pin=<certificate SHA-256>`), built from the server's own address, never from the request. The plain page has none. The test that forbade any link now checks exactly this one, on purpose.
- README: section "Optional: the phone app" with limits and the declared exception (Android SDK and Xcode are proprietary), Known limits, Checked claims, file table. `.gitignore` allowlist: `android/`, `ios/`, the two workflows. Not changed: the download (`make_package.py`), the standard-library check (it reads the top folder; `ios/mkplist.py` and `ios/mkicon.py` are standard library only too).

## 2026-12-05 (current screens in the README)
- `docs/layouts.jpg` is rebuilt from real screens of release 1.3.0 (it showed an older interface). New section "The remote, part by part" with six real screens in `docs/parts/` and three short layers for each part (in short, under the hood, did you know). The screens were run against a stand-in TV, so the figures on them are examples. `.gitignore` allowlist: `docs/parts/*.png`. Documentation only.

## 2026-12-05 (Free My TV version in the check)
- Security panel check: when Free My TV is installed, a line shows its version (`dumpsys package io.freemytv`, one more part of the same read-only question, fifteen now). Nothing shows when it is not installed. The remote still never contacts the internet, so it does not look for newer releases; the update steps are in the README section on Free My TV.
- Tests: the version is parsed, and is empty when the app is missing.
- Correction to the 1.3.0 entry: the permission to install apps (self-update from its GitHub releases) is already in the Free My TV 1.5.0 manifest, not new in 2.0; the README now says 1.5 and newer.

## 2026-12-05 (Free My TV documented)
- README: new section "Optional: the Free My TV home screen". It says the remote works without it (its button only shows when the app is installed), where to get it, how to check the SHA-256 against the release page, the update command, the debugging switch it needs and the Google Play Protect "Harmful app blocked" dialog. Checked against the code: `io.freemytv` appears only in the app button list and in the rule that never force-stops it. Documentation only, no change to the remote or the download.

## 1.3.0 (2026-12-04)
- Release of everything below since 1.2.0 (link warning and reconnect, key expiry switch and repair, Unused services and Bluetooth switches, kept choices, loading state, how the missing fixes arrive, the standard-library check), so the Raspberry Pi runbooks in `docs/agents/` can install it: they always take the latest release.
- Checked with Free My TV 2.0.0 (released 2026-12-01): the package is still `io.freemytv` and still has a `LEANBACK_LAUNCHER` entry, so the launcher button and the rule that never force-stops it work unchanged. New in 2.0: it updates itself from its GitHub releases (permission to install apps) and can connect paired Bluetooth speakers. So the check shows `CHECK` on "apps allowed to install apps" for it, on purpose, and the Bluetooth switch set to off also turns off its speakers row. README: one line in the check bullet.
## 2026-12-02 (choices the TV undoes by itself)
- Security panel: a **Bluetooth** switch (`cmd bluetooth_manager disable` / `enable`). Its state is read with the panel (`settings get global bluetooth_on`, a fourteenth part of the same read-only question).
- Kept choices: the last press of the Unused services and Bluetooth switches is saved in `choices.txt`. Every 30 seconds the link keeper reads the TV's uptime; when it goes down (the TV restarted) and when the remote starts, the remote compares the TV with the kept choices, records each one the TV undid in the owner panel and in `tv-changes.log`, and sets it again. Reason: on 2026-12-02 the tested TV restarted at night and turned Bluetooth on again and re-enabled its demo app by itself. Both files stay local (not in the allowlist).
- Tests: Bluetooth state and switch, one kept choice per switch, undone choices set again and written down, nothing sent when nothing changed, restart noticed only when the uptime goes down. README: Security panel details.

## 2026-12-01 (link warning, reconnect, key expiry repair)
- New red bar at the top of the page when adb cannot use the TV (`unauthorized`, `offline`, not connected), with what to do and a **Reconnect TV** button. New read-only `/link` answer and one fixed action `link/reconnect` (`adb connect`, never `kill-server`). Found on 2026-11-29/30: after the TV froze, the remote looked broken while the real cause was a lost adb link.
- The remote reconnects by itself every 30 seconds when the TV is `offline` or not connected, on every system (the traffic watch is still Windows only). An `unauthorized` TV is left alone: connecting again only raises another prompt.
- Key expiry: opening the Security panel puts the saved choice back when the TV reports another value, and reads it back. No saved choice, no change.
- Tests: the four link states, reconnect (and that no other link action exists), the repair and the no-saved-choice case. Checked in a browser. README: two bullets in the Security panel details.

## 2026-11-30 (loading state in the panels)
- Privacy, Security and Optimize panels: the switches start greyed and read `...` while the TV is being asked, and `?` when it does not answer; the text then says `The TV did not answer. Tap here to try again.` and a tap asks again. Before, a read that failed (for example right after the remote restarted on the Raspberry Pi) left every switch looking off, as if the settings had been turned off. Reading changes nothing on the TV.
- Optimize now stays greyed until the TV has answered. Checked in a browser: failure shows the greyed `?` state, the retry tap shows the real state (on and off switches). README: new bullet in the Security panel details.

## 2026-12-01 (how the missing fixes arrive)
- Optimize panel: the flaws usable from a distance are now grouped by how they reach the TV (NFC, Bluetooth, network debugging, Wi-Fi, content apps open, not determined), each with a short line on what closes it. The panel also reads whether Bluetooth is on (`settings get global bluetooth_on`, one more line of the same read-only question) and says "closed now" for the Bluetooth ones when it is off.
- The grouping comes from a short hand-kept table, `REACH` in `remote_fast.py`, for the 12 remote flaws of the bulletins from 2025-08 to 2026-11 whose component makes the path clear. `make_cve_data.py` does not touch it; a new flaw stays "not determined" until it is added there. Tests and README updated. The list of fixes itself was not refreshed: the newest bulletin it holds (2026-11) is still the newest published.

## 2026-11-30 (key expiry switch)
- Security panel: a fourth switch, **Key expiry**, shows the TV's `adb_allowed_connection_time` and sets it to 0 (accepted adb keys never expire) or back to the factory 7 days. Found on 2026-11-30: the TV had dropped the accepted keys twice, both times 7 days after they were accepted, so the remote stopped sending keys. The choice is saved in `keys.txt` and applied again at each start of the remote; with no saved choice the TV is left alone. The state is read with one more part of the read-only question (thirteen parts now).
- Tests: the value read from the TV, the two fixed commands, the saved choice, and refusal of any other value. README: Security panel details with the limit (only while the key is still accepted).

## 2026-11-29 (runbooks for AI agents)
- New folder `docs/agents/`: the Raspberry Pi procedure of the README as commands an AI agent (or a person) can paste, in three versions. **All in one**: one install script and one read-only doctor, each line marked OK, CHANGED, PROBLEM or STOP and a final RESULT line. **Guided**: eight blocks, each followed by what happened and the logs to read. **Step by step**: one command at a time, with the part of `remote_fast.py` or `setup.py` that does the work and a command to read it. All three cover install, the OpenRC service (a systemd unit is given, not tested), the port and TLS check, saving on diskless Alpine, a fixed address and what to do after a router or Pi restart.
- Every command is idempotent: it checks first and changes only what is missing. It never overwrites a secret, the certificate, `tv.txt`, `adb.txt`, `device.txt` or an existing service file, never prints a secret, and never tests the port with an HTTP request (a wrong secret counts towards the lockout). Checked: every shell block parses (`dash -n`); the install script was run twice in a container with stand-in commands for apk, adb and OpenRC, and the second run made 0 changes. Not yet run on a real Pi.
- README: link from "Running on a Raspberry Pi". `.gitignore` allowlist: `docs/agents/*.md`. Nothing changes in the remote or in the download.

## 2026-11-27 (Unused services switch)
- Security panel: a third switch, **Unused services**, turns off six system parts a TV does not need (`pm disable-user`) and back on (`pm enable`), all at once: the three Privacy Sandbox services, the "device nearby" pop-ups and the Android TV remote service (five marked "Recommended" for removal in the Universal Android Debloater NG list), plus the Philips shop demo mode. Nothing is uninstalled. The panel reads which of them the TV has and whether they are off (`pm list packages -d`, one more part of the same read-only question). Turning off the remote service closes ports 6466 and 6467; phone apps can then no longer act as a remote.
- Tests: the Unused services state as read from the TV, and the two commands. README: Security panel details and the "When updates stop" table.

## 2026-11-25 (no third-party package, enforced)
- `test_remote_fast.py` now checks every `.py` file of the project, not only `remote_fast.py`: each import must belong to Python's standard library (Python 3.10 or later; older versions skip this one check). It guards against slopsquatting, where an AI assistant suggests a package name that does not exist and an attacker registers it: the project installs nothing with pip, so there is no such name to invent. The release workflow runs the test, so a release with an outside package fails. Checked on 2026-11-25: the five scripts use the standard library only, the workflow uses no third-party action, and the packages of the Raspberry Pi guide (`apk add python3 android-tools openssl`) are genuine Alpine packages. README: new row in "Checked claims". Nothing changes in the remote.

## 2026-11-18 (measured and enforced: what the remote talks to)
- New `docs/proofs/capture-2026-11-18.md` and `.csv`: a ten-minute traffic capture on the machine running release 1.2.0, during normal use from a phone. 14,560 packets, none lost. The remote and adb exchanged packets only with the phone and the TV; the only address outside the home was the time server of the machine's clock. Method, file fingerprints, limits and how to repeat it are in the document. Addresses and device names are replaced by roles; the raw capture is kept offline.
- README: "Checked claims" has a new row and a short section "Measured: what it talks to" with the summary and what the capture does not show.
- New `docs/proofs/outbound-rule-2026-11-18.md`: on the Raspberry Pi setup, four nftables lines limit the remote's user to answering its clients and talking to the TV; everything else it sends is refused and counted. Tested with one deliberate attempt (refused, counter 0 to 5 packets) while the rest of the machine kept working. README: optional step 8 in "Running on a Raspberry Pi", one more row in "Checked claims" and a short section "Enforced: what it cannot talk to".
- `.gitignore` allowlist: `docs/proofs/` (Markdown and CSV only). `make_package.py` adds the three files to the download from the next release on, so the README link works offline. Nothing changes in the remote.

## 2026-11-14 (releases by one button)
- New `.github/workflows/release.yml`, started by hand only (Actions tab, "Release", "Run workflow", type the version). It runs the tests, builds the zip with `make_package.py`, creates the tag and the GitHub Release with the zip, its size and its SHA-256, and marks it as the latest. It refuses a version that has no heading in this file. No third-party action is used. Nothing changes in the remote or in the download.
- README: "Publishing a release" is a five-step procedure for the maintainer (refresh the fixes list, name the release in the changelog, run the workflow, check the result, update the running copies), each with what to see and what to do if not. File table: the release workflow added; the pictures are part of the download.

## 1.2.0 (2026-11-14)
First release since 1.0.0. It holds everything below dated 2026-11-12 and 2026-11-13: the known-fixes list for the TV's patch level, states made explicit, panels that never stay stuck, apps left open, Clean restart, the Raspberry Pi guide, the guided nine-step procedure with troubleshooting table and `setup.py --check`, the remote that adapts to the TV it finds, and the compatibility table with seven setup drawings. Download: `tv-remote-1.2.0.zip` on the release page, with its SHA-256 on the same page. Numbers 1.1.x were never published.

## 2026-11-13 (the remote adapts to the TV)
- The page asks the TV what it is (maker, model, Android version) and what it has, shows "Connected to: ..." at the top of the settings and offers only that: app buttons only for installed apps, sound presets only where their four settings exist (they are specific to TPV/Philips TVs), microphone and camera blocks only from Android 12 on ("needs Android 12" otherwise). No list of brands is kept. If the TV does not answer, nothing is hidden.
- Volume: the level is also read with the older command form (`media volume`) when the newer one fails, and the safety limits of the volume bar scale with the TV's own range instead of assuming 0 to 100.
- README: new section "Which TVs": tested on Philips Android TV (Android 14); expected to work, not yet tested, on other Android TV and Google TV sets; not supported on Samsung (Tizen), LG (webOS), Roku and Hisense VIDAA, which have no adb.
- New read-only endpoint behind the same secret and pairing checks: `GET tv`. Tests with recorded answers of two TVs and an unreadable one. Checked on the tested TV: everything stays as it was.

## 2026-11-13 (guided procedure and troubleshooting)
- README: "Get it running" is now a step-by-step procedure for someone with no technical background: nine steps, each with what to do, what you should see and what to do if you do not.
- README: a new table "When something does not work" with the problems met in practice (phone cannot open the page, blank or 404, buttons do nothing, TV in standby, first key lost after a restart, changed address, second copy running, antivirus, lost links) and, for the Raspberry Pi, Wi-Fi WPA3 and saving the config on a diskless system.
- README: a compatibility table at the very top (check mark = tested, ? = should work and not tested, X = not supported) and seven drawings of home setups (computer on Wi-Fi, Raspberry Pi, network cable, powerline, second router, guest Wi-Fi, away from home). Drawings are SVG, readable on a phone and in dark mode, with no real addresses or names.
- `python setup.py --check` adds a note when the computer and the TV look like different networks (a second router or an extender with its own network).
- README: a documented setup for a computer on a cable behind a powerline adapter, in another room (new address, certificate and pairing, same network as phone and TV, Windows Public profile, isolation, weak link). Marked as reasoned, not tested on a real powerline link.
- `setup.py` talks plain words: when the TV does not answer or asks for permission it says exactly what to do and lets you retry or skip; if the saved certificate was made for another address it offers a new one; new `python setup.py --check` looks at everything that can go wrong (TV, adb, address, certificate, secrets, pairing, remote running) and says what to do, changing nothing.

## 2026-11-13 (Raspberry Pi)
- The remote now runs on a Raspberry Pi 5 with Alpine Linux, without any code change. README: a new section "Running on a Raspberry Pi" (install, adb key, service, firewall, saving the config on a diskless system, reserved address) and the list of what differs from Windows (no traffic watch, the SD card holds the secrets).

## 2026-11-12 (known fixes the TV does not have)
- New data file `cve_data.json`: 959 fixes rated Critical or High from 47 official Android Security Bulletins (January 2023 to November 2026), taken mechanically from the bulletin tables, with source and date.
- Optimize panel: counts the fixes published after the TV's patch month for its Android version (critical, high) and names the ones usable from a distance (RCE). Computed by the server from the shipped file; nothing is looked up online while the remote runs.
- New maintainer script `make_cve_data.py` rebuilds the file before a release; it is the only file that goes on the internet and is not part of the running remote or of the download.
- `make_package.py` ships `cve_data.json`.

## 2026-11-12 (states made explicit, part 2)
- Fix: the wrong-secret count of an address below 5 never expired, so five slips spread over weeks ended in a lockout. A wrong secret is now forgotten after 5 minutes; five in a row still lock the address for 5 minutes and the lockout still ends by itself. The three states (clean, counting, locked) are written down in the code.
- Optimize and Clean restart run one at a time: while one runs both buttons are off, so a second press cannot start a second clean-up, spoil the before-and-after numbers or overlap a restart.
- Known and left as it is: the first key pressed right after the TV restarted can be lost, because the long-lived connection to the TV is found dead only when it is used.

## 2026-11-12 (panels never stay stuck)
- Privacy, Security and Optimize panels: a request that fails on the way (phone off the Wi-Fi, the remote's computer asleep) is now shown as "The TV did not answer." Before, the panel stayed on "Asking the TV..." and the Optimize button on "Optimizing..." with no sign that anything had gone wrong.
- "Revoke all permissions" goes back to its own label when the TV does not answer after a revoke. Before, it stayed on "Revoking...".
- Page script only: no new command, no new endpoint, nothing changes on the server side or in what is sent to the TV. Checked by running the page script against a failing and an empty answer; not yet checked on a real phone and TV. Test added.

## 2026-11-12 (apps left open)
- Optimize (and so Clean restart) now also closes the streaming apps of the app list that are not on screen. Found on the tested TV: after a restart the TV started one streaming app by itself, and opening another app from the TV's own menu left it running in the background (about 160 MB). The app on screen is read from the TV and skipped; checked on the TV that it keeps its process.

## 2026-11-12 (clean restart)
- New "Clean restart" button in the Optimize panel: confirmation, picture of the privacy and security state, clean-up, restart, wait until the TV answers again, second picture, list of everything that is more exposed than before. Nothing is stored; the remote never turns the TV off by itself.
- Measured on the tested TV: back after 68 seconds with network debugging on, all settings kept, free memory from 476 to 703 MB.
- Read-only questions to the TV now reconnect once when the TV does not answer (after a restart or a Wi-Fi drop).
- New command behind the same checks: `POST tune/restart`. Tests added.

## 2026-11-12 (who holds the ports, what still updates)
- Security panel: every listening port now names who holds it open (the app, the system program, or the system), found from the socket's user id. An unknown port is no longer anonymous.
- Optimize panel: three read-only lines on the parts of Android the store still updates (WebView version, Google Play services date, Google Play system update date, with their age).

## 2026-11-12 (security panel)
- New Security panel in the settings: a read-only check (accessibility services, notification readers, installers, usage access, location, voice hotword) and the list of network ports the TV listens on, with names for the well-known ones.
- Cast switch: `pm disable-user` and `pm enable` plus a service start for Google's Cast receiver. Measured on the tested TV: off closes the Cast ports, on restores them; without the service start they only came back after a restart.
- Ad personalisation switch: sets or removes `limit_ad_tracking`. A request to apps, not a block.
- New endpoints behind the same secret and pairing checks: `GET security`, `POST sec/cast/on|off`, `POST sec/ads/limit|free`. Tests added.

## 2026-11-12 (optimize panel)
- New Optimize TV panel in the settings: free memory, free storage, time since the TV started, Android version and the age of the last security patch, read from the TV when the panel scrolls into view.
- Button "Optimize now": one fixed command (`am kill-all; pm trim-caches 999G`), then the TV is read again and the change is shown next to each number. Measured on the tested TV: memory unchanged, 146 MB of storage freed.
- Security patch age counted with the phone's clock, warning past six months. No CVE list is shipped and nothing is looked up online.
- README: new section "When updates stop" with the steps that reduce the risk on a TV that gets no more updates, and what stays exposed.
- New endpoints behind the same secret and pairing checks: `GET health`, `POST tune/run`. Tests added.
- Privacy panel: a control with nothing to act on is greyed out and says why ("Camera: not found", "No permissions to revoke"); a block that is on stays clickable.

## 2026-11-12 (privacy panel)
- New Privacy panel in the settings below the remote. It asks the TV (one read-only adb call) how many cameras it sees, which microphone inputs it has and which apps may record sound or use a camera, and shows the answer; nothing is stored.
- Two switches, Microphone and Camera, turn Android's system-wide blocks on and off (`cmd sensor_privacy enable|disable 0 microphone|camera`, four fixed commands). The state shown always comes from the TV, read again after each press.
- Measured on the tested TV (Android 14): no camera, one built-in microphone input, both blocks accepted, stored, reported and reversible. Not measured: a recording to prove silence, and a TV restart.
- The panel says Camera and Microphone FOUND or not found, and lists the apps that really hold the permission (`granted=true` in the TV's app list). The first version read the appops list, which still named apps after their permission was gone.
- New button "Revoke all permissions": one fixed command on the TV that revokes the microphone and camera permission from every app holding it. Run on the tested TV and read back: the holder list went from one app to none. Android closes an app that loses a permission.
- The panel is read when it scrolls into view (about 2 seconds of work for the TV), not on every page load.
- New endpoints behind the same secret and pairing checks: `GET privacy`, `POST priv/mic|cam/block|allow`, `POST priv/apps/revoke`. Tests added (fixed table, parsing of a recorded answer, unreadable answer, paired device only).

## 2026-11-12 (designed README)
- README redesigned for GitHub, every fact kept: opening with a picture of the four layouts (`docs/layouts.jpg`, made from the real page with a placeholder secret), three-point summary, two Mermaid diagrams (data path, request gate), layout table, collapsible details, numbered setup. Nothing is loaded from a third-party host. Stale numbers corrected (1 to 5 volume steps, about 8 steps per second).

## 2026-11-12 (scroll, faster and safer volume, readable code)
- Fix: the page stuttered and jammed while scrolling on a phone. The fit-to-screen code re-measured the remote every time a browser bar slid in or out, which happens during every scroll. It now sizes the remote once to the small viewport (`100svh`, bars showing) and again only on layout change or rotation; the first screen is as tall as the large viewport (`100lvh`), so the settings still start below it.
- New strip with an arrow under the remote: a safe place to start a scroll (keys act on touch), and a tap jumps to the settings.
- Volume bar faster: up to 5 key presses per request, sent side by side. Measured on the TV: 3 presses in 0.5 s, 6 in 0.75 s, about 8 steps per second instead of 4. Nothing faster exists on this TV: `--set`, `--adj` and `--show --set` are ignored.
- Volume bar safety (`VOL_LIMITS`): maximum 50 by day and 30 at night (22:00 to 07:00), at most 10 steps up per drag, lowering never limited, amber number at the limit. Night comes from the phone's own clock in the page; no service is asked and nothing is sent or stored.
- `setup.py` and `make_package.py`: explanatory comments and docstrings added, no logic change.
- `remote_fast.py` rewritten for reading, same behaviour: sections in reading order, a file map and the safety rules at the top, detailed comments, named helpers, readable CSS and JS.

## 2026-11-12
- Fix: the Future volume bar moved its number but not the TV. Measured on the TV: `cmd media_session volume --set` and `--adj` are accepted and ignored, only the volume key changes the level (one step per key, about 0.2 s each). The bar now sends 1 to 3 key presses per request, the next one only when those are done and towards the newest number, then reads the real level back. `POST vol/<0-100>` is replaced by `POST vol/up/<1-3>` and `POST vol/down/<1-3>`, a fixed table.
- Future layout: the channel up and down buttons are replaced by a number pad.
- The first screen is the remote only: the Layout control and the owner status panel moved below it, visible after a scroll.
- Fit to screen now measures the really visible area (`visualViewport`, dynamic viewport height, safe-area inset at the top), so browser bars at the top or bottom, shown or hidden, no longer cover the remote.

## 2026-11-11 (fit to screen)
- Every layout now scales as one piece to the screen (0.7 to 1.6 times, from the free height and width) and is centred; it rescales on rotation and resize. Checked at 375x812, 430x932 and 768x1024 (no scrolling in any layout); 320x568 and landscape phones stop at 0.7 and scroll.

## 2026-11-11 (proofs and fixes)
- Test: the "stays local" proof is in `test_remote_fast.py`: a tripwire refuses every connection and program start while it runs, the code may import only the standard library modules in use, start only adb, tasklist and netstat, dial only the TV address, and the page may not reference anything outside itself. Also checks the cookie flags and that nothing is logged. Verified to turn red on deliberate breakages (extra import, curl instead of adb, loose CSP, cookie without Secure, request logging).
- Fixes: `NOWIN` console flag only on Windows (adb calls no longer fail elsewhere); the status check probes the port from `tv.txt` instead of 5555; the traffic watch starts only on Windows and the panel says "not available on this system" elsewhere instead of "clean".
- README: secret wording matches the code, traffic watch limits, a table of every claim with its check and an honest "not tested" where there is none.

## 2026-11-11 (package and license)
- Licensed under GNU AGPL-3.0-or-later (`LICENSE`, SPDX line in the code files).
- Guided setup `setup.py`: checks `SHA256SUMS`, finds adb, asks for the TV address, creates the certificate and secrets, runs the self-check; never overwrites, changes no system setting, prints the firewall and logon commands for you to run.
- `make_package.py` builds the one-file download (`tv-remote-<version>.zip` plus its SHA-256): reproducible, includes `SHA256SUMS`, refuses to ship the author's paths, addresses or name.
- README: download-and-verify section, guided setup, license.

## 2026-11-11 (night)
- Layout control at the bottom of the page: Touch (default, unchanged), Future, 90s and Simple. The choice is kept on the phone only.
- Future layout: neon look and a volume bar with a live number. Relative drag (3 px per step), level read from the TV and set directly, newest value at most every 60 ms.
- 90s layout: number pad (keys 0 to 9 added to the allowlist), D-pad cross with OK, rubber-style keys.
- Simple layout: large D-pad with OK, Back, Home, volume, mute and power, nothing else.
- New endpoints, both behind the same secret and pairing checks: `GET vol` (level and range) and `POST vol/<0-100>` (digits only).
- Tests: 21 checks (number pad, volume range, digits only, paired device only).

## 2026-11-11 (late)
- Touchpad: hold the finger pushed in one direction to keep scrolling, faster the further you push; axis lock; small steps back no longer trigger the opposite key (a step back needs a clearly larger move); swipe step 28 px; tap is easier to land (tolerance 16 px, 600 ms).

## 2026-11-11
- Look redesigned: hero touchpad with edge chevrons and a centre ring that light up on swipe and tap, app row with colour underline, Back/Home/Menu row, volume and channel pills, segmented Sound control, SVG icons, owner status panel styled to match.
- Touchpad is self-explanatory without text: a dot grid slides with the finger, and a "ghost finger" shows a horizontal and a vertical swipe until the first touch (off with reduced motion).
- Secure by default: settings moved out of the code into `tv.txt` and `adb.txt`; refuses to start without a certificate (no plain HTTP fallback); the plain URL is closed until a device is paired; stricter CSP plus Permissions-Policy and CORP; lockout table bounded.
- Pairing cookie: 256-bit random, only the SHA-256 hash stored (up to 10 devices), 90 days.
- Stability: exclusive port bind (a second server can no longer share the port; an old process once answered with the old page); waits for the network at logon; adb reconnects before respawning the shell; a POST with a body closes the connection.
- Added `test_remote_fast.py` (16 checks) and this documentation.

## 2026-11-10
- Faster: one persistent `adb shell` instead of one adb process per key, HTTP keep-alive with threaded server, page sends on pointer down without waiting.
- Security: lockout after 5 wrong secrets, owner secret and status panel, pairing by cookie, live traffic watch and records, words instead of random letters in the secrets, TLS.
- Opening an app closes the other apps. Sound presets (Voice, Movie, Night, Normal) with a restore file for the original values.
- Autostart at logon through a scheduled task; firewall allow rule for the remote port (local subnet, Python program only).
- First version: allowlisted keys and apps, ASCII-only icons (numeric HTML entities) so the page cannot garble, strict headers, no request logging.
