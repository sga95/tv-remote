# Virtual TVs: the remote tried on TVs nobody here owns

The remote was built on one TV (a Philips, Android 14). A virtual TV answers the question "does it also work on that other one?" without buying it. Nothing is made up: a virtual TV is what a real Android TV system answered, saved in a file.

## How it works

1. **A TV that runs.** Google's official Android TV emulator, started by GitHub on one of its free computers, one per Android version (`.github/workflows/virtual-tvs.yml`). It is the real Android TV system, on a computer instead of a TV.
2. **Every switch pressed for real.** `virtual_tv.py check` uses the real `remote_fast.py`: it presses a switch, waits, reads the page's own answer again and compares it with what the switch promises. Then Standby, Optimize, Revoke, Clean restart and Turn off completely, where what the TV did is asked apart.
3. **The answers are saved** in `tvs/<name>.json`: what the TV said before, and after each press. Hardware and network addresses are replaced before anything is written.
4. **They can be replayed.** `virtual_tv.py replay` runs the remote against every saved TV in about a second, with no TV and no network.

## Before every release

`release.yml` runs all of this first, on the exact commit to publish. A switch that worked in the saved recording and no longer does stops the release: no tag, no zip, nothing on the Pi. The same checks run on every pull request that changes the remote.

A line marked `NO` that was already `NO` in the recording does not stop it: it is a known limit of that TV, listed below. A new `NO` does.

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
