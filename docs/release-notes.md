<!-- The release notes. make_notes.py fills the fields in double braces and drops this comment; the release workflow
     publishes the result. Edit the text here; what changed in each version comes from CHANGELOG.md. -->
<p align="center"><b>Your phone becomes the remote of your Android TV, Google TV or LG.</b><br>
Everything stays in your home: no account, no cloud, no app store. Free.</p>

<p align="center"><img src="{{hero}}" width="640" alt="{{hero_alt}}"></p>

<p align="center"><a href="{{zip_url}}"><b>⬇️ Download tv-remote-{{version}}.zip</b></a></p>

## ✨ New in {{version}}

{{news}}

{{tip}}

**Recent versions**

| Version | What it brought |
| --- | --- |
{{recent}}

Every change, with how it was checked: [CHANGELOG.md]({{blob}}CHANGELOG.md).

## 🚀 Get it running

> [!NOTE]
> **You need:** 💻 a Windows 10 or 11 computer that stays on at home · 📺 an Android TV or Google TV · 📱 a phone.
> All three on the **same Wi-Fi** (not a guest network). About **10 minutes**, everything free.
>
> **An LG TV (webOS)?** These steps are for Android TV: an LG has [its own way to start]({{blob}}docs/lg-webos.md). Keys, apps, volume and typing work, tested by hand on one LG of 2016; the rest of the page is there, switched off.
>
> **Stuck?** [The help desk on Telegram](https://t.me/sga_secremote_help_bot) goes one step at a time and knows every error. Optional: the remote never talks to it.

<details>
<summary><b>A · On the TV</b> · once, 2 minutes</summary>

1. Open **Settings**, then **About** (on some TVs: **System**, then **About**; or **Device Preferences**, then **About**).
2. Go down to **Build** (or "Android TV OS build", or "Build number"). Press **OK** on it **7 times**, until the TV says you are now a developer.
3. Press **Back** once. Open **Developer options**.
4. Switch **USB debugging** to **ON**. If you also see **Network debugging** (or "ADB debugging"), switch it **ON** too. Leave **Wireless debugging** OFF: this remote does not use it, and it is one more door on your network.
5. Leave the TV **switched on**.

</details>

<details>
<summary><b>B · On the computer</b> · 5 minutes</summary>

1. Click this link: **[tv-remote-{{version}}.zip](https://github.com/sga95/tv-remote/releases/download/v{{version}}/tv-remote-{{version}}.zip)**. The file goes to your **Downloads** folder.
2. Open **Downloads**. Right click **tv-remote-{{version}}.zip**, choose **Extract All...**, then **Extract**.
3. A folder opens. Open the folder **tv-remote-{{version}}** inside it, until you see the file **install.cmd**.
4. **Double-click install.cmd.**
   - A blue box says "Windows protected your PC": click **More info**, then **Run anyway**.
   - The first time it installs two free programs (Python and Android platform-tools). Each time Windows asks "Do you want to allow this app to make changes to your device?": click **Yes**.
   - If the black window says "Close this window and double-click install.cmd again": close it and **double-click install.cmd again**. If it does not say that, it simply goes on.
5. The window now sets everything up:
   - "Is this your TV?": press **Enter**.
   - **Look at the TV**: a box says "Allow debugging?". Tick **Always allow from this computer**, then choose **OK**.
   - If Windows asks whether Python may use the network: tick **Private networks**, click **Allow**.
6. At the end the black window shows a **big square (QR code)**. Leave it open.

**Not tested yet:** install.cmd is checked by the tests but has not yet run on a real Windows computer. If it stops, follow [the step by step guide](https://github.com/sga95/tv-remote#get-it-running-step-by-step).

</details>

<details>
<summary><b>C · On the phone</b> · 1 minute</summary>

1. Open the **camera**, point it at the square, tap the link that appears.
2. The browser warns that the connection is not private. That is expected: your own computer made the certificate.
   - iPhone (Safari): tap **Show Details**, then **visit this website**, then **Visit Website**.
   - Android (Chrome): tap **Advanced**, then **Proceed**.
3. The remote opens. Put it on the home screen:
   - iPhone (Safari): tap **Share** (the square with the arrow), then **Add to Home Screen**, then **Add**.
   - Android (Chrome): tap **⋮**, then **Add to Home screen**, then **Add**.

</details>

> [!IMPORTANT]
> **Done.** The remote starts by itself every time you sign in to Windows: keep the computer on while you use it.

- A second phone, or the square was too late (it works **once**, for **10 minutes**): double-click **install.cmd** again, it keeps everything and shows a new square.
- Something does not work: the black window says what to do. More help: [When something does not work](https://github.com/sga95/tv-remote#when-something-does-not-work).
- Mac, Linux or Raspberry Pi: [the step by step guide](https://github.com/sga95/tv-remote#get-it-running-step-by-step).

<details>
<summary><b>D · iPhone app</b> · optional, 10 minutes, needs the computer and a cable</summary>

The page from C already works. The app looks like a real app, with no certificate warning. Apple lets it run **7 days** at a time with a free Apple ID: then you install it again (step 10).

**This needs an Apple ID**: you sign in to it in iloader, which uses it to have Apple sign the app. No Apple ID, or you do not want to use it here? Use the page from C: the same remote, no account.

**Protect your account** (we checked the code of iloader 2.4.4):
- **Use a second Apple ID, made only for this**, with no photos, cards or purchases on it ([account.apple.com](https://account.apple.com)). iloader handles the password while it signs in, and it presents itself to Apple as a Mac, a way Apple does not officially support: if anything goes wrong, only that account is at stake.
- **Download iloader only** from [its release page](https://github.com/nab138/iloader/releases) or iloader.app: its author says these are the only official places.
- **Leave "Save Credentials" off** (it is off at first): the password is then not kept on the computer, and you type it again at each renewal.
- What leaves the computer: Apple gets the email, a mathematical proof of the password (the SRP protocol: the password itself is never sent) and the 2FA code. A helper server run by a third person (`mac-ani.jkcoxson.com`, changeable in iloader's settings) gets the data of a "virtual Mac", never the email, the password or the codes.


1. On the computer install **iTunes**: iloader needs it to reach the iPhone by cable. Use the link in [iloader's own guide](https://github.com/nab138/iloader#how-to-use) ("How to use"); we used the version from Apple's website, [apple.com/itunes](https://www.apple.com/itunes/).
2. Install **iloader** (free, open source, not ours) from [its release page](https://github.com/nab138/iloader/releases/latest): download the Windows installer and run it.
3. Click this link: **[TVRemote-1.0.0-unsigned.ipa](https://github.com/sga95/tv-remote/releases/download/v2.1.2/TVRemote-1.0.0-unsigned.ipa)**.
4. Connect the iPhone to the computer with its cable. Unlock the iPhone. If it asks "Trust This Computer?": tap **Trust** and type your code.
5. Open **iloader**. Sign in with your second Apple ID (see "Protect your account" above) and leave **Save Credentials** off. Choose **Import IPA**, pick **TVRemote-1.0.0-unsigned.ipa** from **Downloads**, and wait until it says the app is installed.
6. On the iPhone: **Settings**, **General**, **VPN & Device Management**, tap your Apple ID, tap **Trust**.
7. On the iPhone: **Settings**, **Privacy & Security**, **Developer Mode**, switch it **ON**, tap **Restart**. After the restart tap **Turn On** and type your code.
8. On the computer double-click **install.cmd** again: a new square appears.
9. On the iPhone scan it with the camera (as in C), then tap **Open in the app**, then **Open**, then **Pair**. In Brave a message "cannot open the page" may appear even when the app opens: tap **OK**.
10. **Every 7 days** the app stops opening: connect the iPhone and do step 5 again with the same file. The pairing is kept.

This file is app 1.0.0, from release 2.1.2: the app fixes made since (CHANGELOG.md) are not in it yet.

The Android app is not in this release yet: on Android use the page from C.

</details>

## 🔒 Check the files (optional)

On the computer open **PowerShell** and type `Get-FileHash $HOME\Downloads\tv-remote-{{version}}.zip` (or the name of the other file). The long number must be the same as here (capital or small letters do not matter).

- [`tv-remote-{{version}}.zip`]({{zip_url}}) · {{zip_size}} bytes<br>`{{zip_sha}}`
- [`TVRemote-1.0.0-unsigned.ipa`](https://github.com/sga95/tv-remote/releases/download/v2.1.2/TVRemote-1.0.0-unsigned.ipa) · 91624 bytes<br>`b48f2c81fecf23a4e0edf60f2121bb38e6336a25ed7301edbaeacceeba275e28`
- [`precheck.py`]({{precheck_url}}) · {{precheck_size}} bytes<br>`{{precheck_sha}}`

`precheck.py` checks your network and your TV before any download: `python precheck.py` (for the step by step guide; install.cmd does not need it).

<sub>tv-remote-{{version}}.zip · SHA-256: {{zip_sha}} · {{zip_size}} bytes</sub>
