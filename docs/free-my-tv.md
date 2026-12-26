<sub>[SGA SecRemote](../README.md) / [Docs](README.md) / The Free My TV home screen (optional)</sub>

# The Free My TV home screen (optional)

A free home screen for the TV, by another project.

**You do not need it.** The remote talks to the TV only through adb, so every key, the volume bar, the Privacy, Security and Optimize panels and the app buttons work on a stock Android TV. Free My TV (package `io.freemytv`) appears in the code in three places, none of which needs it: its own button, which shows only when the app is really installed; the remote never force-stops it; and its line in the Security check, shown only when it is installed. Without Free My TV the button and the line are simply not there.

[Free My TV](https://github.com/simbasjungles/free-my-tv) (MIT) is a free replacement home screen for Android TV. This project is not affiliated with it. Version 2.1 was installed over 2.0 on the tested TV on 2026-12-25, with the steps below: the file matched the SHA-256 GitHub lists, and the app stayed on.

**Install or update it** (once per TV, from the computer that runs the remote):

1. Download `FreeMyTV.apk` from the [releases page](https://github.com/simbasjungles/free-my-tv/releases). The page shows a SHA-256 next to the file. Check it yourself: `Get-FileHash FreeMyTV.apk` on Windows, `sha256sum FreeMyTV.apk` elsewhere. For 2.0.0 the value is `16a2ad867e9ef9d579f3cd13ccf1a37cba23d4e085c0cf3c9e134b61dec6fcf3`. **If not equal:** delete the file and do not install it.
2. With the TV connected through adb: `adb install -r FreeMyTV.apk`. On a Raspberry Pi with the optional outbound rule, download as root and run `adb` as the remote's user: that user cannot reach the internet. An update keeps its data. Android refuses an update signed with a different key, so a file that is not from the project cannot replace an installed copy.
3. On the TV, keep **USB debugging** on: the app uses the TV's own adb for some functions (the Original mode and its boot check).

**Google Play Protect.** An install through adb can show "Harmful app blocked: Free My TV". On the tested TV 2.0 showed it and 2.1 did not. The file is the real release (hash and signature match); Google flags apps that hold an accessibility service and install other apps. Choosing "Install anyway" holds for that file, and a new version can ask again. Do not give Free My TV the "install unknown apps" permission: update it with the steps above, so every file passes a hash check. The remote's check marks it `CHECK` under "apps allowed to install apps" while that permission is on. If the TV ever turns Free My TV off, the Security check says so (`CHECK ... TURNED OFF on the TV`); turn it on again in the TV's Settings, Apps, Free My TV, and tell Free My TV in [issue #611](https://github.com/simbasjungles/free-my-tv/issues/611) what the TV showed.
