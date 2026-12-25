<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / Install it</sub>

# Install it

Two ways, same result: one double click on Windows, or step by step on any computer.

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

**Done.** The remote starts by itself every time you sign in to Windows: keep the computer on while you use it. An app instead of the page: [the iPhone app](phone-app.md#iphone-ios-15-or-later) (it needs an Apple ID).

- A second phone, or the square was too late (it works **once**, for **10 minutes**): double-click **install.cmd** again, it keeps everything and shows a new square.
- Remove the start at sign-in: [Running on Windows](computers.md#running-on-windows). Check that the download is the real one: [Step 3](#step-3-check-that-it-will-work-here-then-download-the-remote-and-check-it-is-the-real-one).
- Something does not work: the black window says what to do; more in [When something does not work](troubleshooting.md).
- On a Mac, on Linux or on a Raspberry Pi, or to do each step yourself: the step by step guide below.

## Get it running, step by step

The same work as `install.cmd`, one step at a time, on Windows, a Mac or Linux. **You need** a computer that stays on while you use the remote (Windows, a Mac or Linux; the steps below are written for Windows, and [Running on a Mac](computers.md#running-on-a-mac) and [Running on Linux](computers.md#running-on-linux) give the same steps with their commands), an Android TV or Google TV on the same Wi-Fi, and a phone on that same Wi-Fi (not a guest network). About 20 minutes. Everything is free. Tested on Windows 11 and on a Raspberry Pi 5 with Alpine Linux (see [Running on a Raspberry Pi](computers.md#running-on-a-raspberry-pi)). Take the steps in order. After each step there is **what you should see**; if you see something else, go to **If not**. Every step also works for most Android TV brands (Sony, Philips, TCL, Hisense, Xiaomi, Nvidia Shield and others); only the menu names differ a little.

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

It only looks and changes nothing: this computer, the home network, and the TVs on it. It finds Android TVs the way a phone finds a TV to cast to, tells apart Samsung, Roku and VIDAA TVs (they cannot be used) and LG TVs ([their own way in](lg-webos.md)), and tries network debugging on the home network. Addresses are shown by their last number only, so its output can be shared when asking for help. **You should see:** `READY` at the end. **If not:** it says `NOT READY` and what to fix first: do not download the remote yet, fix it and run the check again.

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

It first asks which way: **1. All-in-one** (recommended, press Enter) or **2. Manual** (you type the TV address and choose each step; also `python setup.py --manual`). Then answer the questions. It finds adb by itself in your user folder's `platform-tools`; if it asks, type the full path of `adb.exe`. Then it **looks for the TV by itself** (about 10 seconds, keep the TV on) and shows it by name, for example `1. Living room (...), address ending ...50`: press Enter if it is yours. If it finds nothing, type the address from step 1. The setup **remembers the TV** by its identity (only its SHA-256, in `tv_id.txt`), so the remote finds it again if the router gives it a new address (see [When addresses change](troubleshooting.md#when-addresses-change)). **Now look at the TV screen**: a box asks "Allow debugging?". Tick **Always allow from this computer** and choose **OK**. Back in the window, press Enter if it says to.

**You should see:** the lines `1.` to `6.`, a line saying the TV answers, `all checks passed`, `Done. Next:`, and the question **Start the remote now and show the QR code for your phone?** Press Enter: that does step 6 and shows the code of step 7 in this same window.

**If not:** the setup says what is wrong in plain words and lets you try again. Fix it and press Enter, or type `s` and Enter to skip. You can run `python setup.py --check` at any moment to see everything that is wrong and what to do (it never changes anything). A STOP line about a file not matching means the download is damaged: go back to step 3.

### Step 6. Start the remote

**Do:** if you pressed Enter at the end of step 5, it is already running: go to step 7. Later, to start it again, type this in the folder, and **leave the window open** (closing it stops the remote):

```
python remote_fast.py
```

If Windows asks to allow Python through the firewall, tick **Private networks** and choose **Allow access**.

**You should see:** two lines with a link each: `Open on phone: https://...` (the **plain link**) and `Owner panel (remote + status): https://...` (the **owner link**). The file `admin.txt` holds the words of the owner link: the link is `https://<computer address>:8765/<those words>`. You do not need to type either of them: step 7 pairs the phone with a QR code.

**If not:** an error mentioning the certificate or `tv.txt`: run `python setup.py` again. "Address already in use": another copy is running, see [the table](troubleshooting.md).

### Step 7. Pair the phone with its camera

**Do:** the window shows a black and white square, a QR code. On the phone (same Wi-Fi as the TV) open the **camera**, point it at the square and tap the link that appears. The browser says the connection is **not private** or **not secure**. This is expected: your own computer made the certificate. Tap **Advanced** (Safari on iPhone: **Show Details**), then **continue** or **visit this website**; before that, if you can, open the certificate's details and check that its SHA-256 fingerprint is the one the window shows under the square. Bookmark the page. No camera, or the code does not scan: type the line under the square into the phone's browser.

To pair **another phone** later, or when the code has expired: keep the remote running, open a second PowerShell window in the same folder and run `python setup.py --pair` (on a Mac or Linux: `python3 setup.py --pair`).

**Why this is safe.** The code holds a new random secret that works **once, for 10 minutes**, and only on the home network. The computer keeps only its SHA-256 (in `pair.txt`, readable by your user only) and erases it when it is used, or at the first try after it expired. Used or expired, it opens nothing, so a photo of the screen taken afterwards is useless. Whoever scans it first gets in: show it only to your own phone, and do not take a screenshot of it. Every pairing is listed in the owner panel ("phone paired with the QR code").

**You should see:** the remote with its buttons: the code opened the **owner page**, and that **paired the phone**. From now on the plain link also works on this phone.

**If not:** "not found" right away: the code was already used or is older than 10 minutes; run `python setup.py --pair` again. The page does not open, or a white or black page: see [the table](troubleshooting.md). Typing the owner link still works too: `https://<computer address>:8765/<the words in admin.txt>`.

### Step 8. Try it

**Do:** tap **Volume +** on the phone.

**You should see:** the volume goes up on the TV.

**If not:** run `python setup.py --check` and do what it says first.

### Step 9 (optional). Start it by itself when you sign in to Windows

Double-click `install.cmd` in the folder: it registers the task and starts the remote (see [Running on Windows](computers.md#running-on-windows)). Until then, run step 6 each time you want to use the remote.
