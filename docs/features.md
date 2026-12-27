<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / The remote, part by part</sub>

# The remote, part by part

What each part does, how it works underneath, and what most people never notice.

One phone page, seven parts to know. Each one comes in three layers: the short version, what happens under the hood, and one thing most people never notice. The first picture is the real page of release 3.4.1 in Smart, the default layout; the others are real screens of release 1.3.0. All were run against a stand-in for the TV, so every figure on them (memory, ports, counters) is an example, not a measurement of a real television.

<p align="center"><img src="parts/remote-whole.png" alt="The whole remote page on a phone in the Smart layout: six app buttons, four sound presets, then keys with a word under each icon: Standby, Input, Play/Pause, Ch+, Ch-, Language, Keyboard, Home, Menu, Back, Mute, Vol+, Vol-, and the touchpad low on the right" width="300"></p>

## Same remote, five faces

- **In short.** Smart for one thumb (the default), Touch for every day, Future for the neon look, 90s for people who love buttons, Simple for anyone at a glance.
- **Under the hood.** The choice is kept on the phone itself. The server stores nothing about it.
- **Did you know.** Simple was shaped by a short review of remote usability sources: few large keys and a physical-style D-pad are what people get on with best.

## Six buttons open the apps

<p align="center"><img src="parts/apps.png" alt="The row of app buttons: Netflix, Prime, YouTube, Spotify, Twitch and Free My TV, each with a coloured line" width="300"></p>

- **In short.** A coloured line marks each app. One tap opens it on the TV.
- **Under the hood.** Only apps really installed on the TV show up. The others leave no hole: the buttons that stay get wider and, in Smart, with one row of apps the touchpad grows. Opening one closes the others in the list, to free the TV's small memory. During the screensaver the remote ends it first, so the app does not open hidden behind it.
- **Did you know.** No app is ever opened on its own: only a tap opens one. (The remote itself does ask the TV a small question every 5 seconds, to keep the link up: see [Kept choices](panels.md#the-security-panel).)

## A touchpad replaces the arrow keys

<p align="center"><img src="parts/touchpad.png" alt="The touchpad: a dotted surface with arrows at the four edges and a circle in the middle" width="300"></p>

- **In short.** Swipe to move around the TV menus. Tap to choose OK.
- **Under the hood.** Hold the finger pushed in one direction and it keeps scrolling, faster the further it is pushed.
- **Did you know.** Swipes lock to one direction, and a small step back does not press the opposite key, so a shaky thumb does not go the wrong way.
- **Optional: flick to jump 5.** **Work in progress:** in its place on the page, switched off, until it is tried on a real TV. To try it, write `on` in a file `trial.txt` next to the script and start the remote again. Off unless you switch it on under Settings, Gestures (the choice stays on that phone). While the finger is held pushed and the remote keeps scrolling, a quick flick the other way and back moves 5 steps at once, in one command; each flick is one more block. A move back of more than about 60 px, or one that does not come back within 0.6 s, is a normal turn. Tried in a browser with simulated touches, not yet on a phone or with the TV's apps.
- **See it.** Each gesture as a short loop: the touchpad on the left, what the TV does on the right. The same drawings are on the page, under Settings, Gestures, **? How can I do it?** (they stand still on a phone set to reduce motion).

<p align="center"><img src="gestures/swipe.svg" alt="Swipe: the finger slides right on the touchpad and the frame on the TV moves one tile right" width="300"> <img src="gestures/tap.svg" alt="Tap: the finger taps the touchpad and the chosen tile on the TV flashes, that is OK" width="300"></p>
<p align="center"><img src="gestures/hold.svg" alt="Hold: the finger stays pushed down and the frame on the TV goes down the list one row at a time" width="300"> <img src="gestures/flick.svg" alt="Flick to jump 5: while the finger is held down, a quick flick up and back makes the frame on the TV jump 5 rows" width="300"></p>

## Type on the TV

- **In short.** The keyboard key, in the row of Back, Home and Menu, opens a field at the top of the screen. Open the search on the TV first, then type on the phone: the TV's search field follows as you type, so the results come up while you write.
- **Under the hood.** 0.4 s after you stop, the page sends only what changed: the letters to erase, then the new ones, in order. The arrows, OK and Back in the panel move around the results without closing the phone's keyboard, and what you typed is sent before the move. **Search** sends Enter, **Clear** empties the TV's search field: it always sends 40 erases, the most the page can type, so letters the TV missed go too, and a second tap still works, **Done** closes the panel.
- **What it accepts.** ASCII letters, digits and spaces, up to 40 at a time. Accents become plain letters (à becomes a); anything else (apostrophes, punctuation, emoji) is left out, and the note under the field lights up when that happens. Meant for searching titles, not for passwords or email addresses.
- **What stays private.** The remote keeps nothing you type (the app on the TV may keep its own search history): the page stores nothing, empties the field when the panel closes or the page leaves the screen, and asks the phone not to correct or remember it (`autocomplete`, `autocorrect`, `spellcheck` off). The remote passes the text on and keeps no trace of it: no record, no counter, no file, nothing on the owner panel; a test checks this. Two things are outside the remote's reach: the phone's own keyboard may still learn words (Gboard has an incognito mode; on iPhone, predictive text can be turned off under Settings, General, Keyboard), and the app on the TV sees what you search for, as it would with its own keyboard.
- **Prime Video.** Prime's own search ignores typed letters. When the panel opens, the remote asks the TV, read-only, which app is on screen; while it is Prime Video, the page sends the whole text instead, as Prime's own search link (`https://app.primevideo.com/search?phrase=`, a space as +), which the Prime app on the TV opens itself, with the results. **Search** sends it at once, **Clear** empties only the phone's field. If Prime asks who is watching, pick the profile first: the results come after. The same letters, digits and spaces, and the link is refused unless Prime is on screen. Tried on the tested TV on 2026-12-13; other apps get the letters as before.
- **Not in the Simple layout**, which keeps its few large keys.
- Used by the maintainer on 2026-12-09 to search "Jurassic park": **Clear** left "Ju" in the TV's field, and a second tap sent nothing (fixed in 2.1.2, see the CHANGELOG). Whether every app accepts typed text is not known.

## The volume bar, with safety limits

<p align="center"><img src="parts/volume.png" alt="The volume control of the Future layout: a bar filled with light and the number 28 above it" width="300"></p>

- **In short.** Drag a bar instead of pressing a key again and again. The number follows the finger.
- **Under the hood.** The tested TV ignores a direct "set volume" and only obeys the volume key. So the page presses the key up to 5 times per request, about 8 steps per second, and always heads for the newest number.
- **Did you know.** Highest volume is 50 by day and 30 from 22:00 to 07:00. The phone's own clock decides: no time or place is sent to any service.

## Privacy and security, one tap away

<p align="center"><img src="parts/privacy-switches.png" alt="Privacy switches of the remote: buttons that block the microphone and camera for every app" width="300"></p>

- **In short.** Block the microphone or camera for every app, close unused doors, see which apps hold which permission.
- **Under the hood.** They use Android's own system-wide blocks, and the page always shows the state the TV reports back, never an assumed one.
- **Did you know.** A list of known Android fixes the TV lacks is counted offline from the official bulletins, and the **Known flaws** panel marks each way in as closed, not present or open on this TV, right now. Nothing is looked up online.

## A small panel shows what is going on

<p align="center"><img src="parts/status.png" alt="The status panel: lines of text such as TV adb port reachable, commands sent 0, commands dropped 0, wrong tokens 0, lockouts 0" width="300"></p>

- **In short.** Is the TV reachable? How many commands were sent, how many dropped? Any wrong tries?
- **Under the hood.** Taps, speed, wrong-secret attempts, lockouts, app pairings and suspicious events are counted live, next to the remote.
- **Did you know.** The counters live in memory only. Close the program and they are gone. Nothing about what is watched is recorded. The security records are copied to a file only if you create `alerts.txt` (the Telegram alerts on a Raspberry Pi do): when and what, never who.

## Five layouts, one page

<p align="center"><img src="layouts.jpg" alt="The five layouts of the remote: Smart (the default), Touch, Future, 90s and Simple; every key has a word under its icon" width="820"></p>

Pick one with the **Layout** control in the settings below the remote; with Smart, the **Hand** control below it picks the right or the left hand. The choices are kept on the phone (localStorage); the server stores nothing about them. A double tap anywhere on the page never zooms it, in Safari and Brave on the iPhone too (the script stops the second tap: the style alone is not enough there), so quick taps stay key presses; zooming with two fingers still works.

| Layout | For | What you get |
| --- | --- | --- |
| **Smart** (default) | the phone in one hand | The Touch keys, moved for the thumb of the hand that holds the phone. The touchpad sits where the thumb rests, low on the screen and two thirds wide on the side of the hand; the volume is next to it on the inner side, Back just above it on the side of the hand; the apps, Sound, power, play, input and channels are at the top, with a gap under the apps so the rest sits lower. Where the screen has room, the whole remote, apps included, goes down by up to 59 px, so the centre of the touchpad comes under the thumb. Keys that do harm when pressed by mistake sit away from the keys used most: Power at the inner end of its row, next to Input, Sound and Keyboard only; Menu between Back and Home; Mute above Vol+ ([why the keys are where they are](smart-layout.md)). **Hand**: Right hand (default) or Left hand, the mirror image. |
| **Touch** | everyday use, two hands | A touchpad: swipe moves the focus, tap is OK. Hold the finger pushed in one direction and it keeps scrolling, faster the further you push. Swipes lock to one axis and a small step back does not trigger the opposite key. |
| **Future** | the neon look | The volume buttons become a bar with a live number, and the channel buttons become a number pad: type the channel number. |
| **90s** | button lovers | A classic button remote: number pad, a D-pad cross with OK instead of the touchpad, raised rubber-style keys. |
| **Simple** | anyone, at a glance | Only a large D-pad with OK, Back, Home, volume, mute and power. Everything else is hidden. Chosen from a short review of remote usability sources: few large keys and a physical-style D-pad are what people get on with best. |

Every layout also has, unless it hides them on purpose:

- **Keys**: Back, Home, Menu, Standby, Play/Pause, Input, Volume (up, mute, down), Channel up and down. The Language key, next to the Keyboard key, asks the app on screen for another audio track (`KEYCODE_MEDIA_AUDIO_TRACK`; its name in the link is `Audio`), and each app answers in its own way. Tried on a real TV with Netflix while it plays: Netflix opens its own list of audio and subtitle languages, and the touchpad picks one. Other apps and the TV's channels: not tried, and an app that does not know the key does nothing. The Simple layout leaves it out; on an LG it is off. Every key with an icon has its word under it.
- **Second confirmation**: the buttons that the phone cannot undo, or that take a protection away, ask before they act: Standby, Turn off completely, Clean restart, Revoke all permissions, Bluetooth (both ways), Key expiry to NEVER, unblocking the microphone or the camera, and Use the new address. The question opens in the remote's own window, in the colours and letters of the layout in use, not in the browser's grey box. Only the red button is a yes: Cancel, a tap outside the window and Esc send nothing, and a quick double tap on the key cannot answer by mistake. A browser from before 2022 shows its own box. The other keys and switches act at once, on purpose: a question on every tap would soon be answered without reading.
<p align="center"><img src="parts/question.png" alt="The question before Standby in three layouts, Smart, Future and 90s: a round power icon, Put the TV in standby?, one line that says why it asks, a Cancel button and a red Standby button" width="820"></p>

- **Standby and off are two buttons**: Standby, the red key of the remote (named Power until 3.2.0), sends Android's power key (`KEYCODE_POWER`): Android stays in memory and the TV comes back on the last screen. The key is a toggle: a TV already in standby that still answers wakes up. **Turn off completely**, in the settings next to Clean restart, asks Android to shut down (`reboot -p`), so the next start is a full one; half a minute later the page looks whether the TV still answers and says so. Neither can be undone from the phone. The complete turn off works on the tested Philips (tried by the owner on 2026-12-23) and on six virtual TVs. Other TVs may start again by themselves, or need the plug to come back.
- **App launchers**: Netflix, Prime, YouTube, Spotify, Twitch, the launcher. Opening an app closes the other apps in the list, to free the TV's small RAM. Nothing runs in the background by design.
- **Sound presets**: Voice, Movie, Night, Normal. They write the TV's own sound settings. Normal writes the values the tested TV had before the first preset (0, 0, 50, 50); your TV's own earlier values are not saved. The preset the TV has now is marked (blue outline), read from the TV when the page opens, after a tap and when it comes back to the screen; that the TV stores the values is read back, how it sounds is for your ears; if the four values were changed by hand on the TV and match no preset, none is marked.
- **Song panel** (in the settings, under Layout). **Work in progress:** in its place on the page, switched off, until it is tried on a real TV. To try it, write `on` in a file `trial.txt` next to the script and start the remote again. It is off until the owner switches it on: **What's playing?** asks the TV, read-only, what its apps say they are playing, the title, artist and album that a music or video app gives Android (`dumpsys media_session`, filtered on the TV so only the app, its play state and that text leave it). Nothing is heard: no microphone, no recording. Nothing is kept, and nothing leaves your home. An app that says nothing, as many films and ads do, shows nothing. The **Song finder** switch is on the owner page only; its choice is kept in `songfinder.txt`, and switching it is recorded in the owner panel and the alerts. Android 14 writes the play state as a word and earlier versions as a number: both are read.
- **Privacy panel**: what the TV reports about its microphone and camera, two switches that block them for every app, one button that takes the permission away from every app. [In detail](panels.md#the-privacy-panel).
- **Security panel**: a read-only check of the TV's settings and open ports, and the switches for Cast, Bluetooth, the ad limit request, unused services and the expiry of adb keys. [In detail](panels.md#the-security-panel).
- **Known flaws**: the fixes the TV lacks and, for each way in, whether it is open now. [In detail](panels.md#optimize-tv-and-known-flaws).
- **Optimize TV**: free memory, storage and time since the last full start, with one button that cleans up. [In detail](panels.md#optimize-tv-and-known-flaws).
- **Owner view**: the same remote plus a live status panel (TV reachable, our apps in the TV's memory with their size, free RAM, adb shell state, how long the remote has been running, commands sent and dropped, the time to hand one to adb (not the time the TV takes), wrong-secret attempts, lockouts, app pairings by ticket, traffic watch, live records: refused requests, unexpected traffic and app pairings). Counters and records live in memory only, unless you created `alerts.txt` (see [the files](code.md)).
