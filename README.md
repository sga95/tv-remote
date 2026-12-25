<div align="center">

# SGA SecRemote

**Your phone becomes the remote of your Android TV.**<br>
One small Python file. Nothing leaves your home network.

`no cloud` &nbsp;·&nbsp; `no account` &nbsp;·&nbsp; `no third-party package` &nbsp;·&nbsp; `each claim names its test`

<img src="docs/layouts.jpg" alt="The five layouts of the remote: Smart (the default), Touch, Future, 90s and Simple; every key has a word under its icon" width="820">

</div>

**SGA SecRemote** is the new name of the Local TV remote, from version 2.0.0-beta (phone apps 1.0.0). Only the name you see changed (page title, setup, app names). The repository, the download (`tv-remote-<version>.zip`), the files, the Windows task "TV Remote", the service on the Pi, the app identifiers and the `sga95-tvremote` link keep the old name, so nothing installed or paired has to be done again.

<table>
<tr>
<td width="33%" valign="top"><b>Local by design</b><br>The phone talks to your computer, the computer talks to the TV. No service in between, nothing to sign up for, nothing recorded about what you watch.</td>
<td width="33%" valign="top"><b>Closed by default</b><br>No TV address, no certificate or no paired phone means no remote. Every request needs a secret (or, to pair a phone once, the QR code from the setup or a ticket from the owner page) and an encrypted connection.</td>
<td width="33%" valign="top"><b>Checked, not promised</b><br>Each claim on this page names the test behind it. Where there is no test, it says "not tested".</td>
</tr>
</table>

## Will it work for me?

| | |
| --- | --- |
| ✅ | Works. Tested. |
| 🟡 | Should work. Reasoned from how networks work, not tested on a real setup. |
| ❌ | Not supported. The reason and what to do are in the table. |

| Your setup | | In one line |
| --- | :---: | --- |
| Windows computer on Wi-Fi, phone and TV on the same Wi-Fi | ✅ | The usual case. Tested on Windows 11. |
| Raspberry Pi on Wi-Fi, always on | ✅ | Tested on a Pi 5 with Alpine Linux. |
| Mac (macOS) that stays on | 🟡 | Same Python code, Mac steps written (see "Running on a Mac"). Not yet tried on a real Mac. |
| Linux computer (Ubuntu, Debian, Fedora and similar) | 🟡 | Same steps as the Pi with the system's own packages (see "Running on Linux"). |
| Computer on a network cable to the same router | 🟡 | Same network, so it should work. The address changes: new certificate, pair the phone again. |
| Computer behind a powerline adapter, in another room | 🟡 | Works like a cable. Check the Windows network profile (Private, not Public). |
| Mesh Wi-Fi, or an extender that keeps one network | 🟡 | One network, so it should work. |
| TV on a cable, phone on Wi-Fi | 🟡 | Same network, so it should work. |
| Philips Android TV | ✅ | Tested (Android 14). |
| Other Android TV or Google TV (Sony, TCL, Xiaomi, Hisense Google TV, Shield, Chromecast with Google TV) | 🟡 | Expected to work, not yet tested. They need network debugging (adb). |
| A second router with its own network between phone and computer | ❌ | They cannot reach each other. Set the second router to bridge or access point mode. |
| Phone on a guest Wi-Fi, or "client isolation" switched on | ❌ | Devices cannot see each other. Use the main Wi-Fi or switch isolation off. |
| Phone on mobile data, away from home | ❌ | On purpose: the remote never goes through the internet. |
| A VPN on the phone or the computer that sends all traffic | ❌ | It hides the home network. Switch it off, or allow the local network in it. |
| An IPv6-only network | ❌ | The remote uses IPv4 only. Nearly all home networks still have it. |
| More than one TV with one copy of the remote | ❌ | One TV per copy. |
| Samsung (Tizen), LG (webOS), Roku, Hisense VIDAA | ❌ | They have no adb, the only way this remote talks to a TV. |

TV brands in detail: [Which TVs](#which-tvs). Each setup is drawn below. Not sure? Before downloading the remote, run `precheck.py` (Step 3): it looks at this computer, the network and the TVs, changes nothing, and says READY or what is missing. After the setup, `python setup.py --check` tells you what is wrong on your side.

## The remote, part by part

One phone page, seven parts to know. Each one comes in three layers: the short version, what happens under the hood, and one thing most people never notice. The first picture is the real page of release 3.2.1 in Smart, the default layout; the others are real screens of release 1.3.0. All were run against a stand-in for the TV, so every figure on them (memory, ports, counters) is an example, not a measurement of a real television.

<p align="center"><img src="docs/parts/remote-whole.png" alt="The whole remote page on a phone in the Smart layout: six app buttons, four sound presets, then keys with a word under each icon: Standby, Input, Play/Pause, Ch+, Ch-, Language, Keyboard, Home, Menu, Back, Mute, Vol+, Vol-, and the touchpad low on the right" width="300"></p>

### Same remote, five faces

- **In short.** Smart for one thumb (the default), Touch for every day, Future for the neon look, 90s for people who love buttons, Simple for anyone at a glance.
- **Under the hood.** The choice is kept on the phone itself. The server stores nothing about it.
- **Did you know.** Simple was shaped by a short review of remote usability sources: few large keys and a physical-style D-pad are what people get on with best.

### Six buttons open the apps

<p align="center"><img src="docs/parts/apps.png" alt="The row of app buttons: Netflix, Prime, YouTube, Spotify, Twitch and Free My TV, each with a coloured line" width="300"></p>

- **In short.** A coloured line marks each app. One tap opens it on the TV.
- **Under the hood.** Only apps really installed on the TV show up. Opening one closes the others in the list, to free the TV's small memory.
- **Did you know.** No app is ever opened on its own: only a tap opens one. (The remote itself does ask the TV a small question every 5 seconds, to keep the link up: see "Kept choices".)

### A touchpad replaces the arrow keys

<p align="center"><img src="docs/parts/touchpad.png" alt="The touchpad: a dotted surface with arrows at the four edges and a circle in the middle" width="300"></p>

- **In short.** Swipe to move around the TV menus. Tap to choose OK.
- **Under the hood.** Hold the finger pushed in one direction and it keeps scrolling, faster the further it is pushed.
- **Did you know.** Swipes lock to one direction, and a small step back does not press the opposite key, so a shaky thumb does not go the wrong way.
- **Optional: flick to jump 5.** Off unless you switch it on under Settings, Gestures (the choice stays on that phone). While the finger is held pushed and the remote keeps scrolling, a quick flick the other way and back moves 5 steps at once, in one command; each flick is one more block. A move back of more than about 60 px, or one that does not come back within 0.6 s, is a normal turn. Tried in a browser with simulated touches, not yet on a phone or with the TV's apps.
- **See it.** Each gesture as a short loop: the touchpad on the left, what the TV does on the right. The same drawings are on the page, under Settings, Gestures, **? How can I do it?** (they stand still on a phone set to reduce motion).

<p align="center"><img src="docs/gestures/swipe.svg" alt="Swipe: the finger slides right on the touchpad and the frame on the TV moves one tile right" width="300"> <img src="docs/gestures/tap.svg" alt="Tap: the finger taps the touchpad and the chosen tile on the TV flashes, that is OK" width="300"></p>
<p align="center"><img src="docs/gestures/hold.svg" alt="Hold: the finger stays pushed down and the frame on the TV goes down the list one row at a time" width="300"> <img src="docs/gestures/flick.svg" alt="Flick to jump 5: while the finger is held down, a quick flick up and back makes the frame on the TV jump 5 rows" width="300"></p>

### Type on the TV

- **In short.** The keyboard key, in the row of Back, Home and Menu, opens a field at the top of the screen. Open the search on the TV first, then type on the phone: the TV's search field follows as you type, so the results come up while you write.
- **Under the hood.** 0.4 s after you stop, the page sends only what changed: the letters to erase, then the new ones, in order. The arrows, OK and Back in the panel move around the results without closing the phone's keyboard, and what you typed is sent before the move. **Search** sends Enter, **Clear** empties the TV's search field: it always sends 40 erases, the most the page can type, so letters the TV missed go too, and a second tap still works, **Done** closes the panel.
- **What it accepts.** ASCII letters, digits and spaces, up to 40 at a time. Accents become plain letters (à becomes a); anything else (apostrophes, punctuation, emoji) is left out, and the note under the field lights up when that happens. Meant for searching titles, not for passwords or email addresses.
- **What stays private.** The remote keeps nothing you type (the app on the TV may keep its own search history): the page stores nothing, empties the field when the panel closes or the page leaves the screen, and asks the phone not to correct or remember it (`autocomplete`, `autocorrect`, `spellcheck` off). The remote passes the text on and keeps no trace of it: no record, no counter, no file, nothing on the owner panel; a test checks this. Two things are outside the remote's reach: the phone's own keyboard may still learn words (Gboard has an incognito mode; on iPhone, predictive text can be turned off under Settings, General, Keyboard), and the app on the TV sees what you search for, as it would with its own keyboard.
- **Prime Video.** Prime's own search ignores typed letters. When the panel opens, the remote asks the TV, read-only, which app is on screen; while it is Prime Video, the page sends the whole text instead, as Prime's own search link (`https://app.primevideo.com/search?phrase=`, a space as +), which the Prime app on the TV opens itself, with the results. **Search** sends it at once, **Clear** empties only the phone's field. If Prime asks who is watching, pick the profile first: the results come after. The same letters, digits and spaces, and the link is refused unless Prime is on screen. Tried on the tested TV on 2026-12-13; other apps get the letters as before.
- **Not in the Simple layout**, which keeps its few large keys.
- Used by the maintainer on 2026-12-09 to search "Jurassic park": **Clear** left "Ju" in the TV's field, and a second tap sent nothing (fixed in 2.1.2, see the CHANGELOG). Whether every app accepts typed text is not known.

### The volume bar, with safety limits

<p align="center"><img src="docs/parts/volume.png" alt="The volume control of the Future layout: a bar filled with light and the number 28 above it" width="300"></p>

- **In short.** Drag a bar instead of pressing a key again and again. The number follows the finger.
- **Under the hood.** The tested TV ignores a direct "set volume" and only obeys the volume key. So the page presses the key up to 5 times per request, about 8 steps per second, and always heads for the newest number.
- **Did you know.** Highest volume is 50 by day and 30 from 22:00 to 07:00. The phone's own clock decides: no time or place is sent to any service.

### Privacy and security, one tap away

<p align="center"><img src="docs/parts/privacy-switches.png" alt="Privacy switches of the remote: buttons that block the microphone and camera for every app" width="300"></p>

- **In short.** Block the microphone or camera for every app, close unused doors, see which apps hold which permission.
- **Under the hood.** They use Android's own system-wide blocks, and the page always shows the state the TV reports back, never an assumed one.
- **Did you know.** A list of known Android fixes the TV lacks is counted offline from the official bulletins, and the **Known flaws** panel marks each way in as closed, not present or open on this TV, right now. Nothing is looked up online.

### A small panel shows what is going on

<p align="center"><img src="docs/parts/status.png" alt="The status panel: lines of text such as TV adb port reachable, commands sent 0, commands dropped 0, wrong tokens 0, lockouts 0" width="300"></p>

- **In short.** Is the TV reachable? How many commands were sent, how many dropped? Any wrong tries?
- **Under the hood.** Taps, speed, wrong-secret attempts, lockouts, app pairings and suspicious events are counted live, next to the remote.
- **Did you know.** The counters live in memory only. Close the program and they are gone. Nothing about what is watched is recorded. The security records are copied to a file only if you create `alerts.txt` (the Telegram alerts on a Raspberry Pi do): when and what, never who.

## Which TVs

| | |
| --- | --- |
| **Tested on** | Philips Android TV (Android 14). |
| **Tried on virtual TVs** | Google's own Android TV and Google TV systems, Android 12, 13, 14 and 16, on an emulator: every switch pressed, what the TV did read back. Results and how to do it yourself: [docs/virtual-tvs.md](docs/virtual-tvs.md). An emulator has no maker's parts: no picture and sound settings, tuner or HDMI inputs. |
| **Expected to work, not yet tested** | Other TVs and boxes that run Android TV or Google TV and offer network debugging (adb): Sony, TCL, Xiaomi, Hisense models with Google TV, Chromecast with Google TV, Nvidia Shield and similar. |
| **Not supported** | Samsung (Tizen), LG (webOS), Roku and Hisense VIDAA. They have no adb, which is the only way this remote talks to a TV. Each would need its own, different way in; that is not built and not promised. |

The remote does not keep a list of brands. When the page opens it asks the TV what it is and what it has, shows it at the top of the settings ("Connected to: ...") and offers only what that TV can do: buttons for the apps that are installed, the sound presets only where their settings exist, the microphone and camera blocks only from Android 12 on. What a TV lacks is hidden or greyed out with the reason. If the TV does not answer, nothing is hidden.

Tried it on another TV? Please open an issue with the "Connected to" line and what worked and what did not: that is how a brand moves from "expected" to "tested".

## How it works

```mermaid
flowchart LR
    P["Phone<br>one web page"] -- "HTTPS, home Wi-Fi only<br>secret address + paired cookie" --> C["Your computer<br>remote_fast.py"]
    C -- "adb<br>one fixed command" --> T["Android TV"]
    C -. "never" .-> I(("Internet"))
```

The phone loads one page from `remote_fast.py`. Each button sends a small request back. The program looks the request up in a fixed list of commands and hands that one command to the TV through adb, Android's own debugging tool. Whatever the phone sends is only ever a name to look up: it never becomes part of a command. One exception, the keyboard: its text reaches the TV, but only letters, digits and spaces (see [Type on the TV](#type-on-the-tv)).

## Five layouts, one page

Pick one with the **Layout** control in the settings below the remote; with Smart, the **Hand** control below it picks the right or the left hand. The choices are kept on the phone (localStorage); the server stores nothing about them. A double tap anywhere on the page never zooms it (`touch-action: manipulation`), so quick taps stay key presses; zooming with two fingers still works.

| Layout | For | What you get |
| --- | --- | --- |
| **Smart** (default) | the phone in one hand | The Touch keys, moved for the thumb of the hand that holds the phone. The touchpad sits where the thumb rests, low on the screen and two thirds wide on the side of the hand; the volume is next to it on the inner side, Back just above it on the side of the hand; the apps, Sound, power, play, input and channels are at the top, with a gap under the apps so the rest sits lower. Where the screen has room, the whole remote, apps included, goes down by up to 59 px, so the centre of the touchpad comes under the thumb. Keys that do harm when pressed by mistake sit away from the keys used most: Power at the inner end of its row, next to Input, Sound and Keyboard only; Menu between Back and Home; Mute above Vol+ ([why the keys are where they are](docs/smart-layout.md)). **Hand**: Right hand (default) or Left hand, the mirror image. |
| **Touch** | everyday use, two hands | A touchpad: swipe moves the focus, tap is OK. Hold the finger pushed in one direction and it keeps scrolling, faster the further you push. Swipes lock to one axis and a small step back does not trigger the opposite key. |
| **Future** | the neon look | The volume buttons become a bar with a live number, and the channel buttons become a number pad: type the channel number. |
| **90s** | button lovers | A classic button remote: number pad, a D-pad cross with OK instead of the touchpad, raised rubber-style keys. |
| **Simple** | anyone, at a glance | Only a large D-pad with OK, Back, Home, volume, mute and power. Everything else is hidden. Chosen from a short review of remote usability sources: few large keys and a physical-style D-pad are what people get on with best. |

Every layout also has, unless it hides them on purpose:

- **Keys**: Back, Home, Menu, Standby, Play/Pause, Input, Volume (up, mute, down), Channel up and down, and Language, next to the Keyboard key: the next audio track (`KEYCODE_MEDIA_AUDIO_TRACK`; its name in the link is `Audio`), so a film or channel that carries two can switch to the original language while it plays. It does something only where the app on screen handles the key; the Simple layout leaves it out. Every key with an icon has its word under it.
- **Second confirmation**: the buttons that the phone cannot undo, or that take a protection away, ask before they act: Standby, Turn off completely, Clean restart, Revoke all permissions, Bluetooth (both ways), Key expiry to NEVER, unblocking the microphone or the camera, and Use the new address. Cancel sends nothing. The other keys and switches act at once, on purpose: a question on every tap would soon be answered without reading.
- **Standby and off are two buttons**: Standby, the red key of the remote (named Power until 3.2.0), sends Android's power key (`KEYCODE_POWER`): Android stays in memory and the TV comes back on the last screen. The key is a toggle: a TV already in standby that still answers wakes up. **Turn off completely**, in the settings next to Clean restart, asks Android to shut down (`reboot -p`), so the next start is a full one; half a minute later the page looks whether the TV still answers and says so. Neither can be undone from the phone. The complete turn off works on the tested Philips (tried by the owner on 2026-12-23) and on six virtual TVs. Other TVs may start again by themselves, or need the plug to come back.
- **App launchers**: Netflix, Prime, YouTube, Spotify, Twitch, the launcher. Opening an app closes the other apps in the list, to free the TV's small RAM. Nothing runs in the background by design.
- **Sound presets**: Voice, Movie, Night, Normal. They write the TV's own sound settings. Normal writes the values the tested TV had before the first preset (0, 0, 50, 50); your TV's own earlier values are not saved. The preset the TV has now is marked (blue outline), read from the TV when the page opens, after a tap and when it comes back to the screen; that the TV stores the values is read back, how it sounds is for your ears; if the four values were changed by hand on the TV and match no preset, none is marked.
- **Song panel** (in the settings, under Layout), off until the owner switches it on: **What's playing?** asks the TV, read-only, what its apps say they are playing, the title, artist and album that a music or video app gives Android (`dumpsys media_session`, filtered on the TV so only the app, its play state and that text leave it). Nothing is heard: no microphone, no recording. Nothing is kept, and nothing leaves your home. An app that says nothing, as many films and ads do, shows nothing. The **Song finder** switch is on the owner page only; its choice is kept in `songfinder.txt`, and switching it is recorded in the owner panel and the alerts. Android 14 writes the play state as a word and earlier versions as a number: both are read.
- **Privacy panel** (in the settings, under Song): what the TV itself reports about cameras and microphones, whether a camera and a microphone are found, two switches that block them for every app, and one button that revokes the microphone and camera permission from every app. Details below.
- **Security panel** (in the settings, under Privacy): a read-only check of the TV's settings (the VPN in use included; on the owner page you can mark the apps you trust), the network ports it listens on, a switch for the Cast receiver, a switch for the ad limit request, a switch that turns off five unused system services, a switch for the expiry of accepted adb keys and a switch for Bluetooth. Details below.
- **Known flaws** (in the settings, under Security): the age of the TV's last security patch, the known Android flaws it has no fix for, and for those usable from a distance the way each one reaches the TV, marked in colour: SOLVED BY THIS APP, CLOSED and NOT PRESENT (green), NEEDS AN APP (yellow), OPEN (red). A count per mark at the top, then one line per way with its number; the arrow opens the reason and the CVE numbers. Details below.
- **Optimize TV** (in the settings, under Known flaws): free memory, free storage and time since the last full start, with one button that cleans up and shows the numbers before and after. Details below.
- **Owner view**: the same remote plus a live status panel (TV reachable, our apps in the TV's memory with their size, free RAM, adb shell state, how long the remote has been running, commands sent and dropped, the time to hand one to adb (not the time the TV takes), wrong-secret attempts, lockouts, app pairings by ticket, traffic watch, live records: refused requests, unexpected traffic and app pairings). Counters and records live in memory only, unless you created `alerts.txt` (see the files below).

<details>
<summary><b>The Future volume bar in detail</b> (speed, safety limits, night)</summary>

<br>

- **Drag** up or down anywhere on it: 3 px per step, relative to where the finger landed, so a touch alone never jumps the volume.
- **Speed**: the number follows the finger at once and the TV walks to it. The tested TV ignores a direct "set volume" (`cmd media_session volume --set` and `--adj` do nothing) and only obeys the volume key, so the page asks for up to 5 key presses per request (the first leaves the moment the finger moves; the presses of one request run side by side), sends the next request only when those are done and always towards the newest number. Nothing queues up, a change of direction takes effect at once, and the TV moves at about 8 steps per second, the fastest it accepts them. When it has caught up the real level is read back.
- **Safety limits** (`VOL_LIMITS` at the top of `remote_fast.py`):

  | Limit | Default |
  | --- | --- |
  | Highest volume the bar can reach by day | 50 |
  | Highest volume at night (22:00 to 07:00) | 30 |
  | Most steps up in one drag | 10 |
  | Lowering | never limited |

  The number turns amber at the limit.
- **Night, anonymously**: night is decided by the phone's own clock inside the page. No time, place or time zone is asked of any service, nothing is sent and nothing is stored.

</details>

<details>
<summary><b>The Privacy panel in detail</b> (what is a real block and what is not)</summary>

<br>

- **What it shows**, read from the TV each time the panel scrolls into view (it takes the TV about 2 seconds) and never stored: Camera found or not found, Microphone found or not found (built in, USB, Bluetooth, headset inputs), the apps that hold the microphone permission and the apps that hold the camera permission, and the system parts that hold one too (Android lists them apart from the apps, and Revoke does not touch them).
- **What the switches do**: they turn on Android's own system-wide blocks (`cmd sensor_privacy`, Android 12 and later). While a block is on, Android gives apps silence or a black picture, whatever permission they hold. After a press the page asks the TV again and shows the state the TV reports, never an assumed one.
- **Greyed-out controls**: a switch with nothing to act on is greyed out and says why ("Camera: not found", "No permissions to revoke"), so the panel reads at a glance. A block that is already on stays clickable so it can always be turned off. This is done in the page; the server does not re-check the TV before a switch. Note for TVs that accept a USB webcam: the camera switch wakes up as soon as one is plugged in and the panel is opened again.
- **Revoke all permissions**: one fixed command that runs on the TV, walks the TV's own app list and takes the microphone and camera permission away from the apps that hold it (`pm revoke`). Android can refuse for a part of the system: the panel reads the list again afterwards, so an app that kept it still shows. Android closes an app when it loses a permission, so an app you are watching may restart. There is no "give back" button: an app asks again the next time it wants the permission, and you decide then.
- **Checked on the tested TV**: the TV accepts both blocks, stores them and reports them back, and turning them off restores the previous state. The tested TV reports no camera and one built-in microphone input. Revoke all was run on it: an app that held the microphone permission no longer held it afterwards, read back from the TV.
- **Not checked**: no recording was made to prove that an app really gets silence while the block is on; that part is Android's own enforcement. A block that is on survived a restart on Google's TV systems (see [docs/virtual-tvs.md](docs/virtual-tvs.md)); on a real TV it was not tested (the panel shows the real state when you open it). A microphone that does not go through Android (for example one handled only by the TV maker's firmware, or perhaps the one inside the TV's own remote) is outside this switch. System parts that share one Android identity were missing from the list until 3.2.0: on every virtual TV, Android's own screen (System UI) holds both permissions, and Android does not let them be taken away.
- **Side effect**: with the microphone blocked, voice search should not hear you until you allow it again. Not tried with the voice button of the TV's own remote.
- **Three states, in all three panels** (Privacy, Security, Optimize): "Asking the TV...", the answer, or "The TV did not answer.". The last one also covers a request that never reached the remote's computer (phone off the Wi-Fi, computer asleep), so a panel never stays on "Asking the TV..." and a button never stays on "Revoking..." or "Optimizing...". Scroll the panel out of view and back to ask again.
- The panel changes nothing else: no app is disabled, enabled or uninstalled.

</details>

<details>
<summary><b>The Security panel in detail</b> (what it checks, what the switches really do)</summary>

<br>

- **The check**, read from the TV when the panel scrolls into view and never stored, one line each, marked `ok` or `CHECK`: accessibility services (they can read the screen), apps that read notifications, apps allowed to install apps, apps that see what you use, the VPN, location, voice hotword. `CHECK` means "worth a look", not "wrong": a launcher that shows what is playing reads notifications on purpose. When Free My TV is installed, one more line shows its version (read with `dumpsys package`, nothing is sent anywhere, so the remote does not check for newer releases: see "Optional: the Free My TV home screen"). That line turns to `CHECK ... TURNED OFF on the TV (disabled)`, or `(suspended)`, when the TV has turned Free My TV off: Google Play Protect can do that to an app it rates as harmful ([Free My TV issue #611](https://github.com/simbasjungles/free-my-tv/issues/611)), and a TV whose home screen is off may then show none. Before 2.1.4 it said `ok` even then, because the version can be read from an app that is off. The remote reads both ways an app can be off (the list of disabled apps, and "suspended" in `dumpsys package`), because how Play Protect does it is not documented; it changes nothing on the TV. Not yet seen on a TV: recorded answers only. Free My TV (1.5 and newer, checked in the manifests of 1.5.0 and 2.0.0) also shows under apps allowed to install apps, because it updates itself from its GitHub releases (Android still asks before each install).
- **VPN line**: a VPN app sees all the traffic of the TV, so the check names it. It shows the app set in the TV's settings as "always-on VPN" (with `always on`, and `no traffic outside it` when the TV blocks everything that does not go through the VPN) and the app behind each VPN connected now, found by the user id Android gives as its owner. The TV's description of its networks names that owner from Android 11; on an older TV only the always-on app shows. Read from the TV's settings and from `dumpsys connectivity`; not yet tried on a TV with a VPN.
- **Trusted apps** (owner page only): under the check, one button `Trust: <app>` for each app the check names. Use it only for an app you installed yourself and know why it needs this access: the VPN app you chose, a home screen that shows what is playing. A trusted app counts as `ok` and is named apart (`ok    VPN (...): trusted by the owner: <app>`); an app nobody trusted still makes the line `CHECK`. Tap `Trusted: <app>` to take the trust back. Trusting changes nothing on the TV and gives the app nothing: it only changes what the check says. The names are kept in `trusted.txt` next to the remote, one per line; only an app the last check named can be added (the phone cannot write a name of its own), at most 100, and each change is recorded in the owner panel. A paired phone sees the trusted names in the check but has no buttons.
- **Open doors on the home network**: the ports the TV listens on, with a name for the well-known ones (Cast, the Android TV remote service, network debugging, which is what this remote uses) and `unknown` for the rest, each followed by who holds it open: the app, the system program, or "the system". So an unknown port is never anonymous: you see which app to close or remove. Read-only.
- **The `?` next to each switch** (Privacy and Security panels, and next to Revoke all permissions, Optimize now, Clean restart and Turn off completely): a tap shows under the row, in two or three lines, what that switch or button does and what it costs (for example: Bluetooth off also stops a Bluetooth remote); a second tap hides it. The text is written in the page, nothing is asked of the TV, and the switch or button itself is not pressed. The full detail is in these notes.
- **Cast switch**: turns Google's Cast receiver off (`pm disable-user`) and on again (`pm enable`, then its service is started). Off means nobody on the Wi-Fi can send video to the TV with Google Cast, you neither. Other ways are not touched: an app linked to a phone by a code, Spotify Connect, the TV maker's own screen mirroring. Nothing is uninstalled. Measured on the tested TV: off closes the three Cast ports at once; on brings them back within seconds.
- **Ad limit request switch** (called Ad personalisation until 3.2.0): writes or removes the setting `limit_ad_tracking`; `SET` means the TV stored it, nothing more. The only maker found that documents this setting is [Amazon, for Fire TV](https://developer.amazon.com/docs/policy-center/advertising-id), and it says other devices do not have it. On a TV with Google the choice that counts is in the TV's own menu, Settings, Privacy, Ads ([Google's page](https://support.google.com/androidtv/answer/10012572)): make it there. The remote cannot read or change that one.
- **Unused services switch**: turns off five system parts with `pm disable-user` and back on with `pm enable`, all five at once. On Google's own Android TV 13, 14 and 16 those parts, except the last one, have other names (`com.google.android...`): both are covered since 3.2.1 (the tested Philips has Android's own names). Before, on such a TV, only the fifth was turned off and the button said `OFF`. All five are marked "Recommended" for removal in the [Universal Android Debloater NG](https://github.com/Universal-Debloater-Alliance/universal-android-debloater-next-generation) list: the three Privacy Sandbox services (advertising, personalisation on the device, learning from usage data), the "device nearby" pop-ups and the Android TV remote service (phone apps used as a remote; off closes its ports 6466 and 6467, and the Google TV phone app can no longer act as a remote). Until 3.1.0 a sixth was in the list, `fusion.android.tv.demo`, as the shop demo of Philips TVs; on the tested TV it is a system app that handles the Input key message (`TV_INPUT_BUTTON`) and holds the TV input permissions, as a note in the [Free My TV](https://github.com/simbasjungles/free-my-tv) code warned, so it is no longer turned off, and On turns it back on where an older version turned it off. Nothing is uninstalled; a package the TV does not have is skipped. The button says `on` while at least one of them is on, and `none found` when the TV has none of them. Fewer running parts means less code a flaw can be reached through; it fixes no flaw.
- **Loading and no answer** (Privacy, Security, Known flaws and Optimize panels): the switches start greyed. A panel asks the TV just before it scrolls into view; the first time its switches read `Cast: ...`, and the moment the TV answers they show its real state. Scrolled back to later, a panel keeps showing the last answer and its switches stay usable; if that answer is more than 30 seconds old the TV is asked again, and the panel changes only when the new answer comes. If it does not answer (link just restarted, Wi-Fi, TV in standby) they stay greyed and read `Cast: ?`, and the text says `The TV did not answer. Tap here to try again.`; tapping the text asks again. A switch is never shown as off because nothing came back.
- **A switch at work**: from the tap until the TV reports the new state, a switch of the Privacy, Security and Song panels says what it is doing (`Bluetooth: turning off...`) with a turning circle, and all the switches of its panel are off: more taps send nothing. The TV is asked again until it reports the new state, for about 15 seconds at most. If the press was not sent, or the TV still reports the old state after that, a `CHECK` line at the top of the panel says so.
- **Link warning and Reconnect TV**: every 20 seconds the page asks how adb sees the TV (`adb devices`). When it is not `device`, a red bar at the top says why: `unauthorized` (the TV has not accepted this remote's key: accept the prompt on the TV and tick Always allow, only the TV's own remote can do that), `offline` or `none` (not connected). The bar has a **Reconnect TV** button, which runs `adb connect` and drops the open shell (never `kill-server`). Also, every 5 seconds the remote itself reconnects when the TV is `offline` or `none`; an `unauthorized` TV is left alone, because connecting again only raises another prompt. A key is dropped rather than sent late: while another key is still reaching the TV it waits at most 1 second, a key that needs a new link is dropped when the TV takes more than 3 seconds to connect, and a link that stops taking keys is closed after 2 seconds and the key goes through a new one. The limit of this: a key already handed to adb when the Wi-Fi stalls can still arrive when it comes back, and the remote is not told. A dropped command is counted in the owner panel and is never saved as a kept choice.
- **Bluetooth switch**: turns the TV's Bluetooth radio off (`cmd bluetooth_manager disable`; before Android 13, where that does nothing, `svc bluetooth disable`) and on again. Off closes the flaws that arrive over Bluetooth radio range; Bluetooth remotes, headphones and speakers stop working. Measured on the tested TV: off this way does not survive a TV restart, which is why the choice is kept (next point).
- **Kept choices**: the last press of the Unused services and Bluetooth switches is saved in `choices.txt` next to the remote. The remote asks the TV every 5 seconds how long it has been on; when that number goes down the TV has restarted, and the remote reads the TV, writes down every kept choice the TV undid and sets it again. It does the same when the remote starts. While Bluetooth is kept off, the same question every 5 seconds also asks whether Bluetooth is on (`settings get global bluetooth_on`): found on, at a restart or at any other time, it is set off again at once, at most once a minute, so a TV that keeps turning it on cannot keep the remote busy. To use Bluetooth, press On in the Bluetooth switch: turned on from the TV's own settings it goes off again within seconds. The same change is told in the owner panel and the alert at most once in 10 minutes; `tv-changes.log` keeps every one. "Set back" is written only after the TV, asked again, follows the choice; if it does not, the line and the alert say `NOT set back`. The remote knows only that the change was not its own: it reads the same whether the TV or a person in the TV's menu made it. Each undone choice is shown in the owner panel and added to `tv-changes.log` (date, time, what changed). For Bluetooth the remote first asks the TV why, read-only, and adds what the TV records: the reason it last started (`sys.boot.reason`) and the newest line of its Bluetooth enable log, which says which app turned the radio on and the reason it gave, for example "Bluetooth was on again (TV start reason: reboot,ota; turned on by: android, system boot)". The filter runs on the TV, so the radio's address and name, which the same log prints, never leave it; if the TV does not answer within 12 seconds the line is written without the why. What the remote cannot do: Bluetooth is on while the TV starts, until the TV answers adb, and while the remote is off nobody sets it off. Only the TV itself could keep it off, and on the tested TV it cannot: there the factory app of the chip maker (`com.mediatek.tv.factory`), which runs as Android's own system user with fixed Bluetooth permissions, turns it on at every start, and the TV refuses Android's Bluetooth ban over adb. Why, what was tried, and the Bluetooth fixes that make it matter: [docs/proofs/bluetooth-2026-12-14.md](docs/proofs/bluetooth-2026-12-14.md). Seen on the tested TV on 2026-12-02: at a night restart it turned Bluetooth on again and re-enabled `fusion.android.tv.demo` (see Unused services), without a message. Seen again on 2026-12-12, in the morning after the update to 3.0.1: the remote found Bluetooth on again and set it off, but could not yet say why, which is why it now asks. With no saved choice the TV is never touched. At the same looks the remote also reads four packages it only watches and never changes: the TP Vision usage statistics `org.droidtv.candeebug` and `org.droidtv.gel`, and the Google partner pings `com.google.android.partnersetup` and `android.autoinstalls.config.tpv.device`, turned off on the tested TV with the home screen app. Found on, each is told in the owner panel and the alert (at most once in 10 minutes) and written to `tv-changes.log` as "not changed"; off or not installed, nothing is said. Turning one off again is the owner's decision, from the home screen app or the TV's settings.
- **Key expiry repair**: with a saved choice in `keys.txt`, opening the Security panel compares it with the TV and, if a TV update or reset put the factory value back, sets it again and reads it back. With no saved choice nothing is changed. This also works only while the remote's key is still accepted.
- **Key expiry switch**: Android forgets "always allow" adb keys that have not connected for 7 days (setting `adb_allowed_connection_time`, factory 604800000 ms) and the remote then shows `unauthorized` until someone presses OK on the TV. The button shows the TV's current value and toggles `NEVER` (0, accepted keys stay) and `7 days`, with `settings put global`. The choice is saved in `keys.txt` and applied again each time the remote starts, so a TV update or reset that restored the 7 days is repaired at the next start. Nothing is changed until the button is pressed once. Limit: the remote can set this only while its own key is still accepted; after an expiry, only the physical TV remote can accept the key again. Trade-off: accepted keys no longer expire, so keep the accepted keys on the TV limited to the ones you know.
- **Not covered**: data collection by the TV maker and Google's "usage and diagnostics" are not readable over adb; check them in the TV's own privacy menu. The age of the security patch is in the Known flaws panel.

</details>

<details>
<summary><b>Optimize TV and Known flaws in detail</b> (what they do, what they cannot do)</summary>

<br>

- **What it shows**, read from the TV when the panel scrolls into view and never stored: memory free, storage free, the time since the last full start (time in standby included, so it is not how long the screen has been on), the Android version and the date of the last security patch with its age in months.
- **Optimize now** runs one fixed command on the TV. First it closes the streaming apps of the remote's app list that are not on screen (the TV itself reports which app is on screen, and that one is skipped; if the TV does not say, nothing is closed). Music playing behind another app stops. This catches an app the TV started by itself after a restart, or one left open when another was opened from the TV's own menu. Then two steps that are safe on any Android TV: `am kill-all` ends background processes that Android itself marks as safe to end (never the app on screen), and `pm trim-caches` asks every app to drop its cache files. Then the TV is read again and the change is written next to each number.
- **Measured on the tested TV**: the memory step freed almost nothing (this remote already closes the other apps when it opens one), the cache step freed 146 MB of storage. Caches are rebuilt as apps need them, which means new writes to the TV's storage, so this is not a button to press every day.
- **Clean restart**: after a confirmation it takes a picture of what matters (the privacy blocks, who holds the microphone and camera permission, the security settings with Bluetooth, the unused services and the VPN, and who holds a port open), runs the same clean-up, restarts the TV, waits until it answers again, then takes the picture again and lists what is more exposed than before. It sees only the things in that list. Until 3.2.0 it did not compare Bluetooth, the unused services and the VPN, and could say "nothing is more exposed" with Bluetooth on again. If the list is not empty it tells you to unplug the TV (Standby leaves Android in memory). The picture lives in the page for those few minutes only; nothing is saved on the phone or on the server, so keep the page open until it reports.
- **Measured on the tested TV**: back and answering after 68 seconds, network debugging came back by itself, what the page compared then was unchanged (Bluetooth was not compared, and it does come back on this TV: see "Kept choices"), and free memory went from 476 to 703 MB. If a TV does not bring network debugging back by itself, this remote cannot reach it until it is turned on again in the TV's menu: the page says so after 5 minutes.
- **Not automatic on purpose**: the remote never turns the TV off by itself after a restart. It shows what changed and leaves the decision to you, because a TV in standby usually cannot be turned on again over the network.
- **After a week without a restart** the panel suggests a clean restart.
- **What it cannot do, plainly**: nothing here changes what wears a TV out. Panel hours, brightness and heat are outside adb's reach on the tested TV (it reports no temperature), and no app is disabled, removed or re-enabled by this button.
- **Security patch age**: counted with the phone's own clock, nothing is looked up online. Android publishes security fixes every month, so each month of age is one round of fixes the TV does not have. Past six months the panel shows a warning and points to the section below. It is an age, not a vulnerability scan.
- **Known fixes the TV does not have**: the remote ships a list (`cve_data.json`) of the fixes rated Critical or High in the official Android Security Bulletins since January 2023, each with its CVE number, the part of Android, the kind of flaw and the Android versions it applies to. The server counts the ones published after the TV's patch month for the TV's Android version and the panel shows how many are critical, how many high, and the CVE numbers of the ones usable from a distance (RCE). Nothing is looked up online while the remote runs.
- **An Android version out of support**: when the TV's Android version is in none of the last three bulletins of the list, the panel says so first, in red (`Android <version> no longer gets security fixes: the bulletins stopped listing it after <month>`): flaws found since then are not counted, and no update will fix them.
- **Known flaws panel: what this remote closes and what it does not.** The security patch, the known flaws and the parts still updated through the store have their own panel, so they are no longer hidden under Optimize. The flaws usable from a distance are grouped by the way they reach the TV, and each way is marked from what the TV reports now. At the top, one count per mark (for example `OPEN 7`, `? 3`, `NOT PRESENT 3`); then one line per way with its number, open ones first, in red; tap the arrow of a line to see why and the CVE numbers. The parts still updated through the store fold the same way:

  | Way in | Mark | Why |
  | --- | --- | --- |
  | NFC (a reader a few centimetres away) | NOT PRESENT when the TV reports no NFC reader, OPEN when it has one | read on the TV (`pm has-feature android.hardware.nfc`) |
  | Bluetooth (radio range) | SOLVED BY THIS APP while off after the Bluetooth switch of the Security panel turned it off; CLOSED while off for another reason; OPEN while on | the switch turns it off and the remote keeps it off after the TV restarts |
  | Network debugging | OPEN, always | this remote needs it on. Only your own network keeps strangers away: see "When updates stop". With Wireless debugging on too, the panel says to turn that one off |
  | Wi-Fi (a device on the same wireless network) | CLOSED while Wi-Fi is off on the TV, OPEN otherwise, also when the TV does not say | read on the TV (`wifi_on`). The remote cannot close it: a TV on a network cable can have Wi-Fi switched off in its own menu; on Wi-Fi, a network of its own keeps other devices away |
  | Content that apps open (videos, fonts, protected streams) | OPEN | fewer apps make it smaller; the remote cannot close it |
  | Way not determined | ? | the bulletin does not say enough |
  | An app on the TV (privilege, data and crash flaws, counted, not listed) | NEEDS AN APP | they need an app already running on the TV. The remote closes none of them: few apps, from makers you trust, is what helps. The Security panel shows which apps can install apps, read the screen or read notifications |

  Some of these fixes also come with a Google Play system update, which does not need the TV's maker. The bulletins list which ones, and the panel names them with the date of the TV's own update: older than the fix, "so it does not have it"; newer, "may be in already", because Android does not say which parts it changed. That never turns a mark into CLOSED. Of the seven open flaws of the tested TV, three have one: CVE-2026-0073 (2026-05), CVE-2026-28609 (2026-09) and CVE-2026-49878 (2026-10). The other four (CVE-2026-49919, CVE-2026-58822, CVE-2026-58857, CVE-2026-58868) need new firmware from the maker.

  "By this app" is written only where a switch of this remote did it (Bluetooth). Until 3.2.0 the flaws that need an app were marked "reduced by this app": the remote only shows a list, which reduces nothing, so that credit is gone. NFC on a TV without a reader is marked NOT PRESENT: there is nothing to close, and nothing is credited to this app. A way is marked closed only on what the TV reports: when it does not say (no answer about Bluetooth or NFC) the mark is "?", never CLOSED. Network debugging is marked open on purpose. The flaw there, CVE-2026-0073, is in how Android checks the certificates of Wireless debugging, and it is easy to read that the older way, port 5555, is not touched. On Google's TV systems (Android 12, 13, 14 and 16) port 5555 also takes certificates, with Wireless debugging off: the same check can be reached there. The flaw itself was not tried. Until the TV has the fix (security patch or Google Play system update of 2026-05 or later), treat every device on the TV's network as able to control the TV.
- **How they arrive**: the bulletins have no column for it. A short table in `remote_fast.py` (`REACH`) holds the ones read by hand from the component each bulletin names, and any flaw not in it is counted as not determined. Checked on the tested TV (Android 14, patch 2025-07): of 15 such flaws, 3 NFC, 2 Bluetooth, 1 network debugging, 1 Wi-Fi, 5 content, 3 not determined, so turning Bluetooth off and keeping few apps closes or shrinks most of them.
- **How honest that list is**: it is only as fresh as the release (the panel shows the day it was made); flaws found later are not in it. The bulletins are written for all Android devices, so not every entry can be reached on a TV. Fixes in chips, the kernel and other maker-specific parts are not counted, because they depend on the hardware. Nor are the fixes Google makes only in a new Android release (the release notes, such as Android 17 QPR2): they do not say which older versions have the flaw. A fix listed only for a QPR release (such as `16-qpr2`) is not counted for a TV that reports `16`, because the TV does not say which QPR it runs. So the counts leave some fixes out. They can also be a little high: a fix that reached the TV through a Google Play system update is not subtracted. It is a list to judge the risk by, not a scan of the TV.
- **How the list is kept current**: before each release a maintainer runs `python make_cve_data.py`. It reads the official index of bulletins on source.android.com, downloads every bulletin page and takes the rows mechanically from the tables, nothing is typed by hand; it stops without writing if the site cannot be read or its layout has changed. It is the only Python script of the project that goes on the internet, and it is not part of the running remote or of the download.
- **Parts the store can still update**: three parts of Android can keep getting fixes from the app store even after the TV maker has stopped (look at their dates to see whether they do): the WebView (the web engine inside apps), Google Play services and the "Google Play system update". The panel shows the WebView version and the dates of the other two with their age. They do not replace system patches, but while they are fresh a good share of the usual ways in stays patched. A date that is far behind means that layer has stopped too.

</details>

<details>
<summary><b>How the page fits your screen</b></summary>

<br>

- Every layout is scaled as one piece (between 0.7 and 1.6 times) to the screen as it is with the browser bars showing (address bar at the top or at the bottom, notch and home indicator), so a normal phone shows the whole remote without scrolling and a tablet shows it larger.
- It is sized when the page opens, when the layout changes and when the phone is turned, never while scrolling. Very small screens and phones held sideways stop at 0.7 and scroll.
- The first screen is the remote only. The settings (the Layout control and, for the owner, the status panel) start below it. Keys act the moment they are touched, so start a scroll on the small arrow strip under the remote, or tap that strip to jump to the settings. The Sound presets and the buttons of the settings act only on a full tap (touch, then lift on the same button), so a scroll that starts on them changes nothing.

</details>

## Home setups, drawn

Phone and TV are always on your home network. What changes is where the computer sits.

<p align="center">
<img src="docs/setups/pc-wifi.svg" width="360" alt="Computer on Wi-Fi: works, tested">
<img src="docs/setups/raspberry-pi.svg" width="360" alt="Raspberry Pi on Wi-Fi: works, tested">
<img src="docs/setups/pc-cable.svg" width="360" alt="Computer on a network cable: should work, not tested">
<img src="docs/setups/pc-powerline.svg" width="360" alt="Computer behind a powerline adapter: should work, not tested">
<img src="docs/setups/second-router.svg" width="360" alt="A second router with its own network: not supported">
<img src="docs/setups/guest-wifi.svg" width="360" alt="Guest Wi-Fi or client isolation: not supported">
<img src="docs/setups/away.svg" width="360" alt="Phone away from home: not supported">
</p>

On a phone the pictures stack one under the other; on a wide screen they sit side by side.

## The quick way (Windows)

For a Windows computer that stays on at home: no Raspberry Pi needed. **You need:** a Windows 10 or 11 computer, an Android TV or Google TV, a phone, all three on the **same Wi-Fi** (not a guest network). About 10 minutes, everything free. Do the steps in order and do only what each one says.

**A. On the TV (once).**

1. Open **Settings**, then **About** (on some TVs: **System**, then **About**; or **Device Preferences**, then **About**).
2. Go down to **Build** (or "Android TV OS build", or "Build number"). Press **OK** on it **7 times**, until the TV says you are now a developer.
3. Press **Back** once. Open **Developer options**.
4. Switch **USB debugging** to **ON**. If you also see **Network debugging** (or "ADB debugging"), switch it **ON** too. Leave **Wireless debugging** OFF: this remote does not use it, and it is one more door on your network.
5. Leave the TV **switched on**.

**B. On the computer.**

1. Open **[the latest release](https://github.com/sga95/tv-remote/releases/latest)**. Under **Assets** click **tv-remote-&lt;version&gt;.zip** (for example `tv-remote-2.0.0.zip`). The file goes to your **Downloads** folder.
2. Open **Downloads**. Right click the zip, choose **Extract All...**, then **Extract**.
3. A folder opens. Open the folder **tv-remote-&lt;version&gt;** inside it, until you see the file **install.cmd**.
4. **Double-click install.cmd.**
   - A blue box says "Windows protected your PC": click **More info**, then **Run anyway**. (The file is plain text: to read it first, right click it, **Edit**.)
   - The first time it installs three free programs (Python, Android platform-tools, Git for Windows) with winget, the installer that comes with Windows. Each time Windows asks "Do you want to allow this app to make changes to your device?": click **Yes**.
   - If the black window says "Close this window and double-click install.cmd again": close it and **double-click install.cmd again**. If it does not say that, it simply goes on.
5. The window now sets everything up:
   - "Is this your TV?": press **Enter**.
   - **Look at the TV**: a box says "Allow debugging?". Tick **Always allow from this computer**, then choose **OK**.
   - If Windows asks whether Python may use the network: tick **Private networks**, click **Allow**.
6. At the end the black window shows a **big square (QR code)**. Leave it open.

**Not tested yet:** `install.cmd` is checked by the tests but has not yet run on a real Windows computer. If it stops, follow [the step by step guide](#get-it-running-step-by-step): the same work, one step at a time.

**C. On the phone.**

1. Open the **camera**, point it at the square, tap the link that appears.
2. The browser warns that the connection is not private. That is expected: your own computer made the certificate ([Step 7](#step-7-pair-the-phone-with-its-camera) says why).
   - iPhone (Safari): tap **Show Details**, then **visit this website**, then **Visit Website**.
   - Android (Chrome): tap **Advanced**, then **Proceed**.
3. The remote opens. Put it on the home screen (it gets the remote's own icon, and on the iPhone it opens full screen, without the address bar):
   - iPhone (Safari): tap **Share** (the square with the arrow), then **Add to Home Screen**, then **Add**.
   - Android (Chrome): tap **⋮**, then **Add to Home screen**, then **Add**.

**Done.** The remote starts by itself every time you sign in to Windows: keep the computer on while you use it. An app instead of the page: [the iPhone app](#iphone-ios-15-or-later) (it needs an Apple ID).

- A second phone, or the square was too late (it works **once**, for **10 minutes**): double-click **install.cmd** again, it keeps everything and shows a new square.
- Remove the start at sign-in: "Running on Windows" below. Check that the download is the real one: [Step 3](#step-3-check-that-it-will-work-here-then-download-the-remote-and-check-it-is-the-real-one).
- Something does not work: the black window says what to do; more in [When something does not work](#when-something-does-not-work).
- On a Mac, on Linux or on a Raspberry Pi, or to do each step yourself: the step by step guide below.

## Get it running, step by step

The same work as `install.cmd`, one step at a time, on Windows, a Mac or Linux. **You need** a computer that stays on while you use the remote (Windows, a Mac or Linux; the steps below are written for Windows, and "Running on a Mac" and "Running on Linux" further down give the same steps with their commands), an Android TV or Google TV on the same Wi-Fi, and a phone on that same Wi-Fi (not a guest network). About 20 minutes. Everything is free. Tested on Windows 11 and on a Raspberry Pi 5 with Alpine Linux (see "Running on a Raspberry Pi" below). Take the steps in order. After each step there is **what you should see**; if you see something else, go to **If not**. Every step also works for most Android TV brands (Sony, Philips, TCL, Hisense, Xiaomi, Nvidia Shield and others); only the menu names differ a little.

### Step 1. Switch on debugging on the TV

**Do:** On the TV open Settings, then About (sometimes System, then About). Find **Build** (it can be called "Android TV OS build" or "Build number"). Press OK on it **7 times**. A message says you are now a developer. Go back one level, open **Developer options** and switch on **USB debugging** and, if you see a separate switch, **Network debugging** (also called "ADB debugging"). Leave **Wireless debugging** off: this remote does not use it. Then find the TV's address: Settings, Network, your Wi-Fi, **IP address**. It looks like `192.168.1.50`. Write it down.

**You should see:** the debugging switch is ON, and you have a number like `192.168.1.50`.

**If not:** no Developer options after 7 presses: press the Build line again (some TVs need 10 presses) or look under Settings, Device Preferences, About. No IP address: your TV may show it under Network, Advanced.

### Step 2. Install three free programs

**Do:**
1. **Python**: go to python.org/downloads, download and run the installer. On its first screen **tick "Add python.exe to PATH"**, then Install.
2. **Android platform-tools** (it contains `adb`): go to developer.android.com/tools/releases/platform-tools, download "SDK Platform-Tools for Windows", right click the zip, Extract All, and put the folder `platform-tools` in your user folder (`%USERPROFILE%\platform-tools`; to open your user folder, type `%USERPROFILE%` in the address bar of File Explorer). Not straight on `C:\`: every account on the computer can change what is there.
3. **Git for Windows** (it brings OpenSSL, which makes the certificate): go to git-scm.com, download and run the installer, press Next until it ends.

Now open **PowerShell**: press the Windows key, type `PowerShell`, press Enter. Type these three lines, one at a time, pressing Enter after each:

```
python --version
& "$HOME\platform-tools\adb.exe" version
& "C:\Program Files\Git\usr\bin\openssl.exe" version
```

**You should see:** a version on each line (`Python 3.x`, `Android Debug Bridge version ...`, `OpenSSL ...`).

**If not:** "python is not recognised": run the Python installer again, choose Modify or Repair, and make sure "Add python.exe to PATH" is ticked; then close and reopen PowerShell. An error on adb: check the folder is exactly `%USERPROFILE%\platform-tools` (your user folder) and that `adb.exe` is inside it and that `adb.exe` is inside it.

### Step 3. Check that it will work here, then download the remote and check it is the real one

**First, check before you download.** Switch the TV on. Open github.com/sga95/tv-remote/releases/latest and download only `precheck.py`, a small file. Check it like the zip below (its SHA-256 is in the release notes), then run it from the Downloads folder:

```
python $HOME\Downloads\precheck.py
```

(On a Mac or Linux: `python3 ~/Downloads/precheck.py`.)

It only looks and changes nothing: this computer, the home network, and the TVs on it. It finds Android TVs the way a phone finds a TV to cast to, tells apart Samsung, LG, Roku and VIDAA TVs (they cannot be used), and tries network debugging on the home network. Addresses are shown by their last number only, so its output can be shared when asking for help. **You should see:** `READY` at the end. **If not:** it says `NOT READY` and what to fix first: do not download the remote yet, fix it and run the check again.

**Then download the remote.** On the same page download `tv-remote-<version>.zip`. On the same page copy the **SHA-256** line. Then in PowerShell (replace the file name with the one you downloaded):

```
Get-FileHash $HOME\Downloads\tv-remote-<version>.zip -Algorithm SHA256
```

**You should see:** a long line of letters and numbers that is **identical** to the SHA-256 on the page (capitals or small letters do not matter).

**If not:** if even one character differs, delete the file and download it again. Do not open it. If it still differs, stop and report it (SECURITY.md).

### Step 4. Unzip it and open a PowerShell window inside the folder

**Do:** right click the zip, **Extract All**, choose `Documents\tv-remote`. Open that folder in File Explorer, click on the **address bar** at the top, type `powershell` and press Enter. A blue window opens, already inside the folder.

**You should see:** a PowerShell window whose last line ends with `tv-remote-<version>>` or the folder's name.

**If not:** type `cd $HOME\Documents\tv-remote` and press Enter (use the folder name inside it if there is one more level).

### Step 5. Run the guided setup

**Do:** type this and press Enter:

```
python setup.py
```

It first asks which way: **1. All-in-one** (recommended, press Enter) or **2. Manual** (you type the TV address and choose each step; also `python setup.py --manual`). Then answer the questions. It finds adb by itself in your user folder's `platform-tools`; if it asks, type the full path of `adb.exe`. Then it **looks for the TV by itself** (about 10 seconds, keep the TV on) and shows it by name, for example `1. Living room (...), address ending ...50`: press Enter if it is yours. If it finds nothing, type the address from step 1. The setup **remembers the TV** by its identity (only its SHA-256, in `tv_id.txt`), so the remote finds it again if the router gives it a new address (see [When addresses change](#when-addresses-change)). **Now look at the TV screen**: a box asks "Allow debugging?". Tick **Always allow from this computer** and choose **OK**. Back in the window, press Enter if it says to.

**You should see:** the lines `1.` to `6.`, a line saying the TV answers, `all checks passed`, `Done. Next:`, and the question **Start the remote now and show the QR code for your phone?** Press Enter: that does step 6 and shows the code of step 7 in this same window.

**If not:** the setup says what is wrong in plain words and lets you try again. Fix it and press Enter, or type `s` and Enter to skip. You can run `python setup.py --check` at any moment to see everything that is wrong and what to do (it never changes anything). A STOP line about a file not matching means the download is damaged: go back to step 3.

### Step 6. Start the remote

**Do:** if you pressed Enter at the end of step 5, it is already running: go to step 7. Later, to start it again, type this in the folder, and **leave the window open** (closing it stops the remote):

```
python remote_fast.py
```

If Windows asks to allow Python through the firewall, tick **Private networks** and choose **Allow access**.

**You should see:** two lines with a link each: `Open on phone: https://...` (the **plain link**) and `Owner panel (remote + status): https://...` (the **owner link**). The file `admin.txt` holds the words of the owner link: the link is `https://<computer address>:8765/<those words>`. You do not need to type either of them: step 7 pairs the phone with a QR code.

**If not:** an error mentioning the certificate or `tv.txt`: run `python setup.py` again. "Address already in use": another copy is running, see the table below.

### Step 7. Pair the phone with its camera

**Do:** the window shows a black and white square, a QR code. On the phone (same Wi-Fi as the TV) open the **camera**, point it at the square and tap the link that appears. The browser says the connection is **not private** or **not secure**. This is expected: your own computer made the certificate. Tap **Advanced** (Safari on iPhone: **Show Details**), then **continue** or **visit this website**; before that, if you can, open the certificate's details and check that its SHA-256 fingerprint is the one the window shows under the square. Bookmark the page. No camera, or the code does not scan: type the line under the square into the phone's browser.

To pair **another phone** later, or when the code has expired: keep the remote running, open a second PowerShell window in the same folder and run `python setup.py --pair` (on a Mac or Linux: `python3 setup.py --pair`).

**Why this is safe.** The code holds a new random secret that works **once, for 10 minutes**, and only on the home network. The computer keeps only its SHA-256 (in `pair.txt`, readable by your user only) and erases it when it is used, or at the first try after it expired. Used or expired, it opens nothing, so a photo of the screen taken afterwards is useless. Whoever scans it first gets in: show it only to your own phone, and do not take a screenshot of it. Every pairing is listed in the owner panel ("phone paired with the QR code").

**You should see:** the remote with its buttons: the code opened the **owner page**, and that **paired the phone**. From now on the plain link also works on this phone.

**If not:** "not found" right away: the code was already used or is older than 10 minutes; run `python setup.py --pair` again. The page does not open, or a white or black page: see the table below. Typing the owner link still works too: `https://<computer address>:8765/<the words in admin.txt>`.

### Step 8. Try it

**Do:** tap **Volume +** on the phone.

**You should see:** the volume goes up on the TV.

**If not:** run `python setup.py --check` and do what it says first.

### Step 9 (optional). Start it by itself when you sign in to Windows

Double-click `install.cmd` in the folder: it registers the task and starts the remote (see "Running on Windows" below). Until then, run step 6 each time you want to use the remote.

<details>
<summary><b>Setup by hand</b></summary>

<br>

Put the TV address in `tv.txt` (and the adb path in `adb.txt` if adb is not on PATH), create `cert.pem` and `key.pem` for the computer's LAN address with OpenSSL, then run `python remote_fast.py`. The secrets are created on first start and kept in `token.txt` and `admin.txt`.

In between: `python setup.py --manual` asks for the TV address instead of looking for it, does each step with you and starts nothing by itself. At the end start the remote yourself, then pair the phone with `python setup.py --pair` or by typing the owner link from `admin.txt`.

</details>

<details>
<summary><b>Running on a Mac</b> (the same steps with Mac commands; not yet tried on a real Mac)</summary>

<br>

The remote is the same Python code on a Mac. These steps are written from how macOS works and checked against the code, but **no one has run them on a real Mac yet**: if something differs, please open an issue.

All commands go into **Terminal**: open Finder, Applications, Utilities, Terminal (or press Cmd+Space and type `Terminal`). Type one line, press Enter, wait for it to finish.

**Step 1 on a Mac:** the same, on the TV.

**Step 2 on a Mac. Two free programs** (OpenSSL is already part of macOS).
1. **Python**: python.org/downloads, the macOS installer, open it and press Continue until it ends.
2. **Android platform-tools** (it contains `adb`): developer.android.com/tools/releases/platform-tools, "SDK Platform-Tools for Mac". Double-click the zip in Downloads: a folder `platform-tools` appears. Move it into your home folder (in Finder: Go, Home).

Check:

```bash
python3 --version
```

```bash
~/platform-tools/adb version
```

**You should see:** `Python 3.x` and `Android Debug Bridge version ...`. **If not:** macOS says adb "cannot be opened because the developer cannot be verified": open System Settings, Privacy & Security, scroll down, choose **Open Anyway** next to adb, then run the line again.

**Step 3 on a Mac. Check, then download.** Download `precheck.py` from the latest release, check it and run it:

```bash
shasum -a 256 ~/Downloads/precheck.py
```

```bash
python3 ~/Downloads/precheck.py
```

The first line must print the SHA-256 shown in the release notes. Only when the check ends with `READY`: download the zip and check it the same way (`shasum -a 256 ~/Downloads/tv-remote-<version>.zip`).

**Step 4 on a Mac.** Double-click the zip in Downloads: a folder appears. In Terminal type `cd ` (with a space), drag that folder from Finder into the Terminal window, press Enter.

**Step 5 on a Mac.** `python3 setup.py`. It finds adb in your home folder by itself, looks for the TV, and at the end offers to start the remote and show the QR code.

**Step 6 on a Mac.** The first time, macOS asks two things. Answer **Allow** to both: "Do you want the application python3 to accept incoming network connections?" (the firewall: without it the phone cannot reach the remote) and "Terminal would like to find and connect to devices on your local network" (without it the remote cannot reach the TV). Pressed Don't Allow by mistake: System Settings, Privacy & Security, **Local Network**, switch Terminal on; and System Settings, Network, Firewall, Options, allow python3. The Mac must stay awake while you use the remote: start it with `caffeinate -i python3 remote_fast.py` (caffeinate is part of macOS and keeps the Mac awake only while the remote runs).

**Step 7 on a Mac.** The same QR code; another phone later: `python3 setup.py --pair` in a second Terminal window in the same folder.

**Start it by itself on a Mac (optional).** In Terminal, inside the remote's folder, paste this block. It writes a small start file for your user (no administrator rights), with the remote's output sent nowhere, so no secret ends up in a log:

```bash
D="$(pwd)"; P="$(command -v python3)"; F=~/Library/LaunchAgents/io.github.sga95.tvremote.plist
mkdir -p ~/Library/LaunchAgents ~/Library/Logs
cat > "$F" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>io.github.sga95.tvremote</string>
<key>ProgramArguments</key><array><string>/usr/bin/caffeinate</string><string>-i</string><string>$P</string><string>$D/remote_fast.py</string></array>
<key>WorkingDirectory</key><string>$D</string>
<key>RunAtLoad</key><true/><key>KeepAlive</key><true/>
<key>StandardOutPath</key><string>/dev/null</string>
<key>StandardErrorPath</key><string>$HOME/Library/Logs/tv-remote.err</string>
</dict></plist>
EOF
launchctl bootstrap gui/$(id -u) "$F" && echo "started, and it will start at every login"
```

Stop it and remove it: `launchctl bootout gui/$(id -u)/io.github.sga95.tvremote` and then `rm ~/Library/LaunchAgents/io.github.sga95.tvremote.plist`. Not tried: whether macOS asks the Local Network question again for a remote started this way. If the phone or the TV cannot be reached after a restart, stop it as above and start it from Terminal instead.

</details>

<details>
<summary><b>Running on Linux</b> (Ubuntu, Debian, Fedora and similar computers)</summary>

<br>

The same steps as on Windows, with the system's own packages. Open a terminal.

- **Step 2:** `sudo apt install python3 adb openssl` (Debian, Ubuntu, Raspberry Pi OS) or `sudo dnf install python3 android-tools openssl` (Fedora).
- **Step 3:** check with `sha256sum ~/Downloads/precheck.py`, run `python3 ~/Downloads/precheck.py`, and download the zip only after `READY`.
- **Steps 4 to 7:** `unzip ~/Downloads/tv-remote-<version>.zip -d ~/tv-remote`, go into the folder, then `python3 setup.py`. It ends with the QR code. Another phone later: `python3 setup.py --pair`.
- **Firewall:** if the system blocks incoming connections (ufw), allow the remote's port from the home network only: `sudo ufw allow from <your home network, for example 192.168.1.0/24> to any port 8765 proto tcp`.
- **Start it by itself:** the Raspberry Pi guides in `docs/agents/` set it up as a service (OpenRC, tested; systemd, given and marked not tested). Run the remote as your normal user, never as root.

</details>

<details>
<summary><b>Running on Windows</b> (autostart, firewall)</summary>

<br>

- Autostart: a scheduled task "TV Remote" runs `pythonw.exe remote_fast.py` at logon (restart on failure, no admin rights). `install.cmd` registers it and starts it. Remove it with `Unregister-ScheduledTask -TaskName 'TV Remote' -Confirm:$false`.
- Firewall: with inbound blocked by default, one allow rule is needed: TCP, the remote port, local subnet, the Python program, Private profile (`New-NetFirewallRule`, run once in an administrator PowerShell). Remove it with `Remove-NetFirewallRule`.
- Start waits for the network, so a logon before Wi-Fi is up does not stop it.

</details>

<details>
<summary><b>Running on a Raspberry Pi</b> (always on, no laptop needed)</summary>

<br>

The same procedure as copy-and-paste commands for an AI agent or a terminal, in three versions (all in one, guided, step by step), each with what the output must show: [docs/agents](docs/agents/README.md). Optional: [Telegram alerts](docs/agents/pi-telegram-alerts.md) from the Pi, which also takes commands; `/update remote` brings the remote on the Pi to the latest release from the chat: it takes the scripts of that release's tag, never of `main`, and stops on any hash that does not match. It first answers with the tag and the SHA-256 of what would run, and runs it only when you send back the code it gives; it refuses a release older than the one installed. It trusts GitHub and the release alone: nothing is signed yet. A bot set up before 3.0.0 cannot update itself this way: run Step 2 of that page by hand once.

The same files run on a small always-on computer, so the remote works with the laptop switched off. The code does not change. Tested on a Raspberry Pi 5 with Alpine Linux 3.24 (aarch64), set up without a monitor, SSH by key only, in diskless mode (the system runs from memory, the SD card is written only when you save on purpose).

1. Install the tools: `apk add python3 android-tools openssl`.
2. Copy the unzipped package to the home folder of a normal user (never run it as root) and run `python3 setup.py` there. The certificate and the two secrets are created on the Pi, so you get **new links** and the phone must be paired once again with the owner URL.
3. The Pi makes its own adb key. The first time it connects, the TV asks to allow debugging from this computer: accept it (tick "always allow").
4. Run it as a service so it starts at boot and restarts if it stops. This is the OpenRC file used on the Pi, saved as `/etc/init.d/tv-remote` (replace `<user>`), made executable, then `rc-update add tv-remote default`:

   ```
   #!/sbin/openrc-run
   name="tv-remote"
   description="Local TV remote (HTTPS, port 8765)"
   supervisor="supervise-daemon"
   command="/usr/bin/python3"
   command_args="remote_fast.py"
   command_user="<user>:<user>"
   directory="/home/<user>/tv-remote"
   output_log="/dev/null"
   error_log="/var/log/tv-remote.err"
   respawn_delay=5
   respawn_max=0
   export HOME=/home/<user>

   depend() {
       need net
       after firewall nftables
   }

   start_pre() {
       checkpath --file --owner <user>:<user> --mode 0600 /var/log/tv-remote.err
   }
   ```

   Normal output goes to nowhere on purpose: the server prints the secret page addresses when it starts and they must never reach a log. Only error messages are kept, in a file only the service user can read (it lives in memory on a diskless system). `HOME` is set so adb finds the user's own key in `~/.android`. In `adb.txt` put `/usr/bin/adb`.
5. Firewall: refuse everything coming in, then allow only SSH and the remote's port (8765) from your home network. Nothing on the Pi should be reachable from the internet, so do not forward a port to it on the router.
6. Diskless systems forget everything at reboot except what you save: put the remote's folder and the user's home in the saved paths (`/etc/apk/protected_paths.d/lbu.list`), add the service file with `lbu include /etc/init.d/tv-remote`, then run `lbu commit -d`. Do this after setup, otherwise the secrets and the pairing are lost at the next restart.
7. Reserve the Pi's address in the router: the certificate is made for that address and stops matching if it changes. Stop the copy on the laptop when you move, so two servers do not answer for one TV.
8. Optional, recommended: limit what the remote's user can send. Four nftables lines in the output chain let that user answer its clients and talk to the TV, and refuse everything else with a counter (replace the user id with the output of `id -u <user>`, and the address and port with the ones in `tv.txt`):

   ```
   meta skuid <uid> oifname "lo" accept
   meta skuid <uid> ct state established,related accept
   meta skuid <uid> ip daddr <TV address> tcp dport <adb port> accept
   meta skuid <uid> counter drop comment "tv-remote: outbound attempt refused"
   ```

   Check the file with `nft -c -f` before loading it, then press a few keys on the phone. `nft list chain inet filter output` shows the counter: it should stay at zero. Tested result and limits: [docs/proofs/outbound-rule-2026-11-18.md](docs/proofs/outbound-rule-2026-11-18.md).

What differs from Windows:

- The traffic watch of the status panel is Windows only; on the Pi the panel says "not available on this system". The only-adb and no-outside-address checks of `test_remote_fast.py` still run.
- Anyone who holds the SD card can read the saved configuration: the adb key, the TLS key and the secrets. Keep the card physically safe.
- Tested on one Pi only. Packages with compiled parts may not build on Alpine (it uses musl); the remote needs none.
- If it does not come back after a reboot, the usual cause is that something was not saved: the remote's folder, the user's home (with the adb key and the pairing) and the service file must be in the saved paths, then `lbu commit -d`. Never make the admin user without a password on a diskless system, and save the root and user SSH keys before the first reboot, or nobody can log in.
- Wi-Fi that never connects on a headless first boot: many routers now use WPA3. The Wi-Fi file needs `key_mgmt=WPA-PSK SAE` and `ieee80211w=1`, not just `WPA-PSK`. A phone's Wi-Fi details show the security type; Windows hides it without location services.
- The phone shows a certificate error after the Pi gets a new address: reserve the address in the router, then delete `cert.pem` and `key.pem` and run `python3 setup.py` again.
- Give the TV a fixed address in the router too. Following a TV that got a new address (see "When addresses change") asks the whole home network, and the outbound rule above lets the remote talk only to the TV: on the Pi the search would find nothing and every refused attempt would add to the rule's counter. So on a Pi with that rule do not let the setup remember the TV (no `tv_id.txt`): the remote then never searches and stays on the address in `tv.txt`.

</details>

<details>
<summary><b>Unpair a device</b></summary>

<br>

A device you still have in your hands: delete `device.txt` and restart. Every device is unpaired; open the owner URL on the devices you want to keep; on a phone that uses the app, then tap **Open in the app** on that page.

A **lost or stolen** device: that is not enough. The two secrets do not change, and the device may still hold the owner link (a bookmark, the browser history), which pairs it again at once. Change the secrets too:

1. Stop the remote, delete `device.txt`, `admin.txt` and `token.txt`, and start it again. At start it makes two new secrets (random letters; to get words instead, run `python setup.py` before the start: it creates only the files that are missing) and prints the two new links. Every old link, bookmark and pairing stops working, on every device.
2. Pair each device you keep again: `python setup.py --pair` and its QR code, or the new owner link (`https://<computer address>:8765/<what the new admin.txt holds>`) typed on the device. Bookmark the new page in place of the old one. On a phone that uses the app, then tap **Open in the app** on the owner page: the link gives the app the new plain secret.
3. On a Raspberry Pi with diskless Alpine, run `lbu commit -d` once the remote has started, or the old secrets and pairings come back at the next reboot.

A pairing also ends by itself 90 days after it was made: the server refuses it then, not only the phone's browser. Open the owner link on that device again to pair it for 90 more days.

</details>

<details>
<summary><b>The computer is on a cable, in another room, through a powerline adapter</b></summary>

<br>

**What is tested and what is reasoned.** This guide was tested on Windows 11 on Wi-Fi and on a Raspberry Pi. The setup below is **reasoned** from how powerline adapters and Windows work: it has not been tested on a real powerline link. Where a step depends on your own equipment, it says so.

A powerline adapter pair carries Ethernet over the electrical wiring. It is a plain cable replacement: the computer stays on the same home network, behind the same router, so the phone and the TV on Wi-Fi reach it as before and the remote needs no change. The only things that change are listed here.

1. **The computer gets a different address.** Wi-Fi and cable are two network cards with two addresses. The certificate and the pairing are tied to the address, exactly as in "changed address" in the table below. After you move to the cable: open PowerShell in the remote's folder, run `python setup.py --check`, then `python setup.py`, answer **Y** to the new certificate, restart the remote, and open the owner link on the phone again. To see the computer's address on the cable run `Get-NetIPAddress -AddressFamily IPv4 | Select InterfaceAlias,IPAddress`.
2. **Same network as the phone and the TV.** The first three numbers of the computer's address, the phone's and the TV's must be the same (for example all `192.168.1.x`). If they differ, something between them is a second router (some powerline adapters with Wi-Fi, or a router in "extender" mode, create their own network). Plug the cable side into the main router's network, or switch that device to "access point" or "bridge" mode.
3. **Windows may call the cable a new network, and set it to Public.** Then the firewall rule for the Private profile does not apply and the phone cannot connect. Check with `Get-NetConnectionProfile` (the line `NetworkCategory`). To make it Private, in an administrator PowerShell: `Set-NetConnectionProfile -InterfaceAlias "<the name shown above>" -NetworkCategory Private`. Do this only on your own home network.
4. **Wi-Fi built into the adapter, guest network or client isolation.** If the phone joins the adapter's own Wi-Fi, or a guest network, the router or adapter may stop devices from seeing each other ("AP isolation" or "client isolation"). Put the phone on the main Wi-Fi, or switch the isolation off in the router.
5. **A weak powerline link shows as slow or lost key presses.** Speed depends on the wiring, and on what else shares the circuit. Plug the adapters straight into a wall socket (not into a multi-socket strip or surge protector), keep them off the same socket as a heater, charger or dryer, and try another socket. To measure: in PowerShell run `ping -n 20 <the TV's address>`. Many lost lines, or times that often go above 100 ms, mean the link is the problem.
6. **Reserve the address.** A wired computer in another room is easy to forget; its address can change after a router restart. Reserve it in the router (DHCP reservation), or the certificate and the pairing will break again.

</details>

## Optional: the phone app

**You do not need it.** The remote is a page and works in any browser. The app is a thin shell around that same page, for Android and for iPhone: no certificate warning, no address bar on Android (on the iPhone the page from the home screen has none either), and on Android the phone's volume keys move the TV volume. It has no code of its own for the TV: every button is the page the remote serves.

What the app does and does not do:

- It talks to **one address only: your remote**, on the home network. No analytics, no account inside the app, no library: only the system web view (Android System WebView, Apple WebKit). On Android the app itself answers every request to another address, or to an address on the remote outside the secret, before it is sent. On iPhone the app refuses to open any other address as the page; what stops the page from loading parts from elsewhere is the remote's own security header, the same one a browser obeys. The app adds no second block there.
- It accepts **only the certificate it was paired with**. The pairing link carries the SHA-256 of the remote's certificate; a different certificate stops the app with a message, and nothing is sent.
- It is paired from the owner page: the footer has one link, **Open in the app**. That link holds a pairing ticket, the secret of the plain remote and the certificate hash; the owner secret is not in it. The ticket pairs one app, once, within 10 minutes, and only from the network address the owner page was sent to (normally that one phone). It opens no page and sends no key. Every load of the owner page shows a new link, and the one that device had before stops working. When you come back to the owner page (for example from the app after tapping the link), the page asks the remote for a new link by itself, so a second tap works; a page left on the screen keeps its link, which ends after 10 minutes: load it again before you tap. The app asks before pairing, shows only the address (and says so when the phone is already paired with another address or another certificate), opens the ticket address once to get the pairing cookie and then keeps the plain link only. Before it opens a link that is not the pairing saved now (another address, port or certificate), it removes the cookies the phone holds for that address, so a link someone else wrote can never carry your pairing cookie to a server of their choice; if a cookie cannot be removed, it stops with "The app could not remove the cookie an earlier pairing left for this address, so the pairing was not started and nothing was sent." On Android a second link that arrives while the question is open is ignored, and **Pair** does not react to a touch through another app's window drawn over it. A pairing that does not get through (no answer, another certificate, refused) changes nothing, with one exception: a link for the saved address with another port or certificate has already removed that address's cookie, and the saved pairing with it. Otherwise the one saved before stays, and the message has a button that opens it (**Open the remote**), next to **Try again** when the pairing got no answer.
- It does nothing while it is off the screen. On Android the app stops the page's timers when it leaves the screen, so the page no longer asks the remote every 20 seconds; an iPhone suspends the app by itself.
- The source is in `android/` and `ios/`. Both are built without Gradle and without an Xcode project, by one script each (`build.sh`).
- **Icon**: a TV that does not watch (a purple neon TV whose eye is closed). On Android it adapts to the launcher's shape and has a single-colour version for themed icons. **On iPhone** the app opens with a short animation: the eye open, then the TV closes it (about 1.6 seconds, a tap skips it, and it does not play when the phone is set to reduce motion). Both are drawn by the build scripts or as vector files: no image is downloaded.

**Limits, said plainly.** The apps are new. The iPhone app was installed and paired on one real iPhone, three builds from 2026-12-07 to 2026-12-09 (see "Tried on a real iPhone" below); the Android app is **built by the workflow but not yet tested on a real phone**. The pairing lasts 90 days like in the browser: after that, load the owner page again and tap **Open in the app**. Any app on the phone can register the `sga95-tvremote` link type, so the app asks before pairing and shows the address. On Android the owner page gives the link with the app's own name in it (`intent://...;package=io.github.sga95.tvremote`), so only this app can receive it; where the app is not installed, the browser opens the plain remote instead. On iPhone the link carries no such name. A new certificate on the remote (once a year, or a new LAN address) needs a new pairing; a wrong certificate alone erases nothing, because on another Wi-Fi a different device may simply sit at the same address. While the page loads the app shows "Connecting..." and gives up after 15 seconds with a message and a **Try again** button. When the system stops the page of an app that was off the screen, the app loads it again by itself, once. On iPhone the app also loads the page again after more than 10 minutes off the screen: there it cannot see the remote refusing the page's own requests (on Android it sees the first refusal and stops the page). On Android the keys do not vibrate inside the app: that needs one more permission (`VIBRATE`), and the app asks for the network only. On Android, when the link starts the app, Android keeps that link (the pairing ticket and the secret of the plain remote, never the owner secret) in its own record of the app until the app is swiped away from the recent apps; the app asks Android not to write that record to storage (`persistableMode="persistNever"`). On Android 10 to 12 the system also writes the whole tapped link into its log; from Android 13 it writes only the address. Ordinary apps cannot read that log: a computer connected with USB debugging, system apps of the phone maker and a bug report can. The ticket in it is used up once the app has paired, and the plain secret opens nothing without a paired device. After a pairing with another remote, the cookie of the earlier one stays in the app's own storage until it ends (90 days at most): the app no longer has that remote's link and never asks its address again. On iPhone the volume keys are not available to apps, so they keep changing the phone's own volume. The system web view belongs to Google or Apple and follows the phone's own settings for crash reports; the app switches off the web view's usage statistics and Safe Browsing lookups on Android and the fraud warning lookups on iPhone.

**A declared exception.** The remote itself needs nothing but Python. The apps cannot be built that way: Android needs Google's Android SDK and iPhone needs Apple's Xcode, both proprietary and free of charge. There is no community-run alternative that produces an installable app, so this exception is declared here. Neither tool is needed to use the remote.

### Android (10 or later)

**Do:** build the APK (`bash android/build.sh` on Linux, or the "Android app" workflow), copy it to the computer that has adb, connect the phone with USB debugging on, and run `adb install` with the file (`tv-remote.apk` from the script, `tv-remote-android-<version>.apk` from the workflow). Then load the owner page in the phone's browser and tap **Open in the app** within 10 minutes (a page that was already open: reload it first; the link works once). Test builds are signed with a one-time key (unless the repository holds its own key, see the workflow file): Android refuses a newer build over an older one, so run `adb uninstall io.github.sga95.tvremote` first and pair again.

**You should see:** "Pair with this remote?" with the address of your remote, then the remote itself.

**If not:** the app shows "Connecting..." for 15 seconds at most. "The remote does not answer" shows a number in brackets: note it, then tap **Try again**. "The remote did not accept this pairing link" (an app built before that message was added says "did not accept this phone" here): the link was older than 10 minutes, already used, or from before a restart of the remote. "The remote did not accept this phone" at any other moment: the 90 days are over or the pairing was removed. In both cases reload the owner page and tap **Open in the app** again; the app never retries by itself, because five refusals lock the phone out for five minutes.

### iPhone (iOS 15 or later)

**The simple way: iloader, from a computer.** Apple allows an app outside the App Store only when it is signed with an Apple account; with a free Apple ID that signature lasts 7 days. [iloader](https://github.com/nab138/iloader) (open source, not affiliated) signs and installs the app from a Windows computer or a Mac, by cable. This is how the maintainer installs it.

**This needs an Apple ID**: you sign in to it in iloader, which uses it to have Apple sign the app. No Apple ID, or you do not want to use it here? Use the page on the home screen ([the quick way](#the-quick-way-windows), part C): the same remote, no account.

**Protect your account** (checked in the code of iloader 2.4.4, 2026-12-09):
- **Use a second Apple ID, made only for this**, with no photos, cards or purchases on it ([account.apple.com](https://account.apple.com)). iloader handles the password while it signs in, and it presents itself to Apple as a Mac, a way Apple does not officially support: if anything goes wrong, only that account is at stake.
- **Download iloader only** from [its release page](https://github.com/nab138/iloader/releases) or iloader.app: its author says these are the only official places.
- **Leave "Save Credentials" off** (it is off at first): the password is then not kept on the computer, and you type it again at each renewal.
- What leaves the computer: Apple gets the email, a mathematical proof of the password (the SRP protocol: the password itself is never sent) and the 2FA code. A helper server run by a third person (`mac-ani.jkcoxson.com`, changeable in iloader's settings) gets the data of a "virtual Mac", never the email, the password or the codes.

1. On Windows install **iTunes**: iloader needs it to reach the iPhone by cable. Use the link in [iloader's own guide](https://github.com/nab138/iloader#how-to-use) ("How to use"); the maintainer used the version from Apple's website, [apple.com/itunes](https://www.apple.com/itunes/). On a Mac skip this step.
2. Install **iloader** from [its release page](https://github.com/nab138/iloader/releases/latest): download the installer for your computer and run it.
3. Open **[the latest release](https://github.com/sga95/tv-remote/releases/latest)**. In its notes, part D, click **TVRemote-1.0.0-unsigned.ipa** (attached to release 2.1.2: the app is not attached to every release). That file is app 1.0.0: the app fixes made since (CHANGELOG.md) are not in it. To check it is the real one: its SHA-256 is in the release notes, check it like the zip in Step 3.
4. Connect the iPhone to the computer with its cable. Unlock the iPhone. If it asks "Trust This Computer?": tap **Trust** and type your code.
5. Open **iloader**. Sign in with your second Apple ID (see "Protect your account" above) and leave **Save Credentials** off. Choose **Import IPA**, pick the `.ipa` file from **Downloads**, and wait until it says the app is installed.
6. On the iPhone, the first time only: **Settings**, **General**, **VPN & Device Management**, tap your Apple ID, tap **Trust**.
7. On the iPhone, the first time only: **Settings**, **Privacy & Security**, **Developer Mode**, switch it **ON**, tap **Restart**. After the restart tap **Turn On** and type your code.
8. On the computer double-click **install.cmd** again (or run `setup.py --pair`): a new square appears. On the iPhone scan it with the camera, then tap **Open in the app**, then **Open**, then **Pair**. In Brave a message "cannot open the page" may appear even when the app opens: tap **OK**.
9. **Every 7 days** the app stops opening until it is signed again: connect the iPhone and do step 5 again with the same file. The pairing is kept.

**With SideStore, on the phone itself.** Apple allows an app outside the App Store only when it is signed with an Apple account. [SideStore](https://sidestore.io) (AGPL-3.0, community project, not affiliated) does that on the phone with a free Apple account. **This needs an Apple ID**: the remote's "no account" promise holds for the remote and inside the app, not for Apple's signing. With a free account the app must be refreshed in SideStore every 7 days, at most 3 such apps can be active (SideStore itself counts as one), and Apple allows 10 new app identifiers per 7 days.

**Do:** install SideStore by its own guide. Get `TVRemote-<version>-unsigned.ipa` (the "iPhone app" workflow builds it), check its SHA-256, open it in SideStore. If it is the first app of this kind on the phone, trust your Apple ID under Settings, General, VPN & Device Management and switch on Developer Mode under Settings, Privacy & Security (the phone restarts). Then load the owner page in the phone's browser and tap **Open in the app** within 10 minutes (a page that was already open: reload it first; the link works once). If the browser does not open the app (some browsers do not open app links): press and hold the link, copy it, open the app and tap **Paste the pairing link** (the app empties the clipboard once it has read the link). The first time, the iPhone may ask whether the app may find devices on your local network: allow it. If the pairing got no answer while that question was open, tap **Try again**.

**You should see:** "Pair with this remote?" with the address of your remote, then perhaps a question from iOS about devices on the local network (allow it; if no question comes, that is fine too), then the remote.

**If not:** the message on screen ends with a name and a number in brackets, for example `(NSURLErrorDomain -1009)`: note it. Local network refused: Settings, Privacy and Security, Local Network, switch the app on. If the app is not in that list, the iPhone never asked and this is not the cause. "The remote did not accept this pairing link": the link was older than 10 minutes, already used, or from before a restart of the remote. Reload the owner page and tap **Open in the app** again.

**Tried on a real iPhone (2026-12-07 to 2026-12-09).** The maintainer installed test build 0.1.3 on their own iPhone, not with SideStore but with iloader 2.4.3 ("Import IPA", by cable, from a Windows computer with iTunes from Apple's site, signed with a separate free Apple ID), against remote 1.4.0-beta.4. The app started, **Open in the app** in Brave opened it directly, iOS asked no question about the local network, and the pairing by ticket went through. That is one phone and one evening. On 2026-12-09 test build 0.1.4 went on the same iPhone the same way, over 0.1.3: the new icon and the opening animation show as drawn, and the pairing was kept: iloader replaced the app and the remote opened without a new pairing. Then app 1.0.0 against remote 2.0.0-beta, the same way: the name "SGA SecRemote" shows whole under the icon, the pairing was kept again, and the Known flaws panel shows NFC as NOT PRESENT. With remote 2.0.0-beta.2 a second tap on **Open in the app**, after coming back to the owner page, paired again with no wrong secret in the owner panel. **In Brave** each tap also shows Brave's own message "cannot open the page because the address is invalid", even when the app opens: press OK. Seen on that one iPhone; whether Safari does the same was not tried. Not tried yet: the SideStore steps above, the paste route, the messages for a refused link or a wrong certificate, the reload after time off the screen, the renewal after 7 days, and daily use.

**Other signing tools** (read in the source of SideStore 0.6.4 and of iloader on 2026-12-07; of what follows, only the install with iloader was tried on a phone). SideStore refreshes only the apps it installed itself: an app put on the phone by another tool stops opening after 7 days until that tool installs it again. The saved pairing (address, plain secret, certificate hash; not the pairing cookie) lies in the Keychain group the signing tool gives the app. After changing the tool the app does not find it and must be paired once more. A tool that signs every app with one shared group (iloader does) lets the other apps it signed with the same Apple ID read that saved pairing.

## Optional: the Free My TV home screen

**You do not need it.** The remote talks to the TV only through adb, so every key, the volume bar, the Privacy, Security and Optimize panels and the app buttons work on a stock Android TV. Free My TV (package `io.freemytv`) appears in the code in three places, none of which needs it: its own button, which shows only when the app is really installed; the remote never force-stops it; and its line in the Security check, shown only when it is installed. Without Free My TV the button and the line are simply not there.

[Free My TV](https://github.com/simbasjungles/free-my-tv) (MIT) is a free replacement home screen for Android TV. This project is not affiliated with it. Version 2.1 was installed over 2.0 on the tested TV on 2026-12-25, with the steps below: the file matched the SHA-256 GitHub lists, and the app stayed on.

**Install or update it** (once per TV, from the computer that runs the remote):

1. Download `FreeMyTV.apk` from the [releases page](https://github.com/simbasjungles/free-my-tv/releases). The page shows a SHA-256 next to the file. Check it yourself: `Get-FileHash FreeMyTV.apk` on Windows, `sha256sum FreeMyTV.apk` elsewhere. For 2.0.0 the value is `16a2ad867e9ef9d579f3cd13ccf1a37cba23d4e085c0cf3c9e134b61dec6fcf3`. **If not equal:** delete the file and do not install it.
2. With the TV connected through adb: `adb install -r FreeMyTV.apk`. On a Raspberry Pi with the optional outbound rule, download as root and run `adb` as the remote's user: that user cannot reach the internet. An update keeps its data. Android refuses an update signed with a different key, so a file that is not from the project cannot replace an installed copy.
3. On the TV, keep **USB debugging** on: the app uses the TV's own adb for some functions (the Original mode and its boot check).

**Google Play Protect.** An install through adb can show "Harmful app blocked: Free My TV". On the tested TV 2.0 showed it and 2.1 did not. The file is the real release (hash and signature match); Google flags apps that hold an accessibility service and install other apps. Choosing "Install anyway" holds for that file, and a new version can ask again. Do not give Free My TV the "install unknown apps" permission: update it with the steps above, so every file passes a hash check. The remote's check marks it `CHECK` under "apps allowed to install apps" while that permission is on. If the TV ever turns Free My TV off, the Security check says so (`CHECK ... TURNED OFF on the TV`); turn it on again in the TV's Settings, Apps, Free My TV, and tell Free My TV in [issue #611](https://github.com/simbasjungles/free-my-tv/issues/611) what the TV showed.

## When addresses change

Most home routers hand out addresses by themselves (DHCP), and an address can change after a restart of the router or a long time off.

- **The TV gets a new address: one tap on the owner page.** When the setup remembered the TV (`tv_id.txt`), the remote notices that the TV stopped answering, waits 90 seconds, then looks on the home network once for the TV with that identity, and again every 10 minutes while it is missing. It asks the same question as `precheck.py --tvs` (a Cast query and one short connection to port 5555 on each home-network address); it never starts adb with another device, so no other device shows an "Allow debugging?" box. What it finds is only offered: the owner page says "A device that claims to be your TV answers at <address>. Use it only if your TV is on now." with a **Use the new address** button, and the owner panel lists it ("the TV may have a new address: the owner page asks"). The TV announces its identity openly, so another device could copy it while the TV is off: tap the button only while your TV is on. When two addresses claim the identity, nothing is offered. The button writes the new address in `tv.txt` and the owner panel lists "the owner moved the remote to the TV's new address". A TV that is not a Google Cast device has no identity to remember: give it a fixed address in the router.
- **The computer gets a new address: pair the phone again.** The certificate and the phone's pairing are made for the computer's address, on purpose: a phone never trusts another address. Run `python setup.py`, answer **Y** to the new certificate, start the remote again, then `python setup.py --pair`. An installed phone app must be paired again too (Open in the app).
- **To avoid both:** in the router's page look for "DHCP reservation", "static lease" or "address reservation" and reserve an address for the computer (and for the TV). Each router names it differently; it is usually under LAN or DHCP settings.

## When something does not work

First run `python setup.py --check`. It looks at everything below that it can see and tells you what to do. It changes nothing.

| What you see | Why | What to do |
| --- | --- | --- |
| The page does not open, or spins | The phone is not on the same Wi-Fi (a guest network blocks it), the remote is not running, or the firewall blocks port 8765 | Same Wi-Fi as the computer. Check the step 6 window is open. On Windows with a strict firewall add the rule in "Running on Windows" |
| A white, black or empty page, or "404" | The link is old or mistyped, or this phone is not paired, or you typed the wrong link five times | Use the **owner link** (`https://<computer address>:8765/<the words in admin.txt>`), or pair again with `python setup.py --pair`. After five wrong tries the phone's address is locked out for 5 minutes, whatever it opens; only a phone already paired still gets in with the owner link |
| The browser says "not private" or "not secure" | Normal: the certificate is your own | Tap Advanced, then continue (step 7) |
| Buttons do nothing | The TV is in standby or off, debugging is off, or the TV asked for permission and nobody answered | Wake the TV with its own remote. Look at the TV for the "Allow debugging?" box and choose Always allow. Run `python setup.py --check` |
| The first key right after the TV restarted is lost | The connection to the TV is rebuilt by that key | Press it again |
| The TV does not switch on from the phone | Over the network adb talks only to a TV that is awake: a TV in standby usually turns its network off | Switch it on with its own remote, or with HDMI-CEC from another device. The Standby button here puts a TV that is on in standby, after a confirmation; a TV in standby that still answers wakes up with the same button |
| After moving the computer, a new Wi-Fi or a new router: certificate error or the page is gone | The certificate and the paired phone are tied to the computer's address, and the address changed | Run `python setup.py`, answer **Y** to the new certificate, restart the remote, open the owner link on the phone again. To stop it happening: in the router reserve an address for the computer (DHCP reservation), or in Windows Wi-Fi properties set a fixed IP address |
| "Address already in use" or two remotes answer | A second copy is still running | Open Task Manager (Ctrl+Shift+Esc), tab Details, end the `python` or `pythonw` that you do not need. If it was started as administrator, end it from an administrator Task Manager |
| The antivirus quarantines a file or flags a command | Some antivirus programs flag several commands pasted together, or any new program that opens a network port | Never turn the antivirus off and never add an exception for it. Run each command alone, as written here, check the SHA-256 of the download (step 3), and if a file is still blocked stop and report it (SECURITY.md) |
| You lost the links | They are in two small files | Open `token.txt` (plain link) and `admin.txt` (owner link) with Notepad: each holds the words of its link. The link is `https://<computer address>:8765/<the words>` |
| The remote works but the TV reacts late | Wi-Fi is weak | Move the router closer, or use a cable for the TV |
| Slow or lost key presses with the computer on a powerline adapter | The powerline link is weak or shares the circuit with a noisy device | Plug the adapter into a wall socket, away from heaters and chargers; measure with `ping` (see "The computer is on a cable" above) |

## Security model

```mermaid
flowchart TD
    R["A request arrives"] --> A{"From a home-network address?"}
    A -- no --> X["404, recorded"]
    A -- yes --> L{"Address locked out?<br>(5 wrong secrets, 5 minutes)"}
    L -- "yes, unless the owner secret on a paired phone" --> X
    L -- no --> S{"Right secret in the address?"}
    S -- "owner secret" --> OK["Allowed"]
    S -- "remote secret" --> K{"Cookie of a paired phone?"}
    K -- yes --> OK
    K -- no --> X
    S -- "pairing ticket of this address:<br>GET of the bare address, unused, under 10 minutes" --> P["Pairing cookie for the app, nothing else"]
    S -- "QR code of setup.py --pair:<br>GET of the bare address, once, under 10 minutes" --> Q["Owner page, which pairs the phone"]
    S -- wrong --> X
    OK --> T{"Name found in a fixed table?"}
    T -- yes --> TV["One fixed command to the TV"]
    T -- no --> X
```

- **Closed by default.** It needs `tv.txt`, a certificate and a paired device before the plain URL answers. Without a certificate it refuses to start and never falls back to plain HTTP (TLS 1.2 minimum).
- **Home network only.** Binds to the laptop LAN address only, serves private-range clients only.
- **Two secrets** in the URL path, compared in constant time. Five wrong secrets in a row, each within five minutes of the one before, lock that client address for five minutes; a wrong secret older than five minutes is forgotten, so an occasional slip never adds up to a lockout. Each request takes its place in the count before its secret is looked at, so of many wrong secrets sent at the same moment only five are tried. A wrong secret that another web page made the phone's browser send (the browser marks it: `Sec-Fetch-Site` cross-site or same-site, or an `Origin` that is not the remote's own address) is refused too, but counted apart: it can lock out only requests marked the same way, never the remote page itself, so a site the phone visits cannot lock you out. A program can forge the marks; it then gets five more tries, not unlimited ones. A locked address is refused whatever it sends, the owner secret, the QR code and the app ticket included; only the owner secret from a phone already paired still gets through, so the owner is never locked out at home. The pairing ticket of the app link is not a third secret: it pairs one app once and gives access to nothing by itself. Nor is the QR code of `setup.py --pair`: a one-time code (only its SHA-256 is kept, in `pair.txt`) that opens the owner page once, within 10 minutes, from any home-network address.
- **Pairing.** The owner URL (typed, or opened by the QR code), or a one-time ticket from the owner page for the app, gives the device a random 256-bit cookie (`Secure`, `HttpOnly`, `SameSite=Strict`, 90 days). The server stores only its SHA-256 hash (newest ten devices) with the time of the pairing, compares in constant time, and refuses a pairing older than 90 days itself, so a copied cookie does not work for ever. A lost device: change the secrets too (see "Unpair a device"). Encrypting the cookie would add nothing: it is opaque random data and already encrypted by TLS.
- **Fixed commands.** Commands to the TV come only from fixed tables (keys, apps, sound presets, 1 to 5 volume steps, blocks of 5 arrow presses, 1 to 40 erases for the keyboard, the four privacy switches, revoke all, the Cast, ad, unused services, key expiry and Bluetooth switches, optimize, clean restart). User input is only a lookup key, never part of a command. The one exception is the keyboard's text: it must match `[A-Za-z0-9 ]`, 1 to 40 characters, as a whole, so nothing the TV's shell would read as an instruction (quotes, `;`, `$`, `&`, `|`, newlines) can get in, and it is never recorded. POST only; no CSRF risk because the secret is in the URL and not in a cookie.
- **Strict response headers** (no-store, CSP with `default-src 'none'`, nosniff, no referrer, no framing, no camera/microphone/location). Requests and secrets are never logged. Nothing is recorded about what is watched.
- **Traffic watch.** Every 15 seconds the server checks its own and adb's connections. Anything to the internet or to a host other than the TV is recorded and turns the panel to ALERT until the remote is started again. Inbound from non-LAN addresses is recorded too. Limits: Windows only (it reads `tasklist` and `netstat`), TCP only, sampled every 15 seconds, so a very short connection can be missed. On other systems the panel says "not available on this system" and does not start the watch.
- **Exclusive port bind.** A second server cannot share the port, except, on Windows, a program of the same user that asks to share it (`SO_EXCLUSIVEADDRUSE` is not set; not tested).
- **One slow connection holds up only itself.** The encrypted handshake runs in each connection's own thread, so a device that connects and sends nothing cannot stop the remote from answering the others.

<details>
<summary><b>Known limits</b></summary>

<br>

- The volume bar shows the level read when the Future layout opens, when the page comes back to the front and after each drag, so a change made meanwhile with another remote shows only then.
- A long drag takes the TV a few seconds to follow (about 8 steps per second, the TV's own limit for key presses over adb).
- The volume safety limits apply to the Future bar only, not to the Vol+ key of the other layouts.
- The 90s D-pad sends one step per press (no hold to repeat).
- No cap on simultaneous LAN connections.
- Self-signed certificate (the browser warns, trust on first use). `python setup.py --pair` prints the certificate's SHA-256 fingerprint: compare it with the one in the browser's certificate details before you accept the warning.
- The owner page holds the **Open in the app** link with a one-time pairing ticket, the secret of the plain remote and the certificate hash, never the owner secret. On iPhone, an app on the same phone that takes the link before yours (on Android the link names this app, so no other app can take it) gets a pairing of the plain remote, not the owner page, and your own pairing is then refused: load the owner page again for a new link. The owner panel counts the pairings by ticket since the remote started (`app pairings by ticket`, and `last app pairing` with time and address) and lists each one among its 8 newest records (`app paired with a ticket`); later records push it out of that list, the count stays, and a restart sets it back to 0. If the count is higher than the pairings you made, delete `device.txt`, restart and pair your devices again (see "Unpair a device"). Tickets are kept in memory only and are gone when the remote restarts.
- A paired phone that is unlocked can use the remote, all of it: on the plain remote too, every switch of the Privacy and Security panels and Clean restart work, not only the keys. This is a choice, kept on purpose: the phones you pair are your household's. Only the owner page shows the status panel, trusts apps and moves the remote to the TV's new address.
- The link from the computer to the TV (adb over the network, port 5555) is not encrypted: a device on the same network can read the keys and commands sent to the TV. The link from the phone to the computer is encrypted. Keep the TV and the computer on your own network, away from guests (see "When updates stop").
- The first key after the TV was off can be lost.
- The certificate is tied to the laptop's LAN address and has a one-year life.

</details>

## When updates stop

A TV that no longer receives system updates keeps every flaw found after its last patch. No remote can patch it. What helps is to give those flaws less to work with:

| Step | Where | Why |
| --- | --- | --- |
| Check for a system update first | TV menu | The only real fix. |
| Block the microphone and the camera, revoke their permissions | Privacy panel | A flawed app cannot listen or watch. |
| Update the apps and the system WebView from the store while the store still serves them | TV app store | Many attacks arrive through web content inside apps. |
| Remove apps you do not use, turn off unused services | TV menu, Security panel | Less code that can be attacked. |
| Put the TV on a network of its own | Your router | Other devices cannot reach the TV, nor the TV them. The computer with the remote must stay on the TV's network, and the phone must be able to reach that computer: a plain guest Wi-Fi usually blocks both. The remote cannot do this for you. |
| Let only the computer with the remote reach the TV's port 5555 | A router that separates networks, or a firewall between the TV and the rest | It closes the way of CVE-2026-0073 to every other device at home. The remote cannot do this for you, and it was not tried here. |
| If you only use local sources, block the TV's internet access | Your router | Most attacks need the TV to reach the internet. Streaming apps stop working. |
| On a TV with a network cable, turn Wi-Fi off | TV menu | It closes the ways in over the radio of the Wi-Fi. |
| Turn off casting (Security panel) and network debugging (TV menu) when you do not need them | Security panel, TV menu | Fewer open doors on the home network. This remote needs network debugging to work. |

What stays exposed whatever you do: flaws in the system itself that an app you still run, or a device on the same network, can reach. An isolated network and fewer apps shrink that risk; they do not remove it.

## Checked claims

Every promise above, and the check behind it (`python test_remote_fast.py`). "Not tested" is stated plainly.

| Claim | Checked by | State |
| --- | --- | --- |
| Closed by default, the plain URL needs a paired device | closed-by-default and right-secret-without-cookie checks | tested |
| The song finder is off by default and the TV is not asked; only the owner switches it; on, only the app, its play state and the text it gives leave the TV, and nothing is kept | off-by-default, paired-phone-switch, owner-switch, question-filter, playing-app, nothing-plays, Android 13 state, odd-package, no-session and no-answer checks | tested |
| `install.cmd` installs three fixed programs with winget, downloads nothing of its own, needs no administrator, runs only `setup.py --install` and `--pair`, registers one task at this user's sign-in | checks on the file's text; `setup.py --install` runs the six steps without the question about the way and without starting the remote | the file is checked; **not yet run on a real Windows computer** |
| Pairing cookie: only its hash is stored, a forged cookie is refused | stored-hash and forged-cookie checks | tested |
| Cookie is `Secure`, `HttpOnly`, `SameSite=Strict`, 90 days | cookie flags check | tested |
| The server refuses a pairing older than 90 days; a `device.txt` line from an older version counts from the first start after the update | pairing-time, ended-pairing, pairing-again and old-file checks | tested |
| The remote offers only what the TV reports (installed apps, sound settings, Android level); an unreadable answer hides nothing | recorded answers of two TVs and an unreadable one | tested |
| Each switch does what it says on Android TV 12, 13, 14 and 16 | `virtual_tv.py check` on Google's emulators, before every release; saved answers replayed on every change | tested, on emulators |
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
| In real use, the remote and adb talk only to the phone and the TV | ten-minute traffic capture on the machine that runs it, release 1.2.0 ([result](docs/proofs/capture-2026-11-18.md)) | measured once, see limits below |
| On the Raspberry Pi setup, the remote's user cannot send anything except to its clients and the TV | firewall rule by socket owner, with one deliberate attempt refused and counted ([result](docs/proofs/outbound-rule-2026-11-18.md)) | tested once on one machine, see limits there |
| On the tested TV, the factory app turns Bluetooth on at every start, and the TV refuses Android's Bluetooth ban over adb | the TV's own enable log, the app's package record and one refused `pm set-user-restriction` ([result](docs/proofs/bluetooth-2026-12-14.md)) | seen on one TV; why the TV does it is not confirmed |
| TLS mandatory, never plain HTTP, TLS 1.2 minimum | none | not tested |
| Binds to the LAN address only, exclusive port | none | not tested |
| Secrets compared in constant time | none (read in the code: `hmac.compare_digest`) | not tested |
| Traffic watch reports outbound connections | none | not tested |

What the "stays local" checks show: this version of the file holds no way to call out except adb to the TV, and any change that adds one turns the test red until a person reviews it. What they do not show: a tripwire is not a defence against an author who hides code on purpose, and it says nothing about what adb (a Google program), Windows or the TV do on their own. `script-src 'unsafe-inline'` stays because the page is one self-contained file; the page is safe from injected script because nothing a visitor types is ever written into it.

### Measured: what it talks to

The checks above read the code. This one watches the wire. On 18 November 2026 everything sent and received by the machine running release 1.2.0 was recorded for ten minutes of normal use from a phone: 14,560 packets, none lost.

| Who | Talked to | Packets |
| --- | --- | ---: |
| The remote | the phone (HTTPS on its port) | 1,476 |
| adb, started by the remote | the TV | 12,804 |
| The machine's clock | one public time server (NTP) | 8 |
| Other home devices and the router | broadcast chatter the machine only overheard | 264 |
| The computer that ran the capture | the machine (SSH) | 8 |

Nothing from the remote or adb went to the internet. The only address outside the home was the time server that keeps the machine's clock right. Full table, method, file fingerprints and how to repeat it: [docs/proofs/capture-2026-11-18.md](docs/proofs/capture-2026-11-18.md).

What it shows: those ten minutes, that version. What it does not show: other moments or versions, the content of the packets (only endpoints and sizes were read; the remote's traffic is encrypted), or what the TV and the phone send to the internet on their own, which never passes through the remote. The capture ran on the machine itself; one taken from the router would be stronger. Addresses and device names are replaced by roles, and the raw file stays offline.

### Enforced: what it cannot talk to

A capture shows ten minutes. On the Raspberry Pi setup a firewall rule covers the rest of the time: the user that runs the remote and adb may answer its clients and talk to the TV, and every other packet it sends is refused and counted. Tested on 18 November 2026: a deliberate download from a public address as that user timed out and the counter went from 0 to 5 packets, while the rest of the machine (updates, name lookups, clock) kept working and the remote kept answering the phone. The four lines, the full test and the limits: [docs/proofs/outbound-rule-2026-11-18.md](docs/proofs/outbound-rule-2026-11-18.md). It applies only where the rule is loaded; this guide has no equivalent for Windows yet.

### Run the checks yourself

```
python test_remote_fast.py
```

Covers closed-by-default, pairing, forged cookie, allowlisted keys only, number pad, volume steps (fixed table, at most 5, level read by a paired device only), privacy switches, revoke all and report (fixed table, no app name built by the server, parsed from the TV's answer, paired device only), security switches and report (fixed table, parsed from the TV's answer, paired device only), trusted apps (owner only, only names from the last check, nothing sent to the TV), optimize (fixed command, numbers parsed from the TV's answer, paired device only), owner-only status, non-LAN clients, lockout for every secret and the paired owner's way in, wrong secrets sent at once or from other web pages, pairings ended after 90 days, ASCII-only page.

## Read the code

`remote_fast.py` is written to be read top to bottom, with a map at the top and a comment on every decision: settings, the complete list of commands, secrets and pairing, talking to the TV, the owner panel, the page (style, behaviour, buttons), the web server, start.

| File | Purpose |
| --- | --- |
| `remote_fast.py` | The whole server and page. Standard library only. |
| `test_remote_fast.py` | Assert checks, run on a temporary copy with its own secrets. |
| `precheck.py` | The check before the download: this computer, the home network and the TVs on it. Only looks, changes and downloads nothing; says READY or what is missing. Also published on its own in each release. |
| `setup.py` | Guided setup: checks the files, finds adb, asks for the TV, creates the certificate and secrets, runs the checks. |
| `make_package.py` | Builds the one-file download with its SHA-256 (for maintainers). |
| `make_notes.py`, `docs/release-notes.md`, `docs/release-notes-old.md`, `.github/workflows/old-notes.yml` | The text of each release: the templates (the latest release, and the older ones) and the script that fills them with the version's lines from `CHANGELOG.md` and the size and SHA-256 of its files (for maintainers; the release workflows run it; not in the download). |
| `cve_data.json` | Known Android security fixes (Critical and High) from the official bulletins, with source and date. Read by the Known flaws panel. |
| `virtual_tv.py`, `tvs/*.json`, `docs/virtual-tvs.md`, `.github/workflows/virtual-tvs.yml` | Virtual TVs: every switch pressed on Google's Android TV emulators, the answers saved, and how to do it with another TV (only the guide is in the download). |
| `make_cve_data.py` | Rebuilds `cve_data.json` from the official bulletins (for maintainers; the only Python script that goes online; not in the download). |
| `LICENSE` | GNU Affero General Public License v3. |
| `SECURITY.md` | How to report a security problem. |
| `docs/layouts.jpg`, `docs/parts/*.png`, `docs/setups/*.svg`, `docs/gestures/*.svg` | The pictures on this page. They are in the download too, with `docs/agents/`, `docs/proofs/` and `docs/smart-layout.md`, so the links of the README inside the zip work offline. |
| `.github/workflows/release.yml` | Publishes a release from one manual run, only after the virtual TVs pass (for maintainers; not in the download). |
| `android/` | The optional Android app: one activity, a link checker, `build.sh`. No Gradle, no library. Not in the download. |
| `ios/` | The optional iPhone app: four Swift files (the app, the opening animation, the link checker and its self-check), `build.sh`, two small Python helpers for the icon and `Info.plist`. No Xcode project, no library. Not in the download. |
| `.github/workflows/android.yml`, `ios.yml` | Build the apps on a pull request (nothing published) or by hand (file attached to a draft release). No third-party action. |
| `SHA256SUMS` | Only in the download: the hash of every file inside, checked by `setup.py`. |
| `version.txt` | Only in the download: the release number, shown at the bottom of the page with its kind (`stable` for the latest release, `beta` for a pre-release). |

Files that exist only on your computer, next to the script:

| File | Purpose |
| --- | --- |
| `tv.txt` | TV address and adb port, for example `192.168.1.50:5555`. Required. |
| `adb.txt` | Path to `adb` (optional, defaults to `adb` on PATH). |
| `cert.pem`, `key.pem` | TLS certificate and key. Required: no certificate, no start. |
| `token.txt` | Secret for the plain remote URL. `setup.py` writes nine random words (64 bits; five before this version, kept until you delete the file and run `setup.py` again, then pair again); if the server has to create it itself (no setup) it uses a random URL-safe string instead. |
| `admin.txt` | Second secret for the owner URL, same rule as `token.txt`. |
| `device.txt` | SHA-256 hashes of paired cookies, one per line, each with the time it was paired (a line without a time, written by an older version, gets the time of the first start after the update). A pairing older than 90 days is refused and left out. Created on pairing. |
| `tv_id.txt` | Only when the setup remembered the TV: the SHA-256 of the TV's Google Cast identity, used to find the TV again after its address changed. |
| `pair.txt` | Only while a QR code is waiting: the SHA-256 of its one-time code and the time it ends. Written by `python setup.py --pair`, readable by your user only, emptied by the remote when the code is used, or at the first try after it expired (an expired code opens nothing). |
| `trusted.txt` | Only after you trusted an app on the owner page: the package names, one per line, at most 100. |
| `keys.txt` | Only after you pressed Key expiry: `never` or `week`, set again each time the remote starts. |
| `choices.txt` | Only after you pressed Unused services or Bluetooth: the last choice of each, set again when the TV undid it. |
| `songfinder.txt` | Only after you pressed Song finder on the owner page: `on` or `off`. Without it the song finder is off. |
| `tv-changes.log` | Only when the TV undid a kept choice: date, time and what changed; for Bluetooth also the TV's start reason and the app it says turned the radio on, never the radio's address or name. |
| `alerts.txt` | Only if you create it (the Telegram alerts on a Raspberry Pi do); the remote never creates it. Each security record is then added with when and what, never who: any address in the text is masked. Emptied when it grows past 64 KB. |

The secret files and the key are never committed or published. `token.txt`, `admin.txt`, `device.txt`, `pair.txt` and `key.pem` are written readable by your user only; an older secret file or `key.pem` readable by everyone is closed when the remote starts. On Windows that cannot be set this way, and the rights of your user folder apply. The code holds no personal data.

## Publishing a release

For the maintainer. A release takes five steps and no computer at home: everything happens on GitHub, also from a phone. The guide above always links to the latest release, so no text needs a new number.

There are two kinds of release, and the page shows which one is running, at the bottom:

- **stable**: a full release, the latest one: the one the guide and the Raspberry Pi runbooks install. Its CHANGELOG entry says what was tried on a phone and a TV, and what not yet.
- **beta**: ideas that are in the code but that the maintainer has not tested yet. It is a pre-release, never the latest: nobody gets it without choosing it.

**Step 1. Refresh the list of known fixes (only if a new Android bulletin is out).** Run `python make_cve_data.py` and merge the changed `cve_data.json`. **You should see:** a newer date in the Known flaws panel after the release. **If not:** the script stops without writing when the bulletin site cannot be read; release with the old list and try again next time.

**Step 2. Name the release in the changelog.** Add a `## <version> (<date>)` heading at the top of `CHANGELOG.md`, for example `## 1.2.0 (2026-11-14)`, with one line on what it holds, and merge it. That line, and anything else above the first bullet, becomes the "New in" of the release page; a picture there (`![text](docs/file.jpg)`) goes at the top of the page. **If not:** without that heading step 3 stops with "CHANGELOG.md has no heading".

**Step 3. Run the release.** On github.com/sga95/tv-remote open **Actions**, **Release**, **Run workflow**, type the version (three numbers, for example `1.2.0`) and confirm. First it tries the remote on the virtual TVs ([docs/virtual-tvs.md](docs/virtual-tvs.md)): a switch that worked before and no longer does stops everything here. Then it runs the tests, builds the zip with `make_package.py`, creates the tag `v<version>` and publishes the release as the latest one: this is the **stable** release, the one every new install and every Pi `/update` takes, so run it with three numbers only for a version you are ready to give to everyone. A version that ends in `-beta` (for example `1.4.0-beta`, then `1.4.0-beta.2`) is published as a **pre-release** instead: it is never the latest, so the guide and the Raspberry Pi runbooks keep the last full release, and whoever wants to try it takes the zip and its SHA-256 from that release page by hand. **You should see:** a green check after about a minute. **If not:** open the run and read the last red line: a virtual TV marked `WORSE THAN THE SAVED RECORDING` (it names the switch), a failed test, a version that is not three numbers (with or without `-beta`), or a version already published. Nothing is published when a step fails.

**Step 4. Check the result.** Open github.com/sga95/tv-remote/releases/latest. **You should see:** `tv-remote-<version>.zip` and the release text from `docs/release-notes.md`: what is new, the install steps, and the size and SHA-256 of each file. To check it yourself, run `python make_package.py <version>` on the same commit: the build is reproducible, so the hash is identical. The release before it still shows the full install steps of its time: to give it the look of an older release (a link to the latest, its own guide and files), open **Actions**, **Older release notes**, **Run workflow** and confirm `all` (or type its tag, for example `v1.2.0`). **You should see:** each older release with a yellow "An older version" box at the top and the title "SGA SecRemote <version>"; its old text is in the run's log. It never makes an older release the latest, and it refuses the latest release's own tag.

**Step 5. Update the running copies.** A release changes nothing on the computers that run the remote. On each one, download the new zip, check it as in step 3 of "Get it running, step by step", copy the files over the old ones (the secrets, the certificate and `tv.txt` stay) and restart the remote.

Notes: the "Run workflow" button exists only while Actions is enabled for the repository (Settings, Actions, "Allow sga95 actions and reusable workflows"); the workflow uses no third-party action and starts only by hand; the token that may publish is given only to its last step, after the tests and the build. A published version number is never reused: fix and publish the next one.

## License

GNU Affero General Public License v3.0 or later (see `LICENSE`). You may use and change the code, but if you distribute it, or let others use a modified version over a network, you must publish your version under the same license.
