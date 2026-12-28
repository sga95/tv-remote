# Virtual TVs: the remote tried on TVs nobody here owns

The remote was built on one TV (a Philips, Android 14). A virtual TV answers the question "does it also work on that other one?" without buying it. Nothing is made up: a virtual TV is what a real Android TV system answered, saved in a file.

## How it works

1. **A TV that runs.** Google's official Android TV emulator, started by GitHub on one of its free computers, one per Android version (`.github/workflows/virtual-tvs.yml`). It is the real Android TV system, on a computer instead of a TV.
2. **Every switch pressed for real.** `virtual_tv.py check` uses the real `remote_fast.py`: it presses a switch, waits until the TV has done it, reads the page's own answer again and compares it with what the switch promises. Then an app opened during the screensaver, Standby, Optimize, Revoke, Clean restart and Turn off completely, where what the TV did is asked apart.
3. **The answers are saved** in `tvs/<name>.json`: what the TV said before, and after each press. Hardware and network addresses are replaced before anything is written.
4. **They can be replayed.** `virtual_tv.py replay` runs the remote against every saved TV in about a second, with no TV and no network.

## The TVs and what they did (2026-12-26)

| Virtual TV | Security patch | Every switch | Standby, Clean restart, Turn off completely | Block of the microphone after a restart |
| --- | --- | --- | --- | --- |
| Android TV 12 | 2022-12 | ok | ok | holds |
| Android TV 13 | 2022-12 | ok | ok | holds |
| Android TV 14 | 2024-03 | ok | ok | holds |
| Google TV 14 | 2024-03 | ok | ok | holds |
| Android TV 16 | 2026-04 | ok | ok | holds |
| Google TV 16 | 2026-04 | ok | ok | holds |

"Every switch" is: microphone, camera, Cast, ad limit request (stored, nothing more), key expiry, unused services, Bluetooth, Optimize (the app on screen stays), Revoke all permissions, and whether the revoked permissions stay so when another app is turned off and on. That last one is `NO` on Android 12, a known limit: [why](panels.md#the-privacy-panel).

It was not so at the first try. Unused services said OFF and left the ones with Google's names on (three on Android 13 and 16, four on Android 14), and on Android 12 the microphone and camera blocks were read as allowed, Bluetooth did not turn off, no microphone was found and Optimize never saw the app on screen. The changelog of 3.2.1 has the list.

What these TVs do by themselves, useful to tell Android from a maker's addition:

- **Bluetooth turned off stays off**, through a standby of a few seconds and through a restart, on all six. On a TV that turns it on again, look first at what its maker or an app added.
- **Unused services turned off stay off** after a restart, and the home screen comes back without them.
- **Port 5555 takes certificates too**, with Wireless debugging off, on all six: see [Known flaws](panels.md#optimize-tv-and-known-flaws), CVE-2026-0073. Only the door was looked at; the flaw was not tried.
- **Wi-Fi off stops the program where CVE-2026-49878 is** (`wpa_supplicant`), on Android 12, 13 and 14. On Android 16 Wi-Fi was already off.
- **No page to ask for a Google Play system update** answers on any of them.
- **An app opened during the screensaver stays hidden behind it on Android 12 and 13**: the TV goes on showing the screensaver. On Android 14 and 16 it shows. The one real TV here (Android 14) kept it hidden all the same, so since 3.3.1 the remote ends the screensaver first on every TV; with that, the screensaver ends on all six, and on the real one the app shows at once (tried on 2026-12-27).

What an emulator cannot tell:

- It has no maker's parts: no Philips, Sony or TCL picture and sound settings, no tuner, no HDMI inputs, no real remote with a microphone.
- Turn off completely ends the emulator. It works on the one real TV it was tried on (a Philips); another may start again by itself, or need the plug.
- Fire TV has no such system to download. Samsung (Tizen) does not use adb, so this remote does not work there. An LG (webOS) is reached another way, and is tried against a stand-in in `test_webos.py`, not here.
- Android TV 9 and 11 can be downloaded, but Google asks to accept a licence of their own first, so they are not in the list.

## Before every release

`release.yml` asks for all of this first, on the exact files to publish. A switch that worked in the saved recording and no longer does stops the release: no tag, no zip, nothing on the Pi. The same checks run on every pull request that changes the remote: when the one just merged was green on the very same files, byte for byte, in the last three days, the release takes that result and does not wait for it again (`already-green.yml`). Nothing found, or no answer, and all six TVs run.

A line marked `NO` that was already `NO` in the recording does not stop it: it is a known limit of that TV. A new `NO` does. When the log says "The TV stopped answering", the emulator is what failed, not a switch: the release stops all the same, and the run has to be started again.

## How long it takes

Between five and six minutes for the whole run: 5 min 49 s and 5 min 20 s on the two runs of 2026-12-26, and 7 min 55 s the run before them, with the same checks. The six TVs run side by side, so the slowest one decides.

**A release does not repeat it.** On 2026-12-28 the last nine releases had all tried again files that a pull request had already found green, between one minute and fifteen hours earlier: about six minutes each, for the same answer. Now the result is looked up in a few seconds.

Nothing waits a fixed time where the TV can say that it is done:

- **After a press**, a mark is sent down the same line as the press. The TV does what comes down that line one after the other, so when the mark is there the press is done; the page is then looked at until it says what the switch promises. A slow TV gets the time it always had.
- **After the first start** the TV works flat out for 35 to 60 seconds (measured: its processors are less than 10% idle). The run goes on when they rest with the home screen up, seen twice in a row, or after a minute.
- **Turn off completely** is looked for after twice the time the restart of that same TV has just taken, half a minute at least: a TV that started again instead would answer by then.

What still waits a fixed time looks at what the TV does by itself in that time, so a shorter wait would see less: 8 seconds after each Standby and 30 after a restart (does Bluetooth come back?), 10 seconds for an app that stays hidden behind the screensaver.

**Each run says what it found on its own page.** On GitHub: Actions, the run, under the list of jobs. Each TV writes a few lines there: the verdict, what is worse, better or new against the saved recording, the lines that are `NO` or new, and the five slowest steps with their seconds (and the difference from the saved recording when it is 5 seconds or more). The seconds of every step are saved in the recording too, under `took`.

## Do it yourself

**Replay the saved TVs** (any computer with Python):

```
python virtual_tv.py replay
```

**You should see** one line per TV that ends with `ok`.

**Record your own TV** (read-only, nothing is changed on it). In the folder of a remote already set up:

```
python virtual_tv.py record my-tv-model
```

**You should see** a new file `tvs/my-tv-model.json`. It lists the apps installed on that TV: open it and read it before you share it. Sent in an issue, it lets anyone try the remote's pages on that model.

**Add an Android version.** Add a line to the list in `.github/workflows/virtual-tvs.yml` with a name and a system image. The step "Start the TV" prints the images that exist. The step "The recording, in the log" prints the file, packed; to unpack it:

```
grep -o 'Z RECORDING .*' log.txt | cut -d' ' -f3 | base64 -d | gunzip > tvs/<name>.json
```

**Press every switch on an emulator of your own** (Android Studio, Device Manager, a "TV" device):

```
python virtual_tv.py check my-emulator 127.0.0.1:5555
```

It restarts that TV and turns it off, so it asks first. Do not point it at a TV somebody is watching.
